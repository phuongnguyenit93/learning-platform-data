# Phân biệt đang điều tra, đã xác định, đang giảm thiểu và đang theo dõi

Trong một sự cố production, bốn thông báo sau mang ý nghĩa rất khác nhau:

> “Chúng tôi đang điều tra lỗi thanh toán.”  
> “Chúng tôi đã xác định được thành phần gây lỗi.”  
> “Chúng tôi đang áp dụng biện pháp giảm thiểu tác động.”  
> “Tỷ lệ thanh toán thành công đã cải thiện; chúng tôi đang theo dõi độ ổn định.”

Thông báo thứ nhất mô tả **quá trình tìm hiểu**; thứ hai mô tả **điều đã biết có bằng chứng**; thứ ba nói về **hành động giảm tác động**; thứ tư nói rằng **đã có cải thiện nhưng vẫn đang xác minh phục hồi**. Nếu lẫn lộn, nhóm vận hành có thể trì hoãn rollback để tìm “nguyên nhân chính xác”, hoặc công bố hết sự cố khi backlog xử lý đơn vẫn tăng.

Bài này nằm trong chương **Vòng đời sự cố** của module **DEVOPS_INCIDENT_MANAGEMENT**. Việc sử dụng đúng trạng thái giúp đội ngũ quản lý sự cố từ phát hiện, phân cấp mức ảnh hưởng và tổ chức Incident Command đến điều tra, giảm thiểu và xác nhận khôi phục. Đây cũng là nền tảng cho truyền thông khẩn cấp, postmortem không đổ lỗi, cải tiến runbook và diễn tập ứng phó.

**Mục tiêu:** Sau bài học, bạn có thể định nghĩa rõ bốn trạng thái, xác định bằng chứng để chuyển giữa chúng, ghi timeline và trách nhiệm ra quyết định; xử lý trường hợp điều tra và giảm thiểu song song hoặc lỗi tái phát; đồng thời viết thông báo không khẳng định quá mức so với dữ liệu hiện có.

## 1. Bốn nhãn trả lời bốn câu hỏi

| Trạng thái | Câu hỏi cốt lõi | Có thể khẳng định | Chưa được khẳng định |
|---|---|---|---|
| **Đang điều tra (Investigating)** | Điều gì đang xảy ra, ai bị ảnh hưởng, nguyên nhân khả dĩ là gì? | Đang kiểm chứng sự cố, tác động và giả thuyết. | Chưa nhất thiết biết thành phần lỗi hoặc cách giải quyết. |
| **Đã xác định (Identified)** | Đội đã khoanh vùng được vấn đề/cơ chế gây lỗi nào? | Có bằng chứng đủ tin cậy để chỉ ra một thành phần hoặc đường lỗi. | Chưa đồng nghĩa đã sửa, đã giảm tác động hoặc đã chứng minh toàn bộ nguyên nhân gốc. |
| **Đang giảm thiểu (Mitigating)** | Đội đang thực hiện biện pháp gì để giảm ảnh hưởng? | Có phương án và hành động ứng phó đang được thực hiện hoặc kiểm chứng. | Thao tác thành công chưa chắc mang lại hiệu quả với người dùng. |
| **Đang theo dõi (Monitoring)** | Sau cải thiện, hệ thống đã ổn định và phục hồi đầy đủ chưa? | Ảnh hưởng đã giảm/được kiểm soát đủ để bước vào quan sát có tiêu chí. | Chưa thể tuyên bố phục hồi cuối cùng nếu chưa kiểm tra toàn bộ điều kiện. |

Các nhãn này là **trạng thái hoạt động ứng phó**. Chúng không đồng nghĩa với mức độ nghiêm trọng (SEV1, SEV2), không phải trạng thái một container Kubernetes và không thay thế tình trạng nghiệp vụ thực tế. Một incident SEV1 có thể đang Monitoring, nhưng mức severity chỉ được đánh giá lại dựa trên ảnh hưởng và chính sách vận hành.

Nhiều status page chỉ cung cấp chuỗi **Investigating → Identified → Monitoring → Resolved**. Một quy trình nội bộ có thể thêm **Mitigating** để theo dõi hành động cụ thể. Không có một bộ nhãn duy nhất áp dụng cho mọi tổ chức: quan trọng là **ý nghĩa, điều kiện chuyển, người ra quyết định, dữ liệu chứng minh và thông điệp liên quan**.

### “Đã xác định” không có nghĩa “đã giải quyết”

Giả sử trace cho thấy lỗi checkout chỉ xuất hiện trên tuyến gọi tới cổng thanh toán X qua phiên bản định tuyến mới. Nhóm đã **khoanh vùng vấn đề**; họ vẫn có thể chưa biết vì sao kết nối tới cổng X timeout (giới hạn pool, retry, lỗi ở nhà cung cấp hay một điều kiện hiếm trong production).

Khi đó có thể nói: **“Đã khoanh vùng lỗi ở đường định tuyến thanh toán mới; đang xác minh cơ chế timeout.”** Không nên nói: **“Đã xác định đầy đủ nguyên nhân gốc”** nếu chưa có bằng chứng. Root cause thường được làm rõ hoặc điều chỉnh trong phân tích sau sự cố.

## 2. Tách tiến độ hiểu biết khỏi tiến độ can thiệp

Điều tra và giảm thiểu có thể tiến hành **đồng thời**. Hai chiều sau giúp tránh thiết kế sai state machine:

| Mức hiểu biết | Chưa có biện pháp đang chạy | Có biện pháp đang chạy |
|---|---|---|
| **Chưa biết nguyên nhân đáng tin cậy** | Thu thập log, trace, SLI và khoanh vùng tác động: Investigating. | Rollback an toàn, tắt feature flag, chuyển dự phòng dựa trên giả thuyết: Mitigating trong khi vẫn điều tra. |
| **Đã khoanh vùng vấn đề** | Biết dependency đang lỗi nhưng chờ cơ chế chuyển đổi an toàn: Identified. | Đã biết đường lỗi, đang thực hiện circuit breaker hoặc chuyển vùng: Mitigating và giữ thông tin đã xác định. |

Vì vậy **không được bắt buộc mọi incident phải đi qua đủ bốn trạng thái theo đúng thứ tự**. Khi cần bảo đảm một nhãn workflow tại một thời điểm, có thể lưu thêm thuộc tính độ chắc chắn và công việc đang diễn ra:

~~~yaml
workflow_state: MITIGATING
cause_status: SUSPECTED  # UNKNOWN, SUSPECTED, LOCALIZED, CONFIRMED
current_hypothesis: 'Nhánh định tuyến mới gây timeout'
active_action: 'Tắt feature flag checkout-routing-v2'
action_effect: NOT_YET_VERIFIED
~~~

Đây là **mô hình dữ liệu minh họa**. Nó cho phép báo đúng rằng đội đang hành động mà nguyên nhân vẫn mới là giả thuyết. Với công cụ chỉ có trạng thái công khai Investigating, Identified, Monitoring và Resolved, nội dung cập nhật vẫn có thể viết “đang áp dụng biện pháp giảm thiểu” mà không cần tạo trạng thái mới.

## 3. Investigating: đang điều tra

### 3.1. Điều kiện vào

Dùng Investigating khi nhận được alert, ticket khách hàng hoặc quan sát bất thường đủ để cần điều tra, nhưng **chưa có kết luận tin cậy về bản chất và đường gây lỗi**. Đây cũng có thể là trạng thái ngay sau khi công bố incident.

Ví dụ: tỷ lệ thanh toán thất bại từ mức nền 0,2% tăng lên 18%; chưa rõ là lỗi ứng dụng, cổng thanh toán hay dữ liệu đầu vào. IC có thể công bố SEV2 và huy động đội trực ngay, dù chưa biết root cause.

Không nên đợi xác định nguyên nhân mới tổ chức Incident Command. Nếu ảnh hưởng nghiêm trọng, việc phân vai và truyền thông cần bắt đầu song song với điều tra.

### 3.2. Những việc phải làm

| Công việc | Bằng chứng và đầu ra |
|---|---|
| Xác thực ảnh hưởng | Tỷ lệ lỗi, độ trễ, luồng người dùng không hoàn thành, phản ánh hỗ trợ; phân biệt false positive. |
| Khoanh vùng | Dịch vụ, vùng, tenant, phiên bản và nghiệp vụ nào chịu tác động; mốc bắt đầu ước lượng. |
| Phân cấp | Mức nghiêm trọng tạm thời dựa trên ảnh hưởng, rủi ro dữ liệu và khả năng workaround. |
| Lập giả thuyết | Đối chiếu thay đổi gần đây, log, trace, dependency, kết quả giao dịch; gắn mức chắc chắn. |
| Điều phối | Incident ID, IC, Technical Lead, Communications Lead, kênh chính và nhịp cập nhật. |
| Đề xuất giảm thiểu | Xác định biện pháp an toàn, tiêu chí thành công, người thực hiện và đường lui. |

**Điều kiện ra:** có bằng chứng đủ để khoanh vùng vấn đề → Identified; hoặc có biện pháp giảm tác động cần triển khai ngay → Mitigating. Nếu tín hiệu không phải incident, xử lý hủy khai báo theo chính sách, ghi lý do và giữ lịch sử. Nếu ảnh hưởng tự biến mất, vẫn cần kiểm tra nghiệp vụ và độ ổn định trước khi tuyên bố phục hồi.

### 3.3. Mẫu thông báo

> **09:08 — Investigating.** Chúng tôi đang điều tra lỗi thanh toán ảnh hưởng một phần người dùng tại vùng A từ khoảng 09:02. Đội kỹ thuật đang xác minh phạm vi và kiểm tra các phụ thuộc. Chưa xác nhận nguyên nhân. Cập nhật tiếp lúc 09:20.

Không viết “database bị lỗi” khi chỉ mới thấy CPU của database tăng. Cần đánh dấu đó là **giả thuyết**, không phải kết luận đã xác minh.

## 4. Identified: đã xác định vấn đề

### 4.1. Cần xác định đến mức nào?

Định nghĩa phù hợp trong ứng phó nhanh là: **đã có bằng chứng đủ tin cậy về thành phần/đường hoặc cơ chế đang gây ảnh hưởng, để định hướng biện pháp tiếp theo**. Tiêu chuẩn cụ thể phải được ghi trong runbook của tổ chức.

| Mức kiến thức | Ví dụ | Có đủ để dùng Identified? |
|---|---|---|
| **Nghi ngờ (Suspected)** | Có deploy lúc 08:55, lỗi bắt đầu lúc 09:02. | Chưa đủ nếu chỉ có tương quan thời gian. |
| **Khoanh vùng có kiểm chứng (Localized)** | Traces và thử nghiệm cho thấy timeout tập trung ở tuyến mới tới cổng X. | Thường đủ nếu định nghĩa là “đã khoanh vùng”. |
| **Xác nhận nguyên nhân gốc (Confirmed root cause)** | Đã tái hiện điều kiện pool connection và retry gây bão hòa, loại trừ giả thuyết cạnh tranh. | Là mức sâu hơn, có thể chỉ có sau postmortem. |

Đội có thể dùng Identified mà vẫn chưa biết root cause đầy đủ, **nếu thông báo nêu đúng điều đã được khoanh vùng**. Nếu chính sách của một tổ chức yêu cầu xác nhận root cause trước khi dùng nhãn này thì phải ghi rõ, nhưng cũng phải cho phép giảm thiểu sớm khi an toàn.

### 4.2. Điều kiện chuyển sang Identified

- Bằng chứng từ **hơn một góc nhìn** phù hợp khi có thể: metric theo tuyến, trace request, log, kiểm thử có kiểm soát, dữ liệu của nhà cung cấp.
- Có khả năng mô tả **lỗi nằm ở đâu hoặc điều kiện nào gây ra ảnh hưởng**, thay vì chỉ đoán theo thời điểm deploy.
- Technical Lead/SME đánh giá mức tin cậy; IC xác nhận thông tin được dùng cho điều phối và truyền thông.
- Phần **chưa biết** được giữ rõ: ví dụ xác định cổng X đang trả timeout nhưng chưa biết nguyên nhân sâu trong hệ thống nhà cung cấp.

Trạng thái này không đòi phải có ngay giải pháp. Một dependency bên ngoài có thể đã được xác định đang hỏng nhưng tuyến dự phòng có rủi ro sai lệch dữ liệu, cần thử nghiệm thêm. Đội vẫn phải phối hợp, kiểm soát ảnh hưởng và cập nhật stakeholder; **không thể chuyển Monitoring chỉ vì đã biết lỗi ở đâu**.

### 4.3. Mẫu thông báo

> **09:16 — Identified.** Chúng tôi đã khoanh vùng các giao dịch thất bại đến đường gọi tới cổng thanh toán X. Đội kỹ thuật đang đánh giá phương án chuyển tuyến an toàn. Chưa có thời điểm khôi phục được xác nhận; cập nhật tiếp lúc 09:30.

Không nên viết “đã sửa xong” hoặc “đã xác nhận nguyên nhân gốc cuối cùng” nếu thông tin thực tế chỉ là khoanh vùng thành phần.

## 5. Mitigating: đang giảm thiểu tác động

### 5.1. Mục tiêu

Mitigating là giai đoạn thực hiện **hành động nhằm làm giảm tác động ngay bây giờ**. Nó có thể diễn ra khi nguyên nhân chỉ là giả thuyết. Các biện pháp gồm rollback, tắt feature flag, chuyển lưu lượng sang vùng dự phòng, giảm tải, circuit breaker, rate limit hoặc chế độ suy giảm có kiểm soát.

Phân biệt ba thời điểm:

| Sự kiện | Ý nghĩa | Ví dụ |
|---|---|---|
| **Planned** | Đã có kế hoạch và người thực hiện. | “Đang kiểm tra khả năng rollback mà không phá vỡ schema.” |
| **In progress** | Hành động đang chạy hoặc đang kiểm chứng kết quả. | “Đang tắt nhánh định tuyến mới tại vùng A.” |
| **Effective / mitigated** | **Tác động giảm có bằng chứng**, không chỉ thao tác thành công. | “Lỗi checkout giảm từ 18% xuống 0,5%; queue đang giảm.” |

Đừng đồng nhất **mitigation deployed** với **impact mitigated**: một lệnh rollback trả thành công chỉ cho biết rollout đã thay đổi, chưa chứng minh người dùng đã phục hồi.

### 5.2. Checklist trước khi can thiệp production

1. **Giả thuyết:** vì sao biện pháp có thể giảm ảnh hưởng?
2. **Phạm vi:** vùng, tenant, luồng nào thay đổi; nguy cơ sai lệch dữ liệu hoặc giao dịch dở dang?
3. **Người thực hiện:** ai chịu trách nhiệm kỹ thuật, ai được quyền phê duyệt, ai ghi timeline?
4. **Đường lui:** nếu biện pháp gây lỗi mới hoặc không hiệu quả thì đảo ngược thế nào?
5. **Tín hiệu thành công:** success rate, 5xx, p95 latency, backlog, các giao dịch hoàn tất và đối soát.
6. **Mốc kiểm tra:** khi nào đánh giá kết quả, khi nào phải escalate hoặc thử biện pháp tiếp?

Ví dụ một ghi chép trong kênh điều phối:

~~~text
09:20  Biện pháp: Tắt checkout-routing-v2 tại vùng A
       Giả thuyết: Nhánh v2 tạo timeout tới cổng X
       Owner: On-call checkout; IC duyệt phạm vi
       Kỳ vọng: Giảm 5xx và tăng success rate sau 5 phút
       Theo dõi: 5xx, p95, thanh toán E2E, queue lag, đối soát
       Đường lui: Hoàn nguyên flag theo runbook nếu tác động xấu hơn
09:25  Kết quả: Flag đã tắt, 5xx giảm nhưng queue còn tăng
       Quyết định: Tiếp tục Mitigating; chưa đủ điều kiện Monitoring
~~~

Nếu biện pháp không cải thiện chỉ số, IC tiếp tục Mitigating hoặc quay Investigating để đổi giả thuyết. Nếu cải thiện tỷ lệ API nhưng giao dịch treo vẫn tăng, cần xem hậu quả nghiệp vụ trước khi đổi trạng thái.

### 5.3. Có thể giảm thiểu trước khi Identified

Giả sử tỷ lệ lỗi tăng mạnh ngay sau deploy, bản cũ từng hoạt động ổn và rollback đã được kiểm tra tương thích. IC có thể cho rollback để giảm tác động **trước khi xác nhận nguyên nhân cuối**. Timeline khi đó vẫn ghi:

~~~yaml
workflow_state: MITIGATING
cause_status: SUSPECTED
mitigation: 'Rollback bản định tuyến mới'
expected_signal: 'Checkout success rate trở về ngưỡng vận hành'
~~~

Làm đúng điều này **không phải bỏ qua điều tra**: người phụ trách cần tiếp tục xác minh và lưu bằng chứng, có thể hoàn thiện root cause sau khi dịch vụ đã ổn định.

### 5.4. Mẫu thông báo

> **09:22 — Mitigating.** Đội kỹ thuật đang chuyển lưu lượng thanh toán khỏi đường định tuyến bị nghi ngờ gây timeout. Tỷ lệ lỗi tại vùng A hiện vẫn cao. Chúng tôi sẽ xác minh hiệu quả và cập nhật lúc 09:30; nguyên nhân cuối cùng chưa được xác nhận.

Tránh thông báo “vấn đề đã được xử lý” khi action còn chạy hoặc khi hiệu quả chưa đo được.

## 6. Monitoring: đang theo dõi để xác nhận phục hồi

### 6.1. Điều kiện vào

Monitoring là **quan sát chủ động sau khi ảnh hưởng đã được giảm/kiểm soát**, nhằm xác định dịch vụ có ổn định và hoàn thành đầy đủ các luồng bị tác động hay không. Có thể vào Monitoring sau biện pháp có hiệu lực, hoặc khi dịch vụ tự hết lỗi nhưng vẫn phải xác nhận.

Trước khi chuyển, cần có:

- **Tín hiệu hướng người dùng đã cải thiện**: không chỉ health check xanh mà luồng thanh toán thực tế thành công hơn, lỗi/độ trễ về mức chấp nhận.
- **Rủi ro tức thời được kiểm soát**: không còn lan lỗi hoặc dữ liệu bị phá hỏng ngoài kế hoạch.
- **Tác động tồn đọng được đánh giá**: queue lag, retry, dead-letter, giao dịch treo, sai lệch dữ liệu có chủ sở hữu và cách xử lý; không che giấu vấn đề còn vi phạm điều kiện dịch vụ.
- **Kế hoạch theo dõi**: chỉ số, phạm vi, cửa sổ ổn định, người theo dõi, thời điểm quyết định lại và hành động khi tái phát.

Để tránh hiểu nhầm, cần phân biệt **còn việc xử lý hậu quả** với **còn tác động cần điều phối khẩn cấp**. Nếu vẫn nhiều khách hàng không thanh toán được hoặc đối soát cho thấy dữ liệu sai tiếp tục lan rộng, thường chưa thể coi là chỉ Monitoring. Nếu hậu quả còn lại đã được khoanh vùng, không gây tác động khẩn cấp và có kế hoạch xử lý rõ, đội có thể tiếp tục xác minh phục hồi tùy tiêu chí đã đặt.

### 6.2. Kiểm tra những gì?

| Nhóm tín hiệu | Ví dụ | Vai trò |
|---|---|---|
| **Người dùng** | Tỷ lệ checkout thành công, 5xx, timeout, p95/p99. | Xác minh trải nghiệm dịch vụ chính. |
| **Phạm vi bị ảnh hưởng** | Vùng, tenant, phương thức thanh toán, phiên bản ứng dụng. | Không bỏ sót nhóm ít lưu lượng. |
| **Kiểm tra đầu-cuối** | Synthetic transaction, đối soát đơn và kết quả thanh toán. | Phát hiện lỗi nghiệp vụ khi API vẫn trả 200. |
| **Hệ thống xử lý nền** | Queue lag, retry rate, số dead-letter và backlog. | Xác nhận hậu quả bất đồng bộ không còn mất kiểm soát. |
| **Dữ liệu** | Giao dịch trùng, trạng thái đơn sai, đối soát mất cân bằng. | Tránh công bố phục hồi khi dữ liệu chưa đúng. |
| **Độ ổn định** | Lỗi theo thời gian, alert tái phát, phụ thuộc, circuit breaker. | Phát hiện biện pháp chỉ có hiệu quả ngắn hạn. |

**Cửa sổ ổn định** phải phù hợp dịch vụ. Ví dụ 15–20 phút liên tục có thể phù hợp hệ thống checkout tải cao, nhưng hệ thống batch chạy mỗi giờ cần ít nhất một chu kỳ đại diện hoặc bằng chứng chủ động khác. Đây là ví dụ dạy học, không phải ngưỡng mặc định.

### 6.3. Điều kiện ra

- **Monitoring → Resolved:** đã xác minh SLI, trải nghiệm, dữ liệu, phạm vi và độ ổn định theo tiêu chí runbook; Technical Lead và các bên liên quan xác nhận, IC ra quyết định.
- **Monitoring → Mitigating:** lỗi tái phát hoặc còn biết cách ứng phó và cần can thiệp tiếp.
- **Monitoring → Investigating:** xuất hiện lỗi mới hoặc bằng chứng trước đây bị bác bỏ, phải mở lại điều tra.
- **Tiếp tục Monitoring:** chưa đủ mẫu, thiếu một chu kỳ nghiệp vụ hoặc còn phần cần theo dõi nhưng không phát sinh tác động vượt ngưỡng; phải có owner và mốc kiểm tra lại.

Nếu monitoring thất bại, không được “cộng dồn” những phút ổn định trước đó với sau khi tái phát khi runbook đòi **thời gian liên tục**. Cần ghi rõ lần tái phát, hành động ứng phó, và bắt đầu lại cửa sổ từ thời điểm hợp lệ.

### 6.4. Mẫu thông báo

> **09:36 — Monitoring.** Tỷ lệ thanh toán thất bại tại vùng A đã giảm về dải vận hành chấp nhận được sau khi chuyển lưu lượng. Chúng tôi đang xác minh giao dịch đầu-cuối và xử lý tác vụ tồn đọng, đồng thời theo dõi dấu hiệu tái phát. Chưa tuyên bố phục hồi hoàn toàn; cập nhật tiếp lúc 09:50.

Không gọi “Monitoring” là “đã sửa xong” nếu vẫn cần đánh giá rủi ro và bằng chứng phục hồi.

## 7. Vòng chuyển trạng thái có thể rẽ nhánh và lặp

Sơ đồ dưới đây là **mô hình tham khảo** cho quy trình nội bộ có cả bốn trạng thái:

~~~mermaid
flowchart TD
    A["Phát hiện / công bố incident"] --> B["INVESTIGATING"]
    B -->|"Khoanh vùng lỗi có bằng chứng"| C["IDENTIFIED"]
    B -->|"Giảm thiểu sớm dựa trên giả thuyết an toàn"| D["MITIGATING"]
    C -->|"Bắt đầu can thiệp"| D
    C -->|"Lỗi tự hết và có bằng chứng kiểm soát"| E["MONITORING"]
    D -->|"Hiệu quả đã kiểm chứng, có kế hoạch quan sát"| E
    D -->|"Giả thuyết sai hoặc biện pháp thất bại"| B
    E -->|"Tái phát và đã biết cách ứng phó"| D
    E -->|"Tín hiệu mới, phải điều tra lại"| B
    E -->|"Đủ bằng chứng phục hồi"| F["RESOLVED"]
    F -->|"Đã truyền thông và bàn giao"| G["CLOSED"]
~~~

Sơ đồ không bắt buộc mọi incident phải đi hết đường Investigating → Identified → Mitigating → Monitoring. Phần kỹ thuật có thể tìm ra nguyên nhân ngay khi đã Monitoring; thay vì đưa trạng thái điều phối quay về Identified, hãy cập nhật **cause_status** và timeline. Khi quy trình status page không có nhãn Mitigating, nội dung cập nhật có thể nói hành động đang thực hiện trong khi nhãn chính vẫn Investigating hoặc Identified.

### Bảng điều kiện chuyển (transition guards)

| Chuyển trạng thái | Điều kiện tối thiểu | Quyết định và bằng chứng |
|---|---|---|
| **Investigating → Identified** | Khoanh vùng vấn đề/cơ chế lỗi theo tiêu chuẩn đã thống nhất, có nguồn dữ liệu. | Technical Lead xác minh; IC duyệt thông điệp. |
| **Investigating/Identified → Mitigating** | Có kế hoạch can thiệp, người thực hiện, rủi ro, cách đảo ngược, chỉ số đánh giá. | IC điều phối/phê duyệt theo quyền, ghi hành động. |
| **Mitigating → Monitoring** | Hành động **đã làm giảm tác động**; các vấn đề còn lại đã kiểm soát; có kế hoạch quan sát. | Technical Lead cung cấp metrics/nghiệp vụ, IC ghi mốc. |
| **Identified → Monitoring** | Lỗi tự hết hoặc phía phụ thuộc đã phục hồi, có bằng chứng thực tế. | IC khởi động kiểm tra độ ổn định, không chỉ tin thông báo vendor. |
| **Monitoring → Mitigating/Investigating** | Tái phát, tác động mới hoặc bằng chứng mâu thuẫn. | IC tiếp tục điều phối, cập nhật stakeholder và severity nếu cần. |
| **Monitoring → Resolved** | Đủ cửa sổ quan sát, SLI và luồng nghiệp vụ đạt chuẩn, backlog/dữ liệu được kiểm tra. | IC tuyên bố phục hồi trên bằng chứng xác nhận. |
| **Resolved → Closed** | Thông báo phục hồi, timeline, việc tồn đọng và postmortem được bàn giao có owner. | IC/người được ủy quyền đóng; lịch sử được giữ. |

**Guard** là điều kiện phải đúng trước khi chuyển; **trigger** là sự kiện làm phát sinh yêu cầu chuyển, còn **event log** lưu người quyết định, lý do và bằng chứng. “Rollback đã hoàn tất” chỉ là trigger để kiểm tra, chưa đủ guard cho Monitoring. “Đã có 10 phút không báo lỗi” cũng chưa đủ guard cho Resolved nếu hệ thống ít lưu lượng hoặc dữ liệu chưa đối soát.

## 8. Điều phối trách nhiệm khi trạng thái thay đổi

| Vai trò | Trách nhiệm |
|---|---|
| **Incident Commander (IC)** | Giữ bức tranh tác động, quyết định nhãn điều phối, ưu tiên phục hồi, cập nhật severity, nhịp trao đổi và điều kiện chuyển. |
| **Technical Lead** | Xác minh giả thuyết bằng log/trace/metric, lập phương án mitigation, đánh giá kết quả và điều kiện phục hồi kỹ thuật. |
| **Subject-matter experts** | Phân tích database, dependency, network, dữ liệu hoặc cổng thanh toán; cung cấp xác nhận trong phạm vi chuyên môn. |
| **Communications Lead** | Viết cập nhật đúng mức chắc chắn, theo dõi thời hạn công bố và sửa thông tin khi giả thuyết thay đổi. |
| **Scribe/timeline keeper** | Ghi timestamp, actor, lý do, hành động và kết quả; bảo đảm quyết định không chỉ tồn tại trong cuộc gọi. |

Trong nhóm nhỏ, một người có thể kiêm nhiều vai trò; phải rõ ai đang thực sự cầm trách nhiệm. Chuyển sang Monitoring **không** có nghĩa có thể kết thúc họp ngay và bỏ người theo dõi. Cần chỉ định ai đọc dashboard, khi nào quyết định lại, ai có quyền kích hoạt ứng phó khi lỗi tái phát.

### Năm câu hỏi cập nhật ngắn trong Incident Command

1. **Impact:** hiện ai bị ảnh hưởng, ở mức nào?
2. **Knowledge:** điều gì đã được xác minh, điều gì mới là giả thuyết?
3. **Action:** biện pháp nào đang chạy, ai thực hiện và khi nào đánh giá?
4. **Evidence:** tác động đã giảm chưa, backlog và dữ liệu ra sao?
5. **Communication:** nhãn chính là gì, bên nào cần biết và cập nhật tiếp lúc nào?

Ví dụ: “Có 8% checkout vùng A lỗi; mới nghi ngờ cổng X, chưa xác nhận. On-call đang chuyển lưu lượng, theo dõi 5xx và queue sau 5 phút. Giữ Mitigating và cập nhật lúc 09:30.” Thông điệp này giúp phối hợp hiệu quả hơn việc chỉ nói “chúng ta đang xử lý”.

## 9. Ví dụ xuyên suốt: lỗi thanh toán, giảm thiểu rồi tái phát

Giả định dịch vụ checkout vùng A có tỷ lệ lỗi nền 0,2%. Một thay đổi định tuyến khiến tỷ lệ lỗi lên gần 18%. Các thời điểm và ngưỡng dưới đây **chỉ nhằm minh họa**, không phải số liệu vận hành của một hệ thống cụ thể.

| Thời điểm (UTC+07:00) | Sự kiện, bằng chứng | Nhãn/ý nghĩa |
|---|---|---|
| **09:02** | Tỷ lệ giao dịch lỗi bắt đầu tăng rõ rệt. | Mốc ảnh hưởng bắt đầu (ước lượng sau điều tra). |
| **09:07** | Alert success rate được kích hoạt, on-call tiếp nhận. | Bắt đầu triage. |
| **09:09** | Đội xác nhận tác động, IC công bố SEV2 và mở kênh incident. | **Investigating**. |
| **09:13** | Lỗi tập trung ở tuyến định tuyến vừa deploy; hiện mới là giả thuyết, chưa chứng minh cơ chế. | Vẫn **Investigating** về hiểu biết nguyên nhân. |
| **09:16** | IC phê duyệt tắt flag của tuyến mới; kiểm tra tính tương thích và đường lui. | **Mitigating**, không cần qua Identified. |
| **09:20** | Flag đã tắt; 5xx giảm còn 0,6% nhưng queue xử lý đơn vẫn tăng. | Giữ **Mitigating**, chưa đủ điều kiện Monitoring. |
| **09:25** | Queue bắt đầu giảm, synthetic checkout thành công, không còn suy giảm nghiêm trọng. | **Monitoring**, bắt đầu xác minh. |
| **09:31** | Trace bổ sung chứng minh cấu hình retry trong nhánh mới làm timeout tại dependency X. | Cập nhật **cause_status=LOCALIZED**; vẫn Monitoring. |
| **09:35** | Vùng ít traffic lỗi tăng lại 5% do cấu hình failover chưa đồng nhất. | Quay **Mitigating**; thông báo tình trạng xấu đi. |
| **09:39** | Sửa cấu hình failover, kiểm tra tác động và backlog; chỉ số đủ điều kiện vào Monitoring. | **Monitoring** lần hai, đặt lại cửa sổ ổn định. |
| **09:59** | Đủ 20 phút liên tục, các vùng đã kiểm tra; đối soát và E2E thành công. | **Resolved** sau khi IC xác nhận. |
| **10:06** | Thông báo phục hồi, ghi timeline, giao postmortem và kế hoạch cải tiến. | **Closed**. |

Tại **09:16**, ưu tiên giảm tổn hại quan trọng hơn việc có nhãn “đã xác định” chính xác. Tại **09:20**, hoàn tất thao tác chưa chứng minh ảnh hưởng hết; backlog vẫn tăng nên phải tiếp tục ứng phó. Tại **09:31**, thông tin nguyên nhân được làm rõ khi đang Monitoring; nhóm cập nhật **kiến thức** mà không cần đưa workflow lùi về Identified. Tại **09:35**, tái phát khiến cửa sổ theo dõi 09:25–09:35 **không còn hợp lệ** cho một quy tắc yêu cầu 20 phút ổn định liên tục.

Ví dụ cũng phân biệt các mốc khác nhau: **phát hiện 09:07**, **công bố incident 09:09**, **bắt đầu giảm thiểu 09:16**, **vào Monitoring lần cuối 09:39**, **xác nhận phục hồi 09:59**. Không dùng một timestamp “incident started” cho tất cả sự kiện.

### Trường hợp Identified nhưng chưa thể Mitigating

Một dependency bên ngoài phát lỗi và nhà cung cấp xác nhận gián đoạn. Nhóm có bằng chứng tốt để dùng **Identified**, nhưng failover chưa an toàn vì hai vùng có dữ liệu chưa đồng bộ. IC phải tiếp tục đánh giá rủi ro và phối hợp nhà cung cấp. Chỉ khi có cách giảm ảnh hưởng được phê duyệt mới chuyển **Mitigating**; khi hiệu quả đã được xác minh mới chuyển **Monitoring**. **Biết lỗi ở đâu không có nghĩa tác động đã giảm**.

## 10. Truyền thông cho stakeholder và khách hàng

Mỗi cập nhật cần có: **ảnh hưởng hiện tại, sự thật đã biết, điều chưa chắc chắn, hành động đang diễn ra và thời điểm cập nhật tiếp theo**. Cách diễn đạt phải tương ứng với bằng chứng.

| Nhãn | Nên nói | Tránh nói |
|---|---|---|
| **Investigating** | “Đang kiểm tra lỗi checkout vùng A; chưa xác nhận nguyên nhân; cập nhật sau 15 phút.” | “Lỗi do database” khi mới nghi ngờ. |
| **Identified** | “Đã khoanh vùng lỗi đến tuyến gọi cổng X; đang đánh giá phương án khôi phục.” | “Đã sửa xong” hoặc “xác định đầy đủ root cause” khi chưa có bằng chứng. |
| **Mitigating** | “Đang chuyển lưu lượng, sẽ đánh giá tỷ lệ thành công và backlog sau khi thay đổi.” | “Người dùng đã hoạt động bình thường” khi biện pháp còn chạy. |
| **Monitoring** | “Tỷ lệ lỗi đã giảm, đang theo dõi độ ổn định và xác minh giao dịch còn tồn.” | “Sự cố kết thúc” trước khi đạt guard Resolved. |

Khi lỗi tái phát giữa Monitoring, **cần cập nhật rõ rằng tình hình xấu đi** theo chính sách nhịp truyền thông, không giữ thông báo tích cực cũ. Nếu đưa ra ETA, phải chỉ rõ là **ước lượng** và có thể thay đổi.

Trạng thái trên status page là **thông tin cho người đọc**, còn trạng thái nội bộ quản lý điều phối và trách nhiệm. Chúng có thể khác tên và số lượng. Ví dụ hệ thống công khai chỉ có Investigating, Identified, Monitoring, Resolved; Communications Lead có thể ghi “đang áp dụng mitigation” trong phần mô tả mà không thay đổi bộ trạng thái công khai.

## 11. Ghi timeline, dữ liệu và bằng chứng chuyển trạng thái

Chỉ lưu trường trạng thái hiện tại sẽ làm mất lịch sử khi incident chuyển qua lại. Để phục vụ postmortem và phân tích KPI, nên lưu **sự kiện chuyển trạng thái**, trạng thái nguyên nhân, hành động và các mốc thời gian.

~~~yaml
incident_id: INC-2026-042
service: checkout
severity: SEV2
workflow_state: MONITORING
cause_status: LOCALIZED
cause_confidence: medium
cause_summary: 'Nhánh định tuyến mới gây timeout tới cổng X'

impact_started_at: '2026-12-01T09:02:00+07:00'
detected_at: '2026-12-01T09:07:00+07:00'
declared_at: '2026-12-01T09:09:00+07:00'
mitigation_started_at: '2026-12-01T09:16:00+07:00'
first_mitigation_effect_at: '2026-12-01T09:25:00+07:00'
latest_monitoring_started_at: '2026-12-01T09:39:00+07:00'
recovered_at: '2026-12-01T09:59:00+07:00'

monitoring_owner: 'On-call checkout'
recovery_criteria:
  - 'SLI về ngưỡng chấp nhận'
  - 'Checkout E2E thành công trên các vùng bị ảnh hưởng'
  - 'Queue, retry và dữ liệu đã được kiểm tra'
  - 'Không tái phát trong cửa sổ ổn định theo runbook'
~~~

Schema này là **ví dụ học tập**, không phải cấu hình mặc định của công cụ quản lý incident. Tách **first_mitigation_effect_at** khỏi **recovered_at** vì ảnh hưởng có thể giảm rồi tái phát. Trường **latest_monitoring_started_at** chỉ chứa lần vào Monitoring cuối; mọi lần trước phải nằm trong event log.

Một event chuyển trạng thái:

~~~yaml
event_type: state_transition
incident_id: INC-2026-042
from_state: MITIGATING
to_state: MONITORING
effective_at: '2026-12-01T09:39:00+07:00'
recorded_at: '2026-12-01T09:39:08+07:00'
actor: 'Incident Commander'
reason: 'Tỷ lệ checkout lỗi giảm; backlog được kiểm soát'
evidence:
  - 'Dashboard SLI theo vùng và biểu đồ queue lag'
  - 'Kết quả kiểm tra giao dịch đầu-cuối'
next_review_at: '2026-12-01T09:49:00+07:00'
~~~

Sử dụng timestamp có **ngày và múi giờ rõ ràng**. **effective_at** là lúc quyết định có hiệu lực; **recorded_at** là lúc công cụ ghi nhận, có thể trễ khi mạng hoặc nền tảng quản lý incident lỗi. Mỗi thay đổi nên có **người ra quyết định, lý do, bằng chứng và trạng thái trước/sau**, không ghi đè lịch sử cũ.

### Tự động hóa với điều kiện chặn (guards)

~~~text
request_transition(MONITORING):
    require current_state in [MITIGATING, IDENTIFIED, INVESTIGATING]
    require impact_controlled_with_evidence()
    require no_unmanaged_critical_customer_impact()
    require monitoring_owner_assigned()
    require checks_and_observation_window_defined()
    append_transition_event(actor, reason, evidence, timestamp)
    notify_communications_lead()

request_transition(RESOLVED):
    require current_state == MONITORING
    require stable_observation_window_completed()
    require affected_user_journeys_verified()
    require backlog_and_data_checked()
    require required_approvals_recorded()
    record_recovery_event()
~~~

Đây chỉ là **pseudocode mô tả chính sách**. Hệ thống triển khai cần xử lý webhook gửi trùng bằng event ID/idempotency key; đồng thời tránh hai người ghi đè trạng thái bằng version hoặc cập nhật nguyên tử. Các guard đo tự động không được tự suy ra đã phục hồi từ một alert tắt: nếu dữ liệu chưa đủ, trả về **“chưa đủ bằng chứng”** để đội xác minh.

## 12. Các tình huống thường bị nhầm

| Nhận định sai | Vì sao sai | Phản ứng phù hợp |
|---|---|---|
| “Identified nghĩa là root cause đã chắc chắn.” | Có thể mới khoanh vùng thành phần/cơ chế lỗi. | Ghi mức độ chắc chắn và điều gì chưa biết. |
| “Chưa Identified thì không rollback.” | Có thể có biện pháp đảo ngược an toàn dựa trên giả thuyết mạnh. | Cho phép Mitigating song song với điều tra. |
| “Đã tắt flag xong thì chuyển Monitoring.” | Hoàn tất hành động không chứng minh hiệu quả. | Kiểm tra SLI, nghiệp vụ, dữ liệu và backlog. |
| “Monitoring là không cần ai trực.” | Đây là giai đoạn cần xác minh và phát hiện tái phát. | Chỉ định owner, chỉ số, cửa sổ, mốc cập nhật. |
| “Một vùng khỏe thì toàn incident đã Resolved.” | Vùng/tenant khác có thể vẫn lỗi. | Xác minh toàn phạm vi từng bị ảnh hưởng. |
| “Tái phát khi Monitoring vẫn giữ nhãn đó.” | Tín hiệu rủi ro đã thay đổi, cần hành động khẩn cấp trở lại. | Quay Mitigating/Investigating và thông báo. |
| “Root cause tìm ra sau khi đóng thì phải sửa lại timeline cho đủ thứ tự.” | Sự kiện kỹ thuật được xác định sau đó là việc bình thường. | Ghi sự kiện bổ sung/hậu kiểm có thời gian riêng; giữ timeline gốc. |

### Liên hệ postmortem không đổ lỗi

Khi phân tích quyết định đổi nhãn, đừng hỏi “tại sao người trực không biết sớm hơn?” như một cáo buộc. Hãy hỏi: **“Ở thời điểm ấy, người trực có dữ liệu gì, runbook hướng dẫn ra sao, ai có quyền quyết định, tín hiệu nào chứng minh tác động giảm và vì sao thời điểm đổi trạng thái hợp lý hoặc chưa hợp lý?”**

Ví dụ postmortem phát hiện đội chuyển Monitoring quá sớm vì dashboard chỉ đo lỗi HTTP mà thiếu backlog xử lý đơn. Hành động cải tiến nên là bổ sung SLI nghiệp vụ, kiểm tra queue trước khi Monitoring, cập nhật runbook và diễn tập ca lỗi bất đồng bộ; có **owner và thời hạn rõ ràng**.

## 13. Checklist nhanh cho người trực và Incident Commander

- [ ] Nếu đang **Investigating**: đã xác minh tác động, phân cấp tạm thời, ghi giả thuyết và phân công người điều tra chưa?
- [ ] Nếu dùng **Identified**: có bằng chứng khoanh vùng đủ mạnh? Thông báo có phân biệt nguyên nhân đã xác minh với root cause chưa biết không?
- [ ] Nếu đang **Mitigating**: action nào, owner nào, rủi ro nào, cách đảo ngược nào và chỉ số hiệu quả là gì?
- [ ] Nếu muốn chuyển **Monitoring**: tác động thật đã giảm, backlog/dữ liệu không còn mất kiểm soát, có kế hoạch và người theo dõi chưa?
- [ ] Nếu muốn chuyển **Resolved**: đã đạt cửa sổ ổn định, kiểm tra toàn bộ luồng nghiệp vụ/vùng chịu tác động và có xác nhận cần thiết chưa?
- [ ] Nếu lỗi tái phát: đã kích hoạt lại ứng phó, đặt lại cửa sổ và sửa thông báo trước đó chưa?
- [ ] Ở mọi trạng thái: severity có phản ánh tác động hiện tại? Timeline có actor, thời gian, bằng chứng và mốc cập nhật tiếp?

## 14. Bài tập tự kiểm tra có đáp án

**Tình huống A.** Alert checkout tăng 5xx. Chưa xác định root cause, nhưng có thể tắt feature flag an toàn và kiểm tra kết quả. IC quyết định thực hiện. Nếu workflow nội bộ có đủ bốn nhãn, nên dùng nhãn nào?

**Đáp án:** **Mitigating**, vì biện pháp giảm tác động đang được thực hiện. Ghi nguyên nhân là **SUSPECTED**, hành động, rủi ro và chỉ số kiểm chứng. Không đòi phải qua Identified nếu chưa có chứng cứ khoanh vùng đủ mạnh.

**Tình huống B.** Trace và thông báo nhà cung cấp chứng minh cổng X đang lỗi. Không có tuyến dự phòng an toàn; đội vẫn phải đợi nhà cung cấp khôi phục. Có thể dùng Monitoring không?

**Đáp án:** **Chưa.** Có thể dùng **Identified** để thể hiện đã khoanh vùng nguồn lỗi, đồng thời tiếp tục điều phối ứng phó. Monitoring đòi tác động đã giảm/được kiểm soát có bằng chứng.

**Tình huống C.** Rollback xong, HTTP 5xx về bình thường nhưng hệ thống gửi biên nhận có backlog tăng khiến người dùng không nhận được xác nhận. Chuyển Monitoring hoặc Resolved luôn được không?

**Đáp án:** **Không tự động.** Nếu tác động nghiệp vụ còn nghiêm trọng hoặc queue chưa được kiểm soát, giữ ứng phó và tiếp tục giảm thiểu. Chỉ chuyển Monitoring khi đủ tiêu chí tác động được kiểm soát; Resolved cần xác nhận hồi phục đầy đủ.

**Tình huống D.** Monitoring đã ổn định 12 phút trong cửa sổ yêu cầu 20 phút thì lỗi tái phát; biện pháp mới đưa hệ thống về ổn định lúc 14:40. Có được cộng 12 phút cũ và 8 phút mới rồi Resolved lúc 14:48?

**Đáp án:** **Không**, nếu guard quy định 20 phút **liên tục không tái phát**. Cần ghi lỗi tái phát, chuyển về ứng phó và bắt đầu lại cửa sổ từ 14:40; có thể xem xét Resolved từ 15:00 khi đủ thời gian và các kiểm tra nghiệp vụ đạt.

**Điểm cần nhớ:** **Investigating = đang tìm hiểu; Identified = đã khoanh vùng có bằng chứng; Mitigating = đang giảm tác động; Monitoring = đang xác minh ổn định sau cải thiện.** Đây là các mốc phục vụ điều phối và truyền thông, không phải chứng nhận sửa xong nguyên nhân gốc. Chỉ sau khi có đủ bằng chứng phục hồi, IC mới được xác nhận **Resolved**; sau đó mới đóng điều phối và bàn giao postmortem, runbook và hành động cải tiến.
