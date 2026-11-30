# Theo dõi phân phối độ trễ bằng percentile

Average latency có thể trông bình thường trong khi một phần request chậm hơn nhiều so với phần còn lại. Percentile giúp mô tả các vị trí trong phân phối đó: trải nghiệm phổ biến, vùng gần đuôi và những request chậm hơn. Nhưng p95 hoặc p99 chỉ có ý nghĩa khi biết nó được tính từ tập phép đo nào, trong thời gian nào và bằng cách tổng hợp nào.

Bài học thuộc chương **Cảnh báo nâng cao**, hướng dẫn dùng percentile để quan sát và thiết kế monitor độ trễ trên Datadog. Metric, tập số và ngưỡng trong bài đều tự dựng cho lab. Nội dung không phát telemetry, thay instrumentation, bật percentile trên tài khoản, tạo monitor hoặc gửi thông báo thật.

## 1. Percentile là một vị trí trong phân phối, không phải average

Hãy nghĩ tới việc xếp duration từ nhỏ tới lớn rồi tìm một vị trí theo tỷ lệ. p50 mô tả vùng giữa; p95 và p99 nhìn xa hơn về phía đuôi chậm.

| Chỉ số | Câu hỏi giúp trả lời | Giới hạn cần giữ |
|---|---|---|
| Average | Thời gian trung bình của tập đo là bao nhiêu? | Không thể hiện đủ hình dạng và đuôi |
| p50 | Trải nghiệm gần giữa phân phối ra sao? | Có thể ít đổi khi một nhóm nhỏ chậm |
| p95 | Vùng mà khoảng 95% quan sát không vượt qua nằm đâu? | Không mô tả chi tiết toàn bộ phần đuôi còn lại |
| p99 | Vị trí xa hơn ở đuôi phân phối ra sao? | Nhạy với lượng quan sát nhỏ và các giá trị cực đoan |
| Max | Giá trị lớn nhất quan sát được là bao nhiêu? | Một phép đo đơn có thể chi phối |

Cách tính quantile hữu hạn và cách ước lượng có thể khác nhau. Vì vậy, các định nghĩa “khoảng 95%” cần được đọc cùng phương pháp và độ chính xác của nguồn, không dùng như một cam kết từng request đều có latency đúng tại mốc đó.

p95 = 300 ms không nghĩa 95% request **chậm hơn** 300 ms, cũng không nghĩa average của 95% request là 300 ms. Nó mô tả một ngưỡng vị trí trong tập quan sát đã chọn.

## 2. Ví dụ đuôi chậm bị average làm khó thấy

Tập duration hoàn toàn tự dựng, 100 request:

```text
95 request: 100 ms mỗi request
 5 request: 1000 ms mỗi request

Average = (95*100 + 5*1000) / 100 = 145 ms
```

Để tính tay trong bài, dùng quy ước **nearest-rank**: sắp xếp và lấy vị trí `ceil(p/100 * N)`. Đây là quy ước minh họa, không khẳng định Datadog tính bằng cách lưu và sort đúng toàn bộ mẫu như vậy.

| Chỉ số minh họa | Vị trí trong 100 giá trị | Kết quả |
|---|---:|---:|
| p50 | 50 | 100 ms |
| p95 | 95 | 100 ms |
| p99 | 99 | 1000 ms |
| Max | 100 | 1000 ms |

Average 145 ms và p95 100 ms không phủ nhận 5 request mất 1 giây. Người vận hành cần chọn chỉ số theo phần trải nghiệm muốn theo dõi và xem thêm phân phối/count.

Một percentile đơn cũng không cho biết nguyên nhân. Nhóm chậm có thể thuộc endpoint khác, một region, một version hoặc một loại công việc hợp lệ. Cần thu hẹp quần thể và đối chiếu logs/traces trong phạm vi được phép.

## 3. Chọn đúng nguồn dữ liệu để giữ khả năng tổng hợp phân phối

Trong Datadog, DISTRIBUTION hỗ trợ tổng hợp phân phối qua nhiều nguồn; percentile được tính từ cấu trúc dữ liệu biểu diễn tập giá trị. HISTOGRAM tính các summary ở Agent trong một interval; các summary đã gửi không tương đương việc giữ phân phối gốc để gộp lại. Xem [Metrics Types](https://docs.datadoghq.com/metrics/types/).

| Dữ liệu hiện có | Điều có thể làm | Điều không nên suy ra |
|---|---|---|
| Distribution duration đúng tập đo | Query percentile theo scope/cửa sổ được hỗ trợ | Mọi nguồn khác có cùng tập request |
| Gauge average duration | Theo dõi giá trị average đã báo | Khôi phục p95/p99 request gốc |
| Gauge p95 theo từng host/interval | Xem summary p95 của từng nguồn | Average chúng thành p95 toàn tập |
| Log/span duration query | Percentile trên tập sự kiện query thấy | Tự bằng mọi request của ứng dụng |

Tên metric chứa `.p95` không tự chứng minh kiểu dữ liệu là distribution. Kiểm tra metadata/type và cách metric được instrument.

Với custom distribution, Datadog dùng DDSketch và có chức năng bật percentile aggregations/advanced queries tại Metrics Catalog. Chỉ các tags/phạm vi query được cấu hình phù hợp mới có thể dùng như dự kiến. Xem [Distributions](https://docs.datadoghq.com/metrics/distributions/).

Không đổi type của một tên metric đang dùng chỉ để thử percentile. Nếu cần nguồn đo mới, thiết kế tên/contract và vòng đời rõ trong công việc instrumentation riêng; bài này chỉ mô tả cách đọc và cấu hình tham khảo.

## 4. Data contract cho một metric duration lab

Giả định metric tự dựng:

```text
Tên: lab.checkout.request.duration
Type: DISTRIBUTION
Unit: millisecond
Một observation: duration của một request hoàn tất thuộc operation đã chọn
Tags được thiết kế: env, service, region, version, operation
```

Các điều cần làm rõ trước khi query:

- Bắt đầu/kết thúc duration ở ranh giới nào?
- Có gồm chờ queue, retry hoặc thời gian gọi dependency không?
- Timeout, request hủy và lỗi có được ghi duration không?
- Một request có tạo đúng một observation cho câu hỏi này không?
- Có sampling, lọc hoặc thành phần chưa được instrument không?
- Các tags có được lưu/query được và có cùng ý nghĩa giữa nguồn không?

Nếu chỉ ghi request thành công hoàn tất, percentile không mô tả các request timeout bị bỏ khỏi tập. Nếu cộng cả retry thành nhiều observation, tập đang đo là attempts theo cách đó, chưa chắc là trải nghiệm của một request người dùng.

Hai duration có cùng đơn vị nhưng ranh giới khác nhau không nên được gộp tùy ý. Ví dụ server duration và thời gian từ browser tới khi thấy kết quả có thể trả lời hai câu hỏi khác nhau.

Contract giúp người trực biết p99 đang nói về phần nào của hệ thống và phần nào chưa có độ phủ.

## 5. Đọc p50, p95, p99 cùng count trên cùng phạm vi

Các biểu thức metric lab tham khảo:

```text
p50:lab.checkout.request.duration{env:lab,service:checkout}
p95:lab.checkout.request.duration{env:lab,service:checkout}
p99:lab.checkout.request.duration{env:lab,service:checkout}
count:lab.checkout.request.duration{env:lab,service:checkout}
```

Những query chưa được chạy; yêu cầu metric distribution, percentile chức năng cần dùng và tags thực có tại nơi thử. Count phải được diễn giải theo biểu diễn count/rate và tổng hợp cửa sổ mà widget/editor sử dụng, không chỉ nhìn một con số chưa ghi đơn vị.

Một cách tổ chức dashboard:

| Panel | Mục đích |
|---|---|
| Timeseries p50/p95/p99 | Xem các vị trí của phân phối đổi theo thời gian |
| Count/traffic cùng scope | Biết lượng quan sát đằng sau percentile |
| Heatmap duration | Xem dải phổ biến, nhiều cụm và đuôi chậm |
| Bảng theo operation/region/version | Chọn phạm vi để điều tra tiếp |

Nếu p50 gần như giữ nguyên nhưng p99 tăng, hãy kiểm tra phần đuôi và tập request liên quan. Nếu tất cả percentile cùng dịch lên, có thể nhiều phần của tập bị ảnh hưởng. Đây là hướng suy luận cần kiểm tra, không phải chẩn đoán nguyên nhân tự động.

Đặt đơn vị rõ. Với contract lab, giá trị 500 là 500 ms; một APM metric hoặc nguồn khác có thể dùng base unit khác. Đổi label của graph không thay thế việc xác nhận lượng số thực.

## 6. APM distribution và log/span percentile có thể khác quần thể

Datadog có latency distribution APM dạng `trace.<SPAN_NAME>`; đây là metric phân phối, không nên chọn nhầm legacy duration summary chỉ vì tên có chữ duration. Xem [Trace Metrics — Latency distribution](https://docs.datadoghq.com/tracing/metrics/metrics_namespace/#latency-distribution) và [DDSketch-based Metrics in APM](https://docs.datadoghq.com/tracing/guide/ddsketch_trace_metrics/).

Một query minh họa dùng placeholder operation trong ý nghĩa thiết kế:

```text
p95:trace.<SPAN_NAME>{env:lab,service:checkout}
```

`<SPAN_NAME>` không phải chuỗi dùng được nguyên văn; cần chọn metric thực của operation đang quan sát. Đối chiếu unit và các tag mà trace metric đó hỗ trợ.

Trace metrics có cách tính và phạm vi khác một query trên spans đang được tìm kiếm/index hoặc một log dataset. Tài liệu Trace Metrics cũng nêu ngoại lệ khi OpenTelemetry sampling diễn ra ở SDK. Vì vậy, khi so hai số p95, xác định nguồn tính, sampling và scope thay vì mặc định chúng phải bằng nhau.

Các câu hỏi đối chiếu:

```text
Cùng service/env/operation không?
Cùng resource, status, version và timeframe không?
Cùng ranh giới duration và unit không?
Một bên là metric distribution, bên kia là tập log/span nào?
Sampling/lọc đã xảy ra ở bước nào nếu có?
```

Nếu một bên chỉ nhìn các request chậm được giữ lại, percentile của tập đó không tự là percentile của mọi request. Ngược lại, một distribution tổng hợp không cho biết từng trace cụ thể nào tồn tại để mở xem.

## 7. Không lấy average percentile của host để gọi là percentile toàn dịch vụ

Percentile không có tính cộng/gộp bằng average các summary. Một counterexample tự dựng:

| Host | Số request | Duration mỗi request | p95 theo nearest-rank minh họa |
|---|---:|---:|---:|
| A | 1000 | 100 ms | 100 ms |
| B | 10 | 2000 ms | 2000 ms |

Average hai p95 là `(100 + 2000) / 2 = 1050 ms`.

Nhưng toàn tập có 1010 request, trong đó 1000 request ở 100 ms. Với quy ước tính tay của bài, vị trí p95 là `ceil(0.95 * 1010) = 960`, vẫn thuộc phần 100 ms. p95 toàn tập là 100 ms trong ví dụ đó.

Ngay cả weighted average của hai p95 theo request count:

```text
(1000*100 + 10*2000) / 1010 ≈ 118,81 ms
```

cũng không bằng p95 toàn tập. Thông tin về từng percentile đã mất phần hình dạng cần thiết để tính lại quantile chung.

Muốn percentile toàn dịch vụ, dùng nguồn phân phối hỗ trợ gộp các observation/sketch phù hợp trên tập request cần xét. Muốn tìm host có p95 cao, giữ grouping host và gọi đúng đó là các p95 theo host. Hai câu hỏi đều hữu ích nhưng không cùng đại lượng.

Một bảng hoặc toplist chọn `max` của p95 theo host trả lời “p95 host nào lớn nhất”, không tự thành p95 của tất cả request. Giữ title và đơn vị để người đọc không nhầm.

## 8. Percentile toàn cửa sổ khác với average các p95 theo bucket

Giống host, các bucket thời gian có thể có lượng request khác nhau. Một bucket nhiều traffic và một bucket ít traffic không có cùng đóng góp khi gộp distribution toàn cửa sổ.

Ví dụ tự dựng:

```text
Khoảng A: 1000 request, tất cả 100 ms
Khoảng B:   10 request, tất cả 2000 ms
```

Average hai p95 theo bucket là 1050 ms, còn p95 của 1010 request gộp lại theo ví dụ là 100 ms. Đặt alias “p95 5 phút” cho một average các summary không làm nó thành quantile của tập request trong 5 phút.

Khi đọc query/widget/monitor, phân biệt:

| Đại lượng | Câu hỏi |
|---|---|
| p95 của distribution trong từng bucket | Vị trí p95 tại mỗi khoảng vẽ thay đổi thế nào? |
| p95 của distribution trên cả window | Vị trí p95 của tập observation trong window là bao nhiêu? |
| Max các p95 bucket đã có | P95 bucket nào cao nhất? |
| Average các summary p95 đã có | Trung bình những con số summary đó là bao nhiêu? |

Cần đối chiếu chế độ evaluation thực của nguồn distribution, không suy hoàn toàn từ một alias hoặc một phần cú pháp đã nhìn qua. Nếu dữ liệu đầu vào chỉ là gauge p95, nó không lấy lại distribution đã mất.

Distribution có cơ chế rollup riêng; không chép nguyên `.rollup(avg,60)` của gauge rồi giả định đang tính đúng quantile request toàn phút. Tài liệu [Rollup](https://docs.datadoghq.com/dashboards/functions/rollup/) nêu khác biệt tham số aggregator của distribution.

Khi zoom graph hoặc đổi timeframe, xem lại resolution và tập observation đang xét. Một đường mượt hơn không chứng minh các request chậm đã hết hoặc không từng tồn tại.

## 9. p99 ở traffic thấp có thể gần một observation cực trị

Số quan sát quyết định mức chi tiết có thể diễn giải. Với quy ước nearest-rank của bài:

| N | Vị trí p95 | Vị trí p99 | Điều cần lưu ý |
|---:|---:|---:|---|
| 20 | 19 | 20 | p99 trùng giá trị lớn nhất trong mẫu này |
| 100 | 95 | 99 | Một vài observation gần đuôi có ảnh hưởng lớn |
| 10000 | 9500 | 9900 | Có nhiều observation hơn để mô tả vùng đuôi đó |

Đây là ví dụ thống kê, không mô tả chính xác từng giá trị ước lượng của Datadog. Nó cho thấy vì sao cùng nhãn p99 có thể rất khác về lượng bằng chứng ở mỗi group/window.

Không có một số request tối thiểu chung làm mọi p99 “đủ tin cậy” cho mọi workload. Cần xem phân phối, sampling, nhịp dữ liệu và mức biến động chấp nhận được. Không dùng một rule volume tùy ý mà quên kiểm tra những giai đoạn ít request vẫn có tác động quan trọng.

Nếu muốn giảm nhiễu, có thể cân nhắc window, group hoặc một điều kiện volume phù hợp mục tiêu. Nhưng phải nói rõ điều gì không được phát hiện khi lượng request thấp, và cần đường nào theo dõi tình trạng đó.

Luôn đặt count/traffic cùng scope gần percentile khi điều tra. Count của toàn service không giải thích đủ p99 của một endpoint hiếm nếu hai panel lọc khác nhau.

## 10. Cấu hình monitor theo một đại lượng percentile rõ ràng

Metric threshold monitor trên distribution hỗ trợ đánh giá percentile trong khoảng thời gian; xem [Metric Monitor](https://docs.datadoghq.com/monitors/types/metric/) và [Distributions](https://docs.datadoghq.com/metrics/distributions/).

Thiết kế tham khảo cho lab:

| Mục cấu hình | Ý định |
|---|---|
| Source | Distribution `lab.checkout.request.duration` |
| Filter | `env:lab`, `service:checkout`, operation cụ thể nếu đó là câu hỏi |
| Statistic | p95 của distribution được chọn |
| Evaluation | Percentile của tập dữ liệu trong window theo chế độ nguồn hỗ trợ |
| Window | 5 phút trong ví dụ lab |
| Operator | Above, `>` |
| Warning/critical | 350 ms / 500 ms, chỉ là mốc minh họa |
| Warning/critical recovery | 300 ms / 400 ms nếu chọn dùng trong thiết kế lab |
| Missing data/volume | Chọn và ghi riêng, không tự điền latency 0 |

Thực hiện qua editor của metric monitor: chọn distribution, percentile và evaluation tương ứng, xem preview rồi đọc/export định nghĩa để biết query được lưu. Không tự thay bằng một average của p95 gauge mà vẫn giữ mô tả “p95 của request toàn window”.

Nếu quản lý bằng API, dùng định nghĩa xuất từ cấu hình đã chuẩn bị và đối chiếu schema hiện hành. Biểu thức metric ở mục 5 phục vụ đọc dữ liệu; query monitor phải thể hiện đúng chế độ evaluation mà nguồn distribution hỗ trợ.

“p95 trên 5 phút” không tự là “mọi phút trong 5 phút đều có p95 vượt 500 ms” hoặc “tình trạng đã xấu liên tục đúng 5 phút”. Window xác định tập tính; yêu cầu về độ kéo dài hoặc trạng thái là phần cấu hình cần hiểu riêng.

Recovery threshold là mốc bổ sung để rời trạng thái theo điều kiện tương ứng, không phải một con số giây chờ. Đối chiếu [Recovery thresholds](https://docs.datadoghq.com/monitors/guide/recovery-thresholds/) và thử cả điểm biên, chiều đi lên, chiều đi xuống.

## 11. Phần trăm request đạt mốc và p95 là hai cách đặt câu hỏi

Một percentile cho biết lượng thời gian ở một vị trí của phân phối. Một tỷ lệ “request dưới 500 ms” cho biết bao nhiêu observation thỏa một mốc cố định.

Ví dụ tự dựng, 100 request: 94 request ở 100 ms, 6 request ở 900 ms. Theo quy ước tính tay:

```text
p95 = 900 ms
Tỷ lệ dưới 500 ms = 94 / 100 = 94%
```

Hai số mô tả cùng tập theo hai hướng khác nhau. Nếu mốc cần bảo vệ là latency 500 ms, count good/total có thể giúp đo chính xác mục tiêu event-based đã định nghĩa, trong khi p95 hữu ích để xem vị trí phân phối dịch chuyển.

Datadog có threshold queries cho distribution khi chức năng phù hợp được bật, cho đếm observation theo một ngưỡng. Xem [Distributions — Threshold Queries](https://docs.datadoghq.com/metrics/distributions/#threshold-queries). Đây không phải phép đếm trên các con số p95 đã tổng hợp.

Không suy trực tiếp một cam kết SLO hoặc ngân sách lỗi từ việc một đường p95 có màu xanh trong một cửa sổ ngắn. Cần cùng tập sự kiện, tiêu chí good/bad, khoảng đánh giá và cách xử lý dữ liệu thiếu.

Cũng giữ rõ phép so: “dưới 500” và “không vượt 500” khác nhau với request đúng 500. Ties, quy ước quantile và ước lượng cần được hiểu khi kiểm chứng sát mốc.

## 12. Thiếu dữ liệu, timeout và đơn vị có thể làm percentile bị đọc sai

Một distribution không có observation trong window không mang ý nghĩa latency bằng 0. Nếu cần theo dõi hiện diện hoặc việc request ngừng tới, đó là câu hỏi bổ sung cho policy của monitor.

Các trường hợp cần phân biệt:

| Trường hợp | Nguy cơ khi chỉ nhìn percentile |
|---|---|
| Không có traffic hợp lệ | Không có tập đo mới nhưng tưởng request đều rất nhanh |
| Instrumentation chỉ ghi request hoàn tất | Timeout/hủy có thể nằm ngoài tập |
| Một group ngừng gửi | Percentile phần còn lại vẫn đẹp trong khi độ phủ giảm |
| Dữ liệu đến trễ | Graph lịch sử mở sau có thể khác dữ liệu đã sẵn lúc monitor đánh giá |
| Unit bị hiểu nhầm | Threshold lệch hệ số 1000 hoặc 1000000 |
| Filter chỉ success | Bỏ phần request lỗi/chậm khỏi câu hỏi đang cần hỏi |

Với lab unit milliseconds:

```text
500 ms = 0,5 s = 500000000 ns
```

Ghi unit số mà query/evaluation dùng, không chỉ label trên graph. Autoformat giúp đọc dễ nhưng không thay bước xác nhận nguồn và mốc thực được so.

Nếu thay đổi instrumentation để thêm timeout hoặc đổi ranh giới duration, phân phối mới có thể dịch chuyển vì định nghĩa tập đo đổi. Ghi version/contract để người xem lịch sử không tưởng mọi thay đổi đều là hiệu năng xấu đi.

Không thêm các observation 0 giả để lấp thời gian không có request. Chúng thay phân phối và có thể kéo percentile xuống, làm mất ý nghĩa của mục tiêu đo ban đầu.

## 13. Percentile cần đi cùng hình dạng phân phối

Hai tập duration có thể có cùng p95 nhưng khác p99, max hoặc số request. Một vài đường percentile không tái hiện toàn bộ hình dạng, nên cần cách xem phân phối khi điều tra.

Datadog có Distribution Widget và Heatmap Widget. Với Distribution Widget, cần phân biệt histogram của các point values với histogram của giá trị đã tổng hợp theo nhóm; xem [Distribution Widget](https://docs.datadoghq.com/dashboards/widgets/distribution/). Heatmap giúp theo dõi phân bố giá trị theo thời gian; xem [Heatmap Widget](https://docs.datadoghq.com/dashboards/widgets/heatmap/).

| Hình thức | Câu hỏi hữu ích |
|---|---|
| Timeseries p50/p95/p99 | Vị trí phân phối đổi lúc nào? |
| Distribution của duration points | Có mấy dải phổ biến, đuôi trải ra sao trong tập được chọn? |
| Heatmap duration | Dải chậm xuất hiện và biến mất trong thời gian nào? |
| Bảng percentile/count theo operation | Phạm vi nào cần thu hẹp điều tra? |

Đừng đưa average hoặc p95 từng host vào một histogram rồi gọi hình đó là phân phối mọi request. Khi đó mỗi đầu vào đã là summary của một host, có trọng số và thông tin khác observation request.

Màu heatmap thường cần đọc cùng legend/bin/query đang dùng. Vùng đậm không tự là trạng thái xấu; nó có thể chỉ có nhiều quan sát. Cắt trục để tập trung vùng latency thấp có thể giấu đuôi khỏi mắt người xem, không làm các request chậm hết tồn tại.

Không cộng p50, p95 và p99 thành một chỉ số hoặc thành 100%. Chúng là các vị trí trên cùng trục giá trị, không phải ba nhóm request loại trừ nhau.

## 14. Grouping giúp tìm phạm vi, đồng thời có thể chia nhỏ quá mức

Nếu p99 toàn service tăng, có thể tách theo những dimensions có ý nghĩa và thực query được:

```text
p99:lab.checkout.request.duration{env:lab,service:checkout} by {region}
p99:lab.checkout.request.duration{env:lab,service:checkout} by {version}
```

Query là mẫu lab chưa chạy. Giữ cùng time window, unit và các filter còn lại khi so; một panel lọc success và một panel gồm cả lỗi sẽ trả lời hai câu hỏi khác.

Phân chia có thể giúp tìm một region hoặc version có đuôi chậm. Nhưng mỗi group có count riêng; một endpoint hiếm có thể chỉ còn vài observation trong cả cửa sổ. Đừng lấy count toàn service làm bằng chứng độ phủ cho group nhỏ đó.

Một dịch chuyển percentile toàn service cũng có thể do thay đổi tỷ trọng workload. Ví dụ số request của một operation vốn chậm tăng lên, trong khi latency từng operation không đổi. Hệ thống vẫn có tập request với trải nghiệm khác trước, nhưng nguyên nhân có thể là mix lưu lượng thay vì từng operation tự chậm hơn.

Khi so version mới/cũ, xem chúng phục vụ tập request nào. Nếu version mới đang nhận loại request khác hoặc một vùng khác, chênh p99 chưa đủ chứng minh code mới gây chậm.

Ghi những tags cần cho hành động trước khi mở rộng bộ phân chiều. Không thêm user ID/request ID để có nhiều group rồi kỳ vọng percentile từng group giúp đại diện trải nghiệm chung.

## 15. Kiểm chứng bằng tập số biết trước và lịch sử có context

Một kế hoạch tốt có cả ví dụ đơn giản để hiểu arithmetic và lịch sử thực được phép để đánh giá tính hữu ích.

| Ca | Điều cần kiểm chứng |
|---|---|
| Mọi duration cùng 100 ms | Percentile biểu diễn cùng lượng thời gian, unit đúng |
| 95 giá trị 100 ms, 5 giá trị 1000 ms | Khác biệt giữa p95, p99 và average theo quy ước/ước lượng |
| Hai host có volume rất khác | Global percentile không bị thay bằng average summary |
| Hai bucket có volume khác | Whole-window percentile không bị hiểu thành avg p95 bucket |
| Window chỉ vài observation | Count/độ biến động được diễn giải rõ |
| Có timeout bị bỏ khỏi nguồn | Giới hạn quần thể được ghi nhận |
| Dữ liệu đến trễ hoặc group mất | Policy thiếu và timing được kiểm tra riêng |
| Thay version hoặc mix operation | Phân biệt tập đo đổi với từng loại request chậm hơn |

Datadog distribution dựa trên ước lượng DDSketch, nên không buộc số hiển thị phải khớp mọi chữ số của phép sort tính tay. Nguồn [DDSketch-based Metrics in APM](https://docs.datadoghq.com/tracing/guide/ddsketch_trace_metrics/) giải thích phần bảo đảm theo relative error của các percentile tương ứng. Kiểm tra sai lệch và điều kiện nguồn trước khi đặt kết luận ở một điểm sát threshold.

Với monitor, dùng preview và lịch sử evaluation của loại được hỗ trợ để xem cấu hình đang đánh giá thế nào. Giữ version query/options, scope và nhãn tình huống độc lập. Preview hiện tại không tự là bản ghi thông báo runtime của một cấu hình cũ.

Thử cả giá trị dưới, bằng và trên mốc; chiều tăng, giảm và recovery; khoảng thiếu dữ liệu; giờ ít và nhiều traffic. Nếu một ca chưa có lịch sử, ghi chưa kiểm chứng thay vì cho rằng nó đã đúng nhờ một ca khác.

Metric monitor dùng percentile aggregator không tạo snapshot graph trong thông báo theo ghi chú tại [Metric Monitor](https://docs.datadoghq.com/monitors/types/metric/). Chuẩn bị context hoặc link điều tra phù hợp thay vì dùng việc không có ảnh snapshot làm bằng chứng monitor không chạy.

## 16. Thiết kế tags và chi phí theo mức chi tiết thực cần

Phân phối có thể cần nhiều dimensions để điều tra, nhưng mỗi tổ hợp tag và cấu hình percentile phải được quản lý cùng mô hình dữ liệu và chi phí của tổ chức. Datadog mô tả các mô hình và cách tính liên quan tại [Custom Metrics Billing](https://docs.datadoghq.com/account_management/billing/custom_metrics/).

Không mặc định bật percentile và giữ mọi tag đều không thay đổi usage. Cũng không áp một công thức giá cố định cho mọi hợp đồng; xem mô hình đang dùng, dữ liệu usage và các chức năng cấu hình thực có.

Một thiết kế lab có thể bắt đầu với dimensions có mục đích:

```text
env: xác định môi trường
service/operation: xác định tập công việc cần theo dõi
region: so phạm vi vận hành
version: kiểm tra thay đổi triển khai khi cần
```

Mỗi dimension nên có lý do query hoặc hành động. Request ID, timestamp chi tiết hoặc định danh người dùng có thể tạo rất nhiều giá trị khác nhau và không phù hợp làm cách phân nhóm metric mặc định cho câu hỏi p95 dịch vụ.

Nếu có cấu hình loại tag khỏi tập query được, xem những monitor/dashboard nào đang cần tag đó trước thay đổi. Một metric vẫn đang được gửi không chứng minh mọi grouping cũ còn query được như trước.

Chọn thêm percentile theo mục đích: p50 giúp hiểu nền, p95/p99 giúp nhìn đuôi, nhưng không nhất thiết cần mọi percentile ở mọi màn hình. Việc bật/tắt chức năng trên tài khoản thật thuộc công việc cấu hình riêng; bài không thực hiện thay đổi usage hoặc billing.

## 17. Tình huống điều tra: p99 tăng nhưng p95 gần như không đổi

Giả sử một tập lab có khoảng 98% request nhanh và 2% request rất chậm. Theo ví dụ gần đúng, p95 có thể vẫn nằm ở phần nhanh trong khi p99 đã vào dải chậm. Người trực cần điều tra phần 2% đó thay vì kết luận dịch vụ ổn chỉ vì p95 giữ nguyên.

Một đường điều tra phù hợp:

1. Xác nhận source distribution và duration contract không vừa đổi.
2. Kiểm tra count, phạm vi window và unit của các panel.
3. Xem heatmap/distribution để xác định đuôi chậm mới hoặc dải thứ hai.
4. Tách theo operation/region/version được query được, luôn xem count từng group.
5. Đối chiếu logs/traces của phạm vi được phép để kiểm tra dependency, retry hoặc queue.
6. Xem error/timeout có nằm trong tập quan sát hay đang bị bỏ khỏi nguồn.
7. Ghi tác động và giả thuyết riêng, tránh gán nguyên nhân từ một đường percentile.

Ví dụ việc dải chậm tập trung ở một operation không tự chứng minh code operation hỏng; có thể operation nhận dữ liệu lớn hơn, gọi dependency khác hoặc vừa thay mix traffic. Cần thêm bằng chứng trước hành động sửa.

Nếu p99 chỉ tăng trong một window có rất ít request, ghi giới hạn độ phủ. Nếu tail thực kéo dài và có tác động, không loại nó như “chỉ 2%” mà bỏ qua mục tiêu phục vụ của nhóm.

Khi hồi phục, kiểm tra cả phân phối, count và tác động cần bảo vệ. Một đường p99 giảm có thể do operation chậm ngừng nhận traffic hoặc ngừng gửi telemetry, không chỉ do xử lý nhanh hơn.

## 18. Bài thực hành theo dõi percentile

**Bước 1 — Chọn câu hỏi.** Viết tập request và phần trải nghiệm cần biết: toàn service, một operation hay một region. Ghi vì sao chọn p95 hoặc p99 và hành động khi vượt mốc.

**Bước 2 — Kiểm tra nguồn.** Xác nhận distribution, unit, tags, sampling và các trường hợp timeout/lỗi được ghi. Nếu chỉ có average/p95 gauge, ghi giới hạn thay vì dựng một global percentile từ summary.

**Bước 3 — Tính tay bộ số.** Dùng nearest-rank minh họa của bài để so average/p50/p95/p99. Ghi rằng đây là quy ước học tập, còn sản phẩm có cơ chế ước lượng riêng.

**Bước 4 — Chuẩn bị panel lab.** Đặt p50/p95/p99 cùng count trên cùng filter/timeframe. Thêm distribution of points hoặc heatmap nếu có nguồn phù hợp; đọc rõ trục và loại dữ liệu đầu vào.

**Bước 5 — Thiết kế monitor.** Chọn percentile evaluation của distribution trên window cần xét, unit và threshold lab. Dùng editor và định nghĩa xuất ra để đọc cấu hình chính xác; chưa cần tạo monitor thật nếu phạm vi chỉ là thiết kế.

**Bước 6 — Đối chiếu lịch sử được phép.** Chọn nền, tail tăng, traffic thấp, deploy và thiếu/trễ dữ liệu nếu có. Đọc candidate cùng count/group; không chỉ tối ưu một sự cố đã biết.

**Bước 7 — Kiểm chứng trạng thái và thông báo riêng.** Nếu được giao triển khai lab, ghi transition, recovery và dữ liệu evaluation. Việc gửi thử chỉ thực hiện khi phạm vi đã bao gồm nơi nhận; bài hiện tại không gửi thông báo nào.

**Bước 8 — Báo phần đã làm và giới hạn.** Phân biệt query/monitor đã chuẩn bị, source đã đọc, preview đã xem và runtime/delivery đã thử. Ghi rõ những nhóm request chưa có độ phủ.

Một báo cáo đủ cụ thể có dạng: “Đã thiết kế panel p95/p99 trên distribution duration unit ms cùng count, chưa chạy query. Mẫu tính tay cho thấy average p95 theo host khác global p95. Monitor percentile 5 phút và mốc lab mới là thiết kế; chưa bật tính năng hoặc triển khai.”

## 19. Những cách hiểu cần tránh

| Cách hiểu | Câu hỏi kiểm tra lại |
|---|---|
| p95 là average của 95% request | Đang nói quantile hay average? |
| p95 tốt nghĩa không có request rất chậm | Phần đuôi còn lại, p99/max/count có gì? |
| Average p95 host là p95 toàn service | Có nguồn distribution gộp đúng tập observation không? |
| Weighted average p95 sẽ sửa được | Các summary có giữ đủ hình dạng để tính lại quantile không? |
| p99 ở 20 request tương đương p99 ở hàng vạn request | Lượng bằng chứng ở vùng đuôi là bao nhiêu? |
| P95 trong 5 phút nghĩa mọi phút đều vượt mốc | Evaluation đang tính đại lượng nào trong window? |
| Không có dữ liệu nghĩa latency 0 | Có observation hay policy/fill đang tạo số? |
| Log/span p95 phải bằng APM metric p95 | Hai nguồn có cùng scope và sampling không? |
| Nhãn ms đủ chứng minh threshold dùng ms | Unit số và phép chuyển thực là gì? |
| Chia rất nhiều group luôn giúp percentile tốt hơn | Count mỗi group và khả năng hành động còn đủ không? |

Các câu hỏi phục vụ việc học và kiểm chứng mà người học thực hiện. Chúng không ghi nhận một vòng Content QA chuyên môn của module đã chạy.

## 20. Mẫu bàn giao giám sát phân phối độ trễ

```text
Mục tiêu trải nghiệm / người sở hữu:
Nguồn: custom distribution, APM metric hoặc query sự kiện
Metric/operation và tập request:
Ranh giới duration / unit:
Một observation đại diện điều gì:
Lỗi, timeout, hủy, retry và sampling:
Tags query được / scope / grouping:

Percentile cần theo dõi và lý do:
Count/volume cùng phạm vi:
Window / resolution / evaluation mode:
Threshold, operator và recovery:
Missing-data/low-volume behavior:

Panel percentile / distribution of points / heatmap:
Nguồn logs/traces để điều tra tiếp:
Các fixture và lịch sử có context:
Kết quả đã quan sát / phần chỉ mới thiết kế:
Giới hạn độ phủ, ước lượng và dữ liệu trễ:

Tags/percentile configuration liên quan usage:
Phiên bản định nghĩa và thay đổi instrumentation:
Message/routing/delivery đã kiểm chứng hay chưa:
Cách khôi phục cấu hình và mốc rà soát:
```

Percentile giúp nhìn phần trải nghiệm mà average có thể làm khó thấy. Giữ đúng quần thể, nguồn distribution, cửa sổ và đơn vị; đọc nó cùng count và hình dạng phân phối. Khi monitor cũng thể hiện đúng đại lượng đó, nhóm vận hành có thể phát hiện và điều tra đuôi độ trễ mà không gán ý nghĩa sai cho một con số p95 hay p99.
