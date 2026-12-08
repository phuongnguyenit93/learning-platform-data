# Chọn tooltip và chú giải phục vụ so sánh chuỗi

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích vai trò khác nhau của **tooltip** (thông tin tại điểm đang quan sát) và **legend/chú giải** (nhận diện, theo dõi và tổng hợp các chuỗi) trong panel **Time series** của Grafana.
- Lựa chọn các chế độ tooltip **Single**, **All** hoặc **Hidden** theo câu hỏi vận hành; sử dụng thứ tự giá trị, số lượng chuỗi và ngữ cảnh thời gian phù hợp.
- Chọn legend dạng **List** hoặc **Table**, vị trí hiển thị và các giá trị tổng hợp như Last, Min, Max, Mean mà không đánh đồng chúng với giá trị tại con trỏ.
- Tạo tên chuỗi dễ phân biệt từ các nhãn Prometheus hoặc kết quả truy vấn phù hợp, tránh trùng tên, mất nhãn và sai đơn vị.
- Thiết kế một biểu đồ so sánh nhiều chuỗi mà người trực có thể dùng để khoanh vùng bất thường, mở Explore và điều tra tiếp bằng logs hoặc traces.

## 1. Tooltip và chú giải giải quyết hai câu hỏi khác nhau

Một panel Time series trong Grafana vẽ các giá trị theo trục thời gian. Ví dụ, ba đường thể hiện tốc độ HTTP 5xx của các route trong dịch vụ checkout:

| Chuỗi | Ý nghĩa |
| --- | --- |
| `checkout · /payments · 5xx/s` | Tốc độ lỗi HTTP 5xx tại route thanh toán |
| `checkout · /orders · 5xx/s` | Tốc độ lỗi HTTP 5xx tại route đơn hàng |
| `checkout · /cart · 5xx/s` | Tốc độ lỗi HTTP 5xx tại route giỏ hàng |

Khi người trực hỏi **“Đường nào là /payments?”**, câu trả lời nằm ở **legend**. Khi hỏi **“Lúc 14:12, /payments và /orders có bao nhiêu lỗi mỗi giây?”**, cần **tooltip** tại một vị trí thời gian. Khi hỏi **“Trong cả giờ vừa qua, route nào có đỉnh lỗi cao nhất?”**, có thể dùng các giá trị tổng hợp trong legend hoặc truy vấn chuyên biệt.

Hai thành phần này bổ sung cho nhau, nhưng không thay thế nhau:

| Thành phần | Trả lời tốt nhất | Phạm vi thông tin |
| --- | --- | --- |
| **Legend** | Đang hiển thị những chuỗi nào? Đường màu này đại diện cho ai? | Danh tính chuỗi và, nếu cấu hình, thống kê trên dữ liệu thuộc time range |
| **Tooltip** | Tại thời điểm con trỏ đang chỉ, chuỗi này hoặc các chuỗi khác có giá trị bao nhiêu? | Giá trị và ngữ cảnh tại vị trí đang kiểm tra trên biểu đồ |
| **Panel title/description** | Đang đo đại lượng gì, dùng đơn vị và phép tính nào? | Ý nghĩa chung của panel và truy vấn |

Một biểu đồ có nhiều đường nhưng legend chỉ ghi `Series A`, `Series B` sẽ khó sử dụng dù màu sắc đẹp. Một tooltip hiện 30 dòng với nhãn không đầy đủ cũng khiến người trực mất thời gian tìm tín hiệu quan trọng. Vì thế, cần thiết kế **danh tính chuỗi trước**, rồi lựa chọn hành vi tooltip và legend.

## 2. Phải hiểu đầu ra truy vấn trước khi chỉnh giao diện

Grafana có thể nhận các time series từ Prometheus, LogQL metric query của Loki hoặc nguồn khác. Mỗi chuỗi thường gắn với các **labels** hoặc **field metadata** giúp nhận diện, chẳng hạn `service`, `route`, `instance`, `environment`.

Giả sử Prometheus có metric counter:

~~~text
http_requests_total{service="checkout",environment="production",route="/payments",status="500",instance="api-1"}
http_requests_total{service="checkout",environment="production",route="/payments",status="500",instance="api-2"}
http_requests_total{service="checkout",environment="production",route="/orders",status="500",instance="api-1"}
~~~

Đây là **ba series khác nhau**, mặc dù hai series đầu cùng route. Một truy vấn tổng hợp:

~~~promql
sum by (service, route) (
  rate(
    http_requests_total{
      service="checkout",
      environment="production",
      status=~"5.."
    }[$__rate_interval]
  )
)
~~~

trả một chuỗi cho mỗi cặp `service, route`, với giá trị là **HTTP 5xx requests/second**. Truy vấn đã gộp theo service và route nên không còn phân biệt từng instance hoặc từng status 5xx trong kết quả.

Khi thiết kế tooltip/legend, hãy xem **labels còn lại ở kết quả**, không chỉ labels của metric gốc. Nếu muốn so sánh theo instance, cần đổi phép nhóm ở truy vấn. Không thể khôi phục các đường theo instance bằng cách đổi tên legend sau khi dữ liệu đã được cộng gộp.

### 2.1. Quy trình hiểu một chuỗi

~~~mermaid
flowchart LR
    M["Metric gốc và labels"] --> Q["Truy vấn, filter, grouping"]
    Q --> F["Các series/fields kết quả"]
    F --> L["Legend: tên và thống kê"]
    F --> T["Tooltip: giá trị tại thời gian quan sát"]
    L --> I["So sánh và khoanh vùng"]
    T --> I
    I --> E["Explore logs/traces khi cần"]
~~~

**Query Ref ID** như `A`, `B` là mã truy vấn trong panel; **data source UID** như `metrics-prod` là định danh kết nối; **legend name** là tên hiển thị chuỗi. Ba khái niệm này khác nhau. Một query A có thể trả nhiều series, và tên `A` không đủ để xác định chúng.

### 2.2. Đơn vị và thời gian là một phần của danh tính

Nếu biểu đồ dùng `rate(http_requests_total[5m])`, giá trị mang đơn vị requests/second. Nếu dùng `increase(http_requests_total[5m])`, giá trị là số request tăng ước tính trong cửa sổ 5 phút. Nếu lấy số lỗi chia tổng request rồi nhân 100, giá trị là phần trăm.

Một tooltip chỉ ghi `12` là chưa đủ. Người xem cần biết đó là **12 lỗi/s, 12 lỗi trong 5 phút hay 12%**. Hãy cấu hình unit trong field options, đặt tên panel và mô tả công thức để tooltip và legend trình bày nhất quán.

## 3. Chọn chế độ tooltip theo mục đích so sánh

Trong phần thiết lập **Tooltip** của Time series, Grafana thường cung cấp các chế độ **Single**, **All** và **Hidden**. Tên trường hoặc các tùy chọn bổ sung có thể thay đổi theo phiên bản, kiểu visualization và plugin.

### 3.1. Single: tập trung vào chuỗi đang quan sát

**Single** hiển thị thông tin của một chuỗi gần điểm/vị trí người dùng đang trỏ. Phù hợp khi:

- Có nhiều đường nhưng người trực muốn xem kỹ một đường.
- Các đường chồng lên nhau khiến một tooltip liệt kê tất cả trở nên quá dài.
- Người dùng chủ yếu kiểm tra một instance hoặc route riêng lẻ sau khi đã nhận diện qua legend.

**Ví dụ:** panel có 40 instance và người trực đang quan tâm `api-7`. Single có thể giảm nhiễu so với tooltip chứa cả 40 instance.

**Giới hạn:** Nếu mục tiêu là so **nhiều chuỗi tại cùng thời điểm**, việc rê con trỏ lần lượt lên từng đường khó bảo đảm đang đọc các giá trị có cùng timestamp, đặc biệt khi series dày đặc. Nên cân nhắc chế độ All hoặc tách nhóm cần so sánh.

### 3.2. All: so sánh nhiều chuỗi ở một vị trí thời gian

**All** hiển thị thông tin các chuỗi có dữ liệu liên quan tới vị trí thời gian mà người xem đang chỉ, giúp đặt các giá trị cạnh nhau.

Ví dụ hover quanh **14:12** trên panel HTTP 5xx/s:

| Chuỗi | Giá trị minh họa trong tooltip |
| --- | ---: |
| checkout · /payments · 5xx/s | 6,2 |
| checkout · /orders · 5xx/s | 1,8 |
| checkout · /cart · 5xx/s | 0,3 |

Ở ví dụ này, /payments có giá trị lớn nhất quanh vị trí hover, nên là ứng viên cần điều tra tiếp. **Các số trong bảng là dữ liệu giả định để minh họa cách đọc tooltip**, không phải kết quả đã đo của hệ thống thực.

**Nên dùng All khi:**

- So sánh các route, service, cluster hoặc phiên bản ở **cùng thời điểm**.
- Tìm nhóm tăng mạnh nhất trong một lần spike.
- Đối chiếu các percentile cùng đơn vị, ví dụ p50 và p95 latency.

**Cần lưu ý:** All có thể rất dài nếu biểu đồ có hàng trăm chuỗi. Chế độ tooltip không giải quyết được vấn đề cardinality hoặc một truy vấn trả quá nhiều nhãn. Hãy dùng filter, top N, grouping hoặc dashboard chi tiết để giới hạn số chuỗi có ý nghĩa.

### 3.3. Hidden: khi tooltip làm cản trở công việc

**Hidden** ẩn tooltip khi người xem tương tác với biểu đồ. Có thể cân nhắc khi:

- Biểu đồ dùng để nhận biết hình thái hoặc xu hướng tổng quát; các giá trị chi tiết đã được hiển thị ở panel khác.
- Tooltip che khuất vùng dữ liệu quan trọng trong một bố cục đặc biệt.
- Một màn hình trình chiếu cần giao diện ít thành phần nổi.

**Đánh đổi:** Người vận hành mất cách đọc nhanh giá trị tại con trỏ. Nếu dashboard dùng để phân tích sự cố, Hidden thường không phải lựa chọn đầu tiên trừ khi có Table, Stat hoặc đường điều tra khác cung cấp đủ số liệu.

### 3.4. Bảng chọn nhanh

| Nhiệm vụ | Chế độ nên thử đầu tiên | Lý do |
| --- | --- | --- |
| Đọc giá trị một instance cụ thể | Single | Ít nhiễu, tập trung vào một chuỗi |
| So sánh 3–10 route khi lỗi cùng tăng | All | Có giá trị của nhiều chuỗi tại vị trí hover |
| Theo dõi p50, p95 và p99 của một service | All | So các percentile cùng đơn vị |
| Biểu đồ dày 100–200 instance | Single, đồng thời giảm số chuỗi | All dài và khó tìm |
| Trình chiếu xu hướng tổng quát không cần số tại con trỏ | Hidden nếu phù hợp | Giảm thành phần che đồ thị |
| Điều tra giá trị bất thường ở một mốc chính xác | All hoặc Single, kết hợp Explore | Tooltip giúp định hướng; dữ liệu chi tiết cần kiểm chứng ở nguồn |

Không có chế độ nào “tốt nhất” cho mọi panel. Chọn theo **số lượng series, mức độ tương tác và câu hỏi vận hành**.

## 4. Thứ tự các dòng và kích thước tooltip

Trong các phiên bản Grafana hỗ trợ, tooltip kiểu **All** có thể cho phép điều chỉnh **Values sort order** như không sắp xếp, tăng dần hoặc giảm dần; một số thiết lập còn có giới hạn chiều cao để tooltip không che toàn bộ biểu đồ.

**Giảm dần theo giá trị** hữu ích khi tìm route lỗi nhiều nhất hoặc instance có queue depth lớn nhất tại thời điểm đang xem. **Tăng dần** có thể hữu ích khi tìm thành phần throughput thấp bất thường hoặc service có tỷ lệ thành công thấp. **Giữ thứ tự mặc định** phù hợp khi phải đọc các chuỗi theo thứ tự ổn định để so sánh giữa nhiều thời điểm.

Tuy nhiên, sắp xếp theo giá trị có thể khiến vị trí các dòng trong tooltip **thay đổi khi rê con trỏ**. Nếu người trực muốn theo dõi một route cụ thể xuyên nhiều mốc thời gian, danh sách đổi thứ tự liên tục có thể gây khó theo dõi. Cần ưu tiên tên series rõ, và chỉ dùng sort động khi việc tìm giá trị lớn/nhỏ là mục đích chính.

### 4.1. Xử lý chuỗi có giá trị 0 và thiếu dữ liệu

Một số cấu hình hỗ trợ lọc các mục có giá trị 0 khỏi tooltip hoặc điều khiển cách hiển thị các chuỗi. Nếu dùng tính năng đó, hãy bảo đảm việc ẩn giá trị 0 không làm người xem tưởng không có đường đó. Phân biệt:

- **0:** phép đo hợp lệ có giá trị bằng không tại một thời điểm.
- **Null/No data:** không có giá trị thích hợp ở thời điểm cần xem.
- **Series absent:** truy vấn không trả một series tương ứng trong phạm vi đã chọn.

Tooltip có thể không hiển thị một chuỗi khi không có mẫu phù hợp, tùy nguồn dữ liệu và cách nội suy/hiển thị. Không kết luận **“service không lỗi”** chỉ vì không thấy nó trong tooltip.

### 4.2. Căn mốc thời gian khi so sánh

Các chuỗi có thể được thu thập với scrape interval, query step, cửa sổ rate và độ trễ ingest khác nhau. Tooltip **All** tạo một góc nhìn so sánh quanh cùng vị trí trục X, nhưng điều đó không bảo đảm tất cả dữ liệu gốc được ghi nhận cùng một thời điểm chính xác.

Hãy kiểm tra timestamp và interval nếu cần kết luận ở độ chính xác cao. Đặc biệt:

- Đường `rate(counter[5m])` là tốc độ ước tính từ **cửa sổ 5 phút** tại mỗi lần đánh giá; nó không phải số sự kiện duy nhất xảy ra đúng tại giây hover.
- Một điểm từ log metric query `count_over_time(...[5m])` cũng là kết quả tổng hợp trong cửa sổ.
- Series có khoảng trống hoặc thiếu mẫu có thể bị hiển thị/loại bỏ khác nhau tùy cấu hình connect null values và plugin.

Tooltip hỗ trợ đọc nhanh, còn việc xác minh nguyên nhân cần **truy vấn gốc, logs và traces**.

## 5. Legend: List hay Table, đặt ở đâu?

Legend thường có lựa chọn về **chế độ hiển thị**, **vị trí** và các **giá trị thống kê** kèm theo. Với Time series, hai dạng quen thuộc là **List** và **Table**.

### 5.1. List: gọn khi cần nhận diện đường

Ở chế độ **List**, legend ưu tiên hiện tên từng series cùng dấu hiệu màu. Phù hợp với một panel có vài đường và mục tiêu chính là biết đường nào mang ý nghĩa gì.

Ví dụ:

~~~text
● checkout · /payments · 5xx/s
● checkout · /orders · 5xx/s
● checkout · /cart · 5xx/s
~~~

Màu chấm trong ví dụ chỉ mang tính mô tả. Màu thực tế được Grafana gán theo palette, field config và overrides.

### 5.2. Table: so sánh giá trị tổng hợp trên khoảng đang xem

Ở chế độ **Table**, legend có thể hiển thị tên series và một số cột tính toán. Ví dụ:

| Series | Last (not null) | Min | Max | Mean |
| --- | ---: | ---: | ---: | ---: |
| checkout · /payments | 1,2 | 0,0 | 8,7 | 2,1 |
| checkout · /orders | 0,4 | 0,0 | 2,9 | 0,6 |
| checkout · /cart | 0,1 | 0,0 | 0,9 | 0,2 |

Các số là ví dụ giả định, cùng đơn vị **HTTP 5xx requests/second**. Bảng cho biết /payments có **Max** cao nhất trong dữ liệu được trả về thuộc time range đã chọn. Nhưng giá trị **Last (not null)** không nhất thiết bằng giá trị tooltip ở 14:12; nó là phép tính trên dữ liệu của chuỗi trong khung thời gian đang xem.

Table hữu ích khi muốn đối chiếu:

- **Last/Last (not null):** điểm cuối hoặc điểm có giá trị gần cuối được trả về, tùy phép tính.
- **Min/Max:** giá trị nhỏ nhất/lớn nhất trong các điểm của chuỗi được xét.
- **Mean:** trung bình các điểm được trả về theo phép reduce; không mặc nhiên là trung bình có trọng số theo thời gian.
- **Total/Sum:** tổng các giá trị điểm của chuỗi trong phạm vi dữ liệu được xử lý, **không đồng nghĩa tổng số requests** nếu điểm đang có đơn vị requests/second.
- **Count:** số giá trị/điểm tham gia phép tính, không phải số request ứng dụng.

Tên chính xác các calculation và cách xử lý null có thể khác theo phiên bản Grafana. Hãy xác nhận danh sách có sẵn trong phần Legend values/standard calculations ở phiên bản đang sử dụng.

**Quan trọng:** Nếu muốn tổng số HTTP 5xx trong 1 giờ, nên định nghĩa truy vấn phù hợp như `increase` của counter trên đúng khoảng, rồi đặt tên và đơn vị chính xác. Không cộng các điểm requests/s trong legend để gọi là “tổng lỗi trong giờ”, vì step, số điểm và khoảng cách thời gian quyết định cách hiểu phép cộng.

### 5.3. Vị trí Bottom hay Right

**Bottom** thường phù hợp với legend ngắn hoặc khi panel không quá rộng. Nó giữ gần như toàn bộ chiều ngang cho đồ thị nhưng có thể chiếm chiều cao khi tên dài.

**Right** thường phù hợp khi legend dạng Table cần nhiều cột hoặc tên series dài, đặc biệt trên màn hình rộng. Tuy nhiên, đặt legend bên phải sẽ **thu hẹp vùng vẽ**, có thể ảnh hưởng tới độ phân giải truy vấn tự động và giảm số điểm hiển thị theo bề ngang.

| Bố cục | Lợi ích | Điểm cần kiểm tra |
| --- | --- | --- |
| List + Bottom | Gọn, dễ đọc với ít series | Tên dài có thể xuống dòng, chiếm chiều cao |
| List + Right | Tên rõ trên màn hình rộng | Vùng đồ thị còn đủ rộng không? |
| Table + Bottom | So thống kê dưới biểu đồ | Có đủ chiều cao để xem các dòng/cột không? |
| Table + Right | Thuận tiện so tên và nhiều cột thống kê | Độ rộng vùng đồ thị và độ rộng cột có hợp lý không? |

Không cố hiển thị 100 series trong một legend phải cuộn dài. Nếu quá nhiều tên, hãy xem lại việc **lọc hoặc chia panel** trước khi chỉnh kích thước legend.

### 5.4. Giá trị legend phụ thuộc time range và dữ liệu

Khi time picker chuyển từ **Last 15 minutes** sang **Last 24 hours**, các cột Min, Max, Mean và Last có thể thay đổi vì phạm vi được tính đã thay đổi. Nếu Grafana tự điều chỉnh query step hoặc `$__rate_interval`, các phép tính còn có thể phản ánh độ phân giải/cửa sổ làm mượt khác.

Do đó, khi chụp ảnh hoặc chia sẻ một kết luận như “Max của /payments là 8,7 lỗi/s”, phải kèm **time range, query, đơn vị và phạm vi service/environment**. Một giá trị Max của những điểm được hiển thị **không bảo đảm tìm được đỉnh ngắn nhất giữa các bước truy vấn**.

## 6. Đặt tên legend theo nhãn còn lại của truy vấn

Với plugin Prometheus, trường **Legend** thường hỗ trợ template theo nhãn, ví dụ:

~~~text
{{service}} · {{route}} · HTTP 5xx/s
~~~

Khi truy vấn trả các nhãn `service=checkout` và `route=/payments`, tên hiển thị sẽ theo cặp đó. Nếu chỉ dùng:

~~~text
{{service}}
~~~

thì mọi route của checkout có thể có **cùng một tên trong legend**. Người xem rất khó phân biệt các màu khi đổi palette hoặc có đường chồng lấn.

### 6.1. Khi gộp theo service, chỉ nên hiển thị service

~~~promql
sum by (service) (
  rate(
    http_requests_total{
      environment="production",
      status=~"5.."
    }[$__rate_interval]
  )
)
~~~

Legend phù hợp:

~~~text
{{service}} · HTTP 5xx/s
~~~

Không dùng `{{instance}}`, `{{route}}` nếu chúng đã bị gộp mất. Nếu muốn so sánh từng route, chuyển sang `sum by (service, route)` trước rồi mới dùng tên theo route.

### 6.2. Khi so nhiều môi trường, giữ environment

~~~promql
sum by (environment, service) (
  rate(
    http_requests_total{
      service="checkout",
      environment=~"production|staging"
    }[$__rate_interval]
  )
)
~~~

Legend:

~~~text
{{environment}} · {{service}} · requests/s
~~~

Nếu dùng tên `checkout requests/s` cho cả hai series, người trực có thể nhầm kết quả staging thành production. Nếu panel chỉ truy vấn production bằng bộ lọc cứng, legend có thể rút gọn tên môi trường, nhưng panel title hoặc variable phải thể hiện rõ phạm vi.

### 6.3. Nhiều truy vấn trong cùng panel

Giả sử Query A cho throughput, Query B cho HTTP 5xx/s. Cả hai đều dùng đơn vị requests/second:

**Query A:**

~~~promql
sum by (service) (
  rate(http_requests_total{service="checkout",environment="production"}[$__rate_interval])
)
~~~

**Query B:**

~~~promql
sum by (service) (
  rate(http_requests_total{service="checkout",environment="production",status=~"5.."}[$__rate_interval])
)
~~~

Nếu cả hai cùng hiển thị `{{service}}`, tên `checkout` trùng nhau. Hãy đặt legend riêng:

| Query | Legend gợi ý |
| --- | --- |
| A | `{{service}} · all requests/s` |
| B | `{{service}} · HTTP 5xx/s` |

Hai đường cùng trục và đơn vị có thể so sánh về độ lớn. Nhưng **5xx là tập con của all requests**, nên không stack chúng như hai nhóm độc lập; làm vậy sẽ đếm trùng trong tổng chiều cao.

Nếu mục tiêu là so tỷ lệ lỗi (%) với throughput (requests/s), nên dùng **hai panel** vì đơn vị và câu hỏi khác nhau. Một tooltip All trên hai đơn vị không thể đọc thứ tự “lớn hơn” theo nghĩa thống nhất chỉ bằng trị số.

## 7. Tooltip và legend phải phù hợp với loại dữ liệu

### 7.1. Counter và tốc độ

Nếu dùng counter `http_requests_total`, vẽ số tích lũy có thể làm đường chỉ tăng qua thời gian và giảm bất ngờ khi tiến trình restart. Để so throughput, truy vấn `rate` thường phù hợp hơn:

~~~promql
sum by (route) (
  rate(http_requests_total{service="checkout"}[$__rate_interval])
)
~~~

Legend ghi `{{route}} · requests/s`; tooltip cũng dùng đơn vị requests/s. Không gọi giá trị đó “tổng số request” chỉ vì số trong tooltip trông như số đếm.

### 7.2. Phần trăm và tỷ lệ lỗi

Nếu muốn so **HTTP 5xx rate (%) theo route**, cần tính lỗi chia tổng requests ở cùng phạm vi:

~~~promql
100 *
sum by (route) (
  rate(http_requests_total{service="checkout",environment="production",status=~"5.."}[$__rate_interval])
)
/
sum by (route) (
  rate(http_requests_total{service="checkout",environment="production"}[$__rate_interval])
)
~~~

Tên panel nên là `Checkout – HTTP 5xx rate by route (%)`; legend thể hiện route. Cài đặt đơn vị phần trăm phù hợp với thang 0–100 của biểu thức này; không nhân 100 lần nữa trong phần hiển thị.

**Lưu ý mẫu số:** Route có 1 lỗi/2 requests (50%) khác với route có 100 lỗi/10.000 requests (1%). Tooltip All chỉ hiển thị tỷ lệ có thể khiến người xem tập trung vào route rất ít traffic. Khi quyết định mức độ ảnh hưởng, nên có thêm requests/s hoặc bảng kèm số request.

Với mẫu số bằng 0, tỷ lệ không có nghĩa; nếu không có series lỗi, phép chia có thể trả No data thay vì 0%. Đừng tùy tiện biến mọi dữ liệu thiếu thành “0% lỗi”.

### 7.3. Percentile của độ trễ

Nếu dùng histogram request duration, có thể vẽ **p50** và **p95** trên cùng panel vì cả hai cùng đơn vị độ trễ:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, service) (
    rate(http_request_duration_seconds_bucket{service="checkout"}[$__rate_interval])
  )
)
~~~

Query thứ hai có thể thay `0.95` bằng `0.50` để tính p50, sau đó đặt legend riêng `checkout · p95 latency` và `checkout · p50 latency`. Nếu metric đo bằng giây, hãy đặt unit hiển thị là seconds hoặc chuyển đổi sang milliseconds theo cách nhất quán.

Tooltip All giúp thấy **khoảng cách giữa p50 và p95 tại cùng vị trí thời gian**. Nếu p95 tăng còn p50 ổn định, có thể có nhóm yêu cầu chậm hơn đáng kể; cần xem phân phối, logs và traces trước khi kết luận nguyên nhân. Percentile từ histogram còn phụ thuộc độ hạt bucket và số quan sát.

Không đặt một query p95 có đơn vị giây cạnh throughput requests/s trên cùng một trục chỉ để có nhiều đường trong biểu đồ.

### 7.4. Log metrics và trace links

Loki có thể cung cấp time series từ truy vấn LogQL:

~~~logql
sum by (service_name) (
  count_over_time(
    {service_name="checkout",environment="production"} |= "timeout" [5m]
  )
)
~~~

Legend phù hợp: `checkout · log lines containing timeout / 5m`. Đây là **số dòng log trong cửa sổ 5 phút**, không phải tổng request lỗi hoặc lines/second. Nếu đưa nhiều dịch vụ vào panel, giữ nhãn service_name để legend phân biệt.

Với **raw logs**, Explore/Logs view là nơi thích hợp để xem timestamp và message cụ thể; tooltip của Time series không thay thế việc đọc log. Với **traces từ Tempo**, cần xem các spans trong trace view để kiểm tra đường đi yêu cầu. Một truy vấn TraceQL như:

~~~traceql
{ resource.service.name = "checkout" }
~~~

là truy vấn tìm trace, không mặc nhiên sinh một chuỗi thời gian cho Time series panel. Có thể kết nối từ điểm metric hoặc log chứa trace ID sang Tempo khi data source, derived fields/correlations và quyền đã được cấu hình.

## 8. Thiết lập trực tiếp trong Grafana

Tên menu có thể khác nhau giữa các phiên bản và cấu hình. Với một Time series panel, quy trình thường là:

1. **Mở dashboard và Edit panel.** Kiểm tra data source UID, queries, time range và variables trước khi chỉnh cách hiển thị.
2. **Kiểm tra output query.** Xác nhận số chuỗi, nhãn còn lại, đơn vị, giá trị và khoảng thời gian. Dùng Query inspector hoặc Explore nếu kết quả khó giải thích.
3. **Chọn Tooltip mode.** Thử All để so các route tại cùng vị trí thời gian; thử Single nếu biểu đồ dày hoặc mục tiêu là xem một đường; Hidden chỉ khi có lý do trình bày rõ.
4. **Chọn thứ tự hiển thị trong tooltip** nếu được hỗ trợ. Với HTTP 5xx/s, giảm dần có thể giúp thấy route lỗi nhiều nhất; kiểm tra liệu danh sách đổi thứ tự có gây khó theo dõi không.
5. **Chọn Legend mode.** Dùng List để nhận diện nhanh, Table nếu cần Last/Min/Max/Mean. Chỉ chọn các thống kê phục vụ quyết định; quá nhiều cột làm panel khó đọc.
6. **Chọn Legend placement** theo bố cục. Bottom cho panel nhỏ, Right cho màn hình rộng và bảng có nhiều cột, sau đó kiểm tra vùng đồ thị còn đủ đọc không.
7. **Đặt tên chuỗi.** Dùng legend template theo nhãn hoặc field Display name/overrides phù hợp; kiểm tra không có tên trùng nhau do các nhãn bị gộp mất.
8. **Kiểm tra thực tế.** Hover điểm bất thường, đổi time range, thử nhiều lựa chọn variables, so số liệu với Explore.
9. **Apply và Save dashboard** theo giao diện. Mở lại ở chế độ xem thông thường để xác nhận thiết lập đã được lưu.

### 8.1. Ví dụ cấu hình đề xuất

| Thành phần | Thiết lập minh họa |
| --- | --- |
| Panel | Checkout – HTTP 5xx/s theo route |
| Source | Prometheus production, UID `metrics-prod` |
| Query | `sum by (service, route) (rate(...[$__rate_interval]))` |
| Visualization | Time series |
| Unit | requests/second |
| Tooltip mode | All |
| Tooltip sort | Descending nếu cần tìm route cao nhất |
| Legend mode | Table |
| Legend placement | Right khi màn hình đủ rộng |
| Legend name | `{{service}} · {{route}}` |
| Legend values | Last (not null), Max; có thể thêm Mean khi hữu ích |
| Drilldown | Data link/Explore Loki ở cùng time range, service và environment |

Đây là cấu hình khởi điểm. Nếu biểu đồ có quá nhiều route, nên chuyển sang top N hoặc Table riêng thay vì giữ nguyên hàng trăm dòng tooltip/legend.

## 9. Tình huống điều tra: ba route cùng phát sinh lỗi

Giả sử một thời điểm trong ca trực, panel checkout có ba đường `/payments`, `/orders` và `/cart`. Mức HTTP 5xx/s minh họa:

| Thời điểm | /payments | /orders | /cart |
| --- | ---: | ---: | ---: |
| 14:00 | 0,1 | 0,1 | 0,0 |
| 14:05 | 0,2 | 0,1 | 0,0 |
| 14:10 | 3,7 | 0,6 | 0,2 |
| 14:12 | 6,2 | 1,8 | 0,3 |
| 14:15 | 2,4 | 0,8 | 0,1 |
| 14:20 | 0,3 | 0,2 | 0,0 |

*Bảng chỉ nhằm diễn giải tương tác tooltip và legend; không phải telemetry thực tế.*

### 9.1. Câu hỏi 1: Lỗi bắt đầu tăng lúc nào?

Quan sát đồ thị time series với trục thời gian, chọn phạm vi 13:55–14:25. Tooltip giúp đọc các mốc 14:10, 14:12, 14:15. Nếu panel dùng cửa sổ `rate` 5 phút, các giá trị tại những mốc này là tốc độ ước lượng trong **các cửa sổ lịch sử** chứ không phải đúng số lỗi xảy ra trong một giây.

### 9.2. Câu hỏi 2: Route nào tăng nhiều nhất tại 14:12?

Chọn **Tooltip: All**, có thể sắp xếp giảm dần. Lúc 14:12, /payments có giá trị lớn nhất trong ví dụ. Tuy nhiên **lỗi/s cao nhất không nhất thiết có tỷ lệ lỗi cao nhất** nếu số lượng request giữa các route khác nhau. Hãy đối chiếu throughput hoặc error rate (%) khi ưu tiên xử lý.

### 9.3. Câu hỏi 3: Route nào có đỉnh cao nhất trong toàn khoảng?

Chọn **Legend: Table** với cột **Max** trong time range đang xem. /payments sẽ có đỉnh cao nhất theo dữ liệu bảng minh họa. Nhưng Max của những điểm đã trả về có thể bỏ lỡ một đỉnh ngắn hơn query step hoặc nằm giữa các lần scrape; nếu nghi ngờ, phóng gần và kiểm tra telemetry chi tiết.

### 9.4. Câu hỏi 4: Cần điều tra tiếp ở đâu?

Chọn /payments và khoảng thời gian liên quan, sau đó mở Explore Loki với bộ lọc service, environment và thông điệp lỗi. Nếu log có trace ID và liên kết được cấu hình, chuyển sang Tempo để xem spans. Tooltip và legend giúp **chọn đúng đối tượng**, nhưng không chứng minh nguyên nhân gốc.

### 9.5. Nếu /payments không xuất hiện trong tooltip?

Đừng vội kết luận /payments đã hết lỗi. Hãy kiểm tra:

- Có series /payments trong kết quả query không?
- Query có lọc đúng route/status/environment?
- Data source có đang có dữ liệu ở time range và tenant này?
- Có khoảng trống vì scrape thất bại, No data hoặc thiếu mẫu cho `rate`?
- Có cấu hình ẩn giá trị 0 hoặc loại một số chuỗi khỏi tooltip?
- Có dùng transformation/field override khiến series bị đổi tên hoặc bị ẩn không?

Một đường không xuất hiện khác với một giá trị 0 được đo hợp lệ.

## 10. Những lỗi khiến tooltip và legend gây hiểu sai

| Vấn đề | Hậu quả | Cách cải thiện |
| --- | --- | --- |
| Legend chỉ ghi `checkout` cho nhiều route | Nhiều đường cùng tên, khó phân biệt | Dùng `{{service}} · {{route}}` khi còn hai nhãn |
| Truy vấn đã `sum by (service)` nhưng legend vẫn dùng `{{route}}` | Tên chuỗi thiếu hoặc sai | Giữ route trong group by nếu cần, hoặc đổi legend |
| Tooltip All với 200 instance | Tooltip dài, che vùng đồ thị | Giảm số series, nhóm theo service hoặc dùng Single |
| Dùng tooltip Hidden khi điều tra thời điểm spike | Không đọc được giá trị ngay tại vị trí hover | Chọn All hoặc Single theo nhu cầu |
| Sắp xếp tooltip giảm dần nhưng không để ý danh sách thay đổi | Khó theo dõi một chuỗi xuyên thời gian | Kiểm tra tên, cân nhắc giữ thứ tự ổn định |
| Đọc Legend Mean như giá trị đúng tại con trỏ | Nhầm thống kê cả khoảng với giá trị một thời điểm | Phân biệt legend calculation và tooltip |
| Dùng Legend Total trên chuỗi requests/s và gọi là tổng số request | Đơn vị và cách tính sai | Dùng query `increase`/tính tích phân phù hợp câu hỏi |
| Chỉ nhìn cột Max trên khung 7 ngày, query step rất lớn | Có thể bỏ sót đỉnh ngắn | Phóng gần, kiểm tra step và scrape interval |
| So p95 latency (ms) với throughput (req/s) theo trị số trong All | Giá trị không cùng đơn vị | Tách panel hoặc xác định rõ từng trục/đơn vị |
| Coi chuỗi không xuất hiện là bằng 0 | Che thiếu dữ liệu hoặc thiếu quyền | Kiểm tra No data, query và trạng thái ingestion |
| Label chứa request ID hoặc URL động | Quá nhiều series và legend không đọc được | Chuẩn hóa route; dùng logs/traces cho ID chi tiết |
| Legend Right chiếm gần hết panel | Đồ thị quá hẹp, khó quan sát | Chọn Bottom hoặc giảm cột/tên |
| Dùng Display name cố định cho tất cả fields | Mọi đường giống tên dù labels khác | Dùng template theo nhãn hoặc overrides có matcher |
| Tooltip hiển thị sai môi trường do chọn UID khác | Điều tra nhầm hệ thống | Đối chiếu UID, URL, biến environment và quyền |

## 11. Checklist trước khi lưu panel

- [ ] **Panel title** mô tả đúng metric, phép đo, service và đơn vị.
- [ ] **Data source UID** trỏ đúng backend và environment.
- [ ] **Query và phép tổng hợp** giữ lại các nhãn cần phân biệt chuỗi.
- [ ] **Legend** có tên riêng cho từng series, không phụ thuộc màu sắc đơn thuần.
- [ ] **Tooltip mode** phù hợp số chuỗi và nhiệm vụ so sánh; thử hover mốc quan trọng.
- [ ] Các giá trị **Last, Min, Max, Mean, Total** (nếu dùng) được hiểu đúng phạm vi thời gian và đơn vị.
- [ ] Không dùng thống kê **Total** trên chuỗi tốc độ để suy ra tổng sự kiện nếu không có định nghĩa chuyển đổi phù hợp.
- [ ] Tách panel khi có đơn vị hoặc ý nghĩa khác nhau; hiểu rõ No data và 0.
- [ ] Time range, query step, rate window và dữ liệu thực tế đã được kiểm tra.
- [ ] Có đường mở Explore/logs/traces để kiểm chứng sự cố khi cần.
- [ ] Thiết lập còn dễ đọc khi thay độ rộng panel, đổi variables và lưu dashboard.

## 12. Bài thực hành

### Bài A — Thiết kế cho các route

Giả sử Prometheus có counter HTTP requests với nhãn `service`, `environment`, `route`, `status`. Hãy:

1. Viết truy vấn HTTP 5xx requests/s theo route của checkout production.
2. Đặt panel title, unit và legend format để phân biệt ít nhất ba route.
3. Chọn Tooltip Single hay All nếu mục tiêu là so giá trị ba route tại một thời điểm; giải thích lựa chọn.
4. Chọn Legend List hay Table nếu mục tiêu là biết route có đỉnh cao nhất trong một giờ; nêu cột calculation sử dụng.
5. Giải thích vì sao cột Max phụ thuộc time range và step.

**Gợi ý:** `sum by (service, route)(rate(...[$__rate_interval]))`, tooltip All và legend Table có Max là một cấu hình hợp lý để bắt đầu. Nhớ kiểm tra nhãn sau tổng hợp và đơn vị requests/s.

### Bài B — Chẩn đoán các lỗi hiển thị

Một panel có hai query:

~~~text
A = tổng requests/s của checkout
B = HTTP 5xx requests/s của checkout
~~~

Cả hai đều có legend `checkout` và tooltip All. Hãy:

1. Chỉ ra vì sao hai dòng tooltip không thể phân biệt bằng tên.
2. Đặt legend mới cho A và B nhưng giữ cùng đơn vị.
3. Giải thích vì sao không nên stack hai chuỗi theo cách coi chúng là hai thành phần độc lập.
4. Đề xuất cách đưa HTTP 5xx rate (%) vào panel khác và xác định mẫu số cần tính.

### Bài C — Điều tra bằng nhiều tín hiệu

Panel hiển thị số dòng log chứa timeout mỗi 5 phút của nhiều service. Tại 14:12, tooltip All cho thấy checkout cao nhất.

1. Đặt tên panel và legend để người xem biết **đang đếm dòng log**, chưa phải số HTTP requests thất bại.
2. Thiết lập legend Table với Last và Max; giải thích hai số khác gì tooltip tại 14:12.
3. Đề xuất data link tới Explore Loki với cùng service, environment và time range.
4. Nếu log có trace ID, mô tả bước mở trace trong Tempo để kiểm chứng, cùng điều kiện về data source UID và quyền.
5. Nêu ít nhất hai lý do không tìm thấy log/trace dù tooltip cho thấy đỉnh số đếm.

### Tự đánh giá

Một bài làm đạt yêu cầu khi người học giải thích được **tooltip để so tại một vị trí thời gian**, **legend để nhận diện và tổng hợp chuỗi**, đọc đúng đơn vị, tính đúng phép gộp và không nhầm No data với 0. Người học phải chủ động giới hạn số chuỗi, bảo đảm các nhãn cần thiết còn tồn tại và biết cách kiểm chứng các giá trị trên Explore.

## 13. Ghi nhớ

**Tooltip trả lời “tại thời điểm đang xem, giá trị là bao nhiêu?”, còn legend trả lời “đường này là ai và toàn khoảng có đặc điểm gì?”.** Với Grafana Time series, chọn **Single** để tập trung một chuỗi, **All** để so nhiều chuỗi và **Hidden** khi thông tin hover không cần thiết. Chọn **List** để nhận diện nhanh, **Table** để xem Last, Min, Max hoặc Mean và bố trí Bottom/Right theo không gian.

Muốn so sánh đáng tin, cần bắt đầu từ **truy vấn đúng, nhãn còn đủ, unit chính xác, time range có nghĩa**. Màu sắc, tooltip và legend chỉ giúp người trực đọc rõ những gì dữ liệu đã thể hiện; chúng không sửa được phép tính sai hoặc khôi phục dữ liệu nguồn bị thiếu. Khi phát hiện một đường bất thường, dùng time range, service và nhãn phù hợp để mở Explore, đối chiếu logs trong Loki và traces trong Tempo trước khi kết luận nguyên nhân sự cố.
