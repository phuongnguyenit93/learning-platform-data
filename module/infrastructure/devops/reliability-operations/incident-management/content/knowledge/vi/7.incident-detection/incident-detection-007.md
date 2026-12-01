# Đối chiếu tín hiệu từ nhiều nguồn để giảm nhận định sai

> **Chương:** Phát hiện sự cố  
> **Module:** DEVOPS_INCIDENT_MANAGEMENT  
> **Trọng tâm:** Kết hợp tín hiệu kỹ thuật, kết quả nghiệp vụ và phản ánh từ bên ngoài để **nhận diện đúng tác động của sự cố**, giảm báo động giả và giảm bỏ sót. Bài học kết nối quá trình phát hiện với phân cấp mức độ ảnh hưởng, Incident Command, điều tra, giảm thiểu, truyền thông, xác nhận khôi phục, postmortem không đổ lỗi và cải tiến runbook.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **tín hiệu**, **bằng chứng**, **giả thuyết**, **kết luận đã xác minh** và **quyết định vận hành**.
2. Phân loại mức độ liên quan, độ mới, độ bao phủ, tính độc lập và chất lượng của các nguồn: metrics/SLI, logs, traces, synthetic, RUM, dữ liệu nghiệp vụ, hỗ trợ khách hàng và đối tác.
3. Chuẩn hóa thời điểm, cửa sổ đo, đối tượng, đơn vị, cohort và định nghĩa thành công trước khi so sánh hai nguồn có vẻ mâu thuẫn.
4. Giải thích vì sao “hai dashboard cùng đỏ” chưa chắc là hai bằng chứng độc lập, và “hai dashboard cùng xanh” không chứng minh người dùng đang ổn.
5. Áp dụng quy trình triage dựa trên giả thuyết và bằng chứng, xử lý trường hợp tín hiệu bất đồng, mất telemetry hoặc ít lưu lượng mà không bỏ qua rủi ro nghiêm trọng.
6. Viết tóm tắt tác động và quyết định escalation có mức độ chắc chắn rõ ràng, sử dụng kết quả đối chiếu để điều phối Incident Command và xác nhận khôi phục.
7. Đánh giá chất lượng cảnh báo và cải tiến đường phát hiện thông qua postmortem, runbook và diễn tập.

## 2. Một tín hiệu đơn lẻ không phải toàn bộ sự thật

Hãy xét ba tình huống:

- **CPU 95%, người dùng vẫn hoàn tất tác vụ đúng hạn:** hệ thống có thể đang chịu tải cao nhưng vẫn đủ năng lực. Đây là tín hiệu rủi ro capacity; chưa đủ chứng minh có sự cố đang ảnh hưởng người dùng.
- **Gateway báo lỗi HTTP 5xx bằng 0, nhưng người dùng không nhận biên nhận thanh toán:** API có thể trả 202 rồi thất bại ở consumer bất đồng bộ. Kết quả nghiệp vụ mới là điểm cần xác minh.
- **Synthetic tại một vùng bị lỗi, RUM và SLI toàn cục bình thường:** có thể là lỗi của chính máy chạy probe, mạng vùng đó, hoặc một sự cố thật chỉ ảnh hưởng cùng tuyến mạng. Không được kết luận ngay theo đa số dashboard.

Điểm chung là mỗi nguồn quan sát một **ranh giới**, **thời điểm**, **mẫu người dùng** và **điều kiện thành công** khác nhau. Đối chiếu nhằm trả lời câu hỏi *“Giả thuyết nào được dữ liệu ủng hộ, trong phạm vi nào, với mức độ chắc chắn ra sao?”*.

### 2.1. Năm khái niệm không nên trộn lẫn

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Tín hiệu (signal)** | Một giá trị/sự kiện đáng chú ý được nguồn quan sát ghi nhận | Tỷ lệ checkout không đạt tăng lên 3% |
| **Bằng chứng (evidence)** | Tín hiệu đã có ngữ cảnh, nguồn và giới hạn đủ để hỗ trợ hoặc bác bỏ giả thuyết | 300/10.000 checkout hợp lệ quá hạn tại provider B từ 10:05 đến 10:15 |
| **Giả thuyết (hypothesis)** | Lời giải thích có thể kiểm chứng | Consumer phiên bản mới không đọc được callback của provider B |
| **Kết luận đã xác minh (verified finding)** | Điều đã được kiểm chứng bằng phép đo/đối chiếu phù hợp | Giao dịch của provider B thực sự không chuyển sang trạng thái cuối đúng hạn |
| **Quyết định (decision)** | Hành động vận hành theo tác động/rủi ro và chính sách | Mở incident, rollback consumer, đối soát giao dịch tồn và cập nhật người dùng |

Một log `ERROR` không tự khẳng định khách hàng đã thất bại. Một phản ánh “thanh toán mất tiền” cũng chưa tự chứng minh mất tiền thật; nhưng phản ánh này có thể đủ rủi ro để **escalate ngay và kiểm chứng khẩn** thay vì chờ thêm nhiều tín hiệu.

### 2.2. Hai sai lầm đối nghịch

**False positive (báo động giả):** công cụ báo có sự cố nghiêm trọng dù không có suy giảm đáng kể như định nghĩa. Ví dụ probe dùng tài khoản đã hết hạn, khiến cảnh báo “không đăng nhập được” dù tài khoản thật vẫn hoạt động.

**False negative (bỏ sót):** có tác động thật nhưng hệ thống không phát hiện. Ví dụ dashboard chỉ đo HTTP 5xx, trong khi 20% phiên thanh toán nhận 202 rồi treo quá deadline.

Cần cân bằng hai loại sai lầm, nhưng **không đặt mục tiêu bằng 0 cho mọi loại cảnh báo**. Với lỗi mất dữ liệu, thanh toán trùng hoặc sai quyền truy cập, giá phải trả cho bỏ sót có thể lớn hơn nhiều so với việc kiểm chứng một báo động chưa chắc chắn.

## 3. Bản đồ các nguồn chứng cứ

| Nguồn | Điều quan sát tốt | Câu hỏi cần đặt khi sử dụng | Điểm mù điển hình |
| --- | --- | --- | --- |
| **SLI/metrics từ server** | Tỷ lệ lỗi, độ trễ, lưu lượng, biến động theo cohort | Mẫu số là request hay thao tác logic? Đã gồm timeout và tác vụ quá hạn chưa? | HTTP 200/202 nhưng kết quả sai; không có request vì client không tải được |
| **Metrics hạ tầng** | CPU, RAM, saturation, dung lượng, queue, network | Đây là triệu chứng người dùng hay nguy cơ kỹ thuật? | Tài nguyên bình thường dù logic nghiệp vụ lỗi |
| **Logs** | Sự kiện, chuyển trạng thái, exception, retry, dependency | Log được phát ở bước nào? Có mất log hay đổi cấu hình ghi log không? | Lỗi không tạo exception; nhiều dòng chỉ phản ánh một thao tác |
| **Distributed traces** | Đường đi và độ trễ từng bước của một thao tác | Có sampling? Context có xuyên qua async và dependency không? | Một trace không chứng minh quy mô hay mọi phiên đều ổn |
| **Synthetic probes** | Hành trình kiểm tra từ một hoặc nhiều điểm ngoài dịch vụ | Probe có kiểm tra kết quả cuối? Tài khoản/fixture còn hiệu lực? | Chỉ bao phủ kịch bản định trước; lỗi của probe làm đỏ giả |
| **RUM / client telemetry** | Lỗi trình duyệt, thiết bị, tốc độ tải, hành vi thật | Dữ liệu có bị ad blocker, crash trước khi gửi hay sampling không? | Trang không tải được có thể không phát sự kiện |
| **Domain events và đối soát** | Thanh toán được xác nhận, bản ghi đúng, dữ liệu đủ và mới | Nguồn có thẩm quyền là gì? Dữ liệu nguồn có độc lập với đích không? | Sự kiện đến muộn; hai hệ cùng dùng logic sai |
| **Support/Customer Success** | Triệu chứng và tác động theo góc nhìn người dùng | Báo cáo xảy ra lúc nào, thuộc nhóm nào, có trùng lặp? | Thiên lệch vì không phải người dùng nào cũng mở ticket |
| **Thông báo từ đối tác** | Webhook, callback, API, trạng thái của nhà cung cấp | Thông báo từ phía đối tác có áp dụng cho luồng của mình không? | Đối tác báo ảnh hưởng rộng, trong khi có fallback; hoặc gửi báo muộn |

Không có bảng xếp hạng cố định “traces đáng tin hơn support” hay “synthetic đáng tin hơn metrics”. **Độ tin cậy phụ thuộc câu hỏi.** Để chứng minh API latency, metrics gateway có thể tốt; để chứng minh một giao dịch đã hoàn tất đúng, ledger hoặc đối soát theo khóa nghiệp vụ phù hợp hơn.

### 3.1. Nhóm theo vai trò, không theo tên công cụ

- **Triệu chứng người dùng:** end-to-end completion, latency thật, correctness, freshness, RUM, synthetic, phản ánh khách hàng.
- **Chẩn đoán cơ chế:** logs, traces, retry, DLQ, thay đổi schema, deployment marker, dependency metrics.
- **Nguy cơ dự báo:** saturation, disk gần đầy, certificate sắp hết hạn, queue age tiến gần deadline.
- **Độ tin cậy của hệ đo:** exporter heartbeat, scrape, collector, scheduler, số mẫu, tuổi dữ liệu, clock skew.

Các nhóm có thể trùng nhau. Ví dụ `queue_oldest_message_age_seconds` vừa giúp dự báo nguy cơ vừa mô tả việc user đang chờ quá lâu nếu đó là chỉ số trực tiếp của một hành trình bất đồng bộ.

## 4. Chất lượng bằng chứng: kiểm tra trước khi tin

Một thông báo “chỉ số lỗi tăng” không đủ để đưa ra quyết định nếu thiếu các thuộc tính tối thiểu. Với mỗi tín hiệu, hãy hỏi theo sáu chiều:

| Chiều | Câu hỏi | Ví dụ gây kết luận sai |
| --- | --- | --- |
| **Relevance — liên quan** | Có đo đúng hành trình, nhóm người dùng và điều kiện thành công đang nghi ngờ không? | Dùng `GET /health` để bác bỏ lỗi thanh toán |
| **Freshness — độ mới** | Mẫu cuối cùng xuất hiện khi nào; có trễ do batch hay ingestion? | Dashboard giữ giá trị xanh cuối cùng từ 30 phút trước |
| **Coverage — độ bao phủ** | Mẫu có gồm vùng, phiên bản, nhà cung cấp và request thất bại trước khi vào server không? | RUM chỉ đo trang đã tải thành công |
| **Reliability — chất lượng nguồn** | Instrumentation, clock, sampling, schema và pipeline thu thập có đáng tin không? | Exporter chết làm tỷ lệ lỗi “biến mất” |
| **Independence — tính độc lập** | Nguồn này có dựa trên đúng dữ liệu/logic của nguồn trước không? | Log lỗi được tạo từ cùng counter lỗi HTTP |
| **Specificity — độ cụ thể** | Có xác định được triệu chứng, tác động và nhóm ảnh hưởng không? | “Dịch vụ chậm” nhưng không có hành trình hay vùng |

### 4.1. Không nhầm “không có dữ liệu” với “không có lỗi”

Một metric không có chuỗi hoặc mẫu số bằng 0 **không cung cấp bằng chứng tỷ lệ thành công bằng 100%**. Nguyên nhân có thể là:

- Lưu lượng thật bằng 0 theo chu kỳ bình thường.
- Người dùng không thể đến server do DNS, TLS hoặc lỗi client.
- Exporter/collector/ingestion ngừng hoạt động.
- Instrumentation không được bật sau một phiên bản mới.
- Một cohort không được gắn nhãn hoặc bị lọc khỏi dashboard.

Phải có cảnh báo **độ khỏe của telemetry** và một đường xác minh từ ngoài vào, chẳng hạn synthetic hoặc kiểm tra hoạt động thật từ nguồn nghiệp vụ. Khi chưa có dữ liệu đáng tin, ghi trạng thái **“chưa xác định”** thay vì “đang khỏe”.

### 4.2. Chú ý thiên lệch do sampling và lượng mẫu nhỏ

Traces thường được lấy mẫu, RUM có thể lấy mẫu hoặc bị chặn, còn ticket hỗ trợ phụ thuộc hành vi báo lỗi. Không thể dùng số trace lỗi hoặc số ticket như **mẫu số toàn bộ thao tác** nếu chưa có cơ chế đếm đầy đủ.

Ví dụ, trong một giờ có 1 lỗi/2 giao dịch: tỷ lệ lỗi 50% nhưng chỉ có một lỗi được quan sát; cần xét số mẫu, mức trọng yếu và bằng chứng độc lập. Với giao dịch an toàn hoặc không thể đảo ngược, **một lỗi đáng tin vẫn có thể đủ để escalate**.

### 4.3. Tính độc lập quan trọng hơn số lượng màn hình

Ví dụ có ba biểu đồ đều đỏ:

1. `http_requests_total{status="500"}` tăng.
2. Dashboard “API error rate” được tính từ chính counter trên.
3. Log `request_failed` được middleware ghi cùng lúc tăng.

Ba nơi hiển thị đều có thể xuất phát từ **một cơ chế phát hiện**. Chúng giúp mô tả một vấn đề, nhưng chưa phải ba phép kiểm chứng độc lập.

Một synthetic từ vùng khác thực hiện được hành trình thật và một kiểm tra nghiệp vụ dựa trên nguồn giao dịch độc lập có thể bổ sung độ tin cậy mạnh hơn. Ngược lại, synthetic và metric cùng dùng một backend giả hoặc một fixture sai cũng có thể tạo **ảo giác đồng thuận**.

## 5. Chuẩn hóa trước khi đối chiếu

Hai nguồn bất đồng có thể chỉ vì chúng đo **khác thời điểm, khác đơn vị hoặc khác nhóm**.

### 5.1. Chuẩn hóa thời gian

Phân biệt các mốc:

- `event_time`: thời điểm thao tác hoặc lỗi được quan sát tại nguồn.
- `recorded_at`: khi hệ thống ghi sự kiện/log.
- `ingested_at`: khi hệ thống quan sát nhận telemetry.
- `reported_at`: khi người dùng/đối tác gửi báo cáo.
- `detected_at`: khi alert/đội trực nhận biết vấn đề.
- `impact_start_at`: thời điểm bắt đầu tác động được xác minh hoặc ước lượng sau điều tra.

Ví dụ support gửi ticket lúc 10:25 về giao dịch lỗi lúc 10:03, trong khi metric thấy lỗi tăng từ 10:04. Không được kết luận “support báo chậm 21 phút” nếu chưa biết họ đã nhìn thấy lỗi từ lúc nào và có bao nhiêu khoảng trễ trong quá trình gửi.

Đồng hồ giữa client và server có thể lệch; sử dụng timezone thống nhất (thường UTC), ghi nguồn timestamp, độ tin cậy và sai số hợp lý. Khi xem trend theo phút, cần xét độ trễ thu thập; hai đường đồ thị lệch 3 phút chưa chắc mô tả quan hệ nhân quả.

### 5.2. Chuẩn hóa định nghĩa thành công

| So sánh sai | Vì sao sai | Cách đối chiếu đúng |
| --- | --- | --- |
| HTTP 2xx với checkout thành công | `202` nghĩa là đã tiếp nhận, không chứng minh kết quả cuối | Đo trạng thái đơn hàng/thu tiền đúng trong deadline |
| Job `SUCCESS` với báo cáo đầy đủ | Tiến trình có thể kết thúc dù bỏ sót bản ghi | Đối soát theo cutoff, completeness và correctness |
| API p95 với thời gian load trang | API bỏ qua network, frontend, JS và retry | RUM/end-to-end synthetic cùng định nghĩa thời gian |
| Tổng số request với tổng số người dùng | Một người có thể gửi nhiều request/retry | Phân biệt request, session, thao tác logic và người dùng |
| Log `ERROR` với số giao dịch thất bại | Một giao dịch có thể sinh nhiều log lỗi, rồi retry thành công | Liên kết operation ID và kết quả cuối, khử trùng lặp |
| Ticket mới với sự cố mới | Một người dùng có thể gửi nhiều ticket; ticket có độ trễ | Gộp triệu chứng, giữ liên kết report gốc |

### 5.3. Chuẩn hóa cohort và cửa sổ đo

Trước khi so sánh, chốt rõ: `service`, `environment`, `journey`, `region`, `provider`, `app_version`, loại tenant, mốc bắt đầu–kết thúc và mẫu số.

Ví dụ một dashboard cho biết checkout success toàn hệ thống **99,6%**, còn synthetic provider B thất bại 100%. Hai số này không mâu thuẫn nếu provider B chỉ chiếm 1% giao dịch. Cần tính **SLI của provider B trong cùng khoảng thời gian** mới so sánh trực tiếp được.

Không thêm `user_id`, `trace_id`, `session_id` hay URL chứa ID vào metric label để có thể phân nhóm đến từng cá nhân; điều đó tăng cardinality và rủi ro lộ dữ liệu. Khi cần tra cứu cá thể, dùng log/trace theo quyền hạn và chỉ đưa dữ liệu tổng hợp vào kênh incident.

## 6. Đối chiếu theo giả thuyết, không biểu quyết bằng số dashboard

Một cách thực hành hiệu quả là lập **bảng giả thuyết và dự đoán**: nếu giả thuyết đúng, ta kỳ vọng nhìn thấy tín hiệu gì ở những nguồn khác?

| Giả thuyết | Bằng chứng kỳ vọng | Dấu hiệu làm yếu giả thuyết | Thử nghiệm kế tiếp |
| --- | --- | --- | --- |
| **Dịch vụ thật sự lỗi cho người dùng** | SLI end-to-end giảm, synthetic hoặc RUM fail, phản ánh độc lập cùng triệu chứng | Kết quả nghiệp vụ đúng trên các cohort đại diện, chỉ probe đơn lẻ fail | Chạy kiểm tra E2E từ điểm/nhóm bị ảnh hưởng, đối soát domain outcome |
| **Chỉ probe bị hỏng** | Cùng máy probe fail nhiều dịch vụ, token/fixture probe lỗi, các điểm khác qua | Người dùng thật và synthetic vùng khác cũng thất bại ở cùng bước | Kiểm tra scheduler, account thử, DNS/route của probe; chạy probe thứ hai |
| **Đường mạng/vùng bị suy giảm** | RUM/ISP reports cục bộ, synthetic từ vùng đó fail, server metrics có thể bình thường | Người dùng cùng mạng vẫn hoàn tất; lỗi có ở mọi vùng khác | So sánh nhiều điểm mạng, DNS/TLS và cohort client |
| **Backend tải cao** | Latency, saturation, queue wait, retry cùng tăng; SLI người dùng giảm | Tài nguyên ổn, chỉ kết quả một provider bị sai | Mở trace thuộc nhóm lỗi và xem dependency |
| **Lỗi xử lý bất đồng bộ** | HTTP 202 vẫn cao nhưng completion giảm, backlog/DLQ hoặc pending age tăng | Mọi transaction được xác nhận đúng hạn theo nguồn độc lập | Đối soát operation ID, deadline, callback/consumer logs |
| **Dữ liệu quan sát bị mất** | Exporter/collector heartbeat mất, số mẫu giảm bất thường, synthetic vẫn có tín hiệu | Pipeline đo còn đầy đủ, traffic đã giảm thật theo nguồn độc lập | Kiểm tra scrape/ingestion, expected series, business events |

### 6.1. Tại sao biểu quyết đa số dễ sai?

Một quy tắc “ba nguồn xanh, một nguồn đỏ, vậy dịch vụ khỏe” có thể bỏ sót sự cố nếu ba nguồn xanh chỉ đo HTTP server còn nguồn đỏ là **giao dịch nghiệp vụ thực tế**. Một bằng chứng có độ liên quan trực tiếp cao có thể quan trọng hơn nhiều bảng tổng hợp gián tiếp.

Ngược lại, không thể coi một thông điệp mạng xã hội chưa xác minh là bằng chứng outage toàn bộ hệ thống. Cần xét **nguồn, điều được đo, độ độc lập, phạm vi ảnh hưởng và rủi ro**.

### 6.2. Không suy nhân quả chỉ từ thời điểm gần nhau

“Deploy lúc 10:00, lỗi lúc 10:02” là một **mối liên hệ đáng điều tra**, chưa đủ khẳng định deploy gây lỗi. Đồng thời có thể có sự cố đối tác, tăng traffic hoặc pipeline telemetry đổi cấu hình.

Hãy kiểm chứng:

1. So sánh cohort nhận deploy và chưa nhận deploy.
2. Xem thay đổi metric, trace, log, tỷ lệ lỗi trước/sau theo cùng hành trình.
3. Kiểm tra hành vi khi rollback hoặc thu hẹp rollout có an toàn hay không.
4. Theo dõi kết quả sau thay đổi và kiểm soát nhiễu thời điểm.
5. Ghi rõ giả thuyết chưa xác nhận trong timeline và truyền thông.

**Rollback cải thiện SLI** là bằng chứng hữu ích cho mối liên hệ, nhưng cần xem có yếu tố khác đồng thời thay đổi và hậu quả tồn đọng đã được xử lý hay chưa.

## 7. Quy trình đối chiếu trong triage sự cố

```mermaid
flowchart TD
    A[Alert hoặc phản ánh bất thường] --> B[Chuẩn hóa: thời gian, journey, cohort, đơn vị]
    B --> C{Nguồn đo còn đáng tin?}
    C -- Không chắc --> D[Kiểm tra telemetry health; dùng nguồn độc lập]
    C -- Có --> E[Xác định tác động và giả thuyết]
    D --> E
    E --> F[So sánh SLI, RUM, synthetic và business outcome]
    F --> G[Kiểm tra log, trace, dependency và thay đổi gần đây]
    G --> H{Tác động hoặc rủi ro đáng kể?}
    H -- Có --> I[Escalate / Incident Command]
    H -- Chưa xác minh --> J[Giao owner và thời điểm kiểm chứng lại]
    I --> K[Giảm thiểu an toàn và truyền thông]
    K --> L[Đối chiếu hồi phục với nguồn độc lập]
    L --> M{Chất lượng và hậu quả tồn đã ổn?}
    M -- Chưa --> G
    M -- Có --> N[Đóng theo quy trình; postmortem và runbook]
    J --> F
```

### 7.1. Tám bước thực hành

**Bước 1 — Xác định đúng triệu chứng.** Viết một câu “Người dùng/nhóm X không hoàn tất hành trình Y trong thời gian Z”, nêu mốc và bằng chứng. Tránh mô tả ban đầu chỉ là “CPU cao” hoặc “database lỗi”.

**Bước 2 — Chuẩn hóa nguồn đo.** Kiểm tra timezone, mốc sự kiện, số mẫu, định nghĩa `good/bad`, đồng hồ và độ trễ xuất dữ liệu. Đảm bảo đang so sánh cùng thời gian, hành trình và cohort.

**Bước 3 — Tạo bảng chứng cứ.** Phân loại quan sát thành ủng hộ, phản bác, chưa biết. Ghi nguồn, owner, độ mới, giới hạn và liên kết; phân biệt điều đã xác minh với giả thuyết.

**Bước 4 — Tìm kiểm chứng độc lập.** Ưu tiên dữ liệu kết quả nghiệp vụ, synthetic từ ngoài vào, RUM/cohort thật, báo cáo đối tác hoặc hỗ trợ đã xác nhận khi chúng đo đúng triệu chứng. Không coi hai dashboard dựa trên một counter là hai phép thử độc lập.

**Bước 5 — Khoanh vùng và so sánh đối chứng.** Cắt theo vùng, app version, provider, tenant class, route hoặc shard; so sánh nhóm lỗi với nhóm khỏe có cùng điều kiện thời gian.

**Bước 6 — Điều tra cơ chế.** Dùng trace/log, deployment marker, dependency latency, queue/DLQ/retry để kiểm chứng nguyên nhân. Nếu bước này chưa chắc, vẫn có thể điều phối ứng phó theo tác động đã biết.

**Bước 7 — Quyết định và giảm thiểu.** Dựa trên tác động, mức độ khẩn và rủi ro của việc chờ, kích hoạt Incident Command hoặc giao owner theo dõi với thời điểm kiểm tra lại. Ghi quyết định, bằng chứng và điều còn bất định.

**Bước 8 — Đối chiếu sau biện pháp.** Xác nhận cả **nguồn triệu chứng ban đầu** lẫn **nguồn độc lập** đã cải thiện. Kiểm tra backlog, giao dịch pending, dữ liệu sai và những trường hợp chưa khôi phục trước khi kết luận incident kết thúc.

### 7.2. Mẫu bảng chứng cứ cho người trực

| Thời điểm | Nguồn | Quan sát | Phạm vi và số mẫu | Hỗ trợ điều gì? | Giới hạn |
| --- | --- | --- | --- | --- | --- |
| 10:10 | SLI checkout | 300/10.000 thao tác logic quá hạn | Provider B, region-a, 10 phút | Có tác động tới completion | Cần kiểm tra instrumentation |
| 10:11 | Synthetic E2E | 3/4 phép thử fail ở xác nhận thanh toán | Provider B, hai điểm đo | Phù hợp triệu chứng từ bên ngoài | Chỉ kiểm thử account thử |
| 10:12 | Support | 6 khách hàng mô tả giao dịch pending | Chưa ước lượng toàn bộ người bị ảnh hưởng | Triệu chứng có ở người dùng thật | Có thể trùng ticket và báo trễ |
| 10:13 | Gateway HTTP 5xx | 0,1%, gần baseline | Toàn dịch vụ | Gateway ít trả lỗi server | Không phản bác lỗi sau HTTP 202 |
| 10:14 | Consumer log | `callback_schema_rejected` tăng | Chỉ provider B | Gợi ý cơ chế lỗi | Chưa chứng minh toàn bộ giao dịch bị tác động |

Các số liệu ở bảng là **giả định để minh họa**. Với dữ liệu thật, cần đưa liên kết dashboard/ticket đã làm sạch vào công cụ quản lý incident, giữ quyền truy cập thích hợp.

## 8. Ví dụ cách tổng hợp bằng chứng mà không suy diễn quá mức

### 8.1. Đối chiếu một báo động HTTP

| Bằng chứng thấy được | Diễn giải phù hợp | Điều không nên khẳng định |
| --- | --- | --- |
| `http_5xx_rate` tăng, SLI thành công giảm, synthetic fail cùng endpoint | Nhiều nguồn đang mô tả suy giảm có khả năng ảnh hưởng người dùng | “Đã biết database là nguyên nhân” |
| `http_5xx_rate` tăng nhưng thao tác logic vẫn đạt SLO nhờ retry | Có lỗi nội bộ và nguy cơ tăng tải; cần đánh giá tác động, latency và dự phòng | “Không cần quan tâm vì người dùng chưa lỗi” |
| HTTP 5xx ổn, domain completion giảm, support báo pending | Có triệu chứng nghiệp vụ mà metric HTTP bỏ sót | “Không có sự cố vì API xanh” |
| Synthetic một điểm fail, synthetic vùng khác và hành trình thật ổn | Chưa rõ lỗi cục bộ hay probe; cần thử mạng/fixture khác | “Chắc chắn probe hỏng” |
| Tất cả metric trống, ticket người dùng tăng | Không có telemetry đáng tin; cần điều tra cả suy giảm và hệ đo | “Hệ thống khỏe vì error rate không hiện” |

**Nguồn nào “thắng” phụ thuộc giả thuyết đang xét.** Nếu muốn biết thanh toán đã được ghi nhận chính xác, báo cáo đối soát theo transaction ID có trọng lượng khác dashboard network latency. Nếu muốn tìm nguyên nhân tăng độ trễ, traces và queue saturation có giá trị đặc biệt.

### 8.2. Mô hình mức độ chắc chắn đơn giản

Để phối hợp, đội có thể dùng trạng thái bằng chứng:

| Trạng thái | Ý nghĩa | Hành động |
| --- | --- | --- |
| **Chưa xác minh** | Một hoặc vài tín hiệu, chưa biết có phản ánh tác động thật không | Owner kiểm tra nhanh, thu bằng chứng phù hợp |
| **Có bằng chứng đáng tin** | Tín hiệu đo đúng triệu chứng, có ngữ cảnh, chưa đủ xác định đầy đủ phạm vi | Đánh giá tác động/rủi ro; có thể mở incident ngay |
| **Đã xác minh tác động** | Kết quả người dùng hoặc domain outcome đã được kiểm chứng theo cohort/thời gian | Điều phối giảm thiểu, truyền thông sự thật đã biết |
| **Cơ chế gây lỗi được xác nhận** | Giả thuyết kỹ thuật đã được kiểm chứng đủ để hành động | Chọn biện pháp, rollback hoặc sửa; tiếp tục theo dõi hệ quả |
| **Phục hồi được xác nhận** | Nguồn triệu chứng, nguồn kiểm chứng độc lập và tồn đọng đã đạt tiêu chí | Chốt thời điểm kết thúc tác động theo quy trình |

Không nên bắt buộc đi lần lượt từng trạng thái như một thủ tục duyệt. Khi phát hiện rủi ro cao như thanh toán trùng, lỗi phân quyền hoặc mất dữ liệu, **mức độ khẩn cấp của việc bảo vệ người dùng có thể đòi hỏi hành động trước khi mọi nguồn thống nhất**.

## 9. Mức độ độc lập của bằng chứng và cảnh báo trùng

### 9.1. Các quan hệ dễ gây ảo giác đồng thuận

- **Metric và dashboard:** biểu đồ thứ hai thường chỉ là cách hiển thị lại cùng dữ liệu.
- **Logs và traces:** cùng một span lỗi có thể sinh log lỗi; không phải hai giao dịch độc lập.
- **RUM và synthetic:** đều qua một CDN/đường DNS; đồng thời fail có thể chứng minh một điểm chung nhưng chưa chỉ ra root cause.
- **Support và mạng xã hội:** cùng một khách hàng có thể gửi ticket, đăng bài và gọi hotline.
- **Hai hệ báo cáo:** nếu cùng đọc một read model sai, “đối soát bằng nhau” chưa xác minh dữ liệu nguồn đúng.
- **Synthetic và domain events:** nếu synthetic dùng fixture được sinh từ chính dữ liệu lỗi, phép thử có thể xác nhận sai lẫn nhau.

### 9.2. Kết hợp thông tin đúng cách

Có thể ghi quan hệ nguồn dưới dạng:

```text
HTTP request counter ----> Dashboard API error rate
           |
           +------------> Alert error ratio
           |
           +------------> Middleware error log

Checkout completion events ----> Domain SLI
External synthetic journey ----> E2E result
Support tickets ---------------> User-reported symptom
Partner reconciliation --------> Independent outcome check
```

Ba đầu ra đầu tiên **chia sẻ nguồn dữ liệu**; hãy xem chúng là một cụm quan sát. Các nguồn ở dưới bổ sung góc nhìn khác, nhưng vẫn cần kiểm tra chúng có cùng lỗi triển khai, cùng dependency và cùng định nghĩa giao dịch hay không.

**Không dùng quy tắc cứng “ít nhất 2 nguồn đỏ mới mở incident”.** Quy tắc này có thể làm chậm xử lý một tín hiệu độc lập nhưng rất đáng tin và có rủi ro nghiêm trọng. Thay vào đó, nêu rõ khi nào cần kiểm chứng thêm, khi nào cần phản ứng ngay, ai quyết định và dựa trên bằng chứng nào.

### 9.3. Tại sao không nên nhân xác suất máy móc?

Về mặt thống kê, nếu hai phép thử **thực sự độc lập có điều kiện** theo tình trạng sự cố, việc cả hai cùng báo lỗi có thể tăng độ tin cậy. Nhưng trong thực tế SLI, logs, traces, RUM và synthetic thường chia sẻ dependency, thiết bị, logic nghiệp vụ hoặc lỗi instrument.

Ví dụ, một lệnh deploy làm sai quy tắc phân loại `good/bad` có thể khiến cả hai dashboard SLI và cảnh báo burn rate cùng đỏ dù kết quả người dùng không đổi. Nhân hai “độ tin cậy 90%” hoặc cộng số màn hình xanh/đỏ sẽ tạo cảm giác chắc chắn giả.

Nếu dùng mô hình thống kê để tổng hợp alert, cần mô hình hóa quan hệ phụ thuộc, chất lượng dữ liệu, tỷ lệ sự cố nền và kiểm định trên incident lịch sử. Trong triage thực tế, **bảng chứng cứ và kiểm chứng độc lập rõ ràng** thường đáng hành động hơn một điểm tin cậy không giải thích được.

## 10. Đối chiếu tín hiệu theo quy trình thiết bị và hệ thống

### 10.1. Đặt ngữ cảnh tương quan có cấu trúc

Một ứng dụng có thể ghi metadata thống nhất để nối dữ liệu:

| Trường | Mục đích | Ví dụ |
| --- | --- | --- |
| `service.name` | Xác định nguồn kỹ thuật | `checkout-api` |
| `deployment.environment` | Không trộn production với staging | `production` |
| `service.version` | Đối chiếu theo lần triển khai | `2026.12.01` |
| `journey` | Xác định chức năng người dùng | `checkout_confirmation` |
| `region` / `provider` | Khoanh cohort | `region-a`, `provider-b` |
| `occurred_at` / `observed_at` | Phân biệt thời điểm sự kiện và quan sát | UTC ISO 8601 |
| `trace_id` / `span_id` | Tìm logs và traces cho một yêu cầu | ID kỹ thuật theo quy ước |
| `operation_id` | Gom retry vào thao tác logic, có kiểm soát truy cập | Mã giao dịch nội bộ đã làm sạch |

`trace_id` và `operation_id` nên xuất hiện trong log/traces khi có giá trị điều tra, **không làm label metrics**. Không dùng email, token, số thẻ hay payload chứa thông tin cá nhân làm khóa tương quan xuất hiện trên dashboard chung.

### 10.2. Ví dụ ghi nhận một quan sát chuẩn hóa

```json
{
  "observation_id": "OBS-127",
  "source_type": "synthetic",
  "observed_at": "2026-12-01T03:12:00Z",
  "ingested_at": "2026-12-01T03:12:06Z",
  "environment": "production",
  "service": "checkout",
  "journey": "checkout_confirmation",
  "region": "region-a",
  "provider": "provider-b",
  "window": "5m",
  "result": "failure",
  "symptom": "confirmation_deadline_exceeded",
  "sample_size": 4,
  "failed_samples": 3,
  "evidence_state": "observed",
  "measurement_limit": "only synthetic test accounts",
  "source_reference": "restricted-dashboard-reference",
  "related_incident": null
}
```

Đây là **ví dụ cấu trúc**, không phải schema bắt buộc. Không gắn trường “severity=SEV1” tự động chỉ vì một probe thất bại; severity là đánh giá tác động và rủi ro theo chính sách.

### 10.3. Tương quan metrics → traces → logs

Một luồng thực hành:

1. Từ SLI checkout theo `provider-b`, xác định phút có tỷ lệ quá hạn tăng và tổng số thao tác bị ảnh hưởng.
2. Chọn trace đại diện cho một thao tác `bad` (nếu backend hỗ trợ exemplar, liên kết thẳng từ metric; nếu không tìm theo service, thời gian, route, status và các thuộc tính thích hợp).
3. Xem span gateway, service, consumer và dependency, lưu ý tracing có thể bị tách ở queue hoặc bị sampling.
4. Tra logs bằng `trace_id`, `operation_id` hoặc bộ lọc thời gian + cohort, tìm lỗi schema, timeout, retry và trạng thái cuối.
5. Xác minh qua nguồn nghiệp vụ độc lập liệu giao dịch thật có pending quá hạn không.

**Hạn chế:** một trace lỗi cho biết *cách một thao tác thất bại*; nó không tự chứng minh *bao nhiêu thao tác bị ảnh hưởng*. Tỷ lệ lỗi phải lấy từ phép đo có mẫu số đầy đủ hoặc nguồn nghiệp vụ tương ứng.

### 10.4. Ví dụ truy vấn SLI và telemetry health

Giả sử counter `checkout_outcomes_total{result="good|bad",provider="..."}` ghi đúng một kết quả cho mỗi checkout hợp lệ đã đến hạn:

```promql
# Tỷ lệ checkout không đạt theo provider trong 10 phút
sum by (provider) (
  increase(checkout_outcomes_total{result="bad"}[10m])
)
/
sum by (provider) (
  increase(checkout_outcomes_total[10m])
)
```

```promql
# Số thao tác không đạt theo provider để đi kèm tỷ lệ
sum by (provider) (
  increase(checkout_outcomes_total{result="bad"}[10m])
)
```

```promql
# Kiểm tra một series SLI kỳ vọng của provider B mất hoàn toàn trong 10 phút
absent_over_time(
  checkout_outcomes_total{provider="provider-b",result="good"}[10m]
)
```

Các truy vấn chỉ **minh họa** và cần xác minh contract instrumentation. Kết quả `absent_over_time` chỉ có nghĩa nếu series `good` được **khởi tạo và kỳ vọng xuất hiện** kể cả khi chưa có giao dịch mới. Nếu thiếu lưu lượng hợp lệ, cần kết hợp `up`, exporter heartbeat và synthetic thay vì coi absent tự thân là sự cố người dùng. Trong production phải xử lý mẫu số 0, series `bad` vắng mặt và reset counter.

## 11. Khi tín hiệu mâu thuẫn: sáu kịch bản thực tế

### Kịch bản A — Synthetic đỏ, người dùng thật vẫn bình thường

**Giả thuyết:** probe hết hạn credential hoặc điểm mạng probe lỗi. Kiểm tra thời gian token/fixture, scheduler, cùng bài test từ điểm khác, và các tín hiệu RUM/domain outcome ở đúng vùng. Nếu chỉ probe lỗi, sửa probe và ghi nhận false positive; nếu người dùng cùng đường mạng bị tác động, mở incident theo phạm vi tương ứng.

### Kịch bản B — HTTP 5xx xanh, SLI nghiệp vụ đỏ

**Giả thuyết:** lỗi bất đồng bộ hoặc sai kết quả nghiệp vụ sau khi API trả `202`. Kiểm tra thao tác logic quá deadline, pending age, DLQ, partner callback và đối soát. Đánh giá incident theo ảnh hưởng checkout; không bác bỏ chỉ vì HTTP 5xx không tăng.

### Kịch bản C — CPU cao, SLI người dùng ổn

**Giả thuyết:** batch job hoặc autoscaling xử lý tải hợp lệ. Kiểm tra saturation, queue, độ trễ đuôi, trend capacity và thời gian tới cạn tài nguyên. Có thể cần hành động phòng ngừa, nhưng không tự tuyên bố người dùng đã bị sự cố.

### Kịch bản D — Ticket tăng, dashboard xanh

**Giả thuyết:** lỗi chỉ ở một app version, ISP, tenant hoặc phép đo thiếu. Gộp ticket theo triệu chứng, kiểm tra duplicate, thời điểm, phiên bản; xem RUM/synthetic đúng cohort và source business outcome. Một khách hàng trọng yếu bị mất tính đúng đắn có thể cần escalation dù toàn cục ít biến động.

### Kịch bản E — Hai hệ thống dữ liệu báo “khớp”, khách hàng thấy dữ liệu sai

**Giả thuyết:** hai bản sao cùng lấy từ một nguồn đã sai hoặc cùng logic mapping lỗi. Xác định **nguồn có thẩm quyền độc lập**, cutoff, event time và các bất biến nghiệp vụ; đối soát khóa/bản ghi thay vì chỉ tổng số dòng.

### Kịch bản F — Dashboard im lặng đúng lúc traffic rơi về 0

**Giả thuyết:** client/DNS/CDN chặn request, hoặc instrumentation hỏng. Kiểm tra synthetic ngoài vào, số phiên bắt đầu hành trình, DNS/TLS, RUM, hỗ trợ và telemetry heartbeat. Không coi việc không có HTTP errors là bằng chứng phục hồi.

## 12. Điều phối Incident Command khi sự thật còn chưa hoàn chỉnh

Một đội phản ứng tốt **không chờ root cause mới điều phối**. Điều cần có lúc mở incident là tác động/rủi ro đủ đáng tin và một kế hoạch kiểm chứng, giảm thiểu phù hợp.

### 12.1. Phân công rõ câu hỏi và nguồn bằng chứng

| Vai trò | Câu hỏi phải trả lời |
| --- | --- |
| **On-call / initial triage** | Tín hiệu có tin được không? Có tác động nào đang xảy ra và cần ai tham gia? |
| **Incident Commander** | Mức độ ảnh hưởng, ưu tiên, owner, quyết định giảm thiểu và mốc cập nhật tiếp theo là gì? |
| **Investigation lead** | Giả thuyết kỹ thuật nào được logs, traces và change timeline ủng hộ hoặc bác bỏ? |
| **SLI/impact owner** | Bao nhiêu thao tác/người dùng thuộc cohort nào bị ảnh hưởng; SLO và backlog đang diễn biến thế nào? |
| **Support/partner liaison** | Người dùng/đối tác phản ánh gì, dữ liệu có trùng không, hậu quả nào chưa được xử lý? |
| **Communications lead** | Có thể truyền đạt điều gì chắc chắn, điều gì chưa biết và khi nào cập nhật lại? |

Trong đơn vị nhỏ, một người có thể đảm nhiệm nhiều vai trò, nhưng **trách nhiệm theo câu hỏi** phải rõ. Giao một người cập nhật bảng chứng cứ và timeline để tránh việc nhiều nhóm đưa ra kết luận khác nhau từ các cửa sổ dữ liệu khác nhau.

### 12.2. Quyết định theo tác động, không cần đồng thuận tuyệt đối

- **Tác động đã xác minh:** ví dụ checkout sai trạng thái, người dùng không thể hoàn tất thanh toán. Mở incident theo policy dù chưa biết lỗi nằm ở code hay đối tác.
- **Nguy cơ cao nhưng chưa xác minh hết:** ví dụ nghi thanh toán trùng, mất dữ liệu, sai quyền truy cập. Escalate và thực hiện biện pháp an toàn đã quy định, đồng thời kiểm chứng nhanh.
- **Tín hiệu chưa đủ, rủi ro thấp:** giao owner điều tra, thời điểm đánh giá lại và trigger escalation; không để báo cáo thất lạc.
- **Tín hiệu kỹ thuật đơn lẻ nhưng capacity có thể cạn:** xử lý cảnh báo phòng ngừa phù hợp, theo dõi khoảng cách đến tác động người dùng.

Chính sách severity là riêng của tổ chức; không quy đổi máy móc “hai nguồn đỏ = SEV1” hay “burn rate > 14× = SEV1”. Cần xét chức năng thiết yếu, quy mô, độ dài tác động, nguy cơ hậu quả khó đảo ngược và workaround.

### 12.3. Truyền thông khi nguồn còn bất đồng

Một thông điệp tốt tách **sự thật**, **giả thuyết**, **hành động** và **mốc tiếp theo**:

```text
Đã xác nhận:
- Một phần thao tác checkout qua provider B không được xác nhận
  trong thời hạn dự kiến từ khoảng 10:05 (mốc đang kiểm chứng).
- API tiếp nhận yêu cầu vẫn trả lời bình thường; hiện chưa chứng minh
  rằng mọi phương thức thanh toán đều bị ảnh hưởng.

Đang điều tra:
- Cách callback được xử lý sau thay đổi cấu hình gần đây.
- Quy mô giao dịch pending và khả năng có kết quả không nhất quán.

Đang thực hiện:
- Kiểm tra và giảm thiểu luồng callback, đối soát giao dịch tồn,
  theo dõi SLI theo provider và synthetic.

Cập nhật tiếp theo:
- [thời điểm, timezone, kênh].
```

Không công bố nguyên nhân, thời gian khôi phục hay giới hạn phạm vi như một sự thật khi chưa có bằng chứng. Không đưa dữ liệu khách hàng, token, số thẻ hoặc log nhạy cảm lên kênh thông báo chung.

## 13. Case study xuyên suốt: checkout hỏng nhưng gateway vẫn xanh

### 13.1. Bối cảnh và chuỗi tín hiệu

Một nền tảng thương mại điện tử sử dụng gateway, checkout-api, queue, consumer callback và hai provider thanh toán. Sau một thay đổi định dạng callback, chỉ provider B có giao dịch không nhận trạng thái cuối đúng hạn.

Toàn bộ con số và thời điểm sau đây là **dữ liệu giả định dùng trong bài học**.

| Giờ | Tín hiệu | Nhận định lúc đó | Phép kiểm chứng |
| --- | --- | --- | --- |
| **10:00** | SLI checkout bình thường; provider A/B có completion trên 99,9% | Baseline | Lưu change marker và dashboard |
| **10:04** | Deploy consumer callback phiên bản mới | Một thay đổi có liên quan về thời điểm | Chưa coi deploy là nguyên nhân |
| **10:08** | Log `callback_schema_rejected` tăng ở B | Có lỗi xử lý callback | Kiểm tra trạng thái nghiệp vụ cuối |
| **10:10** | 300/10.000 checkout thuộc B trong 10 phút quá hạn (3% lỗi) | Có suy giảm thực tế đáng kể ở cohort B | Đối chiếu domain outcomes và deadline |
| **10:11** | Gateway HTTP 5xx vẫn ~0,1% | Gateway không phản ánh lỗi sau HTTP 202 | Giữ sự phân biệt “accepted” và “completed” |
| **10:12** | 3/4 synthetic E2E B fail tại hai điểm đo | Xác nhận triệu chứng từ ngoài vào | Kiểm tra fixture và kết quả step cuối |
| **10:13** | Support nhận 6 phản ánh pending, timestamp khác nhau | Có người dùng thật bị ảnh hưởng | Gộp trùng và đối chiếu theo operation ID được che dữ liệu |
| **10:16** | Trace API trả 202 nhanh, consumer mất nhánh cập nhật trạng thái | Mạnh thêm giả thuyết lỗi callback/consumer | Kiểm tra DLQ, retry và schema version |
| **10:20** | IC mở incident, chỉ định owner và đầu mối đối tác | Có tác động đáng tin, chưa cần root cause chắc chắn | Đề xuất rollback cấu hình an toàn |
| **10:27** | Rollback consumer, callback bắt đầu được xử lý | Có bằng chứng biện pháp cải thiện | Theo dõi SLI B và pending backlog |
| **10:40** | Cửa sổ SLI ngắn phục hồi, synthetic qua | Lỗi mới đã giảm | Chưa đóng nếu giao dịch tồn còn |
| **11:05** | Đối soát xác nhận giao dịch tồn được xử lý, không phát hiện trùng trong phạm vi kiểm tra | Có bằng chứng phục hồi nghiệp vụ | Chốt phạm vi, cập nhật người dùng, chuẩn bị postmortem |

### 13.2. Vì sao đây là đối chiếu có giá trị?

- **HTTP 5xx** đo phản hồi gateway, không bác bỏ việc callback không hoàn tất.
- **SLI domain** đo kết quả cuối nên phát hiện đúng triệu chứng và số mẫu.
- **Synthetic** kiểm tra chuỗi nghiệp vụ từ góc ngoài vào, nhưng chỉ bao phủ tài khoản và provider thử.
- **Support** xác nhận người dùng thật gặp triệu chứng, dù sáu ticket không thể dùng để ước lượng tỷ lệ lỗi toàn hệ thống.
- **Logs và traces** chỉ ra đường đi gây lỗi; chúng có thể chia sẻ instrumentation, không cần đếm thành hai nguồn độc lập.
- **Đối soát giao dịch** xác minh tình trạng sau giảm thiểu và ngăn đóng incident khi còn tiền/đơn chờ.

### 13.3. Từ giả thuyết đến nguyên nhân đã xác nhận

Tại 10:08, quan sát mới chỉ cho thấy một loại log tăng. Tại 10:10–10:13, bằng chứng từ SLI, synthetic và người dùng đủ để kết luận **có tác động**. Lúc đó vẫn chưa biết nguyên nhân chắc chắn. Đến khi kiểm tra schema version và luồng consumer, giả thuyết về callback được củng cố; rollback có thể là biện pháp giảm thiểu theo runbook nếu tương thích trạng thái và idempotency đã được đánh giá.

Sau khôi phục, postmortem không đổ lỗi có thể đề xuất:

1. Bổ sung hợp đồng schema với provider và kiểm tra tương thích trong canary.
2. Tạo SLI completion theo provider, deadline và số mẫu; không chỉ HTTP 5xx.
3. Tăng độ bao phủ synthetic E2E ở bước xác nhận cuối.
4. Chuẩn hóa cảnh báo mất telemetry và báo cáo pending theo cohort.
5. Cập nhật runbook rollback/replay callback với kiểm tra idempotency và đối soát.
6. Diễn tập tình huống nguồn giám sát “xanh” nhưng người dùng giao dịch thất bại.

Mỗi action item cần owner, thời hạn và bằng chứng nghiệm thu rõ ràng.

## 14. Đối chiếu để xác nhận khôi phục

Một cảnh báo tự biến mất hoặc pod trở lại `Ready` **chưa đủ**. Cần kiểm chứng cùng định nghĩa triệu chứng ban đầu và đối chiếu nguồn đủ độc lập.

| Cần xác nhận | Bằng chứng phù hợp |
| --- | --- |
| **Lỗi mới đã dừng** | SLI end-to-end theo cohort trở về ngưỡng, số mẫu và telemetry đủ tin cậy |
| **Người dùng có thể thực hiện lại hành trình** | Synthetic E2E ở những điểm bị ảnh hưởng và RUM/feedback mới |
| **Kết quả nghiệp vụ đúng** | Đối soát giao dịch theo nguồn có thẩm quyền, bất biến nghiệp vụ đạt |
| **Không còn hậu quả tồn** | Queue/DLQ, pending age, dữ liệu cũ, giao dịch sai được xử lý hoặc có owner theo dõi |
| **Phạm vi sự cố không mở rộng** | Theo dõi region, version, provider và các cohort liên quan |
| **Telemetry vẫn khỏe** | Có dữ liệu mới, exporter/probe hoạt động, không còn khoảng mù đo lường |
| **Truyền thông được cập nhật** | Support/đối tác/người dùng nhận trạng thái dựa trên dữ kiện mới nhất |

Một số nguồn có thể phục hồi ở thời điểm khác nhau. Ví dụ callback xử lý lại thành công lúc 10:40, nhưng giao dịch cũ đến 11:05 mới đối soát xong. Phải ghi rõ **thời điểm ngừng tác động mới** và **thời điểm xử lý hậu quả tồn**; không nhập hai mốc thành một mà mất ý nghĩa.

## 15. Đo hiệu quả hệ thống cảnh báo và đối chiếu

Muốn giảm nhận định sai lâu dài, cần đánh giá cảnh báo so với các incident đã xác minh. Đừng tối ưu chỉ để có ít trang báo hơn.

| Chỉ số | Định nghĩa nên xem | Giới hạn khi diễn giải |
| --- | --- | --- |
| **Precision của alert** | Trong các cảnh báo được đánh giá, tỷ lệ có sự cố/tác động thật theo định nghĩa | Phụ thuộc chất lượng gắn nhãn và phạm vi alert |
| **Recall của alert** | Trong các incident phù hợp, tỷ lệ được cảnh báo phát hiện | Incident không được phát hiện hoàn toàn khó đếm |
| **Thời gian phát hiện** | Từ bắt đầu tác động ước tính tới tổ chức nhận biết | Mốc bắt đầu có thể bất định và xác định lại |
| **False page rate** | Số page đánh thức on-call nhưng không cần ứng phó khẩn | Cần phân biệt alert dự báo có ích với báo động giả |
| **Deduplication quality** | Một incident tạo bao nhiêu alert/ticket trùng; có gộp nhầm incident không | Gộp quá mạnh có thể che nguyên nhân độc lập |
| **Time to verify** | Từ tín hiệu đầu tiên đến tác động được xác minh | Đo toàn quy trình gồm support, đối tác và on-call |
| **Telemetry coverage** | Bao nhiêu hành trình/cohort có SLI và kiểm chứng ngoài vào hữu ích | Có metric không đồng nghĩa đã đo đúng kết quả người dùng |
| **Recovery verification completeness** | Bao nhiêu incident có bằng chứng kết quả nghiệp vụ và xử lý tồn | Không mọi incident đều có cùng loại dữ liệu |

### 15.1. Ví dụ precision và recall

Giả sử trong một kỳ giả định có **10 incident thật** thuộc phạm vi cần phát hiện. Hệ thống phát **20 cảnh báo**; **8 cảnh báo** tương ứng với 8 incident thật khác nhau, còn 12 cảnh báo không phản ánh incident cần page. Hệ thống bỏ sót 2 incident.

\[
\mathrm{Precision}=\frac{8}{8+12}=40\%
\]

\[
\mathrm{Recall}=\frac{8}{8+2}=80\%
\]

Diễn giải: cảnh báo gây nhiễu còn nhiều và vẫn có incident bị bỏ sót. Mẫu minh họa này giả định mỗi cảnh báo được gán một nhãn và 8 cảnh báo đúng đại diện 8 incident riêng; trong thực tế **nhiều alert có thể cùng một incident**, cần deduplicate và chọn đơn vị đánh giá nhất quán. Không nên nâng precision bằng cách tắt mọi alert khó kiểm chứng nếu điều đó làm recall ở các hành trình quan trọng suy giảm.

### 15.2. Cải tiến từ incident đã xảy ra

Sau mỗi incident có false positive, false negative hoặc mâu thuẫn nguồn:

1. Dựng lại **timeline** và nguồn đầu tiên thực sự quan sát được tác động.
2. Xác định **khoảng mù**: thiếu cohort, thiếu kết quả nghiệp vụ, sampling, probe không đại diện, mất ingestion.
3. Ghi rõ nguồn nào **độc lập**, nguồn nào chỉ sao chép cùng dữ liệu.
4. Điều chỉnh ngưỡng, số mẫu, cửa sổ thời gian, synthetic và quy tắc kết quả cuối.
5. Thêm nhánh runbook “khi nguồn A đỏ nhưng nguồn B xanh”, chỉ rõ kiểm tra tiếp theo.
6. Đặt owner/điều kiện nghiệm thu và chạy diễn tập với kịch bản tương tự.

Mục tiêu là phát hiện **đúng ảnh hưởng**, ra quyết định đáng tin nhanh hơn và bảo vệ khả năng phản ứng của đội trực.

## 16. Bài thực hành: tín hiệu bất đồng sau một đợt rollout

### 16.1. Đề bài

Một dịch vụ đăng nhập có frontend, identity-api, hệ thống SSO đối tác và cache. Phiên bản ứng dụng di động `v5.4` được phát hành cho 5% người dùng. Trong 20 phút sau rollout, đội trực nhìn thấy:

| Nguồn | Kết quả | Ghi chú |
| --- | --- | --- |
| HTTP 5xx toàn dịch vụ | 0,1%, không đổi | Chỉ đo tại identity-api |
| CPU identity-api | 40%, ổn định | Không phản ánh client redirect |
| RUM theo `app_version=v5.4` | 18% hành trình đăng nhập không hoàn tất | Một số thiết bị có thể thiếu telemetry |
| RUM toàn dịch vụ | 99,1% thành công | Lưu lượng phiên bản mới chỉ chiếm 5% |
| Synthetic browser desktop | Pass | Dùng phiên bản web, không chạy mobile flow |
| Synthetic mobile flow | Fail 3/4 lần | Cần kiểm tra test fixture và vùng |
| Support | 9 ticket “đăng nhập quay vòng” | Có thể có ticket trùng |
| SSO partner | Tăng lỗi callback redirect URI ở client mới | Chưa rõ lỗi phía app hay phía đối tác |
| Logs từ identity-api | Không có exception đáng kể | Phần lỗi có thể xảy ra trước API |

**Nhiệm vụ:**

1. Chọn hai nguồn **đo trực tiếp triệu chứng** và hai nguồn **chẩn đoán nguyên nhân**. Giải thích vì sao HTTP 5xx/CPU bình thường không phản bác RUM.
2. Chỉ ra ít nhất hai cặp tín hiệu **không độc lập hoàn toàn** và một phép xác minh bổ sung có tính độc lập cao hơn.
3. Viết một câu mô tả tác động đã biết, phân biệt điều đã xác minh và điều chưa biết.
4. Đề xuất thứ tự năm phép kiểm chứng để khoanh vùng theo phiên bản, thiết bị, callback và đường đi request.
5. Đưa ra quyết định mở incident hoặc tiếp tục kiểm chứng theo rủi ro, nêu owner và thời điểm đánh giá lại.
6. Đề xuất giảm thiểu có điều kiện, tiêu chí phục hồi và thông điệp cập nhật cho bộ phận hỗ trợ.
7. Chọn ba cải tiến runbook/telemetry để lần sau ít phải tranh luận giữa các nguồn hơn.

### 16.2. Gợi ý đáp án

**Câu 1.** RUM theo phiên bản và synthetic mobile đo trực tiếp khả năng hoàn tất đăng nhập; support phản ánh trải nghiệm thật, dù thiên lệch theo người báo. SSO partner callback errors và logs/traces redirect giúp điều tra cơ chế. HTTP 5xx từ identity-api không thấy client bị login loop hoặc callback thất bại trước khi vào API.

**Câu 2.** Dashboard RUM toàn dịch vụ và RUM theo phiên bản cùng xuất phát từ một pipeline; CPU và HTTP 5xx dù khác metric vẫn chỉ quan sát cùng backend, không chứng minh mobile journey hoàn tất. Synthetic mobile chạy một luồng gần giống nhưng fixture có thể chung với RUM không? Cần kiểm tra. Một thử nghiệm độc lập tốt là đăng nhập bằng **thiết bị/tài khoản kiểm thử có kiểm soát ở v5.4**, xác minh session thật và đối chiếu log callback của SSO partner tại cùng thời điểm.

**Câu 3.** Ví dụ: “Từ sau rollout v5.4, một tập người dùng mobile gặp login loop; RUM ghi nhận 18% hành trình phiên bản mới không hoàn tất trong khoảng đo, synthetic mobile có thất bại và support nhận phản ánh tương tự. Phạm vi chính xác và nguyên nhân callback vẫn đang kiểm chứng.”

**Câu 4.** Kiểm tra độ mới/số mẫu RUM; phân nhóm theo thiết bị, vùng và version; tái hiện trên thiết bị kiểm thử; so sánh redirect URI và session/token flow ở bản cũ/mới; xác minh log/trace và mã lỗi thực tế tại SSO partner. Kiểm tra thay đổi deploy/flag cùng mốc.

**Câu 5.** Nếu đăng nhập là hành trình thiết yếu, RUM 18% thất bại ở cohort rollout và xác minh độc lập phù hợp có thể đủ để **mở incident theo chính sách**, dù toàn cục còn tốt. Severity phụ thuộc người dùng bị ảnh hưởng, khả năng lan rộng và workaround. Nếu chưa đủ mẫu, vẫn cần owner, mốc kiểm chứng sớm và điều kiện escalate; không gạt bỏ vì chỉ 5% rollout.

**Câu 6.** Cân nhắc tạm dừng rollout/rollback hoặc sửa cấu hình redirect đã được kiểm chứng; tránh đổi endpoint SSO hàng loạt khi chưa rõ phạm vi. Xác nhận RUM v5.4 phục hồi, mobile synthetic pass trong nhiều lần, đăng nhập thật có session hoạt động, ticket mới giảm và không còn vòng lặp ở nhóm bị ảnh hưởng. Support truyền thông đúng nhóm, không khẳng định root cause chưa xác nhận.

**Câu 7.** Bổ sung SLI login **theo app version**, synthetic mobile kiểm tra bước cuối, và runbook bảng đối chiếu lỗi redirect SSO với RUM/log/traces. Diễn tập tình huống dashboard backend xanh nhưng một cohort mobile thất bại, có owner và điều kiện nghiệm thu.

## 17. Runbook rút gọn để dùng trong ca trực

```text
TRIGGER
- SLI/RUM/synthetic cảnh báo triệu chứng người dùng
- Support hoặc đối tác báo lỗi đáng tin
- Metrics/logs/traces bất thường, nguy cơ mất dữ liệu hoặc capacity
- Telemetry mất hoặc các nguồn quan sát bất đồng

NORMALIZE
1. Ghi journey, thời điểm, cửa sổ, timezone, source và cohort.
2. Chốt định nghĩa kết quả tốt/xấu, tử số/mẫu số và số mẫu.
3. Kiểm tra nguồn đo còn cập nhật; xác định sampling và độ trễ.
4. Ghi điểm mù, mâu thuẫn và nguồn cùng phụ thuộc.

CORROBORATE
5. Đo tác động thật qua SLI/domain outcome/client journey.
6. Chọn kiểm chứng ngoài vào độc lập phù hợp.
7. So sánh cohort lỗi/khỏe và phạm vi ảnh hưởng.
8. Dùng logs/traces/change timeline để thử giả thuyết.
9. Lưu bảng evidence: observed / hypothesis / unknown / next test.

DECIDE
10. Escalate ngay khi có tác động/rủi ro nghiêm trọng.
11. Với tín hiệu chưa rõ, giao owner và mốc kiểm tra lại.
12. Incident Commander phân công điều tra, mitigation, truyền thông.

RECOVER
13. Xác nhận triệu chứng ban đầu đã hết theo đúng cohort.
14. Xác nhận từ một hoặc nhiều nguồn độc lập phù hợp.
15. Đối soát dữ liệu, backlog, giao dịch pending và hậu quả tồn.
16. Ghi thời điểm, cập nhật support/đối tác và kết thúc theo policy.

IMPROVE
17. Postmortem không đổ lỗi: lỗ hổng phát hiện, nguồn gây hiểu nhầm.
18. Cập nhật SLI, synthetic, runbook, dashboard, ownership.
19. Diễn tập lại ca nguồn mâu thuẫn và ca mất telemetry.
```

### Checklist trước khi kết luận về sự cố

- [ ] Tín hiệu mô tả đúng hành trình người dùng và có dữ kiện tác động.
- [ ] Đã so sánh cùng khoảng thời gian, timezone và cohort.
- [ ] Có định nghĩa `good/bad`, mẫu số, số lượng và chính sách retry.
- [ ] Đã kiểm tra hệ đo không thiếu dữ liệu hoặc giữ mẫu cũ.
- [ ] Đã nhận diện nguồn nào cùng phụ thuộc và nguồn nào thực sự bổ sung góc nhìn.
- [ ] Có nguồn kiểm chứng độc lập hoặc kế hoạch kiểm chứng cụ thể, kèm giới hạn.
- [ ] Phân biệt quan sát, giả thuyết, nguyên nhân đã xác nhận và quyết định.
- [ ] Đã xét rủi ro cao mà không yêu cầu đủ số dashboard đỏ.
- [ ] Có on-call/Incident Commander/owner và thời điểm cập nhật phù hợp.
- [ ] Có tiêu chí phục hồi dựa trên kết quả người dùng và xử lý hậu quả tồn.
- [ ] Có dữ liệu và phân quyền phù hợp, không để lộ PII/secrets trong kênh chung.
- [ ] Có action item cải tiến khi nguồn xung đột hoặc cảnh báo bỏ sót tác động.

## 18. Ghi nhớ

**Đối chiếu tín hiệu là kiểm tra những điều các nguồn thực sự chứng minh, trong đúng phạm vi và đúng thời gian, chứ không phải đếm số màn hình xanh hay đỏ.** Metrics cung cấp quy mô và xu hướng; logs/traces cho đường đi và cơ chế; synthetic/RUM cho góc nhìn ngoài vào; dữ liệu nghiệp vụ, hỗ trợ khách hàng và đối tác giúp xác nhận kết quả người dùng nhận được. Hãy chuẩn hóa định nghĩa, đánh giá chất lượng và tính độc lập, giữ rõ điều chưa biết, kiểm chứng giả thuyết bằng nguồn phù hợp và quyết định ứng phó theo **tác động cùng rủi ro thực tế**. Những kết luận đó giúp Incident Commander điều phối kịp thời, truyền thông trung thực, giảm thiểu an toàn, xác nhận khôi phục đủ chiều và cải tiến runbook qua postmortem không đổ lỗi.
