# Kết hợp metrics để xác định thời điểm và quy mô tác động

Một đường CPU tăng hoặc một monitor chuyển ALERT chưa cho biết sự cố bắt đầu lúc nào và bao nhiêu tác vụ bị ảnh hưởng. Muốn trả lời hai câu hỏi đó, cần kết hợp metrics có cùng phạm vi, hiểu đơn vị đếm và giữ rõ giới hạn của dữ liệu.

Trong Datadog, có thể đặt lưu lượng, lỗi, độ trễ, kết quả nghiệp vụ và tài nguyên cạnh nhau để dựng diễn biến. Metrics giúp xác định nơi cần điều tra sâu hơn; logs và traces có thể bổ sung chi tiết sau đó.

Bài học sử dụng tình huống giả định: thao tác tạo đơn hàng của checkout-api tăng lỗi và độ trễ trong một khu vực. Các tên metrics, số liệu, ngưỡng và mốc thời gian đều do bài học đặt ra để minh họa phương pháp, không phải dữ liệu mặc định của Datadog.

## 1. Chốt hai câu hỏi cần trả lời

Câu hỏi về thời điểm:

> Triệu chứng bắt đầu và kết thúc trong khoảng nào, với độ chính xác của dữ liệu đang có?

Câu hỏi về quy mô:

> Trong phạm vi đó, bao nhiêu yêu cầu hoặc tác vụ không đạt tiêu chí, nhóm nào chịu ảnh hưởng và mẫu số là bao nhiêu?

Một phát biểu mục tiêu:

```text
Service: checkout-api
Environment: prod
Thao tác: tạo đơn hàng
Phạm vi ban đầu: mọi region, sau đó tách nhóm
Cửa sổ điều tra: 08:45–09:30 UTC
Tiêu chí cần xem: lỗi kỹ thuật hoặc thời gian xử lý vượt ngưỡng đã chọn
```

Nếu chưa có định nghĩa “không đạt”, chưa thể tính quy mô một cách nhất quán. Timeout, HTTP error, request chậm và đơn hàng không hoàn tất là các hiện tượng liên quan nhưng không luôn trùng nhau.

Không dùng một số phần trăm thiếu mẫu số để mô tả ảnh hưởng. “Lỗi 5%” cần nói rõ 5% của request nào, trong thời gian nào, đếm ở đâu và có bao gồm retry không.

## 2. Chọn metrics theo vai trò

| Nhóm | Câu hỏi | Ví dụ khái niệm |
| --- | --- | --- |
| Lưu lượng | Có bao nhiêu hoạt động đang diễn ra? | Request, tác vụ bắt đầu |
| Lỗi | Hoạt động nào kết thúc không đạt? | Timeout, request lỗi |
| Độ trễ | Hoạt động mất bao lâu? | Phân bố duration, p95 |
| Kết quả nghiệp vụ | Người dùng nhận được kết quả mong muốn không? | Đơn hoàn tất đúng hạn |
| Hàng đợi | Công việc có tích tụ không? | Backlog, tuổi tác vụ |
| Tài nguyên | Hệ thống có dấu hiệu giới hạn năng lực không? | CPU, memory, connection pool |
| Thu thập | Dữ liệu có còn mới và đầy đủ không? | Điểm mới nhất, nguồn gửi còn hoạt động |

Bắt đầu từ triệu chứng gần kết quả người dùng, sau đó thêm tài nguyên để tìm hướng giải thích.

Ví dụ:

```text
Lỗi tạo đơn tăng.
Độ trễ cũng tăng.
Lượng request vẫn gần baseline.
Backlog tăng.
Connection pool bận nhiều hơn.
```

Chuỗi quan sát này có ích hơn việc chỉ nói “database có vấn đề”. Nó vẫn chưa chứng minh thứ tự nguyên nhân; cần giữ mỗi phát biểu ở mức bằng chứng đang có.

## 3. Lập hợp đồng ngữ nghĩa cho từng metric

Trước khi kết hợp, ghi lại metric đang đo gì:

| Thuộc tính | Câu hỏi |
| --- | --- |
| Đối tượng | Request ở gateway, service hay dependency? |
| Thời điểm ghi | Bắt đầu, kết thúc hay snapshot? |
| Đơn vị | Request, byte, giây, phần trăm hay tác vụ? |
| Kiểu dữ liệu | Count, rate, gauge hoặc distribution? |
| Phạm vi | Service, env, endpoint, region nào? |
| Retry | Có đếm mỗi attempt không? |
| Bao phủ | Có sampling hoặc nhánh chưa instrument không? |
| Tổng hợp | Cộng theo đâu, trung bình theo đâu? |

Datadog metric type ảnh hưởng cách truy vấn và hiển thị. COUNT mô tả số lần xuất hiện trong một khoảng; RATE chuẩn hóa theo giây; GAUGE là giá trị snapshot theo cách gửi tương ứng. Có thể xem type trong Metrics Catalog. [Metrics Types](https://docs.datadoghq.com/metrics/types/).

Một queue depth là gauge. Cộng các snapshot queue depth theo thời gian không tạo ra “số tác vụ đã bị chậm”. Một request rate là request/giây. Cộng các giá trị hiển thị mà không xét khoảng thời gian không tạo ra tổng request đúng.

Giữ rõ metric submission type và cách nó được biểu diễn trong ứng dụng. Không thay type của metric đang dùng chỉ để một phép tính trông đúng; cần kiểm tra định nghĩa và đường gửi trước.

## 4. Giữ cùng danh tính và phạm vi khi so sánh

Một bộ số liệu chỉ kết hợp được khi phạm vi tương thích.

```text
service = checkout-api
env = prod
operation = place_order
region = theo dữ liệu thực tế
```

Đây là quy ước ví dụ. Trong hệ thống thật, tên tag và endpoint có thể khác.

Các cặp dễ ghép sai:

| Metric thứ nhất | Metric thứ hai | Vấn đề |
| --- | --- | --- |
| Lỗi của riêng endpoint tạo đơn | Request của toàn service | Mẫu số pha loãng tỷ lệ |
| Region-a | Tất cả regions | Không cùng phạm vi |
| HTTP attempts tại gateway | Đơn hàng duy nhất | Khác đơn vị đếm |
| Tác vụ bắt đầu | Tác vụ hoàn tất cùng phút | Có độ trễ xử lý |
| CPU toàn host | Một container bị giới hạn | Khác tài nguyên |
| Duration tính bằng giây | Ngưỡng hiểu là mili giây | Sai đơn vị |

Nếu tags không có đủ ở một metric, không tự thêm giả định để ghép. Ghi rằng chưa thể tính theo chiều đó hoặc dùng một nguồn khác có ngữ nghĩa rõ hơn.

Cũng không cộng request ở gateway, service và dependency thành tổng request người dùng. Cùng một yêu cầu có thể xuất hiện ở nhiều tầng.

## 5. Chọn cửa sổ cố định và múi giờ rõ

Trong Datadog, có cửa sổ sliding, growing và fixed. Query chạy theo UTC, còn việc chọn time frame liên quan múi giờ trình duyệt và cách hiển thị đã chọn. [Custom Time Frames](https://docs.datadoghq.com/dashboards/guide/custom_time_frames/).

Đối với hồ sơ điều tra, ưu tiên ghi một cửa sổ cố định:

```text
2026-11-29 08:45:00–09:30:00 UTC
```

Cửa sổ nên có:

- Một đoạn baseline trước triệu chứng.
- Giai đoạn triệu chứng.
- Đoạn sau hành động hoặc sau khi tín hiệu thay đổi.
- Đủ dữ liệu để nhận ra pattern bình thường.

Không dùng “last 30 minutes” trong ghi chú lịch sử mà không ghi thời điểm quan sát. Người mở lại sau đó có thể thấy một tập dữ liệu khác.

Khi so nhiều graph, kiểm tra cửa sổ thực sự của từng widget. Việc chúng cùng nằm trên một dashboard không đủ để chứng minh mọi widget đang dùng cùng một phạm vi hoặc cùng bộ lọc.

## 6. Hiểu độ phân giải và rollup

Datadog dùng time aggregation cho metric queries. `.rollup()` cho phép chọn cách tổng hợp và interval theo điều kiện của truy vấn; interval mong muốn không thể nhỏ hơn mức rollup mà truy vấn đang áp dụng. [Rollup](https://docs.datadoghq.com/dashboards/functions/rollup/).

Hệ quả khi tìm thời điểm:

| Cách nhìn | Có thể thấy | Giới hạn |
| --- | --- | --- |
| Cửa sổ dài, bucket lớn | Xu hướng toàn giai đoạn | Một spike ngắn có thể bị làm phẳng |
| Cửa sổ hẹp, bucket nhỏ phù hợp dữ liệu | Điểm bắt đầu rõ hơn | Không tạo thêm dữ liệu chưa thu |
| Moving average | Giảm nhiễu | Có thể làm mờ ranh giới |
| Giá trị max trong bucket | Đỉnh cao | Không cho biết mọi request đều chịu mức đó |
| Giá trị avg trong bucket | Trung bình | Có thể che nhóm nhỏ rất xấu |

Không zoom đến mức giây rồi khẳng định thời điểm chính xác đến giây nếu nguồn chỉ có dữ liệu theo phút.

Một cách ghi:

> Bucket 09:05–09:06 là bucket đầu tiên có tỷ lệ lỗi vượt baseline trong dữ liệu đang xem. Mốc bắt đầu ở cấp request chưa được xác định.

Tốt hơn việc tự gán “sự cố bắt đầu đúng 09:05:00” từ một điểm tổng hợp.

## 7. Tách thời điểm triệu chứng khỏi thời điểm cảnh báo

Monitor có query, cửa sổ đánh giá và logic riêng. Trên status page, Evaluated Data thể hiện kết quả đánh giá; Source Data thể hiện dữ liệu truy vấn nền; Transitions thể hiện chuyển trạng thái theo group khi giao diện/monitor hỗ trợ. [Status Graphs](https://docs.datadoghq.com/monitors/status/graphs/).

Ví dụ:

```text
09:05–09:06: bucket lỗi đầu tiên tăng.
09:06–09:08: lỗi tiếp tục cao.
09:09: monitor chuyển ALERT.
09:10: người trực bắt đầu điều tra.
```

Bốn mốc không có cùng ý nghĩa:

| Mốc | Ý nghĩa |
| --- | --- |
| Triệu chứng trong dữ liệu | Hệ thống biểu hiện điều gì |
| Monitor chuyển trạng thái | Điều kiện đánh giá được thỏa |
| Thông báo | Cơ chế gửi tin hoạt động lúc nào |
| Người tiếp nhận | Đội bắt đầu biết và hành động lúc nào |

Khi tính cửa sổ ảnh hưởng, không tự lấy mốc alert làm điểm đầu. Khi đánh giá tốc độ phát hiện, giữ các mốc đó để biết độ trễ nằm ở đâu.

Tương tự, monitor recovery có thể xảy ra sau khi dữ liệu mới đã tốt lên vì cửa sổ vẫn chứa giai đoạn xấu. Hoặc trạng thái có thể chịu ảnh hưởng của missing data; cần đọc dữ liệu nguồn.

## 8. Dựng một bộ graph điều tra tối thiểu

Trong graph editor của Datadog, xác định metric, filter, time aggregation, space aggregation và function; đặt tiêu đề thể hiện nội dung. Metrics Explorer hoặc Notebook cũng có thể phục vụ khám phá. [Querying](https://docs.datadoghq.com/dashboards/querying/).

Một bộ graph gợi ý:

| Nhãn | Nội dung | Câu hỏi |
| --- | --- | --- |
| G1 | Tổng request và request/giây | Traffic tăng, giảm hay mất? |
| G2 | Request lỗi và tỷ lệ lỗi | Mức lỗi tuyệt đối và tương đối? |
| G3 | Phân bố duration hoặc p50/p95/p99 | Nhóm chậm lớn đến đâu? |
| G4 | Kết quả nghiệp vụ và backlog | Tác vụ cuối có bị chặn không? |
| G5 | Tài nguyên/dependency có liên quan | Hướng giải thích nào cần kiểm tra? |

Không nhất thiết chồng cả năm lên một trục. Request/giây, phần trăm và mili giây khác đơn vị. Dùng các graph cạnh nhau với trục và chú giải rõ thường dễ đọc hơn.

Đặt cùng time range và bộ lọc có ý nghĩa. Nếu G5 là dependency khác, nêu rõ quan hệ thay vì đặt tên giống các graph của service chính.

## 9. Ví dụ query với metric giả định

Giả sử hệ thống đã gửi hai metrics đếm, cùng phạm vi và cùng đơn vị:

```text
example.checkout.requests
example.checkout.errors
```

Metric errors đếm tập con request lỗi theo định nghĩa đã thống nhất; requests đếm toàn bộ request ở cùng điểm đo. Các tên này không có sẵn trong Datadog.

Một hình thức truy vấn minh họa:

```text
a = sum:example.checkout.requests{service:checkout-api,env:prod,operation:place_order} by {region}.as_count()

b = sum:example.checkout.errors{service:checkout-api,env:prod,operation:place_order} by {region}.as_count()

formula = 100 * b / a
```

Dùng từng query và formula trong editor theo dữ liệu thực tế, không dán toàn bộ khối như một truy vấn duy nhất. Tử số và mẫu số phải có cùng scope, grouping và bucket phù hợp.

Với monitor, `.as_count()` còn có evaluation path riêng ảnh hưởng thứ tự cộng và chia. Tài liệu Datadog phân biệt tỷ lệ của tổng với phép tổng hợp sau khi chia từng điểm. [as_count() in Monitor Evaluations](https://docs.datadoghq.com/monitors/guide/as-count-in-monitor-evaluations/).

Không coi việc query không báo lỗi cú pháp là xác nhận số liệu đúng. Hãy so một cửa sổ nhỏ với số liệu nguồn hoặc phép tính độc lập có cùng định nghĩa.

Nếu mẫu số bằng không hoặc chưa có dữ liệu, không tự diễn giải thành 0% lỗi.

## 10. Tính tỷ lệ từ tổng tử số và mẫu số phù hợp

Hai nhóm trong một cửa sổ giả định:

| Region | Request | Request lỗi | Tỷ lệ lỗi |
| --- | ---: | ---: | ---: |
| region-a | 10.000 | 2.000 | 20,0% |
| region-b | 90.000 | 90 | 0,1% |

Tỷ lệ toàn phạm vi:

```text
(2.000 + 90) / (10.000 + 90.000)
= 2.090 / 100.000
= 2,09%
```

Trung bình đơn giản hai tỷ lệ là 10,05%, không phải tỷ lệ request lỗi của toàn bộ 100.000 request.

Hai số toàn cục và theo region đều có giá trị:

- 2,09% mô tả tổng request ở phạm vi gộp.
- 20% cho biết region-a bị ảnh hưởng nặng.
- Region-a chiếm 10% traffic trong bảng, nhưng không thể từ đó suy ra đúng 10% người dùng.

Nếu chỉ xem toàn hệ thống, có thể đánh giá thấp mức độ đối với một nhóm. Nếu chỉ xem nhóm tệ nhất, có thể mô tả quá rộng ảnh hưởng cho toàn bộ khách hàng.

Ghi cả bức tranh tổng và nhóm bị ảnh hưởng.

## 11. Dùng độ trễ để mô tả thời gian, không suy ra số lượng tùy ý

p95 là một vị trí trong phân bố duration của phạm vi đang đo. p95 tăng cho thấy phần đuôi của phân bố thay đổi, nhưng không trực tiếp trả lời bao nhiêu request vượt ngưỡng nghiệp vụ cụ thể.

Không tính p95 toàn service bằng trung bình p95 của các host. Cần nguồn phân bố phù hợp. Datadog distributions hỗ trợ percentile aggregation trên dữ liệu tổng hợp toàn phạm vi theo cấu hình. [Distributions](https://docs.datadoghq.com/metrics/distributions/).

Ví dụ:

```text
Ngưỡng điều tra: request mất hơn 2 giây.
p95 quan sát: 3 giây.
```

Không thể chỉ từ hai số này tính chính xác số request trên hai giây. Cần số đếm vượt ngưỡng hoặc phân bố có khả năng truy vấn thích hợp.

Với distribution đã bật percentile functionality, Datadog có threshold queries để đếm giá trị thỏa điều kiện số. [Distribution Threshold Queries](https://docs.datadoghq.com/metrics/distributions/#threshold-queries).

Điều kiện quan trọng: đơn vị mẫu distribution phải phù hợp. Nếu mỗi request gửi nhiều mẫu duration khác nhau hoặc chỉ một phần request được đo, count của mẫu không tự bằng toàn bộ request.

## 12. Không cộng request lỗi với request chậm khi chưa biết phần trùng

Giả sử trong cửa sổ sự cố có:

```text
N = tổng request.
E = request lỗi.
S = request chậm hơn ngưỡng.
I = request vừa lỗi vừa chậm.
```

Số request gặp ít nhất một trong hai điều kiện:

```text
Affected = E + S − I
```

Đây là phép tính tập hợp, không phải một tính năng tự động ghép mọi metrics.

Nếu hai counters riêng không cho biết phần giao, chưa thể tính chính xác. Có thể nêu khoảng:

```text
max(E, S) ≤ Affected ≤ min(N, E + S)
```

Điều kiện của khoảng là E và S đều đếm request duy nhất trong cùng tập N, không đếm thêm attempts hoặc nhiều mẫu cho một request.

Ví dụ E = 4.200, S = 15.000, N = 120.000:

```text
Ít nhất 15.000 và không quá 19.200 request gặp một trong hai điều kiện,
nếu các định nghĩa và tập đếm tương thích.
```

Nếu có nguồn đo phần giao I = 3.000:

```text
Affected = 4.200 + 15.000 − 3.000 = 16.200 request.
```

Không tự tạo I bằng cách nhìn hai đường biểu đồ trùng nhau theo thời gian. Cần instrumentation hoặc nguồn sự kiện có thể phân loại cùng request.

## 13. Tình huống: từ nhiều metrics đến một cửa sổ ảnh hưởng

Bảng dưới là dữ liệu minh họa đã được tổng hợp theo các khoảng năm phút có nhãn rõ:

| Khoảng UTC | Request | Lỗi | Chậm trên 2 giây | Vừa lỗi vừa chậm |
| --- | ---: | ---: | ---: | ---: |
| 09:00–09:05 | 60.000 | 120 | 600 | 40 |
| 09:05–09:10 | 60.000 | 2.400 | 9.000 | 1.800 |
| 09:10–09:15 | 60.000 | 1.800 | 6.000 | 1.200 |
| 09:15–09:20 | 60.000 | 120 | 600 | 40 |

Giả sử mỗi cột đếm request duy nhất tại cùng điểm đo và bộ phân loại có thể xác định phần giao. Trong một hệ thống thật, cần chứng minh các điều kiện này trước khi tính.

Tính tỷ lệ lỗi:

```text
09:00–09:05: 120 / 60.000 = 0,2%
09:05–09:10: 2.400 / 60.000 = 4,0%
09:10–09:15: 1.800 / 60.000 = 3,0%
09:15–09:20: 120 / 60.000 = 0,2%
```

Nếu quy ước điều tra chọn hai buckets 09:05–09:15 là giai đoạn triệu chứng tăng rõ:

```text
Tổng request = 120.000
Request lỗi = 4.200
Request chậm = 15.000
Vừa lỗi vừa chậm = 3.000

Request gặp lỗi hoặc chậm = 16.200
Tỷ lệ trong cửa sổ = 16.200 / 120.000 = 13,5%
Tỷ lệ lỗi riêng = 4.200 / 120.000 = 3,5%
```

Không gọi 13,5% là tỷ lệ người dùng bị ảnh hưởng. Nó là tỷ lệ request theo định nghĩa của bảng.

Cũng không gọi toàn bộ 16.200 request là “lỗi do sự cố” nếu baseline đã có request chậm/lỗi. Đây là tổng request không đạt tiêu chí trong cửa sổ được chọn.

## 14. Phân biệt tổng không đạt với phần tăng so baseline

Trong bảng, baseline lỗi là 0,2%. Nếu giả định cơ cấu request và điều kiện bình thường tương đương, số lỗi kỳ vọng ở 120.000 request có thể ước tính:

```text
120.000 × 0,2% = 240 lỗi
```

Phần tăng quan sát so ước tính baseline:

```text
4.200 − 240 = 3.960 lỗi
```

Ba số có ý nghĩa khác nhau:

| Số liệu | Ý nghĩa |
| --- | --- |
| 4.200 | Tổng request lỗi quan sát trong cửa sổ |
| 240 | Ước tính lỗi baseline theo giả định |
| 3.960 | Phần tăng so ước tính baseline |

Không thể gắn nhãn cho chính xác 3.960 request nào chỉ từ phép trừ này. Đây là ước tính tổng hợp, không phải phân loại nhân quả ở cấp request.

Nếu traffic chuyển sang một endpoint khó hơn hoặc nhóm khách hàng khác, baseline 0,2% có thể không còn phù hợp. Khi đó, cần tính theo cohort hoặc nêu giới hạn của ước tính.

Trong thông tin incident, có thể báo cả tổng và mức tăng:

> Có 4.200 request lỗi trong cửa sổ 09:05–09:15 UTC. So với baseline 0,2% và giả định cơ cấu traffic tương đương, phần lỗi tăng ước tính khoảng 3.960. Đây chưa phải xác định nguyên nhân cho từng request.

## 15. Khoanh vùng thời gian mà không tạo độ chính xác giả

Từ bảng năm phút, biết hai buckets có mức lỗi tăng rõ. Chưa thể khẳng định request lỗi đầu tiên xuất hiện đúng 09:05:00 hoặc mọi ảnh hưởng kết thúc đúng 09:15:00.

Lý do:

- Một bucket có thể chứa cả đoạn tốt và xấu.
- Giá trị trung bình có thể che một spike ngắn.
- Tiêu chí vượt ngưỡng của bucket không bằng thời điểm từng request đổi trạng thái.
- Dữ liệu có thể được ghi khi request kết thúc.
- Một số metrics có interval hoặc độ trễ khác.

Cách tiến tiếp:

1. Thu hẹp cửa sổ quanh ranh giới.
2. Chọn độ phân giải phù hợp với nguồn.
3. Giữ nguyên scope và định nghĩa.
4. Xem request count cùng error count để phát hiện dữ liệu thưa.
5. Nếu cần chính xác hơn, đối chiếu logs/traces hoặc sự kiện nghiệp vụ.
6. Ghi mốc quan sát cùng độ chính xác.

Ví dụ kết luận ban đầu:

```text
Theo dữ liệu tổng hợp năm phút, mức lỗi tăng rõ ở hai buckets 09:05–09:15.
Cần xem dữ liệu chi tiết quanh đầu và cuối khoảng để xác định ranh giới tốt hơn.
Chưa coi đây là timestamp chính xác của request đầu/cuối bị ảnh hưởng.
```

Nếu sau đó có log xác nhận timeout đầu tiên lúc 09:05:42, đó là “timeout đầu tiên tìm thấy trong phạm vi truy vấn”, chưa tự trở thành request đầu tiên của toàn hệ thống nếu log coverage chưa đầy đủ.

## 16. Xem tỷ lệ cùng lưu lượng để phân biệt các kiểu tác động

| Lưu lượng | Tỷ lệ lỗi | Khả năng cần điều tra |
| --- | --- | --- |
| Tăng | Tăng | Tải hoặc cơ cấu công việc có thể đổi |
| Ổn định | Tăng | Có regression hoặc vấn đề dependency cần xem |
| Giảm | Giảm | Có thể người dùng không tiếp cận được hoặc rời bỏ |
| Giảm mạnh | Không có điểm lỗi | Có thể mất traffic hoặc telemetry |
| Tăng | Giảm | Tỷ lệ đẹp hơn nhưng số lỗi tuyệt đối vẫn có thể tăng |

Ví dụ:

```text
Trước: 100.000 request, 1.000 lỗi → 1%.
Sau:   500.000 request, 2.500 lỗi → 0,5%.
```

Tỷ lệ giảm nhưng số request lỗi tăng. Với người hỗ trợ khách hàng, khối lượng lỗi tuyệt đối vẫn quan trọng.

Ngược lại, từ 100.000 request xuống 100 request và 0 lỗi không đủ để nói dịch vụ đã phục hồi. Cần xem đường truy cập, routing và kết quả người dùng.

Một bộ graph tốt giữ cả tử số và mẫu số thay vì chỉ có phần trăm.

## 17. Tách nhóm để xác định phạm vi tác động

Sau khi thấy biến động toàn service, chia theo các chiều phù hợp:

- Region hoặc availability zone.
- Endpoint/operation.
- Version.
- Loại client hoặc phương thức truy cập.
- Dependency hoặc routing.
- Feature flag nếu dữ liệu có.
- Nhóm nghiệp vụ được xác định phù hợp.

Không chia mọi metric theo mọi tag ngay từ đầu. Chọn chiều có khả năng phân biệt phạm vi ảnh hưởng.

Một trình tự:

```text
Toàn service
→ region
→ endpoint trong region xấu
→ version hoặc đường xử lý của endpoint đó
```

Với mỗi bước, giữ tổng của nhóm và số request. Một nhóm có 1 lỗi trên 2 request đạt 50% nhưng có độ lớn khác nhóm có 20.000 lỗi trên 100.000 request.

Nếu dữ liệu không có tag version ở request metric, không lấy version ở một metric khác rồi tự ghép mỗi điểm như thể có quan hệ một-một. Ghi rõ nguồn nào có thể hỗ trợ cohort comparison.

Phân nhóm cũng giúp tránh hiệu ứng cơ cấu: tỷ lệ tổng thể có thể đổi do tỷ trọng nhóm, dù tỷ lệ từng nhóm không đổi.

## 18. Request bị ảnh hưởng không bằng người dùng bị ảnh hưởng

Metrics đếm request thường không giữ danh tính người dùng để tính distinct users.

Ví dụ:

```text
Một người dùng retry 10 lần, cả 10 đều lỗi.
Mười người dùng khác mỗi người gặp một lỗi.
```

Cả hai tình huống đều có 10 request lỗi nhưng số người khác nhau.

Tương tự:

- Một request có thể phục vụ nhiều người trong tác vụ tổng hợp.
- Một người dùng có nhiều session hoặc thiết bị.
- Một đơn hàng có nhiều API calls.
- Client có thể tự retry mà người dùng không thấy.
- Một timeout có thể xảy ra sau khi thao tác nghiệp vụ đã thành công.

Nếu cần số người hoặc đơn bị ảnh hưởng, dùng nguồn có định danh và cơ chế đếm phù hợp, chẳng hạn dữ liệu nghiệp vụ, RUM hoặc logs được xử lý theo chính sách. Nêu rõ độ bao phủ và định nghĩa.

Không thêm user ID hoặc order ID làm tag cho mọi metric chỉ để giải quyết một câu hỏi điều tra. Chi tiết có cardinality cao thường phù hợp hơn với nguồn sự kiện chuyên dụng; chọn thiết kế dựa trên nhu cầu và chi phí.

Nếu chỉ có request metrics, kết luận hợp lệ là quy mô request, không tự đổi thành quy mô người dùng.

## 19. Phân biệt entry request, internal calls và retry

Một hành trình tạo đơn có thể gồm:

```mermaid
flowchart LR
    U[Client] --> G[Gateway]
    G --> C[checkout-api]
    C --> I[inventory-api]
    C --> P[payment-api]
    C --> DB[(orders-db)]
```

Cùng hành trình có thể tạo nhiều metrics ở các tầng.

Nếu cộng errors của checkout-api, inventory-api và payment-api, có thể đếm nhiều lần một yêu cầu đầu vào. Nếu client retry, một tác vụ người dùng tạo nhiều entry attempts.

Chọn điểm đo theo câu hỏi:

| Câu hỏi | Điểm đo cần xem xét |
| --- | --- |
| Bao nhiêu lần gọi vào thất bại? | Entry point đã xác định |
| Dependency nào lỗi nhiều? | Calls ở dependency tương ứng |
| Tác vụ người dùng thất bại bao nhiêu? | Nguồn nghiệp vụ có đơn vị tác vụ |
| Retry tạo thêm tải bao nhiêu? | Attempt counters với quan hệ phù hợp |

Khi chưa có số tác vụ duy nhất, báo attempts. Đó vẫn là số liệu hữu ích về tải và trải nghiệm có thể bị ảnh hưởng.

Không chia errors của dependency cho requests ở gateway nếu một request gateway có thể gọi dependency nhiều lần. Tỷ lệ đó có thể vượt 100% mà phép chia vẫn đúng về số học nhưng không có nghĩa “phần trăm request lỗi” như người đọc tưởng.

## 20. Tác vụ bất đồng bộ cần hai cửa sổ liên quan

Với xử lý nền, metric “tác vụ hoàn tất trong phút này” có thể thuộc tác vụ bắt đầu từ nhiều phút trước.

Nếu so:

```text
completed trong 09:10–09:15 / started trong 09:10–09:15
```

kết quả là tỷ lệ throughput giữa hai dòng trong cửa sổ, không mặc nhiên là tỷ lệ hoàn tất của cohort bắt đầu lúc đó.

Để đánh giá kết quả cohort, cần liên kết tác vụ bắt đầu với trạng thái cuối và đợi đủ thời gian quan sát.

Metrics vẫn hữu ích để khoanh vùng:

| Metric | Vai trò |
| --- | --- |
| Arrivals | Công việc mới đến |
| Completion rate | Năng lực xử lý quan sát |
| Backlog | Công việc đang chờ theo định nghĩa queue |
| Age of oldest item | Tác vụ cũ có bị giữ lâu không |
| Failure/dead-letter | Nhóm không hoàn tất theo đường thường |
| Business completion | Kết quả cuối phù hợp |

Một API có thể hết lỗi từ 09:15, trong khi backlog cũ còn ảnh hưởng đến 09:27. Cửa sổ ảnh hưởng của người dùng cũ không nhất thiết kết thúc cùng request metric.

Ghi hai phạm vi: request mới và tác vụ tồn từ cửa sổ sự cố.

## 21. Dùng tài nguyên để giải thích, không thay thế đo tác động

CPU, memory, IO và connection pool giúp đặt giả thuyết. Chúng không trực tiếp đo số người dùng gặp vấn đề.

Một cách đối chiếu:

```text
09:04: connection pool bắt đầu tăng.
09:05: request chậm và lỗi tăng.
09:06: retry rate tăng.
09:07: CPU tăng.
```

Nếu dữ liệu đủ độ phân giải và cùng phạm vi, chuỗi này gợi ý CPU có thể là hậu quả của retry thay vì tác nhân ban đầu. Cần kiểm tra thêm cơ chế.

Nhưng nếu các metrics có chu kỳ thu khác nhau, không xếp thứ tự chắc chắn từ khoảng cách vài giây giữa các điểm.

Đồng thời, aggregate tài nguyên có thể che mất một phần tử:

| Giá trị tổng | Điều có thể bị che |
| --- | --- |
| CPU trung bình thấp | Một core hoặc container bão hòa |
| Memory toàn host còn nhiều | Container chạm limit |
| Pool trung bình bình thường | Một instance hết connection |
| Disk tổng dung lượng còn | Một volume cụ thể đầy hoặc IO chậm |
| Queue trung bình giảm | Một partition bị kẹt |

Dùng nhóm phù hợp với kiến trúc và câu hỏi, tránh gộp trước khi hiểu phạm vi.

## 22. Dữ liệu thiếu và interpolation không phải bằng chứng hoạt động

Datadog có các cơ chế như `fill()` với linear, last, zero hoặc null, cùng `default_zero()` cho một số tình huống. Chúng thay đổi cách biểu diễn/xử lý khoảng trống, không tạo thêm quan sát thật. [Interpolation](https://docs.datadoghq.com/dashboards/functions/interpolation/).

Khi thấy một đoạn phẳng:

- Có dữ liệu thật hay giá trị được điền?
- Nguồn còn gửi không?
- Có instance ngừng báo cáo không?
- Tag hoặc metric name có đổi không?
- Query có bỏ sót version mới không?
- Có bucket mới chưa đủ dữ liệu không?

Không dùng zero-fill để biến “chưa biết” thành “không có lỗi”. Với tỷ lệ, thiếu tử số hoặc mẫu số có thể làm kết quả trông khỏe theo cách không có căn cứ.

Mẫu ghi giới hạn:

> Trong 09:12–09:14, request metric thiếu dữ liệu của một nhóm instance. Chưa tính tỷ lệ ảnh hưởng đầy đủ cho đoạn này. Các tổng số hiện tại chỉ áp dụng phần có dữ liệu được xác nhận.

Câu này tốt hơn một tổng số chính xác bề ngoài nhưng không nói khoảng trống.

Nếu dữ liệu đến trễ, cập nhật phép tính khi cửa sổ đã hoàn chỉnh và ghi thời điểm chốt số liệu.

## 23. Phân biệt biến động thật với thay đổi cách đo

Một metric có thể đổi vì instrumentation:

- Thay điểm ghi từ request start sang request end.
- Đổi định nghĩa error.
- Bắt đầu đếm retry riêng.
- Đổi đơn vị duration.
- Thêm hoặc bỏ một nhóm traffic.
- Đổi tag name hoặc service name.
- Thay công cụ gửi dữ liệu hoặc normalization.

Ví dụ, error rate tăng đúng lúc thêm một loại lỗi vào bộ đếm chưa đủ để kết luận chất lượng ứng dụng giảm tương ứng. Cần xác định thay đổi định nghĩa.

Ngược lại, một phép đo mới có thể làm lộ ảnh hưởng đã tồn tại trước đó. Đừng phủ nhận vấn đề chỉ vì đường metric mới xuất hiện.

Hồ sơ metric nên giữ định nghĩa và mốc thay đổi instrumentation. Khi phải so trước/sau qua một mốc như vậy, nêu rõ phần nào còn so trực tiếp được và phần nào không.

Không chỉnh graph để hai giai đoạn có hình dạng giống nhau nếu đơn vị hoặc ngữ nghĩa đã đổi. Sửa cách đo và giải thích dữ liệu là hai việc cần làm rõ ràng.

## 24. Viết kết luận với đơn vị và giới hạn

Một mẫu kết luận cho dữ liệu minh họa:

```text
Phạm vi:
checkout-api / prod / thao tác tạo đơn.
Các region được nêu riêng trong bảng phân nhóm.

Thời gian:
Dữ liệu tổng hợp năm phút cho thấy hai buckets 09:05–09:15 có mức lỗi tăng rõ.
Đang dùng UTC. Chưa xác định timestamp đầu/cuối ở cấp request.

Quy mô request:
120.000 request trong cửa sổ được chọn.
4.200 request lỗi, tỷ lệ 3,5%.
15.000 request vượt 2 giây.
Nếu phần giao được xác nhận là 3.000 request,
có 16.200 request lỗi hoặc chậm, tương đương 13,5%.

So baseline:
Lỗi baseline 0,2%.
Phần tăng ước tính 3.960 lỗi dưới giả định cơ cấu traffic tương đương.

Giới hạn:
Không đổi số request thành số người dùng.
Không cộng thêm dependency calls.
Chưa xác định nguyên nhân chỉ từ tương quan metrics.
Tác vụ bất đồng bộ cũ cần cửa sổ ảnh hưởng riêng.

Bằng chứng:
Liên kết graphs với query, filter, time range và đơn vị.
Nguồn xác nhận định nghĩa metric và phần giao nếu có.
```

Nếu không có metric phần giao, thay phép tính chính xác bằng khoảng 15.000–19.200 request cùng điều kiện đã nêu. Không giữ một số minh họa như thể đó là dữ liệu thực.

Một hồ sơ có khoảng và giới hạn đúng đáng tin hơn một con số sai nhưng trông chính xác.

## 25. Chuyển sang logs, traces và thay đổi bằng câu hỏi cụ thể

Sau khi metrics khoanh vùng được thời gian và cohort, có thể mở rộng:

| Phát hiện từ metrics | Câu hỏi tiếp theo |
| --- | --- |
| Region-a xấu, region-b bình thường | Routing, version hoặc dependency có gì khác? |
| Chậm tăng trước lỗi | Request chờ ở bước nào? |
| Lỗi tăng nhưng traffic ổn định | Loại lỗi nào chiếm phần tăng? |
| Traffic vào giảm nhưng người dùng báo lỗi | Lỗi nằm trước điểm đo nào? |
| Backlog tăng trong khi API xanh | Tác vụ nền đang chờ gì? |
| Thay đổi chỉ ở một version | Có cơ chế nào giải thích khác biệt? |

Giữ nguyên cửa sổ và phạm vi khi chuyển công cụ. Nếu mở rộng, ghi lý do.

Metrics tổng hợp không xác định từng request. Logs hoặc traces có thể cung cấp mẫu để kiểm tra cơ chế nhưng không tự thay thế tổng số đã đếm, nhất là khi có sampling.

Thay đổi xảy ra gần thời điểm bất thường là ứng viên điều tra. Chỉ từ hai đường cùng tăng chưa thể kết luận một đường gây đường kia.

## 26. Bài thực hành: dựng bảng tác động từ dữ liệu

Dùng dữ liệu học tập hoặc service đã được phép quan sát. Không cần tạo lỗi thực để làm bài.

### Bước 1: Chọn câu hỏi và scope

Ghi service, môi trường, thao tác, cửa sổ và định nghĩa không đạt. Chọn đơn vị request hoặc tác vụ.

### Bước 2: Kiểm tra metrics

Ghi type, unit, điểm đo, tags, retry và độ bao phủ. Chỉ ra cặp metric nào có thể kết hợp.

### Bước 3: Dựng ba graph đầu

Traffic, error count/rate và latency. Giữ bộ lọc, cửa sổ và độ phân giải phù hợp.

### Bước 4: Khoanh vùng thời gian

Tìm buckets đầu/cuối có biến động theo tiêu chí. Ghi độ chính xác và lý do chưa thể đưa timestamp chi tiết hơn.

### Bước 5: Tính quy mô

Tính tổng request và lỗi theo cùng cửa sổ. Nếu tính lỗi hoặc chậm, xác định có phần giao hay chỉ có thể nêu khoảng.

### Bước 6: Phân nhóm

Chọn một chiều có ý nghĩa như region hoặc endpoint. So tổng và nhóm xấu với mẫu số rõ.

### Bước 7: Kiểm tra phần bị bỏ sót

Xem dữ liệu thiếu, retry, dependency calls, tasks bất đồng bộ và thay đổi instrumentation.

### Bước 8: Viết kết luận

Dùng mẫu phạm vi, thời gian, số lượng, tỷ lệ, baseline và giới hạn. Thêm một câu hỏi cụ thể cần logs/traces hỗ trợ.

Sản phẩm bài thực hành là bộ graph nhỏ và một bảng tác động có thể được người khác kiểm tra lại.

## 27. Những suy luận cần tránh

| Suy luận | Cách sửa |
| --- | --- |
| “Monitor alert lúc nào thì ảnh hưởng bắt đầu lúc đó” | Tách source data với thời điểm đánh giá |
| “Một điểm graph là timestamp chính xác” | Ghi bucket và độ phân giải |
| “CPU tăng nghĩa là người dùng bị ảnh hưởng” | Kiểm tra request và kết quả người dùng |
| “Tỷ lệ giảm là số lỗi giảm” | Xem cả count và mẫu số |
| “Trung bình các tỷ lệ là tỷ lệ tổng” | Tính từ tổng tử số/mẫu số phù hợp |
| “Trung bình p95 là p95 toàn hệ thống” | Dùng nguồn phân bố đúng phạm vi |
| “Lỗi cộng chậm là tổng ảnh hưởng” | Loại phần trùng hoặc nêu khoảng |
| “Request lỗi bằng số người dùng lỗi” | Dùng nguồn distinct phù hợp |
| “Không có điểm là không có lỗi” | Kiểm tra freshness và khoảng trống |
| “Cộng errors mọi service là tổng request lỗi” | Chọn điểm đo, tránh đếm nhiều tầng |
| “Completed/started cùng phút là completion rate của cohort” | Xét quan hệ cohort và thời gian xử lý |
| “Hai metrics tăng cùng lúc là có nguyên nhân” | Đặt giả thuyết và kiểm tra cơ chế |

Kết hợp metrics đạt mục đích khi đội có thể mô tả thời gian và quy mô bằng đúng đơn vị, cùng phạm vi và mức chắc chắn phù hợp. Những con số đó tạo điểm xuất phát rõ ràng cho điều tra chi tiết, đánh giá phục hồi và ghi nhận ảnh hưởng thực tế.
