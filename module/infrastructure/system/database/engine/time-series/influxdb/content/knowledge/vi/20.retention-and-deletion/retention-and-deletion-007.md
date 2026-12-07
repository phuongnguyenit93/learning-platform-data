# Xóa database, table và khả năng xóa từng phần trong InfluxDB 3 theo sản phẩm

> **Chương:** Lưu giữ và xóa  
> **Phạm vi:** Các thao tác xóa trong InfluxDB 3 Core, Enterprise và Cloud: xóa database, xóa table/measurement, xóa toàn bộ dữ liệu nhưng giữ schema và tài nguyên, và xóa row theo time range/tag predicate. Bài phân biệt CLI, HTTP API, soft delete/hard delete, quyền cần có và khác biệt theo sản phẩm.
>
> **Kết quả cần đạt:** Chọn đúng cấp độ xóa theo mục đích; biết thao tác nào có trong Core, Enterprise hoặc Cloud; viết được lệnh CLI/API có phạm vi rõ ràng; hiểu row deletion bất đồng bộ trong Enterprise; và kiểm chứng kết quả trước khi coi dữ liệu đã được xóa.

## 1. Phân biệt bốn cấp độ xóa

Trong InfluxDB 3, “xóa dữ liệu” có thể chỉ một trong nhiều thao tác. Chọn sai cấp độ có thể làm mất schema, token, trigger hoặc cache trong khi mục tiêu chỉ là xóa một phần dữ liệu.

| Cấp độ | Đối tượng bị xóa | Schema và tài nguyên | Ví dụ mục đích |
| --- | --- | --- | --- |
| Xóa database | Toàn bộ database và dữ liệu trong đó | Database không còn hoạt động; tài nguyên gắn với database bị xóa theo thao tác | Ngừng hẳn một môi trường telemetry |
| Xóa table | Một table/measurement và dữ liệu của table | Table bị đưa khỏi phạm vi query; có thể hard-delete sau đó | Loại bỏ measurement cũ hoặc tạo nhầm |
| Xóa data-only | Dữ liệu trong database hoặc table | Giữ schema và một số tài nguyên liên quan | Làm sạch dữ liệu để ingest lại cùng cấu trúc |
| Xóa row theo điều kiện | Các row thỏa time range và tag predicate | Giữ database/table và các row ngoài điều kiện | Xóa dữ liệu sai của một thiết bị trong một khoảng |

Trong InfluxDB 3, table và measurement là hai cách gọi cùng một đối tượng dữ liệu. Các thao tác quản trị database/table được thực hiện qua lệnh CLI hoặc HTTP API; không giả định câu lệnh SQL DELETE FROM hay DROP TABLE của hệ quản trị quan hệ là cách xóa được hỗ trợ cho mọi sản phẩm InfluxDB 3.

~~~mermaid
flowchart TD
    A["Xác định phạm vi cần xóa"] --> B{"Toàn database?"}
    B -->|"Có"| C["Delete database"]
    B -->|"Không"| D{"Toàn table?"}
    D -->|"Có"| E["Delete table"]
    D -->|"Không"| F{"Giữ schema, xóa toàn bộ data?"}
    F -->|"Có"| G["Data-only delete"]
    F -->|"Không"| H{"Có time range và tag predicate?"}
    H -->|"Có"| I["Row-level delete - Enterprise"]
    H -->|"Không"| J["Thu hẹp yêu cầu và xác minh phạm vi"]
~~~

Trước khi thực hiện, xác định rõ:
- Đối tượng: database nào, table nào, hay row thuộc điều kiện nào.
- Phạm vi thời gian: UTC start/end, inclusive hay exclusive.
- Tài nguyên cần giữ: schema, tokens, triggers, LVC/DVC.
- Cơ chế hoàn tất: soft delete, hard delete hoặc row deletion bất đồng bộ.
- Sản phẩm và phiên bản: Core, Enterprise hay Cloud; storage engine đang dùng.

---

## 2. Ma trận khả năng theo sản phẩm InfluxDB 3

Tài liệu InfluxData tách các thao tác xóa resource, data-only và row-level. Không lấy khả năng của Enterprise áp dụng mặc định cho Core hoặc Cloud.

| Khả năng | InfluxDB 3 Core | InfluxDB 3 Enterprise | InfluxDB 3 Cloud |
| --- | --- | --- | --- |
| Xóa database | Có, CLI/API/Explorer | Có, CLI/API/Explorer | Có, CLI/API |
| Xóa table | Có, CLI/API | Có, CLI/API | Có, CLI/API |
| Soft delete và hard delete | Có | Có | Có |
| Xóa data-only ở database/table | Core API reference có query params nhưng CLI guide không công bố; xác nhận theo build | Có, CLI/API | Có, CLI |
| Xóa row theo time range và tag predicate | Không có workflow row-delete trong tài liệu Core | Có, yêu cầu upgraded storage engine | Không suy ra từ tài liệu Enterprise; kiểm tra đúng dịch vụ/plan |
| Theo dõi row-delete request | Không có workflow row-delete trong Core | Có, system.row_deletes và API trạng thái | Không áp dụng nếu dịch vụ không cung cấp row deletion |

### 2.1. Core

Core hỗ trợ xóa database và table qua CLI hoặc HTTP API. Mặc định là soft delete; có thể yêu cầu hard delete ngay hoặc lên lịch.

Tài liệu CLI Core liệt kê tùy chọn hard-delete cho database/table nhưng không liệt kê các cờ data-only. Release notes giới thiệu data-only deletion như tính năng Enterprise. Trong khi đó, API reference Core hiện mô tả query parameters data_only và remove_tables. Vì tài liệu sản phẩm và CLI chưa thể hiện nhất quán, không dựa vào các tham số này trên Core nếu chưa xác nhận hợp đồng API của đúng phiên bản server đang chạy.

Core không có workflow influxdb3 delete rows trong tài liệu sản phẩm. Nếu cần xóa một tập row theo tag/time predicate, không giả định có thể thay bằng SQL DELETE.

### 2.2. Enterprise

Enterprise hỗ trợ:
- Xóa database/table.
- Xóa data-only và giữ schema/tài nguyên.
- Xóa row theo time range và tag predicate.
- Theo dõi và hủy một row-delete request đang chờ trước khi compactor áp dụng.

Row-level deletion yêu cầu upgraded storage engine. Với cluster Enterprise mới trên 3.11+, engine nâng cấp là mặc định. Cluster khởi tạo trên 3.10 hoặc cũ hơn phải thực hiện storage engine upgrade trước khi dùng row deletion.

### 2.3. Cloud

Tài liệu CLI Cloud có các thao tác xóa database/table, soft/hard delete và data-only (các cờ data-only và remove-tables). Tính năng row-level deletion được tài liệu hóa rõ trong sản phẩm Enterprise; không suy ra Cloud có cùng workflow chỉ vì dùng chung tên lệnh influxdb3. Kiểm tra tài liệu, API contract và quyền của đúng dịch vụ Cloud/plan trước khi thiết kế quy trình xóa row.

---

## 3. Soft delete và hard delete

### 3.1. Soft delete

Soft delete đưa database hoặc table vào trạng thái đã lên lịch xóa và làm đối tượng không còn khả dụng cho truy vấn thông thường. Đây là hành vi mặc định khi không chỉ định thời điểm hard delete.

Đối với database, API list có tham số show_deleted=true để đưa các database soft-deleted vào kết quả. Mặc định danh sách chỉ trả database đang hoạt động.

Đối với table, soft delete đổi tên table thành dạng:

~~~text
<TABLE_NAME>-<DELETED_AT_TIMESTAMP>
~~~

Table đã đổi tên vẫn có thể xuất hiện trong SHOW TABLES và information_schema.tables cho đến khi hard delete hoàn tất. Khi đếm table hoặc rà soát catalog, phải nhận diện các tên có hậu tố timestamp xóa để không nhầm chúng với table đang hoạt động.

Gọi delete lần nữa với table đã bị xóa có thể trả 409 Conflict. Tài liệu API cho biết không có endpoint riêng để xóa ngay entry đã đổi tên; dùng hard deletion theo lịch hoặc hard_delete_at=now.

Soft delete không thay thế backup. Trước khi hard delete, hãy xác minh dữ liệu, token, ứng dụng và các phụ thuộc. Không dựa vào việc database/table còn xuất hiện trong danh sách show_deleted như một bảo đảm rằng có thể khôi phục bằng một lệnh restore.

### 3.2. Hard delete

Hard delete xóa vĩnh viễn dữ liệu và resource đã chọn. Sau khi hard delete hoàn tất, dữ liệu không thể truy hồi bằng thao tác undelete thông thường.

Các giá trị hard_delete_at được tài liệu API mô tả:

| Giá trị | Ý nghĩa |
| --- | --- |
| never | Chỉ soft delete; không lên lịch hard delete |
| now | Hard delete ngay |
| default | Dùng thời điểm hard-delete mặc định của hệ thống |
| ISO 8601 timestamp | Lên lịch hard delete tại thời điểm cụ thể |

Ví dụ timestamp phải có múi giờ rõ ràng, thường dùng UTC với hậu tố Z.

Không dùng hard-delete now cho lần chạy thử. Hãy xác minh tên resource và phạm vi trước; dùng soft delete hoặc thời điểm hard delete trong tương lai nếu quy trình cần khoảng kiểm tra.

### 3.3. Xóa database bằng CLI

Cú pháp cơ bản:

~~~bash
influxdb3 delete database telemetry_archive
~~~

CLI yêu cầu xác nhận. Có thể truyền token qua option hoặc biến môi trường theo cấu hình client.

Hard delete ngay:

~~~bash
influxdb3 delete database \
  --hard-delete now \
  telemetry_archive
~~~

Lên lịch hard delete:

~~~bash
influxdb3 delete database \
  --hard-delete "2026-12-31T23:59:59Z" \
  telemetry_archive
~~~

Mặc định lệnh không chỉ định hard-delete thực hiện soft delete. Core và Enterprise đều có tài liệu CLI cho hard-delete với các lựa chọn never, now, default hoặc timestamp.

### 3.4. Xóa database bằng HTTP API

Gửi DELETE đến /api/v3/configure/database:

~~~bash
curl --request DELETE \
  "http://localhost:8181/api/v3/configure/database?db=telemetry_archive" \
  --header "Authorization: Bearer <ADMIN_TOKEN>"
~~~

Lên lịch hard delete:

~~~bash
curl --request DELETE \
  "http://localhost:8181/api/v3/configure/database?db=telemetry_archive&hard_delete_at=2026-12-31T23:59:59Z" \
  --header "Authorization: Bearer <ADMIN_TOKEN>"
~~~

API nhận:
- db: tên database.
- hard_delete_at: tùy chọn, dùng timestamp ISO 8601 hoặc giá trị đặc biệt được hỗ trợ.

API trả HTTP 200 khi thao tác thành công. Thành công ở API chỉ xác nhận yêu cầu được chấp nhận; vẫn cần kiểm tra danh sách database và trạng thái soft/hard delete phù hợp.

### 3.5. Kiểm tra database đã soft delete

API list database hỗ trợ show_deleted=true:

~~~bash
curl --get \
  "http://localhost:8181/api/v3/configure/database" \
  --data-urlencode "format=json" \
  --data-urlencode "show_deleted=true" \
  --header "Authorization: Bearer <ADMIN_TOKEN>"
~~~

Đối chiếu danh sách database đang hoạt động với danh sách có cả database đã xóa. Không đưa database soft-deleted trở lại luồng ingest chỉ vì tên cũ vẫn xuất hiện trong kết quả quản trị.

---

## 4. Xóa table/measurement

### 4.1. Xóa table bằng CLI

Table trong InfluxDB 3 tương đương measurement. Cú pháp:

~~~bash
influxdb3 delete table \
  --database telemetry_hot \
  --token <ADMIN_TOKEN> \
  http_requests
~~~

Hard delete ngay:

~~~bash
influxdb3 delete table \
  --database telemetry_hot \
  --token <ADMIN_TOKEN> \
  --hard-delete now \
  http_requests
~~~

Lên lịch hard delete:

~~~bash
influxdb3 delete table \
  --database telemetry_hot \
  --token <ADMIN_TOKEN> \
  --hard-delete "2026-12-31T23:59:59Z" \
  http_requests
~~~

Tên database và table phải được chỉ định chính xác. Một table cùng tên trong database khác là resource khác.

### 4.2. Xóa table bằng HTTP API

Soft delete:

~~~bash
curl --request DELETE \
  "http://localhost:8181/api/v3/configure/table?db=telemetry_hot&table=http_requests" \
  --header "Authorization: Bearer <ADMIN_TOKEN>"
~~~

Hard delete ngay:

~~~bash
curl --request DELETE \
  "http://localhost:8181/api/v3/configure/table?db=telemetry_hot&table=http_requests&hard_delete_at=now" \
  --header "Authorization: Bearer <ADMIN_TOKEN>"
~~~

Hard delete theo lịch:

~~~bash
curl --request DELETE \
  "http://localhost:8181/api/v3/configure/table?db=telemetry_hot&table=http_requests&hard_delete_at=2026-12-31T23:59:59Z" \
  --header "Authorization: Bearer <ADMIN_TOKEN>"
~~~

API trả HTTP 200 khi yêu cầu xóa thành công; trả 404 nếu không tìm thấy table và 409 nếu table đã ở trạng thái deleted theo tài liệu API hiện hành.

### 4.3. Xác minh table đã xóa

Trước khi xóa, có thể liệt kê table:

~~~sql
SHOW TABLES;
~~~

Sau soft delete:
- Table gốc không còn được dùng như table đang hoạt động.
- Entry đã đổi tên với hậu tố timestamp có thể còn trong SHOW TABLES và information_schema.tables.
- Sau hard delete, entry đã đổi tên mới được loại bỏ hoàn toàn.

Không chỉ kiểm tra tên table cũ. Khi rà catalog, tìm cả các entry có hậu tố deleted timestamp.

---

## 5. Data-only deletion: xóa dữ liệu nhưng giữ cấu trúc

Data-only phù hợp khi muốn làm sạch dữ liệu và ingest lại vào cùng schema. Đây là thao tác khác với xóa resource.

### 5.1. Xóa dữ liệu trong một table

Trong Enterprise và Cloud, CLI hỗ trợ:

~~~bash
influxdb3 delete table \
  --database telemetry_hot \
  --token <ADMIN_TOKEN> \
  --data-only \
  sensor_temperature
~~~

Thao tác này xóa dữ liệu trong table nhưng giữ:
- Table schema.
- Định nghĩa cột và kiểu dữ liệu.
- Last Value Cache (LVC) và Distinct Value Cache (DVC) gắn với table.

HTTP API dùng data_only=true:

~~~bash
curl --request DELETE \
  "http://localhost:8181/api/v3/configure/table?db=telemetry_hot&table=sensor_temperature&data_only=true" \
  --header "Authorization: Bearer <ADMIN_TOKEN>"
~~~

Sau khi làm sạch, table vẫn có schema để nhận dữ liệu mới. Các cache liên quan được giữ theo tài liệu sản phẩm; kiểm tra kết quả query/cache theo đúng release sau khi ingest lại.

### 5.2. Xóa dữ liệu toàn database nhưng giữ schema và tài nguyên

Enterprise và Cloud hỗ trợ:

~~~bash
influxdb3 delete database \
  --data-only \
  telemetry_hot
~~~

Các thành phần được giữ theo tài liệu Enterprise/Cloud:
- Database schema, gồm table và column definitions.
- Database-scoped authentication tokens.
- Processing engine configurations và triggers.
- LVC và DVC.

HTTP API:

~~~bash
curl --request DELETE \
  "http://localhost:8181/api/v3/configure/database?db=telemetry_hot&data_only=true" \
  --header "Authorization: Bearer <ADMIN_TOKEN>"
~~~

### 5.3. Xóa dữ liệu và table schema, nhưng giữ resource cấp database

Nếu muốn xóa toàn bộ dữ liệu và table schema nhưng giữ token, trigger và processing engine configuration cấp database, dùng thêm remove-tables:

~~~bash
influxdb3 delete database \
  --data-only \
  --remove-tables \
  telemetry_hot
~~~

HTTP API:

~~~bash
curl --request DELETE \
  "http://localhost:8181/api/v3/configure/database?db=telemetry_hot&data_only=true&remove_tables=true" \
  --header "Authorization: Bearer <ADMIN_TOKEN>"
~~~

Kết quả theo tài liệu Enterprise:
- Bị xóa: toàn bộ data, table schemas và table-level caches.
- Được giữ: authentication tokens, processing engine triggers và configurations cấp database.

Đây là thao tác mạnh hơn data-only thông thường vì schema table cũng bị loại bỏ. Khi ghi dữ liệu sau đó, cần tạo lại table/column hoặc để schema mode phù hợp tạo lại theo cơ chế sản phẩm.

### 5.4. Giới hạn tài liệu của Core

Tài liệu CLI Core hiện mô tả xóa database/table và soft/hard delete, nhưng không liệt kê các cờ data-only/remove-tables. Core API reference hiện có các tham số query cùng tên, trong khi release notes giới thiệu data-only deletion như tính năng Enterprise. Vì vậy:
- Với Core, không sao chép lệnh data-only của Enterprise/Cloud rồi giả định được hỗ trợ.
- Kiểm tra CLI --help-all, API contract và phiên bản server đang chạy.
- Nếu Core build không xác nhận rõ khả năng này, dùng thao tác delete database/table đã được tài liệu Core hỗ trợ hoặc chuyển sang sản phẩm có data-only workflow được công bố.

---

## 6. Xóa row theo điều kiện trong InfluxDB 3 Enterprise

### 6.1. Điều kiện sản phẩm và storage engine

Row-level deletion là tính năng InfluxDB 3 Enterprise, không phải workflow chung của mọi InfluxDB 3.

Yêu cầu:
- Enterprise có upgraded storage engine.
- Cluster mới trên Enterprise 3.11+ mặc định dùng storage engine này.
- Cluster khởi tạo từ 3.10 hoặc cũ hơn cần thực hiện storage engine upgrade trước khi dùng row deletion.
- Row deletion không được tài liệu hóa như tính năng của Core.

Đừng nhầm row deletion với xóa table hoặc data-only. Row deletion chỉ nhắm tới các row phù hợp trong một khoảng thời gian và predicate tag.

### 6.2. Phạm vi thời gian bắt buộc

Mỗi row-delete request phải có một time scope rõ ràng:
- `--min-time`: đầu khoảng, được bao gồm.
- `--max-time`: cuối khoảng, bị loại trừ.
- `--all-time`: áp dụng trên toàn bộ thời gian.

Khoảng thông thường là nửa mở [min-time, max-time). Ví dụ từ đầu ngày 6 đến đầu ngày 7 UTC:

~~~text
--min-time = 2026-12-06T00:00:00Z
--max-time = 2026-12-07T00:00:00Z
~~~

Điểm đúng 2026-12-06T00:00:00Z được tính; điểm đúng 2026-12-07T00:00:00Z bị loại. Cách này giúp các yêu cầu xóa liên tiếp không chồng lấn tại ranh giới.

### 6.3. Predicate chỉ hỗ trợ điều kiện tag giới hạn

Row deletion cho phép predicate trên tag:
- So sánh tag với string literal, ví dụ region = "us-west".
- Kết hợp nhiều điều kiện bằng AND.

Không hỗ trợ:
- OR, NOT, IN.
- Điều kiện trên field.
- Predicate tùy ý như một biểu thức SQL WHERE tổng quát.

Ví dụ predicate phù hợp:

~~~text
region = "ap-southeast" AND host = "edge-01"
~~~

Predicate này chọn các row có cả hai tag khớp giá trị. Không dùng field temperature_c > 80 làm điều kiện row-delete; tài liệu chỉ hỗ trợ tag equality.

### 6.4. Ví dụ CLI xóa row theo thời gian và tag

Ví dụ cấu trúc lệnh:

~~~bash
influxdb3 delete rows \
  --database telemetry_hot \
  --min-time "2026-12-06T00:00:00Z" \
  --max-time "2026-12-07T00:00:00Z" \
  --predicate 'region = "ap-southeast" AND host = "edge-01"'
~~~

Đây là lệnh Enterprise. Trước khi chạy, kiểm tra influxdb3 delete rows --help của đúng release để xác nhận các option và cú pháp predicate đang được binary hỗ trợ. Dùng token có quyền delete đối với database đích.

Không dùng `--all-time` nếu yêu cầu thực tế chỉ là một giai đoạn. Với dữ liệu có nhiều năm, `--all-time` có thể chọn phạm vi lớn hơn nhiều so với dự định.

### 6.5. Quyền xóa row

Xóa row trong database yêu cầu token permission:

~~~text
db:<DATABASE_NAME>:delete
~~~

Ví dụ với database telemetry_hot:

~~~text
db:telemetry_hot:delete
~~~

Đối với database _internal, tài liệu yêu cầu admin token. Quyền read/write thông thường không thay thế quyền delete.

---

## 7. Row deletion là bất đồng bộ

### 7.1. Vì sao lệnh trả về chưa có nghĩa row đã biến mất?

Khi chạy influxdb3 delete rows, Enterprise:
1. Ghi nhận delete request.
2. Persist request vào object storage.
3. Chờ compactor xử lý khi rewrite các run sets bị ảnh hưởng.
4. Áp dụng điều kiện xóa trong quá trình compaction.

Do đó, row vẫn có thể query được sau khi lệnh trả về. Theo mặc định, delete có thể chưa được áp dụng trong tối đa 24 giờ; tham số server row-delete-min-age điều chỉnh khoảng chờ này.

Không viết automation theo giả định CLI exit code 0 thì query lập tức không còn row. Cần theo dõi trạng thái request và kiểm tra dữ liệu sau khi compactor xử lý.

### 7.2. Hủy một yêu cầu còn chờ

Dùng lệnh:

~~~bash
influxdb3 cancel row-delete <DELETE_REQUEST_ID>
~~~

Chỉ có thể hủy request đang chờ trước khi compactor áp dụng. Khi delete đã được compactor xử lý, không coi cancel là thao tác khôi phục dữ liệu.

Enterprise cho phép tối đa 1.000 pending row-delete requests trên toàn cluster. Nếu số request chờ tăng, cần kiểm tra compactor, lịch rewrite và tốc độ gửi yêu cầu trước khi tiếp tục tạo thêm.

### 7.3. Theo dõi trạng thái

Có thể truy vấn system table:

~~~sql
SELECT *
FROM system.row_deletes;
~~~

Enterprise cũng phát các metric compactor có tiền tố influxdb3_compactor_row_delete_ để quan sát hoạt động row deletion.

Có một trường hợp đã được tài liệu ghi nhận: query system.row_deletes sau lệnh all-time không có tag predicate có thể trả HTTP 500. Khi gặp trường hợp này, dùng API:

~~~http
GET /api/v3/row_delete_requests
Authorization: Bearer <ADMIN_TOKEN>
~~~

Đừng coi lỗi khi đọc system table là bằng chứng delete request chưa được tạo; kiểm tra API trạng thái và dữ liệu thực tế.

### 7.4. Ghost rows và kiểm chứng sau compaction

Tài liệu Enterprise ghi nhận trường hợp row nằm trong un-compacted ingest tail vẫn còn hiển thị sau khi delete request báo completed.

Nếu gặp:
1. Xác nhận request đã hoàn tất.
2. Kiểm tra dữ liệu còn sót có thuộc ingest tail chưa compaction hay không.
3. Chờ dữ liệu liên quan được compact.
4. Gửi lại delete request đúng time range/tag predicate nếu cần.
5. Query lại và đối chiếu row count.

Không xóa rộng hơn predicate chỉ để che một lỗi xác minh. Giữ lại delete request ID, thời gian chạy, điều kiện và số row trước/sau để phục vụ audit.

### 7.5. Lưu ý backup và restore

Tài liệu release notes Enterprise hiện ghi nhận backup beta chưa thu thập row-delete state files trong object storage; vì vậy row-delete requests có thể còn tồn tại sau restore.

Nếu đang dùng backup/restore beta:
- Đưa trạng thái row deletion vào checklist phục hồi.
- Sau restore, kiểm tra request và kết quả dữ liệu.
- Không giả định restore sẽ xóa hoặc quên pending row-delete state.
- Đối chiếu release notes của đúng phiên bản trước khi triển khai quy trình tuân thủ.

---

## 8. Quy trình an toàn trước khi xóa

Xóa dữ liệu là thao tác quản trị có thể không khôi phục được. Trước khi gọi CLI/API, thực hiện quy trình sau.

### Bước 1 — Xác nhận đúng sản phẩm và phiên bản

Ghi nhận:
- Core, Enterprise hay Cloud.
- Phiên bản server và phiên bản CLI.
- Storage engine hiện tại nếu dùng Enterprise row deletion.
- API/CLI options được đúng binary hỗ trợ.

Không lấy lệnh Enterprise để chạy trên Core. Không giả định Cloud hỗ trợ mọi option chỉ vì cùng dùng influxdb3.

### Bước 2 — Xác định đối tượng chính xác

Với database, liệt kê database và xác nhận tên đầy đủ. Với table, chạy:

~~~sql
SHOW TABLES;
~~~

Đối chiếu database, table và tên đã soft-delete. Không chỉ dựa vào tên dashboard hoặc tên hiển thị trong ứng dụng.

### Bước 3 — Xác minh phạm vi trước khi xóa row

Chạy SELECT với cùng time range và tag predicate trước khi gửi delete request. Ví dụ:

~~~sql
SELECT
    time,
    host,
    region,
    temperature_c
FROM sensor_temperature
WHERE
    time >= TIMESTAMP '2026-12-06T00:00:00Z'
    AND time < TIMESTAMP '2026-12-07T00:00:00Z'
    AND region = 'ap-southeast'
    AND host = 'edge-01';
~~~

Đối chiếu:
- Số row dự kiến.
- Khoảng timestamp nhỏ nhất/lớn nhất.
- Tag value.
- Database và table.
- Múi giờ của timestamp.

Query kiểm tra chỉ là bước xác nhận; predicate row-delete vẫn bị giới hạn theo quy tắc tag equality của Enterprise.

### Bước 4 — Chọn mức xóa nhỏ nhất đủ đáp ứng yêu cầu

- Chỉ bỏ một phần row: Enterprise row deletion.
- Xóa sạch dữ liệu một table nhưng giữ schema: data-only table.
- Xóa dữ liệu nhiều table nhưng giữ schema và database resources: data-only database.
- Xóa table và schema: delete table.
- Ngừng toàn bộ database: delete database.

### Bước 5 — Kiểm tra backup và phụ thuộc

Trước khi hard delete hoặc data-only:
- Kiểm tra backup gần nhất và khả năng restore.
- Kiểm tra Telegraf, ứng dụng ghi, dashboard, task và trigger đang dùng database/table.
- Dừng hoặc chuyển writer nếu không muốn table/database bị tạo hoặc nhận dữ liệu lại.
- Ghi lại token, trigger, cache và schema nào cần tạo lại.
- Xác nhận retention, nghĩa vụ lưu trữ và yêu cầu audit.

### Bước 6 — Thực hiện và xác minh

Sau thao tác:
- Kiểm tra HTTP response/CLI exit status.
- Liệt kê lại database/table.
- Với soft delete, kiểm tra trạng thái deleted và tên table đã đổi.
- Với data-only, kiểm tra schema/tài nguyên còn tồn tại và query dữ liệu không còn.
- Với row deletion, theo dõi request đến khi compactor xử lý rồi chạy lại SELECT.
- Lưu audit log gồm operator, thời điểm, sản phẩm/version, database, table, time bounds và predicate.

---

## 9. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| 401 Unauthorized | Token thiếu quyền hoặc sai token | Kiểm tra admin token hoặc quyền db:<db>:delete |
| 404 Database/Table not found | Sai tên hoặc resource không thuộc database đó | Liệt kê lại database/table và kiểm tra chính tả |
| 409 Conflict khi xóa table | Table đã soft-deleted | Kiểm tra entry có hậu tố deleted timestamp; dùng hard delete theo tài liệu nếu cần |
| Core không nhận --data-only | CLI Core không công bố option này | Đối chiếu Core CLI/API contract của đúng release; không dùng lệnh Enterprise |
| Row delete không làm row biến mất ngay | Request bất đồng bộ, compactor chưa rewrite | Theo dõi system.row_deletes hoặc API trạng thái |
| Predicate bị từ chối | Dùng field, OR, NOT hoặc IN | Chỉ dùng tag equality và nối bằng AND |
| Row vẫn còn sau trạng thái completed | Có thể thuộc un-compacted ingest tail | Chờ compaction, gửi lại delete có cùng phạm vi và xác minh |
| Không xem được trạng thái trong system.row_deletes | Trường hợp all-time không predicate có thể gặp HTTP 500 | Dùng GET /api/v3/row_delete_requests |
| Data-only xóa nhiều hơn dự kiến | Nhầm data-only với row predicate | Data-only xóa toàn bộ data trong phạm vi database/table; dùng row delete nếu cần lọc |
| Dữ liệu xuất hiện lại sau khi xóa | Writer/Telegraf tiếp tục gửi dữ liệu | Kiểm tra và chuyển writer trước khi xóa |
| Restore nhưng delete request còn ảnh hưởng | Backup beta có thể không capture row-delete state | Kiểm tra request state sau restore và đối chiếu release notes |

---

## 10. Ví dụ chọn thao tác theo tình huống

### Tình huống A — Loại bỏ một measurement cũ

Measurement legacy_sensor không còn được ghi và không cần giữ schema.

Chọn delete table:

~~~bash
influxdb3 delete table \
  --database factory \
  --token <ADMIN_TOKEN> \
  legacy_sensor
~~~

Dùng soft delete trước nếu cần thời gian kiểm tra; lên lịch hoặc thực hiện hard delete sau khi xác nhận không còn dependency.

### Tình huống B — Làm sạch table để chạy lại thử nghiệm

Table sensor_temperature_test cần giữ schema và cache để ghi lại dữ liệu thử nghiệm.

Trên Enterprise/Cloud:

~~~bash
influxdb3 delete table \
  --database factory_test \
  --token <ADMIN_TOKEN> \
  --data-only \
  sensor_temperature_test
~~~

Không dùng lệnh này trên Core nếu CLI/API của bản Core đang chạy không xác nhận hỗ trợ data-only.

### Tình huống C — Làm sạch database nhưng giữ token và trigger

Trên Enterprise/Cloud:

~~~bash
influxdb3 delete database \
  --data-only \
  factory_staging
~~~

Nếu muốn xóa luôn table schema và table-level caches nhưng giữ token/trigger cấp database:

~~~bash
influxdb3 delete database \
  --data-only \
  --remove-tables \
  factory_staging
~~~

### Tình huống D — Xóa dữ liệu sai của một host trong một ngày

Trên Enterprise với upgraded storage engine, dùng row deletion theo time range và tag predicate. Chỉ chọn tag đã xác minh; không dùng field làm predicate.

~~~bash
influxdb3 delete rows \
  --database factory \
  --min-time "2026-12-06T00:00:00Z" \
  --max-time "2026-12-07T00:00:00Z" \
  --predicate 'host = "edge-01" AND region = "ap-southeast"'
~~~

Sau khi request được tạo, theo dõi compactor và query lại. Không coi kết quả CLI ban đầu là xác nhận row đã biến mất.

### Tình huống E — Ngừng hẳn database không còn sử dụng

Trước hết dừng writer và xác nhận backup. Sau đó soft delete:

~~~bash
influxdb3 delete database factory_legacy
~~~

Nếu chính sách yêu cầu xóa vĩnh viễn ngay và đã có phê duyệt, dùng hard delete:

~~~bash
influxdb3 delete database \
  --hard-delete now \
  factory_legacy
~~~

Hard delete không phải cách dọn dữ liệu định kỳ; chỉ dùng khi đã xác định chính xác database và hoàn tất bước xác minh.

---

## 11. Checklist production và audit

### Sản phẩm và quyền

- [ ] Đã xác nhận Core, Enterprise hay Cloud.
- [ ] Đã xác nhận phiên bản CLI/server và storage engine.
- [ ] Token có đúng quyền delete.
- [ ] Row deletion chỉ được dùng trên Enterprise với upgraded storage engine.
- [ ] Không sao chép option data-only giữa các sản phẩm khi chưa xác nhận hỗ trợ.

### Phạm vi xóa

- [ ] Đúng database và table.
- [ ] Đã xác định cần xóa resource, data-only hay row.
- [ ] Time range có múi giờ rõ ràng.
- [ ] Min time inclusive, max time exclusive.
- [ ] Predicate chỉ dùng tag equality và AND nếu row deletion.
- [ ] Đã chạy SELECT để kiểm tra tập row mục tiêu.

### Khả năng khôi phục và trạng thái

- [ ] Đã kiểm tra backup và khả năng restore.
- [ ] Đã xác định tài nguyên schema/cache/token/trigger cần giữ.
- [ ] Đã hiểu soft delete và hard delete.
- [ ] Không dùng hard delete now cho lần thử.
- [ ] Đã ghi lại request ID và theo dõi row deletion bất đồng bộ.
- [ ] Đã kiểm tra dữ liệu sau compaction, không chỉ dựa vào trạng thái request.
- [ ] Đã kiểm tra writer có tiếp tục gửi dữ liệu sau khi xóa không.

**Ghi nhớ:** Xóa database/table loại bỏ resource; data-only giữ cấu trúc để dùng lại; row deletion chỉ xóa các row phù hợp điều kiện. Core, Enterprise và Cloud có ma trận tính năng khác nhau. Đặc biệt, row-level deletion là workflow Enterprise cần upgraded storage engine và hoàn tất qua compactor. Luôn xác minh đúng sản phẩm, phạm vi, quyền và trạng thái sau xóa.

## Tài liệu tham khảo chính thức

1. [InfluxDB 3 Core — Delete a database](https://docs.influxdata.com/influxdb3/core/admin/databases/delete/) — xóa database qua CLI, HTTP API và Explorer.
2. [InfluxDB 3 Core — Delete a table](https://docs.influxdata.com/influxdb3/core/admin/tables/delete/) — soft delete, hard delete và xóa table.
3. [InfluxDB 3 Core — Database API](https://docs.influxdata.com/influxdb3/core/api/database/) — show_deleted, data_only, remove_tables và hard_delete_at.
4. [InfluxDB 3 Core — Table API](https://docs.influxdata.com/influxdb3/core/api/table/) — trạng thái table đã xóa, hậu tố deleted timestamp và query parameters.
5. [InfluxDB 3 Enterprise — Delete a database](https://docs.influxdata.com/influxdb3/enterprise/admin/databases/delete/) — data-only database deletion, remove-tables và tài nguyên được giữ.
6. [InfluxDB 3 Enterprise — Delete a table](https://docs.influxdata.com/influxdb3/enterprise/admin/tables/delete/) — data-only table deletion và cache được giữ.
7. [InfluxDB 3 Enterprise — Delete data](https://docs.influxdata.com/influxdb3/enterprise/admin/delete-data/) — row deletion, time bounds, tag predicate, quyền, compactor và theo dõi.
8. [InfluxDB 3 Enterprise — Delete rows CLI](https://docs.influxdata.com/influxdb3/enterprise/reference/cli/influxdb3/delete/rows/) — cú pháp CLI row deletion.
9. [InfluxDB 3 Enterprise — Release notes](https://docs.influxdata.com/influxdb3/enterprise/release-notes/) — storage engine upgrade, row-delete changes và các giới hạn đã biết theo release.
10. [InfluxDB 3 Cloud — Delete database CLI](https://docs.influxdata.com/influxdb3/cloud/reference/cli/influxdb3/delete/database/) — database delete, data-only, remove-tables và hard-delete options.
11. [InfluxDB 3 Cloud — Delete table CLI](https://docs.influxdata.com/influxdb3/cloud/reference/cli/influxdb3/delete/table/) — table delete, data-only và hard-delete options.
12. [InfluxDB 3 Core — Release notes](https://docs.influxdata.com/influxdb3/core/release-notes/) — thay đổi hành vi delete và khác biệt tính năng giữa Core và Enterprise.
