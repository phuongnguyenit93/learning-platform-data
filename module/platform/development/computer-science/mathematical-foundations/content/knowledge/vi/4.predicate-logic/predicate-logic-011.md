# Ứng dụng vị từ vào hợp đồng, truy vấn và tính chất dữ liệu

Một yêu cầu như “chỉ được lấy hàng nếu kho còn đủ” có thể xuất hiện dưới nhiều hình thức: điều kiện kiểm tra trong hàm, điều kiện lọc của câu lệnh cập nhật hoặc ràng buộc về trạng thái dữ liệu sau thao tác. Logic vị từ cung cấp một cách diễn đạt chung để giữ cho các hình thức đó cùng một nghĩa.

Bài học dùng ví dụ khách hàng, đơn hàng và tồn kho để nối ba ứng dụng:

- **Hợp đồng chương trình:** đầu vào nào được phép, kết quả phải đáp ứng điều gì?
- **Truy vấn:** đối tượng nào thỏa một yêu cầu có “có ít nhất một”, “không có” hoặc “mọi”?
- **Tính chất dữ liệu:** trạng thái nào hợp lệ và cách tìm trạng thái vi phạm?

Mục tiêu là rèn cách mô hình hóa yêu cầu bằng vị từ, rồi dùng công thức để giải thích hành vi chương trình và kiểm tra ý nghĩa của truy vấn.

## 1. Chọn miền và định nghĩa ngôn ngữ của bài toán

Giả sử hệ thống có các tập đối tượng:

- $C$: khách hàng.
- $O$: đơn hàng.
- $I$: dòng hàng của đơn.
- $P$: sản phẩm.

Ta dùng các vị từ và hàm:

| Ký hiệu | Ý nghĩa |
|---|---|
| $Active(c)$ | Khách hàng $c$ đang hoạt động |
| $Owner(o)$ | Khách hàng sở hữu đơn $o$ |
| $Paid(o)$ | Đơn $o$ đã thanh toán |
| $Cancelled(o)$ | Đơn $o$ đã hủy |
| $InOrder(i,o)$ | Dòng hàng $i$ thuộc đơn $o$ |
| $ProductOf(i)$ | Sản phẩm của dòng hàng $i$ |
| $Qty(i)$ | Số lượng của dòng hàng $i$ |
| $Stock(p)$ | Số lượng tồn hiện có của sản phẩm $p$ |

Ví dụ:

$$
\exists o\in O\;(Owner(o)=c\land Paid(o))
$$

nghĩa là khách hàng $c$ có ít nhất một đơn đã thanh toán.

Ở đây, ký hiệu $\exists o\in O$ là lượng từ có miền được ghi rõ. Nếu dùng một miền chung cho nhiều loại đối tượng, phải thêm vị từ loại thích hợp. Chẳng hạn, $\exists o\in O\,A(o)$ tương ứng với $\exists o(Order(o)\land A(o))$.

Các hàm $Owner$, $ProductOf$, $Qty$ và $Stock$ được hiểu là có giá trị xác định cho mọi đầu vào thuộc đúng miền của chúng. Nếu dữ liệu cho phép thiếu giá trị, cần mô hình hóa sự thiếu đó riêng; không thể mặc nhiên coi nó như một giá trị thông thường.

## 2. Một vị từ có thể mô tả đầu vào, kết quả hoặc toàn trạng thái

Xét ba biểu thức:

$$
q>0,
$$

$$
r=s-q,
$$

$$
\forall p\in P\;(Stock(p)\ge 0).
$$

Cả ba đều là điều kiện có giá trị đúng hoặc sai sau khi xác định các biến và dữ liệu, nhưng chúng nói về những phạm vi khác nhau:

- $q>0$ kiểm tra một đầu vào số lượng.
- $r=s-q$ liên hệ đầu vào với kết quả.
- $\forall p\in P(Stock(p)\ge 0)$ kiểm tra mọi sản phẩm trong một trạng thái kho.

Sự khác biệt này quan trọng khi thiết kế chương trình. Kiểm tra đúng một đầu vào không tự bảo đảm mọi dữ liệu trong hệ thống hợp lệ. Tương tự, trạng thái trước thao tác hợp lệ chưa tự bảo đảm trạng thái sau thao tác cũng hợp lệ.

## 3. Tiền điều kiện và hậu điều kiện của một hàm

### 3.1. Hợp đồng cho phép tính tồn kho còn lại

Giả sử hàm nhận:

- $s$: tồn kho trước khi lấy hàng.
- $q$: số lượng cần lấy.

Hàm trả về $r$, tồn kho còn lại.

Một tiền điều kiện hợp lý là:

$$
Pre(s,q)\equiv q>0\land s\ge q.
$$

Nó yêu cầu lượng lấy dương và kho đủ hàng. Hai điều kiện này cũng suy ra $s>0$.

Hậu điều kiện:

$$
Post(s,q,r)\equiv r=s-q\land r\ge 0.
$$

Hợp đồng phát biểu:

> Với mọi đầu vào thỏa $Pre$, nếu hàm kết thúc bình thường và trả về $r$, kết quả phải thỏa $Post$.

Với một hàm toán học $f$, ta có thể viết:

$$
\forall s\forall q\left(
Pre(s,q)\rightarrow Post(s,q,f(s,q))
\right).
$$

Khi nói về chương trình, phát biểu “nếu kết thúc” là tính đúng đắn bộ phận. Muốn bảo đảm chương trình hoàn thành và trả kết quả, còn phải xác lập sự kết thúc trên các đầu vào hợp lệ.

### 3.2. Một cài đặt Java đơn giản

```java
static int remainingStock(int current, int quantity) {
    if (quantity <= 0 || current < quantity) {
        throw new IllegalArgumentException("Invalid stock request");
    }
    return current - quantity;
}
```

Trên nhánh trả về bình thường, ta biết:

$$
quantity>0\land current\ge quantity.
$$

Do đó:

$$
current-quantity\ge 0.
$$

Phép trừ này cũng nằm trong miền giá trị của kiểu `int`: hai đầu vào hợp lệ đều không âm, và kết quả ở giữa 0 và `current`. Vì vậy trong trường hợp cụ thể này, lập luận số học không bị phá vỡ bởi tràn số.

Hợp đồng thành công và hành vi đầu vào không hợp lệ là hai phần cần phân biệt. Tiền điều kiện nói miền đầu vào mà kết quả bình thường được bảo đảm. Đoạn mã còn quy định rõ đầu vào ngoài miền đó sẽ bị từ chối bằng ngoại lệ.

### 3.3. Tiền điều kiện phải đủ để suy ra hậu điều kiện

Nếu chỉ yêu cầu $q>0$, ta vẫn có thể nhận $s=2$, $q=5$. Khi đó $r=-3$, vi phạm $r\ge 0$.

Nếu chỉ yêu cầu $s\ge q$, ta có thể nhận $q=-2$, khiến phép “lấy hàng” tăng tồn kho. Điều này không phù hợp với ý nghĩa nghiệp vụ đã chọn.

Viết các thành phần thành vị từ giúp tìm chính xác giả thiết còn thiếu, thay vì chỉ kiểm tra vài ví dụ thuận lợi.

## 4. Hợp đồng cho thao tác thay đổi trạng thái

Hàm vừa rồi chỉ tính một giá trị. Nếu thao tác thật sự cập nhật kho, ta phải phân biệt trạng thái trước và sau.

Gọi:

- $Stock_{before}(p)$: tồn trước thao tác.
- $Stock_{after}(p)$: tồn sau thao tác.
- $p_0$: sản phẩm được lấy hàng.
- $q$: số lượng lấy.

Tiền điều kiện:

$$
p_0\in P\land q>0\land Stock_{before}(p_0)\ge q.
$$

Hậu điều kiện cần có:

$$
Stock_{after}(p_0)=Stock_{before}(p_0)-q,
$$

và:

$$
\forall p\in P\left(
p\ne p_0\rightarrow Stock_{after}(p)=Stock_{before}(p)
\right).
$$

Điều kiện thứ hai nói các sản phẩm khác giữ nguyên tồn kho. Đây thường được gọi là **điều kiện khung**: chỉ rõ phần trạng thái không bị thao tác thay đổi.

Nếu chỉ viết “tồn của $p_0$ giảm đúng $q$”, một cài đặt đồng thời đặt tồn mọi sản phẩm khác về 0 vẫn thỏa phần hậu điều kiện quá yếu đó.

### 4.1. Bảo toàn bất biến

Bất biến kho là:

$$
Inv\equiv\forall p\in P\;(Stock(p)\ge 0).
$$

Để chứng minh thao tác lấy hàng bảo toàn bất biến, giả sử $Inv$ đúng trước thao tác:

- Với $p=p_0$, tiền điều kiện đủ hàng bảo đảm tồn mới không âm.
- Với $p\ne p_0$, điều kiện khung giữ nguyên tồn; tồn trước không âm nên tồn sau vẫn không âm.

Vậy $Inv$ đúng sau thao tác.

Bước phân chia hai trường hợp này cho thấy hậu điều kiện cục bộ và điều kiện khung phối hợp để bảo đảm một tính chất phổ quát của dữ liệu.

### 4.2. Điều kiện phải gắn với thời điểm cập nhật

Giả sử kho còn 5 sản phẩm. Hai yêu cầu cùng muốn lấy 4 sản phẩm và cùng đọc được tồn bằng 5. Mỗi yêu cầu kiểm tra riêng đều thấy đủ hàng, nhưng chấp nhận cả hai sẽ cam kết tổng cộng 8 sản phẩm khi chỉ có 5.

Công thức tiền điều kiện không sai; vấn đề là trạng thái được kiểm tra có thể không còn là trạng thái dùng cho cập nhật. Một cách triển khai phải bảo đảm việc kiểm tra đủ hàng và cập nhật có quan hệ nguyên tử phù hợp với mô hình đồng thời đang dùng.

Trong mô hình một phép cập nhật bản ghi nguyên tử, ý tưởng có thể được biểu diễn bằng truy vấn tham số:

```sql
UPDATE products
SET stock = stock - :quantity
WHERE product_id = :product_id
  AND :quantity > 0
  AND stock >= :quantity;
```

Các tên bắt đầu bằng `:` biểu diễn tham số trong ví dụ. Cách truyền tham số cụ thể phụ thuộc công cụ thực thi.

Với `product_id` là khóa chính, số bản ghi bị cập nhật cho biết có sản phẩm đáp ứng điều kiện tại thao tác đó hay không. Việc kết hợp thao tác này với các thay đổi khác, chẳng hạn tạo đơn hàng, cần được thực hiện trong cơ chế giao dịch phù hợp để toàn bộ hậu điều kiện nghiệp vụ được giữ.

## 5. Từ vị từ sang truy vấn trên dữ liệu

Giả sử dữ liệu được tổ chức như sau:

| Bảng | Cột dùng trong bài |
|---|---|
| `customers` | `customer_id`, `active` |
| `orders` | `order_id`, `customer_id`, `status` |
| `order_items` | `order_id`, `product_id`, `quantity` |
| `products` | `product_id`, `stock` |

Trong các ví dụ:

- Mỗi mã khách hàng, đơn hàng và sản phẩm là khóa chính ở bảng tương ứng.
- Một dòng hàng được nhận diện bằng cặp `(order_id, product_id)`; mỗi sản phẩm xuất hiện nhiều nhất một dòng trong một đơn.
- Các tham chiếu khách hàng, đơn hàng và sản phẩm có khóa ngoại phù hợp.
- Các cột đang dùng để so sánh đều không nhận `NULL`.
- `status` biểu diễn trạng thái, trong đó có các giá trị `'PAID'` và `'CANCELLED'`.

Những giả thiết này làm rõ cách ánh xạ giữa mô hình toán học và các bản ghi SQL. Chẳng hạn, $Owner(o)=c$ được biểu diễn bằng việc `orders.customer_id` bằng `customers.customer_id`.

### 5.1. Có ít nhất một: dùng EXISTS

Yêu cầu:

> Tìm khách hàng đang hoạt động và có ít nhất một đơn đã thanh toán.

Vị từ chọn khách hàng:

$$
Eligible(c)\equiv Active(c)\land
\exists o\in O\;(Owner(o)=c\land Paid(o)).
$$

Truy vấn:

```sql
SELECT c.customer_id
FROM customers AS c
WHERE c.active = TRUE
  AND EXISTS (
      SELECT 1
      FROM orders AS o
      WHERE o.customer_id = c.customer_id
        AND o.status = 'PAID'
  );
```

Truy vấn con phụ thuộc vào khách hàng $c$ của dòng ngoài. Với mỗi khách hàng, nó hỏi có tồn tại một đơn phù hợp hay không.

`EXISTS` kiểm tra sự tồn tại, nên khách hàng có ba đơn đã thanh toán vẫn được chọn qua một dòng khách hàng. Nếu thay bằng phép nối trực tiếp với `orders`, khách hàng đó có thể xuất hiện ba lần trong kết quả nếu không xử lý sự lặp.

Đây là điểm cần chú ý vì logic tập hợp xét đối tượng, còn truy vấn SQL thông thường có thể trả nhiều dòng trùng giá trị.

### 5.2. Không có: dùng NOT EXISTS

Yêu cầu:

> Tìm khách hàng không có đơn đã hủy.

Công thức:

$$
NoCancelled(c)\equiv
\neg\exists o\in O\;(Owner(o)=c\land Cancelled(o)).
$$

Truy vấn:

```sql
SELECT c.customer_id
FROM customers AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM orders AS o
    WHERE o.customer_id = c.customer_id
      AND o.status = 'CANCELLED'
);
```

Khách hàng chưa có đơn nào cũng thỏa yêu cầu: không thể tìm được đơn đã hủy của họ.

Nếu yêu cầu thực sự là “đã từng đặt hàng và không có đơn đã hủy”, phải bổ sung một điều kiện tồn tại đơn. Không thể suy ra việc từng đặt hàng từ điều kiện phủ định ở trên.

## 6. Diễn đạt “mọi” bằng cách loại trừ phản ví dụ

SQL có thể biểu diễn nhiều điều kiện phổ quát bằng mẫu:

$$
\forall x\;A(x)
\quad\equiv\quad
\neg\exists x\;\neg A(x).
$$

### 6.1. Mọi đơn của khách hàng đều đã thanh toán

Công thức:

$$
AllPaid(c)\equiv
\forall o\in O\;(Owner(o)=c\rightarrow Paid(o)).
$$

Phủ định của điều kiện bên trong là:

$$
Owner(o)=c\land\neg Paid(o).
$$

Vì vậy có dạng tương đương:

$$
AllPaid(c)\equiv
\neg\exists o\in O\;(Owner(o)=c\land\neg Paid(o)).
$$

Truy vấn:

```sql
SELECT c.customer_id
FROM customers AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM orders AS o
    WHERE o.customer_id = c.customer_id
      AND o.status <> 'PAID'
);
```

Ta không tìm các đơn đúng điều kiện rồi hy vọng đã kiểm tra hết. Ta tìm đơn **vi phạm**; khách hàng được chọn nếu không có phản ví dụ nào.

### 6.2. Điều kiện tồn tại cần được viết riêng

Truy vấn trên chọn cả khách hàng chưa có đơn. Để yêu cầu “có ít nhất một đơn và mọi đơn đều đã thanh toán”, viết:

```sql
SELECT c.customer_id
FROM customers AS c
WHERE EXISTS (
    SELECT 1
    FROM orders AS o
    WHERE o.customer_id = c.customer_id
)
AND NOT EXISTS (
    SELECT 1
    FROM orders AS o
    WHERE o.customer_id = c.customer_id
      AND o.status <> 'PAID'
);
```

Hai mệnh đề trả lời hai câu hỏi độc lập:

1. Có đơn nào của khách hàng không?
2. Có đơn nào của khách hàng chưa thanh toán không?

Kết hợp “có” ở câu đầu và “không” ở câu sau mới đúng nghĩa yêu cầu.

### 6.3. Kiểm tra bằng dữ liệu nhỏ

| Khách hàng | Trạng thái các đơn | Mọi đơn đều đã thanh toán | Có đơn và mọi đơn đều đã thanh toán |
|---|---|:---:|:---:|
| An | Không có đơn | Đúng | Sai |
| Bình | PAID | Đúng | Đúng |
| Chi | PAID, PAID | Đúng | Đúng |
| Dũng | PAID, CANCELLED | Sai | Sai |

Dòng của An giúp phát hiện việc bỏ sót yêu cầu tồn tại. Dòng của Dũng giúp phát hiện truy vấn chỉ kiểm tra “có một đơn đã thanh toán” rồi nhầm thành “mọi đơn đều đã thanh toán”.

## 7. Ràng buộc số lượng trong truy vấn

Yêu cầu “khách hàng có ít nhất hai đơn đã thanh toán” có thể viết:

$$
\exists o_1\in O\;\exists o_2\in O\left(
o_1\ne o_2
\land Owner(o_1)=c\land Owner(o_2)=c
\land Paid(o_1)\land Paid(o_2)
\right).
$$

Hai biến đơn phải khác nhau; nếu không, một đơn có thể được dùng làm cả hai nhân chứng.

Trong SQL, với khóa chính `order_id`, có thể đếm đơn trực tiếp:

```sql
SELECT c.customer_id
FROM customers AS c
WHERE (
    SELECT COUNT(*)
    FROM orders AS o
    WHERE o.customer_id = c.customer_id
      AND o.status = 'PAID'
) >= 2;
```

Thay `>= 2` bằng `= 2` để yêu cầu đúng hai, hoặc `<= 2` để yêu cầu nhiều nhất hai.

Cần giữ đúng đơn vị đếm. Nếu nối `orders` với `order_items`, một đơn có ba dòng hàng có thể tạo ba dòng kết quả trung gian. Khi đó `COUNT(*)` trên kết quả nối đang đếm dòng hàng tham gia nối, không còn tự động là số đơn.

Nếu mục tiêu là đếm các đơn xuất hiện trong kết quả nối, có thể cần đếm `DISTINCT order_id`, nhưng còn phải kiểm tra phép nối có loại mất các đơn không có dòng hàng hay không. Định nghĩa tập đối tượng cần đếm trước khi chọn cách tổng hợp sẽ giúp tránh sửa truy vấn theo cảm tính.

## 8. Diễn đạt tính chất hợp lệ của dữ liệu

Một tính chất dữ liệu là vị từ trên toàn trạng thái. Ví dụ, nếu $S$ biểu diễn trạng thái cơ sở dữ liệu, ta có thể viết $Valid(S)$.

### 8.1. Số lượng của mọi dòng hàng phải dương

$$
PositiveQuantities(S)\equiv
\forall i\in I\;(Qty(i)>0).
$$

Điều kiện vi phạm là:

$$
\exists i\in I\;(Qty(i)\le 0).
$$

Truy vấn tìm các dòng vi phạm:

```sql
SELECT order_id, product_id, quantity
FROM order_items
WHERE quantity <= 0;
```

Truy vấn trả rỗng nghĩa là không có phản ví dụ trong trạng thái được đọc, dưới giả thiết `quantity` không `NULL`.

### 8.2. Tồn kho của mọi sản phẩm không âm

$$
NonnegativeStock(S)\equiv
\forall p\in P\;(Stock(p)\ge 0).
$$

Truy vấn phản ví dụ:

```sql
SELECT product_id, stock
FROM products
WHERE stock < 0;
```

Để tính chất là bất biến của hệ thống, mọi thao tác được phép sửa `stock` phải bảo toàn nó. Một truy vấn kiểm tra không tự thay thế điều kiện kiểm soát các thao tác ghi.

### 8.3. Mọi đơn đã thanh toán có ít nhất một dòng hàng

$$
NonemptyPaidOrders(S)\equiv
\forall o\in O\left(
Paid(o)\rightarrow\exists i\in I\;InOrder(i,o)
\right).
$$

Phủ định:

$$
\exists o\in O\left(
Paid(o)\land\forall i\in I\;\neg InOrder(i,o)
\right).
$$

Truy vấn tìm đơn vi phạm:

```sql
SELECT o.order_id
FROM orders AS o
WHERE o.status = 'PAID'
  AND NOT EXISTS (
      SELECT 1
      FROM order_items AS i
      WHERE i.order_id = o.order_id
  );
```

Một khóa ngoại từ `order_items.order_id` đến `orders.order_id` bảo đảm mỗi dòng hàng tham chiếu một đơn tồn tại. Nó không bảo đảm chiều ngược lại rằng mỗi đơn đã thanh toán có dòng hàng.

Hai yêu cầu có hướng lượng từ khác nhau:

- Mỗi dòng hàng phải có một đơn được tham chiếu.
- Mỗi đơn đã thanh toán phải có ít nhất một dòng hàng.

### 8.4. Kết hợp các tính chất

Một định nghĩa hợp lệ có thể là:

$$
Valid(S)\equiv
PositiveQuantities(S)
\land NonnegativeStock(S)
\land NonemptyPaidOrders(S)
\land ReferentialIntegrity(S).
$$

Trong đó $ReferentialIntegrity(S)$ biểu diễn những điều kiện tham chiếu đã chọn, chẳng hạn mọi dòng hàng đều thuộc một đơn có thật và chỉ một sản phẩm có thật.

Tách thành các vị từ có tên giúp giải thích lỗi cụ thể. Nếu $Valid(S)$ sai, hệ thống nên chỉ ra thành phần nào bị vi phạm và đối tượng nào là nhân chứng, thay vì chỉ báo “dữ liệu không hợp lệ”.

## 9. NULL và sự khác biệt với logic hai giá trị

Logic cổ điển trong các công thức của bài dùng hai giá trị: đúng và sai. Trong SQL, phép so sánh với `NULL` có thể cho giá trị `UNKNOWN`.

Ví dụ, nếu bỏ giả thiết `status` không `NULL`, biểu thức:

```sql
status <> 'PAID'
```

không đánh giá thành `TRUE` khi `status` là `NULL`. Trong mệnh đề `WHERE`, dòng đó không được chọn. Vì vậy truy vấn tìm đơn “khác PAID” có thể không coi đơn chưa biết trạng thái là phản ví dụ.

Trước khi dịch vị từ, phải quyết định ý nghĩa nghiệp vụ của giá trị thiếu. Nếu yêu cầu là “chỉ được coi đã thanh toán khi trạng thái xác định bằng PAID”, các đơn có trạng thái thiếu phải bị coi là chưa đáp ứng. Khi đó truy vấn tìm đơn vi phạm dùng:

```sql
WHERE o.status IS NULL
   OR o.status <> 'PAID'
```

Nếu dữ liệu bắt buộc không thiếu trạng thái, ràng buộc `NOT NULL` cùng miền giá trị trạng thái rõ ràng giúp ánh xạ đơn giản hơn.

Vấn đề tương tự xảy ra với `quantity` và `stock`: truy vấn `quantity <= 0` không tự tìm mọi dòng có số lượng thiếu. Nếu cho phép dữ liệu thiếu mà muốn coi đó là lỗi, phải thêm `quantity IS NULL` vào điều kiện vi phạm.

Điểm chính là xác định ý nghĩa của dữ liệu trước. Không nên coi một giá trị chưa biết như thể nó luôn là sai trong logic hai giá trị.

## 10. Chọn ca kiểm tra từ cấu trúc lượng từ

Công thức gợi ý trực tiếp những trường hợp cần thử:

| Cấu trúc yêu cầu | Trường hợp cần phân biệt |
|---|---|
| Có ít nhất một đối tượng phù hợp | Không có, có một, có nhiều |
| Mọi đối tượng đều phù hợp | Miền rỗng, mọi đối tượng đúng, một đối tượng sai |
| Có đúng hai | Có 0, 1, 2 và 3 đối tượng |
| Tiền điều kiện kéo theo hậu điều kiện | Đầu vào hợp lệ ở biên và đầu vào thiếu từng điều kiện |
| Mọi đối tượng khác giữ nguyên | Đối tượng được sửa và ít nhất một đối tượng ngoài phạm vi sửa |

Ví dụ với `remainingStock`:

| Đầu vào $(s,q)$ | Mong đợi theo hợp đồng |
|---|---|
| $(5,2)$ | Trả 3 |
| $(5,5)$ | Trả 0 |
| $(5,0)$ | Từ chối vì lượng lấy không dương |
| $(5,6)$ | Từ chối vì thiếu hàng |
| $(5,-1)$ | Từ chối vì lượng lấy âm |

Những trường hợp này giúp phân biệt các thành phần của tiền điều kiện. Chúng không thay thế chứng minh cho mọi đầu vào, nhưng có mục đích rõ ràng hơn việc chỉ chọn vài số ngẫu nhiên.

Với truy vấn “mọi đơn đều đã thanh toán”, trường hợp khách hàng không có đơn đặc biệt quan trọng. Với truy vấn đếm đơn sau phép nối, cần một đơn có nhiều dòng hàng để phát hiện việc đếm nhầm đơn thành dòng.

## 11. Các lỗi thường gặp khi chuyển giữa công thức và cài đặt

| Lỗi | Hậu quả | Cách diễn đạt đúng |
|---|---|---|
| Dùng “có một đơn đã thanh toán” thay “mọi đơn đều đã thanh toán” | Khách có cả đơn đúng và đơn sai vẫn được chọn | Tìm sự vắng mặt của đơn phản ví dụ |
| Dùng điều kiện phổ quát để suy ra tồn tại | Khách không có đơn có thể vẫn được chọn | Thêm một lượng từ tồn tại nếu yêu cầu cần |
| Chỉ mô tả kết quả, bỏ điều kiện đầu vào | Không rõ hàm phải làm gì khi thiếu hàng | Viết tiền điều kiện và hành vi ngoài miền hợp lệ |
| Chỉ mô tả phần dữ liệu được sửa | Cho phép tác động phụ không mong muốn | Bổ sung điều kiện khung |
| Đếm dòng của phép nối như đếm đối tượng | Một đơn nhiều dòng bị đếm nhiều lần | Xác định khóa nhận diện và tập cần đếm |
| Dùng khóa ngoại để suy ra phía được tham chiếu có phần tử con | Đơn rỗng vẫn có thể tồn tại | Viết riêng ràng buộc tồn tại theo chiều ngược lại |
| Bỏ qua NULL khi dịch phủ định | Điều kiện SQL không còn tương ứng logic hai giá trị | Quy định giá trị thiếu hoặc xử lý rõ bằng IS NULL |
| Kiểm tra đủ hàng ở một thời điểm rồi cập nhật dựa trên dữ liệu cũ | Nhiều yêu cầu có thể cùng cam kết vượt tồn | Gắn việc kiểm tra với thao tác ghi theo mô hình giao dịch |

## 12. Bài tập tự kiểm tra

### Bài 1: Hợp đồng tính tồn kho

Với tiền điều kiện $q>0\land s\ge q$, hãy chứng minh hậu điều kiện mạnh hơn:

$$
0\le r<s,
$$

khi $r=s-q$.

**Gợi ý đáp án:** từ $s\ge q$ suy ra $s-q\ge 0$; từ $q>0$ suy ra $s-q<s$. Kết hợp với $r=s-q$ được kết luận.

### Bài 2: Chưa từng đặt hàng

Viết công thức và truy vấn tìm khách hàng chưa có đơn nào.

**Gợi ý đáp án:**

$$
\neg\exists o\in O\;(Owner(o)=c).
$$

```sql
SELECT c.customer_id
FROM customers AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM orders AS o
    WHERE o.customer_id = c.customer_id
);
```

### Bài 3: Đúng hai đơn đã thanh toán

Thay đổi truy vấn đếm trong bài để tìm khách hàng có đúng hai đơn đã thanh toán. Giải thích vì sao khách hàng có ba đơn không được chọn.

**Gợi ý đáp án:** dùng điều kiện `COUNT(*) = 2` trên bảng `orders` trong truy vấn con tương ứng. Đếm đủ cả ba đơn cho kết quả 3, không bằng 2. Dùng `>= 2` chỉ diễn đạt ít nhất hai.

### Bài 4: Tìm dữ liệu vi phạm một quy tắc

Quy tắc mới là “mọi đơn đã thanh toán thuộc khách hàng đang hoạt động”. Hãy viết vị từ toàn trạng thái và truy vấn phản ví dụ, dưới các giả thiết khóa ngoại và cột không `NULL` của bài.

**Gợi ý đáp án:**

$$
\forall o\in O\;(Paid(o)\rightarrow Active(Owner(o))).
$$

```sql
SELECT o.order_id, o.customer_id
FROM orders AS o
JOIN customers AS c
  ON c.customer_id = o.customer_id
WHERE o.status = 'PAID'
  AND c.active = FALSE;
```

Khóa ngoại bảo đảm mỗi đơn có khách hàng để phép nối xét đến. Nếu bỏ giả thiết ấy, một đơn tham chiếu khách hàng không tồn tại có thể bị phép nối trong loại khỏi kết quả; cần kiểm tra lỗi tham chiếu riêng.

### Bài 5: Điều kiện khung còn thiếu

Một thao tác lấy hàng thỏa $Stock_{after}(p_0)=Stock_{before}(p_0)-q$, nhưng vô tình giảm tồn của sản phẩm khác. Hậu điều kiện đã đủ để phát hiện lỗi chưa?

**Gợi ý đáp án:** chưa, nếu chỉ có phương trình cho $p_0$. Cần thêm điều kiện mọi $p\ne p_0$ giữ nguyên tồn hoặc mô tả chính xác tập sản phẩm được phép thay đổi.

## 13. Quy trình dùng vị từ trong công việc lập trình

Có thể đi từ yêu cầu đến cài đặt theo một chuỗi liên tục:

1. **Xác định miền và định danh:** đang nói về người dùng, đơn hàng, dòng hàng hay giá trị thuộc tính?
2. **Đặt tên vị từ:** điều kiện nào chọn đối tượng và điều kiện nào mô tả trạng thái hợp lệ?
3. **Viết lượng từ:** ít nhất một, không có, mọi hay đúng một số lượng?
4. **Xác định thời điểm:** điều kiện nói về đầu vào, trạng thái trước, trạng thái sau hay cả hai?
5. **Dịch sang cơ chế phù hợp:** kiểm tra đầu vào, hậu điều kiện, ràng buộc dữ liệu hoặc truy vấn tìm phản ví dụ.
6. **Đối chiếu mô hình thực thi:** giá trị thiếu, bản ghi lặp, khóa tham chiếu và thao tác đồng thời có làm đổi nghĩa không?
7. **Kiểm tra trường hợp biên:** tập rỗng, một phản ví dụ, đúng giới hạn và vượt giới hạn.

Cùng một công thức có thể đóng vai trò tiêu chuẩn cho nhiều phần của hệ thống. Hợp đồng mô tả trách nhiệm của thao tác, truy vấn chọn các đối tượng thỏa điều kiện, còn bất biến mô tả trạng thái mà mọi thao tác phải duy trì. Việc giữ rõ miền, lượng từ và trạng thái giúp ba phần đó khớp nhau về ý nghĩa.