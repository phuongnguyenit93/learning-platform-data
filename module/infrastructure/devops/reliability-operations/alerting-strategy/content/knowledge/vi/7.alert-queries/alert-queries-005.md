# Tránh lấy trung bình trực tiếp các tỷ lệ có quy mô khác nhau

Một dashboard có thể hiển thị tỷ lệ thành công của từng region, endpoint hoặc instance. Khi cần tạo một con số cho toàn dịch vụ, việc lấy trung bình cộng các tỷ lệ đó thường cho kết quả sai. Một region có 100 request và một region có 10.000 request không đóng góp ngang nhau vào kết quả chung. Tỷ lệ tổng hợp phải tính theo số sự kiện hoặc request làm mẫu số, tức là **trung bình có trọng số theo quy mô mẫu**.

Trong **DEVOPS_ALERTING_STRATEGY**, các truy vấn cảnh báo thường tổng hợp tỷ lệ request thành công, lỗi, request đạt latency SLO hoặc công việc hoàn tất đúng hạn. Nếu trung bình các tỷ lệ theo region hay instance mà bỏ qua volume, cảnh báo có thể đánh giá sai sức khỏe dịch vụ và mức tiêu thụ error budget. Bài này trình bày cách tính tỷ lệ tổng hợp đúng, cách viết PromQL/SQL, và khi nào cần giữ riêng từng nhóm thay vì gộp chúng.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích vì sao trung bình cộng các tỷ lệ có mẫu số khác nhau thường không phản ánh tỷ lệ toàn tập.
2. Tính tỷ lệ tổng hợp bằng tổng tử số chia tổng mẫu số.
3. Viết truy vấn PromQL và SQL để tổng hợp tỷ lệ theo request volume.
4. Tránh sai lệch khi tổng hợp qua region, instance, endpoint và cửa sổ thời gian.
5. Phân biệt tỷ lệ toàn dịch vụ với SLI riêng của một nhóm người dùng hoặc workload quan trọng.
6. Kiểm tra mẫu số bằng không, dữ liệu thiếu, counter reset và các điều kiện có thể làm sai truy vấn cảnh báo.

## 1. Vì sao không thể lấy trung bình trực tiếp các tỷ lệ?

Một tỷ lệ luôn được tạo từ hai đại lượng:

\[
\text{Ratio} = \frac{\text{Numerator}}{\text{Denominator}}
\]

Ví dụ, tỷ lệ request thành công là số request thành công chia cho tổng số request hợp lệ. Mẫu số cho biết quy mô của nhóm đã tạo ra tỷ lệ đó. Khi các nhóm có mẫu số khác nhau, mỗi tỷ lệ đại diện cho một lượng quan sát khác nhau.

Giả sử một dịch vụ chạy ở hai region:

| Region | Request thành công | Tổng request | Tỷ lệ thành công |
|---|---:|---:|---:|
| Region A | 90 | 100 | 90% |
| Region B | 9.900 | 10.000 | 99% |

Nếu lấy trung bình cộng hai tỷ lệ:

\[
\frac{90\% + 99\%}{2} = 94.5\%
\]

Nhưng toàn dịch vụ có 9.990 request thành công trên 10.100 request:

\[
\frac{90 + 9{,}900}{100 + 10{,}000}
= \frac{9{,}990}{10{,}100}
\approx 98.91\%
\]

Con số 94,5% đánh giá thấp đáng kể tỷ lệ thành công của toàn bộ request. Nguyên nhân là region A chỉ đóng góp 100 request nhưng được gán trọng số ngang với region B có 10.000 request.

Sai lệch cũng xảy ra với tỷ lệ lỗi. Region A có 10% lỗi, region B có 1% lỗi. Trung bình cộng là 5,5%, trong khi tỷ lệ lỗi tổng hợp chỉ là:

\[
\frac{10 + 100}{100 + 10{,}000}
= \frac{110}{10{,}100}
\approx 1.09\%
\]

Tùy quy mô từng nhóm, trung bình cộng không trọng số có thể làm tỷ lệ chung cao hơn hoặc thấp hơn thực tế. Đây là lỗi thường gặp khi lấy trung bình dashboard theo region, pod, endpoint hoặc ngày.

## 2. Công thức tổng hợp đúng: cộng tử số và mẫu số

Với nhóm (i), gọi:

- (n_i): số sự kiện tốt hoặc số sự kiện cần đếm trong nhóm.
- (d_i): tổng số sự kiện đủ điều kiện trong nhóm.
- (r_i = n_i/d_i): tỷ lệ của nhóm.

Tỷ lệ tổng hợp của tất cả nhóm là:

\[
R = \frac{\sum_i n_i}{\sum_i d_i}
\]

Nếu đã có tỷ lệ từng nhóm và mẫu số tương ứng, có thể viết lại thành trung bình có trọng số:

\[
R = \frac{\sum_i r_i d_i}{\sum_i d_i}
\]

Trọng số của mỗi nhóm là phần mẫu số của nhóm đó trong tổng mẫu số:

\[
w_i = \frac{d_i}{\sum_j d_j}, \qquad R = \sum_i w_i r_i
\]

Nhóm có nhiều request hơn đóng góp trọng số lớn hơn. Khi mọi nhóm có cùng mẫu số, trung bình cộng các tỷ lệ mới bằng tỷ lệ tổng hợp. Nếu mẫu số khác nhau, hãy giữ tử số và mẫu số gốc hoặc dùng trọng số chính xác.

Với ví dụ hai region ở trên:

\[
R = \frac{0.90 \times 100 + 0.99 \times 10{,}000}{100 + 10{,}000}
\approx 98.91\%
\]

Không thể khôi phục tỷ lệ tổng hợp chính xác chỉ từ các phần trăm nếu không có mẫu số hoặc trọng số tương ứng. Nếu hệ thống chỉ lưu tỷ lệ đã làm tròn mà không lưu volume, dữ liệu đó chưa đủ để tính tỷ lệ toàn dịch vụ đáng tin cậy.

## 3. Tổng hợp tỷ lệ request trong PromQL

Với counter request có nhãn `outcome`, ví dụ `outcome="good"` cho request đạt SLI và các giá trị khác cho request không đạt, tỷ lệ thành công trong 5 phút nên được tính bằng tổng tốc độ request tốt chia tổng tốc độ mọi request:

```promql
sum by (service) (
  rate(http_server_requests_total{
    environment="production",
    outcome="good"
  }[5m])
)
/
sum by (service) (
  rate(http_server_requests_total{
    environment="production"
  }[5m])
)
```

Tỷ lệ lỗi có thể tính trực tiếp tương tự:

```promql
sum by (service) (
  rate(http_server_requests_total{
    environment="production",
    outcome="bad"
  }[5m])
)
/
sum by (service) (
  rate(http_server_requests_total{
    environment="production"
  }[5m])
)
```

Ở đây `rate()` được tính trên từng chuỗi counter trước khi `sum()` gộp các instance. Cách này cho phép Prometheus nhận biết counter reset của từng process trước khi tổng hợp. Tử số và mẫu số phải dùng cùng môi trường, cùng tập service và cùng định nghĩa request; chỉ khác bộ lọc `outcome` để lấy sự kiện tốt hoặc xấu.

Nếu metric được phát riêng thành counter `http_server_requests_good_total` và `http_server_requests_total`, truy vấn cũng có dạng tổng rate counter tốt chia tổng rate counter tổng. Điều quan trọng là hai metric phải đo cùng một tập request và cùng cách xử lý retry, loại trừ.

### Giữ lại chiều phân đoạn khi cần

Nếu muốn tỷ lệ theo service và region, hãy nhóm cả tử số lẫn mẫu số theo cùng nhãn:

```promql
sum by (service, region) (
  rate(http_server_requests_total{
    environment="production",
    outcome="good"
  }[5m])
)
/
sum by (service, region) (
  rate(http_server_requests_total{
    environment="production"
  }[5m])
)
```

Để có tỷ lệ toàn service, bỏ `region` khỏi `by(...)`. Không tính tỷ lệ từng region rồi dùng `avg by(service)` để gộp. Khi cần giữ cả hai góc nhìn, tạo hai truy vấn: một truy vấn tổng hợp theo service và một truy vấn phân đoạn theo region.

## 4. Tổng hợp các tỷ lệ đã tính sẵn

Đôi khi hệ thống chỉ cung cấp tỷ lệ theo region hoặc instance cùng volume tương ứng. Khi đó, có thể tổng hợp bằng trung bình có trọng số:

```promql
sum by (service) (
  region:request_success_ratio
  * on (service, region)
  region:request_rate
)
/
sum by (service) (
  region:request_rate
)
```

Trong ví dụ, `region:request_success_ratio` và `region:request_rate` phải có cùng định danh `service` và `region`; `request_rate` là tốc độ tổng request của đúng tập đã dùng để tính tỷ lệ. Phép nhân tạo ra tốc độ request thành công ước tính của từng region, sau đó tổng hợp và chia cho tổng tốc độ request.

Ưu tiên tính từ counter gốc khi có thể. Cách tổng hợp từ tỷ lệ đã tính sẵn có thể sai nếu tỷ lệ đã bị làm tròn, mẫu số không cùng định nghĩa, volume đo ở cửa sổ khác hoặc nhãn không ghép đúng. Nếu dữ liệu chỉ có phần trăm mà không có volume, không thể tự suy ra trọng số.

## 5. Tổng hợp tỷ lệ theo thời gian

Vấn đề trọng số không chỉ xuất hiện giữa các region. Nó cũng xảy ra khi tổng hợp theo phút, giờ hoặc ngày có volume khác nhau.

Ví dụ:

| Khoảng thời gian | Request thành công | Tổng request | Tỷ lệ thành công |
|---|---:|---:|---:|
| 00:00–01:00 | 9 | 10 | 90% |
| 01:00–02:00 | 9.900 | 10.000 | 99% |

Trung bình hai tỷ lệ theo giờ là 94,5%. Tỷ lệ trên toàn hai giờ là 9.909/10.010, xấp xỉ 98,99%. Nếu dùng `avg_over_time()` trên chuỗi tỷ lệ theo phút, mỗi phút có thể được tính trọng số như nhau dù số request mỗi phút rất khác nhau.

Đối với SLI dựa trên request, nên tính tỷ lệ trên tổng số request tốt và tổng số request hợp lệ trong cùng cửa sổ. Với counter, dùng `rate()` hoặc `increase()` trên cùng range cho tử số và mẫu số rồi tổng hợp. Nếu SLO dựa trên thời gian thay vì số request, mẫu số và cách tính phải theo đơn vị thời gian đã cam kết; không tự thay bằng request volume.

## 6. Ví dụ SQL: không dùng AVG cho phần trăm theo nhóm

Giả sử bảng `request_summary` có một dòng cho mỗi region trong một khoảng thời gian, với `good_requests` và `total_requests`:

```sql
-- Sai khi các region có volume khác nhau:
SELECT AVG(100.0 * good_requests / NULLIF(total_requests, 0)) AS success_pct
FROM request_summary;

-- Đúng: tổng request tốt chia tổng request hợp lệ:
SELECT
    100.0 * SUM(good_requests)
    / NULLIF(SUM(total_requests), 0) AS success_pct
FROM request_summary;
```

Nếu bảng chỉ có `success_pct` mà không có `total_requests`, không đủ dữ liệu để tính tỷ lệ chung. Hãy bổ sung số lượng sự kiện hoặc trọng số đã dùng để tạo phần trăm. `NULLIF` giúp tránh chia cho 0; kết quả NULL cần được xử lý như thiếu mẫu hoặc không có dữ liệu, không tự động thay bằng 100% thành công.

## 7. Liên hệ với SLI, SLO và error budget

Đối với SLO request-based, good ratio và bad ratio cần được tính từ cùng một tập request đủ điều kiện. Ví dụ, SLO yêu cầu 99,9% request thành công thì allowed bad ratio là 0,1%. Burn rate của một cửa sổ là:

\[
\text{Burn rate} = \frac{\text{Observed bad ratio}}{\text{Allowed bad ratio}}
\]

Nếu bad ratio toàn dịch vụ được tính bằng cách trung bình không trọng số các region, burn rate cũng sai theo. Cần tính bad request trên tổng request trước, rồi mới chia cho allowed bad ratio. Với latency SLO, áp dụng cùng nguyên tắc cho request vượt ngưỡng thời gian.

Một ví dụ truy vấn burn rate cho SLO 99,9%:

```promql
(
  sum by (service) (
    rate(http_server_requests_total{
      environment="production",
      outcome="bad"
    }[5m])
  )
  /
  sum by (service) (
    rate(http_server_requests_total{
      environment="production"
    }[5m])
  )
) / 0.001
```

Ngưỡng `0.001` là tỷ lệ lỗi cho phép của SLO 99,9%; cần lấy từ SLO thực tế của dịch vụ. Nếu mỗi endpoint có SLO khác nhau, không gộp chúng thành một tỷ lệ chung trừ khi có một định nghĩa SLI cấp dịch vụ được thiết kế rõ ràng.

## 8. Không để tỷ lệ toàn cục che khuất nhóm bị ảnh hưởng

Tỷ lệ có trọng số trả lời câu hỏi về toàn bộ request. Nó không trả lời đầy đủ liệu từng region, endpoint hoặc nhóm khách hàng đều khỏe. Một region có volume thấp nhưng tỷ lệ lỗi 50% có thể chỉ đóng góp ít vào tỷ lệ toàn dịch vụ, dù người dùng ở region đó đang chịu ảnh hưởng nghiêm trọng.

Vì vậy, chiến lược cảnh báo nên giữ hai góc nhìn:

- **SLI tổng hợp:** tính trên tổng sự kiện tốt chia tổng sự kiện đủ điều kiện, dùng để đánh giá SLO cấp dịch vụ nếu SLO được định nghĩa trên toàn traffic.
- **SLI phân đoạn:** tính riêng theo region, operation, version hoặc workload quan trọng để phát hiện ảnh hưởng cục bộ.

Nếu mỗi region có cam kết riêng, hãy đánh giá SLO và alert cho từng region. Không được dùng kết quả toàn cục để kết luận mọi region đều đạt mục tiêu. Tương tự, một endpoint quan trọng có thể cần alert riêng ngay cả khi volume thấp và không làm thay đổi đáng kể tỷ lệ tổng thể.

Khi phân đoạn, chọn nhãn có tập giá trị hữu hạn và có ý nghĩa vận hành. Tránh đưa user ID, session ID hoặc request ID vào metric labels vì cardinality cao. Nếu cần phân tích một người dùng hoặc request cụ thể, dùng logs/traces với quyền truy cập và chính sách dữ liệu phù hợp.

## 9. Các điều kiện dữ liệu phải nhất quán

Trước khi tổng hợp, hãy kiểm tra:

- **Cùng tử số và mẫu số:** numerator là tập con của denominator theo đúng định nghĩa SLI.
- **Cùng phạm vi:** service, environment, route, region và loại traffic được lọc nhất quán.
- **Cùng cửa sổ:** numerator và denominator dùng cùng range và cùng thời điểm đánh giá.
- **Cùng đơn vị:** không chia request count cho transaction count hoặc số lần thử cho số giao dịch cuối cùng.
- **Không đếm trùng:** retry, duplicate event và fan-out không làm một hành động người dùng bị đếm nhiều lần ngoài định nghĩa.
- **Counter reset:** tính rate trên từng chuỗi trước khi sum để xử lý restart của process.
- **Dữ liệu đầy đủ:** scrape failure, exporter mất kết nối hoặc missing series không được hiểu là tỷ lệ lỗi bằng 0.
- **Mẫu số bằng không:** không có request không đồng nghĩa 100% request thành công; cần xử lý no-data hoặc no-traffic riêng.

Không nên dùng `or vector(0)` một cách tùy tiện để che mất mẫu số rỗng. Việc thay dữ liệu thiếu bằng 0 có thể làm dashboard hoặc alert báo trạng thái khỏe giả. Tạo kiểm tra riêng cho metric absence, scrape health hoặc traffic bất thường.

## 10. Kiểm tra truy vấn trước khi dùng làm cảnh báo

Hãy kiểm thử với dữ liệu có số lượng đã biết. Với ví dụ hai region:

| Region | Good | Total | Good ratio |
|---|---:|---:|---:|
| A | 90 | 100 | 90% |
| B | 9.900 | 10.000 | 99% |
| Tổng | 9.990 | 10.100 | 98,91% |

Truy vấn tổng hợp phải trả về xấp xỉ 0,9891. Nếu truy vấn trả về 0,945, có thể nó đang lấy trung bình không trọng số hai tỷ lệ. Nếu kết quả khác đáng kể, kiểm tra bộ lọc, nhãn, counter reset, volume và định nghĩa good/eligible.

Các trường hợp kiểm thử nên gồm:

1. Hai nhóm có cùng mẫu số: trung bình cộng và tỷ lệ tổng hợp phải bằng nhau.
2. Hai nhóm có mẫu số chênh lệch lớn: truy vấn phải cho kết quả có trọng số theo volume.
3. Một nhóm có volume bằng 0: không chia cho 0 hoặc coi nhóm đó là 100% tốt.
4. Một region thiếu metric: phát hiện dữ liệu thiếu thay vì bỏ qua âm thầm.
5. Counter của một instance reset: tổng rate vẫn đúng sau khi khởi động lại.
6. Traffic tăng/giảm mạnh theo giờ: tỷ lệ trên cửa sổ dài phải dựa trên tổng event, không phải trung bình các tỷ lệ theo phút.
7. Một region nhỏ bị lỗi nặng: alert phân đoạn vẫn phát hiện dù SLI tổng hợp ít thay đổi.
8. Tử số và mẫu số dùng nhãn hoặc cửa sổ không khớp: kiểm thử phải phát hiện sự không nhất quán.

## 11. Ví dụ alert rule có tỷ lệ tổng hợp và volume guard

Rule sau minh họa cảnh báo khi tỷ lệ request lỗi của toàn service vượt 1% trong 5 phút và có ít nhất 100 request trong cùng cửa sổ:

```yaml
groups:
  - name: service-error-ratio-alerts
    rules:
      - alert: ServiceErrorRatioHigh
        expr: |
          (
            sum by (service) (
              rate(http_server_requests_total{
                environment="production",
                outcome="bad"
              }[5m])
            )
            /
            sum by (service) (
              rate(http_server_requests_total{
                environment="production"
              }[5m])
            )
          ) > 0.01
          and on (service)
          (
            sum by (service) (
              increase(http_server_requests_total{
                environment="production"
              }[5m])
            ) >= 100
          )
        for: 2m
        labels:
          severity: page
          team: service-owner
        annotations:
          summary: "Tỷ lệ request lỗi vượt 1% trên {{ $labels.service }}"
          description: "Tỷ lệ được tính từ tổng request lỗi chia tổng request đủ điều kiện trong 5 phút."
          runbook: "<service-error-runbook-reference>"
```

Đây là ví dụ cấu hình, không phải ngưỡng dùng chung. Volume guard phải phù hợp với traffic của service và không được che khuất lỗi nghiêm trọng ở nhóm nhỏ. Nếu cần phát hiện region cụ thể, tạo rule phân đoạn theo `service, region` song song với rule tổng hợp. Hãy xác minh hai vế của phép `and on(service)` có cùng nhãn để ghép đúng chuỗi.

## 12. Checklist thiết kế tỷ lệ tổng hợp

Với mỗi truy vấn tỷ lệ dùng trong dashboard hoặc alert, hãy xác nhận:

- Tỷ lệ được tạo từ tử số và mẫu số có định nghĩa rõ.
- Tỷ lệ toàn tập được tính bằng tổng tử số chia tổng mẫu số.
- Nếu dùng tỷ lệ đã tính sẵn, có mẫu số hoặc trọng số chính xác đi kèm.
- Numerator và denominator cùng phạm vi, đơn vị, nhãn và cửa sổ.
- Counter được chuyển thành rate trước khi tổng hợp.
- Không dùng `avg` hoặc `avg_over_time` cho các tỷ lệ có volume khác nhau nếu chưa chứng minh trọng số bằng nhau.
- Mẫu số bằng 0, no-data và missing series được xử lý rõ ràng.
- SLI tổng hợp không thay thế cảnh báo cho region hoặc endpoint có cam kết riêng.
- Volume guard không che khuất tác động nghiêm trọng ở nhóm ít request.
- Đã kiểm thử bằng dữ liệu có số lượng biết trước và xác nhận route/runbook của alert.

## Kết luận

Khi các nhóm có quy mô mẫu khác nhau, trung bình cộng các tỷ lệ gán trọng số ngang nhau cho những nhóm có volume rất khác nhau và thường làm sai kết quả toàn tập. Hãy tổng hợp bằng tổng tử số chia tổng mẫu số, hoặc dùng trung bình có trọng số theo đúng denominator. Trong PromQL, tính `rate()` trên counter từng chuỗi trước khi `sum()`; trong SQL, dùng `SUM(numerator) / SUM(denominator)` thay cho `AVG(ratio)`. Đồng thời giữ cảnh báo phân đoạn cho region hoặc workload quan trọng để tỷ lệ toàn dịch vụ không che khuất sự cố cục bộ.
