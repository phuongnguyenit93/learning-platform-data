# Độ phân giải, lưu giữ dữ liệu và rollup theo thời gian

Một đỉnh CPU có thể nhìn rất rõ khi xem 15 phút nhưng gần như biến mất khi xem một tuần. Điều đó chưa đủ để kết luận dữ liệu đã bị xóa. Có thể biểu đồ đang gom nhiều điểm vào một bucket lớn và lấy trung bình.

Ngược lại, thu hẹp biểu đồ về một giây cũng không tạo ra phép đo một giây nếu nguồn chỉ ghi trạng thái thưa hơn. Để đọc lịch sử đúng, cần phân biệt độ phân giải ở nguồn, khoảng gửi, khả năng dữ liệu còn được giữ và cách query tổng hợp theo thời gian.

## 1. Những khái niệm thời gian khác nhau

| Khái niệm | Câu hỏi |
|---|---|
| Chu kỳ đo ở nguồn | Nguồn thực sự quan sát hoặc phát mẫu bao lâu một lần? |
| Khoảng tổng hợp hoặc gửi | Các mẫu được gom và xuất theo khoảng nào? |
| Độ phân giải dữ liệu khả dụng | Có thể truy vấn chi tiết đến mức nào với loại dữ liệu đó? |
| Khoảng rollup | Mỗi điểm hiển thị đại diện một bucket dài bao lâu? |
| Retention | Dữ liệu còn được giữ và truy vấn trong thời gian bao lâu? |
| Tần suất refresh | Giao diện cập nhật kết quả bao lâu một lần? |

Các khoảng này có thể khác nhau. Một trang refresh thường xuyên không chứng minh nguồn đo thường xuyên tương ứng.

Datadog công bố thông tin về collection interval và minimum resolution theo nguồn. Không nên áp một giá trị duy nhất cho metrics Agent, trace metrics và mọi loại dữ liệu khác. [Datadog Data Collection and Resolution](https://docs.datadoghq.com/extend/guide/data-collection-resolution/)

## 2. Độ phân giải bắt đầu từ hợp đồng đo

### 2.1. Gauge có thể bỏ lỡ biến động giữa các mẫu

Giả sử một gauge CPU được chụp tại:

```text
09:00:00 -> 10%
09:00:15 -> 10%
```

Trong thời gian giữa hai mẫu, có thể đã có một đợt tăng ngắn mà cách đo không ghi nhận.

Một query lấy max của hai điểm trên vẫn chỉ có thể trả max của dữ liệu đã được ghi. Nó không biết đầy đủ mọi giá trị đã tồn tại giữa hai mốc.

Đây là giới hạn đo lường, khác với việc biểu đồ cố ý làm mượt dữ liệu có sẵn.

### 2.2. Count theo khoảng có giới hạn khác

Nếu ứng dụng đếm mọi sự kiện rồi gửi tổng của một khoảng, một burst ngắn vẫn có thể được phản ánh trong tổng. Tuy nhiên, bạn không nhất thiết biết thời điểm chính xác của từng sự kiện bên trong khoảng đó.

Vì vậy, “khoảng gửi dài” không có cùng hệ quả với mọi type:

| Cách đo | Thông tin có thể giữ | Thông tin có thể thiếu |
|---|---|---|
| Gauge chụp trạng thái | Trạng thái ở các lần đo | Biến động giữa các lần đo |
| Count sự kiện trong khoảng | Tổng sự kiện của khoảng | Thời điểm từng sự kiện |
| Rate đại diện khoảng | Cường độ theo khoảng và hợp đồng nguồn | Chi tiết biến động bên trong khoảng |
| Phân bố được ghi phù hợp | Đặc điểm phân bố của mẫu nhận | Những mẫu nguồn chưa ghi hoặc chưa gửi |

Không thể dùng một công thức rollup để phục hồi thông tin mà nguồn chưa cung cấp.

## 3. Rollup là tổng hợp theo thời gian

Rollup gom các điểm vào những bucket và dùng một phép tổng hợp như avg, min, max hoặc sum theo type phù hợp.

Ví dụ, trong một phút có sáu mẫu gauge cách đều:

| Vị trí mẫu | CPU |
|---|---:|
| 1 | 10% |
| 2 | 10% |
| 3 | 90% |
| 4 | 10% |
| 5 | 10% |
| 6 | 10% |

Một bucket một phút có thể cho:

```text
avg = (10 + 10 + 90 + 10 + 10 + 10) / 6 ≈ 23,33%
max = 90%
min = 10%
```

Cả ba kết quả đều đúng với những mẫu đã cho, nhưng trả lời những câu hỏi khác nhau.

- Avg cho biết mức trung bình của mẫu trong bucket.
- Max giữ giá trị lớn nhất đã quan sát.
- Min giữ giá trị nhỏ nhất đã quan sát.

Max không nói CPU ở mức 90% trong bao lâu. Avg cũng không chứng minh chưa từng có một đỉnh 90%.

## 4. Rollup tự động và rollup tùy chỉnh trong Datadog

Datadog tổng hợp dữ liệu để giới hạn số điểm cần trình bày. Khoảng mặc định phụ thuộc thời gian xem và cách hiển thị. Có thể dùng rollup để chọn cách tổng hợp và khoảng, nhưng khoảng tùy chỉnh phải tuân theo giới hạn query. [Rollup](https://docs.datadoghq.com/dashboards/functions/rollup/)

Với một host đã xác minh:

```text
avg:system.cpu.user{host:learning-lab-01}.rollup(avg,60)
```

đề nghị lấy trung bình theo bucket 60 giây.

Để xem giá trị lớn nhất theo thời gian trong bucket:

```text
avg:system.cpu.user{host:learning-lab-01}.rollup(max,60)
```

Ở đây, cố định một host giúp tập trung vào khác biệt theo thời gian. Trong một query nhiều host, phép tổng hợp theo nguồn còn ảnh hưởng kết quả.

### 4.1. Hai vị trí của phép tổng hợp

```text
avg:<metric>{scope}.rollup(max,60)
```

không có nghĩa chỉ có một phép max duy nhất.

Cần đọc riêng:

- Phạm vi và tổng hợp giữa các chuỗi nguồn.
- Phép tổng hợp các điểm theo thời gian.
- Chiều group by nếu có.

Nếu bạn đang hỏi “host nào có đỉnh cao nhất?”, việc trung bình nhiều host trước khi đọc biểu đồ có thể che host bất thường.

### 4.2. Khoảng nhỏ hơn không tự tạo thêm mẫu

Đặt rollup 1 giây không biến một nguồn thưa thành dữ liệu đầy đủ mỗi giây. Query còn chịu giới hạn nền tảng và dữ liệu nguồn.

Nếu biểu đồ có nhiều điểm hơn số mẫu bạn kỳ vọng, xem có interpolation hoặc cách trình bày nào đang tham gia không.

## 5. Retention khác độ phân giải hiển thị

Retention trả lời dữ liệu còn khả dụng trong bao lâu. Rollup trả lời query đang gom dữ liệu như thế nào.

Theo bảng mặc định của Datadog tại thời điểm soạn bài, Metrics có thời gian giữ tags và values là 15 tháng. Những loại dữ liệu khác như logs và spans có chính sách riêng. Khi thiết kế thực tế, đối chiếu loại dữ liệu và điều kiện áp dụng của tổ chức với tài liệu hiện hành. [Data Retention Periods](https://docs.datadoghq.com/data_security/data_retention_periods/)

Không suy ra các kết luận sau chỉ từ hình dạng một biểu đồ:

- Đường một tuần mượt hơn nghĩa là mọi điểm chi tiết đã bị xóa.
- Metric còn giữ nghĩa là raw logs hoặc từng trace cũng còn.
- Một dashboard được lưu nghĩa là dữ liệu của nó được giữ mãi.
- Truy vấn lịch sử không có kết quả nghĩa là chắc chắn đã hết retention.

### 5.1. Dữ liệu nguồn và dữ liệu dẫn xuất có thể khác vòng đời

Một metric được tạo từ logs hoặc traces có thể còn truy vấn được khi từng sự kiện nguồn không còn trong phạm vi lưu tương ứng.

Metric cho biết xu hướng hoặc tổng hợp, nhưng không tái tạo đầy đủ nội dung sự kiện, request hay thông báo lỗi đã mất.

Nếu có nhu cầu điều tra một sự kiện cụ thể sau thời gian dài, phải thiết kế loại dữ liệu và cơ chế lưu phù hợp từ trước.

### 5.2. Lưu dashboard không lưu một bản sao mọi điểm

Dashboard chủ yếu lưu cấu hình góc nhìn và query. Khi mở lại, dữ liệu phụ thuộc những gì còn khả dụng theo thời gian và phạm vi.

Ảnh chụp có thể giữ bằng chứng trực quan tại thời điểm xem, nhưng không thay thế một tập số liệu đầy đủ nếu cần phân tích lại bằng phép tính khác.

## 6. Độ phân giải lịch sử và nested queries

Không nên dùng một quy tắc đơn giản rằng “cứ dữ liệu cũ là chỉ còn một độ phân giải cố định”.

Datadog có nested queries để áp dụng nhiều lớp tổng hợp và hỗ trợ những góc nhìn lịch sử có độ phân giải cao hơn theo khả năng được hỗ trợ. [Nested Queries](https://docs.datadoghq.com/metrics/nested_queries/)

Khi cần xem một bất thường cũ:

1. Xác định metric và khoảng tuyệt đối.
2. Thu hẹp quanh mốc cần điều tra.
3. Kiểm tra rollup hiện tại và type.
4. Xem khả năng query được hỗ trợ.
5. Đối chiếu với dữ liệu khác còn khả dụng.
6. Ghi giới hạn về những gì có thể kết luận.

Nested query không tạo ra những mẫu nguồn chưa từng phát. Nó thay đổi cách làm việc với dữ liệu khả dụng, không vượt qua giới hạn của phép đo ban đầu.

## 7. Count và rate khi đổi bucket

Giả sử nguồn có rate ổn định 2 yêu cầu/giây và dữ liệu đủ theo hợp đồng:

```text
10 giây -> 20 yêu cầu
60 giây -> 120 yêu cầu
```

Dạng count theo bucket sẽ có giá trị lớn hơn khi bucket dài hơn, dù tốc độ không đổi.

Ví dụ xem lượng theo bucket cho metric đã được gửi đúng:

```text
sum:learning.requests.completed{env:staging}.as_count().rollup(sum,60)
```

Trước khi dùng, xác nhận type và đường gửi. as_count và as_rate có hành vi phụ thuộc type cùng metadata; chúng không phải cách sửa mọi metric thành đúng ý nghĩa. [Metric Type Modifiers](https://docs.datadoghq.com/metrics/custom_metrics/type_modifiers/)

### 7.1. Một burst có thể bị làm phẳng về rate

Giả sử counts của sáu khoảng 10 giây là:

```text
2, 2, 20, 2, 2, 2
```

Tổng một phút là 30 sự kiện, tương ứng rate chung 0,5/giây. Khoảng có 20 sự kiện lại có rate 2/giây.

Một query phút phù hợp để xem lưu lượng chung nhưng không mô tả đầy đủ cường độ của burst 10 giây.

Cần chọn độ phân giải theo câu hỏi thay vì chỉ giữ một biểu đồ cho mọi nhu cầu.

### 7.2. Tổng sự kiện và số điểm là hai đại lượng

Nếu mỗi điểm chứa count của một khoảng, cộng các count khác với đếm số điểm.

Có sáu điểm không có nghĩa chỉ có sáu request. Ngược lại, cộng các snapshot gauge không tự thành số sự kiện.

## 8. Bucket cố định và cửa sổ trượt

### 8.1. Bucket cố định

Dữ liệu được chia theo những khoảng có ranh giới. Một sự kiện sát ranh giới có thể rơi vào bucket khác với sự kiện ngay trước đó.

### 8.2. Cửa sổ trượt

Một phép tính có thể dùng dữ liệu trong khoảng gần nhất tính từ từng thời điểm. Nó giúp nhìn hành vi gần hiện tại nhưng làm các cửa sổ liên tiếp chồng lấn.

Vì vậy, không cộng tùy ý kết quả của nhiều cửa sổ trượt để tính tổng dài hạn: cùng dữ liệu có thể được dùng lại.

### 8.3. Mốc thời gian phải rõ

Khi chia sẻ kết quả, ghi:

- Bắt đầu và kết thúc.
- Múi giờ.
- Độ dài bucket.
- Phép tổng hợp.
- Khoảng nào chưa hoàn chỉnh.
- Query có dùng cửa sổ trượt hay không.

Một nhãn “trong ngày” còn cần xác định ngày theo múi giờ nào.

## 9. Bucket cuối chưa hoàn chỉnh

Nếu đang xem đến hiện tại, bucket mới nhất có thể chưa đủ dữ liệu.

Ví dụ, một bucket một phút mới đi qua 10 giây. Số sự kiện hiện có thấp hơn bucket trước chưa đủ chứng minh lưu lượng giảm.

Cần xem:

- Bucket đã hoàn tất chưa?
- Dữ liệu có đến muộn không?
- Query trình bày count hay rate?
- Có cơ chế điều chỉnh theo khoảng chưa hoàn chỉnh không?

Không tự nhân dữ liệu còn thiếu thành dự báo mà không nêu giả định. Một phần đầu phút không bảo đảm đại diện phần còn lại.

## 10. Interpolation và khoảng trống

Interpolation có thể tạo giá trị dùng trong query giữa những mẫu, theo cơ chế và tùy chọn được áp dụng. Nó hỗ trợ việc làm việc với các chuỗi không đồng bộ, nhưng không phải phép đo mới từ nguồn. [Interpolation and the Fill Modifier](https://docs.datadoghq.com/metrics/guide/interpolation-the-fill-modifier-explained/)

Ba tình huống cần phân biệt:

| Tình huống | Ý nghĩa |
|---|---|
| Một điểm đo bằng 0 | Nguồn báo giá trị 0 theo hợp đồng |
| Không có điểm | Chưa có bằng chứng mới trong phạm vi đó |
| Giá trị được nội suy hoặc điền | Query tạo biểu diễn theo cấu hình |

Một đường liền không tự chứng minh nguồn gửi liên tục. Khi kiểm chứng độ mới hoặc điều tra mất telemetry, cần xem dấu thời gian và cơ chế fill.

Ngược lại, một khoảng trống không tự chứng minh nguồn hạ tầng đã ngừng hoạt động; có thể đường thu hoặc xử lý gặp vấn đề.

## 11. Rollup trong monitor cần được xem riêng

Một biểu đồ phục vụ quan sát và một monitor có lịch đánh giá không phải cùng một cơ chế.

Rollup cố định có thể không khớp ranh giới cửa sổ monitor. Khi đánh giá trúng một bucket chưa hoàn chỉnh, kết quả có thể thiếu dữ liệu hoặc khác kỳ vọng. Tài liệu Datadog khuyến nghị tránh rollup không cần thiết trong monitor và xem evaluation delay khi dùng. [Troubleshooting No Data in Monitors](https://docs.datadoghq.com/monitors/guide/troubleshooting-no-data/)

### Ví dụ

Một monitor đánh giá cửa sổ ngắn nhưng query dùng bucket dài. Có thể chưa có đủ bucket hoàn chỉnh để đáp ứng cách đánh giá đã chọn.

Không sửa bằng cách giảm ngưỡng tùy ý. Cần đối chiếu:

- Khoảng thu của nguồn.
- Độ trễ dữ liệu.
- Rollup.
- Cửa sổ đánh giá.
- Tùy chọn đủ dữ liệu.
- Chính sách missing data.

Một dashboard hiển thị số liệu không tự chứng minh monitor dùng cùng cách tổng hợp.

## 12. Quy trình điều tra một đỉnh “biến mất”

Giả sử một đợt tăng CPU có ở ảnh chụp ca trực nhưng không rõ trên biểu đồ một tuần.

### Bước 1: Cố định cùng khoảng và phạm vi

Chọn cùng host, metric, múi giờ và thời điểm. Đừng so hai ảnh có bộ lọc khác nhau.

### Bước 2: Thu hẹp thời gian

Mở khoảng ngắn bao quanh bất thường. Kiểm tra số điểm và dấu thời gian.

### Bước 3: So avg với max theo thời gian

Nếu max giữ đỉnh còn avg thấp, giải thích được tác động tổng hợp. Vẫn cần biết đỉnh chỉ có trong một mẫu hay kéo dài.

### Bước 4: Xem tổng hợp theo nguồn

Nếu nhiều host bị gộp, tách host hoặc chiều phù hợp để xác định có nguồn bất thường bị trung bình che đi không.

### Bước 5: Đối chiếu loại dữ liệu

Nếu cần giải thích request cụ thể, tìm logs hoặc traces trong phạm vi còn khả dụng. Metrics tài nguyên không tự tái tạo nội dung request.

### Bước 6: Xác định giới hạn

Ghi phần nào được quan sát, phần nào bị tổng hợp ở query và phần nào không có trong dữ liệu nguồn. Không quy mọi giới hạn cho retention.

## 13. Chọn độ phân giải theo mục tiêu

| Mục tiêu | Điều cần ưu tiên |
|---|---|
| Xác minh nguồn mới gửi | Điểm mới, khoảng ngắn và ngữ cảnh đúng |
| Điều tra burst ngắn | Khoảng gần mốc, độ chi tiết và phép tổng hợp phù hợp |
| So sánh triển khai | Hai phía của mốc thay đổi và cùng phạm vi |
| Xem xu hướng dài hạn | Cách tổng hợp ổn định, đơn vị và mùa vụ |
| Báo cáo tổng sự kiện | Type đúng, cửa sổ rõ, lượng không trùng |
| Đặt ngưỡng monitor | Khoảng đánh giá phù hợp tốc độ và độ trễ nguồn |
| Điều tra lịch sử | Loại dữ liệu còn giữ và khả năng truy vấn tương ứng |

Tăng tần suất thu có thể dùng thêm tài nguyên và dữ liệu, nhưng không tự làm mọi câu hỏi được trả lời tốt hơn. Chọn tín hiệu và độ chi tiết theo hiện tượng cần quan sát.

Cũng cần giữ metadata về khoảng gửi đúng với nguồn, thay vì đổi để biểu đồ có nhiều điểm hơn.

## 14. Bài tập thực hành

### Yêu cầu 1: Lập bản đồ thời gian

Chọn một metric được giao và ghi chu kỳ nguồn, khoảng gửi nếu biết, phạm vi retention áp dụng, khoảng xem và rollup đang dùng.

Nếu chưa biết một mục, ghi chưa xác nhận thay vì suy ra từ đường biểu đồ.

### Yêu cầu 2: So sánh ba phép tổng hợp

Với một gauge phù hợp, cố định nguồn và thời gian. So avg, max và min theo một bucket được chọn. Giải thích mỗi kết quả.

### Yêu cầu 3: Đổi khoảng xem

Xem cùng metric trong một khoảng ngắn và dài hơn. Ghi rollup hoặc độ chia thay đổi ra sao và điều đó ảnh hưởng kết luận gì.

### Yêu cầu 4: Kiểm tra count/rate

Với metric có hợp đồng rõ, xem lượng theo bucket và dạng mỗi giây. Không nhầm cột count lớn hơn với lưu lượng tăng khi bucket dài hơn.

### Yêu cầu 5: Tìm giới hạn

Xác định một câu hỏi không thể trả lời từ metric hiện tại, chẳng hạn thời điểm chính xác từng request. Nêu loại dữ liệu khác cần có.

### Yêu cầu 6: Ghi bằng chứng

Báo cáo:

```text
Metric, type và nguồn:
Khoảng thời gian và múi giờ:
Chu kỳ nguồn hoặc khoảng gửi đã xác nhận:
Query và bộ lọc:
Rollup và phép tổng hợp:
Cách xử lý khoảng trống:
Retention áp dụng:
Kết quả quan sát:
Giới hạn kết luận:
```

## 15. Tự kiểm tra kiến thức

1. Chu kỳ đo, khoảng gửi, rollup và refresh khác nhau như thế nào?
2. Vì sao rollup một giây không tạo dữ liệu nguồn một giây?
3. Avg và max của một bucket giữ những thông tin nào khác nhau?
4. Một đường lịch sử mượt có đủ chứng minh điểm chi tiết đã bị xóa không?
5. Retention metric có bảo đảm raw logs và traces còn không?
6. Vì sao count theo bucket tăng khi bucket dài hơn dù rate không đổi?
7. Có thể cộng các cửa sổ trượt chồng lấn để tính tổng không?
8. Vì sao bucket cuối có thể thấp hơn những bucket đã hoàn chỉnh?
9. Giá trị nội suy khác điểm đo mới ở đâu?
10. Rollup có thể làm monitor khác dashboard theo những cách nào?

Độ phân giải và retention chỉ có ý nghĩa khi đặt cạnh hợp đồng nguồn cùng cách query. Giữ rõ các lớp thời gian giúp bạn phân biệt một biến động thực, một hiệu ứng tổng hợp và một giới hạn dữ liệu khi quan sát Datadog.