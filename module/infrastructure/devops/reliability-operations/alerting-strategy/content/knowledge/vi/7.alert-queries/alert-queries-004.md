# Tính tỷ lệ từ tổng tử số và mẫu số phù hợp

Một cảnh báo dựa trên tỷ lệ chỉ đáng tin khi tử số và mẫu số mô tả cùng một tập sự kiện, trong cùng khoảng thời gian và cùng phạm vi dịch vụ. Sai lầm phổ biến là tính tỷ lệ riêng cho từng pod rồi lấy trung bình, hoặc dùng tổng lỗi của một nhóm chia cho tổng yêu cầu của một nhóm khác. Kết quả có thể trông hợp lý nhưng không phản ánh đúng trải nghiệm người dùng và dẫn tới quyết định paging sai.

Trong `DEVOPS_ALERTING_STRATEGY`, truy vấn cảnh báo cần chuyển định nghĩa SLI thành phép tính có thể kiểm chứng. Bài học này giải thích cách xác định sự kiện tốt và sự kiện đủ điều kiện, cách cộng tử số và mẫu số trước khi chia, cách giữ phạm vi label nhất quán trong PromQL, và cách kiểm tra các trường hợp không có dữ liệu hoặc lưu lượng thấp.

## 1. Hiểu đúng tử số và mẫu số

Với một SLI dạng tỷ lệ, công thức tổng quát là:

\[
SLI = \frac{N_{good}}{N_{eligible}}
\]

Trong đó:

- **Tử số (`N_good`):** số sự kiện đủ điều kiện đã đạt kết quả được định nghĩa là tốt.
- **Mẫu số (`N_eligible`):** tổng số sự kiện thuộc phạm vi đánh giá, bao gồm cả sự kiện tốt và sự kiện xấu theo định nghĩa SLI.

Ví dụ, với availability theo yêu cầu, tử số có thể là số yêu cầu hợp lệ được xử lý thành công; mẫu số là tổng số yêu cầu hợp lệ đã được gửi tới dịch vụ. Tỷ lệ lỗi có thể được tính bằng số yêu cầu hợp lệ thất bại chia cho cùng tổng số yêu cầu hợp lệ.

Trước khi viết truy vấn, cần trả lời rõ:

1. Một sự kiện được tính là một đơn vị nào: HTTP request, giao dịch nghiệp vụ, message, job hay lần chạy theo lịch?
2. Sự kiện nào đủ điều kiện vào mẫu số? Có loại trừ request sai định dạng, health check, synthetic probe hoặc thao tác không thuộc cam kết không?
3. Điều kiện nào làm sự kiện được tính là tốt? Chỉ HTTP 2xx, hay phải hoàn tất nghiệp vụ và đáp ứng giới hạn độ trễ?
4. Retry được tính như request riêng hay được hợp nhất thành một giao dịch logic? Cách tính phải nhất quán giữa tử số và mẫu số.
5. SLI áp dụng cho service nào, region nào, cohort nào và cửa sổ thời gian nào?

Định nghĩa không rõ sẽ dẫn tới truy vấn không thể sửa bằng cú pháp. Ví dụ, nếu tử số đếm giao dịch thanh toán đã hoàn tất còn mẫu số đếm mọi lần gọi API, tỷ lệ đó có thể không phải là tỷ lệ thành công thanh toán mà sản phẩm cam kết.

## 2. Cộng số lượng trước, sau đó mới chia

Khi cần tính tỷ lệ cho nhiều instance, pod hoặc partition, hãy cộng tổng số sự kiện tốt và tổng số sự kiện đủ điều kiện trong phạm vi mong muốn, rồi mới chia:

\[
SLI_{aggregate}=\frac{\sum_i N_{good,i}}{\sum_i N_{eligible,i}}
\]

Không lấy trung bình cộng các tỷ lệ riêng lẻ nếu mỗi thành phần có lưu lượng khác nhau. Trung bình các tỷ lệ cho mỗi instance trọng số như nhau, trong khi SLI toàn dịch vụ cần trọng số theo số sự kiện.

Ví dụ có hai instance:

| Instance | Yêu cầu tốt | Tổng yêu cầu | Tỷ lệ thành công |
| --- | ---: | ---: | ---: |
| A | 1 | 1 | 100% |
| B | 90 | 100 | 90% |

Trung bình cộng hai tỷ lệ là 95%. Nhưng toàn dịch vụ có 91 yêu cầu tốt trên 101 yêu cầu, nên tỷ lệ thực tế là:

\[
\frac{1+90}{1+100}=\frac{91}{101}\approx90.10\%
\]

95% là kết quả sai cho SLI toàn dịch vụ vì instance chỉ có một request đã được cho trọng số ngang với instance có 100 request. Cộng tử số và mẫu số trước khi chia sẽ giữ đúng trọng số theo lưu lượng.

## 3. Giữ cùng phạm vi giữa tử số và mẫu số

Tử số và mẫu số phải được tính trên cùng:

- Cửa sổ thời gian.
- Service và môi trường.
- Region hoặc zone nếu SLI được phân tích theo vùng.
- Cohort hoặc loại giao dịch nếu SLI có phân đoạn người dùng.
- Định nghĩa sự kiện và quy tắc loại trừ.

Nếu muốn SLI theo `service` và `region`, cả tử số lẫn mẫu số phải được tổng hợp theo đúng hai label đó. Nếu tử số được nhóm theo `service, region` còn mẫu số chỉ theo `service`, phép chia có thể không ghép được vector tương ứng hoặc có thể tạo kết quả sai nếu dùng phép ghép không phù hợp.

Trong PromQL, `sum by (...)` giữ lại đúng các label được liệt kê và cộng qua những label khác. Dùng cùng một danh sách label cho cả hai vế:

```promql
sum by (service, region) (
  rate(http_requests_total{outcome="success"}[5m])
)
/
sum by (service, region) (
  rate(http_requests_total[5m])
)
```

Truy vấn minh họa tỷ lệ yêu cầu thành công theo service và region. Metric giả định có một counter `http_requests_total`, trong đó `outcome="success"` xác định yêu cầu tốt và các outcome còn lại nằm trong tổng mẫu số. Cần bảo đảm mọi request đủ điều kiện đều được ghi nhận đúng một lần.

Nếu cần tỷ lệ lỗi, có thể dùng `outcome="error"` ở tử số và cùng counter tổng ở mẫu số. Không nên dùng tổng 5xx làm tử số nếu định nghĩa SLI còn coi timeout, lỗi kết nối hoặc một số lỗi nghiệp vụ khác là thất bại.

## 4. Dùng `rate` và `increase` đúng cách với counter

Counter Prometheus là giá trị tích lũy, thường chỉ tăng và có thể reset khi tiến trình khởi động lại. Khi tính tốc độ sự kiện, áp dụng `rate()` trên từng chuỗi counter trước khi cộng:

```promql
sum by (service, region) (
  rate(http_requests_total{outcome="success"}[5m])
)
```

`rate()` ước lượng số sự kiện mỗi giây trong cửa sổ. Khi tính tỷ lệ, tử số và mẫu số phải dùng cùng cửa sổ và cùng cách biến đổi. Không nên cộng counter của nhiều instance trước rồi mới áp dụng `rate()` vì việc reset ở một instance có thể bị che bởi mức tăng ở instance khác.

Nếu cần số lượng sự kiện trong một cửa sổ, dùng `increase()`:

```promql
sum by (service, region) (
  increase(http_requests_total{outcome="success"}[30m])
)
/
sum by (service, region) (
  increase(http_requests_total[30m])
)
```

`increase()` ước lượng số lần tăng trong khoảng thời gian, có thể trả về số thực do Prometheus ngoại suy ở ranh giới cửa sổ. Điều đó bình thường khi dùng để phân tích counter. Nếu cần số nguyên nghiệp vụ chính xác, nên dựa trên nguồn sự kiện có định nghĩa và xử lý biên thời gian phù hợp.

Không trộn `rate()` ở một vế với `increase()` ở vế còn lại. Dù đôi khi tỷ lệ có thể triệt tiêu hệ số thời gian trong một tình huống cụ thể, cách viết không đồng nhất dễ gây sai khi thay cửa sổ hoặc thêm điều kiện.

## 5. Ví dụ truy vấn tỷ lệ lỗi và ngưỡng số mẫu tối thiểu

Giả sử checkout dùng counter `http_requests_total`, label `outcome="error"` cho request lỗi và mọi request hợp lệ đều được ghi trong counter. Đội vận hành muốn cảnh báo khi tỷ lệ lỗi vượt 5% trong 5 phút, nhưng chỉ đánh giá tỷ lệ khi có ít nhất 100 request:

```promql
(
  sum by (service, region) (
    rate(http_requests_total{
      service="checkout",
      outcome="error"
    }[5m])
  )
  /
  sum by (service, region) (
    rate(http_requests_total{service="checkout"}[5m])
  )
) > 0.05
and on (service, region)
sum by (service, region) (
  increase(http_requests_total{service="checkout"}[5m])
) >= 100
```

Điều kiện bên trái tính tỷ lệ lỗi cho từng cặp service-region. Điều kiện bên phải kiểm tra số request trong cùng cửa sổ. `and on (service, region)` giữ lại kết quả tỷ lệ chỉ ở những cặp có đủ mẫu. Các ngưỡng 5%, 5 phút và 100 request là giá trị minh họa; phải hiệu chỉnh theo SLO, mức traffic và tác động người dùng.

Minimum sample giúp tránh việc một request đơn lẻ làm tỷ lệ lỗi nhảy lên 100% rồi kích hoạt page. Nhưng nếu một giao dịch duy nhất có ý nghĩa sống còn, không được để minimum sample chặn cảnh báo đó. Hãy có rule riêng cho lỗi tuyệt đối quan trọng, synthetic probe hoặc điều kiện tác động nghiệp vụ.

`for: 5m` trong alerting rule là một cơ chế khác: nó yêu cầu biểu thức đúng liên tục trong 5 phút trước khi alert firing. Nó không thay thế minimum sample. Một biểu thức có đủ mẫu và vượt ngưỡng trong thời gian ngắn vẫn có thể không firing nếu điều kiện không duy trì đủ lâu.

## 6. Xử lý mẫu số bằng không hoặc không có chuỗi dữ liệu

Khi không có request, mẫu số bằng 0 và tỷ lệ không xác định. Trong PromQL, phép chia có thể tạo `NaN`, vô cực hoặc không tạo vector tương ứng nếu một vế không có chuỗi. Không được diễn giải kết quả rỗng thành 0% lỗi hoặc 100% thành công.

Hãy phân biệt:

| Trường hợp | Ý nghĩa | Xử lý |
| --- | --- | --- |
| Mẫu số lớn hơn 0 | Có sự kiện đủ điều kiện | Tính tỷ lệ bình thường |
| Mẫu số bằng 0 | Không có sự kiện trong cửa sổ | Trả trạng thái không có mẫu; dùng logic no-traffic nếu có kỳ vọng nhu cầu |
| Mẫu số thấp hơn minimum sample | Có dữ liệu nhưng chưa đủ đại diện | Không kết luận từ tỷ lệ; theo dõi mẫu, probe hoặc lỗi tuyệt đối |
| Mẫu số không có chuỗi | Metric chưa được tạo, mất telemetry hoặc selector không khớp | Kiểm tra instrumentation, scrape, label và pipeline |
| Tử số không có chuỗi nhưng mẫu số có dữ liệu | Có thể không có sự kiện tốt/xấu thuộc label đó, hoặc instrumentation thiếu | Xác nhận semantics; dùng metric được khởi tạo đầy đủ hoặc truy vấn bổ trợ |

Không nên dùng `clamp_min(denominator, 1)` để che mẫu số bằng không trong SLI. Cách đó biến tình trạng không có dữ liệu thành một tỷ lệ có vẻ hợp lệ. Nếu cần loại các cửa sổ không có mẫu, hãy lọc bằng điều kiện denominator lớn hơn 0 hoặc minimum sample và phát cảnh báo dữ liệu/no-traffic riêng.

Ví dụ lọc các nhóm có ít nhất một request mỗi giây trước khi hiển thị tỷ lệ:

```promql
(
  sum by (service, region) (
    rate(http_requests_total{outcome="success"}[5m])
  )
  /
  sum by (service, region) (
    rate(http_requests_total[5m])
  )
)
and on (service, region)
sum by (service, region) (
  rate(http_requests_total[5m])
) > 0
```

Điều kiện này chỉ giữ tỷ lệ ở nhóm có traffic dương. Nó không chứng minh những nhóm bị loại đang khỏe. Cần có cảnh báo riêng nếu traffic bằng 0 trong lúc dịch vụ được kỳ vọng hoạt động, và cảnh báo riêng khi metric bị mất.

## 7. Chọn đúng phạm vi label và tránh cardinality không cần thiết

Các label dùng để nhóm SLI phải phản ánh nơi đội vận hành có thể đưa ra quyết định. Thường có thể nhóm theo `service`, `region`, `environment` hoặc `cohort` nếu từng chiều đó có ý nghĩa với SLO.

Không nên giữ `pod`, `instance`, `request_id`, `user_id` hoặc session ID trong truy vấn SLI tổng thể nếu mục tiêu là đo service-wide. Những label này có thể làm kết quả bị phân mảnh, tăng cardinality và tạo ra hàng nghìn chuỗi cảnh báo. Có thể dùng chúng cho truy vấn điều tra riêng, nhưng alert SLO nên tổng hợp ở cấp trách nhiệm vận hành.

Nếu muốn SLI theo cohort, hãy giữ cohort ở cả hai vế:

```promql
sum by (service, region, cohort) (
  rate(http_requests_total{outcome="success"}[5m])
)
/
sum by (service, region, cohort) (
  rate(http_requests_total[5m])
)
```

Tránh so sánh numerator theo `cohort` với denominator toàn service. Tránh dùng `ignoring()` hoặc `group_left` để ép vector khớp nếu chưa hiểu rõ quan hệ cardinality; cách ghép rộng có thể nhân bản hoặc ghép sai kết quả. Khi vector matching không khớp, hãy kiểm tra label và sửa hai phép tổng hợp để chúng có cùng khóa.

## 8. Tính tỷ lệ thời gian đáp ứng một ngưỡng độ trễ

Không phải mọi SLI tỷ lệ đều là tỷ lệ lỗi. Với histogram Prometheus dạng classic, có thể tính tỷ lệ request có độ trễ không vượt quá một giới hạn bằng số quan sát trong bucket tích lũy chia cho tổng số quan sát.

Ví dụ tỷ lệ request checkout có độ trễ không quá 300 ms:

```promql
sum by (service, region) (
  rate(http_request_duration_seconds_bucket{
    service="checkout",
    le="0.3"
  }[5m])
)
/
sum by (service, region) (
  rate(http_request_duration_seconds_count{
    service="checkout"
  }[5m])
)
```

Bucket `le="0.3"` là số quan sát có giá trị nhỏ hơn hoặc bằng 0,3 giây; `_count` là tổng quan sát. Cả hai phải có cùng phạm vi service-region và cùng cửa sổ. Đây là tỷ lệ request dưới ngưỡng độ trễ, khác với p95. Một SLO có thể được định nghĩa theo một trong hai dạng, nhưng không nên tráo đổi cách diễn giải.

Với native histogram hoặc schema metric khác, cú pháp và cách truy vấn có thể khác. Cần xác nhận loại histogram, đơn vị và label `le` thực tế trước khi dùng rule.

## 9. Từ tỷ lệ SLI tới cảnh báo SLO và error budget burn rate

Giả sử SLO yêu cầu 99,9% request hợp lệ thành công. Tỷ lệ lỗi cho phép là:

\[
E_{allowed}=1-0.999=0.001=0.1\%
\]

Burn rate là tỷ lệ lỗi quan sát được chia cho tỷ lệ lỗi cho phép:

\[
BurnRate=\frac{E_{observed}}{E_{allowed}}
\]

Nếu tỷ lệ lỗi quan sát được là 1%, burn rate bằng 10. Nghĩa là ngân sách lỗi đang bị tiêu thụ nhanh gấp 10 lần tốc độ tương ứng với SLO trong cùng cách đo. Burn rate cao trong một cửa sổ ngắn có thể cần page; burn rate thấp kéo dài có thể dùng cảnh báo warning hoặc ticket.

Ví dụ truy vấn burn rate cho SLO 99,9%, với metric và label giả định:

```promql
(
  sum(rate(http_requests_total{
    service="checkout",
    outcome="error"
  }[5m]))
  /
  sum(rate(http_requests_total{service="checkout"}[5m]))
) / 0.001
```

Truy vấn này chỉ hợp lệ khi tỷ lệ lỗi và SLO cùng định nghĩa request đủ điều kiện, và mẫu số có traffic. Với dịch vụ nhiều vùng, có thể giữ `region` trong cả hai phép `sum by` để đánh giá riêng từng vùng. Cần lọc mẫu số thấp hoặc có một đường cảnh báo độc lập cho no-traffic và missing telemetry.

Trong thực tế, thường dùng nhiều cửa sổ thời gian để cân bằng tốc độ phát hiện và độ tin cậy. Cửa sổ ngắn bắt được sự cố đột ngột; cửa sổ dài xác nhận vấn đề kéo dài. Các cửa sổ phải dùng cùng định nghĩa tử số/mẫu số và cùng phạm vi label. Không nên kết hợp một burn rate toàn service với một burn rate của riêng region mà không nêu rõ logic.

## 10. Những sai lầm thường gặp khi viết truy vấn tỷ lệ

| Sai lầm | Vì sao sai | Cách sửa |
| --- | --- | --- |
| Lấy trung bình các tỷ lệ từng pod | Mỗi pod có traffic khác nhau nhưng bị cho trọng số ngang nhau | Cộng tử số và mẫu số rồi chia |
| Tử số và mẫu số dùng cửa sổ khác nhau | Hai vế đại diện cho hai tập thời gian khác nhau | Dùng cùng cửa sổ và cùng phép biến đổi |
| Nhóm label khác nhau | Vector có thể không ghép được hoặc ghép sai phạm vi | Dùng cùng `by (...)` cho hai vế |
| Dùng `rate(sum(counter))` | Reset counter của instance có thể bị che khuất | Dùng `sum(rate(counter))` |
| Dùng `clamp_min` để tránh chia 0 | Biến mẫu số không hợp lệ thành tỷ lệ có vẻ hợp lệ | Lọc denominator và theo dõi no-data riêng |
| Minimum sample chặn mọi cảnh báo | Có thể bỏ sót một lỗi nghiệp vụ nghiêm trọng | Tạo rule riêng cho lỗi tuyệt đối hoặc probe quan trọng |
| Không định nghĩa retry và request bị loại trừ | Tử số và mẫu số có thể đếm khác đơn vị | Chuẩn hóa semantics trước khi viết query |
| Giữ label cardinality cao | Tạo quá nhiều chuỗi và alert riêng | Tổng hợp ở cấp service/region/cohort cần thiết |
| Dùng tỷ lệ tổng cho mọi vùng | Lỗi cục bộ có thể bị traffic vùng khác che khuất | Theo dõi thêm tỷ lệ theo vùng hoặc cohort quan trọng |

## 11. Kiểm thử truy vấn trước khi bật cảnh báo

Một truy vấn trả về số không có nghĩa là truy vấn đúng. Hãy kiểm thử với dữ liệu đã biết kết quả và bao gồm cả các trường hợp biên.

1. **Một instance:** biết trước số request tốt và tổng request; xác nhận tỷ lệ đúng.
2. **Nhiều instance traffic lệch nhau:** xác nhận truy vấn trả tỷ lệ có trọng số, không phải trung bình tỷ lệ từng instance.
3. **Counter reset:** mô phỏng restart để xác nhận `rate()` vẫn tính đúng khi áp dụng trước phép `sum`.
4. **Không có request:** xác nhận truy vấn không tạo ra một SLI giả như 0% lỗi hoặc 100% thành công.
5. **Thiếu chuỗi tử số:** xác nhận đây là trường hợp được hiểu theo semantics metric, không nhầm với mất instrumentation.
6. **Thiếu chuỗi mẫu số:** xác nhận cảnh báo telemetry hoặc no-data có thể phát hiện khoảng trống.
7. **Label không khớp:** kiểm tra `service`, `region`, `cohort` giữa hai vế và xác nhận kết quả không bị mất hoặc nhân bản.
8. **Traffic thấp:** kiểm tra minimum sample và bảo đảm rule lỗi nghiêm trọng/probe không bị chặn.
9. **Retry và request loại trừ:** xác nhận mỗi sự kiện được tính đúng theo định nghĩa SLI.
10. **Thay đổi cửa sổ:** xác nhận tỷ lệ và ngưỡng cảnh báo vẫn được diễn giải đúng khi đổi từ 5 phút sang 30 phút.

Với Prometheus, có thể dùng `promtool check rules` để kiểm tra cú pháp rule và `promtool test rules` để kiểm thử biểu thức/cảnh báo bằng chuỗi dữ liệu mẫu. Sau khi triển khai, đối chiếu kết quả truy vấn với dashboard, log tổng hợp hoặc nguồn nghiệp vụ độc lập trong một khoảng thời gian đại diện.

## 12. Ví dụ tổng hợp: cảnh báo tỷ lệ lỗi checkout theo region

Giả sử checkout phục vụ hai region. SLO yêu cầu 99,9% request hợp lệ thành công. Metric `http_requests_total` có các label `service`, `region` và `outcome`; `outcome="error"` biểu thị request lỗi theo định nghĩa SLI. Đội vận hành cần phát hiện tỷ lệ lỗi trên 5% trong 5 phút khi có ít nhất 100 request.

Truy vấn thực hiện theo trình tự:

1. Dùng `rate()` trên từng counter để xử lý reset và tính tốc độ trong cùng cửa sổ 5 phút.
2. Cộng tốc độ request lỗi theo `service, region`.
3. Cộng tốc độ tất cả request hợp lệ theo cùng `service, region`.
4. Chia hai tổng để có error ratio có trọng số theo traffic.
5. Tính `increase()` trên tổng request trong cùng cửa sổ và yêu cầu ít nhất 100 mẫu.
6. Giữ label scope giống nhau để `and on (service, region)` ghép đúng hai điều kiện.
7. Kiểm tra riêng trường hợp region không có traffic hoặc mất series; không coi kết quả rỗng là khỏe mạnh.

Nếu region A có 10.000 request và tỷ lệ lỗi 0,1%, còn region B có 100 request và tỷ lệ lỗi 10%, truy vấn theo region sẽ hiển thị hai mức riêng. Một truy vấn tổng toàn checkout có thể bị traffic region A chi phối và che khuất sự cố ở B. Vì vậy, lựa chọn chiều tổng hợp phải bám theo cách đội trực phân vùng trách nhiệm và cách SLO được cam kết.

## 13. Nguyên tắc cần ghi nhớ

- Định nghĩa sự kiện tốt và sự kiện đủ điều kiện trước khi viết truy vấn.
- Tính tỷ lệ bằng tổng tử số chia tổng mẫu số; không lấy trung bình các tỷ lệ instance khi traffic khác nhau.
- Dùng cùng cửa sổ, cùng đơn vị và cùng phạm vi label cho hai vế.
- Với counter, áp dụng `rate()` hoặc `increase()` trên từng chuỗi trước khi tổng hợp.
- Xử lý mẫu số bằng không, thiếu chuỗi và traffic thấp như trạng thái riêng; không biến chúng thành tỷ lệ khỏe mạnh.
- Dùng minimum sample có chủ đích và duy trì đường cảnh báo riêng cho lỗi tuyệt đối quan trọng.
- Chọn `by (...)` theo service, region hoặc cohort mà đội vận hành cần hành động.
- Định nghĩa retry, health check, synthetic probe và loại trừ một cách nhất quán trong SLI.
- Kiểm thử với nhiều instance, counter reset, thiếu dữ liệu, label mismatch và traffic lệch nhau.
- Liên kết error ratio với SLO và burn rate để ngưỡng cảnh báo phản ánh mức tiêu thụ error budget.
