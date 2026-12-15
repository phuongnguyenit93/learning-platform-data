# Mô hình khóa–giá trị: cách truy cập theo khóa và giới hạn biểu diễn

Khi một người dùng mở lại giỏ hàng, ứng dụng thường đã biết mã người dùng và chỉ cần lấy ngay giỏ hàng tương ứng. Mô hình **khóa–giá trị (key–value)** phù hợp với kiểu truy cập này: cung cấp một **khóa xác định** để tìm một **giá trị** đã lưu. Nhưng nếu câu hỏi đổi thành “tìm tất cả giỏ hàng chứa sản phẩm X” hoặc “ghép các giỏ hàng với lịch sử thanh toán”, những giới hạn của mô hình bắt đầu xuất hiện.

Bài học thuộc chương **Các mô hình dữ liệu** của mô-đun **DATABASE_FUNDAMENTALS**. Qua một ví dụ giỏ hàng xuyên suốt, bài học giải thích cách tổ chức, đọc/ghi dữ liệu theo khóa; ranh giới giữa mô hình và tính năng của hệ quản trị; cách chọn khóa, lưu giá trị, xử lý hết hạn, truy cập đồng thời và nhận biết khi cần mô hình quan hệ hoặc tài liệu. Đây là nền tảng để tiếp tục học cấu trúc bảng, khóa, ràng buộc toàn vẹn, SQL, giao dịch, chỉ mục và vận hành cơ sở dữ liệu.

## 1. Mô hình khóa–giá trị là gì?

Trong mô hình khóa–giá trị, dữ liệu được nhìn như một tập các cặp:

```text
key_1 -> value_1
key_2 -> value_2
key_3 -> value_3
```

Ví dụ:

| Khóa (key) | Giá trị (value) | Ý nghĩa |
| --- | --- | --- |
| `user:42:name` | `"Lan"` | Tên của người dùng 42. |
| `cart:user:42` | `{"items":[{"sku":"A12","qty":2}]}` | Giỏ hàng của người dùng 42. |
| `session:8f3c` | `{"userId":42,"role":"member"}` | Thông tin phiên đăng nhập. |
| `feature:checkout-v2` | `true` | Cờ bật/tắt một tính năng. |

Một **khóa** là định danh dùng để tìm giá trị trong phạm vi không gian khóa tương ứng; hệ thống thường yêu cầu mỗi khóa đang tồn tại có một giá trị gắn với nó. Một **giá trị** có thể là chuỗi, số, dữ liệu nhị phân, một tài liệu được mã hóa hoặc cấu trúc phong phú hơn nếu sản phẩm hỗ trợ.

**Điểm cốt lõi:** ứng dụng biết **khóa nào cần tra**, còn kho khóa–giá trị ánh xạ khóa đó đến giá trị. Mô hình không mặc nhiên hiểu rằng trong chuỗi JSON có thuộc tính `sku` hay `qty`. Một số DBMS có thể hiểu và thao tác các cấu trúc bên trong giá trị; đó là **năng lực bổ sung của sản phẩm**, không phải điều kiện bắt buộc của mô hình khóa–giá trị thuần túy.

```mermaid
flowchart LR
    A["Ứng dụng biết user_id = 42"] --> B["Tạo khóa cart:user:42"]
    B --> C["GET(cart:user:42)"]
    C --> D[("Kho khóa–giá trị")]
    D --> E["Giá trị: giỏ hàng người dùng 42"]
    E --> F["Ứng dụng giải mã và hiển thị"]
```

So với **khóa chính** trong cơ sở dữ liệu quan hệ, khóa của kho key–value cũng giúp định danh duy nhất một mục lưu. Tuy vậy, nó không tự động mang theo các khái niệm bảng, hàng, khóa ngoại hay phép nối (`JOIN`) như trong mô hình quan hệ.

## 2. Truy cập theo khóa diễn ra như thế nào?

Ba thao tác nền tảng thường gặp là:

| Thao tác khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **`GET(key)`** | Đọc giá trị gắn với một khóa. | `GET("cart:user:42")` |
| **`PUT(key, value)`** hoặc **`SET`** | Tạo hoặc ghi giá trị vào khóa; hành vi cập nhật có thể khác theo API. | `PUT("feature:checkout-v2", true)` |
| **`DELETE(key)`** | Xóa mục lưu tương ứng. | `DELETE("session:8f3c")` |

Đây là **mã giả minh họa**, không phải API chung có thể chạy nguyên vẹn trên mọi DBMS:

```text
PUT("user:42:name", "Lan")
GET("user:42:name")           -> "Lan"
GET("user:999:name")          -> NOT_FOUND
PUT("user:42:name", "Lan Anh")
GET("user:42:name")           -> "Lan Anh"
DELETE("user:42:name")
GET("user:42:name")           -> NOT_FOUND
```

Cần phân biệt ba trường hợp:

- **Khóa chưa tồn tại:** hệ thống có thể trả trạng thái không tìm thấy, giá trị đặc biệt hoặc lỗi tùy API. Không nên suy luận “không tìm thấy” tương đương chuỗi rỗng hoặc số `0`.
- **Khóa đã tồn tại:** lệnh ghi có thể thay thế giá trị cũ hoặc áp dụng chính sách `insert-if-absent` / cập nhật có điều kiện, tùy khả năng của DBMS.
- **Giá trị cần cập nhật một phần:** nếu kho lưu cả giá trị như một khối, ứng dụng thường phải đọc, sửa rồi ghi lại toàn bộ; một số hệ hỗ trợ trực tiếp phép cập nhật trên cấu trúc con.

Tra cứu theo **khóa chính xác** thường rất hiệu quả vì hệ thống có thể dùng bảng băm, cây hoặc cấu trúc lập chỉ mục khác để tìm vị trí dữ liệu mà không phải dò mọi mục. Trong nhiều triển khai, chi phí tra cứu bằng hàm băm có thể gần `O(1)` trung bình, nhưng **đó không phải cam kết cho mọi sản phẩm hay mọi tình huống**: độ trễ thực tế còn phụ thuộc mạng, bộ nhớ, đĩa, phân vùng, kích thước giá trị và tải của máy chủ.

**Hạn chế then chốt:** biết một phần khóa, tên thuộc tính nằm trong giá trị hoặc điều kiện lọc bất kỳ **chưa đủ** để bảo đảm tra cứu nhanh. Tính năng liệt kê khóa theo tiền tố, quét toàn bộ, truy vấn JSON hay chỉ mục phụ phụ thuộc vào từng hệ thống cụ thể.

## 3. Ví dụ xuyên suốt: lưu và truy xuất giỏ hàng

Giả sử ứng dụng thương mại điện tử có hai người dùng:

| Người dùng | Khóa giỏ hàng | Giá trị minh họa |
| --- | --- | --- |
| 42 | `cart:user:42` | `{"items":[{"sku":"A12","qty":2}]}` |
| 77 | `cart:user:77` | `{"items":[{"sku":"B05","qty":1}]}` |

Giá trị đầy đủ cho giỏ của người dùng 42 có thể là:

```json
{
  "user_id": 42,
  "items": [
    {"sku": "A12", "qty": 2},
    {"sku": "C03", "qty": 1}
  ],
  "updated_at": "2026-12-15T02:00:00Z"
}
```

Ứng dụng tạo khóa theo một quy tắc thống nhất: `"cart:user:" + user_id`. Khi người dùng 42 mở trang giỏ hàng:

1. Hệ thống đã nhận diện người dùng 42 sau bước xác thực.
2. Ứng dụng tạo khóa `cart:user:42` theo quy tắc đã chọn.
3. Ứng dụng gọi `GET("cart:user:42")`.
4. Kho dữ liệu trả về giá trị hoặc báo chưa tồn tại.
5. Ứng dụng giải mã giá trị, kiểm tra định dạng và hiển thị danh sách sản phẩm.

Khi người dùng tăng số lượng `A12` từ 2 lên 3, ứng dụng phải cập nhật giá trị liên quan. Nếu hệ thống chỉ hỗ trợ ghi cả giá trị, luồng đơn giản là:

```text
cart = GET("cart:user:42")
item = FIND_BY_SKU(cart.items, "A12")
item.qty = 3
PUT("cart:user:42", ENCODE(cart))
```

Ở đây `FIND_BY_SKU` là **mã giả của ứng dụng** để duyệt mảng `items` và tìm phần tử có `sku = "A12"`; đây không phải lệnh chung của DBMS. Trong mã thật, ứng dụng cần xử lý trường hợp không tìm thấy phần tử, kiểm tra đầu vào và tránh ghi đè các cập nhật đồng thời.

Cách thiết kế này giúp lấy **toàn bộ giỏ hàng của một người dùng** với một khóa. Nhưng nếu mỗi giỏ có hàng nghìn sản phẩm, ghi lại toàn bộ khối JSON mỗi lần đổi một số lượng có thể tốn băng thông, bộ nhớ và gây tranh chấp cập nhật. Khi đó có thể cân nhắc lưu từng mục, dùng kiểu dữ liệu có khả năng cập nhật từng trường, hoặc chuyển cách mô hình hóa.

## 4. Thiết kế khóa: quyết định khả năng truy cập

Trong key–value, **khóa chính là đường đi chủ yếu đến dữ liệu**. Vì vậy thiết kế khóa cần xuất phát từ câu hỏi: “Ứng dụng biết thông tin nào ngay lúc cần đọc?”

### 4.1. Quy ước đặt khóa

Một cách đặt khóa dễ quản lý:

```text
<domain>:<entity>:<stable-id>[:<subresource>]

cart:user:42
profile:user:42
session:8f3c
inventory:sku:A12
```

Đây chỉ là **quy ước ứng dụng**; các dấu `:` không mặc nhiên có ý nghĩa phân cấp với mọi DBMS.

Khóa tốt thường có những đặc điểm:

- **Xác định được từ dữ liệu đầu vào của thao tác đọc.** Nếu muốn đọc giỏ hàng bằng `user_id`, nên có quy tắc tạo khóa nhất quán từ `user_id`.
- **Ổn định và duy nhất** trong không gian phù hợp. Dùng mã định danh bền vững thường an toàn hơn tên người dùng có thể đổi.
- **Có tiền tố theo miền sử dụng** để tránh đụng tên giữa phiên, giỏ hàng và hồ sơ.
- **Có kích thước hợp lý**: khóa quá dài làm tăng chi phí lưu trữ và truyền tải.
- **Không lộ bí mật hoặc dữ liệu cá nhân trong khóa**: khóa có thể xuất hiện trong log, bản đo đạc hay công cụ quản trị. Ví dụ nên dùng `user:42` thay vì đặt email hoặc mật khẩu vào tên khóa.

Lưu ý: đặt các khóa `order:1`, `order:2`, `order:3` **không bảo đảm** DBMS cho phép truy vấn “mọi order trong một khoảng” một cách hiệu quả. Khả năng duyệt khóa, sắp xếp theo tiền tố hay tìm theo khoảng là tính năng triển khai riêng.

### 4.2. Một đối tượng có nhiều cách tra cứu

Giả sử hồ sơ được lưu ở:

```text
user:42 -> {"id":42,"email":"lan@example.test","name":"Lan"}
```

Truy vấn “lấy hồ sơ có ID 42” rất trực tiếp. Nhưng “tìm người dùng có email `lan@example.test`” không thể suy ra khóa `user:42` chỉ từ email nếu không có thông tin bổ sung.

Ứng dụng có thể xây dựng **ánh xạ phụ**:

```text
user:42                          -> {"id":42,"email":"lan@example.test","name":"Lan"}
user-id-by-email:lan@example.test -> 42
```

Khi tìm bằng email, trước hết tra ánh xạ email → ID, sau đó dùng ID tra hồ sơ. Cách này giải quyết một mẫu truy cập mới nhưng tạo thêm trách nhiệm:

1. Khi tạo người dùng, phải ghi **cả hồ sơ lẫn ánh xạ email**.
2. Khi đổi email, phải bỏ ánh xạ cũ và thêm ánh xạ mới.
3. Khi xóa hồ sơ, phải cập nhật hoặc xóa ánh xạ phụ.
4. Khi hai yêu cầu cùng muốn dùng một email, phải có cơ chế **tránh trùng và xử lý tranh chấp**.

Nếu các thao tác liên quan được thực hiện riêng rẽ, lỗi hoặc mất kết nối ở giữa có thể khiến ánh xạ email và hồ sơ **không đồng bộ**. Một số DBMS cung cấp giao dịch nhiều khóa hoặc chỉ mục thứ cấp, nhưng mô hình key–value thuần túy **không tự động bảo đảm** điều đó.

## 5. Giới hạn biểu diễn: dữ liệu có thể lưu được nhưng khó hỏi hoặc ràng buộc

“Giới hạn biểu diễn” **không có nghĩa** mô hình khóa–giá trị không thể lưu dữ liệu phức tạp. Bạn có thể mã hóa một cấu trúc lồng nhau thành giá trị. Khác biệt nằm ở chỗ các **mối quan hệ, điều kiện lọc và quy tắc nhất quán** thường không phải là thành phần có sẵn của mô hình tối thiểu.

| Nhu cầu | Làm với key–value thuần túy | Rủi ro hoặc chi phí cần cân nhắc |
| --- | --- | --- |
| Đọc phiên đăng nhập bằng mã phiên | Tra một khóa `session:<id>`. | Phải quản lý thời hạn và bảo mật phiên. |
| Lấy giỏ hàng của một người dùng | Tra khóa `cart:user:<id>`. | Giá trị quá lớn và cập nhật đồng thời có thể khó xử lý. |
| Tìm mọi giỏ hàng chứa `sku = "A12"` | Không suy ra được khóa từ SKU; cần quét, chỉ mục phụ hoặc chức năng tìm kiếm bổ sung. | Truy vấn tốn tài nguyên, chỉ mục có thể lệch với dữ liệu gốc. |
| Lấy mọi đơn hàng của một khách hàng | Cần thiết kế danh sách khóa đơn hàng theo khách hàng, hoặc có tính năng truy vấn phụ. | Cập nhật thêm/xóa đơn phải đồng bộ các ánh xạ. |
| Ghép đơn hàng với hồ sơ khách hàng | Ứng dụng có thể đọc nhiều khóa rồi ghép kết quả. | Nhiều lượt đọc, độ trễ và nhất quán giữa các khóa. |
| Bảo đảm đơn luôn trỏ tới khách hàng có thật | Cần kiểm tra và cơ chế đồng bộ ở tầng khác, hoặc khả năng đặc biệt của DBMS. | Không có khóa ngoại chung cho mọi kho key–value. |
| Lọc và tổng hợp theo ngày, trạng thái, số tiền | Cần bảng/tập chỉ mục riêng, tiền tính toán hoặc hệ có công cụ truy vấn phù hợp. | Chi phí ghi, đồng bộ, bảo trì và kiểm thử cao hơn. |

Ví dụ, câu SQL trên cơ sở dữ liệu quan hệ:

```sql
SELECT o.order_id, c.full_name
FROM orders AS o
JOIN customers AS c
  ON o.customer_id = c.customer_id
WHERE o.status = 'paid';
```

diễn đạt rõ phép nối qua khóa ngoại và điều kiện lọc. Với kho key–value tối thiểu, muốn trả cùng kết quả có thể phải biết trước những khóa đơn hàng cần đọc, truy xuất chúng, lọc trạng thái trong ứng dụng, rồi tiếp tục tra các khóa khách hàng. **Khả năng lưu được dữ liệu không đồng nghĩa với khả năng biểu đạt và thực thi hiệu quả mọi truy vấn trên dữ liệu đó.**

### 5.1. Không có một lược đồ bảng thống nhất

Giá trị có thể được mã hóa như:

```json
{"name":"Lan","age":25}
```

hoặc:

```json
{"name":"Minh","phone":"0900000000"}
```

Nếu DBMS coi cả hai là giá trị không trong suốt (*opaque values*), nó không biết trường `age` bắt buộc hay `phone` có định dạng hợp lệ. Ứng dụng phải định nghĩa, xác thực, phiên bản hóa và di trú cấu trúc giá trị nếu cần.

Điều này **không có nghĩa “key–value không có schema”**: có thể có **lược đồ ở tầng ứng dụng**, quy tắc mã hóa hoặc tính năng xác thực của sản phẩm. Vấn đề là một tập cặp khóa–giá trị tự nó chưa quy định tập thuộc tính, kiểu và ràng buộc giống lược đồ quan hệ.

### 5.2. Không có quan hệ và khóa ngoại ở mức mô hình tối thiểu

Hai khóa:

```text
order:101 -> {"customer_id":42,"total":150000}
user:42   -> {"name":"Lan"}
```

hoàn toàn có thể cùng tồn tại. Tuy nhiên, trường `customer_id` bên trong giá trị của `order:101` **không tự trở thành khóa ngoại** tham chiếu `user:42`. Khi xóa `user:42`, mô hình tối thiểu không tự ngăn xóa, tự xóa đơn hàng hay sửa mọi tham chiếu liên quan.

Để bảo vệ tính toàn vẹn liên khóa, cần cơ chế do ứng dụng điều phối hoặc DBMS cung cấp, chẳng hạn giao dịch, kiểm tra ràng buộc hoặc lựa chọn lại cách thiết kế dữ liệu.

### 5.3. Tìm kiếm theo giá trị không phải truy cập theo khóa

Giả sử phải tìm mọi phiên đăng nhập có `role = "admin"`. Nếu các khóa phiên là chuỗi ngẫu nhiên như `session:8f3c` và `session:2b10`, từ giá trị `role` không thể tính được ngay khóa tương ứng.

Các giải pháp khả dĩ là duyệt các mục (nếu DBMS cho phép), duy trì ánh xạ phụ từ role đến tập mã phiên, dùng công cụ tìm kiếm được tích hợp, hoặc chuyển dữ liệu cần lọc/tổng hợp sang kho phù hợp. Mỗi giải pháp thay đổi chi phí ghi, đọc, đồng bộ và vận hành.

## 6. Vấn đề cập nhật đồng thời: dễ mất dữ liệu nếu đọc–sửa–ghi

Giả sử giỏ hàng hiện có `qty = 1`. Hai yêu cầu gần như đồng thời đều muốn **tăng số lượng thêm 1**:

| Thời điểm | Yêu cầu A | Yêu cầu B |
| --- | --- | --- |
| 1 | `GET` nhận `qty = 1` | |
| 2 | | `GET` nhận `qty = 1` |
| 3 | Tính `1 + 1 = 2` | |
| 4 | | Tính `1 + 1 = 2` |
| 5 | Ghi `qty = 2` | |
| 6 | | Ghi `qty = 2` |

Kết quả lưu là `2`, trong khi hai lần tăng hợp lệ phải cho kết quả `3`. Đây là ví dụ **lost update (mất cập nhật)**.

Hướng xử lý tùy DBMS và kiểu giá trị:

- Dùng **phép tăng nguyên tử** nếu DBMS có hỗ trợ trên trường/kiểu dữ liệu đang dùng.
- Dùng **compare-and-set (CAS)** hoặc ghi có điều kiện với số phiên bản: chỉ ghi khi giá trị chưa đổi, nếu xung đột thì đọc lại và thử lại có giới hạn.
- Dùng **giao dịch hoặc cơ chế khóa** phù hợp nếu phải cập nhật nhiều mục.
- Cân nhắc đổi cách lưu: ví dụ số lượng từng SKU bằng các khóa riêng nếu đúng mẫu truy cập, đồng thời đánh giá lại các thao tác cần nhất quán xuyên SKU.

**Đừng suy diễn:** một lệnh `SET` trên **một khóa** có thể nguyên tử trong một số sản phẩm, nhưng chuỗi `GET → tính toán → SET` không vì thế mà tự động trở thành một giao dịch. Các đảm bảo về ghi nguyên tử, giao dịch đa khóa, độ bền và tính nhất quán phải tra theo DBMS cụ thể.

## 7. Hết hạn dữ liệu, lưu trữ và phân phối: tính năng cần đánh giá riêng

Mô hình key–value thường được dùng để lưu session, cache và các giá trị truy cập nhanh. Nhưng **mô hình dữ liệu không quy định dữ liệu phải nằm trong RAM, phải hết hạn hay phải mất khi khởi động lại**.

| Khái niệm | Ý nghĩa | Câu hỏi cần hỏi |
| --- | --- | --- |
| **TTL (time to live)** | Khoảng tồn tại mong muốn của một mục nếu DBMS hỗ trợ hết hạn. | Khóa có hết hạn đúng lúc không? Khi hết hạn, thao tác đọc sẽ thấy gì? |
| **Eviction (loại bỏ vì thiếu tài nguyên)** | Chính sách loại bớt mục khi chạm giới hạn bộ nhớ/dung lượng. | Khi đầy, hệ thống báo lỗi hay loại dữ liệu nào? |
| **Durability (độ bền dữ liệu)** | Khả năng dữ liệu đã ghi sống sót qua lỗi hoặc khởi động lại theo cam kết cấu hình. | Có lưu đĩa, log, snapshot hoặc sao lưu? Khôi phục được đến mốc nào? |
| **Replication (nhân bản)** | Duy trì bản sao trên nhiều nút. | Đọc sau ghi có luôn thấy giá trị mới nhất không? Khi một nút lỗi thì thế nào? |
| **Partitioning / sharding (phân vùng)** | Phân chia các khóa trên nhiều nút. | Khóa được phân bố đều không? Có khóa nào bị truy cập quá nhiều? |

### TTL không phải bảo đảm vĩnh viễn

Ví dụ phiên đăng nhập hết hạn sau 30 phút:

```text
PUT("session:8f3c", {"user_id":42}, ttl=1800_seconds)
```

Đây là **mã giả** cho hệ hỗ trợ TTL. Ứng dụng phải xử lý tình huống khóa không còn vì hết hạn, bị xóa chủ động, bị loại khỏi cache hoặc gặp lỗi lưu trữ. Với dữ liệu nghiệp vụ như đơn hàng đã thanh toán, không nên dựa vào hệ cache có thể loại bỏ mục như nguồn dữ liệu duy nhất nếu yêu cầu phải lưu bền vững.

### Khóa nóng và phân bố tải

Khóa `settings:global` có thể bị hàng trăm nghìn yêu cầu đọc cùng lúc, tạo **hot key** trong một số kiến trúc phân vùng theo khóa. Khóa chứa chuỗi thời gian tăng dần hoặc quy ước chưa hợp lý cũng có thể khiến tải không đều, tùy thuật toán phân vùng.

Giải pháp phụ thuộc loại thao tác: cache phía ứng dụng, nhân bản/đọc phân tán, phân tách khóa, điều chỉnh topology hoặc kiến trúc; không thể chỉ nhìn vào độ dài khóa để dự đoán tải.

## 8. Chọn mô hình khóa–giá trị hay mô hình khác?

Hãy xuất phát từ **mẫu truy cập (access pattern)**, quy tắc toàn vẹn, nhu cầu truy vấn, điều kiện đồng thời và độ bền dữ liệu.

| Nhu cầu chính | Mô hình thường đáng cân nhắc | Lý do |
| --- | --- | --- |
| Tra cứu cấu hình bằng tên cấu hình | Khóa–giá trị | Đã biết khóa; thao tác đơn giản. |
| Lưu session bằng token ngẫu nhiên | Khóa–giá trị, với cơ chế TTL phù hợp | Tra cứu trực tiếp và kiểm soát vòng đời phiên. |
| Cache kết quả theo tham số truy vấn | Khóa–giá trị | Có thể tạo khóa cache xác định từ đầu vào; cần xử lý vô hiệu hóa cache. |
| Hồ sơ có tài liệu lồng nhau, truy vấn theo nhiều trường | Tài liệu (document) nếu sản phẩm có bộ lọc/chỉ mục thích hợp | Biểu diễn cấu trúc lồng nhau và tra cứu theo thuộc tính thuận lợi hơn. |
| Đơn hàng, khách hàng, thanh toán cần khóa ngoại và giao dịch nhiều bảng | Quan hệ | Lược đồ, ràng buộc, SQL và giao dịch nhiều bản ghi phù hợp. |
| Khám phá mạng liên kết và tìm đường giữa các thực thể | Đồ thị | Liên kết là trọng tâm của mô hình và truy vấn. |
| Báo cáo tổng hợp lịch sử theo nhiều chiều | Quan hệ/kho phân tích | Cần lọc, nhóm, kết hợp, tổng hợp dữ liệu phức tạp. |

Đây là những **gợi ý theo nhu cầu**, không phải quy tắc cố định. Hệ quản trị hiện đại có thể kết hợp nhiều tính năng: một sản phẩm key–value có kiểu dữ liệu phong phú hoặc chỉ mục; một DBMS quan hệ cũng có thể lưu JSON và cung cấp tra cứu theo khóa rất nhanh.

Một kiến trúc thực tế có thể dùng **kho quan hệ làm nguồn dữ liệu chính** cho đơn hàng và thanh toán, đồng thời dùng **key–value làm cache hoặc nơi quản lý session**. Khi kết hợp, phải xác định dữ liệu nào là nguồn sự thật, cách vô hiệu hóa cache và cách phục hồi khi cache mất dữ liệu.

## 9. Những quyết định cần làm rõ khi thiết kế

Trước khi chọn kho khóa–giá trị, hãy trả lời các câu hỏi:

1. **Biết khóa từ đâu?** Mọi yêu cầu đọc có sẵn mã phiên, mã người dùng hoặc mã sản phẩm không?
2. **Có cần tìm theo giá trị?** Có cần lọc theo ngày, email, trạng thái hoặc tính tổng? Nếu có, dùng chỉ mục, dữ liệu tiền tính hay kho nào để đáp ứng?
3. **Giá trị có cấu trúc gì và lớn đến đâu?** Giá trị là số đơn, chuỗi, JSON hay tập hợp? Có thường xuyên sửa một phần nhỏ không?
4. **Khóa mang thông tin nhạy cảm không?** Quy ước đặt tên có tiết lộ email, token hoặc dữ liệu nghiệp vụ trong log không?
5. **Các khóa có liên quan nhau không?** Có cần bảo đảm quan hệ, tính duy nhất, cập nhật nhiều khóa cùng thành công hoặc cùng thất bại?
6. **Có cập nhật đồng thời không?** Có cần CAS, thao tác nguyên tử, phiên bản dữ liệu hoặc giao dịch?
7. **Có được phép mất/hết hạn dữ liệu không?** TTL, eviction, lưu đĩa, sao lưu, phục hồi và độ bền được yêu cầu ở mức nào?
8. **Tải có tập trung vào một vài khóa không?** Cần đo kích thước giá trị, phân bố truy cập, độ trễ và các khóa nóng.
9. **Kết nối và giám sát thế nào?** Cần quy định thời gian chờ, retry an toàn, giới hạn kết nối, quyền truy cập và số liệu vận hành.

Các câu hỏi này nối việc học **mô hình dữ liệu** với các phần sau của nền tảng cơ sở dữ liệu: thiết kế lược đồ, ràng buộc, giao dịch, truy cập đồng thời, chỉ mục và vận hành.

## 10. Bài tập áp dụng

### Bài 1 — Chọn khóa

Ứng dụng cần hiển thị **thông tin kho của SKU A12**. Biết rằng mỗi SKU có một bản ghi tồn kho, hãy đề xuất khóa.

**Gợi ý đáp án:** `inventory:sku:A12`. Ứng dụng tạo khóa từ SKU đã biết và tra cứu trực tiếp. Nếu cần truy vấn “mọi sản phẩm còn dưới 5 đơn vị”, chỉ khóa theo SKU là chưa đủ để tìm nhanh mà không có cách truy vấn/đánh chỉ mục bổ sung.

### Bài 2 — Tìm theo thuộc tính không nằm trong khóa

Ứng dụng lưu:

```text
user:42 -> {"name":"Lan","city":"Hà Nội"}
user:77 -> {"name":"Minh","city":"Đà Nẵng"}
```

Hỏi: có thể lấy **mọi người dùng ở Hà Nội** bằng đúng một lần `GET("Hà Nội")` không?

**Đáp án:** không, vì `"Hà Nội"` là giá trị bên trong các bản ghi chứ không phải khóa của một ánh xạ đã thiết kế. Cần cơ chế tìm kiếm, chỉ mục phụ (ví dụ ánh xạ thành phố → các ID người dùng), quét, hoặc mô hình khác tùy quy mô và nhu cầu.

### Bài 3 — Phát hiện lỗi toàn vẹn

Hệ thống lưu:

```text
order:101 -> {"customer_id":42,"total":150000}
```

nhưng khóa `user:42` đã bị xóa. Hỏi: mô hình key–value thuần túy có tự từ chối trạng thái này không?

**Đáp án:** không. Một tham chiếu nằm trong giá trị không tự động được kiểm tra như khóa ngoại trong mô hình quan hệ. Ứng dụng hoặc DBMS cụ thể phải bổ sung cơ chế kiểm tra và đồng bộ nếu nghiệp vụ yêu cầu.

### Bài 4 — Đánh giá hai thiết kế giỏ hàng

- **Thiết kế A:** một khóa `cart:user:42` chứa toàn bộ JSON giỏ hàng.
- **Thiết kế B:** các khóa `cart:user:42:sku:A12`, `cart:user:42:sku:C03`, mỗi khóa chứa số lượng từng SKU.

Hỏi: thiết kế nào giúp lấy toàn bộ giỏ hàng bằng một lần đọc theo khóa? Thiết kế nào dễ sửa riêng số lượng một SKU?

**Đáp án:** A thuận tiện để đọc toàn bộ giỏ bằng một khóa; B có thể thuận tiện để cập nhật riêng một SKU. Nhưng B cần thêm cách xác định **tập khóa SKU** thuộc giỏ, ví dụ danh sách được quản lý riêng hoặc khả năng quét theo tiền tố của DBMS. Nếu cần ghi toàn bộ giỏ một cách nguyên tử, B cũng tạo ra bài toán phối hợp nhiều khóa.

### Bài 5 — Chọn nơi lưu dữ liệu

Ứng dụng cần lưu **đơn hàng đã thanh toán** để đối soát nhiều năm, đồng thời cần cache giá vận chuyển theo vùng trong 5 phút.

**Gợi ý đáp án:** nên cân nhắc nguồn dữ liệu bền vững, có ràng buộc và giao dịch phù hợp cho đơn hàng; dùng key–value với TTL làm cache giá vận chuyển nếu đáp ứng được yêu cầu. Cần quy định hành vi khi cache hết hạn hoặc mất; không nên xem cache có khả năng bị loại bỏ dữ liệu như sổ cái duy nhất.

## Ghi nhớ

**Mô hình khóa–giá trị mạnh khi truy cập bằng khóa đã biết**: cấu trúc khái niệm đơn giản và khả năng tra cứu trực tiếp. Đổi lại, **tìm kiếm theo nội dung giá trị, liên kết nhiều thực thể, kiểm tra ràng buộc liên khóa và giao dịch nhiều mục** có thể cần cơ chế phụ hoặc mô hình khác. Tách bạch **năng lực của mô hình** với **tính năng của DBMS cụ thể** giúp đánh giá đúng ưu điểm, giới hạn và chi phí vận hành của giải pháp.
