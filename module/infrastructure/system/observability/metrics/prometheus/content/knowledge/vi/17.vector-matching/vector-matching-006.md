# Nguyên nhân lỗi many-to-many và cách kiểm tra tập nhãn trước khi ghép

## Mục tiêu bài học

Trong Prometheus, nhiều truy vấn không chỉ đọc một metric rồi tổng hợp. Chúng còn cần **ghép hai instant vector** để tính tỷ lệ, đối chiếu mức sử dụng với dung lượng, hoặc bổ sung nhãn metadata vào series nghiệp vụ. Ví dụ: lấy tốc độ HTTP lỗi của một instance chia cho tổng tốc độ HTTP của cùng instance; hoặc gắn nhãn `team` từ một metric `*_info` vào các metrics của ứng dụng.

Khi thực hiện phép toán giữa hai vector, PromQL **không ghép từng phần tử theo vị trí trong kết quả** và cũng không tự biết “đây là cùng một Pod” chỉ vì hai tên gần giống nhau. Nó xác định **khóa ghép từ các nhãn**, tìm các cặp phù hợp và áp dụng ràng buộc **một-một (one-to-one)** hoặc **nhiều-một (many-to-one)** theo khai báo. Nếu cả hai phía có nhiều series mang cùng khóa ghép, người học thường gặp lỗi:

```text
many-to-many matching not allowed:
matching labels must be unique on one side
```

Thông báo này **không có nghĩa TSDB chứa time series trùng hoàn toàn**. Hai series có thể rất khác nhau ở `method`, `status`, `team` hay `replica` nhưng trở thành **trùng khóa ghép** sau khi query dùng `on(job, instance)` hoặc bỏ bớt nhãn bằng `ignoring(...)`.

Bài thuộc chương **Ghép vector** của module **OBSERVABILITY_METRICS_PROMETHEUS**. Kiến thức kết nối scrape, service discovery/relabeling, thiết kế nhãn, PromQL, recording/alerting rules, TSDB, Grafana và tối ưu cardinality. Trọng tâm là **xác định quan hệ giữa hai tập nhãn trước khi ghép**, tìm đúng nguồn của duplication và sửa có căn cứ, không che lỗi bằng một phép tổng hợp tùy tiện.

Sau bài học, bạn có thể:

1. Giải thích **match key** theo mặc định, `on(...)` và `ignoring(...)`.
2. Phân biệt cardinality **1:1**, **N:1**, **1:N** và **N:M** của một khóa ghép.
3. Dùng `count by (...) (...) > 1` để chứng minh phía nào không duy nhất theo khóa.
4. Dùng `group_left` và `group_right` đúng chiều, hiểu vì sao chúng **không cho phép N:M** đối với phép toán số.
5. Phân biệt **nhiều series hợp lệ trong TSDB** với **trùng series xét theo nhãn ghép**.
6. Sửa lỗi bằng cách chọn lại nhãn, lọc nguồn metadata, tổng hợp đúng chiều hoặc điều chỉnh dữ liệu ở nguồn.
7. Nhận biết lỗi do nhãn `cluster` thiếu, nhiều scrape jobs, HA replicas, dữ liệu cũ/stale và thay đổi thành viên khi chạy range query.

## 1. Nhãn trong TSDB và khóa ghép là hai khái niệm khác nhau

### 1.1. Một time series được xác định bởi tập nhãn đầy đủ

Một metric HTTP có thể xuất nhiều series:

```text
http_requests_total{cluster="prod-a",job="api",instance="api-1:8080",method="GET",status="200"} 840
http_requests_total{cluster="prod-a",job="api",instance="api-1:8080",method="POST",status="500"} 12
http_requests_total{cluster="prod-a",job="api",instance="api-2:8080",method="GET",status="200"} 710
http_requests_total{cluster="prod-b",job="api",instance="api-1:8080",method="GET",status="200"} 930
```

Đây là dữ liệu **minh họa**, không phải môi trường đang chạy. Các dòng là những time series hợp lệ vì chúng có bộ nhãn phân biệt: khác `method`, `status` hoặc `cluster`. Trong Prometheus, mỗi metric name kèm một tổ hợp nhãn là một series riêng.

Nếu ta chỉ quan tâm `(job,instance)` làm khóa ghép:

| Series | Khóa `(job,instance)` |
|---|---|
| prod-a, api-1, GET/200 | `(api,api-1:8080)` |
| prod-a, api-1, POST/500 | `(api,api-1:8080)` |
| prod-a, api-2, GET/200 | `(api,api-2:8080)` |
| prod-b, api-1, GET/200 | `(api,api-1:8080)` |

Ba series khác nhau giờ **có cùng khóa** `(api,api-1:8080)`. Với phép ghép `on(job,instance)`, chúng thuộc **một nhóm match** mặc dù vẫn khác nhau trong TSDB.

### 1.2. Khóa ghép không phải tên metric

Một phép ghép thường có dạng:

```promql
<instant_vector_left>
  / on (job, instance)
<instant_vector_right>
```

Trong trường hợp này, hai vế được ghép khi **cả `job` và `instance` tương ứng bằng nhau**. Tên metric khác nhau là bình thường, ví dụ:

```promql
node_filesystem_avail_bytes
/
node_filesystem_size_bytes
```

Các phép toán vector thường dùng **nhãn** để ghép, không cần hai tên metric giống nhau. Với phép toán số, output có quy tắc riêng cho tên metric và labels; không suy ra tên metric của output chỉ từ tên vế trái.

## 2. Cơ chế matching mặc định, `on` và `ignoring`

### 2.1. Mặc định: tất cả nhãn thông thường phải khớp

```promql
node_filesystem_avail_bytes{job="node-exporter"}
/
node_filesystem_size_bytes{job="node-exporter"}
```

Khi không có matching modifier, Prometheus áp dụng **one-to-one vector matching** dựa trên các nhãn thông thường của series (không dùng tên metric làm khóa mặc định). Những series có bộ nhãn bằng nhau sẽ được bắt cặp, ví dụ cùng `job`, `instance`, `device`, `mountpoint`, `fstype`.

Nếu vế trái có thêm nhãn `environment` mà vế phải không có, chúng có thể **không match**, dẫn đến một số series bị loại khỏi kết quả. Khi một series không có cặp phù hợp, phép toán số giữa vector **không tự điền 0** cho nó theo mặc định.

### 2.2. `on(...)`: chỉ dùng những nhãn được chỉ định

```promql
left_metric
  * on (cluster, instance)
right_metric
```

Chỉ `cluster` và `instance` tham gia tạo match key. Nhãn `job`, `method`, `status`, `team`, `source` và các nhãn khác **không tham gia khóa** nếu không được liệt kê.

Điều này rất tiện khi hai exporter có tập nhãn khác nhau, nhưng cũng có thể **dồn nhiều series vào cùng một nhóm match**.

### 2.3. `ignoring(...)`: bỏ những nhãn được chỉ định

```promql
left_metric
  / ignoring (status)
right_metric
```

Nó tạo khóa ghép từ **các nhãn của từng series, trừ nhãn được bỏ qua và tên metric**. Đừng hiểu `ignoring(status)` là “tự động chỉ ghép theo giao các nhãn xuất hiện ở cả hai bên”; khi hai vế có những nhãn thừa không giống nhau như `endpoint` hoặc `service`, chúng vẫn có thể làm **không match**.

Một điểm quan trọng:

- `on(job,instance)` nói rõ **hai nhãn duy nhất tham gia khóa**.
- `ignoring(status)` chỉ bỏ **status** và vẫn đòi hỏi những nhãn khác phải khớp.

Nếu các nhãn còn lại rất nhiều hoặc đến từ các hệ thống khác nhau, `on(...)` thường dễ kiểm tra hơn, nhưng cần đảm bảo khóa đủ phân biệt để giữ đúng cardinality.

### 2.4. Các nhãn bị thiếu khi ghép

Nếu một series không có `cluster` nhưng query dùng `on(cluster,instance)`, khóa ghép theo `cluster` có giá trị rỗng/thiếu cho series đó. Những series khác cùng thiếu `cluster` có thể **đụng nhau** trên cùng khóa.

Ví dụ hai môi trường sử dụng cùng tên `instance="api-1:8080"` nhưng không gắn `cluster` sẽ trở thành khó phân biệt. Không nên thêm `on(cluster)` theo cảm tính nếu một hoặc cả hai vế **chưa thực sự lưu nhãn cluster** trong TSDB.

Kiểm tra sự hiện diện của nhãn bằng selector:

```promql
some_metric{cluster=~".+"}
```

Selector này yêu cầu `cluster` có giá trị **không rỗng**; dùng để khảo sát phạm vi metric đã được gắn nhãn, không tự thêm nhãn cho các series thiếu.

## 3. Bốn tình huống cardinality khi ghép hai vector

Đối với một khóa ghép `K`, ký hiệu:

- `L(K)`: số series ở **vế trái** có khóa K.
- `R(K)`: số series ở **vế phải** có cùng khóa K.

Hãy hình dung một phép nhân `L * on(cluster,instance) R`:

| L(K) | R(K) | Quan hệ | Cần làm gì? |
|---:|---:|---|---|
| 1 | 1 | **Một-một (1:1)** | Phép số mặc định có thể ghép nếu nhãn matching đúng. |
| 3 | 1 | **Nhiều-một (N:1)** | Dùng `group_left` nếu cần giữ ba series bên trái. |
| 1 | 3 | **Một-nhiều (1:N)** | Dùng `group_right` nếu cần giữ ba series bên phải. |
| 3 | 2 | **Nhiều-nhiều (N:M)** | Không được phép với phép toán số giữa vector; phải sửa khóa/nguồn/tổng hợp. |
| 3 | 0 | Không có cặp ở vế phải | Mặc định các series trái không góp kết quả tại khóa này. |
| 0 | 2 | Không có cặp ở vế trái | Mặc định các series phải không góp kết quả. |

Đây là **cardinality theo khóa tại một thời điểm**, không phải tổng số time series trên toàn hệ thống. Một query có thể có 20.000 series ở mỗi vế nhưng vẫn là 1:1 nếu **tất cả match key đều duy nhất**.

### 3.1. Một-một

```promql
http_requests_error_rate5m
/
on (cluster, instance)
http_requests_total_rate5m
```

Nếu hai vế mỗi vế có **tối đa một series cho mỗi `(cluster,instance)`**, kết quả là phép chia tương ứng từng cặp. Tên metrics trên là **ví dụ recording rules**, cần tồn tại thật ở hệ thống.

### 3.2. Nhiều-một và `group_left`

```promql
http_requests_by_status_rate5m
/
on (cluster, instance) group_left
http_requests_total_rate5m
```

Giả sử vế trái có nhiều series theo `status` cho cùng một `(cluster,instance)`, còn vế phải có đúng một tổng request rate mỗi instance. `group_left` cho phép **một series vế phải** được dùng để tính với **nhiều series vế trái**, giữ độ chi tiết của vế nhiều.

**Điều kiện bắt buộc:** vế phải phải **duy nhất** theo `(cluster,instance)`. `group_left` không phải lệnh “cho phép tất cả kết hợp bất kỳ”.

### 3.3. Một-nhiều và `group_right`

```promql
http_requests_total_rate5m
/
on (cluster, instance) group_right
http_requests_by_status_rate5m
```

Lúc này vế trái có đúng một total rate mỗi instance; vế phải có nhiều status. `group_right` cho phép dùng một phần tử trái cho nhiều phần tử phải. Tuy nhiên phép chia **không giao hoán**: `total/status` khác `status/total`. Cấu trúc này chỉ minh họa chiều matching, không phải đề xuất công thức tỷ lệ lỗi.

### 3.4. Nhiều-nhiều không có “group_both”

Nếu cả hai vế đều có nhiều series cho cùng `(cluster,instance)`, Prometheus **không** cho phép ghép từng cặp theo tích Descartes trong các phép toán số hoặc so sánh vector. Cần xác định thêm một chiều join đúng hoặc đưa một phía về **duy nhất** theo khóa.

Không có modifier `group_both`/`group_many` để mở N:M tùy ý. Việc ép cho phép tích Descartes có thể tạo bùng nổ series, mơ hồ về nhãn kết quả và không biểu diễn quan hệ nghiệp vụ rõ ràng.

## 4. Ví dụ lỗi thực tế: bổ sung nhãn owner từ metric metadata

Giả sử hệ thống có một metric tốc độ truy vấn:

```text
api_requests_per_second{cluster="prod-a",instance="api-1",route="/pay"} 80
api_requests_per_second{cluster="prod-a",instance="api-1",route="/refund"} 20
api_requests_per_second{cluster="prod-a",instance="api-2",route="/pay"} 50
```

Đây là **Gauge derived rate** được giả định để tập trung vào vector matching. Vế trái có **hai series cùng khóa `(prod-a,api-1)`** vì chúng khác `route`.

Một exporter khác xuất metadata owner:

```text
service_owner_info{cluster="prod-a",instance="api-1",team="payments",source="primary"} 1
service_owner_info{cluster="prod-a",instance="api-1",team="platform",source="legacy"} 1
service_owner_info{cluster="prod-a",instance="api-2",team="payments",source="primary"} 1
```

Vế phải cũng có **hai series cho khóa `(prod-a,api-1)`** vì nguồn metadata `primary` và `legacy` đều xuất dữ liệu. Người viết query muốn giữ mỗi route và thêm nhãn `team`:

```promql
api_requests_per_second
  * on (cluster, instance) group_left(team)
service_owner_info
```

**Kết quả: lỗi many-to-many**. `group_left(team)` cho phép **nhiều route ở trái**, nhưng **bắt buộc chỉ một owner info ở phải** cho mỗi `(cluster,instance)`. Với instance api-1, cả hai phía đều nhiều:

```text
K = (prod-a, api-1)
L(K) = 2: /pay và /refund
R(K) = 2: team=payments/source=primary và team=platform/source=legacy
```

Prometheus không thể quyết định owner nào được gắn cho mỗi route. Chọn ngẫu nhiên `payments` hay `platform` có thể tạo dashboard sai. Vì vậy engine **từ chối phép ghép**, thay vì nhân mọi tổ hợp.

### 4.1. Nhóm còn lại hợp lệ không làm nhóm lỗi biến mất

Đối với `api-2`:

```text
K = (prod-a, api-2)
L(K) = 1
R(K) = 1
```

Nhóm này có thể ghép. Nhưng chỉ **một nhóm khác** vi phạm uniqueness cũng có thể khiến **toàn phép đánh giá biểu thức lỗi**, thay vì Prometheus trả một phần kết quả hợp lệ mà im lặng bỏ qua nhóm lỗi. Đây là lý do cần chẩn đoán các khóa trùng cụ thể.

### 4.2. Thông báo lỗi thường chứa gì?

Một thông báo minh họa, không cam kết giống hệt ở mọi phiên bản:

```text
found duplicate series for the match group
{cluster="prod-a",instance="api-1"}
on the right hand-side of the operation:
...
many-to-many matching not allowed:
matching labels must be unique on one side
```

Hãy đọc ba ý:

1. **`match group`** cho biết những **nhãn và giá trị tạo khóa trùng**.
2. **`right hand-side`** (hoặc `left hand-side`) cho biết phía được kỳ vọng phải duy nhất mà thực tế có hai series cùng khóa.
3. Các label sets được in trong chẩn đoán giúp thấy **nhãn nào khác** như `team`, `source`, `service`, `endpoint` hoặc `replica`.

Không nên chỉ sao chép thông báo lỗi rồi thêm `group_left` lần nữa; nguyên nhân thường nằm ở **khóa ghép không duy nhất** hoặc dữ liệu metadata bất nhất.

## 5. Kiểm tra uniqueness bằng `count by` **trước khi ghép**

Với cùng bộ khóa dự kiến `on(cluster,instance)`, chạy **hai truy vấn độc lập** để biết số phần tử trên mỗi phía:

```promql
# Đếm số series bên trái trên từng khóa match.
count by (cluster, instance) (
  api_requests_per_second
)

# Đếm số series bên phải trên từng khóa match.
count by (cluster, instance) (
  service_owner_info
)
```

Với dữ liệu ví dụ:

| Khóa `(cluster,instance)` | Count trái | Count phải |
|---|---:|---:|
| prod-a, api-1 | 2 | 2 |
| prod-a, api-2 | 1 | 1 |

Để tìm **chỉ những khóa bị trùng**:

```promql
# Khóa trái có nhiều hơn một series.
count by (cluster, instance) (
  api_requests_per_second
) > 1

# Khóa phải có nhiều hơn một series.
count by (cluster, instance) (
  service_owner_info
) > 1
```

Kết quả của truy vấn thứ hai bao gồm `{cluster="prod-a",instance="api-1"} 2`. Đây là bằng chứng trực tiếp rằng **bên phải không đủ duy nhất** để dùng với `group_left` trên bộ nhãn này.

### 5.1. Vì sao phải đếm **đúng biểu thức** sẽ tham gia join?

Giả sử vế trái của query thật là:

```promql
sum by (cluster, instance, status) (
  rate(http_requests_total{job="api",status=~"5.."}[5m])
)
```

Khi chẩn đoán, phải đếm **kết quả biểu thức này**, không chỉ đếm `http_requests_total` thô:

```promql
count by (cluster, instance) (
  sum by (cluster, instance, status) (
    rate(http_requests_total{job="api",status=~"5.."}[5m])
  )
)
```

Vì `rate()` có thể làm một số series không trả giá trị khi thiếu mẫu, `sum by(...)` có thể gộp những chiều khác nhau, và selector có thể loại bớt series. **Cardinality phải được đo trên instant vector tại thời điểm phép join thực sự chạy**.

Ví dụ ở bên phải:

```promql
count by (cluster, instance) (
  service_owner_info{source="primary"}
) > 1
```

Kiểm tra này đúng hơn `count by(...)(service_owner_info)` nếu query ghép thực sự đã lọc `source="primary"`.

### 5.2. Bảng quyết định kiểm tra bên nào

| Phép join dự kiến | Unique bắt buộc | Truy vấn kiểm tra trọng tâm |
|---|---|---|
| `L * on(K) R` thông thường | **Cả trái và phải** cho những khóa matched | `count by(K)(L)>1` và `count by(K)(R)>1` |
| `L * on(K) group_left(...) R` | **Phải** là phía one | `count by(K)(R)>1` |
| `L * on(K) group_right(...) R` | **Trái** là phía one | `count by(K)(L)>1` |
| `L and on(K) R` | Không yêu cầu “one” theo kiểu phép số | Có thể đếm để hiểu cardinality, nhưng đây là **phép lọc tập hợp** |

Ký hiệu `K` là **danh sách nhãn matching thật**, ví dụ `(cluster,instance)`, không phải một label có tên “K”. Khi dùng `ignoring(...)`, phải xác định **những nhãn còn tham gia matching** và đếm theo đúng tập đó.

### 5.3. Kiểm tra nhãn bị thiếu trước khi đếm

Giả sử `cluster` có thể bị bỏ khỏi một vài series:

```promql
# Các series có cluster không rỗng.
service_owner_info{cluster=~".+"}

# Các series có cluster rỗng hoặc không tồn tại.
service_owner_info{cluster=""}
```

Nếu cả hai môi trường thiếu `cluster`, các series của `api-1` có thể được nhóm lại trong cùng `(cluster="",instance="api-1")`. Đừng tin một phép join `on(cluster,instance)` sẽ tự phân biệt hai cluster khi label cluster không thực sự có giá trị.

### 5.4. Xem nhãn nào gây duplication

Đã phát hiện khóa `(cluster="prod-a",instance="api-1")` trùng ở bên phải, truy vấn chi tiết:

```promql
service_owner_info{
  cluster="prod-a",
  instance="api-1"
}
```

Sau đó quan sát những nhãn **khác giữa các series**: `team`, `source`, `endpoint`, `service`, `prometheus_replica` hoặc `uid`. Chúng chỉ là **các chiều gây phân biệt** ở TSDB, chưa chắc là chiều có thể đưa vào match key. Phải xác định ý nghĩa nghiệp vụ trước.

Một công cụ hữu ích:

```promql
count by (cluster, instance, source) (
  service_owner_info
)
```

Giúp biết mỗi instance xuất hiện ở những source nào, nhưng **không thay thế** kiểm tra uniqueness ban đầu `count by(cluster,instance) > 1`.

## 6. Sửa lỗi theo đúng nguyên nhân, không chỉ sửa để hết thông báo

### 6.1. Cách A — lọc nguồn metadata thực sự có quyền sở hữu

Trong ví dụ `service_owner_info`, hai nguồn `primary` và `legacy` trả owner khác nhau. Nếu tài liệu vận hành xác định `primary` là **nguồn dữ liệu chính xác và duy nhất**, ta có thể lọc:

```promql
api_requests_per_second
  * on (cluster, instance) group_left(team)
service_owner_info{source="primary"}
```

Giả sử mỗi `(cluster,instance)` có đúng **một** series `source="primary"`, kết quả là:

```text
{cluster="prod-a",instance="api-1",route="/pay",team="payments"}    80
{cluster="prod-a",instance="api-1",route="/refund",team="payments"} 20
{cluster="prod-a",instance="api-2",route="/pay",team="payments"}    50
```

Nhân với giá trị `1` từ info gauge **không làm thay đổi giá trị của metric bên trái**; nó được dùng để **bổ sung metadata label** `team` ở vế phải theo `group_left(team)`.

**Điều kiện không được bỏ qua:**

```promql
count by (cluster, instance) (
  service_owner_info{source="primary"}
) > 1
```

Phải trả **không có khóa vi phạm** đối với tập tham gia ghép. Ngoài ra, cần đảm bảo source primary **đúng về nghiệp vụ**, không chỉ tình cờ có số lượng series bằng một.

Nếu primary không có một số instance, phép ghép số mặc định sẽ **bỏ các series bên trái không có match**, có thể làm dữ liệu biến mất. Nên giám sát coverage bằng `unless`:

```promql
api_requests_per_second
  unless on (cluster, instance)
service_owner_info{source="primary"}
```

Query này liệt kê những series nghiệp vụ đang tồn tại **nhưng không có metadata primary tương ứng**; nó không tự giải quyết lỗi thiếu metadata.

### 6.2. Cách B — mở rộng match key khi cả hai vế có chiều phân biệt thật

Giả sử hai cluster cùng có `instance="api-1"`:

```text
L:
  {cluster="prod-a",instance="api-1",route="/pay"} 80
  {cluster="prod-b",instance="api-1",route="/pay"} 40

R:
  {cluster="prod-a",instance="api-1",team="payments"} 1
  {cluster="prod-b",instance="api-1",team="billing"}  1
```

Nếu join:

```promql
api_requests_per_second
  * on (instance) group_left(team)
service_owner_info
```

thì cả hai series metadata thuộc cùng nhóm `instance="api-1"` ở vế phải: **duplicate right-hand side**.

Trong trường hợp `cluster` **thực sự có ở cả hai vế và mang cùng ý nghĩa**, sửa:

```promql
api_requests_per_second
  * on (cluster, instance) group_left(team)
service_owner_info
```

Lúc này từng cụm có một owner theo khóa `(cluster,instance)`. Đây là sửa lỗi đúng vì **khóa mới tương ứng quan hệ thực thể**, không phải vì thêm nhãn tùy ý khiến lỗi biến mất.

**Phản ví dụ:** nếu vế trái không có `cluster`, hoặc giá trị cluster giữa hai vế không giống nhau, thêm `on(cluster,instance)` có thể khiến **không series nào match**. Cần kiểm tra labels thực tế, sửa target relabeling hoặc instrumentation để có khóa chung đáng tin cậy.

### 6.3. Cách C — tổng hợp khi các series đại diện những phần cộng được

Giả sử mục tiêu là **tổng tốc độ request mỗi instance**, không còn cần chiều `route`. Thay vì mong phép join tự gộp các route, tổng hợp:

```promql
sum by (cluster, instance) (
  api_requests_per_second
)
```

Kết quả lúc này chỉ có **một phần tử trái trên mỗi `(cluster,instance)`**. Nếu vế phải cũng đã duy nhất, có thể sử dụng matching 1:1:

```promql
sum by (cluster, instance) (
  api_requests_per_second
)
  * on (cluster, instance)
max by (cluster, instance) (
  service_owner_info{source="primary"}
)
```

Trong ví dụ này, `max` trên info gauge bằng `1` và group by khóa tạo một giá trị ở bên phải; kết quả vẫn là tổng rate bên trái. **Nó không bổ sung nhãn `team`**, vì `team` đã bị bỏ khỏi vế phải khi tổng hợp theo `(cluster,instance)`.

Phép `sum` có ý nghĩa với **rate theo route** nếu các nhóm cộng được và không bị đếm trùng; không lấy `sum` của một metric info có nhiều nguồn owner mâu thuẫn rồi coi giá trị `2` là “hai lần giá trị nghiệp vụ”.

### 6.4. Cách D — chọn phép kiểm tra tồn tại nếu không cần phép nhân/chia

Khi câu hỏi chỉ là:

> “Những series request nào thuộc instance có ít nhất một record owner?”

Không cần lấy owner label hay nhân giá trị, dùng phép toán **tập hợp**:

```promql
api_requests_per_second
  and on (cluster, instance)
service_owner_info
```

`and` giữ **các series bên trái** có ít nhất một match ở vế phải. Nhiều series ở cả hai vế với cùng khóa **được phép** đối với các phép tập hợp `and`, `or`, `unless`.

Nhưng `and` **không chuyển nhãn `team` của vế phải** sang vế trái và **không nhân hai giá trị**. Nó chỉ lọc theo **sự tồn tại**. Nếu cần biết team nào sở hữu, đây không phải phép thay thế cho join metadata.

### 6.5. Cách E — sửa nguồn khi metadata mâu thuẫn

Nếu `service_owner_info` xuất đồng thời:

```text
{instance="api-1",team="payments"} 1
{instance="api-1",team="platform"} 1
```

và cả hai record đều được coi là “owner chính”, **không có phép toán PromQL nào tự biết team đúng**. Cần:

- Xác định nguồn sự thật: inventory, deployment metadata, owner registry hoặc cấu hình tổ chức.
- Cập nhật exporter/metadata pipeline để mỗi thực thể có owner rõ ràng.
- Xóa label hay record từ nguồn deprecated bằng relabeling **sau khi biết giá trị nào cần giữ**, không drop ngẫu nhiên.
- Nếu hệ thống cố ý cho phép **nhiều đội sở hữu một service**, mô hình “một owner label duy nhất” có thể sai; cần thiết kế lại bài toán (ví dụ theo từng ownership relation riêng) thay vì ép N:M thành 1:N.

**Quy tắc:** sửa uniqueness **không chỉ về số lượng**, mà còn phải bảo đảm **ngữ nghĩa của dữ liệu sau ghép**.

## 7. Một lỗi khác: “many-to-one matching must be explicit”

Không phải mọi lỗi matching đều là N:M. Giả sử:

```text
L:
  {instance="api-1",status="500"} 2
  {instance="api-1",status="503"} 3

R:
  {instance="api-1"} 100
```

Truy vấn:

```promql
http_errors_by_status_rate5m
  / on (instance)
http_requests_total_rate5m
```

Mỗi series trái có thể tìm thấy cùng một series phải. Đây là quan hệ **2:1**, không phải N:M. Nhưng phép toán one-to-one mặc định không tự bật matching nhiều-một:

```text
multiple matches for labels:
many-to-one matching must be explicit (group_left/group_right)
```

Sửa:

```promql
http_errors_by_status_rate5m
  / on (instance) group_left
http_requests_total_rate5m
```

Giờ vế phải là phía **one**, được dùng với các status ở trái. Kết quả biểu diễn tỷ lệ trên từng status, nếu cả hai metric cùng đơn vị request/giây và số liệu instrument nhất quán.

**Phân biệt hai lỗi:**

| Lỗi | Diễn giải | Sửa đúng hướng |
|---|---|---|
| `many-to-one matching must be explicit` | Một phía có nhiều series, phía kia duy nhất; thiếu group modifier | Dùng `group_left` / `group_right` theo chiều phù hợp. |
| `many-to-many matching not allowed` | Phía được kỳ vọng phải duy nhất vẫn trùng khóa | Kiểm tra `count by`, sửa match key/nguồn hoặc tổng hợp hợp lệ. |
| `multiple matches for labels: grouping labels must ensure unique matches` | Sau group matching, các series đầu ra có thể không phân biệt duy nhất | Kiểm tra nhãn output, chiều group và nhãn được mang từ phía one. |

Thông báo phụ thuộc loại toán tử, nhãn, phiên bản và tập dữ liệu. Không nên quyết định sửa chỉ bằng một cụm từ mà bỏ qua biểu thức và cardinality thực tế.

## 8. `group_left`, `group_right` và nhãn bổ sung

### 8.1. Hình dung đúng chiều

```mermaid
flowchart TB
    A["Left: nhiều route của instance A"] --> C["group_left: nhiều Left → một Right"]
    B["Right: một owner_info của instance A"] --> C
    C --> D["Output: giữ route, có thể thêm team từ Right"]

    E["Left: một tổng requests của instance B"] --> G["group_right: một Left → nhiều Right"]
    F["Right: nhiều status của instance B"] --> G
    G --> H["Output: giữ chi tiết status của Right"]
```

`group_left` và `group_right` chỉ áp dụng cho nhóm toán tử **arithmetic**, **comparison** và trong các phiên bản PromQL hỗ trợ, **trigonometric binary operators**. Chúng **không** áp dụng với phép tập hợp `and`, `or`, `unless`.

### 8.2. Danh sách nhãn trong ngoặc sau group modifier

```promql
api_requests_per_second
  * on (cluster, instance) group_left(team)
service_owner_info{source="primary"}
```

Ở đây:

- `on(cluster,instance)` chỉ định **khóa ghép**.
- `group_left` cho phép **nhiều series ở trái** dùng cùng một series unique ở phải.
- `group_left(team)` yêu cầu lấy thêm nhãn `team` **từ phía one (bên phải)** vào output.

Không đặt `team` đồng thời trong danh sách `on(...)` và danh sách nhãn bổ sung `group_left(team)`: cùng một label không được nằm ở cả hai danh sách trong ngữ nghĩa `on` cùng group modifier.

Với `group_right(...)`, chiều ngược lại: các nhãn được nêu lấy từ **phía one (bên trái)**.

### 8.3. Vẫn phải đảm bảo **từng output series duy nhất**

Ngay cả sau khi unique phía one, hãy kiểm tra nhãn của kết quả cuối. Nếu thiết kế matching loại quá nhiều nhãn phân biệt hoặc dùng label copying không phù hợp, PromQL có thể báo lỗi:

```text
multiple matches for labels:
grouping labels must ensure unique matches
```

Không nên giải quyết bằng cách đổi `group_left` thành `group_right` cho hết lỗi: phải xem **phía nào thực sự nhiều** theo match key và các series output có đủ nhãn để nhận diện riêng hay không.

## 9. Những lỗi đặc trưng khi kết hợp metrics Kubernetes

Prometheus service discovery từ Kubernetes có thể gắn:

- `cluster`, `namespace`, `pod`, `container`, `node`, `job`, `instance`.
- Nhãn triển khai như `service`, `endpoint`, `prometheus_replica` hoặc `monitor`.
- Metadata phiên bản như `uid`, `owner_kind`, `owner_name`.

Nhưng **không phải mọi metric đều có tất cả các nhãn này**. Những metric `*_info` có thể khác với metrics application; việc relabeling có thể chuyển tên nhãn hoặc loại bớt chúng trước ingest.

### 9.1. Chỉ join theo `pod` có thể sai

Hai namespace đều có Pod tên `api-0`:

```text
pod_cpu_usage{cluster="prod",namespace="payments",pod="api-0"} 0.2
pod_cpu_usage{cluster="prod",namespace="orders",pod="api-0"}   0.4

pod_owner_info{cluster="prod",namespace="payments",pod="api-0",owner="billing"} 1
pod_owner_info{cluster="prod",namespace="orders",pod="api-0",owner="orders"}   1
```

Nếu join:

```promql
pod_cpu_usage
  * on (pod) group_left(owner)
pod_owner_info
```

thì bên phải có **hai series cùng khóa pod=api-0**. Cần dùng:

```promql
pod_cpu_usage
  * on (cluster, namespace, pod) group_left(owner)
pod_owner_info
```

**Chỉ đúng khi** ba nhãn có ở cả hai vế và một Pod có **một** owner record theo chính khóa này tại mốc đánh giá. Với controller/owner metadata phức tạp có nhiều loại owner hoặc cùng Pod được tái tạo, phải kiểm tra uniqueness thêm.

### 9.2. Pod recreate và `uid`

Một Pod tên `api-0` có thể được tạo lại với UID khác trong vòng đời dài. Trong một giai đoạn thay thế hoặc khi truy vấn lịch sử, các series khác nhau có thể cùng `(cluster,namespace,pod)` nhưng khác `uid`.

Nếu đang quan tâm **cùng đối tượng vật lý theo UID**, thêm `uid` vào match key có thể hợp lý **nếu cả hai vế có UID đúng**. Nếu bên trái **không có UID**, thêm `on(uid)` khiến hai phía không match hoặc các series rơi vào nhóm nhãn thiếu.

Không tự chọn `uid` hoặc `pod` là khóa chuẩn chung cho mọi metric; phải xác định **đơn vị thực thể** mà hai vector đang biểu diễn.

### 9.3. Nhiều `ServiceMonitor` hoặc `PodMonitor` scrape cùng endpoint

Một endpoint được phát hiện bởi hai scrape jobs/monitor configurations có thể tạo metrics khác nhau ở `job`, `service`, `endpoint` hoặc nhãn monitoring khác. Sau khi join chỉ `on(instance)`, hai series này trở thành **một match key** mặc dù chúng xuất phát từ hai cấu hình scrape riêng.

Ví dụ:

```text
{instance="10.0.0.7:10250",service="monitor-a",endpoint="https"} 1
{instance="10.0.0.7:10250",service="monitor-b",endpoint="https"} 1
```

Không nhất thiết cả hai cùng sai, nhưng nếu ý định là một record metadata duy nhất cho instance, ta cần:

1. Kiểm tra những ServiceMonitor/PodMonitor/scrape jobs thực sự đang hoạt động.
2. Chọn nguồn metrics được tin cậy hoặc loại scrape trùng theo cấu hình vận hành.
3. Chỉ gộp các info series giống nghĩa nếu có quy tắc rõ ràng; đừng cộng hai bản info gauge `1` rồi nghĩ kết quả `2` là giá trị nghiệp vụ đúng.
4. Nếu có HA replicas được hợp nhất trong remote backend, kiểm tra cơ chế **deduplication HA** trước khi truy vấn join nhiều metrics.

### 9.4. Nhãn `cluster` dễ thiếu trong query layer tổng hợp

Trong một Prometheus local, `instance` đôi khi đủ phân biệt. Nhưng ở một query layer đọc từ nhiều cluster, cùng `instance` có thể xuất hiện nhiều lần (đặc biệt với IP riêng trong từng mạng).

Kiểm tra:

```promql
count by (instance) (
  kube_node_info
) > 1
```

Nếu có, xem các nhãn `cluster`, `namespace`, `job` và `replica`:

```promql
kube_node_info{instance="10.0.0.7:10250"}
```

Tên metric và địa chỉ trong ví dụ là minh họa; cần dùng metric thực sự có trong TSDB. Một query layer có thể đưa thêm nhãn ngoài các nhãn metric gốc. Nếu muốn join qua nhiều nguồn, **khóa phải duy nhất trong không gian dữ liệu mà query engine đang thấy**, không chỉ trong một Prometheus riêng.

## 10. Federation, remote write và HA replica: vấn đề ẩn sau “trùng”

### 10.1. Hai replica cùng scrape target

Hai Prometheus HA replicas có thể scrape cùng một endpoint rồi gửi metrics đến một backend. Nếu backend giữ nhãn:

```text
{cluster="prod-a",instance="api-1",replica="prom-a"} ...
{cluster="prod-a",instance="api-1",replica="prom-b"} ...
```

thì đó là **hai series hợp lệ về mặt nhãn**, nhưng một join `on(cluster,instance)` coi chúng là **cùng khóa**. Nếu cả hai phía join cũng có hai bản replica, cardinality dễ trở thành **2:2**.

Không nên thêm `replica` vào match key chỉ vì thấy hai series. Điều đó có thể vô tình ghép replica A ở phía metrics với replica A của một hệ thống metadata khác không cùng vòng đời, hoặc làm mất data khi một phía không có nhãn replica.

### 10.2. Ba hướng xử lý HA

1. **Deduplication ở query layer**: dùng tính năng dành riêng cho HA của backend nếu có, để query thấy một bản logic cho mỗi series cần thiết.
2. **Chọn nguồn duy nhất có chủ đích** khi câu hỏi chỉ yêu cầu một replica, đồng thời biết rằng replica này có thể down.
3. **Tổng hợp/dedup theo nhãn** chỉ khi số liệu và ngữ nghĩa cho phép. Với info gauge luôn bằng `1` và nhãn metadata đồng nhất, `max by(...)` có thể giữ một bản giá trị logic; nhưng cần kiểm tra những nhãn bị bỏ không chứa thông tin mâu thuẫn.

Ví dụ kiểm tra số bản HA:

```promql
count by (cluster, instance) (
  service_owner_info
) > 1
```

Rồi khảo sát:

```promql
count by (cluster, instance, replica) (
  service_owner_info
)
```

Nếu query layer đã dedup các replica, cả hai câu hỏi có thể không thấy duplicate HA, nhưng vẫn có thể có duplicate khác do `source`/`team`/`endpoint`.

### 10.3. Hậu quả với recording/alerting rules

Một recording rule có binary join N:M có thể **không tạo được dữ liệu mới** trong lần đánh giá lỗi. Alerting rule dựa trên phép join đó cũng có thể thất bại khi evaluate, tạo khoảng trống hoặc báo lỗi rule group. Không được nhìn dashboard thiếu series rồi kết luận dịch vụ khỏe.

Nên theo dõi tình trạng đánh giá rules trong Prometheus, cấu hình cảnh báo rule evaluation failure và kiểm tra logs khi có lỗi join. Trong hệ thống nhiều replica, cần hiểu recording rules chạy trên **nguồn dữ liệu mà từng engine có thể truy vấn**, không tự thấy mọi shard nếu thiếu lớp tổng hợp.

## 11. Một quy trình chẩn đoán N:M trước khi sửa

Đây là trình tự phù hợp khi thấy query báo lỗi nhưng chưa biết nhãn nào gây ra.

### Bước 1 — Tách biểu thức thành hai instant vector

Giả sử query thất bại:

```promql
sum by (cluster, instance, status) (
  rate(http_requests_total{job="api"}[5m])
)
/
on (cluster, instance) group_left(team)
service_owner_info{job="inventory"}
```

Đặt tên tạm trong tư duy:

```text
L =
  sum by (cluster, instance, status) (
    rate(http_requests_total{job="api"}[5m])
  )

R =
  service_owner_info{job="inventory"}

K = (cluster, instance)
```

Chạy **riêng L**, **riêng R** tại cùng thời điểm lỗi. Quan sát labels của ít nhất một mẫu ở mỗi phía; đảm bảo input thực sự là instant vector và metric có dữ liệu.

### Bước 2 — Xác nhận đúng khóa match

Vì query dùng `on(cluster, instance)`, tất cả nhãn khác như `status`, `job`, `endpoint`, `source`, `team` đều **không tham gia match key**.

Đừng lấy số lượng series **toàn query** làm kết luận: một vế có 5.000 series vẫn có thể là one-side hợp lệ nếu 5.000 khóa khác nhau. Cần xét **số series trên mỗi khóa**.

### Bước 3 — Đếm đúng hai biểu thức theo K

```promql
# L: đo số series trên mỗi match key.
count by (cluster, instance) (
  sum by (cluster, instance, status) (
    rate(http_requests_total{job="api"}[5m])
  )
) > 1
```

```promql
# R: kiểm tra phía one theo group_left.
count by (cluster, instance) (
  service_owner_info{job="inventory"}
) > 1
```

Với `group_left`, **R phải unique theo K**. Các nhóm count trái lớn hơn 1 là **được dự kiến** nếu muốn giữ chi tiết status; nhóm count phải lớn hơn 1 chính là thứ cần điều tra.

### Bước 4 — Mở đúng khóa vi phạm và nhìn các nhãn phân biệt

Nếu R cho biết:

```text
{cluster="prod-a",instance="api-1"} 2
```

hãy chạy:

```promql
service_owner_info{
  job="inventory",
  cluster="prod-a",
  instance="api-1"
}
```

Đọc toàn bộ các label sets. Chúng khác nhau do `source`, `team`, `endpoint`, `replica`, `uid` hay `namespace`? Nhãn khác nhau **không nhất thiết được thêm vào `on`**. Hãy xác định chúng là:

- **Một phần định danh thực thể** cần đưa vào match key?
- **Nguồn dữ liệu trùng** cần loại/dedup?
- **Metadata mâu thuẫn** cần sửa tại nguồn?
- **Nhiều phần tử hợp lệ** vì nghiệp vụ thực sự có quan hệ N:M?

### Bước 5 — Chọn kiểu sửa nhỏ nhất nhưng đúng nghĩa

| Nguyên nhân | Hành động có căn cứ | Không nên làm |
|---|---|---|
| Cùng instance ở nhiều cluster | Ghép theo `(cluster,instance)` khi hai vế có nhãn tương thích | Chỉ `on(instance)` rồi ép `group_left`. |
| Nhiều status/route ở một phía | `group_left`/`group_right` đúng chiều, hoặc tổng hợp về khóa nếu không cần chi tiết | Dùng one-to-one và coi series dư là lỗi exporter. |
| Metadata từ `primary` và `legacy` | Chọn nguồn sự thật, kiểm tra unique rồi join | `sum` hai owner info khác nhau. |
| Một instance có nhiều owner thật | Xem lại mô hình quan hệ, cần thiết kế riêng | Chọn ngẫu nhiên một owner bằng Top 1. |
| HA replicas trùng | Dedup phù hợp tại query layer / chọn nguồn có chủ đích | Bỏ nhãn replica vô điều kiện rồi cộng dữ liệu trùng. |
| Cần lọc series có metadata hiện diện | Dùng `and on(K)` khi chỉ hỏi “có tồn tại” | Dùng phép nhân N:M để lọc. |
| Missing labels | Sửa instrumentation/target relabeling và kiểm tra giá trị nhãn thật | Thêm nhãn thiếu vào `on` rồi kết luận join đã đúng. |

### Bước 6 — Kiểm tra cả “unique” và “coverage”

Ngay cả sau khi vế R unique:

```promql
count by (cluster, instance) (
  service_owner_info{job="inventory",source="primary"}
) > 1
```

trả rỗng, **chưa chắc tất cả L đều có metadata**. Kiểm tra phần không ghép:

```promql
sum by (cluster, instance, status) (
  rate(http_requests_total{job="api"}[5m])
)
unless on (cluster, instance)
service_owner_info{job="inventory",source="primary"}
```

Nếu biểu thức `unless` có kết quả, đó là các nhóm trái **không có record metadata primary**. Cần quyết định liệu chúng có được phép thiếu thông tin hay đó là lỗi instrument/discovery.

Ngược lại, kiểm tra các metadata records không có metrics nghiệp vụ:

```promql
service_owner_info{job="inventory",source="primary"}
unless on (cluster, instance)
sum by (cluster, instance) (
  rate(http_requests_total{job="api"}[5m])
)
```

Trong môi trường thực tế, hai bên có thể không luôn có dữ liệu tại cùng mốc do exporter mới khởi động, scrape trễ hoặc sample stale; không coi mọi kết quả unmatched là sai nghiệp vụ mà chưa xem thời gian.

### Bước 7 — Truy vấn lại cùng timestamp và giám sát sau sửa

Xác minh:

1. Phép join không còn lỗi.
2. Số series kết quả phù hợp với **số thực thể/chiều dữ liệu mong muốn**, không tăng bất thường.
3. Các giá trị có ý nghĩa: nhân info gauge `1` không đổi rate, chia rate cho total đúng đơn vị, không chia cho 0.
4. Những series unmatched đã được giải thích.
5. Không còn duplication xuất hiện khi thay đổi source, replica hoặc namespace ở các mốc tiếp theo.

## 12. Khi lỗi chỉ xuất hiện theo thời gian

### 12.1. Query instant hoạt động nhưng dashboard range lỗi

Một instant query lúc 14:00 có thể thành công, còn range query từ 13:00–14:00 có thể lỗi nếu tại 13:25 **tạm thời có hai metadata records cùng khóa** (ví dụ trong rolling update).

Range query đánh giá biểu thức nhiều lần theo `start + n × step`. Một evaluation timestamp trong range vi phạm uniqueness có thể làm range query **thất bại**; query instant “bây giờ” thành công không chứng minh quá khứ không có duplicate.

Để kiểm tra tại một thời điểm:

```bash
curl -G 'http://localhost:9090/api/v1/query' \
  --data-urlencode 'query=count by (cluster,instance) (service_owner_info{job="inventory"}) > 1' \
  --data-urlencode 'time=2026-12-01T13:25:00Z'
```

Ví dụ timestamp chỉ để minh họa. Hãy dùng thời điểm thật theo logs/range query và timezone phù hợp. Kiểm tra nhiều mốc quanh lỗi, nhất là trước/sau deployment, thay đổi discovery hoặc HA failover.

### 12.2. Đếm theo thời gian để tìm đột biến

```promql
count by (cluster, instance) (
  service_owner_info{job="inventory"}
) > 1
```

Đưa **biểu thức chẩn đoán này** vào một range query có `step` phù hợp: các series có count lớn hơn 1 chỉ xuất hiện ở những mốc vi phạm. Khi đó có thể thấy một record trùng kéo dài bao lâu.

Nếu cần tránh đánh mất những khoảng trùng ngắn do step thưa, giảm step hợp lý khi điều tra hoặc truy vấn instant tại mốc lỗi được lưu trong log. Một lỗi chỉ tồn tại vài giây có thể không xuất hiện trong range query quá thưa.

### 12.3. Lookback, stale marker và delayed discovery

Các series được chọn tại một evaluation timestamp chịu ngữ nghĩa **lookback** và **staleness** của PromQL. Một nguồn metadata cũ còn được nhìn thấy trong khoảng lookback có thể cùng tồn tại với record mới; một marker stale có thể chấm dứt việc chọn record cũ sớm hơn.

Vì vậy:

- Không mặc định “đã xóa Pod rồi thì chắc không còn series cũ ở mốc lịch sử”.
- Không coi mọi duplicate trong quá khứ là hai exporter đang hoạt động ở hiện tại.
- Không cố giải quyết duplicate bằng cách đặt một ngưỡng `[5m]` ngẫu nhiên; phải hiểu sự kiện đã tạo các series song song.

### 12.4. Truy vấn raw labels trên query layer tương ứng

Nếu Grafana dùng Thanos, Mimir hoặc một query layer tổng hợp, cần chạy truy vấn chẩn đoán **trên chính datasource đó**. Chỉ nhìn Prometheus local có thể không thấy duplicate được tạo ra khi gộp nhiều cluster/replica.

Ngược lại, nếu lỗi chỉ xuất hiện trong một recording rule chạy ở một Prometheus, kiểm tra đúng nguồn series mà rule engine ấy thấy; đừng thay nguồn truy vấn rồi cho rằng kết quả không có duplicate là đủ.

## 13. Lỗi dữ liệu khác nhưng dễ bị nhầm với many-to-many

| Hiện tượng | Ý nghĩa | Phân biệt |
|---|---|---|
| **N:M error** | Nhiều series cùng khóa ở phía bắt buộc unique | `count by(K)(side) > 1`. |
| **Không có kết quả** | Không có nhãn match, metric vắng hoặc binary op loại unmatched | Xem từng vế và `unless on(K)`. |
| **Kết quả ít hơn dự kiến** | Chọn khóa quá chặt, nhãn khác tên/giá trị | So nhãn thực tế, ví dụ `cluster`/`namespace`. |
| **Kết quả tăng gấp đôi** | Có thể cộng trùng replicas hoặc nhiều nguồn trước/sau join | Kiểm tra duplicate raw data, `sum` và dedup. |
| **`many-to-one matching must be explicit`** | Một phía nhiều nhưng chưa khai báo group modifier | Dùng `group_left`/`group_right` đúng chiều. |
| **Duplicate result labels** | Output labels không còn định danh riêng các series sau group matching | Kiểm tra nhãn đầu ra và nhãn include từ one-side. |
| **Vector/scalar type error** | Dùng kiểu không phù hợp, ví dụ range vector trong phép toán instant | Đặt hàm `rate`/`sum_over_time` để tạo instant vector hợp lệ. |
| **NaN/Inf** | Phép chia cho 0 hoặc input không hữu hạn | Kiểm tra mẫu số, nguồn dữ liệu, quy tắc arithmetic. |
| **Native histogram type mismatch** | Phép toán không hỗ trợ tổ hợp mẫu float/histogram | Xem warnings/infos, đối chiếu loại mẫu. |

Các lỗi trên có thể cùng xuất hiện trong một biểu thức lớn. Cần kiểm tra **phép ghép trước**, sau đó mới đánh giá logic so sánh, lọc nhãn hoặc hàm tổng hợp ở bước ngoài.

### 13.1. `bool` không giúp chữa N:M

```promql
metric_a
  == bool on (cluster, instance)
metric_b
```

`bool` đổi ngữ nghĩa trả kết quả của **comparison** (đúng/sai thành 1/0 với những cặp match phù hợp), **không bỏ yêu cầu uniqueness của vector matching**. Với match key trùng không hợp lệ, phép so sánh `bool` vẫn có thể lỗi. Các series **không có match** cũng không tự được trả về 0 chỉ nhờ `bool`.

### 13.2. `on()` rỗng rất dễ tạo một match group khổng lồ

```promql
metric_a * on() group_left metric_b
```

`on()` không liệt kê nhãn nào, về nguyên tắc mọi series cùng thuộc **một nhóm match trống**. Nếu vế phải có **hơn một** series, `group_left` vi phạm yêu cầu unique ngay tại nhóm đó.

Chỉ dùng `on()` khi cố ý xây phép toán không theo nhãn và đã hiểu rõ cardinality, chẳng hạn một vế có đúng **một** mẫu tổng hợp toàn cục. Trong đa số phép join metrics theo host/service, cần match key định danh thực thể rõ ràng.

### 13.3. Không dựa vào thứ tự output

Kết quả của hai vector không được ghép theo “dòng đầu với dòng đầu”. Việc Prometheus hoặc Grafana liệt kê các series theo một thứ tự nào đó không ảnh hưởng cách matching.

Hai vector có thể có số phần tử bằng nhau nhưng vẫn N:M theo một khóa; ngược lại, tổng số phần tử rất khác nhưng hợp lệ với `group_left` nếu phía one unique. Luôn xem **labels**, không xem thứ tự dòng.

## 14. Các bài thực hành có lời giải

### 14.1. Bài 1 — xác định cardinality từ dữ liệu

Giả sử:

```text
L:
  {job="api",instance="a",method="GET"}  10
  {job="api",instance="a",method="POST"} 20
  {job="api",instance="b",method="GET"}  15

R:
  {job="api",instance="a",team="red"} 1
  {job="api",instance="b",team="blue"} 1
```

**Hỏi:** với khóa `on(job,instance)`, số series trên mỗi phía là bao nhiêu? Hướng group nào phù hợp?

**Lời giải:** tại `a`, L=2, R=1 nên là **N:1**; tại `b`, L=1, R=1. `group_left(team)` phù hợp nếu muốn giữ hai method và bổ sung team từ R. `group_right` không đúng với cấu trúc tổng thể này vì phía left không unique tại a.

### 14.2. Bài 2 — thêm một record metadata mâu thuẫn

Thêm vào R của bài 1:

```text
{job="api",instance="a",team="green"} 1
```

**Hỏi:** tại khóa `(job="api",instance="a")`, cardinality và hành vi `group_left` thay đổi thế nào?

**Lời giải:** L=2, R=2; đó là **N:M** và `group_left` lỗi vì R không unique. Cần xem vì sao có hai owner `red`/`green`, chọn nguồn đúng hoặc điều chỉnh mô hình owner; không chọn ngẫu nhiên team.

### 14.3. Bài 3 — tìm khóa vi phạm bằng PromQL

Viết truy vấn tìm những `(job,instance)` của `service_owner_info` có hơn một series.

**Lời giải:**

```promql
count by (job, instance) (
  service_owner_info
) > 1
```

Phải chạy trên **đúng nguồn dữ liệu và thời điểm** phát sinh lỗi; kết quả rỗng tại hiện tại không đảm bảo dữ liệu lịch sử không từng trùng.

### 14.4. Bài 4 — thiếu `cluster` trong match key

```text
R:
  {cluster="east",instance="api-1",team="a"} 1
  {cluster="west",instance="api-1",team="b"} 1
```

L cũng có hai series `instance="api-1"` tương ứng ở east/west. Tại sao `on(instance)` thất bại với `group_left(team)`, và nên sửa gì?

**Lời giải:** R có 2 series cùng khóa `instance="api-1"`; dùng `on(cluster,instance)` để phân biệt **nếu cluster thật sự có ở cả hai phía và cùng định danh môi trường**. Nếu một phía không có cluster, phải sửa schema hoặc dữ liệu trước, không chỉ thêm nhãn vào query.

### 14.5. Bài 5 — chọn source primary

Metadata:

```text
{instance="a",source="primary",team="payments"} 1
{instance="a",source="legacy",team="platform"}  1
```

**Hỏi:** cách kiểm tra trước khi dùng nguồn primary để join?

**Lời giải:** trước tiên xác nhận primary là owner **đúng về nghiệp vụ**, rồi:

```promql
count by (instance) (
  service_owner_info{source="primary"}
) > 1
```

Nếu không có khóa trùng và các instance có metadata đầy đủ, dùng:

```promql
api_requests_per_second
  * on (instance) group_left(team)
service_owner_info{source="primary"}
```

Ví dụ này giả định `instance` đủ phân biệt; trong môi trường nhiều cluster, nên bao gồm cluster.

### 14.6. Bài 6 — hợp lệ 1:1 sau tổng hợp

Vế trái chứa request rate theo `status`, vế phải là tổng rate mỗi `instance`. Muốn tính **tỷ lệ lỗi 5xx của mỗi instance**, đề xuất biểu thức không cần group_left:

**Lời giải:**

```promql
sum by (cluster, instance) (
  rate(http_requests_total{status=~"5[0-9]{2}"}[5m])
)
/
on (cluster, instance)
sum by (cluster, instance) (
  rate(http_requests_total[5m])
)
```

Sau `sum by`, mỗi vế có tối đa **một series cho mỗi `(cluster,instance)`**. Vì vậy 1:1 là phù hợp. Kiểm tra **mẫu số >0** và tập nhãn/filters ở hai vế thống nhất; những instance không có 5xx series có thể không có kết quả tỷ lệ, trừ khi bổ sung logic zero một cách có chủ đích.

### 14.7. Bài 7 — vì sao `count by(...)` phải dùng đúng biểu thức?

Query thực tế:

```promql
sum by (cluster, instance, status) (
  rate(http_requests_total{job="api"}[5m])
)
```

**Hỏi:** có thể dùng `count by(cluster,instance)(http_requests_total)` để khẳng định cardinality của vế này không?

**Lời giải:** không đủ. `rate` có thể loại series không đủ mẫu và `sum by` đã gộp các nhãn khác. Phải đếm **sau cả hai bước**, trên instant vector đúng như vế tham gia join.

### 14.8. Bài 8 — khi nào `and` chấp nhận nhiều-nhiều?

L có 3 series theo route, R có 2 metadata records cùng instance. Query:

```promql
api_requests_per_second
  and on (instance)
service_owner_info
```

**Hỏi:** có lỗi N:M không và có thêm nhãn `team` không?

**Lời giải:** **không lỗi vì `and` là phép tập hợp many-to-many**; nó giữ các series L nếu có ít nhất một series R match. Nhưng **không chuyển team** vào L và **không tạo tích Descartes**.

### 14.9. Bài 9 — `bool` có chữa duplicate RHS?

Truy vấn:

```promql
metric_a == bool on(instance) metric_b
```

Nếu phía cần unique có nhiều series cùng `instance`, `bool` có sửa được không?

**Lời giải:** không. `bool` đổi cách biểu diễn kết quả so sánh của **cặp đã match hợp lệ**, không bỏ ràng buộc vector matching.

### 14.10. Bài 10 — thiếu key và kết quả rỗng

L có nhãn `cluster="east"`, R chỉ có `instance`. Sau khi đổi `on(instance)` sang `on(cluster,instance)` để tránh duplicate, query trả rỗng.

**Lời giải:** R không có cluster nên khóa không còn trùng với L. Cần xem metadata thực tế, sửa exporter/label schema hoặc chọn cách ghép đúng ngữ nghĩa; **không** coi query rỗng là dấu hiệu lỗi đã được xử lý.

### 14.11. Bài 11 — HA replicas

Một backend có hai series cùng `(cluster,instance)`, khác `replica="prom-a"` và `replica="prom-b"`; metrics R có hai bản tương tự.

**Hỏi:** vì sao `on(cluster,instance)` có thể thành 2:2, và có nên thêm `replica` vào `on(...)` không?

**Lời giải:** vì nhãn replica bị bỏ khỏi khóa nên mỗi phía có 2 series cùng khóa. Thêm replica vào key chỉ đúng nếu **hai vế chia sẻ cùng định nghĩa replica** và thật sự muốn ghép từng bản. Thông thường cần xem **HA deduplication** và thiết kế nhận diện series logic của backend, không chỉ sửa cú pháp.

### 14.12. Bài 12 — kiểm tra coverage sau khi dedup

Sau khi lọc R bằng `source="primary"`, `count by(cluster,instance)(R)>1` trả rỗng. Điều gì vẫn có thể sai?

**Lời giải:** có thể một số L **không có** record primary. Kiểm tra:

```promql
api_requests_per_second
  unless on (cluster, instance)
service_owner_info{source="primary"}
```

Nếu có kết quả, đó là các L series không có match R. Cần quyết định có hợp lệ hay không theo inventory và hệ thống owner.

### 14.13. Bài 13 — nhiều series nhưng không nhất thiết N:M

L có 10.000 time series với các khóa instance khác nhau, R có 10.000 info series cũng có các khóa instance tương ứng và duy nhất. Quan hệ là gì?

**Lời giải:** **1:1**, dù mỗi vế có 10.000 series. Cardinality join được xác định bằng **số series trên mỗi match key**, không phải tổng số series.

### 14.14. Bài 14 — lỗi chỉ xuất hiện ở lịch sử

Dashboard range query 1 giờ bị N:M, nhưng instant query tại `now()` (thời điểm hiện tại) không lỗi. Có nhất thiết engine hoặc API bị sai không?

**Lời giải:** không. Một mốc lịch sử có thể từng có duplicate metadata trong rollout/HA failover. Query lại tại timestamp lỗi bằng `/api/v1/query?time=...`, dùng `count by(K)(R)>1` và đối chiếu staleness/discovery. Trong PromQL không có một hàm `now()` chuẩn được dùng ở đây; ý của câu là **instant query ở thời điểm hiện tại**.

### 14.15. Bài 15 — sửa lỗi bằng `max by` có luôn đúng không?

Hai owner records khác nhau `team="payments"` và `team="platform"`, đều có giá trị `1`. Nếu viết:

```promql
max by (cluster, instance) (
  service_owner_info
)
```

có tạo được vector duy nhất theo khóa không, và có giải quyết ownership không?

**Lời giải:** nó có thể tạo một series mỗi `(cluster,instance)` với giá trị 1, nhưng **nhãn `team` bị loại**. Nó **không quyết định ai là owner đúng**. Nếu sau đó nhân vào metric ứng dụng, kết quả chỉ phản ánh điều kiện tồn tại một info value tương ứng, không phải enrich owner metadata.

### 14.16. Lab ngắn với Prometheus/Grafana

1. Chọn một phép ghép thật trong hệ thống, ghi rõ **L**, **R** và danh sách nhãn **K** trong `on(...)` hoặc những nhãn còn lại của `ignoring(...)`.
2. Chạy `count by(K)(L)` và `count by(K)(R)` tại một timestamp cụ thể. Xác nhận phía **one** có count tối đa 1 cho mỗi khóa.
3. Lọc những khóa count >1; mở các series thô để xem nhãn phân biệt.
4. Giải thích ngữ nghĩa từng nhãn khiến series trùng: environment, cluster, namespace, UID, scrape endpoint, job, replica hay owner.
5. Chọn một cách sửa **có căn cứ**: thay key, lọc nguồn, tổng hợp hoặc đổi sang phép tập hợp nếu chỉ cần existence.
6. Dùng `unless on(K)` để kiểm tra các phần tử **không có match** sau khi sửa.
7. Chạy lại query ở timestamp lỗi cũ; sau đó dùng range query bao trùm rollout/HA failover nếu cần.
8. Nếu phép join dùng cho alert, kiểm tra kết quả rule, labels và số đối tượng vi phạm; không dùng `topk`/`limit` ngẫu nhiên để che tình trạng dư series.

**Tiêu chí hoàn thành:** người học không chỉ “làm hết lỗi” mà còn giải thích được **khóa ghép**, **phía phải duy nhất hay phía trái duy nhất**, **nhãn phân biệt thật**, và **coverage sau khi sửa**.

## 15. Checklist trước khi dùng vector matching

- [ ] Hai vế đều là **instant vectors** tại thời điểm ghép, hoặc biểu thức đã tạo kết quả hợp lệ cho binary operator.
- [ ] Đã xác định rõ **thực thể cần ghép**: instance, Pod, node, service, namespace hay cluster.
- [ ] Đã chọn khóa `on(...)` hoặc danh sách `ignoring(...)` dựa trên **nhãn thực có ở cả hai vế** và cùng ý nghĩa.
- [ ] Đã chạy `count by(K)(L)>1` và `count by(K)(R)>1` khi cần để hiểu cardinality.
- [ ] Nếu dùng `group_left`, **vế phải unique theo K**.
- [ ] Nếu dùng `group_right`, **vế trái unique theo K**.
- [ ] Nếu cả hai vế đều có count >1 cho cùng K, **không** coi group modifiers là giải pháp N:M.
- [ ] Nếu cần thêm nhãn từ phía one, danh sách `group_left(extra)`/`group_right(extra)` đã được kiểm tra về ý nghĩa và tính duy nhất output.
- [ ] Đã xem xét trường hợp **nhãn thiếu/rỗng** và các nhãn `cluster`/`namespace`/`uid`/`replica`.
- [ ] Nếu có nhiều nguồn metadata, đã xác định nguồn sự thật thay vì dedup ngẫu nhiên.
- [ ] Nếu kết quả join mất series, đã kiểm tra những phần tử unmatched bằng `unless on(K)`.
- [ ] Nếu query dùng cho dashboard/rules, đã kiểm tra các mốc lịch sử và thay đổi cardinality trong rollout/HA failover.
- [ ] Không dùng `count`, `sum`, `max` chỉ để “làm query chạy” nếu chúng làm mất thông tin nghiệp vụ quan trọng.
- [ ] Đã kiểm tra số series kết quả, giá trị, labels output, và chi phí cardinality/query sau khi sửa.

## 16. Tóm tắt trọng tâm

**Lỗi many-to-many là lỗi về tính duy nhất của khóa ghép tại thời điểm đánh giá, không mặc định là lỗi time series trùng hoàn toàn trong TSDB.** Một số chiều nhãn có thể làm các series hoàn toàn khác nhau ở đầu vào nhưng trở thành cùng nhóm khi dùng `on(...)` hoặc `ignoring(...)`.

Ba nguyên tắc nên nhớ:

1. **Đếm trước khi ghép:** dùng `count by (match_labels) (expression) > 1` trên **đúng biểu thức hai vế**, tại cùng timestamp. Đừng chỉ đếm dữ liệu thô nếu vế join đã `rate`, `sum` hoặc lọc.
2. **Đúng chiều group:** `group_left` cho **nhiều bên trái, một bên phải**; `group_right` cho **một bên trái, nhiều bên phải**. Phép toán arithmetic/comparison không cho phép nhiều-nhiều tùy ý.
3. **Sửa theo dữ liệu thật:** mở khóa match, tìm nhãn phân biệt, xác định source/cluster/namespace/UID/replica, chọn giải pháp phù hợp. **Giữ đúng nghĩa và coverage** quan trọng hơn việc làm mất thông báo lỗi.

Với bài toán chỉ cần **lọc theo sự tồn tại**, các phép tập hợp `and`, `or`, `unless` có ngữ nghĩa many-to-many và không yêu cầu one-side unique như phép toán số; nhưng chúng **không tự enrich nhãn metadata từ vector phải**.

## Tài liệu tham khảo

- [Prometheus — Operators / Vector matching](https://prometheus.io/docs/prometheus/latest/querying/operators/#vector-matching): `on`, `ignoring`, one-to-one, many-to-one, `group_left`/`group_right` và giới hạn cardinality.
- [Prometheus — Operators / Logical and set binary operators](https://prometheus.io/docs/prometheus/latest/querying/operators/#logical-set-binary-operators): `and`, `or`, `unless` và lý do phép tập hợp hỗ trợ multiple matches.
- [Prometheus — Operators / Aggregation operators](https://prometheus.io/docs/prometheus/latest/querying/operators/#aggregation-operators): `count by`, `sum by`, `max by`, cùng vai trò của nhãn khi tổng hợp.
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): instant vector selectors, thời điểm đánh giá, lookback, stale series và nhãn không tồn tại.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): `/api/v1/query`, `time`, `/api/v1/query_range` và chẩn đoán theo timestamp.
- [Prometheus — Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): đánh giá rules và ảnh hưởng khi truy vấn thất bại.
- [Prometheus — Metric and label naming](https://prometheus.io/docs/practices/naming/): thiết kế nhãn định danh ổn định và tránh cardinality không cần thiết.
- [Red Hat — Prometheus many-to-many matching example](https://access.redhat.com/solutions/6041261): ví dụ chẩn đoán duplication do nhiều nguồn metadata trong môi trường OpenShift.
