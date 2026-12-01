# Kiểm tra dữ liệu và phản hồi lỗi tại đúng bước người dùng cần xử lý

## 1. Vấn đề: phát hiện được lỗi chưa đủ, người dùng phải sửa được lỗi

Khi lập trình viên sử dụng một **Internal Developer Platform (IDP)** để tạo dịch vụ, cấp database hoặc triển khai ứng dụng, họ thường phải đi qua nhiều bước: khám phá service catalog, chọn template, nhập nhu cầu, xem trước thay đổi, gửi yêu cầu, chờ phê duyệt và theo dõi việc cấp phát. Lỗi có thể xuất hiện ở bất kỳ bước nào.

Một nền tảng có thể kiểm tra dữ liệu rất chặt chẽ nhưng vẫn đem lại trải nghiệm tệ nếu phản hồi sai thời điểm hoặc sai vị trí. Ví dụ:

- Developer chưa nhập xong tên dịch vụ đã thấy thông báo đỏ "Tên không hợp lệ" ở từng ký tự.
- Biểu mẫu chỉ cho biết "Submission failed" sau khi người dùng nhập 20 trường, dù team không có quyền tạo resource production ngay từ đầu.
- API nhận yêu cầu thành công, nhưng portal báo "Đã hoàn tất" trong khi công việc cấp database vẫn đang chạy.
- GitOps triển khai thất bại sau merge, nhưng thông báo lỗi chỉ tồn tại trong log của một controller mà người dùng không có quyền mở.
- Khi quota không đủ, giao diện báo "Request invalid" thay vì nêu cần giảm kích cỡ hoặc yêu cầu tăng hạn mức.

Trong module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, IDP được thiết kế như **một sản phẩm nội bộ** giúp developer tự tạo service, xin tài nguyên và triển khai qua golden paths. Vì vậy, **kiểm tra dữ liệu (validation)** và **phản hồi lỗi (error feedback)** là một phần của năng lực tự phục vụ: người dùng phải biết *điều gì sai, vì sao, cần sửa ở đâu và bước tiếp theo là gì*.

**Nguyên tắc xuyên suốt: phát hiện lỗi càng sớm càng hợp lý, nhưng chỉ hiển thị thông tin người dùng có thể hành động tại bước tương ứng.** Không phải lỗi nào cũng là lỗi của biểu mẫu; có lỗi chỉ biết được khi kiểm tra quota thực, chờ approval hoặc quan sát rollout.

Sau bài học, bạn có thể:

1. Phân biệt kiểm tra kiểu dữ liệu, tính hợp lệ nghiệp vụ, quyền/chính sách, khả thi tài nguyên và kết quả vận hành.
2. Chọn thời điểm kiểm tra cùng cách trình bày phù hợp trong portal, CLI, API và Git.
3. Thiết kế hợp đồng lỗi có mã ổn định, ngữ cảnh, hướng xử lý và khả năng truy vết.
4. Xử lý các trường hợp validation bất đồng bộ, dữ liệu thay đổi giữa preview và submit, lỗi một phần và retry.
5. Nghiệm thu trải nghiệm bằng khả năng người dùng tự hoàn thành và khôi phục sau lỗi.

## 2. "Đúng bước" được xác định như thế nào?

Mỗi lỗi có một **thời điểm sớm nhất có thể phát hiện chính xác** và một **điểm trong hành trình mà người dùng có thể giải quyết**. Hai thời điểm này có thể khác nhau.

Ví dụ, tên service sai quy tắc có thể kiểm tra ngay tại trường nhập. Nhưng việc cluster staging còn đủ tài nguyên chỉ có thể đánh giá khi đã biết profile và environment, và vẫn cần kiểm tra lại lúc cấp phát vì tài nguyên có thể thay đổi.

| Bước hành trình | Người dùng đang quyết định gì? | Kiểm tra nên diễn ra | Phản hồi có ích nhất |
| --- | --- | --- | --- |
| **Khám phá** | Capability/template nào phù hợp? | Capability có khả dụng cho team/environment không? | Ẩn hoặc giải thích lựa chọn không đủ điều kiện, kèm phương án thay thế |
| **Chọn ngữ cảnh** | Service, owner, environment nào? | Có tồn tại, đúng vòng đời, thuộc phạm vi quyền? | Cảnh báo tại bước chọn, liên kết service hoặc cách xin quyền |
| **Nhập dữ liệu** | Tên, quy mô, TTL, data class... | Kiểu, định dạng, giới hạn đơn giản | Lỗi ngay cạnh field khi người dùng có thể sửa |
| **Hoàn tất nhóm trường** | Các lựa chọn có kết hợp được không? | Ràng buộc giữa nhiều field, dependency | Nêu rõ hai hoặc nhiều field liên quan và cách chọn lại |
| **Xem trước (plan)** | Yêu cầu có hợp lệ, khả thi, tác động gì? | Schema đầy đủ, quota, policy, pricing, tính khả thi | Danh sách vấn đề theo mức ưu tiên, liên kết quay về field hoặc bước cần sửa |
| **Gửi yêu cầu** | Có thể tạo operation chưa? | Quyền, idempotency, trạng thái hiện tại, dữ liệu plan có còn hợp lệ? | Mã yêu cầu hoặc lỗi cụ thể; không mất dữ liệu đã nhập |
| **Chờ approval** | Ai cần duyệt, vì sao? | Policy và quyết định reviewer | Trạng thái chờ, người/nhóm xử lý, kết quả từ chối và phương án điều chỉnh |
| **Provision/deploy** | Tài nguyên đang được tạo hay cập nhật? | Phụ thuộc, cloud/runtime, rollout, health | Trạng thái operation, bước lỗi, tài nguyên đã tạo và cách retry/rollback |
| **Sau khi READY** | Kết quả có dùng được không? | Connection/health, ownership, hướng dẫn sử dụng | Link tài nguyên, thông tin kết nối an toàn, dashboard và runbook |

**Quy tắc ra quyết định:** nếu lỗi thuộc thông tin người dùng đang nhập, chỉ vào trường cần sửa. Nếu lỗi liên quan đến quyền, ngân sách hoặc lựa chọn capability, chỉ vào quyết định đó. Nếu lỗi phát sinh trong hệ thống, đưa người dùng tới **operation và hành động phục hồi**; không quay lại đổ lỗi cho form.

### Sơ đồ quyết định kênh phản hồi

~~~mermaid
flowchart TD
    E["Phát hiện một vấn đề"] --> A{"Có liên quan input người dùng có thể sửa ngay?"}
    A -- "Có" --> B{"Chỉ một trường hay nhiều trường?"}
    B -- "Một trường" --> C["Thông báo ngay cạnh field"]
    B -- "Nhiều trường" --> D["Thông báo tại nhóm trường + liên kết"]
    A -- "Không" --> F{"Chưa gửi yêu cầu?"}
    F -- "Có" --> G["Plan/policy feedback và lựa chọn thay thế"]
    F -- "Không" --> H{"Là quyết định approval?"}
    H -- "Có" --> I["Approval status + lý do + chỉnh yêu cầu"]
    H -- "Không" --> J["Operation status + lỗi bước thực thi + phục hồi"]
    C --> K["Thông điệp rõ ràng và hành động tiếp theo"]
    D --> K
    G --> K
    I --> K
    J --> K
~~~

Sơ đồ mô tả nguyên tắc UX. Backend vẫn phải xác thực cuối cùng cho mọi đường vào, kể cả khi portal đã phát hiện lỗi sớm.

## 3. Phân loại lỗi theo nguồn gốc và khả năng khắc phục

Nếu mọi thất bại đều trở thành `VALIDATION_ERROR`, developer không biết nên sửa input hay chờ hệ thống phục hồi.

| Nhóm lỗi | Ví dụ trong IDP | Ai thường có thể khắc phục? | Nơi phản hồi hợp lý |
| --- | --- | --- | --- |
| **Cú pháp / định dạng** | Tên service chứa khoảng trắng không hợp lệ, TTL không phải số | Developer | Tại field, sau thời điểm nhập hợp lý |
| **Ràng buộc một field** | `storageGiB` vượt tối đa của profile | Developer | Tại field + gợi ý giá trị hợp lệ |
| **Ràng buộc nhiều field** | Production yêu cầu backup; TTL chỉ hợp lệ ở preview | Developer | Tại nhóm trường hoặc review step |
| **Ngữ cảnh / tham chiếu** | Service không tồn tại, template đã ngừng hỗ trợ | Developer hoặc owner | Khi chọn service/template và trước plan |
| **Quyền / policy** | Không đủ quyền trên team, data class bị cấm ở region | Developer/owner hoặc reviewer | Khi chọn ngữ cảnh và trong plan; backend từ chối |
| **Quota / ngân sách** | Team hết quota CPU hoặc storage | Developer hoặc người quản lý quota | Plan; kiểm tra lại khi submit/provision |
| **Xung đột / đồng thời** | Tên resource đã dùng; manifest có version cũ | Developer | Khi kiểm tra trùng, submit hoặc PR check |
| **Approval** | Security từ chối truy cập dữ liệu nhạy cảm | Developer, reviewer | Timeline review và lý do có thể chia sẻ |
| **Tạm thời / phụ thuộc** | Provider timeout, artifact registry lỗi | Nền tảng; có thể retry | Operation timeline, trạng thái retry |
| **Thất bại một phần** | Database đã tạo nhưng cấu hình secret thất bại | Platform/workflow owner | Operation chi tiết + thông tin cleanup |
| **Sức khỏe sau triển khai** | Rollout hoàn tất nhưng readiness probe không đạt | Service owner/platform | Deployment health, logs, runbook |
| **Không thể truy vấn trạng thái** | Portal mất kết nối status API | Nền tảng | Tại khối status, ghi rõ "chưa thể xác minh" |

**Phân loại theo khả năng hành động** hữu ích hơn phân loại theo exception nội bộ. Một lỗi "HTTP 500" có thể do platform; một lỗi "HTTP 409" có thể do developer chọn tên đã tồn tại. Cả hai cần ý nghĩa nghiệp vụ và hướng xử lý.

### Bốn câu hỏi để thiết kế mỗi lỗi

1. **Điều gì đã xảy ra?** Nói chính xác điều kiện không được đáp ứng.
2. **Điều đó ảnh hưởng gì?** Không gửi được yêu cầu, chưa cấp resource hay đang rollback?
3. **Người dùng có thể làm gì?** Sửa field, đổi profile, mở PR, xin quyền, retry hoặc liên hệ chủ sở hữu.
4. **Nếu chưa xử lý được, tìm ở đâu?** Operation ID, service ID, tài liệu, runbook hoặc support contact.

Không đưa raw stack trace hoặc tên máy nội bộ vào thông điệp cho developer khi chúng không giúp sửa lỗi.

## 4. Kiểm tra theo nhiều lớp: giảm vòng lặp nhưng giữ backend là nguồn quyết định

Một pipeline validation nên có nhiều lớp; mỗi lớp trả kết quả với **mức chắc chắn và phạm vi** rõ ràng.

~~~mermaid
flowchart LR
    UI["Portal form / CLI / manifest"] --> F["Field checks"]
    F --> S["Schema and cross-field checks"]
    S --> C["Context and catalog lookup"]
    C --> P["Permission and policy"]
    P --> Q["Quota and feasibility plan"]
    Q --> R["Submit / revalidate"]
    R --> W["Provisioning and rollout"]
    W --> H["Post-provision verification"]
    R --> O["Operation status"]
    W --> O
    H --> O
~~~

### 4.1. Kiểm tra ngay trong giao diện

Các kiểm tra không cần thông tin bí mật và không phụ thuộc hệ thống đang biến động có thể chạy tại client:

- Input bắt buộc sau khi người dùng đã có cơ hội nhập.
- Kiểu dữ liệu, enum, độ dài, định dạng tên và phạm vi giá trị tĩnh.
- Ràng buộc dễ giải thích giữa các trường đã nhập.
- Giá trị phụ thuộc vào lựa chọn đã đổi, ví dụ xóa TTL cũ khi chuyển từ preview sang persistent.

Lợi ích là phản hồi nhanh, nhưng dữ liệu client **không đáng tin cho quyết định an toàn**.

### 4.2. Kiểm tra ở schema/domain backend

Hệ thống nhận một payload chuẩn hóa, chạy schema validation và domain invariants. Đây là nguồn sự thật cho tính hợp lệ dù người dùng gửi qua API, CLI, portal hay Git. Ví dụ:

- Service ID và template version tuân cùng schema.
- Không cho tạo hai resource có cùng canonical ID.
- Production bắt buộc chỉ chọn các recovery profiles được hỗ trợ.
- Những trường không được chấp nhận bị phát hiện thay vì bỏ qua âm thầm.

### 4.3. Kiểm tra theo ngữ cảnh, policy và quota

Lớp này cần danh tính actor, owner, environment, data class, quota hiện tại và các quy tắc tổ chức. Chạy khi có đủ dữ liệu; tránh hỏi user điền hết form mới báo họ không có quyền chọn environment.

Kiểm tra sớm ở portal/plan mang tính **hướng dẫn**; backend phải xác thực lại khi submit và ở các mốc nhạy cảm trong workflow. Kết quả plan có thể hết hạn khi quota, policy hay trạng thái resource đổi.

### 4.4. Kiểm tra khả thi và kết quả thực tế

Plan có thể cho biết một profile được hỗ trợ nhưng chưa đảm bảo cloud provider hiện đủ capacity. Lúc thực thi mới biết một số lỗi về mạng, tài nguyên, dependency hoặc rollout. Sau thực thi, cần health verification trước khi khẳng định capability **READY**.

**Không thể kéo toàn bộ lỗi runtime về bước nhập liệu.** UX tốt là cho người dùng biết sự bất định từ trước, rồi đưa ra trạng thái và cách phục hồi khi kết quả thực tế khác dự báo.

## 5. Thời điểm hiển thị lỗi: đừng làm gián đoạn khi user đang suy nghĩ

Trước khi gọi validation, phân biệt **đang nhập**, **đã tương tác**, **đã rời trường** và **đã cố gắng đi tiếp**.

| Tình huống | Cách kiểm tra/phản hồi đề xuất | Vì sao |
| --- | --- | --- |
| Form vừa mở, input còn trống | Đánh dấu trường bắt buộc một cách trung tính; chưa cần nhiều cảnh báo đỏ | Tránh khiến người dùng nghĩ mình đã sai trước khi bắt đầu |
| Đang nhập một tên dài | Có thể hiển thị gợi ý quy tắc; không báo lỗi từng ký tự khi chuỗi chưa hoàn chỉnh | Tránh nhiễu và thay đổi trạng thái liên tục |
| Người dùng rời field | Kiểm tra định dạng và giới hạn đã rõ | Họ vừa hoàn tất một đơn vị nhập |
| Một field thay đổi ảnh hưởng field khác | Tính lại điều kiện và giải thích giá trị phụ thuộc | Ngăn dữ liệu cũ bất hợp lệ |
| Bấm "Tiếp tục"/"Xem trước" | Kiểm tra toàn bộ bước, tổng hợp lỗi và điều hướng về lỗi đầu tiên | Giúp sửa có hệ thống |
| Gửi plan/submit | Hiển thị đang kiểm tra và phản hồi kết quả backend | Các quy tắc động phải được xác thực |
| Đang cấp resource | Theo dõi theo operation, cập nhật trạng thái và lỗi từng bước | Lúc này người dùng không còn sửa form trực tiếp được |

Không có một quy tắc universal "validate mọi lần keypress" hay "chỉ validate khi submit". Ví dụ kiểm tra tên trùng cần gọi API có thể debounce hoặc chạy khi blur, nhưng báo ngay khi có kết quả vẫn cần lưu ý race condition.

### Tránh lỗi hiển thị quá sớm

Giả sử tên service cần 3–40 ký tự, bắt đầu bằng chữ thường. Người dùng định nhập `orders-api`.

**Không nên:** hiển thị lỗi "tên quá ngắn" ngay sau khi gõ `o`, lặp lại khi gõ `or`.

**Nên:** cho biết quy ước ngay từ đầu; sau khi field bị blur hoặc user bấm tiếp mới hiện lỗi nếu còn sai. Nếu dùng kiểm tra trong lúc gõ, có thể chỉ hiển thị trạng thái hỗ trợ không gây áp lực khi người dùng chưa hoàn thành.

### Tránh lỗi hiển thị quá muộn

Nếu user đã chọn `production` và không có quyền quản lý môi trường đó, báo sớm ở phần lựa chọn environment hoặc khi truy vấn eligibility. Đừng để họ nhập đầy đủ cấu hình rồi mới báo `FORBIDDEN` sau submit.

**Lưu ý quyền:** giao diện có thể gợi ý environment người dùng được phép thao tác, nhưng việc ẩn/khóa UI không thay thế authorization backend.

## 6. Thiết kế một thông điệp lỗi có thể hành động

Một thông điệp dễ hiểu thường có dạng:

> **[Vấn đề cụ thể]** + **[Nguyên nhân hoặc giới hạn]** + **[Cách sửa ngay tại đây]**.

Ví dụ:

| Thông báo kém | Thông báo có thể hành động |
| --- | --- |
| "Invalid input" | "Tên dịch vụ phải bắt đầu bằng chữ thường và chỉ gồm chữ thường, số hoặc dấu gạch nối." |
| "Quota exceeded" | "Team `team-commerce` còn 2 GiB storage ở staging; yêu cầu 20 GiB. Hãy giảm dung lượng hoặc đề nghị tăng quota." |
| "Forbidden" | "Tài khoản hiện tại không có quyền tạo tài nguyên production cho `orders-api`. Xem quy trình yêu cầu quyền." |
| "Conflict" | "Resource `orders-db` đã tồn tại trong staging. Mở resource hiện có hoặc chọn tên khác." |
| "Deploy failed" | "Rollout `orders-api` chưa đạt readiness sau khi áp dụng cấu hình. Mở health check và logs của deployment." |
| "Something went wrong" | "Yêu cầu đã được ghi nhận nhưng bước tạo pipeline thất bại. Mã operation `op-1042`; có thể thử lại bước này từ trang trạng thái." |

Những tên và số liệu trong bảng chỉ là ví dụ; sản phẩm phải lấy quota, ID, kết quả health và hướng khắc phục từ dữ liệu thật.

### Những thành phần nên có trong hệ thống lỗi

- **Mã domain ổn định:** `SERVICE_NAME_INVALID`, `QUOTA_EXCEEDED`, `POLICY_DENIED`, `RESOURCE_ALREADY_EXISTS`.
- **Thông điệp ngắn hướng tới người dùng:** hiển thị bằng ngôn ngữ của giao diện.
- **Liên kết trường/bước:** path như `spec.resources.storageGiB` hoặc step ID như `review.capacity`.
- **Severity và blocking status:** lỗi chặn, cảnh báo, thông tin; không lạm dụng "warning" nếu thực chất không thể tiếp tục.
- **Hướng khắc phục:** sửa trực tiếp, chọn profile khác, xin quyền, chờ, retry hoặc mở runbook.
- **Request/operation ID:** để tìm lại tình huống và hỗ trợ kỹ thuật.
- **Retryability:** có nên thử lại và theo điều kiện nào; tránh lời khuyên retry vô điều kiện.
- **Các liên kết liên quan:** tài liệu, policy, resource tồn tại, approval hoặc logs phù hợp với quyền.

Không nhất thiết hiển thị mọi trường kỹ thuật này trong một dòng. Portal có thể hiện thông điệp ngắn và nút hành động, còn API trả mã, path và metadata đầy đủ cho máy đọc.

## 7. Mô hình dữ liệu lỗi thống nhất cho portal, CLI, API và Git

Nếu mỗi kênh tự viết lỗi riêng, định nghĩa dễ lệch nhau. Nên có **error contract** dùng chung cho một loại lỗi domain.

Ví dụ schema phản hồi minh họa:

~~~json
{
  "code": "QUOTA_EXCEEDED",
  "message": "Storage quota is insufficient for this request.",
  "severity": "error",
  "blocking": true,
  "target": {
    "step": "review.capacity",
    "field": "spec.resources.storageGiB"
  },
  "context": {
    "requestedGiB": 20,
    "availableGiB": 2,
    "environment": "staging"
  },
  "retryable": false,
  "actions": [
    {
      "id": "reduce-request",
      "label": "Giảm dung lượng yêu cầu",
      "kind": "edit-field"
    },
    {
      "id": "request-quota",
      "label": "Yêu cầu tăng quota",
      "kind": "open-policy-guide",
      "href": "/docs/quotas"
    }
  ],
  "requestId": "req-1042",
  "correlationId": "trace-abc"
}
~~~

Đây là **hợp đồng minh họa**; tên trường, loại action và phương thức định tuyến cần được phiên bản hóa trong hệ thống thật. Một số trường context có thể bị lọc theo quyền người gọi.

Một điểm quan trọng: **`code` là hằng số cho tích hợp**, còn `message` được phép dịch hoặc cải tiến nội dung. Không viết script parse tiếng Việt của `message` để quyết định lỗi.

### Ma trận trình bày theo kênh

| Tình huống | Portal | CLI | API | Git/PR |
| --- | --- | --- | --- | --- |
| Field sai định dạng | Inline error và focus tới field | Stderr + field + exit code | Validation response với field path | Check chỉ manifest path/dòng liên quan |
| Policy từ chối | Thông báo tại preview và hướng xin quyền | Mã lỗi + link policy | Structured error code và status phù hợp | Required check báo policy vi phạm |
| Quota thiếu | Đề xuất chọn size khác | Giá trị hiện tại + lệnh phù hợp | Context/limits được phép công bố | Comment/check tóm tắt tác động |
| Cần approval | Timeline đang chờ và link review | Operation ID + `WAITING_APPROVAL` | `202` + trạng thái operation | PR hiển thị reviewer/required checks |
| Provisioning lỗi | Trang operation + bước lỗi | `operations get` / `logs` | Operation status + failure details | Liên kết check/deployment status |
| Dữ liệu status bị trễ | "Cập nhật lần cuối lúc..." | Timestamp, trạng thái nguồn | `updatedAt`, `observedAt` | Check phản ánh lần đồng bộ cuối |

Một API client có thể dùng JSON; developer dùng terminal cần văn bản gọn. Sự nhất quán nằm ở **mã lỗi, nguyên nhân và đường phục hồi**, không ở hình thức.

## 8. Ví dụ xuyên suốt: tạo database cho một service

Giả sử developer muốn cấp một PostgreSQL database cho `team-commerce/orders-api` trên staging.

### 8.1. Bước chọn service và capability

User chọn "Database quan hệ được quản lý". Portal có thể dùng service catalog để lọc service họ có quyền sửa, giải thích template nào được hỗ trợ và môi trường nào chưa đủ điều kiện.

Một dữ liệu yêu cầu có thể như sau:

~~~yaml
apiVersion: idp.example.internal/v1
kind: CapabilityRequest
metadata:
  name: orders-db
spec:
  serviceRef: team-commerce/orders-api
  environment: staging
  capability: managed-relational-database
  intent:
    workload: transactional
    size: standard
    dataClass: internal
    storageGiB: 20
    backupRetentionDays: 7
~~~

Đây là manifest **minh họa**, không phải API thực của một IDP cụ thể.

Nếu `orders-api` đã bị decommission, lỗi nên xuất hiện ngay trong bước chọn service: "Service này không còn nhận resource mới", kèm đường dẫn service status và owner.

### 8.2. Bước nhập liệu: lỗi thuộc trường nào thì sửa ở đó

Ví dụ user nhập `storageGiB = -10`. Đây là lỗi field-level; không cần gọi cloud provider để phát hiện. Trường dung lượng nên hiển thị:

> Dung lượng phải lớn hơn 0 GiB. Chọn giá trị từ 1 đến giới hạn của profile.

Nếu profile `standard` có ngưỡng thực tế theo môi trường, hệ thống có thể tải ngưỡng từ capability catalog. Khi user đổi profile, phải tính lại validation; không giữ âm thầm giá trị không còn hợp lệ.

### 8.3. Bước xem trước: kiểm tra nghiệp vụ và quota

Yêu cầu đã đúng schema nhưng team chỉ còn 10 GiB quota. Bước preview trả về:

~~~json
{
  "planId": "plan-1042",
  "status": "BLOCKED",
  "errors": [
    {
      "code": "QUOTA_EXCEEDED",
      "target": {
        "step": "capacity",
        "field": "spec.intent.storageGiB"
      },
      "context": {
        "requestedGiB": 20,
        "availableGiB": 10
      },
      "retryable": false
    }
  ]
}
~~~

UI đưa người dùng về trường dung lượng, gợi ý giảm yêu cầu hoặc gửi luồng tăng quota. Không chỉ báo "Plan failed" ở cuối trang.

### 8.4. Bước gửi: xác thực lại điều kiện

Developer đổi dung lượng xuống 8 GiB, preview thành công. Trong khi họ đang xem trước, một yêu cầu khác sử dụng hết quota.

Khi submit, backend **không được tin plan cũ tuyệt đối**. Nó phải kiểm tra lại quyền, quota và những điều kiện thay đổi theo thời gian. Nếu thiếu quota, trả cùng domain error và làm mới preview. Trường đã nhập phải được giữ.

### 8.5. Bước cấp phát: lỗi vận hành không trở thành lỗi nhập liệu

Nếu database đã được tạo nhưng bước thiết lập service binding thất bại, response submit ban đầu không phải "lỗi field". Đây là lỗi operation; status nên mô tả:

> Database đã được tạo, nhưng chưa cấu hình được quyền kết nối từ `orders-api`. Trạng thái: `FAILED_PARTIAL`. Vui lòng mở operation `op-1042` để xem bước thất bại và quy trình khôi phục.

Workflow cần quyết định có thể retry riêng bước binding, phải cleanup resource hay cần platform operator xử lý. Developer không nên bị bắt nhập lại toàn bộ form để "thử lại từ đầu".

### 8.6. Bước bàn giao: kiểm tra thực sự dùng được

Chỉ khi đạt tiêu chí đã công bố mới thông báo capability **READY**. Trang kết quả nên có database resource ID, tham chiếu secret an toàn, hướng dẫn kết nối, dashboard và cách quản lý vòng đời. Không hiển thị mật khẩu plaintext.

## 9. Thiết kế validation cho form động và ràng buộc nhiều trường

Biểu mẫu IDP thường có **conditional fields**: chỉ hiển thị TTL cho môi trường tạm; hiển thị lựa chọn replication khi chọn HA; yêu cầu data classification khi tạo storage chứa dữ liệu.

### Quy tắc quan trọng

1. **Ràng buộc phải nằm trong domain schema/policy**, không chỉ trong thành phần UI.
2. Khi field điều khiển thay đổi, UI phải đánh giá lại các field phụ thuộc và thông báo rõ điều gì bị reset.
3. Field đang ẩn không được âm thầm gửi lại giá trị cũ nếu không còn phù hợp.
4. Một lỗi liên quan nhiều field nên được hiển thị ở **nhóm ra quyết định**, không gán ngẫu nhiên cho field đầu tiên.
5. Các ràng buộc động theo environment/owner phải cập nhật từ backend với trạng thái "đang kiểm tra".
6. Khi thiếu dữ liệu cần thiết, hệ thống nên báo thiếu điều kiện trước khi chạy các quy tắc phụ thuộc; tránh phát ra nhiều lỗi kéo theo.

Ví dụ: production yêu cầu backup retention ít nhất theo chính sách tổ chức. Nếu user đổi environment từ dev sang production và giá trị cũ thấp hơn mức tối thiểu, form nên nói:

> Chế độ production yêu cầu thời gian giữ bản sao lưu theo chính sách. Hãy chọn profile sao lưu hợp lệ hoặc trở lại môi trường dev.

Đồng thời giải thích giá trị mới do profile đề xuất, **không âm thầm đổi** một lựa chọn có tác động chi phí hay retention mà không cho người dùng biết.

### Phân biệt trạng thái một field

~~~text
PRISTINE:   Chưa được tương tác, đang có gợi ý
EDITING:    Người dùng đang nhập, ưu tiên trợ giúp hơn cảnh báo
CHECKING:   Đang kiểm tra quy tắc cần backend
VALID:      Hợp lệ theo thông tin hiện có
INVALID:    Có lỗi cụ thể cần sửa
STALE:      Kết quả kiểm tra cũ không còn áp dụng sau khi input đổi
~~~

Đây là trạng thái **của quá trình kiểm tra UI**, không phải state machine của yêu cầu cấp phát. Không nên nhầm `CHECKING` trong form với `PROVISIONING` trong operation.

## 10. Validation bất đồng bộ: kiểm tra tên trùng, quota và quyền

Một số phép kiểm tra không thể hoàn tất tức thì. Ví dụ kiểm tra tên service đã tồn tại cần truy vấn catalog; quota cần đọc hệ thống quản lý tài nguyên.

### Tránh kết quả trả về sai thứ tự

Giả sử user gõ `orders`, backend bắt đầu kiểm tra; ngay sau đó user đổi thành `orders-api`. Request đầu có thể trả về sau request sau. Nếu UI vô điều kiện hiển thị kết quả cuối cùng nhận được, tên mới có thể bị gắn lỗi của tên cũ.

Pseudocode minh họa:

~~~text
onNameChanged(newName):
    currentName = newName
    markAvailabilityAsStale()
    scheduleDebouncedCheck(newName)

async checkAvailability(name, generation):
    result = await api.lookupAvailability(name)

    if generation != latestGeneration:
        return  # Kết quả cũ; không áp dụng

    if name != currentName:
        return  # Giá trị đã đổi trong lúc chờ

    renderAvailability(result)
~~~

Có thể dùng cancellation signal hoặc generation number. **Debounce** giúp giảm số request nhưng không tự giải quyết hoàn toàn trường hợp response tới sai thứ tự; vẫn cần kiểm tra kết quả còn khớp input hiện tại.

### Phân biệt khả dụng dự kiến với đảm bảo dành chỗ

Kết quả "Tên chưa được dùng" tại thời điểm kiểm tra **không đặt chỗ tên đó**. Backend cần có thao tác tạo duy nhất/transaction hoặc cơ chế reservation khi submit để xử lý xung đột.

Tương tự, thông báo "quota hiện đủ" ở preview không cam kết rằng quota không đổi trước khi provision. Nếu quota là tài nguyên tranh chấp, có thể cần reservation với TTL hoặc transaction; nếu không, revalidation và lỗi có thể hành động là bắt buộc.

### Khi dịch vụ validation không sẵn sàng

Không biến lỗi mạng thành "Tên trùng". Nên phân biệt rõ:

> Chưa kiểm tra được tên vì dịch vụ catalog đang gián đoạn. Bạn có thể thử lại kiểm tra; nếu tiếp tục gửi, backend vẫn sẽ xác thực trước khi tạo.

Việc cho phép đi tiếp hay chặn ở bước này tùy mức rủi ro và năng lực backend. Với kiểm tra quyền/chính sách trọng yếu, không bỏ qua chỉ vì dịch vụ validation tạm lỗi.

## 11. Hợp đồng API: xác thực, lỗi có cấu trúc và operation bất đồng bộ

Vì portal, CLI, Git và CI đều có thể gọi IDP, **backend phải là nơi giữ hợp đồng lỗi chuẩn**.

### Phản hồi lỗi validation

Ví dụ một API request không phù hợp:

~~~http
POST /v1/capability-requests
Authorization: Bearer <access-token>
Content-Type: application/json

{
  "serviceRef": "team-commerce/orders-api",
  "environment": "staging",
  "intent": {
    "storageGiB": -5
  }
}
~~~

Phản hồi minh họa:

~~~http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/json

{
  "code": "REQUEST_VALIDATION_FAILED",
  "message": "One or more fields are invalid.",
  "errors": [
    {
      "code": "STORAGE_OUT_OF_RANGE",
      "path": "intent.storageGiB",
      "message": "Storage must be greater than zero.",
      "allowed": {"minExclusive": 0}
    }
  ],
  "requestId": "req-2042"
}
~~~

Trong thiết kế thực tế, hãy chọn quy ước HTTP status và response schema nhất quán, công bố rõ trong API reference. Ví dụ trên sử dụng `422` cho dữ liệu cú pháp hợp lệ nhưng vi phạm ràng buộc domain. Một hệ thống khác có thể dùng `400` có chủ đích, nhưng không nên đổi tùy kênh.

### Phân biệt lỗi request với operation đã nhận

Khi yêu cầu hợp lệ nhưng cần thời gian provision, API có thể trả:

~~~http
HTTP/1.1 202 Accepted
Location: /v1/operations/op-2042
Content-Type: application/json

{
  "operationId": "op-2042",
  "status": "QUEUED",
  "links": {"self": "/v1/operations/op-2042"}
}
~~~

Nếu provisioning thất bại sau đó, lỗi thuộc **operation**:

~~~json
{
  "operationId": "op-2042",
  "status": "FAILED",
  "step": "configure-service-binding",
  "error": {
    "code": "SERVICE_BINDING_FAILED",
    "message": "Unable to configure access for the target service.",
    "retryable": true,
    "remediation": "Retry the binding step from this operation if authorized."
  },
  "resourceId": "db-2042",
  "updatedAt": "2026-12-01T08:24:30Z"
}
~~~

Lỗi không được bị đẩy về trường nhập chỉ vì operation ban đầu xuất phát từ form.

### HTTP status và domain error code

| HTTP status thường gặp | Ý nghĩa ở ranh giới API | Thông tin cần bổ sung |
| --- | --- | --- |
| `400` | Request không đúng định dạng/giao thức theo quy ước API | Trường hoặc cấu trúc cần sửa |
| `401` | Không có xác thực hợp lệ | Cách đăng nhập/cấp lại token phù hợp |
| `403` | Đã xác thực nhưng không có quyền | Action/target bị hạn chế và hướng xin quyền có thể công bố |
| `404` | Không tìm thấy hoặc không được phép tiết lộ đối tượng | Resource path, khả năng sửa ID nếu phù hợp |
| `409` | Xung đột trạng thái hiện tại | Tài nguyên trùng, version hiện hành hoặc cách đọc lại |
| `412` | Điều kiện tiền đề/version không còn đúng | Refresh state/ETag và gửi lại có kiểm soát |
| `422` | Payload hợp cú pháp nhưng vi phạm ràng buộc dữ liệu | Domain error code, field path, giá trị hợp lệ |
| `429` | Vượt giới hạn request rate | Thông tin thời gian retry khi có |
| `500`/`503` | Lỗi hệ thống hoặc phụ thuộc | Request/correlation ID, trạng thái thử lại và trang incident nếu có |

Đây là **quy ước tham khảo**; không phải tất cả API dùng mọi status. Cần giữ thống nhất giữa tài liệu, client SDK, CLI, portal và automated consumers. Không tiết lộ một resource nhạy cảm qua thông báo 403/404 nếu policy không cho phép.

### Idempotency: tránh tạo trùng khi mạng lỗi

Nếu user bấm Submit và mạng timeout, họ có thể không biết request đã được tiếp nhận hay chưa. Portal cần giữ một submission ID ổn định; API có thể nhận `Idempotency-Key` với định nghĩa rõ về thời hạn và phạm vi; CLI có thể cung cấp key khi retry. Nếu gửi lại cùng key và payload hợp lệ, backend trả lại kết quả operation đã có thay vì cấp resource trùng.

**Không tự suy luận timeout client là operation thất bại.** Nếu chưa rõ, UI nên nói "Chưa xác nhận được kết quả gửi" và cung cấp cách tra cứu request/operation hoặc gửi lại an toàn.

## 12. Phản hồi trong CLI: nhanh, dễ đọc, hữu ích cho automation

CLI nên cung cấp thông tin ngắn gọn khi chạy thủ công, đồng thời giữ kết quả máy đọc được cho scripts:

~~~bash
# Các lệnh chỉ để minh họa
idp resources plan --file database-request.yaml
idp resources create --file database-request.yaml
idp operations get op-2042 --output json
~~~

Ví dụ lỗi tương tác:

~~~text
ERROR QUOTA_EXCEEDED
Không thể tạo database "orders-db" ở staging.
Dung lượng yêu cầu: 20 GiB; quota hiện còn: 10 GiB.

Cách xử lý:
  - Sửa intent.storageGiB trong database-request.yaml.
  - Hoặc yêu cầu tăng quota theo tài liệu /docs/quotas.

Request ID: req-2042
~~~

Cần bảo đảm:

- Lỗi chặn trả **exit code khác 0** khi chưa tạo operation; kết quả status command được tài liệu hóa rõ.
- `--output json` có code và field path ổn định, không buộc script parse thông điệp.
- Dùng stderr cho diagnostic thích hợp, stdout cho kết quả có cấu trúc.
- Không yêu cầu prompt tương tác khi chạy CI nếu có non-interactive mode.
- Không in access token, secret hoặc payload nhạy cảm trong stack trace.
- Nếu operation đã tạo nhưng còn chạy, CLI phải nói rõ **đã được tiếp nhận**, không dùng từ "thành công" theo nghĩa resource sẵn sàng.
- Có thể dùng lệnh `operations wait` để chờ trạng thái cuối; khi timeout chờ, vẫn trả operation ID cho người dùng.

CLI không nên bỏ qua cùng validation/policy chỉ vì là người dùng thành thạo.

## 13. Phản hồi trong Git và PR: sửa đúng file, đúng dòng, đúng thay đổi

Với tài nguyên GitOps, developer thường đưa manifest vào PR. Trải nghiệm tốt là phát hiện lỗi **khi review**, gắn thông báo với file và trường liên quan trước khi merge.

Ví dụ manifest:

~~~yaml
apiVersion: idp.example.internal/v1
kind: Database
metadata:
  name: orders-db
spec:
  serviceRef: team-commerce/orders-api
  environment: production
  size: large
  backupRetentionDays: 0
~~~

Nếu policy yêu cầu backup production, check có thể báo:

> `POLICY_BACKUP_REQUIRED` tại `services/orders-api/database.yaml`, field `spec.backupRetentionDays`: profile production cần backup retention hợp lệ. Hãy chọn giá trị được policy cho phép hoặc thay đổi profile phù hợp.

Nên để thông báo nằm trong **PR check/annotation** có thể thấy trực tiếp, kèm liên kết tới chính sách và plan. Một status check đỏ không có giải thích sẽ đẩy developer sang tìm log thủ công.

### Hai lớp kiểm tra quan trọng

1. **PR validation:** schema, policy, diff, tác động ước tính, quyền reviewer, quota nếu có thể.
2. **Reconciler/runtime validation:** xác thực lại manifest/policy khi áp dụng, xử lý capacity thực, drift, rollout và health.

PR được merge chỉ nói rằng thay đổi **đã được chấp nhận vào nguồn trạng thái mong muốn**; chưa đảm bảo hạ tầng đã đồng bộ hoặc ứng dụng sẵn sàng. Khi reconciliation hoặc rollout lỗi, liên kết lỗi trở lại PR, commit và operation/deployment tương ứng.

Nếu policy thay đổi trong lúc PR chờ review, checks cần được chạy lại theo quy trình; không để manifest đã được approve từ nhiều ngày trước áp dụng theo giả định an toàn cũ.

## 14. Phê duyệt là một bước riêng, không phải "form bị lỗi"

Một yêu cầu production có thể vượt ranh giới quyền thường ngày nhưng vẫn hợp lệ về mặt dữ liệu. Nền tảng có thể chấp nhận và chuyển sang **WAITING_APPROVAL**.

Phân biệt:

- **Invalid:** request sai schema/domain, không nên tạo operation provisioning.
- **Denied:** policy cấm hành động trong điều kiện hiện tại; cần chỉnh nhu cầu, yêu cầu quyền hoặc ngoại lệ.
- **Needs approval:** policy cho phép tiến hành sau khi có reviewer chấp thuận; user cần theo dõi.
- **Approved but not yet executed:** approval hoàn tất nhưng provision còn chờ.
- **Rejected by reviewer:** reviewer từ chối với lý do phù hợp quyền xem; user có thể sửa yêu cầu hoặc kết thúc.

Timeline trên portal nên trả lời: đang chờ ai/nhóm nào, vì sao, tạo lúc nào, link review ở đâu và có thể thay đổi gì. CLI/API nên trả trạng thái và link tương ứng. Với Git, PR hiển thị required reviewer/checks.

Không hiện "Yêu cầu không hợp lệ" chỉ vì đang chờ duyệt. Cũng không hứa "Approval complete" tương đương "Deployment ready".

## 15. Operation bất đồng bộ: phản hồi tại điểm có thể phục hồi

Một workflow cấp dịch vụ có nhiều bước:

~~~mermaid
stateDiagram-v2
    [*] --> RECEIVED
    RECEIVED --> VALIDATING
    VALIDATING --> REJECTED: Invalid / denied
    VALIDATING --> WAITING_APPROVAL: Needs review
    VALIDATING --> QUEUED: Allowed
    WAITING_APPROVAL --> QUEUED: Approved
    WAITING_APPROVAL --> REJECTED: Review denied
    QUEUED --> RUNNING
    RUNNING --> VERIFYING: Steps completed
    VERIFYING --> READY: Health checks passed
    RUNNING --> FAILED: Provision step failed
    VERIFYING --> FAILED: Verification failed
    FAILED --> RETRYING: Authorized retry
    RETRYING --> RUNNING
    READY --> [*]
    REJECTED --> [*]
~~~

Ví dụ thực tế có thể thêm `CANCELLING`, `CANCELLED`, `PARTIAL` hoặc `ROLLING_BACK`. Điều kiện chuyển trạng thái và tiêu chí `READY` phải được công bố.

### Trường hợp thất bại một phần

Một workflow tạo database, secret reference và service binding gồm ba bước. Nếu database đã tạo nhưng binding lỗi, cần thể hiện:

| Thành phần | Trạng thái | Ý nghĩa |
| --- | --- | --- |
| Database instance | CREATED | Có resource thực tế, có thể phát sinh chi phí |
| Secret reference | CREATED | Tham chiếu đã có, quyền truy cập vẫn được kiểm soát |
| Service binding | FAILED | Ứng dụng chưa được quyền kết nối |
| Overall operation | FAILED/PARTIAL | Capability chưa dùng được |

Tùy quy trình, nền tảng có thể **retry bước binding**, **bù trừ và cleanup** hoặc **chuyển operator điều tra**. Điều cần tránh là tạo database thứ hai khi user bấm "Thử lại" ở trang kết quả.

### Hiển thị error provenance

Bên cạnh mã lỗi, có thể gắn source:

~~~json
{
  "operationId": "op-2042",
  "state": "FAILED",
  "failedStep": "configure-service-binding",
  "component": "service-binding-controller",
  "error": {
    "code": "TARGET_IDENTITY_NOT_READY",
    "retryable": true,
    "userMessage": "Workload identity của service chưa sẵn sàng.",
    "nextAction": "Kiểm tra trạng thái identity rồi thử lại bước binding."
  },
  "links": {
    "service": "/services/team-commerce/orders-api",
    "runbook": "/runbooks/service-bindings"
  }
}
~~~

Tên component kỹ thuật có thể hiển thị trong phần chi tiết dành cho người có quyền. Màn hình mặc định nên ưu tiên thông điệp hiểu được và hành động phù hợp.

## 16. Dữ liệu thay đổi giữa các bước: chống quyết định trên thông tin cũ

Trong IDP, người dùng có thể giữ form mở lâu; template, quota, policy, owner hoặc capacity thay đổi trong lúc đó.

**Time-of-check to time-of-use (TOCTOU):** kiểm tra hợp lệ tại thời điểm A không đảm bảo hợp lệ tại thời điểm B.

Một thiết kế chắc chắn cần:

1. Có **plan ID hoặc snapshot/version** gắn với input, template và những điều kiện quan trọng.
2. Công bố **thời hạn hiệu lực** của plan nếu có.
3. Khi người dùng sửa field, đánh dấu plan cũ `STALE` và yêu cầu xem trước lại trước khi submit.
4. Backend kiểm tra lại policy, authorization, quota và khả thi khi submit hoặc ngay trước bước thực thi cần thiết.
5. Nếu trạng thái thay đổi, trả lỗi có nguyên nhân và lựa chọn **làm mới plan**; giữ dữ liệu nhập.
6. Với resource tranh chấp, dùng reservation/transaction hoặc cơ chế đồng bộ phù hợp; không hứa capacity chỉ dựa trên truy vấn đọc.
7. Lưu version/dấu vết policy và template đã áp dụng để có thể giải thích về sau.

Ví dụ:

~~~json
{
  "code": "PLAN_OUTDATED",
  "message": "Preview no longer matches current quota and policy.",
  "retryable": false,
  "actions": [
    {"id": "refresh-plan", "label": "Cập nhật bản xem trước"}
  ],
  "affectedFields": ["spec.intent.size", "spec.environment"]
}
~~~

Đây là phản hồi **khác** với lỗi "dữ liệu người dùng nhập sai". User đã làm đúng tại thời điểm plan trước; nền tảng cần giải thích điều kiện mới.

### Nhất quán trạng thái giữa nhiều kênh

Nếu API nói `WAITING_APPROVAL` nhưng portal hiển thị `READY` từ cache cũ, người dùng có thể bắt đầu dùng một resource chưa tồn tại. Mỗi kênh nên thể hiện `updatedAt`/`observedAt`, nguồn trạng thái và khả năng refresh. Khi status API lỗi, báo "không xác minh được trạng thái" thay vì suy đoán thành công.

## 17. Phân biệt warning, error và thông tin

Không phải thông báo nào cũng cần màu đỏ hoặc chặn bước tiếp theo.

| Mức | Ví dụ | Hành vi phù hợp |
| --- | --- | --- |
| **Information** | Template này sẽ tự tạo dashboard và service account | Giúp hiểu kết quả, không chặn |
| **Recommendation** | Profile standard thường phù hợp staging, có thể tăng sau | Gợi ý, không ép |
| **Warning** | Profile này có thể tăng chi phí hoặc gây downtime khi sửa | Nêu tác động rõ, yêu cầu xác nhận nếu policy cần |
| **Blocking error** | Thiếu quyền, vi phạm policy, dữ liệu không hợp lệ | Không gửi/apply được; chỉ chỗ sửa |
| **System failure** | Cloud adapter không phản hồi | Theo dõi operation, hướng retry/escalation |

Nhiều thiết kế mắc hai lỗi đối nghịch:

- **Lạm dụng warning:** thông báo đỏ ở khắp nơi làm user quen bỏ qua.
- **Hạ nhẹ lỗi chặn:** dùng toast "Có vấn đề nhỏ" rồi cho thực thi thay đổi production không hợp lệ.

Severity phải phản ánh ảnh hưởng thực tế. Quyền, data protection và rollback policy không thể chỉ được "cảnh báo cho biết" nếu chúng là guardrail bắt buộc.

## 18. Trợ năng, ngôn ngữ và khả năng tìm thấy lỗi

Thông báo đúng về nội dung nhưng khó tìm hoặc không dùng được bằng bàn phím vẫn là trải nghiệm lỗi kém.

### Trong portal

- Hiển thị lỗi gần trường liên quan; kèm **tóm tắt lỗi ở đầu bước** nếu nhiều trường có vấn đề.
- Khi user bấm tiếp với lỗi, chuyển focus hợp lý tới phần tóm tắt hoặc field đầu tiên; bảo đảm sử dụng bằng bàn phím.
- Liên kết nhãn, mô tả hỗ trợ và thông báo lỗi với field bằng cơ chế accessibility phù hợp.
- Trạng thái validation bất đồng bộ cần được công bố cho công nghệ hỗ trợ, nhưng tránh thông báo liên tục từng ký tự.
- Không chỉ dùng màu sắc hoặc biểu tượng để phân biệt lỗi; có văn bản rõ.
- Với trang dài, mỗi lỗi trong summary có liên kết tới nơi cần sửa.
- Giữ input đã nhập khi validation hoặc submit thất bại; khi có thể, duy trì ngữ cảnh cuộn và trạng thái bước.
- Khi lỗi xảy ra sau submit, không chỉ hiện toast tự biến mất; lưu thông tin bền vững ở trang operation.

### Trong CLI và API

CLI cần thông điệp không phụ thuộc màu, có thể đọc trong terminal hẹp, không bị format phá vỡ khi chuyển qua pipe; JSON output dành cho automation. API nên có **code, field path, request ID** ổn định. Không bắt client parse câu tiếng Việt trong `message`.

### Bản địa hóa

Có thể dịch nhãn và lời khuyên, nhưng code, canonical IDs, schema paths và trạng thái máy đọc được cần ổn định. Tránh đưa quá nhiều thuật ngữ kỹ thuật vào thông điệp chính; phần "chi tiết kỹ thuật" có thể dành cho người cần.

Ví dụ nên nói "Bạn chưa có quyền triển khai lên production" thay vì "RBAC denied by policy evaluator", nhưng vẫn giữ `POLICY_DENIED` trong structured error.

## 19. Bảo mật và quyền riêng tư trong lỗi

Thông báo lỗi là một bề mặt dễ vô tình làm lộ thông tin. Ví dụ kiểm tra tên database có thể tiết lộ tồn tại của database thuộc team khác nếu API trả metadata chi tiết cho người không có quyền.

Các nguyên tắc cần áp dụng:

1. **Không phản hồi dữ liệu không được phép xem:** resource ID, owner, cấu hình, quota hoặc policy chi tiết của nhóm khác chỉ hiển thị theo quyền.
2. **Không in secret:** token, mật khẩu, chuỗi kết nối có credential, khóa hoặc payload nhạy cảm không xuất hiện trong error message, log CLI, PR check hay portal.
3. **Không trả stack trace nội bộ cho user thường:** cần correlation ID để operator tìm log đầy đủ trong kênh được bảo vệ.
4. **Phân biệt 403/404 theo mô hình bảo mật:** đôi khi cần che giấu sự tồn tại của đối tượng; phải nhất quán theo policy công bố.
5. **Giới hạn kiểm tra tên trùng/khả dụng:** tránh tạo endpoint có thể bị lạm dụng để liệt kê tài nguyên riêng tư.
6. **Lưu lịch sử tối thiểu cần thiết:** request ID, code, target, timestamp và trạng thái; loại bỏ dữ liệu nhạy cảm khỏi telemetry.
7. **Trợ giúp phải theo vai trò:** developer thấy bước tự sửa được; operator có thể xem log sâu hơn khi có quyền.

Thông điệp đủ cụ thể để hành động không có nghĩa phải tiết lộ mọi thông tin hạ tầng bên dưới.

## 20. Đo lường phản hồi lỗi như một tính năng của sản phẩm

Nếu chỉ đo số request thành công, nhóm platform có thể bỏ sót việc user mất nhiều lần nhập, phải hỏi đồng nghiệp hoặc mở ticket mới đi tiếp được.

| Chỉ số | Cách đo gợi ý | Câu hỏi muốn trả lời |
| --- | --- | --- |
| **Validation failure rate** | Số yêu cầu có validation error trên số lần tương tác, theo bước và code | Trường nào gây nhầm lẫn nhiều nhất? |
| **First-pass valid submission** | Tỷ lệ gửi lần đầu hợp lệ | Form và default có dễ hiểu? |
| **Time to resolve validation** | Từ lỗi đầu tới khi qua được cùng bước | Thông báo có giúp user sửa nhanh? |
| **Error recovery rate** | Tỷ lệ operation thất bại rồi phục hồi qua retry/sửa có kiểm soát | Đường khôi phục có thực sự dùng được? |
| **Abandonment after error** | Tỷ lệ bỏ dở sau lỗi, theo code/step | Lỗi nào khiến user bế tắc? |
| **Duplicate operation rate** | Tỷ lệ tài nguyên trùng do submit lại hoặc retry | Idempotency và phản hồi submit có đủ rõ? |
| **Support tickets per 100 requests** | Số ticket liên quan đến validation/approval/provision | Self-service có giảm phụ thuộc platform team? |
| **Time to usable capability** | Thời gian từ bắt đầu tới READY | Người dùng có đạt kết quả thực hay không? |
| **Status mismatch rate** | Số tình huống portal/CLI/API hiển thị trái nhau ngoài ngưỡng trễ | Có vấn đề đồng bộ trạng thái? |
| **Developer satisfaction** | Khảo sát sau lỗi và phỏng vấn theo hành trình | Thông điệp có đáng tin và dễ hiểu? |

Để phân tích theo hành trình, có thể ghi một sự kiện với `serviceId`, `requestId`/`operationId`, `stepId`, `errorCode`, `entryChannel`, `outcome` và timestamp. Hạn chế dữ liệu cá nhân và bí mật; cần chống đếm trùng khi một lỗi được render nhiều lần trong cùng lượt.

**Cách cải tiến:** phân nhóm error code xuất hiện nhiều, quan sát user mắc kẹt ở bước nào, chỉnh nhãn/default/thông báo hoặc sửa backend rule, rồi đo lại. Một error rate cao có thể do form khó hiểu, nhưng cũng có thể do policy quá hẹp hoặc catalog thiếu capability phù hợp; đừng kết luận chỉ từ con số.

## 21. Ma trận nghiệm thu theo từng giai đoạn

Trước khi đưa một capability vào self-service, thử các ca cả ở giao diện lẫn backend.

| Giai đoạn | Tình huống kiểm thử | Kết quả mong đợi |
| --- | --- | --- |
| Chọn capability | Environment không hỗ trợ | Giải thích ngay tại lựa chọn, gợi ý khả năng phù hợp |
| Chọn service | User không có quyền trên service | Không đi tiếp trái phép; API cũng từ chối |
| Nhập liệu | Sai tên, số âm, field bắt buộc trống | Lỗi gần field, không làm mất dữ liệu khác |
| Nhập liệu động | Đổi environment làm TTL/profile cũ hết hợp lệ | Tính lại, thông báo field phụ thuộc, không gửi dữ liệu ẩn sai |
| Kiểm tra bất đồng bộ | Nhập nhanh hai tên và response trả ngược thứ tự | Không hiển thị lỗi từ giá trị cũ |
| Xem trước | Quota không đủ hoặc policy chặn | Vấn đề có code, lý do, link field hoặc hướng xin quota |
| Gửi yêu cầu | Plan đã hết hạn | Cho làm mới plan, giữ input |
| Gửi yêu cầu | Mạng timeout nhưng backend đã nhận | Có cách tra lại, không tạo trùng resource |
| Approval | Cần review | Hiện `WAITING_APPROVAL` và trạng thái/link review |
| Approval | Reviewer từ chối | Thông báo đúng ngữ cảnh, có lý do được phép xem |
| Provision | Phụ thuộc tạm lỗi | Operation ID, failed step, retryability và hướng khắc phục |
| Provision | Tạo một phần resource | Hiển thị phần đã tạo, cleanup/retry theo policy |
| Verify | Readiness chưa đạt | Không hiển thị READY; link health/log |
| Multi-channel | Cùng lỗi gửi từ CLI, API, portal, Git | Cùng domain code và nguyên nhân, cách hiển thị phù hợp |
| Bảo mật | User không có quyền xem resource | Không lộ thông tin resource/secret qua lỗi |
| Trợ năng | Form có nhiều field lỗi | Di chuyển focus, thông báo có văn bản, thao tác bằng bàn phím |

### Một số tiêu chí Given–When–Then

**Given** developer mới mở form tạo service, **when** nhập ký tự đầu tiên vào trường tên, **then** UI hỗ trợ quy tắc tên mà không liên tục báo đỏ khi chuỗi chưa được hoàn tất.

**Given** user đã chọn production nhưng không có quyền, **when** chọn environment, **then** UI giải thích sớm; **when** gửi request tương đương qua API, **then** backend vẫn từ chối theo cùng policy.

**Given** plan được tạo khi quota còn 20 GiB, **when** quota giảm trước submit, **then** backend từ chối hoặc yêu cầu refresh plan với mã lỗi cụ thể; form giữ lại các giá trị đã nhập.

**Given** API đã trả `202 Accepted`, **when** provisioning tiếp tục chạy, **then** portal và CLI đều hiển thị operation chưa READY thay vì thông báo capability đã sử dụng được.

**Given** database được tạo nhưng binding lỗi, **when** user mở operation, **then** họ thấy bước thất bại, phần tài nguyên đã tạo và hành động retry/cleanup được phép.

**Given** user không có quyền xem resource của team khác, **when** API từ chối, **then** không trả chi tiết nhạy cảm trong message/context và audit vẫn ghi correlation ID có thể truy vết.

## 22. Bài tập tình huống: sửa trải nghiệm "Submit failed"

**Bối cảnh:** một developer tạo preview environment từ portal theo PR của `orders-api`. Form có các trường service, PR, environment, TTL và size profile. Họ chọn PR #184, TTL 72 giờ và profile `large`.

Sau khi bấm Submit, portal hiện một toast "Submit failed" rồi biến mất. Developer bấm lại ba lần. Trong thực tế:

- Platform chỉ cho profile `large` có TTL tối đa 24 giờ.
- Hai request được backend tiếp nhận trước khi kiểm tra cuối.
- Một request đã bắt đầu tạo namespace nhưng bị lỗi ở bước cấp quota.
- Người dùng không biết operation nào đã tồn tại.

### Phân tích lỗi thiết kế

1. Quy tắc **TTL theo profile** đáng lẽ phải được phát hiện khi người dùng chọn cả hai giá trị, hoặc chậm nhất ở preview.
2. Toast ngắn không gắn với trường nên không giúp sửa.
3. Chưa có idempotency/operation feedback rõ khiến user gửi lại và tạo trùng.
4. Lỗi quota trong workflow cần hiện trên operation, không được gọi chung là lỗi submit.
5. Đã có namespace tạo một phần; hệ thống cần quy trình cleanup hoặc retry rõ ràng.

### Thiết kế lại luồng

**Bước nhập liệu:** sau khi chọn `large`, tùy chọn TTL chỉ hiện các giá trị được phép hoặc hiển thị thông điệp ngay tại nhóm TTL:

> Profile "large" chỉ hỗ trợ môi trường preview tối đa 24 giờ. Chọn TTL ngắn hơn hoặc dùng profile standard.

**Bước preview:** backend xác thực thêm quota, quyền trên service/PR, dependency image và chính sách dữ liệu, rồi tóm tắt resource sẽ tạo.

**Bước submit:** tạo hoặc tìm lại operation bằng idempotency key; chuyển ngay tới trang trạng thái với operation ID và thông báo "Đã tiếp nhận".

**Bước provision:** nếu quota thay đổi dẫn đến lỗi, status hiển thị bước thất bại, resource đã tạo, người chịu trách nhiệm và hành động phục hồi. UI không cho user gửi lại mù quáng.

**Bước kết quả:** khi READY, trả URL preview, trạng thái health, TTL và cách xóa trước hạn. Khi không READY, không giả định đã tạo xong chỉ vì namespace tồn tại.

### Câu hỏi tự đánh giá

1. Những lỗi nào có thể phát hiện ngay tại client mà không cần gọi backend?
2. Lỗi nào chỉ phát hiện được khi plan hoặc provision?
3. Bạn sẽ thiết kế error code và field path cho lỗi TTL như thế nào?
4. Nếu quota giảm sau plan, trạng thái và hành động UX nên là gì?
5. Khi user nhấn Submit lần thứ hai sau timeout, làm thế nào tránh tạo hai môi trường?
6. Những dữ liệu nào không nên xuất hiện trong thông báo lỗi vì lý do bảo mật?

## 23. Checklist triển khai phản hồi lỗi trong IDP

- [ ] Có bản đồ **hành trình → điểm kiểm tra → điểm sửa** cho capability.
- [ ] Field validation xuất hiện khi người dùng có thể hành động, không báo đỏ quá sớm.
- [ ] Cross-field rules có thông điệp gắn với cả nhóm quyết định và quản lý field ẩn.
- [ ] Client validation chỉ hỗ trợ UX; backend kiểm tra schema, quyền, policy và quota.
- [ ] Plan/preview hiển thị lỗi nghiệp vụ sớm, có hướng sửa và thời hạn hiệu lực khi cần.
- [ ] Submit có operation/request ID, trạng thái rõ và hỗ trợ retry an toàn/idempotency.
- [ ] Mỗi lỗi có domain code ổn định, nguyên nhân, target, severity và hành động phục hồi.
- [ ] Lỗi mạng/validation tạm không bị trình bày nhầm thành input không hợp lệ.
- [ ] Approval được diễn đạt là bước chờ hoặc quyết định, không phải lỗi biểu mẫu.
- [ ] Provision/rollout failure hiển thị theo operation, bước lỗi và tài nguyên đã tạo.
- [ ] Trạng thái READY chỉ khi hoàn thành tiêu chí thực tế; dữ liệu cũ có timestamp/nguồn.
- [ ] Portal, CLI, API và Git trình bày cùng ngữ nghĩa lỗi theo đúng định dạng của kênh.
- [ ] Thông báo dùng được bằng bàn phím, screen reader và không chỉ dựa vào màu.
- [ ] Không đưa secret, stack trace nhạy cảm hay thông tin không được phép vào lỗi.
- [ ] Có test cho race condition, quota đổi, policy đổi, retry, lỗi một phần và mất kết nối.
- [ ] Có telemetry đo thời gian sửa, tỷ lệ bỏ dở và mức tự phục hồi sau lỗi.

## 24. Kết luận

Một **giao diện tự phục vụ hiệu quả** không thể chỉ phân biệt "hợp lệ" và "không hợp lệ". Nó phải hướng người dùng qua một chuỗi quyết định rõ ràng: chọn đúng capability, nhập đúng nhu cầu, biết hạn chế trước khi gửi, hiểu trạng thái sau khi yêu cầu được tiếp nhận và có đường khôi phục khi provision gặp sự cố.

Trong IDP vận hành như một **sản phẩm nội bộ**, lỗi được thiết kế tốt cũng là một loại hướng dẫn. **Kiểm tra ở lớp có thông tin đủ tin cậy, phản hồi tại bước người dùng có thể hành động, và duy trì cùng ý nghĩa trên portal, CLI, API và Git** sẽ giảm việc thử sai, tạo trùng tài nguyên, ticket hỗ trợ và thời gian chờ để developer đạt kết quả.
