# RAM role cho ECS và danh tính workload trên ACK

Một ứng dụng chạy trên Alibaba Cloud thường cần gọi API của dịch vụ khác: backend trên **Elastic Compute Service (ECS)** đọc tệp cấu hình từ **Object Storage Service (OSS)**, tác vụ nền truy vấn thông tin tài nguyên, hoặc một **Pod trong Container Service for Kubernetes (ACK)** ghi kết quả vào bucket riêng. Nếu đặt AccessKey lâu dài trong mã nguồn, biến môi trường hay Kubernetes Secret, việc rò rỉ khóa có thể khiến kẻ khác sử dụng quyền của ứng dụng cho đến khi khóa bị thu hồi.

**RAM role** và **Security Token Service (STS)** giải quyết nhu cầu danh tính của workload bằng cách cấp thông tin xác thực **tạm thời, có phạm vi quyền được kiểm soát**. Trên ECS, workload thường kế thừa danh tính từ *instance RAM role* gắn với máy. Trên ACK, **RAM Roles for Service Accounts (RRSA)** cho phép một Pod dùng **Kubernetes ServiceAccount** và **OIDC** để nhận RAM role riêng, tách quyền của Pod khỏi quyền của node.

Bài học thuộc chương **Danh tính và phân quyền RAM** của module **CLOUD_PROVIDERS_ALIBABA**, nơi người học xây dựng và vận hành ứng dụng Alibaba Cloud từ account/RAM, VPC, ECS, OSS và cơ sở dữ liệu đến container, serverless, giám sát và kiểm soát chi phí. Trọng tâm thực hành là thiết kế danh tính cho hai workload đọc một vùng dữ liệu OSS với **quyền tối thiểu**, có thể kiểm tra và truy vết.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **RAM user**, **RAM role**, **trust policy**, **permission policy**, **STS session** và **Kubernetes ServiceAccount**.
2. Tạo RAM role mà ECS được tin cậy để sử dụng, gắn role vào instance và cấu hình SDK/CLI dùng thông tin xác thực tạm thời.
3. Giải thích vì sao role của ECS node không đáp ứng yêu cầu cách ly danh tính giữa nhiều Pod trên ACK.
4. Thiết kế **RRSA** bằng OIDC provider của cluster, RAM role, điều kiện `oidc:sub`, ServiceAccount và webhook (hoặc token projection thủ công).
5. Xác minh danh tính thực đang gọi API, kiểm thử cả quyền được phép và quyền bị từ chối; chẩn đoán lỗi IAM/RRSA phổ biến.
6. Vận dụng nguyên tắc least privilege, giảm nguy cơ lộ metadata/STS token, kiểm toán bằng ActionTrail và đánh giá ảnh hưởng vận hành.

## 2. RAM role, STS và các ranh giới quyền

### 2.1. RAM user khác RAM role

**Resource Access Management (RAM)** quản lý danh tính và quyền truy cập tài nguyên trên Alibaba Cloud. Một RAM user có thể có thông tin đăng nhập lâu dài hoặc AccessKey để truy cập API theo quyền được cấp. Một **RAM role** không có mật khẩu hoặc AccessKey lâu dài gắn cố định; khi một chủ thể **được tin cậy** đảm nhận role, STS cấp thông tin xác thực tạm thời.

| Thành phần | Vai trò | Ví dụ |
|---|---|---|
| **RAM user** | Danh tính người dùng/chương trình, có thể sở hữu credentials lâu dài | Người vận hành tài nguyên lab |
| **RAM role** | Danh tính quyền hạn được chủ thể đáng tin cậy đảm nhận | `ecs-oss-read-role`, `ack-orders-oss-role` |
| **Trust policy** | Quyết định *ai hoặc thực thể nào được assume role*, kèm điều kiện | Chỉ ECS service, hoặc OIDC token của ServiceAccount xác định |
| **Permission policy** | Quyết định *role được phép thực hiện hành động nào lên tài nguyên nào* | `oss:GetObject` trong một tiền tố object |
| **STS temporary credentials** | AccessKey ID, AccessKey Secret và SecurityToken tạm thời, có hạn sử dụng | Phiên API của ứng dụng |
| **ARN** | Định danh tài nguyên Alibaba Cloud | `acs:ram::1234567890123456:role/ack-orders-oss-role` |

Một request thành công cần **cả hai tầng điều kiện**: workload thực sự được phép assume role, **và** role có quyền gọi API trên tài nguyên đích (cộng với mọi giới hạn hiệu lực khác như bucket policy, explicit deny và điều kiện truy cập).

**Hai policy phục vụ hai câu hỏi khác nhau:**

- **Trust policy:** “ECS service hoặc ServiceAccount nào được nhận role này?”
- **Permission policy:** “Sau khi nhận role, ứng dụng được phép làm gì?”

Không sửa trust policy thành quyền wildcard để “chữa” lỗi gọi OSS, và cũng không tăng quyền OSS để giải quyết lỗi `AssumeRoleWithOIDC`. Hai lỗi nằm ở các lớp khác nhau.

### 2.2. Luồng thông tin xác thực tạm thời

~~~mermaid
flowchart LR
    A["Workload trên ECS / ACK"] --> B["Cơ chế nhận danh tính của môi trường"]
    B --> C["RAM trust policy / STS"]
    C --> D["Credentials STS tạm thời"]
    D --> E["SDK / CLI ký yêu cầu OpenAPI"]
    E --> F{"Kiểm tra permission"}
    F -->|Được phép| G["OSS / ECS / RDS ..."]
    F -->|Bị từ chối| H["AccessDenied"]
~~~

Thông tin xác thực tạm thời vẫn là **bí mật** trong thời hạn còn hiệu lực. Không được đưa chúng vào log, mã nguồn, báo lỗi trả cho client, chat hay repository. Điểm an toàn quan trọng là **workload có thể tự lấy và làm mới credentials**, thay vì con người phải lưu trữ hoặc xoay vòng một AccessKey lâu dài.

### 2.3. Workload identity khác quyền vào Kubernetes API

Một Kubernetes ServiceAccount đại diện cho danh tính của tiến trình Pod **bên trong cluster**. Quyền đọc/ghi Pod, Secret hoặc Deployment trên Kubernetes API được kiểm soát qua **Kubernetes RBAC**. RRSA dùng token của ServiceAccount làm bằng chứng để **federate sang RAM role**, nơi quyền truy cập API Alibaba Cloud được RAM quyết định.

| Câu hỏi | Lớp quyết định |
|---|---|
| Pod có được gọi Kubernetes API để liệt kê Secret không? | Kubernetes RBAC |
| Pod có được assume một RAM role không? | OIDC provider + RAM trust policy |
| Sau khi assume role, Pod có đọc được `oss://app-data/readonly/report.json` không? | RAM permission policy và chính sách OSS liên quan |
| Kỹ sư có được tạo hoặc cập nhật cluster ACK không? | RAM cho API quản lý ACK, cùng các quyền Kubernetes cần thiết |

Không đồng nhất “ServiceAccount có ClusterRole” với “ServiceAccount có quyền OSS”. Hai loại quyền thuộc các hệ thống khác nhau và cần được cấp riêng.

## 3. ECS instance RAM role: danh tính của ứng dụng trên máy chủ

### 3.1. Cơ chế vận hành

Một **instance RAM role** là role mà **dịch vụ ECS** được trust để cấp cho một instance. Khi ứng dụng trên ECS cần gọi API Alibaba Cloud, thư viện Credentials có thể truy cập **Instance Metadata Service (IMDS)** của máy để lấy credentials STS cho role được gắn, rồi dùng chúng ký yêu cầu API.

~~~mermaid
sequenceDiagram
    participant App as Ứng dụng trên ECS
    participant SDK as SDK/Credentials
    participant IMDS as ECS IMDS
    participant API as OSS OpenAPI
    App->>SDK: Đọc object
    SDK->>IMDS: Yêu cầu credentials cho instance role
    IMDS-->>SDK: STS credentials tạm thời
    SDK->>API: GetObject (yêu cầu đã ký)
    API-->>App: Dữ liệu hoặc lỗi quyền
    Note over SDK,IMDS: SDK có thể tự làm mới khi credentials gần hết hạn
~~~

**Giới hạn cần thiết kế trước:** một ECS instance chỉ gắn được **một instance RAM role** tại một thời điểm. Nếu nhiều tiến trình trên cùng máy cần quyền khác nhau, chúng có thể vô tình dùng chung phạm vi quyền của instance. Vì vậy nên tách ứng dụng có ranh giới tin cậy khác nhau thành các instance hoặc môi trường thực thi phù hợp, và tránh gộp quyền quá rộng chỉ để “chạy được”.

### 3.2. Thiết kế trust policy dành cho ECS

Trong RAM Console, tạo role với **Trusted Entity / Principal Type = Cloud Service** và chọn **ECS**. Trust policy tương đương có cấu trúc:

~~~json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Principal": {
        "Service": ["ecs.aliyuncs.com"]
      },
      "Action": "sts:AssumeRole"
    }
  ]
}
~~~

Điều này **cho phép dịch vụ ECS assume role**. Nó **không tự cấp quyền truy cập OSS**. Một permission policy riêng cần được gắn với role, ví dụ chính sách chỉ đọc object cụ thể ở mục kế tiếp.

### 3.3. Permission policy tối thiểu cho ví dụ OSS

Giả sử workload chỉ được tải tệp từ prefix `readonly/` của bucket `app-data-example`; chính sách minh họa là:

~~~json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": ["oss:GetObject"],
      "Resource": [
        "acs:oss:*:*:app-data-example/readonly/*"
      ]
    }
  ]
}
~~~

Chính sách này không cho phép ứng dụng xóa object, ghi object mới hoặc tự liệt kê toàn bộ bucket. Nếu ứng dụng cần gọi API khác như liệt kê object, phải đánh giá và cấp quyền chính xác cho API đó. `app-data-example` là **tên giả lập**; cần thay bằng bucket thật do môi trường lab quản lý và đối chiếu mẫu Resource ARN trong tài liệu quyền OSS hiện hành.

**Đọc theo prefix** có thể giúp giảm phạm vi rủi ro: ứng dụng xử lý báo cáo chỉ nhận quyền vào `readonly/*`, không truy cập `private/*`. Với các dịch vụ khác như RDS, quyền IAM dành cho **OpenAPI quản trị** không tự động thay thế tài khoản người dùng và quyền SQL của cơ sở dữ liệu.

### 3.4. Các bước thực hiện bằng Console

1. Chuẩn bị một ECS instance trong account/region lab đã được cấp phép, ví dụ Singapore (`ap-southeast-1`). Dùng tài nguyên hiện có nếu có thể để tránh tạo phí mới.
2. Trong **RAM → Identities → Roles**, tạo role có principal là ECS và đặt tên dễ hiểu: `ecs-oss-read-role`.
3. Tạo hoặc sử dụng permission policy giới hạn đúng hành động `oss:GetObject` và bucket/prefix yêu cầu.
4. Gắn **permission policy** vào role; kiểm tra role đang trust `ecs.aliyuncs.com`.
5. Mở **ECS → Instances**, chọn đúng region, chọn instance và dùng **Instance Settings → Attach/Detach RAM Role** (tên menu có thể thay đổi theo Console).
6. Chọn `ecs-oss-read-role`; xác nhận. Đảm bảo người thao tác có quyền quản lý/attach role và **`ram:PassRole`** theo tài liệu.
7. Kiểm tra ứng dụng có thể lấy credentials và gọi một API **chỉ đọc**. Kiểm tra đồng thời một thao tác nằm **ngoài** quyền cho phép phải bị từ chối.

**Lưu ý:** quyền của người **gắn role vào ECS** và quyền mà **workload nhận được sau khi gắn role** là hai tập quyền khác nhau. Không gán `ram:PassRole` hoặc quyền tạo role tràn lan cho ứng dụng chỉ cần đọc OSS.

### 3.5. Dùng Alibaba Cloud CLI ngay trên ECS

Với Alibaba Cloud CLI **3.3.0 trở lên** chạy trên ECS có gắn role, có thể cấu hình profile dùng cơ chế `EcsRamRole`:

~~~bash
# Chạy trên ECS, không phải laptop ở ngoài ECS
aliyun version
aliyun configure --mode EcsRamRole --profile EcsOssRead

# Nhập tên role đã gắn và region theo lời nhắc.
# Kiểm tra danh tính đang được sử dụng
aliyun sts get-caller-identity
~~~

Kết quả dự kiến có `IdentityType` biểu thị assumed role và `Arn` chứa phần `assumed-role/ecs-oss-read-role/...`. Tên role, region và profile phải khớp với môi trường. `sts get-caller-identity` là thao tác hữu ích để xác nhận **danh tính**, nhưng không chứng minh role có toàn bộ quyền cần thiết: vẫn phải kiểm thử API OSS tương ứng.

**Không dùng `EcsRamRole` trên máy cá nhân** rồi kỳ vọng tìm được metadata của ECS. Cơ chế này phải chạy trong môi trường instance hỗ trợ IMDS.

### 3.6. Tích hợp SDK để tự động làm mới credentials

Ví dụ Python dùng thư viện Credentials chính thức, cấu hình **tường minh** loại credentials của ECS. Đây là đoạn minh họa tạo credential client; để gọi OSS, sử dụng client OSS tương ứng với cùng credential provider.

~~~bash
python -m pip install alibabacloud_credentials
~~~

~~~python
from alibabacloud_credentials.client import Client as CredentialsClient
from alibabacloud_credentials.models import Config as CredentialConfig

credentials = CredentialsClient(
    CredentialConfig(
        type="ecs_ram_role",
        role_name="ecs-oss-read-role",
        disable_imds_v1=True,
    )
)

# Truyền "credentials" vào cấu hình client OpenAPI của dịch vụ.
# Không in credentials.get_credential() ra console/log.
~~~

`disable_imds_v1=True` yêu cầu thư viện sử dụng chế độ metadata có token (security hardening) thay vì hạ cấp về IMDS không token. Cần dùng phiên bản thư viện hỗ trợ chế độ này, và kiểm tra tương thích với cấu hình metadata hiện tại của ECS.

SDK phù hợp thường tự làm mới phiên credentials. Ứng dụng lâu dài cần kiểm thử behavior khi hết hạn token, có độ trễ STS/IMDS, khởi động lại hoặc khi role/policy thay đổi.

## 4. Bảo vệ ECS metadata và giới hạn của instance identity

Metadata endpoint của ECS có địa chỉ nội bộ `100.100.100.200`. Endpoint cung cấp thông tin instance và, với role được gắn, có thể cấp STS credentials. Nó chỉ dành cho tiến trình trong môi trường instance có quyền truy cập. Không mở endpoint này cho người dùng ứng dụng hoặc proxy qua một API công khai.

**SSRF (Server-Side Request Forgery)** là một rủi ro nổi bật: nếu ứng dụng nhận URL do khách gửi rồi tự truy vấn URL đó, kẻ tấn công có thể tìm cách hướng ứng dụng tới metadata endpoint, từ đó làm lộ thông tin xác thực.

Alibaba Cloud hỗ trợ **security hardening mode của IMDS**: client trước tiên nhận một token metadata bằng yêu cầu PUT, sau đó dùng token đó trong các yêu cầu GET. Khi cấu hình phù hợp, chỉ hỗ trợ phương thức này nhằm giảm rủi ro truy cập metadata trái phép.

Các kiểm soát cần phối hợp:

- Bật chế độ metadata **security hardening** và yêu cầu client/SDK không fallback về IMDS kiểu cũ, sau khi đã xác minh tương thích.
- Không cho ứng dụng tự do gọi URL nội bộ do người dùng bên ngoài đưa vào; giới hạn HTTP egress và kiểm tra đầu vào.
- Không log hoặc dump response chứa `AccessKeySecret` hay `SecurityToken`. Ngay cả STS credentials tạm thời cũng có thể bị lạm dụng trước khi hết hạn.
- Giới hạn quyền của instance role; cân nhắc tách ứng dụng quan trọng sang instance/Pod có danh tính riêng.
- Dùng ActionTrail kiểm tra API gọi bằng assumed role và định kỳ rà soát quyền, nguồn truy cập và thay đổi role.

Có thể kiểm tra metadata bằng các lệnh từ tài liệu ECS, nhưng **không in STS credential response ra log bài tập, màn hình chia sẻ hoặc pipeline**. Trong thực hành, ưu tiên kiểm tra danh tính qua `GetCallerIdentity` và kết quả API read-only.

## 5. Vì sao ACK cần danh tính ở cấp Pod?

Một node ACK triển khai bằng ECS cũng có thể có instance RAM role. Nếu các Pod chỉ dựa vào credentials metadata của node, nhiều Pod chia sẻ cùng quyền của node: một dịch vụ đọc dữ liệu public có thể nhận quyền quản lý OSS hoặc ECS vốn được cấp cho tiến trình khác.

Ví dụ cluster có ba workload:

| Workload | Nhu cầu | Quyền cloud hợp lý |
|---|---|---|
| `orders-api` | Đọc cấu hình cho đơn hàng | `oss:GetObject` trên `app-config/orders/*` |
| `invoice-worker` | Ghi hóa đơn | `oss:PutObject` trên `billing/invoices/*` |
| `metrics-agent` | Gửi/đọc dữ liệu giám sát | Quyền chuyên biệt cho dịch vụ quan sát được dùng |

Gắn mọi quyền trên vào một **node role** rồi để cả ba Pod sử dụng khiến phạm vi lộ quyền tăng lên. Cách phù hợp trong ACK là **RRSA**: dùng ServiceAccount gắn riêng với workload, liên kết đến RAM role có permission policy tương ứng.

### Ba khái niệm dễ lẫn

1. **ECS instance RAM role**: danh tính của **máy/node** qua IMDS.
2. **Kubernetes ServiceAccount**: danh tính của **Pod đối với cluster Kubernetes**.
3. **RRSA-linked RAM role**: danh tính **Alibaba Cloud OpenAPI của Pod**, được cấp thông qua OIDC federation và STS.

Một Pod có thể có cả token Kubernetes dành cho API server và OIDC token riêng để gọi STS. **Audience**, **issuer** và **subject** của token OIDC phải phù hợp trust policy. Token dùng cho Kubernetes API không mặc nhiên là token phù hợp cho STS.

## 6. RRSA trên ACK: luồng OIDC federation

**RAM Roles for Service Accounts (RRSA)** hỗ trợ mô hình Workload Identity trên ACK. Theo hướng dẫn ACK cập nhật tháng 10/2026, RRSA dành cho các dòng cluster ACK được hỗ trợ và yêu cầu phiên bản Kubernetes phù hợp (tài liệu hiện nêu **1.22+** cho các loại cluster liệt kê). Khi bật RRSA, ACK cấu hình OIDC issuer cho cluster và RAM OIDC identity provider tương ứng, thường có tên `ack-rrsa-<cluster-id>`.

~~~mermaid
sequenceDiagram
    participant Pod as Pod orders-api
    participant SA as ServiceAccount orders-sa
    participant OIDC as ACK OIDC issuer
    participant STS as Alibaba Cloud STS
    participant RAM as RAM role / trust policy
    participant OSS as OSS API
    Pod->>SA: Chạy với serviceAccountName
    SA->>OIDC: Projected OIDC token
    OIDC-->>Pod: Token (iss, aud, sub)
    Pod->>STS: AssumeRoleWithOIDC + token
    STS->>RAM: Kiểm tra OIDC trust conditions
    RAM-->>STS: Cho phép nếu subject/audience khớp
    STS-->>Pod: STS credentials của RAM role
    Pod->>OSS: GetObject bằng STS credentials
    OSS-->>Pod: Data hoặc AccessDenied
~~~

Điểm khác biệt với ECS: Pod **không cần dùng metadata credentials của node** để truy cập OSS. SDK trong Pod có thể dùng OIDC provider và token được mount vào container để thực hiện `AssumeRoleWithOIDC`. RAM role được liên kết với **namespace + ServiceAccount cụ thể** nên tách quyền giữa các nhóm ứng dụng.

Với RRSA, **trust policy của RAM role dành cho OIDC**, không phải trust principal `ecs.aliyuncs.com`. Việc chuyển workload từ ECS sang ACK thường yêu cầu thay đổi cơ chế nhận credentials cho phù hợp môi trường.

## 7. Cấu hình RRSA cho một ứng dụng trên ACK

**Kịch bản xuyên suốt:** trong ACK cluster hiện có, Pod `orders-api` thuộc namespace `app-prod` cần đọc object từ prefix `readonly/orders/` trên OSS. Nhóm quản trị có quyền phù hợp với ACK, RAM và quyền quản lý bucket. Các tên dưới đây chỉ là ví dụ; thay bằng account/cluster/bucket thật của lab.

### Bước 1 — Bật RRSA ở cluster

Từ **ACK Console → Clusters → cluster cần sử dụng → Cluster Information → Security and Auditing**, bật **RRSA OIDC** nếu chưa bật. Tên menu có thể khác theo phiên bản Console. Ghi lại **OIDC issuer URL** và **ARN của OIDC provider** đã được ACK thiết lập trong RAM.

Bật trên cluster đang chạy là một **thay đổi cấu hình cluster**; kiểm tra tương thích và thực hiện theo quy trình thay đổi của tổ chức. Các cluster mới được tạo có thể cung cấp lựa chọn RRSA trong bước cấu hình nâng cao.

### Bước 2 — Tạo RAM role cho OIDC provider

Tạo role ví dụ `ack-orders-oss-role` trong RAM với loại chủ thể tin cậy **Identity Provider → OIDC** và chọn provider gắn với cluster ACK.

Role cần trust chính xác **ServiceAccount trong namespace được chỉ định**. Một mẫu **trust policy** có cấu trúc sau:

~~~json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": "sts:AssumeRole",
      "Principal": {
        "Federated": [
          "<oidc-provider-arn>"
        ]
      },
      "Condition": {
        "StringEquals": {
          "oidc:iss": "<oidc-issuer-url>",
          "oidc:aud": "sts.aliyuncs.com",
          "oidc:sub": "system:serviceaccount:app-prod:orders-sa"
        }
      }
    }
  ]
}
~~~

Thay `<oidc-provider-arn>` và `<oidc-issuer-url>` bằng giá trị đúng từ ACK/RAM Console, giữ nguyên định dạng được tài liệu dịch vụ yêu cầu.

Trong biểu thức `system:serviceaccount:app-prod:orders-sa`:

- `app-prod` là namespace Kubernetes.
- `orders-sa` là ServiceAccount được Pod sử dụng.
- `oidc:aud` chỉ audience `sts.aliyuncs.com`.
- `oidc:iss` phải khớp issuer của cluster.

Mặc dù Pod gọi API **`AssumeRoleWithOIDC`**, ví dụ trust statement do Alibaba Cloud hướng dẫn dùng action **`sts:AssumeRole`**. Không tự đổi tên action theo suy đoán; cần bám đúng mẫu trust policy của dịch vụ.

Nếu trust policy thiếu điều kiện `oidc:sub` hoặc dùng điều kiện quá rộng, các ServiceAccount không mong muốn trong cluster có thể có cơ hội assume role. Vì vậy cần ràng buộc subject theo từng namespace và ServiceAccount thật sự dùng role.

### Bước 3 — Gắn permission policy tối thiểu vào role

Gắn policy giới hạn `oss:GetObject` cho prefix OSS của ứng dụng:

~~~json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": ["oss:GetObject"],
      "Resource": [
        "acs:oss:*:*:app-data-example/readonly/orders/*"
      ]
    }
  ]
}
~~~

**Trust policy** vừa cho `orders-sa` nhận role; **permission policy** cho role quyền đọc một nhóm object. Khi kiểm thử, nên có ít nhất một object **được phép** và một object **ngoài phạm vi**. Nếu bucket có policy explicit deny hoặc yêu cầu điều kiện bổ sung, lời gọi vẫn có thể bị từ chối dù RAM permission policy chứa Allow.

### Bước 4 — Tạo ServiceAccount và Pod dùng cùng danh tính

Để dùng cơ chế tiêm cấu hình tự động, cài add-on **`ack-pod-identity-webhook`** trong ACK theo hướng dẫn chính thức. Webhook dựa trên label ở namespace và annotation trên ServiceAccount để tiêm các biến môi trường/mount cần thiết vào Pod.

Ví dụ manifest **dùng để kiểm tra cấu hình injection**, không cần gọi dịch vụ OSS hay in credentials:

~~~yaml
apiVersion: v1
kind: Namespace
metadata:
  name: app-prod
  labels:
    pod-identity.alibabacloud.com/injection: "on"
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: orders-sa
  namespace: app-prod
  annotations:
    pod-identity.alibabacloud.com/role-name: ack-orders-oss-role
---
apiVersion: v1
kind: Pod
metadata:
  name: orders-identity-demo
  namespace: app-prod
spec:
  serviceAccountName: orders-sa
  containers:
    - name: identity-demo
      image: busybox:1.36
      command: ["sh", "-c", "sleep 3600"]
  restartPolicy: Never
~~~

Với môi trường ACK được quản lý và quyền lab phù hợp, lưu manifest thành `rrsa-demo.yaml` và chạy:

~~~bash
kubectl apply -f rrsa-demo.yaml

# Xem Pod có được gắn đúng ServiceAccount không
kubectl -n app-prod get pod orders-identity-demo -o yaml

# Kiểm tra ServiceAccount annotation
kubectl -n app-prod get serviceaccount orders-sa -o yaml
~~~

Sau khi webhook hoạt động, Pod spec thường có các biến như `ALIBABA_CLOUD_ROLE_ARN`, `ALIBABA_CLOUD_OIDC_PROVIDER_ARN` và `ALIBABA_CLOUD_OIDC_TOKEN_FILE`, cùng một **projected OIDC token volume** tương ứng. ACK có thể thêm các biến cấu hình STS endpoint/region khác theo phiên bản.

**Không dùng thao tác `kubectl describe` hoặc `kubectl exec` để đọc và in nội dung token ra chat/log.** Chỉ kiểm tra sự hiện diện của mount/biến (không in giá trị bí mật), trạng thái Pod và kết quả API đọc.

Trong thực tế, `serviceAccountName` cần được gắn trên **Deployment/Job/CronJob template** của workload, thay vì sử dụng `default` ServiceAccount cho mọi ứng dụng. Nếu không dùng webhook, có thể cấu hình **serviceAccountToken projection** và các biến OIDC theo hướng dẫn thủ công của ACK; thao tác đó yêu cầu kiểm tra đúng audience, mount path và quyền truy cập file trong container.

### Bước 5 — SDK trong Pod dùng OIDC role thay cho AccessKey

Thư viện Alibaba Cloud Credentials hỗ trợ loại `oidc_role_arn`, có thể lấy cấu hình từ các biến môi trường mà webhook đưa vào Pod. Ví dụ Python tạo provider:

~~~python
import os
from alibabacloud_credentials.client import Client as CredentialsClient
from alibabacloud_credentials.models import Config as CredentialConfig

credentials = CredentialsClient(
    CredentialConfig(
        type="oidc_role_arn",
        role_arn=os.environ["ALIBABA_CLOUD_ROLE_ARN"],
        oidc_provider_arn=os.environ["ALIBABA_CLOUD_OIDC_PROVIDER_ARN"],
        oidc_token_file_path=os.environ["ALIBABA_CLOUD_OIDC_TOKEN_FILE"],
        role_session_name="orders-api",
    )
)

# Cấp "credentials" cho Alibaba Cloud SDK/OSS client của ứng dụng.
# SDK dùng token được mount để AssumeRoleWithOIDC và tự làm mới STS token.
~~~

Trong image ứng dụng cần cài đúng phiên bản SDK/credentials tương ứng. Không nhúng AccessKey vào container image, ConfigMap, Secret hoặc manifest để “dự phòng” nếu RRSA bị lỗi; hãy sửa luồng OIDC thực tế.

**Vòng đời token:** OIDC ServiceAccount token có hạn và được kubelet/ACK quản lý việc làm mới. Credentials provider cần đọc token từ file khi thực hiện xác thực mới và tự quản lý làm mới STS credentials. Không đọc token một lần rồi cache vĩnh viễn trong ứng dụng.

## 8. Đối chiếu ECS role và ACK RRSA

| Tiêu chí | ECS instance RAM role | ACK RRSA |
|---|---|---|
| Đơn vị gắn danh tính | ECS instance | Kubernetes ServiceAccount được Pod sử dụng |
| Chủ thể được trust | Cloud Service `ecs.aliyuncs.com` | RAM OIDC provider của cluster, với điều kiện `iss/aud/sub` |
| Đường lấy credentials | ECS IMDS, sau đó STS credentials của role | Projected OIDC token → `AssumeRoleWithOIDC` → STS credentials |
| Tầng phân quyền cloud | RAM permission policy của role | RAM permission policy của role |
| Phạm vi dùng chung | Các tiến trình có thể tiếp cận metadata trên cùng instance | Các Pod cùng ServiceAccount có thể dùng cùng role |
| Số role gắn | Mỗi ECS instance một instance RAM role | Nhiều ServiceAccount/role theo nhu cầu của cluster |
| Công cụ cấu hình | RAM + ECS Console/API + SDK credentials | ACK RRSA + RAM OIDC + Kubernetes manifest + SDK |
| Nguy cơ nổi bật | SSRF/lộ metadata, nhiều ứng dụng chia sẻ instance role | Trust `sub` rộng, token mount sai, Pod dùng nhầm SA hoặc fallback sang node credentials |
| Phù hợp | Một hoặc một nhóm workload cùng ranh giới tin cậy trên ECS | Nhiều workload độc lập cần quyền cloud khác nhau trên ACK |

**RRSA không tự động bảo đảm Pod được cô lập hoàn toàn.** Nếu container có quyền truy cập metadata node, có quyền nâng đặc quyền, mount không an toàn hoặc chạy với chính sách egress quá rộng, rủi ro vẫn tồn tại. Kết hợp RRSA với Pod Security, network policies, tách namespace/workload và quản trị RBAC.

ACK **node role** vẫn cần phục vụ các thành phần hạ tầng của node/cluster theo hướng dẫn ACK, nhưng không nên dùng node role làm một “siêu vai trò” cho mọi ứng dụng. Quyền quản trị cluster và quyền truy cập dữ liệu ứng dụng cần được kiểm soát riêng.

## 9. Kiểm thử quyền theo hướng tích cực và tiêu cực

Việc Pod khởi chạy thành công **không** chứng minh nó có danh tính cloud đúng. Cần kiểm thử theo từng lớp:

| Lớp | Cách xác minh | Kết quả mong đợi |
|---|---|---|
| Cấu hình ECS | Instance có role đúng tên, trust ECS và permission phù hợp | Role xuất hiện tại instance |
| Danh tính ECS | `aliyun sts get-caller-identity` trên instance với profile `EcsRamRole` | ARN assumed role đúng |
| Cấu hình ACK | Pod dùng `serviceAccountName: orders-sa` | Pod spec phù hợp |
| Token/injection | Biến OIDC và projected volume hiện diện | SDK tìm được token file |
| STS trên ACK | SDK gọi `AssumeRoleWithOIDC` | Nhận STS credentials (không xuất ra log) |
| **Cho phép** | SDK gọi `GetObject` trên `readonly/orders/sample.json` | Thành công nếu object tồn tại |
| **Từ chối** | SDK thử `PutObject` hoặc `GetObject` ngoài prefix | Bị từ chối do thiếu quyền |
| Giới hạn sau đổi policy | Thu hẹp quyền rồi thực thi lại sau độ trễ phù hợp | Tác động theo policy/session thực tế |

**Kiểm thử âm tính** là điều bắt buộc để phát hiện role rộng hơn yêu cầu. Ví dụ, chỉ chạy một lệnh `GetObject` thành công không chứng minh ứng dụng không có quyền `DeleteObject`.

Có thể gắn **ActionTrail** để truy vết hành động quản trị, request ID, role/session khi gọi API; đối chiếu cùng log ứng dụng (đã loại bỏ secrets) và dashboard theo dõi. Với các thao tác trên dữ liệu OSS, muốn kiểm toán chi tiết data plane cần kiểm tra cơ chế ghi **data events** tương ứng, vì sự kiện quản trị mặc định không bao phủ toàn bộ hoạt động đọc object.

## 10. Chẩn đoán sự cố theo lớp nguyên nhân

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| ECS không nhận được credential | Chưa attach role, sai role name hoặc không truy cập IMDS được | Kiểm tra cấu hình role trên ECS, metadata mode và đường mạng nội bộ |
| SDK trên ECS dùng nhầm AccessKey | Provider chain ưu tiên credentials từ biến môi trường/cấu hình khác | Kiểm tra cơ chế credential provider; cấu hình `ecs_ram_role` tường minh khi phù hợp |
| ECS API trả `AccessDenied` | Role đã được assume nhưng thiếu quyền thao tác hoặc phạm vi resource | Đối chiếu permission policy, bucket policy, API Action/Resource ARN |
| ACK Pod không có biến OIDC | Chưa bật RRSA, thiếu webhook, namespace label/SA annotation hoặc Pod tạo trước thay đổi | Kiểm tra cluster RRSA, add-on, SA và Pod spec; tạo lại Pod đúng quy trình |
| ACK STS từ chối `AssumeRoleWithOIDC` | OIDC provider/issuer, `aud`, `sub` hoặc trust policy không khớp | Đối chiếu ARN provider, URL issuer, namespace/SA name và projected token audience |
| Pod nhận role ngoài dự định | Pod dùng nhầm ServiceAccount, annotation sai hoặc OIDC trust condition quá rộng | Kiểm tra `serviceAccountName`, annotation, trust `oidc:sub` và ranh giới namespace |
| Pod gọi OSS bị 403 | Role assume được nhưng action/resource bị giới hạn, có explicit deny hoặc sai bucket | Kiểm tra policy thật, resource ARN và lỗi OSS/requestId |
| Hoạt động ban đầu tốt, sau đó lỗi | Token OIDC/STS hết hạn, SDK cache không làm mới hoặc mất kết nối STS | Dùng credentials client có refresh; kiểm tra time, STS endpoint, lỗi timeout |
| App “được quyền hơn dự kiến” | Có AccessKey môi trường hoặc truy cập node metadata thay vì RRSA | Rà nguồn credentials, cấm dùng khóa tĩnh và giới hạn truy cập node IMDS |

**Quy trình chẩn đoán ngắn gọn:**

1. Xác nhận môi trường thật: ECS instance hay ACK Pod; account, region và workload.
2. Xác nhận **đang dùng cơ chế credentials nào** (EcsRamRole, OIDC hay nguồn khác).
3. Xác nhận **assume role thành công**; ghi tên role/ARN nhưng không ghi STS secret.
4. Kiểm tra **permission policy và resource ARN**, cùng explicit deny hoặc chính sách phía dịch vụ đích.
5. Xem request ID, mã lỗi, khoảng thời gian token, đường kết nối endpoint và dấu vết ActionTrail.

Đừng khắc phục bằng cách cấp `*:*` hoặc quyền admin rộng cho workload. Việc này có thể che giấu lỗi trust, endpoint hoặc credentials provider và tạo rủi ro lâu dài.

## 11. Thiết kế cho môi trường production

### 11.1. Ranh giới cấp quyền và quản trị vòng đời

Một tổ chức có account development, staging và production nên xây dựng quy tắc đặt tên role nhất quán, ví dụ:

- `dev-ecs-orders-read-oss`
- `prod-ack-orders-read-config`
- `prod-ack-billing-write-invoices`

Dùng role tách biệt theo **workload, môi trường và phạm vi dữ liệu**. Tránh chia sẻ cùng một role giữa ứng dụng không liên quan chỉ để giảm số lượng cấu hình.

Khi ứng dụng đổi quyền, cập nhật permission policy theo quy trình review; khi workload đổi môi trường, điều chỉnh trust principal và cơ chế credentials cho đúng. Tự động hóa có thể quản lý RAM role, policy, ServiceAccount, namespace label và add-on bằng phương thức Infrastructure as Code đã được kiểm soát.

### 11.2. Giám sát danh tính và kiểm toán

Để truy vết một hành động như Pod đọc hoặc thay đổi cấu hình cloud, nên thu thập:

- Tên account, region, role ARN, tên phiên STS và tài nguyên đích.
- Thời gian UTC, request ID, mã lỗi, API action và ngữ cảnh triển khai.
- Lịch sử đổi trust/permission policy và gắn/detach role cho ECS.
- Sự kiện quản trị từ **ActionTrail**, cùng log ứng dụng/CI-CD; bật data events được hỗ trợ nếu cần điều tra data plane.
- Cảnh báo khi role đột ngột được mở rộng quyền, OIDC trust trở nên quá rộng hoặc nhiều yêu cầu bị từ chối bất thường.

Không log token OIDC, STS AccessKey Secret, SecurityToken hoặc toàn bộ metadata response. Trong biên bản điều tra, **ARN và request ID** thường hữu ích hơn việc chụp thông tin xác thực.

### 11.3. Hiệu năng, khả dụng và chi phí

Gọi STS mỗi lần truy cập OSS sẽ làm tăng độ trễ, số yêu cầu và nguy cơ bị giới hạn tốc độ. **Credentials provider có cache và tự làm mới** giúp giảm tải, nhưng cần xử lý gián đoạn mạng, STS endpoint, quota và clock skew. Đối với ACK trong VPC, kiểm tra cấu hình **STS VPC endpoint** nếu dùng đường nội bộ theo kiến trúc đã thiết kế.

Việc gắn role vào ECS hoặc dùng RRSA không đương nhiên làm phát sinh một ECS hay cluster mới; tuy nhiên **ECS, ACK, OSS, lưu lượng mạng, giám sát, log và một số dịch vụ hỗ trợ** vẫn có chi phí riêng. Lab nên dùng tài nguyên đã có, thu hồi Pod thử nghiệm, và kiểm tra bảng giá/giới hạn tại thời điểm triển khai.

### 11.4. Ma trận trách nhiệm

| Công việc | Nhóm thực hiện chính | Điều cần bàn giao |
|---|---|---|
| Tạo trust/permission policy RAM | Cloud security / platform | Role ARN, phạm vi quyền, owner, ngày review |
| Gắn role cho ECS | Hạ tầng vận hành | Instance ID, region, role name, thay đổi đã duyệt |
| Bật RRSA, OIDC và webhook | Quản trị ACK | Cluster ID, provider ARN/issuer, version/add-on |
| Gắn ServiceAccount cho workload | Chủ ứng dụng / DevOps | Namespace, tên SA, manifest và role liên kết |
| Tích hợp SDK | Nhóm ứng dụng | Cơ chế provider, refresh, xử lý lỗi và không log secret |
| Giám sát và kiểm toán | SRE / security | Alert, ActionTrail, request ID, runbook |

## 12. Bài thực hành tổng hợp

**Bối cảnh:** một ứng dụng quản lý đơn hàng chạy trên ECS, sau đó chuyển một thành phần sang ACK. Cả hai chỉ cần đọc một object thuộc `readonly/orders/` trong OSS. Mục tiêu là hoàn thành mô hình danh tính **không chứa AccessKey cố định**, có kiểm thử quyền thành công và quyền bị từ chối.

**Chuẩn bị:** account lab; một ECS đã tạo và/hoặc ACK cluster được phép sử dụng; RAM privileges được quản trị cấp; bucket lab do nhóm sở hữu. Nếu chưa có tài nguyên, có thể hoàn thành phần thiết kế trên giấy mà không cần tạo máy/cluster phát sinh phí.

### Phần A — ECS

1. Tạo role trust ECS và cấp policy `oss:GetObject` trên prefix đã định.
2. Gắn role vào ECS; xác nhận đúng instance/region, và chỉ một role được attach.
3. Cấu hình CLI `EcsRamRole` hoặc SDK `ecs_ram_role` trong instance.
4. Kiểm tra danh tính assumed role rồi thử đọc object được phép; ghi request ID của lỗi nếu thao tác ngoài quyền thất bại.
5. Xác nhận không có AccessKey lâu dài trong ứng dụng hoặc môi trường chạy.

### Phần B — ACK RRSA

1. Xác nhận cluster hỗ trợ RRSA; bật OIDC và cài webhook theo quy trình lab.
2. Tạo OIDC RAM role có trust `system:serviceaccount:app-prod:orders-sa`, giới hạn `aud` và `iss`.
3. Gắn cùng policy OSS chỉ đọc (hoặc policy tách riêng theo account/môi trường) vào role.
4. Deploy ServiceAccount và Pod dùng `serviceAccountName: orders-sa`; kiểm tra OIDC injection.
5. Trong phiên bản ứng dụng có SDK, dùng `oidc_role_arn` để gọi OSS API, thử cả hành động trong và ngoài quyền.

### Phần C — Đối chiếu

| Tiêu chí | ECS role | ACK RRSA |
|---|---|---|
| Danh tính nguồn | Instance ECS | Namespace + ServiceAccount |
| Trust principal thực | `ecs.aliyuncs.com` | OIDC provider của ACK |
| STS credential provider | `ecs_ram_role` | `oidc_role_arn` |
| API OSS được phép | `GetObject` trên prefix | `GetObject` trên prefix |
| API OSS bị chặn | `PutObject` hoặc ngoài prefix | `PutObject` hoặc ngoài prefix |
| Kiểm chứng role | `GetCallerIdentity`/SDK | OIDC injection, STS role và SDK |
| Đối chiếu ActionTrail | Account, role, RequestId | Account, role, RequestId |

**Tiêu chí hoàn thành:** người học giải thích được tại sao thay cơ chế cấp danh tính khi chuyển từ ECS sang ACK; có trust policy và permission policy tách biệt; chứng minh quyền chỉ đọc đúng phạm vi; biết cách xử lý token hết hạn, Pod dùng sai ServiceAccount và truy cập metadata không mong muốn.

## 13. Câu hỏi tự đánh giá và lỗi nhận thức phổ biến

1. Tại sao trust policy `ecs.aliyuncs.com` không đủ để cho ECS đọc OSS object?
2. Một instance ECS chạy ba ứng dụng có yêu cầu quyền khác nhau: tại sao một instance RAM role có thể tạo rủi ro?
3. Nếu `orders-api` và `invoice-worker` đều dùng ServiceAccount `default` trong cùng namespace, điều gì có thể xảy ra khi bind RRSA?
4. Trong RRSA, sự khác nhau giữa `oidc:iss`, `oidc:aud` và `oidc:sub` là gì?
5. Vì sao `AssumeRoleWithOIDC` thành công nhưng `oss:GetObject` vẫn có thể bị 403?
6. Làm thế nào xác định SDK đang lấy credentials từ OIDC thay vì một AccessKey môi trường?
7. Vì sao phải kiểm tra cả quyền bị **từ chối**, thay vì chỉ kiểm tra một API call thành công?
8. Tại sao không nên lưu nội dung phản hồi metadata/STS để “debug cho nhanh”?

**Những điều cần nhớ:**

- RAM role là danh tính được **assume**, không phải nhóm thành viên kiểu RAM user group.
- Kubernetes ServiceAccount **không tự nhận** RAM permissions nếu thiếu cấu hình RRSA/OIDC và role phù hợp.
- Quyền RAM của node ACK **không tương đương** quyền của từng Pod.
- Quyền assume role và quyền dùng API dịch vụ đích là **hai bước kiểm tra riêng**.
- Credentials STS **ngắn hạn** vẫn là thông tin bí mật, cần bảo vệ đến hết vòng đời.
- Cấu hình quyền tối thiểu giúp bảo vệ dữ liệu và làm rõ audit, không có nghĩa ngừng cần giám sát hoặc rotation/refresh.

## 14. Tài liệu chính thức tham khảo

Các ví dụ sử dụng tên account/role/cluster/bucket giả lập. Khi triển khai thực tế cần đọc tài liệu phiên bản tương ứng và xác nhận tình trạng hỗ trợ của cluster, SDK, endpoint và action RAM:

1. [RAM role overview — Alibaba Cloud RAM](https://www.alibabacloud.com/help/en/ram/user-guide/ram-role-overview): role, trust policy, STS và mô hình assume role.
2. [Instance RAM roles — Alibaba Cloud ECS](https://www.alibabacloud.com/help/en/ecs/user-guide/attach-an-instance-ram-role-to-an-ecs-instance): tạo và gắn role, giới hạn một role trên instance, nhận credentials từ IMDS.
3. [Instance metadata — Alibaba Cloud ECS](https://www.alibabacloud.com/help/en/ecs/user-guide/view-instance-metadata/): metadata, security hardening mode và SSRF.
4. [Configure ECS instance RAM role credentials — Alibaba Cloud CLI](https://www.alibabacloud.com/help/en/cli/ecs-ram-role): profile EcsRamRole, xác minh caller identity.
5. [Use RRSA for pod-level access control — ACK](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/use-rrsa-to-authorize-pods-to-access-different-cloud-services): bật OIDC, cấu hình trust, webhook, manifest và kiểm thử.
6. [Secure OpenAPI calls with Python credentials — Alibaba Cloud SDK](https://www.alibabacloud.com/help/en/sdk/developer-reference/v2-manage-python-access-credentials): credential types `ecs_ram_role` và `oidc_role_arn`, token refresh.
7. [Alibaba Cloud ActionTrail](https://www.alibabacloud.com/help/en/actiontrail/product-overview/what-is-actiontrail): truy vết sự kiện quản trị và hỗ trợ điều tra.

**Tư duy thiết kế cốt lõi:** cấp một **danh tính được tin cậy đúng phạm vi** cho mỗi workload, để workload lấy **STS credentials tạm thời**, dùng chúng gọi đúng **API được RAM cho phép**, và để lại dấu vết có thể kiểm tra. Trên ECS, ranh giới thường là **instance**; trên ACK với RRSA, ranh giới có thể xuống đến **ServiceAccount của Pod**.
