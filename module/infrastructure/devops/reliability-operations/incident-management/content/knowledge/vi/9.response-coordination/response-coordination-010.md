# Chọn thời điểm dừng điều tra để triển khai giảm thiểu

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **điều tra để có quyết định giảm thiểu an toàn** với **điều tra nguyên nhân gốc đến cùng**, nhận ra khi nào việc tiếp tục đào sâu không còn là ưu tiên trước mắt.
2. Đánh giá **chi phí của việc chờ thêm bằng chứng** so với **nguy cơ và lợi ích của một biện pháp giảm thiểu**, dựa trên tác động người dùng, tính toàn vẹn dữ liệu, độ tin cậy, phạm vi ảnh hưởng và khả năng đảo ngược.
3. Đặt điểm quyết định **GO / NO-GO / DEFER / ESCALATE** cho từng phương án, có owner, người có thẩm quyền, guardrail, điều kiện dừng và cách kiểm chứng.
4. Phối hợp Investigation, Operations, Incident Commander (IC), Communications và các SME để giảm ảnh hưởng khi chưa biết root cause, nhưng không đánh đổi an toàn hoặc bỏ mất dữ kiện cần thiết.
5. Thực hành cách **tạm hoãn một nhánh điều tra**, giữ luồng điều tra tối thiểu song song, triển khai thay đổi trong phạm vi cho phép, theo dõi kết quả rồi chuyển mục tiêu theo bằng chứng.
6. Ghi quyết định trong timeline và dùng kết quả để tiếp tục điều tra, xác nhận khôi phục, viết postmortem không đổ lỗi và cải tiến runbook.

Bài học thuộc chương **Điều phối ứng phó** của **DEVOPS_INCIDENT_MANAGEMENT**. Năng lực này bao gồm quản lý sự cố dịch vụ từ phát hiện, phân cấp mức ảnh hưởng, tổ chức Incident Command đến điều tra, giảm thiểu, xác nhận khôi phục; đồng thời học truyền thông trong tình huống khẩn cấp, postmortem không đổ lỗi, cải tiến runbook và diễn tập. Trong điều phối ứng phó, câu hỏi then chốt không chỉ là **“Nguyên nhân là gì?”**, mà còn là **“Có cần biết thêm điều gì trước khi được phép làm việc an toàn giúp người dùng ít chịu ảnh hưởng hơn?”**.

> **Nguyên tắc:** Không cần biết nguyên nhân gốc mới được giảm thiểu; nhưng **chưa biết nguyên nhân gốc không phải giấy phép thử thay đổi thiếu kiểm soát**. Điểm chuyển trọng tâm từ điều tra sang giảm thiểu là quyết định **dựa trên tác động, bằng chứng, rủi ro và quyền thực thi**.

## 1. “Dừng điều tra” thực sự có nghĩa gì?

Trong ngôn ngữ ứng phó, cụm **“dừng điều tra để triển khai giảm thiểu”** dễ bị hiểu sai thành “ngừng toàn bộ phân tích”, “không cần bằng chứng” hoặc “đã chắc chắn biết nguyên nhân”. Cách hiểu chính xác hơn là:

- **Tạm hoãn hoặc giảm ưu tiên nhánh điều tra chưa cần thiết** để bảo vệ người dùng ngay bây giờ.
- **Ngừng chờ** một kết luận root cause đầy đủ trước khi thực hiện một biện pháp đã đủ điều kiện an toàn.
- **Duy trì những phép kiểm tra bắt buộc để hành động an toàn** như xác minh transaction integrity, điều kiện rollback, capacity đích hoặc quyền phê duyệt.
- **Tiếp tục đo và học** từ kết quả của mitigation, vì thay đổi có thể hỗ trợ hoặc bác bỏ một giả thuyết.
- **Lưu lại giả thuyết, bằng chứng, lỗ hổng hiểu biết** để tiếp tục sau khi giảm ảnh hưởng, trong giai đoạn khôi phục và postmortem.

Không phải một nút **INVESTIGATION = OFF**. Đó là quyết định **phân bổ năng lực và đóng/mở cổng hành động**.

### 1.1. Bốn trạng thái khác nhau

| Trạng thái | Mô tả | Ví dụ |
| --- | --- | --- |
| **Investigating** | Xác định ảnh hưởng, giả thuyết và những điều cần biết để ra quyết định | Đối chiếu gateway 5xx theo route và version. |
| **Mitigating** | Thực hiện phương án làm giảm tác động, có quyền và điều kiện an toàn | Dừng rollout hoặc chuyển một phần traffic theo runbook. |
| **Verifying / Monitoring** | Đo kết quả, kiểm tra tác dụng phụ và sự ổn định | Synthetic checkout, DB integrity và backlog sau chuyển traffic. |
| **Root-cause analysis / Follow-up** | Phân tích sâu các điều kiện góp phần, thiết kế cải tiến bền vững | Tái dựng vì sao cơ chế routing và cảnh báo không ngăn lỗi sớm hơn. |

Những hoạt động này **có thể chồng lấp theo thời gian**. Investigation vẫn tiếp tục kiểm tra rủi ro trong lúc Ops giảm thiểu; monitoring có thể bắt đầu ngay sau một phần thay đổi. Trạng thái chính thức của incident tool có thể có tên khác; dùng đúng định nghĩa nội bộ.

### 1.2. Tại sao chờ root cause hoàn chỉnh có thể gây hại?

Giả sử hệ thống checkout đang thất bại nhiều giao dịch. Đội ngũ có khả năng **dừng rollout để chặn ảnh hưởng lan rộng** và một phương án **cô lập route bất ổn** có thể đảo ngược, nhưng lại tranh luận nhiều giờ về một câu hỏi “có đúng là connection pool mới là nguyên nhân hay không?”. Mỗi phút chờ thêm có thể làm phát sinh yêu cầu thất bại, support ticket và backlog.

Ngược lại, nếu có khả năng client timeout nhưng giao dịch đã được ghi ở backend, việc **replay toàn bộ callback ngay** có thể làm trùng giao dịch. Ở đây **tiếp tục điều tra tính idempotent là điều kiện an toàn**, không phải sự trì hoãn không cần thiết.

Vì vậy, phải phân biệt **bằng chứng cần để ra hành động an toàn** và **bằng chứng cần để viết kết luận nguyên nhân cuối cùng**.

## 2. Ba câu hỏi trước khi chuyển sang giảm thiểu

IC và Operations Lead nên hỏi lần lượt:

1. **Tác động của việc chờ thêm là gì?** Bao nhiêu người dùng/luồng nghiệp vụ tiếp tục chịu ảnh hưởng, xu hướng lỗi và rủi ro lan rộng ra sao?
2. **Có phương án đủ an toàn và được phép thực hiện chưa?** Phạm vi, quyền, khả năng đảo ngược, guardrail và cách xác minh đã rõ chưa?
3. **Điều chưa biết có thể làm phương án gây hại không?** Có cần một phép kiểm tra ngắn, một phê duyệt hoặc một chuyên gia trước khi triển khai không?

Quyết định không phải nhị phân tuyệt đối “điều tra” hay “giảm thiểu”. Có thể lựa chọn:

- **GO:** triển khai phương án đã đủ điều kiện, giữ quan sát song song.
- **GO WITH LIMITS:** làm từng phần/canary hoặc giới hạn phạm vi nếu chính sách và kiến trúc cho phép.
- **DEFER:** hoãn riêng hành động chưa đủ điều kiện, song song tìm biện pháp khác ít rủi ro.
- **NO-GO:** không làm phương án không an toàn hoặc trái quyền.
- **ESCALATE:** huy động người có quyền/kỹ năng để giải quyết một điều kiện bắt buộc đang bị chặn.

### 2.1. Bốn tình huống quyết định điển hình

| Tác động do tiếp tục chờ | Rủi ro của phương án | Hướng xử lý gợi ý |
| --- | --- | --- |
| **Cao** | **Thấp, kiểm soát được, có căn cứ** | Ưu tiên mitigation có kiểm soát sau khi thỏa điều kiện/approval. |
| **Cao** | **Cao hoặc chưa hiểu đủ** | Không thử mù; bảo vệ hệ thống bằng hành động an toàn khác, điều tra đúng lỗ hổng rủi ro và escalation. |
| **Thấp / đã ổn định** | **Thấp** | Có thể tiếp tục phép đo, chuẩn bị/triển khai theo quy trình mà không ép phản ứng quá mức. |
| **Thấp / đã ổn định** | **Cao, khó đảo ngược** | Ưu tiên giữ trạng thái an toàn, bổ sung bằng chứng và phê duyệt trước hành động. |

Bảng chỉ hỗ trợ đặt câu hỏi, **không phải thuật toán tự động GO**. Dữ liệu về người dùng, tính toàn vẹn và an ninh có thể khiến một thao tác rủi ro cao không được phép ngay cả khi lỗi khả dụng nghiêm trọng.

## 3. Chi phí chờ: nhìn vào người dùng thay vì thời gian debug

**Cost of delay** trong incident là thiệt hại hoặc rủi ro có thể tiếp tục phát sinh khi đội chưa áp dụng biện pháp giảm thiểu. Nó có thể gồm:

- Yêu cầu thất bại hoặc latency cao trên một hành trình quan trọng.
- Giao dịch không hoàn tất, tồn đọng hàng đợi, mất cơ hội bán hàng hoặc công việc thủ công.
- Tăng tốc tiêu thụ **error budget** nếu SLO áp dụng.
- Cascade sang phụ thuộc, cạn capacity hoặc mở rộng blast radius.
- Rủi ro dữ liệu, an ninh, pháp lý hoặc an toàn người dùng.
- Tải hỗ trợ khách hàng và sự không chắc chắn của đối tác/đội nghiệp vụ.

Không cần “tính thành tiền thật chính xác” mới được quyết định. IC cần **đánh giá chiều hướng, quy mô và độ tin cậy của bằng chứng**.

### 3.1. Dữ liệu nên kiểm tra

| Chỉ báo | Đặt câu hỏi gì? | Lưu ý |
| --- | --- | --- |
| **Error rate / success rate** | Phần nào của hành trình đang thất bại, trong cửa sổ nào? | Phân biệt request với giao dịch hoặc người dùng. |
| **Latency / timeout** | Người dùng chờ lâu, retry hoặc bỏ dở ra sao? | API trả 200 chưa chắc nghiệp vụ hoàn tất. |
| **SLO burn / error budget** | Chất lượng dịch vụ đang tiêu thụ ngân sách lỗi nhanh đến mức nào? | Dùng định nghĩa SLO thực tế, không tự áp ngưỡng chung. |
| **Backlog / queue age** | Công việc tồn đọng tăng hay giảm, có nguy cơ quá hạn hoặc xử lý lặp? | Giảm 5xx có thể không làm backlog biến mất. |
| **Blast radius** | Có region, tenant, loại client hoặc dependency mới bị ảnh hưởng? | Dùng phân đoạn và dữ liệu độc lập khi có thể. |
| **Transaction integrity / security** | Có nguy cơ ghi trùng, mất, sai hoặc lộ dữ liệu không? | Cần hướng kiểm tra theo quyền và playbook chuyên biệt. |
| **Recovery alternatives** | Workaround nào có thể ngăn tác động nhanh hơn mà an toàn? | Phải đánh giá capacity/side effect và khả năng đảo ngược. |

Một tỷ lệ “20% lỗi” chỉ có nghĩa khi biết đó là **20% của yêu cầu nào**, khung thời gian nào, số mẫu bao nhiêu và ở đâu. Không biến metric thiếu phạm vi thành kết luận “20% khách hàng bị ảnh hưởng”.

### 3.2. Không bịa ETA hay “ngưỡng chuyển pha”

Các câu như “nghiên cứu tối đa 15 phút”, “5xx trên 5% thì rollback” hoặc “SEV-1 luôn mitigates ngay” **không phải nguyên tắc chung**. Runbook có thể định ngưỡng, nhưng hệ thống khác nhau về giao dịch, an toàn, triển khai và quyền phê duyệt.

Một **mốc xem lại** như “IC đánh giá phương án lần tiếp lúc 09:26 ICT” là lời hẹn kiểm tra quyết định, **không phải cam kết khôi phục**. Nếu tình hình xấu nhanh, báo ngay thay vì chờ mốc đó.

## 4. Rủi ro của mitigation: hành động nhanh có thể làm sự cố nặng hơn

Một phương án giảm thiểu tốt không chỉ “có khả năng giảm lỗi”; nó phải có **điều kiện an toàn và cách chứng minh hiệu quả**.

### 4.1. Các chiều rủi ro cần cân nhắc

| Chiều | Câu hỏi cần xác minh |
| --- | --- |
| **Dữ liệu** | Có mất, ghi trùng, ghi sai thứ tự, thay đổi schema hoặc side effect tài chính không? |
| **Blast radius** | Thao tác ảnh hưởng toàn hệ thống hay có thể giới hạn một vùng/nhóm traffic? |
| **Khả năng đảo ngược** | Có thể dừng và quay lại trạng thái ổn định không; rollback có thực sự tương thích dữ liệu? |
| **Capacity** | Failover/chuyển traffic có làm cụm đích quá tải không? |
| **Phụ thuộc** | Có thao tác production khác, autoscaler, deployment pipeline hoặc GitOps controller đang thay đổi cùng tài nguyên không? |
| **Quan sát** | Có số liệu baseline, synthetic, audit và dấu hiệu dừng đủ tin cậy không? |
| **Quyền và phê duyệt** | Ai có thẩm quyền theo runbook, đặc biệt với sửa dữ liệu và emergency change? |
| **Bảo toàn chứng cứ** | Restart/cleanup có xóa dấu vết quan trọng hoặc làm phức tạp điều tra an ninh không? |
| **Khả năng thực thi** | Owner có ACK, có quyền, công cụ và người xác minh độc lập khi cần không? |

Một biện pháp **dễ đảo ngược ở control plane** chưa chắc dễ đảo ngược ở tầng dữ liệu. Đổi traffic weight có thể hoàn nguyên trong vài giây, nhưng các giao dịch đã xử lý ở pool đích vẫn có hậu quả cần đối soát.

### 4.2. Ma trận phương án thường gặp

| Biện pháp | Khi có thể đáng ưu tiên sớm | Điều không được bỏ qua |
| --- | --- | --- |
| **Dừng rollout** | Sự cố xuất hiện khi thay đổi đang lan rộng và runbook cho phép dừng an toàn | Trạng thái triển khai dở, version hỗn hợp, không tự kết luận deploy là nguyên nhân. |
| **Feature flag / kill switch** | Có cơ chế đã kiểm chứng cô lập tính năng không trọng yếu | Phụ thuộc vào tính năng, cache/consistency, quyền chuyển cờ và trải nghiệm người dùng. |
| **Rollback** | Có phiên bản ổn định, đường lui đã được kiểm tra phù hợp | Schema/data compatibility, hậu quả thay đổi dữ liệu, công cụ triển khai đang chạy. |
| **Traffic shift / failover** | Có đích lành và capacity đủ, định tuyến có thể giới hạn | Session/data replication, sự đồng bộ, quota/capacity đích, rủi ro lan lỗi. |
| **Rate limiting / load shedding** | Bảo vệ phụ thuộc tránh cascade hoặc ưu tiên luồng cốt lõi | Ai sẽ nhận lỗi có kiểm soát, công bằng/ưu tiên, backlog và thông báo CS. |
| **Scale capacity** | Có bằng chứng saturation và nền tảng hỗ trợ mở rộng an toàn | Startup/load warm-up, quota, pool limit, autoscaler/GitOps xung đột. |
| **Restart** | Runbook xác định điều kiện và tác động chấp nhận được | Mất state, cache, session, capacity, bằng chứng điều tra và khả năng lặp lỗi. |
| **Replay / backfill / sửa dữ liệu** | Chỉ sau khi xác minh điều kiện toàn vẹn, idempotency và quyền | Có thể gây side effect không đảo ngược; **không** xem là mitigation sớm mặc định. |

Tài liệu này là **hướng đánh giá**, không phải lệnh thao tác cụ thể cho production. Với hệ thống giao dịch, an ninh hoặc tính mạng con người, người có quyền theo quy trình chuyên biệt phải tham gia.

### 4.3. Một biện pháp có thể chỉ nhằm chặn lan rộng

Mitigation không nhất thiết phục hồi đủ chức năng. Ví dụ dừng rollout để tránh thêm instance bị lỗi hoặc đóng circuit breaker để ngăn cascade có thể **làm giảm mức thiệt hại tiếp tục** nhưng vẫn gây một phần yêu cầu thất bại.

Đừng đợi biện pháp “giải quyết tận gốc” mới coi nó có giá trị. Hãy ghi **mục tiêu nhỏ có thể kiểm chứng**: “ngăn version lỗi lan ra vùng mới”, “giữ DB pool không quá tải”, “duy trì tuyến xử lý an toàn”, “không tạo giao dịch ghi trùng”.

## 5. Tìm “bằng chứng vừa đủ” cho một quyết định

**Bằng chứng vừa đủ** không đồng nghĩa chắc chắn 100%. Đó là lượng thông tin cho phép người có trách nhiệm kết luận: **lợi ích dự kiến hợp lý, rủi ro trọng yếu đã được xem xét, điều kiện bắt buộc có đủ, và có thể đo/dừng khi tình hình xấu đi**.

### 5.1. Phân biệt thông tin cần trước và sau thao tác

| Trước khi cho phép GO cần biết | Có thể tiếp tục nghiên cứu sau GO |
| --- | --- |
| Tác động hiện tại được quan sát trong phạm vi đủ để chọn phương án | Root cause cuối cùng và chuỗi điều kiện hệ thống đầy đủ |
| Tài nguyên, vùng và hành động cụ thể sẽ thay đổi | Mọi tối ưu dài hạn của kiến trúc |
| Rủi ro dữ liệu/an ninh liên quan trực tiếp và guardrail | Vì sao cảnh báo ban đầu không phát hiện sớm hơn |
| Quyền phê duyệt và owner thực thi có ACK | Mọi nhánh giả thuyết không làm đổi biện pháp hiện tại |
| Cách dừng/hoàn nguyên và kiểm chứng hậu quả | Phân tích toàn bộ lịch sử lỗi của phụ thuộc |
| Trạng thái thao tác xung đột, capacity đích nếu failover | Bản postmortem, action items dài hạn và phân tích tổ chức |
| Điều kiện báo khẩn nếu dữ kiện mới làm quyết định không còn an toàn | Hoàn chỉnh dashboard minh họa cho người học sau sự cố |

Tuy vậy, phần “có thể để sau” phụ thuộc bối cảnh. Nếu một vấn đề an ninh cần bảo toàn bằng chứng trước restart, phép kiểm tra đó **phải chuyển vào cột bên trái**. Nếu rollback đòi hỏi schema compatibility, không thể “để sau” vì đó là điều kiện GO.

### 5.2. Một phép thử có giá trị khi nó có thể đổi quyết định

Một câu hỏi hữu ích cho Investigation Lead:

> “Nếu phép thử này ra kết quả A hay B, **quyết định mitigation có khác nhau không**?”

Nếu cả hai kết quả đều dẫn tới cùng hành động an toàn đã được phê duyệt, phép thử có thể **hoãn** để Ops giảm ảnh hưởng trước. Nếu kết quả A cho phép rollback còn B cho thấy rollback có nguy cơ mất dữ liệu, phép thử đó **cần làm trước** khi rollback.

Đây là cách áp dụng tư duy **giá trị thông tin (value of information)** trong điều phối: ưu tiên bằng chứng làm thay đổi **quyết định**, không chỉ tăng sự tò mò kỹ thuật.

### 5.3. Chốt giới hạn bất định

Một quyết định đúng có thể ghi:

```text
[MITIGATION READINESS] INC-20260416-0042 | as of 09:21 ICT
CONFIRMED: Checkout APAC tăng lỗi; route A có pool saturation cao.
ESTIMATED: 12–18% request checkout lỗi trong cửa sổ 09:16–09:20.
UNKNOWN: Root cause chính xác; phạm vi giao dịch timeout đã commit.
SAFETY GATE:
  - Không replay hoặc sửa dữ liệu.
  - Capacity pool B phải được kiểm tra trước khi chuyển traffic.
  - Chỉ thực hiện theo quyền và phạm vi runbook đã phê duyệt.
  - Theo dõi synthetic, 5xx và transaction integrity sau đổi.
PROPOSAL: Đánh giá traffic shift từng phần, không đợi kết luận root cause.
DECISION NEEDED: Người có thẩm quyền xác nhận GO/NO-GO.
```

Thông điệp này không tự biến giả thuyết route thành nguyên nhân đã chứng minh. Nó cho thấy **có thể tiến tới một phương án giới hạn** nếu các cổng an toàn được thỏa.

## 6. Điểm quyết định GO / NO-GO / DEFER / ESCALATE

Trong sự cố, IC chịu trách nhiệm ưu tiên và phối hợp; Operations Lead thường xây phương án. **Quyền phê duyệt thay đổi production** có thể thuộc một vai trò khác theo runbook, nhất là với dữ liệu/an ninh hoặc hành động khó đảo ngược.

### 6.1. Mẫu “decision gate” trước can thiệp

Trước mỗi hành động, xác minh:

- **Mục tiêu:** kết quả cần đạt cho người dùng/hệ thống là gì?
- **Phạm vi:** tài nguyên, vùng, phiên bản và blast radius tối đa được cho phép?
- **Bằng chứng:** tại sao chọn phương án này; số liệu/trạng thái mới đến đâu?
- **Rủi ro:** dữ liệu, capacity, security, phụ thuộc, kiểm soát đồng thời?
- **Quyền:** operator và approver có đúng thẩm quyền không?
- **Kế hoạch dừng:** khi nào abort, và rollback có thực sự an toàn không?
- **Phép đo:** baseline, chỉ số sau hành động, cửa sổ quan sát, ai xác minh?
- **Lịch:** report-back và thời điểm đánh giá lại; trigger phải báo ngay?
- **Trách nhiệm điều tra:** bằng chứng nào cần giữ, giả thuyết nào được tiếp tục song song?

### 6.2. Sơ đồ quyết định theo rủi ro

```mermaid
flowchart TD
    A["Sự cố đang ảnh hưởng người dùng"] --> B["IC/Ops đánh giá tác động và chi phí chờ"]
    B --> C{"Có phương án giảm tác động khả thi?"}
    C -- "Không" --> D["Tập trung điều tra tạo phương án an toàn, gọi hỗ trợ"]
    C -- "Có" --> E{"Thiếu dữ kiện có thể gây mất an toàn?"}
    E -- "Có" --> F["Làm phép kiểm tra điều kiện bắt buộc, giữ guardrail"]
    F --> G{"Cổng an toàn đã đạt?"}
    E -- "Không" --> G
    G -- "Không" --> H["NO-GO/DEFER; tìm biện pháp ít rủi ro hoặc ESCALATE"]
    G -- "Có" --> I{"Owner, quyền duyệt, phạm vi, rollback và quan sát đủ?"}
    I -- "Không" --> H
    I -- "Có" --> J["GO hoặc GO giới hạn; tạm hoãn debug không thiết yếu"]
    J --> K["Ops triển khai có kiểm soát, Investigation giữ theo dõi cần thiết"]
    K --> L["Đo kết quả trước/sau và rủi ro phụ"]
    L --> M{"Có cải thiện an toàn theo tiêu chí?"}
    M -- "Chưa" --> N["Dừng/đảo ngược theo runbook, cập nhật kế hoạch"]
    M -- "Có" --> O["Tiếp tục xác minh khôi phục và điều tra bổ sung"]
    N --> B
    O --> B
    D --> B
    H --> B
```

Sơ đồ là **logic điều phối**, không tự triển khai bất kỳ thay đổi kỹ thuật nào. “Có đủ điều kiện” cần được kiểm chứng theo policy thực; đôi khi hành động khẩn có đường emergency change riêng, nhưng vẫn cần người có thẩm quyền và dấu vết.

### 6.3. Mẫu quyết định có thể ghi vào timeline

```text
[DECISION D-04] INC-20260416-0042 | 09:24 ICT
Issue: Tiếp tục điều tra routing hay triển khai traffic shift có kiểm soát?
Impact: Checkout APAC thất bại; tác động tiếp diễn; telemetry và synthetic
        cùng cho thấy route A có vấn đề trong phạm vi quan sát.
Options:
  A. Chờ root cause rõ hơn, không thay đổi.
  B. Chuyển traffic từng phần sang pool B đã kiểm tra capacity.
  C. Replay callback để giảm backlog (NO-GO vì idempotency chưa rõ).
Choice: B — GO trong phạm vi được duyệt; không thực hiện C.
Reason: Giảm tác động có thể đo/đảo ngược; không cần biết root cause để
        thử phương án B trong điều kiện an toàn hiện tại.
Authority/approval: <vai trò và link quyết định theo runbook>.
Executor: @ops-a (đã ACK) | Verifier: @ops-b (đã ACK).
Preconditions: Kiểm tra controller/pipeline và capacity đích.
Guardrails: Dừng nếu pool B quá tải, synthetic xấu đi hoặc nguy cơ dữ liệu tăng.
Baseline: 5xx theo route + synthetic + transaction signals <link>.
Review: 09:31 ICT hoặc NGAY nếu chạm guardrail.
Investigation: giữ DB/Payments kiểm tra transaction; tạm hoãn root-cause deep dive.
Timeline: <link>
```

Không sử dụng `GO` nếu người có thẩm quyền chưa thực sự phê duyệt. Có thể công bố `PROPOSED / PENDING_APPROVAL` để chuẩn bị, nhưng phải ghi trạng thái đúng.

## 7. Điều tra song song: dừng nhánh nào, giữ nhánh nào?

Một lỗi điều phối là **gom mọi công việc kỹ thuật vào chung chữ “điều tra”**. Khi cần ưu tiên mitigation, hãy phân loại các task:

| Nhánh điều tra | Ví dụ | Khi chuyển sang mitigation |
| --- | --- | --- |
| **Bắt buộc để bảo vệ an toàn** | Xác minh idempotency trước replay, schema compatibility trước rollback | **Tiếp tục, hoặc giữ hành động tương ứng ở NO-GO.** |
| **Cần để chọn phương án** | Đo capacity pool đích, xác minh vùng lỗi, đánh giá blast radius | Làm đủ phần có khả năng đổi quyết định. |
| **Cần để đo hiệu quả** | Cài/duy trì synthetic, so sánh metric trước/sau | **Tiếp tục song song** và giao verifier riêng khi có thể. |
| **Cần để bảo toàn bằng chứng** | Giữ audit logs và trạng thái trước restart khi playbook yêu cầu | Hoàn thành phần bắt buộc trước hành động phá dấu vết. |
| **Điều tra root cause sâu** | Phân tích mọi tương quan deploy, tối ưu kiến trúc, tái dựng toàn bộ chuỗi lỗi | **Tạm hoãn/giảm ưu tiên** nếu không ảnh hưởng quyết định giảm thiểu. |
| **Phân tích sau sự cố** | Tổng hợp điều kiện góp phần, rà cảnh báo, huấn luyện/diễn tập | Lên lịch sau khi ảnh hưởng đã được xử lý an toàn. |

### 7.1. Thông báo chuyển trọng tâm

```text
[PRIORITY SHIFT] INC-20260416-0042 | 09:25 ICT
Decision: Tạm hoãn điều tra root cause chi tiết về thay đổi routing.
Lý do: Có phương án traffic shift giới hạn đã qua safety gate;
       ảnh hưởng checkout còn tiếp diễn.
Investigation vẫn tiếp tục:
  - @db-oncall: transaction integrity/idempotency (P0).
  - @sre-observe: baseline và synthetic trước/sau (P0).
Ops:
  - @ops-lead: triển khai phương án theo approval D-04, báo kết quả 09:31.
Không được làm:
  - Replay/sửa giao dịch không có phê duyệt.
  - Thay đổi routing thứ hai khi MIT-07 còn đang thực thi.
Trigger mở lại điều tra ưu tiên cao: mitigation không hiệu quả, lỗi lan rộng,
  xuất hiện bằng chứng mất/ghi trùng dữ liệu hoặc giả định an toàn bị bác bỏ.
Scribe: ghi quyết định và giữ link các nhánh phân tích đã tạm hoãn.
```

Quyết định nêu **cụ thể nhánh nào tạm dừng, nhánh nào phải tiếp tục và ai nhận**, tránh hiểu nhầm rằng “ngừng điều tra” là không được báo phát hiện mới.

### 7.2. Không buộc mọi người cùng chuyển sang Ops

Mitigation có thể chỉ cần một executor và một verifier, trong khi các SME khác tiếp tục điều tra không can thiệp hoặc chuẩn bị phương án dự phòng. Thêm 10 người cùng sửa một cluster **không làm thao tác an toàn hơn**. IC phân bổ theo nhiệm vụ, không theo cảm giác “càng đông càng nhanh”.

## 8. Timebox: đặt mốc quyết định, không đặt giờ hết hạn suy nghĩ

**Timebox điều tra** là giới hạn thời gian hoặc điểm xem lại để buộc nhóm đặt câu hỏi: **đã đủ thông tin cho bước tiếp chưa?** Nó có giá trị khi nhiều giả thuyết kéo dài và tác động người dùng tiếp diễn.

Nhưng timebox không phải luật rằng “quá 15 phút phải rollback bằng mọi giá”. Cách dùng đúng:

1. Chọn **mốc review** theo severity, tốc độ ảnh hưởng và lịch trực hiện tại.
2. Giao một **câu hỏi quyết định** cho chủ việc, không chỉ “tìm nguyên nhân”.
3. Định rõ **đầu ra tối thiểu**: bằng chứng, lựa chọn, rủi ro, quyền và đề xuất GO/NO-GO.
4. Đặt **sự kiện báo sớm**: rủi ro dữ liệu, lỗi mở rộng, phương án nguy hiểm, thiếu quyền.
5. Đến mốc, IC chọn **triển khai phương án an toàn, làm thêm phép thử quyết định hoặc escalation**.
6. Ghi lý do nếu gia hạn: kết quả mới có thể làm đổi safety gate/decision, không chỉ “chưa tìm ra root cause”.

Ví dụ:

```text
[TIMEBOX / DECISION REVIEW] INC-20260416-0042 | 09:18 ICT
Question: Có thể cô lập route A an toàn trước khi biết root cause?
Owner: @gateway-sme | Ops: @ops-lead.
Cần trước 09:23:
  - Capacity pool B và đường rollback routing.
  - Phạm vi lỗi theo route/region.
  - Tình trạng pipeline/controller đang thay đổi route.
Không cần trước 09:23:
  - Kết luận vì sao connection pool saturation ở tầng sâu.
Mốc quyết định: 09:23 ICT, IC xem GO/NO-GO/DEFER/ESCALATE.
Báo NGAY nếu có dữ kiện khiến traffic shift không an toàn.
```

Khi nghiên cứu chưa có kết luận tại mốc, owner cần **báo những gì đã kiểm tra và lỗ hổng nào còn quan trọng**, không im lặng hoặc bịa phần trăm “đã hoàn thành”.

## 9. Điều phối thay đổi production: một lần thử không được gây xung đột

Khi IC chọn mitigation, điều kiện triển khai không chỉ nằm ở phương án. Cần biết **ai đang thay đổi tài nguyên** và tự động hóa nào có thể ghi đè.

### 9.1. Những xung đột phổ biến

- Ops chạy rollback cùng lúc Release team deploy bản mới.
- Gateway team đổi traffic weight trong khi GitOps/controller đang reconcile cấu hình cũ.
- DB on-call restart pool khi Verifier đang đo hiệu quả chuyển traffic.
- Một operator retry sau timeout dù request đầu đã được server nhận.
- Hai incident đồng thời thay đổi chung ingress hoặc dependency.
- Một người hết ca, người mới tiếp quản khi job cũ chưa hoàn tất.

**Một owner và một change coordinator** giúp sắp thứ tự; các nền tảng có thể cần khóa, version check, job ID, admission control hoặc cơ chế bảo vệ kỹ thuật để ngăn writer cũ.

### 9.2. Khóa tổ chức khác khóa kỹ thuật

Một tin nhắn `[CHANGE ACTIVE]` trong chat thể hiện mọi người đã thống nhất quy tắc, **không tự tạo khóa kỹ thuật**. Nếu có nhiều writer hoặc controller, dùng cơ chế đúng của hệ thống: pipeline tuần tự, kiểm tra revision/ETag/`resourceVersion`, lock/lease có bảo vệ, hoặc change management được hỗ trợ.

Khi terminal timeout, **không suy lệnh thất bại**. Kiểm tra job/audit/revision phía server trước khi retry; với thao tác giao dịch có side effect, phải xác minh idempotency và quyền. Nếu không biết trạng thái, ghi `UNKNOWN EXECUTION STATE` và giữ các thay đổi xung đột ở trạng thái chờ.

### 9.3. Những điểm kiểm soát khi bắt đầu và kết thúc hành động

| Mốc | Thông tin bắt buộc |
| --- | --- |
| **PREPARE** | Incident ID, action ID, owner, target resources, approval, mục tiêu, guardrail, baseline. |
| **GO** | Người có quyền xác nhận, phạm vi được duyệt và trạng thái không xung đột. |
| **EXECUTING** | Operator, thời điểm, job/link, checkpoint và điều kiện báo khẩn. |
| **VERIFYING** | Thao tác đã thực sự hoàn tất chưa, kết quả trên người dùng và dữ liệu ra sao? |
| **RELEASE CONTROL** | Job không còn chạy, tình trạng tài nguyên đã biết, quyền thay đổi bàn giao an toàn. |
| **FOLLOW-UP** | Dữ kiện mới từ mitigation, giả thuyết còn mở, việc xác minh hoặc postmortem cần giữ. |

Không đóng incident chỉ vì đã chạy xong lệnh hoặc giải phóng resource lock. Khôi phục cần bằng chứng đủ theo runbook.

## 10. Dừng/đảo ngược khi mitigation làm tình hình tệ hơn

Một điểm quyết định đúng phải bao gồm **điểm rút lui**. Trước khi thực thi, Ops trả lời:

- **Metric nào sẽ cho thấy tình hình xấu đi?** Chọn theo chức năng, không chỉ CPU hoặc 5xx.
- **Nguồn đo có đủ mới không?** Nếu telemetry bị trễ, có synthetic hoặc tín hiệu thay thế không?
- **Tác dụng phụ nào là không chấp nhận được?** Ví dụ ghi trùng giao dịch, giảm capacity khu vực đích, mất dữ liệu.
- **Dừng bằng cách nào và ai có quyền?** Có thể hủy job, đảo cấu hình, giới hạn traffic hay cần escalation?
- **Rollback có tự nó rủi ro không?** Một số thay đổi dữ liệu/schema có thể không đảo ngược đơn giản.

### 10.1. Mẫu báo phát hiện làm phương án mất an toàn

```text
[MITIGATION RISK — STOP CONDITION] INC-20260416-0042 | 09:27 ICT
Action: MIT-07 traffic shift APAC sang pool B.
Owner: @ops-a | Approval: D-04.
New evidence: Latency pool B tăng nhanh; synthetic checkout tại một vùng xấu đi.
Scope/window: <metrics> 09:25–09:27 ICT; dữ liệu đang được xác minh.
Guardrail: Điều kiện dừng theo runbook có dấu hiệu bị chạm.
Requested action: Operator và IC/approver đánh giá dừng hoặc đảo lại
                  theo quy trình an toàn đã duyệt; giữ thay đổi khác BLOCKED.
Unknown: Chưa khẳng định nguyên nhân tăng latency.
Next assessment: <mốc cụ thể> hoặc ngay khi có nguy cơ dữ liệu.
```

Không cố đẩy traffic thêm để “cứu phương án đã chọn”. **Phương án là giả thuyết tác động**, phải bị kiểm tra và có thể bị từ bỏ. Khi guardrail bị vi phạm, ưu tiên làm hệ thống an toàn theo playbook và báo đúng người có thẩm quyền.

### 10.2. Không tạo side effect dữ liệu để cải thiện số liệu bề mặt

Ví dụ replay một backlog payment có thể làm hàng đợi giảm nhanh nhưng tạo charge trùng. Nếu chưa chứng minh tính idempotent, đối soát và quyền, **NO-GO replay** là quyết định đúng dù metrics availability đang xấu.

Có thể song song giảm tải có kiểm soát, dừng rollout hoặc thông báo hướng dẫn người dùng đã được phê duyệt. Quan trọng là **không chuyển tác động nhìn thấy thành tổn thất khó sửa hơn**.

## 11. Xác minh kết quả: mitigation không đồng nghĩa khôi phục

Sau một phương án giảm thiểu, có ít nhất ba câu hỏi:

1. **Hành động đã được thực thi đúng phạm vi chưa?** Kiểm tra job, version, cấu hình, thời điểm.
2. **Tác động người dùng có cải thiện nhờ hành động trong phạm vi đo được không?** So sánh trước/sau theo cùng chỉ số, có kiểm tra biến động traffic và các thay đổi đồng thời.
3. **Có rủi ro còn tồn tại không?** Backlog, giao dịch timeout, tính toàn vẹn, phụ thuộc, tổng tác động và khả năng tái phát.

### 11.1. Một bảng kiểm chứng hiệu quả

| Trục kiểm chứng | Nguồn | Kết luận có thể đưa ra |
| --- | --- | --- |
| **Config/job state** | Pipeline, audit, revision, control plane | Thao tác đã kết thúc theo phạm vi được phê duyệt. |
| **SLI / metrics** | Error rate, latency, saturation theo region/route | Chỉ số kỹ thuật có cải thiện hay không, với mẫu số và cửa sổ. |
| **Synthetic / user journey** | Luồng checkout/login end-to-end | Người dùng có thể hoàn tất nghiệp vụ trong phạm vi test. |
| **Data correctness** | Đối soát transaction, queue/backlog, audit theo quyền | Không bỏ sót hậu quả dữ liệu trong phạm vi kiểm chứng. |
| **Customer signals** | Ticket CS, phản hồi đối tác, ảnh hưởng nghiệp vụ | Phát hiện tác động không xuất hiện trên APM. |
| **Stability window** | Theo runbook/SLO của dịch vụ | Sự cải thiện không chỉ là một phút ngắn trong biến động. |

Một hành động có thể được ghi `DONE` trong task board khi triển khai đúng và có kết quả, nhưng incident vẫn là `MITIGATING` hoặc `MONITORING` vì chưa đạt điều kiện recovery. **Không dùng `DONE` của task thay cho `RESOLVED` của sự cố**.

### 11.2. Kết quả không ủng hộ giả thuyết thì làm gì?

Nếu rollback không giảm lỗi, đó là **bằng chứng làm thay đổi kế hoạch**, không phải lý do lặp lại rollback nhiều lần. IC/Scribe cần ghi:

- Thao tác đã làm, phạm vi và thời điểm.
- Trước/sau: có cải thiện, không đổi, xấu hơn hay chưa đủ đo.
- Các giả thuyết bị giảm độ tin cậy và giới hạn suy luận nhân quả.
- Quyết định dừng, đảo ngược hoặc chuyển phương án.
- Người có trách nhiệm và mốc đánh giá tiếp.

Không giả định “không giảm lỗi” chứng minh bản release hoàn toàn vô can; có thể còn cache, backlog, deployment khác chưa rollback hoặc điều kiện đo chưa tương đương. Dùng kết quả có giới hạn để chọn **phép thử hoặc mitigation tiếp theo**.

## 12. Tình huống xuyên suốt: lỗi checkout và nghi vấn transaction

Đây là **kịch bản mô phỏng**, không phải số liệu thực tế hay ngưỡng chung. Một nền tảng thương mại điện tử có Checkout API, Payment Service, Gateway, Transaction DB và Callback Queue. Lúc 09:10 ICT, 5xx tăng ở APAC; synthetic checkout thất bại.

Incident được tuyên bố với mã `INC-20260416-0042`, severity tạm `SEV-2` theo ví dụ diễn tập, IC đã ACK. Root cause chưa xác định; có một rollout gần thời điểm lỗi tăng.

### 12.1. Ba lựa chọn tại mốc quyết định đầu

| Phương án | Lợi ích dự kiến | Điều kiện và nguy cơ |
| --- | --- | --- |
| **A: Tiếp tục phân tích tất cả trace để xác định root cause** | Có thể tăng hiểu biết về hệ thống | Tác động checkout tiếp diễn; nhiều phân tích chưa làm đổi phương án hiện tại. |
| **B: Dừng rollout, sau đó đánh giá chuyển traffic có giới hạn** | Có thể ngăn lỗi lan rộng và giảm 5xx sớm | Cần kiểm tra capacity, route controller, approval, quan sát trước/sau và đường lui. |
| **C: Replay toàn bộ callback tồn đọng** | Có thể giảm backlog nhanh | Idempotency, giao dịch timeout đã commit và side effect chưa rõ; nguy cơ ghi trùng — **NO-GO trước khi kiểm chứng/phê duyệt**. |

IC không cần chọn chỉ một “luồng làm việc”. Có thể **đẩy B qua safety gate**, giữ **C bị chặn**, và tiếp tục nhánh điều tra cần thiết cho transaction integrity; tạm hoãn deep dive không cấp bách trong A.

### 12.2. Timeline ra quyết định

| Giờ ICT | Diễn biến | Hệ quả điều phối |
| --- | --- | --- |
| **09:10** | Gateway 5xx tăng khoảng 16% request ở APAC; synthetic thất bại. | Mở incident và xác minh tác động người dùng. |
| **09:14** | Có rollout mới nhưng chưa rõ tương quan nhân quả. | Không kết luận do deploy; Ops kiểm tra trạng thái rollout và điều kiện dừng an toàn. |
| **09:17** | Gateway metrics cho thấy lỗi tập trung một route/pool; pool B được cân nhắc làm đích. | Investigation giao kiểm tra capacity và đường quay lại cho Ops. |
| **09:19** | DB thấy một số request timeout nhưng transaction đã commit. | Bảo vệ dữ liệu trở thành guardrail; replay giữ NO-GO. |
| **09:21** | Owner xác nhận capacity giới hạn của pool B; không có writer xung đột theo cơ chế đã kiểm tra. | Có thể trình một phương án traffic shift từng phần cho người có quyền duyệt. |
| **09:24** | Phương án được phê duyệt theo runbook trong phạm vi cho phép. | IC tạm hoãn debug sâu, giao executor/verifier và chốt điểm dừng. |
| **09:27** | Traffic shift đang chạy, synthetic được đo song song. | Không để rollout/rollback khác sửa cùng route; theo dõi guardrail. |
| **09:32** | 5xx giảm còn khoảng 5%, synthetic cải thiện nhưng chưa đạt toàn bộ vùng; backlog chưa đối soát. | Ghi “đang cải thiện”, giữ monitoring/verification và nhánh dữ liệu. |
| **09:45** | Synthetic vùng ảnh hưởng và đối soát đạt tiêu chí runbook giả định. | IC/đầu mối có quyền xem xét chuyển recovered; Comms cập nhật. |
| **Sau xử lý** | Root cause đầy đủ và điều kiện góp phần vẫn cần tổng hợp. | Tạo postmortem không đổ lỗi, action items, cải tiến rollback/runbook. |

Các mốc thời gian, tỷ lệ và quy tắc chỉ minh họa. Trong vận hành thật, tiêu chí an toàn, thẩm quyền và cửa sổ kiểm chứng lấy từ SLO/runbook/policy của dịch vụ.

### 12.3. Trích đoạn quyết định trong kênh Incident Command

```text
09:20 [FINDING][INV-DB-02]
Một số client timeout đã commit ở backend. Chưa xác minh ghi trùng.
Đề nghị KHÔNG replay callback trước khi kiểm tra idempotency và được duyệt.

09:21 [MITIGATION PROPOSAL][MIT-07]
Từ dữ liệu hiện có, lỗi checkout tập trung route A; pool B có headroom
trong phạm vi kiểm tra. Đề xuất chuyển traffic từng phần, có đường lui.
Không cần đợi kết luận root cause; cần approval và conflict check.

09:24 [DECISION D-04]
GO MIT-07 theo phạm vi được người có quyền duyệt.
Tạm hoãn phân tích root cause sâu về rollout trong vòng quyết định này.
Giữ điều tra an toàn transaction và đo synthetic làm P0.
Executor @ops-a, verifier @ops-b; report_back 09:32.
Replay giữ NO-GO; dừng MIT-07 nếu guardrail bị chạm.

09:32 [MITIGATION RESULT]
5xx giảm từ ~16% còn ~5% trong cửa sổ đo; synthetic còn lỗi một vùng.
Chưa tuyên bố recovered. Tiếp tục xác minh user journey và backlog.

09:33 [IC REASSESSMENT]
Mục tiêu tiếp: bảo đảm checkout ổn định và dữ liệu đúng.
Giữ @db-oncall đối soát; Ops theo dõi. Comms chỉ thông báo “đang cải thiện”.
```

### 12.4. Vì sao đây là “dừng điều tra” đúng nghĩa?

IC đã **dừng chờ root cause** để tránh kéo dài tác động, nhưng không bỏ qua **phép kiểm tra làm thay đổi rủi ro**. Từ một tập nhiều nhánh, IC giữ lại các việc cần cho **an toàn và xác minh**, bố trí nguồn lực còn lại để triển khai mitigation có giới hạn.

Khi traffic shift làm lỗi giảm, kết quả trở thành **bằng chứng mới** về hệ thống — chưa nhất thiết là chứng minh nguyên nhân. Khi backlog vẫn chưa rõ, nhóm chưa công bố khôi phục. Cách làm này thể hiện **ưu tiên người dùng nhưng không đánh đổi dữ liệu**.

## 13. Tình huống thứ hai: Auth API khi rollback có thể nguy hiểm

Giả sử Auth API tại EU bị lỗi đăng nhập sau khi triển khai thay đổi cấu hình. Nhóm vận hành muốn rollback ngay nhưng có nghi vấn phiên bản mới đã ghi dữ liệu token/session theo định dạng khác, và cấu hình cũ có thể không đọc được.

Đây là ví dụ đối trọng với suy nghĩ “cứ lỗi thì rollback ngay”.

### 13.1. Quyết định hợp lý

- **Tác động:** người dùng không đăng nhập được, cần giảm nhanh.
- **Phương án A (rollback toàn bộ):** chưa an toàn vì có nguy cơ làm session không nhất quán hoặc đăng xuất diện rộng; cần xác minh compatibility.
- **Phương án B (điều hướng request sang nhóm instance đã biết tương thích):** có thể cân nhắc nếu capacity, session routing, quyền và điều kiện dừng được kiểm chứng.
- **Phương án C (chỉ quan sát thêm):** có thể hữu ích trong thời gian rất ngắn để xác định compatibility, nhưng không nên là lựa chọn vô hạn nếu có B an toàn.

IC quyết định **NO-GO rollback toàn bộ tại thời điểm chưa đủ compatibility evidence**, giao SME xác minh điều kiện bắt buộc, song song đánh giá phương án B và biện pháp bảo vệ người dùng. Đây cũng là quyết định **chuyển trọng tâm từ root cause sang giảm tác động** — nhưng không chọn biện pháp rủi ro cao chỉ để chứng tỏ đang hành động.

### 13.2. Một bản ghi NO-GO vẫn là tiến độ

```text
[NO-GO][MIT-AUTH-02] INC-20260416-0081 | 14:23 ICT
Phương án: Rollback toàn bộ Auth API.
Lý do: Chưa xác minh session/token compatibility sau thay đổi.
Risk: Có thể làm gián đoạn thêm các phiên đăng nhập đang hoạt động.
Điều kiện để xem lại: SME Auth xác minh tương thích và đường lui an toàn;
                      approver được ủy quyền chốt theo runbook.
Song song: Ops đánh giá route isolation theo capacity và tính nhất quán.
Owner: @auth-lead | Báo lại: 14:30 ICT hoặc NGAY khi có rủi ro lan rộng.
```

Một quyết định **không thao tác ngay** có thể là quyết định an toàn, có căn cứ và có tiến độ rõ ràng. Điều quan trọng là không để trạng thái NO-GO biến thành chờ vô hạn mà không có owner, mốc và phương án thay thế.

## 14. Thay đổi điều tra và truyền thông khi mitigation được ưu tiên

### 14.1. Phân vai rõ để IC không tự làm tất cả

| Vai trò | Trách nhiệm tại điểm chuyển trọng tâm |
| --- | --- |
| **Incident Commander** | Chốt mục tiêu, ưu tiên, quyết định giữa các luồng; xử lý blocker và mức ảnh hưởng, bảo đảm timeline/SITREP phản ánh sự thay đổi. |
| **Investigation Lead** | Xác định phép thử **bắt buộc trước GO**, giữ bằng chứng và báo phát hiện làm thay đổi rủi ro; hoãn deep dive không cấp thiết. |
| **Operations Lead** | Đề xuất phương án, giới hạn, sequence, owner, rollback và phép đo; phối hợp các thay đổi xung đột. |
| **Approver được chỉ định** | Quyết định thay đổi production theo runbook/quy trình quyền hiện hành, đặc biệt với hành động rủi ro. |
| **Executor** | Thực hiện đúng phạm vi đã được duyệt, báo trạng thái job và điều kiện dừng. |
| **Verifier** | Xác minh tình trạng người dùng/hệ thống/dữ liệu trước và sau, ghi kết quả có nguồn. |
| **Communications Lead** | Phát tình hình đúng mức chắc chắn, giữ mốc thông báo đã cam kết; không suy nguyên nhân/ETA. |
| **Scribe / Timeline Keeper** | Ghi sự thay đổi ưu tiên, lý do, ai phê duyệt, ai làm, kết quả và đường dẫn chứng cứ. |

Một người có thể kiêm vai theo quy mô sự cố và chính sách; **ACK trách nhiệm cụ thể** vẫn cần rõ. Không để IC cuốn vào chạy lệnh hoặc debug đến mức quên người dùng, nguồn lực và truyền thông.

### 14.2. Truyền thông sau khi chuyển sang mitigation

Nội bộ có thể nói rõ phương án đang được đánh giá/thi hành. Với khách hàng, chỉ công bố **tác động, tiến trình và mốc cập nhật** được phép; không khẳng định giả thuyết về root cause.

**Mẫu nội bộ:**

```text
[INTERNAL INCIDENT UPDATE] INC-20260416-0042 | 09:26 ICT
Checkout APAC đang bị ảnh hưởng. Nhóm đã chuyển ưu tiên sang giảm thiểu
có kiểm soát, đồng thời tiếp tục kiểm tra tính toàn vẹn giao dịch.
Phương án đang được triển khai theo quyền và giới hạn đã duyệt.
Nguyên nhân gốc chưa xác minh; chưa có ETA khôi phục đáng tin cậy.
Cập nhật tiếp trước 09:36 ICT hoặc sớm hơn nếu tác động thay đổi.
```

**Mẫu thông báo khách hàng** *(phải qua quy trình công bố của tổ chức)*:

```text
Chúng tôi đang xử lý tình trạng một số yêu cầu thanh toán không hoàn tất.
Đội ngũ đã triển khai các biện pháp giảm ảnh hưởng và đang kiểm tra
kết quả. Chúng tôi sẽ tiếp tục cập nhật tình trạng dịch vụ.
```

Nếu biện pháp mới chưa thực sự triển khai, thay “đã triển khai” bằng “đang đánh giá/chuẩn bị” cho đúng thực tế. Không tự thông báo “đã khắc phục” chỉ vì IC đã chọn GO hoặc executor vừa phát lệnh.

### 14.3. Báo ngay theo sự kiện, không đợi nhịp

Các sự kiện sau cần báo theo đường khẩn và playbook thích hợp:

- Dấu hiệu mất/ghi trùng/lộ dữ liệu.
- Mitigation gây ảnh hưởng lan rộng, lỗi mới hoặc vượt guardrail.
- Giả định an toàn trước GO bị bác bỏ.
- Job không rõ trạng thái hoặc có thay đổi production xung đột.
- Severity/tác động thay đổi lớn.
- Dữ kiện cho thấy có thể khôi phục hoặc lỗi tái phát.

Một bản tin khẩn không tự hủy lời hứa cập nhật định kỳ cho CS/khách hàng; nếu đổi lịch phải công bố rõ.

## 15. Bàn giao khi quyết định GO đang được triển khai

Các điểm chuyển ca là nơi quyết định tốt có thể thành thao tác nguy hiểm nếu người kế nhiệm không biết giả định hoặc guardrail.

Bản bàn giao cần ghi:

- Incident ID, severity/state, tác động và bằng chứng hiện hành.
- **Vì sao ưu tiên mitigation** và nhánh điều tra nào đang hoãn.
- Hành động đang chạy, target resource, approver, executor, job/revision.
- Guardrail, điều kiện dừng/đảo ngược, trạng thái thực của hệ thống.
- Investigation bắt buộc còn mở (ví dụ dữ liệu, idempotency), owner và mốc báo.
- Tiêu chí xác minh recovery, kết quả đo và nguồn.
- Comms đã gửi gì, còn hứa cập nhật khi nào.
- Người nhận mới **ACK** sau khi kiểm tra quyền và trạng thái job.

```text
[MITIGATION HANDOFF] INC-20260416-0042 | 10:00 ICT
Ops cũ: @ops-a -> đề xuất @ops-b.
Decision: D-04, traffic shift có giới hạn để giảm checkout lỗi.
Current state: VERIFYING, route config đã cập nhật theo revision <id>;
               cần kiểm tra server-side không còn job đang chạy.
Guardrail: Không replay; dừng thay đổi route nếu pool đích quá tải.
Investigation: @db-oncall tiếp tục transaction integrity; root-cause deep
               dive tạm hoãn, link <investigation-notes>.
Verification: synthetic theo region, Gateway 5xx, backlog và đối soát.
Next report: 10:12 ICT | Comms next update: 10:20 ICT.
@ops-b vui lòng [ACK MITIGATION HANDOFF] sau khi xem job và nguồn dữ liệu.

[ACK MITIGATION HANDOFF]
Tôi đã kiểm tra trạng thái job, guardrail và quyền.
Nhận vai Ops từ 10:00 ICT; giữ mốc báo 10:12.

[ROLE UPDATE]
Ops @ops-a -> @ops-b, hiệu lực 10:00 ICT; timeline <link>.
```

Không coi bàn giao đã hoàn tất khi chưa có ACK. Nếu operator mất kết nối và job chưa rõ kết quả, IC/Ops cần xác minh từ nguồn hệ thống trước khi cho người mới thực thi thay đổi xung đột.

## 16. Đo chất lượng quyết định và học từ sự cố

Không nên đánh giá người ứng phó chỉ bằng **“tìm root cause nhanh không?”** hay **“rollback trong bao nhiêu phút?”**. Quyết định tốt có thể là GO nhanh với một biện pháp an toàn, hoặc NO-GO đối với hành động có nguy cơ làm mất dữ liệu.

### 16.1. Chỉ số đánh giá thực dụng

| Chỉ số/câu hỏi | Dùng để học điều gì? | Lưu ý |
| --- | --- | --- |
| Thời gian từ phát hiện ảnh hưởng đến khi có **phương án giảm thiểu được đánh giá** | Khả năng tìm lựa chọn, không chỉ tìm root cause | Chất lượng phương án và mức rủi ro quan trọng hơn tốc độ thuần túy. |
| Độ trễ từ phát hiện phương án an toàn đến quyết định GO/NO-GO | Quyền, approval, dữ kiện và phối hợp | NO-GO đúng có thể bảo vệ dữ liệu; không coi mọi trì hoãn là lỗi. |
| Tỷ lệ quyết định có guardrail, owner, review point, bằng chứng | Khả năng tái dựng và điều phối | Điền biểu mẫu không thay được xác minh thực tế. |
| Tỷ lệ action có đo before/after và side effect | Khả năng học từ can thiệp | Chỉ số phải đủ phạm vi và cửa sổ. |
| Số lần mitigation xung đột/rollback không an toàn | Chất lượng change coordination và runbook | Phân tích điều kiện hệ thống, không quy kết cá nhân. |
| Thời gian ảnh hưởng người dùng thực tế | Hiệu quả giảm tác động | Bị ảnh hưởng bởi loại sự cố, không dùng đơn lẻ để xếp hạng cá nhân. |
| Tỷ lệ root-cause investigation được theo dõi sau phục hồi | Không bỏ lỡ bài học khi tạm hoãn điều tra | Không ép đóng RCA trước khi bảo vệ người dùng. |
| Chất lượng timeline và bàn giao | Người sau có biết vì sao đã GO/NO-GO và rủi ro còn lại không? | Đừng “dọn” lịch sử những giả thuyết đã bị bác bỏ. |

### 16.2. Postmortem không đổ lỗi nên hỏi gì?

- Vì sao phương án giảm thiểu an toàn được nhận ra sớm hoặc muộn?
- Dữ liệu nào **đủ để hành động**, dữ liệu nào đã bị đòi hỏi quá mức?
- Có **điều kiện rủi ro** nào thiếu trong runbook khiến nhóm phải dừng lại đúng lúc?
- Cơ chế quyền, phê duyệt, GitOps/automation hoặc quan sát làm thay đổi tốc độ ra quyết định ra sao?
- Những nhánh điều tra nào đã bị tạm hoãn, liệu bằng chứng quan trọng có được giữ lại?
- Mitigation được đo hiệu quả theo người dùng/dữ liệu hay chỉ một metric?
- Khi nào Comms nhận dữ kiện đủ tin cậy để báo đúng trạng thái?
- Bài tập diễn tập nào có thể kiểm tra việc GO/NO-GO khi thiếu bằng chứng?

Đây là các câu hỏi về **quy trình, thiết kế hệ thống và điều kiện con người**, không tìm cá nhân để quy lỗi khi quyết định được đưa ra dưới bất định.

## 17. Checklist trước khi chuyển từ điều tra sang giảm thiểu

**Đánh giá tác động:**

- [ ] Có incident ID, IC đã ACK, mức severity và SITREP hiện hành.
- [ ] Đã xác minh ảnh hưởng chính theo người dùng, luồng nghiệp vụ, vùng và thời gian.
- [ ] Biết tốc độ biến động, nguy cơ lan rộng, backlog hoặc error-budget impact nếu áp dụng.
- [ ] Rủi ro dữ liệu/an ninh được nêu rõ và chuyển đúng playbook khi cần.
- [ ] Phân biệt dữ kiện, ước lượng, giả thuyết và điều chưa biết; không bịa ETA.

**Đánh giá phương án:**

- [ ] Có mục tiêu cụ thể và dự kiến lợi ích giảm tác động.
- [ ] Có phạm vi, tài nguyên đích, owner, quyền và phê duyệt tương ứng.
- [ ] Đã kiểm tra capacity, compatibility, side effect và writer/change xung đột.
- [ ] Điều kiện an toàn bắt buộc đã đạt; nếu chưa thì NO-GO/DEFER riêng action đó.
- [ ] Có điều kiện dừng, đường lui khả thi, baseline và cách đo hiệu quả.
- [ ] Có mốc quyết định và báo lại, cùng trigger báo ngay.

**Chuyển trọng tâm công việc:**

- [ ] IC ghi rõ **nhánh điều tra nào tạm hoãn** và lý do.
- [ ] Những kiểm tra bảo vệ dữ liệu, an toàn và xác minh tác động vẫn có owner ACK.
- [ ] Ops có executor và verifier, action queue chống thay đổi xung đột.
- [ ] Scribe ghi GO/NO-GO, căn cứ, authority, thời điểm và liên kết.
- [ ] Comms biết mức thông tin được xác nhận và mốc cập nhật tiếp theo.
- [ ] Nếu mitigation thất bại hoặc tạo rủi ro mới, có đường quay lại điều tra/chọn phương án.

**Sau khi thực hiện:**

- [ ] Xác nhận job/config thực sự hoàn tất và có quyền giải phóng thao tác.
- [ ] Có kết quả before/after với nguồn, cửa sổ và kiểm chứng end-to-end.
- [ ] Kiểm tra backlash/side effect: transaction integrity, backlog, dependency và dữ liệu nếu liên quan.
- [ ] Không suy “MITIGATION DONE” là “INCIDENT RESOLVED” nếu chưa đủ điều kiện.
- [ ] Những giả thuyết và dữ kiện tạm hoãn được chuyển cho follow-up/postmortem có owner.
- [ ] Khi bàn giao, người mới ACK và đã xem trạng thái hành động hiện hành.

## 18. Bài tập thực hành

### Bài tập A — Khi nào nên dừng debug sâu?

Checkout APAC lỗi 5xx tăng, synthetic thất bại. Gateway SME đã xác minh lỗi tập trung một route; Ops có thể dừng rollout và đề xuất chuyển traffic có thể kiểm soát. Nhóm vẫn tranh luận liệu connection pool hay DNS mới là root cause.

**Yêu cầu:** Xác định điều kiện tối thiểu trước mitigation, nhánh điều tra có thể tạm hoãn và nhánh phải tiếp tục. Đề xuất một mốc GO/NO-GO theo cadence giả định của đội diễn tập.

*Gợi ý đáp án:* Điều kiện gồm phạm vi, capacity đích, controller/change xung đột, quyền, guardrail và phép đo. Không cần biết chắc DNS hay pool là root cause để dừng rollout an toàn nếu được phép. Có thể hoãn deep dive phân biệt DNS/pool; giữ kiểm tra transaction integrity, dữ liệu và synthetic. Mốc là điểm đánh giá, không phải deadline bắt buộc hành động hay ETA khôi phục.

### Bài tập B — Phương án nhanh nhưng không an toàn

Có backlog 100.000 callback. Một số request timeout đã commit ở backend, chưa rõ cơ chế idempotency. Một kỹ sư đề nghị replay tất cả để cải thiện queue depth.

**Yêu cầu:** Chọn GO/NO-GO/DEFER/ESCALATE cho replay và đề xuất hai việc vẫn làm được.

*Gợi ý đáp án:* NO-GO hoặc DEFER replay khi chưa chứng minh an toàn và có approval. Giao DB/Payments đối soát và kiểm tra idempotency theo quyền; song song đánh giá khả năng ngăn backlog tiếp tục tăng bằng biện pháp an toàn được runbook cho phép. Nếu thiếu người có quyền, escalation. Không để mục tiêu giảm queue depth đứng trên tính toàn vẹn giao dịch.

### Bài tập C — Timebox không được biến thành deadline mù

IC cho một nhánh điều tra 10 phút để trả lời “rollback có tương thích schema không?”. Đến mốc, SME vẫn chưa biết vì thiếu quyền đọc schema migration; rollback có thể làm dữ liệu không tương thích.

**Yêu cầu:** Viết quyết định tại mốc và điều kiện đánh giá lại.

*Gợi ý đáp án:* Không GO rollback chỉ vì timebox hết. Ghi blocker/quyền, gọi approver/SME có quyền, làm kiểm tra compatibility; tìm biện pháp giảm lỗi khác có rủi ro thấp hơn, giữ mốc review tiếp và báo stakeholder rằng đang xử lý nhưng chưa có ETA đáng tin.

### Bài tập D — Phân biệt hành động đã thành công với hệ thống đã khôi phục

Traffic shift được công cụ xác nhận hoàn tất. Gateway 5xx giảm từ 16% còn 4%, nhưng synthetic ở một vùng tiếp tục thất bại và một phần backlog chưa xác minh.

**Yêu cầu:** Viết ba dòng “hành động – tác động – tình trạng khôi phục”.

*Gợi ý đáp án:*

```text
ACTION: Traffic shift đã hoàn tất trong phạm vi được phê duyệt.
IMPACT: Gateway 5xx cải thiện trong cửa sổ đo, synthetic một vùng còn lỗi.
RECOVERY: Chưa xác nhận phục hồi; Ops/DB tiếp tục end-to-end và backlog checks.
```

### Bài tập E — Diễn tập quyết định có bằng chứng thay đổi

Chia nhóm thành IC, Investigation Lead, Ops Lead, DB/Payments SME, Comms, Verifier và Scribe. Người hướng dẫn cung cấp bốn vòng thông tin:

1. Checkout lỗi tăng, chưa rõ root cause; có rollout gần thời điểm lỗi.
2. Có phương án dừng rollout/chuyển traffic, nhưng capacity đích chưa xác minh.
3. Capacity đã rõ; DB phát hiện timeout đã commit, replay trở nên rủi ro.
4. Traffic shift có dấu hiệu cải thiện; synthetic một vùng còn lỗi, backlog chưa rõ.

Mỗi vòng, nhóm phải:

- Công bố impact và cost-of-delay có nguồn và giới hạn.
- Phân biệt **bằng chứng bắt buộc trước GO** với phân tích root cause có thể hoãn.
- Ghi một quyết định GO/NO-GO/DEFER/ESCALATE, owner, authority, guardrail.
- Giao nhiệm vụ song song cho điều tra an toàn và xác minh mitigation.
- Viết tin cập nhật cho Comms không khẳng định quá bằng chứng.
- Sau kết quả mới, quyết định giữ/đổi phương án và mốc kiểm tra.

Người quan sát đánh giá: **Nhóm có giảm thời gian người dùng chịu ảnh hưởng mà không bỏ điều kiện an toàn? Có ai tự chạy thay đổi chưa được duyệt? Quyết định được giải thích và ghi vết?**

### Bài tập F — Một tình huống NO-GO đáng ghi nhận

Auth API EU lỗi sau thay đổi token/session. Rollback có vẻ nhanh nhưng chưa xác minh phiên bản cũ có đọc được dữ liệu mới không; một nhóm vẫn có thể đăng nhập.

**Yêu cầu:** Soạn `[NO-GO]` cho rollback có nêu rủi ro, chủ việc kiểm tra điều kiện, phương án giảm ảnh hưởng ít rủi ro có thể đánh giá song song và mốc báo lại.

*Gợi ý đáp án:* NO-GO rollback do chưa rõ compatibility; giao Auth SME kiểm chứng trước khi cho phép, Ops đánh giá cô lập nhóm instance/route ổn định nếu có cơ sở và quyền; giữ synthetic theo loại client/region; không làm gián đoạn người dùng đang đăng nhập chỉ để “thử” rollback.

## 19. Câu hỏi tự kiểm tra

1. “Dừng điều tra để giảm thiểu” khác “không cần điều tra nữa” thế nào?
2. Khi chưa biết root cause, những loại bằng chứng nào vẫn bắt buộc trước thay đổi production?
3. Cost-of-delay gồm những tác động nào ngoài tỷ lệ 5xx?
4. Vì sao kết quả của một phép thử có thể quyết định nó phải làm trước hay sau mitigation?
5. Khi nào nên chọn GO có giới hạn thay vì GO toàn bộ hoặc NO-GO?
6. Tại sao một timebox hết không tạo quyền tự động rollback?
7. Nguyên tắc một executor/điều phối thay đổi giúp ngăn rủi ro gì?
8. Khi operator nhận timeout từ công cụ, tại sao không nên retry ngay?
9. Vì sao error rate giảm vẫn chưa chứng minh khôi phục end-to-end?
10. Phát hiện nào yêu cầu chuyển lại từ mitigation sang điều tra/đánh giá an toàn ngay?
11. Những thông tin nào cần được ghi vào decision log để postmortem giải thích quyết định mà không đổ lỗi?
12. Khi nào root-cause deep dive có thể được hoãn, và làm thế nào bảo đảm không bị quên sau sự cố?

**Kết quả mong đợi:** Người học có thể chọn đúng thời điểm **ngừng chờ điều tra nguyên nhân gốc và chuyển trọng tâm sang giảm thiểu có kiểm soát**, dựa trên chi phí tác động đang tiếp diễn, mức đủ của bằng chứng, điều kiện an toàn và khả năng xác minh. Nhóm vẫn giữ các phép điều tra cần thiết để tránh gây hại, ghi lại GO/NO-GO và học từ kết quả, rồi chỉ tuyên bố khôi phục khi đã có bằng chứng đáp ứng runbook.
