# Tránh cắt trục, xếp chồng hoặc nhiều trục làm sai cảm nhận

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích cách **trục tọa độ, gốc 0, thang đo, stacking và nhiều trục Y** ảnh hưởng đến cách người xem đánh giá mức độ thay đổi trên dashboard Grafana.
- Nhận diện biểu đồ phóng đại biến động vì trục Y bị cắt, biểu đồ cột không bắt đầu từ 0, thang log chưa được ghi rõ hoặc khung thời gian bị chọn thiên lệch.
- Phân biệt trường hợp trục Y không bắt đầu từ 0 có ích cho phân tích chi tiết với trường hợp nó gây hiểu nhầm về **mức độ tuyệt đối**.
- Chỉ dùng stacking khi các series là **những thành phần có thể cộng được, có cùng đơn vị, cùng mẫu số/ngữ nghĩa và không chồng lấn**.
- Hiểu vì sao stacked Normal, stacked 100%, total series, percentage, histogram buckets, quantiles và trace spans không thể thay thế lẫn nhau.
- Tránh dùng hai trục Y để tạo tương quan thị giác giả giữa CPU, throughput, latency, error rate hoặc số log entries.
- Thiết lập Grafana Time series, Bar chart, Standard options, Field overrides, axis placement, scale và thresholds theo ý nghĩa dữ liệu.
- Thiết kế PromQL và LogQL với đơn vị, aggregation, phạm vi labels và cửa sổ thời gian nhất quán trước khi trực quan hóa.
- Kiểm chứng một dashboard bằng so sánh số gốc, đổi time range, kiểm tra No data, đối chiếu nhiều instance và thử trên nhiều kích thước màn hình.
- Đưa ra lý do thiết kế dựa trên câu hỏi vận hành, không chỉ dựa trên việc biểu đồ “đẹp” hoặc có xu hướng nhìn giống nhau.

## 1. Vì sao thiết kế trục là một quyết định kỹ thuật?

Trong hệ thống quan sát, một dashboard không chỉ trình bày dữ liệu. Nó ảnh hưởng trực tiếp đến cách on-call engineer xác định sự cố nghiêm trọng đến đâu, có cần rollback không và nên điều tra thành phần nào trước.

Ví dụ một service có CPU tăng từ 60% lên 65%. Nếu trục Y bắt đầu ở 0, biến động này trông tương đối nhỏ. Nếu trục Y chỉ hiển thị từ 59% đến 66%, đường biểu diễn có thể gần như chiếm toàn chiều cao panel. Cả hai đồ thị dùng cùng dữ liệu, nhưng cảm giác về mức thay đổi khác nhau.

Ba kiểu trình bày cần kiểm soát:

1. **Cắt trục hoặc thay thang đo:** làm sự thay đổi trông lớn hơn/nhỏ hơn thực tế.
2. **Xếp chồng series:** làm người xem tưởng các đại lượng có thể cộng được hoặc tưởng tổng đang thay đổi.
3. **Dùng nhiều trục:** làm các đường có hình dạng tương tự hoặc giao nhau dù đơn vị và tỷ lệ khác nhau.

Mục tiêu không phải cấm mọi loại trục hoặc stacking. Mục tiêu là **trung thực với dữ liệu và câu hỏi mà panel muốn trả lời**.

### 1.1. Câu hỏi về biến động khác câu hỏi về mức tuyệt đối

| Câu hỏi | Thiết kế thường phù hợp |
| --- | --- |
| CPU có tăng thêm vài điểm phần trăm không? | Time series với phạm vi Y có chú thích rõ |
| CPU có gần 100% hoặc gần quota không? | Trục 0–100% hoặc panel riêng thể hiện headroom |
| Error rate có vượt ngưỡng 1% không? | Panel tỷ lệ có threshold, mức trục rõ |
| Số request lỗi đóng góp bao nhiêu vào tổng request? | Phân tách nhóm không chồng lấn, có thể 100% stack |
| CPU và p95 latency có đồng biến không? | Hai panel cùng time range, hoặc phân tích số chứ không phụ thuộc hai trục |

Một panel dùng để phát hiện vi biến động có thể cần zoom; panel dùng để mô tả mức ảnh hưởng tuyệt đối thường cần một hệ quy chiếu ổn định hơn.

## 2. Cách mắt đọc hình trước khi đọc con số

Người xem thường cảm nhận nhanh **độ cao, độ dốc, diện tích, điểm giao và phần trăm diện tích** rồi mới nhìn nhãn trục. Khi các yếu tố thị giác không phù hợp với phép đo, quyết định có thể bị lệch.

### 2.1. Độ cao

Một cột cao gấp đôi thường được hiểu là lượng lớn gấp đôi. Nếu cột không xuất phát từ 0, tỷ lệ độ cao không còn phản ánh tỷ lệ giá trị.

### 2.2. Độ dốc

Đường dốc phụ thuộc cả trục Y **lẫn** độ dài trục X và tỷ lệ khung panel. Hai panel có kích thước khác nhau có thể làm cùng mức tăng trông rất khác.

### 2.3. Diện tích màu

Stacked area tạo cảm giác “tổng khối lượng” và “tỷ trọng”. Nếu các series là tỷ lệ độc lập hoặc đã bao gồm nhau, diện tích tô màu tạo ra tổng không có nghĩa.

### 2.4. Điểm giao giữa hai đường

Trên hai trục Y khác nhau, điểm giao có thể chỉ do cách người thiết kế chọn min/max của từng trục. Điểm giao không có nghĩa hai chỉ số bằng nhau, có quan hệ nhân quả hay đạt cùng ngưỡng.

## 3. Cắt trục Y: vấn đề nằm ở đâu?

**Trục Y bị cắt** nghĩa là đồ thị chỉ hiển thị một phần phạm vi giá trị, ví dụ 59–66 thay vì 0–100 cho tỷ lệ CPU.

Ví dụ:

| Thời điểm | CPU usage |
| --- | ---: |
| 13:00 | 60% |
| 13:05 | 61% |
| 13:10 | 63% |
| 13:15 | 65% |

Hai cách nhìn:

~~~text
CPU, trục Y = 0–100%

100 ┤
 80 ┤
 60 ┤ ●──●──●──●
 40 ┤
 20 ┤
  0 ┼────────────────→ thời gian

CPU, trục Y = 59–66%

 66 ┤          ●
 64 ┤       ●
 62 ┤    ●
 60 ┤ ●
 59 ┼────────────────→ thời gian
~~~

Giá trị chỉ tăng **5 điểm phần trăm**, tương đương mức tăng tương đối khoảng 8,3% so với 60% ban đầu. Nếu chỉ nhìn đồ thị thứ hai mà không đọc trục Y, người xem dễ nhầm rằng CPU đã gần như “tăng gấp đôi”.

### 3.1. Khi cắt trục là rủi ro

- So sánh độ cao của **cột/bar** hoặc diện tích được tô.
- Panel tổng quan dành cho người không đọc từng tick.
- Dùng cùng một dashboard để so các service nhưng mỗi panel tự động chọn trục khác nhau.
- Có threshold cố định như 80% và phần trục bị ẩn khiến người xem không thấy khoảng cách tới threshold.
- Tiêu đề/legend mơ hồ, không có giá trị cụ thể.

### 3.2. Khi zoom Y có thể hợp lý

Một Time series nghiên cứu độ ổn định của điện áp, nhiệt độ hoặc error rate cực thấp có thể cần trục hẹp để thấy biến động nhỏ. Tuy nhiên phải:

1. Có tick labels rõ và không che thông tin min/max.
2. Có panel mức tuyệt đối, Stat hoặc ngưỡng tham chiếu bên cạnh.
3. Tránh tiêu đề gợi mức nghiêm trọng vượt thực tế.
4. Giữ một thang nhất quán nếu dùng panel đó để so các đối tượng.
5. Ghi rằng biểu đồ đã zoom/cắt trục khi trình bày ngoài Grafana.

## 4. Trục 0 quan trọng nhất với Bar chart

Trong Bar chart, chiều dài/độ cao cột là mã hóa chính cho **lượng**. Nếu không xuất phát từ 0, chênh lệch 20% có thể trông như chênh lệch nhiều lần.

Giả sử hai service có p95 latency:

| Service | p95 latency |
| --- | ---: |
| checkout | 200 ms |
| payment | 240 ms |

Chênh lệch là 40 ms, bằng 20% của 200 ms.

~~~text
Đúng ngữ nghĩa độ dài (gốc 0)
checkout |██████████          | 200 ms
payment  |████████████        | 240 ms

Sai cảm nhận khi cột bắt đầu ở 190 ms
checkout |█                   | 200 ms
payment  |█████               | 240 ms
~~~

Bar thứ hai gây ấn tượng payment gấp khoảng 5 lần checkout dù 240/200 = 1,2. Với biểu đồ cột so sánh giá trị tuyệt đối, **mặc định dùng gốc 0**.

Nếu phải hiển thị chênh lệch nhỏ, cân nhắc dot plot, line với nhãn rõ, bảng số hoặc một panel “delta = 40 ms” thay vì cắt gốc cột.

## 5. Trục Y của Time series: từ zero baseline đến chi tiết

Đường thời gian mã hóa thay đổi theo thời gian; không phải mọi Time series đều bắt buộc bắt đầu từ 0. Nhưng người thiết kế phải chỉ rõ mình đang giúp xem **xu hướng** hay **mức độ**.

### 5.1. Panel mức độ tuyệt đối

Ví dụ “CPU usage per instance”: nếu câu hỏi là còn xa CPU limit hay không, dùng thang 0–100% khi dữ liệu là tỷ lệ phần trăm. Khi cần so nhiều pods, cùng thang Y giúp không phóng đại một pod.

### 5.2. Panel biến động nhỏ

Ví dụ “error rate quanh ngưỡng SLO 0,1%”: có thể zoom Y 0–0,5% để thấy từng đợt spike. Nên hiển thị threshold 0,1% và một Stat/overview cho biết error budget hoặc ảnh hưởng tuyệt đối.

### 5.3. Không dùng auto-scaling để so panel độc lập mà không kiểm tra

Hai panels CPU:

- Pod A: 30–35%, auto Y 29–36%.
- Pod B: 60–65%, auto Y 59–66%.

Độ dốc có thể giống hệt dù Pod B dùng CPU cao gần gấp đôi. Khi so instance, sử dụng **cùng min/max và đơn vị** hoặc đưa vào một panel chung nếu số series cho phép.

### 5.4. Đừng giấu min và max khi chia sẻ ảnh dashboard

Nếu chụp screenshot để đưa vào incident report, hãy giữ tick labels, unit và time range trong hình. Một đường tăng không có trục có thể tạo kết luận sai khi người đọc không còn tương tác để hover.

## 6. Min, Max, Soft min và Soft max trong Grafana

Trong Grafana Time series và nhiều visualizations hỗ trợ cấu hình trục, có thể thiết lập phạm vi hiển thị thông qua **Standard options**, **Axis** và **Field overrides** tùy phiên bản.

### 6.1. Min/Max

- **Min/Max** giúp đặt giới hạn cứng cho phạm vi giá trị hiển thị theo khả năng của panel.
- Rất hữu ích cho một đại lượng có miền xác định rõ như phần trăm 0–100%.
- Có thể nguy hiểm nếu cắt mất spike thật vượt phạm vi cấu hình.

Ví dụ min 0, max 100 thích hợp cho CPU utilization percent được định nghĩa trong 0–100. Không áp thang 0–100 cho CPU cores hoặc memory bytes.

### 6.2. Soft min/Soft max

Soft min/soft max là gợi ý phạm vi trục, có thể mở rộng khi dữ liệu vượt mức. Dùng khi muốn trục Y có khoảng thở nhưng không muốn clip dữ liệu thực.

Ví dụ error rate thường dưới 2%: soft max 5% tạo không gian quan sát, nhưng khi error rate lên 12% panel vẫn phải cho thấy spike.

### 6.3. Axis placement và zero alignment

Grafana có thể cho đặt trục Left/Right, ẩn trục hoặc những tùy chọn căn trục tùy visualization/version. Đừng ẩn trục Y của một panel không có ngữ cảnh unit. Nếu dùng nhiều trục, tên/đơn vị và màu series phải thật rõ.

### 6.4. Thiết lập theo Field override

Field overrides cho phép chọn series/field bằng tên hoặc regex rồi áp dụng unit, min/max, axis placement và style. Sau khi override:

- Kiểm tra nó có áp vào đúng series không.
- Đảm bảo đổi tên display name không làm selector ngoài ý muốn.
- Kiểm tra service/instance mới không bị bỏ sót khỏi override.
- Kiểm tra khi panel chuyển sang Table hoặc thay data source.

Tên vị trí option có thể thay đổi theo Grafana version; ưu tiên giao diện editor và xem preview.

## 7. Linear, logarithmic và symlog: không phải chỉ là phong cách

Thang đo quyết định khoảng cách số được biểu diễn thế nào trên trục.

| Scale | Cách đọc | Khi cân nhắc |
| --- | --- | --- |
| **Linear** | Khoảng chênh bằng nhau có độ dài bằng nhau | Rates, latencies, bytes, percentages thông thường |
| **Logarithmic** | Tỷ số bằng nhau có khoảng cách bằng nhau | Giá trị dương trải nhiều bậc độ lớn |
| **Symmetric logarithmic (symlog)** | Kết hợp vùng gần 0 với nén giá trị lớn theo hai chiều | Dữ liệu có cả âm/dương và biên độ rất khác |

### 7.1. Ví dụ linear và log

Các giá trị 1, 10, 100, 1.000 requests/s:

- Linear nhấn mạnh chênh lệch tuyệt đối; khoảng 100→1.000 rất lớn.
- Log nhấn mạnh chênh lệch theo tỷ số; 1→10, 10→100 và 100→1.000 chiếm khoảng cách tương đương.

Không được mô tả đường log tăng tuyến tính như tốc độ tăng tuyệt đối hằng số. Trên log scale, đường thẳng tăng có thể biểu thị tăng trưởng theo tỷ lệ/hàm mũ.

### 7.2. Zero và giá trị âm

Log scale thông thường không biểu diễn 0 hoặc số âm. Nếu dữ liệu có zero, missing hoặc âm, xác định rõ panel đang xử lý chúng thế nào. Không tự thay 0 bằng 1 chỉ để vẽ log scale nếu phép biến đổi làm sai ý nghĩa dữ liệu.

Symlog có thể dùng cho dữ liệu có âm/dương, nhưng cần kiểm tra ngưỡng chuyển vùng tuyến tính và ghi rõ scale trong panel.

### 7.3. Thang log phải được ghi rõ

Tiêu đề như “Traffic (log Y)” hoặc mô tả panel giúp người xem biết khoảng cách không còn là chênh tuyệt đối. Tooltip nên hiển thị giá trị thật, không chỉ điểm vị trí trên trục.

### 7.4. Thang log không sửa metric sai

Nếu một PromQL query cộng sai đơn vị hoặc tính sai tỷ lệ, chọn logarithmic không làm nó đúng. Kiểm tra semantics trước khi đổi scale.

## 8. Thời gian trên trục X cũng có thể gây hiểu nhầm

Không chỉ trục Y; lựa chọn time range, step, min interval và cách xử lý gaps ảnh hưởng trực tiếp đến câu chuyện biểu đồ.

### 8.1. Time range hẹp

Nếu chỉ hiển thị 10 phút chứa spike mà bỏ baseline 24 giờ, spike có thể trông nghiêm trọng hơn bình thường. Ngược lại range 30 ngày có thể làm spike 2 phút biến mất vì độ phân giải thấp.

Gợi ý khi điều tra:

1. Xem khoảng dài hơn để biết baseline và chu kỳ ngày/tuần.
2. Zoom vào cửa sổ sự cố để xem chi tiết.
3. Giữ ghi chú absolute time range khi đưa kết luận hoặc so trước/sau.
4. So cùng khung giờ hoặc workload khi có tính mùa vụ.

### 8.2. Step và max data points

Grafana có thể chọn step/interval dựa trên độ rộng panel và dữ liệu. Nếu step lớn, spike ngắn có thể bị giảm độ rõ hoặc bỏ lỡ, nhất là khi query dùng aggregation/rate window không phù hợp. Điều này không có nghĩa metric chưa từng spike.

### 8.3. Connect null values

Nối qua missing data có thể tạo đường liên tục như thể backend được đo liên tục. Xử lý null cần đúng mục đích:

- **No data** không đồng nghĩa giá trị 0.
- Mất scrape là sự cố thu thập, không phải CPU giảm về 0%.
- Nếu cần nối khoảng trống nhỏ, giải thích interpolation và giới hạn chấp nhận.

### 8.4. Rate lookback window

Một điểm `rate(counter[5m])` tại thời điểm `t` phản ánh cửa sổ nhìn lùi 5 phút. Đừng đọc một điểm trên biểu đồ như một sự kiện chính xác xảy ra đúng tại `t`; điều tra logs nên bao phủ cửa sổ tương ứng.

## 9. Stacking trong Grafana thực sự làm gì?

Stacking đặt các series chồng lên nhau tại cùng mốc X. Các chế độ phổ biến trong Time series có **Normal** và **100%** tùy phiên bản/visualization.

- **Normal stacking:** độ cao tích lũy thể hiện tổng của các series tại cùng timestamp.
- **100% stacking:** chuẩn hóa mỗi cột/mốc thời gian thành 100%, thể hiện tỷ trọng giữa các thành phần.

Cả hai chỉ đúng khi các series có thể cộng với nhau.

### 9.1. Điều kiện tiên quyết

Trước khi bật stacking, hỏi:

1. Các series có **cùng đơn vị** không?
2. Chúng có đo cùng loại đối tượng không?
3. Các nhóm có **loại trừ lẫn nhau** không?
4. Cùng timestamp, step, window và phạm vi service/environment không?
5. Tổng có diễn giải được không?
6. Có đang đưa thêm series `total` vốn đã bao gồm các thành phần không?

Nếu một câu trả lời không rõ, mặc định **không stack**.

### 9.2. Ví dụ cộng được

Ứng dụng có requests phân loại theo status class:

| Loại | Requests/s |
| --- | ---: |
| 2xx | 90 |
| 4xx | 5 |
| 5xx | 5 |
| **Tổng** | **100** |

Nếu mỗi request thuộc đúng một status class, các nhóm là phân hoạch không chồng lấn và có cùng đơn vị requests/s. Normal stacking có thể giúp người xem thấy tổng 100 requests/s và phần đóng góp 5xx.

### 9.3. Ví dụ không cộng được

| Series | Giá trị |
| --- | ---: |
| Total requests | 100 requests/s |
| HTTP 5xx | 5 requests/s |

Stack 100 + 5 thành 105 là **đếm trùng**, vì HTTP 5xx là tập con của total requests. Tổng đúng vẫn là 100.

## 10. Normal stacking: khi nào nên và không nên dùng?

### 10.1. Dùng với thành phần của một tổng

Ví dụ throughput phân theo route nếu mỗi request có đúng một route, hoặc phân theo HTTP status class. Normal stack giúp quan sát tổng traffic và cơ cấu đóng góp.

PromQL giả định có label `status_class` với các giá trị loại trừ lẫn nhau:

~~~promql
sum by (status_class) (
  rate(
    http_requests_total{
      service="checkout",
      environment="production"
    }[5m]
  )
)
~~~

Trong Grafana Time series, có thể chọn Graph style = Bars/Lines và Stack series = Normal nếu mục đích là xem tổng. Giữ legend, tooltip và unit requests/s.

### 10.2. Không stack Total với các phần con

Một panel có series `total` và `5xx` không được stack. Nếu cần vẽ total + 5xx, dùng hai đường không stack; hoặc tách total thành các thành phần 2xx/4xx/5xx.

### 10.3. Không stack các tỷ lệ phần trăm độc lập

CPU usage % của pod A và pod B là tỷ lệ trên những denominator/CPU capacity có thể khác nhau. Stack chúng thành 150% không phải “CPU usage của service = 150%”. Nếu muốn tổng CPU, quy về **CPU cores** hoặc một denominator chung trước khi cộng.

### 10.4. Không stack latency và throughput

`p95 latency = 300 ms` và `request rate = 50 requests/s` khác đơn vị và phép đo. Stacking chúng là sai ngay cả khi Grafana có thể tạo hình được.

### 10.5. Không stack các chuỗi không đồng bộ phạm vi

Nếu series A dùng `rate(...[5m])` còn series B dùng `increase(...[1h])`, hai giá trị không có cùng đơn vị/cửa sổ. Stacking sẽ tạo “tổng” không có nghĩa.

## 11. Stacking 100%: tỷ trọng không phải quy mô

100% stacked area/bar trả lời **trong tổng quan sát được, từng thành phần chiếm bao nhiêu phần trăm?** Nó không trả lời tổng traffic lớn bao nhiêu.

Ví dụ:

| Thời gian | 2xx | 5xx | Tổng | 5xx share |
| --- | ---: | ---: | ---: | ---: |
| 13:00 | 95 rps | 5 rps | 100 rps | 5% |
| 13:15 | 9 rps | 1 rps | 10 rps | 10% |

100% stack cho thấy tỷ trọng lỗi tăng từ 5% lên 10%, nhưng tổng traffic giảm từ 100 xuống 10 rps. Nếu chỉ nhìn 100% stack, người xem có thể tưởng lượng lỗi tăng; thực tế lỗi tuyệt đối **giảm từ 5 xuống 1 rps**.

### 11.1. Luôn có panel tổng bên cạnh

Nếu dùng 100% stack cho status class, đặt cạnh nó:

- Tổng request rate.
- Tốc độ lỗi 5xx tuyệt đối.
- Error rate %.

Như vậy người xem thấy cả cơ cấu lẫn mức ảnh hưởng.

### 11.2. Tổng thiếu nhóm sẽ làm sai mẫu số

Nếu 100% stack chỉ gồm 2xx và 5xx nhưng hệ thống có nhiều 4xx, 3xx, response khác, chart đang chuẩn hóa **trong các nhóm đã chọn**, không phải mọi request. Ghi rõ tiêu đề “Tỷ trọng trong nhóm 2xx/5xx” hoặc đưa đủ các nhóm hợp lệ.

### 11.3. 100% stack không dùng thay cho tỷ lệ lỗi thực

Nếu mục tiêu là SLO error rate 5xx, tính query tử/mẫu rõ ràng trong PromQL. Đừng đọc phần trăm hình ảnh từ một stacked chart chưa chắc có đúng denominator.

## 12. Các series tuyệt đối không nên xếp chồng

| Series | Vì sao stack sai? | Cách thay thế |
| --- | --- | --- |
| p50, p95, p99 latency | Các quantiles không phải thành phần cộng được | Lines riêng cùng unit/trục |
| Heap used, committed, max | Chúng là ba mức bao hàm nhau | Ba đường không stack |
| Total requests và 5xx requests | 5xx đã nằm trong total | Tách status class hoặc hai đường |
| Error rate % theo service | Denominator khác nhau | Lines/Small multiples |
| CPU % nhiều pods có limit khác nhau | Không cùng mẫu số | CPU cores hoặc panel theo pod |
| Cumulative histogram buckets `le` | Bucket lớn chứa bucket nhỏ | histogram_quantile hoặc noncumulative bins |
| Log entries và HTTP requests | Không cùng đại lượng | Panels riêng |
| Trace parent span và child spans | Thời gian bao hàm/chồng nhau | Trace waterfall |
| GC pause average của hai JVM | Average không cộng được | Panels theo instance hoặc weighted average đúng |
| Unique users per route | Cùng user có thể ở nhiều routes | Cần định nghĩa distinct toàn cục |

### 12.1. Histogram buckets là cumulative

Trong classic Prometheus histogram, bucket `le="1"` bao gồm mọi quan sát ≤1, đồng thời chứa các quan sát thuộc bucket `le="0.5"`. Stack cả hai bucket sẽ đếm cùng quan sát nhiều lần.

Muốn vẽ histogram theo dải không chồng lấn, phải lấy hiệu giữa các cumulative buckets tương ứng và xử lý giới hạn/dấu thời gian chính xác. Hoặc dùng `histogram_quantile` để quan sát latency quantile, tùy câu hỏi.

### 12.2. Quantiles không cộng được

Không cộng p95 latency của API + p95 latency DB để ra p95 end-to-end. Các phép cộng quantile này không hợp lệ khi chưa có phân phối chung và quan hệ request cụ thể. Chỉ cộng những đại lượng thật sự cộng được theo semantics.

## 13. Dual Y-axis: hai thang đo, một nguy cơ

Panel có hai trục Y thường được dùng để đặt một series bên trái và series khác bên phải, ví dụ:

- CPU usage: 0–100%.
- p95 latency: 0–1.000 ms.

Nếu người thiết kế chọn phạm vi trục khiến hai đường có đỉnh gần cùng chiều cao, người xem có thể cảm thấy CPU và latency “chắc chắn liên hệ”. Nhưng sự trùng khớp vị trí trên ảnh **không chứng minh quan hệ**, vì hai giá trị nằm trong hai hệ quy chiếu khác nhau.

### 13.1. Ví dụ cùng dữ liệu, hai cách dựng

| Thời điểm | CPU | p95 latency |
| --- | ---: | ---: |
| 13:00 | 40% | 180 ms |
| 13:05 | 50% | 250 ms |
| 13:10 | 45% | 600 ms |
| 13:15 | 55% | 320 ms |

Nếu đặt CPU axis 40–55% và latency axis 180–600 ms, hai đường có thể có các đoạn lên/xuống nhìn gần giống nhau nhưng biên độ số và nguyên nhân khác hẳn.

### 13.2. Điểm giao là sản phẩm của thang trục

Đường CPU 50% giao đường latency 400 ms trên ảnh không có nghĩa `50% = 400 ms`. Thay min/max trục Y phải có thể làm điểm giao dịch chuyển mà không đổi dữ liệu.

### 13.3. Thay đổi một trục mà giữ trục kia

Nếu auto-range riêng hai trục, spike của một series có thể bị nén, trong khi series kia được phóng đại. Điều này làm tương quan thị giác phụ thuộc time range và query result.

## 14. Khi nào nhiều trục Y có thể chấp nhận?

Dual-axis có thể hữu ích khi **cần đối chiếu thứ tự thời gian giữa hai đại lượng khác đơn vị**, ví dụ request rate và heap used trong điều tra allocation pressure. Nhưng phải đáp ứng:

1. Đơn vị trên hai trục Y ghi rõ.
2. Series được gắn trục cụ thể bằng Field overrides/axis placement.
3. Màu series và trục dễ phân biệt, không chỉ dựa vào màu.
4. Có grid/tick labels đủ đọc để không hiểu nhầm điểm giao.
5. Không stacking series khác đơn vị.
6. Không kết luận tương quan/nhân quả chỉ từ hình dạng đường.
7. Khi chia sẻ cho đối tượng rộng hoặc cảnh báo, cân nhắc hai panels nhỏ đặt cạnh nhau.

### 14.1. Small multiples thường rõ hơn

Thay vì một panel hai trục:

~~~text
┌───────────────────────────────┐
│ CPU (%) — 0 to 100            │
│ ▁▂▂▄▃▆                       │
└───────────────────────────────┘
┌───────────────────────────────┐
│ p95 latency (ms) — 0 to 1000  │
│ ▁▁▃▆▂▄                       │
└───────────────────────────────┘
   ↑ cùng time range và grid
~~~

Hai panels cùng trục X giúp so thứ tự các đợt biến động mà không gợi rằng các giá trị Y có thể đặt chung một thang.

### 14.2. Nếu dùng hai trục, giải thích rõ ý đồ

Mô tả panel: “CPU dùng trục trái (%), p95 latency dùng trục phải (ms), mục đích là so thời điểm biến động; không suy ra quan hệ nhân quả chỉ từ sự trùng khớp.”

## 15. Lựa chọn visualization thay cho cố ép nhiều đại lượng

| Câu hỏi | Hình thường phù hợp | Điều nên tránh |
| --- | --- | --- |
| CPU có gần quota? | Gauge/Time series 0–100% | Cắt trục làm 60→65% trông cực đoan |
| So p95 giữa 4 services | Lines cùng trục ms hoặc Table | Mỗi service một trục auto-range khác nhau |
| Cơ cấu status class | Normal stack hoặc 100% stack kèm total | Stack total với errors |
| Tỷ lệ lỗi theo service | Time series lines cùng trục % | Cộng error rate của các services |
| Heap used/committed/max | Time series 3 lines | Stack 3 mức heap |
| CPU vs latency | Hai panels cùng time range | Dual axis khiến đỉnh trông trùng nhau |
| Request route rank | Bar chart gốc 0 | Cắt trục Y của bars |
| Latency distribution | Histogram/heatmap phù hợp | Stack quantiles/buckets cumulative |
| Trace chậm | Trace waterfall | Stack parent và child duration |

Đôi khi một bảng ba cột minh bạch hơn hai trục Y. Trực quan hóa phải phục vụ quyết định, không phải tăng số lượng series trong cùng một hình.

## 16. Đơn vị và mẫu số là một phần của trục

Trước khi chọn min/max hoặc stacking, xác minh giá trị thật sự đo gì.

### 16.1. Percent fraction vs percent 0–100

Query trả `0.65` có thể nghĩa là 65%. Trong Grafana có kiểu unit hiển thị phần trăm cho ratio 0–1 và kiểu cho giá trị 0–100. Nếu nhân 100 rồi vẫn chọn unit 0–1, panel có thể hiển thị 6.500%, làm sai cảm nhận nghiêm trọng.

Ví dụ:

~~~promql
100 *
sum(rate(http_requests_total{service="checkout",status_class="5xx"}[5m]))
/
sum(rate(http_requests_total{service="checkout"}[5m]))
~~~

Query trả **giá trị phần trăm 0–100**. Đơn vị panel phải tương ứng. Tên metric/labels là ví dụ; giả định series status class được instrument đầy đủ.

### 16.2. Rate vs count

- `rate(counter[5m])`: số lần mỗi giây, thường dùng requests/s hoặc errors/s.
- `increase(counter[5m])`: số lần counter tăng trong cửa sổ 5 phút, đơn vị requests hoặc errors.

Không stack rate (requests/s) với count (requests) hoặc đặt chung trục mà không ghi rõ.

### 16.3. Bytes vs percent

Heap used bytes và heap used/max percent không cùng đơn vị. Nếu cần theo dõi cả hai, tách panels hoặc bố trí hai trục cực kỳ rõ; không stack. Với nhiều JVM heap max khác nhau, tỷ lệ % càng cần định nghĩa denominator đúng.

### 16.4. Seconds vs milliseconds

Một series 0,3 giây và series 300 ms là cùng lượng, nhưng nếu cấu hình sai unit, đường có thể chênh 1.000 lần. Chuẩn hóa đơn vị ở query/field options trước khi thiết kế trục.

## 17. PromQL: tính đúng trước khi vẽ đẹp

Ví dụ sau dùng counter giả định `http_requests_total` và labels `service`, `environment`, `status_class`. Hãy thay bằng schema thực tế.

### 17.1. Throughput tổng, không stack với errors

~~~promql
sum by (service) (
  rate(http_requests_total{environment="production"}[5m])
)
~~~

Đây là tổng requests/s của mỗi service. Nếu thêm một query 5xx, chỉ vẽ song song không stack vì lỗi là tập con của tổng.

### 17.2. Thành phần cộng được để stack

~~~promql
sum by (service, status_class) (
  rate(
    http_requests_total{
      environment="production",
      service="checkout"
    }[5m]
  )
)
~~~

Mỗi series là requests/s thuộc một status class. Chỉ bật stacking nếu các status class cùng tạo một phân hoạch của cùng tập requests.

### 17.3. Error rate %, không stack với throughput

~~~promql
100 *
sum by (service) (
  rate(
    http_requests_total{
      environment="production",
      status_class="5xx"
    }[5m]
  )
)
/
sum by (service) (
  rate(
    http_requests_total{
      environment="production"
    }[5m]
  )
)
~~~

Panel này có unit percent (0–100). Đặt threshold SLO/SLI nếu có; không cộng nó vào stacked requests/s.

### 17.4. P95 latency, không stack p50/p99

Với classic histogram giả định `http_request_duration_seconds_bucket`:

~~~promql
histogram_quantile(
  0.95,
  sum by (service, le) (
    rate(
      http_request_duration_seconds_bucket{
        environment="production"
      }[5m]
    )
  )
)
~~~

Unit là seconds. Có thể hiển thị milliseconds theo format hoặc nhân 1.000 nếu thống nhất. Vẽ p50, p95, p99 thành các **lines riêng không stack**, vì quantiles không phải thành phần cộng được.

### 17.5. Cảnh báo sample count rất thấp

Error rate 50% với 2 requests trong một phút khác mức ảnh hưởng tuyệt đối so với 50% của 100.000 requests. Đặt panel request rate/count gần error rate; nếu cần, kèm logic traffic minimum trong cảnh báo.

## 18. LogQL: log entries không đồng nhất với requests

Loki có thể tạo các metric từ logs, ví dụ:

~~~logql
sum by (service_name) (
  count_over_time(
    {environment="production"} |= "ERROR" [5m]
  )
)
~~~

Kết quả là **số log entries chứa ERROR trong 5 phút** theo service, không phải HTTP requests lỗi.

### 18.1. Không stack LogQL count với PromQL requests

Một request có thể ghi nhiều log entries; collector có thể tạo duplicate/multiline entries. Cộng log count với request count tạo ra tổng không có nghĩa. Tách hai panels với labels chỉ rõ nguồn dữ liệu.

### 18.2. So sánh xu hướng

Có thể đặt panel LogQL count cạnh error rate Prometheus để xem sự kiện log có trùng thời gian không. Nếu hai đường nhìn giống nhau, đó là **tương quan**, chưa chứng minh lỗi log là nguyên nhân 5xx.

### 18.3. Chuẩn hóa timestamp và window

Log event timestamp có thể khác ingestion time. Metric PromQL `rate(...[5m])` là trung bình/counter slope theo một cửa sổ. Khi so hai panels, giữ time range, bước truy vấn và window đủ rõ.

## 19. Trace durations và waterfall không phải stacked series

Trong Tempo, parent span có thể bao trùm child span và các child có thể overlap. Vì vậy:

~~~text
Root checkout: 1.000 ms
  ├─ inventory client: 200 ms
  └─ payment client:   700 ms
       └─ DB child:    500 ms
~~~

Không cộng 1.000 + 200 + 700 + 500 để ra 2.400 ms; DB nằm trong payment và cả hai nằm trong root. Hãy dùng trace waterfall để xem dependencies và critical path.

### 19.1. P95 trace duration và p95 span duration

Một panel p95 của một operation cụ thể khác với p95 end-to-end request. Đặt tên rõ **p95 payment client span (ms)** hoặc **p95 checkout request (ms)**; không gộp hai đường thành một stacked latency chart.

### 19.2. Gaps trong trace

Một khoảng trống giữa các child spans chưa chắc là queue wait; có thể do code chưa instrument, scheduling hoặc spans bị thiếu. Không tô khoảng trống thành một “thành phần latency” nếu chưa đo bằng instrumentation phù hợp.

## 20. Sắp xếp panels để so được mà không làm lệch trực giác

Một dashboard incident analysis có thể dùng các nhóm sau:

~~~text
Service health – production / checkout
Environment | Cluster | Service | Instance | Time range

Row 1: SLO và tác động
  [Request rate: rps]   [Error rate: %]   [p95 latency: ms]

Row 2: Phân rã traffic
  [Stacked 2xx/4xx/5xx: rps]   [Total requests: rps]

Row 3: Năng lực hệ thống
  [CPU utilization: 0–100%]   [Memory used/max: GiB]

Row 4: Điều tra
  [HTTP 5xx events / logs]   [Traces chậm và links]
~~~

### 20.1. Một panel một câu hỏi

Đặt một câu hỏi vận hành trên mỗi panel: “Error rate có tăng?”, “Đóng góp của route nào lớn nhất?”, “CPU có chạm limit?” Không ép CPU, errors và latency cùng nằm trong một panel chỉ vì chúng thuộc một incident.

### 20.2. Small multiples

Nếu muốn so CPU của nhiều replicas, dùng repeated Time series panels với **cùng Y scale** hoặc một chart chung nếu số series còn đọc được. Auto range riêng mỗi panel có thể phóng đại những biến động nhỏ.

### 20.3. Giữ trục và layout nhất quán khi so sánh

Khi so trước/sau release hoặc giữa environments, thống nhất:

- Time range hoặc cách chọn baseline.
- Units.
- Min/max hoặc chính sách auto-range.
- Rate window/step.
- Series grouping.
- Threshold và cách tô màu.

## 21. Tooltip, legend và nhãn trục là bằng chứng kiểm tra

Một thiết kế minh bạch cho người xem truy ngược từ hình tới số:

- Tooltip hiển thị giá trị thực, unit, timestamp, service và series.
- Legend có tên dễ nhận diện, không phải `Series 1`.
- Nếu stack, tooltip có thể giúp kiểm tra các thành phần và tổng theo time point.
- Nếu hai trục, legend/axis cho biết series dùng trục nào.
- Nếu dùng thang log hoặc trục zoom, mô tả panel ghi rõ.
- Threshold có ý nghĩa nghiệp vụ và không che các mốc trục.

### 21.1. Tooltip All không sửa trục sai

Trong Grafana, tooltip All có thể giúp so nhiều series tại cùng thời điểm. Nhưng nó không khiến stacked series sai trở thành đúng; người xem vẫn có thể cảm nhận sai diện tích đã vẽ.

### 21.2. Legend calculations cần đúng ý nghĩa

`Last`, `Min`, `Max`, `Mean` không đồng nghĩa tùy loại series. Mean của error rate theo các time points không nhất thiết là error rate toàn bộ cửa sổ nếu traffic thay đổi mạnh; tỷ lệ toàn khoảng thường cần tính tử/mẫu từ counters hoặc histogram phù hợp.

### 21.3. Threshold có thể bị cắt khỏi vùng hiển thị

Nếu threshold là CPU 80% nhưng trục Y cố định max 70%, threshold không hiện. Đừng để người xem tưởng CPU hoàn toàn dưới ngưỡng chỉ vì chart bị clip. Kiểm tra Y range trên những kịch bản spike vượt ngưỡng.

## 22. Màu sắc, fill và stacking dễ tạo hiệu ứng quá mức

Diện tích tô màu có sức nặng thị giác hơn line đơn. Với Time series:

- Dùng fill nhẹ khi muốn nhấn mạnh khối lượng/area thật.
- Không lạm dụng opacity/gradient nếu làm khó đọc các series nhỏ.
- Tránh stack những series cùng màu khiến người xem không phân biệt thành phần.
- Đảm bảo contrast và biểu thị ý nghĩa bằng nhãn/shape, không chỉ màu.
- Đừng dùng màu đỏ cho một tăng trưởng bình thường chỉ để gây chú ý.

### 22.1. Zero-centered đối với giá trị âm/dương

Với delta/derivative có thể âm và dương, cân nhắc trục đối xứng quanh 0 để thấy hướng thay đổi. Đừng stack giá trị âm/dương như thể chúng là thành phần cùng dấu của một tổng nếu nghiệp vụ không định nghĩa phép cộng đó.

### 22.2. Percent stacked không phải heatmap

Heatmap có trục giá trị theo bucket và cường độ thể hiện count/rate. 100% stacked area là tỷ trọng của các series. Hai hình trả lời câu hỏi khác nhau. Nếu muốn phân phối latency theo buckets, dùng cách biểu diễn phân phối có semantics phù hợp, không stack cumulative histogram buckets.

## 23. Ví dụ sai và cách sửa: ba lỗi thường thấy

### 23.1. Sai: cắt trục CPU

**Dữ liệu:** CPU 62→66% trong 30 phút. Panel auto-range 61–67% và tô area đậm; người xem tưởng CPU tăng đột biến nghiêm trọng.

**Sửa:** panel tổng quan có Y 0–100%, tooltip rõ, threshold 85% nếu đó là tiêu chuẩn vận hành. Nếu cần phân tích biến động 4 điểm phần trăm, tạo panel thứ hai “CPU zoom 60–70%” và ghi rõ zoom.

### 23.2. Sai: stack total với HTTP 5xx

**Dữ liệu:** Total 100 rps, 5xx 10 rps. Grafana stacked area hiển thị tổng 110 rps.

**Sửa:** tách thành 90 rps non-5xx +10 rps 5xx với điều kiện phân hoạch đúng; hoặc vẽ total/5xx bằng hai đường không stack.

### 23.3. Sai: hai trục CPU và latency

**Dữ liệu:** CPU 45–55%; p95 latency 180–600 ms. Hai trục Y được chỉnh để đỉnh cùng chiều cao, tạo cảm giác CPU trực tiếp gây latency spike.

**Sửa:** hai panels cùng time range; xem thêm trace, GC logs, request rate, queue depth và CPU throttling. Không gán nhân quả từ hai đường có auto-range khác nhau.

## 24. Tình huống điều tra: checkout đột ngột có nhiều lỗi

**Dữ liệu giả định** cho service checkout:

| Tín hiệu | Bình thường | Sự cố |
| --- | ---: | ---: |
| Total requests | 1.000 rps | 1.200 rps |
| HTTP 5xx requests | 20 rps | 180 rps |
| Error rate | 2% | 15% |
| p95 latency | 250 ms | 900 ms |
| Process CPU | 40% | 72% |

### 24.1. Kiểm tra trục

Nếu error rate panel Y 14–16%, 15% có thể trông như một spike cực đại mà không thấy baseline 2%. Chọn range đủ bao phủ trước/sau sự cố và hiển thị threshold (nếu có). CPU 40→72% phải đọc trên trục phần trăm nhất quán để so với mức giới hạn, không để auto-range 39–73%.

### 24.2. Kiểm tra stacking

Không stack 1.200 rps total với 180 rps 5xx. Tổng hiển thị 1.380 rps là sai. Có thể hiển thị:

| Thành phần | Sự cố |
| --- | ---: |
| Non-5xx | 1.020 rps |
| 5xx | 180 rps |
| Tổng | 1.200 rps |

Nếu hệ thống phân loại mọi request đúng một nhóm, Normal stack theo status class là phù hợp. 100% stack cho thấy 15% lỗi nhưng phải đặt cạnh total 1.200 rps.

### 24.3. Kiểm tra hai trục

CPU và p95 latency đều tăng không đồng nghĩa CPU tăng là nguyên nhân duy nhất của latency. Hiển thị hai panels cùng time range, sau đó mở Loki logs và Tempo traces để kiểm tra timeout, database latency, GC hoặc queue.

### 24.4. Đánh giá mức ảnh hưởng

So với bình thường:

- Requests tổng tăng 20%.
- 5xx requests tăng từ 20 lên 180 rps (tăng 9 lần).
- Error rate tăng từ 2% lên 15% (tăng 13 điểm phần trăm).
- p95 latency tăng từ 250 lên 900 ms.
- CPU tăng từ 40 lên 72% (tăng 32 điểm phần trăm).

Mỗi thay đổi có **đơn vị và mẫu số khác nhau**. Không gom chúng vào một trục hoặc stacked total.

### 24.5. Báo cáo đúng

“Trong 15 phút sau triển khai, checkout error rate tăng từ 2% lên 15%, tương ứng 5xx requests/s tăng từ 20 lên 180; traffic tổng cũng tăng từ 1.000 lên 1.200 rps. p95 latency tăng lên 900 ms và CPU lên 72%. Hai tín hiệu sau là tương quan thời gian, cần đối chiếu logs/traces để xác định nguyên nhân.”

Không viết “CPU tăng 80% làm latency tăng 3,6 lần” chỉ vì hai đường được chỉnh chung chiều cao.

## 25. Quy trình kiểm tra một panel Grafana trước khi công bố

1. Ghi câu hỏi panel muốn trả lời.
2. Xác định metric name, đơn vị, nguồn dữ liệu và kiểu (counter/gauge/histogram).
3. Kiểm tra labels: service, instance, route, environment, status class.
4. Mở Explore và xem giá trị thô hoặc Table để đối chiếu.
5. Kiểm tra PromQL aggregation và đơn vị sau phép tính.
6. Nếu Bar chart, xác minh gốc 0 cho so sánh độ lớn.
7. Nếu Time series Y auto-range, kiểm tra min/max trên time range bình thường và bất thường.
8. Nếu trục zoom/cắt, ghi chú rõ và kèm panel mức tuyệt đối.
9. Nếu dùng logarithmic/symlog, xác minh dữ liệu 0/âm và ghi scale.
10. Nếu stacking, chứng minh các series là phân hoạch không chồng lấn của cùng tổng.
11. Nếu 100% stacking, đặt panel tổng/thông lượng tuyệt đối bên cạnh.
12. Nếu nhiều trục Y, hỏi có thể thay bằng small multiples không.
13. Nếu giữ dual-axis, gắn unit/trục rõ ràng bằng Field overrides.
14. Thử ít nhất hai time ranges và kích thước màn hình khác nhau.
15. Xem No data, gap, scrape errors, spikes và threshold vượt max.
16. Hover tooltip để so giá trị biểu đồ với query/table.
17. Kiểm tra legend không nhầm tên series hoặc aggregation.
18. Thử Viewer role và link Explore/logs/traces liên quan nếu panel hỗ trợ.
19. Chụp screenshot có đủ axes, units, time range cho báo cáo.
20. Ghi hạn chế và lý do thiết kế khi có quyết định không mặc định.

### 25.1. Thao tác cấu hình trong Grafana panel editor

Với Time series hoặc Bar chart có hỗ trợ các tùy chọn tương ứng, quy trình thực hành:

1. Vào dashboard, mở menu panel rồi chọn **Edit**.
2. Kiểm tra **Query** và **Query options**: Prometheus data source, metric, aggregation, step/min interval.
3. Trong **Standard options**, chọn **Unit** đúng trước; kiểm tra Min/Max và Soft min/Soft max nếu visualization hỗ trợ.
4. Với **Time series**, mở nhóm **Axis** để xem placement, label, scale Linear/Logarithmic/Symlog và các thiết lập phạm vi tương ứng theo phiên bản.
5. Trong **Graph styles** hoặc nhóm tùy chọn hiển thị tương ứng, tìm **Stack series**; chỉ chọn Normal/100% khi đã chứng minh các thành phần cộng được.
6. Với **Field overrides**, chọn field/series cần ghi đè rồi đặt unit, axis placement hoặc display properties có chủ đích; tránh override nhầm series mới.
7. Với **Bar chart**, xác minh trục giá trị có baseline 0 khi so sánh độ cao/chiều dài cột.
8. Dùng **Inspect / Data** hoặc Explore để xem frame/giá trị thật; hover tooltip và thử một khoảng có spike.
9. **Apply/Save** sau khi thử ít nhất hai services hoặc instances và một time range bất thường.

Các tên mục có thể thay đổi theo phiên bản Grafana hoặc plugin visualization. Nếu editor không có một tùy chọn, không cố mô phỏng bằng transformation khiến dữ liệu đổi nghĩa; chọn visualization khác phù hợp hơn.

### 25.2. Sơ đồ quyết định về stacking và nhiều trục

~~~mermaid
flowchart TD
    A["Có nhiều chuỗi cần hiển thị"] --> B{"Cùng đơn vị, cùng thời gian?"}
    B -->|Không| C["Tách thành nhiều panel cùng time range"]
    B -->|Có| D{"Các thành phần không chồng lấn, cộng được?"}
    D -->|Có| E{"Cần xem tổng hay tỷ trọng?"}
    E -->|Tổng| F["Normal stacking và kiểm tra tổng"]
    E -->|Tỷ trọng| G["100% stacking kèm panel tổng tuyệt đối"]
    D -->|Không| H["Đường độc lập, không stacking"]
    H --> I{"Có cần hai trục Y khác đơn vị?"}
    I -->|Không| J["Cùng trục Y, cùng unit và thang đo"]
    I -->|Có| K["Ưu tiên small multiples"]
    K --> L["Nếu vẫn dùng dual-axis: ghi rõ unit, range và cảnh báo tương quan"]
~~~

## 26. Bảng kiểm lỗi giao diện và cách xử lý

| Dấu hiệu | Nguy cơ | Hướng xử lý |
| --- | --- | --- |
| Trục Bar bắt đầu từ 190 ms | Phóng đại chênh lệch độ cao | Trục gốc 0 hoặc đổi loại chart |
| CPU 60–65% chiếm hết chiều cao | Người xem tưởng tăng khổng lồ | Y 0–100% hoặc panel zoom có nhãn |
| Hai Time series mỗi panel một auto range | Không thể so mức tuyệt đối | Cùng Y range hoặc Table |
| Fixed Max nhỏ hơn spike | Clip dữ liệu và threshold | Soft max hoặc max đủ lớn |
| Log scale không ghi rõ | Người đọc nhầm tỷ lệ và chênh lệch | Thêm axis/title/description |
| Giá trị 0 bị bỏ khi log scale | Đọc thiếu dữ liệu | Đổi scale hoặc xử lý 0 minh bạch |
| Normal stack total + errors | Đếm trùng | Stack các status class loại trừ nhau |
| 100% stack chỉ 2xx và 5xx | Mẫu số thiếu 4xx/3xx | Thêm nhóm hoặc đổi tiêu đề |
| 100% stack mà không có total | Không thấy quy mô traffic | Thêm panel request rate/count |
| Stack p50/p95/p99 | “Tổng latency” vô nghĩa | Vẽ lines riêng |
| Stack histogram cumulative buckets | Đếm trùng quan sát | Dùng bins không chồng lấn/heatmap |
| Stack heap used/committed/max | Cộng các mức bao hàm nhau | Ba đường không stack |
| Stack CPU % nhiều instances | Denominator không tương đồng | Cores hoặc từng instance |
| CPU % và latency ms dùng hai trục auto | Tạo tương quan thị giác giả | Small multiples cùng thời gian |
| Điểm giao trên dual-axis | Hiểu nhầm giá trị bằng nhau | Giải thích axes/tách panel |
| Query rate và increase cùng panel | Nhầm requests/s với requests | Chuẩn hóa đơn vị trước khi so |
| Missing sample nối thành đường | Che scrape gap | Hiển thị null/no data đúng |
| Mean error rate theo series | Có thể lệch khi traffic khác nhau | Tính tử/mẫu theo đúng counters |
| Log entries gọi là failed requests | Sai mức độ ảnh hưởng | Tách metric/log semantics |
| Hình screenshot mất tick labels | Không thể xác minh trục | Xuất ảnh đầy đủ axes/time range |

## 27. Bài thực hành có hướng dẫn

**Điều kiện:** Có Grafana với Prometheus data source và quyền chỉnh dashboard lab. Các ví dụ sử dụng metric HTTP giả định; nếu môi trường khác schema, đổi tên metric/labels cho đúng. Không yêu cầu thay đổi dữ liệu production.

### Phần A — Nhận diện cắt trục

1. Tạo Time series CPU hoặc một gauge ratio theo instance có dữ liệu thật.
2. Ghi Min, Max và unit hiện tại.
3. Quan sát trong một time range bình thường và một time range có spike.
4. Đặt trục Y 0–100 nếu metric là percent 0–100; ghi cảm nhận khác biệt.
5. Tạo bản sao phục vụ điều tra chi tiết với Y range hẹp, title ghi rõ “Zoom”.
6. Tạo Bar chart so hai services, xác minh cột bắt đầu từ 0.
7. Ghi lại ảnh hai cách vẽ cùng giá trị, có đủ tick labels và time range.

### Phần B — Kiểm tra stacking

8. Tạo query requests/s nhóm theo status class.
9. Xác minh các nhóm không chồng lấn và cộng lại thành total.
10. Bật Normal stacking, ghi total ở một timestamp kiểm chứng.
11. Bật 100% stacking, ghi phần trăm từng status class.
12. So với request rate tổng ở panel khác để thấy quy mô.
13. Thử thêm một query total và quan sát tổng bị đếm trùng; sau đó **loại bỏ query sai**.
14. Thử p95 và p99 latency; giữ lines không stack và cùng unit.

### Phần C — So nhiều trục

15. Tạo hai series CPU usage percent và p95 latency ms từ nguồn có dữ liệu.
16. Thử hiển thị chung một panel với hai trục Y, ghi lại ranges.
17. Đổi range của một trục Y và xem giao điểm/độ dốc thị giác thay đổi thế nào.
18. Tách thành hai Time series panels cùng time range và đối chiếu lại.
19. Viết rõ quyết định giữ hay bỏ dual-axis dựa trên khả năng người xem hiểu đơn vị.

### Phần D — Kiểm tra dữ liệu nền

20. Đối chiếu values bằng Table/Explore thay vì chỉ nhìn hình.
21. Thử chọn time range ngắn/dài và kiểm tra max data points/step.
22. Xem gaps khi scrape bị thiếu trong lab; không điền zero tùy tiện.
23. Nếu có Loki, đối chiếu LogQL count với PromQL request rate và nêu khác biệt đơn vị.
24. Nếu có Tempo, mở trace waterfall và giải thích vì sao child duration không được cộng vào parent.
25. Ghi câu trả lời cho các câu hỏi tự đánh giá.

### Bảng nghiệm thu

| Nội dung | Bằng chứng | Kết quả |
| --- | --- | --- |
| Axis baseline | Bar và panel mức tuyệt đối có baseline phù hợp | PASS / FAIL / NOT TESTED |
| Trục zoom | Có title, unit và tick labels rõ | PASS / FAIL / NOT TESTED |
| Time range | Hai phương án so với cùng phạm vi | PASS / FAIL / NOT TESTED |
| Soft/Fixed range | Không clip spike hoặc threshold | PASS / FAIL / NOT TESTED |
| Normal stack | Chỉ thành phần cộng được, tổng đúng | PASS / FAIL / NOT TESTED |
| 100% stack | Denominator đúng và có panel tổng | PASS / FAIL / NOT TESTED |
| Quantiles | p50/p95/p99 không stack | PASS / FAIL / NOT TESTED |
| Dual-axis | Unit/range rõ hoặc chuyển small multiples | PASS / FAIL / NOT TESTED |
| PromQL semantics | Rate/count/percent phân biệt đúng | PASS / FAIL / NOT TESTED |
| No data | Missing không bị xem là zero | PASS / FAIL / NOT TESTED |
| Tooltip và legend | Giá trị và đơn vị kiểm chứng được | PASS / FAIL / NOT TESTED |
| Drilldown | Liên kết logs/traces có đúng phạm vi khi có | PASS / FAIL / NOT TESTED |

## 28. Câu hỏi tự đánh giá

### Câu 1

CPU tăng từ 60% lên 65%. Vì sao biểu đồ có Y 59–66% có thể gây hiểu nhầm?

**Gợi ý:** Trục Y hẹp làm chênh lệch nhỏ chiếm toàn chiều cao; cần đọc giá trị và baseline.

### Câu 2

Bar chart so p95 200 ms và 240 ms có nên bắt đầu từ 190 ms không?

**Gợi ý:** Không nếu người đọc dùng chiều dài cột để so mức độ; nên có gốc 0 hoặc đổi visualization.

### Câu 3

Total requests 100 rps, 5xx 5 rps. Normal stack hai series cho 105 rps có đúng không?

**Gợi ý:** Không; lỗi là tập con của total. Chỉ stack các nhóm loại trừ lẫn nhau.

### Câu 4

Vì sao 100% stack không nói đủ về số requests lỗi?

**Gợi ý:** Nó chỉ cho tỷ trọng; tổng traffic có thể thay đổi mạnh.

### Câu 5

Có thể stack p50, p95 và p99 thành “total latency” không?

**Gợi ý:** Không. Quantiles không cộng được.

### Câu 6

Hai đường CPU % và latency ms giao nhau trên dual-axis. Có nghĩa chúng bằng nhau không?

**Gợi ý:** Không. Mỗi đường dùng một trục, đơn vị và phạm vi khác.

### Câu 7

Khi nào log scale là lựa chọn hợp lý và cần lưu ý gì với zero?

**Gợi ý:** Khi giá trị dương trải nhiều bậc độ lớn; log scale không biểu diễn zero/âm thông thường.

### Câu 8

Tại sao không stack cumulative histogram buckets?

**Gợi ý:** Bucket lớn bao gồm các bucket nhỏ, nên cộng sẽ đếm trùng.

### Câu 9

Tại sao `rate(counter[5m])` không được đặt chung như cùng đơn vị với `increase(counter[5m])`?

**Gợi ý:** Rate là count mỗi giây; increase là count trong cửa sổ.

### Câu 10

Dashboard No data khi mất scrape. Có thể hiển thị zero để đồ thị không bị ngắt không?

**Gợi ý:** Không nên; zero là giá trị đo, No data là thiếu đo đạc.

## 29. Checklist trước khi bàn giao

- [ ] Panel title nêu đúng phép đo và phạm vi.
- [ ] Đã xác minh metric/log query trong Explore.
- [ ] Units đúng với giá trị query: bytes, seconds, rps, count hoặc percent.
- [ ] Trục Bar có gốc 0 khi chiều dài mã hóa mức tuyệt đối.
- [ ] Trục zoom Time series được ghi rõ và có điểm tham chiếu mức tuyệt đối.
- [ ] Các panels dùng để so sánh có Y range/scale nhất quán.
- [ ] Fixed Max không giấu spike hoặc thresholds.
- [ ] Soft min/max được dùng đúng mục đích.
- [ ] Linear/log/symlog được chọn theo dữ liệu và có nhãn rõ.
- [ ] Zero/âm không bị lặng lẽ bỏ khi dùng log scale.
- [ ] Time range, step và rate lookback window được kiểm tra.
- [ ] No data/gaps không bị thay bằng 0 không có căn cứ.
- [ ] Series được stack đều cùng đơn vị và cùng semantics.
- [ ] Không stack total với subsets.
- [ ] Không stack quantiles, histogram cumulative buckets, heap used/committed/max hoặc trace parent/child durations.
- [ ] 100% stack có mẫu số đầy đủ và panel tổng tuyệt đối bên cạnh.
- [ ] CPU % các instances khác denominator không bị cộng sai.
- [ ] Dual-axis có tên trục, unit và lý do rõ; cân nhắc small multiples trước.
- [ ] Tooltip, legend và axis ticks cho phép kiểm tra giá trị gốc.
- [ ] Threshold, màu và fill không phóng đại cảm nhận.
- [ ] Screenshot/report giữ đủ trục, unit và time range.
- [ ] Đã thử ít nhất hai time ranges, nhiều instances và kịch bản spike.
- [ ] Có đường chuyển sang logs/traces khi cần xác minh nguyên nhân.

## 30. Tài liệu tham khảo

- [Grafana: Time series visualization](https://grafana.com/docs/grafana/latest/panels-visualizations/visualizations/time-series/) — trục, style, stacking, axis options và cách hiển thị chuỗi thời gian.
- [Grafana: Configure standard options](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-standard-options/) — unit, min/max, soft min/max và standard field options.
- [Grafana: Configure field overrides](https://grafana.com/docs/grafana/latest/panels-visualizations/configure-overrides/) — ghi đè kiểu hiển thị, unit, axes và cấu hình theo field.
- [Grafana: Bar chart visualization](https://grafana.com/docs/grafana/latest/panels-visualizations/visualizations/bar-chart/) — bar charts, categories và field display.
- [Prometheus: Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/) — instant/range vectors, labels và timestamps.
- [Prometheus: Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/) — rate, increase, histogram_quantile và semantics.
- [Grafana Loki: Metric queries](https://grafana.com/docs/loki/latest/query/metric_queries/) — các hàm như count_over_time để tạo metric từ log entries.
- [Grafana Tempo: TraceQL](https://grafana.com/docs/tempo/latest/traceql/) — truy vấn spans và traces phục vụ điều tra latency.

Tên các tùy chọn Grafana, giá trị mặc định và khả năng của từng visualization có thể thay đổi theo phiên bản/plugin. Hãy kiểm tra màn hình editor trong môi trường triển khai; mọi ví dụ PromQL/LogQL đều cần điều chỉnh metric names và labels theo dữ liệu thực tế.

## 31. Ghi nhớ

**Một đồ thị đúng số vẫn có thể gây sai cảm nhận nếu trục, stacking hoặc nhiều hệ quy chiếu không được thiết kế minh bạch.** Với biểu đồ cột về mức tuyệt đối, ưu tiên gốc 0. Với Time series, chỉ zoom trục Y khi cần thấy biến động nhỏ và phải ghi rõ phạm vi. Không cố định max khiến spike biến mất, không giấu zero/no data, và không dùng log scale mà quên giải thích.

**Chỉ stack những thành phần cùng đơn vị, cùng thời gian và không chồng lấn**; không cộng total với errors, p95 với p99, heap used với max, cumulative histogram buckets hay trace parent với child. 100% stacking nói về tỷ trọng chứ không nói về quy mô. Hai trục Y có thể hữu ích nhưng rất dễ tạo tương quan thị giác giả; khi có thể, dùng hai panels cùng time range với đơn vị rõ.

Trong Grafana phục vụ quan sát và điều tra sự cố, mục tiêu cuối cùng là giúp người xem từ hình vẽ truy ngược được về **giá trị, đơn vị, mẫu số, thời điểm, service và bằng chứng liên quan**. Hình ảnh phải làm rõ sự cố, không tạo thêm một sự cố do cách vẽ.
