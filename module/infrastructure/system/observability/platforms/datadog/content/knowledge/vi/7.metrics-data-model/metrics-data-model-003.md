# Gauge, count và rate trong dữ liệu đo lường

Một metric có giá trị 120 chưa cho biết nó đang mô tả điều gì. Đó có thể là 120 kết nối đang mở, 120 yêu cầu trong một khoảng, hoặc 120 yêu cầu mỗi giây. Nếu chọn sai loại dữ liệu hoặc phép tổng hợp, biểu đồ vẫn có thể hiển thị nhưng kết luận vận hành sẽ sai.

Bài học phân biệt gauge, count và rate theo ý nghĩa đo lường, sau đó giải thích cách Datadog xử lý chúng theo đường gửi và cách truy vấn. Điểm cần giữ rõ là **loại gửi**, **loại được lưu hoặc hiển thị** và **phép tính trong truy vấn** không phải lúc nào cũng cùng một tên.

## 1. Ba câu hỏi quyết định loại đo

| Loại | Câu hỏi | Ví dụ |
|---|---|---|
| Gauge | Trạng thái hoặc đại lượng đang là bao nhiêu? | Số kết nối đang mở, lượng RAM đang dùng |
| Count | Có bao nhiêu sự kiện trong một khoảng? | Số yêu cầu hoàn tất trong 10 giây |
| Rate | Mỗi giây có bao nhiêu sự kiện hoặc biến thiên? | Yêu cầu mỗi giây, byte mỗi giây |

Datadog phân biệt COUNT theo lượng trong khoảng, RATE theo lượng chuẩn hóa mỗi giây, còn GAUGE là một giá trị chụp trạng thái. Loại metric ảnh hưởng cách truy vấn và hiển thị. [Metrics Types](https://docs.datadoghq.com/metrics/types/)

### Cùng từ “số lượng” nhưng khác loại

- “Số công việc đang chờ” thường là gauge: hàng đợi hiện có bao nhiêu việc.
- “Số công việc hoàn tất trong khoảng” là count.
- “Số công việc hoàn tất mỗi giây” là rate.

Không chọn count chỉ vì giá trị là số nguyên. Hãy chọn theo câu hỏi và cách nguồn phát giá trị.

## 2. Gauge: một trạng thái tại thời điểm đo

Gauge phù hợp với đại lượng có thể tăng hoặc giảm theo trạng thái:

- RAM đang dùng.
- Kết nối đang mở.
- Độ dài hàng đợi.
- Nhiệt độ.
- Dung lượng còn trống.

Nếu hàng đợi có các phép đo:

```text
09:00:00 -> 32 việc
09:00:10 -> 28 việc
09:00:20 -> 25 việc
```

Giá trị 25 mô tả trạng thái tại lần đo cuối. Không thể cộng 32 + 28 + 25 rồi kết luận đã có 85 công việc đi qua hàng đợi. Một công việc có thể xuất hiện trong nhiều lần đo.

### 2.1. Giá trị trong khoảng gửi

Với cách gửi qua Agent được mô tả trong tài liệu, gauge giữ mẫu cuối trong một khoảng thu hoặc lần check tương ứng. Nếu nhiều giá trị được gửi trong cùng khoảng, không mặc định tất cả sẽ trở thành các điểm riêng. [Metrics Types](https://docs.datadoghq.com/metrics/types/)

Điều đó khác với việc dashboard lấy trung bình nhiều điểm gauge theo thời gian để vẽ một khoảng dài.

### 2.2. Gauge có thể được cộng theo nguồn không?

Có thể, nếu ý nghĩa nguồn cho phép.

Ví dụ, mỗi worker sở hữu một hàng đợi riêng và các công việc không trùng. Tổng độ dài ba hàng đợi có thể là tổng backlog.

Nhưng nếu ba Agent cùng đọc một hàng đợi dùng chung, cộng ba gauge sẽ đếm cùng trạng thái nhiều lần. Phép toán đúng phụ thuộc mô hình nguồn, không chỉ loại GAUGE.

## 3. Count: lượng sự kiện trong một khoảng

Giả sử hai khoảng liên tiếp có:

| Khoảng | Thời lượng | Yêu cầu hoàn tất |
|---|---:|---:|
| A | 10 giây | 120 |
| B | 10 giây | 90 |

Count là 120 và 90. Giá trị giảm giữa hai khoảng không có nghĩa bộ đếm bị reset; mỗi điểm đang mô tả lượng sự kiện của một khoảng riêng.

Tổng hai khoảng không trùng là:

```text
120 + 90 = 210 yêu cầu
```

Để phép cộng có nghĩa, cần biết các khoảng được bao phủ, có thiếu dữ liệu không và nguồn có đếm trùng không.

### 3.1. Count khác bộ đếm tích lũy

Một nguồn có thể trả:

```text
Tổng từ lúc khởi động:
1000 -> 1120 -> 1210
```

Đây là bộ đếm tích lũy. Các lượng tăng tương ứng là:

```text
1120 - 1000 = 120
1210 - 1120 = 90
```

Không gửi nguyên 1000, 1120 và 1210 như thể mỗi số là lượng mới phát sinh trong từng khoảng.

### 3.2. Lần đo đầu và reset

Với bộ đếm tích lũy, cần cơ chế xác định baseline và xử lý reset. Nếu nguồn khởi động lại và trả giá trị nhỏ, không nên coi hiệu âm là số sự kiện âm.

Mỗi collector có cơ chế riêng cho tình huống này. Hãy dùng chức năng phù hợp với bộ đếm tích lũy và kiểm chứng hành vi khi nguồn restart, thay vì tự áp dụng phép trừ đơn giản cho mọi mẫu.

## 4. Rate: chuẩn hóa theo thời gian

Nếu có N sự kiện trong khoảng dài Δt giây:

```text
rate = N / Δt
```

Ví dụ:

```text
120 yêu cầu trong 10 giây -> 12 yêu cầu/giây
90 yêu cầu trong 10 giây  -> 9 yêu cầu/giây
```

Rate giúp so sánh khi thời lượng khoảng khác nhau.

| Khoảng | Thời lượng | Count | Rate |
|---|---:|---:|---:|
| A | 10 giây | 120 | 12/giây |
| B | 30 giây | 90 | 3/giây |

Hai count chỉ nói lượng sự kiện. Rate cho thấy cường độ ở khoảng A lớn hơn.

### 4.1. Trung bình rate phải xét thời lượng

Với bảng trên:

```text
Tổng = 120 + 90 = 210 yêu cầu
Tổng thời gian = 10 + 30 = 40 giây
Rate chung = 210 / 40 = 5,25 yêu cầu/giây
```

Trung bình đơn giản:

```text
(12 + 3) / 2 = 7,5 yêu cầu/giây
```

không đúng cho toàn 40 giây vì hai khoảng có độ dài khác nhau.

Đây là ví dụ tính toán khái niệm, không mô phỏng đầy đủ mọi cơ chế rollup của Datadog.

### 4.2. Từ rate về lượng

Nếu một rate đại diện đầy đủ cho khoảng tương ứng:

```text
count của khoảng = rate × thời lượng khoảng
```

Với nhiều khoảng, cộng các lượng sau khi nhân đúng thời lượng.

Không cộng trực tiếp các giá trị mỗi giây rồi gọi kết quả là tổng sự kiện mà không xét khoảng lấy mẫu.

## 5. Loại gửi và loại trong Datadog

Datadog hỗ trợ nhiều đường gửi như Agent check, DogStatsD hoặc API. Cùng một ý định đo có thể đi qua những phép xử lý khác nhau.

Cần ghi ba lớp:

```text
Nguồn đang phát gì?
  -> hàm hoặc giao thức gửi xử lý thế nào?
  -> dữ liệu vào Datadog có type và ý nghĩa gì?
```

### 5.1. Ví dụ với Agent check

Một số hàm có ý nghĩa khác nhau:

| Hàm AgentCheck | Giá trị đầu vào | Kết quả khái quát |
|---|---|---|
| gauge() | Trạng thái hiện tại | Gauge |
| count() | Lượng trong khoảng check | Count |
| monotonic_count() | Bộ đếm tích lũy | Delta dạng Count |
| rate() | Mẫu bộ đếm nguồn | Delta chia thời gian, được lưu dạng Gauge |

Đặc biệt, rate() của Agent check không có nghĩa bạn luôn truyền vào một rate đã chia sẵn. Tài liệu mô tả Agent tính delta rồi chuẩn hóa theo thời gian. [Metric Submission: Custom Agent Check](https://docs.datadoghq.com/metrics/custom_metrics/agent_metrics_submission/)

Ví dụ đọc hiểu trong ngữ cảnh một custom check:

```python
self.gauge("learning.queue.depth", current_queue_depth, tags=tags)

self.count("learning.jobs.completed", completed_since_last_interval, tags=tags)

self.monotonic_count(
    "learning.jobs.completed_delta",
    cumulative_completed,
    tags=tags,
)
```

Đây là các lựa chọn cho những hợp đồng đo khác nhau, không phải yêu cầu gửi cả ba cho cùng một dữ liệu.

### 5.2. DogStatsD Count có thể xuất hiện dạng Rate

Với DogStatsD, COUNT được tổng hợp theo khoảng flush rồi chuẩn hóa theo thời gian; metric tương ứng được lưu dạng RATE trong Datadog. Vì vậy, một số thập phân trên biểu đồ không tự chứng minh ứng dụng đã đếm “một phần yêu cầu”. [Metric Submission: DogStatsD](https://docs.datadoghq.com/metrics/custom_metrics/dogstatsd_metrics_submission/)

Ví dụ, nếu lượng của một khoảng là 5 và khoảng dài 10 giây, dạng chuẩn hóa là 0,5/giây.

Điều cần làm là xác nhận đường gửi và cách truy vấn, không đổi metric sang gauge chỉ để biểu đồ hết số thập phân.

### 5.3. Tên hậu tố không quyết định type

Một metric tên requests.count không tự là COUNT. Một metric tên requests.rate cũng có thể đang được lưu dưới type khác tùy cách gửi.

Xem type cùng tài liệu nguồn và mã phát. Đừng chỉ đoán từ tên.

## 6. Hai phép tổng hợp khác nhau

### 6.1. Tổng hợp theo nguồn

Ví dụ, ba worker có số công việc hoàn tất trong cùng khoảng:

```text
worker A: 10
worker B: 20
worker C: 30
```

Nếu các sự kiện không trùng, tổng toàn nhóm là 60.

Nếu lấy trung bình, kết quả 20 mô tả trung bình mỗi worker, không phải lượng toàn nhóm.

### 6.2. Tổng hợp theo thời gian

Ví dụ, một worker có counts 10, 20, 30 ở ba khoảng không trùng. Tổng theo thời gian là 60.

Đối với gauge backlog 10, 20, 30, tổng 60 không mang cùng ý nghĩa. Có thể cần giá trị trung bình, lớn nhất hoặc cuối tùy câu hỏi.

### 6.3. Đọc truy vấn có ý thức

Một truy vấn có thể đồng thời tổng hợp qua nhiều nguồn và nhiều khoảng. Cần biết:

- Nguồn nào được lọc.
- Chiều nào được nhóm.
- Phép tổng hợp theo nguồn.
- Cách tổng hợp theo thời gian.
- Loại metric và modifier.

Không chỉ nhìn từ sum hoặc avg xuất hiện ở một chỗ rồi suy ra toàn bộ phép tính.

## 7. as_count() và as_rate()

Datadog cung cấp các modifier để xem COUNT và RATE dưới dạng lượng trong khoảng hoặc chuẩn hóa mỗi giây. as_count() phụ thuộc khoảng rollup; as_rate() thể hiện dạng mỗi giây theo hành vi của type và metadata. [Metric Type Modifiers](https://docs.datadoghq.com/metrics/custom_metrics/type_modifiers/)

Với metric thử đã được gửi đúng dạng count/rate:

```text
sum:learning.requests.completed{env:staging}.as_count()
```

và:

```text
sum:learning.requests.completed{env:staging}.as_rate()
```

trả lời hai câu hỏi khác nhau.

### 7.1. Dạng count không tự là tổng của toàn trang

Một điểm ở dạng as_count có thể biểu diễn lượng trong một bucket hiển thị. Muốn tổng của cả cửa sổ, cần chọn phép tổng hợp của toàn cửa sổ phù hợp.

Nếu bạn nhìn một cột và cho rằng đó là tổng 24 giờ chỉ vì trang đang xem 24 giờ, có thể đang nhầm bucket với toàn phạm vi.

### 7.2. Dạng rate cần ghi đơn vị

Một ngưỡng “lớn hơn 100” chưa đủ rõ. Hãy ghi 100 yêu cầu/giây hoặc 100 yêu cầu trong cửa sổ đã chọn.

Hai ngưỡng có thể khác nhau rất lớn về hành vi cảnh báo.

### 7.3. Modifier không sửa được nguồn bị đo sai

Nếu ứng dụng gửi gauge bằng bộ đếm tích lũy, thêm as_count không tự suy ra đầy đủ delta đúng của nguồn.

Sửa hợp đồng đo ở nơi phát hoặc collector phù hợp. Đừng dùng một modifier để che việc chưa biết số liệu đầu vào là snapshot, delta hay cumulative.

## 8. Rollup làm thay đổi cách nhìn

Khi xem khoảng dài, biểu đồ cần gom điểm theo các bucket. Rollup quyết định khoảng và cách tổng hợp theo thời gian. [Rollup](https://docs.datadoghq.com/dashboards/functions/rollup/)

Ví dụ, một rate ổn định 2 yêu cầu/giây có thể tương ứng:

```text
Bucket 10 giây -> 20 yêu cầu
Bucket 60 giây -> 120 yêu cầu
```

Dạng count thay theo độ dài bucket, trong khi cường độ mỗi giây không đổi.

Vì vậy, khi zoom ra rồi thấy cột count cao hơn, chưa thể kết luận lưu lượng tăng. Hãy kiểm tra bucket, modifier và đơn vị.

### Đừng nhầm count số điểm với lượng sự kiện

Nếu mỗi điểm chứa số sự kiện trong một khoảng, việc đếm có bao nhiêu điểm là một phép đo khác với cộng lượng sự kiện trong các điểm đó.

Tương tự, có 10 mẫu gauge không có nghĩa có 10 công việc nghiệp vụ.

## 9. Tỷ lệ lỗi cần cùng phạm vi và cùng cách hiểu

Giả sử hai khoảng có:

| Khoảng | Lỗi | Tổng yêu cầu |
|---|---:|---:|
| A | 1 | 2 |
| B | 0 | 998 |

Tỷ lệ của toàn 1000 yêu cầu:

```text
(1 + 0) / (2 + 998) = 0,1%
```

Trung bình đơn giản của tỷ lệ từng khoảng:

```text
(50% + 0%) / 2 = 25%
```

Hai phép tính trả lời câu hỏi khác nhau. Nếu mục tiêu là tỷ lệ lỗi trên toàn lượng yêu cầu, cần cộng lượng lỗi và tổng yêu cầu trước khi chia.

Trong monitor Datadog, as_count có thể làm thay đổi thứ tự tổng hợp và phép toán so với đường đánh giá khác. Cần đọc preview và chọn cách tính đúng mục tiêu. [as_count() in Monitor Evaluations](https://docs.datadoghq.com/monitors/guide/as-count-in-monitor-evaluations/)

Ngoài type, tử số và mẫu số còn phải khớp dịch vụ, môi trường, thời gian và phạm vi nguồn. Một bộ lọc thiếu tag có thể làm tỷ lệ sai dù phép toán đúng.

## 10. Mất dữ liệu không đồng nghĩa giá trị bằng 0

### Với gauge

Không có mẫu mới chưa chứng minh backlog bằng 0 hay CPU nhàn rỗi.

### Với count

Không nhận được sự kiện có thể nghĩa là không phát sinh, hoặc tuyến gửi đã gián đoạn. Cần biết hợp đồng của nguồn có gửi 0 đều hay chỉ phát khi có sự kiện.

### Với rate

Không có điểm rate mới không đồng nghĩa lưu lượng bằng 0. Việc điền hoặc giữ giá trị trên biểu đồ có thể là hành vi trình bày, không phải phép đo mới.

Khi thiết kế monitor, cần xác định riêng hành vi dữ liệu thiếu. Không dùng phép tính số học để thay thế kiểm tra sức khỏe tuyến telemetry.

## 11. Những lỗi thường gặp

| Lỗi | Vì sao sai | Cách sửa mô hình |
|---|---|---|
| Dùng count cho số kết nối đang mở | Trạng thái bị hiểu như sự kiện mới | Dùng gauge theo câu hỏi |
| Gửi tổng tích lũy như delta mỗi khoảng | Cộng lặp lượng đã đếm | Dùng cơ chế cumulative phù hợp |
| Chia một rate đã chuẩn hóa thêm lần nữa | Làm sai đơn vị và giá trị | Xác nhận đường gửi trước khi biến đổi |
| Cộng các gauge theo thời gian để đếm công việc | Một đối tượng có thể được quan sát nhiều lần | Phát count sự kiện riêng |
| Trung bình rate của các khoảng không bằng nhau | Bỏ qua trọng số thời lượng | Dùng tổng lượng trên tổng thời gian |
| Dùng tên metric để đoán type | Tên không quyết định cách lưu | Xem metadata và nguồn |
| Đổi type để làm biểu đồ đẹp hơn | Có thể làm sai lịch sử và monitor | Sửa hợp đồng, đánh giá chuyển đổi |
| Đổi zoom rồi so count không xem bucket | Khoảng tổng hợp đã khác | So cùng ý nghĩa thời gian |
| Dùng 0 cho mọi lỗi thu thập | Che sự cố nguồn | Phân biệt dữ liệu thiếu và phép đo 0 |

Thay type của metric hiện có có thể ảnh hưởng những biểu đồ và monitor đang dùng. Không thực hiện chỉ như một thao tác trình bày cục bộ.

## 12. Hợp đồng metric nên ghi gì?

Một mẫu đề xuất:

```text
Tên:
Câu hỏi vận hành:
Đại lượng và đơn vị:
Nguồn phát:
Snapshot / delta / cumulative:
Hàm hoặc giao thức gửi:
Khoảng gửi:
Type trong Datadog:
Phạm vi tag:
Cách xử lý reset:
Hành vi khi không có hoạt động:
Hành vi khi mất nguồn:
Cách truy vấn lượng và tốc độ:
```

Ví dụ cho số công việc hoàn tất:

```text
Đại lượng: số công việc hoàn tất.
Nguồn: worker sau khi xác nhận hoàn tất.
Giá trị gửi: số phát sinh, không phải tổng từ lúc khởi động.
Phạm vi: env và service ổn định.
Đơn vị xem tốc độ: công việc/giây.
Đơn vị xem lượng: công việc trong cửa sổ.
```

Thông tin này giúp người viết dashboard không phải đoán ý nghĩa từ tên.

## 13. Bài tập tính và lựa chọn type

### Bài 1: phân loại

Chọn gauge, count, rate hoặc cumulative counter cho:

1. Số người dùng đang có phiên hoạt động.
2. Số email gửi trong khoảng.
3. Tổng email gửi từ lúc tiến trình khởi động.
4. Số byte mỗi giây qua một đường truyền.
5. Số công việc còn trong hàng đợi.

Giải thích dựa trên đại lượng, không dựa trên việc số có nguyên hay không.

### Bài 2: chuẩn hóa

Một khoảng 20 giây có 80 yêu cầu. Khoảng kế tiếp 40 giây có 120 yêu cầu.

Tính count chung, rate của từng khoảng và rate chung. Chỉ ra vì sao trung bình đơn giản hai rate có thể khác kết quả mong muốn.

### Bài 3: bộ đếm reset

Nguồn trả các giá trị 500, 560 rồi 15 sau một lần restart.

Mô tả vì sao không dùng hiệu âm làm lượng sự kiện và cần kiểm chứng gì trong collector.

### Bài 4: kiểm chứng Datadog

Trong môi trường thực hành được giao:

1. Chọn một gauge có ý nghĩa rõ.
2. Chọn một metric đếm sự kiện qua đường gửi đã biết.
3. Ghi type thực trong Datadog.
4. Xem dạng count và rate khi phù hợp.
5. Thay khoảng xem, ghi cách bucket ảnh hưởng kết quả.
6. Đối chiếu với một lượng sự kiện thử đã biết.

Không đổi type của metric production để hoàn thành bài tập.

## 14. Tự kiểm tra kiến thức

1. Gauge, count và rate trả lời ba câu hỏi nào?
2. Vì sao số kết nối hiện tại thường là gauge?
3. Count giảm giữa hai khoảng có nhất thiết là reset không?
4. Count theo khoảng khác cumulative counter ra sao?
5. Vì sao cần xét thời lượng khi gộp nhiều rate?
6. Loại gửi qua DogStatsD có thể khác loại xuất hiện trong Datadog như thế nào?
7. rate() của Agent check cần được hiểu khác việc truyền một số mỗi giây ra sao?
8. as_count có làm một gauge tích lũy tự thành count đúng không?
9. Vì sao count theo bucket thay đổi khi zoom?
10. Khi nào “không có sự kiện” khác “không có dữ liệu”?

Đọc metric đúng bắt đầu từ ý nghĩa vật lý của số liệu: trạng thái, lượng trong khoảng hay lượng mỗi giây. Khi ý nghĩa đó được giữ qua đường gửi, type và truy vấn, dashboard cùng monitor mới có thể trả lời đúng câu hỏi vận hành.