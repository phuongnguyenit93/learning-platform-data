# Thiết lập mốc đánh giá và điều kiện đầu vào của từng mốc

Operational Readiness Review (ORR) cần được tổ chức theo các mốc có mục tiêu, điều kiện đầu vào và quyền quyết định rõ ràng. Khi tiêu chí chỉ được đưa ra sát ngày phát hành, nhóm thường phát hiện muộn những thiếu sót như chưa có owner trực vận hành, chưa xác định SLI/SLO, chưa kiểm thử khôi phục hoặc chưa có runbook cho các tình huống quan trọng. Thiết lập các mốc đánh giá từ sớm giúp biến mức sẵn sàng vận hành thành một phần của vòng đời phát triển dịch vụ.

Trong phạm vi **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS**, quy trình này hỗ trợ đánh giá dịch vụ trước khi đưa vào production, từ quyền sở hữu, SLI/SLO và năng lực hệ thống đến cảnh báo, runbook và ứng phó sự cố. Các mốc tạo ra những điểm kiểm soát dựa trên bằng chứng để quyết định tiếp tục, yêu cầu khắc phục, chấp nhận rủi ro có điều kiện hoặc hoãn triển khai. Mục tiêu cuối cùng là bảo đảm dịch vụ có thể được vận hành, giám sát, xử lý sự cố và bàn giao an toàn.

Một mốc đánh giá không chỉ là cuộc họp hoặc ngày được ghi trong kế hoạch. Đó là một điểm kiểm soát có phạm vi, người chịu trách nhiệm, điều kiện được phép bắt đầu, bộ bằng chứng cần xem xét, tiêu chí hoàn thành và quyết định được ghi nhận. Nếu thiếu một trong các thành phần này, nhóm khó biết liệu một mốc đã thực sự được thông qua hay chỉ mới được thảo luận.

## 1. Nguyên tắc thiết kế các mốc đánh giá

### 1.1. Đánh giá theo rủi ro và vòng đời

Các mốc cần xuất hiện đủ sớm để nhóm có thể xử lý khoảng trống trước khi chúng trở thành rào cản phát hành. Mức kiểm soát nên tương ứng với tác động của dịch vụ: một thay đổi nhỏ, có thể đảo ngược và không ảnh hưởng dữ liệu có thể dùng quy trình rút gọn; một dịch vụ mới xử lý dữ liệu quan trọng, có lưu lượng lớn hoặc phụ thuộc nhiều hệ thống cần bằng chứng và người phê duyệt đầy đủ hơn.

Không nên áp dụng một lịch cứng cho mọi loại thay đổi. Hãy xác định mốc bắt buộc theo rủi ro, phạm vi thay đổi và hậu quả khi dịch vụ không sẵn sàng. Tuy vậy, quy trình rút gọn vẫn phải có owner, đánh giá tác động, kiểm soát triển khai và phương án quay lui phù hợp.

### 1.2. Phân biệt điều kiện đầu vào và tiêu chí đầu ra

- **Điều kiện đầu vào (entry criteria):** bằng chứng tối thiểu phải tồn tại trước khi bắt đầu mốc đánh giá. Điều kiện này giúp tránh mở review khi chưa có tài liệu hoặc người chịu trách nhiệm.
- **Tiêu chí đầu ra (exit criteria):** kết quả cần đạt để đóng mốc hoặc chuyển sang mốc tiếp theo. Tiêu chí này xác định công việc nào đã hoàn tất, vấn đề nào còn mở và quyết định nào được phép đưa ra.
- **Điều kiện chặn (blocking condition):** vấn đề khiến mốc không thể được thông qua, ví dụ không có người trực, chưa chứng minh được khả năng khôi phục dữ liệu quan trọng hoặc còn lỗ hổng bảo mật nghiêm trọng chưa có biện pháp xử lý.
- **Điều kiện có thể chấp nhận kèm hành động (conditional item):** khoảng trống có tác động được hiểu rõ, có biện pháp giảm thiểu, người chịu trách nhiệm và thời hạn hoàn tất được người có thẩm quyền chấp nhận.

Điều kiện đầu vào không đồng nghĩa mọi công việc của giai đoạn trước phải hoàn hảo. Chúng phải đủ để reviewer có thể đánh giá có căn cứ. Ngược lại, việc một tài liệu đã được nộp không tự động chứng minh tiêu chí đầu ra đã đạt; nội dung cần được xem xét và đối chiếu với môi trường, cấu hình hoặc kết quả thử nghiệm thực tế.

### 1.3. Dùng bằng chứng có thể truy vết

Mỗi tiêu chí nên chỉ rõ bằng chứng nào chứng minh nó đã đạt. Ví dụ, tiêu chí “có backup” cần liên kết đến cấu hình và lịch sử backup; tiêu chí “có thể khôi phục” cần có kết quả restore test; tiêu chí “có cảnh báo” cần liên kết đến rule, dashboard và kết quả kiểm tra việc gửi cảnh báo. Một câu xác nhận trong cuộc họp không thay thế được bằng chứng kỹ thuật cần thiết.

Bằng chứng cần gắn với phiên bản dịch vụ, môi trường và thời điểm kiểm tra. Kết quả kiểm thử trên một phiên bản cũ hoặc cấu hình khác production có thể không còn phù hợp. Nếu môi trường production có khác biệt được chấp nhận, hãy ghi rõ khác biệt đó, ảnh hưởng và cách kiểm soát.

### 1.4. Quyết định phải có người chịu trách nhiệm

Mỗi mốc phải có người tổ chức, người cung cấp bằng chứng, reviewer và người có quyền quyết định. Không để trạng thái “đã họp” hoặc “mọi người đồng ý” thay thế cho quyết định chính thức. Người ra quyết định cần biết rủi ro còn lại, mức độ ảnh hưởng, biện pháp giảm thiểu và người chấp nhận rủi ro.

## 2. Xây dựng cấu trúc một mốc đánh giá

Một định nghĩa mốc nên chứa các trường sau:

| Trường | Nội dung cần xác định |
|---|---|
| Mã và tên mốc | Mã duy nhất, tên dễ hiểu và vị trí trong vòng đời dịch vụ |
| Mục tiêu | Năng lực hoặc rủi ro nào cần được đánh giá tại mốc này |
| Phạm vi | Dịch vụ, thành phần, môi trường, nhóm thay đổi và phụ thuộc được xem xét |
| Trigger | Sự kiện khiến mốc cần được mở, ví dụ hoàn tất thiết kế hoặc chuẩn bị phát hành |
| Điều kiện đầu vào | Tài liệu, cấu hình, kết quả thử nghiệm và vai trò phải sẵn sàng trước review |
| Người tham gia | Owner, người chuẩn bị bằng chứng, reviewer chuyên môn và người quyết định |
| Tiêu chí đầu ra | Điều kiện để thông qua, thông qua có điều kiện, yêu cầu làm lại hoặc hoãn |
| Bằng chứng | Liên kết đến nguồn, phiên bản, môi trường, thời điểm và người xác minh |
| Thời hạn | Ngày cần hoàn thành, thời gian reviewer cần để xem xét và hạn xử lý tồn đọng |
| Quy tắc ngoại lệ | Cách ghi nhận, phê duyệt, theo dõi và hết hạn của ngoại lệ |
| Hồ sơ quyết định | Kết quả, lý do, rủi ro còn lại, người phê duyệt và hành động tiếp theo |

Nên dùng cùng một cấu trúc cho mọi mốc để các nhóm dễ hiểu và dễ tự động hóa. Các tiêu chí cụ thể có thể khác nhau theo loại dịch vụ, nhưng cách ghi nhận bằng chứng và quyết định nên nhất quán.

## 3. Vai trò và trách nhiệm trong quy trình

Trước khi định lịch review, phải xác định ai có trách nhiệm chuẩn bị và ai có quyền quyết định. Một người có thể đảm nhiệm nhiều vai trò trong nhóm nhỏ, nhưng trách nhiệm phải được nêu rõ.

| Vai trò | Trách nhiệm chính |
|---|---|
| Service Owner | Chịu trách nhiệm cuối cùng về phạm vi dịch vụ, mức sẵn sàng, nguồn lực và kế hoạch khắc phục |
| Tech Lead / Engineering Lead | Điều phối thiết kế, triển khai, tích hợp, chất lượng kỹ thuật và cung cấp bằng chứng |
| SRE / Operations Owner | Xác nhận khả năng quan sát, SLI/SLO, cảnh báo, runbook, năng lực trực và xử lý sự cố |
| Security Reviewer | Đánh giá rủi ro bảo mật, identity, quyền, dữ liệu và các ngoại lệ liên quan |
| Platform / Dependency Owner | Xác nhận năng lực và điều kiện vận hành của nền tảng hoặc dịch vụ phụ thuộc |
| Product / Business Owner | Xác nhận mức độ quan trọng nghiệp vụ, hành vi chấp nhận được và tác động khi suy giảm |
| Change / Release Manager | Điều phối lịch thay đổi, kiểm tra điều kiện phát hành và lưu hồ sơ quyết định triển khai |
| Incident / On-call Lead | Xác nhận tuyến trực, escalation, liên lạc và khả năng tiếp nhận sự cố |
| ORR Facilitator | Chuẩn bị agenda, kiểm tra đầu vào, ghi nhận kết luận và theo dõi action item |

Service Owner chịu trách nhiệm bảo đảm các khoảng trống có người xử lý. Reviewer chuyên môn chịu trách nhiệm đánh giá trong phạm vi chuyên môn của mình. Người có quyền phê duyệt phát hành hoặc chấp nhận rủi ro phải được chỉ định theo chính sách tổ chức; không mặc định rằng facilitator hoặc người chủ trì cuộc họp có quyền đó.

### 3.1. Ma trận trách nhiệm tham khảo

| Hoạt động | Service Owner | Engineering | SRE/Ops | Security | Release Manager |
|---|---|---|---|---|---|
| Xác định phạm vi và mức rủi ro | A | R | C | C | I |
| Chuẩn bị thiết kế và kiểm thử | I | A/R | C | C | I |
| Chuẩn bị SLI/SLO, alert và runbook | A | R | R | C | I |
| Đánh giá bảo mật | A | R | C | R | I |
| Tổ chức ORR và ghi nhận quyết định | A | C | R | C | R |
| Phê duyệt rủi ro còn lại | A* | C | C | C | I |
| Cho phép triển khai theo quy trình thay đổi | C | R | C | C | A/R* |

`A` là người chịu trách nhiệm cuối cùng, `R` là người thực hiện, `C` là người được tham vấn, `I` là người cần được thông báo. Dấu `*` nhắc rằng thẩm quyền phê duyệt rủi ro và triển khai phải tuân theo chính sách nội bộ; bảng chỉ là mẫu tham khảo, cần được điều chỉnh trước khi áp dụng.

## 4. Mô hình các mốc từ khởi tạo đến bàn giao

Một quy trình tham khảo có thể gồm bảy mốc. Tổ chức có thể gộp hoặc tách mốc tùy quy mô, nhưng vẫn phải giữ các điểm kiểm soát quan trọng và không bỏ qua điều kiện đầu vào.

```mermaid
flowchart TD
    M0[M0 - Khởi tạo và phân loại rủi ro] --> M1[M1 - Phạm vi, ownership và thiết kế]
    M1 --> M2[M2 - Tích hợp và năng lực vận hành]
    M2 --> M3[M3 - Xác nhận trên pre-production]
    M3 --> M4[M4 - Operational Readiness Review]
    M4 -->|Thông qua| M5[M5 - Phê duyệt phát hành và go-live]
    M4 -->|Cần khắc phục| M3
    M5 --> M6[M6 - Hypercare và bàn giao vận hành]
    M6 --> DONE[Đóng giai đoạn chuyển giao]
```

Các mốc dưới đây mô tả mục tiêu, điều kiện đầu vào, hoạt động xem xét và tiêu chí đầu ra. Những tiêu chí có mức độ rủi ro cao cần được xem là điều kiện chặn theo chính sách của tổ chức.

## 5. M0 — Khởi tạo và phân loại rủi ro

M0 xác định dịch vụ hoặc thay đổi nào cần đi qua quy trình ORR và mức độ kiểm soát tương ứng. Mốc này nên diễn ra khi dịch vụ mới được đề xuất hoặc khi có thay đổi làm thay đổi đáng kể cách vận hành production.

**Điều kiện đầu vào:**

- Có yêu cầu tạo mới dịch vụ, thay đổi lớn hoặc đề xuất đưa một thành phần hiện hữu vào production.
- Có người đề xuất và đầu mối nghiệp vụ hoặc kỹ thuật có thể giải thích mục tiêu.
- Có thông tin sơ bộ về phạm vi, người dùng, dữ liệu và môi trường dự kiến.

**Nội dung đánh giá:**

- Xác định mục đích dịch vụ, nhóm người dùng và kết quả nghiệp vụ cần đạt.
- Xác định mức độ ảnh hưởng khi dịch vụ ngừng hoạt động, xử lý sai hoặc rò rỉ dữ liệu.
- Nhận diện dữ liệu nhạy cảm, phụ thuộc bên ngoài, tích hợp quan trọng và các yêu cầu tuân thủ có liên quan.
- Phân loại mức rủi ro và chọn quy trình đánh giá đầy đủ hay rút gọn.
- Chỉ định Service Owner, Engineering Lead và đầu mối vận hành dự kiến.

**Tiêu chí đầu ra:**

- Có hồ sơ dịch vụ hoặc yêu cầu thay đổi với phạm vi ban đầu và owner được chỉ định.
- Có phân loại rủi ro, lý do phân loại và danh sách review chuyên môn cần tham gia.
- Có kế hoạch mốc, lịch dự kiến và danh sách thông tin còn thiếu.

**Không thông qua khi:** không xác định được người chịu trách nhiệm, không rõ mục đích/phạm vi hoặc chưa đủ thông tin để phân loại tác động. Không nên lập lịch ORR chính thức cho một dịch vụ chưa có owner.

## 6. M1 — Phạm vi, ownership và thiết kế vận hành

M1 xác nhận nhóm đã hiểu dịch vụ sẽ chạy như thế nào và ai chịu trách nhiệm với từng phần. Đây là lúc phát hiện những quyết định kiến trúc khiến việc vận hành, đo lường hoặc khôi phục trở nên khó khăn.

**Điều kiện đầu vào:**

- M0 đã được thông qua và có Service Owner cùng Engineering Lead.
- Có mô tả mục đích, phạm vi, người dùng và phân loại rủi ro.
- Có bản thiết kế đủ để xác định thành phần chính, ranh giới dịch vụ và các phụ thuộc dự kiến.

**Nội dung đánh giá:**

- Xác định ranh giới dịch vụ, thành phần triển khai, điểm vào, API, luồng dữ liệu và tác vụ nền ở mức thiết kế.
- Lập danh sách phụ thuộc nội bộ và nhà cung cấp, owner của từng phụ thuộc và tác động khi chúng không sẵn sàng.
- Xác định phân loại dữ liệu, luồng chia sẻ dữ liệu, quyền truy cập và yêu cầu bảo vệ.
- Đề xuất SLI/SLO phản ánh kết quả nghiệp vụ, latency, độ tin cậy và các đường xử lý quan trọng.
- Xác định yêu cầu về năng lực, khả năng mở rộng, tính sẵn sàng, backup, khôi phục và suy giảm chức năng.
- Xác định mô hình trực, escalation, kênh liên lạc và trách nhiệm giữa nhóm phát triển với nhóm vận hành.

**Tiêu chí đầu ra:**

- Có service profile, sơ đồ kiến trúc và danh mục phụ thuộc với owner.
- Có bản nháp SLI/SLO cùng cách đo và nguồn telemetry dự kiến.
- Có các yêu cầu phi chức năng và các quyết định vận hành quan trọng được ghi nhận.
- Có danh sách rủi ro thiết kế, quyết định cần bổ sung và người xử lý.

**Không thông qua khi:** chưa có owner cho thành phần quan trọng, chưa biết dữ liệu đi đâu, phụ thuộc trọng yếu không có đầu mối, hoặc thiết kế không cho phép đo lường hay khôi phục các luồng nghiệp vụ quan trọng.

## 7. M2 — Tích hợp và năng lực vận hành

M2 đánh giá việc hiện thực hóa thiết kế và mức độ sẵn sàng của các cơ chế vận hành. Trọng tâm là chứng minh các kiểm soát đã được cấu hình và có thể sử dụng.

**Điều kiện đầu vào:**

- M1 đã được thông qua; kiến trúc và các quyết định quan trọng đã có owner.
- Có môi trường phát triển/tích hợp và cách triển khai có thể tái lập.
- Có phiên bản ứng dụng hoặc thành phần đủ ổn định để kiểm tra tích hợp.

**Nội dung đánh giá:**

- Kiểm tra cấu hình điểm vào, xác thực, phân quyền, giới hạn lưu lượng và quản lý secret.
- Kiểm tra API contract, schema, timeout, retry, idempotency và tương thích phiên bản.
- Kiểm tra luồng dữ liệu, quyền datastore, retention, backup và cơ chế bảo vệ dữ liệu.
- Kiểm tra scheduler, consumer, worker, concurrency, checkpoint, DLQ và khả năng replay.
- Thiết lập dashboard, log, trace, metric và cảnh báo cho các đường xử lý quan trọng.
- Soạn runbook cho các tình huống thường gặp: lỗi phụ thuộc, backlog, job thất bại, hết dung lượng, credential hết hạn và rollback.
- Xác nhận lịch trực, kênh escalation và quyền truy cập vận hành đã được chuẩn bị.

**Tiêu chí đầu ra:**

- Các tích hợp trọng yếu chạy được trong môi trường thử nghiệm.
- Có dashboard và cảnh báo cơ bản; có thể truy vết một giao dịch hoặc công việc xuyên qua các thành phần.
- Có runbook bản nháp gắn với cảnh báo và người chịu trách nhiệm.
- Có cấu hình backup, khôi phục và quyền vận hành để đưa vào kiểm thử ở M3.
- Các lỗi thiết kế hoặc triển khai còn mở đã được phân loại theo mức độ và có kế hoạch xử lý.

**Không thông qua khi:** thiếu kiểm soát truy cập cho điểm vào quan trọng, secret được quản lý không an toàn, không có cách nhận biết lỗi nghiêm trọng, hoặc không thể xác định người xử lý khi thành phần trọng yếu gặp sự cố.

## 8. M3 — Xác nhận trên môi trường pre-production

M3 kiểm tra bằng chứng từ môi trường gần production nhất có thể. Mục tiêu là xác nhận hành vi dưới tải, khi lỗi xảy ra và khi cần khôi phục. Một cấu hình có mặt trong repository chưa đủ; cần chứng minh nó hoạt động như dự kiến.

**Điều kiện đầu vào:**

- M2 đã được thông qua và có bản triển khai có thể kiểm thử.
- Môi trường pre-production có cấu hình tương đương production ở các điểm ảnh hưởng đến kết quả đánh giá; khác biệt đã được ghi lại.
- Có kế hoạch kiểm thử, dữ liệu thử phù hợp và người chịu trách nhiệm theo dõi.
- Dashboard, logging, tracing và cảnh báo đã được cài đặt đủ để thu thập kết quả.

**Nội dung đánh giá:**

- Chạy kiểm thử chức năng và tích hợp cho các đường nghiệp vụ quan trọng.
- Đo tải, latency, throughput, saturation và hành vi autoscaling; so sánh với nhu cầu dự kiến.
- Kiểm tra timeout, retry, circuit breaker, rate limit và khả năng suy giảm khi phụ thuộc lỗi.
- Thử nghiệm consumer lag, backlog, poison message, DLQ, replay và xử lý trùng.
- Chạy thử backup/restore, xác minh tính toàn vẹn dữ liệu và thời gian khôi phục so với mục tiêu.
- Kiểm tra alert end-to-end: điều kiện kích hoạt, nội dung, tuyến nhận, mức độ ưu tiên và hướng dẫn xử lý.
- Diễn tập một số tình huống trong runbook và xác nhận người trực có quyền, thông tin và công cụ cần thiết.
- Kiểm tra bảo mật, cấu hình production, phân quyền và các điểm khác biệt giữa pre-production với production.

**Tiêu chí đầu ra:**

- Có kết quả kiểm thử chức năng, tải, độ tin cậy và bảo mật theo phạm vi đã thống nhất.
- Các SLI có thể đo từ telemetry; SLO có mục tiêu và cửa sổ đánh giá phù hợp.
- Các cảnh báo quan trọng được kiểm tra đến đúng người hoặc đúng kênh trực.
- Có bằng chứng khôi phục và kết quả diễn tập runbook cho các tình huống trọng yếu.
- Các sai lệch môi trường và rủi ro còn mở được ghi nhận, phân loại, giao owner và xác định thời hạn.

**Không thông qua khi:** hiệu năng thấp hơn nhu cầu mà chưa có phương án, dữ liệu không thể khôi phục theo mục tiêu, cảnh báo quan trọng không đến được người trực, hoặc có lỗi nghiêm trọng ảnh hưởng tính toàn vẹn/bảo mật chưa được xử lý.

## 9. M4 — Operational Readiness Review chính thức

M4 là điểm tổng hợp bằng chứng và đưa ra đánh giá chính thức về khả năng vận hành. Mốc này nên diễn ra sau khi các kiểm thử cần thiết đã hoàn thành và trước khi yêu cầu phê duyệt phát hành.

**Điều kiện đầu vào:**

- M3 đã được thông qua hoặc các điều kiện còn lại đã được người có thẩm quyền cho phép chuyển tiếp.
- Có hồ sơ dịch vụ, sơ đồ, danh mục điểm vào/API/luồng dữ liệu/tác vụ nền và danh sách phụ thuộc đã cập nhật.
- Có owner, lịch trực, escalation, SLI/SLO, dashboard, alert và runbook.
- Có kết quả kiểm thử tải, bảo mật, backup/restore, khôi phục và diễn tập theo mức rủi ro.
- Có danh sách vấn đề còn mở, phân loại mức độ, đề xuất xử lý và người chịu trách nhiệm.
- Tài liệu và bằng chứng đã được chia sẻ trước đủ thời gian để reviewer đọc.

**Nội dung đánh giá:**

1. Xác nhận phạm vi, kiến trúc, owner và phụ thuộc phản ánh đúng phiên bản dự kiến phát hành.
2. Kiểm tra SLI/SLO, cách đo, dashboard, cảnh báo và quy trình xử lý khi vượt ngưỡng.
3. Đánh giá năng lực hệ thống, giới hạn, quota, autoscaling và kế hoạch khi tải tăng.
4. Kiểm tra bảo mật, quyền vận hành, dữ liệu và các ngoại lệ được đề xuất.
5. Đánh giá runbook, lịch trực, escalation, incident communication và khả năng ứng phó.
6. Kiểm tra backup, restore, rollback, replay và khả năng phục hồi sau sự cố.
7. Rà soát các rủi ro còn mở, tác động nghiệp vụ và biện pháp giảm thiểu.

**Tiêu chí đầu ra:**

- Có kết luận ORR rõ ràng và có người chịu trách nhiệm quyết định.
- Mỗi tiêu chí được đánh dấu đạt, chưa đạt, không áp dụng có lý do hoặc được chấp nhận ngoại lệ.
- Mọi vấn đề còn mở có mức độ, owner, thời hạn, biện pháp giảm thiểu và người chấp nhận rủi ro nếu cần.
- Có quyết định về điều kiện chuyển sang M5 và những kiểm tra phải lặp lại nếu có thay đổi.

**Không thông qua khi:** không có bằng chứng cho năng lực vận hành cốt lõi, rủi ro nghiêm trọng không có phương án giảm thiểu, hoặc người tham gia không có thẩm quyền quyết định. Một cuộc họp kết thúc mà chưa ghi rõ quyết định phải được xem là chưa hoàn tất.

## 10. M5 — Phê duyệt phát hành và go-live

M5 xác nhận dịch vụ đã sẵn sàng triển khai trong cửa sổ thay đổi cụ thể. ORR thông qua là điều kiện cần nhưng không thay thế việc kiểm tra trạng thái release, kế hoạch triển khai và rủi ro tại thời điểm phát hành.

**Điều kiện đầu vào:**

- M4 có kết luận được phép phát hành hoặc thông qua có điều kiện và các điều kiện đó đã được đáp ứng.
- Có phiên bản artifact, commit hoặc image được xác định rõ và đã qua quy trình build/deploy.
- Có change record, lịch triển khai, người thực hiện, người giám sát và kênh liên lạc.
- Có kế hoạch rollout, health check, tiêu chí dừng, rollback hoặc phương án phục hồi.
- Có dashboard và cảnh báo sẵn sàng theo dõi trong cửa sổ phát hành.
- Có xác nhận của owner phụ thuộc nếu phát hành có thể ảnh hưởng hệ thống liên quan.

**Nội dung đánh giá:**

- Xác nhận artifact và cấu hình production đúng với phiên bản đã review.
- Xác nhận migration, feature flag, secret, quota và quyền đã được chuẩn bị.
- Kiểm tra thứ tự triển khai, tương thích phiên bản và khả năng rollback.
- Kiểm tra người trực và người ra quyết định dừng triển khai có mặt hoặc sẵn sàng.
- Xác nhận ngưỡng theo dõi, thời gian quan sát và điều kiện chuyển sang trạng thái ổn định.

**Tiêu chí đầu ra:**

- Có quyết định go/no-go gắn với change record và cửa sổ triển khai.
- Có người chịu trách nhiệm theo dõi và có quyền dừng rollout.
- Kết quả triển khai, health check và các sai lệch được ghi lại.
- Nếu không đạt, có quyết định rollback, pause hoặc kích hoạt phương án ứng phó.

**Không triển khai khi:** artifact khác phiên bản được đánh giá, có thay đổi cấu hình chưa được review, không có người giám sát, phương án rollback không khả thi trong khi rủi ro yêu cầu phải có, hoặc điều kiện chặn của M4 chưa được giải quyết.

## 11. M6 — Hypercare và bàn giao vận hành

M6 bảo đảm trách nhiệm vận hành được chuyển giao rõ ràng sau khi dịch vụ chạy production. Việc triển khai thành công không đồng nghĩa quá trình chuyển giao đã hoàn tất.

**Điều kiện đầu vào:**

- M5 cho phép triển khai và dịch vụ đã được đưa vào production.
- Có người trực hypercare, owner dịch vụ và nhóm tiếp nhận vận hành.
- Dashboard, alert, runbook, lịch trực và kênh liên lạc đang hoạt động.
- Có tiêu chí theo dõi sau phát hành và thời gian hypercare dự kiến.

**Nội dung đánh giá:**

- Theo dõi SLI/SLO, lỗi, latency, saturation, backlog và các job định kỳ qua đủ chu kỳ đại diện.
- Kiểm tra alert thực tế và quy trình tiếp nhận, phân loại, escalation sự cố.
- Theo dõi lỗi phát sinh, workaround, incident và vấn đề chưa được giải quyết.
- Xác nhận runbook và tài liệu bàn giao phản ánh đúng hành vi production.
- Xác nhận owner vận hành có quyền truy cập, công cụ, liên hệ phụ thuộc và quyền thực hiện thao tác cần thiết.
- Rà soát action item còn lại và chuyển giao trách nhiệm theo thỏa thuận.

**Tiêu chí đầu ra:**

- Dịch vụ có tín hiệu vận hành ổn định theo tiêu chí đã thống nhất hoặc có quyết định tiếp tục hypercare.
- Nhóm tiếp nhận xác nhận đã nhận ownership, tài liệu, quyền và lịch trực.
- Các vấn đề còn mở được chuyển thành công việc có owner và hạn xử lý.
- Có biên bản bàn giao, thời điểm bắt đầu trách nhiệm vận hành thường lệ và đầu mối escalation.

**Không đóng hypercare khi:** cảnh báo chưa đến đúng nhóm, không có owner nhận trực, runbook không dùng được, hoặc vấn đề production nghiêm trọng chưa có phương án kiểm soát. Nếu dịch vụ chưa ổn định, kéo dài hypercare hoặc quay lại bước xử lý thích hợp.

## 12. Chuẩn hóa trạng thái quyết định tại mỗi mốc

Để tránh cách hiểu khác nhau giữa các nhóm, nên thống nhất một bộ trạng thái và ý nghĩa của chúng.

| Trạng thái | Ý nghĩa | Hành động tiếp theo |
|---|---|---|
| PASS | Tất cả tiêu chí bắt buộc đã đạt và có bằng chứng phù hợp | Cho phép chuyển sang mốc tiếp theo |
| PASS WITH ACTIONS | Có khoảng trống không chặn, rủi ro được hiểu rõ và có owner/thời hạn/biện pháp giảm thiểu được phê duyệt | Chuyển tiếp theo điều kiện đã ghi; theo dõi đến khi đóng |
| BLOCKED | Thiếu điều kiện đầu vào hoặc còn vấn đề chặn | Không chuyển tiếp; bổ sung bằng chứng hoặc khắc phục rồi review lại |
| DEFERRED | Mốc được dời vì phụ thuộc, nguồn lực hoặc thông tin chưa sẵn sàng | Cập nhật lịch, owner và điều kiện để mở lại |
| NOT APPLICABLE | Tiêu chí không áp dụng và có giải thích được reviewer chấp nhận | Lưu lý do và cơ sở đánh giá |

Không dùng `PASS WITH ACTIONS` để hợp thức hóa một rủi ro nghiêm trọng. Các tiêu chí chặn như không có khả năng bảo vệ dữ liệu quan trọng, không có cách khôi phục cần thiết hoặc không có người tiếp nhận sự cố phải được xử lý theo chính sách rủi ro của tổ chức. Việc chấp nhận ngoại lệ phải đến từ người có thẩm quyền và được ghi nhận rõ.

### 12.1. Quản lý ngoại lệ và rủi ro còn mở

Mỗi ngoại lệ nên ghi:

- Mô tả khoảng trống và tiêu chí bị ảnh hưởng.
- Tác động có thể xảy ra, xác suất hoặc mức độ rủi ro theo phương pháp của tổ chức.
- Biện pháp giảm thiểu đang áp dụng và giới hạn của biện pháp đó.
- Người chịu trách nhiệm khắc phục và ngày đến hạn.
- Người có thẩm quyền chấp nhận rủi ro, ngày chấp nhận và phạm vi chấp nhận.
- Điều kiện hết hạn, điều kiện phải xem xét lại và cách theo dõi.

Ngoại lệ không nên có hiệu lực vô thời hạn. Nếu thay đổi phạm vi, kiến trúc, dữ liệu, tải hoặc mức độ ảnh hưởng, cần đánh giá lại. Rủi ro được chấp nhận cho một phiên bản hoặc một cửa sổ phát hành không tự động áp dụng cho các lần phát hành tiếp theo.

## 13. Chuẩn bị bộ bằng chứng trước mỗi mốc

Một bộ bằng chứng nên được tổ chức theo tiêu chí, thay vì tập hợp tài liệu không có chỉ dẫn. Reviewer cần biết tài liệu nào chứng minh yêu cầu nào và bằng chứng đó thuộc phiên bản/môi trường nào.

| Nhóm bằng chứng | Ví dụ nội dung | Mốc thường cần |
|---|---|---|
| Hồ sơ dịch vụ | Mục đích, phạm vi, owner, phân loại rủi ro | M0, M1 |
| Kiến trúc và phụ thuộc | Sơ đồ, API, luồng dữ liệu, tác vụ nền, owner phụ thuộc | M1, M2, M4 |
| Bảo mật | Threat review, IAM, secrets, network policy, data classification | M1–M5 |
| Năng lực và hiệu năng | Capacity model, quota, load test, saturation, autoscaling | M1–M4 |
| Độ tin cậy | Timeout, retry, idempotency, circuit breaker, fault test | M2–M4 |
| Quan sát | SLI/SLO, dashboard, logs, traces, alert test | M2–M6 |
| Khôi phục | Backup policy, restore test, RTO/RPO evidence, rollback | M2–M5 |
| Vận hành | Runbook, lịch trực, escalation, incident exercise | M2–M6 |
| Phát hành | Artifact identity, change record, rollout, health check | M5 |
| Bàn giao | Handover record, owner acceptance, open actions | M6 |

Tài liệu phải có phiên bản hoặc dấu thời gian. Nếu bằng chứng đã cũ, cần xác định thay đổi nào có thể làm mất hiệu lực của nó. Ví dụ, kết quả load test trước khi tăng payload size hoặc thay đổi dependency không đủ để chứng minh năng lực hiện tại.

### 13.1. Quy tắc chất lượng bằng chứng

- **Liên quan:** bằng chứng trả lời đúng tiêu chí đang được xem xét.
- **Có nguồn:** reviewer có thể mở lại dashboard, kết quả test, cấu hình hoặc hồ sơ gốc.
- **Đúng phiên bản:** gắn với artifact, commit, cấu hình và môi trường mục tiêu.
- **Đủ mới:** được tạo sau thay đổi có ảnh hưởng và trong khoảng thời gian hợp lý.
- **Có thể lặp lại:** mô tả cách kiểm tra hoặc điều kiện tạo ra kết quả khi phù hợp.
- **Có người xác minh:** biết ai thực hiện và ai xác nhận kết quả.

Không đưa secret, token hoặc dữ liệu cá nhân thật vào bộ bằng chứng. Dùng dữ liệu đã được che hoặc dữ liệu thử phù hợp, đồng thời bảo đảm quyền truy cập vào tài liệu và dashboard tuân theo chính sách bảo mật.

## 14. Lập lịch và điều phối các mốc

Lịch đánh giá phải tính đến thời gian chuẩn bị bằng chứng và thời gian reviewer cần để xem xét. Đặt một cuộc họp ORR trước ngày phát hành vài giờ thường không đủ để xử lý phát hiện mới. Nên chốt trước ngày nộp tài liệu, thời hạn review bất đồng bộ, thời gian xử lý vấn đề và thời điểm quyết định cuối cùng.

Một nhịp điều phối tham khảo:

1. Service Owner mở mốc và xác nhận phạm vi, trigger cùng người tham gia.
2. Facilitator gửi checklist điều kiện đầu vào và thời hạn nộp bằng chứng.
3. Nhóm chịu trách nhiệm cập nhật hồ sơ và liên kết bằng chứng.
4. Reviewer kiểm tra trước, ghi câu hỏi và xác định tiêu chí chưa đủ bằng chứng.
5. Cuộc họp tập trung vào rủi ro, điểm chưa thống nhất và quyết định cần đưa ra.
6. Facilitator ghi kết luận, action item, owner, deadline và người phê duyệt.
7. Service Owner xác nhận điều kiện chuyển mốc và cập nhật kế hoạch.

Nếu điều kiện đầu vào không đạt, facilitator nên hoãn mốc trước khi tổ chức review chính thức. Nếu phát hiện thiếu sót trong cuộc họp, ghi trạng thái BLOCKED hoặc DEFERRED theo bản chất vấn đề; không tự suy diễn rằng im lặng đồng nghĩa với thông qua.

### 14.1. Theo dõi tiến độ bằng trạng thái tiêu chí

Ở cấp tiêu chí, có thể dùng các trạng thái `NOT STARTED`, `IN PROGRESS`, `READY FOR REVIEW`, `PASS`, `FAIL`, `NOT APPLICABLE` và `WAIVED`. `WAIVED` chỉ được dùng khi có ngoại lệ được phê duyệt và liên kết đến hồ sơ chấp nhận rủi ro. Trạng thái tiêu chí không thay thế trạng thái quyết định của toàn mốc.

Dashboard theo dõi mốc nên hiển thị số tiêu chí đạt/chưa đạt, vấn đề chặn, action quá hạn, owner còn thiếu và ngày quyết định dự kiến. Không nên chỉ dùng phần trăm hoàn thành vì một tiêu chí chặn có thể quan trọng hơn nhiều tiêu chí ít rủi ro đã hoàn tất.

## 15. Xử lý thay đổi phạm vi và đánh giá lại

Một quyết định ORR chỉ có giá trị với phạm vi và bằng chứng đã được review. Cần mở đánh giá lại khi có thay đổi làm ảnh hưởng đáng kể đến rủi ro vận hành, chẳng hạn:

- Thay đổi kiến trúc, ranh giới dịch vụ, điểm vào hoặc giao thức tích hợp.
- Thay đổi schema, luồng dữ liệu, phân loại dữ liệu hoặc nơi lưu trữ.
- Thêm/bỏ phụ thuộc quan trọng hoặc thay nhà cung cấp.
- Thay đổi mô hình tải, quota, concurrency, lịch job hoặc kích thước dữ liệu.
- Thay đổi SLI/SLO, cảnh báo, runbook, owner hoặc lịch trực.
- Thay đổi cơ chế xác thực, phân quyền, secrets hoặc network policy.
- Phát hiện lỗ hổng, sự cố hoặc kết quả thử nghiệm mới làm thay đổi đánh giá rủi ro.

Service Owner và reviewer chuyên môn xác định phần nào cần review lại. Thay đổi nhỏ có thể chỉ cần xác nhận bổ sung cho một số tiêu chí; thay đổi lớn có thể yêu cầu quay lại M1, M2 hoặc M3. Ghi rõ quyết định về phạm vi đánh giá lại để tránh giả định rằng phê duyệt cũ vẫn bao phủ mọi thay đổi.

## 16. Mẫu hồ sơ cho một mốc đánh giá

Mẫu sau có thể dùng trong ticket, tài liệu dự án hoặc hệ thống quản lý thay đổi. Các trường trong ngoặc vuông cần được thay bằng dữ liệu thực tế.

```yaml
milestone:
  id: M3
  name: Pre-production validation
  service: "[service-name]"
  version: "[release-or-commit]"
  environment: "[environment]"
  trigger: "[event that opens this milestone]"
  owner: "[accountable owner]"
  facilitator: "[review facilitator]"
  reviewers:
    - "[engineering reviewer]"
    - "[sre-operations reviewer]"
    - "[security reviewer]"
  entry_criteria:
    - criterion: "Deployment is reproducible"
      evidence: "[build/deploy record]"
      status: PASS
    - criterion: "Monitoring and alert routes are configured"
      evidence: "[dashboard and alert test]"
      status: PASS
  exit_criteria:
    - criterion: "Load test meets agreed capacity target"
      evidence: "[test report]"
      status: IN_PROGRESS
    - criterion: "Restore test meets recovery objective"
      evidence: "[restore exercise]"
      status: NOT_STARTED
  open_risks:
    - description: "[risk description]"
      severity: "[risk rating]"
      mitigation: "[mitigation]"
      owner: "[action owner]"
      due_date: "[YYYY-MM-DD]"
      accepted_by: null
  decision:
    status: BLOCKED
    decided_by: null
    decided_at: null
    rationale: "Awaiting required validation evidence"
  next_step: "Complete validation and request review again"
```

Ví dụ này là cấu trúc minh họa, không phải cấu hình thực tế. Khi triển khai, điều chỉnh các trường theo hệ thống quản lý công việc và quy tắc lưu hồ sơ của tổ chức. Không lưu thông tin bí mật hoặc credential trong hồ sơ mốc.

## 17. Ví dụ thực tế: dịch vụ xử lý đơn hàng

Giả sử một dịch vụ mới tiếp nhận đơn hàng qua API, lưu dữ liệu vào database, phát sự kiện để worker gửi thông báo và chạy job định kỳ đối soát thanh toán. Nhóm chọn quy trình bảy mốc vì dịch vụ ghi dữ liệu nghiệp vụ và phụ thuộc vào nhà cung cấp thanh toán.

Ở M0, Product Owner mô tả tác động khi không thể tạo hoặc cập nhật đơn; Service Owner được chỉ định và mức rủi ro được đánh giá. Ở M1, Engineering xác định gateway, API, database, broker, worker và payment provider; SRE cùng nhóm phát triển đề xuất SLI cho tỷ lệ tạo đơn thành công và thời gian hoàn tất xử lý. Ở M2, nhóm cấu hình quyền, timeout, idempotency key, retry, DLQ, dashboard và runbook.

Ở M3, nhóm kiểm tra tải tạo đơn, thử nghiệm payment provider chậm, dừng consumer để đo backlog, gửi lại message để xác nhận xử lý trùng an toàn và khôi phục database từ backup. Nếu restore test không đạt mục tiêu đã thống nhất, M3 phải bị chặn dù API test đều thành công. Nhóm cần khắc phục hoặc trình phương án rủi ro đúng thẩm quyền trước khi yêu cầu ORR.

Ở M4, reviewer xác nhận bằng chứng của các mốc trước, xem xét owner, SLI/SLO, cảnh báo, runbook, backup/restore và các rủi ro còn mở. Nếu được thông qua, M5 kiểm tra đúng artifact, migration, rollout và người giám sát trong cửa sổ phát hành. Sau khi triển khai, M6 theo dõi tỷ lệ tạo đơn, độ trễ, backlog, job đối soát và xác nhận nhóm vận hành đã nhận trách nhiệm.

Ví dụ cho thấy một mốc sau phụ thuộc vào kết quả của mốc trước. Không thể thay thế bằng chứng khôi phục ở M3 bằng lời hứa sẽ viết runbook sau phát hành, cũng không thể coi việc M4 thông qua là lý do bỏ qua kiểm tra artifact và điều kiện go/no-go ở M5.

## 18. Những lỗi thường gặp khi thiết lập mốc

| Lỗi | Hệ quả | Cách khắc phục |
|---|---|---|
| Chỉ đặt ngày họp, không có điều kiện đầu vào | Reviewer nhận tài liệu thiếu và cuộc họp không thể ra quyết định | Công bố checklist, owner và deadline nộp bằng chứng trước review |
| Entry criteria và exit criteria bị trộn lẫn | Không rõ điều kiện để bắt đầu hay để chuyển tiếp | Viết riêng hai nhóm tiêu chí cho từng mốc |
| Không có người quyết định | Kết thúc họp nhưng trạng thái vẫn mơ hồ | Chỉ định approver và quyền hạn từ M0 |
| Dựa vào xác nhận miệng | Không thể truy vết hoặc kiểm tra lại | Liên kết bằng chứng gốc, phiên bản và người xác minh |
| Mọi tiêu chí đều được xem như ngang nhau | Rủi ro chặn bị che khuất bởi phần trăm hoàn thành | Phân loại criticality và xác định tiêu chí chặn |
| Ngoại lệ không có hạn | Rủi ro tạm thời trở thành vĩnh viễn | Ghi owner, deadline, approver và ngày hết hạn |
| Không đánh giá lại khi thay đổi | Quyết định cũ không còn phù hợp với hệ thống mới | Định nghĩa trigger đánh giá lại và phạm vi review |
| ORR bị tổ chức quá sát ngày phát hành | Không còn thời gian xử lý vấn đề | Đưa mốc vào kế hoạch từ đầu và dành thời gian remediation |
| Bỏ qua hypercare và bàn giao | Nhóm phát triển rời đi khi nhóm vận hành chưa sẵn sàng | Có M6, tiêu chí đóng hypercare và xác nhận ownership |

## 19. Tiêu chí hoàn thành quy trình thiết lập mốc

Quy trình được thiết lập đủ rõ khi đáp ứng các điều kiện sau:

1. Có danh sách mốc phù hợp với vòng đời và mức rủi ro của dịch vụ.
2. Mỗi mốc có mục tiêu, phạm vi, trigger, entry criteria, exit criteria và trạng thái quyết định.
3. Vai trò chuẩn bị, review, phê duyệt và chấp nhận rủi ro được phân công rõ.
4. Mỗi tiêu chí có bằng chứng cần thiết, nguồn tham chiếu và quy tắc xác minh.
5. Có cách phân loại điều kiện chặn, điều kiện có thể chấp nhận kèm hành động và trường hợp không áp dụng.
6. Ngoại lệ có owner, biện pháp giảm thiểu, thời hạn và người phê duyệt.
7. Có lịch review, thời gian đọc trước, quy trình ghi quyết định và theo dõi action item.
8. Có trigger để đánh giá lại khi phạm vi, kiến trúc, dữ liệu, tải hoặc rủi ro thay đổi.
9. Có mốc xác nhận go-live, hypercare và bàn giao ownership sau triển khai.

Khi các điều kiện này được đáp ứng, nhóm có thể tổ chức ORR dựa trên bằng chứng và biết rõ điều gì cần hoàn thành trước khi tiến lên. Mỗi quyết định tiếp tục hoặc dừng đều có cơ sở, người chịu trách nhiệm và đường truy vết. Điều đó giúp tổ chức kiểm soát rủi ro trước production và duy trì trách nhiệm vận hành sau khi dịch vụ được bàn giao.
