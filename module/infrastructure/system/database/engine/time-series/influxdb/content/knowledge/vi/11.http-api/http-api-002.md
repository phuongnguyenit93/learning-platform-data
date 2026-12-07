# API /write và /query của InfluxDB 1.x

> **Chương:** HTTP API. **Phạm vi:** hai endpoint HTTP gốc của InfluxDB 1.x: **POST `/write`** để ghi Line Protocol và **GET/POST `/query`** để thực thi InfluxQL. Bài tập trung vào cấu trúc request, query parameters, authentication, response, xử lý lỗi và thực hành với database/retention policy. Endpoint tương thích v2, Flux và API InfluxDB 3 không thuộc luồng chính.

Trong InfluxDB 1.x, ứng dụng thường tương tác với server qua HTTP API trên cổng mặc định **8086**. Pipeline ghi gửi Line Protocol đến `/write`; dashboard hoặc ứng dụng đọc gửi InfluxQL đến `/query`. Hai endpoint có cách dùng khác nhau: `/write` nhận dữ liệu đo trong **request body**, còn `/query` nhận câu lệnh InfluxQL qua tham số `q` (trên query string hoặc form body). Nhầm hai kiểu body này là nguyên nhân phổ biến khiến request không thực hiện đúng mục tiêu.

## 1. Kết quả học tập

Sau bài học, bạn có thể:

1. Phân biệt mục đích, HTTP method và request body của `/write` với `/query`.
2. Ghi Line Protocol vào đúng **database** và **retention policy (RP)** bằng `POST /write`.
3. Chọn đúng `precision` cho timestamp đầu vào và hiểu mặc định nanoseconds.
4. Truy vấn dữ liệu bằng InfluxQL qua `GET /query`; dùng `POST /query` cho `SELECT INTO` và lệnh quản trị.
5. Đọc cấu trúc JSON response: `results`, `statement_id`, `series`, `columns`, `values` và lỗi theo statement.
6. Dùng Basic Authentication an toàn hơn query-string credentials; phân biệt API native 1.x với endpoint tương thích v2.
7. Xử lý mã HTTP, kết quả rỗng, truy vấn nhiều statement, chunked response và lỗi database/RP.
8. Tích hợp hai endpoint với ứng dụng hoặc Telegraf theo đúng cách xác thực, timestamp và giới hạn request.

## 2. Hai endpoint và luồng dữ liệu

```mermaid
flowchart LR
    A["Ứng dụng / Telegraf / gateway"] -->|"POST /write\nLine Protocol"| W["InfluxDB 1.x HTTP API"]
    W --> D["Database + Retention Policy"]
    C["Dashboard / client"] -->|"GET hoặc POST /query\nInfluxQL"| Q["InfluxDB 1.x HTTP API"]
    D --> Q
    Q -->|"JSON results / series"| C
```

| Endpoint | Method chính | Đầu vào | Ngôn ngữ/dữ liệu | Mục đích |
|---|---|---|---|---|
| `/write` | **POST** | Query params `db`, `rp`, `precision`; body Line Protocol | Line Protocol | Ghi point |
| `/query` | **GET** | Query params `db`, `q`, tùy chọn `epoch`, `chunked`, `pretty` | **InfluxQL** | Đọc `SELECT`, `SHOW` |
| `/query` | **POST** | Query params hoặc form body có `q`, `db` | **InfluxQL** | `SELECT INTO`, `CREATE`, `ALTER`, `DELETE`, `DROP` và lệnh quản trị |

Địa chỉ local mặc định thường là `http://localhost:8086`. Nếu server được cấu hình TLS, reverse proxy hoặc port khác, dùng đúng URL triển khai. Các ví dụ trong bài chạy trên **InfluxDB OSS 1.x**, database đã được tạo trước.

**Cần nhớ:** endpoint `/query` native 1.x thực thi **InfluxQL**, không nhận Flux. InfluxDB 1.8 có các endpoint tương thích v2 riêng như `/api/v2/query`; chúng không phải `/query` native đang học.

## 3. POST /write: ghi dữ liệu vào database

### 3.1 Cấu trúc request

```http
POST /write?db=<database>&rp=<retention-policy>&precision=<unit> HTTP/1.1
Host: localhost:8086
Content-Type: text/plain
Authorization: Basic <credentials>

<line-protocol-point-1>
<line-protocol-point-2>
...
```

Các thành phần:

| Thành phần | Bắt buộc? | Ý nghĩa |
|---|---|---|
| Method `POST` | Có | Ghi dữ liệu |
| Path `/write` | Có | Native write endpoint của InfluxDB 1.x |
| `db` | **Bắt buộc** | Database đích; database phải tồn tại |
| `rp` | Không | Retention policy đích; nếu bỏ qua, dùng RP mặc định của database |
| `precision` | Không | Đơn vị timestamp số; mặc định **nanoseconds** |
| `u`, `p` | Khi dùng query-string authentication | Username và password |
| Authorization header | Khi dùng Basic Auth | Credentials gửi trong HTTP header |
| Request body | **Bắt buộc** | Một hoặc nhiều dòng Line Protocol |

Body là **Line Protocol thuần**. Nhiều point được phân tách bằng newline; không bọc các point thành JSON array. Dùng `curl --data-binary` để bảo toàn newline và nội dung file. [Tài liệu Write API 1.x](https://docs.influxdata.com/influxdb/v1/api/write/).

### 3.2 Các tham số của /write

**`db` — database đích**

Ví dụ `db=telemetry`. Database phải tồn tại; nếu sai tên hoặc chưa tạo, server trả lỗi database not found. Không nhầm `db` của 1.x với `bucket` của OSS 2.x.

**`rp` — retention policy đích**

Ví dụ `rp=autogen` hoặc `rp=raw_30d`. Nếu không truyền `rp`, server ghi vào retention policy được đánh dấu `DEFAULT` trong database. Chọn nhầm RP có thể khiến dữ liệu được lưu với thời hạn khác dự kiến.

**`precision` — độ chính xác timestamp đầu vào**

| Giá trị | Đơn vị |
|---|---|
| `n` | Nanoseconds (mặc định) |
| `u` | Microseconds |
| `ms` | Milliseconds |
| `s` | Seconds |
| `m` | Minutes |
| `h` | Hours |

Nếu Line Protocol không có timestamp cuối dòng, server dùng thời gian nhận dữ liệu. Nếu có timestamp số, giá trị phải khớp với precision của request.

Ví dụ cùng một thời điểm `2024-01-01T00:00:00Z`:

| Precision | Epoch |
|---|---:|
| `s` | `1704067200` |
| `ms` | `1704067200000` |
| `u` | `1704067200000000` |
| `n` | `1704067200000000000` |

Gửi epoch seconds `1704067200` mà không đặt `precision=s` khiến InfluxDB hiểu số đó là nanoseconds; point sẽ nằm ở mốc thời gian sai. Precision là tham số của **cả request**, không khai báo riêng từng dòng.

### 3.3 Ghi một point bằng cURL

Giả sử database `telemetry` và RP `autogen` đã tồn tại, server chạy tại localhost:

```bash
curl --request POST \
  "http://localhost:8086/write?db=telemetry&rp=autogen&precision=s" \
  --user "$INFLUX_USER" \
  --header "Content-Type: text/plain; charset=utf-8" \
  --data-binary 'env_sensor,site=hcm,device_id=s-01 temperature_c=28.4,humidity_pct=65.2 1704067200'
```

Đây là một point của measurement `env_sensor`, có hai field và hai tag, timestamp theo epoch seconds. `--user` dùng Basic Authentication. Khi chỉ truyền username, cURL hỏi password tương tác; với tác vụ tự động, dùng file netrc được giới hạn quyền truy cập hoặc tích hợp secret manager. Tránh ghi mật khẩu thật trực tiếp vào shell history, dòng lệnh hay log.

**Kết quả thành công:** HTTP **204 No Content**. Server không cần trả JSON chứa point vừa ghi; hãy gọi `/query` để xác minh. [Response codes của Write API](https://docs.influxdata.com/influxdb/v1/api/write/).

### 3.4 Ghi nhiều point từ file

Tạo file UTF-8 `batch.lp`:

```text
env_sensor,site=hcm,device_id=s-01 temperature_c=28.4,humidity_pct=65.2 1704067200
env_sensor,site=hcm,device_id=s-02 temperature_c=29.1,humidity_pct=61.0 1704067200
env_sensor,site=hn,device_id=s-03 temperature_c=27.8,humidity_pct=58.4 1704067210
```

Gửi toàn bộ file trong một request:

```bash
curl --request POST \
  "http://localhost:8086/write?db=telemetry&rp=autogen&precision=s" \
  --user "$INFLUX_USER" \
  --header "Content-Type: text/plain; charset=utf-8" \
  --data-binary @batch.lp
```

Mỗi dòng là một point. Không dùng cách truyền dữ liệu có thể biến đổi newline; tài liệu InfluxDB khuyến nghị `--data-binary` để giữ nguyên body Line Protocol.

**Batch size:** tài liệu API 1.x gợi ý batch khoảng **5.000–10.000 point** như điểm khởi đầu cho throughput. Đây không phải giới hạn bắt buộc hoặc một con số tối ưu cho mọi workload. Cần benchmark với kích thước payload, field count, tag cardinality, mạng, độ trễ và tài nguyên server thực tế. Dùng precision ít chi tiết nhất nhưng vẫn đủ phân biệt các mẫu để hỗ trợ nén tốt hơn.

### 3.5 Write consistency trong InfluxDB Enterprise 1.x

Tham số `consistency` chỉ dành cho **InfluxDB Enterprise cluster**, không phải một tùy chọn có tác dụng giống nhau trong mọi OSS deployment.

| Giá trị | Điều kiện trả thành công trong cluster |
|---|---|
| `any` | Một node xác nhận hoặc node nhận xếp write vào hinted handoff |
| `one` (mặc định) | Một node xác nhận; chỉ hinted handoff không đủ |
| `quorum` | Đa số replica xác nhận |
| `all` | Tất cả replica xác nhận |

Ví dụ:

```bash
curl --request POST \
  "http://influxdb-node:8086/write?db=telemetry&rp=autogen&precision=s&consistency=quorum" \
  --user "$INFLUX_USER" \
  --header "Content-Type: text/plain" \
  --data-binary @batch.lp
```

Chỉ dùng `consistency=quorum` khi endpoint là Enterprise cluster và chính sách replication đã được hiểu rõ. Nó ảnh hưởng điều kiện ACK, không thay thế backup hay xác minh dữ liệu có thể truy vấn. [Tài liệu Enterprise write consistency](https://docs.influxdata.com/enterprise_influxdb/v1/api/write/).

## 4. Đọc response của /write

| HTTP status | Ý nghĩa thường gặp | Cách xử lý |
|---|---|---|
| **204** | Write thành công | Ghi nhận batch được chấp nhận; query xác minh khi cần |
| **400** | Line Protocol sai cú pháp hoặc field type conflict | Đọc message; sửa dòng/kiểu dữ liệu trước khi retry |
| **401** | Chưa xác thực hoặc credentials không hợp lệ | Kiểm tra auth, user và password |
| **404** | Database không tồn tại | Kiểm tra `db`; tạo database đúng trước khi ghi |
| **413** | Request entity quá lớn | Chia batch nhỏ hơn; đo byte/point |
| **500** | Lỗi server, ví dụ retention policy không tồn tại | Kiểm tra `rp`, server log và trạng thái storage |

Đối với Enterprise cluster, consistency không đạt có thể tạo thông báo write failure/partial write tùy số point và trạng thái replica. Khi nhận lỗi, không giả định cả batch chắc chắn chưa ghi: đọc message, đối chiếu điểm bằng query và giữ timestamp gốc khi retry.

Một request 204 chứng minh server báo write thành công theo endpoint, nhưng không xác minh rằng **nguồn đã phát đủ mọi mẫu kỳ vọng**. Đó là một kiểm tra khác ở tầng producer/collector.

## 5. GET /query: truy vấn InfluxQL chỉ đọc

### 5.1 Cấu trúc request

```http
GET /query?db=<database>&q=<url-encoded-influxql> HTTP/1.1
Host: localhost:8086
Authorization: Basic <credentials>
Accept: application/json
```

Tham số chính:

| Tham số | Bắt buộc? | Ý nghĩa |
|---|---|---|
| `q` | **Bắt buộc** | Câu lệnh InfluxQL |
| `db` | Theo query | Database mặc định để thực thi query |
| `epoch` | Không | Định dạng timestamp output: `ns`, `u`, `µ`, `ms`, `s`, `m`, `h` |
| `pretty` | Không | Pretty-print JSON; không khuyến nghị cho production |
| `chunked` | Không | Stream kết quả thành nhiều chunk |
| `u`, `p` | Khi dùng query-string authentication | Username/password |

`GET` phù hợp với câu lệnh đọc như `SELECT` (không có `INTO`) và `SHOW`. Các thao tác thay đổi dữ liệu/cấu hình nên dùng `POST /query`. [Tài liệu Query API 1.x](https://docs.influxdata.com/influxdb/v1/api/query/).

### 5.2 Truy vấn SELECT bằng GET

Ví dụ lấy nhiệt độ trung bình và cao nhất theo site, từng cửa sổ 5 phút:

```bash
curl --get "http://localhost:8086/query" \
  --user "$INFLUX_READ_USER" \
  --header "Accept: application/json" \
  --data-urlencode "db=telemetry" \
  --data-urlencode 'q=SELECT mean("temperature_c") AS "mean_c", max("temperature_c") AS "max_c" FROM "autogen"."env_sensor" WHERE time > now() - 1h GROUP BY time(5m), "site" fill(null)' \
  --data-urlencode "epoch=ms"
```

Giải thích:

- `--get` yêu cầu cURL đưa các tham số đã encode lên query string.
- `--data-urlencode` mã hóa dấu cách, dấu nháy và ký tự InfluxQL trong `q`.
- `db=telemetry` chọn database.
- `FROM "autogen"."env_sensor"` chỉ rõ retention policy và measurement; nếu bỏ tên RP thì server dùng RP mặc định theo ngữ cảnh.
- `epoch=ms` chỉ thay cách **trả timestamp** trong kết quả, không thay độ chính xác timestamp của dữ liệu đã ghi.
- `GROUP BY time(5m), "site"` nhóm theo cửa sổ thời gian và tag site.

GET không thích hợp cho query quá dài nếu URL vượt giới hạn của proxy/server/client. Có thể chuyển query sang POST form khi cần.

### 5.3 Cấu trúc JSON response

Một query thành công thường trả JSON có `results`:

```json
{
  "results": [
    {
      "statement_id": 0,
      "series": [
        {
          "name": "env_sensor",
          "columns": ["time", "mean_c", "max_c"],
          "tags": {"site": "hcm"},
          "values": [
            ["2024-01-01T00:05:00Z", 28.7, 29.1]
          ]
        }
      ]
    }
  ]
}
```

Ý nghĩa:

- `results`: danh sách kết quả theo statement.
- `statement_id`: vị trí statement trong request, bắt đầu từ 0.
- `series`: danh sách series trả về; có thể không có khi query không có dữ liệu.
- `name`: tên measurement.
- `columns`: tên các cột tương ứng với từng phần tử trong `values`.
- `tags`: tag set của series nếu có.
- `values`: các hàng kết quả, thứ tự phần tử phải đối chiếu với `columns`.

**Kết quả rỗng không nhất thiết là lỗi.** Nếu query hợp lệ nhưng không có point trong khoảng thời gian/filter, response có thể có `results` nhưng không có `series`. Hãy kiểm tra database, measurement, RP, field, tag filter và time range trước khi kết luận API lỗi.

### 5.4 Chọn epoch và chunked

**`epoch`** thay đổi cách serialize timestamp trong response. Mặc định là RFC3339; có thể chọn `ns`, `u`, `µ`, `ms`, `s`, `m` hoặc `h`. Nó chỉ tác động **output của query**. Đừng nhầm `epoch` với `precision` của `/write`.

**`chunked`** chia response thành các phần thay vì gửi toàn bộ kết quả một lần:

```bash
curl --get "http://localhost:8086/query" \
  --user "$INFLUX_READ_USER" \
  --data-urlencode "db=telemetry" \
  --data-urlencode 'q=SELECT "temperature_c" FROM "autogen"."env_sensor" WHERE time > now() - 7d' \
  --data-urlencode "chunked=true"
```

Có thể đặt `chunked` thành số để chọn kích thước chunk theo số point. Theo API 1.x, `chunked=true` chia theo series hoặc mỗi 10.000 point, tùy điều kiện xảy ra trước. Client cần đọc **nhiều chunk** cho tới khi response stream kết thúc; không chỉ parse chunk đầu tiên rồi xem là kết quả đầy đủ.

`pretty=true` làm JSON dễ đọc trong lúc debug nhưng tăng kích thước response và không được khuyến nghị cho production.

## 6. POST /query: query dài, SELECT INTO và lệnh quản trị

### 6.1 POST với form-urlencoded

`POST /query` nhận câu InfluxQL và tham số dưới dạng URL query parameters hoặc form body `application/x-www-form-urlencoded`. Ví dụ truy vấn dài:

```bash
curl --request POST "http://localhost:8086/query" \
  --user "$INFLUX_READ_USER" \
  --header "Content-Type: application/x-www-form-urlencoded" \
  --data-urlencode "db=telemetry" \
  --data-urlencode 'q=SELECT mean("temperature_c") FROM "autogen"."env_sensor" WHERE time > now() - 30d GROUP BY time(1h), "site" fill(none)'
```

`--data-urlencode` giúp encode InfluxQL và không phải tự thay dấu cách bằng dấu cộng. POST có thể dùng cho query đọc; nó đặc biệt cần thiết với các thao tác được API quy định là POST.

### 6.2 Tạo database bằng POST

`CREATE`, `ALTER`, `DROP`, `DELETE`, `GRANT`, `REVOKE` và một số lệnh quản trị khác dùng POST. Ví dụ tạo database lab:

```bash
curl --request POST "http://localhost:8086/query" \
  --user "$INFLUX_ADMIN_USER" \
  --header "Content-Type: application/x-www-form-urlencoded" \
  --data-urlencode 'q=CREATE DATABASE "telemetry_lab"'
```

Có thể xác minh bằng `SHOW DATABASES` qua GET:

```bash
curl --get "http://localhost:8086/query" \
  --user "$INFLUX_READ_USER" \
  --data-urlencode 'q=SHOW DATABASES'
```

Không đưa câu lệnh quản trị vào GET chỉ vì có thể encode nó thành URL. Dùng đúng method giúp client, proxy và audit log phân biệt rõ thao tác đọc với thay đổi.

### 6.3 SELECT INTO phải dùng POST

`SELECT ... INTO ...` ghi kết quả query thành point mới, vì vậy không phải truy vấn đọc thuần. Ví dụ ghi trung bình nhiệt độ theo giờ sang database phân tích:

```bash
curl --request POST "http://localhost:8086/query" \
  --user "$INFLUX_ADMIN_USER" \
  --header "Content-Type: application/x-www-form-urlencoded" \
  --data-urlencode "db=telemetry" \
  --data-urlencode 'q=SELECT mean("temperature_c") AS "temperature_mean" INTO "analytics"."rollup_1h"."env_sensor" FROM "autogen"."env_sensor" WHERE time > now() - 24h GROUP BY time(1h), "site"'
```

Trong ví dụ:

- `db=telemetry` là database nguồn mặc định.
- `FROM "autogen"."env_sensor"` chỉ rõ RP và measurement nguồn.
- `INTO "analytics"."rollup_1h"."env_sensor"` chỉ rõ database đích, RP đích và measurement đích.
- Client cần quyền đọc nguồn và ghi đích theo cấu hình xác thực.
- `GROUP BY time(1h), "site"` quyết định độ phân giải và nhóm của dữ liệu mới.

Trước khi chạy query `INTO`, hãy xác nhận retention policy/database đích tồn tại, field type phù hợp và thời gian query đúng. `SELECT INTO` tạo dữ liệu mới; nó không thay đổi điểm nguồn.

## 7. Authentication và quyền truy cập

### 7.1 Authentication mặc định của InfluxDB 1.x

Trong InfluxDB 1.x, **authentication mặc định bị tắt**. Khi bật, mọi HTTP request cần credentials hợp lệ. Các cách native thường gặp:

1. **HTTP Basic Authentication** — username/password trong header.
2. **Query-string authentication** — tham số `u` và `p`.
3. Token scheme cho **endpoint tương thích v2**; không nhầm token của endpoint v2 với cơ chế native `/write` và `/query`.

Ví dụ Basic Auth bằng cURL:

```bash
curl --user "$INFLUX_READ_USER" \
  --get "http://localhost:8086/query" \
  --data-urlencode 'q=SHOW DATABASES'
```

Query-string authentication:

```http
GET /query?db=telemetry&u=reader&p=<password>&q=SELECT+*+FROM+cpu
```

Cách query-string không phù hợp production vì credentials có thể xuất hiện trong URL, reverse proxy logs, access logs và lịch sử công cụ. Ưu tiên Basic Auth qua TLS và bảo vệ credentials bằng secret store. Trong ví dụ cURL, chỉ truyền username bằng `--user "$INFLUX_USER"`; cURL sẽ hỏi password tương tác thay vì đưa password thật vào dòng lệnh. Với tác vụ tự động, dùng file netrc được giới hạn quyền truy cập hoặc tích hợp secret manager, không lưu password trong source control. [Tài liệu Authentication InfluxDB 1.x](https://docs.influxdata.com/influxdb/v1/api/authentication/).

### 7.2 Bật authentication

Trong cấu hình `influxdb.conf`, phần `[http]` cần bật:

```toml
[http]
  enabled = true
  bind-address = ":8086"
  auth-enabled = true
```

Trước khi bật auth trong hệ thống đang chạy, cần:

1. Tạo ít nhất một admin user.
2. Xác nhận username/password và quyền của các client.
3. Bật `auth-enabled = true`.
4. Restart server theo quy trình vận hành.
5. Thử read-only và write với user tương ứng; xác nhận request thiếu credentials bị từ chối.
6. Cấu hình TLS/reverse proxy/firewall nếu API có thể truy cập từ mạng ngoài.

Nếu chưa có admin user, hành vi khởi tạo ban đầu của InfluxDB 1.x có ngoại lệ cho việc tạo admin user; hãy thực hiện theo quy trình setup của phiên bản triển khai. Không bật auth rồi để các collector/dashboards cũ tiếp tục gửi request không credentials.

### 7.3 Phân quyền database

Tạo user và quyền theo vai trò:

```sql
CREATE USER "telemetry_writer" WITH PASSWORD '<strong-password>';
CREATE USER "dashboard_reader" WITH PASSWORD '<strong-password>';

GRANT WRITE ON "telemetry" TO "telemetry_writer";
GRANT READ ON "telemetry" TO "dashboard_reader";
```

Dùng `POST /query` để thực thi các lệnh này. Không đưa password thật vào script hoặc lịch sử chia sẻ. User writer chỉ cần quyền ghi vào database đích; dashboard reader chỉ cần quyền đọc. Tài khoản admin dành cho quản trị, không dùng làm credential mặc định cho Telegraf hay ứng dụng.

## 8. Phân biệt tham số /write và /query

| Tham số | `/write` | `/query` |
|---|---|---|
| `db` | **Bắt buộc**, database ghi | Database query; có thể bỏ nếu query tự chỉ rõ nguồn |
| `rp` | RP đích; mặc định RP nếu bỏ qua | Thường chỉ rõ RP trong InfluxQL measurement path như `"autogen"."cpu"` |
| `precision` | Đơn vị timestamp **đầu vào** | Không dùng |
| `epoch` | Không dùng | Định dạng timestamp **đầu ra** |
| `q` | Không dùng; body là Line Protocol | **Bắt buộc**, câu InfluxQL |
| `chunked` | Không dùng | Chia kết quả query thành chunk |
| `pretty` | Không dùng | Pretty-print JSON |
| `u`, `p` | Query-string auth | Query-string auth |
| `consistency` | Enterprise cluster only | Không dùng cho query |

Một lỗi thường gặp là gửi `q=...` đến `/write`, hoặc gửi Line Protocol vào `/query`. Endpoint và kiểu body phải khớp mục tiêu.

## 9. Xử lý lỗi và chẩn đoán

### 9.1 Lỗi ở /write

| Mã | Triệu chứng | Kiểm tra |
|---|---|---|
| 400 | Parse error hoặc field type conflict | Dòng Line Protocol, dấu phân cách, field key và kiểu dữ liệu |
| 401 | Unauthorized | Auth enabled? Basic credentials có đúng? |
| 404 | Database not found | `db` đúng tên? Database đã tồn tại? |
| 413 | Request too large | Chia batch; kiểm tra proxy/server body limit |
| 500 | Lỗi nội bộ, ví dụ RP không tồn tại | Kiểm tra `rp`, shard/storage và server logs |

### 9.2 Lỗi ở /query

| Mã/kết quả | Triệu chứng | Kiểm tra |
|---|---|---|
| 200 có `series` | Query thành công và có kết quả | Đọc `columns`/`values` đúng thứ tự |
| 200 nhưng không có `series` | Query hợp lệ nhưng không tìm thấy point | Time range, database, RP, measurement, field, tags |
| 200 có `results[i].error` | Một statement trong kết quả báo lỗi | Kiểm tra từng `statement_id` và `error`, nhất là query nhiều statement |
| 400 | InfluxQL syntax error hoặc request thiếu `q` | Encode query, dấu nháy, cú pháp và method |
| 401 | Authentication thất bại | Credentials và quyền |
| Query timeout/chậm | Query đọc quá rộng hoặc trả nhiều điểm | Thêm time filter, giới hạn cột/series, dùng chunked |

Không chỉ kiểm tra HTTP status. Với request nhiều statement, đọc từng phần tử `results`, `statement_id` và `error`; một kết quả có thể chứa lỗi ở cấp statement. Với response rỗng, phân biệt query hợp lệ nhưng không có dữ liệu với lỗi syntax/auth.

### 9.3 Query trả về quá nhiều dữ liệu

Nếu dashboard lấy hàng triệu point trong một lần:

- Giới hạn `WHERE time > ...` theo cửa sổ cần thiết.
- Chỉ chọn field cần dùng thay vì `SELECT *`.
- Aggregate bằng `mean()`, `max()` hoặc `count()` khi mục tiêu là xu hướng.
- Dùng `GROUP BY time(...)` khi phù hợp.
- Dùng `chunked=true` hoặc kích thước chunk cụ thể nếu client có thể đọc streaming.
- Đặt timeout và giới hạn ở lớp ứng dụng/proxy theo yêu cầu vận hành.

`chunked` giúp truyền kết quả lớn theo nhiều phần; nó không làm truy vấn ít tốn CPU hoặc giảm lượng dữ liệu cần scan một cách tự động.

## 10. Thực hành end-to-end với InfluxDB 1.x

Giả định server OSS 1.x đang chạy tại `http://localhost:8086`, authentication đã bật và người học có user phù hợp.

### Bước 1 — Tạo database và retention policy

Dùng `POST /query`:

```bash
curl --request POST "http://localhost:8086/query" \
  --user "$INFLUX_ADMIN_USER" \
  --header "Content-Type: application/x-www-form-urlencoded" \
  --data-urlencode 'q=CREATE DATABASE "telemetry_lab"'
```

Tạo RP `raw_7d` và đặt làm mặc định:

```bash
curl --request POST "http://localhost:8086/query" \
  --user "$INFLUX_ADMIN_USER" \
  --header "Content-Type: application/x-www-form-urlencoded" \
  --data-urlencode 'q=CREATE RETENTION POLICY "raw_7d" ON "telemetry_lab" DURATION 7d REPLICATION 1 DEFAULT'
```

`REPLICATION 1` là ví dụ cho **OSS single-node**; Enterprise cluster cần chọn replication theo kiến trúc của cluster.

### Bước 2 — Ghi dữ liệu

Ghi hai point với epoch seconds:

```bash
NOW=$(date +%s)
curl --request POST \
  "http://localhost:8086/write?db=telemetry_lab&rp=raw_7d&precision=s" \
  --user "$INFLUX_WRITE_USER" \
  --header "Content-Type: text/plain" \
  --data-binary "env_sensor,site=hcm,device_id=s-01 temperature_c=28.4,humidity_pct=65.2 $NOW
env_sensor,site=hcm,device_id=s-02 temperature_c=29.1,humidity_pct=61.0 $NOW"
```

Lệnh `date +%s` tạo epoch seconds tại thời điểm chạy, nên các point mới nằm trong retention 7 ngày của RP `raw_7d`. HTTP 204 là dấu hiệu write thành công.

### Bước 3 — Query dữ liệu

Với dữ liệu có timestamp lịch sử, dùng time range tuyệt đối tương ứng:

```bash
curl --get "http://localhost:8086/query" \
  --user "$INFLUX_READ_USER" \
  --data-urlencode "db=telemetry_lab" \
  --data-urlencode 'q=SELECT "temperature_c", "humidity_pct" FROM "raw_7d"."env_sensor" WHERE time > now() - 15m'
```

Query dùng khoảng thời gian tương đối để đọc hai point vừa ghi. Nếu thay bằng timestamp literal số, InfluxQL hiểu giá trị đó theo nanoseconds; `epoch=s` ở response chỉ thay đơn vị timestamp **trả về**, không thay cách viết time literal trong query.

### Bước 4 — Kiểm tra metadata

```bash
curl --get "http://localhost:8086/query" \
  --user "$INFLUX_READ_USER" \
  --data-urlencode "db=telemetry_lab" \
  --data-urlencode 'q=SHOW RETENTION POLICIES ON "telemetry_lab"'
```

Xác minh RP `raw_7d` là default và duration 7 ngày. Nếu query dữ liệu rỗng, kiểm tra time range, database và RP trước khi thử ghi lại.

### Bước 5 — Thử query quản trị qua POST

Tạo database phân tích:

```bash
curl --request POST "http://localhost:8086/query" \
  --user "$INFLUX_ADMIN_USER" \
  --header "Content-Type: application/x-www-form-urlencoded" \
  --data-urlencode 'q=CREATE DATABASE "analytics_lab"'
```

Sau đó dùng `SHOW DATABASES` qua GET để xác minh. Thực hành này giúp nhận biết rõ GET đọc dữ liệu và POST thay đổi cấu hình.

## 11. Gọi API từ ứng dụng và Telegraf

### 11.1 Ứng dụng tự viết

Một client HTTP tối thiểu nên:

1. Giữ URL server và database trong cấu hình.
2. Gửi Line Protocol qua `POST /write` bằng body text.
3. Khai báo precision rõ ràng nếu timestamp không phải nanoseconds.
4. Dùng Basic Auth qua TLS khi auth được bật.
5. Kiểm tra HTTP status và body lỗi.
6. Retry có backoff cho lỗi tạm thời, nhưng giữ nguyên timestamp và payload để tránh tạo point mới hoặc ghi đè giá trị ngoài ý muốn.
7. Đo request latency, số point/batch và số lỗi để theo dõi ingest.

Không nối trực tiếp giá trị không tin cậy vào câu InfluxQL. Kiểm tra/allowlist tên database, RP, measurement và identifier; escape literal theo cú pháp InfluxQL.

### 11.2 Telegraf output InfluxDB 1.x

Với Telegraf ghi vào InfluxDB 1.x, output plugin thường là `outputs.influxdb`:

```toml
[[outputs.influxdb]]
  urls = ["http://localhost:8086"]
  database = "telemetry"
  retention_policy = "autogen"
  username = "$INFLUX_WRITE_USER"
  password = "$INFLUX_WRITE_PASSWORD"
  timeout = "5s"
```

Các tên option cụ thể phụ thuộc phiên bản Telegraf; kiểm tra tài liệu plugin của bản cài. Telegraf sẽ serialize metric thành Line Protocol và gửi tới endpoint tương ứng. Nếu muốn dùng API 2.x compatibility endpoint, đó là cấu hình/endpoint khác; không trộn tham số `bucket`, `org`, `token` vào cấu hình native 1.x như thể chúng là tham số của `/write`.

## 12. Bảo mật và vận hành API

- Authentication của InfluxDB 1.x mặc định **tắt**; nếu server có thể truy cập từ mạng khác, bật auth và giới hạn network.
- Ưu tiên Basic Auth qua HTTPS/TLS hoặc reverse proxy; không đặt password trong URL/query string.
- Dùng user riêng theo database và quyền `READ`/`WRITE`; không dùng admin cho mọi collector.
- Giữ port 8086 trong phạm vi mạng cần thiết, firewall và giám sát access logs.
- Không bật debug/profiling endpoint công khai nếu không có kiểm soát.
- Ghi nhận response status, thời lượng request, batch size và retry để điều tra lỗi.
- Với Enterprise cluster, lựa chọn `consistency` phải phù hợp replication factor và yêu cầu xác nhận write.

## 13. Phân biệt API native 1.x với compatibility API

InfluxDB 1.8+ có thể cung cấp các endpoint tương thích v2, nhưng **native `/write` và `/query`** vẫn có quy tắc riêng:

| Nội dung | Native InfluxDB 1.x | V2-compatible endpoint trên 1.8+ |
|---|---|---|
| Ghi | `POST /write?db=...&rp=...` | `POST /api/v2/write?bucket=database/rp` |
| Query | `GET/POST /query` với InfluxQL | `POST /api/v2/query` với Flux nếu cấu hình/phiên bản hỗ trợ |
| Cơ sở dữ liệu đích | `db` | `bucket` map tới database/RP |
| Tổ chức | Database/RP | `org` bị bỏ qua trên 1.x |
| Auth token | Native v1 thường dùng Basic hoặc `u`/`p` | `Authorization: Token ...` theo API tương thích |

Nếu ứng dụng cũ gọi `/write` và `/query`, không cần đổi sang v2 chỉ vì tài liệu mới hơn. Ngược lại, nếu muốn dùng thư viện client 2.x, cần chủ động cấu hình compatibility endpoint và kiểm tra các tính năng được hỗ trợ.

**Không dùng Flux trên native `/query`**: endpoint này thực thi InfluxQL. Tài liệu chính thức phân biệt rõ native query và v2-compatible Flux query.

## 14. Bài tập thực hành

### Bài A — Chọn đúng endpoint

1. Gửi ba dòng Line Protocol vào database `telemetry`: dùng method/path nào?
2. Đọc `mean("temperature_c")` theo site: dùng method/path nào?
3. Tạo database mới: dùng method/path nào?
4. Chạy `SELECT ... INTO ...`: dùng method/path nào?

**Đáp án:** (1) `POST /write`; (2) `GET /query`; (3) `POST /query`; (4) `POST /query`.

### Bài B — Timestamp precision

Client có epoch `1704067200000` tính theo milliseconds. Query string nào phù hợp?

**Đáp án:** `precision=ms`. Nếu bỏ precision, InfluxDB 1.x mặc định nanoseconds và mốc thời gian sẽ sai.

### Bài C — Chọn RP

Database có RP `raw_7d` và `rollup_180d`; RP mặc định là `raw_7d`. Một client muốn ghi dữ liệu tổng hợp vào `rollup_180d`. Hãy viết phần query string.

**Đáp án:** `?db=telemetry&rp=rollup_180d&precision=s` (giả sử timestamp là seconds).

### Bài D — Đọc JSON response

Response có `results[0].series` không tồn tại nhưng HTTP 200. Có thể kết luận API lỗi không?

**Đáp án:** Không. Query có thể hợp lệ nhưng không có dữ liệu trong time range/filter. Kiểm tra database, measurement, RP, timestamp và tag conditions.

### Bài E — GET hay POST?

Một query `SELECT ...` thông thường dùng GET; cùng query có `INTO` phải dùng POST. Vì sao?

**Đáp án:** `SELECT INTO` ghi kết quả thành dữ liệu mới, không còn là read-only query.

### Bài F — Authentication

Server bật auth nhưng client gửi `u`/`p` trong URL. Vì sao không nên giữ cách này?

**Đáp án:** URL có thể xuất hiện trong access logs, proxy logs và lịch sử công cụ; dùng Basic Auth qua TLS và giới hạn quyền database.

## 15. Checklist triển khai

Trước khi đưa tích hợp vào vận hành, xác nhận:

- [ ] Đúng InfluxDB **1.x** và đúng endpoint native `/write` hoặc `/query`.
- [ ] Database đích đã tồn tại; RP đã tồn tại và đúng chính sách mặc định/đích.
- [ ] `/write` dùng POST, body Line Protocol, `db` và `precision` đúng.
- [ ] `/query` dùng InfluxQL; GET cho đọc, POST cho `SELECT INTO`/lệnh quản trị.
- [ ] `epoch` chỉ định dạng timestamp output; không nhầm với write precision.
- [ ] HTTP status và response body được kiểm tra; JSON `results` được đọc theo từng statement.
- [ ] Query lớn có time filter, field filter và chunked nếu client cần streaming.
- [ ] Authentication bật khi cần; credentials không nằm trong URL; user có quyền tối thiểu.
- [ ] Client retry có backoff và giữ timestamp/payload; theo dõi duplicate, lỗi và timeout.
- [ ] Endpoint không mở công khai nếu chưa có TLS, firewall và kiểm soát truy cập phù hợp.

## 16. Kết luận

Trong InfluxDB 1.x, **`POST /write` là đường ghi Line Protocol**, còn **`GET/POST /query` là đường thực thi InfluxQL**. `/write` cần database và có thể chọn retention policy, đồng thời phải khai báo đúng timestamp precision. `/query` cần câu `q`, trả về JSON theo `results/series/columns/values`, hỗ trợ GET cho truy vấn đọc và POST cho `SELECT INTO` hoặc thao tác quản trị. Authentication, mã HTTP và cấu trúc response cần được xử lý rõ ràng trong client để tránh ghi nhầm nơi, đọc nhầm dữ liệu hoặc retry gây thay đổi point.

### Tài liệu chính thức

- [InfluxDB OSS 1.x — Write API (POST /write)](https://docs.influxdata.com/influxdb/v1/api/write/).
- [InfluxDB OSS 1.x — Query API (GET/POST /query)](https://docs.influxdata.com/influxdb/v1/api/query/).
- [InfluxDB OSS 1.x — HTTP API overview](https://docs.influxdata.com/influxdb/v1/api/).
- [InfluxDB OSS 1.x — Authentication](https://docs.influxdata.com/influxdb/v1/api/authentication/).
- [InfluxDB OSS 1.x — Query data guide](https://docs.influxdata.com/influxdb/v1/guides/querying_data/).
- [InfluxDB Enterprise 1.x — Write consistency](https://docs.influxdata.com/enterprise_influxdb/v1/api/write/).
- [InfluxDB OSS 1.x — CLI and API usage](https://docs.influxdata.com/influxdb/v1/tools/influx-cli/).
