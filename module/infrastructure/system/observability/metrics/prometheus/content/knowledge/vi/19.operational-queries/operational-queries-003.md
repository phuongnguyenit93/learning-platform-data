# Tính độ trễ và tỷ lệ đáp ứng ngưỡng theo từng nhóm người dùng phù hợp

Một dịch vụ checkout báo p95 latency toàn hệ thống ở mức chấp nhận được, nhưng người dùng gói phổ thông phàn nàn giao dịch chậm. Khi tách số liệu, nhóm khách hàng premium có phần lớn request hoàn tất dưới 300 ms, còn nhóm guest thường xuyên vượt ngưỡng. Cả hai tình huống có thể cùng tồn tại mà dashboard mức service không cho thấy.

Để xác minh, không nên gắn <code>user_id</code> vào metrics hoặc tính trung bình p95 của từng pod. Cần **định nghĩa nhóm người dùng hợp lệ, ổn định và có cardinality thấp**, thu duration của đúng loại thao tác, rồi tính **tỷ lệ observations nằm trong ngưỡng** theo từng nhóm. Histogram của Prometheus phù hợp hơn một Gauge latency trung bình vì nó bảo toàn thông tin phân phối theo các bucket.

Trong chương **Truy vấn vận hành** của module **OBSERVABILITY_METRICS_PROMETHEUS**, bài này kết nối instrumentation, scrape/discovery/relabeling, PromQL, recording/alerting rules, TSDB và Grafana. Mục tiêu là trả lời được câu hỏi vận hành bằng số liệu **đúng phạm vi và đúng mẫu số**, không tạo ra một hệ thống giám sát từng cá nhân.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **mean latency**, **p95 latency** và **tỷ lệ request đáp ứng ngưỡng 300 ms**.
2. Thiết kế nhóm <code>user_group</code> hữu hạn, loại trừ nhau, được phân loại ở phía ứng dụng từ metadata đã được cho phép.
3. Tính số observations, mean latency và tỷ lệ đạt ngưỡng theo **cùng service, môi trường, nhóm người dùng và cửa sổ**.
4. Viết công thức classic histogram với <code>_bucket{le="0.3"}</code>/<code>_count</code> và native histogram với <code>histogram_fraction()</code>.
5. Phân biệt SLI **“nhanh”** với SLI **“thành công và nhanh”**, tránh tính request lỗi là trải nghiệm thành công.
6. Tổng hợp đúng qua các pods/regions, không lấy trung bình các tỷ lệ của pod theo trọng số bằng nhau.
7. Xử lý ít traffic, denominator bằng 0, dữ liệu missing, bucket thiếu, thay đổi user-group taxonomy và Counter reset.
8. Xây dashboard, recording/alerting rules, kiểm thử và runbook với ngưỡng/cardinality có thể vận hành.

## 2. Bắt đầu bằng một hợp đồng SLI

Trước khi viết PromQL, hãy thống nhất **đại lượng** mà dashboard đang đo:

| Câu hỏi | Đề xuất hợp đồng | Vì sao phải cụ thể? |
|---|---|---|
| Đo thao tác gì? | Một lần **checkout operation đã hoàn tất** | Không nhập nhằng với lượt mở trang hoặc order đã commit |
| Bắt đầu/kết thúc lúc nào? | Bắt đầu xử lý operation tại server, dừng khi có kết quả/exception | Không nhất thiết là độ trễ end-to-end trên thiết bị người dùng |
| Nhóm nào? | <code>guest</code>, <code>standard</code>, <code>premium</code>, <code>unknown</code> | Tập giá trị hữu hạn, độc quyền về phân loại |
| Ngưỡng latency? | **Không vượt quá 300 ms** (≤0,3 giây) | Classic histogram phải có bucket <code>le="0.3"</code> |
| Cửa sổ đánh giá? | **30 phút trượt**, scrape mỗi 15 giây (ví dụ) | Cần đủ observations để tỷ lệ có ý nghĩa |
| Tử số “nhanh”? | Số operation hoàn tất **≤300 ms** | Một request nhanh nhưng lỗi vẫn được tính nếu chỉ đo *latency* |
| Mẫu số? | **Mọi operation đã hoàn tất và được ghi duration** trong cùng phạm vi | Không dùng tất cả HTTP requests của metric khác loại |
| Mục tiêu minh họa? | ≥95% operations hoàn tất ≤300 ms mỗi nhóm | Cần được chủ SLO phê duyệt trước production |

**Hợp đồng này chỉ đo latency**, chưa đòi hỏi operation thành công. Nếu mục tiêu thật là “95% yêu cầu checkout **thành công và nhanh**”, tử số phải chỉ bao gồm các operation thành công trong 300 ms, trong khi mẫu số vẫn theo định nghĩa tổng số **eligible attempts**. Ta sẽ xây cả hai phiên bản ở phần sau.

Lựa chọn ngưỡng và nhóm phải có cơ sở sản phẩm, SLA/SLO và hành động vận hành. Không chọn nhóm chỉ vì metric có sẵn một label hoặc vì có thể suy đoán đặc tính của người dùng.

## 3. Phân biệt ba tín hiệu latency

Giả sử trong 10 phút có 1.000 requests, trong đó 950 requests xử lý trong 300 ms. Khi đó:

~~~text
Tỷ lệ đạt ngưỡng 300 ms = 950 / 1000 = 95%
~~~

Đây là **tỷ lệ observations thực sự nằm trong một ngưỡng**, không phải mean latency cũng không phải p95 được ước lượng bằng nội suy.

| Đại lượng | Câu hỏi trả lời | Cần dữ liệu gì? | Ghi chú |
|---|---|---|---|
| **Số observations** | Có bao nhiêu lần thao tác được đo? | <code>_count</code> | Dùng <code>increase</code> hoặc <code>rate</code> theo cửa sổ |
| **Mean latency** | Trung bình mỗi lần mất bao nhiêu giây? | <code>_sum</code> và <code>_count</code> | Tổng duration-rate / tổng count-rate |
| **p95 latency** | Mốc mà khoảng 95% observations có duration không lớn hơn là bao nhiêu? | Classic/native histogram | Được ước lượng theo buckets; không suy từ mean |
| **Tỷ lệ đáp ứng ngưỡng** | Bao nhiêu phần trăm observations ≤300 ms? | Bucket tại 300 ms và <code>_count</code>, hoặc native histogram | Classic bucket đúng ngưỡng cho tỷ lệ trực tiếp |

Hai hệ thống cùng mean 150 ms có thể có tỷ lệ đạt ngưỡng 300 ms **rất khác nhau** nếu phân phối request latency khác nhau. Một số rất ít request cực chậm có thể làm mean tăng mạnh dù tỷ lệ “≤300 ms” vẫn cao. Vì vậy panel nên hiển thị các tín hiệu **bổ sung** nhau.

## 4. Nhóm người dùng “phù hợp” có nghĩa gì?

Trong ví dụ, nhóm <code>user_group</code> diễn đạt **phân khúc trải nghiệm có liên quan đến cách dịch vụ hoạt động**, không phải định danh cá nhân:

| Giá trị | Ý nghĩa đề xuất | Cách phân loại hợp lệ |
|---|---|---|
| <code>guest</code> | Thao tác không gắn với tài khoản đã xác thực | Trạng thái phiên đã được server xác nhận |
| <code>standard</code> | Tài khoản có entitlement thông thường | Dữ liệu gói dịch vụ từ nguồn tin cậy |
| <code>premium</code> | Tài khoản có entitlement premium | Catalog quyền lợi do backend quản lý |
| <code>unknown</code> | Chưa đủ dữ liệu để xác định nhóm | Phương án fallback có kiểm soát |

Quy tắc thiết kế:

1. **Loại trừ nhau:** một observation chỉ thuộc **một** nhóm. Nếu <code>premium</code> đồng thời cũng là <code>standard</code>, hãy thiết kế thứ tự phân loại rõ (premium được ưu tiên), không phát hai lần duration observation.
2. **Toàn vẹn và có fallback:** mọi eligible observation phải có một trong các giá trị đã định nghĩa; không loại bỏ lỗi phân loại khỏi denominator.
3. **Ổn định trong phạm vi đo:** xác định nhóm từ ngữ cảnh tin cậy ở **một ranh giới xác định** (ví dụ khi operation bắt đầu) và dùng nhất quán cho mọi meter của observation.
4. **Nhóm có ý nghĩa vận hành:** nếu tier không ảnh hưởng route, tài nguyên hoặc cam kết trải nghiệm và không dẫn tới hành động cụ thể, không cần thêm nhãn ấy.
5. **Không dùng dữ liệu định danh:** tuyệt đối không thêm <code>user_id</code>, <code>email</code>, <code>phone</code>, <code>session_id</code>, <code>order_id</code>, JWT hay tên khách hàng làm label.
6. **Không suy đoán nhóm nhạy cảm:** tránh nhóm theo đặc tính cá nhân nhạy cảm hoặc các thuộc tính có thể dễ nhận diện. Nếu cần đánh giá trải nghiệm công bằng, thực hiện theo chính sách riêng tư, quản trị dữ liệu và phương pháp thống kê được phê duyệt.

**Không phân nhóm ở <code>relabel_configs</code> của scrape target.** Target relabeling biết metadata của pod/service, **không biết từng người gọi trong mỗi HTTP request**. Nhóm theo request phải được instrument ở ứng dụng hoặc lớp xử lý có quyền truy cập ngữ cảnh hợp lệ. Target labels như <code>environment</code>, <code>region</code> có thể được thêm lúc scrape, nhưng không thay thế <code>user_group</code>.

### Vì sao không tách theo từng tenant/customer?

Mỗi giá trị label khác nhau tạo thêm time series. Với hàng triệu accounts, histogram có thể tạo hàng triệu bộ bucket/time series và rò rỉ dữ liệu qua truy vấn. Nếu cần điều tra một người dùng cụ thể, dùng **logs/traces với phân quyền và thời hạn lưu phù hợp**, không đưa định danh vào Prometheus.

Nhóm quá nhỏ cũng gây rủi ro: tỷ lệ của một nhóm chỉ có 1–2 người có thể tiết lộ hành vi của người đó. Dashboard chia sẻ rộng nên áp dụng ngưỡng tổng hợp tối thiểu, quyền truy cập, chính sách lưu dữ liệu và phê duyệt taxonomy.

## 5. Classic histogram: đếm theo bucket tích lũy

Giả sử ứng dụng xuất metric histogram cho checkout:

~~~text
# HELP checkout_request_duration_seconds Time per completed checkout operation.
# TYPE checkout_request_duration_seconds histogram
checkout_request_duration_seconds_bucket{service="checkout",user_group="standard",outcome="success",le="0.1"} 420
checkout_request_duration_seconds_bucket{service="checkout",user_group="standard",outcome="success",le="0.3"} 970
checkout_request_duration_seconds_bucket{service="checkout",user_group="standard",outcome="success",le="1"} 998
checkout_request_duration_seconds_bucket{service="checkout",user_group="standard",outcome="success",le="+Inf"} 1000
checkout_request_duration_seconds_sum{service="checkout",user_group="standard",outcome="success"} 135
checkout_request_duration_seconds_count{service="checkout",user_group="standard",outcome="success"} 1000
~~~

Các số trên **chỉ minh họa** dạng exposition:

- <code>le="0.3"</code> nghĩa là duration **không lớn hơn 0,3 giây**.
- Classic buckets là **cumulative**: bucket 300 ms đã bao gồm các request ≤100 ms.
- <code>+Inf</code> đã bao gồm mọi observation (thường khớp với <code>_count</code>); **không cộng tất cả các buckets** để tính denominator.
- <code>_sum=135</code> là 135 giây tổng duration; mean **tích lũy** của series ví dụ là 135/1000 = 135 ms.
- Các giá trị xuất là **Counter tích lũy** sau khi meter được khởi tạo; để hỏi “30 phút vừa qua” phải dùng <code>rate()</code>/<code>increase()</code>.

### Điều kiện tiên quyết: bucket 300 ms phải tồn tại

Nếu metric **không có** <code>_bucket{le="0.3"}</code>, phép query classic tại ngưỡng ấy **không nội suy ra số 300 ms**. Nó trả thiếu dữ liệu cho các series không có bucket đó. Đặc biệt nguy hiểm khi một vài pod có bucket 300 ms, các pod còn lại không có: numerator **bị thiếu một phần** trong khi denominator vẫn tính mọi pod, khiến tỷ lệ giả thấp hoặc sai.

Vì vậy phải chuẩn hóa cấu hình bucket trên mọi replicas và xác minh trên endpoint thực trước khi dùng tỷ lệ classic histogram làm SLO.

## 6. Sơ đồ luồng đo và truy vấn

~~~mermaid
flowchart TD
    A["Operation checkout hoàn tất<br/>duration, outcome, user_group"] --> B["Micrometer Timer / classic histogram<br/>các nhãn hữu hạn"]
    B --> C["Counter _count, _sum và<br/>_bucket{le=0.3}"]
    C --> D["Prometheus scrape<br/>cùng nhóm nhãn và timestamp"]
    D --> E["TSDB + range selector [30m]"]
    E --> F["rate(_count[30m])<br/>tổng observations/giây"]
    E --> G["rate(_bucket{le=0.3}[30m])<br/>observations nhanh/giây"]
    E --> H["rate(_sum[30m])<br/>tổng duration/giây"]
    F --> I["SLO: tỷ lệ nhanh = G / F"]
    G --> I
    F --> J["Mean latency = H / F"]
    H --> J
    I --> K["Recording / alerting / Grafana"]
    J --> K
~~~

Điều kiện quan trọng: cả count, sum và bucket phải mô tả **cùng tập eligible operations** và có cùng contract nhãn. Nếu một vế loại request lỗi còn vế kia không loại, tỷ lệ không còn trả đúng câu hỏi đã định nghĩa.

## 7. Công thức classic histogram: tỷ lệ hoàn tất trong 300 ms

Metric giả định: <code>checkout_request_duration_seconds</code>. Mỗi series có nhãn <code>service</code>, <code>environment</code>, <code>user_group</code>, <code>instance</code>, <code>outcome</code>.

~~~promql
sum by (service, environment, user_group) (
  rate(checkout_request_duration_seconds_bucket{
    environment="prod", le="0.3"
  }[30m])
)
/
sum by (service, environment, user_group) (
  rate(checkout_request_duration_seconds_count{
    environment="prod"
  }[30m])
)
~~~

Đọc theo thứ tự:

1. <code>rate(bucket{le="0.3"}[30m])</code> ước lượng **số observations nhanh/giây** của **từng time series**; có xử lý Counter reset.
2. <code>sum by (service,environment,user_group)</code> cộng qua các pod, route và outcome theo phạm vi đã chọn.
3. <code>rate(_count[30m])</code> ước lượng **mọi observations/giây** của mỗi series.
4. Cùng phép <code>sum by(...)</code> tạo denominator có **đúng tập nhãn** với numerator.
5. Chia hai vector cùng nhãn để nhận tỷ lệ **0..1** (khi dữ liệu đủ, mẫu số dương và instrumentation hợp lệ).

Kết quả <code>0.95</code> nghĩa là **95% observations đã được record hoàn tất trong tối đa 300 ms** trên cửa sổ 30 phút, cho đúng nhóm. Nó **không** nói 95% người dùng riêng biệt thấy tốc độ đó; một người dùng có thể tạo nhiều requests.

### Vì sao phải rate trước rồi mới sum?

Các pods có thể restart ở thời điểm khác nhau. Counter buckets/count reset khi process restart. Khi bạn làm <code>rate(...[30m])</code> trên từng series trước khi <code>sum</code>, Prometheus có thể nhận diện các reset riêng. Nếu cộng raw counters của nhiều pods trước, một reset có thể bị sự tăng của pod khác che khuất.

### Có thể dùng <code>increase</code> không?

~~~promql
sum by (service, environment, user_group) (
  increase(checkout_request_duration_seconds_bucket{
    environment="prod", le="0.3"
  }[30m])
)
/
sum by (service, environment, user_group) (
  increase(checkout_request_duration_seconds_count{
    environment="prod"
  }[30m])
)
~~~

Cùng một cửa sổ thì mức tăng tương ứng với rate nhân số giây của cửa sổ; hệ số thời gian khử nhau trong tỷ lệ. Dùng <code>rate</code> thường dễ tái sử dụng cho recording rules; dùng <code>increase</code> thuận tiện khi cần hiển thị số observations trong cửa sổ.

## 8. Tính số mẫu, độ trễ trung bình và tỷ lệ đạt ngưỡng cùng nhóm

### Số observations tăng trong 30 phút

~~~promql
sum by (service, environment, user_group) (
  increase(checkout_request_duration_seconds_count{
    environment="prod"
  }[30m])
)
~~~

Kết quả là **số operations tăng ước lượng**, có thể là số thập phân do Prometheus ngoại suy biên, không phải sổ ghi giao dịch.

### Thông lượng hoàn tất (operations/giây)

~~~promql
sum by (service, environment, user_group) (
  rate(checkout_request_duration_seconds_count{
    environment="prod"
  }[30m])
)
~~~

### Mean latency (giây/operation) có trọng số đúng

~~~promql
sum by (service, environment, user_group) (
  rate(checkout_request_duration_seconds_sum{
    environment="prod"
  }[30m])
)
/
sum by (service, environment, user_group) (
  rate(checkout_request_duration_seconds_count{
    environment="prod"
  }[30m])
)
~~~

Phải cộng **duration-rate** và **count-rate** theo cùng nhãn **trước khi chia**. Không dùng <code>avg by(user_group)(rate(_sum)/rate(_count))</code> để diễn giải mean của **tất cả operations**, vì mỗi pod lúc ấy có trọng số bằng nhau bất kể lưu lượng.

### p95 latency theo nhóm (classic histogram)

~~~promql
histogram_quantile(
  0.95,
  sum by (service, environment, user_group, le) (
    rate(checkout_request_duration_seconds_bucket{
      environment="prod"
    }[30m])
  )
)
~~~

Giữ nhãn <code>le</code> khi gộp classic buckets. Kết quả p95 là **ước lượng bằng nội suy bucket**, không phải giá trị chính xác từng request và không tương đương “tỷ lệ ≤300 ms” nếu các ranh giới bucket khác nhau.

## 9. Ví dụ tính tay cho từng nhóm người dùng

Giả sử sau khi áp dụng <code>increase</code> nhất quán cho cùng cửa sổ 30 phút, ta có một bộ số liệu minh họa:

| Nhóm | Tổng observations | ≤300 ms | Tổng duration | Mean | Tỷ lệ ≤300 ms |
|---|---:|---:|---:|---:|---:|
| guest | 1.000 | 910 | 160 giây | 160 ms | 91,0% |
| standard | 1.000 | 980 | 120 giây | 120 ms | 98,0% |
| premium | 100 | 99 | 10 giây | 100 ms | 99,0% |
| unknown | 20 | 14 | 5 giây | 250 ms | 70,0% |

Ví dụ nhóm <code>guest</code>:

~~~text
fast_ratio = 910 / 1000 = 0,91 = 91%
mean      = 160 giây / 1000 operations = 0,160 giây = 160 ms
~~~

Với mục tiêu minh họa **≥95% trong 300 ms**, nhóm <code>guest</code> đang không đạt, còn <code>standard</code> và <code>premium</code> đạt. Nhưng nhóm <code>unknown</code> chỉ có 20 observations, số liệu **ít ổn định** và có thể bao gồm lỗi phân loại. Không ra quyết định mạnh hoặc công khai số liệu nhóm nhỏ mà không kiểm soát ngưỡng mẫu và quyền truy cập.

**Cảnh báo diễn giải:** tỷ lệ trên là **tỷ lệ observations**, không phải tỷ lệ người dùng duy nhất; nếu một người gọi API 500 lần, người đó đóng góp 500 observations. Nếu sản phẩm cần SLO “tỷ lệ người dùng duy nhất có trải nghiệm tốt”, cần thiết kế một nguồn đo lường khác có quản trị quyền riêng tư, không thể suy trực tiếp từ histogram requests.

## 10. Mean của từng pod không cho mean đúng của nhóm

Nhóm <code>standard</code> có hai pods:

| Pod | Observations | Tổng duration | Mean pod | Requests ≤300 ms |
|---|---:|---:|---:|---:|
| pod-a | 900 | 90 giây | 100 ms | 882 |
| pod-b | 100 | 30 giây | 300 ms | 98 |

Mean chung:

~~~text
mean_standard = (90 + 30) / (900 + 100)
              = 0,12 giây = 120 ms

Tỷ lệ nhanh  = (882 + 98) / (900 + 100)
              = 980 / 1000 = 98%
~~~

Sai:

~~~text
(100 ms + 300 ms) / 2 = 200 ms            # Mean theo pod, sai mean requests
(98% + 98%) / 2 = 98%                     # Tình cờ bằng ở ví dụ này
~~~

Nếu pod-a có 99% nhanh còn pod-b có 60% nhanh, trung bình tỷ lệ hai pod bằng **79,5%**, trong khi tỷ lệ toàn nhóm là <code>(0,99×900 + 0,60×100)/1000 = 95,1%</code>. Vì vậy ngay cả khi một dataset cho ra số trùng nhau, **không dùng <code>avg</code> của tỷ lệ pod làm tỷ lệ toàn service**.

Quy tắc: gộp **numerator** và **denominator** (theo cùng nhãn) trước, **sau đó mới chia**. Với mean, gộp duration sum và observation count trước.

## 11. “Nhanh” khác “thành công và nhanh”

Một operation trong 20 ms có thể trả lỗi kỹ thuật 500. Nếu dùng tỷ lệ tất cả requests ≤300 ms, operation này **được tính là nhanh**. Điều đó không sai nếu SLI chỉ hỏi về thời gian hoàn tất, nhưng **sai** nếu mục tiêu sản phẩm là “đáp ứng thành công trong ngưỡng”.

Ví dụ instrumentation có nhãn hữu hạn <code>outcome="success|error"</code>:

~~~promql
# SLI A — tỷ lệ NHANH trong tất cả operations, bất kể outcome:
sum by (service, environment, user_group) (
  rate(checkout_request_duration_seconds_bucket{
    environment="prod", le="0.3"
  }[30m])
)
/
sum by (service, environment, user_group) (
  rate(checkout_request_duration_seconds_count{
    environment="prod"
  }[30m])
)
~~~

Nếu hợp đồng SLI là **“thành công và không chậm hơn 300 ms trên mọi eligible attempts”**:

~~~promql
# SLI B — số operations SUCCESS và nhanh / mọi eligible operations.
sum by (service, environment, user_group) (
  rate(checkout_request_duration_seconds_bucket{
    environment="prod", outcome="success", le="0.3"
  }[30m])
)
/
sum by (service, environment, user_group) (
  rate(checkout_request_duration_seconds_count{
    environment="prod"
  }[30m])
)
~~~

Hai biểu thức có **denominator giống nhau**, nên sự khác nhau đúng bằng nhóm requests **nhanh nhưng không thành công**. Điều kiện <code>success</code> cần được định nghĩa theo nghiệp vụ: HTTP 2xx, giao dịch đã commit, gateway approval, hay operation trả bình thường **không tự đồng nghĩa**.

Nếu muốn tỷ lệ **nhanh trong số operations thành công**, cả tử và mẫu phải lọc <code>outcome="success"</code>. Đây là đại lượng thứ ba, có **mẫu số khác**, không thể gọi lẫn với SLI B. Hãy nêu rõ lựa chọn trong tên panel và tài liệu SLO.

**Nguyên tắc:** numerator phải là **tập con của denominator**; không trộn bộ lọc route, outcome hay user_group một cách bất đối xứng và rồi coi tỷ lệ là độ tin cậy của cùng một nhóm.

## 12. Nhóm người dùng không thay thế các nhãn vận hành khác

Tùy yêu cầu, có thể cần tách <code>service</code>, <code>environment</code>, <code>region</code>, <code>route</code> và <code>user_group</code>:

~~~promql
# SLI riêng mỗi nhóm, theo từng region đã được chuẩn hóa.
sum by (service, environment, region, user_group) (
  rate(checkout_request_duration_seconds_bucket{
    environment="prod", le="0.3"
  }[30m])
)
/
sum by (service, environment, region, user_group) (
  rate(checkout_request_duration_seconds_count{
    environment="prod"
  }[30m])
)
~~~

Khi cần nhìn tổng hợp toàn vùng, bỏ <code>region</code> khỏi <code>by</code> ở **cả hai vế**. Nếu đang xem mọi route, tỷ lệ của từng nhóm phụ thuộc cả **traffic mix**: premium có thể chủ yếu gọi endpoint nhẹ, guest gọi endpoint nặng. Chênh lệch toàn nhóm **không tự chứng minh** backend ưu tiên đối xử với nhóm nào.

Để điều tra, so cùng <code>route</code> template, environment, region và khoảng thời gian; đối chiếu tỷ lệ lỗi, traffic, payload class, retry và dependency. Không đưa raw URL path có ID vào label. Có thể dùng template ổn định như <code>route="/checkout"</code> hoặc <code>route="/orders/{id}"</code> nếu instrumentation đã cung cấp.

### <code>by</code> và <code>without</code>

<code>sum by(service,user_group)</code> **chỉ giữ** hai nhãn đó; nó bỏ <code>environment</code> dù selector đã lọc prod. <code>sum without(instance)</code> **chỉ bỏ** nhãn instance nhưng có thể giữ <code>pod</code>, <code>route</code>, <code>status</code>, <code>region</code>, khiến mỗi nhóm vẫn tách thành nhiều series.

Chọn explicit <code>by(service,environment,user_group)</code> khi bạn cần hợp đồng đầu ra ổn định cho Grafana/recording/alerting. Lọc nhãn trong selector, rồi xác định tập nhãn giữ lại một cách có chủ đích.

## 13. Native histogram: tính tỷ lệ bằng <code>histogram_fraction()</code>

Với native histogram Counter tên <code>checkout_request_duration_seconds</code> (không phải các series float <code>_bucket</code>), dạng PromQL phù hợp là:

~~~promql
histogram_fraction(
  0, 0.3,
  sum by (service, environment, user_group) (
    rate(checkout_request_duration_seconds{
      environment="prod"
    }[30m])
  )
)
~~~

Trong đó:

- <code>rate(native_histogram[30m])</code> tính histogram rate, nhận diện reset đặc thù của Counter histogram.
- <code>sum by(...)</code> tổng hợp histogram theo nhóm người dùng và service nếu cấu trúc bucket tương thích; Prometheus có cơ chế hòa giải resolution và có thể cảnh báo khi không tương thích.
- <code>histogram_fraction(0,0.3,...)</code> ước lượng phần observations có duration **từ 0 đến 0,3 giây**. Giả định duration không âm.

**Khác biệt độ chính xác:** native histogram thường không có ranh giới bucket đúng 0,3 giây; <code>histogram_fraction</code> sẽ nội suy và tạo **ước lượng**, độ chính xác phụ thuộc resolution/bucket layout. Với classic histogram có đúng bucket <code>le="0.3"</code>, tỷ lệ theo ranh giới này được tính trực tiếp từ Counter của bucket.

### Mean latency và p95 native histogram theo nhóm

~~~promql
# Mean latency (seconds/operation) cho mỗi nhóm.
sum by (service, environment, user_group) (
  histogram_sum(
    rate(checkout_request_duration_seconds{environment="prod"}[30m])
  )
)
/
sum by (service, environment, user_group) (
  histogram_count(
    rate(checkout_request_duration_seconds{environment="prod"}[30m])
  )
)

# p95 latency từ native histogram rate đã tổng hợp.
histogram_quantile(
  0.95,
  sum by (service, environment, user_group) (
    rate(checkout_request_duration_seconds{environment="prod"}[30m])
  )
)
~~~

Không viết <code>histogram_count(checkout_request_duration_seconds_count)</code> khi nguồn là classic histogram float Counter. <code>histogram_count</code> chỉ xử lý histogram samples, không phải float. Tương tự, không dùng cùng lúc native và classic representation của **cùng observations** để cộng vào numerator hoặc denominator, vì sẽ đếm trùng.

### Tỷ lệ “success và nhanh” với native histogram

Nếu native histograms có nhãn outcome:

~~~promql
(
  histogram_fraction(
    0, 0.3,
    sum by (service, environment, user_group) (
      rate(checkout_request_duration_seconds{
        environment="prod", outcome="success"
      }[30m])
    )
  )
  *
  sum by (service, environment, user_group) (
    histogram_count(
      rate(checkout_request_duration_seconds{
        environment="prod", outcome="success"
      }[30m])
    )
  )
)
/
sum by (service, environment, user_group) (
  histogram_count(
    rate(checkout_request_duration_seconds{environment="prod"}[30m])
  )
)
~~~

Đây là **tỷ lệ nhanh trong nhóm success × tỷ trọng success trong mọi attempts**; phần tử success phải tồn tại và có số observations đủ để tính. Kết quả là **ước lượng**, vì <code>histogram_fraction</code> nội suy. Với native histogram, có thể chọn cách nhân fraction với count-rate success rồi chia count-rate tất cả như ví dụ, hoặc thiết kế recording rules cho các thành phần ấy để tránh lặp phép tính.

## 14. Cấu hình instrumentation Micrometer với nhãn hữu hạn

Một cách triển khai là thêm **Timer nghiệp vụ riêng** nếu checkout operation thật sự khác metric HTTP server duration mặc định. Ví dụ minh họa Java 17+ dùng Spring-managed <code>MeterRegistry</code> và Micrometer:

~~~java
package example.checkout;

import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.stereotype.Component;

import java.time.Duration;
import java.util.EnumMap;
import java.util.Locale;
import java.util.Map;
import java.util.concurrent.Callable;

@Component
public final class CheckoutLatencyMeters {
    public enum UserGroup { GUEST, STANDARD, PREMIUM, UNKNOWN }
    public enum Outcome { SUCCESS, ERROR }

    private final MeterRegistry registry;
    private final Map<UserGroup, Map<Outcome, Timer>> meters =
            new EnumMap<>(UserGroup.class);

    public CheckoutLatencyMeters(MeterRegistry registry) {
        this.registry = registry;
        for (UserGroup group : UserGroup.values()) {
            Map<Outcome, Timer> perOutcome = new EnumMap<>(Outcome.class);
            for (Outcome outcome : Outcome.values()) {
                Timer timer = Timer.builder("checkout.request.duration")
                        .description("Completed checkout operation duration.")
                        .tag("user_group", group.name().toLowerCase(Locale.ROOT))
                        .tag("outcome", outcome.name().toLowerCase(Locale.ROOT))
                        .serviceLevelObjectives(
                                Duration.ofMillis(100),
                                Duration.ofMillis(300),
                                Duration.ofSeconds(1))
                        .minimumExpectedValue(Duration.ofMillis(1))
                        .maximumExpectedValue(Duration.ofSeconds(10))
                        .publishPercentileHistogram()
                        .register(registry);
                perOutcome.put(outcome, timer);
            }
            meters.put(group, perOutcome);
        }
    }

    public <T> T observe(UserGroup group, Callable<T> operation)
            throws Exception {
        UserGroup safeGroup = group == null ? UserGroup.UNKNOWN : group;
        Timer.Sample sample = Timer.start(registry);
        Outcome outcome = Outcome.ERROR;
        try {
            T result = operation.call();
            outcome = Outcome.SUCCESS;
            return result;
        } finally {
            sample.stop(meters.get(safeGroup).get(outcome));
        }
    }
}
~~~

Code đăng ký trước **4 nhóm × 2 outcomes = 8 Timers**, không đăng ký meter theo ID mỗi request. <code>serviceLevelObjectives(Duration.ofMillis(300))</code> cấu hình một bucket tại **300 ms** phù hợp truy vấn classic <code>le="0.3"</code> nếu Prometheus registry thực tế xuất bucket đó. <code>publishPercentileHistogram()</code> hỗ trợ thêm các bucket để tính p95/p99 bằng <code>histogram_quantile</code>; nó có chi phí bộ nhớ/time series, chỉ bật khi cần thiết.

**Giới hạn rõ ràng của ví dụ:**

- <code>Outcome.SUCCESS</code> ở đây chỉ nghĩa là <code>Callable</code> hoàn tất **không throw exception**. Nó **không đồng nghĩa** payment được chấp thuận hoặc HTTP 2xx. Nếu có kết quả nghiệp vụ declined/failed trả về bình thường, phải định nghĩa thêm outcome và chọn đúng nhãn theo contract.
- Timer dừng khi <code>Callable</code> trả về/throw. Nếu nó chỉ trả một <code>Future</code>, kết quả hiện tại đo **thời gian submit**, không đo hoàn tất bất đồng bộ; phải dừng Timer ở completion hook.
- Một Timer đã có count/sum; không cần Counter khác chỉ để đếm cùng attempts.
- Nếu ứng dụng đã instrument HTTP latency với các labels thích hợp, **đừng nhân đôi cùng phép đo** chỉ để có dashboard mới. Cân nhắc thêm tag hữu hạn bằng cơ chế Observation/MeterFilter phù hợp với version của dự án, hoặc định nghĩa Timer cho một bước nghiệp vụ thật sự riêng.
- Mọi mẫu phụ thuộc code chạy thành công và Prometheus scrape; đoạn Java này chỉ là ví dụ học tập, không khẳng định đã chạy kiểm thử trong workspace.

## 15. Đưa nhãn vào metrics mà không gây cardinality bùng nổ

Giả sử có 5 services, 20 pods/service, 4 user groups, 2 outcomes, 8 route templates và 30 bucket boundaries. Chỉ tính classic buckets:

~~~text
5 services × 20 pods × 4 groups × 2 outcomes × 8 routes × 30 buckets
= 192.000 bucket series (ước lượng giới hạn trên theo tích nhãn)
~~~

Chưa kể <code>_sum</code>, <code>_count</code>, region, method, environment và churn khi pod đổi. Thêm <code>user_id</code> có hàng triệu giá trị khiến số series có thể tăng không kiểm soát.

Chỉ thêm chiều khi có **hành động vận hành cụ thể**:

| Chiều | Có nên đưa vào histogram? | Nguyên tắc |
|---|---|---|
| <code>user_group</code> 4 giá trị | Có thể | Chỉ khi hợp đồng dịch vụ cần so sánh trải nghiệm giữa các nhóm |
| <code>outcome</code> 2–4 giá trị | Có | Giúp phân biệt “nhanh” với “success và nhanh” |
| <code>route</code> template | Có điều kiện | Tách luồng có semantics/latency khác; không dùng raw URL |
| <code>region</code> hữu hạn | Có khi cần drill-down | Nên có từ metadata hạ tầng chuẩn |
| <code>instance</code>, <code>pod</code> | Thường do scrape thêm | Gộp ở query khi cần mức service; vẫn có chi phí ingest |
| <code>plan_id</code> tự do, <code>tenant_id</code> | Tránh | Cardinality lớn, có thể lộ hoạt động khách hàng |
| <code>email</code>, <code>user_id</code>, token | **Không** | Định danh/nhạy cảm, rủi ro dữ liệu và cardinality |
| Nhóm suy đoán theo đặc tính nhạy cảm | **Không** theo mặc định | Chỉ xử lý bằng một quy trình được phê duyệt, không tùy tiện instrument |

Theo dõi nhãn <code>unknown</code> để biết tỷ lệ phân loại thiếu:

~~~promql
sum(
  rate(checkout_request_duration_seconds_count{
    environment="prod", user_group="unknown"
  }[30m])
)
/
sum(
  rate(checkout_request_duration_seconds_count{
    environment="prod"
  }[30m])
)
~~~

Nếu tăng đột biến sau deploy, có thể classifier hoặc auth context thay đổi. Không bỏ nhóm <code>unknown</code> khỏi denominator để báo cáo SLO “đẹp” hơn. Việc xử lý unknown trong SLO chính thức phải được định nghĩa nhất quán, có thể báo cáo riêng và không làm mất observations.

## 16. Số observations tối thiểu và rủi ro thống kê

Nhóm premium có 10 operations, 9 nhanh, tỷ lệ 90%. Nhóm guest có 10.000 operations, 9.000 nhanh, cũng tỷ lệ 90%. Hai tỷ lệ **cùng 90%** nhưng độ tin cậy suy diễn không như nhau.

Ngưỡng lưu lượng không làm tỷ lệ chính xác hơn; nó chỉ hạn chế ra kết luận mạnh khi số observations quá ít. Với một panel hoặc alert, có thể yêu cầu tối thiểu 100 observations/30 phút:

~~~promql
(
  sum by (service, environment, user_group) (
    rate(checkout_request_duration_seconds_bucket{
      environment="prod", le="0.3"
    }[30m])
  )
  /
  sum by (service, environment, user_group) (
    rate(checkout_request_duration_seconds_count{
      environment="prod"
    }[30m])
  )
)
and on (service, environment, user_group)
(
  sum by (service, environment, user_group) (
    increase(checkout_request_duration_seconds_count{
      environment="prod"
    }[30m])
  ) >= 100
)
~~~

Toán tử <code>and</code> **lọc các nhóm không đạt ngưỡng mẫu**; nó không biến tỷ lệ thiếu dữ liệu thành 0%. Ngưỡng 100 chỉ là ví dụ. Số observations tính bằng <code>increase</code> còn là **ước lượng từ Counter** (có ngoại suy), không thay một kiểm định thống kê nghiêm ngặt; nếu dashboard phục vụ quyết định chính sách, cần phương pháp khoảng tin cậy/thiết kế mẫu thích hợp ngoài PromQL.

Không “bù” nhóm ít traffic bằng cách kéo window vô hạn mà bỏ qua sự thay đổi của ứng dụng; 24 giờ có thể cho mẫu lớn hơn nhưng che một sự cố đang xảy ra trong 15 phút gần nhất.

## 17. Zero traffic, missing bucket và scrape lỗi không phải SLO 100%

Có ít nhất bốn trạng thái cần tách:

1. **Không có observations mới:** count-rate bằng 0 dù target vẫn UP; tỷ lệ <code>0/0</code> không xác định.
2. **Chưa đủ raw samples:** mới instrument hoặc scrape interval quá dài; <code>rate()</code> có thể không trả series.
3. **Target down/stale:** mất dữ liệu; không thể khẳng định tỷ lệ latency vẫn tốt.
4. **Bucket 300 ms không tồn tại ở một vài pods:** denominator có dữ liệu nhưng numerator thiếu; tỷ lệ bị sai mà query vẫn có thể trả số.

Giám sát riêng:

~~~promql
# Target có mặt nhưng lần scrape gần nhất thất bại.
up{job="checkout"} == 0

# Không có một series up nào của job checkout.
absent(up{job="checkout"})

# Raw histogram count rates để phân biệt zero traffic và query thiếu.
sum by (service, user_group) (
  rate(checkout_request_duration_seconds_count[30m])
)
~~~

<code>absent(up{job="checkout"})</code> phát hiện job **hoàn toàn vắng mặt**, không phát hiện chỉ một pod bị drop trong tập nhiều replicas. Cần expected-target inventory hoặc cơ chế discovery phù hợp nếu muốn phát hiện mất một phần.

**Không dùng <code>clamp_min(denominator, epsilon)</code> và coi kết quả khi không có traffic là tỷ lệ latency hợp lệ.** Clamp có thể hữu ích trong phép alert đã có điều kiện traffic riêng, nhưng không làm dữ liệu missing xuất hiện và có thể che <code>NaN</code>/undefined.

## 18. Lỗi kỹ thuật và latency SLI có thể cùng diễn biến trái chiều

Ví dụ sau một release:

- Nhiều request thành công trước đó chạy 500 ms.
- Release mới khiến một số request bị reject ngay sau 5 ms.
- Tỷ lệ ≤300 ms **tăng** vì có nhiều lỗi trả nhanh.
- Nhưng trải nghiệm người dùng thực tế **xấu hơn** do tỷ lệ thất bại tăng.

Do đó cần dashboard đồng thời:

- Tỷ lệ **nhanh trong tất cả observations**.
- Tỷ lệ **thành công và nhanh trên tất cả eligible attempts**.
- Error rate theo outcome/status.
- Số observations/traffic đủ để lý giải tỷ lệ.
- Mean và p95/p99 latency, nếu phân phối cho phép.

Đừng dùng <code>latency SLI</code> thay cho <code>availability SLI</code>; một dịch vụ trả 500 rất nhanh không trở thành một dịch vụ đáng tin cậy.

## 19. Recording rules: lưu thành phần cộng được trước khi dựng tỷ lệ

Giả sử cùng một công thức được dùng trên hàng chục panels và alerting rules. Có thể record **tốc độ số observations đạt ngưỡng** và **tốc độ tất cả observations**, thay vì chỉ record tỷ lệ đã chia:

~~~yaml
groups:
  - name: checkout-user-group-sli
    interval: 30s
    rules:
      - record: service_user_group:checkout_fast_300ms:rate30m
        expr: |
          sum by (service, environment, user_group) (
            rate(checkout_request_duration_seconds_bucket{
              environment="prod", le="0.3"
            }[30m])
          )

      - record: service_user_group:checkout_observations:rate30m
        expr: |
          sum by (service, environment, user_group) (
            rate(checkout_request_duration_seconds_count{
              environment="prod"
            }[30m])
          )

      - record: service_user_group:checkout_duration:rate30m
        expr: |
          sum by (service, environment, user_group) (
            rate(checkout_request_duration_seconds_sum{
              environment="prod"
            }[30m])
          )
~~~

Đây là **tên recording rules minh họa**; hãy thống nhất naming convention với tổ chức trước khi phát hành. Từ các recording rates:

~~~promql
# Tỷ lệ operations ≤300ms.
service_user_group:checkout_fast_300ms:rate30m
/
service_user_group:checkout_observations:rate30m

# Mean latency (giây) trên đúng cùng cửa sổ 30 phút.
service_user_group:checkout_duration:rate30m
/
service_user_group:checkout_observations:rate30m
~~~

Ưu điểm: tử/mẫu còn **cộng được**, có thể nhóm thêm lên mức service nếu có chủ đích. Nếu chỉ record tỷ lệ mỗi nhóm rồi <code>avg</code> các tỷ lệ, bạn không thể tạo lại tỷ lệ đúng trọng số cho toàn service khi các nhóm khác lưu lượng.

Hạn chế: rule có cửa sổ rate **30 phút cố định**, không thể thay thành rate 5 phút chỉ bằng đổi range selector trên recording series; recording rule tạo **thêm series trong TSDB**; các nhãn đã loại từ <code>by</code> không phục hồi được. Nếu dùng các recording series cho alert theo <code>owner_team</code>, giữ owner metadata có nguồn tin cậy hoặc ghép với catalog phù hợp.

## 20. Alert SLO theo user_group có kiểm soát sample size

Ví dụ giả định mục tiêu ≥95% operations ≤300 ms, cảnh báo khi tỷ lệ **dưới 95%** với ít nhất 100 observations/30 phút, duy trì 10 phút:

~~~yaml
groups:
  - name: checkout-user-experience
    rules:
      - alert: CheckoutGroupLatencySloLow
        expr: |
          (
            service_user_group:checkout_fast_300ms:rate30m{
              environment="prod"
            }
            /
            service_user_group:checkout_observations:rate30m{
              environment="prod"
            }
          ) < 0.95
          and on (service, environment, user_group)
          (
            service_user_group:checkout_observations:rate30m{
              environment="prod"
            } * 1800 >= 100
          )
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "Tỷ lệ checkout ≤300ms thấp ở {{ $labels.service }}"
          description: "Nhóm {{ $labels.user_group }}; kiểm tra traffic, outcomes, region và dependency."
~~~

Lưu ý: <code>rate30m * 1800</code> là **ước lượng số observations trong 30 phút**, vì 30 phút = 1.800 giây; nó không phải phép đếm giao dịch tuyệt đối. Điều kiện sample size tránh một vài requests làm alert dao động.

**Đây là ngưỡng bài tập, không phải rule production dùng ngay.** SLO chính thức có thể dùng error-budget burn rate, các cửa sổ ngắn/dài và điều kiện coverage khác. Phải thiết kế chính sách riêng cho các nhóm ít traffic hoặc không đủ dữ liệu; nếu nhóm không có series, alert tỷ lệ thường **không firing** chứ không tự báo thiếu dữ liệu.

### Alert success+fast

Nếu SLO được xác định là **success và nhanh** thay vì chỉ “nhanh”, hãy tạo recording numerator từ <code>bucket{outcome="success",le="0.3"}</code>, giữ denominator mọi eligible attempts và dùng một tên rule/alert khác. Không âm thầm đổi semantics trong một recording rule đang có dashboard và alert phụ thuộc.

## 21. Grafana: bố trí dashboard để tránh kết luận sai

Một dashboard thực tế nên có các panels nhất quán theo cùng khoảng thời gian:

| Panel | Nội dung | Đơn vị |
|---|---|---|
| 1. Throughput theo nhóm | <code>sum by(user_group)(rate(_count[5m]))</code> | operations/giây |
| 2. Tỷ lệ ≤300ms | <code>rate(_bucket{le="0.3"})/rate(_count)</code> đã aggregate | 0–100% |
| 3. Mean latency | <code>sum(rate(_sum))/sum(rate(_count))</code> | seconds (hiển thị ms) |
| 4. p95 latency | <code>histogram_quantile(0.95, sum by(user_group,le)(rate(_bucket)))</code> | seconds |
| 5. Tỷ lệ error | Count-rate theo outcome lỗi / count-rate tổng | 0–100% |
| 6. Observations trong cửa sổ | <code>sum(increase(_count[window]))</code> | operations |
| 7. unknown taxonomy | Count-rate <code>unknown</code> / count-rate tất cả | 0–100% |

Trong Grafana Prometheus datasource:

~~~promql
# Ví dụ Time series panel, Grafana nội suy $__rate_interval.
sum by (service, user_group) (
  rate(checkout_request_duration_seconds_bucket{
    environment="prod", le="0.3"
  }[$__rate_interval])
)
/
sum by (service, user_group) (
  rate(checkout_request_duration_seconds_count{
    environment="prod"
  }[$__rate_interval])
)
~~~

<code>$__rate_interval</code> là **biến Grafana**, không phải cú pháp PromQL nguyên bản. Khi sử dụng bên ngoài Grafana, thay bằng literal <code>[5m]</code>, <code>[30m]</code> tùy mục tiêu. Với SLO chính thức cần cửa sổ 30 phút, hãy dùng **cửa sổ cố định 30m** hoặc recording rule đã có hợp đồng rõ thay vì để auto window đổi khi zoom dashboard.

Sử dụng legend như <code>{{service}} / {{user_group}}</code>, chỉ khi các nhãn đó **còn trong output** sau <code>by</code>. Nếu muốn alert theo region, tạo panel/drill-down theo region **có nhãn hợp lệ**, không suy từ các series đã gộp vùng.

### Không để time picker thay ngữ nghĩa SLO

Grafana “Last 24h” quyết định <code>start/end</code> của query range, không có nghĩa từng điểm tự động tính trên 24 giờ. Khi dùng <code>[30m]</code>, mỗi điểm trên đường 24 giờ vẫn là tỷ lệ **cửa sổ 30 phút kết thúc tại điểm đó**. Không cộng/avg các phần trăm của những cửa sổ chồng lấp rồi gọi là tỷ lệ request chính xác của cả ngày.

Nếu cần tỷ lệ của **toàn bộ 24 giờ**, dùng count increase của numerator và denominator trên <code>[24h]</code> tại **một evaluation timestamp** ở cuối khoảng đó, hoặc dùng nguồn histogram tương ứng; vẫn cần kiểm tra mất samples và lifecycle.

## 22. Trải nghiệm phân khúc không tự chứng minh nguyên nhân

Nhóm guest chậm hơn premium có thể vì:

- Guest dùng nhiều thao tác xác minh rủi ro, còn premium chủ yếu gọi route nhẹ.
- Guest phân bố ở một region bị ảnh hưởng mạng/dependency.
- Response của guest có payload lớn hoặc bộ nhớ cache khác.
- Một nhóm có retry nhiều lần hoặc tỷ lệ exception khác.
- Cỡ mẫu, thời điểm deploy và lịch sử traffic không tương đương.
- Endpoint được đo chỉ bao trùm thời gian **server**, còn vấn đề người dùng là network/client render.

Vì vậy trước khi kết luận rằng một nhóm “được ưu tiên”:

1. Xác nhận đúng ranh giới đo duration và outcome.
2. So cùng route template, thời điểm, region và môi trường khi có ý nghĩa.
3. Xem số observations và độ rộng cửa sổ; lưu ý nhóm có traffic nhỏ.
4. Kiểm tra error, timeout, dependency, cache, rollouts và label ownership.
5. Sử dụng logs/traces được phép để điều tra request **mà không đưa danh tính vào metrics**.
6. Đánh giá tác động chính sách/riêng tư trước khi chia sẻ hoặc sử dụng chênh lệch để ra quyết định.

**Tỷ lệ theo nhóm là tín hiệu để điều tra, không phải bằng chứng nhân quả** về con người hoặc hành vi của ứng dụng.

## 23. Lab A — Kiểm tra raw metrics và bucket 300 ms

Giả định có Prometheus tại <code>http://localhost:9090</code> và checkout exporter đã được scrape. Nếu hạ tầng dùng URL/port khác, thay cho đúng; không sửa production config chỉ để chạy ví dụ.

### Bước 1: kiểm tra target

~~~bash
curl -fsS 'http://localhost:9090/-/ready'
curl -fsS 'http://localhost:9090/api/v1/targets?state=active'
~~~

Trên **Status → Targets**, kiểm tra target checkout active, <code>Last Error</code> và <code>up{job="checkout"}</code>. Nếu <code>up=1</code> nhưng histogram thiếu, có thể code chưa instrument, chưa có traffic hoặc metric bị filter.

### Bước 2: xem exposition

~~~bash
# Endpoint minh họa; thay URL, auth và network cho đúng môi trường.
curl -fsS 'http://checkout-app:8080/actuator/prometheus' |
  grep 'checkout_request_duration_seconds'
~~~

Kỳ vọng với classic histogram:

~~~text
checkout_request_duration_seconds_bucket{...,user_group="guest",le="0.3"} ...
checkout_request_duration_seconds_bucket{...,user_group="standard",le="0.3"} ...
checkout_request_duration_seconds_bucket{...,user_group="premium",le="0.3"} ...
checkout_request_duration_seconds_count{...,user_group="guest"} ...
checkout_request_duration_seconds_sum{...,user_group="guest"} ...
~~~

Dấu <code>...</code> trong block trên chỉ là **ký hiệu minh họa**, không phải line exposition hợp lệ. Nếu sample có tên <code>http_server_requests_seconds_...</code> thay vì <code>checkout_request_duration_seconds_...</code>, đổi query theo **tên metric thực**; không trộn hai nguồn chỉ vì đều đo duration.

Xác nhận <code>le="0.3"</code> có trên **mọi series góp vào nhóm**; kiểm tra cả nhãn <code>unknown</code>, <code>outcome</code> và environment.

### Bước 3: xác nhận nhãn và loại metric qua PromQL

~~~promql
checkout_request_duration_seconds_count{environment="prod"}

checkout_request_duration_seconds_bucket{
  environment="prod", le="0.3"
}

checkout_request_duration_seconds_sum{environment="prod"}
~~~

Các biểu thức trên dùng để kiểm tra **raw Counter values**, không phải tỷ lệ latency trong một cửa sổ. Nếu raw values không xuất hiện, điều tra instrumentation/scrape trước khi xây SLO.

## 24. Lab B — Tính bằng tay và so với PromQL

Sử dụng bảng dữ liệu mục 9 ở cùng cửa sổ 30 phút. Tự tính:

~~~text
guest:    910 / 1000 = 0,91 = 91%
standard: 980 / 1000 = 0,98 = 98%
premium:   99 / 100  = 0,99 = 99%
unknown:   14 / 20   = 0,70 = 70%
~~~

Thay số vào các phép cộng qua pod ở mục 10. Ví dụ standard: 900 và 100 observations; 882 và 98 observations nhanh. Kết quả đúng là:

~~~text
(882 + 98) / (900 + 100) = 0,98
~~~

### Query Prometheus

~~~promql
# Trước tiên xác nhận observations tăng theo nhóm.
sum by (service, user_group) (
  increase(checkout_request_duration_seconds_count[30m])
)

# Sau đó xác nhận numerator nhanh theo nhóm.
sum by (service, user_group) (
  increase(checkout_request_duration_seconds_bucket{le="0.3"}[30m])
)

# Cuối cùng tính ratio trên cùng phạm vi.
sum by (service, user_group) (
  rate(checkout_request_duration_seconds_bucket{le="0.3"}[30m])
)
/
sum by (service, user_group) (
  rate(checkout_request_duration_seconds_count[30m])
)
~~~

Khi chạy trong môi trường thật, **không kỳ vọng nhận chính xác số ở bảng giả định**. Bảng là dữ liệu để học số học; time-series thực có Counter reset, extrapolation, instance churn, scrape gaps và traffic mix.

### Dùng HTTP instant query cùng mốc

~~~bash
curl -fsS --get 'http://localhost:9090/api/v1/query' --data-urlencode 'query=sum by (service,user_group) (rate(checkout_request_duration_seconds_bucket{environment="prod",le="0.3"}[30m])) / sum by (service,user_group) (rate(checkout_request_duration_seconds_count{environment="prod"}[30m]))'
~~~

API trả <code>data.result[].metric</code> gồm labels và <code>value</code> là tỷ lệ tại một evaluation timestamp. Để so hai query khác nhau mà tránh lệch thời gian, truyền cùng tham số <code>time</code> trong API hoặc dùng một mốc cố định trên UI.

## 25. Lab C — SLO, traffic thấp và lỗi nhanh

Thử ba kịch bản trên dữ liệu staging đã kiểm soát:

| Kịch bản | Count tăng | Bucket ≤300 ms tăng | Tỷ lệ nhanh | Điều cần diễn giải |
|---|---:|---:|---:|---|
| 100 success nhanh | +100 | +100 | 100% | Cả latency và success có thể tốt nếu contract thành công đúng |
| 90 success nhanh, 10 error trả trong 20 ms | +100 | +100 | 100% | **Latency SLI vẫn 100%** nhưng success+fast chỉ 90% |
| 1 operation thành công 600 ms | +1 | +0 | 0% | Mẫu quá nhỏ để kết luận nhóm ổn định vi phạm SLO |

**Bài thực hành:** so công thức SLI A (nhanh) với SLI B (success và nhanh). Với kịch bản thứ hai, hai số phải khác nhau; nếu không, hãy kiểm tra <code>outcome</code> có được record đúng hay không.

### Tác động của window và query step

~~~bash
curl -fsS --get 'http://localhost:9090/api/v1/query_range' --data-urlencode 'query=sum by (user_group) (rate(checkout_request_duration_seconds_bucket{le="0.3"}[30m])) / sum by (user_group) (rate(checkout_request_duration_seconds_count[30m]))' --data-urlencode 'start=2026-12-06T00:00:00Z' --data-urlencode 'end=2026-12-06T01:00:00Z' --data-urlencode 'step=60s'
~~~

Đổi các timestamps sang dải thực sự có data; đoạn trên chỉ minh họa API. Với một giờ và step một phút, query có thể trả 61 evaluation timestamps, trong đó **mỗi điểm là một tỷ lệ của cửa sổ 30 phút trượt**. Đừng lấy trung bình đơn giản 61 tỷ lệ ấy làm SLI chính xác của cả giờ.

## 26. Runbook chẩn đoán khi nhóm người dùng có tỷ lệ xấu

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Nhóm guest thấp bất thường | Hành trình guest nhiều bước hoặc dependency chậm | So route, outcome, region và cùng time window |
| Tỷ lệ tất cả nhóm tăng nhưng 5xx cũng tăng | Lỗi trả rất nhanh làm latency SLI “đẹp” | Tính success+fast và error rate |
| <code>_count</code> có nhưng bucket 0.3 thiếu | Chưa bật SLO bucket ở Micrometer/exporter | Kiểm tra histogram config và raw exposition |
| Ratio khác giữa pods | Workload mix, bucket config, scrape gaps | So raw <code>_bucket</code>/<code>_count</code> mỗi instance |
| Một group biến mất sau deploy | Classifier đổi taxonomy, missing label hoặc filter | Kiểm tra enum mappings, <code>unknown</code> và instrumentation |
| Premium chỉ có 2 requests, tỷ lệ 50% | Mẫu rất nhỏ | Dùng sample-size guard, không suy luận quá mức |
| Ratio <code>NaN</code> | Mẫu số bằng 0 | Hiển thị no observations, không tự chuyển 0% |
| Query rỗng | Series stale/absent, chỉ có một sample, nhãn sai | Kiểm tra target <code>up</code>, raw metrics và time range |
| SLI classic 0.3 thấp bất thường sau rollout | Một số pods thiếu <code>le="0.3"</code> | So bucket inventory theo instance |
| Mean tốt nhưng tỷ lệ ngưỡng thấp | Phân phối có nhóm nhanh và nhiều request sát ngưỡng | So histogram buckets/p95 và request mix |
| Native ratio lệch classic | Interpolation, bucket resolution, migration | So schema, mức ngoại suy và nguồn dữ liệu |
| Metrics query chậm | Cardinality <code>user_group × route × status × le × pod</code> | Giảm labels động, recording rules, đúng window |
| Cảnh báo mất owner/team | <code>sum by</code> bỏ nhãn cần routing | Chuẩn hóa metadata và giữ owner trong output |
| Lộ nhóm nhỏ trên dashboard chung | Phân khúc quá nhỏ/riêng tư | Hạn chế truy cập, gộp nhóm, dùng reporting phù hợp |

### Trình tự kiểm tra nhanh

1. **Contract:** đang đo operation nào, latency ở server hay end-to-end, tất cả attempts hay success?
2. **Metric type:** classic histogram, native histogram hay summary/Gauge?
3. **Input:** count và bucket 0.3 có trên mọi pods cùng labels không?
4. **Scrape:** target UP, đủ raw samples trong window, không bị timeout/stale?
5. **Group:** nhóm finite, không trùng, phần trăm <code>unknown</code> có tăng không?
6. **Numerator/denominator:** cùng route/service/environment/user_group, mẫu số dương, bucket subset hợp lệ?
7. **Aggregation:** rate per-series trước sum, không average pod ratios?
8. **Tương quan:** traffic, errors, p95, cache, dependency, deploy gần nhất?
9. **Tính riêng tư:** nhóm có đủ observations và quyền hiển thị thích hợp?
10. **Hành động:** đã xác định owner và runbook xử lý chất lượng dịch vụ theo nhóm chưa?

## 27. Bài tập tự đánh giá có đáp án

**1.** Classic histogram có <code>_bucket{le="0.3"}</code> tăng 950, <code>_count</code> tăng 1.000 trong cùng window. Tỷ lệ nhanh? **Đáp án:** 950/1000 = 95%.

**2.** Nếu duration 300 ms **đúng bằng** ngưỡng, bucket <code>le="0.3"</code> có tính observation không? **Có**, vì <code>le</code> là less-than-or-equal.

**3.** Có thể tính tỷ lệ ≤300 ms chỉ từ <code>_sum</code>/<code>_count</code> không? **Không**; cần bucket hoặc native histogram có phân phối, vì mean không đủ suy tỷ lệ.

**4.** Nhóm A có 9/10 request nhanh, nhóm B có 900/1000 request nhanh. Tỷ lệ bằng nhau có độ tin cậy suy diễn như nhau không? **Không**; sample sizes khác rất lớn.

**5.** Pod-a 99% nhanh trên 900 requests, pod-b 60% nhanh trên 100 requests. Tỷ lệ chung là 79,5%? **Không**; tỷ lệ có trọng số <code>(891+60)/1000 = 95,1%</code>.

**6.** Vì sao không dùng <code>avg by(user_group)(ratio_per_pod)</code> để tính SLO? **Vì** mỗi pod có lưu lượng khác nhau; phải cộng bucket/count trước rồi chia.

**7.** Một HTTP 500 mất 10 ms. Nó có được tính là “nhanh” không? **Có** nếu SLI chỉ về latency; **không** nếu SLI yêu cầu success và nhanh.

**8.** Một client gửi 500 requests nhanh, người khác gửi 1 request chậm. Histogram theo nhóm cho biết tỷ lệ **người dùng duy nhất** nhanh? **Không**; histogram đo observations, không đếm người duy nhất.

**9.** Nếu classic histogram không có bucket 300 ms nhưng có 250 ms và 500 ms, query <code>le="0.3"</code> có tự nội suy? **Không**; phải cấu hình bucket tại ngưỡng hoặc chọn native histogram cùng cách đánh giá khác.

**10.** Tỷ lệ classic histogram có cần giữ <code>le</code> trong <code>sum by</code> khi selector đã cố định <code>le="0.3"</code>? **Không cần**; có thể bỏ <code>le</code> vì mỗi series chỉ còn bucket 0.3. Với <code>histogram_quantile</code> trên mọi buckets, **phải giữ <code>le</code>**.

**11.** Tỷ lệ 0.99 tương đương 99 ms latency? **Không**; 0.99 là tỷ lệ 99% operations đáp ứng một ngưỡng đã nêu, không phải đơn vị thời gian.

**12.** Lấy p95 của từng pod rồi <code>avg</code> có cho p95 toàn user_group? **Không**; cần aggregate histogram bucket rates theo nhóm rồi gọi <code>histogram_quantile</code>.

**13.** <code>increase(_count[30m])</code> có thể cho 100,5 observations không? **Có**; đây là ước lượng Counter từ samples có ngoại suy.

**14.** Nếu không có request mới, latency SLI là 100%? **Không xác định** khi denominator bằng 0; cần chính sách no traffic/no data riêng.

**15.** <code>histogram_fraction(0,0.3, rate(native[30m]))</code> luôn chính xác tuyệt đối? **Không**; khi 0,3 không là bucket boundary, native histogram phải nội suy.

**16.** Những labels nào nên tránh? **Đáp án:** user ID, email, session ID, raw URL chứa ID, tên khách hàng, nhãn nhạy cảm hoặc không giới hạn.

**17.** Một nhóm biến mất khỏi discovery đồng nghĩa nó không có người dùng? **Không**; có thể mất target/metric hoặc bị thay classifier. Cần kiểm tra scrape và inventory.

**18.** Nhãn <code>user_group</code> có thể thêm bằng target relabeling không? **Không** nếu nó thay đổi theo từng request; relabel target chỉ biết thông tin của target.

**19.** Nếu Grafana hiển thị Last 24h và expression dùng <code>[30m]</code>, mỗi điểm nhìn lại bao lâu? **30 phút**, còn time picker quyết định phạm vi trục ngang.

**20.** Bài toán “độ trễ end-to-end trên thiết bị” có thể kết luận từ server Timer không? **Không**; Timer server không đo network/client rendering trừ khi instrumentation được thiết kế bao trùm chúng.

## 28. Checklist nghiệm thu và tài liệu tham khảo chính thức

| Tiêu chí | Bằng chứng cần có |
|---|---|
| SLI có hợp đồng | Thao tác, ranh giới đo, ngưỡng, window, success, denominator rõ |
| Group taxonomy | Nhóm hữu hạn, loại trừ nhau, có <code>unknown</code> và nguồn tin cậy |
| Dữ liệu cá nhân | Không PII/ID trong label; quyền xem dashboard và ngưỡng nhóm nhỏ được quản trị |
| Định dạng | Xác nhận classic/native histogram hoặc summary, không trộn lẫn |
| Bucket 300 ms | Classic có <code>le="0.3"</code> trên **mọi series liên quan** |
| Count và sum | Mô tả cùng tập eligible observations và đúng đơn vị |
| Query order | <code>rate/increase</code> trước <code>sum</code> để xử lý reset từng pod |
| Ratio | Numerator subset của denominator, cùng tập group labels, traffic >0 |
| Mean | Tổng duration-rate / tổng count-rate, không avg mean pods |
| p95 | Aggregate buckets theo <code>le</code> trước <code>histogram_quantile</code> |
| Missing/low traffic | No data, zero và nhóm nhỏ không bị đổi thành SLO tốt giả |
| Alerts | Ngưỡng/for/traffic guard được duyệt, có scrape alert độc lập |
| Grafana | Unit %, seconds/ms, legend nhãn group đúng; window không bị auto đổi SLO |
| Tính đại diện | So cùng route, region, outcome để kiểm tra traffic mix |
| TSDB | Series count/histogram bucket/cardinality và chi phí recording rules kiểm soát |
| Triển khai | Unit/integration tests, staging readback, rollback khi đổi taxonomy/metric |

Tài liệu chính thức:

- [Prometheus — Histograms and summaries](https://prometheus.io/docs/practices/histograms/): classic <code>le="0.3"</code>, tỷ lệ đáp ứng ngưỡng, Apdex, native <code>histogram_fraction</code> và cảnh báo khi thiếu bucket.
- [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): <code>rate</code>, <code>increase</code>, <code>histogram_fraction</code>, <code>histogram_quantile</code>, <code>histogram_count</code>/<code>histogram_sum</code>.
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): range vector selectors, nhãn, evaluation timestamps và staleness.
- [Prometheus — Aggregation operators](https://prometheus.io/docs/prometheus/latest/querying/operators/#aggregation-operators): <code>sum by</code>, <code>without</code> và vector matching.
- [Prometheus — Metric and label naming](https://prometheus.io/docs/practices/naming/): đơn vị, metric names và giữ cardinality có giới hạn.
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): precompute các thành phần query.
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): <code>for</code>, labels, annotations và hành vi alert.
- [Prometheus — Native histograms](https://prometheus.io/docs/specs/native_histograms/): dữ liệu histogram native, reset và khả năng hòa giải bucket schemas.
- [Micrometer — Histograms and Percentiles](https://docs.micrometer.io/micrometer/reference/concepts/histogram-quantiles.html): percentile histograms, <code>serviceLevelObjectives</code>, kiểm soát bucket và chi phí.
- [Micrometer — Timers](https://docs.micrometer.io/micrometer/reference/concepts/timers.html): timing operations, count/sum và lifecycle của Timer.
- [Grafana — Prometheus query editor](https://grafana.com/docs/grafana/latest/datasources/prometheus/query-editor/): time range, query types và biến <code>$__rate_interval</code>.

**Kết luận:** muốn kiểm tra **độ trễ và tỷ lệ đạt ngưỡng của từng nhóm người dùng**, cần (1) nhóm hữu hạn, phù hợp nghiệp vụ và không định danh cá nhân; (2) histogram đo đúng operation và duration; (3) numerator “operations ≤300 ms” từ classic bucket 300 ms hoặc native <code>histogram_fraction</code>; (4) denominator là mọi eligible observations cùng nhãn/cửa sổ; và (5) tổng hợp các count/rate theo đúng trọng số **trước khi chia**. Phân biệt rõ “nhanh” với “thành công và nhanh”, kiểm soát low traffic/missing buckets và không suy nguyên nhân chỉ từ chênh lệch các nhóm. Khi đó Prometheus, TSDB, Grafana và recording/alerting rules có thể phản ánh khác biệt trải nghiệm đáng tin cậy mà vẫn bảo vệ dữ liệu người dùng.
