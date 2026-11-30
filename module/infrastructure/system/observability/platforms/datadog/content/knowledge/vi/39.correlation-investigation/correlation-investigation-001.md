# Chuẩn hóa thời gian và phạm vi trước khi so sánh tín hiệu

Một biểu đồ error rate tăng lúc 09:05, vài log timeout lúc 02:05 và một trace chậm ở region khác có thể khiến nhóm kể sai câu chuyện về sự cố. Hai mốc đầu có thể là cùng thời điểm ở hai múi giờ; trace còn lại có thể thuộc một tập request không liên quan. Trước khi tìm tương quan, cần biết các nguồn đang nói về khi nào, đối tượng nào và theo cách đo nào.

Bài học thuộc chương **Liên kết và điều tra**, hướng dẫn chuẩn hóa ngữ cảnh khi dùng Datadog để so sánh metrics, logs, APM traces và dấu mốc thay đổi. Các service, dữ liệu và thời điểm minh họa đều tự dựng cho lab. Bài không đổi múi giờ tài khoản, sửa đồng hồ, chỉnh log pipeline hoặc thay cấu hình thu thập thật.

## 1. So sánh bắt đầu từ một hợp đồng ngữ cảnh

Một hồ sơ nhỏ giúp người điều tra giữ cùng câu hỏi khi chuyển giữa nhiều view:

```text
Câu hỏi:
Timeout checkout tăng trong phạm vi nào và liên hệ với tín hiệu nào?

Khoảng thời gian tuyệt đối:
2026-11-29T09:00:00+07:00 tới 2026-11-29T09:15:00+07:00

Tương đương UTC:
2026-11-29T02:00:00Z tới 2026-11-29T02:15:00Z

Phạm vi:
service checkout-lab, env prod, region lab-a
Version / endpoint / nhóm request: ghi rõ nếu cần

Đơn vị quan sát:
Request, log event, span, host sample hay giao dịch?

Cách tổng hợp:
Count/rate/average/percentile, bucket và group-by.

Giới hạn:
Sampling, ingestion trễ, dữ liệu thiếu, retention và quyền xem.
```

Đây là contract tự dựng cho bài học, không phải schema API hoặc một field native duy nhất của Datadog.

Ba nguồn không nhất thiết có số đếm giống nhau. Mục tiêu đầu là hiểu chúng có thể so sánh ở điểm nào và khác nhau ở đâu.

```mermaid
flowchart LR
    A["Câu hỏi điều tra"] --> B["Thời gian và timestamp"]
    B --> C["Phạm vi đối tượng"]
    C --> D["Đơn vị và aggregation"]
    D --> E["Coverage và dữ liệu thiếu"]
    E --> F["So sánh có giới hạn rõ"]
```

Nếu một lớp chưa rõ, giữ nó là giới hạn cần kiểm tra. Đừng lấp bằng giả định chỉ để các đường biểu đồ trông khớp nhau.

## 2. Phân biệt event time, ingestion time và display time

| Khái niệm | Ý nghĩa | Ví dụ lab |
|---|---|---|
| Event time | Mốc sự kiện xảy ra theo nguồn | Ứng dụng ghi timeout lúc 09:04:20 +07:00 |
| Ingestion time | Mốc hệ thống thu nhận dữ liệu | Log tới nơi nhận muộn hơn |
| Official timestamp | Mốc được nguồn truy vấn dùng để đặt event lên trục thời gian | Có thể được chọn từ thuộc tính timestamp đã parse |
| Display time | Cách giao diện biểu diễn một instant theo timezone | 09:04:20 +07:00 hoặc 02:04:20Z |

Một log sinh lúc 09:04 nhưng gửi lúc 09:07 có thể xuất hiện ở vị trí khác tùy timestamp thực sự được dùng. Việc nhìn thấy nó lúc 09:07 không chứng minh lỗi bắt đầu lúc 09:07.

Datadog có Log Date Remapper để chọn thuộc tính làm official timestamp. Nếu không có timestamp nguồn phù hợp hoặc cấu hình tương ứng, thời điểm nhận có thể được dùng. [Tài liệu Log Date Remapper](https://docs.datadoghq.com/logs/log_configuration/processors/log_date_remapper/)

Cần kiểm tra official timestamp ở event cụ thể cùng timestamp thô trong message/attributes. Một field tên `event_time` xuất hiện không tự chứng minh nó đang điều khiển time picker.

Sự khác biệt event–ingestion có thể phản ánh buffer, kết nối, xử lý hoặc đồng hồ nguồn. Không gọi hiệu hai timestamp là “độ trễ truyền chính xác” nếu hai đồng hồ chưa được xác minh.

## 3. Chuẩn hóa cách viết thời điểm, không đổi instant

Một cách viết có ngày, giờ và offset giúp trao đổi rõ ràng. RFC 3339 mô tả timestamp có quan hệ với UTC, trong đó `Z` biểu đạt UTC. [RFC 3339: Date and Time on the Internet](https://www.rfc-editor.org/rfc/rfc3339)

Ví dụ cùng một instant:

```text
2026-11-29T09:05:00+07:00
2026-11-29T02:05:00Z
```

Không cộng thêm 7 giờ vào một timestamp đã chứa `+07:00` để “sửa sang giờ Việt Nam”. Chuyển biểu diễn giữ nguyên instant; diễn giải nhầm chuỗi không offset là một vấn đề khác.

Chuỗi `2026-11-29 09:05:00` chưa cho biết timezone. Cần nguồn hoặc hợp đồng ghi log để xác định, không tự mặc định nó là UTC hay giờ người đang xem.

Phân biệt timezone định danh với offset:

- `+07:00` là offset cụ thể tại timestamp được ghi.
- Một timezone theo khu vực có quy tắc lịch sử và có thể có daylight saving.
- “Hôm qua” hoặc “đầu ngày” phụ thuộc timezone và lịch, không chỉ số giờ tuyệt đối.

Khi so sánh ngày làm việc giữa nhiều vùng, ghi cả instant UTC và quy tắc lịch phù hợp. Không giả định một ngày lịch ở mọi nơi luôn tương đương cùng tập giờ UTC.

## 4. Kiểm tra time picker và khoảng thời gian thực sự của từng widget

Datadog phân biệt khoảng sliding, growing và fixed. Sliding thay đổi hai đầu theo thời gian; fixed giữ cả hai đầu. Time frame được chọn theo timezone trình duyệt trong ngữ cảnh dashboard, còn truy vấn chạy theo UTC. [Tài liệu Custom Time Frames](https://docs.datadoghq.com/dashboards/guide/custom_time_frames/)

Hai người cùng nói “past 15 minutes” nhưng mở view cách nhau 10 phút đang xem hai khoảng khác. Khi điều tra một sự kiện đã xảy ra, dùng khoảng tuyệt đối và ghi cả ngày cùng timezone.

Ví dụ hồ sơ:

```text
Không đủ để bàn giao:
Past 15 minutes lúc xem dashboard.

Đủ rõ hơn:
2026-11-29 02:00:00Z–02:15:00Z.
View được đọc lúc 02:20:00Z.
Bộ lọc và bucket được ghi kèm.
```

Global time của dashboard chỉ đồng bộ các widget dùng tùy chọn Global Time. Widget có local timeframe có thể hiển thị một khoảng khác theo cấu hình. [Tài liệu Global time selector](https://docs.datadoghq.com/dashboards/widgets/configuration/#global-time-selector)

Vì vậy, trước khi so hai widget, mở thông tin query/time setting. Cùng nằm trên một dashboard không đủ chứng minh cùng khoảng.

Nếu dùng timeshift hoặc một biểu đồ “so với tuần trước”, ghi rõ đường nào đã được dịch và mốc lịch nào dùng làm baseline. Không trình bày một đường đã dịch thời gian như sự kiện đang xảy ra đồng thời.

## 5. Chọn biên cửa sổ và lưu ý dữ liệu ở ranh giới

Bài lab dùng quy ước nội bộ:

```text
[t0, t1): tính sự kiện từ t0, không tính sự kiện đúng t1.
```

Đây là quy ước của phép tính minh họa, không khẳng định mọi UI/API Datadog dùng cùng cách bao gồm biên. Khi truy vấn thật, đối chiếu cách công cụ xử lý timestamp và bucket ở ranh giới.

Nếu ghép hai cửa sổ 09:00–09:05 và 09:05–09:10, một sự kiện đúng 09:05 không nên bị cộng hai lần trong phép tổng tự thiết kế. Nếu hai cửa sổ đều bao gồm biên, cần xử lý chồng lặp.

Với span hoặc giao dịch kéo dài qua ranh giới, hỏi điều kiện nào đưa nó vào tập: start time, end time hay một metric tổng hợp trong khoảng? Một trace bắt đầu trước cửa sổ nhưng lỗi kết thúc trong cửa sổ có thể không khớp cách đếm của log kết thúc request.

Chọn một khoảng bối cảnh rộng để tìm diễn biến, rồi một khoảng phân tích rõ để tính tỷ lệ. Giữ hai mục đích riêng:

| Khoảng | Mục đích |
|---|---|
| Bối cảnh trước/sau | Xem nền, thay đổi và tác động trễ |
| Phân tích cố định | Tính số liệu có mẫu số và phạm vi rõ |
| Cửa sổ kiểm tra gần hiện tại | Xem phản hồi mới, cần chú ý dữ liệu chưa đủ |

Không liên tục thay biên để có tương quan đẹp hơn mà không ghi lại. Mọi thay đổi khoảng cần gắn với câu hỏi và bằng chứng mới.

## 6. Timezone đúng chưa chứng minh đồng hồ nguồn đúng

Hai host cùng dùng UTC vẫn có thể lệch clock. Một host đặt đúng timezone nhưng nhanh 60 giây có thể làm thứ tự log trông sai so với nguồn khác.

Cần phân biệt:

| Vấn đề | Hướng kiểm tra |
|---|---|
| Hiển thị khác timezone | Preferences, browser và offset của timestamp |
| Parse chuỗi thời gian sai | Format, timezone nguồn, đơn vị và official date |
| Clock nguồn lệch | Đồng bộ thời gian, offset và sức khỏe nguồn |
| Dữ liệu tới muộn | Buffer/queue/network và pipeline thu thập |
| Bucket lớn | Độ phân giải và cách gán điểm lên graph |

Datadog NTP integration báo offset giữa clock tham chiếu và clock local, có metric `ntp.offset`. Integration đo/chỉ báo; không tự thay cho cơ chế đồng bộ clock của hệ điều hành. [Tài liệu NTP integration](https://docs.datadoghq.com/integrations/ntp/)

Nếu bằng chứng cho biết host nhanh 60 giây trong khoảng cụ thể, có thể chú thích điều đó trong timeline phân tích. Không sửa timestamp gốc hoặc trừ đều 60 giây cho toàn bộ lịch sử khi chưa biết offset ổn định tới đâu.

Một log A sớm hơn B 20 mili giây không chứng minh A gây B nếu độ chính xác hoặc sai số clock lớn hơn chênh lệch. Dùng trace relationship, ID và cơ chế ứng dụng để hỗ trợ thứ tự khi thích hợp; vẫn giữ giới hạn.

## 7. Parse timestamp và chọn official date là hai bước khác nhau

Một parser có thể tạo ra thuộc tính thời gian nhưng chưa đổi official timestamp. Tài liệu Datadog lưu ý date matcher của Grok parse giá trị, còn Log Date Remapper dùng để đặt official date phù hợp. [Tài liệu parsing dates](https://docs.datadoghq.com/logs/log_configuration/parsing/#parsing-dates)

Ví dụ log lab:

```json
{
  "event_time": "2026-11-29T09:04:20+07:00",
  "service": "checkout-lab",
  "message": "Lab: request timed out"
}
```

Chỉ nhìn `event_time` trong JSON chưa đủ. Kiểm tra timestamp ở phần hiển thị official của log và phạm vi time picker.

Nếu message chỉ ghi `09:04:20`, cần thêm ngày và timezone từ nguồn đáng tin cậy trước khi chuẩn hóa. Một quy tắc suy năm/ngày không phù hợp có thể gán log qua ngày khác.

Sửa pipeline xử lý chỉ ảnh hưởng logs mới theo tài liệu, không tự viết lại mọi log cũ đã ingest. Do đó, sau thay đổi cần ghi mốc hiệu lực để hiểu hai giai đoạn dữ liệu. [Tài liệu Logs Not Showing the Expected Timestamp](https://docs.datadoghq.com/logs/guide/logs-not-showing-expected-timestamp/)

Trong bài đọc, chỉ kiểm tra mẫu và ghi kế hoạch. Việc sửa parser, preprocessing hoặc date remapper thật cần quyền và xác minh trên log đại diện, giữ nguyên dữ liệu cần truy vết.
## 8. Chuẩn hóa bucket và độ phân giải trước khi đọc thứ tự

Một điểm trên timeseries thường là kết quả tổng hợp trong một khoảng, không phải sự kiện xảy ra đúng tại vị trí con trỏ.

Datadog metric queries có time aggregation; rollup chọn aggregator và khoảng tổng hợp theo điều kiện hỗ trợ. Cửa sổ xem rộng có thể dẫn tới rollup thô hơn để giới hạn số điểm. [Tài liệu Rollup](https://docs.datadoghq.com/dashboards/functions/rollup/)

Ví dụ lab:

| Nguồn | Độ phân giải đang xem | Điều được biết |
|---|---|---|
| Metric timeout | Tổng mỗi 60 giây | Có bao nhiêu trong bucket |
| Log event | Timestamp tới mili giây theo nguồn | Mốc official của event cụ thể |
| CPU graph | Average mỗi 5 phút | Mức trung bình trong khoảng dài hơn |
| Deployment marker | Một mốc do nguồn gửi | Ý nghĩa mốc phụ thuộc nguồn deploy |

Không kết luận CPU tăng trước timeout 30 giây từ hai graph mà một graph đang dùng bucket 5 phút. Cần về độ phân giải phù hợp hoặc ghi rằng chưa xác định được thứ tự ở mức đó.

Với cùng dữ liệu, `avg`, `max` và `sum` nói điều khác:

- Average có thể làm phẳng một spike ngắn.
- Max giữ đỉnh quan sát trong bucket nhưng không nói nó kéo dài bao lâu.
- Sum chỉ có ý nghĩa cộng theo đại lượng và cách báo dữ liệu phù hợp.

Ví dụ một gauge tự dựng về queue depth không nên bị cộng theo thời gian rồi gọi đó là “số request đã chờ”. Cần mô hình đo riêng cho tổng request hoặc thời gian chờ.

Distribution metric có cách tổng hợp riêng, không dùng rollup aggregator như mọi metric thông thường. Đừng áp một chuỗi hàm sao chép từ gauge lên latency distribution mà chưa xem semantics. [Tài liệu rollup và distribution](https://docs.datadoghq.com/dashboards/functions/rollup/)

Timeseries có thể đánh dấu bucket cuối chưa đầy là partial data. Khi so các điểm gần hiện tại, kiểm tra trạng thái này trước khi gọi một sự giảm là phục hồi. [Tài liệu Timeseries Widget](https://docs.datadoghq.com/dashboards/widgets/timeseries/)

## 9. Đọc đơn vị và kiểu metric thay vì chỉ nhìn hình dạng

Hai đường cùng có giá trị 100 chưa chắc so được: một đường là request/giây, một đường là request/phút hoặc byte.

| Đại lượng | Đơn vị cần ghi | Nhầm lẫn dễ gặp |
|---|---|---|
| Timestamp epoch | Giây/mili giây hoặc đơn vị schema yêu cầu | Nhầm hệ số 1.000 làm mốc sai |
| Duration | Giây, ms, µs hoặc ns | Đọc 0,2 giây thành 0,2 ms |
| Request rate | Request/giây | So trực tiếp với count của bucket |
| Count | Số trong khoảng được định nghĩa | Cộng các counter tích lũy như delta |
| CPU | Fraction, percent hoặc thời gian CPU theo metric | Mặc định mọi nguồn cùng cách chuẩn hóa |
| Memory | Byte, MB/GiB theo cấu hình | Nhầm đơn vị hoặc chia cho số container sai |

Kiểu metric ảnh hưởng cách hiển thị và biến đổi. Datadog có COUNT, RATE, GAUGE, DISTRIBUTION cùng các quy tắc tương ứng; đọc metadata của metric trước khi dùng modifier. [Tài liệu Metrics Types](https://docs.datadoghq.com/metrics/types/)

Với metric count/rate phù hợp, `.as_count()` biểu đạt số theo rollup interval còn `.as_rate()` biểu đạt tốc độ theo giây. Không dùng hai cách biểu đạt thay nhau mà bỏ đơn vị. [Tài liệu Metric Type Modifiers](https://docs.datadoghq.com/metrics/custom_metrics/type_modifiers/)

Nếu 120 request xảy ra đều trong một phút, count trong phút là 120, tốc độ trung bình là 2 request/giây. Không báo 120 request/giây từ cùng dữ liệu đó.

Một widget có thể override đơn vị hiển thị; điều đó không thay việc dữ liệu nguồn cần được gán đơn vị đúng. Kiểm tra metadata và query, không chỉ tiêu đề tự viết. [Tài liệu Unit override](https://docs.datadoghq.com/dashboards/widgets/configuration/#unit-override)

## 10. Định nghĩa phạm vi đối tượng cùng với thời gian

Một scope tự dựng:

```text
Service: checkout-lab
Environment: prod
Region: lab-a
Version: release-lab-b hoặc tập version được nêu
Endpoint / resource: tạo đơn
Đối tượng: request thuộc đường đi cần điều tra
Loại dữ liệu: metric / log / span / event
Loại trừ có chủ ý: health check hoặc traffic synthetic nếu phù hợp câu hỏi
```

Không tự loại traffic chỉ vì nó làm biểu đồ xấu. Mọi loại trừ cần lý do và được áp dụng đúng với câu hỏi.

Các lỗi scope thường gặp:

| So sánh | Vì sao chưa tương đương |
|---|---|
| Logs prod với metrics mọi environment | Có dữ liệu staging/dev trong mẫu số |
| Error một region với request toàn cầu | Tỷ lệ không phản ánh tập chịu tác động |
| CPU một host với latency toàn service | Cần biết host có phục vụ tập request liên quan không |
| Trace version B với log mọi version | Có thể ghép lỗi từ bản cũ |
| Endpoint checkout với latency mọi endpoint | Cơ cấu request khác nhau |
| Browser errors với backend request errors | Đơn vị và vị trí lỗi khác nhau |
| Team tag với service identity | Ownership chưa phải cùng workload |

Unified Service Tagging dùng `env`, `service`, `version` để hỗ trợ nối telemetry. Nhưng tag phải được báo đúng và có ý nghĩa nhất quán ở từng nguồn. [Tài liệu Unified Service Tagging](https://docs.datadoghq.com/getting_started/tagging/unified_service_tagging/)

Một service có thể có nhiều instance và version cùng chạy. Một host có thể chạy nhiều service. Chọn đơn vị theo câu hỏi, không thay đổi qua lại giữa host và service mà không giải thích.

Không gắn version của checkout cho mọi dependency trong trace. Nếu điều tra một request xuyên service, giữ ngữ cảnh của từng span và quan hệ giữa chúng.

## 11. Chuyển scope chung thành query riêng cho từng nguồn

Scope chung là ý định; query thực tế phải đúng schema nguồn. Tên attribute, tag và resource không phải lúc nào cũng giống nhau.

Ví dụ giả định lab có tag `service`, `env`, `region` trên cả ba nguồn:

```text
Logs / APM scope minh họa:
service:checkout-lab env:prod region:lab-a
```

Nếu region của log nằm ở một custom attribute khác, cần dùng field đó. Không copy nguyên query sang một nguồn không có tag region rồi coi tập không có kết quả là không ảnh hưởng.

Metric tự dựng `lab.checkout.requests` giả định đã được thiết kế đúng là count/rate tương ứng và có các tag trên:

```text
sum:lab.checkout.requests{service:checkout-lab,env:prod,region:lab-a}.as_count()
```

Đây là tên metric và query giảng dạy, không có sẵn trong mọi Datadog organization. Cách tổng hợp endpoint/version cần được bổ sung khi metric thực sự có chiều đó.

Bảng ánh xạ lab:

| Ý nghĩa | Nguồn metrics | Nguồn logs | Nguồn spans |
|---|---|---|---|
| Service | Tag đã xác minh | Reserved service hoặc nguồn đã remap | Service của span |
| Environment | Tag đã xác minh | Tag/attribute thực tế | Env thực tế |
| Region | Chỉ dùng nếu metric có tag | Tag/attribute thực tế | Tag của span nếu có |
| Version | Có trên series được thiết kế | Có nếu log được enrichment đúng | Version của service phát span |
| Endpoint | Tag/resource được hỗ trợ | Route theo schema log | Resource/route thực tế |

Bảng mô tả kiểm tra, không áp đặt một đường dẫn attribute duy nhất.

Template variable của dashboard chỉ tác động các widget/query được áp dụng. Chọn `env=prod` ở đầu dashboard không đủ chứng minh mọi widget đã dùng filter đó. [Tài liệu Template Variables](https://docs.datadoghq.com/dashboards/template_variables/)

Đọc lại query đã được render và kiểm tra một event/series đã biết. Nếu bắt buộc thêm một filter mà dữ liệu không có chiều đó, ghi rằng nguồn không biểu đạt được cùng scope thay vì bỏ filter âm thầm.

## 12. Request, log event, span và giao dịch là các đơn vị khác nhau

Một request có thể tạo nhiều log và nhiều span. Một thao tác người dùng có thể tạo nhiều request do retry. Một request timeout cũng có thể vẫn để lại công việc backend đã hoàn tất.

Ví dụ tự dựng:

```text
1 thao tác tạo đơn
  -> 2 HTTP requests do client retry
  -> nhiều spans qua checkout, payment và database
  -> 6 log events trong các thành phần
```

Không cộng 6 log thành 6 người dùng lỗi. Không cộng spans của checkout, payment và database để gọi đó là tổng request vào hệ thống.

Trước khi đối chiếu count, viết rõ:

- Một record đại diện cho điều gì?
- Có thể có nhiều record cho cùng đơn vị nghiệp vụ không?
- Có retry, fan-out hoặc background work không?
- Có ID nào cho phép nối/deduplicate theo đúng mục tiêu không?
- Các nguồn có cùng định nghĩa “error” không?

Log `ERROR` có thể ghi lỗi nội bộ đã được retry thành công; HTTP response 200 cũng có thể chứa kết quả nghiệp vụ không đạt. Không dùng status giống tên để suy cùng tác động.

Nếu cần số đơn hàng, dùng nguồn nghiệp vụ có định nghĩa và quyền phù hợp. Metrics/logs/traces có thể giải thích cơ chế, nhưng không tự thay cho sổ giao dịch.

Không đưa request ID hoặc dữ liệu nhận diện người dùng vào metric tag chỉ để làm phép nối. Chọn nơi lưu chi tiết phù hợp và giữ giới hạn cardinality/chi phí.

## 13. Kiểm tra coverage, sampling và retention

Hai nguồn có cùng thời gian và tag vẫn có thể bao phủ hai tập khác nhau.

Datadog trace metrics thường được tính độc lập với trace ingestion sampling trong các thiết lập hỗ trợ, nhưng có ngoại lệ như sampling trước nơi tính metric, gồm một số cấu hình OpenTelemetry hoặc X-Ray. Phải kiểm tra đường dữ liệu thực tế. [Tài liệu Trace Metrics và sampling](https://docs.datadoghq.com/tracing/metrics/metrics_namespace/)

Không lấy số spans tìm được trong một explorer làm tổng request production chỉ vì có cùng `service/env`. Dữ liệu indexed/retained có thể khác tập dùng tính APM metrics.

Với OpenTelemetry, vị trí tạo trace metrics so với sampling ảnh hưởng coverage. Tài liệu hướng dẫn `span_metrics` trước sampling để bao phủ các spans collector nhận; gateway nhận dữ liệu đã sample vẫn có thể thiếu traffic. [Tài liệu OpenTelemetry Trace Metrics](https://docs.datadoghq.com/opentelemetry/integrations/trace_metrics/)

Các kiểm tra theo nguồn:

| Nguồn | Điều cần biết |
|---|---|
| Metrics | Series nào được gửi, khoảng báo, tag và phép tính |
| Logs | Có gửi/parse/index đầy đủ phần cần xem không? |
| Traces/spans | Đường sampling/retention và phạm vi được giữ |
| Events | Có nguồn nào không gửi hoặc gửi trễ không? |
| Hạ tầng | Host/container có ánh xạ tới service lúc sự kiện xảy ra không? |

Không có dữ liệu có thể do filter sai, nguồn không hoạt động, quyền xem, retention, sampling hoặc dữ liệu thực sự không phát sinh. Giữ “chưa quan sát được” khác “đã xác nhận bằng 0”.

Nếu điều tra dữ liệu cũ, kiểm tra retention trước khi kết luận một lỗi không tồn tại. Một link không còn trả mẫu sau một thời gian không xóa sự kiện đã được xác minh trước đó.

## 14. Chuẩn hóa cách tính tỷ lệ và percentile

Tử và mẫu phải cùng scope, đơn vị và cửa sổ. Với count phù hợp, một tỷ lệ cả cửa sổ thường cần tổng lỗi chia tổng request, không trung bình các tỷ lệ nhỏ một cách vô điều kiện.

Ví dụ tự dựng:

| Bucket | Error | Request | Tỷ lệ |
|---|---:|---:|---:|
| 1 | 1 | 10 | 10% |
| 2 | 9 | 990 | khoảng 0,91% |
| Toàn cửa sổ | 10 | 1.000 | 1% |

Trung bình hai tỷ lệ khoảng 5,45%, không bằng tỷ lệ trên 1.000 request. Nếu mục tiêu là tỷ lệ lỗi theo request cả cửa sổ, dùng đúng phép tính và ghi mẫu số.

Không tự thay mẫu số bằng số log nếu tử số là request lỗi. Không dùng requests toàn service nếu tử số chỉ thuộc endpoint hoặc version được chọn.

Với latency, p95 của từng host không thể được trung bình tùy ý để tạo p95 service. Cần nguồn phân phối và cách aggregate phù hợp. Tương tự, tổng p95 các span không phải p95 end-to-end của request.

Một latency metric ở server, một duration trace root và thời gian người dùng chờ trên trình duyệt có thể có ranh giới khác nhau. Ghi rõ mốc start/end hoặc tầng đo thay vì so các số cùng đơn vị ms như thể cùng đại lượng.

Khi denominator bằng 0 hoặc chưa xác minh đủ, tỷ lệ chưa được xác định theo phép tính đó. Không điền 0% lỗi để biểu đạt một khoảng không có request hoặc thiếu dữ liệu.
## 15. Dữ liệu đến trễ và đường vẽ liên tục cần được giải thích

Một cửa sổ thời gian đã cố định không bảo đảm dữ liệu đã tới đủ lúc truy vấn. Kết quả đọc lúc 02:10:05Z có thể khác lần đọc sau nếu nguồn còn gửi dữ liệu thuộc cửa sổ đó.

Hồ sơ nên giữ hai mốc:

```text
Khoảng sự kiện đang phân tích:
02:00:00Z–02:10:00Z.

Thời điểm đọc dữ liệu:
02:12:00Z.

Tình trạng nguồn:
Có/không có bằng chứng buffer hoặc ingestion trễ.
```

Không tự đợi một số phút cố định rồi gọi mọi nguồn “đầy đủ”. Chọn cách xác minh theo đường thu thập và độ trễ thực tế; nếu chưa biết, ghi giới hạn.

Một đường graph liên tục cũng chưa chứng minh mọi điểm đều là sample thật. Datadog có interpolation và `.fill()` để điều khiển cách điền giữa các điểm tùy metric/query. [Tài liệu Interpolation and Fill Modifier](https://docs.datadoghq.com/metrics/guide/interpolation-the-fill-modifier-explained/)

Giữ khác nhau:

| Biểu hiện | Điều chưa được phép suy ra |
|---|---|
| Đường nằm ngang | Nguồn chắc chắn gửi đều cùng giá trị |
| Không có điểm | Đại lượng chắc chắn bằng 0 |
| Fill zero | Đã xác minh không có lỗi hoặc không có traffic |
| Fill last | Giá trị hiện tại chắc vẫn bằng lần quan sát trước |
| Smoothing | Spike thực không tồn tại |
| Timeshift làm hai đường khớp | Đã chứng minh quan hệ nhân quả |

Nếu cần dùng fill, smoothing hoặc timeshift để phân tích, ghi hàm và mục đích. Không giấu chúng khi bàn giao một hình đã biến đổi.

Khi nghi ngờ nguồn trễ, so log/metric/event mẫu với mốc nguồn và đường thu thập. Việc trễ có thể không ổn định; đừng dịch đều mọi điểm 2 phút chỉ vì một log tới muộn 2 phút.

## 16. Quy trình so sánh nhiều tín hiệu trong Datadog

Quy trình đề xuất dưới đây có thể dùng khi mở dashboard, Logs Explorer, APM hoặc Notebook của một môi trường được phép.

### 16.1. Chốt câu hỏi và bối cảnh

Viết một câu cụ thể: “Trong prod, region lab-a, endpoint tạo đơn có tăng timeout từ 02:00–02:10Z không, và nguồn nào hỗ trợ giải thích?”. Tránh bắt đầu bằng “mọi thứ có tương quan thế nào?”.

Chọn cửa sổ bối cảnh trước/sau đủ để tìm baseline và thay đổi. Sau đó chốt cửa sổ dùng tính số liệu, ghi rõ mục đích của từng khoảng.

### 16.2. Chốt timestamp và timezone

Mở một record mẫu ở mỗi nguồn. Kiểm tra official timestamp, timestamp thô, timezone hiển thị, đơn vị và điều gì được ghi ở thời điểm đó.

Nếu timestamp không rõ nguồn hoặc clock có vấn đề, ghi giới hạn trước khi dựng thứ tự. Một cảnh báo phát sau event không có nghĩa điều kiện chỉ bắt đầu khi cảnh báo phát.

### 16.3. Chuyển scope sang từng nguồn

Áp service/env/region/version/endpoint phù hợp schema. Đọc lại query ở mỗi view và xác nhận nguồn có chiều cần dùng.

Nếu một nguồn chỉ có host metrics, ánh xạ host/container/pod tới workload trong đúng thời điểm. Đừng dùng ánh xạ hiện tại cho một incident lịch sử khi instance đã thay.

### 16.4. Chốt aggregation và coverage

Ghi đơn vị, count/rate/gauge/distribution, bucket, group-by, percentile, sampling và retention. Kiểm tra dữ liệu cuối cửa sổ có partial hoặc nguồn trễ không.

Không ép mọi nguồn về cùng loại chart nếu điều đó làm mất ý nghĩa. Có thể dùng count để đo tổng quan và event/trace để giải thích một mẫu cụ thể.

### 16.5. So sánh và giữ giới hạn

Đặt các quan sát trên cùng timeline sau chuẩn hóa. Nêu điều khớp, điều không khớp và giả thuyết cần kiểm tra.

```text
Quan sát:
Metric lỗi tăng trong scope đã định nghĩa.
Một log/trace mẫu cùng request cho thấy thời gian chờ.

Giới hạn:
Trace mẫu không đại diện mọi request; clock nguồn cần xác minh thêm.

Giả thuyết:
Có thể có nghẽn ở đường chờ được quan sát.

Việc tiếp theo:
Tìm bằng chứng về cơ chế và cohort đối chiếu phù hợp.
```

Cùng thời gian và scope là điều kiện giúp so sánh có nghĩa, không tự chứng minh nguyên nhân. Nhiều tín hiệu có thể phản ánh cùng một nguyên nhân chung hoặc tác động của tải.

### 16.6. Lưu lại bằng chứng để người khác tái kiểm tra

Lưu query, time range tuyệt đối, timezone, cách tổng hợp và kết quả quan trọng. Nếu ghi vào Notebook, kiểm tra cả local/global timeframe và các filter trong từng graph.

Một link động không tự giữ nguyên số liệu mãi mãi. Nếu cần bản chụp hoặc xuất dữ liệu theo chính sách tổ chức, ghi thời điểm tạo và phạm vi; đừng coi ảnh chụp thay cho định nghĩa phép đo.

Bài học không yêu cầu tạo tài liệu ở tài khoản thật. Bản nháp có contract và bằng chứng lab đủ để luyện cách bàn giao.

## 17. Bài thực hành: ba nguồn trông không đồng bộ

Bài tập dùng ngày 2026-11-29 và timezone +07:00. Không cần sửa pipeline hay gọi API.

### 17.1. Câu hỏi và dữ liệu đầu vào

Câu hỏi: “Checkout production ở region lab-a có tăng lỗi trong 09:00–09:10 +07:00 không?”.

Dữ liệu được cung cấp:

| Nguồn lab | Nội dung ban đầu |
|---|---|
| Metric | Checkout prod, region lab-a, hiển thị UTC, bucket 60 giây |
| Dashboard khác | Past 15 minutes, một widget dùng local time range riêng |
| Logs | Query mọi environment và region, profile hiển thị +07:00 |
| APM samples | 12 spans được giữ trong tập truy vấn, có 3 error |
| Host CPU | Một host chạy cả checkout và background worker |

Đầu tiên, nêu ít nhất ba lý do chưa được chồng các graph rồi kết luận CPU gây lỗi. Chỉ ra thời gian, scope, đơn vị và ánh xạ workload chưa tương đương.

### 17.2. Chuẩn hóa thời gian

Cửa sổ cần bàn giao:

```text
Local:
2026-11-29T09:00:00+07:00–2026-11-29T09:10:00+07:00.

UTC:
2026-11-29T02:00:00Z–2026-11-29T02:10:00Z.
```

Kiểm tra widget nào dùng global/local range. Không chỉ đổi time picker chung rồi mặc định xong.

Một log mẫu:

```text
event_time trong message: 2026-11-29T09:04:58+07:00.
Mốc thu nhận được hồ sơ lab ghi: 2026-11-29T02:06:20Z.
Official timestamp của nguồn lab: đang theo mốc thu nhận.
```

Người học phải giải thích sự kiện theo message là 02:04:58Z, còn official placement đang ở 02:06:20Z. Hai mốc chênh 82 giây trong hồ sơ nhưng chưa được gọi toàn bộ là thời gian truyền mạng nếu clock chưa xác minh.

Lúc 02:05:30Z chưa có log này ở nơi nhận. Việc không thấy nó lúc đó không bác bỏ lỗi đã xảy ra.

Không tự sửa official timestamp của dữ liệu cũ để hoàn thành bài. Ghi hiện trạng, giải thích giới hạn và đề xuất kiểm tra cấu hình nguồn/parse nếu cần.

### 17.3. Chuẩn hóa scope

Lọc logs về đúng service/env/region khi có thuộc tính tương ứng. Nếu log không có region, ghi rằng nguồn chưa biểu đạt được đầy đủ scope; cần một phép ánh xạ có bằng chứng hoặc nguồn khác.

Với CPU, cần biết host phục vụ request checkout nào trong cửa sổ và workload khác có sử dụng tài nguyên không. Không gắn toàn bộ CPU host cho checkout chỉ vì host có chạy checkout.

Với spans, giữ service/span role và nguồn sampling/retention. Không lấy version ở một dependency làm version của entry service.

### 17.4. So sánh count đúng đơn vị

Sau khi xác minh scope, giả sử dữ liệu lab cho biết:

```text
Metric request:
1.200 request và 60 error trong cửa sổ đã chọn.

Logs:
Có 20 error log events tìm được trong scope có thể xác minh.

APM samples:
12 spans được giữ trong tập xem, gồm 3 error spans.
```

Tỷ lệ metric theo request là 60/1.200 = 5%. Không tự gọi 20 logs là 20 request lỗi hoặc 3/12 = 25% là tỷ lệ lỗi toàn bộ production.

Viết điều có thể kết luận:

```text
Metric trong tập đã xác minh ghi nhận 5% request error.
Logs và spans cung cấp mẫu giải thích, nhưng số đếm chưa cùng đơn vị/coverage.
Chưa có căn cứ đổi ba số đếm thành cùng một tổng hoặc cùng một tỷ lệ.
```

Nếu metric bản thân cũng bị tính sau sampling ở cấu hình lab, người học cần sửa mô tả coverage và giới hạn kết luận. Không giữ giả định “toàn traffic” khi dữ kiện đường thu thập không hỗ trợ.

### 17.5. Kiểm tra bucket và nguồn gần hiện tại

Giả sử CPU dùng average 5 phút còn error metric count 1 phút. Nêu vì sao một spike CPU ngắn có thể bị làm phẳng và vì sao không suy thứ tự giây từ hai đường này.

Giả sử bucket cuối chưa đầy và logs còn đến trễ. Ghi thời điểm đọc, phần chưa đủ và cách dự kiến xác minh lại. Không làm tròn missing thành 0 để vẽ biểu đồ gọn.

### 17.6. Sản phẩm cần bàn giao

Soạn một hồ sơ gồm:

- Khoảng tuyệt đối ở UTC và timezone cần dùng.
- Mô tả event/official/ingestion time của log mẫu.
- Scope và query/ánh xạ của từng nguồn.
- Đơn vị, aggregation, bucket và coverage.
- Kết quả có thể kết luận và câu hỏi còn mở.
- Một bước kiểm tra tiếp theo nhằm tìm cơ chế, không chỉ làm graph khớp.

Một bản đạt yêu cầu cho người đọc biết vì sao các số khác nhau và phần nào vẫn có thể dùng để tiếp tục điều tra.

## 18. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách xử lý phù hợp |
|---|---|
| Hai timestamp khác giờ chắc là hai thời điểm khác | Kiểm tra offset và chuyển về cùng instant |
| Cùng UTC nghĩa clock nguồn đồng bộ | Kiểm tra offset/nguồn đồng bộ thời gian riêng |
| Timestamp đã parse là official timestamp | Xem preprocessing/remapper và event cụ thể |
| Log xuất hiện lúc nào là lỗi xảy ra lúc đó | Phân biệt event, ingestion và thời điểm đọc |
| Past 15 minutes luôn là cùng cửa sổ | Dùng mốc tuyệt đối khi bàn giao |
| Mọi widget theo time picker trên cùng | Kiểm tra Global Time và local range |
| Bucket hiển thị là một event đúng thời điểm đó | Đọc interval và aggregator |
| Hai đường mịn cùng tăng chứng minh thứ tự | Kiểm tra độ phân giải, fill/smoothing và clock |
| Cùng service tag là cùng tập request | Kiểm tra env, region, version, endpoint và nguồn |
| Metric có mọi tag của span | Xác minh chiều thực sự có trong metric |
| Count logs bằng count request | Ghi đơn vị và khả năng nhiều record cho một hoạt động |
| Indexed span count là mọi traffic | Xác minh sampling/retention và nơi tính metric |
| Mean các tỷ lệ là tỷ lệ tổng | Dùng mẫu số và weighting đúng câu hỏi |
| Trung bình p95 là p95 service | Dùng phân phối và aggregation phù hợp |
| No Data nghĩa không lỗi | Kiểm tra coverage, retention, quyền và ingestion |
| Fill zero chứng minh giá trị bằng 0 | Giữ khác biệt giữa dữ liệu thật và cách hiển thị |
| Cùng thời gian và scope là đã chứng minh nguyên nhân | Tiếp tục kiểm tra cơ chế và giả thuyết thay thế |

Khi kết quả không khớp, đừng ưu tiên nguồn chỉ vì nó cho con số dễ hiểu hơn. Hỏi mỗi nguồn đo điều gì và đã chuẩn hóa tới đâu.

## 19. Mẫu hồ sơ so sánh và tiêu chí hoàn thành

Mẫu tự dựng:

```text
Câu hỏi điều tra:
Chức năng / service / môi trường / vị trí:
Version / endpoint / nhóm đối tượng:

Khoảng bối cảnh:
Khoảng tính toán:
UTC và offset/timezone dùng để hiển thị:
Quy ước biên của phép tính:
Thời điểm đọc dữ liệu:

Với từng nguồn:
- Tên và loại dữ liệu.
- Event/official/ingestion timestamp được hiểu thế nào.
- Clock, parse, đơn vị thời gian và độ chính xác.
- Query / filter / ánh xạ scope.
- Đơn vị record và định nghĩa error.
- Count/rate/gauge/distribution, aggregation và group-by.
- Bucket, fill/smoothing/timeshift nếu có.
- Sampling, coverage, retention, quyền và dữ liệu đến trễ.
- Kết quả, liên kết và giới hạn.

Tử số / mẫu số cho từng tỷ lệ:
Những gì cùng phạm vi:
Những gì chưa tương đương:
Quan sát đã xác nhận:
Giả thuyết cần kiểm tra:
Bằng chứng tiếp theo, owner và mốc xem lại:
```

Người học hoàn thành bài khi có thể đưa các nguồn về mốc thời gian và scope được hiểu thống nhất, đồng thời giữ khác biệt về đơn vị và coverage. Với ví dụ lab, cần giải thích được 09:04:58 +07:00 tương đương 02:04:58Z, vì sao log tới trễ không phải sự kiện mới và vì sao 20 log events hay 12 sampled spans không thay mẫu số request.

Chuẩn hóa không nhằm ép mọi nguồn cho cùng một con số. Nó giúp biết các tín hiệu có thể hỗ trợ nhau ở đâu, phần khác biệt đến từ đâu và kết luận nào đủ căn cứ để tiếp tục điều tra hệ thống.
