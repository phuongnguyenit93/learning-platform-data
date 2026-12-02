# Timeshift, smoothing, anomaly và forecast trong phân tích

Một đường metric dao động mạnh khiến bạn khó nhìn xu hướng. Một dịch vụ có giờ cao điểm đều đặn nên ngưỡng cố định báo quá nhiều. Một ổ đĩa tăng dung lượng sử dụng mỗi ngày khiến đội vận hành muốn biết còn bao lâu trước khi chạm mức cần xử lý. Những câu hỏi này cần các cách phân tích khác nhau.

Trong Datadog, **timeshift** giúp đối chiếu với một khoảng quá khứ, **smoothing** giúp nhìn xu hướng bằng cách làm mượt, **anomaly** tìm hành vi khác với mức kỳ vọng của mô hình, còn **forecast** ước lượng diễn biến tương lai theo giả định từ dữ liệu đã có.

Bài học giải thích khi nào dùng từng công cụ, cách đọc truy vấn minh họa và những điều kiện cần kiểm tra. Các hàm cùng tham số phải phù hợp với kiểu metric, phiên bản và nơi truy vấn đang sử dụng. Không xem một đường mô hình là bằng chứng nguyên nhân hoặc lời đảm bảo về tương lai.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Chọn timeshift, smoothing, anomaly hoặc forecast theo câu hỏi phân tích.
- Phân biệt so sánh quá khứ với dự báo tương lai.
- Giải thích tác động của làm mượt tới đỉnh, độ trễ và cảnh báo.
- Đọc dải anomaly hoặc forecast mà không gán mức chắc chắn tùy ý.
- Nhận diện ảnh hưởng của mùa vụ, thay đổi baseline, missing và tag.
- Kiểm chứng mô hình bằng khoảng lịch sử chưa dùng để lựa chọn hoặc huấn luyện.
- Kết hợp kết quả phân tích với dữ liệu vận hành và mục tiêu dịch vụ.

Bạn nên hiểu metric type, rollup, tập nguồn và đơn vị. Các metric trong ví dụ là tên lab, không yêu cầu bật monitor hoặc thay hệ thống production.

## 2. Bốn công cụ trả lời bốn câu hỏi

| Công cụ | Câu hỏi chính | Kết quả giúp làm gì? | Điều không tự chứng minh |
| --- | --- | --- | --- |
| Timeshift | Cùng thời điểm tương đối ở quá khứ trông thế nào? | So sánh hình dạng và mức hoạt động | Hai khoảng có cùng điều kiện hoặc nguyên nhân |
| Smoothing | Xu hướng bớt nhiễu của chuỗi là gì? | Nhìn mức nền và biến động dài hơn | Đỉnh ngắn không còn quan trọng |
| Anomaly | Hành vi hiện tại có khác mức kỳ vọng của mô hình không? | Thu hẹp thời điểm và nhóm cần kiểm tra | Hệ thống đang lỗi hoặc đã tìm được nguyên nhân |
| Forecast | Nếu giả định của mô hình còn phù hợp, giá trị tương lai có thể ra sao? | Lập kế hoạch và đánh giá nguy cơ | Tương lai sẽ xảy ra đúng như đường dự báo |

Có thể dùng kết hợp, nhưng mỗi lớp biến đổi phải có mục đích. Một query quá nhiều hàm sẽ khó giải thích khi kết quả khác kỳ vọng.

## 3. Chuẩn bị hợp đồng dữ liệu trước khi thêm hàm

Kiểm tra những thông tin sau:

```text
Metric đo đại lượng nào và đơn vị gì?
Một điểm hoặc quan sát đại diện cho gì?
Tập nguồn, môi trường và dịch vụ là gì?
Nhịp dữ liệu và rollup hiện tại ra sao?
Có missing, dữ liệu muộn hoặc đổi tag không?
Có thay đổi định nghĩa hoặc cách thu thập trong lịch sử không?
```

Nếu một nửa nguồn gửi ms còn nửa còn lại gửi giây, không hàm anomaly nào sửa được ngữ nghĩa. Nếu mất một nhóm instance tải cao, đường metric có thể giảm dù hệ thống không thực sự cải thiện.

Mô hình học từ dữ liệu được cung cấp. Chất lượng dữ liệu và độ ổn định của phạm vi là điều kiện đầu vào, không phải việc được mô hình tự bảo đảm.

## 4. Timeshift: đưa quá khứ lên cùng trục so sánh

Ví dụ xem gauge hiện tại:

```text
avg:lab.queue_depth{env:lab,service:checkout-worker}
```

Một ví dụ dịch dữ liệu tuần trước để đối chiếu:

```text
timeshift(avg:lab.queue_depth{env:lab,service:checkout-worker}, -604800)
```

604.800 giây là bảy ngày theo độ dài giây cố định. Hàm minh họa lấy dữ liệu ở khoảng quá khứ và dịch để so trên trục đang xem; nó không biến dữ liệu tuần trước thành một dự báo được xác nhận.

### Khi timeshift hữu ích

- So lưu lượng với cùng khoảng tuần trước.
- Đối chiếu xu hướng sử dụng trước và sau một thay đổi.
- Kiểm tra một biến động có lặp theo lịch không.
- Tìm khác biệt giữa một khoảng bất thường và một khoảng nền.

### So sánh cần điều kiện tương đương

Tuần trước có thể khác về số instance, chiến dịch bán hàng, ngày nghỉ, loại request hoặc phiên bản. Một đường cao hơn chưa đủ để kết luận hiệu năng xấu hơn.

Với độ trễ, kiểm tra tập route và lưu lượng. Với dung lượng, kiểm tra tài nguyên có được mở rộng hoặc dọn dữ liệu trong khoảng giữa không.

## 5. Căn chỉnh thời gian và dữ liệu thiếu trong timeshift

Dịch đúng số giây không luôn đồng nghĩa cùng giờ nghiệp vụ địa phương. Múi giờ và thay đổi giờ theo mùa ở những nơi có áp dụng có thể làm so sánh lệch lịch.

Nếu công cụ có khả năng căn chỉnh theo lịch hoặc múi giờ, kiểm tra lựa chọn phù hợp với câu hỏi. Ghi rõ bạn đang so theo số giây cố định hay theo một mốc lịch.

### Bộ lọc tag cũng áp dụng lên dữ liệu quá khứ

Nếu lọc một version mới vừa triển khai, tuần trước có thể không có cùng version. Timeshift trống có thể là không có chuỗi phù hợp, không phải giá trị quá khứ bằng 0.

Tên service, route hoặc tag đổi trong lịch sử cũng có thể làm hai đường đại diện hai tập nguồn khác nhau.

### Tính chênh lệch cần xử lý mẫu số

Một phép so phần trăm khái niệm:

```text
100 × (hiện tại - quá khứ) / quá khứ
```

Khi giá trị quá khứ bằng 0 hoặc missing, kết quả không thể được diễn giải như một tỷ lệ thay đổi thông thường. Với giá trị nền rất nhỏ, phần trăm có thể lớn dù chênh lệch tuyệt đối nhỏ.

Xem cả chênh lệch tuyệt đối, đơn vị và bối cảnh. Không điền zero vào dữ liệu quá khứ thiếu chỉ để công thức trả một con số.

## 6. Smoothing: làm rõ xu hướng bằng cách giảm dao động

Một phép trung bình trượt là ví dụ dễ hiểu. Mỗi điểm tổng hợp dữ liệu của một khoảng gần nhất.

Ví dụ hàm trên gauge:

```text
moving_rollup(avg:lab.queue_depth{env:lab,service:checkout-worker}, 300, 'avg')
```

Ý định là nhìn trung bình trượt theo khoảng 300 giây với ngữ nghĩa được hàm hỗ trợ. Cần kiểm tra rollup đầu vào và độ phân giải khả dụng để biết phép tính thực sự đang dùng những điểm nào.

### Lợi ích

- Giúp thấy xu hướng khi chuỗi có dao động ngắn.
- Hỗ trợ so sánh mức nền qua thời gian.
- Giảm ảnh hưởng thị giác của một số điểm nhiễu trong mục tiêu phân tích.

### Đánh đổi

- Đỉnh ngắn có thể thấp đi hoặc khó thấy.
- Thay đổi đột ngột có thể hiện ra từ từ.
- Một điểm bất thường có thể ảnh hưởng nhiều điểm của cửa sổ trượt.
- Kết quả phụ thuộc chiều dài và phương pháp làm mượt.

Giữ một góc nhìn nguồn hoặc độ phân giải phù hợp cạnh đường làm mượt khi điều tra sự cố. Không chỉ xem đường đã lọc rồi kết luận chưa từng có đỉnh.

## 7. Smoothing khác rollup và khác thay nhịp thu thập

Rollup theo bucket cố định, cửa sổ trượt và nhịp nguồn là những lớp khác nhau.

```text
Nhịp nguồn:
Khi nào dữ liệu được đo hoặc phát.

Rollup:
Cách các điểm được gom theo khoảng trong truy vấn.

Smoothing:
Một biến đổi để nhìn xu hướng từ dữ liệu đã có.
```

Tăng cửa sổ làm mượt không tạo thêm dữ liệu. Nó cũng không sửa missing hoặc nguồn đến muộn.

### Giữ đúng metric type

Avg trượt của gauge có thể có ý nghĩa về mức nền. Sum trên những cửa sổ count chồng nhau cần được đọc cẩn thận; cộng tiếp mọi kết quả có thể đếm cùng sự kiện nhiều lần.

Một gauge chứa P95 cục bộ sau làm mượt vẫn là biến đổi của các P95 đó. Nó không tự thành P95 của toàn bộ request trong cửa sổ dài hơn.

### Dùng để phân tích và dùng để cảnh báo cần đánh giá riêng

Một đường mượt dễ đọc không chứng minh nó thích hợp làm tín hiệu duy nhất cho cảnh báo. Độ trễ hoặc việc che đỉnh có thể không đáp ứng mục tiêu phản ứng.

Chọn theo tác động cần phát hiện và kiểm tra bằng tình huống có dữ liệu đại diện.

## 8. Anomaly: khác kỳ vọng của mô hình

Anomaly detection xây dựng một mức kỳ vọng hoặc dải hành vi từ dữ liệu theo thuật toán và cấu hình. Điểm ngoài dải là dấu hiệu cần xem xét, không tự là sự cố.

Ví dụ hình dạng truy vấn:

```text
anomalies(avg:lab.queue_depth{env:lab,service:checkout-worker}, 'basic', 2)
```

Đây là ví dụ để hiểu cấu trúc hàm. Thuật toán, độ rộng dải và các lựa chọn bổ sung phải được chọn từ hành vi dữ liệu thật.

Datadog có những thuật toán như `basic`, `agile` và `robust` trong các ngữ cảnh được hỗ trợ. Chúng khác về cách xác định baseline, mùa vụ hoặc mức thích nghi; không phải ba mức chính xác có thể xếp hạng cho mọi metric.

### Chọn theo đặc tính chuỗi

| Đặc tính cần xem xét | Câu hỏi lựa chọn |
| --- | --- |
| Không có mùa vụ rõ | Một baseline không mùa vụ có phù hợp không? |
| Có nhịp ngày hoặc tuần | Thuật toán và cấu hình có mô tả chu kỳ cần dùng không? |
| Baseline thay đổi nhanh | Cần thích nghi nhanh đến đâu, có nguy cơ coi sự cố kéo dài là bình thường không? |
| Nhiều điểm nhiễu hoặc thay đổi ngắn | Cần ổn định tới đâu, có nguy cơ phản ứng quá chậm không? |

Trong các mô hình hỗ trợ mùa vụ, cần đủ lịch sử và đủ chu kỳ lặp theo yêu cầu cụ thể. Không áp một số ngày tối thiểu chung cho mọi thuật toán hoặc mọi lựa chọn seasonality.

## 9. Anomaly không đồng nghĩa xấu, normal không đồng nghĩa an toàn

Lưu lượng tăng ngoài baseline có thể do một chiến dịch thành công. Queue giảm mạnh có thể do worker xử lý tốt hơn hoặc đầu vào ngừng tới. Một tỷ lệ lỗi cao đều đặn có thể trở thành hành vi thường thấy nhưng vẫn không đáp ứng mục tiêu dịch vụ.

Tách ba câu hỏi:

```text
Có khác hành vi kỳ vọng không?

Có gây tác động không chấp nhận được không?

Nguyên nhân là gì?
```

Anomaly chủ yếu hỗ trợ câu đầu. Cần tín hiệu trải nghiệm, ngưỡng vận hành và điều tra để trả lời hai câu còn lại.

### Độ rộng dải không phải lời đảm bảo xác suất đơn giản

Tham số điều khiển dải có thể ảnh hưởng độ nhạy. Không tự diễn giải một giá trị như “chắc chắn bao phủ 95% tình huống tương lai” nếu chưa có cơ sở về mô hình và giả định.

Dải rộng có thể ít báo hơn nhưng bỏ sót thay đổi. Dải hẹp có thể nhạy nhưng nhiều thông báo. Đánh giá theo dữ liệu cùng hành động cần thực hiện.

### Chia nhóm có thể thay đổi bài toán

Chuỗi tổng toàn dịch vụ có thể mượt hơn từng nhóm ít request. Group theo một chiều có nhiều giá trị tạo nhiều chuỗi với lịch sử ngắn hoặc dữ liệu thưa.

Không mặc định cùng cấu hình anomaly phù hợp cho mọi nhóm. Kiểm tra số mẫu, độ mới và độ ổn định của từng phạm vi.

## 10. Forecast: dự báo có điều kiện từ lịch sử

Forecast ước lượng giá trị tương lai theo mô hình và dữ liệu đã quan sát.

Ví dụ hình dạng truy vấn:

```text
forecast(avg:lab.disk_used_percent{env:lab}, 'linear', 2)
```

Đây là minh họa cấu trúc hàm cho một gauge xu hướng. Các tùy chọn lịch sử, mô hình, chu kỳ hoặc dải dự báo cần theo khả năng được hỗ trợ và được kiểm chứng cho nhu cầu.

### Khi forecast hữu ích

- Ước lượng thời gian còn lại tới ngưỡng dung lượng.
- Lập kế hoạch mở rộng hoặc xử lý trước một xu hướng tăng.
- So sánh những kịch bản dưới giả định rõ ràng.
- Xác định khi nào cần kiểm tra lại capacity plan.

### Forecast khác timeshift

Timeshift đưa một khoảng đã xảy ra lên để so sánh. Forecast tạo một ước lượng cho khoảng chưa xảy ra dựa trên mô hình. Hai đường có thể cùng xuất hiện nhưng có mức bằng chứng khác nhau.

Không gọi sự giống nhau giữa hôm nay và tuần trước là một dự báo đã được kiểm chứng cho tuần tới.

## 11. Dự báo ngưỡng cần giữ đơn vị và giả định

Ví dụ một phép tính tay đơn giản:

```text
Dung lượng dùng hiện tại: 40%.
Mức cần xử lý theo giả định: 80%.
Xu hướng: tăng 1,5 điểm phần trăm mỗi ngày.

Thời gian tới ngưỡng ≈ (80 - 40) / 1,5 ≈ 26,7 ngày.
```

Đây là kịch bản tuyến tính, không phải kết luận chắc chắn. “1,5 điểm phần trăm” khác tăng 1,5% tương đối theo kiểu lũy tiến.

Những điều có thể làm giả định không còn phù hợp:

- Dọn dữ liệu hoặc thay chính sách lưu giữ.
- Thêm dung lượng hoặc chuyển workload.
- Lưu lượng và kích thước dữ liệu đổi.
- Cơ chế giới hạn làm hệ thống không còn tuyến tính khi gần đầy.
- Định nghĩa metric hoặc tập nguồn thay đổi.

Một mô hình không bị ràng buộc vật lý có thể cho giá trị ngoài phạm vi có ý nghĩa, như phần trăm lớn hơn 100. Điều đó cần được diễn giải theo giới hạn mô hình và hành vi hệ thống, không chỉ che bằng cách cắt trục biểu đồ.

### Dải dự báo phản ánh bất định theo mô hình

Một đường giữa không nên được đọc riêng khỏi dải và giả định. Chân trời xa thường có nhiều bất định hơn, đồng thời thay đổi chưa có trong lịch sử có thể không được mô hình dự đoán.

Khi lập kế hoạch, ghi những kịch bản vận hành ảnh hưởng kết quả và thời điểm cần cập nhật dự báo. Không tự động thay cấu hình production chỉ vì một đường forecast cắt ngưỡng.

## 12. Missing, late data và thay baseline ảnh hưởng cả bốn công cụ

| Vấn đề đầu vào | Hệ quả có thể gặp |
| --- | --- |
| Điền zero vào gauge bị mất mẫu | Tạo một mức giảm giả cho smoothing, anomaly hoặc forecast |
| Dữ liệu tới muộn | Kết quả lịch sử có thể thay đổi khi truy vấn lại |
| Snapshot nguồn cũ được đọc lại | Chuỗi trông mới nhưng không phản ánh cập nhật thật |
| Đổi service hoặc tag | Cắt lịch sử hoặc thay tập nguồn |
| Thêm nhiều instance | Tổng tăng dù tải mỗi instance không đổi |
| Đổi loại metric hoặc đơn vị | Lịch sử trước và sau không cùng hợp đồng |
| Thay loại request | Độ trễ thay đổi vì thành phần công việc |

Trước khi điều chỉnh mô hình để “hợp đường”, kiểm tra nguồn và query. Một baseline sai vì thiếu dữ liệu không nên được sửa bằng làm mượt mạnh hơn.

### Ngưỡng vận hành vẫn có vai trò

Với giới hạn rõ như gần hết dung lượng hoặc lỗi vượt mức chấp nhận, một ngưỡng có cơ sở giúp bảo vệ dịch vụ ngay cả khi mô hình xem đó là hành vi quen thuộc.

Anomaly và forecast bổ sung bối cảnh, không tự thay thế mọi điều kiện đã biết.

## 13. Kiểm chứng bằng lịch sử chưa dùng để lựa chọn

Một phép kiểm tra dự báo có thể mô phỏng thời điểm quá khứ:

```text
Chọn mốc T.
Chỉ dùng dữ liệu trước T theo cách mô hình cho phép.
Dự báo một khoảng sau T.
So với dữ liệu thực sự xảy ra trong khoảng đó.
```

Không để dữ liệu tương lai lọt vào bước huấn luyện, chọn tham số hoặc đánh giá mà vẫn gọi đó là kết quả dự báo thực tế.

### Đánh giá forecast

Xem sai số theo đơn vị gốc, sai lệch có hệ thống, thời điểm cắt ngưỡng và mức hữu ích cho quyết định. Một sai số trung bình nhỏ có thể vẫn bỏ lỡ một giai đoạn quan trọng.

Các thước đo phần trăm cần xử lý giá trị bằng hoặc gần zero. Không dùng một chỉ số chỉ vì nó trả con số đẹp.

### Đánh giá anomaly

Dùng những sự kiện đã biết và khoảng bình thường đại diện:

- Có phát hiện các sự cố quan trọng không?
- Có nhiều thông báo không cần hành động không?
- Phát hiện sớm hay muộn so với tác động?
- Có đang phát hiện đổi tag hoặc mất nguồn thay vì vấn đề ứng dụng không?

Đếm số episode hoặc hành động vận hành phù hợp, không chỉ đếm mọi điểm ngoài dải như những sự cố độc lập.

### Kiểm tra nhiều bối cảnh

Gồm ngày thường, ngày cao điểm, giai đoạn đổi phiên bản và thời gian ít tải nếu chúng liên quan. Đừng chọn duy nhất một đoạn lịch sử thuận lợi rồi coi cấu hình phù hợp lâu dài.

## 14. Tình huống tổng hợp: queue tăng trong giờ cao điểm

Một queue có đỉnh mỗi chiều. Hôm nay queue tăng cao hơn mọi ngày và có backlog kéo dài.

Có thể dùng các góc nhìn:

1. **Timeshift:** so với cùng khoảng tuần trước, kiểm tra lịch và lưu lượng có tương đương không.
2. **Smoothing:** xem mức nền tăng kéo dài, đồng thời giữ đường chưa làm mượt để thấy đỉnh.
3. **Anomaly:** xem hành vi có khác dải kỳ vọng của một mô hình phù hợp mùa vụ không.
4. **Forecast:** chỉ khi xu hướng đủ phù hợp, ước lượng nguy cơ chạm ngưỡng trong kịch bản đã nêu.
5. **Dữ liệu vận hành:** xem tốc độ nhận, tốc độ xử lý, tuổi công việc, lỗi worker, tài nguyên và thay đổi triển khai.

Nếu cả bốn đường phân tích đều “đáng chú ý”, vẫn chưa biết vì sao queue tăng. Có thể đầu vào tăng, worker giảm năng lực hoặc dịch vụ phụ thuộc chậm. Cần điều tra bằng metrics, logs và traces phù hợp.

Sau hành động, xác nhận theo tác động: backlog có giảm, công việc có hoàn tất và thời gian chờ có trở về mức phù hợp không. Việc đường anomaly trở vào dải chưa tự chứng minh mọi hệ quả đã được xử lý.

## 15. Đưa kết quả vào cảnh báo có thể hành động

Một hàm phân tích trên dashboard khác một monitor đang gửi thông báo. Khi chuyển sang cảnh báo, cần kiểm tra thêm điều kiện, cửa sổ, hướng bất thường, dữ liệu thiếu và trách nhiệm phản ứng theo loại monitor được hỗ trợ.

Thông báo nên giải thích:

- Metric cùng phạm vi dịch vụ.
- Điều gì khác kỳ vọng hoặc nguy cơ nào được dự báo.
- Tác động cần kiểm tra.
- Đường dẫn tới dữ liệu và bước điều tra đầu tiên.
- Những giả định quan trọng của mô hình nếu liên quan.

Không viết thông báo như thể mô hình đã tìm được nguyên nhân. “Queue vượt dải kỳ vọng” cụ thể hơn một kết luận chưa được chứng minh rằng “cơ sở dữ liệu hỏng”.

Tần suất và độ nhạy cần được đánh giá qua giá trị hành động, không chỉ khả năng phát hiện nhiều điểm khác thường.

## 16. Cardinality, chi phí và độ phức tạp truy vấn

Mỗi group có thể tạo một chuỗi phân tích riêng. Group theo quá nhiều chiều làm dữ liệu thưa, lịch sử mỗi nhóm ngắn và kết quả khó đánh giá.

Chọn các chiều phục vụ hành động như service, vùng hoặc nhóm workload đã được chuẩn hóa. Tránh request ID hoặc user ID trong custom metrics.

Thêm smoothing, timeshift hoặc giảm số điểm hiển thị không tự giảm những tổ hợp đã được thu thập. Mức sử dụng metrics cần được đánh giá ở nguồn và theo mô hình sản phẩm, tách khỏi độ phức tạp biểu đồ.

Giữ query có thể giải thích. Nếu nhiều lớp biến đổi làm người trực không biết con số đang đại diện cho gì, chia thành các góc nhìn có tên rõ và kiểm chứng từng phần.

## 17. Mẫu ghi nhận một phân tích

```text
Câu hỏi vận hành:
Metric / kiểu / đơn vị:
Organization / site / môi trường:
Tập nguồn và tag:
Khoảng thời gian, múi giờ và rollup:

Công cụ: timeshift / smoothing / anomaly / forecast
Tham số và lý do chọn:
Mùa vụ hoặc lịch nghiệp vụ:
Phạm vi lịch sử:
Chất lượng dữ liệu và missing:
Thay đổi baseline đã biết:

Bằng chứng kiểm chứng:
Điều kết quả hỗ trợ:
Điều kết quả chưa chứng minh:
Quyết định hoặc bước kiểm tra tiếp theo:
Thời điểm cần đánh giá lại:
```

Không đưa secret hoặc dữ liệu người dùng không cần thiết vào ghi chú. Mục tiêu là để người khác tái hiện và đánh giá điều kiện áp dụng của kết luận.

## 18. Bài tập thực hành tư duy

Một dashboard dung lượng dùng tăng đều trong vài tuần. Tuần trước có một lần dọn dữ liệu lớn. Hôm nay một nhóm nguồn không còn gửi mẫu, nhưng query điền zero. Người vận hành làm mượt mạnh rồi dự báo và kết luận chưa cần mở rộng.

Hãy trả lời:

1. Những thay đổi nào làm lịch sử không còn đơn giản là một xu hướng ổn định?
2. Fill zero có thể tạo sai lệch gì?
3. Smoothing che hoặc làm trễ thông tin nào?
4. Timeshift tuần trước cần bối cảnh gì về lần dọn dữ liệu?
5. Forecast cần nêu những giả định nào trước khi dùng lập kế hoạch?
6. Cần kiểm tra dữ liệu và capacity thực tế nào độc lập với đường mô hình?
7. Bạn sẽ kiểm chứng forecast bằng một mốc lịch sử như thế nào để tránh dùng dữ liệu tương lai?

Bài làm đạt yêu cầu khi xử lý chất lượng đầu vào trước khi tinh chỉnh mô hình, giữ đơn vị và không dùng forecast như đảm bảo chắc chắn.

## 19. Tự kiểm tra

1. Timeshift khác forecast về loại bằng chứng như thế nào?
2. Vì sao bảy ngày theo giây chưa luôn là cùng giờ nghiệp vụ địa phương?
3. Smoothing giúp nhìn gì và có thể che gì?
4. Anomaly trả lời câu hỏi nào trước khi biết tác động hoặc nguyên nhân?
5. Normal theo baseline có thể vẫn không an toàn trong trường hợp nào?
6. Dải mô hình cần được diễn giải với những giả định gì?
7. Thay số instance, tag hoặc đơn vị ảnh hưởng lịch sử ra sao?
8. Kiểm chứng dự báo bằng quá khứ cần tránh loại rò rỉ dữ liệu nào?
9. Khi dùng cho cảnh báo, cần thêm những điều kiện nào ngoài query biểu đồ?

Hãy trả lời bằng mục tiêu phân tích, phạm vi dữ liệu và quyết định tiếp theo. Bốn công cụ hữu ích khi chúng giúp đặt câu hỏi rõ hơn và được đọc cùng bằng chứng vận hành của hệ thống.
