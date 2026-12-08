# Tính tỷ lệ lỗi từ tử số và mẫu số có cùng phạm vi

Một dashboard hiển thị **error ratio = 12%** cho checkout. Con số này chỉ đáng tin khi tử số và mẫu số đếm **cùng một tập request**, trong cùng môi trường, service, route, region, tenant và khoảng thời gian. Nếu tử số chỉ đếm lỗi của checkout ở production, còn mẫu số đếm mọi request của staging lẫn production, phép chia đúng về số học nhưng sai về ý nghĩa. Người trực có thể đánh giá thấp một sự cố nghiêm trọng hoặc báo động nhầm.

Bài học thuộc chương **Hiển thị metric** của module **OBSERVABILITY_VISUALIZATION_GRAFANA**. Module hướng dẫn thiết kế dashboard Grafana để truy vấn và trực quan hóa **metrics, logs và traces** từ **Prometheus, Loki, Tempo** hoặc nguồn tương thích; sử dụng Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning để phân tích sự cố hệ thống. Trọng tâm bài này là xây dựng **tỷ lệ lỗi có tử số và mẫu số cùng phạm vi**, kiểm tra phép tổng hợp và trình bày kết quả để người vận hành hiểu đúng mức độ ảnh hưởng.

> **Nguyên tắc cốt lõi:** Tử số phải là **tập con được định nghĩa rõ** của mẫu số. Hai vế phải cùng **đơn vị quan sát, bộ lọc cohort, chiều nhóm và cửa sổ thời gian**. Tính tỷ lệ từ **tổng số lỗi / tổng số request đủ điều kiện**, không lấy trung bình tùy tiện các tỷ lệ nhỏ đã tính riêng. Khi mẫu số bằng 0 hoặc không có dữ liệu, kết quả là **không xác định/không đủ dữ liệu**, không tự đổi thành 0% lỗi.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Định nghĩa **error ratio** từ tử số và mẫu số, đồng thời xác định đúng loại sự kiện được đếm.
2. Giải thích khái niệm **cùng phạm vi (same scope)** qua service, environment, tenant, route, region, method, version, thời gian và tiêu chí request đủ điều kiện.
3. Viết PromQL dùng **rate/increase trên counter** để tính error ratio, bảo đảm tử số là tập con của mẫu số.
4. Tổng hợp tỷ lệ đúng bằng **ratio of sums**, tránh lấy trung bình không trọng số các tỷ lệ theo instance/region.
5. Phân biệt **0 lỗi có request**, **không có request**, **No data**, **series vắng**, **NaN** và lỗi truy vấn.
6. Chọn chính xác lỗi nào thuộc tử số: HTTP 5xx, timeout, gRPC status, lỗi nghiệp vụ hay lỗi phía client.
7. Dùng cùng bộ lọc trong SQL hoặc LogQL khi nguồn dữ liệu có đơn vị quan sát phù hợp; nhận ra giới hạn của log-based ratio.
8. Trình bày error ratio cạnh **request volume**, latency và phân nhóm để tránh kết luận từ mẫu quá nhỏ.
9. Thiết kế panel, variable, threshold và alert rule nhất quán, không nhầm tỷ lệ hiển thị với trạng thái cảnh báo.
10. Kiểm chứng phép tính bằng dữ liệu mẫu, Query inspector, bảng test và tình huống sự cố thực tế.

## 2. Công thức và ngữ nghĩa của tỷ lệ lỗi

### 2.1. Định nghĩa tổng quát

Với một phạm vi S và cửa sổ thời gian W:

\[
\text{Error ratio}(S,W)
=
\frac{\text{Số sự kiện lỗi đủ điều kiện trong }S,W}
{\text{Tổng số sự kiện đủ điều kiện trong }S,W}
\]

Tỷ lệ phần trăm:

\[
\text{Error percentage} = \text{Error ratio} \times 100\%
\]

Ví dụ: trong 5 phút có **80 request lỗi** trên **2.000 request đủ điều kiện**:

\[
80/2000 = 0.04 = 4\%
\]

- **Tử số:** 80 request được phân loại là lỗi theo định nghĩa đã chọn.
- **Mẫu số:** 2.000 request thuộc đúng cohort đang đo.
- **Tỷ lệ:** 4% trong cửa sổ 5 phút.

Đừng chỉ ghi “error ratio” trên dashboard mà không cho biết **lỗi nào được tính, request nào được tính và cửa sổ nào được dùng**.

### 2.2. Tử số phải nằm trong mẫu số

Nếu mẫu số là **tất cả request HTTP đã hoàn tất**, tử số có thể là **request có status 5xx** trong tập đó. Nhưng nếu mẫu số chỉ là **request GET**, tử số cũng phải chỉ là **request GET 5xx**.

Ví dụ đúng:

- Mẫu số: tất cả request hoàn tất của checkout, env=prod, region=apac.
- Tử số: những request 5xx thuộc đúng checkout, env=prod, region=apac.

Ví dụ sai:

- Mẫu số: tất cả request của mọi service và mọi environment.
- Tử số: chỉ request 5xx của checkout production.

Tử số/mẫu số không cùng cohort làm tỷ lệ không còn trả lời câu hỏi đã đặt ra.

### 2.3. Cùng phạm vi bao gồm những gì?

| Chiều phạm vi | Cần thống nhất thế nào? | Ví dụ sai thường gặp |
|---|---|---|
| **Đơn vị quan sát** | Request, attempt, transaction hoặc event phải cùng định nghĩa | Tử số đếm retry attempts, mẫu số đếm logical requests |
| **Environment** | Cùng env | Lỗi production / tổng request mọi env |
| **Tenant** | Cùng tenant hoặc tổ chức | Lỗi tenant A / tổng request mọi tenant |
| **Service** | Cùng service hoặc cùng nhóm service đã định nghĩa | Lỗi checkout / request toàn hệ thống |
| **Route/operation** | Cùng endpoint hoặc cohort route | Lỗi /create-order / mọi route |
| **Region/cluster** | Cùng vùng hoặc nhóm vùng | Lỗi apac / request tất cả regions |
| **HTTP method** | Cùng GET/POST/PUT nếu có lọc | Lỗi POST / request mọi method |
| **Version** | Cùng version/deployment cohort khi so sánh | Lỗi version mới / mẫu số mọi version |
| **Thời gian** | Cùng cửa sổ và mốc đánh giá | Tử số 5 phút / mẫu số 1 giờ |
| **Điều kiện đủ tiêu chuẩn** | Cùng chính sách loại health checks, canceled requests... | Tử số bỏ synthetic, mẫu số lại tính synthetic |
| **Sampling/ingestion** | Hiểu độ bao phủ và cách lấy mẫu tương ứng | Tử số từ logs sample / mẫu số từ metrics toàn traffic |

Một tỷ lệ có thể nhóm theo **service** hoặc **region** nếu cả hai vế giữ cùng các nhãn nhóm. Nếu tử số có service,region nhưng mẫu số chỉ có service, cần thiết kế phép matching/aggregation rõ ràng; không dựa vào việc PromQL tự hiểu ý định.

## 3. Chọn đúng loại “lỗi” trước khi viết query

### 3.1. HTTP 5xx không phải lúc nào cũng là mọi lỗi

Một định nghĩa thường dùng cho service HTTP là:

\[
\text{HTTP 5xx ratio}
=
\frac{\text{Số response có status 500–599}}
{\text{Tổng số response đủ điều kiện}}
\]

Định nghĩa này không nhất thiết bao gồm:

- HTTP 4xx do request client không hợp lệ.
- Request timeout trước khi có response code.
- Connection reset hoặc lỗi mạng không ghi được status.
- Lỗi nghiệp vụ trả về HTTP 200 nhưng body thể hiện thất bại.
- Request bị hủy bởi client.
- Retry attempt và logical request bị đếm khác nhau.

Không có một định nghĩa “error” phù hợp mọi service. Cần thống nhất với **SLI/SLO và hợp đồng API**.

### 3.2. Một số định nghĩa khác

| Loại dịch vụ | Tử số có thể dùng | Mẫu số có thể dùng |
|---|---|---|
| HTTP API | Request trả 5xx | Request HTTP đủ điều kiện |
| gRPC | Request có status code khác OK theo chính sách | Request RPC đã được xử lý |
| Queue consumer | Message xử lý thất bại cuối cùng | Message đủ điều kiện đã xử lý |
| Job/batch | Job kết thúc trạng thái failed | Job đã hoàn tất trong phạm vi |
| Database operation | Query/transaction thất bại theo định nghĩa | Query/transaction được thực thi |
| Payment workflow | Payment attempt thất bại theo định nghĩa nghiệp vụ | Payment attempt đủ điều kiện |
| Background worker | Task thất bại cuối cùng | Task đã được xử lý |

**Không trộn loại sự kiện**: ví dụ đếm số lần retry lỗi ở tử số nhưng chỉ đếm một order ở mẫu số, nếu mục tiêu thực sự là tỷ lệ order thất bại. Hãy xác định đang đo **attempt failure ratio** hay **logical transaction failure ratio**.

### 3.3. 4xx có nên tính là lỗi?

Có thể có nhiều SLI khác nhau:

- **Server error ratio:** chỉ tính 5xx.
- **Request failure ratio:** tính cả 4xx/5xx theo chính sách.
- **Business failure ratio:** dựa vào kết quả nghiệp vụ, không chỉ status HTTP.
- **Availability SLI:** xác định success theo hợp đồng dịch vụ và các trường hợp loại trừ.

Ví dụ 404 do người dùng gọi một URL không tồn tại có thể không phải lỗi availability của server. Nhưng 429 do hệ thống không đáp ứng tải có thể cần theo dõi riêng. Đừng đổi tử số sang status không thuộc 2xx rồi gọi đó là 5xx ratio: biểu thức ấy còn bao gồm nhiều mã 3xx/4xx.

## 4. Ví dụ cơ bản với Prometheus counter

Giả sử ứng dụng xuất counter:

~~~text
http_requests_total{
  env="prod",
  service="checkout",
  region="apac",
  method="POST",
  status="500"
}
~~~

Đây là ví dụ về một metric có labels. Tên metric và label thực tế phải kiểm tra trên Prometheus; không mặc định mọi ứng dụng đều xuất cùng schema.

### 4.1. Tử số: tốc độ request 5xx

~~~promql
sum(
  rate(
    http_requests_total{
      env="prod",
      service="checkout",
      region="apac",
      status=~"5.."
    }[5m]
  )
)
~~~

Query này tính **request 5xx mỗi giây** trong cửa sổ rate 5 phút, sau đó cộng các series phù hợp.

### 4.2. Mẫu số: tốc độ tất cả request cùng cohort

~~~promql
sum(
  rate(
    http_requests_total{
      env="prod",
      service="checkout",
      region="apac"
    }[5m]
  )
)
~~~

Mẫu số dùng **cùng environment, service, region và cửa sổ 5 phút**, nhưng không lọc status 5xx vì nó cần đếm tất cả status đủ điều kiện.

Nếu cần chỉ đo POST, thêm method="POST" vào **cả hai** query. Nếu cần loại health check, thêm cùng bộ lọc loại trừ vào cả hai query.

### 4.3. Query tỷ lệ hoàn chỉnh

~~~promql
sum(
  rate(
    http_requests_total{
      env="prod",
      service="checkout",
      region="apac",
      status=~"5.."
    }[5m]
  )
)
/
sum(
  rate(
    http_requests_total{
      env="prod",
      service="checkout",
      region="apac"
    }[5m]
  )
)
~~~

Nếu tử số là 2 requests/s và mẫu số là 50 requests/s:

\[
2/50 = 0.04 = 4\%
\]

Trong Grafana, chọn **Unit = Percent (0.0–1.0)** để raw 0.04 được trình bày thành **4%**. Không nhân thêm 100 trong query rồi lại dùng unit Percent (0.0–1.0), nếu không sẽ hiển thị sai thang.

### 4.4. Dùng cùng bộ lọc khi có variables

Ví dụ dashboard có biến env, service, region:

~~~promql
sum(
  rate(
    http_requests_total{
      env="$env",
      service="$service",
      region="$region",
      status=~"5.."
    }[5m]
  )
)
/
sum(
  rate(
    http_requests_total{
      env="$env",
      service="$service",
      region="$region"
    }[5m]
  )
)
~~~

Các biến phải xuất hiện đồng nhất ở cả hai vế. Nếu service cho phép multi-value, dùng định dạng regex phù hợp với Grafana, ví dụ **service=~"${service:regex}"**, và áp dụng cùng cách nội suy cho tử số/mẫu số.

**Variable chỉ giúp chọn cohort.** Nó không thay thế phân quyền data source/backend; người dùng chỉ được truy vấn dữ liệu trong phạm vi đã được cấp.

## 5. Dùng rate() đúng cách cho counter

### 5.1. Counter là số tích lũy

http_requests_total là counter tăng dần. Không lấy trực tiếp:

~~~promql
sum(http_requests_total{status=~"5.."})
~~~

rồi chia cho sum(http_requests_total) để mô tả error ratio **trong 5 phút gần nhất**, vì đây là tổng tích lũy từ khi tiến trình chạy (và có thể bị reset khi restart).

Dùng:

- **rate(counter[5m]):** tốc độ tăng trung bình mỗi giây trong cửa sổ.
- **increase(counter[5m]):** mức tăng ước lượng của counter trong cửa sổ.

### 5.2. Áp dụng rate trước khi sum

Nên viết:

~~~promql
sum by (service, region) (
  rate(http_requests_total{status=~"5.."}[5m])
)
~~~

Tránh viết kiểu:

~~~promql
rate(
  (
    sum(http_requests_total{status=~"5.."})
  )[5m:]
)
~~~

Trong biểu thức thứ hai, tổng counter đã được gom trước khi tính rate; việc reset counter ở một instance có thể bị che. Với counter phân tán, hãy tính rate trên từng series rồi mới tổng hợp.

### 5.3. Cùng cửa sổ cho cả hai vế

Đúng:

~~~promql
sum(rate(http_requests_total{status=~"5.."}[5m]))
/
sum(rate(http_requests_total[5m]))
~~~

Không tương đương:

~~~promql
sum(rate(http_requests_total{status=~"5.."}[5m]))
/
sum(rate(http_requests_total[1h]))
~~~

Tử số 5 phút và mẫu số 1 giờ không cùng cửa sổ. Dù query chạy thành công, tỷ lệ không mô tả error ratio của một cohort/time interval thống nhất.

### 5.4. $__rate_interval và dashboard zoom

Grafana có thể nội suy $__rate_interval theo độ phân giải và scrape interval phù hợp. Nếu cả tử số và mẫu số cùng dùng $__rate_interval, hai vế giữ cùng cửa sổ do dashboard tạo. Tuy nhiên, khi người dùng zoom, cửa sổ có thể thay đổi theo cách Grafana tính toán.

Nếu SLI/SLO yêu cầu cửa sổ cố định, hãy dùng window được định nghĩa rõ hoặc tạo recording rule phù hợp. Nếu dùng $__rate_interval, ghi rõ rằng tỷ lệ hiển thị thay đổi theo cửa sổ được nội suy.

## 6. Ratio of sums và sai lầm lấy trung bình các tỷ lệ

### 6.1. Ví dụ hai instances có traffic khác nhau

| Instance | Request | Lỗi | Error ratio |
|---|---:|---:|---:|
| A | 9.900 | 99 | 1% |
| B | 100 | 50 | 50% |
| **Tổng** | **10.000** | **149** | **1,49%** |

Tỷ lệ đúng toàn service:

\[
\frac{99+50}{9900+100}
=\frac{149}{10000}
=1.49\%
\]

Trung bình không trọng số của hai tỷ lệ:

\[
(1\%+50\%)/2=25.5\%
\]

**25,5% là sai** nếu câu hỏi là “tỷ lệ request lỗi trên toàn service”. Nó cho instance B ít traffic trọng số ngang instance A.

### 6.2. PromQL đúng: cộng numerator và denominator rồi chia

~~~promql
sum(
  rate(http_requests_total{service="checkout",status=~"5.."}[5m])
)
/
sum(
  rate(http_requests_total{service="checkout"}[5m])
)
~~~

Không nên:

1. Tính error ratio riêng từng instance.
2. Dùng avg() trên các ratio.
3. Gọi kết quả là tỷ lệ lỗi toàn service.

Nếu cần xem từng instance, hãy giữ nhãn instance và tính ratio riêng theo từng instance; nếu cần tỷ lệ toàn service, cộng số lỗi và tổng request trước.

### 6.3. Khi nào trung bình tỷ lệ có ý nghĩa?

Có thể có câu hỏi khác cần **trung bình theo instance** hoặc **trung bình theo tenant** nếu mục tiêu là đo chất lượng điển hình của một đơn vị, bất kể lượng traffic. Nhưng phải đặt tên đúng, ví dụ **mean of per-instance error ratios**, và không gọi nó là **request-weighted service error ratio**.

Định nghĩa metric phải xuất phát từ câu hỏi nghiệp vụ; công thức khác nhau có thể đều hợp lệ cho những câu hỏi khác nhau.

## 7. Giữ cùng labels khi phân nhóm và vector matching

### 7.1. Tính tỷ lệ theo service và region

~~~promql
sum by (service, region) (
  rate(
    http_requests_total{
      env="prod",
      status=~"5.."
    }[5m]
  )
)
/
sum by (service, region) (
  rate(
    http_requests_total{
      env="prod"
    }[5m]
  )
)
~~~

Cả tử số và mẫu số đều trả series với labels **service, region**. Nhờ cùng khóa nhóm, Prometheus có thể ghép các series tương ứng để chia.

### 7.2. Ví dụ sai do labels khác nhau

Tử số:

~~~promql
sum by (service, region) (
  rate(http_requests_total{status=~"5.."}[5m])
)
~~~

Mẫu số:

~~~promql
sum by (service) (
  rate(http_requests_total[5m])
)
~~~

Tử số có service,region, mẫu số chỉ có service. Phép chia mặc định có thể không match như mong muốn hoặc trả kết quả không đủ. Nếu chủ đích muốn mỗi region chia cho tổng service, cần dùng vector matching rõ ràng như **on(service) group_left** sau khi xác minh cardinality và ngữ nghĩa. Nhưng khi câu hỏi là **error ratio theo từng region**, mẫu số phải giữ region tương ứng.

**Không thêm group_left để che một thiết kế phạm vi không nhất quán.** Trước hết xác định tỷ lệ đang muốn tính theo service, region hay toàn bộ.

### 7.3. Dùng on(...) khi thật sự cần

Ví dụ numerator/denominator đã tổng hợp khác số nhãn:

~~~promql
error_rate_by_region
/
on (service, region)
request_rate_by_region
~~~

on(service,region) chỉ định labels dùng để ghép series. Nó không tự thêm điều kiện lọc, không tạo số liệu thiếu và không bảo đảm hai query đo cùng cohort. Phải kiểm tra cardinality: một series ở vế trái có thể match bao nhiêu series ở vế phải.

### 7.4. Giữ hoặc bỏ nhãn có chủ đích

Nếu bỏ region khỏi cả hai vế, ta đang tính tỷ lệ toàn service; nếu giữ ở cả hai, ta đang tính theo region. Không để một bên giữ route mà bên kia bỏ route nếu không có lý do và matching được xác định.

**Labels là một phần của định nghĩa scope**, không chỉ là cách tô màu legend.

## 8. Mẫu số bằng 0, No data và series lỗi vắng mặt

### 8.1. Bốn trường hợp khác nhau

| Tử số (errors) | Mẫu số (requests) | Kết quả toán học/diễn giải |
|---:|---:|---|
| 0 | 100 | **0% lỗi** — có request và không ghi nhận lỗi |
| 5 | 100 | **5% lỗi** |
| 0 | 0 | **Không xác định** (0/0), không phải 0% |
| Không có series | Không có series | **No data/không đủ quan sát** |
| Không có error series | 100 | Có thể là 0 lỗi **chỉ khi instrumentation đảm bảo** series lỗi vắng có nghĩa là không có lỗi |

### 8.2. Không dùng or vector(0) một cách máy móc

Một số người thêm:

~~~promql
error_rate or vector(0)
~~~

để panel luôn hiện số. Cách này có thể biến **No data** thành **0** và che mất scrape failure, selector sai hoặc backend lỗi. Ngoài ra, vector 0 không nhất thiết giữ labels cần thiết cho từng service/region.

Chỉ tạo giá trị mặc định khi đã xác nhận ngữ nghĩa **series không tồn tại có nghĩa là không có sự kiện**, và vẫn giữ một tín hiệu riêng theo dõi chất lượng dữ liệu.

### 8.3. Numerator không có series nhưng denominator có dữ liệu

Với một số instrumentation, counter theo status=5xx chỉ xuất hiện sau khi lỗi đầu tiên xảy ra. Khi không có 5xx series, mẫu số vẫn có request bình thường. Nếu hợp đồng metric xác nhận điều đó có nghĩa **0 lỗi**, có thể tạo numerator zero theo đúng nhãn từ denominator:

~~~promql
(
  sum by (service, region) (
    rate(
      http_requests_total{
        env="prod",
        status=~"5.."
      }[5m]
    )
  )
  or on (service, region)
  (
    0 *
    sum by (service, region) (
      rate(
        http_requests_total{
          env="prod"
        }[5m]
      )
    )
  )
)
/
sum by (service, region) (
  rate(
    http_requests_total{
      env="prod"
    }[5m]
  )
)
~~~

Cách này dùng denominator để tạo một **zero vector có cùng labels** cho nhóm không có numerator series. Chỉ dùng khi metric family và instrumentation được hiểu rõ; nếu numerator mất do scrape/query lỗi, phép or có thể che dấu lỗi dữ liệu. Cần có panel/alert riêng về telemetry health.

### 8.4. Phân biệt no traffic với no telemetry

- **No traffic:** không có request trong cửa sổ, có thể là trạng thái bình thường ở service ít sử dụng.
- **No telemetry:** Prometheus không thu thập được metric, target mất, query lỗi hoặc dữ liệu chưa ingest.
- **No error series:** có thể là không phát sinh lỗi, nhưng cũng có thể do instrumentation chỉ tạo series khi có event.
- **Denominator zero:** không có mẫu đủ điều kiện để tính ratio.

Nên hiển thị thêm **request rate** và **scrape health** cạnh error ratio. Khi denominator bằng 0, panel có thể hiển thị **No traffic / Not enough requests**; khi query lỗi hoặc thiếu mẫu, hiển thị **No data / Telemetry unavailable**.

## 9. Bộ lọc và cohort phải nhất quán

### 9.1. Cùng service, environment và tenant

~~~promql
sum(rate(http_requests_total{
  env="prod",
  service="checkout",
  status=~"5.."
}[5m]))
/
sum(rate(http_requests_total{
  env="prod",
  service="checkout"
}[5m]))
~~~

Nếu tử số dùng env=prod mà mẫu số không lọc env, tỷ lệ sẽ bị pha với staging/test. Nếu tử số dùng tenant=team-a mà mẫu số không lọc tenant, tỷ lệ team-a không còn đúng.

### 9.2. Cùng route và method

Ví dụ chỉ đo endpoint POST /orders:

~~~promql
sum(rate(http_requests_total{
  env="prod",
  service="checkout",
  route="/orders",
  method="POST",
  status=~"5.."
}[5m]))
/
sum(rate(http_requests_total{
  env="prod",
  service="checkout",
  route="/orders",
  method="POST"
}[5m]))
~~~

Nếu một bên dùng route template /orders/:id, bên kia dùng raw URL /orders/123, hai vế có thể khác tập request hoặc cardinality. Nên dùng **label route chuẩn hóa** cùng instrumentation cho cả hai.

### 9.3. Cùng version khi so sánh deployment

~~~promql
sum by (version) (
  rate(http_requests_total{
    env="prod",
    service="checkout",
    status=~"5.."
  }[5m])
)
/
sum by (version) (
  rate(http_requests_total{
    env="prod",
    service="checkout"
  }[5m])
)
~~~

Không chia lỗi của version mới cho request của mọi version rồi kết luận chất lượng version mới. Để so sánh có ý nghĩa, phải cùng route mix hoặc ghi nhận các cohort khác nhau rõ ràng.

### 9.4. Cùng quy tắc loại trừ

Nếu loại bỏ:

- Health check.
- Synthetic monitoring.
- Canceled requests.
- Internal retries.
- Test traffic.
- Request không thuộc SLI.

thì áp dụng cùng định nghĩa cho tử số và mẫu số. Nếu một bộ lọc chỉ áp dụng ở một vế, nó thay đổi cohort và có thể tạo bias.

## 10. Tính tỷ lệ theo nhiều cấp độ

| Cấp độ | Query grouping | Câu hỏi |
|---|---|---|
| Toàn hệ thống | Không giữ label service/region | Tổng tỷ lệ lỗi trong cohort |
| Theo service | by(service) | Service nào có tỷ lệ cao? |
| Theo region | by(region) | Vùng nào đang gặp vấn đề? |
| Theo route | by(route) | Endpoint nào lỗi? |
| Theo version | by(version) | Bản triển khai nào có tỷ lệ khác? |
| Theo tenant | by(tenant) nếu được phép | Tenant nào bị ảnh hưởng? |

**Cả hai vế phải dùng cùng grouping.** Nếu muốn tính ratio theo service,region, tử số và mẫu số đều sum by(service,region). Nếu muốn tỷ lệ tổng thể, bỏ cả hai nhãn khỏi cả hai vế.

Không nhóm theo request_id, trace_id hoặc nhãn có cardinality quá cao để làm dashboard tổng quan. Những định danh này phù hợp hơn cho logs/traces và điều tra một request cụ thể.

## 11. SQL: cùng WHERE, cùng GROUP BY và mẫu số đúng

Giả sử PostgreSQL có bảng http_requests với một hàng cho mỗi request hoàn tất:

| Cột | Ý nghĩa |
|---|---|
| ts | Thời điểm request hoàn tất |
| env | Môi trường |
| service | Dịch vụ |
| region | Vùng |
| route | Route chuẩn hóa |
| status_code | HTTP status code |
| tenant_id | Tenant |

### 11.1. Query tỷ lệ lỗi theo service và region

~~~sql
SELECT
  service,
  region,
  COUNT(*) FILTER (WHERE status_code >= 500 AND status_code < 600) AS error_requests,
  COUNT(*) AS total_requests,
  COUNT(*) FILTER (WHERE status_code >= 500 AND status_code < 600)::numeric
    / NULLIF(COUNT(*), 0) AS error_ratio
FROM http_requests
WHERE $__timeFilter(ts)
  AND env = '$env'
  AND service IN (${service:sqlstring})
GROUP BY service, region
ORDER BY error_ratio DESC;
~~~

Trong ví dụ:

- **Tử số:** request 5xx trong cohort đã lọc.
- **Mẫu số:** tất cả request trong cùng cohort.
- **WHERE** lọc thời gian, env và service trước khi đếm.
- **GROUP BY** giống nhau cho cả hai thống kê.
- NULLIF(COUNT(*),0) tránh chia cho 0; khi không có request, ratio trả NULL.

${service:sqlstring} là placeholder minh họa định dạng nội suy SQL-string của Grafana; cách viết chính xác phụ thuộc data source/plugin và biến multi-value. Kiểm tra query sau nội suy bằng Query inspector.

### 11.2. Thêm route vào cohort

~~~sql
SELECT
  service,
  region,
  route,
  COUNT(*) FILTER (WHERE status_code >= 500 AND status_code < 600) AS error_requests,
  COUNT(*) AS total_requests,
  COUNT(*) FILTER (WHERE status_code >= 500 AND status_code < 600)::numeric
    / NULLIF(COUNT(*), 0) AS error_ratio
FROM http_requests
WHERE $__timeFilter(ts)
  AND env = '$env'
  AND service = '$service'
GROUP BY service, region, route;
~~~

### 11.3. Một hàng có phải một request không?

Nếu bảng là request_attempts, mỗi logical request có thể có nhiều hàng do retries. COUNT(*) sẽ đếm **attempts**, không phải orders hoặc logical requests. Nếu muốn tỷ lệ logical request thất bại, cần xác định ID và trạng thái cuối cùng, loại trùng/aggregate theo logical request trước khi tính ratio.

Tương tự, nếu bảng chỉ lưu một dòng mỗi lỗi mà không lưu mọi request thành công, không thể lấy COUNT(*) làm mẫu số tổng request.

## 12. Loki: ratio từ logs chỉ đúng khi log events đại diện cùng đơn vị

Loki có thể được dùng để tạo metric query từ logs. Nhưng cần xác định **mỗi request có bao nhiêu log record**, logs có bị sample hoặc drop không và numerator/denominator có cùng pipeline không.

### 12.1. Ví dụ khi mỗi request có một completion log

Giả sử ứng dụng phát đúng một JSON log khi mỗi request hoàn tất, có service, env, region, status_code, và pipeline ghi đầy đủ mọi request đủ điều kiện. Khi đó một ví dụ LogQL metric query:

**Tử số:**

~~~logql
sum by (service, region) (
  count_over_time(
    {env="prod", service="checkout"}
      | json
      | status_code >= 500
    [5m]
  )
)
~~~

**Mẫu số:**

~~~logql
sum by (service, region) (
  count_over_time(
    {env="prod", service="checkout"}
      | json
    [5m]
  )
)
~~~

**Tỷ lệ:**

~~~logql
sum by (service, region) (
  count_over_time(
    {env="prod", service="checkout"}
      | json
      | status_code >= 500
    [5m]
  )
)
/
sum by (service, region) (
  count_over_time(
    {env="prod", service="checkout"}
      | json
    [5m]
  )
)
~~~

Cú pháp pipeline/field filter cần khớp schema log và phiên bản Loki. Truy vấn chỉ có ý nghĩa **request error ratio** nếu có đúng một completion log cho mỗi request đủ điều kiện, không bị lọc mất success logs và không bị sampling/drop khác nhau.

### 12.2. Vì sao đếm ERROR log / tổng log thường không phải error ratio?

Một request có thể tạo 10 dòng INFO và 1 dòng ERROR; request khác tạo 2 dòng INFO; request thành công có thể không log. Khi đó:

\[
\frac{\text{ERROR log lines}}{\text{All log lines}}
\neq
\frac{\text{Failed requests}}{\text{All requests}}
\]

Đây là **error-log-line ratio**, không phải HTTP request error ratio. Đặt tên đúng nếu đó là tín hiệu bạn muốn theo dõi.

### 12.3. Log ingestion và sampling

Nếu logs chỉ được giữ cho lỗi hoặc một phần request, mẫu số không đại diện toàn bộ traffic. Trong trường hợp đó, hãy dùng metrics counter đầy đủ làm nguồn tỷ lệ chính, còn Loki dùng để **giải thích** lỗi và tìm nguyên nhân.

## 13. gRPC, queue và business failure

### 13.1. gRPC status

Nếu metric có label grpc_code, có thể tính ratio request không thành công theo định nghĩa đã chọn:

~~~promql
sum(
  rate(grpc_server_handled_total{
    service="checkout",
    grpc_code!="OK"
  }[5m])
)
/
sum(
  rate(grpc_server_handled_total{
    service="checkout"
  }[5m])
)
~~~

Cần xác minh metric name, label value và liệu status **CANCELLED, INVALID_ARGUMENT, DEADLINE_EXCEEDED** có được tính là failure cho SLI hay không. Nếu định nghĩa chỉ tính lỗi server-side, không gom tất cả code khác OK một cách máy móc.

### 13.2. Queue consumer

Ví dụ:

\[
\text{Message failure ratio}
=
\frac{\text{Messages kết thúc xử lý ở trạng thái failed}}
{\text{Messages đã xử lý và đủ điều kiện}}
\]

Không dùng **retry attempts** ở tử số và **distinct messages** ở mẫu số nếu mục tiêu là message failure ratio. Nếu cần đo retry pressure, đó là metric riêng.

### 13.3. Business outcome

Một endpoint có thể trả HTTP 200 nhưng nghiệp vụ thanh toán bị từ chối hợp lệ. Nếu định nghĩa “lỗi” là **thanh toán thất bại do hệ thống**, phải phân biệt:

- Từ chối hợp lệ do insufficient funds.
- Lỗi gateway/bank timeout.
- Lỗi nội bộ do exception.
- Người dùng hủy thanh toán.
- Duplicate request được idempotency xử lý.

Không suy business failure từ HTTP status đơn lẻ nếu hợp đồng nghiệp vụ có quy tắc khác.

## 14. Dashboard Grafana: trình bày tỷ lệ cùng mẫu số

### 14.1. Một panel error ratio chưa đủ ngữ cảnh

Một dashboard nên đặt các tín hiệu gần nhau:

| Panel | Câu hỏi |
|---|---|
| **Error ratio (%)** | Tỷ lệ request lỗi là bao nhiêu? |
| **Error requests/s** | Có bao nhiêu lỗi theo tốc độ? |
| **Total requests/s** | Mẫu số/traffic có đủ lớn không? |
| **p95/p99 latency** | Trải nghiệm tail latency thay đổi thế nào? |
| **Scrape/telemetry health** | Có thể tin dữ liệu thu thập không? |
| **By service/region/route** | Nhóm nào bị ảnh hưởng? |

Một tỷ lệ 100% trên một request không giống 10% trên 100.000 request. Vì vậy luôn đặt **request volume** hoặc **total eligible requests** gần tỷ lệ.

### 14.2. Unit và tên panel

- Raw ratio 0–1: dùng **Percent (0.0–1.0)**.
- Query đã nhân 100: dùng đơn vị phù hợp với thang 0–100, không dùng sai scale.
- Tên panel nên ghi **Checkout 5xx ratio — 5m**, không chỉ “Error”.
- Mô tả nêu rõ **5xx / all eligible HTTP requests**, cửa sổ 5 phút, filter env/route.
- Nếu numerator/denominator lấy từ logs hoặc attempts, ghi rõ **log-line ratio** hoặc **attempt failure ratio**.

### 14.3. Variables và chained filters

Các biến env, service, region, route phải được dùng **đồng nhất ở cả tử số và mẫu số**. Nếu một variable bị thay ở một vế mà quên vế còn lại, dashboard có thể trả một tỷ lệ nhìn hợp lý nhưng sai phạm vi.

Nếu bật Multi-value/All, kiểm tra query sau nội suy:

~~~promql
sum by (service, region) (
  rate(http_requests_total{
    env="$env",
    service=~"${service:regex}",
    status=~"5.."
  }[5m])
)
/
sum by (service, region) (
  rate(http_requests_total{
    env="$env",
    service=~"${service:regex}"
  }[5m])
)
~~~

### 14.4. Transformations có thể làm lệch phạm vi

Nếu panel dùng nhiều queries và transformations:

- Kiểm tra **Reduce**, **Join by field**, **Merge series/tables**, **Labels to fields**.
- Đảm bảo numerator và denominator đang join theo cùng keys.
- Không join chỉ theo service nếu dữ liệu còn khác region/tenant.
- Không lấy Last của numerator ở timestamp này và Last của denominator ở timestamp khác mà không hiểu cách align.
- Kiểm tra dữ liệu trước và sau transformation bằng **Inspect → Data**.

Nếu có thể, tính ratio ở PromQL/SQL/LogQL nơi semantics rõ ràng rồi trả một field duy nhất cho panel.

## 15. Tỷ lệ lỗi, SLO và alert rule

### 15.1. Threshold hiển thị

Ví dụ panel tô vàng từ **1%** và đỏ từ **5%**. Đây là **ngưỡng hiển thị** để người xem nhận biết mức độ. Nó không tự tạo alert.

### 15.2. Alert cần điều kiện và mẫu tối thiểu

Một rule minh họa có thể kiểm tra:

- Error ratio **> 5%**.
- Request rate đủ lớn, ví dụ **> 1 request/s**.
- Condition duy trì trong **5 phút**.
- Có xử lý No data/Error rõ.
- Có labels/annotations và notification routing.

Ví dụ PromQL logic (đặt cùng định nghĩa service/region):

~~~promql
(
  error_ratio_by_service > 0.05
)
and on (service, region)
(
  request_rate_by_service > 1
)
~~~

error_ratio_by_service và request_rate_by_service ở đây là **recording rules hoặc biểu thức đã định nghĩa trước**; cần bảo đảm cùng labels và thời gian đánh giá. Điều kiện traffic tối thiểu tránh một vài request tạo tỷ lệ rất cao, nhưng không được dùng để che lỗi khi traffic thấp nếu dịch vụ vẫn có yêu cầu availability khác.

### 15.3. Error budget và burn rate

Error ratio có thể được dùng trong SLO. Nếu SLO availability là **99,9%**, error budget tương ứng **0,1%** theo định nghĩa SLI. Một tỷ lệ lỗi 5% vượt xa ngân sách đó, nhưng cách cảnh báo cần xem **cửa sổ ngắn/dài, burn rate và traffic**.

Không áp một threshold chung cho mọi dịch vụ. Chọn theo SLO, tác động người dùng, volume và chính sách đội vận hành.

### 15.4. Pending và No data

Alert rule có evaluation interval và pending period riêng. **Không** suy alert Firing từ panel đỏ. Khi mẫu số bằng 0 hoặc query không có dữ liệu, phải quyết định rule ở trạng thái No Data/Error theo yêu cầu vận hành; không đổi kết quả thành 0% chỉ để tránh cảnh báo.

## 16. Các sai lầm thường gặp

| Sai lầm | Vì sao sai | Cách sửa |
|---|---|---|
| Tử số production, mẫu số mọi env | Cohort khác nhau | Dùng cùng env selector |
| Tử số checkout, mẫu số toàn hệ thống | Service scope khác | Cùng service hoặc cùng grouping |
| Tử số route A, mẫu số mọi route | Endpoint scope khác | Cùng route template |
| Tử số 5m, mẫu số 1h | Time window khác | Cùng rate/increase window |
| Lấy trung bình error ratio mỗi instance | Không trọng số theo traffic | Sum errors / sum requests |
| sum(counter) rồi mới rate | Có thể che reset từng instance | rate từng series rồi sum |
| Dùng raw cumulative counter | Không phản ánh cửa sổ mong muốn | rate()/increase() |
| 5xx / 2xx | Mẫu số bỏ 3xx/4xx nhưng gọi tổng request | Xác định denominator đúng nghiệp vụ |
| status!~"2.." gọi là 5xx | Bao gồm các mã không phải 5xx | Dùng status=~"5.." nếu đúng định nghĩa |
| ERROR logs / all logs gọi là request error ratio | Log lines không đồng nghĩa requests | Dùng metric request counter hoặc completion log đủ bao phủ |
| 0/0 hiển thị 0% | Không có request nhưng bị coi là không lỗi | Hiển thị No traffic/Not enough data |
| or vector(0) che No data | Mất telemetry bị biến thành zero | Chỉ default khi semantics được xác nhận |
| Numerator không có series bị hiểu luôn là 0 | Có thể là instrumentation/scrape lỗi | Kiểm tra denominator và telemetry health |
| Ratio theo region nhưng mẫu số toàn service | Labels không cùng nhóm | Giữ region ở cả hai vế |
| Vector matching sai | Labels khác nhau/cardinality khác | Group cùng keys, kiểm tra on/group_left |
| Threshold nhập 5 cho raw 0–1 | Sai thang phần trăm | Dùng 0,05 |
| Chỉ xem ratio, không xem volume | Mẫu nhỏ làm ratio dao động | Hiển thị total requests và errors |
| Query variable áp một vế | Tử số/mẫu số dùng cohort khác | Dùng chung filters/variables |
| Tử số tính retries, mẫu số logical requests | Khác đơn vị quan sát | Chọn attempt ratio hoặc logical request ratio |
| Cùng tên panel nhưng query window khác | So sánh không công bằng | Ghi rõ window, thống nhất query |

## 17. Kịch bản sự cố: error ratio tăng sau deployment

Giả sử checkout triển khai phiên bản mới lúc **14:05**. Dashboard hiện:

| Metric | Trước deploy (13:55–14:05) | Sau deploy (14:05–14:15) |
|---|---:|---:|
| Requests | 60.000 | 50.000 |
| HTTP 5xx | 120 | 2.500 |
| Error ratio | 0,2% | 5,0% |
| p95 latency | 280 ms | 950 ms |

Tính:

\[
120/60000=0.2\%
\]

\[
2500/50000=5\%
\]

Hai khoảng đều 10 phút và cùng service/env/cohort. Vì vậy so sánh có ý nghĩa nếu bộ lọc và định nghĩa request/error giống nhau.

### 17.1. Trình tự điều tra

1. Mở **Query inspector** để xác nhận tử số/mẫu số dùng cùng env, service, route và time window.
2. Kiểm tra **request volume** và số lỗi tuyệt đối, không chỉ phần trăm.
3. Phân nhóm theo version hoặc region nếu instrumentation cho phép.
4. Mở **Time series** để xem thời điểm error ratio bắt đầu tăng.
5. Dùng **Loki** tìm log lỗi checkout trong đúng cửa sổ và filters.
6. Dùng **Tempo** mở trace có trace ID thật để xác định span chậm/lỗi.
7. Kiểm tra rollout, dependency và thay đổi cấu hình.
8. Sau mitigation, xác minh cả error ratio, request volume, p95 và telemetry health phục hồi.

### 17.2. Một phát hiện giả nhưng rất nguy hiểm

Giả sử query cũ tính:

- Tử số: 2.500 lỗi của checkout production.
- Mẫu số: 100.000 request của checkout cả production và staging.

Kết quả hiển thị **2,5%**. Query sửa đúng scope có mẫu số production 50.000 và cho **5%**.

Dashboard cũ đã **đánh giá thấp một nửa** mức lỗi vì mẫu số chứa traffic ngoài cohort. Phép chia đúng về số học nhưng sai về phạm vi.

### 17.3. Kết luận có căn cứ

Có thể kết luận: **error ratio 5xx của checkout production tăng từ 0,2% lên 5% trong hai cửa sổ 10 phút cùng định nghĩa** nếu query và dữ liệu đã được kiểm chứng.

Chưa thể kết luận deployment là nguyên nhân duy nhất nếu chưa đối chiếu logs/traces, dependency và thời điểm thay đổi. Correlation theo thời gian là bằng chứng điều tra, không tự chứng minh quan hệ nhân quả.

## 18. Bài thực hành với dữ liệu mẫu

### 18.1. Bảng dữ liệu theo region

Cho hai region:

| Region | Total requests | 5xx errors |
|---|---:|---:|
| apac | 9.000 | 90 |
| eu | 1.000 | 100 |
| **Tổng** | **10.000** | **190** |

Tính:

- APAC: 90 / 9000 = **1%**.
- EU: 100 / 1000 = **10%**.
- Toàn service: 190 / 10000 = **1,9%**.
- Trung bình hai tỷ lệ vùng: (1% + 10%) / 2 = **5,5%** — không phải request-weighted overall ratio.

### 18.2. Thử query theo region

~~~promql
sum by (region) (
  rate(http_requests_total{
    env="prod",
    service="checkout",
    status=~"5.."
  }[5m])
)
/
sum by (region) (
  rate(http_requests_total{
    env="prod",
    service="checkout"
  }[5m])
)
~~~

Kiểm tra kết quả có hai series apac/eu và đơn vị ratio 0–1. Nếu query không trả một vùng, xác định là không có traffic, không có series hay filter sai trước khi kết luận.

### 18.3. Bài tập SQL

Dùng bảng giả định http_requests với một hàng mỗi request:

~~~sql
SELECT
  region,
  COUNT(*) FILTER (WHERE status_code >= 500 AND status_code < 600) AS errors,
  COUNT(*) AS requests,
  COUNT(*) FILTER (WHERE status_code >= 500 AND status_code < 600)::numeric
    / NULLIF(COUNT(*), 0) AS error_ratio
FROM http_requests
WHERE ts >= TIMESTAMP '2026-01-01 10:00:00'
  AND ts <  TIMESTAMP '2026-01-01 10:10:00'
  AND env = 'prod'
  AND service = 'checkout'
GROUP BY region
ORDER BY region;
~~~

Đây là timestamp giả định phục vụ bài tập; trong Grafana thực tế nên dùng macro thời gian phù hợp. Cần xác nhận mỗi hàng là một request đủ điều kiện và không có duplicate do join.

### 18.4. Các trường hợp test biên

| Tử số | Mẫu số | Kết quả cần hiểu |
|---:|---:|---|
| 0 | 100 | 0% |
| 1 | 100 | 1% |
| 5 | 100 | 5% |
| 10 | 100 | 10% |
| 0 | 0 | Không xác định/No traffic |
| 2 | 0 | Dữ liệu mâu thuẫn hoặc phạm vi instrumentation không nhất quán; điều tra |
| No data | 100 | Numerator telemetry vắng; chỉ coi 0 nếu hợp đồng metric xác nhận |
| 5 | No data | Không đủ mẫu để tính tỷ lệ |

**Không để panel âm thầm đổi các trường hợp không xác định thành 0%.**

## 19. Checklist thiết kế query và dashboard

- [ ] Tôi đã định nghĩa chính xác **một đơn vị quan sát**: request, attempt, transaction, message hay log event.
- [ ] Tử số là tập lỗi trong đúng cohort của mẫu số.
- [ ] Cùng env, tenant, service, region, route, method, version theo yêu cầu.
- [ ] Cùng chính sách loại health checks, synthetic, canceled hoặc retry.
- [ ] Cùng time window và mốc đánh giá.
- [ ] Tôi tính rate/increase trên counter trước khi sum.
- [ ] Tôi tổng hợp errors / requests, không lấy trung bình không trọng số các tỷ lệ nhỏ.
- [ ] Tôi giữ cùng grouping labels và hiểu vector matching.
- [ ] Tôi xác nhận status=~"5.." đúng với định nghĩa lỗi của SLI.
- [ ] Tôi không gọi status!~"2.." là 5xx ratio.
- [ ] Tôi kiểm tra numerator series vắng có nghĩa zero errors hay telemetry thiếu.
- [ ] Tôi phân biệt 0/0, No data, null, NaN và stale.
- [ ] Tôi không dùng or vector(0) để che dữ liệu thiếu.
- [ ] Tôi hiển thị request volume/error count cạnh ratio.
- [ ] Tôi xác nhận unit raw 0–1 và Percent (0.0–1.0) hoặc thang 0–100.
- [ ] Tôi kiểm tra biến Grafana được nội suy giống nhau ở cả hai vế.
- [ ] Tôi dùng Query inspector/Inspect Data để xác minh query và labels.
- [ ] Tôi không coi log-line ratio là request error ratio khi log không đủ một bản ghi/request.
- [ ] Tôi phân biệt threshold hiển thị với alert rule.
- [ ] Tôi đã kiểm thử dữ liệu mẫu, biên và tình huống denominator bằng 0.
- [ ] Tôi đã lưu dashboard và mở lại kiểm tra query/units/legend.

## 20. Câu hỏi tự kiểm tra

**Câu 1.** Một query tính 5xx của checkout production chia cho tất cả request của mọi service. Phép tính có đúng error ratio checkout production không?

**Câu 2.** Tử số và mẫu số có cùng service nhưng khác region. Điều gì có thể xảy ra?

**Câu 3.** Vì sao phải dùng rate() trên từng counter series trước khi sum()?

**Câu 4.** Instance A có 9.900 request, 99 lỗi; instance B có 100 request, 50 lỗi. Error ratio toàn service là bao nhiêu?

**Câu 5.** Vì sao trung bình (1% + 50%) / 2 không phải request-weighted ratio của hai instance?

**Câu 6.** Tử số bằng 0 và mẫu số bằng 0. Có thể hiển thị 0% không?

**Câu 7.** Vì sao ERROR log lines / all log lines không tự động là request error ratio?

**Câu 8.** Một request bị retry ba lần, mỗi lần lỗi; mẫu số đếm một logical request. Tỷ lệ được tính đang đo gì và sai ở đâu?

**Câu 9.** Muốn tỷ lệ lỗi theo service,region, tử số và mẫu số phải sum by những labels nào?

**Câu 10.** Dashboard dùng raw ratio 0,04 nhưng hiển thị 0,04%. Cần kiểm tra điều gì?

**Câu 11.** Có nên thêm or vector(0) cho mọi numerator không có series?

**Câu 12.** Nếu denominator có dữ liệu nhưng numerator không có series, điều kiện nào cho phép coi numerator là 0?

### Gợi ý đáp án

1. **Không.** Mẫu số phải lọc cùng service/environment với tử số.
2. Query có thể không match hoặc trả tỷ lệ sai cohort; cần cùng grouping hoặc vector matching có chủ đích.
3. Để xử lý counter reset riêng từng instance trước khi tổng hợp.
4. 149 / 10.000 = **1,49%**.
5. Vì nó cho hai instance trọng số ngang nhau dù lượng traffic khác nhau.
6. **Không.** 0/0 không xác định; biểu diễn No traffic/Not enough data.
7. Một request có thể sinh nhiều logs hoặc không sinh log; logs có thể sample/drop.
8. Nó trộn attempt count với logical request count; cần thống nhất đơn vị quan sát.
9. service và region ở cả hai vế.
10. Unit: Percent (0.0–1.0) hay Percent (0–100), và raw query có nhân 100 chưa.
11. **Không.** Có thể che No data/scrape failure và mất labels.
12. Khi instrumentation đảm bảo series lỗi chỉ xuất hiện khi có lỗi, denominator vẫn đầy đủ và telemetry health được kiểm tra độc lập.

## 21. Ghi nhớ

Một **error ratio đáng tin** không bắt đầu từ phép chia; nó bắt đầu từ việc định nghĩa **đếm cái gì**. Tử số phải là tập lỗi trong **cùng cohort** với mẫu số; cả hai vế phải cùng environment, service, tenant, route/region, đơn vị quan sát, bộ lọc và cửa sổ thời gian. Với Prometheus counter, dùng **rate/increase từng series rồi mới tổng hợp**, giữ cùng labels và tính **tổng errors / tổng requests** để có tỷ lệ có trọng số theo traffic.

Khi mẫu số bằng 0, query rỗng hoặc telemetry không đầy đủ, đừng ép kết quả thành **0%**. Hãy phân biệt **không có lỗi trong traffic có thật**, **không có traffic**, **không có dữ liệu** và **lỗi truy vấn**. Trình bày error ratio cạnh request volume, latency và source health; dùng Loki/Tempo để điều tra nguyên nhân; dùng alert rule riêng để cảnh báo. Như vậy, một con số phần trăm trên Grafana phản ánh đúng tập request mà người vận hành đang quan tâm, thay vì chỉ là kết quả của một phép chia có vẻ hợp lý.
