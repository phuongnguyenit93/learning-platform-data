# So sánh B-tree, B+-tree và cây nhị phân cân bằng

**B-tree**, **B+ tree** và **cây tìm kiếm nhị phân cân bằng** đều giữ khóa theo thứ tự để hỗ trợ tìm kiếm, chèn, xóa và duyệt dữ liệu. Khác biệt lớn nhất nằm ở **số khóa mỗi nút**, **nơi lưu bản ghi**, **cách cân bằng** và **mô hình bộ nhớ mà cấu trúc hướng tới**. Cây nhị phân cân bằng thường phù hợp với dữ liệu trong RAM; B-tree và B+ tree được thiết kế để giảm số lần truy cập các khối lưu trữ lớn như trang đĩa hoặc trang dữ liệu.

Bài thuộc chương **Cây nhiều nhánh** của module **COMPUTER_SCIENCE_DATA_STRUCTURES**. Ta so sánh mô hình nút và bất biến của ba họ cây, cách tìm kiếm, tách/gộp khi cập nhật, truy vấn khoảng, chiều cao, chi phí CPU/bộ nhớ/I/O và tình huống lựa chọn. Mục tiêu là hiểu vì sao một cây có nhiều khóa trong mỗi nút có thể giảm số tầng, vì sao B+ tree thường thuận tiện cho quét tuần tự, và vì sao AVL/Red–Black tree vẫn là lựa chọn tốt cho nhiều map/set trong RAM.

## 1. Ba họ cây giải quyết cùng bài toán theo cách khác nhau

Cả ba đều có thể lưu các cặp **(key, value)** theo thứ tự khóa. Khi tìm key, cấu trúc xác định một đường đi từ gốc xuống vị trí có thể chứa khóa. Khi duyệt theo thứ tự, ta có thể lấy các khóa không giảm.

~~~text
Cây nhị phân cân bằng             B-tree / B+ tree

          [30]                       [20 | 40 | 70]
         /    \                     /    |    |    \
      [10]   [50]                  C0   C1   C2   C3
      /  \   /  \
     ... ... ... ...

Mỗi nút: tối đa 2 con.             Mỗi nút: nhiều khóa và nhiều con.
~~~

**Cây nhị phân cân bằng** (*balanced binary search tree*) giữ mỗi nút một khóa (hoặc một mục khóa) và giới hạn chiều cao bằng quy tắc cân bằng như AVL hay đỏ–đen. **B-tree** và **B+ tree** gom nhiều khóa vào một nút, thường được bố trí vừa một trang lưu trữ; fan-out lớn giúp giảm số tầng cần đọc.

Không có cấu trúc nào tốt nhất trong mọi tình huống. Cần biết dữ liệu ở RAM hay đĩa, thao tác nào thường xuyên, có truy vấn khoảng hay không, và chi phí của một lần truy cập bộ nhớ so với một lần đọc trang.

## 2. Cây nhị phân cân bằng: AVL và Red–Black

Một **cây tìm kiếm nhị phân cân bằng** là BST có thêm quy tắc giữ chiều cao ở mức O(log n). Hai ví dụ phổ biến:

- **AVL tree:** chênh lệch chiều cao hai cây con của mỗi nút bị giới hạn (thường không quá 1). Cân bằng chặt, tìm kiếm thường có đường đi ngắn; chèn/xóa có thể cần cập nhật chiều cao và quay.
- **Red–Black tree:** mỗi nút có màu đỏ/đen và tuân theo các bất biến màu. Cân bằng ít chặt hơn AVL nhưng vẫn bảo đảm chiều cao O(log n); cập nhật dùng đổi màu và một số phép quay.

Mỗi nút thường có một khóa, value, hai con trỏ left/right và có thể có parent hoặc metadata cân bằng. Đường tìm kiếm mỗi lần so sánh với **một khóa ở một nút** rồi đi trái hoặc phải. Với cây cân bằng, số nút trên đường tìm là O(log n). Duyệt inorder đi qua mọi nút trong O(n) thời gian và có thể phát khóa theo thứ tự.

Điểm mạnh của cây nhị phân cân bằng là cấu trúc tương đối gọn, mỗi nút có ít con trỏ, và hỗ trợ các thao tác theo thứ tự như min/max, predecessor/successor, range query. Điểm hạn chế là mỗi tầng chỉ tiến xuống tối đa một trong hai con; nếu dữ liệu nằm trên đĩa, một đường tìm sâu có thể cần nhiều lần truy cập trang.

## 3. B-tree: nhiều khóa trong một nút

**B-tree** là cây tìm kiếm nhiều nhánh cân bằng. Một nút chứa một danh sách khóa tăng dần và, nếu là nút trong, một danh sách con.

~~~text
                    [20 | 40 | 70]
                   /     |     |     \
              [5|12] [25|31] [50|60] [80|95]
~~~

Với k khóa phân biệt trong một nút trong, có **k + 1 con**. Các khóa trong nút chia miền giá trị thành k + 1 khoảng. Tìm kiếm so key với các separator trong nút, sau đó chọn con thuộc khoảng phù hợp.

Khác với B+ tree, **khóa và bản ghi có thể nằm ngay ở nút trong**. Nếu tìm thấy khóa tại một nút bất kỳ, B-tree có thể trả về ngay mà không cần đi xuống lá.

B-tree thường được mô tả bằng **bậc tối thiểu t** hoặc **order m**. Hai cách gọi có quy ước khác nhau; để tránh nhập nhằng, các ví dụ định lượng tiếp theo dùng minimum degree t.

## 4. Bất biến của B-tree với minimum degree t

Với t ≥ 2, B-tree chuẩn theo định nghĩa minimum degree có các giới hạn:

| Thành phần | Số khóa | Số con nếu là nút trong |
| --- | ---: | ---: |
| Nút không phải root | Tối thiểu t − 1 | Tối thiểu t |
| Mọi nút | Tối đa 2t − 1 | Tối đa 2t |
| Root không phải lá | Tối thiểu 1 | Tối thiểu 2 |
| Root là lá | Có thể từ 0 đến 2t − 1 | 0 |

Các bất biến quan trọng:

1. Khóa trong mỗi nút được sắp tăng dần.
2. Nút trong có số con bằng số khóa cộng một.
3. Các khoảng khóa của con được phân chia bởi separator.
4. Mọi lá nằm trên cùng một độ sâu.
5. Mỗi nút không phải root đáp ứng giới hạn tối thiểu; không nút nào vượt giới hạn tối đa.

Ví dụ t = 2 thì một nút chứa từ 1 đến 3 khóa (ngoại lệ root được phép rỗng khi cây rỗng); nút trong có từ 2 đến 4 con. Khi nút đầy, thao tác chèn có thể **tách nút** để tạo chỗ.

## 5. B+ tree: dữ liệu tập trung ở các nút lá

**B+ tree** cũng là cây nhiều nhánh cân bằng, nhưng phân chia vai trò rõ hơn:

- **Nút trong:** giữ separator và con trỏ tới con để định tuyến.
- **Nút lá:** giữ khóa cùng bản ghi hoặc con trỏ tới bản ghi.
- **Liên kết lá:** các lá thường được nối theo thứ tự để quét tuần tự.

~~~text
                    [20 | 40 | 70]        (nút trong)
                   /     |     |     \
                  /      |     |      \
          [5,12] -> [20,31] -> [40,60] -> [70,95]
             (các nút lá có liên kết next)
~~~

Sơ đồ dùng quy ước separator là **khóa nhỏ nhất của cây con bên phải**. Một số cách cài đặt B+ tree dùng quy ước separator khác; điều quan trọng là cách tạo separator, điều kiện khoảng và phép chọn con phải thống nhất.

Với quy ước min-right:

- Con trái có khóa **nhỏ hơn** separator.
- Con phải có khóa **lớn hơn hoặc bằng** separator.
- Nếu key bằng separator ở nút trong, ta đi sang **con phải**.
- Dữ liệu thực sự được xác nhận tại **lá**.

Do đó B+ tree thường dùng upper bound tại nút trong để định tuyến, rồi lower bound tại lá để tìm record.

## 6. B-tree và B+ tree khác nhau ở đâu?

| Tiêu chí | B-tree | B+ tree |
| --- | --- | --- |
| Nơi lưu khóa dữ liệu | Có thể ở nút trong và lá | Bản ghi tập trung ở lá; nút trong giữ separator |
| Tìm thấy khóa ở nút trong | Có thể kết thúc ngay | Thường tiếp tục xuống lá |
| Khóa separator | Là khóa dữ liệu trong nút | Thường là giá trị phân cách được lấy từ dữ liệu ở lá |
| Liên kết lá | Không phải đặc điểm bắt buộc | Thường có liên kết next/prev |
| Range scan | Có thể duyệt có thứ tự qua cấu trúc cây | Thuận tiện nhờ đi xuống lá đầu rồi theo liên kết lá |
| Fan-out nút trong | Phụ thuộc kích thước khóa và record lưu cùng | Thường lớn hơn vì chỉ giữ separator và con trỏ |
| Mật độ bản ghi ở lá | Không nhất thiết mọi record đều ở lá | Toàn bộ record nằm ở lá |

**Không nên hiểu B-tree không hỗ trợ truy vấn khoảng.** B-tree vẫn có thể duyệt theo thứ tự hoặc tìm successor liên tiếp. B+ tree thường thuận tiện và có tính tuần tự tốt hơn vì các lá được liên kết, nên việc đọc nhiều bản ghi liên tiếp không phải quay lại root sau mỗi khóa.

## 7. Cây nhị phân cân bằng và cây nhiều nhánh khác nhau thế nào?

| Tiêu chí | AVL / Red–Black | B-tree | B+ tree |
| --- | --- | --- | --- |
| Khóa mỗi nút | Thường một khóa | Nhiều khóa | Nút trong nhiều separator; lá nhiều record |
| Số con | Tối đa 2 | Tối đa theo t | Tối đa theo fan-out |
| Cân bằng | Quy tắc AVL hoặc màu đỏ–đen | Tất cả lá cùng độ sâu | Tất cả lá cùng độ sâu |
| Chiều cao | O(log₂ n) | O(log_f n) | O(log_f n) |
| Tìm chính xác | So sánh một khóa mỗi nút | Tìm trong node rồi đi con | Định tuyến ở node trong, xác nhận tại lá |
| Quét khoảng | Inorder/successor | Duyệt theo thứ tự | Đi qua chuỗi lá |
| Mô hình thường gặp | Cấu trúc dữ liệu trong RAM | Lưu trữ theo trang | Index cơ sở dữ liệu, hệ thống lưu trữ |

Ký hiệu **f** là fan-out điển hình dùng để phân tích chiều cao. Không được lấy log₂ n cho mọi loại cây: một nút nhiều con có thể giảm đáng kể số tầng.

## 8. Vì sao fan-out lớn giảm chiều cao?

Giả sử mỗi nút trong có trung bình khoảng f con và cây cân bằng. Sau h tầng, số vị trí lá có thể tăng theo lũy thừa của f. Vì vậy:

\[
h=O(\log_f n).
\]

Ví dụ trực quan, bỏ qua các sai khác do nút gốc và mức lấp đầy:

| Fan-out f | Số nhánh tối đa tăng theo mỗi tầng |
| ---: | --- |
| 2 | Nhân đôi số nhánh mỗi tầng |
| 16 | Nhân 16 số nhánh mỗi tầng |
| 100 | Nhân 100 số nhánh mỗi tầng |
| 200 | Nhân 200 số nhánh mỗi tầng |

Nếu f = 100, một cây có hàng triệu khóa có thể chỉ cần vài tầng. Trong cây nhị phân, mỗi nút chỉ có tối đa hai con nên số tầng lớn hơn nhiều.

**Fan-out không phải càng lớn càng tốt trong mọi điều kiện.** Nút phải vừa kích thước trang hoặc khối mục tiêu; nếu quá lớn, chi phí tìm trong node, cache miss và lượng dữ liệu đọc không cần thiết có thể tăng.

## 9. Mô hình truy cập RAM và trang lưu trữ

Trong RAM, truy cập một con trỏ tới nút khác thường rẻ hơn nhiều so với đọc một trang từ SSD/HDD. Tuy vậy, các nút rải rác vẫn có thể gây cache miss và pointer chasing.

Trong cơ sở dữ liệu, một node B-tree/B+ tree thường được thiết kế gần bằng **một page**:

~~~text
Một trang index:
+-----------------------------------------+
| Header | Key 0 | Ptr 0 | Key 1 | Ptr 1   |
| Key 2 | Ptr 2 | ... | Key k | Ptr k     |
+-----------------------------------------+

Đọc một page có thể đưa nhiều separator vào RAM
trong cùng một lần I/O.
~~~

Một lần đọc trang có chi phí cao hơn nhiều phép so sánh CPU. Vì vậy cây nhiều nhánh giảm số lần đọc trang bằng cách lưu nhiều separator trong mỗi page. Với B+ tree, node trong không cần lưu payload đầy đủ của record nên có thể chứa nhiều separator hơn, tăng fan-out.

Đây là lý do B-tree/B+ tree không đơn giản là BST có thêm vài khóa: **bố trí vật lý và đơn vị I/O** là một phần quan trọng của thiết kế.

## 10. Tìm kiếm: đi qua bao nhiêu nút?

### Cây nhị phân cân bằng

Mỗi tầng so sánh key với một khóa tại nút. Nếu cân bằng, chiều cao O(log₂ n), nên tìm chính xác tốn O(log n) phép so sánh và truy cập nút.

### B-tree

Ở mỗi tầng:

1. Tìm vị trí key trong danh sách khóa của node.
2. Nếu bằng, trả về record.
3. Nếu không, chọn một con theo khoảng.

Với k khóa trong node, tìm tuyến tính tốn O(k), tìm nhị phân tốn O(log k). Số tầng O(log_f n).

### B+ tree

Ở mỗi nút trong, tìm separator và chọn con. Tới lá, tìm khóa dữ liệu. Vì bản ghi chỉ nằm ở lá, tìm kiếm thường đi hết chiều cao cây ngay cả khi key bằng một separator ở nút trong.

**Phân biệt số phép so sánh và số I/O:** binary search trong node có thể giảm so sánh CPU; số lần đọc trang chủ yếu phụ thuộc số tầng và việc page đã có trong cache hay chưa.

## 11. Chèn: rotation hay split?

Ba họ cây giữ cân bằng theo cách khác nhau:

| Cấu trúc | Khi chèn làm mất cân bằng/đầy | Cách sửa |
| --- | --- | --- |
| AVL | Chiều cao hai cây con chênh quá mức cho phép | Cập nhật chiều cao và quay đơn/kép |
| Red–Black | Xuất hiện hai nút đỏ liên tiếp hoặc xung đột màu | Recolor và tối đa hai rotation trong fix-up chèn |
| B-tree | Nút đầy, không còn chỗ cho separator mới | Split nút và đẩy khóa trung vị lên cha |
| B+ tree | Nút trong hoặc lá đầy | Split node; cập nhật/đẩy separator, record vẫn nằm ở lá |

Với cây nhị phân cân bằng, một rotation thay đổi một vùng nhỏ gồm vài nút. Với B-tree/B+ tree, một split tạo hai node từ một node đầy và có thể làm cha đầy; việc split có thể **lan lên root**.

## 12. Split trong B-tree

Theo minimum degree t, một nút đầy có **2t − 1 khóa**. Khi cần chèn vào nút đầy, thuật toán tách quanh khóa trung vị:

~~~text
Trước split (t = 2):

             [10 | 20 | 30]

Tách khóa giữa 20:

             20
            /  \
          [10] [30]
~~~

Khóa trung vị **được đưa lên cha**; hai phần còn lại trở thành hai nút con. Nếu nút đầy là root, tạo root mới với một separator và hai con, làm chiều cao tăng một tầng.

Trong một B-tree đầy đủ, split phải bảo toàn:

- Thứ tự khóa ở hai node mới.
- Các khoảng khóa mà cha phân chia.
- Số con bằng số khóa cộng một đối với node trong.
- Số khóa tối thiểu/tối đa theo t.
- Độ sâu lá bằng nhau.

Một cài đặt có thể split trước khi đi xuống một child đầy (top-down) hoặc xử lý overflow sau khi chèn (bottom-up); chi tiết thao tác khác nhau nhưng kết quả phải giữ cùng bất biến.

## 13. Split trong B+ tree

Trong B+ tree, **record không chuyển lên nút trong** như khóa trung vị của B-tree. Khi một lá đầy:

1. Chia các entry dữ liệu thành hai lá.
2. Giữ các entry dữ liệu ở lá.
3. Tạo hoặc cập nhật separator ở cha để phân chia hai lá.
4. Cập nhật liên kết next/prev giữa các lá.

~~~text
Trước:
Parent: [20]
          |
Leaf: [5, 10, 15, 20, 25] -> ...

Sau split minh họa:
Parent: [15 | ...]
          /       \
Leaf: [5,10] -> Leaf: [15,20,25] -> ...
~~~

Sơ đồ chỉ minh họa ý tưởng; điểm chia và separator chính xác phụ thuộc sức chứa và quy ước của triển khai. Với quy ước min-right, separator mới là **khóa nhỏ nhất ở lá phải**.

Nếu nút trong đầy, nó cũng có thể split và đẩy separator lên tầng cha. Vì vậy split có thể lan lên nhiều tầng; nếu root split, tạo root mới.

## 14. Xóa: mượn khóa hay gộp node?

Xóa cũng cần giữ số khóa tối thiểu và các bất biến khoảng.

### AVL / Red–Black

- Xóa nút BST theo quan hệ thứ tự.
- Cập nhật metadata chiều cao hoặc màu.
- AVL có thể cần cân bằng lại trên đường đi lên.
- Red–Black dùng các trường hợp fix-up sau xóa; logic phức tạp hơn fix-up chèn.

### B-tree

Nếu một node sau xóa có ít hơn t − 1 khóa, nó bị **underflow**. Có thể:

- **Mượn (redistribute/borrow):** lấy một khóa từ anh em có dư qua separator của cha.
- **Gộp (merge):** ghép node với anh em và kéo separator từ cha xuống.
- Nếu cha cũng thiếu khóa sau gộp, sửa tiếp lên trên.

### B+ tree

Leaf underflow có thể mượn record từ lá anh em hoặc gộp hai lá; sau đó cập nhật separator ở cha. Nếu node trong thiếu khóa/con, tiếp tục phân phối lại hoặc gộp theo quy tắc B+ tree.

**Không áp dụng nguyên xi thuật toán xóa của B-tree cho B+ tree.** Trong B+ tree, record ở lá và separator ở node trong có vai trò khác nhau; khi mượn/gộp, phải cập nhật separator theo quy ước min-right hoặc quy ước đã chọn.

## 15. Truy vấn khoảng và quét tuần tự

Giả sử cần lấy tất cả khóa trong khoảng [low, high], với q bản ghi phù hợp.

### Cây nhị phân cân bằng

Tìm nút đầu tiên không nhỏ hơn low rồi duyệt successor cho tới khi vượt high. Chi phí thường là **O(log n + q)** trong cây cân bằng.

### B-tree

Có thể tìm vị trí đầu tiên trong khoảng rồi duyệt inorder qua các khóa và cây con tiếp theo. Cần stack/đường đi để quay lại các node tổ tiên; cấu trúc không bắt buộc có liên kết lá riêng.

### B+ tree

Tìm lá chứa khóa đầu tiên ≥ low, rồi quét các entry ở lá và đi qua liên kết next. Dừng khi key > high.

~~~text
Range [25, 65]:

Root / internal
       |
       v
Leaf A [20, 31] -> Leaf B [40, 60] -> Leaf C [70, 95]
          lấy 31      lấy 40, 60       dừng tại 70
~~~

Với B+ tree, chi phí thường gồm O(h) lần đi qua index để tới lá đầu tiên, cộng số trang lá phải đọc và q record trả về. Nếu mỗi lá chứa khoảng L record, số trang lá quét xấp xỉ O(ceil(q/L)) khi dữ liệu nằm liên tục và không tính các trang đầu/cuối một phần. Liên kết lá giúp giảm chi phí định tuyến lặp lại cho từng record.

## 16. So sánh chi phí thời gian, bộ nhớ và I/O

Đặt:

- n: số khóa hoặc record.
- f: fan-out điển hình của B-tree/B+ tree.
- h: chiều cao cây.
- q: số record trả về trong truy vấn khoảng.

| Thao tác | Cây nhị phân cân bằng | B-tree | B+ tree |
| --- | --- | --- | --- |
| Tìm chính xác | O(log₂ n) | O(log_f n) node; tìm trong node thêm O(log f) so sánh nếu binary search | O(log_f n) node; xác nhận record ở lá |
| Chèn | O(log n), có rotation/recolor | O(log_f n) tầng, có thể split lan lên | O(log_f n) tầng, split lá/node trong |
| Xóa | O(log n), fix-up tùy loại | O(log_f n) tầng, borrow/merge | O(log_f n) tầng, borrow/merge và cập nhật separator |
| Duyệt toàn bộ theo thứ tự | O(n) | O(n) | O(n), thuận tiện qua linked leaves |
| Range query | Thường O(log n + q) | Tìm đầu khoảng rồi duyệt có thứ tự | Tìm lá đầu, quét lá; O(h + q) theo record cộng chi phí trang |
| Bộ nhớ cấu trúc | O(n) nút, mỗi nút ít con trỏ | O(n) dữ liệu + metadata nhiều khóa/con | O(n) dữ liệu lá + separator/con trỏ |
| I/O trang | Có thể nhiều lần truy cập node rời rạc | Ít tầng nhờ fan-out | Ít tầng; range scan tuần tự qua lá |

Các biểu thức về node/page là mô hình tiệm cận. Số lần đọc đĩa thực tế còn phụ thuộc cache, kích thước page, buffer pool, layout, mức đầy của node và việc có phải đọc record ngoài trang index hay không.

## 17. Ví dụ chọn cấu trúc theo bài toán

### Trường hợp A: map trong RAM, thường tìm và cập nhật từng khóa

Một ứng dụng giữ vài trăm nghìn đối tượng trong bộ nhớ, cần tìm theo key, chèn/xóa, lấy phần tử nhỏ nhất/lớn nhất và duyệt theo thứ tự.

**AVL hoặc Red–Black tree** thường phù hợp. Mỗi node ít khóa, đường tìm được giới hạn O(log n), và thao tác predecessor/successor thuận tiện. Nếu không cần thứ tự, hash map có thể là lựa chọn đơn giản hơn.

### Trường hợp B: index trên SSD/HDD

Một cơ sở dữ liệu lưu hàng triệu record và cần tìm theo khóa. Mỗi lần đọc page có chi phí đáng kể; đọc nhiều separator trong cùng một page là lợi thế.

**B-tree hoặc B+ tree** thường phù hợp hơn BST nhị phân vì fan-out cao giảm số tầng/page access. B+ tree đặc biệt phổ biến khi cần quét theo khoảng và lưu record ở lá.

### Trường hợp C: truy vấn khoảng liên tục

Một hệ thống cần lấy tất cả đơn hàng theo created_at trong một ngày, sắp theo thời gian.

**B+ tree** phù hợp vì có thể tìm lá đầu tiên rồi đi qua các lá kế tiếp. Hash map không giữ thứ tự thời gian; heap không hỗ trợ quét mọi khóa trong một khoảng một cách trực tiếp.

### Trường hợp D: dữ liệu nhỏ và chỉ cần duyệt tuần tự

Nếu dữ liệu vừa RAM, ít thay đổi và thường xuyên duyệt tuần tự, một **mảng đã sắp xếp** có thể đơn giản và tiết kiệm overhead hơn cả ba loại cây. Tìm kiếm nhị phân O(log n), duyệt O(n), nhưng chèn giữa mảng có thể cần dịch O(n) phần tử.

## 18. Những yếu tố triển khai ảnh hưởng lựa chọn

### Kích thước khóa và bản ghi

Node B-tree/B+ tree có kích thước page cố định hoặc mục tiêu. Khóa dài, con trỏ lớn hoặc record lưu trực tiếp trong node làm giảm số entry mỗi page và giảm fan-out. B+ tree thường tăng fan-out node trong bằng cách chỉ lưu separator ngắn và con trỏ con.

### Cache và bố trí bộ nhớ

Cây nhị phân có thể cần nhiều lần dereference con trỏ giữa các node phân tán. Một node nhiều khóa được lưu liên tục có thể tận dụng cache tốt hơn khi tìm trong node. Tuy nhiên, tìm nhị phân cũng có bước nhảy chỉ số; với node rất nhỏ, quét tuyến tính đôi khi có lợi.

### Cập nhật và ghi đĩa

Split/merge trong B-tree/B+ tree có thể ghi nhiều page và cập nhật cha. Hệ thống lưu trữ cần log, khóa/latch, cơ chế phục hồi và xử lý đồng thời. Rotation của cây trong RAM thường chỉ thay một vùng con trỏ nhỏ, nhưng nếu cấu trúc được lưu bền vững thì vẫn cần cơ chế ghi nhất quán.

### Phân phối khóa

AVL/Red–Black bảo đảm chiều cao dù khóa đến theo thứ tự tăng dần. B-tree/B+ tree cũng giữ cân bằng bằng split/merge và điều kiện lá cùng độ sâu. Cả ba đều cần comparator nhất quán; khóa thay đổi sau khi chèn có thể phá bất biến thứ tự.

## 19. Kiểm tra bất biến và lỗi thường gặp

### Checklist xác minh cấu trúc

| Loại cây | Điều kiện nên kiểm tra |
| --- | --- |
| AVL | BST order; chiều cao từng nút; balance factor nằm trong giới hạn; parent pointer |
| Red–Black | BST order; root đen; NIL đen; không đỏ–đỏ; black-height đồng nhất |
| B-tree | Keys tăng; node trong k khóa có k+1 con; giới hạn min/max; khoảng con đúng; mọi lá cùng độ sâu |
| B+ tree | Separator tăng; số con phù hợp; khoảng theo quy ước separator; record ở lá; lá cùng độ sâu; liên kết lá đúng thứ tự |

### Lỗi thường gặp

| Sai lầm | Hậu quả | Cách tránh |
| --- | --- | --- |
| Xem B-tree và B+ tree là cùng một cách lưu record | Tìm kiếm và split xử lý sai | Xác định rõ record nằm ở node nào |
| Nghĩ cây nhị phân cân bằng luôn có fan-out như B-tree | Đánh giá sai số tầng/page | So sánh số con tối đa mỗi node |
| Dùng O(log₂ n) cho B-tree | Không phản ánh fan-out lớn | Dùng O(log_f n) |
| Dùng B+ separator equality đi nhánh trái với min-right | Bỏ sót record ở con phải | Dùng upper bound ở node trong |
| Đưa record lên node trong khi split B+ leaf | Làm mất bản ghi hoặc sai semantics | Giữ record ở lá, cập nhật separator |
| Quên nối lại leaf next sau split/merge | Range scan bỏ sót hoặc lặp record | Cập nhật cả prev/next |
| Nghĩ B-tree không hỗ trợ range query | Bỏ qua duyệt inorder/successor | Phân tích chi phí traversal thực tế |
| Chỉ đo số phép so sánh | Bỏ qua I/O trang và cache | Đo page reads/writes cùng CPU |
| Chọn fan-out lớn nhất có thể | Node có thể quá lớn, tìm trong node tốn kém | Thiết kế theo page size và record layout |
| Quên quy tắc khóa trùng | Separator và tìm kiếm không nhất quán | Dùng unique key, composite key hoặc nhóm duplicate |
| Không kiểm tra parent/child và độ sâu lá | Cây hỏng dù tìm vài khóa vẫn có vẻ đúng | Validate toàn bộ bất biến |

### Chọn B-tree hay B+ tree?

- Chọn **B-tree** khi mô hình dữ liệu và triển khai muốn lưu record ngay tại các nút trong lẫn lá; tìm thấy separator có thể kết thúc sớm.
- Chọn **B+ tree** khi cần dải khóa/range scan, muốn nút trong gọn để tăng fan-out, và dữ liệu có thể được duyệt tuần tự qua liên kết lá.
- Chọn **BST tự cân bằng** khi dữ liệu chủ yếu ở RAM, mỗi nút ít khóa và cần thao tác theo thứ tự.
- Chọn **hash map** khi chỉ cần tra cứu chính xác, không cần thứ tự hay truy vấn khoảng.

## 20. Quy trình lựa chọn và câu hỏi tự kiểm tra

Khi chọn giữa B-tree, B+ tree và cây nhị phân cân bằng:

1. **Xác định nơi lưu dữ liệu:** RAM, SSD/HDD hay hệ thống lưu trữ theo page.
2. **Xác định kiểu truy vấn:** tìm chính xác, min/max, predecessor/successor, range scan hay duyệt toàn bộ.
3. **Xác định kích thước node:** khóa, value, con trỏ và page size quyết định fan-out.
4. **Chọn nơi lưu record:** node trong và lá (B-tree), hay tập trung ở lá (B+ tree).
5. **Chọn cơ chế cân bằng:** AVL/Red–Black dùng height/color và rotation; B-tree/B+ tree dùng split, borrow, merge.
6. **Định nghĩa khóa trùng và separator:** đặc biệt là equality đi nhánh nào.
7. **Tính chi phí theo mô hình thật:** CPU comparisons, số tầng, page I/O, cache và lượng record trả về.
8. **Kiểm tra bất biến sau cập nhật:** không chỉ kiểm tra vài phép tìm thành công.

### Câu hỏi tự kiểm tra

1. Vì sao AVL/Red–Black thường phù hợp với map trong RAM, còn B-tree/B+ tree phù hợp với index theo page?
2. Một nút B-tree có k khóa phân biệt cần bao nhiêu con nếu là nút trong?
3. Với minimum degree t = 3, một nút không phải root có tối thiểu và tối đa bao nhiêu khóa?
4. B+ tree đặt record ở đâu và node trong dùng khóa để làm gì?
5. Với separator min-right, tại sao key bằng separator phải đi con phải?
6. Vì sao B-tree có thể kết thúc tìm khi gặp khóa ở node trong, còn B+ tree thường phải tới lá?
7. Tại sao fan-out cao giúp giảm số tầng và page access?
8. Split B-tree khác split lá B+ tree ở việc xử lý khóa trung vị/separator như thế nào?
9. Vì sao liên kết lá làm B+ tree thuận tiện cho range scan?
10. Cây nhị phân cân bằng và B+ tree có cùng độ phức tạp tiệm cận tìm kiếm nhưng chi phí thực tế khác nhau ra sao?
11. Khi nào một mảng đã sắp xếp có thể tốt hơn cả ba loại cây?
12. Những bất biến nào cần xác minh sau khi chèn hoặc xóa trong từng loại cây?

**Ghi nhớ:** **AVL/Red–Black** là cây nhị phân, mỗi nút thường giữ một khóa và cân bằng bằng height/color cùng rotation. **B-tree** lưu nhiều khóa trong một node, record có thể nằm cả ở node trong và lá; **B+ tree** tập trung record ở lá, dùng separator ở node trong và thường liên kết các lá để range scan. Fan-out cao làm chiều cao giảm về **O(log_f n)** và giảm số page access, còn cây nhị phân cân bằng giữ chiều cao **O(log₂ n)**. Chọn cấu trúc theo **mô hình lưu trữ, loại truy vấn, kích thước trang, chi phí cập nhật và bất biến cần duy trì**, không chỉ dựa vào một ký hiệu Big-O.
