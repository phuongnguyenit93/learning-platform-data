# Vẽ luồng từ mã nguồn đến yêu cầu người dùng được phục vụ

Một ứng dụng chỉ thực sự được triển khai thành công khi thay đổi từ mã nguồn đi qua quy trình build, kiểm tra, đóng gói, phân phối, cấu hình và rollout, rồi phục vụ được yêu cầu thực tế của người dùng. Một pipeline xanh hoặc một Pod ở trạng thái Running chưa chứng minh toàn bộ chuỗi đó hoạt động đúng. Artifact có thể không phải artifact đã kiểm thử, cấu hình có thể trỏ nhầm dependency, routing có thể không tới workload mới hoặc request có thể trả kết quả sai dù HTTP status là 200.

Bài thực hành tổng hợp này yêu cầu bạn vẽ và giải thích hai luồng liên kết với nhau: **luồng phân phối phần mềm từ source đến runtime** và **luồng xử lý request từ người dùng qua hệ thống đến phản hồi**. Bạn sẽ nối các bước kỹ thuật bằng định danh, điều kiện kiểm tra và bằng chứng để trả lời được: mã nào tạo ra artifact đang chạy, artifact đó được triển khai ở đâu, thay đổi được xác minh thế nào và một request cụ thể đã đi qua những thành phần nào trước khi được phục vụ.

## 1. Mục tiêu thực hành

Sau bài thực hành, người học có thể:

- Vẽ được chuỗi từ source repository, CI/CD, artifact registry và deployment target tới workload đang chạy.
- Phân biệt source revision, build execution, artifact digest, release ID, deployment ID và request trace ID.
- Giải thích các gate về test, security, provenance, approval, configuration và readiness.
- Mô tả đường đi của request qua DNS, TLS, gateway/load balancer, service, application và dependency.
- Liên kết phiên bản runtime với metric, log, trace và deployment marker.
- Xác định điểm kiểm soát dữ liệu, traffic và khả năng rollback trong rollout.
- Phân tích một lỗi đầu-cuối bằng cách lần theo bằng chứng thay vì suy đoán từ một triệu chứng.
- Đề xuất cách xác minh người dùng thực sự nhận được kết quả nghiệp vụ đúng.

## 2. Bối cảnh bài toán

Bạn phụ trách phát hành dịch vụ đặt hàng trực tuyến có tên orders-api. Người dùng gửi yêu cầu tạo đơn hàng qua web hoặc ứng dụng di động. Hệ thống cần xác thực người dùng, đọc thông tin sản phẩm, kiểm tra tồn kho, ghi đơn hàng vào database, phát sự kiện để worker xử lý giao hàng và trả kết quả cho client.

Hệ thống mẫu gồm:

| Thành phần | Trách nhiệm |
|---|---|
| Source repository | Lưu mã nguồn, test, build definition và cấu hình triển khai được quản lý phiên bản |
| CI runner | Checkout source, chạy kiểm tra và build artifact |
| Artifact registry | Lưu container image theo version và digest |
| Provenance/signing service | Ghi nguồn gốc build và ký artifact hoặc attestation |
| Configuration/secret manager | Cung cấp cấu hình và secret reference cho từng môi trường |
| Deployment controller | Áp dụng workload, theo dõi rollout và điều phối traffic |
| DNS/CDN/WAF/gateway | Nhận request từ client, bảo vệ và định tuyến tới backend |
| orders-api | Xác thực request, điều phối nghiệp vụ và trả response |
| PostgreSQL | Lưu đơn hàng và trạng thái giao dịch |
| Catalog/inventory service | Cung cấp thông tin sản phẩm và tồn kho |
| Message broker | Nhận sự kiện OrderCreated |
| order-worker | Xử lý sự kiện và tạo tác vụ giao hàng |
| Observability platform | Thu thập metric, log, trace, alert và change marker |

Để bài thực hành có thể kiểm chứng, giả định nhóm phát triển chuẩn bị release 2.5.0 từ một commit cụ thể. Pipeline build một OCI image, kiểm thử image đó, ký digest và promote cùng một digest qua staging rồi production. Production dùng rolling hoặc canary rollout. Trong thời gian chuyển đổi, phiên bản cũ và mới có thể cùng tồn tại nên schema và message contract phải tương thích.

## 3. Hai luồng cần vẽ và liên kết

Không gộp toàn bộ hoạt động vào một sơ đồ duy nhất khó đọc. Hãy vẽ hai sơ đồ có chung các định danh:

1. **Software delivery flow:** mô tả cách thay đổi từ source trở thành artifact được triển khai và xác minh.
2. **User request flow:** mô tả cách request đi từ client tới workload, qua dependency và trở về người dùng.

Hai luồng gặp nhau ở runtime deployment. Artifact digest và release/deployment ID nối luồng delivery với phiên bản đang phục vụ request. Trace ID nối một request cụ thể với log và span của các thành phần xử lý request đó.

Luồng delivery chính: **Source repository → Pull request/review → CI tests and policy checks → Build artifact → Digest and provenance → Sign and publish → Verify artifact → Deploy staging → Integration/smoke tests → Release approval → Deploy production → Runtime workload → User request served.**

Trong sơ đồ, bổ sung các nhánh khi gate fail, khi rollout pause và khi rollback hoặc roll-forward. Ghi rõ điểm nào tạo artifact, điểm nào xác minh digest và điểm nào chứng minh workload thực sự nhận traffic.

## 4. Sơ đồ luồng phân phối phần mềm

Luồng delivery nên mô tả cả đầu vào, đầu ra và điều kiện chuyển bước. Một pipeline tham khảo:

1. Developer tạo thay đổi và mở pull request.
2. Reviewer kiểm tra nội dung, test và rủi ro.
3. CI checkout commit đã xác định.
4. Pipeline chạy lint, unit test, static analysis, dependency scan và policy check.
5. Builder tạo container image.
6. Registry lưu image và trả về digest.
7. Pipeline tạo provenance, SBOM và các attestation cần thiết.
8. Signer ký digest hoặc attestation theo identity được cho phép.
9. Verifier kiểm tra signature, signer, provenance và policy.
10. Pipeline triển khai đúng digest lên staging.
11. Integration test, migration test, smoke test và security verification chạy trên môi trường staging.
12. Người hoặc policy có thẩm quyền phê duyệt release production.
13. Deployment controller áp dụng artifact, config và rollout strategy lên production.
14. Readiness, traffic shift và post-deployment verification được kiểm tra.
15. Release record lưu kết quả và liên kết tới metric, log, trace cùng change marker.

Mỗi bước cần xác định:

- Đầu vào chính xác là gì?
- Bước đó tạo ra output hoặc bằng chứng nào?
- Điều kiện nào cho phép đi tiếp?
- Khi thất bại, trạng thái được ghi như thế nào?
- Có thể retry không, và thao tác có idempotent không?
- Ai hoặc hệ thống nào chịu trách nhiệm?

Ví dụ, bước build nhận source revision và build definition, tạo image digest và build metadata. Bước deploy nhận digest cùng config revision; nó không nên tự build lại từ branch hoặc resolve một tag có thể thay đổi.

## 5. Định danh nối các bước trong delivery flow

Không dùng một ID cho tất cả hoạt động. Mỗi định danh có phạm vi riêng và cần được liên kết trong release record.

| Định danh | Trả lời câu hỏi | Ví dụ minh họa |
|---|---|---|
| Source revision | Mã nguồn nào được chọn? | a1b2c3d |
| Build execution ID | Lần build nào tạo artifact? | build-8421 |
| Artifact digest | Nội dung chính xác nào được tạo? | sha256:... |
| Provenance reference | Artifact được build từ nguồn và builder nào? | attestation://build-8421 |
| Release ID | Thay đổi phát hành logic nào? | rel-orders-2.5.0 |
| Deployment ID | Lần áp dụng vào môi trường/target nào? | prod-orders-042 |
| Config revision | Cấu hình nào được áp dụng? | orders-prod-r18 |
| Request trace ID | Request cụ thể đi qua những span nào? | trace-7f31... |
| Change event ID | Mốc thay đổi cụ thể nào được ghi nhận? | evt-9f12 |

Release record cần nối source revision, build execution, artifact digest, provenance, test evidence, approval và deployment. Khi request tới runtime, telemetry cần nhận diện service version hoặc release group để trace và metric có thể được phân tích theo phiên bản.

## 6. Kiểm tra source và thay đổi trước khi build

Trước khi tạo artifact, cần xác định source revision và các điều kiện chất lượng.

Các kiểm tra có thể gồm:

- Code review và approval theo quy tắc repository.
- Unit test và test cho logic nghiệp vụ.
- Lint, format và static analysis.
- Secret scanning và kiểm tra credential vô tình được commit.
- Dependency/license policy.
- Kiểm tra build definition và script có thay đổi bất thường.
- Xác minh branch/tag/revision được phép phát hành.

Không nên chỉ ghi tên branch vì branch có thể tiến tới commit khác. Ghi commit SHA hoặc source revision bất biến để xác định nội dung đã được review và build.

Nếu pipeline chạy lại sau khi source thay đổi, đó là một build execution khác. Kết quả test hoặc approval gắn với artifact cũ không tự động áp dụng cho artifact mới.

## 7. Build, artifact digest và provenance

Artifact cần được nhận diện bằng digest để staging và production sử dụng đúng cùng một nội dung. Version/tag có ích cho con người nhưng không thay thế digest.

Pipeline cần ghi:

- Artifact name và version.
- Digest đầy đủ do registry hoặc tool build trả về.
- Source revision và build execution ID.
- Builder identity và phiên bản toolchain quan trọng.
- Base image và dependency được pin theo version/digest.
- Provenance và SBOM reference nếu policy yêu cầu.
- Kết quả test/scan gắn với digest.

Trước deploy, verifier kiểm tra signature và signer identity, provenance subject có digest khớp hay không, source/builder có được phép không và các attestation bắt buộc có đạt policy không.

Một chữ ký hợp lệ không chứng minh phần mềm không có lỗ hổng. Provenance mô tả cách artifact được tạo nhưng phải được xác minh nguồn phát hành. Hash phát hiện thay đổi so với digest tham chiếu nhưng digest tham chiếu cũng cần đến từ nguồn tin cậy.

## 8. Cấu hình và secrets theo môi trường

Cùng một artifact có thể chạy ở nhiều môi trường với cấu hình khác nhau. Cấu hình phải được quản lý và xác minh như một phần của release.

Ví dụ:

| Thuộc tính | Staging | Production |
|---|---|---|
| Database endpoint | orders-staging-db | orders-prod-db |
| Catalog endpoint | catalog-staging | catalog-prod |
| Broker | orders-staging-topic | orders-prod-topic |
| Feature flag | test cohort | rollout cohort theo policy |
| Resource profile | capacity kiểm thử | capacity theo tải production |
| Secret reference | secret/staging/orders | secret/prod/orders |

Pipeline cần ghi config revision và secret reference/version, không ghi secret value vào log hoặc evidence. Trước khi deploy, kiểm tra schema cấu hình, required field, endpoint, port, identity, quyền truy cập và certificate.

Một config revision sai có thể làm ứng dụng kết nối nhầm database dù artifact đúng. Do đó, khi điều tra, cần kiểm tra cả artifact digest lẫn config revision của từng target.

## 9. Deployment target và rollout

Deployment target có thể là cluster, namespace, VM group, serverless service hoặc edge site. Release record phải nêu target cụ thể, không chỉ tên service.

Trước rollout, xác minh:

- Target đúng environment, region, cluster và namespace.
- Capacity và quota đủ cho rollout strategy.
- Workload identity có thể đọc config/secret reference.
- Network, DNS, storage và dependency sẵn sàng.
- Migration đã được đánh giá về tương thích và khả năng phục hồi.
- Artifact digest và signature đạt policy.
- Readiness/liveness/startup probe phản ánh đúng trạng thái ứng dụng.
- Có dashboard, alert và owner theo dõi.

Với rolling update, phiên bản cũ và mới cùng tồn tại trong một khoảng thời gian. Với canary, một phần traffic được chuyển trước để so sánh. Với blue-green, môi trường mới được kiểm tra trước khi cutover. Mỗi chiến lược cần điều kiện dừng, traffic policy và phương án phục hồi riêng.

## 10. Luồng rollout và các release gate

Một rollout không nên chuyển phase chỉ vì thao tác apply hoàn tất. Cần xác minh trạng thái thực tế ở từng bước.

Các gate tham khảo:

1. Artifact digest và config revision đúng release.
2. Signature, provenance và policy verification đạt.
3. Workload mới khởi động và readiness đạt.
4. Dependency kết nối được và không có lỗi khởi tạo.
5. Traffic được chuyển theo tỷ lệ dự kiến.
6. Error rate, latency, saturation và business outcome nằm trong ngưỡng.
7. Data invariant, migration và message contract không có sai lệch nghiêm trọng.
8. Cửa sổ quan sát có đủ số mẫu.
9. Người/automation ghi quyết định continue, pause hoặc recover.

Nếu telemetry không đủ để đánh giá, pause rollout và khôi phục khả năng quan sát. Nếu data integrity hoặc security gate vi phạm điều kiện dừng bắt buộc, cần containment theo runbook.

## 11. Luồng request từ người dùng tới ứng dụng

Sau khi workload đã chạy, request đi qua nhiều lớp trước khi tới code xử lý nghiệp vụ. Một đường HTTP điển hình là: **Browser/mobile client → DNS resolution → TLS and edge/CDN/WAF → Load balancer/API gateway → Ingress/service routing → orders-api instance → Authentication/authorization → Application validation → Catalog/inventory and PostgreSQL → Outbox/event publisher → Message broker → order-worker.** Response đi từ orders-api qua gateway và mạng trở lại client.

Đây là ví dụ logic. Hệ thống thực tế có thể thêm service mesh, API aggregation, cache, rate limiter, fraud check hoặc payment provider. Khi vẽ sơ đồ của hệ thống đang dùng, hãy thể hiện các thành phần thực sự nằm trên critical path và phân biệt xử lý đồng bộ với xử lý bất đồng bộ.

## 12. Giải thích từng chặng của request

| Chặng | Câu hỏi cần trả lời | Bằng chứng có thể dùng |
|---|---|---|
| Client | Request nào được gửi, method/path và thời điểm nào? | Client log, request ID, synthetic test |
| DNS | Hostname phân giải ra endpoint nào? | DNS answer, resolver log, TTL |
| TLS/edge | Certificate, WAF và edge policy có chấp nhận request không? | TLS handshake, edge log, WAF decision |
| Load balancer/gateway | Request được route tới backend nào? | Route revision, target health, gateway log |
| Ingress/service | Backend endpoint/Pod nào nhận request? | Endpoint list, service mesh access log |
| Application | Phiên bản nào xử lý, validation và auth có đạt không? | Application log, service version, trace |
| Dependency | Database/API/broker có phản hồi đúng không? | Dependency span, query metric, broker event |
| Response | Client nhận status và payload nào, latency bao lâu? | Access log, trace root span, client result |
| Async processing | Event/worker có hoàn tất tác vụ sau response không? | Message ID, consumer log, business state |

Không phải mọi bước đều diễn ra trong một request đồng bộ. Ví dụ, API có thể trả 202 Accepted sau khi ghi event vào outbox; worker hoàn tất tác vụ sau đó. Bài thực hành phải nêu rõ khi nào người dùng được xác nhận tiếp nhận request và khi nào nghiệp vụ thực sự hoàn tất.

## 13. Theo dõi một request xuyên suốt bằng trace

Trace ID liên kết các span của một request qua nhiều service. Một trace thường có root span tại gateway hoặc service đầu tiên, sau đó là các span con cho auth, catalog, database hoặc API khác.

Ví dụ trace logic:

1. Gateway nhận request và tạo/tiếp nhận trace context.
2. orders-api tạo server span.
3. Application tạo span cho validation và authorization.
4. Catalog client tạo client span gọi catalog service.
5. Database instrumentation ghi span truy vấn PostgreSQL.
6. Outbox publisher ghi event hoặc message reference.
7. Response span kết thúc khi API trả response.
8. Worker có thể tạo trace mới liên kết với message context nếu xử lý bất đồng bộ.

Khi request timeout, trace giúp xác định thời gian nằm ở gateway, application hay dependency. Nếu trace không tới application, cần xem DNS, TLS, WAF, load balancer và routing. Nếu span database kéo dài, kiểm tra query, lock, pool và database health.

Trace ID không thay thế deployment ID. Trace cho biết một request cụ thể; deployment ID và artifact digest cho biết phiên bản nào đang được triển khai. Liên kết hai nhóm metadata giúp xác định request lỗi được xử lý bởi phiên bản nào.

## 14. Runtime identity và telemetry theo phiên bản

Workload nên phát metadata nhận diện service và phiên bản:

- Service name và service namespace.
- Service version/release version.
- Environment, region, cluster và namespace.
- Artifact digest trong log/resource metadata nếu phù hợp.
- Config revision.
- Deployment ID hoặc rollout phase trong event/log.

Metric cần dùng label có cardinality kiểm soát như service, environment, region và version. Không nên gắn request ID, user ID hoặc deployment ID duy nhất vào mọi metric series. Các ID chi tiết phù hợp hơn với log, trace và change event.

Khi rolling update, dashboard cần phân biệt phiên bản cũ và mới. Nếu chỉ xem metric tổng, lỗi của nhóm canary nhỏ có thể bị che khuất bởi traffic lớn từ phiên bản cũ.

## 15. Data flow và tính nhất quán nghiệp vụ

Với luồng đặt hàng, HTTP response chỉ là một phần kết quả. Hệ thống còn cần đảm bảo dữ liệu được ghi đúng và event được xử lý an toàn.

Một thiết kế tham khảo:

1. API xác thực request và kiểm tra idempotency key.
2. API đọc thông tin sản phẩm/tồn kho theo contract.
3. Database transaction ghi order và outbox event trong cùng transaction.
4. Publisher chuyển event đã commit tới broker.
5. Worker nhận event và xử lý với deduplication/idempotency.
6. Worker cập nhật trạng thái giao hàng hoặc tạo tác vụ tiếp theo.
7. Reconciliation kiểm tra đơn hàng có trạng thái phù hợp với event đã phát.

Nếu database commit thành công nhưng publish event thất bại, outbox giúp event được gửi lại sau. Nếu worker nhận message hai lần, idempotency ngăn tạo tác động nghiệp vụ trùng. Các kiểm tra này cần xuất hiện trong integration test và post-deployment verification.

## 16. Tương thích dữ liệu trong lúc rollout

Trong rolling/canary deployment, phiên bản cũ và mới có thể cùng đọc/ghi. Migration phải giữ tương thích trong khoảng chuyển tiếp.

Một trình tự expand-and-contract:

1. Expand schema bằng cách thêm cấu trúc mới mà code cũ có thể bỏ qua.
2. Deploy code tương thích với cả dạng dữ liệu cũ và mới.
3. Backfill theo batch, có checkpoint và kiểm soát cập nhật đồng thời.
4. Chuyển dần đường đọc/ghi sang cấu trúc mới.
5. Đối soát dữ liệu và consumer.
6. Chờ hết rollback/compatibility window.
7. Contract cấu trúc cũ trong một release riêng.

Trước rollback, xác minh phiên bản cũ còn hiểu schema, dữ liệu, message, cache và session hiện tại. Nếu dữ liệu mới không tương thích, roll-forward hoặc compensation có thể an toàn hơn rollback code.

## 17. Observability và deployment marker

Để liên kết thay đổi với hành vi runtime, pipeline/controller cần phát change event theo các mốc thực tế:

- Deployment requested/started.
- Artifact applied.
- Workload ready.
- Traffic shifted theo phase/weight.
- Verification completed/failed.
- Rollout paused/resumed.
- Rollback started/completed.
- Configuration hoặc feature flag changed.

Marker cần có event time, recorded time, service, environment, region, release ID, deployment ID, artifact digest, config revision, phase, status và actor. Marker phải phản ánh trạng thái thực tế từ hệ thống đích, không chỉ trạng thái lệnh pipeline.

Dashboard nên hiển thị marker cùng error rate, latency, throughput, saturation, queue lag và business metric. Khi lỗi xuất hiện, người trực có thể mở marker để biết digest/config nào vừa thay đổi rồi truy vấn log/trace theo service version.

## 18. Xác minh sau triển khai

Post-deployment verification cần kiểm tra từ hạ tầng tới nghiệp vụ:

- Workload đang chạy đúng artifact digest và config revision.
- Readiness, restart count và replica count đạt.
- DNS, TLS, gateway và routing đưa request tới target đúng.
- Synthetic request đi qua đường truy cập giống client.
- Error rate, latency, throughput và saturation trong ngưỡng.
- Database, broker, cache và API dependency hoạt động.
- Luồng nghiệp vụ mẫu tạo kết quả đúng.
- Event/worker hoàn tất và không tạo side effect trùng.
- Data invariant và reconciliation đạt.
- Alert và telemetry không có khoảng trống quan trọng.

Một smoke test chỉ gọi endpoint health không đủ chứng minh người dùng có thể hoàn tất nghiệp vụ. Cần ít nhất một kiểm tra đầu-cuối có dữ liệu thử nghiệm an toàn và cách dọn dẹp/đối soát rõ ràng.

## 19. Phương án khi một gate thất bại

| Điểm thất bại | Hành động đầu tiên | Bằng chứng cần giữ |
|---|---|---|
| Source/test gate | Dừng build/release, sửa nguyên nhân | Commit, test report, CI log |
| Build/artifact verification | Chặn artifact, kiểm tra digest/signer/provenance | Build ID, digest, signature, attestation |
| Config/preflight | Dừng trước khi áp dụng, sửa config revision | Config diff đã redaction, validation result |
| Migration | Dừng writer/rollout theo runbook, xác định trạng thái migration | Migration history, checkpoint, data snapshot |
| Readiness/startup | Giữ traffic ở phiên bản cũ, kiểm tra process/config/dependency | Pod events, startup log, probe result |
| Traffic/routing | Pause traffic shift, xác minh route và target health | Gateway log, route revision, traffic marker |
| Business verification | Dừng mở rộng, khoanh vùng dữ liệu/luồng nghiệp vụ | Trace, audit, business invariant |
| Data integrity/security | Containment và gọi owner/incident process | Audit, operation ID, security/data evidence |

Không retry mù quáng khi kết quả thao tác không xác định. Truy vấn trạng thái hệ thống đích bằng operation/deployment ID trước khi lặp. Không dùng rollback code như cách thay thế cho data recovery.

## 20. Capstone scenario: phát hành orders-api 2.5.0

### Tình huống

Phiên bản 2.5.0 bổ sung trường delivery_note và phát event OrderCreated version 2. Các site production đang chạy 2.4.x. Release cần được triển khai theo canary 10%, 25%, 50% rồi 100%. Worker cũ vẫn có thể nhận event trong thời gian rollout.

### Nhiệm vụ

1. Xác định source revision và các kiểm tra pull request cần đạt.
2. Mô tả build process và artifact identity.
3. Xác định provenance, signature và SBOM evidence.
4. Chọn test suite cho API, database migration, broker và worker.
5. Mô tả cấu hình staging/production và secret reference.
6. Thiết kế migration tương thích với phiên bản 2.4.x.
7. Xác định thứ tự triển khai producer, consumer và API.
8. Định nghĩa canary gates cho error rate, p95 latency, business success và data mismatch.
9. Mô tả request flow tạo đơn hàng từ client tới response.
10. Liên kết request trace với release/deployment ID và artifact digest.
11. Xác định hành động khi readiness fail, consumer lag tăng hoặc dữ liệu sai.
12. Định nghĩa điều kiện rollback code, roll-forward hoặc compensation.
13. Viết checklist post-deployment verification.
14. Lưu decision record và evidence bundle cho release.

### Giả định để thực hành

- Artifact được pin theo digest và không build lại khi promote.
- Database migration dùng expand-and-contract.
- Consumer version 2 có thể đọc event version 1; consumer version 1 bỏ qua field optional nếu contract cho phép.
- Canary traffic được định tuyến theo tỷ lệ và có metric phân biệt version.
- Request tạo đơn dùng idempotency key.
- Worker xử lý message có deduplication.
- Mọi thao tác production có execution/deployment record.

Nếu giả định nào không phù hợp với hệ thống thực tế, ghi rõ điều chỉnh và tác động tới compatibility window hoặc recovery plan.

## 21. Bài tập 1: vẽ software delivery flow

Tạo sơ đồ từ source repository tới workload production. Sơ đồ cần có tối thiểu:

- Pull request/review.
- CI test và policy checks.
- Build runner.
- Artifact registry và digest.
- Provenance/signature verification.
- Staging deployment và integration tests.
- Approval/release gate.
- Production target và rollout phases.
- Runtime verification và observability.
- Nhánh failure, pause và recovery.

Với mỗi node, ghi input, output, owner và gate. Dùng artifact digest xuyên suốt các môi trường để chứng minh staging và production dùng cùng nội dung.

## 22. Bài tập 2: vẽ user request flow

Vẽ một request POST /orders từ client tới response. Sơ đồ cần thể hiện:

- DNS, TLS và edge security.
- Load balancer/API gateway.
- Ingress/service routing.
- Application instance và service version.
- Authentication/authorization.
- Catalog/inventory dependency.
- Database transaction và outbox.
- Broker và worker xử lý bất đồng bộ.
- Response trở lại client.
- Metric, log và trace được phát tại các chặng phù hợp.

Đánh dấu thành phần nằm trên critical path đồng bộ và thành phần xử lý sau response. Ghi điểm có thể timeout, retry hoặc tạo side effect.

## 23. Bài tập 3: liên kết hai sơ đồ bằng evidence

Chọn một release ID và tạo một bảng traceability:

| Bằng chứng | Định danh cần có | Câu hỏi được trả lời |
|---|---|---|
| Source record | Source revision | Mã nguồn nào được phát hành? |
| Build record | Build execution ID | Lần build nào tạo artifact? |
| Artifact record | Digest | Nội dung nào đã được kiểm thử và deploy? |
| Provenance/signature | Subject digest, signer identity | Artifact được tạo từ đâu và ai ký? |
| Test report | Digest, test suite revision | Chính artifact nào đã vượt qua test? |
| Approval | Release ID, digest, environment | Ai cho phép triển khai nội dung nào và ở đâu? |
| Deployment record | Deployment ID, digest, config revision | Artifact/config nào đã được áp dụng vào target? |
| Change marker | Event ID, event time, phase | Khi nào workload/traffic thay đổi? |
| Request trace | Trace ID, service version | Request cụ thể đi qua phiên bản và dependency nào? |
| Business verification | Test/operation ID, result | Người dùng nhận kết quả nghiệp vụ đúng không? |

Nếu không thể liên kết một bằng chứng với digest hoặc release/deployment tương ứng, ghi rõ khoảng trống và cách khắc phục.

## 24. Bài tập 4: phân tích sự cố đầu-cuối

Trong canary 10%, người dùng ở một region báo tạo đơn hàng chậm. Gateway trả 504 cho một số request. Pod mới vẫn Ready, CPU bình thường, nhưng p95 tăng và consumer lag tăng.

Hãy xây dựng quy trình điều tra:

1. Mở deployment marker để xác định thời điểm traffic shift, digest và config revision.
2. Phân đoạn metric theo version, region và endpoint.
3. Mở trace của request chậm để xác định span tốn thời gian.
4. Kiểm tra database query/lock, catalog latency, broker publish và worker processing.
5. Xác minh request timeout có thể đã commit order hay chưa bằng operation ID/idempotency key.
6. Xác định lỗi chỉ ở canary hay cả control group.
7. Quyết định continue, pause hoặc recover theo gate.
8. Nếu rollback, xác minh data/schema/message compatibility trước.
9. Chạy business reconciliation và xác minh metric sau hành động.
10. Ghi decision record, incident timeline và follow-up.

Không kết luận lỗi nằm ở database chỉ vì consumer lag tăng. Lag có thể do worker chậm, broker lỗi, event không hợp lệ hoặc dependency của worker bị nghẽn. Dùng trace và metric ở từng chặng để xác định điểm gây tắc.

## 25. Bài tập 5: kiểm thử phục hồi

Thiết kế một diễn tập có phạm vi giới hạn cho một trong các tình huống:

- Artifact registry chính không truy cập được.
- Secret reference tại production sai.
- Database primary mất kết nối.
- Broker không nhận message.
- Ingress route trỏ sai service port.
- Một region mất kết nối với control plane.

Trước diễn tập, ghi:

- Failure domain và phạm vi tác động dự kiến.
- RTO/RPO hoặc thời gian phục hồi mục tiêu.
- Điều kiện bắt đầu, stop condition và người điều phối.
- Dữ liệu/traffic/side effect có thể bị ảnh hưởng.
- Cách quan sát và bằng chứng cần lưu.
- Phương án khôi phục và điều kiện kết thúc.

Sau diễn tập, ghi thời gian thực tế, trạng thái trước/sau, dữ liệu thiếu/trùng, sai lệch so với mục tiêu và việc cần khắc phục. Không thử nghiệm phá hủy production khi chưa có phạm vi và phê duyệt phù hợp.

## 26. Các sản phẩm cần nộp

Một capstone hoàn chỉnh nên có các deliverable sau:

1. **Delivery flow diagram:** sơ đồ source-to-runtime, gồm gate và nhánh phục hồi.
2. **Request flow diagram:** sơ đồ client-to-response, gồm dependency đồng bộ và bất đồng bộ.
3. **Traceability matrix:** ánh xạ source, build, digest, provenance, test, approval, deployment và trace.
4. **Release plan:** target, rollout strategy, phase, gate, owner và điều kiện dừng.
5. **Data compatibility plan:** migration, expand-and-contract, consumer compatibility và rollback window.
6. **Verification plan:** smoke/integration/business tests và metric cần theo dõi.
7. **Incident runbook:** triage, containment, rollback/roll-forward và reconciliation.
8. **Evidence bundle:** test report, artifact identity, approval, deployment marker và verification result.
9. **Review notes:** giả định, giới hạn, rủi ro còn lại và quyết định thiết kế.

Sơ đồ cần có chú giải, hướng luồng, ranh giới trust/network và tên thành phần. Không cần dùng một sản phẩm cloud cụ thể; nếu chọn nền tảng, ghi rõ thành phần nào là dịch vụ quản lý và thành phần nào do nhóm tự vận hành.

## 27. Tiêu chí đánh giá capstone

| Tiêu chí | Trọng số gợi ý | Bằng chứng đạt |
|---|---:|---|
| Delivery flow đầy đủ | 15% | Từ source đến production có gate, output và failure path |
| Artifact identity và supply chain | 15% | Digest, provenance, signature và test evidence được liên kết |
| Request flow đầu-cuối | 15% | Có DNS/routing/application/dependency/response và async path |
| Data và compatibility | 15% | Migration, version skew, idempotency và recovery được giải thích |
| Rollout và release gate | 15% | Có baseline, canary phase, ngưỡng continue/pause/recover |
| Observability và traceability | 10% | Marker, metric, log, trace và ID liên kết được |
| Incident/recovery | 10% | Có triage, containment, rollback/roll-forward và verification |
| Chất lượng tài liệu | 5% | Sơ đồ rõ, giả định minh bạch, evidence có thể kiểm tra |

Điểm đạt không dựa trên số lượng công cụ được liệt kê. Một thiết kế đơn giản nhưng thể hiện đúng ranh giới, định danh, điều kiện chuyển bước và cách xử lý lỗi có giá trị hơn sơ đồ phức tạp nhưng không thể kiểm chứng.

## 28. Checklist tự đánh giá

**Source và build**

- [ ] Source revision được xác định bất biến.
- [ ] Review, unit test, static analysis và policy checks có kết quả.
- [ ] Build execution và builder identity được ghi nhận.
- [ ] Artifact có digest bất biến và registry reference.
- [ ] Provenance, signature và SBOM được xác minh theo policy.

**Release và deployment**

- [ ] Staging và production dùng cùng artifact digest khi promote.
- [ ] Config revision và secret reference đúng target.
- [ ] Migration và compatibility window đã được kiểm tra.
- [ ] Deployment target, rollout phase và owner rõ ràng.
- [ ] Readiness, traffic shift và post-deployment gates có bằng chứng.
- [ ] Continue/pause/recover có ngưỡng và decision record.

**Request và runtime**

- [ ] Request flow từ client tới response được vẽ đầy đủ.
- [ ] DNS, TLS, gateway, ingress và service routing được mô tả.
- [ ] Authentication, authorization và dependency được thể hiện.
- [ ] Đồng bộ/asynchronous path được phân biệt.
- [ ] Request trace có thể liên kết với service version.
- [ ] Business outcome được xác minh ngoài HTTP status.

**Observability và recovery**

- [ ] Deployment marker có digest, config revision và timestamp.
- [ ] Metric được phân đoạn theo service/version/region phù hợp.
- [ ] Log và trace không làm lộ secret hoặc dữ liệu nhạy cảm.
- [ ] Có cách xác định request/transaction đã commit sau timeout.
- [ ] Rollback kiểm tra data compatibility và side effect.
- [ ] Có runbook, RTO/RPO hoặc recovery target phù hợp.
- [ ] Evidence bundle đủ để tái dựng release và incident.

## 29. Những sai lầm thường gặp

- **Chỉ vẽ CI/CD mà không vẽ request runtime:** không chứng minh người dùng được phục vụ qua đường nào.
- **Chỉ vẽ request flow mà không nối với artifact:** không biết phiên bản nào đang xử lý request.
- **Dùng tag thay digest:** không bảo đảm cùng nội dung được test và deploy.
- **Coi pipeline xanh là release thành công:** workload, routing hoặc nghiệp vụ có thể vẫn lỗi.
- **Coi Pod Ready là user request thành công:** DNS, gateway, auth hoặc dependency có thể thất bại.
- **Chỉ kiểm tra HTTP 200:** response có thể không phản ánh kết quả nghiệp vụ hoặc tác vụ bất đồng bộ.
- **Bỏ qua config revision:** cùng artifact nhưng cấu hình khác có thể tạo hành vi khác.
- **Không liên kết trace và deployment marker:** khó xác định request lỗi thuộc release nào.
- **Không kiểm tra dữ liệu trong rolling update:** phiên bản cũ và mới có thể ghi/đọc không tương thích.
- **Retry sau timeout mà không đối soát:** có thể tạo đơn hàng hoặc side effect trùng.
- **Rollback code mà không kiểm tra schema:** phiên bản cũ có thể không đọc được dữ liệu mới.
- **Không ghi lại quyết định:** khó giải thích tại sao rollout tiếp tục, pause hoặc phục hồi.

## 30. Kết luận thực hành

Một hệ thống triển khai đáng tin cậy cần nối được hai câu chuyện: phần mềm nào đã được tạo và đưa vào runtime, và request của người dùng đã đi qua hệ thống đó như thế nào. Delivery flow chứng minh nguồn gốc, tính toàn vẹn, kiểm thử, phê duyệt và trạng thái triển khai của artifact. Request flow chứng minh đường đi qua DNS, bảo mật biên, routing, application và dependency tới kết quả người dùng. Định danh bất biến, deployment marker, trace và business verification liên kết hai luồng thành một chuỗi có thể điều tra.

Khi hoàn thành capstone, người học cần có thể chọn một request hoặc một release cụ thể rồi lần theo bằng chứng từ source revision tới artifact digest, deployment target, service version, dependency và kết quả nghiệp vụ. Nếu một mắt xích không có bằng chứng, đó là một khoảng trống cần được ghi nhận và khắc phục trong thiết kế vận hành.
