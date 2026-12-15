# Lỗi kết nối, lỗi ràng buộc và lỗi giao dịch: phân loại để xử lý

Một ứng dụng đặt vé đang chạy ổn định thì người dùng bắt đầu thấy ba kiểu thông báo khác nhau: có lúc “không thể kết nối cơ sở dữ liệu”, có lúc “email đã được sử dụng”, có lúc “giao dịch bị hủy, vui lòng thử lại”. Nếu ứng dụng gom tất cả thành một lỗi chung rồi thử lại, hệ thống có thể làm tải tăng cao, tạo dữ liệu trùng hoặc lặp một giao dịch đã commit. Nếu ứng dụng trả nguyên thông báo DBMS cho người dùng, nó có thể làm lộ tên bảng, constraint và cấu trúc nội bộ.

Muốn xử lý đúng, trước tiên phải xác định **lỗi xảy ra ở lớp nào, DBMS đã thực hiện tới đâu và trạng thái transaction hiện tại là gì**. Lỗi thiết lập kết nối, lỗi vi phạm ràng buộc và lỗi transaction có nguyên nhân cùng cách khắc phục khác nhau. Một số lỗi cần sửa đầu vào; một số cần rollback và retry toàn transaction; một số cần mở kết nối mới; một số có kết quả chưa xác định nên phải tra cứu bằng mã yêu cầu.

Bài học thuộc chương **Kết nối ứng dụng** của module DATABASE_FUNDAMENTALS. Ta sẽ phân loại lỗi từ network, driver và connection pool đến SQL constraint và transaction, đọc SQLSTATE/mã lỗi nhà cung cấp, thiết kế quy tắc retry, ánh xạ sang lỗi ứng dụng và kiểm thử các tình huống thường gặp.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt lỗi thiết lập kết nối, lỗi trong lúc sử dụng kết nối, lỗi pool và lỗi thực thi SQL.
- Nhận diện lỗi xác thực, TLS, DNS, timeout, từ chối kết nối và database quá tải.
- Phân biệt vi phạm UNIQUE, FOREIGN KEY, NOT NULL, CHECK và các constraint khác.
- Giải thích vì sao constraint violation thường cần xử lý nghiệp vụ thay vì retry tự động.
- Phân loại lỗi transaction như deadlock, serialization failure, lock timeout và transaction state không hợp lệ.
- Giải thích tình huống mất kết nối khi COMMIT và vì sao kết quả có thể chưa xác định.
- Dùng SQLSTATE, vendor error code và tên constraint để phân loại lỗi có cấu trúc.
- Xác định khi nào retry câu lệnh, khi nào retry toàn transaction và khi nào phải dừng.
- Quản lý connection pool, rollback, reset session và loại bỏ kết nối hỏng.
- Ánh xạ lỗi database sang phản hồi API an toàn, có thể quan sát và kiểm thử.

## 2. Bản đồ các lớp lỗi

Một request ứng dụng có thể đi qua nhiều lớp trước khi dữ liệu được đọc hoặc ghi:

```mermaid
flowchart TD
    A["HTTP request / application"] --> B["Repository / ORM / SQL client"]
    B --> C["Connection pool"]
    C --> D["Driver / protocol"]
    D --> E["DNS / network / TLS"]
    E --> F["Database listener / server"]
    F --> G["Parser / permission / optimizer"]
    G --> H["Transaction / locks"]
    H --> I["Constraints / storage engine"]
    I --> J["Commit / response"]
    B -.-> X["Application validation / business rules"]
    C -.-> Y["Pool capacity / connection lifecycle"]
    H -.-> Z["Deadlock / serialization / timeout"]
```

Một lỗi có thể xuất hiện ở bất kỳ lớp nào:

| Lớp | Ví dụ | Câu hỏi đầu tiên |
|---|---|---|
| Ứng dụng | Tham số sai, mapping sai kiểu | Request có hợp lệ không? |
| Connection pool | Hết connection khả dụng | Có rò rỉ connection hoặc pool quá nhỏ không? |
| Driver/protocol | Connection reset, protocol error | Kết nối còn hợp lệ không? |
| Network/TLS/DNS | Timeout, certificate error | Có tới đúng host/port và xác thực TLS được không? |
| Database listener | Connection refused, too many connections | Server có nhận kết nối không? |
| Authentication/authorization | Sai mật khẩu, thiếu quyền | Danh tính và quyền có đúng không? |
| Constraint | UNIQUE/FK/CHECK violation | Dữ liệu có vi phạm quy tắc nghiệp vụ/schema không? |
| Transaction/concurrency | Deadlock, serialization failure | Transaction đã rollback hay còn trạng thái nào? |
| Commit/response | Mất ACK sau COMMIT | Server đã commit chưa? |

**Thông báo lỗi đơn lẻ không luôn đủ để xác định lớp lỗi.** Cần đọc exception type, SQLSTATE, mã vendor, constraint name, trạng thái kết nối và transaction, đồng thời đối chiếu log ở cả ứng dụng và DBMS.

## 3. Phân biệt bốn thời điểm của lỗi kết nối

### 3.1. Lỗi trước khi có connection

Ứng dụng chưa thiết lập được session với DBMS. Ví dụ:

- Hostname không phân giải được.
- Không mở được TCP connection.
- Port không lắng nghe hoặc firewall từ chối.
- TLS handshake thất bại.
- Sai username/password.
- Database không chấp nhận thêm connection.

Trong trường hợp này, câu SQL chưa được gửi tới DBMS. Retry chỉ phù hợp nếu nguyên nhân có tính tạm thời và cấu hình đầu vào đã đúng.

### 3.2. Lỗi khi lấy connection từ pool

Ứng dụng có thể không gửi bất kỳ lệnh nào vì pool không cấp được connection trong thời gian chờ.

Nguyên nhân thường gặp:

- Tất cả connection đang được giữ bởi request khác.
- Code quên trả connection về pool.
- Transaction mở quá lâu.
- Query chậm giữ connection lâu.
- Pool giới hạn quá thấp so với concurrency.
- Database giới hạn tổng connection và pool tạo quá nhiều kết nối.

Đây là lỗi tài nguyên ở tầng ứng dụng/pool. Tạo thêm retry tức thời thường làm hàng đợi dài hơn. Hãy kiểm tra pool metrics, connection leak, thời gian giữ connection và tải DBMS.

### 3.3. Lỗi trong khi câu SQL đang chạy

Kết nối đã được thiết lập và câu SQL có thể đã tới server. Lỗi có thể do query timeout hoặc statement cancellation, database shutdown/restart, network reset, server đóng session, deadlock hoặc lỗi I/O/resource exhaustion.

Ở đây, phải xác định câu lệnh đã bắt đầu thực thi chưa, DBMS đã hủy statement hay toàn transaction, và session còn dùng được không.

### 3.4. Lỗi sau khi gửi COMMIT

Đây là trường hợp cần thận trọng nhất:

1. Ứng dụng gửi COMMIT.
2. DBMS có thể đã commit transaction.
3. Mạng đứt trước khi ứng dụng nhận xác nhận.
4. Driver báo connection failure hoặc timeout.

Ứng dụng không thể suy ra rằng transaction đã rollback chỉ từ lỗi mạng. Đây là **ambiguous outcome** (kết quả chưa xác định). Nếu thao tác được gửi lại như một nghiệp vụ mới, có thể tạo đơn, trừ tiền hoặc ghi nhận sự kiện hai lần.

```mermaid
sequenceDiagram
    participant A as Application
    participant D as Database
    A->>D: BEGIN và các câu lệnh ghi
    A->>D: COMMIT
    D->>D: Commit thành công
    D--xA: Mất kết nối trước ACK
    Note over A: Ứng dụng không biết commit đã thành công
    A->>D: Tra cứu bằng operation_id / idempotency key
    D-->>A: Trả trạng thái đã lưu nếu có
```

Cách xử lý đúng là dùng operation ID/idempotency key ổn định, tra cứu kết quả hoặc gửi lại cùng định danh theo hợp đồng idempotency. Không tạo key mới chỉ vì lần phản hồi trước bị mất.

## 4. Lỗi kết nối: phân loại theo nguyên nhân

### 4.1. DNS và hostname

Triệu chứng có thể là host không tìm thấy hoặc không phân giải được. Kiểm tra:

- Connection string có hostname đúng không?
- DNS record có tồn tại và trỏ tới endpoint hiện tại không?
- Container/VM có dùng resolver đúng không?
- Có sự cố DNS tạm thời hoặc split-horizon DNS không?
- Ứng dụng có cache địa chỉ IP cũ quá lâu không?

Nếu hostname sai trong cấu hình, retry không sửa được. Nếu DNS resolver tạm thời lỗi, retry có backoff có thể phù hợp.

### 4.2. Connection refused

Server hoặc listener từ chối kết nối TCP. Nguyên nhân có thể là DBMS chưa khởi động, sai port, listener không bind interface đó, firewall chủ động reject hoặc endpoint không đúng.

Kiểm tra trạng thái dịch vụ, listener, port, security group/firewall và route. Không tăng số lần retry vô hạn khi server đang tắt.

### 4.3. Connection timeout

Timeout có thể xảy ra khi không thiết lập được TCP trong thời gian cho phép, TLS handshake chậm, pool chờ connection quá lâu, server nhận kết nối nhưng phản hồi chậm, query chạy lâu hơn statement timeout hoặc ứng dụng chờ kết quả COMMIT nhưng không nhận được ACK.

Không gộp tất cả thành một “database timeout”. Ghi rõ timeout xảy ra ở **pool acquisition, connect, TLS, read, statement hay transaction/commit**. Mỗi loại có nguyên nhân và biện pháp khác nhau.

### 4.4. Authentication và authorization

Sai mật khẩu, user bị khóa, token hết hạn hoặc cơ chế xác thực không phù hợp thường không phải lỗi transient.

- Không retry nhanh liên tục với mật khẩu sai.
- Không log password, access token hoặc connection string có secret.
- Kiểm tra secret rotation và thời điểm ứng dụng tải cấu hình mới.
- Phân biệt đăng nhập thất bại với kết nối thành công nhưng thiếu quyền SELECT/INSERT/EXECUTE.
- Dùng tài khoản ứng dụng có quyền tối thiểu cần thiết.

Lỗi thiếu quyền thường cần sửa role/grant hoặc cấu hình triển khai, không phải retry câu SQL.

### 4.5. TLS và chứng chỉ

Các lỗi phổ biến:

- Certificate hết hạn.
- Hostname không khớp SAN/CN.
- CA không được tin cậy.
- Phiên bản TLS/cipher không tương thích.
- Đồng hồ hệ thống sai làm kiểm tra thời hạn chứng chỉ thất bại.

Không tắt kiểm tra certificate để “chữa” lỗi kết nối trong production. Sửa chuỗi tin cậy, hostname, chứng chỉ và cấu hình TLS. Lỗi cấu hình cố định không tự hết khi retry.

### 4.6. Database quá tải hoặc đạt giới hạn kết nối

Server có thể từ chối session mới vì hết connection slot, hết tài nguyên hoặc đang trong quá trình khởi động/shutdown.

Cần xem tổng connection và connection active/idle, pool size ở từng instance ứng dụng, số instance và số worker cùng kết nối, giới hạn của DBMS/proxy, transaction/query giữ session lâu, CPU/memory/I/O và hàng đợi.

Nếu ứng dụng có 20 instance, mỗi instance tạo pool 50 connection, tổng nhu cầu lý thuyết có thể lên tới 1.000 connection. Pool cần được sizing theo giới hạn tổng thể, không chỉ từng tiến trình.

## 5. Connection pool và vòng đời connection

### 5.1. Pool giúp gì?

Connection pool giữ một tập connection có thể tái sử dụng, tránh chi phí mở TCP/TLS và xác thực cho từng request.

Một connection thường đi qua vòng đời:

1. Pool tạo hoặc kiểm tra connection.
2. Request mượn connection.
3. Ứng dụng chạy câu lệnh/transaction.
4. Ứng dụng commit hoặc rollback.
5. Session được reset theo chính sách.
6. Connection được trả về pool hoặc bị loại bỏ nếu không còn an toàn.

### 5.2. Không trả connection khi transaction còn mở

Nếu code ném exception nhưng không rollback/đóng transaction đúng cách, connection có thể được trả về pool trong trạng thái không hợp lệ. Request tiếp theo mượn lại connection đó và gặp lỗi khó hiểu.

Dùng cấu trúc quản lý tài nguyên tương đương try/finally hoặc context manager:

```text
borrow connection
try:
    begin transaction
    execute statements
    commit
catch error:
    rollback if transaction is active
    classify and rethrow
finally:
    reset session if required
    return healthy connection to pool
    discard connection if broken
```

Đây là pseudocode, không phải cú pháp của một ngôn ngữ cụ thể. Driver/pool có thể tự rollback hoặc loại bỏ connection khi đóng, nhưng ứng dụng cần hiểu hợp đồng thực tế.

### 5.3. Connection chết không được tái sử dụng

Một connection có thể bị server đóng do idle timeout, restart, network interruption hoặc failover. Pool cần validation/lifetime phù hợp và phải loại bỏ connection lỗi khi driver báo session không còn dùng được.

Không chỉ kiểm tra socket còn mở ở phía client rồi cho rằng database session vẫn khỏe. Có thể cần ping nhẹ, validation query hoặc cơ chế kiểm tra của driver/pool.

### 5.4. Đặt timeout riêng cho từng giai đoạn

| Timeout | Giới hạn điều gì? | Khi hết hạn cần kiểm tra |
|---|---|---|
| Pool acquisition | Thời gian chờ mượn connection | Pool exhaustion, leak, concurrency. |
| Connect | Thiết lập network connection | DNS, route, listener, firewall. |
| TLS handshake | Bắt tay mã hóa | Certificate, CA, cipher, network. |
| Login/authentication | Hoàn tất đăng nhập | Secret, user state, auth provider. |
| Statement/query | Thời gian một câu SQL chạy | Plan, lock, tải và statement cancellation. |
| Transaction | Thời gian transaction được phép tồn tại | Transaction quá dài, khóa, snapshot. |
| Socket/read | Chờ dữ liệu từ server | Server chậm, network hoặc kết quả chưa xác định. |

Một timeout tổng ở API không thay thế timeout từng tầng. Nếu pool chờ 5 giây, connect 5 giây và query 30 giây, request có thể vượt deadline nhiều lần nếu không truyền deadline/cancellation xuyên các lớp.

## 6. Constraint là gì và vì sao DBMS báo lỗi?

Constraint là quy tắc được DBMS thực thi để bảo vệ tính hợp lệ của dữ liệu. Nó giúp nhiều ứng dụng và transaction cùng tuân thủ một nguồn quy tắc.

Ví dụ:

```sql
CREATE TABLE customers (
    customer_id BIGINT PRIMARY KEY,
    email VARCHAR(320) NOT NULL UNIQUE,
    age INTEGER CHECK (age >= 0)
);

CREATE TABLE orders (
    order_id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    total_amount DECIMAL(14, 2) NOT NULL
        CHECK (total_amount >= 0),
    FOREIGN KEY (customer_id)
        REFERENCES customers(customer_id)
);
```

Nếu dữ liệu vi phạm constraint, DBMS từ chối thao tác. Đây thường là **kết quả có chủ đích để bảo vệ tính toàn vẹn**, không phải sự cố hạ tầng.

### 6.1. PRIMARY KEY và UNIQUE

- PRIMARY KEY xác định duy nhất một hàng và không cho phép NULL.
- UNIQUE ngăn các giá trị trùng theo quy tắc của DBMS và index/constraint.
- Cách xử lý NULL trong UNIQUE có khác biệt giữa các hệ quản trị và cấu hình.

Ví dụ email đã được sử dụng. Nếu người dùng đăng ký cùng email, đây có thể là xung đột nghiệp vụ. Retry cùng câu INSERT không làm email trở nên duy nhất.

### 6.2. FOREIGN KEY

Foreign key bảo đảm giá trị tham chiếu tới hàng hợp lệ ở bảng cha theo quy tắc constraint.

Các lỗi thường gặp:

- Tạo đơn với customer_id không tồn tại.
- Xóa khách hàng đang được đơn hàng tham chiếu.
- Cập nhật khóa cha khi hàng con vẫn tham chiếu.
- Transaction đồng thời xóa/đổi dữ liệu cha trong lúc transaction khác thêm hàng con.

Đây có thể là lỗi đầu vào, thứ tự thao tác, race condition hoặc thiết kế vòng đời dữ liệu. Không tự động retry mọi FK violation.

### 6.3. NOT NULL

Cột bắt buộc không được nhận NULL. Lỗi thường chỉ ra ứng dụng bỏ sót trường bắt buộc, ORM không map đúng thuộc tính, default value không được áp dụng như dự kiến, migration/schema không đồng bộ với code, hoặc trigger/logic ghi tạo ra NULL.

Sửa mapping hoặc dữ liệu đầu vào; retry y nguyên thường không có ích.

### 6.4. CHECK

CHECK giới hạn giá trị theo biểu thức, ví dụ số lượng phải dương hoặc trạng thái thuộc tập cho phép. Lỗi thường là validation/business rule hoặc bug trong mapping.

Lưu ý: cách xử lý biểu thức CHECK có liên quan đến NULL tùy logic SQL ba giá trị và DBMS. Nếu muốn cấm NULL, cần NOT NULL riêng thay vì giả định CHECK tự làm điều đó.

### 6.5. Exclusion và constraint đặc thù

Một số DBMS hỗ trợ constraint nâng cao, chẳng hạn exclusion constraint của PostgreSQL để ngăn các khoảng thời gian chồng lấn theo quy tắc. Các hệ khác có thể dùng unique index, trigger hoặc cơ chế tương đương.

Hãy phân biệt tên constraint và loại quy tắc. Không phải mọi integrity error đều là duplicate key.

## 7. Phân loại constraint violation thành kết quả nghiệp vụ

### 7.1. UNIQUE conflict có thể là một trong nhiều trường hợp

Ví dụ cùng một email đã được đăng ký:

- Người dùng nhập email đã tồn tại: trả lỗi nghiệp vụ phù hợp.
- Hai request đăng ký cùng email đồng thời: một request thắng, request kia nhận unique conflict.
- Retry một request đã commit nhưng response bị mất: idempotency key có thể giúp trả lại kết quả cũ.
- Ứng dụng tạo trùng ID do bug: cần sửa logic sinh ID.

Không thể chỉ nhìn thấy “duplicate key” rồi luôn trả “email đã tồn tại”. Cần xác định đúng constraint, operation và phạm vi dữ liệu.

### 7.2. Upsert không phải cách xử lý mọi xung đột

Một số DBMS hỗ trợ UPSERT như INSERT ON CONFLICT hoặc INSERT ON DUPLICATE KEY UPDATE. Chúng hữu ích khi hợp đồng nghiệp vụ thật sự cho phép tạo mới hoặc cập nhật khi trùng.

Không dùng upsert để che lỗi dữ liệu. Nếu unique conflict ở cột khác với key dự kiến, cập nhật nhầm hàng có thể gây sai lệch dữ liệu hoặc lộ thông tin.

### 7.3. FK conflict có thể là 404, 409 hoặc lỗi nội bộ

Nếu người dùng tham chiếu một đối tượng không tồn tại, API có thể trả not found hoặc validation error. Nếu thao tác xóa đối tượng bị chặn vì đối tượng đang được sử dụng, có thể trả conflict theo hợp đồng. Nếu ứng dụng chắc chắn đã kiểm tra cha tồn tại nhưng FK vẫn thất bại do race, cần xử lý lại nghiệp vụ hoặc trả conflict phù hợp.

Không ánh xạ mã DBMS một cách máy móc sang HTTP; hãy xét ý nghĩa thao tác và hợp đồng API.

### 7.4. Không tiết lộ schema qua thông báo lỗi

Thông báo công khai nên nói điều người dùng cần biết: “Email này đã được sử dụng” hoặc “Không thể xóa bản ghi đang được tham chiếu”. Không gửi nguyên tên bảng, tên constraint, SQL text, connection string hay stack trace.

Log nội bộ có thể giữ mã lỗi và tên constraint theo chính sách bảo mật để hỗ trợ điều tra, nhưng không đưa dữ liệu nhạy cảm vào log.

## 8. Transaction errors: lỗi bên trong giao dịch

### 8.1. Deadlock

Deadlock xảy ra khi các transaction giữ khóa và chờ khóa của nhau tạo thành chu trình.

```mermaid
sequenceDiagram
    participant T1 as Transaction 1
    participant T2 as Transaction 2
    participant DB as Database
    T1->>DB: Khóa hàng A
    T2->>DB: Khóa hàng B
    T1->>DB: Chờ khóa hàng B
    T2->>DB: Chờ khóa hàng A
    DB->>DB: Phát hiện deadlock
    DB-->>T2: Chọn làm deadlock victim và rollback
    T1->>DB: Tiếp tục sau khi khóa được giải phóng
```

DBMS thường phát hiện chu trình và hủy một transaction để giải phóng deadlock. Transaction được chọn làm victim phải được ứng dụng xử lý theo mã lỗi cụ thể.

Cách giảm deadlock:

- Lấy khóa theo cùng thứ tự ở mọi luồng.
- Giữ transaction ngắn.
- Có index phù hợp để tránh khóa phạm vi quá rộng.
- Không gọi API ngoài hoặc chờ người dùng trong transaction.
- Cập nhật hàng theo thứ tự ổn định.
- Giảm mức cạnh tranh khi có thể.

Deadlock có thể retry, nhưng thường cần retry **toàn bộ transaction** trong transaction mới.

### 8.2. Serialization failure

Ở mức cô lập Serializable, DBMS có thể từ chối một transaction nếu lịch thực thi đồng thời không thể được xem như một thứ tự tuần tự hợp lệ.

Lỗi này không nhất thiết có nghĩa dữ liệu hỏng. Nó là cách DBMS bảo vệ tính đúng đắn khi phát hiện xung đột.

Ứng dụng nên:

1. Kết thúc transaction thất bại theo hướng dẫn driver/DBMS.
2. Bắt đầu transaction mới.
3. Đọc lại dữ liệu và điều kiện.
4. Chạy lại toàn bộ logic.
5. Giới hạn số lần retry và tổng thời gian.

Không chỉ chạy lại câu UPDATE cuối, vì các quyết định trước đó có thể dựa trên snapshot đã cũ.

### 8.3. Lock wait timeout

Một transaction có thể chờ khóa lâu hơn thời gian cho phép. Đây không giống deadlock: có thể không có chu trình, chỉ có một transaction giữ khóa quá lâu.

Hành vi sau timeout khác nhau giữa DBMS và cấu hình:

- Có engine chỉ rollback statement.
- Có engine đánh dấu hoặc rollback toàn transaction theo loại lỗi/cấu hình.
- Session có thể vẫn mở nhưng transaction state cần được kiểm tra.

Không giả định lock timeout luôn có cùng hậu quả như deadlock. Đọc tài liệu DBMS/driver, rollback hoặc kết thúc transaction đúng cách rồi mới tái sử dụng connection.

### 8.4. Statement timeout và cancellation

Query timeout có thể khiến driver yêu cầu hủy statement. DBMS có thể dừng câu lệnh, nhưng trạng thái transaction còn lại tùy engine.

Ví dụ PostgreSQL, sau một lỗi SQL trong transaction thường transaction ở trạng thái aborted cho tới khi ROLLBACK hoặc ROLLBACK TO SAVEPOINT. Với hệ khác, statement có thể được rollback riêng và transaction vẫn tiếp tục.

Timeout cũng không chứng minh câu lệnh chưa có hiệu ứng ở mọi hệ thống; phải hiểu ranh giới thực thi và trạng thái commit.

### 8.5. Transaction state không hợp lệ

Các tình huống:

- Gọi COMMIT sau khi transaction đã rollback.
- Dùng connection đang ở trạng thái failed transaction.
- Quên đóng transaction trước khi trả connection về pool.
- Lồng transaction theo cách driver không hỗ trợ.
- Dùng savepoint sau khi transaction đã kết thúc.
- Thực hiện thao tác trên connection khác với connection đã BEGIN.

Đây thường là lỗi luồng điều khiển hoặc quản lý tài nguyên. Retry không sửa được bug nếu ứng dụng vẫn dùng cùng trạng thái sai.

## 9. SQLSTATE: phân loại lỗi có cấu trúc

SQLSTATE là mã trạng thái SQL chuẩn gồm năm ký tự chữ/số. Nhiều DBMS và driver cung cấp SQLSTATE cùng vendor-specific code.

Một số class hữu ích:

| SQLSTATE class | Nhóm | Cách hiểu |
|---|---|---|
| 08 | Connection Exception | Lỗi kết nối hoặc session. |
| 22 | Data Exception | Dữ liệu/giá trị không hợp lệ, ví dụ chuyển kiểu. |
| 23 | Integrity Constraint Violation | Vi phạm constraint. |
| 25 | Invalid Transaction State | Trạng thái transaction không hợp lệ. |
| 28 | Invalid Authorization Specification | Lỗi xác thực/ủy quyền đăng nhập. |
| 40 | Transaction Rollback | Transaction bị rollback, gồm một số deadlock/serialization failure. |
| 42 | Syntax Error or Access Rule Violation | Cú pháp, đối tượng hoặc quyền truy cập ở mức câu lệnh. |
| 53 | Insufficient Resources | Thiếu tài nguyên. |
| 55 | Object Not in Prerequisite State | Một số lỗi trạng thái đối tượng/lock. |
| 57 | Operator Intervention | Một số lỗi hủy, shutdown hoặc can thiệp vận hành. |

Các class là nhóm tổng quát; cần xem subcode cụ thể và tài liệu driver/DBMS. Không phải mọi lỗi trong một class đều có cùng chính sách retry.

### 9.1. Ví dụ SQLSTATE PostgreSQL thường gặp

| SQLSTATE | Tên thường dùng | Gợi ý xử lý |
|---|---|---|
| 23505 | unique_violation | Xác định constraint; xử lý conflict nghiệp vụ hoặc idempotency. |
| 23503 | foreign_key_violation | Kiểm tra đối tượng cha, thứ tự thao tác và race. |
| 23502 | not_null_violation | Sửa dữ liệu/mapping. |
| 23514 | check_violation | Sửa đầu vào hoặc logic nghiệp vụ. |
| 40001 | serialization_failure | Retry toàn transaction trong transaction mới. |
| 40P01 | deadlock_detected | Rollback và retry toàn transaction có giới hạn. |
| 55P03 | lock_not_available | Xử lý theo chính sách khóa/timeout; không mặc định retry vô hạn. |
| 57014 | query_canceled | Kiểm tra timeout/cancellation và transaction state. |
| 08006 | connection_failure | Xác định thời điểm lỗi; có thể là kết quả chưa xác định nếu quanh COMMIT. |
| 53300 | too_many_connections | Kiểm tra pool và giới hạn kết nối. |

Bảng này là ví dụ cho PostgreSQL, không phải ánh xạ chung cho mọi DBMS.

### 9.2. SQLSTATE và vendor code cần dùng cùng nhau

Driver có thể cung cấp SQLSTATE, vendor error number, exception class/type, constraint name, message và chỉ dẫn connection/session có còn dùng được không.

Nên xây bộ phân loại dựa trên các trường có cấu trúc. Tránh parse chuỗi thông báo như “duplicate entry” vì ngôn ngữ, phiên bản và driver có thể thay đổi nội dung.

## 10. Mã lỗi theo DBMS: ví dụ để nhận diện

| DBMS | Lỗi ví dụ | Nhóm | Lưu ý |
|---|---|---|---|
| PostgreSQL | 23505, 23503, 40001, 40P01 | Constraint, transaction | SQLSTATE hữu ích cho phân loại. |
| MySQL InnoDB | 1062, 1452, 1451, 1205, 1213 | Unique, FK, lock timeout, deadlock | Xem cả error number và SQLSTATE từ driver. |
| SQL Server | 2601, 2627, 547, 1205 | Unique/index, FK/CHECK, deadlock | Có thể dùng number và XACT_STATE để hiểu transaction. |
| SQLite | SQLITE_CONSTRAINT_UNIQUE, SQLITE_CONSTRAINT_FOREIGNKEY, SQLITE_BUSY, SQLITE_LOCKED | Constraint, contention | Có extended result code; một writer tại một thời điểm. |
| Oracle | ORA-00001, ORA-02291, ORA-02292, ORA-02290, ORA-00060, ORA-08177 | Unique, FK, CHECK, deadlock, serialization | Xem mã lỗi và phạm vi statement/transaction bị ảnh hưởng. |

### 10.1. MySQL

- 1062 thường chỉ duplicate entry cho unique key.
- 1452 thường là child row không thỏa foreign key.
- 1451 thường là không thể xóa/cập nhật parent vì còn child tham chiếu.
- 1213 là deadlock victim trong InnoDB.
- 1205 là lock wait timeout; hành vi rollback có thể phụ thuộc cấu hình như innodb_rollback_on_timeout.
- 2006/2013 có thể liên quan server gone away hoặc mất kết nối; quanh COMMIT cần xử lý kết quả chưa xác định.

### 10.2. SQL Server

- 2601/2627 thường liên quan duplicate key ở unique index/constraint.
- 547 thường liên quan vi phạm constraint như FK hoặc CHECK.
- 1205 là deadlock victim.
- Error timeout của client/driver không đồng nghĩa DBMS đã rollback transaction.
- Dùng XACT_STATE() và @@TRANCOUNT trong ngữ cảnh thích hợp để kiểm tra transaction state; SET XACT_ABORT ảnh hưởng cách một số lỗi làm transaction bị hủy.

### 10.3. SQLite

- SQLITE_CONSTRAINT có các extended code cho UNIQUE, PRIMARY KEY, FOREIGN KEY, CHECK và NOT NULL.
- SQLITE_BUSY thường phản ánh tranh chấp khóa/tài nguyên ghi.
- SQLITE_LOCKED liên quan trạng thái khóa khác và có thể cần xem connection/shared-cache context.
- Busy timeout có thể giúp chờ ngắn khi writer đang bận, nhưng SQLite vẫn chỉ cho một writer tại một thời điểm.

### 10.4. Oracle

- ORA-00001: unique constraint/index bị vi phạm.
- ORA-02291: không tìm thấy parent key cho foreign key.
- ORA-02292: còn child record khi xóa/cập nhật parent.
- ORA-02290: check constraint bị vi phạm.
- ORA-00060: deadlock được phát hiện; thường statement gây deadlock bị rollback.
- ORA-08177: không thể serialize access trong mức cô lập Serializable; ứng dụng có thể cần retry transaction.

Hành vi chính xác phụ thuộc statement, transaction và phiên bản. Đừng áp dụng một quy tắc retry cho mọi ORA error.

## 11. Ma trận quyết định: retry, sửa dữ liệu hay dừng?

| Nhóm lỗi | Ví dụ | Retry tự động? | Hành động phù hợp |
|---|---|---|---|
| DNS/host sai cố định | Hostname không tồn tại | Không | Sửa cấu hình/DNS. |
| Network tạm thời trước khi gửi SQL | Connection reset lúc connect | Có thể | Backoff, thử kết nối mới trong deadline. |
| Authentication sai | Password/user không hợp lệ | Không | Sửa secret, account hoặc auth config. |
| TLS certificate invalid | Certificate hết hạn/hostname sai | Không | Sửa certificate/trust chain. |
| Pool acquisition timeout | Không mượn được connection | Không retry tức thời | Kiểm tra leak, pool size, query/transaction dài. |
| DB quá tải/too many connections | Server hết connection slot | Có điều kiện | Giảm tải, backoff, giới hạn retry và xử lý capacity. |
| UNIQUE conflict | Email/ID đã tồn tại | Thường không | Trả conflict hoặc xử lý idempotency/upsert theo hợp đồng. |
| FK violation | Parent không tồn tại/đang được tham chiếu | Thường không | Sửa đầu vào, thứ tự thao tác hoặc trả conflict. |
| NOT NULL/CHECK | Thiếu trường/giá trị sai | Không | Validation và sửa logic. |
| Deadlock | DBMS hủy transaction | Có thể | Retry toàn transaction. |
| Serialization failure | Lịch giao dịch không hợp lệ | Có thể | Retry toàn transaction với snapshot mới. |
| Lock timeout | Chờ khóa quá lâu | Tùy DBMS/state | Kết thúc transaction đúng cách, rồi quyết định retry. |
| Query timeout | Statement bị hủy hoặc client ngừng chờ | Tùy trạng thái | Xác minh transaction/session; không giả định chưa thực thi. |
| Connection lost quanh COMMIT | Commit ACK bị mất | Không retry mù quáng | Tra cứu cùng operation ID/idempotency key. |
| Syntax/permission error | SQL sai, thiếu quyền | Không | Sửa code hoặc quyền triển khai. |
| Storage/I/O failure | Disk hoặc log write lỗi | Không tự retry vô hạn | Báo vận hành, bảo toàn trạng thái và xử lý theo runbook. |

## 12. Quy tắc retry đúng ranh giới

### 12.1. Retry kết nối trước khi gửi câu lệnh

Nếu kết nối thất bại trước khi DBMS nhận request, có thể thử kết nối mới khi lỗi thuộc nhóm transient. Mỗi lần thử cần timeout hữu hạn, exponential backoff và jitter, giới hạn số lần và tổng deadline, không retry sai mật khẩu/certificate vô hạn, và không tạo một pool mới cho mỗi lần retry.

### 12.2. Retry statement hay retry transaction?

Chỉ retry một statement khi DBMS/driver xác nhận statement thất bại theo cách không làm transaction rơi vào trạng thái không hợp lệ, statement có thể được chạy lại an toàn, các quyết định và dữ liệu đầu vào trước đó vẫn còn đúng, và không có side effect ngoài DBMS đã xảy ra.

Với deadlock hoặc serialization failure, thông thường phải retry toàn bộ transaction trong transaction mới. Một câu lệnh cuối có thể phụ thuộc vào các lần đọc trước đó đã trở nên lỗi thời.

### 12.3. Transaction retry phải chạy lại từ đầu

```text
for attempt in 1..MAX_ATTEMPTS:
    begin a new transaction
    try:
        read current state
        validate business conditions
        perform all database changes
        write idempotency/outbox records if needed
        commit
        return success
    catch retryable_transaction_error:
        rollback or close failed transaction
        if deadline exhausted:
            return temporary failure
        wait with exponential backoff and jitter
        continue
    catch permanent_error:
        rollback if needed
        return mapped business/application error
```

Đây là pseudocode. Trong code thật, phải phân biệt lỗi trước commit, lỗi trong commit và connection state. Giữ operation ID ổn định xuyên suốt các lần retry.

### 12.4. Đừng retry lỗi nghiệp vụ như lỗi hạ tầng

Nếu số lượng đặt mua vượt tồn kho, retry ngay không tạo thêm hàng. Nếu email đã tồn tại, retry INSERT không làm email trở nên duy nhất. Nếu CHECK từ chối số tiền âm, retry cùng payload là vô ích.

Ứng dụng có thể yêu cầu người dùng sửa dữ liệu hoặc tạo một ý định nghiệp vụ mới.

### 12.5. Retry cần giới hạn và tránh retry storm

Dùng exponential backoff:

\[
d_n = \min(d_{\max}, d_0 \times 2^n)
\]

Thêm jitter:

\[
wait_n \sim Uniform(0, d_n)
\]

Đặt max attempts, deadline, retry budget và cancellation. Tránh retry lồng ở API, repository, ORM và driver mà không tính tổng số lần thực thi. Nếu nhiều tầng mỗi tầng thử lại 3 lần, một request có thể tạo ra số lần thử lớn hơn dự kiến.

## 13. Xử lý transaction và connection sau lỗi

### 13.1. Luôn biết transaction đang ở trạng thái nào

Sau lỗi, cần xác định transaction còn active không, statement vừa lỗi có được rollback riêng không, toàn transaction đã bị rollback chưa, session có ở trạng thái failed/aborted không, connection còn khỏe không, và có thể tiếp tục trên cùng connection hay phải bỏ nó.

Các câu hỏi này phụ thuộc DBMS và driver. Không giả định mọi exception đều đóng transaction hoặc mọi connection vẫn dùng được.

### 13.2. Savepoint chỉ dùng cho lỗi có thể phục hồi ở phạm vi statement

```sql
BEGIN;

INSERT INTO import_batches(batch_id, status)
VALUES (9001, 'PROCESSING');

SAVEPOINT before_optional_row;

INSERT INTO optional_attributes(batch_id, attribute_name, attribute_value)
VALUES (9001, 'color', 'blue');

-- Nếu lỗi này thuộc trường hợp có thể bỏ qua:
ROLLBACK TO SAVEPOINT before_optional_row;

UPDATE import_batches
SET status = 'COMPLETED'
WHERE batch_id = 9001;

COMMIT;
```

Ví dụ chỉ có ý nghĩa khi nghiệp vụ cho phép bỏ qua thuộc tính tùy chọn và DBMS/driver hỗ trợ savepoint như dự kiến. Không dùng savepoint để che lỗi dữ liệu bắt buộc hoặc giả định có thể tiếp tục sau mọi loại transaction failure.

### 13.3. Rollback không hoàn tác side effect bên ngoài

Nếu transaction đã gửi email, gọi API thanh toán hoặc publish message trước khi rollback, database không thể tự thu hồi hiệu ứng đó. Dùng transactional outbox và idempotency ở dịch vụ nhận để tách ngoại tác khỏi transaction DBMS.

### 13.4. Khi nào phải loại connection khỏi pool?

Nên loại connection khi driver báo session đã mất, protocol bị lỗi, socket bị đóng hoặc connection state không thể tin cậy. Nếu lỗi chỉ là một constraint violation và session vẫn hợp lệ, connection có thể tiếp tục sau khi xử lý transaction state theo DBMS.

Không loại mọi connection chỉ vì một câu INSERT bị UNIQUE conflict; cũng không giữ connection đã mất chỉ vì object phía ứng dụng vẫn còn tham chiếu.

## 14. Ánh xạ lỗi database sang API/application

### 14.1. Tách lỗi nội bộ và thông báo bên ngoài

```text
Database exception
    -> classify by SQLSTATE / vendor code / constraint
    -> determine transaction and connection state
    -> map to domain/application error
    -> return safe API response
    -> log structured diagnostic fields
```

Ví dụ phản hồi:

| Tình huống | Phản hồi ứng dụng có thể phù hợp | Ghi chú |
|---|---|---|
| Request sai/thiếu trường | 400 hoặc 422 | Chỉ ra trường cần sửa. |
| Email đã tồn tại | 409 Conflict | Chỉ trả chi tiết phù hợp với chính sách riêng tư. |
| Đối tượng tham chiếu không tồn tại | 404 hoặc 422 | Theo hợp đồng API. |
| Không thể xóa do còn quan hệ phụ thuộc | 409 Conflict | Giải thích điều kiện nghiệp vụ. |
| DB tạm thời không sẵn sàng | 503 Service Unavailable | Có thể kèm Retry-After nếu phù hợp. |
| Deadline/request timeout | 504 Gateway Timeout hoặc trạng thái ứng dụng phù hợp | Kết quả ghi có thể chưa xác định; client dùng operation ID. |
| Lỗi lập trình/schema/permission | 500 Internal Server Error | Log và xử lý vận hành; không lộ chi tiết DBMS. |

Mã HTTP là lựa chọn theo hợp đồng API, không phải ánh xạ bắt buộc từ SQLSTATE.

### 14.2. Không biến mọi lỗi thành 500

Nếu UNIQUE conflict là kết quả dự kiến trong quy trình đăng ký, có thể trả lỗi conflict rõ ràng. Nếu thiếu trường bắt buộc, nên phát hiện ở validation trước khi gửi SQL và trả 400/422. Nhưng validation ở ứng dụng không thay thế constraint DBMS vì hai request có thể cạnh tranh.

### 14.3. Không trả raw database message

Không đưa ra client SQL text và bind values, tên schema/table/constraint nội bộ, hostname/IP/port và connection string, stack trace hoặc driver internals, hay dữ liệu của hàng khác bị conflict.

Thông báo nên hữu ích nhưng không tiết lộ cấu trúc và dữ liệu của người khác.

### 14.4. Dùng error code ổn định trong domain

Ví dụ domain error:

```json
{
  "code": "EMAIL_ALREADY_REGISTERED",
  "message": "Email này đã được sử dụng.",
  "request_id": "req-7f31"
}
```

Không dùng nguyên vendor code làm hợp đồng công khai. Có thể giữ SQLSTATE/vendor code trong log nội bộ và ánh xạ thành mã nghiệp vụ ổn định.

## 15. Validation ở ứng dụng và constraint ở DBMS

Hai lớp này bổ sung nhau:

- **Application validation:** phản hồi sớm, thông báo dễ hiểu, giảm request không hợp lệ.
- **Database constraint:** bảo vệ dữ liệu trước concurrency, bug, script quản trị và các ứng dụng khác cùng ghi.

Ví dụ ứng dụng kiểm tra email đã tồn tại:

```sql
SELECT 1
FROM customers
WHERE email = :email;
```

Sau đó mới INSERT vẫn có race:

1. Session A SELECT và không thấy email.
2. Session B SELECT và cũng không thấy.
3. Cả hai cùng INSERT.
4. UNIQUE constraint chỉ cho một session commit.

Do đó không được bỏ UNIQUE constraint chỉ vì đã có validation. Ứng dụng phải xử lý conflict từ DBMS như một kết quả có thể xảy ra trong concurrency.

Tương tự, kiểm tra tồn kho trước khi trừ không đủ nếu không có điều kiện cập nhật nguyên tử hoặc khóa phù hợp.

## 16. Phân biệt lỗi dự kiến, lỗi có thể retry và lỗi cần vận hành can thiệp

Một hệ thống tốt không chỉ có hai loại “thành công/thất bại”. Có thể phân loại:

| Nhóm | Ví dụ | Chủ thể xử lý chính |
|---|---|---|
| Validation/business rejection | CHECK, unique conflict, hết hàng | Người dùng/luồng nghiệp vụ |
| Transient infrastructure | DNS resolver tạm lỗi, DB restart, network reset trước khi gửi SQL | Retry policy và vận hành |
| Transaction concurrency | Deadlock, serialization failure | Transaction retry logic |
| Ambiguous outcome | Mất ACK quanh COMMIT | Idempotency/đối soát |
| Configuration/permanent | Sai password, certificate, schema mismatch | DevOps/DBA/developer |
| Resource exhaustion | Pool cạn, connection limit, disk full | Vận hành và thiết kế capacity |
| Programming defect | Sai transaction scope, SQL sai, mapping sai | Developer |
| Data integrity incident | Constraint bị vô hiệu hóa hoặc dữ liệu ngoài quy tắc | DBA/data owner và incident process |

Phân loại đúng giúp gửi lỗi tới đúng nhóm và tránh retry làm tăng sự cố.

## 17. Quan sát và log lỗi có cấu trúc

### 17.1. Trường log nên có

- Request/correlation ID.
- Tên service, endpoint và operation.
- DBMS/driver version hoặc connection pool name.
- Exception class/type.
- SQLSTATE và vendor error code.
- Constraint name nếu có và được phép ghi.
- Transaction attempt number.
- Pool acquisition, connect, query và commit duration.
- Transaction state/connection state nếu driver cung cấp.
- Số hàng bị ảnh hưởng.
- Kết quả retry: attempt, delay, success/failure.
- Operation ID/idempotency key ở dạng đã bảo vệ.

### 17.2. Metrics cần theo dõi

- Connection pool active/idle/pending và acquisition timeout.
- Connection creation/failure, authentication failure và TLS error.
- Query/statement timeout theo loại.
- Deadlock, serialization failure và lock wait timeout.
- Constraint violation theo loại constraint.
- Transaction duration và transaction chưa kết thúc.
- Retry rate, retry success rate và retry budget exhausted.
- Ambiguous commit count và số operation cần đối soát.
- Database connection count, CPU, I/O, memory và replication lag.

Một đợt tăng unique conflict có thể là thay đổi hành vi người dùng hoặc bug retry; tăng pool timeout có thể là query chậm hoặc leak. Metrics phải gắn với endpoint/operation để tìm nguyên nhân.

### 17.3. Không log dữ liệu nhạy cảm

Không log mật khẩu, token, full connection string, số thẻ, thông tin xác thực hoặc toàn bộ payload chứa PII. Với SQL, tránh log bind values nhạy cảm. Dùng request ID và operation ID để nối sự kiện mà không sao chép dữ liệu cá nhân.

## 18. Ví dụ luồng đăng ký và tạo đơn

### 18.1. Đăng ký tài khoản

Quy trình:

1. Validate định dạng email và mật khẩu ở ứng dụng.
2. Thử INSERT.
3. Nếu unique conflict đúng constraint email, trả domain error.
4. Nếu connection lỗi trước khi INSERT được gửi, có thể thử kết nối lại.
5. Nếu mất kết nối quanh COMMIT, tra cứu theo registration operation ID hoặc định danh idempotency.
6. Nếu deadlock/serialization failure, retry toàn transaction khi phù hợp.

Không chạy SELECT trước rồi cho rằng sẽ không có duplicate; UNIQUE constraint mới là hàng rào cuối cùng.

### 18.2. Tạo đơn và trừ tồn kho

```sql
BEGIN;

UPDATE inventory
SET available = available - :quantity
WHERE product_id = :product_id
  AND :quantity > 0
  AND available >= :quantity;

-- Ứng dụng phải xác nhận đúng một hàng được cập nhật.
-- Nếu không có hàng: rollback và trả kết quả nghiệp vụ phù hợp.

INSERT INTO orders (
    order_id, customer_id, status
)
VALUES (
    :order_id, :customer_id, 'PENDING_PAYMENT'
);

INSERT INTO order_items (
    order_id, product_id, quantity
)
VALUES (
    :order_id, :product_id, :quantity
);

COMMIT;
```

Nếu DBMS báo deadlock/serialization failure và transaction đã rollback, chạy lại toàn bộ logic trong transaction mới, đọc lại tồn kho và điều kiện. Nếu mất kết nối khi COMMIT, tra cứu cùng order operation ID/idempotency key. Không tạo order ID/key mới cho cùng ý định chỉ vì timeout.

### 18.3. Ghi nhận lỗi theo đúng nhóm

- Tồn kho không đủ: business rejection, không retry liên tục.
- FK customer không tồn tại: kiểm tra đầu vào/đồng thời, không retry mù.
- UNIQUE order operation ID: có thể là duplicate request; so fingerprint và phát lại kết quả nếu hợp đồng idempotency cho phép.
- Deadlock: retry toàn transaction có giới hạn.
- Database unreachable trước khi gửi SQL: thử kết nối lại theo backoff.
- Commit ACK bị mất: ambiguous outcome, tra cứu theo operation ID.

## 19. Checklist xử lý một lỗi database trong production

Khi nhận alert hoặc exception:

1. Xác định request, endpoint và operation bị ảnh hưởng.
2. Xác định lỗi xảy ra ở pool, connect, TLS, login, query, transaction hay commit.
3. Thu SQLSTATE, vendor code, exception type và constraint name.
4. Xác định câu lệnh đã được gửi tới DBMS chưa.
5. Kiểm tra connection còn khỏe không.
6. Kiểm tra transaction active, aborted hay đã kết thúc.
7. Phân loại lỗi permanent, business, transient, concurrency hay ambiguous.
8. Chỉ retry nếu lỗi và trạng thái transaction cho phép.
9. Retry toàn transaction khi lỗi concurrency yêu cầu.
10. Dùng cùng operation ID/idempotency key khi kết quả chưa xác định.
11. Rollback/reset hoặc loại connection trước khi trả về pool.
12. Ánh xạ lỗi sang phản hồi an toàn.
13. Ghi metrics/log không chứa secret hoặc PII không cần thiết.
14. Theo dõi xem lỗi có tăng theo tải, deploy, DBMS restart hay thay đổi schema không.
15. Nếu có dấu hiệu mất dữ liệu hoặc constraint bị vô hiệu hóa, chuyển sang quy trình incident/data integrity.

## 20. Bài tập tình huống

**Tình huống 1 — Sai mật khẩu database.** Ứng dụng nhận authentication failure và thử kết nối lại 20 lần mỗi giây. Cần xử lý thế nào?

**Gợi ý:** đây thường là lỗi cấu hình/credential, không phải transient. Dừng retry dồn dập, kiểm tra secret rotation, account state và quyền; không log mật khẩu.

**Tình huống 2 — Pool acquisition timeout.** Database vẫn hoạt động, nhưng request không mượn được connection. Có phải DBMS đã từ chối kết nối không?

**Gợi ý:** chưa chắc. Pool có thể hết connection khả dụng do leak, transaction/query dài hoặc pool size. Kiểm tra pool metrics và thời gian giữ connection trước khi tăng retry.

**Tình huống 3 — DNS tạm thời lỗi.** Hostname database không phân giải được trong một khoảng ngắn. Khi nào retry có ích?

**Gợi ý:** nếu cấu hình hostname đúng và resolver gặp lỗi transient, retry có backoff/jitter có thể giúp. Nếu hostname sai cố định, phải sửa cấu hình.

**Tình huống 4 — TLS certificate hết hạn.** Ứng dụng không kết nối được vì chứng chỉ hết hạn. Có nên tắt certificate verification?

**Gợi ý:** không. Sửa certificate, CA chain, hostname và đồng hồ hệ thống. Retry không khắc phục lỗi cấu hình.

**Tình huống 5 — Duplicate email.** Hai người dùng đăng ký cùng email gần như đồng thời. Cả hai đã SELECT và không thấy email. Vì sao một INSERT vẫn thất bại?

**Gợi ý:** cả hai kiểm tra trước khi bên nào commit. UNIQUE constraint phân xử cạnh tranh; ứng dụng phải xử lý unique conflict như kết quả nghiệp vụ.

**Tình huống 6 — Foreign key.** Tạo order với customer_id không tồn tại. Có nên retry sau 100 ms?

**Gợi ý:** không theo mặc định. Kiểm tra customer ID và trạng thái nghiệp vụ. Chỉ thử lại nếu có một race transient được xác định và logic có thể đọc lại dữ liệu.

**Tình huống 7 — CHECK constraint.** API gửi quantity = -2 và DBMS trả check violation. Lỗi thuộc nhóm nào?

**Gợi ý:** validation/business data error. Trả thông báo đầu vào không hợp lệ; không retry cùng payload.

**Tình huống 8 — Deadlock.** PostgreSQL trả SQLSTATE 40P01 sau khi hai transaction khóa hàng theo thứ tự ngược. Ứng dụng nên chạy lại câu UPDATE cuối hay toàn transaction?

**Gợi ý:** retry toàn transaction trong transaction mới, đọc lại dữ liệu và điều kiện. Đồng thời chuẩn hóa thứ tự lấy khóa để giảm deadlock.

**Tình huống 9 — Serialization failure.** Transaction ở mức Serializable bị SQLSTATE 40001. Có nghĩa DBMS đã hỏng dữ liệu không?

**Gợi ý:** không. DBMS từ chối một lịch giao dịch không thể tuần tự hóa. Rollback và retry toàn bộ logic trong transaction mới nếu chính sách cho phép.

**Tình huống 10 — Lock timeout.** MySQL trả 1205. Có thể giả định toàn transaction đã rollback giống deadlock 1213 không?

**Gợi ý:** không. InnoDB có thể chỉ rollback statement khi lock wait timeout, trừ khi cấu hình thay đổi hành vi. Phải kiểm tra transaction state và kết thúc đúng cách trước khi tái sử dụng connection.

**Tình huống 11 — Mất kết nối khi COMMIT.** Driver báo connection failure ngay sau khi gửi COMMIT. Client nên tạo request mới với idempotency key mới không?

**Gợi ý:** không. Kết quả có thể đã commit. Tra cứu hoặc retry cùng operation ID/key để không tạo hiệu ứng hai lần.

**Tình huống 12 — Transaction aborted.** PostgreSQL trả lỗi ở một câu INSERT, sau đó ứng dụng tiếp tục SELECT trong cùng transaction và nhận lỗi transaction aborted. Vì sao?

**Gợi ý:** transaction PostgreSQL đã ở trạng thái failed sau lỗi; cần ROLLBACK hoặc ROLLBACK TO SAVEPOINT trước khi tiếp tục.

**Tình huống 13 — Connection trả về pool khi chưa rollback.** Request A lỗi giữa transaction, connection được trả về pool. Request B mượn lại và thấy dữ liệu/session state bất thường. Cần sửa ở đâu?

**Gợi ý:** quản lý transaction trong try/finally, rollback/reset session và loại connection hỏng trước khi trả về pool. Không để transaction mở rò rỉ qua request.

**Tình huống 14 — Timeout query.** API timeout sau 2 giây nhưng DBMS vẫn có thể đang chạy query. Ứng dụng có nên gửi lại ngay cùng câu lệnh ghi?

**Gợi ý:** không trước khi hiểu cancellation và transaction state. Nếu câu lệnh có thể đã thực thi, dùng operation ID/idempotency và kiểm tra kết quả; thiết lập timeout/cancellation xuyên các tầng.

**Tình huống 15 — Constraint name lộ ra ngoài.** API trả nguyên thông báo duplicate key violates constraint customers_email_key. Rủi ro là gì?

**Gợi ý:** lộ tên schema/constraint và chi tiết nội bộ. Log nội bộ có thể lưu chẩn đoán; client nhận domain error như EMAIL_ALREADY_REGISTERED theo chính sách.

**Tình huống 16 — DB hết connection.** Nhiều instance ứng dụng mỗi instance có pool lớn hơn mức cần thiết, DB báo too many connections. Có nên chỉ tăng max_connections?

**Gợi ý:** chưa. Tính tổng pool trên mọi instance, kiểm tra leak và query/transaction dài, cân nhắc pooler/giới hạn concurrency và tài nguyên server trước khi nâng giới hạn.

**Tình huống 17 — UNIQUE conflict ở constraint khác.** Code bắt mọi unique violation rồi trả kết quả đơn cũ. Một unique constraint trên SKU cũng bị vi phạm. Lỗi thiết kế ở đâu?

**Gợi ý:** ứng dụng không xác định đúng constraint/scope. Chỉ conflict trên idempotency key phù hợp mới có thể là replay; duplicate SKU là lỗi dữ liệu/nghiệp vụ khác.

**Tình huống 18 — Retry lồng nhau.** API retry 3 lần, repository retry 3 lần và driver retry 3 lần. Vì sao nguy hiểm?

**Gợi ý:** số lần thực thi có thể nhân lên, gây retry storm và tải tăng. Cần một chính sách retry có ownership rõ, deadline và budget xuyên các tầng.

## Tổng kết

**Lỗi kết nối, lỗi ràng buộc và lỗi giao dịch cần được phân loại theo nguyên nhân và trạng thái thực tế của DBMS.** Lỗi DNS/TLS/authentication/pool thường cần xử lý cấu hình hoặc tài nguyên; UNIQUE/FK/NOT NULL/CHECK thường phản ánh quy tắc dữ liệu; deadlock và serialization failure có thể cần retry toàn transaction; mất kết nối quanh COMMIT là kết quả chưa xác định cần idempotency và đối soát.

Hãy dùng SQLSTATE, vendor code, exception type và constraint name để phân loại có cấu trúc. Sau lỗi, kiểm tra transaction và connection state trước khi tái sử dụng pool. Chỉ retry lỗi transient hoặc concurrency đã được xác định, có backoff/jitter, giới hạn attempts và deadline. Không retry mù quáng lỗi nghiệp vụ, xác thực hoặc kết quả commit chưa rõ.

Khi ứng dụng ánh xạ lỗi DBMS thành domain error rõ ràng, log đủ chẩn đoán nhưng không lộ dữ liệu nhạy cảm, và kiểm thử các tình huống cạnh tranh/mất kết nối, hệ thống sẽ xử lý lỗi có kiểm soát hơn. **Phân loại đúng trước khi hành động** giúp tránh dữ liệu trùng, transaction rò rỉ, retry storm và thông báo sai cho người dùng.

