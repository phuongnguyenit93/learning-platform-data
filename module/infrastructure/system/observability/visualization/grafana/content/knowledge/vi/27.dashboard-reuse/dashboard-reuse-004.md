# Dùng library panel khi phù hợp và kiểm tra phạm vi hỗ trợ

## 1. Tình huống: một chỉ số, nhiều dashboard, nhiều bản sao lệch nhau

Đội vận hành một nền tảng thương mại điện tử có ba dashboard Grafana:

- **Checkout Overview**: người trực theo dõi tỷ lệ lỗi HTTP 5xx, latency và traffic.
- **Payment Operations**: đội thanh toán quan sát cùng tỷ lệ lỗi nhưng thêm các chỉ số gateway và nhà cung cấp thanh toán.
- **Incident Investigation**: nhóm SRE tìm xu hướng lỗi trong lúc điều tra sự cố.

Ban đầu, cả ba dashboard có panel `Checkout · 5xx ratio (5m)` được sao chép bằng Duplicate/Copy. Sau vài tháng, nhóm sửa phép tính ở dashboard đầu tiên để xử lý một metric label mới, nhưng quên sửa hai bản còn lại. Kết quả là ba panel trông giống nhau nhưng trả ba số khác nhau, khiến người trực không biết tin bản nào.

**Library panel** giúp quản lý **một định nghĩa panel được nhiều dashboard tham chiếu**. Khi định nghĩa đó được sửa và lưu, các dashboard sử dụng nó nhận thay đổi chung. Tuy vậy, dùng library panel thiếu cân nhắc cũng có thể phát tán sai sót tới nhiều nơi, hoặc làm panel hỏng vì dashboard đích thiếu variable, data source hay quyền truy cập.

Bài thuộc chương **Tái sử dụng dashboard** trong module **`OBSERVABILITY_VISUALIZATION_GRAFANA`**. Module tập trung thiết kế dashboard Grafana để truy vấn và trực quan hóa **metrics, logs, traces** từ **Prometheus, Loki, Tempo** hoặc nguồn tương thích. Các kỹ năng **Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning** là ngữ cảnh để quyết định cách tái sử dụng và kiểm tra tính đúng đắn.

### Mục tiêu học tập

Sau bài, người học có thể:

1. Giải thích khác biệt giữa **library panel**, **copy/duplicate panel**, **dashboard template** và **query result sharing**.
2. Chọn đúng trường hợp nên dùng library panel và trường hợp nên tạo panel riêng.
3. Tạo một library panel từ panel đã kiểm chứng, đặt tên và lưu vào folder phù hợp.
4. Thêm cùng library panel vào dashboard khác và xác minh đồng bộ định nghĩa.
5. Thử thay đổi có kiểm soát, biết lúc nào **Unlink** hoặc **Replace**.
6. Kiểm tra phụ thuộc vào dashboard variables, data source UID, schema metric/log, time range, links và plugins.
7. Hiểu giới hạn phân quyền, folder scope, tổ chức Grafana và chia sẻ ra ngoài.
8. Phân biệt tái sử dụng cấu hình với tái sử dụng **kết quả truy vấn**.
9. Đánh giá rủi ro khi export/import, provisioning, backup và chuyển môi trường.
10. Xây bộ kiểm thử và quy trình phát hành cho các library panels dùng chung.

> **Nguyên tắc:** Chỉ biến một panel thành tài sản dùng chung khi có **cùng ý nghĩa chỉ số, hợp đồng đầu vào rõ ràng và người chịu trách nhiệm thay đổi**. Khả năng “thêm được panel” không bảo đảm dashboard đích tính đúng, hiện đúng và có quyền truy cập.

## 2. Library panel là gì và dùng chung những gì?

Một **library panel** là một panel definition được quản lý để có thể dùng trên nhiều dashboard. Theo tài liệu Grafana hiện hành, thay đổi đối với library panel sẽ **lan tới mọi instance đang sử dụng** nó.

Một panel bình thường gồm các thành phần như:

- Query hoặc danh sách queries đến data source.
- Loại visualization: Stat, Time series, Table, Logs, v.v.
- Transformations xử lý data frames.
- Standard options: units, decimals, display names.
- Thresholds, value mappings và field overrides.
- Title, description, legend, data links hoặc options khác tùy visualization/version.

Khi chuyển thành library panel, định nghĩa dùng chung được lưu như một **tài nguyên library**; các dashboard chứa một tham chiếu đến nó. Đừng coi library panel đơn thuần là nút Copy và cũng đừng coi nó là một nguồn telemetry mới.

### 2.1. Mô hình liên kết

```mermaid
flowchart TD
  L["Library panel<br/>Checkout · 5xx ratio"] --> A["Dashboard A<br/>Checkout Overview"]
  L --> B["Dashboard B<br/>Payment Operations"]
  L --> C["Dashboard C<br/>Incident Investigation"]
  PA["Prometheus datasource"] --> L
  VA["Variables ở mỗi dashboard"] --> A
  VA --> B
  VA --> C
  G["Quyền + time range + cấu hình dashboard"] --> A
  G --> B
  G --> C
```

Sơ đồ là mô hình khái niệm: library panel dùng chung **định nghĩa**, nhưng mỗi dashboard có **ngữ cảnh của chính nó**. Việc vẽ một mũi tên tới Prometheus không có nghĩa các dashboard dùng chung một response/cache.

### 2.2. Những gì cần coi là *shared*

Về nguyên tắc, những thay đổi thuộc định nghĩa library panel — query, transform, visualization options, field config — cần được xem là **thay đổi có phạm vi nhiều dashboard**.

Một ví dụ:

1. Library panel đang tính tỷ lệ 5xx cho `checkout`.
2. Kỹ sư đổi query từ cửa sổ 5 phút sang 30 phút.
3. Các dashboard khác cùng dùng panel có thể hiển thị giá trị theo 30 phút sau khi thay đổi được lưu/áp dụng.
4. Người xem thấy thông tin khác trước dù không sửa dashboard đó.

Vì vậy thay đổi phép tính hoặc ngưỡng của library panel phải được review như thay đổi một **API dùng chung**.

### 2.3. Những gì không được mặc định là *shared*

Không giả định library panel tự cung cấp hoặc đồng bộ:

- Danh sách biến `service`, `environment`, `cluster` của từng dashboard.
- Khoảng thời gian người xem chọn ở mỗi dashboard.
- Data source endpoint, UID, token và tenant header.
- Folder/dashboard permissions hoặc quyền đọc nguồn dữ liệu.
- Plugin cần thiết nếu visualization thuộc plugin bổ sung.
- Metrics/log labels và semantic conventions trong backend.
- Alert rules/notification policies vận hành riêng.
- Kết quả truy vấn đã tính/cache sẵn để tránh gọi lại backend.
- Các thành phần layout, thứ tự nhóm hoặc trạng thái tab/row của dashboard đích.

Hành vi của từng tùy chọn panel có thể thay đổi theo Grafana version; kiểm tra trên instance được triển khai thay vì suy từ tên của tính năng.

## 3. Phân biệt library panel với những cách tái sử dụng khác

| Cách làm | Cái gì được dùng lại? | Khi sửa nguồn | Phù hợp khi |
| --- | --- | --- | --- |
| **Library panel** | Định nghĩa panel dùng chung | Các nơi tham chiếu nhận thay đổi | Nhiều dashboards cần cùng query/biểu diễn |
| **Duplicate / Copy panel** | Bản sao định nghĩa tại thời điểm copy | Bản sao không tự cập nhật | Cần chỉnh độc lập |
| **Import/export dashboard** | Dashboard và cấu hình chứa trong artifact | Không tự đồng bộ thay đổi tương lai | Tạo môi trường, sao lưu, template ban đầu |
| **Dashboard links / data links** | Đường điều hướng, có thể mang context | Không chia sẻ panel definition | Muốn tránh nhồi panel và dẫn tới trang chuyên sâu |
| **Repeating panel** | Một panel mẫu sinh nhiều panels theo variable | Thay đổi panel nguồn ảnh hưởng bản lặp trong dashboard | So nhiều instance/service trong cùng một dashboard |
| **Dashboard data source (`-- Dashboard --`)** | Kết quả query đã có trong một dashboard, theo khả năng Grafana | Không thay thế một library panel cross-dashboard | Giảm query trùng lặp trong cùng dashboard |
| **Provisioning/as-code** | Khai báo dashboard/resource theo nguồn versioned | Thay đổi theo CI/CD/provisioning | Quản trị môi trường và review thay đổi |

### 3.1. Duplicate không phải library panel

Duplicate sao chép panel hiện tại thành panel riêng, có thể sửa mà không làm các bản khác đổi theo. Điều này tốt cho thử nghiệm hoặc dashboard đặc thù. Nhưng sau khi copy, không được gọi những bản đó là “dùng chung một định nghĩa”.

### 3.2. Library panel không đồng nghĩa shared query result

Ba dashboard tham chiếu cùng library panel vẫn có thể thực hiện ba lần query riêng khi người dùng mở ba dashboard. Việc dùng chung definition **không tạo cache chung** và không tự giảm tải Prometheus/Loki/Tempo.

Grafana có data source đặc biệt `-- Dashboard --` để dùng lại result của một panel trong **cùng dashboard** theo giới hạn của nó. Đây là giải pháp khác với library panel; không dùng nó như giả định chia sẻ data frame giữa các dashboards.

### 3.3. Repeating panel không phải nhiều library panel độc lập

Panel repeat tạo bản hiển thị theo từng lựa chọn variable, và bản được sinh có giới hạn chỉnh sửa/layout riêng. Nó phục vụ **tính động trong một dashboard**, không thay thế quản lý định nghĩa chung giữa nhiều dashboards.

## 4. Khi nào library panel thực sự phù hợp?

Một ứng viên mạnh cần đáp ứng đồng thời nhiều điều kiện:

1. **Cùng câu hỏi:** nhiều dashboard thực sự cần trả lời một câu hỏi tương đồng, ví dụ “checkout 5xx ratio hiện tại là bao nhiêu?”.
2. **Cùng định nghĩa:** phép tính, counter labels, unit, cửa sổ tính và ngưỡng giống nhau.
3. **Đầu vào chuẩn:** các dashboard có variables/data source tương thích.
4. **Thay đổi phải đồng bộ:** sửa một nơi nên sửa ở tất cả nơi dùng.
5. **Owner rõ ràng:** có đội chịu trách nhiệm query, SLO/thresholds và kiểm thử.
6. **Phạm vi được hỗ trợ:** dashboard nằm trong tổ chức/instance và cơ chế hiển thị library panel được hỗ trợ.

Ví dụ tốt:

- Một Time series `Checkout · 5xx ratio (5m)` dùng trong dashboard vận hành và dashboard incident.
- Một Table `Top payment error codes` với cùng schema log/metric ở nhiều view của đội thanh toán.
- Một panel `Queue backlog by topic` mà nhiều dashboard đều cần cùng phép tính và format.
- Một panel `SLI latency burn` được SRE quản lý tập trung, với SLO/thresholds dùng chung thực sự.

### 4.1. Dấu hiệu nên tránh library panel

Không nên chọn library panel mặc định nếu:

- Dashboard A dùng p95 nhưng B dùng p99.
- Dashboard A dùng 5 phút nhưng B phải dùng 30 ngày.
- Staging và production có schema metric khác nhau nhưng tên panel giống.
- Một team cần ngưỡng 2% còn team khác 0.2%.
- Một panel cần query theo `instance` cụ thể còn dashboard khác tổng hợp toàn service.
- Có khác biệt đáng kể về label naming/semantics.
- Người dùng phải sửa độc lập để thử nghiệm mà không ảnh hưởng nơi khác.
- Tính năng phân phối dự kiến không hỗ trợ library panels, chẳng hạn externally shared dashboard theo giới hạn hiện hành.

Trường hợp này, dùng panel riêng, tách thành **hai library panels có định nghĩa rõ** hoặc dùng data links tới một dashboard chuyên trách.

## 5. Ma trận quyết định: library hay copy?

| Tình huống | Ưu tiên | Lý do |
| --- | --- | --- |
| Cùng phép tính 5xx trên nhiều dashboards nội bộ | **Library** | Chặn query divergence |
| Một team cần thay ngưỡng khác team khác | Copy hoặc library khác | Semantics không thật sự chung |
| Dùng lại bố cục toàn dashboard | Dashboard import/template | Library chỉ tái sử dụng panel |
| Chỉ cần mở trang phân tích sâu | Panel/data link | Giảm số lượng panels |
| Thử nghiệm query mới trong staging | Copy/clone riêng | Tránh đổi tất cả consumers |
| Nhiều regions từ một Multi-value variable | Repeat theo nhu cầu | Tái sử dụng panel mẫu trong cùng dashboard |
| Cùng visualization nhưng mỗi dashboard dùng nguồn dữ liệu khác | Đánh giá kỹ dependency contract | Có thể cần data source variable/specific adapters |
| Dashboard chia sẻ công khai bên ngoài | Không dựa vào library | Externally shared dashboards không hỗ trợ library panels theo docs hiện hành |
| Chuyển dashboard sang Grafana instance khác | Kiểm tra library migration | Dashboard JSON không nên được coi là đủ cho library reference |
| Hai panels chỉ giống màu và layout | Copy styles/standardize guidelines | Không cần buộc query chung |

### 5.1. Một câu hỏi quyết định nhanh

“Nếu sửa query này hôm nay, **tôi có muốn tất cả dashboard đang dùng panel đổi theo không?**”

- **Có, vì hợp đồng đo lường chung:** cân nhắc library panel.
- **Không, vì mỗi dashboard có nghiệp vụ khác:** dùng panel riêng.
- **Chưa rõ:** chưa đưa vào library; xác định metric contract và owner trước.

## 6. Thiết kế “hợp đồng” tái sử dụng trước khi tạo library panel

Một library panel dùng chung giống một thành phần có **đầu vào**, **đầu ra** và **ràng buộc**.

Hợp đồng minh họa:

| Thành phần | Quy ước |
| --- | --- |
| Library name | `Common / Checkout / 5xx ratio / 5m / v1` |
| Owner | SRE Checkout |
| Data source | Prometheus datasource đã quy định UID hoặc data source variable |
| Metric | `http_requests_total` |
| Labels bắt buộc | `service`, `environment`, `status` |
| Dashboard variables | `service`, `environment` |
| Time window | Rate 5 phút hoặc `$__rate_interval` theo quy ước ghi rõ |
| Output | Ratio thang 0–1, hiển thị phần trăm |
| Reducer/visualization | Time series hoặc Stat, mô tả rõ |
| Thresholds | Từ SLO/runbook, không sửa tùy tiện |
| Links | Dashboard đích tồn tại và variables có mapping đúng |
| Quyền | Người xem có quyền vào dashboard, library panel và Prometheus |
| Phạm vi | Các dashboards nội bộ đã kiểm chứng |

**Lưu ý:** tên thư viện có thể đặt theo chính sách tổ chức; chuỗi này là ví dụ. Gắn “v1” hữu ích khi có thay đổi phá vỡ hợp đồng, nhưng chỉ đổi tên không tự cung cấp semantic versioning.

### 6.1. Tại sao phải ghi contract?

Nếu một dashboard dùng variable `app` thay cho `service`, panel query chứa `${service}` có thể không giải quyết thành giá trị đúng. Dashboard trông có cùng panel nhưng trả No data hoặc truy vấn ngoài ý định.

### 6.2. Cách xử lý sự khác biệt

- Chuẩn hóa variable names/values/semantics giữa dashboards.
- Tạo library panel riêng khi định nghĩa khác nhau.
- Dùng dashboard data links để mở một view chuẩn thay vì copy panel.
- Chuyển logic tính toán quan trọng về **recording rules** hoặc lớp metric contract chung nếu hợp lý; library panel chỉ giúp đồng bộ giao diện/query, không thay chuẩn hóa telemetry.

## 7. Ví dụ Prometheus: cùng một panel tỷ lệ lỗi

Giả sử ứng dụng phát counter:

```text
http_requests_total{
  service="checkout",
  environment="prod",
  status="500"
}
```

Các dashboard đích cung cấp variables `service` và `environment`, có thể là Multi-value. Query minh họa:

```promql
sum(
  rate(
    http_requests_total{
      service=~"${service:regex}",
      environment=~"${environment:regex}",
      status=~"5.."
    }[5m]
  )
)
/
clamp_min(
  sum(
    rate(
      http_requests_total{
        service=~"${service:regex}",
        environment=~"${environment:regex}"
      }[5m]
    )
  ),
  1e-9
)
```

### 7.1. Đơn vị phải khớp kết quả

Tỷ lệ trên là một **ratio 0–1**, ví dụ 0.025 tương đương 2.5%. Chọn Grafana Unit **Percent (0.0–1.0)**, không phải Percent (0–100) nếu chưa nhân 100.

### 7.2. Không có traffic không phải khỏe

Dùng `clamp_min` chỉ để tránh chia 0 về số học. Nếu mẫu số không có traffic, query có thể cho giá trị 0 không phản ánh tình trạng service. Với panel quan trọng, thiết kế riêng một điều kiện minimum volume hoặc No data/unknown state; không tự map mọi 0 thành xanh.

### 7.3. All/Multi-value phải được thử

Modifier `:regex` giúp escape/nối các giá trị để dùng trong label matcher dạng regex. Tuy nhiên định nghĩa custom `All value`, nhóm nhãn và cardinality của query cần được thử trên dashboard đích. Không coi query thành đúng chỉ vì không báo syntax error.

### 7.4. Cửa sổ 5 phút hay $__rate_interval?

Một panel cố định 5 phút có ý nghĩa rõ và ổn định giữa dashboards; dùng `$__rate_interval` có thể thích ứng với dữ liệu/scrape interval và time range hơn, nhưng kết quả có thể thay đổi theo ngữ cảnh. Phải chốt một quy ước; nếu thay đổi giữa hai cách tính, đó là thay đổi **semantics** cần review.

### 7.5. Tất cả consumers phải dùng cùng định nghĩa

Nếu dashboard Payment muốn chỉ tính `status=~"5.."` còn Checkout muốn bao gồm cả lỗi nghiệp vụ `payment_declined`, hai chỉ số **không tương đương**. Không ép chia chung library panel chỉ vì tiêu đề “Error rate” giống nhau.

## 8. Ví dụ Loki và Tempo: khi tái sử dụng có rủi ro hơn

Một panel Logs có thể truy vấn Loki theo variables:

```logql
{service_name=~"${service:regex}", environment=~"${environment:regex}"} |= "error"
```

Cấu hình như vậy có thể dùng lại giữa dashboards **nếu** Loki labels, log format, tenant, time range và quyền trùng nhau. Nhưng logs của các teams có thể dùng severity khác nhau (`level`, `severity`, logfmt, JSON), nên một query từ khóa chung có thể bỏ sót lỗi hoặc bắt nhầm thông điệp.

### 8.1. Trường hợp Logs panel không thích hợp

- Team A coi `ERROR` là severity trong structured metadata.
- Team B log JSON chứa `level="error"`.
- Team C chỉ ghi exception stack text.
- Team D có retention hoặc tenant policy khác.

Một library panel Logs duy nhất có thể trả dữ liệu không nhất quán. Chuẩn hóa logging trước hoặc tạo những panel riêng theo schema.

### 8.2. Tempo trace links cần backend tương thích

Nếu panel chứa data links đến Tempo, dashboard dùng lại panel phải có data source Tempo và quyền phù hợp; trace ID có thể không tồn tại vì sampling/retention. Library panel không tạo ra trace, không cấu hình tự động Loki Derived fields hay Tempo Trace-to-logs.

### 8.3. Transformations là một phần hợp đồng

Một panel dùng Join, Group by, Reduce, Organize fields hoặc Calculated field phụ thuộc schema đầu vào. Cùng một library panel có thể hỏng trên dashboard đích nếu labels/field names thay đổi. Hãy kiểm tra **Panel Inspect → Data/Query** cùng kết quả hiển thị để biết lỗi đến từ query hay transform.

## 9. Đặt tên, mô tả và folder để tránh “thư viện rác”

Một library panel nên dễ tìm nhưng cũng phải cho biết phạm vi dùng. Gợi ý quy ước:

```text
<team-or-domain> / <signal-or-service> / <metric> / <window> [<status>]

Common / Checkout / HTTP 5xx ratio / 5m
Common / API / Request rate / 5m
SRE / Database / Connection utilization
Payment / Upstream gateway errors / 15m
```

Không cần nhét mọi chi tiết vào tên, nhưng nên tránh:

- `Test 1`, `Copy of panel`, `My favorite`.
- `Latency` không ghi service/percentile/window.
- `OK status` không mô tả điều kiện.
- Hai library panels tên giống hệt nhưng semantic khác.

### 9.1. Dùng folder theo ownership và quyền

Grafana cho phép lưu library panels trong folder, cùng hệ thống quản trị dashboards. Folder có thể được dùng để tổ chức theo team/service và quản lý quyền theo cấu hình tổ chức.

Gợi ý:

- `SRE Shared Panels`: chỉ số cốt lõi nhiều team dùng.
- `Checkout Team`: panels nội bộ.
- `Payment Team`: queries đặc thù.
- `Deprecated`: nơi quản lý vòng đời nếu quy trình cho phép, nhưng không mặc định việc chuyển folder tự làm consumers chuyển phiên bản.

### 9.2. Mô tả phải trả lời ba câu hỏi

- Tính gì? Query, reducer, unit, time window.
- Dùng ở đâu? Danh sách dashboards/nhóm consumer.
- Ai chịu trách nhiệm? Owner hoặc nhóm review.

Điều này giúp người chỉnh sửa tránh thay ngưỡng của panel dùng chung mà không biết phạm vi ảnh hưởng.

## 10. Tạo library panel từ panel đã kiểm chứng

Theo hướng dẫn Grafana hiện hành, luồng UI cơ bản:

1. Mở dashboard đang chứa panel muốn chia sẻ.
2. Chọn **Edit**.
3. Di chuột lên panel để thấy actions menu.
4. Chọn **More → New library panel**.
5. Nhập **Library panel name** rõ ràng.
6. Chọn **Save in folder** thích hợp; lưu ý root folder có thể là mặc định.
7. Chọn **Create library panel**.
8. **Save dashboard gốc** để lưu việc chuyển panel sang library panel.
9. Thoát Edit và xác minh panel vẫn query/hiển thị đúng.

### 10.1. Bước Save dashboard rất quan trọng

Khi tạo library panel, panel trên dashboard gốc được **chuyển thành một instance của library panel**. Tài liệu Grafana yêu cầu lưu dashboard gốc sau khi chuyển. Đừng chỉ thấy thông báo library panel được tạo rồi rời trang mà quên Save.

### 10.2. Trước khi Create phải kiểm tra

- Query và datasource đang đúng (không phải staging giả production).
- Thresholds/units/reducers/transformations đã review.
- Title/description đủ rõ.
- Variables có contract.
- Data links không chứa token hoặc URL môi trường riêng.
- Ownership/folder không làm team khác mất khả năng đọc.

## 11. Thêm library panel vào dashboard khác

Luồng UI hiện hành:

1. Mở dashboard đích và vào chế độ **Edit**.
2. Ở dashboard trống, dùng **Use library panel** khi thêm panel; trên dashboard đã có nội dung, thêm phần tử/panel và chọn library panel theo giao diện phiên bản.
3. Tìm bằng tên hoặc lọc trong ngăn **Add panel from panel library**.
4. Chọn library panel.
5. **Save dashboard đích**.
6. Kiểm tra biểu đồ, query, variables, links và quyền bằng tài khoản Viewer theo chính sách.

### 11.1. Cùng panel definition, không nhất thiết cùng giá trị

Dashboard A đang chọn `environment=prod`, dashboard B chọn `environment=staging`. Nếu query dùng variable tương ứng, hai instance có thể hiển thị hai giá trị khác nhau. Đây có thể là hành vi đúng, miễn người xem biết context.

Không diễn giải “cùng library panel” thành “mọi nơi phải luôn hiện cùng con số”.

### 11.2. Nếu panel trả No data

Trước khi sửa query dùng chung, hãy kiểm tra:

- Dashboard B có biến `service` và `environment` không?
- Giá trị biến có khớp labels thực trong backend không?
- Datasource UID có tồn tại và phù hợp không?
- Query có bị giới hạn bởi time range/permissions?
- Log/metric có thật sự được thu thập ở environment B?
- Data links có trỏ đúng nguồn không?

Nếu chỉ dashboard B lỗi, không vội sửa library definition và làm ảnh hưởng A/C.

## 12. Hiểu sự lan truyền thay đổi (*propagation*)

Library panel mang tính **shared mutable resource**. Người có quyền sửa library panel có thể tác động tới nhiều dashboards.

Ví dụ:

```mermaid
sequenceDiagram
    participant E as Editor
    participant L as Library panel
    participant A as Dashboard A
    participant B as Dashboard B
    E->>L: Chỉnh query / thresholds
    E->>L: Save changes
    L-->>A: Định nghĩa cập nhật
    L-->>B: Định nghĩa cập nhật
    A->>A: Truy vấn theo context A
    B->>B: Truy vấn theo context B
```

### 12.1. Thay đổi nhỏ cũng có thể là thay đổi lớn

| Thay đổi | Tác động tiềm năng |
| --- | --- |
| Đổi chữ trong Title | Đồng bộ ngôn ngữ/nhãn ở nhiều dashboards |
| Đổi Color/Thresholds | Thay cảm nhận cảnh báo |
| Đổi reducer Last → Mean | Thay ý nghĩa Stat |
| Đổi rate 5m → 30m | Thay cửa sổ phát hiện sự cố |
| Đổi service label | Có thể gây No data ở nhiều nơi |
| Thêm Transform | Có thể mất field hoặc đổi đơn vị |
| Đổi Data link | Có thể mở nhầm dashboard/tenant |
| Đổi Data source | Có thể thay môi trường/phân quyền |

Tất cả những thay đổi có thể ảnh hưởng nghiệp vụ cần được review như một thay đổi dùng chung, kể cả khi UI chỉ là vài cú nhấp.

### 12.2. Save, refresh và cache

Sau khi sửa, các dashboard đang mở có thể cần reload/refresh để hiển thị định nghĩa mới, tùy phiên bản/cơ chế cache. Đừng dùng một tab chưa reload làm bằng chứng rằng thay đổi không lan truyền.

### 12.3. Không sửa trực tiếp production để thử nghiệm

Khi cần thay đổi có rủi ro, dùng panel copy hoặc library panel thử nghiệm/staging, kiểm tra consumer matrix rồi mới thay đổi resource production.

## 13. Unlink: tách một instance khỏi thư viện

**Unlink library panel** dùng khi muốn một dashboard chỉnh panel độc lập mà **không ảnh hưởng** những nơi khác đang dùng library panel.

Luồng UI theo tài liệu hiện hành:

1. Mở **Dashboards → Library panels**.
2. Chọn panel và xem các dashboard đang dùng.
3. Mở dashboard cần tách.
4. Chọn **Edit**, di chuột lên panel và mở menu.
5. Chọn **More → Unlink library panel**.
6. Xác nhận **Yes, unlink**.
7. **Save dashboard**.
8. Chỉnh panel riêng và thử rằng dashboard khác không đổi.

### 13.1. Unlink không phải Delete

Unlink tách một instance trên dashboard cụ thể. Những nơi khác vẫn có thể tham chiếu library panel gốc. Đừng xóa library resource chỉ để một dashboard có thể sửa riêng.

### 13.2. Khi nào unlink?

- Dashboard B cần query/thresholds khác A/C.
- Nhóm muốn thử một biến thể trong thời gian dài.
- Panel được chuyển sang schema telemetry mới chỉ trên một môi trường.
- Một liên kết dữ liệu riêng cần chứa thông tin nội bộ không nên lan cho mọi consumer.

Ghi chú nguyên nhân tách và owner mới để tránh panel độc lập bị bỏ quên sau đó.

## 14. Replace: thay library panel đang được tham chiếu

Grafana có thao tác **Replace library panel** để đổi một instance đang dùng library X sang library Y.

Dùng khi:

- Chuyển từ phiên bản cũ sang phiên bản mới đã kiểm thử.
- Di chuyển nhóm dashboards dần sang query contract mới.
- Thay một visualization không còn phù hợp bằng resource được duy trì.

Quy trình:

1. Tìm X trong **Dashboards → Library panels** và xem dashboards sử dụng.
2. Chọn một dashboard consumer.
3. Edit → panel menu → **More → Replace library panel**.
4. Chọn library panel Y.
5. Save dashboard.
6. Kiểm tra query/variables/data source/links trên dashboard vừa thay.
7. Lặp cho các consumers còn lại theo kế hoạch.

**Replace không tự đảm bảo Y tương đương X.** Cần kiểm tra time window, units, thresholds và data frame schema.

## 15. Delete: quản lý vòng đời cẩn trọng

Trang **Dashboards → Library panels** cho phép xem danh sách, tìm kiếm, lọc theo folder/type và xem nơi sử dụng. Tài liệu cũng mô tả thao tác Delete.

Trước khi xóa một library panel:

1. Kiểm tra danh sách dashboard consumers.
2. Tìm owner và xác minh không còn nhu cầu.
3. Replace hoặc Unlink các instances cần giữ.
4. Kiểm tra dashboard sau thay đổi.
5. Sao lưu thông tin/cấu hình theo quy trình.
6. Chỉ xóa khi được phép và không làm mất hiển thị ở consumer chưa chuyển.

Không giả định một hành động Delete sẽ tự tạo các bản copy cho mọi dashboard còn lại. Kiểm tra hành vi phiên bản triển khai và coi xóa tài nguyên dùng chung là thay đổi có tác động rộng.

## 16. Phạm vi hỗ trợ 1: dashboard variables

**Đây là giới hạn thực tế thường gây lỗi nhất** khi tái sử dụng.

### 16.1. Panel query dùng biến của dashboard hiện tại

Query library chứa:

```promql
sum(rate(http_requests_total{
  service=~"${service:regex}",
  environment=~"${environment:regex}"
}[5m]))
```

Dashboard A có variables:

```text
service = checkout
environment = prod
```

Dashboard B lại có:

```text
app = checkout
stage = staging
```

Library panel **không tự tạo** biến `service` và `environment` khi được thêm vào B. Kết quả có thể là query không giải được, trả No data hoặc khác mong đợi. Người quản trị nên chuẩn hóa biến hoặc tạo một panel riêng.

### 16.2. Tên giống nhau chưa đủ

Hai dashboards đều có variable `service`, nhưng:

- A chọn service names chuẩn OpenTelemetry, ví dụ `checkout`.
- B chọn Kubernetes deployment names, ví dụ `checkout-v2`.

Nếu `service` có semantics khác, một query chung có thể sai dù variable name tồn tại. Kiểm tra cả **name, type, value, All value, Multi-value behavior và mapping tới backend labels**.

### 16.3. Dashboard time range

Library panel không mang theo time picker của dashboard. Các variables `$__interval`, `$__rate_interval` hoặc query dùng panel time overrides có thể dẫn tới dữ liệu khác khi A mở 15 phút còn B mở 24 giờ. Ghi rõ panel hiển thị theo cửa sổ nào.

### 16.4. Repeated panels/rows

Khi một panel được repeat theo variable, Grafana sinh các bản tạm theo giá trị chọn. Tài liệu Grafana nêu các giới hạn cho generated repeated panels: không sửa trực tiếp bản sinh, layout edits có thể bị ghi đè khi refresh và horizontal repeat có giới hạn bố trí.

Không giả định mọi tổ hợp **library panel + repeating panel + rows/tabs/Auto grid** được hỗ trợ như nhau ở mọi release; kiểm tra trên phiên bản cụ thể với 1, nhiều và All values.

## 17. Phạm vi hỗ trợ 2: data source, UID và backend schema

Một library panel vẫn phải query được nguồn dữ liệu.

| Vấn đề | Điều cần xác minh |
| --- | --- |
| Data source UID hardcoded | UID tồn tại trong Grafana instance đích |
| Data source variable | Dashboard có variable tương ứng và danh sách lựa chọn đúng |
| Environment | Không trỏ nhầm staging/prod |
| Tenant/auth | Credential và header được backend chấp nhận |
| Metrics labels | Label keys/values đúng với Prometheus |
| Logs labels | Loki indexed labels hoặc structured metadata tương thích |
| Trace data source | Tempo/Jaeger/Zipkin đúng backend và quyền |
| Plugin | Visualization/query plugin có sẵn và hỗ trợ phiên bản |
| Field schema | Transformations/overrides không tham chiếu field đã đổi tên |
| Retention/sampling | Trace/log cũ có thể không còn dữ liệu |

### 17.1. Không dùng tên data source làm bằng chứng

Một nguồn tên `Prometheus-prod` có thể đang trỏ staging nếu cấu hình sai. Kiểm tra endpoint/UID/tenant theo khả năng quản trị được phép; không suy từ label hiển thị.

### 17.2. Library panel không sửa schema telemetry

Nếu một service xuất `http.server.request.duration` thay vì `http_request_duration_seconds_bucket`, library panel không tự dịch metric. Cần query layer phù hợp, recording rules hoặc panel khác.

### 17.3. Nhắc tới Loki/Tempo trong panel không tạo correlation

Một data link trace ID chỉ hoạt động nếu dữ liệu chứa ID đúng, Tempo data source truy cập được và quyền phù hợp. Log panel link ngược cần Loki Derived fields; trace-to-logs cần cấu hình Tempo. Tái sử dụng panel không đồng nghĩa provision toàn bộ đường liên kết tín hiệu.

## 18. Phạm vi hỗ trợ 3: RBAC và folder permissions

Grafana kiểm soát library panels bằng RBAC. Các quyền ở mức action theo tài liệu gồm:

- `library.panels:create`.
- `library.panels:read`.
- `library.panels:write`.
- `library.panels:delete`.

Phạm vi quyền có thể được áp trên folders hoặc từng resource theo mô hình phân quyền Grafana.

### 18.1. Viewer và Editor khác nhau

Thông thường Viewer có thể xem dashboards được phép, còn Editor/Admin có khả năng sửa theo quyền cụ thể; nhưng không dựa duy nhất vào tên role. Môi trường có custom RBAC, folder ACL và datasource permissions.

Để tạo/sửa library panel, tài khoản phải có action/quyền tương ứng trong scope. Một người có quyền chỉnh dashboard không mặc nhiên có quyền chỉnh mọi shared library panel ở folder khác.

### 18.2. Ba tầng cần kiểm tra

1. **Dashboard/folder:** user có mở dashboard đích được không?
2. **Library panel resource/folder:** user có quyền đọc library element không?
3. **Data source/backend:** user có quyền query nguồn dữ liệu và tenant không?

Nếu panel xuất hiện nhưng truy vấn lỗi 403, cần kiểm tra data source/backend; nếu không thấy library resource khi thêm, kiểm tra folder visibility/library read permission.

### 18.3. Không dùng library panel làm đường vòng quyền

Không đặt một panel đọc dữ liệu nhạy cảm trong folder dùng chung rồi hy vọng việc tham chiếu ở dashboard khác sẽ “tự giới hạn” dữ liệu. Authorization phải nằm ở data source/backend. Dashboard variables và query label filters **không phải hàng rào phân quyền tenant**.

## 19. Phạm vi hỗ trợ 4: chia sẻ bên ngoài

**Giới hạn quan trọng, có thể kiểm tra từ tài liệu Grafana hiện hành:** **Externally shared dashboards** (trước đây gọi là Public dashboards) **không hỗ trợ library panels**.

Điều này có nghĩa một dashboard nội bộ hoạt động tốt với library panel không được mặc định sẽ hoạt động y hệt khi bật chia sẻ công khai/bên ngoài.

Cách xử lý:

1. Xác định hình thức chia sẻ: dashboard nội bộ, link người dùng đã đăng nhập, embed, externally shared dashboard, snapshot hay export.
2. Đọc giới hạn đúng của hình thức đó trong phiên bản Grafana triển khai.
3. Nếu externally shared dashboard là yêu cầu cứng, thiết kế panel độc lập hoặc giải pháp phân phối được hỗ trợ.
4. Kiểm tra biến, data source, annotations, exemplars và quyền; externally shared dashboards có **nhiều giới hạn khác ngoài library panels**.
5. Chạy thử link ở tài khoản/phiên truy cập không có quyền nội bộ.

Đừng suy rằng “Grafana có chức năng Share” đồng nghĩa mọi loại panel đều được hỗ trợ trên mọi kênh chia sẻ.

## 20. Phạm vi hỗ trợ 5: Grafana instance và môi trường

Library panel là tài nguyên được quản lý trong hệ thống Grafana. Nếu một dashboard được export từ môi trường A rồi import vào Grafana B:

- Library reference có thể cần library element tương ứng trong B.
- UID, folder, datasource UID và permissions có thể khác.
- Plugins/versions có thể khác.
- Dashboard JSON export riêng không nên được mặc định là bản sao tự chứa toàn bộ library definition.

### 20.1. Kiểm tra “portability” bằng phục hồi thử

Quy trình an toàn:

1. Ghi danh sách dashboard consumers và library panel UIDs/names.
2. Sao lưu library definitions bằng cơ chế được phiên bản/API/tooling hỗ trợ.
3. Chuẩn bị data sources, plugins, folder/permission trên B.
4. Tạo/import/restore library resources đúng cách.
5. Import dashboards và xác minh references.
6. Mở từng consumer, xem panel có hiển thị đúng.
7. Thử query/variables/links với data source B.
8. So dữ liệu output với điều kiện môi trường để tránh so số tuyệt đối không tương đương.

### 20.2. Không tự suy ra một schema JSON cố định

Grafana có dashboard JSON model cổ điển và các mô hình resource/schema mới theo phiên bản. Không copy một đoạn `libraryPanel`/`libraryElement` được tìm thấy ở môi trường khác rồi coi đó là định dạng portable chung.

Nếu thao tác qua API, sử dụng API/docs đúng phiên bản để lấy tài nguyên library element, và kiểm tra migration trong staging trước. Không tạo IDs/UIDs thủ công theo phỏng đoán.

## 21. Provisioning và GitOps: hai vòng đời cần phối hợp

Dashboard provisioning cho phép quản lý dashboard từ file/as-code. Library panel cũng có vòng đời/resource riêng. Khi kết hợp:

- **Dashboard version** có thể thay vì thay đổi layout hoặc tham chiếu library panel.
- **Library version** có thể thay vì thay đổi query, transform và panel options dùng chung.
- **Data source/provisioning version** có thể thay vì thay đổi backend URL, auth, UID hoặc tenant.
- **Plugin version** có thể ảnh hưởng cách render và schema của một visualization.

Để tái lập đúng một dashboard, cần xét cả bốn phụ thuộc, không chỉ commit dashboard JSON.

### 21.1. Vì sao sửa UI có thể bị provisioning ghi đè?

Theo docs về dashboard provisioning, một dashboard được provision có thể cho phép UI updates; nhưng thay đổi từ nguồn provisioning có thể **ghi đè trạng thái đã lưu trong database**. Do đó chỉnh shared panel/dashboard qua UI phải được đưa vào quy trình quản trị nguồn thật, không chỉ để trong một tab đã save.

### 21.2. Chiến lược quản trị

- Có danh sách library panels với owner, consumers, UID, datasource contract.
- Review changes qua PR/change request nếu dùng GitOps.
- Thử staging rồi production.
- Có snapshot/backup hoặc cách rollback đã xác minh.
- Cố định test cho query, field config và data links.
- Không bỏ qua cảnh báo trùng UID hoặc xung đột tên.
- Thực hiện migration library resources trước khi consumers tham chiếu chúng.

### 21.3. Không nhầm thư viện cộng tác với nguồn sự thật telemetry

Library panel giúp quản lý cách hiển thị/queries. Nếu muốn thống nhất SLO numerator/denominator cho toàn tổ chức, nên còn có **metric contract**/recording rules và kiểm thử telemetry; không dựa mỗi vào việc khóa UI.

## 22. Chia sẻ library panel không có nghĩa tối ưu hiệu năng

Một thư viện 20 panels có thể được thêm vào 10 dashboards, tạo rất nhiều queries khi dashboards được mở/refresh.

Tính sơ bộ:

```text
20 panels × 10 dashboards × 1 query/panel
= 200 panel queries theo mỗi lượt mở đồng thời trong ví dụ.

Nếu 5 queries/panel:
20 × 10 × 5 = 1.000 query executions tiềm năng
(chưa tính caching, deduplication hoặc hành vi datasource).
```

Đây là mô hình tải minh họa, không phải benchmark hay cam kết số lượng request thực gửi. Hành vi cache, refresh, backend query batching và client hoạt động theo version/configuration.

### 22.1. Khi cần tối ưu

- Giảm số queries/series không cần thiết.
- Chọn `$__rate_interval`/step/min interval phù hợp cho Prometheus.
- Dùng recording rules khi hợp lý.
- Giới hạn LogQL query ranges/lines và tránh scan quá rộng.
- Dùng top-N thay hàng trăm series.
- Dùng panel links sang dashboard chi tiết thay vì nhúng mọi evidence.
- Trong cùng dashboard, cân nhắc `-- Dashboard --` data source nếu có use case chia sẻ query result được hỗ trợ.

Library panel là công cụ **đồng bộ định nghĩa**, không phải giải pháp tự động cho cardinality hoặc backend load.

## 23. Thiết kế thay đổi an toàn: canary và phiên bản

Một workflow release cho tài sản chung:

1. **Phân loại thay đổi:** cosmetic hay behavioral?
2. **Tìm consumers:** Dashboards → Library panels → chọn panel để xem nơi sử dụng.
3. **Đánh giá phạm vi:** các environments/teams dùng panel có cùng contract không?
4. **Tạo bản thử:** copy riêng hoặc library panel thử nghiệm.
5. **Thử trên dashboard canary:** các biến, data sources, queries, links.
6. **Review với owner:** nhất là SLO windows, numerator/denominator, thresholds.
7. **Triển khai:** cập nhật library panel đang dùng hoặc Replace từng consumer có kiểm soát.
8. **Verify:** reload dashboard và kiểm tra readback thực tế.
9. **Theo dõi:** No data/query errors, feedback từ người trực.
10. **Rollback:** dùng bản đã lưu/versioning được hỗ trợ, hoặc Replace về resource cũ.

### 23.1. Thay đổi có thể phá vỡ hợp đồng

Ví dụ đổi tên biến từ `service` sang `app`, đổi unit từ seconds sang milliseconds, đổi traffic metric hoặc đổi 5 phút thành 30 phút. Nên coi đó là một phiên bản mới/hợp đồng mới; không chỉ sửa shared panel âm thầm.

### 23.2. Sửa màu cũng cần cân nhắc

Nếu màu đỏ/xanh đã được dùng trong runbook hoặc huấn luyện on-call, đổi threshold/value mapping có thể gây hiểu sai dù query không đổi. Nên ghi chú trong dashboard/version notes.

## 24. Bảng kiểm phạm vi hỗ trợ trước khi tái sử dụng

| Phạm vi | Câu hỏi kiểm tra | Trạng thái PASS khi |
| --- | --- | --- |
| Định nghĩa | Query/visualization có cùng semantics? | Cùng metric contract |
| Dashboard variables | Names/types/values tương thích? | Query interpolate đúng |
| Dashboard time range | Window/reducer có phù hợp? | Không hiểu sai khi đổi range |
| Data source | UID/plugin/tenant đúng? | Save/Test và query thành công |
| Backend schema | Metric/labels/log fields tồn tại? | Có dữ liệu với sample thực |
| Access control | Viewer có đọc library + data source? | Không 401/403 |
| Folder | Library được lưu đúng scope? | Tìm và thêm được theo quyền |
| Rendering | Visualization/plugin có hoạt động? | Không lỗi panel |
| Layout | Vị trí/kích thước hợp dashboard đích? | Dễ đọc và responsive |
| Navigation | Data links giữ đúng service/time/ID? | Mở đúng trang |
| Change propagation | Save một nơi cập nhật nơi khác? | Test chứng minh hành vi |
| Unlink | Bản tách sửa độc lập? | Nơi khác không đổi |
| External sharing | Kiểu share có hỗ trợ library? | Không phụ thuộc feature bị cấm |
| Migration | Library resource/reference đi cùng nhau? | Restore test thành công |
| Provisioning | Source of truth đã cập nhật? | Không mất sau reload/deploy |
| Performance | Query count/cost phù hợp? | Dưới budget nội bộ |

**Không** biến bảng thành checkbox hình thức. Với mục chưa PASS, ghi rõ owner và phương án khắc phục trước khi thêm panel vào dashboard production.

## 25. Bài thực hành A — Tạo library panel dùng chung

**Mục tiêu:** chuyển một panel đã kiểm chứng thành library panel và xác minh dashboard gốc vẫn hoạt động.

Điều kiện: một Grafana lab có quyền tạo library panels, Prometheus datasource và metrics mẫu; không dùng production để thử nghiệm thay đổi làm lan tới nhiều dashboards.

1. Tạo dashboard `Lab Checkout A`.
2. Thêm Stat hoặc Time series cho tỷ lệ 5xx (query/labels tùy lab).
3. Cấu hình Title `Checkout · 5xx ratio (5m)`, unit Percent (0.0–1.0), Description giải thích cách tính.
4. Save dashboard.
5. Edit → panel More → New library panel.
6. Đặt tên `Lab / Checkout / 5xx ratio / 5m`.
7. Chọn folder `Lab Shared Panels` hoặc folder lab có quyền phù hợp.
8. Chọn Create library panel.
9. **Save dashboard lần nữa**.
10. Thoát Edit, mở lại panel, xác minh query và display.

**Bằng chứng cần nộp:** tên library panel, folder, dashboard gốc, query/unit và ảnh/ghi chú trạng thái sau Save.

**Tiêu chí đạt:** panel gốc trở thành instance của library resource và vẫn đọc được dữ liệu.

## 26. Bài thực hành B — Thêm sang dashboard thứ hai và thử variables

**Mục tiêu:** chứng minh tái sử dụng definition nhưng context của dashboard đích là riêng.

1. Tạo dashboard `Lab Checkout B`.
2. Thêm variables `service` và `environment` tương thích với A.
3. Chọn **Use library panel** và thêm panel từ thư viện.
4. Save dashboard B.
5. Chọn cùng environment/service/time range ở A và B; so kết quả.
6. Đổi `environment` ở B sang staging (nếu có dữ liệu) và ghi sự khác biệt với A.
7. Trong bản lab, đổi tên variable B `service` thành `app` rồi quan sát query/No data.
8. Khôi phục tên biến, kiểm tra query.
9. Ghi kết luận: shared panel definition không bao gồm variables.

**Tiêu chí đạt:** hiểu khi nào hai instances nên ra cùng giá trị và khi nào khác giá trị là đúng.

## 27. Bài thực hành C — Thử propagation có kiểm soát

**Mục tiêu:** chứng minh thay đổi định nghĩa library tác động nhiều dashboards.

1. Mở `Lab Checkout A` và `Lab Checkout B` cùng lúc.
2. Sửa library panel từ A; chỉ thay đổi một thành phần dễ quan sát, ví dụ Description thêm `(Lab Revision 2)` hoặc đổi display name.
3. Save library panel/theo luồng UI.
4. Reload A và B.
5. Kiểm tra Description/field display name đã đổi ở cả hai.
6. Thử sửa một behavioral element trong **bản thử nghiệm**, ví dụ ngưỡng hiển thị; ghi lại khác biệt.
7. Hoàn nguyên thay đổi theo quy trình lab.

**Tiêu chí đạt:** nêu được vì sao một lần save ở thư viện có thể thay đổi nhiều dashboards và vì sao cần kiểm thử trước production.

## 28. Bài thực hành D — Unlink và Replace

**Mục tiêu:** phân biệt “tách khỏi chia sẻ” với “đổi sang resource khác”.

### Phần A — Unlink

1. Tại dashboard B, chọn Edit → panel More → Unlink library panel.
2. Xác nhận và Save dashboard.
3. Sửa panel B độc lập (ví dụ Title thêm `B-only`).
4. Kiểm tra panel A không bị đổi.
5. Vào Library panels xem dashboard B còn là consumer không.

### Phần B — Replace

1. Tạo một library panel lab thứ hai có thể phân biệt rõ bằng Title/Description.
2. Trong dashboard A, chọn Replace library panel.
3. Chọn library panel mới và Save dashboard.
4. Kiểm tra query, variables, unit và thresholds của panel mới.
5. Hoàn nguyên theo hướng dẫn lab.

**Tiêu chí đạt:** Unlink tạo panel độc lập; Replace đổi reference của một consumer theo quy trình Grafana.

## 29. Bài thực hành E — Kiểm tra RBAC/folder scope

**Mục tiêu:** xác minh quyền library panel khác quyền xem dashboard.

1. Tạo folder lab có cấu hình permission phù hợp.
2. Tạo library panel trong folder.
3. Dùng tài khoản Editor phù hợp để thêm và chỉnh.
4. Dùng tài khoản Viewer (hoặc role được lab cấp) mở dashboard.
5. Kiểm tra viewer nhìn thấy panel và query data source đúng quyền.
6. Thử một kịch bản thiếu `library.panels:write`: Editor không được phép sửa shared resource dù có thể xem dashboard.
7. Với datasource được bảo vệ, xác minh error 401/403 không bị che thành No data.
8. Khôi phục quyền lab nếu đã thay đổi.

**Tiêu chí đạt:** phân biệt quyền dashboard, quyền library resource và quyền data source/tenant. Không thực hiện kiểm thử xâm phạm tenant khác.

## 30. Bài thực hành F — Đánh giá giới hạn externally shared dashboards

**Mục tiêu:** phân biệt dùng chung nội bộ với xuất bản bên ngoài.

1. Xem tài liệu Grafana về **Externally shared dashboards** của phiên bản lab.
2. Ghi giới hạn library panels hiện hành.
3. Dùng một dashboard lab chứa library panel; **không bật public share với dữ liệu thật**.
4. Nếu lab cho phép kiểm thử chia sẻ ra ngoài, chỉ dùng metrics mẫu không nhạy cảm và policy đã được cho phép.
5. Quan sát/ghi lại hành vi khi share kiểu externally shared dashboard.
6. Tạo một phiên bản dashboard thay library panel bằng panel độc lập, rồi so khả năng hiển thị.
7. Ghi thêm các giới hạn khác liên quan variables/queries, annotations hoặc data source như docs mô tả.

**Tiêu chí đạt:** không tuyên bố library panel hỗ trợ mọi hình thức chia sẻ; có giải pháp thay thế khi externally shared dashboard không hỗ trợ.

## 31. Bài thực hành G — Export/import và kiểm tra độ di động

**Mục tiêu:** không đánh đồng dashboard JSON với library definition đầy đủ.

1. Xuất dashboard lab có library panel theo cách hỗ trợ ở Grafana version đang dùng.
2. Ghi tên và UID library panel tham chiếu, data source UID và variable dependencies.
3. Chuẩn bị một Grafana test instance hoặc môi trường lab riêng do quản trị viên cấp.
4. Thử import dashboard theo quy trình có phép, không import bừa vào production.
5. Quan sát liệu library panel reference được resolve không.
6. Chuẩn bị/restore library resource theo API/tooling version phù hợp nếu cần.
7. Xác nhận query/data source/plugin/permissions.
8. Chạy smoke test với sample traffic/logs/traces.
9. Ghi checklist cho lần di chuyển thực.

**Tiêu chí đạt:** giải thích được vì sao một dashboard có thể import thành công nhưng library panel lại không hiển thị đúng.

## 32. Bài thực hành H — Phát hành thay đổi shared panel an toàn

**Mục tiêu:** có quy trình thay đổi có thể kiểm chứng.

Tình huống: nhóm đề xuất đổi query tỷ lệ lỗi từ `rate[5m]` sang `rate[30m]` vì muốn bớt nhiễu.

1. Liệt kê dashboard consumers của library panel.
2. Phân loại thay đổi là **behavioral**, không chỉ cosmetic.
3. So hai queries trên dữ liệu lab trong thời điểm có spike lỗi.
4. Đánh giá liệu mục tiêu trực ca cần 5m hay 30m.
5. Đề xuất giữ library 5m và tạo library panel 30m riêng nếu hai nhu cầu khác nhau.
6. Thử trên dashboard canary trước khi Replace.
7. Kiểm tra title/window, thresholds, legends, links.
8. Ghi rollback plan và owner phê duyệt.

**Tiêu chí đạt:** không làm mất khả năng phát hiện sự cố chỉ để tất cả dashboards cùng một panel.

## 33. Troubleshooting: library panel có nhưng không dùng được

| Triệu chứng | Nguyên nhân thường gặp | Kiểm tra/hướng xử lý |
| --- | --- | --- |
| Không tìm thấy library panel | Folder/RBAC hoặc tìm sai tên | Mở Dashboards → Library panels, kiểm tra read permission |
| Không thấy New library panel | Chưa vào Edit mode hoặc thiếu quyền | Kiểm tra menu và `library.panels:create` |
| Tạo library nhưng dashboard gốc không đổi | Chưa Save dashboard sau khi chuyển | Save và reload dashboard |
| Thêm vào B nhưng query No data | Biến dashboard B thiếu/sai | So variable contract với A |
| Có biến nhưng sai giá trị | Cùng tên, khác semantics/All value | Kiểm tra giá trị nội suy, labels |
| Panel lỗi sau import | Library resource/UID không có ở instance đích | Khôi phục/migrate library element đúng version |
| Panel truy vấn staging thay prod | Datasource UID/mapping sai | Kiểm tra endpoint, UID, tenant |
| Viewer không thấy nội dung | Folder/library/dashboard permission | Kiểm tra quyền đọc từng tầng |
| Viewer thấy panel nhưng query 403 | Datasource/backend auth | Không bypass ACL; cấp đúng quyền |
| Màu/thresholds đổi trên nhiều dashboard | Shared resource đã bị chỉnh | Xem lịch sử thay đổi và owner |
| Một dashboard chưa đổi | Tab cũ chưa reload hoặc reference đã Unlink | Refresh, kiểm tra consumer list |
| Unlink mà A vẫn bị ảnh hưởng | Chỉnh nhầm shared resource hoặc chưa save | Xác minh B là panel độc lập |
| Replace làm sai phép tính | Panel mới khác contract | So query/window/unit/thresholds |
| Library panel bị xóa nhưng consumer lỗi | Xóa khi còn reference | Khôi phục resource hoặc Replace có kiểm soát |
| Không thể sửa panel | Thiếu `library.panels:write` hoặc provisioned state | Kiểm tra quyền/resource owner |
| Dashboard externally shared bị thiếu panel | Library panels không được hỗ trợ | Dùng panel độc lập/giải pháp tương thích |
| Rất nhiều query phát sinh | Library reuse không chia sẻ results | Tối ưu queries/refresh/backend |
| Traces không mở từ panel | Tempo/trace ID/retention/derived fields | Kiểm tra target data source/correlation |
| Log panel chỉ trả của một team | Loki schema/tenant khác nhau | Tách panel theo schema hoặc chuẩn hóa logs |
| Query sai sau khi đổi metric label | Library contract cũ | Tạo version mới, migrate consumers |
| Repeating panels đổi thứ tự sau reload | Repeated copies được tái sinh | Sửa source/repeat rules, không chỉnh generated copies |
| Provisioning ghi đè UI | Source of truth chưa cập nhật | Đồng bộ nguồn as-code và redeploy |
| Dashboard JSON restore nhưng panel trống | Chỉ restore dashboard, thiếu dependencies | Restore library/data source/plugin/variables |
| Test all variables cho ra quá nhiều series | Regex All rộng, query budget vượt | Giới hạn scope hoặc chia dashboard |
| Mất links sau reuse | Dashboard đích khác variable/UID | Kiểm tra data links, context và URL encoding |

## 34. Checklist phát hành library panel

1. Tên library panel mô tả đúng service/metric/window?
2. Có owner chịu trách nhiệm thay đổi?
3. Có lý do cụ thể cần đồng bộ nhiều dashboard?
4. Các consumers dùng cùng metric semantics?
5. Query và transformations đã kiểm thử?
6. Units/thresholds/reducer được ghi rõ?
7. Cửa sổ thời gian và xử lý No data nhất quán?
8. Variables names/types/values được chuẩn hóa?
9. Multi-value và All cases đã thử?
10. Data source UID và plugin tồn tại ở các dashboard đích?
11. Metric/log labels và field schemas có khớp?
12. Không dùng tenant/environment filter thay RBAC?
13. Data links giữ đúng service/time/trace ID?
14. Folder/permissions cho library panel phù hợp?
15. Viewer có đọc dashboard, library resource, datasource?
16. Đã thử Save dashboard gốc sau Create?
17. Đã Save dashboard đích sau Add?
18. Đã reload ít nhất hai consumers sau một thử nghiệm propagation?
19. Các thay đổi behavioral có được review?
20. Có consumer list/impact map trước khi sửa/xóa?
21. Đã thử Unlink và Replace trong lab?
22. Có phương án rollback/phiên bản phù hợp?
23. Nếu dùng repeats/Auto grid, behavior đã thử đúng Grafana version?
24. Nếu xuất bản externally shared, đã tránh phụ thuộc library panel?
25. Nếu migrate/provision, library reference và resource cùng được xử lý?
26. Đã chạy smoke test sau import/restore?
27. Có query budget/cost hợp lý?
28. Dashboard không mất No data/error signals?
29. Không lộ secrets trong queries/links?
30. Người trực có hiểu đúng định nghĩa và phạm vi của panel?

## 35. Câu hỏi tự kiểm tra

**Câu 1. Library panel khác Duplicate như thế nào?**

Library panel có định nghĩa dùng chung và thay đổi được lan tới các nơi tham chiếu; Duplicate tạo một bản sao độc lập tại thời điểm copy.

**Câu 2. Khi nào nên tạo library panel?**

Khi nhiều dashboard thực sự cần cùng một định nghĩa query/visualization, đồng bộ thay đổi là mong muốn và dependencies được xác định rõ.

**Câu 3. Khi nào nên tránh?**

Khi mỗi dashboard có metric semantics, thresholds, time windows hoặc schema khác nhau.

**Câu 4. Có cần Save dashboard gốc sau khi tạo library panel?**

Có. Dashboard gốc được chuyển sang dùng library instance và cần lưu thay đổi.

**Câu 5. Library panel có tự tạo variable `service` ở dashboard B không?**

Không. Dashboard B phải cung cấp biến tương thích hoặc có cách mapping phù hợp.

**Câu 6. Hai dashboard cùng library panel có bắt buộc hiện cùng giá trị?**

Không. Variables, time range, quyền và datasource context khác nhau có thể cho kết quả khác nhau.

**Câu 7. Đổi thresholds của library panel sẽ ảnh hưởng những đâu?**

Các nơi dùng chung library definition; kiểm tra consumer list trước khi sửa.

**Câu 8. Unlink là gì?**

Tách một instance thành panel độc lập để chỉnh riêng mà không ảnh hưởng library gốc hoặc những consumer khác.

**Câu 9. Replace khác Unlink ra sao?**

Replace đổi tham chiếu từ library X sang Y; Unlink tách khỏi cơ chế shared library.

**Câu 10. Library panel có làm Prometheus chỉ chạy một query cho tất cả dashboards không?**

Không. Dùng chung definition không đồng nghĩa chia sẻ/caching query results.

**Câu 11. Có thể dùng library panel trong externally shared dashboard theo tài liệu hiện hành không?**

Không. Tính năng externally shared dashboards liệt kê library panels là không được hỗ trợ.

**Câu 12. Vì sao export dashboard JSON chưa chắc đủ để migrate library panel?**

Vì dashboard có thể chứa reference tới library resource được quản lý riêng; cần chuyển cả resource/dependencies và xác minh UID, plugin, datasource, quyền.

**Câu 13. Ba tầng quyền quan trọng là gì?**

Quyền dashboard/folder, quyền library panel resource/folder và quyền data source/backend.

**Câu 14. Có thể dùng library panel để chuẩn hóa logging schema tự động không?**

Không. Cần telemetry/schema contract thống nhất; library panel chỉ tái sử dụng định nghĩa query/hiển thị.

## 36. Tài liệu tham khảo chính thức và giới hạn phiên bản

Các đường dẫn dưới đây là nguồn tham khảo để đối chiếu với Grafana release đang vận hành:

- [Grafana — Manage library panels](https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/manage-library-panels/): tạo, thêm, sửa, Unlink, Replace, xem consumers và Delete.
- [Grafana — Panel overview](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/panel-overview/): query, transformations, panel options và phân biệt Duplicate với New library panel.
- [Grafana — Folder access control](https://grafana.com/docs/grafana/latest/administration/roles-and-permissions/folder-access-control/): RBAC và quyền trên folders.
- [Grafana — RBAC permission actions and scopes](https://grafana.com/docs/grafana/latest/administration/roles-and-permissions/access-control/custom-role-actions-scopes/): `library.panels:create/read/write/delete`.
- [Grafana — Externally shared dashboards](https://grafana.com/docs/grafana/latest/visualizations/dashboards/share-dashboards-panels/shared-dashboards/): các giới hạn, gồm library panels không được hỗ trợ.
- [Grafana — Configure repeating panels](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/configure-panel-options/): repeated panels và giới hạn generated copies.
- [Grafana — Create dashboards](https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/create-dashboard/): bố cục Custom, Auto grid và repeats.
- [Grafana — Provision Grafana](https://grafana.com/docs/grafana/latest/administration/provisioning/): dashboard provisioning, UI updates và rủi ro ghi đè từ nguồn.
- [Grafana — Dashboard data source](https://grafana.com/docs/grafana/latest/datasources/--grafana--/): data source đặc biệt và cách dùng trong dashboard (đối chiếu khả năng hỗ trợ theo phiên bản).
- [Grafana — Dashboard best practices](https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/best-practices/): quản lý dashboard sprawl, tổ chức nội dung và links.

**Lưu ý:** Các menu label, folder paths, quyền chi tiết, API schemas và migration behavior có thể khác giữa Grafana OSS, Enterprise, Cloud hoặc bản Managed của nhà cung cấp. Không coi ví dụ UID, query hoặc folder trong bài là cấu hình production có thể copy nguyên.

## 37. Tổng kết

Dùng **library panel** khi nhiều dashboard cần **cùng định nghĩa** truy vấn và trực quan hóa, các consumer cùng chia sẻ mục tiêu đo lường và đội vận hành thật sự muốn thay đổi được đồng bộ. Tạo library panel từ một panel đã kiểm chứng, chọn folder/owner rõ ràng, lưu cả dashboard gốc lẫn dashboard đích; dùng **Unlink** khi cần tách riêng và **Replace** khi chuyển consumer sang một library definition mới.

**Phạm vi hỗ trợ** phải được kiểm chứng chứ không phỏng đoán. Library panel không tự cung cấp dashboard variables, data source, quyền truy cập, backend schema, query result cache hay cơ chế export/import đồng bộ. Khi chạy trên dashboards khác, mỗi panel còn chịu tác động của time range, environment, tenant, plugins, links, rendering và provisioning riêng. Theo giới hạn Grafana hiện hành, **externally shared dashboards không hỗ trợ library panels**.

Một thư viện panel có giá trị không phải vì chứa càng nhiều panel càng tốt, mà vì mỗi tài sản dùng chung có **semantics rõ, owner cụ thể, consumer list kiểm chứng được, thay đổi có kiểm soát và đường rollback tin cậy**.
