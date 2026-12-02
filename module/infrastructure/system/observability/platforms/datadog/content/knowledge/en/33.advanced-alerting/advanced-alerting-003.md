# Outlier monitor và so sánh giữa các thành viên cùng nhóm

Một worker có thể đáng chú ý vì khác phần còn lại dù chưa vượt một mốc cố định. Ngược lại, cả cụm có thể cùng chậm nhưng không thành viên nào nổi bật so với đồng nghiệp. Outlier monitor giúp trả lời câu hỏi thứ nhất: **thành viên nào đang có hành vi khác nhóm so sánh phù hợp?**

Bài học thuộc chương **Cảnh báo nâng cao**, hướng dẫn thiết kế nhóm so sánh, hiểu các thuật toán Datadog cung cấp và kiểm chứng kết quả trước khi dùng để vận hành. Tên metric, tag, con số và tình huống trong bài đều tự dựng cho lab. Bài viết không chạy thuật toán, phát telemetry, tạo/sửa monitor hoặc gửi thông báo thật.

## 1. Phân biệt outlier, threshold và anomaly theo câu hỏi

| Câu hỏi cần trả lời | Cơ chế thích hợp để cân nhắc | Mốc so sánh chính |
|---|---|---|
| CPU đã vượt giới hạn cần xử lý chưa? | Metric threshold | Một điều kiện số được định nghĩa |
| Một host khác những host tương đương thế nào? | Outlier | Các thành viên cùng tập query |
| Một chuỗi khác hành vi lịch sử kỳ vọng của nó thế nào? | Anomaly | Mô hình hành vi dựa trên lịch sử |

Datadog mô tả các loại phát hiện này tại [Metric Monitor](https://docs.datadoghq.com/monitors/types/metric/). Chọn theo mục đích; một cơ chế không tự thay thế mọi câu hỏi còn lại.

Ví dụ CPU 55% trên một host có thể khác rõ các host còn lại ở 15–20%, dù chưa vượt một threshold 85% của lab. Có thể đó là lệch tải, workload hợp lệ hoặc lỗi cục bộ; outlier là tín hiệu để điều tra, không tự là chẩn đoán nguyên nhân.

Nếu tất cả host đều lên 95%, một kiểm tra tương đối có thể không thấy thành viên khác nhóm. Một threshold về mức nguy hiểm hoặc tín hiệu tác động ứng dụng có thể vẫn cần thiết cho câu hỏi khác đó.

Không gọi mọi outlier là “host hỏng”. Điều đã quan sát được là khác biệt theo metric, query, thuật toán và cửa sổ đã chọn. Kết luận vận hành cần context về công việc, tài nguyên và tác động.

## 2. Điều kiện đầu vào quan trọng hơn việc chọn thuật toán trước

Tài liệu Datadog yêu cầu metric được group thành tập có **ít nhất ba thành viên** và hành vi vốn tương đồng. Xem [Outlier Monitor — Define the metric](https://docs.datadoghq.com/monitors/types/outlier/#define-the-metric).

Những thành viên cần có lý do được so với nhau:

- Cùng vai trò công việc hoặc lớp phục vụ.
- Tài nguyên/capacity có thể so được, hoặc metric đã được chuẩn hóa có ý nghĩa.
- Tải đầu vào và lịch hoạt động có quan hệ đủ tương đồng.
- Cùng đơn vị, cách instrument và cadence phù hợp.
- Tags/group keys thực tồn tại và có dữ liệu trong khoảng xét.

“Cùng là host” chưa đủ. Worker batch, API worker và database node có thể có CPU rất khác nhau ngay khi tất cả khỏe.

Một tập có ba thành viên đáp ứng điều kiện số tối thiểu vẫn chưa chứng minh baseline đáng tin. Nếu hai thành viên đổi vai trò hoặc cùng gặp lỗi, phần còn lại có thể bị nhìn như nhóm khác thường. Cần hiểu số thành viên và tỷ lệ mỗi loại công việc theo thời gian.

Bắt đầu bằng graph các series chưa áp thuật toán. Nếu chúng vốn tạo thành các dải ổn định khác nhau, hãy làm rõ nguyên nhân trước khi tăng tolerance để làm biến mất kết quả không mong muốn.

## 3. Thiết kế nhóm so sánh bằng filter và grouping

Giả sử `lab.worker.cpu_pct` là GAUGE 0–100. Mỗi worker có tags `env`, `service`, `pool`, `region` và `host`. Một nhóm lab được thiết kế là API workers cùng pool, cùng region:

```text
avg:lab.worker.cpu_pct{env:lab,service:checkout,pool:api,region:lab-a} by {host}
```

Đọc query thành hai quyết định:

| Phần | Vai trò trong ví dụ |
|---|---|
| Filter | Chọn cohort checkout API ở lab-a |
| `by {host}` | Giữ mỗi host thành một series để so |

Nếu bỏ `by {host}`, các host có thể bị tổng hợp thành một series và mất đối tượng thành viên cần so. Nếu bỏ filter `pool:api`, batch workers có thể lọt vào nhóm so sánh.

Thêm nhiều tag vào `by` tạo các series theo các tổ hợp tag; đừng mặc định nó tự chia thuật toán thành các cohort độc lập theo mọi tag đó. Nếu cần mỗi region là một nhóm đồng nghiệp riêng, thiết kế query/filter và monitor tương ứng rồi kiểm tra tập series thực được so.

Ví dụ kế hoạch tự dựng:

```text
Cohort A: env:lab, service:checkout, pool:api, region:lab-a
Cohort B: env:lab, service:checkout, pool:api, region:lab-b

Thành viên so trong mỗi cohort: host
Không trộn pool:batch với pool:api nếu chưa có lý do so sánh
```

Không chọn cohort chỉ để kết quả bớt cảnh báo. Cohort phải thể hiện các thành viên dự kiến có hành vi có thể so được. Nếu mục tiêu là phát hiện lệch **giữa region**, region lại là thành viên cần giữ, và câu hỏi/cách chuẩn hóa phải được thiết kế khác.

## 4. Ví dụ năm worker: dữ liệu gợi ý khác biệt, chưa phải kết quả thuật toán

Bảng CPU tự dựng cho năm API worker cùng capacity và cùng kiểu tải theo giả định lab:

| Host | T1 | T2 | T3 | T4 |
|---|---:|---:|---:|---:|
| worker-a | 40 | 42 | 41 | 43 |
| worker-b | 41 | 43 | 42 | 44 |
| worker-c | 39 | 41 | 40 | 42 |
| worker-d | 40 | 42 | 42 | 43 |
| worker-e | 40 | 75 | 80 | 82 |

Có cơ sở đặt câu hỏi vì sao worker-e khác phần còn lại từ T2. Chưa có cơ sở ghi “Datadog chắc chắn alert” chỉ từ bảng này: kết quả còn phụ thuộc thuật toán, cửa sổ, aggregation, tolerance và dữ liệu thực đưa vào.

Các bước điều tra có thể gồm:

1. Xem request rate theo host: worker-e có nhận nhiều việc hơn không?
2. Kiểm tra role/capacity/version: cohort có còn đồng nhất không?
3. Đối chiếu logs/traces của phạm vi liên quan nếu được phép.
4. Kiểm tra cadence, timestamp và dữ liệu thiếu có tạo hình dạng giả không?
5. Sau đó mới diễn giải kết quả outlier cùng tác động vận hành.

Nếu worker-e đang được giao một tác vụ đặc biệt hợp lệ, khác biệt có thể là dự kiến. Khi đó cần điều chỉnh mô hình nhóm so hoặc mục đích cảnh báo, thay vì coi thuật toán sai chỉ vì nó nhận ra khác biệt có thật.

## 5. Hai họ thuật toán và các phiên bản scaled

Datadog cung cấp DBSCAN, MAD, scaledDBSCAN và scaledMAD; % là tùy chọn của họ MAD. Cú pháp hàm và tham số được mô tả trong [Algorithms — Outliers](https://docs.datadoghq.com/dashboards/functions/algorithms/#outliers).

| Lựa chọn | Góc nhìn chính để người vận hành hiểu | Điều cần thử với lịch sử |
|---|---|---|
| DBSCAN | Gom các chuỗi có hình dạng/giá trị gần nhau trong cửa sổ | Khác biệt hình dạng, lệch pha và nhóm lớn nhất |
| MAD | Độ lệch của điểm so với median và tỷ lệ điểm bị đánh dấu trong series | Độ phân tán tự nhiên và mức kéo dài của khác biệt |
| scaledDBSCAN | Biến thể xét thêm quy mô của dữ liệu khi xác định khoảng gần | Chênh lệch nhỏ so với magnitude có đáng hành động không? |
| scaledMAD | Biến thể scaled của cách tiếp cận MAD | Những khác biệt nhỏ tương đối có bị bỏ qua ngoài ý muốn không? |

Bảng là cách đặt câu hỏi vận hành, không phải công thức triển khai đầy đủ của Datadog. Không dùng một nhãn thuật toán như cam kết chắc chắn bắt được mọi kiểu lỗi.

Tài liệu hiện hành chọn DBSCAN làm mặc định và hướng dẫn thử/tinh chỉnh khi kết quả chưa phù hợp. Giữ baseline thuật toán đó để đối chiếu thay vì thay mọi tham số và thuật toán cùng lúc mà không biết yếu tố nào làm kết quả đổi.

## 6. DBSCAN trong Datadog so các chuỗi trong cửa sổ

Datadog mô tả biến thể DBSCAN của mình bằng cách xem mỗi series như một điểm nhiều chiều, với các phần tử là giá trị theo thời gian. Các series gần nhau tạo cluster; series không thuộc cluster lớn nhất được xem là outlier theo cơ chế đó. Tolerance điều chỉnh khoảng cách được chấp nhận. Xem phần giải thích kỹ thuật của Datadog tại [Outlier detection algorithms](https://www.datadoghq.com/blog/outlier-detection-algorithms-at-datadog/).

Hệ quả thực hành là không chỉ so một average của từng host rồi chọn host có average cao nhất. Hai chuỗi có cùng average vẫn có thể khác về lúc tăng/giảm; một chuỗi lệch thời gian có thể khác phần còn lại trong cả cửa sổ.

Ví dụ tự dựng:

```text
worker-a: 20, 20, 60, 60
worker-b: 20, 20, 60, 60
worker-c: 20, 20, 60, 60
worker-d: 60, 60, 20, 20

Average của mỗi chuỗi = 40
Hình dạng theo cùng thời điểm không giống nhau
```

Nếu workload phải chạy đồng bộ, khác biệt thời điểm có thể đáng chú ý. Nếu các worker được thiết kế chạy luân phiên, khác biệt đó có thể hợp lệ. Câu hỏi về đồng bộ phải được trả lời từ hệ thống, không từ tên thuật toán.

Tolerance lớn hơn cho phép khác biệt nhiều hơn trong cơ chế DBSCAN được tài liệu mô tả. Nó không phải một ngưỡng CPU cố định: giá trị tolerance 3 không có nghĩa CPU được phép khác đúng 3 điểm phần trăm hoặc gấp đúng ba lần peer.

Trước khi đổi tolerance, xem series ở cùng khoảng thời gian, số peer và thay đổi cohort. Không dùng nó để che sự khác nhau có hệ thống do trộn các loại worker.

## 7. MAD: hiểu độ lệch và phần trăm điểm bị đánh dấu

MAD là median absolute deviation, một đại lượng mô tả độ phân tán dựa trên median. Trực giác thống kê có thể được thấy qua bộ số tự dựng:

```text
Giá trị:                   40, 41, 42, 43, 85
Median:                    42
Độ lệch tuyệt đối:          2, 1, 0, 1, 43
MAD của bộ số minh họa:     1
```

Điểm 85 khác xa phần còn lại theo ví dụ này. Nhưng không lấy phép tính tay rồi tuyên bố Datadog sẽ alert tại đúng một khoảng cách cố định: thuật toán sản phẩm xét dữ liệu trong cửa sổ, hệ số chuẩn hóa và cấu hình liên quan.

Trong cách Datadog mô tả MAD, tolerance liên quan số độ lệch của một điểm so với median; sau đó tỷ lệ điểm outlying trong một series được dùng để đánh dấu cả series. Xem [Outlier detection algorithms](https://www.datadoghq.com/blog/outlier-detection-algorithms-at-datadog/).

Tham số `%` thuộc MAD/scaledMAD, không phải tỷ lệ host cần hỏng trong cohort; xem [Algorithms — Outliers](https://docs.datadoghq.com/dashboards/functions/algorithms/#outliers).

Ví dụ số học tự dựng: nếu 5 trong 20 điểm của một series đã được bước nhận diện điểm đánh dấu, tỷ lệ là 25%. Đây là tỷ lệ **điểm theo series trong cửa sổ đang xét**, không phải “25% số host đang gặp sự cố”. Cách xác định 5 điểm đó và kết quả monitor thực vẫn cần được kiểm chứng.

Tăng tolerance có thể làm ít điểm bị coi khác thường hơn; tăng % yêu cầu khác biệt xuất hiện trên phần lớn hơn của series trước khi cả series bị đánh dấu theo cơ chế tương ứng. Hai cách thay đổi không có ý nghĩa giống nhau và có thể làm khác thời gian phát hiện.

Nếu bình thường workload có nhiều đỉnh đơn lẻ, cần thử với lịch sử chứa cả đỉnh hợp lệ và tình trạng cần phát hiện. Không chỉnh % chỉ trên một sự cố đã biết rồi kết luận mức kéo dài mới phù hợp mọi ca.

## 8. Scaled variants giúp xét quy mô, không sửa một cohort sai

Một nhóm có magnitude lớn nhưng các giá trị rất sát nhau có thể vẫn có khác biệt thống kê đáng kể theo thuật toán thường. ScaledMAD/scaledDBSCAN đưa quy mô dữ liệu vào cách xác định độ khác biệt tương ứng; Datadog giải thích tại [Introducing new scaled algorithms](https://www.datadoghq.com/blog/scaling-outlier-algorithms/).

Ví dụ tự dựng, bộ nhớ đã dùng ở các host quanh 10000 MiB và chênh khoảng vài MiB. Người vận hành cần quyết định chênh nhỏ đó có đáng hành động không. Chỉ nhìn trục 0–magnitude lớn có thể khó thấy khác biệt; phóng to trục lại có thể làm nó trông rất lớn.

Scaled không phải một cách mặc định làm mọi cảnh báo “chính xác hơn”. Một chênh lệch nhỏ tương đối vẫn có thể có ý nghĩa trong một metric nhạy với mức gần giới hạn.

Ví dụ tỷ lệ cache hit tự dựng:

```text
Peer:        99,7% hit → 0,3% miss
Một member:  98,7% hit → 1,3% miss
```

Chênh hit chỉ 1 điểm phần trăm, nhưng miss theo các số này tăng hơn bốn lần. Cần hiểu mục đích metric trước khi quyết định rằng chênh nhỏ theo magnitude không quan trọng.

Về thiết kế, không xem scaled như bước tự chuẩn hóa CPU theo số vCPU hoặc request count theo tải phân bổ. Nếu host có capacity/workload khác nhau, chọn metric/cách chuẩn hóa hoặc cohort phù hợp từ trước. Thuật toán không thay phần định nghĩa “các thành viên có thể so được”.

Khi chuyển sang scaled, ghi những tình huống được giảm nhiễu và những tình huống có thể không còn nổi bật. Giữ cùng tập lịch sử để thấy trade-off thay vì chỉ nhìn một ảnh sau chỉnh.

## 9. Cấu hình outlier monitor theo một cohort cụ thể

Luồng UI tài liệu mô tả là **Monitors → New Monitor → Outlier**, chọn metric có grouping, window, algorithm và tham số phù hợp. API khuyến nghị bắt đầu từ JSON export của monitor đã được cấu hình; xem [Outlier Monitor](https://docs.datadoghq.com/monitors/types/outlier/).

Query lab tham khảo dựa trên dạng outlier query được [Create a monitor](https://docs.datadoghq.com/api/latest/monitors/create-a-monitor/) mô tả:

```text
avg(last_15m):outliers(avg:lab.worker.cpu_pct{env:lab,service:checkout,pool:api,region:lab-a} by {host}, 'dbscan', 3) > 0
```

Các lựa chọn trong ví dụ:

| Thành phần | Ý nghĩa cần kiểm tra |
|---|---|
| Filter cohort | Checkout API workers trong region lab-a |
| `by {host}` | Giữ từng host là thành viên so sánh |
| `last_15m` | Cửa sổ phân tích tham khảo của lab |
| `'dbscan'` | Thuật toán được chọn trong biểu thức |
| `3` | Tolerance lab, không phải phần trăm CPU |
| `> 0` ngoài hàm | Điều kiện của biểu thức outlier, không phải CPU lớn hơn 0 |

Đây là query minh họa chưa chạy/validate. Metric, tags và số peer phải có thật tại nơi thử. Không chép nó vào production với giả định tolerance 3 hay window 15 phút là tiêu chuẩn phù hợp mọi pool.

Đừng thay hàm outlier bằng một threshold CPU rồi giữ title “Outlier”. Cũng không chép % của MAD vào vị trí tolerance DBSCAN chỉ vì cả hai cùng là tham số số.

Nếu triển khai bằng mã, giữ query/options được export hoặc đối chiếu theo schema hiện hành, cùng context cohort và kết quả thử. Không tự thêm trường `algorithm` hoặc `peer_group` vào payload như thể mọi tên trong tài liệu thiết kế đều là API field được nhận.

## 10. Cửa sổ, aggregation và độ phủ series đều tác động kết quả

Window quá ngắn có thể nhạy với đỉnh nhất thời; window dài có thể làm phản ứng muộn hoặc trộn nhiều giai đoạn vai trò/tải. Chọn theo kiểu khác biệt cần phát hiện và thử lịch sử, không chỉ theo kích thước graph.

Một số câu hỏi cần giữ:

- Query dùng average, sum hay đại lượng nào cho từng member?
- Mỗi series đại diện một host, một partition hay một region?
- Cadence và timestamp có đủ tương thích để so trong cùng cửa sổ không?
- Metric đang dùng unit/type gì và có thay đổi cách thu không?
- Có rollup/interpolation làm hình dạng khác với mẫu nguồn không?
- Trong cửa sổ có bao nhiêu peer thực còn báo?

Nếu một member báo rất thưa, interpolation hoặc khoảng trống có thể làm cách nhìn khác các peer báo đều. Nếu điền thiếu thành 0, có thể tạo ra một “member thấp bất thường” do xử lý dữ liệu thay vì do workload.

Kiểm tra missing-data behavior theo loại monitor/cấu hình và đường thu. Nhìn một đường phẳng ở 0 không đủ để biết host ít CPU hay mất phép đo. Tham khảo các cơ chế liên quan tại [Configure Monitors](https://docs.datadoghq.com/monitors/configuration/).

Không xem điều kiện tối thiểu ba thành viên như được đáp ứng mãi vì có ba tên trong danh sách inventory. Tập query đang nhìn thấy trong cửa sổ có thể khác khi autoscale, deploy hoặc nguồn ngừng báo.

## 11. Banding: các dải ổn định là dấu hiệu phải xem lại nhóm so

Một metric có thể tạo nhiều dải tự nhiên: shard nhiều dữ liệu hơn, worker nhiều core hơn hoặc region nhận nhiều traffic hơn. Datadog hướng dẫn tách các band bằng tag và theo dõi từng tập phù hợp trong phần [Outlier Monitor — Troubleshooting](https://docs.datadoghq.com/monitors/types/outlier/#troubleshooting).

Ví dụ CPU tự dựng:

| Pool thực | Các giá trị thường thấy | Nếu trộn chung |
|---|---|---|
| API workers | 20–30% | Một dải thấp |
| Batch workers | 65–75% | Một dải cao ổn định |

Cả hai pool có thể khỏe theo công việc của mình. Kết quả chỉ phản ánh dải ít thành viên khác dải lớn chưa chắc tạo giá trị hành động.

Một cách xử lý có chủ đích:

1. Xác định thuộc tính giải thích dải: role, capacity, shard hoặc tải.
2. Kiểm tra thuộc tính/tag đó có ổn định và được query được không.
3. Chọn cohort riêng nếu mục tiêu là tìm member khác đồng nghiệp trong mỗi dải.
4. Nếu mục tiêu thực là lệch tải giữa các dải, dùng câu hỏi và metric phù hợp cho cấp đó.
5. Thử lại trên các giai đoạn deploy/scale để thấy cohort còn hợp lý không.

Không tách cohort tới mức mỗi tập chỉ còn một hoặc hai thành viên rồi kỳ vọng vẫn có cơ sở so outlier như trước. Có thể cần cách kiểm tra khác khi topology không đủ peer tương đồng.

## 12. Giới hạn khi cả nhóm cùng lỗi hoặc đa số đã đổi hành vi

Outlier là so sánh tương đối. Nếu mọi member cùng tăng latency hoặc CPU với hình dạng tương tự, chúng có thể tiếp tục giống nhau dù hệ thống có vấn đề nghiêm trọng.

Ví dụ tự dựng:

```text
Bình thường: tất cả member quanh 30% CPU
Một giai đoạn: tất cả member quanh 95% CPU

Câu hỏi outlier:
  Có member nào khác phần còn lại?

Câu hỏi mức tuyệt đối/tác động:
  Cả pool có đang ở mức cần hành động không?
```

Hai câu hỏi cần bằng chứng khác nhau. Dùng thêm cơ chế phù hợp cho mức tuyệt đối hoặc tác động ứng dụng nếu đó là nhu cầu; không làm outlier monitor gánh một câu hỏi nó không được thiết kế để trả lời.

Với DBSCAN dựa cluster lớn nhất theo mô tả sản phẩm, đa số không đồng nghĩa “khỏe”. Nếu một tập member cùng đổi hành vi và trở thành cluster lớn, các member còn lại có thể là phía khác biệt. Cần đối chiếu deploy, routing và triệu chứng để biết bên nào có vấn đề.

Thành viên bị đánh dấu cũng có thể thấp hơn peer: ít nhận traffic do routing lỗi, hoặc ngừng xử lý công việc. Đừng mặc định chỉ đường cao mới đáng điều tra.

Một outlier không phải bằng chứng nguyên nhân gốc. CPU khác có thể là hậu quả của nhiều request, retry, cache miss hoặc thay đổi capacity. Kết nối metrics với logs/APM ở phạm vi được phép để kiểm tra giả thuyết.

## 13. Tinh chỉnh bằng lịch sử có nhãn thay vì một ảnh graph

Chuẩn bị lịch sử có nhiều dạng liên quan mục tiêu: nền bình thường, một member lệch thật, deploy/khởi động, banding hợp lệ, thiếu dữ liệu và cả nhóm cùng thay đổi. Với mỗi đoạn, ghi cohort thực còn bao nhiêu member và thuộc tính có thể giải thích khác biệt.

Dùng preview của outlier monitor để nhìn lại các cửa sổ và candidate tham số. Tài liệu hướng dẫn cách lùi thời gian trong preview để tinh chỉnh tại [Outlier Monitor — Set alert conditions](https://docs.datadoghq.com/monitors/types/outlier/#set-alert-conditions).

Một quy trình do nhóm có thể áp dụng:

1. Giữ query/filter/group và metric contract làm baseline.
2. Chọn algorithm và window ban đầu có lý do.
3. Đọc các member bị đánh dấu và các member không bị đánh dấu trên cùng tập lịch sử.
4. So với bằng chứng ngoài monitor về khác biệt cần hành động.
5. Chỉ thay một nhóm tham số có mục đích để dễ giải thích kết quả.
6. Ghi phát hiện đúng, báo thừa, bỏ sót và độ trễ theo tình huống.
7. Thử một đoạn lịch sử khác hoặc dữ liệu mới sau khi chọn candidate.

Một ảnh không có outlier sau khi tăng tolerance chỉ chứng minh candidate không đánh dấu trong ảnh/đoạn đó. Nó không tự chứng minh đã giảm báo thừa mà vẫn giữ được phát hiện quan trọng.

Tương tự, một member bị đánh dấu không tự là “true positive”. Nhãn tình huống cần dựa vào vai trò, tải, triệu chứng và hành động có ý nghĩa với nhóm vận hành.

Nếu preview và lịch sử runtime khác nhau, ghi cấu hình đang xét, dữ liệu backfill và tập member ở từng thời điểm. Không suy một candidate mới đã từng gửi thông báo trong quá khứ chỉ vì preview hiện đánh dấu một series.

## 14. Capacity, tải và denominator cần được đưa vào ý nghĩa phép so

Hai host cùng role có thể vẫn khác capacity hoặc tải. Chọn metric phù hợp với câu hỏi thay vì kỳ vọng thuật toán tự hiểu mọi thuộc tính hạ tầng.

| Đại lượng | Có thể gây hiểu nhầm khi | Câu hỏi cần thêm |
|---|---|---|
| CPU percent | Cách tính theo core/capacity khác nhau | Unit/type và capacity có tương đương không? |
| Request count | Routing cố ý phân tải không đều | Số request cao/thấp có đúng vai trò không? |
| Error count | Member nhận lượng request rất khác nhau | Tỷ lệ và tác động tương ứng thế nào? |
| Error ratio | Denominator rất nhỏ hoặc thiếu | Có đủ quan sát để diễn giải khác biệt không? |
| Queue depth | Shard có dung lượng/lịch xử lý khác | Có nên so trong cùng shard class không? |
| Latency summary | Tập request hoặc aggregation khác nhau | Đang so cùng operation và cùng cách tổng hợp không? |

Ví dụ tự dựng: 1 lỗi trên 10 request là 10%, còn 10 lỗi trên 10000 request là 0,1%. Một tỷ lệ cao ở traffic nhỏ có thể rất khác về tác động và độ ổn định so với member nhiều request. Không bỏ denominator khỏi điều tra chỉ vì đã có một con số percent.

Nếu chuẩn hóa, ghi phép tính và đơn vị kết quả. Đừng cộng thêm một hằng số vào denominator hoặc đổi count thành rate chỉ để giảm outlier mà không xem ý nghĩa mới.

Cũng không loại member vừa có vấn đề khỏi cohort chỉ để phần còn lại trông đồng đều. Nếu loại vì vai trò/capacity thực khác, ghi thuộc tính và chính sách; nếu loại sau khi thấy kết quả để làm thống kê đẹp, baseline mất giá trị kiểm chứng.

## 15. Đọc kết quả và viết runbook giữ nguyên ngữ cảnh nhóm so

Khi một group bị đánh dấu, người nhận cần biết nó được so với ai, trên đại lượng nào và trong cửa sổ nào. “Host bất thường” quá rộng để bắt đầu điều tra hiệu quả.

Mẫu nội dung lab không có người nhận hoặc lệnh gửi:

```text
Phát hiện khác biệt giữa các peer trong checkout API pool ở lab-a.

Member bị đánh dấu:
  Ghi group/host theo context monitor thực có.

Cohort:
  env:lab, service:checkout, pool:api, region:lab-a

Metric/cửa sổ:
  CPU percent theo contract lab, cấu hình outlier đã ghi nhận.

Bước đầu:
  So request rate, role/capacity/version và dữ liệu thiếu của member với peer.
  Kiểm tra tác động ứng dụng trước khi kết luận nguyên nhân.
```

Đối với runbook thực, dùng tag variables đúng group có trong query và kiểm chứng nội dung theo loại monitor. Không dán raw logs hoặc dữ liệu riêng vào thông báo chỉ để thêm context nếu người nhận không cần hoặc không có quyền phù hợp.

Tài liệu [Notifications](https://docs.datadoghq.com/monitors/notify/) hỗ trợ Test Notifications cho Outlier; Run Test gửi tới người/dịch vụ đã cấu hình. Đó là đường kiểm chứng thông báo riêng, không chứng minh thuật toán đã phát hiện đúng dữ liệu nguồn. Bài không gửi test notification.

Về giao diện trạng thái, tài liệu hiện hành liệt kê Outlier trong nhóm chưa hỗ trợ bởi provisional status page. Xem [Status Graphs — Restrictions](https://docs.datadoghq.com/monitors/status/graphs/#restrictions-of-source-data-graph). Dùng trải nghiệm thực hỗ trợ loại monitor và preview tương ứng; không mặc định mọi graph ở một bài metric monitor đều có sẵn ở đây.

Một lần outlier hết được đánh dấu cần được đọc theo cấu hình và cohort hiện tại. Nó có thể là member đã giống peer hơn hoặc peer đã cùng thay đổi; đối chiếu tín hiệu ứng dụng nếu mục tiêu là xác nhận hồi phục dịch vụ.

## 16. Ma trận tình huống nên kiểm chứng trước khi dùng vận hành

| Tình huống lab | Điều cần xác minh, không phải kết quả thuật toán được hứa trước |
|---|---|
| Một member cao kéo dài so với peer | Member có được đánh dấu phù hợp mục tiêu và thời gian không? |
| Một member thấp khác peer | Có nhìn thấy lệch giảm như routing/worker không nhận việc không? |
| Đỉnh ngắn của một member | Window/tolerance/% có phù hợp loại nhiễu được chấp nhận không? |
| Các member cùng tăng | Giới hạn tương đối có được hiểu và có tín hiệu tác động bổ sung không? |
| Nhiều band vốn hợp lệ | Query đã tách theo thuộc tính đúng chưa? |
| Lệch pha nhưng average giống nhau | Timing có phải yêu cầu của workload không? |
| Một member thiếu điểm/được điền 0 | Marker xuất phát từ workload hay xử lý dữ liệu? |
| Thêm/bớt peer do autoscale | Cohort và số member thực thay đổi ra sao? |
| Đa số đổi version/hành vi | Cluster lớn nhất có còn là baseline cần so không? |
| Chênh nhỏ trên magnitude lớn | Scaled và thường có khác biệt nào đáng hành động? |

Với mỗi ca, ghi query, window, số peer, algorithm, tolerance, % nếu có và nhãn tình huống. Không chỉ lưu ảnh các đường màu vì người xem sau sẽ thiếu context để diễn giải.

Bản ghi thực hành:

```text
Candidate version:
Cohort filter / group key:
Metric contract và source:
Khoảng lịch sử, múi giờ:
Số member thực được nhìn thấy:
Algorithm / tolerance / % nếu áp dụng:

Tình huống và bằng chứng độc lập:
Member bị đánh dấu / không bị đánh dấu:
Thời điểm bắt đầu khác biệt và lúc phát hiện:
Trạng thái khi member hoặc peer thay đổi:
Missing data, deploy hoặc can thiệp liên quan:
Kết quả mong muốn / quan sát thực:
Phần chưa kiểm chứng:
```

Các trường trên hỗ trợ việc kiểm thử monitor mà người học thực hiện trong lab. Chúng không ghi nhận một vòng Content QA chuyên môn của bài học đã được chạy.

## 17. Tình huống điều tra: một worker có CPU khác nhóm

Giả sử một outlier candidate đánh dấu worker-e trong cohort API lab. Các dữ liệu sau là tình huống tự dựng để luyện cách suy luận.

**Bước 1 — Xác nhận tập peer.** Kiểm tra query còn giữ filter pool/region và số host có dữ liệu đáp ứng điều kiện. Xem worker-e có cùng capacity/role và đang cùng version công việc cần so không.

**Bước 2 — Xác nhận dữ liệu.** So cadence và timestamp, xem có interval thiếu hay phép điền không. Nếu worker-e chỉ có một vài điểm trong cả window, ghi giới hạn thay vì kết luận nó đã tải cao liên tục.

**Bước 3 — So workload.** Nếu request rate của worker-e cũng cao hơn, kiểm tra phân tải. Nếu traffic tương đương nhưng CPU cao, xem logs/APM/profiling hoặc tín hiệu được cấp phép để hình thành giả thuyết tiếp.

**Bước 4 — Xem tác động.** Độ trễ, lỗi hoặc backlog có thay đổi không? Một khác biệt tài nguyên không tự xác định tác động người dùng hoặc mức ưu tiên xử lý.

**Bước 5 — Kiểm tra baseline.** Các peer còn lại có cùng đang gặp tình trạng khác không? Có một đợt deploy làm phần lớn host đổi hành vi và worker-e là member chưa đổi không?

**Bước 6 — Ghi kết luận đúng mức.** Có thể kết luận “worker-e khác cohort trên CPU trong cửa sổ này, cần điều tra phân tải” trước khi có bằng chứng nói “worker-e hỏng”. Ghi điều thấy và giả thuyết riêng.

Nếu khác biệt là hợp lệ lâu dài do worker-e đổi vai trò, cập nhật mô hình cohort theo thuộc tính ổn định. Nếu khác biệt là vấn đề, giữ tín hiệu và sửa hệ thống theo quy trình được giao thay vì tăng tolerance chỉ để tắt cảnh báo.

## 18. Bài thực hành chọn cohort và thuật toán

**Bước 1 — Viết câu hỏi.** Chọn host, AZ, partition hoặc đối tượng phù hợp làm member. Ghi kiểu khác biệt nào cần nhóm hành động và kiểu nào là hợp lệ.

**Bước 2 — Xác nhận dữ liệu đầu vào.** Chọn metric có unit/type rõ, tags cần thiết và ít nhất ba member thực tương đồng theo điều kiện sản phẩm. Nếu không có đủ peer, ghi giới hạn và xem cách giám sát phù hợp khác.

**Bước 3 — Graph các series trước thuật toán.** Nhìn banding, lệch pha, thiếu dữ liệu, deploy và sự khác nhau về tải/capacity. Chọn hoặc sửa cohort có lý do.

**Bước 4 — Chuẩn bị candidate.** Dùng UI/định nghĩa được hỗ trợ cho algorithm/window/parameters. Query ở mục 9 chỉ là mẫu tham khảo; chưa có monitor thật được tạo khi soạn bài.

**Bước 5 — Đọc preview/lịch sử được phép.** Chọn cả đoạn bình thường và tình huống cần phát hiện. Giữ nhãn độc lập và ghi member count thực để biết baseline đã đổi hay chưa.

**Bước 6 — So candidate có kiểm soát.** Thử thay tolerance hoặc window, hoặc so họ thuật toán theo câu hỏi cụ thể. Với MAD, hiểu % là tỷ lệ điểm của series; với scaled, đọc phần khác biệt tương đối có thể bị giảm nhấn mạnh.

**Bước 7 — Kiểm chứng thông báo nếu được giao.** Tách message/routing/delivery khỏi thử thuật toán. Không bấm Run Test tới người hoặc kênh thật ngoài phạm vi lab.

**Bước 8 — Ghi phần đã làm và phần còn thiếu.** Có thể hoàn tất thiết kế và bảng kỳ vọng mà chưa triển khai. Không ghi “đã phát hiện đúng outlier” nếu chỉ mới tính median/MAD bằng tay hoặc có một query chưa chạy.

Một kết quả đủ cụ thể có dạng: “Đã xác định cohort API cùng region và graph lịch sử được phép; phát hiện band riêng do role batch nên loại khỏi câu hỏi peer API. Candidate DBSCAN chưa triển khai; cần so window khác trên một đoạn deploy và kiểm tra trường hợp thiếu dữ liệu.”

Bài thực hành hướng dẫn cách tiến tới một monitor có thể giải thích được, không yêu cầu tạo lỗi production hoặc thêm telemetry chỉ để có dữ liệu demo.

## 19. Mẫu bàn giao outlier monitor

```text
Mục tiêu khác biệt cần phát hiện:
Người sở hữu và hành động tiếp:

Metric/source, type và unit:
Cohort filter:
Member/group key:
Lý do các member tương đồng:
Số member kỳ vọng và số thực có dữ liệu:
Capacity, tải và chuẩn hóa nếu có:
Cadence, timestamp, rollup/interpolation:

Algorithm:
Window:
Tolerance và lý do chọn:
% nếu dùng MAD/scaledMAD:
Baseline/candidate version và query đã đối chiếu:

Các ca lịch sử và nhãn độc lập:
Member phát hiện đúng / báo thừa / ca bỏ sót:
Độ trễ và tác động khi đổi peer:
Giới hạn banding / common-mode failure / missing data:
Cơ chế khác theo dõi mức tuyệt đối hoặc tác động:

Message/runbook theo cohort:
Routing/delivery đã kiểm chứng hay chưa:
Trạng thái triển khai:
Giới hạn còn lại / cách khôi phục cấu hình:
```

Outlier monitor hữu ích khi sự khác biệt giữa các thành viên có ý nghĩa vận hành và nhóm so được thiết kế đúng. Giữ metric contract, cohort và tham số cùng một mục đích; kiểm chứng bằng lịch sử có context và xem phần còn lại của hệ thống trước khi chẩn đoán member bị đánh dấu. Kết quả đáng tin là một khác biệt có thể giải thích và dẫn tới hành động phù hợp.
