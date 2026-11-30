# Điều tra dữ liệu lệch giữa dashboard, monitor và SLO

Dashboard hiển thị 1% lỗi, monitor đang ALERT, còn SLO cho biết mức đạt mục tiêu khác hẳn. Ba kết quả có thể xuất phát từ một cấu hình sai, nhưng cũng có thể đều đúng vì đang đo các câu hỏi khác nhau. Nếu sửa ngưỡng chỉ để màu sắc trùng nhau, đội vận hành có thể che mất một sự cố thật hoặc làm thay đổi ý nghĩa SLO.

Bài học thuộc chương **Vận hành và khắc phục**, hướng dẫn đối chiếu dữ liệu trong Datadog theo một trình tự có bằng chứng: nguồn, phạm vi, thời gian, toán học, chính sách dữ liệu thiếu và trạng thái. Trọng tâm là giải thích kết quả, sửa đúng phần sai và kiểm chứng khả năng sử dụng sau thay đổi.

Các tên metric, tags, mốc thời gian và số liệu trong bài đều là giả định học tập. Ví dụ query không bảo đảm tồn tại trong tài khoản. Không cần tạo monitor, sửa SLO hoặc thay dashboard production để hoàn thành bài.

## 1. Phân biệt giá trị hiển thị, kết quả đánh giá và chỉ số mục tiêu

Ba đối tượng thường có vai trò khác nhau:

| Đối tượng | Câu hỏi thường trả lời | Thông tin cần đọc |
|---|---|---|
| Dashboard widget | Dữ liệu trong phạm vi đang chọn trông thế nào? | Query, nguồn, bộ chọn thời gian, phép giảm về một giá trị |
| Monitor | Điều kiện cảnh báo có thỏa trong lần đánh giá không? | Query, cửa sổ đánh giá, ngưỡng, group và chính sách trạng thái |
| SLO | Mức đạt SLI trong kỳ mục tiêu là bao nhiêu? | Loại SLO, định nghĩa good/bad hoặc uptime, kỳ và target |

Một dashboard có thể hiển thị điểm cuối, trung bình hoặc giá trị tổng hợp. Query Value widget của Datadog cho phép lựa chọn cách giảm dữ liệu trong cửa sổ; một số lớn trên màn hình không mặc định là giá trị tức thời. [Tài liệu Query Value Widget](https://docs.datadoghq.com/dashboards/widgets/query_value/).

Monitor không chỉ là một đường biểu đồ có màu. Nó còn có thời điểm đánh giá, điều kiện kích hoạt, điều kiện khôi phục và xử lý dữ liệu thiếu.

SLO cũng không mặc định là trung bình của các giá trị mà dashboard đang vẽ. Cần xác định nó đo tỷ lệ sự kiện hay tỷ lệ thời gian có hành vi tốt.

Một báo cáo ban đầu nên mô tả:

> Tại thời điểm quan sát T, widget W hiển thị giá trị X với phạm vi A; monitor M có trạng thái Y cho group G; SLO S hiển thị SLI Z trên kỳ P.

Cách viết này chưa khẳng định có lỗi, nhưng tạo ra các đối tượng và phạm vi có thể kiểm tra. Câu “Datadog bị lệch số” không cho biết ba giá trị nào cần đối chiếu.

## 2. Chọn một câu hỏi chuẩn để làm mốc

Trước khi cố làm ba con số bằng nhau, hãy thống nhất câu hỏi:

```text
Dịch vụ:
Môi trường:
Nhóm request hoặc đối tượng:
Định nghĩa lỗi hoặc hành vi không đạt:
Nguồn dữ liệu:
Khoảng thời gian tuyệt đối:
Đơn vị kết quả:
Cách tính mong muốn:
```

Ví dụ giả định:

> Trong checkout ở prod, với các yêu cầu thuộc nhóm thanh toán được xác định, bao nhiêu phần trăm yêu cầu đã thất bại trong khoảng UTC từ A đến B?

Câu hỏi này yêu cầu tỷ lệ theo requests. Nó không đồng nghĩa “bao nhiêu phút monitor báo lỗi” hoặc “giá trị lớn nhất của tỷ lệ lỗi mỗi phút”.

Lập bảng ý nghĩa:

| Cách biểu đạt | Mẫu số |
|---|---|
| Tỷ lệ requests thất bại | Tổng requests thuộc phạm vi |
| Tỷ lệ khoảng thời gian vi phạm | Số khoảng hoặc thời lượng được đánh giá |
| Phần trăm thời gian monitor không ALERT | Thời gian theo cách tính SLO dựa trên monitor |
| Error budget còn lại | Ngân sách lỗi theo target cùng kỳ SLO |
| Số nhóm đang ALERT | Tập nhóm của monitor tại thời điểm |

Các đại lượng có thể liên quan nhưng không hoán đổi. Một nhóm nhỏ có tỷ lệ lỗi cao có thể làm monitor theo nhóm cảnh báo trong khi tỷ lệ toàn service thấp.

Mục tiêu đối chiếu có hai loại:

1. Chứng minh các đối tượng có cùng định nghĩa phải cho kết quả phù hợp.
2. Giải thích vì sao các đối tượng cố ý khác định nghĩa có kết quả khác.

Loại thứ hai cũng là kết quả điều tra hợp lệ. Không nên đổi một SLO dựa trên thời gian thành dựa trên requests chỉ để nó giống một dashboard nếu mục tiêu vận hành vẫn yêu cầu thời gian.

## 3. Chụp cấu hình và kết quả tại cùng mốc

Một ảnh chụp màn hình thường thiếu điều kiện ẩn trong editor. Cần giữ cả dữ liệu cấu hình đủ để giải thích con số.

| Thuộc tính | Dashboard | Monitor | SLO |
|---|---|---|---|
| Định danh đối tượng | Widget và dashboard | Monitor ID hoặc tên | SLO ID hoặc tên |
| Nguồn | Metrics, logs, indexed spans hoặc nguồn khác | Loại monitor và query | Metric-based, monitor-based hoặc Time Slice |
| Query đầy đủ | Kể cả formula/functions | Kể cả toán học và modifiers | Queries hoặc monitor nguồn |
| Filter và groups | Kể cả template variables | Group đang đánh giá | Phạm vi và nhóm được chọn |
| Thời gian | Dashboard/widget | Cửa sổ và delay | Kỳ SLO hoặc cửa sổ xem |
| Giá trị | Số gốc và đơn vị | Giá trị đánh giá cùng trạng thái | SLI, target hoặc budget |
| Chính sách thiếu dữ liệu | Fill và phép giảm | No-data, full-window và các lựa chọn liên quan | Cách diễn giải theo loại |
| Thay đổi gần đây | Phiên bản query | Ngưỡng hoặc query đổi | Định nghĩa hoặc corrections |

Không cần xuất toàn bộ cấu hình tổ chức. Chọn đúng ba đối tượng đang tranh luận và một group hoặc phạm vi nhỏ.

Ghi thời điểm quan sát theo UTC giúp tránh việc người này đọc “hiện tại” sau khi dữ liệu đã bổ sung còn người kia nhìn trạng thái đánh giá trước đó.

Nếu cấu hình vừa được sửa, cần phân biệt:

- Cấu hình hiện tại sẽ tính thế nào.
- Monitor thực sự đã đánh giá thế nào tại thời điểm sự cố.
- SLO hiển thị lịch sử dưới định nghĩa và điều chỉnh nào.

Không dùng query hiện tại để giải thích một lần cảnh báo cũ mà không kiểm tra timeline thay đổi.

## 4. Xác minh nguồn và định nghĩa sự kiện

Cùng nhãn “error rate” không chứng minh cùng nguồn dữ liệu.

| Nguồn giả định | Phạm vi cần xác nhận |
|---|---|
| Metric do ứng dụng phát | Một điểm hoặc count đại diện điều gì? |
| Metric có sẵn của APM | Cấp service/operation/resource và cách đo |
| Metric tạo từ logs | Filter tại đường tạo metric và dimensions |
| Truy vấn indexed logs | Tập bản ghi được giữ và có thể truy vấn |
| Truy vấn indexed spans | Tập spans được giữ và lựa chọn query |
| Synthetic hoặc service check | Các lần kiểm tra, không phải toàn bộ requests người dùng |

Ví dụ, một dashboard đếm log lỗi còn monitor dùng count requests thất bại. Một request có thể tạo nhiều log, hoặc một số lỗi không ghi cùng loại log. Kết quả không có lý do phải bằng nhau.

Cần thống nhất định nghĩa:

```text
Một request đủ điều kiện là gì?
Thất bại được xác định ở đâu?
Retry được đếm như request riêng hay cùng giao dịch?
Lỗi client có tính bad không?
Request bị loại khỏi phạm vi theo điều kiện nào?
Có sampling hoặc lựa chọn giữ ở nguồn không?
```

Không lấy các chính sách nghiệp vụ này từ tên metric. Người sở hữu SLI và instrumentation cần xác nhận.

Khi chưa thể làm hai nguồn tương đương, hãy ghi rõ giới hạn. Có thể dùng logs để điều tra ví dụ lỗi và metrics để tính tỷ lệ, nhưng không dùng số log mẫu làm bằng chứng rằng số đếm metric phải khớp từng dòng.

Một thay đổi giảm indexing có thể thay tập logs tìm kiếm mà không có cùng tác động lên một nguồn metric độc lập. Phải lần theo nguồn thật của từng đối tượng trước khi sửa công thức.

## 5. Đối chiếu filters, template variables và group

Sau nguồn, kiểm tra tập đối tượng được tính.

Bảng ví dụ:

| Thuộc tính | Dashboard giả định | Monitor giả định | SLO giả định |
|---|---|---|---|
| Service | checkout | checkout | checkout |
| Env | Tất cả | prod | prod |
| Region | Toàn bộ | Từng region | Chọn hai region |
| Endpoint | Tất cả | payment | payment |
| Phiên bản | Phiên bản mới | Mọi phiên bản | Mọi phiên bản |
| Nhóm loại trừ | Có nhóm test | Không có | Không có |

Chỉ một dòng khác đã có thể giải thích một phần lệch.

Đặc biệt, tags gắn để mô tả monitor hoặc SLO không tự chứng minh query đang lọc theo tags đó. Cần đọc điều kiện dữ liệu trong query và lựa chọn nhóm, không chỉ nhãn của tài sản.

Một quy trình nhỏ:

1. Chọn một service, env và group cụ thể.
2. Ghi query sau khi các biến dashboard được thay bằng giá trị thực.
3. So điều kiện include và exclude.
4. Kiểm tra trường hợp tag thiếu hoặc giá trị đã đổi tên.
5. Chỉ mở rộng về tổng sau khi nhóm nhỏ đã được giải thích.

Nếu monitor theo từng region còn dashboard hiển thị tổng service, một region lỗi có thể bị làm mờ trong tổng. Đó có thể là thiết kế mong muốn: dashboard nhìn quy mô chung, monitor bảo vệ từng vùng.

Đừng sửa group của monitor thành tổng chỉ để cảnh báo biến mất. Trước hết cần xác nhận yêu cầu vận hành có cho phép một nhóm lỗi bị bù bởi các nhóm tốt hay không.

## 6. Căn cửa sổ dữ liệu theo thời điểm đánh giá

“Last 5 minutes” trên hai màn hình chưa chắc là cùng năm phút nếu chúng được xem hoặc đánh giá ở hai mốc khác nhau.

Monitor có thể có evaluation delay, tức cửa sổ được đẩy lùi để chờ dữ liệu đến. Khi đối chiếu history và evaluation graphs, Datadog yêu cầu tính cả độ trễ này để nhìn đúng vùng dữ liệu. [Tài liệu Monitor History and Evaluation Graphs](https://docs.datadoghq.com/monitors/guide/history_and_evaluation_graphs/).

Ví dụ giả định:

```text
Thời điểm đánh giá T:       10:10 UTC
Cửa sổ monitor:            5 phút
Evaluation delay:          2 phút

Khoảng cần đối chiếu:      khoảng 10:03–10:08 UTC
Dashboard đang xem:        10:05–10:10 UTC
```

Đây là minh họa cửa sổ; khi kiểm chứng cần dùng chi tiết mốc và cách chia bucket của cấu hình thật.

Cần ghi thêm:

- Rolling hay cumulative window.
- Thời điểm bắt đầu của kỳ cumulative nếu có.
- Timezone hiển thị.
- Độ trễ của nguồn dữ liệu.
- Thời gian bản chụp được lấy.
- Group và thời điểm chuyển trạng thái.

Một monitor đánh giá lúc dữ liệu chưa đủ có thể khác truy vấn lịch sử chạy sau khi dữ liệu muộn đã đến. Hãy phân biệt “kết quả với dữ liệu có tại T” và “kết quả khi đọc lại khoảng T về sau”.

Không đặt evaluation delay tùy ý để ép số trùng. Nếu cần thay, phải có căn cứ từ độ trễ nguồn và yêu cầu phát hiện. Chờ lâu hơn có thể cho dữ liệu đầy hơn nhưng cũng làm cảnh báo đến chậm hơn.

## 7. Tách tổng hợp theo nhóm và theo thời gian

Một query có thể thực hiện nhiều phép tổng hợp:

```text
Dữ liệu từng nguồn
  -> gộp theo tags hoặc nguồn
  -> tạo điểm theo bucket thời gian
  -> tính formula
  -> giảm cả cửa sổ thành một giá trị
  -> áp điều kiện hoặc định nghĩa SLI
```

Thứ tự cụ thể cần đọc theo loại query. Sơ đồ chỉ ra những bước cần đối chiếu, không khẳng định mọi sản phẩm dùng cùng thứ tự.

Với metric query, rollup điều khiển cách gom điểm theo thời gian; Datadog cũng áp dụng rollup tự động theo cách hiển thị. Vì vậy, một biểu đồ ở cửa sổ rộng có thể dùng độ phân giải khác cửa sổ ngắn. [Tài liệu Rollup](https://docs.datadoghq.com/dashboards/functions/rollup/).

Ví dụ giả định có một lần tăng rất ngắn:

| Điểm trong một nhóm thời gian | Giá trị |
|---|---:|
| 1 | 0 |
| 2 | 0 |
| 3 | 100 |
| 4 | 0 |

Trung bình là 25, lớn nhất là 100 và điểm cuối là 0. Ba giá trị cùng tính từ một tập điểm, nhưng không mô tả cùng đặc điểm.

Một dashboard dùng last có thể hiển thị 0 sau khi đợt tăng đã qua. Monitor dùng max của cửa sổ có thể còn đánh giá giá trị cao. Cần đọc cấu hình thay vì so màu.

Hai câu hỏi cần tách:

- Có đủ bằng chứng về lần tăng hay không?
- Phép tổng hợp đang được dùng có đúng ý định cảnh báo hay không?

Không chọn một rollup mới chỉ vì nó làm đỉnh biến mất. Khi cần đối chiếu, căn phạm vi và phép tổng hợp trên một bản xem chẩn đoán; khi cần sửa sản phẩm vận hành, phải dựa vào câu hỏi cần bảo vệ.

## 8. Tính tỷ lệ bằng tử số và mẫu số trước

Với count events, tỷ lệ trên toàn bộ requests và trung bình tỷ lệ của từng bucket thường khác nhau.

Tập dữ liệu hoàn toàn giả định, gồm hai khoảng năm phút:

| Khoảng | Tổng requests | Failed requests | Tỷ lệ lỗi |
|---|---:|---:|---:|
| A | 100 | 10 | 10% |
| B | 900 | 0 | 0% |
| Tổng | 1.000 | 10 | 1% trên toàn bộ requests |

Hai phép tính:

```text
Tỷ lệ lỗi của toàn bộ requests:
  (10 + 0) / (100 + 900) = 1%

Trung bình hai tỷ lệ theo thời gian:
  (10% + 0%) / 2 = 5%
```

Mức lớn nhất theo bucket là 10%; tỷ lệ ở bucket cuối là 0%. Bốn kết quả 1%, 5%, 10% và 0% đều có phép tính rõ ràng. Chỉ có thể chọn kết quả đúng khi biết câu hỏi.

Nếu mục tiêu là “phần requests thất bại trong cả cửa sổ”, tỷ lệ từ tổng tử và tổng mẫu trả lời trực tiếp câu hỏi đó. Nếu mục tiêu là “trung bình tình trạng mỗi khoảng”, đó là một chỉ tiêu khác và cần được đặt tên tương ứng.

Trong monitor Datadog, query arithmetic có `.as_count()` có đường đánh giá thay đổi thứ tự tổng hợp thời gian so với đường thông thường. Đối với tỷ lệ lỗi, cần kiểm tra modifiers và thứ tự tính; không chỉ nhìn tên metric cùng ký hiệu chia. [Tài liệu as_count() in Monitor Evaluations](https://docs.datadoghq.com/monitors/guide/as-count-in-monitor-evaluations/).

Ví dụ cấu trúc query cho metric giả định, chỉ để đọc ý nghĩa:

```text
sum(last_10m):
  sum:checkout.requests.failed{env:prod}.as_count()
  /
  sum:checkout.requests.total{env:prod}.as_count()
```

Cấu trúc này phải được điều chỉnh theo metric type và nguồn thực tế trước khi dùng. Bài không yêu cầu lưu hoặc thực thi query.

Trong điều tra, vẽ tử và mẫu riêng trước. Một formula rỗng hoặc bất thường có thể xuất phát từ một nhánh không có dữ liệu, filter khác nhau hoặc mẫu số không hợp lệ.

## 9. Kiểm tra đơn vị, phần trăm và ý nghĩa metric type

Một giá trị 0,01 có thể biểu thị tỷ lệ 1%. Một giá trị 1 có thể là 1%, một request hoặc một request mỗi giây tùy định nghĩa. Nhãn hiển thị không tự sửa dữ liệu gốc.

Danh sách kiểm tra:

| Thành phần | Ví dụ vấn đề |
|---|---|
| Hệ số phần trăm | Một nơi nhân 100, nơi khác dùng fraction |
| Đơn vị thời gian | Nanoseconds, milliseconds và seconds bị lẫn |
| Count và rate | Đếm sự kiện của cửa sổ bị so với tốc độ mỗi giây |
| Gauge | Giá trị trạng thái bị cộng như sự kiện |
| Histogram/distribution | Phép tổng hợp không tương đương giữa các nguồn |
| Percentile | Trung bình p95 của các nhóm bị coi là p95 toàn bộ |

Ví dụ giả định: widget hiển thị 250 ms, monitor so với ngưỡng 0,2 nhưng query đang mang đơn vị seconds hay milliseconds chưa rõ. Không thể đánh giá ngưỡng trước khi xác nhận đơn vị gốc và cách format.

Query Value cho phép đơn vị và conditional formatting; quy tắc màu cần được xét theo giá trị gốc, không chỉ đơn vị đã được tự format trên màn hình. [Tài liệu Query Value Widget](https://docs.datadoghq.com/dashboards/widgets/query_value/).

Đối với percentile, cần hiểu tập quan sát mà phép percentile áp dụng. Hai p95 của hai vùng không đủ để tái tạo p95 trên mọi requests chỉ bằng phép trung bình đơn giản.

Nếu SLO đo “phần requests dưới ngưỡng độ trễ”, mẫu số là requests. Nếu dashboard vẽ p95, nó mô tả một thống kê phân phối. Hai đại lượng liên quan nhưng không là cùng một chỉ số.

Một kết luận tốt sẽ nêu “sai hệ số phần trăm ở widget” hoặc “khác phép percentile”, không ghi chung “dashboard tính sai” khi chưa có bằng chứng về phép tính.

## 10. Xác định đúng loại SLO

Datadog có các loại SLO với ngữ nghĩa khác nhau. Cần đọc loại đang dùng trước khi so số:

| Loại | Căn cứ chính | Câu hỏi đối chiếu |
|---|---|---|
| Metric-based | Các counts good và bad thuộc phạm vi | Đã tính cùng tập sự kiện chưa? |
| Monitor-based | Lịch sử trạng thái của monitor nguồn | Đã xem cùng monitor, group và trạng thái chưa? |
| Time Slice | Điều kiện tốt trên từng khoảng bằng nhau | Đã dùng cùng độ dài slice và điều kiện chưa? |

Metric-based SLO tính SLI theo các sự kiện tốt trên tổng sự kiện đủ điều kiện. Trong trải nghiệm hiện hành, cấu hình mới dùng good và bad; các định nghĩa tổng events cũ có xử lý tương thích riêng. Cần đọc cấu hình thật, không tự thay denominator chỉ vì quen giao diện cũ. [Tài liệu Metric-based SLOs](https://docs.datadoghq.com/service_level_objectives/metric/).

Với mô hình good/bad của bài:

```text
SLI = good / (good + bad)
```

Điều kiện cần kiểm tra:

- Good và bad có cùng service, env và thời gian.
- Hai tập có bị giao nhau ngoài ý định không.
- Có loại sự kiện nào không thuộc good lẫn bad không.
- Retry và lỗi client có được phân loại đúng chính sách.
- Nhóm tổng và nhóm con có cùng phạm vi không.

Nếu denominator bằng 0 hoặc một nhánh không có dữ liệu, không tự tuyên bố SLI là 100%. Cần xem cách loại SLO và dữ liệu nguồn xử lý, cùng yêu cầu nghiệp vụ cho lúc không có tải.

Tên SLO hoặc tag “availability” không đủ để biết định nghĩa. Query và cấu hình là bằng chứng.

## 11. Phân biệt độ tin cậy theo requests và theo thời gian

Quay lại hai khoảng A và B:

```text
A: 100 requests, 10 failed
B: 900 requests, 0 failed
```

SLI theo requests trong tập giả định:

```text
Good = 990
Bad = 10
SLI = 990 / 1.000 = 99%
```

Giả sử một định nghĩa theo thời gian coi mỗi khoảng năm phút là tốt khi tỷ lệ lỗi không quá 2%. A không tốt, B tốt. Có một trong hai khoảng tốt, nên SLI theo thời gian của mô hình là 50%.

Time Slice SLO của Datadog đánh giá uptime trên các khoảng bằng nhau theo điều kiện metric; có thể chọn độ dài slice được sản phẩm hỗ trợ. Khi nhập định nghĩa từ monitor, không nên mặc định rolling window của monitor được giữ nguyên. [Tài liệu Time Slice SLOs](https://docs.datadoghq.com/service_level_objectives/time_slice/).

Chênh lệch 99% và 50% không chứng minh hệ thống tính sai. Một bên đặt trọng số theo số requests, một bên theo thời lượng các khoảng trong ví dụ.

Với Monitor-based SLO, SLI dựa trên lịch sử trạng thái monitor, không trực tiếp là tỷ lệ requests. Khi có nhiều monitor hoặc group, cần kiểm tra cách tính trạng thái tổng; không tự lấy trung bình uptime các hàng. `WARN` cũng không được coi như `ALERT` trong cách tính này. [Tài liệu Monitor-based SLOs](https://docs.datadoghq.com/service_level_objectives/monitor/).

Một monitor hiện OK sau khoảng B vẫn có thể đi cùng SLO chưa đạt mục tiêu vì SLO còn tính lịch sử A. Cần so đúng kỳ trước khi gọi đó là mâu thuẫn.

Không sửa SLO để các phần trăm trùng nhau nếu chưa thống nhất thay đổi mục tiêu đo lường.

## 12. Dữ liệu thiếu, fill và trạng thái không đồng nghĩa

Một đường biểu đồ được nối không chứng minh có mẫu thật tại mọi thời điểm. Interpolation có thể hỗ trợ căn các series để tính toán; lựa chọn fill ảnh hưởng cách diễn giải dữ liệu thưa. Cần kiểm tra type và modifiers cùng cấu hình query. [Tài liệu Interpolation and the Fill Modifier](https://docs.datadoghq.com/metrics/guide/interpolation-the-fill-modifier-explained/).

Bốn trạng thái cần tách:

| Trạng thái | Ý nghĩa cần xác minh |
|---|---|
| Có giá trị 0 | Nguồn hoặc phép tính thực sự cho ra 0 theo ngữ nghĩa đã biết |
| Không có điểm | Không có dữ liệu trả về trong phạm vi |
| NaN hoặc không tính được | Formula thiếu nhánh hoặc phép toán không xác định |
| Giữ giá trị/trạng thái trước | Một quy tắc đang sử dụng lịch sử thay cho quan sát mới |

Monitor có lựa chọn xử lý missing data khác nhau; ảnh hưởng tới Monitor-based SLO cũng khác. Ví dụ, Show NO DATA và Show NO DATA and notify có thể dẫn tới cách tính uptime/downtime khác nhau theo tài liệu hiện hành. Không coi mọi cấu hình no-data có cùng ý nghĩa. [Tài liệu On Missing Data Configuration](https://docs.datadoghq.com/monitors/guide/on_missing_data/).

Bài kiểm tra nên có các trường hợp:

```text
Có requests và không lỗi
Có requests và có lỗi
Không có requests theo nghiệp vụ hợp lệ
Nguồn telemetry ngừng gửi
Chỉ tử số hoặc mẫu số thiếu
Một group mới xuất hiện hoặc ngừng hoạt động
```

Không thêm `default_zero()` chỉ để đường biểu đồ và monitor đều xanh. Trước hết phải biết số 0 có đúng ý nghĩa của đại lượng không.

Khi formula có nhiều nhánh, kiểm tra từng nhánh riêng để xác định phần không có dữ liệu. Datadog cũng hướng dẫn cách tách các thành phần arithmetic khi điều tra no-data. [Tài liệu Troubleshooting No Data in Monitors](https://docs.datadoghq.com/monitors/guide/troubleshooting-no-data/).

Kết quả “không biết vì thiếu telemetry” cần được giữ khác với “dịch vụ không có lỗi”.

## 13. Đọc giá trị monitor đã đánh giá và trạng thái theo thời gian

Sau khi query được hiểu, cần xem cách monitor chuyển giá trị thành trạng thái.

Datadog phân biệt Source Data với Evaluated Data trong preview. Một bên cho biết series hoặc query output, một bên cho biết monitor sẽ đánh giá theo query và thresholds hiện tại. Không dùng riêng một đường dữ liệu gốc để suy ra toàn bộ hành vi cảnh báo. [Tài liệu Configure Monitors](https://docs.datadoghq.com/monitors/configuration/).

Bảng đối chiếu:

| Thành phần | Câu hỏi |
|---|---|
| Aggregator | Average, max, min hay sum của cửa sổ? |
| Comparator | Lớn hơn hay lớn hơn hoặc bằng? |
| Alert threshold | Có đúng đơn vị không? |
| Recovery threshold | Có khác ngưỡng kích hoạt không? |
| Full window | Có cần đủ dữ liệu để đánh giá không? |
| Evaluation delay | Đang chờ dữ liệu tới đến mốc nào? |
| New group | Nhóm đã qua giai đoạn chờ chưa? |
| Missing data | Giá trị và trạng thái được diễn giải ra sao? |

Ví dụ logic giả định: alert khi giá trị vượt 5, recovery khi về dưới 3. Sau khi có giá trị 6 rồi giảm còn 4, trạng thái có thể vẫn chưa thỏa điều kiện recovery theo chính sách. Widget tô xanh nếu dưới 5 sẽ không tự tương đương.

Trạng thái và notification cũng là hai lớp. Monitor bị mute hoặc đang downtime không đồng nghĩa phép đo phía dưới bằng 0 hoặc SLI tự được loại khoảng đó.

Đối với Monitor-based SLO, tài liệu Datadog lưu ý mute monitor không thay đổi cách tính SLO. Vì vậy, nếu một đội kỳ vọng “không gửi thông báo thì không tính downtime”, cần sửa hiểu biết và kiểm tra chính sách SLO tương ứng. [Tài liệu Monitor-based SLOs](https://docs.datadoghq.com/service_level_objectives/monitor/).

Khi điều tra một lần cảnh báo lịch sử, lấy thời điểm chuyển trạng thái, giá trị evaluated và cấu hình có hiệu lực. Một monitor vừa sửa query không đủ để tái hiện chính xác lần đánh giá trước thay đổi.

## 14. Đọc đúng SLI, error budget và status corrections

Một con số phần trăm trên trang SLO có thể là SLI hoặc phần error budget còn lại. Chúng không dùng cùng mẫu số.

Ví dụ toán học giả định:

```text
Target:             99,9%
SLI đang quan sát:  99,95%
Phần không đạt:      0,05%
Phần cho phép:       0,1%

Budget đã dùng trong mô hình: 0,05 / 0,1 = 50%
Budget còn lại: 50%
```

Không có mâu thuẫn giữa SLI 99,95% và budget còn 50%. Một phần trăm đo chất lượng, phần trăm kia đo ngân sách không đạt còn lại so với target.

Datadog trình bày error budget dựa trên target và SLI; khi đối chiếu cần ghi đúng tên trường và kỳ mục tiêu đang xem. SLO status corrections còn có thể làm phép tính khác dữ liệu thô trong khoảng được điều chỉnh, với hành vi cần đọc theo từng loại SLO. [Tài liệu Service Level Objectives](https://docs.datadoghq.com/service_level_objectives/).

Kiểm tra:

- Có đang so SLI với budget không?
- Target nào đang được chọn?
- Kỳ SLO nào đang hiển thị?
- Có correction một lần hoặc lặp lại áp dụng không?
- Correction thuộc đúng SLO hay khớp qua tags?
- Góc nhìn chi tiết có hiển thị với corrections không?

Không tạo correction chỉ để làm số khớp một dashboard. Correction cần phản ánh chính sách được phép và có căn cứ về khoảng thời gian hoặc điều kiện được điều chỉnh.

Nếu lệch do correction hợp lệ, báo cáo nên nêu sự khác biệt này và cung cấp cách đọc tương đương. Nếu correction sai phạm vi, xử lý như thay đổi chính sách có tác động, không như một thao tác format.

Một SLO còn đạt mục tiêu trong kỳ dài cũng không phủ nhận monitor đang phát hiện một đợt lỗi hiện tại. Phần lịch sử tốt trước đó có thể làm SLI tổng còn cao.

## 15. Runbook đối chiếu theo một cửa sổ cố định

Có thể dùng trình tự dưới đây cho một cuộc điều tra cụ thể.

### Bước 1: xác định hai kết quả cần so trước

Không so mọi widget cùng mọi monitor. Chọn một widget và một lần đánh giá, hoặc một SLO và một metric tương ứng. Ghi ID, group và thời điểm.

### Bước 2: đặt câu hỏi chuẩn

Ghi xem cần đo requests, thời gian, percentile, số lượng hay budget. Nếu hai đối tượng cố ý trả lời khác câu hỏi, chuyển sang giải thích thay vì ép bằng nhau.

### Bước 3: kiểm tra nguồn và phạm vi

So metric hoặc tập events, filters, env, service, endpoint, groups và template variables. Tách tử số cùng mẫu số khi có formula.

### Bước 4: khóa thời gian

Dùng mốc tuyệt đối, ghi evaluation delay, nhịp đánh giá và kỳ SLO. Tránh vừa điều tra vừa tiếp tục dùng một cửa sổ “hiện tại” đang trượt.

### Bước 5: tính một tập nhỏ bằng tay

Dùng một group và vài bucket đủ để phân biệt: tổng tỷ lệ hay tỷ lệ từ tổng; max hay avg; event-based hay time-based. Không cần tải toàn bộ lịch sử để tìm một khác biệt toán học.

### Bước 6: kiểm tra dữ liệu thiếu và trạng thái

Đọc fill, missing-data, full-window, alert/recovery cùng history. Nếu chỉ một nhánh query thiếu, ghi rõ thay vì đổi mọi nhánh thành 0.

### Bước 7: kiểm tra phần riêng của SLO

Xác định loại SLO, target, kỳ, groups và corrections. Phân biệt SLI, budget và trạng thái cảnh báo.

### Bước 8: kết luận theo loại

| Loại kết luận | Ví dụ cách viết |
|---|---|
| Khác biệt hợp lệ | Dashboard theo requests, SLO theo thời gian |
| Sai cấu hình | Dashboard chứa staging trong khi mục tiêu chỉ prod |
| Dữ liệu chưa đầy đủ tại thời điểm đánh giá | Metric muộn làm kết quả live khác truy vấn lại |
| Thay đổi định nghĩa | Monitor đã đổi query sau lần cảnh báo |
| Chưa đủ bằng chứng | Không có cấu hình hoặc dữ liệu theo mốc cần xét |

Chỉ thay đổi sau khi nguyên nhân và ý định được làm rõ. Khi thay, ghi trước/sau cùng phép kiểm chứng để người khác xem xét được tác động.

## 16. Các tình huống luyện phân biệt

### Tình huống A: tổng service tốt nhưng một region lỗi

Giả định:

| Region | Requests | Failed | Tỷ lệ lỗi |
|---|---:|---:|---:|
| region-a | 100 | 20 | 20% |
| region-b | 9.900 | 0 | 0% |
| Toàn service | 10.000 | 20 | 0,2% |

Dashboard tổng hiển thị 0,2%. Monitor theo từng region có thể cảnh báo region-a theo một ngưỡng đã đặt. Hai kết quả không mâu thuẫn.

Phép thử phân biệt là lọc dashboard về region-a hoặc tính lại tổng theo cùng phạm vi. Không tắt grouping chỉ để màu tổng và trạng thái từng vùng khớp nhau.

### Tình huống B: last và max của cùng cửa sổ

Một metric giả định trong cửa sổ có các giá trị 1, 1, 9, 1. Widget dùng last hiển thị 1; monitor dùng max đánh giá 9.

Nếu mục tiêu là phát hiện một đỉnh nguy hiểm trong cửa sổ, max có thể phù hợp. Nếu mục tiêu đòi trạng thái xấu kéo dài, cần một định nghĩa khác có căn cứ. Việc hai số khác nhau chỉ ra khác phép tổng hợp, chưa cho biết phép nào sai.

### Tình huống C: dữ liệu tới muộn

Tại thời điểm đánh giá, mẫu số chưa đầy đủ. Sau vài phút, nguồn đã bổ sung thêm dữ liệu. Truy vấn lịch sử lúc này khác kết quả ghi nhận trước đó.

Cần xác minh timestamp và độ trễ thực tế. Nếu phù hợp, đánh giá lại delay hoặc nguồn đo; không gọi một truy vấn đọc lại là bản sao chính xác của mọi dữ liệu mà monitor từng có.

### Tình huống D: SLO hiện có budget nhưng monitor đang ALERT

SLO tính trong kỳ dài; monitor phát hiện vấn đề gần đây. Một đợt mới có thể nghiêm trọng mà chưa dùng hết budget của kỳ.

Phép kiểm tra là đặt đúng kỳ và đọc SLI/budget, đồng thời xem đợt hiện tại theo monitor. Hệ thống có thể cần hành động ngay dù SLO tổng còn đạt.

### Tình huống E: dashboard nối đường trong khoảng telemetry ngừng

Một đường biểu đồ nhìn liên tục không đủ chứng minh dữ liệu nguồn đầy đủ. Xem các điểm thật, fill và bằng chứng đường thu thập. Nếu monitor báo no-data, cần giải thích dựa trên chính sách thiếu dữ liệu, không dựa vào vẻ ngoài của đường nối.

Mỗi tình huống cần một kết luận nêu đúng đại lượng. “Khác nhau hợp lệ” chỉ được dùng khi có phép tính hoặc cấu hình chứng minh.

## 17. Thực hành: tính và đối chiếu ba ý nghĩa

Bài tập có thể làm trên giấy, không cần thao tác tài khoản thật. Cho hai khoảng năm phút không giao nhau:

| Khoảng | Total | Failed | Good |
|---|---:|---:|---:|
| A | 100 | 10 | 90 |
| B | 900 | 0 | 900 |

Các giả định:

- Tập requests đầy đủ và cùng phạm vi.
- Good và failed không giao nhau, bao phủ total.
- Không có dữ liệu thiếu.
- Không có corrections hoặc thay đổi cấu hình.
- Hai khoảng được dùng làm hai slices bằng nhau trong mô hình.
- Điều kiện tốt của một slice: tỷ lệ lỗi không quá 2%.

### Phần 1: tính bốn giá trị dashboard có thể hiển thị

```text
Tỷ lệ từ tổng:
  10 / 1.000 = 1%

Trung bình tỷ lệ của hai khoảng:
  (10% + 0%) / 2 = 5%

Tỷ lệ lớn nhất:
  10%

Tỷ lệ cuối:
  0%
```

Người học cần đặt tên đầy đủ cho từng giá trị. Chỉ viết “error rate” cho cả bốn sẽ tái tạo chính vấn đề đang học.

### Phần 2: tính SLI theo requests

```text
Good / (Good + Bad)
= (90 + 900) / (90 + 900 + 10 + 0)
= 990 / 1.000
= 99%
```

Đây là tỷ lệ trên requests của tập mẫu. Nó tương ứng với 1% lỗi từ tổng, không phải trung bình hai tỷ lệ 5%.

### Phần 3: tính SLI theo hai slices

A có 10% lỗi nên không tốt. B có 0% lỗi nên tốt. Có một trong hai slices tốt:

```text
SLI theo slices trong mô hình = 1 / 2 = 50%
```

Không kết luận metric SLO 99% hoặc time-based 50% sai chỉ vì hai số khác nhau. Người học cần nêu rõ mẫu số.

### Phần 4: thêm một thay đổi phạm vi

Giả định widget vô tình thêm staging với 1.000 requests và không lỗi trong cùng hai khoảng. Tỷ lệ tổng mới là:

```text
10 / (1.000 + 1.000) = 0,5%
```

Nếu monitor cùng SLO vẫn chỉ prod, khác biệt có thêm một nguyên nhân về filter. Cần sửa theo yêu cầu phạm vi, không theo mong muốn con số nào đẹp hơn.

### Phần 5: thiết kế bảng chứng minh

| Hạng mục | Cần nộp |
|---|---|
| Câu hỏi chuẩn | Tỷ lệ requests hay thời gian |
| Nguồn | Tập mẫu và giả định |
| Phạm vi | Service/env/group |
| Thời gian | Hai khoảng tuyệt đối trong mô hình |
| Toán học | Tử, mẫu, thứ tự tổng hợp |
| SLO | Loại và định nghĩa good |
| Kết luận | Khác biệt nào hợp lệ, phần nào cần sửa |

Nếu có lab Datadog được phép sử dụng, có thể đối chiếu một bản xem chẩn đoán với dữ liệu tương ứng. Không cần tạo các corrections hoặc thay ngưỡng thật để ép số theo bảng.

## 18. Xác nhận sau sửa và để lại một định nghĩa có thể dùng lại

Một thay đổi được nghiệm thu khi đáp ứng câu hỏi vận hành đã thống nhất, không chỉ khi ba màu giống nhau.

| Tiêu chí | Bằng chứng |
|---|---|
| Nguồn đúng | Tên metric hoặc định nghĩa events có chủ sở hữu |
| Phạm vi đúng | Filters và groups đã đối chiếu |
| Thời gian đúng | Cửa sổ tuyệt đối cùng delay đã giải thích |
| Toán học đúng | Đơn vị, rollup, formula và phép giảm có căn cứ |
| Dữ liệu thiếu đúng | Có tình huống thử và cách diễn giải rõ |
| Trạng thái đúng | Trigger/recovery phù hợp yêu cầu |
| SLO đúng | Loại, kỳ, target và corrections được xác minh |
| Lịch sử được mô tả | Phân biệt dữ liệu cũ, định nghĩa cũ và thay đổi mới |

Một ghi chú kết thúc ngắn:

```text
Chênh lệch được quan sát:
Đại lượng cần đo:
Nguyên nhân đã xác minh:
Cấu hình hoặc định nghĩa đã thay:
Phép tính kiểm chứng:
Tác động tới cảnh báo và SLO:
Phần lịch sử không tái hiện được:
Chủ sở hữu và việc theo dõi:
```

Nên lưu mô tả ý nghĩa ngay trong tài sản hoặc tài liệu được tổ chức sử dụng: requests nào đủ điều kiện, good/bad nghĩa gì, đơn vị, kỳ và group nào được bảo vệ. Khi nguồn hoặc tags đổi, người sửa cần biết những tài sản phụ thuộc.

Không tăng thu thập, mở rộng indexing hoặc đổi sampling chỉ vì một sự khác biệt do phép tổng hợp. Ngược lại, khi nguyên nhân là nguồn dữ liệu không đủ, sửa formula đơn thuần cũng không tạo lại bằng chứng chưa được thu.

Đối chiếu dashboard, monitor và SLO hoàn thành khi mỗi kết quả đều có thể lần về nguồn, phạm vi, thời gian và phép tính của nó; phần khác biệt có chủ đích được giải thích, còn phần sai được sửa và kiểm chứng theo đúng yêu cầu vận hành.
