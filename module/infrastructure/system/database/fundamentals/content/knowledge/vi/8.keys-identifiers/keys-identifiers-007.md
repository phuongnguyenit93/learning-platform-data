# Tính ổn định, kích thước và khả năng thay đổi của khóa

Một cửa hàng dùng địa chỉ email để định danh khách hàng. Ban đầu cách làm này có vẻ hợp lý: email dễ đọc, thường không trùng giữa các tài khoản và có sẵn khi đăng ký. Nhưng một ngày khách yêu cầu đổi email, trong khi địa chỉ cũ đã được ghi vào đơn hàng, lịch sử thanh toán, bảng hỗ trợ và sự kiện gửi sang hệ thống khác. Việc đổi một thông tin liên hệ bỗng trở thành bài toán cập nhật nhiều nơi.

Tình huống đó đặt ra ba câu hỏi quan trọng khi chọn **khóa (key)** trong cơ sở dữ liệu quan hệ:

1. **Tính ổn định:** khóa có giữ nguyên trong suốt vòng đời của đối tượng, hay nghiệp vụ có thể yêu cầu thay đổi?
2. **Kích thước:** khóa chiếm bao nhiêu dung lượng trong bảng, khóa ngoại và chỉ mục, và ảnh hưởng gì đến cách truy vấn?
3. **Khả năng thay đổi:** khi cần sửa khóa, đổi chính sách định danh hoặc chuyển từ một kiểu khóa sang kiểu khác, hệ thống phải bảo vệ quan hệ dữ liệu như thế nào?

Bài học thuộc chương **Khóa và định danh**, trong nền tảng về hệ quản trị cơ sở dữ liệu, bảng, quan hệ, ràng buộc toàn vẹn và SQL. Mục tiêu không phải chọn ra một loại khóa luôn tốt nhất, mà là biết **đánh giá rủi ro thay đổi và chi phí vận hành trước khi khóa trở thành điểm nối của toàn hệ thống**.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt **khóa ứng viên**, **khóa chính**, **khóa ngoại**, **khóa tự nhiên**, **khóa thay thế** và **khóa kết hợp**.
- Đánh giá khóa theo **duy nhất, ổn định, kích thước, phạm vi định danh và khả năng phát sinh**.
- Giải thích tại sao email, số điện thoại, mã sản phẩm hoặc mã nhân viên có thể chưa phù hợp làm khóa chính dù hiện tại là duy nhất.
- So sánh `BIGINT`, UUID và khóa văn bản trong những tình huống có quy mô và cách sinh định danh khác nhau.
- Phân tích tác động của việc đổi khóa lên khóa ngoại, chỉ mục, giao dịch, API, cache và hệ thống tích hợp.
- Thiết kế một cách chuyển đổi khóa có kiểm soát, bảo toàn tính toàn vẹn tham chiếu khi đang có dữ liệu.

## 2. Khóa trong mô hình quan hệ là gì?

Trong mô hình quan hệ, khóa giúp **phân biệt các bộ (tuple)** và **thiết lập quan hệ** giữa dữ liệu. Trong SQL, khóa thường được hiện thực bằng cột hoặc nhóm cột có ràng buộc tương ứng.

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| **Khóa ứng viên** (*candidate key*) | Tập thuộc tính **tối thiểu** có thể xác định duy nhất một hàng theo quy tắc nghiệp vụ. | `customer_id` hoặc `account_code` nếu đều duy nhất và đủ điều kiện. |
| **Khóa chính** (*primary key, PK*) | Khóa được chọn làm định danh chính của các hàng trong bảng. | `customers.customer_id`. |
| **Khóa thay thế** (*alternate key*) | Khóa ứng viên không được chọn làm khóa chính. | `customers.account_code` khi `customer_id` là PK. |
| **Khóa ngoại** (*foreign key, FK*) | Cột hoặc nhóm cột tham chiếu tới khóa hợp lệ của một bảng khác hoặc cùng bảng. | `orders.customer_id` trỏ tới `customers.customer_id`. |
| **Khóa tự nhiên** (*natural key*) | Được hình thành từ thuộc tính mang ý nghĩa nghiệp vụ. | Mã khách hàng do tổ chức cấp, mã sản phẩm `sku`. |
| **Khóa thay thế nhân tạo** (*surrogate key*) | Định danh được tạo chủ yếu để nhận diện bản ghi, không mang ý nghĩa nghiệp vụ. | Số ID từ sequence/identity, UUID. |
| **Khóa kết hợp** (*composite key*) | Khóa gồm từ hai thuộc tính trở lên. | `(order_id, line_no)` của dòng đơn hàng. |

**Khóa ứng viên phải tối thiểu:** nếu `customer_id` tự nó đã duy nhất, nhóm `(customer_id, email)` tuy cũng duy nhất nhưng **không phải khóa ứng viên tối thiểu** nếu thêm `email` không cần thiết để phân biệt hàng.

Trong SQL, `PRIMARY KEY` đồng thời yêu cầu duy nhất và các thành phần của khóa không được `NULL`. `UNIQUE` cũng giúp thực thi tính duy nhất, nhưng quy tắc với `NULL` có thể khác theo DBMS; một ràng buộc `UNIQUE` trên cột cho phép `NULL` không nên tự động được coi là một khóa ứng viên đáp ứng mọi điều kiện lý thuyết. Hãy xác định rõ miền, điều kiện `NOT NULL` và ngữ nghĩa so sánh khi đánh giá.

### Ví dụ: khóa chính ổn định, khóa nghiệp vụ vẫn được bảo vệ

```sql
CREATE TABLE customers (
    customer_id BIGINT PRIMARY KEY,
    account_code VARCHAR(30) NOT NULL UNIQUE,
    email VARCHAR(254) NOT NULL,
    full_name VARCHAR(150) NOT NULL
);

CREATE TABLE orders (
    order_id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    placed_at TIMESTAMP NOT NULL,
    FOREIGN KEY (customer_id)
        REFERENCES customers(customer_id)
);
```

Các mã `customer_id` và `order_id` trong ví dụ này được **ứng dụng hoặc cơ chế sinh ID của DBMS cấp trước khi chèn**; đoạn `CREATE TABLE` chưa cấu hình cách tự sinh. Cú pháp `IDENTITY`, `AUTO_INCREMENT`, sequence và kiểu dấu thời gian phụ thuộc DBMS.

Ở đây:

- `customer_id` là **khóa chính kỹ thuật**.
- `account_code` là **định danh nghiệp vụ** được bảo vệ bằng `UNIQUE`.
- `email` là **thông tin liên hệ**; hệ thống có thể đổi, cho phép nhiều tài khoản dùng chung hoặc yêu cầu duy nhất tùy nghiệp vụ. Không tự suy đoán email luôn duy nhất.
- `orders.customer_id` liên kết đơn hàng với khách mà **không phụ thuộc vào việc tên hoặc email thay đổi**.

Nguyên tắc cốt lõi: **khóa chính có thể là định danh kỹ thuật ổn định, trong khi những mã nghiệp vụ quan trọng vẫn được ràng buộc duy nhất khi cần**. Chọn surrogate key không có nghĩa bỏ kiểm tra trùng các thuộc tính nghiệp vụ.

## 3. Tiêu chí thứ nhất: tính ổn định của khóa

### 3.1. Ổn định là “ít phải đổi trong vòng đời bản ghi”

Một khóa ổn định là khóa vẫn giữ giá trị trong quá trình đối tượng được tạo, cập nhật, đổi trạng thái và sử dụng ở các hệ thống khác. Không có nghĩa là khóa được “đóng băng” tuyệt đối: ngay cả định danh kỹ thuật cũng có thể phải thay khi hợp nhất cơ sở dữ liệu hoặc chuyển đổi kiến trúc. Nhưng **khóa càng ít đổi, những nơi tham chiếu càng ít phải sửa**.

| Ứng viên làm khóa | Có thể thay đổi vì sao? | Đánh giá tính ổn định |
|---|---|---|
| Email cá nhân | Người dùng đổi email, mất quyền kiểm soát địa chỉ, chính sách tài khoản thay đổi. | Thường kém phù hợp làm PK lâu dài. |
| Số điện thoại | Đổi số, chuyển chủ thuê bao, có nhiều số liên hệ. | Thường kém ổn định và có vấn đề chuẩn hóa quốc gia. |
| Mã nhân viên do công ty cấp | Có thể đổi khi chuyển đơn vị, hợp nhất HR hoặc thay hệ thống cấp mã. | Cần xác minh quy tắc quản trị mã. |
| Mã SKU | Có thể đổi khi điều chỉnh hệ thống hàng hóa, nhà cung cấp hoặc cách phân loại. | Có giá trị nghiệp vụ nhưng không đương nhiên bất biến. |
| `BIGINT` sinh bởi hệ thống | Nếu không gắn ngữ nghĩa, có thể giữ cố định theo bản ghi. | Thường là lựa chọn ổn định trong phạm vi phát sinh ID. |
| UUID được sinh và lưu cố định | Được tạo lúc ghi nhận, không phụ thuộc thuộc tính nghiệp vụ. | Thường ổn định; vẫn phải quản lý trùng và quy tắc phát sinh. |
| `(order_id, line_no)` | Số dòng có thể đổi nếu hệ thống đánh số lại khi sắp xếp. | Ổn định **nếu** `line_no` là định danh dòng bất biến, không phải vị trí hiển thị. |

**Tính duy nhất ở thời điểm hiện tại khác với tính ổn định theo thời gian.** Một cột `email` có `UNIQUE` và không trùng hôm nay vẫn có thể cần sửa ngày mai. Không nên chọn khóa chính chỉ vì “đã có sẵn và đang duy nhất”.

### 3.2. Điều gì xảy ra nếu dùng email làm khóa chính?

Giả sử thiết kế ban đầu là:

```text
customers
  email (PK)
  full_name

orders
  order_id (PK)
  customer_email (FK -> customers.email)
```

Khi khách đổi email, các bản ghi đơn hàng tham chiếu email cũ phải tiếp tục hợp lệ. Có ít nhất hai cách xử lý kỹ thuật:

- **Cập nhật khóa chính và các khóa ngoại** theo một quy trình đồng bộ, có thể dùng `ON UPDATE CASCADE` nếu DBMS và ràng buộc hỗ trợ.
- **Không dùng email làm khóa chính**; lưu `customer_id` cố định và cập nhật riêng cột `email`.

Cách thứ nhất có thể hợp lệ trong phạm vi một DBMS, nhưng khi email còn nằm trong **cache, URL, file xuất, thông điệp sự kiện, bảng lịch sử hoặc dịch vụ ngoài**, hành động cascade của khóa ngoại không tự sửa những nơi này. Phải xét cả phạm vi ngoài DBMS.

Cách thứ hai tách **danh tính khách** khỏi **thuộc tính liên hệ có thể đổi**, nên thường dễ quản lý hơn nếu hệ thống còn phát triển.

### 3.3. Khóa nên tránh mang ngữ nghĩa thay đổi theo nghiệp vụ

Một thiết kế như `order_id = 'HN-2026-000145'` dễ đọc, nhưng sẽ khó xử lý nếu đơn chuyển vùng, quy ước mã năm thay đổi hoặc tổ chức sát nhập chi nhánh. Không nhất thiết phải bỏ mã như vậy; có thể lưu thành **`order_number` hiển thị** và giữ `order_id` nội bộ ổn định.

```text
order_id      = 501245   (định danh kỹ thuật)
order_number  = HN-2026-000145  (mã hiển thị theo nghiệp vụ)
```

Khi sử dụng định danh kỹ thuật, hệ thống vẫn cần cơ chế bảo đảm `order_number` duy nhất trong phạm vi xác định (toàn hệ thống hay từng chi nhánh), nếu đó là yêu cầu nghiệp vụ.

### 3.4. Ổn định và lịch sử không phải một vấn đề

Nếu email thay đổi, một số màn hình cần hiển thị **email hiện tại** của khách; một số chứng từ có thể cần giữ **địa chỉ email đã dùng tại lúc đặt hàng**. Vì vậy có thể cần đồng thời:

- `orders.customer_id`: tham chiếu khách ổn định.
- `orders.contact_email_at_order`: ảnh chụp thông tin liên hệ tại thời điểm đặt.

Không nên dùng địa chỉ email lịch sử làm khóa liên kết chính; cũng không nên mặc định chỉ cần khóa ngoại là đủ cho yêu cầu lưu lịch sử. **Định danh và dữ liệu snapshot phục vụ hai mục đích khác nhau.**

## 4. Tiêu chí thứ hai: kích thước khóa

### 4.1. Kích thước ảnh hưởng ở đâu?

Khóa thường xuất hiện nhiều lần: một lần trong bảng cha, nhiều lần trong **khóa ngoại**, đồng thời tham gia **chỉ mục**, thao tác `JOIN`, ghi log và truyền dữ liệu giữa ứng dụng với DBMS.

Giả sử có một triệu đơn hàng của một trăm nghìn khách. Nếu `orders` dùng khóa ngoại là một email dài khoảng 40 byte thay vì `BIGINT` tám byte, chỉ riêng phần giá trị khóa ngoại trong các dòng đơn đã có thể tăng đáng kể. Chỉ mục và các cấu trúc nội bộ cũng có chi phí liên quan.

Tuy nhiên, **không thể lấy độ dài khóa nhân số dòng để suy ra chính xác dung lượng đĩa**. Dữ liệu thực tế còn chịu ảnh hưởng của encoding, NULL bitmap, độ dài bản ghi, cấu trúc trang, nén, fill factor, chỉ mục và cách lưu khóa của DBMS.

### 4.2. So sánh một số kiểu khóa phổ biến

| Kiểu khóa | Kích thước biểu diễn điển hình | Điểm mạnh | Đánh đổi |
|---|---|---|---|
| `INTEGER` có dấu 32 bit | 4 byte | Gọn; phổ biến; tương thích nhiều công cụ. | Phạm vi dương bị giới hạn, cần dự báo mức tăng trưởng. |
| `BIGINT` có dấu 64 bit | 8 byte | Gọn so với nhiều khóa chuỗi; miền giá trị lớn. | Nếu sinh tập trung có thể cần cấp phát/điều phối; ID tuần tự có thể bị đoán. |
| UUID ở dạng nhị phân 128 bit | 16 byte dữ liệu định danh | Có thể sinh phân tán; xác suất trùng rất nhỏ với chiến lược phù hợp. | Thường lớn hơn `BIGINT`; thứ tự sinh ảnh hưởng chỉ mục. |
| UUID ở dạng chuỗi chuẩn `xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx` | 36 ký tự hiển thị | Dễ đọc/chia sẻ với API và log. | Lưu dạng văn bản có thể tốn nhiều hơn dạng nhị phân, tùy DBMS và charset. |
| `VARCHAR` chứa email/SKU | Độ dài thay đổi | Mang ngữ nghĩa nghiệp vụ, dễ đọc. | Có thể dài, đổi và phụ thuộc collation/chuẩn hóa. |
| Khóa kết hợp gồm nhiều cột | Tổng chi phí thành phần cộng overhead | Có thể phản ánh quan hệ hoặc phạm vi duy nhất tự nhiên. | Khóa ngoại và điều kiện `JOIN` phải mang nhiều cột; thứ tự cột ảnh hưởng chỉ mục. |

Các con số trong bảng là **kích thước biểu diễn kiểu dữ liệu thông dụng**, không phải số byte chính xác của mỗi bản ghi trong mọi DBMS. Chẳng hạn, cột UUID chuyên dụng có thể lưu dữ liệu định danh gọn hơn chuỗi `CHAR(36)`. Ngay cả `CHAR(36)` cũng có cách chiếm dung lượng thay đổi theo cơ chế lưu, encoding và DBMS.

### 4.3. Minh họa tác động theo quy mô

Giả sử một khóa tham chiếu được lưu **10 triệu lần**, và so sánh hai biểu diễn có phần dữ liệu thô lần lượt **8 byte** và **16 byte**:

```text
BIGINT:   10.000.000 ×  8 byte ≈  80 MB dữ liệu khóa thô
UUID:     10.000.000 × 16 byte ≈ 160 MB dữ liệu khóa thô
Chênh:                            ≈  80 MB dữ liệu khóa thô
```

Tính toán này dùng MB theo hệ thập phân và **chưa tính** tiêu đề hàng, trang, chỉ mục, nén, bộ đệm, nhật ký hoặc khóa được lặp lại trong các cấu trúc của DBMS. Tác động thực tế cần đo bằng công cụ dung lượng và kế hoạch truy vấn của hệ đang dùng.

Có thể một sự khác biệt nhỏ trên một triệu hàng trở thành đáng kể trên hàng tỷ hàng, nhất là khi khóa xuất hiện trong nhiều bảng con hoặc chỉ mục. Ngược lại, với bảng nhỏ, **tính ổn định, tính đúng và đơn giản vận hành** thường đáng ưu tiên hơn tiết kiệm vài byte.

### 4.4. Khóa và cơ chế chỉ mục

Nhiều DBMS dùng **B-tree/B+tree** cho khóa chính hoặc chỉ mục thông thường. Kích thước khóa có thể ảnh hưởng số mục vừa trong một trang và lượng dữ liệu cần đọc để duyệt chỉ mục.

Cần phân biệt triển khai:

- Trong một số engine, ví dụ **InnoDB**, khóa chính xác định cách tổ chức chỉ mục cụm (*clustered index*) và giá trị khóa chính còn xuất hiện trong các mục chỉ mục phụ. Khóa chính dài có thể làm các chỉ mục phụ lớn hơn.
- Trong các engine khác, ví dụ những bảng heap thông dụng của PostgreSQL, mục chỉ mục phụ không mặc định sao chép khóa chính theo cùng cơ chế đó; chi phí và cách lưu phải đánh giá theo sản phẩm.
- Thêm chỉ mục để tra cứu `email` hoặc `sku` vẫn có thể cần thiết dù chúng không phải khóa chính.

**Không có định luật “khóa ngắn luôn cho truy vấn nhanh hơn”.** Khóa ngắn là một yếu tố thuận lợi về lưu trữ, nhưng hiệu năng còn phụ thuộc phân bố giá trị, loại chỉ mục, truy vấn, tần suất ghi, cache và cách DBMS tổ chức dữ liệu.

## 5. Sinh khóa: tuần tự, ngẫu nhiên hay theo thời gian?

### 5.1. Số nguyên tự tăng

Một cách phổ biến là dùng `IDENTITY`, `AUTO_INCREMENT`, sequence hoặc cơ chế tương đương của DBMS để cấp ID.

Ưu điểm:

- Kiểu `INTEGER`/`BIGINT` gọn và dễ dùng làm khóa ngoại.
- ID tăng dần thường thân thiện với một số cách chèn vào chỉ mục theo thứ tự.
- Đơn giản với ứng dụng có một nguồn phát ID hoặc cơ chế DBMS đã quản lý việc cấp phát.

Giới hạn và lưu ý:

- ID sinh tự tăng **không phải số thứ tự liên tục không có lỗ hổng**: rollback, hủy giao dịch, cache sequence hoặc lỗi cấp phát đều có thể làm thiếu số.
- Không nên dùng ID tự tăng làm **số thứ tự hóa đơn hợp lệ về pháp lý** nếu nghiệp vụ đòi hỏi một quy trình cấp và kiểm soát số riêng.
- Khi nhiều nút độc lập cùng sinh ID, cần cách phân vùng dải số, dịch vụ cấp ID hoặc cơ chế khác để tránh trùng.
- ID tăng dần có thể tiết lộ thứ tự hoặc quy mô tương đối nếu đưa ra công khai; **không phải cơ chế xác thực/phân quyền**.

Với `BIGINT` có dấu 64 bit, giá trị dương tối đa theo biểu diễn thông thường là `9.223.372.036.854.775.807`. Dù rất lớn, đó vẫn là **miền hữu hạn** và cần quản lý khi hệ thống có chiến lược cấp phát đặc biệt.

### 5.2. UUID v4 và UUID có xu hướng sắp xếp theo thời gian

**UUID** là định danh 128 bit được dùng rộng rãi để sinh mã ở nhiều tiến trình mà không cần cấp số tuần tự tập trung, nếu tuân thủ thuật toán phù hợp.

- **UUID v4** chủ yếu dựa trên bit ngẫu nhiên. Xác suất trùng rất nhỏ khi nguồn ngẫu nhiên đủ tốt, nhưng không phải **bảo đảm toán học rằng không bao giờ trùng**. Vẫn cần ràng buộc `PRIMARY KEY`/`UNIQUE` để xử lý trùng nếu xảy ra.
- **UUID v7** kết hợp thành phần thời gian với các bit còn lại, được thiết kế để giúp giá trị có xu hướng sắp xếp theo thời gian. Việc tạo ra thứ tự tăng hoàn toàn khi sinh đồng thời hoặc đồng hồ thay đổi còn phụ thuộc cách triển khai. Khi dùng cho B-tree, đặc điểm thứ tự có thể hữu ích so với khóa v4 ngẫu nhiên.
- Các định dạng như ULID cũng có thể cung cấp định danh sắp xếp được, nhưng **không đồng nghĩa** UUID và phải kiểm tra khả năng lưu, so sánh, thư viện và quy tắc sinh ở hệ thống mục tiêu.

Chỉ sử dụng UUID v7 hoặc định dạng tương tự khi DBMS, trình điều khiển và thư viện có hỗ trợ đủ tốt. Trường thời gian trong định danh có thể tiết lộ một phần thông tin về thời điểm tạo; UUID nói chung **không thay thế token bí mật và không cấp quyền truy cập**.

### 5.3. Thứ tự chèn và phân mảnh chỉ mục

Khi chèn vào B-tree:

- Khóa **tăng dần** thường dồn lần ghi vào khu vực gần cuối cấu trúc, có thể thuận lợi cho locality và cache trong một số khối lượng công việc.
- Khóa **ngẫu nhiên** có thể làm ghi phân tán trên nhiều trang, tăng áp lực I/O, page split hoặc cache miss trong những cấu hình nhất định.
- Nhưng khóa tăng dần ở tải ghi song song rất cao cũng có thể tạo **điểm nóng cạnh tranh** ở cuối chỉ mục. Cách DBMS phân phối ghi và loại chỉ mục quyết định hệ quả thực tế.

Không nên khẳng định UUID v4 luôn chậm hoặc ID tăng dần luôn nhanh. Cần đo **tốc độ INSERT, kích thước index, mức tranh chấp, độ trễ p95/p99 và chi phí bảo trì** trên khối lượng công việc thật.

## 6. Tiêu chí thứ ba: khả năng thay đổi của khóa

### 6.1. Khóa chính có thể đổi, nhưng chi phí không chỉ nằm ở một hàng

Trong SQL, khóa chính là giá trị được lưu và về nguyên tắc có thể được cập nhật nếu ràng buộc, quyền và DBMS cho phép. Tuy nhiên, **cập nhật một khóa đã được tham chiếu** có thể tác động:

1. **Khóa ngoại:** bảng con đang lưu giá trị cũ.
2. **Ràng buộc và chỉ mục:** DBMS phải kiểm tra tính duy nhất và cập nhật cấu trúc truy cập liên quan.
3. **Giao dịch:** các thao tác cập nhật nhiều hàng cần được điều phối; có thể gây khóa chờ, xung đột hoặc ghi lượng lớn.
4. **API và URL:** mã đối tượng được đưa cho client có thể trở thành định danh lâu dài trong bookmark hoặc tích hợp.
5. **Cache và hàng đợi sự kiện:** khóa cũ có thể nằm trong khóa cache, thông điệp chưa xử lý, retry hoặc audit log.
6. **Kho báo cáo và các bản sao dữ liệu:** dữ liệu đồng bộ có thể đến muộn; hai hệ thống có thể tạm thời dùng khóa khác nhau.

Vì vậy, một khóa tốt thường được chọn sao cho **những thay đổi nghiệp vụ thường ngày không kéo theo thay đổi quan hệ định danh**.

### 6.2. `ON UPDATE CASCADE` có giải quyết toàn bộ không?

Xét ví dụ dùng mã nghiệp vụ làm khóa:

```sql
CREATE TABLE products_by_sku (
    sku VARCHAR(40) PRIMARY KEY,
    name VARCHAR(150) NOT NULL
);

CREATE TABLE order_items_by_sku (
    order_id BIGINT NOT NULL,
    line_no INTEGER NOT NULL,
    sku VARCHAR(40) NOT NULL,
    PRIMARY KEY (order_id, line_no),
    FOREIGN KEY (sku)
        REFERENCES products_by_sku(sku)
        ON UPDATE CASCADE
);
```

Nếu DBMS hỗ trợ `ON UPDATE CASCADE` với ràng buộc đó, khi `products_by_sku.sku` được thay đổi trong giao dịch, DBMS sẽ cập nhật các giá trị khóa ngoại liên quan theo chính sách cascade. Cơ chế này giúp **bảo vệ toàn vẹn tham chiếu trong phạm vi DBMS**.

Tuy nhiên, vẫn có đánh đổi:

- Có thể phải cập nhật **nhiều hàng con**, làm tăng lượng ghi và thời gian giao dịch.
- Khóa bị thay đổi có thể xuất hiện trong chỉ mục và các bảng khác.
- Cascading update **không tự sửa ID nằm trong dữ liệu của dịch vụ khác, cache hay file xuất**.
- Ràng buộc có thể không tồn tại hoặc không hỗ trợ như mong muốn trong cơ sở dữ liệu phi quan hệ hoặc một số cấu hình phân tán.

Với SKU có thể thay đổi, một phương án thường dễ quản lý hơn là dùng `product_id` cố định làm khóa chính và duy trì `sku` thành thuộc tính nghiệp vụ có ràng buộc duy nhất nếu cần.

### 6.3. Khi phải thay khóa, cần kế hoạch chuyển đổi

Một nhu cầu điển hình là **chuyển từ email làm khóa chính sang `customer_id` kỹ thuật** mà không mất lịch sử đơn hàng.

Giả định hệ thống cũ có:

```text
customers(email PK, full_name, ...)
orders(order_id PK, customer_email FK -> customers.email, ...)
```

Mô hình đích:

```text
customers(customer_id PK, email UNIQUE, full_name, ...)
orders(order_id PK, customer_id FK -> customers.customer_id, ...)
```

Lộ trình mức khái niệm thường là:

1. **Khảo sát phụ thuộc:** liệt kê mọi khóa ngoại, truy vấn, API, cache, sự kiện và hệ thống tích hợp đang dùng `email` làm định danh; xác định bộ giá trị trùng/không hợp lệ.
2. **Mở rộng lược đồ:** thêm cột `customer_id` ở bảng cha, tạo ID duy nhất; thêm `customer_id` ở bảng con và các chỉ mục phục vụ chuyển đổi, vẫn giữ cột cũ.
3. **Điền dữ liệu cũ (backfill):** ánh xạ từng `orders.customer_email` sang đúng `customers.customer_id`; xử lý email sai, khách bị xóa hoặc trường hợp không tìm thấy, không gán nhầm ID.
4. **Đồng bộ ghi trong thời gian chuyển tiếp:** bảo đảm đơn mới có `customer_id` hợp lệ; nếu cần dùng dual-write, phải kiểm soát nguyên tử, race condition và sự nhất quán. Cơ chế này phụ thuộc ứng dụng/DBMS.
5. **Thiết lập và xác minh ràng buộc:** sau khi dữ liệu đầy đủ, thêm `NOT NULL`, khóa ngoại hoặc ràng buộc cần thiết; kiểm tra số lượng và những bản ghi không ghép được.
6. **Chuyển ứng dụng và tích hợp:** dùng `customer_id` cho liên kết; giữ `email` để liên lạc/tra cứu. Nếu hệ ngoài dùng email như ID, cần quy ước định danh mới và giai đoạn tương thích.
7. **Đổi khóa chính và dọn cấu trúc cũ:** chỉ sau khi tất cả bên phụ thuộc đã chuyển và có kế hoạch rollback, mới đổi ràng buộc khóa chính, gỡ khóa ngoại cũ và xóa cột không còn cần dùng.

Đây là **mẫu chuyển đổi từng giai đoạn**, không phải script SQL chạy giống nhau trên mọi DBMS. Thêm cột, xây chỉ mục, thay PK/FK, khóa bảng, khả năng rollback của DDL và chạy migration trực tuyến có hành vi khác nhau tùy hệ quản trị. Với hệ thống đang phục vụ người dùng, phải đo ảnh hưởng tới thời gian khóa và định nghĩa điểm dừng/quay lui.

### 6.4. Ví dụ câu truy vấn kiểm tra trước khi chuyển

Sau khi cả bảng cha và bảng con đã có `customer_id` được backfill, có thể kiểm tra các đơn chưa ghép được:

```sql
SELECT o.order_id, o.customer_email
FROM orders AS o
LEFT JOIN customers AS c
  ON c.customer_id = o.customer_id
WHERE o.customer_id IS NULL
   OR c.customer_id IS NULL;
```

Đoạn này giả định bảng đang trong **trạng thái trung gian** và cả hai cột `orders.customer_email`, `orders.customer_id` cùng tồn tại. Nếu truy vấn trả hàng, cần tìm nguyên nhân và xử lý trước khi ép `NOT NULL`/FK.

Một kiểm tra bổ sung là so sánh email cũ với email ở bảng cha **tại thời điểm chuyển đổi**. Nhưng nếu email được phép thay đổi trong lúc backfill, so sánh này phải được thiết kế cùng cơ chế đồng bộ; không nên coi mọi khác biệt email sau thay đổi là mất liên kết.

## 7. Khóa kết hợp: khi nào nên giữ nhiều cột?

### 7.1. Khóa kết hợp biểu diễn một định danh trong phạm vi

Một dòng đơn hàng có thể được nhận diện bằng **mã đơn và số thứ tự dòng**:

```sql
CREATE TABLE order_items (
    order_id BIGINT NOT NULL,
    line_no INTEGER NOT NULL,
    product_id BIGINT NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    PRIMARY KEY (order_id, line_no)
);
```

Trong bảng này, `line_no = 1` có thể xuất hiện ở **nhiều** đơn; chỉ cặp `(order_id, line_no)` mới duy nhất. Đây là ví dụ **khóa kết hợp** hợp lý nếu số dòng được cấp **ổn định và không bị đánh số lại** sau khi xóa/sắp xếp hiển thị.

Nếu người dùng có thể kéo thả các dòng, tốt hơn nên có `display_position` riêng để việc đổi thứ tự không làm thay đổi khóa. Có thể chọn một `order_item_id` thay thế nếu dòng đơn cần được tham chiếu từ nhiều bảng khác bằng một ID gọn.

### 7.2. Định danh nhiều người thuê (multi-tenant)

Giả sử mỗi công ty khách hàng được gọi là một `tenant`, và mã `customer_code` chỉ duy nhất **trong từng tenant**. Khi đó khóa nghiệp vụ là `(tenant_id, customer_code)`, không phải chỉ `customer_code`.

```sql
CREATE TABLE tenant_customers (
    tenant_id BIGINT NOT NULL,
    customer_code VARCHAR(40) NOT NULL,
    full_name VARCHAR(150) NOT NULL,
    PRIMARY KEY (tenant_id, customer_code)
);
```

Đây là mô hình có **phạm vi duy nhất rõ ràng**. Nếu một bảng con dùng khóa ngoại tới bảng này, nó phải tham chiếu đủ các thành phần liên quan:

```sql
CREATE TABLE tenant_orders (
    tenant_id BIGINT NOT NULL,
    order_id BIGINT NOT NULL,
    customer_code VARCHAR(40) NOT NULL,
    PRIMARY KEY (tenant_id, order_id),
    FOREIGN KEY (tenant_id, customer_code)
        REFERENCES tenant_customers(tenant_id, customer_code)
);
```

Ràng buộc kết hợp này bảo vệ quan hệ đơn hàng–khách trong cùng tenant ở tầng DBMS. Ứng dụng **vẫn phải phân quyền** để người dùng tenant A không được truy cập đơn của tenant B; có tenant_id trong khóa không tự thay thế xác thực và kiểm soát quyền.

Khóa kết hợp có thể tăng chiều rộng khóa ngoại/chỉ mục, nhưng đổi lại cho phép mã nghiệp vụ có cùng giá trị ở nhiều phạm vi độc lập. Để quyết định dùng khóa kết hợp hay `customer_id` kỹ thuật toàn cục, phải xét độ ổn định của `tenant_id`, nhu cầu chuyển khách giữa tenant và kiểu truy vấn.

## 8. Khóa tự nhiên hay khóa thay thế: đặt đúng câu hỏi

### 8.1. Không có đáp án giống nhau cho mọi bảng

| Tình huống | Thiết kế thường phù hợp | Điều cần xác minh |
|---|---|---|
| Khách hàng có email có thể thay đổi | `customer_id` kỹ thuật làm PK; email là thuộc tính có quy tắc riêng. | Email có cần duy nhất? Nếu có, xác định chuẩn hóa và collation. |
| Sản phẩm có SKU do bộ phận kho quản lý | `product_id` ổn định làm PK; `sku` có thể `UNIQUE`. | SKU có được tái sử dụng, đổi hoặc cấp theo nhà cung cấp không? |
| Bảng liên kết người dùng–vai trò | Có thể dùng `(user_id, role_id)` làm PK. | Cùng một cặp có được phép xuất hiện nhiều lần theo thời gian hay ngữ cảnh không? |
| Dòng đơn hàng | `(order_id, line_no)` hoặc `order_item_id`. | Có bảng khác tham chiếu riêng từng dòng? Số dòng có bị đánh lại không? |
| Bảng mã quốc gia/đơn vị tiền | Mã nghiệp vụ có thể dùng làm khóa nếu quy tắc ổn định phù hợp. | Mã có thể đổi, ngừng sử dụng hoặc cần lưu lịch sử không? |
| Dữ liệu sinh tại nhiều thiết bị khi offline | UUID hoặc chiến lược phân phối ID khác. | Cần đồng bộ, phát hiện trùng và khả năng đổi ID khi nhập lại không? |
| Hệ thống nhiều tenant | Khóa kết hợp trong phạm vi hoặc surrogate toàn cục kèm ràng buộc phạm vi. | Ràng buộc tenant và quyền truy cập có được bảo vệ xuyên bảng không? |

Đôi khi **khóa tự nhiên rất tốt**: nếu miền nhỏ, mã đã được quản lý chặt, ổn định và tồn tại độc lập với đối tượng, dùng mã làm khóa có thể khiến mô hình đơn giản hơn. Nhưng “tự nhiên” không mặc định là “đáng tin cậy lâu dài”.

### 8.2. Định danh kỹ thuật không thay thế quy tắc nghiệp vụ

Giả sử mỗi công ty chỉ cho phép **một tài khoản cho mỗi mã số nhân viên**. Thêm `employee_id BIGINT PRIMARY KEY` không tự ngăn hai hàng có cùng `employee_code`. Cần thêm ràng buộc duy nhất trong đúng phạm vi:

```sql
CREATE TABLE employees (
    employee_id BIGINT PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    employee_code VARCHAR(40) NOT NULL,
    full_name VARCHAR(150) NOT NULL,
    UNIQUE (tenant_id, employee_code)
);
```

Thiết kế này tách hai trách nhiệm:

- **`employee_id`** giữ tham chiếu ổn định.
- **`UNIQUE (tenant_id, employee_code)`** giữ quy tắc nghiệp vụ không có hai nhân viên cùng mã trong một tenant.

Nếu mã nhân viên được phép tái sử dụng sau khi nhân viên nghỉ việc, `UNIQUE` vô điều kiện có thể không phù hợp. Khi đó cần làm rõ cách biểu diễn trạng thái, lịch sử và phạm vi duy nhất theo thời gian; ví dụ có thể phải dùng cơ chế duy nhất có điều kiện nếu DBMS hỗ trợ.

## 9. Tính ổn định của khóa trong API và hệ thống phân tán

### 9.1. Đừng nhầm ID với quyền truy cập

Một URL như `/orders/501245` giúp xác định đơn hàng. Nhưng **biết ID không đồng nghĩa được phép xem đơn**. Ứng dụng phải kiểm tra danh tính và quyền của người gọi với từng đơn, ngay cả khi dùng UUID khó đoán.

ID tăng dần có thể làm việc dò số dễ hơn; UUID làm việc đoán ID khó hơn trong nhiều tình huống, nhưng **không phải biện pháp phân quyền**. Không sử dụng ID công khai như mật khẩu hoặc token truy cập.

### 9.2. Định danh ở ranh giới nhiều hệ thống

Trong kiến trúc nhiều dịch vụ, một khách có thể có định danh ở CRM, hệ thống thanh toán và ứng dụng bán hàng. Không nên giả định số `customer_id = 123` của hai hệ chắc chắn đại diện cùng một người.

Có thể cần bảng ánh xạ:

```text
customer_identity_mapping(
    local_customer_id,
    external_system,
    external_customer_key
)
```

Khóa duy nhất hợp lý của một liên kết có thể là `(external_system, external_customer_key)`, tùy chính sách của hệ. Việc hợp nhất hai khách hoặc đồng bộ dữ liệu phải có quy tắc nhận diện, kiểm chứng và xử lý trùng; **không thể chỉ ghép các bản ghi vì chúng có số ID giống nhau**.

### 9.3. Định danh toàn cục và định danh theo phạm vi

Một `order_id` có thể chỉ duy nhất trong một cơ sở dữ liệu; nếu hai chi nhánh tự cấp số bắt đầu từ 1, khi nhập dữ liệu sẽ có mã trùng.

Một số phương án:

- Cấp mã tại **nguồn trung tâm** cho tất cả chi nhánh.
- Phân chia **dải ID/namespace** theo chi nhánh hoặc tenant.
- Sinh **UUID** ở các nút với chiến lược phù hợp.
- Dùng **khóa kết hợp** như `(branch_id, local_order_id)`.

Mỗi phương án tạo đánh đổi về kích thước, phức tạp, thứ tự sinh và độ ổn định khi đổi chi nhánh. Phạm vi “duy nhất” phải được **ghi rõ**: chỉ trong bảng, một tenant, một hệ thống hay xuyên nhiều hệ thống.

### 9.4. ID và idempotency key có mục đích khác nhau

**Khóa chính của đơn hàng** định danh một đơn đã được tạo. **Idempotency key** có thể định danh **một yêu cầu nghiệp vụ** để tránh tạo hai đơn do khách bấm lại hoặc ứng dụng thử lại sau timeout.

Hai khóa có thể liên quan nhưng **không được coi là một chỉ vì cùng là chuỗi định danh**. Ứng dụng thường cần cơ chế lưu yêu cầu đã xử lý cùng ràng buộc thích hợp để bảo đảm một yêu cầu không tạo nhiều kết quả, kể cả khi có đồng thời hoặc lỗi mạng.

## 10. Một quy trình chọn khóa có thể áp dụng

Trước khi chốt khóa cho một bảng mới, hãy trả lời các câu hỏi dưới đây:

1. **Một hàng đại diện cho điều gì?** Một khách, một email, một lần đặt hàng hay một dòng đơn? Chưa xác định rõ thực thể thì chưa thể chọn khóa đúng.
2. **Phạm vi duy nhất là gì?** Toàn hệ thống, từng tenant, từng đơn hàng hay từng năm? Có cần lịch sử hoặc cho phép tái sử dụng mã không?
3. **Thuộc tính ứng viên có thể đổi vì nghiệp vụ không?** Email, SKU, số điện thoại, mã chi nhánh và số thứ tự hiển thị đều cần được xem xét.
4. **Khóa được dùng ở đâu?** Bao nhiêu bảng con, chỉ mục, API, bản ghi sự kiện, báo cáo, cache và dịch vụ ngoài đang dùng nó?
5. **Số lượng bản ghi và tốc độ tăng trưởng ra sao?** Độ rộng khóa có đáng kể so với dung lượng, cache và khối lượng `JOIN`/`INSERT` không?
6. **Khóa được sinh ở đâu?** Một DBMS, nhiều máy chủ, thiết bị offline hay hệ thống nhập dữ liệu? Cơ chế phát sinh phải xử lý trùng như thế nào?
7. **Có quy tắc nghiệp vụ phải bảo vệ độc lập với PK không?** Nếu dùng surrogate key, vẫn cần `UNIQUE`, `NOT NULL` hoặc ràng buộc phù hợp cho mã tự nhiên.
8. **Nếu một ngày đổi khóa, có đường chuyển an toàn không?** Kiểm tra backfill, ràng buộc, trạng thái chuyển tiếp, dữ liệu lịch sử và tương thích tích hợp.

### Ma trận đánh đổi minh họa

| Tiêu chí | `BIGINT` sinh nội bộ | UUID dạng nhị phân | Email/SKU làm PK | Khóa kết hợp |
|---|---|---|---|---|
| Ít phụ thuộc nghiệp vụ | Tốt nếu được cấp cố định | Tốt nếu được cấp cố định | Phụ thuộc quy tắc của email/SKU | Phụ thuộc độ ổn định của từng thành phần |
| Kích thước điển hình | Nhỏ (8 byte) | Lớn hơn (16 byte) | Có thể biến thiên và khá dài | Tùy tổng kích thước |
| Sinh phân tán | Cần chiến lược phối hợp hoặc phân vùng | Thuận tiện với thuật toán sinh phù hợp | Phụ thuộc hệ thống cấp mã nghiệp vụ | Thuận tiện nếu phạm vi được phân chia rõ |
| Dễ đọc bằng mắt | Tương đối | Khó đọc hơn | Dễ nhận biết ý nghĩa | Có thể dễ hiểu trong bối cảnh |
| Phạm vi thay đổi | Thường ít khi thay đổi nghiệp vụ | Thường ít khi thay đổi nghiệp vụ | Có thể cần đổi khi thông tin nghiệp vụ thay đổi | Đổi một thành phần có thể kéo theo nhiều cập nhật |

Bảng phản ánh **khuynh hướng thiết kế**, không bảo đảm tuyệt đối về hiệu năng, độ duy nhất hay khả năng vận hành. Phải kiểm tra với DBMS, phiên bản, engine lưu trữ và khối lượng thực tế.

## 11. Tự kiểm tra bằng tình huống thực tế

**Tình huống 1 — Email làm khóa chính.** Bảng `customers` có `email` làm PK, bảng `orders` dùng `customer_email` làm FK. Công ty cho phép khách đổi email. Điều gì cần đánh giá trước khi đổi thiết kế?

**Gợi ý:** kiểm tra mọi FK và dữ liệu bên ngoài đang dùng email, khả năng cập nhật cascade và chi phí cập nhật nhiều bảng. Cân nhắc thêm `customer_id` cố định làm PK, để email thành thuộc tính có quy tắc riêng và chuyển đổi theo nhiều giai đoạn.

**Tình huống 2 — Khóa nhỏ có luôn tốt hơn?** Một bảng có 5.000 bản ghi, thiết kế đang dùng UUID và không gặp vấn đề hiệu năng. Có cần đổi ngay sang số nguyên chỉ để tiết kiệm 8 byte mỗi giá trị khóa thô không?

**Gợi ý:** chưa có đủ lý do. Đánh giá chi phí migration, hệ thống tích hợp, cách sinh ID và tải thật. Không tối ưu kích thước đơn lẻ khi việc đổi khóa tạo ra rủi ro lớn hơn lợi ích.

**Tình huống 3 — Dòng đơn hàng được kéo thả.** Khóa của `order_items` là `(order_id, position)`, nhưng người dùng thường đổi thứ tự hiển thị. Lỗi thiết kế nằm ở đâu?

**Gợi ý:** `position` là thông tin hiển thị **có thể thay đổi**, không nên mặc định là một phần định danh bất biến. Dùng `line_no` cố định, `order_item_id` hoặc chiến lược khác; giữ `display_position` riêng.

**Tình huống 4 — Trùng mã nhân viên.** `employees` có PK `employee_id` tự tăng nhưng hai nhân viên trong cùng một tenant được cấp cùng `employee_code`. Có vi phạm khóa chính không? Có thể vẫn sai nghiệp vụ không?

**Gợi ý:** không vi phạm PK nếu `employee_id` khác nhau, nhưng có thể vi phạm quy tắc công ty. Cần `UNIQUE (tenant_id, employee_code)` nếu mã phải duy nhất trong tenant, cộng quy tắc chuẩn hóa phù hợp.

**Tình huống 5 — Hai chi nhánh cùng cấp mã.** Hà Nội và TP. Hồ Chí Minh cùng có đơn `order_id = 1001`. Khi nhập dữ liệu về một bảng chung, giải pháp nào khả thi?

**Gợi ý:** đổi phạm vi định danh bằng `(branch_id, local_order_id)`, ánh xạ sang ID toàn cục hoặc dùng cơ chế cấp ID chung từ đầu. Không ghép hai đơn khác nhau chỉ vì số ID trùng.

**Tình huống 6 — ID và phân quyền.** Ứng dụng đổi ID đơn từ số tự tăng sang UUID v4, sau đó bỏ kiểm tra người dùng có quyền xem đơn. Thiết kế có an toàn không?

**Gợi ý:** không. UUID khó đoán hơn không thay thế xác thực và phân quyền theo tài nguyên.

**Tình huống 7 — Thay đổi chính sách SKU.** Công ty muốn đổi toàn bộ cách cấp SKU, và SKU đang làm FK ở hàng chục bảng. Điều gì nên được xem xét?

**Gợi ý:** có thể dùng `product_id` ổn định làm PK/FK và giữ SKU dưới dạng mã nghiệp vụ có ràng buộc phù hợp. Phải kiểm kê các phụ thuộc và lên lộ trình backfill, đổi truy vấn, duy trì tương thích, rồi mới bỏ tham chiếu theo SKU cũ.

**Tình huống 8 — UUID v4 và v7.** Một dịch vụ sinh ID trên nhiều nút, dữ liệu được ghi liên tục vào bảng có chỉ mục B-tree theo PK. Có thể kết luận v7 luôn nhanh hơn v4?

**Gợi ý:** không. v7 thường có đặc tính sắp xếp theo thời gian nên **có thể** thuận lợi cho locality, nhưng cần kiểm tra cách sinh, chỉ mục, tranh chấp ghi, page split và DBMS thực tế. Cả hai vẫn cần cơ chế bảo vệ duy nhất.

## Tổng kết

Một khóa tốt phải **định danh đúng đối tượng trong phạm vi đã xác định**, giữ ổn định trước những thay đổi nghiệp vụ thông thường, có kích thước phù hợp với lượng dữ liệu và các chỉ mục, đồng thời cho phép mở rộng hoặc chuyển đổi khi hệ thống phát triển.

**Khóa tự nhiên** có ưu điểm dễ hiểu nhưng có thể thay đổi theo quy tắc nghiệp vụ. **Khóa thay thế** như `BIGINT` hoặc UUID thường tách danh tính bản ghi khỏi thông tin thay đổi, nhưng không thay thế ràng buộc duy nhất trên mã nghiệp vụ. **Khóa kết hợp** phù hợp với định danh theo phạm vi hoặc quan hệ, nếu các thành phần thực sự ổn định.

Khi chọn khóa, hãy cân nhắc đồng thời **tính ổn định, kích thước, khả năng sinh ID và chi phí thay đổi**. Quyết định này ảnh hưởng trực tiếp đến khóa ngoại, chuẩn hóa, truy vấn SQL, chỉ mục, giao dịch, tích hợp và vận hành cơ sở dữ liệu trong nhiều năm.

