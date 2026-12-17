# Lựa chọn điều phối theo lịch, sự kiện và độ sẵn sàng dữ liệu

## 1. Mục tiêu và phạm vi

Một workflow có thể được đánh thức đúng giờ nhưng đọc thiếu dữ liệu. Nó cũng có thể nhận thông báo rất nhanh nhưng xử lý sai ngày kinh doanh, hoặc xử lý lại cùng một đầu vào nhiều lần. Vì vậy, lựa chọn cách điều phối phải trả lời được hai câu hỏi riêng: **khi nào hệ thống xem xét công việc** và **điều kiện nào cho phép công việc thực sự chạy**.

Trong phạm vi Data Engineering, workflow ở đây gồm việc thu thập dữ liệu, biến đổi trong kho dữ liệu hoặc lakehouse, chạy mô hình dbt, gửi tác vụ Spark, kiểm tra chất lượng và công bố sản phẩm dữ liệu. Orchestrator quản lý quan hệ phụ thuộc, trạng thái và việc phục hồi; hệ thống xử lý dữ liệu thực hiện phép biến đổi.

Sau bài học, người học có thể:

- Chọn lịch, sự kiện hoặc kết hợp dựa trên yêu cầu độ trễ, lịch kinh doanh và tín hiệu nguồn.
- Định nghĩa độ sẵn sàng cho đúng phân vùng và phiên bản dữ liệu.
- Thiết kế cơ chế đánh thức có khả năng phục hồi khi thông báo trùng, chậm hoặc bị bỏ lỡ.
- Ngăn yêu cầu chạy trùng và công bố kết quả trùng.
- Giải thích lựa chọn bằng thời gian, chi phí và bằng chứng vận hành.

Các tên bảng, thông điệp và mã tham chiếu trong bài là thiết kế minh họa. Chúng không phải cấu hình có thể chép nguyên vào một orchestrator bất kỳ.

## 2. Ba khái niệm cần tách rõ

| Khái niệm | Trả lời câu hỏi | Ví dụ | Điều không tự chứng minh |
|---|---|---|---|
| Điều phối theo lịch | Khi nào đến lượt xem xét công việc? | Mỗi ngày lúc 06:00 | Dữ liệu của ngày cần xử lý đã đủ |
| Điều phối theo sự kiện | Thay đổi nào làm hệ thống thức dậy? | Thông báo một phân vùng đã được công bố | Mọi đầu vào khác đã sẵn sàng |
| Điều phối theo độ sẵn sàng dữ liệu | Trạng thái đầu vào nào cho phép tạo yêu cầu chạy? | Ba phân vùng cùng kỳ đã commit và đạt kiểm tra | Đã đến thời điểm được phép công bố |

Độ sẵn sàng là một **điều kiện trạng thái**, có thể được đánh giá khi có lịch, có sự kiện hoặc khi một bộ đối soát chạy định kỳ. Nó không bắt buộc phải là một kênh đánh thức riêng.

Ví dụ, một thông báo `file.created` chỉ nói rằng một đối tượng đã được tạo theo ngữ nghĩa của nguồn phát. Một thông báo `partition.ready` có thể mang ý nghĩa mạnh hơn nếu hợp đồng của producer yêu cầu dữ liệu đã commit, manifest đã chốt và kiểm tra chất lượng đã đạt. Hai thông báo có hình thức tương tự nhưng mức bảo đảm khác nhau.

Một biểu thức tổng quát hữu ích là:

```text
có_tín_hiệu_đánh_thức
    -> đánh_giá_nghĩa_vụ_công_việc
    -> kiểm_tra_điều_kiện_cho_phép
    -> tạo_yêu_cầu_chạy_bền_vững
    -> thực_thi
    -> kiểm_tra_và_công_bố
```

Không nên dùng một biến `triggered = true` để thay thế toàn bộ chuỗi này.

## 3. Tình huống xuyên suốt: báo cáo tài chính ngày

Tình huống sau do bài học đặt ra để phân tích lựa chọn điều phối.

Sản phẩm `daily_finance` cần ba bộ dữ liệu `orders`, `payments`, `refunds` của cùng ngày kinh doanh. Giả sử xử lý ngày `2025-01-14` với các quy tắc:

| Thuộc tính | Quy ước |
|---|---|
| Múi giờ kinh doanh | `Asia/Ho_Chi_Minh`, các mốc trong tình huống có offset `+07:00` |
| Khoảng dữ liệu | `[2025-01-14T00:00:00+07:00, 2025-01-15T00:00:00+07:00)` |
| Thời điểm được phép bắt đầu | `2025-01-15T06:00:00+07:00` |
| Hạn công bố | `2025-01-15T06:30:00+07:00` |
| Ngân sách xử lý minh họa | 10 phút, gồm biến đổi, kiểm tra và công bố |
| Đầu vào bắt buộc | Ba phân vùng cùng ngày, cùng mã đợt chốt `close_id` |
| Chất lượng | Tất cả kiểm tra chặn công bố đều đạt |
| Dữ liệu rỗng | Hợp lệ nếu producer xác nhận đầy đủ và thực sự không phát sinh |
| Bản đầu | `close-2025-01-14-r1` |
| Điều chỉnh | Tạo đợt chốt mới, không sửa âm thầm bản đã chốt |

Trong ví dụ, `close_id` là mã do quy trình chốt dữ liệu phối hợp giữa các producer. Nó không phải tính năng mặc định của dbt, Spark hoặc Airflow. Nếu tổ chức không có đợt chốt chung, cần một quy tắc tương thích snapshot khác có thể kiểm chứng.

Diễn biến ngày chạy:

| Thời điểm ngày 15/01 | Sự việc |
|---|---|
| 05:30 | `orders` đã commit, đầy đủ, đạt kiểm tra |
| 05:40 | `payments` đã commit, đầy đủ, đạt kiểm tra |
| 05:50 | Tệp của `refunds` xuất hiện nhưng quá trình kiểm tra chưa hoàn tất |
| 06:00 | Đến thời điểm được phép chạy |
| 06:05 | `refunds` không đạt kiểm tra; chưa được công bố là sẵn sàng |
| 06:12 | Bản `refunds` đã sửa được commit và đạt kiểm tra |
| 06:13 | Thông báo sẵn sàng của `refunds` được giao lại |
| 06:22 | Có thể công bố nếu bắt đầu lúc 06:12 và đúng ngân sách 10 phút |

Câu hỏi thiết kế là: hệ thống làm gì lúc 05:50, 06:00 và 06:12; và làm thế nào vẫn tiến triển nếu thông báo 06:12 không đến consumer?

## 4. Điều phối theo lịch: mạnh ở nhịp kinh doanh

Lịch phù hợp khi công việc có nhịp rõ ràng: báo cáo ngày, chốt tháng, đồng bộ hệ thống không có thông báo, quét kiểm kê hoặc kiểm tra nghĩa vụ chưa hoàn thành. Lịch cũng hữu ích cho việc giới hạn tần suất để giảm chi phí.

Lịch tạo một **cơ hội đánh giá**, không bảo đảm thời điểm worker bắt đầu. Scheduler có thể chậm, hàng đợi có thể dài và tài nguyên có thể chưa được cấp. Cần phân biệt:

```text
scheduled_at   thời điểm theo lịch
eligible_at    thời điểm đủ điều kiện dữ liệu và chính sách
enqueued_at    thời điểm yêu cầu đã vào hàng đợi
started_at     thời điểm bắt đầu thực thi
published_at   thời điểm kết quả được công bố
```

Một cron như `0 6 * * *` chỉ có ý nghĩa khi đã xác định múi giờ và cách ánh xạ mỗi lần chạy sang phân vùng. Không nên suy phân vùng bằng `today() - 1` bên trong tác vụ: chạy lại vào ngày khác sẽ đọc ngày khác. Hãy truyền khoảng dữ liệu hoặc partition key bất biến từ yêu cầu chạy.

Cần chỉ rõ lịch theo giờ địa phương hay khoảng thời gian cố định. Với vùng có chuyển giờ mùa hè, “mỗi ngày lúc 06:00” và “mỗi 24 giờ” có thể khác nhau. Dù tình huống dùng offset `+07:00`, thiết kế nên lưu timestamp có múi giờ, không dùng chuỗi giờ thiếu ngày.

Trong Airflow, timetable xác định cách tạo lần chạy và khoảng dữ liệu. Timetable dạng trigger và dạng data interval có ngữ nghĩa khác nhau; vì vậy không suy rằng mọi DAG cron đều xử lý ngày trước hoặc chờ hết một khoảng. Cần chọn và xác minh timetable cụ thể. [Tài liệu Airflow về timetables](https://airflow.apache.org/docs/apache-airflow/stable/authoring-and-scheduling/timetable.html).

Hai lựa chọn lịch thường bị nhầm:

- **Lịch chạy phép biến đổi:** đến 06:00 thì cố thực thi, có thể thất bại vì đầu vào thiếu.
- **Lịch đánh giá nghĩa vụ:** đến 06:00 thì kiểm tra; thiếu đầu vào được ghi nhận là đang chờ, chưa tạo công việc biến đổi.

Trong tình huống, lựa chọn thứ hai biểu diễn đúng nghiệp vụ hơn. Trạng thái chờ dữ liệu không cần bị tính thành một lần biến đổi thất bại.

## 5. Điều phối theo sự kiện: mạnh ở phản ứng với thay đổi

Sự kiện phù hợp khi đầu vào đến không đều hoặc có yêu cầu giảm thời gian chờ sau khi dữ liệu sẵn sàng. Nguồn có thể là commit bảng, manifest được công bố, thông điệp trên broker hoặc callback từ hệ thống ngoài.

Trước khi dùng sự kiện, cần xác định ý nghĩa producer cam kết:

| Sự kiện | Ý nghĩa có thể sử dụng | Kiểm tra còn cần |
|---|---|---|
| Đối tượng được tạo | Có một đối tượng mới theo ngữ nghĩa của storage | Đủ mọi đối tượng của phân vùng, schema, kiểm tra chất lượng |
| Tác vụ producer thành công | Tác vụ hoàn tất theo hợp đồng của nó | Tác vụ đã tạo đúng partition/snapshot cần dùng |
| Manifest được công bố | Có danh mục đầu vào đã chốt | Manifest hợp lệ, nội dung tham chiếu đọc được, chất lượng phù hợp |
| Bảng có commit mới | Có phiên bản dữ liệu mới | Commit có liên quan đến consumer và kỳ xử lý hay không |

Không có bảo đảm chung cho mọi hệ thống sự kiện. Chẳng hạn Amazon S3 mô tả event notifications được thiết kế để giao ít nhất một lần và có thể có độ trễ; consumer phải đọc đúng bảo đảm của nguồn mình dùng. [Tài liệu Amazon S3 Event Notifications](https://docs.aws.amazon.com/AmazonS3/latest/userguide/EventNotifications.html).

Với thiết kế trong bài, consumer chấp nhận các trường hợp:

- Một thông báo đến nhiều lần.
- Nhiều thông báo khác nhau cùng chỉ đến một snapshot.
- Thông báo đến sau một bản mới hơn.
- Một notification bị bỏ lỡ bởi đường tích hợp.
- Notification đến trước khi catalog sẵn sàng cho consumer đọc.

Sự kiện là lời nhắc đánh giá lại trạng thái. Nếu catalog chưa có bằng chứng đủ mạnh, công việc vẫn chờ; một lần đối soát sau sẽ đánh giá lại.

Cần tránh tạo một workflow nặng cho mỗi tệp khi nghiệp vụ chỉ cần một kết quả cho mỗi phân vùng. Hàng nghìn thông báo tệp có thể được gom thành việc “kiểm tra phân vùng P”, rồi chỉ tạo yêu cầu biến đổi khi P thực sự đủ.

## 6. Độ sẵn sàng dữ liệu là một hợp đồng

“Có dữ liệu” chưa đủ chính xác để làm điều kiện chạy. Với một đầu vào `(dataset, partition, close_id)`, hợp đồng trong bài yêu cầu:

| Thành phần | Bằng chứng | Ví dụ lỗi nếu bỏ qua |
|---|---|---|
| Đúng phạm vi | Partition key và khoảng thời gian rõ ràng | Ghép đơn hàng hôm qua với thanh toán hôm nay |
| Đã commit | Snapshot/manifest đã được công bố theo giao thức của producer | Consumer đọc trong lúc producer còn ghi |
| Đầy đủ theo hợp đồng | Danh mục tệp, offset, số shard hoặc xác nhận kết thúc | Có một tệp nhưng thiếu phần còn lại |
| Đạt chất lượng | Kết quả kiểm tra gắn với chính snapshot được chọn | Dùng kết quả kiểm tra của bản trước |
| Tương thích | Schema, quy tắc ánh xạ và đợt chốt phù hợp | Ba bảng đều mới nhưng không thể kết hợp |
| Có thể truy nguyên | Version/snapshot ID, producer run và vị trí dữ liệu | Không tái lập được báo cáo |
| Có quyền truy cập | Consumer đọc được tham chiếu được công bố | Đánh dấu ready nhưng tác vụ luôn lỗi quyền |

Một predicate minh họa:

```text
ready(input) =
    đúng_dataset_và_partition
    AND đúng_close_id
    AND snapshot_đã_commit
    AND đầy_đủ_theo_hợp_đồng
    AND chất_lượng_của_snapshot = PASS
    AND schema_tương_thích
    AND consumer_có_thể_đọc
```

Trong mã tham chiếu ở phần sau, một số điều kiện như quyền đọc và schema được coi là đã được producer/catalog xác nhận trước khi công bố manifest. Phải chỉ rõ sự giản lược này khi đưa mô hình vào thực tế.

Không dùng `row_count > 0` làm điều kiện sẵn sàng mặc định. Một ngày không có hoàn tiền có thể tạo phân vùng hoàn chỉnh với 0 bản ghi. Ngược lại, một triệu bản ghi vẫn có thể là phân vùng thiếu.

“Đầy đủ” cũng cần phạm vi cụ thể. Với nguồn liên tục, thường không thể khẳng định không còn dữ liệu muộn mãi mãi. Có thể chốt theo offset đã xác nhận, phiên bản nguồn, watermark hoặc thời hạn nghiệp vụ, rồi xử lý dữ liệu đến sau bằng đợt điều chỉnh được định danh.

## 7. Hàng rào phụ thuộc phải ghép đúng phân vùng

Giả sử catalog có:

```text
orders   / 2025-01-14 / close-2025-01-14-r1 / version o17 / PASS
payments / 2025-01-13 / close-2025-01-13-r1 / version p42 / PASS
refunds  / 2025-01-14 / close-2025-01-14-r1 / version f7  / PASS
```

Cả ba dataset đều có một bản “thành công gần đây”, nhưng báo cáo ngày 14 vẫn thiếu `payments/2025-01-14`. Một phép AND trên ba cờ `dataset_updated` toàn cục sẽ cho kết quả sai.

Hàng rào đúng của tình huống là:

```text
R(P, C) =
    ready(orders,   P, C)
    AND ready(payments, P, C)
    AND ready(refunds,  P, C)
```

Trong đó P là ngày kinh doanh và C là đợt chốt. Phiên bản vật lý của ba đầu vào không cần cùng số: `o17`, `p43`, `f7` có thể cùng thuộc C. Điều cần giống nhau là phạm vi nghiệp vụ và quy tắc tương thích đã thống nhất.

Không phải mọi workflow đều ghép partition theo quan hệ một với một. Ví dụ:

| Consumer | Upstream cần thiết | Quy tắc |
|---|---|---|
| Báo cáo ngày | Ba bảng ngày P | Cùng P, cùng đợt chốt |
| Tổng hợp tháng | Tất cả ngày thuộc tháng M | Danh sách ngày theo lịch kinh doanh |
| Dự báo ngày | Cửa sổ 28 ngày đã chốt | Khoảng `[P-28 ngày, P)` |
| Báo cáo có tỷ giá | Giao dịch ngày P và bảng tỷ giá hiệu lực | Ánh xạ theo thời điểm hiệu lực, không dùng bản mới nhất tùy ý |

Quy tắc ánh xạ là một phần của hợp đồng phụ thuộc và phải có phiên bản. “Chờ tất cả upstream” không có ý nghĩa đầy đủ nếu chưa định nghĩa tập partition upstream.

Khi đã tạo yêu cầu chạy, hãy ghi **vector phiên bản đầu vào** vào yêu cầu:

```text
orders@o17, payments@p43, refunds@f7
```

Tác vụ đọc đúng vector này thay vì lại hỏi “bản mới nhất” khi worker được cấp. Nhờ đó, thời gian chờ trong hàng đợi không âm thầm thay đổi dữ liệu của lần chạy.

## 8. Ma trận lựa chọn

| Tiêu chí | Lịch làm tín hiệu chính | Sự kiện làm tín hiệu chính | Kết hợp với hợp đồng sẵn sàng |
|---|---|---|---|
| Nguồn đến đều, nhịp kinh doanh rõ | Dễ giải thích và vận hành | Có thể không cần thiết | Lịch đánh giá, readiness bảo vệ đầu vào |
| Nguồn đến thất thường | Phải chấp nhận chờ hoặc quét thường xuyên | Phản ứng theo thay đổi | Sự kiện đánh thức, đối soát bù thông báo |
| Không có nguồn thông báo đáng dùng | Phù hợp | Cần thêm cơ chế phát/thu | Poll catalog theo lịch |
| Nhiều phụ thuộc có thể đến lệch nhau | Không được giả định cùng đúng giờ | Một sự kiện chưa đủ tạo báo cáo | Hàng rào theo partition và snapshot |
| Hạn công bố cố định | Dễ biểu diễn cửa sổ kinh doanh | Cần thêm đồng hồ/deadline | Time gate + readiness + theo dõi deadline |
| Cần gom nhiều thay đổi | Theo lô tự nhiên | Cần coalescing/debounce | Gom theo partition và giới hạn tần suất |
| Backfill lịch sử | Tạo kế hoạch các khoảng cần xử lý | Không nên phụ thuộc thông báo cũ còn tồn tại | Khai báo nghĩa vụ lịch sử và đối chiếu catalog |
| Chi phí mỗi lần xử lý cao | Giảm lần biến đổi rỗng/trùng | Tránh chạy theo từng thông báo tệp | Kiểm tra nhẹ, yêu cầu chạy duy nhất |

Ma trận không có nghĩa một hệ thống chỉ được chọn một cột. Quyết định thường là chọn **nguồn đánh thức chính**, thêm **nguồn phục hồi**, rồi dùng chung **một bộ điều kiện cho phép chạy**.

Có thể ước tính độ trễ phát hiện của polling với chu kỳ P:

```text
độ_trễ_phát_hiện ≈ từ 0 đến P
trung_bình ≈ P/2
```

Ước tính này giả định thời điểm ready phân bố gần đều so với nhịp quét và bộ quét không bị trễ. Nó không bao gồm thời gian hàng đợi hay thực thi. Nếu nguồn luôn ready ngay sau mỗi lần quét, độ trễ gần P chứ không gần P/2.

Với polling 5 phút, kỳ vọng đơn giản là 2,5 phút. Với 100 nghĩa vụ được đánh giá mỗi đợt, 12 đợt mỗi giờ tương ứng 1.200 lượt kiểm tra điều kiện mỗi giờ; không đồng nghĩa phải chạy 1.200 phép biến đổi. Có thể tối ưu bằng truy vấn theo lô và chỉ mục các nghĩa vụ còn chờ.

Công thức chi phí nên tách:

```text
chi_phí =
    chi_phí_thông_báo
  + chi_phí_đánh_giá_điều_kiện
  + chi_phí_lưu_trạng_thái
  + chi_phí_biến_đổi_thực_sự
  + chi_phí_chạy_trùng_và_phục_hồi
```

Không nên chọn “sự kiện rẻ hơn lịch” hoặc ngược lại khi chưa đo các thành phần trên.

## 9. Kết hợp AND và OR ở đúng tầng

Trong tình huống, hệ thống cần được đánh thức bởi một trong các nguồn:

```text
wake = tick_lịch OR sự_kiện_đầu_vào OR lượt_đối_soát
```

Nhưng yêu cầu được phép tạo chỉ khi:

```text
eligible =
    hiện_tại >= 06:00
    AND R(2025-01-14, close-2025-01-14-r1)
    AND chính_sách_cho_phép_đợt_chốt_này
```

Sau đó còn kiểm tra yêu cầu với khóa nghiệp vụ tương ứng đã tồn tại hay chưa.

| Đã qua 06:00 | Đầu vào ready | Có tín hiệu đánh thức | Kết quả đánh giá |
|---|---|---|---|
| Chưa | Chưa | Có | Chờ cả giờ và dữ liệu |
| Chưa | Rồi | Có | Chờ giờ; phải còn một lần đánh giá lúc/sau 06:00 |
| Rồi | Chưa | Có | Chờ dữ liệu; ghi nguyên nhân cụ thể |
| Rồi | Rồi | Có | Tạo hoặc tìm lại cùng yêu cầu chạy |
| Rồi | Rồi | Chưa | Điều kiện đã đúng nhưng chưa được quan sát; đối soát cần đánh thức |

Sai lầm thường gặp là cấu hình “06:00 **hoặc** dữ liệu cập nhật” rồi cho mỗi nhánh chạy thẳng phép biến đổi. Nhánh lịch có thể chạy khi dữ liệu thiếu; nhánh sự kiện có thể chạy trước thời điểm nghiệp vụ cho phép.

Một cấu hình OR có thể vẫn đúng nếu cả hai nhánh đều gọi cùng bộ đánh giá AND. Điều quan trọng là vị trí của điều kiện, không chỉ tên tính năng của công cụ.

```mermaid
flowchart TD
    T["Tick lịch"] --> E["Đánh giá nghĩa vụ còn chờ"]
    N["Thông báo dữ liệu"] --> E
    C["Đối soát định kỳ"] --> E
    E --> G{"Đến giờ và đủ đầu vào?"}
    G -- "Chưa" --> W["Lưu lý do chờ"]
    W --> E
    G -- "Rồi" --> K["Chốt snapshot và tạo yêu cầu có khóa duy nhất"]
    K --> Q["Hàng đợi có kiểm soát"]
    Q --> X["Biến đổi và kiểm tra đầu ra"]
    X --> P["Công bố có phiên bản"]
```

Mũi tên từ trạng thái chờ quay lại đánh giá biểu diễn lần đánh thức tiếp theo. Nó không yêu cầu một vòng lặp bận tiêu thụ CPU liên tục.

## 10. Đối chiếu các chiến lược trên timeline

### Chỉ chạy biến đổi lúc 06:00

Lúc 06:00, `refunds` chưa sẵn sàng. Nếu job vẫn chạy, nó có thể đọc thiếu hoặc phải thất bại. Nếu có một bước chờ dữ liệu trong job, thiết kế đã bổ sung một hợp đồng readiness và cơ chế chờ; cần vận hành chúng rõ ràng.

Dời lịch sang 06:15 có thể thành công trong ngày ví dụ nhưng chỉ thay đổi giả định về độ trễ nguồn. Ngày `refunds` sẵn sàng lúc 06:25, lịch cố định vẫn có thể chạy sớm và hạn 06:30 vẫn có nguy cơ bị lỡ.

### Chạy ngay khi bất kỳ tệp nào xuất hiện

Sự kiện 05:50 của `refunds` không phải bằng chứng hoàn tất. Nếu xử lý ngay, hệ thống vi phạm cả yêu cầu “không trước 06:00” lẫn điều kiện chất lượng. Một tệp mới không đại diện cho hàng rào ba nguồn.

### Chạy khi tất cả đầu vào ready, có time gate

Tại 06:00, bộ đánh giá lưu `WAITING_INPUT: refunds`. Lúc 06:12, catalog có manifest hợp lệ cuối cùng; sự kiện đánh thức bộ đánh giá. Một yêu cầu được tạo với ba snapshot cụ thể.

Thông báo trùng lúc 06:13 không tạo yêu cầu thứ hai cho cùng vector đầu vào và cùng phiên bản chính sách. Nếu thực thi đúng ngân sách 10 phút, kết quả công bố lúc 06:22, sớm hơn hạn 8 phút.

### Cùng hợp đồng nhưng bỏ lỡ notification cuối

Nếu không nhận được thông báo 06:12 và bộ đối soát chạy mỗi 5 phút tại các mốc 06:00, 06:05, 06:10, 06:15..., nó phát hiện ready lúc 06:15. Có thể công bố lúc 06:25, còn 5 phút so với hạn.

Đây là nhánh phục hồi riêng, không cộng vào thời gian chạy của nhánh đã nhận sự kiện. Không tạo thêm một báo cáo thứ hai chỉ vì đến mốc đối soát.

Một trường hợp khác cần kiểm tra là cả ba nguồn ready lúc 05:55. Nếu chỉ đánh giá khi có sự kiện, lần đánh giá 05:55 sẽ bị time gate chặn và có thể không còn sự kiện nào sau đó. Tick 06:00 hoặc cơ chế hẹn đánh thức tương đương là cần thiết.

## 11. Định nghĩa nghĩa vụ, manifest và thông báo

Ba đối tượng sau phục vụ ba việc khác nhau.

**Nghĩa vụ công việc** xác định đầu ra cần được tạo. Có thể tồn tại trước khi dữ liệu sẵn sàng:

```json
{
  "workflow": "daily_finance",
  "output_partition": "2025-01-14",
  "close_id": "close-2025-01-14-r1",
  "not_before": "2025-01-15T06:00:00+07:00",
  "deadline": "2025-01-15T06:30:00+07:00",
  "required_inputs": ["orders", "payments", "refunds"],
  "code_version": "finance-v3",
  "policy_version": "readiness-v1"
}
```

**Manifest đã công bố** là bằng chứng đầu vào, lưu trong catalog/registry bền vững:

```json
{
  "dataset": "refunds",
  "partition": "2025-01-14",
  "close_id": "close-2025-01-14-r1",
  "version": "f7",
  "committed": true,
  "complete": true,
  "quality": "PASS",
  "manifest_uri": "catalog://refunds/2025-01-14/f7"
}
```

URI trên chỉ là định danh minh họa, không phải endpoint hay giao thức đọc có sẵn.

**Thông báo** là tín hiệu về một thay đổi:

```json
{
  "event_id": "evt-refunds-ready-0007",
  "event_type": "partition.ready",
  "occurred_at": "2025-01-15T06:12:00+07:00",
  "dataset": "refunds",
  "partition": "2025-01-14",
  "close_id": "close-2025-01-14-r1",
  "version": "f7"
}
```

Consumer không lấy một boolean `ready` trong payload làm nguồn chân lý duy nhất. Nó dùng tham chiếu để kiểm tra catalog và thực hiện quy tắc phụ thuộc.

Hợp đồng cần quy định ai được công bố manifest, cách phát hiện payload cùng `event_id` nhưng khác nội dung, thời gian lưu thông báo và cách đối soát khi con trỏ consumer mất. Không nên đưa dữ liệu nhạy cảm hoặc toàn bộ dữ liệu nghiệp vụ vào notification nếu chỉ cần định danh và tham chiếu.

## 12. Kiến trúc điều phối có khả năng phục hồi

Một thiết kế tối thiểu có thể gồm các phần:

| Phần | Trách nhiệm | Trạng thái bền vững quan trọng |
|---|---|---|
| Producer | Ghi dữ liệu, kiểm tra, chốt snapshot | Manifest và dấu vết producer |
| Catalog readiness | Lưu bằng chứng đã công bố và tính hợp lệ | Dataset/partition/đợt chốt/version |
| Registry nghĩa vụ | Biết đầu ra nào cần tồn tại | Partition, policy, not-before, deadline |
| Evaluator | Đối chiếu nghĩa vụ với catalog | Lý do chờ, lần đánh giá gần nhất |
| Request store | Tạo một ý định chạy theo khóa nghiệp vụ | Snapshot vector, code/policy version, trạng thái |
| Dispatcher | Gửi yêu cầu tới orchestrator | Khóa gửi, trạng thái nhận và đối soát |
| Executor | Chạy dbt, Spark hoặc tác vụ khác | Attempt, external job ID, kết quả |
| Publisher | Công bố đầu ra hợp lệ | Output version, lineage, trạng thái commit |

Cần có registry nghĩa vụ vì không thể phát hiện “công việc đáng ra phải có nhưng không có sự kiện” chỉ bằng cách đọc notification đã nhận. Một ngày không có yêu cầu chạy có thể là ngày không có nghĩa vụ, hoặc là lỗi mất thông báo; hai trường hợp cần được phân biệt bằng dữ liệu nghiệp vụ.

Producer nên công bố theo trình tự:

1. Ghi và hoàn tất snapshot bằng giao thức của hệ lưu trữ.
2. Kiểm tra chất lượng trên chính snapshot đó.
3. Ghi manifest sẵn sàng bền vững.
4. Phát thông báo, với cơ chế gửi lại hoặc outbox nếu có.

Nếu catalog và hàng đợi không thể commit chung một giao dịch, thiết kế không được giả định “ghi catalog rồi gửi message” luôn thành công cả hai. Có thể dùng outbox trong cùng cơ sở dữ liệu metadata, hoặc quét các manifest chưa được thông báo. Đối soát nghĩa vụ vẫn là lớp phục hồi khi đường thông báo không đủ.

Một file đánh dấu như `_SUCCESS` chỉ là bằng chứng phù hợp khi producer cam kết tạo nó sau khi hoàn tất tập dữ liệu xác định, và consumer kiểm tra đúng phạm vi. Không suy rằng mọi thư mục chứa tên file này đều đã đạt mọi kiểm tra chất lượng.

## 13. Mô hình Python: tín hiệu chỉ đánh thức bộ đánh giá

Mã dưới đây dùng Python 3.11 và thư viện chuẩn. Người học có thể lưu toàn bộ khối thành `readiness_model.py` rồi tự chạy bằng `python readiness_model.py`.

Mô hình không kết nối broker, dbt, Spark hay orchestrator. Nó chỉ tạo yêu cầu trong bộ nhớ để minh họa hợp đồng; không thực thi tác vụ và không chờ đồng hồ thật. Các thời điểm được truyền tường minh.

Giả định của mô hình:

- Mỗi `(dataset, partition, close_id)` chỉ có một manifest cuối cùng, bất biến.
- Chỉ manifest đã commit, đầy đủ và đạt chất lượng mới được đưa vào catalog.
- Schema và quyền đọc đã được xác nhận trước khi công bố manifest.
- Mỗi ngày có nghĩa vụ được khai báo trước; không cần đợi notification mới tạo nghĩa vụ.
- Điều chỉnh cần `close_id` mới và một nghĩa vụ được chính sách cho phép.
- Không mô phỏng thu hồi manifest, tranh chấp nhiều evaluator hoặc lưu trạng thái qua restart.

```python
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from hashlib import sha256
import json


def at(clock: str) -> datetime:
    # Tat ca moc trong demo thuoc ngay 2025-01-15, offset +07:00.
    return datetime.fromisoformat(f"2025-01-15T{clock}:00+07:00")


@dataclass(frozen=True)
class Manifest:
    dataset: str
    partition: str
    close_id: str
    version: str
    committed: bool = True
    complete: bool = True
    quality: str = "PASS"


@dataclass(frozen=True)
class Notice:
    event_id: str
    dataset: str
    partition: str
    close_id: str
    version: str


@dataclass(frozen=True)
class Policy:
    workflow: str
    partition: str
    close_id: str
    not_before: datetime
    deadline: datetime
    inputs: tuple[str, ...] = ("orders", "payments", "refunds")
    code_version: str = "finance-v3"
    policy_version: str = "readiness-v1"


@dataclass(frozen=True)
class Request:
    run_key: str
    policy: Policy
    # Moi tuple la dataset, partition, close_id, version.
    snapshots: tuple[tuple[str, str, str, str], ...]
    created_at: datetime
    wake_reason: str


class Catalog:
    def __init__(self) -> None:
        self.entries: dict[tuple[str, str, str], Manifest] = {}

    def publish(self, manifest: Manifest) -> None:
        if not (
            manifest.version
            and manifest.committed
            and manifest.complete
            and manifest.quality == "PASS"
        ):
            raise ValueError("Catalog nay chi nhan manifest da san sang")
        key = (manifest.dataset, manifest.partition, manifest.close_id)
        previous = self.entries.get(key)
        if previous is not None and previous != manifest:
            raise ValueError("Khong sua manifest da chot; can close_id moi")
        self.entries[key] = manifest


class Evaluator:
    def __init__(self, catalog: Catalog, policies: tuple[Policy, ...]) -> None:
        self.catalog = catalog
        self.policies = policies
        self.seen_notices: dict[str, Notice] = {}
        self.requests: dict[str, Request] = {}

    def select(
        self, policy: Policy, now: datetime
    ) -> tuple[Manifest, ...] | None:
        if now < policy.not_before:
            return None
        selected: list[Manifest] = []
        for dataset in policy.inputs:
            key = (dataset, policy.partition, policy.close_id)
            manifest = self.catalog.entries.get(key)
            if manifest is None:
                return None
            if not (
                manifest.committed
                and manifest.complete
                and manifest.quality == "PASS"
            ):
                return None
            selected.append(manifest)
        return tuple(selected)

    def reconcile(self, now: datetime, reason: str) -> list[Request]:
        if now.tzinfo is None or now.utcoffset() is None:
            raise ValueError("now phai co mui gio")
        created: list[Request] = []
        for policy in self.policies:
            selected = self.select(policy, now)
            if selected is None:
                continue
            snapshots = tuple(sorted(
                (m.dataset, m.partition, m.close_id, m.version)
                for m in selected
            ))
            identity = {
                "workflow": policy.workflow,
                "partition": policy.partition,
                "close_id": policy.close_id,
                "code_version": policy.code_version,
                "policy_version": policy.policy_version,
                "snapshots": snapshots,
            }
            canonical = json.dumps(
                identity, sort_keys=True, separators=(",", ":")
            )
            run_key = sha256(canonical.encode("utf-8")).hexdigest()
            previous = self.requests.get(run_key)
            if previous is not None:
                if (
                    previous.policy != policy
                    or previous.snapshots != snapshots
                ):
                    raise ValueError("Run key conflict")
                continue
            request = Request(
                run_key=run_key,
                policy=policy,
                snapshots=snapshots,
                created_at=now,
                wake_reason=reason,
            )
            self.requests[run_key] = request
            created.append(request)
        return created

    def on_notice(self, notice: Notice, now: datetime) -> list[Request]:
        previous = self.seen_notices.get(notice.event_id)
        if previous is not None and previous != notice:
            raise ValueError("Cung event_id nhung khac payload")
        self.seen_notices[notice.event_id] = notice
        # Khong sua catalog tu payload notification.
        # Ca notice trung cung co the danh thuc viec doi soat.
        return self.reconcile(now, reason=f"event:{notice.event_id}")


def simulate(lost_final_notice: bool) -> Request:
    partition = "2025-01-14"
    close_id = "close-2025-01-14-r1"
    catalog = Catalog()
    policy = Policy(
        workflow="daily_finance",
        partition=partition,
        close_id=close_id,
        not_before=at("06:00"),
        deadline=at("06:30"),
    )
    evaluator = Evaluator(catalog, (policy,))

    catalog.publish(Manifest("orders", partition, close_id, "o17"))
    assert evaluator.on_notice(
        Notice("evt-o17", "orders", partition, close_id, "o17"),
        at("05:31"),
    ) == []

    catalog.publish(Manifest("payments", partition, close_id, "p43"))
    assert evaluator.on_notice(
        Notice("evt-p43", "payments", partition, close_id, "p43"),
        at("05:41"),
    ) == []

    # Tep refunds da xuat hien nhung chua co manifest san sang.
    assert evaluator.on_notice(
        Notice("evt-file-f6", "refunds", partition, close_id, "candidate-f6"),
        at("05:50"),
    ) == []
    assert evaluator.reconcile(at("06:00"), "schedule_tick") == []

    # 06:05 kiem tra that bai: khong publish manifest.
    # 06:12 ban da sua moi du dieu kien cong bo.
    catalog.publish(Manifest("refunds", partition, close_id, "f7"))
    final_notice = Notice(
        "evt-ready-f7", "refunds", partition, close_id, "f7"
    )

    if lost_final_notice:
        created = evaluator.reconcile(
            at("06:15"), "periodic_reconciliation"
        )
        assert len(created) == 1
        assert created[0].created_at == at("06:15")
    else:
        created = evaluator.on_notice(final_notice, at("06:12"))
        assert len(created) == 1
        assert created[0].created_at == at("06:12")
        # Giao lai cung notification.
        assert evaluator.on_notice(final_notice, at("06:13")) == []
        # Event ID moi van chi cung snapshot: khong them request.
        assert evaluator.on_notice(
            Notice("evt-ready-f7-copy", "refunds", partition, close_id, "f7"),
            at("06:14"),
        ) == []

    assert evaluator.reconcile(at("06:20"), "periodic_reconciliation") == []
    assert len(evaluator.requests) == 1
    assert created[0].snapshots == (
        ("orders", partition, close_id, "o17"),
        ("payments", partition, close_id, "p43"),
        ("refunds", partition, close_id, "f7"),
    )
    return created[0]


if __name__ == "__main__":
    with_notice = simulate(lost_final_notice=False)
    without_notice = simulate(lost_final_notice=True)
    # Hai kich ban doc lap tao cung mot dinh danh nghiep vu.
    assert with_notice.run_key == without_notice.run_key
    print("event:", with_notice.created_at.isoformat())
    print("reconcile:", without_notice.created_at.isoformat())
```

Kết quả kỳ vọng khi người học tự chạy:

```text
event: 2025-01-15T06:12:00+07:00
reconcile: 2025-01-15T06:15:00+07:00
```

Hai dòng là **hai kịch bản độc lập**: nhận notification và bỏ lỡ notification. Chúng không biểu diễn hai yêu cầu được tạo trong cùng một hệ thống.

Các `assert` mô tả kết quả cần đối chiếu của fixture. Việc mã có mặt trong bài không đồng nghĩa đã được thực thi trong môi trường của người học.

## 14. Đọc mô hình để hiểu các bảo đảm

### Notification không biến dữ liệu thành ready

Tại 05:50, notification có đủ trường dataset, partition và version, nhưng catalog chưa có manifest. `select()` không chấp nhận nó. Điều này ngăn sự kiện về một tệp chưa kiểm tra bị hiểu thành sự sẵn sàng của cả phân vùng.

Trong mô hình nhỏ, mỗi tín hiệu đánh giá toàn bộ nghĩa vụ. Vì thế một notification không liên quan vẫn có thể đánh thức một nghĩa vụ khác vốn đã đủ điều kiện; nó không cung cấp dữ liệu cho nghĩa vụ đó. Triển khai lớn nên dùng chỉ mục phụ thuộc để thu hẹp tập nghĩa vụ cần kiểm tra.

### Khóa sự kiện và khóa yêu cầu khác nhau

`seen_notices` phát hiện cùng `event_id` bị tái sử dụng với payload khác. Nhưng chống thông báo trùng không đủ chống công việc trùng: hai event ID khác nhau có thể cùng tham chiếu một snapshot.

`run_key` đại diện cho ý định xử lý gồm workflow, output partition, đợt chốt, vector snapshot và phiên bản code/chính sách. Thời điểm nhận, lý do đánh thức và số lần giao notification không nằm trong khóa.

Không dùng `uuid4()` hoặc timestamp hiện tại làm khóa chống trùng nghiệp vụ. Có thể dùng chúng làm mã attempt hoặc mã ghi log, nhưng mỗi lần tạo ngẫu nhiên sẽ cho một khóa khác dù đầu vào không đổi.

### Deadline không làm đầu vào tự hợp lệ

`deadline` được lưu trong policy nhưng không ép `select()` trả về ready. Thiếu dữ liệu đến 06:30 vẫn là thiếu dữ liệu. Hệ thống theo dõi deadline phải báo vi phạm hoặc áp dụng chính sách đầu ra tạm thời đã được định nghĩa riêng.

Nếu nghiệp vụ cho phép báo cáo sơ bộ, hãy có sản phẩm/trạng thái `PROVISIONAL` rõ ràng, chỉ ra nguồn còn thiếu và cơ chế thay thế. Không gắn nhãn hoàn tất cho kết quả chỉ vì đã hết giờ chờ.

### Bộ nhớ không thay thế kho trạng thái bền vững

Nếu khởi động lại tiến trình của mô hình, `requests` và `seen_notices` mất. Mã cũng không có giao dịch giữa hai evaluator. Vì vậy, bảo đảm “một request” của ví dụ chỉ nằm trong một đối tượng Evaluator, không phải bảo đảm phân tán.

Khi triển khai, cần kho yêu cầu có ràng buộc duy nhất, trạng thái gửi bền vững, đối soát với orchestrator và cơ chế công bố có khả năng chạy lại an toàn.

## 15. Từ mô hình sang yêu cầu chạy bền vững

Một mẫu schema minh họa theo cú pháp PostgreSQL có thể là:

```sql
CREATE TABLE run_request (
    run_key text PRIMARY KEY,
    workflow text NOT NULL,
    output_partition text NOT NULL,
    close_id text NOT NULL,
    code_version text NOT NULL,
    policy_version text NOT NULL,
    input_snapshot jsonb NOT NULL,
    state text NOT NULL DEFAULT 'PENDING',
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE dispatch_outbox (
    run_key text PRIMARY KEY REFERENCES run_request(run_key),
    state text NOT NULL DEFAULT 'PENDING',
    external_run_id text,
    updated_at timestamptz NOT NULL DEFAULT now()
);
```

Đây là **phần schema minh họa**, chưa phải một dịch vụ điều phối hoàn chỉnh. Cần bổ sung ràng buộc trạng thái, giao thức claim, retry, quyền truy cập, quan sát và migration phù hợp hệ thống thực tế.

Evaluator thực hiện trong một giao dịch metadata:

1. Chọn bằng chứng readiness phù hợp với nghĩa vụ.
2. Chốt vector snapshot và dữ liệu định danh chuẩn hóa.
3. Chèn `run_request` theo khóa duy nhất; nếu đã có thì đọc lại và kiểm tra cùng nội dung.
4. Bảo đảm có một hàng outbox ứng với request.
5. Commit giao dịch.

Hai evaluator cùng xử lý một sự kiện có thể cùng tính một khóa, nhưng ràng buộc duy nhất trong cơ sở dữ liệu phân xử việc tạo request. Một phép kiểm tra “chưa tồn tại” ở mã ứng dụng, sau đó chèn ngoài giao dịch, không đủ ngăn tranh chấp.

Ràng buộc khóa không tự gửi workflow tới orchestrator. Dispatcher đọc outbox, gửi với định danh/idempotency token xác định nếu API đích hỗ trợ, rồi lưu external run ID.

Trường hợp khó là đích đã nhận yêu cầu nhưng dispatcher chết trước khi lưu xác nhận. Khi phục hồi, dispatcher phải tra cứu yêu cầu đích bằng định danh ổn định hoặc dùng bảo đảm chống trùng của API đích. Nếu đích không hỗ trợ, phải chấp nhận có thể có nhiều attempt thực thi và bảo vệ đầu ra bằng giao thức công bố. Không tuyên bố “exactly once toàn hệ thống” chỉ từ một primary key trong metadata.

Trạng thái claim nên có lease và cơ chế thu hồi sau khi worker chết. Nếu dùng fencing token, nơi ghi kết quả phải kiểm tra token để worker đã mất quyền không công bố kết quả muộn. Việc có một cột token nhưng không kiểm tra tại điểm ghi không tạo ra bảo đảm này.

## 16. Thực thi lại và công bố lại an toàn

Cần phân biệt ba lớp định danh:

| Lớp | Đại diện cho | Khi retry |
|---|---|---|
| `event_id` | Một thông báo cụ thể | Có thể giữ nguyên khi giao lại |
| `run_key` | Một ý định xử lý đầu vào và code/chính sách xác định | Giữ nguyên nếu ý định không đổi |
| `attempt_id` | Một lần thử thực thi | Tạo mới cho lần thử mới |

Một request có thể có nhiều attempt vì worker chết, mạng chậm hoặc hệ xử lý tạm thời không sẵn sàng. Điều cần bảo vệ là không công bố nhiều tác động nghiệp vụ cho cùng ý định.

Một vòng đời minh họa:

```text
Nghĩa vụ:
WAITING_TIME / WAITING_INPUT -> ELIGIBLE -> REQUESTED

Yêu cầu:
PENDING -> DISPATCHED -> RUNNING -> VALIDATING -> PUBLISHED
                           |
                           +-> ATTEMPT_FAILED -> RETRY_PENDING
```

Trạng thái `ELIGIBLE` có thể chỉ là kết quả đánh giá trong một giao dịch. Không bắt buộc lưu mọi trạng thái trung gian thành một hàng riêng.

Tác vụ biến đổi nên:

1. Nhận request và vector snapshot đã chốt.
2. Đọc đúng snapshot hoặc manifest tương ứng.
3. Ghi vào vùng staging có định danh attempt.
4. Kiểm tra đầu ra và kiểm tra lại quyền công bố.
5. Công bố output version theo giao thức commit của hệ đích.
6. Lưu lineage, số liệu và liên kết giữa output với request/attempt.

Một phép `INSERT` cộng thêm vào bảng báo cáo mỗi lần retry thường không an toàn. Có thể dùng output version bất biến và một con trỏ phiên bản được chấp thuận, hoặc thay thế một partition bằng cơ chế giao dịch phù hợp hệ lưu trữ. Không giả định thao tác đổi tên thư mục trên mọi object store có tính nguyên tử giống filesystem cục bộ.

Nếu dữ liệu đã commit nhưng metadata “đã công bố” chưa kịp ghi, bộ đối soát cần tìm output theo `run_key` và xác minh commit trước khi quyết định chạy lại. Nếu metadata đã báo thành công nhưng output chưa tồn tại, đó là lỗi giao thức công bố.

Snapshot bất biến không có nghĩa nó không bao giờ bị phát hiện sai. Một cơ chế thu hồi có thể đánh dấu snapshot không còn được phép sử dụng mà không sửa nội dung manifest. Hệ thống thực tế cần kiểm tra trạng thái thu hồi trước khi bắt đầu hoặc trước khi công bố theo chính sách. Mô hình Python ở trên không cài đặt nhánh này.

## 17. Dữ liệu muộn, điều chỉnh và backfill

### Điều chỉnh là một quyết định nghiệp vụ

Giả sử báo cáo ngày 14 đã công bố từ đợt `r1`. Trưa ngày 15 có dữ liệu hoàn tiền bổ sung. Các lựa chọn hợp lệ phụ thuộc yêu cầu:

- Giữ báo cáo đã chốt và tạo báo cáo điều chỉnh riêng.
- Tạo `close-2025-01-14-r2`, tính lại và thay phiên bản được công bố.
- Tạo kết quả sơ bộ nhiều lần rồi chỉ chốt một bản cuối theo thời hạn.

Phải chọn một chính sách cụ thể. Một sự kiện cập nhật upstream không tự cho phép ghi đè báo cáo tài chính đã chốt.

Trong thiết kế của bài, điều chỉnh sử dụng đợt chốt mới. Cần xác định các snapshot tương thích của cả ba đầu vào cho đợt mới; không chỉ thay `refunds` rồi bỏ trống ý nghĩa của hai đầu vào còn lại. Có thể tái dùng snapshot cũ nếu hợp đồng đợt chốt mới xác nhận chúng vẫn phù hợp.

`run_key` khác giúp phân biệt hai ý định xử lý, nhưng chưa bảo đảm thứ tự công bố. Nếu attempt của `r1` hoàn tất sau khi `r2` đã được duyệt, một quy tắc “ai xong sau thì ghi đè” sẽ đưa báo cáo về bản cũ. Publisher phải kiểm tra revision/epoch được phép và chỉ cập nhật con trỏ công bố theo quy tắc thứ tự đã chốt.

### Backfill bắt đầu từ nghĩa vụ lịch sử

Backfill nên nhận danh sách output partition cần tạo hoặc làm lại, không phụ thuộc broker còn giữ notification của những ngày đó.

Một kế hoạch backfill cần xác định:

| Thành phần | Câu hỏi |
|---|---|
| Phạm vi | Những partition nào, bao gồm hay loại trừ ngày nào? |
| Đầu vào | Dùng snapshot lịch sử nào, còn đọc được không? |
| Code/chính sách | Tái lập bản cũ hay áp dụng bản mới? |
| Đầu ra | Ghi vào vùng riêng hay được thay thế bản đang dùng? |
| Tài nguyên | Giới hạn số partition đồng thời và ngân sách xử lý? |
| Thứ tự | Có phụ thuộc kết quả ngày trước không? |
| Tiến độ | Partition nào đã thành công, thất bại hoặc chưa đủ dữ liệu? |

Khi chỉ dữ liệu của hai trong ba nguồn lịch sử còn được lưu, readiness không được tự hạ chuẩn. Phải báo thiếu snapshot hoặc xin một quyết định nghiệp vụ cụ thể về nguồn thay thế.

Không dùng số lần chạy lịch bị bỏ lỡ làm định nghĩa duy nhất của backfill. Một workflow có thể đã chạy nhưng công bố sai; cũng có thể chưa chạy vì ngày đó không có nghĩa vụ. Cần đối chiếu sản phẩm mong đợi với sản phẩm thực tế.

## 18. Ánh xạ vào công cụ mà vẫn giữ hợp đồng

### Airflow và Dagster

Airflow hỗ trợ lên lịch theo asset. Tài liệu mô tả cập nhật asset từ producer thành công; các kiểu kết hợp như `AssetAndTimeSchedule` và `AssetOrTimeSchedule` có ngữ nghĩa khác nhau. Cần kiểm tra phiên bản và timetable trước khi cấu hình. Một asset update không tự chứng minh toàn bộ hợp đồng readiness của tình huống. [Tài liệu Airflow về asset-aware scheduling](https://airflow.apache.org/docs/apache-airflow/stable/authoring-and-scheduling/asset-scheduling.html).

Dagster có declarative automation với `on_cron`, `eager` và `on_missing`. Các điều kiện sử dụng trạng thái asset/phụ thuộc để yêu cầu thực thi; phạm vi partition của điều kiện mặc định cần được đọc kỹ khi thiết kế backfill. Chúng vẫn cần được ánh xạ sang yêu cầu chất lượng và partition của sản phẩm. [Tài liệu Dagster về declarative automation](https://dagster.io/docs/guides/automate/declarative-automation).

Tên “asset”, “dataset”, “sensor” hoặc “automation” không đủ để kết luận hai công cụ có cùng ngữ nghĩa. Khi đánh giá một adapter, cần hỏi:

- Sự kiện có gắn chính xác partition và snapshot không?
- Nhiều dependency được ghép theo partition hay chỉ theo lần cập nhật gần nhất?
- Sự kiện đã được tiêu thụ khi nào?
- Các thay đổi được gom hay tạo nhiều lần chạy?
- Lịch kết hợp là AND, OR hay tạo hai loại run độc lập?
- Khi pause/restart, điều kiện bị bỏ lỡ được đánh giá lại thế nào?
- Lịch sử và điều chỉnh có được yêu cầu tường minh không?

### dbt và Spark trong workflow

Một request đã được chấp nhận có thể tạo chuỗi:

```text
đọc request + snapshot vector
    -> biến đổi bằng dbt hoặc Spark
    -> kiểm tra đầu ra
    -> công bố partition/version
    -> ghi lineage và trạng thái
```

Không cần dùng cả dbt lẫn Spark nếu phép biến đổi chỉ cần một công cụ. Nếu dùng cả hai, quan hệ phụ thuộc giữa các bước vẫn phải tường minh.

Đối với dbt, cần kiểm soát model selection, biến khoảng dữ liệu, phiên bản project và bằng chứng kiểm tra. Tác vụ dbt thành công chỉ đại diện cho phạm vi lệnh/model được gọi; không nên coi nó là bằng chứng của những nguồn ngoài phạm vi đó.

Đối với Spark, cần ghi external application/job ID, tham số đầu vào, snapshot/manifest và output version. Retry việc submit khác với retry một application đã chạy. Khi phản hồi submit bị mất, cần tra cứu định danh ổn định trước khi quyết định tạo application mới.

Các thông tin trên thuộc metadata vận hành và lineage; không nên chỉ nằm trong log văn bản của một worker có thể bị xóa.

## 19. Độ trễ, hạn công bố và quan sát

Cần đo từng đoạn thay vì chỉ đo runtime của phép biến đổi:

```text
t_data_ready     thời điểm tất cả đầu vào hợp lệ
t_not_before     thời điểm được phép bắt đầu
t_eligible       max(t_data_ready, t_not_before)
t_request        thời điểm ghi yêu cầu
t_start          thời điểm thực thi
t_publish        thời điểm công bố

detection_delay  = t_request - t_eligible
queue_delay      = t_start - t_request
execution_time   = t_publish - t_start
deadline_slack   = deadline - t_publish
```

Trong fixture nhận sự kiện, nếu coi việc đánh giá và cấp worker là tức thời:

| Chỉ số | Giá trị |
|---|---|
| `t_data_ready` | 06:12 |
| `t_eligible` | 06:12 |
| `t_request` và `t_start` | 06:12 |
| `t_publish` | 06:22 |
| Detection delay | 0 phút theo độ phân giải fixture |
| Deadline slack | 8 phút |

Trong nhánh mất thông báo, request được tạo lúc 06:15, detection delay là 3 phút và deadline slack còn 5 phút nếu không có queue delay.

Các giá trị trên là số liệu giả lập, không phải cam kết độ trễ bằng 0 của hệ thống sự kiện hay scheduler thật.

Để lập ngân sách, có thể tính:

```text
thời_điểm_eligible_muộn_nhất =
    deadline
  - ngân_sách_hàng_đợi
  - ngân_sách_thực_thi_và_công_bố
```

Một kịch bản năng lực bổ sung có ngân sách hàng đợi 3 phút và thực thi/công bố 10 phút thì phải eligible trước hoặc đúng 06:17 để hướng tới hạn 06:30. Nếu dữ liệu chỉ ready lúc 06:20, hệ thống cần cảnh báo nguy cơ trễ thay vì đợi đến 06:30 mới báo.

Đây là phép phân bổ ngân sách thiết kế. Không cộng tùy ý các giá trị percentile rồi tuyên bố tổng đó cũng có cùng percentile; cần quan sát phân bố đầu cuối và tương quan tải thực tế.

Các chỉ số nên có:

| Chỉ số | Giúp trả lời |
|---|---|
| Nghĩa vụ chưa hoàn thành theo partition | Đầu ra nào còn thiếu? |
| Thời gian chờ theo dependency | Nguồn nào gây chậm? |
| Tuổi của nghĩa vụ đủ điều kiện nhưng chưa có request | Evaluator/đường đánh thức có vấn đề không? |
| Outbox chưa gửi và request chưa được nhận | Dispatcher hoặc API đích có bị nghẽn không? |
| Queue delay và concurrency | Có thiếu tài nguyên không? |
| Số event giao lại, số request đã tồn tại | Chống trùng có hoạt động không? |
| Request có nhiều attempt | Lỗi nằm ở submit, thực thi hay công bố? |
| Output không khớp request/lineage | Giao thức công bố có lệch không? |
| Tỷ lệ đúng hạn | Sản phẩm đáp ứng nhu cầu người dùng đến mức nào? |

Freshness cũng cần định nghĩa theo sản phẩm. “Vừa có một commit” không chứng minh dữ liệu bao phủ đến thời điểm mong đợi: một commit hôm nay có thể chỉ sửa partition rất cũ. Nên lưu cả thời điểm commit và phạm vi thời gian dữ liệu bao phủ.

Cảnh báo có ích phải kèm workflow, partition, đợt chốt, dependency còn thiếu, deadline, lần đánh giá gần nhất và đường dẫn bằng chứng. Một thông báo “DAG chưa chạy” thường chưa đủ để hành động.

## 20. Các tình huống vận hành và cách xử lý

| Triệu chứng | Điều cần kiểm tra | Hướng xử lý |
|---|---|---|
| Có tệp nhưng workflow không chạy | Tệp có thuộc manifest đầy đủ và đạt kiểm tra không? | Sửa/hoàn tất producer; không bỏ qua readiness |
| Tất cả đầu vào ready nhưng không có request | Nghĩa vụ có tồn tại, đã qua time gate, evaluator còn chạy không? | Chạy đối soát đúng nghĩa vụ, kiểm tra đường đánh thức |
| Notification đến lặp lại | Event ID và snapshot identity có ổn định không? | Đọc lại cùng request; theo dõi lưu lượng giao lại |
| Nhiều workflow trùng cho cùng đầu vào | Có ràng buộc request duy nhất và định danh gửi ổn định không? | Đối soát external run, sửa claim/dispatch |
| Workflow đã chạy nhưng đầu ra sai ngày | Có dùng ngày hiện tại hoặc latest snapshot trong executor không? | Dùng partition/snapshot từ request; đánh giá lại đầu ra bị ảnh hưởng |
| Chạy hàng loạt sau restart | Catchup/backfill, backlog và concurrency được đặt thế nào? | Tách ưu tiên live/backfill, giới hạn số việc đang chạy |
| Worker hết lease vẫn công bố | Sink có kiểm tra quyền/token hiện hành không? | Chặn publisher cũ, đối soát output version |
| Quá deadline mà upstream vẫn thiếu | Thiếu nguồn nào, có hợp đồng sơ bộ/điều chỉnh không? | Báo vi phạm; áp dụng chính sách đã thống nhất |
| Một nguồn có dữ liệu 0 hàng | Có manifest đầy đủ với trạng thái hợp lệ không? | Chấp nhận nếu hợp đồng cho phép rỗng |
| Bản cũ ghi đè bản điều chỉnh | Publisher có kiểm tra revision được duyệt không? | Khôi phục con trỏ đúng và sửa quy tắc công bố |

Không nên khắc phục bằng cách tự đặt mọi dependency thành “thành công”. Cách làm đó xóa bằng chứng thiếu dữ liệu và có thể làm downstream công bố kết quả sai.

Khi cần một lần chạy thủ công, yêu cầu thủ công vẫn phải chỉ ra partition, snapshot, code/policy version, mục đích và quyền thay thế đầu ra. “Manual” là nguồn tạo yêu cầu, không phải lý do miễn mọi hợp đồng dữ liệu.

## 21. Bài tập thực hành

Dùng quy tắc của tình huống, trừ khi đề nói khác.

1. Cả ba nguồn đã ready lúc 05:55 và không có sự kiện nào sau đó. Hệ thống chỉ đánh giá khi có notification. Workflow có chạy lúc 06:00 không? Cần thêm gì?
2. Catalog có `orders/2025-01-14`, `payments/2025-01-13`, `refunds/2025-01-14`, đều PASS. Có được tạo báo cáo ngày 14 không? Vì sao ba cờ dataset success chưa đủ?
3. Hai event ID khác nhau cùng chỉ đến `refunds@f7`. Các đầu vào khác, code và chính sách không đổi. Nên có bao nhiêu request và bao nhiêu event được ghi nhận?
4. Notification cuối lúc 06:12 bị bỏ lỡ. Bộ đối soát chạy các mốc chia hết cho 5 phút. Giả sử không có queue delay và xử lý mất đúng 10 phút: request được tạo lúc nào, công bố lúc nào, còn bao nhiêu phút so với hạn?
5. Với deadline 06:30, ngân sách hàng đợi 3 phút và xử lý/công bố 10 phút, thời điểm eligible muộn nhất theo ngân sách là khi nào?
6. Phân vùng `refunds` không có bản ghi, nhưng producer đã xác nhận hoàn tất và đạt các kiểm tra. Có nên chặn bằng `row_count > 0` không?
7. API đích đã nhận request nhưng dispatcher chết trước khi ghi external run ID. Vì sao primary key trong `run_request` chưa đủ để ngăn một lần thực thi nữa?
8. `r2` đã được công bố lúc 12:00. Một attempt cũ của `r1` hoàn tất lúc 12:05. Nên xử lý yêu cầu công bố của nó thế nào?
9. Trong mô hình Python, thay `on_notice()` để nó ghi trực tiếp manifest PASS từ payload mà không đọc catalog. Nêu hai bảo đảm bị mất; không cần thực hiện thay đổi.
10. Lập một bản thiết kế ngắn cho một sản phẩm dữ liệu của bạn: tín hiệu chính, tín hiệu phục hồi, predicate readiness, khóa request, chính sách dữ liệu muộn và số liệu cần theo dõi.

## 22. Tự đối chiếu

1. Không có cơ chế tự thức dậy đúng 06:00 chỉ vì điều kiện thời gian trở thành đúng. Cần tick lịch hoặc một lịch hẹn bền vững; lần đánh giá 05:55 chỉ ghi trạng thái chờ.
2. Không. Thiếu `payments/2025-01-14` trong đợt chốt yêu cầu. Ba cờ toàn dataset làm mất thông tin partition, snapshot và tính tương thích.
3. Ghi nhận hai sự kiện, tạo một request cho cùng ý định. Nếu lần thực thi thất bại có thể có nhiều attempt, nhưng không phải thêm ý định xử lý mới.
4. Tạo request lúc 06:15, công bố lúc 06:25, còn 5 phút. Đây là nhánh độc lập với nhánh nhận notification lúc 06:12.
5. 06:17, vì 06:30 trừ 3 phút trừ 10 phút bằng 06:17.
6. Không. Dữ liệu rỗng được xác nhận đầy đủ là hợp lệ theo hợp đồng. Số hàng và độ đầy đủ là hai thuộc tính khác nhau.
7. Kho metadata chỉ ngăn tạo lại cùng request nội bộ. Nó không phân xử lần gọi API đã thành công nhưng mất xác nhận. Cần idempotency/tra cứu ở đích, hoặc chấp nhận nhiều attempt và bảo vệ tác động đầu ra.
8. Không cho nó thay con trỏ đang trỏ đến `r2`. Có thể lưu kết quả `r1` vào vùng lịch sử nếu chính sách cho phép, nhưng publisher phải từ chối việc hạ revision của bản đang công bố.
9. Mất bằng chứng snapshot đã commit/đầy đủ/đạt kiểm tra từ nguồn có thẩm quyền; và có thể biến thông báo sớm, cũ hoặc sai nội dung thành trạng thái ready. Payload không thay thế được hợp đồng công bố.
10. Bản thiết kế phải xác định được một partition cụ thể sẽ chạy khi nào, với đầu vào nào, và cách phát hiện nó bị bỏ sót. Chỉ liệt kê tên công cụ hoặc cron expression chưa đủ.

Một cách tự mở rộng fixture là thêm trường hợp mọi đầu vào ready trước 06:00, sau đó gọi `reconcile()` lúc 06:00. Một cách khác là gửi notice của partition cũ và xác nhận nó không cung cấp manifest còn thiếu cho partition đang chờ. Các thay đổi này là bài thực hành của người học, không phải một yêu cầu sửa mã sản xuất.

## 23. Mẫu quyết định thiết kế có thể review

Với tình huống trong bài, có thể ghi quyết định như sau:

```yaml
product: daily_finance
business_partition: 2025-01-14
business_timezone: Asia/Ho_Chi_Minh
close_id: close-2025-01-14-r1

wakeups:
  primary: published_partition_notification
  time_gate_wakeup: "2025-01-15T06:00:00+07:00"
  recovery: "reconcile outstanding obligations every 5 minutes"

eligibility:
  not_before: "2025-01-15T06:00:00+07:00"
  required_inputs: [orders, payments, refunds]
  matching: "same business partition and approved close_id"
  evidence: "committed immutable manifest, complete, quality PASS"
  empty_partition: allowed_with_completion_evidence

request_identity:
  fields:
    - workflow
    - output_partition
    - close_id
    - input_snapshot_vector
    - code_version
    - policy_version

publication:
  deadline: "2025-01-15T06:30:00+07:00"
  duplicate_effect: prevent_with_versioned_commit
  correction: new_approved_close_id
  older_revision: cannot_replace_newer_approved_revision
```

Đây là hồ sơ quyết định theo quy ước của bài, không phải file cấu hình của Airflow hay Dagster. Trong triển khai, bổ sung chủ sở hữu nguồn, vị trí catalog, định danh hệ đích, ngân sách hàng đợi, thời gian lưu snapshot và quy trình xử lý vi phạm.

Một bản thiết kế đủ rõ để review phải giúp người khác trả lời được:

- Công việc nào đáng ra phải tồn tại dù chưa nhận được sự kiện?
- Tín hiệu nào đánh thức evaluator và tín hiệu phục hồi nào bù cho nó?
- Dữ liệu nào chứng minh đúng kỳ xử lý đã sẵn sàng?
- Snapshot nào được cố định trong request và đọc khi thực thi?
- Chống trùng ở tầng sự kiện, request, dispatch và công bố được thực hiện ra sao?
- Nếu dữ liệu đến sau, code thay đổi hoặc chạy lại lịch sử thì đầu ra nào được phép thay thế?
- Khi có nguy cơ trễ hạn, hệ thống chỉ ra nguyên nhân và người chịu trách nhiệm bằng bằng chứng nào?

Lựa chọn lịch, sự kiện và độ sẵn sàng trở nên kiểm chứng được khi mỗi câu trả lời gắn với trạng thái bền vững, một điều kiện cụ thể và một cách phục hồi.
