# Chọn timeseries, query value, table, toplist và heatmap

Một dashboard Datadog hữu ích giúp người vận hành trả lời câu hỏi cụ thể từ metrics, logs hoặc APM. Cùng một nguồn dữ liệu có thể tạo ra đường thời gian, một con số, bảng nhiều cột, danh sách xếp hạng hoặc bản đồ phân bố. Mỗi cách giữ lại một phần thông tin và làm phần khác khó thấy hơn.

Bài học thuộc chương **Dashboard và Notebook**, hướng dẫn chọn năm loại widget theo câu hỏi vận hành, hình dạng dữ liệu và phép tổng hợp. Các metric `lab.*`, tag, số liệu và tình huống đều tự dựng để minh họa. Query chỉ là cấu hình tham khảo cho lab có dữ liệu tương ứng; bài viết không gửi metrics, tạo dashboard hoặc thay đổi monitor trong tài khoản Datadog.

## 1. Chọn widget từ câu hỏi cần trả lời

Trước khi mở trình chỉnh sửa, viết một câu hỏi có đối tượng, phạm vi và thời gian. “Checkout có vấn đề không?” còn rộng; “Độ trễ checkout tăng từ thời điểm nào trong 30 phút qua?” chỉ ra ngay nhu cầu xem diễn biến.

| Câu hỏi | Widget ưu tiên | Thông tin giữ nổi bật | Thông tin cần bổ sung bằng cách khác |
|---|---|---|---|
| Chỉ số bắt đầu tăng lúc nào, tăng trong bao lâu? | Timeseries | Thứ tự thời gian, đỉnh, xu hướng và khoảng trống | Phân bố bên trong một giá trị đã tổng hợp |
| Giá trị đại diện cho cửa sổ này là bao nhiêu? | Query value | Một số dễ đọc, có đơn vị và ý nghĩa tổng hợp rõ | Diễn biến đầy đủ trong cửa sổ |
| Mỗi service/region có traffic, lỗi và độ trễ ra sao? | Table | Nhiều cột trên cùng nhóm đối tượng | Quan hệ thời gian giữa các biến |
| Nhóm nào đứng đầu/cuối theo một chỉ số? | Toplist | Thứ tự, chênh lệch tương đối giữa các nhóm | Những nhóm bị giới hạn ngoài danh sách |
| Phân bố giá trị đổi hình dạng theo thời gian thế nào? | Heatmap | Dải phổ biến, độ phân tán, nhiều cụm và đuôi phân bố | Danh tính chính xác của nhóm gây ra một dải |

Đây là cách chọn cho việc điều tra, không phải giới hạn cứng của mọi tùy chọn sản phẩm. Tùy nguồn dữ liệu và tính năng đang có, editor có thể cung cấp thêm chế độ hiển thị. Tham khảo [Widget Types](https://docs.datadoghq.com/dashboards/widgets/types/) để đối chiếu các loại widget hiện hành.

Không cần đặt đủ năm loại trên mọi dashboard. Chọn ít widget nhưng mỗi widget dẫn tới một quyết định rõ thường dễ sử dụng hơn việc lặp cùng một con số bằng nhiều hình thức.

## 2. Hình thức hiển thị nằm sau quyết định về dữ liệu

Một biểu đồ đẹp vẫn có thể trả lời sai nếu query đã bỏ mất thông tin cần thiết.

```mermaid
flowchart TD
    A[Câu hỏi vận hành] --> B[Nguồn dữ liệu và phạm vi được thu]
    B --> C[Filter môi trường, service và thời gian]
    C --> D[Nhóm đối tượng và phép tổng hợp]
    D --> E{Cần giữ hình dạng nào?}
    E -->|Diễn biến| F[Timeseries]
    E -->|Một số đại diện| G[Query value]
    E -->|Nhiều cột theo nhóm| H[Table]
    E -->|Xếp hạng| I[Toplist]
    E -->|Phân bố qua thời gian| J[Heatmap]
```

Đối với metric query, phân biệt:

- **Tổng hợp theo nhóm:** cộng request từ nhiều instance hay lấy trung bình CPU giữa các host; có chia theo `region` hoặc `host` hay không.
- **Tổng hợp theo thời gian:** gộp các điểm trong từng khoảng để vẽ, rồi có thể rút cả cửa sổ thành một giá trị.
- **Phép tính sau query:** tính tỷ lệ, đổi đơn vị hoặc kết hợp các chuỗi đã chọn.

Datadog mô tả filter, grouping, time aggregation và space aggregation trong [Querying](https://docs.datadoghq.com/dashboards/querying/). Với một widget mới, đọc lại cả query và tùy chọn reducer của widget; tên metric không thể hiện hết những phép tính này.

Ví dụ `avg` giữa các host và `max` trong 30 phút tạo câu hỏi “đỉnh của mức trung bình giữa host”. Nó không tự trở thành “host cao nhất từng đạt bao nhiêu”. Viết lời giải thích này bằng ngôn ngữ thông thường giúp phát hiện lựa chọn không khớp mục đích trước khi trang trí widget.

## 3. Quy ước dữ liệu lab dùng xuyên suốt

Giả sử ứng dụng checkout phát các metric sau trong môi trường `env:lab`:

| Metric tự dựng | Kiểu và đơn vị giả định | Ý nghĩa dữ liệu |
|---|---|---|
| `lab.checkout.requests` | COUNT | Số request hoàn tất trong từng khoảng gửi |
| `lab.checkout.errors` | COUNT | Số request lỗi thuộc tập request ở trên |
| `lab.checkout.request.duration` | DISTRIBUTION, milliseconds | Một quan sát duration cho mỗi request thuộc tập đã chọn |
| `lab.worker.cpu_pct` | GAUGE, giá trị 0–100 | CPU phần trăm của từng worker |
| `lab.worker.queue_depth` | GAUGE, số item | Độ dài hàng đợi tại thời điểm đo |

Metric có các tag được thiết kế trước như `env`, `service`, `region` và `host` khi phù hợp. Chỉ group theo tag thực tồn tại, được lưu và query được. Không thêm request ID hoặc user ID chỉ để có thêm hàng trong bảng.

`lab.checkout.requests` trong bài là count theo khoảng, không phải một bộ đếm tích lũy từ lúc process khởi động. Nếu dữ liệu thực dùng cumulative counter, cần cấu hình xử lý đúng tại đường thu; đổi widget không sửa được một metric đang sai ngữ nghĩa.

Với duration distribution, các ví dụ percentile yêu cầu chức năng percentile tương ứng đã bật và các tag cần dùng có thể query. Đối chiếu [Distributions](https://docs.datadoghq.com/metrics/distributions/). Nếu chỉ có average duration được phát dưới dạng gauge, không thể suy ra phân bố request ban đầu từ average đó.

Các đơn vị được khai báo riêng cho lab. Khi dùng metric tích hợp thật, kiểm tra metadata thay vì suy đoán mọi duration đều là milliseconds hoặc mọi CPU đều trong khoảng 0–100.

## 4. Timeseries: chọn khi thứ tự thời gian là phần chính của câu trả lời

Timeseries thích hợp cho các câu hỏi về thời điểm bắt đầu, chu kỳ, đỉnh ngắn, hồi phục và thay đổi sau một mốc triển khai. Datadog hỗ trợ line, area và bar trong [Timeseries Widget](https://docs.datadoghq.com/dashboards/widgets/timeseries/).

Ví dụ theo dõi request/giây của toàn checkout lab:

```text
sum:lab.checkout.requests{env:lab,service:checkout}.as_rate()
```

Với metric COUNT giả định ở trên, mục đích là cộng traffic các nguồn phù hợp rồi biểu diễn dưới dạng rate. Đặt tiêu đề như **Checkout — request/giây — lab**. Không gọi nó là “Tổng request 30 phút” vì trục Y và phép tính đang diễn tả một đại lượng khác.

Để kiểm tra một host có bị tải cao hơn phần còn lại:

```text
avg:lab.worker.cpu_pct{env:lab,service:checkout} by {host}
```

Query giữ mỗi host thành một chuỗi riêng. Nếu bỏ `by {host}`, đường trung bình có thể che một host quá tải. Đổi từ line sang bar vẫn không lấy lại được thông tin host đã bị gộp mất.

Chọn cách vẽ theo ý nghĩa:

| Cách vẽ | Hữu ích khi | Điểm cần đọc rõ |
|---|---|---|
| Line | So diễn biến của một vài nhóm qua thời gian | Khoảng nối không chứng minh đã đo liên tục ở mọi thời điểm |
| Bar | Xem lượng phát sinh theo từng khoảng | Độ rộng và chiều cao gắn với interval và phép tổng hợp |
| Area/stacked area | Xem đóng góp của các nhóm có thể cộng được | Chiều cao phía trên là tổng tích lũy của các lớp |

Stacked area phù hợp để trình bày đóng góp traffic theo region nếu tập nhóm không chồng lặp. Không cộng các đường p95 latency, các tỷ lệ lỗi của nhiều service hoặc CPU phần trăm của các host rồi diễn giải thành “p95/tỷ lệ/CPU chung”. Những chỉ số đó cần công thức hợp lý riêng.

Hạn chế số đường cùng lúc để vẫn đọc được tên và xu hướng. Nếu mỗi lần mở có hàng trăm host đè lên nhau, cân nhắc filter, tách nhóm nhỏ hoặc chuyển câu hỏi sang xếp hạng/phân bố. Việc ẩn legend không làm dữ liệu bớt phức tạp.

Nếu thêm event triển khai vào timeline, dùng nó để hình thành giả thuyết. Hai tín hiệu thay đổi gần nhau chưa đủ chứng minh một tín hiệu gây ra tín hiệu kia; vẫn cần kiểm tra phạm vi service, version và các thay đổi đồng thời.

## 5. Độ phân giải làm thay đổi điều nhìn thấy trên timeseries

Một cửa sổ dài cần tổng hợp nhiều điểm hơn để hiển thị. Datadog tự áp dụng rollup; custom interval còn chịu giới hạn interval bắt buộc của query. Xem [Rollup](https://docs.datadoghq.com/dashboards/functions/rollup/).

Ví dụ tự dựng, CPU của một host ở năm lần đo liên tiếp:

```text
20, 20, 100, 20, 20  phần trăm
```

Trung bình của năm mẫu là 36%, còn max là 100%. Nếu câu hỏi là “CPU thường ở mức nào”, average có ích; nếu câu hỏi là “có đỉnh ngắn không”, average ở khoảng lớn có thể làm đỉnh khó thấy. Hai cách đọc phục vụ hai mục đích khác nhau.

Query minh họa cho một gauge theo từng host:

```text
avg:lab.worker.cpu_pct{env:lab,service:checkout} by {host}.rollup(max,60)
```

Ở đây `rollup(max,60)` biểu đạt mong muốn giữ max trong interval 60 giây khi interval đó được phép. Không diễn giải nó như giá trị max của mọi request hoặc mọi host; phần trước vẫn giữ ngữ nghĩa metric và grouping đã chọn.

Không chép tham số rollup cho gauge sang distribution một cách máy móc. Distribution có cơ chế tổng hợp riêng; đọc tài liệu loại metric và xem lựa chọn mà editor cung cấp.

Khi so hai thời điểm trên graph, kiểm tra khoảng tổng hợp, dữ liệu đến trễ và interval chưa hoàn tất. Điểm cuối thấp hơn có thể do cửa sổ chưa đủ dữ liệu. Zoom vào một khoảng hẹp giúp quan sát chi tiết còn được giữ, nhưng không tái tạo những phép đo chưa từng được thu.

## 6. Query value: một số phải đi kèm tên phép tổng hợp

Query value phù hợp cho một con số cần đọc nhanh. Widget có thể lấy giá trị mới nhất được báo hoặc tổng hợp trên cửa sổ; `avg`, `min`, `sum`, `max`, `last` và một số percentile tùy nguồn có ý nghĩa khác nhau. Xem [Query Value Widget](https://docs.datadoghq.com/dashboards/widgets/query_value/).

Với chuỗi queue depth tự dựng:

```text
2, 8, 30, 4, 1  item
```

| Reducer | Giá trị minh họa | Câu hỏi được trả lời |
|---|---:|---|
| `last` | 1 | Điểm cuối được báo trong cửa sổ là bao nhiêu? |
| `max` | 30 | Giá trị lớn nhất trong các điểm đang xét là bao nhiêu? |
| `avg` | 9 | Trung bình của năm điểm đều trọng số này là bao nhiêu? |
| `sum` | 45 | Tổng năm giá trị mẫu là bao nhiêu? |

`sum = 45` không có nghĩa đã xử lý 45 item: queue depth là trạng thái, một item có thể còn trong queue qua nhiều lần đo. Đối với gauge này, tiêu đề **Queue depth cuối cửa sổ — item** hoặc **Queue depth max — 30 phút** rõ hơn một số lớn chỉ ghi “Queue”.

Tổng request trong 30 phút lại có thể dùng query count:

```text
sum:lab.checkout.requests{env:lab,service:checkout}.as_count()
```

Chọn phép rút gọn cả cửa sổ là `sum` cho mục đích đếm tổng các count interval phù hợp và kiểm tra kết quả với dữ liệu lab. `as_count()` và `as_rate()` có tác động đến tổng hợp theo interval; xem [Metric Type Modifiers](https://docs.datadoghq.com/metrics/custom_metrics/type_modifiers/).

`last` nghĩa là điểm cuối có trong kết quả, không phải cam kết giá trị vừa được đo đúng ở giây hiện tại. Nếu dữ liệu ngừng gửi, một con số nhìn bình thường vẫn cần được xem cùng độ mới của dữ liệu và tình trạng thu thập.

Có thể thêm background trend để cung cấp ngữ cảnh, nhưng khi phải xác định lúc bắt đầu lỗi hoặc thời gian hồi phục, đặt timeseries đủ lớn để đọc thay vì buộc người xem suy đoán từ đường nền nhỏ.

## 7. Một con số tỷ lệ hoặc percentile cần đúng tập dữ liệu

Widget không sửa được công thức đang mang ý nghĩa khác câu hỏi. Hai lỗi thường gặp là lấy trung bình các tỷ lệ có mẫu số khác nhau và lấy trung bình các percentile rồi gọi đó là percentile chung.

Ví dụ tỷ lệ lỗi của hai region trong cùng cửa sổ:

| Region giả | Request | Request lỗi | Tỷ lệ lỗi |
|---|---:|---:|---:|
| east | 1.000 | 100 | 10% |
| west | 10 | 5 | 50% |

Trung bình đơn giản của hai tỷ lệ là 30%. Tỷ lệ lỗi trên toàn bộ request là:

```text
100 × (100 + 5) / (1.000 + 10) ≈ 10,40%
```

Đó là hai câu hỏi khác nhau. Muốn tỷ lệ lỗi toàn cửa sổ, chuẩn bị tổng errors và tổng requests trên cùng phạm vi, rồi chia các tổng đó. Không mặc định `avg` của đường tỷ lệ theo thời gian cho kết quả tương đương. Khi cấu hình formula trong widget, kiểm tra cả cách mỗi query được rút gọn và thời điểm phép chia được áp dụng bằng bộ số lab có kết quả biết trước.

Nếu mẫu số bằng 0 hoặc chưa có dữ liệu, mô tả tình trạng đó. Tự thay bằng 0% có thể khiến người xem hiểu rằng đã có traffic và tất cả request đều thành công.

Với latency distribution:

```text
p95:lab.checkout.request.duration{env:lab,service:checkout}
```

Trên timeseries, cần hiểu p95 của từng time bucket. Nếu muốn query value cho p95 toàn cửa sổ, chọn chức năng percentile toàn timeframe mà nguồn distribution hỗ trợ; không dùng `avg` các điểm p95 rồi đổi alias thành “p95 toàn kỳ”. Khả năng này được mô tả trong [Distributions](https://docs.datadoghq.com/metrics/distributions/).

Tương tự, trung bình p95 của nhiều host không tạo ra p95 của tất cả request. Cần dữ liệu phân bố phù hợp để tính trên tập quan sát cần xét. Nếu nguồn chỉ phát sẵn p95 dạng gauge theo host, ghi đúng rằng widget đang tổng hợp các giá trị p95 đã có.

## 8. Table: nhiều phép đo cùng một nhóm đối tượng

Chọn table khi người xem phải so sánh nhiều thuộc tính trước khi quyết định. Ví dụ traffic cao chưa đủ để kết luận service nào cần ưu tiên; có thể cần thêm số lỗi, tỷ lệ lỗi và latency.

Bảng minh họa cho cửa sổ lab 30 phút:

| Region | Request tổng | Errors tổng | Error rate | p95 duration |
|---|---:|---:|---:|---:|
| east | 50.000 | 100 | 0,20% | 240 ms |
| west | 10.000 | 300 | 3,00% | 950 ms |
| central | 2.000 | 0 | 0,00% | 160 ms |

Người điều tra thấy west có ít traffic hơn east nhưng lỗi và latency cao hơn. Toplist chỉ theo traffic sẽ không làm nổi bật cùng một ưu tiên.

Trong Datadog, table có các cột query/formula và grouping theo tag. Các query cột được thực hiện độc lập rồi ghép theo nhóm khớp, nên có thể xuất hiện `N/A` nếu các tập nhóm không trùng đủ. Tăng query limits khi phù hợp và chọn cột dẫn dắt việc sắp xếp giúp giảm vấn đề này; xem [Table Widget](https://docs.datadoghq.com/dashboards/widgets/table/).

Ví dụ query nền cho hai cột count theo region:

```text
A = sum:lab.checkout.requests{env:lab,service:checkout} by {region}.as_count()
B = sum:lab.checkout.errors{env:lab,service:checkout} by {region}.as_count()
```

Với mục tiêu tổng số trong cửa sổ, đặt tổng hợp cả cửa sổ phù hợp cho các cột count. Tên `A` và `B` ở đây là ký hiệu để giải thích cấu hình, không phải nguyên văn cú pháp một query metric cần dán chung vào ô tìm kiếm.

Với cột duration, giữ cùng filter và group key. Chỉ sử dụng phép tổng hợp percentile tương ứng nếu source/widget hỗ trợ; không tự thay bằng average rồi giữ nguyên tiêu đề p95.

Một service có hàng count nhưng thiếu duration có thể do không có duration cùng tag, nguồn duration chưa đến, percentile chưa sẵn sàng hoặc nhóm nằm ngoài limit. `N/A` không có nghĩa duration bằng 0 hay service đã hết lỗi.

Đặt tên cột chứa đơn vị hoặc mô tả trong widget. **Request tổng**, **Errors tổng**, **Error rate (%)**, **p95 (ms)** dễ đọc hơn `query1`, `query2`, `formula1` và `duration`.

Cột phụ chỉ nên giúp ra quyết định. Nếu phải cuộn ngang qua hàng chục cột để tìm một service, tách bảng theo câu hỏi hoặc dùng link để đi sâu. Việc thêm đủ dữ liệu có sẵn chưa chắc làm bảng hữu ích hơn.

## 9. Toplist: xếp hạng theo một tiêu chí có nghĩa

Toplist phù hợp khi cần biết nhóm đứng đầu hoặc cuối: host CPU cao, region nhiều lỗi, queue sâu hoặc service đóng góp nhiều request. Datadog cho phép nhóm theo tag và dùng chế độ absolute hoặc relative cho các loại dữ liệu phù hợp; relative áp dụng cho count data. Xem [Top List Widget](https://docs.datadoghq.com/dashboards/widgets/top_list/).

Ví dụ tìm host có CPU peak cao trong cửa sổ lab:

```text
avg:lab.worker.cpu_pct{env:lab,service:checkout} by {host}
```

Sau đó chọn reducer `max` nếu câu hỏi là host có đỉnh CPU lớn nhất. Chọn `avg` nếu muốn xếp mức trung bình trong cửa sổ, hoặc `last` nếu muốn xếp theo điểm cuối được báo. Cùng query nền nhưng lựa chọn này có thể đổi thứ tự hoàn toàn.

Ví dụ tự dựng:

| Host | CPU trung bình | CPU max | CPU cuối |
|---|---:|---:|---:|
| worker-a | 40% | 100% | 20% |
| worker-b | 75% | 80% | 78% |

Theo max, worker-a đứng đầu; theo average hoặc điểm cuối, worker-b đứng đầu. Tiêu đề **Top host theo CPU max — 30 phút — lab** làm tiêu chí xếp hạng kiểm tra được.

Toplist theo errors tổng trả lời “nhóm nào có nhiều lỗi”, không trả lời “nhóm nào có tỷ lệ lỗi cao nhất”. Tỷ lệ cần mẫu số phù hợp; một nhóm có 1 lỗi trên 1 request không giống nhóm có 10.000 lỗi trên một triệu request về tác động và độ tin cậy của số liệu.

Nếu chỉ hiện top 10, sự vắng mặt của một host có thể do đứng ngoài 10 vị trí, thiếu metric hoặc filter không khớp. Không diễn giải các host không thấy là khỏe mạnh.

Với chế độ relative, kiểm tra mẫu số mà widget đang dùng và các giới hạn nhóm. Không gán nhãn “phần trăm toàn hệ thống” trước khi xác nhận tập dữ liệu làm mẫu số. Để điều tra đóng góp, có thể đặt tổng count toàn phạm vi bên cạnh danh sách xếp hạng.

Toplist cho biết nơi bắt đầu điều tra. Sau khi chọn một host hoặc region, mở timeseries giữ đúng filter để xem tình trạng kéo dài hay chỉ là đỉnh ngắn.

## 10. Heatmap: đọc phân bố theo thời gian

Heatmap hữu ích khi một đường average hoặc một percentile chưa mô tả đủ hình dạng dữ liệu. Với phân bố latency theo thời gian, trục ngang thể hiện thời gian; trục dọc là miền giá trị latency; màu ở mỗi ô thể hiện mức tập trung của dữ liệu trong bin tương ứng theo query/mode đang chọn.

Datadog hỗ trợ heatmap cho distribution metrics và OpenTelemetry histograms, đồng thời có thể hiển thị phân bố giá trị đã tổng hợp của các nhóm metric. Cần phân biệt distribution of points với distribution of grouped values trong cấu hình. Xem [Heatmap Widget](https://docs.datadoghq.com/dashboards/widgets/heatmap/).

Ví dụ bảng bin tự dựng dưới đây mô phỏng điều muốn quan sát, không phải ảnh chụp hay kết quả chạy widget:

| Latency band | 10:00 | 10:05 | 10:10 | 10:15 |
|---|---:|---:|---:|---:|
| Trên 500 ms | 10 | 20 | 300 | 20 |
| 100–500 ms | 40 | 40 | 100 | 40 |
| Dưới 100 ms | 950 | 940 | 600 | 940 |

Mỗi cột có 1.000 quan sát giả. Tại 10:10, tỷ trọng request trên 500 ms tăng rõ. Trên heatmap phù hợp, một dải ở vùng latency cao sẽ nổi bật hơn. Sau đó vẫn cần truy vấn chia theo region, endpoint hoặc version được thu để tìm nhóm liên quan.

Những dạng có thể gợi ý hướng điều tra:

- Dải phổ biến dịch dần lên: phần lớn quan sát đang chậm dần trong phạm vi query.
- Hai dải tách biệt: có thể có hai nhóm hành vi, cần tìm thuộc tính phân tách.
- Đuôi thưa kéo dài lên cao: một phần nhỏ quan sát có latency lớn.
- Dải cao xuất hiện sau một mốc: đặt giả thuyết về thay đổi tại mốc đó rồi kiểm tra bằng nguồn khác.

Đây là cách diễn giải hình dạng, không phải chẩn đoán tự động. Hai dải không tự chứng minh nguyên nhân là hai version; có thể là hai endpoint, cache hit/miss, vùng mạng hoặc một cách phân nhóm khác.

Màu đậm không mặc định là trạng thái lỗi. Nếu màu biểu diễn số lượng quan sát trong bin, vùng nhanh có traffic lớn cũng có thể đậm. Đọc legend và tooltip để biết màu mang nghĩa gì trong widget đang dùng.

Một ô không có quan sát cũng khác với cả khoảng không có telemetry. Kiểm tra thêm request count hoặc metric độ phủ để phân biệt “không có request thuộc bin này” với “không thu được dữ liệu”.

## 11. Phân bố request và phân bố host trả lời hai câu khác nhau

Giả sử một host xử lý 10.000 request, host khác xử lý 10 request. Nếu lấy một CPU average hoặc một latency average từ mỗi host rồi đưa vào phân bố, mỗi giá trị nhóm đại diện cho một host theo phép tổng hợp đó. Nó không mang trọng số 10.000 và 10 request như phân bố các request gốc.

| Dữ liệu đầu vào của heatmap | Đối tượng đang được phân bố | Câu hỏi phù hợp |
|---|---|---|
| Duration distribution chứa quan sát từng request | Các duration trong tập quan sát phù hợp | Request tập trung ở khoảng latency nào theo thời gian? |
| CPU gauge được tổng hợp và group theo host | Các giá trị CPU đại diện cho host ở mỗi khoảng | Nhiều host đang ở mức CPU thấp hay cao? |
| Latency average đã tính riêng từng host | Các average của host | Average giữa host phân tán thế nào? |

Không đổi tiêu đề hàng cuối thành “phân bố mọi request”. Những average đã lưu không chứa đủ thông tin để phục hồi đuôi latency của request gốc.

Nếu cần từng hàng là một host cụ thể và màu biểu diễn CPU host đó qua thời gian, đó là một nhu cầu khác. Datadog có [Heatgrid Widget](https://docs.datadoghq.com/dashboards/widgets/heatgrid/) dành cho timeseries group theo tag thành từng hàng. Trong phạm vi năm widget của bài, timeseries hoặc table cũng có thể giúp giữ danh tính host khi số nhóm vừa phải.

Heatmap giữ hình dạng phân bố nhưng thường không giữ nhãn host ở từng điểm như một bảng xếp hạng. Vì vậy một heatmap thường đi cùng một cách drill down theo nhóm để biến phát hiện “có một đuôi chậm” thành phạm vi cần điều tra.

## 12. Chọn thang đo và vùng nhìn để vẫn thấy phần quan trọng

Nếu phần lớn latency ở 20–100 ms nhưng đôi lúc lên vài chục giây, trục tuyến tính có thể làm dải phổ biến khó đọc. Thang khác hoặc hai widget có phạm vi rõ có thể giúp quan sát, nhưng cần giữ mô tả để người xem không so khoảng cách theo thói quen của trục tuyến tính.

Heatmap có tùy chọn chỉnh giới hạn và scale trục Y. Cắt vùng hiển thị có thể giấu phần đuôi khỏi mắt người xem; xem [Heatmap Widget](https://docs.datadoghq.com/dashboards/widgets/heatmap/). Không đồng nhất “không còn thấy outlier sau khi chỉnh trục” với việc outlier đã hết xuất hiện.

Với query value, rule màu cần dựa trên giá trị thô mà rule sử dụng. Nếu base unit là nanoseconds nhưng số được autoformat thành seconds, ngưỡng phải theo base unit theo [Visual formatting rules](https://docs.datadoghq.com/dashboards/widgets/query_value/#visual-formatting-rules).

Ví dụ lab dùng milliseconds, mốc 500 nghĩa là 500 ms. Một metric khác dùng seconds cần mốc 0,5 cho cùng lượng thời gian; metric dùng nanoseconds cần một giá trị khác tương ứng. Đổi label thành “ms” không thay cho việc xác nhận dữ liệu và chuyển đổi đúng.

Màu trạng thái cũng cần ngữ cảnh. Traffic tăng có thể tốt hoặc xấu tùy tình huống; lỗi tăng thường cần xem tác động; queue giảm có thể do xử lý tốt hoặc do producer ngừng hoạt động. Chọn màu gắn với câu hỏi và đặt số/đơn vị đủ rõ, không dùng màu làm bằng chứng duy nhất.

## 13. Một dashboard checkout có thể phối hợp năm widget thế nào?

Giả sử người trực cần xác định tác động, thời điểm và phạm vi của một đợt chậm checkout. Thiết kế bắt đầu từ đường đi của câu hỏi:

```text
Có tác động đáng kể không?
  → Query value: tổng request, tổng lỗi hoặc một percentile được tính đúng

Tác động bắt đầu khi nào?
  → Timeseries: request/giây, errors/giây, latency theo khoảng

Phạm vi nào cần ưu tiên?
  → Toplist: region/host nổi bật theo tiêu chí đã chọn
  → Table: đối chiếu traffic, lỗi và latency trên cùng group key

Có một nhóm chậm nhỏ hay cả phân bố đã dịch chuyển?
  → Heatmap: phân bố duration qua thời gian

Nhóm nào, request nào giải thích được hiện tượng?
  → Mở truy vấn hẹp sang metrics, logs hoặc APM tương ứng
```

Không cần đặt request/giây, latency và CPU trên cùng một trục chỉ để tiết kiệm diện tích. Các đại lượng khác đơn vị có thể làm người xem hiểu sai mức tương quan. Đặt chúng thành các timeseries thẳng hàng theo thời gian thường dễ đối chiếu hơn; nếu dùng nhiều trục, nhãn từng trục phải rõ.

Ví dụ bố cục cho lab:

| Vị trí | Nội dung | Mục đích |
|---|---|---|
| Đầu trang | Query value tổng request, tổng errors trong cùng 30 phút | Đọc quy mô tập dữ liệu |
| Hàng tiếp | Timeseries request/giây và errors/giây | Xác định diễn biến và so mốc |
| Cạnh hoặc dưới timeline | Heatmap duration | Xem phần lớn request chậm hay chỉ một nhánh |
| Khu vực phân nhóm | Table theo region | So traffic, lỗi và latency có đủ ngữ cảnh |
| Khu vực ưu tiên | Toplist CPU host theo max hoặc average đã nêu | Chọn host cần mở sâu |

Đây là thiết kế lab, không phải quy định phải dùng đúng số lượng widget hoặc các ngưỡng đó trong production. Chỉ giữ những chỉ số mà nhóm trực có cách diễn giải và hành động tiếp.

Nếu một widget có timeframe riêng, ghi rõ ngay trong title/description. Tổng request 24 giờ và latency 15 phút có thể cùng hữu ích, nhưng không nên để người xem tưởng chúng đều thuộc bộ lọc 30 phút đang nhìn.

## 14. Các recipe cấu hình cần kiểm tra theo câu hỏi

Những recipe sau giả định đúng data contract lab ở mục 3. Khi đưa vào một tài khoản thật, tìm metric hiện có và xác nhận unit/type/tag trước; không tạo thêm metric chỉ để sao chép tên trong bài.

| Mục đích | Query hoặc nguồn | Cấu hình hiển thị cần chú ý |
|---|---|---|
| Request/giây qua thời gian | `sum:lab.checkout.requests{env:lab,service:checkout}.as_rate()` | Timeseries, unit request/second |
| Tổng request trong cửa sổ | `sum:lab.checkout.requests{env:lab,service:checkout}.as_count()` | Query value, rút gọn theo `sum` phù hợp |
| CPU các host theo thời gian | `avg:lab.worker.cpu_pct{env:lab,service:checkout} by {host}` | Timeseries; giữ grouping và đơn vị 0–100 của lab |
| Host có CPU peak cao nhất | Cùng CPU query theo host | Toplist; reducer `max`, thứ tự giảm dần, giới hạn nhóm rõ |
| So requests/errors theo region | Hai count query group `region` | Table; cùng timeframe, giới hạn đủ cho nhóm cần so |
| Phân bố latency của request | Distribution `lab.checkout.request.duration` với filter lab/checkout | Heatmap; mode dùng phân bố điểm nếu mục tiêu là request, kiểm tra bins/units |

Với heatmap request, chọn distribution trong editor và kiểm tra dạng dữ liệu mà request của widget yêu cầu. Không lấy query p95 timeseries rồi mặc định đổi biểu tượng thành heatmap sẽ phục hồi các duration gốc. Percentile là kết quả tổng hợp; nó không chứa toàn bộ phân bố ban đầu.

Tương tự, đổi timeseries thành query value cần quyết định thêm reducer cả cửa sổ. Đổi table thành toplist cần quyết định cột/tiêu chí xếp hạng. Việc giữ nguyên filter không có nghĩa phép tính cuối cùng vẫn trả lời cùng câu hỏi.

Trước khi lưu một widget lab, mô tả bằng một câu: “Lấy đại lượng gì, từ tập nào, group theo gì, tổng hợp ra sao và trong thời gian nào?”. Nếu câu mô tả khác title, chỉnh cấu hình hoặc chỉnh title để chúng khớp.

## 15. Giữ phạm vi và thời gian thống nhất khi so các widget

Hai widget có hình dạng khác nhau có thể cùng đúng nhưng không so trực tiếp được vì filter hoặc cửa sổ khác nhau.

Ví dụ một timeseries lọc `service:checkout,env:lab`, còn bảng lấy mọi service. Bảng có thể hiện nhiều lỗi hơn mà không có mâu thuẫn nào. Hoặc toplist lấy max trong một giờ, còn timeseries chỉ hiển thị 15 phút cuối: host đứng đầu có thể không còn đỉnh trong graph đang xem.

Đối với một cụm widget được thiết kế để đối chiếu, ghi nhận:

- Môi trường và service thực được chọn.
- Các region, host, version hoặc tài nguyên bị lọc khỏi tập dữ liệu.
- Thời điểm bắt đầu/kết thúc và múi giờ đang diễn giải.
- Timeframe của dashboard và các override ở widget.
- Group key, giới hạn nhóm và tiêu chí sắp xếp.
- Phép tổng hợp, đơn vị và cách xử lý thiếu dữ liệu.

Template variables giúp thay phạm vi linh hoạt khi được gắn đúng vào query; khả năng này được mô tả trong [Querying](https://docs.datadoghq.com/dashboards/querying/#filter). Một biến có mặt trên dashboard không chứng minh mọi widget đều sử dụng nó. Khi đổi `env` hoặc `service`, xác nhận các widget liên quan thực sự đổi phạm vi như thiết kế.

Để ghi lại một sự cố, dùng khoảng thời gian cụ thể trong tài liệu điều tra. Một ảnh chụp ghi “past 30 minutes” nhưng không lưu thời điểm chụp khiến người đọc sau khó tái hiện cùng tập dữ liệu.

## 16. Metric, log query và span query có thể nhìn các tập khác nhau

Năm loại widget là cách biểu diễn, không làm các nguồn telemetry tự trở thành tương đương. Trước khi so tổng, xác định một đơn vị dữ liệu đang đại diện cho request, log event, span, mẫu CPU hay giá trị của một nhóm.

Ví dụ một request có thể tạo nhiều log và nhiều span. Query đếm log events không tự bằng request count. Nếu chỉ một phần log/span được thu hoặc có thể query trong cửa sổ đó, con số phản ánh tập query nhìn thấy. Không đổi alias thành “Tất cả request” mà chưa xác định độ phủ.

Khi dùng logs hoặc APM trong editor, chọn đúng source và các aggregation được source đó hỗ trợ. Cú pháp metric `sum:...{...}` trong bài không phải cú pháp log search hoặc span search. Widget giống nhau về mục đích hiển thị không có nghĩa các query dùng chung một ngôn ngữ.

Một sự khác biệt số liệu nên dẫn tới kiểm tra lần lượt: đối tượng được đếm, filter, thời gian, độ trễ thu thập, phạm vi dữ liệu có thể query và aggregation. Không kết luận hỏng instrumentation chỉ từ việc hai ô trên dashboard có số khác nhau.

Giới hạn hiển thị cũng không tương đương giới hạn thu thập. Chỉ hiện top 5 không tự làm số series được gửi vào Datadog giảm. Nếu cần quản lý chi phí hoặc cardinality, xem thiết kế metric/tag và chính sách thu tương ứng; widget là phần đọc dữ liệu đã được chuẩn bị.

## 17. Dùng Notebook để lưu câu hỏi và diễn giải điều nhìn thấy

Dashboard phục vụ theo dõi lặp lại; trong một phiên điều tra, Notebook có thể đặt graph cạnh nội dung giải thích để người đọc hiểu vì sao đã chọn một phạm vi và phép tổng hợp. Datadog dùng graph editor trên cả Dashboards và Notebooks theo [Querying](https://docs.datadoghq.com/dashboards/querying/).

Ví dụ phần ghi chú tự dựng:

```text
Câu hỏi:
  Đợt chậm có ảnh hưởng phần lớn request checkout hay một nhóm nhỏ?

Phạm vi:
  env:lab, service:checkout
  Khoảng thời gian cụ thể và múi giờ được ghi riêng

Biểu đồ:
  Timeseries p95 theo time bucket
  Heatmap duration distribution
  Table count/errors/latency theo region

Quan sát:
  Tại mốc T, dải latency cao có nhiều quan sát hơn trước.
  Region west có error count và latency cao trong bảng cùng phạm vi.

Giả thuyết tiếp:
  Kiểm tra endpoint/version và dependency của region west.

Giới hạn:
  Chưa xác định nguyên nhân từ hình dạng heatmap.
  Chưa chứng minh mọi request đều có dữ liệu tương ứng.
```

Tách rõ điều thấy trong dữ liệu với điều suy luận. “Dải chậm xuất hiện cùng mốc triển khai” là một quan sát về thời gian; “bản triển khai gây ra lỗi” cần thêm bằng chứng.

Nếu chép một query vào Notebook và đổi `avg` thành `max`, ghi rõ lý do và ý nghĩa mới. Nếu filter service khác dashboard gốc, lưu phạm vi mới cùng phần giải thích. Điều này giúp người khác tiếp tục điều tra mà không phải đoán cách con số được tạo ra.

## 18. Bài thực hành lựa chọn và đọc widget

Thực hành dưới đây dùng dữ liệu lab được phép sử dụng. Nó mô tả các bước cho người học, không khẳng định đã chạy hoặc tạo tài nguyên trong quá trình soạn bài.

**Bước 1 — Chọn câu hỏi.** Viết năm câu hỏi: diễn biến traffic, tổng request, region cần ưu tiên, host CPU cao và phân bố latency. Với mỗi câu, chọn widget và ghi lý do trong một câu.

**Bước 2 — Xác nhận dữ liệu.** Kiểm tra type, unit, group tags và thời gian có dữ liệu. Nếu thiếu distribution duration, ghi rõ chưa thể hoàn thành câu hỏi về phân bố request; không dùng average gauge làm vật thay thế mang cùng nhãn.

**Bước 3 — Tạo timeseries và query value liên quan.** Dùng count request để xem rate qua thời gian và tổng count trong cửa sổ. Ghi đơn vị của từng widget. Kiểm tra con số bằng bộ dữ liệu lab biết trước thay vì chỉ so hình dáng.

**Bước 4 — Tạo table và toplist.** Group counts theo region cho table; chọn một tiêu chí CPU theo host cho toplist. Đổi reducer giữa `avg`, `max`, `last` và mô tả vì sao thứ tự có thể đổi. Không giữ title “max” khi đã đổi sang average.

**Bước 5 — Tạo heatmap phù hợp nguồn.** Xác nhận đang xem phân bố point values hay grouped values. Ghi trục Y, ý nghĩa màu và tập dữ liệu mà mỗi bin đại diện. So với timeseries percentile để thấy hai hình thức giữ thông tin khác nhau.

**Bước 6 — Thử thay phạm vi.** Đổi timeframe và một filter. Quan sát tác động tới rollup, tổng count, thứ tự top và số nhóm hiện trong table. Phân biệt thay đổi vì tập dữ liệu khác với thay đổi vì hình thức hiển thị.

**Bước 7 — Ghi một phát hiện và một giới hạn.** Ví dụ: “Host A đứng đầu theo CPU max 30 phút; chưa biết thời gian CPU cao kéo dài bao lâu.” Sau đó chọn widget tiếp theo để trả lời phần còn thiếu.

Không cần làm sai trên hệ thống thật để thấy bẫy. Với ví dụ queue depth ở mục 6, tính tay `last`, `max`, `avg`, `sum` đã đủ thấy vì sao tên reducer là một phần của ý nghĩa con số.

## 19. Các cách đọc sai và câu hỏi giúp sửa

| Hiện tượng hoặc cách đọc | Câu hỏi cần đặt lại |
|---|---|
| Query value xanh nên hệ thống chắc chắn khỏe | Nó đo đại lượng gì, cửa sổ nào, dữ liệu còn mới không? |
| Tổng các queue depth là số item đã xử lý | Metric đang đo trạng thái hay lượng phát sinh? |
| Top theo error count là top theo error rate | Mẫu số của từng nhóm ở đâu? |
| Average p95 được gọi là p95 toàn kỳ | Có đang tính percentile trên phân bố phù hợp không? |
| Host biến mất khỏi top nên đã hết vấn đề | Host còn dữ liệu không và giới hạn danh sách là bao nhiêu? |
| `N/A` trong table nghĩa là 0 | Các cột có cùng group key, scope và nhóm được trả về không? |
| Heatmap đậm nghĩa là lỗi nặng | Màu đang biểu diễn số quan sát, mật độ hay đại lượng nào? |
| Heatmap của average host là phân bố mọi request | Mỗi điểm đầu vào đại diện cho host hay request? |
| Zoom out không còn thấy đỉnh nên đỉnh không xảy ra | Rollup và vùng trục đã thay đổi ra sao? |
| Đổi widget làm metric trở nên đúng | Filter, metric type và aggregation có đúng câu hỏi không? |
| Ngưỡng màu trên dashboard thay cho cấu hình cảnh báo | Monitor tương ứng đã được thiết kế và kiểm tra riêng chưa? |

Các câu hỏi này dành cho người học diễn giải dữ liệu trong lab và khi vận hành. Chúng không ghi nhận một vòng Content QA hoặc việc xác minh dashboard thật đã được thực hiện.

## 20. Mẫu mô tả widget để bàn giao

```text
Câu hỏi vận hành:
Người đọc và hành động tiếp theo:

Loại widget và lý do chọn:
Nguồn dữ liệu / metric hoặc query:
Đối tượng mà một quan sát đại diện:
Filter và biến dashboard sử dụng:
Group key và query limits:

Timeframe và múi giờ:
Time aggregation / rollup:
Space aggregation:
Reducer toàn cửa sổ hoặc percentile mode:
Formula và cách xử lý mẫu số thiếu/0:

Đơn vị gốc và đơn vị hiển thị:
Title / aliases / ý nghĩa màu:
Dữ liệu thiếu hoặc N/A được diễn giải thế nào:
Link hoặc query để điều tra tiếp:
Phạm vi đã thử và giới hạn chưa kiểm chứng:
```

Một lựa chọn widget tốt làm rõ điều người vận hành cần nhìn: thời gian, một số tổng hợp, nhiều thuộc tính, thứ hạng hay phân bố. Giữ query, đơn vị và phép tổng hợp phù hợp với câu hỏi; dùng widget tiếp theo để xem phần thông tin còn thiếu. Khi các lựa chọn này được ghi rõ, dashboard và Notebook trở thành công cụ điều tra có thể giải thích và tiếp tục sử dụng.
