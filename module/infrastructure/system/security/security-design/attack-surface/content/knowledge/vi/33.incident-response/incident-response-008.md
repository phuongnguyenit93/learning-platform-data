# Disable exposed surface

Trong module **SECURITY_SECURITY_DESIGN_ATTACK_SURFACE**, bài học này thuộc chương **Incident response**. Bài học hướng dẫn cách nhanh chóng hạn chế một điểm phơi bày đang tạo điều kiện cho hoạt động tấn công, đồng thời duy trì khả năng điều tra và vận hành các dịch vụ không bị ảnh hưởng. Khi phát hiện endpoint, cổng mạng, giao diện quản trị, tài khoản hoặc luồng dữ liệu bị lộ, đội ứng phó cần xác định đúng phạm vi, chọn biện pháp containment tương xứng, ghi lại bằng chứng và xác minh rằng đường truy cập đã được kiểm soát.

## 1. Disable exposed surface là gì?

**Disable exposed surface** là hành động tạm thời vô hiệu hóa, giới hạn hoặc chặn một điểm truy cập đang phơi bày tài sản trước nguy cơ bị khai thác. Đây là một biện pháp containment trong incident response. Mục tiêu trước mắt là giảm khả năng kẻ tấn công tiếp tục tương tác với điểm vào, di chuyển sang hệ thống khác hoặc lấy thêm dữ liệu.

Attack surface có thể là:

- Endpoint HTTP/API, route cũ, giao diện quản trị, debug console hoặc trang thử nghiệm.
- Listener TCP/UDP, public IP, load balancer, ingress, security group hoặc firewall rule.
- Dịch vụ cloud, bucket, database, dashboard hoặc control plane đang cho phép truy cập rộng.
- Tài khoản, service account, API key, token, certificate hoặc trust relationship bị lộ.
- Webhook, callback, queue subscription, integration hoặc luồng egress có thể bị lạm dụng.
- Tính năng ứng dụng, plugin, giao thức hoặc đường xử lý dữ liệu đang có lỗ hổng.

Disable có thể được thực hiện bằng cách tắt route, chặn nguồn truy cập, thu hẹp policy, vô hiệu hóa credential, tạm dừng tính năng hoặc cô lập workload. Biện pháp phù hợp phụ thuộc vào loại điểm phơi bày, mức độ khai thác, tài sản bị ảnh hưởng và nguy cơ gián đoạn nghiệp vụ.

Disable là containment, không tự động đồng nghĩa với remediation. Lỗ hổng trong code hoặc cấu hình gốc có thể vẫn tồn tại và cần được xử lý sau khi tình huống khẩn cấp được kiểm soát.

## 2. Khi nào cần vô hiệu hóa điểm phơi bày?

Có thể cần containment khi:

- Endpoint công khai đang bị khai thác hoặc nhận request bất thường có khả năng gây xâm nhập.
- Giao diện quản trị hoặc dịch vụ nội bộ bị mở ra Internet ngoài dự kiến.
- Bucket, object, database hoặc dashboard cho phép truy cập công khai.
- Credential bị lộ, bị đánh cắp hoặc được sử dụng từ nguồn không hợp lệ.
- Một API hoặc tính năng dễ bị lỗi cho phép truy cập dữ liệu, thực thi hành động trái phép hoặc gây cạn tài nguyên.
- Kẻ tấn công đang sử dụng một workload bị xâm nhập để kết nối sang hệ thống khác.
- Một integration hoặc webhook nhận thông điệp giả và làm thay đổi trạng thái nghiệp vụ.

Không phải mọi phát hiện đều yêu cầu tắt toàn bộ dịch vụ. Nếu chỉ một route, một nguồn mạng hoặc một quyền cụ thể bị lộ, containment hẹp có thể giảm rủi ro mà vẫn duy trì chức năng còn lại. Tuy nhiên, nếu không thể xác định phạm vi hoặc có dấu hiệu lan rộng, cần ưu tiên giới hạn tác động và chuyển cấp ứng phó.

## 3. Nguyên tắc ra quyết định containment

Trước khi thay đổi, đánh giá nhanh các yếu tố:

1. **Exposure:** điểm vào có thể được truy cập từ Internet, đối tác, mạng nội bộ hay chỉ từ một workload?
2. **Exploit status:** có bằng chứng khai thác thực tế, request độc hại, credential misuse hoặc dữ liệu bị truy cập không?
3. **Asset criticality:** điểm vào dẫn đến dữ liệu, danh tính, thanh toán, control plane hoặc dịch vụ quan trọng nào?
4. **Scope:** có bao nhiêu endpoint, tenant, instance, region hoặc người dùng bị ảnh hưởng?
5. **Dependency:** thành phần nào phụ thuộc vào endpoint hoặc luồng đang định chặn?
6. **Containment effectiveness:** biện pháp có thực sự cắt đường tấn công hay còn đường vòng qua IPv6, hostname, proxy, API khác hoặc credential khác?
7. **Operational impact:** việc disable có thể gây gián đoạn, mất dữ liệu hoặc làm dừng quy trình khẩn cấp nào?
8. **Evidence:** cần thu thập log, cấu hình, snapshot hoặc thông tin phiên nào trước khi thay đổi?

Ưu tiên biện pháp có hiệu quả rõ ràng, phạm vi nhỏ nhất đủ để chặn đường tấn công và có thể xác minh. Nếu nguy cơ đang diễn ra và việc trì hoãn có thể gây thiệt hại lớn, thực hiện containment khẩn cấp theo quyền hạn ứng phó đã được tổ chức quy định; ghi nhận quyết định và thông báo các owner liên quan ngay khi có thể.

## 4. Quy trình disable exposed surface

```mermaid
flowchart TD
    A[Phát hiện điểm phơi bày] --> B[Xác minh tài sản, exposure và dấu hiệu khai thác]
    B --> C[Đánh giá phạm vi, phụ thuộc và tác động]
    C --> D[Thu thập bằng chứng cần thiết]
    D --> E[Chọn containment hẹp và có thể xác minh]
    E --> F[Áp dụng disable / restrict / revoke / isolate]
    F --> G[Kiểm tra đường truy cập và telemetry]
    G --> H{Đường tấn công đã bị chặn?}
    H -->|Chưa| E
    H -->|Rồi| I[Theo dõi, remediation và khôi phục có kiểm soát]
    I --> J[Đánh giá lại và đóng incident]
```

Các bước vận hành:

1. Ghi nhận thời điểm phát hiện, nguồn cảnh báo, asset ID, hostname, endpoint, principal và môi trường.
2. Xác minh điểm phơi bày bằng nguồn dữ liệu đáng tin cậy: cloud inventory, gateway, firewall, DNS, IAM, log hoặc cấu hình runtime.
3. Xác định dấu hiệu khai thác, phạm vi tài sản và đường tấn công có thể tiếp tục.
4. Thu thập bằng chứng cần thiết trước khi thay đổi, nếu việc đó không làm chậm containment có tính cấp bách.
5. Chọn biện pháp phù hợp và người có thẩm quyền thực hiện.
6. Áp dụng thay đổi qua control plane hoặc quy trình ứng phó đã được phê duyệt; ghi lại chính xác cấu hình trước/sau.
7. Kiểm tra từ góc nhìn của nguồn truy cập bị chặn và các vùng liên quan.
8. Theo dõi log, alert và tác động nghiệp vụ sau containment.
9. Giao owner xử lý nguyên nhân gốc, xác minh remediation và chỉ khôi phục khi đủ điều kiện.

## 5. Chọn biện pháp theo loại attack surface

| Loại điểm phơi bày | Biện pháp containment có thể cân nhắc | Điều cần xác minh |
|---|---|---|
| API hoặc route công khai | Tắt route, giới hạn method, yêu cầu xác thực bổ sung hoặc chặn tại gateway/WAF | Route phụ, phiên bản API khác, cache và đường gọi nội bộ |
| Admin/debug endpoint | Gỡ khỏi public ingress, giới hạn vào management network hoặc tắt chức năng | DNS, IPv4/IPv6, proxy, port và tài khoản còn hoạt động |
| Cổng mạng | Thu hẹp security group/firewall theo nguồn và port cần thiết | Rule kế thừa, NAT, load balancer và rule ở host |
| Public storage | Tắt public access, thu hẹp ACL/policy, tạm dừng chia sẻ | Policy kế thừa, signed URL, replica, snapshot và log truy cập |
| Credential bị lộ | Vô hiệu hóa hoặc xoay credential, thu hồi session/token và trust liên quan | Consumer hợp lệ, credential trùng, refresh token và quyền kế thừa |
| Workload bị xâm nhập | Cô lập network, giới hạn egress, chặn workload identity hoặc scale khỏi traffic theo playbook | Forensic evidence, persistence, workload khác dùng chung node/secret |
| Webhook/integration | Tạm dừng subscription, yêu cầu xác minh chữ ký hoặc chặn nguồn không hợp lệ | Event đang chờ, retry, replay và side effect đã phát sinh |
| Tính năng dễ bị khai thác | Tắt feature flag hoặc giới hạn chức năng tại server | Đường gọi thay thế, client cũ và tính nhất quán trạng thái |

WAF hoặc IP allowlist có thể là lớp containment hữu ích, nhưng không thay thế xác thực, phân quyền và sửa lỗi ứng dụng. Chặn theo IP đơn thuần có thể không hiệu quả nếu kẻ tấn công dùng proxy, IPv6, mạng phân phối nội dung hoặc nguồn hợp lệ bị chiếm.

## 6. Bảo toàn bằng chứng trước và trong khi disable

Containment có thể làm mất trạng thái runtime hoặc dấu vết cần cho điều tra. Khi tình huống cho phép, ghi nhận trước khi thay đổi:

- Timestamp có múi giờ, người phát hiện, nguồn cảnh báo và incident ID.
- DNS, hostname, IP, port, route, security group, firewall rule và cấu hình gateway liên quan.
- Request ID, trace ID, log truy cập, WAF event, authentication event và audit event.
- Principal, role, token metadata, thời điểm sử dụng và lịch sử thay đổi quyền; không ghi giá trị secret.
- Snapshot hoặc bản sao forensic theo quy trình được phép, cùng hash và chain of custody khi cần.
- Trạng thái service, deployment, pod, process, queue và các kết nối đáng ngờ.
- Cấu hình trước/sau, người thực hiện, lệnh hoặc change ID và thời điểm áp dụng.

Không xóa log, image, disk hoặc tài nguyên bị nghi compromise chỉ để dọn sạch nhanh. Nếu cần cô lập, ưu tiên tách mạng hoặc hạn chế quyền trong khi bảo toàn dữ liệu điều tra. Việc thu thập phải tuân thủ quyền truy cập, chính sách riêng tư và quy trình xử lý bằng chứng của tổ chức.

## 7. Hạn chế rủi ro khi disable endpoint và network path

Khi chặn endpoint, kiểm tra tất cả đường truy cập tương đương: hostname phụ, API version cũ, route nội bộ, direct origin, load balancer khác, IPv6 và endpoint ở region khác. Một route bị tắt ở gateway không đảm bảo origin không thể truy cập trực tiếp.

Khi thay firewall hoặc security group:

- Xác định đúng resource ID và rule cụ thể; tránh thay đổi nhầm tài nguyên dùng chung.
- Ưu tiên thu hẹp source, destination và port thay vì xóa toàn bộ network policy.
- Kiểm tra cả rule ingress và egress, stateful return traffic, route và NAT.
- Xác minh policy đã lan truyền đến mọi instance hoặc vùng triển khai.
- Theo dõi kết nối hợp lệ bị từ chối để phát hiện phụ thuộc chưa biết.

Nếu cần chặn egress để ngăn exfiltration hoặc C2, xác định trước các luồng cần thiết cho logging, identity, backup và điều phối. Một policy quá rộng có thể làm mất telemetry hoặc ngăn đội ứng phó truy cập hệ thống.

## 8. Thu hồi credential và phiên truy cập

Nếu attack surface liên quan đến credential, containment cần bao gồm cả việc vô hiệu hóa khả năng sử dụng lại:

- Disable hoặc rotate API key, client secret và service account credential.
- Thu hồi access token, refresh token, session và delegated grant theo khả năng nền tảng.
- Thu hồi certificate hoặc trust relationship bị ảnh hưởng; cấp lại danh tính khi cần.
- Xác minh role, group membership và quyền được kế thừa không còn cho phép truy cập.
- Xác định service hoặc job hợp lệ đang dùng chung credential và chuyển chúng sang credential mới.
- Kiểm tra log sau thu hồi để phát hiện lần sử dụng tiếp theo hoặc credential khác chưa được xử lý.

Không chỉ đổi mật khẩu của một tài khoản nếu kẻ tấn công có thể giữ session, refresh token, API key hoặc quyền OAuth đã cấp trước đó. Cần xác định toàn bộ vòng đời credential và cơ chế revoke của từng nền tảng.

## 9. Cô lập workload và bảo vệ hệ thống phụ thuộc

Khi một máy chủ, container hoặc workload có dấu hiệu compromise, cô lập có thể ngăn kẻ tấn công di chuyển ngang. Biện pháp gồm chuyển workload vào quarantine network, chặn kết nối east-west, giới hạn egress hoặc ngừng nhận traffic mới. Trước khi dừng hoặc tái tạo instance, cân nhắc nhu cầu thu thập memory, disk và process evidence theo playbook.

Kiểm tra blast radius:

- Workload có dùng chung node, host, kernel, service account hoặc secret với hệ thống khác không?
- Có quyền truy cập metadata service, control plane, database hoặc object storage không?
- Có kết nối đến queue, cache, identity provider hoặc partner network không?
- Có credential hoặc token được sao chép sang workload khác không?
- Có image, deployment template hoặc pipeline nào có thể tái tạo cấu hình bị xâm nhập không?

Nếu workload dùng chung hạ tầng, cô lập một pod có thể chưa đủ. Cần đánh giá node, namespace, cluster và danh tính workload liên quan. Mọi hành động phải được phối hợp với SRE và service owner để tránh gây ảnh hưởng ngoài phạm vi.

## 10. Ví dụ: admin endpoint bị phơi bày trên Internet

Một dashboard quản trị vốn chỉ dành cho nhân viên nội bộ bị cấu hình nhầm qua public load balancer. Log cho thấy nhiều request dò đường dẫn đăng nhập và một số lần xác thực thất bại bất thường.

**Xác minh:** xác định hostname, load balancer, target group, route, listener, IPv4/IPv6, nguồn request, principal và tài sản dashboard có thể quản trị. Kiểm tra có request thành công hoặc thay đổi cấu hình đáng ngờ hay không.

**Containment:** nếu không cần truy cập công khai, gỡ route khỏi public listener hoặc giới hạn nguồn qua management access path đã được phê duyệt. Kiểm tra direct origin và hostname phụ. Nếu có dấu hiệu credential bị thử hoặc sử dụng, thu hồi session đáng ngờ và áp dụng quy trình bảo vệ tài khoản.

**Bảo toàn bằng chứng:** lưu log load balancer, WAF, identity provider, audit event và cấu hình trước/sau. Không xóa dashboard hoặc máy chủ trước khi đánh giá nhu cầu forensic.

**Verification:** thử truy cập từ Internet và mạng quản trị; nguồn Internet phải bị chặn, người dùng hợp lệ vẫn truy cập qua kênh được duyệt. Kiểm tra IPv6, DNS, route phụ và log sau thay đổi. Theo dõi alert và chuyển sang remediation để sửa IaC hoặc cấu hình đã tạo public exposure.

Ví dụ bản ghi containment:

```text
incident_id: IR-2026-021
asset: admin-dashboard-prod
exposure: public-load-balancer
evidence: lb-access-log,waf-events,identity-audit
action: remove-public-route
secondary_action: restrict-to-approved-management-path
owner: platform-oncall
change_ref: EMERGENCY-CHANGE-184
verification:
  internet_access: blocked
  management_access: available
  ipv6_and_origin: checked
status: contained_pending_root_cause_fix
```

Đây là ví dụ minh họa. Tên trường và quy trình thực tế phải theo hệ thống quản lý incident của tổ chức. Không đưa mật khẩu, token hoặc dữ liệu cá nhân vào bản ghi.

## 11. Phối hợp, truyền thông và quản lý thay đổi khẩn cấp

Containment có thể ảnh hưởng người dùng, đối tác, hệ thống thanh toán hoặc quy trình vận hành. Chỉ định incident commander hoặc người điều phối, technical owner, security lead và người phê duyệt thay đổi theo quy trình nội bộ.

Thông tin cần truyền đạt:

- Điểm phơi bày và tài sản bị ảnh hưởng.
- Hành động đã thực hiện, thời điểm và phạm vi.
- Chức năng nào bị hạn chế và tác động dự kiến.
- Kênh thay thế cho người dùng hoặc vận hành nếu có.
- Điều kiện để khôi phục và thời điểm cập nhật tiếp theo.
- Người chịu trách nhiệm và cách escalation khi phát hiện thêm dấu hiệu.

Với thay đổi khẩn cấp, ghi lại lý do, người thực hiện, approver, cấu hình trước/sau và kết quả xác minh. Hoàn tất review sau thay đổi theo quy định. Không bỏ qua audit chỉ vì hành động được thực hiện trong incident.

## 12. Theo dõi sau containment và khôi phục có kiểm soát

Sau khi điểm phơi bày bị disable, tiếp tục theo dõi để phát hiện đường tấn công còn sót hoặc hành vi chuyển sang endpoint khác:

- Request đến hostname, IP hoặc route cũ.
- Thử sử dụng credential đã thu hồi hoặc đăng nhập từ principal bất thường.
- Lưu lượng egress, DNS query, kết nối east-west và truy cập dữ liệu khác thường.
- Retry webhook, queue message hoặc scheduled job tiếp tục gọi chức năng cũ.
- Tài nguyên được tự động tạo lại bởi IaC, autoscaling hoặc deployment controller.
- Alert hoặc telemetry bị mất sau khi containment.

Chỉ khôi phục endpoint hoặc luồng khi nguyên nhân gốc đã được xử lý, cấu hình mới được review, kiểm thử bảo mật đạt yêu cầu và owner chấp thuận. Khôi phục theo từng giai đoạn, giới hạn nguồn, theo dõi sát và có khả năng rollback. Không mở lại chỉ vì áp lực vận hành nếu rủi ro chưa được đánh giá.

## 13. Kiểm thử và xác minh hiệu quả disable

Containment chỉ được coi là hiệu quả khi đường truy cập nguy hiểm đã bị chặn trên môi trường thực tế. Các kiểm tra nên gồm:

1. Truy cập endpoint từ nguồn bị coi là không tin cậy; xác nhận không còn phản hồi chức năng ngoài dự kiến.
2. Thử hostname phụ, direct origin, IPv4, IPv6, region khác và route nội bộ liên quan.
3. Xác minh firewall, security group, gateway, WAF hoặc policy có giá trị hiệu lực đúng.
4. Thử credential/token đã thu hồi; xác nhận bị từ chối và không có session cũ còn hiệu lực ngoài chính sách.
5. Xác nhận workload bị cô lập không thể truy cập các tài sản không được phép.
6. Kiểm tra logging, alert và telemetry vẫn hoạt động sau containment.
7. Kiểm tra consumer hợp lệ, queue, webhook và tác vụ định kỳ để xác định ảnh hưởng phụ thuộc.
8. Theo dõi request và kết nối mới sau thay đổi để phát hiện bypass hoặc tái tạo tài nguyên.
9. Xác nhận bằng chứng trước/sau, incident record và change record đầy đủ.
10. Chạy lại kiểm tra sau remediation trước khi khôi phục chức năng.

## 14. Checklist disable exposed surface

- [ ] Đã xác định asset, owner, endpoint, nguồn truy cập và mức độ khai thác.
- [ ] Đã đánh giá scope, dependency, blast radius và tác động nghiệp vụ.
- [ ] Đã chọn biện pháp containment có phạm vi nhỏ nhất đủ hiệu quả.
- [ ] Đã thu thập bằng chứng cần thiết trước khi thay đổi khi tình huống cho phép.
- [ ] Route, listener, firewall, public access hoặc feature đã được disable/restrict đúng phạm vi.
- [ ] Credential, session, token, certificate và trust liên quan đã được xử lý.
- [ ] Workload bị compromise được cô lập và các đường di chuyển ngang được kiểm tra.
- [ ] DNS, IPv4/IPv6, origin, proxy và endpoint phụ không tạo đường vòng.
- [ ] Log, audit, monitoring và khả năng điều tra được bảo toàn.
- [ ] Owner, approver, incident commander và các bên phụ thuộc được thông báo.
- [ ] Verification xác nhận đường truy cập nguy hiểm đã bị chặn.
- [ ] Có kế hoạch remediation, điều kiện khôi phục và rollback rõ ràng.
- [ ] Theo dõi sau containment phát hiện tái tạo tài nguyên hoặc hành vi chuyển hướng.

## Kết luận

Disable exposed surface là biện pháp containment nhằm cắt nhanh một đường truy cập đang tạo rủi ro. Cần xác minh đúng tài sản và phạm vi, chọn hành động phù hợp, bảo toàn bằng chứng, phối hợp với owner và kiểm tra mọi đường truy cập tương đương. Sau khi containment có hiệu lực, tiếp tục xử lý nguyên nhân gốc và chỉ khôi phục khi đã xác minh an toàn. Cách làm này giúp giảm tác động của incident mà vẫn giữ khả năng điều tra và kiểm soát vận hành.
