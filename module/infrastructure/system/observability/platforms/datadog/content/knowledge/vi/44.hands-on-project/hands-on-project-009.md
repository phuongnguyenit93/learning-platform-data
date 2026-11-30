# Xây SLO, burn-rate alert và diễn tập incident

Bài thực hành xây SLO cho một API lab, tạo cảnh báo theo tốc độ tiêu thụ ngân sách lỗi và diễn tập từ phát hiện tới phục hồi. Mục tiêu là nối trải nghiệm người dùng với phép đo, cảnh báo có hành động và bằng chứng điều tra.

Một monitor chuyển ALERT chưa chứng minh SLO đúng. Monitor trở lại OK cũng không xóa lỗi đã xảy ra. Bạn cần hiểu tập request được đo, ý nghĩa burn rate và các mốc phản ứng.

Bài dùng SLO theo số request. Không quy đổi tỷ lệ request lỗi thành phút downtime khi chưa có giả định và mô hình phù hợp.

## 1. Kết quả và phạm vi lab

Bạn cần hoàn thành hợp đồng SLI, SLO có owner, metrics đã đối chiếu, burn-rate alert dài–ngắn, runbook, kịch bản lỗi hữu hạn và báo cáo diễn tập.

Kiến trúc:

    Load generator lab
      → điểm quan sát request
        → checkout-api
          → dependency thử có công tắc lỗi

    Telemetry → Datadog metrics/SLO/monitor
    Logs và traces → bằng chứng điều tra

Danh tính:

    env:lab
    service:checkout-api
    team:commerce
    Route: GET /checkout
    SLO: checkout-availability-lab

Chỉ traffic lab được phép chịu lỗi. Không dùng endpoint production hoặc tuyến page thật để kiểm tra cấu hình mới.

Ghi phiên bản ứng dụng, Agent/SDK, nguồn metrics và dependency. Cách tắt lỗi phải hoạt động độc lập với endpoint đang thử, có người chịu trách nhiệm và điều kiện dừng.

Nếu có Datadog Incident Management, dùng incident lab theo routing đã thống nhất. Nếu không, dùng hồ sơ tương đương và ghi rõ giới hạn.

## 2. Viết hợp đồng SLI trước khi tạo SLO

| Thành phần | Quy định lab |
| --- | --- |
| Eligible request | Request hợp lệ tới /checkout trong scope lab |
| Good | Kết quả thành công theo hợp đồng API |
| Bad | Eligible request kết thúc lỗi dịch vụ hoặc timeout được nguồn đo ghi nhận |
| Excluded | Health check và request ngoài hợp đồng, định nghĩa trước |
| Boundary | Góc nhìn điểm quan sát request đã chọn |
| Đơn vị | Một outcome cuối cho mỗi eligible request attempt |
| Owner | commerce |

Trong lab, thành công có thể là HTTP 200. Không áp một quy tắc phân loại 4xx/3xx cho mọi API; phải căn cứ hợp đồng nghiệp vụ.

Không loại request lỗi khỏi mẫu số sau khi thấy sự cố. Nếu một attempt thuộc eligible, thất bại của nó là phần cần đo.

Retry nội bộ khác attempt người dùng thấy. Ghi boundary để không đếm nhiều lần một trải nghiệm hoặc bỏ mất các lần thử thất bại có ảnh hưởng.

Availability và latency là hai mục tiêu khác nhau. Bài chính đo availability; nhánh mở rộng ở cuối xử lý latency.

## 3. Chọn nguồn nhìn được thất bại

Nếu chỉ đếm sau khi handler trả thành công, crash hoặc timeout trước đó có thể biến mất. Nguồn đo cần quan sát outcome cuối của tập request.

Có thể dùng gateway/access telemetry hoặc nguồn phù hợp. Trong lab, load generator cung cấp đối chứng cho lỗi và timeout.

Mã giả:

    Khi eligible request có outcome cuối:
        nếu success theo hợp đồng:
            phát count với sli_outcome:good
        ngược lại:
            phát count với sli_outcome:bad

    Mỗi attempt chỉ phân loại một lần.

Metric minh họa:

    lab.checkout.sli
    Tags: env, service, sli_outcome
    Count: 1 cho mỗi outcome
    sli_outcome: good hoặc bad

Không thêm request ID hoặc Trace ID vào metric tags. Chi tiết nằm trong logs/traces; SLI giữ dimension tổng hợp.

Nguồn đo cũng có thể lỗi. Cần theo dõi freshness và traffic; không nhận metric không đồng nghĩa mọi request tốt.

## 4. Đối chiếu good/bad bằng tập nhỏ

Tạo một tập outcome biết trước, ví dụ 100 eligible requests: 98 success, một lỗi dịch vụ và một timeout.

    Good = 98
    Bad = 2
    Total = 100
    SLI = 98 / 100 = 98%

Xác minh health checks không đi nhầm vào tập và timeout không bị bỏ khỏi mẫu số.

Tìm metric không filter rồi thêm env/service/outcome. Kiểm tra type và cách chuẩn hóa của đường gửi. Rate tại một điểm không phải tổng event của cả cửa sổ.

Dùng cửa sổ hoàn chỉnh và chờ đủ độ trễ. Nếu counts không khớp, sửa nguồn đo trước khi xây SLO.

Ghi riêng lỗi ứng dụng và lỗi telemetry. Chúng có thể cùng ảnh hưởng khả năng đánh giá nhưng cần được chẩn đoán khác nhau.

## 5. Tạo metric-based SLO trong Datadog

Metric-based SLO dùng counts good/bad để tính good chia tổng eligible. Tài liệu tạo mới hiện hành dùng good và bad queries; định nghĩa total-query cũ là legacy. Metric cần type phù hợp như COUNT hoặc RATE. [Metric-based SLOs](https://docs.datadoghq.com/service_level_objectives/metric/)

Query nguồn minh họa:

    Good:
    sum:lab.checkout.sli{env:lab,service:checkout-api,sli_outcome:good}

    Bad:
    sum:lab.checkout.sli{env:lab,service:checkout-api,sli_outcome:bad}

Kiểm tra preview và dữ liệu thực nhận. Hai tập phải không chồng lấp và phủ hết outcomes eligible.

Cấu hình mục tiêu:

    Tên: Checkout availability — lab
    Target: 99,9%
    Rolling window: 30 ngày
    Owner: commerce
    Scope: env lab, service checkout-api
    Mô tả: boundary, eligible/good/bad/exclusions
    Tags: env:lab, service:checkout-api, team:commerce

Datadog hỗ trợ target và rolling window cùng trạng thái/error budget. Giữ đúng scope và kỳ khi xem kết quả. [Service Level Objectives](https://docs.datadoghq.com/service_level_objectives/)

99,9% là mục tiêu minh họa để luyện phép tính, không phải khuyến nghị cho mọi service hoặc cam kết SLA.

## 6. Tính ngân sách lỗi theo cùng đơn vị

    S = 0,999
    Allowed bad fraction = 1 - S = 0,001
    SLI = Good / (Good + Bad)
    Observed bad fraction = Bad / (Good + Bad)

Với 100.000 eligible requests:

    Allowed bad = 100.000 × 0,001 = 100 requests

    Nếu Bad = 40:
        Used budget = 40 / 100 = 40%
        Remaining = 60%

Đây là phép tính theo counts của cửa sổ đang xét. Trong rolling window, tổng request và lỗi thay đổi khi dữ liệu mới vào và cũ rời đi.

Nếu Bad=150 với tổng 100.000, ngân sách dùng là 150%, còn lại -50%. Không ép số âm thành zero để che phần vượt.

SLO request không tự cho biết số phút downtime. Traffic không đều và đơn vị đo khác nhau; chỉ dùng phép tính thời gian khi hợp đồng SLI thực sự dựa trên thời gian.

## 7. Burn rate đo tốc độ, không phải tổng đã tiêu

    B_w = Bad_fraction_in_window_w / (1 - S)

Với target 99,9%:

| Bad fraction trong cửa sổ | Burn rate |
| --- | ---: |
| 0,05% | 0,5 |
| 0,1% | 1 |
| 1% | 10 |
| 1,44% | 14,4 |
| 20% | 200 |

B=200 không có nghĩa đã dùng 200% ngân sách tháng ngay lúc ấy. Nó mô tả tốc độ tương đối trong cửa sổ.

Với các giả định về traffic và tốc độ tiếp diễn, T/B giúp hình dung thời gian tiêu ngân sách của kỳ T. Không dùng nó như dự báo chắc chắn cho budget còn lại thực tế.

Đọc burn cùng request counts và window. Service ít traffic có thể có burn rất cao từ một số ít failures.

## 8. Dùng cặp cửa sổ dài và ngắn

Logic một cặp:

    B_long > threshold AND B_short > threshold

Long window giúp xác nhận ảnh hưởng đủ đáng kể; short window kiểm tra lỗi còn đang diễn ra. Không thay AND bằng OR trong cùng cặp rồi kỳ vọng cùng hành vi.

Cách nhiều cửa sổ/nhiều burn rate cân bằng phát hiện, nhiễu và thời gian phục hồi cảnh báo; tham số cần phù hợp traffic và cách đội phản ứng. [Google SRE: Alerting on SLOs](https://sre.google/workbook/alerting-on-slos/)

Cặp tham chiếu cho target 30 ngày:

| Phản ứng lab | Long | Short | Threshold |
| --- | --- | --- | ---: |
| Nhanh | 1 giờ | 5 phút | 14,4 |
| Chậm kéo dài | 6 giờ | 30 phút | 6 |

Bài yêu cầu kiểm chứng cặp nhanh. Cặp 6 giờ chỉ được đánh dấu kiểm chứng thực khi có cửa sổ và dữ liệu đủ dài.

Hai monitor có thể cùng mô tả một nguyên nhân. Routing/runbook cần giữ ngữ cảnh chung để tránh hai cuộc xử lý độc lập.

## 9. Đọc phần ngân sách lý thuyết của ngưỡng

Với traffic đều và giả định phù hợp:

    Theoretical budget fraction ≈ B × Long_window / SLO_window

    14,4 × 1 giờ / 720 giờ = 2%
    6 × 6 giờ / 720 giờ = 5%

Với request-based SLO và traffic biến động, budget thực dùng phải đối chiếu counts. Không coi tỷ lệ theo thời gian này chính xác với mọi phân bố request.

Ngưỡng kỳ 30 ngày không được giữ nguyên rồi giải thích theo budget kỳ 7 ngày. Target, horizon và tham số alert phải đọc cùng nhau.

Budget consumed trả lời đã dùng bao nhiêu; burn rate trả lời đang dùng nhanh thế nào.

## 10. Tạo burn-rate alert

Datadog có burn-rate alert theo long/short windows. Query minh họa dưới đây dùng SLO ID lab thật và target phù hợp. [Burn Rate Alerts](https://docs.datadoghq.com/service_level_objectives/burn_rate/)

    burn_rate("<LAB_SLO_ID>").over("30d").long_window("1h").short_window("5m") > 14.4

Kiểm tra preview/configuration:

    Đúng SLO ID và target 30d
    Scope tổng hoặc group đã chọn
    Long 1h, short 5m, threshold 14,4
    Dữ liệu lịch sử hợp lệ
    Owner và runbook
    Tuyến notification thử
    Missing-data/evaluation theo loại monitor

Tên giống nhau không đủ xác minh SLO. Không cấu hình nhầm tài nguyên production.

Error-budget alert theo phần trăm đã tiêu khác burn-rate alert theo tốc độ. Có thể thêm một mức review budget nhưng nó không thay phần diễn tập burn windows. [Error Budget Alerts](https://docs.datadoghq.com/service_level_objectives/error_budget/)

## 11. Thông báo cần chứa bước tiếp theo

Mẫu:

    [LAB] Checkout SLO fast burn
    SLO: <link>, 99,9%/30d
    Scope: env lab, service checkout-api
    Long/short: 1h/5m
    Burn values: giá trị được monitor hỗ trợ
    Owner: commerce

    1. Xác minh counts, freshness và scope.
    2. So traffic/errors/latency với deploy.
    3. Chọn trace/log lỗi mẫu.
    4. Kiểm tra dependency và fault lab.
    5. Giảm tác động theo runbook.
    6. Xác minh request mới và lỗi đã dừng.

    Runbook: <link lab>

SLO alert có notification variables cho short/long window burn rate. Dùng đúng biến được hỗ trợ, không để placeholder tự nghĩ ra trong thông báo thật. [SLO Alerts](https://docs.datadoghq.com/monitors/types/slo/)

Không đưa token hoặc payload vào thông báo. Kiểm tra tuyến thử và automation có thể phát sinh trước khi diễn tập.

## 12. Chuẩn bị vai trò và kịch bản

| Vai trò | Trách nhiệm |
| --- | --- |
| Điều phối | Scope, thời gian, điều kiện dừng |
| Người trực | Nhận cảnh báo, triage, giảm tác động |
| Người tạo lỗi | Bật/tắt fault theo kế hoạch |
| Người ghi nhận | Timeline và bằng chứng |

Có thể kiêm vai trong lab nhỏ nhưng phải rõ ai tắt lỗi khi người trực đang điều tra.

Kịch bản:

    Dependency lab lỗi cho 20% eligible requests.
    Chỉ checkout-api env lab chịu ảnh hưởng.
    Traffic ổn định, hữu hạn và đã kiểm tra tài nguyên.
    Fault tối đa 10 phút hoặc ngắn hơn theo điều kiện dừng.
    Công tắc độc lập đưa dependency về baseline.
    Load generator và telemetry cùng làm bằng chứng.

Dừng nếu phạm vi lan rộng, tài nguyên vượt ngưỡng, không thể tắt fault hoặc ảnh hưởng hệ thống ngoài lab.

20% là lỗi mạnh dùng cho phép thử nhanh, không phải mức được phép tạo trên người dùng thật.

## 13. Dự đoán alert trước khi chạy

Chuẩn bị baseline hợp lệ đủ long window, ví dụ ít nhất một giờ traffic ổn định trước phép thử 1h/5m. Không cần chờ hết 30 ngày để bắt đầu quan sát, nhưng SLO mới không tự có lịch sử cho mọi kết luận.

Với traffic đều, baseline gần không lỗi và fault 20%, sau d phút:

    Long bad fraction ≈ 0,20 × d / 60
    Long burn ≈ (0,20 × d / 60) / 0,001

    Vượt 14,4 khi:
    d > 14,4 × 0,001 × 60 / 0,20
    d > 4,32 phút

Short window cũng phải vượt threshold. Đây là mô hình trước khi cộng nhịp metrics, flush, evaluation, dữ liệu trễ và phân bố lỗi thực.

Một đợt 2% lỗi vài phút có thể làm short burn cao nhưng long burn chưa đủ. Nếu không trigger, giải thích theo counts/windows; không hạ threshold sau thử chỉ để chụp ALERT.

## 14. Chạy baseline rồi diễn tập

Trước fault:

1. Load generator xác nhận outcomes.
2. Good+bad khớp eligible requests.
3. Scope/freshness đúng.
4. Monitor đã có dữ liệu đánh giá.
5. Logs/traces mẫu dùng được.
6. Cách tắt lỗi và tuyến thông báo đã rõ.

Trong fault, ghi thời điểm bắt đầu, counts, traffic và hai burn windows. Ghi monitor detect, notification nhận và người trực nhận việc riêng.

Không coi thấy ALERT là đã nhận notification. Không dừng traffic ngay khi có alert nếu mục tiêu là kiểm tra recovery với good events mới.

Nếu telemetry mất, dùng đối chứng và đánh dấu kết quả chưa chắc chắn; không kéo dài fault vô hạn.

## 15. Triage và giảm tác động

Runbook:

1. Xác nhận scope lab, SLO và counts.
2. Xem errors, latency, traffic và freshness.
3. So route/version/deploy/dependency.
4. Chọn trace lỗi hoặc chậm.
5. Mở logs có correlation IDs.
6. Kiểm tra hypothesis với bằng chứng.
7. Thực hiện biện pháp có thể khôi phục.
8. Theo dõi request mới và burn ngắn.

Không cần chờ root cause đầy đủ để tắt fault lab đã biết. Giảm tác động và điều tra có thể diễn ra song song theo phân công.

Một trace mẫu đặt giả thuyết, chưa chứng minh toàn bộ bad requests cùng nguyên nhân. Dùng counts và thêm bằng chứng phù hợp để xác định phạm vi.

Nếu availability tốt nhưng latency cao, ghi giới hạn SLO hiện tại. Không sửa định nghĩa giữa buổi để hợp thức hóa kết quả.

## 16. Ghi incident hoặc hồ sơ tương đương

Datadog cho phép khai báo incident từ monitor/giao diện, có tiêu đề, severity và commander; tổ chức có thể cấu hình thêm routing/automation. [Declare an Incident](https://docs.datadoghq.com/incident_response/incident_management/investigate/declare/)

Mẫu lab:

    [DRILL][LAB] Checkout SLO fast burn
    Scope: env lab
    Ảnh hưởng: theo fault plan
    Commander/owner: người được phân công
    Signals: monitor, counts, trace/log mẫu

Nếu automation chưa có phạm vi thử phù hợp, dùng hồ sơ diễn tập đã thống nhất thay thao tác có thể thông báo ngoài dự kiến. Ghi rõ giới hạn này.

Severity theo thang của tổ chức hoặc lab, không có một số severity mang cùng nghĩa ở mọi nơi.

Tách các sự kiện: monitor ALERT, notification nhận, người trực nhận việc, fault tắt và request mới tốt.

## 17. Xác minh phục hồi

    t_fault_end: bỏ lỗi mô phỏng
    t_user_recovery: request mới đạt lại baseline
    t_alert_recovery: monitor về trạng thái phù hợp
    t_verified: hoàn tất kiểm chứng

Sau fault, short burn giảm khi lỗi cũ rời cửa sổ; long burn có thể còn cao. Vì cặp dùng AND, alert có thể phục hồi dù budget đã tiêu vẫn lớn.

Không hứa recovery đúng 5 phút. Thời điểm phụ thuộc lỗi thực, evaluation, data delay và cấu hình.

Kiểm tra traffic còn chạy, good outcomes mới tới, lỗi do fault dừng và telemetry khỏe. Monitor OK do không có dữ liệu chưa phải phục hồi.

Rolling SLO vẫn chứa lỗi đã xảy ra. Không xóa/reset hoặc dùng correction để làm buổi thử trông thành công. Đây là SLO lab, cần giữ bằng chứng.

## 18. Low traffic và mẫu số

Một failure trong rất ít requests có thể tạo burn lớn. Xem counts và tác động thực, không chỉ ratio.

Không có eligible request làm tỷ lệ không xác định theo cách thông thường, không tự là 100% success. Cần traffic/telemetry health và policy rõ.

Nếu thêm điều kiện tối thiểu traffic để giảm nhiễu, ghi đánh đổi: có thể bỏ qua ảnh hưởng nhóm nhỏ. Không âm thầm loại nhóm ít traffic khỏi mục tiêu.

Tổng service cũng có thể che một route/region lỗi. Dùng grouped view hoặc SLO riêng khi cần, nhưng tránh group ngắn hạn vô hạn và quá ít dữ liệu.

## 19. Nhánh mở rộng: SLO latency

Có thể định nghĩa request tốt khi vừa success vừa đáp ứng ngưỡng duration:

    Good = success AND duration đạt ngưỡng
    Bad = eligible - good

Không cộng lỗi HTTP với request chậm nếu hai tập có thể trùng. Chọn classification không chồng lấp hoặc phép đếm threshold phù hợp.

Không dùng p99 của cửa sổ làm tử số requests tốt. SLI request-based cần số events đạt điều kiện, khác việc theo dõi percentile.

Giữ SLO availability và latency có tên/hợp đồng riêng nếu chúng phục vụ hai mục tiêu khác nhau.

## 20. Timeline, postmortem và budget policy

Ghi các mốc:

    Baseline hợp lệ
    Fault bắt đầu
    Monitor phát hiện
    Notification nhận
    Người trực nhận việc
    Incident/hồ sơ mở
    Giả thuyết và hành động giảm tác động
    Request mới phục hồi
    Alert phục hồi
    Kiểm chứng hoàn tất

Tính các khoảng theo boundary rõ; không gom thành một số MTTR không có định nghĩa.

Đối chiếu burn thực với dự đoán. Chênh lệch có thể do traffic, tỷ lệ lỗi, scope hoặc data delay. Giải thích thay vì sửa số báo cáo.

Báo cáo gồm hợp đồng SLI, good/bad queries, đối chiếu counts, SLO/monitor IDs, fault plan, timeline, bad events, budget used, trace/log, recovery, giới hạn và việc theo sau có owner.

Policy budget nên nói đội làm gì khi burn cao/budget thấp: ưu tiên sửa, kiểm tra rollout hoặc điều chỉnh kế hoạch theo thỏa thuận. Không mặc định tự động dừng mọi deploy khi chưa có chính sách.

Không đổi target chỉ để đạt sau thử. Nếu mục tiêu/hợp đồng cần thay, ghi lý do, người quyết định và ảnh hưởng lịch sử.

## 21. Nghiệm thu và tự kiểm tra

| Tiêu chí | Bằng chứng |
| --- | --- |
| SLI | Good/bad đúng tập, không trùng |
| Nguồn | Có timeout/lỗi cần tính, counts đối chứng |
| SLO | Target/window/scope/owner rõ |
| Toán | Không nhầm fraction, phần trăm và budget used |
| Alert | Đúng SLO, AND dài–ngắn, dữ liệu hợp lệ |
| Routing | Tuyến thử xác minh hoặc giới hạn được ghi |
| Drill | Hữu hạn, có điều kiện dừng và tắt lỗi |
| Recovery | Request mới khỏe, monitor được giải thích |
| Bàn giao | Budget/ảnh hưởng, owner/việc theo sau rõ |

Không đánh dấu alert đạt nếu chỉ lưu cấu hình, hoặc notification đạt nếu chỉ nhìn state. Kết thúc load generator, fault/debug và cấu hình tạm theo kế hoạch.

Trả lời:

1. Vì sao good/bad phải loại trừ nhau?
2. Vì sao timeout dễ mất nếu đếm sau handler success?
3. Request SLO có tự cho biết phút downtime không?
4. Burn 200 khác 200% budget used thế nào?
5. Vì sao dùng AND trong một cặp?
6. Khi nào short cao nhưng long chưa cao?
7. Alert recovery có trả lại budget không?
8. No traffic có nghĩa success không?
9. Tổng service có thể che nhóm nhỏ ra sao?
10. Monitor state khác notification thực nhận thế nào?

Bài hoàn tất khi bạn nối được trải nghiệm với counts, counts với burn rate và cảnh báo với phản ứng có kiểm chứng. SLO và incident drill khi đó giúp quyết định vận hành dựa trên bằng chứng.
