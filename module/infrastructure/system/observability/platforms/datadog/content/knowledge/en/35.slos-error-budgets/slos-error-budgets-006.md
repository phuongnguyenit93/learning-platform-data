# Mục tiêu, cửa sổ thời gian và tác động của lưu lượng thấp

Một API nội bộ chỉ nhận 20 yêu cầu trong một ngày. Có 19 yêu cầu thành công và một yêu cầu thất bại, nên tỷ lệ thành công là 95%. Một API khác nhận một triệu yêu cầu với cùng một lỗi thì đạt 99,9999%.

Cùng số lỗi tuyệt đối nhưng tỷ lệ rất khác. Muốn chọn SLO và diễn giải kết quả đúng, cần xem đồng thời **mục tiêu, cửa sổ thời gian, số sự kiện được tính và tác động của từng sự kiện xấu**.

Trong Datadog, một con số phần trăm trên trang SLO chỉ có ý nghĩa khi người đọc biết phép đo và phạm vi phía sau. Bài học này hướng dẫn chọn target và cửa sổ, giải thích biến động khi lưu lượng thấp, rồi nối kết quả với dữ liệu điều tra và quyết định vận hành.

Sau bài học, bạn có thể:

- Phân biệt target SLO, cửa sổ SLO và cửa sổ cảnh báo.
- Tính tác động của một lỗi khi mẫu số nhỏ.
- So sánh cùng một tập lỗi qua các cửa sổ khác nhau.
- Phân biệt không có request với không có telemetry.
- Chọn cách bổ sung tín hiệu mà không làm sai ý nghĩa SLI.
- Ghi một đặc tả đủ rõ để cấu hình và xem lại SLO trong Datadog.

Mọi dịch vụ, số liệu, ngưỡng và lịch trong bài là ví dụ tự xây dựng. Chúng không phải target mặc định cho mọi hệ thống.

## 1. Đặt mục tiêu trên một phép đo đã rõ

### 1.1. Target và cửa sổ phải đi cùng nhau

SLO đặt một tỷ lệ mục tiêu cho SLI trong một khoảng thời gian. Datadog hỗ trợ các cửa sổ target trượt 7, 30 và 90 ngày. [Datadog Service Level Objectives](https://docs.datadoghq.com/service_level_objectives/).

Ví dụ:

> Trong 30 ngày gần nhất, ít nhất 99,9% yêu cầu hợp lệ của API xuất báo cáo tại production phải hoàn tất thành công.

Để thực hiện câu trên, còn cần biết:

```text
Dịch vụ: report-export-api
Môi trường: prod
Sự kiện: một yêu cầu xuất báo cáo hợp lệ
Điểm đo: kết quả cuối của yêu cầu
Good: hoàn tất đúng kết quả theo định nghĩa dịch vụ
Bad: các yêu cầu còn lại trong tập được tính
Target: 99,9%
Cửa sổ: 30 ngày gần nhất
```

Nếu xuất báo cáo là tác vụ bất đồng bộ, cần xác định “hoàn tất” ở lúc API nhận công việc hay lúc báo cáo thật sự sẵn sàng. Hai điểm đó bảo vệ hai kết quả khác nhau.

### 1.2. Mục tiêu cần phản ánh tác động người dùng

Việc chọn SLO cần có sự thống nhất của bên hiểu nhu cầu sản phẩm và bên chịu trách nhiệm vận hành. SLO cũng cần được dùng để quyết định ưu tiên và được xem lại theo một quy trình rõ ràng. [Google SRE Workbook: Implementing SLOs](https://sre.google/workbook/implementing-slos/).

Với API ít người dùng, một lỗi có thể là:

- Một báo cáo thử có thể chạy lại dễ dàng.
- Một tác vụ đối soát cần hoàn tất trước một thời hạn quan trọng.
- Một hành động không thể lặp lại mà không có cơ chế bảo vệ.
- Một yêu cầu bị chậm nhưng vẫn hoàn tất trong hạn.

Số lượng thấp không quyết định mức quan trọng thấp. Cần biết hậu quả trước khi quyết định có thể chấp nhận bao nhiêu sự kiện xấu.

### 1.3. Target không chỉ là lựa chọn số chữ số 9

So sánh hai mục tiêu trên cùng 1.000 sự kiện:

```text
Target 99%:
  phần xấu cho phép = 1%;
  tương đương 10 sự kiện trên tập 1.000.

Target 99,9%:
  phần xấu cho phép = 0,1%;
  tương đương 1 sự kiện trên tập 1.000.
```

Khi nâng target, nhóm đang giảm phần dung sai và tăng yêu cầu đối với thiết kế, khả năng phục hồi và quy trình thay đổi.

Không chọn target chỉ vì nhìn đẹp trên dashboard. Hãy diễn giải nó thành số sự kiện xấu trong lượng traffic thường gặp, rồi kiểm tra xem điều đó phù hợp với trải nghiệm người dùng và khả năng vận hành hay không.

## 2. Hiểu bước nhảy của SLI khi mẫu số nhỏ

### 2.1. Công thức cho SLI theo sự kiện

Với một tập sự kiện đã phân loại:

```text
N = G + B

G: số sự kiện tốt.
B: số sự kiện xấu.
N: tổng số sự kiện được tính.

SLI% = 100 × G / N
     = 100 × (1 - B/N), khi N > 0.
```

Metric-based SLO của Datadog tính từ tổng sự kiện tốt và tổng sự kiện được tính. Khi tạo mới qua giao diện, hai phần Good events và Bad events xác định Good / (Good + Bad). [Datadog Metric-based SLOs](https://docs.datadoghq.com/service_level_objectives/metric/).

Một sự kiện xấu trong tập có `N` sự kiện chiếm:

```text
100 / N điểm phần trăm.
```

Đây là độ lớn đóng góp của một sự kiện vào tỷ lệ, với mẫu số đang xét.

### 2.2. Cùng một lỗi trên các mẫu số khác nhau

| Tổng sự kiện N | Sự kiện xấu B | SLI | Một lỗi chiếm bao nhiêu điểm phần trăm? |
| --- | --- | --- | --- |
| 20 | 1 | 95% | 5 |
| 100 | 1 | 99% | 1 |
| 1.000 | 1 | 99,9% | 0,1 |
| 10.000 | 1 | 99,99% | 0,01 |
| 1.000.000 | 1 | 99,9999% | 0,0001 |

“Giảm 5 điểm phần trăm” là cách mô tả từ 100% xuống 95%. Nó khác cách nói giảm 5% theo một phép so sánh tương đối.

Khi lưu lượng ít, kết quả có thể chuyển từ 100% xuống dưới target chỉ sau một sự kiện. Điều đó phù hợp với phép tính; chưa phải bằng chứng công cụ có lỗi.

### 2.3. Error budget có thể nhỏ hơn một sự kiện

Với target dạng tỷ lệ `T`:

```text
Budget theo số sự kiện = N × (1 - T)
```

Nếu `T = 99,9% = 0,999` và `N = 20`:

```text
Budget = 20 × 0,001 = 0,02 sự kiện.
```

Không có nghĩa một request chỉ được lỗi 2% rồi vẫn được tính tốt. Sự kiện trong ví dụ là đơn vị rời rạc: hoặc Good hoặc Bad.

Vì budget tại tập dữ liệu này nhỏ hơn một, chỉ một sự kiện xấu đã vượt phần cho phép:

```text
Budget đã dùng = 1 / 0,02 × 100 = 5.000%.
Budget còn lại = 100% - 5.000% = -4.900%.
```

Một con số budget âm lớn có thể xuất hiện dù chỉ có một lỗi. Cần đọc cùng `B = 1` và `N = 20`, không diễn giải thành một sự cố lớn về số lượng chỉ từ phần trăm budget.

### 2.4. Bao nhiêu sự kiện mới chứa được một lỗi trong dung sai?

Với một lỗi và đặc tả SLO yêu cầu tỷ lệ tốt ít nhất bằng `T`:

```text
1/N ≤ 1 - T

Suy ra:
  N ≥ 1/(1 - T)
```

| Target | Số sự kiện tối thiểu trong phép tính lý thuyết để một lỗi không vượt dung sai |
| --- | --- |
| 99% | 100 |
| 99,9% | 1.000 |
| 99,95% | 2.000 |
| 99,99% | 10.000 |

Đây là quan hệ toán học theo đặc tả, không phải ngưỡng traffic tối thiểu mà Datadog bắt buộc hoặc một bảo đảm về chất lượng tương lai.

Khi mẫu số nhỏ hơn mức đó, target tương ứng có nghĩa rằng tập sự kiện ấy phải không có lỗi để đạt. Nhóm nên biết rõ điều này khi chọn target cho endpoint ít được dùng.

### 2.5. Một sự kiện xấu vẫn là sự kiện đã xảy ra

Nếu nguồn dữ liệu đã ghi đầy đủ toàn bộ 20 request và một request lỗi, 95% là tỷ lệ quan sát đúng cho tập đó. Không nên gọi kết quả là “sai vì mẫu nhỏ”.

Điều cần thận trọng là suy luận từ tập ít sự kiện sang khả năng của dịch vụ trong tương lai hoặc sang trải nghiệm của những đối tượng chưa được quan sát.

Tách hai phát biểu:

```text
Đã quan sát:
  19/20 request tốt trong phạm vi và thời gian này.

Chưa được chứng minh:
  dịch vụ sẽ có đúng tỷ lệ tốt 95% trong mọi cửa sổ tương lai.
```

Tương tự, 20/20 tốt không chứng minh dịch vụ không thể xảy ra lỗi.

## 3. Chọn cửa sổ theo câu hỏi cần trả lời

### 3.1. Cửa sổ ngắn nhìn biến động gần đây rõ hơn

Một cửa sổ ngắn chứa ít lịch sử hơn. Nếu traffic tương đối ổn định, nó cũng thường chứa ít sự kiện hơn.

Với một lỗi mới:

```text
Cửa sổ ngắn:
  lỗi mới chiếm phần lớn hơn trong tập nhỏ.

Cửa sổ dài:
  lỗi mới có thể chiếm phần nhỏ hơn trong tập lớn.
```

Tuy nhiên, không mặc định cửa sổ dài luôn có tỷ lệ cao hơn. Nó có thể chứa thêm nhiều sự cố cũ và làm tỷ lệ thấp hơn.

### 3.2. So sánh cùng một lỗi qua 7, 30 và 90 ngày

Giả sử dịch vụ nhận đúng 20 sự kiện mỗi ngày và có một lỗi trong bảy ngày gần nhất. Trong toàn bộ 90 ngày, không có lỗi nào khác.

| Cửa sổ | N | G | B | SLI | Budget ở target 99,9% |
| --- | --- | --- | --- | --- | --- |
| 7 ngày | 140 | 139 | 1 | Khoảng 99,2857% | 0,14 sự kiện |
| 30 ngày | 600 | 599 | 1 | Khoảng 99,8333% | 0,6 sự kiện |
| 90 ngày | 1.800 | 1.799 | 1 | Khoảng 99,9444% | 1,8 sự kiện |

Cùng lỗi đó:

```text
Ở 7 ngày:
  budget đã dùng ≈ 714,29%.

Ở 30 ngày:
  budget đã dùng ≈ 166,67%.

Ở 90 ngày:
  budget đã dùng ≈ 55,56%.
```

Mục tiêu 99,9% có thể chưa đạt trong 7 và 30 ngày nhưng đạt trong 90 ngày của ví dụ. Những kết luận này mô tả ba tập dữ liệu khác nhau.

Không dùng kết quả 90 ngày để phủ nhận lỗi vừa ảnh hưởng người dùng. Nó chỉ cho biết lỗi đó nằm trong mức tổng hợp của cửa sổ dài.

### 3.3. Kéo dài cửa sổ có lợi ích và giới hạn

Khi chọn cửa sổ dài hơn, nhóm có thể:

- Có thêm sự kiện để quan sát ở dịch vụ ít được dùng.
- Bao phủ nhiều chu kỳ hoạt động hơn.
- Đánh giá tác động tích lũy trong khoảng dài.

Đồng thời:

- Lỗi mới có thể bị che bởi lượng sự kiện tốt cũ.
- Sự cố cũ ở lại trong kết quả lâu hơn.
- Một thay đổi hành vi mới có thể chưa được phản ánh rõ.
- Dữ liệu trước và sau thay đổi kiến trúc có thể bị gộp.

Cửa sổ dài không thay thế việc theo dõi tình trạng hiện tại. Một hệ thống đang ngừng hoạt động cần được phát hiện dù SLO 90 ngày vẫn đạt.

### 3.4. Cửa sổ phải chứa chu kỳ hoạt động có ý nghĩa

Giả sử dịch vụ báo cáo được dùng nhiều vào ngày làm việc và gần như không dùng cuối tuần. Hai khoảng cùng dài nhưng chứa số ngày làm việc khác nhau có thể có mẫu số khác.

Cửa sổ trượt và kỳ lịch phục vụ những cách nhìn khác nhau; cần chọn theo mục đích ra quyết định và nhịp sử dụng dịch vụ. [Google SRE Workbook: Implementing SLOs](https://sre.google/workbook/implementing-slos/).

Trong Datadog, đừng nhầm:

```text
30 ngày gần nhất:
  cửa sổ trượt của target.

Tháng hiện tại hoặc tháng trước:
  kỳ báo cáo theo lịch mà nhóm có thể muốn đối chiếu riêng.
```

Khi chụp số liệu, ghi thời điểm và múi giờ. “99,9% tháng này” không thể tự xem là cùng phép đo với “99,9% trong 30 ngày gần nhất”.

## 4. Cửa sổ trượt có thể làm SLI đổi dù không có lỗi mới

### 4.1. Sự kiện tốt cũ rời cửa sổ

Xét hai ảnh chụp giả định:

```text
Thời điểm A:
  G = 999
  B = 1
  N = 1.000
  SLI = 99,9%.

Sau đó:
  900 sự kiện tốt cũ rời cửa sổ.
  Chưa có sự kiện mới.
  Lỗi vẫn còn trong cửa sổ.

Thời điểm B:
  G = 99
  B = 1
  N = 100
  SLI = 99%.
```

SLI giảm mà không có lỗi mới. Nguyên nhân là tập dữ liệu đang xét thay đổi.

Điều này có thể xảy ra ở dịch vụ ít hoạt động sau một đợt sử dụng lớn. Khi điều tra, xem Good, Bad và tổng số sự kiện theo thời gian thay vì chỉ nhìn đường phần trăm.

### 4.2. Lỗi cũ rời cửa sổ

Nếu lỗi cuối cùng rời cửa sổ trong khi còn các sự kiện tốt, SLI có thể trở lại 100%.

Đó là sự thay đổi của lịch sử nằm trong cửa sổ. Nó không tự chứng minh nhóm vừa sửa được một lỗi tại thời điểm phần trăm tăng.

Một bản ghi nên viết rõ:

```text
SLI thay đổi vì:
  dữ liệu mới;
  dữ liệu cũ rời cửa sổ;
  hoặc thay đổi phạm vi/phép đo.
```

### 4.3. Tăng traffic không tự sửa lỗi trước đó

Nếu sau một lỗi có nhiều request tốt, tỷ lệ tổng có thể tăng. Tuy nhiên, request xấu đã xảy ra vẫn là một kết quả cần giải thích.

Đừng tạo traffic chỉ để pha loãng mẫu số. Mục tiêu là cải thiện khả năng phục vụ và giảm tác động người dùng; sự thay đổi tỷ lệ cần đi cùng dữ liệu về nguyên nhân và hành vi dịch vụ.

## 5. Tách ba loại cửa sổ trong thiết kế vận hành

### 5.1. Cửa sổ SLO

Đây là khoảng mà target dùng để đánh giá chất lượng tích lũy:

```text
Ví dụ:
  ít nhất 99,9% sự kiện tốt trong 30 ngày gần nhất.
```

Nó gắn với cách nhóm đánh giá chất lượng và sử dụng error budget.

### 5.2. Cửa sổ cảnh báo

Cảnh báo có thể xem dữ liệu gần đây để phát hiện mức lỗi đang đe dọa chất lượng. Burn rate alerts trong Datadog dùng cửa sổ dài và ngắn để kiểm tra tốc độ tiêu thụ budget. [Datadog Burn Rate Alerts](https://docs.datadoghq.com/service_level_objectives/burn_rate/).

Ví dụ thiết kế:

```text
SLO:
  target 30 ngày.

Cảnh báo:
  xem diễn biến gần đây qua các cửa sổ riêng.
```

Đổi cửa sổ cảnh báo không tự đổi target 30 ngày. Đổi target lại làm ý nghĩa budget và cách chuẩn hóa mức lỗi thay đổi.

### 5.3. Khoảng hiển thị và điều tra

Một dashboard có thể hiển thị 24 giờ, còn SLO dùng 30 ngày. Một bảng logs có thể được mở đúng 10 phút quanh lỗi.

Ba phạm vi này có thể cùng hợp lý nhưng không nên được đọc như một:

| Phạm vi | Câu hỏi |
| --- | --- |
| Cửa sổ target SLO | Chất lượng tích lũy có đạt thỏa thuận không? |
| Cửa sổ cảnh báo | Có dấu hiệu cần phản ứng gần thời điểm hiện tại không? |
| Khoảng điều tra | Điều gì đã xảy ra quanh một sự kiện hoặc giai đoạn cụ thể? |

Khi đối chiếu các công cụ, ghi rõ đang dùng loại cửa sổ nào. Đây là bước đơn giản giúp tránh nhiều chênh lệch số liệu tưởng như bất thường.

## 6. Phân biệt ít request, không có request và thiếu dữ liệu

### 6.1. Có request ít nhưng dữ liệu đầy đủ

Ví dụ:

```text
Nguồn gateway xác nhận 20 request.
Metric SLI ghi 19 Good và 1 Bad.
Không có dấu hiệu mất dữ liệu.

Kết luận có thể đưa ra:
  tỷ lệ quan sát là 95% trên 20 request.
```

Tập nhỏ làm tỷ lệ nhạy với từng sự kiện, nhưng bạn vẫn có dữ liệu về những request đã xảy ra.

### 6.2. Không có request trong phạm vi

Ví dụ:

```text
G = 0
B = 0
N = 0
```

Phép chia `G/N` không xác định. Không tự gán 100% chỉ vì không có Bad, cũng không tự gán 0% chỉ vì không có Good.

Một thông điệp vận hành hợp lý có thể là:

> Trong khoảng này chưa có sự kiện hợp lệ để tính tỷ lệ. Cần xem tín hiệu sẵn sàng khác nếu muốn biết dịch vụ có thể phục vụ hay không.

Dịch vụ có thể hoàn toàn khỏe nhưng không có người dùng. Nó cũng có thể ngừng phục vụ khiến request không đến được điểm đo. Tỷ lệ trên một tập rỗng chưa phân biệt được hai tình huống.

### 6.3. Có hoạt động nhưng nguồn telemetry không ghi nhận đủ

Ví dụ:

```text
Gateway ghi 100 request.
Metric SLI chỉ ghi nhận tổng 20.
Một phần đường thu thập bị gián đoạn.

Chưa đủ cơ sở:
  dùng tỷ lệ trên 20 để khẳng định chất lượng toàn bộ 100 request.
```

Đối chiếu nguồn tham chiếu, điểm đo và bộ lọc trước khi kết luận dữ liệu thiếu. Hai nguồn cũng có thể khác nhau do retry, traffic thử nghiệm hoặc định nghĩa sự kiện.

### 6.4. Loại SLO ảnh hưởng cách thiếu dữ liệu đi vào kết quả

Datadog xử lý dữ liệu thiếu khác nhau: metric-based bỏ qua phần thiếu; monitor-based phụ thuộc cấu hình monitor; Time Slice tính phần thiếu là uptime. [Datadog SLO Type Comparison](https://docs.datadoghq.com/service_level_objectives/guide/slo_types_comparison/).

Vì vậy, đổi loại SLO có thể làm số liệu thay đổi mà chất lượng thực tế chưa đổi.

Đặc biệt, Time Slice đánh giá điều kiện metric theo lát thời gian và hiện tính lát thiếu dữ liệu là uptime. [Datadog Time Slice SLOs](https://docs.datadoghq.com/service_level_objectives/time_slice/). Nếu endpoint chỉ hoạt động vài lần một ngày, cần giải thích ý nghĩa những lát không có quan sát trước khi dùng kết quả để nói về khả năng phục vụ.

### 6.5. Theo dõi độ đầy đủ của phép đo riêng với chất lượng dịch vụ

Một dashboard cho dịch vụ ít traffic nên có ít nhất:

| Tín hiệu | Câu hỏi được hỗ trợ |
| --- | --- |
| Good, Bad và tổng sự kiện | Có bao nhiêu quan sát thật trong cửa sổ? |
| Lượng traffic từ nguồn tham chiếu | Phép đo SLI có bỏ sót hoạt động không? |
| Sức khỏe đường thu thập | Có gián đoạn telemetry không? |
| Kết quả kiểm tra chủ động | Khi chưa có người dùng, dịch vụ có phản hồi phép thử không? |
| Logs và traces của lỗi | Một sự kiện xấu đã xảy ra như thế nào? |

Không cần tất cả tín hiệu phải nằm trong cùng một mẫu số SLO. Mỗi tín hiệu có vai trò và giới hạn riêng.

## 7. Lưu lượng thấp và cảnh báo cần được thiết kế cùng nhau

### 7.1. Một lỗi có thể tạo tỷ lệ lỗi gần đây rất lớn

Google SRE lưu ý rằng cảnh báo theo tỷ lệ có thể nhạy với từng sự kiện ở dịch vụ ít traffic; cách xử lý cần xét tác động thật của một yêu cầu thất bại. [Google SRE Workbook: Alerting on SLOs](https://sre.google/workbook/alerting-on-slos/#low-traffic-services-and-error-budget-alerting).

Ví dụ tự tính cho một khoảng cảnh báo:

```text
Tổng request gần đây: 20
Bad:                  1
Error ratio:          1/20 = 0,05 = 5%

Target SLO:           99,9%
Phần xấu lý tưởng:    0,1% = 0,001

Burn rate quan sát:
  0,05 / 0,001 = 50
```

Burn rate là tỷ lệ lỗi quan sát chia phần lỗi cho phép theo target. [Datadog Burn Rate Alerts](https://docs.datadoghq.com/service_level_objectives/burn_rate/).

Con số 50 lớn, nhưng dữ liệu đằng sau vẫn là một lỗi trên 20 request. Cần đưa cả hai thông tin vào điều tra.

### 7.2. Tỷ lệ cao không tự quyết định cách gọi người trực

Một lỗi báo cáo có thể sửa bằng chạy lại ngày hôm sau; một lỗi duy nhất ở hành động quan trọng có thể cần xử lý ngay.

Khi thiết kế thông báo, tách:

```text
Đo lường:
  sự kiện xấu vẫn được ghi đúng trong SLI.

Phản ứng:
  xác định mức khẩn cấp, người nhận và hành động
  theo tác động, khả năng phục hồi và thời hạn.
```

Không cần xóa sự kiện khỏi SLO để tránh gọi người trực. Cũng không nên bỏ qua mọi lỗi ít về số lượng chỉ để giảm thông báo.

### 7.3. Điều kiện số lượng tối thiểu có thể tạo khoảng mù

Giả sử một thiết kế cảnh báo yêu cầu phải có ít nhất 100 request trong 10 phút. Dịch vụ thực tế chỉ có 20 request một giờ.

Khi dịch vụ hỏng hoàn toàn, nó có thể không bao giờ đạt điều kiện số lượng đó. Cảnh báo tỷ lệ bị chặn dù tất cả request thật đều thất bại.

Trước khi dùng một điều kiện tối thiểu, hãy mô phỏng:

- Traffic rất thấp nhưng toàn bộ request lỗi.
- Một yêu cầu quan trọng thất bại.
- Không có request vì người dùng nghỉ.
- Không có request do lỗi trước điểm đo.
- Nguồn metric mất dữ liệu.

Nếu chọn dùng điều kiện traffic, cần có tín hiệu bảo vệ khác và người chịu trách nhiệm với phần không được điều kiện đó bao phủ.

Đây là nguyên tắc thiết kế, không phải lời khẳng định mọi loại SLO alert trong Datadog đều có sẵn một ô “minimum requests”.

### 7.4. Cửa sổ cảnh báo dài hơn cũng có giới hạn

Tăng khoảng quan sát có thể giúp có thêm sự kiện và giảm tác động riêng của một request. Tuy nhiên, lỗi mới có thể mất lâu hơn để trở nên nổi bật, còn lỗi cũ có thể giữ thông báo lâu hơn.

Trong Datadog, burn rate alert kiểm tra đồng thời cửa sổ dài và ngắn theo ngưỡng cấu hình. [Datadog Burn Rate Alerts](https://docs.datadoghq.com/service_level_objectives/burn_rate/). Dù dùng nhiều cửa sổ, mỗi cửa sổ vẫn cần có tín hiệu có ý nghĩa với traffic của dịch vụ.

Đừng sao chép ngưỡng từ một API nhiều triệu request sang một tác vụ chỉ chạy vài lần mà không kiểm tra các diễn biến đại diện.

### 7.5. Giữ thông báo đủ dữ liệu để diễn giải

Mẫu thông điệp cho người đọc, không phải template biến Datadog:

```text
Report export — tỷ lệ lỗi tăng trong khoảng gần đây

Phạm vi: report-export-api / prod.
Số quan sát: 20 yêu cầu.
Good: 19.
Bad: 1.
SLI quan sát: 95%.
Target và cửa sổ SLO: 99,9% / 30 ngày.
Khoảng đang cảnh báo: ghi riêng.
Tác động: yêu cầu xuất báo cáo không hoàn tất.
Hành động: mở log/trace của yêu cầu, xác định khả năng chạy lại và thời hạn.
Owner: nhóm phụ trách báo cáo.
```

Một thông báo chỉ ghi “burn rate 50” khiến người nhận khó đánh giá tình huống. Số đếm và loại sự kiện giúp nối phần trăm với tác động cụ thể.

## 8. Chọn biện pháp phù hợp thay vì chỉ làm tỷ lệ mượt hơn

### 8.1. Giữ phép đo sự kiện nếu nó phản ánh đúng trải nghiệm

Nếu mỗi yêu cầu xuất báo cáo là một kết quả người dùng quan tâm, SLI theo request vẫn có ý nghĩa dù số lượng ít.

Có thể giữ:

```text
SLO theo sự kiện:
  phản ánh kết quả yêu cầu thật.

Tín hiệu bổ sung:
  kiểm tra sẵn sàng, lỗi cụ thể và thời hạn hoàn tất.

Chính sách phản ứng:
  phù hợp tác động của mỗi lỗi.
```

Mẫu số nhỏ là thuộc tính cần được hiểu, không phải lý do tự động bỏ phép đo.

### 8.2. Bổ sung kiểm tra chủ động khi có khoảng trống quan sát

Synthetic test có thể chạy một hành trình đại diện để phát hiện lỗi khi chưa có người dùng thật. Tuy nhiên, traffic nhân tạo không thể bao phủ mọi trạng thái và có thể che lỗi người dùng nếu bị trộn không phù hợp vào tỷ lệ chung. [Google SRE Workbook: Alerting on SLOs](https://sre.google/workbook/alerting-on-slos/#generating-artificial-traffic).

Ví dụ thiết kế cho Report Export:

```text
Tín hiệu người dùng:
  kết quả export thật tại production.

Tín hiệu Synthetic:
  xuất một báo cáo kiểm thử với dữ liệu và tài khoản đã chuẩn bị.

Phân biệt:
  traffic_type:real
  traffic_type:synthetic
```

Tag trên chỉ là quy ước minh họa. Cần bảo đảm instrumentation thực tế ghi được và bộ lọc sử dụng đúng.

### 8.3. Không trộn traffic nhân tạo để pha loãng lỗi thật

Ví dụ:

```text
Người dùng thật:
  19 Good, 1 Bad.
  SLI = 95%.

Synthetic:
  10.000 Good, 0 Bad.

Nếu gộp tùy tiện:
  Good = 10.019
  N = 10.020
  SLI ≈ 99,9900%.
```

Tỷ lệ sau gộp rất cao nhưng người dùng thật vẫn có một lỗi trên 20 yêu cầu. Cần giải thích rõ tổng hợp đang đại diện cho điều gì trước khi dùng nó làm SLO.

Một cách đọc minh bạch là hiển thị hai tín hiệu riêng. Nếu tổ chức thật sự muốn một phép đo kết hợp, phải thống nhất lại đặc tả và trọng số của từng loại sự kiện.

### 8.4. Synthetic cũng có mô hình cảnh báo riêng

Synthetic monitor xét kết quả qua thời gian, retry và điều kiện vị trí; một lần chạy thất bại không tự đồng nhất với một khoảng ALERT. [Understanding Synthetic Monitor Alerting](https://docs.datadoghq.com/synthetics/guide/how-synthetics-monitors-trigger-alerts/).

Khi bổ sung Synthetic, ghi:

- Hành trình hoặc endpoint được kiểm tra.
- Dữ liệu và tài khoản dùng để kiểm thử.
- Tần suất cùng vị trí chạy.
- Điều kiện thất bại và thời gian chờ.
- Những tình huống người dùng thật chưa được test bao phủ.

Tăng số lần kiểm tra có chi phí thực thi và tạo thêm dữ liệu. Chọn nhịp chạy theo thời gian phát hiện cần thiết và tác động lên hệ thống, không chỉ theo mong muốn có mẫu số lớn.

### 8.5. Gộp dịch vụ chỉ khi cùng ý nghĩa chất lượng

Có thể cân nhắc gộp các request liên quan đến cùng một chức năng hoặc cùng miền lỗi. Google SRE cũng nêu giới hạn: lỗi hoàn toàn của một thành phần nhỏ có thể bị che trong tỷ lệ tổng lớn. [Google SRE Workbook: Alerting on SLOs](https://sre.google/workbook/alerting-on-slos/#combining-services).

Ví dụ tự xây dựng:

```text
Tác vụ phổ biến:
  9.990 request tốt / 10.000 request.

Tác vụ quan trọng nhưng ít dùng:
  0 request tốt / 10 request.

Tổng:
  9.990 / 10.010 ≈ 99,8002%.
```

Người đọc chỉ xem tỷ lệ tổng có thể bỏ qua tác vụ thứ hai đang lỗi toàn bộ. Nếu gộp, giữ phân nhóm và tín hiệu riêng cho chức năng cần bảo vệ.

### 8.6. Xem lại target hoặc sản phẩm bằng một quyết định rõ ràng

Nếu mỗi lỗi nhỏ đều làm cạn budget nhưng tác động có thể phục hồi dễ dàng, nhóm có thể cần xem lại target hoặc cơ chế xử lý yêu cầu.

Những lựa chọn cần phân tích:

| Lựa chọn | Điều có thể cải thiện | Giới hạn cần giữ |
| --- | --- | --- |
| Cửa sổ dài hơn | Có thêm quan sát | Có thể che diễn biến mới |
| Target khác | Dung sai phù hợp tác động hơn | Thay đổi kỳ vọng chất lượng |
| Retry có kiểm soát | Giảm tác động của lỗi tạm thời | Phải xét thao tác có thể lặp an toàn |
| Fallback hoặc xử lý lại | Giữ được yêu cầu để hoàn tất | Cần đo thời hạn và kết quả cuối |
| Kiểm tra chủ động | Tăng khả năng phát hiện khi ít người dùng | Chỉ bao phủ những hành trình đã thiết kế |
| Gộp phạm vi liên quan | Tạo tín hiệu chung cho một chức năng | Có thể che nhóm nhỏ |

Đừng áp dụng một lựa chọn chỉ để dashboard xanh hơn. Mục tiêu là thay đổi kết quả người dùng hoặc cách phản ứng cho phù hợp, đồng thời giữ phép đo trung thực.

## 9. Độ chi tiết của target cần đi cùng loại SLO

### 9.1. Số chữ số không tạo thêm sự kiện

Metric-based SLO cho target đến ba chữ số thập phân. Monitor-based có độ chính xác target tùy cửa sổ. [Datadog Service Level Objectives](https://docs.datadoghq.com/service_level_objectives/#setting-slo-targets).

Tuy nhiên, nhập 99,999% không giúp một dịch vụ có 20 request tạo ra độ phân giải 0,001 điểm phần trăm ở tỷ lệ quan sát. Với tập 20 request rời rạc, một sự kiện vẫn chiếm năm điểm phần trăm.

Tách:

```text
Độ chính xác cấu hình:
  công cụ cho nhập target đến mức nào.

Độ phân giải của dữ liệu:
  một sự kiện hoặc một khoảng thời gian
  làm kết quả thay đổi bao nhiêu.

Ý nghĩa quyết định:
  nhóm có thể làm gì khi kết quả thay đổi.
```

### 9.2. Mục tiêu theo thời gian có đơn vị dung sai khác

Giả sử SLO theo thời gian, 30 ngày đầy đủ, không có khoảng bị loại:

```text
Tổng = 43.200 phút.
Target 99,9%:
  budget = 43,2 phút.
```

SLO request 99,9% trên 600 request lại có budget 0,6 request. Hai budget có cùng tỷ lệ nhưng khác đơn vị và cách hình thành.

Không chuyển từ request sang thời gian chỉ vì 43,2 phút trông dễ quản lý hơn. Hãy xem loại nào thể hiện kết quả cần bảo vệ.

### 9.3. Mục tiêu 100% cần được hiểu với giới hạn budget

Datadog yêu cầu target dưới 100% khi dùng cơ chế error budget; target 100% tạo budget bằng zero và vấn đề chia cho zero trong đánh giá SLO alert. [Datadog Service Level Objectives](https://docs.datadoghq.com/service_level_objectives/#setting-slo-targets).

Một yêu cầu sản phẩm rất nghiêm ngặt vẫn cần được bảo vệ bằng thiết kế và kiểm soát phù hợp. Nhập 100% không giải quyết khả năng phát hiện hoặc phục hồi của một tác vụ ít chạy.

## 10. Quy trình chọn target và cửa sổ trong Datadog

### 10.1. Chuẩn bị hồ sơ bằng dữ liệu thật

Trước khi cấu hình, thu thập cho đúng phạm vi:

```text
Dịch vụ và nhóm người dùng.
Định nghĩa sự kiện hợp lệ.
Điều kiện Good và Bad.
Điểm đo và nguồn telemetry.
Số sự kiện theo giờ/ngày/tuần.
Các khoảng ít hoặc không có traffic.
Mẫu lỗi và tác động của từng loại.
Owner và hành động khi chất lượng giảm.
```

Không cần thu mọi chiều dữ liệu vào metric. Chọn các tag giúp xác định đúng phạm vi và điều tra nhóm quan trọng; tránh chia nhỏ quá mức khiến từng nhóm chỉ còn rất ít sự kiện mà không có nhu cầu quyết định tương ứng.

### 10.2. Tính thử các phương án trước khi lưu

Với từng phương án target và cửa sổ, ghi:

| Thông tin | Ví dụ cần điền |
| --- | --- |
| Target | 99%, 99,9% hoặc mức đã thỏa thuận |
| Cửa sổ | 7, 30 hoặc 90 ngày phù hợp |
| N quan sát | Số sự kiện thật trong từng cửa sổ |
| B quan sát | Số sự kiện xấu |
| Tác động một lỗi | 100/N điểm phần trăm |
| Budget tuyệt đối | N × (1 - T) |
| Giới hạn | Chu kỳ hoạt động, dữ liệu thiếu, nhóm nhỏ |
| Hành động | Điều tra, sửa ổn định, phản ứng khẩn cấp theo tác động |

Số quan sát thực tế quan trọng hơn dự báo trung bình. Một trung bình 20 request/ngày có thể đến từ 600 request trong một ngày rồi 29 ngày không có hoạt động.

### 10.3. Cấu hình và đọc đồng thời nhiều cửa sổ

Với metric-based SLO:

1. Chọn nguồn và hai phần Good/Bad theo cùng đặc tả.
2. Giữ cùng phạm vi dịch vụ, môi trường và loại traffic.
3. Chọn target và cửa sổ đã được giải thích bằng số đếm.
4. Nếu dùng nhiều target theo cửa sổ, ghi rõ vai trò của từng cái.
5. Mở phần chi tiết để xem từng cửa sổ cùng Good, Bad và tổng.
6. Ghi những khoảng thiếu dữ liệu trước khi dùng kết quả báo cáo.

Một target chính phục vụ quyết định dài hạn có thể được đọc cùng cửa sổ ngắn để theo dõi biến động. Không coi các cửa sổ khác nhau là các phiếu bầu để chọn kết quả dễ chịu nhất.

### 10.4. Thiết kế cảnh báo sau khi hiểu phép đo

Error budget alert theo dõi phần trăm budget đã tiêu thụ. [Datadog Error Budget Alerts](https://docs.datadoghq.com/service_level_objectives/error_budget/). Với lưu lượng thấp, đối chiếu ngưỡng dự kiến với các ví dụ một lỗi, lỗi liên tục và không có dữ liệu.

Một lịch trình xem lại có thể gồm:

```text
Sau lần đầu có lỗi:
  kiểm tra số đếm, hành vi thông báo và tác động thật.

Sau một chu kỳ sử dụng:
  xem traffic có đại diện cho giả định ban đầu không.

Sau thay đổi sản phẩm:
  xem định nghĩa sự kiện và target còn phù hợp không.
```

Không cần gây lỗi trên production để thực hiện phép so sánh. Có thể dùng lịch sử, bảng dữ liệu mẫu hoặc môi trường thử nghiệm được phép.

## 11. Bài thực hành: một dịch vụ xuất báo cáo ít được dùng

### 11.1. Dữ liệu đầu vào

Giả sử `report-export-api` có:

```text
7 ngày:
  N = 140, B = 1.

30 ngày:
  N = 600, B = 1.

90 ngày:
  N = 1.800, B = 1.

Cùng một lỗi nằm trong cả ba cửa sổ.
Các sự kiện còn lại đều tốt.
Nguồn dữ liệu được giả định đầy đủ cho bài tính.
```

Thực hiện:

1. Tính SLI của từng cửa sổ.
2. Tính budget ở target 99,9%.
3. Nêu cửa sổ nào đạt đặc tả và cửa sổ nào chưa đạt.
4. Giải thích vì sao ba kết quả không mâu thuẫn.
5. Viết một giới hạn khi dùng kết quả 90 ngày để đánh giá tình trạng hiện tại.

### 11.2. Thêm tác động nghiệp vụ

Lỗi là một báo cáo cần hoàn tất trước 17:00. Người dùng có thể chạy lại nhưng mất 20 phút.

Viết hai phương án:

```text
Phương án A:
  đo thành công của từng lần gọi.

Phương án B:
  đo việc báo cáo cuối cùng sẵn sàng trước hạn.
```

Hai phương án có thể đều hữu ích nhưng bảo vệ hai kết quả khác nhau. Xác định nguồn dữ liệu nào có thể quan sát đúng từng kết quả.

Nếu có retry, đừng coi mỗi retry thành công là một người dùng mới để làm tăng mẫu số của mục tiêu theo công việc cuối.

### 11.3. Thêm một khoảng không có traffic

Giả sử cuối tuần không có request thật. Hãy phân biệt:

```text
Không có nhu cầu thật.
Lỗi trước gateway khiến không có request tại điểm đo.
Telemetry ngừng gửi.
```

Với mỗi tình huống, nêu ít nhất một tín hiệu giúp kiểm tra. Có thể dùng nguồn traffic tham chiếu, heartbeat thu thập hoặc Synthetic test, tùy kiến trúc.

### 11.4. Kiểm tra một đề xuất cảnh báo

Một người đề nghị:

> Chỉ báo lỗi tỷ lệ khi có ít nhất 1.000 request trong giờ gần nhất.

So với traffic 20 request/ngày, hãy giải thích:

- Điều kiện đó có khi nào đạt trong hoạt động thường lệ không?
- Một sự cố hoàn toàn sẽ được phát hiện bằng cách nào?
- Có cần một luồng phản ứng riêng cho lỗi không hoàn tất trước hạn không?

Không cần chọn một ngưỡng thay thế chung. Cần chỉ ra dữ liệu và quyết định còn thiếu để thiết kế ngưỡng phù hợp.

### 11.5. Mẫu kết quả bàn giao

```text
SLO: Report export completion.
Phạm vi: report-export-api / prod / request thật.
Định nghĩa: ghi rõ theo lần gọi hoặc theo kết quả cuối.
Target và cửa sổ: lựa chọn đã giải thích.
Số quan sát: N và B trong từng cửa sổ.
Tác động một lỗi: phần trăm và ý nghĩa người dùng.
Dữ liệu thiếu: cách nhận biết và xử lý.
Tín hiệu bổ sung: kiểm tra sẵn sàng và thời hạn.
Thông báo: người nhận, mức khẩn cấp và bước xử lý.
Giới hạn: các nhóm hoặc tình huống chưa được bao phủ.
Owner và ngày xem lại: ghi rõ.
```

## 12. Những lỗi diễn giải cần tránh

| Nhầm lẫn | Cách đọc phù hợp |
| --- | --- |
| “Một lỗi là nhiễu vì dịch vụ ít người dùng” | Xem tác động và tính đúng của sự kiện |
| “95% trên 20 request là phép tính không đáng tin” | Đó là tỷ lệ của tập đã quan sát; giới hạn nằm ở suy luận rộng hơn |
| “20/20 thành công chứng minh dịch vụ luôn tốt” | Chưa quan sát được mọi tình huống hoặc tương lai |
| “Cửa sổ dài luôn làm SLO tốt hơn” | Nó có thể chứa thêm cả lỗi cũ |
| “Không có request nghĩa là 100%” | Tỷ lệ trên tập rỗng không xác định |
| “Không thấy metric nghĩa là không có người dùng” | Có thể có gián đoạn thu thập hoặc lỗi trước điểm đo |
| “Còn ít lỗi tuyệt đối thì budget phải còn nhiều” | Budget phụ thuộc target và mẫu số |
| “Đổi cửa sổ alert là đổi cửa sổ SLO” | Hai phạm vi phục vụ hai câu hỏi khác nhau |
| “Thêm Synthetic pass là cải thiện SLO người dùng thật” | Traffic khác loại có thể làm sai ý nghĩa tỷ lệ gộp |
| “Gate số request tối thiểu luôn giảm nhiễu an toàn” | Có thể che sự cố trong dịch vụ rất ít traffic |
| “Tag càng chi tiết thì phép đo càng tốt” | Cần phân nhóm theo quyết định thực tế và mức quan sát có được |
| “Target cao hơn luôn có lợi hơn” | Cần cân đối nhu cầu, dung sai và khả năng duy trì |

Khi đọc một SLO ít traffic, hãy đặt bên cạnh phần trăm bốn thông tin: **số sự kiện, số lỗi, cửa sổ và tác động**. Những thông tin đó giúp nhóm dùng Datadog để đánh giá chất lượng trung thực và chọn phản ứng phù hợp với người dùng.
