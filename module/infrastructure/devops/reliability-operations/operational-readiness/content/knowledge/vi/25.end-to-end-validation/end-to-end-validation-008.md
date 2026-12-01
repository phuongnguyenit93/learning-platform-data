# Xác nhận tính năng nghiệp vụ sau phục hồi bằng kiểm tra chủ động

Một dịch vụ có thể đã khởi động lại, endpoint trả HTTP 200 và dashboard không còn báo lỗi, nhưng người dùng vẫn chưa thể hoàn thành công việc. Database có thể thiếu một phần dữ liệu; quyền truy cập có thể chưa được khôi phục; queue có thể chưa xử lý backlog; tích hợp với nhà cung cấp có thể đang ở trạng thái lỗi; hoặc một giao dịch được hiển thị thành công nhưng side effect chưa xảy ra. Vì vậy, sau khi restore, failover hoặc xử lý sự cố, nhóm vận hành cần kiểm tra chủ động các luồng nghiệp vụ thực tế trước khi tuyên bố dịch vụ đã sẵn sàng.

**Kiểm chứng end-to-end sau phục hồi (post-recovery end-to-end validation)** là hoạt động thực hiện các giao dịch hoặc kịch bản có kiểm soát qua toàn bộ đường đi nghiệp vụ để xác nhận các thành phần, dữ liệu, quyền truy cập và dependency phối hợp đúng sau khi phục hồi. Kiểm tra chủ động (active validation) tạo request hoặc transaction có chủ đích, quan sát kết quả xuyên suốt và đối chiếu với trạng thái mong đợi. Hoạt động này khác với health check chỉ xác nhận process, port hoặc dependency cơ bản đang phản hồi.

Trong Operational Readiness Review (ORR), dịch vụ cần có danh sách business journey trọng yếu, tiêu chí pass/fail, test data an toàn, cách thực hiện kiểm tra sau recovery, người xác nhận kết quả và bằng chứng có thể truy xuất. Một thông báo "service healthy" từ monitoring chưa đủ để chứng minh khách hàng có thể thực hiện nghiệp vụ.

Trong module **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS**, end-to-end validation kết nối năng lực phục hồi hạ tầng với kết quả nghiệp vụ. Nó giúp xác định khi nào dịch vụ đã phục hồi ở mức tối thiểu, khi nào có thể mở traffic rộng hơn, khi nào cần giữ degraded mode và khi nào phải rollback hoặc tiếp tục remediation.

## 1. Phân biệt health check, smoke test và end-to-end validation

Các lớp kiểm tra có phạm vi và mục tiêu khác nhau:

| Loại kiểm tra | Phạm vi | Ví dụ | Điều chưa chứng minh |
|---|---|---|---|
| Liveness check | Process/runtime có còn sống không | Process trả lời probe | Không chứng minh dependency hoặc nghiệp vụ hoạt động |
| Readiness check | Instance có đủ điều kiện nhận traffic không | Config, dependency cơ bản và startup hoàn tất | Không chứng minh giao dịch hoàn chỉnh |
| Dependency health check | Thành phần phụ thuộc có phản hồi không | Database connection, DNS lookup | Không chứng minh dữ liệu hoặc quyền đúng |
| Smoke test | Một số chức năng cơ bản hoạt động | Đăng nhập, đọc trang chính | Có thể không đi qua toàn bộ luồng và side effect |
| Synthetic transaction | Giao dịch giả lập được gửi có chủ đích | Tạo đơn test và kiểm tra trạng thái | Chỉ có giá trị nếu kiểm tra đủ downstream và cleanup |
| End-to-end validation | Luồng nghiệp vụ xuyên qua các thành phần hoạt động đúng | Tạo đơn, thanh toán sandbox, cập nhật tồn kho và nhận event | Không tự chứng minh mọi trường hợp hoặc tải cực đại |
| Business acceptance | Người có trách nhiệm nghiệp vụ xác nhận kết quả | Business owner xác nhận quy trình trọng yếu | Cần kết hợp với bằng chứng kỹ thuật và dữ liệu |

Các lớp kiểm tra bổ sung cho nhau. Liveness và readiness hỗ trợ điều phối traffic; smoke test giúp phát hiện lỗi cơ bản; synthetic transaction và end-to-end validation xác minh hành vi; business acceptance xác nhận kết quả đáp ứng nhu cầu nghiệp vụ.

Không nên gọi một HTTP GET đến /health là end-to-end test. Tên bài kiểm tra phải phản ánh phạm vi thật để người ra quyết định không đánh giá quá mức bằng chứng.

## 2. Xác định mục tiêu của kiểm tra sau phục hồi

Trước khi chạy test, cần trả lời kiểm tra nhằm xác nhận điều gì và quyết định nào sẽ dựa trên kết quả.

Các mục tiêu thường gặp:
- Xác nhận người dùng có thể hoàn thành critical business journey.
- Xác minh dữ liệu phục hồi nhất quán và có thể đọc/ghi.
- Kiểm tra identity, authentication, authorization và session.
- Xác nhận các dependency nội bộ và bên ngoài đã kết nối đúng.
- Xác nhận message, event và background job được xử lý đúng.
- Phát hiện duplicate, missing transaction hoặc side effect chưa hoàn tất.
- Xác nhận observability, audit và alerting hoạt động sau failover.
- Đánh giá dịch vụ có thể mở traffic theo từng giai đoạn.
- Cung cấp bằng chứng cho incident commander và business owner ra quyết định.

Mỗi mục tiêu cần gắn với một assertion có thể quan sát. "Kiểm tra hệ thống ổn" không phải mục tiêu đủ rõ. Ví dụ cụ thể hơn: "Một người dùng test có quyền tạo đơn hàng; đơn được lưu bền vững; event được phát một lần theo contract; inventory được cập nhật; trạng thái cuối hiển thị đúng trong thời hạn 2 phút."

## 3. Chọn business journey trọng yếu

Không thể kiểm tra mọi chức năng sau mỗi lần phục hồi. Hãy chọn các luồng có tác động lớn nhất đến khách hàng, doanh thu, an toàn, nghĩa vụ và tính toàn vẹn dữ liệu.

Nguồn để chọn:
- Business Impact Analysis (BIA).
- Service catalog và service dependency map.
- Customer journey hoặc process map.
- SLI/SLO và error budget.
- Incident history và known failure mode.
- Data classification và transaction criticality.
- Contract/SLA và regulatory obligation.
- Product owner, service owner và business owner.
- Các bước phục hồi trong DR plan.

Ví dụ với nền tảng thương mại:
1. Người dùng đăng nhập.
2. Tìm và xem sản phẩm.
3. Thêm sản phẩm vào giỏ.
4. Tạo đơn hàng.
5. Thanh toán qua sandbox hoặc phương thức test.
6. Xác nhận tồn kho và trạng thái đơn.
7. Gửi notification hoặc event downstream.
8. Tra cứu đơn hàng và audit record.

Với dịch vụ định danh, critical journey có thể là xác thực người dùng, cấp token, refresh token, revoke session và kiểm tra quyền. Với hệ thống thanh toán, cần kiểm tra authorization, capture/refund trong sandbox, ledger và đối soát. Với dịch vụ dữ liệu, cần kiểm tra ingest, query, export và consistency.

### Phân loại theo mức quan trọng

| Nhóm | Mục tiêu | Thời điểm thường kiểm tra |
|---|---|---|
| P0/Critical journey | Nghiệp vụ không thể thiếu để mở dịch vụ | Trước khi tuyên bố minimum service restored |
| P1/Essential journey | Chức năng quan trọng cần sớm phục hồi | Trước khi mở traffic phần lớn |
| P2/Supporting journey | Chức năng hỗ trợ có thể phục hồi sau | Trong giai đoạn stabilization |
| Optional journey | Chức năng ít quan trọng hoặc có workaround | Sau khi dịch vụ ổn định |

Priority và tên nhóm phải theo service policy. Không lấy danh sách này làm severity chuẩn chung cho mọi tổ chức.

## 4. Định nghĩa recovery acceptance criteria

Mỗi journey cần điều kiện pass/fail rõ ràng, bao gồm dữ liệu đầu vào, kết quả mong đợi, giới hạn thời gian và trạng thái sau khi thực hiện.

Một acceptance criterion tốt xác định:
- Actor hoặc identity được dùng.
- Điều kiện tiên quyết.
- Request hoặc hành động.
- Kết quả đồng bộ mong đợi.
- Side effect hoặc event cần xảy ra.
- Data consistency cần kiểm tra.
- Thời gian tối đa để hoàn tất.
- Trạng thái cuối cùng.
- Bằng chứng và nơi lưu.
- Hành động nếu fail.

Ví dụ:

| Bước | Điều kiện pass |
|---|---|
| Đăng nhập test user | Authentication thành công, token đúng audience và scope |
| Tạo đơn test | API trả mã đơn duy nhất, không tạo đơn trùng |
| Lưu đơn | Record tồn tại trong datastore phục hồi và đọc lại được |
| Phát event | Event có correlation ID, schema và sequence hợp lệ |
| Cập nhật tồn kho | Inventory phản ánh đúng một lần theo idempotency key |
| Tra cứu đơn | API và UI trả trạng thái nhất quán |
| Audit | Có record actor/action/timestamp theo policy |

Đặt timeout dựa trên SLO hoặc business expectation. Nếu event được xử lý bất đồng bộ, xác định polling interval và deadline thay vì yêu cầu kết quả tức thời không phù hợp kiến trúc.

## 5. Xác định mức phục hồi trước khi chạy test

Không phải mọi dịch vụ sau recovery đều sẵn sàng chạy full traffic. Có thể cần các giai đoạn:

- Infrastructure restored: hạ tầng và runtime hoạt động.
- Technical validation passed: cấu hình, dependency và health check đạt.
- Minimum business service passed: các journey P0 đạt.
- Controlled traffic: một phần traffic thực được mở có giám sát.
- Full service restored: các journey bắt buộc và capacity đạt.
- Stabilized: backlog, error rate, latency và dữ liệu ổn định.

Mỗi giai đoạn có entry/exit criteria và người quyết định. Test chủ động cần được thiết kế phù hợp với mức hiện tại. Không chạy giao dịch test có side effect thật khi service còn ở trạng thái chỉ dành cho recovery team.

## 6. Lập test plan trước khi phục hồi xảy ra

Không nên thiết kế test trong lúc incident đang diễn ra nếu có thể chuẩn bị trước. Test plan nên là một phần của recovery runbook.

Thông tin cần có:
- Service và environment.
- Recovery scenario.
- Business journey và priority.
- Preconditions.
- Test identity và quyền.
- Test data, namespace hoặc tenant.
- Endpoint, UI hoặc client.
- Expected result và timeout.
- Dependency cần xác nhận.
- Side effect và cleanup.
- Stop condition.
- Người chạy, người quan sát và người chấp nhận.
- Evidence location.
- Kênh báo lỗi và escalation.

Test plan cần version hóa cùng service release, schema, API contract và kiến trúc. Sau thay đổi lớn, rà soát lại test để tránh kiểm tra một luồng đã lỗi thời.

## 7. Thiết kế synthetic transaction an toàn

Synthetic transaction tạo giao dịch có chủ đích để kiểm tra đường đi thật. Nó phải được nhận diện rõ là dữ liệu thử và không gây tác động nhầm đến khách hàng hoặc hệ thống tài chính.

Nguyên tắc:
- Dùng test tenant, sandbox hoặc namespace riêng nếu có thể.
- Dùng account/service identity dành riêng cho validation.
- Đặt marker rõ như synthetic=true hoặc test correlation ID.
- Dùng dữ liệu giả, không dùng dữ liệu khách hàng thật.
- Dùng payment sandbox, email sink hoặc notification test endpoint.
- Chặn side effect bên ngoài không mong muốn.
- Đặt TTL hoặc cleanup policy cho test data.
- Có idempotency key để retry an toàn.
- Có giới hạn số lượng và tốc độ test.
- Lưu bằng chứng nhưng không log secret hoặc payload nhạy cảm.

Nếu cần test production path, phải xác định rõ tác động và được phê duyệt theo quy trình. Ví dụ, một giao dịch đơn hàng test có thể đi qua API và database production nhưng phải được đánh dấu, loại khỏi báo cáo tài chính, không gửi hàng thật và không kích hoạt thanh toán thật. Mỗi service cần cơ chế cụ thể; không mặc định một cờ test tự ngăn được mọi side effect downstream.

## 8. Tránh làm nhiễm dữ liệu production

Test data trong production có thể xuất hiện trong dashboard, báo cáo, email, hóa đơn, analytics, search index và data warehouse. Cần xác định đường đi của dữ liệu thử.

Kiểm soát:
- Test tenant hoặc namespace.
- Test account và role riêng.
- Prefix/marker cho test record.
- Routing đến provider sandbox.
- Suppression hoặc sink cho notification.
- Exclusion khỏi billing/revenue/reporting.
- Quy tắc cleanup và retention.
- Audit trail của test run.
- Quyền đọc/ghi giới hạn.
- Quy trình xác nhận không còn side effect.

Không xóa test data ngay khi API trả thành công nếu còn cần kiểm tra event, audit hoặc downstream. Cleanup sau khi evidence đã được thu thập và các consumer liên quan đã hoàn tất.

## 9. Xác định dữ liệu test và expected state

Mỗi test case cần biết dữ liệu ban đầu và trạng thái cuối mong đợi. Nếu không kiểm soát precondition, test có thể pass giả hoặc fail vì dữ liệu cũ.

Test fixture nên có:
- Fixture ID và version.
- Data owner.
- Initial state.
- Unique identifiers.
- Expected state sau từng bước.
- Data relationship và referential integrity.
- Seed method.
- Expiration/cleanup method.
- Cách reset để chạy lại.
- Evidence reference.

Dữ liệu cần đủ đại diện cho business rules nhưng không nhất thiết sao chép dữ liệu production. Dùng synthetic dataset và schema hợp lệ để kiểm tra validation, foreign key, constraint, currency, timezone và trạng thái nghiệp vụ.

### Ví dụ initial và expected state

Một test order có:
- Customer test CUST-TEST-042.
- Product SKU-TEST-011.
- Available inventory ban đầu: 10.
- Quantity đặt: 2.
- Idempotency key: VAL-ORDER-2026-0081.

Expected state:
- Một order có trạng thái CONFIRMED.
- Một payment authorization sandbox.
- Inventory còn 8.
- Một event order-created theo contract.
- Một audit record.
- Không có shipment hoặc email thật.
- Retry cùng idempotency key không tạo thêm order hoặc trừ tồn kho lần thứ hai.

## 10. Kiểm tra authentication, authorization và session

Sau restore/failover, identity provider, key, certificate, session store hoặc role mapping có thể khác trạng thái trước sự cố.

Kiểm tra:
- Login với test identity.
- Token issuer, audience, expiry và scope.
- MFA hoặc workload identity theo policy.
- Role/group mapping.
- Authorization cho thao tác đọc và ghi.
- Deny behavior khi không đủ quyền.
- Session persistence/refresh.
- Logout và revocation.
- Service-to-service authentication.
- Certificate trust chain và expiry.
- KMS/secret access.
- Audit event cho thao tác đặc quyền.

Không chỉ test một tài khoản admin. Cần kiểm tra cả user role thông thường và negative case để phát hiện việc phục hồi nhầm quyền rộng hoặc mất kiểm soát truy cập. Không dùng credential thật trong test artifact.

## 11. Kiểm tra read/write và tính toàn vẹn dữ liệu

Một endpoint đọc được không chứng minh hệ thống có thể ghi an toàn. Sau recovery cần xác minh:
- Read path trả dữ liệu đúng.
- Write path commit thành công.
- Read-after-write trả trạng thái nhất quán theo consistency model.
- Unique constraint và transaction boundary hoạt động.
- Foreign key/relationship không bị thiếu.
- Sequence hoặc ID generator không bị reset gây collision.
- Timestamp và timezone đúng.
- Data migration/schema version tương thích.
- Replica và cache được đồng bộ.
- Backup/restore không làm mất dữ liệu đã xác nhận.
- Audit log ghi nhận đúng thao tác.

Dùng transaction test có ID riêng. Sau khi ghi, đọc lại qua đường truy cập mà người dùng thực tế sử dụng. Nếu kiến trúc có eventual consistency, kiểm tra trong deadline đã định và ghi độ trễ quan sát được.

## 12. Kiểm tra event, queue và background processing

Nhiều nghiệp vụ chỉ hoàn tất sau khi event được phát và worker xử lý. Một API trả success có thể chỉ ghi request vào queue.

Kiểm tra:
- Event được publish.
- Schema và version tương thích.
- Correlation ID và causation ID được giữ.
- Consumer group đang hoạt động.
- Offset/checkpoint tiến lên.
- Retry và DLQ không tăng bất thường.
- Side effect downstream xuất hiện đúng.
- Event ordering được giữ nếu nghiệp vụ yêu cầu.
- Duplicate được xử lý idempotent.
- Backlog được drain trong giới hạn.
- Poison message được phân loại.
- Job scheduler và cron trigger hoạt động.

Không chỉ kiểm tra queue depth giảm. Cần xác nhận message quan trọng được xử lý thành công và không bị discard. Với event test, có thể truy vấn trạng thái qua consumer acknowledgment, event store hoặc downstream record.

## 13. Kiểm tra tích hợp bên ngoài

Recovery có thể làm thay đổi route, DNS, certificate, IP allowlist hoặc credential của tích hợp.

Các dependency thường cần test:
- Payment gateway.
- Identity provider.
- Email/SMS/push provider.
- DNS/CDN/WAF.
- Object storage.
- Search service.
- ERP/CRM.
- Shipping/logistics.
- Tax/fraud provider.
- Partner API.
- Managed database hoặc cloud control plane.

Với mỗi integration:
- Xác minh endpoint và region.
- Kiểm tra TLS/certificate.
- Xác thực identity và scope.
- Gửi request không gây side effect hoặc dùng sandbox.
- Xác minh response schema và error handling.
- Kiểm tra timeout/retry behavior.
- Kiểm tra rate limit và quota.
- Xác minh webhook callback nếu có.
- Xác nhận status page hoặc provider support khi cần.

Không dùng một giao dịch thật có thể thu tiền, gửi hàng hoặc gửi thông báo khách hàng chỉ để chứng minh kết nối. Dùng health endpoint hoặc sandbox transaction phù hợp với provider.

## 14. Kiểm tra các side effect quan trọng

End-to-end validation phải xem xét hậu quả của hành động, không chỉ response trực tiếp.

Ví dụ side effect:
- Inventory bị giữ hoặc trừ.
- Ledger ghi debit/credit.
- Payment được authorize/capture/refund.
- Notification gửi đến người nhận.
- Webhook phát ra.
- Entitlement hoặc permission được cấp.
- Workflow/task được tạo.
- File được export.
- Search index được cập nhật.
- Audit event được ghi.
- Downstream system thay đổi trạng thái.

Xác định side effect nào phải xảy ra, side effect nào phải bị chặn trong test và cách kiểm tra không xảy ra tác động ngoài ý muốn. Nếu side effect có thể đảo ngược, xác định compensating action và owner. Nếu không thể đảo ngược, dùng sandbox hoặc test path đã cô lập.

## 15. Kiểm tra idempotency và retry sau recovery

Sau outage, client, gateway hoặc worker có thể retry request chưa nhận response. Điều này tạo nguy cơ duplicate order, double charge hoặc double update.

Kiểm tra:
- Idempotency key được lưu bền vững.
- Retry cùng key không tạo thêm side effect.
- Request timeout nhưng transaction đã commit được xử lý đúng.
- Duplicate event không tạo duplicate business action.
- Consumer checkpoint và transaction boundary nhất quán.
- Outbox/inbox được phục hồi.
- Retry backoff và DLQ policy hoạt động.
- Unknown outcome có quy trình tra cứu trước khi retry.

Một test tốt cố tình gửi lại cùng request trong sandbox hoặc test tenant để xác nhận kết quả chỉ xuất hiện một lần. Không tạo duplicate trên payment hoặc production ledger thật.

## 16. Kiểm tra trạng thái degraded và recovery mode

Sau recovery, dịch vụ có thể chạy với một số chức năng bị tắt hoặc dependency thay thế. Cần xác minh degraded mode được thể hiện đúng và không gây hiểu nhầm.

Ví dụ:
- Search index chưa hoàn tất rebuild nhưng truy vấn cơ bản dùng database.
- Notification provider tạm thời unavailable; message được lưu để gửi sau.
- Read-only mode được bật để bảo vệ dữ liệu.
- Một region chạy với capacity giảm.
- Một chức năng báo cáo bị disable trong khi giao dịch chính hoạt động.

Kiểm tra:
- Feature flag đúng trạng thái.
- UI/API thông báo giới hạn.
- Request bị chặn có error code phù hợp.
- Queue-for-later hoạt động nếu được thiết kế.
- Không ghi dữ liệu vào dependency chưa sẵn sàng.
- Fallback không làm sai business state.
- Có owner và thời hạn để thoát degraded mode.
- SLO và alert phản ánh trạng thái hiện tại.

Không tuyên bố full recovery khi chỉ minimum journey đạt. Ghi rõ mức dịch vụ đang cung cấp và chức năng còn hạn chế.

## 17. Kiểm tra capacity và hiệu năng sau phục hồi

Một luồng nghiệp vụ có thể pass khi chỉ có một test user nhưng fail khi traffic tăng. Recovery environment có thể nhỏ hơn primary, queue backlog có thể gây burst, cache có thể lạnh và database index có thể cần warm-up.

Kiểm tra:
- CPU/memory/IOPS và network headroom.
- Connection pool và worker concurrency.
- Request latency và error rate.
- Queue ingress/egress và oldest age.
- Cache hit ratio và warm-up.
- Database lock, query latency và replication lag.
- Autoscaling và quota.
- Load balancer health.
- Rate limit và retry storm.
- Synthetic journey dưới tải đại diện.

Không chạy load test lớn trong production recovery nếu chưa có kế hoạch và approval. Có thể bắt đầu với canary/small traffic, tăng dần theo ngưỡng và dừng khi service health xấu đi.

## 18. Kiểm tra DNS, routing và traffic path

Sau failover, traffic có thể đi đến endpoint cũ, region chưa sẵn sàng hoặc certificate không khớp.

Kiểm tra:
- DNS record và TTL.
- Resolver cache.
- CDN/WAF origin.
- Load balancer target health.
- Route table và firewall.
- Service discovery.
- TLS hostname/SAN.
- Region/zone đang phục vụ.
- Client pinning hoặc cached endpoint.
- Egress path đến dependency.

Test từ nhiều vị trí hoặc network path đại diện. Một curl từ recovery subnet không chứng minh người dùng Internet hoặc private network đều truy cập đúng. Kiểm tra cả client path, API gateway và service-to-service path.

## 19. Kiểm tra observability và alerting sau recovery

Dịch vụ có thể hoạt động nhưng không còn khả năng phát hiện lỗi tiếp theo nếu agent, exporter, log pipeline hoặc alert route chưa được khôi phục.

Kiểm tra:
- Metrics được ingest và có đúng label/service identity.
- Logs có correlation ID và timestamp.
- Traces nối được các service span quan trọng.
- Synthetic monitor chạy và có kết quả.
- Alert rule enabled và đúng threshold.
- Notification route đến primary/secondary on-call.
- Dashboard trỏ đúng region/cluster.
- Audit log ghi thao tác recovery.
- Backup/replication lag monitoring hoạt động.
- No-data alert hoặc telemetry gap được phát hiện.

Không chỉ nhìn dashboard cũ. Xác minh telemetry mới được tạo sau recovery và có thể truy xuất từ hệ thống observability trung tâm.

## 20. Kiểm tra security control sau phục hồi

Recovery có thể làm mất cấu hình bảo mật, tắt agent, đổi key hoặc tạo quyền tạm thời. Trước khi mở traffic cần xác minh:
- Network policy và firewall.
- WAF/security gateway.
- EDR/agent health.
- IAM roles và service account.
- Secret/certificate rotation state.
- Encryption at rest/in transit.
- Audit logging.
- Backup immutability và access controls.
- Vulnerability exposure do image/restore point cũ.
- Temporary recovery access và break-glass account.

Nếu recovery dùng snapshot cũ, kiểm tra bản vá và security configuration có bị lùi lại không. Quyền khẩn cấp phải được thu hồi hoặc giới hạn sau khi hoàn tất. Không mở full traffic khi một control bắt buộc chưa được xác minh.

## 21. Thiết kế assertion và oracle

Test cần một cách xác định kết quả đúng (test oracle). Với nghiệp vụ phức tạp, chỉ so sánh HTTP status hoặc text response không đủ.

Các assertion có thể gồm:
- Response code và schema.
- State transition hợp lệ.
- Database record và transaction commit.
- Event/queue record.
- Downstream side effect.
- Audit event.
- Counter hoặc metric tăng đúng.
- Không có duplicate hoặc forbidden side effect.
- Latency nằm trong deadline.
- Business invariant được bảo toàn.

Ví dụ invariant:
- Tổng debit và credit của ledger phải cân bằng.
- Một idempotency key chỉ tạo một business operation.
- Tổng số lượng inventory không âm.
- Order không chuyển từ cancelled về paid nếu policy không cho phép.
- Một token không cấp quyền vượt scope.
- Event sequence không bỏ sót bước bắt buộc.

Assertion nên độc lập với implementation càng nhiều càng tốt. Nếu test chỉ gọi cùng một hàm nội bộ mà không kiểm tra kết quả bên ngoài, có thể bỏ lỡ lỗi tích hợp.

## 22. Kiểm tra theo từng lớp và theo đường đi end-to-end

Một test suite tốt kết hợp:
- Component validation: xác nhận thành phần phục hồi.
- Contract validation: schema/API/event tương thích.
- Integration validation: hai hoặc nhiều dependency phối hợp.
- End-to-end journey: người dùng hoàn thành quy trình.
- Business reconciliation: trạng thái cuối phù hợp ledger hoặc source of truth.

Khi end-to-end test fail, các lớp thấp hơn giúp khoanh vùng. Khi tất cả component test pass nhưng journey fail, vấn đề có thể nằm ở orchestration, authorization, data consistency hoặc side effect.

Không thay thế end-to-end bằng nhiều unit test. Ngược lại, không dùng một journey lớn để kiểm tra mọi chi tiết nhỏ vì khó xác định nguyên nhân.

## 23. Ma trận test sau recovery

Một ma trận có thể liên kết scenario, journey và dependency:

| Recovery scenario | Journey cần kiểm tra | Dependency trọng yếu | Bằng chứng |
|---|---|---|---|
| Database restore | Read/write và transaction lookup | Database, KMS, schema | Commit/readback và reconciliation |
| Regional failover | Login, create transaction, query | DNS, identity, database, queue | Synthetic transaction end-to-end |
| Queue backlog recovery | Publish, consume, retry, DLQ | Broker, consumer, downstream | Correlation ID và final state |
| Identity outage recovery | Login, token refresh, authorization | IdP, KMS, session store | Token claims và access decision |
| Object storage recovery | Upload, retrieve, lifecycle | Storage, KMS, CDN | Object checksum và retrieval |
| Payment provider recovery | Sandbox authorization/refund | Gateway, network, credential | Provider reference và ledger state |
| Full service restore | Critical customer journeys | Toàn bộ critical dependency | Business acceptance record |

Ma trận cần được tùy chỉnh theo service. Không phải mọi scenario đều yêu cầu mọi journey; phải chọn theo blast radius và rủi ro của thành phần đã phục hồi.

## 24. Điều phối kiểm tra theo giai đoạn mở traffic

Một recovery plan có thể chia traffic rollout thành các bước:
1. Recovery team only.
2. Synthetic test traffic.
3. Canary hoặc internal users.
4. Small percentage of customer traffic.
5. Expanded traffic.
6. Full traffic.

Ở mỗi bước, xác định:
- Entry criteria.
- Journey/test set cần chạy.
- Traffic limit.
- Observation window.
- SLI/SLO threshold.
- Rollback/stop trigger.
- Người phê duyệt chuyển bước.

Không chuyển sang bước tiếp theo chỉ vì hết thời gian quan sát. Cần kết quả đạt và telemetry đủ tin cậy. Nếu test fail, giữ traffic ở mức hiện tại hoặc rollback theo plan.

## 25. Go/no-go và người có quyền chấp nhận kết quả

End-to-end validation cung cấp evidence; người có thẩm quyền quyết định mở dịch vụ phải được xác định trước.

Vai trò:
- Test owner: chuẩn bị và điều phối test.
- Operator: thực hiện test theo runbook.
- Service owner: chịu trách nhiệm readiness tổng thể.
- Technical lead: đánh giá kỹ thuật và dependency.
- Data owner: xác nhận consistency và business data.
- Security reviewer: xác minh control liên quan.
- Business owner: xác nhận critical journey và tác động nghiệp vụ.
- Incident commander: điều phối trong recovery event.
- Change/release authority: phê duyệt traffic change theo policy.

Một người có thể giữ nhiều vai trò trong nhóm nhỏ, nhưng quyền phê duyệt và trách nhiệm xác minh phải rõ. Test operator không nên tự tuyên bố mọi kết quả business acceptance nếu tổ chức yêu cầu xác nhận độc lập.

### Các kết quả quyết định

| Kết quả | Điều kiện |
|---|---|
| Go – minimum service | Journey P0 đạt, dữ liệu và security control cần thiết được xác minh |
| Go – controlled traffic | P0/P1 đạt, canary và guardrail sẵn sàng |
| Go – full service | Critical journey, capacity, dependency và monitoring đạt |
| Conditional go | Chỉ khi policy cho phép, gap có owner, thời hạn và risk acceptance hợp lệ |
| No-go | Journey trọng yếu fail, dữ liệu không tin cậy, control bắt buộc thiếu hoặc không có bằng chứng |
| Rollback/hold | Canary hoặc post-cutover validation vượt ngưỡng |

Không dùng conditional go để hợp thức hóa một lỗ hổng không có người chấp nhận rủi ro hoặc vi phạm nghĩa vụ bắt buộc.

## 26. Stop condition và rollback trigger

Test hoặc traffic rollout cần dừng khi:
- Synthetic transaction tạo side effect ngoài dự kiến.
- Data integrity assertion fail.
- Duplicate hoặc missing transaction xuất hiện.
- Authentication/authorization sai.
- Error rate hoặc latency vượt guardrail.
- Replication lag hoặc queue age tăng nhanh.
- Dependency critical không sẵn sàng.
- Security agent/audit log mất hiệu lực.
- Monitoring không còn đủ dữ liệu để quyết định.
- Test environment hoặc sandbox bị định tuyến nhầm sang production provider.
- Recovery team mất quyền hoặc kênh liên lạc.

Rollback có thể là chuyển traffic về site trước, tắt feature, chuyển read-only hoặc giữ degraded mode. Phải xác định hành động nào an toàn dựa trên trạng thái dữ liệu; không failback mù quáng nếu hai site đã nhận ghi khác nhau.

## 27. Quản lý kết quả fail và test inconclusive

Khi test fail:
- Lưu test ID, step, timestamp và correlation ID.
- Ghi expected/actual result.
- Thu thập log, trace, metric và record reference.
- Phân loại lỗi: infrastructure, data, identity, dependency, application, business rule hoặc test harness.
- Xác định blast radius.
- Mở incident hoặc remediation ticket theo mức độ.
- Quyết định có tiếp tục traffic rollout không.
- Retest sau khi sửa.

Khi test inconclusive:
- Ghi rõ assertion không thể đánh giá và lý do.
- Kiểm tra telemetry, test oracle hoặc quyền truy cập.
- Không đổi trạng thái thành pass.
- Bổ sung bằng chứng và chạy lại.
- Nếu không thể kiểm tra trong thời gian recovery, ghi thành readiness gap có owner và risk decision.

Không bỏ qua một test fail chỉ vì các test khác pass. Một journey P0 fail có thể chặn go-live dù hàng chục smoke test khác thành công.

## 28. Xử lý kết quả không nhất quán giữa các hệ thống

Sau recovery, các thành phần có thể phản ánh trạng thái khác nhau:
- API trả CONFIRMED nhưng database read replica chưa thấy.
- Order database có record nhưng event chưa được publish.
- Payment provider đã authorize nhưng ledger nội bộ chưa cập nhật.
- Inventory đã giảm nhưng order bị rollback.
- Cache trả dữ liệu cũ.
- Search index chưa rebuild.
- Audit log chưa đồng bộ.

Quy trình:
1. Dùng correlation ID/transaction ID để nối các record.
2. Xác định source of truth cho từng business fact.
3. Kiểm tra commit, event sequence và consumer offset.
4. Xác định trạng thái in-flight/unknown outcome.
5. Chạy reconciliation hoặc replay theo policy.
6. Kiểm tra duplicate và idempotency.
7. Không thực hiện bù trừ thủ công khi chưa hiểu side effect.
8. Ghi kết quả và owner xác nhận.

Không lấy một hệ thống đọc thuận tiện nhất làm source of truth nếu nghiệp vụ đã chỉ định ledger hoặc hệ thống khác.

## 29. Kiểm tra synthetic monitoring liên tục sau recovery

Sau khi critical journey pass một lần, có thể duy trì synthetic monitor trong giai đoạn stabilization.

Synthetic monitoring nên:
- Chạy từ vị trí/network đại diện người dùng.
- Dùng identity test có quyền giới hạn.
- Thực hiện journey ít side effect hoặc transaction được cleanup.
- Có interval và timeout hợp lý.
- Ghi correlation ID.
- Phát alert theo service SLO.
- Có lịch bảo trì và suppression có kiểm soát.
- Không tạo tải đáng kể.
- Có owner và quy trình cập nhật khi API thay đổi.

Một lần test thành công là bằng chứng tại thời điểm đó. Monitoring lặp lại giúp phát hiện lỗi tái xuất hiện, nhưng không thay thế business acceptance hoặc reconciliation sau recovery.

## 30. Kiểm soát test harness và test automation

Automation có thể chạy nhanh và nhất quán, nhưng cũng có thể tạo lỗi diện rộng nếu cấu hình sai.

Kiểm soát:
- Version control test definitions.
- Review thay đổi và peer approval.
- Secret management.
- Least privilege.
- Environment binding rõ ràng.
- Test data isolation.
- Rate limit và concurrency cap.
- Idempotency.
- Timeout/retry policy.
- Evidence retention.
- Audit actor và run ID.
- Stop/abort control.
- Cleanup và expiry.
- Không cho phép test runner tự sửa production state ngoài scope.

Test harness cần fail closed nếu environment, tenant hoặc provider endpoint không xác định. Tránh fallback mặc định từ sandbox sang live endpoint.

## 31. Test data, privacy và bảo mật

Test data cần được phân loại như dữ liệu vận hành:
- Không sao chép dữ liệu cá nhân thật nếu không có cơ sở và kiểm soát.
- Dùng synthetic hoặc masked data.
- Giới hạn quyền truy cập.
- Mã hóa khi lưu/truyền.
- Không đưa token, password hoặc key vào fixture.
- Không log full payload nếu chứa thông tin nhạy cảm.
- Có retention và cleanup.
- Lưu evidence reference thay vì bản sao dữ liệu.
- Kiểm tra dữ liệu test không đi sang analytics hoặc customer notification ngoài ý muốn.

Với dữ liệu production được dùng để validation, cần approval và quy trình masking/access phù hợp. Xác định ai có thể xem evidence và thời gian giữ.

## 32. Kiểm tra khả năng phục hồi của các kênh vận hành

Sau recovery, nhóm vận hành cần tiếp tục quan sát và điều phối. Kiểm tra:
- On-call schedule và contact directory.
- Incident bridge và out-of-band channel.
- Alert routing và acknowledgment.
- Runbook access.
- Dashboard và logs.
- Break-glass access.
- Vendor support portal/hotline.
- Communication template.
- Handoff giữa các ca.

Nếu dịch vụ chạy nhưng không có alert hoặc không liên lạc được on-call, readiness vẫn chưa đầy đủ. End-to-end validation nên bao gồm một kiểm tra notification test hoặc alert test an toàn khi có yêu cầu.

## 33. Xác minh recovery không tạo regression bảo mật

Snapshot hoặc image được khôi phục có thể chứa cấu hình cũ. Sau recovery cần kiểm tra:
- Patch/version và known vulnerability.
- Security baseline.
- IAM policy và group membership.
- Secret/certificate validity.
- Firewall/NetworkPolicy.
- Encryption setting.
- EDR/monitoring agent.
- Audit logging.
- Data retention và backup policy.
- Temporary admin access.

So sánh với baseline được phê duyệt. Nếu một kiểm soát bị lùi, ghi rõ phạm vi, biện pháp tạm và quyết định có thẩm quyền trước khi mở traffic.

## 34. Xây dựng test catalog cho mỗi service

Một test catalog có thể gồm:
- Test ID và tên journey.
- Business capability.
- Priority.
- Recovery scenario applicability.
- Preconditions.
- Test data/fixture.
- Actor/role.
- Steps.
- Expected result.
- Assertions.
- Timeout/SLO.
- Side effects.
- Cleanup.
- Evidence references.
- Owner.
- Last run/version.
- Known limitation.

Catalog cần có mapping từ business capability đến API, event, database và dependency. Khi service thay đổi, owner biết test nào phải cập nhật. Không để test catalog trở thành tài liệu tĩnh không có người duy trì.

## 35. Ví dụ test case: tạo và xác nhận đơn hàng sau failover

**Mục tiêu:** xác nhận người dùng test có thể tạo đơn, payment sandbox được authorize, inventory được cập nhật và trạng thái cuối nhất quán sau khi traffic chuyển sang recovery region.

**Preconditions:**
- Recovery region đã được chọn làm active.
- Database và queue ở trạng thái healthy.
- Test tenant đã được bật.
- Payment endpoint trỏ sandbox.
- Email/shipping side effect được chuyển đến sink.
- Test identity có quyền tối thiểu.
- Correlation ID và idempotency key được tạo.

**Steps:**
1. Đăng nhập bằng test identity.
2. Đọc product và inventory.
3. Tạo order với idempotency key.
4. Đọc lại order qua API.
5. Kiểm tra payment sandbox reference.
6. Kiểm tra inventory đã giảm đúng một lần.
7. Kiểm tra event order-created.
8. Kiểm tra notification sink.
9. Gửi lại cùng request để kiểm tra idempotency.
10. Đối soát order, payment và inventory.
11. Lưu evidence và cleanup test data theo policy.

**Expected:**
- Một order duy nhất.
- Một authorization sandbox.
- Inventory giảm đúng số lượng.
- Event có correlation ID đúng.
- Không gửi email hoặc shipment thật.
- Retry không tạo duplicate.
- Audit record đầy đủ.
- Tất cả bước hoàn tất trong deadline đã định.

Nếu order tạo thành công nhưng inventory không cập nhật, journey fail dù API trả 201. Không mở full traffic cho đến khi nguyên nhân và phạm vi được xử lý hoặc có quyết định readiness hợp lệ.

## 36. Ví dụ test case: xác thực và phân quyền sau restore identity

**Mục tiêu:** xác nhận identity flow và access policy hoạt động sau khi khôi phục IdP/session store.

Kiểm tra:
- User test đăng nhập thành công.
- Token issuer/audience đúng.
- Token có scope cần thiết và không có scope dư.
- User không có quyền bị từ chối.
- Refresh token hoạt động theo policy.
- Logout/revocation có hiệu lực.
- Service-to-service identity được xác thực.
- Audit log ghi nhận login và denied access.
- Clock skew không làm token invalid.
- Certificate/key được truy cập từ recovery environment.

Một test chỉ chứng minh admin login thành công không đủ. Cần positive và negative authorization cases để phát hiện quyền bị mở rộng ngoài ý muốn.

## 37. Ví dụ test case: queue và event sau recovery

**Mục tiêu:** xác nhận event được publish, consumer xử lý và side effect được ghi đúng sau khi broker hoặc region phục hồi.

Steps:
1. Gửi event test với unique event ID.
2. Xác minh broker nhận event.
3. Kiểm tra consumer group đang active.
4. Theo dõi event đến consumer acknowledgment.
5. Xác minh downstream record.
6. Gửi lại event để test duplicate handling.
7. Kiểm tra retry/DLQ.
8. Xác minh sequence và ordering nếu bắt buộc.
9. Đối chiếu source event với business state.
10. Dọn dữ liệu test theo policy.

Không coi message đã được publish là message đã được xử lý. Đo đến khi business side effect đạt.

## 38. Ví dụ YAML cho end-to-end validation record

Ví dụ dưới đây minh họa cấu trúc. ID, tên service, thời gian và kết quả là giả định; record thực tế phải lấy từ test run.

~~~yaml
validation_run:
  id: E2E-RECOVERY-2026-008
  service_id: order-platform
  recovery_event_id: INC-2041
  environment: production-recovery
  region: recovery-region
  status: passed
  started_at: "2026-12-01T03:00:00Z"
  completed_at: "2026-12-01T03:06:30Z"

scope:
  recovery_stage: controlled_traffic
  business_journeys:
    - order-create
    - payment-sandbox
    - inventory-update
  test_tenant: recovery-validation
  synthetic: true

identity:
  actor_ref: test-identity-order-validation
  role: order-test-user
  credential_source: secret-manager-reference

assertions:
  - id: ASSERT-001
    description: Order persisted and readable
    result: passed
    evidence_ref: EVIDENCE-ORDER-001
  - id: ASSERT-002
    description: Payment sandbox authorization completed
    result: passed
    evidence_ref: EVIDENCE-PAYMENT-001
  - id: ASSERT-003
    description: Inventory decremented exactly once
    result: passed
    evidence_ref: EVIDENCE-INVENTORY-001
  - id: ASSERT-004
    description: Retry with same idempotency key created no duplicate
    result: passed
    evidence_ref: EVIDENCE-IDEMPOTENCY-001

side_effects:
  real_payment: false
  real_shipment: false
  customer_notification: false
  audit_record_created: true

decision:
  technical_owner: order-platform-owner
  business_validator: commerce-business-owner
  incident_commander: incident-commander-id
  outcome: minimum_business_service_accepted
  decision_at: "2026-12-01T03:07:00Z"

cleanup:
  required: true
  status: pending
  owner: validation-operator
  ticket: CLEANUP-VAL-008
~~~

Không ghi status passed trước khi các assertion chạy xong. Không đưa credential, customer data hoặc secret trực tiếp vào validation record.

## 39. Runbook xác nhận nghiệp vụ sau phục hồi

1. Xác nhận incident/recovery event ID và recovery stage.
2. Đọc recovery runbook và test catalog đúng version.
3. Xác nhận service owner, test owner, business validator và incident commander.
4. Kiểm tra technical readiness, dependency và security gate.
5. Xác nhận test tenant, identity, fixture và provider sandbox.
6. Kiểm tra test environment/traffic routing để tránh side effect thật.
7. Chạy journey P0 theo thứ tự đã định.
8. Thu thập correlation ID, response, event, database state và audit evidence.
9. Đối chiếu expected state và data consistency.
10. Kiểm tra duplicate, retry, queue và downstream side effect.
11. Chạy journey P1 theo recovery stage.
12. Tổng hợp pass/fail/inconclusive và lỗi còn lại.
13. Trình kết quả cho business owner và người có quyền quyết định.
14. Chỉ chuyển traffic stage khi exit criteria đạt.
15. Theo dõi synthetic journey sau khi mở traffic.
16. Cleanup test data và đóng validation record.
17. Cập nhật ORR evidence, remediation và follow-up.

Nếu P0 fail hoặc evidence không đủ, giữ dịch vụ ở mức traffic hiện tại hoặc thực hiện hold/rollback theo recovery plan.

## 40. Runbook khi synthetic transaction tạo side effect thật

1. Dừng test runner và các schedule liên quan.
2. Ghi test ID, correlation ID, actor và thời điểm.
3. Xác định side effect đã xảy ra ở hệ thống nào.
4. Thông báo incident commander và business/service owner.
5. Không tự xóa ledger, audit hoặc record để che dấu.
6. Đánh giá có thể reverse/compensate theo quy trình nghiệp vụ không.
7. Xin phê duyệt cho hành động bù trừ nếu cần.
8. Xác minh customer/provider impact.
9. Giữ evidence và audit trail.
10. Sửa routing, marker, sandbox binding hoặc permission.
11. Chạy lại test trong môi trường an toàn.
12. Chỉ mở lại automation sau khi owner xác nhận.

Nếu test có thể gây giao dịch tài chính hoặc thông báo khách hàng, xử lý như incident theo mức tác động; không coi là lỗi test đơn thuần.

## 41. Runbook khi test fail do dữ liệu không nhất quán

1. Dừng các test có thể tạo thêm side effect phụ thuộc dữ liệu lỗi.
2. Lưu correlation ID, transaction ID và expected/actual state.
3. Xác định source of truth cho từng business fact.
4. Kiểm tra commit, replication, event sequence và consumer offset.
5. Phân loại missing, duplicate, stale, in-flight và unknown outcome.
6. Đối soát với ledger/provider/downstream.
7. Đánh giá khả năng replay hoặc compensating transaction.
8. Thực hiện recovery theo owner và approval.
9. Chạy lại assertions trên dữ liệu đã ổn định.
10. Ghi gap, nguyên nhân và remediation.
11. Đánh giá tác động đến RPO và readiness decision.

Không retry tạo transaction mới khi outcome cũ chưa được xác định. Tra cứu bằng idempotency key hoặc transaction ID trước.

## 42. Runbook khi một dependency chưa sẵn sàng

1. Xác định dependency và journey bị ảnh hưởng.
2. Kiểm tra DNS, route, TLS, identity, credential và provider status.
3. Xác minh dependency có thuộc recovery scope không.
4. Kiểm tra timeout, retry và circuit breaker.
5. Dùng health/contract test không gây side effect.
6. Liên hệ dependency owner hoặc vendor qua kênh đã xác minh.
7. Xác định có fallback/degraded mode được phê duyệt không.
8. Không bypass security hoặc data validation để làm test pass.
9. Ghi rõ chức năng bị giới hạn và business impact.
10. Chỉ tiếp tục traffic theo điều kiện go/no-go đã được phê duyệt.

## 43. Lưu trữ evidence và khả năng truy xuất

Một validation record cần cho phép người review tái dựng điều gì đã được kiểm tra và kết quả ra sao.

Evidence có thể gồm:
- Test plan và version.
- Recovery event/test ID.
- Test run ID.
- Actor và role.
- Start/end timestamp.
- Environment, region và routing.
- Request/response reference.
- Correlation/transaction ID.
- Database/event/queue state.
- Assertion result.
- Metrics/logs/traces.
- Provider sandbox reference.
- Data reconciliation.
- Cleanup record.
- Business acceptance.
- Go/no-go decision.

Bằng chứng phải có timestamp, source, owner và retention. Không cần lưu toàn bộ payload nếu chứa dữ liệu nhạy cảm; có thể lưu hash, record ID hoặc secured reference. Đảm bảo evidence không bị sửa đổi mà không có audit trail.

## 44. Đo chất lượng end-to-end validation

Các metric có thể gồm:
- Critical journey coverage.
- Tỷ lệ P0/P1 test pass.
- Số test fail/inconclusive.
- Time to first successful business transaction.
- Time to complete validation.
- Tỷ lệ assertion có evidence.
- Tỷ lệ synthetic transaction có side effect ngoài ý muốn.
- Duplicate/missing transaction findings.
- Dependency validation coverage.
- Test data cleanup success.
- Age của test catalog.
- Số gap readiness chưa đóng.
- Số lần retest sau remediation.
- Tỷ lệ recovery event có business sign-off.

Không tối ưu pass rate bằng cách bỏ test khó hoặc giảm assertion. Khi test fail, đó là tín hiệu về readiness; không phải lý do để sửa test cho pass nếu behavior vẫn sai.

## 45. Tích hợp với SLI/SLO và recovery objectives

End-to-end validation hỗ trợ xác nhận service quality sau recovery, nhưng không thay thế SLI/SLO hoặc RTO/RPO.

Liên kết:
- Critical journey có SLI về success rate, latency và correctness.
- RTO xác định thời gian đạt mức phục hồi đã thống nhất.
- RPO xác định điểm dữ liệu có thể phục hồi.
- End-to-end test xác nhận journey và side effect đúng.
- Synthetic monitor theo dõi sau recovery.
- Data reconciliation xác minh integrity.
- ORR tổng hợp target, actual, test evidence và risk.

Một journey pass nhưng latency vượt SLO vẫn có thể chưa sẵn sàng mở full traffic. Một journey pass nhưng data gap chưa đối soát cũng chưa đủ để tuyên bố business recovery hoàn tất.

## 46. Quản lý thay đổi test catalog

Khi API, schema, business rule hoặc dependency thay đổi:
- Xác định journey bị ảnh hưởng.
- Cập nhật fixture và expected state.
- Cập nhật test identity/permission.
- Cập nhật sandbox/provider configuration.
- Review side effect và cleanup.
- Chạy contract/integration test.
- Version hóa test definition.
- Peer review và approval.
- Lưu kết quả regression.
- Cập nhật recovery runbook và ORR.

Test catalog cần được sở hữu cùng service. Không để test case phụ thuộc endpoint hoặc field đã deprecated nhưng vẫn được dùng làm readiness gate.

## 47. Bảo đảm khả năng chạy test khi hệ thống chính bị lỗi

Recovery validation không nên phụ thuộc hoàn toàn vào hệ thống vừa bị gián đoạn.

Kiểm tra:
- Test definitions có bản truy cập ngoài failure domain.
- Test runner có thể chạy từ recovery region.
- Test credentials có quy trình truy cập khẩn cấp.
- Secret manager/KMS có khả năng phục vụ recovery.
- Evidence store có thể ghi khi primary region unavailable.
- Dashboard/logs có thể xem từ control plane độc lập.
- Business validator có kênh liên lạc dự phòng.
- Test data/fixture có thể tái tạo.
- Provider sandbox hoặc mock service sẵn sàng.

Nếu test harness chỉ nằm ở primary region và không thể chạy sau failover, đó là một dependency readiness gap cần xử lý.

## 48. Bằng chứng cần có trong ORR

| Evidence | Điều cần chứng minh |
|---|---|
| Business journey catalog | Các luồng P0/P1 và owner được xác định |
| Recovery acceptance criteria | Điều kiện pass/fail và service level rõ |
| Test plan/version | Kịch bản, precondition, timeout và test data |
| Synthetic transaction design | Identity, tenant, marker, sandbox và side effect |
| Test data/fixture | Initial state, expected state và cleanup |
| Dependency matrix | Các thành phần cần xác nhận sau recovery |
| Data integrity checks | Read/write, consistency, ledger và reconciliation |
| Queue/event validation | Publish, consume, retry, DLQ và final state |
| Security validation | Identity, access, network, secrets và audit |
| Observability validation | Metrics/logs/traces/alerts sau recovery |
| Test execution report | Run ID, assertions, timestamps và kết quả |
| Business sign-off | Xác nhận journey trọng yếu |
| Go/no-go record | Quyết định, authority và điều kiện |
| Failure/rollback runbook | Stop condition và hành động khi fail |
| Cleanup evidence | Test data và side effect được xử lý |
| Remediation register | Gap, owner, due date và retest |

ORR cần xem bằng chứng đủ mới, đúng release và đúng recovery architecture. Một test pass trên version cũ hoặc một sandbox không đại diện không tự chứng minh production readiness.

## 49. Checklist readiness

| Câu hỏi | Điều kiện có thể chấp nhận |
|---|---|
| Critical business journey đã được xác định chưa? | Có P0/P1, owner và scope |
| Recovery acceptance criteria có rõ không? | Có expected result, timeout và assertion |
| Có test plan versioned không? | Có precondition, actor, steps và evidence |
| Synthetic transaction có an toàn không? | Có test identity, marker, sandbox và side-effect control |
| Test data có được cô lập không? | Có fixture, cleanup và retention |
| Authentication/authorization đã test chưa? | Có positive và negative cases |
| Read/write và data integrity đã xác minh chưa? | Có commit/readback/reconciliation |
| Queue và event đã kiểm tra chưa? | Có consumer, sequence, retry và final state |
| Dependency bên ngoài đã kiểm tra chưa? | Có endpoint, TLS, auth và sandbox result |
| Idempotency/retry có hoạt động không? | Không tạo duplicate business action |
| Degraded mode có được xác định không? | Có giới hạn, owner và exit criteria |
| Capacity/latency có đạt guardrail không? | Có telemetry và traffic limit |
| Observability/alerting đã hoạt động chưa? | Có telemetry mới và notification test |
| Security control có được xác minh không? | Có IAM, network, secret, EDR và audit evidence |
| Có stop/rollback trigger không? | Có owner và hành động rõ |
| Business owner đã xác nhận chưa? | Có sign-off theo authority |
| Evidence có thể truy xuất không? | Có run ID, timestamp, source và retention |
| ORR có đầy đủ không? | Có test, kết quả, quyết định và gap |

Nếu P0 journey chưa đạt, data integrity chưa được xác minh hoặc test chưa đủ bằng chứng, dịch vụ chưa thể được xem là đã phục hồi đầy đủ chỉ dựa trên health check.

## 50. Những sai lầm thường gặp

**Chỉ kiểm tra endpoint trả HTTP 200.** Endpoint có thể hoạt động nhưng business state sai. Kiểm tra transaction và side effect xuyên suốt.

**Chỉ test happy path.** Lỗi authorization, duplicate, timeout hoặc retry có thể xuất hiện sau recovery. Thêm negative case và idempotency assertion.

**Dùng dữ liệu khách hàng thật để test.** Có thể tạo side effect và vi phạm quyền riêng tư. Dùng synthetic fixture hoặc data đã được phê duyệt/masking.

**Gửi giao dịch thật đến provider.** Có thể thu tiền hoặc gửi hàng. Dùng sandbox và xác minh routing.

**Không kiểm tra downstream.** API trả thành công nhưng queue hoặc consumer chưa xử lý. Theo dõi đến business final state.

**Không phân biệt minimum service với full recovery.** Người dùng tưởng mọi chức năng đã sẵn sàng. Ghi rõ recovery stage và chức năng còn giới hạn.

**Không kiểm tra duplicate sau retry.** Có thể double charge hoặc tạo nhiều đơn. Kiểm tra idempotency key và transaction ID.

**Không kiểm tra dữ liệu sau restore.** Process khỏe nhưng dữ liệu sai hoặc thiếu. Chạy reconciliation và invariant checks.

**Không có stop condition.** Test gây side effect hoặc tải quá lớn. Có abort trigger và người điều phối.

**Không lưu bằng chứng.** Không thể chứng minh kết quả hoặc phân tích lại. Ghi run ID, correlation ID, assertion và source.

**Để test catalog lỗi thời.** Test không còn đại diện behavior hiện tại. Version hóa và review theo thay đổi service.

**Người chạy test tự phê duyệt go-live.** Thiếu xác nhận độc lập. Xác định business validator và decision authority.

## 51. Tiêu chí hoàn tất xác nhận tính năng nghiệp vụ sau phục hồi

Bước đánh giá có thể được xem là hoàn tất khi:

- Critical business journey P0/P1 được xác định theo BIA và service scope.
- Mỗi journey có recovery acceptance criteria, expected state, timeout và assertion.
- Test plan và test catalog được version hóa, có owner.
- Test identity, fixture và synthetic transaction có phạm vi an toàn.
- Side effect thật được ngăn chặn hoặc kiểm soát theo phê duyệt.
- Authentication, authorization, read/write và data integrity được xác minh.
- Queue, event, retry, idempotency và downstream state được kiểm tra.
- External dependency, DNS, routing và provider sandbox được xác minh.
- Degraded mode và recovery stage được công khai cùng exit criteria.
- Capacity, latency, observability, alerting và security control đạt guardrail.
- Stop condition, rollback và xử lý test fail/inconclusive có runbook.
- Business owner hoặc người được ủy quyền xác nhận critical journey.
- Go/no-go decision có authority, timestamp và evidence.
- Test data được cleanup theo policy và không còn side effect ngoài ý muốn.
- Evidence được lưu an toàn, truy xuất được và gắn với recovery event/release.
- Gap có owner, due date, remediation và retest criteria.
- ORR tham chiếu đúng test version, kết quả và mức dịch vụ được chấp nhận.

Khi nhóm có thể thực hiện một giao dịch đại diện từ đầu đến cuối, xác minh trạng thái dữ liệu và mọi side effect, chứng minh người dùng có quyền phù hợp, quan sát được các dependency và có người nghiệp vụ xác nhận kết quả, dịch vụ mới có bằng chứng đủ mạnh để chuyển từ trạng thái kỹ thuật đã khởi động sang trạng thái nghiệp vụ sẵn sàng phục vụ.
