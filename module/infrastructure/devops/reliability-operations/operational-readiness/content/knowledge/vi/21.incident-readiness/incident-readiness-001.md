# Thống nhất cách phân loại và công bố mức nghiêm trọng

Khi một dịch vụ gặp sự cố, các đội có thể nhìn cùng một hiện tượng nhưng đánh giá khác nhau. Đội ứng dụng thấy một số request lỗi; đội hỗ trợ nhận được nhiều phản ánh; đội dữ liệu phát hiện backlog; bộ phận kinh doanh lo ngại giao dịch bị ảnh hưởng. Nếu mỗi nhóm tự dùng một thang mức độ khác nhau, việc điều phối nguồn lực và thông báo cho người liên quan sẽ chậm, thiếu nhất quán hoặc gây hoang mang.

**Phân loại mức nghiêm trọng (severity classification)** là quá trình đánh giá mức tác động và tính cấp bách của một incident theo tiêu chí chung. **Công bố mức nghiêm trọng** là việc truyền đạt mức đã được xác định cùng phạm vi ảnh hưởng, trạng thái, hành động và thời điểm cập nhật cho đúng đối tượng. Hai việc này cần một quy trình thống nhất để người phát hiện, người chỉ huy incident, đội kỹ thuật, bộ phận hỗ trợ và người phụ trách truyền thông hiểu cùng một mức độ.

Trong module DevOps Reliability Operations, severity giúp quyết định cách huy động người, thứ tự xử lý, nhịp cập nhật và mức tham gia của lãnh đạo hoặc đối tác. Nó cũng là đầu vào cho incident response, escalation, status communication và Operational Readiness Review (ORR). Mức severity phải dựa trên tác động quan sát được và rủi ro có cơ sở, được đánh giá lại khi có thông tin mới. Thông báo cần chính xác, dễ hiểu, có thời điểm và hành động tiếp theo, tránh suy đoán nguyên nhân hoặc hứa thời gian khôi phục khi chưa có bằng chứng.

## 1. Phân biệt incident, severity và priority

Trước khi phân loại, cần thống nhất những khái niệm được dùng trong quy trình.

- **Incident:** sự kiện hoặc chuỗi sự kiện làm gián đoạn, suy giảm hoặc đe dọa chất lượng dịch vụ, dữ liệu, bảo mật hay hoạt động nghiệp vụ.
- **Severity:** mức nghiêm trọng thể hiện mức tác động và tính cấp bách của incident đối với người dùng, dữ liệu, dịch vụ và tổ chức.
- **Priority:** thứ tự ưu tiên xử lý một công việc so với các công việc khác, dựa trên severity, deadline, nguồn lực và quyết định quản lý.
- **Impact:** hậu quả thực tế hoặc có căn cứ dự kiến của incident.
- **Urgency:** tốc độ cần hành động để ngăn tác động tiếp tục tăng hoặc để đáp ứng nghĩa vụ.
- **Status:** trạng thái tiến triển như investigating, identified, mitigating, monitoring hoặc resolved.
- **Escalation:** chuyển hoặc mở rộng trách nhiệm xử lý tới cấp chuyên môn, quản lý hay đối tác phù hợp.

Severity và priority có liên quan nhưng không đồng nghĩa. Một incident SEV-1 thường có priority cao, nhưng một task bảo trì có deadline pháp lý gần cũng có thể được ưu tiên cao dù không phải incident. Ngược lại, một incident có mức severity thấp vẫn cần xử lý theo cam kết và lịch trực.

Không nên dùng priority của ticket để thay thế severity của incident. Incident record cần có trường severity riêng, còn từng action item có thể có priority và owner riêng.

## 2. Xác định tiêu chí tác động

Một thang severity có ý nghĩa khi các đội đánh giá cùng những chiều tác động. Không nên chỉ dựa vào số lượng ticket, CPU, số request lỗi hoặc cảm nhận của người báo cáo.

### Các chiều tác động cần xem xét

| Chiều tác động | Câu hỏi đánh giá | Ví dụ |
|---|---|---|
| Người dùng | Bao nhiêu người hoặc tenant bị ảnh hưởng? Có nhóm quan trọng nào bị ảnh hưởng không? | Toàn bộ người dùng không đăng nhập được; một tenant lớn không thể tạo đơn |
| Hành trình nghiệp vụ | Chức năng cốt lõi nào bị gián đoạn? Có workaround không? | Không thể thanh toán; báo cáo chậm nhưng vẫn có thể chạy lại |
| Availability và latency | Tỷ lệ lỗi, thời gian phản hồi và thời lượng suy giảm ra sao? | Tỷ lệ checkout thất bại tăng mạnh; p99 vượt SLO |
| Dữ liệu | Có mất, sai, trùng, lộ hoặc không nhất quán dữ liệu không? | Giao dịch bị ghi nhận hai lần; dữ liệu khách hàng bị truy cập trái phép |
| Bảo mật và quyền riêng tư | Có dấu hiệu xâm nhập, lộ credential hoặc truy cập trái phép không? | Token bị lộ; dữ liệu tenant có thể bị xem chéo |
| Phạm vi hệ thống | Một service, nhiều service, region hay toàn nền tảng bị ảnh hưởng? | Một zone mất kết nối; shared identity provider gián đoạn |
| Thời gian | Tác động kéo dài bao lâu, có tăng nhanh không? | Queue age tăng liên tục và sắp vượt deadline |
| Khả năng phục hồi | Có thể rollback, failover hoặc dùng workaround an toàn không? | Không có bản sao dữ liệu có thể khôi phục trong RTO |
| Nghĩa vụ | Có ảnh hưởng đến hợp đồng, quy định hoặc nghĩa vụ báo cáo không? | Không thể xử lý giao dịch trong cửa sổ cam kết |
| Tác động dây chuyền | Incident có thể lan sang dependency hoặc dịch vụ khác không? | Một queue chung làm chậm nhiều consumer |

### Đo phạm vi người dùng

Khi có thể, dùng số liệu có nguồn và thời điểm:

- Số user/tenant bị ảnh hưởng.
- Tỷ lệ request hoặc giao dịch bị lỗi.
- Số region/zone hoặc customer segment liên quan.
- Số giao dịch đang pending, failed hoặc ở trạng thái không xác định.
- Tỷ lệ chức năng cốt lõi không thể sử dụng.

Số tuyệt đối cần được đặt trong ngữ cảnh. 500 người dùng trong một hệ thống nội bộ có thể là toàn bộ nhân sự vận hành; 500 người trong một dịch vụ hàng chục triệu người dùng có thể là một tỷ lệ nhỏ. Một tenant chiếm phần lớn doanh thu hoặc vận hành một quy trình trọng yếu cũng có thể làm mức ảnh hưởng cao dù số lượng tenant thấp.

### Workaround và degraded mode

Cần đánh giá người dùng có thể tiếp tục công việc theo cách an toàn hay không:

- Workaround có sẵn và đã được kiểm chứng không?
- Workaround có làm tăng rủi ro mất hoặc sai dữ liệu không?
- Người dùng có phải thao tác thủ công không?
- Có giới hạn số lượng hoặc thời gian sử dụng workaround không?
- Ai chịu trách nhiệm hướng dẫn và đối soát sau đó?

Không coi một workaround rủi ro cao hoặc chỉ tồn tại trên lý thuyết là biện pháp giảm severity. Nếu người dùng phải lặp lại giao dịch và có nguy cơ bị tính tiền trùng, workaround đó không thể được xem là an toàn.

## 3. Đánh giá impact và urgency riêng biệt

Một sự cố có impact lớn nhưng đang được cô lập có thể cần phản ứng khác với sự cố có impact nhỏ nhưng đang lan rộng nhanh. Tách impact và urgency giúp đội hiểu vì sao một incident được xếp mức cụ thể.

### Impact

Impact mô tả mức độ thiệt hại hoặc suy giảm:

- Mức độ quan trọng của hành trình bị ảnh hưởng.
- Số người dùng, tenant hoặc giao dịch.
- Dữ liệu bị mất, sai hoặc lộ.
- Phạm vi hệ thống và dependency.
- Nghĩa vụ pháp lý, hợp đồng và tài chính.
- Tác động đến an toàn hoặc hoạt động trọng yếu.

### Urgency

Urgency mô tả thời gian còn lại để hành động:

- Tác động đang tăng hay ổn định?
- Có nguy cơ vượt SLO, RTO, RPO hoặc deadline nghiệp vụ không?
- Có thể mất dữ liệu nếu không can thiệp sớm không?
- Có credential hoặc lỗ hổng đang bị khai thác không?
- Có workaround tạm thời và nó còn hiệu lực bao lâu?
- Có cửa sổ phục hồi hoặc maintenance window giới hạn không?

### Ví dụ ma trận impact/urgency

| Impact | Urgency | Hướng xử lý |
|---|---|---|
| Cao | Cao | Kích hoạt incident response khẩn cấp, chỉ định incident commander và huy động đội liên quan |
| Cao | Thấp hơn | Duy trì điều phối cấp cao, giảm nguy cơ và lập kế hoạch xử lý có thời hạn |
| Thấp hơn | Cao | Giao đội phù hợp xử lý nhanh trước khi tác động mở rộng |
| Thấp | Thấp | Theo dõi, xử lý theo quy trình thông thường hoặc tạo problem/change record |

Ma trận này hỗ trợ thảo luận; severity cuối cùng cần theo rubric thống nhất của tổ chức. Một sự cố bảo mật hoặc dữ liệu có thể yêu cầu kích hoạt quy trình chuyên biệt dù số người dùng bị ảnh hưởng chưa xác định.

## 4. Thiết kế thang severity chung

Tổ chức cần một thang mức đơn giản, có tiêu chí đủ rõ để các đội áp dụng. Tên mức có thể là SEV-0 đến SEV-3, Critical/High/Medium/Low hoặc P1 đến P4. Không có một bộ tên bắt buộc áp dụng cho mọi tổ chức. Điều quan trọng là định nghĩa, phạm vi và hành động tương ứng được công bố và dùng nhất quán.

Bảng dưới đây là rubric minh họa cho bốn mức. Tổ chức cần hiệu chỉnh ngưỡng theo criticality, quy mô, SLO, nghĩa vụ và khả năng trực.

| Mức | Mô tả tác động | Ví dụ điển hình | Điều phối |
|---|---|---|---|
| **SEV-1 Critical** | Dịch vụ hoặc hành trình trọng yếu ngừng hoạt động trên diện rộng; có mất/sai/lộ dữ liệu nghiêm trọng; hoặc nguy cơ an toàn/nghĩa vụ cấp bách | Không thể đăng nhập hoặc thanh toán trên nhiều region; nghi ngờ truy cập trái phép dữ liệu nhạy cảm; mất dữ liệu giao dịch | Incident commander ngay lập tức; huy động đội chuyên môn; cập nhật nội bộ thường xuyên và truyền thông bên ngoài theo policy |
| **SEV-2 High** | Chức năng quan trọng suy giảm đáng kể, nhiều người dùng/tenant bị ảnh hưởng hoặc workaround hạn chế; nguy cơ vi phạm SLO/deadline cao | Checkout lỗi ở một region lớn; queue xử lý đơn vượt deadline; một dependency trọng yếu mất khả năng phục vụ nhưng còn fallback hạn chế | Incident lead/owner điều phối; mở rộng chuyên gia; cập nhật theo nhịp severity |
| **SEV-3 Moderate** | Tác động giới hạn, một nhóm người dùng hoặc chức năng phụ bị ảnh hưởng; workaround an toàn tồn tại; chưa có dấu hiệu lan rộng | Một báo cáo định kỳ chậm; một integration phụ lỗi với retry thành công; một nhóm nhỏ gặp lỗi có workaround | Service team xử lý theo incident workflow; cập nhật người liên quan theo mốc |
| **SEV-4 Low** | Tác động nhỏ hoặc suy giảm không đáng kể; không ảnh hưởng hành trình cốt lõi; chưa cần điều phối incident quy mô lớn | Một cảnh báo đơn lẻ tự phục hồi; lỗi hiển thị không chặn thao tác; vấn đề chỉ ảnh hưởng môi trường không production | Theo dõi hoặc xử lý theo quy trình hỗ trợ/problem thông thường |

### Tiêu chí nâng mức tự động hoặc bắt buộc

Một số điều kiện nên kích hoạt đánh giá SEV-1 hoặc quy trình chuyên biệt ngay, bất kể số lượng người dùng:

- Có bằng chứng hoặc nghi ngờ đáng tin cậy về lộ dữ liệu nhạy cảm.
- Có truy cập trái phép, compromise credential hoặc hành vi phá hoại.
- Có mất hoặc sai dữ liệu giao dịch không thể đối soát an toàn.
- Dịch vụ hỗ trợ hoạt động an toàn hoặc nghĩa vụ trọng yếu bị ngừng.
- Có nguy cơ lan rộng nhanh qua shared dependency.
- Khả năng phục hồi trong RTO/RPO không còn được bảo đảm.

Đối với security incident, privacy incident hoặc safety event, phải kích hoạt security/privacy/legal escalation theo policy. Severity vận hành không thay thế phân loại sự cố bảo mật hay nghĩa vụ báo cáo pháp lý.

### Tiêu chí không nên dùng độc lập

Không nên quyết định severity chỉ dựa trên:

- CPU hoặc memory vượt một ngưỡng.
- Số lượng alert.
- Số ticket được tạo.
- Chức danh người báo cáo.
- Thời gian một engineer đã làm việc.
- Một request lỗi đơn lẻ không có tác động lan rộng.
- Một dashboard không có dữ liệu mà chưa kiểm tra telemetry.

Những tín hiệu này có thể là bằng chứng đầu vào nhưng cần gắn với tác động hoặc rủi ro thực tế.

## 5. Phân loại ban đầu khi thông tin còn thiếu

Ở đầu incident, đội thường chưa biết đầy đủ số người dùng, nguyên nhân hay phạm vi. Không nên chờ mọi thông tin được xác nhận mới gán severity.

### Nguyên tắc phân loại ban đầu

1. Dựa trên bằng chứng hiện có và giả định có thể giải thích.
2. Chọn mức đủ để huy động người và bảo vệ người dùng.
3. Ghi rõ điều gì đã biết, điều gì chưa biết và cách xác minh.
4. Đặt thời điểm đánh giá lại.
5. Nâng hoặc hạ mức khi dữ liệu mới thay đổi nhận định.
6. Không hạ severity chỉ vì chưa tìm được nguyên nhân.

Nếu có dấu hiệu rủi ro nghiêm trọng nhưng phạm vi chưa rõ, có thể tạm xếp mức cao hơn trong thời gian xác minh. Việc nâng tạm thời cần có lý do và thời điểm review, tránh để mức tạm trở thành trạng thái không được xem xét.

### Confidence level

Có thể ghi độ tin cậy của đánh giá:

- **Confirmed:** tác động được xác nhận bằng telemetry, log, transaction record hoặc báo cáo đã kiểm chứng.
- **Likely:** có nhiều tín hiệu nhất quán nhưng còn một phần chưa xác minh.
- **Suspected:** có dấu hiệu cần điều tra nhưng chưa đủ để kết luận.
- **Unknown:** chưa đủ dữ liệu để đánh giá.

Confidence không phải severity. Một incident có severity cao và confidence thấp vẫn có thể cần điều phối khẩn cấp nếu rủi ro tiềm tàng lớn.

### Ghi giả định

Incident record nên ghi rõ:

- Nguồn bằng chứng.
- Thời điểm quan sát.
- Phạm vi đã xác nhận.
- Phạm vi đang điều tra.
- Giả định dùng để phân loại.
- Người đưa ra đánh giá.
- Thời điểm review tiếp theo.

Điều này giúp người tiếp nhận ca trực hiểu vì sao mức severity được chọn và dữ liệu nào cần cập nhật.

## 6. Ai có quyền xác định và thay đổi severity?

Một quy trình cần có người chịu trách nhiệm cuối cùng cho quyết định severity. Nếu không, các đội có thể tranh luận kéo dài hoặc tự thay đổi mức mà không thông báo.

### Vai trò

| Vai trò | Trách nhiệm |
|---|---|
| Reporter / first responder | Ghi nhận triệu chứng, thời điểm, nguồn phát hiện và tác động ban đầu |
| Incident commander (IC) | Điều phối incident, xác nhận severity, phân công và quyết định nhịp cập nhật |
| Technical lead | Đánh giá phạm vi kỹ thuật, giả thuyết, mitigation và recovery |
| Service owner | Cung cấp criticality, business impact và quyết định liên quan đến dịch vụ |
| Communications lead | Chuẩn bị thông tin cho người dùng, khách hàng và stakeholder theo policy |
| Security/privacy lead | Đánh giá security/privacy impact và nghĩa vụ escalation |
| Business owner | Đánh giá tác động nghiệp vụ, workaround và chấp nhận rủi ro |
| Executive sponsor | Tham gia khi incident vượt ngưỡng ảnh hưởng hoặc cần quyết định cấp tổ chức |

Ở incident nhỏ, một người có thể giữ nhiều vai trò. Với incident lớn, cần tách điều phối, điều tra kỹ thuật và truyền thông để tránh IC phải tự làm mọi việc.

### Quyền quyết định

- First responder có thể gán severity sơ bộ để kích hoạt phản ứng.
- IC xác nhận và duy trì severity trong suốt incident.
- Service/business owner cung cấp dữ liệu và thách thức đánh giá khi có bằng chứng.
- Security/privacy lead có quyền kích hoạt quy trình chuyên biệt theo policy.
- Thay đổi severity cần được ghi vào incident timeline.
- Nếu có bất đồng, IC ghi nhận ý kiến, áp dụng nguyên tắc bảo vệ người dùng và escalates đến incident management authority theo thời hạn.

Không nên yêu cầu sự đồng thuận tuyệt đối trước khi huy động người cho incident nghiêm trọng. Quy trình cần cho phép hành động bảo vệ trước, review quyết định sau.

## 7. Gắn severity với hành động và mức huy động

Severity chỉ hữu ích khi dẫn đến hành động rõ ràng. Mỗi mức cần quy định tối thiểu về phản hồi, điều phối, escalation và thông báo.

### Ma trận hành động minh họa

| Hành động | SEV-1 | SEV-2 | SEV-3 | SEV-4 |
|---|---|---|---|---|
| IC | Chỉ định ngay | Chỉ định incident lead/IC theo policy | Có thể do service owner điều phối | Không bắt buộc |
| Kỹ thuật | Huy động các đội liên quan đồng thời | Huy động owner và specialist cần thiết | Service team xử lý | Queue hỗ trợ thông thường |
| Business owner | Tham gia sớm | Tham gia khi hành trình quan trọng bị ảnh hưởng | Tham vấn khi cần | Theo yêu cầu |
| Security/privacy | Bắt buộc khi có dấu hiệu liên quan | Theo trigger | Theo trigger | Theo trigger |
| Executive | Theo ngưỡng tổ chức | Theo tác động và thời lượng | Thường không | Không |
| Status update | Nhịp ngắn, công bố rõ | Nhịp định kỳ | Theo mốc thay đổi | Khi có kết quả |
| Post-incident review | Bắt buộc | Theo policy | Theo điều kiện | Tùy chọn |

Đây là khung tham khảo. Cần gắn từng hành động với role, kênh và thời hạn cụ thể trong incident policy.

### Severity không thay thế escalation theo chuyên môn

Một incident SEV-3 có thể cần gọi database specialist ngay nếu nguyên nhân nằm ở database. Một incident SEV-1 có thể cần huy động đồng thời application, network, platform, security và business. Severity xác định mức điều phối; routing xác định ai có chuyên môn để xử lý.

## 8. Công bố severity cho các đối tượng khác nhau

Không phải mọi đối tượng cần cùng một mức chi tiết. Nội dung cho kỹ sư cần đủ dữ liệu để điều tra; nội dung cho khách hàng cần mô tả tác động và workaround; nội dung cho lãnh đạo cần trạng thái, rủi ro và quyết định cần hỗ trợ.

### Nhóm đối tượng

- On-call và đội kỹ thuật.
- Incident commander và service owner.
- Support/customer success.
- Business owner và lãnh đạo.
- Khách hàng hoặc người dùng.
- Security, privacy, legal và compliance.
- Vendor hoặc managed service provider.
- Đội phụ thuộc hoặc downstream consumer.

### Thông tin tối thiểu trong thông báo

Một thông báo severity nên có:

1. Incident ID và tiêu đề dễ hiểu.
2. Severity hiện tại và thời điểm đánh giá.
3. Trạng thái: investigating, identified, mitigating, monitoring hoặc resolved.
4. Dịch vụ, chức năng, region hoặc nhóm người dùng bị ảnh hưởng.
5. Triệu chứng quan sát được và thời điểm bắt đầu nếu biết.
6. Ảnh hưởng đã xác nhận và phần đang điều tra.
7. Workaround hoặc hướng dẫn người dùng nếu có.
8. Hành động đang thực hiện.
9. Đội hoặc vai trò đang điều phối.
10. Thời điểm cập nhật tiếp theo hoặc điều kiện phát thông báo tiếp.

Không cần đưa toàn bộ log, hostname nội bộ, tên cá nhân, IP, chi tiết exploit hoặc dữ liệu khách hàng vào thông báo công khai.

### Tách internal update và external update

Internal update có thể nêu giả thuyết kỹ thuật, dependency, command đang chạy và rủi ro mitigation. External update nên dùng ngôn ngữ dễ hiểu, tập trung vào chức năng bị ảnh hưởng, cách người dùng ứng phó và thời điểm cập nhật tiếp theo.

Nếu nguyên nhân chưa xác nhận, nói rõ đang điều tra. Không công bố một giả thuyết như sự thật chỉ vì nó đang được kiểm tra.

## 9. Thiết lập nhịp cập nhật và thời điểm công bố

Thông báo quá ít khiến stakeholder không biết incident đang tiến triển. Thông báo quá dày nhưng không có thông tin mới làm giảm độ tin cậy và tăng tải cho đội xử lý.

### Cadence minh họa

| Mức | Internal coordination | External/status update |
|---|---|---|
| SEV-1 | Cập nhật ngắn theo nhịp 15 phút hoặc khi có thay đổi quan trọng | Theo policy, ví dụ 30 phút hoặc khi tác động/trạng thái thay đổi |
| SEV-2 | Ví dụ 30 phút hoặc khi có milestone | Ví dụ 60 phút hoặc theo cam kết khách hàng |
| SEV-3 | Khi có thay đổi đáng kể hoặc theo lịch đã thống nhất | Khi có ảnh hưởng người dùng cần thông báo |
| SEV-4 | Theo ticket/work item | Thường không cần status page |

Các khoảng thời gian chỉ là ví dụ. Tổ chức cần xác định cadence theo severity, SLA, nhóm khách hàng, quy định và năng lực communications. Khi đã công bố một thời điểm cập nhật tiếp theo, cần gửi update đúng hẹn ngay cả khi chưa có thay đổi lớn; có thể nói rõ chưa có thông tin mới và nêu bước đang thực hiện.

### Sự kiện cần cập nhật ngay

- Severity được nâng hoặc hạ.
- Phạm vi ảnh hưởng thay đổi đáng kể.
- Có workaround hoặc mitigation mới.
- Phát hiện nguy cơ dữ liệu hoặc bảo mật.
- Dịch vụ chuyển từ outage sang degraded hoặc ngược lại.
- Có quyết định rollback, failover hoặc tạm dừng chức năng.
- Incident chuyển sang monitoring hoặc resolved.
- Dự kiến thời gian khôi phục thay đổi đáng kể.
- Có yêu cầu từ cơ quan quản lý hoặc khách hàng theo policy.

### Timestamp và timezone

Dùng timestamp rõ ràng, tốt nhất lưu nội bộ ở UTC và hiển thị timezone phù hợp với đối tượng. Không dùng các cụm như “lúc sáng”, “vừa rồi” hoặc “sắp xong” trong incident timeline. Ghi thời điểm bắt đầu, phát hiện, phân loại, thông báo, mitigation và recovery để có thể tái dựng diễn biến.

## 10. Status page và thông báo cho khách hàng

Status page giúp người dùng biết dịch vụ đang hoạt động, suy giảm hay gián đoạn. Nó cần nhất quán với incident record nhưng không nhất thiết hiển thị mọi chi tiết nội bộ.

### Trạng thái thành phần

Có thể dùng các trạng thái:

- **Operational:** đang hoạt động bình thường.
- **Degraded Performance:** vẫn dùng được nhưng chậm hoặc chất lượng giảm.
- **Partial Outage:** một phần chức năng hoặc nhóm người dùng bị ảnh hưởng.
- **Major Outage:** chức năng cốt lõi hoặc phạm vi lớn không sử dụng được.
- **Maintenance:** đang bảo trì theo kế hoạch.

Tên và trạng thái cần thống nhất giữa status page, support và incident management. Không dùng status “Operational” chỉ vì health check trả lời thành công nếu hành trình nghiệp vụ vẫn lỗi.

### Nội dung status update

Một status update tốt nên trả lời:

- Chức năng nào đang bị ảnh hưởng?
- Người dùng có thể gặp hiện tượng gì?
- Từ thời điểm nào?
- Có workaround an toàn không?
- Đội đang làm gì?
- Khi nào sẽ có update tiếp?

Không nên công bố dữ liệu nhạy cảm, thông tin bảo mật hoặc nguyên nhân chưa xác nhận. Với security incident, cần phối hợp security/privacy/legal để xác định nội dung và thời điểm công bố.

### Thông báo theo nhóm khách hàng

Nếu chỉ một region, tenant hoặc tính năng bị ảnh hưởng, cần dùng phạm vi chính xác. Không gửi thông báo toàn bộ khách hàng nếu chỉ một nhóm bị ảnh hưởng trừ khi policy yêu cầu. Ngược lại, không thu hẹp phạm vi công bố khi chưa có đủ bằng chứng rằng các nhóm khác không bị ảnh hưởng.

## 11. Công bố thay đổi severity

Khi severity thay đổi, cần thông báo cả thay đổi mức lẫn lý do. Không nên chỉ đổi nhãn trong ticket.

### Nâng severity

Nâng mức khi:

- Số người dùng hoặc tenant bị ảnh hưởng tăng.
- Hành trình cốt lõi bị gián đoạn.
- Workaround không còn an toàn hoặc không khả dụng.
- Tỷ lệ lỗi/latency vượt ngưỡng nghiêm trọng.
- Phát hiện mất, sai hoặc lộ dữ liệu.
- Incident lan sang region hoặc dependency khác.
- RTO/RPO hoặc nghĩa vụ đang có nguy cơ bị vi phạm.
- Mitigation hiện tại không ngăn được tác động.

Thông báo nâng mức cần nói rõ trigger và thay đổi trong điều phối, ví dụ bổ sung IC, huy động security hoặc tăng cadence.

### Hạ severity

Chỉ hạ mức khi có bằng chứng rằng tác động đã giảm và nguy cơ tái phát trong ngắn hạn được kiểm soát. Có thể cần:

- Tỷ lệ lỗi trở lại trong ngưỡng qua một khoảng quan sát.
- Hành trình người dùng được xác nhận hoạt động.
- Backlog hoặc replication lag đã giảm.
- Workaround đã được kiểm chứng.
- Không còn dấu hiệu lan rộng.
- Security/privacy lead xác nhận trạng thái containment nếu liên quan.
- Owner đồng ý chuyển sang monitoring.

Không hạ severity chỉ vì đội đã tìm được nguyên nhân, đã triển khai một bản vá hoặc số lượng alert giảm. Root cause đã biết không đồng nghĩa tác động đã kết thúc.

### Ghi lại lịch sử

Incident timeline cần lưu:

- Severity trước và sau.
- Thời điểm thay đổi.
- Người quyết định.
- Bằng chứng hoặc lý do.
- Hành động điều phối thay đổi.
- Người hoặc nhóm đã được thông báo.

Không ghi đè severity cũ mà mất lịch sử. Có thể giữ current severity ở trường chính và lưu mọi transition trong timeline.

## 12. Quản lý bất đồng về mức nghiêm trọng

Trong incident lớn, các nhóm có thể đánh giá tác động khác nhau. Ví dụ, đội ứng dụng thấy 99% request thành công, trong khi một nhóm khách hàng lớn không thể hoàn tất thanh toán.

### Quy trình giải quyết

1. Ghi nhận quan điểm và bằng chứng của từng nhóm.
2. Làm rõ metric đang đo và nhóm người dùng bị bỏ sót.
3. Xác định business criticality và workaround thực tế.
4. IC đưa ra quyết định tạm thời theo rubric.
5. Nếu có security/privacy hoặc legal trigger, kích hoạt authority chuyên biệt.
6. Đặt thời điểm review khi có dữ liệu mới.
7. Ghi lý do và người chịu trách nhiệm quyết định.

### Nguyên tắc khi thiếu dữ liệu

- Ưu tiên bảo vệ người dùng và dữ liệu.
- Không trì hoãn huy động chỉ vì chưa thống kê chính xác.
- Không dùng cảm nhận của một nhóm thay cho bằng chứng.
- Không hạ mức để tránh escalation hoặc ảnh hưởng KPI.
- Không nâng mức chỉ để thu hút chú ý nếu không có tiêu chí.
- Giữ một decision log để đánh giá sau incident.

Mục tiêu là quyết định đủ nhanh và có thể xem xét lại, không phải tranh luận để tìm một con số hoàn hảo ngay từ đầu.

## 13. Quy trình phân loại và công bố severity

Một workflow có thể áp dụng:

1. **Ghi nhận incident.** Tạo incident ID, timestamp, reporter, service và triệu chứng.
2. **Xác minh phạm vi ban đầu.** Kiểm tra user impact, business journey, telemetry và dependency.
3. **Đánh giá impact/urgency.** Dùng rubric và các trigger chuyên biệt.
4. **Gán severity tạm thời.** Chọn mức đủ để kích hoạt phản ứng.
5. **Chỉ định IC và owner.** Làm rõ người điều phối, technical lead và communications lead.
6. **Công bố nội bộ.** Thông báo severity, trạng thái, phạm vi, hành động và nhịp update.
7. **Thông báo bên ngoài nếu cần.** Theo policy, khách hàng, status page, vendor và regulatory path.
8. **Đánh giá lại theo mốc.** Nâng/hạ mức khi bằng chứng thay đổi.
9. **Cập nhật status.** Nêu tác động, mitigation, workaround và next update.
10. **Chuyển sang monitoring/resolved.** Xác minh hành trình và dữ liệu trước khi đóng.
11. **Lưu timeline và evidence.** Ghi quyết định, thông báo và người nhận.
12. **Review sau incident.** Đánh giá phân loại, cadence và chất lượng thông tin.

~~~mermaid
flowchart TD
    A["Incident được phát hiện"] --> B["Ghi incident ID và triệu chứng"]
    B --> C["Đánh giá impact và urgency"]
    C --> D["Áp dụng severity rubric và special triggers"]
    D --> E["Gán severity ban đầu và chỉ định IC"]
    E --> F["Thông báo nội bộ và huy động đội"]
    F --> G{"Cần thông báo bên ngoài?"}
    G -->|Có| H["Status page / customer / vendor / regulatory path"]
    G -->|Không| I["Tiếp tục điều tra và mitigation"]
    H --> I
    I --> J["Đánh giá lại theo bằng chứng"]
    J --> K{"Tác động đã được kiểm soát?"}
    K -->|Chưa| L["Điều chỉnh severity, action và cadence"]
    L --> I
    K -->|Đã| M["Monitoring và xác minh recovery"]
    M --> N["Resolved, timeline và post-incident review"]
~~~

## 14. Mẫu thông báo nội bộ

Mẫu dưới đây giúp các đội truyền đạt cùng một cấu trúc. Thay placeholder bằng dữ liệu đã xác minh.

~~~text
[INCIDENT UPDATE] INC-YYYY-NNNN
Severity: SEV-2 (High)
Status: Investigating
Service: order-api
Environment/Region: Production / region-a
First observed: YYYY-MM-DD HH:mm UTC
Last updated: YYYY-MM-DD HH:mm UTC

Impact:
- Một phần request tạo đơn tại region-a thất bại hoặc phản hồi chậm.
- Phạm vi tenant và số giao dịch đang được xác minh.
- Chưa có bằng chứng xác nhận mất dữ liệu tại thời điểm cập nhật này.

Current actions:
- Commerce team đang kiểm tra database connection saturation.
- Platform team đang đối chiếu thay đổi hạ tầng gần thời điểm bắt đầu.
- Support team đang thu thập phản ánh từ khách hàng bị ảnh hưởng.

Workaround:
- Nếu đã được xác minh, nêu cách người dùng tiếp tục an toàn.
- Nếu chưa có workaround, ghi rõ chưa có workaround được xác nhận.

Incident command:
- Incident commander: [role/team]
- Technical lead: [role/team]
- Communications owner: [role/team]

Next update: YYYY-MM-DD HH:mm UTC
Incident record: [canonical incident link]
Runbook: [approved runbook link]
~~~

Mẫu này không yêu cầu điền tên cá nhân trong kênh rộng. Dùng role hoặc team khi phù hợp, còn thông tin liên hệ chi tiết nằm trong hệ thống có kiểm soát quyền.

## 15. Mẫu status update cho khách hàng

Thông báo khách hàng nên ngắn, rõ và tránh thuật ngữ nội bộ.

~~~text
Tiêu đề: Cập nhật sự cố dịch vụ đặt hàng

Chúng tôi đang điều tra tình trạng một số người dùng gặp lỗi hoặc thời gian phản hồi chậm khi tạo đơn tại [phạm vi đã xác nhận].

Sự cố được ghi nhận từ [thời điểm và timezone]. Đội kỹ thuật đang kiểm tra và triển khai biện pháp giảm ảnh hưởng.

Hiện tại:
- Phạm vi ảnh hưởng: [nhóm chức năng/region/khách hàng đã xác nhận].
- Tác động: [triệu chứng người dùng có thể gặp].
- Cách xử lý tạm thời: [workaround đã kiểm chứng hoặc "chưa có workaround được xác nhận"].

Chúng tôi sẽ cập nhật tiếp theo trước [thời điểm]. Nếu có thay đổi quan trọng, thông tin sẽ được cập nhật sớm hơn tại [status page].

Xin lỗi vì sự gián đoạn và cảm ơn sự kiên nhẫn của quý khách.
~~~

Không đưa nguyên nhân chưa xác minh, thông tin nội bộ nhạy cảm hoặc cam kết khôi phục không có cơ sở. Nếu có yêu cầu pháp lý hoặc security incident, nội dung cần qua người có thẩm quyền trước khi công bố.

## 16. Phối hợp truyền thông trong incident lớn

Incident lớn thường cần nhiều người làm việc song song. Communications lead giúp IC không phải tự viết mọi thông báo trong lúc điều phối kỹ thuật.

### Phân công

- IC phê duyệt severity, trạng thái và nội dung điều phối chính.
- Technical lead cung cấp sự kiện kỹ thuật đã xác minh.
- Communications lead chuyển thông tin thành thông báo phù hợp từng audience.
- Support lead tổng hợp phản ánh và hướng dẫn người dùng.
- Business owner xác nhận tác động và workaround nghiệp vụ.
- Security/privacy/legal review nội dung khi có dữ liệu hoặc nghĩa vụ liên quan.

### Message consistency

Dùng một incident record làm nguồn thông tin chuẩn. Status page, support macro, email hoặc thông báo nội bộ cần lấy từ cùng timeline và trạng thái. Nếu mỗi kênh tự viết độc lập, thông tin về phạm vi hoặc thời gian có thể mâu thuẫn.

### Khi chưa có thông tin mới

Có thể gửi update ngắn:

- Điều gì vẫn đang bị ảnh hưởng.
- Những kiểm tra nào đã hoàn tất.
- Điều gì đang được xác minh.
- Vì sao chưa thể đưa ra ETA.
- Thời điểm cập nhật tiếp theo.

Không im lặng vì chưa có root cause. Người nhận cần biết incident vẫn đang được theo dõi và ai đang điều phối.

## 17. Công bố sự cố bảo mật, dữ liệu và nghĩa vụ đặc biệt

Một incident liên quan đến bảo mật hoặc dữ liệu cần phối hợp với security, privacy, legal và compliance. Severity vận hành có thể cao nhưng quyết định thông báo pháp lý còn phụ thuộc loại dữ liệu, phạm vi, jurisdiction, hợp đồng và thời hạn quy định.

### Nguyên tắc

- Bảo toàn evidence và hạn chế truy cập không cần thiết.
- Không công bố chi tiết có thể giúp attacker tiếp tục khai thác.
- Không xác nhận có breach nếu chưa có thẩm quyền và bằng chứng.
- Không trì hoãn việc kích hoạt quy trình chuyên biệt chỉ vì chưa biết toàn bộ phạm vi.
- Dùng kênh được phê duyệt để trao đổi thông tin restricted.
- Ghi rõ ai quyết định nội dung và thời điểm thông báo.
- Theo dõi các deadline thông báo riêng biệt với status update vận hành.

### Tách các quyết định

Có thể có nhiều quyết định song song:

- Severity vận hành của dịch vụ.
- Mức độ security incident.
- Phân loại privacy/data incident.
- Mức độ ảnh hưởng khách hàng.
- Nghĩa vụ thông báo cơ quan quản lý hoặc đối tác.

Một mức SEV-1 không tự động quyết định nội dung pháp lý; một security incident có thể cần báo cáo ngay cả khi user-facing outage chưa xảy ra.

## 18. Chuyển severity sang monitoring và resolved

Khi dịch vụ phục hồi, không nên đóng incident ngay khi một dashboard chuyển xanh. Cần xác minh hành trình người dùng, backlog, dữ liệu và khả năng tái phát.

### Monitoring

Chuyển sang monitoring khi:

- Mitigation đã giảm tác động.
- Hành trình quan trọng hoạt động trở lại.
- Các metric liên quan ổn định qua khoảng quan sát phù hợp.
- Queue/backlog/replication lag đang trở về mức bình thường.
- Không có lỗi mới vượt ngưỡng.
- Có người chịu trách nhiệm theo dõi.

Thông báo cần nói rõ dịch vụ đang được theo dõi, chức năng nào đã phục hồi và điều gì vẫn còn hạn chế.

### Resolved

Chỉ đánh dấu resolved khi:

- Tác động người dùng đã chấm dứt hoặc còn lại đã được chuyển thành issue riêng có owner.
- Dữ liệu và giao dịch được đối soát theo yêu cầu.
- Không còn hành động khẩn cấp đang chạy.
- Service owner/IC xác nhận recovery.
- Stakeholder đã được cập nhật.
- Timeline và evidence được lưu.

Resolved không có nghĩa root cause đã được khắc phục vĩnh viễn. Nếu cần permanent fix, tạo problem record hoặc follow-up action với owner và deadline.

### Kết thúc truyền thông

Status page nên chuyển trạng thái và ghi thời điểm phục hồi. Có thể cung cấp tóm tắt nguyên nhân khi đã được xác nhận và được phép công bố. Nếu điều tra tiếp tục, nói rõ phần nào đã phục hồi và phần nào còn follow-up.

## 19. Đo chất lượng phân loại và truyền thông

Severity process cần được đánh giá bằng dữ liệu sau incident để phát hiện mức bị gán sai, thông báo trễ hoặc stakeholder không nhận được thông tin.

### Chỉ số gợi ý

- Time to initial severity assignment.
- Time from detection to IC assignment.
- Time to first internal update.
- Time to first external update khi cần.
- Update cadence adherence.
- Percentage of incidents reclassified.
- Severity changes with documented rationale.
- Percentage of incidents with impact evidence.
- Percentage of critical incidents with complete audience coverage.
- Number of conflicting status messages.
- Time to correct inaccurate communication.
- Stakeholder feedback after incident.

Không nên đặt mục tiêu “không bao giờ đổi severity”. Reclassification là bình thường khi có dữ liệu mới. Chỉ số hữu ích hơn là quyết định có kịp thời, có căn cứ và được truyền đạt rõ ràng hay không.

### Review các trường hợp phân loại sai

Sau incident, xem xét:

- Có đánh giá thấp tác động ban đầu không?
- Có nâng mức quá muộn không?
- Có dùng số liệu tổng thể che giấu nhóm người dùng bị ảnh hưởng không?
- Có hạ mức trước khi xác minh recovery không?
- Có nhầm severity với priority hoặc ticket status không?
- Có stakeholder nào không nhận được thông báo?
- Có update nào chứa suy đoán hoặc cam kết sai không?
- Rubric có thiếu trigger hoặc tiêu chí không rõ không?

Kết quả review cần dẫn đến thay đổi rubric, dashboard, training hoặc contact matrix khi phù hợp.

## 20. Kiểm thử quy trình trước production

Severity policy cần được diễn tập. Đọc bảng mức không chứng minh rằng người trực có thể phân loại và công bố đúng khi chịu áp lực.

### Các kịch bản diễn tập

- Toàn bộ API chính không thể phục vụ.
- Một region lỗi nhưng region khác vẫn hoạt động.
- Chỉ một tenant lớn không thể hoàn tất giao dịch.
- Tỷ lệ lỗi thấp nhưng dữ liệu có dấu hiệu bị ghi trùng.
- Queue age tăng và sắp vượt business deadline.
- Security alert cho thấy credential có thể bị lộ.
- Telemetry backend mất dữ liệu trong lúc service suy giảm.
- Workaround tồn tại nhưng có rủi ro nghiệp vụ.
- Phạm vi ban đầu nhỏ rồi lan sang nhiều service.
- Mitigation thành công nhưng cần theo dõi khả năng tái phát.

### Tiêu chí đánh giá diễn tập

- Người phát hiện tạo incident record đủ thông tin.
- Severity ban đầu phù hợp với rubric.
- IC được chỉ định và có quyền quyết định.
- Các đội chuyên môn được huy động đúng.
- Nội bộ nhận thông báo trong cadence.
- External update được phê duyệt và chính xác.
- Severity được nâng/hạ có lý do.
- Status page phản ánh đúng tác động.
- Handoff giữa ca trực giữ nguyên timeline và next update.
- Incident được chuyển monitoring/resolved theo bằng chứng.

Diễn tập nên có observer ghi thời gian và điểm vướng. Sau đó cập nhật policy và runbook.

## 21. Đưa kết quả vào Operational Readiness Review

ORR cần xác nhận dịch vụ có tiêu chí severity rõ ràng, người quyết định, audience và kênh truyền thông trước khi đưa vào production.

Các câu hỏi cần trả lời:

- Severity rubric có định nghĩa tác động, urgency và ví dụ không?
- Các trigger bảo mật, dữ liệu và nghĩa vụ đặc biệt có được mô tả không?
- Có phân biệt severity, priority và incident status không?
- First responder biết cách gán mức ban đầu khi dữ liệu chưa đầy đủ không?
- Có IC hoặc incident lead được chỉ định và có quyền thay đổi severity không?
- Có ma trận hành động, huy động và escalation theo severity không?
- Có audience matrix cho nội bộ, khách hàng, vendor và lãnh đạo không?
- Có status page hoặc kênh thông báo được phê duyệt không?
- Cadence cập nhật và next-update commitment có rõ không?
- Có template nội bộ và khách hàng không?
- Có quy trình review nội dung security/privacy/legal không?
- Severity transition và lý do có được lưu trong timeline không?
- Có điều kiện chuyển monitoring và resolved không?
- Các kịch bản diễn tập đã được thực hiện và lưu evidence chưa?
- Có chỉ số đo thời gian phân loại, thông báo và cadence không?

Có thể dùng ba trạng thái:

| Trạng thái | Điều kiện liên quan đến severity và communication |
|---|---|
| **Ready** | Rubric, authority, action matrix, audience, cadence và template đã rõ; diễn tập xác nhận đội có thể áp dụng |
| **Ready with actions** | Còn khoảng trống có kiểm soát, có owner, deadline, fallback communication và người chấp nhận |
| **Not ready** | Không thống nhất mức severity, không có người quyết định hoặc không thể thông báo cho stakeholder trong incident |

ORR cần lưu policy version, người phê duyệt, contact matrix, status page reference, exercise record và action items. Nếu dịch vụ critical, cần xác minh cả kênh dự phòng khi chat, ticket hoặc status platform không khả dụng.

## 22. Mẫu policy severity

Mẫu sau minh họa cấu trúc policy có thể quản lý bằng version control. Ngưỡng và thời gian là ví dụ, cần hiệu chỉnh theo tổ chức.

~~~yaml
incident_severity_policy:
  version: "1.0"
  owner: reliability-operations
  incident_commander_role: incident-commander

  levels:
    SEV-1:
      label: Critical
      criteria:
        - core_journey_unavailable_widespread
        - confirmed_or_credible_sensitive_data_exposure
        - material_data_loss_or_corruption
        - safety_or_critical_obligation_at_risk
      coordination:
        incident_commander: immediate
        specialist_mobilization: parallel
        internal_update_minutes: 15
        external_update_minutes: 30

    SEV-2:
      label: High
      criteria:
        - significant_degradation_of_important_function
        - major_customer_segment_affected
        - workaround_limited_or_unreliable
        - high_risk_of_slo_or_business_deadline_breach
      coordination:
        incident_lead: required
        specialist_mobilization: as_needed
        internal_update_minutes: 30
        external_update_minutes: 60

    SEV-3:
      label: Moderate
      criteria:
        - limited_scope_or_secondary_function
        - safe_workaround_available
        - no_evidence_of_widespread_propagation
      coordination:
        service_owner: responsible
        update: on_material_change

    SEV-4:
      label: Low
      criteria:
        - minor_or_non_user_facing_impact
        - no_core_journey_degradation
      coordination:
        workflow: standard_support

  special_triggers:
    security_or_privacy: invoke_specialist_policy
    data_integrity: assess_immediately
    safety_or_regulatory: notify_authorized_roles

  reassessment:
    on_scope_change: required
    on_new_data_evidence: required
    downgrade_requires:
      - impact_reduced
      - recovery_observed
      - owner_or_ic_confirmation

  communications:
    source_of_truth: canonical_incident_record
    timestamp_timezone: UTC
    next_update_required: true
    external_message_approval: communications_policy

  audit:
    record_every_severity_transition: true
    retain_decision_rationale: true
~~~

Mẫu không phải chuẩn chung cho mọi tổ chức. Các mức, trigger, cadence và role phải khớp với incident policy, hợp đồng, nghĩa vụ và năng lực trực thực tế. Không dùng các giá trị ví dụ như cam kết mặc định.

## 23. Ví dụ: phân loại và công bố sự cố checkout

Một nền tảng thương mại điện tử phát hiện tỷ lệ checkout thất bại tăng tại một region. Dashboard tổng thể cho thấy 96% request thành công, nhưng payment completion giảm rõ rệt ở region này. Một nhóm khách hàng lớn không thể hoàn tất đơn.

### Phân loại ban đầu

First responder ghi incident và đánh giá:

- Hành trình checkout là chức năng cốt lõi.
- Phạm vi ban đầu tập trung ở một region.
- Có nhiều giao dịch pending hoặc unknown.
- Workaround chưa được xác minh.
- Có nguy cơ ảnh hưởng doanh thu và đối soát.

IC tạm xếp SEV-2, chỉ định technical lead và communications lead. Nếu phát hiện giao dịch bị ghi nhận trùng hoặc dữ liệu thanh toán bị lộ, incident sẽ kích hoạt đánh giá SEV-1/security policy.

### Công bố

Thông báo nội bộ nêu region, hành trình, tỷ lệ thất bại theo nguồn đo, giao dịch unknown và đội đang kiểm tra. Status page công bố người dùng tại region bị ảnh hưởng có thể gặp lỗi khi thanh toán, đồng thời nêu thời điểm cập nhật tiếp theo.

Đội không công bố giả thuyết payment provider là nguyên nhân cho đến khi xác minh. Support dùng cùng nội dung chuẩn để trả lời khách hàng và không hướng dẫn người dùng gửi lại giao dịch nếu có nguy cơ tính tiền trùng.

### Đánh giá lại

Telemetry cho thấy dependency lỗi đã được cô lập và workaround an toàn được xác nhận. Tỷ lệ checkout thành công phục hồi, giao dịch pending được đối soát. IC chuyển incident sang monitoring, sau khoảng quan sát phù hợp xác nhận resolved và hạ mức điều phối. Timeline lưu lý do, thời điểm, người quyết định và thông báo đã gửi.

Post-incident review đánh giá liệu rubric có phát hiện đúng tác động của tenant lớn và giao dịch unknown hay không, đồng thời cập nhật dashboard và support guidance nếu cần.

## 24. Những sai lầm thường gặp

**Mỗi đội dùng một thang severity riêng.** Các đội không thể phối hợp hoặc so sánh incident. Cần một rubric chung và mapping rõ nếu công cụ có nhãn khác.

**Nhầm severity với priority.** Mức tác động của incident bị lẫn với thứ tự xử lý ticket. Cần trường và quy tắc riêng.

**Chỉ dựa vào số người dùng.** Một tenant hoặc giao dịch trọng yếu có thể tạo tác động lớn dù số lượng thấp. Cần criticality và business impact.

**Chờ đủ thông tin mới phân loại.** Điều này làm chậm huy động. Cần mức tạm thời, confidence và review time.

**Không ghi lý do thay đổi mức.** Người nhận ca không hiểu vì sao severity tăng hoặc giảm. Cần timeline và evidence.

**Hạ mức khi alert giảm.** Alert có thể hết nhưng backlog, dữ liệu hoặc hành trình vẫn chưa phục hồi. Cần xác minh outcome.

**Dùng một thông báo cho mọi audience.** Kỹ sư, khách hàng và lãnh đạo cần mức chi tiết khác nhau. Cần audience-specific messaging từ cùng nguồn chuẩn.

**Công bố root cause chưa xác nhận.** Giả thuyết có thể bị xem là kết luận chính thức. Cần phân biệt confirmed, likely và investigating.

**Không cam kết thời điểm update tiếp theo.** Stakeholder không biết khi nào có thông tin mới. Cần next-update time và giữ đúng cadence.

**Đưa dữ liệu nhạy cảm vào status page.** Có thể làm lộ thông tin khách hàng hoặc chi tiết bảo mật. Cần security/privacy review.

**Không có owner truyền thông.** IC phải làm cả kỹ thuật và thông báo. Cần communications lead khi incident lớn.

**Không diễn tập.** Policy có thể hợp lý trên giấy nhưng không hoạt động trong thực tế. Cần tabletop và incident simulation.

## Kết luận

Thống nhất severity và cách công bố giúp các đội đánh giá incident bằng cùng tiêu chí, huy động đúng nguồn lực và giữ stakeholder được cập nhật. Severity cần phản ánh impact và urgency trên nhiều chiều: người dùng, hành trình nghiệp vụ, dữ liệu, bảo mật, phạm vi, thời gian và khả năng phục hồi. Nó cần tách biệt với priority và status, có người chịu trách nhiệm quyết định và được đánh giá lại theo bằng chứng.

Công bố severity cần nêu rõ phạm vi đã xác nhận, phần đang điều tra, trạng thái, hành động, workaround và thời điểm cập nhật tiếp theo. Nội dung nội bộ và bên ngoài cần phù hợp audience nhưng cùng dựa trên một incident record. Khi rubric, authority, cadence, template, escalation và diễn tập được kiểm chứng, ORR có thể xác nhận đội vận hành sẵn sàng điều phối và truyền thông nhất quán khi incident xảy ra.

