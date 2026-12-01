# Đo chi phí phục vụ một hành trình và công sức vận hành phát sinh

Trong module DEVOPS_INTERNAL_DEVELOPER_PLATFORM, Internal Developer Platform (IDP) giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua những lộ trình chuẩn. Một hành trình self-service có thể bắt đầu từ lúc developer chọn template, khai báo service, tạo repository, cấp môi trường, cấu hình pipeline, triển khai workload rồi nhận được service sẵn sàng sử dụng. Hành trình này tiêu thụ tài nguyên cloud, dịch vụ dùng chung, license, thời gian của adapter và cả công sức con người khi có ngoại lệ.

Đo chi phí phục vụ một hành trình giúp đội platform trả lời những câu hỏi cụ thể: một service mới thực sự tốn bao nhiêu để được tạo và đưa vào vận hành; bước nào làm chi phí tăng; bao nhiêu thời gian của platform engineer được dùng để hỗ trợ; tỷ lệ thất bại tạo ra chi phí lãng phí ra sao; và cải tiến Golden Path có làm giảm tổng chi phí phục vụ hay chỉ chuyển công việc sang một nhóm khác.

Phép đo cần kết hợp hai góc nhìn. **Cost to serve** là chi phí tài chính để hoàn thành hoặc hỗ trợ hành trình. **Operational effort** là công sức vận hành phát sinh, thường đo bằng phút/giờ làm việc, số lần can thiệp, ticket, lần retry thủ công và hoạt động bảo trì. Hai góc nhìn có liên quan nhưng không thể thay thế nhau: một workflow có thể tiêu thụ ít cloud nhưng cần nhiều thao tác thủ công; một workflow khác chạy hoàn toàn tự động nhưng dùng nhiều compute hoặc dịch vụ trả phí.

## Xác định một hành trình cần đo

Hành trình là chuỗi bước có mục tiêu nghiệp vụ rõ ràng và có thể liên kết bằng một journey ID hoặc operation context. Không nên đo chi phí bằng cách cộng mọi hóa đơn cloud trong tháng rồi chia cho số service nếu chưa xác định ranh giới của hành trình.

Ví dụ về đơn vị hành trình trong IDP:

| Hành trình | Điểm bắt đầu | Điều kiện hoàn tất |
| --- | --- | --- |
| Tạo service mới | Developer chọn Golden Path và gửi yêu cầu | Service catalog có record hợp lệ, repository và pipeline cơ bản sẵn sàng |
| Cấp môi trường | Owner yêu cầu development/staging environment | Resource được tạo, policy và health check đạt |
| Triển khai phiên bản | Developer yêu cầu deploy một artifact | Runtime xác nhận rollout đạt trạng thái mong muốn |
| Tạo database | Service yêu cầu database theo profile | Database sẵn sàng, ownership và secret reference được ghi nhận |
| Cấp quyền truy cập | User gửi access request | Quyền được cấp hoặc request bị từ chối có lý do |
| Onboard một team | Team bắt đầu sử dụng IDP | Team hoàn tất các bước bắt buộc và tự thực hiện được một journey |

Mỗi loại hành trình có cost driver khác nhau. Tạo repository có thể rẻ và nhanh; provision database có chi phí cloud đáng kể; deploy production có thể cần approval và kiểm tra vận hành; onboard team có thể tiêu tốn nhiều thời gian hỗ trợ trong những lần đầu.

### Chọn ranh giới đo lường

Trước khi tính toán, xác định:

- **Trigger:** sự kiện nào bắt đầu hành trình?
- **Terminal state:** trạng thái nào được coi là hoàn tất, thất bại, bị hủy hoặc bỏ dở?
- **Population:** service, team, tenant, environment hoặc loại request nào được tính?
- **Time window:** chỉ tính trong lúc tạo resource hay tính cả chi phí vận hành trong 30/90 ngày?
- **Shared services:** phần chi phí nền tảng dùng chung nào được phân bổ?
- **Human work:** hoạt động hỗ trợ, phê duyệt, xử lý lỗi và bảo trì nào thuộc hành trình?
- **Exclusions:** chi phí nào nằm ngoài ranh giới và được báo cáo riêng?

Nên tách chi phí tạo ra một service ban đầu khỏi chi phí chạy service sau khi bàn giao. Ví dụ, chi phí build template, tạo repository và provision staging thuộc onboarding journey; compute chạy ứng dụng trong 90 ngày tiếp theo thuộc run cost. Có thể báo cáo cả hai để tránh bỏ sót vòng đời, nhưng không gộp chúng vào một đơn vị mà không ghi rõ khoảng thời gian.

## Hai góc nhìn: chi phí và công sức vận hành

| Góc nhìn | Đo lường | Câu hỏi |
| --- | --- | --- |
| Cost to serve | USD/VND trên mỗi journey, mỗi attempt hoặc mỗi service | Một kết quả self-service tiêu tốn bao nhiêu chi phí? |
| Operational effort | Phút/giờ con người, số lần can thiệp, ticket và retry thủ công | Đội platform phải làm thêm bao nhiêu việc để tạo kết quả? |
| Efficiency | Journey hoàn tất trên mỗi đơn vị chi phí hoặc giờ công | Năng suất phục vụ thay đổi ra sao? |
| Reliability | Tỷ lệ hoàn tất lần đầu, thất bại, rollback và rework | Chi phí có bị tăng do workflow không ổn định? |
| Capacity | CPU, memory, request, build minutes, queue và quota | Hệ thống có đủ năng lực phục vụ nhu cầu không? |

Không dùng chi phí thấp làm mục tiêu duy nhất. Cắt giảm thời gian kiểm tra bảo mật có thể làm chi phí trực tiếp giảm nhưng tăng rủi ro; giảm capacity quá mức có thể làm latency và số lần retry tăng. Chỉ so sánh các phương án khi chúng cùng đáp ứng SLO, security, compliance và chất lượng dịch vụ.

## Cấu thành chi phí của một journey

Chi phí phục vụ có thể gồm các nhóm sau:

1. **Tài nguyên trực tiếp:** compute, memory, storage, database, load balancer, IP, network egress, snapshot và resource tạm.
2. **Dịch vụ provider:** API usage, managed service request, registry storage, build minutes, secret operation, certificate issuance hoặc log ingestion.
3. **Nền tảng dùng chung:** control plane, worker pool, broker, database metadata, observability backend, cache, network gateway và cluster overhead.
4. **Công cụ và license:** CI/CD, security scanner, artifact registry, feature flag, monitoring hoặc developer portal.
5. **Công sức con người:** hỗ trợ developer, review/approval, xử lý exception, debug, incident, cleanup và bảo trì integration.
6. **Chi phí thất bại và rework:** resource tạo rồi bỏ, pipeline retry, thao tác làm lại, incident response và cleanup thủ công.

Một công thức tổng quát:

\[
C_{\text{journey}} =
C_{\text{direct}} +
C_{\text{shared}} +
C_{\text{tools}} +
C_{\text{labor}} +
C_{\text{failure}}
\]

Trong đó, chi phí trực tiếp được gắn trực tiếp với journey; chi phí shared và tools được phân bổ theo cost driver đã chọn; labor được tính từ thời gian làm việc thực tế nhân với đơn giá lao động phù hợp; failure cost gồm tài nguyên và công sức bị tiêu hao bởi lỗi, retry hoặc rework.

### Chi phí trực tiếp

Chi phí trực tiếp thường dễ gắn với một journey nếu mọi resource có tag và resource ID:

- Database hoặc bucket được tạo cho service.
- Container build và artifact lưu trong registry.
- Compute chạy job provision.
- Public IP, load balancer hoặc network egress riêng.
- Secret lease hoặc certificate issuance tính phí theo lần.
- Snapshot, backup hoặc storage phát sinh trong thời gian thử nghiệm.

Không chỉ lấy giá niêm yết nhân với số lượng. Billing thực tế có thể chịu ảnh hưởng bởi discount, committed use, reservation, free tier, minimum charge, storage duration, request tier, region và data transfer. Dùng billing export hoặc provider cost API làm nguồn chi phí tài chính; usage telemetry giúp giải thích nguyên nhân.

### Chi phí dùng chung

Một journey có thể sử dụng control plane, worker pool, cluster, message broker, database metadata và observability backend mà không sở hữu riêng các thành phần đó. Phần chi phí này cần được phân bổ theo một driver phản ánh mức sử dụng.

Ví dụ driver:

| Shared service | Driver có thể dùng | Lý do |
| --- | --- | --- |
| Provisioning worker pool | Worker CPU-seconds hoặc job runtime | Phản ánh thời gian compute cho operation |
| Kubernetes platform | CPU/memory request hoặc usage, pod-hours | Phản ánh phần capacity workload chiếm |
| CI runner | Build minutes hoặc runner-seconds | Phản ánh thời gian thực thi pipeline |
| Artifact registry | GB-month và egress | Phản ánh dung lượng và truyền dữ liệu |
| Observability | Log bytes, metric samples, trace spans | Phản ánh volume telemetry |
| API gateway | Request count hoặc compute time | Phản ánh tải xử lý |
| Platform database | Query/transaction hoặc storage allocation | Phản ánh mức sử dụng dữ liệu |
| Support function | Ticket hoặc recorded effort | Phản ánh nhu cầu hỗ trợ |

Nếu không có driver đủ tốt, có thể dùng tỷ lệ phân bổ đơn giản theo số journey, số service hoặc số team, nhưng phải đánh dấu là ước tính và nêu giả định. Tránh chia đều mọi chi phí cho mọi service nếu mức tiêu thụ khác nhau đáng kể.

### Chi phí cố định, capacity nhàn rỗi và cam kết sử dụng

Cluster hoặc reserved capacity có thể phải trả tiền dù không có journey nào chạy. Không nên gán toàn bộ chi phí idle vào các journey hoàn tất trong một giờ, cũng không nên bỏ qua nó.

Có thể báo cáo riêng:

- **Consumed cost:** phần chi phí tương ứng với capacity đã dùng.
- **Allocated shared cost:** phần chi phí nền tảng phân bổ cho journey hoặc team.
- **Idle/unused capacity:** capacity đã trả tiền nhưng chưa sử dụng.
- **Commitment benefit/cost:** discount hoặc chi phí cam kết được phân bổ theo policy.
- **Unallocated cost:** phần chưa có driver đủ tin cậy.

Tổng allocated cost cộng idle và unallocated cost phải đối chiếu được với hóa đơn hoặc tổng chi phí trong cùng phạm vi. Nếu không reconcile, đơn giá journey có thể đẹp nhưng không giải thích được tiền thực tế.

## Đo công sức vận hành phát sinh

Operational effort là thời gian con người thực sự dành cho công việc liên quan đến journey và duy trì khả năng phục vụ journey. Cần tách thời gian làm việc chủ động khỏi thời gian chờ provider hoặc queue.

Các hoạt động thường gặp:

- Trả lời câu hỏi và hướng dẫn developer.
- Xem xét request hoặc approval.
- Sửa input, policy hoặc metadata không hợp lệ.
- Điều tra adapter lỗi hoặc provider rate limit.
- Chạy lại pipeline và xác minh kết quả.
- Dọn resource mồ côi.
- Xử lý secret/certificate và IAM exception.
- Khôi phục service sau incident.
- Cập nhật template, adapter, documentation và runbook.
- Quản lý quota, capacity, billing và cost anomaly.

Một journey có thể mất 12 phút elapsed time nhưng chỉ tiêu tốn 2 phút human effort nếu hoàn toàn tự động. Một journey khác mất 3 ngày do chờ approval nhưng chỉ cần 20 phút làm việc của người phê duyệt. Hai số đo trả lời hai câu hỏi khác nhau:

- **Elapsed time:** developer phải chờ bao lâu?
- **Active effort:** con người đã bỏ ra bao nhiêu phút làm việc?

Đo cả hai để tìm điểm nghẽn và toil. Không quy toàn bộ thời gian chờ thành giờ lao động.

### Tính chi phí lao động

Có thể ước lượng:

\[
C_{\text{labor}} =
\sum_{r=1}^{n}
\left(
H_r \times R_r
\right)
\]

Trong đó:

- \(H_r\): số giờ làm việc của vai trò \(r\) dành cho journey hoặc nhóm journey.
- \(R_r\): đơn giá giờ fully-loaded của vai trò đó theo cách tính tài chính nội bộ.

Fully-loaded rate có thể bao gồm lương, phúc lợi và chi phí nhân sự liên quan theo quy tắc Finance. Không tự đặt đơn giá hoặc suy ra lương cá nhân. Nếu chưa có đơn giá được phê duyệt, báo cáo giờ công riêng và ghi rõ chưa quy đổi thành tiền.

Ví dụ, platform engineer dành 15 phút xử lý một lỗi provisioning, support engineer dành 10 phút hướng dẫn developer và approver dành 5 phút xem xét. Tổng effort là 30 phút. Nếu mỗi vai trò có đơn giá khác nhau, tính từng phần theo đúng rate đã được tổ chức cung cấp.

### Phân loại toil và công việc cải tiến

Không phải mọi giờ platform engineer đều là toil. Nên phân loại:

| Nhóm | Ví dụ | Cách theo dõi |
| --- | --- | --- |
| Toil lặp lại | Chạy lại job, sửa config giống nhau, dọn resource | Số lần và phút lặp |
| Support | Trả lời câu hỏi, hướng dẫn, xử lý ticket | Ticket và active minutes |
| Approval | Review quyền, production change hoặc ngoại lệ | Số request và review time |
| Incident | Điều tra, giảm tác động, khôi phục | Incident time và severity |
| Maintenance | Nâng cấp adapter, template, policy và dependency | Giờ bảo trì theo capability |
| Improvement | Tự động hóa, giảm bước, cải thiện Golden Path | Giờ đầu tư và lợi ích sau thay đổi |

Để đo chi phí phục vụ ổn định, có thể phân bổ một phần maintenance/shared operations cho journey theo driver. Tuy nhiên, cần báo riêng effort đầu tư cải tiến để không nhầm chi phí xây năng lực mới với chi phí lặp lại của từng lần phục vụ.

## Mô hình đơn vị chi phí

Một số chỉ số thường dùng:

\[
C_{\text{per attempt}} =
\frac{C_{\text{total}}}{N_{\text{attempts}}}
\]

\[
C_{\text{per completed journey}} =
\frac{C_{\text{total}}}{N_{\text{completed journeys}}}
\]

\[
E_{\text{per completion}} =
\frac{H_{\text{human}} \times 60}{N_{\text{completed journeys}}}
\]

Trong đó \(H_{\text{human}}\) là tổng giờ công của con người. Đơn vị của \(E\) là phút công trên mỗi hành trình hoàn tất.

Không dùng cùng một mẫu số cho mọi câu hỏi:

- Cost per attempt cho biết trung bình mỗi lần yêu cầu tiêu thụ bao nhiêu.
- Cost per completed journey cho biết cần bao nhiêu chi phí để tạo một kết quả thành công, bao gồm cả chi phí các attempt thất bại nếu nằm trong cùng kỳ/phạm vi.
- Cost per service onboarded có thể bao gồm nhiều journey như repository, environment, pipeline và access.
- Monthly run cost per active service đo chi phí duy trì service sau onboarding.
- Human minutes per completion đo công sức thủ công cần để tạo một kết quả.

Nếu chỉ chia chi phí cho số journey thành công mà bỏ các lần thất bại, chi phí phục vụ sẽ bị đánh giá thấp. Ngược lại, nếu gộp chi phí chạy service hàng tháng vào chi phí onboarding, khó so sánh hiệu quả của bước tạo service.

## Liên kết cost event với journey

Muốn đo được chi phí theo journey, IDP cần tạo context xuyên suốt các adapter và hệ thống billing/observability.

Một context có thể gồm:

- journeyId: định danh hành trình.
- operationId: định danh operation cụ thể.
- serviceId và ownerTeam.
- tenantId hoặc costCenter đã được xác minh.
- environment và region.
- adapter/provider.
- resourceId và resourceType.
- release/template/profile version.
- stage và timestamp.
- status, retryCount và failureCode.

Ví dụ event usage:

~~~json
{
  "eventType": "platform.resource.usage",
  "journeyId": "journey-20261201-0415",
  "operationId": "op-82d1",
  "serviceId": "svc-7f31",
  "ownerTeam": "team-commerce",
  "environment": "staging",
  "provider": "cloud-test",
  "resourceId": "db-01",
  "resourceType": "managed-database",
  "quantity": 2.5,
  "unit": "gb-hour",
  "observedAt": "2026-12-01T04:30:00Z"
}
~~~

Đây là event usage minh họa. Nó mô tả lượng sử dụng; đơn giá và số tiền thường được lấy từ billing data hoặc price catalog có version. Không đưa token, secret value, dữ liệu cá nhân hoặc payload nghiệp vụ vào cost event.

### Correlation qua nhiều adapter

Một journey tạo service có thể đi qua:

1. Catalog API tạo service record.
2. Source control adapter tạo repository.
3. CI adapter cấu hình pipeline.
4. Cloud adapter provision môi trường.
5. Secret adapter cấp lease/reference.
6. Observability adapter tạo dashboard hoặc alert.

Mỗi bước cần mang cùng journey ID và operation ID tương ứng. Resource được tạo cần lưu mapping với service, owner, environment và journey nguồn. Khi provider billing export chỉ có resource ID hoặc tag, mapping này giúp nối hóa đơn với journey.

Không phải mọi provider đều hỗ trợ tag đầy đủ hoặc ghi nhận chi phí theo request. Khi thiếu dữ liệu trực tiếp, dùng usage telemetry và allocation rule, đồng thời gắn confidence level hoặc estimated marker cho phần phân bổ.

## Chọn cost driver và quy tắc phân bổ

Cost driver là đại lượng dùng để phân bổ chi phí dùng chung. Một driver tốt có quan hệ nhân quả hợp lý với mức tiêu thụ và có thể đo lường nhất quán.

### Driver theo tài nguyên

- CPU-seconds hoặc vCPU-hours.
- Memory GB-hours.
- Storage GB-month.
- Network GB egress.
- Request/API call.
- Build/runner minutes.
- Pod-hours hoặc namespace-hours.
- Log bytes, trace spans hoặc metric samples.
- Secret operations hoặc certificate count.

### Driver theo công việc và hỗ trợ

- Số journey theo loại.
- Số operation hoặc retry.
- Ticket count có trọng số theo effort.
- Số lần approval và active review minutes.
- Recorded support minutes.
- Số service active hoặc số environment được quản lý.

### Ví dụ phân bổ chi phí control plane

Giả sử chi phí control plane trong tháng là 12.000 đơn vị tiền. Một tháng có 120.000 worker CPU-seconds được ghi nhận cho các team. Team A sử dụng 18.000 CPU-seconds.

\[
C_{\text{allocated,A}} =
12{,}000 \times \frac{18{,}000}{120{,}000}
= 1{,}800
\]

Team A nhận 1.800 đơn vị chi phí control plane theo driver CPU-seconds. Cách phân bổ này chỉ phù hợp nếu CPU-seconds phản ánh hợp lý mức sử dụng control plane. Nếu phần lớn chi phí là database hoặc network, nên dùng driver khác hoặc phân bổ thành nhiều pool chi phí.

### Không phân bổ hai lần

Một rủi ro phổ biến là cộng chi phí billing của resource vào direct cost rồi lại phân bổ toàn bộ chi phí cluster có chứa resource đó vào shared cost. Cần định nghĩa pool chi phí và quy tắc loại trừ:

- Nếu cloud billing đã ghi chi phí pod/node vào một pool cluster, không cộng cùng khoản đó lần nữa dưới resource direct cost.
- Nếu một managed service đã được tính vào hóa đơn riêng, không đưa lại vào shared platform pool.
- Nếu labor được ghi theo ticket, không cộng lại cùng thời gian qua timesheet khác.
- Nếu credit/discount đã được phản ánh trong billing export, không trừ thêm một lần nữa.

Mỗi cost line nên có source, period, allocation method và trạng thái actual/estimated. Đối chiếu tổng cost line với billing total giúp phát hiện missing hoặc duplicate allocation.

## Đo chi phí thất bại, retry và journey bỏ dở

Hành trình không hoàn tất vẫn tiêu thụ tài nguyên và công sức:

- Job chạy rồi timeout.
- Provider đã tạo resource nhưng IDP không nhận được response.
- Retry tạo thêm build hoặc resource.
- Developer nhập sai cấu hình và phải gửi lại request.
- Approval bị từ chối sau khi đã chạy một số bước.
- Resource được tạo nhưng không được sử dụng.
- Team bỏ dở onboarding và cần platform engineer hỗ trợ cleanup.

Nên phân biệt:

| Trạng thái journey | Có tính chi phí? | Cách xử lý |
| --- | --- | --- |
| COMPLETED | Có | Tính toàn bộ cost line trong phạm vi |
| FAILED | Có | Ghi cost đã tiêu thụ và failure reason |
| CANCELLED | Có thể có | Tính phần đã phát sinh trước khi hủy |
| ABANDONED | Có thể có | Tính usage và support đã phát sinh |
| RETRIED | Có | Liên kết attempt với journey gốc để tránh mất chi phí |
| DUPLICATED | Có | Đo phần resource/build dư và cleanup |
| BLOCKED | Có thể có | Phân biệt blocked trước khi tiêu thụ và sau khi chạy một phần |

Đừng loại mọi failed journey khỏi báo cáo cost per completion. Những lần thất bại là một phần của chi phí để tạo ra các kết quả thành công. Báo cáo có thể có cả cost per attempt và cost per completed journey để người đọc hiểu tác động của failure rate.

### Gắn retry với attempt

Một journey có thể có nhiều attempt. Cần giữ:

- journeyId ổn định qua các lần thử lại cùng mục tiêu.
- attemptId riêng cho từng lần chạy.
- operationId cho từng operation bất đồng bộ.
- parent/cause reference cho retry hoặc compensation.
- resource ID được tạo ở mỗi attempt.

Nếu một attempt thất bại nhưng resource vẫn được tạo ở provider, attempt tiếp theo phải tìm lại resource hoặc xác định resource cũ trước khi tạo mới. Nếu không, retry sẽ làm tăng cost và tạo resource mồ côi.

## Tính chi phí vận hành theo vòng đời

Một hành trình có thể tạo ra tài nguyên cần được theo dõi lâu dài. Để không trộn chi phí onboarding và run cost, có thể chia thành các mốc:

| Giai đoạn | Chi phí ví dụ | Đơn vị đo |
| --- | --- | --- |
| Request và validation | API, policy evaluation, queue | Cost/request |
| Provision | Worker, provider API, resource creation | Cost/resource created |
| Configure | CI setup, secret, network, observability | Cost/configuration |
| Verify | Smoke test, health check, test artifact | Cost/verification |
| Handover | Support, documentation, owner training | Human minutes/service |
| Operate | Compute, storage, network, monitoring | Cost/service-month |
| Maintain | Upgrade, patch, certificate renewal, incident | Cost/service-month và effort |
| Decommission | Cleanup, archive, delete, audit | Cost/decommission |

Có thể báo cáo cost per service trong 30/90 ngày đầu sau onboarding để phản ánh chi phí thực tế của một service mới. Khi đó phải định nghĩa rõ ngày bắt đầu, ngày kết thúc, cách xử lý service bị xóa sớm và chi phí shared được phân bổ.

### Cost-to-serve và cost-to-operate

- **Cost-to-serve:** chi phí để IDP nhận, xử lý và hoàn tất một request/journey.
- **Cost-to-operate:** chi phí duy trì workload và platform trong một khoảng thời gian.
- **Cost-to-maintain:** chi phí cập nhật, vá lỗi, hỗ trợ và xử lý sự cố trong vòng đời.

Ba số liệu này nên được hiển thị riêng và có thể tổng hợp thành total lifecycle cost khi phạm vi thời gian đã rõ.

## Công thức ví dụ cho một tháng phục vụ service onboarding

Giả sử trong tháng, IDP nhận 1.100 journey tạo service, trong đó 1.000 journey hoàn tất. Chi phí minh họa:

| Thành phần | Chi phí tháng | Cách ghi nhận |
| --- | ---: | --- |
| Tài nguyên trực tiếp và provider usage | 660 | Billing/resource mapping |
| Nền tảng dùng chung được phân bổ | 900 | CPU/job/runtime allocation |
| License và công cụ | 240 | Seat/usage allocation |
| Công sức platform operations | 32 giờ × 45 = 1.440 | Timesheet/effort record |
| Support và xử lý ngoại lệ | 18 giờ × 45 = 810 | Ticket/effort record |
| **Tổng** | **4.050** | |

Chi phí trên mỗi attempt:

\[
C_{\text{attempt}} = \frac{4{,}050}{1{,}100}
\approx 3.68
\]

Chi phí trên mỗi journey hoàn tất:

\[
C_{\text{completed}} = \frac{4{,}050}{1{,}000}
= 4.05
\]

Effort con người trên mỗi journey hoàn tất:

\[
E_{\text{completed}} =
\frac{(32+18)\times 60}{1{,}000}
= 3 \text{ phút}
\]

Các số tiền và đơn giá trong ví dụ chỉ để minh họa cách tính, không phải benchmark hay giá provider. Chi phí tháng bao gồm cả phần tài nguyên và công sức đã tiêu thụ bởi 100 journey không hoàn tất. Nếu báo cáo chỉ tính 1.000 journey thành công mà loại bỏ các lần thất bại, chi phí sẽ thấp hơn thực tế.

## Phân tích theo bước để tìm cost driver

Tổng chi phí trên mỗi journey cho biết kết quả chung; phân rã theo bước giúp tìm cơ hội cải tiến.

Ví dụ một journey tạo service:

| Bước | Tài nguyên/công cụ | Effort phát sinh | Dấu hiệu cần điều tra |
| --- | --- | --- | --- |
| Validate request | Control plane, policy engine | Hỗ trợ sửa input | Tỷ lệ validation failure cao |
| Create repository | Source control API | Xử lý permission/namespace | API retry hoặc branch policy lỗi |
| Configure pipeline | CI runner, license | Can thiệp workflow | Pipeline setup thất bại |
| Provision environment | Cloud/Kubernetes worker | Điều tra quota/network | Thời gian chờ và resource dư cao |
| Configure secret | Secret manager | Review access exception | Secret lease hoặc permission bị từ chối |
| Verify deployment | Build/test/observability | Debug, rerun | Smoke test flaky |
| Handover | Catalog/docs/support | Hướng dẫn developer | Nhiều ticket sau khi bàn giao |

Có thể tính cost per stage bằng cách gắn cost event với stage và attempt. Một stage có chi phí cao chưa chắc là nơi nên tối ưu trước; cần xem số lượng journey đi qua, tỷ lệ lỗi, tác động đến latency và mức độ quan trọng của guardrail.

### Pareto và phân đoạn

Phân tích theo:

- Golden Path/template version.
- Service type và runtime.
- Team/tenant/cost center.
- Environment và region.
- Provider/adapter.
- Journey outcome và failure reason.
- Mức độ tự động hóa.
- Số attempt và số lần human intervention.

Phân đoạn giúp nhận ra một template có cost thấp trung bình nhưng một loại workload cụ thể tạo ra phần lớn support effort. Tránh công bố dữ liệu cá nhân hoặc so sánh team khi chưa có ngữ cảnh về workload và độ phức tạp.

## Đo tỷ lệ tự động hóa và can thiệp thủ công

Tự động hóa không chỉ là số bước chạy trong pipeline. Cần đo xem journey có hoàn tất mà không cần người xử lý hay không.

Các chỉ số hữu ích:

- First-pass success rate: tỷ lệ hoàn tất ngay lần đầu.
- Human intervention rate: tỷ lệ journey cần ít nhất một lần can thiệp.
- Manual minutes per journey: số phút con người trên mỗi journey.
- Retry rate: số lần retry trên mỗi journey.
- Exception rate: tỷ lệ phải đi qua luồng ngoại lệ.
- Self-service completion rate: tỷ lệ developer tự hoàn tất mục tiêu.
- Support tickets per 100 journeys.
- Cleanup intervention rate: tỷ lệ resource cần dọn thủ công.

Một journey có thể tự động 90% các bước nhưng vẫn cần một approval thủ công ở cuối. Điều đó không nhất thiết là vấn đề nếu approval là guardrail bắt buộc. Cần phân biệt can thiệp có giá trị (security review, production approval) với toil có thể loại bỏ (sửa tag sai, chạy lại lệnh giống nhau).

## Tối ưu chi phí mà không làm giảm chất lượng

Sau khi có dữ liệu, chọn biện pháp theo cost driver:

### Giảm tài nguyên lãng phí

- Dùng profile mặc định phù hợp và cho phép tăng capacity theo nhu cầu.
- Tự động dừng preview environment hết TTL.
- Giảm build artifact và cache trùng lặp.
- Right-size worker pool theo concurrency thực tế.
- Chọn storage/retention phù hợp với mục đích.
- Theo dõi network egress và cross-region traffic.

### Giảm retry và failure

- Validate input trước khi gọi provider.
- Dùng idempotency key và tra cứu trạng thái sau timeout.
- Cải thiện mapping lỗi và hướng dẫn khắc phục.
- Tôn trọng rate limit, backoff và circuit breaker.
- Thêm preflight cho quota, permission và dependency.
- Dùng contract test để phát hiện thay đổi API sớm.

### Giảm effort của con người

- Tự động hóa bước lặp lại trong Golden Path.
- Cải thiện thông báo lỗi để developer tự sửa được.
- Tạo runbook và diagnostic link có correlation ID.
- Chuẩn hóa approval theo rủi ro và bỏ các review không cần thiết.
- Tự động cleanup resource có ownership rõ.
- Cung cấp template và profile được hỗ trợ thay vì để mỗi team tự cấu hình.

### Tăng hiệu quả của dịch vụ dùng chung

- Chia sẻ worker hoặc cache khi isolation policy cho phép.
- Đặt quota và concurrency limit để tránh overprovision.
- Phân bổ capacity theo demand pattern.
- Chọn retention cho log/trace theo data class và nhu cầu vận hành.
- Loại bỏ service/adapter cũ sau migration.

Mỗi thay đổi cần đo trước và sau theo cùng một định nghĩa journey, cùng cost driver và cùng guardrail. Nếu cost giảm vì bỏ mất telemetry hoặc chuyển support sang team khác, đó không phải cải thiện tổng thể.

## Showback, chargeback và quyền sở hữu chi phí

Showback hiển thị chi phí cho team/service owner để họ hiểu mức tiêu thụ. Chargeback phân bổ hoặc thu hồi chi phí theo quy tắc tài chính của tổ chức. IDP có thể bắt đầu bằng showback khi dữ liệu chưa đủ chính xác, sau đó chuyển sang chargeback khi ownership, allocation và reconciliation đã ổn định.

Một mô hình trách nhiệm:

| Vai trò | Trách nhiệm |
| --- | --- |
| Platform team | Chi phí control plane, adapter, shared worker và tooling nền tảng |
| Service owner | Chi phí resource gắn với service và environment |
| Team lead | Xem cost trend, budget và hành vi sử dụng |
| FinOps/Finance | Định nghĩa cost source, rate, allocation và reconciliation |
| Operations/SRE | Đo effort, incident, toil và capacity |
| Security | Đảm bảo cost optimization không bỏ qua policy và bảo vệ |

Không gán chi phí shared cho team chỉ dựa trên owner tag nếu resource không thực sự phục vụ team đó. Cần có rule rõ, version hóa allocation method và quy trình giải quyết dispute.

## Chất lượng dữ liệu và độ tin cậy của phép đo

Cost model chỉ đáng tin khi dữ liệu usage, billing và labor có thể liên kết. Các vấn đề thường gặp:

- Billing export đến trễ so với usage event.
- Provider không gắn tag cho mọi resource.
- Resource được đổi owner hoặc chuyển project.
- Shared capacity có phần idle lớn.
- Một journey tạo nhiều resource qua nhiều account.
- Labor log thiếu hoặc nhập sau nhiều ngày.
- Retry tạo duplicate event.
- Currency, tax, credit hoặc discount được xử lý khác nhau.

Nên:

- Ghi timestamp, source và period cho mỗi cost line.
- Lưu provider resource ID và mapping history.
- Có allocation version và confidence level.
- Reconcile tổng cost với billing export.
- Đánh dấu estimated cost khi chưa có invoice final.
- Giữ unallocated cost riêng cho đến khi có driver.
- Phát hiện duplicate và missing usage event.
- Không dùng dữ liệu cost chưa hoàn tất để kết luận xu hướng ngắn hạn.

### Actual, estimated và allocated

| Nhãn | Ý nghĩa |
| --- | --- |
| Actual | Số tiền hoặc usage lấy từ nguồn billing đã xác nhận |
| Estimated | Ước tính từ usage và price catalog |
| Allocated | Chi phí shared được phân bổ theo driver |
| Unallocated | Chưa thể gán cho journey/team một cách đáng tin cậy |
| Amortized | Chi phí cam kết hoặc tài sản được phân bổ theo thời gian |

Dashboard cần hiển thị nhãn này để người dùng hiểu mức độ chắc chắn. Một số cost data có thể thay đổi sau khi provider điều chỉnh credit hoặc invoice.

## Dashboard chi phí và effort theo journey

Một dashboard hữu ích có thể gồm:

1. Tổng chi phí theo tháng và theo loại journey.
2. Cost per attempt và cost per completed journey.
3. Tỷ lệ hoàn tất lần đầu và failure cost.
4. Direct/shared/tools/labor cost breakdown.
5. Human minutes per completion và intervention rate.
6. Cost per stage và top failure reason.
7. Chi phí theo team, service type, template version và environment.
8. Idle/unallocated capacity và quota consumption.
9. Orphan resource và cleanup cost.
10. Actual/estimated/allocated data freshness.

Không chỉ hiển thị một con số trung bình. Cần phân bố P50/P90 hoặc percentile theo journey type vì một số journey đặc biệt có thể tiêu tốn effort lớn. Hiển thị sample count và time window để tránh so sánh nhóm nhỏ với nhóm lớn.

## Ví dụ end-to-end: đo chi phí tạo service từ Golden Path

Một developer tạo service order-api. IDP tạo journey record và correlation ID. Các adapter phát usage event khi chạy:

1. Control plane validate request và ghi compute time.
2. Source control adapter tạo repository và lưu provider resource ID.
3. CI adapter cấu hình pipeline và ghi runner minutes.
4. Cloud adapter provision development environment và lưu resource usage.
5. Secret adapter cấp lease; chỉ ghi secret reference và operation metadata.
6. Observability adapter tạo dashboard và alert.
7. Service được xác minh, catalog chuyển sang READY.
8. Nếu một bước lỗi, IDP ghi attempt, failure reason, resource đã tạo và effort support.
9. Billing export được đối chiếu với resource mapping; shared platform cost được phân bổ theo worker/runtime driver.
10. Dashboard tính cost per attempt, cost per completed service và human minutes.

~~~mermaid
flowchart TD
    A[Developer starts journey] --> B[Create journey and correlation ID]
    B --> C[Validate and authorize]
    C --> D[Create repository]
    D --> E[Configure CI pipeline]
    E --> F[Provision environment]
    F --> G[Issue secret reference]
    G --> H[Verify service]
    H --> I[Mark journey complete]
    C --> J[Record usage and labor events]
    D --> J
    E --> J
    F --> J
    G --> J
    H --> J
    J --> K[Join billing, usage and effort data]
    K --> L[Cost and operational effort per journey]
~~~

Nếu journey thất bại sau khi repository và environment đã được tạo, chi phí các bước trước vẫn phải được tính. Resource có thể được giữ lại để retry hoặc cleanup theo lifecycle; lựa chọn này cũng ảnh hưởng cost. Dashboard cần chỉ ra journey nào hoàn tất, journey nào thất bại và phần cost phát sinh ở từng trạng thái.

## Các lỗi đo lường thường gặp

- **Chia tổng cloud bill cho số service:** không phản ánh mức sử dụng khác nhau và chi phí nhân sự.
- **Chỉ tính chi phí resource trực tiếp:** bỏ qua control plane, shared services và license.
- **Bỏ qua labor:** workflow có vẻ rẻ nhưng platform team phải can thiệp thường xuyên.
- **Gộp elapsed time với effort:** thời gian chờ provider bị tính nhầm thành giờ công.
- **Loại failed journey khỏi mẫu số và chi phí:** che giấu cost của retry và rework.
- **Không phân biệt attempt với journey:** retry bị tính thành nhiều kết quả độc lập.
- **Phân bổ shared cost tùy ý:** team không thể giải thích hoặc kiểm chứng số liệu.
- **Double count cluster/billing:** một khoản chi phí xuất hiện trong nhiều pool.
- **Không tính idle capacity:** tổng allocated cost không reconcile với hóa đơn.
- **Không ghi resource mapping:** không thể nối billing với service hoặc journey.
- **Dùng price list thay billing actual:** bỏ qua discount, commitment và charge thực tế.
- **Không tách onboarding và run cost:** khó tìm bước cần tối ưu.
- **Tối ưu chi phí bằng cách giảm guardrail:** tăng rủi ro bảo mật và độ tin cậy.
- **Chỉ theo dõi trung bình:** che khuất nhóm journey có chi phí hoặc effort rất cao.
- **Không hiển thị độ tin cậy dữ liệu:** estimated và actual bị hiểu như nhau.

## Lộ trình triển khai

1. **Chọn journey ưu tiên:** bắt đầu với tạo service hoặc cấp môi trường có volume đủ lớn.
2. **Định nghĩa boundary:** trigger, terminal state, time window, attempt và population.
3. **Tạo journey/operation correlation:** truyền context qua control plane và adapter.
4. **Chuẩn hóa resource metadata:** service ID, owner, environment, provider ID và cost center.
5. **Thu usage và billing data:** lấy provider billing export, resource usage và shared platform telemetry.
6. **Định nghĩa allocation driver:** CPU/job time, GB-month, build minutes, request hoặc support effort.
7. **Ghi nhận human effort:** tích hợp ticket/time tracking hoặc sampling có phương pháp.
8. **Phân loại trạng thái:** completed, failed, cancelled, abandoned, retried và blocked.
9. **Reconcile:** kiểm tra cost total, duplicate, missing mapping và unallocated amount.
10. **Tạo dashboard showback:** cost breakdown, effort, success rate và confidence.
11. **Chọn một cost driver để cải tiến:** ví dụ retry, support ticket hoặc idle resource.
12. **Đo lại sau cải tiến:** dùng cùng định nghĩa và guardrail để so sánh.

Nên bắt đầu bằng showback để các team hiểu chi phí trước khi áp dụng chargeback. Khi dữ liệu và allocation được kiểm chứng qua nhiều kỳ, Finance và platform owner có thể thống nhất cách phân bổ chính thức.

## Checklist đánh giá cost-to-serve

1. Journey có trigger, terminal state, owner và time window rõ ràng không?
2. Có phân biệt journey, attempt và operation không?
3. Có tách onboarding cost, run cost và maintenance cost không?
4. Direct resource có provider ID, service ID, owner và environment mapping không?
5. Shared service có cost driver được giải thích và version hóa không?
6. Có tính fixed cost, idle capacity, commitment và unallocated cost không?
7. Có đối chiếu tổng cost line với billing export không?
8. Có tránh double count giữa billing, cluster allocation và tooling không?
9. Có đo license, provider usage, storage, network và build minutes không?
10. Có ghi human active effort riêng với elapsed waiting time không?
11. Có tính support, approval, incident, retry, cleanup và rework không?
12. Có giữ chi phí của failed/cancelled/abandoned journey trong báo cáo không?
13. Có correlation ID xuyên adapter và resource lifecycle không?
14. Có phân biệt actual, estimated, allocated, amortized và unallocated không?
15. Có cost per attempt và cost per completed journey không?
16. Có human minutes per completion và intervention rate không?
17. Có phân đoạn theo template, team, service type, provider và environment không?
18. Có theo dõi orphan resource, idle capacity và cleanup failure không?
19. Có đảm bảo tối ưu chi phí vẫn đáp ứng SLO, security và compliance không?
20. Có owner chịu trách nhiệm cải thiện cost driver và đo lại kết quả không?

## Kết luận

Đo chi phí phục vụ một hành trình cần bắt đầu bằng ranh giới journey rõ ràng, sau đó liên kết resource usage, provider billing, shared platform cost, tooling và công sức con người bằng một context xuyên suốt. Cost per attempt và cost per completed journey cho biết hiệu quả tài chính; human minutes, intervention rate và toil cho biết mức độ tự động hóa thực sự; capacity và idle cost cho biết nền tảng đang sử dụng nguồn lực ra sao.

Một mô hình tốt tính cả journey thất bại, retry và cleanup; phân bổ chi phí dùng chung theo driver có thể giải thích; tách elapsed time khỏi active effort; và đối chiếu được với billing thực tế. Khi IDP đo được chi phí theo từng bước và từng nhóm service, đội platform có thể ưu tiên cải tiến Golden Path, giảm rework, right-size capacity và giảm toil mà vẫn giữ chất lượng, bảo mật và độ tin cậy của dịch vụ.
