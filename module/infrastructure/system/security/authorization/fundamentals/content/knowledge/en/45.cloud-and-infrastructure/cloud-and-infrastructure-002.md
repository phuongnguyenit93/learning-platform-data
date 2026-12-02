# Resource policy: phân quyền ngay tại tài nguyên cloud

**Resource policy** là chính sách kiểm soát truy cập được gắn với, hoặc được quản lý ở phạm vi, một tài nguyên hạ tầng: bucket lưu trữ, hàng đợi, khóa mã hóa, kho bí mật, role hay một tài nguyên cloud khác. Chính sách xác định **principal nào được thực hiện action nào trên resource nào, trong điều kiện nào**. Dịch vụ cloud thực thi quyết định này khi nhận yêu cầu truy cập.

Bài học thuộc chương **Cloud và infrastructure** của module `SECURITY_AUTHORIZATION_FUNDAMENTALS`. Mục tiêu là vận dụng mô hình **subject – action – resource – context** và nguyên tắc xác thực tách biệt với quyết định cấp quyền. Resource policy bảo vệ hạ tầng; ứng dụng vẫn cần RBAC, ABAC, quyền cấp đối tượng và kiểm tra tenant tại server trước khi sử dụng tài nguyên hạ tầng thay mặt người dùng.

Ví dụ: backend xuất báo cáo bằng role cloud `report-reader`. Bucket policy cho role này đọc file xuất báo cáo. Điều đó chỉ xác nhận **role của backend** được gọi dịch vụ lưu trữ, **không chứng minh** người dùng đang gọi API được phép xem báo cáo của tenant bất kỳ. Nếu ứng dụng thiếu kiểm tra membership/ACL, một role cloud hợp lệ có thể trở thành phương tiện truy cập chéo tenant.

## 1. Tại sao cần resource policy?

Một hệ thống SaaS thường phải kiểm soát hai ranh giới khác nhau:

| Ranh giới | Câu hỏi phải trả lời | Nơi thực thi điển hình |
| --- | --- | --- |
| **Nghiệp vụ** | `user-42` có được thực hiện `report:export` với `report-99` thuộc `tenant-a` không? | Backend, authorization middleware/service hoặc PDP ứng dụng |
| **Hạ tầng** | Role `report-reader` có được đọc object `tenants/tenant-a/exports/report-99.csv` không? | Cloud IAM và resource policy của dịch vụ lưu trữ |

Policy nghiệp vụ xét danh tính người dùng, role/membership theo tenant, owner/ACL của báo cáo, trạng thái và điều kiện ngữ cảnh. Policy hạ tầng xét danh tính cloud, API action, ARN hoặc tên resource và các condition keys được provider hỗ trợ.

~~~mermaid
flowchart TD
    A["Client gọi API xuất báo cáo"] --> B["Backend xác thực session/token"]
    B --> C["Kiểm policy nghiệp vụ:<br/>user + action + report + tenant"]
    C -->|Deny| D["Không xuất báo cáo"]
    C -->|Allow| E["Backend dùng service identity<br/>gọi Cloud API"]
    E --> F["IAM + resource policy + guardrails<br/>kiểm principal/action/resource/context"]
    F -->|Deny| G["Cloud từ chối"]
    F -->|Allow| H["Chỉ truy cập object trong phạm vi được cấp"]
~~~

Cả hai lớp đều phải hoạt động. Cloud có thể cấp đúng quyền cho backend nhưng không nhìn thấy danh tính người dùng cuối nếu backend dùng chung một service role. Ngược lại, ứng dụng có thể kiểm quyền đúng nhưng IAM role lại sở hữu quá nhiều quyền; một lỗi lập trình hoặc credential bị lộ sẽ gây tác động lớn hơn cần thiết.

**Nguyên tắc:** Phân quyền nghiệp vụ quyết định *ai được sử dụng dữ liệu nào*; resource policy giới hạn *danh tính cloud nào được thực hiện API nào trên tài nguyên nào*. Hai lớp hỗ trợ nhau theo nguyên tắc đặc quyền tối thiểu.

## 2. Cấu trúc và ngữ nghĩa của một resource policy

Một statement trong nhiều mô hình policy có thể được mô tả như sau:

~~~text
statement = {
  principal: subject áp dụng,
  action:    hành động được kiểm soát,
  resource:  tài nguyên hoặc phạm vi tài nguyên,
  effect:    Allow / Deny,
  condition: điều kiện bổ sung (không bắt buộc)
}

request = (authenticated_principal, action, resource, context)
~~~

Trong AWS, một resource-based policy như S3 bucket policy có các trường `Principal`, `Action`, `Resource`, `Effect`, `Condition` và tùy chọn `Sid`. Các provider khác có dạng policy hoặc role binding riêng; không giả định mọi nền tảng dùng JSON theo cú pháp AWS.

| Thành phần | Ví dụ | Ý nghĩa kiểm tra |
| --- | --- | --- |
| Principal | `arn:aws:iam::111122223333:role/report-reader` | Phải là danh tính cloud đã được xác thực, không lấy từ header tự khai của client |
| Action | `s3:GetObject` | Chỉ đúng API được phép; không nhầm với `PutObject`, `DeleteObject` hoặc `ListBucket` |
| Resource | `arn:aws:s3:::company-reports/tenants/tenant-a/*` | Chỉ phạm vi object tương ứng; wildcard có thể rộng hơn mong muốn |
| Effect | `Allow` hoặc `Deny` | Policy cần một thuật toán kết hợp quyết định rõ ràng |
| Condition | Nguồn gọi, principal tag, TLS hoặc metadata tương ứng | Chỉ dùng khóa điều kiện thực sự được service và action hỗ trợ |

### 2.1. Default deny và explicit deny

Trong mô hình AWS IAM:

- Không có Allow áp dụng thì request bị **implicit deny**.
- Có **explicit Deny** áp dụng thì request bị từ chối, dù nơi khác có Allow.
- Có Allow phù hợp vẫn chưa bảo đảm kết quả cuối cùng; cần xét các giới hạn có hiệu lực khác như SCP, permission boundary, session policies, điều kiện và đặc thù của từng kiểu principal/resource.

Với cùng account, một số resource-based grants có thể tự cấp quyền cho principal theo quy tắc IAM; với cross-account, thường còn cần quyền phù hợp từ phía account gọi. Các ngoại lệ và cách hợp quyền phụ thuộc loại resource policy và principal, nên không dùng một quy tắc “một Allow là đủ” cho mọi trường hợp.

Đừng nhầm **“không có Deny”** với **“được phép”**. Một hệ thống mặc định từ chối phải chứng minh có đường cấp quyền hợp lệ cho request cụ thể.

### 2.2. Đúng action, đúng ARN

Với Amazon S3, các phạm vi phổ biến khác nhau:

~~~text
Bucket ARN:
arn:aws:s3:::example-company-reports

Object ARN:
arn:aws:s3:::example-company-reports/tenants/tenant-a/r99.csv

Prefix object ARN:
arn:aws:s3:::example-company-reports/tenants/tenant-a/*
~~~

| Thao tác | Action thường tương ứng | Resource ARN |
| --- | --- | --- |
| Tải object đã biết key | `s3:GetObject` | Object ARN |
| Liệt kê object | `s3:ListBucket` | Bucket ARN; có thể giới hạn `s3:prefix` |
| Ghi object | `s3:PutObject` | Object ARN |
| Xóa object | `s3:DeleteObject` | Object ARN |

Một role chỉ cần tải object không tự động cần `s3:ListBucket`. Khi giới hạn bằng prefix, phải hiểu phạm vi thao tác thực sự; pattern trên object key không có nghĩa dịch vụ cloud đã biết quan hệ chủ sở hữu của báo cáo trong database ứng dụng.

## 3. Ví dụ bucket policy giới hạn vai trò và đường dẫn

Giả sử `example-company-reports` là bucket chứa dữ liệu nhiều tenant:

~~~text
example-company-reports/
  tenants/tenant-a/exports/report-99.csv
  tenants/tenant-a/exports/report-100.csv
  tenants/tenant-b/exports/report-25.csv
~~~

Chỉ role `tenant-a-report-reader` thuộc account `111122223333` cần đọc object xuất báo cáo tenant A. Bucket policy minh họa:

~~~json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "AllowApprovedRoleReadTenantAExports",
      "Effect": "Allow",
      "Principal": {
        "AWS": "arn:aws:iam::111122223333:role/tenant-a-report-reader"
      },
      "Action": "s3:GetObject",
      "Resource": "arn:aws:s3:::example-company-reports/tenants/tenant-a/exports/*"
    }
  ]
}
~~~

Đây là dữ liệu ví dụ, cần thay account, role, bucket và scope bằng giá trị của môi trường thật. Nó **không** tạo một cấu hình bảo mật hoàn chỉnh; cần xét bucket ownership, Block Public Access, những IAM policies khác, KMS key policy nếu dữ liệu mã hóa bằng SSE-KMS, và các điều kiện hạ tầng áp dụng.

Giải thích:

1. `Principal` được cố định ở role tin cậy. Client không được tự khẳng định “tôi là role này” bằng body/header.
2. `Action` là `s3:GetObject`, không bao gồm ghi, xóa hoặc liệt kê bucket.
3. `Resource` chỉ khớp object bên dưới `tenants/tenant-a/exports/`. Role không nhận quyền từ statement này để đọc `tenant-b`.
4. Không có `Condition` bổ sung; nếu cần chỉ truy cập từ tổ chức, endpoint hoặc nguồn gọi cụ thể, phải chọn condition key đúng với S3 và loại request.

**Lưu ý:** Bucket policy là một phần của IAM evaluation, không phải một cơ chế “deny mọi nơi khác” chỉ vì statement Allow có phạm vi hẹp. Nếu role có quyền rộng được cấp bằng chính sách khác và không có Deny/guardrail phù hợp, cần xem kết quả hợp quyền thực tế. Vì vậy cần review **toàn bộ effective permissions**, không chỉ statement mới.

### 3.1. Đặt phạm vi tenant tại nhiều lớp

Prefix `tenants/tenant-a/` giúp giảm phạm vi credential, nhưng ứng dụng vẫn phải kiểm:

- Principal ứng dụng đã được xác thực bằng token/session đáng tin.
- User có membership còn hiệu lực trong `tenant-a`.
- Báo cáo `report-99` thực sự thuộc `tenant-a` và action `report:export` được cho phép.
- Object key lấy từ bản ghi báo cáo đã được kiểm quyền, không ghép trực tiếp từ đường dẫn hoặc query tùy ý của client.
- Việc đọc/tải bản xuất đáp ứng điều kiện ABAC như trạng thái báo cáo, mức bảo mật, phê duyệt hoặc yêu cầu MFA.

Một ứng dụng dùng **chung role cloud cho nhiều tenant** phải thực thi các điều kiện này ở server, bởi cloud chủ yếu thấy role của backend. Nếu cần cách ly mạnh hơn, cân nhắc account, bucket, role, credential hoặc encryption key riêng theo tenant; đánh đổi với chi phí vận hành và quản trị chính sách.

## 4. Explicit deny và điều kiện ngữ cảnh

Một resource policy có thể thêm statement Deny để bảo vệ trước một loại yêu cầu. Ví dụ minh họa dưới đây từ chối truy cập S3 bằng kết nối không an toàn đối với principal không phải AWS service:

~~~json
{
  "Sid": "DenyInsecureTransportForNonServicePrincipals",
  "Effect": "Deny",
  "Principal": "*",
  "Action": "s3:*",
  "Resource": [
    "arn:aws:s3:::example-company-reports",
    "arn:aws:s3:::example-company-reports/*"
  ],
  "Condition": {
    "Bool": {
      "aws:SecureTransport": "false",
      "aws:PrincipalIsAWSService": "false"
    }
  }
}
~~~

Trong statement này, cả hai giá trị Bool phải khớp. Ngoại lệ service principal giúp tránh vô tình chặn một số yêu cầu nội bộ có ngữ cảnh mạng khác với client thông thường. Cần đánh giá lại với đúng dịch vụ, principal và luồng tích hợp thực tế trước khi áp dụng.

Condition chỉ đáng tin khi thuộc tính được **hệ thống xác minh hoặc nhà cung cấp cloud xác định**. Một header `X-Tenant-Id` do client tự nhập không thể thay thế membership, trừ khi có cơ chế chuyển giao và xác minh thuộc tính đáng tin.

Ngoài TLS, tùy dịch vụ có thể dùng điều kiện về tổ chức/account, source VPC endpoint, principal tags, resource tags, source ARN hoặc những thuộc tính riêng của API. Không phải condition key nào cũng xuất hiện ở mọi loại request. Các toán tử wildcard, phủ định và `IfExists` có thể tạo ra kết quả bất ngờ khi key vắng mặt: cần kiểm thử cả trường hợp thiếu thuộc tính.

**Explicit Deny phải được review kỹ** vì có thể chặn cả hoạt động bảo trì, sao lưu và khôi phục nếu phạm vi hoặc điều kiện sai.

## 5. Cross-account và role trust policy

Truy cập chéo account là trường hợp điển hình của resource policy. Ví dụ đội phân tích ở account B phải truy cập một hàng đợi hoặc object thuộc account A.

Các yếu tố cần xác minh:

1. **Principal thật:** Role/user ở account B đã được xác thực; ARN trong statement không thể bị client tự nhận.
2. **Phía resource tin principal đó:** Resource policy ở account A quy định đúng chủ thể, action, ARN và điều kiện.
3. **Quyền phía caller:** Với nhiều mô hình cross-account AWS, principal ở account B cũng cần các quyền IAM thích hợp. Các quy tắc phụ thuộc loại principal và resource-based policy.
4. **Các guardrail:** SCP, permission boundary, session policy, explicit Deny, policy tổ chức và điều kiện khác có thể hạn chế hành động.
5. **Tài nguyên phụ thuộc:** Ví dụ S3 object dùng SSE-KMS có thể cần cả `kms:Decrypt` theo IAM và KMS key policy. Được phép `GetObject` không mặc nhiên được phép giải mã.

Một **IAM role trust policy** là một dạng resource-based policy gắn với role, quy định principal nào được gọi `sts:AssumeRole` đối với role đó. Trust vào bên gọi để assume role là khác với quyền role được thực hiện sau khi assume. Identity policies và các giới hạn quyền khác vẫn tham gia vào quyết định tương ứng.

Nếu bên thứ ba được assume role, cần xét bảo vệ **confused deputy** bằng external ID hoặc cơ chế ràng buộc được mô hình tích hợp yêu cầu. External ID không nên được xem là một password; vai trò của nó là gắn lời gọi assume role với quan hệ ủy quyền mong đợi.

### 5.1. Confused deputy ở dịch vụ cloud

Confused deputy xảy ra khi một dịch vụ có quyền hợp lệ bị bên khác lợi dụng để hành động trên tài nguyên mà bên kia không trực tiếp được phép.

Giả sử queue `report-events` chỉ nên nhận message từ đúng SNS topic `approved-report-events`. Chỉ đặt service principal `sns.amazonaws.com` trong SQS resource policy có thể quá rộng. Có thể ràng buộc cả topic nguồn và account:

~~~json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "AllowOnlyApprovedSnsTopic",
      "Effect": "Allow",
      "Principal": { "Service": "sns.amazonaws.com" },
      "Action": "sqs:SendMessage",
      "Resource": "arn:aws:sqs:ap-southeast-1:111122223333:report-events",
      "Condition": {
        "ArnEquals": {
          "aws:SourceArn": "arn:aws:sns:ap-southeast-1:111122223333:approved-report-events"
        },
        "StringEquals": {
          "aws:SourceAccount": "111122223333"
        }
      }
    }
  ]
}
~~~

`aws:SourceArn` và `aws:SourceAccount` là ví dụ các điều kiện nguồn trong request service-to-service. Khả năng hỗ trợ chính xác tùy cặp dịch vụ và cách request được tạo; khi triển khai cần kiểm tra tài liệu provider và kiểm thử cấu hình subscription. Policy này chỉ mô tả quyền gửi message vào queue; consumer còn phải validate schema và tenant của message ở tầng ứng dụng.

## 6. Kết hợp resource policy với RBAC, ABAC và object-level authorization

| Mô hình | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **RBAC** | Role có quyền thao tác nào? | Role `report-reader` được `s3:GetObject` ở phạm vi định nghĩa; user có role `analyst` được `report:read` |
| **ABAC** | Thuộc tính subject/resource/context có đạt điều kiện? | Principal và object có tag tenant khớp; báo cáo được duyệt; người dùng đã MFA |
| **Object-level authorization** | User có quyền trên bản ghi cụ thể không? | User đọc `report-99` nhưng không được đọc `report-100` dù cùng tenant |
| **Tenant authorization** | Principal có thuộc tenant chứa tài nguyên không? | Admin tenant A không được xuất báo cáo tenant B |
| **Resource policy hạ tầng** | Service/cloud principal có quyền tới tài nguyên cloud không? | Role chỉ đọc object thuộc prefix tenant A |

### 6.1. ABAC bằng tags cần kiểm nguồn và quyền sửa

Một thiết kế ABAC có thể diễn đạt ý tưởng:

~~~text
allow read
  when principal.tenant == resource.tenant
   and principal.team   == resource.team
   and resource.classification == "internal"
~~~

Nếu actor có thể tự sửa `principal.tenant` hoặc tag `resource.team`, policy có thể bị vượt qua. Phải kiểm ai được sửa tag và tag đến từ hệ thống nào; các hành động gắn tag, xóa tag, thay đổi phân loại bảo mật cũng cần policy riêng.

Dịch vụ cloud khác nhau hỗ trợ condition keys khác nhau, ngay cả trong cùng provider. Không giả định tất cả action hỗ trợ điều kiện object tag hoặc chủ thể của request. Nếu tag thiếu hoặc không đồng bộ, phải có chính sách xử lý bảo thủ phù hợp: không tự suy quyền vì điều kiện không đánh giá được.

### 6.2. Policy ở hạ tầng không thay thế server-side checks

Một API nhiều tenant có thể dùng một role cloud `report-exporter` chung:

~~~text
user-42 (tenant-a) --> Backend --\
                                   +--> report-exporter role --> S3
user-99 (tenant-b) --> Backend --/
~~~

Cloud IAM chỉ nhìn thấy `report-exporter` khi role thực hiện API call, nên nếu role này có quyền đọc cả tenant A và tenant B, backend phải kiểm quyền người dùng trước khi chọn object key. Hành động nghiệp vụ `report:export` cũng không đồng nghĩa với `s3:GetObject`; chúng thuộc hai lớp permission và có phạm vi khác nhau.

Khi có điều kiện nghiệp vụ như “chỉ chủ sở hữu được xuất”, “báo cáo chưa bị khóa”, hoặc “admin của tenant A không có quyền ở tenant B”, tầng ứng dụng phải tải thông tin đã được kiểm chứng và đánh giá trước khi gọi cloud. Không sử dụng claim chưa xác minh, ID tenant từ client, role trong header hay giá trị UI ẩn/hiện làm chứng cứ cấp quyền.

## 7. Resource policy giữa AWS, Google Cloud, Azure và Kubernetes

Khái niệm resource-scoped access có cách triển khai khác nhau:

| Nền tảng | Cơ chế liên quan | Cảnh báo khi thiết kế |
| --- | --- | --- |
| **AWS** | Bucket/queue/topic/key policy, IAM role trust policy; các IAM policy và guardrails khác | Nhiều resource-based policy có `Principal`; cần xét đủ IAM evaluation và điều kiện service |
| **Google Cloud** | IAM allow policy gắn tại resource và ancestor, role bindings, IAM Conditions; cơ chế deny theo phạm vi hỗ trợ | Quyền có thể kế thừa từ organization, folder, project; không mặc định có semantics giống JSON AWS |
| **Microsoft Azure** | Azure RBAC role assignment theo management group/subscription/resource group/resource, cộng các access policies hoặc ACL tùy dịch vụ | Scope của role assignment và data-plane permissions cần được xem xét riêng; không mặc định mỗi resource có policy dạng AWS |
| **Kubernetes** | Role/ClusterRole và RoleBinding/ClusterRoleBinding, admission control | Phạm vi namespace/cluster, service account và verbs có semantics riêng; không tương đương trực tiếp S3 bucket policy |

Vì vậy khi review một thiết kế, phải ghi rõ **provider, loại tài nguyên, scope, principal, action và thuật toán đánh giá quyền**, cùng phạm vi kế thừa policy. Một role assignment ở project hoặc resource group có thể cấp quyền trên nhiều tài nguyên con hơn người viết dự kiến.

## 8. Đường truy cập trực tiếp và tài nguyên phụ thuộc

### 8.1. Pre-signed URL / signed URL

Ứng dụng có thể phát URL có chữ ký để client tải object trực tiếp, giảm tải qua backend. URL là một **bearer capability** trong phạm vi method/object/thời hạn cho phép: ai có URL cũng có thể dùng trong phạm vi đó.

Rủi ro:

- URL còn hiệu lực sau khi user mất membership, trong khi hệ thống mong thu hồi quyền ngay.
- URL được ghi vào log, referrer, analytics hoặc chuyển cho bên khác.
- Backend ký nhầm key của tenant khác vì tin đầu vào client.
- TTL quá dài hoặc người ký có phạm vi quyền rộng.

Giải pháp: chỉ cấp signed URL sau khi kiểm quyền nghiệp vụ; dùng method, object và TTL tối thiểu; bảo vệ URL như credential; thiết kế cách vô hiệu hóa/đổi đường truy cập nếu cần chặn khẩn cấp. Với dữ liệu cần kiểm quyền liên tục, dùng proxy hoặc lớp phân phối có kiểm tra lại thay vì cấp URL sử dụng lâu.

### 8.2. CDN, KMS, queue và job nền

- **CDN:** Bucket private nhưng đường phân phối CDN public vẫn có thể lộ dữ liệu. Cần kiểm quyền viewer bằng phương án phù hợp với CDN, cache key và purge.
- **KMS:** Quyền đọc object được mã hóa không tự đủ nếu chưa có quyền dùng khóa phù hợp. Policy KMS và mã hóa theo tenant phải được đánh giá độc lập.
- **Queue/event:** Được phép gửi event không đồng nghĩa payload `tenantId` là thông tin đáng tin. Consumer phải xác minh nguồn/schema và kiểm tra ranh giới tenant trước side effect.
- **Export/job nền:** Nếu job chạy sau nhiều phút, quyền user có thể đã thay đổi. Cần quy định kiểm quyền lúc tạo job, lúc thực thi và lúc phát kết quả theo yêu cầu thu hồi cụ thể.

## 9. Anti-pattern thường gặp

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| `Principal: "*"` và Allow rộng | Public hoặc cross-account access ngoài dự kiến | Chỉ principal tin cậy, thêm guardrail/condition thích hợp |
| `Action: "*"` hay `s3:*` chỉ để đọc object | Credential có thể ghi, xóa hoặc quản lý tài nguyên | Chỉ cấp action tối thiểu |
| `Resource: "*"` cho service role đa tenant | Một lỗi ứng dụng gây truy cập toàn môi trường | Scope theo bucket/prefix/account/tenant |
| Chỉ xét statement Allow, bỏ IAM/SCP/KMS | Đánh giá sai effective permissions | Kiểm đầy đủ các policy/guardrail liên quan |
| Chỉ dùng service principal mà không giới hạn source | Confused deputy | Ràng buộc source ARN/account khi service hỗ trợ |
| Tin `X-Tenant-Id` hoặc object key từ client | Truy cập chéo tenant / BOLA | Xác thực user, membership và mapping tài nguyên trên server |
| Để client tự sửa tags dùng trong ABAC | Giả mạo thuộc tính để tự cấp quyền | Quản lý quyền sửa tags, nguồn dữ liệu và version |
| Dùng wildcard prefix rồi thêm feature mới | Quyền tự mở rộng ngoài ý định | Review action/resource diff mỗi lần thay đổi |
| IAM policy đúng nhưng signed URL kéo dài | Không thu hồi truy cập như yêu cầu | TTL giới hạn và cơ chế chặn truy cập khẩn cấp |
| Policy lỗi hoặc không nạp được thì Allow | Fail open, lộ dữ liệu | Từ chối hoặc trả lỗi tạm thời; không tạo side effect |

## 10. Quy trình triển khai và kiểm thử

### 10.1. Thiết kế least privilege

1. **Xác định tài nguyên:** bucket, object prefix, queue, key, topic, secret, role và những tài nguyên phụ thuộc.
2. **Xác định danh tính:** service identity, role, cross-account principal, managed service; kiểm đường xác thực và ai có thể assume role.
3. **Liệt kê action:** chỉ thao tác cần thiết; tách đọc, ghi, xóa, liệt kê, publish và admin.
4. **Giới hạn phạm vi:** gắn resource và scope thực tế, môi trường dev/staging/prod, tenant, source account và điều kiện ABAC.
5. **Đánh giá các chính sách khác:** role identity policy, resource policy, permissions boundary, SCP, session policy, KMS/secret policy, explicit deny.
6. **Review theo code:** dùng Infrastructure as Code, giới hạn người sửa policy, review wildcard, ARN/account, source condition và cách rollback.
7. **Thử trong môi trường an toàn:** request hợp lệ và các trường hợp bị từ chối, cross-account/tenant, public access và lỗi tài nguyên phụ thuộc.
8. **Giám sát sau triển khai:** lưu audit của thay đổi policy, truy cập nhạy cảm và các denial bất thường.

### 10.2. Ma trận kiểm thử

Với bucket policy cấp `s3:GetObject` cho role `tenant-a-report-reader` dưới prefix `tenant-a/exports/`:

| Request | Kết quả mong đợi |
| --- | --- |
| Role được cấp gọi `GetObject` tới object tenant A | Statement cấp Allow; kết quả cuối phụ thuộc các policy/guardrail còn lại |
| Role không có grant tương ứng đọc cùng object | Deny nếu không có quyền từ nguồn khác |
| Role được cấp gọi `DeleteObject` | Statement không cấp Delete; từ chối nếu không có grant khác |
| Role được cấp đọc object tenant B | Statement không áp dụng; không tự suy ra quyền |
| Principal anonymous đọc object | Không có grant anonymous từ policy này |
| User tenant A yêu cầu báo cáo tenant B qua cùng backend role | **Ứng dụng phải Deny**, dù cloud role vẫn đủ quyền đối với object khác |
| Resource cần giải mã KMS, role không có quyền | Cloud từ chối thao tác cần giải mã |
| Có explicit Deny phù hợp | Deny dù có Allow |
| Source service/account không đúng điều kiện | Không được phép từ statement có ràng buộc nguồn |
| Token người dùng hết hạn, service role vẫn hợp lệ | Backend phải từ chối trước khi gọi cloud |
| Signed URL còn hạn nhưng quyền user bị thu hồi | Hành vi phải phù hợp chính sách thu hồi đã thiết kế; thường cần TTL ngắn hoặc cơ chế vô hiệu hóa |
| Policy store/PDP ứng dụng lỗi | Không mặc định Allow hoặc xuất dữ liệu |

Bài test IAM có thể dùng simulator hoặc trình đánh giá policy của provider khi phù hợp. Tuy nhiên, **mô phỏng IAM không thay thế integration test** từ API ứng dụng qua PEP, xuống service role và tới resource thật trong môi trường thử nghiệm. Phải kiểm cả endpoint list, download, export, background job và các đường truy cập trực tiếp.

### 10.3. Audit và vận hành

Lưu dấu vết tối thiểu: ai thay policy, phiên bản, ARN/scope, principal, action, thời điểm, request ID và kết quả. Kết nối được luồng **user request → authorization decision → service identity → cloud API request** để điều tra truy cập trái phép.

Trên AWS, CloudTrail có management events và có thể cấu hình **data events** cho thao tác trên object S3; công cụ phân tích quyền như IAM Access Analyzer giúp tìm một số phạm vi chia sẻ ngoài dự kiến. Google Cloud Audit Logs và Azure Activity/diagnostic logs có cơ chế riêng. Không giả định tất cả data access đã bật log mặc định; cần cấu hình phạm vi, retention, bảo vệ log và chi phí.

Không ghi credential, secret hoặc signed URL vào log. Dùng correlation ID và metadata an toàn để liên kết quyết định mà không làm lộ quyền truy cập.

## 11. Bài tập: một bucket cho hai tenant

Ứng dụng có:

~~~text
s3://company-reports/tenants/tenant-a/exports/r99.csv
s3://company-reports/tenants/tenant-b/exports/r25.csv
~~~

Backend dùng role `report-exporter` có `s3:GetObject` trên `arn:aws:s3:::company-reports/tenants/*`. Người dùng `user-42` chỉ thuộc tenant A. Endpoint `GET /tenants/{tenantId}/reports/{reportId}/download` nhận `tenantId` từ URL, tra trực tiếp object key bằng cách ghép chuỗi và tải dữ liệu bằng role cloud.

**Câu hỏi:**

1. Bucket policy có đủ để bảo vệ dữ liệu tenant A và B không? Vì sao?
2. Nếu attacker đổi `tenantId` thành `tenant-b` và đoán report ID, hậu quả có thể là gì?
3. Hãy đề xuất kiểm tra đúng ở backend và cách giảm phạm vi role hạ tầng.
4. Nếu backend phát signed URL cho object và user bị thu hồi quyền ngay sau đó, điều kiện bảo mật nào phải được thiết kế trước?

### Đáp án tham khảo

1. Không. Bucket policy xác nhận role backend được phép truy cập nhiều object; nó không xác minh user cuối có membership/ACL trên báo cáo nào.
2. Backend có thể truy xuất object của tenant B bằng role hợp lệ, dẫn đến truy cập chéo tenant (BOLA/IDOR) nếu thiếu kiểm quyền nghiệp vụ.
3. Xác thực principal; kiểm membership của user trong tenant yêu cầu; truy vấn báo cáo bằng `reportId + tenantId`; kiểm `report:download`, owner/ACL, trạng thái và các điều kiện ABAC; lấy object key đáng tin từ dữ liệu đã xác minh. Với cloud, giới hạn bucket/prefix/role hoặc cấp credential theo tenant nếu cần cách ly cao hơn.
4. Signed URL là bearer capability có thể còn dùng được sau revoke. Cần giới hạn TTL, ràng buộc method/object, bảo vệ URL và xác định giải pháp chặn hoặc yêu cầu kiểm quyền lại khi chính sách đòi thu hồi tức thì.

## 12. Checklist review resource policy

- [ ] Principal được xác minh và được giới hạn đủ hẹp?
- [ ] Action và Resource đúng scope; không wildcard không cần thiết?
- [ ] Account, tenant, environment, role và policy inheritance đã được kiểm?
- [ ] Default deny, explicit deny và guardrail được đánh giá đầy đủ?
- [ ] Cross-account/service principal có trust và source condition phù hợp?
- [ ] ABAC tags/conditions lấy từ nguồn tin cậy và được bảo vệ quyền sửa?
- [ ] Cloud IAM và quyền nghiệp vụ tại server đều được thực thi?
- [ ] KMS, CDN, signed URL, queue và job nền có chính sách tương ứng?
- [ ] Có test public, sai principal, sai action, sai tenant, sai resource, revoke và lỗi hệ thống?
- [ ] Audit, phiên bản hóa policy, review và cơ chế rollback được thiết lập?

**Ghi nhớ:** Resource policy kiểm soát quyền truy cập **tài nguyên cloud**, còn ứng dụng quyết định quyền **chủ thể nghiệp vụ trên từng tài nguyên và tenant**. Cần cả hai lớp: chỉ cấp quyền hạ tầng tối thiểu cho đúng principal, đồng thời kiểm đầy đủ subject – action – resource – context trên server trước khi cho phép thao tác.
