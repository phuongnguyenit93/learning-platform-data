# Áp dụng cảnh báo cho SLO theo thời gian và theo yêu cầu

Trong **DEVOPS_ALERTING_STRATEGY**, cảnh báo theo SLO cần phản ánh cách dịch vụ được đánh giá chất lượng. Có hai mô hình SLI phổ biến: đo tỷ lệ thời gian dịch vụ ở trạng thái tốt và đo tỷ lệ yêu cầu hoặc sự kiện được xử lý tốt. Cả hai đều có thể dùng error budget và burn rate để quyết định khi nào cần đánh thức người trực, nhưng cách đếm, cách đọc dữ liệu và cách xử lý trường hợp ít lưu lượng khác nhau.

Chọn đúng mô hình trước khi viết rule. Nếu SLI đếm thời gian nhưng cảnh báo lại chia theo số request, hoặc SLI đếm request nhưng cảnh báo lại lấy trung bình các phút, cảnh báo có thể không còn đại diện cho SLO đã cam kết.

## 1. Hai cách đo SLO

### SLO theo thời gian (time-based SLO)

SLI theo thời gian đánh giá dịch vụ trong các khoảng thời gian có độ dài cố định, chẳng hạn mỗi 1 phút. Mỗi khoảng được phân loại là **good** hoặc **bad** theo điều kiện đã định nghĩa. SLO là tỷ lệ khoảng thời gian tốt trong kỳ đánh giá.

Ví dụ, một phút được coi là tốt khi endpoint quan trọng có thể phục vụ người dùng và tỷ lệ lỗi trong phút đó không vượt ngưỡng cho phép. Nếu điều kiện không đạt, phút đó được tính là bad. Với các khoảng thời gian có trọng số bằng nhau:

\[
\text{Time good ratio} = \frac{\text{số khoảng thời gian tốt}}{\text{tổng khoảng thời gian hợp lệ}} \times 100\%
\]

Mô hình này phù hợp với cam kết kiểu “dịch vụ sẵn sàng 99,9% thời gian” hoặc “hệ thống xử lý batch đúng hạn trong 99,5% các khoảng đo”. Cần xác định rõ độ dài bucket và điều kiện một bucket là good. Một lần probe thất bại đơn lẻ không nhất thiết làm cả phút thành bad; quy tắc có thể yêu cầu nhiều lần kiểm tra thất bại, nhiều điểm đo cùng xác nhận hoặc một ngưỡng lỗi trong bucket.

Vì mỗi khoảng có trọng số như nhau, một phút lỗi lúc nửa đêm ít traffic vẫn tiêu thụ cùng lượng time-based error budget như một phút lỗi vào giờ cao điểm. Điều đó đúng nếu cam kết thực sự nói về thời gian sẵn sàng. Nếu mục tiêu là đo tỷ lệ trải nghiệm của từng request, hãy dùng request-based SLI.

### SLO theo yêu cầu hoặc sự kiện (request-based SLO)

SLI theo yêu cầu đếm từng request hoặc sự kiện hợp lệ, sau đó phân loại kết quả là good hoặc bad. Một request chỉ được tính một lần theo đơn vị đã chọn. SLO là tỷ lệ request tốt trong kỳ:

\[
\text{Request good ratio} = \frac{\text{số request tốt}}{\text{tổng request hợp lệ}} \times 100\%
\]

Ví dụ, request tốt khi trả về kết quả đúng và hoàn tất trong 300 ms. Request timeout, trả về lỗi thuộc trách nhiệm dịch vụ hoặc vượt ngưỡng độ trễ là bad. Các request ngoài phạm vi đã thống nhất như health check nội bộ có thể được loại khỏi mẫu số.

Mô hình này phù hợp với cam kết kiểu “ít nhất 99,9% request API hợp lệ thành công” hoặc “99% giao dịch hoàn tất trong 2 giây”. Mỗi request có trọng số như nhau, nên thời điểm có traffic cao đóng góp nhiều hơn vào tỷ lệ so với thời điểm có ít traffic.

### So sánh nhanh

| Đặc điểm | SLO theo thời gian | SLO theo request |
|---|---|---|
| Đơn vị đếm | Khoảng thời gian cố định | Request hoặc sự kiện hợp lệ |
| Good/bad | Trạng thái của từng khoảng | Kết quả của từng request/sự kiện |
| Trọng số | Mỗi khoảng thời gian có trọng số bằng nhau | Mỗi request/sự kiện có trọng số bằng nhau |
| Phù hợp với | Availability theo thời gian, lịch chạy batch, dịch vụ phải liên tục sẵn sàng | API, giao dịch, xử lý thông điệp, thao tác người dùng |
| Rủi ro đo lường | Bucket quá thô có thể che giấu gián đoạn ngắn; probe không đại diện cho mọi người dùng | Traffic thấp làm tỷ lệ dao động; retry hoặc đếm trùng làm sai mẫu số |

Không nên chọn mô hình chỉ vì metric hiện có dễ truy vấn. Hãy chọn theo cam kết dịch vụ và hành vi người dùng cần đo.

## 2. Xác định error budget cho từng mô hình

Error budget là phần lỗi được phép trong kỳ SLO. Với mục tiêu good ratio là (S), tỷ lệ bad cho phép là:

\[
\text{Allowed bad ratio} = 1 - S
\]

Trong công thức, (S) được biểu diễn dưới dạng tỷ lệ từ 0 đến 1. Nếu SLO là 99,9%, allowed bad ratio là 0,1% hay 0,001.

Ví dụ với kỳ 30 ngày:

- **Time-based:** 30 ngày có 43.200 phút. SLO 99,9% cho phép tối đa 43,2 phút bad nếu mỗi phút là một bucket hợp lệ.
- **Request-based:** nếu có 10.000.000 request hợp lệ, SLO 99,9% cho phép tối đa 10.000 request bad.

Hai ngân sách này có cùng tỷ lệ cho phép nhưng đơn vị khác nhau. Không thể kết luận 43 phút lỗi tương đương 10.000 request lỗi. Một gián đoạn ngắn trong giờ cao điểm có thể tạo ra rất nhiều request bad nhưng chỉ tiêu thụ ít time budget; một phút lỗi lúc ít traffic có thể tiêu thụ time budget như một phút cao điểm nhưng chỉ tạo ra vài request bad.

Trước khi cấu hình cảnh báo, cần ghi rõ SLO target, kỳ SLO, đơn vị đếm, phạm vi sự kiện và cách loại trừ bảo trì hoặc traffic ngoài phạm vi. Không thay đổi quy tắc loại trừ chỉ để làm cho error budget có vẻ tốt hơn sau khi sự cố đã xảy ra.

## 3. Tính burn rate để biết ngân sách đang cạn nhanh thế nào

Burn rate so sánh tỷ lệ bad quan sát được với tỷ lệ bad cho phép:

\[
\text{Burn rate} = \frac{\text{Observed bad ratio}}{\text{Allowed bad ratio}}
\]

Burn rate bằng 1 nghĩa là dịch vụ đang tiêu thụ error budget đúng tốc độ trung bình cho phép trong kỳ. Burn rate 10 nghĩa là tốc độ tiêu thụ nhanh gấp 10 lần tốc độ đó. Nếu mức burn rate cao kéo dài, error budget sẽ cạn trước khi kết thúc kỳ SLO.

Ví dụ SLO 99,9% có allowed bad ratio là 0,1%. Nếu tỷ lệ bad trong cửa sổ gần nhất là 1,44%:

\[
\text{Burn rate} = \frac{1{,}44\%}{0{,}1\%} = 14{,}4
\]

Với SLO 30 ngày, nếu burn rate 14,4 kéo dài một giờ, phần ngân sách lỗi bị tiêu thụ xấp xỉ:

\[
14{,}4 \times \frac{1}{30 \times 24} = 2\%
\]

Phép tính burn rate giống nhau cho hai mô hình. Khác biệt nằm ở cách tính observed bad ratio: time-based dùng bad time slices chia tổng time slices; request-based dùng bad requests chia tổng request hợp lệ.

## 4. Chọn cửa sổ ngắn và dài để cảnh báo

Một cửa sổ ngắn giúp phát hiện sự cố mới xảy ra. Một cửa sổ dài xác nhận sự cố đủ dai dẳng và có ý nghĩa đối với error budget. Dùng đồng thời hai cửa sổ giúp tránh page do một đỉnh lỗi ngắn, đồng thời không bỏ lỡ tình trạng xấu đang kéo dài.

Với SLO 30 ngày, các cặp ngưỡng burn rate sau là điểm khởi đầu thường dùng:

| Mức tiêu thụ ngân sách tham khảo | Burn rate | Cửa sổ dài | Cửa sổ ngắn tương ứng | Ý nghĩa |
|---|---:|---:|---:|---|
| Khoảng 2% budget trong 1 giờ | 14,4 | 1 giờ | 5 phút | Sự cố rất nhanh, cần page sớm |
| Khoảng 5% budget trong 6 giờ | 6 | 6 giờ | 30 phút | Suy giảm kéo dài, vẫn cần phản ứng trong ca trực |
| Khoảng 10% budget trong 3 ngày | 1 | 3 ngày | 6 giờ | Suy giảm dai dẳng, thường tạo ticket hoặc page tùy mức độ và chính sách trực |

Đây là ngưỡng tham khảo cho kỳ SLO 30 ngày, không phải cấu hình bắt buộc. Nếu kỳ SLO là 7 ngày hoặc 90 ngày, hãy tính lại mức tiêu thụ budget và chọn ngưỡng phù hợp. Cũng cần cân nhắc mức độ quan trọng của luồng nghiệp vụ, khả năng giảm thiểu và mức nhiễu chấp nhận được.

Một điều kiện multi-window thường yêu cầu cả cửa sổ ngắn và dài vượt cùng ngưỡng burn rate. Cửa sổ dài xác nhận ảnh hưởng có ý nghĩa; cửa sổ ngắn bảo đảm sự cố vẫn đang diễn ra. Khi cửa sổ dài vượt ngưỡng nhưng cửa sổ ngắn đã phục hồi, có thể ghi nhận sự cố hoặc tạo ticket để điều tra thay vì tiếp tục page.

## 5. Thiết kế cảnh báo cho SLO theo thời gian

### Xây metric time slice

Chọn bucket cố định, ví dụ một phút, và phát counter cho số bucket tốt/xấu hoặc metric tương đương. Mỗi bucket hợp lệ phải được phân loại đúng một lần. Ví dụ metric:

```text
service_sli_time_slices_total{service="checkout", environment="production", outcome="good"}
service_sli_time_slices_total{service="checkout", environment="production", outcome="bad"}
```

Điều kiện bucket có thể kết hợp synthetic check từ nhiều vùng, tỷ lệ lỗi thực tế hoặc khả năng hoàn thành một tác vụ quan trọng. Ví dụ, một bucket là bad khi ít nhất hai trong ba vùng không thể hoàn tất request kiểm tra tổng hợp, hoặc tỷ lệ lỗi của endpoint vượt ngưỡng đã định trong bucket đó. Hãy ghi rõ logic này để người trực hiểu một phút bad có ý nghĩa gì.

### Tính bad ratio và burn rate

Với counter tăng đơn điệu, có thể tính tỷ lệ bad trong cửa sổ bằng `increase`:

```promql
sum(increase(service_sli_time_slices_total{
  service="checkout", environment="production", outcome="bad"
}[5m]))
/
sum(increase(service_sli_time_slices_total{
  service="checkout", environment="production", outcome=~"good|bad"
}[5m]))
```

Đối với SLO 99,9%, ngưỡng bad ratio ở burn rate 14,4 là 1,44%. Có thể tạo recording rule cho tỷ lệ bad ở nhiều cửa sổ, sau đó dùng alert rule:

```yaml
groups:
- name: checkout-time-slo
  rules:
  - record: service:time_sli_bad_ratio:rate5m
    expr: |
      sum(increase(service_sli_time_slices_total{
        service="checkout", environment="production", outcome="bad"
      }[5m]))
      /
      sum(increase(service_sli_time_slices_total{
        service="checkout", environment="production", outcome=~"good|bad"
      }[5m]))
  - record: service:time_sli_bad_ratio:rate1h
    expr: |
      sum(increase(service_sli_time_slices_total{
        service="checkout", environment="production", outcome="bad"
      }[1h]))
      /
      sum(increase(service_sli_time_slices_total{
        service="checkout", environment="production", outcome=~"good|bad"
      }[1h]))
  - alert: CheckoutTimeSLOBurnRateHigh
    expr: |
      service:time_sli_bad_ratio:rate5m > 0.0144
      and
      service:time_sli_bad_ratio:rate1h > 0.0144
    labels:
      severity: page
      slo_type: time
    annotations:
      summary: "Checkout đang tiêu thụ time-based error budget nhanh"
      runbook_url: "https://runbooks.example.invalid/checkout-slo"
```

Đây là ví dụ minh họa; cần thay metric, label, ngưỡng và địa chỉ runbook theo hệ thống thật. Trong thực tế, nên khởi tạo cả hai chuỗi counter `outcome="good"` và `outcome="bad"` ở giá trị 0 để phép tính vẫn trả về số 0 khi chưa có sự kiện bad. Trước khi dùng cho production, bổ sung điều kiện số bucket tối thiểu để tránh tỷ lệ dựa trên một hoặc hai mẫu, đồng thời tạo cảnh báo riêng cho tình trạng không có dữ liệu. Không để phép chia cho mẫu số bằng 0 bị hiểu thành SLO tốt.

## 6. Thiết kế cảnh báo cho SLO theo request

### Phát counter good và bad

Mỗi request hợp lệ cần tăng đúng một counter. Ví dụ:

```text
service_sli_requests_total{service="checkout", environment="production", outcome="good"}
service_sli_requests_total{service="checkout", environment="production", outcome="bad"}
```

Một request có thể được coi là good khi giao dịch hoàn tất, kết quả đúng và độ trễ không vượt 500 ms. Request timeout, lỗi 5xx hoặc trả về chậm hơn 500 ms là bad. Nếu một request vi phạm nhiều điều kiện, vẫn chỉ đếm một lần vào bad. Request ngoài phạm vi SLO được loại theo quy tắc đã thống nhất.

### Tính bad ratio và burn rate

Tỷ lệ bad theo request trong 5 phút:

```promql
sum(rate(service_sli_requests_total{
  service="checkout", environment="production", outcome="bad"
}[5m]))
/
sum(rate(service_sli_requests_total{
  service="checkout", environment="production", outcome=~"good|bad"
}[5m]))
```

Với SLO 99,9%, điều kiện burn rate 14,4 trên cặp cửa sổ 5 phút/1 giờ cũng tương ứng bad ratio lớn hơn 1,44% trong cả hai cửa sổ:

```yaml
groups:
- name: checkout-request-slo
  rules:
  - record: service:request_sli_bad_ratio:rate5m
    expr: |
      sum(rate(service_sli_requests_total{
        service="checkout", environment="production", outcome="bad"
      }[5m]))
      /
      sum(rate(service_sli_requests_total{
        service="checkout", environment="production", outcome=~"good|bad"
      }[5m]))
  - record: service:request_sli_bad_ratio:rate1h
    expr: |
      sum(rate(service_sli_requests_total{
        service="checkout", environment="production", outcome="bad"
      }[1h]))
      /
      sum(rate(service_sli_requests_total{
        service="checkout", environment="production", outcome=~"good|bad"
      }[1h]))
  - alert: CheckoutRequestSLOBurnRateHigh
    expr: |
      service:request_sli_bad_ratio:rate5m > 0.0144
      and
      service:request_sli_bad_ratio:rate1h > 0.0144
    labels:
      severity: page
      slo_type: request
    annotations:
      summary: "Checkout đang tiêu thụ request-based error budget nhanh"
      runbook_url: "https://runbooks.example.invalid/checkout-slo"
```

Với counter, `rate` phù hợp để tính tỷ lệ tốc độ trong cửa sổ; `increase` cũng có thể dùng khi muốn so sánh số lượng tăng trong cả cửa sổ. Điều quan trọng là tử số và mẫu số phải cùng metric family, cùng bộ lọc service/environment và cùng cửa sổ. Nên khởi tạo cả hai chuỗi counter good/bad ở giá trị 0 để trường hợp chưa có sự kiện bad được biểu diễn bằng tỷ lệ 0 thay vì chuỗi metric bị thiếu. Với traffic rất thấp, không dùng tỷ lệ đơn lẻ làm page nếu chưa có số request tối thiểu hoặc tín hiệu xác nhận khác.

## 7. Xử lý traffic thấp, không có dữ liệu và dữ liệu bất thường

Request-based SLI có thể dao động mạnh khi chỉ có vài request. Ví dụ, một request bad trong tổng hai request tạo tỷ lệ bad 50%, nhưng chưa chắc cho thấy sự cố diện rộng. Có thể áp dụng một hoặc nhiều cách:

- Yêu cầu số request hợp lệ tối thiểu trong cửa sổ trước khi dùng tỷ lệ để page.
- Dùng cửa sổ dài hơn cho dịch vụ có traffic thấp.
- Kết hợp synthetic check từ nhiều vùng để phát hiện dịch vụ không có traffic thật.
- Dùng cảnh báo riêng cho lỗi nghiêm trọng có tác động rõ ràng, chẳng hạn tất cả giao dịch đều timeout.
- Hiển thị số lượng good, bad và total cạnh tỷ lệ để người trực đánh giá quy mô mẫu.

Time-based SLI cũng có rủi ro dữ liệu: nếu job phát time slice dừng chạy, không có bucket mới không có nghĩa là mọi bucket đều good. Cần phân biệt ba trạng thái: bucket good, bucket bad và không có dữ liệu. Không tự động chuyển trạng thái thiếu dữ liệu thành good.

Nên có cảnh báo telemetry riêng cho:

- Counter hoặc exporter ngừng cập nhật.
- Scrape thất bại hoặc target biến mất.
- Tỷ lệ sự kiện chưa phân loại tăng.
- Mẫu số bằng 0 trong khi dịch vụ được kỳ vọng có hoạt động.
- Dữ liệu đến trễ vượt quá độ trễ chấp nhận được của pipeline.

Alert “không có dữ liệu” cần định tuyến phù hợp với đội sở hữu telemetry hoặc nền tảng giám sát. Nếu việc mất telemetry khiến không thể đánh giá tình trạng dịch vụ, mức độ nghiêm trọng có thể cao; tuy nhiên phải nêu rõ đây là lỗi quan sát, không khẳng định dịch vụ chắc chắn đang hỏng.

## 8. Kết hợp cảnh báo SLO với tác động và khả năng hành động

Burn rate cao là tín hiệu về tốc độ tiêu thụ budget, nhưng quyết định page còn phụ thuộc vào tác động và khả năng hành động. Khi thiết kế routing, hãy cân nhắc:

1. **Mức độ ảnh hưởng:** tỷ lệ lỗi, số người dùng hoặc giao dịch bị ảnh hưởng, vùng và luồng nghiệp vụ liên quan.
2. **Tốc độ tiêu thụ budget:** burn rate và phần trăm error budget đã tiêu thụ trong cửa sổ.
3. **Tính liên tục:** cửa sổ ngắn và dài có cùng xác nhận sự cố không.
4. **Khả năng can thiệp:** người trực có hành động giảm thiểu cụ thể hay cần đội khác hỗ trợ.
5. **Chủ sở hữu:** route tới đội chịu trách nhiệm cho service và SLO đó, kèm runbook.

Một mẫu phân loại có thể dùng:

| Điều kiện | Hành động |
|---|---|
| Burn rate rất cao ở cửa sổ ngắn và dài, dịch vụ production, có ảnh hưởng người dùng | Page đội trực ngay |
| Burn rate trung bình kéo dài, chưa có dấu hiệu sự cố cấp bách | Ticket ưu tiên cao hoặc thông báo trong giờ làm việc |
| Burn rate thấp nhưng liên tục tiêu thụ budget | Theo dõi xu hướng, tạo việc cải thiện độ tin cậy |
| Không có telemetry hoặc không đủ mẫu để kết luận | Cảnh báo chất lượng đo lường, điều tra pipeline và xác minh bằng tín hiệu khác |

Không tạo nhiều page riêng cho cùng một sự cố chỉ vì time-based và request-based SLI cùng phản ánh một nguyên nhân. Có thể giữ hai SLI để hiểu hai khía cạnh, nhưng grouping theo service, incident hoặc nguyên nhân giúp người trực nhận một thông báo có đủ ngữ cảnh.

## 9. Ví dụ chọn mô hình và đọc cảnh báo

Giả sử dịch vụ checkout có SLO 99,9% trong 30 ngày.

**Tình huống A – Dịch vụ mất khả năng phục vụ trong một phút giờ cao điểm.** Time-based SLI ghi nhận một phút bad. Request-based SLI ghi nhận hàng nghìn request bad. Nếu cam kết quan trọng là số request người dùng hoàn tất, request-based budget thể hiện tác động rõ hơn. Nếu cam kết là dịch vụ phải sẵn sàng liên tục, time-based budget vẫn ghi nhận một phút mất sẵn sàng.

**Tình huống B – Một phút lỗi vào giờ ít traffic.** Time-based SLI vẫn ghi nhận một phút bad. Request-based SLI có thể chỉ có vài request bad và tỷ lệ tổng thể thay đổi ít. Điều này không tự động có nghĩa sự cố không quan trọng; hãy xem luồng nghiệp vụ, khả năng truy cập của người dùng và synthetic checks.

**Tình huống C – Tỷ lệ request bad tăng 2% trong 5 phút nhưng cửa sổ một giờ vẫn bình thường.** Cửa sổ ngắn đã vượt ngưỡng 1,44%, nhưng cửa sổ dài chưa xác nhận. Nếu rule dùng điều kiện AND hai cửa sổ, page chưa kích hoạt. Hệ thống vẫn có thể hiển thị cảnh báo điều tra mức thấp hoặc dashboard để theo dõi diễn biến.

**Tình huống D – Request-based SLI không có request trong một giờ.** Mẫu số bằng 0 nên không thể kết luận good ratio là 100%. Nếu checkout thường xuyên có traffic, đây có thể là dấu hiệu route hoặc telemetry bị hỏng; kiểm tra synthetic check, gateway và pipeline metric.

## 10. Kiểm thử rule và vận hành sau triển khai

Trước khi bật page production, hãy kiểm tra cả logic đo lường và đường truyền cảnh báo:

- [ ] SLI đúng loại: time-based dùng time slice; request-based dùng request/sự kiện hợp lệ.
- [ ] Mỗi đơn vị chỉ được đếm một lần và được phân loại good/bad theo quy tắc rõ ràng.
- [ ] Tử số, mẫu số, label và cửa sổ cùng phạm vi dịch vụ/môi trường.
- [ ] SLO target và allowed bad ratio khớp với kỳ SLO thực tế.
- [ ] Burn rate và mức tiêu thụ budget được kiểm tra bằng dữ liệu giả lập hoặc truy vấn lịch sử.
- [ ] Cửa sổ ngắn và dài hoạt động đúng như mong đợi; sự cố ngắn không tạo page kéo dài sau khi đã phục hồi.
- [ ] Có điều kiện xử lý traffic thấp, mẫu số bằng 0 và telemetry mất.
- [ ] Alert có severity, service owner, dashboard và runbook.
- [ ] Thông báo đến đúng lịch trực; có kiểm tra xác nhận nhận cảnh báo và escalation khi không phản hồi.
- [ ] Có quy tắc resolve rõ ràng và kiểm tra cảnh báo không bị lặp vô hạn.

Sau khi triển khai, theo dõi số lần page, tỷ lệ page không cần hành động, thời gian xác nhận, thời gian giảm thiểu và phần error budget tiêu thụ. Nếu request-based alert thường xuyên nhiễu khi traffic thấp, điều chỉnh mẫu tối thiểu hoặc cửa sổ. Nếu time-based alert bỏ lỡ gián đoạn ngắn, xem lại độ dài bucket và điều kiện phân loại. Nếu hai mô hình cho kết luận khác nhau, kiểm tra xem đó là khác biệt thực sự về trọng số đo lường hay lỗi instrumentation.

Áp dụng cảnh báo SLO hiệu quả bắt đầu từ việc chọn đúng đơn vị đo. Time-based SLO trả lời dịch vụ tốt trong bao nhiêu thời gian; request-based SLO trả lời bao nhiêu yêu cầu được phục vụ tốt. Khi giữ đúng định nghĩa đó trong phép tính burn rate, cửa sổ cảnh báo và routing, đội trực sẽ nhận được tín hiệu sát với cam kết dịch vụ và có thể hành động kịp thời.
