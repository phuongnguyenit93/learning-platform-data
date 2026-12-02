# Bản đồ thuật ngữ: phần tử, nút, liên kết, khóa và chỉ mục

Khi học cấu trúc dữ liệu, cùng một đối tượng có thể được gọi là **phần tử** trong mảng, nằm bên trong một **nút** của danh sách liên kết, được tìm qua một **khóa** của bảng băm, hoặc có quan hệ với đối tượng khác qua một **liên kết** của đồ thị. Các từ này chỉ những vai trò khác nhau; dùng lẫn lộn sẽ dẫn đến hiểu sai cách truy cập, cập nhật và đánh giá độ phức tạp.

Bài học thuộc phần **Tổng quan** của module **COMPUTER_SCIENCE_DATA_STRUCTURES**. Mục đích là xây dựng nền tảng để đọc, thiết kế và lựa chọn mảng, danh sách liên kết, stack, queue, bảng băm và đồ thị. Ngoài định nghĩa, ta sẽ liên hệ mỗi thuật ngữ với thao tác, bất biến và chi phí thời gian/bộ nhớ.

## 1. Nhìn toàn cảnh: năm câu hỏi khác nhau

| Thuật ngữ | Trả lời câu hỏi | Ví dụ điển hình | Điều cần nhớ |
| --- | --- | --- | --- |
| **Phần tử** (*element*) | Dữ liệu nào thuộc tập hợp? | Số 20 trong mảng [10, 20, 30] | Chỉ dữ liệu được lưu hoặc một mục của tập hợp, không quy định cách bố trí trong bộ nhớ. |
| **Nút** (*node*) | Đơn vị nào biểu diễn một vị trí/đối tượng trong cấu trúc? | Một nút chứa giá trị 20 và tham chiếu đến nút kế tiếp | Nút có thể chứa dữ liệu cùng thông tin cấu trúc như các tham chiếu. |
| **Liên kết** (*link/edge*) | Các nút liên hệ với nhau thế nào? | Tham chiếu **next** trong danh sách; cạnh A → B trong đồ thị | Có thể là tham chiếu trong cài đặt hoặc quan hệ logic trong mô hình. |
| **Khóa** (*key*) | Dựa vào định danh nào để tìm một mục? | Mã sản phẩm "SP-02" trong bảng băm | Khóa dùng để nhận diện/tra cứu; không mặc nhiên là vị trí. |
| **Chỉ mục** (*index*) | Mục nằm ở vị trí nào, hoặc cấu trúc phụ trợ nào dẫn đến mục? | Vị trí 1 trong mảng; chỉ mục tra cứu trong cơ sở dữ liệu | Nghĩa phụ thuộc ngữ cảnh: vị trí của dãy khác với cấu trúc lập chỉ mục. |

Một cách ghi nhớ là tách thành ba lớp:

- **Dữ liệu:** phần tử hay giá trị đang được quản lý.
- **Tổ chức và quan hệ:** nút cùng các liên kết tạo nên hình dạng của cấu trúc.
- **Truy cập:** chỉ mục định vị theo vị trí; khóa định vị theo định danh. Một cấu trúc có thể dùng cả hai.

Đây là **vai trò khái niệm**, không phải năm loại đối tượng luôn tách biệt. Chẳng hạn một mục trong bảng băm có thể được gọi là phần tử của bảng, chứa cặp khóa–giá trị, và được cài đặt bằng một nút trong danh sách xử lý xung đột.

## 2. Phần tử: cái gì đang được lưu?

**Phần tử** là một mục dữ liệu thuộc một cấu trúc chứa nhiều mục. Tùy cấu trúc, phần tử có thể là số, chuỗi, đối tượng, cặp khóa–giá trị hoặc tham chiếu đến đối tượng.

~~~text
Mảng điểm:
Chỉ mục     0    1    2
           ┌────┬────┬────┐
Phần tử    │ 10 │ 20 │ 30 │
           └────┴────┴────┘
~~~

Trong hình, **20 là phần tử** và **1 là chỉ mục** của vị trí đang chứa 20 (theo quy ước bắt đầu từ 0). Nếu mảng có hai phần tử đều bằng 20, hai lần xuất hiện vẫn là hai vị trí phần tử khác nhau; **bằng nhau về giá trị không có nghĩa là cùng một vị trí**.

Thuật ngữ “phần tử” còn xuất hiện trong những cấu trúc khác:

- Với **stack**, phần tử ở đỉnh là mục được lấy ra trước theo nguyên tắc *vào sau, ra trước* (LIFO).
- Với **queue**, phần tử ở đầu hàng đợi là mục được lấy ra trước theo nguyên tắc *vào trước, ra trước* (FIFO).
- Với **bảng băm**, một mục có thể được xem là phần tử của tập cặp khóa–giá trị.
- Với **đồ thị**, “phần tử” là từ chung; khi nói chính xác về cấu trúc, thường dùng **đỉnh/nút** và **cạnh**.

Điểm quan trọng: biết một giá trị là “phần tử” chưa đủ để suy ra tốc độ tìm kiếm nó. Truy cập phần tử thứ *i* của mảng thường là O(1), còn tìm phần tử có **giá trị** bằng 20 trong mảng chưa sắp xếp thường phải duyệt O(n).

## 3. Nút: đơn vị cấu tạo có thể mang dữ liệu và quan hệ

**Nút** là đơn vị dùng để biểu diễn cấu trúc như danh sách liên kết, cây hoặc đồ thị. Trong danh sách liên kết đơn, một nút thường chứa hai thành phần:

1. **value/data:** giá trị hoặc đối tượng cần lưu.
2. **next:** tham chiếu đến nút kế tiếp, hoặc giá trị rỗng nếu kết thúc.

~~~text
head
 │
 ▼
┌───────────┐      ┌───────────┐      ┌───────────┐
│ value: A  │      │ value: B  │      │ value: C  │
│ next: ────┼─────►│ next: ────┼─────►│ next: ∅   │
└───────────┘      └───────────┘      └───────────┘
~~~

Hình trên có **ba nút**. A, B, C là **giá trị của các phần tử** do các nút nắm giữ; mũi tên là liên kết. Biến **head** trỏ đến nút đầu tiên, không phải là một phần tử mới.

Không nên đồng nhất **nút** với **giá trị**: hai nút khác nhau vẫn có thể chứa cùng giá trị A. Khi thay nút hoặc đổi liên kết, hình dạng của danh sách thay đổi dù giá trị trong các nút không đổi.

Khái niệm nút cũng thay đổi theo loại cấu trúc:

- **Danh sách liên kết đôi:** nút có thể có cả **prev** và **next**.
- **Cây:** nút có thể có tham chiếu đến các nút con và đôi khi nút cha; nút gốc gọi là **root**.
- **Đồ thị:** nút thường gọi là **đỉnh** (*vertex*). Một đỉnh có thể được nhận diện bằng ID và kết nối thông qua danh sách kề hoặc ma trận kề; không bắt buộc tồn tại một đối tượng chứa trường **next**.

Vì thế, “một nút có trường next” là mô tả **một cách cài đặt danh sách liên kết**, không phải định nghĩa chung cho mọi nút.

## 4. Liên kết: mối nối giữa các nút

Trong **danh sách liên kết**, liên kết thường là một **tham chiếu/con trỏ** lưu trong nút. Nó cho phép đi từ nút hiện tại đến nút khác.

~~~text
Danh sách đơn:       A ──next──► B ──next──► C
Danh sách đôi:       A ◄──────► B ◄──────► C
Đồ thị có hướng:     A ───────► B
Đồ thị vô hướng:     A ──────── B
~~~

Trong **đồ thị**, quan hệ tương ứng thường gọi chính xác là **cạnh** (*edge*). Cạnh có thể có hướng hoặc vô hướng, có thể mang trọng số (ví dụ thời gian đi từ A đến B). Cạnh là **quan hệ trong mô hình**; cài đặt cạnh có thể dùng danh sách kề, tập cặp đỉnh, hoặc ma trận, nên không nhất thiết là một con trỏ vật lý.

Liên kết quyết định điều gì có thể được duyệt trực tiếp. Nếu đã giữ tham chiếu đến một nút trong danh sách liên kết đơn, ta có thể đi đến nút tiếp theo qua **next**; nhưng muốn tìm nút thứ *k* từ **head** thường phải lần theo các liên kết, tốn O(k), tối đa O(n).

### Bất biến của liên kết

**Bất biến** (*invariant*) là điều kiện phải được duy trì để cấu trúc hợp lệ sau mỗi thao tác. Ví dụ:

- Với danh sách liên kết đơn **không vòng**, các liên kết từ **head** phải dẫn tới chuỗi nút kết thúc ở **next = rỗng**.
- Khi chèn nút X vào giữa A và B, phải bảo đảm **A.next → X** và **X.next → B**. Bỏ sót một trong hai có thể làm đứt chuỗi hoặc mất khả năng truy cập B.
- Với danh sách liên kết đôi, nếu **A.next = B** thì thường phải có **B.prev = A**.
- Với đồ thị quản lý tập đỉnh tường minh, các đầu mút của cạnh phải là đỉnh hợp lệ theo quy tắc của đồ thị đó.

Các cấu trúc như danh sách vòng hoặc đồ thị có chu trình **cố ý có vòng**; bất biến “phải đến nút rỗng” không áp dụng cho chúng. Cần nêu rõ loại cấu trúc trước khi kiểm tra bất biến.

## 5. Khóa: định danh dùng để tra cứu

**Khóa** là giá trị dùng để nhận diện và tra cứu mục trong một ánh xạ (*map/dictionary*). Mỗi khóa là duy nhất **trong phạm vi một map** theo quy tắc so sánh khóa của map đó; các giá trị tương ứng có thể trùng nhau.

~~~text
Map: mã sản phẩm ──► tồn kho
     "SP-01"     ──► 10
     "SP-02"     ──►  5
     "SP-03"     ──► 10

Khóa: "SP-02"       Giá trị: 5
~~~

Trong ví dụ, **"SP-02" là khóa**, còn **5 là giá trị**. Giá trị 10 xuất hiện hai lần vẫn hợp lệ vì chúng gắn với hai khóa khác nhau.

Ở **bảng băm** (*hash table*), hàm băm biến khóa thành mã băm, từ đó cách cài đặt xác định một vị trí hoặc nhóm chứa (*bucket*) để tìm mục. Hai khóa khác nhau **có thể rơi vào cùng bucket**; hiện tượng này gọi là *xung đột băm* (*collision*). Bảng băm vẫn phải phân biệt chúng bằng quy tắc bằng nhau của khóa và cơ chế xử lý xung đột.

~~~text
Khóa "SP-01" ─► hàm băm ─► bucket 2 ─► so sánh khóa ─► giá trị 10
Khóa "SP-02" ─► hàm băm ─► bucket 5 ─► so sánh khóa ─► giá trị  5
~~~

Đừng suy ra rằng **khóa = mã băm = chỉ mục bucket**: đó là ba thứ khác nhau. Khóa là dữ liệu nhận diện do chương trình cung cấp; mã băm là kết quả tính toán; chỉ mục bucket là chi tiết tổ chức bên trong một cách cài đặt bảng băm.

Một số lưu ý thực hành:

- Thường cần khóa ổn định trong thời gian nó được dùng để tra cứu. Với cấu trúc dựa trên băm, thay đổi phần tham gia tính hash/so sánh của khóa sau khi thêm vào bảng có thể phá khả năng tìm lại.
- Đặt cùng một khóa lần nữa trong map thường **cập nhật/thay thế** giá trị cũ, tùy API; không tạo hai mục độc lập có cùng khóa.
- Một **khóa chính** trong cơ sở dữ liệu và một **khóa** của map có ý tưởng chung là nhận diện, nhưng các hệ thống có quy tắc và ràng buộc riêng.

## 6. Chỉ mục: vị trí hoặc cấu trúc hỗ trợ tìm kiếm

Từ **chỉ mục** (*index*) có ít nhất ba cách dùng cần phân biệt.

### 6.1. Chỉ mục vị trí trong mảng/dãy

Với mảng dùng chỉ mục bắt đầu từ 0:

~~~text
Giá trị:    [  A  ,  B  ,  C  ]
Chỉ mục:       0     1     2
~~~

**Chỉ mục 1** có nghĩa “vị trí thứ hai”, không có nghĩa “phần tử mang mã định danh 1”. Thêm một phần tử vào đầu dãy sẽ làm các vị trí phía sau dịch chuyển:

~~~text
Trước khi chèn:  [A, B, C]      B ở chỉ mục 1
Sau khi chèn:    [X, A, B, C]   B ở chỉ mục 2
~~~

Tính chất truy cập trực tiếp theo vị trí giúp mảng thường đọc/ghi mục ở chỉ mục hợp lệ trong O(1). Nhưng chèn/xóa giữa mảng động thường cần dời các mục, tốn O(n). Phần lớn ngôn ngữ phổ biến bắt đầu từ 0, song không nên giả định mọi API đều vậy.

### 6.2. Chỉ mục bucket bên trong bảng băm

Một cách cài đặt bảng băm có thể dùng **chỉ mục bucket** để định vị vùng chứa mục. Chỉ mục này phụ thuộc dung lượng và cách tổ chức bảng; khi bảng tăng kích thước và phân bố lại các mục, bucket của một khóa có thể đổi **dù khóa vẫn y nguyên**. Mã nguồn ứng dụng thông thường chỉ nên dựa vào API tra cứu theo khóa.

### 6.3. Chỉ mục tra cứu trong cơ sở dữ liệu

Trong cơ sở dữ liệu, “tạo index cho cột mã sản phẩm” thường là **xây một cấu trúc phụ trợ** (ví dụ cây B+) giúp truy vấn nhanh hơn trong những trường hợp phù hợp. Nó không đồng nghĩa lấy phần tử ở vị trí *i* của mảng. Chỉ mục phụ trợ sử dụng thêm bộ nhớ và có chi phí bảo trì khi dữ liệu đổi.

**Quy tắc phân biệt:** “mục thứ mấy?” thường nói về **chỉ mục vị trí**; “mục có mã nào?” nói về **khóa**; “dùng cấu trúc nào để tra cứu nhanh?” có thể nói về **chỉ mục tìm kiếm**.

## 7. Một ví dụ xuyên suốt: quản lý sản phẩm

Giả sử cửa hàng quản lý sản phẩm có **mã SKU**, **tên** và **số lượng tồn**. Cùng dữ liệu này có thể xuất hiện trong nhiều cấu trúc:

~~~python
products = [
    {"sku": "SP-01", "name": "Bút", "stock": 10},
    {"sku": "SP-02", "name": "Vở", "stock": 5},
]

# Mảng/list: chỉ mục 1 định vị phần tử thứ hai.
second_product = products[1]
assert second_product["sku"] == "SP-02"

# Dictionary (thường triển khai bằng bảng băm):
# SKU đóng vai trò khóa, đối tượng sản phẩm đóng vai trò giá trị.
by_sku = {product["sku"]: product for product in products}
notebook = by_sku["SP-02"]
assert notebook["name"] == "Vở"

# Danh sách liên kết đơn: nút giữ dữ liệu và tham chiếu next.
class Node:
    def __init__(self, value, next_node=None):
        self.value = value
        self.next = next_node

head = Node(products[0], Node(products[1]))
assert head.next.value["sku"] == "SP-02"

# Đồ thị gợi ý: cạnh SP-01 -> SP-02 nghĩa là
# khi xem SP-01, hệ thống có thể gợi ý SP-02.
recommendations = {
    "SP-01": ["SP-02"],
    "SP-02": [],
}
~~~

Đối chiếu từng thuật ngữ trong ví dụ:

| Câu hỏi | Đáp án | Vai trò |
| --- | --- | --- |
| Đối tượng sản phẩm thứ hai trong **products** là gì? | Đối tượng có SKU "SP-02" | **Phần tử** của list |
| Vì sao đọc được **products[1]**? | **1** xác định vị trí thứ hai | **Chỉ mục** của list |
| **head.next** trỏ đến đâu? | Nút thứ hai, chứa đối tượng "SP-02" | **Nút** và **liên kết** |
| Vì sao tra cứu được **by_sku["SP-02"]**? | Chuỗi "SP-02" định danh mục trong dictionary | **Khóa** |
| **recommendations["SP-01"]** chứa "SP-02" nghĩa là gì? | Có quan hệ gợi ý có hướng từ SP-01 đến SP-02 | **Cạnh** trong đồ thị; các SKU là ID đỉnh |

Lưu ý: ở ví dụ Python này, **products** và **by_sku** cùng tham chiếu đến các đối tượng sản phẩm. Nếu chèn/xóa sản phẩm trong **products**, dictionary **không tự bổ sung/xóa khóa tương ứng**; chương trình phải duy trì tính đồng bộ nếu muốn dùng cả hai làm chỉ mục tra cứu. Đây là một bất biến ở cấp ứng dụng.

## 8. Thuật ngữ liên quan đến thao tác và độ phức tạp

Cùng là “tìm một phần tử”, chi phí phụ thuộc **đường truy cập**:

| Cấu trúc và tác vụ | Thông tin dùng để truy cập | Độ phức tạp thời gian điển hình | Giải thích |
| --- | --- | --- | --- |
| Mảng: đọc phần tử ở vị trí *i* | **Chỉ mục** | O(1) | Có thể định vị trực tiếp khi chỉ mục hợp lệ. |
| Mảng chưa sắp xếp: tìm giá trị *x* | **Giá trị phần tử** | O(n) | Có thể phải so sánh từng phần tử. |
| Mảng động: chèn/xóa ở giữa | **Chỉ mục** | O(n) | Thường phải dịch chuyển các phần tử sau vị trí tác động. |
| Danh sách liên kết đơn: tìm nút thứ *i* từ đầu | **Liên kết next** | O(n) | Phải đi lần lượt từ **head**. |
| Danh sách liên kết: chèn sau nút **đã biết** | **Tham chiếu nút** | O(1) | Chỉ thay một số liên kết; chưa tính thời gian tìm nút. |
| Bảng băm: tra cứu giá trị theo khóa | **Khóa** | O(1) trung bình/kỳ vọng; có thể O(n) trường hợp xấu | Phụ thuộc phân bố băm, xung đột và cách cài đặt. |
| Đồ thị lưu bằng danh sách kề: duyệt BFS/DFS toàn bộ | **Đỉnh và cạnh** | O(V + E) | Mỗi đỉnh/cạnh được xử lý số lần hữu hạn; V là số đỉnh, E là số cạnh. |

Các mốc trên mô tả **cách cài đặt và giả định thông dụng**, không phải cam kết cho mọi thư viện. Độ phức tạp bộ nhớ cũng quan trọng: mảng lưu dữ liệu theo vị trí, danh sách liên kết thường cần thêm tham chiếu trên mỗi nút, bảng băm thường cần dung lượng phụ để quản lý bucket, và đồ thị có thể lưu cạnh bằng danh sách kề O(V + E) hoặc ma trận kề O(V²).

Stack và queue chủ yếu mô tả **quy tắc thao tác**: stack có **push/pop** trên đỉnh; queue có **enqueue/dequeue** tại cuối/đầu. Chúng có thể được cài bằng mảng hoặc danh sách liên kết, nên “phần tử” vẫn là dữ liệu, còn “nút” hay “chỉ mục đầu/cuối” tùy cách cài đặt.

## 9. Những nhầm lẫn cần tránh

| Phát biểu dễ nhầm | Cách hiểu đúng |
| --- | --- |
| “Nút chính là giá trị.” | Nút là đơn vị cấu trúc; giá trị là dữ liệu mà nút chứa. |
| “Mọi phần tử đều có một nút.” | Mảng thông thường quản lý phần tử theo vị trí; không nhất thiết có đối tượng nút riêng. |
| “Khóa chính là chỉ mục.” | Khóa định danh một mục; chỉ mục vị trí định vị mục trong dãy. Bảng băm có thể dùng bucket index **nội bộ**. |
| “Hai khóa băm giống nhau là cùng một khóa.” | Xung đột băm có thể xảy ra giữa hai khóa khác nhau; vẫn phải kiểm tra bằng nhau của khóa. |
| “Cạnh đồ thị luôn là con trỏ.” | Cạnh là quan hệ logic; cách lưu có thể là danh sách kề, ma trận kề hoặc cấu trúc khác. |
| “Tìm bằng khóa và tìm bằng giá trị có cùng độ phức tạp.” | Tìm bằng khóa trong bảng băm thường O(1) trung bình; tìm giá trị trong mảng chưa sắp xếp thường O(n). |
| “Chèn một phần tử không ảnh hưởng các chỉ mục cũ.” | Chèn/xóa trong dãy có thể làm đổi chỉ mục của nhiều phần tử. |

## 10. Cách dùng đúng thuật ngữ khi giải bài toán

Khi đọc hoặc thiết kế một cấu trúc dữ liệu, hãy tự đặt lần lượt bốn câu hỏi:

1. **Dữ liệu cần lưu là gì?** Đó là giá trị/phần tử: số, bản ghi sinh viên, sản phẩm hay sự kiện.
2. **Các mục được tổ chức và kết nối ra sao?** Có nút và liên kết như danh sách/cây, hay đỉnh và cạnh như đồ thị? Cần duy trì bất biến nào?
3. **Mình có thông tin gì để truy cập?** Biết vị trí *i* thì dùng chỉ mục; biết mã ID/SKU thì dùng khóa; cần đi theo quan hệ thì duyệt liên kết/cạnh.
4. **Tác vụ nào diễn ra thường xuyên?** Truy cập theo vị trí, tìm theo khóa, chèn ở giữa, lấy ở đầu/cuối hay duyệt quan hệ? Từ đó so sánh thời gian và bộ nhớ.

Ví dụ: yêu cầu “lấy sinh viên **thứ ba** trong danh sách” nghiêng về **chỉ mục**; “lấy sinh viên **có mã SV123**” nghiêng về **khóa**; “tìm tất cả bạn bè có thể đi đến từ SV123” liên quan **đỉnh và cạnh của đồ thị**; “chèn sau nút đang giữ” liên quan **nút và liên kết**. Nêu đúng thuật ngữ là bước đầu để chọn đúng cấu trúc.

**Ghi nhớ:** *Phần tử* cho biết **cái gì** được lưu; *nút* và *liên kết* mô tả **cách các đơn vị cấu trúc nối với nhau**; *khóa* cho biết **định danh nào** dùng để tìm; *chỉ mục* chỉ **vị trí trong dãy** hoặc **cấu trúc phục vụ tra cứu** theo từng ngữ cảnh. Luôn gắn thuật ngữ với thao tác và bất biến cụ thể thay vì dùng chúng như các từ đồng nghĩa.
