# Đặt tiêu chí phục hồi theo tác động và chỉ số người dùng

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt **giảm thiểu tác động (mitigation)**, **khôi phục năng lực kỹ thuật**, **khôi phục kết quả nghiệp vụ**, **xử lý tồn đọng** và **đóng incident**; biết vì sao các mốc này có thể khác nhau.
- Chuyển mô tả tác động “người dùng không thực hiện được việc gì” thành **điều kiện phục hồi có thể đo**: hành trình, cohort, chỉ số mức dịch vụ hướng người dùng (*SLI*), ngưỡng, thời gian quan sát, nguồn dữ liệu và điều kiện an toàn.
- Xác định tử số/mẫu số của tỷ lệ hoàn tất, tính độ trễ đầu-cuối, phân biệt **HTTP success với business success**, xử lý tác vụ bất đồng bộ, trường hợp pending và trạng thái không xác định.
- Thiết lập bộ **recovery gates** cho kết quả người dùng, mức độ ổn định, backlog/queue age, phụ thuộc, tính toàn vẹn dữ liệu và telemetry; tránh tuyên bố khôi phục chỉ vì biểu đồ hạ tầng đã “xanh”.
- Tổ chức xác nhận khôi phục trong Incident Command, phân vai phê duyệt, kiểm tra hiệu lực can thiệp, thông báo trạng thái rõ ràng và duy trì giám sát sau phục hồi.
- Ghi kết quả vào runbook và postmortem không đổ lỗi, kiểm định tiêu chí bằng diễn tập để nâng cao năng lực **DEVOPS_INCIDENT_MANAGEMENT**.

## 1. Câu hỏi cốt lõi: người dùng đã làm được việc gì trở lại?

Một dịch vụ checkout có thể trả 99,9% HTTP `202 Accepted` sau khi rollback, nhưng phần lớn đơn vẫn chờ xử lý ở message broker. CPU, error rate và readiness của API đã trở lại bình thường; tuy nhiên khách hàng **chưa nhận được xác nhận đơn hoặc trạng thái thanh toán cuối**. Nếu Incident Commander tuyên bố “dịch vụ đã phục hồi” chỉ dựa trên 5xx, đội sẽ bỏ sót tác động đang tiếp diễn.

Phục hồi cần được định nghĩa ở **ranh giới trải nghiệm và nghĩa vụ nghiệp vụ**. Với checkout: một người dùng tạo đơn, hệ thống xác định và hiển thị trạng thái cuối đúng thời hạn, không tính hai lần thanh toán và không làm mất đơn. Với tìm kiếm: truy vấn hợp lệ trả kết quả có độ mới đáp ứng nhu cầu, trong thời hạn chấp nhận được. Với dịch vụ xuất hóa đơn: bản PDF phải thực sự sẵn sàng cho người dùng, không phải chỉ ghi “job đã nhận”.

Trong quản lý sự cố, ba câu hỏi khác nhau cần ba loại bằng chứng:

1. **Tác động đã ngừng lan rộng chưa?** New user operations có còn thất bại hoặc chậm quá hạn không?
2. **Hệ thống đã xử lý được các nghĩa vụ còn tồn chưa?** Backlog, đơn pending, thao tác có kết quả không rõ và dữ liệu không nhất quán có được xử lý/đối soát không?
3. **Tình trạng có đủ bền vững để xác nhận phục hồi chưa?** Các SLI có đạt ngưỡng trong cửa sổ phù hợp, trên mọi nhóm quan trọng, với telemetry đáng tin và guardrails an toàn không?

> **Nguyên tắc:** Phục hồi không phải chỉ là “đã thực hiện xong thao tác sửa lỗi”. Phục hồi là **kết quả người dùng được xác nhận** trong phạm vi bị ảnh hưởng, cộng với việc xử lý các rủi ro còn lại ở mức được chính sách incident cho phép.

## 2. Phân biệt giảm thiểu, phục hồi và đóng incident

### 2.1. Các mốc không nhất thiết trùng nhau

| Trạng thái/mốc | Ý nghĩa | Điều có thể quan sát | Chưa thể mặc định |
| --- | --- | --- | --- |
| **Incident đang tác động** | Hành trình người dùng suy giảm ngoài ngưỡng cho phép | Completion SLI giảm, timeout, lỗi nghiệp vụ, pending tăng | Chưa rõ một nguyên nhân duy nhất |
| **Đã áp dụng giảm thiểu** | Một thay đổi nhằm hạn chế tác động đã có hiệu lực | Retry giảm, rollback có hiệu lực, traffic được điều tiết | Chưa chắc thành công hoặc an toàn |
| **Đang phục hồi** | Các dấu hiệu theo hướng tốt hơn nhưng còn vi phạm hoặc tồn đọng | Successful throughput tăng, backlog giảm, nhóm mới khỏe dần | Chưa đủ tiêu chí tuyên bố recovered |
| **Khôi phục năng lực kỹ thuật** | Hệ thống có thể tiếp nhận và xử lý công việc mới ổn định hơn | p95/p99, error, saturation và pool wait về mức phù hợp | Giao dịch cũ đã hoàn tất, trạng thái cuối nhất quán |
| **Khôi phục dịch vụ theo người dùng** | Các điều kiện phục hồi đã thống nhất được xác minh | SLI end-to-end, cohorts, data integrity và stability gates đạt | Tất cả action items dài hạn đã hoàn thành |
| **Đóng incident** | Theo quy trình, IC xác nhận trạng thái, truyền thông và bàn giao phần còn lại | Log quyết định, owner, residual issues, monitoring | Postmortem đã xong hoặc không còn rủi ro nào |
| **Khắc phục tận gốc/phòng ngừa** | Các yếu tố góp phần được xử lý và kiểm định về dài hạn | Thiết kế, tests, capacity, runbook và alert cải tiến | Là điều kiện bắt buộc để dừng mọi incident đang tác động |

Trong một số tổ chức, “resolved”, “recovered”, “mitigated” hay “closed” có định nghĩa vận hành khác nhau. **Dùng quy ước nội bộ đã được phê duyệt** và ghi rõ nghĩa thực tế của trạng thái trong incident notes; không áp các nhãn của bảng này như một tiêu chuẩn phổ quát.

### 2.2. Một sự cố có thể cần nhiều mốc phục hồi

```mermaid
flowchart LR
    I[Impact bắt đầu] --> A[IC tiếp nhận]
    A --> M[Biện pháp giảm thiểu có hiệu lực]
    M --> T[Luồng giao dịch mới bắt đầu khỏe]
    T --> B[Backlog và pending được xử lý/đối soát]
    B --> V[Đủ cửa sổ và điều kiện xác nhận]
    V --> R[IC xác nhận recovered]
    R --> C[Bàn giao giám sát và đóng incident theo quy trình]
```

Một luồng mới có thể khỏe trước khi giao dịch cũ được xử lý. Ngược lại, backend throughput đã hồi phục nhưng nhóm khách hàng dùng phiên bản mobile cũ vẫn không hoàn tất được hành trình. Cả hai trường hợp đòi hỏi **kiểm tra theo nhóm và trạng thái cuối**, không chỉ kiểm tra host health.

## 3. Bắt đầu từ tác động: định nghĩa đúng hành trình và phạm vi

### 3.1. Mô tả tác động mà không gắn nguyên nhân chưa xác minh

Một mô tả hữu ích:

> “Từ khoảng 14:06, tại region A, một phần khách dùng phương thức thanh toán M tạo đơn nhưng không nhận được trạng thái cuối trong 2 phút; số đơn pending quá hạn tăng. Gateway vẫn tiếp nhận request nên tỷ lệ 5xx chưa phản ánh đầy đủ mức ảnh hưởng.”

Mô tả này xác định **ai**, **không làm được việc gì**, **từ khi nào**, **phạm vi nào**, **ngưỡng thời gian nào** và **khoảng trống quan sát**. Nó không vội nói “do database” hoặc “do phiên bản mới”.

### 3.2. Xác định cohort bị ảnh hưởng và những nhóm không được che lấp

| Chiều phân nhóm | Vì sao có ích | Ví dụ |
| --- | --- | --- |
| Region/zone/POP | Lỗi hạ tầng, routing hoặc phụ thuộc theo vùng | Region A vs region B |
| API route/hành trình | Một API khác vẫn khỏe có thể làm metric tổng trông tốt | Checkout vs xem catalog |
| Payment method/provider | Callback, webhook, rate limit hoặc auth khác nhau | Phương thức M vs N |
| Client/version/platform | Cấu hình, SDK, retry hoặc tương thích khác nhau | Android cũ vs web mới |
| Canary/stable | Dùng để xem can thiệp hoặc thay đổi có đặc thù phiên bản | Stable 80%, canary 20% |
| Tier khách hàng/chức năng trọng yếu | Phát hiện ảnh hưởng các nhóm đặc biệt quan trọng | Đơn hàng định kỳ, khách doanh nghiệp |
| Job type/size | Job nặng có thể bị kẹt dù loại nhẹ bình thường | Hóa đơn 100 trang vs 1 trang |

**Không để trung bình tổng che nhóm lỗi.** Ví dụ 90% traffic ở region B thành công 99,9%, 10% traffic region A thành công 80%; tỷ lệ tổng theo trọng số vẫn gần 97,9%, nhưng nhóm region A đang chịu tác động đáng kể. Một “recovery gate” chỉ cho toàn vùng có thể che việc nhóm nhỏ vẫn lỗi.

Cohort phải được gán bằng thuộc tính **độc lập với outcome**, không chọn “các request đã thành công” rồi tính tỷ lệ success. Với trải nghiệm người dùng nhiều bước, cần một **logical operation ID** để không đếm retry thành giao dịch mới.

### 3.3. Nêu rõ ranh giới “thành công”

Mỗi hành trình nên có một điều kiện business success rõ ràng:

| Hành trình | Success đúng nghĩa | Tín hiệu kỹ thuật dễ đánh lừa |
| --- | --- | --- |
| Checkout | Đơn đạt trạng thái cuối hợp lệ đúng hạn; trạng thái tiền tệ được xác minh và nhất quán | HTTP 202, `POST /checkout` 2xx, “event published” |
| Thanh toán | Ý định thanh toán có kết quả được xác thực, không thu tiền trùng | Client nhận 200 từ payment adapter trước webhook |
| Xuất hóa đơn | PDF hợp lệ được lưu, truy cập được và ghi trạng thái `READY` | Worker ACK message, CPU giảm |
| Đăng nhập | Người dùng được cấp session/token hợp lệ và dùng được dịch vụ cần thiết | Auth service 200 nhưng downstream từ chối |
| Tìm kiếm | Trả kết quả đúng phạm vi và độ mới, trong latency mục tiêu | Endpoint 200 với kết quả rỗng do index chậm |
| Gửi thông báo | Mốc giao nhận đáp ứng hợp đồng nghiệp vụ, nếu được đo | Queue consumer success nhưng provider chưa nhận |

Không phải mọi hệ thống đều có SLI nghiệp vụ hoàn chỉnh từ đầu. Trong incident, nếu thiếu, đội nên **ghi mức tin cậy và dùng nguồn kiểm chứng an toàn** (ledger, audit, synthetic hoặc đối soát theo mẫu), sau đó tạo action item để bổ sung instrumentation.

## 4. Xây dựng tiêu chí theo công thức rõ ràng

### 4.1. Định nghĩa SLI theo cohort bắt đầu và kết quả cuối

Đối với quy trình bất đồng bộ có thời hạn xác nhận 2 phút, một định nghĩa ví dụ:

- **Đơn vị:** một **logical checkout** hợp lệ, không đếm lại các HTTP retries.
- **Tập đủ điều kiện:** checkouts bắt đầu trong cửa sổ thời gian và **đã đủ 2 phút tính đến mốc đánh giá**, trừ các loại hoạt động được loại theo quy định SLI từ trước.
- **Thành công đúng hạn:** operation đạt trạng thái nghiệp vụ thành công được xác minh trước hoặc đúng `start_time + 2 phút`.
- **Thất bại đúng nghĩa:** operation đã được xác minh không đạt kết quả đúng hạn, kể cả thành công nhưng trễ nếu chính SLI đo “đúng hạn”.
- **Chưa xác định:** không đủ dữ liệu kết luận; ghi riêng, **không tự loại khỏi mẫu số** chỉ để tăng success rate.

```text
SLI hoàn tất đúng hạn
  = (Số logical operations đã xác minh thành công đúng hạn)
    / (Tổng logical operations hợp lệ đã đủ hạn đánh giá)

Ví dụ: 1.984 / 2.000 = 99,2%
```

Đây là **tỷ lệ đúng hạn**, không phải “số đơn đã từng hoàn tất dù muộn”. Một đơn hoàn tất sau 5 phút vẫn có thể là nghiệp vụ cuối đã xử lý thành công, nhưng **không** được ghi là on-time theo SLI 2 phút.

### 4.2. Dùng ngưỡng nào?

Trong một tổ chức trưởng thành, ngưỡng phục hồi có thể liên hệ với:

- **SLO/SLI được quản trị:** ví dụ checkout hoàn thành đúng hạn ít nhất 99% trong cửa sổ đánh giá đã định.
- **Baseline trước sự cố:** so cùng cohort, khung giờ, load, version và điều kiện nghiệp vụ.
- **Chính sách severity và mức dịch vụ suy giảm được cho phép:** có thể phân biệt degraded-acceptable với recovered.
- **Các giới hạn an toàn không thể đánh đổi:** không làm sai lệch thanh toán, không mất dữ liệu, không tạo giao dịch trùng.
- **Khả năng quan sát và thời gian cần trưởng thành:** phải có đủ nguồn dữ liệu để kết luận thay vì một biểu đồ tạm thời.

**Không có ngưỡng 99%, 5 phút hay 2 cửa sổ nào là chuẩn bắt buộc cho mọi dịch vụ.** Các ngưỡng trong bài này là giả định đào tạo. Trong production phải lấy từ mục tiêu người dùng, quy định vận hành, phân tích rủi ro và chính sách đã được phê duyệt.

### 4.3. Đặt ít nhất hai loại điều kiện: phục vụ và an toàn

Một định nghĩa recovered đáng tin thường có các **gates**:

| Gate | Câu hỏi cần trả lời | Bằng chứng hoặc nguồn |
| --- | --- | --- |
| **User outcome** | Nhóm bị ảnh hưởng có hoàn tất được hành trình đúng hạn không? | Business SLI theo cohort đã trưởng thành |
| **Coverage/phạm vi** | Có cohort/region/client quan trọng nào vẫn suy giảm không? | Tỷ lệ theo nhóm và số mẫu |
| **Stability** | Kết quả có bền qua các cửa sổ và mức tải đại diện không? | Trend trong nhiều cửa sổ phù hợp |
| **Latency/tail** | P95/p99 hoặc end-to-end deadline có ở mức chấp nhận không? | Histogram/trạng thái nghiệp vụ có đủ mẫu |
| **Backlog** | Ready/in-flight/oldest age và DLQ có được kiểm soát không? | Broker metrics và ledger |
| **Data correctness** | Có payment/order trùng, mất, sai trạng thái hoặc outcome chưa rõ không? | Audit, idempotency và reconciliation |
| **Capacity/headroom** | Khi traffic bình thường trở lại, hệ thống có dư địa vận hành không? | RPS, saturation, pool, queue, autoscaler |
| **Telemetry quality** | Nguồn đo đủ fresh, coverage và đúng ngữ nghĩa không? | Heartbeat, scrape health, ingest lag, drop rate |
| **Operational ownership** | Ai xử lý các nghĩa vụ còn tồn, có lịch cập nhật/điều kiện tái mở không? | Incident log, handoff, follow-up ticket |

Một gate kỹ thuật tốt không nhất thiết buộc **mọi tài nguyên trở về đúng giá trị cũ**. Có thể CPU còn cao nhưng user SLI và capacity headroom được kiểm soát; cũng có thể CPU thấp nhưng nghiệp vụ vẫn bị kẹt. Gate phải đo điều thực sự bảo vệ người dùng.

## 5. Chọn cửa sổ xác minh mà không che tác động

### 5.1. Cửa sổ ngắn, dài và độ trưởng thành của outcome

Các phép đo có vai trò khác nhau:

- **Tín hiệu sớm:** queue growth, successful throughput, error, circuit-open, pool wait. Giúp biết giảm thiểu đang có hiệu quả hay gây hại, nhưng chưa chứng minh end-to-end recovery.
- **Cửa sổ outcome đã trưởng thành:** tập operations bắt đầu trong một cửa sổ và đã đủ hạn 2 phút hoặc hơn theo định nghĩa SLI. Cho phép đo tỷ lệ thành công đúng hạn.
- **Cửa sổ ổn định:** một hoặc nhiều cửa sổ liên tiếp không vi phạm gate. Cho bằng chứng rằng hệ thống không chỉ có một điểm hồi phục tạm thời.
- **Theo dõi sau recovered:** giám sát traffic bình thường, việc tồn đọng và các rủi ro đã bàn giao; sẵn sàng tái mở nếu chỉ số xấu đi.

Với một SLI “đạt trạng thái cuối trong 2 phút”, ở 14:40 **chưa thể đánh giá đủ** các đơn bắt đầu 14:39–14:40. Muốn xét cohort 14:30–14:40 phải chờ đến ít nhất 14:42, cộng độ trễ ingest cần thiết. Nếu hệ thống báo cáo `completed` sau xử lý batch 3 phút, còn phải xét độ trễ này trước khi tuyên bố kết quả.

### 5.2. Không dùng một điểm dashboard làm trạng thái phục hồi

Một ảnh chụp lỗi 0% lúc 14:23 có thể là:

- Không còn lỗi thực sự.
- Không có request trong cửa sổ vừa chọn.
- Thống kê 5 phút làm mượt một burst lỗi.
- Mất chuỗi numerator hoặc telemetry.
- API đồng bộ khỏe nhưng queue xử lý bất đồng bộ vẫn chậm.
- Traffic đã giảm rất mạnh so với lúc sự cố và capacity chưa được kiểm chứng.

Cần nhìn **tử số, mẫu số, số mẫu, cohort, sự trưởng thành của outcome, độ tươi của dữ liệu và xu hướng**.

### 5.3. Bao lâu là đủ để xác nhận ổn định?

Không dùng một số phút tùy tiện cho mọi tình huống. Thời gian tối thiểu cần cân nhắc:

1. Hạn end-to-end nghiệp vụ, ví dụ 2 phút hoặc 30 phút.
2. Tần suất request; một route ít traffic cần cửa sổ dài hoặc synthetic checks có căn cứ.
3. Chu kỳ retry/backoff, TTL/cache, queue drain, reconciliation.
4. Propagation của rollout/cấu hình, thời gian warm-up/autoscaling.
5. Độ trễ telemetry, sampling và sự ổn định của dependency.
6. Cửa sổ quan sát có đại diện **tải khi hoạt động bình thường**, không chỉ lúc đã load-shed phần lớn traffic.

Một runbook có thể chọn “hai cửa sổ cohort 10 phút liên tiếp, mỗi cohort đã đủ hạn 2 phút và telemetry đến đủ” cho một dịch vụ tải cao. Đây là **quy tắc đã được thỏa thuận theo dịch vụ**, không phải công thức áp dụng cho dịch vụ tải thấp hoặc hành trình kéo dài nhiều giờ.

## 6. Kiểm soát giao dịch pending, backlog và kết quả chưa xác định

### 6.1. Hai luồng cần xác nhận song song

Khi giảm thiểu có hiệu lực, có thể xảy ra:

```mermaid
flowchart TD
    M[Mitigation có hiệu lực] --> N[New operations]
    M --> O[Operations tồn trước mitigation]
    N --> S{Hoàn tất đúng hạn và an toàn?}
    S -- Có --> V[Đo cohort recovery]
    S -- Không --> X[Tiếp tục impact / chỉnh giảm thiểu]
    O --> P[Phân loại pending, late, failed, unknown]
    P --> R[Drain/reconcile theo runbook có giới hạn]
    R --> C[Kiểm tra trạng thái cuối/idempotency/owner]
    V --> G{Mọi recovery gates phù hợp đạt?}
    C --> G
    G -- Có --> K[IC xác nhận recovered theo chính sách]
    G -- Không --> X
```

**Luồng mới khỏe** là một dấu hiệu mạnh về ngăn tác động mới. **Luồng tồn** phản ánh nghĩa vụ chưa hoàn tất với người dùng đã bị ảnh hưởng. Một dịch vụ có thể khôi phục vận hành nhưng vẫn cần xử lý khách hàng cũ; runbook phải nêu khi nào được ghi “recovered with residual follow-up” và khi nào phải giữ incident mở.

### 6.2. Phân biệt các loại việc tồn

| Loại | Điều cần biết | Hành động phù hợp |
| --- | --- | --- |
| **Ready backlog** | Message chưa nhận; old age và tốc độ drain | Tính drain capacity, điều tiết traffic, theo dõi progress |
| **In-flight/processing** | Đang chạy hay bị kẹt, có timeout/cancellation không | Xem heartbeat, worker progress và giới hạn concurrency |
| **Retry/scheduled** | Khi nào thử lại, số attempts, có gây overload không | Kiểm soát retry budget và retry delay |
| **DLQ/poison messages** | Có lỗi schema hoặc dữ liệu không xử lý được | Phân loại và xử lý theo runbook; không replay hàng loạt |
| **Late completed** | Đã thành công cuối nhưng quá deadline SLI | Không tính lại như on-time; cần xem hậu quả với khách |
| **Unknown outcome** | Có thể đã commit thanh toán/đơn nhưng response mất | Đối soát qua idempotency/ledger/provider contract |
| **Orphaned operations** | Không có trạng thái cuối hoặc không gắn được event | Phân công điều tra; kiểm tra tính toàn vẹn dữ liệu |

**Queue depth về 0** không chứng minh hoàn tất: ready giảm có thể vì chuyển sang DLQ hoặc in-flight. **Broker ACK** cũng không nhất thiết là business commit. Muốn xác nhận recovery, hãy đối chiếu với trạng thái cuối của logical operations, đặc biệt khi có thanh toán hoặc dữ liệu quan trọng.

### 6.3. Rủi ro retry và replay trong quá trình phục hồi

Trong tình huống thanh toán timeout, provider có thể **đã hoàn thành giao dịch** dù caller chưa nhận response. Không tạo idempotency key mới hay replay payment event hàng loạt để “dọn backlog”. Nếu phải xử lý tồn, cần:

- Chủ sở hữu rõ ràng, quyền hạn và kênh audit.
- Định nghĩa event/operation ID và idempotency key theo hợp đồng.
- Kiểm tra trạng thái thật ở nguồn đáng tin và các giao dịch đã có side effect.
- Thử ở nhóm nhỏ an toàn, giới hạn tốc độ replay, guardrails về duplicate charges và downstream capacity.
- Cơ chế dừng, rollback hoặc đối soát khi phát hiện sai lệch.
- Danh sách những operation chưa thể xác nhận, có owner và thời hạn xử lý riêng.

**Một dashboard đẹp không được đánh đổi bằng rủi ro mất tiền hoặc xử lý trùng.**

## 7. Xử lý dữ liệu thiếu và đánh giá tỷ lệ theo khoảng

### 7.1. Kết quả không xác định không được “biến mất khỏi mẫu số”

Giả sử 2.000 logical checkouts hợp lệ đã đủ hạn:

- 1.984 đã xác minh hoàn thành đúng hạn.
- 12 đã xác minh không đúng hạn (thất bại hoặc hoàn thành trễ).
- 4 chưa xác định được trạng thái đúng hạn vì thiếu audit/ingest.

Nếu ba nhóm không trùng nhau và mẫu số đáng tin:

```text
Tỷ lệ đúng hạn tối thiểu = 1.984 / 2.000 = 99,2%
Tỷ lệ đúng hạn tối đa   = (1.984 + 4) / 2.000 = 99,4%

Khoảng logic: [99,2%, 99,4%]
```

Đây là **khoảng giới hạn logic**, **không phải confidence interval thống kê**. Nếu recovery gate yêu cầu tối thiểu 99,0%, thì mức dưới 99,2% đã đáp ứng **gate tỷ lệ** với giả định mẫu số đúng. Tuy nhiên bốn unknown vẫn cần đối soát và **gate an toàn dữ liệu** có thể chưa đạt. Nếu mục tiêu 99,5%, ngay mức lạc quan 99,4% vẫn không đạt, nên không thể công bố phục hồi.

Không lấy **(1.984 / 1.996) ≈ 99,4%** rồi tuyên bố pass bằng cách bỏ bốn unknown, trừ khi định nghĩa SLI chính thức đã loại những operations này theo quy tắc độc lập với outcome; khi thiếu dữ liệu, việc bỏ unknown thường tạo thiên lệch.

### 7.2. Nếu mẫu số cũng không chắc?

Các phép tính trên dựa vào 2.000 operations được nhận diện đầy đủ từ nguồn đáng tin. Nếu gateway, event collector hoặc database ghi nhận thiếu đúng lúc quá tải, mẫu số có thể không đầy đủ. Khi đó:

1. So nguồn ingress với business records, broker/ledger và synthetic checks.
2. Phân biệt retries, duplicate events và logical operations.
3. Ghi mức bất định của **cả tử số lẫn mẫu số**, không chế tạo tỷ lệ chính xác.
4. Nếu không đủ để chứng minh gate, giữ trạng thái **“chưa thể xác nhận”** và áp dụng kế hoạch đo thay thế có kiểm soát.

Đừng đợi telemetry hoàn hảo để bảo vệ người dùng; cũng đừng gọi dữ liệu không đầy đủ là recovered chỉ vì bảng thiếu dòng lỗi.

### 7.3. Khi samples ít hoặc phân nhóm hiếm

Một phân nhóm payment method hiếm có 9/9 giao dịch thành công trong một cửa sổ không đủ để tự tin nó đã khỏe dưới mọi tải. Có thể:

- Tăng cửa sổ quan sát theo SLO và nhu cầu kinh doanh.
- Dùng synthetic transaction có phạm vi/chi phí an toàn nếu có.
- Theo dõi cùng cohort qua nhiều khoảng tải đại diện.
- Dùng thêm tín hiệu upstream/downstream, nhưng ghi rõ chúng là **proxy**, không thay hoàn toàn user SLI.

Không tự động áp đặt một con số mẫu tối thiểu chung khi chưa có mô hình rủi ro. Nếu số mẫu không đủ, ghi “evidence insufficient” và có điều kiện re-escalate.

## 8. Mẫu “hợp đồng phục hồi” trong runbook

Một hợp đồng phục hồi tốt **được xác định trước incident khi có thể**, giảm tranh luận cảm tính ngay lúc căng thẳng. Mẫu YAML sau chỉ minh họa, không phải file cấu hình phải áp dụng trong production:

```yaml
service: checkout
journey: "Tạo đơn -> xác nhận trạng thái cuối"
status_of_example: "TRAINING_ONLY"
affected_cohort:
  region: "region-A"
  payment_method: "M"
unit: "một logical checkout hợp lệ"
clock: "event time UTC; ghi ingest lag riêng"
business_success:
  outcome: "CONFIRMED an toàn, đúng hạn"
  deadline: "2 minutes from started_at"
  denominator: "cohort started_at đã đủ hạn đánh giá"
  exclude: "chỉ các loại trừ SLI có chính sách từ trước"
recovery_gates:
  business_sli:
    minimum_on_time_rate: "99.0%"
    windows: "2 cohort windows liên tiếp, mỗi 10 phút"
    require_mature_outcomes: true
    data_quality: "xác minh denominator và unknown riêng"
  affected_segments:
    rule: "mọi segment trọng yếu đạt ngưỡng đã định"
  safety:
    duplicate_payments: "không phát hiện mới, nguồn audit đáng tin"
    unknown_outcomes: "tất cả có owner và quy trình đối soát"
  backlog:
    rule: "oldest age và DLQ trong phạm vi được duyệt"
    legacy_pending: "phải giải quyết hoặc bàn giao có owner"
  stability:
    rule: "giữ kết quả dưới tải đại diện, không có regression"
  telemetry:
    rule: "coverage/freshness đủ để ra quyết định"
review:
  approver: "Incident Commander theo chính sách"
  evidence: "business ledger, gateway, broker, metrics, logs"
  if_failed: "tiếp tục incident / rollback / re-escalate"
  after_recovered: "giám sát và bàn giao residual work"
```

Các chuỗi như `minimum_on_time_rate: "99.0%"` hay “hai cửa sổ 10 phút” **chỉ là giả định đào tạo**, không phải tiêu chí chính thức của module hay công ty. Thực tế cần nêu ngưỡng riêng cho từng service và loại tác động; đặc biệt, gate an toàn dữ liệu có thể yêu cầu điều kiện **nghiêm ngặt hơn** so với tỷ lệ SLI.

### 8.1. Bảng “bằng chứng – nguồn – người chấp thuận”

| Điều kiện cần xác minh | Người/nhóm thu thập | Nguồn tối thiểu | Người quyết định |
| --- | --- | --- | --- |
| Thành công theo hành trình mới | Investigator/business SME | Ledger/SLI, mẫu số và cohort | IC tổng hợp |
| Latency và availability | Observability SME | Metrics/traces cùng region/route | IC tổng hợp |
| Tồn đọng và trạng thái cuối | Operations + dữ liệu nghiệp vụ | Broker, DB state, DLQ, audit | IC với owner nghiệp vụ |
| Không có duplicate/unknown payment nguy hiểm | Payment SME | Idempotency/ledger/provider confirmation | IC theo chính sách an toàn |
| Không có lỗi lan vùng/nhóm | SME phụ thuộc | Region, version, canary/stable và shared dependencies | IC |
| Độ tin cậy telemetry | Observability on-call | Scrape/ingest/drop/coverage | IC với người chịu trách nhiệm dữ liệu |
| Handoff sau incident | Scribe và action owners | Incident log, tickets, runbook | IC/đầu mối vận hành |

Đây là **phân vai**, không thay thế chính sách cấp quyền của tổ chức. Một người có thể kiêm nhiều vai trò trong đội nhỏ, nhưng **người kết luận recovered** và **người sở hữu các giao dịch chưa rõ** cần được nêu danh tính theo quy trình nội bộ.

## 9. Quy trình xác nhận phục hồi trong Incident Command

### Bước 1. Chốt tác động và phạm vi khi incident bắt đầu

Incident Commander ghi mô tả hành trình bị ảnh hưởng, T0 ước lượng, severity theo policy, và nhóm user/region/version/payment method. Nếu dữ liệu thiếu, ghi rõ mức bất định thay vì dùng một con số quá chính xác.

### Bước 2. Công bố gate phục hồi tạm thời có cơ sở

Dựa trên runbook/SLO hiện hữu, chọn các gate đầu-cuối, an toàn, backlog và dữ liệu. Nếu chưa có tiêu chí chuẩn, IC và SME liên quan cần **ghi nhận tiêu chí tạm trong incident log**, được người có quyền chấp thuận; không thay đổi gate sau khi xem số liệu chỉ để “pass”.

### Bước 3. Theo dõi biện pháp đã có hiệu lực thật sự

Ghi `T_decide`, `T_apply`, `T_effective`: có thể rollout/rollback, traffic shifting, backpressure hoặc tăng capacity. Một lệnh cấu hình thành công không có nghĩa traffic đã dùng policy mới. Đo ngay guardrails để phát hiện tác dụng xấu.

### Bước 4. Kiểm tra tín hiệu sớm nhưng không gọi đó là recovered

So new logical RPS, successful throughput, retries, pool wait, CPU, queue age và 5xx. Các tín hiệu này giúp biết **đang phục hồi** hay **đang suy giảm tiếp**, song business outcome có độ trễ cần trưởng thành.

### Bước 5. Đo các cohorts đã đủ hạn qua cửa sổ thỏa thuận

Với mỗi cửa sổ: xác minh đúng tử số/mẫu số, mẫu đủ đại diện, missing outcomes, timestamp và sampling. So với ngưỡng SLI, baseline và cohort đối chứng phù hợp. **Cùng một request không được xuất hiện nhiều lần vì retry.**

### Bước 6. Kiểm tra các segment trọng yếu và ảnh hưởng lan truyền

Không chỉ xem toàn region. Kiểm tra payment methods, client versions, canary/stable, vùng phụ thuộc và nhóm ít traffic nhưng quan trọng. Nếu workload đã đổi do load shedding hoặc không còn traffic, cảnh giác với false recovery.

### Bước 7. Đối soát tồn đọng, dữ liệu và an toàn

Đi qua pending, retry queue, in-flight, DLQ, unknown payment outcomes và duplicate side effects. Những trường hợp không thể giải quyết ngay phải có **owner, rủi ro, phạm vi, deadline và kênh hỗ trợ khách hàng**. Một số tổ chức cho phép kết thúc incident với residual work đã kiểm soát; điều này **không tương đương** tuyên bố mọi giao dịch đã hoàn tất.

### Bước 8. Xác nhận ổn định, chất lượng quan sát và quyết định

Sau đủ cửa sổ/điều kiện, IC cùng các SME xác nhận:

- Gate kết quả người dùng đạt.
- Gate an toàn dữ liệu và backlog đạt theo chính sách.
- Không có regression ở nhóm chưa thay đổi hoặc dependency chung.
- Nguồn đo fresh/đủ coverage hoặc có kiểm chứng thay thế đáng tin.
- Đã ghi những điều còn chưa xác định và ai theo dõi.

Nếu một gate quan trọng không đạt, trạng thái tiếp tục là **đang phục hồi** hoặc **degraded**, không tự đổi ngưỡng để đóng. Nếu đủ, ghi **T_recovered** và bằng chứng.

### Bước 9. Truyền thông, giám sát sau phục hồi và bàn giao

Thông báo đúng mức cho khách hàng/stakeholder, giữ monitoring trong khoảng hợp lý, điều kiện tái mở nếu tỷ lệ lỗi/queue age tăng lại, và chuyển các việc dài hạn sang chủ sở hữu cụ thể. T0, T_mitigate và T_recovered nên được giữ riêng trong postmortem để không báo cáo sai khoảng thời gian tác động.

```mermaid
flowchart TD
    A[User SLI suy giảm] --> B[IC chốt impact và recovery gates]
    B --> C[Giảm thiểu có kiểm soát]
    C --> D[Quan sát early signals và rủi ro]
    D --> E{Có regression hoặc data hazard?}
    E -- Có --> R[Dừng/rollback, điều phối lại giảm thiểu]
    R --> C
    E -- Không --> F[Chờ cohort đủ hạn và telemetry đủ mới]
    F --> G[Kiểm tra business SLI và các segments]
    G --> H[Đối soát pending, DLQ, unknown, dữ liệu]
    H --> I{Đủ stability, safety và coverage gates?}
    I -- Không --> D
    I -- Có --> J[IC xác nhận recovered và truyền thông]
    J --> K[Giám sát tăng cường, handoff, postmortem]
```

## 10. Case study giả định: checkout được tiếp nhận nhưng không xác nhận đúng hạn

> **Tất cả tên, mốc thời gian, ngưỡng, số liệu và quyết định ở phần này là giả định phục vụ đào tạo.** Không suy chúng là SLO, chính sách severity hoặc tiêu chí phục hồi của một dịch vụ thực tế.

### 10.1. Kiến trúc và tác động

Một checkout flow xử lý như sau:

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant A as Checkout API
    participant Q as Order Queue
    participant W as Order Worker
    participant P as Payment Provider
    participant D as Order DB
    U->>A: POST /checkout
    A->>D: Lưu operation PENDING
    A->>Q: Publish order.created
    A-->>U: HTTP 202 + mã theo dõi
    Q->>W: Deliver message
    W->>P: Xác minh thanh toán/intent
    P-->>W: Kết quả xác thực
    W->>D: Ghi trạng thái CONFIRMED hoặc kết quả cuối khác
    D-->>U: Trạng thái/notification khi sẵn sàng
```

Region A với phương thức thanh toán M chịu tác động vì worker xử lý chậm trong một đợt thay đổi cấu hình giả định, rồi backlog lớn khiến những đơn cũ tiếp tục trễ. Gateway vẫn trả `202` gần như bình thường. SLI được chọn là **logical checkout xác nhận đúng hạn trong 2 phút**, và **gate phục hồi ví dụ** cần ít nhất 99% qua **hai cohort 10 phút liên tiếp** đã đủ thời gian quan sát, không có rủi ro thanh toán trùng và backlog được kiểm soát.

### 10.2. Timeline sự cố và phục hồi

| Mốc giờ giả định | Điều đã xảy ra | Có thể tuyên bố gì? |
| --- | --- | --- |
| 13:40–13:50 | Baseline checkout completion khoảng 99,5% | Trạng thái so sánh |
| 14:00 | Worker cấu hình mới có hiệu lực | Sự kiện thay đổi, chưa tự kết luận nguyên nhân |
| 14:06 | Pending và queue age tăng, on-time completion giảm | T0 tác động người dùng |
| 14:09 | Alert business SLI phát, IC tiếp nhận | T_detect |
| 14:13 | Điều tra thấy worker throughput thấp hơn new orders và retry tăng | Cơ chế ứng viên đang kiểm tra |
| 14:18 | IC rollback cấu hình worker và giới hạn retry theo runbook | Giảm thiểu có hai thao tác được ghi riêng |
| 14:21 | New worker processing rate tăng và pool wait giảm | Đang phục hồi kỹ thuật |
| 14:20–14:30 | Cohort mới cải thiện nhưng vẫn nhiều đơn trễ | Chưa phục hồi nghiệp vụ |
| 14:30–14:40 | Cohort đầu tiên vượt recovery gate 99% | Có **một** cửa sổ đạt, chưa đủ ổn định |
| 14:40–14:50 | Cohort thứ hai cũng vượt recovery gate | Đủ hai cửa sổ sau khi outcome trưởng thành |
| 14:53 | Đối soát tồn đọng/unknown và kiểm tra telemetry | Đủ cơ sở đề xuất recovered nếu mọi gate đạt |
| 14:55 | IC xác nhận recovered, bàn giao những tác vụ còn tồn đã kiểm soát | T_recovered, theo giả định chính sách của ca |
| Sau 14:55 | Giữ giám sát và hậu kiểm | Tránh tái phát, xử lý follow-up |

**Vì sao không công bố tại 14:50?** Cohort bắt đầu tới sát 14:50 có hạn xác nhận đến 14:52 và dữ liệu có thể ingest thêm sau đó. Mốc 14:53 trong ví dụ đã tính đủ 2 phút + độ trễ ghi nhận được kiểm tra. Trong incident thật phải tính theo hệ thống đo cụ thể.

### 10.3. Dữ liệu theo logical checkout

Mỗi hàng là **2.000 logical operations** hợp lệ bắt đầu trong cửa sổ 10 phút, được đánh giá **sau khi toàn bộ cohort đã đủ 2 phút**. Các nhóm kết quả không trùng nhau, mẫu số được đối chiếu từ nguồn ghi đơn nghiệp vụ:

| Cohort | Xác minh đúng hạn | Xác minh trễ/thất bại | Chưa rõ kết quả | Khoảng SLI đúng hạn |
| --- | ---: | ---: | ---: | ---: |
| Baseline 13:40–13:50 | 1.990 | 8 | 2 | **99,5%–99,6%** |
| Incident 14:10–14:20 | 1.470 | 420 | 110 | **73,5%–79,0%** |
| Sau giảm thiểu 14:20–14:30 | 1.810 | 150 | 40 | **90,5%–92,5%** |
| Phục hồi cửa sổ 1: 14:30–14:40 | 1.984 | 12 | 4 | **99,2%–99,4%** |
| Phục hồi cửa sổ 2: 14:40–14:50 | 1.986 | 12 | 2 | **99,3%–99,4%** |

Công thức khoảng SLI:

```text
Lower bound = confirmed_on_time / 2.000
Upper bound = (confirmed_on_time + unknown) / 2.000

Incident:
  Lower = 1.470 / 2.000 = 73,5%
  Upper = (1.470 + 110) / 2.000 = 79,0%

Cửa sổ phục hồi 1:
  Lower = 1.984 / 2.000 = 99,2%
  Upper = (1.984 + 4) / 2.000 = 99,4%

Cửa sổ phục hồi 2:
  Lower = 1.986 / 2.000 = 99,3%
  Upper = (1.986 + 2) / 2.000 = 99,4%
```

**Nhận xét:** Trong ca đào tạo, gate tỷ lệ 99,0% đạt ở cả hai cửa sổ bằng **lower bound** nên không cần giả định unknown là thành công để vượt ngưỡng. Nhưng **gate an toàn dữ liệu** và **tình trạng giao dịch tồn** vẫn phải kiểm tra riêng. Unknown không được xóa khỏi phạm vi trách nhiệm vì tỷ lệ tổng đã đạt.

### 10.4. Recovery không chỉ ở một tỷ lệ

Đội còn quan sát:

| Gate minh họa | 14:23 | 14:53 | Ý nghĩa |
| --- | --- | --- | --- |
| Cohort on-time completion >= 99% qua hai cửa sổ | Chưa đạt | Đạt theo bảng đã trưởng thành | Người dùng mới phục hồi |
| Queue oldest ready age và throughput | Oldest age tăng/chưa ổn | Ready queue age giảm, throughput bền vững vượt arrivals | Hàng đợi đang được kiểm soát |
| DLQ và các bản tin lỗi | Một số message chưa phân loại | Không tăng bất thường; tồn có owner | Không che lỗi bằng cách chuyển việc sang DLQ |
| Unknown payment outcomes | Còn nhiều chưa rõ | Mỗi giao dịch còn lại có owner, đối soát và quy trình an toàn | Không tạo charge trùng khi xử lý |
| Duplicate payment/incorrect state | Chưa đủ xác minh | Audit không phát hiện bất thường mới trong phạm vi kiểm tra | Gate tính đúng đắn có nguồn đáng tin |
| Cohort khác như region B và payment N | Gần baseline, vẫn theo dõi | Ổn định, không xuất hiện spillover | Tránh phục hồi A bằng cách làm B lỗi |
| Telemetry business và broker | Có ingest lag | Freshness/coverage đã đủ theo quy định | Có thể tin vào phép đo |

Đây là **trạng thái định tính giả định**: “giảm” hoặc “được kiểm soát” phải được định nghĩa bằng ngưỡng nội bộ cụ thể nếu đưa vào runbook production. Các unknown còn lại **không mặc nhiên an toàn**; trong ca này, IC chỉ chấp thuận handoff sau khi payment SME xác minh không có thao tác thanh toán lặp, mỗi operation có owner và hạn xử lý được ghi nhận.

Nếu policy của tổ chức yêu cầu **zero unknown** hoặc **zero pending** trước recovered, mốc 14:55 phải được dời cho đến khi điều kiện đó đạt. Không tự thay policy trong incident để hợp thức hóa kết quả.

### 10.5. Chỗ dễ kết luận sai

**Sai lầm 1 – “HTTP 202 đạt 99,9%, đã hồi phục lúc 14:21.”** HTTP 202 chỉ là pha tiếp nhận. Cohort 14:20–14:30 mới đạt 90,5% theo lower bound; vẫn vi phạm gate. Kết luận tại 14:21 là quá sớm.

**Sai lầm 2 – “Backlog giảm thì các đơn cũ đã ổn.”** Ready queue có thể giảm vì chuyển sang in-flight/DLQ hoặc chưa đủ tốc độ drain. Phải đối soát logical operations, số trễ và những sự kiện mất/lặp.

**Sai lầm 3 – “Cửa sổ 14:30–14:40 đạt thì đóng ngay.”** Hợp đồng ví dụ yêu cầu **hai cửa sổ** và outcome trưởng thành; phải kiểm tra thêm nhóm không áp dụng thay đổi và các giao dịch chưa rõ.

**Sai lầm 4 – “Rollback đã chữa tận gốc mọi vấn đề.”** Biện pháp giảm thiểu có thể có hiệu quả nhưng vẫn còn nguyên nhân sâu về retry budget, schema, autoscaling, alert hoặc capacity cần xem ở postmortem.

**Sai lầm 5 – “Tất cả các unknown đều thành công vì không thấy lỗi.”** Sự thiếu dữ liệu chỉ có nghĩa chưa đủ khả năng kết luận. Dùng lower bound để đánh giá gate và xử lý từng unknown theo tính chất nghiệp vụ.

### 10.6. Truyền thông trong ca giả định

**Lúc 14:22 – Đang phục hồi:**

> Một phần đơn hàng tại region A, phương thức thanh toán M, đã được tiếp nhận nhưng chưa có xác nhận đúng hạn từ khoảng 14:06. Sau điều chỉnh xử lý, tốc độ hoàn tất đang tăng và hàng đợi có dấu hiệu giảm. Tuy nhiên, một số giao dịch còn chờ hoặc chưa rõ kết quả; chúng tôi chưa xác nhận dịch vụ đã phục hồi và đang tiếp tục đối soát.

**Lúc 14:43 – Kiểm tra phục hồi:**

> Nhóm giao dịch bắt đầu từ 14:30 đến 14:40 đã đạt tiêu chí hoàn tất đúng hạn trong bài kiểm tra, nhưng đội vẫn theo dõi cửa sổ tiếp theo, các giao dịch tồn và tính nhất quán thanh toán. Hệ thống chưa được xác nhận recovered theo toàn bộ tiêu chí.

**Lúc 14:55 – Xác nhận phục hồi theo giả định của ca:**

> Các cửa sổ xác nhận gần đây của hành trình checkout bị ảnh hưởng đã đạt ngưỡng phục vụ, hàng đợi và phụ thuộc ổn định. Các giao dịch còn cần đối soát đã có chủ sở hữu và quy trình xử lý riêng; không ghi nhận sai lệch thanh toán mới trong phạm vi kiểm tra. Incident Commander xác nhận khôi phục theo tiêu chí đã thống nhất và tiếp tục giám sát tăng cường.

Không tiết lộ order IDs, payment references, thông tin cá nhân hoặc telemetry nội bộ trong thông báo công khai. Truyền thông phải phù hợp với **mức kết luận thật tại thời điểm cập nhật**, không sửa lịch sử trạng thái theo những điều biết sau.

## 11. Dữ liệu và truy vấn minh họa để kiểm chứng

Phần này cung cấp ví dụ về công cụ đo, **không tự tạo ra SLI chính thức**. Metric/nhãn và database schema đều giả định; phải kiểm tra tính đúng ngữ nghĩa trước khi sử dụng trong môi trường thật.

### 11.1. PromQL: theo dõi tín hiệu sớm và tác dụng phụ

Tỷ lệ HTTP 5xx theo region và payment method, **chỉ là tín hiệu kỹ thuật**:

```promql
sum by (region, payment_method) (
  rate(http_server_requests_total{
    service="checkout-api",
    route="/checkout",
    status_code=~"5.."
  }[5m])
)
/
clamp_min(
  sum by (region, payment_method) (
    rate(http_server_requests_total{
      service="checkout-api", route="/checkout"
    }[5m])
  ),
  1e-6
)
```

Nếu series 5xx không tồn tại, phép chia có thể **không trả chuỗi** thay vì 0. Tử số/mẫu số phải có cùng phạm vi và sampling; gateway 5xx vẫn có thể bỏ sót thất bại sau khi API trả 202.

Queue age và backlog trong hệ giả định:

```promql
# Thời gian chờ lâu nhất của message ready, đơn vị giây
max by (region) (
  checkout_queue_oldest_ready_age_seconds{queue="order-events"}
)
```

```promql
# Các job ready chưa được consumer nhận
sum by (region) (
  checkout_queue_ready_jobs{queue="order-events"}
)
```

Các tên metric minh họa; ready không bao gồm in-flight/scheduled/DLQ ở nhiều broker. Cần kiểm tra producer/consumer throughput và business state trước khi dùng queue metrics làm gate.

Nhịp xử lý thành công và đầu vào:

```promql
60 * sum by (region) (
  rate(checkout_operations_finalized_total{
    outcome="confirmed"
  }[5m])
)
```

```promql
60 * sum by (region) (
  rate(checkout_operations_started_total{
    kind="new_logical"
  }[5m])
)
```

Nếu kết quả theo `finalized_total` phát nhiều lần cho một operation, **throughput có thể bị đếm trùng**. Nếu `started_total` đếm request retry, mẫu số không còn là logical checkout. Chỉ dùng các counter này để suy business success khi có contract measurement đúng.

### 11.2. Truy vấn cohort theo business ledger

Với flow bất đồng bộ, **tỷ lệ chính thức** nên dựa vào tập logical operations theo **thời điểm bắt đầu** và outcome cuối được đối soát. SQL minh họa theo cú pháp kiểu PostgreSQL, bảng giả định `checkout_operations` có một dòng mỗi logical checkout:

```sql
-- Tham số: :start_utc, :end_utc, :as_of_utc
-- Đảm bảo mọi operation trong cửa sổ đã đủ 2 phút.
SELECT
  COUNT(*) AS eligible_operations,
  COUNT(*) FILTER (
    WHERE final_state = 'CONFIRMED'
      AND confirmed_at IS NOT NULL
      AND confirmed_at <= started_at + INTERVAL '2 minutes'
  ) AS confirmed_on_time,
  COUNT(*) FILTER (
    WHERE outcome_audit_state = 'UNKNOWN'
  ) AS unknown_outcome
FROM checkout_operations
WHERE region = 'region-A'
  AND payment_method = 'M'
  AND started_at >= :start_utc
  AND started_at < :end_utc
  AND started_at <= :as_of_utc - INTERVAL '2 minutes';
```

**Điều kiện quan trọng của ví dụ:** `outcome_audit_state = 'UNKNOWN'` chỉ áp dụng khi chưa xác định được tính đúng hạn và **không được đồng thời** nằm trong nhóm confirmed_on_time. Một đơn hiện đã CONFIRMED nhưng hoàn thành trễ là **known late**, không phải unknown. Để ra bộ số có thể đối soát, cần định nghĩa trạng thái và ràng buộc dữ liệu sao cho ba nhóm **on-time, known not-on-time, unknown** loại trừ nhau.

Trong production, truy vấn phải dùng **phân quyền**, parameterized query, chỉ mục, cửa sổ đủ hẹp và nguồn audit đáng tin; tránh full scan bảng lớn lúc hệ thống đang suy giảm. Nếu ledger eventual consistency hoặc final state bị sửa sau đó, phải có quy tắc thời điểm chốt kết quả và hành vi đối soát được ghi rõ.

### 11.3. Kiểm tra độ mới và mất dữ liệu

```promql
# Ví dụ heartbeat do service instrumentation phát mỗi chu kỳ
absent_over_time(
  business_sli_source_heartbeat{
    service="checkout-ledger-exporter",
    region="region-A"
  }[10m]
)
```

Một heartbeat vắng mặt có thể do hệ thống đo bị lỗi hoặc do label/target đổi, nên không tự suy dịch vụ checkout ngừng hoạt động. Ngoài heartbeat, kiểm tra exporter/collector drops, lag, sampling và mốc thời gian kết quả nghiệp vụ trưởng thành. **Nếu dữ liệu chưa đủ, gate về chất lượng dữ liệu chưa đạt** dù graph ratio hiện vẻ đẹp.

## 12. Những sai lầm thường gặp khi công bố phục hồi

| Sai lầm | Vì sao nguy hiểm | Cách khắc phục |
| --- | --- | --- |
| Xác nhận recovered ngay sau khi rollback/deploy hoàn tất | Thay đổi có thể chưa có hiệu lực hoặc không giải quyết tác động | Ghi T_effective, theo dõi cơ chế và kết quả người dùng |
| Chỉ xem HTTP 2xx/5xx | Bỏ qua workflow bất đồng bộ, timeout client, pending | Dùng business SLI end-to-end |
| Dùng trung bình toàn dịch vụ che một cohort lỗi | Nhóm nhỏ tiếp tục chịu ảnh hưởng lớn | Kiểm tra affected segments và mẫu số |
| Không chờ outcome trưởng thành | Những đơn mới chưa đủ hạn bị tính sai | Dùng cohort theo started_at và cutoff rõ |
| Loại unknown khỏi mẫu số | Tỷ lệ success bị đẩy cao giả | Dùng khoảng giới hạn và đối soát unknown |
| Thấy ready queue = 0 rồi đóng | Có thể chuyển thành in-flight, retry hoặc DLQ | Đối chiếu trạng thái cuối và event IDs |
| Xem p95 kỹ thuật tốt là recovery | Người dùng có thể còn trễ do queue hoặc bước sau | Đo end-to-end và tail theo nghiệp vụ |
| Hạ traffic làm error rate thấp và gọi là ổn định | Chưa biết capacity đủ cho tải bình thường | Quan sát tải đại diện, headroom và các nhóm được phục vụ |
| Không kiểm tra tính toàn vẹn | Retry/replay có thể gây trùng thanh toán/đơn | Idempotency, payment reconciliation và audit |
| Kết luận từ metric no-data là không có lỗi | Mất nguồn đo đúng lúc outage | Kiểm tra coverage, heartbeat, ingest lag |
| Thay recovery gate sau khi thấy số liệu | Tạo “thành công” bằng định nghĩa lại mục tiêu | Ghi gate trước/được phê duyệt và lý do thay đổi |
| Không có owner cho việc tồn | Giao dịch cũ bị bỏ sót sau khi đội giải tán | Handoff, residual work, deadline và điều kiện tái mở |

## 13. Truyền thông, mức chắc chắn và trạng thái của incident

### 13.1. Phân loại câu nói theo trạng thái thật

| Trạng thái | Cách mô tả đúng |
| --- | --- |
| **Investigating** | “Tác động đã được ghi nhận; đội đang xác định phạm vi và cơ chế.” |
| **Mitigating** | “Đã bắt đầu một biện pháp nhằm giảm tác động; chưa xác nhận hiệu quả cuối.” |
| **Recovering** | “Các chỉ số kỹ thuật và kết quả mới đang cải thiện; còn chưa đạt đủ ngưỡng/cửa sổ.” |
| **Recovered** | “Các tiêu chí phục hồi đã thống nhất đạt với nguồn xác minh phù hợp; còn việc được bàn giao có owner.” |
| **Monitoring** | “Dịch vụ đáp ứng tiêu chí, tiếp tục giám sát dấu hiệu tái phát theo kế hoạch.” |

Một số tổ chức gộp hoặc đổi thứ tự các trạng thái; thông điệp phải diễn giải **đúng nghĩa hành động và mức phục hồi**, không chỉ dựa vào tên trạng thái UI.

### 13.2. Bản cập nhật nên trả lời điều gì?

- **Ảnh hưởng:** Hành trình nào, nhóm người dùng nào, mức ảnh hưởng đã kiểm chứng.
- **Việc đã làm:** Can thiệp nào có hiệu lực, lúc nào, có guardrails.
- **Dấu hiệu phục hồi:** SLI, throughput, backlog, độ trễ và tình trạng dữ liệu.
- **Điều còn tồn:** Pending, unknown outcomes, cohort chưa phục hồi hoặc chất lượng telemetry chưa đủ.
- **Kế hoạch:** Điều kiện xác nhận tiếp theo, owner và khi nào sẽ cập nhật theo quy định.

Tránh các câu như “toàn bộ dữ liệu đã an toàn” nếu mới xem dashboard HTTP hoặc “đã tìm ra nguyên nhân chắc chắn” khi chỉ biết rollback có hiệu quả. Truyền thông công khai không cần phơi bày ID giao dịch, trace ID và thông tin nhạy cảm.

## 14. Postmortem không đổ lỗi và cải tiến runbook

Tiêu chí phục hồi là một phần của **bằng chứng incident**, không chỉ một câu trạng thái trong chat. Postmortem nên trả lời:

1. Vì sao người dùng tiếp tục chịu ảnh hưởng dù gateway/API báo khỏe?
2. Có sự chênh lệch nào giữa **T_mitigate**, **T_technical_restored**, **T_business_recovered** và **T_close**?
3. Các recovery gates có được định nghĩa trước và phù hợp với trải nghiệm thật không?
4. Có cohort, pending hoặc unknown nào bị bỏ sót không? Vì sao?
5. Telemetry/SLI có lấy đúng numerator, denominator, latency từ đầu-cuối và đủ cửa sổ không?
6. Cơ chế giảm thiểu nào thực sự hiệu quả, điều gì chưa được chứng minh?
7. Runbook, cảnh báo, quyền truy cập và diễn tập nào cần cải tiến?

### 14.1. Mẫu ghi hồi cứu phục hồi

```text
Incident / severity / user journey:
T0, T_detect, T_mitigate, T_technical_restored:
T_business_recovered, T_close:
Affected cohorts, baseline, accepted SLO/SLI:
Recovery gates và người phê duyệt:
Tử số, mẫu số, cửa sổ trưởng thành, nguồn đo:
Các can thiệp và thời điểm có hiệu lực:
Dữ liệu pending, in-flight, retry, DLQ, unknown:
Kiểm tra idempotency, correctness và giao dịch tồn:
Các recovery gates không đạt / dữ liệu thiếu:
Tác động còn tồn, owner, deadline và re-escalation:
Sai lệch giữa cảm nhận dashboard và trạng thái người dùng:
Action items cho SLI, runbook, alerts, test và game day:
```

Đây là mẫu văn bản sử dụng trong công cụ incident, không phải mẫu file bắt buộc. Mục tiêu là **mô tả hệ thống và quyết định trong bối cảnh**, không quy lỗi cho một cá nhân “đã đóng incident quá sớm”. Hỏi tại sao quy trình và công cụ cho phép đội kết luận chỉ từ 5xx, vì sao thiếu gate pending/unknown và cách thiết kế phòng vệ tốt hơn.

### 14.2. Từ sự cố sang hành động có thể kiểm định

| Phát hiện | Hành động cải tiến | Cách kiểm định |
| --- | --- | --- |
| API 202 xanh nhưng order pending | Business completion SLI và alert đúng hạn theo cohort | Diễn tập worker dừng sau publish, alert vẫn phát |
| Đóng incident khi backlog chưa drain | Runbook hai luồng new operations và legacy pending | Game day xử lý hàng đợi tồn và đối soát kết quả cuối |
| Recovery threshold không rõ | Hợp đồng gate theo từng hành trình, được duyệt trước sự cố | Kiểm tra runbook review với SLO/error budget và owner |
| Sampling thiếu data ở cohort lỗi | Coverage/heartbeat/ingest lag + nguồn đối chứng nghiệp vụ | Diễn tập mất collector, kiểm tra vẫn đánh giá impact |
| Payment unknown sau timeout | Idempotency/ledger reconciliation và owner follow-up | Test timeout sau commit, bảo đảm không charge trùng |
| Canaries khỏe nhưng group cũ vẫn lỗi | Recovery gate cho segments trọng yếu và deployment guardrails | Canary test với một nhóm lỗi bị che trong tổng |
| Giảm thiểu cải thiện p95 nhưng tăng 503 | Theo dõi success, fail-fast, rejected load và user outcome | Fault injection gây overload có kiểm soát |
| Chưa có thời gian ổn định | Cửa sổ đã trưởng thành và điều kiện tái mở rõ | Game day spike hồi phục tạm rồi tái phát |

### 14.3. Diễn tập tiêu chí phục hồi

Một game day an toàn có thể tạo một workflow giả lập:

1. API tiếp nhận thành công, worker cố ý chậm, broker backlog tăng.
2. Đội chỉ nhìn metrics HTTP ban đầu, sau đó nhận báo cáo user-facing SLI.
3. Incident Commander viết recovery gates theo logical operations, thời hạn và backlog.
4. Một thay đổi giúp worker xử lý nhanh hơn; yêu cầu đội phân biệt **recovering** và **recovered**.
5. Cung cấp cohort đầu đã đạt SLI nhưng cohort thứ hai còn lỗi để kiểm tra “ổn định đủ cửa sổ”.
6. Tạo vài unknown results và một message DLQ để luyện đối soát, không replay tùy tiện.
7. Xác nhận phục hồi chỉ khi gates đạt theo chính sách, ghi residual work và thông báo phù hợp.
8. Đánh giá thời gian phát hiện, chất lượng số liệu và khả năng ra quyết định; cập nhật runbook.

Diễn tập nên thực hiện ở staging/sandbox hoặc phạm vi production **được phê duyệt rõ với guardrails**. Không tạo thanh toán thật, không làm mất dữ liệu khách hàng và không dùng sự cố production đang diễn ra làm nơi thử nghiệm rủi ro.

## 15. Checklist xác nhận phục hồi cho người trực

- [ ] Đã định nghĩa **hành trình người dùng** và điều kiện business success, không chỉ mã HTTP.
- [ ] Đã xác định đầy đủ region/route/payment method/client version/cohort bị ảnh hưởng.
- [ ] Đã nêu T0, T_detect, T_mitigate, T_effective, T_recovered và nguồn thời gian phù hợp.
- [ ] Recovery gates đã được thống nhất/phê duyệt, không thay đổi sau khi xem kết quả để “pass”.
- [ ] Tử số/mẫu số là **logical operations**, không đếm HTTP retries như người dùng mới.
- [ ] Các cohort và cửa sổ quan sát đã **đủ hạn cho outcome** và telemetry đã ingest đủ.
- [ ] Đã xem count, denominator, latency/tail, missingness và ngưỡng của từng nhóm quan trọng.
- [ ] Đã đánh giá trạng thái **unknown** bằng giới hạn logic và quy trình đối soát.
- [ ] Đã kiểm tra cả luồng **new operations** và **legacy pending/backlog**.
- [ ] Queue ready/in-flight/retry/DLQ và trạng thái cuối không còn nguy cơ bị che lấp.
- [ ] Các thao tác payment, order và data có guardrails idempotency, không phát sinh lỗi lặp.
- [ ] Có bằng chứng về capacity/headroom khi traffic trở lại mức đại diện.
- [ ] Telemetry coverage/freshness đủ tin cậy để đưa ra kết luận.
- [ ] Đã theo dõi đủ stability windows và kiểm tra không có regression ở các cohort khác.
- [ ] Mọi residual work có **owner, thời hạn, rủi ro và điều kiện tái mở** rõ ràng.
- [ ] IC đã ghi quyết định recovered, bằng chứng, người xác nhận và thông báo phù hợp.
- [ ] Đã bàn giao theo dõi sau phục hồi và các action items cho postmortem/runbook.

## 16. Bài tập tự kiểm tra và đáp án gợi ý

**Bài 1 – HTTP khỏe, nghiệp vụ chưa khỏe.** Checkout API có 99,9% HTTP 202, nhưng chỉ 82% đơn nhận xác nhận đúng hạn. Đã recovered chưa?

**Gợi ý:** Chưa nếu recovery gate gắn với checkout on-time completion cao hơn 82%. HTTP 202 chỉ biểu thị pha tiếp nhận; cần đo logical operations, trạng thái cuối và pending.

**Bài 2 – Cohort chưa trưởng thành.** SLI là hoàn tất trong 2 phút. Lúc 15:00, muốn đánh giá đầy đủ cohort 14:50–15:00 có được không?

**Gợi ý:** Chưa. Các operation bắt đầu gần 15:00 có hạn đến gần 15:02; cần chờ đủ event deadline và độ trễ ingest trước khi chốt tỷ lệ.

**Bài 3 – Khoảng SLI.** Có 2.000 checkout, 1.984 đã xác minh đúng hạn, 12 known late và 4 unknown. Tính giới hạn logic.

**Gợi ý:** Lower = 1.984/2.000 = **99,2%**; upper = 1.988/2.000 = **99,4%**. Đây là bounds, không phải confidence interval. Unknown vẫn cần xử lý riêng.

**Bài 4 – Một cửa sổ tốt.** Runbook yêu cầu hai cửa sổ 10 phút liên tiếp đạt ngưỡng; cửa sổ đầu thành công 99,2%, cửa sổ hai chưa đủ hạn. Có thể công bố recovered không?

**Gợi ý:** Chưa. Đang phục hồi, phải có đủ hai cửa sổ đã trưởng thành và các gates khác đạt. Nếu tình hình xấu đi, tiếp tục giảm thiểu.

**Bài 5 – Tỷ lệ tổng che nhóm lỗi.** 90% operations vùng B success 99,9%, 10% vùng A success 80%. Tổng xấp xỉ bao nhiêu, vì sao không đủ để xác nhận?

**Gợi ý:** `0,9 × 99,9% + 0,1 × 80% = 97,91%`. Dù tổng có thể gần ngưỡng của một tổ chức, vùng A vẫn suy giảm lớn; cần gate theo segment bị ảnh hưởng.

**Bài 6 – Queue ready = 0.** Sau rollback, `queue_ready` bằng 0 nhưng `in_flight=200` và `DLQ=60`. Đủ cơ sở kết luận mọi đơn đã xong không?

**Gợi ý:** Không. Ready chỉ là một phần trạng thái broker; phải kiểm tra in-flight, DLQ, retry, logical operation status và đối soát.

**Bài 7 – Chuyển sang fail-fast.** Circuit breaker làm p95 giảm từ 4 giây xuống 100 ms nhưng tỷ lệ 503 tăng từ 1% lên 15%. Đó là recovery không?

**Gợi ý:** Có thể là biện pháp giới hạn blast radius, nhưng không phải phục hồi đầy đủ. User SLI và số thao tác thành công có thể xấu đi; phải xem outcome và capacity/guardrails.

**Bài 8 – Mẫu số không đáng tin.** Collector mất một phần `checkout_started` trong incident. Có thể dùng `completed / started` của dashboard để kết luận recovery không?

**Gợi ý:** Chưa. Mẫu số thiếu, tỷ lệ bị thiên lệch. Dùng nguồn audit/ledger, đối chiếu ingress và định nghĩa logical operation; đánh dấu “chưa đủ bằng chứng” cho gate nếu không thể kiểm chứng.

**Bài 9 – Payment timeout sau commit.** Payment adapter timeout nhưng provider có thể đã charge. Nhân viên đề xuất gửi lại payment bằng key mới để “dọn backlog”. Quyết định đúng là gì?

**Gợi ý:** Không gửi thao tác có side effect mới khi chưa biết outcome. Đối soát trạng thái provider/ledger, giữ hợp đồng idempotency, cần runbook có owner và giới hạn nếu retry được phép.

**Bài 10 – Đủ tỷ lệ nhưng còn unknown.** Hai cohort liên tiếp đều đạt lower bound 99,2%/99,3%, nhưng có 6 payment outcomes không rõ. Được recovered không?

**Gợi ý:** Gate tỷ lệ có thể đạt, nhưng còn **gate an toàn**. Quyết định phụ thuộc chính sách: có nơi yêu cầu zero unknown, có nơi cho phép handoff sau khi đã xác minh không có nguy cơ charge trùng và mọi case có owner/quy trình. Phải ghi rõ, không mặc định pass.

**Bài 11 – Traffic bất thường.** Sau giảm tải 90%, error gần 0 và CPU còn 10%. Có đủ cơ sở chứng minh phục hồi dưới tải bình thường không?

**Gợi ý:** Không. Có thể chỉ vì offered load thấp. Xác nhận workload đại diện bằng biện pháp an toàn, xem headroom và không tạo load test rủi ro trên production đang suy giảm.

**Bài 12 – Chọn mốc recovered.** 14:18 thay đổi được áp dụng, 14:21 throughput tăng, 14:50 hết cửa sổ thứ hai nhưng chưa đủ thời hạn outcome, 14:55 IC ký xác nhận sau kiểm tra. Mốc recovered nên là khi nào trong ca minh họa?

**Gợi ý:** **14:55** theo quyết định và tiêu chí đã xác minh, không phải 14:18/14:21. Có thể ghi riêng mốc kỹ thuật phục hồi sớm hơn nếu chính sách yêu cầu.

---

**Ghi nhớ:** **Đặt tiêu chí phục hồi theo tác động và chỉ số người dùng** nghĩa là quyết định “đã phục hồi” từ **hành trình nghiệp vụ hoàn tất đúng hạn và an toàn**, chứ không từ một thao tác sửa lỗi, HTTP 2xx hay biểu đồ CPU. Recovery gates cần nêu **cohort, tử số/mẫu số, ngưỡng, cửa sổ đã trưởng thành, độ ổn định, backlog, tính toàn vẹn dữ liệu và độ tin cậy telemetry**. Incident Commander chịu trách nhiệm xác nhận bằng chứng và phối hợp truyền thông, trong khi các giao dịch tồn phải được xử lý hoặc bàn giao có kiểm soát. Sự khác biệt giữa giảm thiểu, phục hồi kỹ thuật, phục hồi người dùng và đóng incident là bài học quan trọng cho runbook, diễn tập và postmortem không đổ lỗi.

