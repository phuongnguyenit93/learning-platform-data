# Dùng nguồn Dashboard để tái sử dụng kết quả truy vấn khi phù hợp

> **Chương:** Nguồn dữ liệu  
> **Module:** `OBSERVABILITY_VISUALIZATION_GRAFANA`  
> **Bối cảnh:** Thiết kế dashboard Grafana để truy vấn và trực quan hóa metrics, logs và traces từ Prometheus, Loki, Tempo hoặc nguồn tương thích. Người học sử dụng Explore, panels, variables, transformations, liên kết tín hiệu, phân quyền và provisioning để phân tích sự cố hệ thống.

Một dashboard quan sát dịch vụ thường có nhiều góc nhìn về cùng tập dữ liệu: biểu đồ lưu lượng theo thời gian, số liệu lưu lượng hiện tại, biểu đồ lỗi và bảng tổng hợp. Nếu sao chép cùng một truy vấn sang nhiều panel, Grafana có thể phải gửi các truy vấn trùng lặp đến Prometheus, Loki, cơ sở dữ liệu hoặc hệ thống quan sát khác. **Dashboard data source** giải quyết trường hợp này bằng cách cho panel thứ hai **sử dụng lại kết quả truy vấn của một panel nguồn trong chính dashboard đó**.

Bài học này giải thích bản chất của nguồn `-- Dashboard --`, hướng dẫn cấu hình bằng tình huống cụ thể, chỉ ra khi nào việc tái sử dụng hiệu quả và khi nào cần truy vấn trực tiếp tới data source gốc. Mục tiêu là giảm công việc dư thừa cho backend mà vẫn giữ panel dễ hiểu, dữ liệu đúng và luồng điều tra metrics–logs–traces rõ ràng.

## 1. Dashboard data source là gì?

Trong Grafana, **data source thông thường** (ví dụ Prometheus, Loki, Tempo) là kết nối tới nơi lưu dữ liệu. **Dashboard** là một data source đặc biệt có sẵn trong Grafana: nó **không kết nối đến một backend lưu trữ mới**, mà trỏ tới một panel khác đã có các query và đã nhận được dữ liệu trên **cùng dashboard**.

Ví dụ, thay vì để ba panel truy vấn cùng một biểu thức PromQL:

~~~mermaid
flowchart LR
    P["Prometheus"] -->|"query A"| V1["Panel Time series"]
    P -->|"query A"| V2["Panel Stat"]
    P -->|"query A"| V3["Panel Table"]
~~~

Ta đặt query A ở một panel nguồn, sau đó để các panel còn lại đọc chung kết quả:

~~~mermaid
flowchart LR
    P["Prometheus"] -->|"query A"| S["Panel nguồn: query A"]
    S -->|"dùng kết quả A"| V1["Panel Time series"]
    S -->|"dùng kết quả A"| V2["Panel Stat"]
    S -->|"dùng kết quả A"| V3["Panel Table"]
~~~

Khi nhiều panel dùng chung dữ liệu, cách này **có thể giảm số truy vấn gửi tới backend** và tránh duy trì nhiều bản sao của một biểu thức. Việc cải thiện tốc độ thực tế phụ thuộc độ nặng của query, kích thước kết quả, cách Grafana refresh và số bước xử lý dữ liệu trong trình duyệt.

### Phân biệt các khái niệm dễ nhầm

| Khái niệm | Nó tái sử dụng gì? | Phạm vi và mục đích |
|---|---|---|
| **Dashboard data source** | **Kết quả đã trả về** của query trong panel nguồn | Các panel trong **cùng dashboard**; hạn chế query trùng lặp |
| Sao chép/duplicate panel | Bản sao cấu hình query và hiển thị | Panel mới vẫn có thể thực hiện query riêng |
| Library panel | Cấu hình panel dùng lại ở các dashboard | Phục vụ nhất quán giao diện/cấu hình; không tự bảo đảm dùng chung một lần thực thi query |
| Saved query, nếu phiên bản/gói dịch vụ hỗ trợ | Định nghĩa query để dùng lại | Giảm việc viết lại query; không đồng nghĩa chia sẻ dữ liệu đã truy vấn |
| Query cache của backend/Grafana | Kết quả query được cache theo chính sách | Tối ưu ở tầng khác; thời hạn và khả năng dùng lại phụ thuộc hệ thống |
| Mixed data source | Nhiều query tới các nguồn khác nhau trong **một panel** | So sánh nhiều backend; mỗi query vẫn chạy ở nguồn của nó |
| Dashboard variable | Giá trị lọc hoặc tham số của query | Thay ngữ cảnh như service/environment; không phải bộ nhớ đệm kết quả |

**Ranh giới cốt lõi:** Dashboard data source chỉ có trong trình chỉnh sửa panel **thuộc một dashboard**; nó **không có trong Explore**, không dùng để tham chiếu tùy ý panel trên dashboard khác và không tạo ra “truy vấn lồng” kiểu lấy đầu ra PromQL làm đầu vào của một PromQL thứ hai.

## 2. Khi nào nên và không nên sử dụng?

### Những trường hợp phù hợp

1. **Cùng tập dữ liệu, nhiều cách nhìn:** một time series cho xu hướng, một Stat cho giá trị hiện tại và một Table để xem chi tiết.
2. **Một số query tốn tài nguyên được lặp lại nhiều lần:** query có thể trả về bộ kết quả chung; các panel đích chỉ thay đổi biểu diễn hoặc giảm/giữ trường.
3. **Muốn tổ chức query ở một nơi:** người bảo trì sửa query nguồn; các panel tham chiếu nhận kết quả mới thay vì phải sửa từng bản sao.
4. **Nguồn thiếu một khả năng lọc trực tiếp:** lấy dữ liệu ở panel nguồn rồi áp dụng transformation ở panel đích, nếu kết quả có trường/nhãn cần lọc.
5. **Các panel dùng cùng ngữ cảnh:** chung time range, service, environment, độ phân giải và cách tính chỉ số.

### Những trường hợp không phù hợp

- **Khác dashboard:** không dùng Dashboard data source làm cơ chế truyền dữ liệu giữa hai dashboard. Có thể dùng dashboard link để điều hướng; dashboard đích vẫn phải có nguồn truy vấn riêng.
- **Khác mục tiêu truy vấn hoặc tham số quan trọng:** nếu một panel cần query độ phân giải cao cho 5 phút, panel khác cần query tổng hợp 30 ngày, dùng chung một result set dễ làm sai kết luận hoặc tạo payload quá lớn.
- **Cần dữ liệu bổ sung mà query nguồn chưa trả về:** transformation chỉ thao tác với dữ liệu đã nhận; nó không tự truy xuất thêm metric, log hoặc trace còn thiếu.
- **Query kết quả nhỏ nhưng xử lý client quá nặng:** chia sẻ một bảng hàng triệu dòng cho nhiều panel có thể tăng RAM, thời gian transformation và độ trễ vẽ.
- **Cần kiểm soát truy cập khác nhau:** filter/transformation ở panel đích **không phải cơ chế bảo mật**. Không chia sẻ kết quả nguồn chứa dữ liệu nhạy cảm sang đối tượng không được phép xem.
- **Query dùng cho alert rule:** thiết kế alert dựa trên nguồn dữ liệu/query được hệ thống alerting hỗ trợ theo cách độc lập; không coi sự phụ thuộc kết quả của panel Dashboard là nguồn dữ liệu vận hành của alert.

Một nguyên tắc thực tế: **chỉ chia sẻ khi các panel thực sự tiêu thụ cùng một dữ liệu**. Nếu phải mở rộng truy vấn nguồn quá rộng để phục vụ các nhu cầu rất khác nhau, lợi ích giảm query có thể không bù được chi phí truyền và xử lý kết quả.

## 3. Chuẩn bị một ví dụ quan sát dịch vụ

Giả sử đang theo dõi dịch vụ `checkout` bằng Grafana kết nối Prometheus. Ứng dụng phát metric dạng counter `http_requests_total`, với các nhãn `service`, `env`, `status`. Đây là **tên metric và nhãn ví dụ**, không phải metric mặc định mà mọi Prometheus đều có.

Dashboard cần bốn panel:

| Panel | Câu hỏi trả lời | Dữ liệu cần |
|---|---|---|
| **P0 · Query nguồn HTTP** | Giá trị gốc cho lưu lượng và 5xx được tính ra sao? | Query A, B tới Prometheus |
| **P1 · Traffic trend** | Tổng request/giây biến động thế nào? | Chỉ kết quả A |
| **P2 · Server errors trend** | Request 5xx/giây tăng ở thời điểm nào? | Chỉ kết quả B |
| **P3 · Errors now** | Tốc độ 5xx gần thời điểm hiện tại là bao nhiêu? | Chỉ kết quả B, rút gọn thành một giá trị |

Trước khi thực hiện, cần:

- Một Grafana đã đăng nhập, có quyền tạo/sửa dashboard và đã cấu hình data source Prometheus truy cập được.
- Metric `http_requests_total` có dữ liệu với những nhãn phù hợp. Nếu hệ thống dùng `http_server_requests_seconds_count`, `http_requests_count`, `code` hoặc `status_code` thì cần sửa query cho đúng instrumentation của ứng dụng.
- Dữ liệu ở khoảng thời gian đang xem; thử query trong **Explore** trước khi dựng panel.
- Dashboard chọn đúng time range và refresh interval; khi so sánh nhiều panel, tránh để từng panel cố ý dùng time range khác nhau.

### Định nghĩa query nguồn

Query **A** là tổng request/giây của checkout:

~~~promql
sum(
  rate(http_requests_total{service="checkout",env="staging"}[5m])
)
~~~

Query **B** là tổng request HTTP **5xx/giây**:

~~~promql
sum(
  rate(
    http_requests_total{
      service="checkout",
      env="staging",
      status=~"5.."
    }[5m]
  )
)
~~~

Trong PromQL, `rate(counter[5m])` ước tính tốc độ tăng theo giây của counter trong cửa sổ 5 phút, còn `sum(...)` gộp những chuỗi có cùng phạm vi dịch vụ/môi trường. Với query B, nhãn `status` được giả định chứa chuỗi mã HTTP ba chữ số. Nếu hệ thống dùng `code` hoặc phân loại lỗi khác, thay cho đúng; không nên mặc định 4xx cũng là lỗi máy chủ.

**Vì sao tạo hai query?** P1 dùng A, P2 và P3 dùng B. Một panel nguồn có thể chứa **nhiều query**; panel Dashboard sử dụng kết quả của panel đó và có thể lọc theo query refId ở bước transformation. Đừng hiểu “một panel nguồn” là “một query duy nhất”.

> Nếu không có metric HTTP thực, có thể thực hành cơ chế chia sẻ bằng một query đơn giản đã có dữ liệu như `up` hoặc dữ liệu thử nghiệm phù hợp; khi ấy phải đổi tên panel và ý nghĩa cho đúng, không mô tả `up` là lưu lượng request.

## 4. Tạo panel nguồn dùng Prometheus

1. Mở dashboard muốn xây dựng hoặc tạo dashboard mới, ví dụ **`Checkout · HTTP service overview`**.
2. Thêm visualization/panel mới. Chọn data source **Prometheus** (hoặc nguồn metrics tương thích đã kiểm chứng).
3. Trong khu vực **Queries**, tạo query A như trên, giữ refId **A**; thêm query B, giữ refId **B**.
4. Chạy và kiểm tra cả hai trong bảng dữ liệu hoặc preview: A và B đều có đơn vị **requests/second**; B không được lớn hơn A nếu cùng phạm vi và nhãn dữ liệu hợp lệ.
5. Đặt tên **`P0 · HTTP queries (source)`**, thêm description giải thích query A/B và nguồn instrumentation.
6. Lưu dashboard. Panel P0 là nơi quản lý query; có thể dùng visualization Time series để nhìn đồng thời A/B hoặc kiểu hiển thị khác phù hợp. Không cần tạo một data source mới trong mục quản trị Connections.

Điểm quan trọng là **P0 có dữ liệu hợp lệ** trước khi bất kỳ panel tham chiếu nào sử dụng nó. Nếu P0 trả `No data` do nhãn sai hoặc time range ngoài phạm vi, các panel đích cũng không tự tìm được dữ liệu thay thế.

### Kiểm tra dữ liệu trước khi tiếp tục

| Điều thấy trong P0 | Cần làm |
|---|---|
| A và B đều có chuỗi thời gian | Có thể chuyển sang bước tham chiếu |
| A có dữ liệu, B trống | Xác nhận thực sự có 5xx hay chỉ chưa xuất hiện chuỗi mang nhãn 5xx; phân biệt thiếu dữ liệu với bằng 0 |
| Cả hai trống | Kiểm tra data source, time range, metric, nhãn, scrape |
| B lớn hơn A | Rà phạm vi query, nhãn, aggregation và khả năng dữ liệu bị nhân bản/khác collection |
| Một số điểm lệch không hợp lý | Xác minh scrape interval, reset counter, cửa sổ rate và sự thay đổi label |

## 5. Tạo các panel dùng Dashboard data source

Đường đi trong UI thay đổi chút ít giữa các bản Grafana, nhưng trình tự cốt lõi giống nhau.

### 5.1. Panel P1 — lưu lượng theo thời gian

1. Trên **cùng dashboard** với P0, thêm panel mới và mở trình chỉnh sửa.
2. Trong tab **Queries**, mở menu **Data source**, chọn **`-- Dashboard --`** (thường hiện tên **Dashboard**).
3. Ở **Source panel** hoặc **Use results from panel**, chọn **`P0 · HTTP queries (source)`**.
4. Ở tùy chọn **Data**, chọn **All data** để dùng dữ liệu truy vấn. Một số phiên bản có lựa chọn riêng cho annotations; annotations không phải lựa chọn của ví dụ này.
5. Do P0 có query A và B, trong **Transformations** thêm **Filter data by query refId** (tên mục có thể khác nhẹ theo bản Grafana), giữ **A**, bỏ **B** khỏi dữ liệu hiển thị.
6. Chọn visualization **Time series**, đặt tên **`P1 · Requests/s`**, chọn đơn vị requests/second, lưu dashboard.

P1 giờ sử dụng **kết quả A do P0 đã truy vấn**. Đổi kiểu visualization hoặc thêm transformation ở P1 không đòi hỏi sao chép chuỗi PromQL A vào panel đích.

### 5.2. Panel P2 — lỗi máy chủ 5xx theo thời gian

Tạo tiếp panel mới trên dashboard, chọn data source **Dashboard**, source panel **P0**, data **All data**. Dùng **Filter data by query refId** để giữ **B**, bỏ A. Chọn **Time series**, đặt tên **`P2 · HTTP 5xx/s`**, đơn vị requests/second.

P2 thể hiện **tốc độ request lỗi 5xx**, không phải tỷ lệ lỗi phần trăm. Nếu muốn hiển thị **error rate (%)**, cần tính đúng `5xx rate / total rate`, thông thường nên tính bằng PromQL tại nguồn (và bổ sung vào P0 dưới dạng query riêng để chia sẻ nếu cần). Việc chỉ đổi đơn vị panel từ requests/second sang percent sẽ **không** chuyển đổi được đại lượng.

### 5.3. Panel P3 — giá trị 5xx gần nhất

Tạo panel mới cũng chọn **Dashboard → P0 → All data**, giữ query **B**. Sau đó chọn visualization **Stat** và cấu hình phép rút gọn **Last (not null)** hoặc lựa chọn tương đương của phiên bản đang dùng. Đặt tên **`P3 · Current HTTP 5xx/s`** và giữ đơn vị requests/second.

Giá trị này đại diện **điểm quan sát hợp lệ mới nhất trong khoảng thời gian được chọn** sau các phép xử lý của query. Nó không nhất thiết là một phép đo “tại đúng thời điểm hiện tại” nếu dữ liệu đến trễ hoặc dashboard đang xem một khoảng lịch sử. Đừng dùng `Max` rồi đặt tiêu đề “Current”, vì `Max` là đỉnh của toàn cửa sổ, không phải giá trị gần nhất.

### Bản đồ quan hệ sau khi tạo

~~~mermaid
flowchart TB
    DS["Prometheus"]
    P0["P0 · Source panel<br/>Query A: requests/s<br/>Query B: HTTP 5xx/s"]
    P1["P1 · Requests/s<br/>Dashboard + giữ A"]
    P2["P2 · HTTP 5xx/s<br/>Dashboard + giữ B"]
    P3["P3 · Current HTTP 5xx/s<br/>Dashboard + giữ B + Last not null"]
    DS -->|"thực thi A và B"| P0
    P0 -->|"kết quả đã có"| P1
    P0 -->|"kết quả đã có"| P2
    P0 -->|"kết quả đã có"| P3
~~~

Nếu tự cấu hình từng panel P1, P2, P3 bằng PromQL riêng, cùng query B được chạy ở P2 và P3. Với cách chia sẻ, P0 thực hiện **A và B**; những panel tham chiếu tái sử dụng kết quả. Lợi ích lớn hơn khi nhiều panel cùng tiêu thụ một query phức tạp, đặc biệt với dashboard có các phép truy vấn nặng.

## 6. Điều gì được tái sử dụng, điều gì vẫn chạy riêng?

Dashboard data source lấy **result set của panel nguồn**, có thể chứa nhiều query/chuỗi/khung dữ liệu (**data frames**). Panel đích sử dụng tập dữ liệu đó theo nhu cầu; **transformations và cấu hình visualization của panel đích được áp dụng riêng**.

| Thành phần | Nơi cấu hình | Khi tái sử dụng |
|---|---|---|
| Query và query refId A/B | P0, data source Prometheus | Đây là nguồn tạo result set cho P1–P3 |
| Dashboard time range và variables dùng trong query | Dashboard/P0 | Thay đổi có thể kích hoạt P0 chạy lại; các panel đích nhận kết quả mới |
| Source panel selection | Từng panel đích | Xác định sẽ đọc từ P0 hay một panel khác |
| Chọn All data/annotations | Từng panel đích | Chọn loại dữ liệu muốn tham chiếu |
| Filter theo query refId/trường/giá trị | Từng panel đích | Chọn phần kết quả cần hiển thị |
| Reduce, join, organize fields | Từng panel đích | Xử lý trên kết quả nhận được, không sửa dữ liệu gốc |
| Unit, legend, threshold, visualization | Từng panel đích | Có thể khác nhau tùy câu hỏi của người xem |

**Không có phép “truy vấn tiếp” tự động:** Nếu P0 truy vấn Prometheus để lấy chuỗi thời gian, P1 không thể truyền chuỗi đó trở lại Prometheus làm đầu vào trực tiếp của một PromQL mới thông qua Dashboard data source. Muốn tính thêm ở phía nguồn, sửa/thêm query tại P0; muốn xử lý trên dữ liệu đã trả về, dùng transformation tại panel đích.

### Transformation nào nên dùng?

| Tình huống | Transformation/thiết lập gợi ý | Lưu ý |
|---|---|---|
| P0 có A và B; P1 chỉ cần A | **Filter data by query refId** | Kiểm tra refId thực tế; phụ thuộc khả năng data source cung cấp refId |
| Cùng một time series cần giá trị hiện tại | **Reduce** hoặc cách tính trong Stat | Chọn `Last (not null)`, `Mean`, `Max` cho đúng câu hỏi |
| Một bảng dữ liệu quá nhiều cột | **Organize fields** hoặc **Filter fields by name** | Chỉ loại cột không dùng, tránh nhầm tên/đơn vị |
| Cần chỉ xem hàng có `status="error"` | **Filter data by values** trên trường chứa status | Phải có trường status trong kết quả trả về; nhãn Prometheus không phải lúc nào cũng là một cột |
| Cần bảng tổng hợp theo service | **Group by** trên bảng thích hợp | Kiểm tra phép tính và cardinality; cân nhắc aggregate ngay tại backend |
| Muốn hợp nhất bảng từ nhiều query | **Join by field** khi có khóa chung hợp lệ | Join sai hoặc thiếu khóa có thể nhân bản dòng hoặc bỏ sót dữ liệu |

Trong ví dụ metrics A/B, **lọc theo refId** dễ và rõ ràng hơn cố gắng tách từng series bằng tên hiển thị. Nếu data source/định dạng result không hỗ trợ refId theo cách mong đợi, kiểm tra **Table view**, **Query inspector** và thử một phép lọc trường khác phù hợp hoặc tách panel nguồn. Không nên viết một biểu thức regex trên tên field rồi mặc nhiên coi nó đúng ở mọi loại dữ liệu.

Thứ tự transformation cũng quan trọng: một phép **Reduce** có thể làm mất cột thời gian, khiến transformation sau đó không còn dữ liệu cần lọc. Hãy lọc phần dữ liệu trước, sau đó mới rút gọn/đổi tên để kết quả dễ kiểm chứng.

## 7. Dashboard variables, refresh và time range

Giả sử dashboard có variable `service` và `env`. Có thể sửa query A ở P0 thành:

~~~promql
sum(
  rate(
    http_requests_total{
      service=~"$service",
      env=~"$env"
    }[$__rate_interval]
  )
)
~~~

Và query B thành:

~~~promql
sum(
  rate(
    http_requests_total{
      service=~"$service",
      env=~"$env",
      status=~"5.."
    }[$__rate_interval]
  )
)
~~~

`$service` và `$env` ở đây là biến của dashboard; `$__rate_interval` là biến tích hợp thường được dùng khi tính rate với Prometheus, giúp chọn cửa sổ phù hợp với khoảng thời gian và scrape interval. Trước khi dùng, phải tạo biến và kiểm tra chúng thực sự có giá trị khớp các nhãn. Nếu muốn hiển thị **riêng từng service** thay vì cộng các service đã chọn, giữ nhãn trong phép tổng hợp, ví dụ `sum by (service)(...)`.

Khi người xem đổi `service` hoặc `env`, **P0** có thể chạy lại query với tham số mới, sau đó P1–P3 sử dụng kết quả cập nhật. Các panel đích **không có quyền tự đổi query nguồn theo biến riêng của chúng**. Nếu mỗi panel muốn xem một service khác nhau đồng thời, cân nhắc để P0 lấy kết quả phân nhóm theo service rồi lọc tại panel đích, hoặc dùng các query nguồn riêng có bộ lọc cụ thể.

### Ba lựa chọn ảnh hưởng tới khả năng tái sử dụng

1. **Phạm vi thời gian:** Cùng một khoảng 1 giờ là điều kiện tự nhiên để chia sẻ. Panel cần 7 ngày hoặc interval khác nên được kiểm tra riêng, vì giảm/đổi cách tổng hợp ở client không nhất thiết tái tạo đúng một query 7 ngày tại backend.
2. **Refresh:** Auto-refresh hoặc thay time range sẽ làm dữ liệu nguồn thay đổi. Panel đích có thể cập nhật theo P0, nhưng tổng số lần fetch thực tế còn phụ thuộc tải trang, caching, cơ chế query và plugin.
3. **Cửa sổ query:** Dùng `[5m]` hay `[$__rate_interval]` đều là lựa chọn tính toán. Không so sánh hai panel là “giống nhau” khi một panel dùng cửa sổ 1 phút, còn panel khác muốn 30 phút, dù metric đầu vào cùng tên.

Một lưu ý về tổ chức UI: đừng xây dựng toàn bộ dashboard phụ thuộc một panel nguồn mà người quản trị dễ xóa, đổi tên gây hiểu nhầm hoặc cấu hình thành trạng thái không được tải. Đặt tên rõ, ghi mô tả phụ thuộc và thử hoạt động sau khi thay đổi layout, ẩn/thu gọn hàng hoặc đổi chế độ refresh ở phiên bản Grafana thực tế.

## 8. Lợi ích hiệu năng: cách đo thay vì chỉ ước lượng

Giả sử có bốn panel cần hai loại dữ liệu A/B. Nếu các panel tự gửi A/B nhiều lần, tổng số query logic có thể lớn hơn đáng kể so với cấu hình một panel nguồn chạy hai query rồi các panel khác tham chiếu. Nhưng **một request HTTP không nhất thiết tương đương một PromQL query**: Grafana/backend có thể batch, cache, retry hoặc thay đổi cách tải kết quả.

Vì vậy, mục tiêu kiểm chứng là:

> **Cùng dữ liệu hiển thị đúng, trong cùng điều kiện, số lần thực thi query trùng lặp tại backend giảm và người dùng không bị chậm đáng kể vì xử lý kết quả tại client.**

### Quy trình so sánh

1. Chọn time range và biến cố định, tạm dừng auto-refresh để kết quả dễ đo.
2. Ở dashboard mẫu **chưa chia sẻ**, dùng **Query inspector** của từng panel và/hoặc công cụ đo ở backend để ghi số query logic, thời gian trả dữ liệu và kích thước result.
3. Tạo phiên bản sử dụng P0 và Dashboard data source theo bài này; xem lại các query từ P0 và kiểm tra P1–P3 hiển thị đúng.
4. Làm mới dashboard trong điều kiện tương tự; đối chiếu query gửi tới backend, thời gian tải và dấu hiệu xử lý nặng tại trình duyệt.
5. Đổi `service`, `env` và time range; xác minh tất cả panel cập nhật nhất quán, không giữ kết quả cũ sai ngữ cảnh.
6. Ghi kết quả và quyết định giữ hay bỏ tối ưu.

**Không kết luận “giảm đúng N HTTP requests” chỉ bằng việc đếm số panel**, vì cơ chế gửi request có thể gom nhiều query hoặc dùng cache. Query inspector trong panel Dashboard có thể hiển thị thông tin khác với panel truy vấn nguồn; đối với phép đo chặt chẽ, đối chiếu query A/B thực tế trên datasource/proxy hoặc số liệu truy vấn của backend.

### Tại sao chia sẻ có thể làm dashboard chậm hơn?

Một P0 quá rộng có thể kéo hàng nghìn series để phục vụ vài panel chỉ cần tổng hợp rất nhỏ. Khi ấy chi phí chuyển result qua Grafana và áp dụng transformations nhiều lần trên client có thể cao hơn chạy một vài query đã **aggregate/filter từ backend**. Cần theo dõi:

- **Cardinality:** số chuỗi do tổ hợp nhãn sinh ra, đặc biệt các nhãn `user_id`, `request_id`, URL chứa ID...
- **Khoảng thời gian và step:** truy vấn 30 ngày với độ phân giải quá cao tạo lượng điểm dữ liệu lớn.
- **Kích thước result:** Table hoặc logs trả nhiều hàng có thể khiến trình duyệt tốn RAM.
- **Số transformation:** join, tính toán, rút gọn lặp ở nhiều panel cũng tiêu tốn thời gian.
- **Tính đúng:** tối ưu query không có giá trị nếu làm sai phân đoạn dữ liệu hoặc mất khả năng đi sâu khi điều tra.

Đôi khi nên chia thành **hai hoặc ba panel nguồn theo phạm vi dữ liệu** thay vì một panel nguồn khổng lồ cho toàn dashboard.

## 9. Mối liên hệ với metrics, logs và traces

Dashboard data source không giới hạn ở việc nghĩ về PromQL: cơ chế của nó là tái sử dụng **result set từ panel có dữ liệu**, nên tư duy tương tự có thể áp dụng cho dữ liệu dạng bảng hoặc chuỗi từ các plugin khác, miễn là Grafana hiển thị và transformation sử dụng được khung dữ liệu tương ứng.

Tuy nhiên, cần phân biệt **chia sẻ kết quả đã có** với **liên kết giữa các tín hiệu**:

| Nhu cầu | Công cụ phù hợp |
|---|---|
| Vẽ cùng metrics trên Time series, Stat và Table | Dashboard data source tham chiếu panel metrics nguồn |
| Tạo nhiều kiểu bảng tổng hợp từ một kết quả query Loki phù hợp | Dashboard data source + transformations, nếu khối lượng dữ liệu hợp lý |
| Tìm log cụ thể ở mốc spike | **Explore + Loki**, có lọc thời gian/service |
| Mở trace theo trace ID lấy từ log | Derived field/data link/correlations phù hợp và **Tempo** |
| Từ biểu đồ metrics nhảy sang dashboard điều tra | Data link/dashboard link, giữ time range và biến nếu cấu hình đúng |
| Kết hợp query Prometheus, Loki, Tempo có bối cảnh khác nhau | Các data source truy vấn thực tế; Mixed hoặc các panel riêng khi thích hợp |

Ví dụ, một panel LogQL lấy nhiều dòng log rồi các panel khác biến đổi để đếm/tổng hợp ở client **không** tự thay thế được một truy vấn Loki tổng hợp có phạm vi thời gian, parsing và aggregate đúng ở nguồn. Tương tự, lấy metric từ Prometheus không sinh ra trace ở Tempo: để điều tra end-to-end, ứng dụng và collector phải phát telemetry cùng nhãn và trace ID tương quan.

Điều cần giữ ở một dashboard observability tốt là **khả năng từ tín hiệu tổng quan chuyển sang bằng chứng chi tiết**. Dùng Dashboard data source để giảm query trùng lặp trên các góc nhìn tương tự; dùng Explore, data links và quan hệ metrics–logs–traces để chuyển giữa các loại câu hỏi khác nhau.

## 10. Phụ thuộc, quyền truy cập và bảo trì dashboard

### Xem các panel tham chiếu như một sơ đồ phụ thuộc

P1–P3 phụ thuộc P0. Mọi thay đổi ở P0 có thể ảnh hưởng đồng thời đến các panel phía sau:

- **Đổi tên P0:** tùy cấu hình/phiên bản, panel đích thường lưu tham chiếu tới panel nguồn; vẫn cần kiểm tra tham chiếu sau khi đổi tên/di chuyển.
- **Xóa P0 hoặc đổi datasource/query:** P1–P3 có thể không còn dữ liệu hoặc hiển thị sai chỉ số.
- **Đổi refId A/B hoặc cấu trúc data frame:** transformation lọc theo refId ở panel đích có thể cần cập nhật.
- **Đổi variable/time range:** kiểm tra dữ liệu có đổi đúng ở toàn bộ các panel tham chiếu.
- **Export/import hoặc provisioning:** sau khi triển khai dashboard JSON, kiểm tra lại ID/tham chiếu panel, UID nguồn thực tế, query và biến; không giả định mọi thao tác sao chép đều giữ quan hệ.

Nên đặt một mô tả ngay trong panel nguồn như:

> **Nguồn truy vấn chung của dashboard Checkout.** Query A = tổng requests/s, B = HTTP 5xx/s. Các panel Requests/s, HTTP 5xx/s và Current HTTP 5xx/s sử dụng Dashboard data source tham chiếu panel này. Trước khi thay đổi A/B, kiểm tra các panel phụ thuộc.

### Tái sử dụng không làm thay đổi ranh giới phân quyền

Người xem dashboard cần được cấp quyền hợp lệ đối với dashboard, folder và data source theo phiên bản/gói Grafana của tổ chức. Kết quả đã truy vấn vẫn có thể chứa thông tin nhạy cảm, kể cả khi panel đích ẩn cột hoặc chỉ hiển thị một số tổng hợp. **Không coi transformation lọc dữ liệu là cơ chế kiểm soát quyền truy cập**.

Khi xây dựng hệ thống có nhiều team hoặc tenant, đặt điều kiện bảo mật ở cấp data source/backend, quyền tổ chức hoặc các lớp truy vấn được cho phép. Đừng gom dữ liệu nhiều tenant vào P0 rồi dựa vào dashboard variable để “phân quyền” xem dữ liệu.

### Provisioning và việc sửa dashboard

Nếu dashboard được lưu và triển khai qua JSON/provisioning/Git, cần đưa **cả source panel và các consumer** vào cùng artifact, kiểm thử sau import. Khi sửa từ UI, lưu thay đổi đúng nguồn quản lý mà tổ chức chọn để tránh việc lần triển khai sau ghi đè các tùy chỉnh. Review một thay đổi query nguồn như một thay đổi có nhiều panel bị ảnh hưởng.

## 11. Lỗi thường gặp và cách khoanh vùng

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Không thấy `-- Dashboard --` trong Explore | Dashboard data source không có trong Explore | Mở trình chỉnh sửa panel **bên trong dashboard** |
| Không thấy panel P0 trong danh sách nguồn | P0 chưa lưu, đang ở dashboard khác hoặc không đủ điều kiện tham chiếu | Lưu P0 và mở panel đích trên **cùng dashboard** |
| P1–P3 đều `No data` | P0 hoặc data source gốc không có dữ liệu | Kiểm tra P0, Explore, time range, nhãn và query |
| P1 thấy cả A và B | Chưa thêm transformation chọn refId | Dùng **Filter data by query refId**, chỉ giữ A |
| P2 hiển thị “%” nhưng giá trị quá lớn | Truy vấn B là 5xx/giây, bị đặt nhầm đơn vị percent | Giữ đơn vị requests/s hoặc bổ sung query tỷ lệ lỗi thật |
| P3 khác P2 ở điểm mới nhất | Chọn cách reduce khác, khác time range hoặc điểm cuối null | Đối chiếu `Last (not null)`, thời gian và dữ liệu đầu vào |
| P1–P3 sai sau khi sửa P0 | Đổi refId, query, tên field hoặc cấu trúc frame | Kiểm tra panel đích và transformations sau thay đổi |
| Dashboard chậm hơn | P0 trả quá nhiều dữ liệu, transform/join nặng | Thu hẹp query tại nguồn, tách nhóm panel nguồn, đo lại |
| Dữ liệu không cập nhật khi đổi variable | Variable chưa dùng trong query P0, hoặc bộ lọc không khớp nhãn | Sửa query tại **P0**, kiểm tra giá trị variable và refresh |
| Sau import bị mất liên kết panel | Tham chiếu nguồn bị thay đổi khi xuất/nhập/chỉnh dashboard | Kiểm tra và thiết lập lại **Source panel**, lưu dashboard |

**Trình tự chẩn đoán hiệu quả:** xem kết quả query ở P0 → xem refId/dữ liệu được chọn trong panel đích → xem transformation → kiểm tra visualization/unit → kiểm tra quá trình refresh và phụ thuộc.

## 12. Thực hành tổng hợp: chia sẻ kết quả truy vấn, kiểm chứng độ đúng

**Bối cảnh:** Dashboard theo dõi `checkout` có ba panel dùng lặp query HTTP. Người vận hành muốn giảm query trùng mà vẫn giữ một biểu đồ lưu lượng, một biểu đồ lỗi và một Stat lỗi hiện tại.

### Nhiệm vụ

1. Tạo hoặc dùng dashboard thử nghiệm có data source Prometheus và một metric HTTP có dữ liệu.
2. Tạo panel nguồn P0 với A = tổng requests/s và B = tổng 5xx/s; mô tả rõ nhãn, đơn vị và cửa sổ `rate()`.
3. Tạo P1, P2, P3 bằng **Dashboard data source**, chọn P0 làm source và **All data**. Lọc A/B bằng transformation phù hợp.
4. Cấu hình P1/P2 dạng Time series, P3 dạng Stat với phép giảm phù hợp. Kiểm tra P2 và P3 cùng dùng kết quả B và cùng đơn vị.
5. Đổi time range (ví dụ 15 phút, 1 giờ); nếu có variables, đổi service và environment. Đối chiếu panel đích với P0 và với query tương ứng trong Explore.
6. Dùng Query inspector hoặc số liệu backend để kiểm tra query logic thực thi có giảm khi chuyển từ ba query riêng sang chia sẻ P0 hay không. Không cần đưa ra con số cải thiện nếu không có phép đo.
7. Tạm đổi một query ở P0 theo cách có kiểm soát, quan sát panel phụ thuộc, sau đó khôi phục. Ghi rõ vì sao cần review thay đổi nguồn.
8. Giải thích bằng hai tình huống cụ thể khi nào không nên dùng Dashboard data source, ví dụ khác time range hoặc dữ liệu quá rộng.

### Bằng chứng và tiêu chí đạt

| Bằng chứng | Điều cần xác nhận |
|---|---|
| P0 có query A và B | Hai query chạy đúng và trả dữ liệu hợp lệ |
| P1–P3 dùng `Dashboard → P0` | Không sao chép lại PromQL vào các panel đích |
| P1 chỉ hiển thị A, P2/P3 chỉ B | Transformations đúng với refId và mục tiêu |
| P3 dùng phép `Last (not null)` | Giá trị và đơn vị phù hợp tình huống |
| Đổi variable/time range rồi đối chiếu | Dữ liệu cập nhật, không dùng giá trị cũ sai ngữ cảnh |
| So sánh query trước/sau | Có giải thích dựa trên phép đo hoặc giới hạn đo |
| Ghi chú phụ thuộc | Người tiếp nhận hiểu các panel bị ảnh hưởng khi đổi P0 |

### Câu hỏi tự đánh giá

1. Tại sao duplicate một panel không đồng nghĩa với tái sử dụng **kết quả truy vấn**?
2. Một panel nguồn có ba query A, B, C; nếu panel đích chỉ cần B, bước nào giúp tránh hiển thị A/C?
3. Khi dashboard cần hai time range khác nhau để so sánh, có nên ép cả hai panel dùng chung một result set không? Vì sao?
4. Vì sao chỉ nhìn thấy cùng một biểu đồ chưa đủ để kết luận backend nhận ít query hơn?
5. Khi xóa panel nguồn, cần kiểm tra và sửa những gì ở các panel sử dụng Dashboard data source?
6. Một transformation che trường `user_id` có đủ để bảo vệ dữ liệu nhiều tenant không? Cần đặt ranh giới ở đâu?

## 13. Tóm tắt lựa chọn kỹ thuật

Hãy dùng **Dashboard data source** khi nhiều panel trong **cùng dashboard** muốn hiển thị hoặc xử lý khác nhau từ **cùng kết quả query**. Duy trì query ở panel nguồn, lựa chọn đúng source panel và **All data** ở panel đích, rồi áp dụng lọc, rút gọn và cấu hình visualization riêng cho từng mục đích. Kiểm tra kỹ thời gian, biến lọc, query refId và phụ thuộc khi sửa dashboard.

Nếu các panel cần truy vấn khác ngữ cảnh, dữ liệu bổ sung hoặc một phép tổng hợp mà backend làm tốt hơn, hãy truy vấn trực tiếp ở data source thích hợp. Với dashboard quan sát hệ thống, sự tái sử dụng kết quả nên hỗ trợ mục tiêu cuối cùng: hiển thị đúng metrics, giảm tải hợp lý và giữ đường đi từ số liệu bất thường tới logs, traces và bằng chứng điều tra.

### Tài liệu tham khảo chính thức

- [Grafana documentation — Data sources: Dashboard](https://grafana.com/docs/grafana/latest/datasources/).
- [Grafana documentation — Share query results with another panel](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/query-transform-data/share-query/).
- [Grafana documentation — Transform data](https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/query-transform-data/transform-data/).
- [Grafana documentation — Filter and group by / Dashboard data source](https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/filter-group-by/).
