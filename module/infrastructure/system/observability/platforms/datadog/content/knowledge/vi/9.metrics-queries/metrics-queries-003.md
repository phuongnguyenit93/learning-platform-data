# Tổng hợp theo thời gian và lựa chọn rollup

Một biểu đồ nhìn trong 15 phút có thể thấy một đỉnh rõ ràng, nhưng khi mở rộng ra một ngày thì đường trở nên phẳng hơn. Điều này chưa chắc do dữ liệu thay đổi. Các điểm nguồn có thể đã được tổng hợp vào những khoảng thời gian lớn hơn để biểu đồ thể hiện được cả cửa sổ dài.

**Rollup** liên quan việc gom dữ liệu theo thời gian và áp dụng phép tổng hợp phù hợp. Chọn khoảng cùng phép tổng hợp quyết định bạn đang xem mức trung bình, đỉnh, tổng số hay một thống kê khác.

Bài học giải thích time aggregation trong Datadog, phân biệt nó với tổng hợp giữa các nguồn, và cách giữ đúng ngữ nghĩa khi dữ liệu là gauge, count, rate hoặc distribution. Các bộ số trong bài được dùng để tính toán minh họa, không mô tả mặc định của mọi truy vấn.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt time aggregation với space aggregation.
- Giải thích ảnh hưởng của độ rộng rollup tới số điểm và hình dạng biểu đồ.
- Chọn avg, max, min hoặc sum theo đại lượng cần đo.
- Nhận diện việc cộng gauge hoặc rate sai ngữ nghĩa.
- Phân biệt bucket cố định với cửa sổ trượt.
- Giải thích tác động của bucket chưa hoàn tất, dữ liệu muộn và missing.
- Kiểm tra rollup trong dashboard và monitor theo câu hỏi vận hành.

Bạn nên hiểu metric type, tag và đơn vị. Không cần thay truy vấn production để làm bài tập.

## 2. Hai chiều tổng hợp cần tách

### Tổng hợp giữa nguồn: space aggregation

Nhiều host hoặc instance có thể gửi cùng một tên metric với tag khác nhau. Space aggregation kết hợp các chuỗi theo nhóm được chọn.

Ví dụ:

```text
avg:lab.queue_depth{env:lab}
```

Phần `avg:` nói về phép kết hợp các nguồn phù hợp với truy vấn, theo ngữ nghĩa và nhóm liên quan.

Nếu thêm nhóm:

```text
avg:lab.queue_depth{env:lab} by {service}
```

Bạn xem từng nhóm service thay vì một tập tổng hợp chung.

### Tổng hợp theo thời gian: time aggregation

Một chuỗi có nhiều mẫu trong một khoảng. Time aggregation gom các mẫu vào bucket thời gian để trả ra ít điểm hơn hoặc một đại lượng phù hợp với khoảng đó.

Ví dụ gauge:

```text
avg:lab.queue_depth{env:lab}.rollup(avg,60)
```

Phần `.rollup(avg,60)` yêu cầu tổng hợp theo thời gian bằng avg với khoảng 60 giây trong phạm vi được hỗ trợ. `avg:` ở đầu và `avg` trong rollup có vai trò khác nhau.

Không đọc một chữ avg rồi bỏ qua chiều còn lại. Cần biết đang kết hợp những nguồn nào và đang tổng hợp qua khoảng nào.

## 3. Rollup làm gì với các mẫu?

Giả sử một gauge có sáu mẫu trong một phút, với phạm vi và điều kiện đã được xác định:

```text
10, 10, 10, 100, 10, 10
```

Các phép tổng hợp cho kết quả:

| Phép | Kết quả | Câu hỏi khái niệm |
| --- | --- | --- |
| Avg | 25 | Mức trung bình của các mẫu đang xét là bao nhiêu? |
| Max | 100 | Giá trị lớn nhất đã quan sát là bao nhiêu? |
| Min | 10 | Giá trị nhỏ nhất đã quan sát là bao nhiêu? |
| Sum | 150 | Tổng số học của các giá trị mẫu là bao nhiêu? |

Nếu gauge là độ sâu queue, 150 không có nghĩa đã có 150 công việc đi vào queue. Bạn đã cộng nhiều snapshot của một trạng thái.

Nếu chỉ xem avg 25, bạn có thể không thấy rõ đỉnh 100. Nếu chỉ xem max 100, bạn chưa biết đỉnh kéo dài bao lâu hoặc phần lớn thời gian ở mức nào.

Chọn phép tổng hợp theo câu hỏi, không theo đường biểu diễn trông rõ nhất.

## 4. Chọn phép tổng hợp theo đại lượng

| Đại lượng | Phép có thể phù hợp | Điều cần tránh |
| --- | --- | --- |
| Queue depth, CPU, bộ nhớ | Avg để xem mức nền; max để xem đỉnh; lựa chọn khác theo nhu cầu | Gọi tổng snapshot là lượng công việc hoặc tài nguyên đã tiêu thụ |
| Count trong các khoảng không chồng nhau | Sum để xem tổng số theo phạm vi | Cộng những cửa sổ đã chồng nhau |
| Rate theo giây | Cách tổng hợp hoặc chuyển sang count phù hợp với thời gian | Cộng các giá trị rate rồi bỏ qua độ dài khoảng |
| Độ trễ phân bố | Phép tổng hợp phân bố được hỗ trợ | Trung bình các P95 cục bộ để gọi là P95 toàn cửa sổ |
| Giá trị gần nhất | Cách biểu diễn phù hợp với mục tiêu gần nhất | Dùng nó như đại diện chắc chắn cho toàn khoảng |

Một metric có thể cần nhiều góc nhìn. Dashboard có avg và max cạnh nhau có thể giúp phân biệt mức nền với đỉnh, miễn là ghi rõ phạm vi và đơn vị.

### Avg theo mẫu không luôn là trung bình theo thời gian vật lý

Nếu mẫu được gửi không đều, một giai đoạn gửi dày có thể đóng góp nhiều mẫu hơn. Không mặc định avg số học của mẫu bằng trung bình có trọng số theo thời gian của trạng thái liên tục.

Cách lấy mẫu, interpolation và rollup ảnh hưởng phép tính. Nếu câu hỏi đòi diện tích theo thời gian hoặc lượng tiêu thụ, cần phương pháp phù hợp với đơn vị và dữ liệu nguồn.

## 5. Ví dụ truy vấn gauge có rollup rõ ràng

Xem mức trung bình theo phút:

```text
avg:lab.queue_depth{env:lab,service:checkout-worker}.rollup(avg,60)
```

Xem đỉnh quan sát theo phút trong tập nguồn phù hợp:

```text
max:lab.queue_depth{env:lab,service:checkout-worker}.rollup(max,60)
```

Những truy vấn này khác cả phép kết hợp nguồn và phép tổng hợp thời gian. Khi muốn chỉ đổi một yếu tố để so sánh, giữ những phần còn lại ổn định và đọc rõ ngữ nghĩa kết quả.

Tên metric là ví dụ. Kiểm tra nó thực sự là gauge, có tag mong muốn và không bị thu trùng từ nhiều collector trước khi dùng phép tổng.

### Đơn vị sau rollup vẫn cần giải thích

Avg hoặc max của queue depth vẫn biểu diễn số phần tử theo cách tương ứng. Tổng snapshot có đơn vị kiểu “tổng các mẫu số phần tử”, không tự là số công việc duy nhất.

Một đường CPU max theo phút phản ánh đỉnh đã quan sát và tổng hợp, không bảo đảm bắt được mọi biến động xảy ra giữa các lần nguồn đo.

## 6. Count và rate cần cách tổng hợp đúng

Giả sử dữ liệu thể hiện 12 request/giây đều trong một phút, đầy đủ theo giả định ví dụ:

```text
Cường độ trung bình: 12 request/giây.
Tổng trong phút: 12 × 60 = 720 request.
```

Nếu có sáu giá trị rate đều bằng 12, cộng sáu số thành 72 rồi gọi là tổng request sẽ sai. Mỗi giá trị đại diện một khoảng thời gian, không phải một count độc lập.

Trong Datadog, count/rate modifiers như `.as_count()` hoặc `.as_rate()` có hành vi tổng hợp theo kiểu metric tương ứng. Cần dùng đúng loại và kiểm tra rollup, thay vì tự đổi đơn vị bằng một phép nhân cố định cho mọi biểu đồ.

Ví dụ hình dạng truy vấn count:

```text
sum:lab.requests{env:lab,service:checkout-api}.as_count()
```

Khi bổ sung khoảng rollup, kiểm tra cấu hình cùng cú pháp được nơi truy vấn hỗ trợ và giữ phép tổng hợp phù hợp với số lượng. Không áp một rollup avg của gauge vào count mà không đọc hợp đồng dữ liệu.

### Nguồn counter tích lũy cần được chuyển đổi từ trước

Nếu nguồn trả tổng từ khi tiến trình chạy, việc tổng hợp theo thời gian không tự sửa được việc gửi sai kiểu. Collector cần xử lý chênh lệch và reset theo cơ chế phù hợp.

Không cộng các snapshot tích lũy rồi coi đó là số request trong giờ. Kiểm tra kiểu nguồn và pipeline trước khi chỉnh rollup.

## 7. Vì sao khoảng xem dài làm độ phân giải thay đổi?

Một chuỗi trong 24 giờ với điểm mỗi giây có rất nhiều giá trị. Nền tảng và giao diện có giới hạn hoặc chính sách về số điểm, độ phân giải và dữ liệu lưu theo thời gian.

Datadog có thể thực hiện rollup tự động theo cửa sổ, loại truy vấn và khả năng dữ liệu. Khi mở rộng khoảng xem, các bucket có thể lớn hơn và đường biểu diễn thay đổi.

Không giả định mọi loại metric hoặc mọi chế độ truy vấn có cùng quy tắc tự động. Count/rate modifiers và distribution còn có ngữ nghĩa riêng.

### Yêu cầu nhỏ hơn không tạo lại dữ liệu chi tiết

Nếu dữ liệu khả dụng hoặc cơ chế truy vấn chỉ hỗ trợ độ phân giải thô hơn, yêu cầu rollup rất ngắn không khôi phục những mẫu đã không còn hoặc không được trả về.

Khi điều tra một đỉnh, thu hẹp khoảng thời gian và kiểm tra độ phân giải thực tế. Đồng thời biết nguồn có đo được đỉnh đó không. Dữ liệu không được quan sát tại nguồn không thể được tạo ra bằng zoom.

### Không kết luận sự cố biến mất vì đường phẳng hơn

Một đợt tăng ngắn có thể bị làm mờ bởi avg trên bucket lớn. Ngược lại, rollup max có thể giữ một đỉnh nhưng làm người xem khó biết nó tồn tại bao lâu.

Ghi rõ khoảng rollup khi chia sẻ hình hoặc so sánh dashboard để người đọc không đánh đồng hai độ phân giải.

## 8. Số điểm là ước lượng truy vấn, không phải hóa đơn metrics

Một ước lượng đơn giản cho một chuỗi:

```text
Số điểm hiển thị gần đúng ≈ độ dài khoảng xem / khoảng rollup.
```

Ví dụ một ngày có 86.400 giây:

| Rollup | Điểm gần đúng mỗi chuỗi | Với 120 chuỗi hiển thị |
| --- | --- | --- |
| 60 giây | 1.440 | 172.800 |
| 300 giây | 288 | 34.560 |

Các con số chỉ minh họa quy mô. Thực tế còn có ranh giới bucket, giới hạn kết quả và cách trả dữ liệu.

Rollup lớn hơn có thể giảm lượng điểm cần xem hoặc xử lý trong truy vấn, nhưng không tự xóa những tổ hợp tag đã được thu thập. Không dùng số điểm trên biểu đồ như công thức tính custom metrics.

Nếu mục tiêu là giảm cardinality hoặc mức thu thập, cần thay đổi nguồn hoặc cơ chế quản lý dữ liệu phù hợp. Việc bỏ group-by hay tăng rollup chỉ thay cách xem chưa chắc giải quyết mức sử dụng ở phía trước.

## 9. Bucket cố định khác cửa sổ trượt

### Bucket cố định

Có thể hình dung dữ liệu được chia thành các khoảng không chồng nhau theo một mốc căn chỉnh:

```text
[10:00, 10:01)
[10:01, 10:02)
[10:02, 10:03)
```

Đây là minh họa ranh giới. Khi truy vấn thật, kiểm tra cách căn chỉnh, múi giờ hoặc tùy chọn lịch nếu có; không suy đoán từ vị trí nhãn trên trục.

### Cửa sổ trượt

Mỗi điểm có thể tổng hợp dữ liệu của khoảng gần nhất, chẳng hạn 60 giây trước điểm đó. Những cửa sổ liên tiếp thường chồng nhau.

```text
Tại 10:01:00: xem 60 giây gần nhất.
Tại 10:01:10: tiếp tục xem 60 giây gần nhất.
```

Hai kết quả có nhiều dữ liệu chung. Cộng số đếm của mọi cửa sổ trượt có thể đếm cùng sự kiện nhiều lần.

### Làm mượt và đánh đổi

Cửa sổ trượt hoặc các phép làm mượt giúp nhìn xu hướng, nhưng có thể làm một thay đổi đột ngột xuất hiện từ từ hoặc ảnh hưởng các điểm sau đó.

Phân biệt thao tác làm mượt với thay nhịp thu thập nguồn. Chúng không tạo thêm mẫu và không sửa một pipeline mất dữ liệu.

## 10. Bucket đang mở và dữ liệu đến muộn

Bucket cuối của biểu đồ có thể chưa thu đủ khoảng thời gian. Tổng số trong bucket đó có thể thấp hơn các bucket đã hoàn tất chỉ vì thời gian chưa trôi qua hết.

Giả sử bạn xem một bucket một phút khi mới qua 10 giây. Số request tích lũy của 10 giây không nên so trực tiếp với tổng một phút đầy đủ rồi kết luận lưu lượng giảm mạnh.

Rate, avg hoặc các thống kê khác có ngữ nghĩa riêng, nhưng vẫn cần kiểm tra lượng dữ liệu và độ bao phủ.

### Dữ liệu có thể tới sau thời điểm đánh giá

Khi mẫu có timestamp thuộc bucket trước nhưng tới muộn, truy vấn lại có thể thay đổi kết quả lịch sử theo khả năng tiếp nhận của pipeline.

Cần phân biệt:

- Thời điểm giá trị có ý nghĩa ở nguồn.
- Thời điểm collector đọc.
- Thời điểm dữ liệu sẵn cho truy vấn.

Không mặc định mọi dữ liệu muộn đều được giữ hoặc mọi quyết định monitor trước đó được tự đánh giá lại. Kiểm tra hành vi của loại dữ liệu và monitor đang dùng.

### Khi so sánh trước và sau

Dùng những khoảng đã có độ bao phủ tương đương, ghi mốc thời gian tuyệt đối và cùng độ phân giải khi có thể. Tránh so một bucket mới mở với một bucket hoàn chỉnh mà không ghi rõ.

## 11. Missing, zero và interpolation có thể đổi kết quả

Một bucket không có mẫu không có nghĩa giá trị đại lượng bằng 0. Nó có thể là không có sự kiện, mất thu thập, dữ liệu trễ hoặc lọc sai tag.

Với gauge, interpolation hoặc giữ giá trị có thể làm đường biểu diễn liên tục. Những giá trị được tạo để biểu diễn không phải các phép đo mới từ nguồn.

Khi cần điều tra khoảng trống của gauge, có thể xem cách tắt fill tương ứng, ví dụ:

```text
avg:lab.queue_depth{env:lab}.fill(null)
```

Truy vấn vẫn chịu rollup và các phép tổng hợp khác. Nó không bảo đảm trả từng raw sample ban đầu.

### Một nguồn biến mất làm tập tổng hợp thay đổi

Nếu trung bình qua các host mà một host tải cao không còn dữ liệu, giá trị có thể giảm vì tập nguồn còn lại khác. Nếu có giữ mẫu cũ, hình dạng có thể lại khác.

Kiểm tra cả số nguồn mới có dữ liệu và vòng đời workload. Một pod bị kết thúc đúng kế hoạch không nên được diễn giải giống mất telemetry bất ngờ.

## 12. Tỷ lệ: tổng hợp tử và mẫu trước hay sau phép chia?

Hai công thức có thể trả lời hai câu hỏi khác nhau:

```text
Trung bình các tỷ lệ của từng bucket.

Tổng lỗi qua các bucket / tổng request qua các bucket.
```

Ví dụ:

| Bucket | Request | Lỗi | Tỷ lệ lỗi |
| --- | --- | --- | --- |
| A | 1.000 | 10 | 1% |
| B | 10 | 5 | 50% |

Trung bình hai tỷ lệ là 25,5%. Tỷ lệ lỗi trên toàn bộ request là:

```text
(10 + 5) / (1.000 + 10) ≈ 1,49%.
```

Nếu câu hỏi là tỷ lệ request lỗi trong toàn cửa sổ, công thức thứ hai phù hợp với dữ liệu đã cho. Phải giữ cùng phạm vi nguồn, cửa sổ và độ bao phủ của tử số cùng mẫu số.

Trong Datadog, metric type, modifier và cách formula hoặc monitor đánh giá có thể ảnh hưởng thứ tự tổng hợp. Kiểm tra biểu thức cuối cùng bằng tập số nhỏ thay vì chỉ nhìn đường tỷ lệ có vẻ hợp lý.

Mẫu số bằng 0 hoặc missing còn cần hành vi riêng; không ép mọi trường hợp thành tỷ lệ 0%.

## 13. Phân vị không phải một gauge để trung bình tùy ý

Nếu một metric là P95 đã được tính cục bộ trong từng khoảng, rollup avg của các giá trị P95 chỉ là trung bình những P95 đó. Nó không tự là P95 của mọi request trong khoảng lớn hơn.

Rollup max cho biết giá trị P95 cục bộ lớn nhất được quan sát trong phạm vi, một câu hỏi khác nữa.

Khi cần phân vị của tập request hợp nhất, sử dụng dữ liệu phân bố và phép tổng hợp được hỗ trợ. Distribution có cơ chế tổng hợp riêng; không áp mọi tham số aggregator của gauge một cách máy móc cho loại này.

Kiểm tra nguồn phân vị, tập tag, số quan sát và cấu hình hỗ trợ. Nếu những quan sát đã bị mất do tổng hợp trước, đổi truy vấn không khôi phục được toàn bộ tập dữ liệu.

## 14. Rollup và cửa sổ monitor là hai lớp

Rollup quyết định cách dữ liệu được gom theo thời gian trong truy vấn. Cửa sổ monitor quyết định khoảng dữ liệu mà điều kiện cảnh báo đánh giá theo cơ chế loại monitor.

Một monitor xem vài phút gần nhất có thể chứa nhiều bucket rollup. Lựa chọn avg, sum hoặc max ở các lớp cần phù hợp với mục tiêu.

Trước khi dùng explicit rollup trong monitor, kiểm tra:

- Bucket có căn chỉnh phù hợp với cửa sổ đánh giá không?
- Có bucket đang mở hoặc dữ liệu thường tới muộn không?
- Loại monitor yêu cầu hoặc xử lý cửa sổ chưa đủ dữ liệu thế nào?
- Hành vi no-data có đúng kỳ vọng không?
- Ngưỡng đang nói về trung bình, đỉnh hay số lượng?

Một lựa chọn đánh giá trễ nếu được hỗ trợ có thể giúp chờ dữ liệu đầy đủ hơn, đồng thời làm chậm phản ứng. Không dùng nó để che pipeline thường xuyên lỗi.

Đừng coi một query đẹp trên dashboard là bằng chứng monitor sẽ phản ứng đúng. Cần kiểm tra những trạng thái liên quan đến dữ liệu và thời gian của monitor.

## 15. Quy trình chọn rollup

1. Viết rõ câu hỏi: mức nền, đỉnh, tổng số hay phân vị.
2. Kiểm tra metric type, đơn vị và biến đổi từ nguồn.
3. Xác định tập nguồn cùng các nhóm cần xem.
4. Xem nhịp thu thập, độ phân giải khả dụng và độ trễ thông thường.
5. Chọn khoảng rollup đủ chi tiết cho câu hỏi nhưng có thể đọc được.
6. Chọn phép tổng hợp đúng ngữ nghĩa.
7. Kiểm tra một đoạn ngắn với dữ liệu đã biết, rồi mở rộng khoảng xem.
8. Đối chiếu bucket cuối, missing, interpolation và dữ liệu muộn.
9. Nếu dùng cảnh báo, kiểm tra thêm cửa sổ và quy tắc đánh giá.

Không có một khoảng rollup duy nhất tốt cho mọi dịch vụ. Một góc xem theo tháng phục vụ xu hướng có mục tiêu khác màn hình điều tra sự cố trong vài phút.

## 16. Mẫu ghi nhận truy vấn

```text
Câu hỏi vận hành:
Metric / kiểu / đơn vị:
Nguồn và tag được chọn:
Nhóm kết quả:

Khoảng thời gian và múi giờ:
Nhịp dữ liệu nguồn:
Phép tổng hợp giữa nguồn:
Rollup theo thời gian:
Fill / interpolation / modifier:

Bucket cuối có hoàn tất không?
Có dữ liệu tới muộn hoặc nguồn bị thiếu không?
Cách diễn giải kết quả bằng một câu:
Monitor phụ thuộc và cửa sổ nếu có:
```

Mẫu giúp người khác hiểu ý nghĩa biểu đồ và tái hiện phép xem. Không chỉ gửi một ảnh chụp không có khoảng thời gian hoặc độ phân giải.

## 17. Bài tập thực hành tư duy

Một gauge có sáu mẫu trong một phút:

```text
5, 5, 5, 80, 5, 5
```

Hãy trả lời:

1. Avg, max và sum của tập mẫu là bao nhiêu?
2. Nếu đây là queue depth, mỗi kết quả nói điều gì và không nói điều gì?
3. Vì sao avg có thể che một đỉnh đáng quan tâm?
4. Nếu chỉ có một đỉnh rất ngắn nằm giữa hai lần đo nguồn, đổi rollup có thể tạo lại nó không?

Tiếp theo, một biểu đồ count theo phút có bucket cuối mới qua 10 giây:

5. Vì sao không nên so tổng hiện tại với một phút đầy đủ mà không ghi bối cảnh?
6. Nếu mẫu đến muộn, truy vấn lại khoảng cũ có thể thay đổi ra sao?
7. Nếu muốn dùng làm monitor, cần kiểm tra những lớp thời gian nào?

Bài làm đạt yêu cầu khi tách đại lượng nguồn, phép tổng hợp, độ bao phủ và mục tiêu cảnh báo.

## 18. Tự kiểm tra

1. `avg:` đầu truy vấn và `avg` trong `.rollup(avg,60)` khác vai trò thế nào?
2. Vì sao tổng các snapshot gauge không tự là tổng công việc?
3. Khi rate đều 12 request/giây trong một phút, tổng request theo giả định đầy đủ là bao nhiêu?
4. Vì sao khoảng xem dài có thể làm đỉnh trông thấp đi?
5. Rollup lớn hơn có tự giảm cardinality đã thu thập không?
6. Bucket cố định khác cửa sổ trượt ở điểm nào?
7. Vì sao tổng các cửa sổ count chồng nhau có thể đếm trùng?
8. Khi nào trung bình tỷ lệ khác tỷ lệ của tổng?
9. Vì sao rollup avg của P95 không tự là P95 của cửa sổ lớn hơn?

Hãy trả lời bằng loại dữ liệu, tập nguồn và khoảng thời gian cụ thể. Rollup có ích khi nó giữ đúng câu hỏi cần trả lời và làm rõ những thông tin đã được tổng hợp đi.
