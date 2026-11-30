# Phân biệt missing data, giá trị zero và dữ liệu đến trễ

Một biểu đồ số request giảm về 0 có thể biểu thị không có lưu lượng. Nó cũng có thể là kết quả của cách truy vấn điền khoảng trống. Một đường gauge vẫn nằm ngang có thể là giá trị mới không đổi hoặc dữ liệu cũ đang được giữ để hiển thị. Nếu không phân biệt các trường hợp đó, dashboard và cảnh báo có thể tạo cảm giác hệ thống khỏe trong lúc mất telemetry.

Trong mô hình metrics, cần đọc riêng ba trạng thái: **có dữ liệu với giá trị 0**, **không có mẫu dữ liệu trong phạm vi đang xét**, và **mẫu đã phát sinh nhưng xuất hiện muộn**. Cách tổng hợp và biểu diễn trên Datadog có thể làm chúng trông giống nhau.

Bài học tập trung vào ý nghĩa của dữ liệu và truy vấn. Các bảng thời gian cùng giá trị đều là ví dụ, không phải mức trễ hoặc chu kỳ mặc định của Datadog.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt zero tại nguồn với zero do truy vấn tạo ra.
- Nhận diện khoảng trống của một chuỗi và việc không có chuỗi phù hợp.
- Giải thích tác động của interpolation, fill và cách tổng hợp.
- Đọc dữ liệu đến trễ theo timestamp thay vì chỉ thời điểm mở dashboard.
- Xử lý đúng tỷ lệ khi mẫu số bằng 0 hoặc bị thiếu.
- Thiết kế tín hiệu freshness và no-data theo nhịp dữ liệu mong đợi.
- Kiểm tra sự thay đổi tập nguồn khi số tổng hoặc trung bình đột ngột giảm.

Bạn nên biết gauge, count, rate và tag có ý nghĩa khác nhau. Bài học không yêu cầu thay một monitor production.

## 2. Ba trạng thái không thể thay thế nhau

| Trạng thái | Dữ liệu thực tế | Có thể suy luận gì? |
| --- | --- | --- |
| Zero | Có mẫu hợp lệ với giá trị 0 hoặc có phép tổng hợp bằng 0 được xác định rõ | Đại lượng được đo bằng 0 theo phạm vi và cách đo |
| Missing data | Không có mẫu phù hợp trong phạm vi đang xét | Chưa biết giá trị đại lượng chỉ từ khoảng trống đó |
| Late data | Mẫu xuất hiện muộn so với kỳ vọng hoặc điểm quan sát | Cần xem thời điểm sự kiện, đường xử lý và cách truy vấn |

Ví dụ số phần tử hàng đợi:

```text
queue_depth = 0
→ Đã quan sát một giá trị cho biết hàng đợi rỗng theo phép đo.

queue_depth không có mẫu
→ Chưa biết hàng đợi rỗng, nguồn lỗi hay đường thu thập bị gián đoạn.
```

Một giá trị 0 cũng chỉ có ý nghĩa nếu phép đo và pipeline đáng tin cậy. Nếu nguồn trả giá trị mặc định khi lỗi mà không ghi trạng thái, zero đó có thể là lỗi thiết kế dữ liệu.

### Hai nguồn của zero trên màn hình

- **Zero từ dữ liệu:** nguồn hoặc phép tổng hợp xác định được giá trị bằng 0.
- **Zero do biểu diễn:** truy vấn hoặc giao diện dùng 0 để xử lý khoảng không có mẫu.

Cả hai có thể vẽ cùng một điểm, nhưng mức bằng chứng về hệ thống khác nhau. Khi điều tra, phải biết zero đến từ đâu.

## 3. Missing có nhiều phạm vi

### Một chuỗi có khoảng trống

Bạn đã thấy metric của `host:a`, nhưng trong một cửa sổ không có mẫu mới của host đó. Cần kiểm tra nguồn và nhịp dự kiến.

### Một nhóm không còn xuất hiện

Dashboard group theo pod. Một pod kết thúc trong rollout và nhóm đó không còn dữ liệu mới. Đây có thể là vòng đời dự kiến, không phải mất thu thập.

### Không có chuỗi khớp truy vấn

Bạn lọc `env:production` nhưng nguồn mới gửi `env:prod`, hoặc đang xem sai organization. Dữ liệu có thể tồn tại ở phạm vi khác.

### Toàn bộ cửa sổ không có dữ liệu

Có thể metric chưa từng phát sinh, nguồn đã ngừng lâu hơn cửa sổ hoặc dữ liệu nằm ngoài phạm vi lưu giữ tương ứng. Một hàm xử lý khoảng trống không nhất thiết tạo được một chuỗi chưa có trong tập truy vấn.

Tách các phạm vi này trước khi dùng từ “mất dữ liệu”. Chúng cần những cách kiểm tra khác nhau.

## 4. Kỳ vọng dữ liệu phụ thuộc loại nguồn

| Nguồn | Khi không có hoạt động | Kỳ vọng cần xác nhận |
| --- | --- | --- |
| Gauge định kỳ | Có thể vẫn gửi giá trị, kể cả 0 | Nhịp phát mẫu và điều kiện thu thập |
| Counter theo sự kiện | Có thể không gửi increment mới | Cách pipeline biểu diễn cửa sổ không có sự kiện |
| Job theo lịch | Có thể im lặng ngoài giờ chạy | Lịch và kết quả thực thi |
| Metrics từ dữ liệu được chọn lọc | Một số sự kiện có thể không nằm trong tập quan sát | Sampling, lọc và ngữ nghĩa số liệu được tạo |
| Nguồn cập nhật snapshot | Nhiều lần đọc có thể lấy cùng nội dung | Thời điểm cập nhật thật của nguồn |

Không nhận một increment mới không tự chứng minh counter hoặc dịch vụ còn hoạt động. Nếu muốn dùng “không có sự kiện” như một kết luận, cần có bằng chứng về độ bao phủ của đường thu thập.

Tương tự, metric lỗi không phát mẫu khi không có lỗi có thể là thiết kế hợp lệ. Việc diễn giải thành zero cần gắn với giả định rằng instrumentation và pipeline vẫn hoạt động.

## 5. Ví dụ dữ liệu theo thời gian

Giả sử gauge hàng đợi có các tình huống sau:

| Timestamp của mẫu | Giá trị | Thời điểm người dùng có thể tìm thấy |
| --- | --- | --- |
| 10:00 UTC | 5 | 10:00:10 UTC |
| 10:01 UTC | 0 | 10:01:10 UTC |
| 10:02 UTC | 7 | 10:04:10 UTC |
| 10:03 UTC | Chưa xác nhận có mẫu | Chưa có bằng chứng |

Nếu mở dashboard lúc 10:03:30:

- Giá trị 0 ở 10:01 là một quan sát đã có.
- Ô 10:02 có thể đang trống, nhưng sau đó được biết là dữ liệu đến muộn.
- Ô 10:03 chưa đủ bằng chứng để biết chưa phát sinh, đang trễ hay có lỗi.

Không thể kết luận hai ô trống có cùng nguyên nhân chỉ vì chúng trông giống nhau.

### Dữ liệu đến muộn có thể làm thay đổi cái nhìn về quá khứ

Khi điểm 10:02 xuất hiện lúc 10:04:10, truy vấn lại khoảng cũ có thể cho kết quả khác. Khả năng tiếp nhận và biểu diễn dữ liệu muộn còn phụ thuộc API, giới hạn timestamp và sản phẩm.

Không giả định mọi dữ liệu muộn đều được chấp nhận hoặc một monitor đã đánh giá trước đó sẽ tự lặp lại mọi quyết định lịch sử. Cần hiểu hành vi của luồng và loại monitor đang dùng.

## 6. Timestamp nguồn, thời gian đọc và thời gian xuất hiện

Ba mốc thường cần phân biệt:

```text
Thời điểm giá trị có ý nghĩa tại nguồn.
Thời điểm collector đọc hoặc tạo mẫu gửi.
Thời điểm có thể tìm mẫu trong phép xem tại Datadog.
```

Không phải pipeline nào cũng cung cấp đủ cả ba. Ghi rõ bạn thực sự biết mốc nào trước khi tính độ trễ.

### Mẫu mới chưa chắc nội dung mới

Một integration có thể đọc lại snapshot cũ và gửi với thời gian thu thập mới. Biểu đồ có mẫu mới nhưng nội dung nguồn chưa được cập nhật.

Nếu freshness của dữ liệu nghiệp vụ quan trọng, cần quan sát thời điểm cập nhật nguồn hoặc tuổi snapshot, không chỉ thời điểm Agent gửi mẫu.

### Đồng hồ có thể làm sai cách hiểu

Sai múi giờ, đồng hồ nguồn lệch hoặc parse timestamp không đúng có thể làm dữ liệu trông cũ, muộn hoặc ở tương lai. Kiểm tra những yếu tố đó trước khi kết luận backend xử lý chậm.

Khi chia sẻ bằng chứng, dùng thời gian có múi giờ và khoảng tuyệt đối để người khác tái hiện.

## 7. Interpolation và fill thay đổi hình dạng biểu đồ

Interpolation tạo giá trị biểu diễn giữa các mẫu theo một phương pháp. Fill có thể dùng một quy tắc để xử lý khoảng trống trong phạm vi được hỗ trợ.

Ví dụ về các cách biểu diễn:

| Cách xử lý | Hình dạng có thể thấy | Điều không được suy ra |
| --- | --- | --- |
| Nội suy giữa điểm | Đường nối liên tục | Mỗi vị trí trên đường đều là mẫu nguồn thật |
| Giữ giá trị trước | Đường nằm ngang | Nguồn vừa xác nhận lại cùng giá trị |
| Điền zero | Đường giảm về 0 | Đại lượng thực sự bằng 0 |
| Giữ khoảng trống | Đường bị ngắt | Nguyên nhân chắc chắn là nguồn lỗi |

Những cách biểu diễn có mục đích khác nhau. Điều quan trọng là không để hình vẽ thay thế trạng thái dữ liệu.

### Xem gauge với interpolation được tắt khi cần điều tra

Một ví dụ truy vấn gauge Datadog:

```text
avg:lab.queue_depth{env:lab}.fill(null)
```

Ý định là xem chuỗi mà không dùng interpolation kiểu fill cho gauge trong phạm vi tương ứng. Truy vấn vẫn chịu cách tổng hợp theo thời gian, nguồn và độ phân giải của dữ liệu; nó không biến mọi điểm hiển thị thành raw event nguyên bản.

Tên metric trong ví dụ cần được thay bằng metric lab phù hợp. Kiểm tra cú pháp cùng khả năng của nơi truy vấn trước khi áp dụng.

## 8. Dùng default_zero với giả định rõ ràng

Bạn có thể gặp hàm:

```text
default_zero(avg:lab.queue_depth{env:lab})
```

Hàm này liên quan cách xử lý những khoảng không có dữ liệu trong tập chuỗi và phạm vi được hỗ trợ. Hành vi còn liên quan kiểu metric, interpolation và các bước tổng hợp.

Không xem nó là lệnh “tạo dữ liệu nguồn bằng 0 trong mọi trường hợp”. Đặc biệt, khi không có chuỗi hoặc toàn cửa sổ không có dữ liệu, không nên mặc định kết quả sẽ giống việc nguồn đã gửi zero đều đặn.

### Khi nào điền zero có thể có ý nghĩa?

Ví dụ một chỉ số sự kiện thưa có quy ước rằng không có sự kiện trong cửa sổ được bao phủ đầy đủ tương ứng số đếm 0. Cần biết đường thu thập còn hoạt động và phép tổng hợp đúng với hợp đồng dữ liệu.

### Khi nào có thể che sự cố?

Nếu gauge hàng đợi không gửi vì mất quyền đọc nguồn, điền zero có thể làm hàng đợi trông rỗng. Nếu metric lỗi bị mất riêng pipeline nhưng request vẫn có dữ liệu, điền zero vào lỗi có thể làm tỷ lệ lỗi trông tốt hơn thực tế.

Zero còn có thể thỏa điều kiện cảnh báo hoặc điều kiện bình thường tùy biểu thức. Không mặc định dùng `default_zero` luôn giải quyết no-data theo hướng mong muốn.

Thử trên dữ liệu lab có một khoảng mất mẫu đã biết trước khi đưa cách xử lý này vào monitor quan trọng.

## 9. Count và rate có quy tắc khác gauge

Các modifier như `.as_count()` hoặc `.as_rate()` có hành vi tổng hợp và căn chỉnh theo kiểu metric tương ứng. Không áp nguyên xi cách đọc gauge interpolation vào mọi truy vấn count hoặc rate.

Ví dụ hình dạng truy vấn:

```text
sum:lab.requests{env:lab}.as_count()
```

Kết quả cần được đọc theo kiểu nguồn, rollup, cửa sổ và dữ liệu thực sự còn có. Không dùng hình dạng truy vấn làm bằng chứng rằng pipeline đã nhận mọi request.

### Hai câu hỏi cần tách

```text
Trong dữ liệu và phạm vi tổng hợp này, số đếm là bao nhiêu?

Đường thu thập có bao phủ đầy đủ hoạt động của hệ thống không?
```

Một truy vấn có kết quả 0 có thể trả lời câu đầu theo quy tắc dữ liệu nhưng chưa tự trả lời câu sau. Tín hiệu heartbeat, trạng thái collector hoặc phép kiểm tra độc lập có thể cần thiết để đánh giá độ bao phủ.

Không sửa dữ liệu thiếu bằng cách đổi mọi metric thành gauge hoặc ép mọi khoảng về zero. Cần giữ đúng ngữ nghĩa của từng nguồn.

## 10. Tỷ lệ lỗi với mẫu số zero hoặc missing

Xét ba trường hợp:

| Tổng request | Request lỗi | Cách hiểu |
| --- | --- | --- |
| 100 | 0 | Tỷ lệ lỗi request là 0% nếu hai số có cùng phạm vi và độ bao phủ |
| 0 | 0 | Không có request trong phạm vi đã xác nhận; phép chia 0/0 không phải một tỷ lệ lỗi xác định |
| Missing | 0 hoặc missing | Chưa đủ dữ liệu để xác định tỷ lệ |

Gán 0% cho mọi trường hợp có thể làm dịch vụ không nhận request trông giống dịch vụ xử lý tốt 100 request.

### Chọn hành vi theo câu hỏi vận hành

Với dịch vụ chỉ có tải vào giờ nhất định, không có request có thể bình thường. Với dịch vụ kỳ vọng có lưu lượng liên tục, đó có thể là tín hiệu cần kiểm tra.

Hãy theo dõi lưu lượng, độ bao phủ và tỷ lệ lỗi như các câu hỏi liên quan. Không dùng một tỷ lệ duy nhất để diễn giải mọi trạng thái.

Khi tính tỷ lệ, giữ tử số và mẫu số cùng dịch vụ, môi trường, cửa sổ và cách tổng hợp. Không lấy lỗi của một nhóm chia cho request của nhóm khác hoặc trộn các cửa sổ có độ trễ dữ liệu khác nhau mà không đánh giá.

## 11. Missing một nguồn có thể làm số tổng hoặc trung bình giảm

Giả sử ba nguồn gauge đang có giá trị mới:

```text
A = 10
B = 20
C = 30
```

Tổng các mẫu là 60, trung bình là 20. Nếu C không còn mẫu mới trong phạm vi tổng hợp và truy vấn chỉ dùng A, B:

```text
Tổng phần quan sát được = 30
Trung bình phần quan sát được = 15
```

Biểu đồ giảm không nhất thiết có nghĩa toàn hệ thống đã giảm tải. Tập nguồn tham gia đã thay đổi.

Nếu có interpolation hoặc giữ giá trị cũ, hình dạng lại có thể khác. Do đó, khi điều tra một mức giảm đáng ngờ, kiểm tra:

- Những host, pod hoặc instance nào đang có dữ liệu mới?
- Tập nguồn được kỳ vọng có thay đổi do scale hoặc rollout không?
- Có thay tag khiến nguồn chuyển sang nhóm khác không?
- Truy vấn xử lý nguồn vắng mặt thế nào?

Không báo lỗi cho một pod đã được kết thúc theo kế hoạch chỉ vì chuỗi của pod đó dừng. Kỳ vọng cần gắn với inventory và vòng đời workload.

## 12. Đánh giá dữ liệu đến trễ theo từng chặng

Một cách kiểm tra thực tế:

1. Xác nhận mẫu hoặc sự kiện đã phát sinh ở nguồn.
2. Xác nhận collector đã đọc hoặc nhận dữ liệu.
3. Kiểm tra lỗi gửi, đệm hoặc backlog theo pipeline.
4. Xác nhận site, organization và phạm vi truy vấn.
5. Đối chiếu thời điểm mẫu và thời điểm xuất hiện.

Nếu chỉ thấy một cửa sổ trống, kết luận phù hợp là “chưa quan sát được dữ liệu”, chưa phải “dữ liệu đang trễ”.

Bằng chứng mạnh hơn là cùng một mẫu có dấu mốc hoặc ngữ cảnh rõ đã có ở nguồn, rồi xuất hiện muộn sau đó. Với metrics đã tổng hợp, việc đối chiếu có thể cần một phép thử nhỏ và hiểu ranh giới cửa sổ.

### Đệm có giới hạn

Một lỗi mạng có thể tạo độ trễ rồi được phục hồi. Nếu dữ liệu vượt giới hạn đệm hoặc bị loại, một phần sẽ không tới. Không coi mọi khoảng trống đều có thể được lấp khi chờ thêm.

Sampling, bộ lọc hoặc hết phạm vi lưu cũng khác dữ liệu đang chờ. Cần kiểm tra chính sách thay vì liên tục refresh.

## 13. Thiết kế tín hiệu freshness và độ bao phủ

Có thể bổ sung các tín hiệu có ý nghĩa rõ:

| Tín hiệu | Mục đích | Giới hạn |
| --- | --- | --- |
| Heartbeat định kỳ | Biết một thành phần còn phát tín hiệu theo nhịp | Cần hiểu nó đi qua những chặng nào |
| Lần thu thập thành công gần nhất | Đánh giá collector có đọc được nguồn | Chưa chứng minh mọi dữ liệu đã tới nơi truy vấn |
| Tuổi dữ liệu nguồn | Biết snapshot hoặc dữ liệu nghiệp vụ cũ đến đâu | Cần nguồn thời gian đáng tin cậy |
| Kiểm tra độc lập | Biết dịch vụ còn đáp ứng từ một điểm quan sát khác | Không bao phủ mọi tình huống người dùng |

Ví dụ metric tuổi dữ liệu có thể biểu diễn số giây từ lần cập nhật nguồn gần nhất, với giá trị là một số. Không đưa mỗi timestamp thành một tag mới.

Nếu chính collector ngừng chạy, metric tuổi dữ liệu cũng có thể mất mẫu. Vì vậy, cần xử lý no-data của tín hiệu freshness, không chỉ ngưỡng giá trị.

Heartbeat đi cùng đường dữ liệu giúp phát hiện đường đó im lặng, nhưng một heartbeat Agent không chứng minh instrumentation của mọi ứng dụng còn hoạt động. Chọn tín hiệu theo lớp muốn kiểm tra.

## 14. Cấu hình no-data và đánh giá trễ theo nhu cầu

Trước khi chọn hành vi no-data, ghi rõ:

```text
Nguồn nào được kỳ vọng phát đều?
Nhịp thực tế và độ trễ thường thấy là bao nhiêu?
Khoảng không dữ liệu nào cần hành động?
Có thời gian im lặng dự kiến không?
Ai xử lý nguồn và ai xử lý pipeline?
```

Tùy loại monitor, có thể có lựa chọn về cửa sổ, yêu cầu dữ liệu, độ trễ đánh giá hoặc thông báo no-data. Cần kiểm tra khả năng và ý nghĩa của đúng loại monitor.

### Đánh giá trễ có đánh đổi

Chừa thời gian cho dữ liệu đến muộn có thể giảm việc đánh giá một cửa sổ chưa đầy đủ. Nó đồng thời làm chậm phản ứng trước tác động thật.

Chọn dựa trên hành vi dữ liệu và mục tiêu dịch vụ. Không dùng một khoảng trễ lớn để che pipeline đang lỗi kéo dài.

### Kiểm tra ba kịch bản riêng

- Nguồn có gửi giá trị zero thật.
- Nguồn ngừng gửi mẫu trong phạm vi kiểm tra.
- Nguồn gửi hoặc làm dữ liệu xuất hiện muộn.

Cùng một cấu hình có thể phản ứng khác nhau ở ba kịch bản. Chỉ nhìn trạng thái khi có lưu lượng bình thường chưa đủ để xác nhận monitor đáng tin cậy.

## 15. Quy trình điều tra một biểu đồ giảm về zero

1. Xác nhận đúng organization, metric, tag, thời gian và đơn vị.
2. Đọc truy vấn để biết có fill, interpolation, modifier hoặc phép chia không.
3. Tìm bằng chứng zero từ nguồn hay từ cách biểu diễn.
4. Kiểm tra nhịp và loại nguồn: định kỳ, theo sự kiện hay theo lịch.
5. So sánh tập nguồn hiện có với tập được kỳ vọng.
6. Kiểm tra trạng thái collector và lỗi pipeline ở cửa sổ liên quan.
7. Đối chiếu timestamp để tìm dấu hiệu dữ liệu muộn hoặc snapshot cũ.
8. Nếu cần, tạo một phép thử lab nhỏ có thời điểm và nguồn rõ ràng.
9. Ghi kết luận, khoảng trống bằng chứng và bước tiếp theo.

Không tạo tải lớn chỉ để làm biểu đồ có dữ liệu. Không sửa monitor hoặc ép zero trước khi biết đại lượng cần biểu diễn.

## 16. Mẫu báo cáo ngắn

```text
Metric / kiểu nguồn / đơn vị:
Organization / site:
Tag và tập nguồn:
Khoảng thời gian, múi giờ:

Nhịp và hành vi khi không có hoạt động:
Truy vấn, rollup, fill hoặc modifier:
Zero có từ nguồn hay từ biểu diễn:
Bằng chứng collector và pipeline:
Timestamp nguồn và thời điểm quan sát:

Phân loại hiện tại:
- Zero đã xác nhận
- Missing chưa rõ nguyên nhân
- Dữ liệu muộn đã có bằng chứng
- Ngoài phạm vi truy vấn hoặc chính sách

Điều còn chưa biết:
Bước kiểm tra tiếp theo:
```

Không đưa secret, token hoặc payload nhạy cảm vào báo cáo. Dùng tên tham chiếu và các trường không bí mật đủ để tái hiện phép xem.

## 17. Bài tập thực hành tư duy

Một dashboard dùng `default_zero` cho gauge độ sâu hàng đợi. Sau khi quyền đọc nguồn bị thay đổi, biểu đồ giảm về 0. Một monitor tỷ lệ lỗi cũng hiện 0%, trong khi metric tổng request không có mẫu mới. Người trực kết luận hệ thống đã ít tải và khỏe hơn.

Hãy trả lời:

1. Có những zero nào có thể được tạo từ cách biểu diễn?
2. Bằng chứng nào cần có để khẳng định hàng đợi rỗng?
3. Vì sao thiếu mẫu số không tương đương tỷ lệ lỗi 0%?
4. Bạn sẽ kiểm tra truy vấn và dữ liệu mới theo cách nào?
5. Cần tín hiệu freshness hoặc độ bao phủ nào để tránh nhầm lẫn?
6. Nếu dữ liệu cũ xuất hiện muộn sau khi sửa quyền hoặc kết nối, cần ghi nhận gì?
7. Làm sao thử hành vi no-data trong lab mà không ảnh hưởng production?

Bài làm đạt yêu cầu khi tách giá trị đo khỏi fill, không coi 0/0 là 0% và kiểm tra tập nguồn cùng timestamp trước khi kết luận phục hồi.

## 18. Tự kiểm tra

1. Zero nguồn và zero do truy vấn khác nhau về bằng chứng như thế nào?
2. Missing của một nhóm khác không có chuỗi khớp truy vấn ra sao?
3. Interpolation hoặc giữ giá trị có thể che thiếu dữ liệu như thế nào?
4. Vì sao một mẫu có timestamp mới vẫn có thể chứa nội dung nguồn cũ?
5. Khi nào dữ liệu đến muộn có thể làm truy vấn quá khứ thay đổi?
6. Cần giữ những điều kiện nào khi tính tỷ lệ từ hai metric?
7. Vì sao mất một nguồn có thể làm tổng hoặc trung bình giảm?
8. Heartbeat Agent chứng minh được gì và chưa chứng minh được gì?
9. Đánh giá trễ dữ liệu có đánh đổi gì với thời gian phát hiện?

Hãy trả lời theo giá trị nguồn, độ bao phủ, timestamp và phép truy vấn. Khi những lớp này rõ ràng, bạn có thể phân biệt hệ thống đang yên lặng, đang ở trạng thái zero hay đang mất khả năng quan sát.
