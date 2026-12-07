# Catalog, schema và metadata điều khiển truy cập dữ liệu

> **Chương:** Bộ máy InfluxDB 3. **Phạm vi:** hiểu catalog SQL, database, schema và metadata trong InfluxDB 3; phân biệt metadata mô tả dữ liệu với quyền truy cập; đọc thông tin schema và token; áp dụng token scope, schema mode và RBAC đúng theo InfluxDB 3 Core hoặc Enterprise. Ví dụ dùng database **telemetry**, table **env_sensor**, tag **site**/**device_id** và field **temperature_c**/**humidity_pct**.

InfluxDB 3 có hai nhóm cơ chế cần hiểu cùng nhau nhưng không được đánh đồng. **Catalog và schema** mô tả database, table, column cùng metadata mà query engine nhìn thấy. **Authentication và authorization** xác định ai hoặc token nào được phép đọc, ghi, mô tả hay quản trị các resource đó. Một table xuất hiện trong metadata không có nghĩa mọi client đều được đọc dữ liệu của table; ngược lại, token có quyền query database không tự làm cho một table hoặc column chưa được khai báo trong explicit schema trở nên hợp lệ.

Bài này tập trung vào ranh giới giữa cấu trúc và quyền truy cập, đặc biệt là khác biệt giữa InfluxDB 3 Core và InfluxDB 3 Enterprise. Đây là khác biệt quan trọng khi triển khai Telegraf, dashboard, ứng dụng truy vấn và tài khoản vận hành.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt instance, catalog, database, schema, table và column trong InfluxDB 3.
2. Giải thích vai trò của catalog **public**, schema **iox**, **system** và **information_schema**.
3. Dùng **SHOW TABLES**, **SHOW COLUMNS**, **information_schema** và system tables để khám phá metadata.
4. Phân biệt metadata mô tả schema với dữ liệu time-series và metadata về token.
5. Giải thích authentication, authorization, subject, resource, action và permission trong mô hình ABAC.
6. Nhận biết phạm vi token quản trị của InfluxDB 3 Core và resource token có phạm vi của Enterprise.
7. Phân biệt quyền **read**, **write**, **describe**, **create**, **delete** và quyền đọc system endpoint.
8. Hiểu RBAC đa người dùng trong InfluxDB 3 Enterprise 3.12+, gồm các role Admin, Auditor và Member.
9. Phân biệt implicit schema với explicit schema và hiểu vì sao schema enforcement không thay thế authorization.
10. Thiết kế luồng cấp quyền tối thiểu cho Telegraf, dashboard, analyst và người quản trị.
11. Chẩn đoán lỗi truy cập dựa trên database context, token scope, role, schema mode và metadata.
12. Tránh các giả định sai khi chuyển cấu hình bảo mật giữa InfluxDB 3 Core và Enterprise.

## 2. Mô hình tổ chức dữ liệu và metadata

### 2.1 Từ instance đến column

InfluxDB 3 lưu dữ liệu time-series trong các **database**. Mỗi database có thể chứa nhiều **table**; table có các **column** đại diện cho timestamp, tag và field.

| Cấp | Ý nghĩa trong InfluxDB 3 | Ví dụ |
|---|---|---|
| Instance | Một máy chủ hoặc cluster InfluxDB 3 | metrics-prod |
| Database | Không gian chứa dữ liệu time-series | telemetry |
| Catalog | Namespace catalog mà SQL query engine sử dụng | public |
| Schema | Nhóm logic các table và view trong catalog | iox, system, information_schema |
| Table | Nhóm dữ liệu tương ứng measurement | env_sensor |
| Column | Timestamp, tag hoặc field | time, site, temperature_c |

Trong ngữ cảnh SQL của InfluxDB 3, **public** thường là catalog mặc định của DataFusion; **iox** là schema chứa các table do người dùng tạo; **system** chứa các table metadata vận hành; **information_schema** chứa các view mô tả cấu trúc SQL.

**Database** và **schema** là hai cấp khác nhau. Tham số **db** của Query API hoặc tùy chọn **--database** của CLI chọn database cần truy vấn. Trong database đó, catalog/schema xác định namespace của table. Không dùng tên **iox** như thể đó là database, và không dùng tên catalog **public** để thay cho database.

### 2.2 Sơ đồ quan hệ

```mermaid
flowchart TD
    I["InfluxDB 3 instance / cluster"] --> D["Database: telemetry"]
    I --> C["SQL catalog: public"]
    D -. "database context for query" .-> C
    C --> IOX["Schema: iox"]
    C --> SYS["Schema: system"]
    C --> IS["Schema: information_schema"]
    IOX --> T["Table: env_sensor"]
    T --> TIME["time"]
    T --> TAGS["site, device_id"]
    T --> FIELDS["temperature_c, humidity_pct"]
    SYS --> ST["queries, parquet_files, caches..."]
    IS --> META["tables, columns, views, df_settings..."]
    I --> AUTH["Authentication / Authorization"]
    AUTH --> TOK["Tokens / user identity"]
    TOK --> PERM["Permissions on database and system resources"]
```

Metadata mô tả các object trong catalog; lớp authorization quyết định token hoặc người dùng có thể thực hiện hành động nào trên resource. Hai lớp này liên kết với nhau khi query được thực thi nhưng không phải một cơ chế.

### 2.3 Khác biệt với InfluxDB 1.x và 2.x

| Thế hệ | Namespace dữ liệu quen thuộc | Tương ứng gần đúng trong InfluxDB 3 |
|---|---|---|
| InfluxDB 1.x | Database + retention policy + measurement | Database + table; retention được cấu hình ở database/table tùy sản phẩm |
| InfluxDB 2.x | Organization + bucket + measurement | Database + table |
| InfluxDB 3.x | Database + table + column; SQL catalog/schema cung cấp namespace metadata | Mô hình hiện hành |

Trong InfluxDB 1.x, retention policy là một phần của cách định danh dữ liệu. InfluxDB 3 hợp nhất database và retention period thành một mô hình database; InfluxQL compatibility vẫn cần ánh xạ DBRP theo quy ước tương thích. Khi chuyển ứng dụng, không giả định tên database, bucket và schema SQL có thể thay thế nhau trong mọi API.

## 3. Khám phá catalog và schema bằng SQL

### 3.1 Liệt kê table

Chọn database trước, sau đó dùng **SHOW TABLES**:

```sql
SHOW TABLES;
```

Kết quả có các cột như **table_catalog**, **table_schema**, **table_name** và **table_type**. Ví dụ rút gọn:

```text
table_catalog | table_schema       | table_name  | table_type
public        | iox                | env_sensor  | BASE TABLE
public        | system             | queries     | BASE TABLE
public        | information_schema | tables      | VIEW
public        | information_schema | columns     | VIEW
```

- **table_catalog**: catalog SQL chứa object.
- **table_schema**: schema chứa object.
- **table_name**: tên table hoặc view.
- **table_type**: loại object, ví dụ table dữ liệu hoặc view.

Table trong schema **iox** là table do người dùng tạo. **system** và **information_schema** là namespace metadata. Danh sách cụ thể phụ thuộc phiên bản và sản phẩm.

### 3.2 Truy vấn information_schema.tables

Khi cần lọc và sắp xếp metadata:

```sql
SELECT
  table_catalog,
  table_schema,
  table_name,
  table_type
FROM information_schema.tables
WHERE table_schema = 'iox'
ORDER BY table_name;
```

Query này liệt kê table dữ liệu trong schema **iox**. Nó không đọc các point cảm biến và cũng không cho biết token nào có quyền đọc table.

### 3.3 Xem column của một table

```sql
SHOW COLUMNS IN env_sensor;
```

Hoặc truy vấn metadata chi tiết:

```sql
SELECT
  table_schema,
  table_name,
  column_name,
  data_type,
  is_nullable
FROM information_schema.columns
WHERE table_schema = 'iox'
  AND table_name = 'env_sensor'
ORDER BY ordinal_position;
```

**data_type** cho biết kiểu dữ liệu của column; **is_nullable** cho biết column có thể nhận NULL hay không. Tag và field đều hiện thành column trong SQL. Một column kiểu chuỗi chưa đủ để kết luận nó là tag; đối chiếu định nghĩa table hoặc cấu hình ingest.

### 3.4 Xem schema và setting của session

Liệt kê schema trong catalog:

```sql
SELECT
  catalog_name,
  schema_name
FROM information_schema.schemata
ORDER BY catalog_name, schema_name;
```

Xem cấu hình session query engine:

```sql
SHOW ALL;
```

Hoặc:

```sql
SELECT name, setting
FROM information_schema.df_settings
ORDER BY name;
```

**SHOW ALL** và **information_schema.df_settings** phản ánh setting của session DataFusion hiện tại. Đây không phải danh sách permission, không phải cấu hình toàn server và không phải bằng chứng một token có thể truy cập mọi database.

### 3.5 Chọn database context đúng

CLI:

```bash
influxdb3 query \
  --database telemetry \
  --token "$INFLUXDB3_AUTH_TOKEN" \
  "SHOW TABLES"
```

HTTP Query API:

```bash
curl --get "http://localhost:8181/api/v3/query_sql" \
  --header "Authorization: Bearer $INFLUXDB3_AUTH_TOKEN" \
  --data-urlencode "db=telemetry" \
  --data-urlencode "q=SHOW TABLES" \
  --data-urlencode "format=jsonl"
```

**db=telemetry** xác định database cho câu SQL. Token trong header được kiểm tra trước khi server cho phép thực hiện thao tác. Không đưa token thật vào câu SQL, URL, mã nguồn hoặc log.

## 4. System schema và metadata nội bộ

### 4.1 Phân biệt ba schema

| Namespace | Nội dung | Ví dụ |
|---|---|---|
| **iox** | Table dữ liệu do người dùng tạo | env_sensor, host_metrics |
| **system** | Metadata về hoạt động của server và table | queries, parquet_files, last_caches |
| **information_schema** | View mô tả catalog và schema | tables, columns, views, df_settings |

**system.queries** có thể cung cấp thông tin về query đang chạy hoặc đã thực thi gần đây. **system.parquet_files** mô tả file lưu trữ mà engine quản lý. Những table này có thể khác nhau theo phiên bản; hãy kiểm tra **SHOW TABLES** và **SHOW COLUMNS** trước khi phụ thuộc vào một column cụ thể.

### 4.2 Phân biệt schema system và database _internal

Một số tài liệu và API InfluxDB 3 sử dụng database đặc biệt **_internal** để truy vấn metadata quản trị, chẳng hạn **system.tokens**. Đây là database đặc biệt, không đồng nghĩa với schema **system** trong database nghiệp vụ.

Ví dụ truy vấn metadata token khi phiên bản và quyền cho phép:

```sql
SELECT
  name,
  permissions
FROM system.tokens;
```

Chạy truy vấn này trong database **_internal** bằng token có quyền phù hợp. Metadata token có thể gồm tên, permission, thời điểm tạo hoặc hash; server không trả lại token secret thô sau khi tạo. Không giả định mọi role đều được phép query **_internal**.

### 4.3 Metadata không phải dữ liệu cảm biến

**information_schema.columns** mô tả column; **system.queries** mô tả hoạt động query; **system.tokens** mô tả token. Chúng không thay thế dữ liệu trong **iox.env_sensor**.

Khi dashboard không có dữ liệu, phân biệt ba khả năng:

1. Table không tồn tại hoặc chưa có point.
2. Query đang chọn sai database/schema/table.
3. Token không có quyền query resource hoặc quyền mô tả metadata cần thiết.

Không suy luận rằng table không tồn tại chỉ vì client không đọc được nó; quyền truy cập có thể giới hạn khả năng liệt kê hoặc truy vấn.

## 5. Catalog metadata và authorization là hai lớp riêng

### 5.1 Metadata trả lời “có object nào?”

Catalog và schema trả lời các câu hỏi:

- Database đang chọn có table nào?
- Table thuộc schema nào?
- Column nào tồn tại và có kiểu dữ liệu gì?
- Object là table dữ liệu hay view?
- Session query đang dùng catalog/schema mặc định nào?

Đó là thông tin cấu trúc. Metadata không tự cấp quyền cho người gọi.

### 5.2 Authorization trả lời “được phép làm gì?”

Authorization đánh giá:

- **Subject:** token hoặc user đang gọi.
- **Resource:** database, system endpoint hoặc resource khác.
- **Action:** read, write, describe, create, delete...
- **Permission:** hành động nào được phép trên resource cụ thể.
- **Context:** thông tin ngữ cảnh bổ sung nếu chính sách sử dụng.

Ví dụ token có quyền **read** trên database **telemetry** có thể query dữ liệu được cấp quyền. Token chỉ có **describe** có thể được phép liệt kê database hoặc xem schema nhưng không đọc point. Quyền **write** cho phép ingest dữ liệu; nó không tự động cho phép xóa database hoặc quản lý user.

### 5.3 Schema mode không phải ACL

Explicit schema có thể từ chối một write vì table hoặc column chưa được khai báo. Đây là kiểm tra hợp đồng dữ liệu, không phải kiểm tra danh tính hay quyền đọc.

Tương tự, việc một column xuất hiện trong **information_schema.columns** không có nghĩa hệ thống hỗ trợ quyền đọc/ghi riêng từng column. Quyền truy cập database/resource được quản lý ở lớp authorization; không dùng tên schema, tag hoặc field để thay thế ACL.

## 6. Authentication và authorization trong InfluxDB 3 Core

### 6.1 Mô hình ABAC

InfluxDB 3 Core dùng mô hình **Attribute-Based Access Control (ABAC)** để đánh giá permission. Trong mô hình này:

- **Authentication (authn)** xác minh token.
- **Authorization (authz)** quyết định token có được thực hiện action trên resource hay không.
- **Subject** là token đại diện cho caller.
- **Resource** gồm database và system information endpoint.
- **Action** là thao tác được yêu cầu.
- **Permission** mô tả tập action được phép trên resource.

Token là thông tin xác thực của một subject; người có token có thể thực hiện các thao tác mà token được cấp. Vì vậy, bảo vệ token cũng quan trọng như bảo vệ mật khẩu.

### 6.2 Admin token trong Core

InfluxDB 3 Core hỗ trợ admin token:

- **Operator token** có tên **_admin**, là token quản trị đầu tiên được tạo cho instance.
- Operator token có toàn quyền, không thể chỉnh sửa hoặc xóa; có thể regenerate bằng quy trình CLI/API.
- **Named admin token** do quản trị viên tạo, có toàn quyền; có thể đặt expiry, chỉnh sửa hoặc xóa.
- Secret được trả về khi tạo token; hãy lưu trong secret manager ngay lúc đó.

Tạo operator token:

```bash
influxdb3 create token --admin
```

Tạo named admin token:

```bash
influxdb3 create token \
  --admin \
  --name "ops-maintenance" \
  --expiry 90d \
  --token "$OPERATOR_TOKEN"
```

Admin token cấp toàn quyền trên instance. Không dùng một token quản trị chung cho mọi Telegraf agent và dashboard nếu không cần quyền quản trị.

### 6.3 Cung cấp token cho CLI và HTTP API

CLI có thể nhận token qua biến môi trường:

```bash
export INFLUXDB3_AUTH_TOKEN="$INFLUX_TOKEN"
influxdb3 show databases
```

Hoặc truyền **--token** trực tiếp. HTTP API dùng Bearer:

```http
Authorization: Bearer AUTH_TOKEN
```

Các endpoint tương thích InfluxDB 1.x/2.x cũng hỗ trợ cơ chế token tương ứng. Với endpoint v1 Basic compatibility, password là token và username bị bỏ qua; với endpoint v2, dùng **Authorization: Token**. Ưu tiên header thay vì truyền token trong query string vì URL có thể bị ghi vào access log, proxy log hoặc lịch sử terminal.

### 6.4 Giới hạn của Core so với Enterprise

Không áp dụng lệnh tạo **resource token** của Enterprise cho Core. Tài liệu Core tập trung vào admin token và mô hình ABAC; fine-grained resource token với cú pháp **--permission** được tài liệu hóa cho InfluxDB 3 Enterprise và Cloud, không phải tính năng có thể mặc định giả định trong Core.

Một số API tương thích có thể gọi credential là database token. Điều đó không có nghĩa mọi bản Core đều có cùng workflow resource token **db:**/**system:** như Enterprise. Khi thiết kế least privilege, xác minh đúng edition và phiên bản đang chạy trước khi chọn loại token.

## 7. Resource token trong InfluxDB 3 Enterprise

### 7.1 Phạm vi token

InfluxDB 3 Enterprise hỗ trợ **resource token** với permission giới hạn theo resource. Hai nhóm thường gặp:

- **db**: database, cho phép đọc/ghi/mô tả hoặc thao tác database tùy action được hỗ trợ.
- **system**: system information endpoint, ví dụ health hoặc metrics.

Permission có dạng:

```text
RESOURCE_TYPE:RESOURCE_NAMES:ACTIONS
```

Ví dụ:

```text
db:telemetry:read
db:telemetry:write
db:telemetry:read,write
system:health:read
```

**RESOURCE_NAMES** có thể là một hoặc nhiều tên resource, hoặc **\*** nếu cần áp dụng trên toàn bộ resource của loại đó. Wildcard làm phạm vi rộng hơn đáng kể; chỉ dùng khi workload thực sự cần.

### 7.2 Phân biệt các action

| Action | Ý nghĩa khái quát |
|---|---|
| **read** | Query dữ liệu trong database |
| **write** | Ghi dữ liệu vào database |
| **describe** | Liệt kê database và xem schema mà không đọc point data |
| **create** | Tạo database khi resource type và phiên bản hỗ trợ |
| **delete** | Xóa database khi resource type và phiên bản hỗ trợ |
| **system:...:read** | Đọc system endpoint được chỉ định |

Action khả dụng phụ thuộc resource type và phiên bản. Không suy ra **delete** hoặc **create** được hỗ trợ trên system endpoint chỉ vì chúng xuất hiện trong một danh sách action tổng quát.

### 7.3 Tạo token ghi riêng cho Telegraf

Ví dụ tạo token chỉ ghi vào database **telemetry**:

```bash
influxdb3 create token \
  --permission "db:telemetry:write" \
  --name "telegraf-telemetry-writer" \
  --expiry 90d \
  --token "$ADMIN_TOKEN"
```

Token này phục vụ ingest. Nếu Telegraf chỉ gửi metrics, không cần cấp **read** cho token writer. Cấu hình output plugin sử dụng token qua secret/environment variable; không commit token vào file cấu hình được quản lý bằng Git.

### 7.4 Tạo token đọc riêng cho dashboard

```bash
influxdb3 create token \
  --permission "db:telemetry:read" \
  --name "dashboard-telemetry-reader" \
  --expiry 90d \
  --token "$ADMIN_TOKEN"
```

Dashboard chỉ cần query thì không cần quyền ghi hoặc quản trị database. Nếu dashboard cần xem metadata schema, kiểm tra xem role/token có thêm action **describe** theo nhu cầu và phiên bản hay không.

### 7.5 Tạo token chỉ mô tả schema

```bash
influxdb3 create token \
  --permission "db:telemetry:describe" \
  --name "schema-inventory-reader" \
  --expiry 30d \
  --token "$ADMIN_TOKEN"
```

Token kiểu này phù hợp với công cụ kiểm kê table/column mà không cần đọc dữ liệu cảm biến. **describe** không tương đương **read**: khả năng xem schema không đồng nghĩa được query point data.

### 7.6 Cấp quyền đọc một system endpoint

Ví dụ token đọc health endpoint:

```bash
influxdb3 create token \
  --permission "system:health:read" \
  --name "health-probe" \
  --expiry 30d \
  --token "$ADMIN_TOKEN"
```

System token chỉ nên được cấp cho endpoint mà probe cần. Không cấp **system:*:read** cho một health check đơn giản nếu không có yêu cầu đọc toàn bộ system information.

### 7.7 Quản lý token và secret

- **influxdb3 show tokens** liệt kê metadata token; không dùng lệnh này để lấy lại secret đã mất.
- Token secret được trả về khi tạo và không thể đọc lại dạng thô từ metadata.
- Đặt expiry cho token tạm thời hoặc token của ứng dụng có vòng đời rõ ràng.
- Khi token bị lộ hoặc không còn sử dụng, revoke/delete token rồi cập nhật client.
- Theo dõi owner, mục đích, database scope, thời điểm tạo và ngày hết hạn.

Không chia sẻ admin token với ứng dụng thường ngày. Việc cấp quyền tạo resource token cũng cần kiểm soát vì người được phép tạo token có thể tạo token rộng hơn phạm vi họ dùng để truy vấn.

## 8. RBAC đa người dùng trong InfluxDB 3 Enterprise

### 8.1 Phạm vi phiên bản

Multi-user authentication và RBAC trở thành Generally Available trong **InfluxDB 3 Enterprise 3.12**, nhưng vẫn là tính năng opt-in. Nó điều khiển user đăng nhập bằng tài khoản riêng và nhận JWT. Các workflow **apiv3_** token hiện hữu vẫn hoạt động độc lập; bật RBAC không tự động chuyển mọi API token sang user role.

Bật password authentication:

```bash
influxdb3 serve --user-auth-type basic
```

Bật OAuth/OIDC:

```bash
influxdb3 serve --user-auth-type oauth
```

Cho phép cả hai:

```bash
influxdb3 serve --user-auth-type basic,oauth
```

Mặc định **--user-auth-type none**, tức multi-user authentication tắt. Password sign-in cần cấu hình JWT signing key theo hướng dẫn của phiên bản; OAuth/OIDC cần cấu hình issuer, audience và client ID của identity provider.

### 8.2 Ba role dựng sẵn

| Role | Quyền chính | Giới hạn đáng chú ý |
|---|---|---|
| **Admin** | Toàn quyền; quản lý user, role và token | Dành cho quản trị viên tin cậy |
| **Auditor** | Liệt kê/mô tả database; đọc metadata user, role và token | Không query hoặc write dữ liệu |
| **Member** | Query, write, tạo database; tạo/đọc/xóa resource token; đọc user và role | Không xóa database; không quản lý user, role hoặc admin token |

Auditor có thể kiểm tra cấu trúc database nhưng không thể đọc point data. Đây là ví dụ điển hình về khác biệt giữa **describe** và **read**.

Auditor và Member không được truy cập các system endpoint như **/health**, **/metrics**, **/ping**, **/ready**, và không được query database **_internal**. Dùng admin token/role cho các tác vụ quản trị cần quyền đó.

### 8.3 Gán role cho user

Sau khi tạo user và bật multi-user authentication, quản trị viên gán role phù hợp. CLI hỗ trợ thao tác role assignment:

```bash
influxdb3 update user-roles \
  USER_ID \
  --role Auditor \
  --token "$ADMIN_TOKEN"
```

Thay **USER_ID** bằng ID user đã tạo trong Enterprise. Lệnh gán role nhận user ID làm đối số vị trí; user đăng nhập bằng password hoặc OAuth/OIDC tùy cấu hình server.

### 8.4 Custom role

Custom role authoring bị tắt theo mặc định qua **--rbac-authoring-disabled=true**. Khi cần role riêng, quản trị viên phải chủ động bật role authoring theo hướng dẫn của bản Enterprise. Không giả định có thể tạo role tùy chỉnh ngay sau khi bật user authentication.

### 8.5 Giới hạn quan trọng khi cấp quyền tạo token

Trong RBAC Enterprise, user có quyền tạo resource token (ví dụ Admin hoặc Member) có thể tạo token với database permission rộng hơn database scope của role họ đang có. Vì vậy, quyền **Create Resource tokens** là quyền nhạy cảm; chỉ cấp cho người đáng tin cậy. RBAC role của user không phải lúc nào cũng giới hạn được phạm vi token mà user đó tự tạo.

## 9. Explicit schema và implicit schema

### 9.1 Implicit schema

Implicit schema là chế độ mặc định. Khi ghi Line Protocol với table hoặc column mới, InfluxDB 3 có thể tự tạo table/column theo dữ liệu nhận được. Chế độ này phù hợp khi schema phát triển linh hoạt và ứng dụng ingest cần thêm field mới mà không khai báo trước.

### 9.2 Explicit schema

Explicit schema yêu cầu khai báo table và column trước khi ghi. Write tham chiếu table hoặc column chưa được khai báo sẽ bị từ chối.

Ví dụ tạo database explicit trên InfluxDB 3 Enterprise:

```bash
influxdb3 create database \
  --schema-mode explicit \
  --token "$ADMIN_TOKEN" \
  telemetry_strict
```

Sau đó khai báo table/tag/field theo lệnh/API quản trị schema của Enterprise trước khi gửi point. Schema mode được chọn khi tạo database và không thể chuyển đổi tại chỗ sang mode còn lại; muốn đổi mode phải tạo database mới và migrate dữ liệu.

### 9.3 Core và Enterprise khác nhau

| Tính năng | InfluxDB 3 Core | InfluxDB 3 Enterprise |
|---|---|---|
| Implicit schema | Có, mặc định | Có, mặc định |
| Explicit schema | Không hỗ trợ | Có |
| Write vào table/column chưa khai báo | Có thể tạo tự động theo implicit mode | Tạo tự động nếu implicit; bị từ chối nếu explicit |
| Đổi schema mode sau khi tạo database | Không có explicit mode để chuyển | Không thể đổi mode tại chỗ |
| Mục tiêu | Ingest linh hoạt | Có thể enforce hợp đồng schema trước ingest |

Explicit schema không phải permission model. Nó kiểm tra cấu trúc write; token/role vẫn quyết định ai được ghi database. Schema mode cũng không tạo quyền đọc riêng theo từng column.

### 9.4 Schema evolution

Trong explicit schema, việc mở rộng schema theo quy tắc của Enterprise có thể cho phép thêm table/column đã khai báo. Không coi đó là cơ chế tự động rename, drop hoặc đổi kiểu column. Kiểm tra giới hạn schema evolution của đúng release trước khi thiết kế migration.

## 10. Quy trình kiểm tra metadata và quyền truy cập

Một quy trình chẩn đoán nên đi từ namespace tới permission:

### Bước 1 — Xác định đúng instance và edition

Ghi nhận Core hay Enterprise, version cụ thể, endpoint/port và chế độ auth đang bật. Không dùng hướng dẫn **--permission** hoặc RBAC Enterprise cho Core nếu chưa xác nhận tính năng tương ứng.

### Bước 2 — Chọn database

Dùng **--database** trong CLI hoặc **db** trong HTTP Query API. Một query hợp lệ nhưng chạy trên database khác có thể trả table rỗng hoặc báo không tìm thấy object.

### Bước 3 — Khám phá table/schema

```sql
SHOW TABLES;
```

Lọc các object người dùng trong schema **iox**; kiểm tra **table_type** để phân biệt table với view metadata.

### Bước 4 — Xác minh column

```sql
SHOW COLUMNS IN env_sensor;
```

Đối chiếu column name, data type và nullability với cấu hình Telegraf/Line Protocol hoặc schema đã khai báo.

### Bước 5 — Xác định subject/token

Kiểm tra ứng dụng đang dùng token nào, token còn hạn không, token thuộc Core hay Enterprise workflow và secret được truyền qua header/environment variable nào.

### Bước 6 — Đối chiếu permission

Với Enterprise resource token, kiểm tra database name và action **read**, **write**, **describe** cần thiết. Với Enterprise RBAC, kiểm tra user role và trạng thái multi-user authentication. Với Core, xác nhận token có phải admin token được phép thực hiện action đó hay không.

### Bước 7 — Kiểm tra metadata nội bộ khi được phép

Quản trị viên có thể dùng **influxdb3 show tokens** hoặc query metadata token trong **_internal** khi phiên bản hỗ trợ và token có quyền. Không yêu cầu analyst hoặc dashboard đọc **_internal** để vận hành thông thường.

## 11. Ví dụ thực tế: phân tách quyền theo vai trò ứng dụng

Giả sử một nền tảng giám sát có bốn thành phần:

| Thành phần | Nhiệm vụ | Quyền phù hợp trong Enterprise |
|---|---|---|
| Telegraf agents | Ghi metrics vào **telemetry** | **db:telemetry:write** |
| Dashboard | Đọc metrics và vẽ biểu đồ | **db:telemetry:read** |
| Schema inventory job | Liệt kê table/column | **db:telemetry:describe** |
| Operations admin | Tạo database, token và quản trị server | Admin token/role theo quy trình kiểm soát |

Tách token theo workload giúp khi dashboard bị lộ secret, kẻ tấn công không tự động có quyền ghi hoặc quản trị database. Khi Telegraf cần ghi nhiều database, cấp chính xác các database đó thay vì wildcard toàn instance.

Trong Core, không bê nguyên các resource-token ví dụ của Enterprise. Nếu chỉ có admin token, bảo vệ token quản trị như credential có toàn quyền; giới hạn bề mặt mạng, tách instance/database theo yêu cầu vận hành và cân nhắc Enterprise nếu cần resource-level token và multi-user RBAC.

## 12. Lỗi truy cập thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| HTTP 401 hoặc unauthorized | Token sai, hết hạn, bị revoke hoặc không được gửi | Kiểm tra Authorization header, secret và expiry |
| Token hợp lệ nhưng query bị từ chối | Thiếu action hoặc resource scope | Đối chiếu database và permission **read** |
| Ghi bị từ chối | Token thiếu **write** hoặc explicit schema chưa khai báo table/column | Kiểm tra permission và schema mode |
| Không liệt kê được database/schema | Thiếu **describe** hoặc role không có quyền xem metadata | Kiểm tra describe permission/role |
| **SHOW TABLES** không thấy table | Sai database context hoặc table chưa được ingest | Kiểm tra **db**, ingest và schema **iox** |
| **information_schema.columns** trả rỗng | Lọc sai schema/table hoặc database | Xem **SHOW TABLES**, **SHOW COLUMNS** |
| Analyst đọc được schema nhưng không query point | Chỉ có **describe**, thiếu **read** | Cấp read nếu nghiệp vụ cần dữ liệu |
| Member không query **_internal** | Giới hạn RBAC được thiết kế cho system database | Dùng system/admin workflow được phép |
| Resource token command lỗi trên Core | Đang dùng tính năng Enterprise | Xác minh edition và tài liệu token đúng sản phẩm |
| Write bị từ chối dù token có quyền | Table/column chưa khai báo trong explicit schema | Kiểm tra định nghĩa schema và write payload |
| Token lộ trong log | Truyền token qua URL hoặc log request header | Chuyển sang secret store và Bearer header; rotate token |
| User role không có hiệu lực với API token cũ | RBAC áp dụng cho multi-user JWT; **apiv3_** token workflow độc lập | Xác định loại credential thực tế của client |

## 13. Checklist thiết kế quyền và metadata

- [ ] Đã xác định đúng InfluxDB 3 Core hay Enterprise và version.
- [ ] Đã phân biệt instance, database, catalog, schema, table và column.
- [ ] Đã xác định database context trước khi query metadata.
- [ ] Đã dùng **SHOW TABLES**/**SHOW COLUMNS** để xác minh cấu trúc thực tế.
- [ ] Đã phân biệt **iox**, **system** và **information_schema**.
- [ ] Không coi catalog/schema metadata là ACL.
- [ ] Đã chọn implicit hay explicit schema phù hợp edition và quy trình ingest.
- [ ] Đã phân biệt quyền đọc dữ liệu với quyền mô tả schema.
- [ ] Token Telegraf chỉ có quyền ghi database cần thiết.
- [ ] Dashboard chỉ có quyền đọc database cần thiết.
- [ ] Token quản trị không được nhúng trong ứng dụng thông thường.
- [ ] Resource token scope được giới hạn theo database/action khi Enterprise hỗ trợ.
- [ ] Đã kiểm soát quyền tạo token vì token mới có thể có scope rộng.
- [ ] RBAC multi-user Enterprise được bật có chủ đích và gán role đúng.
- [ ] Đã hiểu Auditor không query/write và Member không truy cập **_internal**/system endpoints.
- [ ] Token secret được lưu an toàn, có expiry/rotation/revocation.
- [ ] Không ghi token vào URL, source code hoặc log.
- [ ] Đã kiểm tra metadata và query bằng đúng credential của ứng dụng thực tế.

## 14. Bài tập tự kiểm tra

### Bài A — Catalog và database

Trong query SQL InfluxDB 3, **public** và **telemetry** có cùng vai trò không?

**Đáp án:** Không. **telemetry** là database được chọn cho query; **public** là catalog SQL mặc định mà query engine có thể hiển thị trong metadata.

### Bài B — Schema iox

Table **env_sensor** xuất hiện với **table_schema = 'iox'**. Điều đó cho biết gì?

**Đáp án:** Đây là table dữ liệu do người dùng tạo trong database đang truy vấn. Nó không cho biết token nào được quyền đọc table.

### Bài C — Metadata và data permission

Một token có **describe** nhưng không có **read**. Token có thể xem schema rồi query nhiệt độ không?

**Đáp án:** Có thể xem metadata/schema theo permission được cấp, nhưng không có quyền đọc point data. Muốn query nhiệt độ cần **read**.

### Bài D — Core hay Enterprise

Có thể dùng **influxdb3 create token --permission "db:telemetry:read"** như một tính năng chung cho Core và Enterprise không?

**Đáp án:** Không. Resource token fine-grained được tài liệu hóa cho Enterprise/Cloud; không mặc định áp dụng lệnh này cho Core.

### Bài E — Explicit schema

Một database Enterprise ở explicit mode nhận write có column chưa khai báo. Vì sao write bị từ chối?

**Đáp án:** Schema enforcement từ chối table/column chưa được khai báo. Đây là lỗi hợp đồng schema; permission write và schema declaration là hai điều kiện độc lập.

### Bài F — RBAC Auditor

Auditor có thể xem database/schema nhưng không query point. Có mâu thuẫn không?

**Đáp án:** Không. Quyền mô tả database và quyền đọc dữ liệu là hai action khác nhau. Auditor được cấp khả năng kiểm kê nhưng không được query/write dữ liệu.

### Bài G — Token scope

Member Enterprise có quyền tạo resource token. Vì sao cần kiểm soát quyền này?

**Đáp án:** Tài liệu RBAC nêu token do user có quyền tạo có thể được cấp database scope rộng hơn role database scope của user. Chỉ cấp quyền tạo token cho người đáng tin cậy.

## 15. Kết luận

Trong InfluxDB 3, database chứa table; catalog và schema cung cấp namespace để SQL query engine mô tả các table, column và system metadata. **iox** chứa dữ liệu người dùng, **system** chứa metadata vận hành và **information_schema** mô tả cấu trúc SQL. Các metadata này giúp ứng dụng khám phá schema nhưng không tự cấp quyền đọc hoặc ghi.

Quyền truy cập được quyết định bởi authentication và authorization. Core dùng token và admin-token workflow; Enterprise bổ sung resource token có scope database/system và RBAC đa người dùng từ 3.12 khi được bật. Enterprise còn hỗ trợ explicit schema để kiểm tra hợp đồng ingest; Core dùng implicit schema. Khi thiết kế hệ thống, hãy tách quyền read, write và describe, giới hạn scope theo workload, giữ token secret an toàn và kiểm tra riêng cả permission lẫn schema mode. Làm rõ ranh giới này giúp Telegraf, dashboard, analyst và operator chỉ truy cập đúng dữ liệu và thao tác mà họ cần.

### Tài liệu chính thức

- [InfluxDB 3 Core — Information schema](https://docs.influxdata.com/influxdb3/core/reference/sql/information-schema/).
- [InfluxDB 3 Core — Query system data](https://docs.influxdata.com/influxdb3/core/admin/query-system-data/).
- [InfluxDB 3 Core — Authentication and authorization](https://docs.influxdata.com/influxdb3/core/reference/internals/authentication/).
- [InfluxDB 3 Core — Manage tokens](https://docs.influxdata.com/influxdb3/core/admin/tokens/).
- [InfluxDB 3 Core — Create a database](https://docs.influxdata.com/influxdb3/core/admin/databases/create/).
- [InfluxDB 3 Enterprise — Create resource tokens](https://docs.influxdata.com/influxdb3/enterprise/admin/tokens/resource/create/).
- [InfluxDB 3 Enterprise — Role-based access control](https://docs.influxdata.com/influxdb3/enterprise/reference/internals/rbac/).
- [InfluxDB 3 Enterprise — Manage users and authentication](https://docs.influxdata.com/influxdb3/enterprise/admin/security/manage-users/).
- [InfluxDB 3 Enterprise — Enforce a schema](https://docs.influxdata.com/influxdb3/enterprise/admin/databases/enforce-schema/).
