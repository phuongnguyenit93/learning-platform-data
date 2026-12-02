# Thông báo điều chưa biết mà không tạo cảm giác chắc chắn giả

Khi dịch vụ gặp sự cố, áp lực lớn nhất đối với người truyền thông thường không phải là thiếu câu chữ. Đó là áp lực phải trả lời ngay những câu hỏi mà đội kỹ thuật chưa có đủ bằng chứng: nguyên nhân là gì, có bao nhiêu người dùng bị ảnh hưởng, dữ liệu có bị mất không, khi nào khôi phục xong và liệu sự cố có tái diễn hay không.

Một câu trả lời quá chắc chắn có thể làm tổ chức đưa ra quyết định sai. “Chỉ một vùng bị ảnh hưởng” có thể khiến các nhóm khác ngừng kiểm tra dù telemetry ở vùng còn lại đang mất. “Dữ liệu an toàn” có thể khiến đội bỏ qua các giao dịch đang ở trạng thái chưa xác định. “Sẽ khôi phục trong 15 phút” có thể tạo kỳ vọng không có cơ sở và làm giảm niềm tin khi mốc đó trôi qua.

Ngược lại, chỉ nói “chúng tôi chưa biết” cũng không giúp người nhận hành động. Họ cần biết **điều gì đã được xác nhận, điều gì còn chưa rõ, phạm vi nào đang được kiểm tra, đội đang làm gì, người nhận cần làm gì và khi nào sẽ có cập nhật tiếp theo**.

Nguyên tắc cốt lõi là: **trung thực về mức độ chắc chắn, cụ thể về hành động và rõ ràng về thời điểm cập nhật**. Không cần biết toàn bộ nguyên nhân mới có thể thông báo điều đang xảy ra. Nhưng mọi nhận định phải được gắn với bằng chứng, thời điểm và giới hạn của nó.

Bài học thuộc chương **Truyền thông nội bộ** của module **DEVOPS_INCIDENT_MANAGEMENT**. Module xây dựng năng lực quản lý sự cố dịch vụ từ phát hiện, phân cấp mức độ ảnh hưởng và tổ chức Incident Command đến điều tra, giảm thiểu, xác nhận khôi phục, truyền thông khẩn cấp, postmortem không đổ lỗi, cải tiến runbook và diễn tập ứng phó.

**Sau bài học, bạn có thể:**

- Phân biệt fact, inference, hypothesis, assumption và unknown.
- Nói rõ điều đã biết, chưa biết, đang kiểm tra và bằng chứng còn thiếu.
- Diễn đạt confidence mà không dùng con số hoặc ngôn từ tạo độ chính xác giả.
- Cập nhật phạm vi ảnh hưởng và ETA theo điều kiện, không hứa thời gian tùy tiện.
- Xử lý thông tin mâu thuẫn, sửa thông báo cũ và duy trì một nguồn trạng thái thống nhất.
- Viết thông báo phù hợp cho kỹ thuật, quản lý, hỗ trợ khách hàng và các nhóm nội bộ khác.

## 1. Vì sao thông báo điều chưa biết lại khó?

Trong incident, thông tin thường đến từ nhiều nguồn với tốc độ và độ tin cậy khác nhau:

- Alert cho biết một SLI vượt ngưỡng nhưng chưa chỉ ra nguyên nhân.
- Một nhóm báo cáo request timeout ở một region.
- Support nhận nhiều phản ánh từ một nhóm khách hàng.
- Dashboard cho thấy error rate giảm nhưng synthetic check vẫn thất bại.
- Một kỹ sư nghi ngờ deployment mới nhưng chưa có correlation rõ.
- Vendor chưa xác nhận trạng thái dependency.
- Log/trace bị thiếu đúng lúc hệ thống mất ổn định.

Các dữ kiện này không nhất thiết mâu thuẫn. Chúng có thể đo các lớp khác nhau, có sampling khác nhau hoặc có độ trễ khác nhau.

### 1.1. Áp lực tạo ra certainty inflation

Certainty inflation xảy ra khi người viết diễn đạt một nhận định với mức chắc chắn cao hơn bằng chứng cho phép.

| Bằng chứng thực tế | Câu bị phóng đại | Cách nói có căn cứ |
|---|---|---|
| Alert chỉ ghi nhận region A. | “Chỉ region A bị ảnh hưởng.” | “Hiện có tín hiệu lỗi được xác nhận ở region A; phạm vi các region khác đang được kiểm tra.” |
| CPU giảm sau rollback. | “Rollback đã giải quyết sự cố.” | “CPU đã giảm sau rollback; checkout success và backlog vẫn đang được xác minh.” |
| Không thấy duplicate trong dashboard. | “Không có giao dịch trùng.” | “Chưa ghi nhận duplicate trong telemetry hiện có; reconciliation chưa hoàn tất nên chưa thể kết luận toàn bộ giao dịch.” |
| Một kỹ sư nghi ngờ cache. | “Cache là nguyên nhân.” | “Cache invalidation là một giả thuyết đang được kiểm tra.” |
| Một dashboard không có lỗi. | “Dịch vụ khỏe.” | “Dashboard này chưa ghi nhận lỗi; synthetic và user journey metrics vẫn đang được đối chiếu.” |

### 1.2. Uncertainty không phải là thiếu năng lực

Một incident team có thể đang làm việc tốt dù chưa biết root cause. Điều quan trọng là họ:

- Nêu được giới hạn của telemetry.
- Phân biệt symptom với cause.
- Có giả thuyết và cách kiểm tra.
- Đưa ra biện pháp containment an toàn.
- Cập nhật khi bằng chứng thay đổi.
- Không biến giả thuyết thành kết luận chỉ để trả lời nhanh.

### 1.3. Người nhận cần thông tin để ra quyết định

Kỹ sư cần biết subsystem/cohort nào cần điều tra. Support cần biết cách trả lời khách hàng và điều gì không nên hứa. Quản lý cần hiểu impact, risk và decision cần phê duyệt. Các nhóm phụ thuộc cần biết có nên pause workload hoặc chuyển traffic không.

Thông báo tốt không cần giải quyết mọi câu hỏi. Nó phải giúp người nhận **ra quyết định an toàn với thông tin hiện có**.

## 2. Năm loại thông tin: fact, inference, hypothesis, assumption và unknown

Một cách đơn giản để tránh nhầm lẫn là gắn nhãn cho từng loại thông tin.

| Loại | Ý nghĩa | Ví dụ |
|---|---|---|
| **Fact — dữ kiện** | Được quan sát/đối chiếu từ nguồn có thể kiểm tra. | Checkout success ở region A giảm từ 99,8% xuống 91% trong 5 phút gần nhất. |
| **Inference — suy luận** | Kết luận hợp lý rút ra từ nhiều facts, nhưng vẫn có thể sai. | Sự cố có khả năng tập trung ở đường gọi payment provider. |
| **Hypothesis — giả thuyết** | Một lời giải thích đang được kiểm tra. | Retry amplification có thể làm cạn outbound connection pool. |
| **Assumption — giả định** | Điều tạm thời được dùng để lập kế hoạch khi chưa xác minh. | Tạm giả định các operation trước 10:00 UTC không thuộc cohort bị ảnh hưởng. |
| **Unknown — chưa biết** | Chưa có bằng chứng đủ để kết luận. | Chưa xác định có giao dịch đã capture nhưng response timeout hay không. |

### 2.1. Fact phải có nguồn và thời điểm

Một fact trong incident update nên có thể truy xuất:

- Metric/log/trace/ticket hoặc người xác nhận.
- Service, region, tenant/cohort liên quan.
- Time window và timezone.
- Cách đo và sample coverage.
- Thời điểm dữ liệu được cập nhật gần nhất.

Ví dụ:

> Từ 09:42 đến 09:48 UTC, checkout logical success tại region A giảm còn 91% trên 12.400 operations đủ điều kiện. Nguồn: checkout SLI dashboard, cập nhật 09:49 UTC.

Thông tin này cụ thể hơn “checkout đang lỗi nhiều”, nhưng vẫn không tự giải thích nguyên nhân.

### 2.2. Inference cần nói rõ căn cứ

Ví dụ:

> Payment provider latency tăng cùng thời điểm outbound pool pending tăng. Điều này gợi ý dependency path có thể đang góp phần vào checkout degradation; nhóm đang kiểm tra correlation ở gateway và worker.

Câu này cho biết cơ sở suy luận và bước xác minh tiếp theo. Nó không khẳng định provider là root cause.

### 2.3. Hypothesis phải có cách kiểm tra

Một giả thuyết hữu ích có:

- Điều nó giải thích.
- Evidence ủng hộ.
- Evidence chưa phù hợp hoặc còn thiếu.
- Test/quan sát tiếp theo.
- Người phụ trách kiểm tra.

Ví dụ:

| Giả thuyết | Evidence ủng hộ | Evidence còn thiếu | Cách kiểm tra |
|---|---|---|---|
| Retry amplification | Attempts/logical operation tăng, pool pending tăng. | Chưa có trace đầy đủ từ client qua gateway. | Correlate operation IDs và phân tích attempts theo layer. |
| DB lock contention | Lock wait tăng ở một shard. | Chưa chứng minh lock wait gây checkout latency. | Compare transaction timelines và isolate workload. |
| Cache stampede | Origin fetch tăng sau expiry. | Chưa biết có cùng cohort với user failures. | Segment hot keys và inject expiry trong staging. |

### 2.4. Assumption phải có owner và expiry

Giả định thường cần thiết để tiếp tục ứng phó, nhưng phải được quản lý:

- Giả định nào đang được dùng?
- Vì sao cần giả định?
- Ai chịu trách nhiệm xác minh?
- Hạn xác minh?
- Nếu giả định sai, quyết định nào phải thay đổi?

Không để một assumption tạm thời tồn tại qua nhiều update như thể nó đã được xác nhận.

### 2.5. Unknown cần được diễn đạt thành câu hỏi cụ thể

“Chưa rõ tình hình” quá rộng. Chia thành:

- Chưa biết region B có bị ảnh hưởng hay không.
- Chưa biết số logical operations đang pending.
- Chưa biết provider đã capture các request timeout hay chưa.
- Chưa biết rollback đã giảm user impact hay chỉ giảm CPU.
- Chưa biết backlog có thể drain trước deadline hay không.

Mỗi unknown cụ thể có thể được giao cho một owner và một phương pháp kiểm tra.

## 3. Tạo bảng Known / Unknown / Action

Một bảng ngắn giúp Incident Commander, technical lead và communications lead đồng bộ trạng thái tri thức.

| Chủ đề | Đã biết | Chưa biết | Đang làm gì |
|---|---|---|---|
| User impact | Checkout success giảm ở region A. | Region B và mobile cohort có bị ảnh hưởng không. | Segment SLI theo region/client. |
| Dependency | Provider latency tăng. | Provider có capture request bị timeout không. | Đối chiếu provider status và operation references. |
| Data integrity | Một số operation ở trạng thái pending. | Có duplicate/missing effect không. | Chạy reconciliation có kiểm soát. |
| Cause | Retry attempts tăng cùng pool pending. | Retry là nguyên nhân chính hay hệ quả của provider latency. | Correlate trace theo logical operation. |
| Recovery | Concurrency đã được giảm. | Backlog drain time và user recovery. | Theo dõi oldest age, goodput và checkout SLI. |

### 3.1. Cập nhật bảng theo thời gian

Mỗi dòng nên có:

- Last verified at.
- Source/evidence.
- Owner xác minh.
- Next check.
- Status: confirmed, investigating, unresolved, superseded.

Khi một unknown được giải quyết, chuyển nó thành fact/inference kèm evidence. Nếu một fact cũ bị thay thế, ghi lại vì sao.

### 3.2. Không biến bảng thành kho dữ liệu khổng lồ

Bảng chỉ cần những điều ảnh hưởng tới response, decision và thông điệp hiện tại. Link sang dashboard, incident log hoặc evidence store cho chi tiết. Không sao chép hàng trăm dòng log vào channel update.

### 3.3. Tách unknown ảnh hưởng hành động ngay và unknown có thể chờ

Ví dụ:

- Không biết có duplicate payment hay không: cần giữ reconciliation/communication guard ngay.
- Chưa biết root cause cuối cùng: có thể tiếp tục điều tra sau khi containment.
- Chưa biết chính xác số người dùng bị ảnh hưởng: có thể công bố range/known cohort và tiếp tục đo.

Ưu tiên unknown có khả năng làm người nhận đưa ra hành động nguy hiểm hoặc bỏ lỡ nghĩa vụ.

## 4. Hiệu chỉnh mức độ chắc chắn

Người viết không cần đưa xác suất phần trăm cho mọi nhận định. Trong nhiều incident, dữ liệu không đủ để tính xác suất đáng tin. Dùng ngôn ngữ mô tả mức bằng chứng và giới hạn.

### 4.1. Thang confidence bằng lời

| Cách diễn đạt | Ý nghĩa sử dụng | Điều kiện |
|---|---|---|
| **Đã xác nhận** | Fact được nguồn có thẩm quyền xác nhận trong scope nêu rõ. | Có evidence và timestamp. |
| **Có bằng chứng mạnh cho thấy** | Nhiều tín hiệu độc lập cùng hỗ trợ. | Vẫn nêu giới hạn nếu còn thiếu coverage. |
| **Hiện có dấu hiệu** | Có tín hiệu ban đầu nhưng chưa đủ kết luận. | Nêu nguồn và bước kiểm tra. |
| **Đang điều tra giả thuyết** | Có lời giải thích có thể kiểm tra. | Nêu test/owner. |
| **Chưa xác định** | Chưa có evidence đủ. | Nêu câu hỏi và thời điểm cập nhật. |
| **Không thể xác minh bằng dữ liệu hiện có** | Telemetry/source không đủ hoặc bị mất. | Nêu khoảng trống và phương án thay thế. |

### 4.2. Tránh từ ngữ tuyệt đối

Các từ như “chắc chắn”, “hoàn toàn”, “duy nhất”, “không có”, “đã giải quyết triệt để” cần bằng chứng rất mạnh và scope rõ.

Thay vì:

> Không có dữ liệu nào bị ảnh hưởng.

Hãy viết:

> Chưa ghi nhận mất dữ liệu trong các nguồn đã kiểm tra. Đối soát các operation pending vẫn đang chạy; chúng tôi sẽ xác nhận lại sau khi hoàn tất.

### 4.3. Không gắn phần trăm confidence tùy tiện

“90% chắc chắn do cache” thường tạo cảm giác khoa học nhưng không có mô hình/hiệu chuẩn. Chỉ dùng probability khi:

- Có phương pháp định lượng được thống nhất.
- Có dữ liệu đại diện.
- Định nghĩa event/time horizon rõ.
- Có người chịu trách nhiệm về model/assumptions.

Nếu không, mô tả evidence và mức độ chắc chắn bằng lời.

### 4.4. Confidence phải gắn với từng claim

Không nói “Chúng tôi khá chắc sự cố đã được khắc phục” nếu:

- Error rate đã giảm.
- Nhưng queue backlog chưa drain.
- Data reconciliation chưa xong.
- Một region chưa có telemetry.

Thay vào đó:

> Checkout error rate đã trở về baseline ở region A trong 10 phút gần nhất. Backlog và pending payment vẫn đang được đối soát; chưa xác nhận recovery hoàn toàn trên mọi region.

## 5. Nêu rõ thời điểm và phạm vi của mỗi thông tin

Một câu có thể đúng ở thời điểm 09:45 nhưng sai ở 10:00. Mỗi update phải cho biết nó phản ánh dữ liệu lúc nào.

### 5.1. Dùng timestamp tuyệt đối và timezone

Ưu tiên:

> Cập nhật 10:15 UTC (17:15 ICT), ngày 01/12.

Tránh chỉ ghi “vừa rồi”, “sáng nay”, “mới nhất” trong channel có nhiều múi giờ.

### 5.2. Scope phải nêu rõ

- Service/API/user journey.
- Region/zone.
- Tenant/customer cohort.
- Client/app version.
- Dependency/provider.
- Khoảng thời gian.

Ví dụ:

> Hiện xác nhận checkout degradation ở web clients tại region A từ 09:42 UTC. Mobile cohort và region B đang được kiểm tra; telemetry của region C đang chậm nên chưa thể kết luận.

### 5.3. Phân biệt “không thấy” với “không xảy ra”

“Không thấy duplicate trong dashboard” có thể do:

- Metric chưa được instrument.
- Event đến muộn.
- Label bị thay đổi.
- Collector mất dữ liệu.
- Dashboard chỉ bao phủ một region.

Vì vậy, dùng câu:

> Chưa quan sát thấy duplicate trong ledger view hiện có; việc đối chiếu provider settlement chưa hoàn tất.

### 5.4. Nêu nguồn và freshness

Ví dụ:

> Error rate: 8,2%, nguồn checkout SLI, cập nhật 10:12 UTC. Provider status: chưa có xác nhận mới từ vendor kể từ 10:05 UTC.

Người đọc hiểu dữ liệu nào mới, dữ liệu nào có độ trễ.

## 6. Diễn đạt phạm vi ảnh hưởng khi chưa đầy đủ

Trong giai đoạn đầu, số liệu có thể thay đổi. Không nên chờ số chính xác tuyệt đối mới thông báo, nhưng cũng không nên biến một sample thành toàn bộ population.

### 6.1. Nêu cohort đã xác nhận

Ví dụ:

> Các lỗi đã được xác nhận trên checkout web tại region A. Chúng tôi đang kiểm tra mobile, region B và các giao dịch được xử lý qua provider dự phòng.

### 6.2. Dùng range có phương pháp

Nếu cần đưa số ước lượng:

- Nêu đây là range sơ bộ.
- Nêu nguồn và thời điểm.
- Giải thích cách xác định.
- Nêu cohort chưa bao phủ.
- Cam kết thời điểm cập nhật lại.

Ví dụ:

> Ước tính sơ bộ 500–700 logical operations có thể đang pending hoặc chưa xác định outcome, dựa trên payment event stream đến 10:10 UTC. Con số chưa bao gồm các callback đến muộn; reconciliation đang chạy.

Không chọn range chỉ để tạo cảm giác an toàn. Nếu không có cơ sở, nói “chưa thể ước lượng đáng tin cậy”.

### 6.3. Tránh dùng số requests làm số người dùng

Một người có thể tạo nhiều requests; một logical operation có thể có nhiều attempts. Ghi đúng đơn vị:

- Requests/attempts.
- Logical operations.
- Unique users/accounts/tenants.
- Transactions/orders.
- Sessions.

Không đổi “12.000 requests lỗi” thành “12.000 người dùng bị ảnh hưởng”.

### 6.4. Tác động có thể thay đổi khi điều tra tiến triển

Khi scope tăng/giảm, nêu:

- Ước tính trước.
- Ước tính mới.
- Lý do thay đổi.
- Evidence mới.
- Hệ quả đối với người dùng/đội ứng phó.

Không âm thầm sửa số cũ trong một post đã gửi.

## 7. ETA khi chưa biết thời điểm khôi phục

ETA là một trong những câu hỏi có áp lực cao nhất. Một mốc thời gian không có cơ sở có thể làm các nhóm trì hoãn phương án dự phòng hoặc thông báo sai cho khách hàng.

### 7.1. Phân biệt bốn loại thời gian

| Loại | Ý nghĩa | Ví dụ |
|---|---|---|
| **Next update time** | Khi nào sẽ cung cấp thông tin tiếp theo. | Cập nhật lại lúc 10:30 UTC. |
| **Next decision checkpoint** | Khi nào nhóm đánh giá lại phương án. | Sau khi có provider status và kết quả reconciliation. |
| **Estimated recovery time** | Ước lượng thời điểm dịch vụ trở lại. | Chưa có ETA đáng tin cậy. |
| **Target/plan time** | Mốc nội bộ để thực hiện một bước. | Hoàn thành canary rollback trong 10 phút. |

Không thay thế recovery ETA bằng next update time. Nếu chưa biết khi nào khôi phục, vẫn có thể cam kết thời điểm cập nhật tiếp theo.

### 7.2. Khi không có ETA

Thông báo tốt:

> Hiện chưa có ETA khôi phục đáng tin cậy. Nhóm đang giới hạn outbound concurrency và kiểm tra trạng thái các payment operations chưa xác định. Chúng tôi sẽ cập nhật lại lúc 10:30 UTC, hoặc sớm hơn nếu có thay đổi ảnh hưởng tới quyết định vận hành.

Thông báo này cung cấp hành động và thời điểm cập nhật mà không bịa recovery time.

### 7.3. Khi có range ước lượng

Chỉ đưa range khi có cơ sở:

> Dựa trên tốc độ drain backlog trong 15 phút gần nhất, nhóm ước lượng queue có thể trở về ngưỡng vận hành trong 20–35 phút nếu provider tiếp tục ổn định. Đây là estimate có điều kiện; chúng tôi sẽ đánh giá lại sau 10 phút.

Nêu rõ:

- Dữ liệu dùng để estimate.
- Giả định phải tiếp tục đúng.
- Điều kiện làm ETA thay đổi.
- Thời điểm đánh giá lại.

### 7.4. Không biến target nội bộ thành cam kết

“Chúng tôi đặt mục tiêu hoàn thành rollback trong 10 phút” khác với “dịch vụ sẽ hồi phục trong 10 phút”. Rollback là một bước; cần thời gian xác nhận user journey, backlog và data correctness.

### 7.5. Khi ETA thay đổi

Thông báo:

1. ETA trước đó và thời điểm đưa ra.
2. Evidence mới khiến estimate thay đổi.
3. ETA/range mới hoặc trạng thái chưa xác định.
4. Hành động đang thực hiện.
5. Next update time.

Không xóa ETA cũ hoặc chỉ sửa tiêu đề incident; người nhận cần hiểu vì sao kế hoạch thay đổi.

## 8. Diễn đạt nguyên nhân khi investigation chưa hoàn tất

Root cause thường chỉ được xác định sau khi containment và evidence collection. Trong lúc đó, phân biệt:

- **Symptom:** biểu hiện quan sát được.
- **Trigger:** sự kiện khởi phát gần nhất.
- **Contributing condition:** điều kiện làm sự cố dễ xảy ra hoặc nặng hơn.
- **Propagation path:** cách impact lan sang thành phần khác.
- **Root cause:** cơ chế nền đã được điều tra đủ bằng chứng.

### 8.1. Câu nói phù hợp theo giai đoạn

| Giai đoạn | Cách diễn đạt |
|---|---|
| Triage ban đầu | “Checkout latency tăng cùng thời điểm provider timeout tăng.” |
| Có giả thuyết | “Retry amplification là một giả thuyết đang được kiểm tra qua operation traces.” |
| Có bằng chứng mạnh | “Trace cho thấy nhiều lớp retry làm outbound attempts tăng; nhóm đang xác minh vai trò của provider latency và pool limits.” |
| Root cause đã xác nhận | “Phân tích trace và fault test xác nhận retry ở gateway và worker không dùng chung deadline budget, làm attempts khuếch đại khi provider chậm.” |

### 8.2. Không tuyên bố root cause từ correlation

Hai metric tăng cùng lúc không chứng minh metric này gây ra metric kia. Cần xem:

- Thứ tự thời gian.
- Logical operation correlation.
- Các confounders.
- Thử nghiệm có kiểm soát.
- Bằng chứng loại trừ giả thuyết khác.

### 8.3. Không đổ lỗi trong update

Tránh:

> Nhóm gateway đã cấu hình sai khiến hệ thống sập.

Thay bằng:

> Retry policy ở gateway và worker hiện chưa chia sẻ end-to-end deadline budget. Nhóm đang kiểm tra cách policy này khuếch đại outbound traffic khi provider chậm.

Thông tin tập trung vào cơ chế và bằng chứng, không gán động cơ hoặc trách nhiệm cá nhân khi điều tra chưa hoàn tất.

## 9. Cập nhật theo nhịp rõ ràng

Người nhận cần biết khi nào sẽ có update tiếp theo, kể cả khi chưa có thay đổi lớn.

### 9.1. Chọn cadence theo severity và tốc độ thay đổi

Ví dụ policy tham khảo:

| Tình huống | Nhịp cập nhật gợi ý |
|---|---|
| Major incident đang lan rộng | 10–15 phút hoặc khi có thay đổi quyết định. |
| Incident nghiêm trọng đã containment | 20–30 phút. |
| Điều tra sau khi user impact đã ổn định | 30–60 phút hoặc theo checkpoint. |
| Theo dõi recovery/backlog/reconciliation | Theo mốc metric và business cycle. |
| Post-incident follow-up | Theo lịch review action items. |

Các mốc này không phải SLA chung. Incident Commander/communications lead điều chỉnh theo impact, tốc độ thay đổi và nhu cầu của người nhận.

### 9.2. Mỗi update phải có giá trị mới

Nếu không có thay đổi, không cần tạo cảm giác đang có phát hiện mới. Có thể nói:

> Chưa có thay đổi được xác nhận kể từ cập nhật 10:00 UTC. Checkout ở region A tiếp tục trong baseline; reconciliation cho pending payments vẫn đang chạy. Next update lúc 10:30 UTC.

### 9.3. Không im lặng vì chưa có root cause

Có thể cập nhật:

- User impact.
- Containment status.
- Data safety checks.
- Scope còn đang điều tra.
- Next decision checkpoint.
- Hành động người nhận cần làm.

Root cause chưa rõ không có nghĩa toàn bộ thông tin đều chưa rõ.

### 9.4. Khi nào cần update ngay?

- Scope tăng hoặc có cohort mới bị ảnh hưởng.
- Data/security/safety risk được phát hiện.
- Containment thất bại hoặc có side effect.
- ETA/plan thay đổi đáng kể.
- Người nhận cần dừng, chuyển hoặc thực hiện hành động.
- Một thông tin trước đó được xác định là sai.

Không chờ đến lịch update kế tiếp khi thông tin mới làm thay đổi quyết định.

## 10. Quản lý thông tin mâu thuẫn

Trong incident, các nguồn có thể không đồng thuận vì chúng quan sát những lớp khác nhau.

Ví dụ:

- Dashboard API báo success 99%.
- RUM báo checkout completion giảm.
- Provider dashboard báo bình thường.
- Support nhận nhiều phản ánh thanh toán pending.

Không nên chọn một nguồn rồi bỏ qua các nguồn còn lại.

### 10.1. Kiểm tra định nghĩa và scope

Đối chiếu:

- Request-level hay logical-operation-level?
- Client-side hay server-side?
- Region/cohort nào?
- Time window và timezone?
- Sample count?
- Có sampling/drop events?
- Event-time hay ingestion-time?
- Metric có bao gồm pending/unknown?

### 10.2. Bảng xử lý mâu thuẫn

| Nguồn | Điều đang đo | Giới hạn có thể có |
|---|---|---|
| API gateway | HTTP response success | Không chứng minh final business outcome. |
| RUM/synthetic | User journey | Coverage phụ thuộc client/region/sample. |
| Provider dashboard | Provider-side status | Có thể có ingestion delay hoặc định nghĩa khác. |
| Support tickets | User reports | Không đại diện toàn population. |
| Ledger/reconciliation | Final transaction state | Có thể đến muộn. |

### 10.3. Thông báo mâu thuẫn mà không chọn phe

> API response metrics đang trở lại baseline, nhưng RUM checkout completion và support reports vẫn cho thấy một số giao dịch pending. Hai nguồn đo các bước khác nhau của journey. Nhóm đang đối chiếu logical operation references trước khi xác nhận user recovery.

### 10.4. Khi chưa giải thích được mâu thuẫn

Nói rõ:

- Hai nguồn khác nhau ở điểm nào.
- Chưa xác định được nguyên nhân khác biệt.
- Quyết định tạm thời dựa trên nguồn nào và vì sao.
- Bước kiểm tra tiếp theo.
- Thời điểm cập nhật.

Không ép các dữ liệu về một con số tổng hợp khi semantics chưa tương thích.

## 11. Đính chính thông tin đã gửi

Đính chính nhanh và rõ giúp giữ niềm tin. Không cần đợi có lời giải thích hoàn chỉnh mới sửa một claim sai.

### 11.1. Cấu trúc correction

1. **Nêu rõ đây là đính chính.**
2. Trích ngắn thông tin trước đó và chỉ ra phần không chính xác.
3. Đưa thông tin hiện đã được xác nhận.
4. Giải thích evidence mới hoặc lỗi đo lường.
5. Nêu ảnh hưởng tới quyết định/hành động.
6. Ghi timestamp và next update.

Ví dụ:

> **Đính chính — 10:22 UTC:** Cập nhật 10:00 nói rằng chỉ region A bị ảnh hưởng. Phân tích synthetic và checkout traces mới xác nhận region B cũng có degradation ở mobile cohort. Phạm vi hiện đã xác nhận gồm web tại region A và mobile tại region B. Nhóm đang kiểm tra các cohort còn lại; thông tin trước đó không đủ coverage để kết luận toàn bộ region khác không bị ảnh hưởng.

### 11.2. Không âm thầm sửa lịch sử

Nếu dùng một incident channel hoặc status thread:

- Gửi correction mới trong cùng thread.
- Gắn link tới message cũ nếu cần.
- Giữ timestamp và audit trail.
- Cập nhật pinned summary/current status.
- Thông báo trực tiếp tới nhóm đã hành động dựa trên thông tin sai.

### 11.3. Nếu thông tin sai đã dẫn tới hành động

Ưu tiên:

- Xác định ai đã nhận thông tin.
- Dừng hoặc đảo ngược hành động không còn an toàn.
- Kiểm tra side effects.
- Gửi correction tới đúng audience.
- Ghi quyết định và impact.

Đừng chỉ sửa văn bản rồi giả định mọi người đã đọc.

## 12. Phân biệt “đang điều tra”, “đã xác nhận” và “đã khôi phục”

Ba trạng thái này thường bị dùng lẫn lộn.

| Trạng thái | Có nghĩa | Không có nghĩa |
|---|---|---|
| **Investigating** | Đang thu thập/đối chiếu evidence. | Đã xác định nguyên nhân. |
| **Mitigated** | Một biện pháp đã giảm hoặc ngăn impact. | Mọi user journey đã hồi phục. |
| **Monitoring recovery** | Metrics đang được theo dõi sau mitigation. | Backlog/data đã được reconcile. |
| **Service recovered** | User-facing service đáp ứng recovery criteria trong scope. | Root cause đã được sửa triệt để. |
| **Incident resolved** | Các điều kiện kết thúc response theo policy đã đạt. | Không còn follow-up actions. |
| **Postmortem complete** | Phân tích và actions đã được ghi nhận. | Mọi action đã Done. |

### 12.1. Recovery cần nhiều tín hiệu

Không chỉ nhìn CPU/error rate. Kiểm tra:

- User journey SLI.
- Logical operation outcomes.
- Queue/backlog oldest age.
- Pending/unknown data states.
- Dependency health.
- Telemetry freshness.
- Region/tenant/client coverage.
- Side effects và reconciliation.

### 12.2. Dùng từ “mitigated” khi phù hợp

Nếu đã giảm concurrency và checkout ổn định nhưng reconciliation chưa xong:

> Tác động tới checkout đã được giảm đáng kể; service đang trong giai đoạn theo dõi recovery. Các payment operations pending vẫn được đối soát, nên incident chưa được tuyên bố resolved.

### 12.3. Root cause có thể chưa biết khi service đã hồi phục

Có thể khôi phục bằng rollback/failover trước khi hiểu đầy đủ cơ chế. Thông báo rõ:

> User-facing service đã trở lại ngưỡng vận hành trong scope đã kiểm tra. Root cause vẫn đang được điều tra và sẽ được cập nhật trong post-incident review.

## 13. Viết thông báo theo nhu cầu của từng audience

Không phải mọi người cần cùng một mức chi tiết. Nhưng mọi audience phải nhận cùng một trạng thái sự thật, cùng mức uncertainty và cùng next update time.

| Audience nội bộ | Cần biết | Không nên gửi |
|---|---|---|
| **Incident responders** | Facts, hypotheses, scope, tests, owners, decisions, blockers. | Tóm tắt mơ hồ không có evidence. |
| **Engineering/service teams** | Dependency impact, actions cần phối hợp, rollout/rollback guard. | Root cause chưa xác nhận như sự thật. |
| **Support/customer success** | Cohort bị ảnh hưởng, điều có thể nói, điều chưa được hứa, escalation route. | Raw speculation hoặc ETA không có căn cứ. |
| **Product/business** | User/business impact, options, risk, decision needed, next checkpoint. | Chi tiết log không gắn với quyết định. |
| **Leadership** | Severity, scope, confidence, mitigation, risk còn lại, resource/decision needs. | Một con số đơn lẻ thiếu context. |
| **Security/data/legal** | Data/access exposure, evidence gaps, preservation và notification decision. | Khẳng định “không có breach/loss” khi chưa điều tra đủ. |
| **On-call kế tiếp** | Current knowns/unknowns, action status, handoff, next checks. | Timeline dài không có current state. |

### 13.1. Kỹ thuật cần chi tiết, lãnh đạo cần quyết định

Technical update có thể nói:

> Attempts/logical operation tăng từ 1,1 lên 3,8 ở provider A; outbound pool pending tăng tại payment worker. Trace coverage hiện đạt 72%, chưa đủ để xác định toàn bộ retries ở client layer.

Leadership update:

> Checkout degradation đã được xác nhận ở region A. Nhóm đã giới hạn outbound concurrency để giảm lan truyền; trạng thái cuối của một số payment operations vẫn chưa xác định. Cần duy trì reconciliation và chưa thể xác nhận data impact bằng 0. Quyết định cần lúc này là giữ capacity cho payment/data team tới khi đối soát hoàn tất.

### 13.2. Support cần câu trả lời có thể sử dụng

Ví dụ:

> Một số khách hàng có thể thấy thanh toán đang xử lý lâu hơn bình thường. Hiện chưa xác nhận trạng thái cuối cho mọi giao dịch bị timeout. Vui lòng không hướng dẫn khách hàng gửi lại thanh toán khi giao dịch cũ chưa được kiểm tra; chuyển các trường hợp pending quá deadline theo payment escalation runbook.

### 13.3. Không để các audience nhận các phiên bản sự thật khác nhau

Có thể thay đổi độ sâu và từ ngữ, nhưng không thay:

- Scope đã xác nhận.
- Mức độ certainty.
- ETA/recovery status.
- Data/security caveats.
- Hành động được phép.
- Next update time.

Nếu technical team biết một rủi ro mới mà support chưa biết, phải có cơ chế cập nhật kịp thời trước khi support tiếp tục đưa ra hướng dẫn cũ.

## 14. Cấu trúc một incident update rõ ràng

Một update ngắn có thể dùng cấu trúc:

1. **Status:** incident đang ở trạng thái nào.
2. **Impact:** ai/điều gì bị ảnh hưởng, trong scope nào.
3. **Known facts:** điều đã xác nhận, nguồn và timestamp.
4. **Unknowns:** câu hỏi còn mở và giới hạn evidence.
5. **Actions:** containment/investigation đang thực hiện, owner nếu cần.
6. **Ask/decision:** người nhận cần làm gì hoặc quyết định gì.
7. **Next update:** mốc cập nhật tiếp theo.

### 14.1. Mẫu ngắn

~~~text
[INCIDENT ID] — [STATUS] — Updated [UTC timestamp]

Impact:
[Confirmed user/service impact and scope]

Known:
- [Fact + source/time]

Unknown:
- [Question + evidence gap]

Actions:
- [Containment/investigation + owner]

Decision / ask:
- [What the recipient needs to do, if anything]

Next update:
[Absolute time and timezone]
~~~

### 14.2. Mẫu khi chưa có ETA

~~~text
Status: Investigating / Mitigated / Monitoring recovery

What we know:
[Facts and scope]

What we do not know yet:
[Cause, full impact, data outcome or ETA]

What we are doing:
[Specific checks and containment]

ETA:
No reliable recovery ETA yet.

Next update:
[Time + timezone]
~~~

### 14.3. Mẫu khi thông tin mới làm thay đổi scope

~~~text
Scope update — [timestamp]

Previous understanding:
[Earlier confirmed scope]

New evidence:
[Source, time window, sample]

Current confirmed scope:
[Updated cohorts/regions/services]

Still unknown:
[Uncovered cohorts]

Response change:
[New actions/owners/decisions]

Next update:
[Time + timezone]
~~~

### 14.4. Giữ summary ở đầu thread

Trong channel dài, người mới tham gia không nên phải đọc hàng trăm tin nhắn để biết trạng thái hiện tại. Duy trì một pinned/current summary có:

- Status và last updated.
- Confirmed impact.
- Current containment.
- Main unknowns.
- Owners/next actions.
- Next update time.
- Link tới timeline/evidence.

Không xóa các update lịch sử; summary chỉ là snapshot hiện tại.

## 15. Phân vai truyền thông trong Incident Command

Thông tin không nhất quán thường xuất hiện khi nhiều người cùng gửi update nhưng không có người duy trì trạng thái chung.

| Vai trò | Trách nhiệm truyền thông |
|---|---|
| **Incident Commander (IC)** | Chốt response priorities, decision và thông điệp trạng thái chung. |
| **Communications lead** | Soạn/đăng update, quản lý cadence, audience và corrections. |
| **Technical lead** | Cung cấp facts/hypotheses, evidence, confidence và next tests. |
| **Scribe** | Ghi timeline, decisions, assumptions, owner và timestamp. |
| **Service owner** | Xác nhận service scope, SLI và recovery criteria. |
| **Support liaison** | Chuyển câu hỏi/impact từ support và cung cấp approved wording. |
| **Security/data liaison** | Xác nhận cách diễn đạt liên quan security/privacy/data. |

### 15.1. IC không cần tự viết mọi thông báo

Communications lead có thể soạn và điều phối, nhưng status quan trọng phải được IC/đúng decision owner xác nhận theo policy. Technical lead chịu trách nhiệm độ chính xác kỹ thuật của facts; người viết không tự diễn giải một metric thành kết luận root cause.

### 15.2. Một nguồn trạng thái chung

Có thể dùng incident channel, incident doc hoặc status record làm source of truth. Các kênh khác nên link tới nguồn này và ghi thời điểm snapshot. Nếu cần thông báo riêng cho leadership/support, lấy nội dung từ cùng confirmed facts.

### 15.3. Ghi decision riêng với message

Message truyền thông có thể ngắn; decision log phải lưu:

- Quyết định.
- Người quyết định.
- Thời điểm.
- Evidence/assumptions.
- Alternatives được cân nhắc.
- Risk/trade-off.
- Điều kiện review lại.

Điều này giúp phân biệt “đã thông báo” với “đã quyết định”.

## 16. Ngôn ngữ nên dùng và nên tránh

| Tránh | Vì sao | Nên dùng |
|---|---|---|
| “Mọi thứ đã ổn.” | Không có scope/criteria. | “Checkout tại region A đạt SLO trong 15 phút; các region khác đang được xác minh.” |
| “Chắc chắn do vendor.” | Kết luận sớm. | “Provider latency tăng đồng thời với errors; provider path đang được điều tra.” |
| “Không có dữ liệu bị mất.” | Có thể chưa đối soát. | “Chưa ghi nhận mất dữ liệu trong nguồn đã kiểm tra; reconciliation còn chạy.” |
| “Chỉ một vài khách hàng.” | Không có denominator/cohort. | “Hiện xác nhận một số tenants ở region A; phạm vi đầy đủ chưa chốt.” |
| “Sẽ xong trong 10 phút.” | ETA có thể không có căn cứ. | “Rollback dự kiến mất 10 phút; recovery sẽ được xác nhận riêng sau kiểm tra user journey.” |
| “Không có gì mới.” | Không cho biết điều gì đang được theo dõi. | “Chưa có thay đổi ở checkout SLI; backlog và unknown payment vẫn đang được kiểm tra.” |
| “Team X làm sai.” | Blame và chưa đủ evidence. | “Policy hiện tại chưa có shared deadline budget giữa các lớp retry.” |
| “Không thấy lỗi.” | Không rõ coverage. | “Không có lỗi trong dashboard X tới 10:15 UTC; synthetic region B chưa có sample.” |
| “Đã fix.” | Không rõ fix/rollout/verification. | “Mitigation đã deploy; đang xác minh recovery và data state.” |

### 16.1. Dùng động từ chính xác

- “Quan sát thấy” cho telemetry.
- “Xác nhận” khi đã có evidence/authority.
- “Ước tính” cho số/range.
- “Giả thuyết” cho lời giải thích chưa kiểm chứng.
- “Đang kiểm tra” cho hoạt động investigation.
- “Đã triển khai” cho implementation.
- “Đã giảm impact” cho mitigation.
- “Đã khôi phục” chỉ khi recovery criteria đạt.

### 16.2. Tránh ngôn ngữ tuyệt đối nếu scope chưa rõ

Không dùng “tất cả”, “không ai”, “không bao giờ”, “hoàn toàn” nếu evidence chỉ cover một cohort/time window. Thêm scope ngay trong câu.

### 16.3. Không dùng jargon để che uncertainty

“Transient infra blip” hoặc “eventual consistency issue” không giúp người nhận hiểu impact. Dùng ngôn ngữ mô tả điều xảy ra và hệ quả:

> Một số payment confirmations đến chậm; các operation chưa có final state được giữ ở pending và đang được reconciliation.

## 17. Quản lý câu hỏi chưa thể trả lời

Một câu hỏi chưa có câu trả lời vẫn cần được ghi nhận và giao owner.

### 17.1. Question register

| Câu hỏi | Vì sao quan trọng | Owner | Cách trả lời | Next check |
|---|---|---|---|---|
| Có duplicate payment không? | Data/financial impact. | Payment data owner | Ledger/provider reconciliation. | 10:30 UTC |
| Region B có bị ảnh hưởng? | Scope và customer comms. | Regional service owner | Segment RUM/SLI. | 10:20 UTC |
| Provider đã capture request timeout? | Không được hướng dẫn user retry. | Provider integration lead | Status lookup theo stable reference. | 10:25 UTC |
| Backlog drain khi nào? | Business deadline. | Queue owner | Throughput/oldest age trend. | 10:30 UTC |

### 17.2. Phân loại câu hỏi

- **Decision-critical:** cần trả lời trước một hành động.
- **Impact-critical:** ảnh hưởng tới scope/communication.
- **Safety/data-critical:** cần kiểm tra ngay, có thể yêu cầu containment.
- **Root-cause investigation:** quan trọng nhưng có thể chờ sau containment.
- **Post-incident:** cần follow-up nhưng không cản response hiện tại.

### 17.3. Không để câu hỏi lặp lại trong nhiều channel

Ghi một register/source of truth. Khi có câu trả lời, cập nhật register và link trong các thread liên quan. Nếu câu hỏi thay đổi, giữ history và nêu rõ phạm vi mới.

## 18. Khi evidence thay đổi hoặc bị bác bỏ

Trong điều tra, một giả thuyết có thể được củng cố hoặc loại bỏ. Việc thay đổi quan điểm là bình thường nếu thông tin được cập nhật minh bạch.

### 18.1. Mẫu chuyển giả thuyết thành kết luận

**Trước:**

> Retry amplification có thể góp phần làm outbound pool cạn; nhóm đang đối chiếu attempts theo logical operation.

**Sau khi xác minh:**

> Trace correlation cho thấy gateway và worker cùng retry một logical operation mà không chia sẻ deadline budget. Fault test tái hiện attempts tăng và pool pending. Đây là một contributing mechanism đã được xác nhận; provider latency là trigger trong incident này.

### 18.2. Mẫu loại bỏ giả thuyết

> Giả thuyết DB lock contention hiện không được evidence ủng hộ: lock wait không tăng trong cohort bị ảnh hưởng và query traces không tương quan với latency spike. Nhóm chuyển trọng tâm sang payment dependency path.

### 18.3. Không che giấu giả thuyết sai

Không cần xin lỗi vì một giả thuyết được gắn nhãn đúng và được kiểm tra. Nhưng nếu nó đã được thông báo như fact, phải đính chính rõ và ghi tác động của thông tin sai.

## 19. Truyền thông khi các nhóm chưa đồng thuận

Các nhóm có thể nhìn cùng incident từ những mục tiêu khác nhau:

- SRE ưu tiên containment và blast radius.
- Product ưu tiên user journey/business commitments.
- Data team ưu tiên consistency và audit.
- Security ưu tiên exposure và evidence preservation.
- Support ưu tiên câu trả lời cho khách hàng.

### 19.1. Phân biệt bất đồng về fact và bất đồng về risk tolerance

**Fact disagreement:** dữ liệu hoặc định nghĩa chưa thống nhất. Cần kiểm tra nguồn, scope, semantics và timestamp.

**Risk-tolerance disagreement:** mọi người đồng ý facts nhưng khác nhau về mức rủi ro có thể chấp nhận. Cần decision owner có thẩm quyền.

Không dùng tranh luận priority để thay thế việc giải quyết fact disagreement.

### 19.2. Mẫu ghi bất đồng

~~~text
Question:
[Decision or claim under discussion]

Shared facts:
[Facts both groups agree on]

Unresolved evidence:
[What is still unknown]

Different interpretations:
[Interpretation A / Interpretation B]

Risk of each option:
[Impact, reversibility, residual risk]

Decision owner:
[Role/person authorized]

Next checkpoint:
[Time + evidence expected]
~~~

### 19.3. Không tạo đồng thuận giả

Nếu chưa đồng thuận, ghi rõ ai quyết định và trên cơ sở nào. Đừng viết “các nhóm đã thống nhất” khi thực tế chỉ có một người quyết định hoặc một nhóm chưa được tham vấn.

## 20. Bảo vệ thông tin nhạy cảm khi nói về điều chưa biết

Uncertainty communication không phải lý do để chia sẻ mọi chi tiết kỹ thuật. Một incident update cần đủ thông tin để phối hợp mà không làm lộ secret, PII hoặc chi tiết có thể bị lạm dụng.

### 20.1. Nội dung cần hạn chế

- API keys, tokens, passwords và credentials.
- Raw customer identifiers/PII.
- Payment details hoặc sensitive transaction references.
- Security exploit details trước khi có kênh xử lý phù hợp.
- Internal hostnames/network paths nếu audience không cần.
- Logs/traces có payload nhạy cảm.
- Vendor confidential information ngoài audience được phép.

### 20.2. Dùng aggregate và reference an toàn

Thay vì paste raw payload:

- Ghi incident/trace ID đã được phép chia sẻ.
- Dùng aggregate count/range.
- Link tới evidence store có access control.
- Mask/tokenize identifiers.
- Tách security channel khi cần hạn chế audience.

### 20.3. Unknown security/data impact

Không khẳng định “không có breach” hoặc “không có data exposure” trước khi security/data owner hoàn tất assessment. Cách nói:

> Hiện chưa có bằng chứng xác nhận truy cập trái phép trong telemetry đã kiểm tra. Security team đang rà soát access logs và phạm vi dữ liệu; chưa đưa ra kết luận cuối cùng.

### 20.4. Giữ nguyên evidence

Không chỉnh sửa/xóa logs hoặc evidence để làm thông báo gọn hơn. Giữ source có phân quyền, timestamp, retention và chain of custody theo policy. Thông báo chỉ nên dẫn tới reference an toàn.

## 21. Báo cáo leadership khi uncertainty còn cao

Leadership thường cần trả lời ba câu hỏi:

1. Mức ảnh hưởng hiện tại và phạm vi đã xác nhận là gì?
2. Rủi ro lớn nhất chưa được giải quyết là gì?
3. Cần quyết định hoặc nguồn lực nào?

Không cần đưa toàn bộ hypothesis list vào executive update. Nhưng không được bỏ các unknown có thể thay đổi quyết định.

### 21.1. Cấu trúc leadership brief

~~~text
Incident:
Severity / status:
Last updated:

Confirmed impact:
[Service, region, user/business outcome, time window]

Confidence / unknowns:
[What is confirmed, what remains unverified]

Containment:
[What has changed and observed result]

Residual risk:
[Data, security, customer, recurrence or recovery risk]

Decision needed:
[Option, decision owner, deadline]

Next checkpoint:
[Time + timezone]
~~~

### 21.2. Đưa ra options thay vì ép certainty

Ví dụ:

> Provider status lookup chưa sẵn sàng. Có hai lựa chọn: giữ unknown operations trong quarantine và đối soát thủ công có kiểm soát; hoặc tiếp tục retry inquiry theo budget đã duyệt. Lựa chọn thứ hai phụ thuộc quota provider và có thể kéo dài pending time. Payment/Data owners đang đánh giá contract; cần quyết định trước 11:00 UTC để giữ settlement window.

### 21.3. Nêu điều chưa biết có ảnh hưởng tới quyết định

Không liệt kê mọi unknown. Chọn unknown có thể thay đổi:

- Tiếp tục hay dừng rollout.
- Có cần chuyển traffic/failover?
- Có thể hướng dẫn user retry không?
- Có cần thông báo security/legal?
- Có cần giữ incident response active?
- Có cần capacity/vendor escalation?

## 22. Truyền thông khi cần hành động ngay

Khi người nhận phải thực hiện một hành động, uncertainty cần đi kèm instruction an toàn.

### 22.1. Action message

Một chỉ thị vận hành nên nêu:

- Ai phải làm?
- Làm gì?
- Scope nào?
- Khi nào?
- Điều kiện dừng?
- Người phê duyệt/escalation?
- Cách xác nhận đã thực hiện?

Ví dụ:

> Payment on-call: tạm giữ manual retry cho các logical operations ở trạng thái unknown thuộc provider A. Không tạo operation mới khi chưa kiểm tra stable reference. Scope: region A, operations từ 09:42 UTC trở đi. Payment service owner xác nhận danh sách trước khi reconciliation. Nếu phát hiện duplicate effect, báo IC và Data owner ngay.

### 22.2. Không để uncertainty làm chỉ thị mơ hồ

“Có thể provider bị lỗi, mọi người cẩn thận” không phải action. Viết rõ guard/behavior trong khi nguyên nhân còn chưa biết.

### 22.3. Phân biệt precaution và kết luận

Ví dụ:

> Vì chưa xác định được final outcome của một số payment requests, nhóm tạm thời không hướng dẫn khách hàng submit lại các giao dịch đó. Đây là biện pháp phòng ngừa trong lúc reconciliation, không phải kết luận rằng giao dịch đã bị charge trùng.

Câu này giúp người nhận hiểu lý do precaution mà không suy ra một fact chưa được xác nhận.

## 23. Giữ consistency giữa các kênh nội bộ

Một incident có thể có channel kỹ thuật, bridge, support channel, leadership thread và ticket system. Thông tin dễ lệch khi copy thủ công.

### 23.1. Phân định kênh

| Kênh | Dùng cho | Nguồn liên kết |
|---|---|---|
| **Incident command channel** | Decisions, coordination, owner, current status. | Incident record. |
| **Technical investigation thread** | Traces, hypotheses, test details. | Evidence store/dashboard. |
| **Leadership channel** | Impact, risk, options, decision needed. | Current incident summary. |
| **Support liaison channel** | Approved customer wording, known impact, escalation. | Approved comms snapshot. |
| **On-call handoff** | Current state, next checks, risks, actions. | Incident timeline/runbook. |
| **Action tracker** | Follow-up owner, due date, acceptance, status. | Incident/finding links. |

### 23.2. Mỗi kênh có một owner

Chỉ định người duy trì:

- Current status/pinned summary.
- Technical hypothesis register.
- Approved wording cho support.
- Leadership brief.
- Action register sau incident.

Không cần một người viết tất cả, nhưng phải có người chịu trách nhiệm giữ đồng bộ.

### 23.3. Copy thông tin có timestamp và link

Khi gửi snapshot sang kênh khác, ghi:

- Source link.
- Snapshot time.
- Scope.
- Người xác nhận.
- Next update.

Nếu snapshot đã cũ, không forward như trạng thái hiện tại.

### 23.4. Không dùng private DM làm source of truth

Quyết định hoặc thông tin ảnh hưởng tới response phải được ghi vào incident record/channel phù hợp. DM có thể dùng để liên hệ khẩn, nhưng sau đó phải ghi lại decision, owner và timestamp.

## 24. Handoff ca trực khi còn nhiều unknowns

Incident có thể kéo dài qua nhiều ca. Handoff kém khiến nhóm mới lặp lại điều tra hoặc dùng giả định cũ.

### 24.1. Handoff phải có

- Current status/severity.
- Confirmed impact và time window.
- Known facts với nguồn.
- Unknowns/hypotheses/assumptions còn hiệu lực.
- Hypotheses đã bác bỏ và lý do.
- Mitigations đã áp dụng và side effects.
- Actions đang chạy, owner, state và due time.
- Decisions và authority.
- ETA/next update time.
- Data/security caveats.
- Điều kiện escalate/abort/rollback.

### 24.2. Mẫu handoff

~~~text
Incident ID / Severity:
Current status:
Updated at:

Confirmed facts:
- [Fact, source, time]

Unknowns:
- [Question, owner, next check]

Active hypotheses:
- [Hypothesis, evidence, next test]

Rejected hypotheses:
- [Hypothesis and reason]

Mitigation / side effects:
- [Change, scope, result, rollback]

Pending decisions:
- [Decision owner and deadline]

Next actions:
- [Action, owner, due time]

Next update:
- [Time + timezone]
~~~

### 24.3. Handoff phải có read-back

Người nhận tóm tắt lại:

- Điều gì đã xác nhận.
- Điều gì chưa biết.
- Action/decision nào đang chờ.
- Khi nào cần update/escalate.

Read-back giúp phát hiện khác biệt hiểu biết trước khi ca cũ kết thúc.

### 24.4. Không chuyển assumption thành fact khi bàn giao

Giữ nhãn rõ ràng. Nếu assumption hết hiệu lực hoặc chưa được xác minh, nêu rõ người nhận phải kiểm tra lại.

## 25. Khi có nhiều giả thuyết: tránh hypothesis overload

Một nhóm có thể tạo hàng chục giả thuyết. Nếu thông báo tất cả, người đọc khó hiểu đâu là trọng tâm.

### 25.1. Xếp hypothesis theo evidence và decision value

Đánh giá:

- Evidence ủng hộ.
- Evidence phản bác.
- Phạm vi giải thích được.
- Cách kiểm tra nhanh.
- Risk nếu giả thuyết đúng.
- Quyết định nào phụ thuộc kết quả.

### 25.2. Không dùng số thứ tự như xác suất

“Hypothesis 1” chỉ nên biểu thị thứ tự điều tra, không phải xác suất cao nhất trừ khi có rubric rõ. Có thể nhóm:

- Active investigation.
- Pending evidence.
- Deprioritized.
- Rejected.
- Confirmed contributing mechanism.

### 25.3. Thông báo hypothesis summary

Ví dụ:

> Nhóm đang ưu tiên kiểm tra retry amplification vì attempts/logical operation và pool pending cùng tăng. DB contention hiện ít được evidence ủng hộ vì lock wait không tăng trong cohort bị ảnh hưởng. Chưa xác nhận provider latency là trigger duy nhất; status inquiry và client traces đang được đối chiếu.

Thông báo này giải thích trọng tâm mà không biến thứ tự điều tra thành certainty.

## 26. Những anti-pattern trong truyền thông uncertainty

| Anti-pattern | Hậu quả | Thay thế |
|---|---|---|
| **Certainty inflation** | Người nhận tin claim mạnh hơn evidence. | Gắn scope, source, confidence và timestamp. |
| **Premature root cause** | Điều tra bị khóa vào một giả thuyết. | Tách symptom, trigger, contributing condition và cause. |
| **False reassurance** | Người nhận dừng kiểm tra data/security. | Nêu điều đã kiểm tra và phần còn chưa cover. |
| **Vague uncertainty** | “Chưa rõ” không giúp hành động. | Nêu unknown cụ thể, owner và next check. |
| **ETA guessing** | Tạo kỳ vọng sai và quyết định sai. | Cam kết next update; chỉ estimate recovery có căn cứ. |
| **Metric without denominator** | Số liệu bị hiểu sai. | Ghi đơn vị, cohort, sample và denominator. |
| **Aggregate masking** | Cohort nhỏ/region bị ảnh hưởng bị che. | Segment theo risk scope. |
| **No-data as healthy** | Telemetry gap bị coi là recovery. | Tách unknown/coverage warning. |
| **Silent correction** | Người nhận tiếp tục dùng thông tin cũ. | Correction rõ trong cùng thread và direct notice. |
| **Channel drift** | Các nhóm có status khác nhau. | Một source of truth và channel owner. |
| **Hypothesis dump** | Quá nhiều khả năng, không rõ ưu tiên. | Chia active/deprioritized/rejected và next test. |
| **Blame language** | Tạo phòng thủ, làm giảm chất lượng evidence. | Mô tả system conditions và behavior. |
| **No next update time** | Người nhận liên tục hỏi trạng thái. | Cam kết checkpoint tiếp theo. |
| **Over-sharing sensitive data** | Tạo privacy/security exposure. | Aggregate, mask và link có phân quyền. |
| **Status equals recovery** | Mitigation bị hiểu là resolved. | Phân biệt mitigated, monitoring và recovered. |

## 27. Case study: thông báo khi payment outcome chưa rõ

### 27.1. Bối cảnh

Provider payment tăng latency trong 12 phút. Gateway và worker cùng retry. Checkout success giảm ở region A; outbound pool pending tăng. Một phần provider requests có thể đã capture nhưng response timeout. Dashboard API success bắt đầu trở lại baseline sau khi giảm concurrency, nhưng reconciliation chưa hoàn tất.

**Tín hiệu giả định tại 10:00 UTC:**

| Signal | Giá trị | Giới hạn |
|---|---:|---|
| Checkout logical success, region A | 82% | Đủ sample ở web, mobile đang kiểm tra. |
| Provider attempts/logical operation | 4,0 | Trace coverage 72%. |
| Unknown payment operations | 640 | Event stream có ingestion delay. |
| Outbound pool pending | 180 | Chỉ payment worker. |
| API response success | 98% | Không đại diện final payment outcome. |

### 27.2. Update ban đầu

~~~text
INC-PAY-184 — Investigating — 10:00 UTC

Impact:
Checkout logical success giảm tại region A. Phạm vi mobile và các region khác
đang được kiểm tra.

Known:
- Provider latency và outbound pool pending cùng tăng.
- 640 payment operations hiện ở trạng thái pending/unknown trong event stream.
- API response success đã cải thiện sau khi giảm outbound concurrency.

Unknown:
- Chưa xác định provider đã capture bao nhiêu request bị timeout.
- Chưa xác nhận duplicate/missing payment effects.
- Chưa có recovery ETA đáng tin cậy.

Actions:
- Payment team đối chiếu stable operation references với provider status.
- SRE theo dõi checkout SLI, pool pending và attempts/logical operation.
- Support tạm thời không hướng dẫn retry giao dịch đang unknown.

Next update:
10:20 UTC hoặc sớm hơn nếu scope/data risk thay đổi.
~~~

### 27.3. Vì sao update này đáng tin?

- Nêu đúng đơn vị: logical operations, không gọi là 640 người dùng.
- Ghi rõ region/cohort đã xác nhận và phần chưa cover.
- Không suy luận API success đồng nghĩa payment success.
- Nêu unknown có thể ảnh hưởng hành động support.
- Có owner và next update time.

### 27.4. Update khi scope mở rộng

10:12 UTC, synthetic và RUM phát hiện mobile cohort tại region B cũng degradation:

~~~text
Scope update — 10:12 UTC

New evidence:
RUM và synthetic checkout checks xác nhận degradation ở mobile cohort
tại region B từ 09:55 UTC.

Current confirmed scope:
Web checkout tại region A và mobile checkout tại region B.

Still unknown:
Region C telemetry đang chậm; chưa thể xác nhận region C khỏe.

Response:
Regional owners đang kiểm tra client/version breakdown. Support wording
được cập nhật để không giới hạn thông tin ở region A.

Next update:
10:25 UTC.
~~~

### 27.5. Update khi mitigation có tác dụng nhưng data chưa rõ

10:25 UTC, checkout SLI phục hồi nhưng reconciliation còn 420 unknown:

~~~text
Status: Monitoring recovery — 10:25 UTC

Confirmed:
Checkout SLI đã trở lại ngưỡng mục tiêu tại region A và B trong 10 phút.
Outbound pool pending đã giảm từ 180 xuống 24.

Not yet confirmed:
420 logical payment operations vẫn pending/unknown và đang được đối soát.
Chưa thể kết luận không có duplicate effects.

Action:
Payment/Data teams tiếp tục status inquiry và reconciliation theo stable reference.

ETA:
Chưa có ETA đáng tin cậy cho toàn bộ reconciliation.

Next update:
10:45 UTC.
~~~

### 27.6. Update khi xác nhận recovery

Chỉ sau khi user journey, backlog và reconciliation đạt criteria đã duyệt:

> **Resolved — 11:10 UTC:** Checkout đã đáp ứng SLO ở các region/cohort được kiểm tra; backlog đã drain và toàn bộ logical operations trong incident cohort đã có final state được đối soát. Không ghi nhận duplicate effect trong provider ledger và internal ledger cho cohort này. Root cause và các corrective actions sẽ được trình bày trong postmortem.

Nếu một cohort chưa được kiểm tra hoặc ledger chưa đầy đủ, phải nêu giới hạn thay vì dùng “toàn bộ”.

## 28. Đánh giá chất lượng truyền thông khi uncertainty còn cao

Không đo chất lượng truyền thông bằng số lượng message hoặc độ dài update. Đánh giá xem người nhận có hiểu đúng trạng thái và hành động an toàn hay không.

### 28.1. Các chỉ số và tín hiệu định tính

| Tín hiệu | Câu hỏi | Cách sử dụng |
|---|---|---|
| **Update cadence adherence** | Có gửi update hoặc checkpoint đúng thời điểm đã hứa? | Phát hiện khoảng trống thông tin. |
| **Correction latency** | Từ lúc phát hiện claim sai tới khi correction được gửi mất bao lâu? | Đánh giá tốc độ sửa thông tin. |
| **Audience consistency** | Các nhóm có cùng scope/status/unknowns? | Kiểm tra channel drift. |
| **Source traceability** | Claim quan trọng có source/time/scope? | Review chất lượng evidence. |
| **Decision clarity** | Người nhận có biết ai quyết định và cần làm gì? | Đánh giá actionability. |
| **Unknown ownership** | Unknown quan trọng có owner/next check? | Tránh câu hỏi bị bỏ quên. |
| **Stale-message rate** | Bao nhiêu update cũ vẫn được forward như current status? | Cải thiện pinned summary và snapshot timestamp. |
| **Rework from misunderstanding** | Có hành động sai do thông báo mơ hồ? | Phân tích tác động và sửa template/process. |

### 28.2. Không tối ưu cadence bằng số lượng message

Update quá dày nhưng không có thông tin mới có thể gây noise. Update quá thưa làm người nhận không biết tình trạng. Chọn cadence theo:

- Severity/impact.
- Tốc độ thay đổi.
- Quyết định cần đưa ra.
- Audience và timezone.
- Mức độ ổn định của mitigation.

### 28.3. Review sau incident

Hỏi:

- Có claim nào mạnh hơn evidence?
- Có unknown nào bị bỏ sót hoặc không có owner?
- Có audience nào nhận thông tin muộn?
- ETA có được diễn đạt đúng là estimate hay commitment?
- Correction có đến được những người đã đọc claim cũ?
- Có quyết định nào bị chậm vì status mơ hồ?
- Có thông tin nhạy cảm nào bị chia sẻ quá mức?

Không dùng review để đổ lỗi người viết. Xem template, tooling, approval path và source-of-truth design có hỗ trợ người truyền thông hay không.

## 29. Runbook nhanh cho thông báo điều chưa biết

~~~mermaid
flowchart TD
    A[Nhận thông tin mới] --> B{Có nguồn và scope rõ?}
    B -->|Chưa| C[Gắn nhãn unknown, giao owner xác minh]
    B -->|Có| D{Fact hay inference?}
    D -->|Fact| E[Nêu nguồn, thời điểm và cohort]
    D -->|Inference / hypothesis| F[Nêu căn cứ và bước kiểm tra]
    C --> G[Đánh giá impact và hành động an toàn]
    E --> G
    F --> G
    G --> H[Soạn update theo audience]
    H --> I[IC / owner xác nhận]
    I --> J[Đăng source of truth và hẹn next update]
    J --> K{Evidence thay đổi?}
    K -->|Có| L[Đính chính và cập nhật summary]
    K -->|Chưa| M[Theo dõi checkpoint tiếp theo]
    L --> M
~~~

~~~text
1. PAUSE THE CLAIM
   Trước khi gửi, xác định câu nào là fact, inference, hypothesis,
   assumption hoặc unknown.

2. VERIFY THE SOURCE
   Kiểm tra metric/log/trace/owner, scope, timestamp và freshness.

3. STATE THE SCOPE
   Nêu service, region, cohort, time window và coverage gaps.

4. SEPARATE KNOWN FROM UNKNOWN
   Không gộp symptom, trigger, cause, impact và recovery.

5. EXPLAIN WHAT IS BEING DONE
   Nêu containment, investigation, owner và next check.

6. HANDLE ETA HONESTLY
   Nếu chưa có ETA, nói rõ; luôn đưa next update time.

7. ADAPT TO AUDIENCE
   Giữ nguyên facts/confidence; điều chỉnh độ sâu và action cần thiết.

8. PUBLISH TO SOURCE OF TRUTH
   Gắn timestamp, source link và owner của update.

9. CORRECT QUICKLY
   Nếu evidence thay đổi, gửi correction rõ trong cùng channel/thread.

10. HAND OFF
    Chuyển knowns, unknowns, assumptions, decisions và next checks
    cho ca tiếp theo.
~~~

### Checklist trước khi gửi

- [ ] Mỗi claim quan trọng có nguồn và timestamp?
- [ ] Fact được tách khỏi inference/hypothesis?
- [ ] Assumption có owner và thời điểm xác minh?
- [ ] Unknown được diễn đạt thành câu hỏi cụ thể?
- [ ] Scope/cohort/time window rõ?
- [ ] Request/attempt/logical operation/user được phân biệt?
- [ ] Denominator/sample/coverage được nêu khi dùng số liệu?
- [ ] No-data không bị coi là healthy?
- [ ] ETA có căn cứ; nếu chưa có, next update time vẫn rõ?
- [ ] Mitigated/monitoring/recovered/resolved được dùng đúng?
- [ ] Người nhận biết họ cần làm gì hoặc không nên làm gì?
- [ ] Sensitive data/secrets đã được loại bỏ hoặc bảo vệ?
- [ ] Thông tin khớp source of truth?
- [ ] Có correction path nếu claim thay đổi?

### Checklist sau khi gửi

- [ ] Pinned/current summary đã được cập nhật?
- [ ] Support/leadership/technical audiences có cùng facts?
- [ ] Unknown quan trọng có owner và next check?
- [ ] Decision/approval được ghi vào decision log?
- [ ] Người nhận đã acknowledge action nếu cần?
- [ ] Next update được gửi đúng hẹn hoặc có thông báo đổi lịch?

## 30. Bài tập tự kiểm tra và đáp án

### Bài 1 — Fact hay hypothesis?

Dashboard cho thấy provider latency tăng cùng lúc checkout error rate tăng. “Provider là nguyên nhân” thuộc loại thông tin nào?

**Đáp án:** Hypothesis hoặc inference sơ bộ, không phải fact nhân quả. Cần trace correlation, timing và test để xác minh.

### Bài 2 — Viết lại claim tuyệt đối

“Không có dữ liệu nào bị mất” trong khi reconciliation chưa hoàn tất. Viết lại.

**Đáp án mẫu:** “Chưa ghi nhận mất dữ liệu trong các nguồn đã kiểm tra; reconciliation cho các operations pending vẫn đang chạy nên chưa thể đưa ra kết luận cuối.”

### Bài 3 — Unknown cụ thể

“Chúng tôi chưa biết chuyện gì xảy ra” quá rộng. Nêu ba unknown cụ thể cho payment timeout.

**Đáp án:** Provider đã capture request timeout chưa; bao nhiêu logical operations đang pending/unknown; có duplicate/missing payment effect không.

### Bài 4 — Assumption

Đội tạm giả định region B không bị ảnh hưởng vì dashboard chưa có alert. Cần làm gì?

**Đáp án:** Gắn nhãn assumption, nêu telemetry coverage gap, giao regional owner kiểm tra synthetic/RUM/SLI và đặt next check. Không thông báo region B healthy.

### Bài 5 — Confidence

Có nên viết “90% chắc chắn do cache” khi chưa có model định lượng?

**Đáp án:** Không. Nêu evidence ủng hộ, giới hạn và test tiếp theo bằng ngôn ngữ định tính.

### Bài 6 — Scope

12.000 HTTP requests lỗi có nghĩa 12.000 users bị ảnh hưởng không?

**Đáp án:** Không. Một user có thể tạo nhiều requests; cần unique user/account hoặc logical operation data.

### Bài 7 — ETA

Đội biết rollback mất khoảng 10 phút nhưng chưa biết thời gian xác minh recovery. Có thể nói “dịch vụ hồi phục trong 10 phút” không?

**Đáp án:** Không. Nói rollback dự kiến 10 phút; recovery cần xác minh riêng và đưa next update time.

### Bài 8 — Không có ETA

Viết một câu cập nhật khi chưa có recovery ETA.

**Đáp án mẫu:** “Hiện chưa có ETA khôi phục đáng tin cậy. Nhóm đang giới hạn outbound concurrency và đối chiếu payment operations pending. Next update lúc 10:30 UTC.”

### Bài 9 — Metric mâu thuẫn

API success 99% nhưng RUM checkout completion giảm. Nên tin nguồn nào?

**Đáp án:** Không chọn một nguồn ngay. Kiểm tra semantics, cohort, time window và final business outcome; thông báo hai nguồn đo các bước khác nhau.

### Bài 10 — Correction

Thông báo trước nói chỉ region A bị ảnh hưởng; sau đó xác nhận region B cũng lỗi. Cách sửa?

**Đáp án:** Gửi correction rõ, nêu claim cũ, evidence mới, scope hiện tại, phần chưa biết, tác động và next update; thông báo nhóm đã hành động theo claim cũ.

### Bài 11 — Mitigated hay recovered?

CPU trở lại bình thường nhưng backlog và unknown payments chưa được reconcile. Status phù hợp?

**Đáp án:** Mitigated hoặc monitoring recovery, tùy user impact. Chưa tuyên bố incident resolved.

### Bài 12 — Root cause

Rollback làm error rate giảm. Có thể nói rollback đã xác định root cause không?

**Đáp án:** Không. Rollback có thể là mitigation. Cần evidence về cơ chế thay đổi gây lỗi và test xác nhận.

### Bài 13 — Audience

Leadership cần decision summary; kỹ sư cần trace details. Có được gửi hai thông điệp khác nhau không?

**Đáp án:** Có thể khác độ sâu, nhưng scope, facts, confidence, recovery status và next update phải nhất quán.

### Bài 14 — Hành động an toàn

Payment outcome chưa xác định. Support hỏi có nên yêu cầu khách hàng thanh toán lại. Cần trả lời thế nào?

**Đáp án:** Không hướng dẫn submit lại khi operation cũ chưa được kiểm tra. Chuyển pending/unknown theo reconciliation runbook và nêu đây là precaution, không phải kết luận đã duplicate.

### Bài 15 — Hypothesis dump

Nhóm có 12 giả thuyết. Có nên gửi cả 12 vào leadership channel?

**Đáp án:** Không cần. Tóm tắt giả thuyết đang ưu tiên, evidence, unknown và decision liên quan; lưu chi tiết trong technical register.

### Bài 16 — No-data

Metric không có sample ở region C. Có thể thông báo region C không có lỗi?

**Đáp án:** Không. Nêu telemetry đang thiếu và region C chưa được xác minh.

### Bài 17 — Assumption trong handoff

Ca trước tạm giả định provider chưa capture các request timeout. Ca sau nên nhận thông tin thế nào?

**Đáp án:** Giữ nhãn assumption, source, owner, thời điểm xác minh và hành động không được thực hiện khi chưa có kết luận.

### Bài 18 — Bất đồng

SRE và Product đồng ý số liệu nhưng bất đồng có nên failover. Đây là fact disagreement hay risk-tolerance disagreement?

**Đáp án:** Risk-tolerance/decision disagreement. Cần so sánh options, residual risk và decision owner có thẩm quyền.

### Bài 19 — Security uncertainty

Chưa thấy unauthorized access trong log hiện có. Có thể tuyên bố không có breach?

**Đáp án:** Không. Nêu telemetry đã kiểm tra, coverage gap và security investigation đang tiếp tục.

### Bài 20 — Cập nhật khi chưa có tiến triển

Đến giờ update tiếp theo nhưng chưa có root cause mới. Có nên im lặng?

**Đáp án:** Không. Cập nhật rằng chưa có thay đổi được xác nhận, nêu mitigation/impact hiện tại, unknown còn mở và thời điểm update tiếp theo.

## 31. Kết luận

**Thông báo điều chưa biết tốt là thông báo phân biệt rõ sự thật, suy luận, giả thuyết, giả định và câu hỏi còn mở.** Mỗi claim quan trọng cần có nguồn, thời điểm, scope và giới hạn. Khi chưa có root cause hoặc recovery ETA, vẫn có thể nói rõ user impact, containment, hành động đang thực hiện, người phụ trách và thời điểm cập nhật tiếp theo.

Không biến correlation thành nguyên nhân, request thành user, API success thành business success hoặc mitigation thành recovery. Dùng ngôn ngữ confidence phù hợp; quản lý assumption/unknown bằng owner và next check; cập nhật khi evidence thay đổi và đính chính công khai khi claim cũ sai. Các audience có thể nhận mức chi tiết khác nhau nhưng phải cùng một source of truth và cùng trạng thái certainty.

Mục tiêu không phải làm cho tổ chức cảm thấy mọi thứ đã được hiểu rõ. Mục tiêu là giúp mọi người **ra quyết định đúng trong khi vẫn còn điều chưa biết**, giữ an toàn cho người dùng và dữ liệu, đồng thời duy trì niềm tin bằng thông tin trung thực, có hành động và có thể kiểm chứng.
