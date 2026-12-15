# Phụ thuộc hàm đầy đủ, bộ phận và bắc cầu

## 1. Vì sao hiểu phụ thuộc hàm mới chuẩn hóa đúng?

Một cửa hàng lưu tất cả thông tin bán hàng trong bảng `order_lines_wide`. Một hàng gồm mã đơn hàng, số thứ tự dòng, mã khách, tên khách, mã sản phẩm, tên sản phẩm, số lượng và đơn giá đã bán. Mỗi đơn có thể có nhiều dòng; một khách có thể đặt nhiều đơn.

Lúc đầu, một bảng rộng có vẻ thuận tiện: muốn xem đơn hàng chỉ cần đọc một nơi. Nhưng khi khách **An đổi tên hiển thị**, hệ thống phải sửa rất nhiều dòng hàng cũ. Nếu bỏ sót một dòng, cùng một mã khách có thể mang hai tên khác nhau. Nếu chưa có đơn nào mua một sản phẩm mới, hệ thống cũng khó lưu sản phẩm đó trong bảng chi tiết đơn hàng.

Vấn đề không chỉ là “bảng có quá nhiều cột”. Cốt lõi là **những thuộc tính nào thực sự được xác định bởi những thuộc tính nào**.

Trong chương **Chuẩn hóa dữ liệu** của học phần **DATABASE_FUNDAMENTALS**, bài này tập trung vào ba loại **phụ thuộc hàm**:

1. **Phụ thuộc hàm đầy đủ (full functional dependency)**.
2. **Phụ thuộc hàm bộ phận (partial functional dependency)**.
3. **Phụ thuộc hàm bắc cầu (transitive functional dependency)**.

Đây là công cụ để xác định khóa, tìm nguyên nhân dữ liệu bị lặp, hiểu **dạng chuẩn hai (2NF)** và **dạng chuẩn ba (3NF)**, cũng như thiết kế bảng, khóa ngoại và ràng buộc toàn vẹn một cách có căn cứ.

**Sau bài học, người học có thể:**

- Đọc và giải thích ký hiệu `X → Y` từ quy tắc nghiệp vụ.
- Tìm khóa ứng viên và xác định thuộc tính khóa/không khóa bằng bao đóng thuộc tính.
- Phân biệt một phụ thuộc cần **toàn bộ khóa ghép** với phụ thuộc chỉ cần **một phần khóa**.
- Phát hiện đường phụ thuộc **khóa → thuộc tính trung gian → thuộc tính mô tả**.
- Tách lược đồ để đạt 2NF/3NF và diễn đạt lại bằng SQL PostgreSQL.
- Nhận biết nơi dữ liệu lịch sử cần được lưu có chủ đích, không tách cột máy móc.
- Kiểm tra các giới hạn: phụ thuộc hàm dựa trên **nghiệp vụ**, không được suy ra từ vài hàng tình cờ giống nhau.

Ví dụ và câu lệnh SQL dùng **PostgreSQL**. Những nguyên lý chuẩn hóa là nguyên lý của mô hình quan hệ, không phụ thuộc riêng một DBMS.

## 2. Phụ thuộc hàm là gì?

Cho một quan hệ/bảng với tập thuộc tính. Ký hiệu:

\[
X \rightarrow Y
\]

đọc là **“X xác định hàm Y”**: nếu hai hàng có cùng giá trị ở toàn bộ thuộc tính của `X`, thì chúng phải có cùng giá trị ở toàn bộ thuộc tính của `Y`, trong mọi trạng thái dữ liệu hợp lệ theo quy tắc đã chọn.

Nói chặt hơn, với mọi cặp bộ `t1`, `t2` trong một trạng thái quan hệ hợp lệ:

\[
t_1[X] = t_2[X]\ \Longrightarrow\ t_1[Y] = t_2[Y].
\]

Trong định nghĩa lý thuyết, ta thường xét các giá trị thông thường của mô hình quan hệ; khi triển khai SQL, `NULL` và logic ba giá trị đòi hỏi chú ý thêm, không nên suy luận máy móc từ so sánh `=` có chứa `NULL`.

### 2.1. Ví dụ dễ hiểu

Nếu mỗi mã khách luôn định danh **một** khách, và `customer_name` là tên hiện tại của khách đó, ta có:

\[
\text{customer\_id} \rightarrow \text{customer\_name}.
\]

Điều này có nghĩa: trong một trạng thái dữ liệu đúng, không thể có hai hàng mang cùng `customer_id = 7` nhưng một hàng ghi “An”, hàng kia ghi “An Nguyễn” **nếu cả hai cùng được tuyên bố là tên hiện tại**.

Ngược lại, một tên có thể thuộc nhiều người. Ta **không** được suy ra:

\[
\text{customer\_name} \rightarrow \text{customer\_id}.
\]

Tên “An” không bảo đảm chỉ có một khách tên An.

### 2.2. “Xác định” không có nghĩa “tính ra bằng công thức”

`order_id → ordered_at` không có nghĩa thời điểm đặt được **tính toán từ các chữ số của mã đơn**. Nó nghĩa là khi đã biết đúng mã đơn, dữ liệu hợp lệ chỉ có một thời điểm đặt đơn tương ứng.

Phụ thuộc hàm mô tả **quan hệ xác định duy nhất về mặt dữ liệu**, không nhất thiết là phép tính, nguyên nhân–kết quả hay hướng truyền dữ liệu.

Ví dụ khác:

- `product_id → product_name` nếu mỗi ID sản phẩm chỉ có một **tên danh mục hiện tại**.
- `order_id → customer_id` nếu mỗi đơn chỉ thuộc một khách.
- `(order_id, line_no) → quantity` nếu một dòng được xác định duy nhất bởi mã đơn và số dòng.

**Đặt tên và mốc thời gian đúng:** Nếu cùng một `product_id` có thể mang các **tên lịch sử khác nhau trên những đơn hàng ở các thời điểm khác nhau**, thì `product_id → product_name_at_purchase` **không** đúng. Muốn suy luận FD chính xác phải phân biệt “tên hiện tại” và “tên lúc mua”.

### 2.3. Phụ thuộc hàm phải được xác lập từ quy tắc nghiệp vụ

Xét ba hàng:

| product_id | product_name |
| ---: | --- |
| 10 | Bình giữ nhiệt |
| 20 | Sổ tay |
| 30 | Áo khoác |

Trong mẫu này cả `product_id` và `product_name` đều không trùng. Nhưng chỉ từ ba hàng, ta **không thể chứng minh** tên sản phẩm luôn duy nhất trong mọi thời điểm. Ngày mai có thể xuất hiện hai mã sản phẩm đều có tên “Áo khoác”.

Do đó:

- Mẫu dữ liệu có thể **bác bỏ** FD nếu tìm được hai hàng cùng X, khác Y.
- Một mẫu dữ liệu không có phản ví dụ **chưa chứng minh** FD là quy tắc luôn đúng.
- FD phải được xác lập từ **ngữ nghĩa nghiệp vụ, các khóa và những ràng buộc đã cam kết**.
- Nếu nghiệp vụ thay đổi, tập FD phải được xem xét lại.

## 3. Từ phụ thuộc hàm đến khóa ứng viên

### 3.1. Siêu khóa và khóa ứng viên

**Siêu khóa (superkey)** là tập thuộc tính có khả năng xác định duy nhất mỗi hàng. **Khóa ứng viên (candidate key)** là siêu khóa **tối thiểu**: bỏ bất kỳ thuộc tính nào khỏi nó thì tập còn lại không còn là siêu khóa.

Ví dụ trong bảng dòng hàng, một đơn có nhiều dòng, và số dòng bắt đầu lại từ 1 ở mỗi đơn:

| order_id | line_no | product_id | quantity |
| ---: | ---: | ---: | ---: |
| 1001 | 1 | 10 | 2 |
| 1001 | 2 | 20 | 1 |
| 1002 | 1 | 20 | 3 |

- `order_id` **không** là khóa: đơn 1001 có hai dòng.
- `line_no` **không** là khóa: dòng 1 xuất hiện ở hai đơn.
- `(order_id, line_no)` là khóa ứng viên **theo quy tắc** mỗi đơn chỉ có một dòng mang số thứ tự cụ thể.
- `(order_id, line_no, product_id)` là siêu khóa nhưng không tối thiểu, vì bỏ `product_id` vẫn đủ định danh.

Trong thiết kế SQL, ta có thể chọn khóa ứng viên `(order_id, line_no)` làm `PRIMARY KEY`.

### 3.2. Thuộc tính khóa (*prime*) và thuộc tính không khóa

Một **thuộc tính khóa (prime attribute)** là thuộc tính tham gia **ít nhất một khóa ứng viên**. **Thuộc tính không khóa (non-prime attribute)** không tham gia bất kỳ khóa ứng viên nào.

Với ví dụ có một khóa ứng viên `(order_id, line_no)`:

- `order_id` và `line_no` là **prime attributes**.
- `quantity`, `product_id`, `customer_name`, `unit_price_vnd` là **non-prime attributes**, nếu không có thêm khóa ứng viên nào khác theo nghiệp vụ.

Phân biệt **prime** và **non-prime** rất quan trọng để diễn đạt đúng 2NF và 3NF. Nó **không đồng nghĩa** với cách gọi “cột khóa ngoại” hoặc “cột thông thường”: một FK hoàn toàn có thể là một phần của PK, hoặc có thể là thuộc tính không khóa.

### 3.3. Bao đóng thuộc tính `X⁺`

**Bao đóng của X**, ký hiệu `X⁺`, là tập tất cả thuộc tính có thể suy ra từ X dựa vào tập phụ thuộc hàm đang xét.

Cách tìm:

1. Bắt đầu bằng chính các thuộc tính của X.
2. Nếu đã biết tất cả thuộc tính bên trái của một FD, thêm những thuộc tính bên phải vào bao đóng.
3. Lặp lại cho tới khi không còn thuộc tính mới.
4. Nếu bao đóng chứa **toàn bộ thuộc tính của quan hệ**, X là một **siêu khóa**; để là khóa ứng viên, X còn phải **tối thiểu**.

Ta sẽ thực hành chi tiết bằng một bảng đơn hàng ở mục 5.

## 4. Ba loại phụ thuộc: cách nhận diện

### 4.1. Phụ thuộc hàm đầy đủ

Một phụ thuộc `X → Y` là **đầy đủ** nếu **không có tập con thực sự** nào của X vẫn xác định được Y.

Với khóa ghép `(order_id, line_no)`, giả sử mỗi dòng có số lượng riêng:

\[
(\text{order\_id},\text{line\_no})
\rightarrow \text{quantity}.
\]

Đây là phụ thuộc **đầy đủ** khi:

- Chỉ biết `order_id` không đủ: một đơn có nhiều dòng với số lượng khác nhau.
- Chỉ biết `line_no` không đủ: dòng số 1 ở các đơn khác nhau có thể có số lượng khác nhau.
- Cần **cả hai thuộc tính** mới xác định được `quantity`.

“Đầy đủ” ở đây nghĩa là **toàn bộ tập xác định X đều cần thiết**, không có nghĩa hàng đã “đủ thông tin” hoặc cột luôn `NOT NULL`.

### 4.2. Phụ thuộc hàm bộ phận

Một phụ thuộc `X → Y` là **bộ phận** khi có **tập con thực sự của X** cũng xác định được Y.

Ví dụ:

\[
(\text{order\_id},\text{line\_no})
\rightarrow \text{ordered\_at}
\]

là đúng, nhưng `order_id → ordered_at` cũng đúng, vì mọi dòng thuộc cùng một đơn đều có cùng thời điểm đặt. Do đó, sự phụ thuộc của `ordered_at` vào **khóa ghép** là **bộ phận**: chỉ cần `order_id`.

Trong bài toán 2NF, ta quan tâm đặc biệt đến tình huống:

> Một **thuộc tính không khóa** phụ thuộc vào **một tập con thực sự của khóa ứng viên ghép**.

Nếu `ordered_at` được lặp ở từng dòng, chỉnh thời điểm của một đơn sẽ phải cập nhật tất cả dòng của đơn đó. Đó là dấu hiệu nên tách thông tin cấp đơn khỏi cấp dòng hàng.

**Quan trọng:** `order_id → ordered_at` xét riêng như một FD có vế trái một cột thì là **đầy đủ đối với chính vế trái `{order_id}`**. Nó trở thành ví dụ **phụ thuộc bộ phận vào khóa ghép `(order_id,line_no)`** khi phân tích bảng dòng hàng. Vì vậy, luôn nói rõ **đang xét phụ thuộc tương đối với tập thuộc tính nào**.

### 4.3. Phụ thuộc hàm bắc cầu

Giả sử:

\[
\text{order\_id}\rightarrow\text{customer\_id}
\]
\[
\text{customer\_id}\rightarrow\text{customer\_name}.
\]

Khi đó suy ra:

\[
\text{order\_id}\rightarrow\text{customer\_name}.
\]

Tên khách được xác định **thông qua** mã khách: `order_id → customer_id → customer_name`. Đó là một đường **phụ thuộc bắc cầu**.

Trong ngữ cảnh chuẩn hóa 3NF, tình huống đáng chú ý là:

- X là khóa ứng viên (hoặc siêu khóa) của bảng đang xét;
- X xác định một thuộc tính/tập thuộc tính trung gian Y;
- Y **không phải siêu khóa** nhưng xác định một thuộc tính không khóa Z.

Ví dụ sau khi tách dòng hàng ra khỏi đơn:

```text
Orders_2NF(order_id, customer_id, customer_name, ordered_at)

order_id    -> customer_id
customer_id -> customer_name
--------------------------------
order_id    -> customer_name (bắc cầu)
```

Dù `Orders_2NF` có PK **một cột**, tên khách vẫn bị lặp ở các đơn khác nhau của cùng một khách. **2NF không tự loại bỏ phụ thuộc bắc cầu**; đây là bước cần tiếp tục xem xét khi tiến lên 3NF.

### 4.4. Bảng so sánh trực diện

| Loại phụ thuộc | Cách đặt câu hỏi | Ví dụ trong mô hình đơn hàng | Dấu hiệu thiết kế |
| --- | --- | --- | --- |
| **Đầy đủ** | Có cần **tất cả** thuộc tính của vế trái không? | `(order_id,line_no) → quantity` | Thuộc tính cấp dòng nên thuộc bảng dòng hàng |
| **Bộ phận vào khóa ghép** | Một **phần** khóa ghép có đủ xác định cột không? | `order_id → ordered_at` trong bảng khóa `(order_id,line_no)` | Thông tin cấp đơn lặp theo các dòng |
| **Bắc cầu** | Có đường **khóa → trung gian → cột** không? | `order_id → customer_id → customer_name` | Tên khách cần có nguồn gốc ở bảng khách |

Các khái niệm không nhất thiết tạo thành ba “hộp” loại trừ nhau cho **mọi cột**. Ví dụ `customer_name` trong bảng rộng có thể được suy ra từ **một phần khóa ghép** thông qua `order_id`, đồng thời có một **đường bắc cầu** qua `customer_id`. Để thiết kế đúng, hãy xét **toàn bộ tập FD**, không chỉ gán một nhãn cho mỗi cột rồi dừng lại.

## 5. Ví dụ xuyên suốt: bảng chi tiết đơn hàng chưa chuẩn hóa hợp lý

Giả sử cửa hàng có bảng rộng:

```text
order_lines_wide(
    order_id,
    line_no,
    ordered_at,
    customer_id,
    customer_name,
    product_id,
    product_name,
    quantity,
    unit_price_vnd
)
```

Mỗi hàng là **một dòng hàng thuộc một đơn**.

| order_id | line_no | ordered_at | customer_id | customer_name | product_id | product_name | quantity | unit_price_vnd |
| ---: | ---: | --- | ---: | --- | ---: | --- | ---: | ---: |
| 1001 | 1 | 01/12/2026 | 7 | An | 10 | Bình giữ nhiệt | 2 | 120000 |
| 1001 | 2 | 01/12/2026 | 7 | An | 20 | Sổ tay | 1 | 45000 |
| 1002 | 1 | 02/12/2026 | 7 | An | 20 | Sổ tay | 3 | 45000 |
| 1003 | 1 | 03/12/2026 | 8 | Bình | 10 | Bình giữ nhiệt | 1 | 130000 |

**Giả định nghiệp vụ cần ghi rõ:**

1. Một `order_id` chỉ thuộc một khách và có một thời điểm đặt.
2. Một `customer_id` xác định tên **hiện tại** của khách.
3. Một `product_id` xác định tên **hiện tại** của sản phẩm.
4. Một dòng được xác định bởi cặp `(order_id,line_no)`; số dòng chỉ duy nhất **bên trong một đơn**.
5. Mỗi dòng có số lượng và **đơn giá chốt ở thời điểm mua**. Giá này có thể khác giữa các đơn của cùng một sản phẩm.
6. Trong ví dụ chưa xét phí vận chuyển, thuế, chiết khấu hoặc nhiều loại tiền tệ.

Từ đó có các FD:

| Ký hiệu | Phụ thuộc hàm | Giải thích |
| --- | --- | --- |
| F1 | `order_id → customer_id, ordered_at` | Thông tin cấp đơn |
| F2 | `customer_id → customer_name` | Tên hiện tại thuộc thông tin khách |
| F3 | `product_id → product_name` | Tên hiện tại thuộc danh mục sản phẩm |
| F4 | `(order_id,line_no) → product_id, quantity, unit_price_vnd` | Thông tin cấp dòng hàng |

Ta **không** có:

\[
\text{product\_id} \not\rightarrow \text{unit\_price\_vnd}.
\]

Vì sản phẩm 10 được bán với **120.000 VND** trong đơn 1001 nhưng **130.000 VND** trong đơn 1003. Đây là **giá giao dịch**, không phải giá niêm yết cố định.

### 5.1. Xác định khóa của bảng rộng

Đặt:

\[
K=\{\text{order\_id},\text{line\_no}\}.
\]

Bắt đầu bao đóng `K⁺`:

1. Biết `order_id` và `line_no`.
2. Theo **F1**, suy ra `customer_id` và `ordered_at`.
3. Theo **F2**, có `customer_id` nên suy ra `customer_name`.
4. Theo **F4**, từ cả `order_id,line_no` suy ra `product_id`, `quantity`, `unit_price_vnd`.
5. Theo **F3**, có `product_id` nên suy ra `product_name`.

Kết quả:

```text
(order_id, line_no)+
  = {order_id, line_no,
     customer_id, ordered_at, customer_name,
     product_id, quantity, unit_price_vnd, product_name}
```

Bao đóng chứa **tất cả chín thuộc tính**, nên K là **siêu khóa**. Hơn nữa:

- `order_id⁺` không chứa `line_no` và không xác định dòng cụ thể.
- `line_no⁺` không chứa `order_id` và không xác định dòng cụ thể.

Vì vậy `(order_id,line_no)` là **khóa ứng viên tối thiểu** theo các FD đã cho. Trong tập FD này, `order_id` và `line_no` không xuất hiện ở vế phải, nên cũng là hai thuộc tính phải có trong mọi khóa ứng viên; theo giả định, chúng tạo thành khóa ứng viên duy nhất.

### 5.2. Nhận diện phụ thuộc đầy đủ

Trong bảng rộng:

\[
(\text{order\_id},\text{line\_no})\rightarrow\text{quantity}
\]

là phụ thuộc **đầy đủ** theo F4 và giả định nghiệp vụ. Cùng một `line_no = 1` có thể có số lượng khác nhau ở các đơn khác nhau; biết riêng `order_id` cũng không cho biết số lượng của dòng nào.

`product_id` và `unit_price_vnd` của **dòng được định danh** cũng phụ thuộc đầy đủ vào khóa ghép trong ví dụ. Đó là lý do những trường này nên nằm ở bảng **dòng hàng**, không phải bảng đơn.

### 5.3. Nhận diện phụ thuộc bộ phận

Từ F1:

```text
(order_id, line_no) -> ordered_at
nhưng
order_id -> ordered_at
```

Như vậy `ordered_at` **không cần** `line_no`, và phụ thuộc vào khóa ghép là **bộ phận**.

Tương tự, `customer_id` là thông tin cấp đơn; mọi dòng cùng đơn phải mang cùng khách. Việc lặp `customer_id`, `ordered_at` trên từng dòng tạo ra sự phụ thuộc của các thuộc tính không khóa vào **một phần khóa ứng viên**.

### 5.4. Nhận diện đường phụ thuộc bắc cầu

Có hai đường rõ ràng:

```text
(order_id, line_no) -> product_id -> product_name

order_id -> customer_id -> customer_name
```

Đường đầu cho thấy `product_name` là thông tin của sản phẩm, không phải thuộc tính nội tại của **mỗi lần mua** (theo giả định tên danh mục hiện tại). Đường thứ hai cho thấy `customer_name` nên được quản lý tại thực thể khách thay vì lặp ở mọi đơn.

**Không nhầm với đơn giá:** `unit_price_vnd` thuộc giao dịch; nó **không được** suy ra từ `product_id`. Nếu tách `unit_price_vnd` sang bảng `products` rồi chỉ đọc giá hiện tại, báo cáo các đơn cũ sẽ sai.

### 5.5. Sơ đồ các phụ thuộc

```mermaid
flowchart LR
    K["Khóa dòng<br/>(order_id, line_no)"]
    O["order_id"]
    LN["line_no"]
    C["customer_id"]
    CN["customer_name"]
    T["ordered_at"]
    P["product_id"]
    PN["product_name"]
    Q["quantity"]
    U["unit_price_vnd"]
    K -->|"đầy đủ"| P
    K -->|"đầy đủ"| Q
    K -->|"đầy đủ"| U
    O -->|"bộ phận so với khóa dòng"| T
    O --> C
    C -->|"bắc cầu tới tên khách"| CN
    P -->|"bắc cầu tới tên SP"| PN
    O -. "thuộc khóa" .- K
    LN -. "thuộc khóa" .- K
```

Sơ đồ mang tính minh họa cho **quan hệ xác định**, không phải sơ đồ khóa ngoại hoặc luồng thực thi câu lệnh SQL.

## 6. Hậu quả của việc đặt thuộc tính sai bảng

### 6.1. Bất thường cập nhật (update anomaly)

Nếu An đổi tên hiển thị thành “An Nguyễn”, cần sửa `customer_name` trên **mọi dòng** có `customer_id = 7`.

- Nếu cập nhật hết: cùng dữ kiện được ghi đi ghi lại, tốn công.
- Nếu cập nhật thiếu: cùng mã khách xuất hiện với nhiều tên “hiện tại”, vi phạm `customer_id → customer_name`.

Tương tự, đổi tên danh mục của sản phẩm 10 cần sửa ở mọi dòng đã lưu tên danh mục hiện tại. Trong thiết kế chuẩn hóa, chỉ cập nhật một hàng trong `customers` hoặc `products`.

### 6.2. Bất thường chèn (insertion anomaly)

Cửa hàng muốn tạo sản phẩm 30 “Bút mực”, nhưng chưa có khách đặt đơn chứa nó. Nếu bảng duy nhất là `order_lines_wide` và khóa chính yêu cầu `order_id,line_no`, ta **không thể biểu diễn sản phẩm độc lập** mà không tạo dòng hàng giả hoặc các trường không hợp lệ.

Tương tự, muốn lưu một khách mới **chưa đặt đơn**, cần có bảng `customers` thay vì phụ thuộc vào dòng đơn hàng.

### 6.3. Bất thường xóa (deletion anomaly)

Nếu xóa dòng mua cuối cùng của một sản phẩm, và thông tin sản phẩm chỉ tồn tại ở bảng rộng, thông tin danh mục sản phẩm đó cũng biến mất ngoài ý muốn.

Xóa **dòng hàng** không nên đồng nghĩa xóa **sản phẩm** hay **khách hàng**. Các thực thể có vòng đời khác nhau cần nơi lưu riêng phù hợp.

### 6.4. Bảng triệu chứng

| Triệu chứng | FD thường liên quan | Hậu quả |
| --- | --- | --- |
| Thời điểm đặt bị lặp theo từng dòng | `order_id → ordered_at` (bộ phận vào khóa ghép) | Cập nhật nhiều dòng, dễ lệch |
| Tên khách lặp ở nhiều đơn | `customer_id → customer_name` (bắc cầu từ đơn) | Một khách có nhiều tên hiện tại |
| Tên sản phẩm lặp theo từng dòng | `product_id → product_name` (bắc cầu từ dòng) | Đổi tên phải sửa nhiều hàng |
| Số lượng của từng dòng | `(order_id,line_no) → quantity` (đầy đủ) | Nên giữ tại dòng, không chuyển thành thuộc tính đơn hàng |
| Giá bán lúc đặt | `(order_id,line_no) → unit_price_vnd` (đầy đủ) | Phải giữ theo lịch sử, không lấy giá hiện tại |

## 7. Từ phụ thuộc bộ phận đến dạng chuẩn hai (2NF)

### 7.1. 1NF là tiền đề

Để thảo luận các dạng chuẩn theo cách thông dụng, ta bắt đầu với **dạng chuẩn một (1NF)**: mỗi vị trí thuộc tính có một giá trị hợp lệ thuộc miền được xác định, và bảng không dựa vào nhóm cột lặp kiểu `product_1`, `product_2`, `product_3` để biểu diễn nhiều lần cùng loại dữ liệu.

Ví dụ bảng `order_lines_wide` có một hàng cho một dòng hàng, không chứa danh sách sản phẩm cách nhau bằng dấu phẩy; ta giả định nó đáp ứng 1NF theo miền đã định nghĩa.

**Lưu ý:** giải thích 1NF không đồng nghĩa một DBMS “không được lưu JSON/array”; cơ sở dữ liệu hiện đại có các kiểu dữ liệu có cấu trúc. Vấn đề ở đây là mô hình quan hệ và tính nguyên tử **theo ngữ nghĩa thuộc tính**, không phải cấm mọi giá trị phức hợp trong mọi ngữ cảnh.

### 7.2. Định nghĩa 2NF

Một quan hệ đạt **2NF** khi:

1. Nó ở **1NF**; và
2. **Mỗi thuộc tính không khóa (non-prime)** đều **phụ thuộc hàm đầy đủ vào mọi khóa ứng viên** (nghĩa là không có thuộc tính không khóa phụ thuộc vào một tập con thực sự của bất kỳ khóa ứng viên nào).

Trong bảng `order_lines_wide`, `ordered_at` và `customer_id` phụ thuộc vào `order_id`, một **phần** của khóa ứng viên `(order_id,line_no)`. Vì thế bảng **chưa đạt 2NF**.

Với bảng chỉ có **một khóa ứng viên một cột**, không thể có phụ thuộc bộ phận vào một tập con không rỗng của khóa đó, nên bài kiểm tra 2NF kiểu cơ bản thường được thỏa. Tuy nhiên, đó **không** nói bảng đã đạt 3NF: phụ thuộc bắc cầu vẫn có thể tồn tại.

### 7.3. Tách thông tin cấp đơn và cấp dòng

Tách về mặt khái niệm:

```text
Orders_2NF(
    order_id, customer_id, customer_name, ordered_at
)

OrderItems_2NF(
    order_id, line_no, product_id, product_name,
    quantity, unit_price_vnd
)
```

- `Orders_2NF` có PK `order_id`; một đơn có đúng một khách và thời điểm đặt.
- `OrderItems_2NF` có PK `(order_id,line_no)`; mỗi dòng giữ sản phẩm, số lượng và giá chốt.
- `order_id` ở bảng dòng hàng là FK đến bảng đơn.

Bước này xử lý việc **thông tin cấp đơn** bị lặp theo dòng. Nhưng **tên khách** còn lặp theo đơn, và **tên sản phẩm** còn lặp theo các dòng mua cùng sản phẩm. Ta cần tiếp tục xem các FD bắc cầu.

### 7.4. Có nên tách mọi trường chỉ “trông giống” tên?

Không. Ví dụ `unit_price_vnd` là giá **đã bán** ở dòng hàng; nó có thể không bằng giá hiện hành của sản phẩm. Không có FD `product_id → unit_price_vnd` trong bảng lịch sử giao dịch.

Vì vậy, tách `unit_price_vnd` sang `products` không làm chuẩn hóa đúng hơn. Nó làm mất một sự thật nghiệp vụ về **từng dòng giao dịch**.

Để thiết kế đúng, phải tìm FD **đúng với ý nghĩa của trường**, không chỉ dựa vào tên cột.

## 8. Từ phụ thuộc bắc cầu đến dạng chuẩn ba (3NF)

### 8.1. Đường bắc cầu trong Orders_2NF

Xét:

```text
Orders_2NF(order_id, customer_id, customer_name, ordered_at)

order_id    -> customer_id, ordered_at
customer_id -> customer_name
```

Khóa ứng viên là `order_id`. Tên khách phụ thuộc vào mã khách, còn mã khách không định danh duy nhất một **đơn hàng** (một khách có thể có nhiều đơn). Vì vậy `customer_id` **không phải siêu khóa** của `Orders_2NF`, trong khi `customer_name` là thuộc tính không khóa.

Đây là phụ thuộc bắc cầu điển hình:

```mermaid
flowchart LR
    O["order_id<br/>khóa của Orders_2NF"]
    C["customer_id<br/>không phải khóa Orders_2NF"]
    N["customer_name<br/>thuộc tính không khóa"]
    O --> C --> N
```

Sửa bằng cách đưa thông tin khách sang bảng `Customers` riêng. Khi ấy `Orders` lưu `customer_id` làm **FK**, không sao chép tên hiện tại.

### 8.2. Đường bắc cầu trong OrderItems_2NF

Xét:

```text
OrderItems_2NF(
    order_id, line_no, product_id, product_name,
    quantity, unit_price_vnd
)

(order_id, line_no) -> product_id
product_id          -> product_name
```

Sản phẩm có thể xuất hiện trong nhiều dòng; `product_id` không phải siêu khóa của bảng dòng hàng. Nếu `product_name` là tên danh mục hiện tại, đây là một FD bắc cầu từ khóa dòng hàng qua mã sản phẩm đến tên sản phẩm.

Sửa bằng cách đưa `product_name` vào bảng `Products`, còn `OrderItems` giữ `product_id` làm FK.

### 8.3. Định nghĩa 3NF chính xác hơn khẩu quyết

Khẩu quyết hay gặp: **“Không có phụ thuộc bắc cầu của thuộc tính không khóa vào khóa.”** Nó hữu ích trong ví dụ đơn giản, nhưng **chưa phải định nghĩa tổng quát** nếu bảng có nhiều khóa ứng viên.

Một quan hệ ở **3NF** khi với **mọi FD không tầm thường** `X → A` trong tập phụ thuộc suy ra từ quy tắc nghiệp vụ (vế phải là một thuộc tính), **ít nhất một** điều sau đúng:

1. **X là siêu khóa**; hoặc
2. **A là thuộc tính khóa (prime attribute)**, tức tham gia ít nhất một khóa ứng viên.

FD **không tầm thường** nghĩa là A không nằm sẵn trong X. Điều kiện trên ngăn các phụ thuộc gây bất thường phổ biến của thuộc tính không khóa, đồng thời cho phép một số trường hợp đặc biệt mà BCNF mạnh hơn sẽ không cho phép.

Trong `Orders_2NF`, `customer_id → customer_name` vi phạm 3NF vì:

- `customer_id` **không** là siêu khóa của bảng đơn.
- `customer_name` là thuộc tính **không khóa**.

Trong `OrderItems_2NF`, `product_id → product_name` cũng vi phạm vì cùng lý do.

### 8.4. Lược đồ sau khi chuẩn hóa

Tách thành bốn bảng:

```text
Customers(
    customer_id PK,
    customer_name
)

Products(
    product_id PK,
    product_name
)

Orders(
    order_id PK,
    customer_id FK -> Customers.customer_id,
    ordered_at
)

OrderItems(
    order_id FK -> Orders.order_id,
    line_no,
    product_id FK -> Products.product_id,
    quantity,
    unit_price_vnd,
    PK(order_id, line_no)
)
```

Sơ đồ:

```mermaid
erDiagram
    CUSTOMERS ||--o{ ORDERS : "đặt"
    ORDERS ||--o{ ORDER_ITEMS : "chứa"
    PRODUCTS ||--o{ ORDER_ITEMS : "xuất hiện trong"
    CUSTOMERS {
        bigint customer_id PK
        text customer_name
    }
    ORDERS {
        bigint order_id PK
        bigint customer_id FK
        timestamptz ordered_at
    }
    PRODUCTS {
        bigint product_id PK
        text product_name
    }
    ORDER_ITEMS {
        bigint order_id PK,FK
        integer line_no PK
        bigint product_id FK
        integer quantity
        bigint unit_price_vnd
    }
```

Trong từng bảng, theo tập FD đã khai báo:

- `Customers`: `customer_id → customer_name`, vế trái là PK.
- `Products`: `product_id → product_name`, vế trái là PK.
- `Orders`: `order_id → customer_id, ordered_at`, vế trái là PK.
- `OrderItems`: `(order_id,line_no) → product_id, quantity, unit_price_vnd`, vế trái là PK.

Theo những giả định nghiệp vụ này, các bảng **không còn phụ thuộc bộ phận và bắc cầu gây vi phạm 3NF**. Việc đặt PK/FK phù hợp khiến dữ liệu khách và sản phẩm có nguồn quản lý riêng.

## 9. SQL PostgreSQL: triển khai mô hình đã chuẩn hóa

### 9.1. Tạo lược đồ

Các câu lệnh dưới đây tự chứa trong một cơ sở dữ liệu thử nghiệm mới. Để minh họa dễ kiểm tra, ID được nhập tường minh; ứng dụng thật có thể dùng cột IDENTITY và `INSERT ... RETURNING`.

```sql
CREATE TABLE customers (
    customer_id   BIGINT PRIMARY KEY,
    customer_name TEXT NOT NULL
                  CHECK (length(btrim(customer_name)) > 0)
);

CREATE TABLE products (
    product_id    BIGINT PRIMARY KEY,
    product_name  TEXT NOT NULL
                  CHECK (length(btrim(product_name)) > 0)
);

CREATE TABLE orders (
    order_id   BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL
                REFERENCES customers(customer_id),
    ordered_at TIMESTAMPTZ NOT NULL
);

CREATE TABLE order_items (
    order_id       BIGINT NOT NULL
                   REFERENCES orders(order_id),
    line_no        INTEGER NOT NULL CHECK (line_no > 0),
    product_id     BIGINT NOT NULL
                   REFERENCES products(product_id),
    quantity       INTEGER NOT NULL CHECK (quantity > 0),
    unit_price_vnd BIGINT NOT NULL CHECK (unit_price_vnd >= 0),
    PRIMARY KEY (order_id, line_no)
);
```

Ràng buộc bảo vệ ba lớp:

- **Thực thể:** `PRIMARY KEY` định danh khách, sản phẩm, đơn và dòng hàng.
- **Tham chiếu:** FK ngăn đơn thuộc khách không tồn tại, hoặc dòng thuộc đơn/sản phẩm không tồn tại.
- **Miền giá trị:** `NOT NULL` và `CHECK` ngăn dữ liệu thiếu ở các cột bắt buộc, số lượng không dương và giá âm.

Đây là ví dụ về cách tư duy **phụ thuộc hàm và chuẩn hóa** liên kết với các chủ đề **khóa, ràng buộc toàn vẹn và SQL** của DATABASE_FUNDAMENTALS.

### 9.2. Chèn dữ liệu tương ứng với bảng rộng

```sql
INSERT INTO customers (customer_id, customer_name)
VALUES (7, 'An'), (8, 'Bình');

INSERT INTO products (product_id, product_name)
VALUES (10, 'Bình giữ nhiệt'), (20, 'Sổ tay');

INSERT INTO orders (order_id, customer_id, ordered_at)
VALUES
    (1001, 7, TIMESTAMPTZ '2026-12-01 09:00:00+07'),
    (1002, 7, TIMESTAMPTZ '2026-12-02 10:00:00+07'),
    (1003, 8, TIMESTAMPTZ '2026-12-03 11:00:00+07');

INSERT INTO order_items (
    order_id, line_no, product_id, quantity, unit_price_vnd
)
VALUES
    (1001, 1, 10, 2, 120000),
    (1001, 2, 20, 1, 45000),
    (1002, 1, 20, 3, 45000),
    (1003, 1, 10, 1, 130000);
```

Bốn dòng hàng vẫn chứa đầy đủ số lượng/đơn giá. Khác biệt là **tên hiện tại của khách và sản phẩm chỉ lưu một nơi**.

### 9.3. Ghép các bảng để tái dựng báo cáo

```sql
SELECT
    oi.order_id,
    oi.line_no,
    DATE(o.ordered_at AT TIME ZONE 'Asia/Ho_Chi_Minh')
        AS order_date,
    c.customer_id,
    c.customer_name,
    p.product_id,
    p.product_name,
    oi.quantity,
    oi.unit_price_vnd,
    oi.quantity * oi.unit_price_vnd AS line_total_vnd
FROM order_items AS oi
JOIN orders AS o
  ON o.order_id = oi.order_id
JOIN customers AS c
  ON c.customer_id = o.customer_id
JOIN products AS p
  ON p.product_id = oi.product_id
ORDER BY oi.order_id, oi.line_no;
```

Kết quả về nội dung tương ứng **bốn dòng hàng** trong bảng rộng; các thuộc tính mô tả được **JOIN** từ bảng chủ quản.

**Lưu ý:** `customer_name` và `product_name` ở đây là **giá trị hiện tại**. Nếu cần in hóa đơn lịch sử đúng tên tại thời điểm mua, phải định nghĩa thêm các trường snapshot hoặc hệ thống phiên bản theo yêu cầu. SQL `JOIN` không tự khôi phục một tên trong quá khứ khi danh mục đã thay đổi.

### 9.4. Cập nhật tên khách đúng một nơi

```sql
UPDATE customers
SET customer_name = 'An Nguyễn'
WHERE customer_id = 7;
```

Các đơn của khách 7 vẫn liên kết đến cùng bản ghi khách qua `customer_id`. Khi truy vấn tên hiện tại, ta nhận “An Nguyễn” nhất quán mà **không** cập nhật nhiều dòng hàng.

Tương tự, sửa tên danh mục sản phẩm 10 chỉ cần cập nhật một hàng `products` nếu đó là tên hiện tại.

### 9.5. Tổng giá trị hàng theo đơn

```sql
SELECT
    oi.order_id,
    SUM(oi.quantity * oi.unit_price_vnd) AS goods_total_vnd
FROM order_items AS oi
GROUP BY oi.order_id
ORDER BY oi.order_id;
```

| order_id | goods_total_vnd |
| ---: | ---: |
| 1001 | 285000 |
| 1002 | 135000 |
| 1003 | 130000 |

Các phép tính dựa trên **đơn giá đã chốt tại dòng**, không dựa vào giá danh mục có thể đổi. Đây là nguyên tắc quan trọng khi chuẩn hóa một hệ thống có giao dịch.

## 10. Phân rã có mất thông tin không?

Nếu tách bảng không cẩn thận, ta có thể không ghép lại được dữ liệu gốc, hoặc tạo ra **hàng ghép sai** (*spurious tuples*). Vì vậy một phép phân rã nên được đánh giá ít nhất theo hai tiêu chí:

1. **Kết nối không mất mát (lossless join):** Có thể ghép các bảng con để thu lại đúng các bộ dữ liệu ban đầu theo FD đã khai báo, không tự tạo tổ hợp giả.
2. **Bảo toàn phụ thuộc (dependency preservation):** Có thể thực thi các phụ thuộc cần thiết bằng ràng buộc trên những bảng con mà không phải liên tục ghép nhiều bảng để kiểm tra hay không?

### 10.1. Vì sao ví dụ có thể kết nối không mất mát?

Trong mô hình này:

- `customer_id` là PK của `Customers`. Một `Orders.customer_id` chỉ tham chiếu **một** hàng khách.
- `product_id` là PK của `Products`. Một `OrderItems.product_id` chỉ tham chiếu **một** hàng sản phẩm.
- `order_id` là PK của `Orders` và FK trong `OrderItems`.
- `(order_id,line_no)` vẫn định danh đúng một dòng hàng.

Nhờ vậy, các phép `JOIN` qua khóa đúng không nhân một dòng thành nhiều dòng chỉ vì một mã khách hay sản phẩm có nhiều bản ghi trùng định danh. Theo các giả định và ràng buộc của ví dụ, ta giữ được thông tin tương ứng khi chuyển từ bảng rộng sang bốn bảng.

**Không có nghĩa mọi phép tách bảng đều lossless.** Nếu tách và ghép chỉ trên một thuộc tính không đủ xác định, hai bảng có thể kết hợp tạo các cặp chưa từng tồn tại.

### 10.2. Ví dụ ngắn về phân rã sai

Một bảng gốc:

| student | course | instructor |
| --- | --- | --- |
| An | SQL | Mai |
| Bình | SQL | Long |

Nếu tách thành:

- `StudentCourse(student, course)`.
- `CourseInstructor(course, instructor)`.

Sau đó ghép **chỉ bằng `course`**, ta được bốn cặp, bao gồm “An–Long” và “Bình–Mai”, dù không có trong dữ liệu gốc. Điều này cho thấy phân rã **có thể mất mát theo nghĩa tái dựng sai** nếu `course → instructor` không thật sự đúng: khóa học SQL trong ví dụ có hai giảng viên theo từng học viên.

Nếu nghiệp vụ bảo đảm mỗi khóa có đúng một giảng viên duy nhất trong một giai đoạn, khi đó phải mô hình hóa đúng phạm vi, chẳng hạn `(course_id, term_id) → instructor_id` cho một lớp mở theo kỳ. Không được giả định FD chỉ vì tên cột gợi ý.

### 10.3. Bảo toàn phụ thuộc trong ví dụ

Các FD chính được đặt ở nơi tự nhiên:

| FD gốc | Bảng giữ quy tắc | Cách thực thi cơ bản |
| --- | --- | --- |
| `customer_id → customer_name` | `Customers` | PK `customer_id` |
| `product_id → product_name` | `Products` | PK `product_id` |
| `order_id → customer_id, ordered_at` | `Orders` | PK `order_id` |
| `(order_id,line_no) → product_id,quantity,unit_price_vnd` | `OrderItems` | PK ghép |

Lưu ý, PK/FK **đảm bảo duy nhất của khóa và hợp lệ của tham chiếu**, trong khi các quy tắc thay đổi nghiệp vụ và chất lượng tên vẫn cần ứng dụng hoặc ràng buộc khác. Trong những bài toán phức tạp, một phân rã đạt dạng chuẩn cao hơn có thể **không bảo toàn được mọi phụ thuộc** ngay trong từng bảng; phải cân nhắc khả năng kiểm tra và chi phí thực thi.

## 11. Phân biệt 3NF và BCNF

### 11.1. BCNF mạnh hơn 3NF ở đâu?

**Boyce–Codd Normal Form (BCNF)** yêu cầu với **mọi FD không tầm thường** `X → Y`, **X phải là siêu khóa**.

Trong khi đó, 3NF cho phép thêm trường hợp vế phải là **thuộc tính khóa**. Vì vậy:

\[
\text{BCNF} \Rightarrow \text{3NF},
\]

nhưng chiều ngược lại **không luôn đúng**.

Ví dụ lý thuyết `R(A,B,C)` có tập FD:

```text
AB -> C
C  -> B
```

Các khóa ứng viên là **AB** và **AC**:

- `AB⁺ = {A,B,C}` theo `AB → C`.
- `AC⁺ = {A,C,B}` theo `C → B`.
- `C⁺ = {C,B}`, không có A; C không phải siêu khóa.

FD `C → B` **vi phạm BCNF** vì C không là siêu khóa. Nhưng nó **được phép theo 3NF**, vì B là thuộc tính khóa (nó nằm trong khóa ứng viên AB). Ví dụ này minh họa vì sao khẩu quyết “3NF là không có đường bắc cầu nào” không chính xác trong mọi trường hợp nhiều khóa ứng viên.

### 11.2. Có phải lúc nào cũng nên chạy tới BCNF?

Không nên đặt mục tiêu hình thức mà quên mục tiêu sử dụng:

- 3NF thường giảm mạnh bất thường dữ liệu và có những phương pháp phân rã bảo toàn phụ thuộc.
- BCNF loại thêm một số kiểu dư thừa nhưng trong vài trường hợp có thể làm khó việc thực thi đồng thời các FD ở bảng riêng.
- Khả năng **lossless join**, **dependency preservation**, yêu cầu truy vấn, nghiệp vụ và chi phí vận hành đều cần xét.
- Chuẩn hóa không thay thế việc thiết kế **khóa, giao dịch, kiểm soát truy cập và chỉ mục**.

Trong ví dụ đơn hàng đã tách, mỗi FD chính đều có vế trái là PK của bảng tương ứng; các bảng này đáp ứng **BCNF theo những FD giả định đã nêu**. Không vì vậy mà mọi lược đồ thương mại phải áp dụng chính xác bốn bảng này.

## 12. Những trường hợp “trông giống FD” nhưng thực ra không phải

### 12.1. Giá sản phẩm hiện tại và giá đã bán

Nếu bảng danh mục có `product_id → current_price_vnd` (mỗi sản phẩm có một giá hiện tại), điều đó không đồng nghĩa giá bán ở mỗi đơn phải bằng giá hiện tại.

```text
Products(product_id, current_price_vnd)
OrderItems(order_id, line_no, product_id, unit_price_vnd)
```

- `current_price_vnd` mô tả danh mục ở **thời điểm hiện tại**.
- `unit_price_vnd` mô tả **thỏa thuận tại lúc bán**.
- Cùng `product_id` có thể có nhiều `unit_price_vnd` ở các đơn khác nhau.

Giữ `unit_price_vnd` tại `OrderItems` là **lưu snapshot lịch sử có chủ đích**, không phải lỗi chuẩn hóa cần loại bỏ.

### 12.2. Tên tại thời điểm mua khác tên danh mục hiện tại

Nếu hóa đơn yêu cầu giữ **tên sản phẩm lúc mua**, có thể lưu `product_name_at_purchase` tại `OrderItems` theo quy tắc snapshot. Khi đó không được khai báo `product_id → product_name_at_purchase` nếu tên có thể thay đổi giữa các thời điểm.

Hai cột:

- `Products.product_name`: tên hiện tại.
- `OrderItems.product_name_at_purchase`: tên đã chốt cho giao dịch.

có thể cùng tồn tại hợp lý vì mô tả **hai sự thật khác nhau**.

### 12.3. Phụ thuộc thời gian: khóa có cần thêm kỳ học?

Nếu giảng viên của một khóa thay đổi theo học kỳ, FD:

\[
\text{course\_id} \rightarrow \text{instructor\_id}
\]

không còn đúng với bảng ghi lịch sử nhiều kỳ. Có thể phù hợp hơn:

\[
(\text{course\_id},\text{term\_id})
\rightarrow \text{instructor\_id}.
\]

Điều này dẫn đến thực thể `CourseOfferings` hoặc bảng phân công theo kỳ. Muốn chuẩn hóa, phải chọn **khóa tự nhiên đúng phạm vi** thay vì tách “giảng viên” chỉ vì thấy tên người lặp.

### 12.4. Một người có thể có nhiều email

Nếu một người học có nhiều email, `learner_id → email` không đúng với mô hình **mỗi email là một hàng**. Khi đó:

```text
Learners(learner_id PK, full_name)

LearnerEmails(
    learner_id FK,
    email,
    ...quy tắc một email được xác nhận/ưu tiên...
)
```

Có thể dùng khóa ghép hoặc ID riêng cho mỗi địa chỉ email. “Học viên có một email chính hiện tại” và “học viên có nhiều email liên hệ” là hai quy tắc khác nhau, dẫn đến FD và cấu trúc khác nhau.

### 12.5. NULL làm việc kiểm chứng FD bằng SQL khó hơn

Nếu cột `customer_name` chứa `NULL`, câu lệnh `COUNT(DISTINCT customer_name)` của PostgreSQL **không đếm NULL**, nên không phải phép kiểm tra hoàn chỉnh cho mọi mâu thuẫn về “tên khách”.

Cần quy định rõ:

- Trường có bắt buộc `NOT NULL` không?
- NULL nghĩa là chưa biết, không áp dụng hay dữ liệu sai?
- Khi đánh giá hai bản ghi có cùng giá trị ở determinant, chính sách cho NULL ở vế phụ thuộc là gì?

Lý thuyết FD lý tưởng hóa các giá trị theo miền rõ ràng; khi triển khai SQL thực, phải thiết kế `NOT NULL`, khóa và xử lý dữ liệu thiếu tương ứng. Không dùng một truy vấn phát hiện trùng sơ sài để kết luận mọi phụ thuộc đều đúng.

## 13. Phát hiện vấn đề phụ thuộc hàm trong dữ liệu hiện hữu

Trong một dự án migration, trước khi tách bảng, có thể dùng truy vấn hỗ trợ tìm **dấu hiệu** vi phạm các quy tắc dự kiến.

Giả sử có bảng cũ `order_lines_wide` với các cột như mục 5. Các câu lệnh sau **minh họa kiểm tra dữ liệu cũ**; bảng cũ không được tạo trong script ở mục 9.

### 13.1. Một đơn có nhiều mã khách?

```sql
SELECT order_id, COUNT(DISTINCT customer_id) AS customer_count
FROM order_lines_wide
GROUP BY order_id
HAVING COUNT(DISTINCT customer_id) > 1;
```

Nếu trả về hàng, quy tắc `order_id → customer_id` đang bị vi phạm trong dữ liệu (với các giá trị không NULL). Nếu không trả về hàng, chỉ có nghĩa **chưa quan sát thấy phản ví dụ bằng cách kiểm tra này**; cần xem cả dữ liệu NULL, nguồn nhập và cam kết nghiệp vụ.

### 13.2. Một mã khách có nhiều tên hiện tại?

```sql
SELECT
    customer_id,
    COUNT(DISTINCT customer_name) AS distinct_names
FROM order_lines_wide
WHERE customer_id IS NOT NULL
GROUP BY customer_id
HAVING COUNT(DISTINCT customer_name) > 1;
```

Nếu có kết quả, cần làm rõ tên nào được coi là tên hiện tại, hay các tên thực tế là **snapshot ở những thời điểm khác nhau**. Không tùy tiện chọn tên “mới nhất” khi chưa hiểu nguồn dữ liệu.

### 13.3. Một khóa dòng có nhiều bản ghi?

```sql
SELECT order_id, line_no, COUNT(*) AS row_count
FROM order_lines_wide
GROUP BY order_id, line_no
HAVING COUNT(*) > 1;
```

Bất kỳ kết quả nào cũng đáng kiểm tra khi mô hình yêu cầu `(order_id,line_no)` duy nhất. Nhưng một số hàng trùng có thể là hậu quả của phép `JOIN` khi xuất báo cáo, không nhất thiết là dữ liệu gốc bị trùng. Cần kiểm tra **đúng bảng nguồn và mức hạt dữ liệu**.

### 13.4. Cách hiểu kết quả kiểm tra

Các truy vấn `GROUP BY`/`COUNT` là công cụ **chẩn đoán**, không thay thế việc xác định FD từ nghiệp vụ. Ví dụ một tập dữ liệu 100 hàng có thể vô tình không có hai người trùng tên; điều đó không làm `name → customer_id` trở thành quy tắc đáng tin.

Một quá trình kiểm tra dữ liệu nên kết hợp **phỏng vấn nghiệp vụ, phân tích API, dữ liệu thực, ràng buộc hiện hành và kiểm thử mẫu ngoại lệ**.

## 14. Tạo mới và chuyển đổi lược đồ: làm sao không phát sinh dữ liệu lệch?

### 14.1. Tạo mới đúng khóa và ràng buộc

Với ứng dụng mới, nên đặt các bảng chủ quản và FK ngay từ đầu như mục 9. Cột `customer_id` trong `Orders` và `product_id` trong `OrderItems` nên được tham chiếu đến PK hợp lệ.

Ngoài ra, có thể tạo chỉ mục theo truy vấn thường gặp:

```sql
CREATE INDEX idx_orders_customer
    ON orders(customer_id);

CREATE INDEX idx_order_items_product
    ON order_items(product_id);
```

Trong PostgreSQL, PK đã có chỉ mục hỗ trợ. FK **không tự tạo chỉ mục ở phía con**, vì vậy cân nhắc chỉ mục trên `orders.customer_id` hoặc `order_items.product_id` khi truy vấn/xóa/cập nhật liên quan cần. Chỉ mục không thay FD hoặc ràng buộc toàn vẹn.

### 14.2. Migration theo giai đoạn

Nếu một ứng dụng đang dùng bảng rộng, quá trình chuẩn hóa có thể đi theo các bước:

1. **Khảo sát FD theo nghiệp vụ:** xác nhận “một đơn có một khách”, “một mã sản phẩm có một tên hiện tại”, “giá bán được chốt theo dòng”.
2. **Kiểm tra và làm sạch dữ liệu cũ:** tìm trùng `(order_id,line_no)`, dữ liệu mâu thuẫn, mã khách/sản phẩm thiếu và giá trị NULL.
3. **Tạo bảng mới với PK/FK và CHECK:** xác định thứ tự tạo và thứ tự nạp phù hợp.
4. **Nạp các bảng chủ quản:** `Customers` và `Products` với một hàng mỗi ID sau khi đã giải quyết dữ liệu mâu thuẫn.
5. **Nạp `Orders` và `OrderItems`:** giữ nguyên khóa dòng và giá chốt, kiểm tra tổng số đơn và dòng, tổng tiền của các đơn mẫu.
6. **Chuyển cách ghi:** ứng dụng ghi đúng các bảng mới theo giao dịch, tránh tình trạng một phần dữ liệu vẫn chỉ ghi vào bảng cũ.
7. **Chuyển cách đọc:** thay truy vấn từ bảng rộng bằng `JOIN`, hoặc dùng view thích hợp.
8. **Đối soát trước khi ngừng bảng cũ:** kiểm tra số lượng bản ghi, tổng tiền, các FK, quyền và khả năng phục hồi.

Không nên dùng `SELECT DISTINCT` một cách mù quáng để chọn tên khách/sản phẩm khi phát hiện dữ liệu mâu thuẫn. `DISTINCT` chỉ loại những bộ trùng hệt nhau; nó **không biết bản nào là giá trị nghiệp vụ đúng**.

### 14.3. Ghi một đơn trong một giao dịch

Khi tạo đơn mới và hai dòng hàng:

```sql
BEGIN;

INSERT INTO orders(order_id, customer_id, ordered_at)
VALUES (
    1004, 7, TIMESTAMPTZ '2026-12-04 15:00:00+07'
);

INSERT INTO order_items(
    order_id, line_no, product_id, quantity, unit_price_vnd
) VALUES
    (1004, 1, 10, 1, 125000),
    (1004, 2, 20, 2, 45000);

COMMIT;
```

Nếu chèn dòng hàng không thành công, ứng dụng phải `ROLLBACK` thay vì để đơn mới không có chi tiết ngoài ý muốn. FK ngăn dòng hàng trỏ đến đơn/sản phẩm không tồn tại; `CHECK` chặn lượng âm. Nhưng **FK phía dòng không tự bảo đảm mỗi đơn có ít nhất một dòng**, do đó nghiệp vụ vẫn cần quy trình giao dịch và kiểm tra thêm nếu quy tắc đó bắt buộc.

### 14.4. Chuẩn hóa và hiệu năng

Phân rã làm nhiều thông tin được lưu một lần, đổi lại một số truy vấn cần `JOIN`. Điều đó không đồng nghĩa chuẩn hóa “luôn chậm” hoặc phi chuẩn hóa “luôn nhanh”.

Hiệu năng phụ thuộc:

- Số hàng, phân bố dữ liệu và số lượng bảng tham gia.
- Các chỉ mục trên PK/FK và những điều kiện lọc thật.
- Kế hoạch `JOIN` và lượng dữ liệu ứng dụng cần nhận.
- Tần suất cập nhật, tính đồng thời và chi phí duy trì nhiều bản sao thông tin.
- Yêu cầu báo cáo OLTP/OLAP và có hay không các bảng tổng hợp/materialized view phục vụ riêng.

Có thể **phi chuẩn hóa có kiểm soát** khi đã đo workload và có chiến lược đồng bộ, nhưng nên hiểu FD và nguồn dữ liệu chuẩn trước khi sao chép để tối ưu. Với dữ liệu tài chính, các giá trị chốt lịch sử không phải “cache tùy ý” có thể bỏ đi.

## 15. Những sai lầm thường gặp

| Sai lầm | Vì sao sai | Cách suy nghĩ đúng |
| --- | --- | --- |
| Nhìn thấy hai cột không trùng trong mẫu rồi kết luận có FD | Mẫu dữ liệu không chứng minh quy tắc cho mọi trạng thái hợp lệ | Xác định FD từ nghiệp vụ, dùng dữ liệu để tìm phản ví dụ |
| Coi `X → Y` nghĩa là mã X “tính ra” Y | FD nói về tính xác định duy nhất, không phải công thức toán học | Phân biệt xác định dữ liệu và tính toán |
| Cho rằng FD đầy đủ nghĩa là mọi cột phải `NOT NULL` | “Đầy đủ” xét tập con vế trái, không xét dữ liệu thiếu | Kiểm tra proper subset của determinant |
| Coi `order_id → ordered_at` là “bộ phận” mà không nêu khóa ghép | Bản thân vế trái một cột không có tập con không rỗng để bỏ | Nêu “bộ phận **đối với khóa `(order_id,line_no)`**” |
| Tưởng 2NF loại hết lặp dữ liệu | 2NF chỉ chặn phụ thuộc bộ phận của thuộc tính không khóa vào khóa ứng viên | Sau 2NF còn kiểm tra phụ thuộc bắc cầu/3NF |
| Mô tả 3NF chỉ bằng “không có bắc cầu” trong mọi trường hợp | Thiếu điều kiện thuộc tính khóa, các khóa ứng viên khác nhau | Dùng tiêu chí X siêu khóa hoặc A prime |
| Tách `unit_price_vnd` vào bảng sản phẩm | Giá chốt của mỗi dòng không phụ thuộc chỉ vào mã sản phẩm | Giữ giá giao dịch tại dòng hàng |
| Cho rằng mọi tên sản phẩm đã lưu trong đơn phải phụ thuộc vào product_id | Tên **tại thời điểm mua** có thể thay đổi theo thời gian | Phân biệt snapshot lịch sử và tên danh mục hiện tại |
| Tách bảng chỉ theo một thuộc tính ghép không đủ xác định | `JOIN` có thể tạo hàng giả | Kiểm tra lossless join |
| Quên ràng buộc PK/FK sau khi tách bảng | Dữ liệu mồ côi, trùng khóa và truy vấn sai | Tạo khóa/ràng buộc và migration có kiểm tra |
| Tưởng chuẩn hóa giải quyết toàn bộ nghiệp vụ | Quy tắc liên hàng, quyền và đồng thời không tự được thực thi | Dùng giao dịch, kiểm soát quyền và cơ chế bổ sung |
| Dùng `COUNT(DISTINCT col)` để chứng minh FD bất chấp NULL | NULL có thể bị bỏ qua, dữ liệu thiếu không được phân tích | Thiết kế quy tắc NULL và kiểm tra đầy đủ |
| Gộp tất cả phiên bản lịch sử vào một FD “hiện tại” | Bỏ qua thời điểm hiệu lực | Xác định khóa/phạm vi theo thời gian |

## 16. Bài tập vận dụng

### Bài 1 — Phân loại phụ thuộc

Giả sử bảng `EnrollmentWide(student_id, course_id, term_id, student_name, course_title, final_grade)` có khóa ứng viên `(student_id, course_id, term_id)`. Các quy tắc:

```text
student_id -> student_name
course_id  -> course_title
(student_id, course_id, term_id) -> final_grade
```

**Câu hỏi:** Thuộc tính nào phụ thuộc **đầy đủ** vào khóa ghép, thuộc tính nào phụ thuộc **bộ phận**? Bảng có đạt 2NF không?

**Gợi ý:** `final_grade` phụ thuộc đầy đủ vào cả ba thành phần khóa theo giả định mỗi người có điểm riêng cho từng khóa trong mỗi kỳ. `student_name` chỉ cần `student_id`; `course_title` chỉ cần `course_id` — đây là phụ thuộc bộ phận của thuộc tính không khóa. Bảng chưa đạt 2NF.

### Bài 2 — Tìm đường bắc cầu

Bảng `Employees(employee_id, department_id, department_name)` có khóa `employee_id` và FD:

```text
employee_id   -> department_id
department_id -> department_name
```

**Câu hỏi:** Đường bắc cầu là gì? Lược đồ nên tách ra sao để tránh tên phòng ban lặp trên từng nhân viên?

**Gợi ý:** `employee_id → department_id → department_name`. Tạo `Departments(department_id PK, department_name)` và `Employees(employee_id PK, department_id FK)`. Một nhân viên vẫn chỉ thuộc một phòng theo giả định, nhưng tên phòng quản lý ở một bảng.

### Bài 3 — Tính bao đóng

Cho:

```text
R(A, B, C, D, E)
A  -> B
BC -> D
D  -> E
```

**Câu hỏi:** Tính `(A,C)⁺`. `(A,C)` có là siêu khóa không? Có thể bỏ A hoặc C mà vẫn suy ra toàn bộ thuộc tính không?

**Gợi ý:** Bắt đầu `{A,C}`, theo `A → B` thêm B; có B,C nên thêm D; có D nên thêm E. Bao đóng là `{A,B,C,D,E}`. `(A,C)` là siêu khóa và tối thiểu theo các FD đã cho, vì A⁺ chỉ có A,B, còn C⁺ chỉ có C.

### Bài 4 — Giá hiện tại và giá giao dịch

Một sản phẩm `product_id = 10` được bán ở hai ngày với đơn giá lần lượt 120.000 và 130.000 VND.

**Câu hỏi:** Có phụ thuộc `product_id → unit_price_vnd` không? Nếu sản phẩm có `current_price_vnd` trong danh mục thì trường giá nào được phép tách sang `Products`?

**Gợi ý:** Không có FD với **đơn giá tại lần bán**. `current_price_vnd` là thuộc tính của danh mục tại thời điểm hiện tại và có thể nằm trong `Products`; `unit_price_vnd` giữ ở `OrderItems`.

### Bài 5 — Phụ thuộc đầy đủ hay bộ phận?

Giả sử bảng `OrderLines(order_id, line_no, product_id, quantity, ordered_at)` có khóa `(order_id,line_no)`, và mọi dòng của một đơn cùng thời điểm đặt.

**Câu hỏi:** Xét sự phụ thuộc của `quantity` và `ordered_at` vào khóa ghép.

**Gợi ý:** `quantity` phụ thuộc đầy đủ nếu cần biết cả mã đơn và số dòng; `ordered_at` phụ thuộc bộ phận vì `order_id → ordered_at`.

### Bài 6 — Phân rã không mất mát?

Có hai hàng gốc:

```text
(student, course, instructor)
(An,   SQL,    Mai)
(Bình, SQL,    Long)
```

Người thiết kế tách thành `StudentCourse(student,course)` và `CourseInstructor(course,instructor)`.

**Câu hỏi:** `JOIN` lại bằng `course` tạo thêm những hàng nào? Vì sao chỉ được tách như vậy khi FD phù hợp?

**Gợi ý:** Có thể xuất hiện cặp giả `(An, SQL, Long)` và `(Bình, SQL, Mai)`. Ở dữ liệu gốc, một khóa SQL có hai giảng viên, nên `course → instructor` không đúng. Phép ghép qua course không giữ được đúng quan hệ gốc.

### Bài 7 — Khóa có nhiều thành phần và 3NF

Trong lược đồ `R(A,B,C)` với FD `AB → C` và `C → B`, hãy tìm khóa ứng viên và cho biết quan hệ có thể đạt 3NF nhưng chưa BCNF không.

**Gợi ý:** Khóa ứng viên **AB** và **AC**. `C → B` có C không là siêu khóa nhưng B là thuộc tính khóa, nên thỏa tiêu chí 3NF; nó vi phạm BCNF.

### Bài 8 — Thiết kế lại dữ liệu thư viện

Một bảng `LoansWide(loan_id, borrower_id, borrower_name, book_copy_id, book_title, borrowed_at, due_at)` có khóa `loan_id`. Giả sử:

```text
loan_id      -> borrower_id, book_copy_id, borrowed_at, due_at
borrower_id  -> borrower_name
book_copy_id -> book_title
```

**Câu hỏi:** Bảng có vấn đề **phụ thuộc bộ phận vào PK** không? Có đường bắc cầu nào? Đề xuất bảng sau khi chuẩn hóa.

**Gợi ý:** PK chỉ một cột nên không có phụ thuộc bộ phận vào khóa ghép theo ví dụ. Có đường `loan_id → borrower_id → borrower_name` và `loan_id → book_copy_id → book_title`. Có thể tách `Borrowers`, `BookCopies` và `Loans` với PK/FK. Nếu nhiều bản sao vật lý cùng thuộc một đầu sách, nên còn phân biệt `BookTitles` và `BookCopies` theo nghiệp vụ.

### Bài 9 — Chọn tên cột đúng ngữ nghĩa

Một hóa đơn đã gửi cho khách phải giữ nguyên tên người nhận tại thời điểm xuất hóa đơn, dù khách đổi tên hiển thị sau đó.

**Câu hỏi:** Có nên luôn lấy `customers.customer_name` bằng `JOIN` để in lại hóa đơn không? Việc lưu `recipient_name_at_issue` trong hóa đơn có nhất thiết vi phạm 3NF không?

**Gợi ý:** Không nên dùng tên hiện tại để thay thông tin đã công bố lịch sử. `recipient_name_at_issue` là **giá trị chốt cho hóa đơn**; nó không nhất thiết tuân theo FD `customer_id → recipient_name_at_issue` trên nhiều hóa đơn ở các thời điểm khác nhau. Lưu snapshot đúng nghĩa có thể hợp lý.

## 17. Bảng kiểm khi phân tích phụ thuộc hàm

Trước khi tách một bảng, hãy kiểm tra:

| Câu hỏi | Vì sao quan trọng? |
| --- | --- |
| Một hàng biểu diễn **thực thể/sự kiện** nào? | Xác định mức hạt và khóa đúng |
| Có những **khóa ứng viên** nào, không chỉ PK được chọn? | 2NF/3NF xét cả các khóa ứng viên |
| FD nào được **nghiệp vụ bảo đảm**, FD nào chỉ thấy trong dữ liệu mẫu? | Tránh chuẩn hóa theo suy đoán |
| Vế trái của FD có cần **toàn bộ** các thành phần không? | Nhận diện phụ thuộc đầy đủ |
| Có thuộc tính không khóa phụ thuộc vào **một phần khóa ghép** không? | Phát hiện vi phạm 2NF |
| Có **X → Y → Z** với Y không là siêu khóa và Z không khóa không? | Phát hiện vi phạm 3NF điển hình |
| Có phân biệt **giá hiện tại** và **giá trị lịch sử đã chốt** không? | Tránh làm mất tính đúng của giao dịch |
| Sau khi phân rã, `JOIN` có tạo bộ giả không? | Bảo đảm kết nối không mất mát |
| Có còn cách kiểm tra các FD và quy tắc nghiệp vụ bằng constraint không? | Xem xét bảo toàn phụ thuộc |
| Các bảng mới đã có **PK/FK/NOT NULL/CHECK** phù hợp chưa? | Bảo đảm toàn vẹn thực thi |
| Migration có thể giữ dữ liệu nhất quán trong khi ứng dụng ghi không? | Tránh tạo lỗi mới lúc chuyển đổi |
| Có cần đo hiệu năng và bổ sung chỉ mục theo truy vấn thật không? | Cân bằng chuẩn hóa với vận hành |

## 18. Ghi nhớ

**Phụ thuộc hàm đầy đủ** là khi **toàn bộ tập thuộc tính xác định** đều cần thiết. **Phụ thuộc hàm bộ phận** xảy ra khi **một phần tập xác định** đã đủ; trong kiểm tra 2NF, đây là vấn đề khi thuộc tính không khóa phụ thuộc vào một phần khóa ứng viên ghép. **Phụ thuộc hàm bắc cầu** xảy ra khi một thuộc tính được suy ra thông qua thuộc tính trung gian; với 3NF, điều đáng quan tâm là những FD có vế trái không phải siêu khóa và vế phải không phải thuộc tính khóa.

Quá trình chuẩn hóa có thể hình dung:

```text
Phân tích nghiệp vụ và FD
        |
        v
Tìm tất cả khóa ứng viên
        |
        v
1NF: mô hình các thuộc tính và hàng rõ ràng
        |
        v
2NF: loại phụ thuộc bộ phận của thuộc tính không khóa
        |
        v
3NF: loại FD vi phạm tiêu chí siêu khóa / prime attribute
        |
        v
Kiểm tra lossless join, dependency preservation,
PK/FK, giao dịch, truy vấn và hiệu năng
```

Không phải giá trị lặp nào cũng là lỗi: **đơn giá bán và tên đã chốt khi phát hành chứng từ** có thể cần lưu trong lịch sử, ngay cả khi danh mục hiện tại đã thay đổi. Điều quan trọng là đặt tên và định nghĩa **đúng ngữ nghĩa của mỗi thuộc tính**, rồi phân tích FD trên ngữ nghĩa đó.

Đây là nền tảng để chuyển từ hiểu bảng/khóa sang **thiết kế lược đồ quan hệ đáng tin cậy** trong DATABASE_FUNDAMENTALS: dữ liệu được lưu đúng nơi, ràng buộc có thể thực thi, báo cáo không bị thay đổi ngoài ý muốn và hệ thống có cơ sở để mở rộng, tối ưu và bảo trì.
