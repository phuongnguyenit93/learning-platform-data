# Ghi rõ thông tin đã xác nhận, giả thuyết và điều chưa biết

> **Mô-đun:** DEVOPS_INCIDENT_MANAGEMENT  
> **Chương:** Tiếp nhận và đánh giá

Trong những phút đầu của một sự cố, thông tin thường đến từ nhiều nơi và có độ chắc chắn khác nhau. Một dashboard cho thấy tỷ lệ lỗi tăng; một kỹ sư nhận thấy deploy vừa hoàn tất; bộ phận hỗ trợ báo khách hàng không thanh toán được; trace chỉ ra timeout ở một lời gọi downstream. Các tín hiệu có thể liên quan, nhưng chúng không có cùng ý nghĩa và không đủ để đưa ra một kết luận duy nhất.

Để cả đội cùng hiểu đúng tình hình, người tiếp nhận cần tách bạch ba nhóm thông tin:

- **Thông tin đã xác nhận (facts):** điều đã được quan sát hoặc kiểm chứng, kèm nguồn, thời gian và phạm vi.
- **Giả thuyết (hypotheses):** cách giải thích có thể đúng, được suy ra từ facts nhưng vẫn cần kiểm tra.
- **Điều chưa biết (unknowns):** câu hỏi quan trọng chưa có đủ bằng chứng để trả lời.

Việc phân loại này giúp người điều phối chọn hành động phù hợp, giúp kỹ sư biết cần kiểm tra gì tiếp theo và giúp thông tin truyền đi không biến suy đoán thành sự thật. Đây là một năng lực nền tảng trong quản lý sự cố dịch vụ: phát hiện, đánh giá ảnh hưởng, tổ chức Incident Command, điều tra, giảm thiểu, xác nhận khôi phục, truyền thông khẩn cấp, postmortem không đổ lỗi, cải tiến runbook và diễn tập.

## 1. Kết quả học tập

Sau bài học, người học có thể:

1. Phân biệt facts, hypotheses, unknowns, assumptions và decisions trong hồ sơ sự cố.
2. Viết một fact có nguồn, thời gian, phạm vi, đơn vị và giới hạn quan sát rõ ràng.
3. Xây dựng giả thuyết có căn cứ, có cách kiểm chứng và có bằng chứng có thể bác bỏ.
4. Ghi điều chưa biết thành câu hỏi cụ thể, có người phụ trách và bước tìm câu trả lời.
5. Xử lý bằng chứng mâu thuẫn, dữ liệu thiếu, telemetry stale và các suy luận dựa trên tương quan.
6. Duy trì evidence log và timeline có thể truy nguyên khi nhiều người cùng điều tra.
7. Cập nhật mức độ tin cậy mà không xóa lịch sử hoặc biến giả thuyết cũ thành facts.
8. Truyền đạt tình hình cho Incident Commander, kỹ thuật, hỗ trợ và các bên liên quan bằng ngôn ngữ chính xác.

## 2. Ba nhóm thông tin cốt lõi

### 2.1. Fact — điều đã được xác nhận

Fact là một phát biểu có thể kiểm tra lại từ bằng chứng cụ thể. Một fact tốt trả lời được: **điều gì được quan sát, ở đâu, khi nào, từ nguồn nào và trong phạm vi nào?**

Ví dụ:

- “Trong khoảng 10:02–10:07 UTC, metric **checkout_http_requests_total** ghi nhận 184 response 5xx tại region **ap-southeast-1**.”
- “Trace ID **abc...** có span gọi **payment-adapter** kéo dài 8,2 giây và kết thúc bằng timeout.”
- “Deployment **checkout-api** phiên bản **2026.12.01-3** hoàn tất lúc 09:58 UTC theo deployment event.”
- “Synthetic test dùng tài khoản kiểm thử tại region Singapore thất bại 3 lần liên tiếp trong cửa sổ đã ghi.”

Các câu trên không khẳng định nguyên nhân. Chúng mô tả bằng chứng quan sát được. Một fact cũng cần nêu giới hạn: metric chỉ bao phủ một region; trace đã được sampling; synthetic dùng một tài khoản kiểm thử; deployment event chỉ xác nhận thời điểm phát hành.

### 2.2. Hypothesis — cách giải thích đang được kiểm tra

Hypothesis là một lời giải thích có thể giải thích một hoặc nhiều facts. Nó phải có lý do tồn tại và một cách kiểm chứng.

Ví dụ:

- “Connection pool của **payment-adapter** có thể đã cạn sau khi lưu lượng tăng.”
- “Phiên bản **checkout-api** mới có thể đã thay đổi timeout của downstream call.”
- “Lỗi đăng nhập có thể chỉ ảnh hưởng tenant sử dụng một policy xác thực cụ thể.”

Một giả thuyết tốt không chỉ nêu tên thành phần bị nghi ngờ. Nó mô tả cơ chế có thể tạo ra triệu chứng và dự đoán dấu hiệu cần tìm. Ví dụ: nếu pool cạn, ta kỳ vọng thấy số connection đang dùng chạm giới hạn, thời gian chờ lấy connection tăng và request timeout trước khi đến provider.

Hypothesis không phải là kết luận. Dù có nhiều người đồng ý hoặc nó nghe hợp lý, giả thuyết vẫn cần bằng chứng. Cần ghi rõ mức độ tin cậy và phép kiểm tra tiếp theo.

### 2.3. Unknown — điều chưa biết

Unknown là câu hỏi chưa được trả lời hoặc phần dữ liệu chưa có. Ghi rõ unknown giúp đội tránh tự lấp khoảng trống bằng phỏng đoán.

Ví dụ:

- “Chưa biết tỷ lệ checkout thất bại theo tenant.”
- “Chưa xác định timeout bắt đầu ở adapter, network hay provider.”
- “Chưa có dữ liệu synthetic từ region thứ ba.”
- “Chưa xác minh có giao dịch nào bị ghi nhận hai lần.”

Unknown nên được viết thành câu hỏi có thể giao cho một người hoặc nhóm. “Chưa rõ nguyên nhân” quá rộng; “Có phải request timeout trước khi adapter gửi request ra provider không?” có thể kiểm tra bằng trace, log và network telemetry.

### 2.4. Các khái niệm liên quan

| Loại | Ý nghĩa | Ví dụ |
|---|---|---|
| **Fact** | Quan sát/kiểm chứng được trong phạm vi nêu rõ | “p95 endpoint tăng lên 2,4 giây trong cửa sổ 5 phút” |
| **Hypothesis** | Giải thích đang được kiểm tra | “Một downstream dependency làm tăng latency” |
| **Unknown** | Câu hỏi chưa có câu trả lời đáng tin | “Chưa biết lỗi có ảnh hưởng tenant enterprise hay không” |
| **Assumption** | Điều tạm coi là đúng để lập kế hoạch, chưa được xác minh | “Tạm giả định mọi request trong dashboard dùng cùng định nghĩa latency” |
| **Decision** | Lựa chọn hành động của người có trách nhiệm | “Tạm dừng rollout theo runbook” |
| **Action** | Việc cụ thể được giao thực hiện | “Đối chiếu latency theo phiên bản và region” |

Không trộn assumptions vào facts. Nếu cần dùng một assumption để ra quyết định, ghi rõ ai chấp nhận assumption đó, vì sao cần dùng và khi nào phải xác minh lại. Decision và action cũng không phải bằng chứng cho giả thuyết.

## 3. Nguyên tắc phân loại thông tin

### Nguyên tắc 1 — Ghi quan sát trước, diễn giải sau

Viết điều đã nhìn thấy trước khi viết điều bạn nghĩ nó có nghĩa. Ví dụ:

- Fact: “Số request timeout tới **payment-adapter** tăng từ 2 lên 96 trong 5 phút.”
- Hypothesis: “Adapter có thể đang thiếu connection khả dụng.”
- Unknown: “Chưa biết connection bị giữ lâu do adapter hay do provider phản hồi chậm.”

Tránh ghi “payment-adapter bị lỗi vì hết connection” nếu chưa có số liệu pool hoặc bằng chứng xác nhận cơ chế đó.

### Nguyên tắc 2 — Mọi fact phải có ranh giới

Một phát biểu đúng trong một cửa sổ thời gian hoặc phân đoạn không có nghĩa đúng cho toàn bộ hệ thống. Nêu rõ:

- Environment, cluster, region, tenant hoặc endpoint.
- Thời gian bắt đầu/kết thúc và múi giờ.
- Cửa sổ query, sampling và tổng số mẫu nếu có.
- Phiên bản ứng dụng hoặc cấu hình liên quan.
- Nguồn quan sát và giới hạn của nguồn đó.

Ví dụ “không có lỗi” cần được thay bằng “trong 5 phút từ 10:00 UTC, synthetic test ở region A không ghi nhận lỗi”. Phạm vi đó không nói gì về region B hoặc người dùng thật.

### Nguyên tắc 3 — Tương quan thời gian không tự chứng minh nhân quả

Một deploy xảy ra trước khi lỗi tăng là fact về trình tự thời gian. “Deploy gây ra lỗi” là hypothesis cần kiểm tra. Tìm sự khác biệt giữa phiên bản mới/cũ, phân đoạn chịu ảnh hưởng, thay đổi đồng thời và bằng chứng về cơ chế lỗi.

### Nguyên tắc 4 — Không biến absence of evidence thành evidence of absence

Không tìm thấy log có thể do sampling, ingest delay, sai timezone hoặc collector lỗi. Không thấy alert có thể do rule không bao phủ phân đoạn. Ghi rõ nguồn nào đã được kiểm tra, query nào đã dùng và nguồn đó có đủ dữ liệu hay không.

### Nguyên tắc 5 — Ghi cả bằng chứng ủng hộ lẫn bằng chứng trái chiều

Một giả thuyết đáng tin cần được thử thách. Nếu trace cho thấy timeout tại adapter nhưng metrics adapter bình thường, hãy ghi cả hai. Không bỏ qua dữ liệu trái chiều chỉ vì nó làm giả thuyết hiện tại kém hấp dẫn.

### Nguyên tắc 6 — Thay đổi kết luận có lịch sử

Khi một giả thuyết bị bác bỏ hoặc được xác nhận, cập nhật trạng thái và ghi lý do, thời điểm, người cập nhật. Không xóa giả thuyết cũ khỏi timeline; lịch sử giúp đội hiểu vì sao quyết định trước đó hợp lý tại thời điểm ra quyết định.

## 4. Quy trình ghi nhận từ tín hiệu đến hồ sơ có cấu trúc

### Bước 1 — Chụp lại tín hiệu ban đầu

Lưu alert ID, ticket/report ID, timestamp nhận, timestamp của dữ liệu gốc, môi trường, region và liên kết tới dashboard/log/trace. Nếu tín hiệu đến qua lời kể, ghi người báo cáo theo vai trò, thời điểm và nguyên văn mô tả cần thiết; tránh lưu dữ liệu cá nhân không cần thiết.

Không chỉnh sửa query hoặc dashboard gốc mà không ghi lại thay đổi. Khi cần tạo truy vấn mới, lưu điều kiện lọc và khoảng thời gian để người khác tái lập.

### Bước 2 — Chuyển mỗi phát biểu thành một mục riêng

Tách câu ghép thành các quan sát độc lập. “Deploy vừa xong và checkout lỗi vì adapter timeout” chứa ít nhất ba nội dung:

1. Deployment event xảy ra tại một thời điểm.
2. Checkout có một triệu chứng cụ thể.
3. Adapter timeout có thể là cơ chế liên quan.

Chỉ hai nội dung đầu có thể là facts nếu có bằng chứng tương ứng. Quan hệ “vì” phải được giữ ở nhóm hypothesis cho tới khi xác minh.

### Bước 3 — Gắn nguồn và định danh bằng chứng

Mỗi fact cần liên kết tới một evidence item: query, log search, trace ID, deployment event, synthetic result, support case hoặc tài liệu liên quan. Ghi cách truy xuất và quyền truy cập. Nếu bằng chứng nằm trong hệ thống có retention ngắn, lưu ID và thông tin cần thiết theo quy định để tránh mất dấu.

### Bước 4 — Viết hypothesis có thể kiểm chứng

Với mỗi giả thuyết, ghi:

- Fact nào khiến giả thuyết được đặt ra.
- Cơ chế nào có thể giải thích triệu chứng.
- Dấu hiệu nào dự kiến sẽ xuất hiện nếu giả thuyết đúng.
- Dữ liệu nào có thể bác bỏ hoặc làm giảm độ tin cậy.
- Phép kiểm tra tiếp theo, owner và thời điểm cập nhật.

Một hypothesis không có phép kiểm chứng thường chỉ là phỏng đoán. Nếu chưa nghĩ ra cách kiểm chứng, ghi nó là câu hỏi mở hoặc hướng điều tra, không trình bày như kết luận.

### Bước 5 — Liệt kê unknowns theo mức ưu tiên

Không cần ghi mọi điều chưa biết. Ưu tiên unknown có khả năng thay đổi quyết định về severity, phạm vi, giảm thiểu, bảo toàn dữ liệu hoặc truyền thông. Mỗi unknown cần một câu hỏi, lý do quan trọng, owner và phương án tìm câu trả lời.

### Bước 6 — Ghi confidence và chất lượng bằng chứng

Dùng thang mô tả thống nhất của đội, ví dụ low / medium / high. Confidence phản ánh mức độ hỗ trợ cho một hypothesis cụ thể, không phải mức severity của incident.

- **Low:** mới có một tín hiệu gián tiếp hoặc tương quan; có nhiều cách giải thích khác.
- **Medium:** nhiều bằng chứng nhất quán hoặc có một nguồn trực tiếp, nhưng còn khoảng trống quan trọng.
- **High:** có bằng chứng trực tiếp, tái lập được, nhất quán giữa nguồn độc lập và đã kiểm tra các cách giải thích cạnh tranh.

Không cộng điểm máy móc hoặc gán “high” chỉ vì có nhiều dashboard. Nhiều dashboard có thể cùng dựa trên một collector hoặc cùng query. Ghi lý do confidence để người khác hiểu đánh giá đó.

### Bước 7 — Rà soát và cập nhật theo nhịp incident

Khi có dữ liệu mới, xác định nó làm thay đổi fact, hypothesis, unknown hay decision nào. Ghi người cập nhật và timestamp. Nếu thông tin ảnh hưởng đến quyết định hoặc thông điệp đã phát đi, báo cho Incident Commander và các vai trò liên quan theo kênh chính thức.

## 5. Chất lượng của một fact và evidence

Một fact đáng tin cậy thường có các thuộc tính sau:

| Thuộc tính | Câu hỏi kiểm tra |
|---|---|
| **Source** | Dữ liệu đến từ hệ thống nào, do ai cung cấp, có thể truy xuất không? |
| **Timestamp** | Thời điểm sự kiện hay thời điểm ingest? Múi giờ nào? |
| **Scope** | Bao gồm service, region, tenant, endpoint hoặc phiên bản nào? |
| **Method** | Query, bộ lọc, synthetic script hay cách xác minh nào được dùng? |
| **Freshness** | Dữ liệu mới đến đâu? Có scrape/ingest gap không? |
| **Completeness** | Có sampling, dropped events, missing labels hoặc giới hạn retention không? |
| **Integrity** | Dữ liệu có thể bị thay đổi, trùng lặp hoặc sai đồng hồ không? |
| **Reproducibility** | Người khác có thể chạy lại truy vấn hoặc mở cùng evidence không? |

### Các nguồn bằng chứng thường dùng

| Nguồn | Fact có thể hỗ trợ | Hạn chế cần ghi |
|---|---|---|
| Metrics | Tỷ lệ, số lượng, latency, saturation theo thời gian | Aggregate, label, scrape gap, reset, low sample count |
| Logs | Event cụ thể, exception, request ID, kết quả xử lý | Sampling, ingest delay, thiếu correlation ID, log level |
| Traces | Đường đi request, span duration, lỗi downstream | Sampling, missing spans, propagation không đầy đủ |
| Deployment/config events | Phiên bản, thay đổi và thời điểm phát hành | Không tự chứng minh thay đổi gây ra lỗi |
| Synthetic checks | Hành vi theo kịch bản và vị trí kiểm thử | Chỉ đại diện cho tài khoản, runner, location và flow đã cấu hình |
| RUM/client telemetry | Trải nghiệm người dùng theo client/phiên bản | Sampling, consent, SDK coverage, mạng người dùng |
| Support reports | Triệu chứng khách hàng mô tả | Có thể thiếu timestamp, request ID và mẫu số |
| Database/queue telemetry | Connection, lock, lag, backlog, throughput | Cần hiểu ngữ nghĩa metric và workload |
| Human observation | Kết quả thao tác trực tiếp hoặc xác nhận từ owner | Cần ghi người quan sát, phương pháp và thời điểm |

Một nguồn có thể đủ để xác nhận một fact hẹp, nhưng chưa đủ cho kết luận rộng. Ví dụ, một trace cụ thể đủ xác nhận request đó timeout tại span nhất định; nó không đủ để kết luận toàn bộ service đang lỗi.

## 6. Phân biệt observation, interpretation và causality

Khi ghi sự cố, các động từ có thể vô tình biến diễn giải thành fact. Dùng từ chính xác:

| Cách viết dễ gây hiểu nhầm | Cách viết có thể kiểm chứng |
|---|---|
| “Database làm checkout lỗi” | “Trace của các request lỗi có span query database kéo dài; database là một giả thuyết cần kiểm tra” |
| “Deploy gây ra 5xx” | “5xx bắt đầu tăng sau deployment; đang đối chiếu phiên bản và thay đổi liên quan” |
| “Provider ngừng hoạt động” | “Các request từ adapter tới provider timeout; chưa có xác nhận độc lập về trạng thái provider” |
| “Không có user bị ảnh hưởng” | “Chưa có báo cáo hỗ trợ trong kênh đã kiểm tra; chưa có dữ liệu đầy đủ về người dùng” |
| “Đã khôi phục” | “Tỷ lệ lỗi đã về baseline trong 10 phút và synthetic checkout thành công; còn cần xác nhận các region khác” |

Tránh các từ “chắc chắn”, “rõ ràng”, “do”, “gây ra”, “hoàn toàn” khi bằng chứng chỉ cho thấy tương quan hoặc một phạm vi nhỏ. Nếu cơ chế đã được chứng minh, nêu rõ bằng chứng trực tiếp và phạm vi mà kết luận áp dụng.

## 7. Xử lý bằng chứng mâu thuẫn

Bằng chứng mâu thuẫn không phải lý do để chọn nguồn mình thích hơn. Hãy xác định vì sao các nguồn khác nhau:

1. **Khác phạm vi:** dashboard toàn cầu và trace của một tenant có thể cùng đúng.
2. **Khác cửa sổ thời gian:** metrics 5 phút và log event tức thời không mô tả cùng một tập request.
3. **Khác ngữ nghĩa:** HTTP 200 ở gateway có thể chỉ xác nhận gateway nhận request, không xác nhận nghiệp vụ hoàn tất.
4. **Khác sampling:** trace có thể chỉ giữ một phần request; logs có thể drop ở tải cao.
5. **Khác độ trễ:** dữ liệu ingest muộn làm thứ tự sự kiện nhìn sai.
6. **Sai lệch đồng hồ:** timestamp trên các node không đồng bộ.
7. **Query hoặc label sai:** bộ lọc bỏ sót phiên bản hoặc region.

Khi chưa giải thích được mâu thuẫn, giữ cả hai bằng chứng, giảm confidence của hypothesis và tạo unknown cụ thể. Không ép dữ liệu vào một câu chuyện duy nhất.

### Ví dụ

- Fact A: dashboard tổng thể ghi nhận error rate 0,3%.
- Fact B: logs của tenant **tenant-42** cho thấy 40 request đăng nhập thất bại trong 5 phút.
- Hypothesis: lỗi chỉ ảnh hưởng một nhóm tenant hoặc policy xác thực.
- Unknown: tenant đó có bao nhiêu request tổng cộng và các tenant cùng policy có bị ảnh hưởng không?

Hai facts không mâu thuẫn nếu dashboard tổng hợp che khuất phân đoạn nhỏ. Bước tiếp theo là phân đoạn metric theo tenant/policy hoặc dùng truy vấn có cardinality phù hợp.

## 8. Tổ chức evidence log và timeline

Evidence log lưu các mục bằng chứng có thể tham chiếu; timeline lưu thứ tự sự kiện, quan sát, quyết định và hành động. Hai loại này liên kết với nhau nhưng có mục đích khác nhau.

| ID | Thời gian sự kiện | Loại | Nội dung | Nguồn | Người ghi |
|---|---|---|---|---|---|
| E-01 | 10:02 UTC | Fact | Alert checkout 5xx chuyển firing | Alert link | On-call |
| E-02 | 10:04 UTC | Fact | Synthetic ở region A thất bại | Probe result | On-call |
| H-01 | 10:05 UTC | Hypothesis | Dependency payment có thể timeout | E-01, E-02 | Technical lead |
| U-01 | 10:06 UTC | Unknown | Chưa rõ phạm vi theo tenant | Chưa có dữ liệu | Service owner |

Timeline cần phân biệt:

- **Event time:** khi sự kiện xảy ra.
- **Observed time:** khi người trực hoặc hệ thống quan sát thấy.
- **Recorded time:** khi mục được ghi vào hồ sơ.
- **Decision time:** khi người có trách nhiệm ra quyết định.

Nếu chỉ ghi một timestamp, hãy ghi rõ nó đại diện cho loại thời gian nào. Đối với thông tin đến muộn, giữ cả event time và observed/recorded time nếu có thể.

Không sửa timestamp lịch sử để làm timeline trông liền mạch. Nếu phát hiện sai, thêm ghi chú hiệu chỉnh và lý do.

## 9. Quản lý hypothesis theo vòng đời

Một hypothesis nên có trạng thái rõ ràng:

- **Proposed:** mới được nêu ra, chưa có phép kiểm chứng.
- **Testing:** đã có owner và đang kiểm tra.
- **Supported:** có bằng chứng ủng hộ, nhưng chưa đủ để coi là nguyên nhân đã xác nhận.
- **Rejected:** bằng chứng trái chiều đủ mạnh để không tiếp tục dùng giả thuyết này.
- **Confirmed within scope:** cơ chế được xác minh trong phạm vi đã nêu.
- **Superseded:** được thay thế bởi giả thuyết khác hoặc cách giải thích tốt hơn.

Không dùng trạng thái “confirmed” mà không ghi phạm vi. Một connection pool cạn ở một instance có thể được xác nhận, nhưng điều đó chưa chứng minh nó là nguyên nhân duy nhất của mọi request lỗi.

### Cách kiểm tra một hypothesis

Với từng hypothesis, hỏi:

1. Nếu giả thuyết đúng, ta dự đoán sẽ thấy dấu hiệu nào?
2. Nếu giả thuyết sai, dấu hiệu nào có thể không xuất hiện?
3. Có bằng chứng trực tiếp hay chỉ là tương quan?
4. Có giả thuyết cạnh tranh nào giải thích cùng facts?
5. Phép kiểm tra nào ít rủi ro nhất nhưng phân biệt được các giả thuyết?
6. Ai có quyền và chuyên môn để chạy phép kiểm tra?
7. Kết quả sẽ làm thay đổi quyết định nào?

Ưu tiên phép kiểm tra phân biệt được nhiều giả thuyết và ít gây tác động. Không chạy thử nghiệm có thể làm tăng lỗi hoặc thay đổi dữ liệu production nếu chưa có quyền, phê duyệt và runbook phù hợp.

## 10. Ví dụ thực hành: checkout timeout

Giả sử hệ thống thương mại điện tử có **edge-gateway**, **checkout-api**, **payment-adapter** và một nhà cung cấp thanh toán bên ngoài. Các dữ liệu sau chỉ là ví dụ minh họa.

### Facts đã xác nhận

| ID | Fact | Nguồn và phạm vi |
|---|---|---|
| F-01 | Alert **Checkout5xx** firing lúc 10:02 UTC | Alert rule; production |
| F-02 | Trong cửa sổ 10:00–10:05 UTC, tỷ lệ 5xx checkout tăng từ baseline 0,4% lên 11% | Metrics; region A; request count đã được ghi |
| F-03 | Synthetic checkout thất bại 3 lần tại region A | Probe; tài khoản kiểm thử |
| F-04 | 12 trace lỗi có span downstream tới **payment-adapter** kết thúc bằng timeout | Trace store; sample lỗi, không phải toàn bộ request |
| F-05 | Deployment **checkout-api** hoàn tất lúc 09:58 UTC | Deployment event |

### Hypotheses đang kiểm tra

| ID | Hypothesis | Cơ sở | Phép kiểm tra |
|---|---|---|---|
| H-01 | **payment-adapter** có thể cạn connection pool | F-04 cho thấy timeout ở downstream call | Kiểm tra pool active/waiting, logs và connection metrics |
| H-02 | Thay đổi trong **checkout-api** có thể làm timeout hoặc retry khác trước | F-05 xảy ra trước F-02 | So sánh cấu hình và hành vi request giữa phiên bản |
| H-03 | Provider bên ngoài có thể phản hồi chậm | Adapter call timeout | Đối chiếu provider status và thời gian request outbound |

### Unknowns cần giải quyết

| ID | Câu hỏi | Vì sao quan trọng | Owner gợi ý |
|---|---|---|---|
| U-01 | Tỷ lệ lỗi theo tenant và region khác là bao nhiêu? | Xác định phạm vi người dùng | Service owner |
| U-02 | Timeout xảy ra trước khi request rời adapter hay sau khi gửi tới provider? | Phân biệt pool/network/provider | Payment-adapter owner |
| U-03 | Có giao dịch nào được provider xử lý nhưng checkout ghi nhận thất bại không? | Rủi ro trạng thái đơn hàng không nhất quán | Payment/data owner |
| U-04 | Phiên bản mới có thay đổi retry hoặc timeout không? | Đánh giá H-02 | Checkout owner |

### Điều không nên ghi ở thời điểm này

Không ghi “provider gây ra outage” hoặc “deploy mới là nguyên nhân”. Các facts hiện tại chỉ cho thấy lỗi checkout, trace timeout ở lời gọi adapter và deployment xảy ra trước đó. Nhiều cơ chế vẫn có thể giải thích dữ liệu.

### Cập nhật sau khi có bằng chứng mới

Giả sử kiểm tra tiếp cho thấy:

- Metrics pool của adapter không chạm giới hạn.
- Logs ghi nhận request đã gửi tới provider nhưng nhận response sau timeout.
- Status page của provider ghi nhận degraded performance cùng thời gian.

Có thể cập nhật H-01 thành **Rejected** hoặc giảm confidence; H-03 thành **Supported** với confidence cao hơn. Tuy vậy, để xác nhận provider là nguyên nhân trong phạm vi sự cố, cần đối chiếu request ID, thời gian outbound, phạm vi dịch vụ provider và loại lỗi. Ghi rõ kết quả mới, nguồn, người cập nhật và thời gian; giữ lịch sử của H-01.

## 11. Mẫu hồ sơ facts, hypotheses và unknowns

Mẫu sau có thể dùng trong incident ticket hoặc tài liệu điều phối. Thay các giá trị ví dụ bằng dữ liệu thực tế:

~~~yaml
incident_id: INC-EXAMPLE-001
last_updated: "2026-12-01T10:15:00Z"
updated_by: "Incident scribe"
scope:
  environment: production
  services:
    - checkout-api
    - payment-adapter
  regions:
    - ap-southeast-1
facts:
  - id: F-01
    statement: "Checkout 5xx rate tăng lên 11% trong cửa sổ 5 phút"
    event_time: "2026-12-01T10:00:00Z/2026-12-01T10:05:00Z"
    source: "Metrics dashboard URL"
    limitations: "Chỉ region ap-southeast-1"
hypotheses:
  - id: H-01
    statement: "Payment adapter có thể cạn connection pool"
    status: testing
    confidence: medium
    supported_by:
      - F-04
    contradicting_evidence: []
    next_test: "Đọc active/waiting connection và timeout logs"
    owner: "Payment-adapter on-call"
unknowns:
  - id: U-01
    question: "Có giao dịch nào provider đã xử lý nhưng checkout báo timeout không?"
    impact: "Có thể tạo trạng thái đơn hàng không nhất quán"
    owner: "Payment/data owner"
    next_step: "Đối chiếu transaction ID với provider report"
decisions:
  - id: D-01
    statement: "Tuyên bố incident theo tiêu chí nội bộ"
    decided_at: "2026-12-01T10:08:00Z"
    owner: "Incident Commander"
~~~

Không đưa secret, access token, thông tin thẻ, dữ liệu cá nhân hoặc payload nhạy cảm vào hồ sơ. Dùng ID và liên kết có kiểm soát quyền truy cập tới hệ thống nguồn. Nếu thông tin cần được bảo vệ, ghi vị trí tham chiếu và nhóm được phép truy cập theo chính sách.

## 12. Cách truyền đạt tình hình cho từng đối tượng

Cùng một bộ dữ kiện có thể cần cách trình bày khác nhau, nhưng không được thay đổi mức độ chắc chắn.

### Với Incident Commander

Nêu tác động, facts chính, hypothesis quan trọng, unknown có thể ảnh hưởng quyết định, cùng hành động cần điều phối:

> “Đã xác nhận checkout production tại region A có 11% 5xx trong cửa sổ 5 phút và synthetic thất bại 3 lần. 12 trace lỗi có timeout tại downstream adapter. Pool exhaustion và provider latency là hai giả thuyết; chưa biết phạm vi theo tenant và trạng thái giao dịch. Cần payment owner kiểm tra outbound timing, đồng thời data owner đối chiếu transaction state.”

### Với đội kỹ thuật

Đưa evidence ID, query, trace ID, thời gian, phiên bản, bước đã thử và phép kiểm tra được giao. Phân biệt điều cần tìm với điều đã kết luận.

### Với bộ phận hỗ trợ hoặc người dùng

Chỉ chia sẻ ảnh hưởng đã được xác nhận, hành động hỗ trợ và thời điểm cập nhật dự kiến theo chính sách truyền thông. Không đưa hypothesis nội bộ thành nguyên nhân chính thức. Không chia sẻ thông tin kỹ thuật nhạy cảm hoặc dữ liệu khách hàng.

### Với lãnh đạo

Nêu tác động kinh doanh, phạm vi đã biết, mức độ chắc chắn, quyết định và rủi ro. Tránh liệt kê nhiều chi tiết kỹ thuật nhưng cũng không làm mất giới hạn của dữ liệu.

## 13. Sử dụng facts và unknowns trong quyết định

Không phải mọi unknown đều ngăn cản hành động. Hãy phân loại theo tác động lên quyết định:

| Loại unknown | Ví dụ | Cách xử lý |
|---|---|---|
| **Decision-critical** | Có giao dịch bị xử lý lặp không? | Ưu tiên kiểm tra ngay; cân nhắc biện pháp bảo vệ dữ liệu theo quyền hạn |
| **Scope-critical** | Bao nhiêu tenant/region bị ảnh hưởng? | Giao owner phân đoạn và cập nhật severity |
| **Cause-related** | Timeout nằm ở adapter hay provider? | Tiếp tục điều tra; không cần chờ mới huy động nếu tác động đã lớn |
| **Recovery-related** | Synthetic đã kiểm tra tất cả vùng chưa? | Dùng trong tiêu chí xác nhận khôi phục |
| **Low-priority detail** | Một log phụ có thêm stack frame nào? | Ghi lại, nhưng không để trì hoãn quyết định quan trọng |

Khi facts đủ chứng minh tác động nghiêm trọng, có thể tuyên bố incident hoặc chuyển cấp dù cause-related unknown vẫn còn. Khi một unknown liên quan đến mất dữ liệu hoặc bảo mật, cần dùng quy trình chuyên trách và người có thẩm quyền để quyết định.

## 14. Sai lầm thường gặp

| Sai lầm | Hệ quả | Cách làm tốt hơn |
|---|---|---|
| Ghi hypothesis như fact | Đội điều tra bị dẫn hướng sai, truyền thông sai | Dùng nhãn rõ và trích evidence |
| Ghi fact không có timestamp/phạm vi | Người khác hiểu rộng hơn dữ liệu hỗ trợ | Nêu cửa sổ, timezone và scope |
| Xem nhiều dashboard là nhiều nguồn độc lập | Confidence bị thổi phồng | Truy ngược pipeline và query gốc |
| Chỉ ghi evidence ủng hộ giả thuyết | Bỏ qua dữ liệu trái chiều | Có mục contradicting evidence |
| Không ghi unknown | Khoảng trống bị lấp bằng phỏng đoán | Chuyển thành câu hỏi có owner |
| Dùng “không thấy” để kết luận “không có” | Bỏ sót lỗi ngoài phạm vi quan sát | Ghi giới hạn phép kiểm tra |
| Xóa giả thuyết bị bác bỏ | Mất lịch sử quyết định | Giữ trạng thái rejected và lý do |
| Dùng confidence thay severity | Nhầm độ chắc chắn với mức tác động | Ghi hai trường riêng |
| Cập nhật hồ sơ nhưng không báo IC | Quyết định dựa trên thông tin cũ | Báo thay đổi ảnh hưởng quyết định |
| Lưu dữ liệu nhạy cảm vào incident channel | Tăng rủi ro truy cập và lộ dữ liệu | Dùng reference có kiểm soát quyền |

## 15. Bài tập tự kiểm tra

**Câu 1.** Deployment hoàn tất lúc 10:00, error rate tăng lúc 10:03. “Deployment gây ra lỗi” có phải fact không?

**Gợi ý:** Không. Hai mốc thời gian là facts nếu có nguồn. Quan hệ nhân quả là hypothesis cần kiểm tra bằng so sánh phiên bản, phạm vi ảnh hưởng và cơ chế lỗi.

**Câu 2.** Dashboard tổng thể không thấy lỗi, nhưng một tenant có nhiều request timeout. Bạn ghi nhận thế nào?

**Gợi ý:** Ghi riêng fact của dashboard tổng thể và fact theo tenant, mỗi fact có scope và query. Tạo hypothesis rằng lỗi bị giới hạn theo tenant hoặc dashboard aggregate che khuất phân đoạn; unknown là tổng request và các tenant cùng đặc điểm.

**Câu 3.** Không tìm thấy trace của request lỗi. Có thể kết luận request không đi qua service đó không?

**Gợi ý:** Không, trừ khi tracing coverage và sampling được xác minh đủ để hỗ trợ kết luận. Ghi “không tìm thấy trace trong tập dữ liệu đã truy vấn”, kiểm tra propagation, sampling và logs khác.

**Câu 4.** Một giả thuyết được ba kỹ sư đồng ý nhưng chưa có bằng chứng trực tiếp. Confidence có tự động là high không?

**Gợi ý:** Không. Sự đồng thuận không thay thế bằng chứng. Ghi hypothesis, cơ sở lập luận, cách kiểm chứng và các giải thích cạnh tranh.

**Câu 5.** Một unknown về trạng thái giao dịch có thể ảnh hưởng quyết định giảm thiểu. Có nên để lại sau khi điều tra nguyên nhân xong?

**Gợi ý:** Không. Ưu tiên unknown có thể làm thay đổi quyết định về dữ liệu hoặc khách hàng. Giao owner kiểm tra song song với điều tra nguyên nhân.

## 16. Checklist chất lượng hồ sơ

- [ ] Facts được viết thành phát biểu có thể kiểm tra lại.
- [ ] Mỗi fact có source, timestamp, timezone, scope và giới hạn dữ liệu.
- [ ] Hypotheses được đánh dấu rõ, có facts hỗ trợ và bằng chứng trái chiều.
- [ ] Mỗi hypothesis có cách kiểm chứng, owner và trạng thái.
- [ ] Unknowns là câu hỏi cụ thể, được ưu tiên theo ảnh hưởng quyết định.
- [ ] Assumptions được tách riêng và có điều kiện xác minh lại.
- [ ] Decisions và actions có người chịu trách nhiệm và thời điểm.
- [ ] Confidence của hypothesis không bị nhầm với severity.
- [ ] Mâu thuẫn giữa nguồn dữ liệu được ghi nhận, chưa bị ép thành một kết luận.
- [ ] Timeline phân biệt event time, observed time và decision time.
- [ ] Thay đổi kết luận giữ lại lịch sử và lý do.
- [ ] Hồ sơ không chứa secret hoặc dữ liệu nhạy cảm không cần thiết.
- [ ] Incident Commander và người cần phối hợp đã nhận các cập nhật ảnh hưởng quyết định.

**Đầu ra của bước ghi nhận** là một bức tranh tình hình minh bạch: điều gì đã biết, điều gì đang được nghi ngờ, điều gì chưa biết, bằng chứng nằm ở đâu và ai sẽ kiểm tra tiếp. Khi mọi người cùng dùng chung ranh giới đó, đội có thể điều tra nhanh, ra quyết định có căn cứ và truyền thông trung thực ngay cả khi sự cố chưa được giải quyết.
