# Đánh giá giới hạn của cảnh báo SLO với lỗi chỉ ảnh hưởng một nhóm nhỏ

Một dịch vụ có thể đạt SLO tổng thể trong khi một nhóm người dùng vẫn không thể sử dụng một chức năng quan trọng. Điều này xảy ra khi lỗi chỉ ảnh hưởng một khu vực, một phiên bản ứng dụng, một loại thiết bị, một gói dịch vụ hoặc một nhóm tenant có lưu lượng nhỏ. Khi gộp tất cả request vào một tỷ lệ chung, lưu lượng lớn từ các nhóm hoạt động bình thường có thể che khuất sự cố cục bộ.

Trong DEVOPS_ALERTING_STRATEGY, SLO là công cụ đo chất lượng dịch vụ và điều khiển mức phản ứng. Tuy nhiên, một SLO tổng hợp không phải lời bảo đảm rằng mọi người dùng đều có trải nghiệm giống nhau. Cần hiểu giới hạn của số liệu tổng, xác định các nhóm có ý nghĩa nghiệp vụ, bổ sung phép đo phân đoạn có kiểm soát và quyết định khi nào một sự cố cục bộ cần page, ticket hoặc quy trình xử lý riêng.

## 1. Vì sao SLO tổng thể có thể bỏ sót sự cố cục bộ?

SLO dựa trên tỷ lệ request hoặc giao dịch tốt trên tổng số sự kiện đủ điều kiện. Nếu một nhóm nhỏ chỉ chiếm tỷ trọng thấp trong tổng lưu lượng, lỗi của nhóm đó có thể chỉ tạo ra một thay đổi nhỏ ở tỷ lệ toàn dịch vụ.

Giả sử dịch vụ có 1.000.000 request trong một kỳ. Một nhóm khách hàng sử dụng phiên bản ứng dụng cũ chiếm 0,1% lưu lượng, tức 1.000 request. Nếu tất cả request của nhóm này thất bại, còn các nhóm khác đều thành công, tỷ lệ lỗi toàn dịch vụ chỉ là 0,1%. Với SLO 99,9%, burn rate toàn dịch vụ bằng 1x — đúng mức tiêu thụ ngân sách trung bình cho phép. Trong khi đó, nhóm phiên bản cũ bị lỗi 100% và không thể hoàn thành hành trình.

| Tỷ trọng lưu lượng của nhóm | Tỷ lệ lỗi trong nhóm | Tỷ lệ lỗi toàn dịch vụ xấp xỉ | Burn rate toàn dịch vụ với SLO 99,9% | Burn rate trong nhóm |
|---:|---:|---:|---:|---:|
| 0,01% | 100% | 0,01% | 0,1x | 1.000x |
| 0,1% | 100% | 0,1% | 1x | 1.000x |
| 0,5% | 100% | 0,5% | 5x | 1.000x |
| 1% | 100% | 1% | 10x | 1.000x |

Ví dụ cho thấy burn rate tổng thể và burn rate của nhóm bị ảnh hưởng có thể khác nhau rất lớn. Nếu chính sách page nhanh chỉ kích hoạt ở 14,4x, ngay cả trường hợp 1% lưu lượng bị lỗi hoàn toàn cũng chưa đạt ngưỡng đó ở số liệu tổng thể. Sự cố vẫn có thể rất nghiêm trọng với những người dùng thuộc nhóm đó.

## 2. Những giới hạn cần nhận biết

### Tỷ lệ tổng là phép đo có trọng số theo lưu lượng

Khi tính số request tốt chia cho tổng request đủ điều kiện, người dùng hoặc nhóm tạo nhiều request có ảnh hưởng lớn hơn đến kết quả. Một tenant lớn có thể chiếm phần lớn mẫu số, khiến trải nghiệm của nhiều tenant nhỏ ít tác động đến SLO tổng. Điều này phù hợp nếu cam kết dịch vụ được định nghĩa theo request, nhưng không mô tả đầy đủ mức độ công bằng giữa các nhóm người dùng.

Không nên diễn giải “SLO tổng thể đạt” thành “mọi khách hàng đều đang hoạt động tốt”. Hãy nói rõ SLO đang đo tỷ lệ request, giao dịch, phiên hay người dùng; các đơn vị này trả lời những câu hỏi khác nhau.

### Cohort ít lưu lượng tạo tỷ lệ biến động

Ở nhóm có ít request, một hoặc hai lỗi có thể làm tỷ lệ tăng mạnh. Ví dụ, một lỗi trên 10 request là 10%; một lỗi trên 10.000 request là 0,01%. Hai tỷ lệ có cùng số lỗi tuyệt đối nhưng ý nghĩa thống kê và phạm vi ảnh hưởng khác nhau.

Tỷ lệ trong nhóm ít mẫu có thể dao động mạnh giữa các cửa sổ. Nếu page chỉ dựa trên tỷ lệ, một request lỗi duy nhất có thể tạo cảnh báo giả. Ngược lại, nếu đặt điều kiện mẫu tối thiểu quá cao, hệ thống có thể bỏ qua một giao dịch hiếm nhưng có hậu quả lớn.

### Nhóm bị ảnh hưởng không phải lúc nào cũng có nhãn sẵn

Sự cố có thể chỉ xuất hiện với một tổ hợp điều kiện như khu vực, phiên bản, loại thiết bị và nhà cung cấp thanh toán. Nếu telemetry không ghi nhận những chiều này, đội trực khó xác định nhóm nào đang gặp lỗi. Nếu thêm mọi định danh vào metric labels, số chuỗi thời gian có thể tăng đột biến và làm hệ thống giám sát quá tải.

### SLI có thể đo sai hành trình quan trọng

HTTP 200 hoặc request được tiếp nhận không đồng nghĩa người dùng hoàn thành giao dịch. Một nhóm có thể gặp lỗi ở bước xác nhận cuối cùng, trong khi metric ở gateway vẫn ghi nhận thành công. Với hành trình quan trọng, SLI phải đo kết quả mà người dùng hoặc nghiệp vụ thực sự cần.

## 3. Phân biệt SLO tổng thể, SLO theo cohort và tín hiệu giao dịch quan trọng

Một chiến lược vững chắc thường có nhiều lớp đo lường với mục đích khác nhau:

| Lớp đo lường | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| SLO tổng thể | Dịch vụ có đáp ứng mục tiêu chung trên toàn bộ lưu lượng đủ điều kiện không? | Tỷ lệ thanh toán thành công toàn hệ thống là 99,9% |
| SLO theo cohort được chọn | Một nhóm người dùng hoặc môi trường quan trọng có trải nghiệm đạt mục tiêu riêng không? | Tỷ lệ đăng nhập thành công ở khu vực APAC hoặc trên phiên bản ứng dụng mới |
| Cảnh báo theo sự kiện quan trọng | Một giao dịch hoặc trạng thái có hậu quả lớn có bị thất bại không? | Không thể ghi nhận thanh toán của một giao dịch có giá trị cao hoặc không thể hoàn tất đối soát bắt buộc |
| Tín hiệu kỹ thuật phân đoạn | Nhóm nào có dấu hiệu suy giảm và cần điều tra? | p95 latency tăng trên một phiên bản hoặc một nhà cung cấp |

SLO tổng thể tiếp tục là chỉ số cấp dịch vụ. Chỉ tạo SLO riêng cho cohort khi có lý do nghiệp vụ rõ ràng, nhóm có định nghĩa ổn định, có chủ sở hữu và có đủ dữ liệu để đánh giá. Với sự kiện đơn lẻ có hậu quả lớn, cảnh báo theo trạng thái hoặc event có thể phù hợp hơn một tỷ lệ SLO.

Không cần tạo một SLO cho từng người dùng. Cách đó làm vỡ mô hình vận hành, tăng cardinality và tạo lượng cảnh báo khó quản lý. Hãy chọn các cohort có ý nghĩa và có thể hành động, chẳng hạn khu vực, loại gói dịch vụ, nền tảng ứng dụng hoặc nhóm tenant theo mức dịch vụ.

## 4. Chọn cohort theo tác động nghiệp vụ

Một cohort là nhóm request hoặc người dùng được xác định bởi một tập thuộc tính chung. Ví dụ:

- Khu vực địa lý hoặc cụm triển khai.
- Phiên bản ứng dụng, phiên bản API hoặc nhóm rollout/canary.
- Loại thiết bị hoặc nền tảng client như web, Android, iOS.
- Gói dịch vụ hoặc cấp độ hỗ trợ.
- Nhà cung cấp thanh toán, tuyến mạng hoặc phụ thuộc bên ngoài.
- Nhóm tenant có hợp đồng hoặc yêu cầu vận hành riêng.
- Hành trình cụ thể như đăng nhập, thanh toán, tìm kiếm hoặc đồng bộ dữ liệu.

Chọn cohort dựa trên ba câu hỏi:

1. **Có thể bị ảnh hưởng theo cách khác biệt không?** Một thay đổi cấu hình hoặc phụ thuộc có thể tác động riêng đến nhóm này.
2. **Nếu nhóm này lỗi, hậu quả có đáng quan tâm không?** Xem xét doanh thu, cam kết hợp đồng, yêu cầu pháp lý, khả năng truy cập dịch vụ và số người dùng bị ảnh hưởng.
3. **Đội trực có hành động riêng được không?** Có thể rollback phiên bản, chuyển tuyến, tắt feature flag, liên hệ nhà cung cấp hoặc hướng dẫn khách hàng hay không?

Nếu không có hành động riêng hoặc không có khác biệt về tác động, việc tách cohort có thể chỉ làm tăng nhiễu. Nếu nhóm có cam kết dịch vụ khác, cần ghi rõ phạm vi SLO và đội sở hữu.

## 5. Thiết kế SLI theo cohort

Với mỗi cohort được chọn, định nghĩa lại tử số, mẫu số và điều kiện đủ tư cách theo cùng nguyên tắc với SLI tổng thể. Ví dụ, SLI thanh toán của nhóm ứng dụng iOS là số giao dịch logic nhận xác nhận thành công cuối cùng chia cho tổng số giao dịch đủ điều kiện được bắt đầu trên iOS.

Một số quy tắc quan trọng:

- Dùng cùng định nghĩa thành công/thất bại ở SLI tổng và SLI cohort, trừ khi có lý do nghiệp vụ được phê duyệt.
- Cohort phải loại trừ lẫn nhau hoặc có quy tắc chồng lấp rõ ràng. Một request có thể thuộc nhiều cohort phân tích, nhưng không được cộng các tỷ lệ cohort như thể chúng là các phần độc lập nếu có chồng lấp.
- Ghi rõ mẫu số là request, giao dịch logic, phiên hay người dùng duy nhất. Retry không được làm một giao dịch bị tính nhiều lần.
- Xác định cách xử lý khi thuộc tính cohort bị thiếu hoặc không hợp lệ. Không âm thầm đưa request không rõ nhóm vào một cohort bất kỳ.
- Giữ cùng cửa sổ thời gian, mốc event time và quy tắc dữ liệu đến muộn khi so sánh các cohort, hoặc ghi rõ điểm khác nhau.
- Theo dõi cả tỷ lệ, số lỗi tuyệt đối, số mẫu và tỷ trọng lưu lượng của cohort.

Ví dụ một SLI theo khu vực có thể được định nghĩa như sau:

```text
Cohort: region = "ap-southeast"
Eligible events: giao dịch thanh toán đã bắt đầu trong khu vực
Good events: giao dịch nhận xác nhận thành công cuối cùng
Bad events: giao dịch đủ điều kiện nhưng không hoàn tất thành công
SLI: good events / eligible events
Error ratio: bad events / eligible events
```

Nếu định nghĩa SLI theo người dùng duy nhất thay vì giao dịch, cần xác định khoảng thời gian và quy tắc người dùng có nhiều lần thử. Ví dụ, một người dùng có thể có 5 lần thử trong đó 4 lần thất bại và lần cuối thành công; tỷ lệ request và tỷ lệ người dùng gặp ít nhất một lỗi sẽ khác nhau.

## 6. Cân bằng tỷ lệ, số mẫu và số lỗi tuyệt đối

Một cảnh báo cohort nên kết hợp nhiều thông tin. Tỷ lệ cho biết mức độ xấu tương đối; số lỗi tuyệt đối cho biết quy mô lỗi; số mẫu cho biết độ ổn định của tỷ lệ; tỷ trọng lưu lượng cho biết cohort có nhỏ đến đâu so với toàn dịch vụ.

Ví dụ:

| Cohort | Request trong 10 phút | Lỗi | Error ratio | Cách diễn giải |
|---|---:|---:|---:|---|
| Khu vực A | 10.000 | 100 | 1% | Tỷ lệ thấp hơn nhưng có 100 request lỗi |
| Khu vực B | 20 | 4 | 20% | Tỷ lệ cao, mẫu nhỏ; cần xem tác động và tiếp tục xác minh |
| Tenant quan trọng C | 3 | 3 | 100% | Mẫu rất nhỏ nhưng có thể cần phản ứng vì cam kết riêng |

Không nên dùng một điều kiện duy nhất cho cả ba trường hợp. Khu vực A có thể cần page nếu SLO và burn rate bị vi phạm đáng kể. Khu vực B cần theo dõi mẫu tiếp theo hoặc kiểm tra synthetic probe trước khi page. Tenant C có thể cần cảnh báo theo hợp đồng hoặc trạng thái giao dịch riêng, dù chỉ có ba request.

### Điều kiện mẫu tối thiểu

Với cảnh báo tỷ lệ thông thường, có thể yêu cầu số request tối thiểu trong cửa sổ để tránh page vì một mẫu đơn lẻ. Ví dụ minh họa:

```text
Page cohort khi:
  error_ratio > 5%
  AND request_count >= 100 trong 10 phút
  AND điều kiện duy trì theo chính sách cảnh báo
```

Con số 100 và 5% không phải mặc định. Phải chọn theo lưu lượng nền, độ biến động, mức độ quan trọng và thời gian phản ứng. Có thể dùng điều kiện số lỗi tuyệt đối hoặc số người dùng bị ảnh hưởng nếu đó là đại lượng nghiệp vụ đáng tin cậy hơn.

Điều kiện mẫu tối thiểu có một giới hạn: nếu cohort nhỏ đến mức không bao giờ đạt ngưỡng mẫu, cảnh báo tỷ lệ sẽ không kích hoạt. Với nhóm quan trọng, cần đường phát hiện riêng như synthetic transaction, kiểm tra trạng thái giao dịch, heartbeat, hoặc page theo event quan trọng.

### So sánh với baseline và cohort tương đương

Khi lưu lượng và hành vi biến động theo thời gian, so sánh cohort với baseline cùng khung giờ hoặc phiên bản ổn định có thể giúp nhận ra bất thường. Ví dụ, p95 latency của một phiên bản mới tăng 3 lần so với phiên bản trước trong cùng khu vực.

Baseline phải được chọn cẩn thận: so sánh giờ cao điểm với giờ thấp điểm hoặc nhóm người dùng có hành vi khác nhau có thể tạo kết luận sai. Baseline cũng có thể bị ảnh hưởng nếu chính nó đang gặp sự cố. Hãy dùng baseline như một tín hiệu bổ sung, giữ ngưỡng tuyệt đối/SLO làm cơ sở và kiểm thử các trường hợp thay đổi mùa vụ.

## 7. Triển khai cảnh báo phân đoạn mà không làm bùng nổ cardinality

Metrics cần các chiều phân tích có số lượng giá trị hữu hạn. Các nhãn như `region`, `platform`, `app_version`, `service_tier` hoặc `provider` thường có thể quản lý nếu danh mục được kiểm soát. Không đưa `user_id`, `request_id`, email, URL thô hoặc mã tenant tùy ý vào mọi metric vì mỗi giá trị mới có thể tạo thêm chuỗi thời gian.

Với tenant quan trọng, có thể tạo một nhóm metric riêng hoặc nhãn phân loại cố định như `tenant_tier="strategic"`, nếu tổ chức đã phê duyệt cách phân loại và số giá trị được giới hạn. Trường hợp cần điều tra một tenant cụ thể, hãy dùng logs, traces hoặc truy vấn có kiểm soát để tìm tenant bị ảnh hưởng; không nhất thiết biến mọi tenant thành nhãn metric.

Ví dụ PromQL tính tỷ lệ lỗi theo khu vực và nền tảng:

```promql
sum by (region, platform) (
  rate(api_requests_total{result="error"}[10m])
)
/
sum by (region, platform) (
  rate(api_requests_total[10m])
)
```

Biểu thức trên tạo một chuỗi tỷ lệ cho mỗi tổ hợp `region` và `platform`. Nhãn phải được phát nhất quán trên cả metric lỗi và metric tổng. Trong thực tế, cần xử lý trường hợp mẫu số bằng không hoặc series bị thiếu và có cảnh báo riêng cho telemetry không đầy đủ.

Ví dụ cảnh báo có điều kiện số request tối thiểu trong 10 phút:

```promql
(
  sum by (region, platform) (
    increase(api_requests_total{result="error"}[10m])
  )
  /
  clamp_min(
    sum by (region, platform) (increase(api_requests_total[10m])),
    1
  )
  > 0.05
)
and on (region, platform)
(
  sum by (region, platform) (increase(api_requests_total[10m])) >= 100
)
```

Đây là ví dụ cho cohort có lưu lượng đủ lớn. `increase()` ước lượng số lần counter tăng trong cửa sổ và có thể trả về số không nguyên do nội suy; điều kiện 100 chỉ là ngưỡng minh họa. Nếu một cohort có ý nghĩa nghiệp vụ nhưng không đạt 100 request, hãy dùng quy tắc riêng thay vì để điều kiện mẫu tối thiểu che khuất sự cố.

## 8. Dùng synthetic monitoring và tín hiệu phía người dùng

Khi cohort ít request, synthetic monitoring có thể chủ động kiểm tra hành trình đại diện từ từng khu vực hoặc nền tảng. Ví dụ, chạy một giao dịch thử an toàn qua luồng đăng nhập hoặc thanh toán sandbox để phát hiện lỗi dù không có lưu lượng thật.

Synthetic probe nên phản ánh đường đi thực tế: DNS, kết nối, xác thực, API, phụ thuộc và kết quả cuối cùng. Một probe đơn giản chỉ kiểm tra endpoint trả HTTP 200 có thể bỏ qua lỗi trong bước nghiệp vụ. Cần chọn tần suất hợp lý, giới hạn tác động và dùng tài khoản/dữ liệu thử được quản lý.

Real User Monitoring (RUM) hoặc telemetry phía client cung cấp góc nhìn về phiên bản trình duyệt, thiết bị, nền tảng, khu vực gần đúng và trải nghiệm thực tế. Dữ liệu client có thể bị sampling, chặn bởi trình duyệt hoặc thiếu do người dùng không gửi telemetry; cần ghi nhận tỷ lệ quan sát và tránh xem RUM là mẫu đầy đủ của toàn bộ người dùng.

Synthetic và RUM bổ sung cho SLO server-side. Khi probe của một khu vực thất bại nhưng tỷ lệ request tổng vẫn tốt, đội trực có thể nhận ra vấn đề trước khi lưu lượng thật đủ lớn. Khi RUM chỉ ra một phiên bản client có lỗi JavaScript tăng, nhóm phát triển có thể khoanh vùng phiên bản mà không thêm định danh người dùng vào metric.

## 9. Burn rate theo cohort và phân cấp mức độ

Nếu cohort có SLO riêng, có thể tính burn rate của cohort bằng tỷ lệ sự kiện xấu trong cohort chia cho tỷ lệ lỗi cho phép của SLO đó. Không tự động dùng cùng SLO tổng thể cho mọi cohort nếu hợp đồng hoặc mục tiêu trải nghiệm khác nhau.

Ví dụ, SLO của toàn dịch vụ là 99,9%, nhưng một nhóm khách hàng có cam kết riêng 99,95%. Tỷ lệ lỗi cho phép của nhóm là 0,05%. Nếu nhóm đó có error ratio 0,5%, burn rate của nhóm là 10x. Burn rate toàn dịch vụ có thể thấp hơn nhiều do nhóm chỉ chiếm một phần lưu lượng.

Có thể thiết kế các mức phản ứng như sau:

| Điều kiện | Phản ứng gợi ý | Ghi chú |
|---|---|---|
| Cohort quan trọng mất hoàn toàn hành trình hoặc vi phạm cam kết riêng | Page theo cohort | Có thể không cần chờ mẫu lớn nếu tín hiệu độc lập đáng tin cậy |
| Cohort có đủ mẫu và burn rate cao trên nhiều cửa sổ | Page hoặc chuyển cấp | Kết hợp cửa sổ ngắn/dài để xác nhận tình trạng hiện tại |
| Cohort nhỏ, tỷ lệ tăng nhưng số mẫu thấp | Ticket hoặc cảnh báo điều tra | Kiểm tra synthetic, trace và dữ liệu client trước khi nâng mức |
| Chỉ số cohort lệch khỏi baseline nhưng chưa vi phạm SLO | Theo dõi hoặc ticket | Dùng để phát hiện sớm, không mặc định page |
| Nhiều cohort cùng suy giảm | Page cấp dịch vụ hoặc khu vực | Grouping để tránh hàng loạt thông báo trùng |

Không nên tạo page cho mọi cohort vượt ngưỡng cùng lúc. Hãy định tuyến theo chủ sở hữu, mức độ và phạm vi; grouping theo dịch vụ, khu vực, loại cohort và SLO. Inhibition có thể giảm cảnh báo phụ khi một sự cố cấp cao đã được xác nhận, nhưng không được che một cohort có tác động độc lập hoặc một cam kết khách hàng riêng.

## 10. Đưa cohort vào nội dung cảnh báo và runbook

Thông báo cohort cần cho người trực biết nhóm nào bị ảnh hưởng và bằng chứng đủ để bắt đầu hành động. Nên cung cấp:

- Tên cohort và quy tắc xác định cohort, ví dụ `region=ap-southeast`, `platform=ios`.
- SLI, SLO, error ratio và burn rate của cohort.
- Số request/giao dịch đủ điều kiện, số lỗi tuyệt đối và tỷ trọng lưu lượng trong tổng dịch vụ.
- Cửa sổ ngắn/dài, thời điểm bắt đầu và xu hướng so với baseline.
- Phiên bản triển khai, nhà cung cấp hoặc phụ thuộc liên quan nếu có bằng chứng.
- Dashboard phân đoạn, truy vấn logs/traces và kết quả synthetic probe.
- Đội sở hữu, hành động đầu tiên, runbook và điều kiện chuyển cấp.

Không đưa thông tin cá nhân hoặc định danh nhạy cảm vào nội dung page. Nếu cần xác định tenant hoặc người dùng cụ thể để hỗ trợ, hãy dùng hệ thống tra cứu có quyền truy cập và kiểm soát phù hợp.

Runbook cần hướng dẫn kiểm tra xem sự cố có thực sự giới hạn ở cohort hay đang lan rộng; xác nhận metric có đủ mẫu; kiểm tra phiên bản, khu vực, cấu hình, phụ thuộc và probe; chọn hành động như rollback, chuyển tuyến hoặc tắt feature flag; và xác nhận phục hồi trên cả SLI tổng thể lẫn SLI cohort.

## 11. Ví dụ thực tế: lỗi thanh toán chỉ xảy ra trên một nền tảng

Giả sử dịch vụ checkout có SLO tỷ lệ thanh toán thành công 99,9%. Sau khi phát hành phiên bản ứng dụng Android mới, một lỗi tương thích khiến một số thiết bị Android không gửi đúng trường xác nhận. Android chiếm 35% tổng lưu lượng; nhóm thiết bị bị lỗi chỉ chiếm 0,2% lưu lượng toàn dịch vụ.

**Bước 1 — Quan sát SLO tổng.** Tỷ lệ lỗi toàn dịch vụ tăng từ 0,05% lên 0,15%. Burn rate tổng thể là 1,5x, có thể chưa kích hoạt page nhanh.

**Bước 2 — Phân đoạn theo nền tảng và phiên bản.** Metric theo `platform` và `app_version` cho thấy phiên bản mới có tỷ lệ lỗi cao hơn rõ rệt. Cohort bị lỗi chiếm ít lưu lượng nhưng gần như mọi giao dịch trong cohort đều thất bại.

**Bước 3 — Xác nhận bằng tín hiệu độc lập.** Synthetic test trên phiên bản mới tái hiện lỗi; trace cho thấy request thiếu trường xác nhận; logs ghi nhận lỗi validation. Đội trực có bằng chứng để khoanh vùng phát hành.

**Bước 4 — Định tuyến và hành động.** Cảnh báo cohort được gửi tới đội sở hữu ứng dụng và checkout. Runbook hướng dẫn dừng rollout hoặc rollback phiên bản theo quy trình đã phê duyệt, đồng thời kiểm tra xem các giao dịch thất bại có cần đối soát hoặc thử lại hay không.

**Bước 5 — Xác nhận phục hồi.** Sau rollback, synthetic test thành công, error ratio của cohort giảm và SLI tổng thể trở lại mục tiêu. Đội trực kiểm tra các giao dịch tồn đọng và ghi nhận thời gian ảnh hưởng của cohort để đánh giá tác động tới người dùng.

Ví dụ này cho thấy SLO tổng vẫn cần thiết để theo dõi sức khỏe toàn dịch vụ, trong khi phép đo cohort và synthetic test giúp phát hiện lỗi cục bộ mà số liệu tổng có thể làm nhẹ đi.

## 12. Kiểm thử chiến lược cảnh báo cho cohort nhỏ

Trước khi bật page, cần kiểm thử các tình huống có thể làm hệ thống bỏ sót hoặc phản ứng quá mức:

1. **Lỗi toàn bộ cohort nhỏ:** mô phỏng một nhóm chiếm tỷ trọng lưu lượng thấp bị lỗi 100%; xác nhận cảnh báo cohort phát hiện dù SLO tổng chưa vượt ngưỡng page.
2. **Một lỗi trong mẫu nhỏ:** phát một request lỗi trong cohort ít lưu lượng; xác nhận hệ thống không page chỉ vì tỷ lệ tăng đột biến nếu chính sách yêu cầu thêm bằng chứng.
3. **Giao dịch quan trọng đơn lẻ:** mô phỏng một sự kiện có hậu quả lớn; xác nhận cảnh báo theo event hoặc trạng thái riêng hoạt động ngay cả khi không đạt mẫu tối thiểu.
4. **Không có traffic:** xác nhận phân biệt cohort không có người dùng với pipeline không thu thập metric.
5. **Thuộc tính cohort bị thiếu:** xác nhận request không có `platform` hoặc `region` được ghi nhận trong nhóm unknown và không biến mất khỏi tổng số liệu.
6. **Thay đổi phiên bản:** xác nhận lỗi chỉ xuất hiện ở canary hoặc phiên bản mới có thể được phát hiện và định tuyến đúng.
7. **Cardinality:** kiểm tra số chuỗi thời gian khi thêm nhãn cohort; xác nhận không phát sinh nhãn user ID, request ID hoặc tenant tùy ý.
8. **Grouping và inhibition:** mô phỏng nhiều cohort cùng lỗi do một sự cố chung và một cohort có lỗi độc lập; xác nhận grouping/inhibition chỉ giảm nhiễu trong phạm vi đúng.
9. **Synthetic và RUM:** tạo probe lỗi hoặc dữ liệu client bất thường; xác nhận cảnh báo có liên kết tới kết quả kiểm tra và không dựa vào một nguồn sampling duy nhất.
10. **Phục hồi:** khôi phục cohort và xác nhận điều kiện đóng cảnh báo, số liệu tồn đọng và SLO tổng/cohort được cập nhật chính xác.

Sau diễn tập, đo thời gian phát hiện sự cố cục bộ, tỷ lệ page không cần hành động, số lỗi hoặc người dùng bị ảnh hưởng trước khi có phản ứng, và chi phí vận hành của các metric phân đoạn. Điều chỉnh danh sách cohort, ngưỡng và mức phản ứng dựa trên kết quả.

## 13. Mẫu đặc tả cảnh báo SLO theo cohort

Mẫu dưới đây giúp chủ sở hữu nghiệp vụ, đội phát triển và đội trực thống nhất cách đo cũng như cách phản ứng:

```text
Tên dịch vụ và hành trình:
SLO tổng thể và kỳ đánh giá:
Tên cohort và lý do nghiệp vụ cần theo dõi:
Quy tắc xác định cohort:
Chủ sở hữu cohort:
Đơn vị đo: request / giao dịch / phiên / người dùng
Định nghĩa eligible, good và bad events:
SLI cohort và SLO cohort (nếu có):
Error ratio và burn rate cohort:
Số mẫu tối thiểu và số lỗi tuyệt đối:
Tỷ trọng cohort trong lưu lượng toàn dịch vụ:
Cửa sổ ngắn/dài và điều kiện duy trì:
Điều kiện riêng cho giao dịch hoặc khách hàng quan trọng:
Metric labels được phép và giới hạn cardinality:
Synthetic/RUM hoặc tín hiệu xác minh bổ sung:
Mức độ, routing, grouping và inhibition:
Dashboard, truy vấn và runbook:
Kịch bản kiểm thử cohort nhỏ và kết quả:
Người phê duyệt và ngày xem xét lại:
```

Trước khi chấp nhận một cảnh báo cohort, hãy xác nhận cohort có lý do nghiệp vụ rõ ràng, SLI đo đúng hành trình, tỷ lệ được đọc cùng số mẫu và số lỗi tuyệt đối, điều kiện mẫu tối thiểu không che giấu giao dịch quan trọng, metric labels có cardinality kiểm soát và người nhận biết phải làm gì. SLO tổng thể tiếp tục bảo vệ chất lượng chung; cảnh báo cohort và tín hiệu giao dịch quan trọng bổ sung khả năng phát hiện các nhóm nhỏ đang chịu tác động nghiêm trọng.
