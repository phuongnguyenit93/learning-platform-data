# Tính error budget và tốc độ tiêu thụ ngân sách lỗi

Một SLO còn đạt mục tiêu vẫn có thể đang bị đe dọa bởi lỗi tăng nhanh trong vài phút gần đây. Ngược lại, một cửa sổ còn ít error budget chưa chắc đang gặp incident mới. Cần đọc cả lượng lỗi đã tích lũy và tốc độ lỗi gần đây để quyết định phản ứng phù hợp.

Bài học thuộc chương **SLO và error budget**, hướng dẫn tính ngân sách lỗi, phần đã dùng/còn lại và burn rate trong Datadog. Các số liệu, target, query và tình huống dưới đây là tự dựng cho lab. Nội dung không tự chạy query/API, tạo SLO monitor, thay chính sách hoặc gửi thông báo thật.

## 1. Chốt target, đơn vị và cửa sổ trước khi tính

Gọi target dạng phân số là `p`, với `0 < p < 1`. Lượng không đạt được phép theo target là:

```text
e = 1 - p
```

Ví dụ:

| Target | p | e | Tỷ lệ bad tương ứng |
|---|---:|---:|---:|
| 99% | 0,99 | 0,01 | 1% |
| 99,9% | 0,999 | 0,001 | 0,1% |
| 99,95% | 0,9995 | 0,0005 | 0,05% |

`e` là tỷ lệ cho phép, chưa phải số request hoặc số phút. Muốn biết lượng budget, phải xác định đơn vị SLI và population trong cửa sổ W.

| Mô hình đo | Total có thể là | Bad có thể là |
|---|---|---|
| Theo event | Request/transaction/job hợp lệ | Event không đạt điều kiện good |
| Theo thời gian | Phút hoặc time slice được tính | Phần thời gian/slice bị phân loại xấu |

Không đổi một event budget thành số phút cố định nếu chưa có mô hình traffic phù hợp. Một lỗi trong giờ cao điểm có thể ảnh hưởng nhiều request hơn cùng khoảng lỗi trong giờ ít traffic.

Datadog định nghĩa error budget từ phần bù của target và hiển thị trạng thái/budget theo target cùng timeframe; xem [Service Level Objectives](https://docs.datadoghq.com/service_level_objectives/#key-terminology). Khi đọc dashboard, luôn ghi rõ đang xét SLO, group và cửa sổ nào.

## 2. Tính budget theo số event

Trong một tập event hợp lệ của cửa sổ W:

```text
N = total events.
G = good events.
B = bad events = N - G, nếu good/bad chia hết population.
SLI = G / N, khi N > 0.

E = e × N                 : lượng bad cho phép theo tập này.
H = E - B                 : phần còn lại theo đơn vị event.
Consumed = B / E          : phần budget đã dùng.
Remaining = (E - B) / E   : phần budget còn lại.
```

Nhân Consumed/Remaining với 100 để biểu diễn phần trăm. Ví dụ tự dựng cho target 99,9%:

| Đại lượng | Giá trị |
|---|---:|
| Total N | 2.000.000 |
| Bad B | 1.600 |
| Good G | 1.998.400 |
| SLI | 99,92% |
| Budget E = 0,001 × N | 2.000 |
| Headroom H | 400 event |
| Consumed | 80% budget |
| Remaining | 20% budget |

99,92% là phần good trong toàn bộ event. 20% là phần ngân sách lỗi còn lại so với lượng bad được phép. Hai phần trăm dùng mẫu số khác nhau.

Nếu metric là nguồn đã được lấy mẫu hoặc biến đổi từ rate, cần hiểu số đếm đại diện điều gì và giới hạn của nó. Đặt tên biến là “request” không tự bảo đảm đã quan sát đầy đủ mọi request của người dùng.

Một điều kiện quan trọng là G và B cùng population, scope và cách gắn timestamp. Nếu numerator và denominator lệch service/environment, phép tính budget vẫn ra số nhưng không còn đúng mục tiêu cần bảo vệ.

## 3. Tính budget theo thời gian

Với mô hình thời gian, dùng đơn vị nhất quán thay cho số event. Ví dụ lab giả định toàn bộ 30 ngày đều đủ điều kiện được tính, không missing data và không loại trừ:

```text
W = 30 × 24 × 60 = 43.200 phút.
Target = 99,95% → e = 0,0005.
Budget E = 43.200 × 0,0005 = 21,6 phút xấu.

Nếu đã có 12 phút xấu:
Consumed = 12 / 21,6 × 100% ≈ 55,56%.
Remaining = (21,6 - 12) / 21,6 × 100% ≈ 44,44%.
```

Đây là mô hình tính tay theo các giả định đã nêu, không khẳng định Datadog luôn đo chính xác tới mọi phần lẻ của phút. Loại SLO, độ phân giải, groups, missing data và corrections có thể làm cách xác định thời gian được tính khác nhau.

Đối với event-based SLO, cùng target 99,95% không có nghĩa luôn được phép lỗi 21,6 phút. Chẳng hạn service xử lý hầu hết request vào một giờ nhất định; một phút lỗi trong giờ đó có thể dùng phần lớn event budget.

Khi bàn giao kết quả, viết rõ “bad events”, “bad minutes” hoặc đơn vị đã xác định. Dùng chung chữ “lỗi” cho cả request và phút dễ dẫn tới phép quy đổi không đúng.

## 4. Consumed và remaining có thể vượt các mốc quen thuộc

Dùng target 99,9% và một triệu event hợp lệ, budget là 1.000 bad events. Khi đó:

| Bad events | SLI | Consumed | Remaining |
|---:|---:|---:|---:|
| 0 | 100% | 0% | 100% |
| 500 | 99,95% | 50% | 50% |
| 1.000 | 99,9% | 100% | 0% |
| 1.500 | 99,85% | 150% | -50% |
| 2.000 | 99,8% | 200% | -100% |

Consumed 150% không có nghĩa 150% request bị lỗi. Nó có nghĩa lượng bad bằng 1,5 lần budget cho phép theo tập và target đó. Remaining âm mô tả phần vượt budget, không cần ép về 0 rồi mất thông tin.

Từ SLI dạng phần trăm `s` và target phần trăm `t`:

```text
Remaining (%) = 100 × (s - t) / (100 - t).
Consumed (%) = 100 × (100 - s) / (100 - t).
```

Đối chiếu công thức remaining Datadog tại [Service Level Objectives — Configuration](https://docs.datadoghq.com/service_level_objectives/#configuration).

Khi dùng số được làm tròn trên giao diện để tự tính, có thể có sai lệch so với counts/giá trị chưa làm tròn. Một SLI hiển thị rất gần target không đủ để biết chính xác còn bao nhiêu budget; cần đọc độ chính xác và giá trị nguồn phù hợp.

Target 100% làm `e = 0`, không còn mẫu số budget khác 0 để dùng các công thức này. Datadog yêu cầu target dưới 100% để dùng lợi ích của error budget và alert budget phù hợp; không tự quy burn rate của target 100% thành một số hữu hạn.

## 5. Burn rate là một tỷ số, không phải phần trăm đã dùng

Chọn một cửa sổ gần đây w có total và bad hợp lệ. Gọi:

```text
q_w = B_w / N_w           : error ratio quan sát trong w.
r_w = q_w / e             : burn rate của w.
```

`r_w` không có đơn vị. Nó so tỷ lệ xấu hiện tại với tỷ lệ xấu được phép theo target. Ý nghĩa chuẩn hóa này được trình bày trong [Google SRE Workbook — Alerting on SLOs](https://sre.google/workbook/alerting-on-slos/).

Ví dụ tự dựng, target 99,9% cho `e = 0,001`; trong một giờ có 20.000 request hợp lệ, 300 bad:

```text
q_1h = 300 / 20.000 = 0,015 = 1,5%.
r_1h = 0,015 / 0,001 = 15.
```

Burn rate 15 nghĩa là error ratio của giờ đó gấp 15 lần tỷ lệ cho phép. Nó không có nghĩa đã dùng 15% budget, cũng không có nghĩa 15 request lỗi mỗi giây.

Có thể cùng lúc có remaining 20% trên 30 ngày và burn rate 15 trong một giờ. Một đại lượng nhìn lượng đã tích lũy trong cửa sổ SLO; đại lượng kia nhìn tốc độ tương đối trong cửa sổ gần đây.

Nếu tính burn rate trên chính toàn bộ tập W tại cùng snapshot:

```text
r_W = (B_W / N_W) / e = B_W / E_W.
```

Nó bằng consumed ở dạng phân số của chính tập W. Ví dụ consumed 80% cho `r_W = 0,8`, trong khi `r_1h` có thể là 15. Phải ghi cửa sổ trên mỗi số burn rate để không nhầm hai kết quả này.

## 6. Đọc burn rate trong context target

Với target 99,9%, các error ratio tự dựng có nghĩa:

| Error ratio q trong cửa sổ đo | Burn rate r | Cách đọc |
|---:|---:|---|
| 0% | 0 | Không có bad event trong tập đã quan sát |
| 0,05% | 0,5 | Error ratio bằng nửa mức cho phép |
| 0,1% | 1 | Error ratio bằng mức cho phép theo target |
| 0,5% | 5 | Error ratio gấp 5 lần mức cho phép |
| 1% | 10 | Error ratio gấp 10 lần mức cho phép |

`r < 1` không có nghĩa incident không quan trọng, và `r = 0` không bảo đảm tương lai không có lỗi. Nó chỉ mô tả tập dữ liệu, scope và thời gian đã đo.

Cùng error ratio 0,5% cho kết quả khác theo target:

| Target | e | r khi q = 0,5% |
|---|---:|---:|
| 99% | 0,01 | 0,5 |
| 99,5% | 0,005 | 1 |
| 99,9% | 0,001 | 5 |

Vì vậy, không so raw burn rate giữa các SLO rồi suy trực tiếp service nào có nhiều request lỗi hơn hoặc tác động lớn hơn. Cần biết target, volume, population và mức quan trọng của hành trình bị ảnh hưởng.

## 7. Kiểm tra giới hạn burn rate có thể xảy ra

Nếu bad là tập con hợp lệ của total, error ratio không lớn hơn 1. Từ `r = q/e` suy ra:

```text
r_max = 1 / e = 1 / (1 - p).
```

Ví dụ tính tay:

| Target | Burn rate tối đa khi toàn bộ event đều bad |
|---|---:|
| 90% | 10 |
| 99% | 100 |
| 99,9% | 1.000 |
| 99,95% | 2.000 |

Một threshold 14,4 không khả thi cho target 90% vì vượt giới hạn 10. Datadog chặn threshold vượt mức tối đa theo target; xem [Burn Rate Alerts — Maximum burn rate values](https://docs.datadoghq.com/service_level_objectives/burn_rate/#maximum-burn-rate-values).

Điều đó cũng cho thấy không thể copy một bộ threshold từ SLO này sang SLO khác mà bỏ qua target. Khi cấu hình, cần đối chiếu cả operator, giá trị biên và query thực được lưu; bài tính r_max chỉ xác định miền giá trị của burn rate.

Nếu dữ liệu tự tính cho ra q lớn hơn 1, vấn đề nằm ở semantics/counts/scope hoặc dữ liệu, không phải service có hơn 100% request lỗi theo cùng population. Điều tra trước khi dùng giá trị đó vào budget hoặc alert.

## 8. Ước lượng thời gian cạn budget và các giả định

Một quan hệ thường dùng để hiểu mức độ nghiêm trọng là:

```text
Thời gian tiêu thụ toàn bộ một budget chuẩn ≈ W / r.
```

Ví dụ mô hình lý tưởng W = 30 ngày, r = 10 giữ ổn định cho ra 3 ngày. Đây là mô hình chuẩn hóa tốc độ theo target được giải thích trong [Google SRE Workbook — Alerting on SLOs](https://sre.google/workbook/alerting-on-slos/).

Nó không tự là đồng hồ đếm ngược chính xác cho budget hiện còn lại. Trong mô hình cộng dồn trên một lượng budget cố định, nếu chỉ còn phần f và tốc độ quy đổi giữ nguyên, có thể ước lượng:

```text
Thời gian còn lại ước lượng ≈ f × W / r.
```

Chẳng hạn f = 0,2, W = 30 ngày, r = 10 cho `0,2 × 30 / 10 = 0,6 ngày`, tức 14,4 giờ. Chỉ nên dùng con số này kèm giả định của mô hình.

Các yếu tố làm thực tế khác dự báo gồm:

- Traffic tương lai khác lượng đang dùng để quy đổi tốc độ.
- Event cũ, gồm bad events, rời rolling window.
- Lỗi được khắc phục hoặc thay đổi mức độ trong thời gian tới.
- Scope, group, contract hoặc corrections thay đổi.
- Dữ liệu gần đây thiếu hoặc đến trễ.

Với metric-based SLO, mẫu số và lượng bad được phép thay đổi cùng số event. Với rolling SLO, cả thành phần vào và ra cửa sổ đều ảnh hưởng kết quả. Vì vậy, đừng thông báo “chắc chắn cạn trong 14,4 giờ” chỉ từ remaining và một giá trị burn rate.

Nếu budget đã âm, không diễn giải công thức trên thành thời gian âm tới một sự kiện tương lai. Nó đã vượt mục tiêu của tập đang xét; cần đánh giá lỗi hiện tại và cách phục hồi mức đo theo cửa sổ.

## 9. Từ burn rate tới phần budget của một cửa sổ

Để chọn threshold, thường dùng mô hình tiêu thụ lý thuyết:

```text
c_theory = r × w / W
r = c_theory × W / w
```

Trong đó c là phần budget dạng phân số; w và W phải cùng đơn vị. Ví dụ tính tay W = 30 ngày = 720 giờ, w = 1 giờ, c = 0,02:

```text
r = 0,02 × 720 / 1 = 14,4.
```

Nó giải thích ý tưởng “2% budget lý thuyết trong một giờ”. Datadog nhấn mạnh với metric-based SLO đây là phép ngoại suy volume của cửa sổ gần đây ra toàn kỳ; traffic biến đổi khiến phần tiêu thụ thực không nhất thiết bằng con số lý thuyết. Xem [Burn Rate Alerts — Theoretical error budget consumption](https://docs.datadoghq.com/service_level_objectives/burn_rate/#approach-2-theoretical-error-budget-consumption).

Có thể tự suy ra quan hệ theo số event tại cùng snapshot, nếu w nằm trong W và contract nhất quán:

```text
C_w = B_w / (e × N_W)
    = r_w × N_w / N_W.
```

`C_w` là phần đóng góp của bad events thuộc w so với budget toàn W đang xét. Nó không tự là mức thay đổi của phần trăm consumed từ một thời điểm trước đó, vì mẫu số và event rời cửa sổ có thể đã đổi.

Giữ r = 14,4 nhưng thay tỷ trọng traffic cho các ví dụ tự dựng:

| Tỷ trọng N_w / N_W | C_w theo event |
|---:|---:|
| 1/720 | 2% budget |
| 0,1% | 1,44% budget |
| 1% | 14,4% budget |

Cùng một giờ và cùng burn rate có thể tương ứng lượng budget rất khác khi giờ đó chiếm tỷ trọng request khác nhau. Quan hệ theo thời gian chỉ khớp phép đếm event khi tỷ trọng volume phù hợp với tỷ trọng thời gian trong mô hình.

Không cộng phần tiêu thụ của cửa sổ 5 phút và một giờ nếu chúng chồng lặp rồi coi là hai khoản độc lập. Các bad events trong 5 phút có thể đã nằm trong số của một giờ.

## 10. Mẫu số thay đổi làm headroom thay đổi

Dùng lại snapshot lab có N = 2.000.000, B = 1.600, target 99,9%. Budget E = 2.000 và headroom H = 400 event.

Để thấy ảnh hưởng của mẫu số, so tập này với một tập lớn hơn bằng cách thêm 10.000 event, trong đó 100 bad, không bỏ event cũ trong phép tính tự dựng này:

```text
N mới = 2.010.000.
B mới = 1.700.
E mới = 0,001 × 2.010.000 = 2.010.
H mới = 2.010 - 1.700 = 310.
Consumed mới = 1.700 / 2.010 × 100% ≈ 84,58%.
Remaining mới ≈ 15,42%.
```

Headroom giảm 90, không phải 100, vì lượng event được thêm cũng làm E tăng 10. Đây là so sánh hai tập số đếm; không phải dự báo mọi rolling window sẽ tiến triển đúng như vậy.

Một ví dụ rolling khác dùng target 99%:

| Snapshot | Total | Bad | Budget | Remaining |
|---|---:|---:|---:|---:|
| Ban đầu | 1.000 | 10 | 10 | 0% |
| Sau khi 100 event cũ có 5 bad rời đi, 100 event mới đều good đi vào | 1.000 | 5 | 10 | 50% |

Budget remaining tăng vì thành phần cửa sổ đổi. Không thể chỉ nhìn đường budget đi lên rồi kết luận nguồn lỗi đã được khắc phục hoặc người trực vừa xử lý thành công.

Nếu dùng kỳ cố định theo lịch trong báo cáo riêng, ghi rõ đó là mô hình nào và lượng total thực/ước tính được xác định ra sao. Không trộn bộ đếm của kỳ lịch với remaining của rolling window hiện tại mà không giải thích.

## 11. Long window và short window trả lời hai câu hỏi

Một cửa sổ dài cho biết lỗi có đủ đáng kể trong khoảng dài hơn hay không; cửa sổ ngắn giúp nhận biết mức lỗi gần đây còn cao. Mô hình multiwindow thường ghép hai điều kiện bằng AND, như được thảo luận trong [Google SRE Workbook — Alerting on SLOs](https://sre.google/workbook/alerting-on-slos/).

Ví dụ lab dùng long window 1 giờ, short window 5 phút và điều kiện lớn hơn 14,4:

```text
r_1h > 14,4 AND r_5m > 14,4.
```

| r_1h | r_5m | Hai điều kiện trong mô hình trên |
|---:|---:|---|
| 16 | 18 | Đều đúng |
| 16 | 2 | Long còn cao, short đã thấp; AND không đúng |
| 2 | 18 | Spike gần đây nhưng long chưa vượt; AND không đúng |
| 0 | 0 | Không vượt trên dữ liệu hợp lệ đã xét |

Đây là logic minh họa với số có nghĩa, không mô tả cách mọi loại monitor xử lý query rỗng. Khi một cửa sổ không đủ dữ liệu, cần đọc trạng thái/cơ chế thực của monitor, không tự thay bằng r = 0.

Long window một giờ không có nghĩa mọi phút trong giờ đó phải vượt threshold hoặc phải chờ đủ một giờ kể từ khi lỗi bắt đầu. Đó là cửa sổ dùng để tính tỷ lệ quan sát. Thời gian phát hiện còn phụ thuộc mức lỗi, traffic, dữ liệu và evaluation.

Chọn thêm điều kiện hoặc cửa sổ là một trade-off: có thể giảm thông báo do dao động nhưng cũng bỏ sót tình huống ngắn hoặc trễ phát hiện. Cần so các ca cần hành động, không chỉ chọn bộ tham số làm số thông báo thấp nhất.

## 12. Đọc hai dạng SLO alert trong Datadog

Datadog phân biệt error budget alert dựa trên lượng đã tiêu thụ và burn rate alert dựa trên tốc độ gần đây. Các loại SLO được hỗ trợ có điều kiện riêng, gồm metric-based, time slice và monitor-based được tạo từ các Metric Monitor types tương ứng; xem [SLO Alerts](https://docs.datadoghq.com/monitors/types/slo/).

Ví dụ query minh họa, chưa chạy:

```text
error_budget("SLO_ID_LAB").over("30d") > 75
```

Nó xét **budget consumed**, không phải remaining. 75% consumed tương ứng 25% remaining trong cùng phép tính, không phải 75% request lỗi. Xem [Error Budget Alerts](https://docs.datadoghq.com/service_level_objectives/error_budget/).

Ví dụ burn rate:

```text
burn_rate("SLO_ID_LAB").over("30d").long_window("1h").short_window("5m") > 14.4
```

Đối chiếu cú pháp tại [Burn Rate Alerts — API and Terraform](https://docs.datadoghq.com/service_level_objectives/burn_rate/#api-and-terraform). `SLO_ID_LAB` là placeholder cần thay bằng ID đúng; `.over("30d")` chọn timeframe/target SLO, khác hai cửa sổ quan sát 1h và 5m.

Query không phải cấu hình monitor hoàn chỉnh. Cần chọn SLO hợp lệ, threshold, nội dung và recipient theo môi trường thực. Không tự gửi test notification chỉ để kiểm tra phép tính tay.

Với groups, đừng suy khả năng alert từ việc một hàng group được hiển thị. Tài liệu hiện cho phép metric-based burn rate alert theo group hoặc tổng, trong khi error budget alert của metric-based SLO dựa trên tổng; cần đối chiếu loại alert thực đang dùng.

Một SLO có thể vẫn đạt trên 30 ngày nhưng burn rate alert đã đúng vì lỗi gần đây tăng nhanh. Ngược lại, consumed còn cao từ incident cũ trong khi burn rate gần đây thấp. Hai dạng alert bổ sung thông tin, không phải hai tên khác nhau của cùng một điều kiện.

## 13. Đọc biểu đồ với đúng measure và thời gian

Một chart “burn rate” trên dashboard chưa chắc dùng cùng khoảng quan sát với burn rate monitor. Tương tự, một điểm SLO status trên timeseries không tự là SLI rolling 30 ngày tại mọi cách cấu hình.

Datadog SLO data source nêu các điểm timeseries dựa trên rollup của widget, không mặc định theo rolling period của SLO. Cần đọc measure, target/timeframe và group đang hiển thị; xem [Graph historical SLO data on Dashboards](https://docs.datadoghq.com/dashboards/guide/slo_data_source/).

Trước khi đối chiếu hai con số, kiểm tra:

| Thành phần | Câu hỏi |
|---|---|
| SLO/target | Có đúng cùng ID và target cần xét không? |
| Cửa sổ SLO | Đang đọc 7d, 30d hay timeframe nào? |
| Khoảng quan sát burn | Một bucket chart, một giờ, 5 phút hay toàn range? |
| Group/filter | Tổng service hay một group/đường request cụ thể? |
| Measure | SLI, budget remaining, consumed hay burn rate? |
| Correction | Các kết quả có áp cùng correction không? |
| Mốc dữ liệu | Có dữ liệu tới trễ, lần cập nhật hoặc mức làm tròn khác nhau không? |

Nếu một chart cho r = 20 trong bucket gần đây còn SLO tổng có r_W = 0,6, đó có thể là kết quả đúng của hai cửa sổ khác nhau. Chưa cần sửa công thức chỉ vì con số không bằng nhau.

Để người đọc nhận biết nhanh, có thể đặt nhãn rõ: “Remaining — target 99,9%, 30d” và “Burn rate — observed 1h”. Nhãn không thay cấu hình query nhưng giúp giảm nhầm đơn vị khi thảo luận sự cố.

Một dashboard có ích nên đi cùng số đếm/độ phủ và đường điều tra metrics, logs, traces theo quyền phù hợp. Không chỉ hiển thị hai con số budget/burn mà bỏ mất context service, environment và thời điểm.

## 14. Traffic thấp làm burn rate nhảy theo từng event

Với target 99,9%, một bad event có ý nghĩa khác theo mẫu số của cửa sổ. Ví dụ tự dựng:

| Total N_w | Bad B_w | Error ratio | Burn rate |
|---:|---:|---:|---:|
| 1 | 1 | 100% | 1.000 |
| 10 | 1 | 10% | 100 |
| 10.000 | 1 | 0,01% | 0,1 |

Các phép tính đều đúng trên tập đã đếm. Burn rate cao do ít request không tự làm ca đó thành false positive. Nếu request duy nhất là một giao dịch quan trọng, thất bại của nó có thể vẫn cần người xử lý.

Mặt khác, một tỷ lệ từ một hoặc vài request có biến động lớn và có thể không đại diện cho toàn bộ service trong tương lai. Cần trình bày sample size, loại request và mục tiêu phản ứng, thay vì chỉ dùng mức r để xếp severity.

Các lựa chọn như tăng cửa sổ hoặc thêm volume condition có trade-off. Cửa sổ dài có thể ổn định hơn nhưng trễ phát hiện; volume condition có thể chặn cảnh báo đúng của đường ít traffic. Nếu dùng, ghi rõ phần mục tiêu bị giới hạn và kiểm tra các ca quan trọng bị loại.

Khi `N_w = 0`, công thức `B_w/N_w` không xác định. Không đặt r = 0 chỉ để cho ra màu xanh. Phân biệt không traffic đã xác nhận, thiếu telemetry và query lọc sai; sau đó đọc hành vi monitor/SLO thực ở môi trường đang dùng.

## 15. Độ phủ dữ liệu là điều kiện của mọi phép tính

Budget và burn rate dùng counts hoặc thời gian được hệ thống quan sát. Nếu dữ liệu bị thiếu theo hướng thiên lệch, phép chia vẫn có thể hợp lệ về số học nhưng sai về trải nghiệm cần đo.

Ví dụ tự dựng, trong một cửa sổ có 10.000 request thực, 200 bad. Nếu chỉ 20 bad tới nguồn metric còn good được giữ đủ:

```text
Theo tập thực giả định:
Bad ratio = 200 / 10.000 = 2%.
Với target 99,9% → burn rate = 20.

Theo tập quan sát bị thiếu:
Good = 9.800; Bad = 20; Total = 9.820.
Bad ratio ≈ 0,2037%.
Burn rate quan sát ≈ 2,037.
```

Lỗi thu thập đã làm mức burn nhìn nhẹ đi. Tăng threshold không chữa được đoạn dữ liệu mất.

Cần xác minh tối thiểu:

- Good, bad và total thuộc cùng service/environment/population.
- Metric type, đơn vị và cách cộng count đúng contract.
- Sampling, duplicate và đường lỗi như timeout được xử lý rõ.
- Group/tag không làm một nguồn bị loại khỏi mẫu số ngoài ý muốn.
- Freshness và dữ liệu tới muộn được đặt trong context evaluation.
- Những khoảng không đủ quan sát được thể hiện trong báo cáo.

SLO status corrections cũng có thể thay tập được tính. Với metric-based SLO, good/bad events trong khoảng correction được loại theo cơ chế của sản phẩm; xem [SLO status corrections](https://docs.datadoghq.com/service_level_objectives/#slo-status-corrections). Khi so budget trước/sau hoặc hai chart, ghi rõ correction đang áp dụng.

Không dùng correction để che incident ngoài quy ước đã thống nhất hoặc coi việc số budget đẹp lên là bằng chứng nguồn lỗi đã hết. Một thay đổi phép đo và một cải thiện reliability là hai loại thay đổi cần ghi rõ bằng chứng tương ứng.

## 16. Dùng budget và burn rate để chọn việc cần điều tra

Hai đại lượng phối hợp giúp định hướng, nhưng hành động còn phụ thuộc tác động, độ phủ và quy trình của đội. Bảng sau là gợi ý phân tích trong lab, không phải chính sách tự động của Datadog:

| Budget remaining | Burn gần đây | Câu hỏi cần ưu tiên |
|---|---|---|
| Còn nhiều | Cao | Có incident mới đang tăng nhanh dù cửa sổ dài vẫn đạt không? |
| Còn ít hoặc âm | Thấp | Tác động hiện tại đã giảm hay chỉ thiếu dữ liệu; có cần theo dõi phục hồi và xử lý nguyên nhân cũ không? |
| Còn ít hoặc âm | Cao | Đang tiếp tục có bad behavior; ai cần tiếp quản và bằng chứng ảnh hưởng là gì? |
| Còn nhiều | Thấp | Số liệu có coverage tốt và mục tiêu vẫn phù hợp không? |

“Cao”, “thấp”, “còn ít” cần được định nghĩa theo target, cửa sổ, mức quan trọng và thời hạn phản ứng của đội. Không mặc định một bộ threshold lab là tiêu chuẩn cho mọi production service.

Thông báo nên giúp người trực biết SLO nào, population nào, target/timeframe nào và burn được đo trên cửa sổ nào. Nếu còn 20% budget mà r_1h = 15, ghi đúng hai đơn vị; tránh câu mơ hồ “SLO lỗi 15%”.

Từ đó mở dashboard/log/trace để xác minh endpoint, region hoặc thay đổi hệ thống liên quan. Tỷ lệ budget không tự chỉ ra root cause; nhiều nguyên nhân khác nhau có thể cùng tăng bad events.

Error budget là công cụ reliability, không phải khoản tiền chi phí thu thập và không tự là quyền gây lỗi cho khách hàng. Chính sách rollout, ưu tiên xử lý hoặc tạm dừng công việc phải được đội thống nhất với bối cảnh business, không suy ra chỉ bằng một công thức.

Khi một tình huống đã được tiếp nhận, cần tiếp tục theo dõi dữ liệu và kết quả giảm lỗi. Đóng Page/incident hay monitor recovery có semantics riêng; không gọi đó là “budget đã phục hồi” nếu số đo cửa sổ vẫn còn âm hoặc đang thay đổi do event cũ rời đi.

## 17. Những nhầm lẫn cần tránh khi báo cáo

| Nhận định dễ sai | Cách đọc phù hợp hơn |
|---|---|
| “Target 99,9% nên e = 0,1” | Dạng phân số e = 0,001; 0,1% là dạng phần trăm |
| “Consumed 80% nghĩa là 80% request lỗi” | Mẫu số là budget cho phép, không phải total request |
| “Burn rate 10 nghĩa là đã dùng 10% budget” | r là tỷ số error ratio / allowed error ratio trong cửa sổ đo |
| “Remaining âm thì dữ liệu không hợp lệ” | Nó có thể phản ánh lượng bad đã vượt budget |
| “r < 1 hoàn lại các bad event cũ” | Tỷ lệ mới thấp không xóa lịch sử; cửa sổ/total tiếp tục quyết định kết quả |
| “W/r là thời gian chắc chắn còn lại” | Cần giả định full budget, traffic/tốc độ và cơ chế cửa sổ |
| “14,4 trong một giờ luôn đúng 2% budget thật” | Với metric-based SLO, tỷ trọng event quyết định lượng đóng góp thực |
| “Không có request thì r = 0” | Mẫu số 0 cần được phân biệt với dữ liệu hợp lệ không có bad |
| “SLO còn đạt nên không cần burn rate alert” | Lỗi gần đây có thể tăng nhanh trước khi phá target toàn cửa sổ |
| “ALERT burn rate phải đợi đủ long window kể từ khi lỗi bắt đầu” | Long window là phạm vi tính toán, không đồng nhất với một bộ đếm thời gian chờ |
| “Hai cửa sổ cùng vượt thì cộng hai khoản budget” | Chúng có thể chồng lặp cùng bad events |
| “Biểu đồ budget đi lên chứng minh đã sửa lỗi” | Có thể do traffic, event hết hạn, filter hoặc correction thay đổi |

Trong các phép chia, giữ dạng phân số/phần trăm nhất quán. Ví dụ `1% / 0,1% = 10` đúng, cũng như `0,01 / 0,001 = 10`; chia `1 / 0,001` là trộn hai dạng biểu diễn khác nhau.

## 18. Bài thực hành tính budget và hai cửa sổ burn

Dùng hoàn toàn dữ liệu tự dựng sau:

```text
SLO target: 99,9%.
Cửa sổ SLO W: 30 ngày.
Total toàn W: 1.000.000 request hợp lệ.
Bad toàn W: 600.

Cửa sổ long wL: 1 giờ, nằm trong W.
Total long: 10.000; Bad long: 200.

Cửa sổ short wS: 5 phút, nằm trong long.
Total short: 2.000; Bad short: 60.
```

### Tính kết quả toàn cửa sổ

```text
e = 1 - 0,999 = 0,001.
E_W = 0,001 × 1.000.000 = 1.000 bad events.
SLI_W = (1.000.000 - 600) / 1.000.000 × 100% = 99,94%.
Consumed_W = 600 / 1.000 × 100% = 60%.
Remaining_W = 40%.
r_W = (600 / 1.000.000) / 0,001 = 0,6.
```

### Tính burn gần đây

```text
q_L = 200 / 10.000 = 0,02 → r_L = 20.
q_S = 60 / 2.000 = 0,03 → r_S = 30.
```

Nếu mô hình lab dùng `r_L > 14,4 AND r_S > 14,4`, cả hai điều kiện đều đúng. Việc SLI toàn W đạt 99,94% không mâu thuẫn với tín hiệu burn cao trong dữ liệu gần đây.

### So tiêu thụ lý thuyết với đóng góp theo event

```text
Theo tỷ trọng thời gian của mô hình lý thuyết:
c_theory = 20 × 1 / 720 ≈ 0,02778 = 2,78% budget.

Đóng góp bad của long window theo snapshot counts:
C_L = 200 / 1.000 = 20% budget.
Hoặc C_L = 20 × (10.000 / 1.000.000) = 0,2 = 20%.
```

Khác biệt đến từ tỷ trọng traffic: giờ gần đây chứa 1% request toàn cửa sổ, lớn hơn tỷ trọng 1/720 theo thời gian. Cả hai phép tính có vai trò riêng, nhưng chỉ phép theo counts trả lời đóng góp của 200 bad events vào budget hiện đang xét.

Không cộng thêm 60 bad của short vào 200 bad của long: short đã nằm trong long theo đề bài. Nếu cộng, sẽ đếm lại phần sự kiện này.

### Thay điều kiện để kiểm tra hiểu biết

- Nếu short có traffic hợp lệ nhưng không còn bad, tính lại r_S và điều kiện AND.
- Nếu short hoàn toàn không có dữ liệu chưa rõ nguyên nhân, ghi điều gì chưa thể tính thay vì cho r_S = 0.
- Nếu bad cũ rời W, mô tả vì sao remaining có thể thay đổi dù r_L/r_S chưa đổi.
- Nếu target đổi sang 99%, tính lại e, r_L/r_S và giới hạn r_max; không giữ nguyên cách diễn giải cũ.

Đầu ra của bài tập là bảng số liệu và giải thích đơn vị/cửa sổ, cùng những giả định cần cho dự báo. Không cần tạo cảnh báo thật hay chờ incident để kiểm tra các phép tính này.

## 19. Mẫu bàn giao kết quả budget và burn rate

Có thể dùng mẫu sau khi trao đổi với đội vận hành:

```text
SLO ID / service / environment / group / owner:
SLI type và đơn vị: events, minutes hoặc cách định nghĩa tương ứng:
Target p; allowed error ratio e:
Cửa sổ SLO W và thời điểm snapshot/múi giờ:
Total/good/bad trong W; contract và coverage:
SLI; budget E; headroom H:
Consumed (%) và remaining (%):
Long/short window và counts/time đủ điều kiện của từng cửa sổ:
Error ratio q và burn rate r trên từng cửa sổ:
Threshold/operator và logic alert nếu có:
Tiêu thụ lý thuyết hay đóng góp thực theo counts:
Giả định traffic/cửa sổ nếu ước lượng thời gian cạn budget:
Filter, group, correction hoặc thay đổi contract liên quan:
Bằng chứng ảnh hưởng và link điều tra được cấp quyền:
Hành động/người tiếp nhận; phần chưa xác minh:
```

Không đưa token hoặc telemetry nhạy cảm vào hồ sơ chỉ để chứng minh phép tính. Giữ số đếm, định nghĩa và tham chiếu đủ để người nhận tái hiện cách hiểu theo quyền phù hợp.

Error budget mô tả lượng không đạt so với mục tiêu trong một tập/cửa sổ, còn burn rate mô tả tỷ lệ lỗi gần đây so với mức được phép. Đọc chúng cùng đơn vị, volume và độ phủ giúp sử dụng Datadog để phản ứng trước tình huống reliability suy giảm mà không biến một phép ngoại suy thành cam kết chắc chắn về tương lai.
