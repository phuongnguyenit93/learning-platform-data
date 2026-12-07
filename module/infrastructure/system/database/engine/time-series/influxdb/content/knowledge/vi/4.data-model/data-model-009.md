# Giá trị vắng mặt, chuỗi rỗng và NULL trong kết quả truy vấn

> **Chương:** Mô hình dữ liệu. **Mô-đun:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB. Bài học làm rõ sự khác biệt giữa **không có dữ liệu**, **chuỗi rỗng thực sự được ghi**, **NULL xuất hiện khi truy vấn** và **giá trị 0/false** trong dữ liệu chuỗi thời gian. Các ví dụ ứng dụng cho metrics, cảm biến và sự kiện, với cú pháp tách biệt theo InfluxDB 1.x (InfluxQL), InfluxDB OSS 2.x (Flux) và InfluxDB 3 Core (SQL). Những khác biệt này quyết định cách lưu trữ, thống kê, dựng biểu đồ, cảnh báo và xử lý dữ liệu qua Telegraf.

## 1. Vì sao ba khái niệm dễ bị nhầm?

Một cảm biến gửi hai trường **temperature_c** và **status_text**. Vào lúc 10:00:00, nó gửi nhiệt độ 25,3 °C nhưng không gửi trường status_text. Vào lúc 10:00:10, nó gửi status_text là **chuỗi rỗng**. Đến 10:00:20, thiết bị hoàn toàn ngừng gửi.

Một bảng hiển thị có thể cho ta ba ô nhìn giống “trống”, nhưng ý nghĩa khác hẳn:

- **Không có field tại một thời điểm đã có dữ liệu khác:** nguồn bỏ trường, hoặc parser đã loại trường; có thể hiện thành NULL trong kết quả dạng bảng.
- **Chuỗi rỗng:** field thực sự tồn tại và có giá trị string có độ dài 0; UI có thể hiển thị ô trắng.
- **Không có điểm/row ở cả một khoảng thời gian:** không có phép đo để trả về, nên truy vấn có thể **không xuất hiện dòng nào**. Cơ sở dữ liệu không tự biết thiết bị đáng lẽ phải gửi.

Ngoài ra, một công cụ query có thể **tạo NULL** khi xoay cột (pivot), join các tập dữ liệu không đủ khóa, tổng hợp cửa sổ rỗng hoặc sinh bucket thời gian không có dữ liệu. NULL ấy không đồng nghĩa nguồn đã gửi một “giá trị NULL”.

**Nguyên tắc cốt lõi:** luôn trả lời **“giá trị có được ghi không?”** riêng với **“truy vấn trả về gì?”** và **“giao diện hiển thị thế nào?”**.

## 2. Từ điển khái niệm dùng xuyên suốt

| Tình trạng | Cấp độ | Có giá trị thực được ghi không? | Ý nghĩa |
| --- | --- | --- | --- |
| **Không có điểm (no point)** | Một sensor và một mốc thời gian dự kiến | Không | Có thể nguồn không đo, không gửi, ghi thất bại, đến muộn hoặc query chọn sai phạm vi. |
| **Thiếu field (field absent)** | Một điểm có các field khác | Không có giá trị của field đó | Ví dụ có battery_v nhưng thiếu temperature_c. |
| **Chuỗi rỗng (empty string)** | Field kiểu string | **Có** | Giá trị chính xác là chuỗi dài 0 ký tự, viết thành hai dấu nháy kép trong line protocol. |
| **Chuỗi toàn khoảng trắng** | Field kiểu string | **Có** | "   " khác với ""; có thể bị giao diện hay bước chuẩn hóa cắt mất. |
| **Chuỗi chữ "null" hoặc "NULL"** | Field kiểu string | **Có** | Là văn bản, không phải SQL NULL. |
| **NULL trong kết quả** | Cột/biểu thức của engine query | Không nhất thiết | Giá trị chưa xác định ở hàng kết quả; có thể do field thiếu hoặc phép biến đổi truy vấn. |
| **0, 0.0** | Field số | **Có** | Số không hợp lệ hay hợp lệ tùy nghiệp vụ, nhưng vẫn là dữ liệu có thật. |
| **false** | Field boolean | **Có** | Trạng thái sai/tắt, không phải giá trị vắng mặt. |
| **Giá trị được điền (imputed)** | Kết quả phân tích | Có nguồn gốc **suy diễn** | Ví dụ thay NULL bằng 0, lấy giá trị trước hay nội suy; phải được đánh dấu khác raw. |

Đối với phép đo định kỳ, **không có điểm** có thể là một chỉ số chất lượng dữ liệu. Đối với sự kiện như “cửa mở” hoặc “đăng nhập thất bại”, không có event có thể hoàn toàn bình thường. Không thể suy ra sự cố từ một ô trống mà không biết hợp đồng dữ liệu.

### 2.1. Có hàng nhưng thiếu cột khác với không có hàng

Xét bảng kết quả lý tưởng hóa:

| time (UTC) | device | temperature_c | status_text |
| --- | --- | ---: | --- |
| 10:00:00 | th-07 | 25.3 | NULL |
| 10:00:10 | th-07 | NULL | "" |
| 10:00:20 | th-07 | *(không có hàng)* | *(không có hàng)* |

Đây là **cách trình bày khái niệm**. Ở InfluxDB, hình dạng thực tế phụ thuộc ngôn ngữ query: Flux từ bucket 2.x thường có **một hàng cho mỗi field trong cặp _field/_value**; SQL 3.x hoặc InfluxQL SELECT nhiều field có thể thể hiện các field bằng nhiều cột trong một hàng. Không nên suy rằng mọi API trả về bảng đúng như minh họa.

## 3. InfluxDB line protocol biểu diễn được những gì?

Giả sử một hệ thống ghi sự kiện từ thiết bị th-07. Để minh họa rõ, dùng tag **variant** có ba giá trị cố định trong môi trường lab:

~~~text
device_events,device=th-07,variant=empty kind="heartbeat",message=""
device_events,device=th-07,variant=missing kind="heartbeat"
device_events,device=th-07,variant=filled kind="heartbeat",message="retry"
~~~

Mỗi dòng là một điểm có **measurement** device_events, các **tags** device/variant và ít nhất một **field** là kind. Chúng cố ý **bỏ timestamp**, để máy chủ gắn thời điểm tiếp nhận khi chạy lab. Tag variant phục vụ thí nghiệm so sánh, **không** phải khuyến nghị thêm nhãn khác nhau theo từng request trong production.

| variant | Field kind | Field message | Ý nghĩa |
| --- | --- | --- | --- |
| empty | "heartbeat" | **""** | message tồn tại với giá trị string rỗng. |
| missing | "heartbeat" | **không có key message trong line protocol** | Điểm có dữ liệu khác, nhưng message không được ghi. |
| filled | "heartbeat" | **"retry"** | message tồn tại với chuỗi không rỗng. |

Với các field string, giá trị được đặt trong **dấu nháy kép**. Các dòng sau có nghĩa khác nhau:

~~~text
# Hợp lệ về ý tưởng kiểu dữ liệu: string rỗng, string chữ NULL, số 0, boolean false
device_events,device=th-07 message=""
device_events,device=th-07 message="NULL"
device_events,device=th-07 retry_count=0i
device_events,device=th-07 healthy=false
~~~

Các dòng bắt đầu bằng dấu # trong code block chỉ là chú thích giải thích, **không đưa dòng chú thích vào payload ghi**. Bốn dòng dữ liệu không có timestamp nên được dùng riêng lẻ trong thử nghiệm; nếu cùng measurement, tag set và timestamp do server sinh trùng, kết quả có thể phụ thuộc hành vi ghép điểm của engine. Lab ba biến thể ở trên tránh nhầm nhờ tag set khác nhau.

### 3.1. Vì sao không gửi trực tiếp NULL?

**Line protocol không có literal NULL cho giá trị field.** Một dòng như:

~~~text
# Sai: không phải cách biểu diễn giá trị null
device_events,device=th-07 message=NULL

# Sai: field bị bỏ giá trị
device_events,device=th-07 message=
~~~

không biểu diễn SQL NULL hợp lệ. Nếu viết **message="NULL"**, đó là string bốn ký tự. Khi nguồn có **JSON null**, một parser hoặc ứng dụng trung gian cần quyết định **bỏ field**, ghi nhãn trạng thái bổ sung, từ chối điểm hay xử lý riêng; không thể ánh xạ null một cách ngây thơ thành cú pháp field của line protocol.

**Bắt buộc có ít nhất một field có giá trị hợp lệ** để hình thành điểm ghi. Nếu payload chỉ có measurement/tags mà không còn field nào sau lọc, điểm không thể dùng như một “bản ghi toàn NULL”.

### 3.2. Empty string là kiểu string, không phải tag rỗng

Ví dụ **message=""** ở trên là **string field**. Tag dùng cú pháp khác field và mang ý nghĩa định danh/index. Không lấy cách viết string field rồi áp vào tag, cũng không dựa vào tag value rỗng như tín hiệu “unknown”: quy tắc parser, chuẩn hóa và lập chỉ mục khác nhau theo thế hệ InfluxDB.

Nếu cần phân loại “không cung cấp nguồn”, “đã cung cấp nhưng rỗng” và “có nội dung”, nên dùng **field trạng thái riêng** có giá trị hữu hạn như message_state="missing", "empty", "present", hoặc lưu trạng thái này tại lớp ứng dụng nếu nghiệp vụ yêu cầu. Đừng tự thay missing bằng chuỗi rỗng để tiện hiển thị rồi đánh mất thông tin ban đầu.

### 3.3. Không nhầm kiểu dữ liệu

Ba cách ghi này khác nhau hoàn toàn:

~~~text
sensor,device=th-07 temperature_c=0.0
sensor,device=th-07 available=false
sensor,device=th-07 status_text=""
~~~

- temperature_c=0.0 là float có giá trị 0, có thể là nhiệt độ hợp lệ.
- available=false là boolean thể hiện trạng thái “không sẵn sàng”.
- status_text="" là string field đã được ghi nhưng không chứa ký tự.

Nếu một field ban đầu là số, việc ghi lại cùng field bằng **" "** hoặc **""** có thể gây xung đột kiểu/schema. Hãy giữ field đo là kiểu số, đưa mô tả lỗi/quality vào **field khác**, thay vì đổi kiểu số thành chuỗi để “báo không đo được”.

### 3.4. Bỏ field trong lần ghi sau không đồng nghĩa xóa giá trị cũ

Giả sử trước đó đã ghi message="ok", rồi một hệ thống ghi điểm với **cùng measurement + tags + timestamp** chỉ chứa field kind. Đừng coi sự thiếu message ở request sau là lệnh xóa message cũ. Quy tắc hợp nhất điểm, ghi đè field và xử lý trùng khóa phụ thuộc engine/phiên bản. Muốn xóa/chỉnh dữ liệu phải dùng quy trình dữ liệu đúng phiên bản; **không dùng omission như phép DELETE**.

## 4. Phân biệt ba tầng: nguồn, lưu trữ và kết quả truy vấn

~~~mermaid
flowchart TD
    A["Nguồn gửi message rỗng, không gửi message, hoặc gửi JSON null"] --> B["Parser / Telegraf / ứng dụng"]
    B --> C["Line protocol: field hiện diện hoặc bị bỏ"]
    C --> D["InfluxDB: các điểm thực sự đã được chấp nhận"]
    D --> E["Truy vấn raw"]
    E --> F["Pivot / join / aggregate / gap-fill"]
    F --> G["Kết quả: chuỗi rỗng, NULL, không có hàng hoặc giá trị được điền"]
    G --> H["Dashboard / alert / API consumer"]
~~~

**Tầng nguồn:** với JSON, ba payload sau khác nhau:

~~~json
{"device":"th-07","message":""}
{"device":"th-07"}
{"device":"th-07","message":null}
~~~

Payload thứ nhất chứa key với chuỗi rỗng; thứ hai **không có key**; thứ ba **có key nhưng giá trị JSON null**. Nếu công cụ ingest chuyển cả thứ hai và thứ ba thành **bỏ field**, không thể khôi phục được sự khác nhau chỉ bằng cách truy vấn InfluxDB. Khi ứng dụng cần phân biệt, parser phải tạo một **presence indicator** hoặc trạng thái gốc.

**Tầng lưu trữ:** InfluxDB lưu các field được ghi; không tự tạo một giá trị NULL vật lý cho mọi field còn thiếu ở mọi timestamp dự kiến. Schema cũng không tự biết toàn bộ cảm biến hoặc toàn bộ thời điểm đáng lẽ phải có dữ liệu.

**Tầng query:** InfluxQL, Flux và SQL có cách biểu diễn kết quả khác nhau; NULL có thể chỉ xuất hiện sau pivot, join hoặc aggregate. Một dashboard có thể biến NULL thành chuỗi rỗng hoặc 0 khi render. Vì vậy, khi debug phải kiểm tra **kết quả raw trước các phép biến đổi**.

## 5. Bản đồ tương thích theo thế hệ InfluxDB

| Vấn đề | InfluxDB 1.x | InfluxDB OSS 2.x | InfluxDB 3 Core |
| --- | --- | --- | --- |
| Ngôn ngữ chủ đạo trong bài | **InfluxQL** | **Flux** (có InfluxQL compatibility với DBRP mapping) | **SQL**, có InfluxQL; **không hỗ trợ Flux** |
| Hình dạng dữ liệu raw phổ biến | SELECT nhiều field tạo nhiều cột theo thời gian; ô field không có giá trị có thể hiện null | Dữ liệu dài dạng **_field / _value**, chỉ có hàng cho field thực có; pivot để ghép thành cột | Bảng gồm **time**, tag columns, field columns |
| Chuỗi rỗng string | Giá trị string hợp lệ, khác null | Giá trị string trong _value, khác null | Giá trị string, khác SQL NULL |
| Dò thiếu field | So sánh field được chọn với các field khác/cùng time; COUNT(field); cần inventory | Lọc theo _field; dùng **pivot**, **exists** và inventory | **IS NULL**, **COUNT(field)**, kết hợp inventory/lịch kỳ vọng |
| Cửa sổ không có điểm | GROUP BY time và fill theo điều kiện hỗ trợ | aggregateWindow/createEmpty, các lưu ý về empty tables | DATE_BIN hoặc DATE_BIN_GAPFILL tùy mục tiêu |
| Cần nhớ | Không mặc định có đủ cú pháp SQL tiêu chuẩn | **fill()** không tự sinh timestamp chưa có | SQL NULL hoạt động theo logic ba trị; DATE_BIN không tự sinh bucket thiếu |

Không áp một mẹo của Flux vào InfluxDB 3, hoặc viết **WHERE field IS NULL** như SQL để dùng nguyên xi trong InfluxQL 1.x. Các phiên bản InfluxDB Cloud/Enterprise có thể cung cấp tính năng, giới hạn và API khác; khi áp dụng production cần tra tài liệu của đúng sản phẩm/bản phát hành.

## 6. InfluxDB 1.x: giá trị không được ghi và kết quả InfluxQL

Giả sử bạn có InfluxDB **1.x** tự quản, database **iot** đã tồn tại, máy chủ HTTP trên cổng mặc định 8086. Lab ba biến thể đã nêu có thể ghi bằng Bash/cURL:

~~~bash
curl --request POST \
  "http://localhost:8086/write?db=iot&precision=ns" \
  --header "Content-Type: text/plain; charset=utf-8" \
  --data-binary @- <<'EOF'
device_events,device=th-07,variant=empty kind="heartbeat",message=""
device_events,device=th-07,variant=missing kind="heartbeat"
device_events,device=th-07,variant=filled kind="heartbeat",message="retry"
EOF
~~~

Đây là cú pháp shell kiểu Bash. Một server 1.x có auth sẽ cần thông tin xác thực theo cấu hình. **HTTP 204** là phản hồi thường gặp cho write thành công; vẫn phải query đọc lại.

### 6.1. Xem raw trước khi kết luận

~~~sql
SELECT "kind", "message"
FROM "device_events"
WHERE time >= now() - 15m
  AND "device" = 'th-07'
~~~

Khi query trả về dữ liệu phù hợp, kết quả có thể cho thấy dòng kind có mặt nhưng message là **null** tại điểm mang variant=missing; chuỗi rỗng ở variant=empty có thể hiển thị như một ô trắng. Cách định dạng cụ thể phụ thuộc CLI/API/UI và cách kết hợp các series theo tags. Để xác định đúng một trường hợp, lọc riêng tag:

~~~sql
SELECT "kind", "message"
FROM "device_events"
WHERE time >= now() - 15m
  AND "variant" = 'missing'
~~~

Nếu chỉ chọn **message**, query có thể **không có hàng** ở mốc chỉ ghi kind. Vì vậy **SELECT message** và **SELECT kind, message** có thể trông khác nhau, dù dữ liệu gốc như nhau.

### 6.2. Đếm và lọc chuỗi rỗng

~~~sql
SELECT COUNT("message") AS "message_values"
FROM "device_events"
WHERE time >= now() - 15m
GROUP BY "variant"
~~~

**COUNT("message")** đếm các giá trị của field message được quan sát, bao gồm chuỗi rỗng được lưu; nó không đếm mọi sự kiện chỉ có kind. Kết quả của một group không có field message có thể phụ thuộc hình dạng series/khả năng query trả group rỗng, nên không dùng việc group biến mất để khẳng định device chưa tồn tại. Muốn biết sự kiện có mặt hay không, có thể đếm một field bắt buộc như **kind**.

Để tìm chuỗi rỗng thật sự:

~~~sql
SELECT "message"
FROM "device_events"
WHERE time >= now() - 15m
  AND "message" = ''
~~~

Đây là điều kiện so sánh với **empty string**, **không** phải phép so sánh với NULL. InfluxQL không có đầy đủ cú pháp SQL chuẩn; khi cần rà soát missing toàn diện, sử dụng truy vấn có field bắt buộc và đối chiếu danh sách expected events/sensors ở tầng phân tích, không dựa vào một câu SQL IS NULL không được InfluxQL hỗ trợ giống engine SQL.

### 6.3. Điền NULL của cửa sổ không phải NULL được ghi

~~~sql
SELECT COUNT("kind")
FROM "device_events"
WHERE time >= now() - 1h
  AND time < now()
GROUP BY time(5m)
fill(null)
~~~

Trong InfluxQL, **GROUP BY time** sinh các cửa sổ dựa trên dữ liệu và phạm vi truy vấn; **fill(null)** biểu diễn cửa sổ không có dữ liệu theo ngữ nghĩa query. Với các hàm aggregate như COUNT, hình dạng/cách thể hiện bucket rỗng có thể khác với MEAN hoặc LAST; cần xem kết quả cụ thể. Nếu **toàn bộ khoảng** không có điểm, fill không bảo đảm sinh ra đầy đủ các hàng thời gian. Nó không tạo bản ghi NULL trong measurement.

## 7. InfluxDB OSS 2.x: Flux phân biệt absence và empty string

Giả sử InfluxDB **OSS 2.x** có organization **training**, bucket **iot_raw**, token có quyền ghi và đọc, server tại http://localhost:8086. Câu lệnh Bash dưới đây ghi ba trường hợp:

~~~bash
curl --request POST \
  "http://localhost:8086/api/v2/write?org=training&bucket=iot_raw&precision=ns" \
  --header "Authorization: Token $INFLUX_TOKEN" \
  --header "Content-Type: text/plain; charset=utf-8" \
  --data-binary @- <<'EOF'
device_events,device=th-07,variant=empty kind="heartbeat",message=""
device_events,device=th-07,variant=missing kind="heartbeat"
device_events,device=th-07,variant=filled kind="heartbeat",message="retry"
EOF
~~~

Đặt biến môi trường **INFLUX_TOKEN** trước khi chạy; bảo vệ token như bí mật. Những dòng không có timestamp nhận thời gian do server ghi. Query trong Data Explorer hoặc API query của **2.x**.

### 7.1. Truy vấn raw theo field để quan sát sự vắng mặt

~~~flux
from(bucket: "iot_raw")
  |> range(start: -15m)
  |> filter(fn: (r) =>
    r._measurement == "device_events" and
    r.device == "th-07" and
    r._field == "message"
  )
  |> keep(columns: ["_time", "device", "variant", "_field", "_value"])
~~~

Kết quả chỉ chứa hai biến thể có message **đã được ghi**: empty và filled. Với biến thể missing, Flux không cần sinh một hàng _field="message", _value=null, bởi **không có điểm giá trị message**. Nếu người dùng chỉ nhìn truy vấn này, họ có thể nhầm rằng variant=missing chưa có event; thực tế nó vẫn có field kind.

Tìm riêng **string rỗng**:

~~~flux
from(bucket: "iot_raw")
  |> range(start: -15m)
  |> filter(fn: (r) =>
    r._measurement == "device_events" and
    r._field == "message" and
    r._value == ""
  )
~~~

Đây là biểu thức so sánh string rỗng thật, không phát hiện field absent.

### 7.2. Dùng pivot và exists để phân loại từng sự kiện

Vì **kind** luôn có mặt trong cả ba điểm và cùng là string với message, có thể pivot hai field thành cột và phân loại:

~~~flux
from(bucket: "iot_raw")
  |> range(start: -15m)
  |> filter(fn: (r) =>
    r._measurement == "device_events" and
    (r._field == "kind" or r._field == "message")
  )
  |> group(columns: ["device", "variant"])
  |> pivot(
    rowKey: ["_time"],
    columnKey: ["_field"],
    valueColumn: "_value"
  )
  |> map(fn: (r) => ({
    r with message_state:
      if exists r.message then
        (if r.message == "" then "EMPTY" else "NON_EMPTY")
      else
        "ABSENT"
  }))
~~~

Ý nghĩa:

- **group** gom dữ liệu theo nguồn và variant trong ví dụ này.
- **pivot** chuyển các hàng có _field=kind/message thành các cột kind/message cho cùng mốc thời gian.
- **exists r.message** kiểm tra field có giá trị khác null trong record sau biến đổi. Nếu field không có hoặc null, kết quả false; **"" vẫn được xem là một giá trị đang tồn tại**.
- Phân loại trả về **EMPTY**, **ABSENT**, **NON_EMPTY**. Trong lab có ba variant, đó cũng là ba kết quả mong đợi.

Không trộn các field khác kiểu dữ liệu vào pipeline pivot này một cách tùy tiện: nếu group ép nhiều dòng _value có kiểu khác nhau vào cùng bảng, Flux có thể gặp xung đột schema. Cần lọc đúng field và thiết kế lại query theo kiểu dữ liệu khi bổ sung metric số.

### 7.3. COUNT và fill trong Flux dễ gây hiểu nhầm

~~~flux
from(bucket: "iot_raw")
  |> range(start: -15m)
  |> filter(fn: (r) =>
    r._measurement == "device_events" and
    r._field == "message"
  )
  |> group(columns: ["variant"])
  |> count(column: "_value")
~~~

**count()** trên stream message đếm các hàng giá trị message hiện diện; empty string vẫn được tính. Variant **missing không có hàng message** nên có thể không xuất hiện thành group nào trong kết quả. Khi muốn tỷ lệ “event nào có message”, đếm **kind** làm mẫu số và message làm tử số, sau đó join/đối chiếu bằng nguồn định danh chứ không lấy riêng bảng message làm toàn bộ tập sự kiện.

Trong Flux, **fill(value: ...)** hoặc **fill(usePrevious: true)** chỉ thay **NULL trong các record đã tồn tại**, không tự tạo row/timestamp chưa có. **aggregateWindow(createEmpty: true)** có thể sinh empty tables cho cửa sổ rỗng, nhưng nhiều client hoặc selector không thể hiện thành các hàng trực quan. Để tìm khoảng mất hoàn toàn, cần lưới thời gian/heartbeat/inventory bổ sung.

Nguồn tra cứu phiên bản: [Flux exists](https://docs.influxdata.com/flux/v0/spec/operators/#exists), [Flux pivot](https://docs.influxdata.com/flux/v0/stdlib/universe/pivot/), [Flux fill](https://docs.influxdata.com/flux/v0/stdlib/universe/fill/).

## 8. InfluxDB 3 Core: SQL dùng IS NULL và CASE

Giả định **InfluxDB 3 Core** có database **iot_raw**, server tại http://localhost:8181, token phù hợp được cấu hình trong biến môi trường mà CLI hỗ trợ, và table **device_events** nhận ba điểm lab:

~~~bash
influxdb3 write --database iot_raw \
  'device_events,device=th-07,variant=empty kind="heartbeat",message=""'

influxdb3 write --database iot_raw \
  'device_events,device=th-07,variant=missing kind="heartbeat"'

influxdb3 write --database iot_raw \
  'device_events,device=th-07,variant=filled kind="heartbeat",message="retry"'
~~~

Database phải được tạo sẵn và token có quyền ghi. Nếu CLI cần tham số host/auth riêng, áp dụng theo cài đặt cụ thể. InfluxDB 3 Core dùng **SQL hoặc InfluxQL**, **không chạy Flux**.

### 8.1. Phân loại ba trạng thái trong SQL

~~~sql
SELECT
  time,
  device,
  variant,
  kind,
  message,
  CASE
    WHEN message IS NULL THEN 'ABSENT_OR_NULL'
    WHEN message = '' THEN 'EMPTY'
    ELSE 'NON_EMPTY'
  END AS message_state
FROM device_events
WHERE time >= now() - INTERVAL '15 minutes'
  AND device = 'th-07'
ORDER BY time DESC;
~~~

Kết quả dự kiến với đúng ba điểm của lab:

| variant | kind | message | message_state |
| --- | --- | --- | --- |
| empty | heartbeat | "" | EMPTY |
| missing | heartbeat | NULL | ABSENT_OR_NULL |
| filled | heartbeat | retry | NON_EMPTY |

Vì **không có literal NULL để ghi trực tiếp bằng line protocol**, SQL NULL ở variant=missing phản ánh **giá trị không có tại hàng hiện hữu**, không chứng minh nguồn có key với JSON null. Nếu pipeline từng phân biệt JSON null với key không tồn tại, thông tin ấy phải được lưu bằng field/trạng thái bổ sung thì mới truy ra được.

Trong SQL, **message = NULL** không phải cách tìm NULL; phải dùng **IS NULL**. Tương tự, **message <> ''** chỉ trả những hàng có message khác rỗng và khác NULL theo logic ba trị; NULL không tự tham gia vào phép so sánh bằng/khác như giá trị string.

### 8.2. COUNT(*) khác COUNT(message)

~~~sql
SELECT
  variant,
  COUNT(*) AS event_rows,
  COUNT(message) AS present_message_rows,
  SUM(CASE WHEN message = '' THEN 1 ELSE 0 END) AS empty_message_rows
FROM device_events
WHERE time >= now() - INTERVAL '15 minutes'
  AND device = 'th-07'
GROUP BY variant
ORDER BY variant;
~~~

Trong SQL:

- **COUNT(*)** đếm tất cả hàng trả về, kể cả hàng message NULL.
- **COUNT(message)** chỉ đếm hàng có message **không NULL**, **bao gồm ""**.
- **SUM(CASE WHEN message = '' THEN 1 ELSE 0 END)** đếm chính xác hàng có message empty string (theo định nghĩa chuỗi rỗng, không tự coi chuỗi toàn khoảng trắng là rỗng).

Nếu toàn bộ hàng biến mất do lọc time, retention hoặc sensor chưa từng gửi, không có hàng nào để **IS NULL** nhận diện. Cần có nguồn **expected sensor/event/slot** bên ngoài để dò một đối tượng hoàn toàn vắng mặt.

### 8.3. Dùng COALESCE để trình bày mà không làm hỏng nguồn

~~~sql
SELECT
  time,
  device,
  message,
  COALESCE(message, '[missing]') AS display_message,
  CASE
    WHEN message IS NULL THEN 'ABSENT_OR_NULL'
    WHEN message = '' THEN 'EMPTY'
    ELSE 'NON_EMPTY'
  END AS quality_state
FROM device_events
WHERE time >= now() - INTERVAL '15 minutes';
~~~

**COALESCE(message, '[missing]')** chỉ thay NULL thành chữ hiển thị trong kết quả; nó **không thay đổi dữ liệu gốc** trong table. Nếu viết **COALESCE(message, '')**, hai tình trạng NULL và chuỗi rỗng sẽ trông như nhau trên dashboard. Chỉ làm vậy nếu đặc tả hiển thị chủ động muốn gộp hai tình trạng và vẫn giữ **quality_state** để audit.

Nguồn tra cứu phiên bản: [InfluxDB 3 Core – SQL reference](https://docs.influxdata.com/influxdb3/core/reference/sql/), [InfluxDB 3 Core – Query data](https://docs.influxdata.com/influxdb3/core/query-data/).

## 9. Cùng một câu hỏi, ba cách nhìn dữ liệu

Giả sử cần trả lời: **“Trong 15 phút, có bao nhiêu event heartbeat, bao nhiêu event có message, bao nhiêu message rỗng?”**

| Mục tiêu | InfluxDB 1.x | InfluxDB OSS 2.x | InfluxDB 3 Core |
| --- | --- | --- | --- |
| Tìm event có dữ liệu | Query field **kind** hoặc field bắt buộc bằng InfluxQL | Flux lọc **_field == "kind"** | SQL **COUNT(*)** trên table event |
| Đếm message đã ghi | **COUNT("message")** | Flux filter **_field == "message"**, sau đó **count** | SQL **COUNT(message)** |
| Tìm message rỗng | **WHERE "message" = ''** | **r._value == ""** trên field message | **WHERE message = ''** |
| Tìm event có field thiếu | SELECT kind/message và đối chiếu/tách theo tags | Pivot + **exists r.message** | **WHERE message IS NULL** |
| Tìm sensor hoàn toàn im lặng | Cần inventory/heartbeat | Cần inventory/heartbeat | Cần inventory/heartbeat |

Quan trọng: **các truy vấn không mặc nhiên có cùng hình dạng output**. InfluxQL 1.x trả series; Flux trả tables theo group key; SQL trả rows/columns. Để so sánh số liệu, hãy chuẩn hóa kết quả về một hợp đồng chung như:

~~~text
timestamp_utc, device, event_id/variant,
message_state = ABSENT | EMPTY | NON_EMPTY,
raw_message, has_observation, source_version
~~~

**Không sử dụng message="" làm mặc định cho mọi field thiếu** trước khi tính completeness. Việc đó khiến các chỉ số “có dữ liệu” tăng sai và che lỗi thu thập.

## 10. Giá trị NULL xuất hiện từ biến đổi query như thế nào?

### 10.1. Pivot: tạo ô NULL khi field không có

Trong OSS 2.x, một điểm có **kind** nhưng không có **message** có thể chỉ sinh hàng Flux cho kind. **pivot** ghép các field lên cùng timestamp và bổ sung một cột message không có giá trị tương ứng. Khi truy vấn pivot trả NULL, đó là một **ô kết quả** đại diện cho field bị thiếu, không phải bằng chứng InfluxDB đã lưu literal NULL.

Trong 3.x SQL, cột message của hàng có kind có thể là NULL một cách tự nhiên do schema của table. Nhưng điều đó vẫn không cho biết nguồn gửi key message với JSON null hay bỏ key hoàn toàn, trừ khi ghi thêm trạng thái.

### 10.2. Join: NULL có thể do không tìm được bản ghi tương ứng

Giả sử một bảng inventory chứa sensor **th-07**, **th-08** và **th-09**, còn bảng dữ liệu chỉ có th-07, th-08. Khi một công cụ phân tích dùng **LEFT JOIN**, các cột đo của th-09 sẽ là NULL. Đây là **NULL do join**, có ý nghĩa “không có bản ghi phù hợp ở phía phải”; không thể suy từ đó “th-09 từng gửi một phép đo null”.

Ngược lại, **INNER JOIN** sẽ làm th-09 biến mất hoàn toàn, dù nó đang là cảm biến quan trọng phải được giám sát. Để phát hiện sensor im lặng, cần inventory làm tập gốc và bảo tồn các hàng không match.

### 10.3. Aggregate và cửa sổ trống

Query trung bình phút với 0 mẫu không thể tự suy ra trung bình thật của phút ấy. Một engine có thể bỏ bucket, một engine trả hàng có **mean = NULL**, hoặc một layer trình bày biến NULL thành 0 theo cấu hình.

- **InfluxQL 1.x:** GROUP BY time(...) và **fill(null/none/previous/linear)** có hành vi riêng; fill không bảo đảm tạo series nếu toàn khoảng không có dữ liệu.
- **Flux OSS 2.x:** **aggregateWindow(..., createEmpty: true)** có thể tạo empty tables cho hàm aggregate, nhưng **fill()** không sinh các timestamp mới; selector có thể bỏ empty tables.
- **InfluxDB 3 Core SQL:** **DATE_BIN** chỉ tạo bucket có dữ liệu; **DATE_BIN_GAPFILL** có thể sinh bucket thiếu khi query thỏa ràng buộc thời gian, từ đó giá trị aggregate thường NULL cho cửa sổ không có dữ liệu. **INTERPOLATE** hoặc **LOCF** là các bước **ước lượng** theo ngữ nghĩa query.

Không dùng hàm fill để “chứng minh” đã khôi phục dữ liệu gốc. Một điểm được tính từ các điểm xung quanh vẫn có **quality=estimated**, không trở thành phép đo của sensor.

## 11. Số liệu bị sai thế nào nếu trộn NULL, empty và 0?

Xét cảm biến nhiệt độ phải đo **6 lần trong một phút**, thực tế chỉ gửi bốn phép đo:

| Mốc dự kiến | Giá trị raw | Ghi chú |
| --- | --- | --- |
| 10:00:00 | 24,0 °C | Có mẫu. |
| 10:00:10 | 25,0 °C | Có mẫu. |
| 10:00:20 | *(không có điểm)* | Mất phép đo. |
| 10:00:30 | 26,0 °C | Có mẫu. |
| 10:00:40 | *(không có điểm)* | Mất phép đo. |
| 10:00:50 | 25,0 °C | Có mẫu. |

**Mean các mẫu thực** = (24 + 25 + 26 + 25) / 4 = **25,0 °C**.

Nếu ứng dụng tự điền hai điểm vắng bằng **0**, mean sai thành (24 + 25 + 0 + 26 + 0 + 25) / 6 = **16,67 °C**. Nếu giữ giá trị cũ thì kết quả khác nữa; nội suy tuyến tính tạo kết quả ước lượng, nhưng không thể chắc rằng sensor thực sự đã đo được điểm ấy.

**Coverage** = 4 / 6 = **66,7%**; không thể nói chuỗi phút ấy “đầy đủ” chỉ vì biểu đồ đã fill được sáu giá trị. Với các cửa sổ mà **100% dữ liệu thô mất**, ngay cả một câu query mean cũng không thể phân biệt sensor không đo với nguồn chưa từng tồn tại nếu không có inventory.

### 11.1. COUNT, NULL và chuỗi rỗng

Trong SQL tiêu chuẩn và SQL 3.x, **COUNT(*)** đếm hàng, **COUNT(field)** bỏ qua NULL nhưng vẫn tính field string rỗng. Trong InfluxQL, **COUNT("field")** đếm giá trị hiện diện của field đó; trong Flux raw, **count(column: "_value")** đếm các giá trị trên stream đã lọc _field. Do đó:

- Với field bắt buộc của event, **COUNT(kind)** có thể là số event quan sát.
- Với field message tùy chọn, **COUNT(message)** là số event có giá trị message, **kể cả ""**.
- Muốn đếm **message có nội dung**, còn phải loại empty string và có thể loại cả chuỗi chỉ có whitespace theo chính sách.

Không dùng **COUNT(message) = COUNT(event)** như bằng chứng mọi message đều có nội dung.

### 11.2. Null propagation và logic ba trị

SQL dùng ba trị logic: **TRUE**, **FALSE**, **UNKNOWN**. Một phép so sánh với NULL (ví dụ message = '') không trả TRUE đối với NULL. Do đó bộ lọc **WHERE message <> ''** cũng **không** bao gồm hàng có message NULL. Muốn chọn cả hàng message NULL lẫn message rỗng:

~~~sql
SELECT time, device, message
FROM device_events
WHERE message IS NULL OR message = '';
~~~

Đây là **SQL cho InfluxDB 3**; không mang nguyên câu lệnh sang InfluxQL 1.x. Khi sử dụng trên dữ liệu thật cần bổ sung **time range** để tránh quét quá rộng và tôn trọng giới hạn truy vấn lịch sử của 3 Core.

### 11.3. Dữ liệu sensor loại số không nên có empty string

Một cảm biến có **temperature_c** kiểu số: khi không đo được, gửi **quality=unavailable** hoặc bỏ temperature_c nhưng giữ heartbeat/quality, tùy hợp đồng dữ liệu. Không ghi temperature_c="" hay temperature_c="NaN" như string tùy tiện: điều đó đổi kiểu field và phá thống kê mean/min/max, hoặc có thể gây lỗi schema khi ghi.

Trong dashboard, hiển thị **N/A**, **missing**, hoặc **stale** theo chính sách, chứ không gán 0 °C. Nếu 0 °C thực sự được đo, giữ nguyên số 0 và quality=observed.

## 12. Thiết kế hợp đồng dữ liệu để giữ được ngữ nghĩa nguồn

Một sự kiện có thể có **message** là trường tùy chọn. Khi cần phân biệt ba trạng thái ở **lớp nguồn JSON**, phải thiết kế sớm:

| Payload nguồn | Ý nghĩa nghiệp vụ | Giá trị nên ghi vào InfluxDB |
| --- | --- | --- |
| message không có key | Producer không gửi thuộc tính | Bỏ message; thêm **message_state="not_provided"** nếu cần theo dõi. |
| message: null | Producer gửi trạng thái “không xác định/không áp dụng” | Bỏ message; thêm **message_state="source_null"** nếu cần phân biệt. |
| message: "" | Có key, nội dung rỗng | Ghi message=""; nếu cần, thêm **message_state="empty"**. |
| message: "retry" | Có nội dung | Ghi message="retry"; nếu cần, thêm **message_state="present"**. |
| message: "   " | Chứa khoảng trắng | Giữ nguyên hoặc chuẩn hóa theo contract; nếu trim thì ghi nhận quy tắc đó. |

**message_state** là field string hữu hạn giá trị trong ví dụ; có thể cân nhắc tag nếu cần lọc/nhóm thường xuyên, nhưng không biến request_id hoặc payload tự do thành tag vì sẽ tăng cardinality trên 1.x/2.x. Với trạng thái bắt buộc phân biệt, nguồn/pipeline phải chịu trách nhiệm xác định; **truy vấn sau này không tự khôi phục được điều parser đã loại bỏ**.

### 12.1. Cách đặt schema cho metrics, cảm biến và sự kiện

**Metrics số:** time, host/service tags, field số như cpu_usage, request_total; khi không có mẫu không gửi số 0 giả. Có thể thêm **up**, **quality_code** hoặc heartbeat riêng. Counter bằng 0 và “không có counter” là hai tình huống khác nhau.

**Cảm biến:** time là thời điểm đo tại nguồn, sensor/site tags, temperature_c/humidity_pct fields; trường quality string/boolean cho trạng thái sensor nếu cần. Khi sensor mất kết nối, phải đo freshness và coverage, không dựa vào LAST(temperature_c) đơn độc vì LAST có thể là mẫu quá cũ.

**Sự kiện:** time là lúc event xảy ra, event_type và nguồn trong tag nếu ổn định, message/payload và trạng thái message trong field. Không có event trong 5 phút thường không có nghĩa “mất dữ liệu”; nếu cần giám sát producer, dùng heartbeat hoặc sequence ID riêng.

### 12.2. Không nhầm giữa timestamp bị thiếu và field bị thiếu

**Timestamp bị bỏ trong line protocol** thường khiến máy chủ gắn **thời điểm nhận**, không giống field bị bỏ (không có giá trị field). Nếu nguồn có event time nhưng parser bỏ timestamp, query có thể thấy điểm ở thời gian khác, trông như “không có dữ liệu” tại thời điểm cần tìm. Luôn kiểm tra UTC, precision (ns/us/ms/s), đồng hồ nguồn và time range trước khi kết luận NULL/missing.

## 13. Telegraf và đường ingest: nơi chuỗi rỗng có thể biến mất

Telegraf có các **input plugins** và **data formats** khác nhau (JSON, JSON v2, line protocol, v.v.), cùng **processors** và **outputs**. Cùng một JSON đầu vào, parser có thể chuyển đổi key vắng mặt hoặc null theo cách khác nhau; processors có thể đổi tên/loại field; output có thể bỏ field không phù hợp trước khi gửi. Vì vậy **đọc payload nguồn chưa đủ** để biết dữ liệu thực sự đã ghi.

Quy trình kiểm tra:

1. Lấy một bộ payload nhỏ gồm **message vắng mặt**, **message=null**, **message=""** và **message có nội dung**; giữ nguyên nguồn để đối chiếu.
2. Kiểm tra cấu hình parser và processor: field nào được chọn, ràng buộc kiểu, có trim string, rename, default hoặc drop rỗng không?
3. Dùng **telegraf --config telegraf.conf --test** để xem metric thu thập đã được diễn giải ra sao. **--test** kiểm tra input và in dữ liệu, **không ghi tới output**.
4. Dùng **telegraf --config telegraf.conf --once** để thực hiện một lần thu thập có ghi tới output, rồi query raw trong InfluxDB.
5. So bộ dữ liệu đã nhận với expected contract; kiểm tra log lỗi parse/write, token, bucket/database, tag set, time precision, retention.

Ví dụ output cho **OSS 2.x**:

~~~toml
[[outputs.influxdb_v2]]
  urls = ["http://localhost:8086"]
  token = "$INFLUX_TOKEN"
  organization = "training"
  bucket = "iot_raw"
~~~

Trong cấu hình Telegraf, cú pháp lấy biến môi trường có thể dùng **$INFLUX_TOKEN** hoặc **${INFLUX_TOKEN}** tùy ngữ cảnh parser/runtime; đảm bảo đã export biến và kiểm tra bằng --test/--once, không để token thực trong file. **Lưu ý:** đoạn trên chỉ thể hiện **output**, chưa phải một telegraf.conf hoàn chỉnh; cần input phù hợp với định dạng của nguồn.

Với **InfluxDB 3 Core** và Telegraf có plugin native tương ứng, output **influxdb_v3** sử dụng **database** thay vì cặp **organization/bucket** của OSS 2.x:

~~~toml
[[outputs.influxdb_v3]]
  urls = ["http://localhost:8181"]
  token = "$INFLUX_TOKEN"
  database = "iot_raw"
~~~

Nếu chạy trên 1.x, phải dùng output phù hợp với 1.x; nếu dùng API compatibility trên 3.x, cần kiểm tra cách ánh xạ organization/bucket vào database. Các ví dụ là minh họa **đúng họ sản phẩm**, không giả định plugin, URL hoặc quyền sẵn có trên mọi bản.

## 14. Kiểm soát chất lượng dữ liệu và cảnh báo

Một hệ thống bền vững cần đo **presence**, **freshness**, **completeness** và **giá trị** theo các chỉ số khác nhau.

| Chỉ số | Cách tính/ý nghĩa | Vì sao không được gộp với NULL/empty |
| --- | --- | --- |
| **Point availability** | Tỷ lệ mốc dự kiến có ít nhất một điểm hợp lệ | Không có điểm hoàn toàn khác field string rỗng. |
| **Field completeness** | Số điểm có field đích / số điểm có field bắt buộc | Empty string có thể tính là “field hiện diện” nhưng không có nội dung. |
| **Content completeness** | Số message có nội dung theo contract / số event cần message | message="" không đạt “có nội dung”; NULL và missing cũng vậy. |
| **Freshness** | Thời gian hiện tại trừ timestamp của mẫu mới nhất hợp lệ | LAST vẫn có thể trả một giá trị cũ nếu sensor đã im lặng. |
| **Ingest success** | Số lần ghi thành công/lỗi, retry, thời gian trễ | COUNT điểm trong DB không đồng nghĩa COUNT request đã gửi. |
| **Data quality** | Tỷ lệ đúng kiểu, đúng đơn vị, timestamp, không lỗi parse | Một giá trị 0/false hợp lệ không được tính là missing. |

Ví dụ SLA:

- Với cảm biến gửi mỗi 10 giây, cảnh báo **no-data** khi không có điểm mới hợp lệ hơn 40–60 giây, có xét jitter và thời gian bảo trì.
- Cảnh báo **low field completeness** nếu trong cửa sổ 5 phút đã đóng, có đủ heartbeat nhưng ít hơn 95% điểm có temperature_c.
- Cảnh báo **empty message rate** nếu tỷ lệ message="" tăng bất thường trong loại event mà message bắt buộc phải có nội dung.
- Cảnh báo **schema errors** khi nguồn bắt đầu gửi temperature_c thành chuỗi hoặc JSON null bị parser làm mất cả điểm.

Cảnh báo **sensor im lặng** không thể chỉ dựa vào query field temperature_c: nếu field đó không có dữ liệu, query có thể trả rỗng. Cần danh sách sensor dự kiến/heartbeat ở tầng giám sát; đừng kết luận “không lỗi” vì query không có dòng bất thường.

## 15. Runbook xử lý khi biểu đồ hiện một ô trống

**Bước 1 — Xác định tình trạng nhìn thấy:** ô trắng, chữ NULL, số 0, đường biểu đồ đứt, không có row hay chuỗi rỗng? Chụp/query raw kèm UTC và tag sensor cụ thể.

**Bước 2 — Xác định sự kiện được kỳ vọng:** dữ liệu định kỳ hay event-driven? Field bắt buộc hay tùy chọn? Có danh sách sensor phải hoạt động không? Đừng coi không có event là sự cố nếu không có lịch kỳ vọng.

**Bước 3 — Kiểm tra điểm hiện hữu:** truy vấn field bắt buộc (kind/heartbeat/battery_v), sau đó field bị nghi thiếu. Nếu chỉ field thứ hai vắng mặt, ưu tiên điều tra schema/parser; nếu cả điểm vắng, xem agent, mạng, quyền, lỗi ghi và retention.

**Bước 4 — Kiểm tra kiểu và biến đổi:** có trim, default empty string, pivot, join, group-by, fill, COALESCE, hoặc dashboard thay NULL thành 0 hay không? Đọc lại raw trước mọi phép biến đổi. Với InfluxDB 3 dùng CASE/IS NULL; với OSS 2.x dùng Flux _field và exists sau pivot; với 1.x đối chiếu từng field bằng InfluxQL.

**Bước 5 — Kiểm tra đồng hồ:** sai timestamp precision/UTC có thể khiến điểm nằm ngoài query range. Đối chiếu event time với receive time.

**Bước 6 — Chốt nguyên nhân và sửa đúng tầng:** ví dụ “JSON null bị parser bỏ” cần quyết định mapping tại ingest; “giao diện che NULL” cần sửa dashboard; “sensor không gửi” cần kiểm tra nguồn/Telegraf; “query mất series” cần thêm inventory/join đúng.

**Bước 7 — Chứng minh bằng readback:** sau sửa, ghi bốn payload test và xác nhận được **absent, source_null, empty, present** nếu hợp đồng cần phân biệt; xác nhận không làm thay đổi temperature_c=0.0 hoặc available=false.

## 16. Bài thực hành tổng hợp

**Bối cảnh:** hệ thống giám sát 100 máy chủ nhận heartbeat mỗi 30 giây. Mỗi heartbeat có field bắt buộc **kind="heartbeat"**, field **message** tùy chọn, field số **latency_ms** nếu lệnh kiểm tra đo được. Một dashboard đang hiển thị hàng loạt ô message trống; đội vận hành không biết đó là “không có thông điệp”, “thông điệp rỗng” hay “mất heartbeat”.

**Nhiệm vụ:**

1. Viết ba dòng line protocol có **message=""**, **bỏ message**, **message="retry"**; thêm ví dụ **latency_ms=0.0** và giải thích tại sao không phải NULL.
2. Chỉ rõ cách ghi/đọc trên **một** sản phẩm được chọn: InfluxDB 1.x/InfluxQL, OSS 2.x/Flux hoặc 3 Core/SQL. Không trộn ngôn ngữ truy vấn.
3. Thiết kế hai chỉ số **field completeness** và **content completeness** trên tập heartbeat đã ghi.
4. Với 100 máy chủ, mỗi 30 giây, tính **200 heartbeat/phút** trên toàn hệ, **6.000 heartbeat/30 phút**, nếu tất cả hoạt động và một điểm/heartbeat. Giả sử 5.700 heartbeat được nhận, có 800 message không gửi và 250 message rỗng: **point coverage = 5.700/6.000 = 95%**; nếu không có overlap giữa 800 missing và 250 empty, số heartbeat có message không rỗng là 5.700 − 800 − 250 = **4.650**, tức **81,58%** trên các heartbeat đã nhận. Giải thích mẫu số của từng tỷ lệ.
5. Thiết kế alert riêng cho **máy chủ không gửi heartbeat** và **message rỗng quá nhiều**. Không dùng một alert cho cả hai tình huống.
6. Kiểm tra trường hợp JSON có key **message:null**: pipeline có giữ được sự phân biệt với message absent không? Nếu chưa, thêm message_state trước khi chuyển thành line protocol.
7. Đưa ra bảng kết quả mẫu có cột **time, host, message_state, message, observed_heartbeat, quality_source**; một phép kiểm chứng readback cho mọi trạng thái.

**Tiêu chí đạt:** người học chỉ rõ field nào tồn tại trong điểm thực, field nào do query dựng thành NULL, tính đúng tỷ lệ, sử dụng đúng query theo phiên bản và thiết kế quy tắc cảnh báo không biến missing thành 0 hoặc empty một cách tùy tiện.

### 16.1. Câu hỏi kiểm tra nhanh

1. **message=""** có giống message bị bỏ khỏi line protocol không? **Không.** Trường đầu đã ghi giá trị string rỗng; trường sau không có giá trị message.
2. Trong SQL 3 Core, **message = NULL** có tìm được hàng thiếu message không? **Không.** Dùng **message IS NULL**.
3. **COUNT(message)** có tính empty string không? **Có**, nếu đó là string rỗng được lưu và kết quả không NULL.
4. Trong Flux 2.x, lọc **_field == "message"** rồi không thấy sensor có chứng minh sensor chưa gửi event không? **Không.** Event có thể chỉ có field kind.
5. **COALESCE(message, '')** có thay dữ liệu trên đĩa không? **Không**, chỉ biến đổi kết quả; đồng thời có nguy cơ che mất khác biệt NULL/empty.
6. Tại sao không viết **temperature_c=""** khi cảm biến lỗi? Vì field này được thiết kế là **numeric**, ghi chuỗi làm mất thống nhất kiểu và có thể bị từ chối.
7. Có thể dựa vào InfluxDB để đếm sensor **chưa từng gửi gì** không? **Không tự động**; cần inventory/schedule/heartbeat ở ngoài tập điểm đã lưu.
8. **JSON null**, key không tồn tại và string rỗng có giống nhau sau parser không? **Chỉ khi parser cố ý làm mất sự phân biệt**; muốn phân tích sau này phải lưu trạng thái nguồn.

## 17. Checklist thiết kế và tài liệu tham khảo

Trước khi phát hành schema, tự xác minh:

- [ ] Đã định nghĩa rõ **field bắt buộc/tùy chọn**, kiểu dữ liệu và đơn vị.
- [ ] Đã phân biệt **missing key**, **source null**, **empty string**, **whitespace-only**, **0** và **false**.
- [ ] Đã chốt parser có giữ hay loại key rỗng/null; dữ liệu mất phân biệt được lưu bằng state riêng nếu cần.
- [ ] Truy vấn raw có thể chứng minh event hiện hữu dù field tùy chọn thiếu.
- [ ] Đã kiểm tra **COUNT(*)/COUNT(field)** hay phép đếm tương đương theo đúng phiên bản.
- [ ] Dashboard hiển thị NULL, N/A, "" và 0 theo quy ước nhất quán, không đánh tráo semantics.
- [ ] Alert tách **no data** với **empty content** và **bad numeric value**.
- [ ] Đã kiểm tra UTC/precision, write errors, field type conflict, retention và quyền truy cập.
- [ ] Đã chạy bài kiểm chứng ghi và đọc lại đủ các trạng thái.

Tài liệu đối chiếu theo sản phẩm:

- [InfluxDB 1.x — Line protocol reference](https://docs.influxdata.com/influxdb/v1/write_protocols/line_protocol_reference/): các kiểu field và quy tắc line protocol.
- [InfluxDB 1.x — Explore data với InfluxQL](https://docs.influxdata.com/influxdb/v1/query_language/explore-data/): SELECT, GROUP BY time, COUNT và fill.
- [InfluxDB OSS 2.x — Line protocol](https://docs.influxdata.com/influxdb/v2/reference/syntax/line-protocol/): cú pháp ghi và cách tổ chức field/tag.
- [Flux — pivot](https://docs.influxdata.com/flux/v0/stdlib/universe/pivot/), [exists](https://docs.influxdata.com/flux/v0/spec/operators/#exists) và [fill](https://docs.influxdata.com/flux/v0/stdlib/universe/fill/): cách kết quả bảng có giá trị vắng/null.
- [InfluxDB 3 Core — SQL reference](https://docs.influxdata.com/influxdb3/core/reference/sql/) và [query data](https://docs.influxdata.com/influxdb3/core/query-data/): IS NULL, CASE, COUNT, window và phiên bản query.
- [Telegraf — Troubleshooting](https://docs.influxdata.com/telegraf/v1/administration/troubleshooting/): kiểm tra đầu vào, định dạng dữ liệu và hành vi --test/--once.

**Kết luận:** “không có field”, “có field là chuỗi rỗng”, “NULL của kết quả query” và “không có điểm ở thời gian dự kiến” là **bốn câu chuyện khác nhau**. Nếu lưu giữ sự khác nhau ấy từ lớp nguồn tới truy vấn và cảnh báo, dữ liệu InfluxDB sẽ giải thích được cả giá trị đo lẫn mức độ tin cậy của nó.
