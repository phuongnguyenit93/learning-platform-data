# Lựa chọn cơ sở dữ liệu quan hệ hoặc phi quan hệ theo mô hình truy cập

> **Trọng tâm bài học:** Chọn mô hình lưu trữ từ các đường đọc/ghi và những quy tắc dữ liệu mà ứng dụng Python phải bảo vệ, không từ định dạng JSON hay nhãn SQL/NoSQL. **Nguyên tắc cốt lõi:** Phác thảo khóa, ranh giới giao dịch và truy vấn trước, rồi kiểm chứng tính đúng đắn, hiệu năng và khả năng vận hành của hệ cụ thể trước khi quyết định.

## Mục tiêu học tập

- Lập bảng đường truy cập với điều kiện lọc, thứ tự trả kết quả, độ mới và bất biến nghiệp vụ.
- Phân biệt mô hình quan hệ với tài liệu, khóa–giá trị, cột rộng và đồ thị bằng đơn vị đọc/ghi chủ đạo.
- Thiết kế khóa, chỉ mục và ranh giới nguyên tử cho một ví dụ đơn hàng; chỉ ra phần chưa được mô hình bảo vệ.
- Phân tích trường hợp dữ liệu nhúng tăng không giới hạn, cập nhật đồng thời và dữ liệu dẫn xuất bị chậm.
- Đề xuất phép thử có thể bác bỏ lựa chọn cơ sở dữ liệu thay vì khẳng định hiệu năng bằng khẩu hiệu.

## Bối cảnh và phạm vi

Một ứng dụng Python có thể lưu cùng một đơn hàng dưới dạng nhiều hàng trong các bảng, một tài liệu JSON hoặc một giá trị gắn với khóa. Điều quan trọng không phải cách biểu diễn nào trông ngắn hơn, mà là ứng dụng phải đọc gì, sửa gì, bảo vệ quy tắc nào và vận hành ra sao.

Trong chương Kết nối cơ sở dữ liệu, quyết định này đi trước việc chọn trình điều khiển, ORM hay chuỗi kết nối. Chọn sai mô hình có thể khiến một trang API phải đọc hàng nghìn bản ghi rồi lọc trong Python, hoặc khiến một thay đổi nghiệp vụ phải đồng bộ nhiều bản sao dữ liệu. Chọn đúng không loại bỏ việc thiết kế chỉ mục, giao dịch và kiểm thử, nhưng tạo nền tảng để thực hiện chúng rõ ràng hơn.

## Bắt đầu bằng hợp đồng truy cập dữ liệu

Mô hình truy cập là tập hợp những thao tác mà ứng dụng cần thực hiện lên dữ liệu, kèm điều kiện về kết quả, thời gian và tính đúng đắn. Câu “ứng dụng có dữ liệu người dùng và đơn hàng” chưa đủ để chọn cơ sở dữ liệu. Cần biết người dùng đọc đơn theo mã hay theo khoảng ngày, có lọc theo trạng thái không và hai yêu cầu đồng thời có được phép mua cùng món hàng cuối cùng hay không.

Với một cửa hàng nhỏ viết bằng Python, hãy lập bảng trước khi viết lớp repository:

| Thao tác | Dữ liệu cần trả hoặc sửa | Quy tắc cần giữ | Gợi ý thiết kế ban đầu |
| --- | --- | --- | --- |
| Xem chi tiết một đơn | Đơn, các dòng hàng, tên và giá lúc mua | Các dòng phải thuộc đơn tồn tại | Khóa chính của đơn; quan hệ hoặc tài liệu đơn chứa dòng hàng |
| Xem lịch sử của một khách | Các đơn của khách, mới nhất trước | Không bỏ sót hoặc lặp trang vì cách phân trang thiếu ổn định | Chỉ mục theo khách và khóa sắp xếp |
| Đặt hàng | Tồn kho, đơn và dòng hàng | Không âm kho; đơn không được lưu dở dang | Giao dịch bao phủ những dữ liệu phải thay đổi cùng nhau |
| Báo cáo doanh thu | Doanh thu theo ngày và mặt hàng | Định nghĩa rõ đơn nào được tính | Truy vấn tổng hợp hoặc dữ liệu báo cáo có quy trình cập nhật |
| Xem danh mục sản phẩm | Thuộc tính khác nhau giữa các loại sản phẩm | Kiểu và đơn vị của từng thuộc tính phải hợp lệ | Cột thông thường kết hợp cấu trúc linh hoạt hoặc tài liệu |

Một phiếu mô tả truy cập hữu ích còn trả lời:

- **Điều kiện tìm kiếm:** khóa chính, nhiều bộ lọc, tìm kiếm quan hệ, hay duyệt liên kết nhiều bước?
- **Lượng dữ liệu thực sự chạm tới:** mỗi yêu cầu trả 20 đơn nhưng có thể phải quét bao nhiêu đơn để tìm ra chúng?
- **Nhịp ghi và điểm nóng:** ghi trải đều hay nhiều tác vụ cùng sửa một mặt hàng, tài khoản hoặc bộ đếm?
- **Ranh giới nguyên tử:** những thay đổi nào phải cùng thành công hoặc cùng bị hủy?
- **Độ mới:** kết quả được phép chậm hơn dữ liệu nguồn bao lâu? Đọc sau khi vừa ghi có phải thấy ngay thay đổi không?
- **Đời sống dữ liệu:** cần lưu lâu, xóa theo thời hạn, phục hồi theo thời điểm hay xuất cho hệ thống khác?
- **Năng lực vận hành:** đội có thể sao lưu, khôi phục, theo dõi và nâng cấp hệ thống nào?

Tách **yêu cầu đã biết** khỏi **giả định cần đo**. Chẳng hạn, “không được bán quá tồn kho” là quy tắc nghiệp vụ; “sau này có thể có một triệu người dùng” chưa phải bằng chứng rằng hiện tại cần phân mảnh dữ liệu.

### Sơ đồ lựa chọn ứng viên để kiểm chứng

```mermaid
flowchart TD
    A["Liệt kê đường đọc, ghi và bất biến"] --> B{"Nhiều phép kết hợp hoặc bất biến xuyên thực thể?"}
    B -->|Có| C["Phác thảo mô hình quan hệ"]
    B -->|Không nổi trội| D{"Đơn vị truy cập chủ đạo là gì?"}
    D -->|Cụm hữu hạn theo mã| E["Đánh giá tài liệu hoặc khóa–giá trị"]
    D -->|Phạm vi theo phân vùng hoặc duyệt cạnh| F["Đánh giá cột rộng hoặc đồ thị"]
    C --> G["Viết truy vấn và thử ràng buộc, biên, tải"]
    E --> G
    F --> G
    G --> H{"Đúng nghiệp vụ, đủ nhanh và vận hành được?"}
    H -->|Có| I["Ghi quyết định và điều kiện xem xét lại"]
    H -->|Không| A
```

Sơ đồ chỉ chọn ứng viên thử nghiệm, không loại trừ khả năng mô hình quan hệ vẫn đáp ứng tốt đường đọc theo mã hoặc truy vấn phạm vi. Ở mỗi nhánh, giữ một phương án đơn giản làm đối chứng và kiểm tra khả năng của hệ cụ thể, không suy tính năng chỉ từ tên nhóm.

## Mô hình quan hệ: kết hợp linh hoạt và ràng buộc tường minh

Cơ sở dữ liệu quan hệ biểu diễn dữ liệu bằng các quan hệ, thường được thao tác dưới dạng bảng. Khóa chính nhận diện hàng; khóa ngoại biểu diễn tham chiếu; các ràng buộc như `UNIQUE`, `NOT NULL` và `CHECK` giúp bảo vệ tính hợp lệ. SQL cho phép kết hợp, lọc và tổng hợp dữ liệu theo nhiều góc nhìn.

Một thiết kế ban đầu cho cửa hàng có thể gồm:

```text
customers(id, name)
products(id, name, stock)
orders(id, customer_id, status, created_at)
order_items(order_id, product_id, quantity, unit_price)
```

Giá trong `order_items` là **giá tại lúc mua**, không nhất thiết là giá hiện tại của sản phẩm. Đây là dữ liệu lịch sử có ý nghĩa riêng, không phải sự trùng lặp cần xóa bằng mọi giá. Tương tự, nếu cần giữ địa chỉ giao hàng lịch sử thì việc chỉ tham chiếu địa chỉ hiện tại của khách là chưa đủ.

### Khi mô hình này phát huy thế mạnh

- Nhiều thực thể liên quan với nhau và được đọc theo nhiều hướng: đơn theo khách, khách theo mặt hàng, doanh thu theo ngày.
- Quy tắc nghiệp vụ cần ràng buộc xuyên dữ liệu: mã duy nhất, tham chiếu hợp lệ, nhiều thay đổi cùng thành công.
- Cần truy vấn tổng hợp hoặc báo cáo chưa được xác định hết từ đầu.
- Đội phát triển muốn một nguồn dữ liệu chuẩn trước khi thêm hệ thống chuyên dụng.

Chuẩn hóa giúp tránh phải cập nhật một thông tin hiện tại ở nhiều nơi. Đổi lại, một đường đọc có thể cần phép nối. Phép nối không tự động là chậm: chi phí còn phụ thuộc số hàng, chỉ mục, điều kiện lọc và kế hoạch thực thi. Đọc tất cả các bảng vào Python rồi ghép bằng vòng lặp thường không phải giải pháp thay thế hợp lý.

Giao dịch quan hệ cũng không tự giải quyết mọi tình huống đồng thời. Ví dụ, quy trình “đọc tồn kho, kiểm tra trong Python rồi ghi lại tồn kho” có thể tạo tranh chấp. Cần thiết kế cập nhật có điều kiện, mức cô lập và chiến lược thử lại phù hợp. Giao dịch chỉ bao phủ phạm vi mà hệ quản trị cam kết; nó không tự bao gồm việc gửi email hay gọi cổng thanh toán bên ngoài.

### SQLite và cơ sở dữ liệu có máy chủ

SQLite là một cơ sở dữ liệu quan hệ nhúng, không phải một loại NoSQL vì dữ liệu nằm trong file. Nó phù hợp cho công cụ dòng lệnh, ứng dụng cục bộ, bộ dữ liệu đóng gói và một số dịch vụ có tải ghi phù hợp. Nó không chỉ dành cho bản thử nghiệm, nhưng các lượt ghi vẫn phải được điều phối theo cơ chế khóa của SQLite; thêm nhiều worker không làm tăng tuyến tính khả năng ghi đồng thời.

Một hệ quản trị có máy chủ như PostgreSQL có thể phù hợp hơn khi nhiều tiến trình hoặc nhiều máy ứng dụng cần cùng truy cập một nguồn dữ liệu, có nhiều tác vụ ghi đồng thời và cần công cụ quản trị tập trung. Đổi lại là kết nối mạng, tài khoản, vận hành máy chủ, sao lưu và quản lý pool kết nối. Đây là lựa chọn triển khai bên trong nhóm quan hệ, không phải quyết định quan hệ hay phi quan hệ.

## Phi quan hệ không phải một mô hình duy nhất

Tên gọi phi quan hệ gom nhiều thiết kế với khả năng rất khác nhau. Không nên đánh giá một hệ khóa–giá trị, một kho tài liệu và một cơ sở dữ liệu đồ thị như cùng một sản phẩm. Tính nguyên tử, giao dịch, nhất quán và truy vấn phải được kiểm tra theo hệ cụ thể, cấu hình cụ thể và phạm vi thao tác.

### Tài liệu: đọc và sửa theo một cụm dữ liệu

Kho tài liệu thường lưu một đối tượng có cấu trúc, gồm trường đơn, đối tượng con và danh sách. Nếu màn hình thường đọc một đơn cùng toàn bộ dòng hàng, một tài liệu đơn có thể gần với đơn vị truy cập:

```json
{
  "order_id": "O-1001",
  "customer_id": "C-01",
  "status": "paid",
  "items": [
    {"product_id": "P-01", "name_at_purchase": "Sổ tay", "quantity": 2, "unit_price_vnd": 45000},
    {"product_id": "P-02", "name_at_purchase": "Bút", "quantity": 1, "unit_price_vnd": 12000}
  ]
}
```

Việc nhúng `items` hợp lý khi danh sách có kích thước được kiểm soát và được đọc hoặc thay đổi cùng đơn. Ngược lại, nhúng toàn bộ lịch sử đơn hàng vào một tài liệu khách hàng có thể khiến tài liệu tăng không giới hạn, bị nhiều yêu cầu cùng sửa và khó phân trang.

Các thuộc tính khác nhau giữa các nhóm sản phẩm cũng có thể hợp với tài liệu. Tuy nhiên, “linh hoạt lược đồ” không có nghĩa là “không có lược đồ”: ứng dụng vẫn phải kiểm tra dữ liệu và xử lý bản ghi cũ khi thêm, đổi kiểu hoặc đổi nghĩa của trường. Những hệ có kiểm tra lược đồ phía cơ sở dữ liệu cũng cần được cấu hình đúng.

Một số kho tài liệu hỗ trợ giao dịch nhiều tài liệu và truy vấn kết hợp. Vì vậy, không thể kết luận rằng mọi NoSQL đều không có ACID hay không có phép nối. Điều cần hỏi là tính năng đó có bao phủ đúng dữ liệu của ứng dụng không, có chi phí gì và có làm mất ưu thế của cách mô hình hóa ban đầu không.

### Khóa–giá trị: truy cập bằng một khóa đã biết

Ví dụ về đường đọc phù hợp là lấy cấu hình theo `tenant_id` hoặc lấy kết quả đã tính theo một khóa cache. Nếu nghiệp vụ thường bắt đầu bằng một khóa xác định và lấy gần như nguyên giá trị, mô hình này có thể đơn giản và hiệu quả.

Nó kém thuận tiện khi yêu cầu chính là “tìm mọi khách ở một khu vực, mua nhóm sản phẩm A nhưng chưa mua B trong một khoảng ngày”. Tự xây nhiều bảng tra cứu phụ có thể biến phần đơn giản thành một hệ chỉ mục do ứng dụng phải duy trì.

Cần phân biệt sử dụng làm **cache** với sử dụng làm **nguồn dữ liệu chuẩn**. Một cache có thể cho phép mất dữ liệu và tạo lại; nguồn dữ liệu chuẩn cần đáp ứng yêu cầu về độ bền, sao lưu và phục hồi. Không suy các đặc tính này chỉ từ nhãn khóa–giá trị.

### Cột rộng: thiết kế quanh khóa phân vùng và đường đọc

Các hệ cột rộng thường phù hợp với những đường đọc đã biết, chẳng hạn lấy sự kiện của một thiết bị trong một khoảng thời gian. Khóa phân vùng quyết định dữ liệu được đặt và truy cập ở đâu; khóa sắp xếp trong phân vùng giúp truy vấn phạm vi.

Đổi lại, cách chọn khóa trở thành một phần quan trọng của thiết kế ứng dụng. Chọn khóa có ít giá trị hoặc một khách hàng quá lớn có thể tạo điểm nóng. Chia theo thiết bị và khoảng thời gian có thể giới hạn kích thước phân vùng, nhưng cũng có thể buộc một truy vấn phải đọc nhiều phân vùng. Không dùng một khóa duy nhất cho mọi thiết bị chỉ vì tiện đọc toàn bộ dữ liệu.

### Đồ thị: quan hệ nhiều bước là công việc chính

Nếu câu hỏi cốt lõi là duyệt mạng quan hệ, như tìm đường nối hoặc khảo sát nhiều lớp phụ thuộc, mô hình đỉnh–cạnh có thể diễn đạt trực tiếp hơn. Có khóa ngoại trong ứng dụng chưa đủ để cần cơ sở dữ liệu đồ thị: phần lớn hệ quản trị quan hệ đã xử lý tốt nhiều quan hệ thông thường.

Kho tìm kiếm, hệ chuỗi thời gian và kho phân tích cũng giải quyết các kiểu truy cập chuyên biệt. Chúng có thể bổ sung cho nguồn dữ liệu nghiệp vụ, nhưng không nên được thêm vào chỉ vì dữ liệu có văn bản, thời gian hoặc nhu cầu làm một báo cáo.

## So sánh bằng đường truy cập, không bằng khẩu hiệu

| Câu hỏi thiết kế | Mô hình quan hệ | Mô hình phi quan hệ phù hợp có thể đem lại | Điều phải kiểm chứng |
| --- | --- | --- | --- |
| Cần kết hợp dữ liệu theo nhiều chiều mới? | SQL và quan hệ thường thuận tiện | Một số hệ có truy vấn phong phú; hệ khác cần dữ liệu chuẩn bị trước | Truy vấn có được hỗ trợ hiệu quả hay phải quét/ghép trong ứng dụng? |
| Chủ yếu đọc một cụm đối tượng theo mã? | Có thể dùng một hoặc vài bảng có chỉ mục | Tài liệu hoặc khóa–giá trị có thể giảm số lần truy cập | Kích thước cụm có tăng không giới hạn không? |
| Nhiều dữ liệu phải cùng đúng khi ghi? | Giao dịch và ràng buộc thường là nền tảng phù hợp | Một số hệ có giao dịch theo khóa, tài liệu hoặc nhiều thực thể | Ranh giới nguyên tử, mức cô lập và xử lý xung đột là gì? |
| Mẫu ghi lớn và phân tán? | Vẫn có thể phục vụ tốt tùy tải và kiến trúc | Một số thiết kế tối ưu phân vùng cho mẫu truy cập xác định | Khóa phân vùng, điểm nóng, truy vấn xuyên phân vùng, chi phí vận hành |
| Lược đồ thay đổi? | Có migration; có thể có kiểu dữ liệu linh hoạt | Tài liệu cho phép các bản ghi khác cấu trúc | Cách đọc bản ghi cũ và kiểm soát chất lượng dữ liệu |
| Đội cần vận hành đơn giản? | Một hệ quen thuộc có thể đủ | Dịch vụ được quản lý có thể giảm một phần công việc | Khôi phục, giám sát, giới hạn dịch vụ và chi phí thực tế |

ACID và khả năng mở rộng không phải hai nhãn loại trừ nhau. Tương tự, quan hệ/phi quan hệ không đồng nghĩa với mạnh/yếu về nhất quán. Trong một hệ phân tán, phải nêu cụ thể đọc từ đâu, khi nào bản ghi mới trở nên nhìn thấy, khi xảy ra phân vùng mạng hệ tiếp tục phục vụ thao tác nào và với cam kết nào. Câu “chọn hai trong ba CAP” không đủ để quyết định cơ sở dữ liệu cho một API.

## Sản phẩm mẫu: Ví dụ hoàn chỉnh cho lịch sử đơn hàng

**Bối cảnh và đầu vào:** Một CLI nội bộ cần ghi khách C-01, đơn đã thanh toán O-1001 và hai dòng hàng: 2 sổ tay giá 45.000 VND, 1 bút giá 12.000 VND. Đường đọc là tối đa 20 đơn đã thanh toán của một khách, mới nhất trước; nếu trùng thời điểm thì phân xử bằng mã đơn. Sau lần ghi hợp lệ, CLI thử ghi một đơn khác có số lượng bằng 0 để kiểm tra ranh giới rollback.

**Đầu ra cần nghiệm thu:** O-1001 có tổng 102.000 VND; đơn không hợp lệ O-BAD không tồn tại sau thất bại, trong khi O-1001 đã commit vẫn còn. Đây là dữ liệu giả trong bộ nhớ để làm lộ yêu cầu về quan hệ, ràng buộc và truy vấn, không phải phép đo hiệu năng và không cần dịch vụ bên ngoài. Lưu đoạn mã thành một tệp Python và chạy bằng Python có thư viện chuẩn `sqlite3`; không cần cài gói hoặc mở máy chủ cơ sở dữ liệu.

```python
import sqlite3

connection = sqlite3.connect(":memory:")
# Bật trước khi bắt đầu giao dịch; SQLite cần bật kiểm tra khóa ngoại
# trên từng kết nối được sử dụng.
connection.execute("PRAGMA foreign_keys = ON")

try:
    connection.executescript("""
        CREATE TABLE customers (
            id TEXT PRIMARY KEY,
            name TEXT NOT NULL
        );
        CREATE TABLE orders (
            id TEXT PRIMARY KEY,
            customer_id TEXT NOT NULL REFERENCES customers(id),
            created_at TEXT NOT NULL,
            status TEXT NOT NULL CHECK (status IN ('draft', 'paid', 'cancelled'))
        );
        CREATE TABLE order_items (
            order_id TEXT NOT NULL REFERENCES orders(id),
            product_id TEXT NOT NULL,
            quantity INTEGER NOT NULL CHECK (quantity > 0),
            unit_price_vnd INTEGER NOT NULL CHECK (unit_price_vnd >= 0),
            PRIMARY KEY (order_id, product_id)
        );
        CREATE INDEX orders_by_customer_time
            ON orders(customer_id, created_at, id);
    """)

    # Khối này commit khi thành công, rollback nếu có ngoại lệ.
    with connection:
        connection.execute(
            "INSERT INTO customers (id, name) VALUES (?, ?)",
            ("C-01", "Khách mẫu"),
        )
        connection.execute(
            """INSERT INTO orders (id, customer_id, created_at, status)
               VALUES (?, ?, ?, ?)""",
            ("O-1001", "C-01", "2025-01-15T09:00:00Z", "paid"),
        )
        connection.executemany(
            """INSERT INTO order_items
               (order_id, product_id, quantity, unit_price_vnd)
               VALUES (?, ?, ?, ?)""",
            [
                ("O-1001", "P-01", 2, 45000),
                ("O-1001", "P-02", 1, 12000),
            ],
        )

    rows = connection.execute(
        """SELECT o.id, o.created_at,
                  SUM(i.quantity * i.unit_price_vnd) AS total_vnd
           FROM orders AS o
           JOIN order_items AS i ON i.order_id = o.id
           WHERE o.customer_id = ? AND o.status = ?
           GROUP BY o.id, o.created_at
           ORDER BY o.created_at DESC, o.id DESC
           LIMIT ?""",
        ("C-01", "paid", 20),
    ).fetchall()
    print(rows)

    # Nhánh biên độc lập: đơn hợp lệ phía trên đã commit.
    try:
        with connection:
            connection.execute(
                """INSERT INTO orders (id, customer_id, created_at, status)
                   VALUES (?, ?, ?, ?)""",
                ("O-BAD", "C-01", "2025-01-15T10:00:00Z", "paid"),
            )
            connection.execute(
                """INSERT INTO order_items
                   (order_id, product_id, quantity, unit_price_vnd)
                   VALUES (?, ?, ?, ?)""",
                ("O-BAD", "P-03", 0, 12000),
            )
    except sqlite3.IntegrityError:
        bad_count = connection.execute(
            "SELECT COUNT(*) FROM orders WHERE id = ?", ("O-BAD",)
        ).fetchone()[0]
        good_count = connection.execute(
            "SELECT COUNT(*) FROM orders WHERE id = ?", ("O-1001",)
        ).fetchone()[0]
        assert bad_count == 0 and good_count == 1
        print("Rollback đúng: không có O-BAD, vẫn có O-1001")
    else:
        raise AssertionError("Ràng buộc số lượng chưa chặn dữ liệu sai")
finally:
    connection.close()
```

Kết quả mong đợi:

```text
[('O-1001', '2025-01-15T09:00:00Z', 102000)]
Rollback đúng: không có O-BAD, vẫn có O-1001
```

Ví dụ chọn số nguyên VND để không dùng số thực nhị phân cho tiền. Mốc thời gian là chuỗi UTC theo cùng một định dạng chỉ nhằm giữ ví dụ nhỏ; ứng dụng thật cần quy ước thời gian nhất quán và kiểu lưu trữ phù hợp với hệ được chọn. Các giá trị truy vấn đi qua tham số, không ghép chuỗi từ đầu vào của người dùng.

Từ đoạn mã, có thể thấy các quyết định sau:

1. Khóa ngoại giữ cho một đơn không tham chiếu khách không tồn tại và một dòng hàng không tham chiếu đơn không tồn tại.
2. Giao dịch ghi khách, đơn và dòng hàng như một đơn vị. `with connection` quản lý commit/rollback, không thay cho việc đóng kết nối ở `finally`.
3. Cặp `(order_id, product_id)` giả định một sản phẩm chỉ có một dòng trong mỗi đơn. Nếu cùng sản phẩm được tách dòng do biến thể hoặc chính sách giá, mô hình phải thay đổi, chẳng hạn thêm `line_id`.
4. Chỉ mục bắt đầu bằng `customer_id` xuất phát từ đường đọc lịch sử của một khách. Nó không mặc nhiên tối ưu báo cáo doanh thu trên mọi khách.
5. Ví dụ chưa mô hình hóa sản phẩm và tồn kho; nó không chứng minh quy tắc chống bán quá kho. Muốn chứng minh quy tắc đó phải thêm dữ liệu, giao dịch và kiểm thử cạnh tranh tương ứng.

**Phân tích nhánh ngoại lệ:** `quantity = 0` vi phạm `CHECK`, ngoại lệ thoát khỏi khối `with connection` bên trong nên cả đơn O-BAD vừa chèn bị rollback, không chỉ dòng hàng sai. Khối `except` đặt bên ngoài khối giao dịch để không nuốt lỗi rồi vô tình commit một đơn rỗng. Lần commit trước đó của O-1001 không bị hủy. Kiểm tra này xác nhận phạm vi nguyên tử của ví dụ, chưa chứng minh xử lý tồn kho hay truy cập đồng thời.

### Cùng một đường đọc với tài liệu

Ở dạng tài liệu đơn phía trên, tính tổng một đơn là thao tác bên trong cụm dữ liệu:

```python
order = {
    "order_id": "O-1001",
    "customer_id": "C-01",
    "items": [
        {"product_id": "P-01", "quantity": 2, "unit_price_vnd": 45000},
        {"product_id": "P-02", "quantity": 1, "unit_price_vnd": 12000},
    ],
}

total_vnd = sum(
    item["quantity"] * item["unit_price_vnd"]
    for item in order["items"]
)
assert total_vnd == 102000
```

Đây chỉ là minh họa cấu trúc bằng `dict`, không phải một kho tài liệu có lưu trữ bền vững, chỉ mục hay giao dịch. Nó cho thấy lợi ích khi dữ liệu được đọc cùng nhau, nhưng chưa giải quyết lịch sử khách hàng, thống kê theo sản phẩm hoặc tồn kho dùng chung giữa nhiều đơn. Những đường truy cập đó cần thiết kế riêng trong cơ sở dữ liệu thực, không được suy ra từ việc đoạn Python ngắn hơn.

## Ranh giới dữ liệu quyết định chi phí của mỗi lựa chọn

Xét ba thay đổi nghiệp vụ để kiểm tra thiết kế thay vì chỉ đánh giá màn hình ban đầu.

**Đổi tên khách hàng.** Nếu mỗi đơn chứa tên khách hiện tại để tránh truy vấn thêm, đổi tên có thể phải sửa nhiều tài liệu. Nếu trường đó mang nghĩa “tên lúc mua”, không nên tự động cập nhật. Trước khi bàn chuẩn hóa hay phi chuẩn hóa, phải phân biệt dữ liệu hiện tại với ảnh chụp lịch sử.

**Trừ tồn kho khi đặt hàng.** Một tài liệu đơn chứa dòng hàng không tự bảo vệ tồn kho nằm ở tài liệu sản phẩm. Có thể cần giao dịch nhiều thực thể hoặc một quy trình đặt giữ hàng được thiết kế rõ. Với mô hình quan hệ, có thể dùng một cập nhật có điều kiện trong giao dịch, nhưng vẫn phải xử lý trường hợp không đủ hàng, xung đột và yêu cầu gửi lại.

**Thêm báo cáo mới.** Nếu dữ liệu được tổ chức để lấy sự kiện theo từng thiết bị, báo cáo trên tất cả thiết bị có thể cần đọc nhiều phân vùng. Đó không nhất thiết là lỗi nếu báo cáo chạy nền và được phép chậm, nhưng không thể coi chi phí ấy bằng một truy vấn theo khóa.

### Dữ liệu trùng lặp cần chủ sở hữu

Phi chuẩn hóa có thể giảm chi phí đọc bằng cách ghi sẵn dữ liệu cần hiển thị hoặc kết quả tổng hợp. Mỗi bản sao bổ sung kéo theo những câu hỏi:

- Đâu là dữ liệu nguồn, đâu là bản dẫn xuất có thể tạo lại?
- Cập nhật nguồn và bản sao có cùng giao dịch được không?
- Nếu cập nhật bản sao thất bại, cơ chế thử lại và đối soát là gì?
- Người dùng được phép thấy dữ liệu cũ trong bao lâu?
- Cùng một thay đổi được xử lý hai lần có tạo ra kết quả sai không?

Nếu thêm một kho tìm kiếm hoặc cache vào ứng dụng Python, không nên ghi nguồn chính và nguồn phụ một cách ngây thơ rồi giả định cả hai luôn thành công. Khi thật sự cần, có thể thiết kế hàng đợi cập nhật hoặc mẫu outbox với xử lý lặp an toàn. Tuy nhiên, bài toán đơn giản thường được phục vụ tốt hơn bằng một cơ sở dữ liệu, chỉ mục đúng và một đường đọc rõ ràng.

## Ra quyết định và kiểm chứng trong bối cảnh ứng dụng Python

Có thể sử dụng quy trình ngắn sau:

1. **Liệt kê đường đọc/ghi quan trọng.** Ưu tiên thao tác xảy ra thường xuyên, thao tác quyết định tiền hoặc trạng thái nghiệp vụ và báo cáo khó thực hiện.
2. **Xác định điều không được vi phạm.** Ví dụ: không âm kho, mã đơn duy nhất, một yêu cầu gửi lại không tạo đơn thứ hai. Đừng thay bằng yêu cầu mơ hồ “cần nhất quán mạnh”.
3. **Phác thảo hai mô hình khả thi.** Ghi bảng, khóa, quan hệ; hoặc tài liệu, khóa phân vùng, dữ liệu nhúng và dữ liệu tham chiếu. Viết truy vấn dự kiến cho từng đường quan trọng.
4. **Ước lượng tải và tăng trưởng.** Dùng số bản ghi, kích thước, số yêu cầu đồng thời, tỉ lệ đọc/ghi và phân bố khóa. Trung bình thấp vẫn có thể có một khóa rất nóng.
5. **Làm thử phần khó nhất.** Kiểm tra giao dịch, truy vấn và khôi phục, không chỉ thêm một bản ghi rồi đọc lại theo mã.
6. **Chọn phương án ít phức tạp nhất đáp ứng bằng chứng.** Ghi rõ điều kiện nào trong tương lai sẽ khiến đội xem xét lại, không triển khai sẵn mọi phương án.

### Đo điều gì trong bản thử?

Bản thử phải dùng phân bố dữ liệu và truy vấn gần với dự kiến: khách có ít và nhiều đơn, trang đầu và trang sâu, ghi trên nhiều khóa và ghi vào một khóa nóng. Đo độ trễ theo phân vị như p95, số hàng hoặc tài liệu phải đọc, thông lượng, mức sử dụng tài nguyên và chi phí lưu trữ/chỉ mục. Một trung bình duy nhất có thể che các yêu cầu rất chậm.

Dùng kế hoạch thực thi và số liệu của hệ quản trị để xác định truy vấn có dùng chỉ mục phù hợp không. Thử thêm chỉ mục phải đi kèm đo chi phí ghi, dung lượng và thời gian bảo trì. Không tuyên bố một họ cơ sở dữ liệu nhanh hơn chỉ dựa trên dữ liệu nhỏ, dữ liệu đã nằm hết trong bộ nhớ hoặc hai mô hình được thiết kế không tương xứng.

Ngoài hiệu năng, kiểm thử:

- Hai yêu cầu cùng cập nhật dữ liệu có giữ được bất biến không?
- Yêu cầu gửi lại sau timeout có tạo bản ghi trùng không?
- Đọc sau ghi, đọc từ bản sao hoặc từ cache có đáp ứng đúng cam kết không?
- Khi có bản ghi cũ thiếu trường mới, ứng dụng còn đọc được không?
- Bản sao lưu có khôi phục được và dữ liệu khôi phục có đáp ứng mục tiêu của đội không?

### Trình điều khiển và ORM là lớp tích hợp, không phải tiêu chí thay thế

Ứng dụng Python cần thư viện phù hợp với hệ quản trị và cách chạy: công cụ CLI, WSGI đồng bộ, ASGI bất đồng bộ hay tác vụ nền. Kiểm tra trình điều khiển có được duy trì, có hỗ trợ kiểu dữ liệu, timeout, giao dịch và cách truy cập đồng thời cần thiết không.

Một API bất đồng bộ không biến truy vấn quét lớn thành truy vấn rẻ. Gọi trình điều khiển đồng bộ trực tiếp trên vòng lặp sự kiện có thể chặn các tác vụ khác; chọn thư viện và cách tích hợp phải theo mô hình thực thi thực tế. Số worker của máy chủ web và tác vụ nền cũng ảnh hưởng tổng số kết nối mở tới cơ sở dữ liệu.

ORM có thể hỗ trợ ánh xạ, truy vấn và migration, nhưng không xóa khác biệt giữa các hệ. Cần quan sát truy vấn sinh ra, tránh kiểu một truy vấn lấy danh sách rồi một truy vấn cho từng phần tử và không giả định một cấu trúc dữ liệu Python có thể chuyển nguyên vẹn sang mọi backend mà giữ nguyên hiệu năng hoặc tính đúng đắn.

### Một kết luận có thể bảo vệ được

Với cửa hàng đã mô tả, lựa chọn khởi đầu hợp lý là cơ sở dữ liệu quan hệ: đơn hàng, khách, dòng hàng và tồn kho có quan hệ rõ; đặt hàng cần giao dịch; báo cáo có thể thay đổi. Công cụ chạy cục bộ, ít ghi đồng thời có thể dùng SQLite. Dịch vụ nhiều tiến trình hoặc nhiều máy với nhu cầu ghi đồng thời cao hơn có thể chọn hệ có máy chủ sau khi kiểm chứng tải.

Các thuộc tính sản phẩm đa dạng chưa đủ để tách ngay một kho tài liệu. Có thể đánh giá cấu trúc quan hệ kèm trường linh hoạt nếu hệ được chọn hỗ trợ, hoặc một mô hình thuộc tính có kiểm soát. Chỉ thêm kho chuyên dụng khi truy vấn và phép đo cho thấy lợi ích vượt chi phí đồng bộ, vận hành và khôi phục nhiều hệ.

Ngược lại, nếu sản phẩm chủ yếu là API lấy hồ sơ cấu hình độc lập theo mã, mỗi hồ sơ có cấu trúc con thay đổi, ít truy vấn kết hợp và không có bất biến xuyên hồ sơ, kho tài liệu có thể là lựa chọn rõ ràng hơn. Kết luận thay đổi vì mô hình truy cập thay đổi, không vì ứng dụng viết bằng Python hay trả JSON.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
| --- | --- | --- |
| Chọn kho tài liệu chỉ vì API trả JSON | Nhầm định dạng trao đổi với mô hình lưu trữ; các đường báo cáo và ràng buộc xuyên thực thể chưa được xét | Liệt kê đọc/ghi, phác cả bảng lẫn tài liệu rồi viết truy vấn cho từng đường; JSON có thể được tạo từ kết quả SQL |
| Nhúng mọi đơn vào một tài liệu khách | Tối ưu một lần đọc nhưng lịch sử tăng không giới hạn, phân trang khó và nhiều lượt ghi tranh chấp cùng tài liệu | Lưu mỗi đơn độc lập, lập chỉ mục theo khách và thời gian; chỉ nhúng danh sách con có giới hạn rõ như dòng hàng của một đơn |
| Coi “linh hoạt lược đồ” là không cần kiểm tra dữ liệu | Bản ghi cũ và mới có thể khác kiểu, thiếu trường hoặc sai đơn vị; mã đọc dễ hỏng | Quy định trường bắt buộc, kiểu và đơn vị; kiểm tra ở biên ghi và bằng tính năng của hệ nếu có; thiết kế cách đọc hoặc chuyển đổi bản ghi cũ |
| Đọc tồn kho vào Python rồi ghi lại sau khi so sánh | Hai yêu cầu có thể cùng thấy số lượng còn đủ; chỉ có giao dịch nhưng quy trình kiểm tra sai vẫn có thể bán quá kho | Dùng cập nhật có điều kiện trong giao dịch, chẳng hạn `UPDATE products SET stock = stock - ? WHERE id = ? AND stock >= ?`; kiểm tra số hàng bị ảnh hưởng, rollback đơn nếu bằng 0 và thiết kế xử lý xung đột/thử lại |
| Ghi nguồn chuẩn và cache như hai bước chắc chắn cùng thành công | Không có giao dịch chung chỉ vì cùng nằm trong một hàm Python; một bước lỗi để lại hai phiên bản khác nhau | Chỉ định nguồn chuẩn, bản nào tạo lại được và độ trễ chấp nhận; nếu cần dùng outbox/hàng đợi sau commit, xử lý lặp an toàn và đối soát |
| Kết luận mô hình nhanh hơn sau một lần lấy theo khóa | Mẫu thử bỏ qua bộ lọc, báo cáo, khóa nóng và chi phí ghi; kết luận không đại diện tải ứng dụng | Dùng cùng hợp đồng truy cập, dữ liệu và mức đồng thời; xem kế hoạch truy vấn, p95, lượng dữ liệu đọc và chi phí chỉ mục trước khi chọn |

Cập nhật tồn kho trong bảng chỉ là mẫu xử lý quy tắc, không mở rộng sản phẩm mẫu thành hệ đặt hàng đầy đủ. Quy tắc số lượng dương, khóa chống yêu cầu gửi lại và phạm vi giao dịch vẫn phải được thiết kế riêng.

## Bài thực hành

Các dữ kiện sau là giả định độc lập để luyện quyết định thiết kế, không phải số đo năng lực của bất kỳ sản phẩm cơ sở dữ liệu nào. Không cần triển khai dịch vụ bên ngoài.

1. **CLI cục bộ, lọc và sắp xếp.** Một CLI cá nhân lưu công việc với `id`, `title`, `status` và `due_at`; một người dùng trên một máy, không cần đồng bộ. Hai đường đọc là lấy theo mã và liệt kê công việc chưa xong trước một hạn ngày theo thứ tự hạn tăng dần. Nộp lựa chọn mô hình/cách triển khai, khóa chính, một chỉ mục ứng viên cho đường đọc thứ hai và lý do chưa cần hệ phân tán.
2. **Cấu hình theo mã, có xung đột.** Một API trả cấu hình giao diện theo `customer_id`; mỗi cấu hình gồm các khối lồng nhau, kích thước được giới hạn ở 64 KiB theo hợp đồng bài tập. Không có truy vấn xuyên khách. Hai quản trị viên có thể sửa hai trường khác nhau cùng lúc và không được âm thầm ghi đè thay đổi của nhau. Nộp bảng so sánh tài liệu/khóa–giá trị, lựa chọn có điều kiện và ít nhất hai kiểm tra về giới hạn/cam kết của hệ cụ thể; mô tả cách phát hiện ghi đè.
3. **Lịch sử tăng dài.** Nhóm định nhúng mọi đơn vào tài liệu khách để “một lần đọc là đủ”. Khách lớn có thể có 100.000 đơn; API chỉ trả 20 đơn mỗi trang, mới nhất trước, nhiều đơn có thể cùng `created_at`. Nộp ít nhất ba rủi ro, đơn vị lưu trữ thay thế và khóa chỉ mục/thứ tự phân trang ổn định. Không coi số đơn giả định này là ngưỡng giới hạn chung cho mọi kho tài liệu.
4. **Rollback một giao dịch lỗi.** Trong giao dịch ghi C-01/O-1001 đầu tiên của sản phẩm mẫu, thay số lượng P-02 từ 1 thành 0, để ngoại lệ thoát khỏi `with connection`; chưa chạy nhánh O-BAD. Không cần chạy mã. Nộp bảng số hàng còn lại của `customers`, `orders`, `order_items`, giải thích vì sao các bảng/chỉ mục còn hay mất và nêu khác biệt nếu lỗi xảy ra ở giao dịch O-BAD sau khi O-1001 đã commit.
5. **Phiếu quyết định tổng hợp.** Một dịch vụ Python bán hàng có ba đường quan trọng: ghi đơn đồng thời trừ tồn, xem lịch sử theo khách và tổng hợp doanh thu theo ngày/mặt hàng. Bất biến là không âm kho; chưa có số đo tải. Nộp phiếu gồm: ba đường truy cập kèm khóa/quan hệ dự kiến, một bất biến, hai giả định tải cần đo, mô hình đề xuất, một phép thử có thể bác bỏ lựa chọn và điều kiện xem xét lại. Phân biệt rõ giả định với dữ kiện, không tự tuyên bố thông lượng của một hệ.

<details>
<summary>Đáp án gợi ý cho 5 bài thực hành</summary>

1. **CLI cục bộ:** Chọn quan hệ nhúng như SQLite, dùng `id` làm khóa chính và thử chỉ mục `(status, due_at, id)` nếu điều kiện trạng thái là đẳng thức. Nó hỗ trợ đường lọc rồi sắp xếp mà không cần vận hành máy chủ. Nếu “chưa xong” bao gồm nhiều trạng thái, cần xem lại truy vấn/kế hoạch, không mặc định chỉ mục ấy giải quyết mọi thứ. Bài không có yêu cầu nhiều máy hay nhiều người ghi, nên hệ phân tán thêm chi phí mà chưa có lợi ích được chứng minh.
2. **Cấu hình:** Cả hai mô hình phù hợp lấy theo mã. Tài liệu thuận lợi nếu cần cập nhật trường con; khóa–giá trị đơn giản nếu luôn đọc/ghi nguyên khối. Kiểm tra giới hạn kích thước tính cả cấu trúc lưu trữ, cập nhật nguyên tử, độ bền và đọc sau ghi của hệ. Dùng số phiên bản với cập nhật có điều kiện: chỉ ghi khi phiên bản còn khớp, xung đột thì đọc lại và hợp nhất hoặc báo người sửa. Đọc rồi ghi đè nguyên khối không kèm kiểm tra phiên bản sẽ làm mất thay đổi, kể cả mỗi tài liệu nhỏ.
3. **Lịch sử:** Ba rủi ro tối thiểu là tài liệu tăng dài, khó lấy đúng một trang mà không đọc quá nhiều và tranh chấp ghi vào cùng khách; còn có giới hạn kích thước tùy hệ. Có thể lưu mỗi đơn thành một tài liệu độc lập hoặc dùng bảng đơn/dòng hàng. Chỉ mục ứng viên là `(customer_id, created_at, order_id)`; sắp `created_at DESC, order_id DESC`, con trỏ trang sau chứa cả thời gian và mã để xử lý trùng thời gian. Thiết kế phải nêu thêm cách xử lý đơn được chèn khi đang phân trang nếu cần ảnh chụp lịch sử nhất quán.
4. **Rollback:** Ba bảng đều còn 0 hàng vì lỗi `CHECK` thoát khỏi khối đầu tiên làm rollback cả khách, đơn và dòng P-01 đã chèn. Bảng và chỉ mục tạo trước khối vẫn tồn tại trong kết nối; rollback dữ liệu của khối không xóa toàn bộ cấu trúc. Nếu lỗi ở giao dịch O-BAD sau lần commit hợp lệ, C-01, O-1001 và hai dòng hàng trước đó vẫn còn; chỉ các ghi của giao dịch O-BAD bị hủy. Bắt lỗi bên trong khối mà không rollback có thể thay đổi kết quả này.
5. **Phiếu tổng hợp:** Một phương án là dùng quan hệ: `orders` theo khóa đơn; lịch sử có chỉ mục theo khách/thời gian/mã; `order_items` nối đơn với sản phẩm để tổng hợp theo ngày/mặt hàng. Ghi đơn và cập nhật tồn có điều kiện phải cùng giao dịch. Hai giả định cần đo có thể là số lượt đặt đồng thời và tỷ lệ lượt ghi tập trung vào một sản phẩm nóng. Phép thử dùng tải đại diện, nhiều yêu cầu tranh cùng tồn cuối, yêu cầu gửi lại và báo cáo chạy đồng thời; kiểm tra bất biến, truy vấn và độ trễ so với mục tiêu do đội xác nhận. Nếu không đạt, phân tích kế hoạch, khóa và cấu hình trước khi đổi mô hình. Phiếu đạt khi lý do gắn với đường thực tế và phép thử có thể bác bỏ phương án; “NoSQL vì dữ liệu lớn” hay “SQL vì quen” chưa đủ.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao API trả JSON không buộc dữ liệu phải lưu trong kho tài liệu?
2. Có đúng mọi hệ phi quan hệ đều không có ACID hoặc phép nối không? Cần hỏi gì thay cho kết luận này?
3. Một khóa ngoại từ dòng hàng sang đơn đã đủ ngăn bán quá tồn kho chưa? Vì sao?
4. Vì sao bản sao tên khách trên đơn có lúc cần cập nhật, có lúc không được cập nhật?
5. Nếu cache không truy cập được sau khi dữ liệu nguồn đã commit, có thể coi giao dịch nguồn chưa từng xảy ra không?
6. Vì sao độ trễ trung bình thấp chưa đủ để nghiệm thu, nhất là khi một khóa bị nhiều yêu cầu cùng ghi?

<details>
<summary>Đáp án gợi ý cho 6 câu hỏi tự kiểm tra</summary>

1. JSON là định dạng trao đổi; ứng dụng có thể dựng nó từ một truy vấn SQL. Đơn vị đọc/ghi, quan hệ và bất biến mới quyết định mô hình lưu trữ phù hợp.
2. Không. Khả năng khác nhau theo sản phẩm, cấu hình và phạm vi thao tác. Phải hỏi giao dịch bao phủ một khóa, tài liệu hay nhiều thực thể, mức cô lập/nhất quán nào và truy vấn kết hợp có chi phí ra sao.
3. Chưa. Khóa ngoại chỉ bảo đảm tham chiếu tới đơn tồn tại; tồn kho thuộc dữ liệu khác và phải được bảo vệ bằng quy tắc cập nhật, giao dịch và xử lý đồng thời phù hợp.
4. Nếu mang nghĩa tên hiện tại thì đó là dữ liệu dẫn xuất phải có quy trình đồng bộ; nếu là tên lúc mua thì đó là ảnh chụp lịch sử cần giữ nguyên. Ý nghĩa nghiệp vụ quyết định cách xử lý, không chỉ việc trường bị lặp.
5. Không. Commit của nguồn và cập nhật cache không mặc nhiên cùng giao dịch. Nguồn vẫn có thay đổi; ứng dụng cần trả kết quả phù hợp, làm mất hiệu lực hoặc cập nhật lại cache bằng cơ chế có thể thử lại và không gây sai khi xử lý lặp.
6. Trung bình có thể che số ít yêu cầu rất chậm; khóa nóng còn gây chờ đợi/xung đột dù tổng tải không lớn. Cần xem p95, phân bố khóa, truy vấn và bất biến dưới tải đại diện thay vì chỉ một con số trung bình.

</details>

## Checklist trước khi xuất bản

- [ ] Ghi đủ đường đọc/ghi quan trọng, điều kiện lọc, thứ tự và kích thước trang dự kiến.
- [ ] Nêu bất biến và xác định dữ liệu nào phải cùng thành công hoặc cùng rollback.
- [ ] Phác khóa chính, tham chiếu và chỉ mục; viết được truy vấn cho từng đường quan trọng.
- [ ] Kiểm tra dữ liệu nhúng có giới hạn kích thước, không nhúng lịch sử tăng vô hạn.
- [ ] Quy định ý nghĩa dữ liệu trùng lặp: nguồn hiện tại, ảnh chụp lịch sử hay bản dẫn xuất.
- [ ] Có ca kiểm tra bản ghi lỗi, rollback và dữ liệu đã commit từ giao dịch trước.
- [ ] Mô tả xử lý cập nhật đồng thời và yêu cầu gửi lại, không dựa vào kiểm tra trong Python đơn thuần.
- [ ] Kiểm tra bản ghi cũ khi thêm hoặc đổi kiểu trường; quy định kiểu và đơn vị tiền/thời gian.
- [ ] Đo truy vấn/tải đại diện, có khóa nóng, p95 và chi phí đọc/ghi chỉ mục; không suy hiệu năng từ ví dụ trong bộ nhớ.
- [ ] Xác định nguồn chuẩn, độ mới và cách đối soát/thử lại nếu có cache hoặc kho phụ.
- [ ] Kiểm tra trình điều khiển theo mô hình CLI/WSGI/ASGI, giới hạn kết nối và quy trình sao lưu/khôi phục của hệ chọn.
- [ ] Ghi lý do chọn, giả định còn thiếu và điều kiện định lượng cần xác nhận để xem xét lại.

## Ghi nhớ

Một lựa chọn tốt không cố đoán mọi nhu cầu tương lai. Nó làm rõ đường truy cập hôm nay, bảo vệ các quy tắc quan trọng, có thể vận hành và có bằng chứng để biết khi nào cần thay đổi.

## Tài liệu tham khảo

- [Python: sqlite3 — DB-API 2.0 interface for SQLite databases](https://docs.python.org/3/library/sqlite3.html). Tra cách truyền tham số, quản lý giao dịch bằng context manager và đóng kết nối của ví dụ Python.
- [SQLite: Appropriate Uses For SQLite](https://www.sqlite.org/whentouse.html). Đối chiếu tình huống dùng cơ sở dữ liệu nhúng với nhu cầu nhiều máy khách và ghi đồng thời.
- [PostgreSQL: Constraints](https://www.postgresql.org/docs/current/ddl-constraints.html). Tra khóa chính, khóa ngoại, ràng buộc duy nhất và kiểm tra giá trị khi mô hình hóa dữ liệu quan hệ.
- [MongoDB Manual](https://www.mongodb.com/docs/manual/). Tra các mục Data Modeling và Atomicity and Transactions để kiểm tra nhúng/tham chiếu, phạm vi nguyên tử và giới hạn của mô hình tài liệu trong một hệ cụ thể.
