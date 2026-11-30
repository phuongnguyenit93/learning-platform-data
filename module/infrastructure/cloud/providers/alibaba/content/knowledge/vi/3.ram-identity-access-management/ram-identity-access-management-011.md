# Phân tích lỗi AccessDenied và đánh giá quyền hiệu lực

## 1. Bối cảnh và mục tiêu

Trong một ứng dụng chạy trên **Alibaba Cloud**, một RAM user có thể mở được danh sách ECS nhưng không thể khởi động instance; một pipeline có quyền OSS ghi object ở tài khoản thử nghiệm nhưng nhận **AccessDenied** trên production; hoặc một RAM role đã được cấp quyền rộng vẫn bị từ chối sau khi tổ chức bật **Resource Directory Control Policy**. Những triệu chứng giống nhau ở giao diện có thể đến từ những lớp phân quyền rất khác nhau.

Bài học thuộc chương **Danh tính và phân quyền RAM**, trong module **CLOUD_PROVIDERS_ALIBABA**. Người học đang xây dựng và vận hành hệ thống có tài khoản, RAM, VPC, ECS, OSS, database, container, serverless và tích hợp sự kiện; vì thế cần xác định đúng quyền hiệu lực để khắc phục lỗi mà vẫn giữ nguyên tắc **least privilege**, giám sát và kiểm soát chi phí.

Sau bài này, bạn có thể:

- Phân biệt **authentication** (xác thực danh tính) và **authorization** (quyết định quyền truy cập).
- Đọc lỗi **NoPermission**, **Forbidden.RAM**, **NotAuthorized**, **AccessDenied** cùng các trường chẩn đoán nếu API trả về.
- Phân biệt **implicit deny** (không có Allow hợp lệ) và **explicit deny** (có Deny khớp).
- Phân tích quyền hiệu lực của RAM user, RAM role, STS session và tài nguyên có bucket/resource policy.
- Tìm nguyên nhân bằng **RequestId**, **AccessDeniedDetail**, **EncodedDiagnosticMessage** và **RAM Permission Diagnosis**.
- Tạo bản sửa quyền nhỏ nhất cho đúng principal, Action, Resource và Condition; xác minh cả trường hợp được phép và bị chặn.

**Nguyên tắc điều tra:** lỗi hiển thị cho người dùng là điểm khởi đầu. Kết luận nguyên nhân cần dựa trên danh tính thực thi, hành động API thực tế, tài nguyên đích, lớp policy gây từ chối và bằng chứng của request.

## 2. AccessDenied nghĩa là gì?

Một request tới Alibaba Cloud trải qua ít nhất hai nhóm kiểm tra:

1. **Xác thực:** hệ thống có nhận biết được người gửi hay không? AccessKey, STS token, chữ ký và thời hạn token có hợp lệ không?
2. **Phân quyền:** danh tính đã xác thực có quyền làm **Action** trên **Resource** tại thời điểm và điều kiện request đó hay không?

~~~mermaid
flowchart TD
    A["Ứng dụng / console / CLI gọi Alibaba Cloud API"] --> B{"Xác thực thành công?"}
    B -->|Không| AUTH["Lỗi xác thực / chữ ký / token"]
    B -->|Có| C{"Vượt qua các kiểm tra phân quyền?"}
    C -->|Không| DENY["AccessDenied / NoPermission / Forbidden.RAM ..."]
    C -->|Có| D{"Quy tắc nghiệp vụ và trạng thái dịch vụ hợp lệ?"}
    D -->|Không| OTHER["Lỗi quota, tài nguyên, tham số, trạng thái ..."]
    D -->|Có| OK["Thực hiện thao tác"]
~~~

| Dấu hiệu | Nhóm vấn đề thường gặp | Bước kiểm tra đầu tiên |
| --- | --- | --- |
| **InvalidAccessKeyId.NotFound**, chữ ký sai, token hết hạn | Xác thực | Credential đang dùng, STS expiry, lệch đồng hồ, profile và endpoint |
| HTTP 401 | Thường liên quan xác thực, nhưng phải đọc mã lỗi sản phẩm | Mã lỗi cụ thể và response body |
| **NoPermission**, **Forbidden.RAM**, **NotAuthorized** | Phân quyền RAM hoặc giới hạn hỗ trợ RAM của API | AuthAction, PolicyType và loại deny |
| **AccessDenied**, HTTP 403 của OSS | Phân quyền OSS hoặc chính sách/tầng bảo vệ riêng | RAM, bucket policy, ACL, VPC endpoint, Referer, token |
| **QuotaExceeded**, **InvalidParameter**, tài nguyên không tồn tại | Có thể không phải lỗi phân quyền | Mã lỗi dịch vụ và cấu hình request |

Không coi **mọi HTTP 403 đều do thiếu RAM Allow**. Trong OSS, ví dụ, một bucket policy, object ACL, VPC endpoint policy hoặc chính sách chống hotlink cũng có thể chặn request. Ngược lại, lỗi 401 do token hết hạn không được khắc phục bằng cách cấp thêm quyền.

## 3. Quyền hiệu lực là quyền nào?

Một RAM user hoặc RAM role có thể được gắn nhiều policy: policy hệ thống, policy tự định nghĩa, policy từ user group, quyền theo resource group, policy áp dụng cho một phiên STS và guardrail từ Resource Directory. Một số dịch vụ như OSS còn hỗ trợ **resource-based policy** gắn vào tài nguyên.

**Quyền hiệu lực** không phải danh sách gộp tất cả câu lệnh **Allow**. Đó là kết quả sau khi hệ thống đánh giá request cụ thể:

~~~text
Request = Principal + Action + Resource + Context

Principal: RAM user, RAM role session, SSO identity ...
Action:    mã thao tác được dịch vụ dùng để kiểm tra quyền
Resource:  ARN tài nguyên đích (hoặc "*" khi API không hỗ trợ resource-level)
Context:   thời gian, IP nguồn, MFA, tags, resource group, session ...

Quyết định:
  1) Xác thực principal
  2) Kiểm tra Control Policy nếu thuộc phạm vi Resource Directory
  3) Kiểm tra STS session policy nếu có
  4) Đánh giá identity-based policy và resource-based policy liên quan
  5) Áp dụng các kiểm tra riêng của sản phẩm nếu có
  => ALLOW hoặc DENY cho request này
~~~

Hai nguyên tắc nền tảng của RAM:

- **Default deny:** RAM principal mới không có quyền truy cập mặc định. Nếu không có Allow phù hợp thì request bị **implicit deny**.
- **Explicit deny overrides allow:** chỉ cần một câu lệnh Deny khớp ở lớp policy áp dụng là request bị từ chối, ngay cả khi policy khác có Allow.

Với **RAM policy**, hệ thống xét các statement có Action, Resource và Condition phù hợp; Allow từ identity-based hoặc resource-based policy có thể cho phép request theo cơ chế của sản phẩm, miễn không có Deny và các lớp bắt buộc trước đó đã qua. Riêng **AssumeRole** có quy tắc chặt hơn: cần quyền gọi **sts:AssumeRole** của bên gọi **và** sự tin cậy từ role đích. Vì vậy, không thể dùng một công thức cộng/trừ permission đơn giản cho mọi tình huống.

### 3.1. Bảng kết quả cơ bản

| Điều kiện của request | Kết quả | Lý do |
| --- | --- | --- |
| Có RAM Allow, không Deny; các lớp khác đều thông qua | Có thể **ALLOW** | Quyền được cấp cho Action/Resource/Context |
| Không có Allow phù hợp ở lớp cấp quyền | **DENY** | Implicit deny |
| Có Allow nhưng một policy áp dụng chứa Deny khớp | **DENY** | Explicit deny ưu tiên |
| RAM Allow nhưng Control Policy không cho Action | **DENY** | Guardrail của tổ chức chặn |
| Role Allow nhưng session policy không cho Action | **DENY** | Phiên STS đã thu hẹp quyền |
| RAM Allow nhưng OSS bucket policy chứa Deny khớp | **DENY** | Chính sách tại tài nguyên chặn |
| Quyền đã đủ nhưng API yêu cầu quota/cấu hình khác | API vẫn có thể lỗi | Không nhất thiết là vấn đề phân quyền |

**Ví dụ:** role vận hành có quyền **ecs:StartInstance** với một ECS cụ thể nhưng request được gửi từ endpoint/configuration dùng sai Region hoặc chỉ định sai instance ID. Việc gắn thêm **AliyunECSFullAccess** không giải quyết nguyên nhân cấu hình đó; phải kiểm tra mã lỗi và tham số request.

## 4. Những lớp policy cần kiểm tra

| Lớp | Nơi kiểm tra | Dấu hiệu dễ gặp |
| --- | --- | --- |
| **Resource Directory Control Policy** | Folder/member chứa account trong Resource Directory | RAM Allow nhưng API bị chặn theo guardrail tổ chức |
| **STS session policy** | Policy truyền khi gọi **AssumeRole** | Cùng role hoạt động ở phiên này nhưng không hoạt động ở phiên khác |
| **RAM identity-based policy** | RAM user/role, user group, quyền theo account/resource group | Thiếu Allow, Deny khớp, ARN/Condition không khớp |
| **Role trust policy** | Trust policy của role đích | Không thể assume role dù bên gọi có quyền sts:AssumeRole |
| **Resource-based policy** | OSS bucket policy hoặc policy tài nguyên được dịch vụ hỗ trợ | Đọc/ghi tài nguyên này được nhưng tài nguyên khác bị chặn |
| **Kiểm soát riêng dịch vụ** | OSS ACL, VPC endpoint, chính sách Referer, yêu cầu dịch vụ | RAM policy hợp lệ nhưng lớp truy cập tài nguyên khác từ chối |

**Control Policy** thường áp dụng cho RAM user và RAM role của **member account**, không áp dụng cho principal trong **management account** hoặc chủ sở hữu/root của member; **service-linked role** cũng là ngoại lệ được Alibaba Cloud nêu. Vì thế, test bằng danh tính đặc biệt có thể không phản ánh quyền của RAM role ứng dụng. Control Policy là giới hạn quyền tối đa, **không tự cấp RAM Allow**.

**Identity-based policy** được gắn cho principal; **resource-based policy** được gắn cho tài nguyên. Một số quyền đi qua **resource group** nên phải kiểm tra policy ở đúng phạm vi được cấp. Đối với sản phẩm không hỗ trợ RAM authorization trên một số API, Permission Diagnosis có thể không cung cấp kết luận đầy đủ; không suy ra rằng cứ thêm policy là có thể gọi được.

## 5. Bước đầu tiên: xác định danh tính thật đang gọi API

Lỗi thường xảy ra vì kỹ sư đang nhìn quyền của **một danh tính khác** với danh tính thực thi. Ví dụ CLI dùng profile cá nhân, IDE dùng AccessKey môi trường, pod ACK lấy role từ cơ chế credential, còn CI/CD đã assume một role khác.

Trên máy có Alibaba Cloud CLI đã được cấu hình cho **đúng profile cần kiểm tra**, dùng API STS đọc danh tính:

~~~bash
# Lệnh chỉ đọc; không hiển thị AccessKey Secret hoặc STS token.
aliyun sts GetCallerIdentity
~~~

Output thực tế có thể chứa các trường:

~~~json
{
  "IdentityType": "AssumedRoleUser",
  "AccountId": "1234567890123456",
  "PrincipalId": "role-id:ci-run-42",
  "RoleId": "role-id",
  "Arn": "acs:ram::1234567890123456:role/deploy-role"
}
~~~

**Đây là dữ liệu minh họa**, không phải kết quả của một lệnh đã chạy. Các trường response thực tế phụ thuộc identity type và phiên bản API. Đối chiếu tối thiểu:

- **AccountId:** account thực thi có đúng production, sandbox hay account dùng chung?
- **IdentityType:** Account, RAMUser hoặc AssumedRoleUser?
- **RoleId/Role ARN, PrincipalId, session name:** có đúng role/pipeline không?
- **CLI profile và nguồn credentials:** cấu hình chọn đúng profile, biến môi trường, ECS instance role, ACK workload identity hoặc credential provider đang dùng?
- **Thời hạn STS:** token còn hiệu lực và được làm mới đúng cách?

Không ghi **AccessKey Secret**, token phiên STS, cookie đăng nhập hay toàn bộ biến môi trường vào ticket/log. Những trường này là bí mật; chỉ ghi ARN/ID và metadata được phép chia sẻ.

### Ví dụ nhầm danh tính

Một kỹ sư cấp **AliyunOSSReadOnlyAccess** cho RAM user **alice**, nhưng ứng dụng trên ECS sử dụng **role app-runtime** qua STS. Quyền của Alice không ảnh hưởng đến request đang được ký bởi app-runtime. Cách sửa là xác minh caller của ứng dụng, sau đó gắn quyền tối thiểu vào đúng role hoặc sửa đường lấy credential.

## 6. Thu thập bằng chứng cho một AccessDenied

Với lỗi phân quyền, thu thập gói dữ kiện tối thiểu:

| Dữ kiện | Cách sử dụng |
| --- | --- |
| **Thời điểm UTC**, Region và endpoint | Khoanh vùng sự kiện, kiểm tra tài nguyên/đường đi |
| **Product, API, HTTP status, Code, Message** | Phân biệt RAM authorization và lỗi sản phẩm |
| **RequestId** | Tra OpenAPI Troubleshoot, log dịch vụ, ActionTrail khi có |
| **AccessDeniedDetail.AuthAction** | Action cần quyền thực sự |
| **AccessDeniedDetail.PolicyType** | Lớp policy liên quan đến từ chối |
| **AccessDeniedDetail.NoPermissionType** | ImplicitDeny hay ExplicitDeny |
| **AuthPrincipalType/OwnerId/DisplayName** | Danh tính thực thi |
| **EncodedDiagnosticMessage** | Dùng Permission Diagnosis giải mã khi sản phẩm hỗ trợ |
| **Resource ARN và request context** | So Action, Resource, Condition, IP/MFA/resource group |
| **Bản policy đang áp dụng** | Chứng minh được nguyên nhân và sửa đúng chỗ |

Một response **minh họa** có thể trông như sau:

~~~json
{
  "RequestId": "EXAMPLE-REQUEST-0001",
  "Code": "NoPermission",
  "Message": "You are not authorized to perform the requested action.",
  "AccessDeniedDetail": {
    "PolicyType": "ControlPolicy",
    "AuthPrincipalType": "AssumedRoleUser",
    "AuthPrincipalOwnerId": "1234567890123456",
    "AuthPrincipalDisplayName": "deploy-role:ci-run-42",
    "AuthAction": "ecs:DeleteInstance",
    "NoPermissionType": "ExplicitDeny",
    "EncodedDiagnosticMessage": "EXAMPLE-OPAQUE-MESSAGE"
  }
}
~~~

Ví dụ trên chỉ minh họa **hình dạng** một số trường thường gặp, không phải response đầy đủ từ dịch vụ thật; RequestId và diagnostic message không thể dùng để giải mã. Không phải API nào cũng trả tất cả trường. Khi thông tin thiếu, lấy từ error SDK, OpenAPI Explorer, logs hoặc ticket hỗ trợ có giới hạn chia sẻ.

**Cách đọc:** **PolicyType=ControlPolicy** hướng đến quản trị viên Resource Directory, thay vì chỉnh RAM policy trong member. **AuthAction=ecs:DeleteInstance** cho biết thao tác mà RAM kiểm tra; **NoPermissionType=ExplicitDeny** báo có giới hạn được diễn giải là từ chối. Nếu nghi do Control Policy dạng allowlist, cần lưu ý cơ chế chẩn đoán có thể báo **ExplicitDeny** cả khi không có Allow khớp ở lớp đó.

### 6.1. Các loại PolicyType thường gặp

| PolicyType trong thông tin chẩn đoán | Phần cần điều tra | Chủ thể thường xử lý |
| --- | --- | --- |
| **ControlPolicy** | Policy gắn tại member/folder tổ tiên trong Resource Directory | Management account / nhóm quản trị tổ chức |
| **SessionPolicy** | Session policy của **AssumeRole** | Nhóm phát token hoặc pipeline |
| **AssumeRolePolicy** | Trust policy của role đích | Chủ role và nhóm bảo mật |
| **AccountLevelIdentityBasedPolicy** | Policy của RAM user/role ở phạm vi account | Quản trị RAM |
| **ResourceGroupLevelIdentityBasedPolicy** | Policy được cấp theo resource group | Quản trị RAM/resource group |

Tên trường và nhóm lỗi là chi tiết cụ thể của API chẩn đoán; hãy đọc từ response thực tế, không dò bằng cách đoán tên policy.

## 7. Dùng RAM Permission Diagnosis đúng cách

Alibaba Cloud hỗ trợ công cụ **Permission Diagnosis** cho nhiều sản phẩm có tích hợp RAM:

1. Tái hiện **một request thất bại an toàn** hoặc lấy **RequestId/EncodedDiagnosticMessage** từ lỗi đã xảy ra.
2. Mở **RAM console → Permissions → Permission Diagnosis** (tên mục giao diện có thể thay đổi).
3. Dán **RequestId** hoặc **EncodedDiagnosticMessage** theo hỗ trợ của giao diện và chạy chẩn đoán.
4. Đọc danh tính, Action, loại policy, loại từ chối và gợi ý xử lý; đối chiếu với source policy thực tế.
5. Ghi lại kết quả và người phê duyệt thay đổi. Sau khi sửa, kiểm thử lại **đúng request/context** hoặc một phép thử an toàn tương đương.

Đối với API lỗi có **EncodedDiagnosticMessage**, một quản trị viên có quyền **ram:DecodeDiagnosticMessage** có thể dùng API **DecodeDiagnosticMessage**. Gửi chuỗi này theo kênh bảo mật nội bộ thích hợp; đừng công khai cả token hay dữ liệu khách hàng chỉ để chẩn đoán.

**Giới hạn quan trọng:** Permission Diagnosis là công cụ **hậu kiểm sau khi có lỗi**, cần dữ liệu từ request đã thất bại. Nó không phải trình mô phỏng toàn bộ quyền hiệu lực của mọi tài nguyên, nhất là đối với resource group. Nếu dịch vụ chưa tích hợp hoặc không có thông tin chẩn đoán, phải phân tích thủ công dựa trên request và policy.

**Đối với console:** lỗi Permission denied thường cung cấp hộp thoại ghi **Auth subject**, **Action**, **Policy type** và loại deny. Tác vụ nhìn như chỉ đọc trên giao diện có thể gọi API ở **sản phẩm khác**; cần tìm **AuthAction** thật thay vì cấp quyền theo tên nút bấm.

## 8. Quy trình điều tra theo nhánh quyết định

~~~mermaid
flowchart TD
    A["Ghi request: caller, API, resource, RequestId"] --> B{"Lỗi xác thực hay phân quyền?"}
    B -->|Xác thực| C["Kiểm tra profile, khóa, chữ ký, STS expiry"]
    B -->|Phân quyền| D["Đọc AuthAction, PolicyType, NoPermissionType"]
    D --> E{"PolicyType xác định được?"}
    E -->|ControlPolicy| F["Kiểm tra folder/member và guardrail"]
    E -->|SessionPolicy| G["Kiểm tra session policy khi AssumeRole"]
    E -->|AssumeRolePolicy| H["Kiểm tra trust và quyền sts:AssumeRole"]
    E -->|IdentityBased| I["Kiểm tra RAM policy / user group / resource group"]
    E -->|Khác hoặc thiếu| J["Kiểm tra resource policy, ACL và API sản phẩm"]
    F --> K["Đối chiếu Action / Resource / Condition / Deny"]
    G --> K
    H --> K
    I --> K
    J --> K
    K --> L["Sửa phạm vi nhỏ nhất, có review"]
    L --> M["Test lại request hợp lệ + request phải bị chặn"]
~~~

Một quy trình gọn để trao đổi trong ca trực:

1. **Đúng caller chưa?** Xác nhận profile/account/role bằng STS GetCallerIdentity hoặc metadata IAM từ request.
2. **Đúng Action chưa?** Dùng **AuthAction** hoặc authorization reference của API; không phỏng đoán từ tên màn hình.
3. **Đúng Resource chưa?** ARN cụ thể, owner account, bucket/object, Region, resource group; Action có hỗ trợ ARN cụ thể không?
4. **Đúng context chưa?** IP, MFA, SecureTransport, thời gian, STS session, tag và điều kiện của sản phẩm.
5. **Lớp nào chặn?** Diagnosis và toàn bộ policy áp dụng. Tìm Deny trước, rồi tìm thiếu Allow.
6. **Sửa tối thiểu:** chỉ đổi đúng policy, Action, Resource, Condition cần thiết và có người chịu trách nhiệm.
7. **Xác minh kép:** tác vụ hợp lệ chạy được, tác vụ cần cấm vẫn bị chặn; ghi bằng chứng và thời điểm thay đổi.

## 9. Đọc JSON policy và giải thích Allow/Deny

RAM policy thường có **Version**, **Statement**, **Effect**, **Action/NotAction**, **Resource** và **Condition**. Khi phân tích, cần kiểm tra **độ khớp của cả bốn chiều**: Action, Resource, Condition và principal/scope đang gắn policy.

### 9.1. Case: có Allow nhưng Deny vẫn thắng

Giả sử role được gắn hai policy độc lập.

Policy A, cho phép đọc ECS:

~~~json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": [
        "ecs:DescribeInstances",
        "ecs:DescribeInstanceStatus"
      ],
      "Resource": "*"
    }
  ]
}
~~~

Policy B, chặn toàn bộ Action của ECS:

~~~json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Deny",
      "Action": "ecs:*",
      "Resource": "*"
    }
  ]
}
~~~

Kết quả: **ecs:DescribeInstances** vẫn bị từ chối vì Deny ở policy B. Sửa theo yêu cầu thực tế: xác định vì sao tồn tại Deny **ecs:\***, thu hẹp phạm vi của rule nếu quá rộng hoặc áp dụng role riêng cho tác vụ được duyệt; **không** khắc phục bằng cách thêm policy FullAccess khác.

### 9.2. Case: Allow sai Resource ARN

Ứng dụng được phép tải object chỉ trong bucket **shop-assets-demo**:

~~~json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": "oss:GetObject",
      "Resource": "acs:oss:*:*:shop-assets-demo/*"
    }
  ]
}
~~~

| Request | Policy trên có khớp? | Kết quả nếu không có quyền khác |
| --- | --- | --- |
| GetObject trên **shop-assets-demo/images/a.png** | Có | Có thể được phép nếu các lớp khác thông qua |
| GetObject trên **shop-private-demo/orders.csv** | Không | Implicit deny |
| ListObjects trên **shop-assets-demo** | Không | Thiếu Action **oss:ListObjects**, và Action này dùng resource bucket |
| PutObject trên **shop-assets-demo/images/a.png** | Không | Thiếu **oss:PutObject** |

**Không sửa bằng Resource="*"** khi chỉ cần một bucket hoặc prefix; cần phân biệt ARN bucket với ARN object và tra tài liệu OSS cho từng API. Các Action như ListObjects và GetObject có yêu cầu Resource khác nhau.

### 9.3. Case: Condition không khớp

Một rule minh họa yêu cầu HTTPS:

~~~json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Deny",
      "Action": "oss:GetObject",
      "Resource": "acs:oss:*:*:shop-assets-demo/*",
      "Condition": {
        "Bool": {
          "acs:SecureTransport": "false"
        }
      }
    }
  ]
}
~~~

Nếu request không dùng kết nối an toàn và dịch vụ cung cấp condition context tương ứng, Deny này sẽ khớp. Nhưng HTTPS **không tự cấp quyền đọc**: request HTTPS vẫn cần Allow thích hợp. Với **acs:SourceIp**, hãy xem IP thực tế mà sản phẩm dùng để đánh giá, nhất là khi có NAT, proxy, private endpoint hoặc mạng container; đừng giả định IP laptop cũng là IP nguồn của workload.

## 10. STS và AssumeRole: hai thời điểm kiểm tra quyền khác nhau

Với RAM role, cần phân biệt:

**A. Lấy credential bằng AssumeRole**

- Bên gọi phải có quyền **sts:AssumeRole** tới role đích, khi dùng API AssumeRole thông thường.
- **Trust policy** của role đích phải cho phép danh tính đang gọi.
- Nếu không đáp ứng một trong hai, request lấy token thất bại; chưa tới bước gọi ECS/OSS/RDS bằng role session.
- Với **AssumeRoleWithSAML** hoặc **AssumeRoleWithOIDC**, cơ chế tin cậy và quyền cho danh tính liên kết có khác biệt; kiểm tra đúng phương thức liên kết danh tính.

**B. Dùng credential STS gọi dịch vụ**

- Quyền chính là policy của role đã assume, không tự động là toàn bộ quyền của RAM user gốc.
- **Session policy** truyền qua tham số **Policy** khi AssumeRole có thể **thu hẹp**, không mở rộng quyền của role.
- Token hết hạn dẫn đến vấn đề xác thực. Khi thay role policy, phải phân biệt hiệu lực của policy với cache credential và cơ chế cấp lại token.

~~~mermaid
sequenceDiagram
    participant C as CI/CD caller
    participant STS as Alibaba Cloud STS
    participant R as RAM role / trust
    participant OSS as OSS
    C->>STS: AssumeRole(RoleArn, RoleSessionName, Policy?)
    STS->>R: Kiểm tra sts:AssumeRole + trust policy
    alt Không đạt
        STS-->>C: AccessDenied / NoPermission
    else Đạt
        STS-->>C: Temporary credentials
        C->>OSS: PutObject bằng STS credentials
        OSS->>OSS: Role policy ∩ session policy + resource checks
        OSS-->>C: Cho phép hoặc AccessDenied
    end
~~~

### 10.1. Ví dụ session policy giới hạn chỉ đọc OSS

Role **artifact-role** có RAM policy cho cả **oss:GetObject** và **oss:PutObject** trong một bucket. Nhưng pipeline gọi AssumeRole với session policy sau:

~~~json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": "oss:GetObject",
      "Resource": "acs:oss:*:*:build-artifacts-demo/*"
    }
  ]
}
~~~

Phiên STS đó không được **PutObject** dù RAM policy của role cho phép. Nếu một phiên khác không truyền session policy thì kết quả có thể khác. Cách sửa là rà soát yêu cầu thật của job và **session policy tại nơi cấp token**, rồi thêm Action/Resource cần thiết trong phạm vi của role; không nên cấp **AliyunOSSFullAccess** cho RAM user gốc.

### 10.2. Ví dụ trust policy

Trust policy sau **chỉ là mẫu với account ID giả định** cho một role đích chấp nhận principal role cụ thể:

~~~json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Principal": {
        "RAM": [
          "acs:ram::1234567890123456:role/ci-caller"
        ]
      },
      "Action": "sts:AssumeRole"
    }
  ]
}
~~~

Trong mô hình này, principal **ci-caller** cũng phải có **sts:AssumeRole** trong identity-based policy của nó. Trust cho một principal cụ thể giúp tránh mặc định tin cậy toàn bộ account. Đối với chain role và SSO, còn phải đối chiếu cơ chế assume mà Alibaba Cloud hỗ trợ, account ID thật và hạn chế của từng luồng.

## 11. Case đa lớp: OSS AccessDenied dù RAM có Allow

Một ứng dụng upload ảnh lên OSS bằng STS. RAM role đã có **oss:PutObject** trong bucket được chọn, nhưng hệ thống nhận HTTP 403 **AccessDenied**.

Kiểm tra theo thứ tự thực tế:

1. **Caller:** token có phải của role dự kiến không, còn hạn và đúng account không?
2. **API/action:** request có thực sự là PutObject? Multipart upload có thể dùng các Action khác; tra authorization API tương ứng.
3. **ARN và bucket:** bucket tên gì, object key nào, Region/endpoint có đúng không?
4. **STS session policy:** có bị giới hạn chỉ **oss:GetObject** hoặc prefix khác không?
5. **Control Policy:** folder/member thuộc Resource Directory có policy chặn thao tác liên quan OSS không?
6. **Bucket policy:** có explicit Deny theo principal, prefix, IP/VPC hay điều kiện khác không?
7. **Bucket/object ACL và kiểm soát dịch vụ:** ACL private, VPC endpoint policy, Referer, encryption/KMS hoặc các điều kiện upload có tác động không?
8. **Kết quả cuối:** lưu RequestId, Code và các điều kiện để tái hiện an toàn.

| Phát hiện | Kết luận khả dĩ | Cách sửa phù hợp |
| --- | --- | --- |
| Role Allow **GetObject**, thiếu **PutObject** | Implicit deny ở identity policy | Thêm PutObject đúng prefix/ARN |
| Role Allow PutObject, session policy chỉ cho GetObject | Session policy chặn | Sửa phạm vi session theo yêu cầu job |
| Role Allow PutObject, bucket policy Deny principal | Resource-based explicit deny | Điều chỉnh rule bucket có review |
| Request qua VPC endpoint bị endpoint policy từ chối | Lớp endpoint | Sửa endpoint policy, không mở rộng RAM |
| STS hết hạn | Xác thực | Cấp token mới đúng quy trình |
| URL dùng sai bucket hoặc object key | Request/resource sai | Sửa cấu hình; không cần thay policy |

**Không đổi bucket ACL sang public-read hoặc public-read-write chỉ để loại bỏ 403.** Đây có thể là lỗ hổng công khai dữ liệu. Trong hệ thống thương mại điện tử, tách ảnh sản phẩm công khai khỏi dữ liệu khách hàng nhạy cảm và cấp đúng prefix.

## 12. Case thao tác trên console gọi API của sản phẩm khác

Người dùng có **ReadOnlyAccess** trong ECS console nhưng nhấn **Export Instance List** lại nhận **User.NoPermission**. Theo tài liệu Alibaba Cloud, một luồng xuất danh sách ECS có thể thực hiện CloudOps Orchestration Service (OOS), yêu cầu các action **oos:StartExecution** và **oos:ListExecutions**. Một role chỉ đọc có thể thiếu các action này.

Điều tra:

1. Lấy **AuthAction** từ thông báo lỗi; nếu là **oos:StartExecution**, lỗi liên quan OOS chứ không phải chỉ ECS.
2. Kiểm tra sản phẩm đó có được chấp nhận trong chính sách vận hành không. **oos:StartExecution** có tính chất thực thi, nên không tự coi là read-only.
3. Nếu nghiệp vụ cần xuất danh sách, tạo custom policy chỉ cho các Action OOS cần thiết và phạm vi tài nguyên hỗ trợ; cần thử tính năng an toàn và rà soát API phụ thuộc.
4. Nếu policy tổ chức cấm OOS trên môi trường đó, tìm phương án xuất danh sách được phê duyệt thay vì bypass Control Policy.

Đây là lý do cần **AuthAction thực tế**: tên màn hình hoặc tên nút không phản ánh đầy đủ request được gửi ở backend.

## 13. Case phân quyền xuyên account và Resource Directory

Giả sử công ty tách account:

- **shared-ci** chứa pipeline build/deploy.
- **shop-prod** chứa ECS, ACK, RDS, OSS của ứng dụng.
- **shop-dev** chứa môi trường thử nghiệm.
- Cả shop-prod và shop-dev là member của Resource Directory; production có Control Policy cấm xóa một nhóm tài nguyên trọng yếu.

~~~mermaid
flowchart LR
    CI["Account shared-ci: RAM role ci-caller"] --> STS["STS AssumeRole"]
    STS --> TRUST["Account shop-prod: role deploy-prod<br/>trust policy"]
    TRUST --> CP["Resource Directory Control Policy"]
    CP --> RP["RAM role permissions + session policy"]
    RP --> E["API ECS/OSS/RDS"]
~~~

Nếu **AssumeRole thất bại**: kiểm tra nguồn là ai, sts:AssumeRole, ARN role đích, trust policy và điều kiện của luồng SSO/role. Nếu **AssumeRole thành công nhưng ECS/OSS thất bại**: xem danh tính role session trong shop-prod, session policy, Control Policy, RAM permission và policy tài nguyên. Việc gắn FullAccess cho **ci-caller** ở shared-ci không tự cấp quyền cho **deploy-prod** ở shop-prod.

**Lưu ý:** Guardrail áp dụng cho RAM principal trong member account theo phạm vi được mô tả trong tài liệu Resource Directory. Management account và một số danh tính đặc biệt có ngoại lệ; không dùng account owner để kiểm thử quyền của role ứng dụng.

## 14. Runbook xử lý sự cố trong đội vận hành

Trong một incident quyền truy cập, mục tiêu là khôi phục chức năng hợp lệ nhưng giữ ranh giới an toàn.

### Giai đoạn 1 — Thu thập

- Ghi **timestamp UTC**, môi trường, mức ảnh hưởng tới người dùng.
- Thu **RequestId**, mã lỗi, AuthAction, loại deny, principal, account, Resource ARN.
- Xác định thao tác thất bại có **mutating** không (tạo/sửa/xóa) và có thể tái hiện an toàn không.
- Chụp cấu hình hiện hành của các policy liên quan bằng kênh kiểm toán nội bộ; không đưa secret vào ticket.

### Giai đoạn 2 — Khoanh vùng

- Phân loại **authentication** hay **authorization** bằng error code.
- Xác nhận caller bằng STS GetCallerIdentity hoặc từ log request.
- Tra Permission Diagnosis nếu có; với nhiều lớp policy, xác định **PolicyType** và explicit/implicit deny.
- Đối chiếu Action, Resource, Condition, session policy, resource group, folder/member path và resource policy.
- So sánh với request **tương đương nhưng thành công**, giữ càng nhiều điều kiện giống nhau càng tốt.

### Giai đoạn 3 — Sửa đúng nguồn

| Nguồn | Ví dụ chỉnh sửa | Người chịu trách nhiệm |
| --- | --- | --- |
| Thiếu RAM Allow | Thêm Action tối thiểu vào đúng RAM user/role hoặc group | Quản trị RAM |
| RAM Deny quá rộng | Thu hẹp Action/Resource/Condition Deny có phê duyệt | Security/RAM owner |
| Control Policy | Sửa guardrail tại đúng folder/member, có đánh giá tác động nhánh con | Quản trị Resource Directory |
| STS session policy | Chỉnh JSON của phiên do pipeline phát hành | Chủ pipeline / chủ role |
| Role trust | Bổ sung đúng principal tin cậy và giới hạn assume | Chủ role + security |
| OSS bucket policy / ACL | Chỉnh rule phạm vi bucket/object, giữ private theo mặc định | Chủ dữ liệu / OSS admin |
| Credentials hết hạn | Refresh token, sửa credential provider | Chủ workload |

### Giai đoạn 4 — Kiểm thử và ghi nhận

1. Kiểm thử lại **request đúng nghiệp vụ** với cùng principal và context đã được cho phép.
2. Kiểm tra một request **ngoài phạm vi cần cấp** vẫn bị Deny.
3. Theo dõi ActionTrail, log ứng dụng, số lỗi 403 và metric chức năng liên quan trong cửa sổ rollout.
4. Ghi thay đổi policy dưới dạng diff và ai phê duyệt; nếu có regression, rollback **policy cụ thể** đã thay đổi.
5. Khi đã khôi phục, cập nhật tài liệu quyền và template IaC để tránh lỗi tái diễn.

**Không nên sửa nhanh bằng cách cấp Aliyun*FullAccess cho toàn bộ role, dùng account root trong ứng dụng, tắt Control Policy hoặc mở bucket công khai.** Những cách đó mở rộng quyền ngoài phạm vi sự cố và gây khó khăn cho kiểm toán.

## 15. Những nhầm lẫn thường gặp

| Nhận định sai | Vì sao sai | Thao tác đúng |
| --- | --- | --- |
| “Đã có một Allow nên chắc chắn được phép” | Deny, session policy và guardrail có thể chặn | Kiểm tra tất cả lớp áp dụng |
| “Deny implicit cần tìm câu lệnh Deny” | Implicit deny nghĩa là thiếu Allow phù hợp | Tìm Action, Resource, Condition không được Allow |
| “CLI lỗi thì cấp quyền cho user đang đăng nhập console” | CLI có thể dùng profile/role khác | Xác minh caller của CLI bằng STS |
| “Role có quyền nên token STS cũng có hết” | Session policy có thể thu hẹp quyền | So sánh role policy với session policy |
| “Đã trust role thì tự gọi được tài nguyên” | Trust chỉ liên quan AssumeRole | Kiểm tra role permissions sau khi assume |
| “403 OSS chỉ do RAM” | Bucket policy, ACL, endpoint, Referer có thể chặn | Đọc mã lỗi OSS và lớp bảo vệ thực tế |
| “Bật FullAccess sửa được mọi thứ” | Control Policy hoặc explicit Deny vẫn thắng | Sửa đúng nguồn gây deny |
| “Xóa tất cả Deny để debug” | Dễ làm mất bảo vệ tổ chức | Thử đúng phạm vi, review và rollback |
| “Permission Diagnosis là simulator” | Công cụ hậu kiểm cần request từ chối trước đó | Thu RequestId/diagnostic message |
| “RequestId đủ để gửi công khai” | Log/diagnostic có thể gắn thông tin nội bộ | Chia sẻ qua kênh hỗ trợ được duyệt |
| “Nếu vẫn lỗi, cứ thêm thêm action” | Có thể lỗi xác thực, quota, Region hoặc API không hỗ trợ RAM | Chốt nguyên nhân bằng error code và policy |

## 16. Thực hành: phân tích ba lỗi AccessDenied

Một tổ chức bán hàng triển khai **shop-dev** và **shop-prod**. Frontend đưa ảnh lên OSS; backend dùng ECS/ACK kết nối RDS. CI/CD dùng STS AssumeRole vào production. Tất cả member được quản lý trong Resource Directory.

### Bài A — RAM Allow nhưng ECS vẫn từ chối

Dữ kiện giả định:

~~~json
{
  "caller": "acs:ram::1234567890123456:role/app-operator",
  "action": "ecs:DeleteInstance",
  "resource": "acs:ecs:ap-southeast-1:1234567890123456:instance/i-example",
  "ram": "Allow ecs:*",
  "controlPolicy": "Deny ecs:DeleteInstance"
}
~~~

**Yêu cầu:** (1) Chỉ ra loại deny; (2) giải thích tại sao RAM Allow không đủ; (3) đề xuất cách vận hành khi cần xóa ECS hợp lệ; (4) chỉ ra ai có quyền chỉnh policy và cách kiểm thử không làm mất tài nguyên thật.

**Hướng phân tích:** explicit deny từ Control Policy thắng RAM Allow. Cần thực hiện quy trình phê duyệt thay đổi guardrail hoặc dùng workflow được tổ chức cho phép, không thêm FullAccess vào role.

### Bài B — STS có GetObject nhưng upload thất bại

Dữ kiện giả định: RAM role cho **oss:GetObject** và **oss:PutObject** trong bucket **shop-assets-demo**. Session policy của CI/CD chỉ cho **oss:GetObject** trên cùng prefix. Request **oss:PutObject** trả AccessDenied.

**Yêu cầu:** xác định lớp policy chặn, viết session policy bổ sung quyền cho upload vào prefix **releases/** nhưng vẫn không cấp quyền xóa object.

Một đáp án tối thiểu có thể là:

~~~json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": "oss:GetObject",
      "Resource": "acs:oss:*:*:shop-assets-demo/*"
    },
    {
      "Effect": "Allow",
      "Action": "oss:PutObject",
      "Resource": "acs:oss:*:*:shop-assets-demo/releases/*"
    }
  ]
}
~~~

Policy này chỉ **thu hẹp hoặc giữ trong quyền role gốc**; nếu role không có PutObject phù hợp thì việc bổ sung vào session không cấp thêm quyền. Ngoài ra, bucket policy hoặc các lớp kiểm soát OSS có thể tiếp tục giới hạn upload.

### Bài C — AssumeRole bị từ chối

Dữ kiện giả định: pipeline gọi **sts:AssumeRole** tới role trong shop-prod. Caller có RAM Allow **sts:AssumeRole**, nhưng trust policy của role chỉ tin cậy một principal khác.

**Yêu cầu:** xác định vì sao chưa thể kiểm tra được quyền ECS/OSS của role; chỉnh trust theo principal cần dùng và ghi bằng chứng của caller. Sau khi assume thành công, còn những lớp nào cần kiểm tra trước khi gọi ECS?

**Hướng phân tích:** cần cả Allow của caller và trust policy đích. Sau khi nhận STS, xem Control Policy của shop-prod, RAM role permissions, session policy và policy/điều kiện theo tài nguyên.

### Tiêu chí hoàn thành bài thực hành

Một báo cáo đạt yêu cầu phải ghi đầy đủ **Principal – Action – Resource – Context – PolicyType – Deny reason – Fix – Verification**. Bản sửa phải có phạm vi nhỏ nhất, nêu rõ chủ sở hữu policy và chứng minh nghiệp vụ hợp lệ hoạt động trong khi request ngoài phạm vi vẫn bị chặn.

## 17. Checklist xử lý nhanh trong production

- [ ] Có RequestId, API/Code/Message và thời gian xảy ra lỗi.
- [ ] Xác nhận đúng account và caller bằng chứng cứ độc lập.
- [ ] Phân loại xác thực và phân quyền; token, profile, endpoint đều hợp lệ.
- [ ] Xác định AuthAction và Resource ARN theo API thực tế.
- [ ] Kiểm tra Condition: IP, MFA, thời gian, resource group, session và context sản phẩm.
- [ ] Đọc PolicyType/NoPermissionType hoặc kết quả Permission Diagnosis, nếu hỗ trợ.
- [ ] Tìm explicit Deny trước, rồi kiểm tra Allow thiếu/sai phạm vi.
- [ ] Kiểm tra Role trust, session policy, Control Policy, RAM policy và resource policy đúng trường hợp.
- [ ] Sửa đúng nơi với phạm vi tối thiểu, có review và kế hoạch rollback.
- [ ] Test lại hành động hợp lệ và hành động bị cấm; ghi log và cập nhật tài liệu.

## 18. Tài liệu tham khảo chính thức

Những nguồn sau mô tả cơ chế tính quyền và cách chẩn đoán; khi áp dụng vào tài khoản thật, đối chiếu phiên bản API, tính năng Region và tài liệu authorization của **đúng sản phẩm**:

1. [Resource Access Management – Troubleshoot access denied errors](https://www.alibabacloud.com/help/en/ram/support/how-to-troubleshoot-an-access-denied-error): mã lỗi, các trường **AccessDeniedDetail**, implicit/explicit deny và Permission Diagnosis.
2. [Resource Access Management – How RAM evaluates policies](https://www.alibabacloud.com/help/en/ram/policy-evaluation-process): thứ tự đánh giá Control Policy, session policy, identity/resource policy.
3. [RAM – Policy evaluation process of assuming a RAM role](https://www.alibabacloud.com/help/en/ram/policy-evaluation-process-of-assuming-a-ram-role): hai bên kiểm tra quyền khi AssumeRole.
4. [RAM – Assume a RAM role](https://www.alibabacloud.com/help/en/ram/user-guide/assume-a-ram-role): role, STS, session policy, quyền caller.
5. [RAM – FAQ about RAM roles and STS tokens](https://www.alibabacloud.com/help/en/ram/support/faq-about-ram-roles-and-sts-tokens): xử lý lỗi AssumeRole và hiệu lực token.
6. [RAM – GetCallerIdentity](https://www.alibabacloud.com/help/en/ram/developer-reference/api-sts-2015-04-01-getcalleridentity): xác định caller hiện tại.
7. [RAM – DecodeDiagnosticMessage](https://www.alibabacloud.com/help/en/ram/developer-reference/api-ram-2015-05-01-decodediagnosticmessage): giải mã thông tin chẩn đoán khi có quyền.
8. [RAM – Policy structure and syntax](https://www.alibabacloud.com/help/en/ram/policy-structure-and-syntax): phiên bản JSON, Effect, Action, Resource, Condition.
9. [Resource Directory – Overview of Control Policy](https://www.alibabacloud.com/help/en/resource-management/resource-directory/user-guide/control-policy-overview): phạm vi member/folder và guardrail.
10. [OSS – HTTP 403 errors](https://www.alibabacloud.com/help/en/oss/user-guide/http-403-error-code): lớp từ chối ở OSS.
11. [OSS – RAM policy authorization](https://www.alibabacloud.com/help/en/oss/user-guide/ram-policy/): ARN, RAM Deny và Bucket Policy.
12. [OpenAPI – Get RequestId and troubleshoot errors](https://www.alibabacloud.com/help/en/openapi/support/how-to-get-requestid): dùng RequestId trong công cụ chẩn đoán.

**Ghi nhớ:** để giải quyết AccessDenied một cách an toàn, bắt đầu từ **request cụ thể** và xác định **lớp nào chặn**. Chỉ khi biết chính xác principal, action, resource và context, nhóm vận hành mới nên chỉnh policy. Kết quả thành công cần được chứng minh bằng cả quyền vừa sửa và những giới hạn vẫn được giữ.
