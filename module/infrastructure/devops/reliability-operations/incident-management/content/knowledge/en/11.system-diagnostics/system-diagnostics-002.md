# Xây dựng giả thuyết có thể kiểm chứng thay vì sửa theo phỏng đoán

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt **quan sát**, **suy luận**, **giả thuyết nhân quả**, **hành động giảm thiểu** và **kết luận đã được kiểm chứng** khi điều tra sự cố dịch vụ.
- Viết một giả thuyết có cơ chế kỹ thuật, phạm vi, dự đoán đo được, dấu hiệu bác bỏ và cách thử an toàn.
- Thiết kế phép kiểm tra dựa trên metrics, logs, distributed traces, cấu hình và sự kiện thay đổi; biết cách xử lý tín hiệu không đầy đủ hoặc mâu thuẫn.
- Giảm số lần thử-sai trên production bằng cách ưu tiên bằng chứng phân biệt giữa các giả thuyết, kiểm soát rủi ro và phối hợp với **Incident Command**.
- Chuyển tri thức thu được thành bản ghi quyết định, xác nhận khôi phục, postmortem không đổ lỗi và cải tiến runbook/diễn tập.

## 1. Sửa theo phỏng đoán nguy hiểm ở đâu?

Khi sự cố xảy ra, một nhóm có thể thấy p95 của API tăng và lập tức tăng số replica; thấy lỗi kết nối thì tăng timeout; thấy bản phát hành vừa diễn ra thì rollback. Các hành động đó *có thể* đúng, nhưng nếu không có lập luận kiểm chứng, đội dễ thay đổi nhiều biến cùng lúc, che dấu điểm nghẽn hoặc tạo thêm tải do retry.

Trong quản lý sự cố (*incident management*), điều cần ưu tiên là **giảm tác động đến người dùng và phục hồi an toàn**. Chẩn đoán có phương pháp giúp đưa ra hành động nhanh hơn vì mỗi bước giải quyết một câu hỏi cụ thể. Không phải đợi tìm được nguyên nhân gốc mới được giảm thiểu: đối với incident nghiêm trọng, giảm thiểu và điều tra có thể diễn ra song song dưới sự điều phối của Incident Commander.

Cần gọi tên rõ năm loại phát biểu thường bị trộn lẫn:

| Loại phát biểu | Ví dụ trong sự cố checkout | Điều cần tránh |
| --- | --- | --- |
| **Quan sát** | “Trong 5 phút gần nhất, tỷ lệ HTTP 5xx của checkout là 8% theo dashboard X.” | Bỏ qua nguồn, cửa sổ thời gian, mẫu và phạm vi. |
| **Suy luận** | “Nhiều request có vẻ đang chờ downstream.” | Trình bày suy luận như sự thật đã chứng minh. |
| **Giả thuyết** | “Retry mới ở checkout làm tăng số lời gọi sang inventory và gây nghẽn hàng đợi.” | Nêu cơ chế mà không chỉ ra kết quả dự đoán hoặc cách bác bỏ. |
| **Hành động** | “Rollback cấu hình retry theo runbook.” | Nghĩ rằng hành động thành công tự động chứng minh toàn bộ nguyên nhân gốc. |
| **Kết luận có mức tin cậy** | “Sau rollback, retry/request và latency giảm đồng thời; dữ liệu ủng hộ retry amplification là yếu tố góp phần chính.” | Kết luận chắc chắn về nguyên nhân duy nhất khi vẫn còn bằng chứng thiếu. |

**“Máy chủ đang CPU cao” là một quan sát. “CPU cao gây timeout” là một giả thuyết. “Tăng CPU sẽ chữa timeout” là một dự đoán cần kiểm tra.** Tách riêng ba điều này giúp đội tránh bước nhảy từ biểu đồ đến hành động.

## 2. Một giả thuyết tốt phải có khả năng bị bác bỏ

Một giả thuyết hữu ích không chỉ giải thích điều đã thấy; nó phải dự đoán **một quan sát tiếp theo** mà nếu không xuất hiện sẽ làm giảm độ tin cậy của giả thuyết.

Có thể dùng cấu trúc:

> **Nếu** [cơ chế X] đang gây [triệu chứng Y] trong [phạm vi/thời gian Z], **thì** khi so sánh [nhóm/cửa sổ điều kiện], ta sẽ quan sát [dấu hiệu P] và [dấu hiệu Q]. **Nếu không thấy** [P/Q] với dữ liệu đủ chất lượng, hoặc thấy [dấu hiệu phản chứng R], ta sẽ hạ mức tin cậy và chuyển hướng kiểm tra.

Một giả thuyết hoàn chỉnh có sáu thành phần:

1. **Triệu chứng cần giải thích:** lỗi người dùng nào, ở endpoint/hành trình nào, bắt đầu từ khi nào, mức ảnh hưởng bao nhiêu?
2. **Cơ chế nhân quả:** ví dụ retry làm tăng fan-out → hàng đợi dài → timeout. Đặt rõ các mắt xích trung gian, không chỉ nêu tên dịch vụ.
3. **Phạm vi dự đoán:** phiên bản, khu vực, tenant, route, kiểu request hoặc loại phụ thuộc nào bị tác động?
4. **Dấu hiệu kỳ vọng:** metrics, span, log hoặc biến cấu hình nào phải tăng/giảm; có thể so với baseline nào?
5. **Dấu hiệu bác bỏ:** điều gì, nếu được đo đáng tin cậy, khiến giả thuyết khó đúng?
6. **Phép kiểm tra và điều kiện an toàn:** thu thập bằng chứng thế nào, ai phụ trách, điểm dừng, phương án rollback và kết quả được đánh giá theo tiêu chí gì?

Ví dụ thay một nhận định mơ hồ bằng giả thuyết kiểm chứng được:

| Nhận định ban đầu | Giả thuyết có thể kiểm chứng |
| --- | --- |
| “Database hỏng.” | “Sau thay đổi truy vấn tạo đơn lúc 13:55, truy vấn ghi trên `order-db` tăng thời gian chờ khóa; nếu đúng, request lỗi có span chờ DB dài, lock wait tăng và cùng truy vấn trên bản cũ không có biểu hiện này.” |
| “Inventory quá tải.” | “Bản `checkout-api` mới retry tối đa ba lần cho một thao tác inventory; nếu đúng, số outbound attempts trên mỗi checkout tăng riêng ở phiên bản mới, và giảm sau khi ngừng chính sách retry đó.” |
| “Network chập chờn.” | “Lưu lượng đến một vùng mạng cụ thể có TCP retransmission và connection timeout tăng, trong khi cùng thao tác ở vùng khác bình thường; nếu đúng, lỗi phân bố theo đường mạng thay vì theo route nghiệp vụ.” |
| “Cache gây chậm.” | “Cache hit rate của nhóm key checkout giảm sau khi đổi TTL, dẫn đến số truy vấn DB trên mỗi checkout tăng và DB chờ nhiều hơn; nhóm key không đổi TTL phải ít chịu tác động hơn.” |

Không đặt mục tiêu “chứng minh bằng mọi giá”. Một phép thử có giá trị nhất khi nó **phân biệt được những giải thích đang cạnh tranh**. Giả thuyết có thể đúng một phần: lỗi timeout ban đầu và việc retry khuếch đại lỗi có thể là hai mắt xích khác nhau của cùng một incident.

### 2.1. Bằng chứng âm không đồng nghĩa sự vắng mặt

“Không thấy lỗi trong log” chưa đủ để bác bỏ giả thuyết nếu log bị lấy mẫu, mất vì pipeline trễ, level log không phù hợp, đồng hồ lệch hoặc trace context không truyền qua message queue. Trước khi dùng *không thấy P* làm phản chứng, hãy hỏi:

- Hệ thống có **phải** phát ra P nếu cơ chế xảy ra không?
- P có được thu thập đầy đủ ở đúng service, phiên bản, instance, vùng và thời gian không?
- Có bỏ sót những request thất bại trước khi phát metrics/logs không?
- Khối lượng mẫu và độ phân giải thời gian có đủ để quan sát khác biệt không?

Nếu không đáp ứng, trạng thái đúng là **chưa đủ bằng chứng**, không phải **đã bác bỏ**.

### 2.2. Ghi mức tin cậy và cách cập nhật

Thay vì đóng khung tất cả thành “đúng/sai”, có thể ghi **thấp / trung bình / cao**, đi kèm lý do và phần chưa biết. Ví dụ:

- *Thấp:* chỉ có một thay đổi cấu hình diễn ra gần thời điểm lỗi.
- *Trung bình:* trace cho thấy thời gian chờ đúng thành phần nghi ngờ, lặp lại trên nhiều request.
- *Cao:* có cơ chế rõ, biểu hiện tương ứng ở nhiều nguồn telemetry, khác biệt giữa nhóm chịu/không chịu thay đổi, và phản ứng sau giảm thiểu phù hợp với dự đoán.

Các mức trên là hướng dẫn giao tiếp, **không phải xác suất thống kê**. Nếu hệ thống có ít dữ liệu hoặc nhiều thay đổi cùng lúc, mức tin cậy phải phản ánh giới hạn đó.

## 3. Sổ giả thuyết: giữ cho điều tra có trí nhớ và có trách nhiệm

Trong incident có nhiều người cùng tham gia, cần một bảng hoặc bản ghi ngắn để tránh lặp lại phép thử, đẩy giả thuyết chưa xác nhận thành sự thật, hoặc đánh mất lý do ra quyết định. Mỗi giả thuyết nên có ID, người phụ trách và trạng thái.

Ví dụ bản ghi giả định (định dạng YAML để minh họa, **không phải cấu hình triển khai**):

```yaml
id: H-02
symptom: "Checkout p95 tăng và nhiều request timeout"
scope: "Web checkout; region ap-southeast; phiên bản checkout-api v2.10"
mechanism: >
  Retry tới inventory-service tăng từ tối đa 1 lên 3 attempts,
  khuếch đại tải và làm inventory queueing tăng.
predictions:
  - "Outbound inventory attempts / checkout tăng ở v2.10"
  - "Trace lỗi có nhiều inventory client spans cùng logical operation"
  - "Sau rollback retry policy, attempts và queueing giảm"
would_weaken:
  - "Attempts / checkout không đổi dù instrumentation đủ"
  - "Lỗi tăng trước khi retry policy được kích hoạt"
safe_check: >
  So sánh metrics và traces của v2.10 với v2.9 cùng route,
  vùng và cửa sổ thời gian; kiểm tra sự kiện cấu hình.
owner: "Người phụ trách điều tra"
confidence: "Trung bình - chờ đối chiếu request và version"
status: "Đang kiểm tra"
evidence: "Dashboard, trace IDs và change event trong incident timeline"
```

Các giá trị như `v2.10` hay `ap-southeast` chỉ là ví dụ giả định. Trong thực tế, mã liên kết và artifact phải trỏ đến dữ liệu của chính incident; không chép token hoặc dữ liệu cá nhân vào sổ.

Trạng thái có ích: **chưa kiểm tra → đang kiểm tra → được ủng hộ / yếu đi / bị bác bỏ / chưa thể kết luận**. Ghi lại *đã đo gì* và *điều gì làm thay đổi mức tin cậy*. Khi một giả thuyết bị bác bỏ, giữ lại kết quả để người khác không lặp cùng hướng điều tra.

### 3.1. Bảng giả thuyết đối chứng

Giả sử `checkout-api` chậm. Bắt đầu với tối đa vài giả thuyết phân biệt được, không cần liệt kê hàng chục khả năng:

| ID | Cơ chế khả dĩ | Dự đoán mang tính phân biệt | Bằng chứng làm yếu |
| --- | --- | --- | --- |
| H1 | `order-db` chờ khóa | Span ghi DB chiếm phần lớn thời gian, lock wait và transaction duration tăng | DB spans và lock wait không đổi trong mẫu lỗi. |
| H2 | Retry checkout → inventory khuếch đại tải | Outbound attempts / checkout tăng, đặc biệt ở phiên bản áp dụng retry mới | Attempts ổn định, trace không có retry và telemetry đầy đủ. |
| H3 | Lưu lượng checkout thực sự tăng | Inbound checkout requests tăng cùng tỷ lệ với outbound inventory attempts | Inbound checkout requests ổn định nhưng outbound attempts tăng bất tương xứng. |

Đừng dành toàn bộ thời gian kiểm tra giả thuyết có nhiều người tin nhất. Hãy chọn phép đo **phân biệt H1/H2/H3 nhanh nhất với ít rủi ro nhất**.

## 4. Vòng điều tra: từ triệu chứng đến quyết định có thể kiểm chứng

```mermaid
flowchart TD
    A[Đo tác động người dùng và mức severity] --> B[Giữ timeline và baseline]
    B --> C[Đề xuất một vài giả thuyết có cơ chế]
    C --> D[Viết dự đoán và dấu hiệu bác bỏ]
    D --> E{Có phép kiểm tra an toàn, đủ phân biệt?}
    E -- Có --> F[Thu thập bằng chứng hoặc thực hiện thay đổi có kiểm soát]
    E -- Chưa --> G[Chọn quan sát thụ động / đánh dấu chưa biết]
    G --> F
    F --> H{Dữ liệu ủng hộ giả thuyết?}
    H -- Có --> I[Tăng mức tin cậy, chọn giảm thiểu phù hợp]
    H -- Không --> J[Hạ mức tin cậy, sửa hoặc loại giả thuyết]
    H -- Không rõ --> K[Kiểm tra chất lượng telemetry và yếu tố nhiễu]
    J --> C
    K --> D
    I --> L[Đo phục hồi end-to-end và ghi quyết định]
```

Biểu đồ mô tả vòng học từ bằng chứng. Khi tác động cao, một nhánh **giảm thiểu khẩn cấp** có thể được thực hiện ngay từ bước đầu, trong khi nhóm điều tra tiếp tục xây dựng giả thuyết. Thứ tự kiểm tra phụ thuộc vào severity và runbook.

### Bước 1. Đo triệu chứng tại ranh giới người dùng

Ghi hành trình hỏng, tỷ lệ hoàn thành, tỷ lệ lỗi, độ trễ, thời điểm bắt đầu, vùng/phiên bản và nhóm bị ảnh hưởng. So với baseline cùng khung giờ hoặc điều kiện lưu lượng tương đương. Cần nói rõ mẫu nào là **thành công nghiệp vụ**; HTTP `200` hoặc `202` chưa chắc nghĩa là quy trình bất đồng bộ đã hoàn tất.

Nếu SLI/SLO và quy trình phân loại severity của tổ chức cho thấy sự cố nghiêm trọng, kích hoạt Incident Command theo quy định: phân vai điều phối, người thực hiện thay đổi, người điều tra, người truyền thông và người ghi timeline. Không để cuộc điều tra cạnh tranh với ưu tiên phục hồi.

### Bước 2. Tìm điểm phân kỳ và giữ đồng hồ tham chiếu

So sánh request khỏe và lỗi trong cùng route, phiên bản, vùng và thời gian gần nhau; kiểm tra span nào bắt đầu chậm, queue nào tăng và service nào đang chờ downstream. Dùng đồng thời:

- **Metrics:** tỷ lệ lỗi, tốc độ request, p95/p99, queue depth, connection pool, retry count, saturation và SLI nghiệp vụ.
- **Distributed traces:** span cha/con, fan-out, số attempts, latency từng lời gọi và critical path; ghi lại trace sampling rate.
- **Structured logs:** operation, error type, request/correlation ID, version, instance, thông tin trạng thái *đã che dữ liệu nhạy cảm*.
- **Thay đổi hệ thống:** deployment, feature flag, policy retry/timeout, autoscaling, schema, tài nguyên và trạng thái nhà cung cấp.

Đặt mọi dữ kiện trên một timeline với múi giờ và độ trễ ingest rõ ràng. Hai sự kiện cùng xuất hiện không đủ chứng minh quan hệ nhân quả; cần cơ chế trung gian và phép đối chứng.

### Bước 3. Chọn kiểm tra dựa trên giá trị thông tin và rủi ro

Hãy hỏi: **Nếu kết quả là A thì sẽ xử lý khác với kết quả B không?** Nếu cả hai kết quả đều dẫn đến cùng một hành động, phép thử đó ít hữu ích cho quyết định hiện tại.

| Phương pháp kiểm tra | Cách áp dụng | Giới hạn cần ghi |
| --- | --- | --- |
| Quan sát thụ động | Đọc metrics, logs, traces và lịch sử thay đổi. | Sampling, nhãn thiếu, cardinality hoặc lag telemetry có thể che tín hiệu. |
| So sánh nhóm/phiên bản | So request cùng loại trên bản cũ/mới, vùng bị ảnh hưởng/không bị ảnh hưởng. | Cohort khác nhau về tải, cấu hình hoặc loại người dùng là biến gây nhiễu. |
| So sánh trước/sau | Quan sát chỉ số trước và sau một thay đổi đã được phê duyệt. | Lưu lượng, autoscaling hoặc sự kiện ngoài có thể đổi cùng thời điểm. |
| Canary hoặc feature flag | Thay đổi một biến trên phạm vi nhỏ, có giám sát và đường quay lại. | Chỉ dùng khi runbook/IC cho phép, đã đánh giá rủi ro, tránh thử gây thêm tác động. |
| Rollback phục vụ giảm thiểu | Quay về trạng thái đã biết an toàn khi tác động cần khống chế nhanh. | Phục hồi sau rollback ủng hộ liên hệ, nhưng không luôn xác nhận một nguyên nhân duy nhất. |
| Synthetic transaction an toàn | Kiểm tra end-to-end với dữ liệu thử, sandbox hoặc yêu cầu idempotent. | Không tạo giao dịch tiền thật/đơn hàng thật lặp lại hay tải đột biến trên production. |

Không thực hiện các thử nghiệm tạo lỗi chủ động trên hệ thống đang gặp incident chỉ để củng cố một giả thuyết. Các phương pháp như ngắt mạng, chặn DB hoặc tăng traffic có thể phù hợp trong diễn tập có kiểm soát, nhưng không nên tự ý dùng trong ứng cứu đang ảnh hưởng người dùng.

### Bước 4. Đặt tiêu chí *trước* khi xem kết quả

Để tránh chọn bằng chứng theo ý mình, xác định sẵn:

- **Metric chính:** ví dụ số inventory attempts trên mỗi checkout, tỷ lệ hoàn thành checkout, p95 và tỷ lệ lỗi.
- **Khoảng đo:** 5 phút hoặc một khoảng phù hợp với tốc độ lưu lượng/độ trễ pipeline; cần đủ request để so sánh.
- **Đối chứng:** version hoặc nhóm ít chịu tác động, baseline trước thay đổi, các bước khác trong user journey.
- **Tiêu chí ủng hộ/bác bỏ:** hướng và cỡ thay đổi có ý nghĩa; dấu hiệu nào phải xuất hiện ở mắt xích trung gian.
- **Guardrails:** tỉ lệ lỗi, saturation, backlog, trạng thái giao dịch và ảnh hưởng đến người dùng; ai có quyền dừng/rollback.

Tránh đặt ngưỡng tùy tiện sau khi đã biết dữ liệu. Nếu mẫu quá nhỏ, diễn giải là **chưa đủ kết luận**.

### Bước 5. Cập nhật trạng thái bằng chứng và quyết định

Kết quả nên ghi theo công thức: **đã làm gì → thấy gì → kết luận hẹp nhất có cơ sở → chưa biết gì → hành động tiếp theo**.

Ví dụ:

> “So sánh 20 trace cùng route ở hai phiên bản cho thấy nhóm v2.10 có nhiều inventory attempts hơn; metrics theo version cũng tăng cùng hướng. Điều này ủng hộ giả thuyết retry khuếch đại tải. Chưa biết vì sao xuất hiện timeout đầu tiên. Đề xuất quay lại cấu hình retry trước phát hành theo runbook, đồng thời theo dõi tỷ lệ hoàn thành checkout và backlog.”

Đừng cố gán phần trăm xác suất chính xác cho giả thuyết nếu không có mô hình và dữ liệu phù hợp. Lưu lại những kết quả trái với kỳ vọng; đó là thông tin giúp thu hẹp điều tra.

## 5. Case study giả định: retry khuếch đại lỗi checkout

> **Toàn bộ hệ thống, thời điểm và số liệu dưới đây là giả định**, phục vụ luyện tư duy kiểm chứng. Không dùng làm baseline vận hành thực tế.

### 5.1. Triệu chứng và các giả thuyết cạnh tranh

Lúc **14:05**, p95 của `POST /checkout` tăng từ **0,8 giây lên 5,4 giây**, tỷ lệ lỗi tăng từ **0,4% lên 8,8%**. Người dùng báo checkout đứng chờ hoặc timeout. Lưu lượng yêu cầu checkout ở ranh giới API tương đối ổn định khoảng **300 request/phút**. Lúc **14:00**, phiên bản `checkout-api` v2.10 được triển khai và thay chính sách retry khi gọi `inventory-service` từ tối đa **1** lên tối đa **3 attempts** (tính cả lần đầu).

Các giả thuyết ban đầu:

- **H1 — DB ghi đơn bị nghẽn:** checkout chờ khóa hoặc connection pool tại `order-db`.
- **H2 — Retry amplification:** checkout phiên bản mới tạo nhiều lần gọi inventory cho cùng một thao tác, khiến hàng đợi inventory tăng và đẩy độ trễ lên.
- **H3 — Lưu lượng người dùng tăng thật:** nhiều checkout mới tạo tải chính đáng khiến inventory chậm, độc lập với thay đổi retry.

Cả ba đều hợp lý tại thời điểm báo động. **Lịch sử deploy gần nhất là một manh mối, chưa phải kết luận.**

### 5.2. Dự đoán trước khi xem kết quả

| Giả thuyết | Nếu đúng thì phải thấy | Nếu không thấy, cần xem lại |
| --- | --- | --- |
| H1 | Trace checkout chậm ở `order-db`, DB lock wait/connection acquire tăng cùng thời điểm | DB spans vẫn ngắn, không có saturation ở nhóm giao dịch bị lỗi. |
| H2 | Số inventory outbound attempts trên mỗi checkout tăng ở v2.10; trace có retry; queue/latency inventory tăng theo | Tỷ lệ attempts không đổi giữa các phiên bản và không có dấu vết retry với telemetry đủ. |
| H3 | Số user checkout hợp lệ/giây hoặc số đơn khởi tạo tăng, cùng số lượt gọi inventory tương ứng | Lưu lượng checkout ổn định nhưng outbound inventory attempts tăng bất tương xứng. |

Nếu muốn định lượng retry amplification với Prometheus, một truy vấn **minh họa** là:

```promql
# Số lời gọi inventory trên một request checkout, xấp xỉ theo rate
sum(rate(http_client_requests_total{
  service="checkout-api", peer_service="inventory-service"
}[5m]))
/
clamp_min(
  sum(rate(http_server_requests_total{
    service="checkout-api", route="/checkout"
  }[5m])),
  0.001
)
```

Truy vấn này giả định mỗi checkout cần đúng một thao tác inventory logic; nếu có nhiều nhánh hoặc fan-out hợp lệ, phải chỉnh mẫu số hoặc dùng `logical_operation_id` để đo **attempts mỗi thao tác logic**. Tên metric và nhãn phụ thuộc instrumentation thực tế, độ trễ telemetry cũng có thể khiến hai chuỗi đo chưa đồng bộ. Không dùng công thức này để so user journey có xử lý bất đồng bộ mà chưa thiết kế phép đo tương ứng.

### 5.3. Bằng chứng thu được

Đội kiểm tra metrics từ cùng một khu vực và nhóm request, đồng thời lấy trace thành công/thất bại ở cả v2.9 và v2.10. Dữ liệu giả định:

| Chỉ số | 13:45 (trước deploy) | 14:05 (đang lỗi) | 14:20 (sau rollback) |
| --- | ---: | ---: | ---: |
| Checkout requests/phút | 300 | 300 | 295 |
| Inventory attempts / checkout logic | 1,0 | 2,7 | 1,0 |
| Checkout p95 | 0,8 giây | 5,4 giây | 1,0 giây |
| Checkout HTTP 5xx | 0,4% | 8,8% | 0,7% |
| Inventory p95 | 0,20 giây | 1,90 giây | 0,25 giây |

Trong trace có trường `attempt_number`, những request thất bại thường hiển thị nhiều lời gọi inventory cho cùng `logical_operation_id`; ở `order-db`, span và lock-wait không tăng. Các kết quả đó:

- **Làm yếu H1:** không thấy thời gian chờ DB tương ứng với checkout chậm, với điều kiện trace và DB metrics đủ bao phủ.
- **Ủng hộ H2:** attempts tăng gần ba lần trên cùng một thao tác trong khi request người dùng đầu vào ổn định; hàng đợi inventory và độ trễ cùng tăng.
- **Làm yếu H3:** đầu vào không tăng tương ứng với outbound attempts. Vẫn cần xem có nguồn tải khác gọi inventory trực tiếp hay không.

Một lưu ý quan trọng: **H2 có thể là cơ chế khuếch đại, chưa chắc là nguồn kích hoạt timeout đầu tiên**. Ngay cả khi retry làm xấu sự cố, cần xem điều kiện nào tạo lỗi đầu tiên: timeout policy quá gắt, mạng chập chờn, cache miss hay saturation có trước.

### 5.4. Quyết định, giảm thiểu và xác nhận

Vì tác động đã lớn, Incident Commander thống nhất **rollback retry policy** về cấu hình đã biết an toàn theo runbook. Người vận hành thực hiện một thay đổi có ghi thời điểm và phương án quay lại; người ghi timeline lưu quyết định. Không thử tăng thêm retry hoặc cố tạo lỗi để “chứng minh”.

Sau rollback giả định lúc **14:12**, đội tiếp tục đo đến **14:20**: attempts/checkout trở về khoảng 1,0, latency inventory và checkout giảm, HTTP 5xx tiến gần baseline. Các chỉ số trên **ủng hộ giả thuyết retry amplification là yếu tố góp phần đáng kể**, đồng thời chứng minh biện pháp đã giúp giảm tác động tại thời điểm đo. Tuy nhiên cần kiểm tra thêm:

1. **Tỷ lệ hoàn thành checkout theo nghiệp vụ**, không chỉ HTTP 5xx và p95.
2. **Các đơn hàng đang pending**, xử lý retry/idempotency, giao dịch tồn hoặc trạng thái chưa chắc chắn.
3. **Các nhóm người dùng và vùng khác**, tránh dashboard tổng hợp che sự cố cục bộ.
4. **Khoảng thời gian ổn định đủ lâu** theo lưu lượng, backlog và quy định đóng incident.
5. **Nguyên nhân của lỗi ban đầu** và tác động của cơ chế retry để đưa vào postmortem.

Không nên tuyên bố “lỗi hoàn toàn do người triển khai retry” trong postmortem. Thiết kế timeout, giới hạn đồng thời, cảnh báo saturation, thiếu thử nghiệm tải hoặc cơ chế rollout đều là các yếu tố hệ thống cần đánh giá theo cách **không đổ lỗi**.

## 6. Phân biệt kiểm định giả thuyết với thử thay đổi trên production

Chẩn đoán có kiểm chứng **không yêu cầu** đội phải thay đổi production mỗi lần có một giả thuyết. Nhiều bằng chứng phân biệt được thu thập an toàn qua quan sát. Việc thực hiện thay đổi để kiểm tra chỉ hợp lý khi lợi ích đối với quyết định lớn hơn rủi ro và nằm trong quyền hạn vận hành.

### 6.1. Thứ tự ưu tiên theo mức tác động

1. **Tác động cao hoặc đang lan rộng:** ưu tiên cô lập, rollback, chuyển lưu lượng hoặc chế độ suy giảm an toàn theo runbook/Incident Command; đo phục hồi và ghi nhận các quan sát cho phân tích sau.
2. **Tác động có kiểm soát:** dùng telemetry hiện có và đối chiếu cohort; cân nhắc canary, feature flag hoặc điều chỉnh có giới hạn khi có guardrails rõ ràng.
3. **Sau khôi phục:** tái hiện trong staging/lab, kiểm thử tải và chaos exercise có điều kiện an toàn; hoàn thiện cơ chế, quy tắc cảnh báo và phòng ngừa.

Ngay cả thao tác tưởng như “read-only” (truy vấn log hoặc database quá lớn, lấy toàn bộ traces, debug với logging dày) cũng có thể làm tăng tải trên hệ thống gặp sự cố. Ưu tiên các truy vấn có giới hạn, dữ liệu được lấy mẫu hợp lý và dashboard sẵn có.

### 6.2. Bộ điều kiện cho một thử nghiệm có kiểm soát

Một quyết định thử nghiệm tốt nêu được:

| Thành phần | Ví dụ |
| --- | --- |
| **Biến thay đổi** | Tắt retry bằng feature flag cho một cohort nhỏ, giữ timeout và version khác như cũ. |
| **Cohort/đối chứng** | Cùng vùng, route, phương thức thanh toán; phân phối traffic tương đương. |
| **Dự đoán chính** | Outbound attempts/checkout giảm và p95 inventory giảm ở cohort thử. |
| **Guardrails** | Tỷ lệ thanh toán thất bại, timeout, backlog, saturations và trạng thái giao dịch. |
| **Điều kiện dừng** | Guardrail xấu đi hoặc dữ liệu không đủ tin cậy; rollback ngay theo runbook. |
| **Phê duyệt và người thao tác** | Quyền hạn theo chính sách vận hành; IC phối hợp khi incident nghiêm trọng. |
| **Đọc kết quả** | Quan sát trong khoảng đủ mẫu, ghi thời điểm thay đổi và các biến khác cùng xảy ra. |

Nếu hệ thống thanh toán không an toàn để làm thử nghiệm một phần, **không dùng canary chỉ vì muốn có dữ liệu đối chứng**. Lựa chọn rollback đã được kiểm chứng và phân tích hậu sự cố trong môi trường riêng có thể hợp lý hơn.

### 6.3. Vì sao phép thử có thể đánh lừa?

- **Selection bias:** request ở nhóm canary đơn giản hơn nhóm đối chứng, nên p95 thấp hơn không chứng minh thay đổi có tác dụng.
- **Confounding:** autoscaler tăng replica trong lúc rollback; cả hai có thể làm latency giảm.
- **Regression to the mean:** lỗi tăng đột ngột rồi tự hạ; so ngay tại đỉnh sự cố có thể khiến mọi hành động trông hữu hiệu.
- **Survivorship bias:** chỉ quan sát các request hoàn thành; những request timeout trước khi ghi log bị bỏ sót.
- **Multiple changes:** tăng timeout, cache TTL và replica cùng lúc khiến khó gắn kết quả với một cơ chế.
- **Metric mismatch:** đếm HTTP response thay cho kết quả nghiệp vụ, hoặc so histogram khác loại/đơn vị.

Cách xử lý là giữ timeline rõ, ưu tiên một biến thay đổi tại một thời điểm khi an toàn, dùng nguồn đo độc lập, so cùng điều kiện và **ghi rõ giới hạn** nếu không có đối chứng đủ mạnh.

## 7. Dùng giả thuyết trong Incident Command và truyền thông khẩn cấp

Một sổ giả thuyết chỉ có ích khi hỗ trợ phối hợp. Trong incident đang diễn ra, có thể phân vai:

| Vai trò | Trách nhiệm gắn với kiểm chứng |
| --- | --- |
| **Incident Commander** | Giữ ưu tiên tác động người dùng, quyết định/điều phối hành động giảm thiểu và tránh thay đổi xung đột. |
| **Investigator / Subject Matter Expert** | Phát biểu giả thuyết, tìm bằng chứng phân biệt, nêu điều chưa biết và đề xuất bước an toàn tiếp theo. |
| **Operations / Remediation lead** | Kiểm tra điều kiện vận hành, thực thi thay đổi đã thống nhất, theo dõi guardrails và rollback khi cần. |
| **Communications lead** | Cập nhật tác động, trạng thái, hành động, mức chắc chắn và nhịp thông báo; không công bố suy đoán như nguyên nhân đã xác minh. |
| **Scribe** | Lưu timeline, metric trước/sau, ID giả thuyết, người ra quyết định, nguồn bằng chứng và kết quả. |

Ở đội nhỏ có thể kiêm nhiệm, nhưng cần rõ ai điều phối và ai đang thực hiện thay đổi. Đội điều tra có thể làm việc song song theo những giả thuyết **khác nhau** mà không cùng lúc thay đổi hệ thống.

Thông điệp cập nhật ngắn, giả định:

> **14:10 – Đang giảm thiểu:** Người dùng web có thể gặp timeout khi checkout từ khoảng 14:05. Dashboard cho thấy tỷ lệ lỗi và độ trễ tăng; đội đang kiểm tra dấu hiệu lời gọi lặp tới inventory sau thay đổi cấu hình retry. Đây vẫn là giả thuyết đang kiểm chứng. Đội chuẩn bị rollback cấu hình theo runbook và sẽ xác nhận kết quả ở cả chỉ số HTTP lẫn trạng thái đơn hàng. Mốc cập nhật tiếp theo theo nhịp điều phối incident.

Sau khi hành động, bản cập nhật phải nói **đã đo thấy gì** thay cho khẳng định quá mức:

> **14:22 – Tác động đã giảm đáng kể:** Sau rollback, độ trễ và lỗi checkout về gần baseline; số lời gọi inventory trên mỗi checkout cũng giảm. Đội tiếp tục theo dõi đơn hàng chờ xử lý và kiểm tra phạm vi ảnh hưởng trước khi xác nhận khôi phục hoàn toàn. Dữ liệu hiện ủng hộ retry amplification là yếu tố góp phần, còn điều kiện gây lỗi đầu tiên chưa kết luận.

Việc xác nhận phục hồi cần dựa trên kết quả hành trình, độ ổn định trong khoảng quan sát thích hợp, backlog và dữ liệu nhất quán; không nên đóng incident chỉ vì một dashboard đã “xanh”.

## 8. Sau incident: biến kết quả kiểm chứng thành cải tiến hệ thống

Postmortem không đổ lỗi không nên chỉ ghi “nguyên nhân: cấu hình sai”. Hãy lưu **chuỗi nhân quả có căn cứ**: thay đổi nào xảy ra, request bị ảnh hưởng thế nào, cơ chế retry/queueing vận hành ra sao, điều gì giúp phát hiện và hồi phục, điều gì làm phát hiện chậm.

Một mẫu phần chẩn đoán cho postmortem:

```text
Triệu chứng người dùng: ...
Thời điểm / phạm vi: ...
Sự kiện thay đổi liên quan: ...
H1, H2, H3 và dự đoán ban đầu: ...
Bằng chứng ủng hộ / bác bỏ từng giả thuyết: ...
Các phép đo bị thiếu hoặc có độ tin cậy thấp: ...
Hành động giảm thiểu và tiêu chí xác nhận khôi phục: ...
Yếu tố gây lỗi ban đầu: đã xác minh / chưa rõ
Yếu tố khuếch đại: đã xác minh / chưa rõ
Cải tiến và người phụ trách: ...
```

Từ ca retry amplification, những hướng cải tiến có thể là **retry budget**, exponential backoff có jitter, giới hạn đồng thời, circuit breaker, idempotency, metric `attempts_per_operation`, alert theo saturation và tỷ lệ hoàn thành giao dịch; chỉ áp dụng sau khi đánh giá tác dụng trong kiến trúc thực tế. Runbook nên có bước xem version/configuration, phân biệt lỗi gốc với retry lặp, thao tác rollback và câu hỏi xác nhận sau phục hồi. Đưa tình huống này vào diễn tập để rèn cách viết giả thuyết trước khi xem telemetry.

## 9. Những phản xạ cần tránh

| Phản xạ | Hệ quả | Thực hành thay thế |
| --- | --- | --- |
| “Chắc do deploy gần nhất.” | Nhầm tương quan thời gian với nguyên nhân. | Viết cơ chế và dự đoán phân biệt nhóm chịu/không chịu thay đổi. |
| “Thấy CPU cao, tăng replica đi.” | Có thể kéo thêm tải vào downstream hoặc che bottleneck. | Đo queue, saturation, dependency latency và user SLI; chọn giảm thiểu có điều kiện. |
| “Cứ nâng timeout/retry.” | Giữ kết nối lâu, nhân request và làm khủng hoảng nặng hơn. | Kiểm tra retry budget, backoff, idempotency và tải hiện tại. |
| “Không có log lỗi nên dịch vụ ổn.” | Sampling, mất log hoặc đường lỗi trước instrumentation tạo điểm mù. | Kiểm tra chất lượng telemetry, đối chiếu metrics/traces/user journey. |
| “Rollback xong hết lỗi, vậy đã biết root cause.” | Có thể có thay đổi khác đồng thời hoặc một cơ chế khởi phát còn ẩn. | Ghi kết luận phù hợp phạm vi bằng chứng; điều tra sau khôi phục. |
| “Thử ba thay đổi cùng lúc cho nhanh.” | Không biết tác dụng của từng biện pháp, tăng rủi ro. | Ghi quyết định/owner, ưu tiên hành động an toàn và timeline minh bạch. |
| “Đã có trace lỗi điển hình là đủ.” | Một trace không đại diện cho toàn bộ tác động. | Đối chiếu số liệu tổng thể, sampling, vùng/phiên bản và dữ liệu thành công. |
| “Dữ liệu không xác nhận thì chuyển thành lỗi người thao tác.” | Tạo đổ lỗi, che hạn chế kỹ thuật và hành vi hệ thống. | Tách quan sát, bằng chứng, yếu tố góp phần và lỗ hổng thiết kế trong postmortem. |

## 10. Checklist khi trực on-call

Dùng checklist để tự rà mỗi lần mở một hướng điều tra:

- [ ] Đã mô tả bước người dùng không hoàn thành, impact, baseline và mức severity theo runbook.
- [ ] Đã ghi **quan sát** với nguồn, thời gian, phạm vi và chất lượng dữ liệu, tách khỏi suy luận.
- [ ] Mỗi giả thuyết có cơ chế, mắt xích trung gian, nhóm bị ảnh hưởng và ít nhất một **dự đoán phân biệt**.
- [ ] Đã ghi điều kiện làm yếu/bác bỏ giả thuyết, đồng thời xác nhận telemetry có khả năng quan sát điều kiện đó.
- [ ] Đã so sánh các giả thuyết cạnh tranh; ưu tiên phép đo có thông tin lớn và ít rủi ro.
- [ ] Đã xem xét confounders: load, version, vùng, autoscaling, rollout, sampling và thay đổi đồng thời.
- [ ] Trước thay đổi đã có owner, dự đoán, guardrails, điều kiện dừng, phương án rollback và phối hợp IC khi cần.
- [ ] Đã ghi kết quả thực tế, mức tin cậy mới và phần chưa biết; không biến giả thuyết thành sự thật trong thông báo.
- [ ] Sau giảm thiểu đã xác nhận **user journey**, backlog, trạng thái nghiệp vụ và độ ổn định trước khi đóng incident.
- [ ] Đã đưa bằng chứng, timeline, điểm mù quan sát và cải tiến runbook/diễn tập vào postmortem không đổ lỗi.

## 11. Bài tập tự đánh giá

**Bài 1 – Viết lại phỏng đoán.** Đồng nghiệp nói: “API chậm do database. Tăng connection pool nhé.” Hãy viết một giả thuyết kiểm chứng được và hai bằng chứng cần thu thập *trước* hành động.

**Gợi ý:** “Nếu request phải chờ lấy DB connection do pool cạn, thì thời gian `connection_acquire` và số request chờ sẽ tăng đúng ở route/instance bị chậm; database query execution time có thể không tăng tương ứng.” So sánh cùng thời điểm, cùng cohort; kiểm tra saturation/pool limits trước khi chỉnh pool, vì tăng pool có thể làm database quá tải.

**Bài 2 – Bằng chứng mâu thuẫn.** Sau rollback, latency giảm nhưng retry attempts vẫn cao. Điều này nói gì về giả thuyết “retry amplification gây độ trễ”?

**Gợi ý:** Phản ứng không phù hợp dự đoán đơn giản; kiểm tra flag thực sự áp dụng chưa, nhãn version/lag metric, nguồn retry khác, và biến đồng thời như tăng replica hoặc hết tải. Hạ mức tin cậy hoặc tách cơ chế, không tuyên bố đã xác nhận chỉ bằng latency.

**Bài 3 – Quyết định khi severity cao.** Một incident đang chặn phần lớn giao dịch. Cách kiểm tra tốt nhất có phải luôn là canary A/B để tách nguyên nhân?

**Gợi ý:** Không. Tùy mức tác động, IC có thể chọn rollback an toàn ngay để giảm ảnh hưởng. Đo chỉ số trước/sau, lưu bằng chứng và điều tra sâu trong staging sau khi người dùng đã được bảo vệ. Không duy trì trạng thái lỗi chỉ để có đối chứng.

**Bài 4 – Kiểm định thành công nghiệp vụ.** Sau khi lỗi `POST /checkout` giảm, một lượng đơn vẫn ở trạng thái `pending`. Điều gì phải thêm vào điều kiện khôi phục?

**Gợi ý:** Theo dõi xử lý bất đồng bộ, queue/worker, thanh toán idempotent, đối soát trạng thái cuối của đơn và xác nhận người dùng nhận đúng kết quả; chỉ số HTTP không đủ để xác nhận khôi phục end-to-end.

---

**Ghi nhớ:** Trong chẩn đoán hệ thống, một giả thuyết có giá trị phải nói rõ **vì sao hiện tượng xảy ra**, **nếu đúng sẽ đo thấy gì** và **điều gì có thể làm nó sai**. Điều tra dựa trên phép đo và giả thuyết cạnh tranh giúp giảm thay đổi theo phỏng đoán, hỗ trợ Incident Command ra quyết định an toàn, xác nhận khôi phục và tích lũy tri thức vận hành.

