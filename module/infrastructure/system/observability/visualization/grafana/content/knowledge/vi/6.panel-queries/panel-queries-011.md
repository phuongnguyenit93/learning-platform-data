# Nhận diện tính năng lưu truy vấn hoặc ghi truy vấn phụ thuộc ấn bản

Một kỹ sư viết PromQL để tính tỷ lệ HTTP 5xx của dịch vụ `checkout`. Truy vấn chạy đúng trong **Grafana Explore**, nên kỹ sư muốn lưu lại để tuần sau dùng tiếp. Nhóm khác muốn **tái sử dụng cùng biểu thức** trên nhiều dashboard. Trong khi đó, đội vận hành muốn chạy trước một truy vấn tốn tài nguyên theo lịch và đọc kết quả đã tính để dashboard mở nhanh hơn.

Cả ba nhu cầu thường được gọi chung là “lưu truy vấn”, nhưng cơ chế thực hiện **khác nhau về nơi lưu, quyền quản lý, khả năng chia sẻ và thời điểm thực thi**. Đặc biệt, một số giao diện hoặc tính năng có tên như *Query library*, *saved queries*, *recorded queries* hay *recording rules* phụ thuộc **ấn bản (edition), phiên bản (version), cách triển khai, data source, quyền người dùng và trạng thái kích hoạt tính năng**. Không nên mặc định menu bạn nhìn thấy trong bản Grafana này cũng có trong bản khác.

Bài học thuộc chương **Truy vấn panel** của module **OBSERVABILITY_VISUALIZATION_GRAFANA**. Người học thiết kế dashboard và dùng Explore, panels, variables, transformations, liên kết giữa metrics–logs–traces từ Prometheus, Loki, Tempo hoặc nguồn tương thích; đồng thời cần hiểu phân quyền và provisioning khi đưa cấu hình vào vận hành.

Mục tiêu sau bài:

1. Phân biệt **lưu query trong dashboard**, **lịch sử truy vấn Explore**, **thư viện truy vấn dùng chung** và **truy vấn được ghi/tính trước theo lịch**.
2. Nhận biết tính năng có thể thay đổi theo **Grafana OSS, Grafana Enterprise, Grafana Cloud**, phiên bản, cấu hình và quyền.
3. Kiểm tra đúng môi trường đang dùng, không suy luận tính năng chỉ từ ảnh chụp hoặc video hướng dẫn.
4. Lưu và kiểm chứng query bằng cách **có sẵn trong hầu hết workflow dashboard**, đồng thời biết phương án thay thế khi không có query library hoặc recording feature.
5. Chọn đúng nơi quản lý truy vấn: panel, thư viện, provisioning hay **recording rule của backend**; không nhầm với cache hoặc alert rule.

## 1. Trước tiên, “lưu truy vấn” là đang muốn lưu thứ gì?

Một câu truy vấn có ít nhất bốn thành phần liên quan nhưng không đồng nghĩa:

- **Văn bản/biểu thức truy vấn:** ví dụ PromQL `sum(rate(http_server_requests_total[5m]))`.
- **Ngữ cảnh chạy:** data source UID, khoảng thời gian, biến dashboard, interval, chế độ Instant/Range và quyền truy cập.
- **Cấu hình hiển thị:** ref ID của query, loại panel, transformations, unit, thresholds và links.
- **Kết quả thực thi:** các điểm metric, dòng log hoặc trace trả về tại một thời điểm.

Có thể lưu **cấu hình và biểu thức** mà không lưu **kết quả**. Ngược lại, một recording rule tạo series metric được tính định kỳ ở backend; đó là dữ liệu mới có vòng đời riêng và không tương đương thao tác lưu một đoạn PromQL.

Ví dụ query trong panel:

```promql
sum by (service) (
  rate(
    http_server_requests_total{
      environment="production"
    }[$__rate_interval]
  )
)
```

Nếu dashboard có biến `$service` thì một panel khác có thể dùng biến đó trong query. Nhưng khi chuyển query sang dashboard mới **chưa định nghĩa biến**, câu truy vấn chứa `$service` có thể không hoạt động như kỳ vọng. Lưu văn bản query không tự mang theo toàn bộ ngữ cảnh, data source và quyền.

### 1.1. Bảng phân biệt các cơ chế

| Cơ chế | Lưu cái gì? | Khi nào thực thi? | Điểm cần chú ý |
|---|---|---|---|
| **Panel query + Save dashboard** | Query, data source tham chiếu và cấu hình panel trong dashboard | Khi panel được yêu cầu hiển thị/refresh | Không tự biến query thành đối tượng dùng chung ở mọi dashboard |
| **Explore query history** | Dấu vết các query từng chạy theo khả năng/cấu hình phiên bản | Query đã được chạy trong Explore; history không làm phát sinh kết quả mới | Khả năng giữ lịch sử, quyền và thời gian lưu có thể thay đổi |
| **Query library / saved query dùng chung** | Định nghĩa query có tên hoặc metadata để tìm và tái sử dụng, nếu môi trường hỗ trợ | Khi query được dùng để truy vấn, theo cơ chế feature | Mức chia sẻ, chỉnh sửa, đồng bộ vào panel và quyền phụ thuộc triển khai |
| **Recording rule ở Prometheus/Mimir/backend tương thích** | Biểu thức và lịch đánh giá; kết quả được ghi thành metric series mới | Theo chu kỳ evaluation của rule engine | Tạo dữ liệu vật lý/logic mới, tốn tài nguyên và phụ thuộc backend |
| **Recorded query trong sản phẩm/tính năng cụ thể** | Cơ chế ghi kết quả query theo định nghĩa của tính năng đó | Theo lịch/cơ chế riêng của tính năng | Không được đồng nhất với recording rule Prometheus; phải kiểm tra tài liệu đúng phiên bản |
| **Query/result cache** | Kết quả tạm thời của một truy vấn theo quy tắc cache | Khi cache hit thì dùng lại kết quả; cache miss mới truy vấn | Cache không đảm bảo lưu kết quả lâu dài và không tạo metric được đặt tên |
| **Alert rule** | Biểu thức đánh giá và điều kiện cảnh báo | Theo lịch alert evaluator | Mục tiêu phát hiện điều kiện và phát trạng thái/thông báo; không đồng nghĩa lưu query để dùng lại |

Một từ như **“record”** có thể ám chỉ *recording rule*, một tính năng *recorded query* của môi trường cụ thể, hoặc chỉ thao tác ghi lại lịch sử. Cần hỏi “kết quả được ghi ở đâu và ai thực thi định kỳ?” trước khi chọn cách triển khai.

## 2. Vì sao phải kiểm tra ấn bản và phiên bản Grafana?

Tên **Grafana** được dùng cho nhiều hình thức triển khai:

| Hình thức | Đặc điểm liên quan đến tính năng query |
|---|---|
| **Grafana OSS** | Có workflow dashboard và data sources; tập tính năng bổ sung phụ thuộc bản phát hành và cấu hình |
| **Grafana Enterprise** | Có thể có các tính năng theo giấy phép, edition và cấu hình; không phải mọi tính năng Enterprise đều được bật trong mọi hệ thống |
| **Grafana Cloud** | Dịch vụ được quản lý, có các khả năng và giới hạn phụ thuộc gói, vùng/rollout, chính sách tài khoản và tổ chức |
| **Grafana trong nền tảng do bên thứ ba quản lý** | Có thể bổ sung hoặc giới hạn menu, plugin, API và quyền so với một cài đặt chuẩn |

Ngoài edition, cần xét **version**, feature toggles, plugin version, loại data source, quyền tổ chức, quyền đối tượng và mô hình provisioning. Một ví dụ trên tài liệu dành cho phiên bản mới có thể không khớp tên menu hoặc không tồn tại trên môi trường bạn đang vận hành.

Không thể kết luận:

- “Tôi có Grafana Enterprise nên mọi loại *query library* hoặc *recorded query* đều khả dụng”.
- “Tôi thấy nút Save trong Explore nên truy vấn đã được chia sẻ cho mọi người”.
- “Không thấy menu Recording rules nghĩa là Prometheus không hỗ trợ recording rules”.
- “Một người admin dùng được tính năng nên viewer cũng có cùng quyền”.

**Tính năng có tồn tại, tính năng được bật và người dùng được phép sử dụng** là ba câu hỏi riêng.

### 2.1. Quy trình xác nhận một tính năng trong môi trường thật

1. **Ghi rõ môi trường:** Grafana OSS/Enterprise/Cloud/managed; phiên bản đang chạy; tổ chức (organization) và instance đang truy cập.
2. **Ghi rõ nhu cầu:** lưu để quay lại dùng, chia sẻ trong nhóm, quản lý như mã nguồn hay tính toán trước kết quả.
3. **Kiểm tra UI đúng ngữ cảnh:** Explore, panel query editor, danh mục kết nối hoặc vùng quản trị/alerting theo phiên bản. Đừng đoán có menu dựa vào hướng dẫn của bản khác.
4. **Đối chiếu tài liệu đúng version và edition**, bao gồm yêu cầu license/plan, feature flag, quyền và phạm vi hỗ trợ của data source. Nếu tổ chức quản lý tập trung, xác nhận với quản trị viên.
5. **Thử bằng tài khoản thực tế** cần dùng tính năng: có thể xem, tạo, sửa, chia sẻ, xóa hoặc xuất đối tượng không?
6. **Thử readback:** lưu query, tải lại trang, mở bằng người dùng mục tiêu và kiểm tra kết quả thực. Với ghi theo lịch, kiểm tra cả kết quả do rule tạo ra trong backend.

Khi lập bảng tương thích, nên ghi:

| Trường kiểm tra | Giá trị mẫu cần điền |
|---|---|
| Instance | URL hoặc tên instance nội bộ |
| Edition / version | Theo thông tin About hoặc do admin xác nhận |
| Plan/license/feature flag | Thông tin đã được cấp quyền xem; không suy đoán |
| User role | Viewer, Editor, Admin hoặc quyền RBAC cụ thể |
| Data source và UID | Prometheus/Loki/Tempo và UID tương ứng |
| Tên tính năng | Tên xuất hiện trong UI hoặc tài liệu đúng version |
| Trạng thái | **Khả dụng / Không khả dụng / Chưa xác minh** |
| Bằng chứng | Thao tác UI, kết quả Save/readback, quyền truy cập |
| Phương án thay thế | Dashboard panel, mã nguồn cấu hình, backend rule |

Nếu chưa có bằng chứng, đánh dấu **Chưa xác minh**, không tự ghi “Có” hoặc “Không” vào một bảng tính năng của tất cả các edition.

## 3. Lưu truy vấn trong panel: nền tảng cần nắm chắc

Đây là workflow thông dụng: query là một phần cấu hình **panel** nằm trong **dashboard**. Người tạo panel chọn data source, viết query, chọn visualization, rồi **lưu dashboard**.

### 3.1. Ví dụ lưu PromQL vào panel Time series

Giả sử Prometheus có metric `http_server_requests_total` với nhãn `service`. Muốn xem request/giây cho dịch vụ đã chọn:

```promql
sum(
  rate(
    http_server_requests_total{
      service=~"$service"
    }[$__rate_interval]
  )
)
```

Ở đây:

- `$service` là biến dashboard **phải được cấu hình trước**; toán tử regex `=~` phù hợp khi biến có chế độ nhiều giá trị hoặc *All* được thiết lập tương ứng.
- `$__rate_interval` là macro Grafana dùng trong ngữ cảnh Prometheus, không phải cú pháp PromQL dùng nguyên văn khi chạy trực tiếp trong giao diện Prometheus.
- Metric và label chỉ là ví dụ; cần thay bằng dữ liệu thật của môi trường.
- Query trả tốc độ request/giây **nếu metric là counter hợp lệ**. Đơn vị panel cần phù hợp.

Quy trình:

1. Mở dashboard có quyền chỉnh sửa, tạo panel và chọn Prometheus data source phù hợp.
2. Nhập PromQL trong query editor; chọn **Range** khi cần xu hướng theo thời gian.
3. Xác nhận **Query inspector/Explore** trả chuỗi số đúng time range và biến.
4. Chọn **Time series**, đặt đơn vị và tên panel có ngữ nghĩa.
5. Áp dụng cập nhật panel nếu UI có bước **Apply**.
6. **Save dashboard**; lưu tên, UID và vị trí folder theo quy trình nhóm.
7. Tải lại dashboard và kiểm tra query còn nguyên, người xem mục tiêu vẫn xem được.

**Nhấn Apply trong panel editor chưa chắc đã lưu vĩnh viễn dashboard.** Phải kiểm tra thao tác Save ở cấp dashboard của phiên bản đang dùng.

### 3.2. Cấu hình panel thường lưu gì?

Trong cấu trúc dashboard JSON, phần query target có thể bao gồm `refId`, tham chiếu data source, biểu thức và các tùy chọn query. Ví dụ **trích đoạn khái niệm** (không phải JSON dashboard hoàn chỉnh để import):

```json
{
  "title": "Checkout requests per second",
  "type": "timeseries",
  "datasource": {
    "type": "prometheus",
    "uid": "prometheus-production"
  },
  "targets": [
    {
      "refId": "A",
      "expr": "sum(rate(http_server_requests_total{service=\"checkout\"}[5m]))"
    }
  ]
}
```

Điểm cần ghi nhớ:

- **`refId`** giúp phân biệt query `A`, `B` trong một panel; nó không phải mã định danh toàn cục của truy vấn.
- **Data source UID** cần tồn tại/được ánh xạ hợp lệ sau khi chuyển môi trường.
- JSON dashboard chứa **định nghĩa** query, không phải toàn bộ các series đã tính tại thời điểm Save.
- Nếu sao chép một panel sang hai dashboard rồi sửa query ở một nơi, **không nên giả định** bản sao tự cập nhật. Cơ chế đồng bộ chia sẻ chỉ có khi tính năng hoặc quy trình quản lý thực sự hỗ trợ và được cấu hình.

### 3.3. Lưu query trong panel có đủ cho mọi tình huống không?

Đủ khi một nhóm cần tái mở dashboard và các query chỉ phục vụ những panel nhất định. Chưa đủ khi nhóm cần:

- Tìm truy vấn có tên theo danh mục chung độc lập với dashboard.
- Quản lý phiên bản của một truy vấn được tham chiếu từ nhiều nơi.
- Chạy trước truy vấn rất nặng và lưu kết quả theo lịch.
- Bảo đảm thay đổi query đồng bộ trên hàng chục panel, có quy trình review.

Những nhu cầu đó cần xem xét query library, quản lý cấu hình bằng mã nguồn hoặc recording rules tương ứng **nếu môi trường hỗ trợ**.

## 4. Explore query history không đồng nghĩa thư viện dùng chung

**Explore** giúp thử PromQL, LogQL, TraceQL và đối chiếu dữ liệu trước khi đưa vào dashboard. Một số phiên bản có giao diện lịch sử query hoặc hành động lưu truy vấn, nhưng **tên, nơi lưu, phạm vi chia sẻ và khả năng duy trì** có thể khác nhau.

Phân biệt ba thao tác:

| Thao tác | Kết quả mong muốn | Điều phải tự kiểm chứng |
|---|---|---|
| **Chạy query trong Explore** | Xem kết quả ngay để điều tra | Có dữ liệu, quyền backend, time range |
| **Mở query history** | Tìm lại lệnh từng chạy (nếu tính năng có) | Lịch sử thuộc user/session/tổ chức nào, retention và khả năng chia sẻ |
| **Lưu query có tên vào library** | Truy vấn có thể được tìm và dùng lại bởi đối tượng được cấp quyền | Query được lưu vào đâu, ai xem/sửa, cách đưa vào panel |

Không dùng **History** làm kho định nghĩa truy vấn chuẩn dài hạn khi chưa xác nhận cách lưu, phạm vi và vòng đời. Lịch sử hữu ích để gợi lại câu query khi điều tra; một truy vấn quan trọng dùng trong dashboard nên được đưa vào panel đã lưu hoặc nơi quản lý cấu hình được đội thống nhất.

### 4.1. Khi Explore có nút Save nhưng kết quả không như kỳ vọng

Hãy xác định hành động Save đang lưu **đối tượng nào**:

- Một query history entry?
- Một đối tượng trong query library?
- Một snapshot/link đến Explore với query và time range?
- Một panel/dashboard được tạo từ Explore?

Cần mở lại kết quả đã lưu, thử sau reload và thử với tài khoản khác theo quyền. Không thể coi bốn hành động trên là tương đương chỉ vì UI cùng xuất hiện chữ “Save”.

## 5. Query library: khi cần tìm và tái sử dụng truy vấn

**Query library** hoặc tính năng tương tự cho phép tổ chức các định nghĩa query có thể tìm lại và dùng lại theo phạm vi hỗ trợ của sản phẩm. Tuy nhiên, **khả năng hiện diện, quyền truy cập, cách đồng bộ query vào panel và data source được hỗ trợ phụ thuộc edition/version/plan**.

Nếu môi trường có query library, quy trình học nên là:

1. Viết và chạy query trong Explore hoặc panel query editor để xác nhận dữ liệu thật.
2. Tìm hành động tạo/lưu query vào thư viện theo giao diện đúng phiên bản.
3. Đặt tên nói rõ ý nghĩa, ví dụ `checkout / http-5xx-rate / production`; thêm mô tả, đơn vị, nguồn dữ liệu, labels và biến nếu tính năng cho phép.
4. Lưu query; mở lại từ thư viện và kiểm tra data source, expression, biến, time range, permission.
5. Chèn/tái sử dụng trong panel khác; sửa query nguồn rồi **thử có hoặc không có cơ chế đồng bộ thay đổi**. Chỉ dựa vào kết quả quan sát hoặc tài liệu đúng bản.
6. Xác minh khả năng truy cập của nhóm dùng chung và cách sao lưu/migration đối tượng thư viện.

### 5.1. Cảnh báo về “tái sử dụng” và “đồng bộ”

**Tái sử dụng** có thể chỉ là *sao chép nội dung query từ library vào panel*. **Đồng bộ** nghĩa là sửa định nghĩa gốc làm các nơi tiêu thụ cập nhật theo cơ chế cụ thể. Không phải mọi thư viện đều cam kết đồng bộ tự động.

Khi quyết định dùng library, cần làm rõ:

- Panel giữ **tham chiếu** đến query thư viện hay lưu **một bản sao**?
- Sửa query trong library có tác động ngay đến panel đã dùng không?
- Có xem được người tạo/sửa, phiên bản thay đổi hoặc cách rollback không?
- Nếu query chứa biến `$service`, dashboard nhận query phải định nghĩa biến đó như thế nào?
- Thư viện có dùng được với cả Prometheus, Loki, Tempo và mọi chế độ query mong muốn không?
- Có API/export/provisioning phù hợp để đưa query library sang môi trường khác không?

Nếu câu trả lời chưa được xác minh, hãy ghi **phụ thuộc tính năng**. Có thể dùng dashboard/panel hoặc mã nguồn quản lý tập trung làm phương án thay thế đã biết.

### 5.2. Ví dụ lưu truy vấn Loki

Giả sử muốn tái sử dụng truy vấn tìm log checkout lỗi:

```logql
{service_name="checkout"} |= "timeout"
```

Một query library (nếu có và hỗ trợ Loki) có thể lưu **biểu thức và metadata** cho truy vấn này. Nhưng nó **không lưu toàn bộ log lines** đã xem, không làm log còn lâu hơn retention của Loki, và không khiến những log chưa ingest tự xuất hiện.

Muốn thay một service động, cần dùng biến hoặc tham số được tính năng hỗ trợ và xác nhận nhãn log thực. Nhãn Prometheus `service` không tự động ánh xạ thành `service_name` ở Loki.

### 5.3. Ví dụ với Tempo

Trong Explore với Tempo, có thể tìm trace theo ID hoặc bằng TraceQL, ví dụ:

```traceql
{ resource.service.name = "checkout" }
```

Lưu lại định nghĩa tìm kiếm **khác** với lưu trace đã tìm thấy. Trace vẫn phụ thuộc retention, sampling và quyền ở Tempo. Nếu một cơ chế query library trong phiên bản đang dùng không hỗ trợ loại query/Tempo data source mong muốn, có thể lưu liên kết, dashboard và tài liệu query theo quy trình nhóm mà không giả định tính năng chung hoạt động cho mọi plugin.

## 6. Recording rules: “ghi kết quả truy vấn” theo lịch là việc khác

Một **recording rule** của Prometheus hoặc backend metrics tương thích đánh giá biểu thức theo chu kỳ và **ghi kết quả thành một metric/series mới**. Dashboard đọc series đã tính trước, thay vì lặp lại toàn bộ biểu thức nặng ở mỗi lần refresh.

Ví dụ nhiều dashboard cần lưu lượng request/giây theo `service` và `environment`. Nếu tính từ hàng nghìn counter series mỗi lần mở dashboard, đội có thể dùng recording rule để tổng hợp trước.

```mermaid
flowchart LR
    M["Metrics gốc trong backend"] --> E["Rule evaluator\nđánh giá theo interval"]
    R["Recording rule\nPromQL + tên metric"] --> E
    E --> W["Series tổng hợp được ghi"]
    W --> Q["Grafana panel query"]
    Q --> V["Time series / Stat"]
```

### 6.1. Ví dụ Prometheus recording rules

Ví dụ YAML cho **rule file của Prometheus**, không phải file cấu hình panel hay data source của Grafana:

```yaml
groups:
  - name: checkout-dashboard
    interval: 30s
    rules:
      - record: service:http_requests:rate5m
        expr: |
          sum by (service, environment) (
            rate(http_server_requests_total[5m])
          )
      - record: service:http_5xx_requests:rate5m
        expr: |
          sum by (service, environment) (
            rate(http_server_requests_total{status=~"5.."}[5m])
          )
```

Tính khả thi phụ thuộc vào tên metric, nhãn, tần suất scrape và cách quản lý rule của hệ thống thực tế. Rule cần được **nạp vào đúng rule evaluator/backend**; việc dán YAML này vào phần dashboard JSON sẽ không làm rule chạy.

Khi hai recording rules đã chạy và series có dữ liệu, panel có thể truy vấn:

```promql
service:http_requests:rate5m{
  service="checkout",
  environment="production"
}
```

Để tính tỷ lệ HTTP 5xx:

```promql
100 *
service:http_5xx_requests:rate5m{
  service="checkout",
  environment="production"
}
/
service:http_requests:rate5m{
  service="checkout",
  environment="production"
}
```

Kết quả có thể trở thành phần trăm nếu các metric và nhãn được thiết kế đúng. **Chú ý:** series 5xx có thể vắng mặt khi không có lỗi, mẫu số có thể vắng mặt hoặc bằng 0 khi không có traffic. Trường hợp này cần quy định riêng cách biểu diễn số 0 và *No data*; không tự khẳng định mọi trường hợp đều trả 0%.

### 6.2. Vì sao rule không dùng macro Grafana?

Trong panel bạn có thể thấy `$__rate_interval`, `$service` và `$__interval`. Đây là những biến/macro được Grafana xử lý theo ngữ cảnh dashboard hoặc query.

Recording rule chạy **độc lập với người mở dashboard**. Rule engine không biết người đang xem chọn `$service` gì hoặc chiều rộng biểu đồ là bao nhiêu, nên cần biểu thức PromQL hợp lệ với thời gian cố định phù hợp, chẳng hạn `[5m]`. Kết quả có thể giữ nhãn `service` để **panel lọc sau**, nhưng rule không dùng nguyên văn dashboard variable.

### 6.3. Những đánh đổi của recording rules

| Lợi ích | Chi phí hoặc giới hạn |
|---|---|
| Dashboard query đơn giản và có thể nhanh hơn | Rule evaluator phải chạy theo lịch và ghi series mới |
| Chuẩn hóa cách tính của nhiều dashboard | Thay đổi logic rule ảnh hưởng mọi nơi sử dụng series đó |
| Giảm lặp biểu thức phức tạp ở panel | Có độ trễ do evaluation interval và pipeline |
| Giữ aggregation theo các labels đã chọn | Có thể mất chi tiết không được giữ sau tổng hợp |
| Kết quả có vòng đời lưu trữ riêng theo backend | Không tự backfill dữ liệu cũ; phụ thuộc retention và cấu hình |

Cần theo dõi lỗi rule evaluation, số series đầu ra, cardinality, latency và việc cập nhật/deploy rule. Một recording rule tạo metric tổng hợp mới có thể **không có dữ liệu ở khoảng thời gian trước khi rule bắt đầu chạy**, trừ khi có quy trình backfill riêng.

### 6.4. Cách quản lý recording rule thay đổi theo hệ thống

Một số tổ chức quản lý recording rules **trực tiếp tại Prometheus**, qua hệ thống Prometheus-compatible/Mimir hoặc qua cơ chế Grafana-managed/ruler integration nếu phiên bản và data source hỗ trợ. Vị trí menu, API, quyền và nơi lưu kết quả **không giống nhau trong mọi môi trường**.

Để xác minh:

1. Xác định rule **được đánh giá ở đâu**: Prometheus, backend khác hay một dịch vụ của Grafana.
2. Xác định metric đầu ra **được ghi vào đâu** và Grafana query qua data source nào.
3. Kiểm tra quyền tạo/sửa rule, khả năng reload/deploy và trạng thái đánh giá.
4. Thử query trực tiếp **tên series mới** trong Explore sau khi rule đã chạy.
5. Ghi rõ cadence, nhãn đầu ra, thời gian giữ dữ liệu và phương án rollback.

Nếu môi trường không có giao diện tạo recording rule trong Grafana, điều đó **không chứng minh backend không hỗ trợ recording rules**. Có thể cần cấu hình tại hệ thống backend theo quy trình được phép.

## 7. Không đồng nhất “recorded queries”, recording rules, cache và alerting

Đây là phần đặc biệt dễ gây nhầm khi đọc tài liệu hoặc ảnh chụp của một phiên bản khác.

### 7.1. “Recorded queries” theo tên tính năng sản phẩm

Trong một số bản/tính năng Grafana hoặc sản phẩm liên quan, thuật ngữ **recorded queries** có thể chỉ một cơ chế ghi kết quả truy vấn theo lịch và cho phép truy vấn kết quả đã tính. Tên gọi hoặc quyền truy cập có thể thay đổi theo edition/version hoặc trạng thái hỗ trợ của dịch vụ.

Để đánh giá đúng một tính năng mang tên này, cần tra tài liệu **đúng phiên bản, đúng edition và đúng data source** rồi trả lời:

- Tính năng đó có đang được hỗ trợ/bật trong instance này không?
- Query nguồn thuộc loại nào, backend nào có thể dùng?
- Lịch chạy, nơi lưu kết quả và retention được cấu hình ở đâu?
- Có tạo ra metric có tên mới hay đối tượng kết quả dạng khác?
- Ai được quản lý? Chi phí, quota và giới hạn là gì?

**Không đưa một hướng dẫn “Recorded queries” của phiên bản khác vào môi trường hiện tại mà chưa kiểm tra.** Nếu không xác minh được tính năng ấy, vẫn có thể triển khai aggregation tại Prometheus/backend hoặc lưu biểu thức trong dashboard theo nhu cầu.

### 7.2. Cache giảm truy vấn lặp nhưng không phải kho query

Query caching (nếu được backend/gateway/Grafana triển khai và cấp phép phù hợp) có thể trả lại kết quả còn hợp lệ của một truy vấn trước đó để giảm thời gian phản hồi. Tuy nhiên:

- Cache không bảo đảm kết quả được lưu lâu dài.
- Cache miss, hết hạn hoặc thay đổi tham số có thể dẫn đến truy vấn mới.
- Cache không tự biến query thành series metrics mới có tên.
- Việc cache kết quả theo thời gian/tenant/nhãn cần được cấu hình đúng và kiểm chứng.

**Mở panel nhanh hơn chưa đủ chứng minh đã có recording rule**; cũng có thể do cache, query tối ưu, data source mới hoặc độ phân giải khác.

### 7.3. Alert rules và recording rules không giống nhau

Một alert rule đánh giá điều kiện như “tỷ lệ 5xx vượt 5% trong thời gian yêu cầu” để tạo trạng thái alert và gửi thông báo theo chính sách. Recording rule tạo series dữ liệu tính trước cho truy vấn và có thể được alert rule sử dụng.

Một số hệ thống quản lý quy tắc qua các giao diện gần nhau; vì thế phải kiểm tra **loại rule và output**. **Threshold màu đỏ trong panel** không phải alert, cũng không phải recording rule.

## 8. Những bẫy khi tái sử dụng query ở nhiều dashboard

### 8.1. Biến dashboard chưa tồn tại

Query dùng:

```promql
sum by (service) (
  rate(http_server_requests_total{
    service=~"$service",
    environment="$environment"
  }[$__rate_interval])
)
```

Khi tái sử dụng vào dashboard mới, cần kiểm tra biến `service` và `environment` có được tạo chưa, mặc định và cách multi-select/*All* có khớp cách lọc không. Biến chưa được định nghĩa hoặc giá trị không tương thích khiến query có thể trả trống dù backend có dữ liệu.

### 8.2. Data source UID đổi giữa môi trường

Query hoặc dashboard được lưu với UID `prometheus-production` nhưng instance staging dùng UID `prometheus-staging`. Import dashboard có thể không tìm thấy data source hoặc tham chiếu nhầm nguồn. Cần chuẩn hóa UID/mapping và kiểm tra provisioning khi triển khai nhiều môi trường.

### 8.3. Time range và interval đổi kết quả

Một query dùng `rate(...[$__rate_interval])` chịu ảnh hưởng bởi thời gian và resolution trong Grafana. Khi chạy lại query trong Explore với chế độ Instant hoặc khoảng thời gian khác, không thể so sánh số liệu như thể mọi điều kiện đã giống nhau.

Trong recording rule, window cố định `[5m]` và evaluation interval cố định có thể cho kết quả khác query panel dùng macro Grafana ở độ phân giải khác. Điều này **không tự chứng minh một bên sai**, nhưng phải ghi rõ cửa sổ tính và ý nghĩa số liệu.

### 8.4. Nhãn dịch vụ giữa Prometheus, Loki, Tempo không tương đồng

Prometheus có thể dùng `service`, Loki dùng `service_name`, Tempo dùng `resource.service.name`. Việc lưu truy vấn dùng chung không đồng nghĩa tự ánh xạ nhãn khi chuyển data source. Nếu làm dashboard điều tra sự cố, cấu hình **data links, derived fields, trace ID** và ánh xạ nhãn phải được kiểm tra riêng.

### 8.5. Dữ liệu có thể thay đổi sau khi Save

Lưu query không cố định đầu ra. Metrics có thể khác theo thời gian, logs hết retention, trace bị sampling hoặc đã bị xóa khỏi Tempo. Nếu nghiệp vụ cần **lưu bằng chứng sự cố**, hãy dùng cơ chế xuất/báo cáo/snapshot được phê duyệt phù hợp với quyền và chính sách lưu trữ; đừng coi query library là kho lưu dữ liệu quan sát.

## 9. Bảo mật, quyền sở hữu và provisioning

Một truy vấn có thể làm lộ tên service, cluster, nhãn nội bộ hoặc nội dung logs. Vì thế cần quản lý truy cập ở nhiều lớp:

- **Quyền dashboard/panel:** ai xem, sửa, xuất dashboard.
- **Quyền data source:** ai có thể truy vấn metrics/logs/traces hoặc cấu hình kết nối, tùy khả năng RBAC/edition.
- **Quyền query library/recorded query:** nếu tính năng hiện diện, ai tạo, đọc, chia sẻ và xóa đối tượng.
- **Quyền backend/rule evaluator:** token/tenant nào truy vấn dữ liệu hoặc tạo metric recording rule.
- **Quyền provisioning/version control:** ai sửa file dashboard, rule và triển khai thay đổi.

Không đưa API token, mật khẩu, bearer token hoặc khóa tenant nhạy cảm vào câu query được chia sẻ, dashboard JSON hay tài liệu thực hành. Dùng cấu hình data source và cơ chế quản lý secrets của tổ chức.

### 9.1. Quản lý query qua version control

Khi tính năng thư viện không có hoặc chưa phù hợp với quy trình review, tổ chức có thể lưu **dashboard definitions** và **recording rule definitions** trong repository/IaC rồi triển khai qua provisioning hoặc API được hỗ trợ.

Điều cần quản lý:

| Đối tượng | Nguồn sự thật có thể chọn | Kiểm chứng sau triển khai |
|---|---|---|
| Query trong panel | Dashboard JSON/provisioning/IaC | Dashboard mở được, query đúng, UID data source hợp lệ |
| Variables, panels, transformations | Dashboard definition | Giá trị biến và hiển thị đúng sau reload |
| Recording rules | File/rule API của backend hoặc công cụ quản lý rule hỗ trợ | Rule ở trạng thái đánh giá hợp lệ, metric đầu ra có series |
| Query library (nếu có) | Khả năng export/API của tính năng, nếu được hỗ trợ | Đối tượng đã lưu, quyền và cơ chế tham chiếu đúng |
| Credentials | Secret store và cấu hình bảo mật | Truy vấn được bằng quyền mục tiêu, secret không nằm trong dashboard |

**Provisioning dashboard không mặc nhiên đồng nghĩa provisioning mọi đối tượng của query library.** Mỗi loại đối tượng có vòng đời và khả năng API/automation riêng. Cần xác minh theo phiên bản thực tế.

## 10. Ví dụ quyết định: nên lưu query bằng cách nào?

Giả sử nhóm vận hành `checkout` có ba yêu cầu:

**Nhu cầu A — Một người trực cần quay lại query LogQL tuần sau.**  
Có thể kiểm tra Query history/saved query trong Explore của phiên bản đang dùng. Để chia sẻ ổn định với nhóm, nếu Query library được hỗ trợ thì lưu query có tên và thử quyền; nếu không, lưu vào panel/dashboard điều tra hoặc tài liệu version-controlled theo quy trình nhóm. Không dựa vào history cá nhân để đảm bảo người khác luôn thấy.

**Nhu cầu B — Ba dashboard đều phải dùng cùng công thức tỷ lệ HTTP 5xx.**  
Lưu/copy query trong từng panel là cách thực hiện được nhưng có nguy cơ lệch phiên bản. Nếu Query library hỗ trợ loại query và cơ chế đồng bộ phù hợp, cân nhắc thư viện. Nếu chưa, chuẩn hóa dashboard/rule definitions trong version control và review thay đổi. Ghi rõ metric, labels, mẫu số và cửa sổ tính.

**Nhu cầu C — Hàng chục panel cùng chạy phép tổng hợp tốn tài nguyên trên nhiều series.**  
Cân nhắc recording rules ở backend metrics nếu có rule evaluator, quyền và ngân sách tài nguyên. Kiểm tra kết quả đánh giá theo chu kỳ, thời điểm series bắt đầu tồn tại và cách Grafana đọc metric mới. Cache có thể là bổ sung nhưng không thay thế việc quản lý công thức và vòng đời series khi cần tính trước lâu dài.

### 10.1. Ma trận lựa chọn nhanh

| Tình huống | Hướng chính | Cần kiểm tra |
|---|---|---|
| Muốn dashboard giữ nguyên truy vấn sau reload | **Save dashboard** chứa panel query | Quyền Save, UID và trạng thái sau reload |
| Muốn tìm lại query vừa chạy | **Explore history**, nếu hiện diện | Phạm vi, retention và truy cập |
| Muốn truy vấn chuẩn có tên và tái sử dụng | **Query library**, nếu được hỗ trợ | Edition/version, vai trò, data source, đồng bộ/copy |
| Muốn tránh lặp truy vấn nặng để vẽ metrics | **Recording rule** tại backend thích hợp | Rule evaluator, chi phí, nhãn, storage, evaluation lag |
| Muốn kết quả lặp lại nhanh hơn | **Cache** nếu môi trường có và phù hợp | TTL, key, tenant, độ tươi dữ liệu |
| Muốn cảnh báo khi số liệu vượt ngưỡng | **Alert rule** | Điều kiện, evaluation, contact point, phân quyền |
| Muốn triển khai dashboard giống nhau ở nhiều môi trường | **Provisioning/IaC** | UID mapping, biến, data sources, quy trình rollback |

## 11. Xử lý sự cố: tính năng không thấy hoặc đã lưu mà không dùng lại được

| Triệu chứng | Khả năng cần xác minh | Bước điều tra |
|---|---|---|
| Không thấy Query library/Recorded queries | Edition/plan/version chưa hỗ trợ, tính năng chưa bật hoặc quyền không đủ | Ghi version/edition; đối chiếu tài liệu đúng bản và admin |
| Viewer thấy query nhưng không có nút Save | Role/RBAC không cho tạo hoặc sửa | Thử tài khoản Editor/Admin được cấp quyền và chính sách tổ chức |
| Query trong panel mất sau reload | Chỉ Apply panel nhưng chưa Save dashboard; lưu thất bại hoặc bị provisioning ghi đè | Save dashboard, reload và kiểm tra quy trình quản lý cấu hình |
| Query từ library chèn vào panel nhưng không hoạt động | Data source hoặc dashboard variables thiếu, quyền không đủ | Kiểm tra data source UID, biến và query sau nội suy |
| Sửa query library nhưng panel cũ không đổi | Feature chỉ copy nội dung, không đồng bộ tham chiếu hoặc cần hành động cập nhật | Xác định rõ cơ chế reuse/sync của đúng version |
| Recording rule tạo nhưng metric đầu ra trống | Rule chưa được nạp, sai biểu thức, lỗi evaluation, chưa đủ sample | Kiểm tra trạng thái rule, lỗi và truy vấn trực tiếp series đầu ra |
| Metric recording rule không có dữ liệu lịch sử | Rule mới chạy, chưa có backfill | Kiểm tra thời điểm enable rule và retention |
| Query history không hiển thị truy vấn cũ | Cấu hình lưu, phiên đăng nhập hoặc phạm vi history khác kỳ vọng | Kiểm tra hành vi được hỗ trợ và chính sách retention |
| Dashboard trả số khác query recording rule | Khác cửa sổ rate, thời điểm evaluation, label aggregation | So sánh expression và time range từng bên |
| Thư viện dùng được với Prometheus nhưng không với loại query khác | Giới hạn tính năng/plugin | Đối chiếu ma trận data source và query mode được hỗ trợ |
| Người khác không mở được query | Thiếu quyền đối tượng, data source hoặc tenant backend | Thử bằng user mục tiêu và kiểm tra quyền theo từng lớp |

Cách chẩn đoán nên tách hai vấn đề:

1. **Không có tính năng / không đủ quyền:** kiểm tra edition, version, plan, feature flag, role.
2. **Có tính năng nhưng query không chạy đúng:** kiểm tra data source, variables, time range, type/format, backend và kết quả Inspect.

Tăng quyền toàn bộ tài khoản hoặc copy credential vào query là phương án sai để xử lý một menu không hiển thị; cần tìm đúng quyền/chính sách cấp truy cập.

## 12. Bài thực hành: phân biệt lưu truy vấn với tính toán ghi trước

### Bối cảnh

Một nhóm vận hành dashboard `Checkout Operations` theo dõi metrics từ Prometheus, logs từ Loki, và traces từ Tempo. Người học có quyền sửa **một dashboard thử nghiệm**; quyền Query library và recording rules có thể có hoặc không. Bài thực hành cần **ghi nhận tình trạng thực tế**, không giả định tính năng phải hiện diện.

### Phần A — Lưu query ở cấp panel/dashboard

1. Trong Explore, chọn Prometheus và chạy query kiểm tra kết nối:

   ```promql
   vector(1)
   ```

2. Nếu có metric counter của ứng dụng, thử truy vấn `sum(rate(http_server_requests_total[5m]))` và xác nhận dữ liệu hợp lệ. Nếu không có, dùng `up` hoặc metric thực có sẵn; đừng tự bịa nhãn hoặc series.
3. Tạo một panel Time series, đặt query và tên panel, sau đó **Apply** nếu cần và **Save dashboard**.
4. Tải lại dashboard. Xác nhận query, data source UID, đơn vị và kết quả vẫn tồn tại.
5. Trong Inspect/Query inspector, so câu query đã lưu với câu query thực được gửi, bao gồm macro/variables.

**Bằng chứng:** dashboard UID, ảnh/đoạn trích query, kết quả sau reload và tài khoản thử nghiệm.

### Phần B — Tìm query history và Query library

1. Mở Explore, thử tìm **query history** hoặc khả năng lưu query được cung cấp trong UI hiện tại.
2. Ghi lại **edition, version, role** và kết quả: có / không / chưa xác minh. Chỉ khi chức năng có thật mới thao tác lưu.
3. Nếu có Query library, lưu query với tên rõ nghĩa, mở lại và thử đưa vào một panel khác.
4. Nếu được phép, kiểm tra cơ chế cập nhật khi sửa query đã lưu: panel đang dùng được đồng bộ hay chỉ là bản sao?
5. Nếu không có tính năng, ghi **phương án thay thế**: panel đã lưu, dashboard version control, hoặc tài liệu nội bộ có review.

**Bằng chứng:** tên tính năng thực tế, đối tượng đã lưu (nếu có), kết quả readback và quyền của người dùng khác theo chính sách.

### Phần C — Nhận diện recording rules

1. Xác minh backend metrics có rule evaluator không và nhóm có quyền xem rule state không. Không thay đổi rule production nếu bài lab không được cấp quyền.
2. Nếu lab có recording rule sẵn, xem tên biểu thức, evaluation interval, nhãn đầu ra và query metric mới trong Explore.
3. Nếu lab cho phép tạo rule trong môi trường thử, tạo rule đơn giản phù hợp metric thực, kiểm tra sau ít nhất một số chu kỳ evaluation cần thiết để có mẫu.
4. So sánh truy vấn trực tiếp với series đã record trên **cùng metric, nhãn, cửa sổ tính và mốc thời gian**.
5. Nếu lab chưa hỗ trợ, mô tả quy trình cần thực hiện ở Prometheus/backend và đánh dấu **chưa thực thi**, không ghi “đã tạo”.

### Phần D — Liên hệ Loki và Tempo

1. Với Loki, chạy LogQL tìm lỗi như `{service_name="checkout"} |= "timeout"` nếu label thực tồn tại. Tìm cách lưu lại **định nghĩa** query phù hợp khả năng môi trường.
2. Với Tempo, nếu có trace thực, dùng trace ID hoặc TraceQL để tìm trace; ghi nhận một query được lưu **không bảo đảm trace còn tồn tại sau retention**.
3. Mô tả vì sao không thể lấy nguyên văn query log lines hoặc trace waterfall đưa vào Prometheus recording rule mà mặc định sẽ tạo metric. Nếu cần metrics từ logs/traces, phải có pipeline hoặc biểu thức/khả năng backend thích hợp và định nghĩa aggregation rõ ràng.

### Tiêu chí tự nghiệm thu

| Mã | Đạt khi |
|---|---|
| **AC-01** | Giải thích được query lưu trong dashboard khác query history, query library và recording rule |
| **AC-02** | Tạo và lưu được ít nhất một query trong panel, tải lại vẫn còn |
| **AC-03** | Ghi được edition/version/role và trạng thái có/không/chưa xác minh của tính năng library/recorded queries |
| **AC-04** | Chỉ ra vì sao Save query không đồng nghĩa lưu kết quả hoặc tạo metric |
| **AC-05** | Phân biệt được Grafana macro/variables với biểu thức recording rule chạy độc lập |
| **AC-06** | Giải thích được nơi đánh giá, nơi ghi và nơi query series recording rule |
| **AC-07** | Chọn được cách lưu phù hợp cho ba tình huống: truy vấn cá nhân, truy vấn chia sẻ và phép tính nặng |
| **AC-08** | Không công bố credentials và kiểm tra quyền sử dụng theo vai trò thực tế |

Nếu một tính năng không khả dụng do edition/role, phần nghiệm thu liên quan chỉ cần **ghi rõ kiểm chứng và phương án thay thế**, không được giả lập thao tác UI không tồn tại.

## 13. Checklist trước khi chọn tính năng lưu hoặc ghi truy vấn

- [ ] Đã xác định nhu cầu thực: **tái mở query, dùng chung biểu thức, tính trước dữ liệu hay alert**.
- [ ] Đã ghi **edition, version, plan/license (nếu liên quan), feature flags và role** của instance.
- [ ] Đã phân biệt **query text/config** với **kết quả đã thực thi** và với **metric recording rule**.
- [ ] Đã thử thao tác **Save dashboard → reload → xác minh** nếu lưu query ở panel.
- [ ] Đã kiểm chứng Query library/Recorded queries **thực sự có và hỗ trợ data source cần dùng** trước khi hướng dẫn nhóm phụ thuộc vào chúng.
- [ ] Đã làm rõ query library được dùng dưới dạng **bản sao hay tham chiếu đồng bộ**.
- [ ] Đã xác minh **dashboard variables, data source UID, labels, time range và Instant/Range** tại nơi tái sử dụng.
- [ ] Với recording rule, đã xác định **rule evaluator, evaluation interval, nơi ghi metric, quyền và ngân sách tài nguyên**.
- [ ] Đã phân biệt **recording rule, cache và alert rule**.
- [ ] Đã có quy trình **version control/provisioning, review, rollback và quyền truy cập** phù hợp.
- [ ] Đã ghi bằng chứng khi tính năng **không có hoặc chưa xác minh**, cùng phương án thay thế.

## 14. Câu hỏi tự kiểm tra

1. Khi bạn lưu một dashboard có panel PromQL, dữ liệu metrics có được “đóng băng” trong dashboard không?
2. Vì sao Query history trong Explore không phải lúc nào cũng đủ để chia sẻ truy vấn chuẩn cho cả nhóm?
3. Bạn cần kiểm tra những gì trước khi nói “bản Grafana này có Query library”?
4. Tái sử dụng truy vấn từ library có chắc chắn đồng bộ khi sửa bản gốc không?
5. Recording rule khác query library ở **thời điểm thực thi** và **nơi lưu kết quả** như thế nào?
6. Vì sao Prometheus recording rule không thể dùng nguyên văn `$__rate_interval` hoặc `$service`?
7. Có thể dùng một query LogQL trả log lines làm Prometheus recording rule ngay lập tức không? Vì sao?
8. Một recording rule mới được kích hoạt có sẵn dữ liệu lịch sử của tháng trước không?
9. Cache giúp truy vấn nhanh nhưng có thay thế chức năng quản lý/phiên bản hóa query không?
10. Nếu viewer không thấy tính năng lưu query, làm sao phân biệt thiếu quyền với tính năng chưa có trong edition?
11. Khi chuyển dashboard từ staging sang production, biến và data source UID ảnh hưởng gì đến query đã lưu?
12. Cần chứng minh điều gì trước khi báo cáo rằng một tính năng **recorded queries** đã được bật và dùng thành công?

## Ghi nhớ

**Lưu query trong panel** nghĩa là lưu định nghĩa truy vấn như một phần cấu hình dashboard. **Query history** giúp tìm lại truy vấn đã chạy nếu môi trường hỗ trợ. **Query library** hỗ trợ tái sử dụng có quản lý khi tính năng, quyền và loại data source phù hợp. **Recording rule** chạy biểu thức theo lịch trong hệ thống hỗ trợ và ghi kết quả thành metric mới; **cache** chỉ tái sử dụng kết quả tạm thời theo chính sách; **alert rule** phục vụ đánh giá điều kiện cảnh báo.

Tên, menu và điều kiện sử dụng các tính năng lưu/ghi truy vấn có thể **phụ thuộc ấn bản, phiên bản, dịch vụ, cấu hình và quyền**. Vì thế, hãy xác minh trên instance thật, ghi bằng chứng, rồi chọn cơ chế phù hợp với mục tiêu vận hành. Đó là cách tránh thiết kế dashboard Grafana phụ thuộc vào một tính năng chỉ có trong môi trường khác.
