# Thiết kế cách rời lộ trình chuẩn khi nhu cầu ứng dụng vượt phạm vi

Golden path là lộ trình được Internal Developer Platform (IDP) thiết kế và hỗ trợ để một nhóm ứng dụng hoàn thành công việc phổ biến với ít quyết định lặp lại hơn. Một lộ trình tốt cung cấp template, cấu hình mặc định, quy trình provisioning, triển khai, bảo mật và vận hành đã được kiểm chứng. Tuy nhiên, không phải mọi ứng dụng đều có cùng kiến trúc, tải, yêu cầu tuân thủ hoặc vòng đời. Sẽ có lúc một nhóm cần giao thức mạng đặc thù, mô hình dữ liệu khác, runtime chưa được hỗ trợ, yêu cầu độ trễ thấp, thiết bị chuyên dụng hoặc một bước vận hành mà golden path hiện tại chưa đáp ứng.

Khi điều đó xảy ra, nền tảng cần cho phép ứng dụng rời lộ trình chuẩn một cách có chủ đích. Mục tiêu là giữ được quyền lựa chọn kỹ thuật của nhóm ứng dụng, đồng thời làm rõ trách nhiệm, rủi ro, mức hỗ trợ và chi phí vận hành phát sinh. Một lối thoát được thiết kế tốt giúp developer giải quyết nhu cầu thật, giữ lại những kiểm soát quan trọng và tạo bằng chứng để platform team quyết định có nên mở rộng golden path hay không.

Rời golden path không đồng nghĩa với bỏ qua mọi tiêu chuẩn. Ứng dụng có thể thay đổi một số bước hoặc dùng một kiến trúc riêng, nhưng vẫn cần đáp ứng các yêu cầu nền tảng bắt buộc như danh tính, bảo vệ secret, audit, phân loại dữ liệu, kiểm soát truy cập và khả năng xử lý sự cố. Phạm vi nào có thể tùy biến, phạm vi nào cần ngoại lệ và ai chịu trách nhiệm phải được xác định trước khi triển khai.

## Hiểu đúng vai trò của golden path

Golden path là một sản phẩm tự phục vụ có quan điểm kỹ thuật và phạm vi hỗ trợ rõ ràng. Nó không phải khuôn mẫu bắt buộc cho mọi loại workload. Giá trị của nó đến từ việc cung cấp một con đường dễ tìm, dễ dùng và được duy trì, giúp các nhóm không phải tự ghép lại những năng lực phổ biến như repository, CI/CD, runtime, secrets, telemetry và deployment.

Một golden path thường định nghĩa:

- loại workload và trường hợp sử dụng được hỗ trợ;
- template, runtime, phiên bản và cấu hình mặc định;
- các điểm mở rộng được phép;
- quy trình tạo resource, build, test, deploy và rollback;
- policy, identity, network và security baseline;
- telemetry, alert, backup và hướng dẫn vận hành;
- mức hỗ trợ, SLO và trách nhiệm của platform team cùng application team.

Phạm vi hỗ trợ cần được công bố cùng golden path. Ví dụ, template `http-service` có thể hỗ trợ Java và Go, triển khai trên Kubernetes, dùng HTTP ingress chuẩn và cung cấp OpenTelemetry. Nó có thể không hỗ trợ workload GPU, giao thức layer 4 tùy biến hoặc yêu cầu lưu dữ liệu trên thiết bị chuyên dụng. Nếu những giới hạn này không được mô tả, developer chỉ phát hiện ra chúng sau khi đã đầu tư vào một hướng triển khai.

### Phân biệt mặc định, điểm mở rộng và yêu cầu bắt buộc

Không phải mọi thành phần của golden path đều có cùng mức linh hoạt.

| Loại | Ý nghĩa | Ví dụ | Cách xử lý |
| --- | --- | --- | --- |
| Default | Cấu hình khuyến nghị, có thể điều chỉnh trong giới hạn | Số replica mặc định, mức log, tên pipeline stage | Cho phép cấu hình qua tham số có schema |
| Supported extension | Điểm mở rộng đã được platform team thiết kế và kiểm thử | Thêm build step, chọn runtime profile, khai báo dependency | Cung cấp interface, tài liệu và compatibility contract |
| Supported variant | Một biến thể khác đã được duy trì như sản phẩm | Worker, batch job hoặc service stateful | Cho phép chọn từ catalog với mức hỗ trợ rõ |
| Guardrail | Điều kiện bảo vệ không được tùy tiện vô hiệu hóa | Workload identity, secret scanning, audit, network boundary | Thực thi bằng policy và kiểm tra ở runtime |
| Exception | Sai khác ngoài phạm vi hỗ trợ đã công bố | Runtime chưa được hỗ trợ hoặc yêu cầu network đặc thù | Đánh giá rủi ro, phê duyệt, ghi nhận owner và thời hạn |

Việc phân loại này giúp tránh hai thái cực: biến mọi mặc định thành luật cứng khiến nền tảng không đáp ứng được workload thật, hoặc cho phép mọi tham số tùy ý khiến golden path mất ý nghĩa và khó hỗ trợ.

## Khi nào cần rời lộ trình chuẩn?

Một yêu cầu vượt phạm vi nên được nhận diện từ nhu cầu và bằng chứng kỹ thuật, không chỉ từ sở thích của developer. Trước tiên, hãy làm rõ công việc cần hoàn thành, ràng buộc không thể thay đổi và hậu quả nếu tiếp tục dùng golden path hiện tại.

Các tình huống thường gặp:

| Nhóm nhu cầu | Ví dụ | Câu hỏi cần xác minh |
| --- | --- | --- |
| Hiệu năng và quy mô | Workload cần GPU, memory lớn, low-latency hoặc throughput cao | Có benchmark chứng minh giới hạn hiện tại không? Có thể tối ưu cấu hình trước không? |
| Giao thức và network | TCP tùy biến, multicast, kết nối thiết bị hoặc egress đặc thù | Giao thức có thể đi qua gateway chuẩn không? Phạm vi network cần mở tới đâu? |
| Runtime và compute | Runtime mới, kernel module, accelerator hoặc workload đặc biệt | Có image, node pool và cơ chế patch được hỗ trợ không? |
| Dữ liệu và lưu trữ | Database engine, storage class, locality hoặc retention đặc thù | Yêu cầu về durability, backup, encryption và recovery là gì? |
| Tuân thủ và vị trí dữ liệu | Data residency, phân vùng, audit hoặc kiểm soát truy cập bổ sung | Đây là yêu cầu bắt buộc nào và ai xác nhận? |
| Tích hợp hệ thống cũ | Legacy protocol, mainframe, broker hoặc identity provider riêng | Có adapter hoặc integration pattern dùng chung không? |
| Vòng đời và vận hành | Job dài hạn, xử lý batch, stateful service hoặc lịch chạy đặc biệt | Ai trực, cập nhật, backup và xử lý sự cố? |
| Quy trình delivery | Build cần toolchain riêng hoặc release cần approval bổ sung | Có thể mở rộng pipeline chuẩn bằng hook được quản lý không? |

Không nên coi việc một nhóm “muốn dùng công nghệ khác” là lý do đủ để cấp ngoại lệ. Hãy hỏi họ đang giải quyết vấn đề nào, tiêu chí thành công là gì, vì sao điểm mở rộng hiện tại không đáp ứng và phương án ít sai khác nhất là gì. Ngược lại, cũng không nên buộc nhóm chứng minh một công nghệ mới là cần thiết bằng những thủ tục không tương xứng với rủi ro của workload.

## Quy trình quyết định: cấu hình, mở rộng hay ngoại lệ

Trước khi tạo một lộ trình riêng, hãy đánh giá các lựa chọn theo thứ tự từ ít sai khác đến nhiều sai khác. Một nhu cầu ban đầu có thể được giải quyết bằng cách điều chỉnh tham số hoặc dùng một variant có sẵn; nếu không, có thể bổ sung extension point; chỉ khi các phương án đó không đáp ứng mới xem xét ngoại lệ hoặc một golden path mới.

```mermaid
flowchart TD
    A[Nhu cầu ứng dụng vượt phạm vi hiện tại] --> B[Làm rõ outcome và ràng buộc]
    B --> C{Có cấu hình được hỗ trợ?}
    C -->|Có| D[Dùng cấu hình chuẩn]
    C -->|Không| E{Có variant hoặc extension phù hợp?}
    E -->|Có| F[Dùng variant hoặc extension]
    E -->|Không| G{Nhu cầu có thể dùng chung?}
    G -->|Có| H[Đề xuất mở rộng golden path]
    G -->|Chưa / không| I[Thiết kế exception có kiểm soát]
    H --> J[Thiết kế, review và phát hành]
    I --> K[Đánh giá rủi ro và phê duyệt]
    K --> L[Triển khai với owner và thời hạn]
    J --> M[Đo kết quả và cập nhật phạm vi hỗ trợ]
    L --> M
    M --> N[Giữ, chuẩn hóa, thay thế hoặc kết thúc exception]
```

### Lựa chọn theo mức độ sai khác

| Lựa chọn | Khi phù hợp | Ví dụ | Chi phí duy trì |
| --- | --- | --- | --- |
| Cấu hình | Golden path đã có tham số và policy hỗ trợ | Tăng memory trong quota, chọn region được phép | Thấp nếu nằm trong giới hạn |
| Variant | Nền tảng đã hỗ trợ loại workload khác | Chọn worker thay vì HTTP service | Trung bình, được quản lý tập trung |
| Extension | Nhu cầu cần bổ sung hành vi nhưng vẫn giữ hợp đồng chính | Thêm build hook đã được sandbox và kiểm thử | Trung bình, phụ thuộc interface ổn định |
| Platform capability mới | Nhiều nhóm có nhu cầu tương tự | Thêm GPU profile hoặc managed streaming | Đầu tư ban đầu lớn, có thể giảm chi phí lặp lại |
| Exception riêng | Nhu cầu hẹp, đặc thù hoặc có thời hạn | Adapter cho hệ thống cũ trong giai đoạn chuyển đổi | Cao hơn trên mỗi workload, cần owner rõ |

Quyết định không nhất thiết phải theo một đường thẳng. Nếu một ngoại lệ riêng trở nên phổ biến, platform team có thể biến nó thành variant hoặc capability dùng chung. Nếu một variant không còn người dùng, có thể ngừng hỗ trợ theo quy trình deprecation.

## Khám phá nguyên nhân trước khi fork

Fork template hoặc tự triển khai pipeline có vẻ nhanh trong ngắn hạn, nhưng thường tạo thêm gánh nặng nâng cấp và vận hành. Trước khi rẽ nhánh, nhóm ứng dụng và platform team nên cùng kiểm tra:

1. **Outcome:** ứng dụng cần đạt kết quả gì? Ví dụ, xử lý 50.000 sự kiện/giây với p99 dưới 20 ms.
2. **Ràng buộc:** yêu cầu nào bắt buộc do nghiệp vụ, bảo mật, pháp lý hoặc hợp đồng hệ thống?
3. **Bằng chứng:** có benchmark, trace, log, threat model hoặc tài liệu kiến trúc hỗ trợ không?
4. **Giới hạn hiện tại:** điểm nào của golden path thực sự không đáp ứng? Có phải chỉ do cấu hình mặc định quá thấp hoặc tài liệu chưa rõ?
5. **Phương án:** cấu hình, extension, variant, capability dùng chung hay exception?
6. **Tác động vòng đời:** ai build, deploy, patch, monitor, backup, upgrade và xử lý sự cố?
7. **Đường quay lại:** điều kiện nào cho phép chuyển về golden path hoặc một variant được hỗ trợ trong tương lai?

Ví dụ, một service cần memory lớn hơn cấu hình mặc định. Nếu platform template đã hỗ trợ resource profile và quota phù hợp, đây là thay đổi cấu hình, không cần fork. Nếu workload cần GPU và node pool hiện chưa được hỗ trợ, đó có thể là một capability mới hoặc exception tùy số nhóm có nhu cầu và mức độ đầu tư. Nếu ứng dụng cần kernel module tùy biến trên production node, đây là sai khác có rủi ro cao, cần đánh giá bảo mật và vận hành kỹ hơn.

### Kiểm tra nhu cầu có thể tái sử dụng

Platform team nên tìm hiểu xem nhu cầu xuất hiện ở một ứng dụng hay nhiều nhóm. Một cuộc trao đổi ngắn với các team có workload tương tự có thể cho thấy một exception thực chất là một thiếu sót của golden path. Ngược lại, một yêu cầu chỉ xuất hiện trong một hệ thống legacy có thể không đáng để đưa thành tính năng dùng chung.

Có thể dùng các tiêu chí sau:

| Tiêu chí | Nghiêng về capability dùng chung | Nghiêng về exception riêng |
| --- | --- | --- |
| Số nhóm có nhu cầu | Nhiều nhóm hoặc roadmap có nhu cầu lặp lại | Một ứng dụng đặc thù |
| Mức độ ổn định | Yêu cầu có semantics rõ và ít thay đổi | Phụ thuộc hệ thống cũ hoặc điều kiện tạm thời |
| Khả năng chuẩn hóa | Có thể tạo interface và policy dùng chung | Mỗi lần cần xử lý riêng biệt |
| Chi phí hỗ trợ | Chi phí chung thấp hơn tổng chi phí tự làm | Chi phí sản phẩm hóa vượt lợi ích dự kiến |
| Rủi ro | Có thể kiểm soát qua guardrail chung | Cần chấp nhận rủi ro và ownership riêng |
| Thời hạn | Nhu cầu dài hạn | Chỉ cần trong giai đoạn chuyển đổi |

## Thiết kế escape hatch có kiểm soát

Escape hatch là cơ chế để ứng dụng rời một phần hoặc toàn bộ bước chuẩn khi có lý do hợp lệ. Cơ chế này cần dễ hiểu, có giới hạn và có thể quan sát. Một escape hatch tốt trả lời được: ai có thể dùng, được thay đổi điều gì, điều gì vẫn bắt buộc, ai phê duyệt, ai vận hành và khi nào phải xem xét lại.

### Xác định phạm vi được phép thay đổi

Hãy mô tả sai khác theo từng lớp thay vì gắn nhãn chung “custom deployment”. Ví dụ:

| Lớp | Sai khác có thể cho phép | Kiểm soát cần giữ |
| --- | --- | --- |
| Build | Dùng builder image hoặc build step riêng | Image provenance, scan, pin dependency và log build |
| Runtime | Chọn runtime profile hoặc resource class riêng | Patch policy, resource quota, image trust và workload identity |
| Network | Mở một luồng kết nối đặc thù | Egress allowlist, network segmentation và owner của endpoint |
| Storage | Chọn storage class hoặc database engine khác | Encryption, backup, retention, access control và recovery test |
| Deployment | Dùng controller hoặc rollout strategy khác | Approval, health check, rollback plan và audit |
| Observability | Dùng collector hoặc backend riêng | Tín hiệu tối thiểu, retention, alert ownership và incident routing |
| Security | Thêm cơ chế kiểm soát đặc thù | Không vô hiệu hóa baseline; ghi rõ control thay thế và người chấp nhận rủi ro |

Không nên cấp một quyền “bỏ qua golden path” chung cho toàn bộ pipeline. Hãy cấp quyền thay đổi theo capability hoặc trường cụ thể. Một team có thể được phép dùng custom build image nhưng vẫn phải dùng workload identity và audit chuẩn.

### Cung cấp extension point ổn định

Nếu nhiều nhu cầu tương tự, platform team nên tạo extension point có hợp đồng thay vì yêu cầu từng team fork. Extension point cần xác định input/output, quyền, timeout, version, sandbox, logging, failure behavior và cách kiểm thử.

Ví dụ, pipeline chuẩn có thể cung cấp các hook đã định nghĩa:

```yaml
pipeline:
  template: service-delivery
  version: "4"
  extensions:
    beforeBuild:
      type: approved-task
      ref: security/custom-codegen-check@2.1
    afterTest:
      type: approved-task
      ref: quality/contract-verification@1.4
```

Đây là ví dụ mô tả ý tưởng. Hợp đồng thực tế cần giới hạn nguồn extension, credential, network, resource và dữ liệu được truyền. Không nên cho hook tùy ý truy cập token của pipeline hoặc quyền quản trị cluster.

### Tách cấu hình riêng khỏi mã nguồn nền tảng

Một cấu hình riêng nên được biểu diễn bằng file khai báo có schema và validation, được version hóa cùng ứng dụng. Tránh sao chép toàn bộ template gốc rồi sửa tùy ý vì các bản fork sẽ khó nhận cập nhật bảo mật và cải tiến.

Ưu tiên theo thứ tự:

- tham số có schema;
- profile hoặc variant được hỗ trợ;
- extension point có version;
- module riêng gọi qua contract công khai;
- fork có owner, changelog và kế hoạch đồng bộ khi thực sự không còn cách khác.

Nếu cần fork, hãy ghi rõ upstream version, thay đổi riêng, patch đã bỏ qua, cách nhận security fix và người chịu trách nhiệm merge. Fork không có owner hoặc không theo dõi upstream sẽ nhanh trở thành một nền tảng không được hỗ trợ.

## Đánh giá rủi ro và giữ các guardrail bắt buộc

Sai khác có thể làm thay đổi attack surface, reliability, chi phí và khả năng phục hồi. Mức phê duyệt nên tương xứng với tác động, không chỉ với số lượng trường bị thay đổi.

### Đánh giá theo miền rủi ro

| Miền | Câu hỏi đánh giá | Bằng chứng hoặc biện pháp |
| --- | --- | --- |
| Security | Có thêm quyền, image, code, endpoint hoặc secret path nào không? | Threat model, image scan, identity scope, egress policy |
| Data protection | Dữ liệu nào được xử lý, lưu và truyền? | Classification, encryption, retention, backup và deletion policy |
| Reliability | Có thay đổi failure domain, dependency hoặc recovery path không? | SLO, load test, health check, rollback và recovery test |
| Operability | Ai trực, cập nhật, quan sát và xử lý sự cố? | Runbook, alert owner, on-call và patch schedule |
| Compliance | Có ảnh hưởng tới residency, audit hoặc kiểm soát bắt buộc không? | Policy mapping, evidence và phê duyệt của control owner |
| Cost | Chi phí compute, license, support và data transfer tăng bao nhiêu? | Estimate, quota, budget owner và cost allocation |
| Compatibility | Sai khác có phá vỡ API, template hoặc toolchain chung không? | Contract test, version pinning và migration plan |

Các guardrail thường cần giữ gồm:

- danh tính workload có thể xác minh và quyền theo least privilege;
- secret được lưu và cấp qua hệ thống quản lý secret được phê duyệt;
- mã nguồn và artifact có nguồn gốc, scan và quy trình phát hành phù hợp;
- audit cho hành động nhạy cảm và thay đổi production;
- mã hóa, phân loại dữ liệu và retention theo chính sách;
- network boundary, egress control và segmentation;
- telemetry tối thiểu để phát hiện sự cố và điều tra;
- owner chịu trách nhiệm, runbook và quy trình ứng phó.

Nếu một yêu cầu không thể đáp ứng guardrail hiện hành, cần xác định control thay thế có hiệu lực tương đương và người có thẩm quyền chấp nhận rủi ro. Một developer hoặc platform engineer không nên tự miễn trừ yêu cầu bảo mật, pháp lý hoặc compliance chỉ vì ứng dụng khó tích hợp.

### Phân loại mức rủi ro

Có thể dùng ba mức ban đầu để định hướng review:

| Mức | Đặc điểm | Ví dụ | Cách review |
| --- | --- | --- | --- |
| Thấp | Sai khác cấu hình trong giới hạn đã kiểm chứng | Tăng memory trong quota, thêm dashboard | Tự phục vụ, policy validation tự động |
| Trung bình | Thêm dependency hoặc extension có ảnh hưởng vận hành | Custom build task, storage class mới | Review platform owner và owner của control liên quan |
| Cao | Thay đổi quyền, network boundary, dữ liệu nhạy cảm hoặc production runtime | Kernel module, egress rộng, data residency riêng | Threat model, security/compliance review và risk acceptance có thẩm quyền |

Mức này chỉ là khung tham khảo. Tổ chức cần ánh xạ vào policy và quy trình phê duyệt thực tế. Nếu có rủi ro cao, thời hạn ngoại lệ và kế hoạch khôi phục cần được xác định trước khi triển khai.

## Hồ sơ ngoại lệ và trách nhiệm sở hữu

Một exception không nên chỉ tồn tại trong email, chat hoặc một ticket không có liên kết tới service. Nó cần được lưu cùng metadata của workload hoặc tham chiếu từ service catalog để người vận hành biết ứng dụng đang lệch khỏi chuẩn ở điểm nào.

Hồ sơ exception có thể gồm:

| Trường | Mục đích |
| --- | --- |
| `exception_id` | Định danh duy nhất để tham chiếu trong ticket, audit và catalog |
| `service_id` / `project_id` | Ứng dụng và phạm vi áp dụng |
| `requested_by` | Người hoặc workload yêu cầu |
| `owner_team` | Nhóm chịu trách nhiệm vận hành sai khác |
| `golden_path` và `version` | Lộ trình chuẩn đang được dùng làm baseline |
| `deviation` | Thành phần hoặc bước bị thay đổi |
| `business_reason` | Outcome và lý do kỹ thuật/nghiệp vụ |
| `risk_level` và `controls` | Rủi ro, guardrail giữ lại và control thay thế |
| `approvals` | Người hoặc vai trò đã review theo policy |
| `support_model` | Mức hỗ trợ của platform team và application team |
| `created_at`, `review_by`, `expires_at` | Ngày tạo, ngày xem xét và thời điểm hết hạn |
| `rollback_or_exit_plan` | Cách thu hồi sai khác hoặc chuyển về đường chuẩn |
| `status` | Requested, approved, active, review-due, expired hoặc closed |

Ví dụ record minh họa:

```yaml
apiVersion: platform.example/v1
kind: GoldenPathException
metadata:
  id: gpe-2026-0042
  serviceId: payments-event-worker
spec:
  goldenPath:
    id: container-worker
    version: "3.1"
  ownerTeam: payments-platform
  requestedBy: team:payments
  deviation:
    area: compute
    description: Use an approved GPU node pool for model inference
  businessReason:
    outcome: Meet inference latency target for payment risk scoring
    evidence: benchmark://payments/risk-model/run-2026-11
  risk:
    level: medium
    controls:
      - approved-image-only
      - workload-identity
      - namespace-isolation
      - gpu-quota
      - production-audit
  approvals:
    - role: platform-owner
      decision: approved
    - role: security-reviewer
      decision: approved
  supportModel: shared-with-explicit-ownership
  reviewBy: "2027-02-01"
  expiresAt: "2027-05-01"
  exitPlan: migrate-to-supported-gpu-worker-profile
  status: active
```

Record này chỉ minh họa cấu trúc thông tin, không phải schema chuẩn cho mọi tổ chức. Quyết định phê duyệt cần được lưu bằng identity có thể xác minh và audit trail. `expiresAt` không nên chỉ là ngày ghi chú; hệ thống cần có cơ chế nhắc, cảnh báo và xử lý khi quá hạn.

### Ranh giới trách nhiệm

| Hoạt động | Application team | Platform team | Security / control owner |
| --- | --- | --- | --- |
| Nêu nhu cầu và bằng chứng | Chịu trách nhiệm | Hỗ trợ phân tích | Tham vấn khi có ràng buộc |
| Đề xuất thiết kế sai khác | Chịu trách nhiệm | Đánh giá khả năng tái sử dụng và hỗ trợ | Review control liên quan |
| Duy trì extension hoặc fork riêng | Chịu trách nhiệm nếu đã nhận ownership | Cung cấp contract và hỗ trợ trong phạm vi đã công bố | Kiểm tra guardrail khi cần |
| Phê duyệt policy exception | Cung cấp thông tin và chấp nhận trách nhiệm ứng dụng | Không tự miễn trừ control ngoài thẩm quyền | Người có thẩm quyền quyết định |
| Vận hành và incident | Theo support model đã thống nhất | Hỗ trợ phần platform-owned | Tham gia theo loại sự cố |
| Review và kết thúc exception | Cập nhật tình trạng và kế hoạch chuyển đổi | Theo dõi catalog và khả năng chuẩn hóa | Xác nhận control được khôi phục hoặc thay thế |

Support model phải nói rõ platform team hỗ trợ tới đâu. Nếu application team tự vận hành một database engine riêng, họ cần chịu trách nhiệm patch, backup, recovery và on-call tương ứng. Nếu platform team vẫn vận hành control plane hoặc network, ranh giới đó cần được ghi rõ để tránh khoảng trống khi có sự cố.

## Quản lý vòng đời của sai khác

Exception nên có vòng đời, không phải một quyết định vĩnh viễn không được xem xét. Nhu cầu ứng dụng, công nghệ và golden path đều thay đổi. Một sai khác hợp lý hôm nay có thể trở thành capability dùng chung vào quý sau, hoặc trở nên không cần thiết khi hệ thống legacy được thay thế.

Một vòng đời điển hình:

```mermaid
stateDiagram-v2
    [*] --> Requested
    Requested --> UnderReview
    UnderReview --> Rejected
    UnderReview --> Approved
    Approved --> Active
    Active --> ReviewDue
    ReviewDue --> Active: renew with evidence
    ReviewDue --> Standardized: add supported capability
    ReviewDue --> Migration: golden path now covers need
    ReviewDue --> Expired: no valid renewal
    Migration --> Closed
    Standardized --> Closed
    Expired --> Closed: controls restored or service retired
    Rejected --> [*]
    Closed --> [*]
```

Các bước vận hành:

1. **Request:** nhóm ứng dụng mô tả outcome, phạm vi, sai khác và thời hạn cần thiết.
2. **Triage:** platform team kiểm tra cấu hình, variant và extension hiện có; xác định có thể xử lý như nhu cầu dùng chung không.
3. **Review:** owner đánh giá rủi ro, support model, chi phí, guardrail và kế hoạch thoát.
4. **Approve:** người có thẩm quyền phê duyệt đúng phạm vi; ghi lại quyết định và điều kiện.
5. **Activate:** catalog và pipeline ghi nhận exception; policy thực thi các giới hạn đã thống nhất.
6. **Operate:** theo dõi SLO, chi phí, incident, drift và tình trạng control.
7. **Review:** trước ngày review, xác minh nhu cầu còn tồn tại, rủi ro và bằng chứng vận hành.
8. **Close:** chuẩn hóa, migrate về golden path, thay thế bằng variant hoặc kết thúc workload.

### Gia hạn cần có bằng chứng

Không nên tự động gia hạn chỉ vì exception vẫn đang hoạt động. Hồ sơ review cần trả lời:

- nhu cầu ban đầu còn tồn tại không;
- có golden path hoặc extension mới đáp ứng được chưa;
- có incident, policy violation hoặc thay đổi rủi ro nào không;
- chi phí vận hành và support có còn hợp lý không;
- owner và on-call còn đúng không;
- control có được thực hiện đầy đủ không;
- thời hạn mới và điều kiện đóng exception là gì.

Nếu exception quá hạn, hành động phù hợp tùy mức rủi ro và policy: chặn tạo mới, yêu cầu review khẩn, giới hạn môi trường hoặc lập kế hoạch migrate. Không nên xóa tài nguyên production tự động chỉ vì metadata hết hạn nếu việc đó có thể gây gián đoạn; cần quy trình xử lý an toàn và owner chịu trách nhiệm.

## Giữ khả năng quay lại golden path

Ngay từ lúc thiết kế sai khác, hãy xác định điều kiện để chuyển về lộ trình chuẩn. Một exit plan tốt có thể gồm:

- chuẩn hóa interface để ứng dụng không phụ thuộc trực tiếp vào chi tiết của provider riêng;
- tách cấu hình đặc thù khỏi logic nghiệp vụ;
- pin version của template, runtime và dependency;
- duy trì migration script hoặc adapter nếu cần chuyển dữ liệu;
- xác định thời gian downtime và kế hoạch rollback;
- kiểm thử compatibility và khôi phục trước khi cutover;
- ghi nhận owner, milestone và điều kiện hoàn tất.

Ví dụ, một ứng dụng dùng database engine riêng vì golden path chưa hỗ trợ một tính năng. Nếu platform team phát hành managed database profile đáp ứng yêu cầu, nhóm ứng dụng có thể migrate theo từng môi trường: development, staging rồi production. Trước khi chuyển, cần kiểm tra semantics transaction, backup, replication, performance và khả năng rollback. Sau khi hoàn tất, exception được đóng và metadata catalog được cập nhật.

Đừng yêu cầu mọi sai khác phải quay về một golden path duy nhất. Có những workload đặc thù sẽ luôn cần một variant riêng. Điều cần thiết là variant đó có owner, contract, mức hỗ trợ và guardrail rõ, thay vì tồn tại như một fork không được quản lý.

## Quan sát sai khác và đưa dữ liệu trở lại sản phẩm nền tảng

Exception là nguồn dữ liệu về những gì golden path chưa đáp ứng. Nếu nhiều nhóm cùng yêu cầu một runtime, network pattern hoặc bước pipeline, platform team có thể xem đó là tín hiệu để cải tiến sản phẩm.

Các chỉ số nên theo dõi:

| Chỉ số | Ý nghĩa | Cách sử dụng |
| --- | --- | --- |
| Exception rate | Tỷ lệ workload đủ điều kiện cần sai khác | Xác định phạm vi golden path còn thiếu |
| Exception category | Nhóm lý do như runtime, network, data, performance | Nhận diện nhu cầu lặp lại |
| Time to decision | Thời gian từ request tới quyết định | Đánh giá độ rõ của quy trình và khả năng phản hồi |
| Exception age | Tuổi của exception đang active | Tìm sai khác tồn tại quá lâu |
| Overdue rate | Tỷ lệ exception quá hạn review | Đo chất lượng governance |
| Control compliance | Tỷ lệ exception duy trì guardrail bắt buộc | Phát hiện rủi ro vận hành và bảo mật |
| Cost per exception | Chi phí hỗ trợ và vận hành bổ sung | So sánh capability dùng chung với ngoại lệ riêng |
| Rejoin rate | Tỷ lệ exception được đóng sau khi migrate hoặc chuẩn hóa | Đo hiệu quả của lộ trình quay lại |
| Repeat request | Số nhóm yêu cầu cùng một sai khác | Ưu tiên đầu tư vào golden path mới |

Không nên đặt mục tiêu exception rate bằng zero. Một tỷ lệ thấp có thể là dấu hiệu golden path phù hợp, nhưng cũng có thể do quy trình xin ngoại lệ quá khó hoặc developer không báo cáo và tự xây giải pháp ngoài kiểm soát. Cần đọc số liệu cùng khảo sát, ticket, audit và quan sát repository/pipeline theo chính sách tổ chức.

### Biến ngoại lệ lặp lại thành năng lực dùng chung

Khi có nhiều request tương tự, platform team có thể:

1. Nhóm các exception theo nhu cầu và loại workload.
2. Xác minh các nhóm có cùng semantics hay chỉ giống tên.
3. Ước lượng tổng chi phí hiện tại của các giải pháp riêng.
4. Thiết kế capability hoặc variant có contract ổn định.
5. Xác định guardrail, quota, SLO, support tier và owner.
6. Thử nghiệm với một số nhóm đang có exception.
7. Công bố lộ trình migrate và deprecate giải pháp riêng khi phù hợp.

Việc chuẩn hóa không nên chỉ chuyển code riêng vào một template chung. Cần kiểm tra xem capability mới có thực sự làm giảm gánh nặng cho developer và platform team hay chỉ chuyển độ phức tạp sang một lớp khác.

## Ví dụ: workload cần GPU ngoài golden path container worker

Một team xây dựng worker xử lý sự kiện rủi ro thanh toán. Golden path `container-worker` hiện hỗ trợ CPU workload trên node pool chuẩn, nhưng mô hình suy luận mới cần GPU để đạt latency mục tiêu. Team đã benchmark và xác nhận tăng CPU hoặc tối ưu batch không đáp ứng yêu cầu.

Quy trình xử lý có thể như sau:

1. **Làm rõ outcome:** p99 inference latency, throughput, độ sẵn sàng và chi phí trên mỗi nghìn request.
2. **Kiểm tra lựa chọn chuẩn:** xác nhận template đã có resource profile, quota và runtime phù hợp chưa; kiểm tra có GPU profile được quản lý không.
3. **Xác định sai khác:** cần node pool GPU, image đã kiểm chứng và scheduling constraint riêng.
4. **Đánh giá rủi ro:** image provenance, workload identity, namespace isolation, network egress, quota, patching driver và khả năng khôi phục.
5. **Chọn phương án:** nếu nhiều team có nhu cầu inference, đề xuất capability `gpu-worker`; trong giai đoạn thử nghiệm có thể cấp exception giới hạn cho project và môi trường development/staging.
6. **Phê duyệt:** platform owner và security reviewer xác nhận phạm vi, control và thời hạn; owner ứng dụng nhận trách nhiệm vận hành model và on-call theo support model.
7. **Triển khai:** policy chỉ cho phép image đã duyệt, node pool cụ thể, quota GPU và workload identity giới hạn; audit ghi nhận các thay đổi.
8. **Theo dõi:** đo latency, GPU utilization, cost, failure, incident và exception age.
9. **Chuẩn hóa:** nếu capability có giá trị cho nhiều team, platform team phát hành GPU worker profile có tài liệu, quota, SLO và support tier; ứng dụng migrate khỏi exception tạm thời.

Nếu chỉ một workload có yêu cầu này và chi phí duy trì profile chung quá lớn, exception riêng có thể tiếp tục tồn tại với owner và review date. Quyết định cần dựa trên giá trị, rủi ro và chi phí vòng đời, không chỉ dựa vào việc công nghệ đó mới hay khác biệt.

## Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách xử lý |
| --- | --- | --- |
| Coi golden path là bắt buộc cho mọi workload | Nhóm ứng dụng bị ép vào thiết kế không phù hợp hoặc tìm đường vòng | Công bố phạm vi và hỗ trợ các variant hợp lý |
| Fork ngay khi gặp giới hạn đầu tiên | Tạo thêm pipeline và template khó nâng cấp | Kiểm tra cấu hình, extension và capability dùng chung trước |
| Dùng một cờ `skip_policy` hoặc `custom=true` | Mất khả năng kiểm soát phạm vi sai khác | Khai báo deviation theo capability và policy cụ thể |
| Chỉ ghi exception trong chat hoặc ticket | Mất ownership, thời hạn và lịch sử review | Liên kết hồ sơ exception với service catalog và audit |
| Không có ngày review hoặc exit plan | Sai khác tạm thời trở thành mặc định vĩnh viễn | Bắt buộc owner, review date và điều kiện kết thúc |
| Platform team phê duyệt mọi rủi ro thay cho control owner | Quyết định vượt thẩm quyền và trách nhiệm không rõ | Định tuyến review tới người có thẩm quyền theo loại rủi ro |
| Không xác định ai trực và patch | Sự cố xảy ra nhưng không có nhóm chịu trách nhiệm | Công bố support model và RACI trước khi active |
| Đếm exception rate thấp là thành công tuyệt đối | Che giấu nhu cầu chưa được đáp ứng và shadow platform | Kết hợp telemetry, khảo sát, ticket và audit |
| Chuẩn hóa mà không có migration plan | Ứng dụng bị gián đoạn hoặc không thể quay lại | Có adapter, rollout theo môi trường và rollback |
| Gia hạn tự động không review | Rủi ro và chi phí tích lũy mà không được đánh giá | Gia hạn dựa trên bằng chứng và phê duyệt lại khi cần |

## Checklist trước khi cho phép rời golden path

Trước khi đưa một sai khác vào production, nhóm ứng dụng và platform team nên xác nhận:

- outcome và ràng buộc kỹ thuật/nghiệp vụ được mô tả rõ;
- cấu hình, variant và extension hiện có đã được đánh giá;
- sai khác được giới hạn theo resource, environment, operation và thời gian;
- có owner chịu trách nhiệm vận hành, support và incident;
- security, data, reliability, compliance và cost đã được đánh giá phù hợp;
- guardrail bắt buộc được giữ hoặc có control thay thế được người có thẩm quyền chấp nhận;
- hồ sơ exception có lý do, bằng chứng, approval, review date và expiry;
- pipeline/policy có thể kiểm tra sai khác và ngăn mở rộng ngoài phạm vi;
- telemetry, runbook, rollback và recovery đã được chuẩn bị;
- có điều kiện để chuẩn hóa, migrate hoặc đóng exception;
- kết quả được đưa trở lại roadmap golden path khi nhu cầu có tính lặp lại.

Golden path có giá trị khi nó giúp phần lớn ứng dụng đi nhanh trên một con đường được hỗ trợ, đồng thời cho phép những nhu cầu đặc thù có cách rẽ hợp lý. Cơ chế rời lộ trình chuẩn cần làm rõ phạm vi sai khác, trách nhiệm, guardrail và vòng đời. Khi exception được ghi nhận và quan sát có hệ thống, mỗi trường hợp trở thành bằng chứng để tổ chức quyết định nên giữ một giải pháp riêng hay đầu tư mở rộng nền tảng cho nhiều nhóm hơn.
