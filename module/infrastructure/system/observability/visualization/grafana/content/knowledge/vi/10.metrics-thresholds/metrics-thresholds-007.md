# Ánh xạ giá trị thành nhãn trạng thái dễ hiểu

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích **Value mappings** trong Grafana: chuyển giá trị hoặc chuỗi đầu ra của truy vấn thành **nhãn và màu trạng thái dễ hiểu** cho người xem.
- Phân biệt bốn cách ánh xạ phổ biến: **Value**, **Range**, **Regex** và **Special**; lựa chọn phù hợp với dữ liệu thật.
- Phân biệt **Value mapping**, **Thresholds**, **transformations** và **alert rules** để không nhầm cách hiển thị với logic truy vấn hay cơ chế cảnh báo.
- Cấu hình ánh xạ trên Stat, Table, Gauge hoặc các visualization hỗ trợ; áp dụng field overrides khi nhiều trường có ý nghĩa khác nhau.
- Xử lý thận trọng các trường hợp **0**, **không có mẫu**, **null**, **NaN**, giá trị chưa biết và thay đổi đơn vị.
- Kiểm chứng nhãn trạng thái trên dashboard bằng kết quả thật từ Prometheus, Loki, Tempo hoặc backend tương thích, phục vụ điều tra sự cố.

## 1. Từ giá trị máy đọc được đến trạng thái con người hiểu được

Một hệ thống quan sát có thể phát ra các giá trị như `0`, `1`, `2`, `0.037` hoặc các chuỗi `READY`, `DEGRADED`. Máy tính và API hiểu những giá trị này, nhưng người trực hệ thống không nên phải nhớ mọi quy ước trạng thái khi nhìn dashboard.

Ví dụ trong một bảng tình trạng kiểm tra HTTP:

| Target | Giá trị thô | Cách diễn giải đã được xác nhận |
| --- | ---: | --- |
| checkout-api-1 | 1 | Scrape thành công |
| checkout-api-2 | 0 | Scrape thất bại |
| checkout-api-3 | Không có mẫu | Chưa xác minh được |

Nếu một panel chỉ hiện `1` và `0` mà không có mô tả, người xem có thể nghĩ đó là “dịch vụ hoạt động” và “dịch vụ chết”. Với metric Prometheus `up`, cách diễn giải chính xác hơn là **lần scrape target thành công hay thất bại**, không phải kết luận trực tiếp rằng nghiệp vụ của ứng dụng khỏe hoặc hỏng.

Grafana cung cấp **Value mappings** để chỉ định cách hiển thị một giá trị hoặc loại giá trị thành **text** và, ở những visualization hỗ trợ, **color**. Chẳng hạn:

~~~text
Giá trị thô 1 -> "Scrape thành công" (màu xanh)
Giá trị thô 0 -> "Scrape thất bại"   (màu đỏ)
Giá trị null -> "Thiếu dữ liệu"     (màu trung tính)
~~~

Đây là **quy tắc trình bày của panel**, không thay đổi giá trị nằm trong Prometheus và không làm exporter thu thập dữ liệu theo cách khác.

> **Nguyên tắc quan trọng:** Trước khi đặt tên trạng thái, hãy xác nhận **định nghĩa dữ liệu gốc**. Cùng số `0` có thể nghĩa là “không lỗi”, “không kết nối được”, “không có tác vụ đang chạy” hoặc “trạng thái không hợp lệ” ở các metric khác nhau.

## 2. Value mapping nằm ở đâu trong luồng dữ liệu Grafana?

~~~mermaid
flowchart TD
    A["Backend: Prometheus / Loki / nguồn tương thích"] --> B["Query và labels"]
    B --> C["Dữ liệu trả về cho panel"]
    C --> D["Transformations / reduce nếu có"]
    D --> E["Field có value, type và metadata"]
    E --> F["Value mappings / field overrides"]
    F --> G["Stat, Table, Gauge, State timeline..."]
    G --> H["Người trực đọc trạng thái và mở Explore khi cần"]
~~~

Sơ đồ mô tả luồng khái niệm. Thứ tự xử lý nội bộ và cách visualization sử dụng ánh xạ có thể khác theo phiên bản Grafana.

Phân biệt các khái niệm:

| Công cụ | Nó thay đổi điều gì? | Ví dụ |
| --- | --- | --- |
| **PromQL/LogQL/TraceQL** | Chọn và tính dữ liệu tại backend theo ngữ nghĩa truy vấn | Tính tỷ lệ HTTP 5xx hoặc tìm dòng log |
| **Transformations** | Biến đổi, nối, giảm hoặc sắp xếp dữ liệu trả về trong panel | Ghép bảng theo service, thêm cột tính toán |
| **Value mappings** | Thay giá trị được **trình bày** thành text/màu trạng thái tương ứng | `0` thành “Scrape thất bại” |
| **Thresholds** | Định nghĩa các vùng/ngưỡng giá trị để hỗ trợ tô màu và trực quan hóa | Tỷ lệ lỗi lớn hơn 5% dùng màu cảnh báo |
| **Field options / overrides** | Chọn đơn vị, số lẻ, tên hiển thị và quy tắc riêng cho từng trường | Trường `error_rate` hiển thị dạng % |
| **Alert rules** | Đánh giá điều kiện theo lịch và kích hoạt luồng thông báo nếu cấu hình | Cảnh báo khi tỷ lệ lỗi cao kéo dài |

**Value mappings không phải alert rules.** Một ô đỏ trên dashboard không tự gửi thông báo. Tương tự, ánh xạ giá trị `0` thành “OK” không làm PromQL hay phép toán của panel coi `0` thành chuỗi “OK”; các phép tính vẫn cần sử dụng dữ liệu đúng kiểu và đúng đơn vị.

### 2.1. Điều gì xảy ra khi panel có nhiều điểm theo thời gian?

Một panel Time series có hàng trăm điểm; một Stat panel thường trình bày một hoặc một số giá trị đã được giảm từ dữ liệu bằng một **calculation** như Last hoặc Last (not null). Nếu Stat lấy điểm cuối, nhãn hiển thị do value mapping được quyết định từ **giá trị cuối mà panel đang dùng**, không tự mang nghĩa “tình trạng ổn định suốt cả giờ”.

Với State timeline hoặc các visualization về trạng thái, các giá trị rời rạc có thể được thể hiện thành những đoạn trạng thái có màu và nhãn. Tuy nhiên, việc hiển thị **khoảng thời gian kéo dài** còn phụ thuộc dữ liệu, cách nội suy và tùy chọn panel; mapping không tự sinh ra mẫu bị thiếu hoặc tự suy ra một sự kiện đã xảy ra giữa hai lần scrape.

## 3. Bốn loại Value mapping phổ biến

Các kiểu cấu hình dưới đây là khái niệm thông dụng của Grafana. Tên hiển thị hoặc chi tiết UI có thể thay đổi theo phiên bản, nhưng ý nghĩa thiết kế vẫn giữ nguyên.

| Kiểu mapping | Điều kiện khớp | Khi nào dùng? | Ví dụ |
| --- | --- | --- | --- |
| **Value** | Một giá trị chính xác | Mã trạng thái rời rạc | `0 → Failed`, `1 → Passed` |
| **Range** | Một khoảng giá trị số | Mức độ vận hành dựa trên giá trị liên tục | `0–1% → Bình thường` |
| **Regex** | Chuỗi khớp biểu thức chính quy | Phân loại nhiều mã/chuỗi có quy luật | `^ERR_.* → Lỗi ứng dụng` |
| **Special** | Giá trị đặc biệt như null/NaN, khi được hỗ trợ | Hiển thị rõ dữ liệu thiếu hoặc không hợp lệ | `Null → Chưa có dữ liệu` |

### 3.1. Value: ánh xạ giá trị rời rạc

Giả sử một metric `checkout_dependency_state` do ứng dụng **tự định nghĩa** với ngữ nghĩa đã tài liệu hóa:

| Giá trị | Ý nghĩa của metric | Nhãn đề xuất | Màu gợi ý |
| --- | --- | --- | --- |
| 0 | Dependency bình thường | Hoạt động bình thường | Xanh |
| 1 | Dependency phản hồi chậm | Suy giảm hiệu năng | Vàng |
| 2 | Dependency không thể phục vụ | Gián đoạn | Đỏ |

Trong ví dụ này, Value mappings giúp hiển thị mã `0/1/2` thành nhãn. Các giá trị, màu và quy ước trạng thái là **giả định riêng của metric minh họa**, không phải chuẩn chung cho mọi metric Grafana hoặc OpenTelemetry.

**Rủi ro:** Nếu một đội khác định nghĩa `0` là “Down” còn `1` là “Up”, sao chép mapping `0 = Bình thường` từ dashboard cũ sẽ **đảo ngược ý nghĩa**. Hãy kiểm tra tài liệu metric và dữ liệu thật trước khi dùng.

### 3.2. Range: ánh xạ theo khoảng

Giả sử một trường `error_rate_percent` đã được truy vấn và chuyển sang **thang 0–100**. Đội vận hành thống nhất các dải minh họa:

| Khoảng phần trăm | Nhãn | Màu gợi ý |
| --- | --- | --- |
| Từ 0 đến dưới 1% | Trong mức kỳ vọng | Xanh |
| Từ 1 đến dưới 5% | Cần chú ý | Vàng |
| Từ 5% trở lên | Tác động cao | Đỏ |

Đây là **ngưỡng minh họa phục vụ bài học**, không phải ngưỡng an toàn mặc định của ứng dụng. Phải chọn theo SLO, traffic và mức độ ảnh hưởng được đội vận hành thống nhất.

Khi cấu hình Range mapping:

1. Xác nhận trường số đang ở **thang 0–100** hay **0–1**.
2. Xác định rõ các ranh giới 1% và 5% thuộc khoảng nào để tránh khoảng chồng lấn hoặc bỏ sót.
3. Thử đúng các giá trị ranh giới, chẳng hạn `0.99`, `1.00`, `4.99` và `5.00`.
4. Quy định trường hợp ngoài dải hợp lệ, giá trị âm hoặc trên 100 nếu dữ liệu có thể bị lỗi.

Không nhân 100 trong query rồi lại thiết lập unit/logic mapping như thể giá trị vẫn là `0–1`. Một tỷ lệ thô `0.05` có nghĩa 5%, trong khi số `5` trên thang 0–100 cũng có nghĩa 5%; mapping của hai trường phải khác nhau.

### 3.3. Regex: ánh xạ chuỗi có quy luật

Giả sử một bảng trạng thái từ log hoặc một backend trả trường chuỗi:

~~~text
ERR_TIMEOUT
ERR_DB
WARN_RETRY
OK
~~~

Có thể đặt quy tắc Regex:

~~~regex
^ERR_.*
~~~

để trình bày các giá trị bắt đầu bằng `ERR_` thành **“Lỗi ứng dụng”**. Một quy tắc khác có thể khớp `^WARN_.*` thành **“Cảnh báo”**.

Cần chú ý:

- Regex nên có **mốc đầu chuỗi** và quy tắc đủ rõ để không khớp nhầm.
- Đây là ánh xạ theo **giá trị được xem là chuỗi**; không thay thế filter trong LogQL hay parser.
- Việc field có kiểu dữ liệu phù hợp và khả năng áp dụng Regex mapping cần kiểm tra trên visualization đang dùng.
- Với thông tin chi tiết như `ERR_TIMEOUT` và `ERR_DB`, ánh xạ cùng thành “Lỗi ứng dụng” có thể làm mất khác biệt hữu ích. Khi cần điều tra, vẫn nên cho phép mở giá trị gốc trong Table hoặc Explore.

Nếu mục tiêu là **đếm log lỗi**, hãy dùng truy vấn LogQL thích hợp; không đợi đến khâu value mapping mới phân loại tập log cần đếm.

### 3.4. Special: xử lý trạng thái dữ liệu đặc biệt

Trong các phiên bản hỗ trợ, Special mapping thường cho phép chọn các loại giá trị đặc biệt, ví dụ **Null** hoặc **NaN**, và có thể có các lựa chọn khác cho boolean/chuỗi rỗng tùy loại field.

Ví dụ:

| Giá trị/trạng thái đầu vào | Nhãn gợi ý | Ý nghĩa thực tế phải xác minh |
| --- | --- | --- |
| Null trong một field | Không có mẫu | Field có mặt nhưng giá trị không có |
| NaN | Giá trị không hợp lệ | Kết quả tính toán không phải số hữu hạn |
| Boolean true | Điều kiện thỏa | Chỉ khi ý nghĩa field là một điều kiện đúng/sai |
| Boolean false | Điều kiện không thỏa | Không suy ra healthy/unhealthy nếu chưa định nghĩa |

**Phân biệt cực kỳ quan trọng:** *Null value được đưa đến visualization* không nhất thiết giống **truy vấn trả về hoàn toàn không có series**. Mapping Null chỉ có thể được áp dụng khi panel nhận được giá trị/field thuộc trường hợp mà mapping xử lý. Nếu query không trả bất kỳ kết quả nào, cả panel có thể hiển thị **No data** theo cơ chế của panel, không phải một ô “Không có mẫu” như ta mong muốn.

Do đó cần kiểm tra cả hai tình huống: **có field với null** và **không có series/trường dữ liệu**. Nếu phải giám sát thiếu telemetry, hãy thiết kế thêm tín hiệu hoặc quy tắc phát hiện sự vắng mặt, không chỉ trông chờ vào ánh xạ Null.

## 4. Trường hợp điển hình: Prometheus up và những hiểu lầm thường gặp

Prometheus xuất metric `up` cho các scrape target mà nó theo dõi. Một truy vấn trong Explore:

~~~promql
up{job="checkout"}
~~~

Tùy thời điểm và cấu hình, mỗi target có thể có nhãn `instance` và giá trị:

- `1`: scrape target gần nhất thành công.
- `0`: scrape target gần nhất thất bại.
- **Không có series**: không thể suy ra target đã bị lỗi chỉ từ số `0`, vì điều kiện không có series có nguyên nhân khác nhau (target không còn trong phạm vi, sai job, thời gian chọn, dữ liệu thiếu...).

Một bảng Grafana có thể hiển thị:

| Instance | Raw `up` | Nhãn sau mapping |
| --- | ---: | --- |
| checkout-api-1:8080 | 1 | Scrape thành công |
| checkout-api-2:8080 | 0 | Scrape thất bại |
| checkout-api-3:8080 | Không có series trong query | **Không phải** một dòng tự động sinh ra |

Để tạo hai Value mappings cho trường kết quả `up`:

~~~text
Value 1 -> "Scrape thành công"    (xanh)
Value 0 -> "Scrape thất bại"      (đỏ)
~~~

Không đặt tên đơn giản “Ứng dụng khỏe mạnh” cho `up=1` vì `up` chỉ chứng minh scrape tương ứng thành công, trong khi một API vẫn có thể trả HTTP 500 hoặc giao dịch checkout thất bại.

### 4.1. Chọn visualization phù hợp

**Table:** phù hợp khi cần xem đồng thời nhiều target với tên `instance`, job và trạng thái. Chỉ áp dụng mapping cho **trường giá trị up**, không áp dụng cho mọi cột số như cổng, thời gian hoặc request count.

**Stat:** phù hợp với một target hay một số ít giá trị tóm tắt. Cần biết Stat đang lấy **Last**, **Last (not null)** hay phép reduce nào; nếu nhiều series, phải kiểm tra cách panel hiển thị từng series.

**State timeline/Status history:** phù hợp với việc xem trạng thái 0/1 thay đổi theo thời gian. Cần kiểm tra cách hiển thị null/gap và không nối một khoảng mất dữ liệu thành “Scrape thành công” chỉ vì giá trị trước đó là 1.

### 4.2. Câu hỏi điều tra cần tiếp tục

Khi một target chuyển từ “Scrape thành công” sang “Scrape thất bại”, hãy mở Explore và kiểm tra:

1. Target có bị thay thế hoặc biến mất khỏi danh sách scrape không?
2. Lỗi timeout, TLS, network, authentication hay exporter?
3. Dữ liệu về requests/s, HTTP 5xx và latency của ứng dụng còn tồn tại không?
4. Logs trong Loki và traces trong Tempo có giúp phân biệt lỗi instrumentation với lỗi nghiệp vụ hay không?

Nhãn trạng thái giúp **định hướng bước kiểm tra**, không phải bằng chứng đầy đủ cho nguyên nhân sự cố.

## 5. Mapping một tỷ lệ lỗi thành ba mức dễ đọc

Giả sử checkout xuất counter `http_requests_total` với nhãn `service`, `environment` và `status`. Một truy vấn PromQL minh họa tính tỷ lệ HTTP 5xx theo **phần trăm 0–100**:

~~~promql
100 *
sum(
  rate(
    http_requests_total{
      service="checkout",
      environment="production",
      status=~"5.."
    }[5m]
  )
)
/
sum(
  rate(
    http_requests_total{
      service="checkout",
      environment="production"
    }[5m]
  )
)
~~~

Trước khi dùng, cần xác nhận metric và labels thật, counter có mẫu hợp lệ và mẫu số (tổng request rate) lớn hơn 0. Nếu không có request hoặc không có series lỗi, kết quả có thể rỗng, vô hạn hoặc không hợp lệ tùy dữ liệu và biểu thức. **Không tự coi mọi dữ liệu rỗng là 0% lỗi**.

Ví dụ đội vận hành có thể thống nhất:

~~~text
0 <= HTTP 5xx rate < 1%     -> "Trong mức kỳ vọng"
1% <= HTTP 5xx rate < 5%    -> "Cần chú ý"
HTTP 5xx rate >= 5%        -> "Tác động cao"
Không có số hợp lệ          -> "Chưa xác minh"
~~~

Trong panel **Stat**:

- **Value mappings / Range** chuyển kết quả số thành nhãn trên.
- **Color** giúp phân biệt mức độ, nếu visualization và cách tô màu đã bật hỗ trợ.
- **Unit** được đặt theo thang % đã tính.
- **Reduce calculation** phải phù hợp: giá trị cuối, trung bình điểm hay một tỷ lệ trên toàn cửa sổ là các ý nghĩa khác nhau.

### 5.1. Vì sao không áp một dải cố định cho mọi tình huống?

Một route có 1 request lỗi trên 2 requests có tỷ lệ lỗi 50%, nhưng mức ảnh hưởng tổng thể có thể khác route có 500 lỗi trên 10.000 requests (5%). Khi dùng màu “Tác động cao” chỉ dựa trên tỷ lệ, người xem cũng cần biết **lưu lượng**, thời gian, SLO và mức độ quan trọng của nghiệp vụ.

Tốt hơn là có **Stat trạng thái tổng quan** bên cạnh **Time series của tỷ lệ lỗi và throughput**, rồi có data link đến Explore để khoanh vùng route hoặc instance. Mapping làm panel dễ đọc; nó không thay thế việc hiểu mẫu số, cửa sổ tính toán và độ tin cậy của metric.

### 5.2. Trường hợp phần trăm và tỷ phần bị lẫn

Nếu query **không nhân 100**, kết quả có thể là `0.03` nghĩa là 3%. Nếu range mapping dùng ngưỡng `1` và `5` như thể dữ liệu đã là phần trăm 0–100, giá trị `0.03` sẽ bị gán “Trong mức kỳ vọng” dù mức lỗi là 3%.

Hãy xác định rõ:

| Dữ liệu query | Giá trị thể hiện 3% | Ngưỡng cảnh báo 5% trong đúng thang |
| --- | ---: | ---: |
| Tỷ phần `0–1` | 0.03 | 0.05 |
| Phần trăm `0–100` | 3 | 5 |

Đồng thời, chọn unit tương ứng trong Grafana để không hiển thị `300%` cho giá trị 3 khi một unit mong đợi tỷ phần 0–1. Sau khi chỉnh, thử các giá trị ở biên ngưỡng trước khi lưu dashboard.

## 6. Value mappings và Thresholds: dùng khi nào?

Cả hai có thể tham gia mã hóa trạng thái bằng màu, nhưng mục đích thường khác nhau.

### 6.1. Value mapping ưu tiên tên trạng thái

Ví dụ một trường rời rạc:

~~~text
0 -> "Bình thường"
1 -> "Đang suy giảm"
2 -> "Gián đoạn"
~~~

Người trực cần **đọc chữ** hoặc tên trạng thái. Value mapping phù hợp vì mỗi mã có nghĩa rõ.

### 6.2. Thresholds ưu tiên vị trí giá trị trên thang số

Ví dụ HTTP 5xx rate:

~~~text
< 1%      : vùng màu xanh
1% đến 5% : vùng màu vàng
>= 5%     : vùng màu đỏ
~~~

Nếu mục tiêu là **xem giá trị số và mức độ nghiêm trọng**, có thể dùng thresholds để tô màu Stat/Gauge/Time series mà vẫn để người xem đọc 3.7% thay vì chỉ “Cần chú ý”. Nếu mục tiêu là **thẻ trạng thái ngắn**, dùng Value mapping theo khoảng có thể phù hợp hơn.

### 6.3. Không mặc định màu trên panel là alert

Threshold màu hoặc mapping màu **không thay thế Grafana Alerting**. Một panel hiện đỏ chỉ được ai đó nhìn thấy khi dashboard được mở. Muốn thông báo chủ động phải cấu hình alert rule có:

- Query/biểu thức và chu kỳ đánh giá rõ ràng.
- Điều kiện ngưỡng hoặc SLO phù hợp với dữ liệu.
- Cửa sổ đánh giá, thời gian chờ và xử lý No data/execution error.
- Contact point, notification policy hoặc cơ chế thông báo tương ứng.

Không suy ra rằng một quy tắc Value mapping được tự động dùng làm điều kiện của alert rule. **Logic cảnh báo phải được xác định và kiểm thử riêng**.

### 6.4. Cẩn trọng khi kết hợp mappings và thresholds

Nếu cùng một field có cả mapping color và threshold color, màu xuất hiện cuối cùng có thể phụ thuộc visualization, lựa chọn Color mode hoặc field settings. Hãy xem kết quả ngay trên panel thay vì giả định cách ưu tiên màu chung cho mọi visualization/phiên bản.

Khuyến nghị thiết kế: chọn **một thông điệp nhất quán**. Ví dụ “Gián đoạn” không được tô xanh, và “Trong mức kỳ vọng” không được tô đỏ vì hai lớp cấu hình không thống nhất.

## 7. Thao tác cấu hình trong giao diện Grafana

Tên mục và vị trí có thể khác theo phiên bản và quyền. Quy trình phổ biến:

1. **Mở dashboard**, chọn panel hoặc thêm panel mới.
2. **Chọn data source và query**. Chạy truy vấn, xác minh giá trị thô và đơn vị trước khi sửa cách hiển thị.
3. **Chọn visualization** thích hợp: Stat cho trạng thái tóm tắt, Table cho nhiều đối tượng, State timeline/Status history cho thay đổi trạng thái theo thời gian, hoặc kiểu khác có hỗ trợ mapping.
4. Trong phần cấu hình field, tìm **Value mappings** rồi chọn **Add value mapping** (hoặc thao tác tương đương).
5. Chọn **Value / Range / Regex / Special** đúng kiểu dữ liệu. Khai báo điều kiện khớp, text hiển thị và color nếu cần.
6. Nếu panel có nhiều field, dùng **Field overrides** để chọn đúng cột hoặc series được ánh xạ. Không áp dụng một quy tắc trạng thái cho các trường có ý nghĩa khác nhau.
7. Chọn **Unit**, decimals, calculation, color mode và display settings phù hợp; xác minh mapping hoạt động trên visualization đó.
8. Kiểm thử các giá trị hợp lệ, giá trị biên, giá trị không hợp lệ, null và trường hợp hoàn toàn No data.
9. **Apply và Save dashboard** theo quy trình của giao diện. Mở lại dashboard để xác minh cấu hình được lưu, không chỉ có hiệu lực trong phiên Edit.

### 7.1. Với Table: chỉ map cột trạng thái

Giả sử truy vấn hoặc transformation trả:

| instance | scrape_status | requests_per_second |
| --- | ---: | ---: |
| api-1 | 1 | 120.5 |
| api-2 | 0 | 0.0 |
| api-3 | 1 | 95.2 |

Áp dụng mapping:

~~~text
Field: scrape_status
  1 -> "Scrape thành công"
  0 -> "Scrape thất bại"
~~~

**Không** áp dụng mapping trên `requests_per_second`: tại đó `0.0` là không có request trong phép đo tương ứng, không phải scrape thất bại. Có thể dùng một Field override khớp tên trường `scrape_status` để tránh nhầm lẫn.

Sau khi thiết lập, kiểm tra cell display mode thích hợp (ví dụ màu chữ hoặc màu nền) nếu muốn thấy màu mapping; màu được sử dụng tùy khả năng của phiên bản và visualization. Chữ nhãn nên vẫn đủ rõ khi không hiển thị màu.

### 7.2. Với Stat: chọn calculation đúng

Nếu query trả các điểm `1, 1, 0, 1` theo thời gian, một Stat lấy `Last` có thể hiển thị `1 → Scrape thành công`. Điều đó **không nói rằng tất cả các lần scrape trong khoảng đều thành công**, vì đã có điểm `0` trước đó.

Nếu câu hỏi cần xác minh “Trong 15 phút qua có scrape nào thất bại không?”, phải **thay phép tính hoặc truy vấn**, ví dụ:

~~~promql
min_over_time(up{job="checkout"}[15m])
~~~

Với một target có đủ dữ liệu, nếu từng có mẫu `0` trong cửa sổ thì min có thể bằng `0`. Nhưng khi **không có mẫu nào** trong cửa sổ, biểu thức có thể không trả series và không được coi là `1`. Ngoài ra `min_over_time` không phát hiện những lỗi xảy ra giữa các lần scrape mà không có mẫu phản ánh.

Panel có thể đặt title **“Scrape thành công liên tục 15 phút?”** nếu định nghĩa thật là minimum của `up` trong khoảng, và mapping `1 → “Không ghi nhận scrape thất bại”`, `0 → “Có scrape thất bại”`. Tên này cẩn trọng hơn “Dịch vụ luôn khỏe mạnh”.

### 7.3. Với State timeline: cần giữ nghĩa thời gian

Nếu metric trạng thái rời rạc 0/1/2 xuất theo thời gian, hãy dùng mapping để hiện:

~~~text
0 -> "Hoạt động"
1 -> "Suy giảm"
2 -> "Gián đoạn"
~~~

Khi xem dải trạng thái, xác định cách panel xử lý **gap**, null và các đoạn không có dữ liệu. Một khoảng màu xanh kéo dài có thể đến từ quy tắc giữ trạng thái cuối hoặc nối các điểm tùy cài đặt, chứ không chứng minh rằng mọi giây trong khoảng đã được ứng dụng báo “Hoạt động”.

Nếu cần kết luận về thời gian downtime, phải có định nghĩa trạng thái, độ hạt thu thập và phương pháp tính duration rõ ràng.

## 8. Kết hợp mapping với Explore, logs và traces

Value mappings thường xuất hiện trong panel tổng quan, nhưng quá trình điều tra sự cố vẫn cần đi từ **trạng thái** tới **bằng chứng**.

### 8.1. Metrics: phát hiện dịch vụ đang suy giảm

Ví dụ một Stat cho tình trạng checkout dựa vào `checkout_dependency_state` hoặc tỷ lệ lỗi trên Prometheus. Khi hiện “Suy giảm”, người trực chuyển sang Time series của HTTP 5xx, p95 latency và throughput để biết **bắt đầu từ khi nào và ảnh hưởng phạm vi nào**.

### 8.2. Logs: đọc sự kiện thực tế trong Loki

Ví dụ truy vấn khám phá:

~~~logql
{service_name="checkout", environment="production"} |= "timeout"
~~~

Nếu Loki log stream hoặc bảng có trường chuỗi `level` nhận `INFO`, `WARN`, `ERROR`, có thể map chúng thành “Thông tin”, “Cảnh báo”, “Lỗi” trong một bảng hỗ trợ. Nhưng mapping tên level **không thay đổi nội dung log** hoặc mức độ nghiêm trọng của sự cố.

Nếu muốn biểu đồ số log lỗi theo thời gian, hãy dùng LogQL metric query:

~~~logql
sum by (service_name) (
  count_over_time(
    {service_name="checkout",environment="production"} |= "ERROR" [5m]
  )
)
~~~

Đơn vị của kết quả là **số dòng log khớp trong cửa sổ 5 phút**, không phải tỷ lệ request lỗi. Hãy đặt tên và unit đúng trước khi đặt các ngưỡng hay nhãn trạng thái cho nó.

### 8.3. Traces: xác minh điểm chậm trong Tempo

Một truy vấn TraceQL minh họa:

~~~traceql
{ resource.service.name = "checkout" }
~~~

Truy vấn giúp tìm traces phù hợp nếu hệ thống đã instrument thuộc tính đó. Với trace cụ thể, hãy xem các spans, thời lượng và quan hệ phụ thuộc trong Explore/Tempo. Mapping của một Stat không thay thế quan hệ spans hoặc tự suy ra nguyên nhân gốc.

Một đường điều tra hữu ích là:

~~~text
Stat "Suy giảm"
   -> Time series HTTP 5xx và latency
   -> Explore Loki theo service/time range
   -> Trace ID trong log (nếu có)
   -> Trace view của Tempo
~~~

Điều kiện là data source UID, quyền, môi trường, nhãn và trace context liên kết đúng. Nếu không có trace ID hoặc sampling đã bỏ request, không thể bảo đảm mở được trace tương ứng.

## 9. Tránh đánh lừa người xem khi sử dụng nhãn và màu

| Sai lầm | Vì sao nguy hiểm? | Cách khắc phục |
| --- | --- | --- |
| Map `0` thành “OK” mà không đọc định nghĩa metric | Có metric mà 0 biểu thị lỗi | Xác minh semantics của từng field |
| Map `up=1` thành “Ứng dụng khỏe mạnh” | Chỉ biết scrape thành công | Ghi “Scrape thành công”; theo dõi SLI nghiệp vụ riêng |
| Đổi toàn bộ null thành “OK” | Che mất dữ liệu hoặc lỗi ingest | Ghi “Chưa xác minh”; kiểm tra nguồn thu thập |
| Coi query không trả series là một Null cell | Mapping Null không áp dụng nếu không có field/series | Kiểm tra riêng trạng thái No data của panel |
| Dùng ngưỡng 1 và 5 cho dữ liệu 0–1 | Ánh xạ sai phần trăm | Thống nhất thang đo, unit và kiểm tra giá trị biên |
| Dùng màu đỏ trong Value mapping rồi tưởng alert đã chạy | Không có thông báo chủ động | Cấu hình và thử alert rule riêng |
| Dùng Last not null để hiển thị “OK” khi telemetry vừa mất | Có thể giữ giá trị cũ và che thiếu dữ liệu | Kiểm tra độ tươi dữ liệu và policy No data |
| Mapping trạng thái khác nhau lên mọi field trong bảng | Cột lưu lượng 0 bị hiểu là sự cố | Dùng field override đúng cột |
| Chỉ dùng màu, không hiển thị chữ | Khó tiếp cận và khó giải thích khi in/chụp | Ghi nhãn rõ ràng, màu chỉ hỗ trợ |
| Dải Range chồng lấn hoặc có lỗ hổng | Giá trị biên bị gán nhãn khó dự đoán | Kiểm tra từng giá trị giáp ranh và thứ tự rule |
| Mapping chuỗi bằng Regex quá rộng | Các lỗi khác nhau đều thành “Lỗi” | Thiết kế regex cụ thể, giữ khả năng xem giá trị gốc |
| Trạng thái chỉ tính theo một target nhưng title ghi toàn service | Đánh giá sai phạm vi ảnh hưởng | Đặt title đúng scope hoặc viết query tổng hợp phù hợp |
| Mapping màu xanh cho tỷ lệ lỗi nhưng thiếu lưu lượng | Có thể bỏ qua vấn đề mẫu nhỏ/không có requests | Hiển thị throughput và số mẫu kèm theo |

### 9.1. Quy ước màu nên nhất quán

Một quy ước thường dễ hiểu là:

- **Xanh:** bình thường hoặc đáp ứng tiêu chí đã được xác định.
- **Vàng/cam:** cần chú ý hoặc suy giảm.
- **Đỏ:** vượt ngưỡng nghiêm trọng hoặc gián đoạn.
- **Xám/trung tính:** chưa biết, thiếu mẫu hoặc chưa được xác minh.

Đây là quy ước trình bày, không phải bảo đảm sức khỏe. Nếu tổ chức dùng bảng màu khác, hãy giữ nhất quán và có chú giải. Không dùng màu làm kênh truyền đạt duy nhất vì hạn chế thị giác màu và tình huống ảnh chụp đen trắng.

## 10. Tình huống vận hành: checkout có mã trạng thái

Giả sử ứng dụng tự xuất metric `checkout_dependency_state`:

~~~text
checkout_dependency_state{dependency="payment",environment="production"} 0
checkout_dependency_state{dependency="inventory",environment="production"} 1
checkout_dependency_state{dependency="fraud",environment="production"} 2
~~~

Đội phát triển xác nhận:

| Raw value | Mapping text | Mapping color |
| --- | --- | --- |
| 0 | Hoạt động bình thường | Xanh |
| 1 | Suy giảm | Vàng |
| 2 | Gián đoạn | Đỏ |
| Null | Chưa xác minh | Xám |

Trong Grafana:

1. Dùng **Table** để liệt kê từng dependency và raw/status field.
2. Dùng **Value mappings** cho trường trạng thái, không cho cột tên dependency.
3. Dùng **field Display name** như “Tình trạng phụ thuộc” để tránh cột có tên mơ hồ `Value`.
4. Kiểm tra rằng ba dependency có ba hàng; nếu query bị cộng gộp thành một số duy nhất thì mapping không thể phục hồi các dependency đã mất.
5. Khi payment chuyển sang “Gián đoạn”, mở biểu đồ thời gian của dependency và các metric ảnh hưởng checkout để xem diễn biến.
6. Mở Explore Loki/Tempo ở cùng environment, khoảng thời gian để tìm lỗi payment và trace của request liên quan.

### 10.1. Nếu ứng dụng xuất mã 3 ngoài quy ước?

Không mặc định map `3` thành “Bình thường” hoặc “Gián đoạn” theo cảm tính. Cần xem ý nghĩa của mã mới và cập nhật tài liệu metric/mapping có kiểm soát. Trong giai đoạn chưa rõ, một nhãn mặc định trung tính hoặc hiển thị raw value giúp phát hiện vấn đề hơn là ẩn mã bất ngờ.

### 10.2. Nếu payment không còn trả series?

Không có hàng payment trong Table **khác** với có hàng payment và giá trị 0. Cần kiểm tra ingestion, nhãn, time range, target, retention và quyền. Nếu yêu cầu sản phẩm là luôn có danh sách dependency kể cả khi telemetry mất, phải thiết kế một **nguồn danh mục đối tượng** hoặc truy vấn hợp thành dữ liệu thích hợp; Value mappings không tự tạo hàng bị thiếu.

## 11. Checklist trước khi chia sẻ dashboard

- [ ] Xác nhận định nghĩa của từng giá trị thô từ instrumentation hoặc API, không suy diễn từ tên field.
- [ ] Chọn đúng loại mapping: Value, Range, Regex hoặc Special.
- [ ] Kiểm tra unit và thang dữ liệu 0–1 hay 0–100 trước khi thiết lập Range.
- [ ] Đặt text ngắn gọn, không mơ hồ và không khẳng định vượt quá điều metric đo được.
- [ ] Kiểm tra trường hợp 0, giá trị biên, giá trị ngoài dải, null, NaN và hoàn toàn No data.
- [ ] Nếu có nhiều fields, chỉ áp dụng mapping cho trường phù hợp bằng overrides.
- [ ] Chọn cách tô màu được visualization hỗ trợ và thống nhất với text.
- [ ] Xác minh Stat dùng đúng calculation và không che mất trạng thái lỗi cũ hoặc thiếu telemetry.
- [ ] Đối chiếu dữ liệu trên Explore, đúng UID, time range, labels, environment và tenant.
- [ ] Không nhầm mapping/threshold màu với một alert rule đã được cấu hình.
- [ ] Có link hoặc đường điều tra tới metrics, logs, traces nếu trạng thái cần được kiểm chứng sâu.
- [ ] Lưu dashboard và mở lại để xác nhận cấu hình vẫn hoạt động với vai trò người xem thực tế.

## 12. Bài thực hành

### Bài A — Ánh xạ mã trạng thái rời rạc

Một trường `queue_processor_state` do hệ thống giả định định nghĩa `0 = IDLE`, `1 = RUNNING`, `2 = FAILED`.

1. Tạo một Table hoặc Stat hiển thị trường này.
2. Cấu hình ba **Value mappings** với tên tiếng Việt chính xác.
3. Gán màu nhất quán; giải thích vì sao `IDLE` không nhất thiết phải màu đỏ.
4. Thử giá trị 3 và giá trị null, mô tả hành vi phù hợp.
5. Trình bày sự khác nhau giữa “không có một giá trị hợp lệ” và “query không có series”.

**Gợi ý đối chiếu:** `0 → Đang chờ`, `1 → Đang xử lý`, `2 → Lỗi xử lý`; màu phải dựa vào ý nghĩa vận hành. Giá trị 3 cần được xác nhận với định nghĩa mới; null nên được đánh dấu chưa xác minh, không gán thành bình thường.

### Bài B — Ánh xạ tỷ lệ lỗi

Một PromQL đã cho tỷ lệ lỗi checkout dưới dạng **tỷ phần từ 0 đến 1** và kết quả giả định:

~~~text
0.004
0.016
0.075
null
~~~

1. Đặt ba dải trạng thái tương ứng dưới 1%, từ 1% đến dưới 5%, từ 5% trở lên.
2. Viết các ranh giới **đúng với thang 0–1**.
3. Nêu nhãn/màu của từng giá trị theo dải đã đặt.
4. Giải thích vì sao null không thể mặc định tương đương 0% lỗi.
5. Giải thích dữ liệu mẫu số quá nhỏ có thể làm tỷ lệ lỗi biến động mạnh ra sao.

**Gợi ý đối chiếu:**

| Giá trị | Phần trăm | Nhãn |
| --- | ---: | --- |
| 0.004 | 0,4% | Trong mức kỳ vọng |
| 0.016 | 1,6% | Cần chú ý |
| 0.075 | 7,5% | Tác động cao |
| null | Không xác định | Chưa xác minh |

### Bài C — Chẩn đoán panel thực tế

Một Stat panel có query `up{job="checkout"}`, mapping `1 → Healthy`, `0 → Down`, và calculation **Last (not null)**. Sau khi exporter ngừng gửi dữ liệu, panel vẫn xanh trong một lúc.

1. Nêu ít nhất ba nguyên nhân khiến người xem có thể bị đánh lừa.
2. Đề xuất nhãn chính xác hơn cho metric `up`.
3. Giải thích vì sao cần kiểm tra độ tươi dữ liệu và hành vi No data.
4. Đề xuất một Time series hoặc State timeline bổ sung để kiểm tra lịch sử scrape.
5. Mô tả đường đi từ trạng thái bất thường sang logs/traces để kiểm chứng nguyên nhân nghiệp vụ.

**Gợi ý:** Cần phân biệt lần scrape thành công, tình trạng nghiệp vụ, điểm cuối không null, series vắng mặt và thời gian dữ liệu được thu thập. Không kết luận ứng dụng khỏe chỉ từ màu xanh của Stat.

### Tự đánh giá

Một bài làm đạt yêu cầu khi người học **không đảo nghĩa mã**, **không nhầm thang phần trăm**, **không che mất thiếu dữ liệu**, áp dụng mapping đúng field và hiểu rằng màu/nội dung hiển thị không tự thiết lập cảnh báo hoặc thay đổi dữ liệu nguồn.

## 13. Ghi nhớ

**Value mappings biến giá trị kỹ thuật thành nhãn trạng thái dễ đọc, không thay đổi bản chất dữ liệu.** Dùng **Value** cho mã rời rạc, **Range** cho dải số đã định nghĩa, **Regex** cho chuỗi có quy luật và **Special** cho giá trị đặc biệt khi visualization hỗ trợ. Luôn xác nhận ý nghĩa metric, kiểu dữ liệu, đơn vị, ranh giới và tình huống dữ liệu vắng mặt trước khi đặt tên “Bình thường”, “Suy giảm” hay “Gián đoạn”.

Trong Grafana, mappings và thresholds giúp người trực đọc nhanh dashboard; alert rules, truy vấn backend và liên kết Explore lại phục vụ những mục đích riêng. Khi một nhãn trạng thái bất thường xuất hiện, cần tiếp tục đối chiếu metrics, logs và traces theo đúng service, môi trường và thời gian, thay vì xem màu sắc của panel như kết luận cuối cùng về nguyên nhân sự cố.
