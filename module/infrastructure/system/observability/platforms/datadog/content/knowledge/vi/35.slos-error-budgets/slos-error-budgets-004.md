# Monitor-based SLO và thời gian monitor đạt yêu cầu

Một monitor có thể đang ở trạng thái OK sau khi nhóm khắc phục sự cố. Tuy vậy, SLO 30 ngày vẫn có thể chưa đạt vì khoảng thời gian ALERT trước đó còn nằm trong cửa sổ đánh giá. Ngược lại, monitor vừa chuyển ALERT nhưng SLO dài hạn vẫn có thể đang đạt mục tiêu.

Monitor-based SLO trong Datadog giúp trả lời câu hỏi: **trong cửa sổ đã chọn, phần thời gian được đánh giá là tốt theo monitor chiếm bao nhiêu?** Để hiểu con số này, cần biết monitor đã đánh giá điều kiện nào, cho đối tượng nào và xử lý khoảng thiếu dữ liệu ra sao.

Bài học thuộc nội dung SLO và error budget, tập trung vào cách chọn monitor nguồn, đọc thời gian trạng thái và diễn giải kết quả vận hành. Metrics, logs và APM traces vẫn cần thiết để xác định nguyên nhân khi monitor phản ánh chất lượng suy giảm.

Sau bài học, bạn có thể:

- Giải thích phép đo thời gian của monitor-based SLO.
- Phân biệt threshold monitor với target SLO.
- Tính uptime từ một bảng thời gian đơn giản.
- Hiểu ảnh hưởng của WARN, NO DATA, nhiều monitor và nhiều group.
- Phân biệt mute thông báo với điều chỉnh phép tính bằng SLO correction.
- Tạo một bản đặc tả và quy trình kiểm tra trước khi dùng SLO để ra quyết định.

Mọi tên dịch vụ, monitor ID, metric và con số trong ví dụ đều do bài học xây dựng để thực hành.

## 1. SLO đang đo trạng thái của một phép đánh giá

### 1.1. Định nghĩa cơ bản

Monitor-based SLO lấy thời gian thể hiện hành vi tốt của monitor làm SLI. Datadog hỗ trợ monitor thuộc nhóm Metric Monitor Types, Synthetic và Service Checks. [Datadog Monitor-based SLOs](https://docs.datadoghq.com/service_level_objectives/monitor/).

Có thể mô tả:

```text
SLI thời gian
  = thời gian được tính là tốt
    / tổng thời gian được tính trong cửa sổ
```

Nếu không có khoảng bị loại hoặc quy tắc đặc biệt và đã phân loại đầy đủ thời gian:

```text
Uptime %
  = 100 × (Tổng thời gian - Thời gian xấu)
          / Tổng thời gian
```

Cần giữ cụm “được tính” trong định nghĩa. Với dữ liệu thiếu, Synthetic bị pause hoặc SLO correction, không thể mặc định mẫu số luôn bằng toàn bộ khoảng lịch đang nhìn.

### 1.2. Từ dữ liệu đến kết quả SLO có nhiều lớp

```mermaid
flowchart LR
    A[Metric hoặc kết quả kiểm tra] --> B[Query và phạm vi monitor]
    B --> C[Threshold, cửa sổ và quy tắc đánh giá]
    C --> D[Chuỗi trạng thái monitor]
    D --> E[Phân loại thời gian cho SLO]
    E --> F[So sánh với target của cửa sổ SLO]
```

Một thay đổi ở lớp đầu có thể đi đến kết quả cuối. Một thay đổi cấu hình ở giữa cũng có thể làm ý nghĩa phép đo khác đi dù hệ thống thực tế không thay đổi.

Ví dụ:

```text
Dữ liệu nguồn:
  latency của Checkout theo từng region.

Monitor:
  đánh giá latency theo cửa sổ và threshold đã chọn.

SLO:
  tính phần thời gian monitor đạt yêu cầu trong 30 ngày.
```

Con số SLO này mô tả kết quả của cả chuỗi đánh giá, không trực tiếp đếm từng request nhanh hay chậm.

### 1.3. Uptime của monitor cần được đặt tên đúng

Giả sử monitor kiểm tra CPU cao. SLO xây trên monitor đó phản ánh thời gian điều kiện CPU không ở mức ALERT theo cấu hình. Nó chưa tự chứng minh toàn bộ luồng mua hàng đã hoạt động tốt.

Đối với một monitor kiểm tra luồng mua hàng qua Synthetic, con số gần với trải nghiệm hành trình hơn, nhưng vẫn bị giới hạn bởi dữ liệu kiểm thử, vị trí chạy và điều kiện alert của test.

Một tên đủ rõ có thể là:

```text
Checkout gateway latency — monitor uptime
Checkout synthetic journey — monitor uptime
Checkout worker capacity — internal operational objective
```

Không dùng một tên quá rộng như “Toàn bộ ứng dụng sẵn sàng” nếu monitor nguồn chỉ đánh giá một điều kiện hẹp.

## 2. Phân biệt ba ngưỡng thường bị nhầm

### 2.1. Threshold monitor quyết định trạng thái

Giả sử monitor minh họa có query:

```text
avg(last_5m):avg:lab.checkout.latency_ms{env:prod,service:checkout-api} by {region} > 800
```

Metric `lab.checkout.latency_ms` là metric tự tạo trong ví dụ, có đơn vị mili giây.

Query này minh họa việc so sánh giá trị trung bình được đánh giá với `800 ms`. Nó không khẳng định mọi request trong năm phút đều vượt 800 ms.

Cấu hình monitor gồm query, threshold, cửa sổ và các lựa chọn đánh giá. Source Data thể hiện dữ liệu nguồn; Evaluated Data giúp xem kết quả theo cấu hình đánh giá. [Datadog Configure Monitors](https://docs.datadoghq.com/monitors/configuration/).

### 2.2. Target SLO quyết định mức thời gian cần đạt

Một target minh họa:

```text
Ít nhất 99,9% thời gian được tính trong 30 ngày gần nhất
phải đạt yêu cầu theo monitor nguồn.
```

Ở đây:

| Thành phần | Ý nghĩa |
| --- | --- |
| 800 ms | Ngưỡng trong ví dụ monitor để xác định trạng thái |
| Năm phút | Cửa sổ dữ liệu của monitor tại mỗi lần đánh giá |
| 99,9% | Mức thời gian tốt cần đạt cho SLO |
| 30 ngày | Cửa sổ tổng hợp trạng thái của SLO |

Sửa target SLO từ 99,9% thành 99% không làm monitor đổi threshold. Sửa threshold monitor từ 800 ms thành 1.200 ms lại thay đổi điều kiện tạo trạng thái mà SLO phụ thuộc.

### 2.3. Warning của monitor và warning của SLO thuộc hai lớp

WARN của monitor phản ánh một mức cảnh báo trước ALERT. Trong monitor-based SLO, WARN được tính như OK. [Datadog Monitor-based SLOs](https://docs.datadoghq.com/service_level_objectives/monitor/).

Một mức warning của SLO, nếu có, lại liên quan đến tỷ lệ chất lượng tích lũy so với mục tiêu. Hai mức này không nên được dùng thay tên cho nhau.

Ví dụ:

```text
Monitor đang WARN:
  có thể là dấu hiệu cần chú ý,
  nhưng thời gian đó vẫn được tính tốt theo quy tắc SLO này.

SLO đang cảnh báo:
  tỷ lệ thời gian trong cửa sổ đã tiến gần hoặc chạm
  mức chất lượng mà nhóm muốn theo dõi.
```

Nếu WARN đã biểu thị một trải nghiệm mà người dùng không chấp nhận, hãy xem lại thiết kế monitor và mô hình SLI. Không giả định mọi màu vàng đều bị tính là thời gian xấu.

## 3. Tính thời gian đạt yêu cầu từ một monitor

### 3.1. Dùng một bảng thời gian có giả định rõ ràng

Xét một ngày đủ 1.440 phút, không có dữ liệu thiếu hoặc correction. Giả sử monitor có lịch sử:

| Khoảng | Thời lượng | Trạng thái | Phân loại trong ví dụ |
| --- | --- | --- | --- |
| 00:00–09:00 | 540 phút | OK | Tốt |
| 09:00–09:20 | 20 phút | WARN | Tốt |
| 09:20–09:35 | 15 phút | ALERT | Xấu |
| 09:35–24:00 | 865 phút | OK | Tốt |
| Tổng | 1.440 phút |  |  |

Từ bảng:

```text
Thời gian tốt = 540 + 20 + 865 = 1.425 phút
Thời gian xấu = 15 phút

SLI = 1.425 / 1.440 × 100
    ≈ 98,9583%
```

Một khoảng WARN dài 20 phút không làm giảm SLI trong mô hình này. Khoảng ALERT 15 phút mới là phần xấu của ví dụ.

Khoảng một ngày ở đây chỉ phục vụ tính tay. Nó không có nghĩa bạn cấu hình target SLO một ngày nếu loại target đó không có trong công cụ.

### 3.2. Đếm thời lượng, không đếm số lần thông báo

Giả sử monitor ALERT một lần trong 15 phút và gửi nhiều renotify. Số thông báo không quyết định số phút xấu.

Tương tự, ba lần ALERT ngắn có thể có tổng thời lượng nhỏ hơn một lần ALERT dài. Muốn hiểu SLO, hãy xem thời điểm chuyển trạng thái và độ dài từng khoảng.

Ví dụ:

```text
Tình huống A:
  một lần ALERT kéo dài 20 phút.

Tình huống B:
  bốn lần ALERT, mỗi lần 2 phút.
  tổng 8 phút.

Nếu các điều kiện tính khác giống nhau:
  A có thời gian xấu nhiều hơn B.
```

Số incident, số page và thời gian trạng thái là các đại lượng có liên hệ nhưng không đồng nhất.

### 3.3. Giữ quy ước ranh giới thời gian

Khi lập bảng để đối chiếu, có thể dùng khoảng bắt đầu có hiệu lực và kết thúc trước mốc kế tiếp:

```text
[09:20, 09:35): ALERT
[09:35, ...):  OK
```

Quy ước này tránh đếm trùng đúng mốc 09:35. Khi so với Datadog, xem cùng múi giờ và cùng khoảng dữ liệu để tránh lệch ranh giới.

Không lấy một ảnh chụp trạng thái OK lúc 09:40 rồi suy ra cả giờ trước đó đều tốt.

### 3.4. Giới hạn độ chi tiết cần phù hợp mục tiêu

Datadog giới hạn độ chính xác target monitor-based: cửa sổ 7 và 30 ngày cho hai chữ số thập phân; 90 ngày cho ba chữ số. [Datadog Service Level Objectives](https://docs.datadoghq.com/service_level_objectives/#setting-slo-targets).

Một mục tiêu rất sát 100% có phần thời gian xấu cho phép rất nhỏ. Cần so mức đó với độ chi tiết và cách đánh giá monitor thực tế.

Ví dụ, nếu phần dung sai chỉ vài giây nhưng monitor không phân biệt chính xác những biến động ở độ dài đó, số chữ số đẹp không tạo ra một phép đo có ý nghĩa.

## 4. Cấu hình monitor nguồn là một phần của định nghĩa SLI

### 4.1. Cửa sổ đánh giá có thể làm trạng thái khác dữ liệu thô

Giả sử có một đỉnh latency ngắn. Monitor dùng average trong năm phút có thể xử lý khác monitor dùng maximum trên cùng dữ liệu.

Điều đó dẫn đến hai câu hỏi riêng:

```text
Dữ liệu:
  có request hoặc điểm đo chậm không?

Trạng thái:
  tổng hợp và ngưỡng của monitor có tạo ALERT không?
```

SLO phụ thuộc câu hỏi thứ hai. Vì vậy, không dùng monitor-based SLO để khẳng định một tỷ lệ request cụ thể nếu chưa có phép đo sự kiện tương ứng.

### 4.2. Thời điểm hồi phục cũng phụ thuộc cấu hình

Threshold hồi phục hoặc cách tổng hợp có thể khiến monitor còn ALERT sau khi một số điểm dữ liệu đã trở lại bình thường. Evaluation delay còn làm monitor đánh giá một đoạn dữ liệu quá khứ thay vì đoạn vừa kết thúc. [Datadog Configure Monitors](https://docs.datadoghq.com/monitors/configuration/).

Ví dụ tự xây dựng:

```text
10:00:
  ứng dụng bắt đầu phản hồi bình thường trở lại.

10:00–10:05:
  cửa sổ mà monitor dùng vẫn có thể chứa dữ liệu lỗi trước đó.

Sau các lần đánh giá:
  monitor mới chuyển về OK khi điều kiện hồi phục đạt.
```

Không gán những mốc trong ví dụ thành độ trễ cố định cho mọi monitor. Khi điều tra, đọc query và lựa chọn đánh giá thực tế.

### 4.3. Thay monitor không chỉ thay “độ nhiễu”

Trước khi sửa threshold hoặc cửa sổ để giảm cảnh báo, hãy ghi lại:

- Monitor có đang làm nguồn cho SLO nào không?
- Sửa đổi có thay đổi điều kiện thời gian tốt không?
- Người dùng báo cáo SLO có cần biết định nghĩa mới không?
- Có cần xem lại các khoảng lỗi đại diện theo cả hai cấu hình không?

Ví dụ, nâng ngưỡng latency có thể giảm thời gian ALERT nhưng chưa làm dịch vụ nhanh hơn. Kết quả SLO tốt lên sau thay đổi cần được diễn giải với lịch sử cấu hình.

### 4.4. Resolve thủ công không sửa dữ liệu

Resolve ở trang monitor tạm đưa trạng thái về OK; lần đánh giá kế tiếp vẫn theo dữ liệu và có thể đưa monitor trở lại trạng thái lỗi. [Datadog Monitor Status Page](https://docs.datadoghq.com/monitors/status/).

Trong quy trình vận hành, hãy ghi rõ một trạng thái là hồi phục từ dữ liệu hay vừa được thao tác thủ công. Không coi nút resolve là bằng chứng chất lượng đã ổn định hoặc là cách sửa SLO.

## 5. NO DATA phải được đọc theo cấu hình

### 5.1. Nhãn giống nhau có thể có cách tính khác nhau

Datadog ánh xạ On Missing Data sang SLO theo lựa chọn của monitor. `Show NO DATA` được tính uptime, còn `Show NO DATA and notify` được tính downtime. [Migrating to On Missing Data Configuration](https://docs.datadoghq.com/monitors/guide/on_missing_data/).

Các trường hợp chính:

| Lựa chọn monitor | Tác động trong SLO |
| --- | --- |
| Evaluate as zero | So zero với threshold; kết quả quyết định tốt/xấu |
| Show last known status | Giữ trạng thái được biết trước đó |
| Show NO DATA | Uptime |
| Show NO DATA and notify | Downtime |
| Show OK | Uptime |

Đừng rút gọn quy tắc thành “mọi NO DATA đều xấu” hoặc “mọi trạng thái khác ALERT đều tốt” mà bỏ qua lựa chọn xử lý dữ liệu thiếu.

### 5.2. Evaluate as zero cần đọc cùng hướng so sánh

Ví dụ tự xây dựng:

```text
Monitor A:
  cảnh báo khi số lỗi > 10.
  Kết quả rỗng được đánh giá như 0:
  0 không vượt 10, nên không đạt điều kiện ALERT đó.

Monitor B:
  cảnh báo khi số heartbeat < 1.
  Kết quả rỗng được đánh giá như 0:
  0 nhỏ hơn 1, nên đạt điều kiện ALERT.
```

Cùng giá trị thay thế zero nhưng ý nghĩa khác nhau. Số lỗi không xuất hiện và heartbeat không xuất hiện là hai tình huống vận hành khác nhau.

### 5.3. Giữ trạng thái cũ có thể kéo dài phần tốt hoặc xấu

Giả sử dữ liệu dừng lúc 12:00:

```text
Nếu trạng thái trước đó là OK:
  lựa chọn giữ trạng thái cũ có thể tiếp tục biểu thị tốt.

Nếu trạng thái trước đó là ALERT:
  lựa chọn đó có thể tiếp tục biểu thị xấu.
```

Khi thấy một dải trạng thái kéo dài, kiểm tra thời điểm dữ liệu cuối cùng. Dải đó có thể phản ánh lựa chọn giữ trạng thái, chưa phải quan sát liên tục về dịch vụ.

### 5.4. Cấu hình cũ và mới cần được đọc đúng

Monitor được quản lý qua API có thể vẫn dùng các trường No Data cũ; chúng không tự động được nâng cấp thành `on_missing_data`. [Migrating to On Missing Data Configuration](https://docs.datadoghq.com/monitors/guide/on_missing_data/).

Trong bài thực hành, chỉ cần ghi đúng cấu hình đang có. Không thay trường cấu hình hàng loạt khi chưa xác định tác động lên monitor và SLO liên quan.

Ví dụ phần cấu hình cần nhận biết:

```json
{
  "on_missing_data": "show_and_notify_no_data"
}
```

Đây là một lựa chọn minh họa, không phải mặc định nên áp dụng cho mọi metric.

### 5.5. SLO cao vẫn cần bằng chứng dữ liệu đầy đủ

Nếu một nguồn telemetry ngừng gửi mà lựa chọn của monitor tính khoảng đó là uptime, SLO có thể vẫn cao. Nhóm cần thêm kiểm tra khả năng quan sát của chính nguồn dữ liệu.

Trong hồ sơ, ghi:

```text
Có kỳ vọng dữ liệu liên tục không?
Nguồn nào xác nhận dịch vụ còn hoạt động?
Khoảng không có dữ liệu được tính thế nào?
Ai kiểm tra khi nguồn telemetry gián đoạn?
```

Các câu hỏi này giúp phân biệt chất lượng dịch vụ với mức độ đầy đủ của phép đo.

## 6. Nhiều monitor và nhiều group làm thay đổi cách đọc overall

### 6.1. Overall cần mọi đối tượng trong phạm vi cùng đạt

Với monitor-based SLO có groups, overall uptime yêu cầu các group trong phạm vi đều uptime. Nó không phải trung bình các phần trăm riêng lẻ. [Datadog SLO Type Comparison](https://docs.datadoghq.com/service_level_objectives/guide/slo_types_comparison/).

Xét hai group A và B trong 10 khoảng dài bằng nhau, không có dữ liệu thiếu hay correction:

| Khoảng | A | B | Overall tốt? |
| --- | --- | --- | --- |
| 1 | OK | OK | Có |
| 2 | OK | OK | Có |
| 3 | ALERT | OK | Không |
| 4 | ALERT | ALERT | Không |
| 5 | OK | ALERT | Không |
| 6 | OK | OK | Có |
| 7 | OK | OK | Có |
| 8 | OK | OK | Có |
| 9 | OK | OK | Có |
| 10 | OK | OK | Có |

Kết quả:

```text
A tốt 8/10 khoảng = 80%.
B tốt 8/10 khoảng = 80%.

Overall tốt ở 1, 2, 6, 7, 8, 9, 10:
  7/10 khoảng = 70%.
```

Không cộng thời gian xấu thành bốn khoảng vì khoảng 4 bị trùng giữa hai group. Cũng không lấy trung bình 80% và 80% để kết luận overall là 80%.

### 6.2. Có thể nghĩ về hợp của các khoảng xấu

Với ví dụ đơn giản đã phân loại đầy đủ:

```text
Khoảng xấu của overall
  = hợp các khoảng xấu của đối tượng được tính.

Khoảng tốt của overall
  = các khoảng mà tất cả đối tượng được tính đều tốt.
```

Mô hình này hữu ích khi đối chiếu nhiều monitor. Nó không thay thế các quy tắc đặc biệt của Synthetic hoặc dữ liệu thiếu.

Nếu thêm một monitor không phục vụ cùng mục tiêu chất lượng, bạn có thể làm SLO phản ánh thêm một điều kiện mà người đọc chưa biết. Hãy giải thích vì sao mỗi monitor phải tham gia.

### 6.3. Một multi alert monitor và nhiều monitor là hai cấu hình khác

Khi nguồn là một multi alert monitor, Datadog có lựa chọn tính trên các group được chọn. Khi nguồn gồm nhiều monitor, lựa chọn group đó không được hỗ trợ. [Datadog Monitor-based SLOs](https://docs.datadoghq.com/service_level_objectives/monitor/).

Ví dụ:

```text
Phương án A:
  một monitor latency, nhóm theo region.
  Có thể xác định nhóm region trong phạm vi SLO.

Phương án B:
  monitor latency + monitor lỗi kết nối.
  SLO phản ánh kết hợp các monitor đã chọn.
```

Hai phương án có ý nghĩa khác nhau. Nếu mục tiêu chỉ dành cho region production cụ thể, hãy xác nhận cách chọn nguồn có diễn đạt đúng phạm vi trước khi tạo.

### 6.4. SLO tags không tự lọc dữ liệu của monitor

Giả sử SLO được gắn `env:prod` nhưng monitor nguồn còn theo dõi cả production và staging. Tag trên đối tượng SLO dùng để tổ chức không tự viết lại query hoặc tập group của monitor.

Hồ sơ nên có ba dòng riêng:

```text
SLO metadata:
  tên, team, service, environment dùng để quản lý.

Monitor nguồn:
  ID và query thật đang đánh giá dữ liệu.

Groups được tính:
  tất cả hoặc danh sách chọn rõ ràng.
```

Khi một SLO production bị ảnh hưởng bởi staging, kiểm tra nguồn và groups trước khi chỉ sửa nhãn hiển thị.

### 6.5. Group thay đổi cần được theo dõi

Một monitor nhóm theo host hoặc container có thể có tập đối tượng biến động nhiều. Một monitor nhóm theo region hoặc service có thể ổn định hơn, nhưng vẫn cần xem lại khi kiến trúc đổi.

Trước khi chọn “tất cả groups”, hãy hỏi:

- Có group thử nghiệm hoặc ngoài phạm vi mục tiêu không?
- Group mới xuất hiện có nên tác động overall không?
- Group không còn báo cáo được xử lý ra sao?
- Danh sách group đã chọn có bỏ quên đối tượng mới không?

Câu trả lời phụ thuộc mục tiêu chất lượng, không chỉ số lượng group mà giao diện có thể hiển thị.

## 7. Synthetic và Service Check cần được đọc theo ngữ nghĩa riêng

### 7.1. Tỷ lệ test pass không đồng nhất với thời gian monitor tốt

Synthetic monitor đánh giá kết quả theo thời gian, retry và điều kiện vị trí. Nó có thể chưa ALERT dù một lần chạy thất bại, hoặc hồi phục khi một số vị trí còn lỗi nếu điều kiện alert không còn thỏa. [Understanding Synthetic Monitor Alerting](https://docs.datadoghq.com/synthetics/guide/how-synthetics-monitors-trigger-alerts/).

Ví dụ tự xây dựng:

```text
Test chạy tại ba vị trí.

Một lần chạy tại vị trí A thất bại,
nhưng điều kiện cảnh báo yêu cầu một mức lỗi duy trì lâu hơn
hoặc phạm vi vị trí khác.

Kết quả từng run:
  có failure.

Trạng thái monitor:
  chưa nhất thiết là ALERT.
```

SLO lấy trạng thái monitor nên không thể được tính lại đơn giản bằng “số lần pass / tổng số lần chạy” mà bỏ qua cấu hình alert.

### 7.2. Overall của Synthetic có thể có ngoại lệ so với nhóm thông thường

Một grouped Synthetic có điều kiện chờ, số group phải thất bại hoặc retry tùy chỉnh có thể tạo overall uptime khác cách gộp trạng thái từng group thông thường. [Datadog Monitor-based SLOs](https://docs.datadoghq.com/service_level_objectives/monitor/).

Do đó, khi dùng Synthetic làm nguồn, ghi lại:

```text
Tần suất chạy.
Các vị trí được chọn.
Fast retries.
Thời gian thất bại phải duy trì.
Số vị trí hoặc điều kiện vị trí để ALERT.
```

Hãy mở một giai đoạn có lỗi thật và giải thích được từ run đến trạng thái monitor rồi đến SLO. Nếu chưa nối được ba lớp đó, chưa nên gắn tên “uptime toàn cầu” với một ý nghĩa rộng hơn điều kiện test đang bảo vệ.

### 7.3. Pause và mute có hậu quả khác nhau

Mute Synthetic monitor vẫn cho test chạy; pause dừng thực thi. [Understanding Synthetic Monitor Alerting](https://docs.datadoghq.com/synthetics/guide/how-synthetics-monitors-trigger-alerts/). Khi pause Synthetic, monitor-based SLO loại khoảng thiếu dữ liệu đó khỏi phép tính. [Datadog Monitor-based SLOs](https://docs.datadoghq.com/service_level_objectives/monitor/).

Đây là một lý do phải ghi lại khoảng pause trong hồ sơ vận hành. SLO sau đó có thể không còn đang tính cùng toàn bộ khoảng thời gian lịch mà người đọc nghĩ đến.

Không dùng pause để làm đẹp chỉ số. Quyết định dừng test cần dựa trên mục đích thực thi và tác động lên khả năng quan sát.

### 7.4. Service Check cũng cần xem lựa chọn thiếu dữ liệu

Với service check monitor, bỏ qua dữ liệu thiếu được tính như uptime; cấu hình cảnh báo khi thiếu dữ liệu được tính như downtime. [Datadog Monitor-based SLOs](https://docs.datadoghq.com/service_level_objectives/monitor/).

Ví dụ, một check database báo OK lúc cuối cùng rồi ngừng gửi cần được diễn giải theo lựa chọn của monitor. Không suy ra database vẫn hoạt động chỉ từ lịch sử SLO nếu bản thân nguồn kiểm tra đã ngừng.

## 8. Mute, downtime và SLO correction là những quyết định khác nhau

### 8.1. Tạm ngưng thông báo không loại thời gian ALERT

Mute monitor không làm thay đổi phép tính monitor-based SLO. [Datadog Monitor-based SLOs](https://docs.datadoghq.com/service_level_objectives/monitor/).

Tình huống mẫu:

```text
22:00:
  nhóm bắt đầu bảo trì và mute thông báo.

22:05–22:15:
  monitor vẫn phản ánh ALERT.

22:15:
  monitor hồi phục.

22:30:
  cửa sổ bảo trì kết thúc.
```

Nếu không có điều chỉnh phép tính và không có quy tắc loại trừ khác, thời gian xấu của tình huống vẫn cần được xét. Việc nhóm đã biết trước tác động không tự biến tác động thành thời gian tốt.

### 8.2. Correction thay đổi tập thời gian được tính

SLO status correction cho phép điều chỉnh cửa sổ theo chính sách. Với monitor-based SLO, khoảng correction bị loại khỏi phép tính. [Datadog Service Level Objectives](https://docs.datadoghq.com/service_level_objectives/#slo-status-corrections).

Ví dụ đơn giản, không có các ngoại lệ khác:

```text
Khoảng quan sát: 1.440 phút.
Có 15 phút ALERT.
Trong đó 10 phút nằm trong một correction được áp dụng.

Tổng thời gian còn được tính:
  1.440 - 10 = 1.430 phút.

Thời gian xấu còn được tính:
  15 - 10 = 5 phút.

Thời gian tốt:
  1.425 phút.

SLI sau correction:
  1.425 / 1.430 × 100
  ≈ 99,6503%.
```

Không tính bằng cách đổi mười phút đó thành uptime trong mẫu số 1.440. Cách loại khỏi mẫu số có ý nghĩa khác việc coi khoảng đó là thời gian tốt.

### 8.3. Cần giữ cả phép đo và lý do điều chỉnh

Một hồ sơ rõ ràng có thể ghi:

```text
Tác động thực tế:
  có 15 phút ALERT.

Điều chỉnh SLO:
  loại 10 phút theo phạm vi bảo trì đã thống nhất.

Nguồn bằng chứng:
  lịch sử monitor, thời điểm bảo trì và hồ sơ correction.

Owner:
  nhóm chịu trách nhiệm duyệt cách diễn giải SLO.
```

Correction không sửa metrics, logs hoặc traces thể hiện sự cố. Nó thay đổi cách tính chỉ số theo phạm vi được áp dụng.

Khi so sánh hai báo cáo, kiểm tra chúng có dùng cùng correction hay không. Nếu không, phần trăm khác nhau có thể do cách tính thay đổi thay vì chất lượng dịch vụ khác đi.

## 9. Tạo monitor-based SLO theo một bản đặc tả

### 9.1. Chọn monitor có ý nghĩa với dịch vụ

Giả sử nhóm muốn theo dõi latency của Checkout tại production. Trước khi tạo SLO, lập hồ sơ:

```text
Tên SLO:
  Checkout gateway latency — monitor uptime.

Mục đích:
  theo dõi thời gian điều kiện latency được monitor đánh giá đạt yêu cầu.

Monitor nguồn:
  ID cụ thể của monitor production.

Phạm vi:
  xác nhận query và region được tính.

Target:
  99,9% trong 30 ngày gần nhất, chỉ là ví dụ.

Thiếu dữ liệu:
  ghi lựa chọn thực tế và ý nghĩa trong SLO.

Giới hạn:
  không trực tiếp đo tỷ lệ request nhanh;
  chưa bao phủ lỗi phía client trước gateway.

Owner:
  nhóm Checkout.
```

Nếu bạn cần biết bao nhiêu request thành công hoặc nhanh, hãy cân nhắc metric-based SLO. Nếu chỉ muốn điều kiện metric theo từng lát thời gian mà không duy trì monitor nền, cân nhắc Time Slice SLO. [Datadog SLO Type Comparison](https://docs.datadoghq.com/service_level_objectives/guide/slo_types_comparison/).

### 9.2. Thao tác qua giao diện

Luồng thực hành:

1. Mở Service Level Objectives và chọn tạo mới.
2. Chọn **By Monitor Uptime**.
3. Tìm monitor nguồn theo tên và xác nhận ID.
4. Nếu dùng một multi alert monitor, xác định tính tất cả hay một số group.
5. Chọn target cùng cửa sổ.
6. Viết tên, mô tả, owner và các tag quản lý.
7. Xem lại nguồn và phạm vi trước khi lưu.
8. Sau khi tạo trong môi trường được phép, mở phần chi tiết và đối chiếu lịch sử.

Hãy kiểm tra các tên monitor giống nhau ở môi trường khác. Chọn đúng chuỗi tên nhưng sai ID vẫn có thể khiến SLO phản ánh dịch vụ khác.

Không cần chọn nhiều monitor để SLO trông đầy đủ. Mỗi nguồn thêm vào phải có lý do liên quan mục tiêu.

### 9.3. Payload API giúp đọc rõ quan hệ tham chiếu

Ví dụ minh họa, với ID giả định:

```json
{
  "name": "Checkout gateway latency - monitor uptime",
  "type": "monitor",
  "description": "Theo doi thoi gian monitor latency Checkout dat yeu cau. Xem query, groups va missing data cua monitor nguon.",
  "monitor_ids": [
    123456789
  ],
  "thresholds": [
    {
      "timeframe": "30d",
      "target": 99.9
    }
  ],
  "tags": [
    "service:checkout-api",
    "env:prod",
    "team:checkout"
  ]
}
```

Với `type: monitor`, `monitor_ids` xác định nguồn; `thresholds` chứa cửa sổ và mục tiêu. API có `groups` để thu hẹp một SLO nguồn từ một monitor. [Create an SLO object](https://docs.datadoghq.com/api/latest/service-level-objectives/create-an-slo-object.md).

Trong payload mẫu không có `groups`. Trước khi áp dụng, cần hiểu phạm vi group của monitor thay vì mặc định tag `env:prod` ở SLO đã lọc dữ liệu.

Nếu cần khai báo groups, lấy giá trị nhóm thật từ monitor hoặc cấu hình được xuất. Không tự đoán chuỗi định danh group.

Bài học chỉ đưa payload để đọc cấu trúc, không gửi yêu cầu tạo tài nguyên.

### 9.4. Giữ ID và mô tả nguồn để kiểm tra về sau

Một bản ghi quản lý nên có:

```text
SLO ID.
Monitor ID hoặc các Monitor ID.
Những group được tính.
Mục tiêu và cửa sổ.
Ngày áp dụng định nghĩa.
Owner và đường dẫn runbook.
Các giới hạn đã biết.
```

API có thao tác đọc chi tiết SLO và lịch sử của SLO để hỗ trợ tra cứu. [Datadog Service Level Objectives API](https://docs.datadoghq.com/api/latest/service-level-objectives/).

## 10. Đọc error budget theo đơn vị thời gian

### 10.1. Ví dụ trên 30 ngày đầy đủ

Giả sử một cửa sổ đủ 30 ngày, không có khoảng bị loại:

```text
Tổng thời gian:
  30 × 24 × 60 = 43.200 phút.

Target:
  99,9%.

Phần xấu cho phép:
  100% - 99,9% = 0,1%.

Error budget:
  43.200 × 0,001 = 43,2 phút.
```

Nếu có 20 phút xấu trong cửa sổ:

```text
SLI:
  (43.200 - 20) / 43.200 × 100
  ≈ 99,9537%.

Budget đã dùng:
  20 / 43,2 × 100
  ≈ 46,30%.

Budget còn lại:
  ≈ 53,70%.
```

“Còn 53,70% budget” không có nghĩa hơn một nửa thời gian có thể lỗi. Nó là phần còn lại của 43,2 phút dung sai trong ví dụ.

### 10.2. Cửa sổ trượt làm kết quả tiếp tục thay đổi

Sự cố cũ có thể rời khỏi cửa sổ trong khi thời gian mới đi vào. Một SLO phục hồi theo cửa sổ không nhất thiết có nghĩa nhóm vừa sửa thêm một lỗi.

Khi ghi nhận một kết quả, giữ:

```text
Thời điểm quan sát.
Múi giờ.
Cửa sổ được dùng.
Tổng thời gian được tính.
Khoảng dữ liệu thiếu hoặc correction liên quan.
Các monitor/group gây thời gian xấu.
```

Nếu có correction hoặc khoảng bị loại, đừng mặc định budget tuyệt đối vẫn bằng 43,2 phút chỉ vì nhãn cửa sổ là 30 ngày. Hãy đối chiếu mẫu số thực tế của phép tính.

### 10.3. Khả năng tạo SLO và khả năng cảnh báo SLO khác nhau

Error budget alerts hỗ trợ monitor-based SLO chỉ khi nguồn hoàn toàn thuộc Metric Monitor Types; SLO nguồn Synthetic hoặc Service Check không thuộc phần hỗ trợ đó. Với monitor-based SLO có groups, error budget alert dựa trên overall. [Datadog Error Budget Alerts](https://docs.datadoghq.com/service_level_objectives/error_budget/).

Vì vậy, trước khi thiết kế luồng thông báo, kiểm tra loại nguồn thay vì giả định mọi SLO đều có cùng khả năng cảnh báo.

Trong bài này, nhiệm vụ chính là hiểu phép đo và phạm vi. Cấu hình cảnh báo tiêu thụ budget cần có người nhận, ngưỡng và quy trình xử lý riêng.

## 11. Đối chiếu kết quả bằng dữ liệu điều tra

### 11.1. Bắt đầu từ khoảng thời gian bị tính xấu

Monitor Status Page cho xem Source Data, Evaluated Data và Transitions để đối chiếu dữ liệu với trạng thái. [Datadog Monitor Status Page](https://docs.datadoghq.com/monitors/status/).

Quy trình điều tra ví dụ:

1. Chọn khoảng SLO giảm.
2. Xác định monitor hoặc group liên quan.
3. Xem thời điểm chuyển ALERT và hồi phục.
4. Đọc dữ liệu nguồn cùng cấu hình đánh giá.
5. Mở logs hoặc traces ở đúng dịch vụ và khoảng thời gian.
6. Ghi nguyên nhân đã có bằng chứng hoặc phần còn chưa rõ.

Giữ cùng time range và tag khi chuyển giữa các sản phẩm. Nếu xem trace của region khác, bạn có thể tìm được dữ liệu bình thường nhưng chưa giải thích được khoảng xấu của SLO.

### 11.2. Logs và traces giải thích tác động

Ví dụ:

```text
SLO:
  có 12 phút xấu liên quan region ap-southeast-1.

Monitor:
  latency vượt điều kiện, ALERT ở khoảng tương ứng.

Logs:
  nhiều timeout đến database trong khoảng đó.

Traces:
  span truy cập database chiếm phần lớn thời lượng.

Thay đổi:
  một cấu hình connection pool vừa được triển khai.
```

Chuỗi trên là giả thuyết điều tra có dữ liệu liên quan. Để kết luận thay đổi là nguyên nhân, cần thêm bằng chứng phù hợp, chẳng hạn kiểm tra cấu hình và diễn biến sau khắc phục.

SLO giúp tìm phần thời gian cần chú ý; nó không tự chỉ ra nguyên nhân gốc.

### 11.3. Đừng so lịch sử trạng thái với một đồ thị khác phép tổng hợp

Một dashboard có thể đang dùng average trên khoảng rộng hơn, bỏ group hoặc hiển thị một percentile khác. Đồ thị trông bình thường không đủ để phủ nhận trạng thái ALERT đã thấy.

Đối chiếu:

```text
Cùng metric hoặc nguồn?
Cùng filter?
Cùng group?
Cùng đơn vị?
Cùng cửa sổ và phép tổng hợp?
Có evaluation delay không?
Có thay đổi cấu hình ở thời điểm đó không?
```

Khi mọi điều kiện đã khớp, bạn mới có cơ sở giải thích chênh lệch giữa dữ liệu đang xem và phép tính SLO.

## 12. Bài thực hành với lịch sử trạng thái mẫu

Bài thực hành có thể làm bằng bảng thời gian mà không cần tạo lỗi trên hệ thống thật.

### 12.1. Phần A: một monitor có WARN và ALERT

Giả sử có 60 phút đầy đủ:

```text
00–20: OK
20–30: WARN
30–35: ALERT
35–60: OK
```

Tính:

```text
Tốt = 20 + 10 + 25 = 55 phút.
Xấu = 5 phút.
SLI = 55 / 60 × 100 ≈ 91,67%.
```

Giải thích vì sao không lấy 45/60: mười phút WARN vẫn được tính tốt theo mô hình này.

### 12.2. Phần B: thêm một group khác

Giả sử A là lịch sử ở phần A; group B chỉ ALERT từ phút 33 đến 40, các thời gian khác OK.

```text
A xấu: [30,35)
B xấu: [33,40)

Hợp thời gian xấu:
  [30,40) = 10 phút.

Overall tốt:
  50 / 60 × 100 ≈ 83,33%.
```

Không cộng 5 + 7 = 12 phút vì có hai phút trùng. Không trung bình SLI của A và B để thay cho phép gộp trạng thái.

### 12.3. Phần C: thêm một khoảng thiếu dữ liệu

Giả sử dữ liệu mất từ phút 45 đến 50. Viết hai diễn biến:

```text
Cấu hình 1:
  Show NO DATA.

Cấu hình 2:
  Show NO DATA and notify.
```

Giải thích cách năm phút đó được tính theo bảng On Missing Data. Sau đó ghi giới hạn: dù cấu hình 1 tính tốt, bạn chưa có bằng chứng nguồn telemetry quan sát đầy đủ dịch vụ trong năm phút đó.

### 12.4. Phần D: xem tác động của correction

Áp dụng một correction từ phút 30 đến 33 trong ví dụ một monitor của phần A:

```text
Tổng còn được tính:
  60 - 3 = 57 phút.

Thời gian xấu còn được tính:
  5 - 3 = 2 phút.

Thời gian tốt:
  55 phút.

SLI:
  55 / 57 × 100 ≈ 96,49%.
```

Giải thích vì sao mẫu số là 57, không phải 60. Ghi rõ đây là ví dụ monitor-based, không mang cách tính correction của loại khác sang.

### 12.5. Bằng chứng hoàn tất bài thực hành

Một kết quả thực hành đủ rõ gồm:

- Monitor hoặc bảng trạng thái được sử dụng.
- Cửa sổ và đơn vị thời gian.
- Quy tắc WARN và NO DATA áp dụng.
- Tập group được tính.
- Các khoảng xấu đã gộp, có xử lý phần trùng.
- Phép tính SLI và tác động của correction nếu có.
- Một giới hạn của phép đo so với trải nghiệm người dùng.

## 13. Những lỗi thiết kế và diễn giải thường gặp

| Biểu hiện | Điều cần xem lại |
| --- | --- |
| SLO cao nhưng người dùng vẫn phàn nàn | Monitor nguồn có bảo vệ đúng hành trình và phạm vi không? |
| SLO không giảm khi dữ liệu biến mất | Lựa chọn On Missing Data và sức khỏe nguồn telemetry |
| Overall thấp hơn từng group | Quy tắc mọi group cùng tốt và các khoảng lỗi không trùng |
| SLO đổi sau khi giảm nhiễu monitor | Threshold, cửa sổ hoặc quy tắc hồi phục đã thay ý nghĩa phép đo |
| Mute nhưng SLO vẫn giảm | Mute tác động thông báo, không phải phép tính chất lượng |
| Correction làm khác dự kiến | Khoảng bị loại có làm thay đổi mẫu số không? |
| Synthetic pass ratio khác SLO | Retry, điều kiện vị trí và thời gian trạng thái |
| SLO production bị staging kéo xuống | Query và groups của monitor, không chỉ tag của SLO |
| Monitor đang OK nhưng SLO còn thấp | Thời gian xấu cũ vẫn nằm trong cửa sổ |
| Không tạo được loại SLO alert mong muốn | Kiểm tra loại monitor nguồn và khả năng hỗ trợ |

Trước khi sử dụng một monitor-based SLO để báo cáo, người sở hữu nên giải thích được một khoảng tốt, một khoảng ALERT và một khoảng thiếu dữ liệu từ nguồn đến kết quả. Khi mối liên hệ đó rõ ràng, SLO mới trở thành bằng chứng có thể kiểm tra về thời gian dịch vụ đạt điều kiện đã thống nhất.
