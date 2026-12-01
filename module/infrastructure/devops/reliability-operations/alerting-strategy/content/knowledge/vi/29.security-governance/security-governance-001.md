# Phân quyền tạo quy tắc, thay đổi định tuyến và tạm tắt

Quyền chỉnh sửa cảnh báo có thể ảnh hưởng trực tiếp tới khả năng phát hiện sự cố. Một người có thể vô tình làm ngưỡng quá cao, chuyển page sang một receiver không được theo dõi hoặc tạo silence quá rộng khiến đội trực không nhận được tín hiệu quan trọng. Vì vậy, hệ thống cảnh báo cần được quản trị như một phần của hạ tầng production: mỗi hành động có phạm vi quyền rõ ràng, có người chịu trách nhiệm, có dấu vết kiểm toán và có cách khôi phục.

Trong `DEVOPS_ALERTING_STRATEGY`, cảnh báo phải phản ánh sức khỏe dịch vụ, SLO và tác động tới người dùng; đồng thời được grouping, inhibition và routing để đưa đúng tín hiệu tới đúng đội trực. Phân quyền cần bảo đảm người sở hữu dịch vụ có thể duy trì rule của mình, người quản trị nền tảng kiểm soát cấu hình dùng chung, người thay đổi tuyến gửi có mức kiểm soát tương xứng với phạm vi ảnh hưởng, và người trực có thể tạm ức chế nhiễu trong giới hạn an toàn.

Sau bài học này, người học có thể:

- Phân biệt quyền tạo/sửa rule, quyền thay đổi routing và quyền tạo silence hoặc tắt rule.
- Thiết kế vai trò theo least privilege, separation of duties và phạm vi service/environment.
- Xác định thay đổi nào cần review, phê duyệt kép hoặc quy trình khẩn cấp.
- Giới hạn silence bằng matcher, lý do, owner và thời hạn tự hết hiệu lực.
- Quản lý thay đổi cấu hình qua version control, CI validation, triển khai có kiểm soát và rollback.
- Kiểm tra audit log, rà soát quyền định kỳ và phát hiện hành vi tắt cảnh báo không phù hợp.

## 1. Tách quyền theo loại hành động

Không nên gộp mọi thao tác trong hệ thống cảnh báo vào một quyền “quản lý alert”. Tạo rule, sửa tuyến nhận thông báo và tạm tắt cảnh báo có mức rủi ro khác nhau.

| Hành động | Tác động | Rủi ro nếu cấp quá rộng |
|---|---|---|
| Tạo hoặc sửa alert rule | Thay đổi điều kiện phát hiện, severity, nhãn và runbook | Bỏ sót sự cố, tạo page giả hoặc đổi owner |
| Thay đổi route/receiver | Thay đổi đội nhận, kênh nhận, thứ tự match và fallback | Page bị gửi sai nơi, gửi vào endpoint không hoạt động hoặc thất lạc |
| Tạo silence | Tạm ngừng notification của các alert khớp matcher trong khoảng thời gian | Che khuất cảnh báo thật nếu matcher rộng hoặc thời hạn quá dài |
| Tắt rule hoặc integration | Ngừng đánh giá hoặc ngừng chuyển tiếp một nhóm tín hiệu | Mất khả năng phát hiện trên phạm vi lớn và khó nhận ra nếu không có giám sát độc lập |
| Thay đổi quyền người dùng/service account | Mở rộng khả năng sửa rule, route hoặc silence | Leo thang đặc quyền và thay đổi không được kiểm soát |

Một silence thường chỉ ngăn notification; rule vẫn được đánh giá và alert có thể vẫn ở trạng thái firing. Tắt rule có thể khiến điều kiện không còn được đánh giá. Ngắt receiver hoặc integration có thể làm mất đường truyền của nhiều alert. Giao diện có thể đặt tên thao tác khác nhau, vì vậy chính sách cần dựa trên tác động thực tế, không chỉ dựa trên tên nút bấm.

## 2. Nguyên tắc thiết kế quyền

### Least privilege — chỉ cấp quyền cần thiết

Người dùng chỉ được thao tác trên dịch vụ, môi trường và loại tài nguyên cần cho công việc. Người sở hữu `checkout` có thể sửa rule của `checkout` trong phạm vi được giao nhưng không mặc nhiên có quyền sửa route gốc, receiver dùng chung hoặc rule của dịch vụ khác. Người trực có thể tạo silence giới hạn cho alert trong ca trực nhưng không cần quyền thay đổi cấu hình routing toàn cục.

### Separation of duties — tách người đề xuất và người phê duyệt

Thay đổi có phạm vi ảnh hưởng lớn cần người thứ hai review hoặc approve. Người viết rule không tự phê duyệt thay đổi route gốc có thể chuyển page của nhiều dịch vụ. Người tạo silence dài hoặc silence trên diện rộng cần một người có trách nhiệm xác nhận lý do và phạm vi. Với thay đổi nhỏ, ít rủi ro trong service scope, quy trình có thể nhẹ hơn nhưng vẫn lưu danh tính và lịch sử.

### Phạm vi rõ ràng và mặc định từ chối

Quyền nên gắn với các thuộc tính như `service`, `team`, `environment`, `region`, `resource_type` và `action`. Nếu thiếu thông tin phạm vi hoặc không có policy cho hành động, từ chối thay đổi và yêu cầu cấp quyền phù hợp. Không dùng tài khoản dùng chung để né kiểm soát danh tính.

### Quyền tạm thời và có thể thu hồi

Quyền quản trị cao nên được cấp theo thời gian hoặc theo nhiệm vụ, có lý do và ngày hết hạn. Sau khi hoàn tất thay đổi khẩn cấp, thu hồi quyền tăng cường và kiểm tra lại cấu hình. Không để quyền admin tạm thời trở thành quyền thường trực.

## 3. Vai trò và trách nhiệm

Một mô hình vai trò thực tế có thể gồm các nhóm sau. Tên vai trò chỉ là ví dụ; ánh xạ sang nhóm IdP, RBAC hoặc policy engine của tổ chức.

| Vai trò | Quyền thường được cấp | Trách nhiệm và giới hạn |
|---|---|---|
| Service owner / Alert author | Tạo và sửa rule trong service scope; sửa annotation, dashboard và runbook liên quan | Chịu trách nhiệm ngữ nghĩa alert, SLO và người nhận; không tự sửa route toàn cục |
| Rule reviewer | Review nội dung rule, nhãn, ngưỡng và test; approve theo phạm vi được giao | Kiểm tra tác động và khả năng hành động; không nhất thiết có quyền deploy trực tiếp |
| Platform alert administrator | Quản lý cấu hình dùng chung, route gốc, receiver, integration và policy | Chịu trách nhiệm an toàn của đường truyền; thay đổi lớn cần review/approval |
| On-call responder | Xem alert/incident, xác nhận xử lý, tạo silence hẹp và ngắn hạn theo policy | Không được tắt rule hoặc thay route toàn cục chỉ để giảm page trong ca trực |
| Incident commander | Điều phối sự cố, phê duyệt suppression khẩn cấp trong phạm vi incident | Ghi lý do, thời hạn và điều kiện kết thúc; bảo đảm impact alert còn được theo dõi |
| Security / Audit | Đọc policy, audit log, lịch sử thay đổi và quyền truy cập | Kiểm tra tuân thủ và điều tra; không cần quyền sửa cấu hình production |
| Automation service account | Thực hiện đúng thao tác mà pipeline hoặc integration cần | Dùng identity riêng, quyền giới hạn, credential có vòng đời và audit riêng |

Không nhất thiết tạo một nhóm riêng cho từng vai trò nếu tổ chức nhỏ. Tuy nhiên, cần giữ sự phân biệt về trách nhiệm: ai đề xuất, ai review, ai triển khai, ai thực hiện silence và ai kiểm tra lịch sử. Khi một người phải kiêm nhiều vai trò trong ca khẩn cấp, ghi rõ ngoại lệ và hậu kiểm sau sự cố.

## 4. Ma trận quyền cho ba loại thao tác chính

Ma trận dưới đây là điểm khởi đầu để xây policy. Tổ chức có thể điều chỉnh theo quy mô, nhưng cần giữ quyền sửa routing và tắt rule ở mức kiểm soát cao hơn quyền sửa rule trong một service.

| Vai trò | Tạo/sửa rule service | Thay đổi route service | Thay route gốc/receiver chung | Tạo silence hẹp | Tạo silence rộng/dài | Tắt rule/integration |
|---|---:|---:|---:|---:|---:|---:|
| Service owner | Có | Đề xuất | Không | Có theo policy | Cần approve | Không |
| Rule reviewer | Review/approve | Review/approve | Review theo phân công | Có thể review | Approve nếu được ủy quyền | Không |
| Platform alert admin | Có | Có | Có, theo approval | Có | Có, theo approval | Chỉ khi được ủy quyền và có kiểm soát |
| On-call responder | Không hoặc sửa qua PR khẩn cấp | Không | Không | Có, TTL ngắn | Không | Không |
| Incident commander | Không mặc định | Phê duyệt khẩn cấp | Phê duyệt theo quy trình break-glass | Có | Chỉ trong incident, có hậu kiểm | Chỉ theo quy trình khẩn cấp |
| Security/Audit | Đọc | Đọc | Đọc | Đọc | Đọc | Đọc |
| CI/CD service account | Deploy bản đã approve | Deploy bản đã approve | Deploy pipeline được bảo vệ | Không mặc định | Không | Không mặc định |

“Có” trong bảng không có nghĩa là quyền vô hạn. Ví dụ, quyền tạo silence hẹp phải giới hạn matcher, duration, môi trường và số lượng alert. Quyền sửa rule service phải giới hạn folder/project hoặc label scope tương ứng.

## 5. Áp dụng RBAC và ABAC cho phạm vi dịch vụ

RBAC (Role-Based Access Control) gán quyền theo vai trò. ABAC (Attribute-Based Access Control) bổ sung điều kiện dựa trên thuộc tính của người dùng, tài nguyên và ngữ cảnh. Có thể dùng RBAC để xác định nhóm `service-owner` có quyền chỉnh sửa rule; dùng ABAC để chỉ cho phép khi `resource.service` thuộc danh sách dịch vụ mà người đó sở hữu và `resource.environment` là môi trường được phép.

Ví dụ policy dạng giả mã:

```yaml
policy:
  role: service-alert-author
  actions:
    - alert_rule.create
    - alert_rule.update
  resource_scope:
    service: "owned_services"
    environment:
      - development
      - staging
      - production
  conditions:
    require_change_record: true
    require_valid_owner_team: true
    deny_global_route_changes: true
```

Đây là mô hình minh họa, không phải cú pháp policy dùng trực tiếp cho mọi sản phẩm. Khi triển khai, cần ánh xạ sang permission model thực tế và xác nhận cách hệ thống xử lý folder, label, project, organization, inherited permission và service account.

Các điểm cần kiểm tra:

- Quyền ở folder cha có vô tình cấp quyền cho toàn bộ folder con không?
- Một người có thể sửa label `service` để đưa rule ra ngoài phạm vi sở hữu không?
- Người dùng có thể tự thêm mình vào nhóm reviewer hoặc admin không?
- Service account có thể gọi API sửa receiver hoặc silence ngoài scope không?
- Quyền read có để lộ endpoint, thông tin nội bộ hoặc nội dung nhạy cảm trong annotation không?
- Khi người dùng rời đội hoặc đổi vai trò, quyền cũ có được thu hồi đúng hạn không?

Không chỉ kiểm tra quyền trên giao diện. Cần kiểm tra cả API, provisioning, Terraform/GitOps và token của service account vì những đường này có thể có permission riêng.

## 6. Quản trị quyền tạo và sửa alert rule

Rule quyết định tín hiệu nào được phát hiện. Service owner cần đủ quyền để cập nhật ngưỡng và ngữ nghĩa cảnh báo khi dịch vụ thay đổi, nhưng mỗi rule production phải có owner, severity, phạm vi, mô tả hành động và runbook.

Một thay đổi rule nên đi qua các bước:

1. Người sở hữu tạo PR hoặc change request, nêu lý do và tình huống sự cố/SLI cần giải quyết.
2. CI kiểm tra cú pháp, tên rule, nhãn bắt buộc, severity, owner, URL runbook và quy tắc naming.
3. Unit/rule test chạy với fixture bình thường, lỗi, phục hồi và dữ liệu biên.
4. Reviewer kiểm tra ngưỡng, cửa sổ thời gian, volume guard, `for`, grouping label và nguy cơ false page/missed alert.
5. Người có quyền approve xác nhận phạm vi production; pipeline dùng service identity để triển khai phiên bản đã review.
6. Sau triển khai, kiểm tra alert state, notification, routing và metric chất lượng; có thể rollback về phiên bản trước.

Không để một rule production không có owner hoặc runbook. Nếu rule tạm thời được tạo để điều tra, phải ghi thời điểm review/xóa và người chịu trách nhiệm chuyển nó thành rule chính thức hoặc loại bỏ.

## 7. Quản trị thay đổi định tuyến và receiver

Routing có thể ảnh hưởng nhiều dịch vụ cùng lúc. Thay đổi `group_by`, matcher, thứ tự route, `continue`, receiver mặc định, fallback hoặc contact point có thể làm thay đổi nơi nhận page mà không thay đổi alert rule. Do đó, quyền sửa route gốc và receiver chung nên thuộc nhóm platform alert administrator hoặc nhóm được ủy quyền rõ ràng.

Thay đổi routing cần mô tả:

- Alert hoặc service nào bị ảnh hưởng; matcher mới và cũ khác nhau ra sao.
- Receiver trước/sau thay đổi và ai trực kênh nhận đó.
- Có thay đổi route cha, route con, thứ tự đánh giá hoặc fallback không.
- Alert không match route mới sẽ đi đâu; có receiver dự phòng được giám sát không.
- Grouping có làm trễ page khẩn cấp hoặc gộp các vùng/dịch vụ không liên quan không.
- Cách kiểm thử notification và rollback nếu receiver không nhận được.

Ví dụ thay đổi một route service cần được giới hạn trong nhánh của service:

```yaml
route:
  receiver: platform-default
  routes:
    - matchers:
        - 'service="checkout"'
        - 'environment="production"'
      receiver: checkout-oncall
      group_by: [alertname, service, region]
```

Đoạn cấu hình chỉ minh họa phạm vi. Cú pháp matcher và kế thừa route phụ thuộc phiên bản Alertmanager hoặc sản phẩm đang dùng. Trước khi triển khai, kiểm tra route tree đầy đủ, default receiver, route order và hành vi khi nhãn bị thiếu. Không cho phép một service owner thay receiver mặc định hoặc sửa nhánh của dịch vụ khác chỉ vì có thể sửa file cấu hình chung.

Với thay đổi route dùng chung, nên có hai người: người đề xuất và người review/approve độc lập. Pipeline cần kiểm tra config và chạy routing test cho alert match, non-match, nhiều matcher cùng khớp, fallback và receiver unavailable.

## 8. Quản trị silence và tạm tắt cảnh báo

Silence là cơ chế tạm ngừng notification cho các alert khớp matcher trong khoảng thời gian. Nó hữu ích khi bảo trì, điều tra một alert nhiễu đã xác nhận hoặc xử lý một incident có nhiều triệu chứng. Silence không nên được dùng như cách sửa lâu dài cho rule sai.

Một silence hợp lệ cần có:

- **Matcher hẹp:** chỉ đúng alert/service/environment/region cần tạm ức chế; tránh matcher rỗng hoặc chỉ khớp `severity` chung.
- **Lý do:** mô tả bảo trì, incident hoặc điều kiện khiến notification tạm thời không cần thiết.
- **Người tạo:** danh tính cá nhân hoặc service account được ủy quyền; không dùng tài khoản chung.
- **Thời hạn:** `startsAt` và `endsAt` cụ thể; duration ngắn nhất đủ cho công việc.
- **Tham chiếu:** change ID, incident ID hoặc ticket nếu quy trình yêu cầu.
- **Người chịu trách nhiệm:** người theo dõi silence và kiểm tra khi hết hạn.

Ví dụ bản ghi silence minh họa:

```yaml
silence:
  matchers:
    - name: alertname
      value: CheckoutSyntheticProbeFailed
      isRegex: false
  startsAt: "2026-12-01T22:00:00Z"
  endsAt: "2026-12-01T22:30:00Z"
  createdBy: "oncall-user-42"
  comment: "Bảo trì synthetic probe theo CHG-1842"
```

Tên field có thể khác giữa Alertmanager API và các sản phẩm quản lý alert; ví dụ này diễn tả thông tin cần quản trị, không thay thế schema API chính thức. Không đưa credential, URL có token hoặc dữ liệu khách hàng vào comment.

### Phân biệt silence, mute timing và disable rule

| Cơ chế | Tác động | Khi nào dùng | Kiểm soát cần có |
|---|---|---|---|
| Silence | Tạm ngừng notification của alert khớp matcher | Bảo trì hoặc xử lý nhiễu có phạm vi và thời hạn cụ thể | Matcher hẹp, owner, lý do, TTL và audit |
| Mute timing | Không gửi notification trong lịch thời gian định trước | Cửa sổ bảo trì hoặc thời gian không cần page theo chính sách đã thống nhất | Lịch, timezone, ngày áp dụng, ngoại lệ cho page quan trọng và review |
| Disable alert rule | Ngừng đánh giá rule hoặc ngừng tạo alert tùy hệ thống | Chỉ khi rule đã lỗi thời, thay thế hoặc cần ngừng khẩn cấp có kiểm soát | Approval, change record, thời hạn, giám sát thay thế và rollback |
| Disable receiver/integration | Ngừng chuyển tiếp một nhóm hoặc toàn bộ notification | Chỉ khi xử lý sự cố integration hoặc thay đổi endpoint có kế hoạch | Owner, phương án receiver thay thế, kiểm thử delivery và thời hạn |

Không coi các cơ chế này tương đương. Nếu một rule đang sai, tạo silence vô thời hạn chỉ che triệu chứng và để lỗi cấu hình tồn tại. Nếu receiver lỗi, silence alert không sửa được đường truyền; cần cảnh báo độc lập về delivery pipeline.

### Giới hạn thời hạn và phạm vi

Đặt duration tối đa theo policy, ví dụ silence do on-call tạo có TTL ngắn; silence dài hơn cần approval. Đây là giá trị chính sách nội bộ cần xác định theo mức độ rủi ro, không phải con số mặc định của mọi hệ thống. Hệ thống nên cảnh báo khi silence rộng, kéo dài, không có owner hoặc sắp hết hạn trong khi alert vẫn firing.

Tránh silence bằng matcher quá chung như `environment=production` hoặc `severity=page` nếu không có phê duyệt đặc biệt. Một silence trên production có thể che alert của nhiều service và vùng. Ưu tiên matcher `alertname`, `service`, `region` và dependency cụ thể; xác minh số alert đang match trước khi lưu.

## 9. Quy trình phê duyệt theo mức rủi ro

Không phải mọi thay đổi đều cần cùng một quy trình. Phân loại theo phạm vi và tác động:

| Mức rủi ro | Ví dụ | Kiểm soát phù hợp |
|---|---|---|
| Thấp | Sửa summary/runbook, thêm annotation, điều chỉnh warning trong dev/staging | Một reviewer hoặc review tự động; audit thay đổi |
| Trung bình | Sửa threshold production của một service, đổi service route trong nhánh riêng | Service owner đề xuất, reviewer độc lập approve, CI test và canary |
| Cao | Sửa root route, default receiver, contact point dùng chung, thay matcher ảnh hưởng nhiều service | Hai người approve, platform owner, routing regression suite và kế hoạch rollback |
| Rất cao/khẩn cấp | Tạm tắt rule page quan trọng, disable integration, silence phạm vi rộng trong incident | Break-glass có lý do, người chỉ huy hoặc người được ủy quyền phê duyệt, TTL ngắn, thông báo và hậu kiểm bắt buộc |

Quy trình cần nêu rõ ai có quyền phê duyệt từng mức, ai thực hiện deploy và ai kiểm tra sau thay đổi. Một PR được merge không tự chứng minh thay đổi hoạt động đúng; cần xác nhận notification thực tế ở receiver thử nghiệm hoặc canary phù hợp.

## 10. Break-glass cho tình huống khẩn cấp

Trong sự cố nghiêm trọng, có thể cần quyền tạm thời vượt quy trình thông thường, ví dụ chuyển receiver khi kênh hiện tại ngừng hoạt động hoặc silence một alert lặp gây cản trở xử lý. Break-glass phải là ngoại lệ có kiểm soát, không phải đường tắt thường ngày.

Quy trình tối thiểu:

1. Xác định sự cố, tác động khách hàng và lý do không thể chờ quy trình thông thường.
2. Người có quyền break-glass xác nhận phạm vi và hành động; nếu không thể có người thứ hai ngay lập tức, ghi rõ lý do và yêu cầu hậu kiểm.
3. Dùng identity cá nhân có MFA hoặc cơ chế xác thực mạnh; không chia sẻ mật khẩu admin.
4. Chỉ cấp quyền cần thiết và thời hạn ngắn; mọi thao tác phải tạo audit event.
5. Giữ đường cảnh báo thay thế hoặc người theo dõi thủ công nếu phải disable một tín hiệu quan trọng.
6. Sau khi ổn định, thu hồi quyền tạm thời, gỡ silence/khôi phục route và xác nhận alert hoạt động.
7. Hậu kiểm độc lập, liên kết change record với incident và ghi lại bài học.

Nếu một alert page quan trọng bị tắt, cần có tín hiệu thay thế hoặc người chịu trách nhiệm theo dõi thủ công trong toàn bộ khoảng thời gian đó. Không để một thay đổi khẩn cấp kết thúc mà không ai biết cảnh báo nào đang bị vô hiệu hóa.

## 11. Quản lý cấu hình như mã nguồn

Khi có thể, lưu alert rule, route, silence policy và permission policy trong version control. Thay đổi qua pull request giúp xem diff, reviewer, lịch sử, kiểm thử và rollback. Không lưu secret của receiver trong file cấu hình hoặc lịch sử Git; tham chiếu secret từ secret manager hoặc cơ chế credential phù hợp.

Một pipeline có thể thực hiện:

```mermaid
flowchart TD
    A[Author tạo thay đổi] --> B[Static validation và schema check]
    B --> C[Rule và routing tests]
    C --> D{Kiểm tra đạt?}
    D -->|Không| E[Trả lỗi cho author]
    D -->|Có| F[Reviewer độc lập approve]
    F --> G[Protected deployment pipeline]
    G --> H[Canary hoặc staging receiver]
    H --> I{Delivery và alert state đúng?}
    I -->|Không| J[Rollback và tạo incident/change record]
    I -->|Có| K[Promote production và audit]
```

Pipeline nên kiểm tra ít nhất:

- Cấu hình parse được và đúng schema của phiên bản đang chạy.
- Rule có tên duy nhất, owner, severity, labels và annotations bắt buộc.
- Route có default/fallback receiver, không có nhánh vô tình nuốt alert.
- Matcher và `group_by` không tạo phạm vi quá rộng hoặc cardinality không cần thiết.
- Inhibition không che alert impact và có test chéo vùng/dịch vụ.
- Silence policy có giới hạn duration và yêu cầu metadata.
- Chỉ pipeline identity được phép deploy cấu hình production đã approve.
- Có artifact/version trước đó để rollback và audit.

Nếu một số thao tác silence được thực hiện trực tiếp qua UI/API thay vì Git, vẫn cần ghi audit event và có policy runtime tương đương. Không để thao tác ngoài Git trở thành điểm mù.

## 12. Audit log và bằng chứng cần lưu

Audit log giúp trả lời ai đã làm gì, trên tài nguyên nào, vào lúc nào, từ đâu và kết quả ra sao. Với thay đổi cảnh báo, nên lưu:

- Danh tính người dùng hoặc service account; nhóm/role tại thời điểm hành động.
- Action: create, update, delete, approve, deploy, silence, unsilence, disable hoặc enable.
- Resource ID, service, environment, region và phạm vi ảnh hưởng.
- Giá trị trước/sau hoặc version/hash của cấu hình.
- Timestamp UTC, request/change ID và kết quả thành công/thất bại.
- Lý do, incident/ticket/change reference và người phê duyệt.
- Thời hạn silence/temporary permission và thời điểm hết hiệu lực.

Audit log cần được bảo vệ khỏi chỉnh sửa bởi chính người có quyền sửa cấu hình cảnh báo. Gửi log tới hệ thống lưu trữ có quyền truy cập tách biệt và thời hạn lưu theo chính sách. Tránh ghi secret, token hoặc payload nhạy cảm vào log. Khi cần điều tra, liên kết audit event với incident timeline và deployment record.

## 13. Rà soát quyền và phát hiện bất thường

Quyền cảnh báo thay đổi theo tổ chức và service ownership. Rà soát định kỳ và khi có sự kiện nhân sự hoặc kiến trúc:

- Người chuyển đội, nghỉ việc hoặc hết nhiệm vụ đã bị thu hồi quyền cũ chưa?
- Service owner có còn sở hữu service tương ứng không?
- Ai có quyền thay đổi root route, default receiver và integration?
- Có tài khoản cá nhân hoặc service account không hoạt động nhưng vẫn có quyền admin không?
- Có silence không owner, quá thời hạn, matcher rộng hoặc lặp lại thường xuyên không?
- Có rule production bị disable mà không có change record hoặc alert thay thế không?
- Có thay đổi trực tiếp trên production không qua pipeline được bảo vệ không?

Các chỉ số quản trị có thể theo dõi:

- Số thay đổi production không có reviewer/approval hợp lệ.
- Số tài khoản có quyền admin và số quyền tạm thời quá hạn.
- Số silence đang hoạt động theo service, severity, duration và creator.
- Tỷ lệ silence hết hạn đúng hạn; số silence được gia hạn nhiều lần.
- Thời gian phát hiện và khôi phục sau một lần route/receiver thay đổi sai.
- Số rule/receiver bị disable không có phương án giám sát thay thế.

Đừng dùng số lượng silence thấp làm mục tiêu duy nhất. Một đội có thể cần silence hợp lệ trong bảo trì. Cần tìm hành vi bất thường như phạm vi rộng, thời hạn dài, thiếu lý do, người tạo không có quyền hoặc silence lặp để che một rule lỗi.

## 14. Kiểm thử phân quyền và thay đổi

Kiểm thử quyền cần bao gồm cả positive case và negative case. Không chỉ chứng minh admin làm được việc; phải chứng minh người không có quyền không thể làm việc vượt phạm vi.

| Vai trò/tình huống | Thao tác | Kết quả mong đợi |
|---|---|---|
| Service owner của checkout | Sửa rule checkout trong production theo quy trình | Được phép trong scope và cần review/approval tương ứng |
| Service owner của checkout | Sửa rule của service khác | Bị từ chối |
| Service owner | Sửa default receiver hoặc root route | Bị từ chối hoặc chỉ tạo đề xuất qua quy trình được bảo vệ |
| On-call responder | Tạo silence cho một alert cụ thể trong TTL cho phép | Được phép; lưu creator, reason, matcher và expiry |
| On-call responder | Tạo silence cho mọi page production trong thời gian dài | Bị từ chối hoặc yêu cầu approval đặc biệt |
| Người không có quyền | Disable alert rule hoặc receiver | Bị từ chối và ghi audit event |
| Reviewer | Approve thay đổi do chính mình tạo khi policy cấm self-approval | Bị từ chối |
| CI service account | Deploy artifact đã approve | Được phép trong phạm vi pipeline |
| CI service account | Thay đổi permission hoặc secret ngoài nhiệm vụ | Bị từ chối |
| Break-glass identity | Thực hiện thay đổi khẩn cấp có lý do và thời hạn | Được phép theo policy; tạo audit và yêu cầu hậu kiểm |
| Silence hết hạn | Alert vẫn firing | Notification quay lại theo route bình thường |

Ngoài quyền, cần kiểm thử hành vi thực tế: sau khi route đổi, notification tới receiver mới; sau khi rollback, receiver cũ hoạt động; sau khi silence hết hạn, alert được gửi lại; sau khi rule enable, evaluator tiếp tục đánh giá. Kiểm tra cả UI và API nếu cả hai đều được sử dụng.

## 15. Runbook khi phát hiện thay đổi hoặc silence bất thường

Khi một alert quan trọng không tới đội trực hoặc một silence có phạm vi bất thường, người xử lý cần:

1. Xác định alert, service, region, severity và thời điểm dự kiến notification.
2. Kiểm tra alert state để phân biệt rule không firing, notification bị silence/inhibition hay receiver gặp lỗi.
3. Tra audit log để tìm creator, action, matcher, thời hạn và thay đổi route gần nhất.
4. Xác nhận người tạo có quyền và change/incident reference hợp lệ không.
5. Nếu suppression sai, gỡ silence hoặc khôi phục route theo quyền khẩn cấp; xác nhận notification tới receiver thử nghiệm/đúng đội.
6. Đánh giá khoảng thời gian mất cảnh báo và tìm incident có thể đã bị bỏ sót.
7. Thu hồi quyền không phù hợp, lưu bằng chứng và tạo hậu kiểm.

Runbook cần chỉ rõ kênh liên hệ platform alert admin và incident commander. Không tự ý xóa audit record hoặc chỉnh lịch sử để che thao tác sai.

## 16. Checklist trước khi cấp quyền hoặc triển khai policy

- [ ] Vai trò được tách theo rule author, reviewer, platform admin, on-call và auditor.
- [ ] Quyền gắn với service/environment/resource scope; mặc định từ chối khi thiếu scope.
- [ ] Không có self-approval đối với thay đổi production có rủi ro cao.
- [ ] Route gốc, default receiver và integration dùng chung có approval riêng.
- [ ] Silence yêu cầu matcher hẹp, creator, reason, reference và expiry.
- [ ] Silence rộng/dài và thao tác disable cần phê duyệt hoặc break-glass.
- [ ] Quyền tạm thời có TTL, MFA hoặc xác thực mạnh và được thu hồi sau nhiệm vụ.
- [ ] Config production đi qua version control/CI hoặc có audit tương đương.
- [ ] Audit log lưu actor, action, resource, before/after, timestamp và kết quả.
- [ ] Có negative tests cho truy cập ngoài scope và positive tests cho vai trò hợp lệ.
- [ ] Có kiểm thử delivery, rollback, silence expiry và khôi phục alert.
- [ ] Có lịch rà soát quyền, silence đang hoạt động và rule/receiver bị disable.

## 17. Tiêu chí hoàn thành

Chính sách phân quyền cảnh báo sẵn sàng vận hành khi mỗi loại hành động có owner và phạm vi quyền rõ; quyền sửa rule được giới hạn theo service; quyền thay đổi routing dùng chung có review và approval tương xứng; silence có matcher, lý do, owner và thời hạn; thao tác tắt rule hoặc integration được kiểm soát chặt; và mọi thay đổi có thể truy vết, kiểm thử và rollback.

Mục tiêu của quản trị không phải làm cho mọi thay đổi trở nên chậm. Mục tiêu là để người có trách nhiệm thực hiện được công việc cần thiết, trong phạm vi đã được giao, đồng thời giữ lại bằng chứng và khả năng khôi phục khi một thay đổi làm suy giảm khả năng phát hiện sự cố.
