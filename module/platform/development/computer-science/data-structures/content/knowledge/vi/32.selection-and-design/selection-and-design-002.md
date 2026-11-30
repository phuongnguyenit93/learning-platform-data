# So sánh tra cứu theo chỉ số, khóa, thứ tự, tiền tố và khoảng

Trong module **COMPUTER_SCIENCE_DATA_STRUCTURES**, ta học cách lựa chọn mảng, danh sách liên kết, stack, queue, bảng băm, cây, heap và đồ thị dựa trên thao tác, bất biến và chi phí thời gian, bộ nhớ. Một câu hỏi thiết kế quan trọng là: **ứng dụng sẽ tìm dữ liệu theo cách nào?** Tìm phần tử thứ 500, tìm bản ghi có mã khách hàng, lấy các khóa nhỏ nhất, gợi ý tên bắt đầu bằng một tiền tố hay lấy mọi bản ghi trong một khoảng giá trị là những truy vấn khác nhau. Chúng không nhất thiết phù hợp với cùng một cấu trúc.

Một **chỉ mục** (index) là cấu trúc phụ giúp định vị dữ liệu theo một thuộc tính hoặc cách sắp xếp nhất định. Chỉ mục có thể tăng tốc truy vấn, nhưng cần bộ nhớ và phải được cập nhật khi dữ liệu thay đổi. Chọn đúng chỉ mục bắt đầu từ hình dạng truy vấn, số kết quả cần trả về và tần suất đọc/ghi.

## 1. Nhận diện hình dạng truy vấn

Trước khi chọn cấu trúc dữ liệu, hãy viết truy vấn thành câu hỏi cụ thể. Có năm nhóm thường gặp:

| Kiểu tra cứu | Câu hỏi điển hình | Kết quả mong muốn |
|---|---|---|
| Theo chỉ số | Phần tử ở vị trí `i` là gì? | Một phần tử tại vị trí xác định |
| Theo khóa | Bản ghi có khóa bằng `k` nằm ở đâu? | Một hoặc một nhóm bản ghi khớp chính xác |
| Theo thứ tự | Giá trị nhỏ nhất, lớn nhất, kế tiếp hoặc phần tử hạng `r` là gì? | Phần tử theo thứ tự sắp xếp |
| Theo tiền tố | Những chuỗi nào bắt đầu bằng `pre`? | Một tập kết quả khớp tiền tố |
| Theo khoảng | Những khóa nằm trong `[a, b)` là gì? | Tất cả kết quả trong một miền |

Một truy vấn còn có thể kết hợp nhiều điều kiện. Ví dụ, tìm các đơn hàng của khách hàng A có thời gian trong tháng 10 là truy vấn bằng trên `customer_id` kết hợp khoảng trên `created_at`. Truy vấn này khác với tìm mọi đơn hàng có thời gian trong tháng 10 trên toàn hệ thống.

Hãy xác định thêm:

- Khóa có duy nhất hay nhiều bản ghi có thể dùng chung một giá trị?
- Kết quả thường chỉ có một phần tử hay có thể có hàng nghìn phần tử?
- Dữ liệu có được cập nhật thường xuyên không?
- Có cần giữ thứ tự khi chèn và xóa không?
- Dữ liệu nằm trong RAM hay lớn đến mức phải dùng chỉ mục theo page trên bộ nhớ ngoài?

Các câu trả lời này ảnh hưởng trực tiếp đến lựa chọn cấu trúc.

## 2. Tra cứu theo chỉ số: mảng và vector

Nếu dữ liệu có vị trí xác định và cần truy cập phần tử thứ `i`, mảng là lựa chọn tự nhiên. Các phần tử nằm liên tiếp trong bộ nhớ, nên địa chỉ phần tử được tính trực tiếp từ địa chỉ đầu, chỉ số và kích thước phần tử.

Với mảng có chỉ số bắt đầu từ 0:

~~~text
address(A[i]) = base + i × element_size
~~~

Truy cập theo chỉ số có độ phức tạp thời gian `O(1)`, giả sử chỉ số hợp lệ và phép tính địa chỉ có chi phí hằng số. Mảng cũng thuận lợi cho duyệt tuần tự nhờ tính liên tục bộ nhớ.

~~~python
scores = [81, 92, 76, 88, 95]

third_score = scores[2]   # 76
scores[2] = 79            # cập nhật tại vị trí 2
~~~

Chi phí chính:

| Thao tác | Mảng có dung lượng cố định |
|---|---:|
| Đọc hoặc ghi phần tử theo chỉ số | `O(1)` |
| Duyệt toàn bộ | `O(n)` |
| Tìm giá trị chưa sắp xếp | `O(n)` |
| Chèn vào giữa | `O(n)` do phải dịch phần tử |
| Xóa ở giữa | `O(n)` do phải dịch phần tử |

Mảng phù hợp khi chỉ số là một phần của mô hình dữ liệu, chẳng hạn ngày trong tháng, mã ô trong lưới hoặc vị trí trong một dãy. Nếu vị trí không ổn định vì thường xuyên chèn và xóa ở giữa, mảng có thể không phải lựa chọn phù hợp.

### Chỉ số trực tiếp và miền khóa thưa

Đôi khi ta có thể dùng chính khóa nguyên làm chỉ số mảng. Ví dụ, nếu mã thiết bị nằm trong đoạn từ 0 đến 999.999, một mảng có một triệu ô có thể ánh xạ trực tiếp mã sang bản ghi.

Cách này chỉ hiệu quả khi miền khóa đủ nhỏ và tương đối dày. Nếu chỉ có 1.000 thiết bị nhưng mã có thể nằm trong miền từ 0 đến 10 tỷ, một mảng trực tiếp sẽ lãng phí bộ nhớ.

Với miền thưa, có thể dùng hash map để ánh xạ khóa sang vị trí hoặc dùng **coordinate compression**: sắp xếp các khóa xuất hiện, gán cho mỗi khóa một chỉ số liên tiếp rồi lưu dữ liệu trong mảng. Coordinate compression tiết kiệm vùng chỉ số, nhưng cần giữ ánh xạ giữa khóa gốc và chỉ số đã nén; khi tập khóa thay đổi, việc nén có thể phải xây dựng lại hoặc dùng cấu trúc hỗ trợ cập nhật.

## 3. Tra cứu theo khóa chính xác: bảng băm

Khi truy vấn hỏi “bản ghi có khóa bằng `k` ở đâu?”, bảng băm thường là lựa chọn tốt. Hàm băm chuyển khóa thành vị trí hoặc nhóm vị trí trong bảng. Cấu trúc xử lý va chạm bằng chaining, open addressing hoặc một chiến lược tương tự.

~~~python
users_by_id = {
    1042: {"name": "An", "city": "Hue"},
    2088: {"name": "Binh", "city": "Da Nang"},
    3910: {"name": "Chi", "city": "Ha Noi"},
}

user = users_by_id.get(2088)
~~~

Với hàm băm tốt và hệ số tải được kiểm soát, tìm kiếm, chèn và xóa có chi phí kỳ vọng `O(1)`. Trường hợp xấu có thể là `O(n)` nếu nhiều khóa va chạm hoặc bảng suy giảm chất lượng.

Bảng băm có một số đặc điểm:

- Không duy trì thứ tự tự nhiên của khóa.
- Rất phù hợp với so khớp chính xác.
- Không hỗ trợ hiệu quả truy vấn “nhỏ hơn”, “lớn hơn” hoặc “nằm giữa hai giá trị”.
- Cần xử lý va chạm, thay đổi kích thước và phân bố khóa.
- Có thể cần bộ nhớ phụ cho bucket, metadata hoặc vùng trống.

Một bất biến quan trọng là hai khóa bằng nhau theo quy tắc so sánh phải có cùng giá trị băm. Nếu khóa có thể thay đổi sau khi được đưa vào bảng, vị trí lưu có thể không còn đúng. Vì vậy, khóa thường nên bất biến trong thời gian nằm trong hash map.

Bảng băm có thể ánh xạ một khóa đến một bản ghi hoặc đến danh sách bản ghi. Nếu khóa không duy nhất, giá trị của chỉ mục có thể là tập hợp ID thay vì một ID đơn lẻ.

## 4. Tra cứu theo thứ tự: mảng đã sắp xếp và cây tìm kiếm

Khi ứng dụng cần lấy min/max, tìm phần tử kế tiếp, tìm khóa lớn hơn một giá trị hoặc duyệt dữ liệu theo thứ tự, cấu trúc phải duy trì quan hệ thứ tự.

### Mảng đã sắp xếp

Nếu dữ liệu đã được sắp xếp theo khóa, tìm kiếm chính xác có thể dùng binary search trong `O(log n)` phép so sánh. Tìm vị trí đầu tiên không nhỏ hơn `x` (lower bound) cũng có thể thực hiện trong `O(log n)`.

~~~python
from bisect import bisect_left

values = [4, 9, 13, 21, 28, 35]

i = bisect_left(values, 21)
found = i < len(values) and values[i] == 21
~~~

Mảng đã sắp xếp có ưu điểm là gọn và duyệt tuần tự tốt. Tuy nhiên, chèn hoặc xóa một phần tử ở giữa thường cần dịch `O(n)` phần tử. Nếu dữ liệu ít thay đổi và có nhiều truy vấn đọc, đây có thể là lựa chọn hiệu quả.

### Cây tìm kiếm cân bằng

Cây tìm kiếm nhị phân giữ bất biến: khóa ở cây con trái nhỏ hơn khóa nút, khóa ở cây con phải lớn hơn khóa nút (hoặc theo quy tắc xử lý khóa trùng đã định nghĩa). Nếu cây được cân bằng, chiều cao là `O(log n)`.

Với AVL tree hoặc red-black tree, các thao tác tìm kiếm, chèn, xóa có độ phức tạp `O(log n)` trong trường hợp xấu. Duyệt inorder trả về các khóa theo thứ tự trong `O(n)` tổng thời gian.

Cây cân bằng phù hợp khi ứng dụng cần đồng thời:

- Tra cứu chính xác.
- Tìm predecessor hoặc successor.
- Lấy min/max.
- Duyệt theo thứ tự.
- Truy vấn khoảng.

Đổi lại, mỗi node cần con trỏ và metadata cân bằng; cấp phát node có thể phân tán trong bộ nhớ, làm giảm tính cục bộ cache so với mảng.

### Cây B và B+ khi dữ liệu lớn

Nếu dữ liệu nằm trên đĩa hoặc SSD, cây B/B+ tổ chức nhiều khóa trong một page và có nhiều nhánh. Fan-out lớn làm giảm số page phải đọc. Cây B+ thường liên kết các node lá để quét khoảng theo thứ tự hiệu quả.

Trong mô hình ngoài bộ nhớ, tìm kiếm theo khóa hoặc theo thứ tự trong cây B+ thường cần `O(log_B n)` I/O, với `B` biểu thị số phần tử hoặc số nhánh tỷ lệ với sức chứa của một page theo quy ước mô hình. Khi quét `k` kết quả liên tiếp, chi phí gần `O(log_B n + k/B)` I/O nếu các bản ghi nằm liên tục trong các page lá.

## 5. Tra cứu theo thứ tự còn gồm những thao tác nào?

“Tra cứu theo thứ tự” không chỉ là sắp xếp toàn bộ dữ liệu. Nó có thể bao gồm nhiều câu hỏi khác nhau:

| Truy vấn | Cấu trúc hỗ trợ phù hợp |
|---|---|
| Phần tử nhỏ nhất/lớn nhất | Mảng đã sắp xếp, cây cân bằng, heap cho một đầu ưu tiên |
| Khóa kế tiếp sau `x` | Cây tìm kiếm có thứ tự, lower bound trên mảng đã sắp xếp |
| Khóa ngay trước `x` | Cây tìm kiếm có thứ tự, predecessor trên mảng |
| Lấy phần tử hạng `r` | Mảng đã sắp xếp; cây có lưu kích thước cây con |
| Duyệt toàn bộ theo thứ tự | Mảng đã sắp xếp hoặc inorder traversal của cây |

Heap cần được phân biệt với cây tìm kiếm có thứ tự. Min-heap bảo đảm phần tử nhỏ nhất nằm ở gốc, nhưng các phần tử còn lại không được sắp xếp toàn phần. Vì vậy, heap hỗ trợ lấy min hiệu quả (`O(1)` xem min, `O(log n)` xóa min) nhưng không tự hỗ trợ tìm khóa tùy ý hoặc duyệt theo thứ tự mà không lấy dần các phần tử.

Nếu cần truy vấn hạng `r` trong cây cân bằng, có thể lưu thêm kích thước mỗi cây con. Sau mỗi lần chèn/xóa và quay cân bằng, cập nhật metadata này. Khi đó có thể tìm phần tử hạng `r` trong `O(log n)` với cây được cân bằng và metadata chính xác. Đây là ví dụ về **augmented data structure**: thêm thông tin phụ để hỗ trợ một kiểu truy vấn.

## 6. Tra cứu theo tiền tố: trie và chuỗi đã sắp xếp

Truy vấn tiền tố thường xuất hiện trong tìm kiếm tên, gợi ý lệnh, từ điển, URL hoặc mã phân cấp. Câu hỏi là “tất cả khóa bắt đầu bằng chuỗi `pre` là gì?”

### Trie

Trie (prefix tree) lưu từng ký tự hoặc đơn vị ký tự trên đường đi từ gốc. Các khóa có chung tiền tố chia sẻ cùng một đoạn đường đi.

Ví dụ, các từ `car`, `cart`, `cat` chia sẻ một phần nhánh đầu:

~~~text
(root)
  |
  c
  |
  a
 / \
r   t
|
t
~~~

Để tìm nút tương ứng với tiền tố dài `L`, trie cần đi qua tối đa `L` bước, tức `O(L)` thời gian theo số ký tự/đơn vị ký tự. Sau đó, duyệt toàn bộ cây con để liệt kê `k` kết quả có chi phí phụ thuộc số node cần thăm và kích thước kết quả; thường mô tả là `O(L + output)` khi cấu trúc con và danh sách kết quả được tổ chức phù hợp.

Trie hữu ích khi có nhiều truy vấn tiền tố và cần gợi ý nhanh. Nhược điểm là có thể tốn nhiều bộ nhớ cho các node và con trỏ. Radix tree hoặc compressed trie gộp các đoạn chỉ có một nhánh để giảm số node.

### Danh sách chuỗi đã sắp xếp

Một cách khác là sắp xếp chuỗi theo thứ tự từ điển. Dùng binary search để tìm vị trí đầu tiên có thể bắt đầu bằng tiền tố, sau đó quét đến khi chuỗi không còn khớp.

Cách này tiết kiệm metadata hơn trie và hỗ trợ duyệt kết quả theo thứ tự. Tuy nhiên, chèn/xóa có thể tốn `O(n)` nếu dùng mảng; với cây có thứ tự, cập nhật tốt hơn nhưng mỗi node có chi phí riêng.

Cần quy định rõ cách so sánh chuỗi: phân biệt hoa/thường hay không, chuẩn hóa Unicode ra sao, xử lý dấu tiếng Việt, dấu kết hợp và locale thế nào. Nếu dữ liệu ghi chỉ mục theo một quy tắc nhưng truy vấn dùng quy tắc khác, kết quả tiền tố có thể sai hoặc bỏ sót.

## 7. Tra cứu theo khoảng: lower bound, cây có thứ tự và B+ tree

Truy vấn khoảng lấy các khóa nằm giữa hai biên. Ví dụ:

- Đơn hàng có thời gian từ 01/10 đến trước 01/11.
- Sản phẩm có giá từ 100.000 đến 500.000.
- Sinh viên có điểm từ 8 đến 10.
- Các sự kiện có ID trong một đoạn xác định.

Với mảng đã sắp xếp, tìm lower bound của `a`, sau đó quét đến khi khóa không còn thỏa biên trên `b`. Nếu có `k` kết quả, chi phí thường là:

~~~text
O(log n + k)
~~~

Phần `O(log n)` tìm điểm bắt đầu; phần `O(k)` đọc các kết quả. Nếu cần lấy tất cả kết quả, chi phí đầu ra là không thể tránh.

Với cây tìm kiếm cân bằng, có thể tìm vị trí bắt đầu trong `O(log n)` rồi duyệt successor qua các node phù hợp, tổng cộng `O(log n + k)`. Với B+ tree trên bộ nhớ ngoài, các node lá liên kết giúp quét các page kết quả liên tiếp.

Bảng băm không phù hợp trực tiếp với truy vấn khoảng vì hash phân tán các khóa theo vị trí băm, làm mất quan hệ thứ tự. Có thể dùng thêm chỉ mục có thứ tự hoặc quét toàn bộ bảng, nhưng đó là một chiến lược khác với việc tra cứu khoảng trực tiếp.

### Chọn quy ước biên

Nên định nghĩa rõ khoảng đóng hay mở:

- `[a, b]`: lấy cả hai biên.
- `[a, b)`: lấy `a`, không lấy `b`.
- `(a, b]`: không lấy `a`, lấy `b`.
- `(a, b)`: không lấy cả hai biên.

Khoảng nửa mở `[a, b)` thường thuận tiện khi chia thời gian thành các khoảng liên tiếp vì hai khoảng `[a, b)` và `[b, c)` không bị trùng tại `b`.

Nếu khóa là thời gian, dùng khoảng nửa mở cũng tránh một số lỗi do độ chính xác mili giây, micro giây hoặc nano giây. Hãy thống nhất múi giờ và cách chuẩn hóa thời gian trước khi lập chỉ mục.

## 8. Chỉ mục ghép nhiều trường

Nhiều truy vấn kết hợp nhiều điều kiện. Ví dụ bảng đơn hàng có các trường:

- `customer_id`
- `created_at`
- `status`
- `total`

Một chỉ mục ghép trên `(customer_id, created_at)` có thể hỗ trợ truy vấn:

~~~sql
SELECT *
FROM orders
WHERE customer_id = 42
  AND created_at >= '2026-10-01'
  AND created_at <  '2026-11-01'
ORDER BY created_at;
~~~

Với B-tree, thứ tự các cột trong chỉ mục rất quan trọng. Chỉ mục `(customer_id, created_at)` thường hỗ trợ tốt điều kiện bằng trên `customer_id`, sau đó là điều kiện khoảng trên `created_at`. Nó thường không hỗ trợ hiệu quả truy vấn chỉ lọc theo `created_at` vì các giá trị thời gian được nhóm bên trong từng khách hàng.

Đây thường được gọi là quy tắc **leftmost prefix**: truy vấn có thể tận dụng các cột đầu của chỉ mục ghép theo thứ tự, với điều kiện và kiểu truy vấn phù hợp. Khi đã dùng điều kiện khoảng trên một cột, khả năng tận dụng các cột phía sau cho việc định vị phạm vi có thể bị hạn chế; chúng vẫn có thể giúp lọc hoặc trả kết quả mà không cần đọc bản ghi gốc.

Với hash index ghép, thường cần cung cấp toàn bộ tổ hợp khóa để tìm chính xác hiệu quả. Hash index không tự tạo thứ tự theo từng thành phần.

Khi thiết kế chỉ mục ghép, hãy cân nhắc:

1. Cột nào thường có điều kiện bằng?
2. Cột nào thường có điều kiện khoảng hoặc sắp xếp?
3. Truy vấn có cần lấy các trường bổ sung không?
4. Tổ hợp khóa có đủ chọn lọc để giảm số bản ghi phải đọc không?
5. Các truy vấn khác có thể tái sử dụng phần đầu của chỉ mục không?

## 9. Chỉ mục phụ, chỉ mục phủ và chi phí lưu trữ

Một cấu trúc dữ liệu có thể được tổ chức theo một khóa chính nhưng ứng dụng lại cần tra cứu theo nhiều thuộc tính. Khi đó, ta có thể xây dựng các **chỉ mục phụ** (secondary indexes).

Ví dụ, dữ liệu người dùng được lưu theo `user_id`, nhưng ứng dụng cần tìm theo email và theo tên. Có thể tạo:

- `user_id -> bản ghi`
- `email -> user_id`
- `name -> danh sách user_id` hoặc chỉ mục có thứ tự theo tên

Mỗi chỉ mục phụ cần lưu thông tin để quay lại bản ghi gốc, thường là ID hoặc con trỏ/địa chỉ logic. Nếu có nhiều chỉ mục, một lần cập nhật bản ghi có thể phải sửa nhiều cấu trúc.

**Chỉ mục phủ** (covering index) chứa đủ các trường cần cho một truy vấn để không phải đọc bản ghi gốc. Ví dụ, chỉ mục theo `(customer_id, created_at)` có thể kèm `status` nếu truy vấn chỉ cần hai trường khóa và trạng thái. Chỉ mục phủ giúp giảm truy cập dữ liệu gốc, nhưng làm chỉ mục lớn hơn, tốn bộ nhớ và tăng chi phí cập nhật.

Một chỉ mục không miễn phí. Hãy tính:

- Dung lượng các khóa và con trỏ/ID.
- Metadata cân bằng hoặc bucket.
- Chi phí duy trì khi chèn, xóa và sửa khóa.
- Số lần truy cập bổ sung khi chỉ mục trỏ đến bản ghi nằm ở nơi khác.
- Chi phí tái tạo hoặc compact chỉ mục khi dữ liệu thay đổi.

Nếu truy vấn chỉ xảy ra rất hiếm, một lần quét `O(n)` có thể rẻ hơn việc duy trì thêm chỉ mục cho mọi lần ghi.

## 10. So sánh nhanh các lựa chọn

Bảng sau giả sử `n` là số phần tử, `L` là độ dài khóa/tiền tố, `k` là số kết quả trong truy vấn và cấu trúc được triển khai với các bất biến phù hợp.

| Cấu trúc | Truy vấn mạnh | Tìm kiếm | Cập nhật điển hình | Điểm cần cân nhắc |
|---|---|---:|---:|---|
| Mảng trực tiếp | Theo chỉ số hoặc khóa nguyên miền dày | `O(1)` | `O(1)` tại vị trí | Tốn bộ nhớ nếu miền thưa |
| Mảng chưa sắp xếp | Quét, duyệt | `O(n)` | Thêm cuối `O(1)` khấu hao | Không có chỉ mục tìm nhanh |
| Mảng đã sắp xếp | Theo thứ tự, khoảng | `O(log n)` để định vị | Chèn/xóa giữa `O(n)` | Đọc tốt, cập nhật giữa đắt |
| Hash table | Khóa chính xác | `O(1)` kỳ vọng, `O(n)` xấu | `O(1)` kỳ vọng, có resize | Không hỗ trợ thứ tự/khoảng tự nhiên |
| Cây cân bằng | Khóa, thứ tự, khoảng | `O(log n)` | `O(log n)` | Node và metadata tốn bộ nhớ |
| Trie | Tiền tố | `O(L)` để định vị tiền tố | Phụ thuộc độ dài khóa | Nhanh theo ký tự, có thể tốn nhiều node |
| B+ tree | Khóa, thứ tự, khoảng trên dữ liệu lớn | `O(log_B n)` I/O | `O(log_B n)` I/O điển hình, có split/merge | Tối ưu page và quét khoảng |
| Heap | Lấy min/max ưu tiên | `O(1)` xem gốc; `O(log n)` lấy/xóa gốc | `O(log n)` chèn | Không thay thế cây tìm kiếm có thứ tự |

Không nên đọc bảng như một cuộc thi chỉ chọn cấu trúc có độ phức tạp nhỏ nhất. `O(1)` kỳ vọng của hash table không có nghĩa nó luôn nhanh hơn mảng; chi phí băm chuỗi, cache miss, phân bố khóa và dung lượng metadata đều có thể ảnh hưởng kết quả.

## 11. Ví dụ thiết kế chỉ mục cho danh mục sản phẩm

Giả sử một cửa hàng có một triệu sản phẩm. Mỗi sản phẩm có:

- `product_id`: mã duy nhất.
- `sku`: mã hàng duy nhất.
- `name`: tên sản phẩm.
- `price`: giá.
- `category_id`: mã danh mục.

Ứng dụng có các truy vấn:

1. Mở trang chi tiết bằng `product_id`.
2. Tra cứu mã hàng `sku`.
3. Liệt kê sản phẩm theo giá tăng dần.
4. Gợi ý sản phẩm có tên bắt đầu bằng “máy tính”.
5. Lấy sản phẩm trong một khoảng giá của một danh mục.

Một thiết kế có thể là:

| Truy vấn | Chỉ mục đề xuất | Lý do |
|---|---|---|
| `product_id = ?` | Hash map hoặc mảng trực tiếp nếu ID dày | Tra cứu khóa chính xác |
| `sku = ?` | Hash map | Khóa duy nhất, không cần thứ tự |
| `ORDER BY price` | B-tree/B+ tree hoặc mảng đã sắp xếp | Duyệt theo thứ tự |
| `name starts with ?` | Trie hoặc chỉ mục tên có thứ tự | Tìm theo tiền tố |
| `category_id = ? AND price in range` | Chỉ mục ghép `(category_id, price)` | Bằng trên danh mục, khoảng trên giá |

Nếu dữ liệu ít cập nhật, mảng đã sắp xếp theo giá có thể đủ. Nếu giá thay đổi thường xuyên, B-tree/B+ tree giúp cập nhật mà không phải dịch toàn bộ mảng. Nếu tên thay đổi ít nhưng truy vấn tiền tố rất phổ biến, trie hoặc chỉ mục chuỗi có thứ tự có thể đáng giá.

Không nhất thiết tạo mọi chỉ mục ngay lập tức. Hãy đo truy vấn phổ biến, xem thời gian quét hiện tại và thêm chỉ mục khi lợi ích đọc lớn hơn chi phí lưu trữ cùng cập nhật.

## 12. Chọn cấu trúc theo workload

Có thể dùng quy trình sau khi thiết kế:

1. **Liệt kê truy vấn thực tế.** Viết điều kiện tìm kiếm, kiểu kết quả, thứ tự và số kết quả trung bình.
2. **Phân loại truy vấn.** Gắn nhãn theo chỉ số, khóa chính xác, thứ tự, tiền tố, khoảng hoặc tổ hợp.
3. **Xác định miền khóa và tính duy nhất.** Khóa có dày hay thưa, cố định hay thay đổi, duy nhất hay trùng?
4. **Chọn cấu trúc ứng viên.** Mảng cho chỉ số, hash cho bằng chính xác, cây cho thứ tự/khoảng, trie cho tiền tố.
5. **Tính chi phí đọc và ghi.** Bao gồm bộ nhớ chỉ mục, cập nhật chỉ mục, resize, split/merge và truy cập bản ghi gốc.
6. **Kiểm tra bất biến.** Thứ tự có còn đúng sau chèn/xóa? Hash và equality có nhất quán? Trie có đánh dấu kết thúc khóa? Chỉ mục phụ có luôn trỏ đến bản ghi tồn tại?
7. **Đo trên workload đại diện.** Dùng dữ liệu có phân bố gần thực tế, đo độ trễ, thông lượng, bộ nhớ và số lần đọc page.
8. **Rà soát chỉ mục dư thừa.** Nếu hai chỉ mục hỗ trợ cùng một truy vấn và một chỉ mục không cải thiện đáng kể, cân nhắc bỏ bớt để giảm chi phí cập nhật.

Một lựa chọn tốt thường là tập hợp nhỏ các chỉ mục bổ sung cho nhau. Tạo quá nhiều chỉ mục có thể làm mọi thao tác ghi chậm đi và tăng nguy cơ chỉ mục lệch khỏi dữ liệu gốc nếu việc cập nhật không được thực hiện nhất quán.

## 13. Những bất biến cần giữ

Mỗi loại chỉ mục có bất biến riêng:

- **Mảng trực tiếp:** chỉ số phải nằm trong miền cấp phát; ánh xạ chỉ số sang phần tử phải không nhập nhằng.
- **Hash table:** khóa bằng nhau phải có hash bằng nhau; bucket và trạng thái ô phải nhất quán; xử lý va chạm không được làm mất khóa.
- **Mảng đã sắp xếp:** thứ tự phải được giữ sau mọi cập nhật; quy tắc so sánh phải ổn định.
- **Cây tìm kiếm:** khóa ở cây con phải tuân thủ quan hệ thứ tự; cây cân bằng phải duy trì điều kiện cân bằng.
- **Trie:** đường đi phải tương ứng với tiền tố; node kết thúc khóa phải được phân biệt với node chỉ là tiền tố của khóa dài hơn.
- **Chỉ mục phụ:** mỗi mục chỉ mục phải trỏ đến bản ghi hợp lệ; khi sửa hoặc xóa bản ghi, các chỉ mục liên quan phải được cập nhật cùng giao dịch hoặc cơ chế nhất quán phù hợp.

Nếu một trường được dùng làm khóa chỉ mục rồi bị thay đổi, cần xóa mục cũ và thêm mục mới. Chỉ sửa bản ghi gốc mà không sửa chỉ mục có thể khiến truy vấn trả dữ liệu cũ hoặc không tìm thấy bản ghi.

## 14. Kết luận

Không có một cấu trúc dữ liệu tối ưu cho mọi kiểu tra cứu. Mảng phù hợp với vị trí trực tiếp và dữ liệu liên tục; hash table phù hợp với so khớp khóa chính xác; mảng đã sắp xếp và cây cân bằng hỗ trợ thứ tự cùng truy vấn khoảng; trie hỗ trợ tiền tố; B+ tree tổ chức chỉ mục hiệu quả trên page khi dữ liệu lớn.

Hãy bắt đầu từ truy vấn, xác định khóa và miền giá trị, sau đó cân bằng tốc độ đọc với chi phí bộ nhớ và cập nhật. Khi một ứng dụng có nhiều kiểu truy vấn, có thể cần một số chỉ mục phụ có mục tiêu rõ ràng. Mỗi chỉ mục phải có bất biến cụ thể và được duy trì cùng dữ liệu gốc; chỉ khi đó lợi ích tra cứu mới đáng tin cậy trong suốt vòng đời của cấu trúc dữ liệu.
