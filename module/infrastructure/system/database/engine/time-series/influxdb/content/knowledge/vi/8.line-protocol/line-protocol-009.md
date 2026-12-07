# Phát hiện lỗi cú pháp, sai kiểu và sai đơn vị thời gian

> **Chương:** Line Protocol  
> **Mô-đun:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB  
> **Phạm vi:** Chẩn đoán và sửa lỗi khi ghi dữ liệu chuỗi thời gian vào InfluxDB. Bài này tập trung vào cú pháp line protocol, escaping, kiểu field, timestamp và precision, cách đọc phản hồi của write API, cũng như sự khác biệt giữa InfluxDB OSS 1.x, OSS 2.x và InfluxDB 3 Core.

## 1. Vì sao một dòng line protocol có thể bị từ chối hoặc đi sai thời gian?

Một gateway gửi dữ liệu nhiệt độ:

~~~text
sensor_readings,device=s-17,site=plant-a temperature_c=26.4 1735689600123
~~~

Người gửi nghĩ timestamp ở cuối là mili giây của ngày 01/01/2025. Nhưng nếu endpoint diễn giải số đó là nanosecond, point lại nằm ở năm 1970. Một lỗi khác có thể khiến toàn bộ dòng không hợp lệ: quên dấu cách giữa tag set và field set, quên nháy kép cho string field, hoặc gửi một field vốn là số thành chuỗi.

Khi write API báo lỗi, cần trả lời ba câu hỏi theo thứ tự:

1. **Dòng có phân tích được không?** Measurement, tags, fields và timestamp có đúng cú pháp line protocol không?
2. **Kiểu dữ liệu có tương thích schema đã tồn tại không?** Field key này đang được dùng với float, integer, boolean hay string?
3. **Thời điểm có được diễn giải đúng đơn vị không?** Số timestamp và tham số precision có cùng hợp đồng không?

Sau bài học, người học có thể:

- Phân tích một dòng line protocol thành measurement, tag set, field set và timestamp.
- Sửa lỗi dấu phẩy, dấu cách, dấu bằng, dấu nháy kép và dấu gạch chéo ngược.
- Phân biệt float, integer, boolean và string field; hiểu xung đột kiểu trên TSM và InfluxDB 3 Core.
- Quy đổi s, ms, us, ns và chọn tham số precision đúng cho write endpoint.
- Đọc HTTP status cùng response body để khoanh vùng lỗi parse, xác thực, target, schema và batch.
- Dùng curl, Telegraf và query đúng phiên bản để kiểm chứng một point sau khi sửa.
- Tránh coi HTTP 204 là bằng chứng duy nhất rằng toàn bộ dữ liệu đã đúng.

Bài không đi sâu thiết kế measurement, tag cardinality, tổ chức tài nguyên hay cấu hình retention tổng thể. Những phần đó thuộc các chủ đề riêng; ở đây chỉ nhắc đến khi chúng trực tiếp giúp chẩn đoán một lỗi line protocol.

## 2. Đọc cú pháp line protocol trước khi đọc thông báo lỗi

### 2.1. Cấu trúc chuẩn của một dòng

~~~text
<measurement>[,<tag_key>=<tag_value>,...] <field_key>=<field_value>[,...] [<timestamp>]
~~~

Ví dụ:

~~~text
sensor_readings,device=s-17,site=plant-a temperature_c=26.4,ok=true 1735689600123
~~~

| Phần | Ví dụ | Quy tắc |
| --- | --- | --- |
| Measurement | **sensor_readings** | Bắt đầu dòng; không được rỗng |
| Tag key/value | **device=s-17**, **site=plant-a** | Nằm trước dấu cách phân tách đầu tiên; value là chuỗi |
| Field key/value | **temperature_c=26.4**, **ok=true** | Nằm sau dấu cách đầu tiên; mỗi point phải có ít nhất một field |
| Timestamp | **1735689600123** | Tùy chọn; số nguyên theo precision đã khai báo |

Dấu phân tách có ý nghĩa đặc biệt:

- Dấu **phẩy** trong phần đầu dòng ngăn cách measurement với tags và ngăn cách các cặp tag.
- Dấu **cách đầu tiên** phân tách measurement/tag set khỏi field set.
- Dấu **phẩy** trong field set ngăn cách các cặp field.
- Dấu **cách tiếp theo** phân tách field set với timestamp.
- Dấu **=** nối key và value của tag hoặc field.
- Một dòng line protocol tương ứng một point. Nhiều point thường được gửi bằng nhiều dòng, phân cách bởi newline.

Ví dụ chỉ có measurement và field, không có tags:

~~~text
process_stats cpu_pct=17.5
~~~

Ví dụ có tags nhưng thiếu field set:

~~~text
process_stats,host=web-01,env=prod
~~~

Dòng thứ hai không phải point hợp lệ vì **không có field**. Tags không thay thế field set.

### 2.2. Lỗi dấu cách: parser hiểu nhầm ranh giới

Dòng đúng:

~~~text
sensor_readings,device=s-17 temperature_c=26.4
~~~

Dòng sai do thiếu dấu cách trước field set:

~~~text
sensor_readings,device=s-17temperature_c=26.4
~~~

Ở dòng sai, parser có thể đọc toàn bộ chuỗi sau measurement như một phần tag value hoặc báo lỗi tùy cấu trúc; nó không tự đoán được người gửi định tách ở đâu. Luôn kiểm tra dấu cách đầu tiên: **phần trước là measurement/tags, phần sau là fields**.

Lỗi tương tự xảy ra khi vô tình có khoảng trắng trong tên measurement hoặc tag value mà không escape. Ví dụ measurement **server metrics** phải được ghi thành **server\ metrics** theo quy tắc escaping.

### 2.3. Một batch là nhiều dòng, không phải một dòng dài tùy ý

~~~text
sensor_readings,device=s-17,site=plant-a temperature_c=26.4
sensor_readings,device=s-18,site=plant-a temperature_c=31.2
sensor_readings,device=s-19,site=plant-b temperature_c=24.9
~~~

Mỗi newline kết thúc một point. Khi xây payload bằng code, không nối các dòng liền nhau mà quên newline. Cũng không chèn một newline thực vào giữa string field; nội dung chuỗi có xuống dòng cần được chuẩn hóa hoặc lưu ở hệ thống log phù hợp.

## 3. Escaping: dấu phẩy, dấu cách, dấu bằng và dấu nháy

Parser line protocol sử dụng một số ký tự làm dấu phân cách. Nếu một tên hoặc giá trị có chứa chính các ký tự đó, phải escape đúng vị trí.

### 3.1. Measurement, tag key, tag value và field key

Trong các thành phần này, dấu **phẩy**, **dấu cách** và **dấu bằng** có vai trò cú pháp; dấu gạch chéo ngược cũng cần escape khi nó là ký tự thực trong dữ liệu.

| Thành phần | Ký tự cần escape | Ví dụ giá trị thực | Cách viết |
| --- | --- | --- | --- |
| Measurement | Comma, space | **weather, outdoor** | **weather\,\ outdoor** |
| Tag key | Comma, space, equals | **sensor type** | **sensor\ type** |
| Tag value | Comma, space, equals | **plant, line A** | **plant\,\ line\ A** |
| Field key | Comma, space, equals | **temperature c** | **temperature\ c** |
| Backslash thực | Không cần escape nếu không đứng trước ký tự đặc biệt | **rack\east** | **rack\east** |

Ví dụ:

~~~text
weather\,\ outdoor,site=plant\,\ line\ A temperature\ c=26.4
~~~

Cần đọc escaping theo **ngữ cảnh**. Dấu bằng là dấu phân tách key/value nên phải escape khi xuất hiện bên trong tag key/value hoặc field key; không escape dấu bằng phân tách thực. Dấu phẩy trong string field được bảo vệ bởi nháy kép nên không áp dụng cùng cách với tag value.

### 3.2. String field có quy tắc riêng

String field phải đặt trong dấu nháy kép:

~~~text
device_state,device=s-17 state="offline"
~~~

Nếu nội dung string có dấu nháy kép, escape dấu nháy:

~~~text
device_state,device=s-17 message="sensor said \"offline\""
~~~

Nếu chuỗi chứa backslash thực, escape backslash theo quy tắc line protocol:

~~~text
device_state,device=s-17 file_path="C:\sensors\plant-a\state.txt"
~~~

Các lỗi thường gặp:

~~~text
# Sai: field string không có nháy kép
device_state,device=s-17 state=offline

# Đúng: field string có nháy kép
device_state,device=s-17 state="offline"

# Sai: nháy kép bên trong chuỗi không được escape
device_state,device=s-17 message="sensor said "offline""

# Đúng: nháy kép bên trong chuỗi đã escape
device_state,device=s-17 message="sensor said \"offline\""
~~~

**Không đặt nháy kép quanh tag value** chỉ vì muốn biểu diễn chuỗi. Ví dụ **device="s-17"** có thể khiến dấu nháy trở thành một phần của tag value, dẫn tới filter **device=s-17** không khớp dữ liệu. Tags luôn là giá trị chuỗi theo cú pháp riêng, không cần dấu nháy.

### 3.3. Không escape tràn lan

Escape sai cũng làm thay đổi dữ liệu. Ví dụ:

~~~text
sensor_readings,device=s-17\,a temperature_c=26.4
~~~

Tag value ở đây là **s-17,a**. Nếu chủ đích là hai tags **device=s-17** và **site=a**, dòng phải viết:

~~~text
sensor_readings,device=s-17,site=a temperature_c=26.4
~~~

Khi điều tra filter không khớp, so sánh **giá trị sau khi parser giải mã**, không chỉ so chuỗi nhìn thấy trong payload. Hai tag values trông gần giống nhau có thể khác do dấu nháy, dấu gạch chéo ngược hoặc khoảng trắng đầu/cuối.

## 4. Field type: float, integer, boolean và string

### 4.1. Quy tắc phân biệt kiểu

| Kiểu field | Cách viết | Ví dụ | Ghi chú |
| --- | --- | --- | --- |
| Float | Số không có hậu tố integer | **26.4**, **5**, **-0.25**, **1e3** | **5** được hiểu là float, dù không có dấu thập phân |
| Integer có dấu | Số nguyên có hậu tố **i** | **count=5i**, **offset=-12i** | Dùng số nguyên 64-bit có dấu |
| Boolean | Literal boolean | **true**, **false** | Dùng chữ thường để nhất quán |
| String | Nội dung trong nháy kép | **state="running"** | Escape nháy kép và backslash bên trong |

Ví dụ một point có đủ kiểu:

~~~text
machine_status,device=s-17 temperature_c=26.4,sample_count=120i,online=true,firmware="v2.8.1"
~~~

Phân biệt các dòng sau:

~~~text
# Float:
sensor,device=s-17 sample_count=5

# Integer:
sensor,device=s-17 sample_count=5i

# String:
sensor,device=s-17 sample_count="5"
~~~

Ba giá trị có hình thức gần giống nhau nhưng có kiểu khác nhau. Nếu ứng dụng cần cộng số mẫu, **sample_count=5i** thường phản ánh ý định rõ hơn. Nếu cần trung bình hoặc percentile, field số thực phù hợp với phép toán tương ứng.

### 4.2. Giới hạn integer và cách serialize

Integer có hậu tố **i** được lưu dưới dạng số nguyên có dấu 64-bit; giá trị vượt ngoài miền signed 64-bit có thể bị từ chối hoặc gây lỗi parse. Trước khi serialize counter lớn, kiểm tra miền số ở ngôn ngữ nguồn; không chuyển sang float chỉ để né lỗi nếu cần giữ chính xác từng đơn vị.

Trong JSON, một số ngôn ngữ có thể parse số lớn thành floating point. Nếu cần ghi số nguyên lớn chính xác, dùng kiểu integer đủ rộng hoặc kiểm soát chuyển đổi ở bước tạo line protocol. Không tự ý thêm hậu tố **i** vào chuỗi đã chứa dấu thập phân.

### 4.3. Boolean và string không phải một

~~~text
sensor,device=s-17 online=true
sensor,device=s-18 online="true"
~~~

Dòng đầu có field boolean. Dòng thứ hai có field string. Query boolean theo kiểu boolean sẽ không coi string **"true"** là cùng kiểu. Nếu một writer đổi format mà quên giữ kiểu, lỗi có thể chỉ xuất hiện sau khi schema đã có dữ liệu.

### 4.4. Field type conflict trên TSM

Với **InfluxDB OSS 1.x/2.x dùng TSM**, field type phải nhất quán trong phạm vi shard. Ví dụ:

~~~text
sensor_readings,device=s-17 temperature_c=26.4
sensor_readings,device=s-17 temperature_c="26.8"
~~~

Cùng measurement/field key **temperature_c**, lần đầu là float, lần sau là string. Nếu cùng shard, server có thể trả lỗi **field type conflict** và từ chối dòng/batch tương ứng. Trên TSM, các shard khác nhau có thể từng lưu cùng field key ở kiểu khác nhau; truy vấn trải qua các shard có thể gặp vấn đề hợp nhất kiểu. Đây là hành vi đặc thù engine, không phải chiến lược schema migration an toàn.

Cách xử lý:

1. Chốt kiểu field trong hợp đồng dữ liệu, ví dụ **temperature_c luôn là float**.
2. Sửa serializer ở nguồn trước khi ghi tiếp.
3. Không đổi tên field hoặc ép kiểu tùy tiện chỉ để làm biến mất lỗi.
4. Nếu đã có dữ liệu sai kiểu, đánh giá phạm vi shard/time range và kế hoạch đọc/backfill sang field hoặc measurement mới theo quy trình kiểm soát.
5. Kiểm thử truy vấn trên cả khoảng thời gian trước và sau thay đổi.

### 4.5. Field type conflict trên InfluxDB 3 Core

InfluxDB 3 Core dùng table/cột với kiểu dữ liệu cột. Khi cột field đã được tạo với một kiểu, ghi giá trị không tương thích vào cùng cột có thể bị từ chối. Không giả định cơ chế shard của TSM áp dụng cho Core, và không chờ một shard mới để tự giải quyết type conflict.

Nếu **temperature_c** phải là float, tất cả writer phải serialize thành float. Nếu ý nghĩa dữ liệu thay đổi thật sự, dùng một tên field mới có ngữ nghĩa rõ (ví dụ **temperature_raw_text** chỉ khi cần lưu chuỗi gốc) và có kế hoạch chuyển đổi; không tái sử dụng cùng tên cột với kiểu tùy ý.

## 5. Timestamp và precision: số đúng nhưng đơn vị sai vẫn là lỗi

### 5.1. Timestamp trong line protocol là số nguyên

Timestamp ở cuối dòng line protocol là **Unix timestamp dạng số nguyên** theo đơn vị được API quy định. Không đặt trực tiếp RFC3339 vào vị trí này:

~~~text
# Đúng: số nguyên timestamp
sensor_readings,device=s-17 temperature_c=26.4 1735689600123

# Sai: không dùng chuỗi RFC3339 trực tiếp ở cuối line protocol
sensor_readings,device=s-17 temperature_c=26.4 2025-01-01T00:00:00.123Z
~~~

Nếu không gửi timestamp, InfluxDB gán thời gian hiện tại theo hành vi của write path. Đây là cách tiện cho smoke test, nhưng với dữ liệu cảm biến chuyển tiếp trễ, nên giữ **event time** gốc để điểm nằm đúng vị trí trên timeline.

### 5.2. Cùng instant ở bốn đơn vị

Instant **2025-01-01T00:00:00Z** có các Unix timestamp tương đương:

| Precision | Giá trị số | Quan hệ |
| --- | ---: | --- |
| Giây (**s**) | **1735689600** | Số giây từ epoch |
| Mili giây (**ms**) | **1735689600000** | s × 1.000 |
| Micro giây (**us**) | **1735689600000000** | s × 1.000.000 |
| Nano giây (**ns**) | **1735689600000000000** | s × 1.000.000.000 |

Với phần lẻ **.123456789**:

~~~text
2025-01-01T00:00:00.123456789Z
1735689600123456789 ns
1735689600123456 us   (mất phần 789 ns)
1735689600123 ms      (mất phần 456789 ns)
~~~

Khi giảm precision, thông tin phần lẻ bị làm mất hoặc bị cắt/làm tròn theo cách chuyển đổi của ứng dụng. Không thể khôi phục phần nano đã mất bằng cách đổi ngược sang ns.

### 5.3. Mặc định và tên tham số theo endpoint

| API ghi | Tham số precision thường dùng | Mặc định khi không khai báo | Điều cần nhớ |
| --- | --- | --- | --- |
| InfluxDB OSS 1.x **POST /write** | **s**, **ms**, **u**, **ns** | **ns** | Target là database và có thể chỉ định retention policy |
| InfluxDB OSS 2.x **POST /api/v2/write** | **s**, **ms**, **us**, **ns** | **ns** | Target là organization + bucket |
| InfluxDB 3 Core native **POST /api/v3/write_lp** | **second**, **millisecond**, **microsecond**, **nanosecond**, **auto** | **auto** | Target là database |
| InfluxDB 3 Core v2 compatibility endpoint | Precision theo API v2 | **ns** | Đang dùng compatibility API, không phải native v3 |

Với production, **khai báo precision tường minh** trong writer contract. Đừng để một client gửi millisecond và client khác gửi nanosecond tới cùng endpoint nhưng không có kiểm soát.

### 5.4. Ví dụ lỗi milli bị hiểu thành nano

Timestamp:

~~~text
1735689600123
~~~

- Nếu precision là **ms**, nó biểu diễn **2025-01-01T00:00:00.123Z**.
- Nếu endpoint hiểu là **ns**, số đó chỉ là **1735,689600123 giây sau epoch**, tức **1970-01-01T00:28:55.689600123Z**.

Vì vậy một điểm có thể được API chấp nhận nhưng nằm ở năm 1970, rồi không xuất hiện trong dashboard 15 phút gần nhất hoặc bị ảnh hưởng bởi retention.

**Quy tắc chuyển đổi:**

~~~text
ns = ms × 1_000_000
ns = us × 1_000
ms = s × 1_000
us = s × 1_000_000
~~~

Đừng suy precision chỉ bằng cách đếm chữ số. Giá trị gần epoch, timestamp âm, thời gian lịch sử hoặc dữ liệu tương lai có thể làm quy tắc “10 chữ số là giây, 13 chữ số là ms” thất bại.

## 6. Phân biệt cú pháp lỗi với lỗi schema và lỗi thời gian

| Nhóm lỗi | Ví dụ | Dấu hiệu thường gặp | Cách xác minh |
| --- | --- | --- | --- |
| Parse/syntax | Thiếu field, sai dấu cách, escaping | HTTP 400 hoặc thông báo parse | Kiểm tra nguyên dòng, ký tự phân tách |
| Field type | Float bị gửi thành string | Field type conflict hoặc schema error | So kiểu đã ghi và payload mới |
| Precision/unit | ms bị hiểu thành ns | Write có thể thành công nhưng query không thấy trong range | Chuyển timestamp sang UTC theo đơn vị thực tế |
| Target | Sai database/bucket/org | Not found, permission hoặc lỗi API | Kiểm tra target và endpoint |
| Authorization | Token sai hoặc thiếu scope | 401/403 | Kiểm tra header và quyền |
| Partial batch | Có dòng đúng, có dòng sai | Một phần dữ liệu có thể đã ghi trên endpoint hỗ trợ partial | Đọc response body và query từng point |
| Query filter | Sai tag value/case/field | Write thành công, readback rỗng | Query rộng hơn, kiểm tra raw tags/fields |

**Điểm quan trọng:** HTTP status chỉ là một tín hiệu. Hãy lưu response body, request URL (đã loại bỏ token), payload đã che dữ liệu nhạy cảm và phiên bản server. Một reverse proxy có thể thay đổi mã phản hồi; luôn xem log InfluxDB nếu client chỉ nhận thông báo chung.

## 7. Phản hồi của write API theo từng thế hệ

### 7.1. OSS 1.x — /write

Ví dụ:

~~~bash
curl -sS -i --request POST \
  'http://localhost:8086/write?db=lp_lab&precision=ms' \
  --data-binary 'sensor_readings,device=s-17 temperature_c=26.4 1735689600123'
~~~

Trong môi trường lab, database **lp_lab** cần tồn tại; ví dụ không có thông tin xác thực chỉ phù hợp với server đã cấu hình cho phép request đó. Nếu auth bật, cung cấp credential theo cấu hình v1. Kỳ vọng **HTTP 204** khi ghi thành công.

### 7.2. OSS 2.x — /api/v2/write

~~~bash
curl -sS -i --request POST \
  'http://localhost:8086/api/v2/write?org=plant-ops&bucket=lp_lab&precision=ms' \
  --header "Authorization: Token $INFLUX_TOKEN" \
  --header 'Content-Type: text/plain; charset=utf-8' \
  --data-binary 'sensor_readings,device=s-17 temperature_c=26.4 1735689600123'
~~~

API v2 dùng **Token** trong Authorization header. Mặc định precision là ns nếu không truyền; ví dụ này cố ý chỉ rõ **ms** để timestamp năm 2025 được diễn giải đúng.

### 7.3. InfluxDB 3 Core — /api/v3/write_lp

~~~bash
curl -sS -i --request POST \
  'http://localhost:8181/api/v3/write_lp?db=lp_lab&precision=millisecond&accept_partial=false' \
  --header "Authorization: Bearer $INFLUXDB3_AUTH_TOKEN" \
  --header 'Content-Type: text/plain' \
  --data-binary 'sensor_readings,device=s-17 temperature_c=26.4 1735689600123'
~~~

Native v3 dùng **Bearer token**, database và tên precision dạng **millisecond**. **accept_partial=false** yêu cầu từ chối cả batch nếu có dòng không hợp lệ, phù hợp smoke test để tránh nhầm một batch được ghi một phần là thành công toàn bộ. Khi dùng API v2 compatibility trên Core, cú pháp header, target và precision theo compatibility contract; không trộn với native v3.

### 7.4. Diễn giải status code

| HTTP status | Ý nghĩa thường gặp | Việc nên làm |
| --- | --- | --- |
| **204** | Write API chấp nhận request theo hợp đồng endpoint | Query readback để xác minh |
| **400** | Cú pháp, payload, tham số hoặc dữ liệu không hợp lệ | Đọc body; kiểm tra line và precision |
| **401** | Thiếu hoặc sai xác thực | Kiểm tra Token/Bearer và secret |
| **403** | Đã xác thực nhưng không đủ quyền | Kiểm tra quyền write vào target |
| **404** | Sai path/endpoint hoặc target không tìm thấy | Xác nhận đúng thế hệ và target |
| **413** | Payload/batch quá lớn theo giới hạn server/proxy | Chia batch, kiểm tra cấu hình |
| **422** | Một số endpoint v3 báo lỗi schema/validation theo mã này | Đọc response body và tài liệu version |
| **429** | Bị giới hạn tốc độ nếu dịch vụ/proxy áp dụng | Backoff, giảm tốc độ, kiểm tra quota |
| **5xx** | Lỗi server hoặc thành phần phụ trợ | Xem server log, retry có giới hạn |

Các mã trên là **nhóm tín hiệu thường gặp**, không phải hợp đồng bất biến cho mọi bản InfluxDB, cloud service và reverse proxy. Đặc biệt, type conflict có thể xuất hiện dưới mã khác nhau giữa API; **nội dung response** mới cho biết field, dòng và lý do cụ thể.

## 8. Thực hành chẩn đoán: tách một batch thành các dòng kiểm thử

Giả sử ứng dụng gửi batch:

~~~text
sensor_readings,device=s-17,site=plant-a temperature_c=26.4,online=true
sensor_readings,device=s-18,site=plant-a temperature_c="31.2",online=true
sensor_readings,device=s-19,site=plant-b temperature_c=24.9,online=true
~~~

Dòng thứ hai gửi **temperature_c** dưới kiểu string trong khi hai dòng còn lại dùng float. Nếu field type đã được thiết lập là float trong phạm vi áp dụng, dòng này có thể gây type conflict.

Quy trình:

1. Gửi **một dòng hợp lệ** trước để xác nhận endpoint, auth, target.
2. Gửi từng dòng của batch riêng, lưu response code/body và thứ tự.
3. Sửa dòng sai thành **temperature_c=31.2** (float), rồi thử lại.
4. Khi từng dòng đều hợp lệ, thử batch đầy đủ và kiểm tra hành vi partial của API.
5. Query dữ liệu vừa ghi, so sánh số dòng, field values, tags và timestamp.

Payload sửa:

~~~text
sensor_readings,device=s-17,site=plant-a temperature_c=26.4,online=true
sensor_readings,device=s-18,site=plant-a temperature_c=31.2,online=true
sensor_readings,device=s-19,site=plant-b temperature_c=24.9,online=true
~~~

Với v3 Core, khi thử batch có thể dùng **accept_partial=false** để tránh ghi một phần. Nếu dùng endpoint mặc định chấp nhận partial, phải đọc body báo lỗi và query kiểm tra các dòng đã được nhận; không gửi lại cả batch mù quáng vì có thể ghi trùng hoặc tạo point khác nếu timestamp được gán mới.

## 9. Kiểm chứng readback sau khi sửa

### 9.1. OSS 2.x — Flux

~~~flux
from(bucket: "lp_lab")
  |> range(start: -1h)
  |> filter(fn: (r) =>
    r._measurement == "sensor_readings" and
    r._field == "temperature_c" and
    r.device == "s-17"
  )
  |> keep(columns: ["_time", "_value", "device", "site"])
~~~

Query này giả định point có timestamp nằm trong một giờ gần nhất. Nếu dùng timestamp hardcode năm 2025 trong khi đang chạy năm 2026, đổi time range sang khoảng chứa mốc dữ liệu hoặc ghi một point mới ở thời điểm hiện tại.

### 9.2. InfluxDB 3 Core — SQL

~~~sql
SELECT time, device, site, temperature_c
FROM sensor_readings
WHERE time >= NOW() - INTERVAL '1 hour'
  AND device = 's-17'
ORDER BY time DESC
LIMIT 20;
~~~

SQL query cần chọn đúng database **lp_lab** khi kết nối hoặc truyền qua API. Nếu query trả rỗng, tạm bỏ điều kiện **device**, mở rộng time range và kiểm tra tên table/cột. Đừng thay đổi schema chỉ vì một filter sai.

### 9.3. OSS 1.x — InfluxQL

~~~sql
SELECT "temperature_c"
FROM "sensor_readings"
WHERE time > now() - 1h
  AND "device" = 's-17';
~~~

Với v1, database **lp_lab** phải được chọn trong query API. InfluxQL lọc tag bằng giá trị chuỗi, nên **s-17** khác **S-17** và khác **s-17** có khoảng trắng vô hình.

## 10. Telegraf: phân biệt lỗi parser với lỗi output

Một collector có thể nhận message nhưng không tạo metric nếu parser không hiểu định dạng. Ví dụ:

~~~toml
[[inputs.mqtt_consumer]]
  servers = ["tcp://127.0.0.1:1883"]
  topics = ["factory/+/sensors"]
  data_format = "influx"
~~~

Với **data_format = "influx"**, payload phải là line protocol. Nếu publisher gửi JSON như:

~~~json
{"device":"s-17","site":"plant-a","temperature_c":26.4}
~~~

thì parser influx không thể tự hiểu đó là JSON; cần dùng parser JSON phù hợp và cấu hình ánh xạ tags/fields, hoặc publisher đổi payload sang line protocol:

~~~text
sensor_readings,device=s-17,site=plant-a temperature_c=26.4
~~~

Khi Telegraf không ghi được, tách hai điểm:

- **Input/parser:** có nhận message? parser có lỗi cú pháp? metric sau parse có đúng measurement/tags/fields/types?
- **Output/API:** Telegraf có kết nối đúng URL? token có quyền? batch có field conflict hoặc precision sai? log output có status/body gì?

Nếu curl ghi và đọc thành công nhưng Telegraf lỗi, ưu tiên kiểm tra plugin, parser, processor, output và logs của agent. Nếu Telegraf báo thành công nhưng query không thấy, kiểm tra target, time range, tags và field filter.

## 11. Checklist phát hiện lỗi trước khi ghi production

| Nhóm kiểm tra | Câu hỏi | Dấu hiệu đạt |
| --- | --- | --- |
| Cú pháp | Có measurement, dấu cách, field set và dấu phân tách hợp lệ? | Một dòng mẫu parse/ghi được |
| Escaping | Comma/space/equals/backslash/quote được escape đúng ngữ cảnh? | Tag values và strings đọc lại đúng |
| Field type | Field key có kiểu ổn định qua các writer? | Không có type conflict |
| Timestamp | Timestamp là số nguyên và precision có được khai báo? | Readback ở đúng UTC instant |
| Encoding | Payload UTF-8 và newline phân tách từng point? | Không có ký tự điều khiển gây vỡ dòng |
| Target | Đúng database/bucket/org và endpoint? | Write API nhận đúng target |
| Authorization | Token đúng loại và scope? | Không có 401/403 |
| Batch | Có đọc response body và partial write không? | Biết chính xác dòng nào đã được ghi |
| Readback | Query đúng measurement/table, field, tag, time range? | Trả đúng giá trị đã gửi |
| Retry | Có retry/backoff và giữ event timestamp? | Không biến retry thành event mới |

**Khi payload có lỗi**, hãy giữ một mẫu đã ẩn dữ liệu nhạy cảm, version InfluxDB, endpoint (bỏ token), status code và response body. Những thông tin này đủ để người khác tái hiện lỗi mà không phải xin credential hoặc dữ liệu production.

## 12. Bài tập thực hành có đáp án

**Bài 1 — Tìm lỗi thiếu field.**

~~~text
sensor_readings,device=s-17,site=plant-a 1735689600000000000
~~~

**Đáp án:** Thiếu field set. Cần ít nhất một field, ví dụ:

~~~text
sensor_readings,device=s-17,site=plant-a temperature_c=26.4 1735689600000000000
~~~

**Bài 2 — Tag value có dấu phẩy.** Muốn lưu tag **site** có giá trị **plant, line A**, viết thế nào?

**Đáp án:**

~~~text
sensor_readings,device=s-17,site=plant\,\ line\ A temperature_c=26.4
~~~

Dấu phẩy và khoảng trắng trong tag value được escape; không dùng nháy kép như string field.

**Bài 3 — Phân biệt integer và float.** Hai field **count=5** và **count=5i** khác nhau ở đâu?

**Đáp án:** **5** là float theo line protocol; **5i** là integer có dấu. Nếu field đã có kiểu cố định trong shard/table, writer đổi qua lại có thể gây type conflict.

**Bài 4 — String field chứa dấu nháy.** Muốn lưu chuỗi **sensor said "offline"**, viết thế nào?

**Đáp án:**

~~~text
device_state,device=s-17 message="sensor said \"offline\""
~~~

Dấu nháy nằm trong string field phải escape; tag value không dùng cùng quy tắc nháy kép.

**Bài 5 — Sai precision.** Timestamp **1735689600123** là mốc năm 2025 nếu dùng ms. Nếu API v2 hiểu là ns, nó nằm ở thời điểm nào?

**Đáp án:** **1970-01-01T00:28:55.689600123Z**. API v2 mặc định ns; đặt **precision=ms** hoặc chuyển số thành **1735689600123000000 ns**.

**Bài 6 — HTTP 204 nhưng query rỗng.** Nêu bốn nguyên nhân có thể.

**Đáp án:** Sai bucket/database/org; time range không chứa timestamp; tag value/field/measurement filter sai; timestamp bị nhầm precision hoặc điểm đã hết retention. Cũng cần kiểm tra token đọc và query endpoint.

**Bài 7 — JSON gửi vào parser influx.** Telegraf đặt **data_format="influx"** nhưng publisher gửi JSON. Cần sửa gì?

**Đáp án:** Đổi publisher sang line protocol hoặc cấu hình JSON parser với mapping rõ ràng cho measurement, tags, fields. Parser influx không tự chuyển JSON thành point.

**Bài 8 — Partial write.** Một batch v3 có 10 dòng, một dòng lỗi. Có nên mặc định cho rằng không dòng nào được ghi?

**Đáp án:** Không. Kiểm tra **accept_partial** và response body. Để kiểm thử toàn batch có thể đặt **accept_partial=false** theo API Core; nếu partial đã xảy ra, query xác định dòng nào có mặt trước khi retry.

## 13. Tài liệu chính thức để đối chiếu

Cú pháp và API có thể khác theo sản phẩm và bản phát hành; chọn đúng trang tài liệu của server đang chạy:

1. [InfluxDB OSS 1.x — Line protocol reference](https://docs.influxdata.com/influxdb/v1/write_protocols/line_protocol_reference/).
2. [InfluxDB OSS 1.x — Write data with HTTP API](https://docs.influxdata.com/influxdb/v1/tools/api/).
3. [InfluxDB OSS 1.x — Frequently asked questions về field types](https://docs.influxdata.com/influxdb/v1/troubleshooting/frequently-asked-questions/).
4. [InfluxDB OSS 2.x — Line protocol reference](https://docs.influxdata.com/influxdb/v2/reference/syntax/line-protocol/).
5. [InfluxDB OSS 2.x — Write data with HTTP API](https://docs.influxdata.com/influxdb/v2/write-data/developer-tools/api/).
6. [InfluxDB OSS 2.x — Troubleshoot writes](https://docs.influxdata.com/influxdb/v2/write-data/troubleshoot/).
7. [InfluxDB 3 Core — Line protocol reference](https://docs.influxdata.com/influxdb3/core/reference/line-protocol/).
8. [InfluxDB 3 Core — Native write API](https://docs.influxdata.com/influxdb3/core/api/write-data/).
9. [InfluxDB 3 Core — Write line protocol over HTTP](https://docs.influxdata.com/influxdb3/core/write-data/http-api/v3-write-lp/).
10. [Telegraf — Input data formats](https://docs.influxdata.com/telegraf/v1/data_formats/input/).

> **Nguyên tắc chẩn đoán:** Khi một point không vào đúng nơi, hãy giữ nguyên payload và kiểm tra lần lượt **ranh giới cú pháp → escaping → field type → timestamp precision → endpoint/target/quyền → readback**. Sửa đúng lớp gây lỗi rồi gửi lại một mẫu tối thiểu; đừng thay nhiều yếu tố cùng lúc vì sẽ khó xác định nguyên nhân.
