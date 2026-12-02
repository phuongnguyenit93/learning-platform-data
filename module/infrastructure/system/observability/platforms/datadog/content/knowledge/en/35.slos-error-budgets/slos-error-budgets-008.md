# Burn-rate alert với nhiều cửa sổ đánh giá

SLO có thể vẫn đạt mục tiêu trong 30 ngày trong khi một sự cố mới đang làm người dùng gặp lỗi liên tục. Ngược lại, SLO có thể chưa phục hồi sau một sự cố cũ dù hệ thống hiện đã hoạt động bình thường. Chỉ nhìn trạng thái SLO của cả cửa sổ chưa đủ để quyết định có cần đánh thức người trực lúc này hay không.

Burn-rate alert đánh giá mức không tốt gần đây so với tỷ lệ không tốt mà mục tiêu SLO cho phép. Dùng một cửa sổ dài cùng một cửa sổ ngắn giúp xác định cả mức nghiêm trọng và việc sự cố còn tiếp diễn. Datadog hỗ trợ cách đánh giá này trong SLO burn-rate alert. [Burn Rate Alerts](https://docs.datadoghq.com/service_level_objectives/burn_rate/)

Bài này tập trung vào cách hiểu, tính và cấu hình điều kiện nhiều cửa sổ trong Datadog. Những ngưỡng, số liệu và tên dịch vụ trong ví dụ dùng để học cách thiết kế; cần điều chỉnh theo SLI, lưu lượng và khả năng phản ứng của hệ thống thực tế.

## 1. Burn rate là một hệ số so với tỷ lệ không tốt được phép

Gọi S là mục tiêu SLO dưới dạng số từ 0 đến 1. Với SLO 99,9%, S bằng 0,999 và tỷ lệ không tốt được phép là:

```text
b = 1 - S = 0,001 = 0,1%
```

Trong một cửa sổ đánh giá w, gọi e(w) là tỷ lệ không tốt quan sát được. Burn rate của cửa sổ đó là:

```text
BR(w) = e(w) / b
```

Với SLI theo request:

```text
e(w) = số request không tốt trong w / tổng request đủ điều kiện trong w
```

Với SLI theo thời gian, tử và mẫu mang đơn vị thời gian theo định nghĩa của SLO, chẳng hạn thời gian không tốt chia tổng thời gian được tính. Không lấy tỷ lệ lỗi request của một nguồn khác để tự thay thế burn rate của SLO theo thời gian.

Burn rate không có đơn vị. Datadog giải thích nó như tỷ số giữa error rate quan sát được và error budget dưới dạng tỷ lệ; việc nói đến “số request ngân sách” hoặc “số phút ngân sách” cần thêm mẫu số tương ứng. [Burn rate is a better error rate](https://www.datadoghq.com/blog/burn-rate-is-better-error-rate/)

Với cùng mục tiêu 99,9%:

| Tỷ lệ không tốt trong cửa sổ | Burn rate | Cách đọc |
|---|---:|---|
| 0% | 0 | Không quan sát thấy phần không tốt trong dữ liệu được tính |
| 0,05% | 0,5 | Bằng một nửa tỷ lệ không tốt được phép |
| 0,1% | 1 | Bằng tỷ lệ không tốt được phép |
| 0,6% | 6 | Gấp sáu lần tỷ lệ không tốt được phép |
| 1,44% | 14,4 | Gấp 14,4 lần tỷ lệ không tốt được phép |
| 100% | 1.000 | Toàn bộ quần thể được tính đều không tốt |

Burn rate 14,4 không có nghĩa là 14,4% request lỗi. Với mục tiêu 99,9%, nó tương ứng 1,44% không tốt. Cũng không có nghĩa là đã sử dụng đúng 14,4% ngân sách toàn kỳ.

### Burn rate hiện tại và ngân sách còn lại trả lời hai câu khác nhau

- Burn rate hỏi: mức không tốt trong cửa sổ gần đây cao gấp bao nhiêu so với mức được phép?
- Ngân sách còn lại hỏi: trên toàn cửa sổ SLO đang xét, đã sử dụng bao nhiêu phần ngân sách?

Sự cố mới có thể tạo burn rate cao trong khi ngân sách còn nhiều. Sau khi khắc phục, burn rate gần đây có thể giảm về thấp nhưng ngân sách còn lại vẫn âm vì sự cố cũ chưa rời khỏi cửa sổ SLO.

Error-budget alert của Datadog đánh giá phần trăm ngân sách đã tiêu thụ; burn-rate alert đánh giá tốc độ tương đối gần đây. Có thể dùng cả hai cho các quyết định khác nhau. [Error Budget Alerts](https://docs.datadoghq.com/service_level_objectives/error_budget/)

## 2. Hai cửa sổ của một điều kiện phải kết hợp bằng AND

Với một ngưỡng R, cách diễn đạt khái niệm là:

```text
Cảnh báo khi:
    BR(cửa sổ dài) vượt R
    VÀ
    BR(cửa sổ ngắn) vượt R
```

Cửa sổ dài tích lũy đủ bằng chứng để một đỉnh rất ngắn không tự chi phối quyết định. Cửa sổ ngắn kiểm tra mức không tốt gần đây còn cao hay không. Khi hệ thống phục hồi, phần dữ liệu mới tốt có thể kéo cửa sổ ngắn xuống trước khi toàn bộ lỗi cũ rời khỏi cửa sổ dài.

Cách phối hợp hai cửa sổ giúp cải thiện thời gian kết thúc cảnh báo so với chỉ nhìn cửa sổ dài. Đổi tên một error-rate alert thành burn-rate alert mà vẫn giữ nguyên một cửa sổ không tự tạo ra lợi ích này. [Burn rate is a better error rate](https://www.datadoghq.com/blog/burn-rate-is-better-error-rate/)

Giả sử ngưỡng R là 14,4:

| Burn rate dài | Burn rate ngắn | Điều kiện cặp cửa sổ | Ý nghĩa có thể gặp |
|---:|---:|---|---|
| 20 | 25 | Đạt điều kiện cảnh báo | Suy giảm đủ lớn và còn diễn ra gần đây |
| 20 | 2 | Không đạt AND | Lỗi cũ còn trong cửa sổ dài, hiện đã giảm |
| 2 | 40 | Không đạt AND | Đỉnh gần đây chưa đủ bằng chứng ở cửa sổ dài |
| 2 | 2 | Không đạt AND | Cả hai đều dưới ngưỡng |

Bảng chỉ mô tả điều kiện số học. Trạng thái thông báo thực tế còn chịu ảnh hưởng của dữ liệu sẵn có, chu kỳ đánh giá và cấu hình monitor.

Nếu dùng OR trong cùng một cặp, chỉ cần một cửa sổ cao là cảnh báo. Đỉnh ngắn sẽ lọt qua cửa sổ ngắn; lỗi đã kết thúc vẫn giữ điều kiện ở cửa sổ dài. Như vậy sẽ mất cả hai tác dụng phối hợp vừa nêu.

### Cửa sổ đánh giá không phải thời gian chờ cố định

“Cửa sổ dài một giờ” nghĩa là tính trên dữ liệu của một giờ gần nhất, không có nghĩa luôn chờ sự cố kéo dài đủ một giờ mới đánh giá. Sự cố càng nặng càng có thể kéo tỷ lệ trung bình của cửa sổ dài qua ngưỡng sớm hơn.

Cũng không đồng nghĩa với “điều kiện phải đúng liên tục trong một giờ”. Cơ chế yêu cầu một ngưỡng được giữ liên tục trong một duration khác với cơ chế so sánh tỷ lệ trên hai cửa sổ. Google SRE phân tích cách nhiều cửa sổ phối hợp để nhận diện tiêu thụ ngân sách còn đang xảy ra, thay vì chỉ tăng thời gian chờ của một cảnh báo. [Alerting on SLOs](https://sre.google/workbook/alerting-on-slos/)

## 3. Nhiều cặp cửa sổ để bắt cả suy giảm nhanh và chậm

Một cặp dùng ngưỡng cao và cửa sổ ngắn phù hợp để nhận ra mức suy giảm nghiêm trọng. Tuy nhiên, nếu mức không tốt luôn nằm dưới ngưỡng cao đó, nó vẫn có thể kéo dài đủ lâu để tiêu thụ nhiều ngân sách mà cặp này không kích hoạt.

Có thể thiết kế thêm các cặp có ngưỡng thấp hơn và cửa sổ dài hơn:

```text
Nhánh nhanh = dài 1 giờ và ngắn 5 phút đều vượt R_nhanh
Nhánh vừa  = dài 6 giờ và ngắn 30 phút đều vượt R_vừa
Nhánh chậm = dài 24 giờ và ngắn 2 giờ đều vượt R_chậm

Cần phản ứng nếu nhánh nhanh HOẶC nhánh vừa HOẶC nhánh chậm đạt điều kiện.
```

**AND nằm bên trong từng cặp; OR nằm giữa những nhánh cần phát hiện độc lập.** Không đòi cả ba nhánh cùng đạt, vì như vậy nhánh chậm sẽ trì hoãn phản ứng với một sự cố nặng mới bắt đầu.

```mermaid
flowchart LR
    A[BR 1h cao] --> C[AND nhánh nhanh]
    B[BR 5m cao] --> C
    D[BR 6h cao] --> F[AND nhánh vừa]
    E[BR 30m cao] --> F
    G[BR 24h cao] --> I[AND nhánh chậm]
    H[BR 2h cao] --> I
    C --> J[Ít nhất một nhánh đạt]
    F --> J
    I --> J
    J --> K[Định tuyến theo mức cần phản ứng]
```

Google SRE trình bày cách dùng nhiều burn rate và ghép cửa sổ dài/ngắn để cân bằng phát hiện, độ chính xác và thời gian kết thúc cảnh báo. Tỷ lệ cửa sổ ngắn bằng 1/12 cửa sổ dài là một điểm xuất phát, không phải định luật cho mọi dịch vụ. [Alerting on SLOs](https://sre.google/workbook/alerting-on-slos/)

### Chọn ngưỡng từ phần ngân sách lý thuyết cần phát hiện

Gọi W là độ dài cửa sổ mục tiêu SLO, L là cửa sổ dài của alert, R là ngưỡng burn rate. Một quan hệ hữu ích để thiết kế là:

```text
F_lý_thuyết = R × L / W
R = F_lý_thuyết × W / L
```

F là phần ngân sách, dùng số thập phân: 2% tương ứng 0,02. L và W phải dùng cùng đơn vị. Với cửa sổ mục tiêu 30 ngày, W bằng 720 giờ:

| Nhánh minh họa | Cửa sổ dài | Cửa sổ ngắn | Phần ngân sách lý thuyết muốn phát hiện | Burn rate suy ra |
|---|---|---|---:|---:|
| Nhanh | 1 giờ | 5 phút | 2% | `0,02 × 720 / 1 = 14,4` |
| Vừa | 6 giờ | 30 phút | 5% | `0,05 × 720 / 6 = 6` |
| Chậm | 24 giờ | 2 giờ | 10% | `0,10 × 720 / 24 = 3` |

Các cặp 30 ngày này cũng xuất hiện trong ví dụ cấu hình burn rate của Datadog. [Burn Rate Alerts](https://docs.datadoghq.com/service_level_objectives/burn_rate/)

Bảng giúp giải thích ý nghĩa của ngưỡng. Nó chưa quyết định nhánh nào phải gọi người trực, nhánh nào tạo công việc xử lý trong giờ làm việc. Quyết định đó còn phụ thuộc hậu quả người dùng, thời gian khắc phục và khả năng phản ứng của team.

### Thay cửa sổ mục tiêu phải tính lại ngưỡng

Nếu vẫn muốn phát hiện 2% ngân sách lý thuyết trong một giờ nhưng chuyển từ SLO 30 ngày sang 7 ngày:

```text
R = 0,02 × (7 × 24) / 1 = 3,36
```

Giữ nguyên ngưỡng 14,4 ở SLO 7 ngày tương ứng:

```text
F_lý_thuyết = 14,4 × 1 / 168 ≈ 8,57%
```

Do đó, sao chép nguyên bộ ngưỡng từ một cửa sổ mục tiêu khác sẽ thay đổi mức ngân sách mà team định phát hiện. Cũng cần kiểm tra SLO có nhiều target: alert đang dựa vào target 7, 30 hay 90 ngày phải được thể hiện rõ trong cấu hình và mô tả.

### Kiểm tra ngưỡng có thể đạt được không

Vì tỷ lệ không tốt không vượt 100%, burn rate lớn nhất theo phép tính là:

```text
BR_max = 1 / (1 - S)
```

| Mục tiêu SLO | Burn rate tối đa theo phép tính |
|---|---:|
| 99,9% | 1.000 |
| 99% | 100 |
| 95% | 20 |
| 90% | 10 |

Với mục tiêu 90%, ngưỡng 14,4 không thể đạt ngay cả khi mọi kết quả đều không tốt. Một bộ ngưỡng hợp lý ở dịch vụ có mục tiêu cao có thể trở thành điều kiện không khả thi ở dịch vụ khác. Mục tiêu 100% cũng không phù hợp với phép tính burn rate vì mẫu số bằng zero; Datadog yêu cầu target dưới 100% để dùng lợi ích của error budget và SLO alert. [Service Level Objectives](https://docs.datadoghq.com/service_level_objectives/)

## 4. Ví dụ tính đủ hai cửa sổ

Giả sử SLO availability của API production có mục tiêu 99,9% trong 30 ngày. Bad event là request không đạt theo hợp đồng SLI; tổng request gồm đúng quần thể đủ điều kiện, cùng môi trường và dịch vụ.

Dữ liệu tại một thời điểm đánh giá:

| Phạm vi | Tổng request | Request không tốt | Tỷ lệ không tốt | Burn rate |
|---|---:|---:|---:|---:|
| 1 giờ gần nhất | 100.000 | 2.000 | 2% | 20 |
| 5 phút gần nhất | 10.000 | 250 | 2,5% | 25 |

Tính riêng từng cửa sổ:

```text
b = 1 - 0,999 = 0,001
BR_1h = (2.000 / 100.000) / 0,001 = 20
BR_5m = (250 / 10.000) / 0,001 = 25

Với R = 14,4:
    20 > 14,4 VÀ 25 > 14,4
    → cặp cửa sổ đạt điều kiện cảnh báo.
```

Năm phút nằm bên trong một giờ, vì vậy không cộng 2.000 và 250 để tính số lỗi của giờ đó. 250 request không tốt của cửa sổ ngắn đã thuộc tập 2.000 request không tốt trong cửa sổ dài.

### Sau khi khắc phục

Ở một lần đánh giá sau, giả sử cửa sổ dài vẫn có burn rate 18 do còn nhiều lỗi cũ. Trong năm phút gần nhất chỉ có 10 request không tốt trên 10.000 request:

```text
BR_5m = (10 / 10.000) / 0,001 = 1

18 > 14,4 nhưng 1 không vượt 14,4
→ điều kiện AND của nhánh nhanh không còn đạt.
```

Nhánh nhanh có thể kết thúc điều kiện trước khi tất cả lỗi cũ rời khỏi một giờ gần nhất. Đây không phải bằng chứng ngân sách đã được phục hồi. Cũng cần kiểm tra các nhánh khác và những chỉ số khác của hành trình người dùng, đặc biệt nếu mới chỉ xử lý một phần nguyên nhân.

### Thời gian phát hiện là kết quả của dữ liệu

Để thấy cửa sổ một giờ không đồng nghĩa chờ một giờ, xét một mô hình đơn giản: lưu lượng đều, dữ liệu trước sự cố hoàn toàn tốt, sau sự cố có 20% request không tốt. Trong d phút đầu, tỷ lệ không tốt của cửa sổ một giờ xấp xỉ:

```text
e_1h ≈ 0,20 × d / 60
```

Ngưỡng 14,4 với target 99,9% tương ứng 1,44% không tốt. Đặt hai vế bằng nhau:

```text
0,20 × d / 60 = 0,0144
→ d = 4,32 phút
```

Trong mô hình này, cửa sổ dài có thể tiến tới ngưỡng sau khoảng bốn phút mười chín giây; cửa sổ ngắn cũng phải đạt điều kiện thì nhánh mới kích hoạt. Đây là phép ước tính với các giả định đã nêu, không phải thời hạn gửi thông báo của Datadog. Độ trễ telemetry, nhịp đánh giá, lượng request thực tế và thời gian định tuyến đều ảnh hưởng thời điểm người trực nhận được tin.

## 5. Tiêu thụ ngân sách lý thuyết khác với phần đã tiêu thụ thực tế

Với SLO theo thời gian, một giờ luôn chiếm một phần cố định của cửa sổ thời gian đầy đủ. Với SLO theo sự kiện, một giờ cao điểm có thể chứa nhiều request hơn hẳn một giờ ban đêm. Vì vậy, công thức R × L / W không mặc nhiên cho biết phần ngân sách sự kiện đã dùng thực tế. Datadog nêu rõ phép quy đổi này dùng phép ngoại suy lưu lượng của cửa sổ dài. [Burn Rate Alerts](https://docs.datadoghq.com/service_level_objectives/burn_rate/)

Có thể thấy khác biệt bằng phép tính trực tiếp. Giả sử cửa sổ SLO 30 ngày có 10.000.000 request, mục tiêu 99,9%:

```text
Số request không tốt cho phép trên tập hiện tại:
    10.000.000 × 0,001 = 10.000
```

Nếu giờ vừa qua có 100.000 request và 2.000 request không tốt như ví dụ trên:

```text
Phần ngân sách của tập hiện tại do lỗi trong giờ này đóng góp:
    2.000 / 10.000 = 20%

Phần lý thuyết theo độ dài thời gian:
    20 × 1 / 720 ≈ 2,78%
```

Hai giá trị khác nhau vì giờ này chiếm 1% lượng request toàn cửa sổ, trong khi một giờ chỉ chiếm khoảng 0,139% của 30 ngày. Nếu quần thể và quy tắc tính giống nhau, phép tính sự kiện có thể viết:

```text
F_thực_tế_của_L = lỗi_trong_L / ((1 - S) × tổng_request_trong_W)
                = BR(L) × tổng_request_trong_L / tổng_request_trong_W
```

Cửa sổ W là cửa sổ hiện tại, không phải dự đoán tổng traffic tương lai. Khi cửa sổ cuốn thay đổi, mẫu số này cũng có thể thay đổi.

Bởi vậy, thông báo nên nói “burn rate cao trên một giờ và năm phút”, còn khẳng định “đã dùng 2% ngân sách tháng” phải có phép tính ngân sách thực tế hỗ trợ. Tương tự, W/BR là thời gian lý thuyết để tiêu thụ một ngân sách đầy đủ với tốc độ giả định được giữ nguyên; nó không tự là đồng hồ đếm ngược chính xác của ngân sách còn lại lúc này.

## 6. Cấu hình cặp cửa sổ trong Datadog

SLO alert được tạo từ **Monitors → New Monitor → SLO**, hoặc từ luồng thiết lập alert của SLO. Chọn đúng SLO trước khi đặt điều kiện. Loại alert này hỗ trợ metric-based SLO, Time Slice SLO và monitor-based SLO được tạo từ các Metric Monitor types phù hợp. Không coi một SLO dựa trên Synthetic hoặc Service Check là tự động hỗ trợ burn-rate alert chỉ vì nó có uptime. [SLO Alerts](https://docs.datadoghq.com/monitors/types/slo/)

Một trình tự cấu hình cho ví dụ 30 ngày:

1. Xác định SLO production và target 30 ngày cần bảo vệ. Kiểm tra tử/mẫu của SLI trước khi chỉnh ngưỡng alert.
2. Chọn **Burn Rate** trong điều kiện alert.
3. Đặt nhánh nhanh với threshold 14,4 và long window một giờ; xem short window mà giao diện tính ra.
4. Chọn mức phản ứng, thông tin điều tra và người chịu trách nhiệm phù hợp với nhánh này.
5. Tạo thêm monitor cho nhánh sáu giờ và nhánh 24 giờ nếu cần bảo vệ các kiểu suy giảm đó.
6. Đặt tên và tag để phân biệt các nhánh nhưng vẫn liên kết được về cùng SLO.

Theo tài liệu hiện tại, long window của native burn-rate alert nằm từ 1 đến 48 giờ. UI tính short window bằng 1/12 long window; có thể đổi short window qua API hoặc Terraform, và short window phải nhỏ hơn long window. [Burn Rate Alerts](https://docs.datadoghq.com/service_level_objectives/burn_rate/)

Giới hạn 48 giờ cần được kiểm tra khi chuyển thiết kế từ tài liệu phương pháp khác. Ví dụ long window ba ngày trong một chiến lược SRE không thể được chép nguyên thành `long_window("3d")` của native alert này. Muốn quan sát suy giảm lâu hơn, cần thiết kế trong khả năng hỗ trợ thực tế hoặc dùng tín hiệu bổ sung, thay vì cho rằng mọi cặp cửa sổ trong tài liệu tham khảo đều là cấu hình Datadog hợp lệ.

### Query thể hiện cả hai cửa sổ

Cú pháp query của SLO burn-rate alert có các phần SLO ID, target window, long window, short window và threshold. Ví dụ sau dùng placeholder `<SLO_ID>`; cần thay bằng ID SLO thực và chọn target đã tồn tại trong SLO. [Burn Rate Alerts](https://docs.datadoghq.com/service_level_objectives/burn_rate/)

Nhánh nhanh:

```text
burn_rate("<SLO_ID>").over("30d").long_window("1h").short_window("5m") > 14.4
```

Nhánh vừa:

```text
burn_rate("<SLO_ID>").over("30d").long_window("6h").short_window("30m") > 6
```

Nhánh chậm:

```text
burn_rate("<SLO_ID>").over("30d").long_window("24h").short_window("120m") > 3
```

Mỗi dòng mô tả một monitor riêng trong thiết kế này. Một query đã chứa cặp long/short; không cần tách thành hai monitor một cửa sổ rồi tự ghép AND để có hành vi cơ bản của native burn-rate alert. Cũng không ghép ba dòng bằng một chuỗi OR tùy ý rồi coi đó là query native hợp lệ.

Các query minh họa dùng toán tử `>` như mẫu trong tài liệu. Khi đối chiếu điểm đúng bằng threshold, kiểm tra điều kiện và giá trị chưa làm tròn trong cấu hình thực, tránh suy ra trạng thái từ một con số đã được làm tròn trên màn hình.

### Phân biệt scope của SLO và nhãn tổ chức alert

Trong thiết kế này, ba monitor cùng đánh giá overall của một SLO. Tag `service`, `env`, `team` và `alert_branch` trên monitor giúp tìm kiếm, sở hữu và định tuyến; chúng không tự thay bộ lọc dữ liệu của SLO được tham chiếu.

Nếu muốn bảo vệ một vùng cụ thể, cần chọn đúng phạm vi SLO hoặc nhóm mà tính năng alert đang đánh giá. Burn rate overall có thể bị chi phối bởi vùng lưu lượng lớn. Không suy luận mọi vùng đều tốt chỉ vì overall thấp; nên có dashboard thể hiện các nhóm quan trọng và xác định nhóm nào cần điều kiện bảo vệ riêng.

## 7. Điều chỉnh cửa sổ dựa trên hành vi vận hành

Tăng short window có thể làm tín hiệu gần đây bớt dao động, nhưng cũng khiến dữ liệu xấu còn ảnh hưởng lâu hơn sau khi khắc phục. Giảm short window giúp phản ánh thay đổi mới nhanh hơn, nhưng một cửa sổ ít sự kiện có thể trở nên rất nhạy với từng lỗi.

Đừng chỉnh một tham số mà không biết vấn đề đang cần giải quyết:

| Hiện tượng | Điều cần kiểm tra trước | Hướng đánh giá thiết kế |
|---|---|---|
| Nhánh nhanh báo vì một đợt lỗi ngắn đã kết thúc | Cả hai cửa sổ còn vượt ngưỡng không, dữ liệu đến trễ không? | Xem short window, độ trễ thu thập và bằng chứng sự cố |
| Suy giảm kéo dài nhưng không có alert | Burn rate có luôn dưới các ngưỡng đang đặt không? | Bổ sung nhánh ngưỡng thấp/cửa sổ dài nếu tác động cần xử lý |
| Alert phục hồi chậm | Short window có còn chứa nhiều phần không tốt không? | Xem độ dài short window và cách nguồn SLO ghi nhận phục hồi |
| Alert quá thường xuyên khi ít traffic | Mỗi cửa sổ có bao nhiêu sự kiện? | Đánh giá đơn vị SLI, mục tiêu và mức phản ứng |
| Mọi nhánh cùng kích hoạt | Sự cố có thỏa cả ba cặp điều kiện không? | Xem định tuyến và gom ngữ cảnh thông báo |

Nhánh nhanh không nhất thiết là ưu tiên cao nhất trong mọi sản phẩm. Một lỗi nội dung sai có thể nghiêm trọng dù chỉ ảnh hưởng ít request; một nhánh chậm của hành trình quan trọng có thể cần phản ứng ngay. Burn rate gắn mức không tốt với mục tiêu SLO; mức độ ảnh hưởng và hành động vẫn cần được đặt trong ngữ cảnh.

### Nhiều nhánh có thể phát hiện cùng một sự cố

Nếu burn rate giữ ở mức 30 đủ lâu trên mọi cửa sổ của ví dụ, cả ba nhánh đều có thể đạt điều kiện. Khi từng monitor có người nhận riêng, một sự cố có thể tạo nhiều thông báo.

Dùng cùng định danh SLO và dịch vụ trong thông báo để người trực nhận ra đây là các góc đánh giá của cùng một đối tượng. Quy định nhánh nào gọi trực, nhánh nào tạo công việc theo dõi; nếu hệ thống quản lý sự cố có khả năng gom thông báo, cấu hình và kiểm tra hành vi gom đó. Không giả định chỉ vì cùng SLO ID mà mọi tích hợp sẽ tự gộp thành một sự cố duy nhất.

## 8. Ít lưu lượng, mất dữ liệu và đơn vị SLO

### Một lỗi có thể tạo burn rate rất cao

Với mục tiêu 99,9%, giả sử một cửa sổ chỉ có 50 request và một request không tốt:

```text
e = 1/50 = 2%
BR = 0,02/0,001 = 20
```

Con số 20 đúng theo định nghĩa, nhưng cần đọc cùng 50 request và một lỗi. Thêm cửa sổ ngắn không làm biến mất vấn đề ít mẫu; nó thậm chí có thể chứa ít sự kiện hơn.

Các hướng thiết kế có thể xem xét gồm chọn SLI phản ánh đúng kết quả người dùng, đánh giá lại mục tiêu, dùng kiểm tra tổng hợp bổ sung và chọn mức phản ứng tương ứng. Nếu thêm điều kiện số mẫu tối thiểu bằng một cơ chế khác, phải đánh giá những lỗi hợp lệ sẽ bị bỏ qua khi dưới ngưỡng mẫu. Đừng thêm một điều kiện số lượng tùy tiện rồi cho rằng mọi sự cố ít traffic đều không đáng quan tâm.

Với zero request, tỷ lệ 0/0 không phải bằng chứng thành công. Cần phân biệt dịch vụ nhàn rỗi đúng dự kiến với đường vào bị hỏng hoặc telemetry ngừng gửi. Một phép kiểm tra từ bên ngoài hoặc tín hiệu heartbeat có thể cung cấp bằng chứng bổ sung, nhưng phải có hợp đồng đo và người xử lý riêng.

### Mất dữ liệu có thể làm tín hiệu trông tốt hơn thực tế

Cách SLO xử lý thiếu dữ liệu ảnh hưởng trực tiếp tới burn rate đầu vào. Metric-based SLO bỏ phần thiếu khỏi phép tính theo quy tắc sản phẩm; monitor-based phụ thuộc monitor nguồn; Time Slice tính missing data là uptime. [SLO Type Comparison](https://docs.datadoghq.com/service_level_objectives/guide/slo_types_comparison/)

Với Time Slice, đoạn thiếu vẫn có thể hiện màu xám trên timeline dù được tính uptime. [Time Slice SLOs](https://docs.datadoghq.com/service_level_objectives/time_slice/)

Do đó, một burn rate giảm khi Agent hoặc bộ phát metric mất kết nối không tự chứng minh dịch vụ đã phục hồi. Theo dõi độ trễ telemetry, số nguồn dự kiến đang báo và sự thay đổi bất thường của mẫu số. Khi điều tra, kiểm tra cả chất lượng đường thu thập lẫn kết quả người dùng.

### Với Time Slice, độ phân giải thời gian vẫn có ý nghĩa

Nếu SLO phân loại theo slice, phần không tốt đến từ các khoảng đã bị đánh giá không đạt. Một request lỗi không tự là một đơn vị downtime; một slice năm phút không tốt cũng không chứng minh mọi request trong năm phút đều lỗi.

Vì vậy, cùng ngưỡng burn rate nhưng hai SLO có loại SLI khác nhau vẫn có thể kích hoạt ở thời điểm khác nhau. Cần biết bad behavior của SLO nguồn là request, lần thử hay thời gian. Không dùng nhãn “availability” để suy ra đơn vị mà bỏ qua định nghĩa thực tế của SLI.

## 9. Thông báo phải nói rõ hai cửa sổ và việc cần làm

Một tin “SLO đỏ” chưa đủ để biết tình trạng hiện tại. Với burn-rate alert, thông tin tối thiểu nên gồm:

- Tên SLO, môi trường, phạm vi đánh giá và target đang dùng.
- Ngưỡng burn rate, cửa sổ dài và cửa sổ ngắn.
- Burn rate quan sát được của cả hai cửa sổ.
- Dashboard để xem lưu lượng, phần không tốt, nhóm bị ảnh hưởng và chất lượng telemetry.
- Runbook, người chịu trách nhiệm và cách đánh giá phục hồi.

Datadog hỗ trợ các template variable `{{long_window_burn_rate}}`, `{{short_window_burn_rate}}` cho burn-rate alert, và `{{timeframe}}` cho cửa sổ SLO. [SLO Alerts](https://docs.datadoghq.com/monitors/types/slo/)

Mẫu nội dung minh họa, cần thay các URL và thông tin sở hữu bằng giá trị thực của tổ chức:

```text
Checkout production — nhánh burn nhanh

Target window: {{timeframe}}
Điều kiện: burn rate của 1h và 5m cùng vượt 14.4.
Long-window burn rate: {{long_window_burn_rate}}
Short-window burn rate: {{short_window_burn_rate}}

Kiểm tra ngay:
1. Lưu lượng và số bad events có tăng hoặc giảm bất thường không?
2. Nhóm nào đang bị ảnh hưởng, và đường telemetry còn đầy đủ không?
3. Có thay đổi triển khai hoặc cấu hình gần thời điểm bắt đầu không?

Dashboard: <URL_DASHBOARD>
Runbook: <URL_RUNBOOK>
Owner: <NHOM_PHU_TRACH_CHECKOUT>
```

Không mô tả mẫu trên thành “đã dùng 2% ngân sách” nếu chỉ dựa vào ngưỡng 14,4 và cửa sổ một giờ. Cần phân biệt ý nghĩa lý thuyết dùng để thiết kế với số ngân sách thực tế đang hiển thị cho SLO.

### Trình tự điều tra khi nhận cảnh báo

**Xác nhận đối tượng và dữ liệu.** Mở đúng SLO, target window và nhánh monitor. Xem hai burn rate, mẫu số, phần không tốt và thời điểm metric mới nhất. Nếu chỉ có ảnh chụp một con số, chưa đủ để kết luận nguyên nhân.

**Xác định ảnh hưởng.** Tách theo vùng, tuyến API, phiên bản hoặc hành trình phù hợp với dữ liệu đang có. Phân biệt lỗi thực tế của người dùng với sai lệch do thay tag, mất nguồn hoặc đổi instrumentation.

**Đi theo bằng chứng nguyên nhân.** Từ thời gian và nhóm bị ảnh hưởng, tìm log lỗi và trace chậm tương ứng. Kiểm tra sự thay đổi ở các dependency và lần triển khai liên quan. Việc SLO phát hiện tác động không tự chỉ ra database, mạng hoặc code nào là nguyên nhân.

**Áp dụng biện pháp xử lý phù hợp.** Chọn hành động theo runbook và quyền vận hành thực tế của team. Ghi thời điểm hành động để đối chiếu với sự thay đổi của hai cửa sổ.

**Xác nhận phục hồi có đủ bằng chứng.** Kiểm tra tín hiệu người dùng và dữ liệu thu thập, rồi xem short window giảm và các nhánh còn lại. Giữ việc đánh giá ngân sách toàn kỳ tách khỏi việc một nhánh alert không còn đạt điều kiện.

## 10. Đối chiếu hành vi trước khi dùng để gọi người trực

Có thể dùng các tình huống dưới đây để giải thích cho team hành vi của nhánh nhanh target 99,9%, R = 14,4, long window một giờ và short window năm phút. Các số đều là dữ liệu minh họa và mỗi cửa sổ dùng đúng tổng request đủ điều kiện của nó.

| Tình huống | Dữ liệu 1h: bad/total | BR 1h | Dữ liệu 5m: bad/total | BR 5m | Kết quả AND của nhánh nhanh |
|---|---:|---:|---:|---:|---|
| Hoạt động dưới mức cho phép | 50/100.000 | 0,5 | 2/10.000 | 0,2 | Không đạt |
| Đỉnh gần đây, chưa đủ ở cửa sổ dài | 200/100.000 | 2 | 100/5.000 | 20 | Không đạt |
| Suy giảm còn diễn ra | 2.000/100.000 | 20 | 250/10.000 | 25 | Đạt |
| Lỗi cũ còn nhiều, hiện đã giảm | 1.800/100.000 | 18 | 10/10.000 | 1 | Không đạt |
| Một lỗi trên lưu lượng rất thấp | 1/50 | 20 | 1/5 | 200 | Đạt |

Hàng cuối giúp team thảo luận về tính phù hợp của mục tiêu và cách phản ứng. Nó không phải lỗi số học cần được “sửa” bằng cách giảm giá trị hiển thị. Cả hai cửa sổ thực sự vượt ngưỡng theo quần thể đã chọn.

Ngoài đối chiếu điều kiện, khi triển khai thực tế cần quan sát một số đường đi:

- Một sự cố mới đủ lớn có được phát hiện với độ trễ chấp nhận được không?
- Khi hết lỗi, nhánh nhanh còn giữ điều kiện bao lâu do dữ liệu trong short window?
- Suy giảm dưới ngưỡng nhanh nhưng kéo dài có được nhánh vừa hoặc chậm nhận ra không?
- Mất telemetry có được nhận biết bằng tín hiệu bổ sung, hay bị hiểu thành phục hồi?
- Khi nhiều nhánh cùng đạt, thông báo có đến đúng người và có bị trùng ngữ cảnh không?

Đây là các câu hỏi về phép đo và phản ứng. Việc bản xem trước có dữ liệu hoặc kênh thông báo nhận được một tin thử chưa chứng minh toàn bộ logic SLO, cửa sổ và quy trình xử lý đều đúng.

## 11. Ghi lại hợp đồng để người khác duy trì được

Với bộ monitor minh họa, một bản mô tả thiết kế có thể là:

```yaml
slo: checkout_availability_prod
sli_unit: eligible_request
slo_target_percent: 99.9
slo_target_window: 30d
scope: overall_cua_cung_mot_slo
branches:
  fast:
    long_window: 1h
    short_window: 5m
    burn_rate_threshold: 14.4
    response: xu_ly_khan_neu_tac_dong_dang_dien_ra
  medium:
    long_window: 6h
    short_window: 30m
    burn_rate_threshold: 6
    response: danh_gia_tac_dong_va_uu_tien_xu_ly
  slow:
    long_window: 24h
    short_window: 120m
    burn_rate_threshold: 3
    response: tao_viec_theo_doi_theo_chinh_sach_team
within_branch_logic: long_AND_short
across_branches: moi_nhanh_co_the_phat_hien_doc_lap
owner: nhom_checkout
```

Khối trên là tài liệu thiết kế, không phải payload API hoặc file cấu hình Datadog để áp dụng trực tiếp. Các mức phản ứng cần được thống nhất với người trực trước khi sử dụng thật.

Khi thay target, định nghĩa bad event, phạm vi tag hoặc loại SLO, xem lại các ngưỡng và ý nghĩa thông báo. Thay target sẽ đổi hệ số chuẩn hóa burn rate; thay mẫu số sẽ đổi quần thể đang được bảo vệ. Ghi ngày và lý do thay đổi để việc so sánh lịch sử không nhầm thay đổi phép đo với thay đổi chất lượng phục vụ.

Người nhận bàn giao cần tìm được đúng SLO, hiểu AND của từng cặp, biết nhánh nào yêu cầu hành động nào và có đường đi từ cảnh báo đến dữ liệu điều tra. Một ngưỡng chỉ có giá trị vận hành khi team có thể giải thích vì sao nó báo, bằng chứng nào chứng minh ảnh hưởng còn diễn ra và hành động nào sẽ giúp người dùng phục hồi trải nghiệm.