# Shared credential và mất truy vết

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích nguyên tắc **least common mechanism**: giảm những cơ chế và quyền dùng chung giữa nhiều chủ thể khi sự phụ thuộc chung tạo ra đường ảnh hưởng chéo.
2. Phân tích vì sao **shared credential** (thông tin xác thực dùng chung) làm tăng phạm vi xâm phạm, giảm khả năng quy thuộc hành động và khiến việc thu hồi quyền trở nên khó khăn.
3. Phân biệt danh tính của **con người**, **workload**, **service**, **job**, **tenant** và **người dùng cuối được ủy nhiệm**; xác định nơi cần kiểm tra từng loại.
4. Thiết kế luồng xác thực, phân quyền và audit có thể giải thích **ai/điều gì đã làm gì, trên tài nguyên nào, bằng quyền nào, vào lúc nào**.
5. Thay thế hoặc giảm tác động của credential dùng chung bằng danh tính riêng, credential ngắn hạn, grant theo scope, proxy được kiểm soát và nguyên tắc phân tách trách nhiệm.
6. Kiểm thử truy vết, thu hồi, phân quyền và tình huống một component bị chiếm; ghi lại các đánh đổi kiến trúc trước khi triển khai.

## 1. Tình huống: một API key cho mọi người

Một doanh nghiệp vận hành hệ thống quản lý tài liệu. Để thuận tiện, năm kỹ sư dùng chung một API key `ops-production-key` khi thực hiện bảo trì production. Hai worker xử lý tệp và dịch vụ tạo báo cáo cũng dùng cùng một tài khoản database `app_shared`.

Một ngày, một bản ghi nhạy cảm bị xuất ngoài quy trình. Nhật ký chỉ cho biết:

```text
2026-12-03T08:15:10Z  actor=ops-production-key  action=document.export
2026-12-03T08:15:11Z  db_user=app_shared       rows_read=18000
```

Nhóm không biết chính xác kỹ sư hay service nào đã sử dụng key, thay đổi bắt đầu từ đâu, có phải job hợp lệ không, hoặc key đã bị lộ cho bên ngoài hay chưa. Nếu vô hiệu `ops-production-key` ngay, tất cả kỹ sư đều mất đường bảo trì; nếu đổi `app_shared`, nhiều ứng dụng có thể ngừng hoạt động.

Vấn đề có hai mặt:

- **Mất truy vết:** nhật ký chứng minh credential nào được sử dụng, nhưng không nhất thiết chứng minh chủ thể thực tế nào đã thực hiện hành động.
- **Ràng buộc chung quá rộng:** khi nhiều người và hệ thống chia sẻ một credential, sự cố, thay đổi quyền hoặc thu hồi một nơi có thể tác động đến toàn bộ các nơi khác.

> **Nguyên tắc thiết kế:** Những chủ thể có trách nhiệm và mức tin cậy khác nhau không nên phải dùng chung một credential có khả năng hành động rộng. Hãy giảm cơ chế dùng chung không cần thiết và bảo toàn danh tính, phạm vi quyền, bằng chứng truy cập ở mọi ranh giới.

## 2. Least common mechanism: ít cơ chế chung không cần thiết

**Least common mechanism** khuyên giảm lượng cơ chế phụ thuộc chung giữa nhiều người dùng hoặc miền tin cậy, vì phần chung có thể trở thành nơi **tương tác ngoài ý muốn**, **rò rỉ thông tin**, **tranh chấp tài nguyên** hoặc **điểm xâm phạm ảnh hưởng nhiều chủ thể**.

Ví dụ về những thứ dùng chung:

| Cơ chế dùng chung | Rủi ro nổi bật | Cách giảm phụ thuộc |
| --- | --- | --- |
| Một API key cho nhiều người | Không phân biệt người thao tác; khó vô hiệu riêng | Danh tính cá nhân, MFA, quyền theo vai trò, truy cập có hạn |
| Một service account cho nhiều ứng dụng | Chiếm một service có thể dùng quyền của service khác | Danh tính workload theo chức năng/môi trường |
| Một database user đọc mọi tenant | RCE ở một component có thể truy vấn dữ liệu ngoài nhiệm vụ | DB role hẹp, Data API, scope theo tenant/tài nguyên |
| Một signing key cho mọi loại token | Lộ khóa ảnh hưởng nhiều đối tượng và mục đích | Tách khóa/mục đích/issuer hoặc phạm vi theo thiết kế |
| Một message topic phát mọi dữ liệu | Consumer không liên quan nhận dữ liệu nhạy cảm | Topic, ACL và payload theo nhu cầu thực |
| Một CI credential deploy mọi môi trường | Chiếm pipeline test có thể tác động production | Identity theo môi trường, trust policy và release gate riêng |
| Một cache không ràng buộc tenant | Dữ liệu có thể bị phục vụ cho chủ thể khác | Cache key/scope và kiểm tra quyền tại lúc trả |
| Một tài khoản xóa được mọi audit/backup | Kẻ tấn công có thể vừa gây hại vừa xóa bằng chứng | Phân tách quyền, lưu giữ và đường audit độc lập |

**Không phải mọi thứ dùng chung đều xấu.** Thư viện chuẩn, IdP, secret manager hoặc broker được quản lý tốt có thể giảm độ phức tạp và hỗ trợ kiểm soát thống nhất. Điều cần tránh là **chia sẻ credential, trạng thái bảo mật và quyền truy cập quá mức**, đặc biệt khi các chủ thể có mức tin cậy khác nhau.

### 2.1. Least common mechanism khác least privilege như thế nào?

- **Least privilege** hỏi: *Chủ thể A nên được phép làm những gì?*
- **Least common mechanism** hỏi: *Chủ thể A và B đang phụ thuộc hoặc chia sẻ cơ chế nào, và việc chia sẻ có tạo rủi ro chéo không?*

Hai ứng dụng có thể đều có ít quyền nhưng dùng **cùng một secret**. Khi secret bị lộ, không thể thu hồi riêng một ứng dụng; đó là vấn đề chia sẻ cơ chế. Ngược lại, mỗi ứng dụng có một credential riêng nhưng cả hai đều có quyền `admin` cũng vẫn là vi phạm least privilege.

Thiết kế tốt cần **cả hai**: quyền hẹp và ranh giới danh tính/credential không bị gộp một cách không cần thiết.

## 3. Shared credential phá vỡ việc quy thuộc hành động như thế nào?

Credential có thể chứng minh **một bí mật hoặc private key đã được sử dụng**, nhưng không tự chứng minh **ai cầm nó ở thời điểm đó**.

Giả sử kỹ sư A, B và C đều biết một mật khẩu quản trị. Một lần đăng nhập thành công với mật khẩu đó không đủ kết luận A đã đăng nhập. Địa chỉ IP, thời gian hoặc user-agent có thể giúp điều tra, nhưng thường không phải bằng chứng xác định duy nhất người thực hiện.

### 3.1. Các mức độ bằng chứng cần phân biệt

| Bằng chứng | Điều có thể kết luận | Điều chưa chứng minh |
| --- | --- | --- |
| `api_key_id=shared-01` | Yêu cầu dùng một credential được hệ thống chấp nhận | Kỹ sư hay ứng dụng nào thực sự sở hữu/cầm key |
| `db_user=app_shared` | DB đã nhận hành động dưới một database principal | Người dùng cuối/worker/job gây ra query |
| `source_ip=10.0.1.15` | Request xuất phát qua một địa chỉ/đường mạng quan sát được | Cá nhân cụ thể, nhất là sau NAT/proxy |
| `request_id=req-42` | Các log có thể liên kết theo một ID | ID tự nó không phải bằng chứng danh tính hoặc tính toàn vẹn |
| `user_id` trong JSON payload | Bên gửi **khai** một user ID | User ID có được xác thực/ủy nhiệm thật không |
| Access token được verifier xác minh | Issuer/audience/expiry/chữ ký hoặc introspection đáp ứng policy | Chủ thể có quyền trên mọi tài nguyên hoặc token không bị đánh cắp |
| Danh tính workload qua kết nối được xác thực | API xác định workload gọi | Người dùng cuối hoặc job phía sau workload nếu chưa truyền ngữ cảnh đáng tin |
| Audit ở điểm thực thi quyền | Hành động, principal và kết quả được ghi bởi thành phần thực thi | Mọi nguyên nhân ở ngoài tầm quan sát hoặc danh tính không thể bị chiếm |

**Truy vết tốt không đồng nghĩa không thể chối bỏ về mặt pháp lý.** Ngay cả audit có danh tính cá nhân vẫn cần bảo vệ chống giả mạo, chiếm tài khoản, sửa log, sai đồng hồ và thiếu bằng chứng trên các đường bypass.

### 3.2. Danh tính nào cần được truy vết?

Trong hệ thống nhiều tầng, ít nhất cần phân biệt:

1. **Human actor:** người bấm nút, phê duyệt release hoặc yêu cầu bảo trì.
2. **Authenticated user:** danh tính được hệ thống xác thực cho một phiên/request.
3. **Workload principal:** service, pod hoặc tiến trình thực hiện lời gọi.
4. **Delegated actor:** người dùng hoặc hệ thống mà service đang đại diện theo một cơ chế ủy nhiệm được xác minh.
5. **Job/task identity:** nhiệm vụ cụ thể được phê duyệt, có trạng thái và phạm vi.
6. **Tenant/resource:** tổ chức và tài sản chịu tác động.

Một query DB từ `report-service` không có nghĩa nhân viên vận hành đã trực tiếp chạy query. Audit nên phân biệt **người khởi tạo**, **dịch vụ thực thi**, **hành động đã được ủy nhiệm** và **điểm ra quyết định** thay vì gộp tất cả vào một trường `user`.

## 4. Threat model: khi một shared key bị lộ

Giả sử một API key chung được sao chép vào ba dịch vụ, hai môi trường và tài liệu hướng dẫn của nhóm. Kẻ tấn công lấy được bản sao từ CI log.

```mermaid
flowchart TD
    LEAK["Key dùng chung bị lộ<br/>từ CI/log/config"]
    A["Giả mạo nhiều workload"]
    B["Gọi API ngoài nhiệm vụ"]
    C["Khó xác định consumer đã bị chiếm"]
    D["Thu hồi key làm gián đoạn<br/>mọi consumer hợp lệ"]
    E["Mở rộng dữ liệu / quyền bị ảnh hưởng"]
    LEAK --> A
    LEAK --> B
    LEAK --> C
    A --> E
    B --> E
    C --> D
    E --> D
```

**Blast radius** không chỉ phụ thuộc số nơi giữ key. Nó phụ thuộc **hành động key được cấp**, **tài nguyên mà key với tới**, **đường mạng**, **thời gian sống** và **khả năng cấp lại hoặc nâng quyền**.

Một token dùng chung sống năm phút nhưng cho phép đọc mọi tenant vẫn nguy hiểm trong năm phút. Một key riêng cho mỗi service nhưng cho cả quyền sửa IAM và xóa audit cũng không đạt yêu cầu. Cần đánh giá **hiệu lực tổng thể của credential**.

### 4.1. Khi nào “shared identity” có thể được chấp nhận?

Một số bản sao của **cùng workload logic** có thể dùng cùng service identity, ví dụ nhiều replica của Document API được triển khai để tăng khả năng sẵn sàng. Điều này **khác** với việc con người hoặc hai dịch vụ có nhiệm vụ khác nhau chia sẻ một password.

Trong trường hợp nhiều replica dùng cùng workload identity:

- Quyền của identity phải phù hợp với **chức năng chung** của các replica.
- Mỗi instance cần telemetry riêng để phục vụ chẩn đoán, nhưng instance ID không thay thế danh tính workload.
- Credential nên được cấp tự động, có thời hạn, khó trích xuất và không chia sẻ cho ứng dụng ngoài phạm vi.
- Nếu một replica bị chiếm, **toàn bộ quyền của workload identity vẫn có nguy cơ bị lạm dụng**; cần giới hạn dữ liệu, mạng và cơ chế phát hiện.

Không bắt buộc mỗi pod phải có một role vĩnh viễn riêng nếu việc đó tăng phức tạp mà không giảm rủi ro đáng kể. Ranh giới phù hợp phụ thuộc **chức năng, môi trường, mức tin cậy và tác động khi bị chiếm quyền**.

## 5. Ví dụ kiến trúc có và không có ranh giới danh tính

### 5.1. Thiết kế dùng chung quá mức

```mermaid
flowchart LR
    H["Kỹ sư A/B/C"]
    CI["CI/CD"]
    API["Document API"]
    WORK["Preview Worker"]
    KEY["Một shared credential<br/>quyền rộng"]
    DB[("Database<br/>mọi tenant")]
    H --> KEY
    CI --> KEY
    API --> KEY
    WORK --> KEY
    KEY --> DB
```

Ở kiến trúc này, DB thường chỉ ghi cùng một `db_user`. Khi một thay đổi nguy hiểm xảy ra, audit khó phân biệt nguồn gốc; một credential lộ ảnh hưởng cả pipeline, API và worker.

### 5.2. Thiết kế có identity, scope và audit

```mermaid
flowchart LR
    U["Người dùng / nhân viên<br/>identity riêng + MFA khi cần"]
    API["Document API<br/>workload identity"]
    JOB["Job Service<br/>job ID + scope"]
    WORK["Preview Worker<br/>identity riêng"]
    DATA["Data API<br/>policy tại điểm nhận"]
    DB[("DB role hẹp<br/>tenant/resource policy")]
    SEC["IdP / Workload Identity<br/>credential có hạn"]
    AUD[("Audit độc lập<br/>actor + workload + job + action")]

    U -->|"Request được xác thực"| API
    API -->|"Yêu cầu job có quyền"| JOB
    JOB -->|"Job được duyệt"| WORK
    API -->|"Quyền theo người dùng/tài nguyên"| DATA
    WORK -->|"Grant đúng job"| DATA
    DATA --> DB
    API -. "Xác thực" .-> SEC
    WORK -. "Xác thực" .-> SEC
    DATA -. "Quyết định và kết quả" .-> AUD
    JOB -. "Khởi tạo / trạng thái job" .-> AUD
```

Ở mô hình này, **identity của workload** giúp biết dịch vụ nào gọi; **ngữ cảnh user/job** đã được xác minh giúp biết yêu cầu bắt nguồn từ ai, được phép vì lý do gì; **Data API/DB** ngăn truy cập ngoài scope. Các lớp phải được thực thi bằng kiểm soát quyền thật, không chỉ bằng nhãn tên trong log.

## 6. Tách danh tính con người khỏi credential của dịch vụ

### 6.1. Human access

Với thao tác quản trị production, nên ưu tiên:

- Danh tính cá nhân hoặc danh tính quản trị định danh được, không dùng mật khẩu chung.
- Xác thực mạnh theo mức rủi ro, ví dụ MFA, và bảo vệ phiên truy cập.
- RBAC/ABAC hoặc policy phù hợp cho phạm vi hành động/tài nguyên.
- Quyền cao có thời hạn (*just-in-time*), yêu cầu phê duyệt độc lập khi cần.
- Audit ở chính hệ thống đích, ghi actor đã xác minh, hành động và tài nguyên.
- Quy trình offboarding: mất tư cách hoặc nghỉ việc phải thu hồi **riêng người đó** mà không cần đổi password của cả nhóm.

Đổi mật khẩu chung sau khi nhân viên rời đội là giải pháp dễ quên, không biết ai giữ các bản sao, và tạo gián đoạn cho tất cả những người còn lại.

### 6.2. Workload access

Một backend cần gọi database, secret manager hoặc cloud API nên ưu tiên **workload identity** do nền tảng xác minh, thay vì một mật khẩu tĩnh được copy vào image, repository hoặc file cấu hình chung.

Lựa chọn kỹ thuật có thể gồm identity của runtime, cơ chế federated identity, mTLS hoặc token ngắn hạn qua IdP/KMS/secret manager, tùy nền tảng. Mỗi lựa chọn đều phải kiểm tra:

1. Nguồn cấp phát thực sự xác thực workload nào?
2. Token/credential có **audience, quyền, môi trường và thời hạn** phù hợp không?
3. Workload có thể lấy credential dành cho workload khác không?
4. Service đích có tự xác minh identity và scope không?
5. Khi instance bị chiếm, có thể thu hồi quyền và ngăn phát hành lại credential không?
6. Thay cấu hình deploy có cho phép workload tự chuyển sang identity cao hơn không?

Một token có thời hạn ngắn không tạo an toàn nếu workload có thể tự xin token mới với quyền admin hoặc tự sửa trust policy để nâng quyền.

## 7. Truy vết user qua nhiều service mà không tạo cơ chế giả mạo

Một request của user đi qua Gateway → Report Service → Data Service. Ở Data Service cần biết:

- **Workload nào** gọi (`report-service`)?
- **User nào** là người khởi tạo (`user-42`)?
- **Hành động nào** được ủy quyền (`report:export`)?
- **Tài nguyên/tenant nào** (`tenant-A`, `report-17`)?
- **Bằng chứng nào** cho phép kết luận các thuộc tính trên là đáng tin?

### 7.1. Không tin user ID do caller tự khai

Ví dụ không an toàn:

```http
POST /internal/reports/export HTTP/1.1
X-User-Id: admin
X-Tenant-Id: tenant-B
X-Role: owner
```

Nếu Data Service tin các header này mà không có ranh giới xác thực và ủy nhiệm, caller có thể giả danh người khác.

Gateway có thể loại bỏ header do client gửi rồi tạo header đáng tin **chỉ khi** backend chỉ nhận traffic từ gateway đã được xác thực và không có đường bypass. Với kiến trúc service-to-service, nên dùng bằng chứng ủy nhiệm hoặc token đã được issuer đáng tin phát hành và resource server xác minh đúng audience, phạm vi, thời hạn.

### 7.2. Phân biệt delegation và impersonation

**Delegation** là một chủ thể được trao quyền thực hiện một tập hành động có điều kiện thay người dùng hoặc hệ thống khác. **Impersonation** là hành động thực thi như một danh tính khác, thường có rủi ro lớn hơn và cần kiểm soát/ghi nhận đặc biệt.

Không nên đơn giản truyền một token quyền rộng qua mọi dịch vụ hoặc cho một backend tự đặt `sub` tùy ý. Nếu cần ủy nhiệm, hãy giới hạn audience, scope, resource, thời hạn và đường phát hành, đồng thời lưu rõ **actor thực thi** và **user được đại diện**.

Các giao thức hoặc cơ chế như OAuth token exchange có thể phù hợp trong một số hệ thống, nhưng chỉ dùng qua thư viện/nền tảng được hỗ trợ và cấu hình đúng; không tự phát minh cách ký payload chỉ chứa user ID rồi coi là token an toàn.

### 7.3. Trace ID không phải bằng chứng danh tính

`trace_id`, `request_id` hoặc `correlation_id` giúp ghép chuỗi xử lý giữa nhiều service. Chúng không chứng minh user là ai và cũng không tự bảo đảm log không bị sửa.

Một trace ID do client cung cấp có thể bị trùng hoặc được cố ý đặt; cần kiểm soát định dạng, tránh dùng làm quyền truy cập, ngăn ghi dữ liệu nhạy cảm và bảo vệ hệ thống lưu trữ telemetry.

## 8. Mẫu audit: ghi cả actor, executor và quyết định

Một sự kiện audit hữu ích nên mô tả **nguồn gốc đã được xác minh, việc đã xảy ra và kết quả**:

```json
{
  "eventId": "evt-811",
  "occurredAt": "2026-12-03T08:15:10Z",
  "actor": {
    "type": "user",
    "subjectId": "user-42",
    "issuer": "trusted-idp"
  },
  "executor": {
    "type": "workload",
    "subjectId": "report-service-prod"
  },
  "delegation": {
    "jobId": "job-708",
    "authorizationId": "grant-120"
  },
  "action": "report.export",
  "resource": {
    "tenantId": "tenant-A",
    "reportId": "report-17"
  },
  "decision": "ALLOW",
  "outcome": "SUCCEEDED",
  "requestId": "req-912",
  "policyVersion": "report-policy-5"
}
```

Đây là **mẫu schema**, không phải sự kiện xác thực thực tế. Giá trị `actor.subjectId`, `executor.subjectId` và `authorizationId` phải xuất phát từ các nguồn **được xác minh**. Nếu service tự ghi actor tùy ý, nhật ký vẫn có thể chứa sự kiện giả.

### 8.1. Log ở đâu mới đáng tin?

| Vị trí | Có ích cho | Hạn chế |
| --- | --- | --- |
| Gateway | Bằng chứng xác thực request vào và route | Không biết chắc DB đã làm gì nếu có đường bypass |
| Service | Ý định nghiệp vụ, user/job context và hành động gọi | Nếu service bị chiếm có thể bỏ ghi, ghi sai hoặc xóa log cục bộ |
| Data API / DB audit | Hành động dữ liệu đã xử lý tại điểm thực thi | Cần ngữ cảnh actor đáng tin nếu chỉ thấy service DB user |
| IdP/KMS/Secret Manager | Phát hành/sử dụng credential và thao tác khóa | Không luôn biết tài nguyên nghiệp vụ cuối cùng |
| CI/CD và control plane | Ai đổi image, cấu hình, role hoặc policy | Không thay thế audit dữ liệu runtime |
| Audit store độc lập | Tổng hợp có kiểm soát, bảo vệ lưu giữ và điều tra | Vẫn cần đồng bộ thời gian, kiểm soát ingest và chất lượng nguồn |

Ghi log **tại điểm thực thi quyền** đặc biệt quan trọng: chỉ ghi “service đã kiểm tra quyền” rồi để DB credential có thể đọc tất cả bảng không tạo bằng chứng đầy đủ về truy cập thực tế.

### 8.2. Một audit event không nên chứa gì?

Không ghi raw access token, refresh token, password, private key, session cookie, toàn bộ nội dung tài liệu hoặc chuỗi kết nối DB. Với sự kiện từ chối, ghi loại vi phạm, chủ thể và tài nguyên ở mức cho phép; tránh log dữ liệu nhạy cảm từ request trái phép.

Đặt quyền lưu giữ/xóa audit tách khỏi tài khoản ứng dụng cần được giám sát. Nếu cùng một credential có quyền xuất dữ liệu và xóa toàn bộ log xuất dữ liệu, khả năng truy vết trở nên yếu khi credential đó bị chiếm.

## 9. Ví dụ TypeScript: xác minh ngữ cảnh và ghi audit sau quyết định

Mã sau là **pseudocode minh họa ranh giới**, không phải thư viện identity hoặc audit hoàn chỉnh. Giả định middleware đã xác minh token/workload và tạo `VerifiedRequestContext` từ nguồn đáng tin.

```ts
type VerifiedRequestContext = {
  actorId: string;
  actorIssuer: string;
  executorWorkloadId: string;
  tenantId: string;
  requestId: string;
  jobId?: string;
};

type ExportDecision = {
  allowed: boolean;
  policyVersion: string;
  authorizationId?: string;
};

async function exportReport(
  context: VerifiedRequestContext,
  reportId: string
): Promise<ExportedReport> {
  if (!context.actorId || !context.executorWorkloadId ||
      !context.tenantId) {
    throw new UnauthorizedError();
  }

  // Scope tenant lấy từ identity/ủy nhiệm đã được xác minh.
  const report = await reportRepository.findInTenant(
    context.tenantId,
    reportId
  );
  if (!report) {
    throw new NotFoundError();
  }

  const decision: ExportDecision = await reportPolicy.evaluate({
    actorId: context.actorId,
    executorId: context.executorWorkloadId,
    tenantId: context.tenantId,
    jobId: context.jobId,
    action: "report:export",
    report
  });

  // Log quyết định tại thành phần có trách nhiệm, không chứa secret.
  await securityAudit.recordDecision({
    actorId: context.actorId,
    actorIssuer: context.actorIssuer,
    executorId: context.executorWorkloadId,
    tenantId: context.tenantId,
    reportId,
    action: "report:export",
    allowed: decision.allowed,
    requestId: context.requestId,
    jobId: context.jobId,
    authorizationId: decision.authorizationId,
    policyVersion: decision.policyVersion
  });

  if (!decision.allowed) {
    throw new ForbiddenError();
  }

  // Export storage/DB vẫn cần enforcement tại nơi đọc và ghi.
  return reportExporter.exportAuthorized({
    tenantId: context.tenantId,
    reportId: report.id,
    authorizationId: decision.authorizationId
  });
}
```

### 9.1. Những điều đoạn mã chưa bảo đảm

1. **Tính xác thực ngữ cảnh:** một TypeScript type không ngăn code khác tự tạo object. AuthN và chứng minh delegation phải diễn ra tại ranh giới có thẩm quyền.
2. **TOCTOU:** quyết định quyền có thể cũ trước khi export thực sự đọc dữ liệu. Với job dài, cần grant có hạn và kiểm tra trạng thái/tài nguyên ở lúc sử dụng.
3. **Audit availability:** nếu audit bắt buộc không thể ghi bền vững, hệ thống phải có hành vi được định nghĩa rõ (ví dụ từ chối thao tác đặc biệt nhạy cảm hoặc dùng hàng đợi audit bền vững đáng tin). Không được âm thầm coi ghi log thất bại là đã có bằng chứng.
4. **Dữ liệu đã xuất:** repository hoặc storage vẫn phải giới hạn tenant/resource. Chỉ gọi `reportPolicy.evaluate` không chặn một repository có đường truy vấn toàn cục.
5. **Quyền của audit writer:** workload không được tự sửa/xóa event sau khi ghi. Một ID tự khai trong log không thay thế xác minh tại Data API.
6. **Kết quả cuối:** `recordDecision` ghi quyết định, nhưng để biết export thành công hay thất bại cần thêm sự kiện kết quả có quan hệ rõ với quyết định và job, tránh gộp `ALLOW` thành “đã xuất dữ liệu”.

Các hệ thống có yêu cầu audit nghiêm ngặt nên thiết kế nguồn phát sự kiện, cơ chế lưu bền vững, ordering, đối chiếu kết quả và chính sách lỗi riêng, thay vì chỉ gọi một logger thông thường.

## 10. Database shared account: một nơi dễ mất truy vết

Một account DB `app_shared` được sử dụng bởi API, worker, analytics và migration thường tạo ba vấn đề:

1. **Quyền dư:** nếu account có quyền rộng, mỗi component hưởng toàn bộ tập quyền.
2. **Audit mơ hồ:** DB chỉ thấy `app_shared` dù hành động xuất phát từ nhiều hệ thống.
3. **Thu hồi khó:** đổi password hoặc hủy session có thể phá mọi consumer cùng lúc.

### 10.1. Phương án giảm chia sẻ

| Mô hình | Khả năng truy vết | Phạm vi tác động | Đánh đổi |
| --- | --- | --- | --- |
| Một DB user cho mọi service | Chủ yếu biết shared principal | Thường rộng nếu grant dùng chung | Ít cấu hình, rủi ro xâm phạm lớn |
| DB role riêng theo service | DB biết nguồn service ở cấp role | Giới hạn theo bảng/schema/hành động | Quản lý grants, migrations và pool |
| Data API sở hữu dữ liệu | Có thể xác minh actor/workload/job trước data access | Policy dữ liệu tập trung và scope rõ | Latency, availability, vận hành API |
| DB role/tenant isolation, RLS khi phù hợp | Tăng kiểm soát ở nơi lưu trữ nếu cấu hình đúng | Có thể giảm truy cập chéo tenant | Phức tạp về role, transaction, context và policy |
| Credential ngắn hạn theo service | Dễ thu hồi riêng và giảm tuổi credential | Tùy quyền grant của credential | Cấp phát, xoay vòng, pool và quan sát |

### 10.2. Ví dụ nguyên tắc quyền DB

```sql
-- Ví dụ minh họa vai trò tách theo chức năng;
-- chạy qua hệ thống quản lý DB được ủy quyền, không phải tài khoản app.
GRANT USAGE ON SCHEMA reports TO report_service;
GRANT SELECT ON reports.authorized_views TO report_service;

GRANT USAGE ON SCHEMA notifications TO notification_service;
GRANT SELECT, INSERT, UPDATE
ON notifications.delivery_state TO notification_service;

-- Không cấp role notification quyền đọc bảng báo cáo đầy đủ,
-- danh tính người dùng, secret hoặc dữ liệu của mọi tenant.
```

Đây là mẫu ý tưởng chứ không phải script khởi tạo DB hoàn chỉnh. Cần kiểm tra quyền mặc định, kế thừa role, public grants, view/function owner, tài khoản migration và khả năng bypass policy theo database engine. **Một role riêng nhưng có toàn quyền `SELECT` mọi bảng chưa đạt least privilege.**

### 10.3. Khi phải dùng một account DB chung

Một số nền tảng áp dụng một database principal cho nhiều kết nối nhưng thực thi quyền user ở Data Service/repository, hoặc có ràng buộc kiến trúc chưa thể thay đổi ngay. Khi đó:

- Không coi giá trị `db_user` là danh tính người dùng cuối.
- Ghi audit nghiệp vụ với principal đã xác minh và correlation ID; ở điểm dữ liệu phải ghi nhận các thao tác thực sự được thực thi.
- Giới hạn quyền DB ở mức thấp nhất có thể; tách account bảo trì/migration.
- Dùng truy vấn bắt buộc tenant/resource và DB policy phù hợp; kiểm thử đường bypass.
- Nếu dùng session variable để truyền tenant context, phải set ở phạm vi transaction đáng tin và làm sạch khi trả kết nối vào pool.
- Xác định rõ **giới hạn còn lại**: tiến trình đã bị chiếm và có DB credential có thể bỏ qua code phân quyền nếu DB không cưỡng chế quyền độc lập.

Lưu ngữ cảnh end-user trong một database session variable **không tự chứng minh end-user đó đã được xác thực**. Nếu app bị chiếm và tự đặt giá trị biến, cần ranh giới dữ liệu mạnh hơn theo threat model.

## 11. Shared credential trong Kubernetes, cloud và CI/CD

### 11.1. Kubernetes ServiceAccount

Kubernetes `ServiceAccount` là danh tính dành cho workload trong cluster. Nhiều pod thuộc **một ứng dụng logic** có thể chia sẻ một ServiceAccount, nhưng không nên dùng một service account có quyền cao cho mọi namespace, job và service không liên quan.

Rủi ro thường gặp:

- Một ServiceAccount được gắn RoleBinding rộng, nhiều service có thể dùng.
- Pod có thể tự đổi sang ServiceAccount đặc quyền qua quyền deploy/admission thiếu kiểm soát.
- Token Kubernetes API được mount ngay cả khi workload không sử dụng API.
- Danh tính CI/CD có quyền sửa `RoleBinding`, `serviceAccountName` hoặc policy kiểm soát chính mình.

Ví dụ worker không cần truy cập Kubernetes API:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: preview-worker-example
  namespace: documents
spec:
  serviceAccountName: preview-worker
  automountServiceAccountToken: false
  containers:
    - name: worker
      image: example.invalid/preview-worker:reviewed
      securityContext:
        runAsNonRoot: true
        allowPrivilegeEscalation: false
```

Manifest mang tính minh họa, không đủ cho production. Không mount token API mặc định giúp giảm một đường truy cập, nhưng **không tự thu hồi quyền IAM cloud** có thể được gắn qua workload identity khác hoặc bảo vệ dữ liệu mà worker đang nắm. Cần kiểm chứng RBAC, admission, pod identity và quyền dữ liệu thực tế.

### 11.2. Cloud identity và API credentials

Với service cloud, nên dùng danh tính workload/federation do nhà cung cấp hỗ trợ khi phù hợp, cùng trust policy ràng buộc **đúng nguồn, môi trường, resource và audience**. Tránh sao chép một access key dài hạn vào image hoặc bí mật dùng chung ở nhiều môi trường.

Nếu mỗi môi trường production/staging dùng cùng key, một lần lộ ở staging có thể trở thành quyền production. Tách danh tính và chính sách theo môi trường giúp giảm đường lan truyền.

### 11.3. CI/CD

Một CI token dùng chung để build, ký artifact, deploy production, sửa IAM và xóa audit là điểm xâm phạm tập trung. Hãy phân biệt:

- Danh tính **build** được phép đọc mã và tạo artifact.
- Danh tính **release/deploy** chỉ deploy artifact đã được duyệt trong phạm vi môi trường.
- Danh tính **IAM/policy** thay quyền theo quy trình riêng.
- Danh tính **audit** có quyền lưu giữ/truy vấn riêng.

Không vì CI có sẵn secret mà mọi workflow đều phải dùng nó. Nên sử dụng credential có hạn, danh tính theo môi trường và ràng buộc điều kiện phát hành. Kiểm tra cả workflow, runner, nhánh và người có quyền sửa đường phê duyệt.

## 12. Shared key với nhà cung cấp thứ ba: khi không thể tránh ngay

Một API provider có thể chỉ cấp **một key cho tài khoản tổ chức**, không hỗ trợ identity riêng cho mỗi ứng dụng hoặc người dùng. Không nên giải quyết bằng cách chia sẻ raw key tới tất cả frontend, worker và nhân viên.

Một kiến trúc giảm tác động:

```mermaid
flowchart LR
    U["User / Component A/B<br/>identity riêng"]
    P["Integration Gateway<br/>AuthN + AuthZ + quota"]
    VAULT["Secret Manager<br/>provider key"]
    EXT["Third-party API<br/>chỉ thấy provider key"]
    AUD[("Audit nội bộ<br/>actor/workload + action")]
    U -->|"Request theo quyền riêng"| P
    P -->|"Lấy secret trong runtime"| VAULT
    P -->|"Provider call có giới hạn"| EXT
    P -. "Sự kiện tương quan" .-> AUD
```

**Integration Gateway** nắm credential của provider và chỉ chấp nhận các thao tác đã được phép từ những principal được xác minh. Có thể áp dụng quota, rate limit, kiểm tra tenant, hành động, payload và audit tại đây.

### 12.1. Điều có thể và không thể chứng minh

Nếu provider chỉ thấy key chung, **log của provider không tự phân biệt** user hoặc component nội bộ đã khởi tạo lời gọi. Audit nội bộ của Integration Gateway có thể cung cấp bằng chứng bổ sung, nhưng chất lượng phụ thuộc:

- Mọi đường gọi provider có thực sự bắt buộc đi qua gateway hay không.
- Raw provider key có bị lộ để một bên gọi trực tiếp, vượt qua gateway hay không.
- Gateway có xác minh caller và scope, chống giả mạo ngữ cảnh và ghi audit đúng không.
- Có thể đối chiếu response/request ID của provider với giao dịch nội bộ hay không.

Vì thế đây là **biện pháp bù trừ**, không tương đương nhà cung cấp hỗ trợ định danh riêng cho từng actor. Nên ghi rủi ro này trong ADR, hạn chế key ở provider theo tính năng và phạm vi nếu nhà cung cấp hỗ trợ, và cân nhắc đổi hợp đồng/nền tảng khi mức rủi ro vượt khả năng kiểm soát.

### 12.2. Tránh biến gateway thành “siêu quyền mới”

Central gateway giảm số bản sao key nhưng có thể trở thành **single point of compromise** nếu nó:

- Nhận mọi request mà không AuthZ theo user/workload.
- Cho phép caller tự chọn URL, HTTP method hoặc quyền provider tùy ý.
- Ghi key hoặc raw payload nhạy cảm vào log.
- Có quyền quản trị các hệ thống không liên quan.
- Không có giới hạn tải, timeout, phân vùng tenant hoặc giám sát.

Giảm cơ chế dùng chung cần cân bằng với **khả năng tập trung rủi ro mới**. Cơ chế chia sẻ cần được thiết kế đủ nhỏ, quyền hẹp, quan sát và kiểm thử được.

## 13. Quản lý vòng đời: rotation không thay thế revocation

| Hành động | Mục tiêu | Với credential dùng chung |
| --- | --- | --- |
| **Cấp phát** | Có credential hợp lệ cho đúng actor/workload | Mỗi nơi sao chép một lần làm tăng điểm lộ |
| **Rotation** | Chuyển sang credential/khóa mới | Cần phối hợp nhiều consumer và phiên bản |
| **Revocation** | Làm credential cũ không còn hiệu lực ở điểm sử dụng | Có thể cắt tất cả consumer cùng một lúc |
| **Thu hồi actor** | Không cho một người/service tiếp tục hành động | Khó tách riêng nếu mọi người dùng cùng secret |
| **Audit/điều tra** | Xác định phạm vi sử dụng sai | Log có thể chỉ hiện cùng một tên credential |
| **Xóa bản sao** | Giảm nơi còn secret trong repo/log/image | Không tự vô hiệu key ở provider/IdP |

**Điểm quan trọng:** xóa `SHARED_API_KEY` khỏi secret manager hoặc Git không làm một bản sao bị đánh cắp mất hiệu lực. Phải kiểm tra và thu hồi credential ở hệ thống **thực sự chấp nhận credential**.

### 13.1. Playbook khi shared key bị lộ

1. Xác định mọi nơi sử dụng credential, scope quyền, môi trường và đường kết nối liên quan.
2. Đánh giá mức độ khẩn cấp: key có quyền đọc dữ liệu, thay cấu hình, ký token hay xóa log không?
3. Giảm phơi lộ ngay: vô hiệu/thu hồi ở hệ thống đích khi khả thi; giới hạn nguồn và hoạt động có thể thực hiện.
4. Chuyển những consumer hợp lệ sang danh tính/credential mới theo từng nhóm, có kế hoạch liên tục dịch vụ.
5. Xác minh key cũ bị từ chối; đừng chỉ tin thông báo rằng đã cập nhật vault.
6. Điều tra audit từ gateway, service đích, IdP, DB, KMS, CI và lưu trữ có liên quan; không tự suy ra cá nhân chỉ từ tên shared key.
7. Thu hẹp quyền, loại bản sao trong image/log/repo và khắc phục đường rò.
8. Lập phương án dài hạn để không cần dùng cùng credential cho nhiều chủ thể độc lập.

Không phải nhà cung cấp nào cũng hỗ trợ nhiều key đồng thời. Khi đó cần cân đối cửa sổ thay đổi với yêu cầu bảo mật, kiểm thử kế hoạch chuyển đổi và phương án rollback **không tái sử dụng credential đã bị lộ**.

## 14. Audit phải tồn tại qua các tình huống lỗi

Một hệ thống có danh tính riêng nhưng chỉ lưu log cục bộ của chính service vẫn dễ mất truy vết khi service bị chiếm hoặc node bị xóa. Audit cần được thiết kế như **tài sản bảo mật**.

### 14.1. Thuộc tính tối thiểu

- **Provenance:** xác minh nguồn sự kiện; phân biệt dữ liệu actor do client khai và danh tính đã chứng minh.
- **Completeness:** có điểm ghi cho các thao tác nhạy cảm và đường bypass quan trọng, không chỉ endpoint chính.
- **Integrity:** bảo vệ chống sửa/xóa trái phép; cần retention và kiểm soát quyền riêng.
- **Correlation:** liên kết request, job, token grant, DB operation và thao tác provider theo identifier đáng tin.
- **Freshness:** đồng hồ, ordering, retry và sự kiện trùng lặp được quản lý.
- **Confidentiality:** audit không trở thành kho chứa password, token, tài liệu thô hoặc thông tin cá nhân không cần thiết.
- **Availability:** hành vi khi audit sink lỗi được quyết định trước, đặc biệt với thay quyền, xuất dữ liệu nhạy cảm.

### 14.2. Fail securely và audit outage

Không nên mặc định mọi lỗi log đều phải làm sập toàn bộ hệ thống; nhưng cũng không nên âm thầm cho phép một hành động cực kỳ nhạy cảm khi cơ chế audit bắt buộc không hoạt động.

Có thể phân loại hành động:

| Hành động | Audit outage | Cách xử lý có thể áp dụng |
| --- | --- | --- |
| Đọc nội dung công khai | Ít nhạy cảm | Tiếp tục theo chính sách và thống kê lỗi giám sát |
| Xuất dữ liệu khách hàng | Nhạy cảm | Yêu cầu ghi audit bền vững hoặc từ chối nếu không đáp ứng |
| Thay quyền IAM/RBAC | Rất nhạy cảm | Không thực hiện thay đổi thiếu bằng chứng/kiểm toán bắt buộc |
| Xử lý job đã được phê duyệt | Tùy dữ liệu và hợp đồng | Có thể dùng outbox/queue audit bền vững theo thiết kế |
| Break-glass | Đặc quyền cao | Phát cảnh báo và ghi bằng chứng bằng kênh độc lập được dự phòng |

Một transactional outbox giúp phối hợp thay đổi dữ liệu với việc ghi sự kiện trong một số kiến trúc, nhưng **không tự bảo đảm tất cả log là chính xác hoặc không thể bị sửa**. Cần kiểm tra quyền xóa outbox, hành vi retry, độ trễ và bằng chứng ở những hệ thống đích.

## 15. Kiểm thử phân quyền và truy vết qua các đường khác nhau

| Kịch bản | Đường kiểm thử | Kết quả mong đợi |
| --- | --- | --- |
| Kỹ sư A và B cùng thao tác | Truy cập admin bằng danh tính riêng | Audit phân biệt từng actor đã xác minh |
| Kỹ sư A mất quyền | Thu hồi role của A; B vẫn hợp lệ | A bị từ chối, B không bị mất quyền ngoài ý muốn |
| Worker A bị chiếm | Dùng identity A thử truy cập tài nguyên B | Bị từ chối tại service/DB/IAM |
| Token dành cho service A | Gửi tới service B với audience khác | Verifier B từ chối |
| User tenant A yêu cầu export tenant B | Qua Report Service/Data API | Bị từ chối; không trả nội dung trái quyền |
| Caller giả mạo header user | Gửi `X-User-Id: admin` trực tiếp | Không được tin nếu thiếu xác thực/ủy nhiệm |
| Job bị hủy | Worker dùng job grant đã bị thu hồi | Không truy cập mới ngoài phạm vi theo chính sách |
| Shared provider key lộ | Gọi trực tiếp provider trong môi trường kiểm thử có kiểm soát | Phân tích được giới hạn của audit nội bộ và phản ứng thu hồi |
| Khóa signing bị lộ | Đánh giá đường phát hành token giả và rotation | Thu hồi theo chiến lược, xác minh token cũ/không hợp lệ bị chặn |
| API dùng shared DB role | Kiểm tra quyền thực tế qua query chéo tenant | Không thấy dữ liệu ngoài scope; ghi rõ rủi ro RCE còn lại |
| Service audit bị lỗi | Giả lập audit sink unavailable | Thao tác nhạy cảm theo chính sách lỗi đã duyệt |
| CI token bị lộ | Thử sửa IAM, audit và deploy ngoài phạm vi | Bị từ chối bởi hệ thống đích |
| Log chứa dữ liệu nhạy cảm | Gây lỗi xác thực/DB/CI và xem log | Không ghi raw credential/token/secret |
| Offboarding | Thu hồi user và credential riêng | Không cần đổi key chung cho người còn lại |

### 15.1. Kiểm thử âm tính ở điểm thực thi

Một unit test kiểm tra `canAccess()` trả false là cần thiết, nhưng chưa đủ. Phải thử với **credential thực của worker/service** ở Data API, KMS, database, broker hoặc cloud API. Nếu một service vẫn có thể gọi trực tiếp DB bằng shared admin password, kiểm thử ở controller không chứng minh complete mediation.

**Truy vết cũng phải được kiểm thử:** tạo hai request được phép từ hai principal khác nhau tới cùng API, sau đó đối chiếu audit ở nguồn và điểm thực thi. Nếu cả hai chỉ hiện `app_shared` mà không có bằng chứng ngữ cảnh tin cậy, yêu cầu truy vết chưa đạt.

### 15.2. Kiểm thử thao tác đồng thời và tính nhất quán

Hệ thống có thể ghi audit “ALLOW” rồi request thất bại trước khi xuất file. Phải phân biệt **quyết định**, **thao tác bắt đầu** và **kết quả hoàn thành**, với correlation ID và cơ chế chống mất sự kiện phù hợp.

Với job chạy lâu, quyền có thể đổi sau khi enqueue. Quyết định cần xác định thời điểm đánh giá lại, grant theo job có TTL, điều kiện khi revoke và độ trễ thu hồi chấp nhận được. Không cho việc lưu user ID trong queue thay thế kiểm tra quyền.

## 16. Drift: khi thiết kế danh tính riêng dần trở thành dùng chung

Trong vận hành, những ngoại lệ tạm rất dễ tồn tại vĩnh viễn:

- Tạo `shared-prod-admin` để hỗ trợ sự cố rồi mọi kỹ sư giữ mật khẩu.
- Hai service dùng chung một Kubernetes ServiceAccount vì copy manifest.
- CI bắt đầu sử dụng token production cho staging để giảm cấu hình.
- Một service được cấp `secrets:readAll` hoặc DB admin vì migration gặp lỗi.
- Một team tạo API key cho provider rồi gửi qua chat để nhiều service dùng.
- Log bị cấu hình chỉ ghi tên account chung mà không giữ actor/job context.
- Admin có thể sửa chính policy và xóa lịch sử hành động của mình.

### 16.1. Kiểm kê theo tài sản và chủ sở hữu

Đối với mỗi credential hoặc shared mechanism nhạy cảm, lưu:

| Thuộc tính | Câu hỏi |
| --- | --- |
| **Owner** | Ai chịu trách nhiệm cấp, đổi, thu hồi và xử lý sự cố? |
| **Consumers** | Những người, service, instance, môi trường nào đang dùng? |
| **Purpose** | Tại sao chúng dùng chung, còn có cách tách không? |
| **Permissions** | Hành động, tài nguyên và thời gian hiệu lực? |
| **Storage/distribution** | Credential ở vault, image, CI, local machine hoặc log? |
| **Audit** | Log có quy thuộc actor, workload và job độc lập không? |
| **Rotation** | Có thể đổi riêng một consumer hay sẽ làm gián đoạn nhiều nơi? |
| **Revocation** | Điểm thực thi quyền nằm đâu, độ trễ thu hồi là bao nhiêu? |
| **Failure impact** | Nếu bị lộ/không khả dụng, ảnh hưởng tới những khoang nào? |

Giám sát **desired state** (policy đã duyệt) so với **actual state** (IAM/RBAC, secret consumers, CI bindings, pod identity, DB grants, credential đang sống). Một sơ đồ ranh giới đúng trên giấy không chứng minh cấu hình production còn đúng sau nhiều lần sửa lỗi.

## 17. Thực hành: thiết kế lại hệ thống shared key

### 17.1. Bối cảnh

Một dịch vụ báo cáo nhiều tenant có hiện trạng:

```text
Human access:
  6 kỹ sư dùng chung mật khẩu prod-admin.
  Audit chỉ ghi actor=prod-admin.

Runtime:
  report-api, export-worker, notification-worker
  đều dùng DB_USER=app_shared với quyền SELECT/UPDATE mọi bảng.
  Tất cả pod dùng Kubernetes ServiceAccount=default.

Integration:
  Một API key của provider nằm trong frontend build và CI variables.
  Mọi consumer biết raw key, gọi provider trực tiếp.

Jobs:
  Queue chứa { userId, tenantId, reportIds }.
  Worker tin payload, không kiểm tra lại quyền khi chạy.

CI/CD:
  Một token có thể deploy, sửa IAM/RBAC và xóa audit logs.
```

### 17.2. Yêu cầu

1. Xác định ít nhất **bảy đường** dùng chung credential hoặc cơ chế gây mất truy vết/tăng blast radius.
2. Lập ma trận identity cho **con người, report API, export worker, notification worker, CI build, CI deploy, IAM admin và audit**.
3. Vẽ đường request/export từ user tới DB/provider có thể lưu rõ **actor, executor, job, action, tenant và quyết định quyền**.
4. Đề xuất phương án thay thế `app_shared` hoặc biện pháp bù trừ, kèm giới hạn còn lại nếu chưa thể tách DB role.
5. Thiết kế proxy cho provider key dùng chung: chỉ gateway giữ raw key, consumer phải có identity và scope riêng.
6. Viết ít nhất **sáu kiểm thử âm tính** và hai kiểm thử dương tính, trong đó có thu hồi kỹ sư A nhưng kỹ sư B vẫn thao tác được.
7. Viết kế hoạch migration/rotation từng giai đoạn, xử lý khi nghi credential cũ bị lộ và nêu cách đối chiếu audit.
8. Đưa ra hai tình huống **common-mode failure** còn lại, ví dụ IdP, KMS hoặc Integration Gateway bị chiếm/lỗi.

### 17.3. Hướng giải tham khảo

**Các điểm yếu:** mật khẩu admin chung; audit không xác định cá nhân; DB account chung và toàn quyền; Kubernetes ServiceAccount mặc định dùng cho nhiều workload; provider key phát tán tới frontend; CI có quyền thay ranh giới bảo mật; queue tin user/tenant do sender khai; không có quyền theo job; thay một credential có thể làm gián đoạn nhiều nơi.

**Thiết kế đề xuất:** kỹ sư dùng danh tính riêng và quyền có hạn; workload có identity theo chức năng/môi trường; Data API hoặc DB role giới hạn theo service, tenant và job; integration gateway giữ key provider nhưng kiểm tra caller/scope và ghi audit; pipeline build/deploy/IAM/audit tách đặc quyền.

**Kiểm thử:** worker notification không thể đọc báo cáo nhạy cảm; export worker không thể đọc tenant B bằng grant tenant A; giả mạo `X-User-Id` bị từ chối; user A bị offboard không đăng nhập lại; user B không bị ảnh hưởng; CI deploy không sửa IAM; key provider không nằm trong client bundle; kết quả export hợp lệ vẫn truy vết đủ actor/workload/job.

**Giới hạn còn lại:** provider có thể vẫn chỉ thấy key chung; log nội bộ cần bảo vệ và không chứng minh được bên nào sử dụng key trực tiếp nếu key bị lộ. Một IdP, KMS hoặc proxy trung tâm có thể là điểm tập trung quyền, cần hardening, rate limit, giám sát, phân tách trách nhiệm và kế hoạch phản ứng.

## 18. Kế hoạch migration không làm đứt chuỗi bằng chứng

Đối với hệ thống đang dùng credential chung, chuyển đổi cần quản lý đồng thời **đường hoạt động, audit và thu hồi**:

1. **Kiểm kê và phân loại:** ghi lại tất cả consumer, quyền hiện tại, điểm lưu key và log; ngăn thêm consumer mới vào credential cũ.
2. **Thiết kế identity/policy đích:** tách danh tính con người, workload, môi trường và quyền IAM/DB; định nghĩa chuẩn actor/executor/job cho audit.
3. **Tạo đường mới có kiểm soát:** cấp quyền mới tối thiểu, kết nối thử với Data API/provider proxy; xác nhận log và correlation trước khi chuyển traffic.
4. **Chuyển theo nhóm:** đưa consumer ít rủi ro sang credential riêng, xác minh dương tính/âm tính, tránh để một actor có thể tự tăng quyền.
5. **Giảm quyền cũ:** thu hồi scope đã chuyển; hạn chế nguồn/cấp phát, đặt thời hạn kết thúc và theo dõi việc dùng lại key cũ.
6. **Vô hiệu credential cũ ở nơi thực thi quyền:** thử lại để bảo đảm key cũ không được chấp nhận, không chỉ đã xóa ở vault.
7. **Kiểm tra audit liên tục:** bảo toàn sự liên kết request/job giữa các đường cũ và mới; ghi rõ giai đoạn lịch sử nào chỉ biết shared identity.
8. **Loại bỏ bản sao:** xử lý CI variables, log, image, repo history, tài liệu và các bản backup theo chính sách.
9. **Hậu kiểm:** diễn tập revoke riêng một actor/workload, giả lập key lộ, kiểm tra hiệu lực policy và rủi ro còn lại.

Nếu chỉ có một key provider hoạt động tại một thời điểm, phải lập kế hoạch cửa sổ thay đổi riêng và cân nhắc tính sẵn sàng. Trong trường hợp key bị nghi đã lộ, không nên rollback về key cũ chỉ để nhanh chóng khôi phục dịch vụ.

## 19. Mẫu Architecture Decision Record

```text
ADR-063: Loại bỏ shared credential giữa các principal độc lập

Bối cảnh:
- Human admins và nhiều workload đang dùng chung credentials.
- Database/provider logs không quy thuộc được đầy đủ actor và job.
- Một key bị lộ/thu hồi có thể ảnh hưởng nhiều dịch vụ và tenant.

Quyết định:
- Human admins dùng danh tính cá nhân, MFA và quyền có hạn.
- Workload dùng identity theo chức năng/môi trường, scope tối thiểu.
- Không dùng chung DB admin account cho API, worker và analytics.
- Request có actor + executor + delegation/job context đã xác minh.
- Resource API/DB áp dụng quyền ở điểm sử dụng, không tin metadata client.
- Provider shared key (nếu bắt buộc) chỉ nằm ở integration gateway,
  không phân phối raw key cho client hoặc mọi worker.
- Tách build, deploy, IAM policy administration và audit rights.
- Audit ghi quyết định và kết quả, bảo vệ lưu giữ và chống xóa trái phép.
- Rotation, revocation và kiểm thử tách quyền là yêu cầu vận hành.

Phương án không chọn:
- Tiếp tục một shared password/API key/DB user cho toàn hệ thống.

Lý do:
- Không xác định chính xác chủ thể sử dụng, khó offboarding/revoke riêng.
- Chiếm một consumer có thể lạm dụng quyền của nhiều consumer khác.

Đánh đổi:
- Quản lý thêm workload identities, DB roles, trust policies.
- Cần token/grant issuance, quan sát và kiểm thử cơ chế ủy nhiệm.
- Gateway/provider và IdP vẫn là phụ thuộc có thể tập trung rủi ro.

Kiểm thử chấp nhận:
- Thu hồi actor A không làm actor B mất quyền hợp lệ.
- Token sai audience/scope/tenant và job đã thu hồi bị từ chối.
- Notification không truy cập DB dữ liệu không thuộc nhiệm vụ.
- API và DB audit phân biệt workload, job và actor khi có bằng chứng.
- CI deploy không được sửa IAM hoặc xóa audit.
- Legacy shared key bị từ chối tại điểm thực thi sau migration.

Rủi ro còn lại:
- Provider chỉ hỗ trợ một key chung có thể chưa audit theo từng actor.
- Nếu integration gateway hoặc identity issuer bị chiếm, kẻ tấn công
  có thể giả mạo nhiều yêu cầu; cần phòng vệ và giám sát độc lập.
```

## 20. Checklist review kiến trúc trước triển khai

- [ ] Đã xác định mọi shared credential, shared DB account, shared signing key, service account và quyền CI/CD.
- [ ] Phân biệt danh tính cá nhân, workload, job và user được ủy nhiệm.
- [ ] Human admins không dùng mật khẩu/API key chung khi có phương án danh tính riêng.
- [ ] Mỗi workload có quyền đúng chức năng, môi trường, tài nguyên và thời hạn.
- [ ] Không chia sẻ key production cho staging, test, frontend hoặc tài khoản không cần thiết.
- [ ] Service-to-service xác minh caller, issuer/audience/scope và delegation khi cần.
- [ ] Client không thể giả mạo user/tenant/role qua header hoặc queue payload.
- [ ] Data API/repository/DB cưỡng chế quyền theo tenant, resource và hành động.
- [ ] DB role và Kubernetes ServiceAccount không cấp quyền rộng chỉ vì thuận tiện.
- [ ] Service account token không được mount nếu workload không cần gọi Kubernetes API.
- [ ] CI build, deploy, IAM và audit không được gom thành một quyền toàn hệ thống.
- [ ] Provider key chung (nếu bắt buộc) không bị rải tới mọi consumer; có proxy/scope/quota/audit phù hợp.
- [ ] Audit lưu actor, executor, delegation/job, action, resource, decision và outcome từ nguồn đáng tin.
- [ ] Correlation ID giúp đối chiếu, nhưng không được dùng làm bằng chứng danh tính.
- [ ] Log được bảo vệ chống xóa/sửa trái phép và không chứa raw secret/token.
- [ ] Khi policy/audit bắt buộc lỗi, thao tác nhạy cảm có hành vi fail-secure.
- [ ] Có rotation, revocation và khả năng thu hồi riêng một actor/service.
- [ ] Đã kiểm tra quyền thực tế và các bản sao key còn trong image, CI, log, vault, backup.
- [ ] Có kiểm thử âm tính ở DB, API, IAM, CI và provider integration.
- [ ] Đã mô phỏng một credential bị chiếm và đánh giá blast radius.
- [ ] Các phụ thuộc chung như IdP, KMS, proxy được harden và có quy trình phản ứng sự cố.
- [ ] Có ADR nêu lý do chấp nhận bất kỳ shared credential không thể loại bỏ và các biện pháp bù trừ.

## 21. Câu hỏi tự đánh giá

1. Least common mechanism khác least privilege ở điểm nào? Vì sao phải phối hợp cả hai?
2. Nếu audit chỉ ghi `db_user=app_shared`, chúng ta có thể kết luận chính xác kỹ sư nào đã xuất dữ liệu không?
3. Một ServiceAccount được nhiều replica của cùng một service sử dụng có giống mật khẩu admin được nhiều người cùng biết không?
4. Vì sao việc thêm `X-User-Id` hoặc `trace_id` không tự giải quyết vấn đề quy thuộc danh tính?
5. Actor, executor, delegated user và job identity cần được phân biệt ra sao?
6. Vì sao token sống ngắn nhưng có quyền `admin` vẫn có blast radius lớn?
7. Nếu provider chỉ có một key chung, Integration Gateway giúp gì và không thể chứng minh điều gì?
8. Khi một credential lộ, rotation, revocation và xóa secret khác nhau thế nào?
9. Tại sao DB role riêng theo service vẫn chưa bảo vệ tenant nếu quyền của mỗi role quá rộng?
10. Một request được phép qua service nhưng DB dùng account có quyền toàn hệ thống còn rủi ro gì khi RCE?
11. Hệ thống nên phản ứng thế nào nếu audit bắt buộc không ghi được sự kiện xuất dữ liệu nhạy cảm?
12. Những kiểm thử nào chứng minh thu hồi một người hoặc một workload không gây gián đoạn không cần thiết cho các chủ thể khác?

**Ghi nhớ:** **Shared credential là dấu hiệu rõ của một cơ chế chung có thể làm suy yếu phân tách quyền và truy vết.** Hãy tối thiểu hóa việc chia sẻ danh tính/secret giữa những chủ thể khác nhau, giới hạn quyền ở điểm nhận, bảo toàn ngữ cảnh actor–executor–job một cách xác thực và ghi audit độc lập. Khi buộc phải dùng credential chung, cần biện pháp bù trừ và thừa nhận giới hạn của bằng chứng truy vết. Kết hợp least common mechanism với least privilege, complete mediation, defense in depth và fail securely sẽ giảm khả năng một sự cố nhỏ lan thành xâm phạm diện rộng.
