# Độ chính xác phân vị, lựa chọn bucket và dữ liệu ở đuôi phân phối

## 1. Tại sao p95 hoặc p99 có thể đúng cú pháp nhưng sai nhận định vận hành?

Trong chương **Truy vấn phân phối** thuộc module **OBSERVABILITY_METRICS_PROMETHEUS**, các câu hỏi thường gặp là: 95% request hoàn thành dưới bao nhiêu mili giây, 99,9% request có chậm bất thường không, thời gian GC pause có đang tăng ở đuôi phân phối và ngưỡng latency SLO có thực sự bị vượt?

Prometheus giúp bạn quan sát những hiện tượng này bằng **histogram**, **summary**, PromQL và Grafana. Nhưng một con số `p99=1.2s` trên dashboard chưa chắc có nghĩa “mọi request đều dưới 1,2 giây”. Một classic histogram có bucket cao nhất hữu hạn là `le="1.2"` và `le="+Inf"` có thể **không biết** request chậm nhất thực tế là 3,2 giây, 30 giây hay lâu hơn.

Tương tự, p95 được ước tính là 440 ms trong khi phần lớn những request thuộc bucket chứa p95 thực sự mất 350 ms. **Phân vị là một ước lượng từ dữ liệu phân phối**, không phải một phép đo từng request có độ chính xác tùy ý.

Ba quyết định quan trọng trước khi tin một biểu đồ quantile:

1. **Dữ liệu được instrument thế nào?** Classic histogram có những ranh giới bucket nào, native histogram có resolution bao nhiêu, hay summary đã tính sẵn quantile?
2. **Bạn đang hỏi câu gì?** Phân vị p95/p99 là thời gian tại một thứ hạng; SLO “bao nhiêu % request ≤ 300 ms” là một tỷ lệ ở **ngưỡng cố định** — hai câu hỏi liên quan nhưng không giống nhau.
3. **Bạn cần độ chính xác ở đâu?** Trong vùng 200–500 ms quanh SLO, hay ở tail 2–10 giây, nơi 0,1% request chậm có thể ảnh hưởng nghiêm trọng dù median và p95 ổn?

### Mục tiêu học tập

Hoàn thành bài này, bạn có thể:

- Giải thích **quantile φ**, median, p95, p99, p99.9 và vai trò của kích thước mẫu.
- Đọc đúng **cumulative classic buckets**: `_bucket{le="..."}`, `_sum`, `_count` và `+Inf`.
- Dùng `histogram_quantile` với `rate` và `sum by(le,...)` đúng thứ tự, đúng đơn vị.
- Nhìn ra **sai số do nội suy trong bucket**, giới hạn của bucket `+Inf` và khác biệt **sai số giá trị** so với **sai số φ**.
- Chọn bucket boundaries quanh latency SLO và cả đuôi phân phối theo trade-off accuracy, cardinality, storage và throughput.
- So sánh classic/native histogram/summary và cách query mà **không** bình quân các p99 của nhiều replicas.
- Thực hiện lab Docker Compose với hai bộ bucket thưa/dày trên cùng một phân phối; đối chiếu giá trị thật với PromQL.
- Thiết kế dashboard, alerting/recording rules, runbook kiểm tra bucket health, missing data, low traffic và các thay đổi schema.

## 2. Phân vị là vị trí trong phân phối, không phải một phần trăm thời gian

Với `N` quan sát độ trễ, **p95 (φ = 0,95)** diễn tả giá trị mà xấp xỉ 95% số quan sát không vượt quá nó. `p99` mô tả ranh giới của 99% quan sát; khoảng 1% còn lại là phần đuôi trên mà bạn có thể muốn hiểu kỹ.

Ví dụ có 100 requests, sắp xếp duration tăng dần:

```text
Request thứ 1 ....................... thứ 95 ........... thứ 100
         |                                 |                 |
        nhanh                        vùng p95          tail cực chậm
```

| Chỉ số | Câu hỏi nó trả lời | Điều nó **không** nói |
| --- | --- | --- |
| Median/p50 | Khoảng giữa phân phối nằm ở đâu? | Đuôi 5% hay 1% chậm nhất |
| p90 | Khoảng 90% quan sát không vượt giá trị nào? | 10% còn lại chậm bao nhiêu |
| p95 | 95% quan sát nằm dưới vùng độ trễ nào? | Request chậm nhất là bao nhiêu |
| p99 | Vùng 1% chậm nhất bắt đầu ở đâu? | Có bao nhiêu requests tuyệt đối nếu traffic thay đổi |
| p99.9 | Vùng 0,1% chậm nhất bắt đầu ở đâu? | Giá trị cực đại chính xác và rủi ro từ mẫu ít |
| Max | Quan sát lớn nhất thực sự (nếu đo riêng) | Tần suất hay tỷ lệ các request chậm |

**Không được nhầm:** p95 bằng 300 ms **không** có nghĩa “95% tổng thời gian CPU là 300 ms” hoặc “5% request đều mất chính xác 300 ms”. Quantile dùng **thứ hạng các quan sát**, không phải tổng thời gian của chúng.

### Dữ liệu ở đuôi có thể ít về tỷ lệ nhưng nhiều về số lượng

Nếu hệ thống xử lý 2.000 requests/giây:

```text
1% chậm nhất  = 20 requests/giây
0,1% chậm nhất = 2 requests/giây

Trong 1 giờ:
1%   -> khoảng 72.000 requests
0,1% -> khoảng 7.200 requests
```

Khi traffic xuống 1 request/phút, 0,1% chỉ tương đương khoảng 0,06 request/giờ nếu lấy trung bình theo mô hình đều; một p99.9 trên cửa sổ ngắn lúc này rất thiếu ý nghĩa thống kê. **Phải luôn đặt quantile cạnh traffic volume và độ dài cửa sổ.**

## 3. Classic histogram có những series gì?

Một classic histogram Prometheus có tên cơ sở `http_request_duration_seconds` thường phát:

```text
# HELP http_request_duration_seconds Request latency in seconds.
# TYPE http_request_duration_seconds histogram
http_request_duration_seconds_bucket{route="/checkout",le="0.1"} 50
http_request_duration_seconds_bucket{route="/checkout",le="0.2"} 95
http_request_duration_seconds_bucket{route="/checkout",le="0.3"} 175
http_request_duration_seconds_bucket{route="/checkout",le="0.45"} 191
http_request_duration_seconds_bucket{route="/checkout",le="1.2"} 198
http_request_duration_seconds_bucket{route="/checkout",le="+Inf"} 200
http_request_duration_seconds_sum{route="/checkout"} 51.4
http_request_duration_seconds_count{route="/checkout"} 200
```

Các số chỉ là **minh họa của một thời điểm**, không phải output của Spring Boot đang chạy. Ba loại series:

- `_bucket{le="b"}`: **Counter tích lũy** số quan sát ≤ ranh giới trên `b` (bao gồm quan sát trong tất cả các bucket thấp hơn).
- `_sum`: tổng giá trị các quan sát, ở đây tính bằng **giây** đối với duration; với duration không âm, nó tăng theo thời gian.
- `_count`: tổng số quan sát (Counter), phải tương ứng với `_bucket{le="+Inf"}` nếu dữ liệu đúng.

**Một bucket không phải một khoảng riêng biệt.** Từ ví dụ:

```text
le=0.10  ->  50 quan sát <=0.10s
le=0.20  ->  95 quan sát <=0.20s (gồm 50 quan sát trước)
le=0.30  -> 175 quan sát <=0.30s
le=0.45  -> 191 quan sát <=0.45s
le=1.20  -> 198 quan sát <=1.20s
le=+Inf  -> 200 quan sát tổng cộng
```

Số quan sát **trong khoảng (0,30s,0,45s]** = `191 − 175 = 16`. Số quan sát **lớn hơn 1,2s** = `200 − 198 = 2`.

### Nhãn `le` là ranh giới trên, không phải quantile

`le` viết tắt “less than or equal”. `le="0.3"` là ngưỡng **300 ms**, không phải “phân vị thứ 30”. Một series có `le="0.3"` có thể chứa 20%, 80% hoặc 99% requests tùy traffic.

### Ranh giới `+Inf` là bắt buộc cho classic quantile

Bucket `le="+Inf"` thu toàn bộ quan sát, kể cả giá trị lớn hơn mọi ranh giới hữu hạn. Nếu không có nó, classic histogram không đầy đủ để tính `histogram_quantile`; với đầu vào classic thiếu bucket cao nhất `+Inf`, hàm có thể trả `NaN`.

### Raw cumulative counters khác distribution của khoảng thời gian

Các con số trong bảng là tổng tích lũy kể từ khi process/binder reset. Muốn quan sát **phân phối của 5 phút vừa qua**, hãy dùng `rate(_bucket[5m])` hoặc `increase(_bucket[5m])` theo nhu cầu, **không** đưa raw counters sống nhiều ngày vào `histogram_quantile` rồi gọi kết quả là p95 hiện tại.

## 4. Quy trình PromQL chuẩn cho classic histogram

### Một instance, không aggregation

```promql
histogram_quantile(
  0.95,
  rate(http_request_duration_seconds_bucket{job="checkout"}[5m])
)
```

Mỗi bộ nhãn ngoài `le` (như `job, instance, route, method`) tạo một histogram riêng để tính p95.

### Nhiều instances: rate trước, sum sau, giữ `le`

```promql
histogram_quantile(
  0.95,
  sum by (service, route, le) (
    rate(http_request_duration_seconds_bucket{
      job="checkout"
    }[5m])
  )
)
```

Quy tắc:

1. `rate(..._bucket[5m])`: chuyển cumulative bucket counters thành **tần suất quan sát/giây** trong 5 phút, xử lý Counter reset của từng series.
2. `sum by(service,route,le)`: cộng các bucket cùng ranh giới của các replicas thành phân phối tổng theo service + route.
3. `histogram_quantile(0.95,...)`: ước tính phân vị từ bộ bucket counters đã tổng hợp.

**Phải giữ `le` khi tổng hợp classic buckets.** Nếu viết `sum by(service,route)`, bạn đã bỏ ranh giới để hàm biết các buckets. Kết quả có thể rỗng hoặc `NaN` vì các float samples không có label `le` hợp lệ.

### p99, p99.9 cùng cách viết nhưng không cùng độ tin cậy

```promql
histogram_quantile(
  0.99,
  sum by (service, route, le) (
    rate(http_request_duration_seconds_bucket{job="checkout"}[5m])
  )
)
```

```promql
histogram_quantile(
  0.999,
  sum by (service, route, le) (
    rate(http_request_duration_seconds_bucket{job="checkout"}[5m])
  )
)
```

Đây là những quantile **khác nhau trên cùng phân phối trong cửa sổ**, nhưng p99.9 dễ rơi vào tail quá ít quan sát hoặc bucket `+Inf`. Không cho rằng tăng `φ` từ 0,99 lên 0,999 thì độ chính xác cũng tăng.

### Không tính “p95 toàn service” bằng trung bình p95 replicas

```promql
# SAI nếu mục tiêu là p95 tổng số requests trên toàn service.
avg by (service) (
  histogram_quantile(
    0.95,
    sum by (service, instance, le) (
      rate(http_request_duration_seconds_bucket{job="checkout"}[5m])
    )
  )
)
```

Phân vị **không tuyến tính**. Hai replicas có traffic 1 request/giây và 1.000 requests/giây không được gán trọng số bằng nhau khi tính phân phối toàn service. Phải **gộp bucket counters/rates trước**, rồi mới tính quantile.

## 5. Quantile được nội suy trong bucket như thế nào?

Trong classic histogram, Prometheus chỉ biết **số quan sát ở mỗi ranh giới trên**, không biết từng duration chính xác nằm ở đâu trong khoảng giữa hai ranh giới. Với phân vị nằm trong một bucket hữu hạn, `histogram_quantile` thường dùng giả định **phân bố đều trong khoảng** để nội suy tuyến tính.

Giả sử:

```text
Tổng quan sát N = 200
p95 -> vị trí 0.95 * N = 190

Bucket trước: le=0.30s, cumulative count=175
Bucket chứa p95: le=0.45s, cumulative count=191
Số quan sát trong bucket (0.30,0.45] = 16
Vị trí của p95 bên trong bucket = 190 - 175 = 15
```

Nội suy tuyến tính:

\[
\hat q_{0.95}=L+\frac{\varphi N-C_{\mathrm{prev}}}{C_{\mathrm{curr}}-C_{\mathrm{prev}}}(U-L)
\]

trong đó `L=0.30`, `U=0.45`, `φ=0.95`, `N=200`, `C_prev=175`, `C_curr=191`.

\[
\hat q_{0.95}
=0.30+\frac{190-175}{191-175}(0.45-0.30)
=0.440625\ \mathrm{s}
\]

**Kết quả 440,625 ms là ước lượng**, không phải duration chính xác của request thứ 190. Nếu tất cả 16 request trong bucket đều có duration **350 ms**, p95 thực tế trong một phân phối rời rạc có thể gần **350 ms**; chênh lệch ở ví dụ này khoảng **90,625 ms**, dù query PromQL hoàn toàn đúng.

Phạm vi chắc chắn từ classic bucket chứa quantile: giá trị phân vị nằm trong khoảng được quan sát bởi hai ranh giới bucket (theo giả định counters và dữ liệu hợp lệ). Hàm nội suy chọn một điểm trong khoảng đó, không khôi phục thông tin đã mất.

### Sơ đồ vùng sai số

```text
Latency (seconds)
0.10      0.20       0.30             0.45          1.20       +Inf
 |----------|----------|----------------|-------------|------------>
                        ^                ^
                  lower bound        upper bound
                        \_______ 16 events _______/
                                   p95 estimated ~=0.4406
                        real values inside bucket remain unknown
```

### Những trường hợp đặc biệt

- Với classic histogram chỉ có **dưới hai buckets**, kết quả `histogram_quantile` có thể là `NaN`.
- Nếu histogram không có quan sát trong đầu vào, kết quả là `NaN` thay vì một giá trị latency bằng 0.
- Nếu phân vị nằm trong **bucket cao nhất `+Inf`**, hàm trả **cận trên của bucket hữu hạn liền trước**, không trả `+Inf` và không biết max thực.
- Nếu bucket thấp nhất có upper bound dương, lower bound giả định là **0** cho phép nội suy trong bucket đó (theo ngữ nghĩa của hàm); đây vẫn là giả định về khoảng.
- Một bucket rất rộng làm **giới hạn sai số theo giá trị** lớn. Càng gần ngưỡng SLO cần quyết định, các ranh giới càng nên bao quanh vùng đó tốt.

## 6. Độ chính xác nằm ở đơn vị giá trị hay ở thứ hạng φ?

Hai kiểu sai số cần phân biệt:

| Kiểu sai số | Câu hỏi | Phù hợp với |
| --- | --- | --- |
| **Sai số giá trị** | p95 estimate lệch bao nhiêu ms/giây so với p95 thật? | Classic histogram với buckets được chọn trước |
| **Sai số thứ hạng φ** | Estimate gần phân vị thứ 95%, hay có thể thuộc vùng 94%–96%? | Một số thuật toán streaming summary với cấu hình error theo φ |

Classic histogram bảo đảm một điều hữu ích: nếu bạn biết phân vị nằm trong bucket hữu hạn `(L,U]`, thì độ rộng bucket `U−L` đặt ra **miền giá trị chưa xác định**. Tuy nhiên, **không thể từ đó tuyên bố sai số số học chính xác** của estimate nhỏ hơn một con số tùy ý; phân bố bên trong bucket chưa được quan sát.

Summary có thể tính quantile ngay tại exporter bằng thuật toán streaming và cấu hình sai số theo φ, ví dụ **φ = 0,95 ± 0,01**. Trong một phân phối có đuôi dốc, vùng từ phân vị 94% tới 96% có thể tương ứng hàng trăm mili giây chênh lệch.

### Ví dụ hai nhóm dữ liệu khác nhau nhưng cùng classic buckets

Giả sử bucket `(0.30,0.45]` chứa đúng 16 samples:

- Nhóm A: tất cả 16 samples đều **0,35 s**.
- Nhóm B: tất cả 16 samples đều **0,44 s**.

Hai nhóm có **cùng cumulative counts ở 0.30 s và 0.45 s**. `histogram_quantile` từ bucket counts có thể trả **cùng một estimate** dù p95 thật khác nhau khoảng 90 ms.

**Không có PromQL nào khôi phục được phân phối chính xác bên trong một classic bucket đã gộp.** Muốn thu hẹp khoảng không chắc chắn phải instrument buckets chi tiết hơn, chọn native histogram có resolution phù hợp hoặc thêm nguồn đo chuyên sâu như tracing/log sampling cho sự kiện tail.

## 7. Chọn bucket quanh SLO, không chỉ dùng một bộ mặc định ngẫu nhiên

Giả sử service checkout có SLO: **95% HTTP requests phải hoàn thành trong tối đa 300 ms**. Các mốc bucket nên phản ánh:

1. **Vùng nhanh thông thường:** đủ để nhìn median/p90.
2. **Vùng quanh SLO 300 ms:** có ranh giới **0.3s** và các ranh giới sát nhau như 0.25, 0.28, 0.3, 0.34, 0.36, 0.4 tùy latency profile.
3. **Vùng vượt SLO vừa phải:** 0.45, 0.6, 1.2 s để thấy đuôi p99.
4. **Vùng timeout/thất bại chậm:** 2.5, 5, 10 s nếu ứng dụng có timeout tương ứng và bạn thực sự cần phân biệt chúng.
5. **Bucket `+Inf`**: luôn giữ để tính tổng quan sát trong classic histogram.

### Hai phương án minh họa

| Mục tiêu | Bucket boundaries, đơn vị giây |
| --- | --- |
| **Coarse**: ít series | `0.1,0.2,0.3,0.45,1.2,+Inf` |
| **Fine**: thêm độ phân giải quanh 300–360 ms và tail | `0.1,0.2,0.28,0.3,0.34,0.36,0.45,0.7,1.2,2.5,5,+Inf` |

Đây là **ví dụ cho workload latency không âm với SLO 300ms**, không phải một chuẩn universal. Một RPC có p95 kỳ vọng 20 ms cần buckets gần 0.02 s; một batch job chạy vài phút cần ranh giới lớn hơn rất nhiều.

### Bucket đúng tại SLO giúp trả lời một câu hỏi chính xác

Nếu có bucket tại **0.3 s**, tỷ lệ requests **≤ 300 ms** trong 5 phút có thể tính:

```promql
sum by (service) (
  rate(http_request_duration_seconds_bucket{
    job="checkout",le="0.3"
  }[5m])
)
/
sum by (service) (
  rate(http_request_duration_seconds_count{
    job="checkout"
  }[5m])
)
```

Đây là tỷ lệ **ở một ranh giới bucket có thật**, nên không cần nội suy phần trăm nằm dưới ranh giới. Nếu không có bucket đúng ở 0,3, đừng thay bằng bucket 0,45 rồi ghi “tỷ lệ ≤ 300 ms” — đó là tỷ lệ ≤ 450 ms.

### Nếu SLO thay đổi

Khi policy đổi từ 300 ms sang 250 ms mà classic histogram không có bucket 0,25 s, bạn có thể tính **ước lượng** bằng `histogram_fraction` trên classic histogram nếu phiên bản hỗ trợ, nhưng độ chính xác vẫn phụ thuộc bucket boundaries và nội suy. Đổi query không làm xuất hiện thông tin đã không được instrument.

## 8. Đuôi phân phối và bucket `+Inf`: giới hạn cần chú ý nhất

Một classic histogram thưa có:

```text
le=1.2     cumulative 198
le=+Inf    cumulative 200
```

Hai quan sát cuối có thể đều là 3,2 s, hoặc 30 s, hoặc một số rất lớn. Với quantile cao rơi vào bucket `+Inf`, `histogram_quantile` trả **cận trên hữu hạn trước đó** — ở đây là **1,2 s**. Đây không phải giá trị max hoặc p99.9 thật.

### Tại sao p99.5 bị đánh giá thấp trong ví dụ này?

Với tổng 200 quan sát:

```text
p99   -> rank 198  -> tại ranh giới bucket le=1.2 trong ví dụ
p99.5 -> rank 199  -> nằm trong bucket +Inf
p99.9 -> rank 199.8 -> cũng nằm trong +Inf
```

Với bucket layout coarse, `histogram_quantile(0.995,...)` sẽ **trả 1,2 s** nếu các rates giữ đúng tỷ lệ như minh họa, mặc dù 2 quan sát chậm nhất thực ra có thể mất 3,2 s. Không có ranh giới 2,5 hay 5 s nên không thể phân biệt.

### Thêm bucket ở đuôi có ích gì?

Nếu bổ sung `le="2.5"` và `le="5"`:

```text
le=1.2  cumulative 198
le=2.5  cumulative 198
le=5    cumulative 200
le=+Inf cumulative 200
```

Khi ấy p99.5 nằm trong khoảng **(2,5,5] s** và được nội suy thành một giá trị trong khoảng, cho tín hiệu rõ hơn về slow tail. Nhưng vẫn chưa biết request thật sự là 3,2 hay 4,8 s. Muốn phân biệt chi tiết 3–4 s phải có buckets phù hợp hơn hoặc dữ liệu thô/trace.

### Không bỏ tail chỉ vì p95 và median đẹp

Một tỷ lệ rất nhỏ request mất 5–10 s có thể không làm p95 di chuyển nếu 95% nhanh còn lại áp đảo. Vì vậy dashboard latency có thể cần:

- p50/p95 để hiểu phần đa request.
- p99/p99.9 **khi đủ lượng request** và instrumentation có độ phân giải tail phù hợp.
- **Số và tốc độ** requests vượt các ngưỡng cố định như 1 s, 3 s.
- Timeout/error counts, dependency latency, queue length, thread saturation và traces/exemplars để điều tra nguyên nhân.

Tính quantile chỉ là một góc nhìn, không phải cách duy nhất để đánh giá tail latency.

## 9. Đo trực tiếp phần đuôi bằng tỷ lệ và tốc độ vượt ngưỡng

Khi quan tâm một ngưỡng cụ thể, ví dụ **bao nhiêu request mất hơn 1,2 giây**, có thể lấy tổng observations trừ số observations ≤ 1,2 giây. Nếu classic histogram có bucket ở `1.2`:

```promql
# Requests/second có latency >1.2s, theo service và route.
sum by (service, route) (
  rate(http_request_duration_seconds_count{job="checkout"}[5m])
)
-
sum by (service, route) (
  rate(http_request_duration_seconds_bucket{
    job="checkout",le="1.2"
  }[5m])
)
```

**Đơn vị** là requests/giây. Nó trả lời số lượng slow tail theo tốc độ; không cần p99 chính xác. Nếu muốn **tỷ lệ tail**:

```promql
(
  sum by (service, route) (
    rate(http_request_duration_seconds_count{job="checkout"}[5m])
  )
  -
  sum by (service, route) (
    rate(http_request_duration_seconds_bucket{
      job="checkout",le="1.2"
    }[5m])
  )
)
/
sum by (service, route) (
  rate(http_request_duration_seconds_count{job="checkout"}[5m])
)
```

Nếu lượng quan sát có bucket đúng và denominator dương, tỷ lệ này biểu diễn phần quan sát **>1,2 s**. Với ví dụ 200 observations gồm 2 observations >1,2 s, tỷ lệ là **1%**. Giá trị của mỗi request trong 1% ấy có thể rất cao; thống kê tần suất và thống kê mức độ nghiêm trọng là **hai đại lượng khác**.

### Vì sao đôi khi tỷ lệ vượt ngưỡng đáng tin hơn p99?

Nếu bucket đúng tại một ngưỡng latency SLO, bạn có thể tính một **tỷ lệ phân loại theo ranh giới đã quan sát trực tiếp**. `histogram_quantile` lại phải nội suy để tìm giá trị có thứ hạng φ, mà bucket càng rộng thì ước lượng giá trị càng mơ hồ.

Với SLO “≥ 95% request ≤ 300ms”, điều kiện kiểm tra tự nhiên là:

```promql
sum by (service) (
  rate(http_request_duration_seconds_bucket{
    job="checkout",le="0.3"
  }[5m])
)
/
sum by (service) (
  rate(http_request_duration_seconds_count{job="checkout"}[5m])
)
< 0.95
```

Biểu thức trên chỉ có ý nghĩa khi có đủ observations và SLO được áp dụng trên **toàn bộ loại request** đang chọn, ví dụ chỉ requests thành công hoặc toàn bộ requests theo chính sách. Nếu cần loại request lỗi/timeout, cả numerator và denominator phải áp dụng bộ lọc tương ứng và instrument phải thống nhất.

**Không dùng** `or vector(0)` như cách ép tỷ lệ SLO thành 0 khi metric vắng mặt. Một tỷ lệ không có dữ liệu phải được báo là **telemetry unavailable** và xử lý riêng với actual SLO violation.

### Rate cho Counter trước khi tính hiệu

Phải xử lý reset của từng bucket Counter trước:

```promql
rate(http_request_duration_seconds_bucket{le="+Inf"}[5m])
-
rate(http_request_duration_seconds_bucket{le="1.2"}[5m])
```

Biểu thức trên **không** trả kết quả nếu bạn dùng trực tiếp hai vectors với nhãn `le` khác nhau, vì matching mặc định đòi cùng bộ nhãn. Hãy **bỏ nhãn `le` bằng aggregation trên từng vế** như query phía trên, hoặc dùng matching modifier đúng có kiểm chứng. Đừng gán lỗi “không có tail” khi nguyên nhân là nhãn `le` khác nhau.

## 10. Khi quan sát ít: p99.9 có thể kém ổn định dù bucket rất dày

Bucket phù hợp giải quyết **độ phân giải trong khoảng giá trị**, nhưng không tạo thêm số lượng quan sát. Nếu trong cửa sổ 5 phút chỉ có 30 requests:

```text
N = 30
p99    -> rank 29.7
p99.9  -> rank 29.97
```

Cả p99 và p99.9 đều bị chi phối bởi vùng request chậm nhất. Chỉ cần một request 10 giây hoặc một lần timeout có thể làm kết quả biến động lớn giữa các cửa sổ. Tăng độ phân giải bucket không khắc phục được **sample uncertainty**.

### Sự khác nhau giữa hai loại sai số

| Nguồn bất định | Dấu hiệu | Cách xử lý |
| --- | --- | --- |
| **Bucketing error** | p95 ước tính gần cận trên dù actual values tập trung ở giữa bucket | Thêm bucket gần vùng quan tâm hoặc dùng native resolution phù hợp |
| **Low sample size** | p99 dao động vì trong cửa sổ chỉ có vài chục requests | Hiển thị count/rate; điều chỉnh cửa sổ nếu phù hợp SLO |
| **Non-stationary workload** | Latency đổi mạnh khi deployment/batch/traffic pattern thay đổi | Chia time window/nhóm workload, chú thích deploy; không gộp bừa |
| **Selection bias** | Chỉ instrument request thành công, bỏ timeout | Kiểm tra coverage, status/route selection, tracing |
| **Scrape loss/staleness** | Một số replicas DOWN/mất metric | Kiểm tra `up`, target inventory và metric presence |
| **Histogram layout mismatch** | Một số replicas đổi buckets sau rollout | So `le` per replica, tránh tổng hợp không đồng nhất |

### Đếm lượng quan sát làm nền cho phân vị

```promql
# Lượng request ước tính trong 5 phút, theo service và route.
sum by (service, route) (
  increase(http_request_duration_seconds_count{
    job="checkout"
  }[5m])
)
```

`increase` có thể trả **giá trị phân số** do cơ chế extrapolation, dù actual request count là số nguyên. Đừng mặc định đó là một phép đếm chính xác từng event; nó hữu ích để xác định **mức độ đáng tin của quantile trên cửa sổ**. Muốn số đếm tuyệt đối chuẩn theo hệ thống giao dịch cần nguồn có hợp đồng thống kê phù hợp.

### Một panel “p99” cần ít nhất ba thứ cạnh nhau

- **p99 latency estimate** với đơn vị milliseconds/seconds.
- **Request count** trong cửa sổ tính, để tránh diễn giải tail với quá ít mẫu.
- **Slow request rate hoặc fraction vượt ngưỡng** cùng các signals timeout/errors.

Nếu 5 phút không có request, histogram `rate(_count[5m])` có thể bằng 0, và `histogram_quantile` trả `NaN` do không có quan sát tăng trong cửa sổ; đây không có nghĩa p99 “bằng 0 ms”.

## 11. Bucket size, cardinality và chi phí TSDB

Với classic histogram, mỗi tổ hợp labels của một histogram phát khoảng:

\[
\text{số series/tổ hợp} = \text{số bucket boundaries (kể cả +Inf)} + 2
\]

Số `+2` là `_sum` và `_count`. Một metric có 12 bucket boundaries kể cả `+Inf` có khoảng **14 series** cho mỗi tổ hợp labels, chưa tính những series phụ do framework/registry tạo.

Ví dụ:

```text
30 application instances
× 8 route templates
× 4 HTTP methods
= 960 tổ hợp labels

Classic coarse: 6 buckets + sum + count = 8 series/tổ hợp
=> khoảng 960 × 8 = 7.680 series

Classic fine: 12 buckets + sum + count = 14 series/tổ hợp
=> khoảng 960 × 14 = 13.440 series
```

**Đây chỉ là phép tính minh họa**, không phải số liệu Prometheus đang chạy. Dữ liệu thực phụ thuộc bộ labels khác như `status`, `region`, `namespace` và số tổ hợp thực sự tồn tại. Nếu có 5 status values và mỗi tổ hợp đều xuất, số series có thể tăng gấp 5.

### Vì sao tăng buckets có chi phí thật?

1. **Exporter:** cần bộ đếm bucket và xử lý mỗi quan sát; memory/CPU tùy client library.
2. **Scrape:** response exposition tăng kích thước; sample ingestion tăng.
3. **TSDB:** nhiều series identifiers, index, chunks, WAL, compaction và retention.
4. **Query:** `rate` + `sum by(le)` phải xử lý nhiều series cho mỗi route/instance.
5. **Remote write/long-term storage:** số samples, bandwidth và index/cardinality đều có thể tăng.

### Cách giảm chi phí đúng chỗ

- **Ưu tiên ranh giới gần SLO và tail cần thiết**, đừng tạo 100 buckets đều nhau từ 0 đến 100 giây nếu SLO là 300 ms.
- Hạn chế dimensions: dùng **route templates** thay vì raw URL path chứa user/order IDs.
- Không gắn `request_id`, `session_id`, `trace_id`, `user_id` làm labels của histogram.
- Không ghép thêm các nhãn version/build động lên tất cả histogram series nếu không thực sự cần; ghi deploy information riêng khi có thể.
- Giữ một metric histogram rõ ràng mỗi loại quan sát; tránh phát hai families coarse/fine **trong production** chỉ để xem hai panel, trừ khi lợi ích/chi phí được đánh giá.
- Cân nhắc native histograms khi client library, Prometheus, storage và query stack đã hỗ trợ.

**Không giải quyết high cardinality bằng cách xóa `le="+Inf"` hoặc bỏ tùy tiện buckets trong `metric_relabel_configs`**: làm vậy có thể phá ý nghĩa histogram và đánh mất khả năng tính quantile/SLO theo schema đã định.

## 12. Classic histogram, native histogram và summary: chọn đúng mô hình

| Tiêu chí | Classic histogram | Native histogram | Summary |
| --- | --- | --- | --- |
| Dữ liệu xuất | `_bucket{le}`, `_sum`, `_count` | Một composite histogram sample chứa buckets/count/sum | `{quantile="φ"}` theo tùy chọn, `_sum`, `_count` |
| Ranh giới | Cố định tại instrumentation | Thường dynamic exponential schema, có thể custom/native histograms with custom buckets (NHCB) | Không có buckets |
| Độ chính xác quantile | Giới hạn theo **độ rộng bucket** chứa quantile | Phụ thuộc resolution/schema và nội suy | Phụ thuộc thuật toán streaming, sai số φ/thiết lập |
| Query p95 | `histogram_quantile(0.95, sum by(le,...)(rate(_bucket[5m])))` | `histogram_quantile(0.95, sum by(...)(rate(base_metric[5m])))` | Direct quantile series nếu exporter đã công bố |
| Gộp replicas | Có, **nếu bucket layouts tương thích** | Có với schema tương thích; thường reconcile resolutions | **Không thể gộp quantile trực tiếp một cách đúng thống kê** |
| SLO theo ngưỡng | Có bucket đúng ngưỡng → đo tỷ lệ trực tiếp | `histogram_fraction`; nếu không trùng boundary phải ước tính | Không có raw histogram, khó đổi ngưỡng sau |
| Chi phí | Mỗi bucket là một float series | Ít series hơn, nhưng composite samples có chi phí phụ thuộc populated buckets/resolution | Streaming quantile computation tại exporter |
| Thay đổi layout | Dễ gây gián đoạn/khó so sánh trên cùng metric | Có cơ chế reconcile/downscale tùy schema, có giới hạn | Cần sửa instrumentation nếu muốn φ mới |

**Không đồng nhất:** “native histogram” không có nghĩa tự động chính xác tuyệt đối hoặc chi phí luôn thấp. Độ phân giải quá cao, số bucket được populate lớn hoặc layout không tương thích vẫn làm tăng CPU/memory/ingestion cost. Khi quan sát cần tính tổng các replicas, bộ native histogram có thể phải giảm về **resolution chung thấp hơn**, khiến kết quả không sắc như individual histograms.

### Native histogram query đúng định dạng

Nếu exporter và Prometheus đã thực sự xuất/ingest **native histogram** mang tên `http_request_duration_seconds`:

```promql
histogram_quantile(
  0.95,
  sum by (service, route) (
    rate(http_request_duration_seconds{job="checkout"}[5m])
  )
)
```

Khác classic, **không có nhãn `le` phải giữ trong `by`**, vì buckets nằm **bên trong native histogram sample**. Hàm `rate` trên native histogram tính thay đổi của các thành phần histogram, không phải rate của một series `_bucket` riêng.

### Tỷ lệ request trong khoảng bằng native histogram

```promql
histogram_fraction(
  -Inf,
  0.3,
  sum by (service) (
    rate(http_request_duration_seconds{job="checkout"}[5m])
  )
)
```

Đây là **ước lượng** tỷ lệ ≤ 0,3 giây. Nếu ngưỡng 0,3 không trùng boundary của native histogram, hàm phải nội suy, nên vẫn có sai số theo resolution. Cách tính trực tiếp từ **classic bucket `le="0.3"`** không đòi nội suy ngưỡng đó nếu bucket tồn tại.

### Native histogram interpolation

Đối với **native exponential schema**, `histogram_quantile` dùng **exponential interpolation** cho các buckets khác zero, không phải giả định tuyến tính như classic buckets. Trong **zero bucket** và **native histogram với custom boundaries**, nó dùng linear interpolation. Đây là một khác biệt quan trọng khi so estimate từ classic coarse với native histogram trên cùng workload.

Các phiên bản Prometheus và exporters có thể có khả năng native histogram khác nhau. Không viết truy vấn native vào một hệ thống chỉ phát `_bucket` rồi kết luận “ứng dụng không có latency”; phải xác minh raw exposition/Prometheus metric type.

## 13. Summary quantiles: chính xác cục bộ hơn chưa chắc đúng toàn hệ thống

Một client library có thể phát **summary**:

```text
# TYPE rpc_duration_seconds summary
rpc_duration_seconds{instance="a",quantile="0.95"} 0.22
rpc_duration_seconds{instance="b",quantile="0.95"} 0.80
rpc_duration_seconds_sum{instance="a"} 1234.5
rpc_duration_seconds_count{instance="a"} 5000
```

Các `quantile` series (khi được cấu hình) được tính **ở exporter**, thường trên một cửa sổ trượt và theo thuật toán streaming. `_sum` và `_count` là Counters tích lũy dùng để tính mean nếu duration không âm.

### Tại sao không lấy `avg(p95_instance)`?

Nếu instance A xử lý 9.000 req/s, p95=220ms; instance B xử lý 5 req/s, p95=800ms, lấy trung bình cho 510ms là sai vai trò của lượng requests. Nhưng ngay cả **trung bình có trọng số** của p95 theo throughput cũng **không** cho p95 gộp chính xác, vì p95 phụ thuộc toàn bộ phân phối của các observations, không chỉ hai điểm quantile.

```promql
# SAI cho p95 toàn service:
avg by (service) (
  rpc_duration_seconds{quantile="0.95"}
)
```

Không thể tái dựng p95 tổng từ các giá trị p95 riêng lẻ nếu không có dữ liệu phân phối đầy đủ.

### Summary vẫn có trường hợp dùng được

- Khi có **một instance hoặc một thực thể không cần aggregation** và cần quantile cục bộ theo cửa sổ đã chọn trước.
- Khi streaming library có sai số φ được kiểm soát và phù hợp với workload.
- Khi chi phí series classic histogram quá lớn so với nhu cầu và bạn **không** cần thay φ/window linh hoạt trong PromQL.

Trong một hệ thống autoscaling nhiều replicas, cần p95 tổng theo service/route và SLO có thể đổi, **histogram thường thích hợp hơn** summary quantiles. Summary `_sum`/`_count` vẫn có thể cộng để tính **mean**, miễn metric semantics và window đúng; mean **không** thay p95/p99.

## 14. Kiểm tra dữ liệu histogram trước khi tin quantile

### Bucket counts phải không giảm theo `le`

Vì classic buckets là cumulative, với cùng metric labels và thời điểm (hoặc cùng khoảng rate):

\[
B(\text{le}=0.1)\le B(0.2)\le B(0.3)\le\ldots\le B(+Inf).
\]

Nếu `_bucket{le="0.3"}` thấp hơn `_bucket{le="0.2"}` cùng nhóm nhãn và cùng scope, có vấn đề: exporter xuất sai histogram, join nhãn sai, relabel/drop buckets, scrape/remote-write mất thành phần hoặc lỗi floating point sau aggregation.

Prometheus `histogram_quantile` có biện pháp sửa những sai khác cực nhỏ do floating point, và có thể buộc monotonic nếu vẫn vi phạm, gắn annotation kiểu **`input to histogram_quantile needed to be fixed for monotonicity`**. Đây là **tín hiệu cần điều tra**, không phải chứng minh đầu vào đã được sửa tận gốc.

### Kiểm tra count khớp với `+Inf`

```promql
sum by (service, route) (
  rate(http_request_duration_seconds_bucket{
    job="checkout",le="+Inf"
  }[5m])
)
```

```promql
sum by (service, route) (
  rate(http_request_duration_seconds_count{
    job="checkout"
  }[5m])
)
```

Hai kết quả phải gần nhau khi cùng nguồn và layout. Nếu lệch đáng kể, kiểm tra **nhãn sau ingest** và đường ingest. Đừng “chữa” bằng cách drop `+Inf`.

### Kiểm tra sự hiện diện các bucket ranh giới quan trọng

```promql
count by (service, route, le) (
  http_request_duration_seconds_bucket{job="checkout"}
)
```

Nó cho thấy mỗi tổ hợp label bucket được bao nhiêu series. Nhưng số lượng bucket khác nhau giữa replicas cần được kiểm tra **theo instance**, không chỉ aggregate service vì một số replicas có thể thiếu bucket/đổi layout:

```promql
count by (service, route, instance) (
  http_request_duration_seconds_bucket{job="checkout"}
)
```

Số này bao gồm các buckets của từng instance; với một histogram cùng labels, nó giúp phát hiện layout count khác nhau. **Nó không chứng minh boundaries giống nhau** nếu hai layouts tình cờ có cùng số buckets. Khi rollout, so tập giá trị `le` cụ thể.

### Rate trước sum, không sum trước rate

```promql
# ĐÚNG: xử lý reset theo từng bucket series rồi tổng hợp.
sum by (service, route, le) (
  rate(http_request_duration_seconds_bucket{job="checkout"}[5m])
)
```

Không gom raw Counters của nhiều instances trước rồi mới tính rate bằng một biểu thức sai kiểu/cấu trúc. Reset độc lập ở từng instance có thể làm aggregate Counter giảm khó lý giải; cần rate đúng ở cấp series.

## 15. Histogram và thiết kế nhãn: không trộn những phân phối khác ý nghĩa

Một histogram chỉ có ý nghĩa nếu các quan sát trong cùng nhóm **có cùng loại đại lượng**:

- `http_request_duration_seconds`: thời lượng request HTTP, **seconds**.
- `db_query_duration_seconds`: thời gian query DB, **seconds**, không tự gộp vào HTTP duration dù cùng đơn vị.
- `grpc_server_handling_seconds`: duration của RPC, với những semantics và status riêng.
- `jvm_gc_pause_seconds`: GC pause, **seconds**, không được cộng vào request duration.

Khi aggregate `sum by(service,le)`, bạn có thể đã gộp GET/POST, các routes latency khác biệt hoặc requests thành công/thất bại. Điều đó đúng nếu câu hỏi là “p95 tất cả HTTP requests của service”; nhưng sai nếu SLO chỉ áp dụng **route checkout thành công**.

### Cách chọn labels cho distribution queries

| Nhãn | Giữ khi | Cần chú ý |
| --- | --- | --- |
| `service` | Dashboard/alerts theo service | Có thể trùng tên giữa clusters |
| `cluster`/`env` | Tách production/staging/region | Không trộn phạm vi nếu SLO khác nhau |
| `route` | Có SLO riêng cho endpoints | Dùng **route template**, không raw path |
| `method` | Phân phối khác nhau theo HTTP method | Có thể làm ít samples mỗi nhóm |
| `status`/`code` | Phân tích success/error/timeout | Tử số SLO phải nhất quán với denominator |
| `instance` | Chẩn đoán replica riêng | Không giữ nếu muốn p95 **toàn service** |
| `le` | Bắt buộc khi tính classic histogram quantile sau aggregation | Không phải nhãn phân nhóm nghiệp vụ |

**Mức phân rã càng chi tiết, số observations trong mỗi nhóm càng nhỏ.** Tách 30 instances × 8 routes × 4 methods có thể tạo các nhóm chỉ vài request trong 5 phút; p99 riêng ở nhóm hiếm rất kém ổn định. Chọn granularity theo câu hỏi và volume, không chỉ vì dashboard hỗ trợ thêm biến lọc.

## 16. Lab: cùng một phân phối, hai cách chọn bucket boundaries

Lab dùng một **Python exporter** và Prometheus chạy qua **Docker Compose**. Exporter mô phỏng:

- **Hai replica logic** với nhãn `replica="a"` và `replica="b"`. Đây là hai nhóm quan sát trong **một exporter duy nhất**, không phải hai Pod/container thực. Cấu hình được cố ý đơn giản để người học kiểm tra aggregation.
- Hai histogram families **khác tên** nhưng được sinh từ **cùng một tập quan sát mô phỏng**:
  - `lab_request_duration_seconds` có bucket layout **coarse**.
  - `lab_request_duration_fine_seconds` có bucket layout **fine**.
- Các durations rời rạc `0.08, 0.18, 0.24, 0.29, 0.35, 0.90, 3.20` giây. Nhờ biết số lượng tại mỗi duration, ta có thể tính quantile thực tế của **phân phối mô phỏng** rồi so với `histogram_quantile`.

Đây là thí nghiệm về **sai số do buckets**, không phải workload benchmark. Trong production, không nên phát hai histogram families giống dữ liệu chỉ để chọn giữa coarse/fine mà chưa tính thêm chi phí TSDB.

### 16.1. Phân phối cho mỗi giây mô phỏng

| Duration | Replica a | Replica b | Tổng requests/s |
| ---: | ---: | ---: | ---: |
| 0,08 s | 30 | 20 | 50 |
| 0,18 s | 20 | 25 | 45 |
| 0,24 s | 24 | 20 | 44 |
| 0,29 s | 16 | 20 | 36 |
| 0,35 s | 6 | 10 | 16 |
| 0,90 s | 3 | 4 | 7 |
| 3,20 s | 1 | 1 | 2 |
| **Tổng** | **100** | **100** | **200** |

Từ đây:

```text
<= 0.1s  :  50/200 = 25%
<= 0.2s  :  95/200 = 47.5%
<= 0.3s  : 175/200 = 87.5%
<= 0.45s : 191/200 = 95.5%
<= 1.2s  : 198/200 = 99%
>  1.2s  :   2/200 = 1%
```

Thứ hạng thứ 190 (p95 theo cách đếm nearest-rank trên 200 quan sát) thuộc nhóm **350 ms**; thứ hạng thứ 199 (p99.5) thuộc nhóm **3,2 s**.

**Chú ý:** trong các phân phối rời rạc, cách định nghĩa quantile empirical giữa các thứ hạng có thể khác giữa các thư viện; ở đây dùng phương pháp nearest-rank để có một mốc so sánh dễ hiểu. Prometheus histogram quantile tính bằng **nội suy theo buckets**, nên kết quả không bắt buộc bằng nearest-rank.

### 16.2. Cây thư mục

Trên shell Linux/macOS có Docker Compose:

```bash
mkdir -p prometheus-distribution-lab/config
mkdir -p prometheus-distribution-lab/exporter
cd prometheus-distribution-lab
```

Sau khi tạo file:

```text
prometheus-distribution-lab/
├── compose.yaml
├── config/
│   └── prometheus.yml
└── exporter/
    └── exporter.py
```

Trên Windows/PowerShell tạo cấu trúc tương ứng; các lệnh shell sau dùng cú pháp POSIX. Không chạy thí nghiệm có endpoint điều khiển hoặc exporter thử nghiệm trên mạng production.

### 16.3. Python exporter: cumulative counters với hai bucket layouts

Tạo `exporter/exporter.py`:

```python
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from math import inf, isinf
from time import monotonic

STARTED = monotonic()

# (duration in seconds, observations per second)
OBSERVATIONS = {
    "a": [
        (0.08, 30), (0.18, 20), (0.24, 24),
        (0.29, 16), (0.35, 6), (0.90, 3), (3.20, 1),
    ],
    "b": [
        (0.08, 20), (0.18, 25), (0.24, 20),
        (0.29, 20), (0.35, 10), (0.90, 4), (3.20, 1),
    ],
}

COARSE = [0.1, 0.2, 0.3, 0.45, 1.2, inf]
FINE = [
    0.1, 0.2, 0.28, 0.3, 0.34, 0.36,
    0.45, 0.7, 1.2, 2.5, 5.0, inf,
]


def render_histogram(name, boundaries, elapsed):
    lines = [
        f"# HELP {name} Simulated checkout HTTP latency in seconds.",
        f"# TYPE {name} histogram",
    ]
    for replica, observations in OBSERVATIONS.items():
        labels = f'service="checkout",route="/checkout",replica="{replica}"'
        total_count = elapsed * sum(weight for _, weight in observations)
        total_sum = elapsed * sum(
            duration * weight for duration, weight in observations
        )

        for upper in boundaries:
            bucket_count = elapsed * sum(
                weight for duration, weight in observations
                if duration <= upper
            )
            le = "+Inf" if isinf(upper) else f"{upper:g}"
            lines.append(
                f'{name}_bucket{{{labels},le="{le}"}} {bucket_count}'
            )

        lines.append(f"{name}_sum{{{labels}}} {total_sum:.6f}")
        lines.append(f"{name}_count{{{labels}}} {total_count}")
    return lines


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path != "/metrics":
            self.send_error(404, "Unknown endpoint")
            return

        # Số giây đã trôi qua; tất cả counters luôn tăng giữa scrapes,
        # trừ khi exporter process bị restart.
        elapsed = max(0, int(monotonic() - STARTED))
        lines = []
        lines.extend(render_histogram(
            "lab_request_duration_seconds", COARSE, elapsed
        ))
        lines.extend(render_histogram(
            "lab_request_duration_fine_seconds", FINE, elapsed
        ))

        data = ("\n".join(lines) + "\n").encode("utf-8")
        self.send_response(200)
        self.send_header(
            "Content-Type",
            "text/plain; version=0.0.4; charset=utf-8"
        )
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
```

Code chỉ dùng Python standard library. `elapsed` làm các counters tăng theo thời gian đã trôi, giúp `rate` có dữ liệu sau khi Prometheus scrape ít nhất hai mẫu. Nếu exporter restart, counters reset về đầu; `rate` được thiết kế để xử lý Counter reset, nhưng cửa sổ ngay sau restart có thể chưa đủ mẫu.

**Không dùng exporter này làm histogram trong production**: nó là mô phỏng có tốc độ sự kiện cố định, không đo requests thực, chưa có health checks, TLS, authentication hoặc quản lý vòng đời chuẩn. Thời gian latency là **giá trị data**, không phải timestamp từng event trong exposition.

### 16.4. Prometheus scrape configuration

Tạo `config/prometheus.yml`:

```yaml
global:
  scrape_interval: 10s
  evaluation_interval: 10s

scrape_configs:
  - job_name: prometheus
    static_configs:
      - targets: ["prometheus:9090"]

  - job_name: dist-lab
    metrics_path: /metrics
    scrape_interval: 10s
    static_configs:
      - targets: ["demo-exporter:8000"]
        labels:
          env: lab
```

Nhãn `env` được thêm ở target level; `route`/`replica`/`service` xuất từ exporter. Các phép query của lab lọc `job="dist-lab"` để không lẫn với metrics của Prometheus tự scrape.

### 16.5. Docker Compose

Tạo `compose.yaml`:

```yaml
services:
  demo-exporter:
    image: python:3.12-alpine
    restart: unless-stopped
    command: ["python", "/app/exporter.py"]
    volumes:
      - ./exporter/exporter.py:/app/exporter.py:ro

  prometheus:
    image: prom/prometheus:v3.5.0
    restart: unless-stopped
    ports:
      - "127.0.0.1:9090:9090"
    volumes:
      - ./config/prometheus.yml:/etc/prometheus/prometheus.yml:ro
      - prometheus-data:/prometheus
    command:
      - --config.file=/etc/prometheus/prometheus.yml
      - --storage.tsdb.path=/prometheus
      - --web.listen-address=0.0.0.0:9090
    depends_on:
      - demo-exporter

volumes:
  prometheus-data:
```

Các image tags là **minh họa cố định để tái lập lab**, không phải tuyên bố phiên bản mới nhất. Trước production cần xác minh registry, bảo mật, releases và pin digest nếu cần. Prometheus publish trên loopback host; exporter chỉ lắng nghe trong Compose network, không mở public endpoint.

`depends_on` không kiểm tra exporter đã ready; một lần scrape đầu có thể DOWN. Kiểm tra bằng `up`, Targets page và container logs, không vội sửa `histogram_quantile`.

### 16.6. Khởi động và kiểm tra

Từ thư mục lab:

```bash
docker compose config
docker compose run --rm --no-deps \
  --entrypoint=promtool prometheus \
  check config /etc/prometheus/prometheus.yml
docker compose up -d
docker compose ps
docker compose logs --tail=80 prometheus
```

Mở `http://127.0.0.1:9090`, mục **Status → Targets**, xác minh `dist-lab` đạt UP. Chạy:

```promql
up{job="dist-lab"}
```

```promql
lab_request_duration_seconds_bucket{job="dist-lab",le="+Inf"}
```

```promql
lab_request_duration_fine_seconds_bucket{job="dist-lab",le="+Inf"}
```

Kỳ vọng hai series `replica="a"`/`"b"` cho từng family, hai series `_count` và các buckets đầy đủ. Raw `_bucket` tăng tích lũy; đợi ít nhất hai successful scrapes trong cửa sổ `[2m]` rồi thực hiện các truy vấn rate.

## 17. Thí nghiệm 1: tính p95 với coarse buckets

Trước khi gọi hàm quantile, xem chính bucket rates đã aggregate:

```promql
sum by (le) (
  rate(lab_request_duration_seconds_bucket{
    job="dist-lab",
    route="/checkout"
  }[2m])
)
```

Khi exporter chạy ổn định, các buckets xấp xỉ:

| `le` | Bucket rate, observations/s |
| --- | ---: |
| 0,1 | 50 |
| 0,2 | 95 |
| 0,3 | 175 |
| 0,45 | 191 |
| 1,2 | 198 |
| +Inf | 200 |

Truy vấn p95 cho **cả hai simulated replicas**:

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(lab_request_duration_seconds_bucket{
      job="dist-lab",route="/checkout"
    }[2m])
  )
)
```

**Kỳ vọng gần 0,440625 giây (440,625 ms)** theo công thức nội suy ở mục 5. Mốc p95 nearest-rank từ các observations biết trước là **0,35 giây (350 ms)**. Chênh lệch khoảng **90,625 ms** thể hiện việc cùng một bucket `(0.3,0.45]` chưa mô tả được vị trí các quan sát bên trong.

Lý do nên dùng `rate` trước `sum`: hai simulated replicas thực ra là hai series có cùng tốc độ, nhưng chúng có thể reset độc lập trong hệ thống thật. `rate` xử lý reset riêng trước khi gộp.

### Nếu muốn p95 per replica

```promql
histogram_quantile(
  0.95,
  sum by (replica, le) (
    rate(lab_request_duration_seconds_bucket{job="dist-lab"}[2m])
  )
)
```

Bạn nhận hai estimates per replica; **không lấy trung bình hai estimates này làm p95 toàn workload**. Truy vấn p95 toàn workload phải cộng buckets trước theo `le`.

## 18. Thí nghiệm 2: thêm buckets gần p95 làm giảm khoảng bất định

Chạy:

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(lab_request_duration_fine_seconds_bucket{
      job="dist-lab",route="/checkout"
    }[2m])
  )
)
```

Với fine layout:

```text
le=0.30 -> 175 observations/s
le=0.34 -> 175 observations/s
le=0.36 -> 191 observations/s

Rank p95 = 190, trong khoảng (0.34,0.36]
Estimate = 0.34 + (190 - 175)/(191 - 175) * 0.02
         = 0.35875 seconds
         = 358.75 ms
```

**Kỳ vọng gần 358,75 ms**, sát giá trị mô phỏng 350 ms hơn nhiều so với coarse 440,625 ms. Độ rộng khoảng chứa quantile giảm từ **150 ms** xuống **20 ms**.

Điểm chính không phải “fine histogram biết p95 chính xác tuyệt đối”. Nó vẫn nội suy như thể 16 observations trong bucket phân bố đều. Nhưng **miền giá trị có thể của quantile đã hẹp hơn**, giúp quyết định gần SLO đáng tin hơn.

### Có nên đặt bucket mỗi 1 ms?

Không mặc định. Với hàng trăm replicas, nhiều routes và status labels, hàng trăm buckets có thể gây bùng nổ series. Chọn **một số ranh giới dày quanh SLO** và cân nhắc native histogram nếu độ phân giải cao trên dải rộng là yêu cầu thật sự.

## 19. Thí nghiệm 3: p99.5 và nguy cơ che giấu tail trong `+Inf`

Với coarse histogram:

```promql
histogram_quantile(
  0.995,
  sum by (le) (
    rate(lab_request_duration_seconds_bucket{job="dist-lab"}[2m])
  )
)
```

Tổng phân phối có 200 observations/s; rank p99.5 = **199**, trong bucket `+Inf` của coarse layout vì bucket hữu hạn lớn nhất `1.2` chỉ có 198 observations/s.

**Kỳ vọng gần 1,2 s**: hàm trả upper bound của bucket hữu hạn trước `+Inf`. Nhưng dữ liệu mô phỏng biết rằng hai observations chậm nhất là **3,2 s**, nên kết quả 1,2 s không đại diện độ trễ đuôi thực.

Với fine histogram:

```promql
histogram_quantile(
  0.995,
  sum by (le) (
    rate(lab_request_duration_fine_seconds_bucket{job="dist-lab"}[2m])
  )
)
```

Ở fine layout:

```text
le=1.2 -> 198 observations/s
le=2.5 -> 198 observations/s
le=5   -> 200 observations/s
le=+Inf-> 200 observations/s

Rank p99.5 = 199 trong khoảng (2.5,5]
Estimate = 2.5 + (199 - 198)/(200 - 198) * (5 - 2.5)
         = 3.75 seconds
```

**Kỳ vọng gần 3,75 s**, vẫn khác giá trị mô phỏng 3,2 s vì bucket tail dài **2,5 s**. Nhưng ít nhất estimate và khoảng bất định cho thấy request thuộc vùng **2,5–5 s**, không che tail ở 1,2 s.

**Đây là minh họa điển hình** vì sao chỉ nhìn p99/p99.5 trên một classic histogram có upper finite bucket quá thấp có thể khiến người trực bỏ lỡ một nhóm latency cực chậm.

## 20. Thí nghiệm 4: SLO pass rate và tail rate không cần quantile

Với classic histogram, bucket tại 300 ms trả trực tiếp tỷ lệ requests ≤300 ms.

```promql
sum by (service, route) (
  rate(lab_request_duration_seconds_bucket{
    job="dist-lab",le="0.3"
  }[2m])
)
/
sum by (service, route) (
  rate(lab_request_duration_seconds_count{
    job="dist-lab"
  }[2m])
)
```

**Kỳ vọng gần `175/200 = 0,875`, tức 87,5%**. Nếu SLO yêu cầu ít nhất 95% requests ≤300ms, dữ liệu mô phỏng **không đạt** theo định nghĩa này. Kết luận không phụ thuộc vào việc p95 coarse trả 440ms và fine trả 359ms.

### Tỷ lệ requests chậm hơn 1,2 giây

```promql
(
  sum by (service, route) (
    rate(lab_request_duration_seconds_count{
      job="dist-lab"
    }[2m])
  )
  -
  sum by (service, route) (
    rate(lab_request_duration_seconds_bucket{
      job="dist-lab",le="1.2"
    }[2m])
  )
)
/
sum by (service, route) (
  rate(lab_request_duration_seconds_count{job="dist-lab"}[2m])
)
```

**Kỳ vọng gần 0,01 (1%)**, vì 2 trong 200 observations nằm trên 1,2 s. Dùng biểu thức này để đo **tỷ lệ tail** trong SLO/alert có ranh giới rõ, đồng thời xem p99.5 nếu cần ước tính **mức độ nặng** của tail.

### Số requests có latency trên 1,2 s trong 2 phút

```promql
sum by (service, route) (
  increase(lab_request_duration_seconds_count{job="dist-lab"}[2m])
)
-
sum by (service, route) (
  increase(lab_request_duration_seconds_bucket{
    job="dist-lab",le="1.2"
  }[2m])
)
```

Với mô phỏng 2 events/giây vượt 1,2 s, ước tính gần **240 requests trong 2 phút** nếu hệ thống đã chạy đủ cửa sổ và không có gap. `increase` có thể ngoại suy/không đúng số nguyên tuyệt đối; nên chú thích rõ kết quả ước lượng.

## 21. Thí nghiệm 5: quan sát chi phí và trạng thái thiếu dữ liệu

### So số series classic coarse và fine

```promql
count(lab_request_duration_seconds_bucket{job="dist-lab"})
```

```promql
count(lab_request_duration_fine_seconds_bucket{job="dist-lab"})
```

Với hai simulated replicas:

- Coarse: **6 buckets × 2 replicas = 12 bucket series**.
- Fine: **12 buckets × 2 replicas = 24 bucket series**.

Chưa tính `_sum` và `_count`: mỗi family thêm **2 × 2 = 4 series**, tức coarse tổng 16 series và fine tổng 28 series, chưa kể metrics nội bộ khác của exporter/Prometheus.

### Xem histogram liệu có hoạt động mà không đoán từ p95

```promql
up{job="dist-lab"}
```

```promql
rate(lab_request_duration_seconds_count{job="dist-lab"}[2m])
```

```promql
count by (replica) (
  lab_request_duration_seconds_bucket{job="dist-lab"}
)
```

Nếu `up=0` hoặc target bị gỡ, `histogram_quantile` có thể không có output khi series stale, hoặc query range còn tính từ mẫu lịch sử tùy cửa sổ. Đừng biến No data thành 0ms bằng `or vector(0)`. Nếu `up=1` nhưng histogram family mất, kiểm tra raw exporter response và metric relabeling.

### Gỡ lab

```bash
docker compose down
```

Named volume `prometheus-data` thường vẫn được giữ sau `docker compose down`. Tránh thêm `--volumes` nếu muốn bảo tồn dữ liệu thực hành; không bao giờ xóa WAL/TSDB production chỉ để “khắc phục” một quantile bị sai.

## 22. Recording rules và alerting rules: giữ thống kê histogram có ý nghĩa

### 22.1. Recording rule cho bucket rates

Một dashboard nhiều panels cùng tính `sum(rate(..._bucket))` trên hàng nghìn series có thể tạo tải query đáng kể. Với metric và bộ labels ổn định, có thể đưa phép gộp vào recording rule.

Ví dụ tạo `rules/distribution.rules.yml` trong **thư mục lab**:

```yaml
groups:
  - name: demo-distribution-recording
    interval: 30s
    rules:
      - record: service_route:lab_request_duration_seconds_bucket:rate2m
        expr: |
          sum by (service, route, le) (
            rate(lab_request_duration_seconds_bucket{
              job="dist-lab"
            }[2m])
          )

      - record: service_route:lab_request_duration_seconds_count:rate2m
        expr: |
          sum by (service, route) (
            rate(lab_request_duration_seconds_count{
              job="dist-lab"
            }[2m])
          )
```

Sau khi rule đã được nạp và có samples:

```promql
histogram_quantile(
  0.95,
  service_route:lab_request_duration_seconds_bucket:rate2m
)
```

Kết quả là p95 dựa trên **bucket rates đã lưu**. `le` vẫn còn, còn `replica` được aggregate vì câu hỏi là p95 của toàn route checkout. Nếu cần theo `cluster` hoặc `env` thì recording rule phải giữ những nhãn này ngay từ đầu; một khi đã bị `sum by(...)` loại, downstream PromQL không thể khôi phục chúng.

**Lưu ý về đơn vị và cửa sổ:** `rate2m` có đơn vị observations/giây, không phải count thô; tên recording rule nên thể hiện rõ khoảng thời gian. Một rule lấy p95 từ metric đã aggregate như trên có độ chính xác bucket **không vượt** chất lượng đầu vào, dù dashboard nhìn đẹp hơn.

### 22.2. Alert SLO 95% ≤300 ms và điều kiện đủ volume

Với dữ liệu mô phỏng, alert được viết theo **tỷ lệ ở ngưỡng SLO**, không cần dự đoán từ p95:

```yaml
groups:
  - name: demo-distribution-slo
    interval: 30s
    rules:
      - alert: DemoCheckoutSloLatencyMiss
        expr: |
          (
            (
              sum by (service, route) (
                rate(lab_request_duration_seconds_bucket{
                  job="dist-lab",le="0.3"
                }[5m])
              )
              /
              sum by (service, route) (
                rate(lab_request_duration_seconds_count{
                  job="dist-lab"
                }[5m])
              )
            ) < 0.95
          )
          and on (service, route)
          (
            sum by (service, route) (
              increase(lab_request_duration_seconds_count{
                job="dist-lab"
              }[5m])
            ) > 200
          )
        for: 3m
        labels:
          severity: warning
        annotations:
          summary: "Tỷ lệ requests <=300ms thấp hơn 95% trong lab"
          description: "Kiểm tra bucket le=0.3, count và request volume."
```

Ngưỡng **200 observations/5 phút** và `for: 3m` chỉ là **điều kiện lab**, không phải một thống kê confidence guarantee hay SLO production. Cửa sổ, volume threshold và thời gian duy trì phải phù hợp traffic thật, đặc biệt nếu SLO là error budget trong 30 ngày thay vì từng cửa sổ 5 phút.

Biểu thức dùng phép so sánh **lọc** `< 0.95` chứ không dùng `< bool 0.95`, vì với Prometheus alerting rules, một phần tử vector có giá trị 0 vẫn là phần tử có thể kích hoạt alert nếu dùng trực tiếp.

### 22.3. Alert cho tail >1,2 giây

Nếu muốn giám sát tỷ lệ vượt một mốc tail:

```yaml
groups:
  - name: demo-distribution-tail
    interval: 30s
    rules:
      - alert: DemoCheckoutSlowTailFraction
        expr: |
          (
            (
              sum by (service, route) (
                rate(lab_request_duration_seconds_count{
                  job="dist-lab"
                }[5m])
              )
              -
              sum by (service, route) (
                rate(lab_request_duration_seconds_bucket{
                  job="dist-lab",le="1.2"
                }[5m])
              )
            )
            /
            sum by (service, route) (
              rate(lab_request_duration_seconds_count{
                job="dist-lab"
              }[5m])
            )
          ) > 0.005
        for: 3m
        labels:
          severity: info
        annotations:
          summary: "Tỷ lệ request >1.2s vượt ngưỡng 0.5% trong lab"
```

Với lab có 1% request >1,2 s, rule có thể firing sau khi đủ mẫu và đủ `for`. Nhưng **ngưỡng 0,5% chỉ minh họa**; doanh nghiệp cần chọn theo SLO/timeout budget, workload mix và mức ảnh hưởng người dùng.

### 22.4. Alert mất exporter hoặc histogram family

Một p95 không xuất hiện có thể do **thiếu metric**, không có observations, thiếu bucket, hoặc target mất. Cần tách:

```yaml
groups:
  - name: demo-distribution-telemetry
    interval: 30s
    rules:
      - alert: DemoDistributionExporterDown
        expr: up{job="dist-lab"} == 0
        for: 2m
        labels:
          severity: warning
        annotations:
          summary: "Exporter histogram đang được scrape nhưng DOWN"

      - alert: DemoHistogramMissingWhileUp
        expr: |
          (up{job="dist-lab"} == 1)
          unless on (job, instance)
          lab_request_duration_seconds_bucket{
            job="dist-lab",le="+Inf"
          }
        for: 2m
        labels:
          severity: warning
        annotations:
          summary: "Exporter UP nhưng không có classic histogram +Inf bucket"
```

**Giới hạn của rule thứ hai:** nó chỉ hỏi có **ít nhất một `+Inf` bucket** cho mỗi target; không xác nhận mỗi `service/route/replica` có đầy đủ buckets hay đúng layout. Nếu job có nhiều target types hoặc instrument chỉ khi xảy ra request đầu tiên, cần điều chỉnh contract. Nếu target bị xóa khỏi discovery và không còn `up`, hai alerts trên **không** tự phát hiện mất target kỳ vọng; phải so với inventory.

### 22.5. Cấu hình rule_files và kiểm tra cú pháp

Khi muốn chạy rules thật trong **thư mục lab**, tạo thư mục `rules`, lưu các groups ở trên thành những file YAML hợp lệ, thêm vào **cấp gốc** của `config/prometheus.yml`:

```yaml
rule_files:
  - /etc/prometheus/rules/*.yml
```

Và bổ sung vào danh sách `volumes` **đang có** của service prometheus trong `compose.yaml`:

```yaml
      - ./rules:/etc/prometheus/rules:ro
```

Đoạn thứ hai là **fragment** của service; không đặt một khóa `volumes` mới trùng trong cùng service. Kiểm tra trong container với đúng mounts:

```bash
docker compose config
docker compose run --rm --no-deps \
  --entrypoint=promtool prometheus \
  check config /etc/prometheus/prometheus.yml
docker compose run --rm --no-deps \
  --entrypoint=promtool prometheus \
  check rules /etc/prometheus/rules/distribution.rules.yml
```

Muốn kiểm tra những files alerts đã tạo, chạy `promtool check rules` trên từng file thích hợp. Khi thêm volume mount mới cần tạo lại service Prometheus trong lab; khi thay rule file trên hệ thống đã chạy cần **reload/restart theo quy trình được phép**. `promtool check rules` PASS **không** chứng minh ngưỡng SLO, quantile math hay labels đúng; cần kiểm tra PromQL trên dữ liệu thật và kiểm thử tình huống không đủ mẫu.

## 23. Grafana: hiển thị sai số và tail mà không tạo cảm giác chính xác giả

Đối với một service có HTTP SLO 300ms, dashboard có thể có:

| Panel | PromQL / nguồn | Đơn vị và chú thích |
| --- | --- | --- |
| Requests/sec | `sum by(service,route)(rate(http_request_duration_seconds_count[5m]))` | requests/s; cho biết volume |
| Requests trong 5 phút | `sum by(service,route)(increase(http_request_duration_seconds_count[5m]))` | estimate count, có extrapolation |
| p50/p95/p99 | `histogram_quantile(φ,sum by(service,route,le)(rate(..._bucket[5m])))` | seconds/ms, **ước lượng từ buckets** |
| Good-request ratio ≤300ms | `rate(_bucket{le="0.3"})/rate(_count)` sau aggregate matching labels | fraction/%; ngưỡng có bucket trực tiếp |
| Tail rate >1.2s | `rate(_count) − rate(_bucket{le="1.2"})` sau aggregate | requests/s |
| Tail fraction >1.2s | `(total_rate − bucket_rate)/total_rate` | fraction/% |
| Bucket rates | `sum by(le)(rate(..._bucket[5m]))` | cumulative observations/s |
| Scrape/telemetry | `up`, metric presence và expected inventory | 0/1/No data là trạng thái khác nhau |

Trong bảng trên, các biểu thức có `...` hoặc ký hiệu `_bucket` viết **rút gọn** để mô tả logic. Khi copy vào Prometheus, phải dùng **tên metric, selectors và bộ nhãn đầy đủ** như những ví dụ hoàn chỉnh trước đó.

### Mốc cảnh báo rõ ràng hơn một con số p99 duy nhất

Một panel có thể vẽ **đường SLO 300ms** trên p95 latency; nhưng khi p95 gần mốc do bucket rộng, người trực cần xem thêm tỷ lệ requests ≤300ms từ bucket chính xác. Nếu p95 chỉ dao động nhẹ giữa 290ms và 310ms, nhưng instrumentation bucket gần SLO quá thưa, việc bật pager chỉ trên một estimate có thể tạo báo động giả.

### Không lấy p99 ở các replicas rồi `avg` trên Grafana

Kể cả Grafana có transform average, thao tác này không tạo phân vị thống kê của các requests trên toàn service. Dùng PromQL **sum rate buckets trước rồi histogram_quantile**, hoặc aggregate native histograms đúng cách. Nếu dashboard chỉ có summary quantiles, nhãn “p99 trung bình các instances” phải nói rõ đó **không phải p99 toàn service**.

### Exemplar và traces khi tail khó giải thích

Histogram counters có thể gắn **exemplars** trỏ đến trace ID của một số quan sát, cho phép drill-down từ Grafana sang tracing khi hệ thống hỗ trợ OpenMetrics/exemplars. Đây là cách tìm nguyên nhân của một số slow requests mà không thêm `trace_id` làm Prometheus **label** trên mọi histogram series.

Tuy nhiên, exemplar sampling cũng có giới hạn: một quantile cao không có nghĩa hệ thống sẽ lưu trace cho request chậm nhất. Cần một chính sách tracing/tail-based sampling hoặc logs bổ sung khi muốn tìm rare outliers.

### Native histograms và hình ảnh “min/max”

Native histograms có thể cung cấp ước lượng cực trị qua `histogram_quantile(0, ...)`/`histogram_quantile(1, ...)`, nhưng đó vẫn là **ước lượng từ buckets**, không tự biến thành min/max từng observation chính xác tuyệt đối. Khi cần biết request chậm nhất thực tế và correlation tới user/error, dùng dữ liệu event/tracing với chính sách bảo vệ thông tin nhạy cảm.

## 24. Phân tích rollout: thay bucket boundaries có thể làm quantile đổi đột ngột

Giả sử service checkout có 20 replicas và được deploy theo từng đợt:

```text
10 replicas version A:
  le = 0.1,0.2,0.3,0.45,1.2,+Inf

10 replicas version B:
  le = 0.1,0.2,0.28,0.3,0.34,0.36,0.45,0.7,1.2,2.5,5,+Inf
```

Nếu bạn dùng:

```promql
sum by (service, le) (
  rate(http_request_duration_seconds_bucket{job="checkout"}[5m])
)
```

các buckets chỉ có ở version B, như `le="0.36"`, sẽ **không** bao gồm dữ liệu version A. `histogram_quantile` có thể coi chúng là một histogram tổng hợp nhưng bucket layout **không nhất quán**: một số cumulative counts áp dụng trên cả 20 replicas, một số chỉ trên 10.

Đây không chỉ là vấn đề precision; đó có thể là **sai đầu vào histogram đã aggregate**. Đặc biệt trong rolling upgrade, việc nhìn p95 service thay đổi không tự chứng minh latency thật thay đổi. Phải xem:

1. Dữ liệu actual throughput/errors/deploy markers có đổi không?
2. Các replicas đang dùng cùng bộ ranh giới `le` chưa?
3. `histogram_quantile` có info annotation sửa monotonicity không?
4. Recording rules đã dùng chung một schema ổn định chưa?
5. Có thể tách query theo `version` tạm thời và theo dõi khi rollout hội tụ không?

### Quy trình đổi bucket layout an toàn hơn

- Thử bucket layout mới trên canary/staging và so với tracing hoặc synthetic ground truth.
- Ước tính cardinality và query cost trước khi bật trên tất cả services.
- Dùng một **metric name mới** khi muốn hai layouts cùng tồn tại để so sánh, hoặc thực hiện migration có kế hoạch để không aggregate các boundaries không tương thích.
- Nếu dùng cùng tên metric, phải chấp nhận/điều phối giai đoạn rolling rollout và kiểm tra series continuity.
- Sau migration, cập nhật recording rules/dashboard/alerts và xác nhận các bucket SLO vẫn có.

Với native histograms tiêu chuẩn, việc giảm về common resolution giúp gộp tương thích hơn, nhưng đổi schema/resolution vẫn có hậu quả về precision, storage và reset/histogram compatibility. Không giả định mọi custom bucket layout của NHCB đều merge được như standard exponential schema.

## 25. Runbook: khi p95/p99 bất thường hoặc p99 quá “đẹp”

| Triệu chứng | Nguyên nhân khả dĩ | Kiểm tra ưu tiên |
| --- | --- | --- |
| p99.9 luôn đúng bằng bucket hữu hạn cao nhất | Quantile thường rơi vào `+Inf` | Kiểm tra rate `+Inf` trừ bucket liền trước, bổ sung tail buckets |
| p95 nhảy đột ngột sau nâng version | Bucket layout hoặc labels thay đổi | Compare `le` theo instance/version, deployment timeline |
| p95 coarse quá gần upper bound | Nội suy trong bucket rộng | So distribution, chọn bucket gần SLO hoặc native resolution |
| p95 bằng `NaN` | Không observations, thiếu buckets, `+Inf`, dữ liệu không hợp lệ | Xem `_count`, `le` và rate |
| `histogram_quantile` trả vector rỗng | Không có series, thiếu `le`, sai selector hoặc target stale | Raw `_bucket`, `up`, aggregation |
| p95 toàn service nhỏ hơn hầu hết instance p95? | Có thể phân phối hoặc aggregation sai | Kiểm tra bucket aggregation; không bình quân per-instance p95 |
| Histogram quantile bị info annotation monotonicity | Bucket rates không đơn điệu | Raw cumulative rates, layout, remote-write và exporter |
| SLO ≤300ms query không trả dữ liệu | Không có `le="0.3"` hoặc matching labels sai | Liệt kê actual `le`, kiểm tra cardinality |
| SLO query cho 100% nhưng p99 rất cao | 99% dưới ngưỡng, 1% tail rất chậm | Theo dõi tail rate, timeouts, trace examples |
| p99 giữa hai cửa sổ dao động mạnh | Số observations ít hoặc workload đổi | `increase(_count[W])`, workload split, step/window |
| Lỗi histogram nặng khi tăng buckets | Series explosion, exporter/query overhead | `scrape_samples_post_metric_relabeling`, TSDB series, budget |
| `_count` khác `+Inf` | Mất bucket, relabel/drop, schema/labels sai | So scope và rates, check exporter exposition |
| p95 tăng nhưng throughput không đổi | Có thể tail distribution/dep latency/GC thay | So request count, backend metrics, tracing |
| `up=1` nhưng histogram không có | Meter chưa khởi tạo, metric relabel hoặc endpoint khác | Raw exporter, readiness/instrumentation |
| Query native histogram rỗng nhưng classic buckets có | Exporter chưa phát native samples | Kiểm tra định dạng exposition và khả năng ingest |
| Summary p99 trung bình nhiều instances | Phân vị không aggregatable bằng avg | Dùng histogram buckets/native aggregate trước |
| Alert không firing sau exporter mất | Input vector rỗng; phép so sánh không phát sinh series | Alert scrape/metric presence/target inventory riêng |
| Grafana thể hiện p99=0 khi No data | Fallback zero hoặc panel transform | Bỏ `or vector(0)` sai ngữ nghĩa, xem raw series |
| p95 ghi “ms” nhưng query trả giây | Sai unit panel | Metric `_seconds`, dùng unit seconds hoặc nhân 1000 |

### Runbook từng bước

**Bước 1 — Xác minh ý nghĩa:** đây là histogram của HTTP latency, DB latency, GC pause hay một summary quantile? Đơn vị thực là seconds, milliseconds hay bytes?

**Bước 2 — Kiểm tra target:** `up`, scrape duration, `scrape_samples_post_metric_relabeling`, failed scrapes, pod rollout và expected inventory.

**Bước 3 — Xem sample count:** `rate(_count[W])`/`increase(_count[W])` có đủ volume cho phân vị cần phân tích không? Nếu bằng 0, quantile có thể NaN/no-data.

**Bước 4 — Liệt kê buckets:** `count by(instance,le)(..._bucket)` và raw values; xác nhận `+Inf`, monotonicity và sự hiện diện ngưỡng SLO.

**Bước 5 — Phân tách replicas:** query p95 per instance, rồi query p95 toàn service bằng **sum rate buckets trước**. So khi số bucket layouts khác nhau trong rollout.

**Bước 6 — Xác định bucket chứa quantile:** nhìn `sum by(le)(rate(_bucket[W]))`, xác định hai ranh giới quanh vị trí φN. Nếu quá rộng hoặc `+Inf`, không diễn giải estimate là latency thực chính xác.

**Bước 7 — Xem tail thresholds:** rate/count/fraction requests vượt SLO, vượt 1 s, vượt timeout; đối chiếu errors, queue depth, dependency metrics, traces và exemplars.

**Bước 8 — Kiểm tra nhãn:** `route` có dùng template? Các method/status/classes có bị gộp không? Một phần traffic có bị metric relabel drop?

**Bước 9 — Đánh giá chi phí:** bucket count, label cardinality, query latency, recording rule load, remote write và TSDB head series.

**Bước 10 — Chốt khắc phục:** chỉnh instrumentation/bucket layout hoặc query SLO, test canary, xác minh dashboard/rules và lưu regression cases cho tail/no-data/schema change.

## 26. Bài tập thực hành và đáp án

### Bài 1 — p95 có phải thời gian request chậm nhất?

Một service có p95 latency 300 ms. Có thể nói mọi request đều nhanh hơn 300 ms?

**Đáp án:** Không. Khoảng 95% quan sát nằm dưới ngưỡng được ước tính; khoảng 5% còn lại có thể chậm hơn nhiều. Với histogram, p95 còn bị ảnh hưởng bởi bucket interpolation.

### Bài 2 — Cumulative buckets

Cho `le="0.2"` có 95 observations và `le="0.3"` có 175 observations. Có bao nhiêu observations trong khoảng `(0.2,0.3]`?

**Đáp án:** `175−95=80`. Classic bucket counts là **tích lũy**; không cộng 95 với 175.

### Bài 3 — Bucket `+Inf`

Vì sao classic histogram cần `le="+Inf"`?

**Đáp án:** Nó chứa mọi observation và xác định tổng số sự kiện. Thiếu `+Inf`, `histogram_quantile` không có histogram đầy đủ, có thể trả `NaN`.

### Bài 4 — p95 coarse

Với tổng 200 observations, bucket trước `le=0.3, C=175`, bucket hiện tại `le=0.45, C=191`. Tính p95 nội suy.

**Đáp án:** `0.3+(190−175)/(191−175)*(0.45−0.3)=0.440625s` (440,625 ms). Đây là estimate, không phải duration request thứ 190.

### Bài 5 — p95 fine

Nếu có `le=0.34, C=175` và `le=0.36, C=191`, estimate p95 bằng bao nhiêu?

**Đáp án:** `0.34+(15/16)*0.02=0.35875s` (358,75 ms). Bucket chứa p95 rộng 20 ms thay vì 150 ms; giá trị thực mô phỏng là 350 ms.

### Bài 6 — p99.5 coarse bị kẹt trong tail

Với `le=1.2` đếm 198/200 và `le=+Inf` đếm 200/200, p99.5 classic có trả max duration thật không?

**Đáp án:** Không. Rank 199 rơi vào bucket `+Inf`, nên `histogram_quantile` trả cận trên hữu hạn trước đó, tức khoảng 1,2 s. Trong lab, các quan sát tail thật sự mất 3,2 s.

### Bài 7 — p99.5 fine

Fine histogram có `le=2.5` đếm 198 và `le=5` đếm 200. p99.5 nội suy bằng bao nhiêu?

**Đáp án:** `2.5+(199−198)/(200−198)*(5−2.5)=3.75s`. Nó vẫn không bằng 3,2 s thực tế, nhưng phân biệt tail nằm trong khoảng `(2.5,5]`.

### Bài 8 — SLO tại 300ms

Trong lab, 175/200 requests nằm ở `le="0.3"`. SLO yêu cầu ít nhất 95% ≤300ms. Có đạt không?

**Đáp án:** Không, tỷ lệ là **87,5%**. Đây là tỷ lệ trực tiếp tại boundary đúng; không cần suy p95 bằng interpolation để xác định có đạt SLO.

### Bài 9 — Tỷ lệ tail

Có 200 observations, 198 ≤1,2 s. Tỷ lệ >1,2 s bằng bao nhiêu?

**Đáp án:** `(200−198)/200=1%`. Tỷ lệ không cho biết hai request tail mất chính xác bao nhiêu giây.

### Bài 10 — Quên `le`

Một người viết:

```promql
histogram_quantile(
  0.95,
  sum by (service) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)
```

Vì sao không đúng?

**Đáp án:** `sum by(service)` làm mất nhãn `le`. Với classic histogram phải giữ `le` trong aggregation, ví dụ `sum by(service,le)(rate(..._bucket[5m]))`.

### Bài 11 — Tính rate trước sum

Hai replicas restart khác nhau. Có nên `sum` bucket Counters trước khi `rate`?

**Đáp án:** Không. `rate` phải tính trên từng Counter series trước để nhận diện resets độc lập, sau đó mới `sum by(le,...)`.

### Bài 12 — Trung bình các p99 của replicas

Replica A có p99=200ms với 9.000 req/s, replica B có p99=1s với 10 req/s. `avg(p99_A,p99_B)` có phải p99 tổng service?

**Đáp án:** Không. Quantile không cộng hay lấy trung bình để thu quantile tổng. Phải gộp buckets hoặc native histograms trước rồi mới tính p99.

### Bài 13 — Cửa sổ ít mẫu

Trong 5 phút chỉ có 30 requests và một request mất 20 giây. Có thể coi p99.9 là ổn định?

**Đáp án:** Không. Một vài observations chi phối phần đuôi. Cần hiển thị count, điều chỉnh window phù hợp, xem raw tail events và không khẳng định đây là thống kê dài hạn.

### Bài 14 — Native histogram

Với native histogram `http_request_duration_seconds`, có dùng `sum by(le)` không?

**Đáp án:** Không. Dùng `histogram_quantile(0.95,sum by(service)(rate(http_request_duration_seconds[5m])))` khi nguồn thật sự phát native histogram và backend hỗ trợ; `le` chỉ dùng cho classic histogram float bucket series.

### Bài 15 — Cardinality

Có 30 instances, 8 routes, 4 methods; mỗi tổ hợp phát 12 buckets kể cả `+Inf`. Tổng số series của một classic histogram là bao nhiêu nếu tất cả tổ hợp đều xuất?

**Đáp án:** `30×8×4=960` tổ hợp; mỗi tổ hợp phát `12 buckets+_sum+_count=14` series; tổng khoảng **13.440 series**.

### Bài 16 — Thay đổi bucket layout trong rollout

Một nửa replicas có bucket `le=0.36`, nửa còn lại không có. Có an toàn khi gộp `sum by(le)` từ tất cả replicas như thể cùng histogram không?

**Đáp án:** Không. Ở `le=0.36` chỉ có dữ liệu từ một phần replicas, trong khi các boundaries chung có toàn bộ replicas. Cần migration đồng bộ hoặc tách schema/metric names có kế hoạch.

### Bài 17 — Summary quantile

Có nên lấy trung bình `rpc_duration_seconds{quantile="0.99"}` trên nhiều instances để báo cáo p99 toàn service?

**Đáp án:** Không. Summary quantiles được tính cục bộ và không aggregatable theo cách đó. Có thể dùng summary `_sum/_count` cho mean, nhưng mean không phải p99.

### Bài 18 — Bucket monotonicity

Cùng một nhãn histogram nhưng `le=0.3` có rate=100, `le=0.45` chỉ có rate=90. Có hợp lệ?

**Đáp án:** Không. Bucket cumulative counts/rates đúng phải **không giảm** theo `le`. Kiểm tra exporter, relabeling, remote write, aggregation và liệu Prometheus có annotation sửa monotonicity không.

### Bài 19 — Native SLO fraction

Vì sao `histogram_fraction(-Inf,0.3,native_histogram)` có thể cần nội suy trong khi classic `_bucket{le="0.3"}/_count` không cần?

**Đáp án:** Native exponential buckets có thể không có boundary đúng 0,3s. Classic bucket tại 0,3s trực tiếp đếm ≤300ms; cả hai vẫn phụ thuộc chất lượng ingestion và scope.

### Bài 20 — Thiết kế dashboard

Đề xuất ít nhất năm panel cho checkout có SLO 95% ≤300ms và thỉnh thoảng timeout 10s.

**Đáp án gợi ý:** (1) Request count/rate; (2) good-request fraction tại `le=0.3`; (3) p50/p95/p99 có chú thích estimate; (4) tail fraction/rate >1.2s hoặc 5s nếu có bucket; (5) timeout/error rate; (6) scrape/metric presence; (7) traces/exemplars phục vụ chẩn đoán. Không chỉ vẽ một p95 rồi tuyên bố tail đã được giám sát đầy đủ.

## 27. Checklist, tài liệu tham khảo và kết luận

### Checklist trước khi dùng histogram quantile trong production

- [ ] Metric đo đúng đại lượng, ví dụ request latency tính bằng **seconds**, không nhầm với milliseconds hoặc CPU seconds.
- [ ] Phân biệt **classic histogram**, **native histogram** và **summary** trước khi chọn biểu thức PromQL.
- [ ] Classic histogram có đầy đủ `_bucket`, `_sum`, `_count` và bucket `le="+Inf"`.
- [ ] Hiểu `_bucket{le="x"}` là **cumulative Counter**, không phải số request chỉ trong bucket gần nhất.
- [ ] `rate` được tính **trước** khi `sum` các Counters của nhiều replicas để xử lý resets.
- [ ] Với classic histogram, `histogram_quantile` nhận bucket rates có nhãn `le` được giữ trong `sum by(...,le)`.
- [ ] Với native histograms, query trực tiếp base histogram sample và không cần `le` trong aggregation.
- [ ] Không lấy `avg` của p95/p99 các instances hoặc quantiles từ summary để gọi là p95/p99 toàn service.
- [ ] Xác minh bộ nhãn SLO: `service`, `cluster`, `env`, `route`, `method` và status filters đúng phạm vi.
- [ ] Không gộp requests thành công/thất bại vào cùng một quantile nếu hợp đồng SLO không cho phép.
- [ ] Ranh giới buckets có vùng dày quanh **ngưỡng SLO quan trọng** và vùng tail/timeout cần điều tra.
- [ ] Với SLO ≤300ms, có classic bucket `le="0.3"` nếu cần tính chính xác tỷ lệ tại ngưỡng đó.
- [ ] Biết p95/p99 của classic histogram được **nội suy** trong khoảng giữa hai ranh giới.
- [ ] Không coi p99 hoặc p99.9 rơi vào `+Inf` là giá trị max thật; cần tail boundaries/tracing khi cần.
- [ ] Hiểu chênh lệch giữa **sai số giá trị** do bucket và **sai số φ** của thuật toán summary.
- [ ] Kiểm tra **số observations** và lưu lượng đủ ý nghĩa trước khi tin p99.9 trên cửa sổ ngắn.
- [ ] Theo dõi cả **request rate/count** và **slow request fraction/rate** song song với quantiles.
- [ ] Không thay No data bằng 0ms khi metric bị mất hoặc histogram không có observations.
- [ ] Dashboard phân biệt dữ liệu **hiện hành**, dữ liệu lịch sử và trạng thái target `up`.
- [ ] Bucket cumulative rates không giảm khi `le` tăng; `_count` tương thích bucket `+Inf`.
- [ ] Chú ý annotation `input to histogram_quantile needed to be fixed for monotonicity` nếu có.
- [ ] Kiểm tra bucket layout consistency **giữa các replicas**, đặc biệt khi rolling upgrade.
- [ ] Không đổi bucket boundaries trên cùng một histogram family mà không có migration plan và regression checks.
- [ ] Chi phí **bucket count × label combinations × replicas** nằm trong ngân sách cardinality, TSDB, scrape và remote write.
- [ ] Route labels dùng **route templates**, không đưa IDs, raw URL path, trace_id hoặc user_id vào histogram labels.
- [ ] Với native histogram, đã xác minh exporter/library/server/storage support, resolution, bucket limits và khả năng reconcile.
- [ ] Với summary quantiles, đã xác minh thuật toán, lỗi φ, sliding window và yêu cầu aggregation trước khi chọn dùng.
- [ ] Recording rules có tên, đơn vị và nhóm nhãn ổn định; giữ `le` cho classic bucket rate rules.
- [ ] Alert SLO sử dụng ratio **ở đúng ngưỡng** và kiểm tra sample count/volume theo chính sách.
- [ ] Có alert độc lập cho scrape DOWN, metric thiếu dù UP và expected targets bị loại khỏi discovery.
- [ ] Đã thử các ca lab **p95 trong bucket rộng**, **p95 trong bucket hẹp**, **p99.5 trong +Inf**, **thiếu bucket**, **traffic thấp** và **layout mismatch**.
- [ ] Có runbook và đường xem traces/exemplars khi khách hàng gặp rare slow requests nhưng quantile dashboard vẫn đẹp.

### Tài liệu kỹ thuật chính thức

- **Prometheus — Histograms and summaries:** https://prometheus.io/docs/practices/histograms/
- **Prometheus — Query functions (`histogram_quantile`, `histogram_fraction`):** https://prometheus.io/docs/prometheus/latest/querying/functions/
- **Prometheus — Metric types:** https://prometheus.io/docs/concepts/metric_types/
- **Prometheus — Native histogram specification:** https://prometheus.io/docs/specs/native_histograms/
- **Prometheus — Querying basics:** https://prometheus.io/docs/prometheus/latest/querying/basics/
- **Prometheus — Recording rules:** https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/
- **Prometheus — Alerting rules:** https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/
- **Prometheus — Unit testing for rules:** https://prometheus.io/docs/prometheus/latest/configuration/unit_testing_rules/

Cú pháp và khả năng hỗ trợ native histograms có thể khác theo Prometheus, Micrometer/Spring Boot, client libraries và hệ thống remote storage. Đối chiếu **phiên bản đang chạy** với docs và kiểm tra raw exposition trước khi dùng một biểu thức chỉ xuất hiện trong tài liệu `latest`.

**Kết luận:** Độ chính xác quantile không thể cao hơn chất lượng và độ phân giải của dữ liệu phân phối đầu vào. Classic histogram chỉ ghi **cumulative counts theo bucket**, nên `histogram_quantile` phải **nội suy** khi phân vị nằm giữa hai ranh giới; bucket càng rộng, kết quả càng khó suy ra giá trị thật. Nếu quantile rơi vào bucket `+Inf`, kết quả có thể che khuất slow tail đáng kể. Chọn bucket gần SLO và tail có ý nghĩa, dùng **rate trước sum**, gộp histogram đúng scope trước khi tính p95/p99, hiển thị **sample count** và tính **tỷ lệ vượt ngưỡng trực tiếp** sẽ cho tín hiệu vận hành đáng tin hơn một dashboard chỉ có một con số phân vị. Phân biệt raw events, estimates và missing telemetry là điều kiện để recording/alerting rules và Grafana hỗ trợ thực sự cho SLO, hiệu năng, TSDB và giới hạn cardinality.
