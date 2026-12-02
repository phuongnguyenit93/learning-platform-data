# Tạo dashboard và monitor thử nghiệm cho luồng dữ liệu

Một luồng telemetry chỉ thật sự hữu ích khi người vận hành có thể nhìn thấy tín hiệu và biết khi nào cần chú ý. Dashboard giúp quan sát và điều tra; monitor đánh giá điều kiện theo thời gian để tạo trạng thái cảnh báo. Hai thành phần này bổ sung cho nhau nhưng có cấu hình và tiêu chí kiểm chứng riêng.

Bài học dùng một tuyến JSON log đã hoạt động để tạo dashboard nhỏ và một log monitor thử nghiệm. Mục tiêu là chứng minh dữ liệu đi từ ứng dụng đến hình ảnh quan sát và trạng thái cảnh báo, bằng một sự kiện tổng hợp có phạm vi rõ.

## 1. Mục tiêu và điều kiện đầu vào

Sau bài học, bạn cần có bằng chứng rằng:

1. Dashboard hiển thị đúng dữ liệu thử.
2. Có thể mở một sự kiện để xem nội dung và thuộc tính.
3. Monitor dùng đúng truy vấn, phép đếm và cửa sổ đánh giá.
4. Sự kiện thử làm điều kiện cảnh báo thay đổi đúng kỳ vọng.
5. Khi điều kiện không còn thỏa, monitor phục hồi theo cấu hình.
6. Tuyến thông báo được kiểm chứng riêng nếu thuộc phạm vi thực hành.

Chuẩn bị:

- Một organization thực hành và quyền tạo tài nguyên tương ứng.
- Một ứng dụng hoặc nguồn thử phát JSON logs.
- Các logs có service, môi trường và một thuộc tính đánh dấu đợt thử.
- Dữ liệu phù hợp với nguồn mà log monitor có thể đánh giá.
- Một người hoặc nhóm chịu trách nhiệm cho dashboard và monitor thử.

Log monitor đánh giá logs đã được index trong phạm vi được hỗ trợ; không phải mọi vị trí lưu log có thể xem trong Explorer đều dùng được cho monitor. [Log Monitor](https://docs.datadoghq.com/monitors/types/log/)

## 2. Thiết kế một phép thử có thể tái hiện

Chọn một mã đợt thử riêng, ví dụ:

```text
flowtest-20261129-a
```

Trong bài, giá trị này được lưu ở thuộc tính lab_run. Hãy chọn mã mới cho mỗi lần thử và thay nhất quán trong nguồn phát, dashboard và monitor.

Phạm vi minh họa:

| Thuộc tính | Giá trị |
|---|---|
| service | learning-api |
| env | staging |
| lab_run | flowtest-20261129-a |
| event_type | observability_probe |
| synthetic | true |

Truy vấn toàn bộ đợt thử:

```text
service:learning-api env:staging @lab_run:flowtest-20261129-a
```

Truy vấn sự kiện lỗi:

```text
service:learning-api env:staging @lab_run:flowtest-20261129-a status:error
```

Dùng thuộc tính @lab_run để tìm riêng dữ liệu tổng hợp. Service và status là reserved attributes, còn thuộc tính riêng dùng tiền tố @. [Log Search Syntax](https://docs.datadoghq.com/logs/explorer/search_syntax/)

Không dùng một truy vấn chỉ có status:error cho toàn organization để thử một tuyến nhỏ. Khi phạm vi quá rộng, một lỗi thật khác có thể làm phép thử có kết quả gây nhầm lẫn.

## 3. Dashboard và monitor trả lời hai câu hỏi

| Thành phần | Câu hỏi | Đầu ra |
|---|---|---|
| Dashboard | Dữ liệu diễn biến ra sao trong phạm vi đang xem? | Biểu đồ, con số, danh sách sự kiện |
| Monitor | Điều kiện đã cấu hình có đang thỏa trong cửa sổ đánh giá không? | Trạng thái và sự kiện chuyển trạng thái |
| Thông báo | Người hoặc hệ thống được giao có nhận được thông tin không? | Bằng chứng gửi và nhận theo tuyến được cấu hình |

Một dashboard đẹp không chứng minh có monitor. Một monitor chuyển ALERT không tự chứng minh người trực đã nhận thông báo.

Tương tự, tính năng thử thông báo có thể kiểm tra cách trình bày và tuyến gửi, nhưng không tự chứng minh luồng log thật đã làm điều kiện monitor thay đổi.

## 4. Tạo một dashboard nhỏ

Từ danh sách dashboard, tạo dashboard mới, đặt tên và chọn bố cục phù hợp. Datadog hỗ trợ dashboard gồm nhiều loại widget để phân tích dữ liệu. [Dashboards](https://docs.datadoghq.com/dashboards/)

Tên minh họa:

```text
LAB - Learning API - Kiểm chứng luồng log
```

Thêm phần mô tả:

```text
Mục đích: kiểm chứng luồng JSON log của learning-api trong staging.
Dữ liệu: tổng hợp, lọc theo lab_run của đợt thử.
Chủ sở hữu: nhóm thực hành được giao.
Kết thúc: dọn hoặc chuyển giao tài nguyên sau bài tập.
```

Tên và mô tả cần giúp người khác nhận ra đây là tài nguyên thử. Không đặt tên gần giống dashboard production mà không có ngữ cảnh.

### 4.1. Widget số lượng log theo thời gian

Thêm một Timeseries widget:

1. Chọn nguồn Log Events hoặc nguồn logs tương ứng.
2. Dùng truy vấn toàn bộ đợt thử.
3. Chọn đếm logs.
4. Hiển thị dạng cột hoặc đường phù hợp.
5. Đặt tên “Log thử theo thời gian”.
6. Dùng khoảng thời gian cấp dashboard nếu phù hợp.

Timeseries có thể trình bày metrics, log events hoặc indexed spans theo thời gian. [Timeseries Widget](https://docs.datadoghq.com/dashboards/widgets/timeseries/)

Mục tiêu là thấy thời điểm có sự kiện, không phải tạo một đường phẳng bằng cách điền dữ liệu mà nguồn chưa phát.

### 4.2. Widget danh sách logs

Thêm List widget và chọn nguồn Logs:

- Dùng cùng truy vấn lab_run.
- Chọn các cột hữu ích như thời gian, service, status và message khi có.
- Sắp xếp để dễ tìm sự kiện mới.
- Đặt tên “Sự kiện của đợt thử”.

List widget hỗ trợ nguồn Logs và cho phép giới hạn danh sách bằng truy vấn; các lựa chọn nguồn phụ thuộc sản phẩm của organization. [List Widget](https://docs.datadoghq.com/dashboards/widgets/list/)

Danh sách giúp đối chiếu nội dung thay vì chỉ nhìn một tổng số. Mở một sự kiện để xác minh mã đợt thử, loại sự kiện và trạng thái.

### 4.3. Widget ngữ cảnh hạ tầng nếu đã có metrics

Nếu system metrics của host đã được xác minh, có thể thêm một biểu đồ CPU lọc đúng host:

```text
avg:system.cpu.user{host:learning-lab-01}
```

Thay hostname bằng giá trị thực. Widget này cung cấp ngữ cảnh; một sự kiện log thử không bắt buộc làm CPU tăng rõ rệt.

Không dùng thay đổi CPU làm tiêu chí chứng minh log monitor hoạt động.

### 4.4. Lưu và kiểm tra lại

Mở dashboard ở chế độ xem, xác nhận:

- Truy vấn không bị mất điều kiện môi trường.
- Các widget dùng đúng lab_run.
- Thời gian bao quanh đợt thử.
- Không có thời gian riêng ngoài dự định ở một widget.
- Người có quyền phù hợp có thể mở lại tài nguyên.

Bộ lọc dashboard giúp phân tích, không tự là cơ chế tách quyền dữ liệu.

## 5. Thiết kế monitor thử trước khi tạo

Bài này dùng một quy tắc đơn giản:

> Có ít nhất một log error của đúng đợt thử trong 5 phút gần nhất thì cảnh báo.

Mô hình toán học:

```text
C(t) = số log phù hợp trong cửa sổ 5 phút tính đến thời điểm đánh giá

ALERT khi C(t) > 0
OK khi C(t) = 0, theo chính sách dữ liệu thiếu đã chọn
```

Đây là ngưỡng phục vụ kiểm chứng tuyến. Nó không phải khuyến nghị ngưỡng production cho mọi lỗi ứng dụng.

Bản thiết kế:

| Tùy chọn | Giá trị thực hành |
|---|---|
| Loại monitor | Logs |
| Truy vấn | Log error của service, staging và lab_run đã chọn |
| Phép tính | Count của log events |
| Cửa sổ | 5 phút gần nhất |
| Điều kiện | Above 0 |
| Nhóm cảnh báo | Một phạm vi chung cho đợt thử, không group theo request |
| Dữ liệu thiếu | Đánh giá phù hợp với phép đếm và mục tiêu bài thử |
| Tên | Có tiền tố LAB và mô tả nguồn |
| Chủ sở hữu | Nhóm được giao |
| Thông báo | Chỉ tuyến thử đã được cho phép nếu cần kiểm chứng |

Không chọn một thuộc tính như request_id ở phần phép đo nếu mục tiêu là đếm sự kiện. Việc chọn thuộc tính có thể làm phép tính chuyển sang đếm giá trị duy nhất hoặc một dạng tổng hợp khác.

## 6. Tạo log monitor

Mở luồng tạo monitor mới và chọn Logs. Dùng truy vấn lỗi đã chuẩn bị, chọn count, cửa sổ và ngưỡng tương ứng.

Với count query, cấu hình mặc định của log monitor đánh giá dữ liệu không khớp là 0; có thể chọn chính sách hiển thị NO DATA nếu mục tiêu khác. Hãy xác nhận tùy chọn đang dùng thay vì suy ra từ màu trạng thái. [Log Monitor](https://docs.datadoghq.com/monitors/types/log/)

### 6.1. Đọc preview trước khi lưu

Preview giúp kiểm tra dữ liệu nguồn và cách điều kiện được đánh giá. Các góc nhìn Source Data và Evaluated Data phục vụ việc phân biệt dữ liệu với trạng thái. [Configure Monitors](https://docs.datadoghq.com/monitors/configuration/)

Trước khi lưu, trả lời:

1. Truy vấn có đúng service, môi trường và lab_run không?
2. Phép tính là số log, không phải trung bình một trường?
3. Cửa sổ đúng là 5 phút?
4. Điều kiện là lớn hơn 0?
5. Chính sách dữ liệu thiếu có phù hợp?
6. Có group hoặc trì hoãn đánh giá nào ngoài dự định không?
7. Quy tắc thông báo có thêm người nhận tự động nào không?

Nếu chưa phát sự kiện cho mã thử mới, preview không có log phù hợp là tình huống có thể dự kiến. Điều đó khác với việc truy vấn sai cú pháp.

### 6.2. Đặt tên và mô tả có hành động

Tên minh họa:

```text
LAB - learning-api staging - Log thử vượt 0
```

Mô tả:

```text
Mục tiêu: kiểm chứng luồng log tổng hợp của đợt flowtest-20261129-a.

Khi cảnh báo:
1. Mở dashboard LAB tương ứng.
2. Kiểm tra log có cùng lab_run và synthetic=true.
3. Đối chiếu thời gian phát và thời gian đánh giá.
4. Ghi kết quả bài thử; không xử lý như lỗi nghiệp vụ thật.

Chủ sở hữu: nhóm thực hành được giao.
```

Thông điệp monitor nên có tiêu đề rõ và nội dung đủ để người nhận hiểu cần kiểm tra gì. Việc gửi tới người dùng hoặc integration được cấu hình qua cơ chế notification tương ứng. [Notifications](https://docs.datadoghq.com/monitors/notify/)

Không sao chép một handle production vào monitor thử. Nếu bài tập chỉ kiểm chứng trạng thái, ghi rõ thông báo chưa nằm trong tiêu chí hoàn thành.

## 7. Phát sự kiện thử sau khi monitor sẵn sàng

Đảm bảo nguồn tệp đã được Agent thu với service và tag môi trường như thiết kế. Sau đó phát một sự kiện mới.

Ví dụ trên Linux, chạy bằng tài khoản có quyền ghi tệp đã chuẩn bị:

```bash
printf '%s\n' '{"status":"error","message":"Kiểm chứng monitor bằng lỗi giả lập","event_type":"observability_probe","lab_run":"flowtest-20261129-a","synthetic":true}' >> /var/log/learning-platform/application.json.log
```

Thay mã đợt thử và đường dẫn theo môi trường. Dòng JSON không có timestamp riêng trong ví dụ này; cần biết tuyến xử lý thời gian của organization đang dùng.

Lệnh ghi thêm một sự kiện vào tệp; nó không tạo sự cố thật của ứng dụng. Mức error phục vụ quy tắc thử đã mô tả.

Sau khi phát, ghi mốc thời gian và xác nhận dòng mới tồn tại tại nguồn. Nếu ứng dụng chưa ghi được tệp, chưa có bằng chứng để đánh giá phần sau của tuyến.

## 8. Kiểm chứng dashboard và monitor riêng từng bước

### 8.1. Dashboard

Chọn thời gian bao quanh lúc phát sự kiện:

1. Widget count có dữ liệu trong khoảng mong đợi.
2. List widget hiển thị đúng sự kiện.
3. Mở sự kiện để kiểm tra lab_run, status và message.
4. Ghi số sự kiện đã phát và số tìm được.

Nếu dashboard không có kết quả, mở cùng truy vấn trong Logs Explorer để phân biệt cấu hình widget với tuyến thu.

### 8.2. Monitor

Mở chi tiết monitor và kiểm tra lịch sử đánh giá:

- Có dữ liệu phù hợp trong nguồn monitor đánh giá không?
- Giá trị count có vượt ngưỡng không?
- Trạng thái có chuyển theo điều kiện không?
- Có tùy chọn trì hoãn hoặc lịch đánh giá nào cần tính đến không?

Không yêu cầu monitor phản ứng ngay tại thời điểm bạn nhấn Enter. Dữ liệu cần được tiếp nhận và monitor đánh giá theo cơ chế của nó.

Cũng không dùng số lần refresh dashboard làm cách tính số lần monitor đã đánh giá.

### 8.3. Thông báo nếu thuộc phạm vi

Kiểm tra cả cấu hình người nhận và bằng chứng ở nơi nhận được giao.

Nếu monitor đã ALERT nhưng không có thông báo mong đợi, tiếp tục xem tuyến thông báo, chính sách định tuyến, trạng thái mute hoặc downtime và các cấu hình liên quan.

Đây là lỗi ở một tiêu chí khác với việc monitor đã đánh giá dữ liệu. Ghi nhận chính xác phần đã thành công và phần chưa thành công.

## 9. Kiểm chứng phục hồi

Sau sự kiện thử, ngừng phát thêm log error với cùng lab_run. Khi những sự kiện đó không còn trong cửa sổ đánh giá, count có thể trở về 0 và monitor trở lại OK theo cấu hình.

Cần xác nhận:

1. Không có nguồn khác tiếp tục phát cùng mã.
2. Cửa sổ đánh giá đã đi qua dữ liệu thử.
3. Chính sách missing data đúng như dự định.
4. Không có độ trễ hoặc tùy chọn đánh giá làm thay đổi mốc dự kiến.
5. Lịch sử có trạng thái phục hồi tương ứng.
6. Thông báo phục hồi được nhận nếu đã cấu hình và thuộc bài thử.

Đừng ép trạng thái về OK bằng thao tác thủ công rồi báo rằng điều kiện đã phục hồi tự nhiên. Tiêu chí của bước này là monitor đánh giá lại dữ liệu theo thiết kế.

### 9.1. Vì sao dashboard còn lỗi nhưng monitor đã OK?

Dashboard có thể đang xem một giờ lịch sử, còn monitor chỉ đếm năm phút gần nhất. Sự kiện cũ vẫn nằm trong dashboard nhưng đã ra khỏi cửa sổ đánh giá.

Không có mâu thuẫn nếu hai khoảng khác nhau.

### 9.2. Vì sao dashboard đã thấp nhưng monitor còn ALERT?

Có thể widget trình bày từng khoảng nhỏ, trong khi monitor cộng số sự kiện trên toàn cửa sổ. Cũng có thể hai bên khác bộ lọc, nguồn lưu hoặc tùy chọn đánh giá.

Hãy so sánh truy vấn và phạm vi trước khi thay ngưỡng.

## 10. Ma trận kết quả thử

| Bước | Bằng chứng đạt |
|---|---|
| Nguồn phát | Có sự kiện mới với đúng lab_run |
| Thu thập | Agent nhận nguồn và không có lỗi chặn liên quan |
| Tìm kiếm | Explorer tìm được đúng sự kiện |
| Dashboard | Count và List cùng phản ánh đợt thử |
| Monitor | Query và count được đánh giá đúng |
| Kích hoạt | Có trạng thái ALERT do sự kiện thử |
| Phục hồi | Có trạng thái OK sau khi điều kiện không còn thỏa |
| Thông báo | Có bằng chứng gửi và nhận nếu nằm trong phạm vi |
| Kết thúc | Tài nguyên được dọn hoặc bàn giao rõ |

Không gộp các hàng thành một nhận xét chung như “cảnh báo đã chạy”. Ma trận cho biết phần nào của luồng đã thực sự được chứng minh.

## 11. Chẩn đoán những khác biệt phổ biến

| Hiện tượng | Điều cần kiểm tra |
|---|---|
| Explorer có log, dashboard không có | Truy vấn widget, thời gian, nguồn lưu và quyền |
| Dashboard có log, monitor không đếm | Phạm vi dữ liệu monitor hỗ trợ, index, query và cửa sổ |
| Count là 1 nhưng không ALERT | Toán tử, ngưỡng, tùy chọn và lịch đánh giá |
| ALERT xuất hiện trước khi thử | Mã lab_run đã có dữ liệu cũ hoặc query quá rộng |
| Một log gây nhiều cảnh báo | Grouping, nhiều monitor hoặc nguồn thu trùng |
| Monitor ALERT nhưng không có thông báo | Định tuyến, người nhận, mute, downtime và integration |
| Không phục hồi như dự kiến | Còn log phù hợp, khác cửa sổ hoặc chính sách missing data |
| Người khác mở dashboard thấy khác | Quyền, organization, thời gian hoặc biến lọc |
| Sau thử vẫn gây nhiễu | Tài nguyên chưa được kết thúc hoặc nguồn tiếp tục phát |

Khi điều tra, giữ lại cấu hình và mốc thời gian trước khi sửa. Đổi cả query lẫn ngưỡng cùng lúc sẽ làm khó xác định nguyên nhân.

## 12. Những giới hạn của monitor thử

Monitor trong bài chỉ chứng minh rằng một tập log tổng hợp có thể làm điều kiện thay đổi.

Nó chưa chứng minh:

- Mọi lỗi thật của dịch vụ đều được ghi.
- Nguồn log không thể gián đoạn.
- Ngưỡng phù hợp với production.
- Nhóm trực có đủ runbook để xử lý sự cố thật.
- Mức độ error của mọi ứng dụng được chuẩn hóa.
- Quy tắc có thể phát hiện việc mất toàn bộ telemetry.

Đặc biệt, count error bằng 0 có thể nghĩa là không có lỗi, hoặc nguồn không còn gửi log. Nếu cần phát hiện mất tín hiệu, thiết kế một cơ chế phù hợp với nguồn liên tục hoặc heartbeat, thay vì suy ra từ monitor lỗi này.

## 13. Quản lý tài nguyên sau bài thử

Ghi quyết định rõ:

- Giữ dashboard làm tài liệu thực hành có chủ sở hữu.
- Chuyển monitor thành tài nguyên dùng tiếp với phạm vi được xem xét.
- Hoặc xóa tài nguyên thử theo quy trình được giao.

Nếu giữ lại, cập nhật tên, mô tả, lab_run và tuyến thông báo để người khác không hiểu nhầm. Nếu chỉ mute một monitor nhưng vẫn giữ, ghi rõ đó là trạng thái tạm thời chứ chưa phải kết thúc vòng đời.

Không biến một monitor thử thành production chỉ bằng cách bỏ tiền tố LAB. Cần xem lại mục tiêu, độ bao phủ dữ liệu, ngưỡng, cửa sổ, missing data, người nhận và hành động vận hành.

Việc tạo dashboard và monitor không tự cài Agent hoặc bổ sung nguồn dữ liệu. Chất lượng của chúng vẫn phụ thuộc tuyến thu đã được xác minh.

## 14. Bài tập hoàn chỉnh

1. Chọn lab_run mới và ghi phạm vi.
2. Xác nhận logs thử có nguồn phù hợp với monitor.
3. Tạo dashboard có Timeseries count và List logs.
4. Tạo log monitor đếm error của đúng đợt thử.
5. Kiểm tra preview và cấu hình thông báo.
6. Phát một sự kiện tổng hợp mới.
7. Xác minh dữ liệu ở dashboard và trạng thái ALERT.
8. Ngừng phát, xác minh phục hồi theo cửa sổ.
9. Kiểm chứng thông báo nếu được giao.
10. Dọn hoặc bàn giao tài nguyên.

Báo cáo nên ghi query, lab_run, thời gian phát, thời gian quan sát, trạng thái chuyển đổi, liên kết tài nguyên và giới hạn. Không chứa thông tin xác thực.

## 15. Tự kiểm tra kiến thức

1. Dashboard, monitor và thông báo có ba tiêu chí thành công nào khác nhau?
2. Vì sao cần mã đợt thử riêng?
3. Đếm logs khác đếm số giá trị duy nhất của một thuộc tính như thế nào?
4. Cửa sổ dashboard và cửa sổ monitor khác nhau có thể tạo hiện tượng gì?
5. Tại sao một log nhìn thấy trong Explorer chưa chắc nằm trong nguồn monitor đánh giá?
6. Một nút thử thông báo có chứng minh điều kiện monitor đã được kích hoạt bởi dữ liệu thật không?
7. Vì sao ép trạng thái OK không thay thế kiểm chứng phục hồi?
8. Count error bằng 0 có đủ để xác nhận nguồn log khỏe không?
9. Những mục nào cần xem lại trước khi chuyển monitor thử thành production?
10. Sau bài thử, vì sao cần có quyết định về vòng đời tài nguyên?

Một phép thử hoàn chỉnh nối được nguồn phát, dữ liệu hiển thị, điều kiện đánh giá và hành động thông báo. Khi bạn có bằng chứng riêng cho từng phần, dashboard và monitor trở thành công cụ vận hành có thể kiểm chứng thay vì chỉ là cấu hình đã được lưu.