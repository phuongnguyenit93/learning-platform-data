# Discovery evidence

Discovery evidence (bằng chứng khám phá) là thông tin có thể kiểm tra được, được thu thập trong quá trình nhận diện tài sản, điểm truy cập, dịch vụ, luồng giao tiếp và quan hệ phụ thuộc của hệ thống. Bằng chứng giúp trả lời một phát hiện dựa trên dữ liệu nào, được ghi nhận ở đâu và khi nào, có thể tin cậy đến mức nào, và cần xác minh thêm điều gì trước khi đưa ra quyết định.

Trong quản trị attack surface, một hostname xuất hiện trong DNS, một listener được ghi nhận trong cloud inventory, một request trong API gateway log hay một kết quả quét dịch vụ đều là quan sát. Để trở thành bằng chứng có thể sử dụng, quan sát cần được đặt trong ngữ cảnh: nguồn thu thập, phạm vi, thời điểm, phương pháp, định danh tài sản, giới hạn dữ liệu và cách bảo toàn bản ghi.

Bằng chứng tốt giúp nhóm bảo mật và chủ sở hữu tài sản phân biệt sự kiện thực tế với giả định, ưu tiên xác minh, giải thích quyết định và theo dõi kết quả xử lý. Bằng chứng yếu hoặc thiếu nguồn gốc có thể dẫn tới kết luận sai, mở rộng phạm vi không cần thiết hoặc bỏ sót một điểm truy cập đang hoạt động.

## 1. Vai trò của bằng chứng trong discovery có kiểm soát

Discovery có kiểm soát cần vừa tìm ra tài sản, vừa giải thích được cơ sở của từng phát hiện. Bằng chứng đóng vai trò cầu nối giữa dữ liệu quan sát và quyết định vận hành.

Bằng chứng hỗ trợ:

- **Xác nhận tài sản:** chứng minh một domain, endpoint, IP, workload hoặc dịch vụ đã được một nguồn ghi nhận.
- **Liên kết tài sản:** chỉ ra quan hệ giữa hostname, certificate, load balancer, backend, owner và dịch vụ.
- **Đánh giá exposure:** cho biết một điểm truy cập được quan sát từ nguồn hoặc vùng mạng nào.
- **Hiểu hành vi:** ghi nhận luồng kết nối, request, giao thức, thời gian và thành phần liên quan.
- **Theo dõi thay đổi:** so sánh trạng thái trước và sau khi một thuộc tính hoặc quan hệ thay đổi.
- **Hỗ trợ phân loại rủi ro:** cung cấp cơ sở để đánh giá dữ liệu, quyền, khả năng tiếp cận và tác động.
- **Chứng minh xử lý:** xác nhận một phát hiện đã được kiểm tra, khắc phục hoặc chấp nhận theo quy trình.
- **Hỗ trợ điều tra:** giữ lại dữ liệu đủ để tái dựng bối cảnh khi cần phân tích sự cố.

Cần phân biệt ba khái niệm:

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Observation | Một dữ liệu được nguồn ghi nhận | DNS log có truy vấn hostname tại một thời điểm |
| Evidence | Observation có nguồn gốc, phạm vi, thời gian và ngữ cảnh đủ để kiểm tra | Bản ghi DNS log kèm query time, resolver, client, source ID và giới hạn retention |
| Finding | Kết luận hoặc vấn đề được rút ra từ một hoặc nhiều bằng chứng | Hostname chưa có owner trong catalog và cần xác minh |

Một observation có thể chưa đủ để tạo finding. Một finding có thể cần nhiều bằng chứng độc lập. Không nên trình bày một suy đoán như sự thật đã được xác nhận.

## 2. Các loại bằng chứng discovery

Bằng chứng có thể đến từ nguồn cấu hình, nguồn vận hành, hoạt động khám phá, tài liệu và xác nhận của owner. Mỗi loại chứng minh một khía cạnh khác nhau.

| Loại bằng chứng | Ví dụ | Điều có thể hỗ trợ xác minh |
|---|---|---|
| Cấu hình khai báo | IaC, firewall rule, DNS zone, OpenAPI, Kubernetes manifest | Trạng thái dự kiến hoặc cấu hình đã khai báo |
| Trạng thái nền tảng | Cloud resource inventory, API gateway configuration, endpoint manager | Tài sản và cấu hình đang được nền tảng quản lý |
| Nhật ký vận hành | DNS query, firewall, proxy, WAF, audit log, flow log | Sự kiện hoặc hoạt động được ghi nhận trong khoảng thời gian |
| Quan sát mạng | Packet metadata, handshake, service banner trong phạm vi cho phép | Giao thức hoặc dịch vụ được quan sát tại vị trí thu thập |
| Kết quả khám phá chủ động | Kết quả kiểm tra host, port, service hoặc certificate | Phản hồi từ mục tiêu tại thời điểm và phạm vi kiểm tra |
| Dữ liệu công khai | Certificate Transparency, passive DNS, tài liệu công khai | Dấu vết đã được nguồn công khai ghi nhận |
| Tài liệu kiến trúc | Sơ đồ luồng dữ liệu, threat model, service catalog | Thiết kế, mục đích và quan hệ dự kiến |
| Xác nhận của owner | Phản hồi của nhóm vận hành, biên bản bàn giao, ticket | Mục đích, quyền sở hữu và trạng thái nghiệp vụ |
| Bằng chứng sau xử lý | Cấu hình sau thay đổi, log xác minh, kết quả kiểm tra lại | Hiệu quả của hành động khắc phục |

Cần ghi rõ cấu hình khai báo phản ánh ý định, trong khi log và trạng thái nền tảng phản ánh điều đã được ghi nhận hoặc triển khai. Hai loại có thể khác nhau. Ví dụ, IaC có thể khai báo một security group chỉ cho phép truy cập từ mạng quản trị, nhưng flow log cho thấy kết nối thực tế từ một subnet khác. Chênh lệch này là đầu mối cần điều tra.

## 3. Nguồn gốc và ngữ cảnh bằng chứng

Nguồn gốc (provenance) cho biết bằng chứng đến từ đâu và được tạo ra như thế nào. Không có provenance, người rà soát khó đánh giá tính trực tiếp, độ mới, phạm vi và khả năng tái kiểm tra.

Mỗi bằng chứng nên lưu các trường cơ bản:

- Evidence ID duy nhất.
- Loại bằng chứng và mô tả ngắn.
- Nguồn hoặc hệ thống tạo dữ liệu.
- Định danh tài sản hoặc luồng liên quan.
- Phạm vi thu thập: account, tenant, domain, subnet, môi trường hoặc vùng.
- Thời điểm sự kiện và thời điểm thu thập.
- Phương pháp thu thập: export cấu hình, log query, API read, passive observation hoặc scan được phê duyệt.
- Người hoặc service account thực hiện thu thập.
- Khoảng thời gian dữ liệu bao phủ.
- Giới hạn về sampling, retention, độ trễ hoặc visibility.
- Liên kết tới bản gốc hoặc vị trí lưu trữ được kiểm soát.
- Hash hoặc cơ chế kiểm tra toàn vẹn nếu cần.
- Quyền truy cập và thời hạn lưu giữ.

Thời điểm sự kiện và thời điểm thu thập có thể khác nhau. Một bản export ngày hôm nay có thể chứa cấu hình được tạo từ nhiều tháng trước. Một log được truy vấn hôm nay có thể phản ánh request xảy ra tuần trước. Cần ghi cả hai mốc khi chúng khác nhau.

Thời gian nên được chuẩn hóa, chẳng hạn ISO 8601 kèm timezone hoặc UTC. Khi nhiều nguồn dùng đồng hồ không đồng bộ, cần ghi nhận sai lệch có thể có. Điều này đặc biệt quan trọng khi đối chiếu DNS, cloud audit log, firewall và ứng dụng để dựng lại thứ tự sự kiện.

## 4. Bảo toàn tính toàn vẹn của bằng chứng

Bằng chứng có thể bị thay đổi, ghi đè, mất do retention hoặc bị tách khỏi ngữ cảnh. Tính toàn vẹn giúp người sử dụng biết dữ liệu có còn giống bản ghi được thu thập ban đầu hay không.

Một số biện pháp phù hợp:

1. Lưu bản gốc ở vị trí được kiểm soát và hạn chế chỉnh sửa.
2. Tạo bản làm việc riêng để chuẩn hóa, lọc hoặc phân tích.
3. Ghi nhận người hoặc quy trình đã thu thập và xử lý dữ liệu.
4. Dùng checksum hoặc hash như SHA-256 để phát hiện thay đổi ngoài dự kiến đối với artifact cần bảo toàn.
5. Ghi lại thời điểm tạo hash và liên kết hash với đúng phiên bản file.
6. Bật audit log cho thao tác đọc, xuất, sửa hoặc xóa nơi lưu trữ bằng chứng.
7. Dùng quyền tối thiểu, mã hóa khi lưu và khi truyền.
8. Có backup và thời hạn lưu giữ phù hợp với mục đích.

Hash giúp phát hiện thay đổi của nội dung, nhưng không chứng minh dữ liệu ban đầu là đúng hoặc nguồn thu thập đáng tin cậy. Một log sai vẫn có thể có hash hợp lệ. Vì vậy, cần kết hợp tính toàn vẹn với provenance, quyền truy cập nguồn và xác minh độc lập.

Không chỉnh sửa trực tiếp bản gốc để loại bỏ thông tin nhạy cảm. Nếu cần làm sạch token, cookie, địa chỉ cá nhân hoặc payload, hãy tạo bản dẫn xuất, ghi rõ quy tắc làm sạch và giữ bản gốc theo chính sách truy cập phù hợp. Bản dẫn xuất phải có liên kết tới Evidence ID của nguồn.

## 5. Đánh giá độ tin cậy của bằng chứng

Độ tin cậy không chỉ phụ thuộc vào việc nguồn có nổi tiếng hay không. Cần xem nguồn có trực tiếp quản lý tài sản, dữ liệu có mới không, phạm vi có đầy đủ không và kết quả có được nguồn khác xác nhận không.

Có thể đánh giá theo các chiều:

| Chiều đánh giá | Câu hỏi |
|---|---|
| Tính trực tiếp | Nguồn có quản lý tài sản hay chỉ quan sát gián tiếp? |
| Tính xác thực | Có biết hệ thống hoặc người tạo bản ghi không? |
| Độ mới | Bằng chứng phản ánh thời điểm nào? |
| Độ bao phủ | Có sampling, giới hạn vùng hoặc thiếu dữ liệu không? |
| Tính độc lập | Các nguồn xác nhận có độc lập hay cùng kế thừa một nguồn? |
| Tính toàn vẹn | Có bảo toàn bản gốc hoặc kiểm tra thay đổi không? |
| Tính liên quan | Bằng chứng có hỗ trợ đúng câu hỏi cần kết luận không? |
| Khả năng tái lập | Người khác có thể truy vấn hoặc kiểm tra lại theo cùng phạm vi không? |

Có thể sử dụng mức đánh giá tham khảo:

- **High:** nguồn quản lý trực tiếp, định danh rõ, thời điểm phù hợp, phạm vi đã biết và có thể tái kiểm tra.
- **Medium:** dữ liệu có liên quan nhưng còn một giới hạn, chẳng hạn chỉ quan sát gián tiếp hoặc thiếu xác nhận owner.
- **Low:** nguồn cũ, gián tiếp, thiếu phạm vi hoặc khó xác định nguồn gốc.
- **Unknown:** chưa đủ thông tin để đánh giá.

Đây là phân loại định tính, không phải xác suất thống kê. Ghi lý do cho mức đánh giá giúp người khác hiểu vì sao một bằng chứng được tin cậy hoặc cần xác minh thêm.

Một nguồn có thể đáng tin cậy cho một loại kết luận nhưng không đủ cho kết luận khác. Ví dụ, CT log có thể xác nhận một hostname từng xuất hiện trong chứng chỉ công khai, nhưng không chứng minh hostname hiện đang trỏ tới dịch vụ của tổ chức. Cần đánh giá độ tin cậy theo từng mệnh đề được hỗ trợ.

## 6. Liên kết bằng chứng với tài sản và finding

Một bằng chứng nên được liên kết với asset ID ổn định, thay vì chỉ dựa vào tên hiển thị hoặc IP. Tên miền có thể đổi IP; IP có thể được tái sử dụng; nhiều hostname có thể cùng trỏ tới một load balancer; một dịch vụ có thể có nhiều instance.

Khi liên kết, hãy ghi:

- Tài sản chính được bằng chứng đề cập.
- Tài sản hoặc thành phần liên quan.
- Quan hệ được quan sát: resolves-to, connects-to, routes-to, hosted-on, authenticated-by hoặc depends-on.
- Thời điểm quan hệ được xác nhận.
- Nguồn bằng chứng hỗ trợ quan hệ.
- Mức độ tin cậy và giới hạn.

Một finding có thể được hỗ trợ bởi nhiều Evidence ID. Ví dụ, finding “API preview chưa có owner trong catalog” có thể dựa trên WAF log xác nhận hostname đã nhận request, cloud inventory liên kết hostname với load balancer trong account, và kết quả đối chiếu catalog cho thấy chưa có hồ sơ tương ứng.

Cần phân biệt bằng chứng hỗ trợ và bằng chứng phản bác. Nếu owner xác nhận hostname thuộc nhà cung cấp hoặc môi trường thử nghiệm đã bị thu hồi, ghi nhận cả phản hồi đó và bằng chứng kiểm tra. Không chỉ giữ các dữ liệu củng cố giả thuyết ban đầu.

## 7. Mẫu hồ sơ evidence

Một hồ sơ có thể dùng cấu trúc sau:

| Trường | Mô tả |
|---|---|
| evidence_id | Định danh duy nhất |
| title | Tên ngắn của bằng chứng |
| evidence_type | Log, config, observation, scan result, owner confirmation |
| source_system | Hệ thống hoặc nguồn tạo bằng chứng |
| asset_ids | Các tài sản liên quan |
| scope | Phạm vi được quan sát |
| event_time | Thời điểm sự kiện xảy ra |
| collected_at | Thời điểm thu thập |
| collected_by | Người hoặc service identity thu thập |
| method | Phương pháp thu thập |
| source_reference | Liên kết tới bản gốc hoặc truy vấn có thể tái lập |
| integrity_hash | Hash của artifact nếu áp dụng |
| confidence | High, Medium, Low hoặc Unknown |
| limitations | Sampling, retention, missing fields hoặc visibility |
| handling | Classification, access group và retention |
| related_findings | Finding ID được hỗ trợ |
| status | Collected, reviewed, accepted, superseded hoặc archived |

Ví dụ bản ghi JSON:

~~~json
{
  "evidence_id": "EVD-2026-11-28-0042",
  "title": "Preview hostname observed in WAF logs",
  "evidence_type": "operational-log",
  "source_system": "edge-waf",
  "asset_ids": ["candidate-hostname-018"],
  "scope": "production-edge",
  "event_time": "2026-11-28T08:30:00Z",
  "collected_at": "2026-11-28T09:10:00Z",
  "collected_by": "security-discovery-reader",
  "method": "approved-log-export",
  "source_reference": "log-query-reference-0042",
  "integrity_hash": "sha256:example-digest",
  "confidence": "medium",
  "limitations": ["retention-window-limited"],
  "handling": {
    "classification": "internal",
    "retention": "according-to-policy"
  },
  "related_findings": ["FND-2026-0018"],
  "status": "reviewed"
}
~~~

Các ID và giá trị trong ví dụ chỉ mang tính minh họa. Không lưu token, mật khẩu, private key, cookie hoặc payload nhạy cảm trong hồ sơ. Liên kết tới kho bằng chứng cần được bảo vệ bằng quyền truy cập phù hợp.

## 8. Gói bằng chứng cho một phát hiện

Khi chuyển một finding cho owner hoặc nhóm xử lý, nên tạo gói bằng chứng đủ để người nhận hiểu và kiểm tra lại. Một gói cơ bản có thể gồm:

1. **Mô tả phát hiện:** điều gì được quan sát, tài sản nào liên quan và vì sao cần chú ý.
2. **Phạm vi:** domain, account, subnet, endpoint hoặc môi trường được xem xét.
3. **Thời điểm:** event time, collection time và khoảng thời gian dữ liệu bao phủ.
4. **Nguồn:** hệ thống tạo dữ liệu, Evidence ID và liên kết bản gốc.
5. **Quan sát cụ thể:** hostname, resource ID, flow, route hoặc cấu hình liên quan.
6. **Diễn giải:** kết luận nào được hỗ trợ và kết luận nào vẫn là giả thuyết.
7. **Giới hạn:** sampling, thiếu telemetry, dữ liệu cũ hoặc chưa xác minh ownership.
8. **Mức độ tin cậy:** High, Medium, Low hoặc Unknown cùng lý do.
9. **Hành động đề xuất:** xác minh owner, kiểm tra cấu hình, giới hạn exposure hoặc cập nhật catalog.
10. **Trạng thái xử lý:** người tiếp nhận, hạn phản hồi, quyết định và bằng chứng sau xử lý.

Gói bằng chứng cần đủ chi tiết để tái kiểm tra nhưng không chứa dữ liệu không cần thiết. Khi người nhận không có quyền truy cập nguồn gốc, cung cấp bản trích xuất đã được phê duyệt hoặc hướng dẫn yêu cầu quyền qua quy trình chính thức.

## 9. Bằng chứng trong các giai đoạn discovery

Loại bằng chứng cần thiết thay đổi theo mục tiêu.

| Hoạt động | Bằng chứng hữu ích | Câu hỏi cần trả lời |
|---|---|---|
| Domain discovery | DNS zone, CT log, passive DNS | Hostname đã được ghi nhận ở đâu và khi nào? |
| Cloud asset discovery | Resource inventory, audit event, tag | Resource ID thuộc account nào, trạng thái và owner ra sao? |
| Service discovery | Listener config, flow log, service telemetry | Dịch vụ nào đang giao tiếp và qua giao thức nào? |
| API discovery | API gateway route, OpenAPI, WAF log | Endpoint nào được khai báo hoặc đã nhận request? |
| Identity discovery | IAM policy, audit log, identity directory | Danh tính nào có quyền và quyền được cấp khi nào? |
| Network discovery | Firewall rule, route table, flow record | Nguồn và đích nào có thể hoặc đã kết nối? |
| Change detection | Snapshot trước/sau, audit event, deployment record | Thuộc tính nào đã thay đổi và bởi ai? |
| Validation | Kết quả kiểm tra trong phạm vi, cấu hình hiện tại, owner confirmation | Phát hiện có còn đúng và đã được xử lý chưa? |

Một bằng chứng có thể hỗ trợ nhiều hoạt động, nhưng phải giữ ngữ cảnh của lần thu thập. Không dùng một ảnh chụp cũ để khẳng định trạng thái hiện tại nếu tài sản có thể đã thay đổi.

## 10. Bảo vệ, chia sẻ và lưu giữ bằng chứng

Bằng chứng discovery có thể tiết lộ cấu trúc mạng, tên dịch vụ, địa chỉ quản trị, danh tính, phiên bản phần mềm và quan hệ tin cậy. Đây là dữ liệu có giá trị đối với cả đội bảo mật lẫn người có ý đồ tấn công.

Áp dụng các nguyên tắc:

- Phân loại bằng chứng theo độ nhạy cảm và mục đích sử dụng.
- Chỉ cấp quyền cho người cần xem để thực hiện nhiệm vụ.
- Mã hóa khi lưu trữ và truyền giữa các hệ thống.
- Bật audit log cho truy cập, tải xuống, thay đổi và xóa.
- Tách kho bản gốc khỏi bản phân tích hoặc bản đã làm sạch.
- Đặt retention theo chính sách và nghĩa vụ liên quan.
- Có quy trình legal hold hoặc bảo toàn dữ liệu khi điều tra yêu cầu.
- Kiểm soát xuất dữ liệu và chia sẻ cho nhà cung cấp hoặc đối tác.
- Xóa hoặc ẩn danh dữ liệu khi hết mục đích và hết thời hạn được phép.

Không lưu toàn bộ log vô thời hạn chỉ vì có thể hữu ích trong tương lai. Thời hạn lưu giữ cần cân bằng giữa khả năng điều tra, chi phí, quyền riêng tư và nghĩa vụ lưu trữ. Khi bằng chứng được dùng trong một vụ việc cần bảo toàn lâu hơn, ghi rõ lý do, người phê duyệt và thời điểm rà soát lại.

## 11. Quy trình xử lý bằng chứng và finding

Một quy trình đơn giản, có thể lặp lại:

1. **Collect:** thu thập từ nguồn được phép, giữ metadata và bản gốc.
2. **Register:** cấp Evidence ID và ghi provenance.
3. **Normalize:** chuẩn hóa thời gian, định danh và trường dữ liệu trong bản làm việc.
4. **Validate:** kiểm tra tính đầy đủ, tính toàn vẹn và phạm vi.
5. **Correlate:** liên kết với tài sản, quan hệ và bằng chứng khác.
6. **Assess:** đánh giá độ tin cậy, giới hạn và mệnh đề được hỗ trợ.
7. **Create finding:** mô tả phát hiện, rủi ro, phạm vi và hành động tiếp theo.
8. **Review:** owner hoặc reviewer xác nhận, phản hồi hoặc cung cấp bằng chứng bổ sung.
9. **Remediate:** thực hiện thay đổi đã được phê duyệt.
10. **Verify and close:** thu thập bằng chứng sau xử lý, cập nhật inventory và lưu quyết định.

Nếu bằng chứng bị thiếu, không nhất quán hoặc không đủ mới, finding nên giữ trạng thái cần xác minh. Không nâng mức chắc chắn chỉ vì nhiều người cùng lặp lại một kết luận dựa trên cùng một nguồn dữ liệu.

## 12. Sai lầm thường gặp

- **Không lưu nguồn gốc:** không biết ai thu thập, từ đâu và bằng cách nào.
- **Nhầm timestamp:** dùng thời điểm export làm thời điểm sự kiện xảy ra.
- **Dựa vào một nguồn duy nhất:** bỏ qua giới hạn của log, cấu hình hoặc dữ liệu công khai.
- **Coi hash là chứng minh tính đúng:** hash chỉ hỗ trợ phát hiện thay đổi nội dung.
- **Không giữ bản gốc:** bản đã lọc hoặc chỉnh sửa mất khả năng đối chiếu.
- **Thiếu phạm vi:** không biết dữ liệu phản ánh account, subnet hoặc khoảng thời gian nào.
- **Không ghi giới hạn:** sampling và retention khiến kết luận có vẻ chắc chắn hơn thực tế.
- **Chỉ lưu bằng chứng ủng hộ:** bỏ qua dữ liệu phản bác hoặc xác nhận của owner.
- **Đưa secret vào hồ sơ:** làm tăng nguy cơ lộ thông tin xác thực.
- **Đóng finding khi chỉ mới tạo ticket:** chưa có xác minh hoặc bằng chứng sau xử lý.
- **Lưu quá lâu hoặc chia sẻ quá rộng:** làm inventory và evidence repository trở thành nguồn rò rỉ thông tin.

## 13. Chỉ số đánh giá chất lượng evidence

Có thể theo dõi:

- **Tỷ lệ bằng chứng có provenance đầy đủ:** số bản ghi có nguồn, phạm vi, thời gian và phương pháp trên tổng số bằng chứng.
- **Tỷ lệ bằng chứng có liên kết asset ID:** cho biết khả năng liên kết phát hiện với tài sản.
- **Tỷ lệ bằng chứng có confidence và limitations:** phản ánh việc đánh giá chất lượng có được thực hiện.
- **Tỷ lệ artifact có kiểm tra toàn vẹn:** áp dụng cho loại bằng chứng cần bảo toàn nội dung.
- **Thời gian từ collection đến review:** đo tốc độ đưa bằng chứng vào sử dụng.
- **Tỷ lệ finding có nhiều nguồn hỗ trợ phù hợp:** cần tính đến tính độc lập của nguồn, không chỉ số lượng.
- **Tỷ lệ finding có bằng chứng sau xử lý:** đo khả năng xác minh kết quả khắc phục.
- **Tỷ lệ bằng chứng quá hạn retention được xử lý:** phản ánh kỷ luật quản lý dữ liệu.
- **Số finding bị thay đổi kết luận do bằng chứng không đầy đủ:** giúp cải thiện phương pháp thu thập.

Các chỉ số cần được phân tích theo loại tài sản, nguồn và mức độ quan trọng. Không nên tối ưu bằng cách yêu cầu hash cho mọi dòng log hoặc tạo quá nhiều artifact không có giá trị. Chọn kiểm soát theo rủi ro và nhu cầu tái kiểm tra.

## 14. Checklist thực hành

Khi thu thập hoặc rà soát discovery evidence, hãy kiểm tra:

- [ ] Nguồn dữ liệu có được phép sử dụng và nằm trong phạm vi đã xác định không?
- [ ] Bằng chứng có Evidence ID và mô tả rõ ràng không?
- [ ] Nguồn, phương pháp, người thu thập và thời điểm đã được ghi nhận chưa?
- [ ] Event time có được phân biệt với collection time không?
- [ ] Phạm vi, môi trường và giới hạn sampling hoặc retention đã được nêu chưa?
- [ ] Bằng chứng có liên kết với asset ID và finding phù hợp không?
- [ ] Có giữ bản gốc và tách biệt bản làm việc hoặc bản đã làm sạch không?
- [ ] Hash hoặc kiểm tra toàn vẹn có được áp dụng khi cần không?
- [ ] Confidence có giải thích dựa trên tính trực tiếp, độ mới và độ bao phủ không?
- [ ] Có ghi cả bằng chứng hỗ trợ, bằng chứng phản bác và phần chưa xác minh không?
- [ ] Secret, token, payload và dữ liệu cá nhân không cần thiết đã được loại khỏi bản chia sẻ chưa?
- [ ] Quyền truy cập, mã hóa, retention và audit log đã được thiết lập chưa?
- [ ] Finding đã có owner, hành động tiếp theo và thời hạn xử lý chưa?
- [ ] Sau khắc phục đã có bằng chứng xác minh và quyết định đóng finding chưa?

Discovery evidence giúp biến các quan sát rời rạc thành thông tin có thể kiểm tra và sử dụng để ra quyết định. Khi mỗi bằng chứng có nguồn gốc, thời gian, phạm vi, mức độ tin cậy và liên kết tới tài sản rõ ràng, tổ chức có thể giải thích vì sao một phát hiện được đưa ra, xác minh nó trong phạm vi phù hợp và chứng minh kết quả xử lý.
