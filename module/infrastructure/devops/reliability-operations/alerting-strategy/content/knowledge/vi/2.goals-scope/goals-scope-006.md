# Lập danh mục tình huống lỗi cần phát hiện

Một hệ thống có thể xuất ra hàng nghìn metrics, logs và traces, nhưng điều đó không bảo đảm đội vận hành sẽ nhận ra những sự cố quan trọng. Muốn thiết kế cảnh báo có ích, trước hết cần trả lời câu hỏi: **những tình huống nào có thể làm suy giảm trải nghiệm người dùng hoặc đe dọa mục tiêu độ tin cậy của dịch vụ?** Danh mục tình huống lỗi giúp biến câu hỏi này thành một tập hợp có cấu trúc, có chủ sở hữu và có cách phát hiện cụ thể.

Trong module **DEVOPS_ALERTING_STRATEGY**, danh mục này là đầu vào để chọn tín hiệu sức khỏe dịch vụ, liên hệ với SLI/SLO, đặt ngưỡng, phân loại mức độ ảnh hưởng và thiết kế luồng xử lý. Mỗi tình huống cần chỉ ra dấu hiệu có thể quan sát, đội chịu trách nhiệm, hành động khi phát hiện và cách kiểm thử. Danh mục tốt giúp phát hiện sự cố có ý nghĩa với người dùng, đồng thời hạn chế việc tạo cảnh báo cho mọi biến động nhỏ của hạ tầng.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt tình huống lỗi, nguyên nhân gốc, triệu chứng và rule cảnh báo.
2. Lập danh mục tình huống theo hành trình người dùng, ranh giới dịch vụ và dependency.
3. Mô tả mỗi tình huống bằng tác động, tín hiệu phát hiện, mức độ khẩn cấp, owner và hướng xử lý.
4. Đánh giá khoảng trống giữa các tình huống quan trọng và khả năng phát hiện hiện tại.
5. Ưu tiên, kiểm thử và duy trì danh mục khi kiến trúc hoặc hành vi dịch vụ thay đổi.

## 1. Tình huống lỗi là gì?

**Tình huống lỗi (failure scenario)** là một trạng thái hoặc diễn biến có thể xảy ra khiến dịch vụ không đáp ứng kỳ vọng đã xác định. Tình huống được mô tả từ góc nhìn vận hành và tác động, ví dụ: người dùng không thể hoàn tất thanh toán, request hợp lệ mất quá nhiều thời gian, dữ liệu không được xử lý đúng hạn hoặc một vùng triển khai không còn phục vụ được lưu lượng.

Không nên nhầm lẫn bốn khái niệm sau:

- **Tình huống lỗi:** điều gì có thể xảy ra và vì sao điều đó quan trọng. Ví dụ: người dùng không thể hoàn tất checkout.
- **Nguyên nhân (cause):** điều kiện tạo ra tình huống. Ví dụ: database hết connection khả dụng hoặc payment provider timeout.
- **Triệu chứng (symptom):** biểu hiện có thể quan sát. Ví dụ: tỷ lệ checkout thành công giảm, độ trễ tăng hoặc số request timeout tăng.
- **Rule cảnh báo (alert rule):** điều kiện kỹ thuật dùng để đánh giá tín hiệu và quyết định có cần thông báo. Ví dụ: burn rate của SLO vượt mức đã thống nhất trong các cửa sổ thời gian liên tiếp.

Một nguyên nhân có thể tạo ra nhiều triệu chứng; một triệu chứng cũng có thể đến từ nhiều nguyên nhân. Ví dụ, checkout chậm có thể do database, payment provider, một lần triển khai mới hoặc saturation ở worker. Vì vậy, danh mục tình huống không nên chỉ liệt kê tên lỗi kỹ thuật hoặc tên rule. Nó cần mô tả điều người dùng và đội vận hành cần nhận biết.

Danh mục cũng không phải danh sách mọi lỗi có thể tưởng tượng. Hãy ưu tiên các tình huống có tác động đáng kể, có khả năng xảy ra, cần phản hồi trong một khoảng thời gian xác định hoặc có thể gây mất dữ liệu, vi phạm cam kết và gián đoạn vận hành.

## 2. Bắt đầu từ hành trình người dùng và chức năng quan trọng

Tình huống lỗi nên xuất phát từ khả năng mà dịch vụ cung cấp. Bắt đầu bằng cách mô tả các hành trình hoặc chức năng người dùng cần hoàn tất, chẳng hạn:

- Đăng nhập và xác thực.
- Tìm kiếm và xem thông tin sản phẩm.
- Tạo đơn hàng và hoàn tất thanh toán.
- Nhận xác nhận và theo dõi trạng thái đơn.
- Tra cứu dữ liệu hoặc tải báo cáo.

Với từng hành trình, xác định điều kiện được coi là thành công: request hợp lệ hoàn tất, kết quả đúng, thời gian phản hồi nằm trong giới hạn và dữ liệu cần thiết có sẵn. Những điều kiện này tạo cơ sở cho SLI và SLO. Sau đó, đặt câu hỏi điều gì có thể khiến hành trình thất bại, chậm, sai hoặc chỉ hoạt động ở một phần hệ thống.

Ví dụ với checkout:

1. Người dùng gửi yêu cầu tạo đơn nhưng API trả lỗi hoặc timeout.
2. Đơn được tạo nhưng bước thanh toán không hoàn tất.
3. Thanh toán thành công nhưng trạng thái đơn không được cập nhật.
4. Một vùng triển khai gặp lỗi khiến một nhóm người dùng không thể checkout.
5. Request vẫn thành công nhưng độ trễ tăng đến mức người dùng bỏ cuộc.

Những tình huống này có tác động khác nhau và cần tín hiệu khác nhau. Một dashboard chỉ theo dõi CPU có thể không phát hiện trường hợp thanh toán thành công nhưng trạng thái đơn không đồng bộ. Bắt đầu từ hành trình giúp tránh bỏ sót lỗi nghiệp vụ mà chỉ số hạ tầng không thể hiện.

## 3. Nhóm tình huống theo loại suy giảm

Sau khi xác định chức năng quan trọng, hãy phân loại tình huống để kiểm tra độ bao phủ. Các nhóm dưới đây là khung gợi ý; một tình huống có thể thuộc nhiều nhóm.

| Nhóm tình huống | Điều cần phát hiện | Ví dụ tín hiệu |
|---|---|---|
| **Availability** | Dịch vụ hoặc chức năng không thể phục vụ request hợp lệ | Tỷ lệ request thành công giảm, health check thất bại, endpoint không phản hồi |
| **Latency** | Dịch vụ vẫn phản hồi nhưng chậm hơn mức người dùng chấp nhận | p95/p99 tăng, timeout tăng, thời gian hoàn tất hành trình kéo dài |
| **Errors/correctness** | Request lỗi hoặc kết quả không đúng | Tỷ lệ 5xx, lỗi nghiệp vụ bất thường, giao dịch thiếu trạng thái hoặc dữ liệu sai lệch |
| **Traffic/load** | Lưu lượng thay đổi đột ngột hoặc vượt năng lực dự kiến | Request tăng/giảm bất thường, số phiên hoạt động thay đổi mạnh |
| **Saturation/capacity** | Tài nguyên hoặc giới hạn xử lý tiến gần mức cạn | CPU, bộ nhớ, connection pool, thread pool hoặc dung lượng đĩa gần giới hạn |
| **Queue/async processing** | Công việc tích lũy, xử lý trễ hoặc consumer ngừng hoạt động | Queue depth tăng, tuổi message lâu nhất tăng, consumer lag tăng |
| **Dependency** | Thành phần bên ngoài hoặc dùng chung không đáp ứng | Timeout, tỷ lệ lỗi theo dependency, circuit breaker mở |
| **Data freshness/integrity** | Dữ liệu đến muộn, thiếu, trùng hoặc không nhất quán | Độ trễ pipeline, số bản ghi lệch đối soát, watermark không tiến triển |
| **Regional/deployment** | Sự cố chỉ ảnh hưởng một vùng, phiên bản hoặc nhóm người dùng | Error rate phân tách theo region, version, zone hoặc release |
| **Operational/configuration** | Thay đổi cấu hình, chứng chỉ hoặc lịch tác vụ gây rủi ro | Chứng chỉ sắp hết hạn, cron job bỏ lỡ, cấu hình không đồng nhất |

Phân loại này giúp nhóm nhìn thấy các dạng suy giảm khác nhau. Tuy nhiên, không nên biến từng dòng trong bảng thành một page mặc định. Hãy đánh giá liệu tình huống có ảnh hưởng đến người dùng, SLO, dữ liệu hoặc khả năng vận hành và liệu có hành động kịp thời nào cần thực hiện hay không.

## 4. Quy trình lập danh mục tình huống lỗi

### Bước 1: Xác định phạm vi và ranh giới

Ghi rõ service, môi trường, chức năng chính, vùng triển khai và dependency quan trọng. Dùng service catalog và sơ đồ kiến trúc đang được duy trì để xác định đội sở hữu từng phần. Với dependency bên ngoài, ghi nhận kênh hỗ trợ và giới hạn quan sát được.

### Bước 2: Liệt kê kết quả người dùng cần nhận

Mô tả hành trình quan trọng dưới dạng điều kiện có thể xác minh. Ví dụ: “một giao dịch checkout hợp lệ được xác nhận trong vòng hai giây” cụ thể hơn “checkout phải nhanh”. Điều kiện này có thể được chuyển thành SLI về tỷ lệ thành công và độ trễ.

### Bước 3: Tìm các cách hành trình có thể thất bại

Với từng hành trình, đặt câu hỏi:

- Chức năng có thể ngừng hoạt động hoàn toàn không?
- Chức năng có thể chậm, lỗi từng phần hoặc chỉ lỗi ở một nhóm người dùng không?
- Kết quả có thể sai, thiếu hoặc cập nhật không đồng bộ không?
- Có dependency nào làm gián đoạn hành trình không?
- Hệ thống có thể tích lũy công việc hoặc cạn tài nguyên trước khi lỗi xuất hiện không?
- Có thay đổi triển khai, cấu hình, chứng chỉ hoặc tác vụ định kỳ nào có thể làm suy giảm dịch vụ không?

Kết hợp lịch sử sự cố, ticket hỗ trợ, postmortem, thay đổi kiến trúc và hiểu biết của đội trực để bổ sung tình huống thực tế. Dữ liệu lịch sử giúp nhận biết các lỗi đã từng xảy ra; phân tích kiến trúc và dependency giúp nhận biết các lỗi chưa từng xuất hiện.

### Bước 4: Mô tả triệu chứng và bằng chứng phát hiện

Với mỗi tình huống, chỉ ra tín hiệu trực tiếp hoặc gián tiếp có thể quan sát. Ưu tiên SLI phản ánh kết quả người dùng; bổ sung metrics, logs, traces hoặc synthetic checks để khoanh vùng. Xác định tín hiệu được phân tách theo service, region, version hoặc dependency như thế nào.

Nếu không có tín hiệu đáng tin cậy, ghi nhận đó là khoảng trống quan sát cần khắc phục. Không nên giả định rằng một log đơn lẻ hoặc một health check nội bộ luôn đại diện cho toàn bộ trải nghiệm người dùng.

### Bước 5: Đánh giá mức độ ảnh hưởng và thời gian phản hồi

Ước lượng phạm vi người dùng, chức năng bị ảnh hưởng, thời gian có thể chờ và hậu quả nếu không xử lý. Xem xét tốc độ tiêu thụ error budget khi có SLO. Một tình huống cần phản hồi ngay có thể tạo page; tình huống cần xử lý trong giờ làm việc có thể tạo ticket; xu hướng chỉ cần theo dõi có thể nằm trên dashboard.

### Bước 6: Gắn owner và hành động

Gán owner team, lịch trực hoặc nhóm nhận ticket, runbook và đường chuyển cấp. Hành động cần mô tả được việc người nhận sẽ làm để xác minh, giảm thiểu hoặc khôi phục. Nếu chưa biết ai xử lý hoặc không có hành động phù hợp, chưa nên coi tình huống đó là một page sẵn sàng vận hành.

### Bước 7: Kiểm thử và rà soát độ bao phủ

Thử điều kiện phát hiện trong môi trường an toàn, xác nhận tín hiệu xuất hiện, rule kích hoạt, thông báo đến đúng nơi và runbook hữu ích. Sau đó so sánh danh mục với các hành trình quan trọng để phát hiện tình huống chưa có tín hiệu, tín hiệu chưa có owner hoặc cảnh báo không có hành động.

## 5. Cấu trúc một mục trong danh mục

Một mục nên đủ chi tiết để người khác có thể hiểu, triển khai và kiểm tra mà không phải hỏi lại tác giả. Có thể sử dụng các trường sau:

| Trường | Nội dung cần ghi |
|---|---|
| `scenario_id` | Mã ổn định để tham chiếu trong review và postmortem |
| `service` / `journey` | Dịch vụ và hành trình hoặc chức năng chịu ảnh hưởng |
| `failure_mode` | Cách dịch vụ có thể suy giảm hoặc thất bại |
| `user_impact` | Người dùng thấy gì, phạm vi và hậu quả ra sao |
| `possible_causes` | Các nguyên nhân có thể; không xem đây là kết luận trước khi điều tra |
| `detection_signals` | SLI, metric, log, trace, synthetic check hoặc đối soát dùng để phát hiện |
| `detection_condition` | Điều kiện, cửa sổ thời gian hoặc xu hướng cần đánh giá |
| `severity` / `response_target` | Mức khẩn cấp và thời gian phản hồi mong muốn theo chính sách tổ chức |
| `owner_team` / `route` | Đội sở hữu, lịch trực hoặc nơi nhận thông báo |
| `runbook` | Hướng dẫn xác minh, giảm thiểu, khôi phục và chuyển cấp |
| `grouping_key` / `inhibition` | Cách gom sự kiện và quan hệ cảnh báo phụ thuộc nếu có |
| `validation` | Cách mô phỏng hoặc kiểm tra đường truyền cảnh báo |
| `review_date` / `status` | Thời điểm rà soát và trạng thái như proposed, active, needs-work hoặc retired |

Ví dụ một mục danh mục ở dạng YAML:

```yaml
scenario_id: CHECKOUT-AVAIL-01
service: checkout
journey: complete-purchase
failure_mode: checkout_requests_fail_across_multiple_regions
user_impact: "Người dùng không thể hoàn tất giao dịch"
possible_causes:
  - payment_provider_timeout
  - database_connection_exhaustion
  - faulty_release
detection_signals:
  - checkout_success_ratio
  - checkout_request_error_ratio
  - payment_provider_timeout_ratio
detection_condition: "Đánh giá theo SLO và cửa sổ burn-rate đã được phê duyệt"
severity: page
owner_team: commerce-platform
route: checkout-on-call
runbook: "<checkout-runbook-reference>"
grouping_key:
  - service
  - environment
  - region
validation: "Tạo lỗi có kiểm soát ở môi trường thử nghiệm và xác nhận page tới đúng lịch trực"
status: proposed
```

Đây là ví dụ cấu trúc, không phải cấu hình sẵn sàng triển khai. Các ngưỡng cụ thể, route và liên kết cần được thay bằng chính sách và tài nguyên thực tế của tổ chức. Một tình huống có thể cần nhiều rule để nhận biết nhiều biểu hiện, nhưng các rule đó nên cùng tham chiếu về một mục danh mục để tránh mất ngữ cảnh.

## 6. Ví dụ danh mục cho dịch vụ checkout

Bảng sau minh họa cách chuyển các hành trình thành tình huống có thể phát hiện. Các điều kiện định lượng cần được đội sở hữu hiệu chỉnh theo SLO, lưu lượng và hành vi bình thường.

| ID | Tình huống | Tín hiệu chính | Hướng phản hồi |
|---|---|---|---|
| `CHK-01` | Checkout không thể phục vụ request hợp lệ trên diện rộng | Tỷ lệ thành công giảm, 5xx tăng, synthetic checkout thất bại | Page đội checkout; kiểm tra SLO, release và dependency |
| `CHK-02` | Checkout chậm khiến hành trình vượt thời gian mục tiêu | p95/p99 và tỷ lệ timeout tăng | Page nếu tác động SLO nghiêm trọng; xem trace theo vùng và bước xử lý |
| `CHK-03` | Payment provider không phản hồi | Timeout và lỗi theo dependency tăng, circuit breaker mở | Kiểm tra trạng thái provider, áp dụng fallback được phê duyệt và liên hệ dependency owner |
| `CHK-04` | Đơn hàng được tạo nhưng trạng thái thanh toán không đồng bộ | Tỷ lệ giao dịch chờ quá lâu, số bản ghi đối soát lệch tăng | Tạo cảnh báo/ticket theo mức độ; kiểm tra queue, consumer và quy trình đối soát |
| `CHK-05` | Queue xử lý xác nhận đơn tích lũy | Queue depth, tuổi message và consumer lag tăng | Cảnh báo trước khi đạt giới hạn; kiểm tra worker, throughput và dependency |
| `CHK-06` | Chỉ một region hoặc phiên bản bị lỗi | Error rate phân tách theo region/version, chênh lệch giữa các nhóm | Route đội checkout; cân nhắc rollback hoặc chuyển lưu lượng theo runbook |
| `CHK-07` | Database tiến gần giới hạn connection | Pool usage, connection wait và query latency tăng | Ticket hoặc page tùy tốc độ cạn và ảnh hưởng; phối hợp database owner |
| `CHK-08` | Tác vụ đối soát không chạy đúng lịch | Job completion trễ, watermark đứng yên, số bản ghi chưa đối soát tăng | Route đội sở hữu tác vụ; chạy quy trình khôi phục hoặc đối soát theo runbook |

Các tình huống trên không nhất thiết tương ứng một-một với tám cảnh báo khẩn. Ví dụ, database connection tăng có thể là tín hiệu sớm cần ticket; nếu nó đã làm checkout thất bại trên diện rộng thì cảnh báo SLO của checkout mới là tín hiệu cần page. Cảnh báo về queue hoặc tác vụ đối soát cần được phân loại theo thời gian dữ liệu có thể chờ và hậu quả của việc xử lý trễ.

## 7. Ưu tiên tình huống và chọn cách phát hiện

Không phải mọi tình huống đều cần được triển khai cùng lúc. Có thể ưu tiên bằng cách đánh giá các yếu tố:

- **Mức độ ảnh hưởng:** số người dùng, chức năng quan trọng, dữ liệu hoặc cam kết bị tác động.
- **Khả năng xảy ra:** tần suất lịch sử, độ phức tạp và mức phụ thuộc vào thành phần dễ lỗi.
- **Khả năng phát hiện hiện tại:** đã có tín hiệu đáng tin cậy hay vẫn phụ thuộc vào báo cáo thủ công.
- **Thời gian phát hiện cần thiết:** sự cố có thể chờ bao lâu trước khi hậu quả tăng đáng kể.
- **Khả năng hành động:** có người trực, runbook và biện pháp giảm thiểu khả thi hay không.

Một cách phân loại thực tế:

| Cách xử lý | Khi nào phù hợp | Ví dụ |
|---|---|---|
| **Page** | Tác động nghiêm trọng hoặc SLO bị tiêu thụ nhanh; cần người phản hồi ngay | Checkout thất bại trên diện rộng |
| **Ticket / notify** | Có rủi ro cần xử lý nhưng chưa cần đánh thức người trực | Dung lượng tăng đều và dự kiến chạm ngưỡng trong giờ làm việc |
| **Dashboard** | Cần theo dõi xu hướng hoặc phục vụ điều tra, chưa có hành động tức thời | CPU tăng ngắn hạn trong tác vụ batch nhưng dịch vụ vẫn đáp ứng SLO |
| **Synthetic check / scheduled validation** | Cần xác nhận hành trình hoặc tác vụ định kỳ hoạt động đúng | Kiểm tra đăng nhập và checkout theo lịch |

Hãy tránh chỉ dựa vào mức sử dụng CPU, bộ nhớ hoặc số lượng log để quyết định mức khẩn cấp. Một dịch vụ có thể dùng CPU cao nhưng vẫn phục vụ tốt; ngược lại, một lỗi nghiệp vụ nhỏ về số lượng có thể ảnh hưởng nghiêm trọng tới một nhóm khách hàng quan trọng. SLI/SLO và tác động người dùng cần định hướng quyết định.

## 8. Kiểm tra khoảng trống phát hiện

Sau khi lập danh mục, hãy tạo một ma trận đơn giản giữa hành trình quan trọng, tình huống lỗi và khả năng phát hiện:

| Hành trình / chức năng | Tình huống quan trọng | Có tín hiệu? | Có owner và route? | Có runbook và test? |
|---|---|---|---|---|
| Checkout | Tỷ lệ giao dịch thất bại tăng | Có / Chưa | Có / Chưa | Có / Chưa |
| Checkout | Thanh toán thành công nhưng đơn chưa cập nhật | Có / Chưa | Có / Chưa | Có / Chưa |
| Checkout | Một region bị suy giảm | Có / Chưa | Có / Chưa | Có / Chưa |
| Xác nhận đơn | Queue bị tồn đọng | Có / Chưa | Có / Chưa | Có / Chưa |

Ma trận giúp chỉ ra ba loại khoảng trống:

1. **Khoảng trống tín hiệu:** tình huống quan trọng chưa có telemetry hoặc tín hiệu không phản ánh đúng kết quả người dùng.
2. **Khoảng trống vận hành:** có tín hiệu nhưng chưa có owner, route, lịch trực hoặc runbook.
3. **Khoảng trống xác minh:** đã có rule và quy trình nhưng chưa kiểm thử để chứng minh cảnh báo đến đúng người và hành động được.

Đừng đánh dấu “đã được bao phủ” chỉ vì có một dashboard hoặc rule gần giống. Hãy xác minh tín hiệu có phân biệt đúng service, region, version và hành trình; đồng thời kiểm tra tình huống có thể bị che bởi grouping hoặc inhibition không.

## 9. Duy trì danh mục theo vòng đời dịch vụ

Danh mục tình huống cần thay đổi khi dịch vụ thay đổi. Thêm mục rà soát vào các hoạt động sau:

- Thiết kế một hành trình hoặc dependency mới.
- Triển khai một region, phiên bản hoặc kiến trúc xử lý mới.
- Thay đổi SLI/SLO hoặc cam kết với người dùng.
- Sau sự cố, postmortem hoặc báo cáo hỗ trợ cho thấy một tình huống chưa được phát hiện.
- Khi rule bị loại bỏ, thay ngưỡng, đổi owner hoặc thay đổi cách grouping/inhibition.
- Khi một dịch vụ hoặc dependency chuyển sang trạng thái ngừng hỗ trợ.

Mỗi mục cần có người chịu trách nhiệm cập nhật và trạng thái rõ ràng. Các mục `proposed` chưa được kiểm thử không nên được xem như đã có khả năng phát hiện. Các mục `needs-work` cần ghi rõ khoảng trống và người xử lý. Khi một tình huống không còn phù hợp, lưu dấu vết quyết định retire để tránh khôi phục nhầm một cảnh báo cũ.

Sau mỗi sự cố, hãy hỏi: tình huống này đã nằm trong danh mục chưa? Tín hiệu có phát hiện đủ sớm không? Có cảnh báo nào quá nhiễu hoặc bị inhibition sai không? Ai đã nhận và có hành động nào khả thi? Câu trả lời giúp cập nhật cả danh mục lẫn rule, runbook và kiểm thử.

## 10. Checklist trước khi coi danh mục là sẵn sàng

Với từng tình huống quan trọng, xác nhận:

1. Tình huống được mô tả từ hành trình hoặc chức năng có ý nghĩa với người dùng chưa?
2. Tác động và phạm vi ảnh hưởng có thể giải thích rõ không?
3. Đã phân biệt tình huống, nguyên nhân, triệu chứng và rule cảnh báo chưa?
4. Tín hiệu phát hiện có đáng tin cậy và có đủ phân tách theo service, region hoặc version không?
5. Điều kiện phát hiện có xét SLI/SLO, thời gian duy trì và mức độ khẩn cấp không?
6. Owner, route, lịch trực, runbook và đường chuyển cấp đã được xác định chưa?
7. Grouping và inhibition có giữ lại tín hiệu của các ảnh hưởng độc lập không?
8. Đã kiểm thử từ tín hiệu đến thông báo và xác nhận người nhận có thể hành động chưa?
9. Có người chịu trách nhiệm rà soát danh mục khi dịch vụ hoặc dependency thay đổi không?

Nếu chưa biết tình huống nào cần phát hiện, nhóm khó đánh giá được rule hiện tại có đủ hay đang tạo quá nhiều cảnh báo. Một danh mục được duy trì tốt giúp tập trung công sức vào các dạng suy giảm quan trọng, làm rõ khoảng trống quan sát và tạo nền tảng cho chiến lược cảnh báo có thể hành động.

## Kết luận

Danh mục tình huống lỗi mô tả những cách dịch vụ có thể thất bại hoặc suy giảm, bắt đầu từ hành trình người dùng và mục tiêu độ tin cậy. Mỗi mục liên kết tác động, nguyên nhân có thể, triệu chứng, tín hiệu phát hiện, mức độ khẩn cấp, owner, route, runbook và cách kiểm thử. Khi được ưu tiên theo ảnh hưởng và duy trì cùng vòng đời dịch vụ, danh mục giúp đội vận hành biết điều gì cần phát hiện, phát hiện bằng bằng chứng nào và ai cần hành động khi cảnh báo xuất hiện.
