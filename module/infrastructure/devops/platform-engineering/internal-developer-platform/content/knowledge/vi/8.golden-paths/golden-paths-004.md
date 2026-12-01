# Cung cấp mặc định an toàn và tài liệu thực hành có thể kiểm chứng

Trong module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, Internal Developer Platform (IDP) giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua những lộ trình chuẩn. Một golden path có giá trị khi người dùng có thể bắt đầu nhanh với các lựa chọn mặc định an toàn, hiểu rõ cách sử dụng và kiểm chứng được rằng dịch vụ tạo ra đáp ứng những yêu cầu đã công bố.

Mặc định an toàn (secure defaults) giảm số quyết định người dùng phải tự đưa ra và giúp tránh các cấu hình dễ gây rủi ro. Tài liệu thực hành có thể kiểm chứng giúp người dùng thực hiện đúng quy trình, tái tạo kết quả và xác nhận các bước đã hoàn tất. Hai phần này cần được phát triển cùng nhau: cấu hình mặc định phải có lý do và bằng chứng kiểm tra; tài liệu phải phản ánh đúng phiên bản template, công cụ và policy đang được hỗ trợ.

Golden path là lộ trình được khuyến nghị và hỗ trợ tốt để hoàn thành một loại công việc. Nó đưa ra cấu hình ban đầu, quy trình và tài liệu đã được kiểm chứng. Golden path không nên trở thành một bộ quy tắc cứng áp dụng cho mọi loại dịch vụ. Khi có nhu cầu đặc biệt, người dùng cần biết cách mở rộng hoặc yêu cầu ngoại lệ, cùng với trách nhiệm và rủi ro phát sinh.

## 1. Mặc định an toàn trong golden path

Mặc định an toàn là cấu hình được chọn khi người dùng không chỉ định một giá trị khác. Mặc định cần giúp người dùng bắt đầu với trạng thái có mức bảo vệ phù hợp, chi phí hợp lý và khả năng vận hành rõ ràng.

Ví dụ, template cho một API service có thể cung cấp sẵn:

- Repository private và quyền truy cập giới hạn theo team owner.
- Branch protection, review bắt buộc và kiểm tra tự động trước khi merge.
- Pipeline build và test chạy trong môi trường cô lập.
- Container image được scan và chỉ lấy từ registry được tổ chức tin cậy.
- Workload chạy bằng service account hoặc workload identity có quyền tối thiểu.
- Secret được tham chiếu từ secret manager, không ghi trực tiếp vào source code hoặc image.
- Resource requests/limits, health check và cấu hình graceful shutdown.
- Logging, metrics, tracing và dashboard cơ bản.
- Network policy hoặc cấu hình kết nối theo nguyên tắc tối thiểu cần thiết.
- Owner, lifecycle, tài liệu và thông tin liên hệ được khai báo trong service catalog.

Các giá trị cụ thể cần dựa trên nền tảng và chính sách của tổ chức. Mục tiêu không phải thêm thật nhiều công cụ vào template mà là chọn những biện pháp giảm rủi ro thường gặp và có thể duy trì.

### Đặc điểm của một default tốt

Một default tốt nên đáp ứng các tiêu chí:

1. **An toàn:** hạn chế quyền, bề mặt tấn công và cấu hình nguy hiểm theo nguyên tắc secure by default.
2. **Có thể vận hành:** có health check, log, metric, tài liệu và owner rõ ràng.
3. **Phù hợp nhu cầu phổ biến:** giải quyết phần lớn trường hợp sử dụng mà không cần nhiều bước tùy chỉnh.
4. **Có thể giải thích:** người dùng biết giá trị được chọn, lý do và tác động của nó.
5. **Có thể kiểm chứng:** có test hoặc policy check xác nhận default vẫn đúng.
6. **Có thể cập nhật:** có phiên bản, owner và quy trình thông báo thay đổi.
7. **Có thể mở rộng có kiểm soát:** trường hợp đặc biệt có cơ chế cấu hình hoặc exception rõ ràng.

Một default quá hạn chế có thể khiến người dùng tìm cách bỏ qua nền tảng. Một default quá rộng có thể làm tăng rủi ro và chi phí. Nhóm Platform Engineering cần kiểm chứng sự cân bằng bằng dữ liệu sử dụng và phản hồi thực tế.

## 2. Golden path và guardrail

Golden path và guardrail bổ trợ nhau. Golden path hướng dẫn cách làm được khuyến nghị; guardrail xác định những điều kiện bắt buộc để bảo vệ hệ thống và tổ chức.

| Thành phần | Vai trò | Ví dụ |
|---|---|---|
| Golden path | Cung cấp đường đi thuận tiện và được hỗ trợ | Template API service có pipeline, quan sát và tài liệu |
| Secure default | Chọn cấu hình ban đầu an toàn | Repository private, workload identity, image scan |
| Guardrail | Ngăn hoặc kiểm soát cấu hình vi phạm yêu cầu | Từ chối container chạy privileged nếu không có ngoại lệ |
| Policy exception | Cho phép trường hợp đặc biệt có kiểm soát | Approval có owner, lý do và thời hạn |
| Verification | Kiểm tra kết quả thực tế | Pipeline xác nhận image scan và resource policy đã đạt |

Guardrail quan trọng cần được thực thi ở backend hoặc lớp thực thi. Chỉ ẩn một lựa chọn trên portal không đủ để ngăn người dùng gọi API trực tiếp. Tương tự, tài liệu khuyến nghị không thay thế policy có thể thực thi nếu tổ chức yêu cầu một điều kiện phải luôn được tuân thủ.

### Phân biệt yêu cầu bắt buộc và khuyến nghị

Mỗi bước trong golden path cần được phân loại rõ:

- **Bắt buộc:** điều kiện không đạt thì workflow bị từ chối hoặc không thể hoàn tất, ví dụ owner hợp lệ hoặc không chứa secret thô trong repository.
- **Mặc định:** giá trị được áp dụng nếu người dùng không chọn khác, ví dụ số replica ban đầu hoặc retention mặc định.
- **Khuyến nghị:** thực hành hữu ích nhưng có thể thay đổi theo ngữ cảnh, ví dụ cách chia module hoặc cấu trúc thư mục.
- **Ngoại lệ có kiểm soát:** thay đổi khỏi default hoặc guardrail khi có lý do, owner phê duyệt và thời hạn phù hợp.

Phân loại này giúp người dùng không nhầm một lời khuyên kỹ thuật với điều kiện tuân thủ bắt buộc. Nó cũng giúp nhóm nền tảng xác định phần nào cần policy enforcement và phần nào cần tài liệu, ví dụ hoặc hướng dẫn.

## 3. Thiết kế defaults theo vòng đời dịch vụ

Default cần bao phủ các giai đoạn quan trọng của dịch vụ, từ khởi tạo đến vận hành và ngừng sử dụng.

### Khởi tạo và ownership

Template nên yêu cầu hoặc thu thập các metadata cần thiết:

- Tên service theo naming convention.
- Team owner và kênh hỗ trợ.
- Mô tả mục đích và loại service.
- Lifecycle và môi trường khởi tạo.
- Repository visibility và nhóm được quyền truy cập.
- Tài liệu khởi đầu và hướng dẫn vận hành.

Không nên gán owner mặc định bằng tài khoản của người tạo nếu tổ chức yêu cầu ownership theo team. Nếu chưa xác định được owner hợp lệ, workflow nên dừng hoặc đưa yêu cầu vào bước bổ sung thông tin.

### Build và supply chain

Đường đi chuẩn có thể tạo sẵn pipeline với các bước build, test, dependency scan, secret scan, container scan và ký artifact nếu quy trình tổ chức yêu cầu. Pipeline cần dùng action hoặc image đã được kiểm soát phiên bản, giới hạn quyền token và tránh in secret ra log.

Các bước kiểm tra cần công bố điều kiện thành công và cách xử lý khi thất bại. Ví dụ, nếu dependency scan phát hiện lỗ hổng ở mức policy không cho phép, pipeline cần trả kết quả có thể hành động và liên kết đến báo cáo. Không nên chỉ hiển thị “build failed” mà không chỉ rõ bước kiểm tra nào không đạt.

### Runtime và tài nguyên

Template nên chọn cấu hình runtime an toàn theo môi trường, ví dụ:

- Chạy container bằng user không phải root nếu workload hỗ trợ.
- Bỏ Linux capabilities không cần thiết và không bật privileged mặc định.
- Khai báo CPU/memory requests và limits theo profile phù hợp.
- Cấu hình readiness, liveness và startup probe có ngưỡng hợp lý.
- Dùng workload identity thay cho credential dài hạn khi có thể.
- Giới hạn network access theo nhu cầu của service.
- Áp dụng encryption, backup và retention theo phân loại dữ liệu.

Không nên sao chép một bộ thông số runtime cho mọi ứng dụng. Template có thể cung cấp profile theo loại workload hoặc môi trường, có giải thích và giới hạn được công bố. Người dùng có thể chọn profile phù hợp trong phạm vi policy cho phép.

### Quan sát và xử lý sự cố

Golden path nên giúp dịch vụ có telemetry ngay từ đầu. Tối thiểu cần có:

- Log có cấu trúc và correlation ID.
- Metrics về request rate, error rate và latency phù hợp với loại service.
- Health endpoint hoặc tín hiệu readiness.
- Dashboard hoặc liên kết quan sát ban đầu.
- Hướng dẫn xử lý lỗi thường gặp và quy trình escalation.
- SLI/SLO hoặc mục tiêu vận hành khi mức độ quan trọng của service yêu cầu.

Template không thể tự định nghĩa SLO chính xác cho mọi sản phẩm. Nó có thể cung cấp ví dụ và cơ chế đo, sau đó team owner điều chỉnh mục tiêu theo trải nghiệm người dùng và yêu cầu nghiệp vụ.

### Thay đổi và ngừng dịch vụ

Một golden path hoàn chỉnh cần hướng dẫn cập nhật dependency, thay đổi cấu hình, luân chuyển secret, mở rộng tài nguyên và ngừng service. Khi ngừng dịch vụ, workflow cần xác nhận owner, consumer còn hoạt động, retention dữ liệu, backup và các tài nguyên cần thu hồi. Việc xóa tài nguyên không nên diễn ra chỉ vì một service không có traffic trong một khoảng thời gian ngắn.

## 4. Mã hóa defaults trong template và cấu hình

Template là một cách đóng gói default để người dùng có thể tạo dịch vụ nhất quán. Template nên có schema tham số, giá trị mặc định, điều kiện hợp lệ, phiên bản và tài liệu đi kèm.

Ví dụ một cấu hình minh họa cho API service:

```yaml
template:
  id: api-service
  version: 2.1.0
  owner: platform-engineering
  inputs:
    serviceName:
      type: string
      required: true
      pattern: "^[a-z][a-z0-9-]{2,29}$"
    ownerTeam:
      type: string
      required: true
    environment:
      type: string
      enum: [development, staging]
      default: development
  defaults:
    repositoryVisibility: private
    container:
      runAsNonRoot: true
      allowPrivilegeEscalation: false
    resources:
      cpuRequest: "250m"
      memoryRequest: "256Mi"
      cpuLimit: "1"
      memoryLimit: "1Gi"
    observability:
      structuredLogs: true
      metrics: true
      tracing: true
    security:
      workloadIdentity: true
      secretSource: managed-secret-store
```

Đây là ví dụ cấu trúc, không phải schema của một công cụ cụ thể. Trong template thực tế, pattern, kiểu dữ liệu, giá trị giới hạn và cú pháp cần được kiểm tra bằng schema validator.

### Không nhúng bí mật vào template

Template không được chứa credential dùng chung, private key, token hoặc password. Nó chỉ nên khai báo tên secret, secret reference hoặc yêu cầu người dùng kết nối tới secret manager qua cơ chế được bảo vệ. Secret thực tế được cấp khi workflow chạy bằng danh tính có quyền tối thiểu.

### Tách cấu hình theo môi trường

Development, staging và production có mức kiểm soát khác nhau. Có thể dùng cùng một template với profile theo môi trường, nhưng policy phải xác định rõ sự khác biệt. Ví dụ, development có thể cho phép tạo tài nguyên nhỏ tự động; production có thể yêu cầu approval, backup policy, vùng dữ liệu được phép và quy trình release riêng.

Không nên để tham số môi trường chỉ là một chuỗi tự do do client gửi lên. API cần kiểm tra giá trị được hỗ trợ, quyền của team và policy tương ứng.

## 5. Tài liệu thực hành có thể kiểm chứng

Tài liệu thực hành (hands-on documentation) hướng dẫn người dùng hoàn thành một công việc cụ thể và xác nhận kết quả. Một tài liệu có thể kiểm chứng cần mô tả rõ điều kiện ban đầu, phiên bản công cụ, các bước thực hiện, kết quả mong đợi và cách xử lý khi kết quả khác dự kiến.

Tài liệu tốt không chỉ nói “chạy lệnh này”. Nó giúp người dùng biết:

1. Họ cần chuẩn bị những quyền, công cụ và tài nguyên nào.
2. Họ đang thao tác trên môi trường nào và có thể gây thay đổi gì.
3. Lệnh hoặc thao tác thực hiện chính xác điều gì.
4. Kết quả nào cho biết bước đó thành công.
5. Có thể kiểm tra bằng command, API, dashboard hoặc trạng thái catalog nào.
6. Nếu thất bại thì xem log ở đâu và bước tiếp theo là gì.
7. Cách dọn dẹp tài nguyên thử nghiệm và tránh phát sinh chi phí ngoài dự kiến.

### Cấu trúc tài liệu hands-on

Một hướng dẫn thực hành có thể dùng cấu trúc sau:

| Phần | Nội dung cần có |
|---|---|
| Mục tiêu | Người học sẽ tạo hoặc kiểm tra kết quả gì |
| Điều kiện tiên quyết | Quyền, công cụ, phiên bản, tài khoản và dữ liệu cần chuẩn bị |
| Phạm vi và rủi ro | Môi trường, tài nguyên bị thay đổi, chi phí và giới hạn |
| Các bước | Lệnh hoặc thao tác theo thứ tự, có đầu vào cụ thể |
| Kết quả mong đợi | Output, trạng thái hoặc tài nguyên cần xuất hiện |
| Xác minh | Cách kiểm tra độc lập rằng kết quả đúng |
| Xử lý lỗi | Lỗi thường gặp, nơi xem log và hướng khắc phục |
| Dọn dẹp | Cách xóa tài nguyên thử nghiệm hoặc dừng phát sinh chi phí |
| Tham chiếu | Phiên bản template, API, policy và ngày cập nhật |

### Viết bước có thể tái tạo

Mỗi bước cần xác định nơi chạy lệnh, biến đầu vào và điều kiện thành công. Ví dụ:

```bash
# Xem trạng thái job tạo service
idpctl job get job-51ac

# Xem thông tin service đã đăng ký trong catalog
idpctl service get orders-api
```

Kết quả mong đợi cần mô tả theo ý nghĩa, không nhất thiết cố định toàn bộ output nếu có ID hoặc timestamp thay đổi:

```text
Job: job-51ac
Status: succeeded
Result:
  repository: <repository-url>
  namespace: team-commerce-dev

Service: orders-api
Owner: team-commerce
Lifecycle: development
```

Tên lệnh và output trên chỉ mang tính minh họa. Tài liệu thật cần dùng đúng CLI/API đang được hỗ trợ, chỉ rõ phiên bản tối thiểu và liên kết tới schema hoặc trang tham chiếu tương ứng.

### Tài liệu cần chỉ ra cách xác minh

Một hướng dẫn chỉ được xem là hoàn chỉnh khi người dùng biết cách kiểm tra kết quả. Ví dụ:

- Repository tồn tại và quyền truy cập đúng team.
- Pipeline đã chạy và các bước bắt buộc đều pass.
- Namespace tồn tại, quota và network policy đã áp dụng.
- Workload đạt readiness và có thể nhận request thử nghiệm.
- Log và metrics xuất hiện trong dashboard được liên kết.
- Service catalog hiển thị owner, repository và lifecycle đúng.

Khi một bước tạo tài nguyên bất đồng bộ, tài liệu phải hướng dẫn theo dõi job và giải thích các trạng thái như `queued`, `running`, `waiting_approval`, `succeeded` và `failed`. Không nên yêu cầu người dùng đoán rằng thao tác đã hoàn tất chỉ vì portal đã đóng dialog.

## 6. Kiểm chứng tự động để tài liệu không bị lệch

Tài liệu và template có thể lỗi thời khi API, CLI, policy hoặc provider thay đổi. Nhóm nền tảng nên tự động kiểm tra những phần có thể thực thi và đặt chúng trong quy trình phát hành.

Các hình thức kiểm chứng gồm:

- **Schema validation:** kiểm tra template, tham số và ví dụ YAML/JSON đúng schema.
- **Lint:** kiểm tra cú pháp, naming convention, cấu hình nguy hiểm và liên kết tài liệu.
- **Policy test:** xác nhận cấu hình hợp lệ được chấp nhận và cấu hình vi phạm bị từ chối.
- **Template integration test:** tạo service thử nghiệm từ template trong môi trường cô lập.
- **Documentation smoke test:** chạy các lệnh hoặc request API được trích trong hướng dẫn.
- **End-to-end test:** hoàn thành golden path từ khởi tạo đến xác minh kết quả.
- **Drift check:** đối chiếu tài liệu và ví dụ với phiên bản template, CLI và API đang công bố.

Ví dụ ma trận kiểm tra policy:

| Trường hợp | Đầu vào | Kết quả mong đợi |
|---|---|---|
| Owner hợp lệ | Team ID tồn tại và người gọi có quyền | Chấp nhận |
| Thiếu owner | Không có team owner | Từ chối với thông báo cụ thể |
| Container chạy root | `runAsNonRoot: false` | Từ chối hoặc yêu cầu exception theo policy |
| Secret thô trong cấu hình | Giá trị credential được khai báo trực tiếp | Từ chối và hướng dẫn dùng secret reference |
| Tài nguyên vượt quota | CPU/memory vượt giới hạn môi trường | Từ chối hoặc chuyển approval theo quy định |
| Template version không hỗ trợ | Version đã deprecate hoặc không tồn tại | Báo lỗi và đề xuất version được hỗ trợ |

Kiểm tra cần chạy trong môi trường cô lập, dùng dữ liệu thử nghiệm và có bước dọn dẹp. Không nên chạy smoke test tạo tài nguyên thật có chi phí trong production nếu chưa có cơ chế giới hạn và phê duyệt phù hợp.

### Kiểm thử tài liệu như một phần của CI

Một pipeline cho template và tài liệu có thể gồm:

```mermaid
flowchart LR
    CHANGE["Thay đổi template / docs"] --> SCHEMA["Validate schema và lint"]
    SCHEMA --> POLICY["Test policy và secure defaults"]
    POLICY --> INTEGRATION["Tạo service thử nghiệm"]
    INTEGRATION --> VERIFY["Chạy bước xác minh trong docs"]
    VERIFY --> CLEAN["Dọn tài nguyên thử nghiệm"]
    CLEAN --> PUBLISH["Phát hành version và tài liệu"]
```

Nếu một bước kiểm tra thất bại, pipeline cần chỉ rõ template hoặc tài liệu nào bị ảnh hưởng. Khi phát hành version mới, catalog nên hiển thị version, trạng thái hỗ trợ và hướng dẫn nâng cấp.

## 7. Quản lý phiên bản và vòng đời golden path

Golden path thay đổi theo thời gian. Runtime mới, policy mới hoặc API thay đổi có thể khiến template và tài liệu cũ không còn phù hợp. Mỗi golden path nên có:

- ID và version ổn định.
- Owner chịu trách nhiệm duy trì.
- Phiên bản template, CLI, API và policy tương thích.
- Trạng thái: thử nghiệm, preview, được hỗ trợ hoặc deprecation.
- Ngày phát hành, lần xác minh gần nhất và lịch rà soát.
- Changelog và hướng dẫn migration.
- Kênh phản hồi và quy trình báo lỗi.

Không nên âm thầm thay đổi default của template đang được dùng bởi nhiều service nếu thay đổi có thể ảnh hưởng quyền, chi phí hoặc hành vi runtime. Có thể phát hành version mới, cung cấp migration có kiểm tra và cho team owner thời gian đánh giá.

### Rà soát default định kỳ

Nhóm nền tảng nên định kỳ xem xét:

1. Default có còn phù hợp với policy bảo mật và yêu cầu tuân thủ không?
2. Có cấu hình nào đã lỗi thời hoặc bị provider ngừng hỗ trợ không?
3. Có default nào gây chi phí cao hơn mức cần thiết không?
4. Người dùng có thường xuyên override một tham số không? Lý do là gì?
5. Có sự cố hoặc finding nào cho thấy default cần thay đổi không?
6. Tài liệu và test có còn phản ánh đúng hành vi của version đang phát hành không?

Tỷ lệ override cao có thể cho thấy default không phù hợp với công việc phổ biến hoặc thiếu một profile cần thiết. Không nên tự động coi mọi override là hành vi sai; cần xem xét bối cảnh và mức rủi ro.

## 8. Xử lý ngoại lệ mà vẫn giữ được kiểm soát

Một golden path không thể đáp ứng mọi trường hợp. Một workload có yêu cầu đặc biệt về network, storage hoặc runtime có thể cần cấu hình khác default. Cần có cơ chế exception thay vì buộc người dùng chỉnh sửa thủ công ngoài nền tảng.

Một exception có kiểm soát nên ghi:

- Người hoặc team yêu cầu và owner chịu trách nhiệm.
- Tài nguyên, môi trường và thuộc tính muốn thay đổi.
- Lý do nghiệp vụ hoặc kỹ thuật.
- Rủi ro và biện pháp giảm thiểu.
- Người phê duyệt theo policy.
- Thời hạn hiệu lực hoặc ngày xem xét lại.
- Cách theo dõi và thu hồi ngoại lệ.

Ví dụ, một workload cần quyền truy cập mạng bổ sung có thể được yêu cầu qua form/API exception. Policy engine đánh giá phạm vi, service owner và security reviewer phê duyệt nếu cần. Workflow áp dụng rule giới hạn cho đúng workload và ghi audit. Khi hết hạn, controller có thể cảnh báo hoặc thu hồi theo quy trình đã công bố.

Exception không nên trở thành đường tắt để bỏ qua mọi guardrail. Nếu nhiều team cần cùng một ngoại lệ, đó có thể là tín hiệu để nhóm nền tảng bổ sung profile hoặc cải thiện golden path.

## 9. Đo lường chất lượng golden path

Để biết default và tài liệu có thực sự hữu ích, nhóm nền tảng cần theo dõi cả mức sử dụng, chất lượng kỹ thuật và trải nghiệm người dùng.

| Nhóm chỉ số | Ví dụ | Ý nghĩa |
|---|---|---|
| Adoption | Tỷ lệ service mới dùng golden path | Mức chấp nhận của người dùng |
| Time to first deploy | Thời gian từ khởi tạo đến deployment đầu tiên | Khả năng giúp người dùng bắt đầu nhanh |
| Completion rate | Tỷ lệ workflow hoàn tất không cần can thiệp | Độ hoàn chỉnh của quy trình tự phục vụ |
| Policy compliance | Tỷ lệ cấu hình đạt guardrail ngay lần đầu | Chất lượng secure defaults |
| Override rate | Tỷ lệ tham số bị thay đổi khỏi default | Mức độ phù hợp của default với nhu cầu thực tế |
| Documentation success | Tỷ lệ bước thực hành hoàn tất theo hướng dẫn | Mức độ chính xác và dễ dùng của tài liệu |
| Support burden | Ticket hoặc thời gian hỗ trợ trên mỗi lần tạo service | Ma sát còn lại cho người dùng và nhóm nền tảng |
| Defect / incident rate | Lỗi cấu hình hoặc sự cố liên quan đến template | Tác động đến chất lượng vận hành |

Không nên chỉ tối ưu tỷ lệ sử dụng golden path. Một lộ trình có thể được dùng nhiều vì là lựa chọn duy nhất nhưng vẫn gây khó khăn. Cần kết hợp dữ liệu hành vi, khảo sát, phỏng vấn và phân tích sự cố để xác định giá trị thực.

## 10. Những lỗi thường gặp

| Lỗi | Hệ quả | Cách cải thiện |
|---|---|---|
| Dùng một cấu hình default cho mọi loại workload | Không phù hợp nhu cầu, người dùng thường xuyên override | Cung cấp profile theo loại workload và môi trường |
| Gọi mọi lựa chọn là bắt buộc | Người dùng khó phân biệt policy với khuyến nghị | Gắn nhãn bắt buộc, default, khuyến nghị và exception |
| Chỉ mô tả secure default trong tài liệu | Cấu hình thực tế có thể bị thay đổi qua API hoặc pipeline | Enforce bằng policy và kiểm thử tự động |
| Template có secret dùng chung | Credential có thể bị lộ hoặc tái sử dụng sai phạm vi | Dùng secret reference và workload identity |
| Tài liệu chỉ có lệnh mà không có output mong đợi | Người dùng không biết bước đã thành công chưa | Thêm bước verify và expected result |
| Ví dụ không được chạy thử | Lệnh hoặc API trong tài liệu có thể đã lỗi thời | Tự động chạy smoke test và docs test |
| Thay đổi default mà không version hóa | Service hiện có có thể thay đổi ngoài dự kiến | Version template, changelog và migration |
| Không có đường xử lý ngoại lệ | Người dùng tìm cách bỏ qua nền tảng | Cung cấp exception workflow có audit và thời hạn |
| Đo số template thay vì kết quả | Tăng tính năng nhưng không giảm ma sát | Đo time to first deploy, completion và support burden |

## 11. Câu hỏi kiểm tra thiết kế

1. Default nào giúp giảm rủi ro phổ biến và có bằng chứng kiểm thử nào chứng minh?
2. Đâu là điều kiện bắt buộc, default, khuyến nghị và trường hợp cần exception?
3. Template có cung cấp ownership, bảo mật, tài nguyên, quan sát và tài liệu vận hành ngay từ đầu không?
4. Người dùng có thể xác minh từng bước bằng command, API, trạng thái hoặc dashboard nào?
5. Tài liệu có ghi rõ phiên bản CLI, API, template, policy và giả định môi trường không?
6. Pipeline có kiểm thử secure defaults, policy, template và các bước trong tài liệu không?
7. Khi một default thay đổi, dịch vụ hiện có được thông báo và migration như thế nào?
8. Exception có owner, lý do, approval, audit và thời hạn không?
9. Metric nào cho biết golden path giảm thời gian khởi tạo và cải thiện tuân thủ mà không làm tăng support burden?

Golden path đáng tin cậy kết hợp cấu hình mặc định an toàn, guardrail được thực thi và tài liệu có thể kiểm chứng. Khi template, policy, hướng dẫn và test được quản lý theo phiên bản, lập trình viên có thể tự phục vụ với ít phỏng đoán hơn, còn nhóm nền tảng có bằng chứng để duy trì và cải thiện lộ trình chuẩn theo nhu cầu thực tế.
