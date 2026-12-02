# Range trên số và thời gian với date math và múi giờ

## 1. Khi nào cần range query?

Trong Elasticsearch, **range query** chọn document có giá trị của một field nằm trong một khoảng. Đây là loại truy vấn cơ bản cho các tình huống như:

- Tìm sản phẩm có giá từ 500.000 đến 2.000.000 đồng.
- Lọc đơn hàng được tạo trong ngày hôm qua theo múi giờ Việt Nam.
- Tìm sự kiện xảy ra trong 24 giờ gần nhất.
- Lấy các bản ghi trong tháng hiện tại hoặc một quý tài chính.
- Lọc dữ liệu theo thời hạn, ngày hết hạn hoặc thời điểm cập nhật.
- Kết hợp điều kiện thời gian với trạng thái, khách hàng, danh mục và phân trang.

Bài thuộc chương **Truy vấn chính xác** của module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**. Phần này nối mapping kiểu số/ngày với Query DSL, thao tác lập chỉ mục, aggregation, tối ưu truy vấn, quản trị dữ liệu và tích hợp Java/Spring Data Elasticsearch.

Sau bài học, bạn có thể:

1. Chọn đúng kiểu số và kiểu ngày trong mapping.
2. Dùng `gt`, `gte`, `lt`, `lte` và hiểu ranh giới bao gồm/loại trừ.
3. Viết date math như `now-7d/d`, `now/M` và biểu thức có ngày neo.
4. Phân biệt khoảng thời gian trượt 24 giờ với ngày lịch theo múi giờ.
5. Chuyển đổi thời gian địa phương sang UTC bằng `time_zone`.
6. Tránh lỗi do độ chính xác, định dạng ngày, thành phần ngày bị thiếu và ranh giới tháng.
7. Kiểm chứng kết quả bằng REST API và thiết kế bộ test ổn định.

## 2. Cấu trúc của range query

Một range query có dạng:

~~~json
{
  "query": {
    "range": {
      "price_minor": {
        "gte": 500000,
        "lt": 2000000
      }
    }
  }
}
~~~

Bốn toán tử:

| Toán tử | Ý nghĩa | Ranh giới |
|---|---|---|
| `gt` | Greater than | Lớn hơn, loại trừ giá trị biên |
| `gte` | Greater than or equal | Lớn hơn hoặc bằng, bao gồm biên |
| `lt` | Less than | Nhỏ hơn, loại trừ giá trị biên |
| `lte` | Less than or equal | Nhỏ hơn hoặc bằng, bao gồm biên |

Ví dụ với khoảng giá từ 500.000 đến dưới 2.000.000:

~~~json
{
  "range": {
    "price_minor": {
      "gte": 500000,
      "lt": 2000000
    }
  }
}
~~~

Document có giá đúng 500.000 được lấy; document có giá đúng 2.000.000 bị loại.

### 2.1. Vì sao khoảng nửa mở thường dễ vận hành?

Một khoảng **nửa mở** có dạng `[start, end)`: bao gồm điểm bắt đầu và loại trừ điểm kết thúc.

Ví dụ:

~~~text
Ngày 28/11: [2026-11-28 00:00, 2026-11-29 00:00)
Ngày 29/11: [2026-11-29 00:00, 2026-11-30 00:00)
~~~

Hai khoảng liền nhau không bị chồng lấn và không bỏ sót một thời điểm nào ở ranh giới. Trong Query DSL, cách biểu diễn thường là:

~~~json
{
  "range": {
    "created_at": {
      "gte": "2026-11-28T00:00:00",
      "lt": "2026-11-29T00:00:00"
    }
  }
}
~~~

Đây là cách tốt để truy vấn theo ngày, tháng, kỳ kế toán hoặc phân vùng dữ liệu. Tránh đặt `lte` ở cuối ngày bằng cách tự đoán `23:59:59.999`, vì độ chính xác của field có thể là millisecond hoặc nanosecond và cách đó dễ bỏ sót phần nhỏ cuối khoảng.

## 3. Range trên kiểu số

### 3.1. Chọn mapping phù hợp

Các kiểu số thường gặp:

| Kiểu | Phạm vi/đặc điểm | Ví dụ |
|---|---|---|
| `byte` | Số nguyên 8-bit có dấu | Cờ đếm rất nhỏ |
| `short` | Số nguyên 16-bit | Một số lượng nhỏ |
| `integer` | Số nguyên 32-bit | Số lượng, tuổi |
| `long` | Số nguyên 64-bit | Giá trị tiền theo đơn vị nhỏ, ID số lớn |
| `unsigned_long` | Số nguyên không dấu 64-bit | Bộ đếm không âm rất lớn |
| `half_float` | Float 16-bit | Giá trị xấp xỉ, tiết kiệm dung lượng |
| `float` | Float 32-bit | Đo lường có phần thập phân |
| `double` | Float 64-bit | Độ chính xác rộng hơn float |
| `scaled_float` | Float được lưu qua hệ số scale | Giá trị thập phân có độ chính xác quy ước |

Ví dụ mapping sản phẩm:

~~~json
{
  "mappings": {
    "properties": {
      "price_minor": { "type": "long" },
      "quantity":    { "type": "integer" },
      "rating":      { "type": "scaled_float", "scaling_factor": 100 }
    }
  }
}
~~~

Trong ví dụ, giá tiền lưu bằng **đơn vị nhỏ nhất** (ví dụ đồng hoặc xu theo quy ước của hệ thống) dưới dạng số nguyên. `rating=4.75` với `scaling_factor=100` được lưu theo thang số nguyên tương ứng. Khi query, vẫn truyền giá trị nghiệp vụ là `4.75`, không tự nhân 100 trong Query DSL.

### 3.2. Range trên số nguyên

~~~http
POST /products/_search
Content-Type: application/json

{
  "query": {
    "range": {
      "price_minor": {
        "gte": 500000,
        "lt": 2000000
      }
    }
  }
}
~~~

Các ví dụ thường gặp:

~~~json
{
  "query": {
    "range": {
      "quantity": {
        "gt": 0,
        "lte": 100
      }
    }
  }
}
~~~

~~~json
{
  "query": {
    "range": {
      "rating": {
        "gte": 4.5
      }
    }
  }
}
~~~

Range query trên số thực cần chú ý biểu diễn dấu phẩy động. Nếu nghiệp vụ yêu cầu so sánh tiền hoặc ngưỡng thập phân chính xác, ưu tiên **số nguyên theo đơn vị nhỏ** hoặc `scaled_float` với scaling factor được thống nhất. Không dựa vào phép so sánh float để thực hiện quy tắc tài chính cần độ chính xác tuyệt đối.

### 3.3. Kết hợp nhiều khoảng số

Ví dụ tìm sản phẩm còn hàng, giá trong khoảng và rating đạt ngưỡng:

~~~json
{
  "query": {
    "bool": {
      "filter": [
        { "term": { "available": true } },
        {
          "range": {
            "price_minor": {
              "gte": 500000,
              "lt": 3000000
            }
          }
        },
        {
          "range": {
            "rating": {
              "gte": 4.5
            }
          }
        }
      ]
    }
  }
}
~~~

Các điều kiện trong `bool.filter` đều phải đúng và không tham gia tính relevance score. Đây là lựa chọn phù hợp cho điều kiện lọc giá, số lượng, tuổi, ngày tháng hoặc trạng thái thời gian.

### 3.4. Những giá trị không được coi là số

Nếu mapping một giá trị số thành `keyword` hoặc `text`, range query có thể hoạt động theo thứ tự từ vựng trong một số cấu hình, nhưng **không phải so sánh số học**.

Ví dụ so sánh chuỗi:

~~~text
"100" < "20"   (có thể đúng theo thứ tự từ vựng)
100   > 20     (đúng theo số học)
~~~

Không lưu giá, số lượng, điểm đánh giá hoặc timestamp dưới dạng chuỗi chỉ vì JSON đầu vào đang có dấu nháy. Kiểm tra mapping bằng `GET /{index}/_mapping` và kiểu field thật.

## 4. Range trên date

### 4.1. Elasticsearch lưu ngày như thế nào?

Field `date` nhận chuỗi ngày theo format mapping hoặc giá trị epoch millisecond. Khi lập chỉ mục, giá trị được chuyển thành một số nguyên biểu diễn **millisecond kể từ Unix epoch**, theo UTC. Khi truy vấn và hiển thị, Elasticsearch chuyển đổi giá trị theo format và timezone được yêu cầu.

Ví dụ:

~~~json
{
  "created_at": "2026-11-29T10:30:00+07:00"
}
~~~

Thời điểm này tương đương:

~~~text
2026-11-29T03:30:00Z
~~~

Hai biểu diễn là **cùng một instant**. Múi giờ chỉ là cách biểu diễn một thời điểm; nó không làm thay đổi instant được lưu.

### 4.2. Kiểu `date` và `date_nanos`

| Kiểu | Độ chính xác | Khi phù hợp |
|---|---|---|
| `date` | Millisecond | Đơn hàng, lịch sử cập nhật, ngày tạo, phần lớn sự kiện ứng dụng |
| `date_nanos` | Nanosecond | Dữ liệu cần phân biệt các sự kiện rất gần nhau, một số telemetry/log có độ phân giải cao |

Không chọn `date_nanos` chỉ vì “chính xác hơn”. Nó có giới hạn phạm vi biểu diễn và chi phí lưu trữ/index khác; chỉ dùng khi nguồn dữ liệu và truy vấn thực sự cần độ phân giải đó. Nếu hai sự kiện cách nhau vài microsecond nhưng field là `date`, chúng có thể bị làm tròn về cùng millisecond.

### 4.3. Mapping ngày rõ ràng

~~~json
{
  "mappings": {
    "properties": {
      "created_at": {
        "type": "date"
      },
      "updated_at": {
        "type": "date"
      },
      "event_time_nanos": {
        "type": "date_nanos"
      }
    }
  }
}
~~~

Mặc định phổ biến của `date` chấp nhận `strict_date_optional_time||epoch_millis`. Nếu hệ thống dùng format riêng, khai báo rõ và gửi đúng format. Không trộn chuỗi ngày tùy ý, epoch giây và epoch millisecond mà không có quy ước.

**Lưu ý quan trọng:** số JSON gửi vào field `date` thường được hiểu là **epoch milliseconds**, không phải năm dương lịch. Nếu muốn truy vấn năm 2026, gửi chuỗi `"2026"` theo format phù hợp thay vì số `2026` rồi kỳ vọng đó là năm.

## 5. Date math: truy vấn thời gian tương đối

Date math cho phép biểu diễn mốc thời gian dựa trên `now` hoặc một ngày neo cố định.

### 5.1. Cú pháp

Có hai dạng chính:

~~~text
now-7d/d
2026-11-01||+1M/M
~~~

- `now`: thời điểm hiện tại do Elasticsearch sử dụng, theo UTC.
- Ngày neo cố định phải kết thúc bằng `||` trước khi nối phép toán.
- `+`: cộng thời gian.
- `-`: trừ thời gian.
- `/`: làm tròn xuống đơn vị thời gian.

Ví dụ:

| Biểu thức | Ý nghĩa |
|---|---|
| `now` | Thời điểm hiện tại |
| `now-24h` | Lùi 24 giờ từ hiện tại |
| `now-7d` | Lùi 7 đơn vị ngày từ hiện tại |
| `now/d` | Làm tròn xuống đầu ngày hiện tại |
| `now-1d/d` | Lùi một ngày rồi làm tròn xuống đầu ngày của mốc đó |
| `now/M` | Đầu tháng hiện tại |
| `now-1M/M` | Đầu tháng trước |
| `now+1d/d` | Đầu ngày tiếp theo sau khi cộng một ngày rồi làm tròn |
| `2026-11-01||+1M/M` | Lấy ngày neo 01/11/2026, cộng một tháng, rồi làm tròn đầu tháng |

### 5.2. Đơn vị thời gian phân biệt chữ hoa/thường

| Ký hiệu | Đơn vị |
|---|---|
| `y` | Năm |
| `M` | Tháng |
| `w` | Tuần |
| `d` | Ngày |
| `h` hoặc `H` | Giờ |
| `m` | Phút |
| `s` | Giây |

**Đặc biệt:** `M` viết hoa là tháng, `m` viết thường là phút. Nhầm hai ký hiệu này có thể làm truy vấn lệch rất xa so với dự định.

### 5.3. Thứ tự phép toán

Date math được xử lý theo thứ tự biểu thức từ trái sang phải:

~~~text
now-1d/d
  1. Lấy now
  2. Trừ một ngày
  3. Làm tròn xuống đầu ngày
~~~

Nó không giống việc làm tròn ngày hiện tại rồi mới trừ một ngày trong mọi thời điểm. Nếu muốn biểu diễn rõ ngày lịch, hãy dùng `now-1d/d` và xác định timezone phù hợp.

### 5.4. Rolling duration khác calendar window

Hai nhu cầu sau khác nhau:

**24 giờ gần nhất:**

~~~json
{
  "range": {
    "created_at": {
      "gte": "now-24h",
      "lt": "now"
    }
  }
}
~~~

Đây là khoảng trượt từ thời điểm hiện tại lùi 24 giờ.

**Từ đầu ngày hôm qua tới đầu ngày hôm nay:**

~~~json
{
  "range": {
    "created_at": {
      "gte": "now-1d/d",
      "lt": "now/d"
    }
  }
}
~~~

Đây là khoảng ngày lịch, với ranh giới làm tròn theo timezone của truy vấn. Nếu không khai báo `time_zone`, phép làm tròn mặc định theo UTC. Với ứng dụng hiển thị ngày theo địa phương, cần chỉ rõ timezone.

## 6. Múi giờ trong range query

### 6.1. UTC và giờ địa phương

Elasticsearch chuẩn hóa date-time về UTC. Ví dụ:

~~~text
2026-11-29 00:00:00 tại Việt Nam (UTC+07:00)
=
2026-11-28 17:00:00 UTC
~~~

Nếu ứng dụng gửi `2026-11-29T00:00:00` không có timezone, cần biết Elasticsearch sẽ diễn giải giá trị query theo timezone nào. Mặc định là UTC; điều này có thể tạo lệch 7 giờ so với ngày địa phương.

Có hai cách biểu diễn rõ:

**Cách 1 — gửi offset ngay trong timestamp:**

~~~json
{
  "range": {
    "created_at": {
      "gte": "2026-11-29T00:00:00+07:00",
      "lt": "2026-11-30T00:00:00+07:00"
    }
  }
}
~~~

**Cách 2 — gửi thời gian địa phương không kèm offset và khai báo `time_zone`:**

~~~json
{
  "range": {
    "created_at": {
      "time_zone": "+07:00",
      "gte": "2026-11-29T00:00:00",
      "lt": "2026-11-30T00:00:00"
    }
  }
}
~~~

Hai cách cùng xác định một ngày địa phương trong ví dụ. Chọn một quy ước thống nhất ở tầng API; tránh vừa gắn offset vào từng giá trị vừa chuyển đổi lần nữa ở ứng dụng.

### 6.2. `time_zone` chấp nhận gì?

Có thể dùng:

- Offset UTC, ví dụ `+07:00`, `-05:00`.
- Tên múi giờ IANA, ví dụ `Asia/Ho_Chi_Minh`, `America/Los_Angeles`.

Nếu múi giờ có quy tắc daylight saving time (DST), ưu tiên **IANA zone ID** để dùng đúng offset tại ngày đang truy vấn. Offset cố định như `-05:00` không tự đổi thành `-04:00` vào mùa hè. Với Việt Nam hiện dùng UTC+07:00 ổn định, có thể dùng `Asia/Ho_Chi_Minh` hoặc `+07:00`.

### 6.3. `time_zone` có thay đổi `now` không?

Không. Giá trị `now` luôn là thời điểm hiện tại theo **system time UTC**. `time_zone` không làm đồng hồ hiện tại chạy theo một timezone khác.

Tuy nhiên, `time_zone` **có ảnh hưởng đến việc chuyển đổi date values và làm tròn date math**. Vì vậy:

~~~json
{
  "range": {
    "created_at": {
      "time_zone": "Asia/Ho_Chi_Minh",
      "gte": "now/d",
      "lt": "now+1d/d"
    }
  }
}
~~~

Truy vấn này lấy các document trong **ngày lịch hiện tại tại Asia/Ho_Chi_Minh**: từ nửa đêm địa phương hôm nay tới nửa đêm địa phương ngày tiếp theo. Giá trị biên được chuyển về UTC để so sánh với date field đã lưu.

Không diễn giải nó thành “từ đầu ngày UTC tới đầu ngày UTC hôm sau”. Nếu bỏ `time_zone`, ranh giới ngày sẽ được làm tròn theo UTC.

### 6.4. Ngày hôm qua theo giờ địa phương

~~~json
{
  "query": {
    "range": {
      "created_at": {
        "time_zone": "Asia/Ho_Chi_Minh",
        "gte": "now-1d/d",
        "lt": "now/d"
      }
    }
  }
}
~~~

Khi chạy vào một ngày bất kỳ, khoảng thời gian là từ **00:00 hôm qua tới trước 00:00 hôm nay theo giờ Việt Nam**. Đây là mẫu thường dùng cho báo cáo doanh thu ngày, số đơn hàng hôm qua hoặc hoạt động người dùng theo ngày địa phương.

Nếu cần một báo cáo lịch sử có thể tái chạy đúng cùng kết quả, hãy truyền ngày bắt đầu/kết thúc cố định từ ứng dụng thay vì phụ thuộc `now`.

## 7. Quy tắc rounding của gt/gte/lt/lte với date math

Đây là điểm dễ gây nhầm khi range query sử dụng date-only hoặc biểu thức có làm tròn.

Elasticsearch xử lý date rounding theo toán tử:

| Toán tử | Hành vi khi giá trị có rounding |
|---|---|
| `gt` | Làm tròn lên tới millisecond đầu tiên không thuộc khoảng đã làm tròn |
| `gte` | Làm tròn xuống millisecond đầu tiên của khoảng |
| `lt` | Làm tròn xuống millisecond cuối cùng trước mốc đã làm tròn |
| `lte` | Làm tròn lên millisecond cuối cùng trong khoảng |

Ví dụ dùng mốc tháng:

~~~json
{
  "range": {
    "created_at": {
      "gte": "2026-11-15||/M",
      "lt": "2026-12-15||/M"
    }
  }
}
~~~

- `gte` làm tròn ngày neo tháng 11 xuống **đầu tháng 11**.
- `lt` làm tròn ngày neo tháng 12 xuống **đầu tháng 12**, rồi lấy millisecond cuối cùng trước mốc đó.
- Kết quả bao gồm toàn bộ tháng 11 và loại trừ tháng 12.

Với cùng ngày neo tháng 11:

~~~text
gt: 2026-11-15||/M
  -> 2026-12-01T00:00:00.000

gte: 2026-11-15||/M
  -> 2026-11-01T00:00:00.000

lt: 2026-11-15||/M
  -> 2026-10-31T23:59:59.999

lte: 2026-11-15||/M
  -> 2026-11-30T23:59:59.999
~~~

Hành vi này khác trực giác nếu bạn chỉ đọc toán tử lớn hơn/nhỏ hơn mà bỏ qua **date rounding**. Đối với truy vấn ngày/tháng, cách dễ kiểm soát thường là dùng `gte` ở đầu khoảng và `lt` ở đầu khoảng kế tiếp.

## 8. Format ngày và các thành phần bị thiếu

### 8.1. Format mapping và format query

Field `date` có thể khai báo format:

~~~json
{
  "mappings": {
    "properties": {
      "created_at": {
        "type": "date",
        "format": "strict_date_optional_time||epoch_millis"
      },
      "legacy_date": {
        "type": "date",
        "format": "yyyy-MM-dd HH:mm:ss"
      }
    }
  }
}
~~~

Range query hỗ trợ tham số `format` để chỉ rõ format dùng phân tích giá trị ngày trong truy vấn. Nếu bỏ qua, Elasticsearch dùng format của mapping field.

Ví dụ:

~~~json
{
  "range": {
    "legacy_date": {
      "format": "yyyy-MM-dd HH:mm:ss",
      "gte": "2026-11-01 00:00:00",
      "lt": "2026-12-01 00:00:00"
    }
  }
}
~~~

Không gửi ISO timestamp vào field chỉ nhận format custom nếu format không có lựa chọn tương thích. Kiểm tra cả mapping lẫn dữ liệu đầu vào.

### 8.2. Tránh ngày không đầy đủ

Elasticsearch có quy tắc điền giá trị mặc định cho thành phần ngày bị thiếu trong range query. Những giá trị bị thiếu có thể được điền theo các mặc định như tháng 01, ngày 01 và thời điểm cuối ngày tùy thành phần còn thiếu; kết quả đôi khi không giống cách người đọc hiểu chuỗi.

Ví dụ một giá trị chỉ có năm-tháng như `2099-12` có thể được mở rộng với các thành phần mặc định theo quy tắc parser. Khi kết hợp `gt`, `gte`, `lt`, `lte`, kết quả còn chịu rounding tương ứng.

**Thực hành tốt:** truyền timestamp đầy đủ hoặc biểu thức date math rõ ràng. Nếu muốn truy vấn toàn tháng, dùng hai đầu tháng:

~~~json
{
  "range": {
    "created_at": {
      "gte": "2026-12-01T00:00:00Z",
      "lt": "2027-01-01T00:00:00Z"
    }
  }
}
~~~

### 8.3. Epoch seconds và epoch milliseconds

Một timestamp Unix thường gặp ở ứng dụng có thể ở đơn vị **seconds**, còn Elasticsearch date mặc định diễn giải numeric value là **milliseconds**. Ví dụ:

~~~text
Unix seconds:      1795910400
Unix milliseconds: 1795910400000
~~~

Hai số chênh nhau 1.000 lần. Nếu gửi epoch seconds vào field `date` mà không chuyển đổi, ngày có thể rơi vào năm 1970 thay vì năm mong muốn.

Đặt tên biến có đơn vị rõ như `createdAtEpochMillis`; convert ở một nơi và test bằng ngày đã biết. Không đoán đơn vị từ độ dài số nếu hệ thống có nhiều nguồn dữ liệu.

## 9. Lab: range số, date math và timezone

Lab sử dụng một index riêng với dữ liệu giả. Các ngày cố định giúp kiểm tra kết quả lặp lại; date math `now` được thử riêng để kiểm tra cửa sổ động. Cần endpoint HTTPS và API key có quyền tạo index, ghi, tìm kiếm và đọc mapping/settings.

### 9.1. Chuẩn bị

~~~bash
export ES_URL="https://your-elasticsearch-endpoint"
export ES_API_KEY="your-api-key"
export INDEX="lab_range_time_005"
~~~

Không ghi API key thật vào source code, Git hoặc log. Nếu index trùng tên đã tồn tại, xác minh quyền sở hữu và chọn tên lab khác; không xóa index không rõ nguồn gốc.

### 9.2. Tạo mapping

~~~bash
curl --fail-with-body --silent --show-error \
  -X PUT "$ES_URL/$INDEX" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "mappings": {
      "properties": {
        "product_id": { "type": "keyword" },
        "price_minor": { "type": "long" },
        "quantity": { "type": "integer" },
        "rating": {
          "type": "scaled_float",
          "scaling_factor": 100
        },
        "created_at": { "type": "date" },
        "event_time": { "type": "date_nanos" },
        "status": { "type": "keyword" }
      }
    }
  }'
~~~

### 9.3. Ghi dữ liệu cố định

~~~bash
curl --fail-with-body --silent --show-error \
  -X PUT "$ES_URL/$INDEX/_doc/p-101?refresh=false" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "product_id": "p-101",
    "price_minor": 1290000,
    "quantity": 12,
    "rating": 4.75,
    "created_at": "2026-11-29T00:15:00+07:00",
    "event_time": "2026-11-29T00:15:00.123456789+07:00",
    "status": "paid"
  }'

curl --fail-with-body --silent --show-error \
  -X PUT "$ES_URL/$INDEX/_doc/p-102?refresh=false" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "product_id": "p-102",
    "price_minor": 890000,
    "quantity": 3,
    "rating": 4.20,
    "created_at": "2026-11-28T23:50:00+07:00",
    "event_time": "2026-11-28T23:50:00.987654321+07:00",
    "status": "pending"
  }'

curl --fail-with-body --silent --show-error \
  -X PUT "$ES_URL/$INDEX/_doc/p-103?refresh=false" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "product_id": "p-103",
    "price_minor": 450000,
    "quantity": 0,
    "rating": 3.90,
    "created_at": "2026-11-28T00:00:00+07:00",
    "event_time": "2026-11-28T00:00:00.000000001+07:00",
    "status": "cancelled"
  }'

curl --fail-with-body --silent --show-error \
  -X PUT "$ES_URL/$INDEX/_doc/p-104?refresh=false" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "product_id": "p-104",
    "price_minor": 1990000,
    "quantity": 5,
    "rating": 4.95,
    "created_at": "2026-11-29T23:59:59.999+07:00",
    "event_time": "2026-11-29T23:59:59.999999999+07:00",
    "status": "paid"
  }'

curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_refresh" \
  -H "Authorization: ApiKey $ES_API_KEY"
~~~

Nếu bốn thao tác ghi thành công, `_count` dự kiến là 4. Các document có thời gian lưu với offset `+07:00`; Elasticsearch chuyển chúng về UTC để lưu và so sánh.

### 9.4. Range trên giá

Tìm giá từ 500.000 đến dưới 1.500.000:

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_search?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "query": {
      "range": {
        "price_minor": {
          "gte": 500000,
          "lt": 1500000
        }
      }
    },
    "_source": ["product_id", "price_minor"],
    "sort": [{"price_minor": "asc"}]
  }'
~~~

Kỳ vọng **p-101 và p-102**. p-103 thấp hơn ngưỡng; p-104 cao hơn hoặc bằng 1.500.000? Giá p-104 là 1.990.000 nên bị loại.

Thử đúng ranh giới:

~~~json
{
  "query": {
    "range": {
      "price_minor": {
        "gte": 890000,
        "lte": 1290000
      }
    }
  }
}
~~~

Kỳ vọng p-101 và p-102 vì cả hai giá trị đều nằm đúng hai đầu khoảng bao gồm.

### 9.5. Range trên thời gian: ngày 28/11 theo UTC+7

Dùng thời điểm địa phương đầy đủ trong query:

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_search?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "query": {
      "range": {
        "created_at": {
          "gte": "2026-11-28T00:00:00+07:00",
          "lt": "2026-11-29T00:00:00+07:00"
        }
      }
    },
    "_source": ["product_id", "created_at"],
    "sort": [{"created_at": "asc"}]
  }'
~~~

Kỳ vọng **p-102 và p-103**. p-102 ở 23:50 ngày 28/11, p-103 ở đúng 00:00 ngày 28/11; p-101 ở đầu ngày 29/11 nên không nằm trong khoảng. p-104 cũng thuộc ngày 29/11.

### 9.6. Cùng truy vấn bằng time_zone

Thay timestamp có offset bằng giờ địa phương không offset và chỉ định timezone:

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_search?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "query": {
      "range": {
        "created_at": {
          "time_zone": "Asia/Ho_Chi_Minh",
          "gte": "2026-11-28T00:00:00",
          "lt": "2026-11-29T00:00:00"
        }
      }
    },
    "_source": ["product_id", "created_at"],
    "sort": [{"created_at": "asc"}]
  }'
~~~

Kết quả phải giống bước 9.5: **p-102 và p-103**. Nếu không, kiểm tra timestamp gửi vào, timezone, field mapping và liệu client có chuyển đổi giá trị trước khi gửi hay không.

### 9.7. Thử date math theo ngày địa phương

Ngày hiện tại theo timezone Việt Nam:

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_search?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "query": {
      "range": {
        "created_at": {
          "time_zone": "Asia/Ho_Chi_Minh",
          "gte": "now/d",
          "lt": "now+1d/d"
        }
      }
    },
    "_source": ["product_id", "created_at"]
  }'
~~~

Kết quả thay đổi theo ngày chạy. Không hardcode số hit của truy vấn `now` vào golden test. Hãy xác minh khoảng thời gian đã được tính đúng theo timezone và kiểm tra các document nằm sát hai ranh giới.

Vì khoảng này bao trùm **toàn bộ ngày lịch**, nó cũng có thể lấy các document mang timestamp tương lai đã được lên lịch trong ngày. Nếu nghiệp vụ chỉ muốn dữ liệu từ đầu ngày đến đúng thời điểm chạy truy vấn, thay cận trên bằng `lte: "now"`; không dùng `lt: "now+1d/d"` cho mục tiêu đó.

### 9.8. So sánh rolling 24 giờ với ngày lịch

Rolling 24 giờ:

~~~json
{
  "query": {
    "range": {
      "created_at": {
        "gte": "now-24h",
        "lt": "now"
      }
    }
  }
}
~~~

Ngày lịch hôm qua tại Việt Nam:

~~~json
{
  "query": {
    "range": {
      "created_at": {
        "time_zone": "Asia/Ho_Chi_Minh",
        "gte": "now-1d/d",
        "lt": "now/d"
      }
    }
  }
}
~~~

Hai truy vấn có thể trả số lượng document khác nhau. Một cái bắt đầu đúng 24 giờ trước thời điểm chạy; cái kia bắt đầu lúc nửa đêm địa phương của ngày hôm qua.

### 9.9. Range trên date_nanos

Field `event_time` trong lab có độ chính xác nanosecond. Có thể tìm khoảng hẹp:

~~~bash
curl --fail-with-body --silent --show-error \
  -X POST "$ES_URL/$INDEX/_search?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY" \
  -H "Content-Type: application/json" \
  --data '{
    "query": {
      "range": {
        "event_time": {
          "gte": "2026-11-29T00:15:00.123456000+07:00",
          "lt": "2026-11-29T00:15:00.123457000+07:00"
        }
      }
    },
    "_source": ["product_id", "event_time"]
  }'
~~~

Kỳ vọng p-101 nằm trong khoảng một microsecond này. Không dùng cùng giả định precision millisecond cho `date_nanos`; đồng thời kiểm tra định dạng output và độ chính xác được client JSON/Java giữ nguyên.

### 9.10. Kiểm tra mapping và dọn index

~~~bash
curl --fail-with-body --silent --show-error \
  "$ES_URL/$INDEX/_mapping?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY"

curl --fail-with-body --silent --show-error \
  "$ES_URL/$INDEX/_count?pretty=true" \
  -H "Authorization: ApiKey $ES_API_KEY"
~~~

Chỉ xóa khi chắc chắn đây là index lab do bạn tạo và không còn dữ liệu cần giữ:

~~~bash
curl --fail-with-body --silent --show-error \
  -X DELETE "$ES_URL/$INDEX" \
  -H "Authorization: ApiKey $ES_API_KEY"
~~~

Lệnh `DELETE /{index}` xóa toàn bộ index. Không chạy trên index nghiệp vụ.

## 10. Kết hợp range với bool, sort và aggregation

### 10.1. Filter giá và thời gian cùng lúc

~~~json
{
  "query": {
    "bool": {
      "filter": [
        { "term": { "status": "paid" } },
        {
          "range": {
            "price_minor": {
              "gte": 500000,
              "lt": 2000000
            }
          }
        },
        {
          "range": {
            "created_at": {
              "gte": "2026-11-01T00:00:00Z",
              "lt": "2026-12-01T00:00:00Z"
            }
          }
        }
      ]
    }
  },
  "sort": [
    { "created_at": "desc" },
    { "product_id": "asc" }
  ]
}
~~~

Mẫu này lọc đơn đã thanh toán, trong khoảng giá và trong tháng 11 UTC. Nếu báo cáo cần tháng 11 theo giờ địa phương, thay hai timestamp bằng mốc địa phương có offset hoặc khai báo `time_zone`.

### 10.2. Range filter kết hợp full-text

~~~json
{
  "query": {
    "bool": {
      "must": [
        {
          "match": {
            "title": "tai nghe bluetooth"
          }
        }
      ],
      "filter": [
        {
          "range": {
            "price_minor": {
              "gte": 500000,
              "lte": 3000000
            }
          }
        },
        { "term": { "available": true } }
      ]
    }
  }
}
~~~

Phần `match` tham gia relevance; điều kiện range và term trong `filter` chỉ giới hạn tập document. Đây là cách phổ biến cho search sản phẩm có bộ lọc giá.

### 10.3. Date histogram với timezone

Khi tổng hợp số đơn theo ngày địa phương, date histogram cũng cần timezone:

~~~json
{
  "size": 0,
  "aggs": {
    "orders_per_local_day": {
      "date_histogram": {
        "field": "created_at",
        "calendar_interval": "day",
        "time_zone": "Asia/Ho_Chi_Minh"
      }
    }
  }
}
~~~

`calendar_interval: day` chia theo ngày lịch; `time_zone` xác định ranh giới bucket. Nếu dùng `fixed_interval: 24h`, đó là khoảng thời lượng cố định, có thể khác ngày lịch ở vùng có DST. Khi báo cáo theo lịch kinh doanh, thường chọn calendar interval và timezone nghiệp vụ.

## 11. Các lỗi thường gặp

| Triệu chứng | Nguyên nhân | Cách xử lý |
|---|---|---|
| Truy vấn ngày hôm nay lệch 7 giờ | Gửi giờ địa phương nhưng Elasticsearch hiểu UTC | Dùng offset ISO hoặc `time_zone` |
| Dữ liệu ở đúng 00:00 bị bỏ sót | Dùng `gt` thay vì `gte` ở đầu khoảng | Dùng khoảng nửa mở `gte` + `lt` |
| Dữ liệu cuối ngày bị thiếu | Tự đặt `lte 23:59:59.999` trong field nanosecond | Dùng `lt` đầu ngày tiếp theo |
| Truy vấn tháng sai | Dùng `M` và `m` nhầm nhau hoặc hiểu rounding sai | Kiểm tra ký hiệu và quy tắc gt/gte/lt/lte |
| Date query ra năm 1970 | Gửi epoch seconds thay vì milliseconds | Chuẩn hóa đơn vị timestamp |
| Query ngày chỉ có năm-tháng trả kết quả lạ | Thành phần ngày/giờ bị parser điền mặc định | Gửi timestamp đầy đủ hoặc date math rõ ràng |
| Giá 1.000.000 không khớp | Field mapping là keyword/text | Đổi schema bằng index mới/reindex sang kiểu số |
| So sánh float sai ở biên | Dùng float cho tiền hoặc ngưỡng chính xác | Dùng long đơn vị nhỏ hoặc scaled_float |
| Truy vấn `now/d` sai ngày địa phương | Thiếu `time_zone`, rounding theo UTC | Đặt timezone của nghiệp vụ |
| Kết quả `now` thay đổi giữa hai lần test | `now` được tính tại thời điểm request | Dùng ngày neo cố định trong regression |
| Sort theo ngày không ổn định khi nhiều giá trị trùng | Thiếu tie-breaker | Thêm field unique vào sort |
| Query date_nanos mất phần nhỏ giây | Client/format chỉ giữ millisecond | Kiểm tra precision serializer và mapping |

### 11.1. Sort và phân trang theo thời gian

Khi nhiều document có cùng `created_at`, chỉ sort theo ngày có thể làm thứ tự giữa chúng không ổn định. Thêm một field unique làm tie-breaker:

~~~json
{
  "sort": [
    { "created_at": "desc" },
    { "product_id": "asc" }
  ]
}
~~~

Với deep pagination, cân nhắc `search_after` cùng sort ổn định thay vì tăng `from` quá lớn. Nếu dùng `date_nanos`, giữ nguyên độ chính xác của sort value khi chuyển tiếp giá trị `search_after`.

## 12. Tối ưu và vận hành

### 12.1. Đưa range vào filter context

Range dùng để lọc giá, ngày, số lượng thường đặt trong `bool.filter`. Nó không cần đóng góp relevance score; cách này thể hiện đúng ý nghĩa truy vấn và có thể tận dụng cơ chế cache phù hợp.

Không mặc định mọi range query sẽ luôn được cache. Cache phụ thuộc query, segment, cardinality, cấu hình và trạng thái hệ thống.

### 12.2. `now` và query cache

Range sử dụng `now` thay đổi theo từng lần chạy, nên thường không có cùng tính chất cache như khoảng thời gian cố định. Với báo cáo theo ngày đã chốt, hãy tính ranh giới ngày ở ứng dụng và gửi timestamp cố định; điều này giúp truy vấn lặp lại ổn định hơn và dễ kiểm thử.

Không làm tròn ngày chỉ để cache nếu nghiệp vụ thực sự yêu cầu rolling 24 giờ. Tính đúng dữ liệu quan trọng hơn việc ép query vào cache.

### 12.3. Tránh range query trên text/keyword

Range trên `text` hoặc `keyword` là so sánh theo thứ tự term/từ vựng và có thể bị xem là expensive query. Nếu muốn lọc giá hoặc thời gian, hãy dùng field numeric/date đúng mapping. Đừng lưu `"price": "1000000"` kiểu keyword rồi mong range có nghĩa số học.

### 12.4. Index sort và dữ liệu theo thời gian

Với workload đọc theo ngày, cân nhắc cách tổ chức index/data stream, rollover và lifecycle phù hợp. Index sort có thể giúp một số pattern truy vấn nhưng làm tăng chi phí indexing và phải được thiết kế từ lúc tạo index. Không thay số shard hoặc index sort chỉ dựa trên một truy vấn range đơn lẻ; benchmark trên dữ liệu thực.

### 12.5. Range query không phải range field

Phân biệt:

- **Range query:** lọc giá trị scalar của field `long`, `date`, v.v. nằm trong khoảng.
- **Range field type:** field lưu chính một khoảng, ví dụ `integer_range`, `date_range`, `ip_range`.

Ví dụ mapping `date_range`:

~~~json
{
  "mappings": {
    "properties": {
      "booking_window": {
        "type": "date_range"
      }
    }
  }
}
~~~

Document có thể lưu:

~~~json
{
  "booking_window": {
    "gte": "2026-11-01T00:00:00Z",
    "lt": "2026-12-01T00:00:00Z"
  }
}
~~~

Range query trên field range có thể dùng `relation`:

- `INTERSECTS`: khoảng document giao với khoảng truy vấn (mặc định).
- `CONTAINS`: khoảng document chứa toàn bộ khoảng truy vấn.
- `WITHIN`: khoảng document nằm hoàn toàn trong khoảng truy vấn.

`relation` dành cho **range field types**, không phải field `date` scalar thông thường. Range field cũng có những giới hạn aggregation riêng; chỉ dùng khi nghiệp vụ thật sự lưu một khoảng như thời hạn booking, hiệu lực hợp đồng hoặc dải IP.

## 13. Java và Spring Data Elasticsearch

Trong Java, cần thống nhất ba điều:

1. Field `date` trong Elasticsearch có mapping rõ ràng.
2. Giá trị thời gian trong ứng dụng có timezone/instant rõ ràng.
3. Query range dùng cùng quy tắc ranh giới mà API công bố.

Ưu tiên biểu diễn thời điểm tuyệt đối bằng `Instant`; biểu diễn thời gian địa phương theo nghiệp vụ bằng `ZonedDateTime` hoặc `OffsetDateTime` rồi chuyển đổi có chủ đích. Tránh dùng `LocalDateTime` một mình cho thời điểm cần xác định instant vì nó không chứa offset/timezone.

Ví dụ chuyển một ngày địa phương thành hai instant:

~~~java
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;

LocalDate businessDate = LocalDate.of(2026, 11, 28);
ZoneId zone = ZoneId.of("Asia/Ho_Chi_Minh");

Instant start = businessDate.atStartOfDay(zone).toInstant();
Instant end = businessDate.plusDays(1).atStartOfDay(zone).toInstant();
~~~

Sau đó gửi `start` và `end` vào range query với `gte` và `lt`. Cách này giúp xử lý đúng ngày lịch theo timezone, kể cả khi timezone có quy tắc DST. Không cộng cứng 86.400 giây để tìm ngày tiếp theo ở mọi timezone có DST.

Ví dụ Query DSL mà Java client/Spring Data cần tạo tương đương:

~~~json
{
  "range": {
    "created_at": {
      "gte": "2026-11-27T17:00:00Z",
      "lt": "2026-11-28T17:00:00Z"
    }
  }
}
~~~

Đây là khoảng ngày 28/11/2026 theo giờ Việt Nam. Trong Spring Data Elasticsearch, API builder cụ thể thay đổi theo phiên bản thư viện; hãy kiểm tra request JSON thực tế được gửi và mapping của index. Không giả định annotation Java tự xử lý đúng timezone nghiệp vụ nếu query builder đang truyền chuỗi không offset.

### 13.1. Các bài test Java nên có

- Giá đúng biên dưới được bao gồm khi dùng `gte`.
- Giá đúng biên trên bị loại khi dùng `lt`.
- Một timestamp đúng nửa đêm địa phương nằm trong ngày mới, không nằm trong ngày trước.
- Ngày địa phương chuyển thành UTC đúng offset.
- Ngày có DST được tính từ `ZoneId`, không cộng cứng 24 giờ.
- Epoch seconds không bị gửi nhầm thành epoch milliseconds.
- `date_nanos` không bị mất độ chính xác trong serialization.
- Hai document cùng timestamp có tie-breaker sort ổn định.

## 14. Câu hỏi tự kiểm tra và bài tập

1. Khác nhau giữa `gt`, `gte`, `lt`, `lte` là gì? Vì sao khoảng `[start,end)` thuận tiện cho phân trang thời gian?
2. Một sản phẩm có giá đúng 2.000.000. Query `gte:500000, lt:2000000` có lấy document đó không?
3. Vì sao không nên dùng `float` để lưu giá tiền cần so sánh chính xác?
4. Giá trị numeric gửi vào field `date` được hiểu là epoch seconds hay epoch milliseconds?
5. Biểu thức `now-1d/d` được thực hiện theo thứ tự nào?
6. Phân biệt `now-24h` và `now-1d/d`. Khi nào dùng từng biểu thức?
7. Vì sao `M` là tháng nhưng `m` là phút?
8. `time_zone: "Asia/Ho_Chi_Minh"` ảnh hưởng điều gì tới `now/d`? Nó có thay đổi instant của `now` không?
9. Một ngày địa phương bắt đầu lúc 00:00 UTC+7 tương ứng thời điểm UTC nào?
10. Vì sao nên dùng IANA timezone thay vì offset cố định cho một vùng có DST?
11. Giải thích rounding của `gt` và `gte` khi query có `/M`.
12. Vì sao timestamp cuối ngày dùng `lte 23:59:59.999` có thể bỏ sót dữ liệu `date_nanos`?
13. Khi nào dùng `date_range` field thay cho scalar `date` và range query?
14. Thiết kế một Query DSL lọc đơn hàng trạng thái paid, tạo trong tháng trước theo giờ Việt Nam và có amount từ 1.000.000 đến dưới 5.000.000.
15. Viết test Java chuyển `LocalDate` thành hai instant `start` và `end` theo `Asia/Ho_Chi_Minh`; giải thích vì sao dùng `gte` + `lt`.

## 15. Checklist trước khi đưa range query vào production

- [ ] Field được map đúng kiểu numeric/date/date_nanos; không dùng text/keyword cho dữ liệu cần so sánh số học.
- [ ] Đơn vị giá và timestamp được ghi rõ trong hợp đồng dữ liệu.
- [ ] Tiền dùng số nguyên theo đơn vị nhỏ hoặc scaled_float với quy ước cố định.
- [ ] Dùng `gte`/`lt` cho khoảng nửa mở nếu phù hợp nghiệp vụ.
- [ ] Đã phân biệt rolling duration với ngày lịch.
- [ ] Date math dùng đúng đơn vị, chú ý `M` và `m`.
- [ ] `time_zone` là offset hoặc IANA ID đúng với nghiệp vụ.
- [ ] Hiểu rằng `now` luôn là instant hiện tại UTC; timezone ảnh hưởng chuyển đổi và rounding.
- [ ] Timestamp gửi vào có offset rõ hoặc query có `time_zone`.
- [ ] Không dùng ngày thiếu thành phần nếu chưa kiểm soát quy tắc mặc định.
- [ ] Không nhầm epoch seconds với epoch milliseconds.
- [ ] Đã kiểm tra biên dưới, biên trên, nửa đêm, cuối tháng và DST nếu có.
- [ ] `date_nanos` chỉ dùng khi cần và client giữ được độ chính xác.
- [ ] Range filter được đặt trong `bool.filter` nếu không dùng để tính relevance.
- [ ] Sort có tie-breaker khi cần phân trang ổn định.
- [ ] Regression tests dùng ngày neo cố định; không hardcode số hit cho `now`.
- [ ] Đã kiểm tra mapping/query JSON thực tế trên đúng phiên bản Elasticsearch và Spring Data.

## 16. Tài liệu tham khảo chính thức

- [Elasticsearch — Range query](https://www.elastic.co/docs/reference/query-languages/query-dsl/query-dsl-range-query): toán tử, date math, format, timezone và rounding.
- [Elasticsearch — Date field type](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/date): format ngày, epoch milliseconds và lưu trữ UTC.
- [Elasticsearch — Date nanos field type](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/date_nanos): độ chính xác nanosecond và phạm vi.
- [Elasticsearch — Numeric field types](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/number): các kiểu số và scaled_float.
- [Elasticsearch — Date math](https://www.elastic.co/docs/reference/elasticsearch/rest-apis/common-options): anchor, phép cộng/trừ và đơn vị thời gian.
- [Elasticsearch — Date range aggregation](https://www.elastic.co/docs/reference/aggregations/search-aggregations-bucket-daterange-aggregation): date math, timezone và khoảng bucket nửa mở.
- [Elasticsearch — Date histogram aggregation](https://www.elastic.co/docs/reference/aggregations/search-aggregations-bucket-datehistogram-aggregation): calendar interval, fixed interval và timezone.
- [Elasticsearch — Range field types](https://www.elastic.co/docs/reference/elasticsearch/mapping-reference/range): integer_range, date_range và relation.

**Ghi nhớ:** range query đúng không chỉ là đặt `gte` và `lte`. Phải chọn mapping đúng, xác định rõ biên bao gồm/loại trừ, phân biệt khoảng trượt với ngày lịch, và xử lý timezone nhất quán. Với truy vấn theo ngày, mẫu `gte` đầu khoảng + `lt` đầu khoảng kế tiếp thường dễ kiểm chứng và tránh lỗi ở ranh giới hơn việc tự tạo timestamp cuối ngày.
