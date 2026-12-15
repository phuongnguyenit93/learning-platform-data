# Hệ nhúng và hệ máy khách–máy chủ: vị trí chạy và cách truy cập

> **Chương:** Kiến trúc cơ sở dữ liệu  
> **Phạm vi:** `DATABASE_FUNDAMENTALS` — nền tảng về hệ quản trị cơ sở dữ liệu, mô hình quan hệ và phi quan hệ, bảng, khóa và ràng buộc toàn vẹn, chuẩn hóa, SQL, giao dịch, truy cập đồng thời, chỉ mục cùng nguyên tắc chọn, kết nối và vận hành kho dữ liệu.

## 1. Cùng là cơ sở dữ liệu, vì sao cách triển khai lại khác nhau?

Hãy xét hai ứng dụng quản lý công việc:

- **Ứng dụng ghi chú trên laptop:** người dùng cài ứng dụng, tắt mạng vẫn mở được danh sách công việc. Mọi thay đổi được lưu trên máy của người dùng.
- **Ứng dụng quản lý công việc của doanh nghiệp:** nhân viên ở nhiều máy cùng mở các công việc, phân công nhiệm vụ và cập nhật trạng thái. Thay đổi của người này cần xuất hiện với người khác theo quy tắc của hệ thống.

Cả hai đều cần dữ liệu có cấu trúc, truy vấn, giao dịch và ràng buộc. Tuy nhiên, **vị trí phần mềm quản trị cơ sở dữ liệu chạy** và **cách ứng dụng truy cập vào nó** rất khác nhau.

Hai mô hình cơ bản được dùng để giải thích sự khác biệt là:

1. **Hệ nhúng (embedded database):** bộ máy cơ sở dữ liệu được tích hợp vào tiến trình ứng dụng, thường đọc/ghi tệp dữ liệu cục bộ. Ví dụ tiêu biểu là SQLite.
2. **Hệ máy khách–máy chủ (client–server database):** bộ máy DBMS chạy như dịch vụ/tiến trình riêng; các máy khách kết nối qua giao thức, thường là TCP/IP hoặc socket cục bộ. Ví dụ tiêu biểu là PostgreSQL và MySQL Server.

Đây là **hai cách tổ chức và truy cập hệ quản trị dữ liệu**. Chúng không đồng nghĩa với hai loại mô hình dữ liệu. SQLite là hệ cơ sở dữ liệu **quan hệ** dùng SQL nhưng chạy theo mô hình nhúng; PostgreSQL cũng là hệ quan hệ dùng SQL nhưng chạy theo mô hình máy khách–máy chủ.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Vẽ được đường đi của một thao tác đọc/ghi trong mô hình nhúng và mô hình máy khách–máy chủ.
2. Xác định dữ liệu nằm ở máy nào, ai sở hữu tệp dữ liệu và lỗi tại máy nào sẽ ảnh hưởng đến ứng dụng.
3. Phân biệt kết nối tới tệp cơ sở dữ liệu với kết nối tới một DBMS qua endpoint, cổng và tài khoản.
4. Giải thích các hệ quả về đồng thời, mạng, bảo mật, sao lưu, độ sẵn sàng và chi phí vận hành.
5. Chọn kiến trúc cho các tình huống thực tế, kể cả trường hợp kết hợp cơ sở dữ liệu nhúng với dịch vụ trung tâm.

## 2. Trước hết, phân biệt các thành phần

**Ứng dụng (application)** chứa giao diện và logic nghiệp vụ. Ứng dụng gửi yêu cầu tạo công việc, chuyển trạng thái, truy vấn danh sách hoặc tạo báo cáo.

**DBMS (Database Management System)** là phần mềm tiếp nhận thao tác dữ liệu, thực thi truy vấn và giao dịch, kiểm tra ràng buộc, phối hợp truy cập, quản lý lưu trữ. DBMS có thể là thư viện nhúng trong ứng dụng hoặc dịch vụ chạy độc lập.

**Cơ sở dữ liệu (database)** là tập dữ liệu được DBMS quản lý. Dữ liệu có thể được lưu trong một hoặc nhiều tệp, trong bộ nhớ hoặc trên hệ lưu trữ do DBMS điều khiển. Tên một database không nhất thiết trùng tên máy chủ.

**Tiến trình (process)** là chương trình đang chạy do hệ điều hành quản lý. Hai ứng dụng trên cùng một máy có thể là hai tiến trình khác nhau. Ranh giới tiến trình rất quan trọng: hệ nhúng chạy mã DBMS trong tiến trình ứng dụng; hệ máy khách–máy chủ có tiến trình DBMS riêng.

**Máy khách (client)** là chương trình gửi yêu cầu tới DBMS hoặc dịch vụ khác. Trong hệ máy khách–máy chủ, client có thể là backend, công cụ dòng lệnh, ứng dụng desktop hoặc dịch vụ khác. Client không đồng nghĩa với thiết bị của người dùng cuối.

| Câu hỏi | Hệ nhúng điển hình | Hệ máy khách–máy chủ điển hình |
|---|---|---|
| DBMS chạy ở đâu? | Bên trong tiến trình ứng dụng | Trong một dịch vụ/tiến trình riêng |
| Ứng dụng truy cập bằng gì? | Gọi API của thư viện DBMS | Dùng driver/client và giao thức kết nối |
| Dữ liệu thường nằm ở đâu? | Tệp cục bộ của ứng dụng, hoặc bộ nhớ | Vùng lưu trữ do dịch vụ DBMS quản lý |
| Có bắt buộc có mạng để truy vấn? | Không, nếu dữ liệu ở cùng thiết bị | Không nhất thiết: có thể dùng socket cục bộ; truy cập từ máy khác thường cần mạng |
| Ai chịu trách nhiệm khởi động DBMS? | Thường ứng dụng nạp thư viện khi chạy | Dịch vụ DBMS được khởi động và quản lý riêng |
| Cách nhiều ứng dụng truy cập | Có thể cùng truy cập tệp nếu DBMS và hệ tệp hỗ trợ phối hợp | Nhiều client kết nối tới dịch vụ theo quyền và giới hạn của server |
| Ví dụ | SQLite, DuckDB ở chế độ nhúng | PostgreSQL, MySQL Server, SQL Server |

Các hàng trên mô tả kiến trúc thường gặp; không có nghĩa mọi hệ nhúng hoặc mọi DBMS máy khách–máy chủ đều có cùng giới hạn kỹ thuật.

## 3. Hệ nhúng: DBMS chạy trong ứng dụng

Ở hệ nhúng, ứng dụng dùng một thư viện DBMS để thao tác với dữ liệu. Ví dụ, ứng dụng Python import thư viện `sqlite3`; ứng dụng di động tích hợp SQLite qua API của nền tảng. Khi ứng dụng thực thi truy vấn, mã DBMS chạy trong **cùng tiến trình ứng dụng**.

```mermaid
flowchart TD
    subgraph Device["Thiết bị của người dùng"]
        subgraph App["Tiến trình ứng dụng"]
            Logic["Giao diện và logic nghiệp vụ"] -->|"Gọi API / chạy SQL"| Engine["Thư viện DBMS nhúng"]
        end
        Engine -->|"Đọc, ghi, khóa theo cơ chế DBMS"| File[("Tệp dữ liệu cục bộ: tasks.db")]
    end
```

Đường đi điển hình khi thêm một công việc:

1. Người dùng nhấn **Thêm công việc**.
2. Mã ứng dụng gọi API của thư viện cơ sở dữ liệu cùng tiến trình.
3. Bộ máy DBMS kiểm tra SQL, ràng buộc, giao dịch và cập nhật tệp dữ liệu.
4. API trả kết quả cho ứng dụng để cập nhật giao diện.

Ứng dụng không cần đi qua một database server ở máy khác để đọc/ghi dữ liệu cục bộ. Vì ít phụ thuộc vào mạng và dịch vụ riêng, hệ nhúng phù hợp với ứng dụng desktop, di động, thiết bị tại hiện trường, phần mềm ngoại tuyến, các công cụ nhỏ và một số tác vụ phân tích.

### 3.1. Tệp dữ liệu không phải toàn bộ DBMS

Với SQLite, phần mềm xử lý SQL, giao dịch, B-tree, khóa và phục hồi nằm trong thư viện SQLite được ứng dụng sử dụng. Tệp `tasks.db` chỉ là nơi lưu dữ liệu lâu dài. Tùy cấu hình và trạng thái, SQLite có thể tạo thêm tệp journal hoặc các tệp `-wal`, `-shm` liên quan. Không nên giả định rằng cơ sở dữ liệu hoạt động lúc nào cũng chỉ là một tệp duy nhất.

SQLite còn hỗ trợ database trong bộ nhớ:

```python
import sqlite3

connection = sqlite3.connect(":memory:")
# Dữ liệu của kết nối này được lưu trong bộ nhớ, không phải tệp cố định.
connection.close()
```

Ví dụ này cho thấy “nhúng” nói về vị trí **bộ máy DBMS**; việc lưu dữ liệu trong tệp hay RAM là một lựa chọn khác.

### 3.2. Một ví dụ SQLite chạy được trên máy cá nhân

Đoạn Python sau tạo một database cục bộ và thêm công việc. Đường dẫn được xác định theo thư mục chứa mã nguồn, tránh việc đổi thư mục làm việc vô tình tạo database ở nơi khác.

```python
from contextlib import closing
from pathlib import Path
import sqlite3

data_dir = Path(__file__).resolve().parent / "data"
data_dir.mkdir(parents=True, exist_ok=True)
db_path = data_dir / "tasks.db"

with closing(sqlite3.connect(db_path)) as connection:
    connection.execute("PRAGMA foreign_keys = ON")
    with connection:  # COMMIT khi thành công, ROLLBACK nếu có lỗi
        connection.execute("""
            CREATE TABLE IF NOT EXISTS tasks (
                id INTEGER PRIMARY KEY,
                title TEXT NOT NULL,
                done INTEGER NOT NULL DEFAULT 0
                    CHECK (done IN (0, 1))
            )
        """)
        connection.execute(
            "INSERT INTO tasks (title, done) VALUES (?, ?)",
            ("Chuẩn bị báo cáo", 0),
        )

    rows = connection.execute(
        "SELECT id, title, done FROM tasks ORDER BY id"
    ).fetchall()
    print(rows)
```

Các điểm cần nhận ra:

- `sqlite3.connect(db_path)` mở **một tệp database**; nếu tệp chưa tồn tại, SQLite có thể tạo tệp mới khi đường dẫn và quyền hợp lệ.
- `connection.execute(...)` chạy SQL trực tiếp qua thư viện nhúng.
- Dấu `?` là tham số truy vấn; nó giúp tránh ghép trực tiếp nội dung người dùng vào chuỗi SQL.
- Giao dịch bảo đảm nhóm thao tác ghi có thể commit hoặc rollback. Trong ví dụ này, trình quản lý ngữ cảnh `with connection` quản lý giao dịch; `closing(...)` giúp đóng kết nối khi dùng xong.
- Không có hostname, port, tài khoản database server hoặc kết nối mạng nào cần thiết cho ví dụ này.

Nếu nhiều tài khoản hệ điều hành cùng truy cập tệp, quyền truy cập phụ thuộc vào **quyền hệ điều hành và vị trí lưu file**, cùng các cơ chế bảo vệ mà ứng dụng bổ sung. Tệp SQLite thông thường không tự cung cấp hệ thống tài khoản/nhóm quyền mạng như PostgreSQL. Nếu người dùng có quyền đọc hoặc sửa trực tiếp tệp, cần đánh giá rủi ro sao chép hoặc sửa dữ liệu ngoài luồng ứng dụng.

### 3.3. Nhúng không đồng nghĩa chỉ có một người dùng

Một SQLite database lưu trên máy có thể được mở bởi **nhiều kết nối và nhiều tiến trình** nếu hệ điều hành, hệ tệp và cơ chế khóa được hỗ trợ. SQLite có giao dịch và điều phối truy cập đồng thời; ví dụ trong chế độ WAL, nhiều kết nối có thể đọc trong lúc một kết nối ghi, nhưng thông thường chỉ có **một writer tại một thời điểm**.

Điều này khác với việc mọi người trên nhiều máy cùng mở bản sao `tasks.db` riêng. Mỗi bản sao là một trạng thái độc lập. Việc chia sẻ một tệp SQLite hoạt động trực tiếp qua ổ mạng/NFS/SMB cũng có các rủi ro liên quan khóa tệp và khả năng tương thích, đặc biệt với WAL. Không nên chọn đó làm giải pháp đồng bộ nhiều thiết bị khi chưa kiểm chứng rõ các điều kiện hỗ trợ của SQLite và hệ tệp.

Hệ nhúng có thể phục vụ nhiều người **thông qua một ứng dụng trung gian**: một web service duy nhất mở SQLite trên máy chủ và các người dùng gọi web service. Trong trường hợp đó, đối với DBMS thì SQLite vẫn là thư viện nhúng; đối với người dùng cuối, ứng dụng vẫn cung cấp API qua mạng.

## 4. Hệ máy khách–máy chủ: DBMS là dịch vụ riêng

Ở mô hình client–server, DBMS là một tiến trình hoặc nhóm tiến trình riêng, được khởi động như dịch vụ. Ứng dụng và DBMS nói chuyện qua giao thức do DBMS cung cấp. Chúng có thể nằm trên **cùng một máy** hoặc trên **những máy khác nhau**.

```mermaid
flowchart LR
    subgraph ClientHost["Máy chạy ứng dụng"]
        App["Ứng dụng / Backend"] --> Driver["Driver / connection pool"]
    end
    Driver -->|"Giao thức DBMS qua TCP hoặc socket"| Server
    subgraph DatabaseHost["Máy hoặc dịch vụ cơ sở dữ liệu"]
        Server["DBMS server đang chạy"] --> Store[("Vùng lưu trữ do DBMS quản lý")]
    end
```

Quy trình điển hình khi thêm công việc:

1. Ứng dụng sử dụng driver tương ứng, ví dụ driver PostgreSQL.
2. Driver mở hoặc mượn một kết nối đã có tới địa chỉ dịch vụ.
3. DBMS xác thực, kiểm tra quyền, nhận và thực thi lệnh trong ngữ cảnh database đích.
4. DBMS quản lý giao dịch, truy cập đồng thời, cache và lưu trữ; gửi kết quả lại cho ứng dụng.

Khác với hệ nhúng, client không mở trực tiếp các tệp dữ liệu nội bộ của PostgreSQL/MySQL. **Chỉ DBMS server** quản lý định dạng và quyền truy cập ở tầng lưu trữ. Người dùng và chương trình gửi yêu cầu có kiểm soát qua giao thức kết nối.

### 4.1. Endpoint, database, tài khoản và driver

Một kết nối PostgreSQL thông dụng có các phần:

```text
Host:      db.company.internal
Port:      5432
Database:  tasks
Username:  tasks_app
TLS:       theo chính sách môi trường
Password:  lấy từ cơ chế quản lý bí mật
```

- **Host** xác định địa chỉ tìm dịch vụ DBMS; **port** xác định cổng giao tiếp. Cổng mặc định không bắt buộc được giữ nguyên.
- **Database** là cơ sở dữ liệu logic được chọn trong instance DBMS. Một server instance có thể quản lý nhiều database.
- **Username và cơ chế xác thực** xác định danh tính truy cập; **quyền** quyết định có thể xem hoặc sửa đối tượng nào.
- **Driver** (JDBC, ODBC, driver Python, Go, Node.js, v.v.) chuyển API của ứng dụng thành giao thức DBMS.
- **TLS** bảo vệ kênh truyền khi được cấu hình và xác thực phù hợp.

Ví dụ dùng công cụ PostgreSQL `psql`:

```bash
# Chạy ở máy có công cụ psql và được phép kết nối đến DBMS:
psql -h db.company.internal -p 5432 -U tasks_app -d tasks
```

Sau khi kết nối:

```sql
SELECT current_database() AS database_name,
       current_user AS database_user,
       inet_server_addr() AS server_address,
       inet_server_port() AS server_port;
```

Truy vấn giúp quan sát ngữ cảnh kết nối hiện tại. Với kết nối qua socket Unix, các hàm địa chỉ/cổng mạng có thể trả `NULL`. Tên máy chủ người dùng đã cấu hình cũng có thể trỏ tới proxy, bộ cân bằng tải hoặc endpoint chuyển đổi dự phòng, nên địa chỉ trả về cần được hiểu theo kiến trúc thực tế.

Đối với hệ thống sản xuất, ứng dụng thường dùng **connection pool** để tái sử dụng kết nối và giới hạn số kết nối đồng thời. Mỗi kết nối chiếm tài nguyên tại DBMS; mở một kết nối mới cho mọi thao tác mà không quản lý vòng đời có thể làm hệ thống cạn kết nối.

### 4.2. Có bắt buộc hai máy khác nhau không?

**Không.** Một máy laptop có thể vừa chạy ứng dụng vừa chạy một PostgreSQL server. Ứng dụng kết nối tới `localhost:5432` nhưng DBMS vẫn là **tiến trình riêng**. Việc dùng `localhost` chỉ nói rằng client và server cùng host, không biến PostgreSQL thành cơ sở dữ liệu nhúng.

Ngược lại, ứng dụng web chạy trên server cũng có thể sử dụng SQLite trong tiến trình của mình và phục vụ người dùng từ xa. Vì thế **“có truy cập qua mạng” không tự động nghĩa là DBMS ở kiến trúc client–server**: cần nhìn chính xác giao thức mạng đang kết nối tới DBMS hay tới API của ứng dụng.

### 4.3. Thường không để trình duyệt kết nối thẳng vào DBMS

Trong nhiều ứng dụng web, người dùng đi qua một lớp backend/API:

```mermaid
sequenceDiagram
    participant U as Trình duyệt / điện thoại
    participant API as Backend / API
    participant DB as DBMS server
    U->>API: HTTPS POST /tasks
    API->>API: Xác thực và kiểm tra nghiệp vụ
    API->>DB: Giao dịch + INSERT có tham số
    DB-->>API: Kết quả / lỗi
    API-->>U: HTTP response
```

Trình duyệt chỉ biết API và thông tin đăng nhập của người dùng vào **ứng dụng**; backend giữ thông tin truy cập DBMS trong hệ thống bí mật, áp dụng phân quyền nghiệp vụ và gửi lệnh SQL có tham số. Cách tổ chức này giảm nguy cơ lộ tài khoản DBMS, cho phép giới hạn truy cập và kiểm soát thay đổi dữ liệu qua các quy tắc ứng dụng.

Một số nền tảng có gateway hoặc giao thức chuyên dụng cho phép client truy cập dữ liệu qua API do nhà cung cấp quản lý. Khi đó vẫn phải đánh giá xác thực, ủy quyền ở mức dòng/tài nguyên và bảo vệ dữ liệu; không thể mặc định rằng cho phép truy cập trực tiếp là an toàn.

## 5. Điều gì xảy ra khi dữ liệu cần được chia sẻ?

Hãy quay lại ứng dụng công việc ở đầu bài.

### Trường hợp A: mỗi người có một database cục bộ

Mai lưu `tasks.db` trên laptop A; An có `tasks.db` trên laptop B. Dù hai file có cùng tên và cùng schema, nội dung chúng không tự đồng bộ với nhau. Nếu Mai đánh dấu công việc `#12` là hoàn thành, An không nhìn thấy thay đổi nếu ứng dụng chưa xây dựng cơ chế đồng bộ.

Điều này **không phải lỗi của SQLite**. Hai database độc lập không có “nguồn sự thật chung” cho cùng công việc.

### Trường hợp B: nhiều máy khách truy cập cùng DBMS server

Cả Mai và An dùng ứng dụng, backend gửi thay đổi tới một database trung tâm. Các giao dịch cùng hướng về một DBMS quản lý dữ liệu. Việc cập nhật sẽ được điều phối theo cơ chế giao dịch, khóa/MVCC và mức cô lập của DBMS. Ứng dụng vẫn phải thiết kế cách xử lý **xung đột nghiệp vụ** như hai người đồng thời sửa tiêu đề hoặc nhận một công việc.

### Trường hợp C: có dữ liệu cục bộ và đồng bộ lên trung tâm

Ứng dụng trên điện thoại lưu bản cục bộ bằng SQLite để dùng khi mất mạng. Khi mạng trở lại, ứng dụng đồng bộ thay đổi qua API với hệ thống trung tâm, nơi có thể dùng PostgreSQL. Đây là kiến trúc **kết hợp**, không phải một file database được “chia sẻ tự động”.

Hệ thống đồng bộ phải định nghĩa rõ:

- Bản ghi có mã định danh ổn định thế nào giữa các thiết bị.
- Thay đổi nào chưa gửi, đã gửi nhưng chưa xác nhận hoặc đã được server chấp nhận.
- Xử lý ra sao nếu hai thiết bị sửa cùng một trường trong thời gian offline.
- Cách kiểm soát thứ tự sự kiện, trùng yêu cầu và việc thử lại khi mạng chập chờn.
- Dữ liệu nào được phép giữ lại trên thiết bị khi người dùng đăng xuất hoặc mất quyền truy cập.

Chỉ copy file SQLite giữa các thiết bị rồi ghi đè lên nhau không giải quyết được những câu hỏi này và có thể làm mất thay đổi.

## 6. Giao dịch và truy cập đồng thời ở hai mô hình

Một sai lầm phổ biến là cho rằng chỉ DBMS máy khách–máy chủ mới có giao dịch. Thực tế, **SQLite cũng hỗ trợ ACID** và ràng buộc dữ liệu; PostgreSQL cũng hỗ trợ ACID. Hai kiến trúc khác nhau chủ yếu ở cách phân phối trách nhiệm, tài nguyên và điều phối nhiều client.

| Khía cạnh | SQLite nhúng (ví dụ) | PostgreSQL server (ví dụ) |
|---|---|---|
| Giao dịch | Có `BEGIN`, `COMMIT`, `ROLLBACK` và cơ chế phục hồi | Có giao dịch và nhiều mức cô lập theo khả năng hệ |
| Truy cập đồng thời | Nhiều reader; một writer tại một thời điểm là đặc điểm quan trọng của SQLite | Nhiều kết nối/transaction; MVCC và cơ chế khóa giúp xử lý truy cập đồng thời |
| Ràng buộc | `PRIMARY KEY`, `UNIQUE`, `CHECK`, `FOREIGN KEY` theo khả năng/cấu hình | Có nhiều loại ràng buộc toàn vẹn và quản lý quyền |
| Cách chia sẻ trên nhiều máy | Qua ứng dụng/API hoặc cơ chế đồng bộ do hệ thống xây dựng | Client kết nối tới DBMS server bằng giao thức |
| Giới hạn hiệu năng | Phụ thuộc truy vấn, I/O cục bộ và mức độ tranh chấp ghi | Phụ thuộc CPU, RAM, I/O, số kết nối, cấu hình và tải mạng |

### 6.1. Ví dụ tranh chấp ghi với SQLite

Hai tiến trình cùng sửa database SQLite trên một máy có thể gặp `SQLITE_BUSY` hoặc lỗi liên quan khóa khi thời điểm ghi xung đột. Ứng dụng có thể đặt **busy timeout**, giữ giao dịch ghi ngắn và xử lý thử lại phù hợp:

```sql
PRAGMA busy_timeout = 5000;
```

Ví dụ trên đặt thời gian chờ khóa khoảng 5.000 mili giây cho kết nối, không cam kết mọi lần ghi đều sẽ thành công. Nếu tải có nhiều writer tranh chấp liên tục, cần đo thực tế để lựa chọn kiến trúc phù hợp.

Chế độ WAL (Write-Ahead Logging) của SQLite giúp reader và writer phối hợp tốt hơn trong nhiều trường hợp:

```sql
PRAGMA journal_mode = WAL;
```

Nhưng WAL không biến SQLite thành hệ nhiều writer đồng thời và cần môi trường tệp/khóa phù hợp. Không nên bật cấu hình này chỉ vì thấy hệ thống dùng nhiều thiết bị; phải hiểu nơi file thực sự nằm và cách truy cập.

### 6.2. Ví dụ tranh chấp cập nhật ở server

Giả sử hai người cùng đặt sản phẩm cuối cùng còn trong kho. Khi có DBMS server, hai yêu cầu gửi tới cùng một nguồn dữ liệu có thể được xử lý bằng giao dịch và cập nhật có điều kiện:

```sql
BEGIN;

UPDATE products
SET stock = stock - 1
WHERE product_id = 42 AND stock >= 1;

-- Ứng dụng kiểm tra có đúng 1 dòng được cập nhật hay không.
-- Thành công: tiếp tục tạo đơn trong cùng giao dịch rồi COMMIT.
-- 0 dòng: ROLLBACK và báo không còn hàng.

COMMIT;
```

Mẫu trên minh họa nguyên tắc **đưa điều kiện kiểm tra vào thao tác cập nhật**, thay vì đọc giá trị tồn kho rồi cập nhật sau đó mà không bảo vệ khỏi tranh chấp. Phần tạo đơn và xử lý lỗi phải được viết đầy đủ trong ứng dụng; câu `COMMIT` ở đây chỉ là phần kết thúc của nhánh thành công.

Kiến trúc client–server cung cấp vị trí tập trung để điều phối giao dịch; DBMS không tự sửa mọi lỗi nghiệp vụ của ứng dụng. Mức cô lập, khả năng khóa, cách thử lại và xử lý giao dịch liên quan dịch vụ ngoài vẫn cần được thiết kế cẩn thận.

## 7. Mạng, độ trễ và khả năng làm việc offline

### 7.1. Chi phí truy cập không giống nhau

Hệ nhúng có thể thực hiện lời gọi DBMS trong cùng tiến trình, giảm chi phí thiết lập mạng cho từng truy vấn. Tuy nhiên, thời gian thực thi vẫn phụ thuộc CPU, ổ đĩa, chỉ mục, số lượng dữ liệu và truy vấn.

Hệ máy khách–máy chủ cần giao tiếp qua giao thức. Nếu DBMS nằm ở máy khác, mỗi lượt trao đổi có chi phí truyền mạng. Một ứng dụng liên tục gọi hàng nghìn truy vấn rất nhỏ có thể bị ảnh hưởng lớn bởi số lần trao đổi, dù từng truy vấn chạy nhanh.

Giảm số lượt truy cập bằng truy vấn phù hợp, batching, chuẩn bị truy vấn và connection pooling có thể hiệu quả hơn việc chỉ tăng tốc CPU server. Tuy vậy, ghép quá nhiều trách nhiệm vào một truy vấn phức tạp cũng có thể khó bảo trì; hãy đo độ trễ thực tế.

### 7.2. Mất mạng ảnh hưởng ra sao?

| Tình huống | Hệ nhúng lưu trên thiết bị | Ứng dụng dùng DBMS ở máy khác |
|---|---|---|
| Thiết bị mất internet | Thường vẫn đọc/ghi dữ liệu local | Thường không thực hiện được truy vấn tới server từ xa |
| Thiết bị tắt nguồn | Dữ liệu trên thiết bị đó tạm không truy cập được | Người khác có thể vẫn truy cập server nếu server hoạt động |
| Server trung tâm bị lỗi | Ứng dụng nhúng độc lập có thể không bị ảnh hưởng | Nhiều client cùng có thể mất dịch vụ |
| Người dùng đổi thiết bị | Cần chuyển dữ liệu hoặc đồng bộ | Có thể đăng nhập vào ứng dụng dùng dữ liệu trung tâm |

Bảng này nói về trường hợp điển hình. Ứng dụng máy khách–máy chủ có thể có cache/offline mode; ứng dụng nhúng cũng có thể phụ thuộc vào dịch vụ xác thực hoặc giấy phép ở xa.

### 7.3. Độ sẵn sàng không chỉ do chọn DBMS

Hệ nhúng đơn giản thường tránh được nhiều bộ phận hạ tầng, nhưng nếu dữ liệu chỉ có trên một thiết bị thì hỏng thiết bị có thể khiến người dùng mất dữ liệu. Hệ server giúp nhiều người truy cập chung nguồn dữ liệu nhưng làm phát sinh yêu cầu theo dõi dịch vụ, thiết kế dự phòng và xử lý gián đoạn mạng.

Một dịch vụ DBMS trung tâm đơn lẻ vẫn là điểm lỗi tập trung nếu chưa có backup, giám sát và kế hoạch phục hồi. Ngược lại, nhiều bản sao server không tự bảo đảm an toàn nếu dữ liệu sai hoặc thao tác xóa nhầm cũng bị sao chép sang các bản sao.

## 8. Bảo mật: ai được chạm vào dữ liệu?

### Hệ nhúng

Dữ liệu thường nằm trên thiết bị hoặc trong vùng file mà ứng dụng có thể truy cập. Do đó cần quan tâm:

- Quyền đọc/ghi tệp và thư mục trên hệ điều hành.
- Bảo vệ thiết bị, mã hóa ổ đĩa hoặc mã hóa dữ liệu ở tầng ứng dụng/giải pháp hỗ trợ khi cần.
- Cách xử lý dữ liệu khi sao lưu, chia sẻ tệp, đăng xuất hoặc gỡ ứng dụng.
- Cơ chế xác thực và phân quyền **ở tầng ứng dụng** nếu nhiều người cùng sử dụng.
- Rủi ro người có quyền truy cập file sửa dữ liệu trực tiếp, bỏ qua các kiểm tra giao diện.

SQLite thông thường không có máy chủ tiếp nhận đăng nhập bằng tài khoản SQL qua mạng; nó dựa nhiều vào quyền file và lớp ứng dụng. Vì vậy việc đưa một file SQLite lên máy chủ rồi cho mọi người tải về không tương đương một dịch vụ database có phân quyền tập trung.

### Hệ máy khách–máy chủ

DBMS server thường có cơ chế xác thực, quản lý người dùng/role, quyền trên database và đối tượng, ghi log/audit tùy sản phẩm, cũng như khả năng giới hạn kết nối theo mạng và mã hóa giao tiếp.

Trong triển khai thực tế, nên:

1. Dùng tài khoản ứng dụng riêng và quyền tối thiểu đủ để hoạt động.
2. Giữ cổng DBMS trong mạng đáng tin cậy, chỉ mở cho các client thực sự cần thiết.
3. Cấu hình TLS và kiểm tra chứng chỉ theo yêu cầu bảo mật.
4. Quản lý mật khẩu, token, chứng chỉ bằng secret manager hoặc cơ chế an toàn.
5. Sử dụng truy vấn có tham số và kiểm tra quyền nghiệp vụ ở API.
6. Theo dõi quyền, truy cập bất thường, bản vá và vòng đời tài khoản.

DBMS server không tự khiến dữ liệu an toàn. Cấu hình quyền quá rộng, dịch vụ lộ trực tiếp ra internet hoặc ứng dụng ghép chuỗi SQL từ đầu vào người dùng vẫn có thể dẫn đến sự cố.

## 9. Sao lưu và phục hồi phụ thuộc nơi dữ liệu đang nằm

**Với database nhúng:** ứng dụng phải xác định file nằm ở đâu và cách sao lưu nhất quán trong lúc có giao dịch. Ví dụ SQLite có **backup API** và lệnh `.backup` trong công cụ CLI. Không nên sao chép tùy tiện chỉ file `tasks.db` khi database đang có giao dịch hoặc WAL hoạt động mà không hiểu cơ chế backup, vì dữ liệu có thể còn nằm trong các file liên quan.

Ví dụ trong SQLite CLI:

```text
sqlite3 tasks.db
sqlite> .backup 'tasks-backup.db'
sqlite> .quit
```

Lệnh trên tạo bản sao nhất quán qua cơ chế backup của SQLite. Bản sao phải được lưu ở nơi phù hợp; để bản backup trên cùng ổ đĩa với file gốc không bảo vệ khỏi hỏng toàn bộ ổ đĩa. Cần thử khôi phục để bảo đảm backup thực sự dùng được.

**Với DBMS server:** việc backup thường do DBMS và nhóm vận hành thực hiện ở cấp database/instance hoặc hệ lưu trữ theo công cụ được hỗ trợ. Ví dụ PostgreSQL có `pg_dump` cho backup logic và các cơ chế backup vật lý/PITR phù hợp với yêu cầu phục hồi theo thời điểm. Copy trực tiếp các tệp dữ liệu nội bộ khi server đang chạy thường không tương đương một bản sao lưu nhất quán nếu không theo quy trình hỗ trợ của DBMS.

Trong cả hai mô hình, cần đặt câu hỏi:

- Ai chịu trách nhiệm sao lưu và giám sát lỗi sao lưu?
- Mất tối đa bao nhiêu dữ liệu là chấp nhận được (**RPO**)?
- Cần khôi phục dịch vụ trong bao lâu (**RTO**)?
- Bản sao lưu có được mã hóa, quản lý quyền và lưu tách khỏi vùng dữ liệu chính không?
- Quy trình khôi phục đã được thử và có tài liệu chưa?

Hệ nhúng thường chuyển trách nhiệm backup đến ứng dụng/thiết bị của người dùng; hệ server thường tập trung trách nhiệm vào đội vận hành hoặc nhà cung cấp dịch vụ. Việc phân công phải rõ ràng, không chỉ dựa vào tên công nghệ.

## 10. Vận hành, chi phí và khả năng mở rộng

### Ưu điểm thường gặp của hệ nhúng

- Triển khai gọn: không phải vận hành một dịch vụ DBMS riêng cho từng ứng dụng.
- Hoạt động tốt khi offline và có độ trễ truy vấn cục bộ thấp.
- Phù hợp ứng dụng cài trên thiết bị, công cụ nội bộ, dữ liệu người dùng hoặc phân tích cục bộ.
- SQLite có hỗ trợ giao dịch và SQL dù cấu hình vận hành tương đối đơn giản.

### Những điểm cần cân nhắc của hệ nhúng

- Khi có nhiều thiết bị, cần thiết kế chia sẻ hoặc đồng bộ riêng.
- Nhiều thao tác ghi đồng thời lên cùng một tệp có thể gặp giới hạn tranh chấp theo engine.
- Chức năng phân quyền tập trung, giám sát liên máy, backup tự động toàn hệ thống thường cần được xây dựng ở lớp ứng dụng hoặc hạ tầng khác.
- Khả năng mở rộng theo nhiều máy không thể suy ra chỉ từ việc tạo thêm các bản sao tệp.

### Ưu điểm thường gặp của hệ máy khách–máy chủ

- Nhiều dịch vụ và người dùng có thể truy cập một nguồn dữ liệu chung.
- DBMS có cơ chế điều phối nhiều kết nối, giao dịch, phân quyền và quản trị tập trung.
- Có nhiều phương án tối ưu tài nguyên, sao chép dữ liệu, dự phòng, giám sát và mở rộng theo sản phẩm.
- Dữ liệu trên server thuận tiện cho ứng dụng web, hệ thống doanh nghiệp và tích hợp giữa dịch vụ.

### Những điểm cần cân nhắc của hệ máy khách–máy chủ

- Cần vận hành dịch vụ, lưu trữ, mạng, tài khoản, backup, nâng cấp và theo dõi hiệu năng.
- Có độ trễ giao tiếp và nguy cơ lỗi kết nối, quá tải connection pool hoặc giới hạn server.
- Server trung tâm có thể trở thành điểm lỗi hoặc điểm nghẽn nếu kiến trúc thiếu dự phòng và kiểm soát tải.
- Quy mô lớn không tự đến từ việc chọn PostgreSQL/MySQL; vẫn cần thiết kế schema, chỉ mục, truy vấn, giao dịch và hạ tầng.

**Không nên kết luận “SQLite chỉ dùng cho dữ liệu ít” hoặc “PostgreSQL luôn nhanh hơn”.** Một cơ sở dữ liệu nhúng có thể rất hiệu quả cho lượng dữ liệu lớn với truy vấn cục bộ, trong khi một server DBMS cấu hình kém vẫn có thể chậm. Chọn mô hình dựa vào mẫu truy cập, số lượng writer, vị trí người dùng, yêu cầu đồng bộ và năng lực vận hành.

## 11. Quyết định theo tình huống

| Bài toán | Gợi ý kiến trúc | Lý do chính |
|---|---|---|
| Ứng dụng ghi chú cá nhân chạy trên laptop, cần offline | SQLite nhúng | Dữ liệu cục bộ, triển khai và truy vấn đơn giản |
| Ứng dụng kiểm kê tại hiện trường, mạng không ổn định | SQLite cục bộ + API đồng bộ lên server | Vẫn thao tác offline, đồng bộ khi có kết nối |
| Backend web cho một nhóm nhỏ, phần lớn đọc và ít ghi tranh chấp | SQLite trong backend có thể phù hợp | Chỉ cần một tiến trình quản lý file; phải đo tải, backup và nhu cầu mở rộng |
| Hệ đặt vé có nhiều nhân viên và dịch vụ ghi liên tục | DBMS server như PostgreSQL | Nguồn dữ liệu chung và kiểm soát giao dịch nhiều client |
| Ứng dụng nhiều máy, nhiều đơn vị truy cập cùng dữ liệu | DBMS server kết hợp API | Kiểm soát truy cập và trạng thái tập trung |
| Công cụ phân tích một tệp lớn trên máy cá nhân | DBMS phân tích nhúng như DuckDB | Truy vấn và tổng hợp cục bộ hiệu quả tùy nhu cầu |
| Báo cáo quy mô lớn từ nhiều nguồn hệ thống | Data warehouse/hệ phân tích phù hợp | Tách tải phân tích khỏi hệ thống giao dịch và quản lý nguồn dữ liệu tập trung |

Không có ngưỡng số dòng hay số người dùng cố định để chuyển từ nhúng sang server. Các yếu tố quan trọng hơn là mức độ ghi đồng thời, tính chất giao dịch, khả năng mạng, nhu cầu đồng bộ, quyền truy cập và mức rủi ro nếu mất dữ liệu.

### Sáu câu hỏi trước khi chọn

1. **Ai sử dụng dữ liệu, và từ thiết bị nào?** Một máy, nhiều tiến trình trên một host hay nhiều thiết bị trên mạng?
2. **Có cần hoạt động khi mất mạng không?** Nếu có, dữ liệu cục bộ nào được đọc/ghi và sau đó đồng bộ ra sao?
3. **Có bao nhiêu thao tác ghi tranh chấp?** Một người chỉnh sửa thỉnh thoảng khác nhiều dịch vụ cập nhật đơn hàng đồng thời.
4. **Ai được quyền đọc/ghi những gì?** Quyền file đã đủ hay cần tài khoản và quyền trên từng bảng/đối tượng?
5. **Dữ liệu mất thì khôi phục thế nào?** Ai sao lưu, ở đâu và phải phục hồi trong bao lâu?
6. **Ai vận hành giải pháp?** Đội có khả năng quản lý database server hay muốn giảm tối đa thành phần cần bảo trì?

### Một lộ trình chuyển từ nhúng sang server

Một ứng dụng bắt đầu từ SQLite có thể chuyển sang DBMS server khi yêu cầu thay đổi, nhưng **đây là một dự án chuyển kiến trúc**, không đơn giản đổi phần mở rộng tệp.

1. Kiểm kê schema, kiểu dữ liệu, khóa, ràng buộc, chỉ mục, trigger và SQL đang được ứng dụng sử dụng.
2. Chọn DBMS server theo nhu cầu giao dịch, truy cập mạng, vận hành và hệ sinh thái.
3. Thiết kế cách xác thực, phân quyền, TLS, quản lý secret và connection pool.
4. Kiểm tra khác biệt SQL, kiểu dữ liệu, cơ chế tự tăng khóa, cách xử lý thời gian, mức cô lập và hành vi giao dịch.
5. Viết migration, chuyển dữ liệu và đối chiếu số bản ghi, khóa liên kết, kết quả tính toán.
6. Thử tải đồng thời, lỗi mạng, rollback, retry, backup và restore.
7. Chuyển ứng dụng sang endpoint mới theo kế hoạch tránh mất hoặc ghi trùng dữ liệu.

Nếu người dùng cần offline sau khi chuyển sang server, vẫn phải giữ lớp dữ liệu cục bộ và một cơ chế đồng bộ phù hợp. Server không tự thay thế hoàn toàn nhu cầu làm việc ngoại tuyến.

## 12. Những hiểu lầm dễ gặp

**“Nhúng nghĩa là không có SQL, giao dịch hay chỉ mục.”** SQLite là DBMS quan hệ nhúng có đầy đủ các khái niệm cốt lõi trên. Kiến trúc chạy không quyết định DBMS có thuộc mô hình quan hệ hay không.

**“Client–server nghĩa là hai máy vật lý.”** Ứng dụng và DBMS có thể chạy ở hai tiến trình trên cùng một máy, giao tiếp qua `localhost` hoặc socket cục bộ.

**“Ứng dụng web phục vụ người dùng qua mạng thì DBMS chắc chắn là client–server.”** Backend web có thể dùng SQLite nhúng; trình duyệt kết nối với **API của backend**, không trực tiếp với SQLite.

**“Có một file SQLite đặt chung là nhiều máy tự động có dữ liệu nhất quán.”** Việc dùng chung tệp qua hệ tệp mạng không giống với dịch vụ DBMS điều phối qua giao thức. Cần xem khả năng khóa, WAL, đường truyền, đồng bộ và phục hồi; thường nên chia sẻ dữ liệu qua một ứng dụng/API.

**“Tách database sang server là tự giải quyết mọi lỗi đồng thời.”** DBMS cung cấp công cụ giao dịch và khóa; ứng dụng vẫn cần quy tắc xử lý xung đột, cập nhật có điều kiện và retry phù hợp.

**“Nhúng luôn nhanh hơn server.”** Truy cập cục bộ ít chi phí mạng hơn, nhưng hiệu năng cuối cùng phụ thuộc loại công việc, mô hình dữ liệu, mức ghi đồng thời, chỉ mục và tài nguyên.

**“Database server tự có backup an toàn.”** Cả hai mô hình đều cần thiết kế backup và kiểm tra restore. Phân quyền, sao lưu và giám sát tốt mới tạo ra hệ thống đáng tin cậy.

## 13. Tự kiểm tra bằng tình huống

**Tình huống A.** Một ứng dụng desktop dùng `sqlite3.connect("tasks.db")`. Người dùng mất kết nối internet nhưng vẫn tạo công việc được. DBMS đang ở đâu và lệnh SQL chạy qua đâu?  
*Gợi ý:* DBMS SQLite nằm trong tiến trình ứng dụng, mở tệp local; truy vấn không cần một dịch vụ database qua mạng.

**Tình huống B.** Ứng dụng Python và PostgreSQL đều chạy trên laptop. Python kết nối tới `127.0.0.1:5432`. Đó là hệ nhúng hay client–server?  
*Gợi ý:* Client–server, vì PostgreSQL server là tiến trình độc lập. Hai tiến trình tình cờ ở cùng host.

**Tình huống C.** Một đội muốn cho 20 nhân viên ở 20 laptop cùng sửa một tệp SQLite đặt trên thư mục mạng. Cần làm rõ điều gì?  
*Gợi ý:* Xác định yêu cầu đồng thời, hỗ trợ khóa của hệ tệp, mô hình WAL, xử lý mất mạng, backup và cách điều phối sửa dữ liệu. Thường nên đánh giá API trung gian hoặc một DBMS server thay vì mở trực tiếp cùng tệp từ mọi máy.

**Tình huống D.** Ứng dụng hiện trường phải hoạt động offline nhưng quản lý muốn có một bảng tổng hợp trung tâm. Chọn mô hình nào?  
*Gợi ý:* SQLite trên thiết bị kết hợp API và DBMS server ở trung tâm; cần thiết kế mã định danh, hàng đợi đồng bộ và xử lý xung đột.

**Tình huống E.** Một web service dùng SQLite lưu tại ổ đĩa của server. Người dùng truy cập website qua HTTPS. Nếu người dùng hỏi “Database này là client–server phải không?”, bạn trả lời sao?  
*Gợi ý:* Cần phân biệt hai kết nối: trình duyệt–web service là client–server ở tầng web; web service–SQLite là nhúng trong tiến trình backend.

### Điều cần nhớ

Muốn phân biệt **hệ nhúng** và **hệ máy khách–máy chủ**, hãy nhìn **DBMS chạy trong tiến trình nào, ứng dụng gọi DBMS qua đường nào và ai quản lý trạng thái dữ liệu**. Hệ nhúng đưa DBMS vào ứng dụng, thường truy cập tệp cục bộ nên gọn và phù hợp offline. Hệ client–server đặt DBMS ở dịch vụ riêng, nhiều client truy cập qua endpoint và giao thức, thuận tiện cho dữ liệu chung và quản trị tập trung. Cả hai đều có thể hỗ trợ SQL, ràng buộc và giao dịch; lựa chọn phù hợp phụ thuộc nơi dữ liệu cần sống, mẫu truy cập, đồng thời, bảo mật, phục hồi và năng lực vận hành.
