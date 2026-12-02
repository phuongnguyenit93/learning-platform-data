# Giới hạn thời gian quyết định và phân công người chịu trách nhiệm

Khi một release gây lỗi, đội ngũ phải quyết định nên tiếp tục quan sát, pause rollout, rollback hay roll-forward. Quyết định chậm có thể khiến thêm người dùng bị ảnh hưởng, làm cạn error budget hoặc vượt mục tiêu khôi phục. Quyết định vội vàng cũng có thể làm tình hình xấu hơn nếu rollback không tương thích với schema dữ liệu, message đang xử lý hoặc dependency hiện tại.

Một quy trình ứng phó đáng tin cậy cần xác định trước ai có quyền quyết định, ai cung cấp bằng chứng, ai thực hiện thao tác và thời hạn tối đa để đưa ra quyết định. Timebox giúp nhóm tránh kéo dài tranh luận khi tác động đang tăng. Ownership rõ ràng giúp mọi người biết ai chịu trách nhiệm điều phối và ai có thể phê duyệt hành động ảnh hưởng production.

Trong module **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, bài học này tập trung vào giới hạn thời gian quyết định và phân công người chịu trách nhiệm trong rollback/roll-forward. Nội dung bao gồm decision window, mức độ nghiêm trọng, vai trò chỉ huy sự cố, tiêu chí lựa chọn phương án, escalation, communication, runbook và bằng chứng cần lưu sau quyết định.

## 1. Vì sao cần giới hạn thời gian quyết định?

Khi phát hiện lỗi sau deploy, nhóm vận hành thường cần thu thập thêm thông tin: lỗi bắt đầu khi nào, phiên bản nào bị ảnh hưởng, có phải do code hay cấu hình, dữ liệu đã thay đổi chưa và có thể quay lại phiên bản trước không. Việc điều tra là cần thiết, nhưng nếu không có giới hạn thời gian, nhóm có thể tiếp tục phân tích trong khi tác động tăng lên.

Timebox quyết định đặt ra một khoảng thời gian tối đa để:

- Xác nhận tín hiệu và phạm vi ảnh hưởng ban đầu.
- Thu thập bằng chứng tối thiểu cần thiết.
- Chọn hành động tạm thời hoặc phương án phục hồi.
- Giao người thực hiện và người xác minh.
- Đánh giá lại sau khi hành động có hiệu lực.

Timebox không yêu cầu phải biết toàn bộ nguyên nhân gốc trước khi hành động. Trong một số tình huống, cần giảm tác động ngay bằng cách dừng traffic vào candidate, tắt feature flag hoặc cô lập một luồng nghiệp vụ, sau đó mới điều tra sâu.

### 1.1. Chi phí của quyết định chậm

Quyết định chậm có thể dẫn đến:

- Thêm request lỗi hoặc giao dịch bị từ chối.
- Dữ liệu sai tiếp tục được ghi và làm tăng phạm vi repair.
- Queue backlog, retry storm hoặc dependency saturation tăng.
- Error budget bị tiêu hao nhanh hơn.
- Người dùng tiếp tục gặp lỗi trong khi nhóm đang tranh luận.
- Cửa sổ rollback an toàn đóng lại do migration hoặc thay đổi dữ liệu tiếp tục tiến triển.
- Các nhóm khác triển khai thay đổi mới khiến việc xác định nguyên nhân khó hơn.

### 1.2. Chi phí của quyết định vội vàng

Rollback hoặc roll-forward không được chọn chỉ vì thao tác đó quen thuộc. Hành động thiếu đánh giá có thể:

- Đưa code cũ trở lại nhưng code cũ không đọc được schema mới.
- Làm mất thay đổi dữ liệu hợp lệ đã phát sinh sau release.
- Tạo lỗi tương thích với message hoặc session đang tồn tại.
- Gây gián đoạn lớn hơn nếu rollback yêu cầu restart toàn bộ workload.
- Ghi đè config hoặc feature flag đã được sửa khẩn cấp.
- Làm phát sinh hai phiên bản xử lý cùng một side effect.

Vì vậy, quy trình cần timebox cho việc đánh giá, nhưng vẫn phải giữ các điều kiện an toàn tối thiểu trước khi thực hiện thao tác có tác động lớn.

## 2. Phân biệt rollback, roll-forward và hành động giảm tác động

Ba nhóm hành động có mục đích khác nhau:

| Hành động | Ý nghĩa | Khi thường cân nhắc |
|---|---|---|
| Rollback | Đưa ứng dụng hoặc cấu hình về trạng thái phiên bản trước đã biết | Release mới gây regression và phiên bản trước còn tương thích |
| Roll-forward | Sửa lỗi bằng một thay đổi mới, sau đó triển khai phiên bản đã sửa | Rollback không an toàn, không khả thi hoặc lỗi cần bản sửa cụ thể |
| Mitigation | Giảm tác động ngay mà chưa nhất thiết đổi phiên bản | Cần ngăn lỗi lan rộng trong lúc đánh giá hoặc chuẩn bị phục hồi |

Mitigation có thể gồm pause rollout, giảm traffic vào candidate, tắt feature flag, chuyển route, giới hạn một endpoint, dừng consumer hoặc bật chế độ read-only. Đây thường là bước đầu tiên để tạo thời gian đánh giá an toàn.

### 2.1. Rollback ứng dụng không đồng nghĩa rollback dữ liệu

Một release có thể thay đổi binary, config, schema, dữ liệu, message hoặc tài nguyên hạ tầng. Đưa binary cũ trở lại không tự động đảo ngược các thay đổi khác.

Trước khi rollback, cần đánh giá:

- Schema mới có còn tương thích với phiên bản cũ không?
- Dữ liệu đã được chuyển đổi một phần hoặc toàn bộ chưa?
- Có message mới đang nằm trong queue không?
- Session hoặc cache có format mới không?
- Feature flag hoặc config đã thay đổi độc lập không?
- Có side effect bên ngoài như thanh toán, email hoặc webhook không?

Nếu code cũ không đọc được dữ liệu mới, lựa chọn có thể là roll-forward, dùng compatibility layer hoặc giữ schema ở trạng thái expand. Không chạy migration đảo ngược theo phản xạ.

### 2.2. Mitigation không nên bị xem là quyết định cuối cùng

Pause rollout hoặc chuyển traffic về stable có thể giảm tác động nhưng không giải quyết nguyên nhân. Incident lead cần đặt thời điểm đánh giá tiếp theo và người chịu trách nhiệm cho phương án phục hồi cuối cùng. Nếu không, mitigation tạm thời có thể tồn tại quá lâu, tạo drift hoặc che giấu lỗi.

## 3. Thiết lập decision window trước release

Decision window là khoảng thời gian tối đa dành cho một cấp độ sự cố để xác nhận tín hiệu, lựa chọn hành động và bắt đầu thực thi. Thời lượng phải được thiết kế theo mức độ ảnh hưởng, SLO, RTO, khả năng rollback và đặc điểm nghiệp vụ.

Không có một con số phù hợp cho mọi hệ thống. API thanh toán, hệ thống y tế hoặc giao dịch tài chính có thể cần thời gian phản ứng ngắn hơn một tác vụ báo cáo nội bộ. Một migration lớn có thể cần đánh giá lâu hơn, nhưng nếu đang ghi dữ liệu sai thì mitigation vẫn phải diễn ra ngay.

### 3.1. Những yếu tố quyết định timebox

- **Severity:** mức độ nghiêm trọng và phạm vi người dùng bị ảnh hưởng.
- **Rate of impact:** tốc độ tăng của lỗi hoặc dữ liệu sai.
- **SLO/error budget:** mức tiêu hao ngân sách lỗi và thời gian còn lại.
- **RTO:** thời gian mục tiêu để khôi phục dịch vụ.
- **Data integrity:** nguy cơ mất, trùng hoặc sai dữ liệu.
- **Reversibility:** mức độ dễ đảo ngược của hành động.
- **Rollback readiness:** artifact, config, schema và runbook đã sẵn sàng chưa.
- **Dependency risk:** tác động đến database, queue, payment hoặc service khác.
- **Observability:** chất lượng và độ đầy đủ của bằng chứng hiện có.

### 3.2. Ví dụ khung timebox

Bảng dưới đây chỉ là ví dụ để tổ chức thảo luận; mỗi service cần điều chỉnh theo SLO, RTO và mức độ rủi ro:

| Mức độ | Tín hiệu điển hình | Mốc hành động tham khảo |
|---|---|---|
| SEV-1 | Mất dịch vụ diện rộng, mất dữ liệu, giao dịch sai nghiêm trọng hoặc rủi ro bảo mật đang diễn ra | Mitigation ngay; incident lead quyết định hướng phục hồi trong vài phút đầu |
| SEV-2 | Một luồng nghiệp vụ quan trọng suy giảm đáng kể hoặc nhiều người dùng bị ảnh hưởng | Xác nhận và chọn mitigation trong khoảng 5–10 phút |
| SEV-3 | Lỗi giới hạn ở một nhóm nhỏ, có workaround và chưa có dấu hiệu lan rộng | Đánh giá trong khoảng 15–30 phút, theo dõi sát |
| SEV-4 | Vấn đề nhỏ, không ảnh hưởng đáng kể đến dịch vụ chính | Theo quy trình change/bug thông thường, có owner và hạn xử lý |

Các mốc tham khảo không thay thế runbook của tổ chức. Với lỗi mất dữ liệu hoặc bảo mật, cần hành động tức thời dù mức độ chưa được phân loại hoàn chỉnh.

### 3.3. Tách thời hạn mitigation và thời hạn root-cause analysis

Không nên chờ root cause hoàn chỉnh mới giảm tác động. Đặt hai mốc riêng:

- **Mitigation deadline:** thời hạn để ngăn tác động tiếp tục tăng.
- **Root-cause deadline:** thời hạn để có kết luận nguyên nhân đủ tin cậy và kế hoạch sửa lâu dài.

Ví dụ, nhóm có thể pause canary trong 3 phút đầu, chuyển traffic về stable trong 5 phút tiếp theo, sau đó dành thêm thời gian để xác định lỗi do code, config hay dependency. Cách chia này giúp giảm ảnh hưởng trước khi biết toàn bộ nguyên nhân.

## 4. Phân loại mức độ và điều kiện kích hoạt

Mức độ sự cố cần dựa trên tác động thực tế, không chỉ dựa vào số lượng alert. Một cảnh báo CPU cao có thể không phải incident nếu không ảnh hưởng người dùng; một tỷ lệ lỗi nhỏ có thể nghiêm trọng nếu ảnh hưởng toàn bộ giao dịch thanh toán.

### 4.1. Các chiều đánh giá severity

- Số người dùng, tenant hoặc giao dịch bị ảnh hưởng.
- Tỷ lệ request lỗi và mức tăng so với baseline.
- Mức độ nghiêm trọng của lỗi nghiệp vụ.
- Dữ liệu có bị mất, sai, trùng hoặc lộ không.
- Khả năng phục hồi tự động hoặc có workaround.
- Thời gian dự kiến để khôi phục.
- Ảnh hưởng đến dependency hoặc service liên quan.
- Có dấu hiệu tấn công hoặc credential bị xâm nhập không.

### 4.2. Trigger có thể kích hoạt decision process

- Error rate hoặc latency vượt ngưỡng đã định.
- Business success rate giảm sau release.
- Runtime digest không khớp artifact được phê duyệt.
- Health check hoặc readiness liên tục thất bại.
- Queue backlog hoặc retry rate tăng bất thường.
- Database constraint/invariant bị vi phạm.
- Canary cohort có regression so với stable.
- Sự cố bảo mật hoặc quyền truy cập ngoài dự kiến.
- Người vận hành phát hiện dữ liệu sai qua đối soát.

### 4.3. Trigger tự động và quyết định của con người

Một số hành động có thể tự động hóa, như dừng tăng traffic khi canary vượt ngưỡng. Các hành động có hậu quả lớn như restore database, đảo migration hoặc thay đổi luồng giao dịch có thể cần người có thẩm quyền xác nhận.

Policy cần chỉ rõ:

- Trigger nào tự động pause.
- Trigger nào tự động rollback ứng dụng.
- Trigger nào chỉ tạo alert và yêu cầu incident lead quyết định.
- Trigger nào cần approval bổ sung.
- Điều kiện nào buộc dừng ngay mà không chờ hết timebox.

Không nên để một alert đơn lẻ tự động chạy migration đảo ngược hoặc restore dữ liệu nếu chưa đánh giá điều kiện và phạm vi.

## 5. Phân công vai trò và quyền quyết định

Trong incident, nhiều người cùng tham gia nhưng không nên có nhiều người cùng đưa ra quyết định mâu thuẫn. Cần chỉ định một người điều phối và làm rõ quyền quyết định cho từng loại hành động.

### 5.1. Các vai trò chính

| Vai trò | Trách nhiệm |
|---|---|
| Incident Commander (IC) | Điều phối sự cố, giữ timeline, phân công, đặt timebox và đưa ra hoặc xác nhận quyết định theo quyền được giao |
| Technical Lead | Đánh giá kỹ thuật, đưa ra lựa chọn rollback/roll-forward và nêu rủi ro |
| Service Owner | Chịu trách nhiệm về hành vi nghiệp vụ, SLO và quyết định chấp nhận rủi ro trong phạm vi service |
| Release/Deployment Operator | Thực hiện pause, traffic shift, rollback hoặc deploy bản sửa theo runbook |
| Data/DB Owner | Đánh giá schema, migration, backup, data integrity và khả năng phục hồi dữ liệu |
| SRE/Operations | Cung cấp telemetry, đánh giá capacity, dependency và trạng thái phục hồi |
| Security Lead | Tham gia khi có rủi ro bảo mật, credential hoặc quyền truy cập |
| Communications Lead | Cập nhật trạng thái cho nhóm nội bộ, support và stakeholder |
| Scribe/Incident Recorder | Ghi timestamp, bằng chứng, quyết định, owner và kết quả |

Trong incident nhỏ, một người có thể giữ nhiều vai trò. Tuy nhiên, quyền quyết định và người thực hiện vẫn cần được nói rõ.

### 5.2. Incident Commander không cần là người hiểu sâu nhất mọi thành phần

IC chịu trách nhiệm giữ quy trình và thời gian, không nhất thiết tự phân tích mọi log hoặc chạy lệnh. Technical Lead và Data Owner cung cấp đánh giá chuyên môn; operator thực hiện thao tác; IC bảo đảm có quyết định đúng hạn và có người chịu trách nhiệm.

Nếu IC không có quyền phê duyệt một hành động cụ thể, runbook cần nêu rõ người thay thế hoặc cấp escalation. Không để sự cố chờ vô thời hạn vì không biết ai có quyền quyết định.

### 5.3. Một người chịu trách nhiệm cho mỗi đầu việc

Mỗi hành động cần có một owner chính, deadline và tiêu chí hoàn thành. Có thể có nhiều người hỗ trợ, nhưng chỉ một người chịu trách nhiệm bảo đảm kết quả được báo lại.

Ví dụ:

- Technical Lead: đánh giá tương thích rollback trong 4 phút.
- Data Owner: xác minh migration state trong 5 phút.
- Operator: chuẩn bị traffic shift về stable.
- IC: đưa ra quyết định trước mốc T+8 phút.
- Scribe: ghi quyết định, timestamp và kết quả xác minh.

## 6. Ma trận RACI cho quyết định rollback/roll-forward

RACI giúp phân biệt người thực hiện, người chịu trách nhiệm cuối cùng, người được tham vấn và người cần được thông báo:

- **R (Responsible):** trực tiếp thực hiện công việc.
- **A (Accountable):** chịu trách nhiệm cuối cùng và xác nhận quyết định.
- **C (Consulted):** cung cấp ý kiến chuyên môn trước quyết định.
- **I (Informed):** được cập nhật kết quả.

Ví dụ ma trận cho một release production:

| Hoạt động | IC | Technical Lead | Operator | Data Owner | Service Owner | Communications |
|---|---|---|---|---|---|---|
| Xác nhận incident/severity | A | R | I | C | C | I |
| Đánh giá rollback code | A | R | C | C | C | I |
| Đánh giá data/schema risk | A | C | I | R | C | I |
| Chọn rollback/roll-forward | A | R | C | C | C | I |
| Thực hiện thao tác | A | C | R | C | I | I |
| Xác minh business state | A | C | C | R/C | R | I |
| Cập nhật stakeholder | A | C | I | I | C | R |
| Đóng incident | A | R | C | C | C | I |

RACI phải được điều chỉnh theo quyền hạn thực tế. Không để một vai trò vừa tự thay đổi production, tự xác minh kết quả và tự phê duyệt ngoại lệ nếu chính sách yêu cầu kiểm soát độc lập.

## 7. Khung quyết định: rollback hay roll-forward?

Quyết định nên dựa trên tác động, tính đảo ngược, compatibility, thời gian và độ tin cậy của phương án.

### 7.1. Khi rollback thường phù hợp

- Regression xuất hiện rõ sau release mới.
- Phiên bản trước đã được xác minh ổn định.
- Artifact và config trước vẫn còn truy xuất được.
- Schema và dữ liệu hiện tại tương thích với code cũ.
- Rollback có thể hoàn thành nhanh hơn và rủi ro thấp hơn sửa nóng.
- Không có side effect hoặc migration không thể đảo ngược đang diễn ra.

### 7.2. Khi roll-forward thường phù hợp

- Code cũ không đọc được schema hoặc dữ liệu hiện tại.
- Migration đã qua điểm không thể đảo ngược an toàn.
- Lỗi cần một bản sửa nhỏ và đã có test/verification đủ nhanh.
- Rollback sẽ làm gián đoạn hoặc mất dữ liệu nhiều hơn.
- Có dependency hoặc protocol mới mà phiên bản cũ không hỗ trợ.
- Một vấn đề bảo mật cần bản sửa thay vì quay lại phiên bản có lỗ hổng.

### 7.3. Khi mitigation là bước đầu tiên

- Chưa rõ lỗi bắt nguồn từ code, config hay dependency.
- Cần dừng traffic vào candidate trước khi quyết định.
- Một feature cụ thể gây lỗi và có thể tắt bằng flag.
- Cần giới hạn write hoặc pause consumer để tránh dữ liệu sai.
- Cần thời gian xác minh trạng thái database trước khi rollback.

### 7.4. Bảng quyết định tham khảo

| Điều kiện | Hướng ưu tiên | Điều kiện kèm theo |
|---|---|---|
| Candidate gây lỗi, old version tương thích và đã biết ổn định | Rollback | Xác minh schema, message, session và config |
| Candidate gây lỗi, old version không tương thích dữ liệu mới | Roll-forward hoặc compatibility fix | Giữ traffic an toàn và tránh ghi thêm dữ liệu không đọc được |
| Lỗi chỉ nằm ở feature flag | Mitigation bằng cách tắt flag | Xác minh flag có hiệu lực trên mọi instance |
| Dependency bên ngoài đang lỗi | Mitigation/fallback | Không rollback code nếu nguyên nhân không nằm ở release |
| Data corruption đang diễn ra | Dừng writer liên quan, đánh giá repair/compensation | Bảo toàn log, snapshot và audit |
| Lỗi bảo mật do credential hoặc quyền | Revoke/rotate và cô lập | Có thể cần cả rollback code lẫn xử lý credential |
| Nguyên nhân chưa rõ nhưng tác động tăng nhanh | Pause rollout và giảm exposure | Đặt deadline mới để chọn phương án phục hồi |

Không có bảng nào thay thế đánh giá cụ thể. IC cần ghi rõ bằng chứng, rủi ro còn lại và lý do chọn phương án.

## 8. Quy trình quyết định theo timebox

Một quy trình mẫu có thể chia thành các mốc:

### T0: Phát hiện và mở incident

- Alert hoặc người vận hành phát hiện regression.
- Ghi thời điểm bắt đầu và release ID.
- Chỉ định IC, Technical Lead, Operator và Scribe.
- Xác định severity ban đầu.
- Dừng tự động tăng traffic nếu rollout đang tiếp tục và policy yêu cầu.

### T+2 phút: Xác nhận tín hiệu

- Kiểm tra metric tổng thể và theo version/cohort.
- Xác minh candidate thực sự đang nhận traffic.
- Kiểm tra health, error, latency và business signal.
- Loại trừ telemetry outage hoặc alert sai.
- Xác định nhóm người dùng/route bị ảnh hưởng.

### T+5 phút: Mitigation

- Pause rollout hoặc giảm traffic candidate.
- Tắt feature flag có liên quan nếu an toàn.
- Hạn chế write/consumer nếu có nguy cơ dữ liệu sai.
- Giao Data Owner xác minh trạng thái migration.
- Giao Technical Lead đánh giá rollback compatibility.

### T+8 phút: Quyết định phục hồi

- Technical Lead trình bày phương án và rủi ro.
- Data Owner xác nhận dữ liệu/schema có tương thích không.
- Service Owner đánh giá tác động nghiệp vụ.
- IC chọn rollback, roll-forward hoặc tiếp tục mitigation theo quyền được giao.
- Ghi quyết định, deadline và người thực hiện.

### Sau quyết định: Thực thi và xác minh

- Operator chạy runbook đã chọn.
- SRE theo dõi health, SLI/SLO và dependency.
- Data Owner kiểm tra invariant và trạng thái dữ liệu.
- Service Owner xác nhận luồng nghiệp vụ.
- IC quyết định có mở lại traffic hay tiếp tục giới hạn.

Các mốc T+2/T+5/T+8 chỉ là ví dụ. Hệ thống có RTO ngắn hơn cần timebox ngắn hơn; migration phức tạp có thể cần nhiều vòng đánh giá, nhưng mitigation khẩn cấp vẫn phải theo thời hạn riêng.

## 9. Escalation khi chưa có quyết định

Nếu đến deadline mà chưa đủ thông tin hoặc người có quyền chưa phản hồi, quy trình cần có hành động mặc định. Không nên để incident tự chờ.

### 9.1. Escalation path

Ví dụ:

1. Incident Commander gọi Technical Lead và Service Owner.
2. Nếu không có phản hồi trong thời hạn, chuyển đến on-call manager hoặc engineering manager.
3. Nếu có data integrity/security risk, gọi Data Owner hoặc Security Lead ngay, không chờ escalation thông thường.
4. Nếu không thể xác định rollback safety, giữ mitigation đang giảm tác động và không thực hiện hành động phá hủy dữ liệu.
5. Nếu severity tăng, nâng cấp incident level và kích hoạt nhóm phản ứng tương ứng.

### 9.2. Default action

Default action cần được quyết định trước trong runbook. Ví dụ:

- Khi thiếu telemetry: pause rollout, không tăng traffic.
- Khi candidate error tăng rõ và old version tương thích: giữ stable phục vụ traffic trong khi IC xác nhận rollback.
- Khi nghi ngờ data corruption: dừng writer hoặc luồng gây lỗi, bảo toàn evidence và gọi Data Owner.
- Khi nghi ngờ credential bị lộ: revoke/rotate theo security runbook và cô lập identity.

Default action không nên là “rollback mọi thứ” trong mọi tình huống. Nó cần phù hợp với failure mode và rủi ro.

### 9.3. Escalation không chuyển trách nhiệm vô hạn

Khi escalated, phải xác định người nhận có quyền quyết định hay chỉ cung cấp tư vấn. IC hiện tại vẫn duy trì điều phối cho đến khi người khác chính thức nhận vai trò. Cần ghi thời điểm handoff và những quyết định đã thực hiện.

## 10. Runbook cần chuẩn bị trước release

Runbook giúp người vận hành thực hiện hành động đúng trong điều kiện áp lực. Runbook phải đủ cụ thể để dùng được nhưng không nên giả định mọi incident có cùng nguyên nhân.

### 10.1. Thông tin tối thiểu

- Service, owner và on-call contact.
- Release ID, artifact digest và phiên bản trước.
- Config revision hiện tại và revision trước.
- Rollout strategy, traffic routing và feature flag.
- Dependency và schema/data changes liên quan.
- SLI/SLO và ngưỡng trigger.
- Điều kiện pause, rollback, roll-forward và stop.
- Lệnh hoặc thao tác được hỗ trợ cùng bước xác minh.
- Người có quyền phê duyệt.
- Cách liên hệ Data Owner, Security và stakeholder.

### 10.2. Mỗi thao tác phải có precondition và postcondition

Ví dụ thao tác rollback ứng dụng:

**Precondition**

- Artifact cũ còn trong registry.
- Digest đã được xác minh.
- Code cũ tương thích schema và message hiện tại.
- Config rollback còn hợp lệ.
- Traffic route có thể chuyển lại.

**Action**

- Triển khai digest cũ hoặc chuyển traffic theo runbook.
- Giữ migration state và dữ liệu theo kế hoạch riêng.

**Postcondition**

- Runtime identity khớp digest cũ.
- Readiness/health đạt.
- Error rate và latency trở về ngưỡng.
- Business transaction được xác minh.
- Không có queue backlog hoặc data invariant mới bị vi phạm.

### 10.3. Runbook phải được diễn tập

Chỉ có tài liệu chưa chứng minh quy trình thực hiện được. Nên diễn tập:

- Pause và resume rollout.
- Chuyển traffic về stable.
- Tắt feature flag.
- Rollback khi schema vẫn tương thích.
- Roll-forward khi schema không thể rollback.
- Handoff giữa IC và người thay thế.
- Khôi phục quyền truy cập khi credential bị revoke.

Diễn tập nên dùng staging hoặc môi trường game day được kiểm soát, có người quan sát và ghi lại thời gian thực tế.

## 11. Communication trong thời gian quyết định

Khi incident xảy ra, thông tin không rõ ràng có thể khiến nhiều nhóm thực hiện các hành động khác nhau. Communications Lead hoặc IC cần duy trì một nguồn trạng thái thống nhất.

### 11.1. Nội dung cập nhật

Một bản cập nhật ngắn nên có:

- Service và môi trường bị ảnh hưởng.
- Release/version liên quan.
- Thời điểm bắt đầu và phạm vi ảnh hưởng đã biết.
- Tác động người dùng/nghiệp vụ.
- Hành động đang thực hiện.
- Trạng thái quyết định: investigating, mitigated, rollback, roll-forward hoặc monitoring.
- Owner và thời điểm cập nhật tiếp theo.

Không suy đoán root cause khi chưa có bằng chứng. Có thể ghi “đang xác minh liệu regression có liên quan đến release X hay dependency Y” thay vì khẳng định nguyên nhân.

### 11.2. Nhịp cập nhật

Nhịp cập nhật phụ thuộc severity và audience. Incident nghiêm trọng có thể cần cập nhật vài phút một lần; sự cố ít ảnh hưởng có thể dùng khoảng thời gian dài hơn. Dù chưa có kết luận mới, cần thông báo trạng thái và mốc cập nhật tiếp theo để stakeholder không phải tự hỏi nhiều kênh.

### 11.3. Handoff rõ ràng

Khi đổi ca hoặc chuyển IC, handoff cần nêu:

- Severity và tác động hiện tại.
- Timeline và các hành động đã làm.
- Quyết định đã được chốt và quyết định còn mở.
- Risk/assumption chưa được xác minh.
- Người đang giữ từng đầu việc.
- Deadline tiếp theo và escalation path.

Không chuyển giao chỉ bằng một liên kết dashboard hoặc câu “đang xử lý”.

## 12. Ghi nhận decision log

Decision log giúp tránh tranh luận lặp lại và cung cấp bằng chứng cho post-incident review.

Mỗi quyết định nên ghi:

- Timestamp và incident ID.
- Người đề xuất và người quyết định.
- Severity tại thời điểm quyết định.
- Bằng chứng đã xem.
- Các phương án được cân nhắc.
- Rủi ro và giả định.
- Phương án được chọn và lý do.
- Người thực hiện và deadline.
- Điều kiện thành công/thất bại.
- Thời điểm đánh giá lại.

Ví dụ record:

~~~yaml
incident_id: INC-2026-1202-014
service: checkout-api
release_id: checkout-6.4.0
severity: SEV-2
decision:
  at: "2026-12-02T10:08:00Z"
  owner: incident-commander
  action: pause_canary_and_route_to_stable
  reason:
    - candidate_error_rate_above_threshold
    - checkout_success_rate_decreased
  executor: deployment-operator
  deadline: "2026-12-02T10:12:00Z"
  verify:
    - runtime_version
    - error_rate
    - checkout_success
    - queue_backlog
status: in_progress
~~~

Đây là ví dụ minh họa. Timestamp, severity, ID và hành động phải lấy từ incident thực tế. Không ghi secret, token hoặc dữ liệu cá nhân vào decision log.

### 12.1. Phân biệt decision log và incident timeline

Incident timeline ghi lại các sự kiện theo thời gian: alert, deploy, traffic shift, lỗi, pause, rollback và recovery. Decision log ghi lý do và người chịu trách nhiệm cho lựa chọn. Hai bản ghi liên kết với nhau nhưng không thay thế nhau.

## 13. Ví dụ: quyết định rollback hay roll-forward cho checkout-api

Giả sử checkout-api được triển khai phiên bản 6.4.0 với canary 10%. Sau 4 phút, dashboard cho thấy:

- Error rate của canary tăng từ 0,2% lên 1,1%.
- Checkout completion giảm 2 điểm phần trăm.
- p95 latency tăng 180 ms.
- Stable vẫn ở mức bình thường.

IC mở incident SEV-2, chỉ định Technical Lead, Operator, Data Owner và Scribe. Rollout được pause để không tăng exposure.

Technical Lead xác định regression nằm trong logic xử lý một loại coupon mới. Data Owner kiểm tra migration: phiên bản 6.4.0 đã thêm cột optional và backfill chưa bắt đầu; schema vẫn tương thích với 6.3.2. Feature flag coupon mới có thể tắt độc lập.

Trong decision window:

1. T+0: incident được mở, IC nhận điều phối.
2. T+2: metric xác nhận candidate là nguồn regression.
3. T+4: canary được pause và feature flag coupon mới bị tắt.
4. T+6: Data Owner xác nhận rollback code an toàn với schema hiện tại.
5. T+8: IC chọn rollback về 6.3.2.
6. Operator triển khai digest cũ và xác minh runtime.
7. SRE theo dõi error rate, latency và dependency.
8. Service Owner chạy business smoke test checkout.
9. IC đóng incident sau khi các điều kiện recovery đạt và giữ release 6.4.0 ở trạng thái blocked.

Nếu backfill đã chạy và phiên bản 6.3.2 không đọc được schema mới, quyết định có thể khác: giữ traffic ở stable nếu tương thích, tắt feature flag, sau đó roll-forward một bản sửa tương thích. Không được tự động đảo migration chỉ vì rollback binary.

Các con số trong ví dụ chỉ minh họa cách áp dụng timebox. Ngưỡng thực tế cần được xác định theo SLO và mức độ quan trọng của checkout.

## 14. Những lỗi thường gặp trong quyết định phục hồi

| Lỗi | Hậu quả | Cách cải thiện |
|---|---|---|
| Không đặt deadline quyết định | Điều tra kéo dài trong khi tác động tăng | Timebox theo severity và RTO |
| Chờ root cause hoàn chỉnh mới mitigation | Người dùng tiếp tục bị ảnh hưởng | Tách mitigation deadline và RCA deadline |
| Nhiều người cùng ra quyết định | Hành động mâu thuẫn hoặc lặp | Chỉ định IC và decision owner |
| Không có Data Owner tham gia | Rollback code có thể phá dữ liệu/schema | Đánh giá compatibility trước hành động |
| Operator tự chọn phương án ngoài runbook | Tăng rủi ro thao tác | Tách quyền quyết định và thực thi |
| Mặc định rollback trong mọi incident | Có thể không tương thích dữ liệu hoặc dependency | Dùng decision framework |
| Không có default action khi quá hạn | Incident chờ người có quyền phản hồi | Định nghĩa escalation và safe default |
| Pause rollout nhưng không có deadline tiếp theo | Mitigation tạm thời kéo dài | Ghi owner, thời điểm đánh giá lại |
| Không ghi decision log | Mất lý do và trách nhiệm của lựa chọn | Ghi timestamp, evidence, owner và outcome |
| Handoff thiếu thông tin | Ca sau lặp điều tra hoặc bỏ sót risk | Dùng handoff checklist |
| Coi deployment thành công là recovery hoàn tất | Business/data issue còn tồn tại | Xác minh runtime, SLI và business invariant |
| Không diễn tập runbook | Thời gian thao tác thực tế dài hơn dự kiến | Game day và đo recovery time |

## 15. Checklist trước và trong incident

### Chuẩn bị trước release

- [ ] Có service owner, on-call và incident commander path.
- [ ] Đã xác định severity model và decision window theo RTO/SLO.
- [ ] Có rollback/roll-forward runbook và precondition/postcondition.
- [ ] Có artifact, config và release trước đó để phục hồi.
- [ ] Data Owner đã đánh giá migration và compatibility.
- [ ] Có trigger tự động pause và điều kiện cần người phê duyệt.
- [ ] Có escalation path và default action.
- [ ] Có stakeholder communication channel.
- [ ] Runbook đã được diễn tập trong môi trường phù hợp.

### Khi incident xảy ra

- [ ] Chỉ định IC, Technical Lead, Operator, Data Owner và Scribe.
- [ ] Xác nhận severity, release ID và phạm vi ảnh hưởng.
- [ ] Pause/mitigate theo trigger và timebox.
- [ ] Thu thập metric theo version/cohort và runtime identity.
- [ ] Kiểm tra schema, migration, session, cache và message compatibility.
- [ ] Đánh giá rollback, roll-forward và mitigation.
- [ ] Ghi decision owner, executor, deadline và verification criteria.
- [ ] Escalate nếu gần hết decision window.

### Sau khi thực hiện

- [ ] Runtime đang chạy đúng artifact/config được chọn.
- [ ] Health, SLI/SLO và business flow đã được xác minh.
- [ ] Data invariant, queue và dependency ổn định.
- [ ] Stakeholder nhận được cập nhật trạng thái.
- [ ] Decision log và incident timeline đầy đủ.
- [ ] Có owner và deadline cho root-cause analysis.
- [ ] Có kế hoạch sửa lâu dài và ngăn tái diễn.

## 16. Đo lường hiệu quả ra quyết định

Một số chỉ số có thể dùng để đánh giá quy trình:

- **Time to acknowledge:** thời gian từ alert đến khi có người nhận điều phối.
- **Time to mitigation:** thời gian từ phát hiện đến khi tác động được giảm.
- **Decision latency:** thời gian từ lúc có tín hiệu đủ tin cậy đến quyết định rollback/roll-forward.
- **Time to recovery:** thời gian đến khi service và business flow trở lại ngưỡng.
- **Decision deadline adherence:** tỷ lệ incident có quyết định trong timebox.
- **Ownership coverage:** tỷ lệ đầu việc có owner, deadline và tiêu chí hoàn thành.
- **Escalation delay:** thời gian từ khi quá hạn đến khi escalation được kích hoạt.
- **Rollback/roll-forward success rate:** tỷ lệ hành động phục hồi đạt postcondition.
- **Repeat incident rate:** tỷ lệ sự cố lặp lại do cùng nguyên nhân hoặc thiếu hành động khắc phục.
- **Runbook exercise success:** tỷ lệ diễn tập hoàn thành trong mục tiêu thời gian.

Không nên dùng các chỉ số này để thúc ép nhóm rollback nhanh trong mọi tình huống. Chất lượng quyết định phải xét cả tốc độ, độ chính xác, tính an toàn dữ liệu và tác động người dùng. Một quyết định nhanh nhưng gây mất dữ liệu không phải là phục hồi thành công.

## 17. Kết luận

Giới hạn thời gian quyết định giúp đội ngũ giảm thời gian người dùng bị ảnh hưởng và tránh để incident kéo dài vì thiếu người chốt phương án. Timebox cần dựa trên severity, tốc độ tác động, SLO, RTO, data integrity và khả năng đảo ngược. Mitigation nên có deadline riêng và có thể diễn ra trước khi root cause được xác định đầy đủ.

Phân công IC, Technical Lead, Operator, Data Owner, Service Owner và Communications Lead giúp tách điều phối, đánh giá, thực thi và xác minh. Quyết định rollback hay roll-forward cần dựa trên compatibility của code, schema, dữ liệu, message và dependency. Mỗi hành động phải có owner, deadline, precondition, postcondition và decision log. Khi runbook được diễn tập và escalation path rõ ràng, nhóm có thể hành động nhanh hơn mà vẫn bảo vệ dữ liệu và khả năng phục hồi.
