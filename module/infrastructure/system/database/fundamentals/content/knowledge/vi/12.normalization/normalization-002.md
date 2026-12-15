# Phụ thuộc hàm và cách xác định từ quy tắc nghiệp vụ

Một cửa hàng bán cùng một cuốn sách cho nhiều khách. Khi xuất báo cáo đơn hàng, tên sản phẩm xuất hiện lặp đi lặp lại ở các dòng. Nếu nhân viên sửa tên sản phẩm ở một dòng nhưng quên những dòng khác, báo cáo có thể xuất hiện **hai tên cho cùng một sản phẩm**. Vì sao lỗi ấy phát sinh và nên tổ chức dữ liệu thế nào để tránh?

Để trả lời, trước hết phải xác định những quy tắc như: **một mã sản phẩm xác định tên hiện tại của sản phẩm**, **một mã đơn xác định khách đặt đơn**, và **một cặp (mã đơn, số dòng) xác định nội dung dòng đơn**. Những quy tắc này được diễn đạt bằng **phụ thuộc hàm (functional dependency, FD)** — nền tảng để nhận diện khóa và chuẩn hóa lược đồ quan hệ.

Bài thuộc chương **Chuẩn hóa dữ liệu** trong mô-đun **DATABASE_FUNDAMENTALS**. Việc suy ra phụ thuộc hàm đúng từ nghiệp vụ sẽ giúp người học phân tách bảng hợp lý, xác định khóa chính/khóa ứng viên, sử dụng khóa ngoại và ràng buộc toàn vẹn, viết SQL tin cậy, tránh bất thường khi chèn/sửa/xóa, đồng thời chuẩn bị dữ liệu nhất quán cho các hệ tác nghiệp và kho phân tích.

## 1. Phụ thuộc hàm là gì?

Cho một lược đồ quan hệ `R` và hai tập thuộc tính `X`, `Y` của `R`. Ký hiệu:

```text
X → Y
```

đọc là “**X xác định Y**”, “**Y phụ thuộc hàm vào X**”. Ý nghĩa: **trong mọi trạng thái dữ liệu hợp lệ của quan hệ, nếu hai hàng có cùng giá trị ở toàn bộ thuộc tính X, chúng phải có cùng giá trị ở toàn bộ thuộc tính Y**.

Viết theo dạng điều kiện:

```text
Với mọi hai hàng hợp lệ t1, t2 trong R:
  nếu t1[X] = t2[X]
  thì t1[Y] = t2[Y].
```

Ví dụ, nếu mỗi `product_id` định danh đúng một sản phẩm và bảng mô tả **tên hiện tại** của sản phẩm:

```text
product_id → product_name
```

Không thể có hai hàng hợp lệ cùng `product_id = 7` mà một hàng ghi tên “Cơ sở dữ liệu căn bản”, hàng kia ghi “Sách lập trình khác”, **nếu cả hai cột đều nhằm phản ánh cùng tên hiện tại**.

### 1.1. X và Y không nhất thiết chỉ là một cột

Một phụ thuộc hàm có thể có **tập thuộc tính** ở mỗi vế:

```text
(order_id, line_no) → (product_id, quantity, unit_price)
```

Nghĩa là cặp mã đơn và số dòng xác định sản phẩm, số lượng và đơn giá **đã chốt trên dòng đó**. Riêng `order_id` không xác định sản phẩm vì một đơn có thể có nhiều dòng; riêng `line_no` không xác định sản phẩm vì nhiều đơn khác nhau đều có dòng số 1.

### 1.2. “X xác định Y” không có nghĩa Y xác định X

Từ:

```text
product_id → product_name
```

**không được tự suy ra**:

```text
product_name → product_id
```

Hai sản phẩm khác nhau hoàn toàn có thể cùng tên hiển thị. Phụ thuộc hàm thường **không đối xứng**.

### 1.3. X không cần là khóa duy nhất của cả bảng

Một đơn có nhiều dòng, nên `order_id` có thể lặp trong bảng dòng đơn. Dù vậy, quy tắc:

```text
order_id → customer_id
```

vẫn đúng trên bảng dòng đơn nếu mọi dòng của một đơn đều mang đúng mã khách đặt đơn. **Một vế trái không phải khóa vẫn có thể xác định một nhóm thuộc tính khác.** Chính những phụ thuộc “không do khóa xác định” này thường làm lộ ra dữ liệu bị lặp cần chuẩn hóa.

## 2. Bộ dữ liệu mẫu: một bảng chứa quá nhiều thông tin

Giả sử trước khi thiết kế chuẩn, hệ thống đang xuất dữ liệu thành một bảng phẳng `order_line_flat`:

| order_id | line_no | ordered_at | customer_id | customer_name | product_id | product_name | quantity | unit_price (VND) |
| ---: | ---: | --- | ---: | --- | ---: | --- | ---: | ---: |
| 1001 | 1 | 10/11/2026 09:00 | 42 | Lan | 7 | CSDL căn bản | 2 | 120.000 |
| 1001 | 2 | 10/11/2026 09:00 | 42 | Lan | 8 | Bài tập SQL | 1 | 95.000 |
| 1002 | 1 | 11/11/2026 14:00 | 77 | Minh | 7 | CSDL căn bản | 1 | 110.000 |
| 1003 | 1 | 12/11/2026 08:30 | 42 | Lan | 7 | CSDL căn bản | 1 | 105.000 |
| 1003 | 2 | 12/11/2026 08:30 | 42 | Lan | 7 | CSDL căn bản | 1 | 105.000 |

Các giá trị ngày, tên, giá chỉ phục vụ minh họa. Theo nghiệp vụ giả định:

- Mỗi đơn có **một** khách đặt và **một** thời điểm đặt.
- Mỗi khách có **một tên hiển thị hiện tại** trong danh mục khách; tên không dùng làm định danh.
- Mỗi sản phẩm có **một tên hiện tại** trong danh mục sản phẩm.
- Mỗi dòng đơn có số dòng duy nhất **trong đơn**, cùng sản phẩm, số lượng và đơn giá tại thời điểm bán.
- Một sản phẩm **có thể xuất hiện nhiều lần trong cùng một đơn** (ví dụ 1003 có hai dòng cùng `product_id = 7`); hệ thống cho phép tách dòng theo mục đích xử lý.
- Giá bán thực tế **có thể khác giữa các đơn** dù cùng `product_id`, nên đơn giá thuộc dòng giao dịch.

Từ **các quy tắc vừa nêu**, ta có:

| Phụ thuộc hàm | Quy tắc nghiệp vụ tạo nên nó |
| --- | --- |
| `order_id → customer_id, ordered_at` | Một đơn được lập cho một khách và có một thời điểm đặt xác định. |
| `customer_id → customer_name` | Một mã khách xác định tên hiện tại của khách trong phạm vi dữ liệu này. |
| `product_id → product_name` | Một mã sản phẩm xác định tên hiện tại trong danh mục. |
| `(order_id, line_no) → product_id, quantity, unit_price` | Số dòng chỉ duy nhất trong một đơn; mỗi dòng có nội dung được xác định. |

Theo tính suy diễn, cặp `(order_id, line_no)` còn xác định gián tiếp `customer_id`, `ordered_at`, `customer_name` và `product_name`. Đó là lý do cả bảng phẳng có thể được định danh bằng cặp này, nhưng **không có nghĩa mọi thuộc tính đều nên được lưu lặp ở từng dòng**.

### 2.1. Những phụ thuộc KHÔNG được phép suy ra

| Phỏng đoán | Vì sao không đúng theo nghiệp vụ |
| --- | --- |
| `order_id → product_id` | Một đơn có nhiều sản phẩm/dòng. |
| `customer_id → order_id` | Một khách có thể đặt nhiều đơn. |
| `customer_name → customer_id` | Hai khách có thể trùng tên; tên còn có thể thay đổi. |
| `product_id → unit_price` | Giá của sản phẩm 7 là 120.000, 110.000 hoặc 105.000 ở các dòng giao dịch khác nhau. |
| `(order_id, product_id) → line_no` | Đơn 1003 có cùng sản phẩm 7 ở hai dòng 1 và 2. |
| `line_no → order_id` | Dòng số 1 xuất hiện ở nhiều đơn. |

Một vài mối quan hệ sai có thể **tình cờ đúng trên bảng dữ liệu nhỏ** nếu chỉ mới có một đơn hoặc mỗi khách mới đặt một lần. Nhưng khi thiết kế, ta phải xét **mọi trường hợp dữ liệu được nghiệp vụ cho phép**, không chỉ những hàng hiện đang tồn tại.

## 3. Phụ thuộc hàm phải xuất phát từ quy tắc nghiệp vụ

Điểm mấu chốt: **quan sát dữ liệu có thể phát hiện trường hợp vi phạm một phụ thuộc hàm, nhưng không chứng minh được phụ thuộc hàm ấy luôn đúng**.

Ví dụ, trong một bản trích có mười khách và mỗi tên đều khác nhau. Truy vấn có thể cho thấy `customer_name` chưa trùng. Điều đó **không đủ** để tuyên bố:

```text
customer_name → customer_id
```

Nếu ngày mai có thêm khách khác tên “Lan”, phụ thuộc ấy bị phá vỡ mà hệ thống không vi phạm quy tắc nào.

### 3.1. Câu hỏi phỏng vấn để khám phá phụ thuộc hàm

| Câu hỏi với người hiểu nghiệp vụ | Cách kiểm chứng |
| --- | --- |
| Hai đơn khác nhau có thể cùng `order_id` không? | Xác định mã có duy nhất toàn hệ thống hay chỉ trong từng chi nhánh. |
| Một `order_id` có thể thuộc hai khách khác nhau không? | Nếu chuyển chủ sở hữu đơn được phép, xác định ý nghĩa “khách hiện tại” và thời gian hiệu lực. |
| Một mã sản phẩm có thể đổi tên không? | Quy định tên hiện tại hay tên được ghi lúc bán. |
| Hai khách khác nhau có thể dùng chung email không? | Không tự coi email là định danh nếu chưa có quy tắc duy nhất rõ. |
| Một đơn có thể lặp cùng `product_id` ở nhiều dòng không? | Kiểm tra xem `(order_id, product_id)` có thật sự đủ làm khóa dòng hay không. |
| `line_no` được sinh toàn hệ thống hay chỉ trong một đơn? | Xác định khóa đơn hay khóa ghép. |
| Giá bán có thay đổi theo ngày, chương trình, số lượng hoặc khách không? | Xác định tập thuộc tính thật sự quyết định giá. |
| Dữ liệu có nhiều tenant, chi nhánh hoặc phiên bản không? | Xác định namespace và thời điểm nằm trong vế trái nếu cần. |

Ví dụ, nếu mã sản phẩm chỉ duy nhất **trong từng cửa hàng**, phụ thuộc phù hợp sẽ là:

```text
(store_id, product_code) → product_name
```

chứ không mặc nhiên là `product_code → product_name` trên dữ liệu gộp của mọi cửa hàng.

### 3.2. Phạm vi thời gian có thể làm thay đổi phụ thuộc

Giả sử hệ thống lưu **lịch sử tên sản phẩm**:

| product_id | valid_from | product_name |
| ---: | --- | --- |
| 7 | 2025-01-01 | CSDL nhập môn |
| 7 | 2026-01-01 | CSDL căn bản |

Trong **bảng lịch sử** này, `product_id → product_name` không đúng, vì cùng mã 7 có hai tên ở hai phiên bản. Nếu thiết kế bảo đảm mỗi sản phẩm có nhiều phiên bản với thời điểm bắt đầu hiệu lực khác nhau, có thể xác định:

```text
(product_id, valid_from) → product_name
```

**Lưu ý:** để biết tên có hiệu lực tại một thời điểm bất kỳ còn cần quy tắc về khoảng hiệu lực, ngày kết thúc và không chồng lấp. FD trên `(product_id, valid_from)` chỉ giúp nhận diện **bản ghi phiên bản**, không tự kiểm tra mọi quy tắc thời gian.

Tương tự, `customer_id → customer_name` có thể đúng trong một **bảng hồ sơ hiện tại**, nhưng không đúng trong bảng ghi lại tất cả lần đổi tên. Một FD phải luôn nêu rõ **quan hệ nào** và **ngữ cảnh thời gian nào** đang xét.

## 4. Xác định phụ thuộc hàm một cách có hệ thống

Để xây dựng tập phụ thuộc hàm `F`, có thể làm theo quy trình sau:

1. **Xác định lược đồ và ý nghĩa từng thuộc tính.** Ví dụ `R(order_id, line_no, ..., unit_price)`.
2. **Làm rõ phạm vi khóa và thời gian.** Mã đơn có toàn cục không? Tên là hiện tại hay lịch sử?
3. **Hỏi quy tắc “nếu biết X thì có tối đa một Y không?”** Xét tất cả trạng thái hợp lệ, không chỉ dữ liệu mẫu.
4. **Tìm phản ví dụ nghiệp vụ.** Có thể có hai hàng cùng X mà Y khác nhau nhưng vẫn hợp lệ không? Nếu có thì bác bỏ FD.
5. **Ghi các FD cơ sở được quy tắc xác nhận**, không chỉ các FD dễ thấy do khóa chính.
6. **Suy ra các FD kéo theo** bằng những quy tắc suy diễn được chứng minh, tránh ghi mọi tổ hợp vào tài liệu.
7. **Kiểm tra khóa ứng viên và điểm lặp thông tin.** Dựa trên bao đóng thuộc tính và những phụ thuộc đã xác nhận.
8. **Chuyển thành ràng buộc/lược đồ và ca kiểm thử.** Xem liệu DBMS có thực thi được giả định hay cần cơ chế bổ sung.

Một mẫu ghi nhận FD hữu ích trong tài liệu thiết kế:

| Trường | Nội dung ví dụ |
| --- | --- |
| Quan hệ | `ProductsCurrent` |
| FD | `product_id → product_name` |
| Ý nghĩa | Một mã sản phẩm có đúng một tên hiện tại tại thời điểm đọc. |
| Căn cứ | Quy tắc một bản ghi hồ sơ hiện tại cho mỗi mã sản phẩm. |
| Phạm vi | Trong cùng một hệ thống danh mục, không chứa các phiên bản lịch sử. |
| Phản ví dụ cần loại trừ | Hai hàng cùng ID nhưng tên hiện tại khác nhau. |
| Ràng buộc hỗ trợ | `PRIMARY KEY(product_id)` trên bảng danh mục hiện tại. |
| Người xác nhận | Chủ sở hữu quy trình quản lý danh mục sản phẩm. |

**Tránh phụ thuộc vào một tên cột:** `customer_id` “trông như ID” không đủ chứng minh duy nhất. Một mã có thể chỉ duy nhất **trong tenant**, hoặc bị tái sử dụng sau khi xóa. Tất cả những điều này phải được hỏi và xác nhận.

## 5. Những loại phụ thuộc cần phân biệt

### 5.1. Phụ thuộc tầm thường và không tầm thường

Một FD `X → Y` là **tầm thường (trivial)** nếu `Y` là tập con của `X`:

```text
(order_id, line_no) → order_id
```

FD này luôn đúng theo định nghĩa: nếu hai hàng bằng nhau về cặp thuộc tính thì chúng chắc chắn bằng nhau về `order_id`.

Một FD **không tầm thường** khi `Y` chứa ít nhất một thuộc tính ngoài `X`:

```text
order_id → customer_id
```

Đây mới là phát biểu cần căn cứ nghiệp vụ.

### 5.2. Phụ thuộc đầy đủ và phụ thuộc bộ phận

Cho FD `X → Y`, nói `Y` **phụ thuộc hàm đầy đủ** vào `X` nếu **không có tập con thực sự nào của X** còn xác định được Y theo tập FD đang xét.

Ví dụ:

```text
(order_id, line_no) → quantity
```

phụ thuộc đầy đủ nếu:

- `order_id` riêng lẻ **không** xác định `quantity`;
- `line_no` riêng lẻ **không** xác định `quantity`.

Ngược lại:

```text
(order_id, line_no) → ordered_at
```

là **phụ thuộc bộ phận (partial dependency)**, vì chỉ `order_id` đã xác định `ordered_at`. Sự phụ thuộc vào **một phần của khóa ghép** này là dấu hiệu quan trọng khi xét chuẩn 2NF.

### 5.3. Phụ thuộc bắc cầu

Nếu:

```text
order_id → customer_id
customer_id → customer_name
```

thì suy ra:

```text
order_id → customer_name
```

qua trung gian `customer_id`. Đây là một phụ thuộc **bắc cầu (transitive dependency)**. Phụ thuộc bắc cầu không tự nó sai; vấn đề là một số dạng bắc cầu giữa thuộc tính khóa và thuộc tính không khóa gây lặp dữ liệu, liên quan đến chuẩn 3NF.

### 5.4. Các thuật ngữ nền tảng

| Thuật ngữ | Ý nghĩa |
| --- | --- |
| **Determinant (vế xác định)** | Tập X bên trái trong `X → Y`. |
| **Thuộc tính không khóa/không nguyên tố (non-prime)** | Thuộc tính không nằm trong **bất kỳ** khóa ứng viên nào. |
| **Siêu khóa (superkey)** | Tập thuộc tính xác định được mọi thuộc tính của quan hệ. |
| **Khóa ứng viên (candidate key)** | Siêu khóa **tối thiểu**: bỏ bất kỳ thuộc tính nào khỏi nó thì không còn là siêu khóa. |
| **Khóa chính (primary key)** | Một khóa ứng viên được chọn để triển khai ràng buộc định danh chính của bảng. |

**Tối thiểu** ở khóa ứng viên không có nghĩa là “ít ký tự nhất” hay “giá trị số nhỏ nhất”, mà là **không thể bỏ bớt một thuộc tính** mà vẫn xác định tất cả các thuộc tính còn lại.

## 6. Suy diễn phụ thuộc hàm: các tiên đề Armstrong

Không cần hỏi nghiệp vụ từng FD có thể suy ra. Từ những FD cơ sở đã xác nhận, ta dùng **các quy tắc suy diễn đúng**.

Ba tiên đề Armstrong:

1. **Phản xạ (reflexivity):** nếu `Y ⊆ X` thì `X → Y`.
2. **Tăng cường (augmentation):** nếu `X → Y` thì `XZ → YZ` với mọi tập thuộc tính `Z`; `XZ` là phép hợp các tập X và Z.
3. **Bắc cầu (transitivity):** nếu `X → Y` và `Y → Z` thì `X → Z`.

Ví dụ:

```text
F1: order_id → customer_id
F2: customer_id → customer_name

Theo bắc cầu:
order_id → customer_name
```

Nếu biết `order_id → ordered_at`, từ tính tăng cường ta cũng có:

```text
(order_id, line_no) → (ordered_at, line_no)
```

Từ ba tiên đề này có thể suy ra các quy tắc thường dùng:

| Quy tắc suy ra | Phát biểu |
| --- | --- |
| **Hợp (union)** | Nếu `X → Y` và `X → Z` thì `X → YZ`. |
| **Tách (decomposition)** | Nếu `X → YZ` thì `X → Y` và `X → Z`. |
| **Giả bắc cầu (pseudotransitivity)** | Nếu `X → Y` và `WY → Z` thì `WX → Z`. |

Ví dụ, từ:

```text
order_id → customer_id
order_id → ordered_at
```

có thể hợp lại:

```text
order_id → (customer_id, ordered_at)
```

**Các tiên đề cho phép suy luận logic từ FD đã biết; chúng không tự tạo ra những giả định nghiệp vụ mới.** Nếu câu “một khách chỉ đặt một đơn” không đúng, không thể dùng suy diễn để kết luận `customer_id → order_id`.

## 7. Bao đóng thuộc tính và cách tìm khóa ứng viên

**Bao đóng (attribute closure)** của tập thuộc tính `X` theo tập FD `F`, ký hiệu `X⁺`, là tập **tất cả thuộc tính có thể được xác định từ X** bằng các FD trong `F`.

Bao đóng là công cụ cụ thể để kiểm tra:

- `X` có xác định một thuộc tính `A` hay không: kiểm tra `A ∈ X⁺`.
- `X` có phải **siêu khóa** không: nếu `X⁺` chứa mọi thuộc tính của quan hệ.
- `X` có phải **khóa ứng viên** không: nếu là siêu khóa và không có tập con thực sự nào còn là siêu khóa.

### 7.1. Lược đồ dùng ký hiệu ngắn

Với bảng phẳng đã nêu, đặt:

| Ký hiệu | Thuộc tính |
| --- | --- |
| `O` | `order_id` |
| `L` | `line_no` |
| `D` | `ordered_at` |
| `C` | `customer_id` |
| `N` | `customer_name` |
| `P` | `product_id` |
| `T` | `product_name` |
| `Q` | `quantity` |
| `U` | `unit_price` |

Lược đồ:

```text
R(O, L, D, C, N, P, T, Q, U)

F = {
  O  → C, D,
  C  → N,
  P  → T,
  OL → P, Q, U
}
```

Trong đó `OL` có nghĩa là tập `{O, L}`, không phải một tên cột ghép trong bảng.

### 7.2. Tính bao đóng của `{O, L}` từng bước

| Bước | Phụ thuộc áp dụng | Bao đóng thu được |
| --- | --- | --- |
| Khởi tạo | Bắt đầu bằng `{O, L}`. | `{O, L}` |
| 1 | `O → C, D` | `{O, L, C, D}` |
| 2 | `C → N` | `{O, L, C, D, N}` |
| 3 | `OL → P, Q, U` | `{O, L, C, D, N, P, Q, U}` |
| 4 | `P → T` | `{O, L, C, D, N, P, Q, U, T}` |

Bao đóng chứa **tất cả chín thuộc tính** của `R`, nên `{O, L}` là **siêu khóa**.

### 7.3. Kiểm tra tính tối thiểu

- `O⁺ = {O, C, D, N}`; không suy ra `L`, `P`, `Q`, `U`... nên `O` không là siêu khóa.
- `L⁺ = {L}`; không có FD nào chỉ dùng L để suy ra thuộc tính khác, nên `L` không là siêu khóa.

Vì bỏ `O` hoặc `L` đều mất tính siêu khóa, `{O, L}` là **khóa ứng viên**.

Trong tập FD giả định này, không có FD nào suy ra `O` hay `L` từ những thuộc tính khác; bởi vậy **mọi siêu khóa đều phải chứa cả O và L**. Do `OL` đã là khóa ứng viên, nó là **khóa ứng viên duy nhất** của lược đồ `R` theo `F` đã cho.

### 7.4. Thuật toán tính bao đóng

```text
function closure(X, F):
    result := tập X
    repeat
        changed := false
        for mỗi phụ thuộc (A → B) trong F:
            if A là tập con của result:
                next := result hợp B
                if next khác result:
                    result := next
                    changed := true
    until changed = false
    return result
```

Thuật toán chỉ thêm thuộc tính vào một tập hữu hạn và dừng khi không còn thêm được. Khi kiểm tra một FD `X → Y`, điều kiện là **mọi thuộc tính Y đều nằm trong `X⁺`**, không phải chỉ cần một thuộc tính.

### 7.5. Siêu khóa không đồng nghĩa với khóa ứng viên

`{O, L, P}` cũng là **siêu khóa** vì đã chứa `{O, L}`. Nhưng **không là khóa ứng viên**: bỏ `P` vẫn còn `{O, L}` và vẫn xác định được mọi thuộc tính.

Đây là lỗi thường gặp khi người thiết kế gọi mọi tổ hợp cột duy nhất là “khóa tối thiểu”. Điều kiện **tối thiểu theo tập con** phải được kiểm tra riêng.

## 8. Từ phụ thuộc hàm đến nhu cầu chuẩn hóa

Vì dữ liệu về khách, sản phẩm và đơn hàng lặp trên mỗi dòng, bảng phẳng dễ mắc các **bất thường (anomalies)**.

### 8.1. Bất thường khi cập nhật

Nếu tên sản phẩm 7 đổi thành “Cơ sở dữ liệu thực hành”, phải sửa tất cả dòng của sản phẩm 7 trong bảng phẳng. Nếu sửa thiếu, cùng `product_id` xuất hiện nhiều tên, vi phạm `product_id → product_name` (giả sử cột phải luôn phản ánh tên hiện tại).

### 8.2. Bất thường khi chèn

Nếu cửa hàng vừa thêm sản phẩm 9 nhưng chưa từng bán, trong một bảng chỉ có dòng đơn sẽ không có nơi tự nhiên để lưu `product_id = 9` và tên sản phẩm mà không dựng một hàng đơn giả hoặc cho phép một loạt giá trị trống.

### 8.3. Bất thường khi xóa

Nếu xóa dòng đơn duy nhất có sản phẩm 8, thông tin danh mục “sản phẩm 8 tên Bài tập SQL” có thể biến mất, dù sản phẩm ấy vẫn còn được bán.

**Vấn đề không phải chỉ vì chữ bị lặp.** Vấn đề là **một sự thật nghiệp vụ được lưu ở nhiều vị trí** hoặc sự tồn tại của thực thể này bị phụ thuộc không cần thiết vào giao dịch khác.

### 8.4. Liên hệ với 1NF, 2NF và 3NF

Trong mô hình giả định, `R` có khóa ứng viên `(O, L)`; các thuộc tính còn lại đều là **non-prime** vì không thuộc khóa ứng viên nào.

| Chuẩn | Ý chính liên quan FD | Dấu hiệu ở bảng phẳng |
| --- | --- | --- |
| **1NF** | Các thuộc tính được biểu diễn bằng giá trị thuộc miền phù hợp ở mỗi hàng, không dùng nhóm lặp kiểu `product1, product2` như cấu trúc quan hệ chuẩn. | Bảng phẳng có thể đã ở 1NF về cách tổ chức cột/hàng, nhưng vẫn lặp thông tin. |
| **2NF** | Ở 1NF và mọi thuộc tính non-prime phải **phụ thuộc đầy đủ** vào mọi khóa ứng viên. | `O → C, D`: các thuộc tính khách và ngày đơn phụ thuộc vào **một phần** khóa `(O, L)`. |
| **3NF** | Với mọi FD không tầm thường `X → A` trong bao đóng FD, hoặc `X` là siêu khóa, hoặc `A` là thuộc tính prime (đối với dạng định nghĩa từng thuộc tính). | `C → N` và `P → T`: các vế xác định `C`, `P` không phải siêu khóa của bảng phẳng; `N`, `T` không phải prime. |
| **BCNF** | Với mọi FD không tầm thường `X → A`, `X` phải là siêu khóa. | Bảng phẳng cũng vi phạm; BCNF chặt hơn 3NF trong một số tình huống. |

Một bảng có khóa chính `(order_id, line_no)` **không tự động đạt 2NF hoặc 3NF**. Khóa định danh đúng là điều kiện quan trọng, nhưng còn phải xem những thuộc tính khác thực sự phụ thuộc vào cái gì.

### 8.5. Tách bảng theo những sự thật được xác định

Một mô hình hợp lý theo các quy tắc trên:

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
  customer_id FK → Customers.customer_id,
  ordered_at
)

OrderItems(
  order_id FK → Orders.order_id,
  line_no,
  product_id FK → Products.product_id,
  quantity,
  unit_price,
  PK(order_id, line_no)
)
```

```mermaid
erDiagram
    CUSTOMERS ||--o{ ORDERS : places
    ORDERS ||--o{ ORDER_ITEMS : has
    PRODUCTS ||--o{ ORDER_ITEMS : appears_in
    CUSTOMERS {
        bigint customer_id PK
        string customer_name
    }
    ORDERS {
        bigint order_id PK
        bigint customer_id FK
        datetime ordered_at
    }
    PRODUCTS {
        bigint product_id PK
        string product_name
    }
    ORDER_ITEMS {
        bigint order_id PK, FK
        int line_no PK
        bigint product_id FK
        int quantity
        decimal unit_price
    }
```

Trong đó:

- `customer_id → customer_name` nằm trong `Customers`.
- `product_id → product_name` nằm trong `Products`.
- `order_id → customer_id, ordered_at` nằm trong `Orders`.
- `(order_id, line_no) → product_id, quantity, unit_price` nằm trong `OrderItems`.

Nhờ khóa ngoại, nhiều đơn vẫn trỏ đến đúng một khách; nhiều dòng có thể dùng cùng sản phẩm. **Giá giao dịch** được giữ tại `OrderItems` thay vì buộc phụ thuộc vào giá hiện tại của `Products`.

Với **các FD cụ thể và giả định một hàng danh mục hiện tại cho mỗi ID** đã nêu, cách tách này cho phép dựng lại bảng phẳng qua các phép nối thích hợp mà không sinh tổ hợp hàng giả ngoài ý định; các FD cơ sở cũng được kiểm tra ngay trong từng bảng tương ứng. Khi thiết kế lược đồ bất kỳ, vẫn cần đánh giá chính thức cả tính **nối không mất mát (lossless join)** và **bảo toàn phụ thuộc (dependency preservation)**, không chỉ “tách ra cho đỡ trùng”.

## 9. Triển khai ràng buộc trong SQL

Ví dụ DDL trên hệ quản trị SQL có hỗ trợ khóa, `FOREIGN KEY` và `CHECK`:

```sql
CREATE TABLE customers (
    customer_id BIGINT PRIMARY KEY,
    customer_name VARCHAR(120) NOT NULL
);

CREATE TABLE products (
    product_id BIGINT PRIMARY KEY,
    product_name VARCHAR(160) NOT NULL
);

CREATE TABLE orders (
    order_id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    ordered_at TIMESTAMP NOT NULL,
    FOREIGN KEY (customer_id) REFERENCES customers(customer_id)
);

CREATE TABLE order_items (
    order_id BIGINT NOT NULL,
    line_no INTEGER NOT NULL CHECK (line_no > 0),
    product_id BIGINT NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price DECIMAL(12, 2) NOT NULL CHECK (unit_price >= 0),
    PRIMARY KEY (order_id, line_no),
    FOREIGN KEY (order_id) REFERENCES orders(order_id),
    FOREIGN KEY (product_id) REFERENCES products(product_id)
);
```

Điều được DBMS bảo vệ trong lược đồ này:

1. `customers.customer_id` chỉ xuất hiện tối đa một lần, từ đó xác định một tên khách hiện tại trong bảng `customers`.
2. `products.product_id` chỉ xuất hiện tối đa một lần, từ đó xác định một tên sản phẩm hiện tại.
3. `orders.order_id` xác định khách và thời điểm đặt của đơn.
4. Cặp `(order_id, line_no)` xác định **một dòng đơn**, còn `product_id` không cần duy nhất trong `order_items`.
5. Khóa ngoại ngăn dòng trỏ tới đơn/sản phẩm không tồn tại và đơn trỏ tới khách không tồn tại.

**Giới hạn quan trọng:** các ràng buộc này chưa bảo đảm mọi sự thật nghiệp vụ, chẳng hạn “giá tại thời điểm đặt phải đúng bảng báo giá theo hợp đồng”, “đơn đã xác nhận phải có ít nhất một dòng”, hoặc “sản phẩm còn được phép bán”. Những điều đó cần quy tắc và cơ chế kiểm tra khác.

### 9.1. Chèn dữ liệu minh họa

```sql
INSERT INTO customers (customer_id, customer_name)
VALUES (42, 'Lan'), (77, 'Minh');

INSERT INTO products (product_id, product_name)
VALUES (7, 'CSDL căn bản'), (8, 'Bài tập SQL');

INSERT INTO orders (order_id, customer_id, ordered_at)
VALUES
    (1001, 42, '2026-11-10 09:00:00'),
    (1002, 77, '2026-11-11 14:00:00'),
    (1003, 42, '2026-11-12 08:30:00');

INSERT INTO order_items
    (order_id, line_no, product_id, quantity, unit_price)
VALUES
    (1001, 1, 7, 2, 120000.00),
    (1001, 2, 8, 1, 95000.00),
    (1002, 1, 7, 1, 110000.00),
    (1003, 1, 7, 1, 105000.00),
    (1003, 2, 7, 1, 105000.00);
```

Việc thêm cùng `product_id = 7` ở hai dòng của đơn 1003 vẫn hợp lệ: khóa dòng là **`(order_id, line_no)`**, không phải `(order_id, product_id)`.

### 9.2. Dựng lại góc nhìn báo cáo

```sql
SELECT
    o.order_id,
    oi.line_no,
    o.ordered_at,
    c.customer_id,
    c.customer_name,
    p.product_id,
    p.product_name,
    oi.quantity,
    oi.unit_price
FROM orders AS o
JOIN customers AS c ON c.customer_id = o.customer_id
JOIN order_items AS oi ON oi.order_id = o.order_id
JOIN products AS p ON p.product_id = oi.product_id
ORDER BY o.order_id, oi.line_no;
```

Đầu ra có **năm dòng** giống những dòng minh họa ở bảng phẳng, nhưng thông tin tên khách và tên sản phẩm được lấy từ **nguồn xác định riêng**, không phải sao chép tên vào mỗi giao dịch.

**Chú ý ý nghĩa thời gian:** truy vấn này hiển thị **tên hiện tại** từ danh mục tại lúc truy vấn. Nếu chứng từ lịch sử phải giữ **tên đúng ở thời điểm bán**, thiết kế cần lưu snapshot hoặc tham chiếu phiên bản tên hợp lệ; không nên mặc định mọi tên hiển thị trong lịch sử phải cập nhật theo danh mục hiện tại.

## 10. Kiểm tra dữ liệu bằng SQL: tìm phản ví dụ, không “chứng minh” FD

Nếu vẫn phải tiếp nhận bảng phẳng `order_line_flat` từ nguồn ngoài, có thể dùng câu SQL để **phát hiện dấu hiệu vi phạm** FD.

Ví dụ tìm mã sản phẩm xuất hiện với **nhiều tên xác định khác nhau**:

```sql
SELECT
    product_id,
    COUNT(DISTINCT product_name) AS distinct_names
FROM order_line_flat
GROUP BY product_id
HAVING COUNT(DISTINCT product_name) > 1;
```

Hoặc tìm mã đơn có **nhiều mã khách khác nhau**:

```sql
SELECT
    order_id,
    COUNT(DISTINCT customer_id) AS distinct_customers
FROM order_line_flat
GROUP BY order_id
HAVING COUNT(DISTINCT customer_id) > 1;
```

`order_line_flat` ở đây là **bảng nhập/staging giả định** có cấu trúc như phần 2; hai câu SQL là mẫu kiểm tra, không chạy trực tiếp trên bốn bảng chuẩn hóa nếu chưa tạo bảng staging.

Nếu truy vấn trả hàng, đó có thể là dấu hiệu:

- Dữ liệu nhập có vi phạm quy tắc.
- Quy tắc FD ban đầu đang thiếu thông tin phạm vi (ví dụ `store_id`).
- Bảng đang chứa nhiều phiên bản theo thời gian, không phải một trạng thái hiện tại.
- Hai cột tưởng cùng ngữ nghĩa thực ra chứa những loại tên/mã khác nhau.

Nếu truy vấn **không trả hàng**, chỉ có thể kết luận **chưa phát hiện phản ví dụ trong tập dữ liệu được kiểm tra**, không chứng minh FD đúng cho mọi trạng thái hợp lệ về sau.

### 10.1. Chú ý NULL khi kiểm tra bằng COUNT(DISTINCT)

Trong SQL thông thường, `COUNT(DISTINCT column)` **bỏ qua `NULL`**. Vì vậy:

| product_id | product_name |
| ---: | --- |
| 7 | CSDL căn bản |
| 7 | NULL |

có thể cho `COUNT(DISTINCT product_name) = 1`; câu kiểm tra sẽ **không** báo ra hai trạng thái khác nhau.

Khi đánh giá FD theo lý thuyết quan hệ, ta thường giả định **thuộc tính có giá trị cụ thể trong miền**; `NULL` của SQL gây thêm vấn đề về ngữ nghĩa so sánh. Nếu tên sản phẩm bắt buộc phải có, hãy đưa `NOT NULL` vào ràng buộc và kiểm tra thêm dữ liệu thiếu:

```sql
SELECT product_id, COUNT(*) AS missing_names
FROM order_line_flat
WHERE product_name IS NULL
GROUP BY product_id;
```

Không nên dùng một kết quả `COUNT(DISTINCT)` làm bằng chứng cuối cùng rằng FD và chất lượng dữ liệu đều đã được bảo đảm.

## 11. Những tình huống phải xác định lại vế trái của FD

### 11.1. Mã chỉ duy nhất trong tenant/chi nhánh

Hai cửa hàng A và B có thể cùng dùng `product_code = 'P001'` cho hai sản phẩm khác nhau. Khi tổng hợp dữ liệu:

```text
product_code → product_name          (có thể SAI)
(store_id, product_code) → product_name   (có thể ĐÚNG)
```

Nếu còn nhiều hệ thống cùng có `store_id` trùng nhau, vế trái có thể phải bổ sung `source_system`. Tập thuộc tính quyết định một sự thật phải phản ánh **phạm vi định danh thực tế**.

### 11.2. Giá phụ thuộc vào nhiều yếu tố

Không nên kết luận `product_id → selling_price` nếu giá thay đổi theo thời gian, loại khách, số lượng, kênh bán hoặc chiến dịch. Có thể cần một bảng giá với **định danh bản ghi/phiên bản và điều kiện áp dụng**, sau đó xác định rõ phụ thuộc trên lược đồ cụ thể.

Ví dụ một dòng đơn vẫn có:

```text
(order_id, line_no) → unit_price
```

vì **đơn giá đã chốt của dòng đơn** được xác định bởi chính dòng giao dịch, dù không có một giá toàn cục cho mỗi sản phẩm.

### 11.3. Đa ngôn ngữ

Nếu một sản phẩm có tên tiếng Việt và tiếng Anh trong bảng dịch:

```text
ProductNames(product_id, locale, localized_name)
(product_id, locale) → localized_name
```

thường phù hợp hơn `product_id → localized_name`, vì cùng sản phẩm có thể có nhiều bản dịch. Nếu bảng chứa lịch sử bản dịch, còn cần định danh phiên bản/thời gian.

### 11.4. Giá trị tập hợp không phải phụ thuộc hàm

Một khách có thể có nhiều số điện thoại; `customer_id` không nhất thiết xác định **một giá trị phone_number duy nhất**. Đó là mối quan hệ một–nhiều, không thể tuyên bố `customer_id → phone_number` trên bảng gồm một hàng cho mỗi số.

Nếu dữ liệu có nhiều thuộc tính đa trị độc lập, những ràng buộc bổ sung có thể thuộc chủ đề **phụ thuộc đa trị (multivalued dependencies)** và chuẩn 4NF. Không nên dùng FD để diễn đạt mọi loại quan hệ một–nhiều.

## 12. Các lỗi suy luận thường gặp

| Lỗi | Vì sao sai? | Cách làm đúng |
| --- | --- | --- |
| “Trong dữ liệu hiện tại mỗi tên chỉ xuất hiện một lần, vậy tên là khóa.” | Dữ liệu mẫu chưa bao phủ mọi trường hợp nghiệp vụ. | Kiểm tra tính duy nhất trong mọi trạng thái hợp lệ. |
| “`X → Y` suy ra `Y → X`.” | FD không đối xứng. | Chỉ suy ra chiều ngược nếu có căn cứ riêng. |
| “Vế trái FD phải là khóa chính.” | Vế trái có thể lặp; `order_id → customer_id` trên dòng đơn là ví dụ. | Phân biệt determinant với siêu khóa. |
| “Thêm thuộc tính vào siêu khóa sẽ tạo khóa ứng viên mới.” | Siêu khóa có thuộc tính dư không tối thiểu. | Kiểm tra bao đóng sau khi bỏ từng thuộc tính. |
| “`product_id` luôn xác định giá bán.” | Giá có thể phụ thuộc giao dịch, thời gian, khách. | Xác định giá hiện tại, giá lịch sử hay giá trên từng dòng. |
| “Một mã duy nhất ở cửa hàng sẽ duy nhất trong cả tập đoàn.” | Thiếu phạm vi cửa hàng/tenant. | Bổ sung namespace vào định danh và FD nếu cần. |
| “Có `PRIMARY KEY` là bảng đã chuẩn hóa.” | Các thuộc tính khác vẫn có thể phụ thuộc bộ phận/bắc cầu. | Xem toàn bộ các FD liên quan. |
| “Chỉ cần tách bảng là luôn nối lại chính xác.” | Một phân rã có thể làm mất thông tin hoặc tạo tổ hợp giả. | Kiểm tra lossless join và bảo toàn phụ thuộc. |
| “`COUNT(DISTINCT)` không báo lỗi nên FD đã được chứng minh.” | Chỉ khảo sát dữ liệu hiện có, có thể bỏ qua `NULL`. | Xác nhận nghiệp vụ, ràng buộc và kiểm tra dữ liệu biên. |
| “Đổi tên sản phẩm thì tất cả chứng từ cũ phải đổi.” | Tên hiện tại và snapshot lịch sử có ngữ nghĩa khác. | Xác định phạm vi thời gian của FD và cơ chế lưu lịch sử. |

## 13. Bài tập vận dụng có hướng dẫn giải

### Bài 1 — Phát biểu FD từ quy tắc

Nghiệp vụ xác nhận “mỗi mã khách hàng định danh đúng một hồ sơ khách hiện tại; mỗi hồ sơ có một ngày sinh được ghi nhận”. Hãy viết FD.

**Đáp án:**

```text
customer_id → birth_date
```

Không suy ra `birth_date → customer_id` vì nhiều khách có thể cùng ngày sinh.

### Bài 2 — Phản ví dụ cho phụ thuộc sai

Quy tắc: một khách có thể đặt nhiều đơn. `customer_id → order_id` có đúng không?

**Đáp án:** Không. Hai hàng cùng `customer_id = 42` có thể có `order_id = 1001` và `order_id = 1003`. Đây là phản ví dụ hợp lệ.

### Bài 3 — Phụ thuộc đầy đủ hay bộ phận?

Với khóa ứng viên `(order_id, line_no)` và FD `order_id → ordered_at`, nhận xét:

```text
(order_id, line_no) → ordered_at
```

là phụ thuộc đầy đủ hay bộ phận?

**Đáp án:** **Bộ phận**, vì chỉ `order_id` (một tập con thực sự của khóa ghép) đã đủ xác định `ordered_at`.

### Bài 4 — Suy diễn bắc cầu

Cho:

```text
order_id → customer_id
customer_id → customer_name
```

Hỏi có thể suy ra `order_id → customer_name` không?

**Đáp án:** Có, theo quy tắc **bắc cầu**. Điều đó đúng khi hai FD cơ sở cùng đúng trong phạm vi quan hệ/trạng thái đang xét.

### Bài 5 — Tìm bao đóng và khóa ứng viên

Cho `R(A, B, C, D, E)` và `F = {A → B, B → C, AD → E}`. Tính `(AD)⁺` và cho biết `AD` có là khóa ứng viên không.

**Giải:**

1. Bắt đầu `{A, D}`.
2. `A → B`: thêm B.
3. `B → C`: thêm C.
4. `AD → E`: thêm E.
5. Kết quả `(AD)⁺ = {A, B, C, D, E}`, nên `AD` là siêu khóa.
6. `A⁺ = {A, B, C}`; `D⁺ = {D}`, nên bỏ A hoặc D đều không còn siêu khóa. **`AD` là khóa ứng viên**.

### Bài 6 — Siêu khóa có dư thuộc tính

Với `R` và `F` ở bài 5, `ABD` có phải khóa ứng viên không?

**Đáp án:** Không. `ABD` là siêu khóa do chứa `AD`, nhưng không tối thiểu vì bỏ B vẫn còn `AD` là siêu khóa.

### Bài 7 — Kiểm chứng từ dữ liệu

Một bảng nhập chỉ có ba dòng sản phẩm và mỗi `product_name` khác nhau. Có thể kết luận `product_name → product_id` không?

**Đáp án:** Không. Điều đó có thể tình cờ đúng trong mẫu nhỏ. Phải xác nhận quy tắc nghiệp vụ liệu hai sản phẩm được phép trùng tên không, phạm vi duy nhất ở đâu và tên có đổi được không.

### Bài 8 — Tìm vi phạm phụ thuộc hàm

Nếu nhận hai dòng:

```text
product_id | product_name
7          | CSDL căn bản
7          | Học máy nhập môn
```

và cả hai đều là **tên hiện tại** trong cùng danh mục, FD nào bị vi phạm?

**Đáp án:** `product_id → product_name`. Cần điều tra nhập liệu, đồng bộ hoặc phạm vi định danh; không tự xóa một dòng nếu chúng thực ra thuộc hai cửa hàng/phiên bản khác nhau.

### Bài 9 — Vì sao giá không thuộc bảng sản phẩm?

Sản phẩm 7 bán với giá 120.000 ở đơn 1001 và 110.000 ở đơn 1002. Có thể lưu một cột `Products.selling_price` rồi dùng tính lại mọi đơn cũ không?

**Đáp án:** Không, nếu mục tiêu là giữ giá đã chốt từng giao dịch. `product_id → unit_price` không đúng trên tập dòng đơn. Cần giữ `unit_price` ở `OrderItems` hoặc tham chiếu bản ghi giá/phiên bản phù hợp để bảo toàn lịch sử.

### Bài 10 — Đề xuất tách bảng

Bảng `R(order_id, line_no, customer_id, customer_name, product_id, product_name, quantity)` có các FD:

```text
order_id → customer_id
customer_id → customer_name
product_id → product_name
(order_id, line_no) → product_id, quantity
```

Hãy đề xuất các bảng để giảm lặp thông tin.

**Gợi ý đáp án:** `Customers(customer_id, customer_name)`, `Products(product_id, product_name)`, `Orders(order_id, customer_id)` và `OrderItems(order_id, line_no, product_id, quantity)`. Đặt PK phù hợp và FK từ đơn tới khách, từ dòng tới đơn và sản phẩm.

### Bài 11 — Nhận diện phạm vi khóa

Một chuỗi cửa hàng có `product_code = 'X5'` tại cửa hàng 1 và 2 nhưng là hai sản phẩm khác nhau. FD nào hợp lý hơn trên dữ liệu gộp?

**Đáp án:** Nếu bộ `(store_id, product_code)` định danh đúng một sản phẩm trong chuỗi, dùng `(store_id, product_code) → product_name`. `product_code → product_name` không được bảo đảm khi thiếu phạm vi cửa hàng.

### Bài 12 — FD và tên sản phẩm theo ngôn ngữ

Một bảng lưu hai hàng cho cùng `product_id = 7`: tên tiếng Việt và tên tiếng Anh. Hãy đề xuất vế trái để xác định tên bản dịch.

**Đáp án:** Thêm `locale` hoặc mã ngôn ngữ, chẳng hạn `(product_id, locale) → localized_name`, với điều kiện mỗi sản phẩm có tối đa một tên hiện hành cho từng locale.

### Bài 13 — Nhận diện chỗ chưa đủ thông tin

Đề bài chỉ nói: “Mỗi nhân viên có một chức danh, chức danh có thể đổi khi thăng chức.” Hỏi `employee_id → job_title` có đúng không?

**Đáp án:** **Cần biết bảng lưu dữ liệu hiện tại hay lịch sử.** Trong bảng nhân viên hiện tại, nếu chỉ lưu một chức danh hiện tại cho mỗi ID thì FD có thể đúng. Trong bảng lịch sử chức danh có nhiều hàng theo thời gian, `employee_id` một mình không xác định `job_title`; cần thêm định danh phiên bản/hiệu lực theo quy tắc thực tế.

## Ghi nhớ

**Phụ thuộc hàm `X → Y` là một cam kết về mọi trạng thái dữ liệu hợp lệ: cùng X phải có cùng Y.** Cam kết này được xác định từ **quy tắc nghiệp vụ, phạm vi định danh và thời gian hiệu lực**, không phải từ sự trùng hợp trong một bản dữ liệu mẫu. Một phụ thuộc hàm không tự có chiều ngược, và vế trái của nó không nhất thiết là khóa chính.

Hãy dùng **các tiên đề Armstrong** và **bao đóng thuộc tính** để suy luận FD và tìm khóa ứng viên; dùng những phụ thuộc bộ phận/bắc cầu để nhận diện nguy cơ lặp thông tin và bất thường cập nhật. Khi chuẩn hóa thành các bảng có PK, FK và ràng buộc thích hợp, luôn kiểm tra **ý nghĩa dữ liệu lịch sử, tính nối không mất mát và khả năng bảo toàn phụ thuộc**. Thiết kế tốt bắt đầu bằng câu hỏi: **“Theo nghiệp vụ, biết chính xác những thuộc tính nào thì ta xác định được sự thật nào?”**
