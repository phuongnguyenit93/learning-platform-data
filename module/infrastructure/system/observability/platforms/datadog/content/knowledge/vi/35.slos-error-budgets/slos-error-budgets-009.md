# Xử lý missing data, maintenance và status correction

Một đợt bảo trì đã được thông báo trước, monitor đang mute nhưng SLO vẫn giảm. Ở một dịch vụ khác, telemetry biến mất trong mười phút mà SLO vẫn cao. Hai tình huống này có thể đều phù hợp với cấu hình đang dùng.

Muốn diễn giải đúng, cần tách ba câu hỏi:

1. Dữ liệu quan sát có đầy đủ không?
2. Thông báo nào cần tạm ngưng trong bảo trì?
3. Khoảng nào được điều chỉnh trong phép tính SLO theo chính sách chất lượng?

**Missing data liên quan đến khả năng đo; downtime liên quan đến thông báo; status correction thay đổi cách tính SLO.** Chúng có thể xuất hiện cùng một thời gian nhưng không tự thay thế nhau.

Bài học hướng dẫn xử lý ba vấn đề trong Datadog, bao gồm khác biệt giữa metric-based, monitor-based và Time Slice SLO. Các ví dụ giúp kiểm tra tử số, mẫu số và phạm vi trước khi dùng kết quả để báo cáo hoặc ưu tiên công việc.

Sau bài học, bạn có thể:

- Phân biệt thiếu traffic với thiếu telemetry.
- Đọc quy tắc missing data theo từng loại SLO.
- Chuẩn bị maintenance có phạm vi rõ.
- Tính tác động của status correction.
- Chọn một SLO hoặc một tập SLO bằng tags mà hiểu phạm vi ảnh hưởng.
- Lưu bằng chứng và đối chiếu kết quả sau khi điều chỉnh.

Tên dịch vụ, tag, số liệu và mã thay đổi trong bài là ví dụ tự xây dựng. Bài không thực hiện thao tác trên tổ chức Datadog thật.

## 1. Tách quan sát, thông báo và phép tính chất lượng

### 1.1. Một khoảng thời gian có nhiều lớp ý nghĩa

Giả sử nhóm Checkout nâng cấp database từ 22:00 đến 22:30:

```text
Công việc:
  thay đổi database theo kế hoạch.

Dịch vụ:
  có thể chậm hoặc lỗi trong một phần cửa sổ.

Quan sát:
  metrics, logs và traces có thể vẫn đầy đủ,
  hoặc một nguồn thu thập bị gián đoạn.

Thông báo:
  một số monitor được mute theo phạm vi.

SLO:
  có hoặc không có correction tùy chính sách đã thống nhất.
```

Biết công việc được lên lịch chưa đủ để suy ra cách tính SLO. Biết không có thông báo cũng chưa đủ để kết luận không có tác động.

### 1.2. Bảng phân biệt

| Khái niệm | Câu hỏi chính | Bằng chứng cần xem |
| --- | --- | --- |
| Missing data | Có đủ quan sát để đánh giá không? | Nguồn telemetry, traffic tham chiếu, thời điểm dữ liệu cuối |
| Maintenance window | Công việc và tác động đã biết nằm ở đâu, khi nào? | Hồ sơ thay đổi, phạm vi, owner, thời gian thực tế |
| Monitor downtime hoặc mute | Thông báo nào tạm ngưng? | Selector monitor, group scope, lịch hiệu lực |
| SLO status correction | Khoảng nào được xử lý khác trong phép tính SLO? | SLO đích, lịch correction, category và lý do |
| Sự cố thực tế | Người dùng bị ảnh hưởng ra sao? | Lỗi, latency, kết quả nghiệp vụ và dữ liệu điều tra |

Một thao tác có thể hợp lệ ở một lớp nhưng chưa giải quyết lớp khác. Ví dụ, sửa kết nối Agent giúp khôi phục dữ liệu; nó không tự xóa các request lỗi mà người dùng đã trải qua.

### 1.3. Đừng coi kết quả cao là bằng chứng duy nhất

SLO cao có thể đến từ chất lượng tốt, mẫu số ít, dữ liệu không đầy đủ hoặc các correction đang áp dụng. Cần đọc cùng định nghĩa phép đo và các ngoại lệ.

Một báo cáo có ích nên trả lời:

```text
Chất lượng quan sát được là bao nhiêu?
Có khoảng nào chưa quan sát đủ?
Có khoảng nào được điều chỉnh theo chính sách?
Những điều đó ảnh hưởng kết luận thế nào?
```

## 2. Phân loại missing data trước khi chọn cách xử lý

### 2.1. Không có nhu cầu thật

Một endpoint xuất báo cáo có thể không nhận request cuối tuần. Không có sự kiện trong phạm vi không tự đồng nghĩa lỗi dịch vụ.

Với SLI theo request:

```text
G = 0
B = 0
N = G + B = 0
```

Phép chia `G/N` không xác định. Nếu muốn biết dịch vụ có thể phản hồi khi chưa có người dùng, cần tín hiệu khác như kiểm tra chủ động hoặc sức khỏe thành phần phù hợp.

### 2.2. Người dùng có hoạt động nhưng telemetry không đến

Ví dụ:

```text
Gateway cho thấy có request.
Ứng dụng có logs của request.
Metric dùng cho SLO lại ngừng có điểm mới.
```

Giả thuyết điều tra có thể là:

- Đường gửi telemetry gián đoạn.
- Cấu hình thu thập đổi.
- Metric hoặc tag bị thay tên.
- Bộ lọc chỉ chọn một phần dữ liệu.
- Dữ liệu đến chậm so với thời điểm đang xem.

Các giả thuyết cần được kiểm tra bằng bằng chứng. Không chọn correction ngay khi thấy một khoảng trống.

### 2.3. Dịch vụ ngừng hoạt động khiến mất cả dữ liệu

Nếu một tiến trình vừa phục vụ vừa gửi heartbeat bị dừng, thiếu heartbeat có thể là dấu hiệu của sự cố thật.

Ngược lại, một metric chỉ xuất hiện khi có lỗi có thể im lặng trong lúc hệ thống bình thường. “Không có điểm mới” có ý nghĩa khác nhau tùy nguồn.

Đặc tả nên ghi:

```text
Nguồn có phải báo liên tục không?
Nếu không có traffic, nguồn có gửi zero không?
Điểm đo nằm trước hay sau vị trí có thể hỏng?
Nguồn nào độc lập để xác nhận tình trạng thực tế?
```

### 2.4. Bảng chẩn đoán ban đầu

| Quan sát | Câu hỏi tiếp theo |
| --- | --- |
| Good và Bad đều biến mất | Có request thật không, đường thu thập còn hoạt động không? |
| Chỉ Bad biến mất | Không còn lỗi hay phân loại Bad đã bị hỏng? |
| Chỉ một region mất dữ liệu | Dịch vụ, tag hoặc integration của region có đổi không? |
| Monitor vẫn giữ ALERT rất lâu | Dữ liệu mới còn đến hay đang giữ trạng thái cũ? |
| SLO tăng lên 100% sau khoảng trống | Những sự kiện nào đang được tính và bị bỏ qua? |

Bảng này giúp điều tra dữ liệu; nó không tự quyết định khoảng trống là Good hay Bad.

## 3. Missing data được tính khác nhau theo loại SLO

### 3.1. So sánh ngắn

Datadog xử lý missing data theo loại: metric-based bỏ qua phần thiếu, monitor-based theo monitor nguồn, Time Slice tính thiếu dữ liệu là uptime. [Datadog SLO Type Comparison](https://docs.datadoghq.com/service_level_objectives/guide/slo_types_comparison/).

| Loại | Điều phải kiểm tra trước khi diễn giải |
| --- | --- |
| Metric-based | Số Good/Bad có phản ánh đủ sự kiện không? |
| Monitor-based | Monitor làm gì khi query không có dữ liệu? |
| Time Slice | Có lát được tính uptime chỉ vì thiếu dữ liệu không? |

Các quy tắc tính là hành vi của công cụ. Chúng chưa chứng minh trải nghiệm thực tế của người dùng trong khoảng không có quan sát.

### 3.2. Metric-based: kết quả chỉ phản ánh tập sự kiện đã ghi nhận

Ví dụ:

```text
Metric SLO ghi nhận:
  9.900 Good
  100 Bad
  Tổng 10.000
  Tỷ lệ = 99%.

Nguồn tham chiếu cho thấy:
  có thêm hoạt động chưa được ghi nhận đầy đủ.
```

Bạn có thể nói tỷ lệ trên 10.000 sự kiện đã ghi nhận là 99%. Chưa đủ cơ sở để khẳng định đó là tỷ lệ toàn bộ hoạt động thực tế nếu phần còn thiếu chưa được hiểu.

Không tự chèn sự kiện Good để bù khoảng trống. Cần sửa nguồn đo và ghi rõ giới hạn của giai đoạn chưa đủ dữ liệu.

### 3.3. Monitor-based: đọc On Missing Data

Với metric monitor, lựa chọn missing data được ánh xạ sang SLO như sau. [Migrating to On Missing Data Configuration](https://docs.datadoghq.com/monitors/guide/on_missing_data/).

| Cấu hình | Cách tính trong SLO |
| --- | --- |
| Show OK | Uptime |
| Show NO DATA | Uptime |
| Show NO DATA and notify | Downtime |
| Show last known status | Theo trạng thái cũ |
| Evaluate as zero | Theo kết quả so zero với threshold |

Ví dụ:

```text
Số lỗi > 10:
  zero không vượt ngưỡng đó.

Số heartbeat < 1:
  zero đạt điều kiện lỗi đó.
```

Vì vậy, “evaluate as zero” không có ý nghĩa tốt hoặc xấu cố định. Cần xem điều mà monitor đang đo.

Các monitor API cũ có thể còn dùng `notify_no_data`; không mặc định chúng đã được chuyển sang `on_missing_data`. [Migrating to On Missing Data Configuration](https://docs.datadoghq.com/monitors/guide/on_missing_data/).

### 3.4. Time Slice: uptime trong phép tính chưa chắc là đã quan sát tốt

Time Slice SLO hiện tính missing data là uptime, đồng thời biểu diễn khoảng thiếu bằng màu xám trên timeline. [Datadog Time Slice SLOs](https://docs.datadoghq.com/service_level_objectives/time_slice/).

Giả sử một dịch vụ ít traffic không có giá trị metric trong nhiều lát. Trước khi báo cáo uptime cao, cần biết:

- Nguồn metric có được kỳ vọng xuất hiện liên tục không?
- Điều kiện chất lượng có thể được đánh giá khi không có request không?
- Có kiểm tra sẵn sàng độc lập không?
- Phạm vi người dùng nào chưa được phép đo bao phủ?

Một lựa chọn đo theo thời gian cần có ý nghĩa rõ trong cả thời gian có traffic và thời gian không có traffic.

### 3.5. Service Check và Synthetic có chi tiết riêng

Service check monitor bỏ qua dữ liệu thiếu được tính tốt; cấu hình cảnh báo khi thiếu được tính xấu. Khi pause Synthetic test, monitor-based SLO loại khoảng thiếu do pause khỏi phép tính. [Datadog Monitor-based SLOs](https://docs.datadoghq.com/service_level_objectives/monitor/).

Nếu nhóm pause test trong bảo trì, hãy ghi thời gian pause và ai bật lại. Đừng để một thay đổi thực thi test trở thành ngoại lệ không ai biết trong báo cáo chất lượng.

## 4. Maintenance cần được mô tả trước khi điều chỉnh chỉ số

### 4.1. Một hồ sơ bảo trì đủ ngữ cảnh

Ví dụ:

```text
Change: CHG-DEMO-073
Work: nâng cấp database Checkout
Service: checkout-api
Environment: prod
Region: ap-southeast-1
Planned window: 22:00–22:30 Asia/Ho_Chi_Minh
Expected symptom: tăng latency và lỗi kết nối trong giai đoạn chuyển đổi
Owner: nhóm Checkout
Validation: traffic trở lại, giao dịch kiểm thử thành công,
            không còn lỗi kết nối mới trong phạm vi kiểm tra
SLO treatment: ghi riêng theo chính sách đã thống nhất
```

Không dùng một cụm “maintenance” để tự mở rộng thời gian hoặc phạm vi điều chỉnh. Công việc có kế hoạch vẫn có thể gây tác động ngoài dự kiến cần xử lý.

### 4.2. Mute chỉ tạm ngưng thông báo

Downtime mute thông báo nhưng vẫn cho monitor chuyển trạng thái. [Datadog Downtimes](https://docs.datadoghq.com/monitors/downtimes/). Mute monitor không làm thay đổi phép tính monitor-based SLO. [Datadog Monitor-based SLOs](https://docs.datadoghq.com/service_level_objectives/monitor/).

Ví dụ:

```text
22:00: downtime bắt đầu.
22:05: monitor chuyển ALERT.
22:20: monitor về OK.
22:30: downtime kết thúc.
```

Nếu không có correction hay ngoại lệ khác, thời gian ALERT vẫn là dữ liệu cần xét trong SLO. Nhóm đã biết trước lỗi không làm lỗi trở thành kết quả tốt.

### 4.3. Phạm vi mute và phạm vi correction cần đối chiếu riêng

Downtime chọn monitor rồi có thể lọc group scope. [Datadog Downtimes](https://docs.datadoghq.com/monitors/downtimes/).

Ví dụ nhóm chỉ mute:

```text
checkout-api / ap-southeast-1
```

Trong khi SLO được chọn cho correction có thể bao phủ:

```text
checkout-api / mọi region production
```

Không mặc định chọn cùng tên service là hai phạm vi đã bằng nhau. Trước khi áp dụng correction, cần hiểu nó tác động SLO nào và SLO đó đang đo quần thể nào.

Nếu SLO toàn cục bao gồm cả region đang phục vụ bình thường, điều chỉnh toàn bộ cửa sổ có thể tác động đến dữ liệu ngoài phần bảo trì.

### 4.4. Công việc hoàn tất khác với dữ liệu đã trở lại

Sau bảo trì, kiểm tra riêng:

```text
Dịch vụ:
  đã hoạt động đúng chưa?

Telemetry:
  đã có dữ liệu mới và đủ phạm vi chưa?

Thông báo:
  downtime nào còn tác động?

SLO:
  correction đã kết thúc đúng khoảng chưa?
```

Một dashboard xanh trong lúc telemetry chưa khôi phục đầy đủ chưa đủ làm bằng chứng hoàn tất.

## 5. Status correction thay đổi phép tính, không tái tạo dữ liệu

### 5.1. Mục đích và giới hạn

SLO status correction cho phép xử lý riêng những khoảng như bảo trì có kế hoạch hoặc ngoài giờ thuộc chính sách. Nó tác động SLO status và error budget. [Datadog SLO Corrections API](https://docs.datadoghq.com/api/latest/service-level-objective-corrections/).

Correction không tạo lại request bị mất, không sửa logs và không khắc phục dependency hỏng. Một correction cho khoảng thiếu telemetry là quyết định về cách báo cáo, vẫn cần công việc sửa khả năng quan sát.

### 5.2. Ba loại SLO có ba cách tính cần nhớ

| Loại SLO | Tác động của correction |
| --- | --- |
| Metric-based | Bỏ cả Good và Bad trong khoảng correction |
| Monitor-based | Bỏ khoảng thời gian correction khỏi phép tính |
| Time Slice | Coi khoảng correction là uptime |

Đây là khác biệt chính thức giữa các loại. [Datadog SLO Type Comparison](https://docs.datadoghq.com/service_level_objectives/guide/slo_types_comparison/).

Không mô tả chung rằng “correction đổi mọi thứ thành thành công”. Cách diễn giải đó sai đối với việc bỏ dữ liệu khỏi tử số và mẫu số.

### 5.3. Tách bốn quyết định trong một hồ sơ

```text
1. Nguyên nhân:
   bảo trì, ngoài giờ, triển khai hoặc tình huống khác.

2. Phạm vi:
   SLO nào được tác động?

3. Thời gian:
   khoảng chính xác và múi giờ.

4. Cách sử dụng:
   vì sao khoảng đó được xử lý riêng
   và người đọc báo cáo cần biết điều gì?
```

Một category đúng chưa đủ nếu thời gian hoặc SLO đích sai.

## 6. Tính correction cho metric-based SLO

### 6.1. Bỏ cả sự kiện tốt và xấu

Giả sử cửa sổ quan sát có:

```text
Good toàn cửa sổ: 9.800
Bad toàn cửa sổ:    200
Tổng:            10.000
SLI ban đầu:     98%
```

Trong khoảng correction:

```text
Good: 1.850
Bad:    150
Tổng: 2.000
```

Sau khi bỏ khoảng đó:

```text
Good còn được tính:
  9.800 - 1.850 = 7.950

Bad còn được tính:
  200 - 150 = 50

Tổng còn được tính:
  10.000 - 2.000 = 8.000

SLI sau correction:
  7.950 / 8.000 × 100 = 99,375%
```

Không lấy `9.800 + 150` rồi chia cho 10.000. Correction trong ví dụ không biến 150 Bad thành Good.

### 6.2. Budget tuyệt đối cũng cần được tính lại

Với target minh họa 99%:

```text
Trước correction:
  N = 10.000
  budget = 10.000 × 1% = 100 Bad
  thực tế 200 Bad
  đã dùng 200% budget.

Sau correction:
  N = 8.000
  budget = 8.000 × 1% = 80 Bad
  còn 50 Bad
  đã dùng 62,5% budget.
```

Tỷ lệ và budget thay đổi vì tập sự kiện được tính thay đổi. Đừng giữ nguyên budget 100 sự kiện trong khi đã giảm mẫu số còn 8.000.

### 6.3. Loại một khoảng tốt có thể làm tỷ lệ giảm

Ví dụ độc lập:

```text
Ban đầu:
  Good = 990
  Bad = 10
  N = 1.000
  SLI = 99%.

Correction chỉ chứa 400 Good, không có Bad.

Sau correction:
  Good = 590
  Bad = 10
  N = 600
  SLI ≈ 98,3333%.
```

Kết quả sau correction thấp hơn vì cùng mười Bad nằm trong mẫu số nhỏ hơn.

Điều này cho thấy correction không phải nút bảo đảm làm SLO tăng. Hãy chọn khoảng theo chính sách và bằng chứng, không kéo rộng cửa sổ cho đến khi có kết quả mong muốn.

### 6.4. Nếu bỏ hết dữ liệu trong cửa sổ

Nếu correction bao phủ toàn bộ sự kiện đang được tính, mẫu số có thể không còn sự kiện. Khi ấy, đừng tự gán 100% hoặc báo rằng không có tác động.

Ghi rõ:

```text
Không còn sự kiện đủ điều kiện trong tập tính sau điều chỉnh.
Cần xem trạng thái và cách hiển thị thực tế của công cụ.
Giới hạn này phải đi cùng kết luận báo cáo.
```

## 7. Tính correction cho monitor-based và Time Slice SLO

### 7.1. Monitor-based loại thời gian khỏi mẫu số

Xét 60 phút đã được phân loại đầy đủ:

```text
50 phút tốt.
10 phút xấu.
SLI ban đầu = 50/60 × 100 ≈ 83,3333%.
```

Correction dài 20 phút, chứa 12 phút tốt và 8 phút xấu:

```text
Tổng còn được tính:
  60 - 20 = 40 phút.

Tốt còn được tính:
  50 - 12 = 38 phút.

Xấu còn được tính:
  10 - 8 = 2 phút.

SLI sau correction:
  38/40 × 100 = 95%.
```

Với target 99% của bài tính:

```text
Budget ban đầu:
  60 × 1% = 0,6 phút.

Budget sau correction:
  40 × 1% = 0,4 phút.
```

Các khoảng ngắn ở đây dùng để tính tay, không phải khai báo target một giờ trong Datadog.

### 7.2. Time Slice tính khoảng correction thành uptime

Với Time Slice, correction được tính là uptime và tổng thời gian giữ nguyên. [Datadog Time Slice SLOs](https://docs.datadoghq.com/service_level_objectives/time_slice/).

Dùng một ví dụ có cùng phân bố thời gian, giả định các mốc thẳng với ranh giới lát:

```text
Ban đầu:
  50 phút tốt, 10 phút xấu trên 60 phút.

Correction 20 phút:
  12 phút vốn tốt vẫn tốt.
  8 phút vốn xấu được tính uptime.

Sau correction:
  Tốt = 50 + 8 = 58 phút.
  Xấu = 10 - 8 = 2 phút.
  Tổng = 60 phút.

SLI = 58/60 × 100 ≈ 96,6667%.
```

Kết quả khác 95% của monitor-based vì mẫu số được xử lý khác nhau. Không dùng hai con số này để kết luận loại nào “chính xác hơn” khi chưa xác định mô hình chất lượng cần đo.

### 7.3. Kiểm tra ranh giới và phần chồng lấn

Khi tính tay, dùng một timeline duy nhất. Nếu hai correction chồng nhau, đừng trừ phần giao hai lần trong bảng đối chiếu.

Ví dụ:

```text
Khoảng A: [22:00, 22:20)
Khoảng B: [22:10, 22:30)

Hợp thời gian:
  [22:00, 22:30) = 30 phút,
  không phải 40 phút.
```

Đây là cách chuẩn bị bảng kiểm tra thời gian. Khi có nhiều correction, hãy xem các đối tượng đang áp dụng và đối chiếu kết quả công cụ thay vì cộng cơ học duration của từng đối tượng.

### 7.4. Thời gian lịch và thời gian được tính có thể khác

Một SLO mang nhãn 30 ngày có thể có ít hơn 30 ngày trong mẫu số của mô hình loại thời gian, nếu các correction hoặc quy tắc loại trừ áp dụng.

Ngược lại, Time Slice giữ tổng thời gian và coi correction là uptime. Báo cáo cần nêu loại SLO để người đọc hiểu đơn vị budget và mẫu số.

## 8. Chọn phạm vi correction theo SLO

### 8.1. Chọn một SLO hoặc tập SLO bằng tags

Datadog có lựa chọn một SLO theo tên hoặc tập SLO theo tag query. Correction theo tags được xét khi tính SLO, nên SLO mới hoặc thay tags để khớp cũng có thể chịu tác động. [Datadog SLO Status Corrections](https://docs.datadoghq.com/service_level_objectives/#tag-based-corrections).

Ví dụ lựa chọn:

```text
Một SLO:
  Checkout gateway success — prod.

Theo tags:
  env:prod service:checkout-api
```

Trước khi chọn tags, liệt kê SLO dự kiến và các SLO phải không bị ảnh hưởng.

| SLO minh họa | Kỳ vọng |
| --- | --- |
| Checkout success / prod | Xem xét theo hồ sơ |
| Checkout latency / prod | Xem xét riêng xem cùng chính sách không |
| Checkout success / staging | Không thuộc phạm vi production |
| Payment success / prod | Không thuộc công việc Checkout |
| Checkout toàn cầu | Phải xem có rộng hơn region bảo trì không |

Tag giống nhau không chứng minh mọi SLO cùng có lý do điều chỉnh. Một SLO latency và một SLO dữ liệu đúng có thể cần cách diễn giải khác nhau trong cùng đợt thay đổi.

### 8.2. Tag query chọn đối tượng SLO, không phải request

Một query như:

```text
env:prod service:checkout-api
```

chọn theo tags gắn lên đối tượng SLO. Nó không phải câu lọc trực tiếp logs, traces hoặc request.

Đừng sao chép group scope của downtime rồi mặc định correction đang lọc đúng cùng nhóm sự kiện. Cần xem mỗi SLO được chọn vốn có query và phạm vi nào.

### 8.3. Thay tags có thể ảnh hưởng cách tính khi xem lại

Vì scope theo tags được đánh giá khi tính SLO, một thay đổi tags sau khi tạo correction có thể làm tập SLO chịu tác động khác trước.

Trong quản lý vận hành:

```text
Khi đổi tags của SLO:
  xem những correction theo tags đang liên quan.

Khi tạo SLO mới:
  xem nó có khớp correction lặp hoặc correction lịch sử không.

Khi so sánh báo cáo:
  ghi phạm vi và correction tại thời điểm đối chiếu.
```

Không nên dùng tags quản lý quá chung như một cách chọn nhanh khi việc điều chỉnh thực sự chỉ dành cho một đối tượng.

### 8.4. Không mặc định có thể đổi mọi thuộc tính sau khi tạo

Datadog không cho đổi scope hoặc chuyển một correction giữa one-time và recurring sau khi tạo. [Datadog SLO Status Corrections](https://docs.datadoghq.com/service_level_objectives/#access-in-the-ui).

Do đó, hãy xác định đúng loại và phạm vi trước khi lưu. Nếu thiết kế ban đầu sai, giữ hồ sơ thay đổi và dùng thao tác quản lý thích hợp cho đối tượng đó, thay vì tạo nhiều correction chồng lấn để bù một cách khó kiểm tra.

## 9. Lập lịch và tạo correction theo hồ sơ đã chuẩn bị

### 9.1. Chuẩn bị dữ liệu đầu vào

```text
Correction intent:
  xử lý riêng cửa sổ nâng cấp Checkout DB theo chính sách đã thống nhất.

Target:
  SLO ID hoặc tập SLO theo tags đã xem trước.

Window:
  22:00–22:30 Asia/Ho_Chi_Minh.

Category:
  Scheduled Maintenance.

Description:
  CHG-DEMO-073, owner, lý do và đường dẫn bằng chứng.

Verification:
  so sánh tử số/mẫu số hoặc thời gian trước và sau.
```

Đây là hồ sơ cho người thực hiện, không phải schema API.

### 9.2. Các loại lý do và lịch

API correction có các category `Scheduled Maintenance`, `Outside Business Hours`, `Deployment`, `Other`. Lịch lặp dùng `start`, `duration` và `rrule`; các quy tắc được hỗ trợ gồm FREQ, INTERVAL, COUNT, UNTIL, BYDAY. [Create an SLO correction](https://docs.datadoghq.com/api/latest/service-level-objective-corrections/create-an-slo-correction/).

Một cửa sổ ngoài giờ làm việc chỉ phù hợp nếu phạm vi chất lượng đã thống nhất thật sự loại thời gian đó. Dịch vụ vẫn phục vụ khách hàng ban đêm cần được diễn giải theo nghĩa vụ và nhu cầu thực tế.

Với lịch lặp, kiểm tra từng lần xuất hiện, múi giờ và ngày xem lại. Không để một ngoại lệ thử nghiệm thành lịch vô thời hạn mà không ai còn sở hữu.

### 9.3. Tạo qua giao diện

Mở **SLOs → Corrections → New Correction**, hoặc **Correct status** trong phần chi tiết SLO. Chọn scope, category, lịch và notes rồi Apply. [Datadog SLO Status Corrections](https://docs.datadoghq.com/service_level_objectives/#access-in-the-ui).

Khi thực hành trong môi trường được phép:

1. Đối chiếu các SLO được chọn với hồ sơ.
2. Kiểm tra mốc bắt đầu, kết thúc và múi giờ.
3. Với lịch lặp, xem các lần xuất hiện dự kiến.
4. Ghi mô tả đủ để tìm owner và lý do.
5. Xem lại tổng thể trước khi áp dụng.
6. Lưu ID correction để kiểm tra đúng đối tượng sau đó.

Phần thực hành có thể dừng ở việc chuẩn bị hồ sơ nếu chưa có nguồn dữ liệu hoặc môi trường phù hợp.

### 9.4. Correction được gợi ý từ downtime vẫn cần được xem lại

Khi tạo downtime mới theo monitor tags và có SLO cùng tags, editor có thể gợi ý **Preview SLO Correction**. Người thực hiện vẫn phải xem phạm vi và áp dụng; đây không phải mọi downtime đều tự loại khỏi SLO. [Datadog Downtimes](https://docs.datadoghq.com/monitors/downtimes/).

Nếu downtime chỉ mute một group còn SLO bao phủ nhiều group, cần đặc biệt kiểm tra phạm vi. Hai thao tác có thể chia sẻ lịch nhưng không cùng đối tượng dữ liệu.

### 9.5. Payload API một lần để đọc cấu trúc

Ví dụ dưới đây dùng SLO ID thay thế. Timestamp tương ứng 22:00–22:30 giờ Việt Nam ngày 17/01/2027:

```json
{
  "data": {
    "type": "correction",
    "attributes": {
      "category": "Scheduled Maintenance",
      "description": "CHG-DEMO-073: Checkout DB maintenance; owner Checkout.",
      "slo_id": "<SLO_ID>",
      "start": 1800198000,
      "end": 1800199800,
      "timezone": "Asia/Ho_Chi_Minh"
    }
  }
}
```

API dùng epoch **seconds** cho start/end, và cần đúng một trong `slo_id` hoặc `slo_query`. Tạo correction yêu cầu quyền `slos_corrections`. [Create an SLO correction](https://docs.datadoghq.com/api/latest/service-level-objective-corrections/create-an-slo-correction/).

Nếu chọn tags, phần nhận diện thay bằng ví dụ:

```json
{
  "slo_query": "env:prod service:checkout-api"
}
```

Không giữ đồng thời cả hai cách chọn trong cùng yêu cầu. `timezone` phục vụ hiển thị thời gian; epoch vẫn là thời điểm tuyệt đối. Đừng nhầm seconds với milliseconds.

Bài chỉ trình bày payload để học cách đọc, không gửi yêu cầu API thật.

## 10. Đối chiếu kết quả sau correction

### 10.1. Dùng cùng cửa sổ trước và sau

Một bảng kiểm tra nên có:

| Đại lượng | Trước | Sau |
| --- | --- | --- |
| SLO ID và loại | Ghi lại | Phải đúng đối tượng dự kiến |
| Khoảng quan sát | Cùng mốc | Cùng mốc |
| Good/Bad hoặc thời gian | Ghi số đếm | Đối chiếu phần bị tác động |
| Tổng được tính | Ghi mẫu số | Kiểm tra theo loại SLO |
| Target | Ghi mức | Xác nhận chưa đổi trong phép so sánh |
| Correction | Chưa có hoặc danh sách cũ | Danh sách thực sự áp dụng |

Nếu cửa sổ trượt thay đổi giữa hai ảnh chụp, các sự kiện ra/vào cửa sổ cũng có thể làm kết quả khác. Cố định một khoảng đối chiếu khi công cụ cho phép và ghi rõ thời điểm xem.

### 10.2. Toggle hiển thị không phải thao tác bỏ correction

Toggle correction trong phần chi tiết SLO chỉ điều khiển biểu đồ/dữ liệu Performance; overall status và error budget vẫn xét corrections. [Datadog Service Level Objectives](https://docs.datadoghq.com/service_level_objectives/#visualizing-status-corrections).

Vì vậy, việc tắt hiển thị để xem tác động thô không có nghĩa correction đã bị xóa hoặc các cảnh báo đã chuyển sang cách tính không điều chỉnh.

Khi gửi ảnh cho người khác, ghi trạng thái hiển thị và danh sách correction liên quan.

### 10.3. Giữ cả tác động thật và cách tính theo chính sách

Mẫu báo cáo:

```text
Sự kiện thực tế:
  Checkout có lỗi trong giai đoạn chuyển đổi database.

Dữ liệu:
  ghi thời gian và mức bao phủ đã xác minh.

Thông báo:
  downtime nào được dùng, scope và thời gian.

Điều chỉnh SLO:
  correction ID, SLO đích, category và cửa sổ.

Kết quả:
  chỉ số sau điều chỉnh cùng phần dữ liệu bị tác động.

Giới hạn:
  khoảng nào còn thiếu bằng chứng hoặc chưa được phục hồi đo lường.
```

Báo cáo như vậy giúp người đọc hiểu chất lượng đã xảy ra và quy tắc tính được áp dụng.

### 10.4. Lưu vết thay đổi

Datadog có audit events khi tạo, sửa hoặc xóa SLO/correction, xem qua Event Explorer hoặc Audit History. [Datadog Service Level Objectives](https://docs.datadoghq.com/service_level_objectives/#slo-and-slo-status-correction-audit-events).

Bên cạnh dấu vết hệ thống, hồ sơ vận hành nên liên kết tới change, incident hoặc công việc sửa telemetry. Một description chỉ ghi “fix SLO” không đủ giải thích lý do điều chỉnh.

API có thao tác đọc, cập nhật và xóa correction để quản lý vòng đời đối tượng. [Datadog SLO Corrections API](https://docs.datadoghq.com/api/latest/service-level-objective-corrections/). Khi sửa sai, xác định đúng ID và xem lại kết quả thay vì tạo một correction mới rộng hơn để bù.

## 11. Điều tra các kết quả bất ngờ

### 11.1. Mute rồi mà SLO vẫn giảm

Đối chiếu:

```text
SLO có phải monitor-based không?
Monitor có còn ALERT không?
Có correction nào thực sự áp dụng không?
Correction có đúng SLO và đúng thời gian không?
```

Nếu chỉ có downtime, SLO vẫn có thể phản ánh thời gian lỗi. Đây là sự khác biệt về mục đích, không tự là lỗi cấu hình.

### 11.2. Không có dữ liệu nhưng SLO vẫn đạt

Kiểm tra:

- Loại SLO.
- Lựa chọn missing data của monitor nếu có.
- Traffic thực tế và nguồn tham chiếu.
- Phạm vi query sau các thay đổi tags.
- Những khoảng đã bị loại hoặc được tính uptime.

Kết luận cần nói rõ mức độ chắc chắn. “Chưa có dữ liệu đủ để xác nhận chất lượng” hữu ích hơn việc chỉ gửi một phần trăm cao.

### 11.3. Correction làm SLO thấp hơn

Xem khoảng correction có chứa nhiều sự kiện hoặc thời gian tốt hay không. Với metric-based và monitor-based, mẫu số bị giảm có thể khiến phần xấu còn lại chiếm tỷ trọng lớn hơn.

Đối chiếu bằng số đếm hoặc bảng thời gian như các ví dụ trước. Không sửa thêm thời gian chỉ để đảo chiều kết quả.

### 11.4. Một SLO không dự kiến cũng bị điều chỉnh

Kiểm tra correction theo tags:

```text
SLO có tags nào tại thời điểm tính?
Query correction chọn những key/value nào?
Có SLO mới hoặc thay tags sau khi tạo không?
SLO có bao phủ phạm vi rộng hơn công việc không?
```

Nếu cần sửa, ghi rõ nguyên nhân và phạm vi đúng. Tránh đổi tags quản lý tùy tiện để né một correction mà không xem các cấu hình khác cũng đang dùng tags đó.

### 11.5. Hai người thấy số khác nhau

Đối chiếu theo thứ tự:

1. Có cùng SLO ID và loại SLO không?
2. Có cùng cửa sổ và thời điểm kết thúc không?
3. Có cùng group hoặc phạm vi hiển thị không?
4. Có cùng cách hiển thị corrections trong Performance không?
5. Danh sách correction và dữ liệu mới có thay đổi giữa hai lần xem không?

Các câu hỏi này giúp tách khác biệt cách nhìn khỏi sai sót phép tính.

## 12. Bài thực hành từ dữ liệu thiếu đến quyết định báo cáo

### 12.1. Tình huống

Giả sử Checkout có một đợt nâng cấp theo kế hoạch:

```text
22:00–22:30: cửa sổ bảo trì.
22:05–22:20: lỗi kết nối đã được quan sát.
22:10–22:15: một nguồn metric bị gián đoạn.
Downtime chỉ mute monitor Checkout tại một region.
Có SLO success toàn cục và SLO latency của region.
```

Nhiệm vụ đầu tiên không phải tạo correction. Hãy ghi những thông tin còn thiếu:

- Sự kiện nào đã được quan sát đủ?
- Có nguồn khác xác nhận khoảng 22:10–22:15 không?
- Chính sách chất lượng cho phép xử lý riêng khoảng nào?
- SLO toàn cục có phù hợp để điều chỉnh theo bảo trì một region không?
- Ai xác nhận phạm vi và thời gian thực tế?

### 12.2. Lập ba dòng quyết định

```text
Quan sát:
  sửa nguồn metric và ghi mức bao phủ chưa đầy đủ.

Thông báo:
  xác nhận downtime đúng monitor/group,
  giữ tín hiệu ngoài phạm vi bảo trì.

SLO:
  chỉ áp dụng correction cho SLO và cửa sổ đã có lý do;
  ghi cách tính theo loại SLO.
```

Ba dòng có thể có owner khác nhau. Người tạo downtime không tự quyết định mọi ngoại lệ trong báo cáo chất lượng.

### 12.3. Thực hành tính số

Dùng dữ liệu metric-based ở phần 6:

```text
Toàn cửa sổ: 9.800 Good, 200 Bad.
Khoảng correction: 1.850 Good, 150 Bad.
```

Tính lại:

- Good và Bad còn được tính.
- Mẫu số còn lại.
- SLI trước/sau.
- Budget trước/sau ở target 99%.

Sau đó dùng ví dụ 60 phút ở phần 7 để giải thích vì sao monitor-based và Time Slice có kết quả khác nhau.

### 12.4. Thực hành kiểm tra scope

Lập bảng gồm:

```text
SLO theo tên hoặc ID.
Tags của SLO.
Phạm vi dữ liệu mà SLO vốn đo.
Correction dự kiến áp dụng.
Lý do SLO đó cần hoặc không cần điều chỉnh.
```

Thêm một SLO mới giả định có cùng tags. Giải thích tại sao correction theo tags cần được xem như một quy tắc phạm vi đang được quản lý, không chỉ một danh sách cố định tại ngày tạo.

### 12.5. Bằng chứng hoàn tất

Một kết quả thực hành đủ rõ có:

- Chẩn đoán khoảng dữ liệu thiếu và giới hạn quan sát.
- Hồ sơ bảo trì với thời gian, múi giờ và owner.
- Phạm vi downtime độc lập với phạm vi correction.
- Phép tính đúng cho loại SLO được chọn.
- SLO đích, correction ID giả định và lý do.
- Cách đối chiếu trước/sau, cùng lưu vết thay đổi.

## 13. Các nhầm lẫn thường gặp

| Nhầm lẫn | Cách diễn giải đúng |
| --- | --- |
| Không có metric nghĩa là dịch vụ không lỗi | Cần kiểm tra traffic và đường thu thập |
| NO DATA luôn tính xấu | Phụ thuộc loại SLO và monitor nguồn |
| Mute tự loại bảo trì khỏi SLO | Mute tác động thông báo; correction là quyết định riêng |
| Correction tạo lại dữ liệu bị mất | Nó thay cách tính, không tái tạo telemetry |
| Correction metric-based đổi Bad thành Good | Nó bỏ cả Good và Bad trong khoảng |
| Correction monitor-based giữ nguyên mẫu số | Khoảng thời gian đó bị loại khỏi phép tính |
| Time Slice xử lý correction giống monitor-based | Time Slice tính khoảng đó là uptime |
| Correction chắc chắn làm phần trăm tăng | Loại khoảng tốt có thể làm tỷ lệ còn lại giảm |
| Tags của downtime và SLO bảo đảm cùng phạm vi | Phải đối chiếu đối tượng và dữ liệu của từng cấu hình |
| Tắt toggle là bỏ correction khỏi overall | Toggle Performance không xóa tác động overall/budget |
| Một lịch lặp tạo xong không cần xem lại | Owner, phạm vi và lý do cần còn phù hợp |
| SLO sau điều chỉnh xanh nghĩa là không có tác động | Báo cáo cần giữ tác động thật cùng quy tắc tính |

Một quy trình rõ ràng luôn giữ được ba thông tin: **đã quan sát gì, đã tạm ngưng thông báo gì và đã điều chỉnh phép tính gì**. Khi ba lớp đó có bằng chứng và phạm vi riêng, SLO vẫn hỗ trợ quyết định vận hành ngay cả trong bảo trì hoặc khi telemetry gặp gián đoạn.
