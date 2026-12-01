# Đo thời gian tiếp nhận thành viên mới và tạo dịch vụ đầu tiên

Internal Developer Platform (IDP) được kỳ vọng giúp một lập trình viên mới tham gia tổ chức nhanh chóng hiểu cách làm việc, có đủ quyền truy cập và tạo được dịch vụ đầu tiên theo quy trình chuẩn. Tuy nhiên, việc cấp một tài khoản đăng nhập thành công chưa có nghĩa thành viên đã sẵn sàng phát triển. Họ còn cần tìm đúng team, được cấp quyền vào repository và môi trường, hiểu template, cấu hình pipeline, nhận secret hoặc dependency, triển khai workload và xác minh dịch vụ hoạt động.

Để biết IDP có cải thiện trải nghiệm đó hay không, platform team cần đo thời gian từ lúc thành viên bắt đầu onboarding đến những kết quả có thể kiểm chứng. **Time to first service** cần được định nghĩa theo các mốc rõ ràng: dịch vụ được khởi tạo, pipeline chạy thành công, workload đạt trạng thái Ready và ứng dụng thực hiện được một hành động có giá trị. Các mốc này không đồng nghĩa và cần được đo riêng.

Trong module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, phép đo onboarding kết nối service catalog, project template, identity and access, self-service API, golden paths, runtime platform và software delivery. Mục tiêu là tìm ra thời gian chờ, thao tác thủ công, điểm rơi trong hành trình và khác biệt giữa các nhóm, sau đó ưu tiên cải tiến có thể rút ngắn thời gian đạt giá trị mà vẫn giữ các yêu cầu bảo mật và độ tin cậy.

## Xác định hành trình onboarding

Onboarding là hành trình đưa một thành viên mới từ trạng thái chưa có đủ ngữ cảnh hoặc quyền truy cập đến trạng thái có thể đóng góp vào một service. Hành trình có thể bắt đầu trước ngày đầu tiên làm việc và kết thúc sau khi dịch vụ đầu tiên được triển khai.

Cần phân biệt ba khái niệm:

- **Member onboarding:** chuẩn bị danh tính, team membership, quyền truy cập, công cụ, tài liệu và môi trường làm việc.
- **First service creation:** khởi tạo service repository hoặc resource từ catalog/template.
- **First service value:** service được triển khai, đạt trạng thái sẵn sàng và thực hiện được một hành động kiểm chứng theo mục tiêu của workload.

Nếu chỉ đo từ lần đăng nhập đầu tiên đến lúc tạo repository, platform có thể báo onboarding rất nhanh dù thành viên vẫn phải chờ quyền production, pipeline hoặc database trong nhiều ngày. Ngược lại, nếu dùng mốc production traffic cho mọi service, metric có thể bị kéo dài bởi lịch phát hành hoặc approval ngoài phạm vi onboarding.

### Mô hình các giai đoạn

Một hành trình phổ biến gồm:

1. **Invitation and identity:** thành viên nhận lời mời, kích hoạt tài khoản và xác thực.
2. **Team context:** được gắn vào team, service domain và người hướng dẫn.
3. **Access readiness:** có quyền vào source control, issue tracker, artifact registry, CI/CD và môi trường phù hợp.
4. **Developer setup:** cài công cụ, CLI, SDK, certificate và cấu hình local.
5. **Discover a path:** tìm service catalog, golden path, template và tài liệu đúng.
6. **Create first service:** khai báo owner, tên service, runtime, dependency và tạo repository.
7. **Build and validate:** pipeline cài dependency, chạy test, scan và build artifact.
8. **Provision dependencies:** cấp database, queue, secret, DNS, certificate hoặc network binding.
9. **Deploy first workload:** triển khai vào môi trường được phép.
10. **Verify readiness:** health check, smoke test và endpoint được xác nhận.
11. **First useful action:** thành viên hoặc hệ thống kiểm thử thực hiện thành công hành động đại diện cho giá trị của service.

Không phải mọi team đều cần mọi bước. Một service documentation-only có thể không cần runtime; một API có thể cần database và network approval. Journey definition nên dựa trên service type và golden path được chọn.

~~~mermaid
flowchart TD
    A["Member invited"] --> B["Identity activated"]
    B --> C["Team and access ready"]
    C --> D["Developer environment ready"]
    D --> E["Find catalog and golden path"]
    E --> F["Create first service"]
    F --> G["Build and validate"]
    G --> H["Provision dependencies"]
    H --> I["Deploy workload"]
    I --> J["Readiness and smoke checks"]
    J --> K["First useful service action"]
~~~

## Chọn điểm bắt đầu và kết thúc

Một chỉ số thời gian chỉ có ý nghĩa khi mọi người đo cùng một khoảng. Cần định nghĩa event bắt đầu, event kết thúc, điều kiện hợp lệ và trường hợp bị loại.

### Các mốc bắt đầu có thể dùng

| Mốc | Ý nghĩa | Khi phù hợp |
|---|---|---|
| Invitation sent | Tổ chức bắt đầu quy trình tiếp nhận | Đo toàn bộ quy trình HR/IT và platform |
| Invitation accepted | Thành viên chủ động chấp nhận lời mời | Đo từ lúc thành viên tham gia |
| First authenticated login | Thành viên đăng nhập thành công lần đầu | Đo trải nghiệm từ góc nhìn người dùng |
| Team assignment completed | Thành viên đã được gán team và manager | Đo thời gian sau khi tổ chức đã xác định ownership |
| Onboarding task started | Thành viên bắt đầu checklist hoặc journey | Đo một quy trình có thể điều khiển trong IDP |

Không có mốc bắt đầu duy nhất phù hợp mọi câu hỏi. Nếu muốn đánh giá cả quy trình cấp tài khoản, dùng invitation sent. Nếu muốn đo trải nghiệm developer sau khi có tài khoản, dùng first authenticated login hoặc onboarding task started. Dashboard cần ghi rõ metric nào đang dùng mốc nào.

### Các mốc kết thúc cần tách riêng

| Mốc | Điều kiện | Điều metric thể hiện |
|---|---|---|
| Access ready | Các quyền bắt buộc đã được cấp và xác minh | Thành viên có thể truy cập công cụ |
| First repository created | Repository đầu tiên tồn tại và có owner | Đã bắt đầu tạo service |
| First build passed | Pipeline hoàn thành build/test bắt buộc | Có thể tạo artifact hợp lệ |
| First deployment succeeded | Deployment được runtime chấp nhận và rollout hoàn tất | Service đã được triển khai |
| Service Ready | Readiness condition đạt theo contract | Workload có thể nhận traffic hoặc request |
| First useful action | Smoke test hoặc hành động nghiệp vụ đại diện thành công | Service đã tạo ra giá trị kiểm chứng được |

Đối với metric chính, nên chọn một mốc kết thúc phản ánh giá trị mà platform cam kết. Ví dụ với golden path tạo HTTP service, có thể định nghĩa First Service Ready là workload đạt Ready và smoke test truy cập endpoint thành công. Mốc first useful action vẫn được theo dõi riêng nếu service cần một bước nghiệp vụ cụ thể.

### Không gộp các metric khác nhau

Nên đặt tên metric thể hiện rõ điểm bắt đầu và kết thúc:

- Invitation-to-access-ready.
- First-login-to-first-repository.
- Onboarding-start-to-first-build.
- Onboarding-start-to-first-deployment.
- Onboarding-start-to-first-service-ready.
- First-service-ready-to-first-useful-action.

Không nên dùng tên chung như onboarding time nếu không nói rõ boundary. Hai dashboard có cùng tên nhưng khác mốc sẽ tạo ra so sánh sai.

## Định nghĩa Time to First Service

Time to First Service (TTFS) là khoảng thời gian từ mốc bắt đầu onboarding được chọn đến khi thành viên đạt một trạng thái service được định nghĩa trước. Có thể triển khai nhiều phiên bản:

- **TTFS-Created:** từ onboarding start đến khi repository/resource đầu tiên được tạo.
- **TTFS-Built:** từ onboarding start đến khi build đầu tiên thành công.
- **TTFS-Deployed:** từ onboarding start đến deployment đầu tiên thành công.
- **TTFS-Ready:** từ onboarding start đến service Ready và qua health/smoke check.
- **TTFS-Value:** từ onboarding start đến hành động hữu ích đầu tiên được xác minh.

TTFS-Ready hoặc TTFS-Value thường phản ánh trải nghiệm end-to-end tốt hơn TTFS-Created. Tuy nhiên, không nên loại bỏ các mốc sớm vì chúng giúp tìm bottleneck trong hành trình.

Một định nghĩa có thể được ghi thành metric contract:

~~~yaml
metric:
  id: onboarding.time_to_first_service_ready
  version: 1
  start:
    event: member.onboarding_started
    timestamp: occurredAt
  end:
    event: service.first_ready_verified
    timestamp: occurredAt
  population:
    memberType: human
    employmentState: active
    journeyType: new-developer
  unit: minutes
  aggregation:
    percentiles: [p50, p75, p90]
  incompleteJourney:
    treatment: report-separately
  owner: developer-experience
~~~

Đây là ví dụ định nghĩa. Tổ chức cần xác định rõ event source, population, timezone, quy tắc deduplication và version. Metric contract nên được quản lý như một sản phẩm dữ liệu để dashboard, alert và báo cáo dùng cùng một semantics.

## Tách thời gian tổng, thời gian xử lý và thời gian chờ

Thời gian từ start đến end là elapsed time. Nó gồm thời gian thành viên thực hiện thao tác, hệ thống xử lý, chờ approval và chờ dependency. Nếu chỉ xem tổng thời gian, platform team khó biết nên cải thiện giao diện, automation hay quy trình của một nhóm khác.

Có thể phân rã:

\[
T_{elapsed} = T_{active} + T_{system} + T_{approval} + T_{external} + T_{blocked}
\]

Trong thực tế, một số bước chạy song song nên không thể cộng tất cả duration stage một cách trực tiếp. Công thức trên phù hợp khi các khoảng được phân loại không chồng lấn trên critical path. Với workflow song song, cần tính tổng elapsed theo đường găng và báo thêm duration theo stage.

### Các loại thời gian

| Loại | Mô tả | Ví dụ |
|---|---|---|
| Active human time | Thành viên thực sự thao tác hoặc xử lý | Điền manifest, sửa pipeline |
| System processing time | Platform hoặc provider đang xử lý | Provision database, build image |
| Approval wait | Chờ người có quyền duyệt | Chờ network/security approval |
| Access wait | Chờ cấp quyền hoặc đồng bộ identity | Chờ group membership |
| External dependency wait | Chờ hệ thống ngoài platform | Repository provisioning hoặc license |
| Blocked time | Hành trình dừng vì lỗi hoặc thiếu thông tin | Secret chưa có, owner chưa rõ |
| Idle/unknown time | Không có event đủ để xác định hoạt động | Thành viên không quay lại portal |

Không nên suy luận active human time chỉ từ thời gian giữa hai click. Người dùng có thể đang đọc tài liệu hoặc xử lý công việc ngoài portal. Nếu cần đo effort, nên dùng event tác vụ rõ ràng, checklist step hoặc khảo sát; ghi rõ đây là estimate.

### Phân tích critical path

Giả sử một journey có hai nhánh chạy song song: tạo repository mất 4 phút và provision database mất 18 phút. Sau đó pipeline build mất 6 phút. Tổng elapsed có thể là 24 phút, không phải 28 phút, nếu pipeline chỉ bắt đầu khi cả hai nhánh hoàn tất.

~~~mermaid
flowchart LR
    A["Create service"] --> B["Start parallel work"]
    B --> C["Create repository: 4m"]
    B --> D["Provision database: 18m"]
    C --> E["Build and deploy: 6m"]
    D --> E
    E --> F["Service Ready"]
~~~

Critical path giúp xác định bước đang quyết định tổng thời gian. Tối ưu repository creation từ 4 xuống 1 phút không làm TTFS giảm nếu database provisioning vẫn mất 18 phút và nằm trên đường găng.

## Thiết kế event instrumentation

Để đo journey, IDP cần phát event tại các điểm chuyển trạng thái quan trọng. Event nên được phát từ hệ thống có thẩm quyền xác nhận trạng thái, không chỉ từ giao diện người dùng.

Ví dụ:

| Event | Producer đáng tin cậy | Ý nghĩa |
|---|---|---|
| member.invited | Identity/onboarding service | Lời mời đã được gửi |
| member.invitation_accepted | Identity provider | Thành viên chấp nhận |
| member.first_login | Authentication service | Đăng nhập đầu tiên thành công |
| member.team_assigned | Directory/access service | Team assignment hoàn tất |
| access.grant_verified | Access controller | Quyền cần thiết đã được kiểm tra |
| developer.environment_ready | Developer environment service | Môi trường phát triển sẵn sàng |
| catalog.path_viewed | Portal analytics | Thành viên xem golden path |
| service.creation_requested | Self-service API | Yêu cầu tạo service được nhận |
| service.repository_created | Repository integration | Repository tồn tại |
| pipeline.first_success | CI/CD platform | Build/test đầu tiên thành công |
| dependency.ready | Resource controller | Dependency đã sẵn sàng |
| deployment.succeeded | Delivery controller | Deployment thành công |
| service.ready_verified | Runtime/health checker | Readiness và smoke test đạt |
| service.first_useful_action | Application telemetry/test | Hành động giá trị đầu tiên thành công |

Một số event như path_viewed chỉ phản ánh tương tác, không phải tiến độ hoàn tất. Không nên dùng event click để kết luận service đã sẵn sàng. Event kết thúc cần có bằng chứng từ runtime, pipeline hoặc application check.

### Event envelope

Một event có thể có cấu trúc:

~~~json
{
  "eventId": "evt-7a19",
  "eventName": "service.ready_verified",
  "schemaVersion": 1,
  "journeyId": "journey-204",
  "memberKey": "member-pseudo-82",
  "teamId": "team-commerce",
  "serviceId": "svc-orders-api",
  "occurredAt": "2026-12-01T03:14:25Z",
  "ingestedAt": "2026-12-01T03:14:27Z",
  "source": "runtime-health-controller",
  "correlationId": "corr-5d10",
  "outcome": "success",
  "attributes": {
    "environment": "development",
    "goldenPath": "http-service",
    "templateVersion": "4.2",
    "readinessCheck": "passed",
    "smokeTest": "passed"
  }
}
~~~

Các trường minh họa. Event schema cần quy định:

- Event name và schema version.
- Event ID duy nhất để deduplicate.
- Journey ID để nối các bước.
- Member key giả danh hoặc định danh được kiểm soát.
- Team, service và environment scope.
- Occurred time và ingestion time.
- Source system và correlation ID.
- Outcome, reason code và duration nếu có.
- Attributes đã được allowlist.

Không đưa access token, secret, source code, nội dung ticket hoặc dữ liệu cá nhân không cần thiết vào event. Team/member key phải có chính sách truy cập và retention.

### Event time và ingestion time

Occurred time là thời điểm sự kiện thực sự xảy ra theo clock của producer. Ingestion time là lúc hệ thống phân tích nhận event. Hai thời điểm khác nhau khi queue bị trễ hoặc producer offline.

Nếu tính journey duration bằng ingestion time, một event bị trễ 10 phút có thể làm metric tăng giả. Nên dùng occurred time đã chuẩn hóa, đồng thời theo dõi event lateness để phát hiện nguồn dữ liệu chậm. Đồng hồ hệ thống cần được đồng bộ; nếu clock skew lớn, thứ tự event có thể sai.

### Deduplication và event ordering

Một operation có thể phát event nhiều lần do retry, webhook hoặc consumer redelivery. Event ID, operation ID và idempotency key giúp loại trùng. Cần xác định event nào là state transition thực sự và event nào chỉ là progress update.

Không giả định event luôn đến đúng thứ tự. Ví dụ deployment.succeeded có thể được ingest trước dependency.ready do queue khác nhau. Journey processor cần dùng occurredAt, sequence/version hoặc đọc trạng thái authoritative khi cần reconcile.

## Theo dõi journey và correlation ID

Một thành viên có thể tạo nhiều service, retry cùng một operation hoặc bỏ dở rồi bắt đầu lại. Nếu chỉ nối event bằng member ID, nhiều journey sẽ bị trộn.

Nên phân biệt:

- **Member:** người đang onboarding.
- **Journey:** một lần thực hiện hành trình onboarding hoặc tạo service.
- **Attempt:** một lần thử một bước cụ thể.
- **Operation:** công việc kỹ thuật có thể chạy bất đồng bộ.
- **Service:** tài nguyên được tạo ra và có lifecycle riêng.

Một journey ID được tạo khi bắt đầu hành trình tạo service. Retry một operation giữ cùng operation ID hoặc attempt relationship theo contract; bắt đầu một service khác tạo journey mới. Điều này giúp tính tỷ lệ hoàn tất và thời gian theo đúng đơn vị.

Correlation ID nên đi qua portal, self-service API, orchestrator, adapter, CI/CD và runtime. Khi một bước mất nhiều thời gian, operator có thể tra cứu cùng correlation ID để xác định event nào đang chờ.

## Chỉ số cốt lõi

Không nên chỉ báo một con số TTFS. Một bộ metric cần giải thích được tốc độ, mức độ hoàn tất và chất lượng kết quả.

| Metric | Cách hiểu | Mục tiêu |
|---|---|---|
| Invitation-to-first-login | Từ lời mời đến đăng nhập đầu tiên | Phát hiện vướng mắc tài khoản |
| Time to access ready | Từ start đến quyền bắt buộc được xác minh | Đo identity/access setup |
| Time to first repository | Từ start đến repository đầu tiên | Đo khởi tạo service |
| Time to first build | Từ start đến build thành công đầu tiên | Đo template và CI path |
| Time to first deployment | Từ start đến deployment thành công | Đo delivery path |
| Time to first service ready | Từ start đến readiness/smoke test đạt | Đo kết quả end-to-end |
| Time to first useful action | Từ start đến hành động giá trị đầu tiên | Đo time-to-value |
| Journey completion rate | Journey đạt terminal success / journey đủ điều kiện | Đo khả năng hoàn tất |
| Drop-off rate | Journey bỏ dở tại từng stage | Tìm điểm rơi |
| Retry rate | Số lần thử lại trên mỗi journey/step | Tìm friction và lỗi |
| Manual intervention rate | Journey cần hỗ trợ thủ công | Đo mức self-service |
| Support touch rate | Journey có ticket/chat/support | Đo mức cần trợ giúp |
| First-week service success | Service đầu tiên vẫn hoạt động theo tiêu chí sau một tuần | Kiểm tra chất lượng onboarding |

Cần ghi rõ denominator và thời gian quan sát. Journey chưa hoàn tất không được âm thầm loại khỏi báo cáo nếu điều đó làm TTFS trông tốt hơn. Có thể báo riêng completed, in-progress, abandoned và censored journeys.

### Percentiles quan trọng hơn average

Thời gian onboarding thường có phân phối lệch: nhiều người hoàn tất nhanh, một số ít bị chặn nhiều ngày. Average dễ bị ảnh hưởng bởi outlier.

Nên báo:

- p50: trải nghiệm điển hình.
- p75: phần lớn thành viên đã hoàn tất trước mốc này.
- p90 hoặc p95: trải nghiệm của nhóm chậm.
- Minimum/maximum chỉ dùng để điều tra, không dùng làm mục tiêu duy nhất.

Ví dụ p50 TTFS-Ready là 3 giờ nhưng p90 là 4 ngày. Điều này cho thấy một nhóm đáng kể đang bị mắc ở approval hoặc quyền truy cập. Nếu chỉ xem average hoặc p50, platform team có thể bỏ qua vấn đề ở đuôi phân phối.

### Completion rate và thời gian phải đi cùng nhau

Một thay đổi có thể làm thời gian hoàn tất giảm vì chỉ những người dễ onboarding mới hoàn thành, trong khi người gặp khó khăn bỏ dở. Vì vậy luôn xem TTFS cùng completion rate, drop-off và support touch.

Ví dụ sau khi rút gọn checklist, p50 giảm 20%, nhưng completion rate giảm từ 90% xuống 72%. Đây không phải cải thiện tổng thể; có thể checklist mới bỏ sót bước cần thiết khiến người dùng dừng ở giai đoạn deploy.

## Định nghĩa cohort và denominator

Một cohort là nhóm thành viên bắt đầu onboarding trong một khoảng thời gian hoặc cùng điều kiện. Cohort giúp so sánh những người có cùng thời điểm bắt đầu và có đủ thời gian quan sát.

Các cohort hữu ích:

- Tuần/tháng gia nhập.
- Team hoặc business unit.
- Role: backend, frontend, data, platform.
- Kinh nghiệm với công nghệ hoặc tổ chức.
- Golden path/template được chọn.
- Runtime hoặc service type.
- Region và identity provider.
- Internal transfer so với new hire.
- Thành viên có mentor so với không có mentor.

Denominator phải gồm những người thực sự đủ điều kiện cho metric. Ví dụ, nếu đo first service trong 14 ngày, chỉ đưa vào cohort các thành viên đã bắt đầu onboarding ít nhất 14 ngày trước ngày báo cáo, hoặc dùng phương pháp xử lý censoring.

Không nên loại thành viên thất bại, nghỉ giữa chừng hoặc không hoạt động mà không nêu rõ. Các nhóm này phản ánh friction thực tế. Có thể tách:

- Completed: đã đạt mốc kết thúc.
- In progress: còn trong cửa sổ quan sát.
- Abandoned: đã quá hạn không có tiến triển theo rule.
- Censored: chưa đủ thời gian quan sát hoặc rời tổ chức vì lý do ngoài phạm vi.
- Excluded: không thuộc population metric theo định nghĩa công bố.

### Survival analysis cho journey chưa hoàn tất

Nếu nhiều thành viên chưa hoàn tất tại thời điểm báo cáo, chỉ tính median trên completed journeys sẽ thiên lệch về những người hoàn tất nhanh. Survival analysis có thể ước tính xác suất hoàn tất theo thời gian trong khi xử lý các quan sát chưa có kết quả cuối.

Một đường Kaplan-Meier có thể trả lời: sau 1 ngày, 3 ngày hoặc 1 tuần, tỷ lệ thành viên vẫn chưa đạt First Service Ready là bao nhiêu? Cần xác định censoring hợp lệ và không coi mọi journey bị bỏ dở là censored nếu họ thực sự abandon theo định nghĩa.

Với team nhỏ, sample size thấp làm percentile và survival curve biến động. Dashboard nên hiển thị số journey, khoảng thời gian và cảnh báo khi sample không đủ để kết luận.

## Phân tích bottleneck theo stage

TTFS tổng cho biết hành trình chậm; stage duration cho biết chậm ở đâu. Mỗi stage nên có start, end, outcome và owner.

Ví dụ:

| Stage | p50 | p90 | Tỷ lệ phải hỗ trợ | Hướng điều tra |
|---|---:|---:|---:|---|
| Identity activation | 8 phút | 2 giờ | 4% | Invitation, SSO, MFA |
| Team/access setup | 25 phút | 1,5 ngày | 22% | Group sync, approval |
| Developer setup | 35 phút | 4 giờ | 15% | Toolchain, certificate |
| Service creation | 4 phút | 12 phút | 2% | Template, catalog |
| First build | 7 phút | 45 phút | 9% | Dependency, runner, cache |
| Provision dependency | 18 phút | 3 giờ | 18% | Quota, provider, approval |
| First deployment | 12 phút | 2 giờ | 13% | Policy, rollout, environment |

Các con số minh họa. Không cộng p50 của từng stage để suy ra p50 tổng, vì các stage có thể chạy song song và phân phối thời gian khác nhau. Phải tính duration của từng journey rồi mới tổng hợp percentile.

### Dùng Pareto để ưu tiên

Có thể xếp hạng stage theo:

- Tổng thời gian chờ cộng dồn.
- Số journey bị ảnh hưởng.
- Tỷ lệ journey phải retry hoặc cần support.
- Mức độ ảnh hưởng đến critical path.
- Mức độ có thể kiểm soát bởi platform team.
- Rủi ro khi thay đổi quy trình.

Một stage mất 2 giờ nhưng chỉ ảnh hưởng 1% thành viên có thể ít ưu tiên hơn stage mất 30 phút và ảnh hưởng 80% cohort. Tuy nhiên, một lỗi hiếm nhưng chặn production hoặc vi phạm bảo mật vẫn có thể cần ưu tiên cao.

### Phân biệt bottleneck và symptom

Nếu first deployment chậm, nguyên nhân có thể nằm ở access, image build, quota, approval hoặc runtime capacity. Không nên mặc định deployment controller là nơi cần tối ưu chỉ vì event cuối xảy ra ở đó.

Dùng correlation ID và event timeline để truy ngược critical path. Kết hợp telemetry của hệ thống với feedback của developer để hiểu họ phải chờ ai hoặc tự sửa điều gì.

## Phân đoạn và so sánh công bằng

Không nên so sánh trực tiếp team có service đơn giản với team có database, network isolation và compliance approval bắt buộc. Phân đoạn giúp tìm chênh lệch có thể giải thích.

Có thể so sánh:

- Cùng service type và golden path.
- Cùng environment và security tier.
- Cùng identity/access model.
- Cùng giai đoạn platform release.
- New hire với internal transfer.
- Team có quyền self-service đầy đủ với team cần approval.
- Region/provider có latency tương tự.

Khi báo cáo leadership, cần nêu mix của cohort. Nếu tháng này có nhiều service đơn giản hơn, TTFS giảm có thể do thay đổi mix chứ không phải platform tốt hơn.

### Benchmark nội bộ

Mục tiêu nên bắt đầu từ baseline thực tế và mức độ cần thiết cho developer. Ví dụ:

- 90% thành viên có quyền truy cập cơ bản trong ngày đầu.
- p75 từ onboarding start đến repository dưới 30 phút.
- p75 đến first build dưới 2 giờ.
- p75 đến First Service Ready dưới 1 ngày làm việc cho golden path tiêu chuẩn.

Đây là ví dụ để thảo luận, không phải benchmark phổ quát. Target cần dựa trên service class, approval policy và mức độ phức tạp. Không nên đặt target ngắn đến mức tạo áp lực bỏ qua kiểm soát bảo mật.

## Phân biệt thời gian platform kiểm soát và thời gian ngoài platform

Một phần journey phụ thuộc HR, manager, identity provider, security team hoặc provider bên ngoài. Platform team vẫn nên đo các khoảng đó, nhưng cần phân loại ownership để tránh quy trách nhiệm sai.

| Khoảng thời gian | Owner có thể liên quan | Cách dùng |
|---|---|---|
| Chờ invitation/HR data | HR/manager | Phân tích upstream onboarding |
| Chờ team assignment | Manager/directory owner | Cải thiện ownership metadata |
| Chờ group sync | Identity team/platform integration | Tối ưu access automation |
| Chờ approval | Security/network/service owner | Review policy và SLA |
| Chờ provisioning | Platform/provider adapter | Tối ưu controller/provider |
| Chờ developer action | Developer experience | Cải thiện docs, template và feedback |
| Chờ first useful action | Service team/application | Xác định readiness contract |

Một dashboard tốt có thể hiển thị total elapsed cùng breakdown theo owner và controllability. Platform team không nên xóa thời gian approval khỏi TTFS tổng nếu thành viên thực sự phải chờ; nhưng cũng không nên gán toàn bộ thời gian đó thành platform processing time.

## Đo tác động của golden path và automation

Golden path, template và self-service API được thiết kế để giảm số quyết định lặp lại và thao tác thủ công. Để đánh giá tác động, cần so sánh trước/sau hoặc nhóm dùng path mới với nhóm tương đồng.

Các outcome có thể đo:

- TTFS-Ready p50/p75/p90.
- Completion rate trong 1 ngày, 3 ngày hoặc 1 tuần.
- Số bước thủ công mỗi journey.
- Số lần cần support.
- Số lần retry build/deploy.
- Tỷ lệ service phải sửa template sau khi tạo.
- Tỷ lệ service đạt security/quality gate ngay lần đầu.
- First-week service reliability.
- Developer satisfaction sau khi hoàn tất.

Không chỉ đo tốc độ. Nếu template tạo service nhanh nhưng thiếu observability, ownership hoặc security controls, platform đã giảm thời gian khởi tạo bằng cách chuyển chi phí sang giai đoạn sau.

### Thiết kế rollout và so sánh

Một cách đánh giá:

1. Chọn cohort đủ tương đồng về role, team và service type.
2. Đo baseline trước khi thay đổi golden path.
3. Rollout path mới theo team hoặc theo tỷ lệ người dùng.
4. Giữ nguyên định nghĩa event và metric qua hai nhóm.
5. So sánh TTFS percentiles, completion, support và quality outcomes.
6. Kiểm tra thay đổi về cohort mix, seasonality và policy.
7. Thu thập feedback định tính.
8. Mở rộng rollout nếu cải thiện có ý nghĩa và guardrails không xấu đi.

Nếu có thể, dùng randomized rollout hoặc phased rollout có nhóm so sánh. Nếu không, dùng matched cohorts và ghi rõ giới hạn causal inference. Một thay đổi diễn ra cùng lúc với việc tăng runner capacity có thể khiến TTFS giảm; không nên quy toàn bộ tác động cho template mới.

## Dashboard cho Developer Experience và Platform Team

Dashboard nên phục vụ hai câu hỏi: thành viên mới đạt giá trị nhanh đến đâu, và bước nào đang làm chậm hành trình?

### Dashboard leadership

- p50/p75/p90 TTFS-Ready và TTFS-Value.
- Completion rate theo cohort.
- Tỷ lệ đạt first build/deploy trong ngày đầu.
- Tỷ lệ journey cần manual intervention.
- So sánh theo team, role và service type.
- Trend theo tuần/tháng và sample size.

### Dashboard vận hành platform

- Stage duration và queue/wait time.
- Approval backlog và age.
- Access provisioning failures.
- Template creation errors.
- Build/deploy failure và retry.
- Dependency provisioning latency.
- Journey stuck/abandoned.
- Event freshness và missing event rate.
- Correlation ID để điều tra từng journey.

### Dashboard cho developer/team lead

- Checklist còn thiếu.
- Quyền nào đã được cấp/chưa xác minh.
- Service creation status.
- Pipeline và deployment progress.
- Dependency đang chờ.
- Owner/approver của bước bị chặn.
- Hướng dẫn xử lý lỗi và link tới runbook.

Dashboard không nên chỉ hiển thị thứ hạng team. So sánh không có ngữ cảnh có thể khuyến khích nhóm bỏ qua approval hoặc chọn service đơn giản để đạt chỉ số đẹp. Mục tiêu là tìm friction và cải thiện quy trình.

## Chất lượng dữ liệu và độ tin cậy của metric

Metric onboarding phụ thuộc vào nhiều hệ thống phát event. Dữ liệu thiếu hoặc sai có thể làm TTFS tốt giả tạo hoặc xấu giả tạo.

Các vấn đề cần kiểm tra:

- Event start không được phát cho một số loại thành viên.
- End event chỉ phát khi portal mở, không phản ánh runtime.
- Event bị duplicate do retry.
- Event đến trễ hoặc sai thứ tự.
- Timestamp dùng timezone không thống nhất.
- Một member có nhiều journey bị gộp nhầm.
- Internal transfer bị tính như new hire.
- Service bị xóa hoặc reset nhưng event cũ vẫn được tính hoàn tất.
- Bot hoặc automation bị tính như developer.
- Một event success không có bằng chứng health/smoke test.
- Journey bị bỏ dở bị loại khỏi denominator.

### Data quality metrics

Nên theo dõi:

| Chỉ số | Ý nghĩa |
|---|---|
| Event coverage | Tỷ lệ journey có đủ event bắt buộc |
| Event lateness | Độ trễ giữa occurredAt và ingestedAt |
| Duplicate rate | Tỷ lệ event bị trùng |
| Orphan event rate | Event không gắn được journey/member/service |
| Invalid transition rate | Event tạo ra state transition không hợp lệ |
| Unknown end-state rate | Journey không xác định được kết quả |
| Source availability | Tỷ lệ nguồn event hoạt động |
| Identity match rate | Tỷ lệ member được resolve đúng cohort |

Không nên công bố TTFS như số liệu đáng tin nếu event coverage thấp hoặc end event không có authoritative source. Dashboard cần hiển thị freshness, sample size và data quality status.

## Quyền riêng tư và sử dụng dữ liệu onboarding

Onboarding metrics liên quan đến hành vi cá nhân. Mục tiêu là cải thiện platform experience, không tạo bảng xếp hạng năng suất cá nhân.

Nên áp dụng:

- Chỉ thu thập event cần thiết để đo journey.
- Dùng member key giả danh trong analytics.
- Giới hạn quyền xem dữ liệu cấp cá nhân.
- Báo cáo leadership theo cohort/team khi sample đủ lớn.
- Đặt retention cho raw event và aggregate.
- Không thu thập nội dung source code, secret, terminal command hoặc nội dung trao đổi riêng.
- Công bố mục đích sử dụng metric cho developer.
- Không dùng thời gian hoàn tất đơn lẻ để đánh giá hiệu suất nhân sự.
- Cho phép kiểm tra và sửa metadata sai qua owner phù hợp.

Nếu cần điều tra một journey cụ thể, quyền truy cập raw timeline nên có lý do, audit và thời hạn. Dashboard aggregate thường đủ cho phân tích xu hướng.

## Ví dụ: đo onboarding của Team Commerce

Giả sử Team Commerce có 40 thành viên mới trong một cohort tháng. Journey bắt đầu tại first authenticated login và kết thúc ở First Service Ready: repository được tạo, build thành công, deployment hoàn tất và smoke test đạt.

Trong cửa sổ theo dõi 30 ngày tính từ ngày bắt đầu của từng journey:

- 36 thành viên đạt access ready.
- 34 thành viên tạo repository đầu tiên.
- 31 thành viên có build thành công.
- 28 thành viên đạt First Service Ready.
- 4 journey vẫn đang tiến hành.
- 8 journey đã quá hạn và được đánh dấu abandoned theo rule công bố.

Các tỷ lệ cần dùng denominator rõ:

- Access-ready rate: 36/40 = 90%.
- Repository creation rate: 34/40 = 85%.
- First-build rate: 31/40 = 77,5%.
- First-Service-Ready completion: 28/40 = 70%.

Không lấy 28/36 làm completion rate toàn cohort nếu metric định nghĩa population là 40 người bắt đầu. Có thể báo thêm 28/36 = 77,8% trong nhóm đã access-ready để phân tích conditional conversion, nhưng phải ghi rõ denominator.

Thời gian TTFS-Ready của 28 journey hoàn tất có p50 là 6,2 giờ, p75 là 1,4 ngày và p90 là 4,8 ngày. Stage breakdown cho thấy p90 access wait là 2,5 ngày, chủ yếu do group membership cần approval; database provisioning p90 là 2 giờ; build p90 là 40 phút.

Platform team nên ưu tiên điều tra group assignment và approval workflow vì chúng chi phối đuôi phân phối. Tự động hóa database provisioning có thể vẫn có giá trị, nhưng không phải bottleneck lớn nhất của cohort này.

Một cải tiến được thử nghiệm: đồng bộ team membership từ directory đã được phê duyệt và cho phép manager xác nhận access package ngay trong onboarding checklist. Cohort sau có p75 access-ready giảm từ 1,5 ngày xuống 3 giờ; p75 TTFS-Ready giảm từ 1,4 ngày xuống 9 giờ; completion rate trong cửa sổ 7 ngày tăng từ 70% lên 82%. Trước khi kết luận tác động, cần kiểm tra cohort mix, số lượng thành viên, thay đổi template và capacity của CI/runtime trong cùng giai đoạn.

## Những sai lầm thường gặp

- **Dùng first login làm kết quả onboarding:** thành viên có thể đăng nhập nhưng chưa có quyền làm việc.
- **Dùng repository created làm first service:** service có thể chưa build, deploy hoặc chạy được.
- **Không định nghĩa start/end boundary:** các team đo khoảng thời gian khác nhau.
- **Chỉ báo average:** che giấu nhóm thành viên bị chậm nhiều ngày.
- **Chỉ tính completed journeys:** làm metric đẹp giả tạo khi nhiều người bỏ dở.
- **Cộng duration của stage song song:** tổng thời gian bị tính cao hơn elapsed thực.
- **Coi mọi khoảng idle là active work:** ước lượng effort không chính xác.
- **Dùng event từ browser làm bằng chứng readiness:** click không chứng minh runtime hoạt động.
- **Không deduplicate event:** retry làm tăng số journey hoặc tạo mốc sai.
- **Gộp nhiều journey của một member:** lần tạo service thứ hai làm sai TTFS đầu tiên.
- **So sánh team không cùng service mix:** kết luận thiếu công bằng.
- **Chỉ tối ưu tốc độ:** vô tình bỏ qua security, quality và reliability.
- **Không đo manual intervention và support:** không thấy chi phí ẩn trong onboarding.
- **Không theo dõi event freshness:** dữ liệu đến trễ làm metric biến động.
- **Dùng metric cá nhân để xếp hạng developer:** tạo động cơ sai và xâm phạm quyền riêng tư.
- **Không có nhóm so sánh khi rollout:** khó quy tác động cho thay đổi của platform.

## Checklist đo thời gian onboarding và tạo dịch vụ đầu tiên

| Nhóm | Câu hỏi cần xác nhận |
|---|---|
| Journey | Có mô tả các stage từ invitation/login đến first useful action không? |
| Start boundary | Mốc bắt đầu là invitation, first login hay onboarding task? |
| End boundary | Phân biệt repository, build, deploy, Ready và first useful action chưa? |
| Metric contract | Có version, population, unit, aggregation và owner không? |
| Event source | Mỗi milestone có authoritative producer không? |
| Correlation | Có journey ID, operation ID và correlation ID xuyên hệ thống không? |
| Timing | Có occurredAt, ingestedAt và timezone semantics không? |
| Duration | Có tách active, system, approval, external wait và blocked time không? |
| Critical path | Có xử lý stage song song và xác định bottleneck không? |
| Completion | Có completed, in-progress, abandoned và censored states không? |
| Cohort | Có phân đoạn theo role, team, service type, golden path và environment không? |
| Statistics | Có p50/p75/p90, sample size và completion rate không? |
| Data quality | Có kiểm tra missing, duplicate, late và orphan events không? |
| Attribution | Có phân biệt platform-controlled và external wait không? |
| Impact | Có baseline, cohort comparison và quality guardrails không? |
| Privacy | Có pseudonymization, access control, retention và purpose limitation không? |
| Dashboard | Developer, platform operator và leadership có đúng góc nhìn cần thiết không? |
| Action | Mỗi bottleneck có owner, next action và cách đo lại sau cải tiến không? |

## Kết luận

Đo thời gian tiếp nhận thành viên mới và tạo dịch vụ đầu tiên giúp IDP đánh giá liệu developer có thể chuyển từ trạng thái mới gia nhập sang khả năng đóng góp thực tế nhanh đến đâu. Một metric có giá trị phải xác định start/end boundary, đo cả các milestone trung gian, phân biệt thời gian xử lý với thời gian chờ và theo dõi completion cùng percentile.

Đội platform engineering nên dùng event có nguồn xác thực, journey ID và correlation ID xuyên identity, catalog, template, CI/CD, adapter và runtime. Khi phân đoạn cohort công bằng, kiểm tra chất lượng dữ liệu và kết hợp TTFS với support, manual intervention, security và reliability outcomes, platform team có thể tìm đúng bottleneck, cải thiện golden paths và chứng minh tác động bằng dữ liệu có thể kiểm chứng.

