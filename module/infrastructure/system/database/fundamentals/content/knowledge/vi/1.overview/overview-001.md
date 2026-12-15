# Dữ liệu, thông tin và cơ sở dữ liệu: khái niệm và mối liên hệ

> **Chương:** Bức tranh tổng thể  
> **Mô-đun:** DATABASE_FUNDAMENTALS

Khi một khách hàng đặt hàng, hệ thống có thể ghi nhận mã đơn, thời điểm đặt, sản phẩm, số lượng và số tiền. Các giá trị được ghi nhận là **dữ liệu**. Khi kết hợp chúng để trả lời câu hỏi “Hôm nay có bao nhiêu đơn đã thanh toán và tổng giá trị là bao nhiêu?”, ta tạo ra **thông tin** phục vụ một mục đích. Để nhiều người và nhiều chức năng có thể lưu, tìm, sửa và khai thác các bản ghi đó nhất quán, ứng dụng thường sử dụng **cơ sở dữ liệu**.

Ba khái niệm này liên quan chặt chẽ nhưng không đồng nghĩa. Phân biệt được chúng là nền tảng để học mô hình quan hệ và phi quan hệ, bảng và khóa, ràng buộc toàn vẹn, SQL, giao dịch, truy cập đồng thời, chỉ mục và cách vận hành hệ thống dữ liệu.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích dữ liệu, thông tin và cơ sở dữ liệu bằng ví dụ cụ thể.
2. Mô tả cách dữ liệu được ghi nhận, tổ chức, truy vấn và diễn giải thành thông tin.
3. Phân biệt cơ sở dữ liệu với **hệ quản trị cơ sở dữ liệu (DBMS)** và ứng dụng sử dụng nó.
4. Nhận biết vì sao ngữ cảnh, chất lượng dữ liệu và quy tắc nghiệp vụ quyết định độ tin cậy của thông tin.

## 1. Dữ liệu là gì?

**Dữ liệu (data)** là các giá trị hoặc biểu diễn được ghi nhận về sự vật, sự kiện, trạng thái hay quan sát. Dữ liệu có thể ở dạng số, chữ, ngày giờ, hình ảnh, âm thanh, tọa độ, bản ghi cảm biến hoặc tài liệu.

Ví dụ trong một cửa hàng:

| Giá trị được ghi nhận | Có thể biểu thị |
|---|---|
| `DH101` | Mã một đơn hàng |
| `2026-12-14` | Ngày đặt đơn hàng |
| `SP01` | Mã sản phẩm |
| `2` | Số lượng sản phẩm được mua |
| `35000` | Đơn giá, nếu quy ước đơn vị là VND |
| `PAID` | Trạng thái thanh toán theo quy ước của ứng dụng |

Riêng giá trị `35000` chưa cho biết đó là giá bán, số lượng, số dư hay một mã định danh. Muốn hiểu nó, ta cần biết **trường dữ liệu**, **đơn vị**, **đối tượng**, **thời điểm** và **quy tắc ghi nhận**. Dữ liệu có thể mang ý nghĩa ngay khi được tạo ra; vấn đề là ý nghĩa đó có đủ rõ và phù hợp với câu hỏi đang cần trả lời hay không.

### Các dạng dữ liệu thường gặp

- **Có cấu trúc:** được tổ chức theo một khuôn dạng xác định, chẳng hạn các cột `order_id`, `quantity` và `unit_price` trong bảng đơn hàng.
- **Bán cấu trúc:** có nhãn hoặc cấu trúc linh hoạt, chẳng hạn đối tượng JSON chứa thông tin đơn hàng.
- **Phi cấu trúc:** văn bản tự do, ảnh chụp hóa đơn, bản ghi âm cuộc gọi. Chúng vẫn có thể kèm siêu dữ liệu để tìm kiếm và quản lý.

Ví dụ, cùng một đơn hàng có thể được biểu diễn bằng JSON:

```json
{
  "order_id": "DH101",
  "ordered_at": "2026-12-14",
  "payment_status": "PAID",
  "items": [
    { "product_id": "SP01", "quantity": 2, "unit_price_vnd": 35000 },
    { "product_id": "SP02", "quantity": 3, "unit_price_vnd": 10000 }
  ]
}
```

JSON là **cách biểu diễn dữ liệu**; bản thân một đoạn JSON không tự động là cơ sở dữ liệu. Tương tự, một hàng trong bảng tính là dữ liệu, còn cả tệp bảng tính không mặc nhiên có các cơ chế quản lý của DBMS.

**Siêu dữ liệu (metadata)** là dữ liệu mô tả dữ liệu: tên trường, kiểu dữ liệu, ý nghĩa, đơn vị, nguồn thu thập, thời điểm cập nhật hoặc quyền truy cập. Chẳng hạn, mô tả “`unit_price_vnd` là giá của một đơn vị sản phẩm tại thời điểm đặt hàng, đơn vị VND” giúp người khác diễn giải con số đúng cách.

## 2. Thông tin là gì?

**Thông tin (information)** là dữ liệu đã được lựa chọn, đối chiếu, xử lý hoặc đặt vào **ngữ cảnh** để trả lời một câu hỏi hay giảm sự không chắc chắn cho người sử dụng.

Thông tin không nhất thiết phải trải qua phép tính phức tạp. Một bản ghi `DH101` có trạng thái `PAID` đã trở thành thông tin hữu ích khi nhân viên hỏi “Đơn DH101 đã được thanh toán chưa?”. Ngược lại, một bảng tổng hợp rất lớn vẫn ít hữu ích nếu không xác định rõ nó đo cái gì và trong khoảng thời gian nào.

Xem dữ liệu ghi nhận tại cửa hàng sau:

| Mã đơn | Ngày đặt | Trạng thái | Sản phẩm | Số lượng | Đơn giá (VND) |
|---|---|---|---|---:|---:|
| DH101 | 2026-12-14 | PAID | SP01 – Sổ tay | 2 | 35.000 |
| DH101 | 2026-12-14 | PAID | SP02 – Bút bi | 3 | 10.000 |
| DH102 | 2026-12-14 | PENDING | SP01 – Sổ tay | 1 | 35.000 |

Quy ước: `PAID` nghĩa là đã thanh toán, `PENDING` nghĩa là chưa thanh toán. Mỗi dòng ở đây mô tả **một sản phẩm trong một đơn hàng**; hai dòng của `DH101` vẫn chỉ thuộc **một** đơn.

Từ các dòng trên, ta có thể trả lời:

- **Đơn DH101 có giá trị hàng hóa bao nhiêu?** `2 × 35.000 + 3 × 10.000 = 100.000 VND`.
- **Ngày 14/12/2026 có bao nhiêu đơn đã thanh toán?** `1` đơn: `DH101`. Không được đếm hai dòng sản phẩm thành hai đơn.
- **Tổng giá trị hàng hóa của các đơn đã thanh toán trong ngày đó?** `100.000 VND`. Đơn `DH102` chưa thanh toán nên không được đưa vào phép tính này.

Các kết quả trên được hiểu **theo quy ước minh họa**: chưa xét phí vận chuyển, chiết khấu, hoàn tiền hoặc điều chỉnh. Nếu mục tiêu là tính doanh thu kế toán, hệ thống cần quy tắc ghi nhận doanh thu riêng; tổng giá trị đơn đã thanh toán không đương nhiên bằng doanh thu kế toán.

Một báo cáo tốt vì vậy phải nêu được: **chỉ số là gì, phạm vi là gì, khoảng thời gian nào, đơn vị nào và cách tính ra sao**. Con số `100000` đứng một mình là dữ liệu; câu “Tổng giá trị hàng hóa của các đơn `PAID` ngày 14/12/2026 là 100.000 VND” cung cấp thông tin có thể kiểm tra và sử dụng.

### Dữ liệu, thông tin và tri thức khác nhau thế nào?

- **Dữ liệu:** “`DH101`, `SP01`, `2`, `35000`”.
- **Thông tin:** “Đơn `DH101` có 2 sổ tay với tổng giá trị 70.000 VND cho sản phẩm này”.
- **Tri thức hoặc hiểu biết nghiệp vụ:** “Sổ tay bán tốt vào đầu tuần trong nhiều tuần liên tiếp” — nhận định cần thêm nhiều quan sát, cách so sánh và kiểm chứng.
- **Quyết định:** “Điều chỉnh kế hoạch nhập hàng” — hành động còn phụ thuộc tồn kho, ngân sách và dự báo.

Thông tin không tự bảo đảm một quyết định đúng. Chất lượng dữ liệu, giả định phân tích và bối cảnh kinh doanh đều có ảnh hưởng.

## 3. Cơ sở dữ liệu là gì?

**Cơ sở dữ liệu (database)** là một tập hợp dữ liệu được tổ chức và quản lý để có thể lưu trữ, truy xuất, cập nhật và sử dụng theo những quy tắc xác định. Cơ sở dữ liệu giúp nhiều thao tác cùng làm việc với một nguồn dữ liệu có cấu trúc hoặc mô hình đã biết.

Cơ sở dữ liệu không nhất thiết phải rất lớn hay chạy trên nhiều máy chủ. Ví dụ, một ứng dụng nhỏ có thể dùng cơ sở dữ liệu SQLite lưu trong một tệp. Điểm mấu chốt nằm ở **cách dữ liệu được tổ chức và quản lý**, không phải số tệp hay dung lượng.

### Phân biệt bốn khái niệm dễ nhầm

| Khái niệm | Vai trò | Ví dụ tại cửa hàng |
|---|---|---|
| **Dữ liệu** | Các giá trị hoặc bản ghi được ghi nhận | `DH101`, ngày đặt, số lượng, đơn giá |
| **Cơ sở dữ liệu** | Tập hợp bản ghi được tổ chức để quản lý và khai thác | Dữ liệu khách hàng, sản phẩm, đơn hàng và các dòng hàng |
| **Hệ quản trị cơ sở dữ liệu (DBMS)** | Phần mềm quản lý cơ sở dữ liệu, xử lý truy vấn, cập nhật và các cơ chế kiểm soát | PostgreSQL, MySQL, SQLite |
| **Ứng dụng** | Giao diện và chức năng giải quyết nhu cầu người dùng, thường tương tác với DBMS | Website đặt hàng, phần mềm bán hàng |

Người dùng thường thao tác với **ứng dụng**; ứng dụng gửi yêu cầu đến **DBMS**; DBMS đọc hoặc thay đổi dữ liệu trong **cơ sở dữ liệu** theo quyền và quy tắc được cấu hình. SQL là một ngôn ngữ phổ biến để tương tác với cơ sở dữ liệu quan hệ thông qua DBMS.

Không nên hiểu “cơ sở dữ liệu” và “hệ quản trị cơ sở dữ liệu” là cùng một thứ. Chẳng hạn, PostgreSQL là một DBMS; dữ liệu đơn hàng do PostgreSQL quản lý thuộc về một cơ sở dữ liệu cụ thể.

### Cơ sở dữ liệu tổ chức dữ liệu như thế nào?

Trong **cơ sở dữ liệu quan hệ**, dữ liệu thường được mô hình hóa thành các **bảng**. Một bản thiết kế đơn giản có thể gồm:

| Bảng | Trường tiêu biểu | Ý nghĩa |
|---|---|---|
| `customers` | `customer_id`, `name` | Danh sách khách hàng |
| `products` | `product_id`, `name` | Danh sách sản phẩm |
| `orders` | `order_id`, `customer_id`, `ordered_at`, `payment_status` | Thông tin chung của từng đơn |
| `order_items` | `order_id`, `product_id`, `quantity`, `unit_price` | Các sản phẩm được mua trong từng đơn |

`order_id` có thể là **khóa chính** của bảng `orders` để phân biệt các đơn. Trường `order_id` trong `order_items` là **khóa ngoại** tham chiếu đến đơn tương ứng. Một đơn có thể có nhiều dòng hàng. Các khóa và ràng buộc giúp hạn chế tình huống một dòng hàng tham chiếu đến đơn không tồn tại.

Việc tách thông tin đơn hàng khỏi các dòng hàng còn giúp tránh lặp lại toàn bộ thông tin chung của đơn trên từng sản phẩm. Đây là một động cơ dẫn đến thiết kế bảng hợp lý và **chuẩn hóa dữ liệu**, sẽ được học sâu hơn ở các bài sau.

Trong **cơ sở dữ liệu phi quan hệ (NoSQL)**, dữ liệu có thể được mô hình hóa dưới dạng tài liệu, cặp khóa–giá trị, cột rộng hoặc đồ thị, tùy loại hệ thống. Chẳng hạn, một cơ sở dữ liệu tài liệu có thể lưu đơn hàng gần giống đối tượng JSON ở phần 1. Cả cơ sở dữ liệu quan hệ lẫn phi quan hệ đều có thể phục vụ truy vấn và cập nhật; cách biểu diễn, khả năng truy vấn và các đánh đổi phụ thuộc DBMS được chọn.

## 4. Mối liên hệ: từ sự kiện đến quyết định

```mermaid
flowchart LR
    A["Sự kiện hoặc quan sát"] --> B["Ghi nhận dữ liệu"]
    B --> C["Kiểm tra, chuẩn hóa"]
    C --> D[("Cơ sở dữ liệu")]
    D --> E["Truy vấn, kết hợp, tính toán"]
    F["Ngữ cảnh và quy tắc nghiệp vụ"] --> E
    E --> G["Thông tin có ý nghĩa"]
    G --> H["Hiểu vấn đề, ra quyết định"]
    H -. "Hành động tạo sự kiện mới" .-> A
```

Đọc sơ đồ từ trái sang phải:

1. **Phát sinh sự kiện:** khách đặt hàng hoặc thanh toán.
2. **Ghi nhận dữ liệu:** ứng dụng nhận mã đơn, các sản phẩm, số lượng, giá, trạng thái và thời điểm.
3. **Kiểm tra và lưu trữ:** dữ liệu được kiểm tra định dạng, điều kiện hợp lệ và quan hệ cần thiết rồi được ghi vào cơ sở dữ liệu.
4. **Khai thác:** ứng dụng hoặc công cụ phân tích truy vấn, lọc, kết hợp và tính toán dữ liệu.
5. **Diễn giải:** kết quả được gắn nhãn, đơn vị, khoảng thời gian và định nghĩa nghiệp vụ để trở thành thông tin hữu ích.
6. **Sử dụng:** người dùng đưa ra hành động, rồi hành động đó có thể tạo thêm dữ liệu mới.

Sơ đồ là **mô hình khái niệm**: trên hệ thống thực tế, dữ liệu có thể đi qua nhiều dịch vụ, tệp, hàng đợi hoặc kho dữ liệu trước khi được phân tích. Không phải mọi dữ liệu đều phải lưu trong cơ sở dữ liệu trước khi trở thành thông tin. Ngược lại, việc dữ liệu đã nằm trong cơ sở dữ liệu cũng không có nghĩa thông tin rút ra từ nó sẽ tự động chính xác.

### Minh họa bằng một truy vấn SQL

Giả sử dữ liệu của ví dụ nằm trong hai bảng `orders` và `order_items` đã giới thiệu. Trường `payment_status` dùng giá trị `PAID` và `PENDING`; `unit_price` là giá của một sản phẩm tại thời điểm đặt hàng, tính bằng VND.

Câu truy vấn sau tính tổng giá trị các dòng hàng thuộc **đơn đã thanh toán** trong ngày 14/12/2026:

```sql
SELECT
    o.ordered_at AS ngay,
    SUM(i.quantity * i.unit_price) AS tong_gia_tri_vnd
FROM orders AS o
JOIN order_items AS i
    ON i.order_id = o.order_id
WHERE o.payment_status = 'PAID'
  AND o.ordered_at = '2026-12-14'
GROUP BY o.ordered_at;
```

Kết quả với dữ liệu mẫu:

| ngay | tong_gia_tri_vnd |
|---|---:|
| 2026-12-14 | 100000 |

Ý nghĩa của từng bước:

- `JOIN` liên kết đơn hàng với các sản phẩm trong đơn bằng `order_id`.
- `WHERE` giới hạn chỉ các đơn đã thanh toán vào đúng ngày đang xét.
- `quantity * unit_price` tính giá trị từng dòng hàng; `SUM` cộng chúng lại.
- `GROUP BY` tổng hợp theo ngày đặt đơn, nên kết quả có một dòng cho ngày được chọn.

Cơ sở dữ liệu **lưu các dữ liệu đầu vào**; DBMS **thực thi truy vấn**; kết quả trở thành **thông tin** khi người dùng hiểu rõ định nghĩa chỉ số và phạm vi tính. Nếu ứng dụng đưa kết quả vào biểu đồ, email hay báo cáo, cách trình bày có thể giúp thông tin dễ được sử dụng hơn nhưng không thay đổi phép tính cơ sở.

## 5. Vì sao chất lượng dữ liệu và quy tắc quản lý quan trọng?

“Có dữ liệu” là điều kiện cần; “có thông tin đáng tin cậy” còn đòi hỏi dữ liệu và cách xử lý phù hợp.

| Vấn đề | Ví dụ | Ảnh hưởng đến thông tin |
|---|---|---|
| **Chính xác** | Nhập `quantity = 20` thay vì `2` | Tổng tiền bị phóng đại |
| **Đầy đủ** | Thiếu một dòng sản phẩm của đơn | Báo cáo tính thiếu giá trị |
| **Nhất quán** | Có nơi dùng `PAID`, nơi khác dùng `DaThanhToan` | Bộ lọc bỏ sót đơn |
| **Duy nhất** | Ghi nhận cùng một thanh toán hai lần | Có thể đếm trùng giao dịch |
| **Kịp thời** | Thanh toán đã thành công nhưng trạng thái chưa cập nhật | Báo cáo tại thời điểm chạy chưa phản ánh thay đổi |
| **Đúng ngữ cảnh** | Lẫn VND với USD, hoặc ngày theo múi giờ khác nhau | Kết quả dễ bị hiểu hoặc so sánh sai |
| **Truy vết được** | Không biết bản ghi đến từ hệ thống nào hoặc sửa khi nào | Khó kiểm chứng và xử lý sai lệch |

Một số cơ chế thường thấy trong DBMS hỗ trợ quản lý những vấn đề này:

- **Kiểu dữ liệu và ràng buộc:** yêu cầu số lượng lớn hơn 0, mã đơn không trùng, khóa ngoại tham chiếu hợp lệ.
- **Giao dịch:** gom các thao tác liên quan thành một đơn vị xử lý để tránh trạng thái cập nhật dở dang, ví dụ tạo đơn nhưng chưa tạo đủ dòng hàng.
- **Kiểm soát truy cập:** phân quyền ai được xem hoặc thay đổi dữ liệu, nhất là thông tin cá nhân.
- **Truy cập đồng thời:** phối hợp các yêu cầu cùng đọc/ghi để hạn chế xung đột và mất nhất quán.
- **Chỉ mục:** hỗ trợ tìm kiếm nhanh hơn theo các trường phù hợp, chẳng hạn `order_id`; chỉ mục cũng có chi phí lưu trữ và cập nhật.
- **Sao lưu và khôi phục:** giảm rủi ro mất dữ liệu khi xảy ra sự cố.

Những cơ chế này không thay thế được quy tắc nghiệp vụ đúng. DBMS có thể kiểm tra `quantity > 0` nhưng thường không thể tự biết một khách hàng *thực sự* muốn mua 2 hay 20 sản phẩm. Tương tự, truy vấn đúng cú pháp vẫn có thể trả lời sai câu hỏi nếu chọn sai thời điểm hoặc sai trạng thái.

### Dữ liệu hoạt động và dữ liệu phân tích

Một cơ sở dữ liệu phục vụ ứng dụng bán hàng thường ưu tiên ghi nhận và cập nhật đơn hàng đúng, nhanh, nhất quán. Khi cần phân tích lâu dài từ nhiều nguồn, tổ chức có thể kết hợp dữ liệu vào **kho dữ liệu (data warehouse)** để báo cáo và so sánh theo thời gian. Kho dữ liệu vẫn chứa dữ liệu được tổ chức; sự khác biệt chính nằm ở **mục đích sử dụng, cách mô hình hóa và kiểu công việc ưu tiên**. Đây là một phần trong việc lựa chọn và vận hành kiến trúc dữ liệu phù hợp.

## 6. Những nhầm lẫn cần tránh

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| “Dữ liệu và thông tin là một.” | Dữ liệu là giá trị được ghi nhận; thông tin là nội dung có ý nghĩa trong một câu hỏi và ngữ cảnh cụ thể. |
| “Cứ có một tệp là có cơ sở dữ liệu.” | Tệp có thể chỉ là nơi chứa dữ liệu; cơ sở dữ liệu còn gắn với cách tổ chức và quản lý để khai thác. Một DBMS như SQLite vẫn có thể lưu cơ sở dữ liệu trong một tệp. |
| “DBMS chính là dữ liệu.” | DBMS là phần mềm quản lý; dữ liệu là nội dung được quản lý. |
| “Cơ sở dữ liệu chỉ có bảng và SQL.” | Bảng và SQL rất phổ biến ở hệ quan hệ; các hệ phi quan hệ có mô hình và giao diện truy vấn khác. |
| “Đã lưu vào cơ sở dữ liệu thì dữ liệu chắc chắn đúng.” | DBMS giúp áp dụng ràng buộc và kiểm soát, nhưng không thể tự bảo đảm mọi dữ liệu nhập vào đều phản ánh đúng thực tế. |
| “Số tổng hợp nào cũng có thể gọi là doanh thu.” | Tên chỉ số phải theo định nghĩa nghiệp vụ; tổng giá trị đơn đã thanh toán, tiền thực nhận và doanh thu kế toán có thể khác nhau. |

## 7. Tự kiểm tra

**Câu 1.** Một cảm biến ghi `28`. Cần thêm những thông tin gì để con số này có ý nghĩa với người vận hành?

**Câu 2.** Trong bảng dữ liệu mẫu, vì sao không thể kết luận rằng có hai đơn đã thanh toán dựa vào hai dòng của `DH101`?

**Câu 3.** Nếu `DH102` đổi từ `PENDING` sang `PAID` mà mọi dữ liệu khác giữ nguyên, tổng giá trị hàng hóa của các đơn đã thanh toán ngày 14/12/2026 là bao nhiêu?

**Câu 4.** Vì sao bảng `order_items` nên giữ `unit_price` tại thời điểm đặt, thay vì chỉ tham chiếu giá hiện tại trong bảng `products`?

**Câu 5.** Khi một truy vấn SQL chạy thành công nhưng trả ra báo cáo sai, hãy nêu hai nguyên nhân có thể xảy ra ngoài lỗi cú pháp.

### Đáp án gợi ý

1. Cần biết đại lượng được đo (ví dụ nhiệt độ), đơn vị (°C), cảm biến hoặc vị trí, thời điểm đo và điều kiện/giới hạn để diễn giải.
2. Vì `DH101` là cùng một mã đơn xuất hiện trên hai **dòng sản phẩm**. Muốn đếm đơn cần đếm các `order_id` khác nhau trong tập đơn phù hợp điều kiện.
3. `100.000 + 35.000 = 135.000 VND`, theo các giả định của ví dụ và không có khoản điều chỉnh khác.
4. Giá bán hiện tại có thể thay đổi. Lưu giá tại thời điểm đặt giúp tái hiện đúng giá trị giao dịch lịch sử.
5. Ví dụ: dữ liệu bị nhập sai hoặc thiếu; dùng sai điều kiện lọc; đếm dòng hàng thành số đơn; không thống nhất đơn vị tiền, múi giờ hoặc quy tắc nghiệp vụ.

## Ghi nhớ

- **Dữ liệu** mô tả những gì được ghi nhận; **thông tin** trả lời câu hỏi dựa trên dữ liệu và ngữ cảnh.
- **Cơ sở dữ liệu** tổ chức dữ liệu để lưu, truy cập và cập nhật; **DBMS** là phần mềm quản lý và thực hiện các thao tác đó.
- **Cấu trúc, khóa, ràng buộc, giao dịch, chỉ mục và quyền truy cập** giúp dữ liệu có thể được khai thác hiệu quả và đáng tin cậy hơn.
- Một kết quả chỉ thực sự hữu ích khi có **nguồn dữ liệu phù hợp, định nghĩa chỉ số rõ ràng và cách diễn giải đúng**.
