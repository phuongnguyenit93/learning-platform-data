# Lịch chạy, retry và điều kiện phát cảnh báo

Một Synthetic run thất bại chưa đủ để kết luận người trực phải nhận cảnh báo ngay. Run có thể được thử lại, chỉ một location đang lỗi, hoặc điều kiện thời gian chưa đạt. Ngược lại, một test chạy thưa có thể bỏ lỡ lỗi ngắn dù dashboard không có kết quả fail.

Trong Datadog, cấu hình lịch chạy quyết định khi nào lấy mẫu; retry kiểm tra lại một thất bại; alert conditions quyết định khi nào monitor đổi trạng thái; notification quyết định thông tin được gửi tới ai. Thiết kế đúng cần xem cả chuỗi này cùng mục tiêu phát hiện sự cố của dịch vụ.

## 1. Tách các lớp trước khi chỉnh thông số

```mermaid
flowchart LR
    S[Lịch chạy và cửa sổ hoạt động] --> R[Thực thi test tại locations]
    R --> A[Assertions và kết quả attempt]
    A --> F[Fast retries nếu cấu hình]
    F --> L[Kết quả và trạng thái locations]
    L --> M[Đánh giá điều kiện thời gian và locations]
    M --> N[Alert, recovery và notification]
```

Một Synthetic test có monitor liên kết được tạo từ cấu hình của test. Các điều kiện cảnh báo và nội dung thông báo cần được quản lý trong ngữ cảnh đó; không cần tạo một metric monitor khác chỉ để có cảnh báo cơ bản của test. [Synthetic monitors](https://docs.datadoghq.com/monitors/types/synthetic_monitoring/).

| Khái niệm | Câu hỏi cần trả lời |
|---|---|
| Assertion | Điều gì làm một attempt pass hoặc fail? |
| Frequency | Có cơ hội lấy mẫu thường xuyên đến mức nào? |
| Schedule window | Thời gian nào test được phép chạy? |
| Timeout | Attempt hoặc bước chờ tối đa bao lâu trước khi kết thúc thất bại? |
| Fast retry | Sau failure, có kiểm tra lại trước khi chốt đánh giá không? |
| Minimum failure duration | Trạng thái lỗi phải tồn tại bao lâu theo rule trước khi alert? |
| Location condition | Cần phạm vi locations lỗi như thế nào? |
| Renotification | Nếu vấn đề còn tồn tại, nhắc lại thông báo ra sao? |

Nên ghi expected result trước. Một endpoint `/health` luôn trả 200 nhưng phần checkout đã hỏng vẫn có thể làm test xanh nếu assertion không đo chức năng cần quan sát. Chỉnh lịch nhanh hơn không sửa được một assertion sai phạm vi.

## 2. Bắt đầu từ mục tiêu phát hiện và phản ứng

Mỗi test nên có một mục tiêu như:

```text
Luồng cần quan sát: checkout sandbox
Tác động cần phát hiện: người dùng không nhận xác nhận checkout
Phạm vi: môi trường và nhóm locations đã chọn
Thời gian phát hiện mong muốn: do nhóm dịch vụ xác định
Nhiễu chấp nhận được: lỗi mạng ngắn có cần đánh thức trực không?
Owner và kênh phản ứng: nhóm chịu trách nhiệm luồng
Side effects: dữ liệu sandbox và cleanup
```

Các số trong bài là ví dụ thiết kế, không phải mặc định tốt cho mọi ứng dụng. Một luồng có tác động lớn và cần phản ứng ngoài giờ sẽ có policy khác test kiểm tra báo cáo nội bộ theo giờ làm việc.

Có ba đánh đổi cần diễn đạt rõ:

- Chạy thường xuyên hơn giúp có thêm cơ hội phát hiện nhưng tạo nhiều runs, tải thử và dữ liệu hơn.
- Retry hoặc đợi lỗi bền hơn giúp giảm một số cảnh báo thoáng qua nhưng có thể làm chậm thông báo hoặc che một lớp lỗi ngắn.
- Yêu cầu nhiều locations cùng lỗi có thể giảm báo động theo một điểm đo nhưng bỏ qua sự cố chỉ ảnh hưởng một vùng.

Không dùng “giảm số trang báo động” làm mục tiêu duy nhất. Nếu policy làm lỗi thực tế biến mất khỏi báo cáo trong khi người dùng còn gặp vấn đề, cần giữ cách quan sát những lần fail ban đầu và đánh giá lại mục tiêu.

## 3. Lịch chạy là cơ hội lấy mẫu

Synthetic tests có thể chạy theo lịch, on-demand hoặc trong CI/CD. Với scheduled monitoring, frequency xác định nhịp lấy mẫu; advanced scheduling có thể giới hạn nhịp đó trong các timeframes và timezone. [HTTP test execution modes](https://docs.datadoghq.com/synthetics/api_tests/http_tests/#specify-test-frequency), [Synthetic scheduling fields](https://docs.datadoghq.com/api/latest/synthetics/get-a-test-configuration/).

Ví dụ:

| Test | Lịch minh họa | Câu hỏi vận hành |
|---|---|---|
| API cốt lõi | Mỗi phút, cả ngày | Có mất khả dụng trên đường kiểm tra không? |
| Browser checkout | Mỗi 5 phút, cả ngày | Hành trình sandbox còn đạt contract không? |
| Báo cáo nội bộ | Trong khung giờ phục vụ đã định nghĩa | Luồng có dùng được trong giờ cần hỗ trợ không? |

Nhịp được hỗ trợ còn phụ thuộc loại test và cấu hình sản phẩm. Chọn giá trị từ UI/schema hiện hành; không giả định mọi test type dùng cùng giới hạn frequency.

### Khoảng trống giữa hai lần chạy

Giả sử test chạy lúc 10:00 và 10:05. Nếu sự cố chỉ xảy ra từ 10:01 đến 10:02, cả hai runs có thể pass. Kết quả đó chỉ nói các mẫu đã đo đạt contract, không chứng minh mọi request thật trong 5 phút đều thành công.

Với lịch đều và hạ tầng chạy đúng nhịp, sự cố kéo dài có thể phải chờ gần một chu kỳ trước cơ hội đo kế tiếp. Nếu worker đang quá tải hoặc test nằm ngoài cửa sổ hoạt động, chờ còn có thể dài hơn. Đừng biến “frequency 5 phút” thành cam kết “notification luôn tới trong 5 phút”.

Một cách phân tích độ trễ tổng thể là:

```text
Thời gian tới thông báo ≈
  chờ lần chạy có cơ hội phát hiện
  + thời gian attempt/retries cần hoàn tất
  + thời gian đáp ứng rule cảnh báo
  + xử lý kết quả và chuyển thông báo
```

Đây là mô hình suy luận để thiết kế policy, không phải SLA thực thi của Datadog. Các thành phần có thể chịu lịch đánh giá, timestamps và điều kiện dữ liệu thực tế.

### Timezone và thời gian ngoài lịch

Nếu luồng chỉ được giám sát trong giờ làm việc, ghi timezone cụ thể, chẳng hạn `Asia/Ho_Chi_Minh`, cùng ngày/khung giờ. Khi có vùng dùng daylight saving, kiểm tra tác động của timezone tới lịch; một giờ hiển thị trên laptop không tự là giờ dùng trong test.

Ngoài lịch không có kết quả mới là một phần thiết kế, không phải bằng chứng luồng đang khỏe. Nếu sản phẩm phục vụ 24/7 nhưng test chỉ chạy giờ hành chính, phải ghi rõ khoảng chưa được quan sát và ai chịu trách nhiệm ngoài giờ.

## 4. Retry kiểm tra lại failure, không thay đổi contract

Fast retry chạy lại test sau một attempt thất bại trước khi chốt kết quả dùng cho đánh giá toàn test. Tài liệu mô tả final retry result là kết quả được đưa vào total group evaluation; các attempts trước vẫn có thể xuất hiện để điều tra. [How retries affect monitor status](https://docs.datadoghq.com/synthetics/guide/synthetic-test-retries-monitor-status/).

Đếm đúng:

```text
retry count = 0 → tối đa 1 attempt gồm lần đầu
retry count = 1 → tối đa 2 attempts gồm lần đầu và một retry
retry count = 2 → tối đa 3 attempts gồm lần đầu và hai retries
```

Retry không nhất thiết chạy đủ số lần tối đa khi một lần thử lại đã pass. Khi xem run history, phân biệt attempt gốc, fast retries và scheduled run tiếp theo thay vì coi mọi dòng là một chu kỳ độc lập.

### Đơn vị thời gian cần được kiểm tra

Trong API Synthetic, `tick_every` dùng giây, còn `retry.interval` dùng milliseconds. Các cấu hình monitor về `min_failure_duration` và renotification có đơn vị riêng. Đừng nhập cùng một số rồi suy ra các trường có cùng nghĩa. [Synthetic retry schema](https://docs.datadoghq.com/api/latest/synthetics/create-an-api-test/).

Một retry interval 5.000 ms là 5 giây. Nó không có nghĩa test được lên lịch mỗi 5 giây và cũng không phải timeout của request.

### Phân biệt ba lớp chờ

| Lớp | Ví dụ | Khi chỉnh cần xem |
|---|---|---|
| Chờ trong bước/attempt | Đợi phần tử hoặc response tới timeout | Trạng thái thực của app và thời gian attempt |
| Fast retry toàn test | Chạy lại luồng khi failure | Nhiễu thoáng qua, side effects và thời gian đánh giá |
| Lịch scheduled kế tiếp | Lần đo tiếp theo theo frequency | Độ bao phủ theo thời gian và tài nguyên |

Với browser test, timeout chờ phần tử hoặc optional-step behavior không đồng nghĩa fast retry toàn hành trình. Một bước đang chờ lâu có thể khiến kết quả fail đến muộn trước khi retry bắt đầu. [Browser step advanced options](https://docs.datadoghq.com/synthetics/browser_tests/advanced_options/).

Nếu test đang lỗi do selector nhắm sai, thêm retry chỉ lặp lại cùng lỗi. Nếu tài khoản hết hạn, retry cũng không tự sửa credentials. Chỉ dùng retry sau khi contract và điều kiện chạy đã có ý nghĩa.

## 5. Kết hợp độ bền lỗi với phạm vi locations

Hai trường cần phân biệt trong cấu hình monitor:

| Trường | Ý nghĩa |
|---|---|
| `min_failure_duration` | Thời gian lỗi tối thiểu trước khi alert, đơn vị giây |
| `min_location_failed` | Số locations tối thiểu ở trạng thái lỗi đồng thời trong cửa sổ đánh giá |

Đây là điều kiện thời gian và phạm vi, không phải bộ đếm số dòng fail. [Synthetic monitor API options](https://docs.datadoghq.com/monitors/guide/monitor_api_options/#synthetic-test-monitor-options).

Với rule giao diện dạng lỗi trong `X` phút từ any `n` of `N` locations, cần xem cả trạng thái lỗi trong cửa sổ và sự đồng thời của các locations. Hai failures ở hai thời điểm rời nhau không tự là bằng chứng hai locations đang cùng lỗi. [HTTP test alerting rule](https://docs.datadoghq.com/synthetics/api_tests/http_tests/#alerting-rule).

Ví dụ một test có ba locations A, B, C:

| Lựa chọn | Giá trị thiết kế | Điều cần chấp nhận |
|---|---|---|
| Any 1 of 3 | Quan tâm sự cố ở bất kỳ vùng được giám sát | Một điểm đo có vấn đề cũng có thể làm policy thỏa |
| Any 2 of 3 | Muốn có thêm bằng chứng phạm vi rộng hơn | Lỗi riêng vùng A có thể không đạt điều kiện toàn cục |
| All 3 | Chỉ báo khi phạm vi đáp ứng rule toàn bộ locations | Một vùng còn hoạt động có thể làm rule không thỏa |

Các dòng trên mô tả mục đích chọn phạm vi; rule thời gian vẫn phải được đánh giá cùng. Không coi chỉ trạng thái tại một ảnh chụp màn hình là đủ để dựng lại toàn bộ evaluation window.

### Số lượng locations không bảo đảm độc lập

Hai private workers phục vụ cùng một location ID không tự trở thành hai locations để tính `n`. Hai locations khác tên nhưng cùng proxy, DNS hoặc failure domain cũng có thể chịu một nguyên nhân chung.

Nếu mục tiêu là cảnh báo riêng mạng văn phòng, đừng để một location văn phòng bị lấn át trong policy yêu cầu nhiều managed regions cùng fail. Khi các phạm vi có owner và mức tác động khác nhau, tách tests/monitors để mỗi policy dễ hiểu hơn.

### Minimum duration không phải số lần fail liên tiếp

Ví dụ test chạy mỗi 10 phút, còn minimum failure duration là 3 phút. Một trạng thái fail được giữ trong lúc chưa có mẫu mới có thể đạt điều kiện thời gian trước scheduled run kế tiếp; không được suy ra hệ thống bắt buộc phải thấy ba failed runs.

Tài liệu alerting có ví dụ cho thấy alert có thể phát sinh giữa hai lịch chạy. Nếu muốn có thêm phép đo xác nhận, cần thiết kế frequency/retries thích hợp và kiểm chứng timeline, thay vì tăng minimum duration rồi giả định đã yêu cầu thêm số lần thất bại. [Frequency and minimum duration](https://docs.datadoghq.com/synthetics/guide/how-synthetics-monitors-trigger-alerts/#test-frequency-and-minimum-duration).

## 6. Đọc timeline có retry trước khi ước lượng lúc alert

Tài liệu mô tả minimum-duration timer bắt đầu sau final fast retry failure khi retries được bật. Vì vậy, tính từ failure của attempt đầu tiên thường cho kỳ vọng cảnh báo quá sớm. [Fast retries and alert timing](https://docs.datadoghq.com/synthetics/guide/how-synthetics-monitors-trigger-alerts/#fast-retries).

Mô hình dưới đây dùng một location để bỏ bớt yếu tố tổng hợp đa vùng:

| Mốc logic | Sự kiện | Cách hiểu |
|---|---|---|
| `t0` | Attempt định kỳ đầu tiên fail | Retry có thể vẫn đang xử lý; chưa suy ra đã alert |
| `t1` | Attempt retry cuối fail | Có final failure để đánh giá tiếp |
| Sau `t1`, trước đủ `X` | Chưa đạt minimum-duration rule | Test có failure nhưng monitor có thể vẫn chưa Alert |
| Khi độ bền lỗi đạt `X` | Điều kiện khác vẫn thỏa | Monitor đủ điều kiện chuyển Alert theo evaluation |
| Về sau | Rule lỗi không còn thỏa | Có thể recovery theo trạng thái monitor |

Bảng là sơ đồ logic, không phải log chính xác của một run thật. Khi điều tra, phân biệt thời điểm attempt được lên lịch, bắt đầu, kết thúc và lúc result sẵn sàng cho đánh giá. Tài liệu retry lưu ý final-result timestamp gắn với retry, không phải luôn là scheduled timestamp ban đầu. [Retry timestamps](https://docs.datadoghq.com/synthetics/guide/synthetic-test-retries-monitor-status/#timestamps).

### Một failure ngắn có thể biến mất khỏi kết quả tổng hợp

Ví dụ attempt đầu fail, retry pass. Kết quả dùng để đánh giá toàn test có thể không còn failure cuối của chu kỳ đó. Điều này có thể phù hợp với mục tiêu giảm nhiễu, nhưng failure ban đầu vẫn là dữ liệu đáng điều tra nếu người dùng cũng gặp lỗi ngắn.

Giữ hai câu hỏi riêng:

1. Policy có cần đánh thức người trực với lớp lỗi này không?
2. Hệ thống có cần lưu và theo dõi tần suất lớp lỗi này không?

Câu trả lời có thể khác nhau. Dùng lịch sử runs và các tín hiệu ứng dụng để đánh giá lỗi chập chờn, thay vì nhìn mỗi số lần notification.

### Tránh retries chồng lên lịch mới mà không hiểu tác động

Nếu test chạy mỗi phút nhưng mỗi attempt có thể mất một phút và còn nhiều retry intervals dài, các chuỗi thực thi có thể chồng nhau. Điều đó làm khó việc gắn retry với run gốc và tăng tải, đặc biệt với browser journey hoặc private worker ít capacity.

Tính một giới hạn thiết kế gần đúng:

```text
Độ dài chuỗi retry xấu nhất ≈
  tổng thời gian các attempts cần chạy
  + tổng khoảng đợi giữa retries
```

Sau đó so với frequency và burst thực tế. Đây không phải công thức mô phỏng scheduler; nó giúp phát hiện cấu hình rõ ràng không phù hợp trước khi triển khai.

## 7. Run result, monitor state và thông báo là ba bằng chứng khác nhau

Một bảng điều tra nên ghi cả ba lớp:

```text
Attempt/run: pass hoặc fail, lỗi assertion và metadata
Monitor: trạng thái và thời điểm chuyển trạng thái
Notification: routing, thời điểm gửi/nhận và kênh
```

Không có tin nhắn trong chat chưa đủ để nói test không fail. Có thể monitor chưa đạt rule, bị mute, chưa có recipients, hoặc không có transition mới để gửi thông báo.

### Run type ảnh hưởng việc đánh giá alert

Theo hướng dẫn hiện hành:

| Loại run | Được dùng cho cảnh báo monitor? |
|---|---|
| Scheduled | Có |
| CI/CD-triggered | Không |
| Manual khi test chưa paused | Có thể, nếu làm thay đổi trạng thái |
| Manual khi test paused | Không |

Kiểm tra run type trước khi dùng manual/CI run để chứng minh đã kiểm thử notification của scheduled monitor. [Run types evaluated for alerting](https://docs.datadoghq.com/synthetics/guide/how-synthetics-monitors-trigger-alerts/#test-runs-that-generate-alerts).

### Recovery nói về rule của monitor

Recovery không yêu cầu mọi dòng fail cũ biến mất khỏi lịch sử hoặc mọi location đều pass. Nó phản ánh điều kiện alert không còn thỏa trong đánh giá tương ứng. Vì vậy, cần đọc timeline và policy khi thấy monitor hồi phục nhưng bảng results vẫn có failures. [Alert and recovery behavior](https://docs.datadoghq.com/synthetics/guide/how-synthetics-monitors-trigger-alerts/#alert-and-recovery-behavior).

Trong báo cáo, tách run pass rate khỏi uptime của monitor. Browser results hiển thị global uptime theo alert conditions và location uptime chịu tác động của kết quả sau retries; đếm số rows pass rồi chia tổng rows không tái tạo được mọi đồ thị đó. [Browser result uptime](https://docs.datadoghq.com/synthetics/browser_tests/test_results/#test-activity).

### Không có dữ liệu cần một nhánh điều tra riêng

`NO DATA` không phải response code của target. Trước hết xem test có live, trong schedule window và có kết quả mới chưa; tiếp theo kiểm tra nơi chạy và đường gửi dữ liệu.

Với private locations, dùng worker health, `synthetics.pl.time_to_poll`, slots và tests đang chờ để xác định chậm thực thi. Monitor health của runner giúp phát hiện nơi đo có vấn đề trước khi gọi đó là downtime của ứng dụng. [Private location monitoring](https://docs.datadoghq.com/synthetics/platform/private_locations/monitoring/), [Private location metrics](https://docs.datadoghq.com/synthetics/platform/metrics/#private-locations).

## 8. Lịch hoạt động, pause và downtime không cùng tác dụng

Khi bảo trì, quyết định rõ cần dừng phép đo hay chỉ dừng thông báo.

| Cơ chế | Ý định sử dụng | Hệ quả cần ghi |
|---|---|---|
| Advanced scheduling | Chỉ chạy trong các khung thời gian xác định | Có khoảng không lấy mẫu theo thiết kế |
| Pause test | Dừng scheduled execution của test | Không có kết quả scheduled mới trong thời gian dừng |
| Monitor downtime/mute | Tắt thông báo theo phạm vi áp dụng | Phép đo vẫn có thể tiếp tục và ghi kết quả |
| Synthetic Monitoring Scheduled Downtime | Tạm dừng thực thi tests theo cửa sổ bảo trì | Giảm runs trong thời gian dừng, tạo khoảng không đo |

Datadog phân biệt Synthetic Scheduled Downtime với downtime cấp monitor: loại dành cho Synthetics dừng test execution, còn downtime monitor chỉ mute alerts. Chọn đúng tính năng và test scope khi lên lịch bảo trì. [Synthetic Scheduled Downtime](https://docs.datadoghq.com/synthetics/platform/downtime/).

Nếu muốn giữ bằng chứng app trong khi deploy nhưng tránh báo động dự kiến, có thể phù hợp với cách chỉ mute thông báo. Nếu hành trình thử tạo side effects không được phép trong lúc bảo trì, có thể cần dừng thực thi. Quyết định theo mục tiêu hệ thống, không chỉ theo tên nút “downtime”.

Ghi thời gian bắt đầu/kết thúc, timezone, owner và cách xác nhận test đã chạy lại. Một test quên resume sau bảo trì có thể để lại khoảng trống dài dù đội vận hành tưởng vẫn được giám sát.

Đừng pause hoặc mute để làm đẹp uptime mà không giải thích phạm vi thời gian. Ngoài thời gian có phép đo, không được suy ra ứng dụng đã phục vụ tốt toàn bộ người dùng.

## 9. Cấu hình minh họa và cách kiểm tra đơn vị

Fragment dưới đây thể hiện một phần `options` của Synthetic test, không phải payload tạo test hoàn chỉnh:

```json
{
  "options": {
    "tick_every": 60,
    "retry": {
      "count": 1,
      "interval": 5000
    },
    "min_failure_duration": 120,
    "min_location_failed": 1,
    "monitor_options": {
      "renotify_interval": 15,
      "renotify_occurrences": 2
    }
  }
}
```

Đọc thành bảng trước khi áp dụng:

| Giá trị | Diễn giải |
|---|---|
| `tick_every: 60` | Lịch một phút, trong cửa sổ hoạt động của test |
| `retry.count: 1` | Tối đa một retry ngoài attempt đầu |
| `retry.interval: 5000` | Khoảng retry 5 giây |
| `min_failure_duration: 120` | Điều kiện độ bền lỗi 120 giây |
| `min_location_failed: 1` | Phạm vi tối thiểu một location lỗi theo rule |
| `renotify_interval: 15` | Nhắc lại theo khoảng 15 phút nếu điều kiện renotify áp dụng |
| `renotify_occurrences: 2` | Giới hạn số renotifications được cấu hình |

Schema và các giá trị hỗ trợ cần được đối chiếu cho test type đang dùng. `min_failure_duration` là giây; renotify interval trong Synthetic monitor options là phút. [Monitor duration options](https://docs.datadoghq.com/monitors/guide/monitor_api_options/#synthetic-test-monitor-options), [Synthetic monitor options schema](https://docs.datadoghq.com/api/latest/synthetics/get-a-browser-test/).

Không suy từ fragment rằng có thể gửi ngay một request tạo test: còn thiếu target, assertions, locations và các field bắt buộc khác. Khi quản lý bằng code, đọc lại cấu hình thực tế sau thay đổi để biết test đang chạy đúng policy nào; đừng coi một file mẫu là bằng chứng đã áp dụng thành công.

## 10. Notification và renotification cần owner rõ

Một alert hữu ích cho biết contract nào không đạt, ở môi trường/phạm vi nào và người nhận nên bắt đầu từ đâu. Đặt tên monitor theo hành trình và tác động, giữ tags như `env`, `service`, `team`, `journey` nhất quán để tìm đúng test khi trực vận hành.

Ví dụ nội dung thông báo cho checkout lab:

```text
Checkout sandbox không đạt điều kiện giám sát đã cấu hình.
Mở run liên quan, xem assertion và location thất bại đầu tiên.
Đối chiếu resource lỗi/chậm và backend trace nếu có.
Owner: nhóm storefront.
Runbook: liên kết nội bộ của luồng checkout.
```

Đây là nội dung đề xuất, chưa có notification handle. Chọn recipients/integrations đã cấu hình ở monitor và kiểm tra routing thực tế; ghi tên owner trong văn bản không tự gửi tin tới owner đó.

Có thể dùng conditional variables để đổi nội dung khi alert, recovery hoặc renotify, chẳng hạn:

```text
{{#is_alert}}
Hành trình chưa đạt contract. Kiểm tra run và phạm vi locations.
{{/is_alert}}

{{#is_recovery}}
Rule cảnh báo không còn thỏa. Xem kết quả mới và phạm vi đã hồi phục.
{{/is_recovery}}

{{#is_renotify}}
Vấn đề vẫn đang thuộc trạng thái cần nhắc lại. Cập nhật tiến độ xử lý.
{{/is_renotify}}
```

Preview các nhánh với cấu hình hiện hành và giữ routing nhất quán cho alert/recovery, nhất là khi tích hợp hệ thống paging. Template này chỉ minh họa nội dung; không thay cho việc đặt recipients. [Synthetic monitor notifications](https://docs.datadoghq.com/monitors/types/synthetic_monitoring/#tailor-monitor-notifications), [HTTP monitor message conditions](https://docs.datadoghq.com/synthetics/api_tests/http_tests/#configure-the-test-monitor).

### Renotify không chạy lại test

Renotification nhắc rằng monitor còn ở trạng thái được chọn sau khoảng thời gian đã cấu hình. Nó không phải fast retry và không tăng cơ hội lấy mẫu của test. Có thể đặt giới hạn số lần nhắc để phù hợp escalation, rồi kiểm chứng nội dung người nhận thực sự thấy. [Monitor renotification](https://docs.datadoghq.com/monitors/notify/#renotify).

Một policy mẫu có thể báo nhóm trực khi Alert và nhắc lại sau 15 phút nếu chưa hết điều kiện. Giá trị cần phù hợp quy trình phản ứng; không chọn khoảng ngắn hơn thời gian đội có thể xử lý chỉ để tăng số thông báo.

Synthetic tests không renotify mặc định theo hướng dẫn troubleshooting. Nếu thêm handle sau khi monitor đã chuyển trạng thái, thông báo của transition cũ không tự được gửi lại; cần kiểm chứng ở transition hoặc cơ chế notification phù hợp tiếp theo. [Missing notifications](https://docs.datadoghq.com/synthetics/troubleshooting/#missing-notifications).

Với template variables thêm test/run/step metadata, chọn fields của đúng loại test và không đưa secrets hay extracted payload nhạy cảm vào message. Một assertion fail có thể chứa actual value mà nhiều người nhận không cần được xem.

## 11. Frequency và retries tác động tới tải, chi phí và dữ liệu

Ước lượng attempts trước khi bật ma trận lớn. Với một browser test chạy mỗi 5 phút ở 3 locations và 2 tổ hợp browser/device:

```text
Lịch mỗi ngày = 24 × 60 / 5 = 288
Attempts cơ bản ≈ 288 × 3 × 2 = 1.728 mỗi ngày
```

Nếu cho phép một retry và mọi attempt đầu đều fail, mô hình tối đa của ví dụ tăng tới khoảng 3.456 attempts. Thực tế còn phụ thuộc cửa sổ hoạt động, khả năng chạy, attempts pass trước khi hết retries, manual/CI runs và cấu trúc tests.

Đây là mô hình nhu cầu thực thi, không phải cách tính hóa đơn. Đối chiếu Synthetic usage/gói sản phẩm và chi phí runner, mạng, hạ tầng của tổ chức khi chọn policy.

### Hệ thống lỗi có thể làm workload tăng đúng lúc khó nhất

Khi backend gặp sự cố, nhiều tests fail cùng lúc và dùng hết retries. Nếu private workers vốn gần hết slots, workload tăng có thể làm polling trễ, test chạy muộn và thêm khoảng trống quan sát. Cần capacity cho tình huống lỗi, không chỉ baseline pass nhanh.

Theo dõi worker slots, tests đang chờ, time-to-poll, CPU/memory và duration thực tế. Tăng concurrency mà không đủ tài nguyên có thể làm nhiều browser tranh chấp tài nguyên hơn, chưa chắc rút ngắn thời gian phát hiện.

### Retry có thể lặp lại side effects

Hành trình tạo đơn thử, gửi email hoặc thay dữ liệu có thể đã hoàn thành ở backend nhưng fail khi kiểm tra UI. Retry toàn test sau đó có thể tạo thêm một giao dịch nữa.

Thiết kế dữ liệu lab để chịu được lặp và chạy song song:

- Tài khoản và dữ liệu thử có phạm vi rõ, tách khỏi người dùng thật.
- Correlation/idempotency do ứng dụng hỗ trợ được dùng đúng contract.
- Một run không xóa dữ liệu của run khác trong cleanup.
- Có cách dọn dữ liệu cũ khi test dừng trước teardown.

Không giải quyết cảnh báo bằng cách retry một hành động thật không được phép lặp. Nếu side effects không kiểm soát được, đổi phạm vi hành trình hoặc bố trí sandbox phù hợp trước khi bật lịch thường xuyên.

## 12. Khoanh vùng khi hành vi cảnh báo khác kỳ vọng

| Triệu chứng | Kiểm tra trước |
|---|---|
| Có failed run nhưng chưa Alert | Retry cuối, minimum duration, location rule, run type và trạng thái test |
| Alert muộn hơn dự tính | Lúc lỗi xuất hiện so với lịch, attempt/step timeout, retries và evaluation |
| Lỗi một vùng nhưng không Alert | Policy có yêu cầu nhiều locations không, vùng đó có test riêng cần thiết không |
| Có nhiều dòng fail nhưng monitor chưa đạt điều kiện | Các dòng thuộc cùng chuỗi retry hay locations/timestamps rời nhau |
| Monitor đã recovery nhưng vẫn thấy failures | Rule toàn cục hiện tại, timeframe và rows lịch sử đang xem |
| Test xanh nhưng người dùng báo lỗi ngắn | Khoảng lấy mẫu, final retry result và phạm vi contract |
| Monitor Alert nhưng không có tin | Recipients, mute/downtime, transition, kênh tích hợp và renotify |
| Không có kết quả mới | Live/paused, schedule/timezone, worker health và độ trễ nhận kết quả |
| Sau đổi cấu hình kết quả khó so sánh | Test version, thời điểm thay đổi, ma trận và dữ liệu được thử |

Một quy trình điều tra theo lớp:

1. Chọn test và khoảng thời gian, lưu test version đang áp dụng.
2. Đọc frequency, schedule window, retries và alert conditions thực tế.
3. Xác định chuỗi attempt gốc/retries, locations và run type liên quan.
4. Đối chiếu timeline monitor với timestamps của final results.
5. Kiểm tra notification routing và trạng thái mute/renotify độc lập với run result.
6. Nếu nơi chạy có vấn đề, xem health/capacity trước khi sửa thresholds của ứng dụng.

Với browser test, screenshots, resources và errors giúp biết assertion thất bại vì UI/state hay network. Nếu có APM integration, trace của request liên quan giúp điều tra backend. Một lỗi backend được chứng minh bằng trace không có nghĩa policy notification đã được thiết kế đúng; hai phần cần bằng chứng riêng.

Không tăng mọi timeout, retry count và minimum duration cùng lúc. Đổi một yếu tố có lý do, ghi thời điểm/version và quan sát tác động; nếu không, rất khó biết cấu hình nào đã che hoặc làm chậm failure.

## 13. Thực hành kiểm chứng policy trong lab

Dùng một endpoint hoặc hành trình sandbox được phép thử, credentials giả và kênh notification dành cho lab. Không cần gây lỗi trên dịch vụ đang phục vụ người dùng thật.

### A. Chốt contract và baseline

Ví dụ API lab có expected status/body ổn định; browser lab có assertion kết quả checkout. Chọn một location đầu tiên để dễ đọc timeline, sau đó mới thêm locations.

Ghi các giá trị frequency, timeout, retry count/interval, minimum duration và location rule. Dùng một bộ giá trị được hỗ trợ, chẳng hạn fragment một phút, một retry, khoảng retry 5 giây và độ bền lỗi 120 giây ở trên, nếu phù hợp lab.

Chạy positive control để biết test pass khi contract đúng. Ghi result ID và test version; nếu dùng manual run, nêu rõ nó đang chứng minh assertion hay cả behavior cảnh báo theo run type.

### B. Tạo failure có kiểm soát

Một cách đơn giản trong bản test lab là đổi một expected value sang giá trị cố ý sai. Ứng dụng có thể vẫn hoạt động đúng, nhưng assertion fail giúp kiểm tra đường đánh giá monitor. Ghi rõ đây là failure do cấu hình thử, không phải incident thật.

Để kiểm chứng scheduled alert, test cần có scheduled runs trong cửa sổ đang hoạt động, policy và notification lab đã sẵn sàng. Quan sát attempt đầu, retry cuối và monitor timeline; không coi một manual run của paused test là phép thử thay thế tương đương.

Nếu môi trường có khả năng mô phỏng lỗi API/latency cô lập cho tài khoản lab, có thể dùng thêm tình huống đó để nối tới traces. Đừng tạo tải hoặc sửa hệ thống ngoài phạm vi lab chỉ để làm monitor đỏ.

### C. So sánh failure ngắn và failure bền

| Tình huống cần kiểm chứng | Cần ghi lại |
|---|---|
| Attempt đầu fail, retry pass | Chuỗi attempts và kết quả cuối được dùng |
| Mọi attempts đều fail nhưng chưa đủ rule thời gian | Monitor state trong khoảng chờ |
| Failure tiếp tục và đủ mọi điều kiện | Alert transition và notification lab |
| Khôi phục expected value/app lab | Recovery theo rule và kết quả mới |
| Một location fail, các nơi khác pass | Hành vi của location rule đang chọn |

Không đánh dấu đã quan sát một tình huống chỉ vì cấu hình cho phép nó. Nếu lab chưa tạo được transient failure hay chưa có thêm location, ghi rõ giới hạn bằng chứng và giữ tình huống đó cho lần kiểm chứng sau.

### D. Kiểm tra bảo trì và khôi phục giám sát

Trên test lab riêng, đối chiếu tác dụng của monitor mute và cơ chế dừng execution đã chọn. Ghi có/không có scheduled results trong cửa sổ, có/không có notification và thời điểm phép đo hoạt động lại.

Khi kết thúc, khôi phục expected values, schedule và trạng thái mong muốn; dọn dữ liệu thử. Không để một cấu hình cố ý sai hoặc một pause tạm thời tồn tại sau bài thực hành.

### E. Lưu biên bản bằng chứng

```text
Test / environment / owner:
Contract và assertions:
Test version / khoảng thời gian / timezone:
Locations và browser/device matrix:
Frequency, windows và paused/live state:
Timeout / retry count / retry interval và đơn vị:
Minimum failure duration / location rule:
Attempt gốc và final result IDs:
Alert/recovery transitions đã quan sát:
Notification recipients và bằng chứng nhận:
Mute/downtime/renotify liên quan:
Tình huống chưa kiểm chứng và lý do:
Trạng thái cuối sau cleanup:
```

## 14. Xem lại policy khi mục tiêu hoặc workload thay đổi

Một policy có thể hợp lý lúc mới triển khai nhưng không còn phù hợp sau khi hành trình dài hơn, mở thêm locations hoặc chuyển sang private workers khác. Xem lại khi có cảnh báo chậm, lỗi ngắn bị che, số retries tăng, notification không tới đúng owner hoặc khoảng trống scheduled results.

Giữ quyết định có thể giải thích: test đo contract nào, lấy mẫu khi nào, failure nào cần phản ứng và ai sẽ phản ứng. Kết hợp lịch sử Synthetic runs với RUM, logs, metrics và traces để đánh giá điều đang xảy ra, thay vì chỉnh thông số chỉ nhằm làm ít alert hơn.

Bài thực hành đạt mục tiêu khi người học phân biệt được từng lớp thời gian, dự đoán được hướng tác động khi đổi frequency/retry/rule locations, và dùng timeline thực tế giải thích vì sao có hoặc chưa có alert. Chính khả năng giải thích bằng bằng chứng giúp policy cảnh báo phục vụ vận hành ổn định và quản lý được tải thu thập.