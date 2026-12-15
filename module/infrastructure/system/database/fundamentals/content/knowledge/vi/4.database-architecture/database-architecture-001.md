# Ba mức mô tả: góc nhìn người dùng, lược đồ khái niệm và lưu trữ bên trong

Một cơ sở dữ liệu có thể phục vụ nhiều nhóm người dùng nhưng chỉ cần duy trì một nguồn dữ liệu nhất quán. Nhân viên hỗ trợ muốn xem trạng thái đơn hàng; bộ phận tài chính cần số liệu tổng hợp; người quản trị cần biết bảng nằm ở đâu, có chỉ mục gì và được đọc như thế nào. Nếu tất cả các nhóm phải phụ thuộc trực tiếp vào cùng một cách biểu diễn dữ liệu, mỗi thay đổi cấu trúc hay lưu trữ đều dễ ảnh hưởng đến ứng dụng.

**Kiến trúc cơ sở dữ liệu ba mức (three-schema architecture)**, thường gắn với mô hình ANSI/SPARC, tổ chức cách *mô tả* cơ sở dữ liệu thành **mức ngoài** (external), **mức khái niệm** (conceptual) và **mức trong** (internal). Trọng tâm của mô hình là phân tách nhu cầu sử dụng, cấu trúc logic toàn cục và cách tổ chức dữ liệu trên thiết bị lưu trữ. Đây là một mô hình kiến trúc để lý giải các hệ quản trị dữ liệu, không phải khẳng định mọi DBMS hiện đại đều triển khai đúng ba lớp thành các thành phần phần mềm tách biệt.

Bài học thuộc chương **Kiến trúc cơ sở dữ liệu** của mô-đun **DATABASE_FUNDAMENTALS**. Nắm chắc ba mức mô tả giúp người học phân biệt mô hình quan hệ và phi quan hệ, hiểu cấu trúc bảng, khóa, ràng buộc toàn vẹn, SQL, chỉ mục, giao dịch, đồng thời đánh giá tác động khi thiết kế, kết nối và vận hành dữ liệu.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vai trò và đối tượng sử dụng của **external schema**, **conceptual schema** và **internal schema**.
2. Phân biệt **góc nhìn người dùng** với cấu trúc logic toàn cục và cách lưu trữ vật lý.
3. Mô tả hai phép ánh xạ **external–conceptual** và **conceptual–internal**.
4. Phân biệt **độc lập dữ liệu logic** với **độc lập dữ liệu vật lý**, kèm điều kiện và giới hạn thực tế.
5. Phân tích một ví dụ PostgreSQL có bảng, khóa ngoại, view và chỉ mục để xác định chúng thuộc mức nào.
6. Tránh nhầm kiến trúc ba mức mô tả với kiến trúc ứng dụng ba tầng hoặc ba bước thiết kế dữ liệu.

## 2. Tại sao cần ba mức mô tả?

Xét hệ thống quản lý đơn hàng. Tất cả các bộ phận cùng sử dụng đơn hàng nhưng không có nhu cầu giống nhau:

| Nhóm | Câu hỏi cần trả lời | Thông tin thường cần |
|---|---|---|
| Nhân viên hỗ trợ | “Đơn của khách đang ở trạng thái nào?” | Mã đơn, tên khách, ngày đặt, trạng thái |
| Bộ phận tài chính | “Tổng tiền đơn đã thanh toán mỗi ngày là bao nhiêu?” | Ngày nghiệp vụ, số đơn, tổng tiền |
| Ứng dụng bán hàng | “Có thể tạo đơn hợp lệ cho khách hàng này không?” | Định danh, quan hệ khách–đơn, quy tắc bắt buộc |
| Người quản trị DBMS | “Làm thế nào đọc danh sách đơn theo khách nhanh hơn?” | Tệp/trang dữ liệu, chỉ mục, thống kê, kế hoạch thực thi |

Nếu mỗi người đều truy cập trực tiếp các tệp hoặc cấu trúc lưu trữ, một thay đổi như xây dựng chỉ mục hoặc di chuyển bảng sang vùng lưu trữ mới có thể làm hỏng ứng dụng. Ngược lại, nếu toàn bộ yêu cầu của từng nhóm được nhồi vào một cấu trúc, mô hình logic sẽ khó phát triển.

Kiến trúc ba mức xử lý vấn đề bằng cách **mô tả cùng một dữ liệu ở những mức trừu tượng khác nhau**:

```mermaid
flowchart TB
  subgraph External["MỨC NGOÀI — nhiều góc nhìn người dùng"]
    E1["Góc nhìn hỗ trợ khách hàng"]
    E2["Góc nhìn báo cáo tài chính"]
    E3["Góc nhìn ứng dụng bán hàng"]
  end
  M1["Ánh xạ ngoài ↔ khái niệm"]
  C["MỨC KHÁI NIỆM — mô hình logic chung của toàn cơ sở dữ liệu"]
  M2["Ánh xạ khái niệm ↔ trong"]
  I["MỨC TRONG — tổ chức lưu trữ, trang dữ liệu, chỉ mục, phương thức truy cập"]
  D[("Dữ liệu được lưu trên thiết bị lưu trữ")]
  E1 --> M1
  E2 --> M1
  E3 --> M1
  M1 --> C
  C --> M2
  M2 --> I
  I --> D
```

Sơ đồ mô tả quan hệ khái niệm, không phải sơ đồ triển khai mạng. Thông thường có **nhiều lược đồ ngoài**, một **lược đồ khái niệm tổng thể** trong phạm vi cơ sở dữ liệu đang xét, và một mô tả tổ chức lưu trữ nội bộ tương ứng. Phần mềm thực tế có thể cung cấp các trừu tượng và cơ chế ánh xạ theo những cách khác nhau.

## 3. Mức ngoài (External level): góc nhìn người dùng

**Mức ngoài** mô tả một người dùng, một nhóm người dùng hoặc một ứng dụng **nhìn thấy phần dữ liệu nào và nhìn thấy dưới hình thức gì**. Mỗi mô tả này gọi là **lược đồ ngoài** (*external schema*, đôi khi gọi là *subschema* hoặc *user view*).

Một lược đồ ngoài có thể:

- Chọn một tập hợp cột từ các thực thể/bảng mà người dùng cần;
- Ghép thông tin từ nhiều bảng logic thành một biểu diễn dễ sử dụng;
- Đổi tên trường theo cách gọi trong nghiệp vụ;
- Tính toán hoặc tổng hợp dữ liệu để phục vụ báo cáo;
- Ẩn chi tiết triển khai và những thông tin không cần cho tác vụ.

Ví dụ, nhân viên hỗ trợ xem một đơn hàng dưới dạng:

| Mã đơn | Khách hàng | Trạng thái | Ngày đặt |
|---|---|---|---|
| 1001 | Nguyễn An | pending | 2026-12-10 |
| 1002 | Trần Bình | paid | 2026-12-11 |

Trong khi đó, bộ phận tài chính có thể nhìn thấy:

| Ngày | Số đơn đã thanh toán | Tổng tiền |
|---|---|---|
| 2026-12-11 | 12 | 5.200.000 |
| 2026-12-12 | 9 | 3.100.000 |

Các giá trị là **dữ liệu minh họa**, không phải dữ liệu từ một hệ thống thực tế. Hai góc nhìn trên có thể được tính từ cùng các bảng logic.

### 3.1. External schema có nhất thiết là SQL VIEW?

Không. Trong DBMS quan hệ, một SQL `VIEW` là công cụ thuận tiện để biểu diễn một phần của lược đồ ngoài, nhưng **không phải mọi góc nhìn người dùng đều được hiện thực dưới dạng view**. Ứng dụng có thể tạo góc nhìn thông qua câu SQL, API, dịch vụ truy vấn hoặc lớp báo cáo. Ngược lại, SQL view cũng được sử dụng cho nhiều mục đích kỹ thuật, không chỉ cho lược đồ ngoài.

**Góc nhìn không đồng nghĩa với quyền truy cập.** Việc tạo view để trình bày ít cột hơn chưa tự động bảo đảm rằng tài khoản không thể đọc bảng gốc. Cần cấu hình quyền trên bảng/view, vai trò, kiểm soát theo hàng/cột hoặc cơ chế bảo mật khác phù hợp với DBMS.

### 3.2. Lợi ích cho người sử dụng

Nhờ góc nhìn riêng, người dùng làm việc với thuật ngữ và độ chi tiết phù hợp. Một ứng dụng có thể tiếp tục sử dụng tên trường và hợp đồng dữ liệu quen thuộc trong khi phần cấu trúc phía dưới thay đổi, **nếu có lớp ánh xạ hoặc chuyển đổi tương thích được duy trì**.

## 4. Mức khái niệm (Conceptual level): lược đồ logic toàn cục

**Mức khái niệm** mô tả **cấu trúc logic chung của toàn bộ dữ liệu** trong phạm vi cơ sở dữ liệu, độc lập với cách một nhóm người dùng cụ thể muốn hiển thị dữ liệu và về nguyên tắc độc lập với cách DBMS lưu dữ liệu xuống đĩa.

Lược đồ khái niệm trả lời các câu hỏi:

- Có những đối tượng/thực thể nghiệp vụ nào? Ví dụ: `Customer`, `Order`.
- Mỗi đối tượng có những thuộc tính nào, kiểu và miền giá trị ra sao?
- Các đối tượng liên hệ với nhau thế nào? Một khách hàng có thể có nhiều đơn hàng.
- Quy tắc toàn vẹn nào cần được DBMS hoặc ứng dụng thực thi?
- Những dữ liệu nào có thể được sử dụng chung để phục vụ nhiều góc nhìn?

Trong hệ quản trị **quan hệ**, lược đồ khái niệm thường được biểu diễn gần với **bảng, cột, khóa, quan hệ và ràng buộc**. Trước khi chuyển thành DDL, nhà thiết kế cũng có thể dùng sơ đồ ER (Entity–Relationship) để diễn đạt các thực thể và liên hệ. Trong hệ thống **phi quan hệ**, mức này có thể biểu diễn bằng collection, loại tài liệu, quan hệ đồ thị hoặc cấu trúc dữ liệu logic tương ứng; mức trừu tượng còn tùy mô hình dữ liệu và sản phẩm.

### 4.1. Ví dụ lược đồ quan hệ chung

Hệ thống đơn hàng có hai bảng logic:

| Bảng | Cột chính | Ràng buộc quan trọng |
|---|---|---|
| `customers` | `customer_id`, `customer_name`, `region_code` | `customer_id` là khóa chính (PK) |
| `orders` | `order_id`, `customer_id`, `created_at`, `order_status`, `total_amount` | `order_id` là PK; `customer_id` là khóa ngoại (FK) đến `customers`; số tiền không âm |

```mermaid
erDiagram
  CUSTOMERS ||--o{ ORDERS : "có"
  CUSTOMERS {
    bigint customer_id PK
    text customer_name
    varchar region_code
  }
  ORDERS {
    bigint order_id PK
    bigint customer_id FK
    timestamptz created_at
    text order_status
    numeric total_amount
  }
```

Quan hệ `CUSTOMERS ||--o{ ORDERS` diễn tả một khách hàng có thể có **không, một hoặc nhiều** đơn hàng; theo mô hình này, mỗi đơn hàng gắn với đúng một khách hàng vì FK `customer_id` không nhận `NULL`. Những quy tắc khác như “đơn đã hoàn tiền có được tính vào doanh thu không?” phải có định nghĩa nghiệp vụ cụ thể; việc có bảng và kiểu cột chưa đủ để suy ra.

### 4.2. Mức khái niệm khác mức ngoài ở đâu?

- **Mức khái niệm:** định nghĩa các thực thể, quan hệ, thuộc tính và ràng buộc dùng chung. Nó phục vụ tính nhất quán của toàn cơ sở dữ liệu.
- **Mức ngoài:** lựa chọn cách trình bày hoặc tính toán từ cấu trúc chung đó, phù hợp với nhiệm vụ của từng nhóm.

Ví dụ, `customer_id` là khóa ngoại trong lược đồ khái niệm. Nhân viên hỗ trợ có thể không cần thấy mã này trong góc nhìn của mình; thay vào đó, hệ thống sử dụng quan hệ khóa ngoại để hiển thị `customer_name`.

## 5. Mức trong (Internal level): tổ chức và truy cập dữ liệu

**Mức trong** mô tả DBMS **biểu diễn và tổ chức dữ liệu trong bộ lưu trữ** như thế nào để thực hiện thao tác đọc/ghi. Đây là tầng trừu tượng gần với triển khai vật lý nhất trong mô hình ba mức.

Tùy DBMS, các chủ đề liên quan bao gồm:

| Thành phần | Câu hỏi về mức trong |
|---|---|
| Tổ chức bản ghi và trang (*page/block*) | Bản ghi được đặt, mã hóa và nhóm thành các trang ra sao? |
| Tệp/vùng lưu trữ | Các đối tượng dùng những tệp hoặc vùng lưu trữ nào? |
| Chỉ mục | B-tree, hash hoặc cấu trúc tra cứu khác được duy trì thế nào? |
| Phân vùng và bố trí dữ liệu | Dữ liệu được chia thành các phần để lưu trữ và truy cập ra sao? |
| Nén, mã hóa lưu trữ, cache | Đâu là cách tối ưu không gian, I/O và hiệu năng trong một DBMS cụ thể? |
| Phương thức truy cập | DBMS có thể đọc tuần tự, dùng index scan hoặc chiến lược khác? |

Chẳng hạn, lược đồ logic nói `orders.customer_id` là một cột dùng để liên kết đơn hàng với khách hàng. Mức trong có thể cung cấp một chỉ mục B-tree trên cặp `(customer_id, created_at)` để hỗ trợ một số truy vấn lấy lịch sử đơn hàng theo khách.

Một số yếu tố như **kế hoạch truy vấn, buffer cache và cấu hình phân vùng** thuộc các cơ chế thực thi/vận hành và có liên hệ mật thiết với lưu trữ nội bộ. Không nên suy rằng toàn bộ chúng là những định nghĩa tĩnh luôn được trình bày trong một `internal schema` công khai.

### 5.1. Khác biệt giữa bảng logic và nơi lưu trữ thực tế

Trong SQL, câu lệnh `SELECT ... FROM orders` làm việc với đối tượng bảng ở mức logic. DBMS quyết định đọc những trang/tệp nào, dùng chỉ mục hay quét tuần tự và có cần truy cập bộ nhớ đệm hay không. Ứng dụng thường không cần địa chỉ trang hoặc byte offset để đọc một đơn hàng.

Đó là lý do **bảng không đồng nhất với một tệp vật lý cố định**, và **chỉ mục không phải một cột nghiệp vụ**. Cách các đối tượng được ánh xạ xuống lưu trữ phụ thuộc vào DBMS và các lựa chọn triển khai.

## 6. Ánh xạ giữa các mức và cách một truy vấn được xử lý

Ba mức được liên kết bằng hai loại **ánh xạ (mapping)**.

### 6.1. Ánh xạ ngoài – khái niệm (External–conceptual mapping)

Ánh xạ này quy định một góc nhìn người dùng được tạo ra như thế nào từ lược đồ khái niệm chung. Các thao tác có thể bao gồm chọn cột, lọc hàng, nối bảng, đổi tên, tính toán, nhóm và tổng hợp.

Ví dụ:

```text
Góc nhìn hỗ trợ:
  order_id, customer_name, order_status, created_at
                  ↑ nối orders.customer_id = customers.customer_id
Lược đồ khái niệm:
  customers(customer_id, customer_name, region_code)
  orders(order_id, customer_id, created_at, order_status, total_amount)
```

Nếu lược đồ khái niệm thay đổi cách biểu diễn tên khách hàng, phép ánh xạ có thể được điều chỉnh để vẫn trả về trường `customer_name` quen thuộc cho người dùng.

### 6.2. Ánh xạ khái niệm – trong (Conceptual–internal mapping)

Ánh xạ này nối các đối tượng logic với các cấu trúc lưu trữ và phương thức truy cập. Ví dụ, bảng `orders` được lưu thành các trang; chỉ mục `idx_orders_customer_created` tham chiếu vị trí hàng theo cách DBMS hỗ trợ.

Chỉ mục có thể được tạo hoặc loại bỏ mà không đổi định nghĩa logic rằng mỗi `order_id` là một khóa chính và `customer_id` tham chiếu bảng `customers`. Các cấu trúc vật lý ảnh hưởng đến **hiệu năng và chi phí vận hành**, ngay cả khi kết quả logic của câu SQL được giữ nguyên.

### 6.3. Luồng thực hiện truy vấn

Giả sử ứng dụng truy vấn `v_support_orders` để hiển thị danh sách đơn:

1. Ứng dụng gửi truy vấn theo **góc nhìn ngoài** được cho phép.
2. DBMS xác định định nghĩa view và quan hệ với các bảng/cột ở **mức khái niệm**.
3. Bộ tối ưu lập kế hoạch thực thi, cân nhắc các cấu trúc và thống kê liên quan đến **mức trong**.
4. DBMS đọc dữ liệu, xử lý các phép toán và trả kết quả theo hình thức mà góc nhìn yêu cầu.

```mermaid
sequenceDiagram
  participant U as Ứng dụng / người dùng
  participant Q as DBMS: phân tích & tối ưu
  participant S as Cấu trúc lưu trữ
  U->>Q: SELECT từ góc nhìn được cấp quyền
  Note over Q: Phân giải view sang bảng và ràng buộc logic
  Q->>S: Đọc trang dữ liệu / chỉ mục theo kế hoạch
  S-->>Q: Hàng dữ liệu phù hợp
  Q-->>U: Cột, phép tính và tên trường của góc nhìn
```

Sơ đồ mang tính giản lược: DBMS còn xử lý giao dịch, đồng thời, quyền truy cập, cache và nhiều bước thực thi khác; thứ tự tối ưu/đọc dữ liệu tùy truy vấn và hệ quản trị.

## 7. Hai dạng độc lập dữ liệu

**Độc lập dữ liệu (data independence)** là khả năng thay đổi mô tả ở một mức thấp hơn mà **không bắt buộc** thay đổi cách các mức cao hơn hoặc ứng dụng đang sử dụng dữ liệu, với điều kiện các ánh xạ và hợp đồng dữ liệu còn tương thích.

| Tiêu chí | Độc lập dữ liệu vật lý (*physical data independence*) | Độc lập dữ liệu logic (*logical data independence*) |
|---|---|---|
| Mức có thay đổi | **Mức trong** | **Mức khái niệm** |
| Mức mong muốn giữ ổn định | Mức khái niệm và các góc nhìn | Các góc nhìn ngoài / giao diện ứng dụng |
| Ví dụ | Tạo chỉ mục, thay cách bố trí trang, di chuyển vùng lưu trữ | Tách bảng, bổ sung thuộc tính, thay đổi tổ chức thực thể |
| Điều kiện | DBMS vẫn cung cấp cùng kết quả logic theo truy vấn | Có ánh xạ/chuyển đổi để giữ nguyên trường và ngữ nghĩa mà người dùng cần |
| Điểm cần đánh giá | Hiệu năng, dung lượng, thời gian khóa, chi phí bảo trì | Tương thích schema, migration dữ liệu, phụ thuộc ứng dụng, ngữ nghĩa nghiệp vụ |

### 7.1. Độc lập dữ liệu vật lý

Ví dụ: DBA thêm chỉ mục phục vụ truy vấn lịch sử đơn hàng theo khách. Câu SQL và cấu trúc bảng mà ứng dụng sử dụng vẫn như trước:

```sql
SELECT order_id, created_at, total_amount
FROM public.orders
WHERE customer_id = 101
ORDER BY created_at DESC;
```

Đối tượng logic và ý nghĩa kết quả không đổi; DBMS **có thể** chọn chỉ mục mới nếu bộ tối ưu thấy phù hợp. Thêm chỉ mục vẫn tốn dung lượng và chi phí cập nhật khi ghi, nên độc lập dữ liệu vật lý **không đồng nghĩa thay đổi không có tác động vận hành**.

### 7.2. Độc lập dữ liệu logic

Ví dụ: ban đầu bảng `customers` có cột `customer_name`; sau đó thiết kế dữ liệu đổi thành hai cột `given_name` và `family_name`. Ứng dụng hỗ trợ khách hàng vẫn mong nhận một trường tên đầy đủ. Nếu lớp ánh xạ tái tạo và trả về `customer_name` với cùng ý nghĩa, ứng dụng có thể giữ hợp đồng dữ liệu hiện tại.

Lưu ý: đổi cấu trúc **không tự động** tạo ra tính độc lập. Cần lập kế hoạch migration, cập nhật view/SQL/API, xử lý các phụ thuộc và kiểm tra ý nghĩa dữ liệu. Trong PostgreSQL, một view phụ thuộc vào cột có thể ngăn việc xóa cột trực tiếp; cần điều phối thay đổi đúng thứ tự, không tùy ý dùng `DROP ... CASCADE` vì có thể xóa các đối tượng phụ thuộc.

### 7.3. Vì sao độc lập logic thường khó hơn?

Thay đổi vật lý thường không làm thay đổi tên, kiểu và nghĩa dữ liệu mà SQL cung cấp. Thay đổi logic có thể đụng đến khóa, ràng buộc, phép nối, miền giá trị hoặc ý nghĩa của trường. Một lớp ánh xạ chỉ giúp tương thích khi có thể tái tạo được hợp đồng cũ, không thể “che” một cách an toàn mọi thay đổi nghiệp vụ.

Ví dụ, nếu `total_amount` chuyển từ VND sang USD mà vẫn trả về trường `total_amount` và không khai báo đơn vị, ứng dụng có thể cho kết quả sai dù tên và kiểu dữ liệu không đổi. Tính độc lập phải được xem xét cùng **ngữ nghĩa**, không chỉ cùng cấu trúc cột.

## 8. Thực hành với PostgreSQL: ba mức nhìn trên một cơ sở dữ liệu

Ví dụ dưới đây sử dụng cú pháp **PostgreSQL** và dữ liệu đơn hàng giả định. Các câu lệnh DDL cần quyền tạo đối tượng phù hợp. Trong môi trường thực tế, nên chạy trên cơ sở dữ liệu thử nghiệm, quản lý thay đổi bằng migration và điều chỉnh quy tắc nghiệp vụ trước khi áp dụng.

### 8.1. Mức khái niệm: khai báo bảng và ràng buộc

```sql
CREATE TABLE public.customers (
    customer_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_name TEXT NOT NULL,
    region_code VARCHAR(10) NOT NULL
);

CREATE TABLE public.orders (
    order_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id BIGINT NOT NULL REFERENCES public.customers(customer_id),
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    order_status TEXT NOT NULL
        CHECK (order_status IN ('pending', 'paid', 'cancelled')),
    total_amount NUMERIC(14,2) NOT NULL
        CHECK (total_amount >= 0)
);
```

Các bảng, khóa chính, khóa ngoại và constraint biểu đạt một phần quan trọng của **lược đồ logic chung**. `order_status` được giới hạn ở ba giá trị trong ví dụ; quy trình đặt hàng thực tế có thể đòi hỏi tập trạng thái, lịch sử trạng thái và quy tắc chuyển trạng thái phức tạp hơn.

### 8.2. Mức ngoài: góc nhìn hỗ trợ đơn hàng

```sql
CREATE VIEW public.v_support_orders AS
SELECT
    o.order_id,
    c.customer_name,
    o.order_status,
    o.created_at
FROM public.orders AS o
JOIN public.customers AS c
  ON c.customer_id = o.customer_id;
```

Nhân viên hỗ trợ có thể tra cứu:

```sql
SELECT order_id, customer_name, order_status, created_at
FROM public.v_support_orders
WHERE order_status = 'pending'
ORDER BY created_at DESC;
```

View kết hợp dữ liệu từ hai bảng, chỉ trình bày bốn cột phục vụ nghiệp vụ hỗ trợ; thông tin `total_amount` và `region_code` không xuất hiện trong kết quả này. Việc ẩn cột trong view **chưa đủ** để cấm truy cập bảng gốc: cần thiết kế `GRANT`/`REVOKE`, role và kiểm soát theo hàng nếu một nhân viên chỉ được xem dữ liệu thuộc phạm vi của mình.

### 8.3. Mức ngoài thứ hai: báo cáo tiền đơn đã thanh toán

```sql
CREATE VIEW public.v_paid_sales_daily AS
SELECT
    (o.created_at AT TIME ZONE 'Asia/Ho_Chi_Minh')::date
        AS business_date,
    COUNT(*) AS paid_order_count,
    SUM(o.total_amount) AS paid_total_amount
FROM public.orders AS o
WHERE o.order_status = 'paid'
GROUP BY (o.created_at AT TIME ZONE 'Asia/Ho_Chi_Minh')::date;
```

```sql
SELECT business_date, paid_order_count, paid_total_amount
FROM public.v_paid_sales_daily
ORDER BY business_date DESC;
```

View thứ hai được tạo từ **cùng lược đồ khái niệm** nhưng có góc nhìn tổng hợp theo ngày. Dùng `AT TIME ZONE 'Asia/Ho_Chi_Minh'` làm rõ ngày theo múi giờ nghiệp vụ trong ví dụ. Tên `paid_total_amount` ở đây chỉ là **tổng tiền của các đơn có trạng thái `paid`**, chưa đủ định nghĩa doanh thu kế toán; hoàn tiền, thuế, giảm giá và ngoại tệ cần quy tắc riêng.

### 8.4. Mức trong: thêm cấu trúc hỗ trợ truy cập

```sql
CREATE INDEX idx_orders_customer_created
ON public.orders (customer_id, created_at DESC);
```

Chỉ mục này là ví dụ về lựa chọn liên quan đến **mức lưu trữ/truy cập bên trong**. Nó có thể hỗ trợ truy vấn lọc theo `customer_id` rồi sắp xếp `created_at`, nhưng có được sử dụng hay không còn phụ thuộc dữ liệu, thống kê và bộ tối ưu. Tạo chỉ mục không thêm trường dữ liệu nghiệp vụ và không đổi định nghĩa hai view.

Có thể quan sát kế hoạch dự kiến của một truy vấn mà **không thực thi** bằng:

```sql
EXPLAIN
SELECT order_id, created_at, total_amount
FROM public.orders
WHERE customer_id = 101
ORDER BY created_at DESC;
```

Với bảng nhỏ, PostgreSQL có thể chọn **sequential scan** dù chỉ mục đã được tạo. Đây không phải dấu hiệu “index không hoạt động”; cần đánh giá kế hoạch dựa trên dữ liệu và chi phí. Không kết luận hiệu năng chỉ từ việc tồn tại một chỉ mục.

### 8.5. Đối chiếu các thành phần

| Thành phần trong ví dụ | Mức mô tả chủ yếu | Vì sao |
|---|---|---|
| `v_support_orders` | Mức ngoài | Trình bày thông tin theo nhu cầu nhân viên hỗ trợ |
| `v_paid_sales_daily` | Mức ngoài | Tổng hợp dữ liệu theo yêu cầu báo cáo |
| `customers`, `orders`, PK/FK, constraint | Mức khái niệm | Mô hình logic và tính toàn vẹn dùng chung |
| `idx_orders_customer_created` | Mức trong | Tổ chức cấu trúc truy cập để hỗ trợ thực thi |
| Các trang, tệp và cách bố trí vật lý do DBMS quản lý | Mức trong | Cách dữ liệu được lưu và truy xuất |

Đây là **cách đối chiếu sư phạm**, không phải phân loại duy nhất của mọi đối tượng DBMS. Ví dụ, câu lệnh tạo index được biểu diễn trong DDL và lưu dưới dạng metadata, trong khi cấu trúc B-tree thực tế là cấu trúc truy cập nội bộ.

## 9. Những điều dễ nhầm lẫn

### 9.1. Ba mức mô tả khác kiến trúc ứng dụng ba tầng

| Kiến trúc ba mức mô tả dữ liệu | Kiến trúc ứng dụng ba tầng (*three-tier application*) |
|---|---|
| **External – conceptual – internal** | **Presentation – business logic – data** |
| Phân tách các cách **mô tả và ánh xạ** cùng một cơ sở dữ liệu | Phân tách **trách nhiệm triển khai** của giao diện, xử lý nghiệp vụ và truy cập dữ liệu |
| Có thể nằm trong phạm vi một DBMS và hệ sinh thái truy vấn | Có thể là các tiến trình/máy chủ/dịch vụ riêng |
| Mục tiêu chính: trừu tượng hóa, nhiều góc nhìn, độc lập dữ liệu | Mục tiêu chính: tổ chức ứng dụng, triển khai, bảo trì và mở rộng |

Chẳng hạn, ba máy chủ web–ứng dụng–database **không tương ứng một-một** với external–conceptual–internal. Cả ba mức mô tả có thể liên quan đến cùng một máy chủ cơ sở dữ liệu.

### 9.2. Ba mức mô tả khác ba giai đoạn thiết kế dữ liệu

Quy trình thiết kế thường nói tới **mô hình khái niệm → mô hình logic → mô hình vật lý**. Đây là các **giai đoạn hoặc sản phẩm thiết kế**, thường được dạy qua ERD, bảng quan hệ và phương án lưu trữ. Trong mô hình ANSI/SPARC, **conceptual schema** có nghĩa là mô tả logic tổng thể của cơ sở dữ liệu; nó không bắt buộc trùng hoàn toàn với **conceptual model** ở bước vẽ ERD của quy trình thiết kế. Phải đọc đúng ngữ cảnh khi gặp từ “conceptual”.

### 9.3. Lược đồ (schema) khác trạng thái dữ liệu (instance)

**Schema** mô tả cấu trúc và quy tắc. **Instance** là tập dữ liệu thực có tại một thời điểm. Việc thêm một đơn hàng mới thường thay đổi instance nhưng không thay đổi schema. Việc thêm cột hoặc tạo constraint làm thay đổi schema. Lớp ngoài có thể trả dữ liệu khác ở mỗi lần truy vấn dù định nghĩa view không đổi.

### 9.4. Không phải thay đổi nào cũng “vô hình”

Việc đổi chỉ mục có thể giữ nguyên giao diện nhưng làm thay đổi độ trễ và tải ghi. Việc đổi tên, kiểu hoặc nghĩa cột có thể làm đứt hợp đồng ở tầng ngoài. Dữ liệu đang bị khóa bởi giao dịch, cấu hình quyền, tối ưu hóa DBMS và thời gian migration cũng ảnh hưởng đến trải nghiệm người dùng. Mô hình ba mức cung cấp **mục tiêu phân tách**, chứ không phải cam kết rằng mọi thay đổi đều không gây tác động.

## 10. Cách ứng dụng tư duy ba mức trong thiết kế và vận hành

Khi thiết kế một chức năng truy cập cơ sở dữ liệu, có thể kiểm tra tuần tự:

1. **Xác định người dùng và mục đích.** Nhóm nào cần dữ liệu, ở độ chi tiết nào, được phép xem đến đâu? Đây là câu hỏi của **mức ngoài**.
2. **Xác định mô hình logic chung.** Các thực thể, trường, khóa, quy tắc toàn vẹn và quan hệ là gì? Tránh thiết kế một bản sao bảng riêng chỉ vì mỗi màn hình có cách trình bày khác nhau.
3. **Định nghĩa ánh xạ.** View, truy vấn, API hay lớp biến đổi nào cung cấp đúng hợp đồng dữ liệu cho từng người dùng?
4. **Đánh giá lưu trữ và truy cập.** Tần suất đọc/ghi, kích thước dữ liệu và dạng truy vấn có yêu cầu chỉ mục, phân vùng hoặc chiến lược lưu trữ cụ thể không?
5. **Kiểm tra tác động thay đổi.** Khi thay mức trong, xác nhận kết quả logic giữ nguyên và hiệu năng chấp nhận được. Khi thay mức khái niệm, xác nhận các góc nhìn và API vẫn trả dữ liệu đúng tên, kiểu **và ngữ nghĩa**.
6. **Kiểm tra toàn vẹn và bảo mật.** Kiểm soát quyền truy cập độc lập với cách trình bày; kiểm chứng constraint, giao dịch, xử lý đồng thời và quy trình migration phù hợp.

Đối với kho dữ liệu, tư duy tương tự giúp tách các **góc nhìn phục vụ báo cáo** khỏi **mô hình dữ liệu dùng chung** và **các quyết định lưu trữ/tối ưu truy vấn**. Tuy nhiên, những hệ thống phân tán hoặc NoSQL có thể có cơ chế metadata và ánh xạ khác với DBMS quan hệ; không cần ép mọi sản phẩm vào đúng một triển khai ANSI/SPARC.

## 11. Bài tập vận dụng

**Tình huống:** Một ứng dụng thương mại điện tử lưu bảng `orders`. Bộ phận hỗ trợ chỉ cần mã đơn, khách hàng và trạng thái. Nhóm tài chính cần tổng tiền của các đơn đã thanh toán theo ngày. DBA phát hiện truy vấn lịch sử đơn theo khách đang chậm.

**Yêu cầu:**

1. Chỉ ra góc nhìn nào thuộc **mức ngoài**, phần nào thuộc **mức khái niệm**, phần nào thuộc **mức trong**.
2. Đề xuất một phép ánh xạ ngoài–khái niệm cho nhóm hỗ trợ và một phép ánh xạ cho nhóm tài chính.
3. DBA thêm B-tree index trên `(customer_id, created_at)`. Đây là loại thay đổi nào? Những gì cần xác minh sau thay đổi?
4. Thiết kế logic đổi `customer_name` thành `given_name` và `family_name`. Làm sao giúp giao diện hỗ trợ tiếp tục hiển thị tên đầy đủ mà không sửa ngay mã ứng dụng?
5. Một nhà phát triển nói: “Tạo SQL view là đủ để ngăn nhân viên hỗ trợ đọc mọi đơn hàng.” Nhận định này có đúng không?

<details>
<summary>Gợi ý đối chiếu</summary>

1. Hai màn hình/báo cáo là các góc nhìn **mức ngoài**. Bảng `orders`, `customers`, quan hệ PK/FK và constraint là **mức khái niệm**. Chỉ mục, tổ chức tệp/trang dữ liệu thuộc **mức trong**.
2. Góc nhìn hỗ trợ có thể `JOIN` `orders` với `customers` rồi chọn mã đơn, tên khách, trạng thái. Góc nhìn tài chính có thể lọc trạng thái `paid` và `GROUP BY` ngày nghiệp vụ để tính `COUNT`, `SUM`; phải xác nhận quy tắc tiền tệ và hoàn tiền.
3. Thêm index là thay đổi ở **mức trong**, minh họa độc lập dữ liệu **vật lý** nếu kết quả và lược đồ logic giữ nguyên. Cần quan sát kế hoạch truy vấn, độ trễ, dung lượng, chi phí ghi và ảnh hưởng triển khai.
4. Chỉnh lớp ánh xạ/view để tạo trường `customer_name` từ hai trường mới, duy trì tên, kiểu và ý nghĩa đầu ra. Lập kế hoạch migration để xử lý phụ thuộc view và kiểm thử. Đây là mục tiêu của độc lập dữ liệu **logic**.
5. **Không.** Cần cấp quyền đúng trên view/bảng, hạn chế quyền gốc và kiểm soát theo hàng hoặc theo ngữ cảnh khi cần; chỉ đổi hình thức hiển thị chưa tạo đủ ranh giới bảo mật.

</details>

## 12. Tổng kết

- **Mức ngoài (external):** nhiều góc nhìn được thiết kế cho người dùng và ứng dụng cụ thể.
- **Mức khái niệm (conceptual):** cấu trúc logic chung của cơ sở dữ liệu với thực thể/bảng, quan hệ, khóa và ràng buộc.
- **Mức trong (internal):** tổ chức dữ liệu và cấu trúc truy cập ở gần cách DBMS lưu trữ thực tế.
- **Ánh xạ ngoài–khái niệm** tạo ra góc nhìn; **ánh xạ khái niệm–trong** nối mô hình logic với cấu trúc lưu trữ.
- **Độc lập dữ liệu logic** hướng đến giữ ổn định các góc nhìn khi đổi cấu trúc logic; **độc lập dữ liệu vật lý** hướng đến giữ ổn định cấu trúc logic khi đổi cách lưu trữ.

Phân tách ba mức giúp ứng dụng bớt phụ thuộc vào chi tiết DBMS, hỗ trợ nhiều nhóm sử dụng chung dữ liệu và cung cấp khuôn khổ để đánh giá thay đổi. Khi triển khai thực tế, luôn phải kiểm tra tính tương thích, quyền truy cập, ngữ nghĩa dữ liệu và tác động hiệu năng.
