# Đọc kết quả, thống kê và lỗi qua trình kiểm tra

## 1. Vì sao cần biết đọc Query Inspector?

Trong module **OBSERVABILITY_VISUALIZATION_GRAFANA**, người học sử dụng Grafana để truy vấn, trực quan hóa **metrics, logs và traces** từ Prometheus, Loki, Tempo hoặc các datasource tương thích. Bên cạnh Explore, panels, variables và transformations, kỹ năng đọc **trình kiểm tra truy vấn** (*Query Inspector*) và **trình kiểm tra panel** (*Panel Inspect*) giúp chuyển từ nhận xét “đồ thị trống/chậm/sai” sang kết luận có bằng chứng: truy vấn nào đã chạy, backend trả gì, mất thời gian ở đâu, và bước nào làm thay đổi kết quả.

Bài học nằm trong chương **Explore và Drilldown**, vì mục đích cuối cùng của việc kiểm tra là **đi sâu từ triệu chứng trên dashboard đến dữ liệu và sự kiện cụ thể**. Một panel lỗi 5xx đột nhiên về 0 có thể là dấu hiệu hệ thống hồi phục, nhưng cũng có thể do biến `service` sai, datasource trả rỗng, dữ liệu mới chưa ingest hoặc transformation đã loại mất series. Trình kiểm tra cung cấp manh mối để phân biệt.

Sau bài này, người học sẽ:

1. Mở được **Query Inspector trong Explore** và **Inspect từ panel** khi giao diện/phiên bản và quyền cho phép.
2. Đọc kết quả theo **field, loại dữ liệu, thời điểm, giá trị, labels, số hàng/series**; phân biệt `0`, `null`, `No data` và lỗi truy vấn.
3. Đọc thông tin về **request/query** và **thống kê thực thi** mà datasource trả về; biết giới hạn của các con số đó.
4. Phân loại lỗi **cú pháp, DNS/network, xác thực, timeout, dữ liệu rỗng và transformation/visualization** để kiểm tra đúng tầng.
5. Dùng dữ liệu từ Prometheus, Loki và Tempo để **drill down** mà không suy luận sai từ log count, trace sampling hay đồ thị tổng hợp.

> **Lưu ý giao diện:** Grafana thay đổi tên, vị trí và số tab giữa các phiên bản, plugin và quyền truy cập. Bài này dùng các tên thường gặp như **Query Inspector**, **Inspect**, **Data**, **Query**, **Stats**, **JSON**. Một tab hoặc số liệu thống kê có thể không xuất hiện trong môi trường cụ thể; hãy dựa vào chức năng và dữ liệu thực được hiển thị.

## 2. Trình kiểm tra nằm ở đâu trong đường đi dữ liệu?

Một panel không đọc trực tiếp từng dòng lưu trong Prometheus/Loki/Tempo. Grafana sử dụng datasource plugin/backend hoặc proxy, nhận kết quả truy vấn, chuẩn hóa thành **data frames**, có thể áp dụng transformations, rồi chọn cách hiển thị.

```mermaid
flowchart LR
    A["Panel hoặc Explore: query + time range + variables"]
    B["Grafana datasource/plugin/backend"]
    C["Prometheus / Loki / Tempo hoặc nguồn khác"]
    D["Data frames và metadata"]
    E["Transformations"]
    F["Visualization: Time series / Table / Logs / Trace"]
    A --> B
    B --> C
    C --> B
    B --> D
    D --> E
    E --> F
    D -.-> G["Query Inspector / Inspect Data"]
    B -.-> H["Thông tin request, lỗi, stats"]
```

Quan sát ở mỗi vị trí trả lời một câu hỏi khác nhau:

| Nơi kiểm tra | Có thể biết gì? | Giới hạn cần nhớ |
| --- | --- | --- |
| **Explore: kết quả và Query Inspector** | Query thử nghiệm, dữ liệu nhận được, lỗi và một số thông tin thực thi | Không mặc nhiên dùng cùng biến, transformations hoặc override như panel đã lưu |
| **Panel menu → Inspect → Data** | Các fields, rows/series, timestamps, labels đã có trong pipeline panel; một số phiên bản cho chọn dữ liệu trước/sau transformations | Trạng thái và lựa chọn cụ thể phụ thuộc phiên bản/visualization |
| **Panel menu → Inspect → Query / JSON** | Cấu hình/query và thông tin request/response khi được hỗ trợ | Không phải mọi plugin công khai toàn bộ raw HTTP hoặc query đã thay biến |
| **Panel menu → Inspect → Stats** | Thông tin thống kê có sẵn về thời gian truy vấn, dữ liệu/frames hoặc quá trình xử lý | Tên trường và cách đo khác nhau; không phải p95 latency của ứng dụng |
| **Developer Tools → Network** | Request thực sự từ **browser tới Grafana** hoặc URL trực tiếp nếu có | Không thấy toàn bộ HTTP request **từ Grafana server đến datasource** |
| **Logs/metrics của Grafana và backend** | Lỗi server, proxy, datasource, timeout, tài nguyên, request ID | Cần quyền quan sát hệ thống và tương quan đúng thời điểm |

**Phân biệt quan trọng:** nếu DevTools thấy request tới `/api/ds/query` trên domain Grafana thì browser đã gửi truy vấn tới **Grafana**, không nhất thiết trực tiếp tới Prometheus. Lỗi kết nối giữa Grafana server và datasource thường cần kiểm tra thêm Grafana backend/network.

## 3. Mở trình kiểm tra trong Explore và từ panel

### 3.1. Trong Explore

1. Mở **Explore**, chọn đúng datasource, ví dụ Prometheus.
2. Đặt time range và chế độ query phù hợp (Range/Instant nếu datasource cung cấp), nhập truy vấn và chạy.
3. Tìm hành động **Query Inspector** hoặc **Inspect query** trong thanh công cụ/khu vực truy vấn theo phiên bản.
4. Xem các phần có sẵn về **request/query, response/data, stats, errors**; ghi lại bằng chứng có ích.
5. Nếu cần đối chiếu, thay đổi **một điều kiện mỗi lần** (time range, label, câu truy vấn, step) và chạy lại.

Explore là môi trường phù hợp để **kiểm chứng giả thuyết**. Thử query tại đây không tự sửa query của dashboard và không có nghĩa mọi transformation trong panel đều đang được áp dụng.

### 3.2. Trong dashboard panel

1. Mở dashboard, ghi lại **time range**, variables (ví dụ `environment=prod`, `service=checkout`) và tên panel.
2. Từ menu panel (thường là `...` cạnh tiêu đề), chọn **Inspect**; tùy bản Grafana có thể thấy các lựa chọn **Data**, **Stats**, **Query**, **JSON**.
3. Ở **Data**, kiểm tra dữ liệu có những fields nào, các series/labels, và giá trị tại mốc nghi vấn. Nếu có tùy chọn xem trước/sau transformations, so sánh chúng.
4. Ở **Query/JSON**, kiểm tra tên datasource, refId (`A`, `B` ...), loại query, time range/interval và nội dung request nếu được hiển thị.
5. Ở **Stats**, xem những số liệu thực sự được cung cấp, ghi chú đơn vị và phạm vi đo; không suy đoán từ một con số không có tên rõ ràng.
6. Nếu kết quả trống hoặc lỗi, mở câu query trong **Explore** (nếu Grafana có chức năng mở trực tiếp thì dùng; nếu không, sao chép có kiểm soát) và kiểm tra dữ liệu gốc.

**Inspect thường chỉ đọc**, nên phù hợp khi bạn muốn chẩn đoán mà không sửa dashboard. Nếu không thấy menu Inspect vì phiên bản hoặc quyền, dùng Explore với cùng query, bộ lọc và time range, đồng thời nhờ người phụ trách cung cấp quyền quan sát phù hợp nếu cần.

### 3.3. Trước khi bắt đầu: ghi ngữ cảnh

Một bảng ghi chú ngắn giúp so sánh các lần thử:

| Trường | Ví dụ minh họa |
| --- | --- |
| Dashboard/panel | `Checkout overview / 5xx rate` |
| Datasource | `Prometheus-prod` |
| Time range | `Last 30 minutes` |
| Variables | `environment=prod`, `service=checkout` |
| Query type | `Range` |
| Trạng thái panel | `No data` hoặc đường giảm về 0 |
| Thời điểm phát hiện | 14:22, theo timezone hiển thị |
| Giả thuyết | Mất series, filter sai hoặc lỗi thật sự giảm |

Không cần chụp toàn bộ màn hình nếu chỉ muốn đối chiếu một thay đổi. Khi ghi ticket, **loại bỏ token, cookie, API key, request payload nhạy cảm, user ID và trace ID** nếu không cần thiết; xem quyền chia sẻ trước khi gửi.

## 4. Đọc kết quả: field, giá trị, thời gian và labels

Grafana thường dùng **data frame** để tổ chức kết quả. Một frame gồm các **fields** có kiểu và metadata, ví dụ time, number, string, labels. Một response có thể chứa **nhiều frames**. Hình dạng trả về khác nhau tùy datasource và chế độ query, nên không nên đoán chỉ từ việc panel trông giống một đường.

### 4.1. Ví dụ dữ liệu Time series

Giả sử kết quả Prometheus cho request rate được trình bày thành hai series trong khoảng 14:20–14:22 (số liệu minh họa):

| time | service | request_rate_per_sec |
| --- | --- | ---: |
| 14:20:00 | checkout | 100 |
| 14:20:00 | catalog | 180 |
| 14:21:00 | checkout | 95 |
| 14:21:00 | catalog | 200 |
| 14:22:00 | checkout | 0 |
| 14:22:00 | catalog | 190 |

Ở dạng dài (*long*), `service` là dimension; sau khi chuẩn hóa, Grafana có thể biểu diễn chúng thành **hai fields với labels** hoặc **hai frames**. Chỉ xem được hai đường chưa đủ để biết dữ liệu trước transformation được tổ chức thế nào.

Hãy kiểm tra:

- **Time field:** là timestamp có kiểu thời gian, đúng timezone và cửa sổ đang xem?
- **Value field:** thực sự là số với đơn vị nào, đã được tính ở backend hay đang được reduce trong panel?
- **Series labels:** `service=checkout` và `service=catalog` có đúng không? Có nhiều label như `instance`, `route` khiến cùng service xuất hiện nhiều đường?
- **Số điểm:** 3 điểm/phút trong ví dụ là lịch lấy mẫu minh họa. Một range query với step 1m không có nghĩa nguồn scrape mỗi 1m.
- **Số 0 cuối:** giá trị 0 có thể hợp lệ khi không có request nhưng còn scrape; phải kiểm tra liệu còn mẫu đủ điều kiện. Không tự xem nó là “dịch vụ khỏe”.

Trong **Inspect → Data**, nếu thấy chỉ một frame nhưng nhiều numeric fields, đó có thể là dữ liệu dạng rộng (*wide*). Nếu thấy một frame cho từng service, đó có thể là **multi-frame**. Cả hai đều vẽ được các series; tính đúng đắn phụ thuộc query và metadata chứ không phụ thuộc sở thích của hình dạng.

### 4.2. Phân biệt ba trạng thái thường bị lẫn

| Biểu hiện | Ý nghĩa dữ liệu | Hướng kiểm tra |
| --- | --- | --- |
| **`0`** | Query thực sự trả số 0 ở một thời điểm | Xem đơn vị, mẫu số, series, cách tính và nguồn sinh 0 |
| **`null`/ô trống** | Có cấu trúc time/field nhưng thiếu giá trị tương ứng | Kiểm tra alignment, scrape gap, join, fill, query bucket |
| **`No data`/không có series** | Không có kết quả để hiển thị với query/time range hiện tại | Kiểm tra nhãn, thời gian, quyền, retention, stale series; chưa đủ để kết luận 0 |
| **Query error** | Truy vấn hoặc luồng truy cập backend thất bại | Đọc error text, HTTP status, datasource và logs phù hợp |
| **`NaN`/`+Inf`** | Phép tính trả giá trị không hữu hạn | Kiểm tra phép chia cho 0, toán tử PromQL và dữ liệu nguồn |

**Ví dụ:** biểu đồ error rate về 0 cùng lúc traffic về 0 có thể xảy ra vì không còn request. Nếu mẫu số bằng 0, tỷ lệ lỗi chưa được xác định; biểu diễn thành 0% do fill hoặc expression có thể che một sự cố. Đọc **hai kết quả cùng khoảng thời gian** trước khi kết luận.

## 5. Đọc Query/Request: thực sự đã gửi truy vấn nào?

Trong Query Inspector hoặc phần **Query/JSON**, bạn có thể thấy các trường thể hiện cấu hình truy vấn, datasource, `refId`, khoảng thời gian, interval/step, query type và đôi khi request/response chi tiết. Tập trường không cố định giữa plugin/phiên bản. Hãy ưu tiên xác định:

| Câu hỏi | Bằng chứng cần tìm |
| --- | --- |
| **Đúng datasource chưa?** | Tên/UID datasource, loại Prometheus/Loki/Tempo, tổ chức/environment |
| **Đúng câu query chưa?** | Biểu thức PromQL/LogQL/TraceQL hoặc SQL có thể nhìn thấy được |
| **Variables đã thay đúng chưa?** | `$service`, `$environment`, `$__interval` và các giá trị được sử dụng, nếu request/query hiển thị |
| **Có đúng time range không?** | `from`/`to` thực tế, time picker, panel override, UTC/timezone |
| **Query là Instant hay Range?** | Loại query và số thời điểm đánh giá backend trả về |
| **Step/window có phù hợp?** | Step/range interval, cửa sổ `rate(...[5m])`, max data points |
| **Backend trả dữ liệu hay lỗi?** | Response/data frames, status/error code và thông báo có sẵn |

Ví dụ PromQL cho checkout (giả định exporter có metric/labels này):

```promql
sum(
  rate(http_requests_total{
    service="checkout",
    environment="prod"
  }[$__rate_interval])
)
```

Nếu panel được cấu hình với `$service` thay cho `checkout`, hãy xác minh nó đang thay thành **đúng tên service**, không phải giá trị `All` chưa được xử lý phù hợp. Với variable multi-select, selector `service="$service"` có thể không phù hợp nếu biến trả nhiều giá trị; mẫu `service=~"$service"` thường được dùng khi có regex interpolation, nhưng phải kiểm tra truy vấn cuối cùng và cardinality.

**Cửa sổ tính toán khác time range:** `rate(...[5m])` có nghĩa một điểm sử dụng mẫu trong cửa sổ 5 phút, còn dashboard `Last 30 minutes` yêu cầu nhiều điểm trong 30 phút. `$__rate_interval` là biến hỗ trợ chọn cửa sổ rate trong Grafana/Prometheus, **không phải** refresh của dashboard.

Đừng mặc định Inspect luôn hiển thị bản HTTP request nguyên thủy đã được gửi tới Prometheus. Datasource plugin có thể chỉ lộ cấu hình hoặc query ở mức Grafana. Khi cần xác nhận trên dây, dùng thông tin từ logs/metrics của Grafana proxy và backend theo quyền vận hành.

## 6. Đọc Stats: tốc độ query hay độ trễ ứng dụng?

**Thống kê ở trình kiểm tra** giúp nhận biết truy vấn trả nhiều dữ liệu, mất thời gian hoặc gặp vấn đề xử lý. Những trường có thể gặp tùy datasource/phiên bản bao gồm thời gian query/request, số frame/series/rows, thống kê response hoặc dữ liệu trả về, nhưng **không có bảo đảm mọi trường đều xuất hiện**.

Ví dụ hai quan sát minh họa:

| Lần query | Time range | Series | Thời gian truy vấn quan sát được |
| --- | --- | ---: | ---: |
| A | Last 15 minutes | 12 | 180 ms |
| B | Last 24 hours | 8.500 | 6,4 s |

Lần B dài hơn có thể vì phạm vi rộng, số series nhiều, query/caching khác, server tải cao hoặc mạng chậm. **Chỉ hai số không đủ xác định nguyên nhân**. Cần nhìn cùng query, cùng datasource, step và các yếu tố khác rồi mới so sánh.

Đặc biệt tránh nhầm các độ trễ:

- **Query/request duration:** thời gian Grafana hoặc plugin mất để có kết quả, theo phạm vi phép đo được ghi ở Stats.
- **Application latency p95:** thời gian phản hồi của ứng dụng đang được giám sát, tính từ metrics/traces thực tế.
- **Ingestion lag:** dữ liệu có thể truy vấn được sau khi sự kiện xảy ra bao lâu.
- **Browser render time:** thời gian trình duyệt xử lý frames, transformations và vẽ visualization.

Một panel p95 checkout đang hiển thị **1,4 giây** nhưng Query Inspector thống kê request **200 ms** không mâu thuẫn: ứng dụng phản hồi chậm, còn Prometheus trả câu query đủ nhanh. Ngược lại, Query Inspector báo 8 giây không chứng minh checkout đang chậm 8 giây.

### 6.1. Gợi ý tìm nguồn chậm

1. So sánh cùng query trong **Explore** với time range ngắn và dài; kiểm tra số series/rows và step.
2. Kiểm tra query có lọc `service`, `route`, `environment` đúng không. Một selector quá rộng có thể làm cardinality tăng.
3. Xác nhận transformations hoặc join trong panel có làm trình duyệt xử lý khối dữ liệu lớn không.
4. Đối chiếu logs/metrics ở Grafana server, reverse proxy và datasource nếu có quyền; kiểm tra queue, timeout, cache và giới hạn backend.
5. Chỉ tối ưu sau khi đã biết query có ý nghĩa đúng. Rút ngắn time range hoặc thêm lọc ngẫu nhiên chỉ để “nhanh hơn” có thể loại mất dữ liệu sự cố.

**Chú ý:** thời gian trong Stats thay đổi theo tải, cache và điều kiện mạng. Không lấy một lần chạy để làm số đo SLA hoặc kết luận hiệu năng cho toàn bộ hệ thống.

## 7. Đọc lỗi: phân biệt lỗi truy vấn và không có dữ liệu

Một panel trống có thể tương ứng với **query thành công nhưng không có series**, hoặc **query không thực thi được**. Hai trường hợp yêu cầu hành động khác nhau.

| Dấu hiệu trong Inspector / thông báo | Loại vấn đề khả dĩ | Hành động kiểm tra |
| --- | --- | --- |
| Query thành công, `frames=[]` hoặc 0 rows/series | Filter/label/time range không khớp; không có sự kiện; retention/staleness | Thử query tối giản, tăng time range, kiểm tra target/labels/tenant |
| `parse error`, `bad_data`, `syntax error` | PromQL/LogQL/SQL không hợp lệ | Xem vị trí/cú pháp lỗi; thử query nhỏ và thêm điều kiện lần lượt |
| `401 Unauthorized` | Không có/không hợp lệ thông tin xác thực | Kiểm tra datasource credentials, token và thời hạn |
| `403 Forbidden` | Thiếu quyền đọc dữ liệu hoặc policy từ chối | Kiểm tra RBAC/tenant/datasource permissions và gateway |
| `connection refused`, `no such host` | URL/port/DNS không truy cập được từ thành phần gửi request | Kiểm tra mạng **từ Grafana backend** nếu query đi qua proxy |
| `timeout`, `context deadline exceeded` | Query quá nặng, backend quá chậm, network/proxy timeout | Giảm phạm vi thử, đo stats, kiểm tra backend và timeout |
| `502/503/504` | Proxy hoặc upstream lỗi/không sẵn sàng/timeout | Đối chiếu reverse proxy và datasource logs/health |
| `x509` / lỗi chứng chỉ | Grafana backend hoặc browser không tin chứng chỉ phía đích | Xác định bên gửi request và cấu hình CA/hostname phù hợp |
| Có frames, nhưng panel vẫn `No data` | Transformation/filter/field mapping, visualization hoặc unit không phù hợp | So sánh dữ liệu trước/sau transformations, kiểm tra field type |
| Có dữ liệu nhưng giá trị toàn `0`/`null` | Query/math/fill/định nghĩa metric có thể sai | Đối chiếu mẫu gốc, mẫu số, labels, số lượng mẫu, alignment |

Không phải mọi plugin trả cùng HTTP code hoặc error text. Thông báo hiển thị có thể do Grafana proxy hoặc datasource bọc lại; **phân loại dựa trên bằng chứng đang có**, không chỉ tìm đúng một chuỗi lỗi.

### 7.1. Vì sao “No data” không đồng nghĩa với hệ thống khỏe?

Giả sử query:

```promql
sum(rate(http_requests_total{
  service="checkout", status=~"5.."
}[$__rate_interval]))
```

Không có series 5xx có thể là **không phát sinh lỗi**, nhưng cũng có thể exporter không phát series cho status này, label `status` có tên khác, scrape lỗi, service bị filter sai hoặc backend không có mẫu. Hãy truy vấn **tổng request** cùng phạm vi:

```promql
sum(rate(http_requests_total{
  service="checkout"
}[$__rate_interval]))
```

Nếu tổng request cũng biến mất, không thể suy “0% lỗi” từ query đầu. Nếu có traffic rõ ràng và không có 5xx, cần hiểu cách exporter xuất counter và các trạng thái được tính; khi ấy mới có cơ sở diễn giải không có 5xx trong phạm vi quan sát.

## 8. Thực hành đọc Inspector với Prometheus

### 8.1. Query tối giản để kiểm tra datasource

Trong **Explore**, chọn datasource Prometheus đang được phép dùng, chọn `Last 15 minutes` và thử:

```promql
up
```

`up` bằng `1` ở thời điểm scrape thành công, `0` khi scrape thất bại (đối với series target tồn tại). Đây là tín hiệu **scrape**, không phải cam kết sức khỏe ứng dụng. Nếu datasource không có series `up` mà vẫn truy vấn được Prometheus API, dùng dữ liệu thử nghiệm:

```promql
vector(1)
```

`vector(1)` trả một vector tức thời có giá trị 1 tại thời điểm đánh giá. Với **Range query**, Grafana đánh giá nhiều lần và có thể vẽ thành đường nằm ngang; nó **không đo trạng thái bất kỳ dịch vụ nào**.

Mở **Query Inspector**, ghi lại datasource, query type, time range và các thông tin Stats có sẵn. Xem dữ liệu trả về: có time field không, có label `job`/`instance` không, bao nhiêu series, và có điểm cuối cùng vào lúc nào.

### 8.2. Thử chủ động tạo “không có dữ liệu”

Đổi query thành một selector label không tồn tại trong hệ thống thực hành, chẳng hạn:

```promql
up{job="__job_does_not_exist__"}
```

Một query hợp lệ có thể trả **kết quả rỗng** mà không phát sinh lỗi parser. Trong Inspector, quan sát sự khác nhau giữa **request thành công nhưng không có series** và một request thất bại. Nếu hệ thống thật có job trùng chuỗi thử này (rất ít khả năng), chọn giá trị khác để đảm bảo không khớp.

### 8.3. Thử lỗi cú pháp có kiểm soát

Trong **Explore**, nhập biểu thức cố ý chưa đóng ngoặc:

```promql
sum(rate(
```

Chạy query để quan sát thông báo parse error; ghi lại **nơi lỗi được báo** và xem Inspector có thêm error/status hay không. Sau đó **khôi phục query hợp lệ**, tránh để lại biểu thức sai trong dashboard. Đây là bài tập chẩn đoán trên môi trường thực hành, không cần thay đổi datasource hoặc hạ tầng.

### 8.4. Từ query thành panel

Khi query đã được kiểm chứng ở Explore, dùng nó trong một panel **Time series** nếu có quyền sửa dashboard thực hành. Đặt tên và unit đúng, mở **Inspect → Data** để so sánh với kết quả Explore. Nếu kết quả khác, kiểm tra panel override time range, query options, variables, transformations và cách hiển thị, không cho rằng datasource tự thay đổi.

## 9. Đọc dữ liệu và lỗi với Loki

Loki có thể trả **log streams** (timestamp, dòng log, labels) hoặc **metric time series** tổng hợp theo LogQL. Chọn loại query phù hợp trước khi kiểm tra kết quả.

Ví dụ tìm logs timeout của checkout nếu stream có label `service_name`:

```logql
{service_name="checkout"} |= "timeout"
```

Trong Explore/Inspect, xem:

- Stream labels có đúng `service_name="checkout"` không? Nếu môi trường dùng `app`, `service` hoặc tenant khác, query có thể thành công nhưng rỗng.
- Thời gian của từng dòng log, timezone, độ trễ ingest/retention. Một dòng đến muộn có thể chưa xuất hiện trong lần query đầu.
- Nội dung log thật sự chứa `timeout`; `|=` là lọc chuỗi, không phải một định nghĩa tổng quát cho mọi request lỗi.
- Số dòng trong kết quả có thể chịu giới hạn `line limit`/query window; không lấy số dòng đang hiển thị làm tổng số sự kiện toàn hệ thống.

Muốn xem **tốc độ log lines có từ “timeout”**, dùng LogQL metric query:

```logql
sum by (service_name) (
  rate({service_name="checkout"} |= "timeout" [5m])
)
```

Query này có thể trả **một numeric time series** theo service, đơn vị **log lines/giây**. Không đổi tên thành **failed requests/giây** khi chưa có quy tắc ánh xạ đúng: một request có thể tạo nhiều log, retry tạo log lặp hoặc có lỗi không được log.

Nếu Loki báo parse error khi thêm pipeline `| json` hoặc field filter, kiểm tra log format và trường có thực sự được parse. Nếu query chạy nhưng không có log, hãy kiểm tra selector, tenant và time range trước khi mở rộng tìm kiếm.

## 10. Đọc kết quả với Tempo và trace drilldown

Tempo chứa **traces và spans**, có quan hệ cha–con, attributes, thời điểm bắt đầu/kết thúc và duration. Dữ liệu trả về có thể là **danh sách trace phù hợp** hoặc chi tiết một trace, tùy truy vấn và chức năng datasource. Ví dụ TraceQL minh họa khi đã instrument service:

```traceql
{ resource.service.name = "checkout" }
```

Nếu hỗ trợ tìm kiếm, trong Explore bạn có thể thấy trace ID, service, thời điểm và duration, rồi mở trace để xem **span nào chiếm thời gian**. Để điều tra p95 checkout tăng, nên dùng metric/time series làm điểm bắt đầu và tìm trace tương ứng ở thời gian bất thường.

**Đọc Inspector đúng giới hạn:** không phải mọi truy vấn Tempo có “time series” numeric hay mọi bản Grafana đều hiển thị cùng Query/Stats tabs cho trace search. Dữ liệu trace thường cần **Trace view**, không chỉ một bảng time/value. Một trace không xuất hiện có thể do sampling, retention, ingest/search delay, tenant/permission hoặc filter quá hẹp; **không tìm thấy trace không chứng minh request không tồn tại**.

Nếu log có `trace_id` và hệ thống đã cấu hình derived fields/data links, có thể mở Tempo từ dòng log đó. Khi nhấp liên kết, kiểm tra trace ID, quyền datasource, time range và xem nó thật sự trỏ tới cùng request hay không. Nên bảo toàn ngữ cảnh `service`, `environment` và thời điểm khi drill down.

## 11. Phân biệt vấn đề truy vấn với vấn đề transformation/visualization

Một lỗi dễ gây hiểu nhầm: **Explore trả dữ liệu nhưng panel vẫn trống hoặc khác số**. Hãy tách ba bước:

1. **Query raw:** datasource trả những frames/series/fields nào?
2. **Transformations:** bộ lọc, join, reduce, organize fields, labels to fields, chuẩn hóa time series đã thay đổi gì?
3. **Visualization:** panel đang chọn Time series, Table, Stat, Logs hoặc cách hiển thị khác; field và unit có đúng loại không?

Ví dụ, query Prometheus trả hai series `service=checkout` và `service=catalog`, mỗi series có 20 điểm. Một transformation **Reduce → Last** có thể biến hai series thành hai giá trị tĩnh. Nếu sau đó panel **Time series** không còn đường lịch sử, datasource vẫn có thể hoạt động tốt; **trục thời gian đã bị reduce** ở lớp panel.

Một ví dụ khác: join hai series theo timestamp không trùng khiến nhiều ô `null`; nếu dùng fill zero, đồ thị lỗi giảm về 0 dù không có mẫu thực. Trong Inspect Data, so sánh **trước/sau transformations** nếu phiên bản hỗ trợ; nếu không, tạm vô hiệu hóa transformation trên bản thực hành hoặc thử query gốc trong Explore.

| Kết quả gốc | Sau xử lý | Diễn giải cần kiểm chứng |
| --- | --- | --- |
| 2 series × 20 điểm | 2 số cuối | Reduce/Stat có thể chỉ còn snapshot |
| 2 series có timestamp lệch | Wide table nhiều `null` | Alignment/Join; không tự điền zero |
| 20 routes, 5xx% đúng | Còn 1 route | Filter/limit/top N ở query hoặc transformation |
| 10.000 rows log | Table chỉ vài trăm hàng | Giới hạn datasource/UI, pagination hoặc filter |
| Query có field `duration_seconds` | Panel hiển thị `ms` nhưng số không đổi | Unit/scale chưa được cấu hình đúng theo dữ liệu gốc |

Transformations **không tự sửa** lỗi kết nối DNS, 401/403, syntax error hoặc việc backend chưa ingest dữ liệu. Cần xử lý lỗi ở tầng phát sinh rồi mới chuẩn hóa đầu ra.

## 12. Từ Inspector đến drilldown: điều tra một sự cố checkout

Giả sử lúc **14:20** dashboard thông báo tỷ lệ lỗi checkout tăng; p95 response latency cũng tăng. Quy trình có thể đi theo luồng:

```mermaid
flowchart TD
    A["Dashboard: tỷ lệ lỗi/p95 tăng"]
    B["Inspect panel: data, query, stats, lỗi"]
    C{"Query hợp lệ và có dữ liệu phù hợp?"}
    D["Sửa filter/time range/datasource/transformations"]
    E["Explore Prometheus: tách route, status, traffic"]
    F["Explore Loki: lọc logs lỗi trong cùng khoảng thời gian"]
    G["Tempo: mở trace của request bị ảnh hưởng"]
    H["Đối chiếu span, dependency, deploy và xác minh giả thuyết"]
    A --> B
    B --> C
    C -->|Không| D
    D --> B
    C -->|Có| E
    E --> F
    F --> G
    G --> H
```

Một điều tra có căn cứ sẽ làm theo các bước:

1. **Xác minh triệu chứng từ metrics:** Inspect panel cho thấy có số liệu, query type Range và time range đúng. Đối chiếu **RPS** cùng **5xx rate**, tránh hiểu 0 traffic là 0 lỗi. Xem route/status nào bị ảnh hưởng thay vì chỉ nhìn tổng cả service.
2. **Chọn khoảng có sự cố:** thu hẹp time range quanh 14:20, giữ timezone và nhãn `environment=prod`. Ghi chú lúc deploy hoặc thay đổi traffic nếu có.
3. **Thử trong Explore:** dùng truy vấn gốc, sau đó thay đổi **một chiều phân tách** mỗi lần (ví dụ `by (route)` hoặc `by (instance)`). Đối chiếu số series và chi phí query trong Inspector.
4. **Xem logs Loki:** lọc đúng service, thời gian, thông điệp liên quan timeout hoặc 5xx. Xác nhận log nào thực sự gắn với request bị ảnh hưởng, không suy tỷ lệ lỗi từ số dòng.
5. **Mở trace Tempo:** nếu có trace ID/exemplar/liên kết, xem spans của request chậm để tìm dependency đang chờ. Không kết luận vắng trace là vắng lỗi.
6. **Xác minh nguyên nhân:** đối chiếu metrics, logs và traces với sự kiện deploy, pool kết nối hoặc queue. Sau can thiệp, kiểm tra **cả tỷ lệ lỗi, p95, traffic và độ trễ ingest** để biết hệ thống đã phục hồi hay chưa.

Ở mỗi lần thay đổi query, Inspector giúp ghi lại **bằng chứng mới**. Mục tiêu không phải “làm mọi panel hiện xanh”, mà là xác định điều gì thật sự xảy ra.

## 13. Case study: panel “No data” dù Explore vẫn có series

Một dashboard có biến `$environment` và `$service`. Panel tên **Checkout errors/s** hiển thị `No data` trong 20 phút. Người vận hành mở Explore và chạy query không có filter `environment`, thấy dữ liệu. Hai kết quả đó **không mâu thuẫn**: chúng có thể đang chạy hai bộ lọc khác nhau.

Một quy trình so sánh:

| Bằng chứng | Panel | Explore thử nghiệm |
| --- | --- | --- |
| Datasource | `Prometheus-prod` | Phải kiểm tra có cùng datasource không |
| Time range | `Last 20 minutes`, có thể có override | Có thể đang là `Last 1 hour` |
| Filter | `environment="$environment"` | Không có environment filter |
| Variable đã chọn | Có thể chọn `staging` hoặc value không tồn tại | Không dùng variable |
| Query type | Range | Có thể Instant |
| Transformations | Có thể filter field/Reduce | Explore thường không có cùng pipeline transformations |

Đầu tiên, **Inspect → Query/JSON** để xác định query và giá trị biến thực tế nếu được hiển thị; sau đó chạy **cùng query và cùng thời gian** trong Explore. Nếu `environment` đang là `staging` trong khi chỉ có `prod`, kết quả rỗng là điều dự đoán được. Thay biến sang giá trị thực **trong bản thực hành/đúng quyền**, xác nhận series xuất hiện, rồi xem transformation có làm nó biến mất tiếp không.

Một biến thể: trong Query Inspector số frame/series đã có, nhưng **Inspect → Data sau transformation** rỗng do Filter data by values. Khi ấy sửa DNS hoặc token datasource không giải quyết được lỗi. Phải sửa điều kiện filter/field mapping trong panel.

**Kết luận có bằng chứng:** “Query A với label/environment và time range X trả 0 series; Query B trong Explore với filter khác trả N series; khi thống nhất filter, hai kết quả khớp.” Đây là một báo cáo có thể kiểm chứng, khác với “Grafana thỉnh thoảng lỗi”.

## 14. Thực hành có hướng dẫn: đọc kết quả, stats và lỗi

Bài thực hành không cần quyền sửa hạ tầng. Có thể dùng **Explore** và dashboard thực hành có sẵn; chỉ sửa panel nếu được cấp quyền. Trường hợp không có Prometheus, dùng datasource thích hợp nhưng phải thay ví dụ cú pháp và cách giải thích.

### Bước 1. Chạy truy vấn đúng

Mở Explore với datasource Prometheus, thử `up` hoặc `vector(1)`. Chọn `Last 15 minutes` và Query type Range. Mở Query Inspector, ghi lại những gì môi trường hiển thị về datasource, query, time range, fields/series và thống kê.

### Bước 2. Thử một query không có kết quả

Chạy `up{job="__job_does_not_exist__"}`, ghi nhận response có lỗi parser hay chỉ rỗng. Chuyển sang một label `job` có thật nếu biết, so sánh số series và labels. Nêu vì sao “rỗng” chưa đủ để kết luận có lỗi mạng.

### Bước 3. Thử lỗi cú pháp

Chạy `sum(rate(` trong Explore và quan sát error. Ghi lại thông báo và nơi hiển thị. Khôi phục query ban đầu. Không sửa dashboard sản xuất chỉ để thử lỗi này.

### Bước 4. So sánh query ngắn và dài

Với query hợp lệ, giữ nguyên biểu thức và datasource, lần lượt chọn `Last 15 minutes` rồi `Last 24 hours`. Xem Stats thực có, số mẫu/series, thời gian thực thi và step. Đưa ra giả thuyết về sự chênh lệch mà **không** kết luận nguyên nhân khi chưa có thêm bằng chứng.

### Bước 5. So sánh panel và Explore

Trên một dashboard thực hành, chọn một panel có dữ liệu. Mở Inspect → Data; sau đó vào Explore với cùng query, time range, labels. Nếu hai kết quả khác nhau, kiểm tra transformations, variables, panel time override và query type. Ghi lại **tối thiểu một thay đổi** làm kết quả hội tụ.

### Bước 6. Drill down theo tín hiệu

Nếu có Loki, chạy một LogQL phù hợp với **labels thực tế** và kiểm tra timestamps, dòng log, số dòng được trả. Nếu có Tempo và trace được instrument, mở một trace qua liên kết/trace ID đã được cấp; xác nhận spans và dependency tương ứng. Không cần tự tạo dữ liệu hoặc secrets chỉ để hoàn thành bài này.

### Bước 7. Ghi kết quả chẩn đoán

Viết báo cáo ngắn với cấu trúc:

| Mục | Nội dung mẫu |
| --- | --- |
| **Triệu chứng** | Panel `Checkout errors/s` hiển thị `No data` |
| **Ngữ cảnh** | Datasource, dashboard, time range, variables, query type |
| **Inspector** | Query nào được xem, số series/fields, có lỗi hay không, Stats nào có sẵn |
| **Đối chiếu** | Kết quả query tương đương trong Explore, trước/sau transformations |
| **Giả thuyết** | Filter sai hoặc thiếu samples trong khoảng |
| **Bước xác minh** | Thay `environment` thành giá trị đúng, kiểm tra `up` và traffic |
| **Kết quả** | Series trở lại/không; điều còn chưa biết và bước điều tra tiếp |

Một báo cáo chẩn đoán tốt nêu **quan sát → giả thuyết → phép kiểm chứng → kết quả**, không chỉ chụp ảnh lỗi.

## 15. Các sai lầm thường gặp

| Sai lầm | Hệ quả | Cách tránh |
| --- | --- | --- |
| Xem `No data` là `0` | Có thể che mất scrape gap hoặc pipeline ingest bị gián đoạn | Kiểm tra response frames, query status và mẫu nguồn |
| Chỉ đổi màu/loại biểu đồ khi query lỗi | Vẫn không có dữ liệu đúng | Kiểm tra Query Inspector và query trong Explore trước |
| Coi request time trong Stats là p95 của ứng dụng | Chẩn đoán sai tầng chậm | Phân biệt query duration với metric đo latency ứng dụng |
| So sánh Explore và panel khác time range/variables | Kết luận Grafana “không nhất quán” | Thống nhất datasource, query, time range, step, labels |
| Tin rằng DevTools thấy `/api/ds/query` là browser gọi Prometheus trực tiếp | Kiểm tra DNS/CORS ở sai máy | Hiểu browser → Grafana → datasource |
| Chỉ xem một số trung bình, bỏ qua labels và số series | Che lỗi tập trung một route/pod | Inspect frames/labels và group đúng ý nghĩa |
| Quên transformations của panel | Không thấy vì sao series bị reduce/loại | So sánh trước/sau transformations hoặc thử raw query |
| Dùng số log lines làm số failed requests | Đếm trùng hoặc bỏ sót lỗi | Xác định đơn vị log lines và tương quan với metrics/trace |
| Không thấy trace trong Tempo rồi kết luận request không xảy ra | Bỏ qua sampling, retention hoặc search lag | Kiểm tra phạm vi, trace ID và cơ chế ingest |
| Sao chép nguyên request/response có chứa credentials | Lộ thông tin nhạy cảm | Chỉ chia sẻ bằng chứng cần thiết, che token/cookie/ID |
| Dùng một lượt Stats để kết luận hiệu năng backend | Bị ảnh hưởng bởi cache/tải/thời gian | Lặp lại phép đo có kiểm soát và đối chiếu metrics backend |

## 16. Checklist và câu hỏi tự kiểm tra

Trước khi kết luận một panel đúng hoặc sai, hãy kiểm tra:

- [ ] Tôi biết đang xem **Explore Query Inspector** hay **Panel Inspect**, và câu query có thực sự giống nhau?
- [ ] Tôi đã ghi đúng **datasource, time range, variables, query type, step/rate window**?
- [ ] Tôi phân biệt được **dữ liệu rỗng, giá trị 0, null, NaN và lỗi thực thi**?
- [ ] Tôi đã đọc **fields, kiểu dữ liệu, timestamps, labels, số frame/series/rows**?
- [ ] Tôi hiểu **Stats đo phạm vi nào**, và không gọi query duration là application latency?
- [ ] Tôi đã so sánh dữ liệu trước/sau **transformations** khi panel khác Explore?
- [ ] Tôi có thể xác định bước tiếp theo ở **Prometheus, Loki, Tempo** bằng khoảng thời gian và liên kết phù hợp?
- [ ] Tôi đã tránh đưa **credentials hoặc dữ liệu nhạy cảm** vào báo cáo điều tra?

**Câu hỏi 1:** PromQL `up{job="nonexistent"}` trả không có series nhưng không báo parse error. Có thể khẳng định Prometheus hoặc Grafana bị lỗi mạng không? Bạn sẽ kiểm tra thêm gì?

**Câu hỏi 2:** Panel p95 checkout hiển thị 900 ms; Query Inspector báo thời gian request 60 ms. Hai con số này đang đo những quá trình nào?

**Câu hỏi 3:** Explore trả về 50 điểm của một series nhưng panel chỉ còn giá trị cuối cùng. Những bước nào giúp bạn tìm ra có transformation **Reduce** hoặc visualization **Stat** gây ra sự khác biệt?

**Câu hỏi 4:** Loki tìm được 120 dòng chứa `timeout` nhưng metric lỗi HTTP chỉ đếm 30 request lỗi. Vì sao không thể nói một trong hai datasource nhất định sai chỉ dựa trên số đếm đó?

**Câu hỏi 5:** Tempo không tìm thấy trace của request bị báo lỗi. Hãy nêu ít nhất ba nguyên nhân cần kiểm tra trước khi kết luận trace bị mất.

**Ghi nhớ:** trình kiểm tra giúp đặt câu hỏi **“Grafana đã yêu cầu gì, nhận được gì, mất bao lâu, báo lỗi ở đâu và thay đổi nào xảy ra sau query?”**. Khi câu trả lời được đối chiếu giữa panel, Explore, metrics, logs và traces, drilldown mới trở thành một quy trình điều tra có bằng chứng.

