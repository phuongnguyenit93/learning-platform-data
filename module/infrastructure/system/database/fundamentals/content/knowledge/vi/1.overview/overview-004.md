# Cơ sở dữ liệu, hệ quản trị và ứng dụng: phân biệt ba vai trò

Khi nói một website “lưu dữ liệu vào database”, chúng ta thường gộp ba thứ khác nhau thành một: **cơ sở dữ liệu** (database), **hệ quản trị cơ sở dữ liệu** (Database Management System – DBMS) và **ứng dụng** (application). Phân biệt đúng ba vai trò giúp thiết kế hệ thống rõ ràng, đặt quy tắc ở đúng nơi và tìm nguyên nhân lỗi nhanh hơn.

Bài học thuộc phần **Bức tranh tổng thể** của **DATABASE_FUNDAMENTALS**. Các khái niệm trong bài là nền để tiếp tục tìm hiểu mô hình quan hệ và phi quan hệ, bảng, khóa, ràng buộc, SQL, giao dịch, truy cập đồng thời, chỉ mục và cách vận hành dữ liệu.

## 1. Ba thành phần, ba câu hỏi khác nhau

Hãy hình dung một cửa hàng trực tuyến: khách hàng đăng nhập, xem sản phẩm và đặt hàng. Hệ thống cần lưu danh sách khách hàng, đơn hàng và trạng thái thanh toán.

| Thành phần | Câu hỏi mà thành phần trả lời | Vai trò chính | Ví dụ trong cửa hàng |
| --- | --- | --- | --- |
| **Cơ sở dữ liệu (CSDL)** | **Dữ liệu gì được tổ chức và lưu giữ?** | Tập hợp dữ liệu có cấu trúc cùng các định nghĩa liên quan, chẳng hạn bảng, trường, khóa và quan hệ. | Các bảng `customers`, `orders`, `products`; các bản ghi đơn hàng. |
| **Hệ quản trị CSDL (DBMS)** | **Ai quản lý việc đọc, ghi và bảo vệ dữ liệu?** | Phần mềm thực thi truy vấn, quản lý lưu trữ, quyền truy cập, giao dịch, truy cập đồng thời và khôi phục. | PostgreSQL kiểm tra khóa ngoại, xử lý lệnh `INSERT` và ghi dữ liệu bền vững. |
| **Ứng dụng (application)** | **Người dùng được thực hiện nghiệp vụ gì?** | Phần mềm hiện thực giao diện, API và quy tắc nghiệp vụ; yêu cầu DBMS đọc hoặc cập nhật dữ liệu. | Website/API kiểm tra giỏ hàng, tính giá, tạo đơn và hiển thị kết quả. |

Điểm mấu chốt: **CSDL là phần dữ liệu được quản lý; DBMS là phần mềm quản lý dữ liệu; ứng dụng là phần mềm sử dụng dữ liệu để phục vụ một mục đích.** Chúng liên quan chặt chẽ nhưng không đồng nghĩa.

## 2. Chúng phối hợp với nhau như thế nào?

```mermaid
flowchart LR
    U["Người dùng"] -->|"Nhấn Đặt hàng"| A["Ứng dụng<br/>giao diện + API + nghiệp vụ"]
    A -->|"Truy vấn qua driver/ORM"| M["DBMS<br/>xác thực, thực thi SQL,<br/>giao dịch, khóa, chỉ mục"]
    M <-->|"Đọc/ghi và quản lý"| D[("Cơ sở dữ liệu<br/>bảng, bản ghi, ràng buộc")]
    M -->|"Kết quả hoặc lỗi"| A
    A -->|"Thông báo cho khách"| U
```

Ví dụ, khi khách nhấn **Đặt hàng**:

1. **Ứng dụng** nhận yêu cầu, xác thực người dùng, kiểm tra giỏ hàng và xác định nghiệp vụ cần thực hiện.
2. Ứng dụng gửi câu lệnh SQL hoặc yêu cầu qua thư viện truy cập dữ liệu (driver/ORM) tới **DBMS**.
3. **DBMS** kiểm tra quyền, phân tích và thực thi truy vấn, kiểm tra ràng buộc, phối hợp các thao tác đọc/ghi khi có nhiều yêu cầu cùng lúc.
4. Dữ liệu đơn hàng được ghi vào **CSDL** khi giao dịch hoàn tất; DBMS trả kết quả hoặc thông báo lỗi cho ứng dụng.
5. **Ứng dụng** chuyển kết quả kỹ thuật thành thông báo phù hợp, chẳng hạn “Đặt hàng thành công” hoặc “Sản phẩm đã hết hàng”.

Sơ đồ thể hiện **vai trò logic**, không bắt buộc ba thành phần chạy trên ba máy. Chẳng hạn SQLite là một DBMS nhúng chạy ngay trong tiến trình ứng dụng và quản lý tệp CSDL trên máy; trong hệ thống dùng PostgreSQL, ứng dụng thường kết nối tới một tiến trình DBMS riêng qua mạng.

## 3. Cơ sở dữ liệu: dữ liệu và cách tổ chức dữ liệu

CSDL không chỉ là một tệp chứa các dòng văn bản. Với CSDL quan hệ, dữ liệu thường được tổ chức thành **bảng** (table); bảng có **cột** (column) mô tả thuộc tính và **hàng** (row) biểu diễn từng bản ghi. **Lược đồ** (schema) mô tả cấu trúc, kiểu dữ liệu và các ràng buộc.

Ví dụ lược đồ đơn giản cho khách hàng và đơn hàng, sử dụng cú pháp PostgreSQL:

```sql
CREATE TABLE customers (
    customer_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    email       VARCHAR(255) NOT NULL UNIQUE,
    full_name   VARCHAR(100) NOT NULL
);

CREATE TABLE orders (
    order_id     BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id  BIGINT NOT NULL REFERENCES customers(customer_id),
    amount       NUMERIC(12, 2) NOT NULL CHECK (amount >= 0),
    status       VARCHAR(16) NOT NULL DEFAULT 'pending'
                 CHECK (status IN ('pending', 'paid', 'cancelled')),
    created_at   TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
```

Trong ví dụ này:

- `customer_id` và `order_id` là **khóa chính** (`PRIMARY KEY`), dùng để định danh từng bản ghi.
- `orders.customer_id` là **khóa ngoại** (`REFERENCES`) liên kết đơn hàng với khách hàng có thật.
- `NOT NULL`, `UNIQUE` và `CHECK` định nghĩa những trạng thái dữ liệu hợp lệ ở mức CSDL, chẳng hạn email không trùng và số tiền không âm.
- `created_at` lưu thời điểm tạo đơn; kiểu `TIMESTAMPTZ` là kiểu thời gian có xử lý múi giờ của PostgreSQL.

Các câu lệnh `CREATE TABLE` do **DBMS thực thi** để tạo cấu trúc trong **CSDL**. Khi một hàng mới được chèn, hàng đó là **dữ liệu**; trình thực thi câu lệnh `INSERT` là **DBMS**. Đây là cách phân biệt rất hữu ích khi đọc tài liệu kỹ thuật.

Một DBMS có thể quản lý nhiều CSDL. Ngược lại, ứng dụng có thể sử dụng nhiều CSDL hoặc nhiều hệ thống lưu trữ. Cách bố trí thực tế phụ thuộc DBMS và kiến trúc triển khai.

## 4. Hệ quản trị CSDL: bộ máy thực thi và bảo vệ dữ liệu

DBMS cung cấp các khả năng giúp dữ liệu có thể được sử dụng một cách có kiểm soát:

| Nhiệm vụ của DBMS | Ý nghĩa thực tế |
| --- | --- |
| **Thực thi truy vấn** | Tiếp nhận SQL hoặc giao thức truy vấn, lập kế hoạch thực thi, trả về bản ghi phù hợp. |
| **Quản lý lưu trữ và chỉ mục** | Tổ chức ghi/đọc trên bộ nhớ và đĩa; dùng chỉ mục để tăng tốc một số kiểu tra cứu. |
| **Thực thi ràng buộc** | Từ chối thao tác vi phạm khóa chính, khóa ngoại, `UNIQUE`, `CHECK`… nếu loại CSDL hỗ trợ những ràng buộc đó. |
| **Giao dịch (transaction)** | Gom các thao tác thành đơn vị công việc được xác nhận (`COMMIT`) hoặc hủy (`ROLLBACK`), theo bảo đảm của DBMS. |
| **Truy cập đồng thời** | Điều phối các thao tác có thể xung đột từ nhiều người dùng; hỗ trợ mức cô lập giao dịch phù hợp. |
| **Quyền và khôi phục** | Kiểm tra quyền tài khoản truy cập; cung cấp công cụ hoặc cơ chế ghi nhật ký, sao lưu và phục hồi tùy hệ thống. |

Ví dụ một truy vấn do ứng dụng gửi tới PostgreSQL:

```sql
SELECT o.order_id, c.full_name, o.amount, o.status
FROM orders AS o
JOIN customers AS c ON c.customer_id = o.customer_id
WHERE c.email = $1
ORDER BY o.created_at DESC;
```

Ứng dụng truyền email của khách làm **tham số** `$1` qua driver. DBMS phân tích câu lệnh, có thể chọn dùng chỉ mục nếu phù hợp, kết hợp hai bảng và trả kết quả. **Dùng tham số thay vì ghép chuỗi SQL từ đầu vào người dùng** giúp phòng ngừa SQL injection. Ký hiệu `$1` là kiểu tham số phổ biến với PostgreSQL; DBMS/driver khác có thể dùng `?` hoặc cú pháp khác.

Không nên hiểu DBMS là “chỉ lưu dữ liệu”. Nếu hai khách đồng thời mua sản phẩm cuối cùng, ứng dụng cần xây dựng nghiệp vụ cập nhật tồn kho phù hợp, còn DBMS cung cấp giao dịch và cơ chế đồng thời để việc cập nhật có thể an toàn. Chỉ đọc số lượng tồn kho rồi ghi lại sau đó, nếu không có cơ chế đồng bộ, có thể gây bán vượt tồn.

## 5. Ứng dụng: thực hiện quy tắc nghiệp vụ

Ứng dụng quyết định **hành động nào có ý nghĩa đối với người dùng**, khi nào hành động được phép xảy ra và kết quả được trình bày ra sao. Ví dụ:

- Xác thực phiên đăng nhập, kiểm tra người dùng có quyền xem đơn hàng hay không.
- Áp dụng khuyến mãi, tính tổng tiền từ những sản phẩm thực tế trong giỏ, kiểm tra quy trình đặt hàng.
- Gọi DBMS để lấy hoặc thay đổi bản ghi, rồi chuyển dữ liệu thành giao diện hoặc phản hồi API.
- Xử lý lỗi nghiệp vụ: email đã được đăng ký, đơn không thể hủy sau khi giao, hàng đã hết.

Giả sử có yêu cầu `POST /orders` từ website. Pseudocode ở tầng ứng dụng có thể là:

```text
Nhận yêu cầu tạo đơn
  → xác thực khách hàng và kiểm tra giỏ hàng
  → tính giá trên máy chủ theo quy tắc bán hàng
  → bắt đầu giao dịch qua DBMS
  → kiểm tra/cập nhật tồn kho một cách an toàn
  → thêm bản ghi đơn hàng và chi tiết đơn
  → COMMIT nếu tất cả thao tác thành công; ROLLBACK nếu có lỗi
  → trả mã đơn hoặc thông báo lỗi phù hợp
```

Ứng dụng không nên tin tuyệt đối vào giá tiền, ID khách hàng hoặc quyền hạn do trình duyệt gửi lên. Việc kết nối CSDL thường đi qua backend hoặc dịch vụ có kiểm soát, dùng tài khoản DBMS được cấp quyền tối thiểu cần thiết. Nếu ứng dụng có giao diện frontend và backend, **frontend là một phần của ứng dụng**, còn backend thường là nơi thực hiện truy cập dữ liệu.

Ứng dụng có thể dùng ORM (Object–Relational Mapping) để thao tác với bảng bằng đối tượng thay vì tự viết mọi câu SQL. ORM vẫn hoạt động thông qua DBMS; ORM **không thay thế** chức năng giao dịch, khóa hay lưu trữ của DBMS.

## 6. Đặt quy tắc ở đâu: ứng dụng hay CSDL?

Một hệ thống tốt thường dùng **cả kiểm tra nghiệp vụ ở ứng dụng và ràng buộc dữ liệu ở CSDL**. Hai lớp bổ sung cho nhau:

| Tình huống | Ứng dụng phụ trách | CSDL/DBMS phụ trách |
| --- | --- | --- |
| Đăng ký tài khoản | Kiểm tra định dạng email, chính sách mật khẩu, thông báo lỗi dễ hiểu. | `UNIQUE` ngăn hai bản ghi dùng cùng email, kể cả khi có yêu cầu đồng thời. |
| Tạo đơn hàng | Xác minh người đặt, tính giá và kiểm tra trạng thái giỏ hàng. | Khóa ngoại bảo đảm `customer_id` tham chiếu tới khách hàng tồn tại; `CHECK` chặn số tiền âm. |
| Xem lịch sử mua hàng | Xác định người dùng được xem đơn nào và chỉ truy vấn dữ liệu được phép. | Tài khoản DBMS được giới hạn quyền; DBMS kiểm tra quyền truy cập tương ứng. |
| Hai người mua món hàng cuối | Xác định quy tắc đặt chỗ, hết hàng và phản hồi. | Giao dịch, cập nhật có điều kiện và cơ chế đồng thời giúp tránh ghi nhận sai tồn kho. |
| Thay đổi cấu trúc bảng | Chuẩn bị phiên bản code tương thích, thực hiện migration theo kế hoạch. | Thực thi thay đổi lược đồ và duy trì các bảo đảm dữ liệu trong phạm vi hỗ trợ. |

**Vì sao cần kiểm tra trùng email bằng cả hai lớp?** Ứng dụng có thể kiểm tra trước để phản hồi sớm, nhưng hai yêu cầu cùng lúc đều có thể thấy “email chưa tồn tại”. Ràng buộc `UNIQUE` ở DBMS mới là lớp chặn cuối cùng. Ứng dụng phải bắt lỗi vi phạm ràng buộc và chuyển thành thông báo phù hợp.

**Giao dịch có tự xử lý mọi nghiệp vụ không?** Không. Giao dịch bảo vệ tính nhất quán của các thao tác dữ liệu trong phạm vi DBMS và mức cô lập được sử dụng; ứng dụng vẫn phải xác định các bước đúng và kiểm tra kết quả. Ví dụ, nếu đặt hàng đồng thời gửi yêu cầu thanh toán tới dịch vụ bên ngoài, `ROLLBACK` CSDL **không tự hoàn tác** khoản thanh toán ở hệ thống khác. Cần thiết kế phối hợp hoặc bù trừ riêng cho những thao tác liên hệ nhiều hệ thống.

## 7. Phân biệt qua lỗi và cách xử lý

Khi một hệ thống không hoạt động như mong đợi, xác định đúng thành phần sẽ thu hẹp phạm vi tìm lỗi:

| Dấu hiệu | Cần kiểm tra trước | Giải thích |
| --- | --- | --- |
| Màn hình hiển thị sai giá dù dữ liệu lưu đúng | Ứng dụng | Có thể sai quy tắc tính toán, định dạng hoặc mapping phản hồi. |
| Chèn bản ghi báo vi phạm khóa ngoại | Dữ liệu đầu vào, lược đồ và ràng buộc do DBMS thực thi | Có thể tham chiếu một `customer_id` không tồn tại. |
| Truy vấn chậm khi bảng tăng lớn | Truy vấn, chỉ mục, kế hoạch thực thi, tài nguyên DBMS | Có thể thiếu chỉ mục thích hợp hoặc truy vấn đọc quá nhiều hàng. |
| Nhiều người cùng thao tác gây mất cập nhật | Logic giao dịch ở ứng dụng và cơ chế cô lập/đồng thời của DBMS | Cần kiểm tra thao tác cập nhật có điều kiện, khóa hoặc mức cô lập. |
| Ứng dụng không kết nối được CSDL | Cấu hình kết nối, mạng, quyền và trạng thái DBMS | Có thể sai thông tin kết nối hoặc DBMS chưa sẵn sàng. |
| Bản ghi bị xóa do thao tác nghiệp vụ sai | Lệnh của ứng dụng và lịch sử thay đổi dữ liệu | DBMS có thể đã thực thi hợp lệ một câu lệnh không đúng với ý định nghiệp vụ. |

Lưu ý: bảng trên là **điểm bắt đầu điều tra**, không phải kết luận chắc chắn. Một sự cố thực tế có thể liên quan nhiều lớp.

## 8. Quan hệ, phi quan hệ và tên sản phẩm thuộc lớp nào?

“Quan hệ” (relational) và “phi quan hệ” (non-relational/NoSQL) chủ yếu mô tả **mô hình dữ liệu và cách truy vấn/lưu trữ được DBMS hỗ trợ**, không tạo thêm một vai trò thứ tư.

| Công nghệ | Thuộc vai trò nào? | Dữ liệu điển hình |
| --- | --- | --- |
| PostgreSQL, MySQL | Hệ quản trị CSDL quan hệ | Bảng và quan hệ giữa bảng; thường dùng SQL. |
| SQLite | Hệ quản trị CSDL quan hệ nhúng | CSDL thường nằm trong một tệp được ứng dụng quản lý qua thư viện SQLite. |
| MongoDB | Hệ quản trị CSDL tài liệu (NoSQL) | Tài liệu có cấu trúc linh hoạt trong collection. |
| Redis | Hệ thống lưu trữ dữ liệu theo khóa–giá trị, thường dùng như DBMS hoặc bộ nhớ đệm | Giá trị và cấu trúc dữ liệu truy cập qua khóa. |
| Website bán hàng, ứng dụng đặt xe | Ứng dụng | Sử dụng một hay nhiều DBMS để hiện thực nghiệp vụ. |

Ví dụ, nói “ứng dụng dùng PostgreSQL” nghĩa là ứng dụng dùng **DBMS PostgreSQL**. Nói “CSDL bán hàng” thường nói đến **tập dữ liệu và cấu trúc** phục vụ bán hàng, dù dữ liệu ấy đang được PostgreSQL hay một hệ khác quản lý.

Trong bài toán phân tích, **kho dữ liệu (data warehouse)** cũng là cách tổ chức và quản lý dữ liệu, tối ưu cho báo cáo và phân tích ở quy mô phù hợp. Công cụ hoặc dịch vụ vận hành kho dữ liệu vẫn đóng vai trò quản lý/truy vấn dữ liệu; dashboard là một ứng dụng tiêu thụ kết quả. Không nên đồng nhất kho dữ liệu với giao diện báo cáo.

## 9. Khi thiết kế và vận hành, ba vai trò dẫn đến ba nhóm quyết định

**Thiết kế dữ liệu:** Cần mô hình hóa thực thể, chọn khóa, quan hệ và ràng buộc; cân nhắc chuẩn hóa để hạn chế dữ liệu lặp hoặc bất nhất. Chẳng hạn đơn hàng nên lưu `customer_id` tham chiếu khách hàng, thay vì sao chép tùy tiện toàn bộ thông tin khách hàng vào mọi nơi. Đôi khi vẫn cần lưu “ảnh chụp” tên/địa chỉ nhận hàng tại thời điểm đặt hàng vì yêu cầu lịch sử nghiệp vụ; đó là quyết định mô hình dữ liệu có chủ đích.

**Chọn và cấu hình DBMS:** Cần xét mô hình truy vấn, giao dịch, mức nhất quán, tốc độ, dung lượng, khả năng mở rộng, sao lưu/khôi phục và năng lực đội ngũ. Chỉ mục giúp tăng tốc những truy vấn phù hợp nhưng cũng tốn không gian và chi phí cập nhật. Không có một DBMS tối ưu cho mọi loại khối lượng công việc.

**Xây dựng ứng dụng:** Cần kiểm soát xác thực/phân quyền, quy trình nghiệp vụ, kết nối an toàn, xử lý lỗi và thay đổi lược đồ. Với dịch vụ có nhiều yêu cầu, **connection pool** giúp tái sử dụng kết nối DBMS; số lượng kết nối vẫn phải được giới hạn theo khả năng DBMS. Mật khẩu kết nối không nên nhúng vào mã frontend hoặc lưu công khai trong kho mã nguồn.

Về vận hành, nhóm phụ trách hệ thống thường phải phối hợp cả ba: ứng dụng cần log và theo dõi lỗi, DBMS cần giám sát hiệu năng và quyền truy cập, còn dữ liệu cần chính sách sao lưu, kiểm thử khôi phục và quản lý vòng đời. **Có bản sao lưu chưa đủ** nếu chưa xác minh có thể khôi phục dữ liệu đúng mục tiêu.

## 10. Ví dụ tổng hợp: mô tả đúng ba vai trò

Giả sử sinh viên thực hiện một ứng dụng quản lý thư viện:

> “Người dùng mượn một cuốn sách trên web. Ứng dụng xác định độc giả có đủ điều kiện mượn và sách còn bản khả dụng hay không. Ứng dụng gửi yêu cầu tới PostgreSQL; DBMS thực thi giao dịch cập nhật bản sách và phiếu mượn, kiểm tra ràng buộc. CSDL lưu bảng độc giả, sách, bản sách và phiếu mượn.”

Trong ví dụ đó:

1. **Ứng dụng** hiểu khái niệm “đủ điều kiện mượn”, “quá hạn” và cách báo lỗi cho độc giả.
2. **DBMS PostgreSQL** cung cấp truy vấn, giao dịch, quyền truy cập và cơ chế thực thi các ràng buộc.
3. **CSDL thư viện** chứa lược đồ và bản ghi về sách, độc giả và lượt mượn.

Khi gặp từ “database” trong trao đổi thực tế, hãy hỏi chính xác người nói đang nhắc đến **dữ liệu**, **phần mềm quản trị dữ liệu** hay **nghiệp vụ sử dụng dữ liệu**. Câu hỏi nhỏ này giúp việc thiết kế, trao đổi và xử lý sự cố chính xác hơn rất nhiều.
