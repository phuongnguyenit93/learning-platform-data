# Kiểu date, date_nanos, định dạng thời gian và múi giờ trong Elasticsearch

Trong Elasticsearch, thời gian xuất hiện ở nhiều nghiệp vụ: ngày xuất bản tài liệu, thời điểm log, sự kiện truy cập, lịch sử giao dịch, dữ liệu cảm biến và thời gian lập chỉ mục. Chọn sai kiểu field hoặc diễn giải sai múi giờ có thể khiến một sự kiện lọt sang ngày khác, một khoảng thời gian lọc thiếu document, kết quả sắp xếp bị mất độ chính xác hoặc thống kê theo ngày không khớp báo cáo nghiệp vụ.

Bài học thuộc chương **Mapping cơ bản** của module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**. Đây là nền tảng để lập chỉ mục document, tìm kiếm bằng Query DSL, lọc và sắp xếp kết quả, tính aggregation theo thời gian, phân tích log, tối ưu truy vấn và tích hợp Elasticsearch từ Java/Spring Data Elasticsearch.

Sau bài học, bạn có thể:

1. Phân biệt `date` và `date_nanos` theo độ chính xác, miền giá trị, bộ nhớ/chi phí và giới hạn tính năng.
2. Cấu hình `format` khi khai báo mapping, hiểu `strict_date_optional_time`, `strict_date_optional_time_nanos`, `epoch_millis` và `epoch_second`.
3. Chuyển đổi đúng giữa chuỗi ISO 8601 có offset, UTC, múi giờ địa phương và epoch timestamp.
4. Viết `range query` theo ngày địa phương, hiểu `time_zone`, `now`, date math và khoảng nửa mở `[start, end)`.
5. Dùng `date_histogram` theo ngày/giờ phù hợp với múi giờ, nhận biết tác động của daylight saving time (DST).
6. Quan sát dữ liệu mẫu qua REST API và lựa chọn kiểu ngày phù hợp trong Java/Spring Boot.

> **Phạm vi:** Ví dụ tương thích với các API Elasticsearch 8.19/9.x thông dụng trên self-managed/Elastic Cloud Hosted. Hãy kiểm tra phiên bản và loại deployment đang sử dụng. Những con số kết quả trong bài là dự kiến của dữ liệu lab, không phải benchmark hiệu năng.

## 1. Hiểu một “thời điểm” trước khi viết mapping

Một sự kiện xảy ra vào **09:30 ngày 29/11/2026 ở Việt Nam** có thể được biểu diễn theo những cách khác nhau:

```text
2026-11-29T09:30:00+07:00   -- Giờ Việt Nam, có offset
2026-11-29T02:30:00Z        -- Cùng một thời điểm theo UTC
2026-11-29T09:30:00         -- Thiếu thông tin múi giờ: dễ hiểu sai
2026-11-29                  -- Chỉ có ngày, không cho biết giờ trong ngày
```

Ký tự `Z` nghĩa là offset UTC+00:00; `+07:00` nghĩa là giờ địa phương đi trước UTC bảy giờ. Hai chuỗi đầu mô tả **cùng một instant**. Chuỗi thứ ba không có offset/zone; với việc parse date trong Elasticsearch, hãy **chủ động cung cấp múi giờ** khi ý nghĩa nghiệp vụ là thời gian địa phương, thay vì trông chờ trình phân tích đoán múi giờ từ nơi người dùng gửi request.

Nên phân biệt ba khái niệm:

| Khái niệm | Câu hỏi trả lời | Ví dụ | Cách lưu phù hợp |
|---|---|---|---|
| **Instant** / thời điểm tuyệt đối | Sự kiện xảy ra tại khoảnh khắc nào trên trục thời gian? | `2026-11-29T02:30:00Z` | `date` / `date_nanos` |
| **Local date/time** / thời gian trên lịch địa phương | Đồng hồ và lịch tại nơi đó hiển thị gì? | `2026-11-29 09:30` | Chuyển sang instant với zone/offset được xác định; có thể lưu thêm tên zone nếu cần |
| **Time zone** / quy tắc múi giờ | Cộng/trừ UTC bao nhiêu ở thời điểm đó, có chuyển DST không? | `Asia/Ho_Chi_Minh`, `America/New_York` | Thường lưu kèm zone ID khi cần tái dựng lịch theo vùng; bản thân `date` không lưu tên múi giờ |

Một **offset** như `+07:00` chỉ cho biết chênh lệch với UTC ở một thời điểm. Một **IANA time zone ID** như `America/New_York` còn chứa quy tắc chuyển giờ mùa hè/mùa đông. Nếu lịch sử hoặc lịch hẹn cần giữ ý nghĩa “9:00 sáng tại New York”, chỉ giữ một offset cố định có thể không đủ.

## 2. `date` và `date_nanos`: cùng lưu thời điểm, khác độ phân giải

Elasticsearch không có kiểu `Date` trong JSON. Field ngày nhận chuỗi thời gian phù hợp với mapping, hoặc một giá trị số được hiểu theo epoch format. Elasticsearch chuẩn hóa thời điểm về UTC rồi dùng biểu diễn số nguyên để phục vụ lọc, sắp xếp và phân tích.

| Tiêu chí | `date` | `date_nanos` |
|---|---|---|
| Độ phân giải lập chỉ mục | **Mili giây** (1 ms = 10⁻³ s) | **Nano giây** (1 ns = 10⁻⁹ s) |
| Biểu diễn nội bộ | Số nguyên `long`, mili giây kể từ Unix epoch | Số nguyên `long`, nano giây kể từ Unix epoch |
| Miền thời gian | Rộng hơn nhiều, bao gồm thời điểm trước 1970 và rất xa trong tương lai trong giới hạn được hỗ trợ | Khoảng **1970 đến 2262** do giới hạn của `long` ở độ phân giải nano giây |
| Format mặc định | `strict_date_optional_time||epoch_millis` | `strict_date_optional_time_nanos||epoch_millis` |
| Chênh lệch 1 nano giây | Không bảo toàn độ phân giải nanosecond trong giá trị index | Có thể biểu diễn, lọc và sắp xếp ở độ phân giải nano giây |
| Aggregation | Thường xử lý ở mili giây theo định nghĩa API | **Aggregations vẫn giới hạn độ phân giải mili giây**; giới hạn này cũng ảnh hưởng transforms |
| Tình huống điển hình | Thời gian xuất bản, đơn hàng, log ứng dụng, ngày tạo/cập nhật | Telemetry, trace/event tốc độ cao, timestamp cần phân biệt dưới 1 ms |

### 2.1. Cách chọn

**Chọn `date`** khi dữ liệu có độ chính xác đến mili giây hoặc thô hơn, như bài viết, dữ liệu nghiệp vụ, lịch sử đơn hàng và thời gian cập nhật. Đây là lựa chọn mặc định cho phần lớn ứng dụng Java/Spring Data Elasticsearch.

**Chọn `date_nanos`** khi thực sự cần phân biệt các sự kiện chỉ cách nhau microsecond hoặc nanosecond, và thời điểm luôn nằm trong phạm vi kiểu này hỗ trợ. Trước khi chọn, cần kiểm tra **nguồn dữ liệu có thật sự đo được nanosecond hay không**: thêm chín chữ số thập phân vào timestamp từ đồng hồ chỉ có độ phân giải mili giây không tạo ra thông tin chính xác hơn.

**Không dùng `date_nanos` chỉ để “được chính xác hơn”** nếu nghiệp vụ không có yêu cầu: miền thời gian hẹp hơn, cần chú ý dữ liệu số lớn, giới hạn của aggregation/transforms, khả năng tương thích client và chi phí quản lý. Các thao tác grouping theo ngày/giờ vẫn dùng quy tắc calendar/aggregation riêng.

### 2.2. Các giới hạn dễ nhầm

- Cả `date` và `date_nanos` đều biểu diễn **thời điểm**, không tự giữ lại múi giờ gốc. Muốn hiển thị giống nơi phát sinh, cần biết zone ID/offset tại lớp ứng dụng hoặc cấu hình ở API query/aggregation.
- `_source` thông thường giữ **giá trị đầu vào** của document; còn `fields`/sort/doc values có thể được **định dạng lại** theo mapping. Không suy ra Elasticsearch chỉ lưu UTC text vì nhìn thấy một chuỗi cũ trong `_source`.
- Trong mapping `date_nanos`, một **số nguyên theo format `epoch_millis`** vẫn là **mili giây**, không trở thành nano giây chỉ vì tên field.
- Khi truy xuất sort value của `date_nanos`, Elasticsearch có thể trả giá trị **nano giây kể từ epoch**, rất lớn; JavaScript `Number` có thể không biểu diễn chính xác mọi nanosecond ở cỡ này. Khi cần truyền qua hệ thống JSON/JS, nên chọn format chuỗi được kiểm soát hoặc cách xử lý số nguyên 64-bit phù hợp.
- Tài liệu Elastic cảnh báo rằng các **giá trị số thập phân** cho `date_nanos` có thể mất độ chính xác trong một số trường hợp. Hãy ưu tiên chuỗi timestamp ISO 8601 với 9 chữ số phần giây khi muốn bảo toàn nano giây.

## 3. Định dạng thời gian và quy tắc parse

### 3.1. Các format mặc định

Khi không khai báo `format`, Elasticsearch dùng:

```json
{
  "date_field": {
    "type": "date",
    "format": "strict_date_optional_time||epoch_millis"
  },
  "nanos_field": {
    "type": "date_nanos",
    "format": "strict_date_optional_time_nanos||epoch_millis"
  }
}
```

Đây là **minh họa cấu hình các thuộc tính field**, sẽ được đặt bên trong `mappings.properties` ở bước lab.

| Format | Ví dụ hợp lệ điển hình | Ý nghĩa |
|---|---|---|
| `strict_date_optional_time` | `2026-11-29`, `2026-11-29T09:30:00+07:00` | ISO date/datetime với các thành phần ngày nghiêm ngặt; phần giờ có thể bỏ qua |
| `strict_date_optional_time_nanos` | `2026-11-29T09:30:00.123456789+07:00` | ISO datetime hỗ trợ phần giây độ phân giải nano giây |
| `epoch_millis` | `0`, `1000`, `1795948200000` | Số **mili giây** kể từ `1970-01-01T00:00:00Z` |
| `epoch_second` | `0`, `1` | Số **giây** kể từ cùng mốc epoch; cần khai báo format cho trường nhập giây |
| Custom pattern | `yyyy/MM/dd HH:mm:ss XXX` | Định dạng riêng, ví dụ `2026/11/29 09:30:00 +07:00` |

**Đừng tự coi số epoch 10 chữ số là mili giây.** Một timestamp `179...` ở dạng khoảng 10 chữ số thường là epoch **seconds**, còn khoảng 13 chữ số thường là epoch **milliseconds** trong giai đoạn hiện nay, nhưng độ dài chữ số không phải tiêu chuẩn bảo đảm. Hãy ràng buộc rõ format ở nơi phát sinh dữ liệu và trong mapping. Khi trường dùng format mặc định, số JSON như `1000` được hiểu theo **mili giây**, tức `1970-01-01T00:00:01Z`, không phải giây thứ 1000.

### 3.2. Nhiều format dùng `||`

`format` có thể chứa nhiều lựa chọn phân tách bằng `||`. Elasticsearch thử lần lượt các format khi parse; **format đầu tiên** cũng được dùng làm cơ sở định dạng đầu ra cho các API trả giá trị ngày dựa trên mapping.

Ví dụ:

```http
PUT /mapping_format_lab
{
  "mappings": {
    "properties": {
      "event_at": {
        "type": "date",
        "format": "strict_date_optional_time||yyyy/MM/dd HH:mm:ss XXX||epoch_millis"
      }
    }
  }
}
```

Các giá trị như `2026-11-29T02:30:00Z`, `2026/11/29 09:30:00 +07:00` và epoch mili giây hợp lệ có thể được parse về cùng trục thời gian. Format đầu tiên là `strict_date_optional_time` nên dữ liệu ngày được hiển thị qua các API định dạng có thể có hình thức ISO ngay cả khi document ban đầu dùng dấu `/`.

**Không nên mở quá nhiều format không cần thiết**: chúng làm tăng khả năng chấp nhận dữ liệu nhập mơ hồ và khiến việc giải thích lỗi khó hơn. Với hệ thống mới, ưu tiên chuẩn hóa ISO 8601 có offset tại biên ingest, dùng một format rõ ràng và bổ sung epoch nếu thực sự cần.

### 3.3. Pattern `yyyy`, `MM`, `dd` và các lỗi thường gặp

Custom format dựa trên các ký hiệu ngày giờ Java:

| Ký hiệu | Nghĩa phổ biến | Ví dụ |
|---|---|---|
| `yyyy` | Năm dương lịch (*year-of-era*) | `2026` |
| `MM` | Tháng số 2 chữ số | `11` |
| `dd` | Ngày trong tháng | `29` |
| `HH` | Giờ 24h | `09`, `23` |
| `mm` | Phút | `30` |
| `ss` | Giây | `45` |
| `SSS` | Phần giây, ba chữ số | `123` |
| `XXX` | UTC offset theo kiểu ISO | `+07:00` hoặc `Z` |

Phân biệt **`MM` là tháng** và **`mm` là phút**. Trong nhiều trường hợp, `YYYY` liên quan **week-based year**, khác `yyyy` ở ngày sát ranh giới năm; không dùng `YYYY-MM-dd` để biểu diễn ngày thông thường. Với tuần, cần hiểu thêm quy tắc ISO week-year và sự khác biệt giữa built-in formatter với custom formatter.

**`strict` khác `lenient`.** Format `strict_date_optional_time` yêu cầu các phần ngày đúng chiều dài/vị trí mong đợi, giảm khả năng parser diễn giải chuỗi số ngẫu nhiên thành năm khi đi cùng epoch formats. Với dữ liệu do hệ thống kiểm soát, ưu tiên format chặt chẽ, reject giá trị thiếu thông tin và đưa lỗi về nơi tạo dữ liệu.

### 3.4. Múi giờ khi chuỗi nhập không có offset

Hai chuỗi dưới đây **không tương đương** nếu nghiệp vụ mong muốn giờ Việt Nam:

```text
2026-11-29T09:30:00Z          -- 09:30 UTC
2026-11-29T09:30:00+07:00     -- 02:30 UTC
```

Nếu truyền `2026-11-29T09:30:00` không có offset trong field ngày, Elasticsearch không thể biết bạn muốn nói giờ thành phố nào. Hãy xử lý ở phía producer (thường dùng `ZonedDateTime` hoặc `OffsetDateTime`) để chuyển thành instant/ISO có offset trước khi index.

Với giá trị chỉ có ngày như `2026-11-29`, cần xác định ý nghĩa nghiệp vụ. Nếu đó là **ngày sinh** hay một nhãn ngày không gắn với instant, lưu một field `date` có thể phù hợp cho lọc theo ngày nhưng phải thống nhất quy ước biểu diễn; không được tự coi đó là “nửa đêm ở mọi múi giờ”. Có thể lưu thêm trường riêng `business_date` kiểu `keyword`/`date` theo nhu cầu để giữ nguyên ý nghĩa lịch.

## 4. Lab — Tạo mapping có cả `date` và `date_nanos`

Thực hành trên **Kibana Dev Tools → Console** với tài khoản có quyền tạo index, ghi và truy vấn. Chỉ dùng index lab được tạo dưới đây; không chạy thao tác xóa hoặc sửa mapping trên dữ liệu production.

### 4.1. Tạo index sự kiện

```http
PUT /event_time_lab
{
  "mappings": {
    "properties": {
      "event_id": {
        "type": "keyword"
      },
      "message": {
        "type": "text"
      },
      "category": {
        "type": "keyword"
      },
      "occurred_at": {
        "type": "date",
        "format": "strict_date_optional_time||epoch_millis"
      },
      "measured_at_nanos": {
        "type": "date_nanos",
        "format": "strict_date_optional_time_nanos||epoch_millis"
      }
    }
  }
}
```

Giải thích:

- `occurred_at` dùng cho truy vấn theo lịch, hiển thị và aggregation thông thường.
- `measured_at_nanos` lưu thời điểm đo có thể cần so sánh ở độ phân giải dưới mili giây.
- `category` dùng `keyword` để `term`/`terms aggregation`; `message` dùng `text` để tìm kiếm toàn văn.
- `format` được khai báo tường minh để làm rõ đơn vị epoch và khả năng chấp nhận ISO string.

Kiểm tra mapping:

```http
GET /event_time_lab/_mapping
```

### 4.2. Ghi dữ liệu mẫu trên hai ngày UTC và ngày địa phương

```http
PUT /event_time_lab/_doc/1?refresh=wait_for
{
  "event_id": "e1",
  "message": "Sự kiện đầu ngày tại Việt Nam",
  "category": "web",
  "occurred_at": "2026-11-29T00:30:00+07:00",
  "measured_at_nanos": "2026-11-29T00:30:00.123456789+07:00"
}

PUT /event_time_lab/_doc/2?refresh=wait_for
{
  "event_id": "e2",
  "message": "Sự kiện sát nửa đêm UTC",
  "category": "api",
  "occurred_at": "2026-11-28T23:50:00Z",
  "measured_at_nanos": "2026-11-28T23:50:00.000000001Z"
}

PUT /event_time_lab/_doc/3?refresh=wait_for
{
  "event_id": "e3",
  "message": "Sự kiện chiều tại Việt Nam",
  "category": "web",
  "occurred_at": "2026-11-29T18:00:00+07:00",
  "measured_at_nanos": "2026-11-29T18:00:00.000000002+07:00"
}

PUT /event_time_lab/_doc/4?refresh=wait_for
{
  "event_id": "e4",
  "message": "Sự kiện sang ngày kế tiếp tại Việt Nam",
  "category": "api",
  "occurred_at": "2026-11-30T00:30:00+07:00",
  "measured_at_nanos": "2026-11-30T00:30:00.000000003+07:00"
}
```

`refresh=wait_for` chờ một chu kỳ refresh để các document có thể được tìm thấy trước khi thực hiện search. Đây là lựa chọn phục vụ lab; với luồng ingest lớn, việc chờ refresh trên mỗi document có thể tăng độ trễ ghi.

**Bảng quy đổi của dữ liệu mẫu:**

| ID | Thời gian trong `occurred_at` | Cùng thời điểm tại UTC | Ngày theo `Asia/Ho_Chi_Minh` |
|---|---|---|---|
| `e1` | `2026-11-29T00:30+07:00` | `2026-11-28T17:30Z` | 29/11 |
| `e2` | `2026-11-28T23:50Z` | `2026-11-28T23:50Z` | 29/11 |
| `e3` | `2026-11-29T18:00+07:00` | `2026-11-29T11:00Z` | 29/11 |
| `e4` | `2026-11-30T00:30+07:00` | `2026-11-29T17:30Z` | 30/11 |

Nhận xét: ba sự kiện đầu nằm trong **ngày 29/11 theo giờ Việt Nam**, trong khi ngày UTC của chúng trải qua cả **28/11** lẫn **29/11**. Cùng một tập timestamp, các báo cáo theo ngày có thể tạo số bucket khác nhau khi thay time zone.

## 5. Query theo khoảng thời gian: `gte`, `lt` và `time_zone`

### 5.1. Ưu tiên khoảng nửa mở `[start, end)`

Trong nghiệp vụ báo cáo theo ngày, thường cần lấy tất cả sự kiện từ đầu ngày đến **trước đầu ngày hôm sau**:

\[
\text{start} \le t < \text{end}
\]

Sử dụng `gte` và `lt` giúp tránh phải tự chọn “phút/giây/nano cuối cùng của ngày”, vốn phụ thuộc độ chính xác `date` so với `date_nanos`.

Ví dụ lấy các sự kiện **ngày 29/11/2026 theo giờ Việt Nam**, thể hiện rõ offset ngay trong input:

```http
GET /event_time_lab/_search
{
  "query": {
    "range": {
      "occurred_at": {
        "gte": "2026-11-29T00:00:00+07:00",
        "lt": "2026-11-30T00:00:00+07:00"
      }
    }
  },
  "sort": [
    {
      "occurred_at": {
        "order": "asc"
      }
    }
  ]
}
```

**Kết quả dự kiến:** `e1`, `e2`, `e3` theo thứ tự thời điểm tăng dần; **không có `e4`**. Ranh giới UTC tương ứng là từ `2026-11-28T17:00:00Z` đến trước `2026-11-29T17:00:00Z`.

### 5.2. Sử dụng tham số `time_zone` trong `range`

Khi client gửi **chuỗi thời gian địa phương không chứa offset**, bạn có thể chỉ rõ zone ở cấp query:

```http
GET /event_time_lab/_search
{
  "query": {
    "range": {
      "occurred_at": {
        "time_zone": "Asia/Ho_Chi_Minh",
        "gte": "2026-11-29T00:00:00",
        "lt": "2026-11-30T00:00:00"
      }
    }
  }
}
```

Kết quả cũng là ba document đầu. Elasticsearch chuyển các giá trị thời gian trong query sang UTC theo `time_zone`. Có thể dùng offset `+07:00` khi phù hợp, nhưng **IANA zone ID** có lợi hơn ở vùng có DST vì quy tắc múi giờ thay đổi theo lịch.

**Đừng cộng trừ offset hai lần.** Nếu client đã cung cấp `2026-11-29T00:00:00+07:00`, mốc này đã chỉ rõ instant. Khi dùng `time_zone` để diễn giải input không offset, hãy thống nhất hợp đồng API ở lớp ứng dụng và có kiểm thử ranh giới.

### 5.3. `now` và date math

Elasticsearch hỗ trợ các biểu thức như:

| Biểu thức | Cách đọc |
|---|---|
| `now` | Thời điểm hệ thống hiện tại |
| `now-24h` | 24 giờ trước theo khoảng thời gian trôi qua |
| `now-7d/d` | Lấy thời điểm 7 ngày trước rồi làm tròn theo ngày, với quy tắc zone của truy vấn nếu có |
| `now/d` | Đầu ngày hiện tại theo quy tắc làm tròn/zone áp dụng |
| `now+1d/d` | Đầu ngày kế tiếp theo cách biểu thức được làm tròn |
| `2026-11-29||/d` | Làm tròn ngày từ mốc ngày cho trước |

Ví dụ lấy **ngày hiện tại theo múi giờ Việt Nam**:

```http
GET /event_time_lab/_search
{
  "query": {
    "range": {
      "occurred_at": {
        "time_zone": "Asia/Ho_Chi_Minh",
        "gte": "now/d",
        "lt": "now+1d/d"
      }
    }
  }
}
```

**Điểm mấu chốt:** `now` luôn đại diện cho thời điểm hiện tại theo UTC; tham số `time_zone` **không đổi chính bản thân `now`**. Tuy nhiên, nó **ảnh hưởng việc diễn giải và làm tròn `now/d`** theo ngày ở múi giờ chỉ định. Một truy vấn `gte: "now-24h"` là **24 giờ gần nhất**, không nhất thiết là “hôm qua” trên lịch người dùng.

Ở nơi có daylight saving time, ngày lịch có thể dài **23 hoặc 25 giờ**. Để truy vấn “hôm nay”, hãy chọn múi giờ nghiệp vụ rồi chuyển **đầu ngày hiện tại** và **đầu ngày kế tiếp** sang UTC; không tự mặc định mọi ngày có đúng 86.400 giây.

### 5.4. Các thành phần ngày bị bỏ thiếu

Một giá trị `2026-11` không đồng nghĩa một thời điểm đầy đủ. Khi dùng range query với các ngày chưa đủ thành phần, Elasticsearch có quy tắc **điền các thành phần còn thiếu** và quy tắc **làm tròn theo `gt`/`gte`/`lt`/`lte`**. Các quy tắc này có thể dẫn tới khoảng khác kỳ vọng.

Thực hành tốt: để biểu diễn một ngày hoặc một tháng nghiệp vụ, phía ứng dụng hãy **tính rõ ranh giới đầu và cuối**, dùng `gte` cho đầu khoảng và `lt` cho đầu khoảng kế tiếp. Khi cần interval động, kiểm thử mọi trường hợp quanh ranh giới năm, DST và định dạng khác nhau.

## 6. Aggregation theo ngày: UTC khác ngày địa phương

`date_histogram` nhóm các document theo các bucket thời gian; bucket được tính từ timestamp trong trục UTC, nhưng có thể được **làm tròn theo múi giờ nghiệp vụ** bằng `time_zone`.

### 6.1. Group theo ngày UTC

```http
GET /event_time_lab/_search
{
  "size": 0,
  "aggs": {
    "events_per_utc_day": {
      "date_histogram": {
        "field": "occurred_at",
        "calendar_interval": "day",
        "time_zone": "UTC"
      }
    }
  }
}
```

Kỳ vọng: bucket **2026-11-28 UTC** có `doc_count=2` (`e1`, `e2`); bucket **2026-11-29 UTC** có `doc_count=2` (`e3`, `e4`).

### 6.2. Group theo ngày Việt Nam

```http
GET /event_time_lab/_search
{
  "size": 0,
  "aggs": {
    "events_per_vn_day": {
      "date_histogram": {
        "field": "occurred_at",
        "calendar_interval": "day",
        "time_zone": "Asia/Ho_Chi_Minh",
        "format": "yyyy-MM-dd"
      }
    }
  }
}
```

Kỳ vọng:

| `key_as_string` | `doc_count` | Sự kiện |
|---|---:|---|
| `2026-11-29` | 3 | `e1`, `e2`, `e3` |
| `2026-11-30` | 1 | `e4` |

Trong bucket, `key` là thời điểm bắt đầu bucket dưới dạng epoch milliseconds, còn `key_as_string` là chuỗi được định dạng. `format: "yyyy-MM-dd"` điều khiển **cách hiển thị ngày**, không đổi timestamp gốc. `time_zone` điều khiển **ranh giới bucket**. Không đổi `_source` hoặc dữ liệu index khi chạy aggregation.

### 6.3. `calendar_interval` và `fixed_interval`

| Thuộc tính | `calendar_interval` | `fixed_interval` |
|---|---|---|
| Mục đích | Nhóm theo lịch: ngày, tuần, tháng, quý, năm | Nhóm theo khoảng thời gian tuyệt đối cố định |
| Ví dụ | `day`, `1M`, `week` | `24h`, `12h`, `30m` |
| Độ dài | Có thể thay đổi theo lịch/DST, ví dụ tháng 28–31 ngày | Khoảng duration cố định |
| Tình huống | Báo cáo doanh thu theo **ngày địa phương** | Quan sát telemetry theo cửa sổ **30 phút** |

Không dùng `calendar_interval: "2d"` vì calendar interval chỉ hỗ trợ **một đơn vị** (ví dụ `day`); nếu cần cửa sổ 48 giờ cố định, sử dụng `fixed_interval: "48h"`. Với yêu cầu “mỗi ngày theo lịch địa phương”, `calendar_interval: "day"` cùng IANA zone là lựa chọn rõ nghĩa hơn `fixed_interval: "24h"`.

Ví dụ bucket nửa giờ:

```http
GET /event_time_lab/_search
{
  "size": 0,
  "aggs": {
    "every_30m": {
      "date_histogram": {
        "field": "occurred_at",
        "fixed_interval": "30m",
        "time_zone": "Asia/Ho_Chi_Minh",
        "min_doc_count": 1
      }
    }
  }
}
```

### 6.4. DST và ranh giới ngày đặc biệt

Việt Nam hiện dùng `Asia/Ho_Chi_Minh` (UTC+07:00) không có chuyển DST, nên một ngày dân sự thông thường dài 24 giờ. Nhưng vùng `America/New_York` có DST: ngày bắt đầu chuyển sang giờ mùa hè có thể **23 giờ**, ngày quay lại giờ tiêu chuẩn có thể **25 giờ**. Mốc chuyển mùa và quy tắc pháp lý có thể thay đổi, vì thế nên sử dụng **tên zone** cho nghiệp vụ theo lịch địa phương.

Ví dụ khi tính báo cáo theo New York:

```http
GET /event_time_lab/_search
{
  "size": 0,
  "aggs": {
    "local_day": {
      "date_histogram": {
        "field": "occurred_at",
        "calendar_interval": "day",
        "time_zone": "America/New_York"
      }
    }
  }
}
```

Elasticsearch dựa trên quy tắc time zone khi xác định đầu ngày. Khi debug, đừng so đơn thuần hiệu số `key` giữa mọi cặp bucket ngày và đòi lúc nào cũng đúng 86.400.000 ms.

## 7. Sắp xếp, hiển thị và độ chính xác với `date_nanos`

### 7.1. Phân biệt `_source`, `fields` và giá trị sort

```http
GET /event_time_lab/_search
{
  "query": {
    "match_all": {}
  },
  "size": 10,
  "sort": [
    {
      "measured_at_nanos": {
        "order": "asc"
      }
    }
  ],
  "fields": [
    {
      "field": "occurred_at",
      "format": "strict_date_optional_time"
    },
    {
      "field": "measured_at_nanos",
      "format": "strict_date_optional_time_nanos"
    }
  ]
}
```

Với dữ liệu lab, các event được sắp xếp theo instant tăng dần. Hãy đọc đồng thời `_source`, `fields` và `sort` trong response:

- `_source` thường phản ánh JSON gốc, gồm các chuỗi offset mà client đã gửi; trừ trường hợp cấu hình source đặc biệt như **synthetic `_source`**.
- `fields` truy xuất giá trị theo mapping và `format` đã yêu cầu. `strict_date_optional_time_nanos` giúp hiển thị phần giây tới nano giây nếu giá trị có độ chính xác đó.
- Giá trị số trong `sort` của `date_nanos` mặc định được biểu diễn ở độ phân giải **nano giây kể từ epoch**, khác với ý nghĩa `epoch_millis` khi nhập số vào field. Đừng nhầm hai giao diện này.

Thử một cặp event cách nhau đúng **một nanosecond**:

```http
PUT /event_time_lab/_doc/nano-a?refresh=wait_for
{
  "event_id": "nano-a",
  "category": "precision",
  "message": "Sự kiện A",
  "occurred_at": "2026-11-29T10:00:00.123456789+07:00",
  "measured_at_nanos": "2026-11-29T10:00:00.123456789+07:00"
}

PUT /event_time_lab/_doc/nano-b?refresh=wait_for
{
  "event_id": "nano-b",
  "category": "precision",
  "message": "Sự kiện B",
  "occurred_at": "2026-11-29T10:00:00.123456790+07:00",
  "measured_at_nanos": "2026-11-29T10:00:00.123456790+07:00"
}

GET /event_time_lab/_search
{
  "query": {
    "term": { "category": "precision" }
  },
  "sort": [
    {
      "measured_at_nanos": { "order": "asc" }
    }
  ],
  "fields": [
    {
      "field": "measured_at_nanos",
      "format": "strict_date_optional_time_nanos"
    },
    {
      "field": "occurred_at",
      "format": "strict_date_optional_time"
    }
  ]
}
```

**Kỳ vọng:** `measured_at_nanos` phân biệt hai instant chênh nhau 1 ns; `occurred_at` ở độ phân giải **mili giây** không bảo toàn khác biệt nano giây của hai giá trị đầu vào. Không sử dụng `date` để bảo đảm thứ tự duy nhất cho nhiều sự kiện trong cùng một millisecond; cần tie-breaker như ID hoặc sequence nếu nghiệp vụ yêu cầu.

### 7.2. Giới hạn của aggregation trên `date_nanos`

Elasticsearch lưu `date_nanos` ở độ phân giải nano giây, nhưng tài liệu chính thức ghi rõ **aggregations vẫn xử lý ở độ phân giải mili giây**, và transforms cũng chịu giới hạn liên quan. Vì vậy:

- Sort/range theo `date_nanos` thích hợp khi cần độ chính xác dưới ms.
- Một `date_histogram` theo từng millisecond hoặc theo ngày **không** phải phương tiện chứng minh hệ thống có bucket riêng cho từng nanosecond.
- Nếu cần phân tích phân bố chênh lệch nano giây hoặc tính toán cực nhỏ, hãy xác định công cụ phân tích và phép đo thật sự hỗ trợ độ phân giải này; kiểm thử chính xác trên bản Elasticsearch đang chạy.

## 8. Java/Spring Boot: tránh lỗi đơn vị và kiểu thời gian

Elasticsearch Java API Client và Spring Data Elasticsearch làm việc với JSON, vì vậy việc chọn kiểu dữ liệu ở lớp Java ảnh hưởng trực tiếp chất lượng mapping.

| Kiểu Java | Biểu diễn | Khuyến nghị |
|---|---|---|
| `Instant` | Khoảnh khắc tuyệt đối trên timeline UTC | Phù hợp nhất cho `createdAt`, `occurredAt`, log/event timestamp |
| `OffsetDateTime` | Ngày giờ kèm offset cụ thể | Hữu ích khi nhận dữ liệu ISO có offset; chuẩn hóa về `Instant` khi cần |
| `ZonedDateTime` | Ngày giờ với quy tắc múi giờ IANA | Dùng khi quy tắc theo địa phương/DST quan trọng |
| `LocalDateTime` | Ngày giờ **không có offset/zone** | Không nên đưa thẳng vào Elasticsearch như một instant nếu chưa biết múi giờ |
| `LocalDate` | Chỉ ngày trên lịch | Phù hợp với giá trị nghiệp vụ “ngày”; cần quy ước timezone khi chuyển thành instant |
| `long` epoch | Số nguyên timestamp | Phải đặt tên/contract rõ là seconds, milliseconds hay nanoseconds |

### 8.1. Chuyển giờ Việt Nam sang UTC trong Java

```java
import java.time.Instant;
import java.time.LocalDate;
import java.time.LocalDateTime;
import java.time.ZoneId;
import java.time.ZonedDateTime;

ZoneId businessZone = ZoneId.of("Asia/Ho_Chi_Minh");

LocalDateTime localEvent = LocalDateTime.of(2026, 11, 29, 9, 30);
ZonedDateTime zoned = localEvent.atZone(businessZone);
Instant occurredAt = zoned.toInstant();
System.out.println(occurredAt); // 2026-11-29T02:30:00Z

LocalDate businessDay = LocalDate.of(2026, 11, 29);
Instant from = businessDay.atStartOfDay(businessZone).toInstant();
Instant until = businessDay.plusDays(1).atStartOfDay(businessZone).toInstant();
// Dùng [from, until) để query trọn một ngày theo múi giờ nghiệp vụ.
```

Với vùng có DST, một `LocalDateTime` có thể **không tồn tại** (giờ bị nhảy qua) hoặc **mơ hồ** (giờ bị lặp). Khi hệ thống nhận lịch hẹn/giờ địa phương, cần chính sách rõ ràng cho những trường hợp này thay vì phụ thuộc mặc định của thư viện.

### 8.2. Không nhầm epoch seconds, millis và nanos

```java
Instant timestamp = Instant.parse("2026-11-29T02:30:00Z");
long epochMillis = timestamp.toEpochMilli();
long epochSeconds = timestamp.getEpochSecond();

// Giữ đầy đủ phần nano giây bằng Instant, không nhân bừa số milliseconds.
Instant precise = Instant.parse("2026-11-29T02:30:00.123456789Z");
System.out.println(precise.getNano()); // 123456789
```

Trong REST JSON, nếu mapping đang dùng `epoch_millis` thì truyền `epochMillis`; nếu hệ thống đối tác gửi seconds, hãy chuyển đổi bằng cách có kiểm tra giới hạn số nguyên hoặc khai báo riêng `epoch_second`. Không truyền thẳng `getEpochSecond()` vào một field `date` mặc định rồi mong nó được hiểu là giây.

### 8.3. Gợi ý Spring Data Elasticsearch

Với Spring Data Elasticsearch, field mang thời điểm nghiệp vụ thường dùng `Instant` và khai báo mapping rõ ràng, ví dụ cấu trúc minh họa:

```java
import java.time.Instant;

import org.springframework.data.annotation.Id;
import org.springframework.data.elasticsearch.annotations.Document;
import org.springframework.data.elasticsearch.annotations.Field;
import org.springframework.data.elasticsearch.annotations.FieldType;

@Document(indexName = "learning_events")
public class LearningEvent {
    @Id
    private String id;

    @Field(type = FieldType.Date)
    private Instant occurredAt;

    // Constructor/getters/setters bỏ qua để tập trung vào mapping.
}
```

Khi cần `date_nanos`, kiểm tra phiên bản Spring Data, hỗ trợ `FieldType.Date_Nanos` (nếu có) và định dạng serializer/converter tương ứng với dependency thực tế. Trong production, đối chiếu bảng tương thích Spring Boot/Spring Data/Elasticsearch, xác nhận JSON đầu ra có offset/đơn vị đúng và dùng integration test với cluster chạy thật để kiểm tra round-trip.

## 9. Đổi mapping khi đã index dữ liệu

Kiểu field thường **không thể đổi trực tiếp** trên một field đã tồn tại, ví dụ từ `date` sang `date_nanos` hoặc ngược lại qua `PUT /{index}/_mapping`. Nếu cần đổi kiểu/format hay semantics, thông thường phải:

1. Tạo index thế hệ mới với mapping chính xác.
2. Chuẩn hóa hoặc chuyển đổi dữ liệu nguồn; với giá trị ISO thiếu offset, phải tìm được zone theo nghiệp vụ.
3. `_reindex` sang index mới (có thể kèm ingest pipeline/script chuyển đổi theo yêu cầu).
4. So số lượng và **nội dung** document, query theo ranh giới, sort, `date_histogram` ở nhiều time zone.
5. Đồng bộ dữ liệu mới phát sinh trong lúc reindex; kiểm tra tính nhất quán trước khi chuyển alias.
6. Chuyển alias đọc/ghi qua **Aliases API** rồi theo dõi lỗi và kết quả; giữ phương án rollback/khôi phục đã kiểm thử.

`_reindex` **không tự sao chép toàn bộ mappings/settings** sang index đích. Đổi alias có thể là một cập nhật nguyên tử trên cluster state, nhưng **không tự bảo đảm** những ghi phát sinh trong lúc migration đã được chuyển đầy đủ.

Ví dụ tạo một index mới có độ phân giải nanosecond:

```http
PUT /event_time_lab_v2
{
  "mappings": {
    "properties": {
      "event_id": { "type": "keyword" },
      "message": { "type": "text" },
      "category": { "type": "keyword" },
      "occurred_at": {
        "type": "date_nanos",
        "format": "strict_date_optional_time_nanos||epoch_millis"
      }
    }
  }
}
```

**Lưu ý:** Nếu dữ liệu cũ ở field `occurred_at` đã được lập chỉ mục là `date`, có thể phần nanosecond ban đầu không còn trong dữ liệu đã chuẩn hóa (tùy `_source` và pipeline nguồn). Chuyển sang `date_nanos` không tự khôi phục độ chính xác đã mất. Bản ghi có thời điểm ngoài miền 1970–2262 có thể không tương thích với kiểu đích.

## 10. Lỗi thường gặp và cách chẩn đoán

| Hiện tượng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| `mapper_parsing_exception` khi index chuỗi thời gian | Chuỗi không khớp `format`, ngày không hợp lệ hoặc thiếu phần bắt buộc | Kiểm tra input, dùng ISO 8601 có offset, đối chiếu `GET /{index}/_mapping` |
| Tìm kiếm theo ngày Việt Nam thiếu bản ghi đầu ngày | Query dùng ranh giới **UTC midnight** thay vì midnight Việt Nam | Tính `start/end` theo `Asia/Ho_Chi_Minh` hoặc dùng `range.time_zone` |
| Timestamp lệch 7 giờ | Chuỗi thời gian địa phương được diễn giải là UTC, hoặc chuyển zone hai lần | Chuẩn hóa producer với `ZonedDateTime/OffsetDateTime`, kiểm tra `Z` và `+07:00` |
| Ngày 29/11 trong `_source`, nhưng bucket histogram nằm ở 28/11 UTC | Bucket theo UTC trong khi dữ liệu nhập có offset địa phương | Thêm `date_histogram.time_zone` theo zone nghiệp vụ |
| Epoch số cho ra ngày 1970 hoặc rất xa tương lai | Nhầm **seconds** và **milliseconds** | Xác minh đơn vị tại nguồn và mapping `epoch_millis/epoch_second` |
| `date_nanos` từ chối timestamp rất cũ | Ngoài khoảng năm 1970–2262 | Dùng `date` nếu miền thời gian rộng quan trọng hơn độ chính xác nano giây |
| Hai sự kiện cách 1 ns có cùng thời điểm khi xem field `date` | `date` chỉ có độ phân giải mili giây | Dùng `date_nanos` hoặc sequence ID khi thực sự cần |
| Aggregation trên `date_nanos` không phân biệt từng nanosecond | Giới hạn độ phân giải mili giây của aggregations | Dùng phương pháp phân tích khác và kiểm thử giới hạn |
| `YYYY-MM-dd` cho kết quả lạ cuối năm | `YYYY` là week-based year trong nhiều pattern | Dùng `yyyy-MM-dd` cho ngày dương lịch thông thường |
| Kết quả tính “ngày hôm qua” sai vào thời điểm DST | Cố trừ 24h thay vì tính ranh giới lịch ở zone | Tính hai mốc đầu ngày với IANA time zone |
| Không cập nhật được `date` → `date_nanos` bằng PUT mapping | Không thể đổi trực tiếp kiểu field đã tồn tại | Tạo index mới, reindex/đồng bộ, chuyển alias |
| JavaScript xử lý sai sort value của `date_nanos` | Số epoch nanoseconds vượt độ chính xác số nguyên của `Number` | Dùng chuỗi ISO, BigInt/codec phù hợp và thống nhất serialization |

Khi phát sinh lỗi, luôn ghi nhận **version Elasticsearch**, mapping thực tế, nguyên gốc giá trị JSON gửi vào, response `error.type`/`error.reason`, zone của hệ thống nguồn, và cách client serialize `Instant`. Không nên “sửa” bằng cách tắt validate date hoặc đổi `time_zone` một cách ngẫu nhiên.

## 11. Checklist kiểm tra đúng thời gian trước khi triển khai

- [ ] Đã biết dữ liệu là **instant**, **ngày trên lịch** hay **giờ địa phương** có liên quan múi giờ cụ thể.
- [ ] Đã thống nhất input ISO 8601 với offset/Z hoặc đơn vị epoch, không trộn seconds với millis.
- [ ] Đã chọn `date` hay `date_nanos` theo độ phân giải **thực của nguồn** và miền ngày cần hỗ trợ.
- [ ] Đã xác định `format` và chuẩn hóa các biến thể cũ trước khi ingest.
- [ ] Các truy vấn theo ngày dùng **`gte start` và `lt nextStart`**, không gắn cứng “23:59:59.999”.
- [ ] `date_histogram` chỉ rõ `time_zone` khi yêu cầu thống kê theo lịch địa phương.
- [ ] Đã kiểm tra các mốc gần nửa đêm UTC, nửa đêm địa phương, cuối tháng, năm nhuận và DST nếu có.
- [ ] Java/Spring Data serialize `Instant`/`OffsetDateTime` đúng cách; log/API key bảo mật và không rò rỉ dữ liệu cá nhân.
- [ ] Khi đổi mapping, đã có kế hoạch index mới + reindex + alias và đối chiếu dữ liệu đầy đủ.

## 12. Câu hỏi tự kiểm tra

**Câu 1.** Hai giá trị `2026-11-29T09:30:00+07:00` và `2026-11-29T02:30:00Z` có mô tả hai sự kiện khác nhau không?  
*Đáp án:* Không. Chúng biểu diễn cùng một instant.

**Câu 2.** Field `date` có giữ được chênh lệch 1 nanosecond giữa hai document không?  
*Đáp án:* Không. `date` có độ phân giải mili giây; nếu cần nano giây, xem `date_nanos`.

**Câu 3.** Vì sao `date_nanos` không phù hợp cho timestamp năm 1900?  
*Đáp án:* Miền hỗ trợ của kiểu `date_nanos` bị giới hạn khoảng 1970–2262 do biểu diễn bằng số nguyên long ở độ phân giải nano giây.

**Câu 4.** Query “mọi sự kiện ngày 29/11 theo giờ Việt Nam” nên sử dụng ranh giới nào ở UTC?  
*Đáp án:* `gte 2026-11-28T17:00:00Z` và `lt 2026-11-29T17:00:00Z`.

**Câu 5.** Vì sao `now-24h` khác “hôm qua” tại New York?  
*Đáp án:* `now-24h` là cửa sổ trôi qua 24 giờ; ngày lịch có thể dài 23/25 giờ khi đổi DST và phụ thuộc thời điểm hiện tại.

**Câu 6.** `date_histogram` cần `calendar_interval: day` hay `fixed_interval: 24h` cho báo cáo ngày địa phương?  
*Đáp án:* Thông thường chọn `calendar_interval: day` cùng IANA zone để bucket theo lịch địa phương.

**Câu 7.** Nếu lưu timestamp bằng `date_nanos`, aggregation tự động chính xác đến nanosecond chưa?  
*Đáp án:* Chưa. Tài liệu Elastic nêu aggregations vẫn giới hạn ở độ phân giải mili giây.

**Câu 8.** Khi thiết kế Java entity cho sự kiện tuyệt đối, nên ưu tiên `Instant` hay `LocalDateTime`?  
*Đáp án:* `Instant`; `LocalDateTime` không chứa offset/zone, dễ tạo ambiguity nếu chưa được diễn giải theo zone.

**Câu 9.** Muốn thay kiểu `occurred_at` từ `date` sang `date_nanos` cho index đang hoạt động, có thể sửa mapping tại chỗ không?  
*Đáp án:* Không. Cần index mới, chiến lược dữ liệu/reindex và chuyển alias.

## 13. Tài liệu tham khảo chính thức

1. [Date field type — độ phân giải và format mặc định](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/date).
2. [Date nanoseconds field type — miền 1970–2262, độ chính xác, hạn chế aggregation](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/date_nanos).
3. [Date format — built-in và custom date patterns](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/mapping-date-format).
4. [Range query — `time_zone`, date math và xử lý thành phần ngày thiếu](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-range-query).
5. [Date histogram aggregation — calendar/fixed interval, time zone, DST](https://www.elastic.co/docs/reference/aggregations/search-aggregations-bucket-datehistogram-aggregation).
6. [Elasticsearch date math expressions](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/common-options#date-math).
7. [Search API — sorting, `fields` và `_source`](https://www.elastic.co/docs/api/elasticsearch/operation/operation-search).
8. [Elasticsearch Java API Client](https://www.elastic.co/docs/reference/elasticsearch/clients/java).
9. [Spring Data Elasticsearch reference](https://docs.spring.io/spring-data/elasticsearch/reference/).
10. [Reindex API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-reindex) và [Aliases API](https://www.elastic.co/docs/api/elasticsearch/operation/operation-indices-update-aliases).

## 14. Dọn dữ liệu lab khi hoàn tất

Chỉ chạy các lệnh sau khi chắc chắn các index được tạo trong **môi trường thử nghiệm riêng** và không chứa dữ liệu cần giữ:

```http
DELETE /event_time_lab
DELETE /event_time_lab_v2
DELETE /mapping_format_lab
```

Các lệnh này xóa index và dữ liệu bên trong. Không dùng với index thật của ứng dụng hoặc index dùng chung.
