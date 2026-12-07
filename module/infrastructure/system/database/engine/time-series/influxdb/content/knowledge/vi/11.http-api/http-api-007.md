# Định dạng JSON, CSV, annotated CSV và dữ liệu trả theo luồng

> **Chương:** HTTP API  
> **Module:** `DATABASE_ENGINE_TIME_SERIES_INFLUXDB` — tổ chức và truy vấn dữ liệu chuỗi thời gian cho metrics, cảm biến và sự kiện; hiểu tags, fields, timestamp, các thế hệ InfluxDB, thu thập bằng Telegraf, lưu giữ, cảnh báo và tối ưu vận hành.

## 1. Vì sao cùng một query có thể trả về nhiều định dạng?

Một dashboard truy vấn nhiệt độ phòng trong 24 giờ. Một ứng dụng backend muốn parse từng record thành object; một báo cáo muốn mở dữ liệu trong Excel; một dịch vụ cảnh báo cần xử lý kết quả ngay khi từng nhóm point đến; một job phân tích cần lưu dữ liệu lớn để xử lý tiếp. Cùng một truy vấn nhưng nhu cầu nhận dữ liệu khác nhau:

- **JSON:** cấu trúc rõ, dễ chuyển thành object trong ứng dụng.
- **CSV:** mỗi hàng là một record, dễ mở bằng spreadsheet hoặc nạp vào công cụ dữ liệu dạng bảng.
- **Annotated CSV:** CSV có thêm metadata về kiểu dữ liệu, nhóm bảng và giá trị mặc định — quan trọng với kết quả Flux.
- **JSONL (JSON Lines):** mỗi dòng là một JSON object độc lập; phù hợp đọc từng record khi server đang truyền dữ liệu.
- **Chunked/streamed response:** chia kết quả lớn thành nhiều phần thay vì đợi toàn bộ kết quả được tạo xong.

Điều cần nhớ: **định dạng response không phải định dạng ghi dữ liệu**. Line Protocol là định dạng ghi point; JSON/CSV/annotated CSV/JSONL ở bài này là cách **API trả kết quả truy vấn**. Bài tập trung vào cách đọc, parse và xử lý response; không lặp lại cú pháp Line Protocol hay toàn bộ quy trình xác thực/endpoint.

```mermaid
flowchart LR
    A["Query (InfluxQL / Flux / SQL)"] --> B["HTTP API"]
    B --> C{"Engine / endpoint"}
    C --> D["InfluxDB 1.x: JSON, chunked JSON"]
    C --> E["InfluxDB 2.x: annotated CSV"]
    C --> F["InfluxDB 3: JSON / JSONL / CSV / Parquet"]
    D --> G["Client parser"]
    E --> G
    F --> G
    G --> H["Objects / rows / stream / file"]
```

## 2. Ma trận response theo thế hệ InfluxDB

Không có một định dạng mặc định chung cho mọi API. Phải chọn đúng endpoint và engine trước khi viết parser.

| Sản phẩm / API query | Định dạng mặc định | Các lựa chọn / cơ chế đáng chú ý | Dữ liệu trả về |
| --- | --- | --- | --- |
| InfluxDB 1.x `GET /query` (InfluxQL) | JSON | `pretty=true` để dễ đọc; `epoch` đổi timestamp; `chunked=true` để stream theo lô | JSON envelope gồm `results`, `series`, `columns`, `values` |
| InfluxDB 1.8 `POST /api/v2/query` (Flux compatibility) | CSV (Flux tabular) | Dialect và annotations theo API Flux tương thích | CSV có cấu trúc bảng Flux; có thể chứa annotation rows |
| InfluxDB 2.x `POST /api/v2/query` (Flux) | **Annotated CSV** | Dialect điều khiển header, delimiter, datetime format, annotations | Một hoặc nhiều bảng CSV, có metadata/group key |
| InfluxDB 3 Core/Enterprise `/api/v3/query_sql` hoặc `/api/v3/query_influxql` | JSON | `jsonl`, `csv`, `pretty`, `parquet`; JSONL phù hợp streaming | JSON envelope, JSONL theo từng record, CSV hoặc Parquet |
| InfluxDB 3 Core `GET /query` (InfluxQL v1-compatible) | JSON | `Accept: application/csv`; `chunked=true` và `chunk_size` | JSON hoặc CSV, có thể chia chunk |

**Annotated CSV và CSV thường không đồng nghĩa.** Annotated CSV có thể chứa các dòng bắt đầu bằng `#datatype`, `#group`, `#default`; các dòng này là metadata chứ không phải dữ liệu cảm biến. Ngược lại, JSONL không phải một mảng JSON duy nhất: mỗi dòng là một JSON object độc lập. <sup>[1]–[6]</sup>

## 3. JSON response của InfluxDB 1.x: envelope, series và values

InfluxDB 1.x sử dụng endpoint `/query` với InfluxQL. Kết quả thường có một object ngoài cùng chứa mảng `results`. Mỗi phần tử đại diện một statement trong query; bên trong có `series` nếu có dữ liệu.

Ví dụ query:

```bash
curl --get "http://localhost:8086/query" \
  --data-urlencode "db=building" \
  --data-urlencode "q=SELECT temperature_c, humidity_pct FROM environment WHERE time >= now() - 1h GROUP BY site, room"
```

Ví dụ response rút gọn:

```json
{
  "results": [
    {
      "statement_id": 0,
      "series": [
        {
          "name": "environment",
          "columns": [
            "time",
            "temperature_c",
            "humidity_pct"
          ],
          "tags": {
            "site": "hn",
            "room": "A"
          },
          "values": [
            [
              "2025-01-01T00:00:00Z",
              24.5,
              61.0
            ],
            [
              "2025-01-01T00:01:00Z",
              24.7,
              60.5
            ]
          ]
        }
      ]
    }
  ]
}
```

Đọc response theo cấu trúc:

- `results`: kết quả cho từng statement; một request có thể chứa nhiều statement.
- `statement_id`: số thứ tự statement trong request.
- `series`: các nhóm kết quả, thường phân chia theo measurement và tag set.
- `name`: tên measurement.
- `columns`: thứ tự tên cột của các hàng.
- `tags`: tag set liên quan tới series nếu được trả trong response.
- `values`: mảng hai chiều; mỗi hàng có vị trí tương ứng với `columns`.

**Không giả định một cột cố định luôn nằm ở index 0 hoặc index 2.** Parser phải đọc `columns`, tạo map tên cột → vị trí rồi mới đọc `values`. Query thêm field hoặc đổi projection sẽ thay thứ tự cột.

### 3.1. Kết quả rỗng và lỗi không giống nhau

Khi query hợp lệ nhưng không có point trong time range, `results` có thể vẫn tồn tại nhưng không có `series`. Đây là **kết quả rỗng hợp lệ**, không phải lỗi kết nối. Ngược lại:

| HTTP status | Ý nghĩa thường gặp | Cách xử lý |
| --- | --- | --- |
| 200 | Query thực thi; kiểm tra `series` có dữ liệu hay không | Parse body và kiểm tra từng statement |
| 400 | Query syntax hoặc tham số không hợp lệ | Đọc `error`, sửa query/URL encoding |
| 401 | Chưa xác thực hoặc credential không hợp lệ | Kiểm tra auth và quyền read |

Một query nhiều statement có thể có lỗi trong từng phần tử `results`; không chỉ kiểm tra HTTP status rồi kết luận mọi statement đều thành công.

### 3.2. Timestamp trong JSON

Mặc định InfluxDB 1.x trả timestamp theo RFC3339 UTC. Tham số `epoch` yêu cầu giá trị Unix epoch theo precision:

```bash
curl --get "http://localhost:8086/query" \
  --data-urlencode "db=building" \
  --data-urlencode "epoch=ms" \
  --data-urlencode "q=SELECT temperature_c FROM environment WHERE time > now() - 5m"
```

Giá trị `epoch=ms` khiến cột `time` là số nguyên millisecond. Các lựa chọn gồm `ns`, `u`/`µ`, `ms`, `s`, `m`, `h`. Nếu parser luôn cố parse timestamp thành chuỗi RFC3339 mà không biết `epoch` đang bật, nó sẽ lỗi khi nhận số. <sup>[1]</sup>

### 3.3. `pretty=true` chỉ dành cho debug

Tham số `pretty=true` làm JSON có indent và xuống dòng để người đọc dễ kiểm tra. Nó tăng số byte truyền và không cần thiết cho ứng dụng. Trong production, dùng JSON compact mặc định; parser JSON vẫn đọc được cả hai.

## 4. CSV thường: hàng, cột và quy tắc parse

CSV (Comma-Separated Values) biểu diễn bảng bằng:

1. Dòng header chứa tên cột.
2. Mỗi dòng tiếp theo chứa giá trị theo đúng thứ tự header.
3. Dấu phân cách mặc định là dấu phẩy; giá trị có dấu phẩy/quote/newline phải được quote theo quy tắc CSV.

Ví dụ CSV đơn giản:

```csv
time,site,room,temperature_c,humidity_pct
2025-01-01T00:00:00Z,hn,A,24.5,61.0
2025-01-01T00:01:00Z,hn,A,24.7,60.5
```

CSV phù hợp với:

- Xuất báo cáo hoặc mở trong Excel/LibreOffice.
- Nạp vào pandas, R hoặc hệ thống xử lý bảng.
- Stream từng record bằng CSV parser.

Nhưng CSV thường **không mang đủ metadata về kiểu và group key**. Nếu đọc tất cả ô thành string rồi tự suy kiểu, có thể nhầm `"0012"` là số 12, nhầm timestamp với chuỗi, hoặc coi ô rỗng là 0.

**Không parse CSV bằng cách `split(",")`.** Một giá trị hợp lệ có thể chứa dấu phẩy hoặc dấu quote, ví dụ `"sensor A, tầng 2"`. Hãy dùng parser CSV chuẩn, xử lý header và escaping theo RFC 4180/CSV dialect.

## 5. Annotated CSV trong InfluxDB 2.x: CSV có metadata

InfluxDB 2.x Flux query API trả kết quả ở dạng **annotated CSV**. Ngoài header và record rows, response có thể chứa annotation rows mô tả schema của từng bảng.

Ví dụ:

```csv
#group,false,false,true,true,false,false,true,true,true
#datatype,string,long,dateTime:RFC3339,dateTime:RFC3339,dateTime:RFC3339,double,string,string,string
#default,_result,,,,,,,,
,result,table,_start,_stop,_time,_value,_field,_measurement,site
,,0,2024-12-31T23:00:00Z,2025-01-01T00:00:00Z,2025-01-01T00:00:00Z,24.5,temperature_c,environment,hn
,,0,2024-12-31T23:00:00Z,2025-01-01T00:00:00Z,2025-01-01T00:01:00Z,24.7,temperature_c,environment,hn
```

### 5.1. Ba annotation rows quan trọng

| Annotation | Ý nghĩa | Cách dùng |
| --- | --- | --- |
| `#datatype` | Kiểu dữ liệu của từng cột | Parse đúng boolean, integer, float, string, datetime... |
| `#group` | Cột nào thuộc group key của Flux table | Nhận diện nhóm dữ liệu; không gộp hai bảng chỉ vì header giống |
| `#default` | Giá trị mặc định cho ô trống ở cột tương ứng | Áp dụng giá trị mặc định nếu có; ô trống không mặc nhiên là số 0 |

Ví dụ `#datatype` có thể chứa `dateTime:RFC3339`, `double`, `long`, `boolean` và `string`. Dòng annotation bắt đầu bằng dấu `#`; cột đầu tiên là tên annotation. Vì vậy header có thể bắt đầu bằng một cột rỗng:

```text
,result,table,_time,_value,_field,_measurement,site
```

Cột đầu tiên rỗng là **annotation column**, không phải một cột dữ liệu có tên bị mất. Tiếp theo là `result` và `table`, rồi mới tới các cột kết quả query.

### 5.2. `result` và `table` không phải measurement hay field

- `result` xác định tên result của query.
- `table` là ID duy nhất của bảng trong result; nó giúp phân biệt nhiều Flux tables trong cùng response.
- `_measurement`, `_field`, `_time`, `_value` là các cột dữ liệu thường thấy trong output Flux.
- Tag keys xuất hiện như cột riêng, ví dụ `site`, `host`, `region`.

Không dùng `table` làm tên measurement. Một Flux query có thể trả nhiều table cho các group key khác nhau; mỗi table có thể có cùng schema nhưng khác tag group.

### 5.3. Nhiều bảng trong cùng một response

Một response annotated CSV có thể nối nhiều bảng liên tiếp. Khi bảng thay schema hoặc cần bắt đầu một table mới, response có thể có dòng trống, sau đó là annotation rows và header mới:

```csv
#group,false,false,true,false,true,true
#datatype,string,long,string,double,string,string
#default,_result,,,,,
,result,table,site,_value,_field,_measurement
,,0,hn,24.5,temperature_c,environment
,,0,hn,24.7,temperature_c,environment

#group,false,false,true,false,true,true
#datatype,string,long,string,double,string,string
#default,_result,,,,,
,result,table,site,_value,_field,_measurement
,,1,hcm,27.1,temperature_c,environment
,,1,hcm,27.3,temperature_c,environment
```

Trong ví dụ minh họa, bảng đầu thuộc site `hn`, bảng sau thuộc `hcm`. Dòng trống là ranh giới table; parser cần đọc lại annotation/header của bảng mới thay vì tiếp tục dùng metadata cũ.

**Không xóa dòng trống trước khi parse.** Việc loại bỏ dòng trống hoặc nối tất cả record thành một bảng có thể làm mất ranh giới giữa các Flux tables, đặc biệt khi schema hoặc group key khác nhau. <sup>[2], [3]</sup>

### 5.4. Điều khiển dialect qua request

InfluxDB 2.x cho phép gửi `dialect` trong JSON body:

```json
{
  "query": "from(bucket: \"building\") |> range(start: -1h)",
  "type": "flux",
  "dialect": {
    "header": true,
    "delimiter": ",",
    "annotations": ["datatype", "group", "default"],
    "commentPrefix": "#",
    "dateTimeFormat": "RFC3339Nano"
  }
}
```

| Tùy chọn | Tác động |
| --- | --- |
| `header` | Có/không có header row |
| `delimiter` | Ký tự phân cách cột |
| `annotations` | Chọn annotation `datatype`, `group`, `default` |
| `commentPrefix` | Tiền tố nhận diện annotation/comment, mặc định `#` |
| `dateTimeFormat` | `RFC3339` hoặc `RFC3339Nano` |

Nếu bỏ annotation rows, client sẽ phải tự suy kiểu/grouping từ schema khác. Nếu mục tiêu là trao đổi dữ liệu tổng quát giữa các dịch vụ, giữ `datatype` và `group` giúp parser ít phải đoán hơn.

### 5.5. Lỗi có thể xuất hiện bên trong stream CSV

Nếu query lỗi trước khi server gửi dữ liệu, HTTP status phản ánh lỗi. Nhưng nếu Flux đã gửi một phần kết quả rồi mới gặp lỗi, server không thể đổi HTTP status đã gửi; thay vào đó response có thể chứa một table lỗi với các cột `error` và `reference`, trong khi HTTP vẫn là **200 OK**.

Vì vậy:

- Kiểm tra HTTP status.
- Parse toàn bộ stream cho tới khi kết thúc.
- Phát hiện table lỗi hoặc cột `error`.
- Không đánh dấu query thành công chỉ vì nhận header HTTP 200.

Đây là khác biệt quan trọng khi xử lý Flux query dài: một số record đã nhận không có nghĩa toàn bộ query đã hoàn tất. <sup>[3]</sup>

## 6. InfluxDB 3: JSON, JSONL, CSV, pretty và Parquet

InfluxDB 3 Core/Enterprise có HTTP query API riêng cho SQL và InfluxQL:

- `/api/v3/query_sql`: query bằng SQL.
- `/api/v3/query_influxql`: query bằng InfluxQL.

Hai endpoint hỗ trợ tham số `format` với các lựa chọn:

| Format | Đặc điểm | Dùng khi |
| --- | --- | --- |
| `json` | JSON có cấu trúc, mặc định | Ứng dụng cần object/envelope |
| `jsonl` | Mỗi record là một JSON object trên một dòng; phù hợp streaming | Kết quả lớn, xử lý từng record |
| `csv` | Bảng dạng CSV | Spreadsheet hoặc pipeline bảng |
| `pretty` | Hiển thị dễ đọc cho người | Debug thủ công |
| `parquet` | Định dạng cột nhị phân | Trao đổi/analytics dữ liệu lớn với công cụ hỗ trợ Parquet |

Ví dụ GET trả JSONL:

```bash
curl --get "http://localhost:8181/api/v3/query_sql" \
  --header "Authorization: Bearer ${INFLUX_TOKEN}" \
  --data-urlencode "db=building" \
  --data-urlencode "format=jsonl" \
  --data-urlencode "q=SELECT time, site, temperature_c FROM environment ORDER BY time LIMIT 100"
```

Response JSONL rút gọn:

```jsonl
{"time":"2025-01-01T00:00:00Z","site":"hn","temperature_c":24.5}
{"time":"2025-01-01T00:01:00Z","site":"hn","temperature_c":24.7}
{"time":"2025-01-01T00:02:00Z","site":"hcm","temperature_c":27.1}
```

Mỗi dòng có thể parse độc lập bằng JSON parser. Client đọc tới EOF, không cần chờ toàn bộ kết quả được bọc trong `[ ... ]` như một JSON array.

### 6.1. JSON mặc định trong InfluxDB 3

Khi chọn `format=json`, response dùng envelope tương thích kiểu series:

```json
{
  "results": [
    {
      "series": [
        {
          "name": "environment",
          "columns": ["time", "site", "temperature_c"],
          "values": [
            ["2025-01-01T00:00:00Z", "hn", 24.5],
            ["2025-01-01T00:01:00Z", "hn", 24.7]
          ]
        }
      ]
    }
  ]
}
```

Để chuyển sang object, ánh xạ `columns` với từng mảng `values`. Không assume tất cả query SQL/InfluxQL sẽ có cùng tên cột hoặc thứ tự cột.

### 6.2. Chọn format bằng query parameter hoặc Accept

Ví dụ dùng `format=csv`:

```bash
curl --get "http://localhost:8181/api/v3/query_sql" \
  --header "Authorization: Bearer ${INFLUX_TOKEN}" \
  --data-urlencode "db=building" \
  --data-urlencode "format=csv" \
  --data-urlencode "q=SELECT time, site, temperature_c FROM environment LIMIT 10"
```

Với POST, body JSON có thể chứa `db`, `q`, `format`, `params`; header `Content-Type: application/json` mô tả **request body**, còn header `Accept` thể hiện kiểu response client mong muốn. Đừng nhầm hai header này.

### 6.3. JSONL và CSV của InfluxDB 3 không phải annotated CSV Flux

InfluxDB 3 SQL/InfluxQL API cung cấp `csv`, nhưng không nên mặc định parser sẽ thấy các annotation `#datatype`, `#group`, `#default` của Flux. Annotated CSV thuộc luồng kết quả Flux API của 2.x; CSV của API v3 là output bảng theo định dạng mà endpoint v3 công bố.

Nếu ứng dụng cần kiểu dữ liệu chính xác, hãy dùng schema SQL/metadata của table hoặc JSON/Parquet thay vì tự suy kiểu từ CSV. Nếu cần stream từng record, ưu tiên JSONL cho API v3. <sup>[4]–[6]</sup>

## 7. Chunked response và streaming: xử lý dữ liệu lớn

**Streaming** có nghĩa client có thể nhận và xử lý dữ liệu khi server đang truyền, thay vì tải toàn bộ response vào RAM trước. **Chunked response** là một cách chia kết quả thành các phần/batch. Hai khái niệm có liên quan nhưng không phải cùng một tên format.

### 7.1. InfluxDB 1.x: `chunked=true`

InfluxDB 1.x `/query` hỗ trợ tham số `chunked`:

```bash
curl --get "http://localhost:8086/query" \
  --data-urlencode "db=building" \
  --data-urlencode "chunked=true" \
  --data-urlencode "q=SELECT temperature_c FROM environment WHERE time > now() - 30d"
```

Khi `chunked=true`, server trả kết quả thành các batch, thường theo series hoặc mỗi 10.000 points, tùy điều kiện nào tới trước. Tài liệu v1 cũng cho phép đặt kích thước chunk bằng giá trị số trong tham số `chunked`; một số API tương thích v1 mới dùng tham số `chunk_size` riêng.

Đối với truy vấn lớn:

- Client đọc response theo từng phần/chunk.
- Xử lý xong chunk hiện tại rồi giải phóng bộ nhớ.
- Không cố parse toàn bộ stream như một JSON document duy nhất nếu server đang trả nhiều chunk JSON.
- Nếu cần kết quả ổn định theo thời gian, cố định time range và sort order trong query.

Trong InfluxDB 3 Core v1-compatible `/query`, tham số là `chunked=true` và `chunk_size` (mặc định 10.000 records). Đây là endpoint compatibility của InfluxDB 3, không nên áp tên tham số `chunk_size` cho mọi bản InfluxDB 1.x mà không kiểm tra phiên bản. <sup>[1], [7]</sup>

### 7.2. InfluxDB 2.x: annotated CSV là luồng nhiều bảng

Flux trả kết quả dưới dạng annotated CSV. Client có thể đọc từng dòng nhưng phải giữ state:

1. Nhận annotation rows và xây metadata cho bảng hiện tại.
2. Nhận header và map tên cột.
3. Parse record rows theo datatype.
4. Khi gặp dòng trống hoặc header mới, đóng table hiện tại và mở table tiếp theo.
5. Nếu xuất hiện table lỗi, ghi nhận error/reference và dừng xử lý như kết quả thành công.

Không nên đọc toàn bộ body vào string lớn nếu query có hàng triệu điểm. Dùng HTTP streaming reader và CSV parser incremental. Cũng không được tự bỏ annotation rows trước khi parser đã sử dụng chúng.

### 7.3. InfluxDB 3: dùng JSONL để nhận từng record

InfluxDB 3 khuyến nghị `format=jsonl` cho streaming response. Khác JSON array, mỗi dòng là object độc lập:

```text
{"time":"...","host":"app01","cpu":18.2}
{"time":"...","host":"app02","cpu":22.7}
{"time":"...","host":"app03","cpu":17.4}
```

Client có thể:

- Đọc một dòng hoàn chỉnh.
- Parse một JSON object.
- Gửi object sang downstream/queue.
- Giải phóng object và tiếp tục dòng kế tiếp.

Nếu downstream chậm hơn HTTP stream, cần có backpressure hoặc bounded queue. Không tạo queue vô hạn rồi gọi đó là streaming; bộ nhớ vẫn có thể tăng cho tới khi process bị OOM.

Ví dụ Python dùng HTTP streaming để parse JSONL:

```python
import json
import os
import requests

url = "http://localhost:8181/api/v3/query_sql"
headers = {
    "Authorization": f"Bearer {os.environ['INFLUX_TOKEN']}"
}
params = {
    "db": "building",
    "format": "jsonl",
    "q": "SELECT time, site, temperature_c FROM environment ORDER BY time"
}

with requests.get(
    url, headers=headers, params=params, stream=True, timeout=(5, 120)
) as response:
    response.raise_for_status()
    for line in response.iter_lines(decode_unicode=True):
        if not line:
            continue
        record = json.loads(line)
        consume(record)
```

`consume` đại diện cho hàm xử lý downstream của ứng dụng. Trong production, cần giới hạn thời gian đọc, kiểm tra exception giữa stream và không giữ mọi record trong một list nếu mục tiêu là xử lý liên tục.

### 7.4. Streaming không có nghĩa client được phép bỏ qua lỗi cuối

Với stream, một phần dữ liệu có thể đến trước khi lỗi xảy ra. Hãy phân biệt:

- **HTTP status trước khi body bắt đầu:** lỗi xác thực, query syntax, database không tồn tại, quota.
- **Lỗi trong body/stream:** một số API Flux có thể phát error table sau một phần dữ liệu.
- **Kết thúc bình thường:** stream đóng đúng cách và parser không phát hiện error record.
- **Client tự hủy kết nối:** kết quả bị cắt giữa chừng; không được xem là hoàn tất.

Ứng dụng quan trọng nên có trạng thái kết quả rõ: `RUNNING`, `COMPLETED`, `FAILED`, `CANCELLED`. Chỉ phát tín hiệu hoàn tất sau khi đã đọc hết response và kiểm tra lỗi cuối.

## 8. Ví dụ cùng một yêu cầu qua các API

Giả sử cần đọc `time`, `site` và `temperature_c` của table/measurement `environment` trong 15 phút.

### InfluxDB 1.x — JSON mặc định

```bash
curl --get "http://localhost:8086/query" \
  --data-urlencode "db=building" \
  --data-urlencode "q=SELECT temperature_c FROM environment WHERE time > now() - 15m GROUP BY site"
```

Parser xử lý `results[].series[].columns` và `values`.

### InfluxDB 2.x — Flux annotated CSV

```bash
curl --request POST "http://localhost:8086/api/v2/query?org=ops" \
  --header "Authorization: Token ${INFLUX_TOKEN}" \
  --header "Accept: application/csv" \
  --header "Content-Type: application/json" \
  --data-raw '{
    "query": "from(bucket: \"building\") |> range(start: -15m) |> filter(fn: (r) => r._measurement == \"environment\") |> filter(fn: (r) => r._field == \"temperature_c\")"
  }'
```

Parser xử lý annotation rows, header, group key và record rows. Không kỳ vọng JSON response từ endpoint Flux này.

### InfluxDB 3 Core — SQL JSONL

```bash
curl --get "http://localhost:8181/api/v3/query_sql" \
  --header "Authorization: Bearer ${INFLUX_TOKEN}" \
  --data-urlencode "db=building" \
  --data-urlencode "format=jsonl" \
  --data-urlencode "q=SELECT time, site, temperature_c FROM environment WHERE time > NOW() - INTERVAL '15 minutes' ORDER BY time"
```

Parser đọc từng JSON line, không chờ một mảng JSON hoàn chỉnh.

### InfluxDB 3 Core — CSV để xuất báo cáo

```bash
curl --get "http://localhost:8181/api/v3/query_sql" \
  --header "Authorization: Bearer ${INFLUX_TOKEN}" \
  --data-urlencode "db=building" \
  --data-urlencode "format=csv" \
  --data-urlencode "q=SELECT time, site, temperature_c FROM environment WHERE time > NOW() - INTERVAL '15 minutes'"
```

CSV phù hợp khi cần lưu thành file hoặc nạp công cụ bảng. Dùng parser CSV chuẩn và schema/metadata của query để xác định kiểu dữ liệu.

## 9. Chọn định dạng theo mục tiêu tiêu thụ

| Mục tiêu | Format nên chọn | Lý do |
| --- | --- | --- |
| Backend cần object, số record vừa phải | JSON | Cấu trúc envelope rõ, dễ map thành object |
| Dịch vụ nhận hàng triệu record và xử lý từng hàng | JSONL (InfluxDB 3) | Mỗi dòng độc lập, không cần giữ mảng lớn trong RAM |
| Flux query trên InfluxDB 2.x | Annotated CSV | API trả dạng bảng Flux và metadata/grouping |
| Xuất spreadsheet/báo cáo | CSV | Dễ mở bằng công cụ bảng |
| Phân tích cột lớn bằng hệ sinh thái dữ liệu | Parquet (InfluxDB 3) | Dạng columnar, giữ schema và tối ưu công cụ phân tích |
| Debug bằng terminal | Pretty JSON hoặc `pretty` | Dễ đọc nhưng không tối ưu truyền tải |
| InfluxQL query rất lớn ở 1.x | JSON chunked | Chia kết quả thành batch để giảm memory pressure |

Không chọn format chỉ dựa trên độ dài nội dung:

- JSON tiện nhưng một mảng lớn có thể phải buffer toàn bộ trước khi parse.
- CSV gọn nhưng không tự mô tả đầy đủ kiểu và group semantics.
- Annotated CSV giàu metadata nhưng parser phải hiểu bảng Flux và annotation rows.
- JSONL tiện streaming nhưng mỗi dòng là một record riêng; không có envelope chứa tổng số record ở đầu.
- Parquet tốt cho analytics nhưng cần thư viện hỗ trợ và cách đọc file/stream phù hợp.

## 10. Các lỗi parse response thường gặp

| Triệu chứng | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| JSON parser báo trailing data | Đang nhận nhiều chunk JSON hoặc body không phải một JSON document duy nhất | Kiểm tra `chunked`; đọc theo stream/chunk |
| CSV parser coi `#datatype` là header | Parser không hiểu annotated CSV | Nhận diện annotation rows trước header |
| Các số bị parse thành string | Không dùng `#datatype` hoặc không có schema metadata | Đọc annotation/schema; không đoán kiểu chỉ từ ô đầu |
| Mất các bảng sau bảng đầu | Parser dừng ở dòng trống đầu tiên | Xem dòng trống là boundary; parse annotation/header mới |
| Gộp nhầm hai nhóm tag | Bỏ qua `#group` hoặc `table` | Giữ group key và table ID trong model |
| HTTP 200 nhưng query có lỗi | Flux gửi partial result rồi error table trong stream | Đọc hết body, kiểm tra `error`/`reference` |
| Timestamp lệch độ chính xác | `epoch` hoặc `dateTimeFormat` không đúng kỳ vọng | Kiểm tra precision và timezone |
| CSV bị lệch cột khi giá trị có dấu phẩy | Dùng `split(",")` thay parser CSV | Dùng CSV parser chuẩn và quote handling |
| JSONL parser báo lỗi dòng cuối | Stream kết thúc giữa record hoặc client đọc không đủ byte | Kiểm tra EOF, newline, status và lỗi transport |
| 3 Core trả JSON nhưng app chờ CSV | Không gửi `format=csv`/`Accept` phù hợp | Chọn response format trong request |

## 11. Bài tập thực hành có đáp án

Cho query Flux trả response:

```csv
#group,false,false,false,false,true,true
#datatype,string,long,dateTime:RFC3339,double,string,string
#default,_result,,,,,
,result,table,_time,_value,_field,_measurement
,,0,2025-01-01T00:00:00Z,24.5,temperature_c,environment
,,0,2025-01-01T00:01:00Z,24.7,temperature_c,environment

#group,false,false,false,false,true,true
#datatype,string,long,dateTime:RFC3339,double,string,string
#default,_result,,,,,
,result,table,_time,_value,_field,_measurement
,,1,2025-01-01T00:00:00Z,61.0,humidity_pct,environment
```

**Câu 1.** `#datatype` mô tả điều gì?  
**Đáp án:** Kiểu của từng cột; ví dụ `dateTime:RFC3339`, `double` và `string`.

**Câu 2.** Vì sao hai nhóm có `table=0` và `table=1` dù cùng measurement?  
**Đáp án:** Flux có thể chia kết quả thành các bảng theo group key/field. Table ID phân biệt hai bảng; không gộp chỉ vì `_measurement` giống nhau.

**Câu 3.** Có thể xóa dòng trống giữa hai bảng không?  
**Đáp án:** Không nếu parser cần xác định ranh giới và header/annotation mới. Dòng trống báo bắt đầu bảng tiếp theo trong các trường hợp cần delimiter.

**Câu 4.** API InfluxDB 2.x trả annotated CSV; có thể dùng JSON parser không?  
**Đáp án:** Không. Cần CSV parser nhận annotation rows hoặc client library Flux hiểu annotated CSV.

**Câu 5.** InfluxDB 3 query trả JSONL. Mỗi dòng đại diện gì?  
**Đáp án:** Một JSON object độc lập cho record; client đọc từng dòng và xử lý tuần tự.

**Câu 6.** InfluxDB 1.x `/query` có `chunked=true`. Điều đó có nghĩa server đổi format thành CSV không?  
**Đáp án:** Không. `chunked` chia JSON response thành các batch; nó không tự đổi JSON sang CSV.

**Câu 7.** Vì sao HTTP 200 chưa đủ chứng minh Flux query đã thành công hoàn toàn?  
**Đáp án:** Lỗi có thể xảy ra sau khi server đã gửi một phần dữ liệu; error table được gửi tiếp trong CSV stream trong khi status vẫn là 200.

## 12. Checklist triển khai parser response

- [ ] Xác định sản phẩm và endpoint query: InfluxDB 1.x `/query`, 2.x `/api/v2/query`, 3.x `/api/v3/query_sql` hoặc `/api/v3/query_influxql`.
- [ ] Chọn đúng format và không nhầm **request Content-Type** với **response Accept/format**.
- [ ] Với JSON, đọc `results`, `series`, `columns`, `values` theo tên cột động.
- [ ] Với CSV thường, dùng CSV parser chuẩn; xử lý quote, delimiter, encoding.
- [ ] Với annotated CSV, parse `#datatype`, `#group`, `#default`, `result`, `table` và dòng trống.
- [ ] Với JSONL/chunked, xử lý incrementally; không buffer vô hạn.
- [ ] Đọc hết stream và kiểm tra lỗi cuối, kể cả khi HTTP status là 200.
- [ ] Xác định timezone và precision timestamp; không mặc định mọi API trả cùng kiểu time.
- [ ] Có backpressure/bounded queue khi downstream xử lý chậm.
- [ ] Kiểm thử trường hợp rỗng, nhiều bảng, schema thay đổi, lỗi giữa stream và response bị cắt.

### Tài liệu tham khảo chính thức

1. [InfluxDB 1 OSS — Query API](https://docs.influxdata.com/influxdb/v1/api/query/): JSON response, `epoch`, `pretty` và chunked results.
2. [InfluxDB 2 OSS — Query API](https://docs.influxdata.com/influxdb/v2/api/query/): Flux request, annotated CSV mặc định, dialect và datetime format.
3. [InfluxDB 2 OSS — Annotated CSV](https://docs.influxdata.com/influxdb/v2/reference/syntax/annotated-csv/): annotation rows, multiple tables, group key, data types và error table.
4. [InfluxDB 3 Core — HTTP query API](https://docs.influxdata.com/influxdb3/core/query-data/execute-queries/influxdb-v3-api/): SQL/InfluxQL, JSON, JSONL, CSV, pretty, Parquet và streaming.
5. [InfluxDB 3 Core — Query API reference](https://docs.influxdata.com/influxdb3/core/api/query-data/): response content types, JSON/JSONL/CSV và request GET/POST.
6. [InfluxDB 3 Core — v1-compatible query API](https://docs.influxdata.com/influxdb3/core/query-data/execute-queries/influxdb-v1-api/): JSON/CSV, Accept header, epoch và chunked/chunk_size.
7. [Flux — CSV specification](https://github.com/influxdata/flux/blob/master/docs/SPEC.md): stream/table serialization, annotation và delimiter giữa bảng.

**Ghi nhớ:** JSON của InfluxDB 1.x là envelope theo `results/series/columns/values`; Flux API của 2.x trả annotated CSV với metadata và nhiều bảng; InfluxDB 3 hỗ trợ JSON, JSONL, CSV, pretty và Parquet, trong đó JSONL phù hợp streaming. Hãy chọn parser theo **API response thực tế**, đọc hết stream và kiểm tra lỗi bên trong body trước khi xác nhận kết quả hoàn tất.
