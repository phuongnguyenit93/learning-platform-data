# Vai trò Arrow Flight và Flight SQL khi sản phẩm, SDK hỗ trợ

> **Chương:** HTTP API  
> **Module:** `DATABASE_ENGINE_TIME_SERIES_INFLUXDB`  
> **Phạm vi:** Hiểu Arrow Flight là giao thức truyền dữ liệu dạng cột qua RPC, Flight SQL là phần mở rộng dành cho cơ sở dữ liệu SQL, và cách InfluxDB 3 cùng SDK sử dụng các giao thức này để truy vấn dữ liệu. Bài phân biệt rõ với HTTP API của InfluxDB 1.x/2.x và không giả định mọi sản phẩm hoặc client đều hỗ trợ Flight.

## 1. Bài toán: truy vấn nhiều dữ liệu mà không phải chuyển từng hàng JSON

Một dịch vụ phân tích cần đọc hàng triệu điểm telemetry để tính trung bình theo thiết bị, dựng báo cáo hoặc đưa dữ liệu vào Pandas/Arrow. HTTP API trả JSON hoặc CSV rất thuận tiện cho ứng dụng web và script, nhưng khi kết quả lớn, client có thể phải parse văn bản, tạo object từng hàng rồi chuyển tiếp thành mảng cột để phân tích. Quá trình này tạo thêm serialization, cấp phát bộ nhớ và chuyển đổi kiểu.

**Apache Arrow** cung cấp định dạng dữ liệu trong bộ nhớ theo cột (*columnar format*). **Arrow Flight** đưa dữ liệu Arrow qua một giao thức RPC xây dựng trên gRPC. **Arrow Flight SQL** mở rộng Flight với các thao tác dành cho SQL database như thực thi câu SQL, nhận metadata và làm việc với prepared statement theo mức hỗ trợ của server.

Trong InfluxDB, vai trò này phụ thuộc thế hệ sản phẩm:

- InfluxDB 1.x và 2.x tiêu chuẩn sử dụng HTTP API/client libraries tương ứng. Không suy ra rằng chúng có endpoint Flight chỉ vì ứng dụng đã cài Apache Arrow.
- InfluxDB 3 Core có giao diện Flight RPC riêng của IOx và hỗ trợ Flight SQL cho truy vấn SQL. SDK InfluxDB 3 bọc các client Flight để truy vấn dữ liệu; đường ghi dữ liệu của thư viện InfluxDB 3 dùng HTTP API.
- Các sản phẩm InfluxDB 3 Enterprise, Cloud Serverless, Cloud Dedicated hoặc Clustered có tài liệu và endpoint riêng. Cần kiểm tra đúng sản phẩm, vùng triển khai, phiên bản và client.

```mermaid
flowchart LR
    A["Ứng dụng / notebook / BI"] --> C{"Chọn client theo sản phẩm"}
    C --> H["HTTP API"]
    C --> F["Arrow Flight RPC"]
    C --> S["Arrow Flight SQL"]
    H --> W["Write API / Query API"]
    F --> R["InfluxDB 3 IOx Flight"]
    S --> Q["InfluxDB 3 Flight SQL service"]
    W --> D["InfluxDB"]
    R --> D
    Q --> D
    R --> A
    Q --> A
```

**Mục tiêu học tập:** sau bài này, người học phân biệt Flight với Flight SQL; giải thích Arrow record batch, FlightInfo, ticket và DoGet; chọn đúng API/SDK theo InfluxDB generation; thực hiện một truy vấn Flight SQL trên InfluxDB 3 Core; và nhận biết giới hạn mạng, quyền truy cập, bộ nhớ, metadata và khả năng tương thích.

## 2. Ba khái niệm không nên đánh đồng

### 2.1. Apache Arrow: định dạng dữ liệu cột trong bộ nhớ

Arrow chuẩn hóa cách biểu diễn bảng dữ liệu trong bộ nhớ:

- **Schema** mô tả tên cột, kiểu dữ liệu và metadata.
- **Array/Vector** lưu giá trị của một cột theo kiểu dữ liệu.
- **RecordBatch** là một nhóm hàng có cùng schema, lưu theo cột.
- **Table** có thể gồm nhiều record batch cùng schema.

Ví dụ kết quả truy vấn:

| time | device_id | temperature_c | healthy |
|---|---|---:|---|
| 2026-12-07T08:00:00Z | s07 | 28.5 | true |
| 2026-12-07T08:00:10Z | s07 | 28.7 | true |
| 2026-12-07T08:00:20Z | s08 | 29.1 | false |

Arrow biểu diễn mỗi cột bằng vùng dữ liệu có kiểu tương ứng, thay vì bắt buộc tạo một object riêng cho từng hàng. Nhờ vậy, các công cụ phân tích vectorized có thể thao tác trên cột và chia sẻ schema thống nhất giữa ngôn ngữ. Arrow không phải một hệ quản trị cơ sở dữ liệu, cũng không tự thực hiện SQL.

### 2.2. Arrow Flight: giao thức RPC truyền luồng Arrow

Flight là giao thức client-server dựa trên **gRPC**, sử dụng Arrow IPC để truyền dữ liệu. Server và client trao đổi thông tin mô tả dữ liệu, ticket và các stream record batch.

Các RPC thường gặp trong hệ sinh thái Flight:

| RPC | Vai trò khái quát |
|---|---|
| `GetFlightInfo` | Lấy metadata và danh sách endpoint/ticket cho một yêu cầu dữ liệu |
| `GetSchema` | Lấy schema của dữ liệu được mô tả |
| `DoGet` | Lấy dữ liệu bằng ticket, thường trả stream Arrow |
| `DoPut` | Gửi stream dữ liệu lên server nếu server triển khai thao tác đó |
| `ListFlights` | Liệt kê các flight/dataset mà server công bố |
| `DoAction` | Gọi hành động đặc thù do server triển khai |

Không phải mọi server Flight phải triển khai mọi RPC hoặc mọi hành vi giống nhau. Flight là nền tảng giao thức; ứng dụng cụ thể quyết định descriptor, ticket, xác thực, query và RPC nào được hỗ trợ.

### 2.3. Flight SQL: giao thức SQL trên Flight

Flight SQL sử dụng Flight RPC nhưng định nghĩa thêm thông điệp và thao tác chuẩn cho SQL database, ví dụ:

- Thực thi câu SQL và nhận thông tin về kết quả.
- Lấy metadata catalog/schema/table và thông tin SQL server.
- Tạo, thực thi và đóng prepared statement nếu server hỗ trợ.
- Truy xuất dữ liệu kết quả qua ticket và Arrow stream.
- Một số thao tác update/ingest hoặc session được đặc tả trong giao thức, nhưng **không được mặc định server nào cũng triển khai**.

Flight SQL không phải một ngôn ngữ SQL mới. Nó là **giao thức truyền và điều phối thao tác SQL**. Cú pháp SQL, hàm, kiểu dữ liệu và giới hạn vẫn do database server quyết định.

### 2.4. So sánh nhanh

| Tiêu chí | Arrow | Arrow Flight | Arrow Flight SQL |
|---|---|---|---|
| Bản chất | Định dạng cột trong bộ nhớ | Giao thức RPC truyền Arrow | Flight mở rộng cho SQL database |
| Có SQL? | Không | Không bắt buộc; descriptor do server định nghĩa | Có các thông điệp thực thi SQL |
| Truyền dữ liệu | Schema, array, record batch | Arrow IPC qua gRPC stream | Arrow IPC qua Flight với metadata/query SQL |
| Cần server hỗ trợ? | Hệ thống cần hiểu định dạng | Server phải triển khai Flight | Server phải triển khai Flight SQL |
| Trường hợp thường gặp | DataFrame, vectorized analytics | Truy vấn/trao đổi dữ liệu hiệu năng cao | JDBC/ODBC/SQL ecosystem, query SQL và metadata |

**Ghi nhớ:** cài `pyarrow` không tự biến HTTP endpoint thành Flight server. Client phải gọi đúng giao thức mà server triển khai.

## 3. Vị trí của Flight trong các thế hệ InfluxDB

| Sản phẩm | API/client chuẩn thường dùng | Flight/Flight SQL |
|---|---|---|
| **InfluxDB 1.x OSS** | HTTP v1 API (`/write`, `/query`), InfluxQL | Không giả định có Flight endpoint native trong API OSS 1.x |
| **InfluxDB 2.x OSS (TSM)** | HTTP `/api/v2/write`, `/api/v2/query`, client v2, Flux | Không phải giao diện Flight chuẩn của OSS 2.x |
| **InfluxDB 3 Core** | HTTP APIs để ghi; SQL/InfluxQL query qua client/API được hỗ trợ | Có IOx-specific Flight RPC và Flight SQL cho truy vấn |
| **InfluxDB 3 Enterprise / Cloud / Clustered** | Tùy sản phẩm, topology và endpoint | Có tài liệu Flight/Flight SQL theo sản phẩm; phải xác minh cấu hình cụ thể |

Tài liệu client libraries của InfluxData phân chia rõ: client v1 dùng API 1.7, client v2 dùng endpoint `/api/v2`, còn client InfluxDB 3 dùng HTTP API để ghi và Flight clients để thực thi truy vấn SQL/InfluxQL. Điều này giúp tránh một lỗi thiết kế phổ biến: dùng thư viện Flight chung rồi giả định InfluxDB 2.x sẽ nhận được request đó.

### 3.1. Flight RPC riêng của InfluxDB 3 và Flight SQL chuẩn

InfluxDB 3 Core tài liệu hóa hai con đường truy vấn:

1. **InfluxDB 3 IOx-specific Flight RPC:** client gửi một request `DoGet()` với ticket chứa thông tin database/namespace, câu query và loại query. Giao thức riêng này hỗ trợ **SQL hoặc InfluxQL**.
2. **Flight SQL:** client dùng giao thức Flight SQL chuẩn để truy vấn database bằng **SQL**. Flight SQL client không dùng để gửi InfluxQL qua giao thức này.

Hai đường có thể cùng trả Arrow record batch nhưng không có cùng cấu trúc request hoặc cùng semantics. Không đổi tên một client `FlightClient` thành `FlightSQLClient` rồi mong server tự chọn giao thức.

### 3.2. Khi nào phải kiểm tra product edition?

Các tài liệu InfluxDB 3 có trang riêng cho Core, Enterprise, Cloud Serverless, Cloud Dedicated và Clustered. Endpoint host/port, TLS, auth, database identifier và proxy routing có thể khác nhau. Ví dụ `localhost:8181` xuất hiện trong hướng dẫn Core local; một dịch vụ managed có thể dùng hostname và cổng TLS do nhà cung cấp cấp.

Trước khi viết code, kiểm tra:

- Sản phẩm là Core, Enterprise, Cloud Serverless, Cloud Dedicated hay Clustered?
- Server đang chạy version nào?
- Flight RPC, Flight SQL hay cả hai được bật/công bố?
- Host/port Flight thực tế là gì? Có TLS hay không?
- Token có quyền **read** trên database/bucket mục tiêu không?
- SDK có đúng driver/giao thức cho sản phẩm đó không?

## 4. Flight SQL và đường đi của một truy vấn

Một truy vấn Flight SQL thường có các bước:

```mermaid
sequenceDiagram
    participant App as Ứng dụng
    participant Driver as Flight SQL client
    participant Server as InfluxDB Flight service
    participant Store as Query engine / storage
    App->>Driver: SQL + database + credential
    Driver->>Server: Execute SQL (Flight RPC)
    Server->>Store: Lập kế hoạch và chạy query
    Store-->>Server: Arrow RecordBatch
    Server-->>Driver: FlightInfo + endpoints + tickets
    Driver->>Server: DoGet(ticket)
    Server-->>Driver: Arrow stream (nhiều RecordBatch)
    Driver-->>App: RecordBatch / Arrow Table
```

### 4.1. FlightInfo và ticket

`FlightInfo` là metadata cho biết kết quả query được lấy ở đâu và theo cách nào. Nó có thể chứa:

- Schema kết quả.
- Danh sách endpoint.
- Ticket cho từng endpoint.
- Thông tin về tính hữu hạn hoặc tổng kích thước nếu server cung cấp.

Ticket là dữ liệu opaque đối với client: client giữ nguyên và gửi lại cho RPC `DoGet()`. Không tự giải mã ticket, sửa nội dung hoặc lưu ticket lâu dài để tái sử dụng cho một query khác trừ khi tài liệu server cho phép.

### 4.2. Stream gồm nhiều record batch

Một kết quả lớn không nhất thiết được trả thành một mảng duy nhất. Server có thể gửi nhiều Arrow record batch theo stream. Client đọc lần lượt và xử lý từng batch:

- Lấy schema một lần hoặc xác minh schema theo stream.
- Xử lý record batch theo nhóm hàng.
- Ghi kết quả vào file/dataframe/warehouse theo từng batch.
- Giải phóng tài nguyên khi hoàn tất hoặc khi hủy query.

Với kết quả nhỏ, `read_all()` tiện lợi để tạo một `pyarrow.Table`. Với hàng triệu hàng, đọc tất cả vào RAM có thể gây áp lực bộ nhớ; nên dùng `read_chunk()` hoặc API streaming của driver để xử lý tuần tự.

### 4.3. Arrow không làm query engine chạy nhanh hơn một cách tự động

Flight giảm overhead chuyển dữ liệu và chuyển đổi định dạng trong một số workload, nhưng thời gian truy vấn còn phụ thuộc:

- SQL/InfluxQL có chọn đúng time range và filter không.
- Query engine phải scan bao nhiêu dữ liệu và thực hiện phép tổng hợp nào.
- Cardinality/schema và tổ chức dữ liệu.
- Số record batch, kích thước batch và tốc độ mạng.
- CPU/memory phía server và client.
- Proxy, TLS và giới hạn concurrency.

Nếu câu SQL scan toàn bộ dữ liệu nhiều năm, chuyển kết quả qua Flight vẫn có thể tốn nhiều thời gian. Hãy tối ưu query và giới hạn cột/time range trước khi đánh giá giao thức.

## 5. InfluxDB 3 Core: chọn Flight RPC hay Flight SQL?

| Nhu cầu | Lựa chọn phù hợp | Lý do |
|---|---|---|
| Ứng dụng InfluxDB 3 dùng SQL hoặc InfluxQL, ưu tiên SDK chính thức | InfluxDB 3 client library | SDK bọc Flight và cung cấp API phù hợp sản phẩm |
| Ứng dụng muốn dùng InfluxQL qua giao thức Flight riêng của InfluxDB | IOx-specific Flight RPC | Hỗ trợ `query_type: "influxql"` hoặc `"sql"` theo tài liệu Core |
| Ứng dụng dùng SQL, muốn driver chuẩn và DB API/SQLAlchemy | Flight SQL client | Flight SQL chuẩn hóa thao tác SQL và metadata |
| Notebook Python cần Arrow/Pandas | InfluxDB 3 Python client hoặc PyArrow Flight | Tùy mức độ cần tích hợp InfluxDB hay truy cập Flight trực tiếp |
| Chỉ cần ghi line protocol | HTTP write API hoặc InfluxDB 3 client library | Đường ghi của client InfluxDB 3 sử dụng HTTP APIs |
| Server chỉ là InfluxDB 2.x OSS | HTTP API/client v2 | Không có Flight endpoint chuẩn để client Flight kết nối |

InfluxData khuyến nghị dùng **InfluxDB 3 client libraries** cho tích hợp ứng dụng InfluxDB 3. Các thư viện này bọc Flight clients và cung cấp phương thức ghi, truy vấn, xử lý dữ liệu; khi cần kết nối generic Flight SQL hoặc SQLAlchemy, driver Flight SQL có thể phù hợp hơn.

## 6. Thực hành Flight SQL bằng Python với InfluxDB 3 Core

Ví dụ theo tài liệu `flightsql-dbapi` cho InfluxDB 3 Core. Bài lab cần:

- Một InfluxDB 3 Core database đã có dữ liệu.
- Database token có quyền read đối với database đó.
- Flight SQL service/port truy cập được từ máy chạy Python.
- Python và package `flightsql-dbapi` tương thích.

### 6.1. Cài driver

```bash
python -m pip install flightsql-dbapi
```

Package này cung cấp DB API 2 interface và SQLAlchemy dialect cho Flight SQL, đồng thời cài `pyarrow` để làm việc với Arrow data. Trong ứng dụng InfluxDB-specific, cân nhắc `influxdb3-python` theo khuyến nghị của InfluxData; `flightsql-dbapi` phù hợp khi cần API Flight SQL/DB API.

### 6.2. Cấu hình credential an toàn

Thiết lập các biến môi trường theo môi trường chạy:

```bash
# Ví dụ Bash; lấy token từ secret manager, không ghi vào source code.
export INFLUX_FLIGHT_HOST='localhost:8181'
export INFLUX_DATABASE='factory'
export INFLUX_TOKEN='REPLACE_WITH_READ_TOKEN'
```

`INFLUX_FLIGHT_HOST` phải là host/port Flight SQL thực tế của triển khai. `localhost:8181` là ví dụ local trong tài liệu Core; managed service hoặc reverse proxy có thể dùng host/port TLS khác. Không lấy URL HTTP của API rồi mặc định đó cũng là địa chỉ gRPC Flight.

### 6.3. Thực thi SQL và nhận Arrow stream

```python
import os
from flightsql import FlightSQLClient

host = os.environ["INFLUX_FLIGHT_HOST"]
database = os.environ["INFLUX_DATABASE"]
token = os.environ["INFLUX_TOKEN"]

client = FlightSQLClient(
    host=host,
    token=token,
    metadata={"database": database},
    features={"metadata-reflection": "true"},
)

info = client.execute(
    "SELECT time, room, temp FROM home ORDER BY time DESC LIMIT 100"
)

# FlightInfo có thể chứa nhiều endpoint; dùng ticket của endpoint.
ticket = info.endpoints[0].ticket
reader = client.do_get(ticket)

# Ví dụ kết quả nhỏ: gom stream thành Arrow Table.
table = reader.read_all()
print(table.schema)
print(table.to_pandas().head())
```

Các thành phần quan trọng:

- `host`: địa chỉ Flight SQL server, không phải URL HTTP query endpoint.
- `token`: database token có quyền read; driver gửi credential theo cơ chế bearer mà server yêu cầu.
- `metadata={"database": database}`: chọn database của InfluxDB 3 Core.
- `features`: bật metadata reflection theo ví dụ driver; chỉ dùng tính năng server/client hỗ trợ.
- `execute()`: gửi câu SQL và nhận `FlightInfo`.
- `do_get(ticket)`: lấy stream Arrow tương ứng ticket.
- `read_all()`: đọc toàn bộ stream vào một Arrow Table, thuận tiện với kết quả nhỏ.

Tên table/field trong SQL phải khớp schema database. Ví dụ `home`, `room`, `temp` là dữ liệu mẫu trong tài liệu InfluxDB; thay bằng table/field thực tế. Token chỉ cần quyền đọc trên database được chọn, không cần token quản trị toàn hệ thống.

### 6.4. Đọc từng chunk cho kết quả lớn

Nếu kết quả lớn, tránh `read_all()` vì toàn bộ record batch sẽ nằm trong bộ nhớ. Có thể đọc tuần tự:

```python
from flightsql import FlightSQLClient
import os

client = FlightSQLClient(
    host=os.environ["INFLUX_FLIGHT_HOST"],
    token=os.environ["INFLUX_TOKEN"],
    metadata={"database": os.environ["INFLUX_DATABASE"]},
)

info = client.execute(
    "SELECT time, device_id, temperature_c "
    "FROM environment "
    "WHERE time >= now() - INTERVAL '1 day'"
)

reader = client.do_get(info.endpoints[0].ticket)

while True:
    chunk = reader.read_chunk()
    if chunk.data is None:
        break

    record_batch = chunk.data
    # Xử lý batch hiện tại rồi giải phóng tham chiếu trước batch tiếp.
    process_record_batch(record_batch)
```

`process_record_batch()` là hàm của ứng dụng, ví dụ tính thống kê, ghi Parquet hoặc đưa vào pipeline xử lý. Đo memory khi batch lớn và xử lý lỗi khi stream kết thúc bất thường. Khi server trả nhiều endpoint, ứng dụng có thể phải lấy dữ liệu từ từng endpoint/ticket; không giả định endpoint đầu tiên luôn chứa toàn bộ kết quả trong mọi server.

### 6.5. Metadata và prepared statement

Flight SQL định nghĩa các thao tác lấy metadata như catalog, schema, table, type và một số thao tác prepared statement. Chúng hữu ích khi ứng dụng muốn khám phá schema hoặc tích hợp với SQL tooling.

Tuy nhiên, **chuẩn Flight SQL hỗ trợ một thao tác không đồng nghĩa InfluxDB server triển khai thao tác đó**. Với InfluxDB 3 Core, xem tài liệu client/server và kiểm thử từng tính năng; không giả định toàn bộ danh sách RPC trong Apache specification đều được hỗ trợ. Nếu driver có `metadata-reflection`, bật theo hướng dẫn driver và xác minh kết quả trên database đích.

## 7. InfluxDB-specific Flight RPC: SQL hoặc InfluxQL bằng ticket

Flight RPC riêng của InfluxDB 3 Core dùng ticket chứa thông tin truy vấn. Ví dụ Python theo mô hình tài liệu:

```python
import json
import os
from pyarrow.flight import FlightClient, Ticket, FlightCallOptions

database = os.environ["INFLUX_DATABASE"]
token = os.environ["INFLUX_TOKEN"]
flight_uri = os.environ["INFLUX_FLIGHT_URI"]

sql = """
SELECT room, AVG(temp) AS avg_temp
FROM home
WHERE time >= now() - INTERVAL '1 day'
GROUP BY room
"""

ticket = Ticket(json.dumps({
    "namespace_name": database,
    "sql_query": sql,
    "query_type": "sql",
}))

options = FlightCallOptions(headers=[
    (b"authorization", f"Bearer {token}".encode("utf-8"))
])

client = FlightClient(flight_uri)
reader = client.do_get(ticket, options)

# Kết quả nhỏ; với kết quả lớn, đọc từng chunk.
arrow_table = reader.read_all()
print(arrow_table.schema)
print(arrow_table.to_pandas().head())
```

Trong đoạn này:

- `namespace_name` là tên database InfluxDB 3 Core.
- `sql_query` là câu truy vấn.
- `query_type` là `sql` hoặc `influxql` theo ngôn ngữ truy vấn.
- Header `authorization` mang bearer database token.
- `flight_uri` là địa chỉ gRPC+TLS do triển khai cung cấp, ví dụ dạng `grpc+tls://<flight-host>:<flight-port>`; không tự đoán port hoặc scheme từ HTTP API.

Nếu dùng InfluxQL, thay nội dung query bằng cú pháp InfluxQL và đặt `query_type` thành `influxql`. Không gửi InfluxQL trong Flight SQL client: Flight SQL chỉ hỗ trợ SQL trên InfluxDB 3 Core.

**Lựa chọn SDK:** nếu ứng dụng chỉ tích hợp InfluxDB 3, ưu tiên thư viện InfluxDB 3 chính thức khi phù hợp. Dùng PyArrow Flight trực tiếp khi cần điều khiển ticket/stream hoặc tích hợp với Arrow ecosystem. Dùng Flight SQL DBAPI khi muốn SQL driver chung, DB API 2 hoặc SQLAlchemy.

## 8. Flight SQL qua gRPC: HTTP/2, TLS và proxy

Flight SQL dùng gRPC, mà gRPC yêu cầu **HTTP/2**. Vì vậy, một endpoint HTTP hoạt động không đảm bảo Flight SQL cũng hoạt động qua cùng proxy.

Khi đặt InfluxDB sau HAProxy, Nginx, ingress hoặc load balancer:

- Proxy phải hỗ trợ và giữ HTTP/2 cho tuyến gRPC; không chuyển thành HTTP/1.1 thông thường.
- TLS termination và SNI/certificate phải phù hợp với hostname mà client sử dụng.
- Idle timeout, maximum stream duration, keepalive và connection limit phải phù hợp query dài.
- Firewall/network policy phải cho phép port Flight, không chỉ port HTTP API.
- Không để proxy buffer hoặc cắt gRPC stream như một response HTTP thông thường.

### 8.1. Phân biệt cổng HTTP và Flight

InfluxDB 3 Core thường dùng HTTP endpoint cho API và có hướng dẫn Flight client riêng. Cổng mặc định local được tài liệu ví dụ dùng có thể khác với cổng public của dịch vụ managed. Luôn lấy Flight host/port từ tài liệu sản phẩm hoặc cấu hình triển khai. Không kết luận Flight bị tắt chỉ vì `/health` HTTP trả 200; health HTTP và kết nối gRPC là hai đường khác nhau.

### 8.2. TLS và chứng thư

Flight qua TLS bảo vệ dữ liệu và credential trên đường truyền. Client phải tin cậy CA/certificate server, xác minh hostname và dùng cấu hình gRPC+TLS phù hợp. Không bật chế độ bỏ xác minh chứng thư để chữa lỗi kết nối. Với private CA, cài CA certificate vào trust store hoặc cấu hình trust bundle cho client.

### 8.3. Authentication và database scope

Trong ví dụ InfluxDB 3 Core, Flight/Flight SQL sử dụng database token có quyền đọc database và credential bearer. Thông tin database được truyền trong metadata/header hoặc ticket tùy giao thức client. Token nên được cấp đúng database và quyền cần thiết; không dùng admin token trong ứng dụng đọc dashboard.

Flight SQL là giao thức chung nên cách truyền auth của các server khác có thể khác. Hãy dùng cơ chế auth do InfluxDB product và driver cụ thể tài liệu hóa; không mặc định mọi Flight SQL server đều dùng header giống InfluxDB.

## 9. Hiệu năng: khi nào Arrow Flight có lợi?

Flight có thể phù hợp với workload:

- Truy vấn trả nhiều cột/hàng và client cần xử lý theo cột.
- Ứng dụng Python, Java, Go hoặc .NET cần tích hợp Arrow-native.
- Phân tích dữ liệu lớn, ETL, notebook hoặc pipeline cần đưa Arrow batch sang thư viện khác.
- Ứng dụng muốn SQL driver chuẩn thông qua Flight SQL.
- Muốn giảm chuyển đổi row-oriented JSON/CSV sang columnar representation.

Flight có thể không tạo khác biệt đáng kể khi:

- Query trả vài dòng nhỏ.
- Ứng dụng chỉ hiển thị vài số liệu trong browser.
- Mạng là nút thắt hoặc gRPC bị proxy hạn chế.
- Ứng dụng không có driver Flight tương thích.
- Phần lớn thời gian nằm ở scan/aggregate phía server, không phải truyền kết quả.

### 9.1. So sánh với HTTP CSV/JSON

| Tiêu chí | HTTP JSON/CSV | Arrow Flight |
|---|---|---|
| Dễ debug bằng curl/browser | Cao | Thấp hơn; cần gRPC/Flight client |
| Data format | Text JSON/CSV | Arrow columnar record batches |
| Streaming | Có thể stream response theo API | Flight stream là mô hình cốt lõi |
| SQL semantics | Endpoint/query language của sản phẩm | Flight SQL cung cấp giao thức SQL |
| Tooling | Rộng, phổ biến | Cần Arrow/Flight-aware client |
| Proxy/network | HTTP routing phổ biến | Cần gRPC/HTTP2 support |
| Phù hợp | Web, script nhỏ, tích hợp HTTP | Analytics, Arrow ecosystem, result set lớn |

Không thể kết luận Flight luôn nhanh hơn CSV. Cần benchmark cùng query, cùng time range, cùng result set, cùng mạng và client. So sánh latency, throughput, CPU, memory, số byte truyền và chi phí chuyển đổi dữ liệu.

### 9.2. Tối ưu query trước khi tối ưu transport

- Giới hạn time range để giảm dữ liệu cần đọc.
- Chỉ chọn cột cần thiết thay vì `SELECT *`.
- Lọc tag/field phù hợp với workload.
- Aggregate ở server nếu ứng dụng chỉ cần summary.
- Chia kết quả theo cửa sổ thời gian nếu result set quá lớn.
- Đọc record batch tuần tự và xử lý/ghi ra đích sớm.

Flight giúp truyền kết quả hiệu quả; nó không thay thế thiết kế schema, truy vấn và kiểm soát lượng dữ liệu.

### 9.3. Bộ nhớ và vòng đời Arrow

Arrow dùng buffer và allocator; client phải quản lý vòng đời object/allocator/stream theo API của ngôn ngữ. Java Arrow đặc biệt cần đóng allocator, stream và client để giải phóng native memory. Python `read_all()` có thể tạo bảng lớn trong RAM; dùng `read_chunk()` nếu kết quả lớn. Go reader phải kiểm tra lỗi sau khi lặp và giải phóng record theo quy ước thư viện.

Không giữ tất cả record batch trong danh sách nếu pipeline có thể xử lý từng batch. Nếu chuyển Arrow sang Pandas, lưu ý việc chuyển kiểu/nullable và copy có thể làm tăng memory; Arrow-native processing có thể giảm chuyển đổi.

## 10. Lựa chọn client và SDK

| Ngôn ngữ | Lựa chọn | Vai trò |
|---|---|---|
| Python | `influxdb3-python` | Client InfluxDB 3 được khuyến nghị cho tích hợp ứng dụng; bọc Flight cho query |
| Python | `pyarrow.flight` | Client Flight cấp thấp, tự xây ticket/DoGet |
| Python | `flightsql-dbapi` | Flight SQL, DB API 2 và SQLAlchemy dialect |
| Go | `influxdb3-go` | Client InfluxDB 3 chính thức; bọc Flight cho query |
| Go | Apache Arrow Go Flight SQL | Kết nối Flight SQL trực tiếp |
| Java | `influxdb3-java` | Client InfluxDB 3 cho ứng dụng Java |
| Java | Apache Arrow Flight SQL Java | Driver Flight SQL cho SQL/RPC |
| C#/.NET | `influxdb3-csharp` | Client InfluxDB 3 |
| JavaScript | `influxdb3-js` | Client InfluxDB 3 |
| Rust | `influxdb3-rust` | Client InfluxDB 3 |

Danh sách thư viện và tính năng thay đổi theo phiên bản. Kiểm tra release, compatibility matrix và ví dụ đúng sản phẩm. Với ứng dụng InfluxDB-specific, SDK chính thức thường giúp đơn giản hóa auth, endpoint, query và xử lý dữ liệu. Với ứng dụng dùng nhiều database hỗ trợ Flight SQL, driver chuẩn có thể giảm phụ thuộc API riêng của từng vendor.

### 10.1. Quy trình chọn SDK

1. Xác định sản phẩm/edition và endpoint Flight đang được cung cấp.
2. Xác định query language: SQL hay InfluxQL.
3. Chọn InfluxDB 3 client library nếu cần tích hợp sản phẩm và cả write/query.
4. Chọn Flight SQL driver nếu cần SQL DB API/SQLAlchemy hoặc giao diện chung.
5. Chọn Flight RPC trực tiếp nếu cần giao thức IOx-specific và kiểm soát ticket.
6. Kiểm tra TLS, auth metadata, database name và read permission.
7. Test query nhỏ, sau đó query lớn theo batch; đo memory và throughput.
8. Kiểm tra xử lý lỗi, timeout, cancellation, reconnect và đóng tài nguyên.

## 11. Xử lý lỗi Flight/Flight SQL

| Triệu chứng | Nguyên nhân thường gặp | Cách xử lý |
|---|---|---|
| HTTP API hoạt động nhưng Flight connect thất bại | Sai Flight host/port hoặc Flight service chưa được expose | Xác minh endpoint gRPC theo product deployment |
| `UNAVAILABLE` / connection refused | Firewall, port, server hoặc proxy không tới được | Kiểm tra route, listener, network policy và server logs |
| Lỗi HTTP/2 protocol | Proxy chuyển gRPC thành HTTP/1.1 hoặc không bật HTTP/2 | Cấu hình proxy hỗ trợ gRPC/HTTP2 end-to-end |
| TLS handshake/certificate error | CA, SNI, hostname hoặc trust store không khớp | Cài CA đúng, xác minh hostname/certificate |
| `UNAUTHENTICATED` | Token sai/hết hiệu lực hoặc thiếu Bearer metadata | Dùng database token đúng, gửi auth theo driver |
| `PERMISSION_DENIED` | Token không có quyền read database | Cấp read permission đúng database |
| Database không tồn tại | Metadata database/header hoặc namespace trong ticket sai | Xác minh tên database và chính tả |
| SQL query lỗi | SQL dialect/hàm/cột không được engine hỗ trợ | Chạy query nhỏ trong công cụ query cùng engine |
| InfluxQL lỗi qua Flight SQL | Dùng sai giao thức; Flight SQL chỉ nhận SQL | Dùng IOx-specific Flight RPC với `query_type=influxql` hoặc client phù hợp |
| FlightInfo có nhiều endpoint | Query được chia thành nhiều partition/result stream | Lấy ticket và đọc các endpoint theo contract client |
| Kết quả thiếu/trống | Query/time range/filter hoặc database sai | Xác minh SQL và dữ liệu bằng client/API cùng database |
| Client memory tăng mạnh | `read_all()` với result set lớn hoặc giữ nhiều batch | Đọc từng chunk, xử lý và giải phóng |
| Query dài bị ngắt | Proxy idle/stream timeout hoặc client deadline | Điều chỉnh timeout/keepalive theo SLA và log |
| Metadata reflection không hoạt động | Server/client không hỗ trợ tính năng hoặc chưa bật | Kiểm tra feature/command support theo phiên bản |
| Flight SQL prepared statement lỗi | Server chưa triển khai command tương ứng | Kiểm tra danh sách Flight SQL commands được server hỗ trợ |

Khi điều tra, ghi lại hostname/port (đã che thông tin nhạy cảm), RPC method, thời điểm, database, query ID nếu có, gRPC status và message. Không ghi token, ticket chứa thông tin nhạy cảm hoặc toàn bộ dữ liệu trả về vào log chia sẻ.

## 12. Bài thực hành: so sánh HTTP SQL với Flight SQL trên InfluxDB 3 Core

### 12.1. Chuẩn bị

- InfluxDB 3 Core đang chạy.
- Database ví dụ `factory` có table `environment` với các cột `time`, `site`, `device_id`, `temperature_c`.
- Token read cho database.
- Endpoint HTTP query và endpoint Flight SQL có thể truy cập.

### 12.2. Query SQL tương đương

Câu query:

```sql
SELECT
  time,
  site,
  device_id,
  temperature_c
FROM environment
WHERE site = 'hn_plant'
  AND time >= now() - INTERVAL '1 hour'
ORDER BY time DESC
LIMIT 1000;
```

Thực hiện query qua HTTP API theo hướng dẫn InfluxDB 3 Core, sau đó dùng Flight SQL client ở mục 6 để gửi **cùng câu SQL**. Không thay đổi database, time range, token permission hoặc result limit giữa hai lần thử.

### 12.3. Ghi nhận kết quả

| Chỉ số | HTTP API | Flight SQL |
|---|---:|---:|
| Thời gian thiết lập kết nối |  |  |
| Thời gian tới record đầu tiên |  |  |
| Tổng thời gian query/transfer |  |  |
| Số hàng nhận được |  |  |
| Số byte response |  |  |
| CPU client |  |  |
| Peak memory client |  |  |
| Kiểu dữ liệu trả về | JSON/CSV theo API | Arrow schema/record batch |
| Kết quả có khớp? |  |  |

Không điền số liệu giả định. Chạy lặp nhiều lượt để phân biệt cold connection và connection reuse; ghi rõ client/server version, host, TLS, proxy và cấu hình mạng. Flight có thể thắng ở result set lớn và Arrow-native consumer, trong khi HTTP có thể đơn giản hơn với kết quả nhỏ.

### 12.4. Tiêu chí kết luận

Chỉ chọn Flight SQL khi:

- Server edition/version hỗ trợ Flight SQL.
- Proxy/network cho phép gRPC HTTP/2.
- SDK/driver tương thích với giao thức và TLS/auth.
- Kết quả Arrow giúp giảm chi phí chuyển đổi hoặc hỗ trợ tích hợp.
- Memory/stream lifecycle được quản lý và benchmark đạt mục tiêu.

Nếu một điều kiện chưa đạt, dùng HTTP API tương ứng sản phẩm hoặc SDK InfluxDB 3 được khuyến nghị cho đến khi hạ tầng Flight sẵn sàng.

## 13. Bài tập và lời giải

### Bài 1 — Ứng dụng InfluxDB 2.x muốn dùng Flight SQL

Một ứng dụng đang kết nối InfluxDB OSS 2.x bằng `/api/v2/query` và muốn thay bằng `FlightSQLClient`.

**Lời giải:** không thể chỉ thay class client. InfluxDB OSS 2.x tiêu chuẩn sử dụng HTTP v2 API/client libraries; Flight SQL là giao thức cần Flight SQL server. Nếu vẫn dùng 2.x, tiếp tục HTTP API/Flux client. Nếu chuyển sang InfluxDB 3, kiểm tra endpoint Flight, SQL compatibility và migration của ứng dụng.

### Bài 2 — Cần InfluxQL trên InfluxDB 3

Một ứng dụng cũ có truy vấn InfluxQL và muốn lấy kết quả Arrow.

**Lời giải:** dùng InfluxDB 3 IOx-specific Flight RPC với ticket `query_type` là `influxql`, hoặc dùng client InfluxDB 3 hỗ trợ InfluxQL. Flight SQL client chỉ truy vấn SQL, không dùng để gửi InfluxQL.

### Bài 3 — Query SQL trả hàng triệu record

Ứng dụng Python dùng `reader.read_all()` và bị tăng RAM đột biến.

**Lời giải:** chuyển sang đọc `read_chunk()` tuần tự, xử lý record batch hiện tại và ghi/aggregate kết quả theo từng batch. Giảm số cột/time range hoặc aggregate phía server nếu không cần toàn bộ raw points.

### Bài 4 — HTTP API query chạy, Flight SQL qua proxy lỗi

Ứng dụng nhận `UNAVAILABLE` hoặc HTTP/2 protocol error.

**Lời giải:** kiểm tra tuyến gRPC, HTTP/2 end-to-end, TLS/SNI, idle timeout và port Flight. HTTP API chạy được không chứng minh proxy đang chuyển tiếp Flight RPC đúng cách.

### Bài 5 — Có nên chuyển mọi query sang Flight?

Một dashboard chỉ lấy 5 giá trị thống kê và một pipeline phân tích lấy hàng triệu hàng.

**Lời giải:** dashboard nhỏ thường có thể tiếp tục HTTP API vì đơn giản và tương thích rộng. Pipeline phân tích lớn có thể hưởng lợi từ Arrow Flight/Flight SQL nếu server và SDK hỗ trợ. Quyết định dựa trên benchmark và yêu cầu tích hợp, không chỉ dựa vào tên giao thức.

### Câu hỏi tự kiểm tra

1. **Arrow Flight là database hay format?** Không; đó là giao thức RPC truyền dữ liệu Arrow.
2. **Flight SQL có phải SQL engine?** Không; đó là giao thức SQL trên Flight, engine thuộc database.
3. **Flight SQL có dùng InfluxQL trên InfluxDB 3 Core không?** Không; Flight SQL dùng SQL. IOx-specific Flight RPC hỗ trợ SQL và InfluxQL.
4. **InfluxDB 2.x OSS có thể mặc định kết nối Flight không?** Không; dùng HTTP v2 API/client trừ khi một sản phẩm/gateway khác công bố Flight riêng.
5. **InfluxDB 3 client libraries dùng Flight cho mục đích gì?** Truy vấn SQL/InfluxQL; đường ghi dùng HTTP APIs.
6. **`FlightInfo` chứa gì?** Metadata kết quả, endpoint và ticket để client lấy stream.
7. **`DoGet()` làm gì?** Lấy Arrow stream theo ticket.
8. **Vì sao không luôn `read_all()`?** Result set lớn có thể chiếm nhiều RAM.
9. **Flight SQL yêu cầu transport nào?** gRPC trên HTTP/2; proxy phải hỗ trợ HTTP/2.
10. **Cài `pyarrow` có đủ để query Flight?** Không; cần Flight service và endpoint đúng, cùng client/auth phù hợp.
11. **Server Flight SQL có bắt buộc triển khai mọi command trong chuẩn?** Không; kiểm tra tập lệnh được sản phẩm hỗ trợ.
12. **Flight luôn nhanh hơn HTTP CSV?** Không; benchmark cùng workload và xét chi phí query, transfer, CPU, memory.

## 14. Tài liệu chính thức

- [Apache Arrow Flight RPC — kiến trúc và RPC methods](https://arrow.apache.org/docs/format/Flight.html).
- [Apache Arrow Flight SQL — giao thức SQL, metadata và query execution](https://arrow.apache.org/docs/format/FlightSql.html).
- [InfluxDB 3 Core — Apache Arrow Flight RPC clients](https://docs.influxdata.com/influxdb3/core/reference/client-libraries/flight/).
- [InfluxDB 3 Core — InfluxDB API client libraries](https://docs.influxdata.com/influxdb3/core/reference/client-libraries/).
- [InfluxDB 3 Core — Python Flight client](https://docs.influxdata.com/influxdb3/core/reference/client-libraries/flight/python-flight/).
- [InfluxDB 3 Core — Python Flight SQL DBAPI client](https://docs.influxdata.com/influxdb3/core/reference/client-libraries/flight/python-flightsql-dbapi/).
- [InfluxDB 3 Core — Go Flight client](https://docs.influxdata.com/influxdb3/core/reference/client-libraries/flight/go-flight/).
- [InfluxDB 3 Core — Java Flight SQL package](https://docs.influxdata.com/influxdb3/core/reference/client-libraries/flight/java-flightsql/).
- [InfluxDB 3 Enterprise — Arrow Flight RPC and Flight SQL clients](https://docs.influxdata.com/influxdb3/enterprise/reference/client-libraries/flight-sql/).
- [InfluxDB Clustered — Arrow Flight SQL implementation and supported commands](https://docs.influxdata.com/influxdb3/clustered/reference/internals/arrow-flightsql/).

**Ghi nhớ:** Arrow là định dạng cột; Flight là giao thức RPC truyền Arrow; Flight SQL là phần mở rộng cho SQL database. Trong InfluxDB 3 Core, IOx-specific Flight RPC truy vấn được SQL hoặc InfluxQL, còn Flight SQL chỉ dùng SQL; SDK InfluxDB 3 sử dụng HTTP APIs để ghi và Flight clients để query. InfluxDB 1.x/2.x tiêu chuẩn tiếp tục dùng API/client của thế hệ đó. Chỉ chọn Flight khi đúng server, edition, endpoint, HTTP/2, TLS, token và SDK đều hỗ trợ; với result set lớn, đọc record batch theo stream và benchmark thay vì mặc định gom tất cả vào RAM.
