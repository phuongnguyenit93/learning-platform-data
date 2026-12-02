# Forecast monitor và dự báo vượt ngưỡng

Một volume đang dùng 57% dung lượng có thể chưa cần xử lý khẩn cấp. Nhưng nếu mức sử dụng tiếp tục tăng và có nguy cơ vượt giới hạn vận hành trong vài ngày tới, đội vận hành cần biết sớm để có thời gian mở rộng, điều chỉnh retention hoặc giảm lượng ghi.

Forecast monitor trong Datadog dùng dữ liệu quá khứ để dự báo diễn biến tương lai, rồi so dải dự báo với một ngưỡng trong khoảng thời gian đã chọn. Giá trị của nó nằm ở thời gian chuẩn bị cho hành động, cùng khả năng giải thích vì sao dự báo hiện tại đáng được xem xét.

Bài học hướng dẫn chọn tín hiệu, đọc dải dự báo, chọn thuật toán và khoảng nhìn trước, đồng thời kiểm tra điều kiện vượt ngưỡng. Các metric, số liệu và cấu hình ví dụ đều phục vụ học tập; chúng không phải dự báo đã được thực hiện trên hệ thống của bạn.

Sau bài học, bạn có thể:

- Phân biệt vượt ngưỡng hiện tại với nguy cơ vượt ngưỡng tương lai.
- Đọc điều kiện cảnh báo dựa trên mép dải dự báo.
- Chọn linear hoặc seasonal theo đặc tính dữ liệu.
- Hiểu vai trò của history, model, deviations, interval và forecast horizon.
- Viết query forecast có đúng hướng min/max và toán tử.
- Kiểm tra dự báo sau thay đổi tải, dung lượng hoặc cách thu thập.
- Gắn cảnh báo với thời gian và hành động vận hành cụ thể.

## 1. Forecast monitor trả lời câu hỏi nào?

Một threshold monitor có thể hỏi: “Mức sử dụng volume hiện tại có vượt 85% không?”.

Forecast monitor đặt thêm câu hỏi thời gian: “Theo dữ liệu hiện có và mô hình đang dùng, dải dự báo có chạm 85% trong ba ngày tới không?”.

Datadog hỗ trợ forecast cho metric có xu hướng hoặc quy luật lặp, với mục đích phát hiện nguy cơ trước khi giá trị thực chạm ngưỡng. [Forecasts Monitor](https://docs.datadoghq.com/monitors/types/forecasts/)

| Thành phần | Ví dụ cần xác định |
| --- | --- |
| Đối tượng | Mỗi volume lưu trữ archive |
| Đại lượng | Phần trăm dung lượng đã dùng |
| Ngưỡng vận hành | 85% theo quyết định của đội |
| Khoảng nhìn trước | Ba ngày |
| Hành vi cần dự báo | Xu hướng tăng hoặc chu kỳ sử dụng |
| Hành động | Kiểm tra nguồn tăng, chuẩn bị thay đổi dung lượng hoặc retention |
| Thời gian cần hành động | Thời gian xác nhận, phê duyệt, triển khai và kiểm chứng |

Một dự báo không phải lời hứa rằng volume chắc chắn đầy đúng một thời điểm. Nó là thông tin để đưa ra quyết định trong điều kiện còn bất định.

### 1.1. Cảnh báo có thể đúng khi hiện tại còn an toàn

Nếu cảnh báo hướng tới ba ngày tiếp theo, giá trị hiện tại thấp hơn ngưỡng là điều có thể hoàn toàn phù hợp. Đừng chỉ nhìn điểm cuối của dữ liệu thật rồi kết luận forecast monitor đang báo sai.

Cần xem dải tương lai, horizon, threshold và nhóm tài nguyên. Nếu dải chạm ngưỡng theo quy tắc, cảnh báo đang phản ánh rủi ro dự báo.

### 1.2. Dự báo và phản ứng cần nối được với nhau

Một cảnh báo trước hai giờ ít giúp ích nếu việc mở rộng an toàn cần một ngày. Cảnh báo trước ba tháng có thể thiếu giá trị nếu dữ liệu thay đổi hoàn toàn mỗi tuần.

Đội vận hành cần chọn khoảng nhìn trước gắn với khả năng hành động. Bài viết của Datadog về thiết kế alert cũng nhấn mạnh việc dùng forecast để dành thời gian khắc phục trước khi chạm giới hạn. [Thiết kế cảnh báo có yếu tố dự báo](https://www.datadoghq.com/blog/engineering/rethinking-ux-for-ai-driven-alerting/)

## 2. Đọc đường dự báo và dải bất định

### 2.1. Dữ liệu đã thấy và dữ liệu được dự báo

Một đồ thị forecast thường cần đọc thành hai phần:

- Dữ liệu lịch sử: giá trị đã quan sát.
- Phần tương lai: các giá trị do mô hình dự báo, kèm dải thể hiện độ biến thiên hoặc bất định.

Không trộn đường dự báo vào số liệu đã đo khi báo cáo sự cố. Câu “volume đã đạt 89%” khác câu “mép trên của dải dự báo đạt 89% trong ba ngày tới”.

### 2.2. Mép dải mới là phần cần đối chiếu ngưỡng

Datadog mô tả forecast monitor kích hoạt khi mép confidence bounds đi qua ngưỡng trong khoảng tương lai được chọn. [Metric Monitor — Forecast](https://docs.datadoghq.com/monitors/types/metric/#choose-the-detection-method)

Ví dụ minh họa cho phần trăm sử dụng volume:

| Mốc | Đường dự báo tham khảo | Mép trên của dải |
| --- | --- | --- |
| Hiện tại | Giá trị đo 57% | Không dùng như giá trị tương lai |
| Sau một ngày | 63% | 76% |
| Sau hai ngày | 69% | 82% |
| Sau ba ngày | 75% | 89% |

Ngưỡng là 85%, horizon ba ngày. Đường tham khảo chưa tới 85%, nhưng mép trên đạt 89%. Một monitor theo hướng vượt lên có thể cảnh báo theo dải đó.

Các số trong bảng do bài học đặt. Chúng minh họa cách đọc điều kiện, không mô phỏng chính xác một thuật toán Datadog.

### 2.3. Dải rộng cần được hiểu theo hành động

Dải rộng có thể phản ánh dự báo kém chắc chắn hoặc dữ liệu biến động. Khi mép dải đã tới vùng nguy hiểm, đội có thể cần kiểm tra sớm dù kịch bản trung tâm chưa vượt.

Điều đó không có nghĩa mọi cảnh báo như vậy đều cần thay đổi dung lượng ngay. Phản ứng đầu tiên có thể là xác minh xu hướng, xem nguồn ghi và đánh giá phương án.

Không suy từ một số deviations ra xác suất hỏng chính xác. Các giả định thống kê và đặc tính tải thực tế không bảo đảm một con số xác suất đơn giản cho sự cố vận hành.

### 2.4. Tăng deviations có thể làm cảnh báo sớm hơn

Deviations điều khiển độ rộng dải forecast. [Algorithms — Forecast](https://docs.datadoghq.com/dashboards/functions/algorithms/#forecast)

Nếu giữ cùng dự báo và mở rộng dải:

- Với điều kiện vượt lên, mép trên có thể chạm ngưỡng sớm hơn.
- Với điều kiện tụt xuống, mép dưới có thể chạm ngưỡng sớm hơn.

Đây là suy luận trực tiếp từ việc monitor xét mép dải. Vì vậy, đừng mặc định “tăng deviations để bớt cảnh báo” khi chỉnh forecast. Cần xem preview của đúng điều kiện.

## 3. Chọn metric có ý nghĩa để dự báo

| Loại tín hiệu | Cách dùng có thể cân nhắc | Điều kiện cần kiểm tra |
| --- | --- | --- |
| Dung lượng sử dụng tăng đều | Dự báo chạm ngưỡng dự phòng | Cleanup, retention, resize và giới hạn thực |
| Dung lượng trống giảm đều | Dự báo dưới mức dự phòng | Hướng so sánh và đơn vị byte |
| Tải có chu kỳ ngày hoặc tuần | Dự báo đỉnh sắp tới | Đủ chu kỳ và tải còn đại diện |
| Backlog tăng có xu hướng ổn định | Dự báo vượt mức cần hành động | Tốc độ tạo và xử lý có thể đổi đột ngột |
| CPU có nhiều đỉnh ngắn thất thường | Cần thận trọng | Tín hiệu có dự báo được và có đủ thời gian hành động không? |
| Bộ đếm tăng từ lúc khởi động | Cần xử lý mô hình dữ liệu trước | Reset và ý nghĩa đại lượng |
| Lỗi hiếm xuất hiện rời rạc | Thường khó dự báo trực tiếp | Nhịp gửi, zero và hành động phù hợp hơn |

Một query tạo ra đường tăng không đủ chứng minh đường đó nên được ngoại suy. Ví dụ, tổng counter kể từ lúc tiến trình chạy có thể tăng đều nhưng reset khi restart; forecast chạm một số lớn của counter chưa có ý nghĩa về rủi ro.

### 3.1. Ngưỡng phải là đại lượng có ý nghĩa

85% đã dùng có thể là mức để bắt đầu hành động, không phải điểm hệ thống chắc chắn hỏng. Ngưỡng nên phản ánh dự phòng, hiệu năng hoặc chính sách vận hành đã thống nhất.

Nếu bạn dùng “dung lượng trống còn 20 GiB”, cần biết 20 GiB có đủ cho lượng ghi và thời gian khắc phục không. Cùng 20 GiB có ý nghĩa rất khác giữa một volume nhỏ ít ghi và một volume ghi hàng chục GiB mỗi giờ.

### 3.2. Kiểm tra cả đại lượng tương đối và tuyệt đối

Phần trăm giúp so giữa tài nguyên có kích thước khác nhau. Byte trống giúp đánh giá lượng dư thực và tốc độ tiêu thụ.

Một volume dùng 80% của 100 GiB và một volume dùng 80% của 10 TiB không có cùng thời gian còn lại nếu tốc độ ghi giống nhau. Chọn metric dự báo theo câu hỏi, rồi đặt chỉ số bổ sung để điều tra.

### 3.3. Group by theo đơn vị có thể hành động

Đối với storage, một nhóm gồm host và volume có thể phù hợp hơn trung bình mọi volume trong cluster. Trung bình chung có thể che một volume tăng nhanh hoặc gần hết chỗ.

Tuy nhiên, định danh nhóm cần ổn định và có lịch sử phù hợp. Một volume mới hoặc tên mount thay đổi không tự có cùng dữ liệu với volume cũ chỉ vì cùng chức năng.

## 4. Linear và seasonal

### 4.1. Linear cho xu hướng không cần mô hình mùa vụ

Linear phù hợp khi mức tăng hoặc giảm tương đối đều và không có quy luật lặp cần mô tả riêng.

Datadog có ba model cho linear:

| Model | Cách phản ứng khái quát |
| --- | --- |
| Default | Cân nhắc xu hướng gần đây và giảm ảnh hưởng nhiễu |
| Simple | Hồi quy tuyến tính robust trên lịch sử được dùng |
| Reactive | Theo hành vi gần đây nhạy hơn, dễ bị ảnh hưởng bởi đỉnh hoặc đáy ngắn |

Các lựa chọn này điều khiển phản ứng với thay đổi mức nền và xu hướng. [Forecasts Monitor — Linear Models](https://docs.datadoghq.com/monitors/types/forecasts/#algorithms)

Ví dụ, một volume trước đây tăng 1 GiB/ngày nhưng ba ngày gần đây tăng 20 GiB/ngày. Model phản ứng chậm có thể tiếp tục nhìn quá nhiều vào giai đoạn cũ; model quá nhạy có thể ngoại suy một đợt import ngắn thành xu hướng lâu dài.

Không có model luôn đúng. Cần xem các tình huống thay đổi thật của hệ thống.

### 4.2. History của linear là lựa chọn về dữ liệu quá khứ

History xác định lượng quá khứ dùng cho forecast linear, chẳng hạn ba ngày hoặc một tuần theo cú pháp được hỗ trợ.

| History ngắn hơn | History dài hơn |
| --- | --- |
| Có thể phản ánh thay đổi mới nhanh | Có thêm bối cảnh và chuỗi quan sát |
| Dễ bị biến động ngắn chi phối | Có thể trộn giai đoạn không còn đại diện |
| Có thể thiếu nhịp dài hơn | Có thể làm thay đổi mới ít ảnh hưởng hơn |

Một tuần dữ liệu không luôn tốt hơn ba ngày. Nếu vừa thay chính sách retention hoặc resize volume, cần xem lịch sử trước và sau còn biểu thị cùng cơ chế không.

### 4.3. Seasonal cho quy luật lặp

Seasonal có các chu kỳ hourly, daily và weekly. Tài liệu Forecasts yêu cầu ít nhất hai chu kỳ lịch sử và có thể dùng tới sáu chu kỳ để dự báo. [Forecasts Monitor — Seasonal](https://docs.datadoghq.com/monitors/types/forecasts/#algorithms)

| Seasonality | Lịch sử tối thiểu theo quy tắc hai chu kỳ |
| --- | --- |
| Hourly | Hai giờ |
| Daily | Hai ngày |
| Weekly | Hai tuần |

Đây là điều kiện tối thiểu, không phải bảo đảm dữ liệu đã đủ tốt. Hai tuần với nhiều khoảng trống, đổi tag hoặc thay kiến trúc chưa chắc đại diện cho tuần tiếp theo.

Nếu tải khác nhau rõ giữa ngày làm việc và cuối tuần, daily có thể không đủ để diễn tả. Chọn weekly cần lịch sử tương ứng của đúng nhóm.

### 4.4. Không dùng seasonality như một nhãn trang trí

Một ứng dụng chạy job mỗi giờ chưa chắc metric đang xem có chu kỳ hourly ổn định. Có thể job không gửi điểm giữa các lần chạy, hoặc mỗi lần có khối lượng biến động lớn.

Quan sát dữ liệu, nhịp gửi và cơ chế nghiệp vụ trước khi chọn. Nếu không thể giải thích xu hướng hoặc nhịp lặp trên dữ liệu nguồn, forecast có thể tạo dải khó hành động.

## 5. Forecast horizon và thời gian cần chuẩn bị

Forecast horizon là khoảng tương lai được kiểm tra, ví dụ ba ngày tới. Nó khác với lịch sử dùng để học xu hướng và khác chu kỳ đánh giá monitor.

### 5.1. Chọn theo thời gian hành động

Một phép tính thiết kế minh họa:

```text
Xác minh tình trạng:          2 giờ
Chuẩn bị và phê duyệt:        6 giờ
Triển khai thay đổi:         12 giờ
Kiểm chứng và dự phòng:      10 giờ
Tổng thời gian cần có:       30 giờ
```

Nhóm có thể chọn horizon dài hơn 30 giờ để đủ dư địa, rồi kiểm tra chất lượng forecast trong khoảng đó. Đây là phân tích quy trình do nhóm thực hiện, không phải công thức bắt buộc của Datadog.

Nếu hành động chỉ có thể thực hiện vào giờ làm việc, cần tính cả thời gian chờ lịch. Một cảnh báo vào tối thứ Sáu và một cảnh báo sáng thứ Hai có thể có thời gian hành động thực tế khác nhau.

### 5.2. Horizon dài hơn tăng phạm vi rủi ro được xét

Giả sử mép trên vượt threshold sau bốn ngày:

| Horizon | Diễn giải |
| --- | --- |
| Hai ngày | Điểm vượt còn ngoài khoảng được kiểm tra |
| Năm ngày | Điểm vượt nằm trong khoảng được kiểm tra |

Tăng horizon có thể đưa nhiều kịch bản vượt ngưỡng vào điều kiện. Đồng thời, dự báo xa hơn thường cần được đọc với thận trọng hơn vì có nhiều cơ hội để cơ chế hệ thống thay đổi.

### 5.3. Horizon không phải “đợi đến cuối khoảng rồi mới kiểm tra”

Một monitor horizon ba ngày không chờ đủ ba ngày từ khi tạo mới hoạt động. Ở mỗi lần đánh giá, nó xem dự báo cho khoảng tương lai tính từ lần đó.

Điều kiện vượt có thể nằm ở bất kỳ vị trí liên quan trong horizon theo phép max hoặc min đã chọn. Với seasonal, một đỉnh giữa khoảng có thể quan trọng dù giá trị ở cuối horizon thấp hơn ngưỡng.

### 5.4. Nhu cầu cảnh báo sớm và khẩn cấp có thể khác nhau

Một đội có thể cần:

- Cảnh báo phục vụ kế hoạch trước nhiều ngày.
- Cảnh báo khẩn khi giá trị thực đã vào vùng nguy hiểm.

Hai mục đích nên được diễn đạt rõ bằng monitor hoặc quy trình phù hợp. Forecast không bảo đảm phát hiện mọi bước nhảy bất ngờ; threshold trên dữ liệu hiện tại vẫn có vai trò riêng.

## 6. Phép tính đơn giản để kiểm tra tính hợp lý

### 6.1. Ước lượng trung tâm theo xu hướng tuyến tính

Giả sử volume đang dùng 57%, tăng xấp xỉ 6 điểm phần trăm mỗi ngày. Ngưỡng là 85%.

```text
Khoảng còn tới ngưỡng = 85 - 57 = 28 điểm phần trăm
Thời gian theo xu hướng đều = 28 / 6 ≈ 4,67 ngày
```

Đó là ước lượng trung tâm với giả định tốc độ không đổi. Nó chưa xét dải bất định hoặc thuật toán cụ thể.

Nếu forecast monitor horizon ba ngày đã cảnh báo vì mép trên chạm 85%, điều đó không mâu thuẫn với ước lượng trung tâm 4,67 ngày. Hai cách đọc đang xét hai đại lượng khác nhau.

### 6.2. Với dung lượng trống

Giả sử còn 160 GiB và dự phòng tối thiểu là 40 GiB. Mức giảm đều minh họa là 30 GiB/ngày:

```text
Thời gian tới mức dự phòng
= (160 - 40) / 30
= 4 ngày
```

Đừng chia 160/30 rồi dùng kết quả để quyết định cùng một ngưỡng 40 GiB. Phép chia đó hỏi thời gian tới zero, không phải thời gian tới mức dự phòng.

### 6.3. Các giả định có thể làm ước lượng sai

- Retention sẽ xóa dữ liệu định kỳ.
- Một đợt import sắp kết thúc.
- Capacity thay đổi.
- Tốc độ ghi tăng theo người dùng.
- Log rotation đang hỏng hoặc được sửa.
- Dữ liệu chỉ đầy vào một số thời điểm trong ngày.
- Tài nguyên đổi workload hoặc vai trò.

Phép tính tay giúp nhận ra một forecast khó hợp lý, nhưng không thay mô hình và không bỏ qua cơ chế thật của hệ thống.

## 7. Đọc query forecast đúng hướng

### 7.1. Hai hướng cơ bản

Theo tài liệu Datadog:

| Mục tiêu | Aggregator ngoài | Toán tử |
| --- | --- | --- |
| Dự báo vượt lên ngưỡng | max trên khoảng next_* | >= |
| Dự báo tụt xuống ngưỡng | min trên khoảng next_* | <= |

Query_window trong cấu trúc forecast là khoảng tương lai, chẳng hạn next_3d. Các tham số history và model áp dụng cho linear; seasonality áp dụng cho seasonal. [Forecasts Monitor — API Query](https://docs.datadoghq.com/monitors/types/forecasts/#api)

Không đổi next_* thành last_* vì quen query threshold. Cũng không áp ý nghĩa query_window của một loại monitor khác vào cấu trúc này.

### 7.2. Ví dụ dự báo phần trăm sử dụng

Giả sử metric GAUGE `lab.storage.used_pct` đã có định nghĩa:

- Giá trị từ 0 đến 100.
- Một phép đo đại diện cho mỗi host và volume.
- Tag env và role có mặt trên dữ liệu.
- Volume dùng cho lưu trữ archive.
- Đã kiểm tra lịch sử tuần gần đây.

```text
max(next_3d):forecast(
  max:lab.storage.used_pct{env:prod,role:archive} by {host,volume},
  'linear',
  2,
  interval=3600,
  history='1w',
  model='default'
) >= 85
```

Query được ngắt dòng để dễ đọc; khi nhập cần dùng cú pháp mà editor chấp nhận. Đây là ví dụ thiết kế, không phải một monitor đã được tạo.

### 7.3. Hai chữ max không có cùng nhiệm vụ

Trong query:

- Max ở metric query gộp series nguồn khớp trong cùng nhóm.
- Max(next_3d) xét mức dự báo theo hướng vượt lên trong khoảng tương lai.

Nếu mỗi host-volume chỉ có một series nguồn, max bên trong có thể không thay đổi giá trị đó. Nếu nhiều nguồn cùng gửi, cần hiểu vì sao có nhiều series và cách gộp nào đúng.

Không dùng max nguồn để che một mô hình tag hoặc dữ liệu trùng chưa được hiểu.

### 7.4. Ví dụ dự báo byte trống

Với metric GAUGE `lab.storage.free_bytes`, ngưỡng 20 GiB:

```text
min(next_3d):forecast(
  min:lab.storage.free_bytes{env:prod,role:archive} by {host,volume},
  'linear',
  2,
  interval=3600,
  history='1w',
  model='default'
) <= 21474836480
```

20 GiB = 20 × 1.024³ byte. Giữ đúng đơn vị trong threshold; nhãn tự đổi sang GiB trên biểu đồ không tự làm query sử dụng ngưỡng 20 byte.

### 7.5. Đọc options cùng query

Nếu quản lý qua API, threshold trong options phải nhất quán với query và mục đích warning/recovery. Đừng chỉ copy chuỗi forecast mà bỏ qua cấu hình trạng thái và missing data.

Cách làm dễ kiểm soát là tạo và kiểm tra bằng giao diện, rồi export JSON để dùng làm cơ sở cấu hình theo hướng dẫn Datadog. Một đoạn query trong bài chưa phải request body đầy đủ và không cấu hình đích nhận thông báo.

## 8. History, rollup và chất lượng dữ liệu

### 8.1. Lịch sử cần cùng cơ chế với tương lai dự kiến

Forecast dùng hành vi đã quan sát để suy diễn. Nếu hệ thống vừa đổi cách hoạt động, dữ liệu cũ có thể ít đại diện hơn.

Các thay đổi cần đánh giá lại:

| Thay đổi | Ảnh hưởng cần kiểm tra |
| --- | --- |
| Resize volume | Phần trăm giảm dù số byte dùng chưa giảm |
| Đổi retention | Đường tăng và các lần xóa thay đổi |
| Chuyển workload | Tốc độ hoặc nhịp ghi khác |
| Đổi log level | Lượng ghi có thể tăng mạnh |
| Thêm batch import | Xu hướng ngắn hạn có thể không kéo dài |
| Thay metric hoặc tag | Đổi series và lịch sử được truy vấn |
| Sửa pipeline thu thập | Mức quan sát có thể đổi dù hệ thống không đổi |

Không có một history cố định phù hợp sau mọi thay đổi. Cần xem model, dữ liệu trước/sau và câu hỏi cần dự báo.

### 8.2. Rollup là một lựa chọn về độ phân giải

Interval trong forecast query là độ dài rollup tính bằng giây. Bucket lớn hơn có thể giảm ảnh hưởng nhiễu nhưng cũng che biến động ngắn.

Ví dụ, interval một giờ có thể phù hợp để xem xu hướng dung lượng dài ngày trong một tình huống, nhưng không đủ để phản ánh một burst ghi vài phút có thể làm đầy volume nhanh.

Không lấy ví dụ interval=3600 trong bài làm mặc định cho mọi metric. Kiểm tra độ dài sự kiện cần quan tâm, nhịp gửi và horizon.

### 8.3. Dữ liệu thưa cần được nhận diện

Một đường nối giữa vài điểm có thể tạo cảm giác đủ dữ liệu. Hãy xem timestamp hoặc cách hiển thị điểm để biết nguồn gửi thường xuyên thế nào.

Datadog có hướng dẫn kiểm tra dữ liệu thưa và xem lại full window, evaluation delay hoặc lịch theo đặc tính nguồn. [Monitoring Sparse Metrics](https://docs.datadoghq.com/monitors/guide/monitoring-sparse-metrics/)

Fill hoặc nội suy thêm giả định vào khoảng thiếu. Nó không biến những khoảng chưa quan sát thành lịch sử chắc chắn đã diễn ra.

### 8.4. Missing data không được coi là zero tùy tiện

Với used_pct, thay thiếu dữ liệu thành 0 có thể tạo cảm giác dung lượng trống nhiều hơn. Với free_bytes, thay thành 0 có thể tạo cảm giác hết chỗ ngay.

Cùng một thao tác fill zero có thể đẩy hai loại metric theo hai hướng rủi ro khác nhau. Chỉ dùng khi zero là giá trị đúng theo hợp đồng dữ liệu.

Nếu không đủ dữ liệu hoặc lịch sử, forecast có thể không đánh giá được như mong muốn. Tình trạng đó cần được đọc cùng chính sách NO DATA; nó không chứng minh tài nguyên an toàn. [Troubleshooting No Data — Forecast History](https://docs.datadoghq.com/monitors/guide/troubleshooting-no-data/#insufficient-historical-data-anomaly-and-forecast-monitors)

### 8.5. Delay chờ dữ liệu và horizon tương lai là hai việc khác nhau

Evaluation delay hỗ trợ nguồn đến muộn bằng cách lùi phạm vi dữ liệu dùng khi đánh giá theo cấu hình. Horizon xác định khoảng tương lai cần dự báo.

Nếu nguồn thường trễ nhiều phút, cần tính sự ảnh hưởng của tín hiệu cũ tới quyết định. Horizon dài không tự sửa dữ liệu đến muộn, và delay không làm mô hình biết trước một sự kiện chưa có trong lịch sử.

## 9. Seasonal forecast và các đỉnh giữa horizon

### 9.1. Dự báo không chỉ là một đường thẳng

Một dịch vụ có tải ban ngày tăng cao rồi giảm vào ban đêm có thể tạo forecast có nhiều đỉnh và đáy. Điều kiện vượt ngưỡng cần xét toàn bộ horizon theo hướng quan tâm.

Ví dụ:

| Mốc trong tương lai | Mức dự báo theo dải minh họa |
| --- | --- |
| Sáng ngày 1 | Đỉnh trên đạt 88% |
| Đêm ngày 1 | Hạ xuống 50% |
| Sáng ngày 2 | Đỉnh trên đạt 90% |
| Cuối ngày 2 | Hạ xuống 55% |

Nếu threshold 85%, chỉ nhìn cuối ngày 2 là 55% sẽ bỏ qua những đỉnh có thể cần xử lý.

### 9.2. Daily và weekly cần đúng nhịp sử dụng

Daily học theo thời điểm trong ngày. Weekly cần diễn tả khác biệt giữa các ngày trong tuần.

Ví dụ, Monday batch lớn hơn nhiều các ngày khác có thể không được mô tả phù hợp nếu chỉ nhìn chu kỳ ngày. Cần kiểm tra weekly trên đủ lịch sử và các đỉnh quan trọng.

### 9.3. Múi giờ và daylight saving

Seasonal forecast daily hoặc weekly có tùy chọn liên quan timezone và daylight saving theo tài liệu Forecasts. Cần cấu hình theo nhịp hoạt động của hệ thống, không suy từ múi giờ hiển thị của người xem.

Một dịch vụ toàn cầu có thể có nhiều nhịp địa phương chồng lên nhau. Khi tách nhóm theo vùng, cần kiểm tra lịch sử và trách nhiệm xử lý của từng nhóm; không tách thêm dimension chỉ để đường trông đều hơn.

### 9.4. Các lịch đặc biệt chưa có trong dữ liệu

Một chiến dịch sắp tới, một đợt nhập dữ liệu đã lên kế hoạch hoặc một thay đổi khách hàng lớn có thể không có trong lịch sử.

Forecast không tự biết toàn bộ kế hoạch đó. Cần bổ sung đánh giá capacity hoặc kịch bản do nhóm xây dựng. Đừng coi việc mô hình chưa dự báo vượt ngưỡng là phê duyệt an toàn cho một tải mới chưa từng xuất hiện.

## 10. Warning, alert và recovery trên giá trị dự báo

### 10.1. Threshold dự báo vẫn có đơn vị của metric

Với used_pct từ 0 đến 100:

```text
Warning: 75
Critical: 85
Critical recovery: 80
Warning recovery: 70
```

Đây là ví dụ về các mức cần được đánh giá theo forecast query, không phải mức hiện tại tự động tương đương.

Nếu forecast trong horizon đã chạm 85, monitor có thể ALERT dù used_pct hiện tại là 57. Khi forecast được cập nhật và không còn đáp ứng điều kiện, recovery cần được kiểm tra theo cấu hình tương ứng.

### 10.2. Giá trị hiện tại tốt chưa đủ giải thích recovery

Nếu hành động làm volume trống hơn nhưng xu hướng ghi nhanh vẫn tồn tại, forecast có thể vẫn dự báo chạm ngưỡng trong horizon.

Ngược lại, mức hiện tại chưa giảm nhiều nhưng tốc độ tăng đã ổn định hoặc giảm, forecast có thể thay đổi. Vì vậy, xem cả dữ liệu thực và phần dự báo khi xác nhận monitor phục hồi.

### 10.3. Dự báo được cập nhật khi có dữ liệu mới

Một dự báo hôm nay có thể khác dự báo hôm qua do dữ liệu mới, history hoặc model. Khi bàn giao, ghi rõ thời điểm dự báo được xem.

Câu “sẽ chạm ngưỡng trong ba ngày” cần kèm bối cảnh “theo dự báo tại thời điểm nào”. Đừng trộn dự báo cũ với cấu hình mới rồi coi chúng là cùng một kết quả.

### 10.4. Tránh chuyển trạng thái do nhiễu quanh điều kiện

Nếu forecast liên tục vào và ra điều kiện, cần xem:

- Dữ liệu cuối có nhiễu hoặc chưa hoàn tất không?
- Model có quá nhạy với một đợt ghi ngắn không?
- History có còn đại diện không?
- Horizon có quá xa so với tính ổn định của tín hiệu không?
- Recovery threshold có ý nghĩa vận hành không?
- Rollup có che hoặc làm nổi biến động ngoài mục đích không?

Không chỉ tăng ngưỡng cho đến khi hết tin. Hãy ghi rõ mình chấp nhận bỏ qua rủi ro nào khi đổi cấu hình.

## 11. Quy trình tạo cấu hình có thể kiểm chứng

### Bước 1: Chốt ngưỡng và hành động

Viết rõ:

```text
Nếu forecast cho thấy volume archive có nguy cơ chạm 85%
trong ba ngày tới, đội storage sẽ xác minh nguồn tăng,
đánh giá retention và chuẩn bị phương án theo runbook.
```

Mức 85% là lựa chọn giả định. Nhóm thực tế cần xác nhận dự phòng, hiệu năng và các ràng buộc liên quan.

### Bước 2: Xác nhận query nguồn

Kiểm tra metric, đơn vị, scope và group by. Xem có series trùng, thiếu tag hoặc volume không thuộc phạm vi cần theo dõi không.

Đối với phần trăm, xác nhận thang 0–1 hay 0–100. Đối với byte, phân biệt GiB và GB nếu dùng số quy đổi.

### Bước 3: Kiểm tra lịch sử

Chọn lịch sử có đủ quan sát và giải thích được cơ chế tăng giảm. Ghi các lần resize, cleanup, deployment hoặc thay đổi tải.

Nếu dùng seasonal, kiểm tra tối thiểu hai chu kỳ của đúng nhóm, sau đó xem chất lượng trên nhiều chu kỳ hơn khi có thể. Điều kiện tối thiểu không thay đánh giá dữ liệu.

### Bước 4: Chọn thuật toán và mức nhạy

Thử linear nếu có xu hướng ổn định; thử seasonal nếu nhịp lặp có vai trò quan trọng.

Với linear, so default, simple hoặc reactive trên các giai đoạn thích hợp. Giữ nguyên những yếu tố khác khi so sánh để biết model nào tạo khác biệt.

### Bước 5: Chọn horizon, bounds và threshold

Horizon phải đủ để hành động. Bounds thể hiện cách xét rủi ro theo dải. Threshold phải cùng đơn vị và phản ánh giới hạn cần quan tâm.

Đọc preview theo mép trên hoặc mép dưới, không chỉ đường tham khảo. Xem điểm vượt nằm ở giữa hay cuối horizon.

### Bước 6: Kiểm tra dữ liệu thiếu và thay đổi đột ngột

Thử tình huống nguồn không gửi, volume mới, resize và một burst tải ngắn trong dữ liệu học hoặc qua dữ liệu lịch sử có sẵn.

Không gây đầy volume sản xuất để kiểm tra monitor. Có thể dùng metric thử, bản thiết kế và các giai đoạn đã được quan sát để xác minh logic.

### Bước 7: Chuẩn bị thông báo và bàn giao

Thông báo cần chứa nhóm tài nguyên, horizon, threshold, hướng dự báo và hành động đầu tiên. Liên kết tới dashboard đúng scope và runbook đã được nhóm duy trì.

Việc tạo monitor thật và gửi tin cần được thực hiện trong môi trường, quyền và đích nhận được phép sử dụng.

## 12. Tình huống vận hành: volume archive tăng nhanh

### 12.1. Quan sát ban đầu

Một volume archive đang dùng 57%. Nhóm nhận forecast alert vì mép trên của dải dự báo chạm mức 85% trong ba ngày tới.

Một threshold monitor hiện tại ở 85% chưa cảnh báo. Hai monitor đang trả lời hai câu hỏi khác nhau và có thể cùng hoạt động đúng.

Người trực ghi:

```text
Thời điểm xem dự báo: 09:00, ghi ngày và múi giờ.
Nhóm: host archive-01, volume data.
Giá trị đo hiện tại: 57%.
Horizon: ba ngày.
Critical threshold: 85%.
Lý do forecast alert: mép trên dải chạm threshold trong horizon.
```

Các định danh chỉ là minh họa.

### 12.2. Xác minh nguồn tăng

Kiểm tra:

| Dữ liệu bổ sung | Câu hỏi |
| --- | --- |
| Used bytes và total bytes | Phần trăm có đổi do capacity không? |
| Write throughput | Tốc độ ghi có tăng thật không? |
| Loại dữ liệu hoặc log | Nhóm nào chiếm tăng trưởng? |
| Retention và cleanup | Chu kỳ xóa có chạy đúng không? |
| Thay đổi ứng dụng | Có deployment làm tăng log hoặc export không? |
| Lịch công việc | Có batch import sắp kết thúc không? |

Forecast cho biết nguy cơ theo dữ liệu, còn các bước này giúp xác định hành động phù hợp.

### 12.3. Phân biệt ba nguyên nhân

**Trường hợp A: log level tăng do cấu hình ngoài dự kiến.**

Có thể cần điều chỉnh log theo quy trình, kiểm tra tác động rồi xác nhận tốc độ ghi mới. Không mở rộng dung lượng như phản ứng duy nhất nếu nguyên nhân là dữ liệu không cần thiết.

**Trường hợp B: lượng dữ liệu hợp lệ tăng lâu dài.**

Có thể cần kế hoạch capacity, tối ưu lưu trữ hoặc điều chỉnh chính sách được phê duyệt. Forecast hỗ trợ chuẩn bị thời gian, nhưng lựa chọn phương án vẫn cần các ràng buộc hệ thống.

**Trường hợp C: đợt import ngắn sẽ kết thúc sớm.**

Kiểm tra tiến độ và lượng còn lại. Model reactive có thể đang ngoại suy một tốc độ không kéo dài. Tuy nhiên, không bỏ qua cảnh báo nếu volume vẫn có thể vượt ngưỡng trước khi import kết thúc.

### 12.4. Sau khi resize

Giả sử capacity tăng và used_pct giảm mạnh. Dữ liệu trước và sau có bước thay đổi do mẫu số.

Cần xác nhận:

- Filesystem và ứng dụng đã sử dụng được capacity mới.
- Metric total và used phản ánh đúng.
- Forecast hiện tại còn bị xu hướng cũ ảnh hưởng thế nào.
- History và model có tiếp tục phù hợp không.
- Threshold hiện tại có còn ý nghĩa dự phòng không.

Một phần trăm giảm không tự chứng minh việc thay đổi đã hoàn tất thành công ở mọi tầng.

### 12.5. Sau khi cleanup

Cleanup làm giảm used bytes, nhưng nếu nguồn tăng nhanh không đổi, horizon có thể lại chứa điểm vượt ngưỡng sau một thời gian.

Đánh giá tác dụng:

```text
Lượng đã giảm:
Tốc độ tăng sau hành động:
Dự báo mới tại thời điểm ghi nhận:
Thời gian còn để xử lý nguyên nhân:
Việc tiếp theo và chủ sở hữu:
```

Đừng ghi sự cố đã giải quyết chỉ vì một lần cleanup làm monitor tạm OK.

## 13. Đánh giá chất lượng dự báo và giá trị cảnh báo

### 13.1. Lưu quyết định theo từng thời điểm

Để đánh giá forecast, cần biết dự báo đã nói gì tại thời điểm quyết định. Một đường dự báo được tính lại hôm nay không nhất thiết giống đường đã thấy tuần trước.

Ghi:

- Thời điểm dự báo.
- Query và cấu hình.
- Nhóm tài nguyên.
- Horizon và threshold.
- Giá trị hiện tại, dải và vùng vượt.
- Hành động đã thực hiện.
- Kết quả quan sát sau đó.

Nếu quy trình lưu trữ bằng chứng có hỗ trợ ảnh hoặc bản ghi cấu hình, dùng cách được tổ chức cho phép. Không cần giả định Datadog tự lưu mọi phiên bản dự báo theo hình thức bạn muốn.

### 13.2. Đối chiếu theo thời gian, tránh dùng dữ liệu tương lai

Một thử nghiệm hợp lý tách:

1. Dữ liệu có trước thời điểm dự báo.
2. Kết quả sau thời điểm đó.

Không dùng toàn bộ dữ liệu của tuần sau để giải thích rằng mô hình tại đầu tuần “đã biết” điều gì. Đây là cách tránh đánh giá quá lạc quan do vô tình nhìn trước kết quả.

Có thể bắt đầu bằng việc theo dõi thử có kiểm soát và ghi lại dự báo, thay vì khẳng định một preview lịch sử là phép kiểm chứng hoàn chỉnh cho mọi thời điểm.

### 13.3. Hành động can thiệp làm kết quả thay đổi

Nếu forecast cảnh báo volume có thể chạm ngưỡng và đội đã resize kịp, việc ngưỡng không bị chạm sau đó không chứng minh cảnh báo sai.

Phân loại các trường hợp:

| Kết quả | Cách đọc |
| --- | --- |
| Không hành động, ngưỡng chạm trong horizon | Có bằng chứng dự báo hữu ích |
| Không hành động, ngưỡng không chạm | Cần xem sai số, bounds và thay đổi ngoại cảnh |
| Có hành động, ngưỡng không chạm | Không thể gán ngay là false alarm |
| Có hành động nhưng vẫn chạm | Xem thời gian báo trước và hiệu quả hành động |
| Mất dữ liệu sau cảnh báo | Chưa đủ bằng chứng để chấm kết quả |

Đánh giá cảnh báo cần gắn với quyết định vận hành, không chỉ so một điểm dự báo với một điểm thực.

### 13.4. Những tiêu chí có ích

- Có đủ thời gian cho hành động không?
- Người nhận có hiểu vì sao dự báo cảnh báo không?
- Cảnh báo có tập trung vào tài nguyên cần xử lý không?
- Có quá nhiều cảnh báo do batch ngắn hoặc resize hợp lệ không?
- Mức bỏ sót với những đợt tăng quan trọng ra sao?
- Sau can thiệp, monitor có thể hiện bối cảnh mới hợp lý không?
- Đường thu thập mất có được phát hiện riêng không?

Số forecast monitor được tạo không tự thể hiện khả năng phòng tránh sự cố.

## 14. Giới hạn cần được thể hiện trong thiết kế

### 14.1. Không dự báo được mọi thay đổi bên ngoài

Forecast không tự biết ngày mai sẽ có một khách hàng lớn, một chiến dịch mới hoặc một lỗi làm log tăng gấp nhiều lần. Các thay đổi chưa có trong lịch sử cần kế hoạch hoặc tín hiệu bổ sung.

### 14.2. Quan hệ vật lý có thể phi tuyến

CPU, latency và throughput có thể thay đổi không tuyến tính gần bão hòa. Ngoại suy một đường thẳng của latency chưa chắc mô tả được thời điểm hệ thống mất ổn định.

Với các tín hiệu này, cần biết giới hạn của mô hình và giữ monitor tác động ở hiện tại. Không dùng forecast như phép chứng minh capacity tối đa của hệ thống.

### 14.3. Cleanup và giới hạn cứng làm hình dạng dữ liệu thay đổi

Một volume được xóa định kỳ tạo đường răng cưa. Một đại lượng bị chặn trong 0–100 có giới hạn vật lý. Mô hình dự báo cần được đọc trong bối cảnh cơ chế đó.

Nếu một dải ngoại suy cho giá trị ngoài miền vật lý, điều cần đánh giá là rủi ro chạm giới hạn và mức phù hợp của mô hình. Không báo cáo giá trị không thể xảy ra như một kết quả chắc chắn.

### 14.4. Forecast không tự chọn biện pháp

Cảnh báo không cấp quyền xóa dữ liệu, đổi retention hoặc tăng tài nguyên. Runbook và quy trình vận hành cần xác định phương án, trách nhiệm và việc xác minh sau thay đổi.

Giữ thông báo đủ cụ thể để người nhận có thể bắt đầu điều tra, đồng thời không biến một dự báo thành chỉ thị thao tác không có bối cảnh.

## 15. Sai lầm thường gặp

| Nhầm lẫn | Hậu quả | Cách kiểm tra |
| --- | --- | --- |
| Giá trị hiện tại thấp nên forecast alert sai | Bỏ qua nguy cơ trong horizon | Xem mép dải tương lai |
| Chỉ nhìn đường tham khảo | Bỏ lỡ lý do bounds chạm threshold | Đối chiếu upper/lower bound |
| Tăng deviations luôn giảm cảnh báo | Hiểu sai điều kiện theo mép dải | Xem preview sau mỗi thay đổi |
| Next_3d là chạy mỗi ba ngày | Dự đoán sai lịch hoạt động | Tách horizon và frequency |
| History càng dài càng tốt | Trộn giai đoạn không còn đại diện | Xem thay đổi cơ chế và model |
| Dùng average mọi volume | Che tài nguyên riêng có rủi ro | Group by đơn vị có thể xử lý |
| Used_pct từ 0–1 nhập ngưỡng 85 | Threshold sai thang đo | Xác nhận đơn vị và miền giá trị |
| Free_bytes dùng max và >= | Kiểm tra ngược hướng rủi ro | Dùng hướng min và <= phù hợp |
| Fill missing data thành zero | Tạo dự báo sai hoặc trạng thái giả | Xác định ý nghĩa zero |
| Dùng count tích lũy từ lúc khởi động | Dự báo một ngưỡng không có ý nghĩa | Chọn đại lượng vận hành đúng |
| Resize xong không xem lại forecast | Giữ lịch sử và giả định cũ | Kiểm tra capacity, query và model |
| Không chạm ngưỡng sau can thiệp là false alarm | Đánh giá sai giá trị phòng tránh | Ghi tác động của hành động |
| Forecast thay mọi threshold hiện tại | Bỏ qua bước nhảy nhanh | Giữ tín hiệu bảo vệ cần thiết |

## 16. Bài thực hành

### Phần A: Chọn câu hỏi và horizon

Chọn một tài nguyên có xu hướng tăng hoặc giảm trong môi trường học.

Ghi:

```text
Đại lượng và đơn vị:
Nhóm tài nguyên:
Ngưỡng cần quan tâm:
Thời gian xác minh:
Thời gian chuẩn bị:
Thời gian thực hiện:
Thời gian kiểm chứng và dự phòng:
Horizon đề xuất:
Hành động khi cảnh báo:
```

Giải thích vì sao horizon có thể dành đủ thời gian hành động mà vẫn nằm trong khoảng dự báo có ích của tín hiệu.

### Phần B: Tính tay thời gian tới ngưỡng

Một volume đang dùng 62%, tăng đều 4 điểm phần trăm mỗi ngày. Ngưỡng cần hành động là 86%.

1. Tính thời gian trung tâm tới ngưỡng.
2. Với horizon ba ngày, đường trung tâm có chạm không?
3. Nếu mép trên dải chạm 88% ở ngày thứ ba, forecast theo hướng vượt lên có thể cảnh báo không?
4. Giải thích vì sao đây không phải mâu thuẫn.

Kết quả trung tâm là (86 - 62)/4 = 6 ngày. Horizon ba ngày chưa chứa điểm vượt của đường trung tâm, nhưng mép trên có thể đáp ứng điều kiện dự báo.

### Phần C: Kiểm tra hướng query

Với hai metric:

```text
used_pct: tăng tới giới hạn
free_bytes: giảm tới dự phòng
```

Chọn outer aggregator và toán tử cho mỗi trường hợp. Viết rõ threshold và đơn vị. Không cần tạo monitor thật để hoàn thành phần thiết kế này.

### Phần D: So sánh model hoặc thuật toán

Trong dữ liệu học:

1. Giữ nguyên query nguồn.
2. So linear default và một model khác.
3. Chọn giai đoạn có bước thay đổi và giai đoạn bình thường.
4. Ghi mép dải có chạm threshold không, tại khoảng nào.
5. Nếu có mùa vụ rõ, thử seasonal với lịch sử đủ điều kiện.
6. Ghi model phù hợp câu hỏi hơn và bằng chứng.

Không chọn theo việc ít cảnh báo nhất. Cần xem cả khả năng phát hiện rủi ro có thời gian xử lý.

### Phần E: Bàn giao một forecast alert

Viết thông báo theo mẫu:

```text
Tài nguyên và scope:
Metric và đơn vị:
Giá trị hiện tại:
Ngưỡng dự báo:
Horizon:
Hướng và mép dải liên quan:
Thời điểm ghi nhận forecast:
Bằng chứng cần kiểm tra:
Hành động đầu tiên:
Chủ sở hữu và runbook:
```

Nếu gửi thử trong sandbox, chỉ dùng đích được phép. Kiểm tra đường gửi không thay việc xác minh forecast và mô hình dữ liệu.

### Phần F: Đánh giá sau một hành động giả định

Giả sử cảnh báo dẫn tới cleanup 100 GiB. Hãy ghi:

- Trạng thái và dự báo trước hành động.
- Mức thay đổi dung lượng thật.
- Tốc độ tăng sau đó.
- Dự báo mới tại thời điểm đánh giá.
- Rủi ro còn lại.
- Vì sao không thể chấm cảnh báo là sai chỉ vì threshold không còn bị chạm.

## 17. Câu hỏi tự kiểm tra

1. Forecast monitor bổ sung điều gì so với threshold trên giá trị hiện tại?
2. Vì sao mép dải có thể vượt ngưỡng khi đường tham khảo chưa vượt?
3. Tăng deviations ảnh hưởng thế nào đến điều kiện xét mép dải?
4. History, forecast horizon và evaluation frequency khác nhau ở đâu?
5. Linear default, simple và reactive tạo đánh đổi gì?
6. Seasonal forecast cần tối thiểu bao nhiêu chu kỳ theo tài liệu?
7. Vì sao metric sau resize cần được xem lại?
8. Với free_bytes, vì sao thường xét min(next_*) và <=?
9. Tại sao không nên fill zero cho dữ liệu thiếu một cách mặc định?
10. Dùng trung bình nhiều volume có thể che điều gì?
11. Vì sao cần lưu thời điểm và cấu hình khi đánh giá chất lượng forecast?
12. Không chạm threshold sau can thiệp có đủ chứng minh cảnh báo sai không?

Một forecast monitor có ích khi dữ liệu có thể dự báo, ngưỡng có ý nghĩa, horizon đủ cho hành động và người nhận hiểu dải đang nói gì. Cấu hình đó hỗ trợ chuẩn bị trước rủi ro, còn việc xác minh nguyên nhân và lựa chọn biện pháp vẫn dựa trên dữ liệu cùng quy trình vận hành của hệ thống.
