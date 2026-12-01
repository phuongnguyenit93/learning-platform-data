# Xác định tuyến hỗ trợ khẩn cấp và thông tin cần cung cấp

Khi một dependency hoặc dịch vụ của nhà cung cấp gặp sự cố, đội vận hành cần biết phải liên hệ ai, qua kênh nào, theo mức độ nào và cung cấp những thông tin gì để yêu cầu được tiếp nhận nhanh. Một danh sách email chung hoặc số hotline không đủ để chứng minh khả năng hỗ trợ. Tuyến hỗ trợ phải phản ánh đúng hợp đồng, giờ phục vụ, severity, entitlement, service đang dùng và quyền của người liên hệ. Gói thông tin ban đầu cũng cần đủ để vendor xác định tenant/account, khu vực, thời điểm, triệu chứng, tác động và bằng chứng kỹ thuật mà không phải hỏi đi hỏi lại.

Xác định tuyến hỗ trợ khẩn cấp là quá trình xây dựng đường đi từ người phát hiện sự cố đến đúng nhóm nội bộ, service owner, vendor support và người có thẩm quyền quyết định. Quy trình cần nêu điều kiện kích hoạt, thứ tự escalation, kênh liên lạc, mục tiêu phản hồi theo hợp đồng, cách mở case, cách cập nhật và cách chuyển cấp khi vendor không phản hồi. Thông tin gửi đi cần có cấu trúc, được làm sạch dữ liệu nhạy cảm và gắn với incident record nội bộ.

Trong module DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS, chủ đề này giúp đánh giá khả năng vận hành dịch vụ khi phụ thuộc vào bên ngoài. SERVICE_NAME mô tả việc đánh giá readiness trước production từ ownership, SLI/SLO, capacity, alert, runbook đến incident response; SERVICE_NAME_DESCRIBE nhấn mạnh quyết định ORR dựa trên bằng chứng để triển khai và bàn giao an toàn. Vì vậy, service owner cần chứng minh đội trực có thể huy động đúng người và nhà cung cấp, đồng thời cung cấp được dữ liệu có ích trong giới hạn bảo mật và quyền riêng tư.

## Mục tiêu của tuyến hỗ trợ khẩn cấp

Một tuyến hỗ trợ được thiết kế tốt cần đạt các mục tiêu sau:

- **Reachability:** người trực có thể liên hệ được đúng đầu mối trong khung giờ cần thiết.
- **Correct routing:** yêu cầu được gửi đến nhóm chịu trách nhiệm cho đúng sản phẩm, region, account và loại sự cố.
- **Contract awareness:** người mở case biết mức hỗ trợ, severity, thời gian phản hồi và điều kiện entitlement.
- **Actionable context:** vendor nhận đủ thông tin để bắt đầu phân loại và điều tra.
- **Continuity:** case được theo dõi xuyên ca, có owner nội bộ và không phụ thuộc vào một cá nhân.
- **Escalation:** có đường chuyển cấp khi không nhận được phản hồi, tác động tăng hoặc mục tiêu phục hồi bị đe dọa.
- **Evidence and audit:** trao đổi, quyết định, file đính kèm và thời điểm liên hệ được lưu trong incident record.
- **Data protection:** chỉ chia sẻ dữ liệu cần thiết, qua kênh được phép và với người nhận phù hợp.

Tuyến vendor support là một phần của incident response nội bộ, không thay thế ownership của dịch vụ. Vendor có thể chịu trách nhiệm khắc phục nền tảng họ cung cấp, nhưng service owner vẫn phải đánh giá tác động người dùng, điều phối workaround, bảo vệ dữ liệu và quyết định khi nào mở lại traffic.

## Phân biệt các tuyến hỗ trợ

Không phải mọi sự cố đều cần gọi vendor. Nhóm cần xác định lỗi thuộc service nội bộ, dependency được quản lý, nhà cung cấp bên ngoài hay một tổ hợp nhiều thành phần.

| Tuyến | Trường hợp sử dụng | Người chịu trách nhiệm chính |
|---|---|---|
| Service on-call | Triệu chứng trong ứng dụng hoặc thành phần do nhóm sở hữu | Primary on-call của service |
| Platform/domain on-call | Cloud account, cluster, network, database platform, identity hoặc observability dùng chung | Owner của domain nền tảng |
| Security response | Nghi ngờ compromise, credential exposure, truy cập trái phép hoặc audit tampering | Security on-call theo incident policy |
| Vendor support | Lỗi sản phẩm/dịch vụ do nhà cung cấp vận hành hoặc cần quyền hỗ trợ của họ | Vendor case owner nội bộ |
| Account/customer success route | Vấn đề entitlement, quota, billing, account lock hoặc điều phối thương mại | Account owner hoặc vendor manager |
| Executive escalation | Tác động nghiêm trọng, kéo dài, cần nguồn lực hoặc quyết định cấp tổ chức | Service owner, duty manager hoặc leadership theo policy |

Một incident có thể cần nhiều tuyến đồng thời. Ví dụ, API lỗi do managed database không sẵn sàng: service on-call xác nhận tác động và giữ incident ownership; DBA/platform team kiểm tra cấu hình và kết nối; vendor support điều tra control plane hoặc hạ tầng do họ quản lý. Không đợi vendor trả lời mới bắt đầu các bước giảm tác động nằm trong quyền kiểm soát nội bộ.

### Tuyến hỗ trợ nội bộ phải đứng trước vendor escalation

Trước khi mở case, cần biết ai xác nhận rằng dependency thực sự liên quan và ai có quyền đại diện tổ chức liên hệ vendor. Điều này giúp tránh việc nhiều kỹ sư mở các case trùng lặp, gửi dữ liệu không nhất quán hoặc tạo cam kết với vendor ngoài thẩm quyền.

Luồng nội bộ tối thiểu cần xác định:

1. Primary on-call nhận page và mở incident record.
2. Technical lead hoặc domain owner xác nhận dependency nghi vấn và phạm vi ảnh hưởng.
3. Vendor case owner kiểm tra service plan, account, support entitlement và contact route.
4. Incident commander hoặc service owner quyết định mức escalation theo impact và policy.
5. Người được ủy quyền mở case, cung cấp evidence và giữ liên lạc với vendor.
6. Scribe liên kết vendor case ID, mốc thời gian, phản hồi và quyết định vào incident record.

Với incident nghiêm trọng, các bước có thể diễn ra song song để tiết kiệm thời gian. Runbook cần cho phép primary hoặc incident commander kích hoạt vendor route khi đáp ứng điều kiện, thay vì tạo một hàng đợi phê duyệt không cần thiết. Tuy nhiên, quyền đại diện account và quyền chia sẻ dữ liệu phải được định nghĩa trước.

## Lập danh mục nhà cung cấp và support entitlement

Tuyến hỗ trợ chỉ đáng tin khi thông tin nhà cung cấp còn hiệu lực và khớp với dịch vụ đang vận hành. Vendor inventory nên được liên kết với dependency inventory và service catalog.

### Thông tin cần lưu cho mỗi vendor

| Trường | Nội dung cần xác định |
|---|---|
| Vendor/legal entity | Tên nhà cung cấp và pháp nhân ký hợp đồng |
| Product/service | Sản phẩm, edition, module hoặc dịch vụ đang sử dụng |
| Internal owner | Người quản lý quan hệ và người chịu trách nhiệm kỹ thuật |
| Account identifiers | Customer/account/tenant/project/subscription ID được phép chia sẻ |
| Contract reference | Hợp đồng, order form, support plan và phụ lục liên quan |
| Entitlement | Mức support, số lượng case, quyền phone/chat, premium support hoặc TAM nếu có |
| Coverage hours | 24/7, business hours, regional hours, ngày nghỉ và timezone |
| Severity mapping | Cách vendor phân loại mức độ và điều kiện nâng mức |
| Response target | Mục tiêu phản hồi ban đầu theo hợp đồng/plan |
| Contact channels | Portal, hotline, email, support chat hoặc account escalation |
| Escalation contacts | Support manager, duty manager, account team hoặc executive route |
| Data handling | Loại dữ liệu được gửi, khu vực xử lý và kênh truyền được phép |
| Renewal/expiry | Ngày gia hạn, hết hạn, thay đổi entitlement hoặc đầu mối hợp đồng |
| Last verified | Ngày gần nhất kiểm tra route, số điện thoại và quyền mở case |

Không lưu mật khẩu, API key, secret hoặc thông tin thanh toán đầy đủ trong vendor inventory. Account ID và contract reference có thể nhạy cảm; giới hạn quyền truy cập theo vai trò. Credential để đăng nhập support portal phải được quản lý trong hệ thống identity/secret được phê duyệt.

### Xác minh entitlement trước khi incident xảy ra

Service owner cần biết dịch vụ có support plan nào và plan đó áp dụng cho account, product và region nào. Một tổ chức có thể có nhiều account hoặc subscription với mức hỗ trợ khác nhau. Không giả định gói premium của một account tự động bao phủ mọi project.

Kiểm tra:

- Hợp đồng và support plan còn hiệu lực.
- Product/edition/region đang dùng nằm trong phạm vi.
- Người trực hoặc case owner có quyền mở và theo dõi case.
- Severity cao có được dùng hotline/phone bridge hay chỉ portal.
- Response target là thời gian phản hồi đầu tiên hay thời gian khắc phục.
- Có điều kiện cần cung cấp diagnostics hoặc quyền truy cập tạm thời không.
- Có giới hạn số case, maintenance window hoặc điều kiện loại trừ nào không.
- Có yêu cầu account verification hoặc authorized contact không.

Response target không phải cam kết thời gian resolution trừ khi hợp đồng nêu rõ. Ghi riêng response, update cadence, workaround target và resolution commitment nếu có. Không hứa với stakeholder rằng vendor sẽ khắc phục trong một thời hạn chỉ dựa trên thời gian phản hồi ban đầu.

### Severity của nội bộ và severity của vendor

Severity nội bộ phản ánh tác động đến dịch vụ/người dùng; severity của vendor có thể dùng taxonomy khác. Cần xây dựng mapping trước, kèm điều kiện và người có thẩm quyền xác nhận.

| Severity nội bộ tham khảo | Tình huống | Vendor severity cần yêu cầu | Hành động |
|---|---|---|---|
| Critical / SEV-1 | Dịch vụ cốt lõi gián đoạn diện rộng, mất dữ liệu hoặc rủi ro an ninh nghiêm trọng | Mức cao nhất theo vendor policy, dùng hotline/urgent route nếu entitlement cho phép | Mở case ngay, gọi kênh khẩn cấp, yêu cầu incident coordination và cập nhật theo nhịp |
| High / SEV-2 | Chức năng quan trọng suy giảm, SLO burn nhanh, workaround hạn chế | Mức nghiêm trọng tương ứng với service impact | Mở case ưu tiên, cung cấp evidence, yêu cầu owner và checkpoint |
| Moderate / SEV-3 | Tác động giới hạn, có workaround và còn trong mục tiêu dịch vụ | Mức standard/normal theo taxonomy vendor | Portal case hoặc support channel phù hợp, theo dõi theo lịch |
| Low / SEV-4 | Câu hỏi, lỗi nhỏ hoặc yêu cầu thông tin không gây tác động khẩn cấp | Mức low/informational | Ticket thông thường hoặc account support |

Đây chỉ là mapping mẫu. Phải dùng tên severity và điều kiện của vendor thực tế. Nếu vendor không có mức tương ứng, ghi rõ mức gần nhất và yêu cầu case owner xác nhận priority. Không hạ severity nội bộ chỉ vì vendor phân loại thấp hơn; giữ incident severity theo tác động thực tế và escalation riêng nếu cần.

## Thiết kế tuyến liên hệ khẩn cấp

Một contact matrix cần cho người trực biết kênh chính, kênh dự phòng, giờ hỗ trợ và thông tin cần chuẩn bị. Thông tin phải có thể truy cập trong lúc SSO, email hoặc hệ thống chính đang bị gián đoạn nếu đó là một phần của failure scenario.

### Các kênh liên hệ thường gặp

| Kênh | Ưu điểm | Hạn chế và lưu ý |
|---|---|---|
| Support portal | Có case ID, lịch sử, file đính kèm và trạng thái | Có thể cần SSO/entitlement; không phải lúc nào phù hợp cho SEV-1 |
| Emergency hotline | Nhanh khi cần người tiếp nhận trực tiếp | Cần đúng account/plan, timezone, ngôn ngữ và quy trình xác minh |
| Support chat | Trao đổi nhanh và gửi link/reference | Cần lưu transcript hoặc tóm tắt vào incident record |
| Email support | Phù hợp trao đổi không khẩn cấp hoặc gửi tài liệu | Có thể chậm; tránh gửi dữ liệu nhạy cảm nếu chưa được phép |
| Account manager/TAM | Điều phối quan hệ, nâng mức và tìm đúng chuyên gia | Không thay thế kênh mở case chính thức trừ khi hợp đồng quy định |
| Vendor status page | Kiểm tra sự cố đã công bố | Thông tin có thể chưa đầy đủ hoặc không phản ánh riêng tenant |
| Dedicated incident bridge | Phối hợp đa bên trong sự cố lớn | Cần người điều phối, quyền tham gia và quy tắc chia sẻ dữ liệu |

### Contact matrix

Mỗi vendor cần có contact matrix gồm:

- Kênh chính theo severity và loại yêu cầu.
- Kênh khẩn cấp ngoài giờ.
- Support portal URL hoặc entry point nội bộ đã được xác minh.
- Hotline và mã quốc gia nếu được phép lưu.
- Authorized contact và cách xác minh người gọi.
- Account/tenant reference cần cung cấp.
- Support hours và timezone.
- Backup contact nếu kênh chính không khả dụng.
- Account manager/TAM hoặc escalation manager.
- Quy trình mở bridge hoặc mời vendor vào incident channel.
- Owner nội bộ chịu trách nhiệm case.

Không đưa số điện thoại hoặc địa chỉ liên hệ chưa xác minh vào runbook. Contact phải được kiểm tra định kỳ và sau mỗi lần gia hạn/thay đổi hợp đồng. Nếu thông tin chỉ nằm trong inbox của một nhân viên, khả năng hỗ trợ khẩn cấp không được bảo đảm.

### Contact path phải có fallback

Kênh chính có thể bị gián đoạn cùng với dependency đang lỗi. Ví dụ, support portal dùng identity provider của vendor đang gặp outage; email doanh nghiệp bị gián đoạn; số hotline không hỗ trợ account ở region hiện tại. Xác định ít nhất một đường thay thế được phê duyệt và cách xác minh danh tính qua đường đó.

Fallback có thể là hotline theo entitlement, account escalation, alternate portal identity hoặc quy trình qua vendor duty manager. Không dùng tài khoản cá nhân, mạng xã hội hoặc kênh không được tổ chức phê duyệt để gửi dữ liệu production. Nếu cần liên hệ qua phương án khẩn cấp, chỉ chia sẻ thông tin tối thiểu và chuyển toàn bộ nội dung cần lưu về incident record chính sau đó.

## Khi nào cần mở case hoặc gọi vendor?

Không phải mọi metric bất thường đều cần mở case. Quyết định nên dựa trên dependency evidence, impact, urgency, khả năng tự xử lý và quyền kiểm soát của tổ chức.

Các trigger thường gặp:

- Dependency vendor đang unavailable hoặc degraded và ảnh hưởng đến user journey.
- Error rate, latency, availability hoặc queue age cho thấy SLO có nguy cơ bị vi phạm do dependency.
- Vendor control plane, API, region hoặc shared service có dấu hiệu lỗi.
- Replication, backup, storage hoặc managed database có lỗi vượt khả năng xử lý nội bộ.
- Security advisory hoặc dấu hiệu compromise liên quan đến sản phẩm/vendor.
- Quota, rate limit, certificate, entitlement hoặc account restriction chặn chức năng quan trọng.
- Vendor thay đổi hoặc bảo trì ngoài kế hoạch gây ảnh hưởng production.
- Nhóm cần vendor thực hiện hành động chỉ họ có quyền, ví dụ kiểm tra hạ tầng managed service hoặc khôi phục control plane.
- Cần bảo toàn bằng chứng hoặc xác nhận phạm vi sự cố từ nhà cung cấp.

Trước khi mở case, xác minh những gì nhóm có thể kiểm tra an toàn: status page, health endpoint, request ID, error code, region, thời điểm và thay đổi gần đây. Không trì hoãn escalation khi tác động nghiêm trọng hoặc thời gian phản ứng ngắn; có thể mở case sớm với dữ kiện ban đầu và bổ sung evidence sau.

### Quy tắc không chờ đủ nguyên nhân gốc

Case khẩn cấp có thể bắt đầu khi nhóm đã xác nhận triệu chứng và dependency nghi vấn, dù chưa biết root cause. Hãy ghi rõ phần đã xác minh và phần đang điều tra. Tránh khẳng định vendor gây ra sự cố khi chỉ có tương quan thời gian với một status page hoặc một lỗi API.

### Khi không nên mở vendor case

- Tín hiệu chưa có tác động và đang nằm trong ngưỡng vận hành bình thường.
- Lỗi thuộc cấu hình hoặc code nội bộ đã được xác nhận và có thể xử lý an toàn.
- Yêu cầu thuộc account/billing nhưng đang được gửi nhầm đến technical support.
- Case trùng đã tồn tại và chưa có thông tin mới; nên cập nhật case hiện tại.
- Chưa có quyền chia sẻ thông tin hoặc chưa xác định được account/service liên quan.

Các trường hợp này vẫn có thể cần ticket nội bộ, watch item hoặc yêu cầu account support theo đúng tuyến. Không dùng tiêu chí “không có root cause” để trì hoãn một case có impact thật.

## Gói thông tin cần cung cấp cho vendor

Gói thông tin tốt giúp support engineer hiểu sự cố mà không phải yêu cầu lại những dữ kiện cơ bản. Nội dung cần ngắn gọn ở phần đầu, có evidence chi tiết đính kèm và phân biệt fact với hypothesis.

### 1. Thông tin định danh dịch vụ và entitlement

- Tên tổ chức/customer theo hợp đồng.
- Account, tenant, subscription, project hoặc support contract reference.
- Product, edition, service plan và feature đang sử dụng.
- Region, zone, endpoint hoặc cluster liên quan.
- Environment: production, staging hoặc môi trường khác.
- Service/component và phiên bản nếu biết.
- Authorized contact, callback method và timezone.
- Case ID cũ hoặc incident/vendor reference có liên quan.

Chỉ gửi identifier cần thiết qua kênh được phép. Không gửi password, API token, private key, secret, session cookie hoặc thông tin thanh toán đầy đủ để chứng minh entitlement.

### 2. Tóm tắt tác động

Mô tả:

- Điều gì không hoạt động hoặc đang suy giảm.
- Thời điểm bắt đầu và thời điểm phát hiện.
- User journey, API, tenant, region hoặc nhóm người dùng bị ảnh hưởng.
- Tỷ lệ hoặc số lượng request/giao dịch bị ảnh hưởng nếu có.
- SLI/SLO liên quan và mức tiêu thụ error budget nếu đã tính.
- Phạm vi đã xác nhận và phạm vi chưa rõ.
- Workaround đang dùng, chức năng bị giới hạn và rủi ro còn lại.
- Mức severity nội bộ và lý do cần vendor hỗ trợ ngay.

Không chỉ ghi “service down”. Ví dụ tốt hơn: “Từ 10:14 UTC, orders-api tại region-a nhận timeout khi gọi managed database; checkout success giảm từ baseline 99,8% xuống 71% trong cửa sổ 10 phút; region-b chưa ghi nhận ảnh hưởng; read-only order history vẫn hoạt động.”

### 3. Triệu chứng và lỗi quan sát được

Thu thập:

- Error message và error code đã làm sạch.
- Request/correlation ID, trace ID hoặc vendor operation ID.
- HTTP status, protocol error hoặc database error class.
- Thời lượng, tần suất và pattern của lỗi.
- Endpoint, API operation, resource ID hoặc component liên quan.
- Metric/graph có cửa sổ thời gian và timezone.
- Log/trace đã redact dữ liệu nhạy cảm.
- Kết quả synthetic test hoặc health check.
- Kết quả kiểm tra từ nhiều client/region nếu có.

Giữ lại sample đại diện, không gửi hàng triệu dòng log. Nếu cần nhiều dữ liệu, hỏi vendor về secure upload method, giới hạn kích thước, retention và người có quyền truy cập.

### 4. Bối cảnh thay đổi gần đây

Liệt kê những thay đổi có thể liên quan:

- Release/build/artifact version.
- Config, feature flag, IAM/policy hoặc certificate change.
- Network/DNS/routing change.
- Database schema, migration, index hoặc replication change.
- Quota/limit, scaling, capacity hoặc maintenance event.
- Thay đổi vendor-side đã công bố hoặc support notice.
- Thời điểm thay đổi và kết quả rollback nếu đã thực hiện.

Nêu rõ thay đổi nào đã xác nhận và thay đổi nào chỉ là giả thuyết. Không đính kèm toàn bộ diff chứa secret hoặc thông tin nội bộ không liên quan.

### 5. Những bước đã thực hiện và kết quả

Vendor cần biết nhóm đã kiểm tra gì để tránh lặp lại:

- Health/status check và thời điểm chạy.
- Test kết nối, DNS, TLS, authentication hoặc API.
- Kiểm tra từ region/zone khác.
- Failover, retry, scale, rollback hoặc chuyển traffic đã thực hiện.
- Thay đổi tạm thời đang có hiệu lực.
- Kết quả trước/sau hành động.
- Các giả thuyết đã loại trừ.
- Điều kiện khiến nhóm dừng thao tác hoặc cần vendor can thiệp.

Ghi rõ người thực hiện và thời điểm. Nếu một thao tác có thể thay đổi trạng thái production, liên kết change/incident record và approval liên quan.

### 6. Yêu cầu cụ thể đối với vendor

Tránh chỉ yêu cầu “please investigate”. Hãy nêu câu hỏi hoặc hành động cần vendor xác nhận:

- Xác nhận service/region/control plane có incident đã biết không.
- Kiểm tra request ID hoặc operation ID cụ thể.
- Xác minh quota, throttling, storage, replication hoặc backend health.
- Xác nhận maintenance, deployment hoặc thay đổi vendor-side.
- Cung cấp workaround được hỗ trợ và rủi ro của nó.
- Xác nhận có cần thu thập diagnostics bổ sung hay không.
- Cung cấp incident bridge hoặc technical owner khi severity cao.
- Cho biết next update time và điều kiện escalation.

Một case có câu hỏi rõ giúp vendor điều phối đúng nhóm chuyên môn và giúp incident commander đánh giá phản hồi có giải quyết được vấn đề hay không.

## Cấu trúc vendor incident packet

Có thể chuẩn bị một packet thống nhất để dùng cho portal, hotline hoặc email được phê duyệt. Packet nên có phần tóm tắt ngắn và danh sách evidence reference; không nhất thiết gửi tất cả file ngay lần đầu.

| Phần | Nội dung |
|---|---|
| Header | Internal incident ID, requested vendor severity, opened time UTC, internal owner |
| Customer/account | Contract/account/tenant reference và authorized contact |
| Product scope | Product, edition, region, resource và environment |
| Impact summary | User journey, blast radius, SLI/SLO và business impact |
| Timeline | Detection, first impact, changes, actions và escalation |
| Symptoms | Error code, request ID, sample trace và metric |
| Recent changes | Release/config/network/data/vendor event liên quan |
| Troubleshooting | Kiểm tra đã chạy, kết quả và giả thuyết đã loại trừ |
| Workaround | Mitigation hiện tại, giới hạn và rủi ro |
| Ask | Câu hỏi cụ thể, hỗ trợ cần thiết và mức phản hồi mong đợi |
| Evidence links | Link dashboard/log/trace đã được kiểm soát quyền |
| Data handling | Phân loại dữ liệu, redaction và secure upload reference |
| Next checkpoint | Người theo dõi, thời điểm cập nhật tiếp theo và escalation trigger |

### Mẫu tóm tắt mở case

Một yêu cầu hỗ trợ có thể được trình bày theo cấu trúc sau:

    Subject: [SEV-1] Production impact on product/service in region
    Internal incident: INC-ID
    Customer/account reference: approved-account-id
    Product/plan: product-and-support-plan
    Environment: Production
    First observed: UTC timestamp
    Current impact: user journey, scope, rate and affected region
    Symptoms: error codes, request IDs and representative examples
    Recent changes: release/config/network changes with timestamps
    Checks performed: test, result and evidence reference
    Mitigation: current workaround and remaining risk
    Request to vendor:
      1. Confirm known incident or backend degradation for this region/resource.
      2. Investigate the supplied operation/request identifiers.
      3. Provide supported mitigation and next update time.
    Internal owner: name/team and callback route
    Next checkpoint: UTC timestamp

Không đưa placeholder hoặc dữ liệu giả vào case thật. Nếu một trường chưa biết, ghi “unknown” và thời điểm dự kiến cập nhật; không đoán account ID, severity hoặc nguyên nhân.

## Bảo vệ dữ liệu khi gửi diagnostics

Log và trace có thể chứa email, IP, user ID, payload, query parameter, access token, session ID hoặc dữ liệu giao dịch. Vendor support không mặc nhiên được phép nhận toàn bộ dữ liệu production. Trước khi chia sẻ, xác định mục đích, loại dữ liệu, người nhận, kênh và phạm vi tối thiểu.

### Nguyên tắc data minimization

- Chỉ gửi sample liên quan đến triệu chứng và cửa sổ thời gian cần điều tra.
- Redact secret, token, password, cookie, private key và credential.
- Mask hoặc pseudonymize identifier người dùng khi vendor không cần biết danh tính thật.
- Loại bỏ payload và field không liên quan.
- Dùng request ID/correlation ID thay cho toàn bộ nội dung request nếu đủ để truy vết.
- Giới hạn số bản ghi, kích thước file và thời gian log.
- Không gửi production database dump nếu chưa có phê duyệt và phương án bảo vệ phù hợp.
- Dùng secure upload/portal được tổ chức phê duyệt, không dùng link public.

### Kiểm tra trước khi upload

Người gửi cần xác nhận:

1. Vendor và support team có được phép nhận loại dữ liệu này theo hợp đồng/policy không?
2. Kênh upload có mã hóa, xác thực và giới hạn người truy cập không?
3. File có secret, PII, payment data hoặc dữ liệu khách hàng không?
4. Redaction có làm mất dữ kiện cần thiết để điều tra không?
5. File có metadata hoặc tên chứa thông tin nhạy cảm không?
6. Có thể cung cấp sample nhỏ hơn hoặc query fingerprint thay thế không?
7. Có thời hạn lưu/xóa và cách thu hồi link sau khi case đóng không?

Nếu chưa rõ quyền chia sẻ, hỏi Security/Privacy/Legal owner theo incident policy. Trong incident nghiêm trọng, có thể mở case trước bằng summary và request ID đã làm sạch, sau đó gửi diagnostics chi tiết qua secure channel khi được xác nhận. Không trì hoãn việc thông báo vendor về outage chỉ vì chưa chuẩn bị xong toàn bộ log.

### Chain of custody và evidence

Với sự cố bảo mật hoặc tranh chấp dữ liệu, giữ bản gốc trong evidence store nội bộ có quyền hạn chế. Ghi hash, thời điểm export, người export, công cụ và thao tác redaction nếu policy yêu cầu. Vendor chỉ nhận bản đã được phê duyệt; ghi rõ file nào đã gửi, cho ai, khi nào và theo case ID nào.

Không chỉnh sửa bản gốc để làm gọn. Tạo bản chia sẻ đã redact riêng và giữ mapping/reference nội bộ theo policy. Nếu vendor yêu cầu dữ liệu bổ sung, ghi mục đích và phê duyệt trước khi gửi.

## Quy trình mở case và điều phối vendor

Một workflow rõ giúp case không bị bỏ quên sau khi portal báo submitted.

### Bước 1: Xác nhận impact và dependency

Primary on-call xác nhận triệu chứng, service, region, user journey và SLI/SLO. Technical lead kiểm tra dependency map, request/trace ID và thay đổi gần đây. Nếu chưa chắc nguyên nhân, ghi hypothesis và mức độ tin cậy.

### Bước 2: Xác định route và entitlement

Vendor case owner tra contact matrix, support plan, coverage hours, severity mapping và authorized contact. Với SEV-1/SEV-2, dùng kênh khẩn cấp theo hợp đồng nếu điều kiện đáp ứng. Không dùng email thông thường khi plan yêu cầu hotline hoặc portal riêng.

### Bước 3: Mở case và ghi reference

Gửi summary và thông tin định danh tối thiểu. Ghi vendor case ID, thời điểm gửi, kênh, severity vendor, người tiếp nhận và response target. Liên kết case với internal incident ID.

### Bước 4: Thiết lập nhịp cập nhật

Yêu cầu vendor xác nhận owner, next update time, dữ kiện cần bổ sung và điều kiện chuyển cấp. Nội bộ ghi checkpoint theo severity và incident policy. Nếu vendor chưa có kết luận, vẫn tiếp tục cập nhật impact và mitigation.

### Bước 5: Điều tra song song và quản lý action

Technical lead tiếp tục kiểm tra các phần nội bộ; vendor điều tra thành phần họ kiểm soát. Mỗi action có owner, deadline, expected result và evidence. Tránh để nhiều nhóm cùng thực hiện một thay đổi có thể xung đột.

### Bước 6: Escalate khi cần

Nếu không có phản hồi theo response target, tác động tăng, vendor không cung cấp technical owner hoặc workaround không đủ, kích hoạt escalation path. Ghi thời điểm, người được gọi, kết quả và bước tiếp theo. Response target bị trễ là một dữ kiện để escalation, không tự động chứng minh vendor đã vi phạm hợp đồng; việc xác định breach cần owner hợp đồng/Legal xem xét.

### Bước 7: Xác minh workaround và phục hồi

Không áp dụng workaround vendor đề xuất nếu chưa hiểu tác động đến dữ liệu, bảo mật, consistency và rollback. Service owner/IC xác nhận thẩm quyền, technical lead đánh giá điều kiện và người thực hiện ghi kết quả. Sau khi vendor báo resolved, nội bộ vẫn phải xác minh SLI/SLO, business flow và data integrity.

### Bước 8: Đóng case và lưu hồ sơ

Ghi resolution summary, root cause nếu được xác nhận, workaround/fix, thời điểm phục hồi, action còn mở và vendor follow-up. Đóng case vendor không đồng nghĩa đóng internal incident. Chuyển việc còn lại sang problem/change record với owner và deadline.

## Theo dõi case và escalation khi vendor không phản hồi

Vendor case cần một owner nội bộ duy nhất chịu trách nhiệm theo dõi, dù nhiều kỹ sư cùng điều tra. Owner duy trì trạng thái, checkpoint, contact và yêu cầu tiếp theo; IC vẫn giữ quyền điều phối incident tổng thể.

### Trạng thái case nên theo dõi

| Trạng thái | Ý nghĩa | Việc cần làm |
|---|---|---|
| Draft | Đang chuẩn bị thông tin | Xác minh scope, entitlement và data handling |
| Submitted | Case đã gửi | Ghi case ID và kiểm tra delivery |
| Acknowledged | Vendor xác nhận nhận case | Ghi owner, severity, response target và next update |
| Investigating | Vendor đang điều tra | Theo dõi yêu cầu evidence và cập nhật nội bộ |
| Waiting on customer | Vendor chờ thông tin từ tổ chức | Giao owner, deadline và trả lời qua secure channel |
| Mitigation proposed | Vendor đề xuất workaround | Đánh giá risk, approval, test và rollback |
| Monitoring | Đã có thay đổi, cần quan sát | Kiểm tra SLI/SLO, data integrity và recurrence |
| Resolved | Vendor xác nhận xử lý | Nội bộ xác minh và ghi resolution evidence |
| Closed | Case kết thúc theo quy trình vendor | Lưu hồ sơ và follow-up còn lại |
| Escalated | Đã chuyển cấp | Theo dõi người nhận, thời hạn và kết quả escalation |

### Điều kiện escalation

Kích hoạt escalation khi một hoặc nhiều điều kiện xảy ra:

- Không nhận được acknowledgement trong response target hoặc thời gian nội bộ đã đặt.
- Vendor không cung cấp technical owner hoặc next update time.
- Severity vendor không phản ánh impact nội bộ và chưa có cách xử lý khác.
- Tác động lan rộng, SLO burn tăng nhanh hoặc RTO có nguy cơ bị vượt.
- Workaround được đề xuất không an toàn hoặc không thể thực hiện.
- Case bị chuyển nhóm nhiều lần mà không có tiến triển.
- Vendor yêu cầu dữ liệu vượt phạm vi được phép chia sẻ.
- Có dấu hiệu security/privacy incident hoặc ảnh hưởng dữ liệu cần escalation riêng.
- Sự cố lặp lại hoặc ảnh hưởng nhiều customer/account/region.

### Các cấp escalation

1. **Support queue/engineer:** xác nhận case và điều tra ban đầu.
2. **Vendor duty manager/technical lead:** khi thiếu tiến triển, owner hoặc cần phối hợp đa nhóm.
3. **Account manager/TAM/support manager:** khi cần ưu tiên, entitlement hoặc điều phối tổ chức.
4. **Vendor incident leadership/executive route:** khi tác động nghiêm trọng, kéo dài hoặc cần quyết định nguồn lực cấp cao.
5. **Contract/commercial/legal route:** khi cần đánh giá nghĩa vụ, service credit, thông báo hoặc tranh chấp theo hợp đồng.

Không bỏ qua các cấp nếu hợp đồng quy định trình tự cụ thể, trừ khi emergency route cho phép. Với SEV-1, nhiều cấp có thể được kích hoạt song song theo policy. Ghi rõ ai có quyền yêu cầu escalation và ai tiếp tục giữ internal incident ownership.

### Vendor không phản hồi hoặc portal không khả dụng

Nếu kênh chính không hoạt động:

- Dùng fallback contact đã xác minh.
- Ghi lại thời điểm và kết quả thử từng kênh.
- Kiểm tra vendor status page hoặc incident communication đã công bố.
- Liên hệ account/TAM/duty manager theo route đã được phê duyệt.
- Duy trì workaround và bảo vệ dữ liệu trong phạm vi nội bộ.
- Escalate đến service owner/duty manager nếu response delay đe dọa RTO/SLO.
- Ghi rõ phần phụ thuộc vendor và rủi ro còn lại trong incident update.

Không giả định status page xanh nghĩa là tenant không bị ảnh hưởng. Cũng không giả định vendor im lặng đồng nghĩa họ đang xử lý. Cần có acknowledgement hoặc xác nhận từ đầu mối có trách nhiệm.

## Điều phối workaround và thay đổi do vendor đề xuất

Vendor có thể đề xuất đổi endpoint, restart managed component, rotate credential, failover region, tăng quota hoặc chạy lệnh diagnostics. Những thao tác này có thể ảnh hưởng production và dữ liệu.

Trước khi thực hiện, xác định:

- Ai có thẩm quyền phê duyệt trong tổ chức?
- Thay đổi tác động đến component, region, tenant và user journey nào?
- Có ảnh hưởng data consistency, encryption, access, network hoặc compliance không?
- Có backup/snapshot hoặc recovery point phù hợp không?
- Có thể rollback không? Nếu không, forward recovery là gì?
- Cần maintenance window hoặc traffic drain không?
- Có thể test trên staging/canary hoặc scope nhỏ trước không?
- Điều kiện dừng và validation sau thay đổi là gì?
- Ai ghi lại command, operation ID, timestamp và kết quả?

Vendor support không tự động có quyền thực hiện mọi thay đổi trên account của khách hàng. Quyền truy cập support, remote session hoặc temporary role cần được cấp theo policy, scope và thời hạn. Sau phiên hỗ trợ, thu hồi quyền và review audit theo quy trình.

### Không nhầm workaround với resolution

Workaround có thể khôi phục một phần chức năng nhưng để lại backlog, dữ liệu pending hoặc rủi ro. Ghi rõ trạng thái dịch vụ đang degraded, giới hạn còn lại, thời hạn chấp nhận và action khắc phục lâu dài. Chỉ tuyên bố resolved khi tiêu chí nội bộ đạt, không chỉ khi vendor đóng alert của họ.

## Quản lý giao tiếp và thông tin cập nhật

Vendor case owner nên đồng bộ thông tin với IC và communications lead. Nội dung kỹ thuật gửi vendor có thể chi tiết hơn thông báo khách hàng, nhưng phải cùng dựa trên facts đã xác nhận.

Mỗi cập nhật vendor nên nêu:

- Internal incident ID và vendor case ID.
- Severity/priority hiện tại và lý do thay đổi nếu có.
- Impact mới, phạm vi đã xác nhận và phần chưa rõ.
- Hành động đã thực hiện cùng kết quả.
- Câu hỏi hoặc evidence vendor đang cần.
- Workaround và rủi ro còn lại.
- Next update time và escalation owner.

Không gửi cho vendor thông tin khách hàng hoặc business impact chi tiết hơn mức cần thiết. Không chuyển tiếp nguyên văn trao đổi nội bộ, giả thuyết chưa xác minh hoặc nội dung privileged. Nếu vendor yêu cầu phát ngôn hoặc xác nhận nghĩa vụ với khách hàng, chuyển đến Communications/Legal owner.

### Cập nhật stakeholder nội bộ

IC hoặc communications lead cần nêu rõ:

- Vendor case đã mở hay chưa và case ID.
- Vendor đã acknowledge chưa, severity họ gán và next update.
- Nhóm nào đang điều tra, ai giữ ownership nội bộ.
- Workaround đang có và giới hạn.
- Tác động đến RTO/SLO và quyết định tiếp theo.
- Điều kiện escalation nếu vendor không phản hồi.

Tránh chỉ nói “đang chờ vendor”. Cần nêu việc nội bộ vẫn đang làm và checkpoint tiếp theo.

## Bảo mật và quyền truy cập trong hỗ trợ vendor

Hỗ trợ vendor có thể cần quyền xem log, mở remote session, truy cập tenant hoặc chạy diagnostics. Mọi quyền này cần được quản lý như một production access path.

Các kiểm soát cần có:

- Chỉ người được ủy quyền mở case và cấp quyền support.
- Dùng danh tính vendor riêng biệt, không chia sẻ tài khoản nội bộ.
- Xác minh danh tính nhân viên support và ticket/session reference.
- Cấp quyền tối thiểu, theo resource/action và có thời hạn.
- Giám sát phiên hỗ trợ, audit action và thu hồi quyền sau khi kết thúc.
- Không cấp quyền đọc dữ liệu nhạy cảm nếu không cần để xử lý.
- Không gửi credential qua email/chat; dùng secret manager hoặc kênh secure được duyệt.
- Ghi nhận dữ liệu được chia sẻ, mục đích, người nhận và thời điểm.
- Phối hợp Security/Privacy/Legal khi có data breach, PII hoặc cross-border access.

Nếu vendor cần truy cập production, yêu cầu họ mô tả mục đích, người tham gia, quyền cần thiết, thời hạn và thao tác dự kiến. Tổ chức cần có khả năng kết thúc session và xác minh quyền đã bị thu hồi. Không để support access tồn tại vô thời hạn sau khi case đóng.

## Mẫu vendor contact và case record

YAML sau minh họa cách lưu tuyến hỗ trợ và thông tin case. Đây không phải schema bắt buộc của một sản phẩm cụ thể; tổ chức có thể ánh xạ vào service catalog, vendor register hoặc incident platform.

    vendor_support:
      vendor: managed-database-provider
      product: managed-database
      internal_owner: database-platform-owner
      service_owner: orders-service-owner
      entitlement:
        plan: approved-support-plan
        account_reference: approved-account-reference
        coverage: 24x7
        timezone: UTC
        response_target: contract-defined
      contacts:
        primary:
          channel: support-portal
          reference: approved-portal-entry
        emergency:
          channel: contract-approved-hotline
          reference: restricted-contact-record
        escalation:
          - role: vendor-duty-manager
            reference: restricted-contact-record
          - role: account-manager
            reference: restricted-contact-record
      severity_mapping:
        internal_critical: vendor-highest-supported-priority
        internal_high: vendor-high-priority
      verification:
        last_tested: YYYY-MM-DD
        verified_by: vendor-case-owner
        next_review: YYYY-MM-DD

    vendor_case:
      internal_incident_id: INC-0001
      vendor_case_id: CASE-REFERENCE
      opened_at: YYYY-MM-DDTHH:MM:SSZ
      opened_by: authorized-case-owner
      internal_severity: SEV-1
      vendor_severity: vendor-confirmed-priority
      product_region: region-reference
      impact_summary: Short verified impact statement
      evidence:
        - type: redacted-log-sample
          reference: restricted-evidence-reference
          approved_for_sharing: true
        - type: request-id-list
          reference: restricted-evidence-reference
          approved_for_sharing: true
      status: acknowledged
      vendor_owner: support-engineer-reference
      next_update_at: YYYY-MM-DDTHH:MM:SSZ
      escalation:
        required: false
        reason: null
      internal_owner: incident-case-owner

Các giá trị trong ví dụ là placeholder. Không lưu số điện thoại, account identifier hoặc contact riêng tư trong repository công khai. Contact thực tế nên nằm trong hệ thống có kiểm soát quyền. Response target phải trỏ đến hợp đồng/plan đã xác minh, không dùng một con số giả định.

## Ví dụ: managed database gây ảnh hưởng production

Giả sử orders-api tại region-a bắt đầu timeout khi mở connection đến managed database. Checkout success giảm rõ rệt; region-b chưa bị ảnh hưởng. Nhóm chưa xác định được lỗi nằm ở network path, quota hay backend của vendor.

### Xác minh và mở case

Primary on-call mở internal incident, ghi timestamp UTC, request ID, region, database resource reference và SLI/SLO. Technical lead kiểm tra DNS/TLS, connection pool, recent deployment và vendor status page. Các kết quả được phân loại fact/hypothesis.

Vendor case owner xác nhận support plan 24/7 áp dụng cho đúng account và region, sau đó mở case qua emergency route theo policy. Case summary nêu impact, thời điểm bắt đầu, error class, sample request ID, thay đổi gần đây và các bước đã thực hiện. Log sample được redact và gửi qua secure upload được phê duyệt.

### Điều phối trong lúc chờ vendor

IC giữ ownership incident. Nhóm ứng dụng giảm concurrency và giữ traffic trong giới hạn an toàn; DBA kiểm tra replica/connection state; vendor được yêu cầu xác nhận backend health và quota. Mỗi action có owner, deadline và kết quả. Vendor case ID được liên kết với incident record.

Nếu vendor không acknowledge theo response target hoặc SLO burn tăng nhanh, case owner gọi duty manager/account escalation; IC đồng thời gọi service owner để đánh giá failover hoặc degraded mode. Không chờ vendor mới thực hiện mitigation nội bộ đã được phê duyệt.

### Xác minh phục hồi và đóng case

Vendor báo backend đã phục hồi, nhưng nhóm tiếp tục kiểm tra connection success, query latency, checkout flow, replication lag và dữ liệu giao dịch. Traffic được tăng dần; backlog được xử lý theo tốc độ giới hạn. Khi SLI/SLO và business validation đạt, IC chuyển incident sang monitoring/resolved theo policy. Case owner ghi resolution summary, vendor reference và action follow-up; internal incident chỉ đóng sau khi action còn mở đã được chuyển owner.

Ví dụ này cho thấy case vendor là một nhánh của incident coordination. Vendor xử lý phần họ kiểm soát, còn nhóm nội bộ giữ quyết định về impact, traffic, dữ liệu và điều kiện phục hồi.

## Diễn tập tuyến hỗ trợ và kiểm tra contact

Không đợi sự cố thật mới kiểm tra số hotline, portal hoặc entitlement. Diễn tập có thể dùng test case, tabletop hoặc cuộc gọi xác minh theo hợp đồng, tránh tạo incident giả gây ảnh hưởng vendor.

| Kịch bản | Điều cần kiểm chứng | Bằng chứng |
|---|---|---|
| Mở case thông thường | Người được ủy quyền đăng nhập và tạo case đúng account/product | Test case reference và timestamp |
| Emergency hotline | Hotline hoạt động, người nhận xác minh được entitlement | Test record theo quy trình vendor |
| Ngoài giờ/ngày nghỉ | Contact route và timezone phù hợp coverage | Contact verification record |
| Portal không khả dụng | Fallback route hoạt động và không cần kênh không được phép | Fallback exercise |
| Severity mapping | Vendor hiểu mức độ nội bộ và priority yêu cầu | Case sample hoặc tabletop result |
| Thiếu evidence | Nhóm có thể cung cấp packet ban đầu và bổ sung sau | Sample packet và review |
| Diagnostics nhạy cảm | Redaction, approval và secure upload hoạt động | Evidence handling record |
| Vendor không phản hồi | Escalation đến duty manager/account route | Escalation exercise record |
| Vendor đề xuất thay đổi | Approval, access, rollback và validation được thực hiện | Change/incident record |
| Đổi ca | Người mới tiếp quản case, checkpoint và contact | Handover record |
| Case resolved | Nội bộ xác minh recovery trước khi đóng incident | SLI/SLO và business validation |

Diễn tập cần ghi người tham gia, thời điểm, route đã dùng, kết quả, điểm nghẽn và action khắc phục. Không mở case production thật nếu chưa được vendor và tổ chức thống nhất cách test. Sau khi contact hoặc contract thay đổi, chạy lại kiểm tra liên quan.

## Tích hợp vào Operational Readiness Review

ORR cần xác minh nhóm có thể huy động vendor khi dependency ảnh hưởng production và có thể cung cấp thông tin cần thiết một cách an toàn. Người đánh giá nên kiểm tra:

1. Vendor/dependency inventory có xác định đúng product, account, region và owner không?
2. Support plan, entitlement, coverage hours, timezone và response target có bằng chứng còn hiệu lực không?
3. Severity mapping nội bộ/vendor có tiêu chí và người xác nhận không?
4. Contact matrix có portal, hotline, fallback và escalation contact đã được kiểm tra không?
5. Người trực có quyền mở case và đại diện account không?
6. Có điều kiện rõ ràng khi nào mở case, gọi hotline hoặc chuyển cấp không?
7. Vendor incident packet có account reference, impact, timestamp, symptom, request ID, recent change, checks và specific ask không?
8. Quy trình redaction, secure upload và approval cho diagnostics đã được xác định chưa?
9. Case owner, internal incident owner, next update và handover có được phân công không?
10. Có cách xử lý vendor không acknowledge, portal outage hoặc response delay không?
11. Workaround/vendor change có approval, access control, rollback và validation không?
12. Case closure có resolution evidence và follow-up owner không?
13. Contact, entitlement và route đã được diễn tập hoặc xác minh gần đây chưa?

Bằng chứng có thể gồm vendor register, contract/support plan reference, contact verification, test case, severity mapping, sample incident packet đã redact, secure upload procedure, escalation exercise, vendor case record, change approval và recovery validation. Bằng chứng cần gắn với đúng service, product, account, region và thời điểm.

Nếu chỉ có tên vendor nhưng không biết account/entitlement hoặc không thể liên hệ ngoài giờ khi dịch vụ yêu cầu 24/7 coverage, readiness chưa được chứng minh. Nếu người trực có thể mở case nhưng không được phép chia sẻ diagnostics hoặc không biết ai phê duyệt, quy trình vẫn có khoảng trống. Những gap này cần owner, deadline và phương án bù trừ rõ ràng trước khi bàn giao.

## Checklist tuyến hỗ trợ khẩn cấp

- [ ] Vendor/dependency inventory ghi product, account, region, contract, owner và support plan.
- [ ] Entitlement áp dụng đúng service/account và còn hiệu lực.
- [ ] Coverage hours, timezone, response target và giới hạn support được xác nhận.
- [ ] Severity mapping nội bộ/vendor có tiêu chí và người chịu trách nhiệm.
- [ ] Contact matrix có portal, hotline, backup và escalation contact đã xác minh.
- [ ] Contact route có fallback khi portal/SSO/email hoặc kênh chính bị lỗi.
- [ ] Primary on-call, vendor case owner, service owner và IC có trách nhiệm rõ.
- [ ] Điều kiện mở case và gọi emergency route được ghi trong runbook.
- [ ] Case packet có định danh, impact, timeline, symptoms, request IDs, recent changes và checks.
- [ ] Specific ask và next update time được nêu rõ.
- [ ] Diagnostics được redacted, phê duyệt và gửi qua secure channel.
- [ ] Case ID, vendor owner, response target và checkpoint được liên kết với internal incident.
- [ ] Có escalation khi vendor không acknowledge, không tiến triển hoặc tác động tăng.
- [ ] Vendor workaround/change có approval, access control, rollback và validation.
- [ ] Nội bộ xác minh SLI/SLO, business flow và data integrity trước khi tuyên bố phục hồi.
- [ ] Handover chuyển vendor case owner, action và next checkpoint có xác nhận.
- [ ] Contact/entitlement được review định kỳ và sau thay đổi hợp đồng.
- [ ] Đã diễn tập portal, hotline, fallback, escalation, secure evidence và case closure.

Mục không áp dụng cần ghi lý do. Mục đạt cần có bằng chứng từ hợp đồng, contact verification, test hoặc case record. Không đánh dấu đạt chỉ vì đã lưu một địa chỉ email hỗ trợ; phải chứng minh người trực có thể liên hệ đúng tuyến, gửi đúng thông tin và theo dõi đến khi vấn đề được giải quyết.

## Những sai lầm thường gặp

- **Chỉ lưu email support chung:** không có tuyến khẩn cấp hoặc người chịu trách nhiệm. Xây contact matrix theo severity và coverage.
- **Không kiểm tra entitlement:** mở case nhưng account không có quyền dùng hotline hoặc premium support. Xác minh product, account và plan.
- **Nhầm response target với resolution time:** tạo kỳ vọng sai cho stakeholder. Ghi riêng response, update và resolution commitment.
- **Dùng severity nội bộ như severity vendor mà không mapping:** vendor có thể xử lý ở priority thấp hơn. Xác định mapping và nêu impact cụ thể.
- **Chờ root cause mới mở case:** làm mất thời gian khi sự cố nghiêm trọng. Mở case bằng triệu chứng đã xác minh và bổ sung sau.
- **Mở nhiều case trùng:** thông tin phân tán và vendor khó điều phối. Chỉ định case owner và liên kết case liên quan.
- **Gửi log thô chứa secret/PII:** tạo rủi ro dữ liệu mới. Redact, tối thiểu hóa và dùng secure upload.
- **Chỉ nói “please investigate”:** vendor không biết cần xác minh gì. Đưa ra request cụ thể và operation/request ID.
- **Không ghi case ID vào incident record:** ca sau không biết trạng thái hỗ trợ. Liên kết case, owner và next checkpoint.
- **Chờ vendor mà dừng mitigation nội bộ:** kéo dài tác động dù có workaround an toàn. Tiếp tục các hành động thuộc quyền kiểm soát nội bộ.
- **Tin status page là bằng chứng đầy đủ:** tenant riêng vẫn có thể bị ảnh hưởng. Kiểm tra resource và request cụ thể.
- **Cho vendor quyền truy cập không giới hạn:** mở rộng blast radius. Cấp quyền có thời hạn, scope hẹp và audit.
- **Đóng incident khi vendor đóng case:** có thể còn backlog, data reconciliation hoặc rủi ro. Xác minh SLI/SLO và business flow nội bộ.
- **Không cập nhật contact sau gia hạn/thay đổi:** hotline hoặc authorized contact có thể đã lỗi thời. Gắn contact verification vào vendor review.
- **Không có fallback khi portal lỗi:** mất kênh liên hệ đúng lúc cần. Diễn tập alternate route đã phê duyệt.
- **Không bàn giao vendor case:** case bị bỏ quên khi đổi ca. Chuyển owner, status, evidence request và next update bằng record có xác nhận.

Tuyến hỗ trợ khẩn cấp chỉ đáng tin khi nó nối được người trực với đúng owner và nhà cung cấp, dựa trên entitlement còn hiệu lực, có kênh dự phòng và có quy tắc escalation rõ. Một gói thông tin tốt nêu được phạm vi, tác động, thời điểm, triệu chứng, thay đổi, bước đã thử và yêu cầu cụ thể; đồng thời bảo vệ dữ liệu nhạy cảm. Khi case được liên kết với incident nội bộ, có owner và checkpoint xuyên ca, tổ chức có thể huy động vendor nhanh mà vẫn giữ quyền kiểm soát đối với quyết định production và bằng chứng phục hồi.
