# Evidence retention

## Mục tiêu

Giám sát bề mặt tấn công tạo ra nhiều loại bằng chứng: inventory tài sản, endpoint và cổng mạng, thay đổi cấu hình, luồng kết nối, log định danh, cảnh báo, kết quả quét, SBOM, quyết định xử lý và dữ liệu điều tra sự cố. Nếu bằng chứng bị xóa quá sớm, ghi đè, thiếu ngữ cảnh hoặc không thể chứng minh tính toàn vẹn, tổ chức khó xác định thay đổi đã xảy ra, tái dựng đường tấn công và xác minh biện pháp khắc phục.

Evidence retention là hoạt động xác định bằng chứng nào cần lưu, lưu ở đâu, trong bao lâu, ai được truy cập và cách bảo đảm tính toàn vẹn trong suốt vòng đời. Mục tiêu là duy trì đủ dữ liệu để phát hiện, điều tra, kiểm toán và cải tiến kiểm soát, đồng thời giới hạn việc lưu trữ dữ liệu không cần thiết.

Sau bài học, người học có thể:

- Phân loại bằng chứng giám sát theo mục đích và mức độ nhạy cảm.
- Thiết kế lịch lưu giữ theo rủi ro, yêu cầu nghiệp vụ và nghĩa vụ áp dụng.
- Bảo vệ tính toàn vẹn, nguồn gốc, thời gian và chuỗi bàn giao của bằng chứng.
- Quản lý quyền truy cập, bản sao, backup, legal hold và xóa an toàn.
- Kiểm tra khả năng truy xuất và sử dụng bằng chứng trong điều tra sự cố.

## 1. Vai trò của evidence retention

Một cảnh báo chỉ mô tả điều hệ thống phát hiện tại một thời điểm. Để hiểu sự kiện, đội bảo mật có thể cần biết trạng thái trước đó, thay đổi cấu hình, danh tính thực hiện, nguồn kết nối, artifact được triển khai và hành động khắc phục. Bằng chứng cần được lưu đủ lâu để tương quan sự kiện theo thời gian, phân tích xu hướng và xác nhận sự cố đã được xử lý.

Trong monitoring attack surface, bằng chứng thường trả lời các câu hỏi:

- Tài sản, endpoint, cổng hoặc dependency nào tồn tại tại thời điểm xảy ra sự kiện?
- Cấu hình và mức exposure đã thay đổi như thế nào, ai thực hiện và qua kênh nào?
- Danh tính nào truy cập tài nguyên, từ đâu, vào lúc nào và với quyền gì?
- Đường mạng hoặc luồng dữ liệu nào đã được sử dụng?
- Công cụ giám sát có hoạt động đầy đủ và đồng bộ thời gian không?
- Biện pháp containment/remediation đã được áp dụng và xác minh ra sao?
- Có thể tái dựng quyết định và chứng minh kết quả sau sự cố không?

Retention quá ngắn có thể làm mất dữ liệu cần cho điều tra; retention không giới hạn làm tăng chi phí, rủi ro riêng tư và phạm vi dữ liệu có thể bị lộ. Chính sách cần cân bằng nhu cầu bằng chứng với nguyên tắc tối thiểu hóa dữ liệu.

## 2. Phân loại bằng chứng cần lưu

Không phải mọi telemetry có cùng giá trị hoặc cùng thời hạn. Phân loại theo mục đích, độ nhạy cảm và khả năng cần dùng lại:

| Nhóm bằng chứng | Ví dụ | Mục đích |
|---|---|---|
| Asset/configuration inventory | Cloud resource, hostname, service, listener, security group và owner | Tái dựng trạng thái tài sản và baseline |
| Change/audit event | Commit, deploy, IAM change, firewall rule, API gateway update | Xác định ai thay đổi gì và khi nào |
| Network telemetry | Flow log, DNS, proxy, WAF, firewall và connection metadata | Tái dựng đường truy cập và exposure |
| Identity telemetry | Login, token issuance, privilege change, key creation và revoke | Xác định principal và hoạt động credential |
| Endpoint/runtime telemetry | Process, socket, EDR alert, container và workload event | Xác định hành vi trên host/workload |
| Security findings | Vulnerability scan, secret scan, SBOM, API discovery và policy violation | Theo dõi phát hiện và trạng thái xử lý |
| Incident evidence | Timeline, forensic image, packet capture, export log và analyst note | Điều tra, báo cáo và chain of custody |
| Response/remediation record | Containment action, ticket, approval, retest và recovery evidence | Chứng minh hành động và kết quả |
| Monitoring health | Agent heartbeat, ingestion delay, dropped event và pipeline error | Đánh giá độ đầy đủ và độ tin cậy của telemetry |

Tách dữ liệu vận hành thông thường khỏi bằng chứng điều tra có yêu cầu bảo toàn cao. Một log tổng hợp có thể đủ cho dashboard nhưng không đủ để tái dựng sự kiện. Với dữ liệu nhạy cảm hoặc bằng chứng có thể dùng trong quy trình pháp lý, áp dụng kiểm soát riêng theo chính sách của tổ chức.

## 3. Xây dựng retention schedule

Retention schedule xác định thời gian lưu và cách xử lý khi hết hạn cho từng nhóm dữ liệu. Không áp dụng một thời hạn duy nhất cho mọi log. Cần xem xét:

- Mục đích sử dụng: giám sát tức thời, điều tra sự cố, phân tích xu hướng hay kiểm toán.
- Mức rủi ro của tài sản và dữ liệu: public, internal, confidential hoặc restricted.
- Thời gian phát hiện thường gặp: sự cố có thể được phát hiện sau nhiều ngày hoặc nhiều tuần.
- Chu kỳ nghiệp vụ: batch, đối soát, mùa cao điểm và lịch triển khai.
- Yêu cầu hợp đồng, quy định và chính sách nội bộ áp dụng cho loại dữ liệu.
- Chi phí lưu trữ, tốc độ truy vấn, khả năng nén và bản sao.
- Khả năng dữ liệu chứa thông tin cá nhân, credential hoặc nội dung nhạy cảm.
- Nhu cầu bảo toàn đặc biệt khi có incident, investigation hoặc legal hold.

Ví dụ về cách thiết kế schedule nội bộ:

| Loại dữ liệu | Mục đích chính | Cách xác định thời hạn |
|---|---|---|
| Security alert và triage record | Điều phối và xử lý cảnh báo | Theo SLA, thời gian điều tra và nhu cầu phân tích tái diễn |
| Identity/cloud audit | Tái dựng hoạt động principal và thay đổi control plane | Theo mức đặc quyền, mức trọng yếu và nghĩa vụ áp dụng |
| Network flow/DNS/proxy | Tìm đường kết nối và exfiltration | Theo độ nhạy cảm tài sản, độ trễ phát hiện và dung lượng |
| Endpoint/EDR event | Điều tra hành vi process và host | Theo criticality, khả năng truy vấn và incident history |
| Asset/configuration snapshot | So sánh baseline và drift | Giữ các phiên bản cần cho vòng đời thay đổi và điều tra |
| Scan/SBOM/finding | Theo dõi trạng thái thành phần và remediation | Gắn với artifact lifecycle, release và yêu cầu kiểm toán |
| Incident evidence | Bảo toàn sự kiện cụ thể | Theo case policy, legal hold và phê duyệt của chủ sở hữu |
| Monitoring health | Chứng minh độ bao phủ nguồn | Theo chu kỳ đánh giá hiệu quả và thời gian phát hiện điểm mù |

Các khoảng thời gian cụ thể phải do tổ chức xác định dựa trên nghĩa vụ thực tế và đánh giá rủi ro. Bảng trên là khung thiết kế, không phải thời hạn pháp lý mặc định.

## 4. Bảo đảm nguồn gốc và tính toàn vẹn

Bằng chứng chỉ có giá trị khi có thể xác định nguồn và chứng minh dữ liệu không bị thay đổi ngoài kiểm soát. Mỗi bản ghi hoặc tập dữ liệu quan trọng nên có metadata:

- Evidence ID duy nhất và loại bằng chứng.
- Nguồn tạo: hệ thống, account, host, service, sensor hoặc người thu thập.
- Thời điểm sự kiện và thời điểm thu thập, kèm múi giờ hoặc chuẩn thời gian.
- Phạm vi: asset, environment, tenant, region và query/filter đã dùng.
- Công cụ, phiên bản, cấu hình và trạng thái sức khỏe nguồn.
- Người hoặc service thực hiện export, chuyển giao và lưu trữ.
- Checksum/hash, chữ ký hoặc cơ chế xác minh toàn vẹn phù hợp.
- Phân loại dữ liệu, quyền truy cập, retention class và legal hold status.

Đồng bộ thời gian giữa nguồn log bằng cơ chế thời gian tin cậy và giám sát sai lệch. Giữ cả event timestamp và ingestion timestamp để nhận diện log đến trễ. Nếu nguồn có thể ghi lại hoặc gửi trùng, ghi rõ cách xử lý deduplication mà vẫn giữ liên kết đến bản gốc.

Với bằng chứng điều tra, lưu bản gốc ở vùng chỉ đọc hoặc cơ chế immutable/WORM phù hợp. Tạo hash khi thu thập và xác minh lại sau khi chuyển, sao chép hoặc export. Ghi lại mọi thao tác truy cập và thay đổi metadata. Không chỉnh sửa trực tiếp bản gốc để thêm chú thích; lưu analyst note hoặc bản làm việc riêng có liên kết Evidence ID.

## 5. Chain of custody cho bằng chứng sự cố

Chain of custody là hồ sơ ghi nhận ai đã thu thập, truy cập, chuyển giao, sao chép và lưu giữ bằng chứng, vào thời điểm nào và với mục đích gì. Điều này đặc biệt quan trọng với packet capture, forensic image, dữ liệu xác thực, snapshot cloud và bản export có thể phục vụ điều tra chính thức.

Một bản ghi bàn giao nên có:

| Trường | Nội dung |
|---|---|
| Evidence ID | Định danh duy nhất và liên kết case |
| Description | Mô tả dữ liệu, tài sản và khoảng thời gian |
| Collector | Người hoặc service thu thập |
| Collection method | Công cụ, lệnh/quy trình và phiên bản |
| Timestamp | Thời điểm thu thập, timezone và đồng hồ nguồn |
| Integrity | Hash/checksum, chữ ký hoặc kết quả xác minh |
| Storage location | Kho lưu trữ được kiểm soát và phân loại |
| Transfer history | Người giao/nhận, thời điểm và mục đích |
| Access history | Người truy cập, hành động và kết quả |
| Retention/hold | Thời hạn, ngày rà soát và trạng thái hold |

Chỉ người có nhiệm vụ mới được truy cập bằng chứng nhạy cảm. Dùng kênh chuyển giao được bảo vệ, mã hóa khi truyền và lưu trữ, xác minh hash sau khi nhận. Không gửi forensic image, token hoặc log nhạy cảm qua kênh trao đổi thông thường.

## 6. Kiến trúc lưu trữ và phân tầng

Thiết kế lưu trữ theo tần suất truy cập và yêu cầu toàn vẹn:

- **Hot storage:** dữ liệu mới, cần truy vấn nhanh cho alerting, triage và điều tra đang diễn ra.
- **Warm storage:** dữ liệu cần truy vấn định kỳ, phân tích xu hướng hoặc điều tra hồi cứu.
- **Archive:** dữ liệu ít truy cập nhưng cần giữ theo retention schedule hoặc yêu cầu bảo toàn.
- **Evidence vault:** vùng riêng cho bằng chứng incident có kiểm soát truy cập chặt, audit và bảo toàn tính toàn vẹn.

Phân tầng cần bảo đảm khả năng truy xuất trong thời gian mục tiêu. Nếu archive mất nhiều giờ để khôi phục, quy trình incident response phải tính đến độ trễ đó. Kiểm tra định kỳ việc đọc lại dữ liệu, xác minh hash và phục hồi bản sao.

Áp dụng mã hóa khi truyền và khi lưu, quản lý khóa tách biệt, quyền truy cập theo vai trò và nguyên tắc tối thiểu. Tách quyền quản trị storage khỏi quyền điều tra để giảm nguy cơ một tài khoản có thể vừa sửa bằng chứng vừa xóa audit trail. Bật audit cho thao tác đọc, export, thay đổi policy và xóa.

## 7. Quyền truy cập và bảo vệ dữ liệu nhạy cảm

Bằng chứng có thể chứa địa chỉ IP, định danh người dùng, session ID, nội dung request, dữ liệu khách hàng, credential hoặc thông tin cấu trúc nội bộ. Chính sách retention phải đi cùng data classification và access control.

Các nguyên tắc cần áp dụng:

- Chỉ thu thập trường cần cho mục đích giám sát hoặc điều tra.
- Che hoặc loại bỏ token, password, cookie và dữ liệu nhạy cảm không cần lưu.
- Phân quyền theo vai trò: SOC, incident responder, auditor, system owner và storage admin.
- Dùng truy cập tạm thời có phê duyệt cho bằng chứng đặc biệt nhạy cảm.
- Ghi audit mọi lần đọc, export, chia sẻ và thay đổi quyền.
- Tách môi trường phân tích khỏi kho bằng chứng gốc.
- Kiểm soát bản sao khi export sang công cụ khác hoặc nhà cung cấp bên ngoài.
- Đánh giá lại quyền định kỳ và thu hồi quyền khi người dùng đổi vai trò.

Nếu cần chia sẻ bằng chứng cho nhà cung cấp hoặc bên điều tra bên ngoài, xác định mục đích, phạm vi, căn cứ chia sẻ, thời hạn, biện pháp bảo vệ và trách nhiệm xóa. Không gửi toàn bộ log khi chỉ cần một tập sự kiện đã lọc.

## 8. Backup, replication và xóa hết hạn

Retention thực tế phải tính đến mọi bản sao: primary storage, replica, backup, snapshot, cache, export, archive và bản sao ở công cụ downstream. Xóa bản chính không có nghĩa dữ liệu đã biến mất khỏi toàn bộ hệ thống.

Thiết kế vòng đời gồm:

1. Gán retention class ngay khi tạo hoặc ingest bằng chứng.
2. Đồng bộ policy với primary, replica, backup và archive.
3. Tự động đánh dấu dữ liệu sắp hết hạn và tạo báo cáo cho owner.
4. Kiểm tra legal hold hoặc incident hold trước khi xóa.
5. Xóa an toàn theo khả năng của storage và quản lý khóa mã hóa.
6. Ghi lại kết quả xóa, phạm vi, thời điểm và hệ thống đã xử lý.
7. Xác minh các bản sao downstream và backup hết hạn theo lịch riêng.

Nếu dùng crypto-shredding, phải bảo đảm khóa chỉ dùng cho dữ liệu thuộc phạm vi cần xóa và không còn bản sao khóa ở nơi khác. Với backup bất biến, dữ liệu có thể tồn tại đến khi hết chu kỳ backup; chính sách cần mô tả thời gian tồn tại tối đa và hạn chế truy cập trong thời gian đó.

Không xóa dữ liệu đang thuộc legal hold hoặc incident hold. Khi hold được gỡ, tính lại thời hạn dựa trên policy và ghi nhận người phê duyệt. Cần có quy trình ngoại lệ khi hệ thống không thể xóa đúng hạn và thông báo cho chủ sở hữu dữ liệu.

## 9. Legal hold và bảo toàn đặc biệt

Khi có sự cố nghiêm trọng, điều tra nội bộ, yêu cầu kiểm toán hoặc quy trình pháp lý, một số bằng chứng có thể cần được giữ lâu hơn lịch thông thường. Legal hold/incident hold phải có phạm vi cụ thể, owner, căn cứ, thời điểm bắt đầu, người phê duyệt và điều kiện kết thúc.

Khi kích hoạt hold:

- Xác định Evidence ID, hệ thống, tài khoản, khoảng thời gian và bản sao liên quan.
- Tạm dừng job xóa hoặc lifecycle policy trong phạm vi được chỉ định.
- Bảo toàn hash, metadata, audit và chain of custody.
- Hạn chế người có quyền thay đổi hoặc gỡ hold.
- Rà soát định kỳ xem phạm vi hold còn cần thiết không.
- Chỉ gỡ hold theo phê duyệt có lưu vết; sau đó áp dụng lại retention schedule.

Tránh áp dụng hold quá rộng khiến dữ liệu không liên quan bị lưu vô thời hạn. Nếu bằng chứng chứa dữ liệu cá nhân hoặc bí mật của bên thứ ba, phối hợp với các vai trò có thẩm quyền theo chính sách tổ chức để xác định cách bảo toàn và truy cập phù hợp.

## 10. Kiểm tra khả năng truy xuất và phục hồi

Một kho bằng chứng có thể chứa dữ liệu nhưng vẫn không hữu ích nếu không thể tìm hoặc đọc đúng lúc. Kiểm tra định kỳ:

- Có thể truy vấn theo Evidence ID, asset, principal, event time và incident ID không?
- Có thể tái dựng timeline từ nhiều nguồn với sai lệch thời gian đã biết không?
- Hash/checksum có được xác minh sau khi archive hoặc restore không?
- Log có đầy đủ metadata về nguồn, công cụ và phạm vi không?
- Người trực incident có quyền truy cập đúng lúc theo quy trình khẩn không?
- Backup và archive có thể phục hồi trong thời gian mục tiêu không?
- Có phát hiện được khoảng trống ingestion, dropped event và sensor offline không?
- Hành động xóa và hold có được ghi nhận, kiểm tra và báo cáo không?

Thực hiện diễn tập truy xuất bằng một case mẫu: chọn incident đã đóng, yêu cầu tái dựng một khoảng thời gian, lấy log identity/network/config, xác minh hash và lập timeline. Không dùng dữ liệu nhạy cảm thật ngoài phạm vi diễn tập được phê duyệt.

## 11. Ví dụ: điều tra thay đổi endpoint trái phép

Monitoring phát hiện một endpoint export mới được công bố trên hostname public. Đội ứng phó cần xác định ai đã tạo route, khi nào exposure thay đổi, những nguồn nào đã truy cập và dữ liệu nào có thể bị trả về.

Kho bằng chứng lưu API gateway audit, cloud control-plane event, DNS record history, WAF/access log, identity event và baseline endpoint trước/sau. Mỗi nguồn có event timestamp, ingestion timestamp, asset ID, region, query scope và source metadata. Incident responder tạo Evidence ID cho tập dữ liệu đã export, tính hash, lưu bản gốc trong evidence vault và ghi chain of custody khi chuyển cho nhóm điều tra.

Nhóm tương quan change event với commit và xác định listener được mở rộng ngoài change record đã phê duyệt. Access log cho thấy một số request từ nguồn không nằm trong mạng đối tác. Nhóm lưu bằng chứng liên quan, kiểm tra response metadata theo quyền được phép, thu hẹp listener và xác minh endpoint không còn truy cập từ vùng nguồn ngoài dự kiến.

Sau khi điều tra, dữ liệu được phân loại: audit và log vận hành tiếp tục theo retention schedule; tập bằng chứng liên quan incident được giữ theo hold; bản export tạm trong workspace điều tra được xóa theo quy trình sau khi xác nhận bản gốc đã được bảo toàn. Kết quả xóa và gỡ hold được lưu trong case record.

## 12. Chỉ số vận hành

Đánh giá chương trình retention bằng các chỉ số:

| Chỉ số | Ý nghĩa |
|---|---|
| Evidence source coverage | Tỷ lệ nguồn quan trọng có retention policy và metadata đầy đủ |
| Ingestion completeness | Tỷ lệ sự kiện nhận được so với nguồn phát hoặc ước lượng kiểm soát |
| Retention compliance | Tỷ lệ dữ liệu được lưu/xóa đúng lịch đã phê duyệt |
| Retrieval success | Tỷ lệ yêu cầu truy xuất/restore thành công |
| Integrity verification pass | Tỷ lệ tập bằng chứng vượt qua kiểm tra hash hoặc chữ ký |
| Chain-of-custody completeness | Tỷ lệ evidence case có đầy đủ lịch sử thu thập và bàn giao |
| Legal hold accuracy | Tỷ lệ hold có owner, phạm vi, phê duyệt và rà soát |
| Expired data backlog | Dung lượng hoặc số bản ghi quá hạn chưa xử lý |
| Access review completion | Tỷ lệ quyền truy cập kho bằng chứng được rà soát đúng lịch |

Theo dõi chi phí lưu trữ cùng với mức độ sử dụng và rủi ro. Không giảm retention chỉ để tiết kiệm chi phí nếu chưa đánh giá tác động điều tra và nghĩa vụ liên quan. Cũng không coi tỷ lệ lưu lâu là thành công nếu dữ liệu không có mục đích hoặc không thể truy xuất.

## 13. Những lỗi thường gặp

- **Một thời hạn cho mọi log:** không phản ánh khác biệt giữa telemetry thường, audit và incident evidence. Phân loại theo mục đích và rủi ro.
- **Không lưu metadata nguồn:** khó xác định ai thu thập, lúc nào và bằng công cụ nào. Gắn provenance ngay khi ingest.
- **Không xác minh tính toàn vẹn:** dữ liệu có thể bị sửa mà không phát hiện. Dùng hash/chữ ký và audit storage.
- **Chỉ bảo vệ bản chính:** replica, backup và export có thể vẫn chứa dữ liệu. Quản lý toàn bộ vòng đời bản sao.
- **Không kiểm tra legal hold:** job xóa tự động có thể xóa bằng chứng cần bảo toàn. Hold phải được kiểm tra trước khi xóa.
- **Giữ mọi thứ vô thời hạn:** tăng chi phí và rủi ro riêng tư. Đặt mục đích, retention class và quy trình xóa.
- **Lưu secret trong log:** tạo nguồn credential exposure mới. Mask hoặc loại bỏ trước khi lưu.
- **Không kiểm tra restore:** archive có thể hỏng hoặc thiếu quyền truy cập. Diễn tập truy xuất định kỳ.
- **Quyền quản trị quá rộng:** một người có thể sửa hoặc xóa bằng chứng. Tách vai trò và audit thao tác.
- **Không ghi chain of custody:** khó chứng minh lịch sử bàn giao. Dùng Evidence ID và transfer record thống nhất.

## 14. Checklist evidence retention

- [ ] Phân loại alert, audit, network, identity, asset, finding và incident evidence.
- [ ] Xác định mục đích, owner, data classification và retention class cho từng nguồn.
- [ ] Xây dựng retention schedule theo rủi ro, nghiệp vụ và nghĩa vụ áp dụng.
- [ ] Ghi source, event time, ingestion time, scope, tool version và Evidence ID.
- [ ] Bảo vệ integrity bằng hash/chữ ký và lưu bản gốc có kiểm soát.
- [ ] Dùng chain of custody cho bằng chứng điều tra và bàn giao.
- [ ] Mã hóa dữ liệu, phân quyền tối thiểu và audit mọi thao tác truy cập.
- [ ] Tính cả replica, backup, archive, cache và bản export.
- [ ] Kiểm tra legal hold/incident hold trước khi xóa hết hạn.
- [ ] Có quy trình xóa an toàn và bằng chứng xác nhận xóa.
- [ ] Diễn tập truy xuất, restore và xác minh integrity định kỳ.
- [ ] Theo dõi ingestion completeness, retrieval success, retention compliance và access review.

## Kết luận

Evidence retention duy trì khả năng tái dựng thay đổi và sự cố trên bề mặt tấn công trong khoảng thời gian cần thiết. Chính sách hiệu quả phân loại dữ liệu theo mục đích, đặt thời hạn dựa trên rủi ro và nghĩa vụ áp dụng, bảo vệ nguồn gốc cùng tính toàn vẹn, đồng thời quản lý quyền truy cập, bản sao, hold và xóa an toàn. Kiểm tra khả năng truy xuất và phục hồi thường xuyên giúp bằng chứng sẵn sàng khi cần điều tra mà vẫn giới hạn dữ liệu được lưu giữ.
