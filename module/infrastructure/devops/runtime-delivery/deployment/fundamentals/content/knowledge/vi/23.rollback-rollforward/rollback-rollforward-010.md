# Hoàn tác và sửa tiếp

## Xác minh hệ thống sau hoàn tác thay vì chỉ xác nhận lệnh đã chạy

Một lệnh rollback trả về exit code 0 chỉ cho biết công cụ đã hoàn tất thao tác theo cách nó báo cáo. Điều đó chưa chứng minh mọi instance đã chạy phiên bản cũ, traffic đã quay về backend ổn định, dữ liệu còn nhất quán hoặc người dùng đã có thể tiếp tục giao dịch bình thường.

Rollback thường tác động qua nhiều lớp và có độ trễ khác nhau. Orchestrator có thể đã nhận desired state mới nhưng Pod vẫn đang khởi động; load balancer có thể đang drain kết nối; một số worker có thể tiếp tục xử lý message từ phiên bản lỗi; database vẫn giữ dữ liệu mà phiên bản mới đã ghi. Vì vậy, sau rollback phải kiểm tra trạng thái thực tế và kết quả nghiệp vụ trên toàn bộ phạm vi bị ảnh hưởng.

Trong module **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, post-rollback verification là bước xác nhận phục hồi. Nó nối hành động khôi phục với bằng chứng rằng dịch vụ đã trở lại trạng thái có thể phục vụ, dữ liệu được bảo toàn và các side effect của release lỗi đã được xử lý.

### 1. Lệnh rollback thành công và hệ thống phục hồi thành công là hai việc khác nhau

Một công cụ triển khai có thể báo thành công khi API của control plane chấp nhận yêu cầu cập nhật revision. Sau đó, controller mới bắt đầu tạo replica, chờ readiness, cập nhật endpoint và điều phối traffic. Nếu bước sau thất bại hoặc bị kẹt, lệnh ban đầu vẫn có thể đã trả về thành công.

Phân biệt các trạng thái:

- **Command accepted:** công cụ nhận yêu cầu rollback và trả kết quả.
- **Desired state updated:** cấu hình mong muốn đã trỏ về revision hoặc artifact cần khôi phục.
- **Workload converged:** các instance thực tế đã đạt revision, cấu hình và số lượng mong muốn.
- **Traffic restored:** routing thực tế đã đưa request đến backend ổn định.
- **Service recovered:** các luồng kỹ thuật và nghiệp vụ cần thiết hoạt động trong ngưỡng chấp nhận.
- **Incident contained/resolved:** ảnh hưởng đã được giới hạn, dữ liệu và side effect đã được đánh giá, các điều kiện đóng sự cố đạt.

Không nên gộp tất cả thành một trạng thái “rollback success”. Pipeline và runbook cần ghi nhận từng lớp để biết hệ thống đang ở đâu và bước nào còn thiếu.

| Bằng chứng | Điều chứng minh | Điều chưa chứng minh |
|---|---|---|
| Lệnh rollback exit code 0 | Công cụ báo thao tác thành công | Workload đã hội tụ và traffic đã phục hồi |
| Desired revision trỏ về bản cũ | Nguồn cấu hình yêu cầu bản cũ | Tất cả replica đã chạy bản cũ |
| Deployment rollout complete | Điều kiện rollout của workload đạt | Nghiệp vụ và dữ liệu đúng |
| Health endpoint trả 200 | Endpoint health trả phản hồi | Người dùng hoàn tất được giao dịch |
| Traffic weight về 100% stable | Bộ định tuyến khai báo tỷ lệ mong muốn | Không còn kết nối cũ hoặc request đang chạy trên bản lỗi |
| Smoke test pass | Luồng kiểm tra cụ thể hoạt động | Tất cả cohort, region và tác vụ nền đều ổn |

### 2. Xác định phạm vi rollback trước khi xác minh

Trước khi kiểm tra, cần biết chính xác rollback đã tác động đến những thành phần nào. Một release có thể bao gồm nhiều service, worker, migration, cấu hình, feature flag và route. Chỉ kiểm tra API chính có thể bỏ sót thành phần vẫn chạy logic mới.

Ghi nhận tối thiểu:

- Release ID, service và môi trường.
- Artifact digest trước release, artifact gây lỗi và artifact được khôi phục.
- Config version, secret reference/version và feature flag liên quan.
- Deployment revision, replica set, task hoặc instance group.
- Region, zone, cluster, namespace và tenant/cohort bị ảnh hưởng.
- Routing rule, canary weight, ingress, gateway và service discovery.
- Migration/schema version và data job đã chạy.
- Worker, scheduler, queue consumer và downstream service.
- Khoảng thời gian release lỗi đã nhận traffic hoặc xử lý dữ liệu.

Phạm vi xác minh phải bao gồm cả nơi phát sinh lỗi và nơi nhận side effect. Nếu API đã rollback nhưng worker vẫn chạy image mới, trạng thái phục hồi chưa hoàn tất.

### 3. Xác minh artifact và revision thực tế

Đầu tiên, xác nhận workload đang chạy đúng artifact đã chọn để rollback:

- Image digest hoặc package checksum khớp với bản stable đã lưu.
- Release/source revision và build provenance đúng.
- Không còn replica, task hoặc instance chạy digest lỗi trong phạm vi cần rollback.
- Các worker, cron job, consumer và scheduled task cũng đã về revision tương thích.
- Artifact vẫn được lấy từ registry đáng tin cậy và chữ ký/provenance đáp ứng policy.

Không chỉ kiểm tra tag như `stable` hoặc `previous` nếu tag có thể bị ghi đè. Hãy đối chiếu digest bất biến. Một deployment có thể chứa nhiều replica trong quá trình thay thế; cần quan sát toàn bộ tập instance thay vì kiểm tra một Pod đại diện.

Nếu một số instance chưa thể thay thế vì đang xử lý request dài, hãy ghi rõ trạng thái draining và thời hạn chờ. Không đánh dấu hoàn tất khi một instance lỗi vẫn có thể nhận request mới.

### 4. Xác minh desired state và actual state đã hội tụ

Sau rollback, so sánh trạng thái mong muốn với trạng thái thực tế:

| Thuộc tính | Desired state sau rollback | Actual state cần xác minh |
|---|---|---|
| Artifact | Digest/revision stable | Digest đang chạy trên từng instance |
| Replica | Số lượng hoặc autoscaling policy | Instance tồn tại, Ready và không có bản lỗi |
| Config | Config version đã chọn | Workload thực sự nạp version đó |
| Secret | Secret reference/version tương thích | Credential được nạp và kết nối thành công |
| Health | Probe policy | Startup/readiness/liveness của từng instance |
| Network | Endpoint và route stable | Endpoint thực tế và kết nối từ client |
| Traffic | Tỷ lệ stable mong muốn | Request thực tế phân phối theo version |
| Data | Schema/data state được chấp nhận | Migration version, invariant và đối soát |

Trong mô hình declarative, controller có thể cần thời gian để reconcile. Nếu actual state không hội tụ, hãy kiểm tra event, condition, controller log, admission policy, quota và dependency. Đừng liên tục chạy lại cùng lệnh rollback khi chưa biết controller đang xử lý gì.

Với GitOps, cập nhật desired state trong Git hoặc nguồn khai báo có thẩm quyền. Nếu chỉ sửa trực tiếp cluster, controller có thể đưa hệ thống trở lại revision lỗi ở vòng reconcile tiếp theo. Sau thay đổi khẩn cấp, cần xác minh Git revision và actual state cùng phản ánh trạng thái đã chọn.

### 5. Xác minh rollout và trạng thái của từng instance

Một workload có thể báo tổng thể sẵn sàng trong khi một phần replica vẫn chưa đạt trạng thái mong muốn. Kiểm tra:

- Số replica desired, available, ready và updated.
- Revision/template hash của từng replica.
- Startup probe đã hoàn tất.
- Readiness đạt trước khi endpoint nhận traffic.
- Không có crash loop, OOM kill, restart tăng bất thường hoặc image pull failure.
- Không còn instance lỗi được giữ trong endpoint set.
- Capacity sau rollback đủ để xử lý traffic hiện tại.
- Autoscaler không liên tục tăng/giảm ngoài dự kiến.

Với hệ thống có nhiều cluster hoặc region, thực hiện kiểm tra theo từng vùng. Một region có thể đã rollback trong khi region khác còn ở phiên bản lỗi hoặc chưa nhận được cấu hình mới.

### 6. Xác minh routing và traffic thực tế

Rollback traffic cần được kiểm tra ở lớp định tuyến thực tế, không chỉ ở cấu hình khai báo. Các điểm cần xác minh:

- Load balancer, ingress, gateway hoặc service mesh trỏ đến backend stable.
- Tỷ lệ traffic theo release/version đúng với mục tiêu.
- Không còn route, header rule, cookie rule hoặc cohort rule gửi request mới đến bản lỗi.
- DNS/service discovery không còn trả endpoint cũ ngoài ý muốn.
- Endpoint list chỉ chứa instance đủ điều kiện.
- Sticky session, connection reuse và long-lived connection đã được xử lý.
- Request đang chạy trên instance cũ đã hoàn tất hoặc được drain theo policy.
- Health check của backend stable vẫn đạt khi nhận lại tải.

Traffic weight bằng 0 không nhất thiết có nghĩa là không còn request nào đến backend. Một số request đã được định tuyến trước đó, kết nối WebSocket hoặc connection pool có thể tồn tại sau khi thay rule. Cần xem metric theo version, access log và trạng thái connection/drain.

### 7. Xác minh health và khả năng phục vụ

Health check là lớp kiểm tra ban đầu. Sau rollback cần xác minh:

- Ứng dụng khởi động và nạp cấu hình thành công.
- Readiness phản ánh đúng khả năng nhận request.
- Liveness không gây restart loop.
- Dependency bắt buộc truy cập được.
- Database pool, thread pool và connection pool ở trạng thái ổn định.
- Error rate, timeout và retry không tăng bất thường.
- CPU, memory, disk, queue và network saturation nằm trong ngưỡng.

Không nên làm readiness probe phụ thuộc vào mọi dịch vụ tùy chọn. Cần hiểu hợp đồng health của ứng dụng: dependency nào bắt buộc để phục vụ chức năng cốt lõi, dependency nào có thể degraded mà không cần loại instance khỏi traffic.

Một health endpoint trả 200 không đủ để đóng rollback. Hãy kết hợp smoke test và kiểm tra metric sau khi traffic đã được chuyển.

### 8. Chạy smoke test và synthetic transaction sau rollback

Smoke test nên xác minh một tập luồng thiết yếu với rủi ro thấp:

- Endpoint chính trả response đúng schema và nội dung cơ bản.
- Xác thực và authorization hoạt động.
- Đọc được dữ liệu cần thiết.
- Một thao tác ghi thử có thể hoàn tất nếu có tenant/dữ liệu test riêng.
- Event hoặc message được phát đúng nếu luồng nghiệp vụ yêu cầu.
- Không còn phản hồi từ nhánh tính năng đã bị tắt.

Synthetic transaction kiểm tra một hành trình nhiều bước, nhưng có thể tạo side effect. Sử dụng tài khoản/tenant test, correlation ID, giới hạn số lần chạy và cleanup rõ ràng. Không dùng giao dịch thanh toán, email, SMS hoặc webhook thật ngoài phạm vi được kiểm soát.

Kiểm tra nội dung và kết quả nghiệp vụ, không chỉ HTTP status. Ví dụ, API trả 200 nhưng phí đơn hàng vẫn bị tính sai thì rollback chưa phục hồi được hành vi cần thiết.

### 9. Xác minh cấu hình, secret và identity

Rollback artifact có thể không đồng nghĩa rollback toàn bộ cấu hình. Một release có thể đã thay đổi ConfigMap, environment, secret reference, certificate, IAM policy hoặc feature flag.

Kiểm tra:

- Config version/checksum đúng với revision stable.
- Feature flag và targeting rule ở trạng thái mong muốn.
- Secret reference/version vẫn hợp lệ với phiên bản đã rollback.
- Credential cũ có còn hiệu lực và chưa bị thu hồi ngoài dự kiến.
- Workload identity có đúng quyền và audience.
- Certificate, trust chain và TLS configuration còn tương thích.
- Network policy, firewall và route không bị thay đổi ngoài kế hoạch.
- Không có giá trị secret bị in vào log trong quá trình rollback.

Không khôi phục secret cũ nếu credential đó đã bị lộ hoặc bị thu hồi vì lý do bảo mật. Trong tình huống đó, cần cập nhật phiên bản ứng dụng stable để dùng credential mới và xác minh kết nối, thay vì quay lại một trạng thái không còn an toàn.

### 10. Kiểm tra database schema và migration state

Application rollback không tự đảo ngược schema. Sau rollback, cần xác minh:

- Migration nào đã chạy và migration nào đang ở trạng thái dở dang.
- Schema hiện tại có tương thích với artifact stable không.
- Các cột, bảng, index và constraint cũ còn tồn tại khi phiên bản trước cần chúng.
- Migration runner không còn chạy hoặc retry ngoài ý muốn.
- Backfill/CDC/dual-write có được dừng, tiếp tục hay đối soát theo kế hoạch.
- Các writer/reader cũ và mới đang dùng đúng cấu trúc.
- Không có transaction bị treo hoặc lock còn giữ từ thao tác migration.

Không chạy migration ngược một cách tự động chỉ vì application đã rollback. Một migration có thể không đảo ngược được hoặc việc đảo ngược có thể làm mất dữ liệu hợp lệ. Nếu schema cần sửa, dùng kế hoạch migration riêng với backup, precondition, postcondition và kiểm soát tương thích.

### 11. Xác minh tính toàn vẹn dữ liệu

Một rollback được xem là phục hồi tốt khi dữ liệu không chỉ truy cập được mà còn đáp ứng invariant nghiệp vụ.

Các kiểm tra có thể gồm:

- Row count hoặc số lượng đối tượng theo trạng thái nghiệp vụ.
- Null, duplicate và uniqueness constraint.
- Referential integrity và quan hệ giữa các bảng.
- Tổng tiền, số lượng, số dư hoặc các giá trị tổng hợp quan trọng.
- Checksum/hash trên tập dữ liệu có cùng snapshot hoặc watermark.
- Trạng thái event, outbox, inbox và message processing.
- Các bản ghi được tạo/cập nhật trong khoảng release lỗi.
- So sánh dữ liệu trước/sau theo quy tắc nghiệp vụ.

Khi dữ liệu vẫn đang thay đổi, hai lần đếm tại hai thời điểm khác nhau có thể lệch hợp lệ. Dùng snapshot, watermark hoặc sequence để xác định tập dữ liệu được đối chiếu. Phần thay đổi sau watermark cần được kiểm tra riêng.

Nếu phát hiện dữ liệu sai, không nên restore toàn database ngay. Xác định tập bản ghi bị ảnh hưởng, giao dịch hợp lệ cần giữ và phương án correction/compensation. Phục hồi dữ liệu cần tính đến RPO, transaction log và các side effect đã được downstream xử lý.

### 12. Kiểm tra queue, worker và tác vụ nền

Rollback API nhưng bỏ quên worker là một nguyên nhân phổ biến khiến lỗi tiếp tục sau khi traffic web đã ổn định.

Kiểm tra:

- Worker/scheduler/cron job đang chạy đúng artifact và config.
- Queue consumer không tiếp tục xử lý bằng logic lỗi.
- Message đã được publish trong cửa sổ sự cố có schema tương thích với consumer stable.
- Queue lag và retry count trở về xu hướng bình thường.
- Dead-letter queue có message mới do release lỗi hay không.
- Message được xử lý lặp có idempotency key hoặc deduplication.
- Job đang chạy dở được drain, resume hoặc bù theo runbook.
- Các tác vụ định kỳ không chạy đồng thời hai lần sau khi khởi động lại.

Không xóa queue hoặc dead-letter message chỉ để làm dashboard sạch. Giữ bằng chứng, phân loại message và xác định chúng có thể được xử lý lại, sửa payload hay cần thao tác bù.

### 13. Cache, search index và dữ liệu dẫn xuất

Một release có thể cập nhật cache, search index, materialized view hoặc dữ liệu dẫn xuất. Khi rollback code, các trạng thái này không nhất thiết tự quay về.

Ví dụ:

- Cache chứa giá trị do thuật toán mới tính ra.
- Search index đã nhận document với mapping mới.
- Materialized view chưa được refresh theo logic stable.
- CDN hoặc edge cache giữ response từ phiên bản lỗi.
- Session/state trong Redis được ghi theo format mới.

Cần xác định cache nào có thể invalidate an toàn, cache nào cần rebuild và trạng thái nào là dữ liệu nguồn. Không xóa toàn bộ cache nếu điều đó có thể gây stampede hoặc làm dependency quá tải. Nếu format cache đã đổi, phiên bản stable có thể cần namespace/key version riêng hoặc bước chuyển đổi.

### 14. Kiểm tra side effect và giao dịch trong cửa sổ sự cố

Rollback code không thu hồi các hành động đã xảy ra. Cần xác định:

- Request nào đã được xử lý bởi artifact lỗi.
- Đơn hàng, payment, refund hoặc trạng thái nghiệp vụ nào đã được ghi.
- Email, SMS, webhook hoặc notification nào đã gửi.
- Message nào đã được consumer nhận và xử lý.
- Dữ liệu nào đã được đồng bộ sang hệ thống khác.
- Quyền, credential hoặc tài nguyên nào đã được thay đổi.

Với từng loại side effect, chọn cách xử lý:

- Giữ nguyên nếu kết quả hợp lệ.
- Đối soát và sửa bản ghi nếu sai.
- Tạo giao dịch bù theo quy trình nghiệp vụ.
- Phát message bù có idempotency key.
- Liên hệ owner của hệ thống downstream nếu tác động đã lan rộng.

Không giả định mọi side effect có thể đảo ngược. Email đã gửi không thể thu hồi; payment có thể cần refund; message đã xử lý có thể cần event bù. Ghi nhận owner và trạng thái xử lý cho từng nhóm ảnh hưởng.

### 15. Xác minh metric trong cửa sổ ổn định

Sau khi traffic quay về stable, cần theo dõi đủ thời gian để nhận biết lỗi còn tồn tại hoặc xuất hiện lại:

| Nhóm | Tín hiệu | Điều cần xác minh |
|---|---|---|
| Availability | Success rate, 5xx, timeout, reset | Trở về baseline hoặc SLO |
| Latency | p50, p95, p99 theo route | Tail latency ổn định khi nhận lại tải |
| Saturation | CPU, memory, queue, connection pool | Không quá tải do traffic dồn về stable |
| Dependency | Database error, broker lag, upstream latency | Không còn lỗi dây chuyền |
| Runtime | Restart, OOM, throttling, GC pause | Instance ổn định |
| Business | Order/payment/task success, data invariant | Kết quả nghiệp vụ đúng |
| Routing | Traffic share theo version/region | Không còn request mới vào backend lỗi |

So sánh với baseline trước release, đồng thời xem xét tải hiện tại có tương đương hay không. Một metric tổng thể có thể che giấu lỗi ở một region, route, tenant hoặc loại client.

Không dùng một cửa sổ ngắn để kết luận các lỗi hiếm đã hết. Với tác vụ theo giờ/ngày, cần chờ ít nhất chu kỳ có liên quan hoặc có kiểm tra chuyên biệt.

### 16. PASS, FAIL và HOLD/UNKNOWN sau rollback

Kết quả xác minh nên có ngữ nghĩa rõ:

| Trạng thái | Ý nghĩa | Hành động |
|---|---|---|
| PASS | Các điều kiện bắt buộc có bằng chứng và đạt | Có thể chuyển incident sang giai đoạn theo dõi/đóng theo policy |
| FAIL | Một hoặc nhiều điều kiện bắt buộc không đạt | Tiếp tục containment, điều tra hoặc chọn phương án phục hồi khác |
| HOLD/UNKNOWN | Thiếu telemetry, chưa đủ mẫu hoặc trạng thái chưa xác định | Giữ trạng thái, không tuyên bố phục hồi |
| WAIVED | Ngoại lệ được người có thẩm quyền chấp nhận | Ghi owner, lý do, phạm vi, rủi ro và thời hạn |

Thiếu dữ liệu không phải là PASS. Nếu metrics collector lỗi, route telemetry chưa cập nhật hoặc chưa xác định được worker nào còn chạy revision cũ, kết quả cần là HOLD/UNKNOWN.

Một lỗi dữ liệu hoặc authorization nghiêm trọng có thể khiến verification FAIL dù error rate thấp. Ngược lại, một cảnh báo tài nguyên ngắn cần được đánh giá theo ngữ cảnh. Quyết định phải dựa trên guardrail và mức ảnh hưởng, không chỉ dựa vào màu dashboard.

### 17. Xử lý trạng thái không rõ sau timeout

Nếu lệnh rollback timeout hoặc mất kết nối, không thể kết luận thao tác thất bại. Control plane có thể đã áp dụng một phần hoặc toàn bộ yêu cầu.

Trình tự an toàn:

1. Lưu run ID, operation ID và thời điểm gửi yêu cầu.
2. Đọc operation status từ hệ thống đích nếu có.
3. Quan sát desired state và actual state hiện tại.
4. Xác định tài nguyên nào đã thay đổi và tài nguyên nào chưa.
5. Kiểm tra có controller hoặc job khác đang tiếp tục thao tác không.
6. Chỉ retry khi đã xác định thao tác có thể chạy lại an toàn.
7. Nếu trạng thái không rõ, giữ HOLD và nhờ owner phù hợp điều tra.

Không gửi liên tiếp nhiều lệnh rollback chỉ vì terminal không nhận được phản hồi. Với thao tác bất đồng bộ, cần theo dõi operation ID hoặc trạng thái resource đến khi có kết quả cuối.

### 18. Xác minh theo chiến lược rollout

**Rolling deployment**

- Dừng rollout lỗi và xác định replica đã thay đổi.
- Xác nhận toàn bộ replica cuối cùng chạy revision stable.
- Kiểm tra endpoint set, readiness và capacity.
- Xử lý request dài và kết nối đang drain.
- Kiểm tra worker và consumer nếu chúng có deployment riêng.

**Blue-green**

- Xác nhận backend stable vẫn tồn tại và đủ capacity.
- Kiểm tra route/load balancer đã trỏ về blue/stable.
- Xác minh green không còn nhận request mới.
- Đánh giá dữ liệu/session/cache do green tạo.
- Giữ green trong thời gian cần thiết để điều tra hoặc thu hồi theo policy.

**Canary/progressive delivery**

- Pause hoặc abort promotion.
- Xác minh traffic weight thực tế đã về stable.
- Kiểm tra targeting theo header, cookie, user, tenant và region.
- Đảm bảo request đang xử lý và kết nối dài được drain.
- Theo dõi metric stable khi nhận lại toàn bộ traffic.

Traffic rollback không tự đảo ngược dữ liệu của backend mới. Mỗi chiến lược đều cần data verification riêng.

### 19. GitOps: xác minh rollback không bị reconcile ngược

Trong GitOps, controller liên tục so sánh actual state với desired state. Sau rollback:

1. Xác định revision Git hoặc nguồn cấu hình đã được chọn.
2. Xác minh manifest trỏ đúng artifact/config stable.
3. Kiểm tra sync/reconcile status và lỗi apply.
4. Xác minh actual resource đã hội tụ.
5. Kiểm tra không còn manual patch hoặc controller khác ghi đè thuộc tính.
6. Theo dõi ít nhất một chu kỳ reconcile để phát hiện drift quay lại.

Nếu thao tác containment khẩn cấp được thực hiện trực tiếp trên cluster, cần cập nhật desired state có thẩm quyền sau khi đã chọn trạng thái cuối. Nếu Git vẫn chứa phiên bản lỗi, controller có thể triển khai lại nó.

### 20. Quy trình post-rollback verification end-to-end

Một quy trình có thể thực hiện theo thứ tự:

1. **Freeze rollout:** dừng tăng traffic và ngăn release mới ghi đè trong lúc phục hồi.
2. **Identify scope:** ghi nhận service, release, artifact, config, region, worker và dữ liệu liên quan.
3. **Verify desired state:** xác nhận nguồn cấu hình yêu cầu đúng revision stable.
4. **Verify workload:** đối chiếu digest, replica, readiness, restart và instance còn sót.
5. **Verify routing:** kiểm tra endpoint, traffic share, connection drain và cohort.
6. **Verify dependencies:** xác minh database, network, identity, secret, TLS và external service.
7. **Run smoke tests:** kiểm tra luồng cơ bản và synthetic transaction có kiểm soát.
8. **Verify data/side effects:** đối chiếu schema, dữ liệu, queue, cache và giao dịch đã phát sinh.
9. **Observe guardrails:** theo dõi metric kỹ thuật và nghiệp vụ trong stability window.
10. **Record result:** lưu bằng chứng, trạng thái còn mở, owner và quyết định đóng incident.

Luồng khái niệm:

~~~mermaid
flowchart TD
    A["Rollback command completed"] --> B["Check desired state"]
    B --> C["Verify artifact and all instances"]
    C --> D["Verify routing and connections"]
    D --> E["Check dependencies and configuration"]
    E --> F["Run smoke / synthetic checks"]
    F --> G["Verify schema, data, queues and side effects"]
    G --> H["Observe SLO and business metrics"]
    H --> I{"All required evidence passes?"}
    I -->|No / unknown| J["Hold, contain and investigate"]
    J --> B
    I -->|Yes| K["Record recovery evidence"]
    K --> L["Close or continue incident follow-up"]
~~~

Các bước có thể chạy song song nếu độc lập, nhưng không nên bỏ qua điều kiện phụ thuộc. Ví dụ, synthetic transaction ghi dữ liệu chỉ nên chạy sau khi schema và route đã được xác minh.

### 21. Ví dụ: rollback orders-api sau lỗi tính phí

Giả sử `orders-api 9.1.0` được canary trên 10% traffic. Metric cho thấy phí vận chuyển bị tính cao hơn dự kiến ở một nhóm tenant. Nhóm quyết định rollback về `9.0.4`.

**Xác minh artifact:** đối chiếu digest của các Pod với digest stable `9.0.4`. Kiểm tra worker xử lý order event cũng đã về revision tương thích.

**Xác minh routing:** kiểm tra gateway, service mesh và targeting rule không còn gửi request mới đến canary. Đối chiếu traffic metric theo release và tenant.

**Xác minh health:** readiness đạt trên mọi replica, database connection pool ổn định và error rate giảm về baseline.

**Xác minh nghiệp vụ:** tạo một đơn thử trong tenant test, xác nhận phí vận chuyển và tổng tiền đúng theo quy tắc. Kiểm tra event được phát một lần và consumer cập nhật trạng thái đúng.

**Đối soát dữ liệu:** xác định các đơn được tạo trong khoảng thời gian canary, so sánh phí đã tính với quy tắc chuẩn và lập danh sách giao dịch cần điều chỉnh. Rollback không tự sửa các đơn này.

**Quan sát:** theo dõi order success, phí trung bình theo loại tuyến, p95 latency và lỗi database trong stability window. Chỉ tuyên bố phục hồi khi bằng chứng kỹ thuật và nghiệp vụ đạt.

### 22. Ví dụ: rollback API nhưng worker vẫn chạy phiên bản lỗi

Một release gồm `billing-api 5.0` và `billing-worker 5.0`. API được rollback về 4.9 nhưng worker chưa được cập nhật vì pipeline triển khai worker là một workflow riêng.

Người dùng không còn thấy lỗi trên API, nhưng queue tiếp tục được xử lý bởi worker 5.0 và tạo ledger entry sai. Health endpoint của API vẫn trả 200, khiến dashboard tổng thể trông bình thường.

Post-rollback verification cần:

- Kiểm tra revision của cả API và worker.
- Xác định message đã được worker 5.0 xử lý trong cửa sổ sự cố.
- Pause consumer nếu cần để ngăn thêm side effect.
- Kiểm tra dead-letter queue và retry.
- Đối soát ledger entry và tạo correction theo quy trình tài chính.
- Triển khai worker stable hoặc bản sửa tương thích.
- Xác minh queue lag, processing result và business invariant.

Ví dụ cho thấy xác minh phải bao phủ toàn bộ release unit và side effect downstream, không chỉ service nhận HTTP traffic.

### 23. Bằng chứng cần lưu sau rollback

Recovery record nên chứa:

- Incident ID, release ID và người điều phối.
- Artifact digest trước/sau và config version.
- Thời điểm rollback bắt đầu, command/operation ID và trạng thái.
- Desired state và actual state sau khi hội tụ.
- Replica, region, worker và routing đã xác minh.
- Smoke/synthetic test result và correlation ID.
- Metric baseline, observation window và kết quả guardrail.
- Migration/schema version và kết quả data reconciliation.
- Side effect, giao dịch bị ảnh hưởng và trạng thái compensation.
- Các khoảng trống còn lại, owner và hạn xử lý.
- Quyết định PASS, FAIL, HOLD hoặc WAIVED và người xác nhận.

Không lưu secret, token hoặc payload nhạy cảm trong recovery record. Dùng reference đến log/report được bảo vệ và bảo đảm dữ liệu có thể truy vết theo quyền phù hợp.

### 24. Những sai lầm thường gặp

**Chỉ nhìn exit code của lệnh rollback.** Lệnh có thể đã được chấp nhận nhưng workload hoặc traffic chưa hội tụ. Kiểm tra từng lớp trạng thái.

**Chỉ kiểm tra một replica.** Các instance khác có thể vẫn chạy digest lỗi hoặc chưa Ready. Đối chiếu toàn bộ replica, region và worker.

**Chỉ kiểm tra health endpoint.** Endpoint có thể xanh trong khi nghiệp vụ hoặc dữ liệu sai. Bổ sung smoke test và business invariant.

**Giả định traffic weight bằng 0 nghĩa là không còn request.** Connection dài, session và request đang chạy có thể tiếp tục. Kiểm tra routing, drain và telemetry theo version.

**Rollback API nhưng quên worker/cron/consumer.** Tác vụ nền có thể tiếp tục tạo side effect. Xác minh toàn bộ release unit.

**Tự động đảo migration cùng lúc với application rollback.** Có thể làm mất dữ liệu hoặc khiến stable không tương thích. Đánh giá schema/data riêng.

**Restore database để xóa dấu vết release lỗi.** Restore có thể làm mất giao dịch hợp lệ phát sinh sau backup. Ưu tiên đối soát và correction có phạm vi.

**Coi metric thiếu dữ liệu là metric tốt.** Collector hoặc label có thể bị lỗi. Dùng HOLD/UNKNOWN cho đến khi có bằng chứng.

**Retry rollback nhiều lần sau timeout.** Lệnh có thể đã chạy bất đồng bộ. Đọc operation status và actual state trước khi retry.

**Đóng incident ngay khi traffic đã về stable.** Dữ liệu, queue, cache và side effect có thể vẫn cần xử lý. Dùng recovery checklist và owner follow-up.

### 25. Danh sách kiểm tra sau rollback

Trước khi tuyên bố hệ thống đã phục hồi, nhóm nên xác nhận:

- [ ] Release scope và mọi thành phần liên quan đã được xác định.
- [ ] Desired state trỏ đến artifact/config stable đã xác minh.
- [ ] Tất cả replica, region, worker và consumer chạy revision tương thích.
- [ ] Không còn instance lỗi nhận request mới.
- [ ] Replica đạt readiness và capacity đủ cho tải hiện tại.
- [ ] Routing, traffic weight, endpoint và connection drain đúng.
- [ ] GitOps/controller đã hội tụ và không reconcile ngược về revision lỗi.
- [ ] Secret, identity, certificate, network và dependency hoạt động.
- [ ] Smoke test xác minh response và hành vi cơ bản.
- [ ] Synthetic transaction có kiểm soát xác minh luồng nghiệp vụ.
- [ ] Schema/migration state tương thích với artifact stable.
- [ ] Dữ liệu, queue, cache, search index và side effect đã được đánh giá.
- [ ] Giao dịch trong cửa sổ sự cố đã được đối soát hoặc có owner xử lý.
- [ ] Error rate, latency, saturation và business metric đạt guardrail.
- [ ] Telemetry có dữ liệu đầy đủ; thiếu bằng chứng được giữ ở HOLD/UNKNOWN.
- [ ] Stability window phù hợp đã hoàn tất.
- [ ] Recovery evidence, quyết định và follow-up owner được ghi nhận.

### Kết luận

Xác minh sau rollback phải chứng minh trạng thái thực tế đã phục hồi, không chỉ xác nhận công cụ trả về thành công. Hãy kiểm tra artifact và mọi instance, desired/actual state, routing, health, cấu hình, secret, dependency, schema, dữ liệu, queue, cache và side effect. Sau đó chạy smoke/synthetic test an toàn và quan sát metric kỹ thuật lẫn nghiệp vụ trong một stability window phù hợp. Khi thiếu telemetry hoặc chưa xác định được thành phần còn chạy phiên bản lỗi, giữ trạng thái HOLD/UNKNOWN. Chỉ tuyên bố phục hồi khi có bằng chứng theo toàn bộ phạm vi release và các giao dịch phát sinh đã được xử lý hoặc giao owner theo dõi rõ ràng.
