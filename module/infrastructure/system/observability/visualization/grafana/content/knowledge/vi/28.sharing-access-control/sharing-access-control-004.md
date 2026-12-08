# Nhận diện dữ liệu thực tế còn hiện diện trong snapshot

Khi một đội vận hành muốn chia sẻ biểu đồ Grafana với đối tác hoặc người hỗ trợ bên ngoài, **snapshot** là lựa chọn hấp dẫn: người nhận có thể xem một bản tương tác tại thời điểm chụp mà không cần truy cập trực tiếp Prometheus, Loki hay Tempo. Tuy nhiên, snapshot **không phải ảnh chụp màn hình chỉ chứa pixel**. Để vẽ lại biểu đồ, snapshot có thể giữ lại các điểm dữ liệu, tên chuỗi, labels và một phần metadata trình bày. Chức năng loại bỏ query hoặc panel links **không đồng nghĩa đã ẩn danh toàn bộ dữ liệu**.

Bài thuộc chương **Chia sẻ và phân quyền** của module **OBSERVABILITY_VISUALIZATION_GRAFANA**. Module hướng dẫn thiết kế dashboard Grafana để truy vấn và trực quan hóa metrics, logs và traces từ Prometheus, Loki, Tempo hoặc các nguồn tương thích; sử dụng Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning để phân tích sự cố hệ thống. Trọng tâm bài này là **nhận diện dữ liệu thực tế còn hiện diện trong snapshot**: đối chiếu dữ liệu trước/sau khi chụp, phân biệt cấu hình đã được loại bỏ với giá trị vẫn còn nhúng, đánh giá khả năng suy luận thông tin nhạy cảm và đưa ra quy trình chia sẻ có kiểm soát.

> **Quy tắc an toàn:** Hãy xem mỗi snapshot là một **bản sao dữ liệu đã được công bố tới những người có thể mở URL**. Mặc dù Grafana cố gắng loại bỏ một số thành phần nhạy cảm như query và panel links, **giá trị dữ liệu và tên series hiển thị vẫn có thể tồn tại**. Đừng dựa vào việc ẩn legend, đóng panel, đổi màu, chỉ hiển thị Stat hoặc gỡ query để kết luận payload không còn thông tin nhạy cảm. Hãy kiểm tra **bản snapshot đã tạo** trước khi phát link.

## 1. Mục tiêu học tập

Hoàn thành bài, người học có thể:

1. Định nghĩa dashboard/panel snapshot và phân biệt với **internal link**, **externally shared live dashboard**, **PDF/PNG** và **dashboard JSON export**.
2. Giải thích vì sao snapshot cần giữ một tập dữ liệu đã truy vấn để tái tạo biểu đồ.
3. Nêu được các nhóm thông tin có thể còn trong snapshot: **numeric samples, timestamps, series names, labels, field values, text và metadata hiển thị**.
4. Phân biệt thành phần Grafana thường loại bỏ như metric/template/annotation queries và panel links với dữ liệu đã xuất hiện trong kết quả.
5. Nhận diện rủi ro lộ thông tin từ **Prometheus labels**, đặc biệt service, hostname, namespace, region, customer identifiers và các giá trị business metrics.
6. Đánh giá riêng trường hợp panel lấy dữ liệu từ **Loki logs** và **Tempo traces**, không mặc định chúng đều được snapshot hỗ trợ giống Time series.
7. Phân biệt dữ liệu đang còn trên backend với dữ liệu đã được nhúng vào snapshot và dữ liệu mới phát sinh sau thời điểm chụp.
8. Hiểu sự khác nhau giữa snapshot lưu ở **Grafana instance nội bộ** và bản đăng lên **snapshot host bên ngoài**.
9. Giải thích tại sao quyền xem dashboard/datasource/tenant hiện tại **không tự ngăn người đã nhận snapshot URL** đọc dữ liệu đã công bố.
10. Thực hiện kiểm tra bản snapshot bằng UI và developer tools với **dữ liệu lab được phép**, không chỉ xem hình ảnh bên ngoài.
11. Chọn thời hạn hết hạn, quản lý danh sách snapshots và xóa đúng nơi lưu trữ.
12. Thiết kế dashboard/chỉ số **tối thiểu hóa dữ liệu trước khi snapshot** và kiểm thử quyền truy cập.
13. Xử lý đúng tình huống đã chia sẻ snapshot có thông tin không nên công bố.
14. Áp dụng checklist phê duyệt, bài thực hành và câu hỏi tự kiểm tra cho quy trình chia sẻ.

## 2. Snapshot là gì?

Trong Grafana, **snapshot** là một bản trình bày của dashboard hoặc panel tại thời điểm tạo. Thay vì bắt người xem truy vấn lại Prometheus/Loki/Tempo với thông tin đăng nhập của người tạo, snapshot giữ dữ liệu cần thiết để dựng lại nội dung đã được chụp.

### 2.1. Luồng dữ liệu trực tiếp

~~~mermaid
flowchart LR
    U["Viewer có quyền"] --> G["Grafana dashboard"]
    G --> P["Prometheus"]
    G --> L["Loki"]
    G --> T["Tempo"]
    P --> G
    L --> G
    T --> G
    G --> V["Giá trị mới theo time range"]
~~~

Trong dashboard bình thường, khả năng đọc dữ liệu phụ thuộc người xem, datasource configuration, backend authorization, tenant và sự hiện diện của dữ liệu.

### 2.2. Luồng snapshot

~~~mermaid
flowchart TD
    B["Dashboard + queries"] --> Q["Query sources tại lúc chụp"]
    Q --> R["Kết quả dữ liệu đã trả về"]
    R --> S["Tạo snapshot<br/>cấu hình hiển thị + dữ liệu cần vẽ"]
    S --> H{"Lưu snapshot ở đâu?"}
    H --> I["Grafana instance<br/>local snapshot"]
    H --> E["External snapshot host<br/>nếu được bật"]
    I --> C["Người có thể mở URL"]
    E --> C
    C --> D["Xem dữ liệu đã nhúng<br/>không phải live query nguồn"]
~~~

Snapshot không phải kết nối mới vào hệ thống backend của người nhận. Nó **đóng gói một kết quả đã có** để hiển thị trong bối cảnh chia sẻ.

### 2.3. Đúng thời điểm chụp, không phải bản sao mọi thứ

Snapshot không đồng nghĩa:
- Bản sao toàn bộ Prometheus TSDB.
- Bản sao toàn bộ Loki log store hoặc Tempo trace store.
- Export secrets/configuration đầy đủ của datasource.
- Một dashboard sống tự làm mới cùng quyền của người xem.
- Một cơ chế phân quyền tạm thời cho hệ thống gốc.

Nó thường chỉ chứa kết quả cần tái hiện dashboard/panel được chụp. Tuy nhiên, **“chỉ” có thể vẫn là hàng nghìn điểm dữ liệu hoặc những labels nhạy cảm**.

## 3. So sánh snapshot với các hình thức chia sẻ

| Hình thức | Dữ liệu hiển thị được lấy từ đâu? | Người xem cần quyền nguồn? | Tính cập nhật |
|---|---|---|---|
| **Internal dashboard link** | Query datasource theo cơ chế Grafana hiện tại | Thường cần quyền Grafana và chính sách backend | Live theo time range |
| **Dashboard/panel snapshot** | Kết quả nhúng ở thời điểm chụp | Không cần quyền datasource gốc để đọc payload đã công bố; URL/network policy vẫn quan trọng | Tĩnh theo bản chụp |
| **Externally shared dashboard** | Cơ chế external sharing của Grafana, tùy chế độ/config | Không giống quyền internal dashboard; cần xem security scope riêng | Có thể phục vụ dữ liệu cập nhật, không mặc định là snapshot |
| **PNG/screenshot** | Pixel đã render | Người nhận file không cần quyền datasource | Hình tĩnh, khó khai thác điểm dữ liệu hơn nhưng vẫn lộ chữ/số |
| **PDF report** | Nội dung kết xuất vào file | Người nhận file không cần quyền datasource | Tĩnh theo lúc export |
| **Dashboard JSON export** | Dashboard definition, query/configuration tùy chế độ export | JSON tự nó không cần quyền để đọc; dùng query cần datasource | Không tự mang toàn bộ time-series results như snapshot |
| **Copy dashboard** | Dashboard definition mới trỏ tới datasource | Vẫn query theo quyền và backend hiện tại | Live nếu query được phép |

**Quan trọng:** Không trộn khái niệm **snapshot** với **externally shared live dashboard**. Cả hai có thể cho người ngoài tổ chức xem, nhưng cơ chế cung cấp dữ liệu, thời điểm cập nhật và phạm vi rủi ro khác nhau.

### 3.1. “Tôi không thấy nút Edit” không chứng minh dữ liệu an toàn

Snapshot thường không cho người xem chỉnh dashboard gốc. Điều này không làm các giá trị đã nhúng biến mất. Người xem vẫn có thể đọc số liệu, tên chuỗi, thời gian và các thành phần hiển thị của bản chụp.

### 3.2. “Tôi không thấy query” chỉ xác nhận một phần

Grafana công bố rằng snapshot loại bỏ các thông tin nhạy cảm **như query và panel links**. Điều đó làm giảm khả năng lộ PromQL/LogQL/TraceQL, nhưng không tự xóa giá trị query đã trả về. Một kết quả có dữ liệu bí mật vẫn là dữ liệu bí mật.

## 4. Cái gì thường bị loại bỏ khi tạo snapshot?

Theo hướng dẫn chia sẻ snapshot của Grafana, cơ chế snapshot được thiết kế để loại bỏ thông tin liên quan tới việc truy vấn và một số liên kết, đồng thời giữ lại nội dung dữ liệu cần trình bày.

| Thành phần | Kỳ vọng chung | Điều phải kiểm tra trên phiên bản thực tế |
|---|---|---|
| **Metric query/PromQL** | Được loại bỏ khỏi bản snapshot được chia sẻ | Không còn query text nhạy cảm trong payload thực |
| **Template variable query** | Được loại bỏ hoặc không hoạt động như query sống | Tên/giá trị đã chọn có còn hiển thị không |
| **Annotation query** | Được loại bỏ như query để tải thêm dữ liệu | Dữ liệu annotation đã hiện trước lúc chụp còn hay không |
| **Panel links** | Được Grafana loại bỏ theo chức năng snapshot | Không còn links chứa nội bộ domain/UID/token |
| **Datasource credentials** | Không cần được xuất để đọc dữ liệu đã nhúng | Kiểm tra tuyệt đối không có token, header, password |
| **Kết quả panel** | Cần tồn tại đủ để tái tạo hình ảnh tương tác | Còn trường dữ liệu, labels, text, timestamps gì |
| **Series names** | Có thể/được giữ để hiển thị tên chuỗi | Có chứa service, customer, host, tenant, route... không |
| **Title và các nội dung hiển thị** | Có thể vẫn hiện diện | Có tiết lộ thông tin nội bộ không |

Không nên biến bảng trên thành cam kết bất biến cho mọi plugin/phiên bản. **Hãy kiểm tra từng snapshot đã tạo**, đặc biệt khi có custom panel, transformations, bảng, text panel hoặc tín hiệu logs/traces.

### 4.1. “Đã loại bỏ query” không bằng “đã ẩn danh”

Ví dụ metric query có thể sử dụng filter:
- service = checkout.
- namespace = production-payments.
- customer tier = enterprise.
- region = eu-west-1.

Dù query bị loại bỏ, **legend hoặc data frame labels** vẫn có thể chứa các giá trị tương ứng. Người nhận có thể suy ra kiến trúc, nhóm khách hàng hoặc hiệu suất từng vùng chỉ từ kết quả.

### 4.2. “Đã loại bỏ panel links” không xóa mọi chuỗi văn bản khác

Nếu một Text panel chứa đường dẫn nội bộ, địa chỉ support, tên cluster hoặc link được viết thủ công, đừng mặc định mọi nội dung đó sẽ bị loại bỏ chỉ vì panel links chuẩn đã được strip. Hãy đọc những gì snapshot hiển thị và kiểm tra payload.

### 4.3. Không suy diễn quá mức về trường không thấy

Nếu một trường không hiển thị trong UI snapshot, nó **có thể không còn**, hoặc vẫn nằm trong dữ liệu nhận được mà visualization không cho xem trực tiếp. Cần đối chiếu payload thực tế, không đoán bằng mắt.

## 5. Nhóm dữ liệu thứ nhất: giá trị numeric và timestamps

Một panel Time series thường có:
- Các mốc thời gian.
- Giá trị đo ở mỗi mốc.
- Nhiều series.
- Field names.
- Unit/format.
- Labels hoặc series display names.

### 5.1. Ví dụ minh họa dữ liệu nhúng

Mẫu JSON dưới đây chỉ là **mô hình minh họa**, không phải cấu trúc JSON chính thức của mọi Grafana snapshot:

~~~json
{
  "panelTitle": "Checkout request rate",
  "timeRange": {
    "from": "2026-12-08T14:00:00Z",
    "to": "2026-12-08T14:05:00Z"
  },
  "series": [
    {
      "name": "checkout / prod / apac",
      "unit": "requests/s",
      "points": [
        [120.5, "2026-12-08T14:00:00Z"],
        [158.2, "2026-12-08T14:01:00Z"],
        [182.1, "2026-12-08T14:02:00Z"]
      ]
    }
  ]
}
~~~

Dù không còn PromQL, người xem vẫn biết hệ thống có service checkout, chạy ở môi trường production tại apac và có mức request rate khoảng 120–182 requests/s trong thời điểm cụ thể.

### 5.2. Điểm dữ liệu số có thể là bí mật

Ngay cả khi mọi label được đổi thành “Series A”, dữ liệu vẫn có thể phản ánh:
- Doanh thu theo phút.
- Lượng đơn hàng.
- Lưu lượng của một khách hàng.
- Số lượng tài khoản hoạt động.
- Tỷ lệ lỗi trong một vụ gián đoạn.
- Dung lượng hoặc mức sử dụng hạ tầng.

**Xóa tên không làm giá trị trở nên công khai**. Cần phân loại độ nhạy của cả số liệu và metadata.

### 5.3. Timestamps cũng tạo thông tin

Một biểu đồ có thể lộ:
- Giờ cao điểm.
- Khoảng downtime.
- Thời điểm rollout.
- Nhịp hoạt động của hệ thống.
- Thời điểm xử lý batch nghiệp vụ.

Nếu thời gian là nhạy cảm, cần điều chỉnh cửa sổ trước khi snapshot, chứ không chỉ giấu trục thời gian.

### 5.4. Snapshot không tự loại bỏ mọi data point “không nhìn thấy”

Biểu đồ chỉ vẽ một số tick/labels trên màn hình. Payload cần để vẽ có thể chứa nhiều điểm hơn số nhãn bạn nhìn thấy. **Không dùng số điểm nhìn bằng mắt để ước lượng lượng dữ liệu được chia sẻ**.

## 6. Nhóm dữ liệu thứ hai: series names và labels

Tài liệu Grafana nêu rõ **series names** thuộc nội dung có thể được giữ lại trong snapshot. Trong Prometheus, tên chuỗi thường được tạo từ metric name và labels. Chính labels là nguồn rò rỉ metadata rất phổ biến.

### 6.1. Ví dụ các label keys

| Label hoặc field | Ví dụ giả lập | Rủi ro |
|---|---|---|
| `service` | `checkout-api` | Lộ tên thành phần nội bộ |
| `namespace` | `prod-payments` | Lộ phân vùng kiến trúc |
| `instance` | `10.4.8.25:8080` | Lộ IP nội bộ và port |
| `pod` | `checkout-7bdc9d-v2t8q` | Lộ tên workload/deployment |
| `region` | `eu-central-1` | Lộ vị trí triển khai |
| `customer_id` | `customer-381` | Lộ định danh khách hàng |
| `tenant` | `enterprise-b` | Lộ phân vùng khách hàng |
| `http_route` | `/internal/settlements` | Lộ operation nội bộ |
| `version` | `2026.12.08-rc1` | Lộ phiên bản triển khai |
| `job` | `nightly-reconciliation` | Lộ lịch và loại tác vụ |
| `error_type` | `permission_denied` | Lộ đặc điểm lỗi |

Tên ví dụ là dữ liệu tổng hợp, không đại diện hệ thống thực.

### 6.2. Giấu legend không phải loại bỏ label

Trong Grafana, người tạo có thể:
- Đổi display name.
- Ẩn legend.
- Ẩn field trong bảng.
- Giới hạn số chuỗi được render.
- Dùng transformation.
- Sắp xếp, lọc và format dữ liệu.

Những thao tác đó phục vụ trình bày; **không phải mọi thao tác đều đảm bảo loại bỏ giá trị khỏi payload được tạo ra**. Nếu một label tuyệt đối không được chia sẻ, hãy loại bỏ nó ở query/data transformation đáng tin cậy rồi **kiểm chứng snapshot cuối**.

### 6.3. Chú ý các nhãn có tính định danh

`customer_id`, `user_id`, `email`, `account_id` hoặc `trace_id` có thể mang tính nhạy cảm dù nhìn như chuỗi kỹ thuật. Một snapshot cho thấy tỷ lệ lỗi của một khách hàng đơn lẻ vẫn có thể tạo rủi ro về riêng tư hoặc hợp đồng.

### 6.4. Series names có thể mang label values

Ví dụ legend template:

~~~text
{{service}} / {{namespace}} / {{instance}}
~~~

Nếu panel tạo các tên như:
- checkout / prod-payments / 10.4.8.25:8080
- payment / prod-payments / 10.4.8.31:8080

thì việc “xóa PromQL” không che được IP đã xuất hiện ngay trong series names.

## 7. Nhóm dữ liệu thứ ba: bảng và field values

Table visualization có thể hiện số liệu theo từng hàng, từng cột: service, queue, environment, error code, request path, customer tier, owner hoặc timestamp.

### 7.1. Trường hợp nhạy cảm

Ví dụ bảng trước khi chụp:

| Customer | Service | Failed orders | Last failure |
|---|---|---:|---|
| C-001 | checkout | 37 | 14:03 UTC |
| C-002 | checkout | 2 | 14:05 UTC |

Ngay cả khi query SQL hoặc PromQL đã bị loại, **định danh khách hàng, số lỗi và thời gian** có thể còn trong dữ liệu bảng được nhúng.

### 7.2. Field type và display name

Một field được đặt tên:
- `tenant_name`.
- `billing_project`.
- `database_cluster`.
- `internal_owner`.

cũng có thể tạo rò rỉ. Không chỉ đọc cell values; phải kiểm tra **headers, field names, units và display names**.

### 7.3. Transformations không phải vùng bảo mật

Một transformation chỉ ẩn cột để người đọc tập trung vào dữ liệu không tương đương chính sách tẩy thông tin. Tùy cơ chế snapshot/plugin, dữ liệu sau transform hay dữ liệu trung gian có thể khác. Kiểm tra output thực tế của snapshot.

### 7.4. Cách giảm rủi ro

Thay bảng chi tiết bằng bảng tổng hợp:
- Số request theo nhóm không nhạy cảm.
- Lỗi theo loại thay vì theo khách hàng.
- SLA summary thay vì danh sách account.
- Kết quả theo vùng rộng thay vì hostname/IP nội bộ.

Đối tượng nhận dữ liệu phải được xác định trước khi chọn mức chi tiết.

## 8. Nhóm dữ liệu thứ tư: nội dung text và metadata của dashboard

Không chỉ dữ liệu metric mới nhạy cảm. Một dashboard có thể có:

- Title: “Production settlement pipeline — internal”.
- Description chứa tên hệ thống, số ticket hoặc liên hệ đội trực.
- Text panel chứa runbook, URL nội bộ hoặc architecture notes.
- Các tag, trường tên service/region.
- Time range gắn với một incident.
- Annotation text, tùy cách lưu và cơ chế snapshot.
- Tên các field và giá trị thể hiện trong Stat/Table.

### 8.1. Dashboard title cũng là dữ liệu

Ví dụ “Bank Partner A — failed payments 13:00–14:00” tiết lộ đối tác và thời điểm sự cố, kể cả khi biểu đồ đã được làm mờ. Hãy đặt tên trung tính, phù hợp đối tượng nhận.

### 8.2. Text panel có thể tiết lộ links không thuộc panel links chuẩn

Cơ chế strip panel links không đảm bảo mọi URL do tác giả gõ trong Text panel sẽ được xóa. Nếu snapshot hiển thị các đoạn text, cần review chúng như bất kỳ nội dung công bố nào.

### 8.3. Annotation: phân biệt query và dữ liệu hiển thị

Một annotation query có thể bị loại bỏ, nhưng **không nên suy ra marker/title/text đã từng hiển thị cũng chắc chắn biến mất**. Kiểm tra snapshot đã tạo có còn marker “Deploy version X”, incident note hay annotation text hay không.

### 8.4. Dashboard variables: query khác selected value

Snapshot có thể không còn query tải giá trị cho biến, nhưng bộ lọc/tên/giá trị đã chọn trước khi chụp vẫn có thể được phản ánh trong tiêu đề, series names hoặc dữ liệu đã trả về. Không mặc định selected tenant đã hoàn toàn được ẩn.

## 9. Nhóm dữ liệu thứ năm: log contents từ Loki

Dashboard Grafana có thể sử dụng **Loki** để hiển thị logs. Nếu một visualization tương thích snapshot và nhúng log results, nội dung được hiển thị có thể bao gồm:
- Log line raw hoặc message đã parse.
- Log level.
- Timestamp.
- Service/namespace labels.
- Trace ID, request ID, span ID.
- HTTP path, status, error reason.
- Structured metadata tùy pipeline và cấu hình.

### 9.1. Ví dụ log nguy hiểm

~~~json
{
  "ts": "2026-12-08T14:05:00Z",
  "service": "checkout",
  "level": "error",
  "message": "payment rejected",
  "email": "demo-user@example.invalid",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "customer_ref": "C-001"
}
~~~

Đây là dữ liệu demo. Nếu panel thực chứa email, token, thông tin thanh toán hoặc identifier cá nhân, việc bỏ query LogQL khỏi snapshot **không** làm log line an toàn.

### 9.2. Query lọc không phải sanitizer

~~~logql
{env="prod", service="checkout"} |= "error"
~~~

Query trên chọn các dòng có từ “error”; **nó không xóa email/token** khỏi nội dung những dòng đó. Muốn chia sẻ công khai, cần tạo dữ liệu tổng hợp hoặc làm sạch tại nguồn/ở pipeline được xác minh.

### 9.3. Dùng chỉ số tổng hợp thay cho raw logs

Ví dụ nếu hợp đồng label cho phép:

~~~logql
sum by (service) (
  rate({env="demo", service=~"checkout|payment"} |= "error" [5m])
)
~~~

Kết quả là log entries/s theo service, không phải raw log lines. Dù vậy service names và số lượng log vẫn là dữ liệu cần đánh giá. Đặt tên panel rõ rằng đây là **log rate**, không phải request failure ratio.

### 9.4. Một số panel/plug-in có giới hạn snapshot

Không khẳng định mọi Logs panel hoặc custom visualization đều tạo snapshot đầy đủ. Tính tương thích có thể khác Grafana version/plugin và nơi xuất bản. Cần thử với phiên bản thực và đánh giá nội dung bản chụp thực tế.

## 10. Nhóm dữ liệu thứ sáu: traces và span metadata từ Tempo

Traces có thể tiết lộ luồng xử lý nội bộ vượt quá mức thông tin của một metric tổng hợp.

### 10.1. Những trường có thể nhạy cảm trong trace

- Service name và operation/span name.
- Thời gian span.
- HTTP route.
- Database statement hoặc table/collection name.
- Peer hostname và endpoint.
- Exception type/message.
- Business attributes.
- Trace ID/span ID.
- Các attributes chứa user ID, tenant ID hoặc request payload (nếu instrumentation ghi không an toàn).

### 10.2. Truy vấn Tempo minh họa

~~~traceql
{
  resource.service.name = "checkout"
  && duration > 500ms
}
~~~

Nếu một panel tương thích snapshot đang hiển thị trace results, cần đánh giá cụ thể **data frames/span attributes** nào còn trong bản đã chụp. Không giả định TraceQL bị loại là toàn bộ tracing data cũng không còn.

### 10.3. Một trace không phải summary an toàn

Mở một trace của request riêng lẻ có thể lộ:
- Quan hệ service-to-service.
- Phụ thuộc database.
- Lỗi theo tenant.
- Độ trễ của một giao dịch cụ thể.
- Đường đi của thông điệp nghiệp vụ.

Để truyền đạt performance tổng quát, ưu tiên **metrics được tổng hợp** thay vì snapshot giao diện trace chi tiết nếu không có quyền công bố.

### 10.4. Trace ID không phải credential nhưng vẫn có rủi ro

Trace ID thường chỉ là định danh. Tuy nhiên, nó có thể liên kết thêm log/trace trong các môi trường mà người nhận có quyền riêng, làm tăng khả năng kết hợp dữ liệu. Tránh chia sẻ ID khi không phục vụ mục đích đã được phê duyệt.

## 11. “Visible metrics” không đồng nghĩa “chỉ thứ mắt nhìn thấy”

Tài liệu Grafana dùng cụm ý nghĩa **giữ metrics hiển thị và tên series**. Khi đánh giá bảo mật, cần xem **mô hình dữ liệu đủ để render**, không chỉ ảnh screenshot.

### 11.1. Ví dụ độ phân giải và điểm dữ liệu

Panel có độ rộng 800 pixels, time range 24 giờ và query trả 1.440 mẫu mỗi series. Trục X có thể chỉ hiển thị vài chục ticks. Người xem không nhìn thấy toàn bộ numeric values bằng mắt, nhưng bản chụp có thể có nhiều giá trị để tái hiện đường cong/tooltip.

Số điểm cụ thể có thể phụ thuộc:
- Query result.
- Max data points và query step.
- Transformations.
- Cách snapshot được tạo.
- Panel/plugin.

**Không tự coi một biểu đồ nhỏ là chỉ chia sẻ vài điểm dữ liệu.**

### 11.2. Legend bị tắt

Không hiển thị legend không tự chứng minh tên series hay label đã bị loại bỏ khỏi dữ liệu nhúng.

### 11.3. Field bị ẩn bằng cấu hình

Tính năng Hide/Organize fields là công cụ trình bày; chỉ được coi là biện pháp tẩy dữ liệu sau khi đã **xác minh payload cuối không còn giá trị đó**.

### 11.4. Aggregation ở query là biện pháp tốt hơn ẩn ở UI

Nếu panel chỉ cần tổng lưu lượng theo môi trường, dùng query chỉ trả tổng theo môi trường thay vì trả từng hostname rồi giấu hostname trong legend. Dữ liệu chưa từng được gửi tới snapshot sẽ giảm diện tích rủi ro.

## 12. Snapshot lưu dữ liệu ở đâu?

Grafana hỗ trợ publish snapshot theo các lựa chọn phụ thuộc môi trường triển khai.

### 12.1. Local snapshot

Local snapshot được lưu qua **Grafana instance** hiện hành. “Local” chỉ nơi lưu/đăng, **không tự có nghĩa riêng tư**. Nếu Grafana instance hoặc snapshot endpoint có thể truy cập từ Internet, snapshot có thể được xem bởi người có đường dẫn theo chính sách host/network thực tế.

Các kiểm tra:
- Hostname snapshot.
- Reverse proxy và network exposure.
- Chính sách auth/anonymous áp dụng ở endpoint cụ thể.
- Ai có URL và khả năng truy cập host.
- Cơ chế expiry/delete của instance.

### 12.2. External snapshot

Grafana có thể cho xuất bản tới dịch vụ snapshot bên ngoài như **snapshots.raintank.io** khi lựa chọn này được hỗ trợ và cho phép. Khi đó dữ liệu cần render được gửi tới một host ngoài phạm vi backend nội bộ.

Các kiểm tra:
- Chức năng có được bật không?
- Chính sách tổ chức cho phép chuyển dữ liệu ra ngoài không?
- Host bên ngoài thuộc vùng pháp lý/chính sách dữ liệu nào?
- Đường dẫn có thể được chuyển tiếp cho người khác không?
- Thời hạn tồn tại và quyền xóa là gì?

Theo tài liệu Grafana hiện hành, tùy chọn snapshots.raintank.io **được tắt mặc định trong Grafana Cloud**, và việc xuất bản snapshot chứa **custom panels** lên host này có hạn chế. Không tìm cách bật chức năng để vượt chính sách tổ chức.

### 12.3. Hai loại host không tự liên kết vòng đời

Nếu một snapshot đã được publish bên ngoài, việc sửa/xóa dashboard gốc hoặc thay đổi backend không chắc xóa được bản sao bên ngoài. Phải quản lý snapshot ở đúng nơi đã publish và xác minh kết quả.

### 12.4. URL là một kênh công bố

Đường dẫn snapshot có thể được:
- Chuyển tiếp trong chat/email.
- Đặt trong ticket.
- Ghi trong browser history.
- Lưu trong proxy logs.
- Chụp ảnh màn hình hoặc lưu vào tài liệu.

Không xem “link khó đoán” là cơ chế bảo mật thay cho phân loại và phê duyệt dữ liệu.

## 13. Quyền Grafana/RBAC trước và sau khi tạo snapshot

### 13.1. Trước khi tạo

Người tạo snapshot có thể có quyền mở dashboard và truy vấn datasource theo vai trò. Backend có thể thực thi tenant isolation, datasource permissions hoặc RBAC.

### 13.2. Sau khi tạo

Khi kết quả đã được nhúng và link được chia sẻ, người đọc snapshot **không cần trực tiếp truy vấn backend ban đầu** để đọc những giá trị đã được công bố. Vì thế:
- Thu hồi quyền datasource của người tạo không tự xóa dữ liệu đã nhúng.
- Xóa một metric khỏi Prometheus không tự xóa bản snapshot.
- Đổi tenant policy về sau không tự loại bỏ số liệu đã chia sẻ.
- Người không có quyền dashboard gốc vẫn có thể đọc snapshot nếu có URL và có thể truy cập host snapshot.

Các cơ chế bảo vệ ở host snapshot có thể khác theo triển khai. Nhưng **đừng dựa vào RBAC backend gốc để bảo vệ dữ liệu đã chuyển thành bản sao**.

### 13.3. Chia sẻ link khác cấp quyền

Gửi internal dashboard link không tự cấp quyền xem dashboard. Gửi snapshot link có thể tạo một kênh đọc dữ liệu đã nhúng độc lập với quyền datasource gốc. Hai hành động cần quy trình phê duyệt khác nhau.

### 13.4. Bảo mật phía tạo snapshot

Cần giới hạn ai được:
- Chụp/publish snapshots.
- Publish ra external host.
- Xem danh sách và quản lý snapshots.
- Xóa snapshot.
- Xem dữ liệu cần công bố trong dashboard trước khi chụp.

Đặt quyền theo khả năng Grafana edition/version và hạ tầng thực tế; không giả định mọi instance có một permission control giống nhau.

## 14. Dữ liệu mới, dữ liệu cũ và retention

### 14.1. Snapshot không tự refresh theo backend

Nếu snapshot chụp lúc 14:05, lúc 14:15 request rate thay đổi thì snapshot cũ vẫn phản ánh dữ liệu đã chụp. Đổi query hoặc sửa dashboard sau đó không làm nó trở thành bản live mới.

### 14.2. Backend retention không xóa snapshot

Prometheus chỉ lưu dữ liệu 30 ngày; Loki 14 ngày; Tempo 7 ngày là các ví dụ chính sách khác nhau. Khi từng backend xóa dữ liệu cũ, snapshot được công bố trước đó **vẫn có thể giữ số liệu của chính thời điểm chụp** đến khi snapshot bị xóa/hết hạn.

### 14.3. Snapshot expiration

Giao diện Grafana hiện hành mô tả các lựa chọn ví dụ:
- 1 Hour.
- 1 Day.
- 1 Week.
- Never.

Tùy bản triển khai có thể thay đổi. Chọn thời hạn ngắn nhất đáp ứng mục đích và quy định tổ chức.

### 14.4. Xóa snapshot không xóa bản sao đã được nhận

Ngay cả khi host xác nhận đã xóa, người nhận có thể đã:
- Chụp màn hình.
- Tải lại kết quả.
- Lưu URL và nội dung vào tài liệu.
- Sao chép các số liệu.
- Sao lưu vào hệ thống khác.

Xóa là bước cần thiết để dừng **truy cập tại nơi host**, không phải bảo đảm tuyệt đối rằng mọi bản sao từng được xem đã biến mất.

### 14.5. Thu hồi dữ liệu là việc riêng với thu hồi quyền

Nếu nội dung đã công bố sai đối tượng, thay đổi Grafana RBAC hoặc mật khẩu datasource không đủ. Cần xử lý **snapshot copy** và đánh giá incident disclosure theo chính sách.

## 15. Ma trận rủi ro: thông tin nào nên công bố?

| Dữ liệu | Rủi ro điển hình | Gợi ý hành động |
|---|---|---|
| Tổng request rate của một dịch vụ demo | Thấp nếu hệ thống và số liệu được phép công bố | Có thể chia sẻ sau review |
| Request rate production theo giờ | Có thể lộ mức độ sử dụng và downtime | Cần phân loại và phê duyệt |
| Per-pod latency kèm hostname/IP | Lộ topology/nội bộ | Tổng hợp hoặc bỏ labels |
| Error ratio theo customer ID | Lộ tình trạng khách hàng | Không công bố công khai nếu chưa được phép |
| Log line chứa email/token | PII/secret trực tiếp | Không snapshot; redaction tại nguồn |
| Trace có DB statement hoặc URL nội bộ | Lộ chi tiết ứng dụng/hạ tầng | Dùng aggregate, không share raw trace |
| Dashboard title ghi tên đối tác bí mật | Lộ quan hệ/incident | Đổi title trước khi tạo |
| Annotation deployment nội bộ | Lộ version/time/change | Review và loại thông tin nhạy cảm |
| Metrics tổng hợp theo nhóm rộng | Có thể vẫn suy luận tải/kinh doanh | Review scope và thời gian |
| Dữ liệu test hoàn toàn tổng hợp | Rủi ro thấp hơn | Ưu tiên cho lab và demo |

**Độ nhạy phụ thuộc ngữ cảnh**, không phải một bảng phân loại tuyệt đối. Ví dụ một số liệu tổng request đã ẩn danh có thể vẫn bị coi là thông tin kinh doanh mật.

## 16. Tối thiểu hóa dữ liệu trước khi chụp

Cách giảm rủi ro hiệu quả nhất là **đừng đưa dữ liệu không cần thiết vào kết quả snapshot ngay từ đầu**.

### 16.1. Nguyên tắc tối thiểu

1. Chỉ chọn panels cần chia sẻ.
2. Chọn khoảng thời gian ngắn và có chủ đích.
3. Tính toán tổng hợp ở query/backend thay vì giữ nhiều series chi tiết.
4. Bỏ định danh khách hàng và hạ tầng khỏi kết quả.
5. Kiểm tra title, description, labels và Text panels.
6. Tránh raw logs/traces nếu mục tiêu chỉ là mô tả xu hướng.
7. Tạo dashboard riêng cho công bố ngoài tổ chức nếu cần.
8. Review dữ liệu cuối trong snapshot trước khi gửi link.

### 16.2. Query Prometheus có nguy cơ lộ hostname

Ví dụ minh họa:

~~~promql
rate(http_requests_total{env="prod"}[5m])
~~~

Query giữ nhiều labels từ từng series. Tùy kết quả, có thể còn instance, pod, route, job, customer dimension và nhiều labels khác.

### 16.3. Tổng hợp theo dimension được phép

~~~promql
sum by (service) (
  rate(http_requests_total{env="demo"}[5m])
)
~~~

Ví dụ chỉ giữ service dimension, bỏ hostname/instance khỏi output. **Vẫn cần review tên service và giá trị**. Nếu service names cũng nhạy cảm, cần tổng hợp hoặc chuyển thành nhóm được phê duyệt trước khi công bố.

### 16.4. Tổng hợp toàn bộ nếu không cần nhãn

~~~promql
sum(
  rate(http_requests_total{env="demo"}[5m])
)
~~~

Một series tổng hợp giảm số lượng dimensions hiển thị. Tuy nhiên, tổng số request vẫn là thông tin có thể nhạy cảm.

### 16.5. Không sửa dữ liệu một cách gây hiểu lầm

Không “anonymize” bằng cách cắt mất các điểm lỗi quan trọng rồi giới thiệu biểu đồ như kết quả trung thực của toàn hệ thống. Nếu dùng dữ liệu demo, ghi rõ **dữ liệu tổng hợp/mô phỏng**. Nếu bỏ chi tiết, ghi rõ phạm vi tổng hợp.

## 17. Giảm nguy cơ từ labels

### 17.1. Tên series không nên chứa customer ID

Thay vì query theo:
- `customer_id`.
- `account_id`.
- `tenant`.
- `user_id`.
- `instance`.

hãy hỏi người nhận thực sự cần dimension nào. Một dashboard hướng ra ngoài thường chỉ cần:
- Tổng toàn hệ thống.
- Nhóm dịch vụ công khai.
- Vùng rộng đã được phê duyệt.
- Trạng thái tổng hợp.

### 17.2. Khi cần phân nhóm

Ví dụ:
- Service public group A/B thay cho service name nội bộ.
- Lỗi 4xx/5xx thay cho từng route nhạy cảm.
- Ngày thay cho timestamps chi tiết nếu không cần.
- Overall SLO thay cho per-customer SLO.

Cách thay thế phải được thực thi ở **nguồn dữ liệu hoặc query trả kết quả an toàn**, không chỉ bằng cách đổi legend sau khi đã lấy dữ liệu nhạy cảm.

### 17.3. Đừng dựa vào các transformations để loại bí mật

Nếu bảng có cột secret, thao tác Hide có thể không phải là giải pháp bảo mật. Hãy tạo query hoặc view chỉ trả những cột được phép, sau đó kiểm tra actual snapshot payload.

### 17.4. Ngăn lộ trực tiếp từ log instrumentation

Redaction/sanitization ở logging pipeline giúp giảm rủi ro cả trong Loki, Explore và snapshot. Đừng đợi tới lúc chia sẻ mới cố ẩn raw token hoặc PII.

## 18. Đừng mặc định mọi loại panel giống nhau

Một dashboard có Time series, Stat, Table, Logs, Trace visualization, Text panel và custom plugins.

### 18.1. Time series

Thường cần các datapoints, timestamps, series/field names để render và tooltip. Rủi ro chính là numerical trends và labels.

### 18.2. Stat/Gauge

Người xem chỉ thấy một con số lớn, nhưng snapshot vẫn cần giá trị cuối hoặc các frame dữ liệu theo cách plugin sử dụng. Đừng mặc định có đúng một value trong payload nếu query đã trả nhiều points/series.

### 18.3. Table

Có thể mang nhiều hàng/cột và field metadata. Kiểm tra cả hidden/organized fields trên bản dữ liệu được nhúng thực tế.

### 18.4. Logs

Nếu panel tương thích, log lines và parsed fields có thể mang PII. Không giả định cơ chế strip queries tự redaction từng dòng log.

### 18.5. Traces

Nếu panel/plugin hỗ trợ việc snapshot, dữ liệu span/tree có thể chứa topology và attributes nhạy cảm. Một số visualization có thể không publish được trên external snapshot host; cần xác minh.

### 18.6. Text hoặc custom panel

Text có thể chứa URL, hostname, câu ghi chú, HTML/Markdown và các thông tin không nằm trong metric query. Custom panels có hành vi/hạn chế khác nhau; không cam kết có snapshot an toàn chỉ vì panel hiện đúng trên dashboard gốc.

## 19. Cách kiểm tra snapshot bằng giao diện

Đây là một quy trình **chỉ thực hành trên dashboard lab hoặc dữ liệu đã được phép công bố**.

### 19.1. Chuẩn bị

1. Tạo dashboard lab với dữ liệu giả.
2. Thêm panel Time series và Table có labels tổng hợp.
3. Ghi lại dữ liệu mong đợi của từng panel.
4. Đặt time range tuyệt đối rõ ràng.
5. Xác định nơi lưu local snapshot theo chính sách lab.
6. Chọn thời gian hết hạn ngắn.

### 19.2. Tạo snapshot

Theo UI Grafana hiện hành:
1. Mở dashboard.
2. Mở **Share**.
3. Chọn **Share snapshot**.
4. Đặt Snapshot name.
5. Chọn Expiration.
6. Chọn Publish snapshot tới host được phép.
7. Copy link để kiểm tra nội bộ trước khi phát hành.

Tên menu/nút có thể khác theo Grafana version và edition. Không bật external hosting nếu môi trường lab chưa được phép.

### 19.3. Kiểm tra như người nhận

1. Mở link trong browser session phù hợp với chính sách thử nghiệm.
2. Ghi lại title, time range, panel names, legends, labels, values.
3. Hover tooltip trên từng series để xem thêm điểm dữ liệu.
4. Thử các tính năng xem dữ liệu nếu snapshot UI cung cấp.
5. Kiểm tra có links, annotation text hoặc Text content nhạy cảm không.
6. Xác minh biểu đồ vẫn hiển thị dù không còn query trực tiếp tới backend.
7. **Không suy luận kết quả cho external host từ local snapshot nếu cơ chế khác nhau.**

### 19.4. Ghi kết quả review

Một phiếu review tối thiểu:

| Câu hỏi | Kết quả |
|---|---|
| Tên snapshot và nơi lưu | ... |
| Các panels có mặt | ... |
| Timestamps và số liệu có mặt | ... |
| Series names/labels hiển thị | ... |
| Query text có còn không | ... |
| Text/annotations/links còn gì | ... |
| Có dữ liệu nhạy cảm không | ... |
| Người nhận dự kiến | ... |
| Thời hạn hết hạn | ... |
| Người phê duyệt | ... |

## 20. Kiểm tra payload thay vì chỉ xem hình ảnh

Với snapshot do chính bạn tạo trong lab, có thể dùng **Developer Tools** của trình duyệt để quan sát dữ liệu được tải về. Đây là bước kiểm chứng bổ sung, không phải yêu cầu truy cập trái phép hoặc trích xuất dữ liệu của người khác.

### 20.1. Cách làm an toàn

1. Mở snapshot demo trong trình duyệt.
2. Mở Developer Tools → **Network**.
3. Reload trang.
4. Tìm response cung cấp nội dung snapshot hoặc dữ liệu dashboard.
5. Xem Response/Preview phù hợp, **không sao chép dữ liệu production ra file cá nhân**.
6. Tìm series names, labels, field names và những giá trị demo đã biết.
7. So sánh với phần thật sự được render.
8. Ghi loại trường có mặt vào phiếu review; không đưa secrets vào báo cáo.

### 20.2. Không dựa vào tên endpoint cố định

API, định dạng JSON và đường dẫn response có thể thay đổi theo Grafana version, chế độ local/external hoặc plugin. Không xây quy trình review chỉ dựa trên một key JSON hay endpoint được thấy trong một bản demo.

### 20.3. Đánh giá cả giá trị không hiện ở legend

Nếu test có một label giả `internal_host` nhưng UI chỉ hiển thị `service`, hãy kiểm tra payload có còn giá trị đó không. Nếu còn, phương pháp giấu legend là chưa đủ. Nếu không còn, ghi nhận dựa trên kiểm chứng của phiên bản đó, không suy rộng cho mọi snapshot.

### 20.4. Chỉ thực hiện trên dữ liệu được phép

Kiểm tra payload có thể làm lộ nhiều dữ liệu hơn giao diện đơn giản. Chỉ làm trong phạm vi bạn đã được giao quyền. Không dùng snapshot URL nhận được trái phép để khám phá thông tin không được cấp.

## 21. Ví dụ minh họa về dữ liệu sau khi “lược bỏ” query

Dashboard demo có query:

~~~promql
sum by (service, region) (
  rate(http_requests_total{env="demo"}[5m])
)
~~~

Dữ liệu kết quả:
- checkout / apac: 120 req/s.
- payment / apac: 75 req/s.
- checkout / eu: 60 req/s.

Tạo snapshot, query gốc có thể không còn trong bản chia sẻ, nhưng người nhận vẫn thấy **tên các series, regions và giá trị request rate**. Đó chính là nội dung snapshot phải mang để trình bày được đường biểu đồ.

### 21.1. Nếu service name là bí mật

Không đủ để đặt panel title thành “Service performance”. Phải đổi dữ liệu trả về thành nhóm không nhạy cảm hoặc xây dashboard demo với tên giả trước khi chụp.

### 21.2. Nếu chỉ muốn trình bày shape

Dùng dữ liệu mô phỏng hoặc chuẩn hóa đã được phê duyệt rồi ghi rõ “Dữ liệu minh họa”. Không giả vờ dữ liệu mô phỏng là traffic thật của production.

### 21.3. Nếu cần hỗ trợ sự cố thật

Thay vì public snapshot, cân nhắc internal dashboard link cấp theo RBAC hoặc cấp quyền có thời hạn qua hạ tầng được tổ chức cho phép. Nếu bắt buộc snapshot, chỉ chứa dữ liệu nằm trong phạm vi công bố và có phê duyệt.

## 22. Ví dụ an toàn hơn: từ bảng chi tiết sang summary

### 22.1. Bảng không phù hợp để công bố

~~~text
customer_id | service  | failed_orders | last_failure
C-001       | checkout | 37            | 14:03 UTC
C-002       | checkout | 2             | 14:05 UTC
~~~

Rủi ro: thông tin khách hàng và lỗi theo khách hàng.

### 22.2. Bảng tổng hợp

~~~text
service_group | total_failed_orders | time_window
Commerce      | 39                  | 14:00–14:10 UTC
~~~

Ngay cả bảng tổng hợp cũng cần đánh giá tính bí mật của số 39 và thời điểm. Nhưng nó không còn trực tiếp chia theo khách hàng.

### 22.3. Mô tả trung thực

Title: **Illustrative order failures — aggregated demo**.

Description: “Dữ liệu tổng hợp trong môi trường mô phỏng; không đại diện hoạt động production”. Đặt tên thật nếu dữ liệu là thật và đã được phê duyệt, không cố che bằng từ demo.

## 23. Kiểm soát time range và mật độ dữ liệu

Snapshot thường gắn với time range đã được dùng khi tạo.

### 23.1. Chọn mốc có chủ đích

- Cửa sổ ngắn thường chia sẻ ít thời gian hơn.
- Cửa sổ dài có thể lộ xu hướng nghiệp vụ và sự cố cũ.
- Một range sau giờ hành chính có thể tiết lộ hoạt động ngoài giờ.
- Timestamp chính xác có thể tương quan với public incident hoặc deploy.

### 23.2. Giảm max datapoints chưa đủ để ẩn thông tin

Giảm số datapoints có thể giảm lượng mẫu nhưng không nhất thiết giảm rủi ro nếu vẫn có một series bí mật hoặc số tổng doanh thu. Data minimization cần đánh giá **ngữ nghĩa** chứ không chỉ độ dài payload.

### 23.3. Absolute time và relative time

Khi tạo snapshot, dữ liệu phản ánh thời điểm chụp. Một relative time như Last 1h trong dashboard gốc không có nghĩa snapshot tự chạy query lại mỗi giờ. Để chia sẻ incident reproducible, ghi rõ thời gian chụp và cửa sổ dữ liệu.

### 23.4. Metrics, logs, traces có lịch lưu khác nhau

Snapshot có thể tiếp tục hiển thị metrics cũ sau khi Loki/Tempo đã purge logs/traces liên quan. Không dùng sự hiện diện của snapshot làm bằng chứng các nguồn còn dữ liệu live.

## 24. Quy trình phê duyệt trước khi phát link

Tạo snapshot là hành động **công bố một bản sao dữ liệu**. Nên có người chịu trách nhiệm xác nhận phạm vi.

### 24.1. Phiếu phê duyệt gợi ý

~~~text
Mục đích chia sẻ:
Đối tượng nhận:
Nguồn Grafana/datasource:
Thời gian dữ liệu:
Các panels/fields sẽ chia sẻ:
Mức độ phân loại dữ liệu:
Có PII/secrets/customer identifiers?:
Host snapshot (local/external):
Chính sách tổ chức cho phép host này?:
Thời hạn tự hết hạn:
Người phê duyệt:
Kế hoạch xóa và lưu dấu kiểm tra:
~~~

### 24.2. Bốn câu hỏi quan trọng

1. **Ai có thể mở URL?** Chỉ người trong mạng hay cả Internet?
2. **Dữ liệu nào nằm trong payload?** Không chỉ thứ visible trong viewport.
3. **Dữ liệu sẽ nằm ở đâu và bao lâu?** Local/external/expiry/copies.
4. **Có cách xóa và xác minh sau chia sẻ không?**

### 24.3. Không dùng public snapshot thay cho phân quyền

Nếu dữ liệu chỉ dành cho người trực nội bộ, nên dùng dashboard link và RBAC. Nếu người nhận cần quyền xem một phần dữ liệu thật, hãy dùng cơ chế cấp quyền chính thức thay vì công bố bản snapshot rộng hơn cần thiết.

### 24.4. Phê duyệt không phải kỹ thuật che dữ liệu

Một ticket có trạng thái Approved không tự bảo vệ payload. Vẫn phải review cụ thể snapshot và kiểm tra security properties trước khi phát link.

## 25. Đặt expiration và kiểm kê snapshot

### 25.1. Chọn thời gian sống tối thiểu

Nếu người nhận chỉ cần xem trong một buổi review, thời hạn 1 giờ hoặc 1 ngày có thể phù hợp hơn Never. Nếu cần hồ sơ dài hạn, phải xác định phương thức lưu trữ an toàn và chính sách retention trước khi chọn thời hạn dài.

### 25.2. Quản lý danh sách

Tài liệu Grafana hướng dẫn mở **Dashboards → Snapshots** để xem và quản lý những snapshot từ tổ chức. Tên menu có thể khác ở một số bản triển khai.

### 25.3. Kiểm kê nên gồm

- Snapshot name.
- URL/host.
- Người tạo.
- Người nhận dự kiến.
- Data classification.
- Ngày tạo.
- Hạn hết hạn.
- Owner.
- Trạng thái: Active, Expired, Deleted, Under review.

### 25.4. Snapshot hết hạn có xóa copies không?

Không. Chỉ quản lý khả năng truy cập ở nơi host theo chính sách của host; ảnh chụp màn hình, dữ liệu đã được lưu hoặc những bản sao ngoài hệ thống phải được xử lý theo quy trình khác.

## 26. Xóa snapshot đúng nơi lưu

Theo hướng dẫn hiện hành, với snapshot được quản lý trong Grafana instance:

1. Mở **Dashboards → Snapshots**.
2. Xác định snapshot dự định xóa.
3. Chọn **View** để tránh nhầm với bản panel/dashboard khác có URL tương tự.
4. Chọn hành động **Delete** theo giao diện.
5. Xác nhận xóa.
6. Mở lại link trong browser session phù hợp để xác minh host không còn phục vụ snapshot.
7. Ghi lại thời điểm, người thực hiện và kết quả xác minh.

### 26.1. External snapshot

Nếu bản đã xuất lên một external snapshot host, cần xác minh chính sách quản lý/xóa của host đó và thực hiện tại đúng nơi lưu. Không mặc định xóa dashboard gốc hay local instance có thể xóa một bản ngoài hệ thống.

### 26.2. Browser cache

Sau khi xóa, một trang đã mở có thể vẫn hiển thị từ cache hoặc trong tab đang mở. Dùng một session mới hoặc chế độ riêng tư để kiểm tra endpoint hiện phục vụ gì, nhưng không hiểu điều đó là bảo đảm xóa mọi bản sao từng được đọc.

### 26.3. Không xóa nhầm

URL panel snapshot và dashboard snapshot từ cùng nguồn có thể khá giống nhau. Xem kỹ tên, nội dung và host trước khi xóa.

## 27. Nếu lỡ chia sẻ snapshot nhạy cảm

Đây là tình huống cần xử lý theo quy trình incident/data exposure của tổ chức.

### 27.1. Hành động đầu tiên

1. Dừng chia sẻ link.
2. Xác định host snapshot, URL và snapshot ID theo thông tin quản lý.
3. Yêu cầu owner có quyền xóa snapshot ngay tại host.
4. Xác minh endpoint không còn truy cập được ở mức phù hợp.
5. Thông báo đội phụ trách bảo mật/riêng tư theo chính sách.
6. Ghi nhận loại dữ liệu đã lộ, cửa sổ thời gian và nhóm người có thể đã nhận.
7. Nếu lộ credential, kích hoạt quy trình rotate/revoke và đánh giá truy cập.
8. Kiểm tra các bản sao trong ticket/chat/report có thể thu hồi theo chính sách.

### 27.2. Không chỉ xoá dashboard gốc

Snapshot là bản dữ liệu riêng; xóa dashboard, panel hoặc metric gốc không nhất thiết xóa nội dung đã publish.

### 27.3. Không hứa xóa sạch tất cả bản sao

Kể cả sau khi host đã xóa, có thể còn screenshot, cache, tài liệu đã gửi và dữ liệu đã được người nhận trích dẫn. Báo cáo nên nói rõ **đã xác minh điều gì** và **điều gì vẫn chưa chắc chắn**.

### 27.4. Rút kinh nghiệm

- Thêm review payload trước publish.
- Hạn chế external snapshots theo tổ chức.
- Có expiry mặc định ngắn.
- Dùng dashboard demo đã tối thiểu hóa dữ liệu.
- Tránh raw logs/traces trong bản công khai.
- Phân quyền tạo và quản lý snapshots.
- Đào tạo nhận diện metadata không hiện trong screenshot.

## 28. Bài thực hành A — Nhận diện dữ liệu còn trong metrics snapshot

**Mục tiêu:** Chứng minh một snapshot có thể giữ series names và datapoints dù query không còn hiển thị.

### 28.1. Chuẩn bị dữ liệu lab

Dùng dữ liệu mô phỏng hoặc metric test đã được cấp phép, với hai series:
- service = demo-checkout, region = demo-apac.
- service = demo-payment, region = demo-eu.

Không dùng dữ liệu production trong bài thực hành.

### 28.2. Tạo panel

PromQL minh họa:

~~~promql
sum by (service, region) (
  rate(http_requests_total{env="demo"}[5m])
)
~~~

Nếu lab không có metric đó, có thể dùng một datasource test với time series giả. Chọn 15 phút dữ liệu, title rõ và legend theo service/region.

### 28.3. Tạo snapshot

1. Mở Share snapshot.
2. Chọn host được phép theo cấu hình lab.
3. Chọn expiry ngắn.
4. Publish.
5. Mở link snapshot trước khi chia sẻ ngoài lab.

### 28.4. Quan sát

- Query PromQL có còn hiển thị không?
- Tên demo-checkout và demo-payment có còn không?
- Region có còn trong legend/tooltip không?
- Các sample values và timestamps có còn không?
- Có phần nào khác ngoài data cần render không?
- Không có quyền datasource gốc thì link snapshot còn đọc được trong điều kiện mạng nào?

**Tiêu chí đạt:** Người học chỉ ra được ít nhất **tên series, giá trị numeric và timestamps** còn được xem trong bản snapshot của lab, và không nhầm “query đã bị lược bỏ” với “không còn dữ liệu”.

## 29. Bài thực hành B — Giấu legend có đủ không?

**Mục tiêu:** Phân biệt cách trình bày với loại bỏ dữ liệu.

### 29.1. Kịch bản

Panel lab có series:
- demo-checkout / demo-apac.
- demo-payment / demo-eu.

Tác giả tắt legend hoặc đặt display name chung là “Service throughput”.

### 29.2. Các bước

1. Ghi lại query gốc và labels demo.
2. Tắt legend hoặc đổi display name.
3. Chụp snapshot mới.
4. Kiểm tra UI snapshot.
5. Dùng Developer Tools trên chính snapshot lab để xem payload nếu được phép.
6. Tìm giá trị `demo-apac` hoặc `demo-eu`.
7. Ghi kết quả cụ thể: còn hay không, ở đâu.
8. Nếu còn, tạo query aggregate chỉ trả những dimensions được phép.
9. Chụp lại và kiểm tra lần nữa.

**Tiêu chí đạt:** Người học không tuyên bố một thao tác UI đã loại dữ liệu nếu chưa xác minh payload.

## 30. Bài thực hành C — So sánh internal link và snapshot

**Mục tiêu:** Hiểu quyền truy cập dữ liệu live khác với việc xem dữ liệu snapshot đã công bố.

### 30.1. Thiết lập lab

Có một dashboard demo và hai tài khoản thử:
- Account A có quyền dashboard và data source demo.
- Account B không có quyền đọc dashboard/data source demo.

Không dùng tenant hoặc tài khoản không được cấp quyền thử nghiệm.

### 30.2. Kiểm tra

1. Account A mở internal dashboard link.
2. Account B thử link đó và ghi kết quả theo chính sách.
3. Account A tạo snapshot chỉ chứa dữ liệu demo.
4. Mở snapshot link từ session B trong phạm vi network được phép.
5. So sánh khả năng xem và dữ liệu hiển thị.
6. Xác nhận snapshot không chạy live query backend từ session B.
7. Thu hồi/quản lý snapshot sau bài lab.

**Tiêu chí đạt:** Người học giải thích vì sao snapshot URL có thể cho người không có quyền dashboard gốc xem dữ liệu đã nhúng, nhưng điều này không cấp quyền query backend.

## 31. Bài thực hành D — Snapshot của bảng và nội dung text

**Mục tiêu:** Nhận diện rủi ro ngoài biểu đồ metrics.

### 31.1. Chuẩn bị

Tạo dashboard chỉ dùng **dữ liệu giả**:
- Table: customer_code, status, failed_orders.
- Text panel: tên một hệ thống demo và một đường dẫn giả.
- Time series: tổng request rate.

### 31.2. Kiểm tra

1. Tạo local snapshot với expiry ngắn.
2. Mở lại snapshot.
3. Đọc table header và mọi cell.
4. Đọc text panel và titles.
5. Kiểm tra thông tin đã nhúng trong snapshot payload nếu được phép.
6. Ghi rõ thành phần nào còn thấy sau khi query/links bị loại bỏ.
7. Thay bằng bảng aggregate không còn customer_code.
8. Tạo snapshot mới và đối chiếu.
9. Xóa cả các snapshots lab theo đúng host.

**Tiêu chí đạt:** Người học phát hiện dữ liệu nhạy cảm **có thể nằm trong title, table, text và labels**, không chỉ trong query.

## 32. Bài thực hành E — Vòng đời snapshot và xác minh xóa

**Mục tiêu:** Lập được quy trình quản lý bản chụp từ lúc tạo đến lúc gỡ.

1. Tạo snapshot **dữ liệu mô phỏng** với expiry ngắn.
2. Ghi tên, host, URL và người tạo.
3. Mở lại link khi snapshot còn hiệu lực.
4. Mở Dashboards → Snapshots theo giao diện.
5. Chọn đúng bản trong danh sách.
6. Xem trước để xác nhận không nhầm panel/dashboard snapshot.
7. Xóa bản lab hoặc để hết hạn theo bài lab.
8. Mở link trong session mới để xác minh kết quả.
9. Ghi rằng một screenshot đã được người xem lưu sẽ **không** tự biến mất sau thao tác xóa.
10. Đóng phiếu review và xóa URLs khỏi nơi công khai không cần thiết.

**Tiêu chí đạt:** Người học phân biệt được **host deletion, expiry, backend retention và dữ liệu đã sao chép**.

## 33. Troubleshooting: vì sao snapshot còn hoặc thiếu dữ liệu?

| Hiện tượng | Nguyên nhân có thể | Cách xác minh |
|---|---|---|
| Snapshot không hiển thị query nhưng biểu đồ vẫn có số | Dữ liệu đã nhúng theo thiết kế | Kiểm tra series names và datapoints |
| Legend ẩn nhưng tìm thấy hostname trong payload | Presentation không loại bỏ field | Aggregate/query lại trước khi chụp |
| Snapshot chứa tên service nội bộ | Series names/labels giữ tên | Dùng dữ liệu an toàn hoặc nhóm công khai |
| Panel Table có thông tin khách hàng | Field values được giữ | Dùng summary không có per-customer rows |
| Một điểm số cũ vẫn còn sau backend purge | Snapshot là bản sao tĩnh | Xóa snapshot tại host nếu cần |
| Đổi RBAC rồi link snapshot vẫn đọc được | Quyền datasource gốc không áp lên bản đã công bố | Thu hồi snapshot link tại host |
| Snapshot không cập nhật sau incident | Không phải live dashboard | Tạo snapshot mới nếu cần và được phép |
| Panel trống trong snapshot | Query lúc chụp trả No data, timeout hoặc plugin hạn chế | Kiểm tra nguồn và phiên bản |
| Custom panel không publish external | External snapshot host có giới hạn plugin | Kiểm tra hướng dẫn/khả năng của instance |
| Xóa dashboard gốc nhưng snapshot còn | Hai vòng đời độc lập | Xóa snapshot riêng |
| Snapshot bị xóa mà tab cũ vẫn hiển thị | Browser cache hoặc tab giữ dữ liệu | Kiểm tra endpoint từ session mới |
| Không thấy menu Share snapshot | Version, edition, RBAC hoặc policy | Kiểm tra cấu hình/role, không tự vượt quyền |
| Không thấy external host | External snapshot bị tắt/không hỗ trợ | Dùng phương án được tổ chức phê duyệt |
| Snapshot public được mở trong mạng nội bộ | Network/reverse proxy có thể giới hạn truy cập | Kiểm tra URL từ phạm vi được phép, không giả định riêng tư |
| Text panel vẫn có URL nội bộ | Nội dung text khác panel links được strip | Review/loại URL trước khi chụp |
| Annotations khác dự đoán | Snapshot giữ/loại dữ liệu tùy loại/version | Kiểm tra kết quả thực |
| Loki logs còn raw PII | Query filter không redaction log line | Loại log panel hoặc sanitize tại nguồn |
| Trace tiết lộ tên database | Span attributes có topology | Không snapshot trace raw ra ngoài |
| Snapshot payload lớn hơn ảnh nhìn thấy | Dữ liệu cần render/tooltip nhiều hơn ticks hiển thị | Kiểm tra data frames/payload |
| Người xem không mở được local URL | Không reach host hoặc endpoint bị giới hạn | Kiểm tra mạng/host/quyền theo policy |
| Expiry Never làm link tồn tại lâu | Không có hạn tự động | Chọn TTL ngắn và quản lý xóa |
| Link xuất hiện trong ticket công khai | Copy URL bị chia sẻ thứ cấp | Đánh giá data exposure, xóa tại host |

### 33.1. Trình tự kiểm tra nhanh

1. Xác nhận đây có phải **snapshot thật** hay internal/external live dashboard link.
2. Xác nhận URL host và quyền truy cập mạng.
3. Xem title, series names, labels, bảng và thời gian.
4. Kiểm tra payload của **snapshot được phép** nếu hình ảnh không đủ.
5. Đối chiếu metric query/result đã được tối thiểu hóa chưa.
6. Kiểm tra expiry và danh sách snapshot quản lý.
7. Nếu có dữ liệu nhạy cảm, ngừng chia sẻ và thực hiện quy trình gỡ/báo cáo.

## 34. Câu hỏi tự kiểm tra

**Câu 1.** Snapshot Grafana khác ảnh PNG ở điểm nào?

**Câu 2.** Grafana bỏ metric query khỏi snapshot có nghĩa dữ liệu query cũng biến mất không?

**Câu 3.** Những loại dữ liệu nào cần để render lại Time series?

**Câu 4.** Vì sao series name có thể làm lộ hostname hoặc customer ID?

**Câu 5.** Ẩn legend có đủ để bảo đảm label không còn trong snapshot không?

**Câu 6.** Một bảng hiển thị số lỗi theo khách hàng có thể lộ thông tin gì nếu snapshot được chia sẻ?

**Câu 7.** Khi chụp panel Loki chứa raw log line có email, bỏ LogQL có làm email biến mất không?

**Câu 8.** Một Tempo trace chi tiết có thể tiết lộ những thông tin gì?

**Câu 9.** Xóa dữ liệu khỏi Prometheus sau khi đã publish snapshot có làm snapshot biến mất không?

**Câu 10.** Internal dashboard link và snapshot URL có cùng yêu cầu quyền backend không?

**Câu 11.** Local snapshot có luôn riêng tư không?

**Câu 12.** Vì sao external snapshot cần xem xét data residency và chính sách tổ chức?

**Câu 13.** Chọn expiry 1 Day có đảm bảo mọi bản sao của dữ liệu sẽ bị xóa không?

**Câu 14.** Nếu chỉ cần tổng request rate, vì sao nên aggregate ở query thay vì chỉ giấu labels?

**Câu 15.** Làm sao kiểm tra dữ liệu không hiển thị trong viewport còn trong snapshot hay không?

**Câu 16.** Snapshot có tự cập nhật khi có thêm request hoặc log mới không?

**Câu 17.** Tại sao annotation queries bị strip không có nghĩa mọi annotation text đã biến mất?

**Câu 18.** Cần làm gì đầu tiên khi phát hiện snapshot có token hoặc PII đã chia sẻ?

**Câu 19.** Vì sao snapshot của một Stat panel có thể rủi ro dù chỉ thấy một số lớn?

**Câu 20.** Trước khi phát link cần xác nhận những thông tin nào?

### Gợi ý đáp án

1. Snapshot có thể nhúng dữ liệu để hiển thị tương tác; PNG chỉ là pixel đã render.
2. Không. Kết quả dữ liệu và series names có thể vẫn hiện diện.
3. Timestamps, values, series/field metadata cùng cấu hình trình bày cần thiết.
4. Vì series display name có thể được xây từ labels trong kết quả metrics.
5. Không. Phải kiểm tra payload snapshot thực tế hoặc loại label ở query từ trước.
6. Customer identifier, failures, thời điểm, tình trạng riêng của từng khách hàng.
7. Không; query bị loại không mặc nhiên sanitize nội dung log line.
8. Service topology, operation, duration, endpoints, DB và attributes nếu được ghi.
9. Không tự động; snapshot có vòng đời lưu trữ riêng.
10. Không. Snapshot có thể phục vụ dữ liệu đã nhúng mà không query backend theo quyền người xem.
11. Không. “Local” nói nơi lưu; khả năng truy cập còn phụ thuộc host/network/policy.
12. Vì data payload có thể được chuyển tới host bên ngoài, phát sinh yêu cầu phê duyệt và quản trị.
13. Không. Expiry tại host không loại các bản screenshot/copy đã nhận.
14. Dữ liệu không trả về thì giảm rủi ro; ẩn chỉ là presentation và phải kiểm tra.
15. Dùng UI, tooltips và developer tools trên snapshot lab được phép để kiểm tra response/payload.
16. Không; nó phản ánh dữ liệu đã chụp.
17. Vì annotation query và dữ liệu marker/text từng hiển thị là hai khái niệm khác nhau.
18. Dừng chia sẻ, xóa ở host, xác minh, báo đội bảo mật và xử lý credential theo chính sách.
19. Một con số tổng hợp có thể là dữ liệu kinh doanh/bảo mật nhạy cảm; payload cũng cần review.
20. Người nhận, loại dữ liệu, host, labels/values còn lại, quyền/expiry, phê duyệt và kế hoạch xóa.

## 35. Checklist an toàn trước khi chia sẻ snapshot

- [ ] Tôi xác nhận URL sẽ tạo là **snapshot**, không phải internal/live dashboard link.
- [ ] Tôi xác định chính xác người nhận và mục đích chia sẻ.
- [ ] Tôi biết snapshot sẽ được lưu **local** hay **external**.
- [ ] Tôi kiểm tra việc xuất bản ra external host có được tổ chức cho phép.
- [ ] Tôi đã phân loại dữ liệu số trong các panels, không chỉ các query.
- [ ] Tôi đã review panel titles, descriptions và Text content.
- [ ] Tôi đã review series names và mọi labels được trả về.
- [ ] Tôi đã kiểm tra hostname/IP, pod, namespace và deployment metadata.
- [ ] Tôi đã loại hoặc tổng hợp per-customer/account/user dimensions không được phép.
- [ ] Tôi đã kiểm tra bảng và field values, kể cả columns ẩn.
- [ ] Tôi không có raw logs chứa token, email, PII hoặc request payload.
- [ ] Tôi không xuất raw tracing attributes nhạy cảm ra snapshot công khai.
- [ ] Tôi đã xem annotations/markers và selected variable context.
- [ ] Tôi hiểu query và panel links có thể bị loại nhưng kết quả vẫn còn.
- [ ] Tôi không coi Hide legend như cơ chế redaction.
- [ ] Tôi đã đặt time range đúng và tối thiểu.
- [ ] Tôi biết dữ liệu không tự cập nhật theo backend.
- [ ] Tôi không dựa vào backend retention để xóa snapshot.
- [ ] Tôi hiểu URL có thể được chuyển tiếp ngoài phạm vi dự kiến.
- [ ] Tôi không dựa vào quyền dashboard gốc để bảo vệ payload snapshot.
- [ ] Tôi đã kiểm tra snapshot thực từ góc nhìn người nhận phù hợp.
- [ ] Tôi đã inspect payload với dữ liệu được phép nếu UI không đủ xác nhận.
- [ ] Tôi đã chọn expiration ngắn nhất đáp ứng mục đích.
- [ ] Tôi biết nơi quản lý và hành động xóa snapshot.
- [ ] Tôi có owner và phê duyệt trước khi chia sẻ.
- [ ] Tôi hiểu xóa host không thể xóa mọi bản sao đã được người xem lưu.
- [ ] Tôi đã ghi nhận snapshot URL, người nhận, thời hạn và kết quả review.
- [ ] Tôi đã thử trường hợp không có dữ liệu, plugin không hỗ trợ hoặc host không truy cập được.
- [ ] Tôi không bật external snapshots để vượt policy.
- [ ] Tôi đã thông báo đúng rằng dữ liệu demo hoặc aggregate không phải dữ liệu live/đầy đủ nếu điều đó đúng.

## 36. Tài liệu tham khảo chính thức

- **Grafana — Share dashboards and panels:** https://grafana.com/docs/grafana/latest/visualizations/dashboards/share-dashboards-panels/ — mô tả internal links, dashboard/panel snapshots, thành phần được loại bỏ, series/data còn hiển thị, local/external hosting, expiration và xóa.
- **Grafana Cloud — Share dashboards and panels:** https://grafana.com/docs/grafana-cloud/learn-and-build/visualizations/dashboards/share-dashboards-panels/ — giải thích cơ chế snapshot và lưu ý về external snapshot hosting.
- **Grafana — Manage dashboard links:** https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/manage-dashboard-links/ — để phân biệt liên kết điều hướng/giữ time range với snapshot.
- **Grafana — Variables:** https://grafana.com/docs/grafana/latest/visualizations/dashboards/variables/ — giải thích dashboard variable URL và lưu ý không dùng variable làm biện pháp bảo vệ dữ liệu.

Tài liệu và hành vi UI/plugin có thể thay đổi theo phiên bản. Luôn đối chiếu với **Grafana instance thực**, chính sách tổ chức và dữ liệu snapshot đã tạo, không giả định mọi môi trường có cùng chức năng.

## 37. Ghi nhớ

**Snapshot Grafana không chỉ là ảnh và không phải live dashboard.** Nó lưu đủ kết quả cần thiết để biểu diễn một dashboard/panel tại thời điểm chụp. Grafana có thể loại bỏ metric/template/annotation queries và panel links, nhưng **numeric values, timestamps, series names, labels, field contents và metadata hiển thị vẫn có thể tồn tại**. Nội dung có thể tiết lộ thông tin kỹ thuật, khách hàng, topology, sự cố hoặc hoạt động kinh doanh dù không còn câu truy vấn gốc.

**Bảo vệ bằng cách giảm dữ liệu trước khi chụp, không chỉ giấu bằng UI.** Tổng hợp tại query, tránh labels/rows nhạy cảm, không để raw logs/traces chứa PII và kiểm tra actual payload sau khi tạo. Một label ẩn khỏi legend hoặc một cột bị Hide chưa đủ là bằng chứng đã redaction. Việc publish tới host bên ngoài cần phê duyệt riêng; local snapshot không mặc định là private.

**Quản lý snapshot như bản sao dữ liệu được công bố.** Người có thể mở URL có thể đọc giá trị đã nhúng mà không cần quyền datasource gốc. Backend retention, đổi RBAC hoặc xóa dashboard không tự xóa bản snapshot. Chọn expiration phù hợp, kiểm kê host, xác minh xóa và hiểu giới hạn của việc thu hồi sau khi dữ liệu đã được xem/sao chép. Khi nhận diện chính xác **dữ liệu gì còn hiện diện, ai có thể xem, lưu ở đâu và tồn tại bao lâu**, người vận hành mới có thể chia sẻ kết quả quan sát hệ thống một cách có trách nhiệm.
