# Vai trò của người thiết kế, lập trình viên, người quản trị và người sử dụng

Một hệ quản trị cơ sở dữ liệu (Database Management System — **DBMS**) có thể lưu hàng triệu bản ghi, thực thi câu lệnh SQL và phối hợp nhiều giao dịch đồng thời. Tuy nhiên, phần mềm DBMS không tự quyết định dữ liệu nào có ý nghĩa với doanh nghiệp, ai được phép xem dữ liệu, hoặc một đơn hàng phải thay đổi trạng thái ra sao. Đó là công việc của những người tham gia thiết kế, phát triển, vận hành và sử dụng hệ thống.

Trong một dự án cơ sở dữ liệu, bốn nhóm vai trò thường gặp là **người thiết kế cơ sở dữ liệu**, **lập trình viên**, **người quản trị cơ sở dữ liệu (DBA)** và **người sử dụng**. Họ làm những việc khác nhau nhưng cùng chịu ảnh hưởng khi dữ liệu sai, truy vấn chậm hoặc dịch vụ ngừng hoạt động.

Sau bài học, người học có thể:

- Phân biệt mục tiêu, quyết định và sản phẩm công việc của bốn nhóm vai trò.
- Giải thích cách các vai trò phối hợp khi xây dựng cấu trúc bảng, khóa, ràng buộc, truy vấn và giao dịch.
- Xác định người cần tham gia khi phát sinh vấn đề về dữ liệu, hiệu năng, quyền truy cập hoặc khôi phục sau sự cố.
- Phân tích một tình huống thực tế để đề xuất trách nhiệm và cách phối hợp phù hợp.

## 1. Nhìn toàn cảnh: ai làm gì với cơ sở dữ liệu?

Xét một hệ thống bán hàng trực tuyến: khách đặt sản phẩm, nhân viên kho xác nhận số lượng, kế toán xem doanh thu, còn dịch vụ ứng dụng ghi nhận đơn hàng. Cùng một dữ liệu, mỗi bên nhìn từ một góc độ.

| Vai trò | Câu hỏi trọng tâm | Công việc và kết quả tiêu biểu |
|---|---|---|
| **Người thiết kế cơ sở dữ liệu** (*database designer/data modeler*) | Cần lưu dữ liệu gì và tổ chức, liên kết chúng như thế nào để bảo đảm ý nghĩa? | Mô hình thực thể–quan hệ, lược đồ bảng hoặc tài liệu, khóa, ràng buộc, quy ước dữ liệu. |
| **Lập trình viên** (*application/database developer*) | Ứng dụng sẽ đọc, ghi, kiểm tra và xử lý dữ liệu như thế nào? | API, câu truy vấn, luồng giao dịch, xử lý lỗi, mã kết nối và kiểm thử. |
| **Người quản trị cơ sở dữ liệu** (*database administrator — DBA*) | Hệ thống dữ liệu có an toàn, sẵn sàng, đủ hiệu năng và khôi phục được không? | Cấu hình DBMS, tài khoản/quyền kỹ thuật, sao lưu, khôi phục, giám sát, bảo trì và hỗ trợ hiệu năng. |
| **Người sử dụng** (*end user*) | Hệ thống có giúp hoàn thành công việc và cung cấp thông tin đúng không? | Nhập, tra cứu, kiểm tra, sử dụng hoặc phân tích dữ liệu; phản hồi nhu cầu và lỗi nghiệp vụ. |

Đây là **các vai trò**, không nhất thiết là bốn người riêng biệt. Trong nhóm nhỏ, một kỹ sư có thể vừa thiết kế mô hình vừa viết ứng dụng và vận hành DBMS. Ở tổ chức lớn, từng vai trò có thể được chia tiếp cho kiến trúc sư dữ liệu, kỹ sư cơ sở dữ liệu, nhóm vận hành, chuyên viên an ninh và nhiều nhóm người dùng. Dù sơ đồ tổ chức khác nhau, những trách nhiệm cần được phân định rõ.

```mermaid
flowchart TD
    U["Người sử dụng: nhu cầu và phản hồi"] --> D["Người thiết kế: mô hình và quy tắc dữ liệu"]
    U --> P["Lập trình viên: chức năng và truy cập dữ liệu"]
    D <--> P
    D <--> A["DBA: triển khai và vận hành DBMS"]
    P <--> A
    P --> U
    A --> S[("Cơ sở dữ liệu đang vận hành")]
    P --> S
```

Sơ đồ mô tả sự **phối hợp hai chiều**. Nhu cầu người dùng khởi đầu thiết kế; thiết kế định hướng cách lập trình; các ràng buộc vận hành có thể yêu cầu điều chỉnh mô hình hoặc truy vấn; phản hồi từ ứng dụng và người dùng tiếp tục cải thiện hệ thống.

## 2. Người thiết kế cơ sở dữ liệu: biến nghiệp vụ thành mô hình dữ liệu

Người thiết kế tìm hiểu các đối tượng nghiệp vụ, thuộc tính và quan hệ của chúng. Ví dụ, một cửa hàng có **khách hàng**, **sản phẩm**, **đơn hàng** và **dòng đơn hàng**. Mỗi khách hàng có thể đặt nhiều đơn; một đơn có thể chứa nhiều dòng hàng; một sản phẩm có thể xuất hiện trong nhiều đơn.

### 2.1. Ba mức thiết kế thường gặp

1. **Mô hình khái niệm (conceptual):** xác định thực thể, quan hệ và quy tắc nghiệp vụ bằng ngôn ngữ dễ trao đổi với người dùng. Ví dụ: “Một đơn hàng thuộc về một khách hàng”.
2. **Mô hình logic (logical):** xác định bảng, cột, khóa chính, khóa ngoại, kiểu dữ liệu ở mức logic và cách chuẩn hóa. Ví dụ: tách `orders` và `order_items` để không lặp lại thông tin chung của đơn trên mọi dòng hàng.
3. **Thiết kế vật lý (physical):** chuyển lược đồ vào một DBMS cụ thể, lựa chọn kiểu dữ liệu, chỉ mục và những cấu hình lưu trữ phù hợp với truy vấn và khối lượng sử dụng. Bước này thường cần phối hợp với lập trình viên và DBA.

```mermaid
erDiagram
    CUSTOMERS ||--o{ ORDERS : places
    ORDERS ||--|{ ORDER_ITEMS : contains
    PRODUCTS ||--o{ ORDER_ITEMS : appears_in
    CUSTOMERS {
        bigint customer_id PK
        string email
    }
    ORDERS {
        bigint order_id PK
        bigint customer_id FK
        datetime created_at
        string status
    }
    PRODUCTS {
        bigint product_id PK
        string sku UK
        decimal current_price
        integer stock
    }
    ORDER_ITEMS {
        bigint order_id FK
        bigint product_id FK
        integer quantity
        decimal price_at_order
    }
```

Sơ đồ minh họa quan hệ cốt lõi; khi triển khai còn phải quyết định cách định danh từng dòng đơn, khóa kết hợp hoặc khóa riêng, cũng như các ràng buộc bổ sung. Dù người dùng thường nói “một đơn chứa nhiều sản phẩm”, người thiết kế cần làm rõ **dòng đơn hàng** là thực thể lưu số lượng và giá tại lúc đặt.

### 2.2. Thiết kế còn là xác lập ý nghĩa và tính toàn vẹn

Một bản thiết kế tốt trả lời các câu hỏi cụ thể:

- **Định danh:** một sản phẩm có mã nội bộ `product_id`; mã hàng `sku` có cần duy nhất không?
- **Liên kết:** có được tạo đơn hàng cho khách hàng chưa tồn tại không? Khóa ngoại sẽ giúp bảo vệ điều này.
- **Giá trị hợp lệ:** `quantity` có phải là số dương; `price` và `stock` có được âm không?
- **Lịch sử:** khi giá sản phẩm thay đổi ngày mai, đơn hàng hôm nay phải giữ giá nào? Thông thường cần lưu `price_at_order` ở dòng đơn.
- **Thay đổi trong tương lai:** sẽ xử lý sản phẩm ngừng kinh doanh, hoàn tiền hoặc điều chỉnh đơn như thế nào để không làm mất lịch sử?

Ví dụ một phần thiết kế bảng sản phẩm trong hệ quản trị quan hệ:

```sql
CREATE TABLE products (
    product_id BIGINT PRIMARY KEY,
    sku VARCHAR(40) NOT NULL UNIQUE,
    name VARCHAR(200) NOT NULL,
    current_price NUMERIC(12, 2) NOT NULL
        CHECK (current_price >= 0),
    stock INTEGER NOT NULL DEFAULT 0
        CHECK (stock >= 0)
);
```

**Khóa chính** định danh từng bản ghi; `UNIQUE` ngăn trùng mã hàng; `NOT NULL` và `CHECK` ngăn một số giá trị không hợp lệ. Tuy vậy, ràng buộc `stock >= 0` **không tự giải quyết tất cả tình huống bán vượt kho**: cách ứng dụng cập nhật tồn kho khi nhiều khách cùng mua vẫn cần được thiết kế cẩn thận.

Người thiết kế cũng cần hiểu mô hình **quan hệ và phi quan hệ**. Một ứng dụng có dữ liệu nhiều quan hệ, cần ràng buộc chặt thường phù hợp với cơ sở dữ liệu quan hệ. Dữ liệu tài liệu có cấu trúc thay đổi theo loại đối tượng có thể phù hợp với *document database*. Quyết định phải xét cách dữ liệu được đọc, cập nhật, liên kết, yêu cầu nhất quán và khả năng vận hành; không suy ra rằng mọi cơ sở dữ liệu phi quan hệ đều không hỗ trợ giao dịch.

**Giới hạn trách nhiệm:** người thiết kế đề xuất cách tổ chức dữ liệu và làm rõ quy tắc với chủ nghiệp vụ; họ không nên tự suy đoán quy định kinh doanh khi chưa được xác nhận. Việc lược đồ tốt đến đâu vẫn cần lập trình viên sử dụng đúng và DBA vận hành ổn định.

## 3. Lập trình viên: biến mô hình dữ liệu thành hành vi của ứng dụng

Lập trình viên xây dựng lớp kết nối giữa người sử dụng và cơ sở dữ liệu. Công việc không dừng ở việc gọi `SELECT`, `INSERT`, `UPDATE` hay `DELETE`. Mục tiêu là để **mỗi thao tác nghiệp vụ tác động đúng bản ghi, đúng quyền và đúng thứ tự**, kể cả khi có lỗi hoặc nhiều người dùng cùng làm việc.

### 3.1. Các trách nhiệm chính

- **Triển khai truy cập dữ liệu:** viết truy vấn, API, lớp truy cập dữ liệu, phân trang, lọc và thống kê phù hợp với mô hình đã thống nhất.
- **Xác thực và phân quyền ở tầng ứng dụng:** kiểm tra người yêu cầu là ai và họ có quyền xem/sửa đối tượng cụ thể hay không, kể cả khi tài khoản kết nối tới DBMS có thể truy cập nhiều dòng.
- **Bảo vệ đầu vào:** kiểm tra kiểu và phạm vi giá trị, sử dụng truy vấn tham số thay vì ghép trực tiếp chuỗi người dùng để hạn chế SQL injection.
- **Quản lý giao dịch:** xác định thao tác nào phải cùng thành công hoặc cùng thất bại; xử lý khóa, xung đột và các mức cô lập khi cần.
- **Quản lý kết nối:** dùng kết nối và connection pool phù hợp, đặt timeout, đóng hoặc trả kết nối về pool khi hoàn thành.
- **Phát triển an toàn:** viết migration khi đổi lược đồ, kiểm thử chức năng và luồng đồng thời, theo dõi lỗi, thời gian truy vấn và trao đổi với DBA khi cần tối ưu.

### 3.2. Ví dụ: xử lý hai yêu cầu mua món hàng cuối cùng

Giả sử kho chỉ còn **một** sản phẩm `SP-101`. Hai khách bấm đặt hàng gần như cùng lúc. Nếu ứng dụng chỉ thực hiện `SELECT stock`, thấy `1`, rồi tự quyết định tạo đơn ở hai tiến trình, cả hai có thể được chấp nhận dựa trên thông tin đã cũ.

Một hướng xử lý với cơ sở dữ liệu quan hệ là thực hiện **cập nhật có điều kiện trong giao dịch**:

```sql
BEGIN;

UPDATE products
SET stock = stock - :quantity
WHERE sku = :sku
  AND stock >= :quantity;

-- Mã ứng dụng phải kiểm tra số dòng được cập nhật:
-- 0 dòng: không tồn tại hoặc không đủ hàng -> ROLLBACK.
-- 1 dòng: tiếp tục tạo đơn và các dòng đơn hàng.

-- INSERT INTO orders (...);
-- INSERT INTO order_items (...);

COMMIT;
```

Đây là **phác thảo luồng xử lý**, không phải đoạn SQL có thể chạy nguyên vẹn: các nhánh quyết định nằm trong mã ứng dụng hoặc thủ tục phù hợp. Lập trình viên phải xác thực `:quantity` là số nguyên dương, kiểm tra số dòng thực sự thay đổi, hoàn tác khi một bước thất bại, tránh ghi nhận thanh toán/đơn hàng thành công trước khi giao dịch xác nhận, và xử lý yêu cầu gửi lại để không tạo đơn trùng.

Giao dịch giúp đạt những mục tiêu **ACID** thường được nhắc đến: *atomicity* (nguyên tử), *consistency* (nhất quán), *isolation* (cô lập) và *durability* (bền vững). Tuy nhiên, mức cô lập cụ thể và cách xử lý giao dịch đồng thời khác nhau giữa các DBMS; lập trình viên cần kiểm thử tình huống thực tế, không mặc định một câu `BEGIN` sẽ tự bảo vệ mọi quy tắc nghiệp vụ.

### 3.3. Trách nhiệm của lập trình viên với hiệu năng

Giả sử trang quản trị cần 20 đơn hàng mới nhất của một khách. Lập trình viên viết truy vấn có điều kiện và giới hạn kết quả:

```sql
SELECT order_id, created_at, status
FROM orders
WHERE customer_id = :customer_id
ORDER BY created_at DESC
LIMIT 20;
```

Khi bảng lớn, truy vấn này có thể cần chỉ mục phù hợp, chẳng hạn trên `(customer_id, created_at DESC)`. Người thiết kế, lập trình viên và DBA cùng đánh giá dựa trên kế hoạch thực thi và tần suất truy cập: chỉ mục có thể tăng tốc đọc nhưng tiêu tốn dung lượng và khiến thao tác ghi phải cập nhật thêm cấu trúc dữ liệu. **Tối ưu cơ sở dữ liệu là công việc phối hợp**, không thể giao toàn bộ trách nhiệm truy vấn chậm cho riêng DBA.

## 4. Người quản trị cơ sở dữ liệu (DBA): giữ hệ thống vận hành đáng tin cậy

DBA chịu trách nhiệm về mặt kỹ thuật đối với môi trường DBMS, từ lúc triển khai đến khi bảo trì, theo dõi và xử lý sự cố. Mức độ phụ trách thay đổi tùy tổ chức: một số công việc do DBA trực tiếp thực hiện, một số do nhóm nền tảng, vận hành, bảo mật hoặc nhà cung cấp dịch vụ cơ sở dữ liệu được quản lý cùng đảm nhiệm.

### 4.1. Những nhóm công việc điển hình

| Nhóm công việc | DBA thường thực hiện hoặc phối hợp thực hiện |
|---|---|
| **Cài đặt và cấu hình** | Chọn phiên bản, cấu hình bộ nhớ/kết nối, thiết lập môi trường phát triển, kiểm thử và sản xuất. |
| **Tài khoản và quyền DBMS** | Tạo vai trò truy cập, cấp quyền tối thiểu, quản lý tài khoản dịch vụ, phối hợp bảo vệ thông tin đăng nhập. |
| **Sao lưu và khôi phục** | Xây dựng lịch sao lưu, kiểm tra bản sao lưu, diễn tập khôi phục, xác định thời gian và mức mất dữ liệu có thể chấp nhận. |
| **Giám sát và xử lý sự cố** | Theo dõi CPU, RAM, dung lượng, số kết nối, truy vấn chậm, khóa chờ, lỗi và dung lượng tăng trưởng. |
| **Hiệu năng và khả năng mở rộng** | Phân tích kế hoạch truy vấn, tình trạng chỉ mục, cấu hình, phân vùng dữ liệu hoặc bản sao đọc khi thích hợp. |
| **Cập nhật và tính sẵn sàng** | Lên kế hoạch nâng cấp DBMS, thay đổi cấu hình, sao chép dữ liệu, chuyển đổi khi sự cố và phục hồi dịch vụ. |

### 4.2. Sao lưu và khôi phục: hai câu hỏi khác nhau

DBA cùng chủ hệ thống cần làm rõ:

- **RPO (Recovery Point Objective):** hệ thống chấp nhận mất dữ liệu tối đa tương đương bao nhiêu thời gian khi gặp sự cố? Ví dụ RPO 15 phút là một *mục tiêu thiết kế*, không phải cam kết tự có khi bật sao lưu.
- **RTO (Recovery Time Objective):** hệ thống cần được phục hồi trong khoảng bao lâu sau sự cố? Ví dụ RTO 2 giờ chỉ có ý nghĩa nếu quy trình thực tế có thể đạt được.

Có bản sao lưu nhưng chưa từng **thử khôi phục** thì chưa đủ cơ sở tin rằng dữ liệu có thể phục hồi đúng lúc. Tương tự, **replication** (sao chép dữ liệu sang bản khác) có thể giúp phục vụ đọc hoặc chuyển đổi khi sự cố, nhưng thao tác xóa nhầm hoặc cập nhật sai cũng có thể được sao chép; replication không thay thế backup.

### 4.3. Quản lý quyền ở DBMS và quyền trong ứng dụng

Giả sử ứng dụng bán hàng và công cụ báo cáo đều cần dữ liệu đơn hàng. DBA có thể cấp cho tài khoản báo cáo quyền **chỉ đọc** trên những bảng hoặc khung nhìn được phép, còn tài khoản ứng dụng chỉ có những quyền cần cho chức năng của nó.

```sql
-- Ví dụ minh họa; cú pháp và mô hình quyền khác nhau theo DBMS.
GRANT SELECT ON orders TO reporting_role;
```

Lệnh cấp quyền đọc bảng **không thay thế việc lọc dữ liệu nhạy cảm**. Trong thực tế có thể cần view hạn chế cột, cơ chế bảo vệ theo dòng, tách dữ liệu báo cáo hoặc lớp API kiểm soát truy cập. DBA quản trị quyền kỹ thuật, còn quyết định “nhân viên A được xem đơn của khách B hay không” thường phải có quy tắc nghiệp vụ và được lập trình viên thực thi ở đúng tầng.

**DBA không nhất thiết là người viết toàn bộ SQL của ứng dụng** và cũng không tự quyết định khách được hoàn tiền trong trường hợp nào. Họ đưa ra khả năng, giới hạn, dấu hiệu rủi ro và biện pháp vận hành để các nhóm cùng lựa chọn cách xử lý.

## 5. Người sử dụng: cung cấp yêu cầu, tạo và khai thác giá trị từ dữ liệu

Người sử dụng là những người trực tiếp tương tác với ứng dụng hoặc dữ liệu để hoàn thành một công việc. Họ có thể không biết SQL, nhưng nhiều quy tắc quan trọng chỉ có thể làm rõ nhờ kinh nghiệm nghiệp vụ của họ.

### 5.1. Những kiểu người sử dụng phổ biến

| Nhóm người dùng | Ví dụ trong hệ thống bán hàng | Nhu cầu và trách nhiệm điển hình |
|---|---|---|
| **Người dùng tác nghiệp** | Nhân viên kho, thu ngân, nhân viên chăm sóc khách hàng | Nhập và cập nhật thông tin đúng quy trình; phát hiện sai lệch, dùng đúng chức năng được cấp. |
| **Khách hàng/người dùng cuối** | Người mua hàng qua website | Tìm sản phẩm, tạo đơn, theo dõi trạng thái và bảo vệ tài khoản cá nhân. |
| **Người phân tích** | Chuyên viên báo cáo doanh thu | Truy vấn hoặc xem báo cáo, hiểu định nghĩa chỉ số và độ mới của dữ liệu; không tùy tiện sửa dữ liệu nguồn. |
| **Người ra quyết định** | Quản lý cửa hàng | Dựa vào dữ liệu để xác định tồn kho cần bổ sung, mục tiêu kinh doanh và quy tắc cần thay đổi. |

Trong một số tổ chức, chuyên viên phân tích truy vấn SQL trực tiếp trên kho dữ liệu; ở nơi khác, người dùng chỉ tương tác với màn hình ứng dụng. Hai kiểu sử dụng có quyền và nguy cơ khác nhau. **Có khả năng truy vấn dữ liệu không đồng nghĩa có quyền xem mọi dữ liệu**.

### 5.2. Người sử dụng tham gia thiết kế như thế nào?

Ví dụ, yêu cầu “xem doanh thu theo tháng” nghe có vẻ đơn giản nhưng cần hỏi rõ:

- **Doanh thu** tính từ đơn vừa tạo, đơn đã thanh toán hay đơn đã giao thành công?
- Đơn hoàn tiền được tính như thế nào?
- Báo cáo theo ngày đặt hàng, ngày thanh toán hay ngày ghi nhận doanh thu?
- Số liệu có cần cập nhật tức thời hay chấp nhận trễ vài phút?

Nếu các câu hỏi này chưa được trả lời, người thiết kế có thể tạo thiếu trường hoặc quan hệ; lập trình viên viết truy vấn đúng cú pháp nhưng sai ý nghĩa; DBA vận hành ổn định nhưng báo cáo vẫn không dùng được. Người sử dụng hoặc **chủ nghiệp vụ** có trách nhiệm xác nhận định nghĩa nghiệp vụ, thử chức năng và phản hồi dữ liệu bất thường.

Người dùng còn góp phần bảo đảm chất lượng dữ liệu bằng cách nhập đúng thông tin, tránh chia sẻ tài khoản và báo lỗi qua kênh được quy định. Tuy nhiên, không nên đẩy toàn bộ trách nhiệm dữ liệu sai cho họ: ứng dụng cần kiểm tra đầu vào và DBMS cần thực thi những ràng buộc quan trọng.

## 6. Phối hợp theo vòng đời của một thay đổi

Giả sử cửa hàng muốn thêm tính năng **đặt trước sản phẩm khi hết hàng**. Quy tắc mới tác động đến cách lưu và kiểm tra tồn kho, trạng thái đơn, báo cáo và quyền sử dụng.

| Giai đoạn | Vai trò chủ trì hoặc tham gia chính | Câu hỏi cần giải quyết |
|---|---|---|
| **1. Xác định yêu cầu** | Người sử dụng/chủ nghiệp vụ, cùng người thiết kế và lập trình viên | Khi nào được đặt trước? Đơn đặt trước có tính là doanh thu hay giữ tồn kho không? |
| **2. Thiết kế dữ liệu** | Người thiết kế, trao đổi với lập trình viên và DBA | Cần thêm trạng thái, bảng hay ràng buộc nào? Bảo vệ dữ liệu đơn cũ ra sao? |
| **3. Xây dựng chức năng** | Lập trình viên, phối hợp người thiết kế | API kiểm tra điều kiện, ghi đơn và xử lý đồng thời như thế nào? |
| **4. Triển khai dữ liệu** | Lập trình viên và DBA theo quy trình của nhóm | Chạy migration thế nào để tránh gián đoạn, khóa bảng quá lâu hoặc làm hỏng dữ liệu? |
| **5. Kiểm thử và nghiệm thu** | Lập trình viên, người sử dụng, người thiết kế; DBA hỗ trợ tải/khôi phục | Đơn thường và đơn đặt trước có đúng quy tắc? Có ảnh hưởng báo cáo và hiệu năng không? |
| **6. Vận hành và cải tiến** | DBA/nhóm vận hành cùng lập trình viên; người dùng phản hồi | Có lỗi, truy vấn chậm, tăng dung lượng hay số liệu không khớp sau triển khai không? |

Bảng thể hiện **một cách phân công thường gặp**, không phải quy định cứng cho mọi doanh nghiệp. Khi hệ thống nhỏ, một người có thể nhận nhiều việc; khi xử lý dữ liệu nhạy cảm hoặc yêu cầu sẵn sàng cao, cần thêm những người chịu trách nhiệm về bảo mật, tuân thủ, sản phẩm và vận hành.

### Phân biệt trách nhiệm bằng tình huống lỗi

**Tình huống 1: xuất hiện hai sản phẩm có cùng mã `sku`.** Người thiết kế cần xác nhận mã có phải duy nhất theo nghiệp vụ và đưa ra ràng buộc; lập trình viên kiểm soát dữ liệu nhập và thông báo lỗi rõ ràng; DBA hỗ trợ kiểm tra dữ liệu hiện có và triển khai ràng buộc an toàn; người dùng xác minh cách xử lý mã hàng trùng.

**Tình huống 2: khách xem được đơn hàng của khách khác.** Đây là sự cố phân quyền cần được ưu tiên xử lý. Lập trình viên kiểm tra truy cập đến tài nguyên theo danh tính và quyền nghiệp vụ; DBA kiểm tra quyền ở tầng DBMS và dấu hiệu truy cập bất thường; chủ nghiệp vụ xác nhận phạm vi người được phép xem; người dùng báo lại tình huống và không chia sẻ thông tin đã xem nhầm.

**Tình huống 3: báo cáo chậm khi dữ liệu tăng mạnh.** Lập trình viên xem truy vấn và lượng dữ liệu thực sự cần lấy; DBA xem kế hoạch thực thi, chỉ mục, cấu hình và tải hệ thống; người thiết kế đánh giá mô hình dữ liệu và nhu cầu tổng hợp; người phân tích xác nhận độ mới và thời gian phản hồi chấp nhận được. Chỉ khi có số liệu mới chọn giải pháp như cải thiện truy vấn, thêm chỉ mục, phân trang hoặc tách tác vụ phân tích.

**Tình huống 4: xóa nhầm dữ liệu đơn hàng.** DBA/nhóm vận hành kích hoạt quy trình bảo vệ và khôi phục theo kế hoạch, tránh thao tác tùy tiện làm mất thêm bằng chứng; lập trình viên hỗ trợ xác định phạm vi dữ liệu và ảnh hưởng ứng dụng; người thiết kế kiểm tra tính nhất quán sau phục hồi; chủ nghiệp vụ xác nhận kết quả. Thời điểm có thể phục hồi phụ thuộc vào bản sao lưu, nhật ký giao dịch và kiến trúc thực tế.

## 7. Những ranh giới dễ nhầm lẫn

| Nhầm lẫn thường gặp | Cách hiểu chính xác hơn |
|---|---|
| “Người thiết kế tạo bảng là xong.” | Thiết kế phải theo vòng đời: hiểu nghiệp vụ, chọn khóa/ràng buộc, đánh giá truy vấn và thay đổi cấu trúc khi yêu cầu tiến hóa. |
| “Lập trình viên chỉ đọc và ghi dữ liệu.” | Họ còn chịu trách nhiệm bảo vệ quyền ở tầng ứng dụng, giao dịch, xử lý lỗi, dữ liệu nhập và hiệu năng truy vấn do ứng dụng tạo ra. |
| “DBA sẽ sửa mọi vấn đề liên quan tới database.” | DBA hỗ trợ hạ tầng và vận hành; lỗi quy tắc nghiệp vụ, truy vấn ứng dụng và thiết kế dữ liệu đòi hỏi phối hợp các vai trò. |
| “Ứng dụng cho đăng nhập nghĩa là dữ liệu an toàn.” | Xác thực chỉ xác định danh tính; cần **phân quyền theo hành động và tài nguyên**, quyền DBMS tối thiểu và biện pháp bảo vệ dữ liệu. |
| “Người dùng không cần tham gia thiết kế.” | Chỉ người am hiểu nghiệp vụ mới có thể xác nhận nhiều quy tắc và định nghĩa dữ liệu, như doanh thu hoặc điều kiện trả hàng. |
| “DBMS trên đám mây tự làm hết việc DBA.” | Dịch vụ quản lý có thể thay một số công việc hạ tầng, nhưng nhóm sử dụng vẫn phải quyết định quyền, chính sách lưu trữ, khả năng khôi phục, hiệu năng và chi phí. |

Một nguyên tắc thực dụng là phân biệt **người quyết định quy tắc nghiệp vụ**, **người hiện thực quy tắc bằng mô hình và mã**, và **người bảo đảm môi trường thực thi các quy tắc đó**. Trách nhiệm có thể chia sẻ, nhưng mỗi quyết định quan trọng cần có người chịu trách nhiệm rõ ràng.

## 8. Tự kiểm tra

**Câu 1.** Hệ thống cần thêm trường “lý do hoàn hàng”, và một số loại đơn không được hoàn. Những ai cần tham gia, theo thứ tự hợp lý?

**Gợi ý trả lời:** người sử dụng/chủ nghiệp vụ xác nhận điều kiện và giá trị hợp lệ; người thiết kế xác định trường, quan hệ và ràng buộc; lập trình viên cập nhật giao diện/API và giao dịch; DBA phối hợp triển khai migration và theo dõi khi chạy thật. Người dùng cùng kiểm thử kết quả.

**Câu 2.** Một nhân viên kho đăng nhập hợp lệ nhưng truy cập URL của đơn hàng thuộc chi nhánh khác. Lỗi thuộc phạm vi của ai?

**Gợi ý trả lời:** trước hết phải kiểm tra quy tắc phân quyền nghiệp vụ và mã xử lý ở tầng ứng dụng; đồng thời rà soát quyền DBMS, cơ chế truy cập và nhật ký. Cần phối hợp giữa chủ nghiệp vụ, lập trình viên và DBA/nhóm bảo mật; không thể chỉ dựa vào bước đăng nhập.

**Câu 3.** Cơ sở dữ liệu có sao lưu mỗi ngày nhưng chưa diễn tập khôi phục. Có thể cam kết chắc chắn rằng hệ thống phục hồi trong 30 phút và mất tối đa 5 phút dữ liệu không?

**Gợi ý trả lời:** không. Phải xác định RTO/RPO và kiểm chứng bằng cấu hình sao lưu, nhật ký, quy trình khôi phục và thử nghiệm thực tế. Sao lưu mỗi ngày, nếu không có biện pháp khác, không đủ để bảo đảm mục tiêu mất tối đa 5 phút dữ liệu.

**Câu 4.** Trang báo cáo trả số liệu nhanh nhưng tính “doanh thu” bằng tổng giá trị mọi đơn, kể cả đơn bị hủy. Ai chịu trách nhiệm sửa?

**Gợi ý trả lời:** chủ nghiệp vụ/người phân tích xác nhận định nghĩa đúng của doanh thu; người thiết kế xem dữ liệu và trạng thái cần lưu; lập trình viên sửa logic truy vấn và kiểm thử; DBA tham gia khi việc sửa ảnh hưởng hiệu năng hoặc hạ tầng báo cáo. Tốc độ nhanh không chứng minh kết quả đúng.

## Tổng kết

Trong hệ thống cơ sở dữ liệu, **người thiết kế** xác định cấu trúc và quy tắc dữ liệu; **lập trình viên** triển khai hành vi truy cập và cập nhật; **DBA** bảo đảm DBMS vận hành an toàn, có hiệu năng và có thể khôi phục; **người sử dụng** cung cấp nhu cầu, tạo dữ liệu và kiểm chứng giá trị nghiệp vụ của kết quả.

Khi làm việc với bảng, khóa, chuẩn hóa, SQL, giao dịch, kiểm soát đồng thời, chỉ mục hay kết nối, hãy luôn hỏi thêm: **ai quyết định ý nghĩa của dữ liệu, ai triển khai cơ chế xử lý, ai vận hành hệ thống và ai xác nhận kết quả là đúng?** Trả lời rõ bốn câu hỏi đó giúp một cơ sở dữ liệu trở thành hệ thống phục vụ công việc đáng tin cậy.
