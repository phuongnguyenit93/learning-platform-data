# Giới hạn phạm vi kiểm thử

Trong module **SECURITY_SECURITY_DESIGN_ATTACK_SURFACE**, bài học này thuộc chương **Verification framework**. Bài học hướng dẫn cách xác định ranh giới, tài sản, hoạt động và điều kiện được phép trước khi thực hiện kiểm thử bảo mật. Phạm vi rõ ràng giúp nhóm đánh giá tập trung vào mục tiêu đã phê duyệt, tránh tác động đến hệ thống hoặc bên thứ ba ngoài dự kiến, đồng thời tạo bằng chứng có thể đối chiếu và lặp lại.

## 1. Phạm vi kiểm thử là gì?

**Phạm vi kiểm thử** là tập hợp các tài sản, môi trường, tài khoản, giao diện, phương pháp, thời gian và giới hạn tác động được cho phép trong một hoạt động xác minh bảo mật. Phạm vi cần trả lời được ba câu hỏi: kiểm thử cái gì, được thực hiện như thế nào và trong điều kiện nào phải dừng.

Một phạm vi thường bao gồm:

- Tài sản được phép: domain, hostname, IP, API, ứng dụng, cloud account, cluster, thiết bị hoặc repository.
- Môi trường: production, staging, test, sandbox hoặc lab riêng.
- Danh tính và quyền: tài khoản thử nghiệm, role, tenant, service identity và quyền được cấp.
- Hoạt động: kiểm tra cấu hình, scan, xác minh xác thực, kiểm tra phân quyền, fuzzing có giới hạn hoặc test logic nghiệp vụ.
- Cửa sổ thời gian, nguồn IP, tốc độ, giới hạn request và điều kiện vận hành.
- Tài sản bị loại trừ, bên thứ ba, dữ liệu nhạy cảm và hoạt động bị cấm.
- Người phê duyệt, người liên hệ khẩn cấp, điều kiện dừng và cách báo cáo.

Một tên sản phẩm hoặc một domain cấp cao không đủ để xác định phạm vi. Ví dụ, quyền kiểm thử `api.example.test` không tự động bao gồm mọi subdomain, địa chỉ IP, tenant, CDN origin hoặc dịch vụ SaaS được domain đó sử dụng.

## 2. Vì sao phải giới hạn phạm vi?

Kiểm thử bảo mật có thể tạo tải, làm thay đổi dữ liệu, khóa tài khoản, kích hoạt cảnh báo, gửi thông điệp đến đối tác hoặc làm gián đoạn quy trình nghiệp vụ. Phạm vi giúp kiểm soát các tác động này và bảo đảm kết quả gắn với tài sản được tổ chức cho phép đánh giá.

| Thiếu giới hạn | Rủi ro |
|---|---|
| Không xác định ownership của IP hoặc domain | Kiểm thử nhầm tài sản của khách hàng, nhà cung cấp hoặc tổ chức khác |
| Không phân biệt production và staging | Làm thay đổi dữ liệu thật hoặc gián đoạn dịch vụ đang hoạt động |
| Không quy định phương pháp | Scan cường độ cao hoặc thử nghiệm phá hoại vượt mục tiêu |
| Không có tài khoản và tenant thử | Truy cập dữ liệu thật hoặc nhầm quyền giữa các tenant |
| Không có cửa sổ và ngưỡng tải | Tạo sự cố availability hoặc ảnh hưởng người dùng |
| Không có điều kiện dừng | Tiếp tục hoạt động sau khi phát hiện tác động ngoài dự kiến |
| Không có quy trình với bên thứ ba | Vi phạm hợp đồng hoặc điều khoản dịch vụ của nhà cung cấp |

Giới hạn phạm vi cũng làm cho kết quả đáng tin cậy hơn. Khi biết rõ phiên bản, môi trường, nguồn kiểm thử và quyền sử dụng, nhóm có thể giải thích kết quả và tái hiện trong điều kiện tương đương.

## 3. Xác định mục tiêu và câu hỏi kiểm thử

Trước khi liệt kê tài sản, xác định câu hỏi mà hoạt động kiểm thử cần trả lời. Ví dụ:

- API công khai có yêu cầu xác thực và authorization đúng với từng tài nguyên không?
- Một workload có thể truy cập database hoặc metadata endpoint ngoài nhu cầu không?
- Một thay đổi cấu hình có làm lộ cổng quản trị ra Internet không?
- Người dùng tenant A có thể truy cập dữ liệu tenant B không?
- Secret có bị đưa vào artifact, log hoặc response không?

Mục tiêu nên gắn với yêu cầu bảo mật, rủi ro, control hoặc finding cụ thể. Tránh mục tiêu quá rộng như “kiểm thử toàn bộ hệ thống” nếu chưa có inventory và thẩm quyền tương ứng.

Xác định loại đánh giá: review kiến trúc, configuration review, vulnerability scan, penetration test, API test, cloud posture assessment, kiểm thử phân quyền hoặc tabletop. Mỗi loại có phương pháp, quyền truy cập và giới hạn tác động khác nhau.

## 4. Lập danh sách tài sản in-scope

Tài sản in-scope cần được mô tả đủ chính xác để người thực hiện xác định đúng đích. Một danh sách có thể gồm:

| Loại tài sản | Cách định danh nên ghi | Thuộc tính cần xác nhận |
|---|---|---|
| Domain/hostname | FQDN cụ thể và wildcard nếu được phép | Owner, DNS record, môi trường, subdomain bao gồm/loại trừ |
| IP/network | CIDR hoặc địa chỉ cụ thể | Owner, region, routing, NAT, shared hosting |
| Web/API | Base URL, version, route hoặc API collection | Auth method, tenant, test account, rate limit |
| Cloud | Organization/account/project/subscription và region | Resource ID, role thử nghiệm, shared service |
| Container/platform | Cluster, namespace, workload label hoặc service ID | Cluster owner, node/shared tenancy, production boundary |
| Endpoint/device | Asset ID, hostname hoặc serial theo inventory | Vị trí, owner, trạng thái và phương pháp được phép |
| Source/build | Repository, branch, commit, pipeline hoặc artifact | Quyền đọc/ghi, secret handling, môi trường build |

Với từng tài sản, ghi người sở hữu, người phê duyệt, môi trường, ngày hiệu lực và nguồn xác nhận. Nếu tài sản có thể thay đổi địa chỉ hoặc được tạo động, dùng định danh ổn định như resource ID, account ID hoặc nhãn workload kèm điều kiện kiểm tra.

## 5. Xác định out-of-scope và tài sản dùng chung

Danh sách out-of-scope quan trọng tương đương danh sách in-scope. Ghi rõ tài sản hoặc hoạt động không được kiểm thử, chẳng hạn:

- Domain, IP, tenant hoặc subscription thuộc khách hàng khác.
- Hệ thống SaaS hoặc cloud control plane của nhà cung cấp khi chưa có chấp thuận riêng.
- Production database chứa dữ liệu thật nếu chỉ được phép kiểm thử ở staging.
- Hệ thống thanh toán, gửi SMS/email, gọi điện, vận chuyển hoặc đối tác có side effect.
- Thiết bị OT/ICS, thiết bị y tế hoặc hệ thống an toàn vật lý.
- Dịch vụ quản trị, backup, identity provider hoặc shared infrastructure ngoài phạm vi.
- Tấn công từ chối dịch vụ, phá hủy dữ liệu, persistence, social engineering hoặc phishing nếu không được cho phép rõ ràng.

Tài sản dùng chung cần được đánh dấu riêng. Một load balancer, DNS zone, cluster, database hoặc identity provider có thể phục vụ nhiều ứng dụng. Thay đổi hoặc scan tài sản dùng chung có thể ảnh hưởng người dùng ngoài phạm vi. Chỉ kiểm thử phần được owner xác nhận và xác định cách cô lập tác động.

Không suy ra quyền kiểm thử từ khả năng truy cập kỹ thuật. Có thể nhìn thấy một IP hoặc endpoint trên Internet nhưng điều đó không chứng minh tài sản thuộc tổ chức hoặc được phép kiểm thử.

## 6. Phân biệt phạm vi kỹ thuật và phạm vi pháp lý

Quyền kiểm thử cần được xác nhận theo ownership, hợp đồng và điều khoản dịch vụ. Nếu tài sản thuộc nhà cung cấp, khách hàng, đối tác hoặc đơn vị khác, cần có chấp thuận phù hợp với loại hoạt động và thời gian thực hiện.

Với cloud hoặc SaaS:

- Kiểm tra điều khoản security testing và acceptable use của nhà cung cấp.
- Xác định account, subscription, project, region và resource thuộc quyền tổ chức.
- Kiểm tra yêu cầu thông báo trước hoặc đăng ký hoạt động kiểm thử.
- Xác nhận phương pháp bị hạn chế, đặc biệt là tải cao, DoS, phishing, malware simulation hoặc truy cập control plane.
- Lưu bằng chứng phê duyệt của nhà cung cấp khi cần.

Với bên thứ ba tích hợp, xác định API, tenant, credential và dữ liệu được phép sử dụng. Chỉ kiểm tra luồng tích hợp trong phạm vi hợp đồng. Nếu cần đánh giá hệ thống của bên thứ ba, phải có authorization riêng từ chủ sở hữu có thẩm quyền.

## 7. Quy định phương pháp và cường độ kiểm thử

Phạm vi cần chỉ rõ phương pháp được phép và mức độ sâu. Ví dụ:

| Phương pháp | Nội dung cần quy định |
|---|---|
| Passive review | Nguồn dữ liệu được xem, quyền đọc và cách bảo vệ bằng chứng |
| Asset discovery | Dải IP/domain, nguồn truy vấn, tốc độ và giới hạn enumeration |
| Vulnerability scanning | Scanner, profile, loại probe, concurrency, retry và giờ chạy |
| Authenticated testing | Tài khoản, role, tenant, quyền truy cập và dữ liệu thử |
| API testing | Collection/version, endpoint, request limit, test data và side effect |
| Fuzzing | Component, input boundary, thời lượng, rate và tiêu chí dừng |
| Penetration testing | Kỹ thuật được phép, kỹ thuật loại trừ, escalation và evidence handling |
| Social engineering | Đối tượng, kênh, nội dung, thời gian và quy tắc bảo vệ người tham gia |

Không dùng một mức concurrency hoặc request rate chung cho mọi hệ thống. Định nghĩa ngưỡng dựa trên năng lực, baseline traffic, SLA và khả năng giám sát của dịch vụ. Với kiểm thử có khả năng gây side effect, dùng test account, sandbox, dữ liệu giả và endpoint mô phỏng.

## 8. Thời gian, nguồn kiểm thử và điều kiện vận hành

Rules of engagement cần ghi:

- Ngày bắt đầu/kết thúc và múi giờ.
- Cửa sổ kiểm thử, giờ cấm hoặc thời điểm nghiệp vụ cao điểm.
- IP nguồn, scanner identity, tài khoản và user agent nếu cần nhận diện.
- Request rate, concurrency, timeout, retry và giới hạn tải.
- Người giám sát và kênh liên lạc khi có cảnh báo.
- Cách thông báo khi nguồn kiểm thử thay đổi hoặc cần mở rộng phạm vi.
- Quy trình tạm dừng, tiếp tục và kết thúc hoạt động.

Nếu kiểm thử từ cloud runner hoặc bên thứ ba, ghi nguồn IP có thể thay đổi và cách xác nhận. Không để hoạt động từ một nguồn không nằm trong danh sách đã phê duyệt bị nhầm thành hoạt động của nhóm kiểm thử.

## 9. Dữ liệu thử nghiệm và bảo vệ thông tin

Ưu tiên dữ liệu tổng hợp hoặc dữ liệu đã được phê duyệt cho kiểm thử. Quy định:

- Loại dữ liệu được sử dụng và phân loại độ nhạy cảm.
- Tenant, account và record thử nghiệm.
- Có được đọc, sửa, xóa hoặc xuất dữ liệu hay không.
- Cách tạo bản sao, masking, reset và cleanup.
- Quyền truy cập, vị trí lưu và thời hạn giữ bằng chứng.
- Cách che token, password, cookie, private key và dữ liệu cá nhân.

Không sử dụng dữ liệu khách hàng thật nếu mục tiêu có thể đạt bằng dữ liệu thử. Nếu cần xác minh một lỗ hổng trên dữ liệu thật, phải có phê duyệt riêng, giới hạn tối thiểu và quy trình xử lý bằng chứng. Không đưa dữ liệu nhạy cảm vào báo cáo hoặc ticket khi không cần thiết.

## 10. Xác định stop conditions và emergency contact

Stop condition là tín hiệu yêu cầu tạm dừng hoặc kết thúc hoạt động để tránh tác động ngoài dự kiến. Ví dụ:

- Availability, latency, error rate hoặc queue depth vượt ngưỡng đã thống nhất.
- Phát hiện dữ liệu thật ngoài phạm vi hoặc truy cập tenant không được phép.
- Tác vụ gây thay đổi dữ liệu, giao dịch hoặc gửi thông điệp đến người dùng thật.
- Scanner tạo tải bất thường, hệ thống tự khởi động lại hoặc có dấu hiệu mất ổn định.
- Phát hiện credential thật, secret hoặc dữ liệu cá nhân trong output.
- Có dấu hiệu một bên thứ ba hoặc tài sản out-of-scope bị ảnh hưởng.
- Người điều phối, owner hoặc nhà cung cấp yêu cầu dừng.
- Hoạt động có thể phá hủy bằng chứng hoặc cản trở incident response đang diễn ra.

Phạm vi phải có đầu mối khẩn cấp, kênh liên lạc, người có quyền ra lệnh dừng và cách xác nhận đã nhận thông báo. Khi stop condition xảy ra, dừng hoạt động liên quan, bảo toàn bằng chứng tối thiểu, thông báo người điều phối và chỉ tiếp tục sau khi được cho phép.

## 11. Thay đổi phạm vi và quản lý phiên bản

Phạm vi có thể thay đổi khi phát hiện tài sản mới, endpoint được chuyển, môi trường thay đổi hoặc cần xác minh một phụ thuộc. Mọi thay đổi cần được ghi nhận và phê duyệt trước khi thực hiện.

Quy trình change scope:

1. Mô tả tài sản hoặc phương pháp mới và lý do cần bổ sung.
2. Xác minh ownership, dependency, third-party involvement và tác động.
3. Đánh giá lại rủi ro, dữ liệu, phương pháp và stop condition.
4. Nhận phê duyệt từ đúng owner và bên liên quan.
5. Cập nhật phiên bản scope, thời gian hiệu lực và danh sách out-of-scope.
6. Thông báo cho người kiểm thử, SOC, SRE và các nhóm bị ảnh hưởng.
7. Chỉ thực hiện hoạt động mới sau khi scope cập nhật có hiệu lực.

Không mở rộng phạm vi chỉ dựa trên phát hiện kỹ thuật trong lúc kiểm thử. Nếu thấy một tài sản có vẻ liên quan nhưng chưa được phê duyệt, ghi nhận metadata tối thiểu, dừng tương tác chủ động và yêu cầu owner xác nhận.

## 12. Ví dụ: kiểm thử API của nền tảng nhiều tenant

Một nhóm được giao đánh giá API của nền tảng SaaS trong staging. Phạm vi gồm `staging-api.example.test`, hai tenant thử nghiệm A/B, ba tài khoản có role user/admin và các endpoint đọc/cập nhật hồ sơ. Mục tiêu là xác minh authentication, object-level authorization, validation và response minimization.

**In-scope:** API staging version v2, hai tenant thử, tài khoản do owner cấp, request rate tối đa theo thỏa thuận, dữ liệu giả lập và cửa sổ đã định. Được phép gửi request sai schema, thay ID giữa hai tenant thử và kiểm tra response/error.

**Out-of-scope:** production domain, tenant khách hàng, payment gateway thật, gửi email/SMS, DoS, phishing, thay đổi cấu hình cloud và kiểm thử hệ thống của nhà cung cấp.

**Stop conditions:** latency hoặc error rate vượt ngưỡng, dữ liệu production xuất hiện, request tạo giao dịch thật, credential bị lộ hoặc owner yêu cầu dừng. Khi có dấu hiệu lộ dữ liệu tenant khác, dừng request liên quan, giữ request ID và response đã che, báo incident contact.

Ví dụ scope record:

```yaml
assessment: API-STAGING-2026-04
purpose: verify-authz-and-data-exposure
environment: staging
in_scope:
  domains:
    - staging-api.example.test
  api_version: v2
  tenants:
    - test-tenant-a
    - test-tenant-b
  identities:
    - test-user-a
    - test-user-b
    - test-admin
allowed_methods:
  - authenticated-api-testing
  - input-validation
  - object-authorization-checks
  - response-schema-review
out_of_scope:
  - production
  - customer-tenants
  - real-payment-and-notification-side-effects
  - denial-of-service
stop_conditions:
  - production-data-observed
  - service-health-threshold-exceeded
  - owner-or-incident-commander-stop
```

Đây là ví dụ cấu trúc, không phải giấy phép thực tế. Danh sách tài sản, phương pháp, giới hạn và người phê duyệt phải khớp văn bản ủy quyền của tổ chức.

## 13. Bằng chứng, báo cáo và khả năng tái hiện

Mỗi hoạt động kiểm thử nên liên kết với scope version và ghi nhận:

- Test ID, mục tiêu, thời điểm và người thực hiện.
- Asset ID, hostname, endpoint, environment và tenant.
- Nguồn kiểm thử, account/role và phương pháp đã sử dụng.
- Kết quả, request/response đã che, log/trace ID và trạng thái kiểm soát.
- Tác động quan sát được, stop condition nếu có và người được thông báo.
- Sai lệch giữa phạm vi được duyệt và tài sản thực tế.
- Finding, mức ưu tiên, owner và bằng chứng retest.

Báo cáo cần nêu rõ giới hạn: tài sản chưa kiểm thử, phương pháp không được phép, thời gian quan sát ngắn hoặc thiếu quyền. Không kết luận toàn hệ thống an toàn chỉ vì một tập endpoint trong phạm vi đã đạt kiểm tra.

## 14. Kiểm tra chất lượng scope trước khi bắt đầu

Trước khi phát hành scope cho người kiểm thử, rà soát:

1. Mỗi tài sản có owner và định danh đủ chính xác.
2. In-scope và out-of-scope không mâu thuẫn hoặc mơ hồ.
3. Môi trường, tenant, region và phiên bản đã được phân biệt.
4. Quyền kiểm thử bao phủ phương pháp, thời gian và nguồn thực hiện.
5. Bên thứ ba đã được phê duyệt khi cần.
6. Tài khoản và dữ liệu thử đã sẵn sàng, không phụ thuộc dữ liệu thật ngoài ý muốn.
7. Request rate, concurrency và tác động được giới hạn.
8. Stop condition và emergency contact có thể sử dụng trong thời gian kiểm thử.
9. Quy trình bảo toàn bằng chứng và báo cáo sự cố được thống nhất.
10. Có quy trình cập nhật scope trước khi mở rộng hoạt động.

## 15. Checklist giới hạn phạm vi kiểm thử

- [ ] Mục tiêu và câu hỏi kiểm thử được xác định cụ thể.
- [ ] Danh sách in-scope có asset ID, owner, môi trường và thời hạn.
- [ ] Danh sách out-of-scope và tài sản dùng chung được ghi rõ.
- [ ] Ownership, authorization và yêu cầu nhà cung cấp đã được xác nhận.
- [ ] Phương pháp được phép và phương pháp bị cấm được nêu rõ.
- [ ] Tài khoản, role, tenant và dữ liệu thử được cấp đúng phạm vi.
- [ ] Cửa sổ thời gian, nguồn IP, rate và concurrency được quy định.
- [ ] Side effect, dữ liệu nhạy cảm và yêu cầu cleanup được kiểm soát.
- [ ] Stop conditions, emergency contact và quyền ra lệnh dừng đã xác định.
- [ ] Thay đổi scope có quy trình phê duyệt và versioning.
- [ ] Bằng chứng, log, report và thời hạn lưu giữ được quy định.
- [ ] Kết quả nêu rõ giới hạn và phần chưa được kiểm thử.

## Kết luận

Giới hạn phạm vi kiểm thử xác định rõ tài sản, phương pháp, thời gian và tác động được phép trong một hoạt động xác minh bảo mật. Scope tốt phân biệt in-scope với out-of-scope, xác nhận quyền sở hữu và bên thứ ba, quy định dữ liệu thử, giới hạn tải, stop condition và quy trình thay đổi. Ghi nhận phiên bản scope cùng bằng chứng giúp hoạt động kiểm thử an toàn, có thể tái hiện và tạo kết quả đúng với phạm vi đã phê duyệt.
