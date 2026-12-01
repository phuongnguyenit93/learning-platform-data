# Tính tốc độ counter và xử lý counter bị đặt lại

Trong hệ thống giám sát, nhiều metric được xuất dưới dạng counter: tổng số request đã nhận, tổng số lỗi, số byte đã truyền hoặc số lần retry. Counter chỉ tăng trong suốt vòng đời của tiến trình và có thể quay về giá trị ban đầu khi tiến trình khởi động lại. Vì vậy, giá trị hiện tại của counter thường không cho biết tốc độ hoạt động. Muốn xây dựng cảnh báo có ý nghĩa, cần tính mức tăng theo thời gian và xử lý đúng các lần counter bị reset.

Trong chiến lược cảnh báo vận hành DEVOPS_ALERTING_STRATEGY, truy vấn counter là nền tảng cho cảnh báo lưu lượng, tỷ lệ lỗi, retry, throughput và SLO. Dùng sai hàm hoặc tổng hợp sai thứ tự có thể làm mất thông tin reset, tạo tốc độ âm hoặc đánh giá sai sức khỏe dịch vụ. Bài học này tập trung vào cách đọc counter, chọn rate, increase hay irate, xử lý reset theo từng time series và kiểm thử truy vấn trước khi đưa vào trực ca.

Sau bài học này, bạn có thể:

- Nhận biết counter và phân biệt nó với gauge.
- Giải thích cách Prometheus xử lý counter reset trong rate() và increase().
- Chọn rate(), increase(), irate() và resets() theo mục đích.
- Viết truy vấn tổng hợp counter đúng thứ tự để không che giấu reset của từng instance.
- Phân tích tác động của restart, thay đổi label và thiếu mẫu scrape.
- Thiết kế cảnh báo từ tốc độ request, error rate và số lần reset.
- Kiểm thử truy vấn và alert rule với dữ liệu counter tăng, reset và mất dữ liệu.

## 1. Counter là gì?

Counter là metric biểu diễn một tổng tích lũy. Giá trị của nó chỉ tăng hoặc giữ nguyên trong vòng đời của một tiến trình; khi tiến trình khởi động lại, counter có thể bắt đầu lại từ 0 hoặc một giá trị ban đầu mới.

Ví dụ:

- Tổng số request HTTP đã nhận.
- Tổng số phản hồi 5xx.
- Tổng số byte đã gửi qua mạng.
- Tổng số lần retry.
- Tổng số job đã hoàn tất.
- Tổng số lỗi đọc/ghi mà một tiến trình ghi nhận.

Một counter có thể có các mẫu theo thời gian như sau:

| Thời điểm | Giá trị counter | Diễn giải |
|---|---:|---|
| 10:00 | 120 | Tổng tích lũy tại thời điểm đầu |
| 10:01 | 180 | Tăng thêm 60 |
| 10:02 | 245 | Tăng thêm 65 |
| 10:03 | 310 | Tăng thêm 65 |
| 10:04 | 18 | Tiến trình khởi động lại, counter bắt đầu lại |
| 10:05 | 72 | Sau restart, tăng thêm 54 |

Nếu lấy mẫu cuối trừ mẫu đầu trong toàn bộ khoảng, ta có 72 - 120 = -48. Kết quả âm không có nghĩa hệ thống xử lý số request âm. Nó cho thấy phép trừ trực tiếp đã bỏ qua lần reset.

Prometheus cung cấp các hàm như rate(), increase(), irate() và resets() để phân tích counter theo range vector. Các hàm này giả định dữ liệu đầu vào có ngữ nghĩa counter. PromQL không thể tự biến một gauge thành counter chỉ vì tên metric có hậu tố total.

### Counter và gauge khác nhau như thế nào?

| Đặc điểm | Counter | Gauge |
|---|---|---|
| Ý nghĩa | Tổng tích lũy kể từ khi bắt đầu | Giá trị hiện tại tại thời điểm đo |
| Hướng thay đổi | Không giảm, trừ khi reset | Có thể tăng hoặc giảm |
| Ví dụ | Tổng request, tổng lỗi, tổng byte | Queue depth, CPU utilization, nhiệt độ |
| Hàm thường dùng | rate(), increase(), irate(), resets() | avg_over_time(), max_over_time(), deriv(), delta() |
| Cách đọc | Tốc độ hoặc lượng tăng trong một khoảng | Mức hiện tại, biến động hoặc xu hướng |

Queue depth là gauge vì số message có thể tăng khi nhận message và giảm khi worker xử lý. Tổng số message đã nhận là counter. Hai metric có thể cùng mô tả một queue nhưng trả lời hai câu hỏi khác nhau.

## 2. Vì sao không đọc giá trị counter trực tiếp?

Giá trị counter thường tăng theo thời gian hoạt động của tiến trình. Một instance chạy lâu có thể có counter lớn hơn instance mới khởi động, dù tốc độ xử lý hiện tại của instance mới cao hơn.

Ví dụ:

- Instance A có 10 triệu request kể từ khi khởi động.
- Instance B có 100 nghìn request kể từ khi khởi động.
- A đang xử lý 20 request/giây.
- B đang xử lý 200 request/giây.

So sánh giá trị hiện tại sẽ khiến A trông có vẻ hoạt động mạnh hơn, trong khi B mới có tốc độ cao hơn. Để đo hoạt động trong một khoảng thời gian, cần tính độ tăng của counter theo thời gian.

Với một counter tăng đều từ 1.000 lên 1.600 trong 5 phút, mức tăng là 600 request. Tốc độ trung bình là:

\[
\text{Tốc độ}=\frac{1.600-1.000}{300}=2\text{ request/giây}
\]

Truy vấn tốc độ giúp so sánh các instance có thời gian sống khác nhau và phát hiện thay đổi trong hoạt động gần đây.

## 3. rate(): tốc độ trung bình và xử lý reset

rate() tính tốc độ tăng trung bình mỗi giây của một counter trong cửa sổ thời gian. Hàm điều chỉnh các lần counter giảm được xem là reset và ngoại suy kết quả tới biên cửa sổ để ước lượng tốc độ trên toàn khoảng.

Ví dụ:

    rate(http_requests_total[5m])

Kết quả là tốc độ request trung bình mỗi giây trên cửa sổ 5 phút. Nếu counter giảm giữa hai mẫu, Prometheus giả định counter đã reset và tính phần tăng sau reset thay vì coi mức giảm là một giá trị âm.

### Ví dụ counter bị reset

Giả sử các mẫu counter được thu thập như sau:

| Thời điểm | Counter |
|---|---:|
| 10:00 | 950 |
| 10:01 | 980 |
| 10:02 | 4 |
| 10:03 | 34 |

Ở 10:02, counter giảm từ 980 xuống 4. Prometheus nhận biết mức giảm này là reset. Phần tăng sau reset từ 0 đến 4 được tính là 4, rồi từ 4 lên 34 là 30. Kết quả không phải một mức tăng âm 976.

Tuy nhiên, Prometheus không thể khôi phục chính xác số request phát sinh sau lần scrape cuối cùng trước khi tiến trình restart và trước khi counter được scrape lại. Nếu có request xảy ra trong khoảng không quan sát được, thông tin đó có thể bị mất. Scrape interval hợp lý và giám sát restart giúp giảm điểm mù này.

Ví dụ truy vấn tổng tốc độ request theo service:

    sum by (service) (
      rate(http_requests_total{job="checkout"}[5m])
    )

Truy vấn tính rate riêng cho từng time series trước, sau đó mới cộng theo service. Đây là thứ tự quan trọng khi có nhiều instance và mỗi instance có thể restart độc lập.

### Chọn cửa sổ cho rate()

Cửa sổ quá ngắn có thể không có đủ hai mẫu hoặc rất nhạy với độ trễ scrape. Cửa sổ quá dài làm tín hiệu mượt hơn nhưng phát hiện thay đổi chậm hơn.

Một hướng dẫn thực tế là chọn range window lớn hơn vài lần scrape interval; mức khoảng bốn lần scrape interval thường được dùng làm điểm khởi đầu. Đây là quy tắc kinh nghiệm, không phải giới hạn cứng. Cần kiểm tra evaluation interval, scrape interval, độ ổn định của target và thời gian phát hiện mong muốn.

Ví dụ:

- Scrape mỗi 15 giây: cửa sổ 1–5 phút có thể là điểm bắt đầu để thử.
- Scrape mỗi 30 giây: cửa sổ 2–5 phút thường có đủ mẫu hơn.
- Scrape mỗi 60 giây: cửa sổ 5 phút hoặc dài hơn có thể phù hợp hơn.

Hãy xác nhận dữ liệu thực tế có đủ mẫu trong cửa sổ. Không nên sao chép một cửa sổ cố định cho mọi job.

## 4. increase(): tổng lượng tăng trong một cửa sổ

increase() tính tổng lượng counter tăng trong cửa sổ được chọn, có điều chỉnh reset và ngoại suy tương tự rate(). Hàm này hữu ích khi câu hỏi là “đã có bao nhiêu request hoặc lỗi trong khoảng này?” thay vì “mỗi giây có bao nhiêu?”.

Ví dụ tổng số request trong 1 giờ:

    sum by (service) (
      increase(http_requests_total{job="checkout"}[1h])
    )

Ví dụ số phản hồi 5xx trong 5 phút:

    sum by (service) (
      increase(http_requests_total{
        job="checkout",
        code=~"5.."
      }[5m])
    )

Kết quả increase() có thể là số thập phân dù counter chỉ tăng theo số nguyên. Điều này xảy ra do Prometheus ngoại suy tới biên cửa sổ, vì mẫu scrape không nhất thiết trùng chính xác với thời điểm bắt đầu và kết thúc range.

Về ý nghĩa, increase() tương đương rate() nhân với số giây trong cửa sổ. Có thể dùng increase() để đặt điều kiện theo tổng số lỗi trong một khoảng, ví dụ hơn 100 lỗi trong 5 phút. Tuy nhiên, nếu lưu lượng thay đổi rất lớn giữa các dịch vụ, tỷ lệ lỗi thường phù hợp hơn số lỗi tuyệt đối.

## 5. irate(): tốc độ tức thời từ hai mẫu gần nhất

irate() tính tốc độ từ hai mẫu mới nhất trong range vector. Hàm hữu ích để quan sát thay đổi rất gần thời điểm hiện tại, chẳng hạn dashboard cần phản ánh một spike nhanh.

Ví dụ:

    irate(http_requests_total{job="checkout"}[5m])

Mặc dù cửa sổ là 5 phút, irate() chỉ dùng hai mẫu cuối cùng có trong cửa sổ. Vì vậy kết quả có thể thay đổi mạnh sau mỗi lần scrape.

Không nên mặc định dùng irate() cho mọi alert. Một burst ngắn hoặc độ trễ scrape có thể làm giá trị dao động mạnh, khiến cảnh báo bật/tắt liên tục. Với phần lớn cảnh báo vận hành, rate() trên cửa sổ phù hợp thường ổn định và dễ diễn giải hơn. irate() có thể hữu ích cho dashboard hoặc điều tra một biến động ngắn.

### So sánh các hàm

| Hàm | Kết quả | Xử lý reset | Trường hợp thường dùng |
|---|---|---|---|
| rate(v[5m]) | Tốc độ trung bình mỗi giây | Có | Alert và recording rule |
| increase(v[1h]) | Tổng lượng tăng ước tính trong cửa sổ | Có | Tổng request, lỗi hoặc byte trong một khoảng |
| irate(v[5m]) | Tốc độ từ hai mẫu gần nhất | Có | Dashboard và điều tra biến động tức thời |
| resets(v[1h]) | Số lần reset trong cửa sổ | Phát hiện mức giảm của counter | Chẩn đoán restart hoặc vòng đời tiến trình |

Các hàm trên cần range vector có đủ mẫu. Nếu range không có đủ hai mẫu hợp lệ, kết quả có thể không xuất hiện. Không nên diễn giải kết quả rỗng là tốc độ bằng 0.

## 6. resets(): phát hiện counter bị đặt lại

resets() đếm số lần counter bị reset trong cửa sổ. Với counter dạng float thông thường, Prometheus xem một mẫu thấp hơn mẫu ngay trước đó là một lần reset.

Ví dụ:

    resets(http_requests_total{job="checkout"}[1h])

Kết quả là số lần reset của từng time series trong một giờ. Có thể nhóm theo service và instance để tìm tiến trình restart nhiều lần:

    sum by (service, instance) (
      resets(http_requests_total{job="checkout"}[1h])
    )

Reset không nhất thiết là lỗi. Một deployment có rolling restart theo kế hoạch có thể tạo ra reset bình thường. Điều đáng quan tâm là số lần restart bất thường, nhiều instance reset cùng lúc hoặc reset trùng thời điểm với lỗi và latency tăng.

Có thể xây dựng cảnh báo chẩn đoán khi một tiến trình reset nhiều lần trong một khoảng:

    sum by (service, instance) (
      resets(http_requests_total{job="checkout"}[15m])
    ) > 3

Ngưỡng 3 lần trong 15 phút chỉ là ví dụ. Cần hiệu chỉnh theo tần suất deployment, autoscaling và cách tiến trình được thay thế. Cảnh báo reset thường nên đi kèm process start time, container restart count, log và sự kiện triển khai để tìm nguyên nhân.

### Reset có thể không được quan sát

Prometheus phát hiện reset khi nhìn thấy counter giảm giữa hai mẫu liên tiếp. Nếu tiến trình restart nhưng counter đã tăng vượt giá trị cũ trước lần scrape kế tiếp, mức giảm có thể không xuất hiện trong dữ liệu quan sát và reset có thể không được nhận biết.

Ví dụ, counter đang ở 980, tiến trình restart về 0, sau đó tăng lên 1.100 trước lần scrape tiếp theo. Prometheus chỉ thấy 980 rồi 1.100. Từ hai mẫu này không thể suy ra đã có restart.

Để tăng khả năng nhận biết vòng đời tiến trình, hãy kết hợp:

- Metric process start time nếu ứng dụng hoặc exporter cung cấp.
- Container restart count hoặc trạng thái pod từ nền tảng điều phối.
- Sự kiện deployment và log khởi động.
- Scrape interval phù hợp với tốc độ hoạt động.
- resets() trên counter quan trọng.

resets() chỉ đếm reset mà chuỗi thời gian thể hiện được; nó không thay thế giám sát vòng đời tiến trình.

## 7. Tính rate trước khi tổng hợp

Đây là quy tắc rất quan trọng khi có nhiều instance: áp dụng rate() cho từng time series trước, sau đó mới sum hoặc aggregate theo service.

Cách đúng:

    sum by (service) (
      rate(http_requests_total[5m])
    )

Vì mỗi instance có vòng đời riêng, một instance có thể reset trong khi instance khác vẫn tăng bình thường. Nếu cộng counter thô trước khi xử lý reset, mức tăng của instance khỏe có thể che giấu mức giảm của instance vừa restart. Khi đó phép tính rate trên tổng có thể bỏ sót reset hoặc tạo ra tốc độ sai.

Ví dụ:

| Mẫu | Instance A | Instance B | Tổng |
|---|---:|---:|---:|
| T0 | 1.000 | 2.000 | 3.000 |
| T1 | 1.100 | 2.100 | 3.200 |
| T2 | 10 (reset) | 2.200 | 2.210 |
| T3 | 60 | 2.300 | 2.360 |

Nếu tính rate cho từng instance rồi cộng, Prometheus có thể xử lý reset của A độc lập với mức tăng của B. Nếu cộng giá trị counter trước, tổng giảm từ 3.200 xuống 2.210 và việc xác định chính xác phần reset theo từng instance trở nên khó khăn; với nhiều instance, các mức tăng có thể che lấp mức giảm.

Áp dụng cùng nguyên tắc cho error rate:

    sum by (service) (
      rate(http_requests_total{code=~"5.."}[5m])
    )
    /
    sum by (service) (
      rate(http_requests_total[5m])
    )

Tính rate riêng cho nhóm lỗi và tổng request trước, sau đó chia hai kết quả đã tổng hợp cùng label. Không tính tỷ lệ trên từng instance rồi lấy trung bình đơn giản, vì instance có lưu lượng khác nhau sẽ có trọng số sai. Tỷ lệ service cần là tổng tốc độ lỗi chia cho tổng tốc độ request.

## 8. Counter reset, label và vòng đời time series

Một time series được xác định bởi tên metric và toàn bộ tập label. Nếu label thay đổi, Prometheus xem đó là một series khác.

Ví dụ, khi pod mới có tên khác, counter của pod mới không tiếp nối counter cũ. Series cũ ngừng cập nhật và series mới bắt đầu từ giá trị ban đầu. Đây không phải reset trong cùng một series; nó là sự thay đổi danh tính series.

Một số điểm cần lưu ý:

- Giữ label ổn định theo đúng ý nghĩa của metric, chẳng hạn service, route, method hoặc instance.
- Không dùng request ID, user ID hoặc session ID làm label vì cardinality tăng rất nhanh.
- Với pod có tên thay đổi theo lần triển khai, hãy tổng hợp rate theo service sau khi tính rate từng series.
- Không dựa vào giá trị counter tuyệt đối để so sánh hai pod có thời gian sống khác nhau.
- Khi cần theo dõi restart, dùng metric vòng đời tiến trình hoặc dữ liệu từ orchestrator.

Nếu một label được thay đổi trong lúc triển khai, có thể xuất hiện một khoảng dữ liệu cũ và mới cùng tồn tại. Cần xem dashboard theo service và instance để hiểu traffic đang được phân phối thế nào.

## 9. Các truy vấn cảnh báo thường dùng

### Tốc độ request theo service

    sum by (service) (
      rate(http_requests_total{job="checkout"}[5m])
    )

Dùng để xem tốc độ request và phát hiện lưu lượng tăng hoặc giảm bất thường.

### Tốc độ lỗi 5xx

    sum by (service) (
      rate(http_requests_total{
        job="checkout",
        code=~"5.."
      }[5m])
    )

Dùng để đo tốc độ lỗi tuyệt đối. Có thể kết hợp với error ratio và SLO để quyết định severity.

### Error ratio có volume guard

    (
      sum by (service) (
        rate(http_requests_total{
          job="checkout",
          code=~"5.."
        }[5m])
      )
      /
      sum by (service) (
        rate(http_requests_total{job="checkout"}[5m])
      )
    ) > 0.03
    and on (service)
    sum by (service) (
      rate(http_requests_total{job="checkout"}[5m])
    ) > 5

Truy vấn yêu cầu tỷ lệ 5xx vượt 3% và request rate vượt 5 request mỗi giây. Các ngưỡng phải dựa trên SLO và đặc điểm lưu lượng thực tế.

### Tổng request trong 1 giờ

    sum by (service) (
      increase(http_requests_total{job="checkout"}[1h])
    )

Dùng cho báo cáo lượng request hoặc điều kiện tổng số sự kiện trong một khoảng.

### Theo dõi reset bất thường

    sum by (service, instance) (
      resets(http_requests_total{job="checkout"}[15m])
    ) > 3

Dùng để phát hiện instance có counter reset nhiều lần. Cần đối chiếu với deployment và restart count để phân biệt restart dự kiến với crash loop.

### Cảnh báo khi không có dữ liệu

Một truy vấn rate rỗng không đồng nghĩa với tốc độ bằng 0. Có thể theo dõi scrape target:

    up{job="checkout"} == 0

Và kiểm tra trường hợp target quan trọng biến mất khỏi tập series:

    absent(up{job="checkout"})

Cần cấu hình label và service discovery phù hợp. Không dùng một phép thay thế giá trị rỗng bằng 0 nếu điều đó làm mất khả năng phân biệt no data với hoạt động thực sự bằng 0.

## 10. Recording rule để tái sử dụng truy vấn

Nếu nhiều dashboard và alert cần cùng một phép tính, recording rule giúp chuẩn hóa truy vấn và giảm lặp lại. Ví dụ:

    groups:
      - name: checkout-recording
        interval: 30s
        rules:
          - record: service:http_requests:rate5m
            expr: |
              sum by (service) (
                rate(http_requests_total{job="checkout"}[5m])
              )

          - record: service:http_request_errors:rate5m
            expr: |
              sum by (service) (
                rate(http_requests_total{
                  job="checkout",
                  code=~"5.."
                }[5m])
              )

          - record: service:http_error_ratio:rate5m
            expr: |
              service:http_request_errors:rate5m
              /
              service:http_requests:rate5m

Các recording rule trên được đánh giá trong cùng group. Khi triển khai thực tế, cần xác minh label đầu ra của các rule tương thích và xử lý trường hợp mẫu số bằng 0 hoặc series không tồn tại. Nếu cần volume guard, hãy thêm điều kiện riêng trong alert expression.

Ví dụ alert dùng recording rule:

    groups:
      - name: checkout-alerts
        rules:
          - alert: CheckoutHighErrorRatio
            expr: |
              service:http_error_ratio:rate5m > 0.03
              and on (service)
              service:http_requests:rate5m > 5
            for: 5m
            labels:
              severity: page
              team: checkout-oncall
            annotations:
              summary: Checkout error ratio is high
              description: Check request rate, 5xx responses and dependencies.

Đặt tên recording rule có quy ước nhất quán, nêu rõ metric gốc, phép biến đổi và cửa sổ. Khi thay đổi định nghĩa counter hoặc label, cần cập nhật rule, dashboard và alert dùng chung.

## 11. Kiểm thử truy vấn và xử lý reset

Một truy vấn có thể hợp lệ về cú pháp nhưng sai về ngữ nghĩa. Hãy kiểm tra các trường hợp:

| Trường hợp | Dữ liệu thử | Kết quả mong đợi |
|---|---|---|
| Counter tăng đều | 100, 160, 220, 280 | rate dương và ổn định |
| Counter giữ nguyên | 100, 100, 100, 100 | rate bằng 0 khi có đủ mẫu |
| Counter reset | 100, 160, 15, 45 | rate không âm và tính phần tăng sau reset |
| Hai instance, một instance reset | A giảm, B tiếp tục tăng | Tổng rate xử lý reset từng series trước khi cộng |
| Counter mới sau pod replacement | Series cũ ngừng, series mới xuất hiện | Tổng rate theo service tiếp tục phản ánh series đang hoạt động |
| Thiếu mẫu scrape | Có khoảng thời gian không có sample | Không kết luận tốc độ bằng 0 |
| Lưu lượng thấp | Chỉ một vài request trong cửa sổ | Volume guard hoặc chính sách ít lưu lượng xử lý phù hợp |
| Reset lặp lại | Counter giảm nhiều lần trong cửa sổ | resets() cho thấy số lần reset quan sát được |
| Label cardinality cao | Thêm label động vào metric thử | Phát hiện số series tăng và loại bỏ label không phù hợp |

Prometheus cung cấp công cụ kiểm tra rule:

    promtool check rules alerting-rules.yml

Để kiểm thử hành vi theo chuỗi mẫu, có thể dùng rule test:

    promtool test rules alerting-rules_test.yml

Bộ test nên chứa chuỗi counter tăng bình thường, counter reset giữa cửa sổ, nhiều instance với reset không đồng thời, error ratio vượt ngưỡng, lưu lượng thấp và series mất. Kiểm tra cả thời điểm alert pending, firing và resolved. Không chỉ xác nhận biểu thức trả về một con số.

## 12. Những lỗi thường gặp

- **Dùng giá trị counter hiện tại làm tốc độ.** Giá trị tích lũy phụ thuộc thời gian sống của tiến trình; hãy dùng rate hoặc increase.
- **Tính hiệu hai mẫu thủ công.** Cách này dễ tạo giá trị âm khi counter reset và bỏ qua các lần reset trong cửa sổ.
- **Cộng counter trước khi gọi rate.** Reset của một instance có thể bị che bởi mức tăng của instance khác.
- **Dùng irate cho mọi cảnh báo.** Hai mẫu cuối nhạy với spike và độ trễ scrape, có thể làm alert flapping.
- **Dùng rate cho gauge.** Queue depth hoặc CPU utilization có thể tăng giảm; cần hàm phù hợp với gauge.
- **Chọn range window quá ngắn.** Không đủ mẫu hoặc tín hiệu biến động mạnh.
- **Cho rằng mọi restart đều là lỗi.** Rolling deployment và autoscaling có thể tạo reset dự kiến.
- **Cho rằng mọi reset đều được phát hiện.** Restart giữa hai lần scrape có thể không tạo ra một mẫu giảm quan sát được.
- **Dùng label động.** Cardinality cao làm tăng chi phí và khiến truy vấn khó tổng hợp.
- **Biến no data thành zero.** Có thể che giấu scrape failure hoặc target biến mất.
- **Chỉ kiểm thử truy vấn khi counter tăng đều.** Cần test reset, nhiều instance, thiếu mẫu và label churn.

## 13. Tự kiểm tra

1. Vì sao không nên dùng giá trị hiện tại của counter để so sánh tốc độ giữa hai instance?
2. rate() và increase() khác nhau ở đơn vị và câu hỏi được trả lời như thế nào?
3. Prometheus xử lý một lần giảm counter giữa hai mẫu ra sao?
4. Vì sao phải tính rate cho từng time series trước khi sum theo service?
5. irate() phù hợp với dashboard hay alert trong những tình huống nào?
6. resets() có thể giúp phát hiện điều gì và có giới hạn nào?
7. Nếu counter reset rồi tăng vượt giá trị cũ trước lần scrape tiếp theo, điều gì có thể xảy ra?
8. Vì sao không nên chuyển một kết quả truy vấn rỗng thành 0 mà không kiểm tra telemetry?

**Gợi ý trả lời:** Counter là tổng tích lũy nên phụ thuộc thời gian sống; rate() trả tốc độ trung bình mỗi giây còn increase() ước lượng tổng tăng trong cửa sổ. Khi thấy counter giảm, Prometheus điều chỉnh như một lần reset và tính phần tăng sau reset; không thể khôi phục những sự kiện không được scrape trong lúc tiến trình dừng. Tính rate từng series trước khi sum để không che giấu reset giữa các instance. irate() dùng hai mẫu cuối nên phù hợp quan sát biến động nhanh nhưng thường quá nhạy cho alert. resets() đếm số lần giảm quan sát được nhưng không phát hiện mọi restart nếu reset xảy ra giữa hai lần scrape và counter đã tăng vượt giá trị cũ. Truy vấn rỗng có thể là thiếu dữ liệu hoặc không có series, không đồng nghĩa với tốc độ bằng 0.

Counter là nguồn dữ liệu nền tảng cho truy vấn lưu lượng, lỗi và SLO. Khi hiểu đúng vòng đời counter, dùng rate hoặc increase theo mục đích, xử lý reset trên từng time series trước khi tổng hợp và kiểm thử với dữ liệu bất thường, đội vận hành có thể xây dựng cảnh báo chính xác và đáng tin cậy hơn.
