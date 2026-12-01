# Xử lý dữ liệu ít, dịch vụ mới và giai đoạn làm quen

Ngưỡng cảnh báo dựa trên tỷ lệ thường hoạt động tốt khi có đủ request hoặc sự kiện để tạo mẫu ổn định. Với dịch vụ ít traffic, chỉ một request lỗi cũng có thể làm error ratio tăng lên 100%. Với dịch vụ mới, chưa có lịch sử đủ dài để xác định giờ cao điểm, độ trễ bình thường hoặc mức biến động theo ngày. Nếu áp dụng một baseline tự học ngay từ ngày đầu, hệ thống có thể cảnh báo liên tục hoặc học nhầm một giai đoạn lỗi thành trạng thái bình thường.

Trong **DEVOPS_ALERTING_STRATEGY**, ngưỡng thích nghi phải hỗ trợ quyết định vận hành mà vẫn giữ cam kết SLO và mức ảnh hưởng tới người dùng. Bài học này hướng dẫn xử lý mẫu nhỏ, thiết lập ngưỡng ban đầu cho dịch vụ mới, thu thập dữ liệu trong giai đoạn làm quen và chỉ kích hoạt adaptive threshold khi baseline đủ tin cậy.

## 1. Vì sao dữ liệu ít làm tỷ lệ dễ dao động?

Giả sử một API nhận 4 request trong 15 phút và có 1 request lỗi. Error ratio là 25%. Nếu có 4.000 request và 1 request lỗi, error ratio chỉ là 0,025%. Tỷ lệ đầu tiên lớn hơn nhiều nhưng độ chắc chắn thống kê thấp hơn vì mẫu chỉ có 4 quan sát.

| Request đủ điều kiện | Request lỗi | Error ratio | Cách diễn giải |
|---:|---:|---:|---|
| 4 | 1 | 25% | Mẫu rất nhỏ; cần xem số lỗi và mức độ của thao tác |
| 20 | 1 | 5% | Tỷ lệ vẫn nhạy với một quan sát |
| 1.000 | 10 | 1% | Mẫu lớn hơn, tỷ lệ có ý nghĩa ổn định hơn |
| 4.000 | 1 | 0,025% | Một lỗi đơn lẻ có ảnh hưởng nhỏ tới tỷ lệ tổng |

Không thể kết luận chỉ từ tỷ lệ. Cần xem đồng thời:

- Số request đủ điều kiện trong cửa sổ.
- Số request lỗi tuyệt đối.
- Tác động của từng loại lỗi tới người dùng.
- Mức độ quan trọng của route hoặc thao tác.
- Độ dài cửa sổ và thời gian lỗi kéo dài.
- Bằng chứng độc lập như synthetic check, business event và dependency health.

Một thao tác thanh toán có thể rất quan trọng dù chỉ có vài request mỗi giờ. Không được bỏ qua lỗi của nó chỉ vì volume thấp.

## 2. Phân biệt ngưỡng bảo vệ và ngưỡng học từ dữ liệu

Một hệ thống alerting tốt có hai nhóm điều kiện:

**Ngưỡng bảo vệ (guardrail)** được định nghĩa từ hợp đồng dịch vụ, SLO, giới hạn kỹ thuật hoặc rủi ro nghiệp vụ. Chúng hoạt động ngay cả khi chưa có lịch sử.

**Ngưỡng thích nghi (adaptive threshold)** được ước lượng từ dữ liệu quan sát, chẳng hạn latency baseline theo giờ, số lượng job bình thường hoặc độ trễ xử lý theo ngày trong tuần. Chúng chỉ nên hoạt động khi có đủ dữ liệu đại diện.

| Loại ngưỡng | Nguồn | Khi nào dùng | Ví dụ |
|---|---|---|---|
| SLO guardrail | Cam kết với người dùng | Ngay từ ngày đầu | Error budget burn vượt mức đã định |
| Hard safety limit | Giới hạn kỹ thuật/nghiệp vụ | Ngay từ ngày đầu | Queue age vượt deadline tối đa |
| Synthetic guardrail | Hành trình kiểm thử có kiểm soát | Ngay từ ngày đầu nếu probe đáng tin cậy | Đăng nhập thử thất bại liên tiếp từ nhiều lần kiểm tra |
| Static provisional threshold | Thiết kế và đánh giá ban đầu | Khi chưa đủ baseline | p95 latency vượt giới hạn khởi điểm đã được owner duyệt |
| Adaptive threshold | Baseline lịch sử đủ đại diện | Sau giai đoạn làm quen | Latency cao hơn dải bình thường theo khung giờ |

Không để adaptive threshold thay thế SLO hoặc hard limit. Nếu latency tăng dần trong nhiều ngày, baseline thích nghi có thể dịch lên theo và khiến một sự suy giảm kéo dài bị xem là bình thường. Guardrail cố định giữ giới hạn chất lượng tối thiểu.

## 3. Cách xử lý error ratio khi volume thấp

Với dữ liệu ít, hãy giữ cả tỷ lệ lẫn số lượng:

1. Tính error ratio trên logical request đủ điều kiện.
2. Tính số request lỗi tuyệt đối trong cùng cửa sổ.
3. Chỉ dùng ratio alert khi mẫu số đạt mức tối thiểu đã chọn.
4. Tạo nhánh riêng cho lỗi nghiêm trọng hoặc số lỗi tuyệt đối.
5. Dùng synthetic check cho dịch vụ có traffic không đều.
6. Tăng cửa sổ quan sát khi phù hợp, nhưng không làm chậm phản ứng vượt quá mục tiêu.

### Volume gate

Volume gate ngăn tỷ lệ từ mẫu quá nhỏ tự động tạo page. Ví dụ, chỉ đánh giá error ratio khi có ít nhất 30 request trong 10 phút:

~~~promql
(
  sum by (service, route) (
    increase(api_user_requests_total{
      traffic="user",
      result="bad"
    }[10m])
  )
  /
  clamp_min(
    sum by (service, route) (
      increase(api_user_requests_total{
        traffic="user"
      }[10m])
    ),
    1
  )
) > 0.05
and on (service, route)
sum by (service, route) (
  increase(api_user_requests_total{
    traffic="user"
  }[10m])
) >= 30
~~~

Trong ví dụ, alert chỉ xét error ratio trên 5% khi có ít nhất 30 request trong 10 phút. Các con số là giá trị minh họa, phải điều chỉnh theo SLO, tần suất request và mức tác động. Mẫu số được chặn tối thiểu để tránh phép chia cho 0; volume gate vẫn là điều kiện riêng.

Volume gate chỉ áp dụng cho ratio alert. Nó không được vô hiệu hóa cảnh báo lỗi nghiêm trọng, lỗi giao dịch quan trọng hoặc synthetic check. Nếu dịch vụ thường chỉ nhận 5 request mỗi giờ, ngưỡng 30 request trong 10 phút sẽ không bao giờ đạt và rule ratio này không phù hợp.

### Cảnh báo theo số lỗi tuyệt đối

Với một số thao tác, số lỗi tuyệt đối hữu ích hơn tỷ lệ. Ví dụ, có ít nhất 2 lần thất bại trong một thao tác quan trọng trong 15 phút:

~~~promql
sum by (service, operation) (
  increase(api_user_requests_total{
    operation="create-payment",
    result="bad",
    traffic="user"
  }[15m])
) >= 2
~~~

Ngưỡng này vẫn cần thời gian duy trì, phân loại lỗi và đánh giá nghiệp vụ phù hợp. Một lỗi duy nhất có thể cần cảnh báo ngay nếu nó biểu thị mất dữ liệu hoặc giao dịch sai; lỗi validation do client gửi dữ liệu không hợp lệ có thể không phải availability failure.

### Dùng cửa sổ dài hơn một cách có chủ đích

Với traffic thấp, cửa sổ 5 phút có thể chỉ chứa một vài request. Cửa sổ 30 phút hoặc 1 giờ tạo mẫu lớn hơn nhưng làm tăng độ trễ phát hiện. Hãy chọn cửa sổ dựa trên:

- Thời gian tối đa người dùng có thể chấp nhận lỗi trước khi được hỗ trợ.
- Tần suất request bình thường.
- SLO và tốc độ tiêu thụ error budget.
- Mức nghiêm trọng của thao tác.

Không kéo dài cửa sổ chỉ để làm tỷ lệ đẹp hơn. Có thể dùng cửa sổ dài cho xu hướng và cửa sổ ngắn cho tín hiệu tức thời, rồi kết hợp với synthetic check hoặc số lỗi tuyệt đối.

## 4. Hiểu độ bất định của mẫu nhỏ

Một tỷ lệ quan sát từ ít request có độ bất định lớn. Ví dụ 0 lỗi trong 3 request không chứng minh tỷ lệ lỗi thật bằng 0. Tương tự, 1 lỗi trong 2 request chưa đủ để kết luận toàn bộ dịch vụ đang có error ratio 50%.

### Khoảng tin cậy Wilson

Với một tỷ lệ nhị phân, khoảng tin cậy Wilson thường ổn định hơn xấp xỉ chuẩn đơn giản khi mẫu nhỏ hoặc tỷ lệ gần 0/1. Gọi:

- n là số request đủ điều kiện.
- x là số request lỗi.
- p = x/n là error ratio quan sát.
- z là hệ số theo mức tin cậy; với 95%, z xấp xỉ 1,96.

Tâm và nửa độ rộng của khoảng Wilson:

\[
C = \frac{p + z^2/(2n)}{1 + z^2/n}
\]

\[
H = \frac{z\sqrt{p(1-p)/n + z^2/(4n^2)}}{1 + z^2/n}
\]

Khoảng ước lượng là [C-H, C+H]. Khi n nhỏ, khoảng rộng. Nếu muốn page vì error ratio vượt ngưỡng, có thể yêu cầu cận dưới của khoảng tin cậy vượt ngưỡng, đồng thời giữ các guardrail cho lỗi nghiêm trọng.

Wilson không phải lý do để trì hoãn phản ứng trước một sự cố có tác động rõ ràng. Đây là công cụ diễn giải độ chắc chắn của tỷ lệ, không thay thế severity, SLO hoặc đánh giá nghiệp vụ.

### Ví dụ mẫu nhỏ

Giả sử quan sát 1 lỗi trong 4 request. Error ratio quan sát là 25%, nhưng khoảng tin cậy 95% Wilson rất rộng. Không nên xem 25% là ước lượng ổn định của tỷ lệ lỗi dài hạn. Cần xem thêm số lỗi, route, synthetic check và các lần quan sát kế tiếp.

Với một API ít traffic, có thể hiển thị cả số liệu dạng “1/4 request lỗi” thay vì chỉ “25%”. Cách trình bày này giúp người trực hiểu quy mô mẫu.

## 5. Dùng synthetic check cho dịch vụ ít traffic

Synthetic check chủ động gửi request kiểm thử theo lịch, không phụ thuộc người dùng có phát sinh traffic hay không. Nó đặc biệt hữu ích khi:

- Dịch vụ mới chưa có người dùng thường xuyên.
- API chỉ được gọi vài lần mỗi giờ.
- Một thao tác có mức độ quan trọng cao nhưng ít phát sinh.
- Cần kiểm tra đường đi từ nhiều region hoặc network vantage point.
- Muốn phát hiện lỗi trước khi có request thật.

Một synthetic check tốt cần đại diện cho hành trình có ý nghĩa: xác thực, gọi API quan trọng, kiểm tra kết quả và dọn dữ liệu thử nếu có. Chỉ ping một endpoint tĩnh có thể bỏ qua database, queue, quyền truy cập hoặc phụ thuộc thiết yếu.

### Không trộn synthetic với real-user SLI

Synthetic traffic cần được gắn nhãn riêng và loại khỏi mẫu số SLI real-user nếu cam kết đang đo yêu cầu thật. Có thể định nghĩa một SLI riêng cho synthetic journey. Hai tín hiệu được hiển thị cạnh nhau:

| Real-user request | Synthetic journey | Diễn giải có thể xảy ra |
|---|---|---|
| Không có traffic | Thành công | Không có nhu cầu hoặc traffic thấp; đường kiểm thử vẫn tốt |
| Có traffic, lỗi tăng | Thất bại | Bằng chứng mạnh về sự cố dịch vụ |
| Không có traffic | Thất bại | Có thể có outage trước khi người dùng thử; cần xác minh từ nhiều vantage point |
| Có traffic, thành công | Thất bại | Có thể lỗi riêng tài khoản, region, đường đi hoặc cấu hình synthetic |

Một probe đơn lẻ thất bại có thể do chính probe hoặc mạng của điểm kiểm tra. Với page, cân nhắc nhiều lần liên tiếp, nhiều vantage point hoặc một tín hiệu độc lập xác nhận. Tuy nhiên, không yêu cầu quorum quá cao nếu một vùng người dùng quan trọng thực sự đang bị ảnh hưởng.

## 6. Dịch vụ mới: không có baseline không có nghĩa là không thể cảnh báo

Khi dịch vụ mới ra mắt, dữ liệu lịch sử có thể chưa đủ để học:

- Phân bố latency theo giờ và ngày trong tuần.
- Tần suất request và mức biến động bình thường.
- Tỷ lệ retry hoặc timeout ổn định.
- Tốc độ tăng queue và thời gian xử lý.
- Số lượng lỗi validation hoặc business rejection hợp lệ.

Không nên tạo adaptive threshold từ vài giờ đầu rồi tự động paging theo nó. Hãy bắt đầu với guardrail tĩnh được suy ra từ hợp đồng API, SLO, load test, capacity model và rủi ro nghiệp vụ.

### Bộ tín hiệu tối thiểu khi ra mắt

- Synthetic journey cho thao tác quan trọng.
- Availability và latency theo request thật ở edge.
- Error count tuyệt đối và error ratio có volume gate.
- Dependency health cho database, cache, queue và identity.
- Queue age hoặc processing lag nếu có tác vụ nền.
- Saturation như CPU, memory, connection pool và worker concurrency.
- Business outcome, ví dụ số giao dịch hoàn tất hoặc đơn được tạo.
- Telemetry health để phát hiện metric/exporter bị mất.

Các guardrail này có thể phát hiện sự cố trước khi baseline thích nghi được bật. Đội cần xác định owner, route và runbook ngay từ giai đoạn đầu.

## 7. Giai đoạn làm quen và vòng đời baseline

Một quy trình staged rollout giúp thu thập dữ liệu mà không trao quyền tự điều chỉnh ngưỡng quá sớm.

| Giai đoạn | Mục tiêu | Hành vi cảnh báo |
|---|---|---|
| 0. Thiết kế trước launch | Xác định SLO, guardrail, metric, owner và runbook | Guardrail tĩnh được bật trong môi trường kiểm thử/canary |
| 1. Shadow / observe | Thu thập dữ liệu đại diện, tính ngưỡng ứng viên | Adaptive threshold chỉ ghi nhận hoặc gửi warning cho owner |
| 2. Review | Kiểm tra false positive, false negative, lịch và mùa vụ | Owner phê duyệt ngưỡng; guardrail vẫn hoạt động |
| 3. Limited enforcement | Bật adaptive alert cho một route, region hoặc nhóm traffic | Paging có giới hạn phạm vi và theo dõi chặt |
| 4. Stable operation | Mở rộng sau khi xác nhận chất lượng | Adaptive alert kết hợp SLO và hard guardrail |
| 5. Periodic recalibration | Rà soát drift, release và thay đổi traffic | Cập nhật có kiểm soát, lưu phiên bản và khả năng rollback |

Thời lượng mỗi giai đoạn phụ thuộc chu kỳ traffic. Một dịch vụ B2B chỉ hoạt động ngày làm việc cần dữ liệu qua nhiều ngày làm việc; một dịch vụ thương mại cần quan sát cuối tuần hoặc mùa cao điểm. Không có số ngày cố định phù hợp với mọi dịch vụ.

### Tiêu chí để baseline được xem là đủ tin cậy

Trước khi bật adaptive paging, hãy kiểm tra:

- Có đủ mẫu trong từng phân đoạn mà rule sẽ đánh giá.
- Dữ liệu bao phủ chu kỳ hoạt động đại diện.
- Không bị chi phối bởi launch test, load test hoặc chiến dịch bất thường.
- Các giai đoạn outage và degradation đã được gắn nhãn hoặc loại khỏi baseline.
- Metric không bị mất mẫu hoặc thay đổi semantics giữa chừng.
- Ngưỡng ứng viên được so sánh với SLO và hard limits.
- Owner đã review các ví dụ alert và xác nhận hành động.

Nếu baseline không đạt các điều kiện này, tiếp tục dùng guardrail tĩnh và synthetic checks. Không ép một mô hình chưa đủ dữ liệu đưa ra quyết định page.

## 8. Xây baseline bền vững cho dữ liệu ít

Khi đã có dữ liệu đại diện, chọn phương pháp ít nhạy với outlier. Trung bình và độ lệch chuẩn có thể bị kéo lệch bởi một outage hoặc một chiến dịch đột biến.

### Median và MAD

Median là trung vị của phân bố. MAD (median absolute deviation) là trung vị của khoảng cách tuyệt đối giữa từng quan sát và median:

\[
MAD = median(|x_i - median(x)|)
\]

Một ngưỡng trên minh họa có thể là:

\[
T = median(x) + k \times 1.4826 \times MAD
\]

Hệ số 1.4826 thường dùng để quy đổi MAD thành ước lượng độ lệch chuẩn tương đương khi dữ liệu gần phân phối chuẩn. Hệ số k phải được chọn và kiểm thử theo mục tiêu false positive/false negative. Với phân bố lệch hoặc nhiều zero, cần kiểm tra trên dữ liệu thực thay vì mặc định công thức này luôn phù hợp.

Median/MAD hữu ích cho latency, queue age hoặc job duration theo các nhóm thời gian tương đồng. Với count có xu hướng tăng theo traffic, nên chuẩn hóa theo request volume hoặc so sánh cùng khung giờ.

### Percentile và dải dự báo

Với latency, percentile như p50, p95 và p99 thường dễ diễn giải hơn trung bình. Có thể học dải p95 theo giờ trong ngày hoặc ngày trong tuần, nhưng phải có đủ mẫu ở từng bucket. Nếu bucket chỉ có vài quan sát, hãy gộp nhóm thời gian hoặc quay về guardrail tĩnh.

Một adaptive threshold nên lưu:

- Phương pháp và phiên bản baseline.
- Khoảng dữ liệu dùng để huấn luyện.
- Các khoảng bị loại trừ và lý do.
- Số lượng mẫu theo từng bucket.
- Ngưỡng dưới/trên và confidence hoặc độ bất định.
- Thời điểm tính lại và người phê duyệt.

## 9. Xử lý mùa vụ và thay đổi traffic

Một baseline toàn thời gian có thể báo sai nếu dịch vụ có chu kỳ rõ:

- Traffic giờ làm việc khác ban đêm.
- Cuối tuần khác ngày thường.
- Chiến dịch bán hàng làm tăng request và queue.
- Cuối tháng có batch lớn.
- Một region có múi giờ hoặc lịch vận hành riêng.

Hãy so sánh các bucket tương đồng: cùng giờ trong ngày, cùng ngày trong tuần, cùng region hoặc cùng loại traffic. Không phân đoạn quá nhiều đến mức mỗi bucket không còn đủ mẫu.

### Dùng baseline theo ngữ cảnh

| Metric | Ngữ cảnh nên cân nhắc |
|---|---|
| Request rate | Giờ trong ngày, ngày trong tuần, chiến dịch |
| Latency | Route, region, request class, payload class |
| Queue age | Loại queue, lịch consumer, thời điểm batch |
| Job duration | Kích thước input, loại partition, lịch chạy |
| Error ratio | Operation, client class, region và volume |

Nếu traffic tăng gấp 10 lần, queue depth tăng có thể là bình thường nhưng queue age vẫn có thể đạt SLO. Vì vậy, metric tuyệt đối và metric phản ánh trải nghiệm cần được đọc cùng nhau.

## 10. Ngăn baseline học nhầm sự cố

Đây là rủi ro lớn nhất của ngưỡng thích nghi: nếu dữ liệu bất thường được đưa vào tập học, baseline sẽ dịch theo sự cố.

Các giai đoạn nên loại hoặc gắn nhãn:

- Incident đang mở hoặc thời gian recovery.
- Deploy, migration hoặc thay đổi cấu hình có tác động lớn.
- Load test, benchmark và traffic thử nghiệm.
- Maintenance window đã phê duyệt.
- Sự kiện nghiệp vụ bất thường được xác nhận.
- Khoảng thời gian metric bị thiếu hoặc exporter lỗi.

Không tự động loại mọi spike chỉ vì nó cao. Spike có thể là sự kiện người dùng thật và cần được giữ lại để đánh giá. Quy tắc loại trừ cần có lý do, thời gian, owner và audit trail.

### Freeze baseline khi có sự cố

Khi alert guardrail hoặc incident đang active:

1. Đóng băng cập nhật baseline cho metric và phạm vi liên quan.
2. Tiếp tục tính và hiển thị adaptive threshold để so sánh, nhưng không học dữ liệu sự cố.
3. Gắn nhãn khoảng thời gian incident.
4. Chỉ mở lại việc học sau khi dịch vụ ổn định và owner xác nhận.
5. Đánh giá có cần huấn luyện lại bằng dữ liệu đã làm sạch hay không.

Nếu mô hình tự cập nhật liên tục mà không có cơ chế freeze, một outage kéo dài có thể trở thành baseline mới.

## 11. Ví dụ PromQL cho dịch vụ mới và low-volume

PromQL không tự xây dựng một baseline thống kê phức tạp từ dữ liệu thô theo mọi mùa vụ. Tuy nhiên, có thể dùng rule rõ ràng để giữ guardrail và kiểm tra volume.

### Guardrail theo số lỗi tuyệt đối

~~~promql
sum by (service, operation) (
  increase(api_user_requests_total{
    service="new-checkout",
    traffic="user",
    result="bad"
  }[15m])
) >= 2
~~~

Đây là ví dụ phát hiện ít nhất hai lỗi trong 15 phút. Điều chỉnh theo loại lỗi và hậu quả nghiệp vụ; không dùng cùng một ngưỡng cho validation error và mất giao dịch.

### Tỷ lệ lỗi chỉ khi đủ mẫu

~~~promql
(
  sum by (service) (
    increase(api_user_requests_total{
      service="new-checkout",
      traffic="user",
      result="bad"
    }[30m])
  )
  /
  clamp_min(
    sum by (service) (
      increase(api_user_requests_total{
        service="new-checkout",
        traffic="user"
      }[30m])
    ),
    1
  )
) > 0.03
and on (service)
sum by (service) (
  increase(api_user_requests_total{
    service="new-checkout",
    traffic="user"
  }[30m])
) >= 50
~~~

Ví dụ chỉ xét error ratio trên 3% khi có ít nhất 50 request trong 30 phút. Nếu dịch vụ không đạt volume này trong giờ bình thường, rule ratio không phải cơ chế bảo vệ chính.

### Phát hiện synthetic journey thất bại

Giả sử metric `synthetic_check_success` có giá trị 1 khi kiểm tra thành công và 0 khi thất bại, được scrape mỗi phút:

~~~promql
min_over_time(
  synthetic_check_success{
    service="new-checkout",
    journey="create-order",
    region="ap-southeast-1"
  }[5m]
) == 0
~~~

Điều kiện này phát hiện ít nhất một lần thất bại trong 5 phút. Nếu muốn yêu cầu nhiều lần thất bại liên tiếp, cần thiết kế metric hoặc rule thể hiện số lần kiểm tra và trạng thái liên tiếp; không suy diễn “liên tiếp” chỉ từ một mẫu bằng 0 trong cửa sổ.

## 12. Ví dụ quy trình adaptive threshold cho dịch vụ mới

Giả sử một API tạo đơn hàng mới được mở cho 5% traffic production:

**Trước khi mở traffic**

- Xác định SLO availability và latency.
- Tạo synthetic journey cho tra cứu và tạo đơn.
- Định nghĩa request tốt/xấu và loại traffic thử nghiệm.
- Thiết lập hard guardrail cho lỗi thanh toán, timeout và queue age.
- Xác nhận owner, route, dashboard và runbook.

**Trong giai đoạn 5% traffic**

- Thu thập request count, error count, latency và business outcome.
- So sánh metric edge với log và event tạo đơn.
- Chạy adaptive calculation ở shadow mode.
- Ghi nhận số mẫu, confidence và ngưỡng đề xuất.
- Không tự động nới SLO hoặc hard guardrail.

**Khi tăng lên 25% và 50%**

- Kiểm tra baseline có thay đổi do traffic mix hay không.
- Đánh giá riêng route, region và client class nếu đủ mẫu.
- Theo dõi queue age, retry và dependency saturation.
- Bật adaptive warning trước; chỉ bật page sau khi owner review.
- Giữ khả năng quay về ngưỡng tĩnh nếu mô hình gây nhiễu.

**Khi dịch vụ ổn định**

- Đánh giá baseline qua các chu kỳ ngày/tuần phù hợp.
- Loại các incident và test window đã xác nhận.
- So sánh adaptive alert với SLO burn-rate alert.
- Định kỳ xem lại false positive, false negative và ngưỡng.

Tăng traffic không tự động có nghĩa baseline đã ổn định. Traffic mới có thể đến từ nhóm người dùng, payload hoặc region khác với giai đoạn đầu.

## 13. Chọn hành vi alert trong giai đoạn làm quen

Một cách triển khai an toàn là phân cấp hành vi:

| Tín hiệu | Giai đoạn shadow | Giai đoạn limited enforcement | Giai đoạn stable |
|---|---|---|---|
| SLO burn nhanh | Page theo policy | Page theo policy | Page theo policy |
| Hard safety limit | Page hoặc incident | Page hoặc incident | Page hoặc incident |
| Synthetic journey quan trọng | Warning/page theo rủi ro | Page khi điều kiện xác nhận đạt | Page theo policy |
| Adaptive threshold chưa đủ mẫu | Chỉ ghi nhận | Không paging | Không áp dụng cho bucket thiếu mẫu |
| Adaptive threshold đủ mẫu | Ghi nhận ứng viên | Warning hoặc page có giới hạn | Bật theo policy đã duyệt |
| Telemetry missing | Cảnh báo riêng | Cảnh báo riêng | Cảnh báo riêng |

Shadow mode không có nghĩa tắt toàn bộ cảnh báo. Nó chỉ áp dụng cho ngưỡng học từ dữ liệu; SLO guardrail, safety limit và telemetry health vẫn hoạt động.

## 14. Đánh giá chất lượng ngưỡng thích nghi

Không đánh giá mô hình chỉ bằng việc nó tạo ra ít alert hơn. Cần xem khả năng phát hiện sự cố và chi phí vận hành.

Các chỉ số nên theo dõi:

- **False positive rate:** tỷ lệ alert không cần hành động sau khi được xác minh.
- **False negative:** sự cố đã xảy ra nhưng adaptive rule không phát hiện.
- **Detection delay:** thời gian từ khi tác động bắt đầu tới khi alert phát.
- **Alert volume:** số alert theo service, route và thời gian.
- **Baseline coverage:** tỷ lệ bucket có đủ mẫu đại diện.
- **Threshold drift:** ngưỡng thay đổi bao nhiêu qua các lần huấn luyện.
- **Suppression/guardrail overlap:** số lần guardrail phát hiện sự cố mà adaptive threshold bỏ qua.
- **Operator feedback:** owner đánh giá alert có hành động được hay không.

Nên replay rule trên dữ liệu lịch sử có incident đã biết. So sánh kết quả adaptive threshold với guardrail và SLO alert. Một rule tốt cần phát hiện sự cố quan trọng trong thời gian chấp nhận được mà không paging liên tục khi traffic biến động bình thường.

## 15. Các lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Dùng ratio khi chỉ có vài request | Tỷ lệ dao động mạnh | Kết hợp volume gate, absolute count và synthetic |
| Xem 0 lỗi trong mẫu nhỏ là khỏe | Bỏ qua độ bất định | Hiển thị số mẫu và khoảng tin cậy |
| Học baseline ngay sau launch | Ngưỡng phản ánh traffic chưa đại diện | Dùng shadow mode và staged rollout |
| Cho mô hình tự học trong outage | Sự cố bị học thành bình thường | Freeze baseline khi incident hoặc guardrail active |
| Dùng một baseline cho mọi giờ | Báo sai theo mùa vụ | Phân đoạn theo chu kỳ nếu đủ mẫu |
| Chia quá nhiều bucket | Mỗi bucket quá ít dữ liệu | Gộp nhóm hoặc dùng guardrail tĩnh |
| Tự động nới threshold khi traffic tăng | SLO bị suy yếu theo baseline | Giữ SLO và hard limit độc lập |
| Bỏ qua dịch vụ ít traffic | Lỗi nghiêm trọng không được phát hiện | Synthetic, business event và absolute error alert |
| Bật paging ngay sau shadow ngắn | False positive và mất niềm tin | Review mẫu, lịch, incident và hành động trước khi enforcement |
| Chỉ tối ưu số alert | Tăng false negative | Đánh giá cả detection delay và sự cố bị bỏ sót |

## 16. Checklist trước khi bật adaptive paging

### Dữ liệu và baseline

- [ ] Metric có semantics ổn định và đúng ranh giới đo.
- [ ] Có số lượng mẫu tối thiểu cho từng bucket.
- [ ] Dữ liệu bao phủ chu kỳ hoạt động đại diện.
- [ ] Traffic test, incident và telemetry gap được gắn nhãn.
- [ ] Có cơ chế freeze và phê duyệt khi cập nhật baseline.
- [ ] Có phiên bản, thời gian huấn luyện và khả năng rollback.

### Guardrail và low-volume

- [ ] SLO và hard safety limits vẫn hoạt động độc lập.
- [ ] Ratio alert có volume gate phù hợp.
- [ ] Có absolute error alert cho thao tác quan trọng.
- [ ] Synthetic check bao phủ hành trình ít traffic.
- [ ] No traffic được phân biệt với telemetry missing.
- [ ] Mẫu nhỏ được hiển thị cùng số lượng, không chỉ phần trăm.

### Vận hành

- [ ] Shadow mode đã được review bởi owner.
- [ ] Alert có route, dashboard và runbook.
- [ ] Có kiểm thử bằng incident lịch sử hoặc dữ liệu replay.
- [ ] Có giới hạn phạm vi khi bật enforcement lần đầu.
- [ ] Theo dõi false positive, false negative và detection delay.
- [ ] Có quy trình quay lại guardrail tĩnh nếu baseline không đáng tin.

## 17. Bài tập tự kiểm tra

Một API mới có SLO availability 99,9% và hiện chỉ nhận 8 request trong 30 phút. Có 2 request lỗi. Synthetic journey chạy mỗi phút và 5 lần gần nhất đều thành công. Adaptive baseline được huấn luyện từ 2 ngày đầu, trong đó có một lần database outage kéo dài 40 phút.

**Câu hỏi 1:** Có nên page chỉ vì error ratio là 25% không?

**Đáp án gợi ý:** Không nên dùng riêng tỷ lệ từ 8 request làm kết luận ổn định. Cần xem loại lỗi, số lỗi tuyệt đối, tác động thao tác, SLO guardrail và synthetic signal. Nếu hai lỗi là giao dịch quan trọng, có thể cần page theo absolute/business-impact rule.

**Câu hỏi 2:** Có thể kết luận dịch vụ hoàn toàn khỏe vì 5 synthetic check thành công không?

**Đáp án gợi ý:** Không. Synthetic chỉ đại diện cho hành trình, tài khoản và vị trí kiểm tra. Cần đối chiếu real-user telemetry, region và các thao tác khác.

**Câu hỏi 3:** Có nên dùng baseline hai ngày để bật adaptive paging không?

**Đáp án gợi ý:** Chưa. Hai ngày thường chưa bao phủ chu kỳ tuần hoặc biến động đại diện; còn chứa một outage. Tiếp tục shadow mode, loại khoảng incident khỏi baseline và giữ guardrail tĩnh.

**Câu hỏi 4:** Nếu adaptive threshold tăng sau outage, phải làm gì?

**Đáp án gợi ý:** Freeze baseline, gắn nhãn khoảng outage, tính lại từ dữ liệu sạch và review thay đổi với owner. Không tự động chấp nhận ngưỡng mới.

**Câu hỏi 5:** Khi nào có thể bật adaptive paging?

**Đáp án gợi ý:** Khi baseline có đủ mẫu và chu kỳ đại diện, dữ liệu sạch, ngưỡng được so sánh với SLO/hard limits, replay không bỏ sót incident quan trọng và owner đã phê duyệt.

## Ghi nhớ

Với dữ liệu ít, đừng để một tỷ lệ từ vài request tự quyết định page. Kết hợp volume gate, số lỗi tuyệt đối, mức độ quan trọng và synthetic checks; hiển thị số mẫu để người trực hiểu độ bất định. Với dịch vụ mới, bật SLO guardrail và hard limit ngay từ đầu, nhưng giữ adaptive threshold ở shadow mode cho tới khi baseline có đủ dữ liệu đại diện. Dùng median/MAD hoặc percentile theo chu kỳ phù hợp, loại khoảng incident có kiểm soát và freeze việc học khi có sự cố. Chỉ bật adaptive paging sau khi replay, review và phê duyệt; ngưỡng học từ dữ liệu không được phép nới lỏng cam kết SLO.
