# Cấu trúc dữ liệu là gì và vấn đề tổ chức dữ liệu để làm gì?

> **Học phần:** COMPUTER_SCIENCE_DATA_STRUCTURES  
> **Phạm vi:** Xây dựng nền tảng cấu trúc dữ liệu qua mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị; tìm hiểu bất biến, thao tác, độ phức tạp thời gian và bộ nhớ để chọn cấu trúc phù hợp với bài toán.  
> **Chương:** Tổng quan

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích **cấu trúc dữ liệu** là gì, phân biệt dữ liệu, cấu trúc dữ liệu, kiểu dữ liệu trừu tượng và thuật toán.
2. Chỉ ra vì sao cùng một tập dữ liệu có thể cần nhiều cách tổ chức khác nhau tùy thao tác cần thực hiện.
3. Mô tả vai trò của **bất biến (invariant)** và các thao tác như truy cập, tìm kiếm, chèn, xóa, duyệt.
4. Đọc được các đánh đổi cơ bản về **thời gian**, **bộ nhớ** và **thứ tự dữ liệu**, từ đó bước đầu chọn mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap hoặc đồ thị.

## 1. Có dữ liệu chưa có nghĩa là sử dụng dữ liệu hiệu quả

Giả sử một hệ thống quản lý 100.000 sản phẩm. Mỗi sản phẩm có mã, tên, giá và trạng thái tồn kho. Lưu tất cả sản phẩm vào một danh sách đã giúp hệ thống **giữ được thông tin**, nhưng các yêu cầu sau lại có tính chất rất khác nhau:

- Hiển thị lần lượt tất cả sản phẩm.
- Tìm ngay sản phẩm có mã **SP-1042**.
- Thêm sản phẩm mới hoặc xóa sản phẩm cũ.
- Lấy sản phẩm có **giá thấp nhất**.
- Xử lý yêu cầu nhập kho theo **thứ tự đến trước, xử lý trước**.
- Tìm các sản phẩm có mối liên hệ thay thế hoặc thường được mua cùng nhau.

Nếu chỉ lưu sản phẩm thành một danh sách không có chỉ mục, hệ thống thường phải kiểm tra từng phần tử để tìm mã sản phẩm. Để xử lý nhiều yêu cầu tra cứu mã, ta có thể lập thêm **bảng băm** ánh xạ mã sang sản phẩm. Để liên tục lấy phần tử có độ ưu tiên cao nhất, một **heap** có thể phù hợp. Để biểu diễn quan hệ giữa các sản phẩm, ta có thể dùng **đồ thị**.

Điểm cốt lõi: **tổ chức dữ liệu là quyết định cách truy cập và thay đổi dữ liệu**, không chỉ quyết định nơi cất dữ liệu. Một cách tổ chức thuận lợi cho thao tác này có thể bất tiện cho thao tác khác.

## 2. Cấu trúc dữ liệu là gì?

**Cấu trúc dữ liệu (data structure)** là cách biểu diễn, bố trí và liên kết các phần tử dữ liệu, kèm theo các quy tắc và thao tác để truy cập hoặc cập nhật chúng. Một cấu trúc thường có bốn khía cạnh:

| Khía cạnh | Câu hỏi cần trả lời | Ví dụ |
| --- | --- | --- |
| **Phần tử** | Ta lưu thông tin gì? | Các đối tượng sản phẩm gồm mã, tên, giá |
| **Tổ chức/quan hệ** | Các phần tử liên hệ với nhau ra sao? | Theo vị trí, theo khóa, theo liên kết cha–con, theo cạnh |
| **Thao tác** | Được phép làm gì và làm như thế nào? | Truy cập, tìm, thêm, xóa, duyệt, lấy phần tử ưu tiên |
| **Bất biến** | Điều gì luôn phải đúng khi cấu trúc ở trạng thái hợp lệ? | Mỗi khóa trong bản đồ ánh xạ là duy nhất; gốc min-heap không lớn hơn các nút con |

Ví dụ, danh sách **[10, 20, 30]** là một tập dữ liệu cụ thể. Khi đặt chúng vào **mảng động**, các phần tử được quản lý theo chỉ số và có thể đọc phần tử ở vị trí đã biết nhanh chóng. Khi đặt chúng vào **danh sách liên kết**, mỗi nút còn chứa liên kết đến nút tiếp theo; muốn đến phần tử thứ ba thường phải lần theo các liên kết.

### Phân biệt những khái niệm dễ nhầm

- **Dữ liệu:** Các giá trị như 10, 20, 30 hoặc một bản ghi khách hàng.
- **Cấu trúc dữ liệu:** Cách tổ chức các giá trị và hỗ trợ thao tác, chẳng hạn mảng động hoặc bảng băm.
- **Thuật toán:** Chuỗi bước giải quyết một nhiệm vụ, chẳng hạn tìm khách hàng, sắp xếp giá, duyệt các đỉnh kề của một đỉnh trong đồ thị.
- **Kiểu dữ liệu trừu tượng (ADT):** Mô tả **hành vi và các thao tác công khai**, chưa bắt buộc chọn cách lưu trữ. Chẳng hạn, stack quy định thêm/lấy phần tử ở đỉnh theo nguyên tắc LIFO; stack có thể được cài đặt bằng mảng động hoặc danh sách liên kết.

Một thuật toán và cấu trúc dữ liệu thường đi cùng nhau: **thuật toán thực hiện công việc, cấu trúc dữ liệu quyết định chi phí của các thao tác mà thuật toán dựa vào**.

## 3. Vì sao phải tổ chức dữ liệu?

Hãy hình dung dữ liệu là sách trong thư viện. Nếu xếp sách ngẫu nhiên thành một đống, thư viện vẫn sở hữu đủ sách, nhưng tìm một cuốn theo mã sẽ chậm. Kệ đánh số giúp đến đúng vị trí; danh mục theo mã giúp tra cứu; hàng chờ trả sách giúp phục vụ đúng lượt. Với phần mềm, tổ chức dữ liệu tạo ra những lợi ích tương tự:

1. **Giảm số thao tác để tìm thông tin.** Có chỉ mục theo khóa, ta thường không phải quét toàn bộ tập dữ liệu cho mỗi lần tra cứu.
2. **Thêm và xóa phù hợp với luồng công việc.** Có cấu trúc chèn/xóa ở đầu hoặc cuối hiệu quả, nhưng không nhất thiết hiệu quả ở vị trí bất kỳ.
3. **Giữ đúng quy tắc nghiệp vụ.** Stack phục vụ hoàn tác thao tác gần nhất; queue phục vụ công việc đến trước; cây tìm kiếm duy trì quan hệ thứ tự; heap duy trì phần tử ưu tiên ở gốc.
4. **Biểu diễn quan hệ phức tạp.** Quan hệ cha–con trong cây hoặc nhiều–nhiều trong đồ thị khó diễn đạt tự nhiên chỉ bằng một dãy phẳng.
5. **Kiểm soát tài nguyên khi dữ liệu tăng.** Cách tổ chức chi phối lượng bộ nhớ phụ trội, số lần di chuyển phần tử, số bước truy vấn và cả mức độ phức tạp khi bảo trì mã.

### Một tập dữ liệu, nhiều cách nhìn

Xét hệ thống hỗ trợ khách hàng. Một phiếu hỗ trợ có mã, thời điểm tạo, độ ưu tiên và có thể phụ thuộc vào phiếu khác.

| Nhu cầu | Cấu trúc đáng cân nhắc | Lý do |
| --- | --- | --- |
| Lấy phiếu theo mã | Bảng băm (map/dictionary) | Tra cứu khóa trung bình nhanh |
| Xử lý theo thứ tự tiếp nhận | Queue | Đảm bảo FIFO: vào trước, ra trước |
| Lấy phiếu khẩn cấp trước | Heap ưu tiên | Truy cập nhanh phần tử có ưu tiên tốt nhất |
| Hoàn tác thay đổi mới nhất | Stack | Đảm bảo LIFO: vào sau, ra trước |
| Duyệt các phiếu phụ thuộc nhau | Đồ thị | Biểu diễn trực tiếp quan hệ phụ thuộc |

**Không nhất thiết chỉ được chọn một cấu trúc.** Một hệ thống thực tế có thể duy trì nhiều biểu diễn hoặc chỉ mục cùng lúc. Khi làm vậy, mọi cập nhật phải giữ chúng đồng bộ; đổi lại là tốc độ xử lý một số loại yêu cầu và chi phí bộ nhớ cao hơn.

## 4. Các họ cấu trúc dữ liệu thường gặp

### 4.1. Mảng và mảng động (array/dynamic array)

Mảng lưu các phần tử theo **vị trí**. Với mảng hỗ trợ truy cập ngẫu nhiên, nếu đã biết chỉ số i thì việc lấy phần tử tại i thường mất **O(1)**. Mảng động còn có thể tăng dung lượng khi cần.

~~~text
Chỉ số:    0     1     2     3
Giá trị: [ 12 |  25 |  40 |  51 ]
                   ^
              Truy cập vị trí 2
~~~

Mảng động phù hợp khi cần duyệt tuyến tính, truy cập bằng chỉ số hoặc bổ sung phần tử ở cuối. Đổi lại, chèn vào đầu/giữa thường phải dịch chuyển nhiều phần tử: **O(n)**. Trong Python, kiểu **list** được cài đặt bằng mảng động của các tham chiếu đối tượng; không nên hiểu rằng các đối tượng Python nhất thiết nằm liên tiếp trong bộ nhớ.

### 4.2. Danh sách liên kết (linked list)

Mỗi **nút (node)** chứa dữ liệu và một hoặc nhiều liên kết đến nút khác.

~~~text
head -> [12 | next] -> [25 | next] -> [40 | null]
~~~

Với danh sách liên kết đơn, thêm một nút vào đầu thường mất **O(1)**. Nếu đã có tham chiếu đến nút đứng trước vị trí cần chỉnh sửa, việc nối/bỏ liên kết có thể mất **O(1)**; nhưng phải đi tìm đúng vị trí thì vẫn có thể tốn **O(n)**. Truy cập phần tử theo chỉ số không nhanh như mảng vì phải lần theo liên kết. Mỗi nút cũng tốn thêm bộ nhớ cho liên kết.

### 4.3. Stack và queue

Hai cấu trúc này nổi bật vì **quy tắc lấy phần tử**:

~~~text
Stack (LIFO)                 Queue (FIFO)
push A, B, C                 enqueue A, B, C
đỉnh -> [C]                  đầu -> [A] [B] [C] <- cuối
        [B]                  dequeue -> A trước
        [A]
pop -> C trước
~~~

- **Stack:** Thêm (push) và lấy (pop) ở đỉnh; ứng dụng trong hoàn tác, kiểm tra dấu ngoặc, xử lý lời gọi hàm.
- **Queue:** Thêm (enqueue) ở cuối và lấy (dequeue) ở đầu; ứng dụng trong hàng chờ công việc, duyệt đồ thị theo chiều rộng (BFS).

Đây cũng là hai ví dụ của **ADT**: quy tắc LIFO/FIFO là điều cần đảm bảo, còn cách cài đặt tùy ngôn ngữ và yêu cầu. Chẳng hạn, Python có thể dùng **list** cho stack và **collections.deque** cho queue. Dùng **list.pop(0)** liên tục để giả lập queue sẽ phải dịch chuyển phần tử, dẫn đến **O(n)** cho mỗi lần lấy ở đầu.

### 4.4. Bảng băm (hash table/map)

Bảng băm tổ chức phần tử theo **khóa → giá trị**. Hàm băm giúp xác định nơi lưu/tra cứu từ khóa. Nếu phân bố khóa và cơ chế xử lý va chạm phù hợp, thao tác tìm, chèn, xóa theo khóa thường mất **O(1) trung bình**.

~~~text
"SP-1042" -> {tên: "Bàn phím", giá: ...}
"SP-1059" -> {tên: "Chuột",    giá: ...}
~~~

Bảng băm rất phù hợp để tra cứu theo mã định danh, đếm số lần xuất hiện và loại bỏ phần tử trùng theo khóa. Nhưng một bảng băm không tự bảo đảm các khóa được **sắp xếp theo giá trị tăng dần**, và chi phí bộ nhớ cho bảng/ô trống có thể đáng kể. **O(1) chỉ là trung bình**: va chạm băm hoặc tình huống bất lợi có thể khiến thao tác tệ hơn.

### 4.5. Cây (tree)

Cây biểu diễn quan hệ phân cấp: một **gốc**, các nút **cha–con** và các nhánh. Ví dụ: hệ thống thư mục, cây cú pháp, danh mục nhiều cấp.

**Cây tìm kiếm nhị phân (BST)** có quy tắc so sánh khóa: khóa ở nhánh trái nhỏ hơn khóa tại nút, khóa ở nhánh phải lớn hơn (với quy ước xử lý khóa bằng nhau rõ ràng). Nếu cây được **cân bằng**, tìm/chèn/xóa theo khóa thường là **O(log n)**; BST lệch thành một chuỗi có thể phải mất **O(n)**.

~~~text
        40
       /  \
     20    60
    / \    / \
   10 30  50 70
~~~

Điểm mạnh của cây tìm kiếm là hỗ trợ tìm theo khóa **và** duy trì thứ tự để duyệt tăng dần. Đó là nhu cầu khác với tra cứu đúng mã bằng bảng băm.

### 4.6. Heap và hàng đợi ưu tiên

**Min-heap** là một cây nhị phân có tính chất: khóa của mỗi nút cha không lớn hơn khóa của các nút con. Vì vậy, phần tử nhỏ nhất nằm ở gốc; **max-heap** đảo chiều quan hệ.

Trong heap nhị phân, xem phần tử cực trị ở gốc là **O(1)**, thêm phần tử và lấy bỏ cực trị thường là **O(log n)**. Heap phù hợp với bộ lập lịch, quản lý công việc ưu tiên, thuật toán đường đi ngắn. **Heap không phải một danh sách đã sắp xếp toàn bộ**: tìm một giá trị tùy ý vẫn có thể phải xem nhiều phần tử.

### 4.7. Đồ thị (graph)

Đồ thị gồm **đỉnh (vertex)** và **cạnh (edge)**, mô tả các quan hệ như đường đi giữa địa điểm, quan hệ bạn bè hoặc phụ thuộc giữa tác vụ. Khác cây, đồ thị tổng quát có thể có chu trình và một đỉnh liên quan đến nhiều đỉnh khác theo nhiều chiều.

~~~text
 A ----- B
 |       |
 |       C
  \     /
    --- D
~~~

Hai cách biểu diễn thường gặp:

- **Danh sách kề:** Với mỗi đỉnh, lưu các đỉnh kề. Thường tiết kiệm bộ nhớ cho đồ thị thưa, dùng khoảng **O(V + E)** bộ nhớ.
- **Ma trận kề:** Dùng bảng V × V để ghi nhận cạnh. Kiểm tra có cạnh trực tiếp giữa hai đỉnh có thể **O(1)** nhưng cần **O(V²)** bộ nhớ.

Với danh sách kề, duyệt theo chiều rộng (BFS) hoặc chiều sâu (DFS) trên toàn đồ thị có độ phức tạp **O(V + E)**, trong đó V là số đỉnh, E là số cạnh.

## 5. Bất biến: quy tắc giúp dữ liệu luôn có ý nghĩa

Một cấu trúc hữu ích vì các thao tác của nó **bảo toàn bất biến**, tức những điều phải đúng sau mỗi thao tác đã hoàn tất.

Ví dụ:

- Với **stack**, mỗi lần pop phải lấy đúng phần tử được push gần nhất còn ở trong stack.
- Với **queue**, nếu các phần tử không bị hủy hoặc đổi thứ tự bởi thao tác khác, dequeue phải lấy phần tử vào sớm nhất còn chờ.
- Với **map**, mỗi khóa ứng với tối đa một giá trị tại thời điểm tra cứu; cập nhật khóa cũ có thể thay giá trị cũ.
- Với **min-heap**, giá trị tại mỗi nút cha không lớn hơn giá trị tại nút con; khi thêm/xóa, cấu trúc phải sửa lại vị trí để giữ quy tắc.
- Với **BST**, quan hệ thứ tự khóa giữa các nhánh phải tiếp tục đúng sau khi chèn/xóa.

Tưởng tượng một queue xử lý thanh toán nhưng lại lấy phiếu mới nhất trước: dữ liệu có thể không hỏng về mặt lưu trữ, song **hành vi nghiệp vụ đã sai**. Khi chọn cấu trúc dữ liệu, ta phải hiểu cả **thao tác cho phép** lẫn **quy tắc kết quả**.

## 6. Ví dụ Python: tìm khách hàng bằng danh sách và bảng băm

Ta lưu bốn khách hàng, mỗi người có một mã duy nhất:

~~~python
customers = [
    {"id": "KH01", "name": "An"},
    {"id": "KH02", "name": "Bình"},
    {"id": "KH03", "name": "Chi"},
    {"id": "KH04", "name": "Dũng"},
]

# Cách 1: Lưu danh sách và tìm tuần tự.
def find_in_list(items, customer_id):
    for customer in items:
        if customer["id"] == customer_id:
            return customer
    return None

print(find_in_list(customers, "KH03"))
# {'id': 'KH03', 'name': 'Chi'}

# Cách 2: Tạo thêm chỉ mục từ mã khách hàng đến bản ghi.
customers_by_id = {customer["id"]: customer for customer in customers}

print(customers_by_id.get("KH03"))
# {'id': 'KH03', 'name': 'Chi'}

# Khi thêm khách hàng, cập nhật cả danh sách và chỉ mục.
new_customer = {"id": "KH05", "name": "Hà"}
customers.append(new_customer)
customers_by_id[new_customer["id"]] = new_customer
~~~

**Phân tích:**

- Tìm trong danh sách: trường hợp xấu nhất phải kiểm tra cả n phần tử → **O(n)** cho một lần tìm.
- Tạo chỉ mục bảng băm từ n khách hàng: thường tốn **O(n)** thời gian và thêm **O(n)** bộ nhớ.
- Tìm theo mã trong bảng băm: **O(1) trung bình** cho mỗi lần, nhưng không cam kết O(1) trong mọi trường hợp.
- Nếu có q truy vấn tra cứu sau khi xây chỉ mục, tổng chi phí tìm tuần tự có thể là **O(qn)**; với chỉ mục, chi phí trung bình là **O(n + q)**, chưa tính cập nhật chỉ mục.

Với dữ liệu rất nhỏ hoặc chỉ tìm một lần, tạo chỉ mục có thể không đáng công. Với nhiều truy vấn theo mã trên tập dữ liệu lớn, chỉ mục thường có lợi. Vì mã là khóa của map, ví dụ giả định **mỗi khách hàng có mã duy nhất**; nếu có mã trùng, phép tạo map sẽ giữ giá trị của lần xuất hiện sau cùng và cần xử lý theo yêu cầu nghiệp vụ.

Ví dụ cũng nêu ra trách nhiệm mới: **hai nơi lưu cùng một thông tin phải luôn đồng bộ**. Nếu xóa khách hàng khỏi danh sách nhưng quên xóa khóa tương ứng khỏi map, dữ liệu có thể không nhất quán.

## 7. Đánh giá chi phí bằng thời gian và bộ nhớ

Khi nói một thao tác có độ phức tạp **O(n)**, ta đang mô tả cách số bước tăng theo quy mô đầu vào n, **không khẳng định thời gian chạy chính xác theo giây**. Ký hiệu **O(...)** thường dùng để diễn tả một cận trên tiệm cận; trong bảng dưới đây, các giá trị là chi phí điển hình dưới giả định đã nêu.

| Cấu trúc / thao tác | Chi phí thời gian thường gặp | Điều kiện, đánh đổi |
| --- | --- | --- |
| Mảng động: truy cập bằng chỉ số | **O(1)** | Đã biết chỉ số hợp lệ |
| Mảng động: duyệt/tìm giá trị bất kỳ | **O(n)** | Chưa có chỉ mục theo giá trị |
| Mảng động: thêm cuối | **O(1) trung bình phân bổ** | Đôi khi phải cấp phát lại và sao chép |
| Mảng động: chèn/xóa đầu hoặc giữa | **O(n)** | Thường phải dịch chuyển phần tử |
| Danh sách liên kết đơn: thêm đầu | **O(1)** | Đã có tham chiếu đến head |
| Danh sách liên kết: tìm theo giá trị | **O(n)** | Phải lần theo các nút |
| Stack: push/pop | **O(1)** | Dùng cách cài đặt phù hợp; push của mảng động có thể phân bổ |
| Queue: enqueue/dequeue | **O(1)** | Ví dụ cài bằng deque hoặc danh sách liên kết có head/tail |
| Bảng băm: tìm/chèn/xóa theo khóa | **O(1) trung bình** | Có thể tệ hơn khi nhiều va chạm; tốn bộ nhớ phụ |
| BST cân bằng: tìm/chèn/xóa | **O(log n)** | Nếu không cân bằng có thể **O(n)** |
| Min-heap nhị phân: xem phần tử nhỏ nhất | **O(1)** | Chỉ biết chắc phần tử cực trị ở gốc |
| Min-heap nhị phân: thêm/lấy bỏ nhỏ nhất | **O(log n)** | Phải khôi phục tính chất heap |
| Đồ thị: BFS/DFS với danh sách kề | **O(V + E)** | Duyệt đỉnh và cạnh; V là đỉnh, E là cạnh |

Một vài khái niệm quan trọng:

- **O(1):** Số bước không tăng theo n theo mô hình đang xét.
- **O(log n):** Quy mô tăng nhiều lần nhưng số bước chỉ tăng chậm, như tìm trên cây tìm kiếm cân bằng.
- **O(n):** Có thể cần xem một tỷ lệ lớn các phần tử.
- **O(n log n), O(n²):** Hay gặp trong một số thuật toán sắp xếp và xử lý cặp phần tử, không phải chi phí mặc định của mọi cấu trúc.
- **Trung bình, trường hợp xấu nhất, trung bình phân bổ** là ba cách nhìn khác nhau. Chẳng hạn, thêm vào cuối mảng động thường nhanh nhưng đôi lúc phải mở rộng vùng lưu trữ; xét trên một chuỗi dài thao tác, chi phí trung bình phân bổ vẫn là O(1).

Độ phức tạp không nói hết hiệu năng. Trong thực tế, còn có **lượng bộ nhớ phụ**, tính liên tục của vùng nhớ, chi phí cấp phát, mức độ thân thiện với cache, đặc tính dữ liệu và chi phí duy trì đồng bộ nhiều cấu trúc. Vì vậy, cần chọn dựa trên **thao tác xảy ra thường xuyên nhất** và kiểm thử với dữ liệu đại diện khi hiệu năng thực sự quan trọng.

## 8. Quy trình chọn cấu trúc dữ liệu cho bài toán mới

**Bước 1 — Xác định thao tác chủ đạo.** Bài toán đọc theo chỉ số, tra cứu theo khóa, chèn giữa, lấy phần tử mới nhất, lấy phần tử đến sớm nhất, lấy cực trị, hay duyệt quan hệ?

**Bước 2 — Làm rõ quy tắc phải giữ.** Có cần sắp xếp không? Cho phép khóa trùng không? Thứ tự FIFO/LIFO có bắt buộc không? Có quan hệ cha–con, quan hệ nhiều–nhiều hoặc phụ thuộc vòng không?

**Bước 3 — Ước lượng quy mô và tần suất.** n là bao nhiêu? Đọc nhiều hay ghi nhiều? Một chỉ mục O(n) bộ nhớ thêm có đáng đổi để tiết kiệm thời gian cho hàng nghìn truy vấn không?

**Bước 4 — So sánh thời gian và bộ nhớ.** Không chỉ hỏi cấu trúc nào tìm nhanh nhất, mà còn hỏi cấu trúc nào cập nhật dễ, duyệt đúng thứ tự và dùng bộ nhớ chấp nhận được.

**Bước 5 — Chọn cách cài đặt và xác minh bất biến.** Ví dụ, một queue bằng deque có chi phí khác queue bằng list liên tục lấy ở đầu. Kiểm tra hành vi bằng các trường hợp rỗng, một phần tử, trùng khóa, chèn/xóa nhiều lần và dữ liệu lớn.

Ví dụ, xây dựng bộ tiếp nhận tác vụ:

- Nếu mọi tác vụ được xử lý theo thứ tự đến, một **queue** là lựa chọn trực tiếp.
- Nếu tác vụ có độ khẩn cấp và luôn lấy tác vụ khẩn nhất, dùng **priority queue** cài bằng heap.
- Nếu còn phải tìm/chỉnh sửa tác vụ nhanh bằng mã, có thể duy trì thêm **map theo ID** và thiết kế cơ chế cập nhật nhất quán với queue/heap.

### Những ngộ nhận cần tránh

1. **“Mảng truy cập O(1) nên tìm phần tử nào cũng O(1).”** Sai: biết vị trí khác với biết giá trị; tìm giá trị chưa có chỉ mục thường O(n).
2. **“Bảng băm luôn O(1).”** Sai: O(1) là mức trung bình thông thường trong giả định phù hợp; va chạm và tình huống bất lợi có thể làm chậm.
3. **“Danh sách liên kết chèn ở đâu cũng O(1).”** Chưa đủ: cần có sẵn tham chiếu đến vị trí phù hợp; tìm vị trí có thể O(n).
4. **“Heap đã sắp xếp hết các phần tử.”** Sai: heap chỉ bảo đảm quan hệ ưu tiên giữa cha và con.
5. **“Chỉ cần chọn cấu trúc nhanh nhất.”** Không có cấu trúc nhanh nhất cho mọi thao tác. Còn phải cân nhắc bộ nhớ, quy tắc thứ tự và chi phí bảo trì.

## 9. Tự kiểm tra

**Câu 1.** Một ứng dụng cần đọc phần tử thứ i của dãy theo chỉ số hàng triệu lần. Cấu trúc nào là ứng viên đơn giản, phù hợp?

**Câu 2.** Một hệ thống lưu 500.000 tài khoản và thường xuyên truy vấn chính xác theo mã tài khoản duy nhất. Vì sao cần cân nhắc map ngoài danh sách?

**Câu 3.** Chức năng “Hoàn tác thao tác gần nhất” và hàng chờ in tài liệu lần lượt phù hợp với quy tắc nào?

**Câu 4.** Một bộ lập lịch luôn muốn lấy công việc có độ ưu tiên cao nhất. Vì sao heap có thể phù hợp hơn việc mỗi lần đều quét toàn bộ danh sách?

**Câu 5.** Nếu thêm chỉ mục bảng băm để tra cứu nhanh, hệ thống phải lưu ý những chi phí và ràng buộc nào?

<details>
<summary>Gợi ý đáp án</summary>

1. **Mảng/mảng động**, vì truy cập theo chỉ số đã biết thường O(1).
2. Tra cứu tuần tự có thể O(n) mỗi lần; map theo mã có thể đạt O(1) trung bình mỗi lần sau khi xây chỉ mục, đổi lấy bộ nhớ và công duy trì.
3. **Stack (LIFO)** cho hoàn tác, **queue (FIFO)** cho hàng chờ in.
4. Heap đưa phần tử ưu tiên ra gốc (xem O(1), lấy bỏ thường O(log n)); quét danh sách để tìm cực trị thường O(n) mỗi lần.
5. Cần thêm bộ nhớ, thời gian xây chỉ mục, xử lý khóa trùng/va chạm và đồng bộ các thao tác thêm, xóa, cập nhật giữa các biểu diễn.

</details>

## Ghi nhớ

**Cấu trúc dữ liệu là cách sắp đặt dữ liệu để một nhóm thao tác trở nên đúng đắn và có chi phí hợp lý.** Muốn lựa chọn tốt, hãy bắt đầu từ câu hỏi “hệ thống cần làm gì với dữ liệu, thường xuyên đến mức nào?”, rồi đối chiếu **bất biến**, **thời gian** và **bộ nhớ**. Những bài tiếp theo sẽ đi sâu vào từng cấu trúc, cách cài đặt và cách phân tích độ phức tạp của các thao tác.
