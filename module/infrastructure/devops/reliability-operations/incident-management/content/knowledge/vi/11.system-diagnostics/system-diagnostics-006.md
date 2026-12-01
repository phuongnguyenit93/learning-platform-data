# Phân biệt triệu chứng, điều kiện kích hoạt và yếu tố góp phần

## Mục tiêu học tập

Sau khi hoàn thành bài học, người học có thể:

- Mô tả sự cố từ **tác động đối với hành trình người dùng** và phân loại thông tin thành triệu chứng, cơ chế gây lỗi, điều kiện hoặc sự kiện kích hoạt, yếu tố góp phần và hậu quả lan truyền.
- Xác định vai trò của một sự kiện trong **chuỗi nhân quả có bằng chứng**; không mặc định sự kiện xảy ra gần thời điểm phát hiện nhất là nguyên nhân gốc.
- Sử dụng metrics, logs, distributed traces, lịch sử thay đổi và trạng thái nghiệp vụ để kiểm tra những giả thuyết cạnh tranh.
- Phân biệt **nguyên nhân khởi phát**, **điều kiện tiềm ẩn**, **yếu tố khuếch đại tác động**, **lỗ hổng phát hiện** và **lỗ hổng phục hồi**, đồng thời thừa nhận khi dữ liệu chưa đủ kết luận.
- Áp dụng kết quả vào phân cấp mức độ ảnh hưởng, phối hợp Incident Command, giảm thiểu, xác nhận khôi phục, truyền thông và viết postmortem không đổ lỗi để cải tiến runbook và diễn tập.

## 1. Vì sao cần phân biệt các lớp thông tin khi chẩn đoán?

Một nhóm on-call nhận cảnh báo “queue depth tăng”, thấy bản phát hành gần nhất lúc 09:00 và nhanh chóng kết luận “deployment làm hàng đợi đầy”. Cả ba chi tiết đều có thể đúng, nhưng chúng mang ý nghĩa rất khác nhau: **hàng đợi đầy là điều quan sát được**, **bản phát hành là một sự kiện trên timeline**, và **mối liên hệ nhân quả giữa chúng vẫn cần chứng minh**.

Trong quản lý sự cố dịch vụ (DEVOPS_INCIDENT_MANAGEMENT), kết luận sai có thể dẫn đến việc rollback không cần thiết, điều chỉnh timeout khiến tải tăng, hoặc đóng incident khi biểu đồ kỹ thuật đã xanh nhưng người dùng vẫn chưa nhận được kết quả nghiệp vụ. Ngược lại, một mô hình nhân quả có căn cứ giúp đội ứng cứu chọn đúng cách giảm thiểu, truyền thông đúng mức độ chắc chắn và học từ sự cố mà không đổ lỗi cho cá nhân.

Cách hỏi phù hợp thường theo thứ tự:

1. **Người dùng không hoàn thành việc gì?** Bước nào của hành trình bị lỗi, chậm hay cho kết quả không đúng?
2. **Hệ thống biểu hiện gì?** Những chỉ số, log hoặc span nào bắt đầu khác trạng thái bình thường?
3. **Cơ chế nào nối biểu hiện với tác động?** Ví dụ worker không xử lý message → queue age tăng → xác nhận đơn trễ.
4. **Điều gì khiến cơ chế đó bắt đầu phát tác tại thời điểm này?** Có thêm tải, deploy, thay đổi cấu hình, giới hạn tài nguyên hoặc phụ thuộc hỏng?
5. **Điều gì khiến tác động nặng hơn hoặc kéo dài?** Retry, giới hạn concurrency, thiếu backpressure, cảnh báo muộn, runbook không đầy đủ?
6. **Có bằng chứng nào làm yếu cách giải thích hiện tại?** Một nhóm đối chứng, baseline hoặc trace cho kết quả ngược giả thuyết?

Chẩn đoán không nên trì hoãn giảm thiểu khi người dùng đang chịu tác động nghiêm trọng. Incident Commander có thể điều phối giảm thiểu an toàn song song với việc thu thập bằng chứng.

## 2. Bộ thuật ngữ vận hành

### 2.1. Triệu chứng: điều đã xảy ra hoặc được quan sát

**Triệu chứng (symptom)** là biểu hiện có thể quan sát của sự cố, ví dụ checkout timeout, tỷ lệ giao dịch hoàn thành giảm, consumer lag tăng, pod restart hoặc pool connection bão hòa. Nên ưu tiên **triệu chứng ở ranh giới người dùng** để xác định tác động; triệu chứng kỹ thuật giúp tìm vị trí bất thường.

Một triệu chứng ở tầng dưới cũng có thể là **mắt xích gây triệu chứng ở tầng trên**. Chẳng hạn, queue lag là triệu chứng của throughput consumer không đủ, đồng thời là nguyên nhân trực tiếp làm tăng độ trễ xác nhận đơn. Vì vậy, nhãn “triệu chứng” hay “nguyên nhân” phải kèm câu hỏi *đang giải thích hiện tượng nào*.

### 2.2. Điều kiện hoặc sự kiện kích hoạt: vì sao sự cố bắt đầu lúc này?

**Sự kiện kích hoạt (triggering event)** là biến cố làm một cơ chế lỗi biểu lộ trong bối cảnh cụ thể: chiến dịch khiến traffic tăng, chứng chỉ hết hạn, rollout đổi cấu hình pool, node lỗi hoặc một lần chuyển vùng. **Điều kiện kích hoạt (trigger condition)** là trạng thái/ngưỡng khiến nhánh lỗi được kích hoạt, chẳng hạn tốc độ sinh message vượt năng lực xử lý liên tục, hoặc kết nối đồng thời vượt giới hạn pool.

Sự kiện và điều kiện này liên quan nhưng không đồng nhất: “bắt đầu chiến dịch” là sự kiện; “enqueue rate vượt throughput bền vững” là điều kiện. Một sự kiện chỉ có thể được coi là trigger có căn cứ khi **thứ tự thời gian**, **cơ chế kỹ thuật** và **bằng chứng đo được** tương thích. Cùng thời điểm không đủ chứng minh quan hệ nhân quả.

### 2.3. Yếu tố góp phần: vì sao hệ thống dễ lỗi hoặc tác động lớn?

**Yếu tố góp phần (contributing factor)** là trạng thái, quyết định thiết kế, phụ thuộc hoặc điều kiện vận hành làm tăng khả năng xảy ra, mức độ nghiêm trọng hoặc thời gian duy trì sự cố. Ví dụ:

- Số worker cố định không theo kịp peak load dự kiến.
- Retry không có backoff/jitter hoặc retry budget, gây khuếch đại yêu cầu.
- Dùng chung một connection pool cho nhiều luồng quan trọng.
- Cảnh báo chỉ theo HTTP 5xx, thiếu SLI hoàn thành nghiệp vụ và tuổi message.
- Runbook chưa có bước đối soát giao dịch pending sau khi queue hoạt động lại.

Yếu tố góp phần có thể tồn tại nhiều tháng trước sự cố nhưng **chỉ lộ ra khi điều kiện kích hoạt xuất hiện**. Không phải yếu tố nào cũng “gây” lỗi theo cùng một cách: giới hạn worker ảnh hưởng đến năng lực xử lý; cảnh báo muộn ảnh hưởng đến **thời gian phát hiện** chứ không trực tiếp làm giảm throughput.

### 2.4. Cơ chế, hậu quả và lỗ hổng phòng vệ

| Loại thông tin | Câu hỏi giúp phân loại | Ví dụ minh họa |
| --- | --- | --- |
| **Tác động người dùng** | Người dùng không thể hoàn tất điều gì? | Đơn hàng đã tiếp nhận nhưng không được xác nhận đúng hạn |
| **Triệu chứng kỹ thuật** | Telemetry cho thấy điều gì? | Queue age và backlog tăng; tỷ lệ xử lý thành công giảm |
| **Cơ chế lỗi** | Tại sao triệu chứng dẫn tới tác động? | Consumer xử lý chậm hơn producer trong thời gian dài |
| **Sự kiện kích hoạt** | Điều gì vừa thay đổi, làm cơ chế biểu lộ? | Chiến dịch khuyến mại đưa lưu lượng vào tăng đột biến |
| **Điều kiện kích hoạt** | Ngưỡng hay điều kiện nào bị vượt qua? | Enqueue rate lớn hơn throughput thành công bền vững |
| **Yếu tố góp phần** | Điều gì khiến hệ thống dễ vượt ngưỡng hoặc tác động nặng? | Worker cố định, retry quá tích cực, downstream capacity thấp |
| **Lỗ hổng phát hiện** | Vì sao đội biết sự cố muộn? | Không có cảnh báo message age hoặc completion SLI |
| **Lỗ hổng giảm thiểu/phục hồi** | Vì sao khó giảm tác động hoặc khôi phục? | Thiếu admission control và quy trình xử lý backlog an toàn |

Các nhóm có thể giao nhau trong thực tế. Đừng cố gán mọi dữ kiện vào đúng một ô để tạo ấn tượng có một nguyên nhân duy nhất. Hãy ghi vai trò của dữ kiện trong **chuỗi giải thích cụ thể**.

## 3. Hình dung chuỗi nhân quả và những nhánh tác động khác nhau

Sơ đồ sau mô tả một sự cố đơn hàng giả định. Đây là **giả thuyết cơ chế** cần kiểm chứng bằng telemetry, không phải kết luận tự có từ kiến trúc.

```mermaid
flowchart TD
    T[Chiến dịch tăng lưu lượng] --> C{Enqueue rate vượt khả năng xử lý}
    P[Concurrency worker cố định] --> C
    C --> Q[Backlog và message age tăng]
    R[Retry thiếu backoff] --> Q
    Q --> S[Đơn hàng xác nhận trễ]
    A[Thiếu alert theo tuổi message] --> D[Phát hiện muộn]
    S --> I[Tác động đến người dùng]
    D --> L[Thời gian tác động kéo dài]
    I --> L
    M[Runbook chưa có đối soát backlog] --> E[Phục hồi nghiệp vụ kéo dài]
    Q --> E
```

Điều cần rút ra từ sơ đồ:

- **Trigger** giải thích *vì sao hôm nay lỗi xuất hiện*: traffic tăng qua ngưỡng xử lý.
- **Điều kiện có sẵn** giải thích *vì sao hệ thống không hấp thụ được*: concurrency thấp so với peak demand, không có khả năng điều tiết hoặc mở rộng phù hợp.
- **Yếu tố khuếch đại** giải thích *vì sao độ trễ tăng nhiều hơn dự tính*: retry tạo thêm attempts, tăng tải downstream.
- **Yếu tố phát hiện** giải thích *vì sao incident được nhận biết muộn*: alert không theo business SLI hoặc queue age.
- **Yếu tố phục hồi** giải thích *vì sao xử lý xong lỗi kỹ thuật vẫn chưa thể đóng incident*: backlog, đơn pending và đối soát.

Trong một incident, trigger không nhất thiết là **nguyên nhân gốc duy nhất**. Phần học được thường là sự tương tác của nhiều điều kiện và sự thiếu hụt của các cơ chế bảo vệ.

### 3.1. Sự kiện gần T0 chưa chắc là trigger

Giả sử 10:00 có deploy frontend, 10:05 chiến dịch khuyến mại bắt đầu, 10:07 queue lag tăng. Không thể chỉ từ timeline khẳng định deploy hoặc chiến dịch là trigger. Phải hỏi:

1. Enqueue rate có tăng bắt đầu từ 10:05 không?
2. Những request lỗi có đi qua thay đổi frontend hay không?
3. Worker throughput, saturation và retry attempts thay đổi ra sao?
4. Region hoặc cohort không chịu deploy nhưng cùng chịu traffic có xảy ra tình trạng tương tự không?
5. Sự cố có thể đã âm ỉ từ trước nhưng alert phát muộn không?

Một deploy không tác động tới luồng lỗi có thể hoàn toàn không liên quan. Ngược lại, một giới hạn concurrency đã tồn tại từ nhiều tháng trước có thể góp phần quyết định dù không có thay đổi cấu hình hôm đó.

### 3.2. “Nguyên nhân gần” và “điều kiện sâu” đều quan trọng

Một timeout có thể có nhiều tầng:

```text
Người dùng không nhận xác nhận đơn (tác động)
  ← Đơn quá thời hạn chờ trong trạng thái pending (triệu chứng nghiệp vụ)
  ← Message age tăng (triệu chứng kỹ thuật / mắt xích trung gian)
  ← Queue nhận nhiều message hơn số xử lý thành công (cơ chế)
  ← Traffic khuyến mại tăng đột biến (trigger ở thời điểm này)
  + Worker concurrency cố định (điều kiện góp phần)
  + Retry không giới hạn phù hợp (yếu tố khuếch đại)
  + Thiếu alert theo message age (yếu tố kéo dài phát hiện)
```

Câu hỏi “tại sao?” cần tiếp tục đến mức **hành động phòng ngừa có ý nghĩa**: capacity planning, backpressure, điều chỉnh retry, telemetry, runbook. Đừng dừng ở “người vận hành không tăng worker” mà bỏ qua vì sao không có cảnh báo năng lực, thử nghiệm tải hoặc cơ chế mở rộng.

## 4. Từ dữ liệu thô đến phát biểu có thể kiểm chứng

### 4.1. Tách quan sát khỏi diễn giải

| Phát biểu | Loại | Cách diễn đạt tốt hơn |
| --- | --- | --- |
| “Khách hàng phản ánh chưa thấy đơn được xác nhận.” | Quan sát ban đầu | Ghi nguồn, thời điểm, số phản ánh, bước hành trình |
| “Queue depth = 3.200 lúc 10:16.” | Quan sát metric | Ghi broker/topic, đơn vị, timestamp, sampling/lag |
| “Do marketing tăng traffic.” | Giả thuyết về trigger | Dự đoán inbound/enqueue tăng trước queue age và có liên hệ với chiến dịch |
| “Worker cố định làm quá tải.” | Giả thuyết yếu tố góp phần | Dự đoán số consumer/concurrency không đổi, throughput bền vững thấp hơn arrival rate |
| “Retry gây backlog.” | Giả thuyết khuếch đại | Dự đoán attempts/logical operation tăng, retry/requeue gây thêm tải và độ trễ |
| “Rollback xong là do deploy.” | Kết luận vượt bằng chứng | Ghi hiệu quả trước/sau, kiểm tra biến đồng thời và xác nhận cơ chế |

Một giả thuyết tốt phải nêu **dự đoán**, **bằng chứng làm yếu** và **cách kiểm tra an toàn**. Tránh viết lại cùng một nhận định bằng từ ngữ mạnh hơn mà không bổ sung bằng chứng.

### 4.2. Bảng điều tra theo mắt xích

| Mắt xích cần xác minh | Bằng chứng ủng hộ | Dấu hiệu làm yếu hoặc đòi hỏi cách giải thích khác |
| --- | --- | --- |
| Lưu lượng tăng tạo trigger | Inbound requests và enqueue/new-order rate tăng đồng thời theo campaign | Inbound không đổi; backlog tăng trước campaign |
| Năng lực worker không theo kịp | Active consumer và successful processing throughput thấp hơn enqueue kéo dài | Consumer throughput vẫn vượt enqueue nhưng queue age tăng do lỗi đo |
| Retry khuếch đại tải | Attempts trên logical operation, requeue và downstream calls tăng | Attempts ổn định; thay đổi chủ yếu do số order mới |
| Alert thiếu coverage | Completion SLI giảm trước khi alert, dashboard không theo queue age | Alert phát kịp nhưng phản hồi chậm vì nguyên nhân khác |
| Đơn chưa khôi phục do backlog | Tỷ lệ hoàn tất end-to-end thấp, pending quá hạn còn nhiều | Tất cả trạng thái cuối đã hợp lệ nhưng dashboard bị trễ |

Không thấy dữ liệu cũng chưa phải phản chứng nếu tracing mất propagation, log sampling khác nhau, metric bị trễ hoặc một số request thất bại trước khi được ghi nhận.

### 4.3. Mẫu sổ bằng chứng ngắn trong incident

```yaml
# Ví dụ dùng trong sổ incident, không phải cấu hình production
id: H-03
question: "Retry có khuếch đại backlog đơn hàng không?"
claim_type: "Yếu tố góp phần / khuếch đại"
mechanism: "Retry nhiều lần cho cùng order làm tăng downstream attempts"
expected:
  - "Attempts mỗi logical order tăng sau T0"
  - "Requeue rate và queue age tăng trên cùng cohort"
would_weaken:
  - "Attempts/logical order không đổi với telemetry đầy đủ"
  - "Retry policy không áp dụng trên luồng bị ảnh hưởng"
safe_check: "Đối chiếu metrics/traces đã có theo cùng route và version"
confidence: "Đang kiểm tra"
owner: "Investigator"
evidence: "Dashboard, trace IDs, config diff trong timeline"
```

Một bảng này nên được cập nhật qua mỗi lần kiểm định. Nếu giả thuyết bị làm yếu, ghi lại vì sao để tránh người khác lặp vô ích. Đừng đặt mức “đã xác minh” khi chỉ có trùng thời điểm.

## 5. Quy trình chẩn đoán trong một incident đang diễn ra

### Bước 1. Xác định tác động và thời điểm bắt đầu

Mô tả hành trình người dùng (ví dụ tạo đơn → xác nhận → nhận kết quả), định nghĩa **thành công nghiệp vụ**, đo tỷ lệ hoàn tất, lỗi, p95 thời gian hoàn thành, số giao dịch quá hạn, khu vực và phiên bản liên quan. Phân biệt:

- **T0:** mốc triệu chứng nghiệp vụ bắt đầu lệch trạng thái bình thường, có thể là khoảng ước tính.
- **T_detect:** mốc alert hoặc người trực biết đến sự cố.
- **T_change:** mốc thay đổi hệ thống/sự kiện môi trường, không mặc định là trigger.
- **T_mitigate và T_recover:** mốc biện pháp có hiệu lực và mốc hoàn tất tiêu chí khôi phục.

Mỗi mốc cần nguồn và timezone nhất quán. Event time và ingest time có thể khác; alert theo cửa sổ 5 phút cũng có thể đến sau T0. Đây là lý do không dùng giờ alert để suy giờ khởi phát một cách máy móc.

### Bước 2. Tìm cơ chế gần nhất với triệu chứng người dùng

Từ user journey đi ngược tới thành phần phụ thuộc: request vào API → DB/broker → consumer → downstream. Kiểm tra span, consumer throughput, queue age, error, saturation và các trạng thái trung gian. Hỏi: **đơn hàng pending vì chưa được xử lý, xử lý thất bại, hay đã xử lý nhưng cập nhật trạng thái/thông báo bị lỗi?**

Một queue depth cao không tự nó giải thích việc gửi xác nhận chậm nếu queue đó không nằm trên đường xử lý của hành trình bị ảnh hưởng.

### Bước 3. Xác định điều kiện nào đã bị vượt ngưỡng

Nếu producer tạo 520 message/phút nhưng consumer chỉ xử lý thành công 210 message/phút, backlog có thể tăng khoảng 310 message/phút, **nếu** đây là cùng đơn vị logic và không có luồng khác như requeue/DLQ làm méo đếm. Kiểm tra cả consumer count, processing duration, downstream dependency, retry và capacity.

Không coi “CPU thấp” là bằng chứng worker đủ năng lực: worker có thể chờ I/O, lock, connection pool hoặc bị giới hạn concurrency. Cũng không mặc định số pod lớn hơn sẽ cải thiện nếu downstream đang bão hòa.

### Bước 4. Kiểm tra trigger và yếu tố góp phần tách biệt

Xác định sự kiện có thể làm điều kiện bất thường xuất hiện: tăng traffic, deploy, expiry, failover, config, provider outage. Đối chiếu timeline cùng metrics và nhóm đối chứng khi có thể. Sau đó xét những yếu tố đã tồn tại: capacity limit, retry policy, queue partitioning, idempotency, alert coverage, runbook.

Đặt hai câu hỏi riêng: **Điều gì khởi phát lần này?** và **Điều gì khiến hệ thống không hấp thụ/giảm thiểu/khôi phục tốt hơn?** Có thể chưa biết câu trả lời thứ nhất nhưng vẫn khắc phục được yếu tố thứ hai.

### Bước 5. Chọn giảm thiểu an toàn, ghi quyết định và đo kết quả

Đối với sự cố ảnh hưởng lớn, Incident Commander phân công người thay đổi production và người theo dõi chỉ số. Cân nhắc giới hạn nhận tải mới, phối hợp tạm giảm nguồn traffic, tăng worker nếu downstream chịu được, điều chỉnh retry có cơ sở, hoặc rollback nếu có bằng chứng thay đổi liên quan. Mọi biện pháp cần quyền hạn, guardrails, điều kiện dừng và kế hoạch hoàn tác.

Không replay toàn bộ message hoặc tạo hàng loạt giao dịch mới chỉ để chứng minh giả thuyết. Thao tác này có thể tạo xử lý trùng, thu tiền lặp hoặc đẩy downstream sập nặng hơn.

### Bước 6. Xác nhận khôi phục và phân tích sâu sau đó

Sau giảm thiểu, đo **kết quả người dùng**, queue age, completion rate, backlog, retry và các giao dịch có trạng thái chưa xác định. Khi sự cố đã được khống chế, điều tra thêm trong môi trường phù hợp để tách nguyên nhân khởi phát khỏi yếu tố khuếch đại và lỗ hổng phòng vệ; cập nhật postmortem/runbook.

```mermaid
flowchart TD
    A[Người dùng không hoàn thành hành trình] --> B[Đo tác động và T0]
    B --> C[Chẩn đoán cơ chế gần triệu chứng]
    C --> D[Liệt kê trigger có thể xảy ra]
    D --> E[Kiểm tra các điều kiện góp phần và phòng vệ]
    E --> F{Bằng chứng đủ để giảm thiểu an toàn?}
    F -- Có --> G[IC điều phối biện pháp và guardrails]
    F -- Chưa rõ --> H[Quan sát an toàn và giảm thiểu theo tác động]
    H --> G
    G --> I[Đo business SLI, backlog, trạng thái cuối]
    I --> J{Đã phục hồi theo tiêu chí nghiệp vụ?}
    J -- Chưa --> C
    J -- Rồi --> K[Postmortem không đổ lỗi, cải tiến runbook]
```

## 6. Ca thực hành giả định: chiến dịch làm lộ giới hạn xử lý đơn hàng

> **Mọi mốc thời gian, con số và hệ thống ở phần này đều giả định** nhằm minh họa cách phân biệt trigger, yếu tố góp phần và triệu chứng.

### 6.1. Hành trình, kiến trúc và tín hiệu ban đầu

Một hệ thống thương mại điện tử tiếp nhận đơn qua `POST /orders` rồi xử lý bất đồng bộ:

```mermaid
flowchart LR
    U[Người dùng tạo đơn] --> A[orders-api]
    A --> D[(order-db)]
    A --> Q[[order-events broker]]
    Q --> W[order-worker]
    W --> P[payment-status service]
    W --> D
    W --> N[Thông báo trạng thái]
    N --> U
```

API trả `202 Accepted` sau khi nhận yêu cầu và phát sự kiện; **thành công cuối** là đơn đạt trạng thái hợp lệ và khách hàng nhận xác nhận trong thời hạn nghiệp vụ. Vì vậy, HTTP 202 ổn định **không chứng minh** giao dịch đã hoàn thành.

Lúc **10:13**, bộ phận hỗ trợ báo nhiều khách chưa thấy xác nhận dù API tạo đơn vẫn trả 202. Dashboard cho thấy tuổi message tăng. Lúc **10:05**, một chiến dịch khuyến mại bắt đầu. Vài phút trước đó có một bản deploy giao diện web, làm cả đội nghi ngờ deploy là nguyên nhân.

### 6.2. Timeline và ba cửa sổ đo

| Thời điểm giả định | Quan sát hoặc hành động | Ý nghĩa ban đầu |
| --- | --- | --- |
| 09:55–10:00 | Khoảng vận hành bình thường; đơn hoàn tất gần mục tiêu | Baseline |
| 10:02 | Frontend deploy hoàn tất | Sự kiện gần T0, chưa rõ liên quan |
| 10:05 | Chiến dịch khuyến mại bắt đầu; new-order rate tăng | Ứng viên trigger |
| 10:06 | Completion SLI giảm, queue age bắt đầu tăng | T0 ước lượng |
| 10:13 | Hỗ trợ báo nhiều đơn pending | Mốc phát hiện phản hồi khách hàng |
| 10:15 | Incident Commander mở điều phối; kiểm tra consumer và retry | Điều tra và giảm thiểu |
| 10:20 | Phối hợp giảm nguồn traffic và điều chỉnh xử lý theo runbook | Bắt đầu giảm thiểu |
| 10:32 | Queue age giảm nhưng backlog vẫn còn | Đang phục hồi, chưa đóng |
| 10:50 | Kết quả nghiệp vụ ổn định, giao dịch tồn đã được xử lý/đối soát | Mốc khôi phục giả định |

Dữ liệu cùng nguồn đo và cùng định nghĩa thao tác logic:

| Chỉ số | 09:55–10:00 (baseline) | 10:06–10:16 (incident) | 10:22–10:32 (sau giảm thiểu) |
| --- | ---: | ---: | ---: |
| Đơn mới được enqueue / phút | 180 | 520 | 160 |
| Đơn xử lý thành công / phút | 182 | 210 | 340 |
| Backlog cuối cửa sổ (xấp xỉ) | 100 | 3.200 | 2.300 |
| p95 thời gian xác nhận đơn | 20 giây | 7 phút | 2,5 phút |
| Tỷ lệ hoàn tất trong thời hạn nghiệp vụ | 99,1% | 72,0% | 88,0% |
| HTTP 202 của orders-api | Gần 100% | Gần 100% | Gần 100% |

**Lưu ý về số liệu:** Backlog trong bảng là số quan sát được ở **cuối mỗi cửa sổ**, còn rate là trung bình trong cửa sổ. Chênh lệch `520 - 210 = 310 đơn/phút` giải thích mức backlog tăng khoảng 3.100 đơn trong 10 phút nếu các rate thực sự biểu diễn cùng tập đơn logic và các luồng retry/requeue được tính phù hợp. Ở cửa sổ sau giảm thiểu, 340 thành công/phút lớn hơn 160 đơn mới/phút nên backlog có cơ sở giảm, nhưng **không được** suy ra số tồn cuối chính xác khi chưa biết backlog đầu cửa sổ và các luồng khác.

### 6.3. Phân loại các dữ kiện của ca này

| Dữ kiện | Vai trò | Vì sao |
| --- | --- | --- |
| Người dùng không nhận xác nhận đúng hạn | **Tác động/triệu chứng người dùng** | Đo được trực tiếp từ hành trình |
| Completion SLI giảm, queue age tăng | **Triệu chứng nghiệp vụ và kỹ thuật** | Cho biết hậu quả biểu hiện ở những tầng nào |
| Enqueue cao hơn successful throughput trong thời gian dài | **Cơ chế tích backlog** | Nối traffic với trạng thái chờ |
| Chiến dịch tạo thêm 340 đơn mới/phút so với baseline | **Ứng viên sự kiện kích hoạt** | Có đúng thứ tự thời gian và cơ chế tăng tải; cần thêm kiểm chứng |
| Enqueue rate vượt năng lực tiêu thụ bền vững | **Điều kiện kích hoạt** | Là ngưỡng khiến backlog tăng |
| Worker concurrency cố định trong lúc traffic tăng | **Yếu tố góp phần về capacity** | Làm giới hạn xử lý dễ bị vượt |
| Retry quá dày ở downstream khi timeout | **Yếu tố khuếch đại** | Thêm attempts, giảm throughput xử lý hữu ích |
| Không cảnh báo tuổi message hoặc completion SLI | **Lỗ hổng phát hiện** | Ảnh hưởng thời điểm đội biết sự cố, không trực tiếp làm producer tăng tải |
| Runbook thiếu bước đối soát đơn pending | **Lỗ hổng phục hồi** | Có thể kéo dài khoảng xác nhận trạng thái cuối |

Triệu chứng và trigger không phải lúc nào cũng phân loại một lần là xong. Ví dụ “consumer throughput giảm” là triệu chứng cần điều tra thêm: giảm vì downstream chậm hay vì worker crash? Nếu vì downstream chậm, phải tiếp tục tìm trigger và yếu tố góp phần ở downstream.

### 6.4. Kiểm định những giả thuyết cạnh tranh

**H1 — Frontend deploy gây lỗi:** Nếu đúng, nhóm chỉ nhận bản mới cần có khác biệt trong payload, rate tạo đơn logic hoặc khả năng enqueue; trace theo phiên bản sẽ chỉ ra đường thay đổi. Trong ca giả định, cả nhóm client cũ và mới đều gửi được đơn; HTTP 202 và schema request không đổi. H1 yếu đi nhưng chưa thể kết luận vô can tuyệt đối khi chưa kiểm tra mọi nhánh.

**H2 — Chiến dịch làm vượt capacity:** Nếu đúng, incoming order rate phải tăng trước queue age và backlog, số worker/concurrency giữ nguyên, successful throughput không tăng tương ứng. Metrics xác nhận các dấu hiệu này. H2 được ủng hộ như trigger của sự cố lần này, với điều kiện số liệu theo đúng logical order và không có thay đổi khác cùng ảnh hưởng.

**H3 — Retry làm incident nặng hơn:** Nếu đúng, attempts/order và downstream load sẽ tăng khi timeout bắt đầu, nhưng số đơn mới có thể không tăng tương ứng. Traces và metrics theo `logical_order_id` cho thấy attempts trung bình tăng từ 1,0 lên khoảng 2,4 trong nhóm timeout, kết hợp queue age tăng. H3 được ủng hộ như yếu tố khuếch đại. Retry không giải thích một mình nguồn 340 đơn mới/phút.

**H4 — Alert muộn làm kéo dài tác động:** SLI đã giảm lúc 10:06 nhưng cảnh báo riêng business completion và queue age chưa được cấu hình; đội chỉ nhận phản ánh hỗ trợ lúc 10:13. Điều này ủng hộ việc thiếu alert như một yếu tố làm chậm phát hiện, **không phải nguyên nhân làm message xử lý chậm**.

### 6.5. Chọn giảm thiểu và xác nhận khôi phục

Khi incident đã ảnh hưởng đáng kể, IC thống nhất phối hợp giảm nguồn traffic từ chiến dịch và kiểm tra khả năng mở rộng worker **trong giới hạn công suất downstream**, theo runbook. Đội tránh tăng retry hoặc replay toàn bộ message vì có nguy cơ xử lý trùng và làm downstream quá tải. Mọi thay đổi phải có owner, theo dõi guardrails và phương án hoàn tác.

Đến khoảng 10:32, successful throughput lớn hơn new-order rate nên queue có xu hướng tiêu bớt backlog; tỷ lệ hoàn thành đúng hạn tăng nhưng **chưa bằng baseline**. Tại thời điểm này thông điệp đúng là **đang phục hồi**, chưa phải đã khôi phục hoàn toàn.

Đội tiếp tục đối soát đơn pending, tình trạng xử lý payment, idempotency, queue/DLQ và thông báo. Giả định đến 10:50, completion SLI đã trở lại ngưỡng theo chính sách, backlog/tuổi message không còn vượt giới hạn và các giao dịch tồn đã được xử lý hoặc chuyển sang quy trình đối soát có chủ sở hữu. Lúc đó mới đủ cơ sở xác nhận khôi phục theo định nghĩa của incident.

### 6.6. Điều chưa được kết luận từ ca này

Không nên suy rằng “chiến dịch marketing là lỗi của người tổ chức”. Về mặt kỹ thuật, tăng traffic là một sự kiện hợp lệ trong hoạt động kinh doanh; hệ thống có trách nhiệm có dự báo capacity, cơ chế backpressure, guardrails và hỗ trợ ứng cứu. Đội vẫn cần điều tra vì sao concurrency không mở rộng, retry budget không giới hạn đủ tốt và alert nghiệp vụ không phát hiện sớm.

Hơn nữa, giảm tải và tăng worker đồng thời có thể cùng cải thiện số liệu; hiệu quả phục hồi **không xác định độc lập** phần tác dụng của từng thay đổi nếu thiếu đối chứng. Postmortem cần ghi rõ giới hạn này.

## 7. Một số truy vấn Prometheus minh họa

Các truy vấn dưới đây giả định có metric theo **logical orders** với các tên minh họa, áp dụng cùng topic và cửa sổ. Hệ thống thật có thể dùng tên/nhãn khác; cần kiểm tra kiểu counter, gauge, đơn vị, trạng thái retry/requeue và đặc tính broker trước khi sử dụng.

### 7.1. Tốc độ enqueue và hoàn thành hữu ích

```promql
# Đơn logic mới được đưa vào broker mỗi phút
60 * sum(
  rate(order_events_enqueued_total{queue="order-events", kind="new_order"}[5m])
)
```

```promql
# Đơn logic hoàn thành xử lý thành công mỗi phút
60 * sum(
  rate(order_events_completed_total{queue="order-events", result="success"}[5m])
)
```

Nếu counter enqueued bao gồm cả retry/requeue, không thể dùng nó trực tiếp làm **đơn mới**. Nếu counter completed được phát nhiều lần cho cùng order do at-least-once processing, nó cũng không đồng nghĩa số order **hoàn tất duy nhất**. Khi cần đối soát chính xác phải dùng trạng thái nghiệp vụ và định danh giao dịch có idempotency.

### 7.2. Backlog và tuổi message

```promql
# Số message sẵn sàng chờ tiêu thụ (gauge, giả định)
sum(queue_messages_ready{queue="order-events"})
```

```promql
# Tuổi message cũ nhất đang chờ, giả định tính bằng giây
max(queue_oldest_message_age_seconds{queue="order-events"})
```

Message đang **in-flight**, đang retry hoặc nằm trong DLQ có thể không nằm trong `ready`. Queue age ở broker chưa chắc đo đầy đủ độ trễ từ lúc người dùng bấm đặt hàng; bổ sung business SLI theo thời gian bắt đầu và trạng thái cuối.

### 7.3. Retry attempts trên mỗi thao tác logic

```promql
# Xấp xỉ tỷ lệ attempts trên số đơn logic được bắt đầu
sum(rate(order_payment_attempts_total{service="order-worker"}[5m]))
/
clamp_min(
  sum(rate(order_events_enqueued_total{
    queue="order-events", kind="new_order"
  }[5m])),
  1e-6
)
```

Tỷ số này chỉ có ý nghĩa như một **chỉ báo xấp xỉ** nếu các counter được đo trong cửa sổ phù hợp và mọi order đi qua cùng loại operation. Khi backlog lớn, attempts của order bắt đầu ở cửa sổ trước có thể diễn ra trong cửa sổ hiện tại, khiến tỷ số cao không phản ánh đúng attempts/order. Phân tích theo `logical_order_id` và cohort thời gian bắt đầu sẽ chính xác hơn khi tìm cơ chế retry.

### 7.4. SLI nghiệp vụ vẫn là nguồn xác nhận quan trọng

Theo dõi số đơn được tạo, hoàn thành trong thời hạn, timeout, pending quá hạn và trạng thái không xác định. Không dùng số HTTP 202 làm đại diện hoàn thành nghiệp vụ. Đối chiếu metrics với log có correlation ID và distributed traces khi cần tìm bước gây chờ.

## 8. Truyền thông và phân vai trong Incident Command

Một khung thông tin hữu ích gồm **tác động đã xác minh**, **cơ chế đang điều tra**, **hành động giảm thiểu** và **điều còn chưa chắc chắn**. Với ca giả định, một bản cập nhật lúc 10:16 có thể là:

> **10:16 — Đang giảm thiểu:** Một phần đơn hàng được tiếp nhận nhưng xác nhận chậm từ khoảng 10:06. Tốc độ tiếp nhận đơn đã tăng vượt khả năng xử lý thành công hiện tại của worker, dẫn tới tồn đọng hàng đợi. Đội đang kiểm tra ảnh hưởng của lưu lượng chiến dịch, giới hạn concurrency và cơ chế retry. Chưa kết luận một nguyên nhân duy nhất. Incident Commander đang điều phối giảm tải và bảo vệ các giao dịch đang chờ.

Một cập nhật lúc 10:33, khi backlog bắt đầu giảm nhưng chưa hết:

> **10:33 — Đang phục hồi:** Tốc độ xử lý thành công hiện đã vượt tốc độ tiếp nhận đơn mới; queue age và backlog đang giảm. Tuy nhiên, còn đơn chưa có trạng thái cuối nên chưa xác nhận khôi phục hoàn toàn. Đội tiếp tục đối soát giao dịch và giám sát tỷ lệ hoàn thành đúng hạn.

Vai trò trong cuộc ứng cứu:

| Vai trò | Trách nhiệm cụ thể |
| --- | --- |
| **Incident Commander** | Dựa trên tác động để phân cấp severity, điều phối người và quyết định giảm thiểu, tránh thay đổi xung đột |
| **Investigator / SME** | Tách symptom, trigger, cơ chế và yếu tố góp phần; nêu dự đoán, phản chứng, mức chắc chắn |
| **Operations / Remediation lead** | Kiểm soát thao tác production, capacity và guardrails; theo dõi kết quả, rollback khi cần |
| **Communications lead** | Cập nhật cho người dùng/stakeholder bằng dữ liệu được xác minh; tránh quy kết sớm |
| **Scribe** | Lưu timeline, phiên bản, metrics trước/sau, quyết định, tác dụng phụ và khoảng trống quan sát |

Các vai trò có thể do ít người kiêm nhiệm, nhưng người ra quyết định và người thay đổi production phải được xác định rõ. Không để nhiều người đồng thời thử các thay đổi ảnh hưởng production mà không có một timeline chung.

## 9. Viết postmortem không đổ lỗi từ mô hình đa yếu tố

Sau khi người dùng được bảo vệ, postmortem nên tái hiện **chuỗi sự kiện có căn cứ**, phân loại các yếu tố liên quan theo vai trò thực tế và giải thích vì sao hệ thống không phòng ngừa hoặc phát hiện sớm hơn. Một mẫu ngắn:

```text
Tác động người dùng và định nghĩa business success:
T0, T_detect, T_mitigate, T_recover và nguồn bằng chứng:
Triệu chứng ở user journey / API / dependency:
Cơ chế dẫn tới sai lệch nghiệp vụ:
Sự kiện kích hoạt và điều kiện kích hoạt (mức tin cậy):
Yếu tố góp phần về capacity, retry, dependency, thiết kế:
Yếu tố phát hiện và giảm thiểu/khôi phục:
Các giả thuyết đã kiểm tra và bằng chứng làm yếu:
Biện pháp giảm thiểu, hiệu quả và rủi ro còn tồn:
Giao dịch pending, đối soát, dữ liệu chưa xác định:
Giới hạn telemetry, giả định và điều chưa kết luận:
Action items, owner, tiêu chí kiểm chứng hiệu quả:
```

Tránh các câu như “người phụ trách chiến dịch gây sự cố”, “kỹ sư quên tăng pod”. Thay bằng câu hỏi có thể cải tiến hệ thống: dự báo tải có được chia sẻ giữa các nhóm không, có kiểm soát tốc độ tiếp nhận không, có retry budget và cảnh báo theo completion SLI không, runbook có hướng dẫn drain backlog an toàn không? Postmortem không đổ lỗi vẫn đòi hỏi ghi chính xác quyết định và tác động; mục đích là **tìm điều kiện hệ thống cần thay đổi**.

### 9.1. Biến từng nhóm yếu tố thành cải tiến có thể kiểm chứng

| Yếu tố được xác minh | Ví dụ cải tiến | Cách kiểm tra hiệu quả |
| --- | --- | --- |
| Traffic tăng vượt throughput bền vững | Capacity planning theo peak, load test, admission control/backpressure | Diễn tập lưu lượng tăng với giới hạn an toàn và đo completion SLI |
| Worker concurrency thấp | Autoscaling/parallelism phù hợp, giới hạn theo năng lực downstream | Thử nghiệm khi downstream đạt ngưỡng để đảm bảo không tạo overload dây chuyền |
| Retry khuếch đại | Exponential backoff có jitter, retry budget, giới hạn attempts, idempotency | Diễn tập lỗi downstream và đếm attempts mỗi logical operation |
| Thiếu alert người dùng/queue age | Cảnh báo completion SLI, oldest message age, DLQ và backlog rate | Diễn tập tín hiệu suy giảm và đo thời gian phát hiện |
| Khó xử lý backlog, pending | Runbook drain/replay có giới hạn, đối soát và kiểm tra trạng thái cuối | Game day thử trên dữ liệu kiểm thử, xác minh không tạo trùng |
| Timeline và telemetry không đủ | Correlation ID, tracing qua broker, đồng bộ timestamp | Diễn tập truy vết một đơn từ enqueue tới trạng thái cuối |

Mọi biện pháp nên được kiểm định ở môi trường thích hợp trước khi áp dụng; đặc biệt replay message, traffic shifting và điều chỉnh timeout/retry có thể gây side effect hoặc quá tải nếu thiếu guardrails.

## 10. Bẫy lập luận cần tránh

| Bẫy | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Thấy alert rồi gọi đó là thời điểm sự cố bắt đầu | Đánh giá sai timeline và thời gian phát hiện | Dựa trên business SLI và ghi T0 ước lượng |
| Kết luận deploy gần nhất là nguyên nhân | Bỏ qua yếu tố traffic, phụ thuộc hoặc điều kiện tiềm ẩn | Kiểm tra cohort, config có hiệu lực và cơ chế |
| Gọi CPU/queue cao là “root cause” | Dừng tại triệu chứng kỹ thuật | Lần theo vì sao tài nguyên bão hòa và liên hệ user impact |
| Xem trigger là lỗi của một cá nhân/nhóm | Tạo đổ lỗi và che yếu tố hệ thống | Tách sự kiện hợp lệ với giới hạn thiết kế và phòng vệ |
| Cho rằng mọi yếu tố góp phần cùng loại | Không biết nên cải tiến capacity, alert hay recovery | Phân biệt khởi phát, khuếch đại, phát hiện và phục hồi |
| Xem mọi metric “xanh” là phục hồi | Còn backlog, giao dịch pending và trạng thái không nhất quán | Kiểm tra kết quả end-to-end, đối soát và khoảng ổn định |
| Tăng retry/timeout để thử suy đoán | Nhân tải và kéo dài chờ | Ưu tiên quan sát, kiểm định an toàn, giới hạn attempts |
| Bỏ qua dữ liệu không phù hợp giả thuyết | Kết luận thiên lệch | Ghi phản chứng và cập nhật mức tin cậy |
| Chỉ viết “human error” trong postmortem | Thiếu hành động phòng ngừa dài hạn | Ghi cơ chế kỹ thuật, điều kiện góp phần, cải tiến có owner |

## 11. Checklist trực on-call

- [ ] Đã nêu đúng **hành trình và kết quả người dùng bị ảnh hưởng**, không chỉ tên máy chủ báo động.
- [ ] Đã phân biệt triệu chứng người dùng, triệu chứng kỹ thuật và **cơ chế nối giữa chúng**.
- [ ] Đã ghi T0, thời gian alert, thay đổi, giảm thiểu và khôi phục, cùng nguồn và độ bất định.
- [ ] Mọi ứng viên trigger đều có dự đoán về thời gian, phạm vi và telemetry; không suy nguyên nhân từ trùng thời điểm.
- [ ] Đã xác định ít nhất một **điều kiện tiềm ẩn/yếu tố góp phần** nếu có bằng chứng.
- [ ] Đã xem xét riêng yếu tố khuếch đại, phát hiện muộn và phục hồi chậm.
- [ ] Đã kiểm tra biến gây nhiễu, nhóm đối chứng, sampling, đơn vị đo, số mẫu và khoảng trống quan sát.
- [ ] Đã cập nhật giả thuyết có phản chứng và mức tin cậy; không khẳng định chưa kiểm chứng trong truyền thông.
- [ ] Đã chọn giảm thiểu theo tác động và an toàn, có owner, guardrails, điều kiện dừng và phối hợp IC.
- [ ] Đã đo business SLI, backlog, retry, giao dịch pending và kết quả cuối sau biện pháp.
- [ ] Đã lưu chuỗi sự kiện, yếu tố hệ thống, khoảng trống telemetry và action items cho postmortem/runbook/diễn tập.

## 12. Câu hỏi tự kiểm tra

**Câu 1 — Nhận diện triệu chứng và trigger.** Sau một sự kiện bán hàng, queue age tăng và khách hàng không nhận xác nhận đơn. Queue age là triệu chứng hay trigger? Sự kiện bán hàng đã được chứng minh là trigger chưa?

**Gợi ý:** Queue age tăng là triệu chứng kỹ thuật và có thể là mắt xích làm xác nhận chậm. Sự kiện bán hàng chỉ là ứng viên trigger; cần chứng minh new-order rate tăng đúng lúc, throughput không đáp ứng và thứ tự thời gian phù hợp.

**Câu 2 — Điều kiện tiềm ẩn.** Worker concurrency cố định từ nhiều tháng trước, nhưng hôm nay mới xảy ra backlog lớn. Vì sao concurrency vẫn có thể là yếu tố góp phần?

**Gợi ý:** Điều kiện này giới hạn throughput bền vững nhưng chưa gây lỗi ở tải bình thường. Khi traffic vượt ngưỡng, giới hạn có sẵn làm queue tích lũy; cần đối chiếu throughput, active consumers và downstream saturation để xác nhận.

**Câu 3 — Alert muộn có gây queue đầy không?** Một đội không có cảnh báo theo queue age, chỉ nhận được ticket 7 phút sau khi người dùng bắt đầu bị ảnh hưởng.

**Gợi ý:** Thiếu alert nhiều khả năng ảnh hưởng **thời gian phát hiện** và kéo dài tác động, không trực tiếp gây ra queue accumulation. Cần xác minh timeline và liệu đội có biết sự cố qua nguồn khác sớm hơn không.

**Câu 4 — Hai nguyên nhân cùng tồn tại.** Một network timeout ngắn xuất hiện trước, retry không có backoff sau đó làm dịch vụ quá tải. Phân biệt vai trò của chúng.

**Gợi ý:** Network timeout là ứng viên sự kiện kích hoạt lỗi đầu tiên; retry policy là yếu tố khuếch đại. Phải kiểm tra traces theo thời điểm, attempts/logical operation, saturation và downstream để biết mối liên hệ thực.

**Câu 5 — Đã phục hồi chưa?** HTTP 202 gần 100%, consumer đang xử lý nhanh hơn tốc độ sinh message, nhưng nhiều đơn vẫn pending quá thời hạn nghiệp vụ. Có nên đóng incident?

**Gợi ý:** Chưa. Cần đối soát backlog, trạng thái đơn cuối, giao dịch lỗi/retry, nguy cơ thanh toán trùng và thực đo completion SLI. Queue đang giảm chỉ cho thấy **xu hướng phục hồi**.

**Câu 6 — Viết postmortem.** Có nên chốt nguyên nhân “đội marketing triển khai chiến dịch sai thời điểm” khi chứng minh traffic tăng 3 lần?

**Gợi ý:** Không quy kết cá nhân/nhóm từ sự kiện hợp lệ. Ghi rõ traffic tăng là ứng viên trigger đã được kiểm định, sau đó phân tích capacity planning, backpressure, retry, alert và phối hợp rollout để đề xuất cải tiến phòng vệ có thể đo được.

---

**Ghi nhớ:** Khi chẩn đoán sự cố, **triệu chứng** mô tả điều người dùng và hệ thống đang chịu, **trigger** giải thích vì sao một cơ chế lỗi biểu lộ tại thời điểm này, còn **yếu tố góp phần** giải thích vì sao hệ thống dễ vượt ngưỡng, ảnh hưởng lan rộng, bị phát hiện muộn hoặc phục hồi chậm. Hãy dựng chuỗi nhân quả có dự đoán và phản chứng, ưu tiên bảo vệ người dùng qua Incident Command, xác nhận khôi phục theo nghiệp vụ và dùng postmortem không đổ lỗi để cải thiện những phòng vệ của hệ thống.

