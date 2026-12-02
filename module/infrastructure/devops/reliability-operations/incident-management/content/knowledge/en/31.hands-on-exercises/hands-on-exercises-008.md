# Soạn thông báo nội bộ và thông báo người dùng theo từng trạng thái

> **Mô-đun:** DEVOPS_INCIDENT_MANAGEMENT  
> **Chương:** Bài thực hành

Trong một incident, thông tin thay đổi liên tục. Ban đầu đội có thể chỉ biết một cảnh báo đang firing; vài phút sau đã xác minh được một phần dịch vụ bị ảnh hưởng; tiếp đó có thể phát hiện thêm region hoặc nhóm người dùng khác; khi mitigation bắt đầu, tác động có thể giảm nhưng chưa đủ bằng chứng để tuyên bố phục hồi. Nếu thông báo không phản ánh đúng trạng thái hiện tại, các nhóm nội bộ có thể phối hợp sai và người dùng có thể đưa ra quyết định dựa trên thông tin lỗi thời.

Bài thực hành này rèn khả năng soạn hai luồng thông báo từ cùng một bộ dữ kiện:

- **Thông báo nội bộ:** giúp người tham gia incident hiểu tình hình, phân công, rủi ro, quyết định, việc cần làm và thời điểm cập nhật.
- **Thông báo người dùng:** giúp khách hàng hiểu dịch vụ hoặc hành trình nào bị ảnh hưởng, họ có thể gặp hiện tượng gì, tổ chức đang làm gì và khi nào có thông tin tiếp theo.

Hai luồng cần nhất quán về sự kiện đã xác nhận nhưng khác nhau về mục đích, mức độ chi tiết và ngôn ngữ. Thông báo nội bộ có thể nêu giả thuyết điều tra, owner và dependency; thông báo người dùng thường tập trung vào ảnh hưởng đã xác nhận, hướng dẫn an toàn và cam kết cập nhật. Cả hai đều phải phân biệt facts với điều chưa biết, tránh suy đoán nguyên nhân và không hứa thời điểm khôi phục khi chưa có cơ sở.

Bài học thuộc năng lực quản lý sự cố dịch vụ: phát hiện, phân cấp ảnh hưởng, tổ chức Incident Command, điều tra, giảm thiểu, xác nhận khôi phục, truyền thông khẩn cấp, postmortem không đổ lỗi, cải tiến runbook và diễn tập ứng phó.

## 1. Kết quả học tập

Sau bài thực hành, người học có thể:

1. Xác định audience, mục đích, kênh và người phê duyệt cho từng loại thông báo.
2. Chuyển cùng một bộ facts thành bản cập nhật nội bộ và bản thông báo người dùng phù hợp.
3. Soạn thông báo theo các trạng thái: phát hiện/đang xác minh, incident được xác nhận, điều tra, mitigation, monitoring, phục hồi và đóng incident.
4. Nêu rõ ảnh hưởng đã biết, phần chưa biết và hành động đang thực hiện.
5. Duy trì cadence cập nhật và ghi thời điểm cập nhật tiếp theo.
6. Sửa thông báo khi phạm vi hoặc mức độ ảnh hưởng thay đổi mà không che giấu thông tin trước đó.
7. Tránh công bố giả thuyết, dữ liệu nhạy cảm, thông tin nội bộ hoặc cam kết không được phê duyệt.
8. Thực hiện review, approval, phát hành mô phỏng và lưu lịch sử thông báo.
9. Đánh giá chất lượng thông báo bằng tính chính xác, rõ ràng, kịp thời, nhất quán và khả năng giúp người nhận hành động.

## 2. Nguyên tắc chung trước khi soạn

### 2.1. Bắt đầu từ facts đã xác nhận

Trước khi viết, tập hợp một bản tình hình ngắn gồm:

- Incident ID và trạng thái hiện tại.
- Thời điểm phát hiện, múi giờ và thời điểm dữ liệu được xác nhận.
- Service, hành trình, region hoặc nhóm người dùng bị ảnh hưởng.
- Triệu chứng mà người dùng có thể nhận thấy.
- Số liệu hoặc bằng chứng hỗ trợ, cùng giới hạn của dữ liệu.
- Mitigation đã thực hiện và kết quả quan sát.
- Điều chưa biết và cách đang xác minh.
- Người chịu trách nhiệm cập nhật tiếp.
- Thời điểm và kênh cập nhật tiếp theo.

Không lấy nguyên văn mọi nội dung trong incident channel đưa vào thông báo. Trước tiên phải xác định nội dung nào là fact, hypothesis, decision, action hoặc unknown.

### 2.2. Phân biệt trạng thái kỹ thuật với trạng thái truyền thông

Incident có thể đang ở trạng thái Investigating, trong khi status page chỉ cần nói rằng một phần checkout đang gặp lỗi và đội đang điều tra. Status truyền thông cần phản ánh đúng diễn biến, nhưng không nhất thiết dùng toàn bộ thuật ngữ hoặc trạng thái nội bộ.

Một số nền tảng status page có các nhãn như Investigating, Identified, Monitoring và Resolved. Tổ chức cần định nghĩa cách ánh xạ các nhãn đó với quy trình incident của mình. Không tự chọn nhãn Resolved chỉ vì mitigation đã được áp dụng.

### 2.3. Nói rõ điều chưa biết

Cách viết tốt:

- “Hiện chúng tôi đã xác nhận một số yêu cầu thanh toán bị timeout tại khu vực A.”
- “Phạm vi ảnh hưởng tại các khu vực khác đang được kiểm tra.”
- “Chúng tôi chưa xác nhận được nguyên nhân.”
- “Thông tin tiếp theo sẽ được cập nhật lúc 10:30 UTC.”

Cách viết cần tránh:

- “Toàn bộ hệ thống đã lỗi” khi chỉ có dữ liệu một region.
- “Nhà cung cấp thanh toán gây ra sự cố” khi mới có trace timeout.
- “Sẽ khôi phục trong 15 phút” khi chưa có estimate được phê duyệt.
- “Không có giao dịch nào bị mất” khi chưa đối soát dữ liệu.

### 2.4. Mỗi thông báo cần có hành động hoặc kỳ vọng rõ

Người nhận cần biết họ nên làm gì hoặc chờ điều gì. Nội bộ cần owner, action và escalation. Người dùng cần biết hành trình nào có thể lỗi, có nên thử lại hay không, có cần tránh thao tác lặp và khi nào có cập nhật tiếp.

## 3. Xác định audience và trách nhiệm truyền thông

Không dùng một thông báo cho tất cả đối tượng. Cùng một incident có thể cần các phiên bản sau:

| Audience | Mục tiêu | Nội dung cần có | Nội dung thường không cần |
|---|---|---|---|
| Incident team | Điều phối phản ứng | Facts, hypotheses, unknowns, owner, quyết định, risk, next checkpoint | Lời giải thích tiếp thị |
| Engineering / service owners | Điều tra và giảm thiểu | Metrics, trace references, dependency, change, runbook, action | Dữ liệu khách hàng không cần thiết |
| Support / customer success | Trả lời người dùng | Triệu chứng, phạm vi, hướng dẫn đã duyệt, mẫu trả lời, cadence | Giả thuyết kỹ thuật chưa xác minh |
| Leadership / business owner | Nắm tác động và quyết định | Impact, severity, risk, mitigation, business consequence, resource request | Log/trace chi tiết |
| Người dùng / khách hàng | Hiểu ảnh hưởng và cách ứng phó | Service/hành trình bị ảnh hưởng, thời điểm, trạng thái, hướng dẫn, next update | Tên host nội bộ, stack trace, thông tin vendor chưa xác minh |
| Public / external stakeholders | Thông tin được phép công bố | Facts đã duyệt, phạm vi công bố, kênh hỗ trợ | Thông tin bảo mật hoặc nội bộ |

### Vai trò trong quy trình

| Vai trò | Trách nhiệm |
|---|---|
| **Incident Commander (IC)** | Xác nhận ưu tiên, trạng thái incident, phạm vi và quyết định điều phối |
| **Communications Lead** | Soạn, quản lý cadence, audience và tính nhất quán giữa các kênh |
| **Technical Lead / Service Owner** | Xác minh facts kỹ thuật, phạm vi và kết quả mitigation |
| **Support Lead** | Chuẩn bị thông tin cho tuyến hỗ trợ và tổng hợp phản hồi người dùng |
| **Approver** | Phê duyệt thông điệp theo policy và mức độ nhạy cảm |
| **Scribe** | Lưu timestamp, nội dung, version, người duyệt và kênh phát hành |

Trong incident nhỏ, một người có thể kiêm nhiều vai trò. Dù vậy, phải nói rõ ai chịu trách nhiệm về nội dung và ai có quyền phê duyệt. Người viết không được tự suy ra quyền công bố chỉ vì họ có quyền truy cập incident channel.

## 4. Phân biệt thông báo nội bộ và thông báo người dùng

### 4.1. Thông báo nội bộ

Một cập nhật nội bộ nên trả lời:

1. Điều gì đã xảy ra và trạng thái hiện tại?
2. Service, region và nhóm người dùng nào bị ảnh hưởng?
3. Facts nào đã được xác nhận và bằng chứng ở đâu?
4. Hypotheses hoặc unknown nào đang được kiểm tra?
5. Mitigation và quyết định nào đã được thực hiện?
6. Rủi ro, dependency hoặc điều kiện dừng nào cần chú ý?
7. Ai đang sở hữu từng action?
8. Khi nào có checkpoint và cập nhật tiếp theo?

Thông báo nội bộ có thể dùng tên service, metric, dashboard và incident role. Chỉ chia sẻ dữ liệu cần thiết trong kênh có quyền phù hợp.

### 4.2. Thông báo người dùng

Một thông báo người dùng nên trả lời:

1. Dịch vụ hoặc chức năng nào đang gặp vấn đề?
2. Người dùng có thể gặp hiện tượng gì?
3. Phạm vi nào đã được xác nhận?
4. Tổ chức đang làm gì để xử lý?
5. Người dùng nên làm gì hoặc tránh làm gì?
6. Khi nào có cập nhật tiếp theo?
7. Người dùng cần liên hệ kênh hỗ trợ nào nếu có vấn đề cụ thể?

Không yêu cầu người dùng thực hiện workaround chưa được kiểm thử hoặc có nguy cơ tạo giao dịch trùng. Nếu chưa có hướng dẫn an toàn, nói rõ tổ chức đang xác minh và cung cấp kênh hỗ trợ.

### 4.3. Bảng chuyển đổi nội dung

| Nội dung gốc | Bản nội bộ | Bản người dùng |
|---|---|---|
| Error rate checkout tăng ở region A | Metric, query, time window, baseline và owner xác minh | Một số khách hàng ở khu vực A có thể gặp lỗi khi thanh toán |
| Trace timeout tại payment adapter | Trace reference, dependency, giả thuyết cần kiểm tra | Không nêu tên adapter hoặc suy đoán nhà cung cấp |
| Đang kiểm tra retry behavior | Giao payment owner kiểm tra retry và transaction state | Chúng tôi đang điều tra nguyên nhân và kiểm tra trạng thái giao dịch |
| Giới hạn concurrency đã áp dụng | Change ID, phạm vi, kết quả trước/sau, stop condition | Chúng tôi đã áp dụng biện pháp để giảm lỗi và đang theo dõi |
| Chưa xác nhận hết backlog | Ghi số liệu backlog, owner và checkpoint | Một số giao dịch có thể cần thêm thời gian xử lý; chỉ nói khi đã xác nhận điều này |

## 5. Kịch bản thực hành xuyên suốt

Dùng một tình huống giả lập để soạn thông báo ở nhiều trạng thái.

**Bối cảnh:** Dịch vụ checkout của một nền tảng thương mại điện tử xử lý thanh toán qua payment adapter. Lúc 10:02 UTC, alert 5xx chuyển firing tại region A. Synthetic checkout ở region A thất bại ba lần. Một số trace lỗi có span downstream timeout. Chưa có bằng chứng xác nhận provider là nguyên nhân.

Thông tin ban đầu:

| Mục | Dữ kiện giả lập |
|---|---|
| Incident ID | INC-DRILL-008 |
| Service | checkout |
| Phát hiện | 10:02 UTC |
| Phạm vi đã xác nhận ban đầu | Region A |
| Triệu chứng | Một số yêu cầu checkout/thanh toán thất bại hoặc timeout |
| Evidence | Alert, synthetic result và trace mẫu |
| Nguyên nhân | Chưa xác định |
| Người điều phối | IC được chỉ định trong exercise |
| Communications Lead | Người được phân công trong exercise |
| Kênh người dùng | Status page giả lập và mẫu support response |
| Cadence ban đầu | Cập nhật tiếp lúc 10:30 UTC, trừ khi có thay đổi trọng yếu sớm hơn |

Tất cả dữ liệu trong bài là dữ liệu mô phỏng. Khi dùng bài tập trong tổ chức, thay bằng tên dịch vụ, phạm vi, kênh và cadence đã được phê duyệt.

## 6. Trạng thái 1 — Phát hiện và đang xác minh

Ở giai đoạn đầu, một alert có thể chưa đủ để kết luận incident đã ảnh hưởng người dùng. Thông báo nội bộ nên nói rõ tín hiệu nào đã xuất hiện và ai đang xác minh. Nếu policy yêu cầu thông báo người dùng ngay khi có nguy cơ đáng kể, dùng ngôn ngữ thận trọng, nêu rõ phạm vi chưa xác nhận.

### Mẫu thông báo nội bộ

~~~text
[INC-DRILL-008] Tín hiệu bất thường checkout — đang xác minh

Thời điểm phát hiện: 10:02 UTC
Trạng thái: Đang xác minh

Tín hiệu đã ghi nhận:
- Alert checkout 5xx chuyển firing tại region A.
- Synthetic checkout ở region A thất bại 3 lần.
- Một số trace mẫu có downstream timeout.

Phạm vi:
- Đã xác nhận tín hiệu tại region A.
- Chưa xác định phạm vi tenant và các region khác.

Đang thực hiện:
- On-call xác minh error rate và request volume.
- Checkout owner kiểm tra trace/log theo time window.
- IC xác nhận mức độ ảnh hưởng và quyết định bước điều phối tiếp theo.

Chưa biết:
- Nguyên nhân timeout.
- Số lượng giao dịch/người dùng bị ảnh hưởng.

Communications Lead: chuẩn bị bản cập nhật nếu impact được xác nhận.
Cập nhật nội bộ tiếp theo: 10:15 UTC hoặc sớm hơn nếu có thay đổi trọng yếu.
~~~

### Mẫu thông báo người dùng khi cần cảnh báo sớm

~~~text
Chúng tôi đang kiểm tra dấu hiệu gián đoạn đối với chức năng thanh toán ở một khu vực.

Hiện tại, chúng tôi chưa xác nhận đầy đủ phạm vi ảnh hưởng. Nếu bạn gặp lỗi khi hoàn tất thanh toán, vui lòng kiểm tra trạng thái đơn hàng trước khi thử lại để tránh tạo yêu cầu trùng lặp.

Chúng tôi sẽ cập nhật thêm khi có thông tin đã xác minh.
~~~

Không phát thông báo người dùng chỉ vì có một alert nội bộ nếu policy không yêu cầu và chưa có bằng chứng về ảnh hưởng. Nếu cần phát cảnh báo sớm, phải nói rõ đây là dấu hiệu đang được kiểm tra.

## 7. Trạng thái 2 — Incident được xác nhận và phạm vi ảnh hưởng rõ hơn

Khi đã có đủ evidence xác nhận ảnh hưởng, cập nhật trạng thái và mô tả rõ phạm vi. Không tiếp tục dùng câu “đang kiểm tra dấu hiệu” nếu incident đã được tuyên bố.

### Mẫu thông báo nội bộ

~~~text
[INC-DRILL-008] Checkout incident được xác nhận — Region A

Thời điểm xác nhận: 10:12 UTC
Trạng thái: Investigating
Severity: Theo phân loại exercise hiện hành

Facts:
- Checkout 5xx tăng so với baseline trong cửa sổ đã ghi.
- Synthetic checkout tại region A tiếp tục thất bại.
- Trace mẫu ghi nhận timeout ở lời gọi downstream payment adapter.

Phạm vi:
- Region A đã được xác nhận có ảnh hưởng.
- Chưa có kết luận về region B và các tenant ngoài mẫu kiểm tra.

Hypotheses:
- Timeout có thể liên quan đến adapter hoặc dependency phía sau.
- Chưa có bằng chứng đủ để xác nhận nguyên nhân.

Điều phối:
- IC: điều phối incident và quyết định escalation.
- Technical Lead: khoanh vùng dependency và kiểm tra telemetry.
- Payment owner: xác minh outbound timing và transaction state.
- Communications Lead: quản lý cập nhật support/status page.

Rủi ro cần chú ý:
- Không hướng dẫn người dùng thử thanh toán lặp lại khi chưa xác minh trạng thái giao dịch.
- Không tuyên bố provider là nguyên nhân ở thời điểm này.

Checkpoint tiếp theo: 10:30 UTC.
~~~

### Mẫu thông báo người dùng

~~~text
Chúng tôi đang gặp sự cố ảnh hưởng đến một số yêu cầu thanh toán tại khu vực A.

Bạn có thể gặp lỗi hoặc thời gian chờ lâu khi hoàn tất checkout. Đội ngũ kỹ thuật đang điều tra và làm việc để khôi phục dịch vụ.

Nếu giao dịch hiển thị trạng thái chưa rõ, vui lòng kiểm tra trạng thái đơn hàng hoặc liên hệ bộ phận hỗ trợ trước khi thử thanh toán lại.

Chúng tôi sẽ cập nhật tình hình tiếp theo lúc 10:30 UTC.
~~~

Thông báo chỉ nói region A vì đó là phạm vi đã xác nhận. Không dùng “toàn bộ khách hàng” hoặc “mọi giao dịch” khi dữ liệu không hỗ trợ.

## 8. Trạng thái 3 — Đang điều tra, có thêm bằng chứng

Khi có bằng chứng mới, cập nhật facts và hypotheses. Không viết lại lịch sử theo cách khiến người đọc nghĩ đội đã biết nguyên nhân từ đầu.

Giả sử exercise cung cấp thêm dữ kiện: region B có error rate bình thường; request outbound từ adapter đã được gửi nhưng response chậm; provider status chưa có xác nhận độc lập.

### Mẫu thông báo nội bộ

~~~text
[INC-DRILL-008] Cập nhật điều tra — 10:30 UTC

Trạng thái: Investigating

Thông tin mới:
- Region B hiện chưa ghi nhận dấu hiệu bất thường trong các phép kiểm tra đã chạy.
- Một số request từ payment adapter đã được gửi đi và nhận response sau timeout.
- Provider status chưa có xác nhận độc lập về sự cố.

Đánh giá hiện tại:
- Phạm vi đã xác nhận vẫn là region A.
- Hypothesis về latency ở dependency phía sau đang được kiểm tra.
- Chưa đủ bằng chứng kết luận provider là nguyên nhân.

Việc đang làm:
- Payment owner đối chiếu request ID và outbound timing.
- Data owner kiểm tra trạng thái transaction để phát hiện giao dịch pending hoặc đã authorize.
- Technical Lead tiếp tục phân tích adapter metrics.

Rủi ro:
- Có thể có giao dịch cần đối soát trước khi hướng dẫn người dùng thử lại.
- Nếu phát hiện trạng thái giao dịch không nhất quán, escalates theo quy trình payment/data.

Cập nhật tiếp: 11:00 UTC hoặc khi có thay đổi ảnh hưởng quyết định.
~~~

### Mẫu thông báo người dùng

~~~text
Cập nhật 10:30 UTC — Sự cố thanh toán tại khu vực A

Chúng tôi tiếp tục điều tra lỗi có thể xảy ra khi hoàn tất thanh toán tại khu vực A. Các kiểm tra hiện tại chưa cho thấy cùng dấu hiệu ở khu vực B.

Nguyên nhân vẫn đang được xác minh. Chúng tôi đang kiểm tra cả quá trình xử lý giao dịch để hạn chế nguy cơ khách hàng gửi yêu cầu thanh toán lặp lại.

Nếu giao dịch của bạn có trạng thái chưa rõ, vui lòng liên hệ bộ phận hỗ trợ trước khi thử lại.

Thông tin tiếp theo sẽ được cập nhật lúc 11:00 UTC.
~~~

Chỉ đưa thông tin region B vào thông báo người dùng nếu nó giúp người nhận hiểu phạm vi và dữ liệu đủ tin cậy. Không biến một phép kiểm tra giới hạn thành tuyên bố tuyệt đối rằng region B không bị ảnh hưởng.

## 9. Trạng thái 4 — Đang mitigation

Khi mitigation bắt đầu, thông báo phải phân biệt action đã thực hiện với kết quả đã quan sát. “Đã áp dụng mitigation” không có nghĩa “đã khôi phục”.

Giả sử exercise cung cấp dữ kiện: đội đã giới hạn concurrency của một nhóm worker theo runbook được duyệt; error rate giảm nhưng chưa về baseline; backlog vẫn đang được theo dõi.

### Mẫu thông báo nội bộ

~~~text
[INC-DRILL-008] Mitigation đã áp dụng — 10:45 UTC

Trạng thái: Mitigating

Action:
- Đã áp dụng concurrency limit cho nhóm worker liên quan theo change record được duyệt.
- Phạm vi thay đổi và người thực hiện đã được ghi trong incident log.

Kết quả quan sát:
- Error rate tại region A đang giảm so với thời điểm đỉnh.
- Chỉ số chưa trở về baseline.
- Backlog và transaction state vẫn đang được kiểm tra.

Guardrails:
- Theo dõi error rate, latency, queue age và transaction outcome.
- Dừng/rollback theo stop condition trong runbook nếu dependency hoặc backlog xấu đi.
- Không mở rộng phạm vi thay đổi khi chưa có xác nhận của IC/owner theo policy.

Owner:
- Technical Lead: theo dõi SLI và tác động phụ.
- Payment/data owner: đối soát trạng thái giao dịch.
- Communications Lead: phát hành status update.

Checkpoint: 11:00 UTC.
~~~

### Mẫu thông báo người dùng

~~~text
Cập nhật 10:45 UTC — Chúng tôi đã áp dụng biện pháp giảm ảnh hưởng

Đội ngũ kỹ thuật đã áp dụng một biện pháp để giảm lỗi thanh toán tại khu vực A. Chúng tôi đang ghi nhận dấu hiệu cải thiện, nhưng dịch vụ chưa được xác nhận khôi phục hoàn toàn.

Nếu giao dịch của bạn có trạng thái chưa rõ, vui lòng kiểm tra với bộ phận hỗ trợ trước khi gửi lại yêu cầu thanh toán.

Chúng tôi tiếp tục theo dõi và sẽ cập nhật lúc 11:00 UTC.
~~~

Không nói “mọi giao dịch đã an toàn” nếu chưa đối soát. Không công bố tên worker, topology hoặc cấu hình nội bộ nếu người dùng không cần thông tin đó.

## 10. Trạng thái 5 — Monitoring sau mitigation

Monitoring là giai đoạn kiểm tra xem cải thiện có ổn định và có tác dụng phụ hay không. Thông báo cần nói rõ dịch vụ đang được theo dõi, tiêu chí nào chưa hoàn tất và khi nào quyết định tiếp theo được đưa ra.

Giả sử exercise cung cấp dữ kiện: error rate đã về gần baseline trong 10 phút; synthetic checkout thành công tại region A hai lần liên tiếp; data owner vẫn đang xác minh một nhóm giao dịch pending.

### Mẫu thông báo nội bộ

~~~text
[INC-DRILL-008] Monitoring sau mitigation — 11:00 UTC

Trạng thái: Monitoring

Bằng chứng cải thiện:
- Error rate region A đã về gần baseline trong cửa sổ quan sát 10 phút.
- Synthetic checkout region A thành công 2 lần liên tiếp.
- Region B tiếp tục không có dấu hiệu bất thường trong các kiểm tra hiện có.

Chưa hoàn tất:
- Data owner đang đối chiếu nhóm transaction pending.
- Cần tiếp tục theo dõi backlog và dependency latency.
- Chưa đóng incident.

Quyết định:
- Giữ mitigation hiện tại trong thời gian monitoring theo runbook.
- Không failback hoặc gỡ giới hạn trước khi các điều kiện an toàn đạt.
- IC sẽ đánh giá lại tại checkpoint tiếp theo.

Cập nhật tiếp: 11:20 UTC.
~~~

### Mẫu thông báo người dùng

~~~text
Cập nhật 11:00 UTC — Dịch vụ đang có dấu hiệu phục hồi

Các kiểm tra gần đây cho thấy chức năng checkout tại khu vực A đang hoạt động ổn định hơn. Chúng tôi vẫn tiếp tục theo dõi và xác minh một số giao dịch có trạng thái chưa rõ.

Nếu bạn đã gặp lỗi thanh toán, vui lòng kiểm tra trạng thái đơn hàng hoặc liên hệ hỗ trợ trước khi thử lại.

Chúng tôi sẽ cung cấp cập nhật tiếp theo lúc 11:20 UTC.
~~~

Không đổi trạng thái sang Resolved chỉ vì một vài phép kiểm tra thành công. Cần đạt tiêu chí recovery đã định, bao gồm phạm vi, dữ liệu nghiệp vụ và thời gian ổn định phù hợp.

## 11. Trạng thái 6 — Phục hồi đã được xác nhận

Khi đủ tiêu chí, thông báo có thể chuyển từ Monitoring sang Resolved hoặc trạng thái tương đương của tổ chức. Nêu thời điểm, phạm vi đã xác nhận và điều gì người dùng cần làm nếu vẫn gặp vấn đề.

Giả sử exercise xác nhận: SLI ổn định trong cửa sổ quy định; synthetic checkout thành công ở các region thuộc phạm vi; nhóm giao dịch pending đã được đối soát theo quy trình; IC chấp thuận đóng incident.

### Mẫu thông báo nội bộ

~~~text
[INC-DRILL-008] Recovery verified — 11:20 UTC

Trạng thái: Resolved theo tiêu chí exercise

Bằng chứng:
- Error rate và latency đã ổn định trong cửa sổ xác nhận.
- Synthetic checkout thành công tại các region thuộc phạm vi kiểm tra.
- Backlog trở về ngưỡng vận hành đã định.
- Data owner xác nhận nhóm giao dịch pending đã được xử lý/đối soát theo quy trình.

Quyết định:
- IC xác nhận điều kiện đóng incident đã đạt.
- Mitigation được giữ hoặc gỡ theo change/runbook đã duyệt.
- Các action follow-up được chuyển sang post-incident tracking.

Còn theo dõi:
- Recurrence của failure mode.
- Hiệu quả của action và cập nhật runbook.
- Phản hồi support nếu còn trường hợp người dùng bị ảnh hưởng.

Communications Lead phát hành thông báo resolved và lưu toàn bộ version.
~~~

### Mẫu thông báo người dùng

~~~text
Đã khôi phục — Sự cố thanh toán tại khu vực A

Sự cố ảnh hưởng đến một số yêu cầu thanh toán tại khu vực A đã được khắc phục. Các kiểm tra hiện tại xác nhận chức năng checkout đã hoạt động ổn định trở lại trong phạm vi được theo dõi.

Nếu bạn vẫn gặp vấn đề hoặc giao dịch có trạng thái chưa rõ, vui lòng liên hệ bộ phận hỗ trợ để được kiểm tra.

Chúng tôi xin lỗi vì sự gián đoạn và cảm ơn bạn đã kiên nhẫn trong thời gian xử lý.
~~~

Chỉ dùng câu “đã khắc phục” khi IC và service owner đã xác nhận tiêu chí phục hồi. Nếu một số nhóm người dùng hoặc transaction chưa được kiểm tra, phải nêu giới hạn hoặc tiếp tục monitoring.

## 12. Trạng thái 7 — Sau incident và cập nhật tiếp theo

Đóng incident không đồng nghĩa mọi tác động đã được xử lý. Có thể cần thông báo sau incident nếu khách hàng cần kiểm tra giao dịch, support cần hướng dẫn hoặc tổ chức cam kết cung cấp báo cáo.

### Mẫu nội bộ sau incident

~~~text
[INC-DRILL-008] Chuyển sang post-incident follow-up

Incident đã được đóng theo tiêu chí recovery.

Việc tiếp theo:
- Hoàn thiện timeline và evidence index.
- Đối chiếu action về alert, dependency timeout và transaction reconciliation.
- Chỉ định owner và deadline cho từng action.
- Xác minh hiệu quả mitigation và điều kiện gỡ guardrail.
- Chuẩn bị post-incident review theo quy trình.

Communications:
- Support sử dụng câu trả lời đã duyệt cho các trường hợp còn tồn đọng.
- Nếu có thay đổi về phạm vi hoặc phát hiện ảnh hưởng mới, Communications Lead cập nhật theo escalation path.
~~~

### Mẫu thông báo người dùng sau incident

~~~text
Thông báo sau sự cố thanh toán

Sự cố ảnh hưởng đến một số yêu cầu thanh toán tại khu vực A đã được khắc phục. Chúng tôi đang tiếp tục rà soát các trường hợp giao dịch có trạng thái chưa rõ và sẽ liên hệ qua kênh hỗ trợ phù hợp nếu cần thêm thông tin.

Nếu bạn vẫn thấy giao dịch chưa được cập nhật hoặc có dấu hiệu bị ghi nhận nhiều lần, vui lòng liên hệ bộ phận hỗ trợ và cung cấp mã tham chiếu giao dịch. Không gửi thông tin thẻ hoặc mật khẩu qua kênh hỗ trợ.

Chúng tôi xin lỗi vì sự bất tiện đã gây ra.
~~~

Không hứa sẽ liên hệ từng khách hàng nếu chưa có quy trình và dữ liệu cho phép. Không yêu cầu người dùng gửi thông tin thanh toán nhạy cảm qua email/chat không được phê duyệt.

## 13. Cadence cập nhật và cách xử lý khi chưa có tin mới

Một thông báo tốt vẫn cần được gửi đúng cadence ngay cả khi chưa có kết luận mới. Người nhận cần biết đội vẫn đang làm việc và thời điểm cập nhật tiếp theo.

### Nguyên tắc cadence

- Đặt thời điểm cập nhật tiếp theo trong mỗi thông báo.
- Dùng timezone rõ ràng, ưu tiên UTC hoặc timezone được tổ chức quy định.
- Nếu có thay đổi trọng yếu, cập nhật sớm hơn cadence.
- Nếu chưa có tiến triển, nói rõ đang xác minh điều gì và khi nào cập nhật tiếp.
- Nếu phải lùi thời điểm, thông báo trước thời hạn đã cam kết khi có thể.
- Không gửi nhiều thông báo nhỏ không có thông tin mới; dùng cadence thống nhất.
- Không để nội bộ và người dùng nhận các trạng thái mâu thuẫn.

### Mẫu khi chưa có thay đổi

~~~text
Cập nhật 11:20 UTC — Điều tra vẫn đang tiếp tục

Hiện chưa có thay đổi đáng kể về phạm vi ảnh hưởng đã xác nhận. Đội ngũ đang tiếp tục kiểm tra trạng thái giao dịch và theo dõi các chỉ số ổn định sau biện pháp giảm thiểu.

Chúng tôi chưa có thời điểm khôi phục cuối cùng để chia sẻ. Cập nhật tiếp theo sẽ được đăng lúc 11:40 UTC hoặc sớm hơn nếu có thay đổi quan trọng.
~~~

### Mẫu khi phải lùi cập nhật

~~~text
Cập nhật 11:40 UTC — Cần thêm thời gian xác minh

Chúng tôi cần thêm thời gian để kiểm tra một số giao dịch có trạng thái chưa rõ. Hiện chưa có thay đổi đối với phạm vi ảnh hưởng đã thông báo.

Chúng tôi sẽ cập nhật tiếp lúc 12:00 UTC. Cảm ơn bạn đã kiên nhẫn.
~~~

Không im lặng quá thời điểm đã cam kết. Nếu chưa thể đưa ra thông tin mới, hãy cập nhật đúng hạn với trạng thái xác minh và mốc tiếp theo.

## 14. Điều chỉnh thông báo khi phạm vi thay đổi

Incident có thể mở rộng hoặc thu hẹp. Khi đó, cần sửa nội dung dựa trên evidence mới và giữ lịch sử.

### Khi phạm vi mở rộng

- Nêu điều gì mới được xác nhận.
- Ghi rõ thời điểm phát hiện phần ảnh hưởng mới.
- Không sửa thông báo cũ mà không có lịch sử.
- Đánh giá lại severity và audience.
- Thông báo cho nhóm người dùng mới bị ảnh hưởng.
- Cập nhật support script và internal ownership.

### Khi phạm vi thu hẹp

- Nêu phép kiểm tra nào hỗ trợ kết luận.
- Dùng cụm “các kiểm tra hiện tại chưa ghi nhận...” nếu coverage còn giới hạn.
- Không tuyên bố nhóm còn lại hoàn toàn không bị ảnh hưởng nếu chưa đủ dữ liệu.
- Giữ thông tin đã phát trước đó để tránh người đọc hiểu rằng thông báo cũ chưa từng tồn tại.

### Khi phát hiện tác động nghiệp vụ mới

Nếu phát hiện giao dịch pending, duplicate hoặc data inconsistency, đánh giá lại hướng dẫn người dùng và escalation. Thông báo mới cần nói rõ điều người dùng cần làm, nhưng chỉ khi hướng dẫn đã được data/payment owner và approver xác nhận.

## 15. Approval, phát hành và lưu lịch sử

Trước khi phát hành, kiểm tra:

1. Facts và phạm vi được Technical Lead/Service Owner xác minh.
2. Trạng thái incident và quyết định điều phối được IC xác nhận.
3. Hướng dẫn người dùng được Support/Business owner xác nhận.
4. Nội dung nhạy cảm được review theo policy.
5. Thời điểm cập nhật tiếp theo có người chịu trách nhiệm.
6. Kênh và audience đúng.
7. Version và timestamp được lưu.

### Ma trận phê duyệt gợi ý

| Loại thông báo | Người soạn | Reviewer | Approver |
|---|---|---|---|
| Cập nhật incident channel | Scribe/Comms Lead | Technical Lead hoặc IC | IC theo policy |
| Cập nhật leadership | Comms Lead | IC và business owner | Người có thẩm quyền theo policy |
| Support macro | Support Lead | Service owner/Comms Lead | Support manager hoặc approver |
| Status page | Communications Lead | Technical owner | Incident approver theo policy |
| Thông báo bảo mật/riêng tư | Người được phân công | Security/Privacy/Legal | Người có thẩm quyền chuyên trách |

Không phải mọi tổ chức cần tất cả tầng phê duyệt cho mọi thông báo. Cần có quy trình nhanh cho incident nghiêm trọng nhưng vẫn phải giữ người chịu trách nhiệm và audit trail.

### Communication log

Ghi ít nhất:

- Incident ID.
- Message ID/version.
- Trạng thái incident tại thời điểm phát.
- Audience và channel.
- Nội dung hoặc liên kết bản lưu.
- Người soạn, reviewer và approver.
- Thời điểm phê duyệt và phát hành.
- Next update time.
- Lý do chỉnh sửa hoặc rút thông báo.

Không sửa trực tiếp bản đã phát để xóa nội dung cũ. Nếu cần correction, phát bản cập nhật mới và nêu điều gì được điều chỉnh.

## 16. Những điều không nên đưa vào thông báo người dùng

Tránh công bố:

- Giả thuyết nguyên nhân chưa xác minh.
- Tên host, IP, internal endpoint, stack trace hoặc cấu hình có thể tạo rủi ro bảo mật.
- Credential, token, session ID hoặc dữ liệu cá nhân.
- Chi tiết vendor hoặc đối tác chưa được phép công bố.
- Thông tin về khách hàng khác.
- Cam kết thời gian khôi phục chưa được xác nhận.
- Hướng dẫn retry có thể gây giao dịch trùng.
- Khẳng định không có mất dữ liệu khi chưa đối soát.
- Nội dung đổ lỗi cho cá nhân hoặc nhóm.

Nếu người dùng hỏi nguyên nhân, có thể nói tổ chức đang điều tra và sẽ chia sẻ thêm khi có kết luận đã xác minh và được phép công bố. Trung thực về điều chưa biết tốt hơn đưa ra một lời giải thích hấp dẫn nhưng sai.

## 17. Bài tập thực hành có hướng dẫn

### Bài tập A — Soạn bản cập nhật nội bộ đầu tiên

**Dữ kiện:**

- 10:02 UTC alert checkout 5xx firing tại region A.
- Synthetic checkout thất bại ba lần.
- Chưa có xác nhận về region khác.
- Chưa có nguyên nhân.

**Yêu cầu:**

1. Viết tiêu đề có incident ID và trạng thái.
2. Tách facts, unknowns và action.
3. Giao owner cho xác minh impact và điều tra.
4. Nêu checkpoint tiếp theo.
5. Không khẳng định root cause hoặc severity nếu chưa có căn cứ/policy.

**Tiêu chí tự đánh giá:** Người đọc biết điều gì đã xảy ra, phạm vi nào đã xác nhận, ai đang làm gì và khi nào cập nhật tiếp.

### Bài tập B — Chuyển thành thông báo người dùng

Dùng cùng facts của Bài tập A.

**Yêu cầu:**

1. Mô tả chức năng và triệu chứng bằng ngôn ngữ người dùng.
2. Nêu phạm vi đã xác nhận, tránh nói rộng hơn evidence.
3. Đưa hướng dẫn an toàn hoặc nói rõ chưa có workaround được xác nhận.
4. Nêu thời điểm cập nhật tiếp.
5. Không đưa tên metric, trace, giả thuyết provider hoặc thông tin nội bộ.

**Tiêu chí tự đánh giá:** Người dùng hiểu họ có thể gặp gì, nên làm gì và khi nào có thông tin tiếp.

### Bài tập C — Cập nhật khi mitigation có tác dụng một phần

**Dữ kiện mới:**

- Concurrency limit đã được áp dụng.
- Error rate giảm nhưng chưa về baseline.
- Backlog đang được kiểm tra.
- Transaction reconciliation chưa hoàn tất.

**Yêu cầu:** Viết một bản nội bộ và một bản người dùng. Cả hai phải nói rõ mitigation đã áp dụng, kết quả quan sát và điều chưa hoàn tất. Không tuyên bố resolved.

### Bài tập D — Soạn thông báo resolved

**Dữ kiện mới:**

- SLI ổn định trong cửa sổ theo policy.
- Synthetic thành công ở các region thuộc phạm vi.
- Backlog về ngưỡng vận hành.
- Data owner xác nhận giao dịch cần đối soát đã được xử lý theo quy trình.
- IC chấp thuận đóng incident.

**Yêu cầu:** Soạn bản nội bộ và bản người dùng; nêu thời điểm/phạm vi phục hồi và kênh xử lý trường hợp còn vấn đề.

## 18. Rubric đánh giá thông báo

Dùng rubric bốn mức để review từng bản:

| Tiêu chí | 0 — Thiếu | 1 — Một phần | 2 — Đạt | 3 — Tốt |
|---|---|---|---|---|
| **Accuracy** | Có fact sai hoặc khẳng định không có bằng chứng | Có fact đúng nhưng thiếu scope/time | Facts và scope chính xác | Có nguồn/giới hạn rõ, không suy diễn |
| **Audience fit** | Sai đối tượng hoặc khó hiểu | Có nội dung phù hợp nhưng lẫn chi tiết | Ngôn ngữ và chi tiết phù hợp | Thông tin được ưu tiên theo nhu cầu người nhận |
| **State clarity** | Không rõ trạng thái | Có nhãn nhưng không giải thích | Trạng thái và tiến triển rõ | Phân biệt action, improvement, monitoring và recovery |
| **Unknowns** | Biến giả thuyết thành fact | Có nói chưa rõ nhưng mơ hồ | Nêu điều chưa biết | Nêu cả cách xác minh hoặc giới hạn |
| **Actionability** | Không có hướng dẫn/owner | Hướng dẫn chưa rõ | Người nhận biết việc cần làm | Có owner, dependency hoặc hướng dẫn an toàn phù hợp |
| **Cadence** | Không có next update | Có thời gian nhưng thiếu timezone/owner | Có mốc tiếp theo rõ | Cadence nhất quán và có cách xử lý khi trễ |
| **Safety/privacy** | Lộ dữ liệu hoặc hướng dẫn nguy hiểm | Có chi tiết thừa cần sửa | Không có thông tin nhạy cảm không cần thiết | Có kiểm tra audience, quyền và rủi ro retry/data |
| **Consistency** | Nội bộ và người dùng mâu thuẫn | Có khác biệt chưa giải thích | Cùng facts và trạng thái | Các bản được đồng bộ version và communication log |

Không lấy điểm trung bình để bỏ qua lỗi nghiêm trọng về bảo mật, hướng dẫn gây giao dịch trùng hoặc thông tin sai về phạm vi ảnh hưởng. Các lỗi đó là critical gap cần sửa trước khi phát hành.

## 19. Mẫu communication record

Mẫu YAML dưới đây minh họa cách lưu một message. Thay giá trị bằng dữ liệu exercise hoặc hệ thống thực tế.

~~~yaml
incident_id: INC-DRILL-008
message_id: MSG-INC-DRILL-008-04
version: 1
incident_state: mitigating
audience: users
channel: simulated_status_page
language: vi
facts:
  - "Một số yêu cầu checkout tại region A bị timeout"
  - "Mitigation đã được áp dụng và error rate đang giảm"
unknowns:
  - "Transaction reconciliation chưa hoàn tất"
message:
  subject: "Cập nhật sự cố thanh toán tại khu vực A"
  body: "Chúng tôi đã áp dụng biện pháp giảm ảnh hưởng và đang tiếp tục theo dõi..."
next_update_at: "2026-12-01T11:00:00Z"
owner: "Communications Lead"
reviewed_by:
  - "Technical Lead"
approved_by: "Incident Commander"
published_at: null
status: draft
correction_of: null
~~~

### Mẫu communication log

~~~yaml
incident_id: INC-DRILL-008
messages:
  - message_id: MSG-001
    state: validating
    audience: internal
    channel: incident_channel
    version: 1
    published_at: "2026-12-01T10:08:00Z"
    owner: "Scribe"
  - message_id: MSG-002
    state: investigating
    audience: users
    channel: simulated_status_page
    version: 1
    published_at: "2026-12-01T10:15:00Z"
    owner: "Communications Lead"
  - message_id: MSG-003
    state: mitigating
    audience: users
    channel: simulated_status_page
    version: 1
    published_at: "2026-12-01T10:45:00Z"
    owner: "Communications Lead"
~~~

Các timestamp và ID là dữ liệu giả lập. Trong môi trường thực, communication log cần dùng nguồn thời gian chuẩn và nơi lưu được tổ chức phê duyệt.

## 20. Những lỗi thường gặp

| Lỗi | Hệ quả | Cách sửa |
|---|---|---|
| Dùng cùng một bản cho mọi audience | Nội bộ thiếu chi tiết điều phối, người dùng bị quá tải thông tin | Tách bản theo audience từ cùng facts |
| Nêu nguyên nhân khi mới có hypothesis | Gây hiểu nhầm và mất tin cậy | Ghi rõ đang điều tra |
| Không nói phạm vi | Người dùng tưởng toàn bộ hoặc không ai bị ảnh hưởng | Nêu service, region và giới hạn |
| Gọi mitigation là recovery | Người dùng quay lại quá sớm, đội dừng theo dõi | Phân biệt Mitigating, Monitoring và Resolved |
| Không có next update | Người nhận không biết khi nào có tin mới | Ghi thời điểm và owner |
| Hứa ETA không có căn cứ | Tạo cam kết sai và phải đính chính | Nói rõ chưa có ETA được xác nhận |
| Hướng dẫn retry quá sớm | Có thể tạo giao dịch trùng | Xác minh transaction state và hướng dẫn an toàn |
| Chia sẻ trace/log nội bộ | Rò rỉ dữ liệu hoặc chi tiết hệ thống | Chỉ dùng thông tin đã duyệt cho audience |
| Sửa/xóa thông báo cũ | Mất lịch sử và khó hiểu diễn biến | Phát correction/update mới |
| Không đồng bộ support và status page | Người dùng nhận câu trả lời mâu thuẫn | Dùng nguồn thông tin chuẩn và communication log |

## 21. Checklist trước khi phát hành

- [ ] Incident ID, trạng thái và timestamp đúng.
- [ ] Audience, channel và mục đích được xác định.
- [ ] Facts được xác minh bởi owner phù hợp.
- [ ] Phạm vi ảnh hưởng không rộng hơn bằng chứng.
- [ ] Hypotheses và unknowns không bị trình bày như kết luận.
- [ ] Mitigation được phân biệt với recovery.
- [ ] Hướng dẫn người dùng đã được kiểm tra an toàn.
- [ ] Không có credential, dữ liệu cá nhân hoặc chi tiết nhạy cảm không cần thiết.
- [ ] Không có ETA hoặc cam kết chưa được phê duyệt.
- [ ] Next update time có timezone và owner.
- [ ] Nội bộ, support và status page nhất quán.
- [ ] Reviewer/approver đúng theo policy.
- [ ] Version, message ID và communication log được lưu.
- [ ] Có quy trình correction nếu facts thay đổi.

## 22. Bài tập tự kiểm tra

**Câu 1.** Một trace có timeout ở payment adapter. Có thể thông báo người dùng rằng nhà cung cấp thanh toán đang gặp sự cố không?

**Gợi ý:** Không. Trace là bằng chứng về một request/span, chưa xác nhận trạng thái provider. Có thể nói đội đang điều tra lỗi xử lý thanh toán nếu impact đã xác nhận.

**Câu 2.** Mitigation làm error rate giảm nhưng chưa về baseline. Có nên phát thông báo Resolved?

**Gợi ý:** Không. Dùng trạng thái đang mitigation hoặc monitoring, nêu kết quả quan sát và điều kiện còn chờ.

**Câu 3.** Đã đến giờ cập nhật nhưng chưa có tiến triển. Có nên đợi đến khi có nguyên nhân?

**Gợi ý:** Không. Gửi cập nhật ngắn đúng cadence, nói chưa có thay đổi đáng kể, việc đang xác minh và thời điểm cập nhật tiếp.

**Câu 4.** Một số giao dịch có trạng thái pending. Có nên khuyên khách hàng thanh toán lại?

**Gợi ý:** Không trước khi payment/data owner xác minh trạng thái và phê duyệt hướng dẫn. Khuyên kiểm tra đơn hàng hoặc liên hệ support theo kênh chính thức.

**Câu 5.** Region B không có lỗi trong một synthetic check. Có thể viết “Region B hoàn toàn không bị ảnh hưởng” không?

**Gợi ý:** Không. Nêu đúng phạm vi kiểm tra, ví dụ “các kiểm tra hiện tại tại region B chưa ghi nhận dấu hiệu tương tự”, nếu thông tin đó có ích cho người nhận.

## 23. Checklist hoàn thành bài thực hành

- [ ] Đã xác định audience và người chịu trách nhiệm truyền thông.
- [ ] Đã viết thông báo nội bộ cho các trạng thái chính.
- [ ] Đã viết thông báo người dùng tương ứng.
- [ ] Hai luồng nhất quán về facts, thời điểm và phạm vi.
- [ ] Đã nêu điều chưa biết và không suy đoán nguyên nhân.
- [ ] Đã phân biệt investigating, mitigating, monitoring và resolved.
- [ ] Có cadence và next update cho từng message.
- [ ] Đã kiểm tra hướng dẫn an toàn cho người dùng.
- [ ] Đã kiểm tra privacy/security và approval.
- [ ] Đã lưu version, owner, approver và communication log.
- [ ] Đã dùng rubric đánh giá và ghi critical gaps.
- [ ] Đã cập nhật bản nháp khi inject mới thay đổi phạm vi hoặc trạng thái.

**Đầu ra của bài thực hành** là một bộ thông báo có thể theo dõi xuyên suốt vòng đời incident: nội bộ nhận đủ thông tin để điều phối và ra quyết định; người dùng hiểu ảnh hưởng, cách ứng phó và thời điểm cập nhật tiếp; mọi thay đổi đều dựa trên facts, có người chịu trách nhiệm và giữ được lịch sử truyền thông.
