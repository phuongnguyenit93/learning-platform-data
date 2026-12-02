# Liên hệ sự cố với triển khai mã, cấu hình và thay đổi hạ tầng

Lúc 09:12, tỷ lệ tạo đơn hàng thất bại tăng từ 0,2% lên 11%. Trên lịch sử hệ thống có ba sự kiện gần nhau: lúc 08:55 ứng dụng triển khai bản phát hành mới, lúc 09:04 một feature flag được bật cho nhóm khách hàng đầu tiên, và lúc 09:09 cấu hình giới hạn kết nối database được thay đổi. Kỹ sư trực hỏi: **“Có phải deployment gây incident không?”**

Câu hỏi ấy là điểm khởi đầu hợp lý, nhưng chưa đủ. Một thay đổi có thể được đưa lên production mà chưa nhận lưu lượng; một cấu hình có thể chỉ có hiệu lực sau khi tiến trình reload; một lệnh hạ tầng có thể bắt đầu lúc 09:09 nhưng trạng thái thực tế chỉ chuyển lúc 09:15; một nhà cung cấp bên ngoài có thể suy giảm đồng thời. Ngay cả khi rollback giúp lỗi giảm, điều đó vẫn cần được diễn giải cẩn thận: hệ thống đã thay đổi nhiều điều cùng lúc hay còn tồn tại những yếu tố gây nhiễu?

Trong chương **Ứng phó thay đổi** của module **DEVOPS_INCIDENT_MANAGEMENT**, bài học này hướng dẫn cách nối dữ kiện của một incident với **triển khai mã nguồn, thay đổi cấu hình và thay đổi hạ tầng**. Mục tiêu là biết tìm dấu vết, hình thành và kiểm tra giả thuyết, lựa chọn giảm thiểu an toàn, xác nhận khôi phục, truyền thông trung thực, rồi chuyển kết quả điều tra thành phòng vệ tốt hơn. Phương pháp được đặt trong vòng đời phát hiện, phân SEV, Incident Command, điều tra, mitigation, phục hồi, postmortem không đổ lỗi, runbook và diễn tập.

> **Một thay đổi gần thời điểm sự cố là ứng viên cần kiểm tra, không tự động là nguyên nhân.** Khi phục hồi dịch vụ, hãy đồng thời xem xét hai điều: bằng chứng nào cho thấy thay đổi có liên quan và điều kiện an toàn nào cho phép hoàn tác hoặc giảm ảnh hưởng.

## 1. Kết quả học tập

Sau bài học, bạn có thể:

1. Phân biệt *change event*, *deployment*, *configuration activation*, *infrastructure reconciliation* và *incident impact start*.
2. Truy vết từ alert/SLI tới bản phát hành, commit, artifact, feature flag, config revision, IaC plan và hoạt động của nhà cung cấp liên quan.
3. Tái dựng timeline bằng các mốc **đã lên lịch – bắt đầu – hoàn thành – thực sự có hiệu lực – lần đầu người dùng chịu tác động**, có xét sai lệch đồng hồ.
4. So sánh bằng chứng giữa phiên bản/cụm/khách hàng trước và sau thay đổi, hiểu giới hạn của kết luận nhân quả.
5. Đánh giá rollback, revert cấu hình, tắt flag, traffic shift, roll-forward và những phương án giảm thiểu khác theo tính an toàn và khả năng kiểm chứng.
6. Phối hợp on-call, technical lead, Incident Commander, chủ dữ liệu, người quản lý thay đổi và communications lead mà không tạo thao tác chồng chéo.
7. Xác minh dịch vụ phục hồi bằng hành trình người dùng, SLI, dữ liệu và backlog thay vì chỉ đọc trạng thái “deployment succeeded”.
8. Viết bản ghi thay đổi–incident và action item sau sự cố để cải tiến release pipeline, observability, IaC, runbook và diễn tập.

## 2. Ba nhóm thay đổi và những cách chúng có thể ảnh hưởng dịch vụ

| Nhóm | Ví dụ | Dấu vết cần tìm | Tình huống gây incident thường gặp |
|---|---|---|---|
| **Triển khai mã (code deployment)** | Artifact mới, thư viện nâng phiên bản, schema migration, job nền mới, thay đổi API | Commit/PR, build ID, image digest, deploy ID, version đang chạy, rollout status, migration version | Lỗi logic, hành vi retry mới, thay đổi hợp đồng API, không tương thích dữ liệu |
| **Thay đổi cấu hình (configuration change)** | Timeout, connection pool, rate limit, feature flag, secret reference, routing rule, feature policy | Config revision, audit trail, người/phương thức thay đổi, giá trị trước/sau, phạm vi và thời điểm áp dụng | Timeout quá ngắn, giới hạn sai, bật tính năng ngoài phạm vi, giá trị chỉ tác động sau reload |
| **Thay đổi hạ tầng (infrastructure change)** | IaC apply, upgrade cluster, subnet, DNS, IAM, load balancer, autoscaler, database class | IaC commit/plan/apply, cloud audit, controller event, resource generation, trạng thái thực tế | Kết nối bị chặn, sai quyền, DNS chuyển nhầm đích, capacity sụt, dữ liệu chuyển vùng chưa nhất quán |

Ba nhóm có thể chồng nhau. Một release ứng dụng có thể bao gồm migration, thay đổi environment variable và thay đổi số replica; một lần áp dụng IaC có thể sửa chính sách IAM lẫn tham số database. Vì vậy, cần truy vết **đơn vị thay đổi thực sự có hiệu lực**, không chỉ dựa vào tên pipeline hoặc team phát hành.

### 2.1. Những cách thay đổi ảnh hưởng hệ thống

Một thay đổi có thể:

- **Trực tiếp làm hỏng chức năng:** phiên bản mới tính sai thuế hoặc trả lỗi cho giao dịch hợp lệ.
- **Làm lộ điểm yếu có sẵn:** tăng số kết nối khiến database chạm giới hạn đã thấp từ trước.
- **Khuếch đại sự cố bên ngoài:** retry mới làm phụ thuộc đang chậm bị quá tải thêm.
- **Chỉ ảnh hưởng một phân đoạn:** flag bật cho tenant, khu vực hoặc thiết bị cụ thể.
- **Đổi cách quan sát:** exporter, metric label hoặc dashboard thay đổi khiến số liệu có vẻ tăng/giảm dù hành trình người dùng không thay đổi tương ứng.
- **Tạo tác động trễ:** TTL, cron job, cache invalidation, token expiry, schema backfill hoặc queue replay khiến lỗi xuất hiện sau nhiều giờ.

Không có giả định “incident phải bắt đầu trong năm phút sau deployment”. **Cửa sổ thời gian đáng xem phụ thuộc cơ chế thay đổi** và đặc điểm hệ thống.

## 3. Phân biệt “đã thay đổi” với “đã có hiệu lực”

Một incident thường bị điều tra sai khi mọi người chỉ nhìn thời điểm CI/CD báo “success”. Cần tách các mốc:

| Mốc | Câu hỏi | Ví dụ |
|---|---|---|
| **Authored** | Ai hoặc quy trình nào tạo yêu cầu thay đổi? | PR chỉnh timeout được tạo hôm trước |
| **Reviewed/approved** | Những kiểm tra/ủy quyền nào đã hoàn tất? | Review và pipeline kiểm thử đạt |
| **Built** | Artifact thực tế chứa mã/cấu hình gì? | Image digest sha256… được build |
| **Deployed/applied** | Thao tác đưa bản mới tới môi trường đã thực hiện? | Rollout bắt đầu lúc 09:00 |
| **Reconciled/loaded** | Trạng thái runtime thực đã nhận thay đổi chưa? | Pod khởi động lại và đọc config mới lúc 09:07 |
| **Exposed** | Người dùng nào bắt đầu đi qua nhánh mới? | Flag bật cho 10% tenant từ 09:10 |
| **Impact start** | Khi nào triệu chứng đầu tiên có thể kiểm chứng xuất hiện? | Checkout lỗi tăng tại tenant được bật lúc 09:12 |
| **Detected/declared** | Khi nào đội biết và khai báo incident? | Alert 09:15, khai báo 09:18 |

Một thay đổi có thể **được triển khai nhưng không kích hoạt**, hoặc **được kích hoạt mà không cần triển khai** (dynamic flag). Bên cạnh đó, hệ thống điều phối có thể báo tài nguyên đã apply trong khi vẫn còn tiến trình chạy cấu hình cũ, cache cũ hoặc replica chưa nhận thay đổi.

### 3.1. Desired state khác observed state

Trong hệ thống declarative, Git hoặc IaC có thể mô tả trạng thái mong muốn. Controller liên tục cố đưa trạng thái thực về trạng thái ấy, nhưng việc hội tụ có thể thất bại hoặc chậm:

~~~text
Commit / IaC plan ──> Desired state ──> Controller / deployment
                                                |
                                                v
                                   Observed runtime state
                                                |
                                                v
                                     Actual user requests
~~~

Trong điều tra, cần thu cả **định nghĩa mong muốn**, **trạng thái mà controller báo**, **phiên bản/cấu hình thực tế từng instance**, và **số đo hành trình người dùng**. Chỉ nhìn commit đã merge hoặc trang pipeline xanh là chưa đủ.

### 3.2. Drift và thay đổi ngoài pipeline

*Configuration drift* là sự chênh lệch giữa trạng thái mong muốn/đã quản lý và trạng thái thực, có thể phát sinh do sửa tay, controller khác, quy tắc tự động hoặc cập nhật của nhà cung cấp.

Ví dụ, IaC nói database connection limit = 500 nhưng thực tế một người đã chỉnh về 200 trên console. Khi rollout mới làm tăng connection burst, incident xuất hiện. Nếu chỉ đọc Git, nhóm có thể bỏ qua điều kiện quan trọng này.

Đừng mặc định mọi thay đổi ngoài Git đều sai trái hay cố ý: cần xác định **nguồn thay đổi, quyền, lý do và quá trình ghi nhận**, rồi cải thiện khả năng truy vết và kiểm soát drift. Tập trung vào điều kiện hệ thống, không lập tức truy lỗi một cá nhân.

## 4. Mô hình nhân quả: thay đổi chỉ là một phần của chuỗi tác động

~~~mermaid
flowchart LR
    C["Mã/cấu hình/hạ tầng thay đổi"] --> A["Trạng thái runtime mới"]
    A --> M["Cơ chế kỹ thuật: timeout, lỗi logic, mất quyền, nghẽn tài nguyên"]
    E["Điều kiện nền: tải, phụ thuộc, dữ liệu, phiên bản cũ"] --> M
    M --> U["Hành trình người dùng suy giảm"]
    U --> I["Impact evidence: SLI, ticket, synthetic check"]
    G["Canary, guardrail, rollback, alert"] -. "Phòng ngừa / giới hạn / phát hiện" .-> U
    I --> R["Triage, Incident Command và giảm thiểu"]
    R --> V["Xác minh khôi phục và hậu quả dữ liệu"]
~~~

Cần phân biệt:

- **Trigger:** sự kiện làm hệ thống bắt đầu thể hiện lỗi, chẳng hạn bật flag hay đổi route.
- **Mechanism:** cách các thành phần tương tác gây lỗi, chẳng hạn timeout trước lúc provider phản hồi.
- **Contributing conditions:** điều kiện khiến lỗi dễ xảy ra hoặc lan rộng, như kiểm thử tải chưa đủ và thiếu canary.
- **Impact:** kết quả người dùng chịu, chẳng hạn không hoàn tất thanh toán và phải đối soát trạng thái.
- **Failed/missing defenses:** chốt kiểm soát thiếu hoặc không phát huy, chẳng hạn alert chỉ nhìn CPU.

Một báo cáo chỉ ghi “nguyên nhân: bản phát hành v42” không cho biết **vì sao v42 gây lỗi, ai bị ảnh hưởng và cần sửa lớp phòng vệ nào**.

## 5. Xây timeline thay đổi–incident đáng tin

Mốc thời gian là bằng chứng nền cho việc đặt giả thuyết nhưng cũng dễ bị hiểu sai.

### 5.1. Các nguồn cần đối chiếu

| Nguồn | Dữ kiện hữu ích | Giới hạn |
|---|---|---|
| **CI/CD** | Build, approval, deployment start/finish, artifact ID, stage, rollout target | “Succeeded” không chứng minh người dùng đã nhận bản mới |
| **Git/PR/release note** | Diff, người review, mục đích, test, revert commit | Commit chưa chắc được deploy; một image có thể chứa nhiều commit |
| **Feature flag/config service** | Revision, scope, rollout %, người/phương thức bật, timestamp effective | SDK cache/TTL khiến effective time lệch với lúc save |
| **Kubernetes/orchestrator** | Pod image digest, rollout generation, readiness, restart, events | Pod Ready chưa chứng minh nghiệp vụ thành công |
| **Cloud/IaC audit** | Resource policy, apply job, API caller, request ID, cấu hình trước/sau | API accepted không đồng nghĩa trạng thái đã hội tụ |
| **Observability** | SLI, log, trace, metric latency, alert, synthetic check | Độ trễ ingest, clock skew, sampling, thiếu traffic |
| **Support/customer** | Thời điểm, nhóm người dùng, triệu chứng thực | Một ticket có thể được gửi sau lúc lỗi bắt đầu khá lâu |
| **External provider** | Trạng thái dịch vụ, lỗi API, thay đổi endpoint/policy | Có thể không cung cấp chi tiết hoặc timestamp chính xác |

### 5.2. Ghi đúng timestamp và độ chắc chắn

Ưu tiên một chuẩn thời gian xuyên hệ thống (ví dụ ISO 8601 có múi giờ rõ) và ghi **sự kiện xảy ra** khác **lúc được nhận vào hệ thống log**. Nếu dịch vụ chạy nhiều vùng, cần đối chiếu timezone, NTP và clock skew trước khi nói deployment A xảy ra trước lỗi B.

Ví dụ:

~~~text
09:02:14+07:00  CI/CD reports rollout accepted
09:03:05+07:00  New pods begin serving traffic
09:04:10+07:00  Feature flag enabled for tenant group T
09:05:20+07:00  Client checkout timeout begins increasing
09:07:00+07:00  Metric collector ingests delayed event batch
09:08:32+07:00  First support ticket created
~~~

Nếu chỉ nhìn thời điểm log được ingest lúc 09:07, có thể kết luận sai lỗi bắt đầu sau ticket hoặc sau bước triển khai khác. Hãy giữ cả **event time** và **ingest time** khi cần.

### 5.3. Truy vết phiên bản hiện hành, không chỉ phiên bản được yêu cầu

Trong rollout, nhiều bản có thể cùng phục vụ. Cần đối chiếu mỗi yêu cầu với release version, image digest hoặc config revision nếu telemetry cho phép. Một image tag như “latest” có thể không đủ để tái dựng chính xác artifact. Sử dụng **digest bất biến** hoặc định danh build xác định khi thiết kế khả năng truy vết.

Người trực nên biết cách tra phiên bản thực đang chạy ở từng vùng, không dựa hoàn toàn vào tuyên bố “release v42 hoàn tất”.

## 6. Quy trình triage: từ tín hiệu tác động tới danh sách thay đổi liên quan

~~~mermaid
flowchart TD
    A["SLI xấu / người dùng báo lỗi"] --> B["Xác minh impact và dữ liệu đo"]
    B --> C["Chốt mốc impact start và phân đoạn"]
    C --> D["Thu thay đổi code/config/infra/flag quanh cửa sổ phù hợp"]
    D --> E["Liên kết phạm vi, activation time và cơ chế khả dĩ"]
    E --> F{"Có phương án giảm thiểu an toàn?"}
    F -- "Có" --> G["Đánh giá quyền, dữ liệu, tính đảo ngược và expected signal"]
    F -- "Chưa" --> H["Khoanh vùng tải/luồng, kiểm tra điều kiện an toàn, gọi SME"]
    H --> E
    G --> I["Thao tác theo Incident Command"]
    I --> J["Kiểm tra SLI, hành trình, dữ liệu, traffic sau thay đổi"]
    J --> K{"Tác động đã giảm và ổn định?"}
    K -- "Không" --> E
    K -- "Có" --> L["Restored theo phạm vi; bàn giao tồn đọng và postmortem"]
~~~

Quy trình chi tiết:

1. **Khóa phạm vi vấn đề:** hành trình nào hỏng, vùng/tenant/thiết bị nào bị ảnh hưởng, điều gì vẫn hoạt động, số liệu có đáng tin không.
2. **Xác định cửa sổ thời gian:** impact start ước lượng, thời điểm detected, các độ trễ có thể có.
3. **Liệt kê thay đổi có thể đã tiếp xúc với người dùng:** deployment, flag, cấu hình runtime, migration, IaC, secret rotation, autoscaling policy, provider dependency.
4. **Đối chiếu phạm vi:** thay đổi v42 chỉ tới vùng A nhưng lỗi xảy ra cả A và B? Có yếu tố chung không? Flag chỉ bật cho 10% nhưng tất cả người dùng lỗi? Cần xem lại giả thuyết.
5. **Đối chiếu cơ chế:** lỗi 403 sau IAM policy change hợp lý hơn “CPU cao”; lỗi timeout sau pool cap change cần kiểm tra connection wait và retry.
6. **Đánh giá biện pháp giảm thiểu:** stop rollout, tắt flag, revert config, rollback hoặc hạn chế tải theo rủi ro.
7. **Ghi bằng chứng trước/sau:** hạn chế thay đổi chồng chéo làm mất khả năng suy luận.
8. **Xác nhận người dùng đã phục hồi:** không coi rollback “success” là incident “resolved”.

### 6.1. Khi không có triển khai gần đây

Đừng kết luận “không thể là change-related incident”. Hãy kiểm tra thêm:

- Feature flag bật tự động theo lịch.
- Chứng chỉ, token, secret hết hạn hoặc được rotation.
- TTL của DNS/cache và config tự làm mới.
- Auto-scaling, rebalancing, rescheduling và controller reconciliation.
- Database schema migration, index rebuild, batch/backfill chạy trễ.
- Hạn mức/quota, tăng tải và thay đổi ở đối tác.
- Thay đổi ở hạ tầng dùng chung hoặc đội khác không có trong lịch triển khai của service.

Cũng có khả năng **không có thay đổi liên quan**: lỗi phần cứng, lưu lượng bất thường, hành vi phụ thuộc hoặc lỗi tồn tại từ lâu mới bộc lộ. Không nên ép mọi sự cố phải có “deployment culprit”.

## 7. Ưu tiên giả thuyết bằng thời gian, phạm vi và cơ chế

Một thay đổi đáng ưu tiên điều tra khi có:

1. **Temporal alignment:** thời điểm effective hợp lý với lúc tác động bắt đầu, có xét TTL, cache, batch và propagation.
2. **Scope alignment:** phân đoạn chịu tác động trùng với nơi nhận thay đổi.
3. **Mechanistic plausibility:** có con đường kỹ thuật hợp lý từ diff tới triệu chứng.
4. **Differential evidence:** nhóm/phiên bản chưa nhận thay đổi có kết quả khác trong điều kiện đủ so sánh.
5. **Intervention evidence:** khi dừng/hoàn tác có kiểm soát, chất lượng cải thiện theo tín hiệu mong đợi.
6. **Alternative hypotheses:** đã kiểm tra những tác nhân khác đáng tin và yếu tố cùng thay đổi.

| Bằng chứng | Ủng hộ giả thuyết đến mức nào? | Cần lưu ý |
|---|---|---|
| Lỗi xuất hiện vài phút sau deploy | Gợi ý ban đầu | Chỉ là tương quan |
| Lỗi chỉ có ở instance chạy version mới | Mạnh hơn nếu nhóm so sánh hợp lệ | Cân bằng tải và cohort có thể khác |
| Diff đổi timeout, trace chỉ ra timeout tại đúng chặng | Cơ chế phù hợp | Cần xác minh cấu hình runtime thật và mẫu ảnh hưởng |
| Sau revert flag, lỗi giảm trên nhóm nhận flag | Có sức nặng nếu không có thay đổi đồng thời | Có thể bị ảnh hưởng bởi cache hoặc biến thiên tải |
| Tái hiện lỗi ở môi trường đại diện bằng đúng revision và tải | Tăng độ tin cậy cơ chế | Môi trường thử không thể mô phỏng mọi trạng thái production |
| Cả bản cũ và mới cùng lỗi, provider status suy giảm | Làm yếu giả thuyết chỉ do code mới | Code mới vẫn có thể khuếch đại lỗi provider |

### 7.1. Tương quan không tự chứng minh nhân quả

Ví dụ: deploy kết thúc lúc 09:01, lỗi tăng lúc 09:05. Nhưng lúc 09:04 có thay đổi network policy. Tắt feature flag khiến lỗi giảm, trong khi tỷ lệ lỗi cũng đang tự giảm do provider phục hồi. Cần tách các can thiệp và kiểm tra dữ liệu.

Cách trình bày trung thực:

- **Đã quan sát:** “Tỷ lệ thất bại của nhóm nhận config revision 42 cao hơn nhóm revision 41 trong cùng cửa sổ.”
- **Giả thuyết:** “Revision 42 làm timeout quá sớm khi backend có đuôi độ trễ dài.”
- **Mức tin cậy:** “Trung bình; còn khả năng khác biệt tải giữa hai nhóm.”
- **Phép kiểm tra tiếp:** “So sánh latency distribution và thử config revert trên canary có giám sát.”

Nếu chưa có kết luận chắc chắn, **Incident Commander vẫn có thể chọn giảm thiểu an toàn** theo bằng chứng tác động và rủi ro của hành động, không đợi root cause.

## 8. Triển khai mã: kiểm tra đúng artifact, rollout và tương thích

### 8.1. Từ commit tới hành vi production

Một thay đổi code đi qua chuỗi:

~~~text
PR/commit -> build -> signed/versioned artifact -> deploy -> rollout
  -> routing/exposure -> request/job thực thi -> kết quả nghiệp vụ
~~~

Đội cần có liên kết giữa artifact, mã nguồn, pipeline, release, cấu hình đi kèm và môi trường thực. Một bản build có thể chứa nhiều commit; một commit có thể chưa vào bản chạy; image tag có thể bị gán lại nếu không quản lý bất biến.

Khi điều tra deployment, hỏi:

- **Phiên bản nào thực sự đang phục vụ mỗi phân đoạn?**
- **Đã thay đổi những gì ngoài code?** Chẳng hạn migration, configuration default, secret, scheduled job.
- **Ai được tiếp xúc?** Canary 1%, 10% hay 100%; region/tenant nào.
- **Có mixed-version state không?** Client, backend và dữ liệu có tương thích khi cùng tồn tại phiên bản cũ/mới?
- **Độ trễ xuất hiện lỗi có phù hợp?** Khi job nền chạy, cache hết hạn, traffic tăng hoặc dữ liệu mới được tạo.
- **Tín hiệu nào chứng minh rollback có ích?** Không chỉ số pod Ready.

### 8.2. Chiến lược rollout và tín hiệu đánh giá

| Chiến lược | Giá trị khi điều tra | Rủi ro cần chú ý |
|---|---|---|
| **Canary** | So sánh nhóm nhận bản mới với nhóm chưa nhận, giới hạn blast radius | Canary có thể không đại diện vùng/tải/tenant; metric tổng hợp che lỗi |
| **Rolling deployment** | Quan sát thay đổi theo tỷ lệ instance | Phiên bản cũ–mới đồng thời, trạng thái cache và session phức tạp |
| **Blue–green** | Có thể điều hướng lưu lượng giữa hai môi trường | Dữ liệu/sessions/phụ thuộc dùng chung có thể không tương thích khi chuyển lại |
| **Feature flag** | Tách thời điểm deploy và exposure; có khả năng tắt nhánh lỗi | SDK cache, dependency và side effects có thể khiến flag-off không hoàn tác hết |
| **Immutable artifact + release marker** | Truy vết chính xác cái đã chạy | Cần bảo đảm mọi component báo đúng version, không rò nhãn có cardinality quá cao |

### 8.3. Database migration là trường hợp đặc biệt

Rollback mã ứng dụng sau một migration **không chắc đảo ngược được dữ liệu**. Ví dụ schema mới thêm trường bắt buộc, đổi định dạng enum hoặc bắt đầu ghi dữ liệu phiên bản cũ không hiểu. Một số migration làm mất thông tin khi chuyển ngược.

Nên thiết kế **expand–migrate–contract** khi phù hợp:

1. Mở rộng schema theo cách tương thích.
2. Cho cả phiên bản cũ và mới cùng hoạt động ở giai đoạn chuyển tiếp.
3. Chuyển dữ liệu và quan sát tính đúng.
4. Chỉ thu hẹp/xóa cấu trúc cũ khi đã xác minh không còn phụ thuộc.

Trong incident, kiểm tra **phiên bản schema và dữ liệu thực**, không lấy “CI đã rollback” làm bảo đảm. Nếu không an toàn, cân nhắc flag-off, giảm tải, read-only hoặc roll-forward có kiểm soát.

### 8.4. Ứng dụng bất đồng bộ và độ trễ phát sinh lỗi

Mã mới có thể phát sinh bug nhưng chỉ lộ ra khi queue consumer được restart hoặc batch chạy sau nửa đêm. Hãy thu event của scheduler, job version, queue age, retry count, dead-letter queue (DLQ), consumer lag và schema payload. Một rollout có tỷ lệ lỗi HTTP bình thường vẫn có thể làm dữ liệu nghiệp vụ bị xử lý sai.

## 9. Cấu hình: thay đổi nhỏ có thể tác động lớn

Các thay đổi cấu hình thường được xem “ít rủi ro hơn code” nhưng có thể tác động rộng và tức thì.

| Loại config | Ví dụ lỗi | Dữ kiện cần kiểm tra |
|---|---|---|
| **Timeout/retry** | Timeout dưới đuôi latency, retry storm | Giá trị trước/sau, nơi áp dụng, độ trễ backend, attempts per transaction |
| **Connection pool** | Pool quá nhỏ hoặc quá lớn so với DB limit | Max pool, active/waiting connections, DB connections, thay đổi tải |
| **Rate limit** | Chặn khách hàng hợp lệ hoặc làm phụ thuộc quá tải | Rule, scope, exemption, 429/503 theo tenant |
| **Feature flag** | Bật chức năng mới cho nhóm không phù hợp | Targeting rule, flag revision, exposure events, cache TTL |
| **Cache/TTL** | Stale data, refresh stampede | TTL, invalidation, hit/miss, load tăng khi expire |
| **Routing/service discovery** | Chuyển sang endpoint sai hoặc backend chưa sẵn sàng | Active routes, endpoint health, DNS/TTL, region |
| **Secret/reference/permission** | Khởi động mới không lấy được secret | Secret version, quyền IAM, expiry/rotation, startup logs |
| **Business rule** | Đơn tính sai phí, chính sách không đúng | Rule version, cohort, sample giao dịch, số liệu đối soát |

### 9.1. Tại sao phải biết thứ tự ưu tiên của config?

Một dịch vụ có thể đọc cấu hình từ code defaults, file, biến môi trường, config service và flag SDK. Giá trị hiệu lực phụ thuộc thứ tự ghi đè, phiên bản, cache, vòng đời process.

Ví dụ file ghi timeout = 5s nhưng biến môi trường trong Pod ghi timeout = 1s. Sửa file lên 8s không đổi runtime nếu biến môi trường tiếp tục ưu tiên. Khi incident xảy ra, cần trả lời **giá trị hiệu lực cuối cùng tại instance nào**, không chỉ “file config hiện ghi gì”.

### 9.2. Thay đổi cấu hình nóng và propagation delay

Một thao tác save trong config console không đồng nghĩa mọi instance đã reload. Cần quan sát:

- Tên và revision của key/rule.
- Thời điểm cập nhật trên control plane và thời điểm runtime xác nhận revision.
- Targeting (region, tenant, percentage, environment).
- TTL/cache polling hoặc push notification thất bại.
- Instance giữ revision cũ và thời điểm tụt lại.
- Telemetry để tách cohort theo config revision nếu có thể.

Đây cũng là lý do **revert config** chưa chắc có hiệu quả tức thì. Nếu client SDK cache flag trong vài phút, cần chờ hoặc đánh giá cơ chế invalidation hợp lệ; đừng lặp thao tác bật/tắt vô tội vạ.

### 9.3. Quản lý bí mật và quyền truy cập

Không đưa giá trị secret/token thật vào incident chat hoặc postmortem. Để điều tra, thường chỉ cần **secret version ID, rotation time, service identity, quyền truy cập, loại lỗi và audit event**. Nếu nghi ngờ rò rỉ, phối hợp quy trình ứng phó an ninh; không công bố dữ liệu nhạy cảm để “chứng minh” một giả thuyết.

## 10. Hạ tầng: kiểm tra cả IaC và hành vi của control plane

Một thay đổi hạ tầng có thể xuất hiện từ IaC apply, thao tác console, controller tự động, autoscaler, upgrade của nhà cung cấp hoặc thay đổi phụ thuộc dùng chung.

### 10.1. Nhóm triệu chứng và thay đổi đáng xem

| Triệu chứng | Thay đổi hạ tầng có thể liên quan | Bằng chứng xác minh |
|---|---|---|
| **403/permission denied tăng** | IAM role, policy, service account, token rotation | Audit, effective permission, error từ dịch vụ bị tác động |
| **Timeout kết nối** | Security group, network policy, NAT, DNS, LB target | Route thực, DNS resolution, handshake, packet/network metrics |
| **502/503 tăng sau node rotation** | Hỏng readiness/draining, cấu hình ingress, thiếu capacity | Event rolling, endpoint health, drain timeline, request distribution |
| **DB latency tăng** | Instance class đổi, IOPS/quota, pool, failover, storage resize | Resource metric, wait events, query profile, DB events |
| **Queue lag tăng** | Worker scaling policy, shard rebalancing, IAM, broker configuration | Consumer lag, partition assignment, rejection/error events |
| **Một vùng mất phục vụ** | Routing, DNS, region outage, replication/failover setting | Global routing, region health, replication status, synthetic probes |
| **Lỗi xuất hiện chậm sau thay đổi** | Cert/token expiry, TTL, scheduled rotation, upgrade batch | Effective/expiry time, job event, cache/lease lifecycle |

### 10.2. IaC plan, apply, state và thực tế có thể lệch

Nên giữ liên kết:

~~~text
IaC commit -> plan (dự kiến diff) -> approval -> apply request
 -> cloud API audit -> actual resource state -> observed service behavior
~~~

Một plan mô tả dự kiến, không phải bằng chứng tài nguyên đã đổi thành công. Apply status cũng chưa bảo đảm tính sẵn sàng nghiệp vụ. Nếu controller tự reconcile hoặc một người sửa trực tiếp trên console, trạng thái thực có thể khác plan.

**Không thực hiện một IaC apply ngược vội vàng** khi chưa xem tài nguyên stateful, dữ liệu, region và các thay đổi phát sinh sau đó; một thao tác hoàn tác network hoặc IAM có thể mở lại lỗ hổng bảo mật hoặc làm đứt kết nối khác.

### 10.3. Phụ thuộc dùng chung và nhiễu giữa nhóm

Giả sử cả checkout và authentication đều lỗi gần lúc checkout deploy. Nếu cùng phụ thuộc DNS hoặc IAM vừa bị chỉnh, phạm vi lỗi rộng hơn dự kiến của code checkout. Cần kiểm tra **điểm chung giữa các luồng chịu ảnh hưởng**, đồng thời xem liệu thay đổi checkout có chỉ làm triệu chứng trầm trọng thêm.

Một sự cố có thể do **tương tác giữa hai thay đổi độc lập**: autoscaler giảm minimum replicas và bản release mới tăng số connection mỗi replica. Không nhất thiết một thay đổi “sai” khi xét riêng.

## 11. Theo dõi những thay đổi không do đội mình triển khai

Đội ứng phó đôi khi chỉ xem release của service, trong khi hệ thống là tập hợp phụ thuộc:

- **Cloud/platform provider:** nâng phiên bản, thay đổi behavior, quota hoặc trạng thái vùng.
- **Payment/email/identity provider:** thay API, endpoint, rate limit, cert, timeout hoặc chính sách.
- **Client và mobile app:** phiên bản được cài trước đó, chỉ bắt đầu gửi tính năng mới khi server bật flag.
- **Certificate/DNS/CDN:** chu kỳ expiry và propagation có thể tạo lỗi lệch thời gian.
- **Database/cache/message broker dùng chung:** thay đổi do nhóm vận hành khác, một ứng dụng bị lỗi còn ứng dụng khác chưa bị.
- **Dữ liệu nghiệp vụ:** khuyến mãi, thay đổi biểu giá, một batch dữ liệu lớn hoặc loại khách hàng mới có thể kích hoạt đường xử lý chưa được thử.

Khi dựng timeline, cần liên hệ nhóm sở hữu nền tảng và phụ thuộc, nhưng **không gọi nhà cung cấp là nguyên nhân chỉ vì dashboard của họ báo suy giảm đồng thời**. Vẫn phải kiểm chứng đường kỹ thuật và phạm vi.

## 12. Từ change history tới giả thuyết: cách tra cứu có kỷ luật

Một bảng ứng viên giúp giữ đầu óc rõ ràng:

| Change ID / revision | Có hiệu lực | Phạm vi | Cơ chế có thể liên quan | Bằng chứng ủng hộ | Bằng chứng trái chiều | Bước kiểm tra an toàn |
|---|---|---|---|---|---|---|
| DEP-218: checkout v2.8 | 09:00–09:06 | Vùng A, 20% pods | Logic xử lý timeout thay đổi | Cohort v2.8 lỗi nhiều | v2.7 cũng có một số lỗi | So sánh latency/trace theo version |
| CFG-317: timeout 2s | 09:05–09:11 | Tenant T, nhiều instance | Timeout trước khi payment trả lời | Tỷ lệ lỗi cao trong nhóm T | SDK cache khiến mốc không đều | Xác minh effective revision và flag-off có kiểm soát |
| INF-044: DB max connection | 09:09–09:14 | Database dùng chung | Connection wait tăng | Wait metrics tăng | Auth service chưa lỗi | Kiểm tra active/waiting connections và audit |
| EXT-087: payment latency | Chưa chắc | Provider bên ngoài | Đuôi latency tăng | Provider status cảnh báo | Chưa có trace xác nhận | Kiểm tra trace và mã phản hồi |

Bảng trên là ví dụ giả định. Các mã, mốc và dấu hiệu không phải sự cố thực.

### 12.1. Các câu hỏi chống “anchoring”

- Nếu không có deployment gần đây, ta sẽ kiểm tra gì?
- Nếu rollback code không cải thiện, giả thuyết tiếp theo là gì?
- Điều gì quan sát được ở nhóm **không nhận thay đổi**?
- Những thay đổi nào có hiệu lực trễ hoặc không ghi trong pipeline hiện tại?
- Có metric nào báo “tốt” vì mất traffic, thiếu sample hay đổi label?
- Các thay đổi cùng thời gian có chia sẻ một phụ thuộc hoặc điều kiện tải không?

Câu hỏi nhằm chống **anchoring/confirmation bias**, không phải kéo dài điều tra vô thời hạn. Khi có giải pháp giảm thiểu an toàn, nên điều tra và phục hồi song song.

## 13. Đo độ tin cậy khi truy vết thay đổi

Các khái niệm SRE hữu ích trong bài này:

- **SLI:** chất lượng hành trình người dùng đang đo, ví dụ tỷ lệ thanh toán hợp lệ hoàn tất đúng.
- **SLO:** mục tiêu SLI trong cửa sổ đã định nghĩa.
- **Error budget:** khoảng sai lệch cho phép so với SLO.
- **Burn rate:** tỷ lệ lỗi hiện tại so với tỷ lệ lỗi cho phép, theo cùng định nghĩa.
- **Change failure rate:** tỷ lệ thay đổi triển khai gây suy giảm cần khắc phục theo định nghĩa của tổ chức; là chỉ số quá trình, không phải phương pháp xác định nguyên nhân cho từng incident.

Một thay đổi có thể làm **SLI xấu đi** mà error budget 30 ngày vẫn còn; vẫn cần ứng phó nếu người dùng hiện tại bị ảnh hưởng nghiêm trọng. Ngược lại, error budget đã âm do incident cũ không có nghĩa mọi deployment hiện tại đều đang gây lỗi.

### 13.1. So sánh trước/sau có thể bị đánh lừa

| Hiện tượng | Ví dụ | Cách tránh kết luận sai |
|---|---|---|
| **Traffic mix thay đổi** | Giờ cao điểm có nhiều giao dịch khó hơn | So sánh cohort hoặc kiểm soát phân đoạn phù hợp |
| **Metric missing** | Sau deploy exporter không gửi dữ liệu | Kiểm tra freshness, sample volume, synthetic/client telemetry |
| **Sample dilution** | Một tenant lỗi 40% nhưng global SLI vẫn tốt | Phân đoạn theo tenant/vùng/hành trình |
| **Concurrent changes** | Revert flag và provider đồng thời phục hồi | Ghi timeline và kiểm tra tín hiệu độc lập nếu khả thi |
| **Warm-up/caches** | Rollback mới hoàn tất nhưng cache còn dữ liệu cũ | Quan sát tới khi propagation và luồng nghiệp vụ ổn định |
| **Selection bias** | Chỉ canary tại vùng ít tải | Thiết kế cohort đại diện, không suy rộng tùy tiện |

**Không coi tỷ lệ thành công 100% khi mẫu số bằng 0 là bằng chứng dịch vụ khỏe.** Có thể request bị chặn trước ứng dụng hoặc telemetry bị hỏng.

## 14. Vai trò trong Incident Command khi nghi ngờ thay đổi gây lỗi

| Vai trò | Trách nhiệm liên quan tới change |
|---|---|
| **Incident Commander (IC)** | Giữ mục tiêu phục hồi, phân vai, điều phối các thay đổi production, đánh giá SEV và nhịp cập nhật |
| **Technical/Operations Lead** | Tổng hợp giả thuyết, đề xuất rollback/flag/config mitigation, chỉ định người thao tác và tín hiệu kiểm chứng |
| **Release/Deployment Owner** | Truy vết artifact, rollout, canary, pipeline, diff và khả năng revert |
| **Configuration/Platform Owner** | Xác minh effective config, drift, IaC, cloud audit, trạng thái tài nguyên |
| **Data Owner/Domain SME** | Đánh giá schema, giao dịch pending, tính toàn vẹn, idempotency và an toàn của replay/failover |
| **Scribe/Timeline Keeper** | Ghi changelog, impact start, quyết định, thao tác trước/sau và những bằng chứng có thể kiểm tra lại |
| **Communications Lead** | Truyền thông tác động và hành động đã xác minh, tránh khẳng định nguyên nhân khi còn giả thuyết |
| **Support Liaison** | Phản ánh của khách hàng, xác nhận phạm vi, liên kết ticket và theo dõi hậu quả |
| **Change/Security Authority** | Cung cấp quyền hoặc kiểm soát tương ứng với thay đổi khẩn, dữ liệu hoặc an ninh |

Không nhất thiết mỗi chức danh là một người riêng. Nhưng cần rõ **ai có quyền thực hiện, ai phê duyệt khi cần và ai quyết định công bố restored**. IC không mặc nhiên có quyền ghi lại database hoặc bỏ qua chính sách an ninh.

### 14.1. Một nguồn thay đổi chung trong incident

Trong thời gian incident, tối thiểu cần có một danh sách:

- Các thay đổi **đã thực hiện** và thời điểm có hiệu lực.
- Các thay đổi **đang chờ, đang triển khai hoặc tự động điều chỉnh**.
- Người đề xuất, người thực hiện và quyền theo chính sách.
- Mục tiêu, phạm vi, rủi ro và điều kiện dừng.
- Tín hiệu dự kiến, kết quả quan sát và thời điểm đánh giá lại.

Nhờ vậy, khi đội networking sửa route, đội ứng dụng không đồng thời rollback một phiên bản khác mà không biết, khiến tác dụng của từng thao tác trở nên khó phân biệt.

## 15. Chọn phương án giảm thiểu: rollback không phải câu trả lời duy nhất

| Phương án | Khi nào có giá trị | Rủi ro cần xác minh | Bằng chứng sau thao tác |
|---|---|---|---|
| **Dừng rollout** | Bản mới có dấu hiệu bất thường nhưng chưa phủ toàn bộ | Các instance đã đổi vẫn phục vụ; phát hành đang có migration | Không tăng phạm vi ảnh hưởng; cohort cũ/mới được quan sát |
| **Tắt feature flag** | Lỗi nằm trong một nhánh có thể cô lập | Flag-off không hoàn tác side effect, cache/TTL | SLI nhóm bị ảnh hưởng phục hồi khi flag effective |
| **Revert cấu hình** | Có revision cũ phù hợp và hành vi mới liên quan rõ | Precedence, propagation delay, default, tác dụng phụ | Effective revision xác nhận, triệu chứng giảm |
| **Rollback code** | Artifact cũ tương thích và có đường triển khai an toàn | Schema/data/API compatibility, session, job version | Luồng người dùng và dữ liệu đúng sau rollback |
| **Roll-forward/hotfix** | Rollback không tương thích hoặc bản sửa nhỏ có thể an toàn hơn | Chất lượng kiểm thử, rủi ro thêm change, phạm vi rollout | Canary và end-to-end check thành công |
| **Traffic shift / failover** | Một vùng/cluster lỗi, dự phòng đủ điều kiện | Capacity, replication, split-brain, DNS/TTL | SLI phân đoạn, routing và data integrity |
| **Read-only/degraded mode** | Cần bảo vệ dữ liệu hoặc giữ hành trình thiết yếu | Khách hàng không dùng được một số chức năng, backlog | Luồng an toàn tiếp tục, thông báo hạn chế rõ |
| **Rate limit/load shedding** | Retry storm, phụ thuộc quá tải | Chặn request hợp lệ, ưu tiên luồng sai | Tỷ lệ thành công quan trọng tăng, không che tác động |
| **Tạm dừng batch/consumer** | Tác vụ nền gây tải hoặc ghi sai | Tồn backlog, deadline, dữ liệu pending | Queue được theo dõi, không tạo tác dụng phụ ngoài ý muốn |

### 15.1. Quyết định theo loại rủi ro và tính đảo ngược

Đặt câu hỏi trước thao tác:

1. **Hành động có thực sự giảm ảnh hưởng tới người dùng không?**
2. **Có làm hỏng dữ liệu, tạo ghi trùng hoặc bỏ sót yêu cầu đã nhận không?**
3. **Có thể đảo ngược không, trong bao lâu, và side effect đã xảy ra có đảo ngược được không?**
4. **Nếu thất bại, điều kiện dừng và phương án thay thế là gì?**
5. **Có đủ bằng chứng an toàn để thực hiện, ai có quyền?**
6. **Cần quan sát tín hiệu nào và trong khoảng thời gian nào?**

Tách **bằng chứng đủ để hành động an toàn** khỏi **bằng chứng đủ để giải thích nguyên nhân gốc**. Với một flag có thể tắt an toàn, có thể thực hiện trước khi điều tra hết lỗi. Với restore database có thể xóa giao dịch, không thể dùng lý do “SEV1 rất gấp” để bỏ qua kiểm chứng điểm khôi phục.

### 15.2. Khẩn cấp không có nghĩa bỏ quản trị thay đổi

Cơ chế emergency change có thể rút ngắn thủ tục, phân quyền trước cho rollback tiêu chuẩn hoặc dùng guardrail tự động. Nhưng vẫn phải giữ người chịu trách nhiệm, phạm vi, mức rủi ro, thời điểm, bằng chứng và khả năng hoàn tác. **Hãy chuẩn bị quyền và runbook trước incident** để không mất thời gian xin phép cho tác vụ đã được xác định là an toàn.

## 16. Tính đúng dữ liệu: điểm dễ bị bỏ quên khi liên hệ incident với change

Một thay đổi có thể tác động tới **hành vi ghi và đọc dữ liệu** ngoài mức nhìn thấy trên HTTP 5xx:

- **Schema migration:** phiên bản cũ không hiểu dữ liệu mới, rollback code gây lỗi hoặc làm mất thông tin.
- **Retry/idempotency:** client timeout nhưng provider đã thực hiện; replay có thể trừ tiền hai lần.
- **Queue/event format:** producer mới ghi payload mà consumer cũ không đọc được; DLQ tăng sau rollback.
- **Cache và state:** version mới ghi cache format khác; bản cũ đọc sai dù ứng dụng đã roll back.
- **Replication/failover:** thay đổi hạ tầng có thể tạo lag hoặc split-brain, hai nơi cùng tin mình được phép ghi.
- **Search/indexing:** hạ tầng ứng dụng trở lại bình thường nhưng chỉ mục dữ liệu vẫn thiếu hoặc cũ.

### 16.1. Các câu hỏi trước rollback/replay/restore

- Có thay đổi **dữ liệu bền vững** nào từ lúc release bắt đầu không?
- Có dữ liệu phiên bản mới mà ứng dụng cũ không thể đọc đúng không?
- Có giao dịch “pending/unknown” cần đối soát trước retry không?
- Hàng đợi có message đang xử lý, đang retry hay ở DLQ không?
- Đã biết **nguồn dữ liệu có thẩm quyền** và phạm vi có thể mất chưa?
- Có bản sao/backup đáng tin và thủ tục phục hồi đã được kiểm chứng không?
- Cần Data Owner hoặc Security Lead phê duyệt bước nào?

Một rollback trả ứng dụng về trạng thái Ready nhưng làm thất lạc đơn hàng **không phải khôi phục an toàn**.

## 17. Tình huống xuyên suốt: lỗi checkout có ba thay đổi gần nhau

**Kịch bản giả định, không phải incident thật:** một dịch vụ checkout phụ thuộc provider thanh toán, database và bộ xử lý queue. Trong giờ cao điểm, tỷ lệ giao dịch thành công sụt mạnh. Hệ thống vừa triển khai code mới, bật config mới và thay đổi giới hạn kết nối.

### 17.1. Timeline điều tra

| Thời điểm (UTC+7) | Điều xảy ra | Bằng chứng và mức chắc chắn |
|---|---|---|
| **08:50** | Build checkout v2.8 hoàn tất, chứa thay đổi ở logic retry | CI/CD artifact ID, PR diff |
| **09:00** | Rollout v2.8 bắt đầu trên 20% pods vùng A | Deployment event; chưa biết hết request nhận bản mới |
| **09:04** | Flag bật thử cho tenant group T | Flag audit, TTL có thể khiến exposure trễ |
| **09:07** | Support nhận ticket đầu tiên về checkout timeout | Ticket time, impact start có thể trước đó |
| **09:09** | Cấu hình database max connection được điều chỉnh | IaC/config audit; cần kiểm tra effective value |
| **09:10** | SLI checkout giảm rõ; queue lag và connection wait tăng | Metric tương quan, cần đối chiếu nguồn đo |
| **09:13** | Alert page on-call; xác minh synthetic checkout lỗi vùng A | Đủ cơ sở triage và khai báo theo tiêu chí |
| **09:16** | IC được chỉ định; technical lead và data owner tham gia | Hồ sơ incident, phân vai và rủi ro dữ liệu |
| **09:20** | Trace cho thấy nhiều timeout trước provider phản hồi | Ủng hộ giả thuyết timeout/retry, chưa loại trừ DB |
| **09:23** | Technical lead đề xuất tạm tắt flag sau kiểm tra side effects | Decision log, phân đoạn T |
| **09:27** | Flag-off có hiệu lực; tỷ lệ lỗi nhóm T giảm, nhóm khác vẫn có lỗi | Bằng chứng giảm thiểu một phần |
| **09:32** | DB effective connection limit được xác nhận quá thấp so với burst | Audit + wait metrics, điều kiện góp phần |
| **09:38** | Revert config DB có kiểm soát, kiểm tra capacity và quyền | Có kế hoạch dừng, một thay đổi tại một thời điểm |
| **09:45** | Checkout SLI các vùng cải thiện; queue lag bắt đầu giảm | Chưa kết luận đã hết mọi hậu quả |
| **09:57** | Các luồng mới ổn định, giao dịch đầu cuối đạt | IC cân nhắc restored theo tiêu chí đã thống nhất |
| **10:10** | 64 giao dịch trạng thái chưa rõ được bàn giao đối soát | Hậu quả nghiệp vụ có chủ sở hữu |
| **Sau sự cố** | Phân tích tác động của v2.8, flag và DB config | Postmortem đa yếu tố và action items |

### 17.2. Những kết luận có thể và chưa thể rút ra

- **Có cơ sở nghi ngờ thay đổi code:** retry behavior thay đổi, nhưng lỗi bắt đầu rõ ở nhóm bật flag; cần phân tích phiên bản thực và attempts per transaction.
- **Có cơ sở nghi ngờ flag:** nhóm T bị ảnh hưởng và cải thiện khi flag-off, nhưng cần xét propagation và tải thay đổi.
- **Có cơ sở về cấu hình DB góp phần:** connection wait cao đúng lúc effective limit giảm; cần đối chiếu để biết lỗi nào do DB wait, lỗi nào do provider timeout.
- **Chưa thể kết luận một cá nhân hoặc một thay đổi “gây toàn bộ incident”.** Những điều kiện có thể đã kết hợp: retry tăng tải, flag mở đường xử lý mới, DB limit giảm capacity.

### 17.3. Quyết định phục hồi an toàn

IC yêu cầu technical lead đưa phương án theo thứ tự:

1. Xác nhận tác động và rủi ro giao dịch chưa rõ; ngăn thao tác replay thiếu idempotency.
2. Dừng mở rộng rollout và tạm ngừng những change không cần thiết theo phạm vi chính sách.
3. Kiểm tra flag-off có thể giảm hại mà không làm hỏng trạng thái giao dịch đã ghi.
4. Đối chiếu DB limit thực và quyền để revert cấu hình, theo dõi kết nối và traffic.
5. Nếu cần rollback code, kiểm tra schema và message format tương thích.
6. Quan sát SLI, synthetic checks, nguồn traffic và dữ liệu sau từng thay đổi.
7. Chỉ công bố restored sau bằng chứng hành trình người dùng và khoảng ổn định phù hợp, bàn giao giao dịch pending.

**Không gộp ba revert vào một thao tác nếu không cần thiết**, vì khó biết điều gì có hiệu lực và có thể tạo tương tác mới. Tuy vậy, khi tác động quá nghiêm trọng, một số thao tác song song có thể cần thiết; IC phải ghi rõ lý do, owner, phạm vi và đánh giá hậu quả.

### 17.4. Postmortem cần trả lời gì?

- Vì sao code mới thay đổi retry, rủi ro gì đã được kiểm thử?
- Flag có nhắm đúng cohort và có SLI theo nhóm hay không?
- Vì sao giới hạn DB bị giảm, đã có capacity validation không?
- Alert bị trễ do metric, cửa sổ hay thiếu synthetic checks?
- Runbook nào giúp xử lý nhanh, bước nào làm đội chờ?
- Các hệ thống có chung một điểm lỗi ở config audit, telemetry hoặc quyền không?
- Giao dịch pending đã được đối soát tới trạng thái cuối cùng chưa?

Nếu kết luận “chỉ vì deployment”, bài học sẽ bỏ qua các điều kiện độc lập cần cải thiện.

## 18. Tình huống bổ sung: thay đổi IAM gây lỗi nhưng trông giống bug code

Giả sử ứng dụng đọc object storage bình thường cho tới 02:00. Lúc đó một service account bị mất quyền do policy update ở nền tảng; request bắt đầu trả 403. Code không thay đổi trong 48 giờ.

Cách triage:

1. Xác minh 403 xảy ra trên hành trình cụ thể, điều kiện nào người dùng bị ảnh hưởng.
2. Kiểm tra audit của service identity, policy và secret/token rotation quanh effective time.
3. So sánh quyền hiệu lực trước/sau, bảo đảm không log token.
4. Kiểm tra lỗi chỉ ảnh hưởng một service account hay tất cả; đối chiếu chính sách mới và nguyên tắc least privilege.
5. Đề xuất sửa policy theo thẩm quyền, nhưng tránh khôi phục bằng cách cấp quyền quá rộng không cần thiết.
6. Xác nhận ứng dụng thực sự đọc đúng object, không chỉ hết 403; lưu timeline và change IDs.
7. Sau incident, bổ sung preflight permission check và canary access test.

Bài học: khi symptom giống lỗi code nhưng **không có release mới**, xem xét **hạ tầng và cấu hình điều khiển** có thể giúp tránh rollback ứng dụng vô ích.

## 19. Hồ sơ thay đổi–incident: cấu trúc dữ liệu minh họa

Một schema đơn giản giúp nối các nguồn trong điều tra; đây không phải định dạng bắt buộc của ITSM hay công cụ giám sát:

~~~yaml
incident:
  id: INC-2026-083
  service: checkout
  severity: SEV1
  impact:
    started_at: "2026-12-01T09:07:00+07:00"
    source: "support report + checkout SLI"
    confidence: medium
    affected_journey: "customer payment"
    affected_segments: ["region-a", "tenant-group-t"]
  detected_at: "2026-12-01T09:13:00+07:00"
  commander: checkout-ic
  technical_lead: checkout-oncall

related_changes:
  - id: DEP-218
    type: code_deployment
    version: "checkout-v2.8"
    artifact_digest: "sha256:example-digest-not-real"
    target: "region-a/canary"
    applied_at: "2026-12-01T09:00:00+07:00"
    evidence: "deployment event and runtime version labels"
    relationship: hypothesis
  - id: CFG-317
    type: feature_flag
    revision: 42
    target: "tenant-group-t"
    activated_at: "2026-12-01T09:04:00+07:00"
    evidence: "flag audit and exposure telemetry"
    relationship: likely_contributor
  - id: INF-044
    type: infrastructure_configuration
    change: "database connection cap"
    applied_at: "2026-12-01T09:09:00+07:00"
    evidence: "IaC audit and observed DB settings"
    relationship: likely_contributor

decision:
  id: DEC-03
  selected_action: "disable flag for affected cohort"
  owner: checkout-technical-lead
  safety_conditions:
    - "No destructive schema or data change"
    - "Pending payments must not be blindly replayed"
  expected_signals:
    - "Checkout success SLI improves for tenant group T"
    - "New payment states remain correct"
  stop_conditions:
    - "New duplicate-payment evidence"
    - "Impact expands"
  status: performed_and_observed

recovery:
  restored_scope: "new checkout transactions"
  pending_reconciliation: 64
  reconciliation_owner: payment-operations
  postmortem_owner: checkout-service-owner
~~~

Điều quan trọng là **relationship** nên có trạng thái như hypothesis, supported, confirmed-by-evidence hoặc ruled-out theo quy ước đội, thay vì mặc định thay đổi nào có mặt trong danh sách cũng là nguyên nhân. Không dùng giá trị YAML giả định này như dữ kiện thật.

### 19.1. Quy tắc chất lượng của change event

Một event thay đổi hữu ích nên có:

- Mã **duy nhất**, hệ thống và môi trường.
- **Loại**: code/config/infra/data/provider; mục tiêu/đường đi.
- **Artifact/config/IaC revision** hoặc cách truy vết chính xác.
- **Start/finish/effective time** có timezone, khi khả thi.
- **Scope/exposure**: vùng, tenant, instance, tỷ lệ rollout.
- **Owner và authorization path** theo chính sách.
- **Link** tới PR, pipeline, audit, deployment hoặc change request.
- **Rollback/mitigation reference** và kết quả nếu đã thực hiện.

Tránh đưa các giá trị secret hoặc dữ liệu khách hàng vào event. Khi dữ liệu phân tán ở nhiều công cụ, nên có các liên kết chéo thay vì sao chép toàn bộ nội dung nhạy cảm.

## 20. Cách dùng truy vấn và diff chỉ đọc trong triage

Các ví dụ dưới đây chỉ minh họa **phương pháp truy vết**, không phải lệnh áp dụng nguyên xi cho production. Chỉ sử dụng khi có quyền và hệ thống đã được xác định.

### 20.1. Liệt kê diff và release

~~~text
Thông tin cần lấy:
- Deployment ID và artifact digest hiện chạy
- Commit(s) chứa trong artifact và PR liên quan
- Diff có thể ảnh hưởng timeout, retry, schema, API, queue
- Cấu hình runtime thực tế theo instance/cohort
- Rollout/exposure timeline và các bước đã hoàn thành
~~~

Với công cụ quản lý version, chỉ đọc các thay đổi giữa **hai revision được xác minh đang liên quan**; không so sánh tùy ý nhánh main hiện tại với version lỗi nếu chúng không trùng lịch sử artifact.

### 20.2. Ví dụ truy vấn metric theo revision

Nếu hệ thống instrument có counter giao dịch đủ điều kiện với nhãn revision và result, có thể so sánh tỷ lệ lỗi giữa cohort. Truy vấn là minh họa, cần điều chỉnh theo metric/nhãn thực tế:

~~~promql
sum by (revision) (
  rate(checkout_transactions_total{
    eligible="true", result="failure"
  }[5m])
)
/
sum by (revision) (
  rate(checkout_transactions_total{
    eligible="true"
  }[5m])
)
~~~

Cần bảo đảm mọi revision có **mẫu số đủ lớn**, cùng định nghĩa giao dịch, không đếm trùng retry và phân đoạn thật sự so sánh được. Khi mẫu số bằng 0, thiếu metric hoặc một revision chỉ phục vụ tenant khó hơn, không thể suy kết luận nguyên nhân từ phép chia.

### 20.3. Đối chiếu deployment annotation với impact

~~~text
Impact window: 09:05–09:40
Deployment marker A: 08:58, rollout complete 09:04
Flag activation B: 09:10, effective by cohort 09:13
IaC apply C: 09:20, observed state changed 09:27

Gợi ý:
- A có thể góp phần vào lỗi từ 09:05.
- B có thể giải thích biến đổi ở cohort sau 09:13.
- C không thể tự là nguyên nhân đầu tiên của impact từ 09:05
  nếu timestamp đúng, nhưng có thể làm tác động nặng hơn từ 09:27.
~~~

Đây là lập luận thời gian **có điều kiện**. Nếu clock skew, ingest delay hoặc event effective time sai, cần chỉnh timeline. **Không tự động loại trừ hoặc buộc tội change chỉ từ mốc lưu trong một hệ thống đơn lẻ.**

## 21. Truyền thông khi nghi ngờ sự cố liên quan tới thay đổi

Thông điệp kỹ thuật và thông điệp khách hàng cần khác mức chi tiết, nhưng cùng dựa trên sự thật được kiểm chứng.

### 21.1. Cập nhật nội bộ mẫu

> **09:22 (UTC+7) — INC-2026-083.** Checkout tại vùng A suy giảm từ khoảng 09:07; synthetic test và SLI theo khu vực xác nhận lỗi. Có ba thay đổi gần thời điểm ảnh hưởng: code deployment, feature flag và DB connection setting. Chưa xác định thay đổi nào là nguyên nhân chính. Technical lead đang kiểm tra phạm vi exposure và điều kiện an toàn của flag-off; Data Owner đang đánh giá giao dịch pending. IC sẽ đánh giá lại vào 09:30.

Điểm mạnh: nêu **impact, bằng chứng, giả thuyết chưa xác nhận, người chịu trách nhiệm và checkpoint**. Không viết “đội triển khai làm hỏng checkout” nếu chưa có kết luận.

### 21.2. Cập nhật người dùng mẫu

> **09:25 (UTC+7) — Đang xử lý.** Chúng tôi xác nhận một số người dùng gặp lỗi khi hoàn tất thanh toán tại một khu vực. Đội kỹ thuật đang thực hiện biện pháp giảm thiểu và kiểm tra các giao dịch chưa rõ trạng thái. Nếu giao dịch của bạn vẫn hiển thị “đang xử lý”, vui lòng kiểm tra trạng thái qua kênh hỗ trợ trước khi gửi lại cùng yêu cầu. Chúng tôi sẽ cập nhật tình hình tiếp vào **09:40 (UTC+7)**.

Hướng dẫn về retry phải được đội nghiệp vụ xác nhận phù hợp với sản phẩm thật. Thông điệp không hứa ETA restored chưa có cơ sở và không đưa vào chi tiết kỹ thuật nhạy cảm.

### 21.3. Sau khi có bằng chứng vững hơn

Có thể nói “thay đổi giới hạn kết nối database là một yếu tố góp phần làm checkout chậm; chúng tôi đã hoàn tác cấu hình và xác minh giao dịch mới hoạt động bình thường”. Nếu nguyên nhân chưa rõ hoàn toàn, nêu đang tiếp tục điều tra các yếu tố khác. **Sửa nhận định theo bằng chứng mới là hành vi tốt**, không phải lý do giữ một câu chuyện cũ cho nhất quán hình thức.

## 22. Xác minh khôi phục sau hoàn tác thay đổi

Tắt flag, rollback code hoặc revert IaC chỉ là **hành động kỹ thuật**; restored là một **kết luận dựa trên trạng thái người dùng và dữ liệu**.

| Cần xác minh | Bằng chứng | Vì sao quan trọng |
|---|---|---|
| **Thay đổi đã hiệu lực đúng phạm vi** | Runtime revision, config version, endpoint/routing mới | Pipeline xanh không bảo đảm instance đã dùng bản mong muốn |
| **Hành trình người dùng hoạt động** | Synthetic checks, giao dịch thử an toàn, kết quả nghiệp vụ thực | HTTP 200 vẫn có thể trả kết quả sai |
| **SLI theo phân đoạn phục hồi** | Good/bad, traffic volume theo vùng/tenant/version | Số toàn cục có thể che nhóm vẫn lỗi |
| **Không có lỗi mới do thao tác** | Duplicate transactions, DLQ, retry, queue lag, error by dependency | Biện pháp có thể gây hậu quả thứ cấp |
| **Dữ liệu nhất quán và tồn đọng có owner** | Pending transaction count, reconciliation log, điểm phục hồi | Không bỏ lại tiền/đơn hoặc dữ liệu chưa rõ |
| **Duy trì ổn định đủ lâu** | Cửa sổ quan sát hợp lý với TTL, batch, cache, retry | Tác động có thể xuất hiện trễ |
| **Thông tin/bàn giao đầy đủ** | Incident record, thời điểm restored, hạn chế còn lại | Các ca/đội khác không hiểu sai trạng thái |

**SLO rolling chưa quay về mục tiêu** không tự chứng minh incident vẫn đang diễn ra, vì dữ liệu lịch sử của cửa sổ còn bao gồm thời gian lỗi. Ngược lại, SLO tổng thể vẫn đạt không có nghĩa một phân đoạn hiện tại đã phục hồi.

Nếu chỉ một luồng đã trở lại, ghi **restored scope** cụ thể; chưa nói “toàn bộ dịch vụ đã bình thường”. Những giao dịch pending cần được bàn giao, có thể tiếp tục theo dõi ngoài giai đoạn khôi phục luồng mới.

## 23. Postmortem không đổ lỗi cho incident liên quan tới thay đổi

Một bản postmortem tốt trả lời:

1. **Impact:** người dùng, chức năng, phạm vi, thời lượng và hậu quả dữ liệu.
2. **Timeline:** mốc tạo/phê duyệt/apply/effective của code, config, infra; impact/detection/mitigation/restoration.
3. **Mechanism:** thay đổi nào tương tác với dữ liệu, tải, phụ thuộc và rào chắn ra sao.
4. **Uncertainties:** nguồn đo nào còn thiếu, giả thuyết nào đã bác bỏ hoặc chưa kết luận.
5. **What worked:** canary, rollout pause, rollback, observability, on-call/escalation, truyền thông.
6. **Contributing conditions:** test không đại diện, flag targeting, config precedence, drift, thiếu audit, quyền, năng lực dự phòng.
7. **Actions:** thay đổi cụ thể có owner, hạn và phép thử.
8. **Follow-up:** dữ liệu/backlog/ticket và quyền cập nhật tới người dùng.

### 23.1. “Change caused incident” không phải bằng chứng để quy lỗi cá nhân

Một thay đổi có thể được phê duyệt và chạy theo quy trình nhưng vẫn có tác dụng không mong muốn trong một bối cảnh phức tạp. Các câu hỏi giàu giá trị hơn:

- Vì sao test không mô phỏng trường hợp tải, cache hoặc phiên bản đồng tồn tại?
- Vì sao canary/guardrail không phát hiện tác động theo người dùng?
- Vì sao quyền chỉnh cấu hình nguy hiểm không kèm validation hoặc xác nhận phạm vi?
- Vì sao timeline giữa config, IaC và CI/CD không nối được?
- Vì sao rollback chưa được diễn tập với schema/queue?
- Vì sao support phát hiện sớm hơn alert?

Điều tra **blameless** không xóa trách nhiệm ghi thao tác hoặc hoàn thành action items; nó tránh biến tên người deploy thành “lý do cuối cùng” khiến tổ chức không sửa lớp phòng vệ.

### 23.2. Ví dụ action items

| Lỗ hổng | Hành động | Owner theo vai trò | Bằng chứng hoàn thành |
|---|---|---|---|
| Không biết config nào đang chạy | Ghi effective config revision vào telemetry không nhạy cảm | Platform owner | Truy vết được revision theo service và vùng trong bài diễn tập |
| Canary không thấy lỗi theo tenant | Thêm SLI checkout phân đoạn và điều kiện tự dừng | Checkout/SRE | Rollout thử lỗi bị chặn trước mở rộng |
| Rollback code thiếu kiểm tra schema | Bổ sung backward compatibility check | Release/Data owner | Pipeline phát hiện mẫu migration không tương thích |
| IaC drift không được phát hiện | Audit và drift detection có thông báo chủ sở hữu | Infrastructure owner | Diễn tập thay đổi ngoài pipeline được nhận diện |
| Các change đồng thời khó truy vết | Deployment/config/IaC annotation chung một timeline | Observability/Incident process | Incident drill dựng được timeline trong tiêu chí đề ra |
| Replay giao dịch chưa rõ trạng thái | Chuẩn hóa idempotency, reconciliation và runbook | Payment operations | Thử nghiệm không tạo thanh toán trùng khi timeout |
| Cảnh báo thiếu tín hiệu phía client | Client/synthetic success SLI cùng gateway metrics | Service owner | Kịch bản lỗi trước backend kích hoạt đúng luồng điều tra |

Một hành động được coi hoàn tất khi **có phép thử cho thấy rủi ro giảm hoặc năng lực phục hồi tăng**, không chỉ khi ticket được đóng.

## 24. Runbook: liên hệ thay đổi với incident trong thực tế

~~~text
RUNBOOK: Change-related incident triage and mitigation

MỤC TIÊU:
  Tìm thay đổi có khả năng liên quan; giảm tác động an toàn;
  giữ bằng chứng và xác minh phục hồi của người dùng.

1. XÁC NHẬN IMPACT
   - Service/journey, nhóm người dùng, thời điểm, SLI/traffic.
   - Alert, synthetic check, support, data correctness.
   - Kiểm tra metric freshness, missing data, clock skew.

2. KHAI BÁO / PHÂN VAI
   - Đánh giá SEV theo impact và rủi ro, không chờ root cause.
   - Chỉ định IC, technical lead, scribe, comms, SME/data owner.
   - Một nguồn incident status và change timeline chung.

3. THU CHANGE EVENTS
   - Code: artifact/version, deploy start/end, rollout/exposure.
   - Config: key/revision/target, control-plane vs runtime effective time.
   - Infra: IaC plan/apply, cloud audit, observed resource state.
   - Provider/secret/DNS/scheduler: thay đổi trễ và phụ thuộc chung.

4. LẬP GIẢ THUYẾT
   - Kiểm tra time alignment, scope, mechanism, cohort.
   - Ghi facts, hypotheses, unknowns và nguồn liên kết.
   - Không tự động kết luận change gần nhất là nguyên nhân.

5. CHỌN GIẢM THIỂU
   - Dừng rollout/flag-off/revert config/rollback/roll-forward/
     degrade/shift traffic theo rủi ro và quyền.
   - Xác minh schema, queue, idempotency, nguồn ghi và phụ thuộc.
   - Ghi owner, phạm vi, expected signal, stop/rollback condition.

6. THỰC HIỆN CÓ KIỂM SOÁT
   - Tránh thay đổi chồng chéo không điều phối.
   - Ghi timestamp, change ID, người thao tác, trước/sau.
   - Nếu kết quả trái dự kiến, dừng, hoàn tác hoặc leo thang.

7. XÁC MINH RESTORED
   - Runtime revision đúng, traffic thật, SLI theo vùng/tenant.
   - End-to-end đúng nghiệp vụ, data integrity và backlog.
   - Quan sát đủ thời gian với cache/TTL/job/queue.
   - IC công bố restored theo phạm vi; giao owner việc tồn đọng.

8. HỌC HỎI
   - Postmortem không đổ lỗi: cơ chế và điều kiện góp phần.
   - Cập nhật release guardrail, config audit, IaC drift, runbook.
   - Diễn tập lại và kiểm chứng action items.
~~~

Runbook không thay thế quyền vận hành hoặc chính sách thay đổi khẩn. Những thao tác có side effect dữ liệu phải có quy trình an toàn riêng. Giữ liên kết tới nguồn dữ liệu và người liên hệ đủ khả dụng khi một vùng hoặc công cụ quản lý chính bị gián đoạn.

## 25. Diễn tập điều tra và phản ứng với thay đổi

### 25.1. Kịch bản tabletop nhiều dữ kiện

**Lượt 1:** checkout success SLI vùng A giảm, có deployment từ 15 phút trước. Người học phân tách impact và giả thuyết.

**Lượt 2:** một flag chỉ bật cho tenant T; lỗi nghiêm trọng nhất ở tenant T. Người học yêu cầu exposure telemetry và kiểm tra TTL.

**Lượt 3:** phát hiện IaC đã giảm giới hạn DB, nhưng event apply đến sau khi lỗi bắt đầu. Người học tìm observed effective time và đánh giá liệu thay đổi có làm lỗi trầm trọng hơn, thay vì gán nó là nguyên nhân đầu tiên.

**Lượt 4:** rollback code có nguy cơ không tương thích schema. Người học đề xuất biện pháp ít rủi ro hơn và gọi Data Owner.

**Lượt 5:** flag-off giúp giảm lỗi nhưng traffic ở vùng A cũng giảm mạnh. Người học kiểm tra phía client/ingress, không công bố restored vội.

**Lượt 6:** luồng mới restored, còn giao dịch pending. Người học lập handoff, bản cập nhật khách hàng và action items.

### 25.2. Tiêu chí đánh giá

| Kỹ năng | Dấu hiệu đạt |
|---|---|
| **Nhận diện phạm vi** | Ghi đúng hành trình, vùng/tenant, mức ảnh hưởng và độ tin cậy |
| **Truy vết change** | Tìm đúng code/config/infra events, phân biệt applied/effective/exposed |
| **Lập giả thuyết** | Không kết luận chỉ từ thời gian; xét cơ chế và nhóm đối chứng |
| **Quản lý rủi ro** | Không tự rollback schema, replay giao dịch hoặc mở ghi hai vùng |
| **Điều phối** | Có IC, owner, change log và stop condition |
| **Xác minh** | Kiểm tra SLI, traffic, end-to-end, data, queue và TTL |
| **Truyền thông** | Nêu tác động, hành động, điều chưa biết và giờ cập nhật |
| **Học hỏi** | Có action items đo được và bài diễn tập xác nhận |

## 26. Bài tập tự đánh giá có hướng dẫn giải

### Bài A — Phân biệt deploy và activation

CI/CD báo phát hành thành công lúc 08:00, nhưng flag bật lúc 09:15. Lỗi chỉ bắt đầu ở nhóm nhận flag lúc 09:18.

**Câu hỏi:** Mốc nào cần ưu tiên xem xét, và còn phải xác minh gì?

**Gợi ý:** Ưu tiên kiểm tra flag activation/exposure và đường code đã có trong artifact, không chỉ deployment time. Xem flag target, cache TTL, revision thực và so sánh nhóm nhận/không nhận flag. Chưa thể khẳng định riêng flag là nguyên nhân nếu thiếu cơ chế và bằng chứng.

### Bài B — Thay đổi hạ tầng đến sau lỗi

Impact bắt đầu 10:02; IaC plan tạo 10:04 và apply có hiệu lực 10:08. Kỹ sư kết luận IaC gây toàn bộ incident.

**Câu hỏi:** Điều gì chưa hợp lý?

**Gợi ý:** Nếu đồng hồ và các mốc đúng, IaC effective lúc 10:08 không tự giải thích impact từ 10:02; nó vẫn có thể làm lỗi nặng hơn hoặc là một nỗ lực khắc phục. Cần kiểm tra các thay đổi trước đó, dữ liệu đến trễ và nguyên nhân khác.

### Bài C — Thời điểm pipeline xanh

Pipeline release hoàn tất 11:00, nhưng 25% Pods vẫn chạy image cũ. Lỗi chỉ xảy ra trên image mới.

**Câu hỏi:** Cần dữ liệu nào để kết luận?

**Gợi ý:** Artifact digest và runtime version của từng Pod, lưu lượng thực theo version, nhóm khách hàng/đường xử lý, số liệu SLI riêng. “Deployment completed” không đại diện cho toàn bộ runtime.

### Bài D — Revert config nhưng lỗi không giảm

Timeout config được revert lúc 12:05; đến 12:08 một số instance vẫn chạy revision mới vì TTL 10 phút.

**Câu hỏi:** Có nên kết luận revert thất bại?

**Gợi ý:** Chưa thể. Kiểm tra effective revision và propagation trong runtime, số liệu cohort đã/ chưa nhận revert, cache/TTL và hành vi sau khi đủ thời gian. Không lặp thao tác vô tội vạ khi chưa hiểu cơ chế.

### Bài E — Rollback code sau schema change

Bản mới ghi enum value mà phiên bản cũ không hiểu. Đội muốn rollback toàn bộ để nhanh chóng giảm lỗi.

**Câu hỏi:** Rủi ro và phương án thay thế?

**Gợi ý:** Phiên bản cũ có thể đọc sai hoặc không đọc dữ liệu mới. Cần kiểm tra compatibility, cân nhắc flag-off, read-only/degraded mode, patch/roll-forward có kiểm soát hoặc phương án di chuyển dữ liệu an toàn với Data Owner.

### Bài F — SLI đẹp do mất lưu lượng

Sau traffic shift, metric ứng dụng báo 100% thành công nhưng lưu lượng tới backend giảm 95%; người dùng vẫn báo không truy cập được.

**Câu hỏi:** Vì sao chưa thể công bố restored?

**Gợi ý:** Mẫu số request có thể bị giảm do lỗi trước backend. Cần synthetic probes, DNS/ingress, client SLI, traffic distribution, end-to-end và số liệu người dùng. Không lấy “100% của ít request còn lại” làm bằng chứng toàn dịch vụ tốt.

### Bài G — Hai thay đổi tương tác

Nhóm A tăng retry limit từ 2 lên 5. Nhóm B giảm database connection cap. Hai thay đổi từng qua test độc lập; giờ cao điểm queue tăng và timeout lan rộng.

**Câu hỏi:** Postmortem nên phân tích thế nào?

**Gợi ý:** Xem tương tác retry–capacity, điều kiện tải, kiểm thử tích hợp, rollout, monitoring, quyền và phát hiện drift, không gán lỗi hoàn toàn cho người thay đổi gần nhất. Tạo guardrail kiểm thử kết hợp và cảnh báo theo hành trình.

### Bài H — Tình huống 403 không có release

Dịch vụ đọc storage bị 403 từ 03:00; không có code deploy trong ngày, nhưng service account policy vừa đổi.

**Câu hỏi:** Cần kiểm tra gì và tránh biện pháp nào?

**Gợi ý:** Kiểm tra cloud audit, effective IAM role/policy và service identity, error từ dependency, thời điểm token refresh. Tránh rollback ứng dụng vô căn cứ hoặc cấp quyền quá rộng; sửa policy với quyền phù hợp và xác minh luồng đọc đúng.

### Bài I — Timeout và replay

Client gặp timeout sau cấu hình mới. Có 500 giao dịch chưa biết provider đã xử lý chưa. Một người đề nghị replay tất cả để khôi phục nhanh.

**Câu hỏi:** Quyết định an toàn?

**Gợi ý:** Không replay mù. Kiểm tra trạng thái có thẩm quyền, transaction ID, idempotency, các trường hợp đã thành công, khả năng trùng side effect và quyền của Data Owner/Payment Operations. Có thể phục hồi luồng mới song song với đối soát giao dịch cũ.

### Bài J — Thông báo nguyên nhân chưa xác minh

Khi incident mới mở, communications lead muốn nói: “Đội triển khai mã mới gây lỗi hệ thống.”

**Câu hỏi:** Cần sửa thông điệp thế nào?

**Gợi ý:** Công bố tác động đã xác nhận, hành động giảm thiểu, điều chưa chắc chắn và giờ cập nhật tiếp. Có thể nói “đang điều tra các thay đổi gần đây” mà không gán nhân quả hay quy trách nhiệm khi thiếu bằng chứng.

## 27. Checklist cuối bài: liên hệ đúng thay đổi, xử lý đúng sự cố

Trước khi chọn kết luận hoặc công bố restored, xác minh:

- [ ] **Impact:** Hành trình, người dùng, phân đoạn, thời điểm, dữ liệu và mức SEV đã được mô tả?
- [ ] **Nguồn đo:** SLI, traffic, synthetic/client telemetry có đủ mẫu, đủ mới và đáng tin?
- [ ] **Time:** Phân biệt authored, approved, built, deployed, effective, exposed và impact start?
- [ ] **Code:** Có artifact digest, version đang chạy, diff, canary và migration version?
- [ ] **Config:** Có revision, giá trị thực, targeting, cache/TTL, precedence và audit?
- [ ] **Infra:** Có IaC plan/apply, cloud audit, observed state, drift, DNS/IAM và capacity?
- [ ] **External:** Có kiểm tra phụ thuộc dùng chung, provider, secret/cert và scheduled change?
- [ ] **Causality:** Đã phân biệt tương quan với cơ chế, kiểm tra cohort và giả thuyết thay thế?
- [ ] **Incident Command:** Có IC, technical lead, scribe, change owner, data/security SME khi cần?
- [ ] **Change control:** Mọi thao tác đang thực hiện có owner, lý do, phạm vi và nguồn trạng thái chung?
- [ ] **Safety:** Đã xem schema, idempotency, pending data, split-brain, blast radius và khả năng hoàn tác?
- [ ] **Mitigation:** Stop rollout, flag-off, config revert, rollback, roll-forward hoặc degrade được chọn theo rủi ro?
- [ ] **Evidence:** Có expected signal, stop condition và phép so sánh trước/sau?
- [ ] **Restore:** Runtime state đúng, hành trình end-to-end, SLI phân đoạn, dữ liệu và backlog đạt tiêu chí?
- [ ] **Communication:** Thông điệp phân biệt fact/hypothesis, có hướng dẫn an toàn và mốc cập nhật?
- [ ] **Follow-up:** Giao dịch/ticket còn tồn có chủ sở hữu và điều kiện hoàn tất?
- [ ] **Learning:** Postmortem không đổ lỗi đã liên kết các yếu tố code/config/infra và tạo action items có test?
- [ ] **Practice:** Runbook, guardrail và bài diễn tập đã được cập nhật/kiểm chứng lại?

Hãy ghi nhớ bốn câu hỏi thực hành:

> **Điều gì thật sự đã thay đổi trong runtime và đã tiếp xúc với người dùng từ lúc nào?**  
> **Cơ chế nào giải thích được tác động, và bằng chứng nào ủng hộ hoặc phản bác giả thuyết ấy?**  
> **Biện pháp giảm thiểu nào đủ nhanh nhưng không đánh đổi tính đúng dữ liệu và an toàn?**  
> **Sau thao tác, điều gì chứng minh hành trình của người dùng đã khôi phục và hậu quả còn lại được quản lý?**

Liên hệ incident với triển khai mã, cấu hình và hạ tầng là **một quá trình điều tra và ra quyết định dựa trên bằng chứng**, không phải cuộc truy tìm người “deploy gần nhất”. Khi đội hiểu sự khác nhau giữa mã đã được build, cấu hình đã có hiệu lực, hạ tầng đã hội tụ và hành trình người dùng thực sự nhận thay đổi, Incident Command có thể điều phối giảm thiểu nhanh hơn, xác nhận khôi phục an toàn hơn và chuyển mỗi sự cố thành cải tiến bền vững cho hệ thống DevOps.
