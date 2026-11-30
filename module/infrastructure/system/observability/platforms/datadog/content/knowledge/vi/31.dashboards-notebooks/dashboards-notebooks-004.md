# Sử dụng template variables và bộ lọc dùng chung

Một dashboard có thể phục vụ nhiều môi trường, dịch vụ và vùng triển khai nếu các widget dùng chung ngữ cảnh lọc. Người trực chọn `prod → checkout → hcm`, rồi đọc metrics, logs và thay đổi liên quan mà không phải sửa từng query.

Điều quan trọng là **phạm vi dữ liệu thực sự phải đổi theo lựa chọn**. Một dropdown hoạt động nhưng chỉ áp dụng cho một phần widget có thể tạo ra kết luận sai: biểu đồ request đã chuyển sang Checkout, log vẫn của Catalog, còn mẫu số của tỷ lệ lỗi vẫn tính toàn hệ thống.

Bài học dùng một dashboard vận hành demo để thiết kế biến, gắn biến vào query, xử lý nhiều nguồn dữ liệu và kiểm chứng filter dùng chung. Tên metric, service, vùng và số liệu là dữ liệu học tập, không phải cấu hình tích hợp sẵn của Datadog.

## 1. Template variable là tham số của góc nhìn dữ liệu

Trong Datadog, template variables dùng để lọc hoặc nhóm widget động. Một biến có tên, tag/attribute liên quan và giá trị mặc định; cần được gắn vào những widget phù hợp. [Template Variables](https://docs.datadoghq.com/dashboards/template_variables/).

Một mô hình:

```mermaid
flowchart TD
    S["Người xem chọn env, service, region"]
    V["Giá trị template variables"]
    M["Query metrics"]
    L["Query logs"]
    E["Query events"]
    D["Dashboard trong phạm vi được chọn"]

    S --> V
    V --> M
    V --> L
    V --> E
    M --> D
    L --> D
    E --> D
```

Biến không thay dữ liệu gốc, không thêm tag cho record còn thiếu và không tự chuẩn hóa tên môi trường. Nó cung cấp tham số để query chọn tập dữ liệu.

Ví dụ chọn `prod` không đổi một log có giá trị `production` thành `prod`. Chọn service `checkout` không tự biến service frontend `checkout-web` thành cùng một định danh.

Một dashboard dùng chung cần hai phần:

1. Các biến đại diện đúng khái niệm vận hành.
2. Cách mỗi widget chuyển lựa chọn đó thành điều kiện phù hợp với nguồn dữ liệu.

## 2. Phân biệt tên biến, key và value

Giả sử tạo biến:

```text
Tên biến:       environment
Tag key:        env
Giá trị chọn:   prod
```

Ba thành phần khác nhau:

| Thành phần | Ví dụ | Vai trò |
| --- | --- | --- |
| Tên biến | `environment` | Tên tham chiếu trong dashboard |
| Tag/attribute key | `env` | Trường dữ liệu được chọn |
| Value | `prod` | Giá trị người xem muốn lọc |

Vì tên và key không nhất thiết giống nhau, không được suy query chỉ từ nhãn hiển thị.

Với biến tên `environment` gắn vào tag `env`, query metric có thể tham chiếu:

```text
sum:demo.http.requests{$environment}.as_count()
```

Khi chọn prod, ý nghĩa mong đợi là lọc `env:prod`.

Datadog cung cấp cú pháp tham chiếu biến trong query và phần value như `$environment.value`; text widget còn có thể hiển thị key/value theo cú pháp hỗ trợ. [Sử dụng template variables](https://docs.datadoghq.com/dashboards/template_variables/#widgets).

Một bảng đọc cho ví dụ:

```text
$environment        -> ngữ cảnh env:prod
$environment.key    -> env, ở nơi hỗ trợ tham chiếu key
$environment.value  -> prod
```

Không đưa `env:prod` vào vị trí chỉ mong đợi `prod`, vì có thể tạo điều kiện sai như `env:env:prod`.

## 3. Chuẩn bị hợp đồng tag trước khi dùng chung filter

Một bộ biến tối thiểu:

| Tên biến | Key dữ liệu | Ý nghĩa | Default của bài mẫu |
| --- | --- | --- | --- |
| `environment` | `env` | Môi trường triển khai | `prod` |
| `svc` | `service` | Dịch vụ backend | `checkout` |
| `region` | `region` | Vùng triển khai của backend | `*` |

Tên `svc` được dùng để thấy rõ tên biến có thể khác key `service`.

### 3.1. Cùng tên key chưa chắc cùng ý nghĩa

Ví dụ `region` có thể là:

- Vùng đặt backend.
- Vùng cloud của một tài nguyên.
- Vị trí địa lý của người dùng.
- Khu vực kinh doanh trong dữ liệu ứng dụng.

Nếu dashboard dùng bộ lọc vùng backend, không áp dụng nó vào trường vị trí người dùng chỉ vì cả hai có tên “region”.

Tương tự, service frontend và service API có thể là hai định danh riêng. Một dropdown cần hợp đồng rõ về loại service đang chọn.

### 3.2. Giữ value nhất quán

Những cặp sau không tự tương đương:

```text
prod          và production
checkout      và checkout-api
hcm           và ap-southeast-example
team-commerce và Commerce Team
```

Nếu muốn lọc cùng một khái niệm trên nhiều nguồn, có thể:

- Chuẩn hóa telemetry về tên/value thống nhất.
- Giữ ánh xạ có chủ đích ở từng widget hoặc nguồn.
- Tách biến khi hai khái niệm thực sự khác nhau.
- Ghi rõ một vùng dữ liệu dùng scope riêng.

Không giải quyết mọi khác biệt bằng wildcard rộng, vì có thể chọn thêm dữ liệu không liên quan.

## 4. Bộ dữ liệu mẫu để kiểm chứng bộ lọc

Giả sử metric đếm request và failure trong cùng một cửa sổ:

| env | service | region | Requests | Failures |
| --- | --- | --- | --- | --- |
| prod | checkout | hcm | 1.000 | 20 |
| prod | checkout | hanoi | 500 | 5 |
| prod | catalog | hcm | 2.000 | 2 |
| staging | checkout | hcm | 100 | 0 |

Vùng `hcm`, `hanoi` là nhãn ứng dụng giả định của bài học.

Kết quả cần đạt:

| Lựa chọn | Requests mong đợi | Failures mong đợi | Tỷ lệ |
| --- | --- | --- | --- |
| prod, checkout, mọi vùng | 1.500 | 25 | khoảng 1,667% |
| prod, checkout, hcm | 1.000 | 20 | 2% |
| prod, checkout, hanoi | 500 | 5 | 1% |
| staging, checkout, hcm | 100 | 0 | 0% theo dữ liệu mẫu |
| prod, catalog, hcm | 2.000 | 2 | 0,1% |
| prod, checkout hoặc catalog, hcm | 3.000 | 22 | khoảng 0,733% |

Bảng giúp kiểm tra phạm vi bằng phép tính tay. Nếu dashboard không trả những kết quả tương ứng, cần đọc lại query, phép tổng hợp và dữ liệu nguồn.

Trong hệ thống thật, số error logs không nhất thiết bằng số failed requests. Một request có thể tạo nhiều log hoặc không được lưu log. Chỉ dùng quan hệ count như bảng trên nếu nguồn telemetry thực sự có hợp đồng đó.

## 5. Tạo biến và áp dụng vào đúng widget

Luồng thao tác học tập:

1. Mở dashboard được phép chỉnh sửa.
2. Chọn Add Variable.
3. Chọn tag `env`, đặt tên `environment`.
4. Chọn default phù hợp.
5. Chọn các widget cần áp dụng.
6. Lưu và kiểm tra preview.
7. Lặp lại cho `svc` và `region`.

Tạo biến chỉ mới thiết lập bộ điều khiển. Cần kiểm tra từng widget thực sự tham chiếu nó.

Một ma trận áp dụng cho bài mẫu:

| Widget | environment | svc | region | Ghi chú |
| --- | --- | --- | --- | --- |
| Request count | Có | Có | Có | Cùng scope với failure |
| Failure count | Có | Có | Có | Không giữ service cố định |
| Failure rate | Có | Có | Có | Cả tử và mẫu |
| Latency p95 | Có | Có | Có | Cùng định nghĩa backend |
| Error logs chuẩn | Có | Có | Có | Tag chuẩn tương ứng |
| Legacy error logs | Ánh xạ field | Có | Ánh xạ field | Cần kiểm tra schema |
| Deployment events | Có | Có | Khi có tag | Không dùng region nếu event không có nghĩa đó |
| Cluster capacity chung | Có thể | Không trực tiếp | Theo cluster | Ghi rõ phạm vi dùng chung |

Ma trận này là một phần của thiết kế. Nó giúp thấy các ngoại lệ thay vì giả vờ mọi panel luôn lọc giống nhau.

### 5.1. Kiểm tra bằng thay đổi có đối chứng

Đầu tiên chọn `prod → checkout → hcm`, sau đó đổi riêng service sang `catalog`.

Nếu request widget chuyển từ 1.000 sang 2.000 nhưng failure widget vẫn 20, có thể failure query còn giữ `service:checkout` hoặc chưa gắn biến.

Nếu cả hai đúng nhưng tỷ lệ sai, có thể formula đang dùng một query khác hoặc cách tổng hợp thời gian không phù hợp.

Đổi từng biến một giúp thu hẹp nguyên nhân. Đổi đồng thời tất cả biến có thể cho biết kết quả khác, nhưng khó biết biến nào chưa hoạt động đúng.

## 6. Áp dụng vào query metrics

Giả sử có:

```text
demo.http.requests   COUNT
demo.http.failures   COUNT
demo.http.duration   DISTRIBUTION theo giây
```

Các query mẫu:

```text
A = sum:demo.http.requests{$environment,$svc,$region}.as_count()

B = sum:demo.http.failures{$environment,$svc,$region}.as_count()

C = p95:demo.http.duration{$environment,$svc,$region}
```

Tên metric do bài tự đặt. Query duration yêu cầu nguồn distribution và khả năng percentile tương ứng.

Datadog graph editor cho phép chọn template variable trong điều kiện lọc. Hãy đọc cả filter, space aggregation, time aggregation và function khi đối chiếu kết quả. [Dashboard querying](https://docs.datadoghq.com/dashboards/querying/).

### 6.1. Giữ scope giống nhau cho tỷ lệ

Định nghĩa:

```text
Failure rate = 100 × failures / requests
```

Trong widget tổng hợp theo cửa sổ, dùng tổng failure và tổng request của cùng tập. Không lấy trung bình phần trăm từng bucket nếu câu hỏi là tỷ lệ của toàn cửa sổ.

Với `prod → checkout → hcm`:

```text
Đúng: 100 × 20 / 1000 = 2%
```

Nếu tử số đã lọc Checkout nhưng mẫu số vẫn toàn prod:

```text
Sai phạm vi:
100 × 20 / (1000 + 500 + 2000)
≈ 0,571%
```

Nếu mẫu số lọc hcm nhưng tử số còn mọi vùng của Checkout:

```text
Sai phạm vi:
100 × 25 / 1000 = 2,5%
```

Các công thức có thể chạy và trả số trông hợp lý. Vì vậy, việc widget không báo lỗi cú pháp chưa đủ xác nhận tính đúng.

### 6.2. Bộ lọc cố định và biến được kết hợp

Query lỗi thường gặp:

```text
sum:demo.http.requests{env:prod,$environment,$svc,$region}.as_count()
```

Nếu chọn environment = staging, ý định query có thể trở thành giao giữa prod và staging. Kết quả rỗng không chứng minh staging không có traffic.

Một filter cố định vẫn có thể hợp lệ nếu dashboard chủ đích chỉ dành cho prod. Khi đó, không nên để biến môi trường khiến người xem tưởng có thể chuyển toàn trang sang staging.

Quyết định rõ:

```text
Dashboard cố định môi trường:
  mô tả rõ env và không tạo điều khiển gây hiểu nhầm.

Dashboard nhiều môi trường:
  loại bỏ hoặc giải thích các điều kiện cố định xung đột.
```

### 6.3. Group by khác filter

Ví dụ:

```text
sum:demo.http.requests{$environment,$svc,$region} by {region}.as_count()
```

Filter chọn dữ liệu; group by chia tập được chọn thành các nhóm để hiển thị. Chọn hai vùng rồi group by region khác với cộng hai vùng thành một số duy nhất.

Datadog có loại biến dành cho grouping, được chọn ở phần `by` của widget khi hỗ trợ. Không dùng một biến group by như thể nó là điều kiện lọc.

Nếu cần cho người dùng đổi chiều phân tách, chẳng hạn region hoặc version, kiểm tra cả query tử số/mẫu số và tên cột. Việc đổi chiều nhóm có thể làm số series tăng mạnh.

## 7. Áp dụng cho Logs, APM và RUM

### 7.1. Cùng khái niệm, query theo đúng schema

Giả sử log chuẩn có các tag:

```text
env:prod
service:checkout
region:hcm
status:error
```

Với lựa chọn đơn của bài, điều kiện tương đương cần thu được là:

```text
env:prod service:checkout region:hcm status:error
```

Chọn biến trong editor rồi kiểm tra query được tạo. Không thêm `@` vào mọi field một cách máy móc: trong log search, reserved attributes như `service`, `status` không cần prefix đó, còn custom attributes có cách tham chiếu riêng. [Log Search Syntax](https://docs.datadoghq.com/logs/explorer/search_syntax/).

### 7.2. Legacy logs dùng field khác

Giả sử nguồn log cũ có:

```text
service:checkout
@deployment.environment:prod
@cloud.region:hcm
status:error
```

Với lựa chọn đơn, có thể ánh xạ phần value của biến vào field đích:

```text
service:$svc.value
@deployment.environment:$environment.value
@cloud.region:$region.value
status:error
```

Khi render thành lựa chọn mẫu, query phải chọn đúng `checkout`, `prod`, `hcm`.

Đây là ánh xạ **key**, không phải chuyển đổi ý nghĩa value. Nếu legacy log lưu `production`, truyền `prod` vẫn không khớp. Cần chuẩn hóa hoặc thiết kế ánh xạ giá trị tương ứng.

Khi bật multi-select, kiểm tra biểu thức được engine tạo cho từng nguồn; không mặc định việc nối nhiều value bằng dấu phẩy trong chuỗi sẽ có cùng nghĩa.

### 7.3. APM phải cùng phạm vi service

Một widget APM có thể dùng metric tổng hợp hoặc indexed spans. Biến service cần chọn đúng trường mà nguồn đó dùng.

Chọn service backend Checkout không tự lọc các dependency khác thành Checkout. Có thể cần giữ dependency service riêng hoặc sử dụng ngữ cảnh caller/callee phù hợp với câu hỏi.

Nếu widget cần thể hiện toàn bộ dependency của Checkout, ghi rõ nó là “dependency trong phạm vi Checkout”, không đơn giản thêm `service:checkout` vào mọi dữ liệu rồi làm mất phần cần quan sát.

### 7.4. RUM có các khái niệm khác backend

RUM service có thể là `checkout-web`, còn backend là `checkout`. Trường địa lý người dùng không đồng nghĩa vùng triển khai backend.

Một thiết kế có thể:

| Biến/field | Vai trò |
| --- | --- |
| `svc` | Backend service |
| `frontend_app` hoặc biến riêng | Ứng dụng phía trình duyệt |
| `region` | Vùng backend |
| `user_country` | Vị trí người dùng nếu cần |

Không ép một biến “region” phục vụ cả hai nghĩa. Nếu muốn nối frontend/backend, dùng quan hệ dữ liệu và khả năng tương quan phù hợp, không chỉ thay chuỗi.

RUM queries còn phụ thuộc loại sự kiện đang chọn, chẳng hạn session, view, resource hoặc error. Một filter có kết quả ở loại này không bảo đảm có cùng số liệu ở loại khác. [Search RUM Events](https://docs.datadoghq.com/real_user_monitoring/explorer/search/).

## 8. Hiểu multi-select bằng logic tập hợp

Trong cấu hình API hiện hành, danh sách nhiều default/preset values được kết hợp theo OR trong một biến. Cần phân biệt với giao giữa các điều kiện khác nhau. [Dashboard API: template variables](https://docs.datadoghq.com/api/latest/dashboards/get-a-dashboard/).

Ý định của ví dụ:

```text
environment ∈ {prod, staging}
AND service ∈ {checkout, catalog}
AND region = hcm
```

Một biểu thức metric tương đương về logic:

```text
sum:demo.http.requests{
  env IN (prod,staging)
  AND service IN (checkout,catalog)
  AND region:hcm
}.as_count()
```

Nhập theo cú pháp một dòng phù hợp editor. Metric Boolean filtering hỗ trợ AND, OR, IN và cách nhóm điều kiện tương ứng. [Advanced metric filtering](https://docs.datadoghq.com/metrics/advanced-filtering/).

### 8.1. OR trong một biến

Chọn service Checkout hoặc Catalog ở prod/hcm:

```text
Requests = 1000 + 2000 = 3000
Failures = 20 + 2 = 22
```

### 8.2. AND giữa các chiều

Chọn env prod và service Checkout không có nghĩa lấy mọi prod cộng mọi Checkout. Nó chọn giao của hai điều kiện.

Một query tương đương “prod OR Checkout” sẽ thu thêm service khác ở prod và Checkout ở staging. Điều đó trả lời câu hỏi khác.

### 8.3. Không tự sửa cú pháp engine bằng nối chuỗi

Một value có dấu cách, dấu hai chấm hoặc nhiều lựa chọn cần được xử lý theo query language của nguồn. Dùng editor và cơ chế thay biến hỗ trợ, rồi kiểm tra kết quả.

Không dùng cùng một chuỗi Boolean raw cho metric, logs và URL nếu chưa xem cú pháp từng nơi.

Nếu cần một filter loại trừ cố định, giữ nó như một điều kiện có tên rõ trong thiết kế. Biến dropdown không phải công cụ duy nhất quyết định phạm vi query.

## 9. Wildcard và giá trị thiếu dữ liệu

### 9.1. Chọn tất cả là thay đổi phạm vi thật

`*` có thể mở rộng từ một service sang nhiều service hoặc từ prod sang nhiều môi trường. Một số tổng tăng không nhất thiết là traffic của Checkout tăng; có thể người xem vừa mở rộng filter.

Hiển thị scope ở đầu dashboard hoặc trong note:

```text
Environment: $environment
Service: $svc
Region: $region
```

Kiểm tra cách text widget render trên lựa chọn đơn, nhiều lựa chọn và wildcard. Không để chữ mô tả cố định “prod Checkout” khi bộ lọc đã đổi.

### 9.2. Wildcard phải đặt ở nơi hỗ trợ

Không tự nối `*` sau tên biến như `$svc*` để mong tạo pattern động. Hành vi thay biến có giới hạn theo ngữ cảnh; dùng pattern ở trường value/query được hỗ trợ rồi kiểm tra preview.

Wildcard rộng như `*check*` có thể chọn Checkout, Checkout worker, một service test và những tên tương tự. Nếu mục tiêu là một service chính xác, chọn value chính xác.

### 9.3. Thiếu tag khác value wildcard

Một record không có `region` không tự được gán vùng khi chọn `*`. Kiểm tra query thực tế có bao gồm record thiếu key hay không, thay vì suy diễn từ nhãn “all”.

Nếu một phần telemetry thiếu tag service, dropdown không sửa được độ bao phủ. Cần kiểm tra instrumentation/pipeline và thiết kế nhóm “không xác định” hoặc phép kiểm tra coverage phù hợp.

Không biến “không thấy record sau filter” thành “không có lỗi”. Nó có thể là:

```text
Không có traffic trong scope
Không có dữ liệu được giữ
Sai key hoặc sai value
Không đủ quyền dữ liệu
Query xung đột
Telemetry bị thiếu tag
```

## 10. Default, Available Values và danh sách gợi ý

Default giúp dashboard mở ở một góc nhìn hữu ích. Available Values giúp giảm nhiễu khi chọn, nhưng không phải cơ chế phân quyền.

Đối với bài mẫu:

```text
environment:
  default prod
  các value thường dùng prod, staging

svc:
  default checkout
  các value thường dùng checkout, catalog

region:
  default *
  các value thường dùng hcm, hanoi
```

Đừng để default `*` cho mọi chiều nếu người sử dụng chủ yếu trực một dịch vụ production. Ngược lại, dashboard toàn nền tảng có thể cần phạm vi rộng hơn.

### 10.1. Vì sao dropdown không thấy service cũ?

Danh sách value được suy từ nguồn widget và khoảng dữ liệu liên quan. Tài liệu hiện hành nêu metrics/cloud cost dùng dữ liệu gần đây trong 48 giờ để lấy values, còn các nguồn khác theo timeframe dashboard. [Template variable values](https://docs.datadoghq.com/dashboards/template_variables/#template-variable-values).

Vì vậy, một service đã ngừng gửi gần đây có thể không xuất hiện như mong đợi trong gợi ý, dù việc điều tra cần dữ liệu lịch sử.

Khi gặp trường hợp đó:

1. Kiểm tra source widget đang dùng.
2. Kiểm tra timeframe và retention.
3. Kiểm tra metric/tag hoặc facet thật.
4. Xem cấu hình default/available values và khả năng chọn giá trị phù hợp.
5. Đối chiếu query trực tiếp với phạm vi lịch sử.

Không vội đổi tag của toàn hệ thống chỉ vì một value không được gợi ý trong dropdown.

### 10.2. Associated values không phải mapping ngữ nghĩa

Các value liên quan có thể được ưu tiên trong selector khi đã chọn biến khác. Đây là hỗ trợ khám phá dữ liệu.

Nó không chứng minh mọi kết hợp còn lại là bất hợp lệ, cũng không tự chuyển `checkout` thành `checkout-web`. Hợp đồng tên và quan hệ dữ liệu vẫn cần được quản lý.

## 11. Saved views và trạng thái của người đang xem

Một saved view giúp mở lại tập lựa chọn thường dùng:

```text
Checkout prod — all regions
Checkout prod — HCM
Checkout staging — HCM
Catalog prod — HCM
```

Đặt tên theo phạm vi thật. Không đặt “Production” cho view vẫn có cả staging.

Theo Datadog, đổi lựa chọn không tự lưu vào view; cần lưu selections hoặc save changes. Default view được quyết định từ default của các biến. [Saved Views](https://docs.datadoghq.com/dashboards/template_variables/#saved-views).

### 11.1. Tách bốn loại trạng thái

| Trạng thái | Ý nghĩa |
| --- | --- |
| Default cấu hình | Điểm mở mặc định của dashboard |
| Saved view | Tập value được lưu để tái sử dụng |
| Lựa chọn hiện tại | Phạm vi người xem đang dùng |
| URL chia sẻ | Có thể mang giá trị filter/time của lúc sao chép |

Đổi dropdown để điều tra một vùng không đồng nghĩa đã sửa default cho mọi người. Ngược lại, lưu lại view/default có thể làm người khác mở ở scope khác trước.

Giữ việc thay đổi cấu hình có chủ đích, đặc biệt với dashboard đang được dùng trong ca trực.

### 11.2. View không phải snapshot dữ liệu

Saved view chủ yếu giữ lựa chọn. Không mặc định nó đóng băng dữ liệu, timeframe, query hoặc mọi cấu hình dashboard mãi mãi.

Khi ghi bằng chứng incident, giữ cả khoảng thời gian cố định, timezone và query/definition cần thiết theo quy trình của đội.

## 12. Cấu hình qua JSON: một fragment có thể review

API dashboard hiện có `template_variables` và `template_variable_presets`. Cách biểu diễn nhiều giá trị dùng `defaults` và `values`; các field đơn cũ có trạng thái deprecated theo tài liệu. [Get a dashboard API](https://docs.datadoghq.com/api/latest/dashboards/get-a-dashboard/).

Fragment minh họa:

```json
{
  "template_variables": [
    {
      "name": "environment",
      "prefix": "env",
      "defaults": ["prod"],
      "available_values": ["prod", "staging"]
    },
    {
      "name": "svc",
      "prefix": "service",
      "defaults": ["checkout"],
      "available_values": ["checkout", "catalog"]
    },
    {
      "name": "region",
      "prefix": "region",
      "defaults": ["*"],
      "available_values": ["hcm", "hanoi"]
    }
  ],
  "template_variable_presets": [
    {
      "name": "Checkout prod HCM",
      "template_variables": [
        {
          "name": "environment",
          "values": ["prod"]
        },
        {
          "name": "svc",
          "values": ["checkout"]
        },
        {
          "name": "region",
          "values": ["hcm"]
        }
      ]
    },
    {
      "name": "Prod HCM all demo services",
      "template_variables": [
        {
          "name": "environment",
          "values": ["prod"]
        },
        {
          "name": "svc",
          "values": ["checkout", "catalog"]
        },
        {
          "name": "region",
          "values": ["hcm"]
        }
      ]
    }
  ]
}
```

Đây không phải toàn bộ dashboard payload. Nó không chứa widgets, layout và các field khác cần cho thao tác API đầy đủ.

Khai báo biến trong JSON vẫn chưa tự sửa mọi query. Cần đảm bảo widgets tham chiếu đúng tên `environment`, `svc`, `region`.

Khi đổi tên một biến được quản lý bằng cấu hình, tìm mọi nơi tham chiếu: query, note, presets, URL và context links. Không chỉ sửa nhãn ở một vị trí rồi bỏ sót các chỗ còn dùng tên cũ.

Nếu dashboard được quản lý bằng một công cụ triển khai, xác định nơi nào là nguồn cấu hình chính để tránh thay đổi UI bị lần triển khai sau ghi đè.

## 13. Team filter và bộ lọc ownership

Khi dùng tag key `team`, Datadog có team filter trên dashboards/notebooks, hỗ trợ chọn theo cấu trúc team và các team tag. Team handle cần khớp định danh của dữ liệu. [Teams và team filter](https://docs.datadoghq.com/account_management/teams/#team-filter).

Điều cần kiểm tra:

- Key thật phía sau selector là `team` hay một key khác.
- Value là team handle hay display name.
- Chọn team cha có bao gồm team con theo hành vi hiện tại không.
- Dữ liệu có được gắn đúng handle của từng team không.

Đổi tên hiển thị thành “Team” không tự tạo hierarchy nếu key dữ liệu vẫn là một field khác.

Nếu nguồn lưu ownership ở key khác, có thể dùng phần value để ánh xạ khi ngữ nghĩa tương thích. Ví dụ:

```text
team_attribution:$team.value
```

Đây là ví dụ ánh xạ theo hướng dẫn hỗ trợ; cần kiểm tra query của nguồn đích và multi-select thực tế.

Bộ lọc owner không tự suy ra mọi service con hoặc tài nguyên dùng chung nếu dữ liệu không có quan hệ/tag tương ứng. Một bảng service ownership đúng giúp nhiều hơn một selector đẹp nhưng không khớp telemetry.

## 14. Events và các widget có scope riêng

### 14.1. Lọc thay đổi liên quan

Một event deployment cần có env/service phù hợp nếu muốn đi cùng dashboard ứng dụng.

Với lựa chọn đơn, ý nghĩa query mong đợi:

```text
env:prod
service:checkout
```

Có thể tham chiếu value biến trong event search theo tính năng hỗ trợ. Sau khi cấu hình, kiểm tra đổi dropdown có thực sự đổi tập event, vì một query event có thể đã được thay bằng giá trị cố định lúc lưu.

Không thêm region vào mọi event nếu deployment được ghi ở cấp toàn dịch vụ và không có tag vùng. Nếu lọc làm mất event quan trọng, cần sửa nguồn metadata hoặc ghi rõ event widget có phạm vi rộng hơn.

### 14.2. Metric hạ tầng dùng chung

Một cluster phục vụ Checkout và Catalog. Metric node CPU có thể chỉ có `cluster_name`, không có service ứng dụng.

Các lựa chọn thiết kế:

| Cách làm | Khi phù hợp |
| --- | --- |
| Giữ widget cluster-wide và ghi rõ | Cần ngữ cảnh nền tảng chung |
| Thêm biến cluster riêng | Người trực cần chọn hạ tầng liên quan |
| Dùng metric workload có tag service tương ứng | Có nguồn và quan hệ đủ đúng |
| Mở dashboard hạ tầng qua drilldown | Chi tiết không cần trên trang chính |

Không tự thêm `service:checkout` vào query node-level rồi coi No Data là CPU bằng zero.

### 14.3. Widget trỏ đối tượng cố định

Một panel có thể trỏ monitor hoặc SLO cụ thể. Hãy kiểm tra nó hỗ trợ lọc theo biến như thế nào; không giả định đổi service sẽ tự chọn một monitor/SLO khác.

Nếu panel giữ đối tượng cố định, đặt tên và mô tả đúng. Có thể dùng link hoặc cấu trúc dashboard khác để đưa người dùng tới đối tượng tương ứng.

## 15. Giữ filter khi mở liên kết

Đổi sang trang khác mà mất scope làm tăng thao tác và dễ điều tra nhầm.

Datadog context links hỗ trợ biến thời gian, biến nhóm được chọn và template variables như `{{$environment.value}}`. Khi phù hợp, link mặc định có thể mang filter/time của widget. [Context Links](https://docs.datadoghq.com/dashboards/guide/context-links/).

Bản đồ tham số cho một dashboard đích:

| Tham số dashboard đích | Giá trị từ dashboard nguồn |
| --- | --- |
| `tpl_var_environment` | `{{$environment.value}}` |
| `tpl_var_svc` | `{{$svc.value}}` |
| `tpl_var_region` | `{{$region.value}}` |
| Thời gian | Dùng biến thời gian và tên tham số mà trang đích hỗ trợ |

Tên tham số đi theo **tên biến của dashboard đích**, không phải luôn theo tag key. Nếu dashboard đích đặt biến service là `backend`, tham số phải phù hợp tên đó.

Một URL minh họa cho lựa chọn đơn:

```text
https://app.datadoghq.com/dashboard/<DASHBOARD_ID>?tpl_var_environment=prod&tpl_var_svc=checkout&tpl_var_region=hcm
```

Thay host/site và ID bằng địa chỉ thật khi áp dụng. URL này chỉ minh họa filter, chưa biểu diễn đầy đủ thời gian incident.

### 15.1. Không tự đoán encoding của nhiều value

Với multi-select hoặc ký tự đặc biệt, dùng URL do giao diện tạo và cơ chế context link hỗ trợ. Không tự nối dấu phẩy rồi coi nó chắc chắn tương đương hai value.

Kiểm tra URL sau khi mở:

```text
Đúng env?
Đúng service?
Đúng region?
Đúng nhóm vừa chọn trên widget?
Đúng thời gian?
Có filter cố định ở trang đích xung đột không?
```

Link mở được chưa đủ; nó cần mở đúng ngữ cảnh.

### 15.2. Chọn điểm timeseries có phạm vi riêng

Context link từ một điểm timeseries có thể mang thời gian bucket của điểm đó. Đường link từ một widget khác có thể dùng toàn cửa sổ widget.

Nếu cần xem nguyên nhân trước/sau một spike, mở rộng thời gian có chủ đích. Không kết luận “không thấy log trước sự cố” khi link chỉ đang xem một bucket rất hẹp.

## 16. Template variables trong Notebook

Datadog Notebook hỗ trợ template variables và điều khiển thời gian chung/cục bộ cho graph. Một số tính năng Analysis có giới hạn riêng, cần kiểm tra trước khi dùng như thể mọi phần đều tự thay theo biến. [Notebook template variables and time controls](https://docs.datadoghq.com/notebooks/#template-variables).

Ví dụ runbook có biến:

```text
environment
svc
region
```

Các graph tham chiếu cùng scope; nội dung giải thích có thể nhắc rõ giá trị đang dùng.

Với notebook điều tra một incident cụ thể, cần cân nhắc:

- Có tiếp tục cho đổi scope hay cố định bằng chứng?
- Graph nào dùng thời gian riêng?
- Phần văn bản kết luận có còn đúng khi đổi service?
- Người khác mở lại có thấy đúng mốc và lựa chọn không?

Một note cố định “Checkout prod HCM tăng lỗi” không tự viết lại khi người xem đổi biến sang Catalog. Cần phân biệt nội dung tường thuật của incident với template runbook dùng lại.

Khi copy graph từ dashboard sang notebook, kiểm tra biến đã được khai báo/ánh xạ ở đích và thời gian có đúng. Không mặc định tên biến giống nhau đã đồng bộ mọi cấu hình.

## 17. Đường điều tra khi filter không hoạt động

### Bước 1: Xác định trạng thái đang xem

Ghi lựa chọn hiện tại, timeframe, saved view và URL. Không chỉ nói “dashboard bị sai”.

### Bước 2: Mở đúng query của widget

Tìm:

```text
Biến có được tham chiếu?
Tên biến có đúng?
Còn env/service/region cố định?
Có filter loại trừ hoặc query khác trong formula?
Widget có scope/time riêng?
```

### Bước 3: Đối chiếu dữ liệu thật

Mở một metric series hoặc log record thuộc scope dự kiến. Kiểm tra key, value và loại nguồn.

Không sửa tên biến để khớp một giả định khi nguồn đang dùng schema khác.

### Bước 4: Thử query với giá trị cụ thể

Với dữ liệu mẫu, thử trực tiếp `env:prod`, `service:checkout`, `region:hcm`. Nếu query cụ thể cũng không có dữ liệu, vấn đề có thể ở nguồn, thời gian, quyền hoặc định nghĩa.

Nếu query cụ thể đúng nhưng query biến sai, tập trung vào binding/thay biến và biểu thức được tạo.

### Bước 5: Kiểm tra cả query liên quan

Với formula, table nhiều cột hoặc panel có nhiều series, kiểm tra từng query. Một query đúng không chứng minh toàn widget đúng.

### Bước 6: Kiểm chứng link và view sau sửa

Chuyển giữa các lựa chọn, mở saved view và drilldown. Đảm bảo thay đổi không làm mất góc nhìn khác đang được người sử dụng cần.

Một số dấu hiệu thường gặp:

| Biểu hiện | Khả năng cần kiểm tra |
| --- | --- |
| Đổi dropdown, widget không đổi | Chưa gắn biến hoặc vẫn có query cố định |
| Chọn staging, mọi số biến mất | Còn `env:prod` hoặc value không khớp |
| Metrics có nhưng logs rỗng | Sai key/value, phạm vi lưu log hoặc quyền khác |
| Tỷ lệ lỗi thay đổi bất thường | Tử số/mẫu số không cùng filter |
| Multi-select không đúng tổng | OR/AND, encoding hoặc grouping sai |
| Không thấy service cũ | Nguồn gợi ý value, timeframe và retention |
| Link sang trang khác mất scope | Sai tên biến đích hoặc thiếu tham số |
| Team filter mở rộng ngoài dự kiến | Hierarchy/team handles và lựa chọn hiện tại |

## 18. Bộ lọc dùng chung không phải cơ chế phân quyền

Default, saved view và Available Values hỗ trợ cách xem dữ liệu. Chúng không tự giới hạn quyền của người dùng đối với dữ liệu khác trong tổ chức.

Một dashboard đặt default service Checkout không chứng minh Catalog đã được bảo vệ. Một dropdown chỉ liệt kê prod/staging cũng không thay thế quyền truy cập.

Datadog có cấu hình quyền dashboard và cơ chế quyền dữ liệu theo sản phẩm. Cần quản lý chúng riêng với template variables. [Dashboard permissions](https://docs.datadoghq.com/dashboards/configure/#permissions).

Khi chia sẻ URL hoặc dùng dashboard cho một đối tượng khác, kiểm tra:

- Dữ liệu được hiển thị có phù hợp người xem không.
- Query/log stream có nội dung nhạy cảm không.
- Đường link drilldown có mở được theo quyền thật không.
- Filter có đang được dùng như một giả định bảo mật sai không.

Bài học chỉ hướng dẫn cấu hình và kiểm chứng filter; không yêu cầu tạo public link hoặc chia sẻ dữ liệu ra ngoài.

## 19. Ma trận nghiệm thu cho dashboard mẫu

Dùng cùng cửa sổ dữ liệu ở mục 4:

| Ca kiểm tra | Kết quả cần quan sát |
| --- | --- |
| Default prod/checkout/all | 1.500 requests, 25 failures |
| Chỉ đổi region sang hcm | 1.000 requests, 20 failures |
| Chỉ đổi service sang catalog tại hcm | 2.000 requests, 2 failures |
| Chuyển staging/checkout/hcm | 100 requests, zero failure theo hợp đồng nguồn |
| Chọn prod + staging cho checkout/hcm | 1.100 requests, 20 failures |
| Chọn checkout + catalog tại prod/hcm | 3.000 requests, 22 failures |
| Chọn tổ hợp không có dữ liệu | No Data được giải thích, không tự coi là thành công |
| Đổi scope và mở logs | Logs dùng điều kiện tương đương theo schema của chúng |
| Mở saved view HCM | Khôi phục đúng values đã lưu |
| Đổi tạm dropdown rồi mở lại view | Không nhầm lựa chọn tạm với cấu hình view |
| Mở dashboard đích từ context link | Giữ đúng tên/value và thời gian cần thiết |
| Kiểm tra panel cluster chung | Mô tả rõ scope khác với service filter |
| Mở khoảng lịch sử | Không dựa riêng vào danh sách value gần đây |
| Dùng group by region | Các nhóm cộng lại đúng trong phạm vi dữ liệu mẫu |

Với zero failures, nguồn mẫu đã xác nhận có dữ liệu request và giá trị zero hợp lệ. Nếu nguồn thật chỉ phát failure khi có lỗi, cần kiểm tra hành vi thiếu điểm trước khi dùng cùng cách hiển thị.

Nghiệm thu theo số liệu và hành vi này có ý nghĩa hơn việc chỉ thấy dropdown hiện đủ ba tên biến.

## 20. Bài thực hành

### Bước 1: Chuẩn hóa từ điển filter

Chọn `env`, `service`, `region` hoặc các chiều tương đương. Ghi ý nghĩa và value của từng nguồn.

Sản phẩm cần có: bảng mapping metrics/logs/APM/events, kèm những chiều không tương đương.

### Bước 2: Tạo bộ biến tối thiểu

Tạo `environment`, `svc`, `region` và chọn default có ích. Gắn vào đúng widget, giữ ngoại lệ được giải thích.

Sản phẩm cần có: ma trận widget–biến.

### Bước 3: Kiểm tra query bằng dữ liệu có thể tính tay

Dùng bộ dữ liệu mẫu hoặc môi trường học tập có số liệu đã biết. Đối chiếu request, failure và tỷ lệ.

Tìm ít nhất một lỗi cố ý: giữ env cố định trong một query hoặc bỏ biến region khỏi tử số. Xác nhận cách phát hiện trước khi sửa.

### Bước 4: Thử nhiều lựa chọn

Chọn hai service hoặc hai môi trường. Viết logic OR/AND mong muốn rồi so với kết quả. Đừng chỉ nhìn màu và số cuối.

### Bước 5: Thêm một nguồn khác schema

Dùng log có `@deployment.environment` thay cho tag `env`. Ánh xạ key đúng và kiểm tra value tương ứng.

Nếu value khác ngữ nghĩa, ghi phương án chuẩn hóa hoặc tách biến thay vì dùng wildcard không kiểm soát.

### Bước 6: Lưu view và kiểm tra link

Tạo saved view cho một phạm vi thường dùng. Sao chép URL và mở lại trong ngữ cảnh được phép. Tạo hoặc kiểm tra một context link giữ scope.

Ghi cả timeframe để người khác biết đang xem dữ liệu nào.

### Bước 7: Áp dụng cho Notebook hoặc runbook

Chọn một graph tham chiếu biến. Kiểm tra định nghĩa biến, thời gian và phần văn bản kết luận ở đích.

Giữ rõ đâu là template dùng lại, đâu là bằng chứng cho một incident cố định.

### Câu hỏi tự kiểm tra

- Tên biến khác tag key như thế nào?
- Khi nào dùng toàn biến và khi nào cần riêng phần value?
- Đổi dropdown có tự áp dụng vào mọi widget không?
- Vì sao `prod` không tự khớp `production`?
- Chọn hai value trong một biến khác kết hợp hai chiều bằng AND ra sao?
- Filter và group by thay đổi góc nhìn khác nhau thế nào?
- Điều gì xảy ra khi query vẫn có `env:prod` cố định nhưng người xem chọn staging?
- Vì sao tử số/mẫu số của tỷ lệ phải dùng cùng scope?
- Khi service không xuất hiện trong dropdown, cần kiểm tra gì trước khi kết luận không có dữ liệu?
- Saved view khác default và lựa chọn hiện tại ra sao?
- Một widget hạ tầng dùng chung nên thể hiện ngoại lệ thế nào?
- Vì sao RUM user location và backend region không nên dùng chung biến một cách máy móc?
- Context link phải dùng tên biến của dashboard nguồn hay đích ở phần tham số URL?
- Tại sao Available Values không phải giới hạn quyền truy cập?
- Làm sao chứng minh filter hoạt động đúng thay vì chỉ chứng minh dropdown đã đổi?

Template variables có giá trị khi cùng một lựa chọn tạo ra phạm vi nhất quán và có thể giải thích trên các widget. Giữ đúng định nghĩa key/value, xử lý khác biệt nguồn và kiểm chứng bằng dữ liệu mẫu giúp bộ lọc dùng chung trở thành công cụ điều tra đáng tin cậy.
