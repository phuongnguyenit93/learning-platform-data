# Mở rộng theo nhóm và môi trường với tiêu chí dừng rõ ràng

Internal Developer Platform (IDP) là sản phẩm nội bộ giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua những lộ trình chuẩn. Khi đưa nền tảng vào sử dụng, việc mở quyền truy cập cho toàn bộ tổ chức ngay lập tức có thể tạo ra rủi ro vận hành: template chưa phù hợp với mọi nhóm, workflow có thể chưa chịu được tải lớn, policy có thể chưa bao phủ các trường hợp thực tế và đội hỗ trợ chưa sẵn sàng tiếp nhận câu hỏi.

Một kế hoạch rollout tốt mở rộng theo từng nhóm người dùng và từng môi trường, đồng thời quy định rõ điều kiện để đi tiếp, tạm dừng hoặc quay lại. Mỗi đợt mở rộng phải có mục tiêu, phạm vi, người chịu trách nhiệm, bằng chứng cần thu thập và thời điểm đánh giá. Rollout không chỉ là bật một tính năng; đó là quá trình kiểm chứng rằng IDP tạo ra kết quả hữu ích, an toàn và có thể vận hành ở quy mô lớn hơn.

## 1. Vì sao cần mở rộng theo từng nhóm và môi trường

Các nhóm sử dụng IDP có mức độ trưởng thành và yêu cầu khác nhau. Một nhóm phát triển dịch vụ stateless có thể dùng template chuẩn ngay, trong khi nhóm quản lý dữ liệu nhạy cảm cần thêm kiểm soát về network, backup, encryption và phê duyệt. Một workflow hoạt động tốt ở sandbox có thể gặp quota hoặc policy khác khi chạy ở production.

Rollout theo giai đoạn giúp:

- Kiểm chứng golden path với nhóm người dùng có phạm vi và nhu cầu đã hiểu rõ.
- Phát hiện thiếu sót trong template, tài liệu, policy và integration trước khi mở rộng.
- Đo tải thực tế của portal, API, workflow engine, runner và provider dependency.
- Xác định mức hỗ trợ cần thiết khi developer chuyển từ quy trình cũ sang self-service.
- Giảm blast radius nếu một thay đổi gây lỗi.
- Thu thập bằng chứng để quyết định mở rộng dựa trên kết quả, không dựa trên lịch dự kiến đơn thuần.

Rollout có thể mở rộng theo hai trục: nhóm/tenant sử dụng và môi trường triển khai. Hai trục này cần được quản lý riêng. Mở cho nhiều nhóm ở sandbox chưa đồng nghĩa đã sẵn sàng cho production; mở một capability cho production của nhóm pilot cũng không có nghĩa mọi nhóm đều đủ điều kiện.

## 2. Xác định mục tiêu và phạm vi rollout

Trước mỗi đợt, cần nêu rõ capability nào được mở, ai được sử dụng và kết quả mong đợi. Tránh mô tả phạm vi chỉ bằng câu “bật IDP cho team X”.

Một kế hoạch rollout nên ghi:

- Capability: tạo service, cấp database, tạo pipeline, deploy, quản lý secret hay xem catalog.
- Cohort: team, project, business unit hoặc nhóm service được chọn.
- Environment: sandbox, development, staging hay production.
- Service class: loại workload, mức criticality và dữ liệu được xử lý.
- Entry criteria: điều kiện để một team hoặc service được tham gia.
- Success criteria: số liệu và bằng chứng chứng minh rollout đạt mục tiêu.
- Stop criteria: điều kiện phải dừng mở rộng hoặc chuyển sang trạng thái hold.
- Rollback/containment: cách tắt capability hoặc quay lại quy trình trước.
- Owner: người quyết định, người thực thi và người hỗ trợ.

Ví dụ, một đợt đầu có thể chỉ mở khả năng tạo service stateless trong sandbox cho ba team đã có repository ownership rõ ràng. Database production, quyền đặc biệt và workload có yêu cầu tuân thủ riêng vẫn nằm ngoài phạm vi cho đến khi các kiểm soát tương ứng được xác minh.

## 3. Chọn cohort pilot đại diện nhưng có thể kiểm soát

Nhóm pilot cần đủ đại diện để kiểm tra nhiều tình huống nhưng đủ nhỏ để hỗ trợ sát và giảm tác động nếu có lỗi.

Nên chọn cohort dựa trên:

- Mức độ sẵn sàng của team và service owner.
- Mức độ phù hợp với golden path hiện có.
- Loại workload và dependency mà IDP cần hỗ trợ.
- Khả năng tham gia feedback, thử nghiệm và diễn tập rollback.
- Mức độ quan trọng của service và khả năng chấp nhận rủi ro.
- Sự đa dạng hợp lý về ngôn ngữ, framework, runtime và cloud resource.
- Khả năng đo được trước/sau khi dùng IDP.

Không nên chọn duy nhất một team có kiến trúc quá đơn giản nếu mục tiêu là triển khai cho nhiều loại service. Cũng không nên chọn ngay một workload có rủi ro production rất cao làm pilot đầu tiên nếu chưa có kiểm soát cần thiết. Có thể bắt đầu với một nhóm service chuẩn, sau đó thêm cohort đại diện cho các trường hợp phức tạp hơn.

## 4. Thiết kế các wave rollout

Wave là một đợt mở rộng có phạm vi, điều kiện và thời gian đánh giá riêng. Số lượng wave phụ thuộc quy mô tổ chức; không cần cố định một công thức chung.

Ví dụ lộ trình:

| Wave | Cohort và môi trường | Capability | Mục tiêu chính |
|---|---|---|---|
| 0 – Internal validation | Platform team, sandbox | Template, catalog, request API, test resource | Kiểm tra kỹ thuật, telemetry, cleanup và runbook |
| 1 – Design partners | 2-3 team, development/sandbox | Tạo service, repository, pipeline cơ bản | Kiểm chứng trải nghiệm và độ phù hợp golden path |
| 2 – Early adopters | Nhiều team, development/staging | Provision resource chuẩn, deploy staging | Kiểm chứng integration, quota, support và adoption |
| 3 – Production pilot | Một số service đủ điều kiện, production | Deploy có approval, secret và runtime policy | Xác minh bảo mật, reliability và quy trình vận hành |
| 4 – Broad rollout | Các team đủ điều kiện, nhiều môi trường | Mở rộng capability đã ổn định | Chuẩn hóa onboarding, support và quản trị sản phẩm |
| 5 – Optimization | Toàn bộ cohort phù hợp | Capability nâng cao và self-service mở rộng | Tối ưu adoption, cost, SLO và developer experience |

Wave không nhất thiết là các đợt theo lịch cố định. Một wave chỉ kết thúc khi có bằng chứng đạt tiêu chí; nếu không đạt, kế hoạch phải cho phép giữ nguyên phạm vi, sửa lỗi và đánh giá lại.

## 5. Tách rollout capability khỏi rollout môi trường

Một capability có thể được bật ở môi trường này nhưng chưa bật ở môi trường khác. Ví dụ, template service có thể được dùng để tạo repository và deploy sandbox, nhưng production deployment cần thêm approval, image signing, policy verification và on-call readiness.

Ma trận capability/environment giúp tránh hiểu nhầm:

| Capability | Sandbox | Development | Staging | Production |
|---|---|---|---|---|
| Catalog discovery | Mở cho pilot | Mở theo cohort | Mở | Mở |
| Service scaffolding | Mở sau validation | Mở theo template support | Mở | Không áp dụng trực tiếp |
| Resource provisioning | Quota giới hạn | Offering chuẩn | Offering đã kiểm chứng | Chỉ resource tier được phê duyệt |
| CI pipeline | Pipeline thử nghiệm | Pipeline chuẩn | Pipeline release | Protected workflow |
| Deployment | Workload thử nghiệm | Deploy tự phục vụ | Có health gate | Approval và policy gate |
| Secret/certificate | Credential giả lập | Secret scope development | Secret staging | Workload identity, policy và audit đầy đủ |
| Deprovision | Có thể tự động dọn | Theo ownership/TTL | Theo quy trình | Approval và retention policy |

Ma trận cần phản ánh policy thực tế. “Mở” nghĩa là capability đã được kiểm chứng và có owner hỗ trợ, không chỉ là endpoint đang trả lời.

## 6. Xác định readiness gate trước khi mở wave

Readiness gate là tập điều kiện phải đạt trước khi một cohort hoặc environment được mở rộng. Gate cần dựa trên bằng chứng có thể kiểm tra.

Các nhóm điều kiện thường gồm:

- **Product readiness:** golden path, template, tài liệu, error message và UX đủ rõ.
- **Technical readiness:** API, workflow, runner, integration và observability đã được kiểm tra.
- **Security readiness:** identity, least privilege, secret handling, artifact verification và policy gate hoạt động.
- **Operational readiness:** owner, on-call, support route, runbook và incident process đã sẵn sàng.
- **Capacity readiness:** queue, worker, provider quota, database và cost headroom đủ cho cohort tiếp theo.
- **Adoption readiness:** team hiểu cách sử dụng, có thời gian chuyển đổi và biết nơi yêu cầu hỗ trợ.
- **Recovery readiness:** backup, rollback, cleanup và khôi phục trạng thái đã được diễn tập ở phạm vi phù hợp.

Không nên dùng một checklist đánh dấu hoàn thành mà không có bằng chứng. Ví dụ, readiness của deployment production cần kết quả kiểm thử artifact signature, approval và health gate; chỉ có tài liệu mô tả các bước đó là chưa đủ.

## 7. Định nghĩa success criteria định lượng

Success criteria phải cho biết wave đã tạo ra kết quả gì. Chọn một tập chỉ số nhỏ nhưng có ý nghĩa, kết hợp outcome, reliability, security và adoption.

Ví dụ:

| Nhóm | Chỉ số | Ví dụ điều kiện đạt |
|---|---|---|
| Journey reliability | Tỷ lệ tạo service hoàn tất | Đạt SLO đã công bố trong cửa sổ đánh giá |
| Latency | p95 thời gian tạo service | Không vượt ngưỡng của golden path chuẩn |
| Quality | Tỷ lệ workflow cần can thiệp thủ công | Dưới ngưỡng đã thống nhất |
| Security | Secret/policy bypass nghiêm trọng | Không có bypass chưa xử lý |
| Operations | Incident nghiêm trọng liên quan rollout | Không có incident mở chưa có mitigation an toàn |
| Adoption | Tỷ lệ team pilot hoàn tất hành trình mục tiêu | Đạt mục tiêu cohort đã đăng ký |
| Experience | Developer satisfaction hoặc task success | Đạt ngưỡng và không có nhóm bị ảnh hưởng bất thường |
| Support | Ticket trên mỗi service onboarding | Không vượt năng lực hỗ trợ đã chuẩn bị |
| Capacity | Queue age và headroom | Đạt SLO trong tải pilot và peak test |
| Cleanup | Tỷ lệ tài nguyên thử nghiệm được dọn | Đạt ngưỡng cleanup và không có orphan nghiêm trọng |

Các con số cụ thể cần lấy từ baseline và cam kết dịch vụ. Không nên tự đặt một tỷ lệ đẹp nhưng không liên hệ với nhu cầu, mức rủi ro và khả năng vận hành.

## 8. Định nghĩa stop criteria và trạng thái hold

Stop criteria mô tả điều kiện khiến nhóm phải dừng mở rộng, tạm ngưng một capability hoặc chuyển wave sang hold. Tiêu chí cần được thống nhất trước khi rollout để tránh quyết định cảm tính khi đã có áp lực tiến độ.

Ví dụ điều kiện dừng:

- Journey SLI giảm dưới ngưỡng dừng hoặc error budget tiêu thụ nhanh bất thường.
- Có sự cố cấp quyền sai, lộ secret, bypass policy hoặc triển khai artifact không được xác minh.
- Workflow tạo tài nguyên sai, xóa nhầm hoặc để lại tài nguyên mồ côi có tác động đáng kể.
- Queue backlog hoặc provider throttling vượt giới hạn và không có headroom an toàn.
- Nhiều team không thể hoàn thành hành trình cốt lõi do lỗi cùng một template/integration.
- On-call hoặc support team không đủ năng lực xử lý lượng yêu cầu phát sinh.
- Backup/restore hoặc rollback chưa hoạt động như kế hoạch.
- Telemetry thiếu khiến không thể xác định phạm vi ảnh hưởng hoặc xác minh outcome.

Hold nghĩa là không thêm cohort hoặc capability mới trong khi vẫn có thể tiếp tục hỗ trợ những người dùng hiện tại nếu an toàn. Với sự cố bảo mật hoặc nguy cơ phá hủy dữ liệu, cần disable/contain capability bị ảnh hưởng theo incident procedure; không chỉ đơn giản giữ wave ở trạng thái hold.

## 9. Phân biệt điều kiện dừng, rollback và rollback toàn bộ

Không phải mọi stop criteria đều yêu cầu rollback toàn bộ IDP. Chọn hành động theo phạm vi và khả năng cô lập.

| Tình huống | Hành động phù hợp có thể là |
|---|---|
| Adoption thấp nhưng reliability tốt | Hold wave, phỏng vấn người dùng, cải thiện onboarding/tài liệu |
| Một template gây lỗi cho một cohort | Ngừng template đó, giữ capability khác nếu độc lập |
| Worker capacity thiếu | Dừng mở rộng, tăng capacity có kiểm chứng hoặc giới hạn intake |
| Provider outage | Tạm dừng operation phụ thuộc provider, hiển thị trạng thái và retry an toàn |
| Policy false positive diện rộng | Hold promotion, sửa policy và kiểm thử lại; không tắt toàn bộ policy |
| Credential exposure hoặc privilege escalation | Disable đường cấp credential liên quan, revoke/rotate và kích hoạt security response |
| Deployment gây lỗi runtime | Dừng promotion, rollback release hoặc disable rollout theo runbook |
| Data corruption | Dừng write path bị ảnh hưởng, bảo toàn bằng chứng và khôi phục theo DR plan |

Rollback có thể là quay lại template version, policy revision, runner image hoặc release trước. Nếu dữ liệu đã được migrate hoặc resource đã tạo, rollback code không tự khôi phục trạng thái. Cần migration compatibility, reconciliation và cleanup plan đi kèm.

## 10. Thiết kế rollout theo canary và progressive exposure

Canary rollout mở capability hoặc phiên bản mới cho một phần nhỏ người dùng trước khi mở rộng. Có thể áp dụng cho:

- Một số team hoặc project.
- Một nhóm service có cùng runtime profile.
- Một region hoặc cluster.
- Một tỷ lệ request được định tuyến vào phiên bản workflow/API mới.
- Một template version được chọn cho service mới.

Progressive exposure nên tăng theo từng nấc có đánh giá, ví dụ 5%, 15%, 30%, 60%, rồi 100% cohort đủ điều kiện. Tỷ lệ chỉ là ví dụ; với thay đổi quyền hoặc dữ liệu, phạm vi theo tenant/service có thể phù hợp hơn phần trăm request.

Canary cần có control group hoặc baseline để so sánh. Nếu cohort canary khác biệt quá nhiều với phần còn lại, kết quả có thể không đại diện. Chọn cohort sao cho có thể so sánh theo workload, environment và service tier.

## 11. Sử dụng feature flag và policy để kiểm soát phạm vi

Feature flag giúp bật/tắt capability theo team, project, service tier hoặc environment. Policy có thể quyết định ai được dùng, với resource nào và điều kiện nào.

Các nguyên tắc:

- Flag có owner, mục đích, default state và ngày xem xét.
- Flag production có audit và giới hạn người được thay đổi.
- Tách flag hiển thị UI khỏi policy authorization; ẩn nút không thay thế kiểm tra quyền ở backend.
- Dùng allowlist cohort có phiên bản và có thể truy vết.
- Có cơ chế kill switch cho capability có side effect hoặc rủi ro cao.
- Xác định hành vi khi flag service không khả dụng; thao tác nhạy cảm nên fail closed.
- Dọn flag đã hết giai đoạn rollout để tránh tích lũy cấu hình phức tạp.

Không nên dùng một feature flag chung để điều khiển nhiều capability có mức rủi ro khác nhau. Tách flag giúp dừng riêng một luồng mà không làm gián đoạn các chức năng độc lập.

## 12. Chuẩn bị pilot team và thỏa thuận tham gia

Pilot team cần biết mục tiêu, phạm vi, điều kiện thành công và trách nhiệm phản hồi. Nhóm nền tảng cũng cần biết service nào được dùng làm đại diện và ai có thể quyết định dừng.

Thỏa thuận pilot nên nêu:

- Team/service tham gia và owner được chỉ định.
- Capability/environment được phép sử dụng.
- Những trường hợp vẫn phải dùng quy trình hiện tại.
- Cách báo lỗi, gửi feedback và cung cấp operation ID.
- Thời gian hỗ trợ và kênh liên hệ.
- Cách xử lý dữ liệu/tài nguyên thử nghiệm.
- Điều kiện dừng, rollback và thông báo.
- Quyền sử dụng dữ liệu đo lường và cách bảo vệ thông tin người dùng.

Pilot không nên biến developer thành người kiểm thử không được hỗ trợ. Nhóm nền tảng cần chuẩn bị tài liệu, office hours hoặc kênh phản hồi và có thời gian xử lý vấn đề phát hiện được.

## 13. Chuẩn bị năng lực hỗ trợ trước khi tăng cohort

Mỗi wave có thể làm tăng câu hỏi, ticket, yêu cầu access và incident. Nếu chỉ tăng số người dùng mà không tăng support capacity, trải nghiệm có thể suy giảm dù nền tảng hoạt động đúng.

Trước khi mở rộng, cần:

- Xác định support owner và backup owner cho từng capability.
- Cập nhật service catalog, support catalog và routing rule.
- Chuẩn bị runbook cho lỗi phổ biến và thao tác rollback.
- Đào tạo service desk hoặc developer champion.
- Xác định thời gian phản hồi theo mức độ ảnh hưởng.
- Theo dõi ticket volume, handoff count và time to resolve.
- Có quy trình ghi nhận câu hỏi lặp lại để cải thiện documentation/UX.

Nếu support queue vượt năng lực, đó là tín hiệu dừng mở rộng. Không nên tiếp tục thêm team trong khi ticket của cohort hiện tại chưa được xử lý.

## 14. Đào tạo và truyền thông theo vai trò

Không phải mọi persona cần cùng một nội dung đào tạo.

| Persona | Nội dung cần nắm |
|---|---|
| Developer | Tìm template, tạo service, xem trạng thái, yêu cầu resource và xử lý lỗi thường gặp |
| Service owner | Ownership, lifecycle, quota, environment, deployment và on-call expectation |
| Platform operator | Workflow, policy, capacity, incident, rollback và recovery |
| Security approver | Approval context, exception, credential và audit |
| Support/service desk | Intake information, routing, runbook và escalation |
| Engineering manager | Adoption metrics, SLO, chi phí, trách nhiệm team và lộ trình migration |

Truyền thông cần nêu capability nào đã sẵn sàng, ai đủ điều kiện sử dụng, giới hạn hiện tại và cách nhận hỗ trợ. Tránh quảng bá “mọi thứ đã self-service” khi một số thao tác vẫn cần ticket hoặc approval thủ công.

## 15. Chuẩn bị migration từ quy trình hiện tại

Developer có thể đang dùng script, ticket, Terraform repository riêng hoặc pipeline tùy biến. Rollout cần chỉ rõ cách chuyển đổi và những gì tiếp tục được hỗ trợ.

Một kế hoạch migration có thể gồm:

- Inventory service và quy trình hiện tại.
- Phân loại service phù hợp với golden path chuẩn, cần extension hay cần giữ quy trình riêng.
- Map ownership, repository, resource và environment vào service catalog.
- Chuyển cấu hình sang template/policy có phiên bản.
- Kiểm tra drift trước khi đưa tài nguyên hiện tại vào quản lý.
- Chọn thời điểm chuyển pipeline và cách quay lại.
- Giữ compatibility trong giai đoạn chuyển tiếp nếu cần.
- Đóng quy trình cũ sau khi xác minh service đã hoạt động ổn định trên đường mới.

Không nên ép mọi service vào một template duy nhất nếu có yêu cầu hợp lệ khác biệt. Golden path cần chuẩn hóa phần phổ biến và có cơ chế extension được quản lý cho trường hợp đặc thù.

## 16. Theo dõi adoption và mức sử dụng thực tế

Adoption không chỉ là số tài khoản đăng nhập hoặc số lần mở portal. Cần đo xem developer có hoàn thành công việc qua IDP và có tiếp tục sử dụng hay không.

Các chỉ số:

- Số team/service đủ điều kiện và số đã onboard.
- Tỷ lệ team pilot hoàn tất hành trình mục tiêu.
- Tỷ lệ service mới được tạo qua golden path.
- Tỷ lệ deployment đi qua workflow chuẩn.
- Tỷ lệ request tự phục vụ so với ticket thủ công.
- Tỷ lệ người dùng quay lại sử dụng capability.
- Tỷ lệ template được dùng và mức độ hoàn tất onboarding.
- Thời gian từ yêu cầu đến service usable.
- Số lần workflow thất bại hoặc cần platform engineer can thiệp.
- Developer satisfaction, task success và feedback định tính.

Chỉ số adoption cần có denominator phù hợp. Ví dụ, tỷ lệ service mới qua IDP nên tính trên service mới thuộc phạm vi hỗ trợ, không tính những workload được miễn trừ hợp lệ nếu không giải thích.

## 17. Theo dõi reliability và security trong từng wave

Adoption tăng có thể làm tải và rủi ro thay đổi. Mỗi wave cần dashboard về reliability, security và capacity.

Nên theo dõi:

- Journey availability và completion latency của tạo service, provision và deploy.
- Queue age, backlog, worker saturation và provider throttling.
- Tỷ lệ workflow partial failure, retry và manual intervention.
- Policy deny rate và finding do cấu hình sai.
- Secret issuance/rotation failure và access anomaly.
- Artifact signature/provenance verification coverage.
- Số incident, severity và thời gian phục hồi.
- Orphan resource, cleanup failure và chi phí tồn dư.
- Error budget consumption theo capability quan trọng.

Số liệu cần phân tách theo cohort, environment và capability. Nếu SLO tổng thể xanh nhưng một cohort mới gặp lỗi nghiêm trọng, cần dừng riêng cohort hoặc capability đó thay vì chờ chỉ số toàn nền tảng thay đổi.

## 18. Đặt cửa sổ quan sát và thời gian ổn định

Một wave không nên được đánh giá ngay sau vài request thành công. Cần đủ thời gian để quan sát chu kỳ sử dụng, tải đỉnh và các tình huống vận hành đại diện.

Thời gian quan sát phụ thuộc:

- Tần suất team thực hiện hành trình mục tiêu.
- Chu kỳ release và giờ cao điểm.
- Tần suất chạy batch/cleanup.
- Thời gian hiệu lực của credential/certificate hoặc policy refresh.
- Mức độ hiếm của failure mode cần kiểm tra.
- Khả năng thu thập đủ mẫu cho SLI.

Nếu một capability chỉ được dùng vài lần mỗi tuần, cửa sổ 24 giờ có thể không đủ để kết luận. Có thể bổ sung synthetic test, nhưng cần phân biệt synthetic với traffic thực và không coi vài lần test thành bằng chứng adoption.

## 19. Quy trình quyết định go, hold hoặc rollback

Cuối mỗi wave, nhóm đánh giá cần đưa ra một quyết định rõ ràng.

```mermaid
flowchart TD
    A[Wave reaches review window] --> B[Collect adoption, reliability, security and support evidence]
    B --> C{Critical stop condition?}
    C -->|Yes| D[Contain or disable affected capability]
    D --> E[Incident response and rollback if required]
    C -->|No| F{All readiness and success gates pass?}
    F -->|Yes| G[Go: approve next cohort/environment]
    F -->|No| H[Hold: keep scope stable and remediate]
    H --> I[Re-test and review evidence]
    I --> B
```

Quyết định cần ghi người phê duyệt, dữ liệu đã xem, điều kiện đạt/chưa đạt, phạm vi ảnh hưởng và hành động tiếp theo. Không nên mở rộng tự động chỉ vì đến ngày trong lịch nếu gate chưa đạt.

## 20. Xác định quyền quyết định và governance

Rollout liên quan đến nhiều nhóm: platform product owner, engineering lead, security, SRE/operations, pilot team và service owner. Cần xác định ai có quyền quyết định mở rộng và ai có quyền dừng vì rủi ro.

Một RACI tham khảo:

| Hoạt động | Platform product owner | Platform engineering | Security/SRE | Pilot/service owner |
|---|---|---|---|---|
| Định nghĩa cohort và mục tiêu | A | R | C | C |
| Readiness kỹ thuật | C | A/R | C | C |
| Security gate | I | R | A | C |
| Chuẩn bị hỗ trợ | A | R | C | R |
| Thu thập adoption feedback | A | R | I | R |
| Quyết định go/hold | A | R | C hoặc quyền veto theo policy | C |
| Incident containment | I | R | A/R theo loại incident | R theo service |
| Mở rộng cohort | A | R | C | I |

`A` là Accountable, `R` là Responsible, `C` là Consulted và `I` là Informed. Tổ chức có thể quy định security hoặc incident commander có quyền dừng độc lập khi có rủi ro nghiêm trọng. Quyền này cần được nêu trước, không đợi đến lúc xảy ra sự cố mới tranh luận.

## 21. Quản lý thay đổi trong thời gian rollout

Trong khi cohort đang đánh giá, thay đổi template, policy, runner image hoặc workflow có thể làm sai lệch kết quả. Cần quản lý version và ghi nhận thay đổi để biết số liệu thuộc phiên bản nào.

Các biện pháp:

- Gắn rollout wave ID và capability version vào telemetry.
- Hạn chế thay đổi không cần thiết trong cửa sổ đánh giá.
- Với thay đổi khẩn cấp, ghi change record và đánh giá lại readiness.
- Dùng canary cho thay đổi có rủi ro hoặc ảnh hưởng nhiều cohort.
- Giữ khả năng pin template/workflow version cho service đang chạy.
- Kiểm tra compatibility trước khi nâng phiên bản.
- Có rollback plan và owner cho mỗi thay đổi.

Không nên đóng băng mọi thay đổi nếu có security fix hoặc incident mitigation cần thiết. Thay đổi khẩn cấp vẫn cần kiểm soát, thông báo và bằng chứng xác minh.

## 22. Xử lý feedback và vấn đề phát hiện trong pilot

Feedback pilot cần được phân loại để tránh mọi ý kiến trở thành yêu cầu tính năng ngay lập tức.

Nhóm phản hồi có thể gồm:

- Defect: hành vi khác contract hoặc kết quả sai.
- Reliability: timeout, queue chậm, lỗi provider hoặc workflow không hoàn tất.
- Security/policy: quyền không đúng, guardrail thiếu hoặc policy false positive.
- Usability: khó tìm capability, thông báo lỗi khó hiểu hoặc form quá phức tạp.
- Documentation: thiếu hướng dẫn hoặc ví dụ không còn đúng.
- Capability gap: chưa hỗ trợ một use case hợp lệ.
- Change request: đề xuất mở rộng ngoài phạm vi golden path hiện tại.

Mỗi feedback nên có owner, mức ưu tiên, cohort ảnh hưởng và quyết định xử lý. Nếu lỗi ảnh hưởng điều kiện dừng, phải xử lý theo stop criteria ngay cả khi số feedback ít.

## 23. Quản lý exception và trường hợp chưa phù hợp golden path

Không phải service nào cũng có thể chuyển ngay sang IDP chuẩn. Một số service có yêu cầu compliance, kiến trúc legacy, dependency đặc biệt hoặc lịch migration khác.

Exception cần:

- Service/team và capability được miễn trừ.
- Lý do kỹ thuật hoặc nghiệp vụ.
- Rủi ro được chấp nhận và kiểm soát bù.
- Owner chịu trách nhiệm.
- Thời hạn và ngày review lại.
- Kế hoạch chuyển đổi hoặc điều kiện kết thúc exception.

Exception không nên trở thành lối thoát vĩnh viễn khỏi mọi guardrail. Có thể cho phép khác biệt về runtime hoặc workflow nhưng vẫn giữ baseline security, audit và ownership. Nếu nhiều team cần cùng một exception, đó có thể là tín hiệu golden path chưa đáp ứng một use case phổ biến.

## 24. Kế hoạch truyền thông khi mở rộng hoặc dừng rollout

Người dùng cần biết điều gì thay đổi và họ phải làm gì. Thông báo nên nêu:

- Cohort hoặc environment được mở.
- Capability mới và giới hạn sử dụng.
- Điều kiện đủ tư cách và cách onboarding.
- Các thay đổi so với quy trình cũ.
- SLO/support channel và runbook.
- Known issue và workaround.
- Thời điểm review tiếp theo.
- Cách thông báo khi wave bị hold hoặc capability bị disable.

Nếu dừng rollout, cần nói rõ phạm vi nào bị ảnh hưởng, người dùng hiện tại có tiếp tục được hỗ trợ không, request đang chạy được xử lý ra sao và khi nào có cập nhật tiếp theo. Không để developer suy đoán liệu service hoặc tài nguyên hiện tại có bị xóa hay không.

## 25. Bảo vệ dữ liệu và tài nguyên trong quá trình chuyển đổi

Rollout có thể tạo nhiều repository, database, secret, pipeline và environment tạm. Cần kiểm soát dữ liệu và vòng đời ngay từ pilot.

- Dùng sandbox hoặc project riêng cho test/pilot.
- Gắn owner, cohort ID, environment và TTL cho tài nguyên thử nghiệm.
- Không sao chép production secret hoặc dữ liệu cá nhân vào pilot nếu không có phê duyệt và biện pháp bảo vệ.
- Xác định tài nguyên nào được giữ khi kết thúc pilot và tài nguyên nào phải dọn.
- Kiểm tra backup/restore trước khi migration có tác động dữ liệu.
- Giữ audit cho thao tác tạo, chuyển ownership, thay quyền và deprovision.
- Không xóa tài nguyên hiện hữu chỉ vì cohort bị dừng; dùng migration/rollback plan đã duyệt.

Stop rollout không có nghĩa xóa toàn bộ những gì đã tạo. Cần phân biệt dừng tiếp nhận request mới, dừng workflow đang chạy, rollback thay đổi và deprovision tài nguyên.

## 26. Ví dụ rollout IDP qua bốn nhóm và ba môi trường

Một tổ chức muốn mở IDP cho 12 team, với các capability gồm tạo service, cấp database, tạo pipeline và deploy. Nhóm nền tảng chọn ba team đầu tiên có service stateless và owner rõ ràng làm design partners.

**Wave 0 – Xác minh nội bộ:** platform team chạy template và workflow trong sandbox. Nhóm kiểm tra cleanup, permission, audit, queue capacity, backup và synthetic journey. Một lỗi cấp nhầm quyền test khiến wave chưa được mở cho developer; policy được sửa và kiểm tra lại.

**Wave 1 – Design partners:** ba team dùng catalog và tạo service trong development. Nhóm thu thập thời gian onboarding, tỷ lệ tạo service thành công, ticket và feedback. Một template có lỗi cấu hình pipeline được tách khỏi catalog; hai template còn lại tiếp tục được sử dụng.

**Wave 2 – Early adopters:** mở thêm bốn team và cho phép provision database trong staging. Trước khi mở, nhóm kiểm tra cloud quota, secret handling, database cleanup, policy và on-call. Queue age tăng khi nhiều team chạy integration test đồng thời; nhóm điều chỉnh concurrency và quota trước khi tiếp tục.

**Wave 3 – Production pilot:** chọn hai service đủ điều kiện để deploy production qua protected workflow. Security xác minh artifact signature, approval, workload identity và rollback. Một lần deploy canary gây lỗi health gate; promotion tự dừng và service được rollback theo runbook. Sau khi tìm nguyên nhân và kiểm thử lại, wave tiếp tục với phạm vi đã phê duyệt.

**Wave 4 – Broad rollout:** các team còn lại được onboard theo readiness checklist. Những service có kiến trúc đặc thù được đưa vào exception review với owner và thời hạn. Nhóm nền tảng theo dõi adoption, SLO, cost và support load theo từng cohort thay vì chỉ báo cáo tổng số team đã bật.

## 27. Mẫu rollout plan có thể dùng cho từng wave

| Trường | Nội dung cần điền |
|---|---|
| Wave ID/name | Định danh và mục tiêu của đợt |
| Capability/version | Capability và phiên bản được mở |
| Cohort | Team, project, service hoặc tenant tham gia |
| Environment | Sandbox, development, staging hoặc production |
| Entry criteria | Điều kiện team/service phải đạt trước khi tham gia |
| Readiness evidence | Kết quả test, security review, SLO, runbook và capacity |
| Success criteria | Metric, ngưỡng, cửa sổ quan sát và nguồn dữ liệu |
| Stop criteria | Điều kiện hold, disable hoặc rollback |
| Rollback/containment | Hành động, owner, dependency và cách xác minh |
| Support model | On-call, support channel, office hours và escalation |
| Communication | Đối tượng nhận thông báo, thời điểm và nội dung |
| Decision owner | Người có quyền go/hold/rollback |
| Review date | Thời điểm đánh giá và điều kiện kết thúc wave |
| Outcome | Go, hold, rollback, scope reduced hoặc completed |

Mỗi trường cần có giá trị cụ thể trước khi mở wave. Nếu chưa xác định được owner hoặc stop criteria, rollout chưa sẵn sàng.

## 28. Checklist quyết định mở rộng

Trước khi chuyển sang cohort hoặc environment tiếp theo, hãy xác nhận:

- Journey mục tiêu có outcome và SLI/SLO rõ ràng.
- Cohort mới phù hợp với capability và có owner tham gia.
- Template, API, workflow và integration đã được kiểm thử với use case đại diện.
- Security policy, identity, secret và artifact controls đạt yêu cầu.
- Capacity, quota và headroom đủ cho tải dự kiến.
- Support catalog, on-call, runbook và escalation path hoạt động.
- Adoption feedback và ticket của wave hiện tại đã được xử lý.
- Success criteria đạt trong cửa sổ quan sát đủ đại diện.
- Không có stop condition hoặc incident nghiêm trọng chưa được xử lý.
- Rollback/containment đã được kiểm tra ở phạm vi phù hợp.
- Dữ liệu, tài nguyên và exception có owner/lifecycle rõ.
- Quyết định go/hold được ghi nhận bởi người có thẩm quyền.

## 29. Đánh giá sau rollout và duy trì cải tiến

Rollout không kết thúc khi tất cả team đã được cấp quyền. Sau mỗi wave, cần đánh giá xem IDP có thực sự giảm thời gian chờ, giảm ticket thủ công và cải thiện khả năng vận hành hay không.

Review nên xem:

- Adoption theo cohort, capability và service tier.
- Thời gian hoàn tất các journey trước và sau khi dùng IDP.
- Reliability, error budget và incident trend.
- Security findings, exception và policy bypass.
- Support load, ticket type và handoff.
- Cost per service/onboarding/deployment và tài nguyên nhàn rỗi.
- Template usage, failure pattern và capability gap.
- Feedback định tính từ developer, service owner và operator.
- Những điều kiện stop đã xuất hiện và cách xử lý.
- Action item, owner và thời hạn cho wave tiếp theo.

Kết quả review có thể dẫn đến mở rộng, giữ nguyên phạm vi, điều chỉnh cohort, bổ sung capability, thay đổi SLO hoặc ngừng một golden path không còn phù hợp. Việc mở rộng nên tiếp tục là quyết định có bằng chứng ở mọi giai đoạn.

## 30. Mẫu rà soát operating model cho staged rollout

| Thành phần | Câu hỏi cần trả lời |
|---|---|
| Objective | Wave này giải quyết nhu cầu nào và outcome nào được mong đợi? |
| Cohort | Vì sao chọn team/service này; có đại diện và owner không? |
| Environment | Capability được mở ở môi trường nào và giới hạn gì? |
| Readiness | Product, technical, security, operations, capacity và recovery đã đạt chưa? |
| Success | Metric, threshold, denominator và observation window là gì? |
| Stop | Điều kiện nào yêu cầu hold, disable hoặc incident response? |
| Rollback | Có thể quay lại phiên bản trước và xử lý state/resource thế nào? |
| Support | Ai trực, ai điều phối, kênh nào và support load tối đa là bao nhiêu? |
| Adoption | Làm sao biết developer hoàn tất công việc và tiếp tục sử dụng? |
| Governance | Ai quyết định go/hold và ai có quyền dừng vì rủi ro? |
| Communication | Người dùng được thông báo về phạm vi, giới hạn và thay đổi ra sao? |
| Exceptions | Service chưa phù hợp được quản lý với owner và expiry thế nào? |
| Data/resource | Dữ liệu và tài nguyên pilot được bảo vệ, retain hoặc dọn ra sao? |
| Evidence | Dashboard, trace, test report và feedback nào hỗ trợ quyết định? |
| Review | Khi nào đánh giá lại và action item được theo dõi thế nào? |

Mở rộng theo nhóm và môi trường với tiêu chí dừng rõ ràng giúp IDP phát triển theo tốc độ mà tổ chức có thể hấp thụ và vận hành an toàn. Khi cohort, readiness gate, success/stop criteria, support và rollback được xác định trước, mỗi wave tạo ra bằng chứng để quyết định bước tiếp theo. Cách làm này giúp nền tảng tăng adoption mà vẫn kiểm soát reliability, security, capacity và trải nghiệm của developer.
