# Calendar interval, fixed interval, múi giờ và giờ mùa hè

**Chương:** Aggregation cơ bản  
**Module:** DATABASE_ENGINE_SEARCH_ELASTICSEARCH  
**Phạm vi:** Gom nhóm dữ liệu thời gian bằng `date_histogram`; chọn `calendar_interval` hoặc `fixed_interval`; xác định ranh giới bucket theo UTC hoặc múi giờ địa phương; xử lý daylight saving time (DST), offset, khoảng thời gian không có dữ liệu và các bucket rỗng. Bài học dùng ví dụ sự kiện, đơn hàng và metric vận hành; đồng thời thực hành REST API, sub-aggregation và tích hợp Java/Spring Data Elasticsearch.

## 1. Bài toán: biểu đồ theo ngày phải có nghĩa đúng với người dùng

Một hệ thống thương mại điện tử lưu thời điểm tạo đơn hàng trong field `created_at`. Dashboard cần trả lời:

- Hôm nay có bao nhiêu đơn hàng?
- Doanh thu từng ngày trong tháng?
- Lưu lượng theo từng giờ tại văn phòng New York?
- So sánh doanh số theo tháng, quý và năm?
- Có ngày nào không phát sinh đơn hàng nhưng vẫn phải xuất hiện trên biểu đồ với giá trị 0?

Một hệ thống khác ghi log máy chủ theo timestamp UTC. Đội vận hành cần thống kê số request mỗi 5 phút hoặc mỗi 15 phút, bất kể lịch tháng/ngày.

Các câu hỏi trên đều liên quan đến việc chia thời gian thành các **bucket**. Nhưng không phải bucket thời gian nào cũng có cùng độ dài:

- Một tháng có 28, 29, 30 hoặc 31 ngày.
- Một năm có 365 hoặc 366 ngày.
- Một ngày địa phương có thể có 23 hoặc 25 giờ khi đổi giờ mùa hè.
- Một fixed interval 15 phút biểu diễn 15 phút thời gian đã trôi qua; nếu áp dụng timezone có DST, vẫn cần kiểm tra ranh giới bucket quanh thời điểm đổi giờ.

Elasticsearch cung cấp `date_histogram` để gom document theo thời gian. Hai cách xác định khoảng thời gian chính là:

- **Calendar interval:** theo đơn vị lịch như ngày, tuần, tháng, quý, năm; có xét quy tắc múi giờ và DST.
- **Fixed interval:** theo bội số đơn vị thời gian cố định như 15 phút, 6 giờ, 24 giờ; không biểu diễn tháng hoặc tuần theo lịch.

Chọn sai interval có thể làm biểu đồ lệch ngày, tạo bucket trống không mong muốn hoặc tính sai số liệu khi DST bắt đầu/kết thúc.

### Mục tiêu học tập

Sau bài này, người học có thể:

- Giải thích cách `date_histogram` làm tròn timestamp về ranh giới bucket.
- Phân biệt `calendar_interval` và `fixed_interval`.
- Chọn đúng interval cho báo cáo ngày/tháng và metric theo thời lượng cố định.
- Dùng `time_zone` với IANA timezone hoặc UTC offset.
- Giải thích ngày 23/25 giờ và giờ địa phương bị lặp hoặc không tồn tại khi DST đổi.
- Hiểu vai trò của `offset`, `format`, `min_doc_count`, `extended_bounds`, `hard_bounds` và `missing`.
- Kết hợp date histogram với query filter và sub-aggregation.
- Đọc `key`, `key_as_string`, `doc_count` và metric trong response.
- Xây lab kiểm tra DST và tránh lỗi khi hiển thị biểu đồ.
- Tích hợp aggregation vào Java/Spring Data Elasticsearch.

## 2. Date histogram chia document thành bucket như thế nào?

`date_histogram` là bucket aggregation dành cho field kiểu `date` hoặc `date_nanos`. Elasticsearch đọc giá trị thời gian của từng document, làm tròn xuống ranh giới bucket gần nhất rồi đưa document vào bucket đó.

Ví dụ với bucket theo ngày UTC:

~~~text
Document timestamp: 2026-05-12T17:42:00Z
Calendar interval: 1d
Bucket key:         2026-05-12T00:00:00Z
~~~

Các document có thời gian nằm trong cùng khoảng ngày được gom vào một bucket; bucket có thể chứa các sub-aggregation như tổng doanh thu, số đơn, trung bình latency hoặc phân nhóm theo category.

~~~mermaid
flowchart TD
    A["Document có timestamp"] --> B["Đọc field date"]
    B --> C["Chuyển theo time_zone nếu có"]
    C --> D["Làm tròn về bucket boundary"]
    D --> E["Bucket theo key thời gian"]
    E --> F["doc_count"]
    E --> G["Sub-aggregations: sum, avg, terms..."]
~~~

Ví dụ request:

~~~http
POST /orders/_search
{
  "size": 0,
  "aggs": {
    "orders_by_day": {
      "date_histogram": {
        "field": "created_at",
        "calendar_interval": "1d"
      }
    }
  }
}
~~~

`size: 0` yêu cầu không trả danh sách search hits; response tập trung vào aggregation. Nếu không khai báo `time_zone`, việc làm tròn bucket mặc định dùng UTC.

### 2.1. Bucket key và kết quả

Mỗi bucket thường có:

| Trường | Ý nghĩa |
|---|---|
| `key` | Timestamp epoch milliseconds của ranh giới bucket |
| `key_as_string` | Cùng thời điểm đó được định dạng thành chuỗi ngày/giờ |
| `doc_count` | Số document thuộc bucket |
| Tên sub-aggregation | Kết quả metric hoặc bucket con được tính trên document trong bucket |

Response rút gọn:

~~~json
{
  "aggregations": {
    "orders_by_day": {
      "buckets": [
        {
          "key_as_string": "2026-05-12",
          "key": 1778544000000,
          "doc_count": 18
        },
        {
          "key_as_string": "2026-05-13",
          "key": 1778630400000,
          "doc_count": 25
        }
      ]
    }
  }
}
~~~

Các timestamp và số lượng trên chỉ minh họa cấu trúc. `key` là mốc thời gian dạng epoch milliseconds; `key_as_string` là cách hiển thị. Đừng dùng chuỗi hiển thị làm khóa thời gian duy nhất nếu có DST và giờ địa phương có thể lặp.

## 3. Calendar interval: gom theo đơn vị lịch

`calendar_interval` phù hợp khi ý nghĩa nghiệp vụ gắn với lịch:

- Mỗi ngày địa phương.
- Mỗi tuần.
- Mỗi tháng dương lịch.
- Mỗi quý.
- Mỗi năm.

Ví dụ:

~~~http
POST /orders/_search
{
  "size": 0,
  "aggs": {
    "sales_by_month": {
      "date_histogram": {
        "field": "created_at",
        "calendar_interval": "1M",
        "format": "yyyy-MM"
      }
    }
  }
}
~~~

`1M` là một tháng lịch. Chữ `M` viết hoa để phân biệt tháng với `m` là phút trong các time expressions.

### 3.1. Các calendar interval thường dùng

| Đơn vị | Giá trị thường dùng | Ranh giới |
|---|---|---|
| Phút | `minute` hoặc `1m` | Đầu mỗi phút |
| Giờ | `hour` hoặc `1h` | Đầu mỗi giờ |
| Ngày | `day` hoặc `1d` | Đầu ngày trong timezone đã chọn |
| Tuần | `week` hoặc `1w` | Đầu tuần theo lịch |
| Tháng | `month` hoặc `1M` | Đầu tháng |
| Quý | `quarter` hoặc `1q` | Đầu quý |
| Năm | `year` hoặc `1y` | Đầu năm |

Calendar interval là một đơn vị lịch đơn. Ví dụ `calendar_interval: "2d"` không hợp lệ; Elasticsearch không diễn giải hai ngày lịch thành một calendar interval. Nếu cần bucket mỗi 2 ngày theo thời lượng cố định, hãy cân nhắc `fixed_interval: "48h"` và hiểu ranh giới bucket của lựa chọn đó.

### 3.2. Tháng, quý và năm không có độ dài cố định

Không thể xem một tháng là 30 ngày trong mọi trường hợp:

| Khoảng lịch | Độ dài có thể gặp |
|---|---|
| Tháng 2 | 28 hoặc 29 ngày |
| Tháng 4, 6, 9, 11 | 30 ngày |
| Tháng 1, 3, 5, 7, 8, 10, 12 | 31 ngày |
| Quý | 90, 91 hoặc 92 ngày |
| Năm | 365 hoặc 366 ngày |

Nếu dashboard hiển thị doanh thu theo tháng, dùng `calendar_interval: "1M"`. Dùng `fixed_interval: "30d"` sẽ tạo các đoạn 30 ngày, không phải tháng dương lịch.

### 3.3. Khi nào chọn calendar interval?

- Báo cáo tài chính theo ngày/tháng/quý/năm.
- Dashboard doanh số theo ngày địa phương.
- Số liệu vận hành được xem theo ca/ngày làm việc địa phương.
- Báo cáo theo tuần/tháng mà ranh giới phải theo lịch của tổ chức.

Nếu nghiệp vụ nói "mỗi ngày", cần hỏi đó là ngày UTC, ngày theo múi giờ cửa hàng hay ngày theo múi giờ người dùng. Đơn vị ngày chưa đủ để xác định ranh giới bucket.

## 4. Fixed interval: gom theo thời lượng cố định

`fixed_interval` dùng khi muốn chia thời gian thành các khoảng có độ dài theo đơn vị SI:

- 30 giây.
- 5 phút.
- 15 phút.
- 6 giờ.
- 24 giờ.
- 30 ngày.

Ví dụ gom request mỗi 15 phút:

~~~http
POST /http-logs/_search
{
  "size": 0,
  "aggs": {
    "requests_every_15_minutes": {
      "date_histogram": {
        "field": "@timestamp",
        "fixed_interval": "15m"
      }
    }
  }
}
~~~

### 4.1. Đơn vị fixed interval

| Đơn vị | Ví dụ | Độ dài |
|---|---|---:|
| Millisecond | `500ms` | 500 ms |
| Second | `30s` | 30 giây |
| Minute | `5m` | 300 giây |
| Hour | `6h` | 21.600 giây |
| Day | `1d` hoặc `24h` | 86.400 giây |

Fixed interval hỗ trợ bội số của các đơn vị thời lượng này. Nó không có đơn vị tháng/quý/năm vì các khoảng đó không có số giây cố định. Các biểu thức như `2w` không phải fixed time unit được hỗ trợ trong date histogram.

### 4.2. Fixed 24 giờ không phải một ngày lịch

Trong UTC, `fixed_interval: "24h"` tạo các khoảng 86.400 giây. Một ngày lịch ở timezone có DST có thể chỉ kéo dài 23 hoặc 25 giờ. Vì vậy:

- "Doanh thu mỗi ngày địa phương" thường cần calendar interval.
- "Mỗi cửa sổ 86.400 giây" cần fixed interval và thường nên bucket theo UTC nếu yêu cầu thời lượng phải chính xác.
- "Mỗi 15 phút theo đồng hồ địa phương" cần kiểm tra kỹ timezone/DST và cách hệ thống mong muốn xử lý giờ bị thiếu hoặc lặp.

Khi dùng `time_zone` có DST, việc điều chỉnh ranh giới bucket theo timezone vẫn có thể làm bucket gần thời điểm đổi giờ có độ dài thực tế khác bucket kế cận. Elasticsearch ghi nhận ví dụ `fixed_interval: "12h"` có thể tạo bucket 11 giờ ở buổi sáng ngày bắt đầu DST. Vì vậy nếu yêu cầu là thời lượng tuyệt đối, hãy bucket theo UTC; nếu yêu cầu là thời gian theo lịch địa phương, hãy dùng calendar interval và kiểm thử ngày đổi giờ.

### 4.3. Khi nào chọn fixed interval?

- Metric latency hoặc throughput theo cửa sổ 5/15/60 phút.
- Monitoring cần so sánh các cửa sổ thời lượng bằng nhau.
- Phân tích event stream theo khoảng giây/phút/giờ cố định.
- Tính rate trên các time window có độ dài cố định.

## 5. Calendar và fixed: chọn theo câu hỏi nghiệp vụ

| Câu hỏi | Lựa chọn thường phù hợp | Lý do |
|---|---|---|
| Doanh thu từng tháng | `calendar_interval: "1M"` | Theo tháng dương lịch |
| Số đơn từng ngày tại cửa hàng New York | `calendar_interval: "1d"` + timezone cửa hàng | Theo ngày địa phương, có DST |
| Request mỗi 5 phút | `fixed_interval: "5m"` | Cửa sổ 5 phút |
| CPU trung bình mỗi 15 phút UTC | `fixed_interval: "15m"` | Khoảng thời lượng cố định, UTC |
| Tổng sự kiện mỗi quý | `calendar_interval: "1q"` | Theo quý lịch |
| Gom event thành các bucket 30 ngày theo mốc cố định | `fixed_interval: "30d"` | 30 ngày = 720 giờ, không phải tháng dương lịch |

Quy tắc chọn:

1. Nếu đơn vị trong câu hỏi là ngày/tháng/quý/năm theo lịch, ưu tiên calendar interval.
2. Nếu đơn vị là giây/phút/giờ hoặc một số giờ/ngày chính xác, ưu tiên fixed interval.
3. Nếu cần ngày địa phương, xác định timezone trước khi chọn interval.
4. Nếu cần thời lượng thực tế không thay đổi, bucket theo UTC và định dạng ở tầng hiển thị.
5. Không thay đổi interval chỉ để số bucket vừa màn hình mà không kiểm tra ý nghĩa số liệu.

~~~mermaid
flowchart TD
    A["Cần gom dữ liệu thời gian"] --> B{"Đơn vị theo lịch?"}
    B -- "Ngày / tuần / tháng / quý / năm" --> C["calendar_interval"]
    B -- "Số phút / giờ / 24h / 30d" --> D["fixed_interval"]
    C --> E{"Theo giờ địa phương?"}
    D --> F{"Cần thời lượng SI chính xác?"}
    E -- "Có" --> G["IANA time_zone + kiểm tra DST"]
    E -- "Không" --> H["UTC hoặc timezone nghiệp vụ"]
    F -- "Có" --> I["Bucket UTC"]
    F -- "Không / cần local clock" --> J["time_zone + kiểm thử DST"]
~~~

## 6. Múi giờ: ranh giới bucket không mặc định là giờ người dùng

Elasticsearch lưu date-time theo UTC. Nếu không chỉ định `time_zone`, date histogram làm tròn theo UTC.

Ví dụ một sự kiện:

~~~text
2026-05-01T00:30:00Z
~~~

Tại Việt Nam, thời điểm đó là 07:30 ngày 01/05/2026. Nếu dashboard cần bucket theo ngày tại Việt Nam, phải chỉ định timezone:

~~~http
POST /events/_search
{
  "size": 0,
  "aggs": {
    "events_by_vietnam_day": {
      "date_histogram": {
        "field": "@timestamp",
        "calendar_interval": "1d",
        "time_zone": "Asia/Ho_Chi_Minh",
        "format": "yyyy-MM-dd"
      }
    }
  }
}
~~~

`time_zone` ảnh hưởng cách làm tròn timestamp vào bucket và cách biểu diễn `key_as_string`; nó không viết lại giá trị thời gian đã lưu trong document.

### 6.1. IANA timezone và UTC offset

Có thể dùng:

- IANA timezone ID: `Asia/Ho_Chi_Minh`, `America/New_York`, `Europe/Berlin`.
- UTC offset: `+07:00`, `-05:00`, `+01:00`.

Nên dùng IANA timezone khi nghiệp vụ gắn với một vùng địa lý có thể thay đổi quy tắc DST theo lịch sử/chính sách. Offset cố định chỉ thể hiện chênh lệch so với UTC tại thời điểm áp dụng; nó không tự chuyển từ -05:00 sang -04:00 khi DST bắt đầu.

Việt Nam hiện sử dụng UTC+07:00 và không áp dụng DST. Với báo cáo Việt Nam, `Asia/Ho_Chi_Minh` thể hiện ý nghĩa địa lý rõ hơn `+07:00`, đặc biệt khi cấu hình cần tái sử dụng ở các vùng khác.

### 6.2. Timezone của aggregation khác timezone của query filter

Hai phần có nhiệm vụ riêng:

- `date_histogram.time_zone`: xác định ranh giới bucket và cách làm tròn khi gom nhóm.
- `range.time_zone`: diễn giải các giá trị ngày/giờ trong range query theo timezone được chỉ định khi cần.

Nếu query filter chỉ định mốc UTC có hậu tố `Z` hoặc offset rõ ràng, giá trị đã xác định được instant. Nếu ứng dụng gửi chuỗi giờ địa phương không có offset, hãy cấu hình timezone phù hợp trong range query hoặc chuyển thành instant UTC trước khi gửi.

Ví dụ lọc ngày 01/05 theo giờ Việt Nam bằng range có timezone:

~~~http
POST /events/_search
{
  "query": {
    "range": {
      "@timestamp": {
        "gte": "2026-05-01T00:00:00",
        "lt": "2026-05-02T00:00:00",
        "time_zone": "Asia/Ho_Chi_Minh"
      }
    }
  },
  "aggs": {
    "by_local_day": {
      "date_histogram": {
        "field": "@timestamp",
        "calendar_interval": "1d",
        "time_zone": "Asia/Ho_Chi_Minh"
      }
    }
  }
}
~~~

Khoảng lọc dùng biên dưới inclusive `gte` và biên trên exclusive `lt`. Cách viết nửa mở này tránh phải tạo mốc cuối ngày như 23:59:59.999 và an toàn hơn khi độ chính xác timestamp thay đổi.

## 7. Daylight saving time (DST): ngày có thể không có 24 giờ

Một số vùng thay đổi đồng hồ theo mùa:

- Khi bắt đầu DST, đồng hồ nhảy tiến; một khoảng giờ địa phương không tồn tại.
- Khi kết thúc DST, đồng hồ lùi; một khoảng giờ địa phương xuất hiện hai lần.

Đây không phải lỗi timestamp. Đó là quy tắc lịch của timezone.

### 7.1. Ngày 23 giờ

Ở `America/New_York`, ngày 08/03/2026 bắt đầu DST. Đồng hồ chuyển từ 01:59:59 EST sang 03:00:00 EDT; giờ 02:00 đến trước 03:00 không tồn tại trong đồng hồ địa phương.

Một ngày calendar theo timezone đó có khoảng thời gian thực tế 23 giờ:

~~~text
Local start: 2026-03-08 00:00 -05:00
Local end:   2026-03-09 00:00 -04:00
Elapsed:     23 hours
~~~

Với `calendar_interval: "1d"` và `time_zone: "America/New_York"`, bucket ngày vẫn bắt đầu/kết thúc theo nửa đêm địa phương. Bucket đó chỉ chứa 23 giờ thời gian UTC.

### 7.2. Ngày 25 giờ

Ở `America/New_York`, ngày 01/11/2026 kết thúc DST. Đồng hồ chuyển từ 01:59:59 EDT lùi về 01:00:00 EST; giờ 01:00 đến 01:59 xuất hiện hai lần.

Một ngày calendar theo timezone đó có 25 giờ thực tế:

~~~text
Local start: 2026-11-01 00:00 -04:00
Local end:   2026-11-02 00:00 -05:00
Elapsed:     25 hours
~~~

### 7.3. Calendar hour có thể bỏ qua hoặc lặp giờ địa phương

Khi gom theo `calendar_interval: "1h"` ở timezone có DST:

- Ngày bắt đầu DST không có bucket cho giờ địa phương bị bỏ qua.
- Ngày kết thúc DST có thể có hai bucket cùng giờ/phút địa phương nhưng khác UTC offset.

Ví dụ hai thời điểm:

| UTC instant | Giờ địa phương New York |
|---|---|
| 2026-11-01T05:30:00Z | 01:30 EDT (-04:00) |
| 2026-11-01T06:30:00Z | 01:30 EST (-05:00) |

Hai sự kiện có cùng nhãn giờ/phút địa phương nhưng là hai thời điểm khác nhau. Nếu format chỉ là `yyyy-MM-dd HH:mm`, cả hai có thể hiển thị cùng chuỗi `2026-11-01 01:00`. Để phân biệt, hãy đưa UTC offset vào format, ví dụ `yyyy-MM-dd HH:mm Z`, và luôn giữ `key` epoch milliseconds.

### 7.4. Không dùng offset cố định để mô phỏng DST

Nếu đặt `time_zone: "-05:00"` cho toàn bộ năm, bucket sẽ luôn dùng offset -05:00, kể cả thời kỳ vùng đó chuyển sang -04:00. Để dùng quy tắc DST, hãy chỉ định IANA timezone như `America/New_York`.

### 7.5. Fixed interval cũng cần kiểm thử quanh DST khi có timezone

Fixed interval biểu diễn đơn vị SI cố định và không hiểu tháng/tuần theo lịch. Tuy vậy, `time_zone` vẫn tham gia điều chỉnh ranh giới bucket. Với timezone có DST, bucket gần thời điểm đổi giờ có thể có độ dài thực tế khác bucket kế cận; tài liệu Elasticsearch đưa ví dụ `fixed_interval: "12h"` có bucket 11 giờ khi đồng hồ nhảy tiến.

Nếu bài toán yêu cầu cửa sổ thời gian chính xác bằng số giây:

- Bucket theo UTC.
- Dùng fixed interval.
- Chuyển key sang giờ địa phương ở tầng hiển thị sau khi tính toán.

Nếu bài toán yêu cầu báo cáo theo ngày địa phương:

- Dùng calendar interval.
- Dùng IANA timezone.
- Chấp nhận độ dài ngày 23/25 giờ và ghi rõ trong biểu đồ/logic downstream.

## 8. Offset: dịch ranh giới bucket

Tham số `offset` dịch thời điểm bắt đầu bucket. Ví dụ, thay vì gom ngày từ nửa đêm đến nửa đêm, một cửa hàng có thể muốn ngày kinh doanh bắt đầu lúc 06:00.

~~~http
POST /orders/_search
{
  "size": 0,
  "aggs": {
    "business_day": {
      "date_histogram": {
        "field": "created_at",
        "calendar_interval": "1d",
        "time_zone": "Asia/Ho_Chi_Minh",
        "offset": "+6h",
        "format": "yyyy-MM-dd HH:mm"
      }
    }
  }
}
~~~

Với cấu hình này, bucket ngày bắt đầu lúc 06:00 theo timezone đã chọn. Offset được áp dụng sau khi điều chỉnh timezone.

### 8.1. Offset phù hợp cho ca làm việc và ngày kinh doanh

Ví dụ:

| Nghiệp vụ | Cấu hình gợi ý |
|---|---|
| Ngày kinh doanh bắt đầu 06:00 | `calendar_interval: "1d", offset: "+6h"` |
| Báo cáo ngày bắt đầu 04:00 | `calendar_interval: "1d", offset: "+4h"` |
| Ca đêm bắt đầu 20:00 | Có thể dùng `offset: "+20h"` nhưng phải kiểm thử ranh giới |

Offset không phải timezone và không thay thế DST. Nó chỉ dịch bucket boundary theo duration.

### 8.2. Offset lớn có thể tạo ranh giới khó đoán

Offset dài hơn interval có thể khiến bucket rơi sang ngày/tháng khác; với calendar interval có độ dài tháng khác nhau, kết quả càng cần được kiểm thử. Không dùng offset lớn như cách tự định nghĩa một lịch tài chính phức tạp nếu yêu cầu cần quy tắc ngày làm việc, ngày nghỉ hoặc fiscal calendar riêng.

Với lịch tài chính đặc biệt, cân nhắc tạo field ngày nghiệp vụ đã chuẩn hóa ở ingest hoặc dùng calendar dimension riêng để có quy tắc rõ ràng.

## 9. Bucket rỗng, extended bounds và hard bounds

Theo mặc định, date histogram trả các bucket từ mốc đầu tiên có document đến mốc cuối cùng có document. Với dashboard dạng chuỗi thời gian, ta thường muốn các ngày không có dữ liệu vẫn xuất hiện với `doc_count: 0`.

### 9.1. `min_doc_count: 0`

~~~http
POST /orders/_search
{
  "size": 0,
  "aggs": {
    "orders_by_day": {
      "date_histogram": {
        "field": "created_at",
        "calendar_interval": "1d",
        "time_zone": "Asia/Ho_Chi_Minh",
        "min_doc_count": 0
      }
    }
  }
}
~~~

`min_doc_count: 0` cho phép trả bucket rỗng nằm giữa khoảng bucket do dữ liệu xác định. Nếu ngày đầu hoặc cuối không có document, chỉ `min_doc_count: 0` chưa đủ để mở rộng histogram ra ngoài phạm vi dữ liệu.

### 9.2. `extended_bounds` để tạo bucket ở đầu/cuối

~~~http
POST /orders/_search
{
  "size": 0,
  "query": {
    "range": {
      "created_at": {
        "gte": "2026-05-01T00:00:00+07:00",
        "lt": "2026-06-01T00:00:00+07:00"
      }
    }
  },
  "aggs": {
    "orders_by_day": {
      "date_histogram": {
        "field": "created_at",
        "calendar_interval": "1d",
        "time_zone": "Asia/Ho_Chi_Minh",
        "min_doc_count": 0,
        "extended_bounds": {
          "min": "2026-05-01T00:00:00+07:00",
          "max": "2026-05-31T00:00:00+07:00"
        }
      }
    }
  }
}
~~~

Với `min_doc_count: 0`, `extended_bounds` có thể tạo các bucket rỗng từ ngày đầu đến ngày cuối được chỉ định, kể cả khi không có document ở những ngày đó.

**Quan trọng:** `extended_bounds` không lọc document. Query range ở phía trên mới xác định document nào được đưa vào aggregation. `extended_bounds` chỉ mở rộng phạm vi bucket được tạo.

### 9.3. `hard_bounds` để giới hạn bucket

`hard_bounds` giới hạn bucket được tạo trong khoảng chỉ định. Nó hữu ích khi query có range mở rộng hoặc dữ liệu có timestamp bất thường, tránh sinh quá nhiều bucket ngoài phạm vi báo cáo.

~~~json
{
  "date_histogram": {
    "field": "created_at",
    "calendar_interval": "1d",
    "time_zone": "Asia/Ho_Chi_Minh",
    "min_doc_count": 0,
    "extended_bounds": {
      "min": "2026-05-01T00:00:00+07:00",
      "max": "2026-05-31T00:00:00+07:00"
    },
    "hard_bounds": {
      "min": "2026-05-01T00:00:00+07:00",
      "max": "2026-05-31T00:00:00+07:00"
    }
  }
}
~~~

Khác biệt:

| Tham số | Vai trò |
|---|---|
| `extended_bounds` | Mở rộng phạm vi bucket kể cả khi không có document |
| `hard_bounds` | Không tạo bucket ngoài phạm vi được giới hạn |
| Query `range` | Lọc document đầu vào trước khi aggregation chạy |

Không dùng `hard_bounds` như cách thay thế query range khi cần giới hạn dữ liệu nguồn. Một document ngoài bounds vẫn có thể thuộc tập query hit nhưng không được biểu diễn trong các bucket bị giới hạn.

### 9.4. `missing`: xử lý document không có timestamp

Mặc định document không có giá trị ở field date sẽ bị bỏ qua trong date histogram. Có thể gán một giá trị thay thế:

~~~http
POST /events/_search
{
  "size": 0,
  "aggs": {
    "events_by_day": {
      "date_histogram": {
        "field": "occurred_at",
        "calendar_interval": "1d",
        "missing": "2000-01-01"
      }
    }
  }
}
~~~

Các document thiếu `occurred_at` sẽ được tính vào bucket chứa ngày 01/01/2000. Chỉ dùng khi nghiệp vụ có ý nghĩa cho giá trị thay thế; nếu không, việc gán ngày giả có thể làm sai báo cáo.

## 10. Query filter và date histogram hoạt động độc lập

Query chọn tập document trước. Aggregation sau đó gom nhóm những document đã được chọn.

~~~http
POST /orders/_search
{
  "size": 0,
  "query": {
    "bool": {
      "filter": [
        {
          "term": {
            "status": "paid"
          }
        },
        {
          "range": {
            "created_at": {
              "gte": "2026-05-01T00:00:00+07:00",
              "lt": "2026-06-01T00:00:00+07:00"
            }
          }
        }
      ]
    }
  },
  "aggs": {
    "paid_orders_by_day": {
      "date_histogram": {
        "field": "created_at",
        "calendar_interval": "1d",
        "time_zone": "Asia/Ho_Chi_Minh",
        "min_doc_count": 0,
        "extended_bounds": {
          "min": "2026-05-01T00:00:00+07:00",
          "max": "2026-05-31T00:00:00+07:00"
        },
        "aggs": {
          "revenue": {
            "sum": {
              "field": "total_amount"
            }
          },
          "average_order_value": {
            "avg": {
              "field": "total_amount"
            }
          }
        }
      }
    }
  }
}
~~~

Mỗi bucket ngày có:

- `doc_count`: số đơn hàng đã thanh toán.
- `revenue.value`: tổng giá trị đơn trong ngày.
- `average_order_value.value`: giá trị trung bình.

Lưu ý: `extended_bounds` có thể tạo bucket ngày rỗng, nhưng metric sum/avg trên bucket rỗng thường trả giá trị null/0 tùy metric và response; ứng dụng nên xử lý theo đúng semantics của metric, không tự coi mọi giá trị thiếu là 0 nếu điều đó làm sai nghiệp vụ.

## 11. Sub-aggregation: phân tích thêm bên trong từng khoảng thời gian

Date histogram có thể chứa bucket aggregation hoặc metric aggregation con.

### 11.1. Doanh thu theo ngày và category

~~~http
POST /orders/_search
{
  "size": 0,
  "query": {
    "range": {
      "created_at": {
        "gte": "2026-05-01T00:00:00+07:00",
        "lt": "2026-06-01T00:00:00+07:00"
      }
    }
  },
  "aggs": {
    "by_day": {
      "date_histogram": {
        "field": "created_at",
        "calendar_interval": "1d",
        "time_zone": "Asia/Ho_Chi_Minh"
      },
      "aggs": {
        "by_category": {
          "terms": {
            "field": "category",
            "size": 10
          },
          "aggs": {
            "category_revenue": {
              "sum": {
                "field": "total_amount"
              }
            }
          }
        }
      }
    }
  }
}
~~~

Response có cấu trúc:

~~~text
by_day
  buckets[]
    key_as_string
    doc_count
    by_category
      buckets[]
        key
        doc_count
        category_revenue.value
~~~

Ví dụ này trả doanh thu từng category bên trong từng ngày. Cần chú ý giới hạn `size` của terms sub-aggregation; `size: 10` chỉ trả tối đa 10 category bucket theo quy tắc terms aggregation, không phải cam kết liệt kê mọi category.

### 11.2. Metric latency theo giờ

~~~http
POST /http-logs/_search
{
  "size": 0,
  "query": {
    "range": {
      "@timestamp": {
        "gte": "2026-05-01T00:00:00Z",
        "lt": "2026-05-02T00:00:00Z"
      }
    }
  },
  "aggs": {
    "latency_by_hour": {
      "date_histogram": {
        "field": "@timestamp",
        "fixed_interval": "1h",
        "time_zone": "UTC"
      },
      "aggs": {
        "avg_latency": {
          "avg": {
            "field": "latency_ms"
          }
        },
        "p95_latency": {
          "percentiles": {
            "field": "latency_ms",
            "percents": [95]
          }
        }
      }
    }
  }
}
~~~

Đây là ví dụ metric theo giờ UTC. Trong hệ thống giám sát, hãy giữ timezone và interval nhất quán giữa dashboard, alert và báo cáo để tránh so sánh các cửa sổ không cùng độ dài.

## 12. Format và đọc kết quả bucket

### 12.1. `format` chỉ định cách hiển thị

~~~http
POST /orders/_search
{
  "size": 0,
  "aggs": {
    "by_month": {
      "date_histogram": {
        "field": "created_at",
        "calendar_interval": "1M",
        "time_zone": "Asia/Ho_Chi_Minh",
        "format": "yyyy-MM"
      }
    }
  }
}
~~~

`format` thay đổi `key_as_string`, không thay đổi instant hoặc document timestamp. Nếu không khai báo, Elasticsearch dùng date format đầu tiên trong mapping field.

### 12.2. Giữ `key` để xử lý máy

Nên dùng:

- `key` để sắp xếp, đối chiếu và lưu mốc thời gian ổn định.
- `key_as_string` để hiển thị.
- `doc_count` và sub-aggregation values để biểu diễn dữ liệu.

Khi DST kết thúc, hai bucket có thể có cùng giờ/phút địa phương nhưng khác `key`. Nếu UI chỉ dùng chuỗi `yyyy-MM-dd HH:mm`, hai bucket có thể trông giống hệt nhau. Hãy thêm offset timezone vào format hoặc dùng `key` để phân biệt.

## 13. Lab 1 — So sánh calendar interval và fixed interval

**Môi trường:** Elasticsearch development/staging có quyền tạo index và search. Dùng Kibana Dev Tools hoặc REST client. Index `events-time-lab` chỉ dành cho bài thực hành.

### Bước 1 — Tạo index và mapping

~~~http
PUT /events-time-lab
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0
  },
  "mappings": {
    "properties": {
      "event_id": {
        "type": "keyword"
      },
      "event_type": {
        "type": "keyword"
      },
      "region": {
        "type": "keyword"
      },
      "occurred_at": {
        "type": "date"
      },
      "amount": {
        "type": "double"
      }
    }
  }
}
~~~

### Bước 2 — Nạp sự kiện quanh hai lần đổi DST

Ở New York, DST năm 2026 bắt đầu ngày 08/03 và kết thúc ngày 01/11. Dữ liệu dưới đây lưu timestamp UTC:

~~~http
POST /events-time-lab/_bulk
{"index":{"_id":"spring-1"}}
{"event_id":"spring-1","event_type":"purchase","region":"ny","occurred_at":"2026-03-08T06:30:00Z","amount":100}
{"index":{"_id":"spring-2"}}
{"event_id":"spring-2","event_type":"purchase","region":"ny","occurred_at":"2026-03-08T07:30:00Z","amount":150}
{"index":{"_id":"spring-3"}}
{"event_id":"spring-3","event_type":"refund","region":"ny","occurred_at":"2026-03-08T08:30:00Z","amount":20}
{"index":{"_id":"fall-1"}}
{"event_id":"fall-1","event_type":"purchase","region":"ny","occurred_at":"2026-11-01T05:30:00Z","amount":200}
{"index":{"_id":"fall-2"}}
{"event_id":"fall-2","event_type":"purchase","region":"ny","occurred_at":"2026-11-01T06:30:00Z","amount":250}
{"index":{"_id":"fall-3"}}
{"event_id":"fall-3","event_type":"refund","region":"ny","occurred_at":"2026-11-01T07:30:00Z","amount":30}
~~~

Kiểm tra response Bulk và refresh:

~~~http
POST /events-time-lab/_refresh
GET /events-time-lab/_count
~~~

Kỳ vọng sáu document nếu mọi item thành công.

### Bước 3 — Gom theo ngày lịch New York vào ngày bắt đầu DST

~~~http
POST /events-time-lab/_search
{
  "size": 0,
  "query": {
    "range": {
      "occurred_at": {
        "gte": "2026-03-08T00:00:00-05:00",
        "lt": "2026-03-09T00:00:00-04:00"
      }
    }
  },
  "aggs": {
    "by_local_day": {
      "date_histogram": {
        "field": "occurred_at",
        "calendar_interval": "1d",
        "time_zone": "America/New_York",
        "format": "yyyy-MM-dd HH:mm Z"
      }
    }
  }
}
~~~

Khoảng thời gian từ nửa đêm ngày 08/03 đến nửa đêm ngày 09/03 theo New York dài 23 giờ. Ba document spring nằm trong một bucket ngày địa phương.

### Bước 4 — Gom theo giờ lịch New York vào ngày bắt đầu DST

~~~http
POST /events-time-lab/_search
{
  "size": 0,
  "query": {
    "range": {
      "occurred_at": {
        "gte": "2026-03-08T00:00:00-05:00",
        "lt": "2026-03-09T00:00:00-04:00"
      }
    }
  },
  "aggs": {
    "by_local_hour": {
      "date_histogram": {
        "field": "occurred_at",
        "calendar_interval": "1h",
        "time_zone": "America/New_York",
        "format": "yyyy-MM-dd HH:mm Z",
        "min_doc_count": 0
      }
    }
  }
}
~~~

Quan sát các bucket:

- `spring-1` lúc 01:30 EST nằm trong bucket 01:00 -0500.
- `spring-2` lúc 03:30 EDT nằm trong bucket 03:00 -0400.
- Không có bucket giờ 02:00 vì giờ địa phương đó không tồn tại trong ngày chuyển DST.

### Bước 5 — Gom theo ngày lịch New York vào ngày kết thúc DST

~~~http
POST /events-time-lab/_search
{
  "size": 0,
  "query": {
    "range": {
      "occurred_at": {
        "gte": "2026-11-01T00:00:00-04:00",
        "lt": "2026-11-02T00:00:00-05:00"
      }
    }
  },
  "aggs": {
    "by_local_day": {
      "date_histogram": {
        "field": "occurred_at",
        "calendar_interval": "1d",
        "time_zone": "America/New_York",
        "format": "yyyy-MM-dd HH:mm Z"
      }
    }
  }
}
~~~

Khoảng ngày địa phương này dài 25 giờ. Ba document fall nằm trong cùng một bucket ngày.

### Bước 6 — Quan sát giờ 01:00 xuất hiện hai lần

~~~http
POST /events-time-lab/_search
{
  "size": 0,
  "query": {
    "range": {
      "occurred_at": {
        "gte": "2026-11-01T00:00:00-04:00",
        "lt": "2026-11-02T00:00:00-05:00"
      }
    }
  },
  "aggs": {
    "by_local_hour": {
      "date_histogram": {
        "field": "occurred_at",
        "calendar_interval": "1h",
        "time_zone": "America/New_York",
        "format": "yyyy-MM-dd HH:mm Z",
        "min_doc_count": 0
      }
    }
  }
}
~~~

Hai bucket 01:00 có offset khác nhau:

- 01:00 -0400: giờ đầu tiên (EDT).
- 01:00 -0500: giờ thứ hai (EST).

Giá trị `key` epoch milliseconds của chúng khác nhau. Nếu format bỏ timezone offset, UI có thể hiển thị hai bucket cùng nhãn và gây nhầm lẫn.

### Bước 7 — Thử fixed interval theo UTC

~~~http
POST /events-time-lab/_search
{
  "size": 0,
  "query": {
    "range": {
      "occurred_at": {
        "gte": "2026-03-08T00:00:00-05:00",
        "lt": "2026-03-09T00:00:00-04:00"
      }
    }
  },
  "aggs": {
    "fixed_6h_utc": {
      "date_histogram": {
        "field": "occurred_at",
        "fixed_interval": "6h",
        "time_zone": "UTC",
        "format": "yyyy-MM-dd HH:mm Z"
      }
    }
  }
}
~~~

Các bucket được chia theo mốc 6 giờ UTC, không theo nửa đêm New York. Đây là lựa chọn phù hợp khi muốn các cửa sổ elapsed-time cố định.

### Bước 8 — Thử offset cho ngày kinh doanh

~~~http
POST /events-time-lab/_search
{
  "size": 0,
  "aggs": {
    "business_day": {
      "date_histogram": {
        "field": "occurred_at",
        "calendar_interval": "1d",
        "time_zone": "Asia/Ho_Chi_Minh",
        "offset": "+6h",
        "format": "yyyy-MM-dd HH:mm"
      }
    }
  }
}
~~~

Quan sát bucket bắt đầu lúc 06:00 theo giờ Việt Nam. Dữ liệu lab có nguồn ở New York nên đây chỉ là minh họa cấu hình; với dữ liệu sản xuất, timezone và offset phải theo lịch nghiệp vụ của nguồn.

### Bước 9 — Dọn index lab

~~~http
DELETE /events-time-lab
~~~

Chỉ xóa index thử nghiệm do bạn tạo trong môi trường phát triển sau khi xác nhận không còn dữ liệu cần giữ.

## 14. Tích hợp Java và Spring Data Elasticsearch

### 14.1. Entity nên khai báo field date đúng kiểu

Ví dụ entity:

~~~java
import org.springframework.data.annotation.Id;
import org.springframework.data.elasticsearch.annotations.Document;
import org.springframework.data.elasticsearch.annotations.Field;
import org.springframework.data.elasticsearch.annotations.FieldType;

import java.time.Instant;

@Document(indexName = "events")
public class EventDocument {
    @Id
    private String id;

    @Field(type = FieldType.Date)
    private Instant occurredAt;

    @Field(type = FieldType.Keyword)
    private String eventType;

    @Field(type = FieldType.Double)
    private Double amount;

    // constructors/getters/setters omitted
}
~~~

`Instant` biểu diễn một thời điểm tuyệt đối trên timeline. Nếu domain cần giữ timezone/offset gốc của người dùng, hãy lưu thêm zone ID hoặc metadata riêng; đừng kỳ vọng `Instant` tự giữ múi giờ địa phương.

### 14.2. Gửi date histogram bằng Elasticsearch Java API Client

Cấu trúc request REST vẫn là nguồn tham chiếu rõ ràng:

~~~json
{
  "size": 0,
  "aggs": {
    "events_by_day": {
      "date_histogram": {
        "field": "occurred_at",
        "calendar_interval": "1d",
        "time_zone": "Asia/Ho_Chi_Minh",
        "format": "yyyy-MM-dd"
      }
    }
  }
}
~~~

Với Java API Client, builder aggregation có thể biểu diễn cùng cấu trúc:

~~~java
// PSEUDOCODE: tên enum/builder phụ thuộc phiên bản Elasticsearch Java API Client.
DateHistogramAggregation histogram = DateHistogramAggregation.of(h -> h
    .field("occurred_at")
    .calendarInterval(CalendarInterval.Day)
    .timeZone("Asia/Ho_Chi_Minh")
    .format("yyyy-MM-dd")
);

SearchRequest request = SearchRequest.of(s -> s
    .index("events")
    .size(0)
    .aggregations("events_by_day", Aggregation.of(a -> a.dateHistogram(histogram)))
);
~~~

Đoạn Java là pseudocode minh họa cấu trúc, không cam kết biên dịch nguyên trạng trên mọi phiên bản. Tên enum, cách tạo `DateHistogramAggregation`, kiểu `CalendarInterval` và cách đọc response phụ thuộc generated client version. Hãy kiểm tra API của dependency dự án và JSON request được serialize.

### 14.3. Spring Data Elasticsearch

Spring Data Elasticsearch cung cấp `ElasticsearchOperations`, `NativeQuery` và aggregation abstractions. Cách tạo date histogram và đọc bucket response thay đổi theo phiên bản Spring Data/Elasticsearch Java Client.

Một kiến trúc phù hợp:

1. Service nhận khoảng ngày, timezone và kiểu interval từ nghiệp vụ.
2. Validator chỉ cho phép interval thuộc allowlist (ví dụ 1d, 1M, 15m, 1h).
3. Query builder tạo filter range với biên thời gian rõ ràng.
4. Aggregation builder tạo date histogram với calendar/fixed interval và timezone tương ứng.
5. Response mapper đọc `key`, `key_as_string`, `doc_count` và sub-aggregation.
6. API response chuyển bucket thành DTO phục vụ chart.

Không nhận tùy ý timezone, interval hoặc index từ client nếu chúng có thể làm query quá rộng hoặc truy cập dữ liệu ngoài phạm vi.

### 14.4. DTO cho chart

Ví dụ DTO do ứng dụng định nghĩa:

~~~java
import java.time.Instant;
import java.math.BigDecimal;

public record TimeBucket(
    Instant key,
    String label,
    long documentCount,
    BigDecimal metricValue
) {}
~~~

Giữ `key` như instant để xử lý máy; `label` là chuỗi đã format theo timezone giao diện. Với DST, label nên có offset hoặc thông tin đủ để phân biệt hai giờ trùng nhau.

## 15. Hiệu năng và vận hành

### 15.1. Giới hạn khoảng thời gian

Date histogram trên một năm theo phút có thể tạo hàng trăm nghìn bucket nếu cố tình mở rộng bounds. Hãy:

- Lọc khoảng thời gian bằng query range.
- Chọn interval phù hợp với độ dài khoảng dữ liệu.
- Không dùng `extended_bounds` quá rộng khi `min_doc_count: 0`.
- Đặt `hard_bounds` nếu cần giới hạn bucket được sinh.
- Xem xét `search.max_buckets` và tổng số bucket của cả cây aggregation.

### 15.2. Chọn interval theo độ phân giải chart

Không cần trả bucket mỗi phút cho biểu đồ hiển thị 12 tháng nếu UI chỉ rộng vài trăm pixel. Có thể chọn interval lớn hơn hoặc dùng `auto_date_histogram` khi chấp nhận Elasticsearch tự chọn khoảng thời gian để giới hạn số bucket. Nếu cần semantics lịch chính xác (ví dụ mỗi tháng dương lịch), giữ `calendar_interval` rõ ràng thay vì để auto chọn.

### 15.3. Tránh script nếu mapping đã đủ

Nếu field đã có kiểu date và timezone/boundary có thể xử lý bằng date histogram, không nên viết script runtime chỉ để chia ngày/giờ. Script có thể tăng chi phí và làm khó cache/kiểm soát. Dùng runtime field khi thật sự cần chuyển đổi dữ liệu có chủ đích mà không thể thay mapping/ingest ngay.

### 15.4. Đồng bộ đồng hồ

Các máy ingest, ứng dụng và Elasticsearch cần đồng bộ thời gian bằng nguồn NTP đáng tin cậy. Clock skew có thể làm event bị ghi vào bucket sai, nhất là khi dữ liệu đến từ nhiều vùng hoặc được xử lý theo event time.

### 15.5. Event time và ingestion time

Phân biệt:

- **Event time:** thời điểm sự kiện thực sự xảy ra.
- **Ingestion time:** thời điểm Elasticsearch nhận/index document.

Nếu dashboard đo hoạt động kinh doanh, thường dùng event time. Nếu dashboard đo độ trễ ingest hoặc pipeline, có thể cần cả hai field. Không dùng một field timestamp cho hai ý nghĩa khác nhau.

## 16. Các lỗi thường gặp

| Triệu chứng | Nguyên nhân | Cách xử lý |
|---|---|---|
| Đơn hàng rơi sang ngày hôm trước | Aggregation đang dùng UTC | Đặt timezone theo cửa hàng/người dùng |
| Báo cáo tháng có bucket 30 ngày trượt | Dùng fixed 30d thay calendar month | Dùng `calendar_interval: "1M"` |
| `calendar_interval: "2d"` bị từ chối | Calendar interval chỉ hỗ trợ một đơn vị lịch | Dùng fixed interval nếu cần 48h |
| Ngày DST có 23/25 giờ | Quy tắc timezone địa phương | Dùng calendar interval cho ngày lịch và kiểm thử DST |
| Không thấy giờ 02:00 vào ngày DST bắt đầu | Giờ địa phương đó không tồn tại | Giữ timestamp UTC và hiểu timezone transition |
| Thấy hai bucket 01:00 vào ngày DST kết thúc | Giờ địa phương lặp hai lần | Format kèm UTC offset và giữ bucket key |
| Fixed interval có bucket bất thường quanh DST | Timezone có DST ảnh hưởng ranh giới | Nếu cần elapsed time chính xác, bucket UTC |
| Không có bucket rỗng đầu/cuối | Chưa cấu hình `extended_bounds` | Dùng `min_doc_count: 0` và extended bounds |
| Bucket vẫn có document ngoài bounds | Nhầm `extended_bounds` là filter | Thêm query range; dùng hard bounds nếu cần giới hạn bucket |
| Bucket ngày bắt đầu sai giờ | Thiếu hoặc đặt sai timezone/offset | Kiểm tra time_zone và offset |
| Hai giờ có cùng nhãn trên chart | Format bỏ UTC offset trong giờ DST lặp | Thêm offset vào label hoặc dùng epoch key |
| Document không có date biến mất khỏi aggregation | Mặc định missing bị bỏ qua | Kiểm tra ingest hoặc dùng `missing` có chủ đích |
| Quá nhiều bucket hoặc aggregation bị từ chối | Bounds rộng, interval quá nhỏ, nhiều sub-aggregation | Giới hạn range, tăng interval, giảm cây aggregation |

## 17. Câu hỏi tự kiểm tra

1. Date histogram làm gì với timestamp trước khi đưa document vào bucket?
2. `calendar_interval: "1M"` khác `fixed_interval: "30d"` thế nào?
3. Vì sao `calendar_interval: "2d"` không hợp lệ?
4. Khi nào nên dùng `fixed_interval: "15m"`?
5. Nếu không khai báo `time_zone`, Elasticsearch làm tròn theo timezone nào?
6. IANA timezone khác UTC offset cố định thế nào?
7. `date_histogram.time_zone` có thay đổi timestamp lưu trong document không?
8. Ngày bắt đầu DST có thể chứa bao nhiêu giờ? Ngày kết thúc DST có thể chứa bao nhiêu giờ?
9. Vì sao giờ 01:30 có thể xuất hiện hai lần ở một timezone?
10. Làm thế nào phân biệt hai bucket có cùng nhãn giờ địa phương?
11. Vì sao fixed interval có timezone DST vẫn cần kiểm thử quanh thời điểm đổi giờ?
12. `offset` thay đổi bucket boundary ra sao?
13. `min_doc_count: 0` và `extended_bounds` có vai trò gì?
14. Vì sao `extended_bounds` không thay thế query range?
15. `hard_bounds` khác `extended_bounds` thế nào?
16. `missing` có thể làm sai báo cáo trong trường hợp nào?
17. Query range và date histogram aggregation timezone là hai cấu hình riêng ra sao?
18. Vì sao dashboard nên giữ `key` epoch milliseconds bên cạnh `key_as_string`?

### Bài tập tình huống

Một hệ thống bán lẻ có cửa hàng tại Việt Nam, New York và Berlin. Dashboard cần hiển thị:

- Doanh thu theo ngày địa phương của từng cửa hàng.
- Doanh thu theo tháng dương lịch.
- Request latency trung bình theo cửa sổ 5 phút UTC.
- So sánh traffic theo giờ tại New York trong ngày bắt đầu/kết thúc DST.
- Các ngày không có đơn hàng vẫn phải xuất hiện với giá trị 0.

Hãy thiết kế:

1. Mapping cho `created_at`, `event_time`, `ingested_at` và `amount`.
2. Calendar/fixed interval cho từng biểu đồ.
3. IANA timezone cho ba vùng.
4. Range filter dùng biên dưới inclusive và biên trên exclusive.
5. `min_doc_count`, `extended_bounds` và `hard_bounds` cho chart theo tháng.
6. Format label có offset để phân biệt giờ lặp.
7. Quy tắc xử lý ngày 23/25 giờ khi tính rate/average.
8. Test dữ liệu quanh DST và dữ liệu thiếu timestamp.
9. Giới hạn bucket và khoảng thời gian để bảo vệ cluster.

Giải thích vì sao không thể dùng cùng một fixed interval cho tất cả các báo cáo và mặc định mọi ngày đều có 24 giờ.

## 18. Tài liệu tham khảo

- [Date histogram aggregation](https://www.elastic.co/docs/reference/aggregations/search-aggregations-bucket-datehistogram-aggregation) — calendar/fixed intervals, timezone, DST, offset, bounds, missing và bucket keys.
- [Date field type](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/date) — cách lưu trữ và parse date.
- [Date range query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-range-query) — lọc theo thời gian và timezone.
- [Histogram aggregation](https://www.elastic.co/docs/reference/aggregations/search-aggregations-bucket-histogram-aggregation) — cách hiểu min_doc_count, extended bounds và hard bounds ở bucket aggregation.
- [Time units](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/api-conventions#time-units) — đơn vị thời lượng dùng trong API.

**Tiêu chí hoàn thành:** Người học chọn đúng calendar interval cho đơn vị lịch và fixed interval cho thời lượng cố định; thiết lập timezone/offset phù hợp; giải thích được DST tạo ngày 23/25 giờ và giờ địa phương bị thiếu/lặp; sử dụng được bounds và bucket rỗng; tự chạy lab REST API và thiết kế DTO Java/Spring giữ cả instant lẫn label địa phương mà không làm mất thông tin timezone.
