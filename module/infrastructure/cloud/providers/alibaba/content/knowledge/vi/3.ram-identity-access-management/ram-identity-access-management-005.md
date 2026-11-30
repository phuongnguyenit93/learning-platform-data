# Trust policy và quyền đảm nhận RAM role trên Alibaba Cloud

> **Chương:** Danh tính và phân quyền RAM
>
> **Module:** `CLOUD_PROVIDERS_ALIBABA` — Xây dựng và vận hành ứng dụng trên Alibaba Cloud từ tài khoản, RAM, VPC, ECS, OSS và cơ sở dữ liệu đến container, serverless, sự kiện, giám sát, bảo mật và kiểm soát chi phí.

Một ứng dụng Spring Boot cần đọc file trên Object Storage Service (OSS), một kỹ sư cần kiểm tra log tại tài khoản vận hành khác, hoặc một pipeline CI/CD cần triển khai lên môi trường thử nghiệm. Cả ba tình huống đều có thể dùng **RAM role** để cấp quyền trong thời gian giới hạn mà không phải sao chép AccessKey dài hạn sang các hệ thống khác nhau.

Có hai câu hỏi phải trả lời trước khi một danh tính có thể dùng role: **Ai được phép đảm nhận role?** và **Sau khi đảm nhận, role có quyền làm gì?** Trong Alibaba Cloud, câu hỏi thứ nhất liên quan trực tiếp đến **trust policy** và quyền **`sts:AssumeRole`**; câu hỏi thứ hai liên quan đến **permission policy** gắn trên role. Nắm rõ ranh giới này giúp tránh lỗi `AccessDenied` cũng như tình huống trao quyền vượt nhu cầu.

## 1. Kết quả học tập

Hoàn thành bài này, người học có thể:

1. Phân biệt **RAM user**, **RAM role**, **principal**, **trust policy**, **identity-based policy** và **role session**.
2. Diễn giải điều kiện cần để RAM user/role gọi `AssumeRole` thành công và quyền hiệu lực sau khi nhận STS token.
3. Đọc, viết và rà soát JSON trust policy với `Principal.RAM`, `Principal.Service` và các giới hạn liên quan.
4. Triển khai thử nghiệm chuyển role trong cùng tài khoản hoặc giữa hai tài khoản Alibaba Cloud, có kiểm soát quyền tối thiểu.
5. Nhận diện sự khác nhau giữa `sts:AssumeRole`, `ram:PassRole`, console **Switch Identity** và federation SSO.
6. Chẩn đoán lỗi ở phía người gọi, trust policy, session policy và quyền trên tài nguyên đích; ghi nhận dấu vết kiểm toán.

## 2. RAM role không phải RAM user hay RAM user group

**RAM role** là một danh tính IAM/RAM ảo, được gắn các permission policy nhưng **không có mật khẩu hoặc AccessKey cố định**. Một principal được role tin cậy có thể đảm nhận role; Alibaba Cloud Security Token Service (**STS**) cấp thông tin xác thực tạm thời cho phiên đó.

| Khái niệm | Trách nhiệm | Ví dụ |
|---|---|---|
| **RAM user** | Danh tính thường gắn với một người, có thể dùng console hoặc thông tin xác thực được cấp | `alice-readonly`, `dev-binh` |
| **RAM role** | Danh tính tạm thời mang bộ quyền khi được đảm nhận; có tên và ARN riêng | `oss-audit-reader` |
| **Principal** | Bên yêu cầu đảm nhận role: RAM user, RAM role, dịch vụ cloud hoặc danh tính liên kết (IdP) | `acs:ram::1000000000000001:user/alice-readonly` |
| **Trust policy** | JSON gắn **trên role đích** để quy định principal nào được tin cậy đảm nhận role và điều kiện kèm theo | Cho phép riêng `alice-readonly` |
| **Permission policy của caller** | Quy định người gọi được thực hiện `sts:AssumeRole` lên role ARN nào | Chỉ `AssumeRole` role `oss-audit-reader` |
| **Permission policy của role** | Quy định session sau khi đảm nhận role có thể gọi những API/tài nguyên nào | `oss:GetObject` trên bucket thử nghiệm |
| **Role session / STS token** | Quyền truy cập bằng chứng thực tạm thời sau khi AssumeRole thành công | `AccessKeyId`, `AccessKeySecret`, `SecurityToken`, `Expiration` |

**Không có “danh sách thành viên của role” như RAM user group.** Với RAM role, việc “ai có thể vào role” được xác định qua trust policy và quyền `AssumeRole`; còn RAM user group gom user để cấp policy cho thành viên.

ARN của một role trong Alibaba Cloud có dạng:

```text
acs:ram::<ACCOUNT_ID>:role/<ROLE_NAME>
```

Ví dụ `acs:ram::2000000000000002:role/oss-audit-reader` xác định role `oss-audit-reader` thuộc tài khoản `2000000000000002`. Trong **trust policy**, ARN của RAM user có dạng `acs:ram::<ACCOUNT_ID>:user/<USER_NAME>`. Trong **permission policy** cấp `sts:AssumeRole`, định dạng resource thường là `acs:ram:*:<ACCOUNT_ID>:role/<ROLE_NAME>` với `*` ở vị trí vùng theo quy tắc ARN cho RAM action. Hai kiểu biểu diễn này phải dùng đúng nơi.

## 3. Hai cửa kiểm soát để đảm nhận role

Đối với API `AssumeRole` được gọi bởi RAM user hoặc một RAM role khác, Alibaba Cloud kiểm tra **đồng thời** hai nguồn quyết định:

1. **Quyền của caller:** identity-based policy của caller cho phép `sts:AssumeRole` lên ARN role đích.
2. **Trust policy của role đích:** `Principal` nhận diện đúng caller và statement cho phép hành động `sts:AssumeRole`, cùng các `Condition` nếu có.

Nếu một phía thiếu `Allow`, yêu cầu bị từ chối. Một `Deny` rõ ràng hoặc guardrail cấp tổ chức áp dụng cũng có thể chặn yêu cầu.

| Caller cho phép `sts:AssumeRole`? | Trust policy tin cậy caller? | Kết quả |
|---|---|---|
| Có | Có | Có thể thành công nếu các chính sách/điều kiện khác không chặn |
| Có | Không | `AccessDenied` / không được assume |
| Không | Có | `AccessDenied` / không được assume |
| Không | Không | `AccessDenied` / không được assume |
| Có ở hai phía nhưng có `Deny` áp dụng | Có | Bị từ chối |

**Đừng nhầm trust policy là permission policy của role.** Một role có thể tin cậy Alice nhưng chưa được cấp bất kỳ quyền OSS nào. Lúc đó Alice có thể lấy được STS token mà vẫn bị từ chối khi đọc object OSS. Ngược lại, role có quyền `oss:*` nhưng trust policy không tin cậy Alice thì Alice không thể lấy STS token cho role.

```mermaid
flowchart TD
    A["RAM user/role ở tài khoản nguồn"] -->|"Gọi STS AssumeRole"| B{"Caller được Allow sts:AssumeRole\ntrên role ARN?"}
    B -->|"Không"| D["DENY"]
    B -->|"Có"| C{"Trust policy role đích\nAllow Principal và điều kiện?"}
    C -->|"Không"| D
    C -->|"Có"| G{"Control/session policy\nvà Deny liên quan có chặn?"}
    G -->|"Có"| D
    G -->|"Không"| E["STS cấp temporary credentials"]
    E --> F["Gọi OSS/ECS/RDS bằng STS token"]
    F --> H["Đánh giá permission policy\ncủa role và kiểm soát tài nguyên"]
```

Sơ đồ mô tả luồng cơ bản cho `AssumeRole` bằng RAM user/role. Các luồng federation qua `AssumeRoleWithSAML` hoặc `AssumeRoleWithOIDC` có cơ chế xác minh danh tính bên ngoài khác, được trình bày riêng ở mục 9.

### 3.1. Quyền khi đã assume

Khi sử dụng thông tin xác thực tạm thời của role, yêu cầu API được đánh giá theo **danh tính role session**. Quyền của RAM user ban đầu không được tự động cộng vào quyền của role. Nếu truyền thêm `Policy` (session policy) trong `AssumeRole`, policy này **chỉ thu hẹp** phạm vi mà role được cấp, không thể bổ sung quyền cao hơn permission policy của role.

Ví dụ role được phép đọc object toàn bucket, nhưng session policy chỉ cho đọc `reports/2026/*`, thì session chỉ đọc được các object thuộc phạm vi giao nhau. Resource-based policy, explicit deny và control policy của Resource Directory (nếu áp dụng) vẫn có thể ảnh hưởng đến quyết định cuối.

Khi **Switch Identity** trên console, bạn thao tác theo quyền của role đang chọn. Với SDK/CLI, các lệnh ký bằng STS token dùng quyền role, còn lệnh tiếp tục ký bằng credentials của user nguồn vẫn dùng quyền gốc của user đó.

## 4. Cấu trúc trust policy của RAM role

Trust policy là tài liệu JSON đính kèm **role đích**. Các thành phần cần đọc:

| Trường | Vai trò | Lưu ý |
|---|---|---|
| `Version` | Phiên bản cú pháp policy; ví dụ `"1"` | Không phải phiên bản ứng dụng hay số phiên |
| `Statement` | Danh sách các quy tắc | Một role có thể có nhiều statement |
| `Effect` | `Allow` hoặc `Deny` | Kiểm tra cả những `Deny` nếu được cấu hình |
| `Action` | Hành động được cho phép | Với ví dụ RAM role cơ bản: `"sts:AssumeRole"` |
| `Principal` | Loại danh tính và ARN hoặc tên bên được tin cậy | Quan trọng nhất để giới hạn ai được đảm nhận |
| `Condition` | Điều kiện bổ sung cho request | Chỉ dùng condition key và operator được Alibaba Cloud hỗ trợ |

### 4.1. Tin cậy đúng một RAM user

Giả sử account đích `2000000000000002` sở hữu role `oss-audit-reader`; chỉ Alice thuộc account nguồn `1000000000000001` được phép đảm nhận. Trust policy trên role đích:

```json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Principal": {
        "RAM": [
          "acs:ram::1000000000000001:user/alice-readonly"
        ]
      },
      "Action": "sts:AssumeRole"
    }
  ]
}
```

Điều này **chưa tự cấp quyền cho Alice** ở tài khoản nguồn, và **chưa cấp quyền đọc OSS** cho role. Cần cấu hình hai permission policy tương ứng ở mục 5.

### 4.2. Tin cậy toàn bộ RAM principal của một account

Một trust policy có thể dùng principal là tài khoản nguồn:

```json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Principal": {
        "RAM": [
          "acs:ram::1000000000000001:root"
        ]
      },
      "Action": "sts:AssumeRole"
    }
  ]
}
```

Trong `Principal.RAM`, hậu tố `:root` ở đây **biểu thị phạm vi các RAM user/role trong account nguồn**, không có nghĩa tài khoản chủ có thể trực tiếp gọi `AssumeRole`. Alibaba Cloud account (root) không thể gọi API `AssumeRole` hoặc dùng console **Switch Identity** để đảm nhận RAM role; cần dùng RAM user/role phù hợp.

Tin cậy nguyên account mở rộng nhóm principal tiềm năng. Tuy vẫn cần kiểm tra `sts:AssumeRole` phía caller, cách này có thể dẫn tới việc người được cấp thêm policy ở account nguồn bỗng có khả năng vào role đích. Khi có thể, **chỉ định ARN user/role cụ thể** thay vì `:root`.

### 4.3. Tin cậy RAM role làm nguồn

Khi role `build-role` ở account nguồn phải chuyển tiếp sang role `deploy-role` ở account đích, thay giá trị `RAM` thành:

```json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Principal": {
        "RAM": [
          "acs:ram::1000000000000001:role/build-role"
        ]
      },
      "Action": "sts:AssumeRole"
    }
  ]
}
```

Đây là **role chaining**. Role `build-role` cũng phải có permission policy cho `sts:AssumeRole` lên `deploy-role`. Role chaining tăng tính linh hoạt cho tổ chức nhiều tài khoản nhưng cần theo dõi `RoleSessionName`/source identity trong log để không mất dấu người gọi ban đầu; chuỗi chuyển role có giới hạn phiên theo quy định STS.

### 4.4. Principal là dịch vụ cloud hoặc IdP

Một trust policy cho **ECS instance RAM role** có dạng:

```json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Principal": {
        "Service": [
          "ecs.aliyuncs.com"
        ]
      },
      "Action": "sts:AssumeRole"
    }
  ]
}
```

Ở đây, principal là **dịch vụ ECS**, không phải RAM user người vận hành. Khi gắn role được hỗ trợ lên một instance ECS, ứng dụng trên máy có thể lấy temporary credentials bằng cơ chế nhận dạng của instance và Alibaba Cloud SDK. Việc một RAM user trực tiếp gọi `AssumeRole` vào service role này sẽ không thành công nếu trust policy không tin cậy user đó.

Đối với đăng nhập doanh nghiệp qua **SAML/OIDC**, `Principal.Federated` có thể chứa ARN nhà cung cấp danh tính; các điều kiện như audience/recipient phải khớp luồng federation. Các API liên quan là `AssumeRoleWithSAML` và `AssumeRoleWithOIDC`. Không sao chép trust policy của một ứng dụng SAML sang một ứng dụng OIDC nếu chưa kiểm tra loại provider và condition key.

**Service-linked role** là trường hợp riêng: trust policy do dịch vụ Alibaba Cloud liên quan quản lý, thường không cho phép chỉnh thủ công.

## 5. Phân biệt ba policy trong một lần truy cập

Ví dụ xuyên suốt:

- **Account A** (nguồn) có ID minh họa `1000000000000001` và RAM user `alice-readonly`.
- **Account B** (đích) có ID minh họa `2000000000000002`, RAM role `oss-audit-reader` và bucket `demo-audit-oss-2026`.
- Alice cần **liệt kê và đọc object của bucket trên B**, không được tải object lên, xóa object hoặc sửa RAM.

Thay toàn bộ ID, tên role và bucket minh họa bằng giá trị thực của môi trường lab trước khi áp dụng. Tên bucket phải tồn tại và thuộc quyền quản lý hợp lệ của bạn.

### 5.1. Policy A — Trust policy gắn trên role ở Account B

Dùng JSON ở mục 4.1. `Principal.RAM` phải là ARN Alice trong **Account A**, không phải ARN role ở Account B.

### 5.2. Policy B — Quyền AssumeRole gắn cho Alice ở Account A

```json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": "sts:AssumeRole",
      "Resource": "acs:ram:*:2000000000000002:role/oss-audit-reader"
    }
  ]
}
```

Phân tích:

- `Action` là `sts:AssumeRole`, không phải `ram:AssumeRole`.
- `Resource` trỏ đến **role đích thuộc Account B**.
- Đây là **permission policy của user nguồn**; không viết `Principal` trong policy kiểu này.
- Giới hạn một role cụ thể giúp tránh mở đường assume những role khác trong cùng account hoặc nhiều account.

Alibaba Cloud có system policy `AliyunSTSAssumeRoleAccess`. Policy này thường cho phép assume các RAM role ở phạm vi rộng; trong lab hoặc production nên ưu tiên policy tùy chỉnh với `Resource` chỉ rõ role đích để thực hiện nguyên tắc quyền tối thiểu.

### 5.3. Policy C — Quyền truy cập OSS gắn cho role ở Account B

```json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": "oss:ListObjects",
      "Resource": "acs:oss:*:*:demo-audit-oss-2026"
    },
    {
      "Effect": "Allow",
      "Action": "oss:GetObject",
      "Resource": "acs:oss:*:*:demo-audit-oss-2026/*"
    }
  ]
}
```

Policy C **không** giúp caller assume role; nó chỉ xác định quyền của **STS session sau khi assume thành công**. Policy này không cho phép `oss:PutObject`, `oss:DeleteObject`, quyền ECS hay sửa RAM.

Khi truy cập OSS bằng **OSS console**, một số màn hình cần thêm quyền phụ trợ như `oss:ListBuckets` hoặc API đọc thông tin bucket. Nếu lệnh OSS SDK/CLI đúng action thành công nhưng console báo thiếu quyền, xác định API phụ trợ trước khi mở rộng policy; không cấp `oss:*` để xử lý nhanh.

### 5.4. Bảng đối chiếu vị trí cấp policy

| Policy | Được gắn vào đâu? | Có `Principal`? | Dùng để làm gì? |
|---|---|---|---|
| **A: Trust** | RAM role `oss-audit-reader` của B | Có, chỉ rõ Alice ở A | Xác nhận **ai** được tin cậy assume |
| **B: Caller permission** | RAM user `alice-readonly` của A | Không | Cho Alice gọi `sts:AssumeRole` trên đúng ARN |
| **C: Role permission** | RAM role `oss-audit-reader` của B | Không | Cho session đọc object OSS ở B |

Nếu thiếu A hoặc B, không có STS token. Nếu thiếu C, có thể có STS token nhưng không đọc được OSS. Đây là cách khoanh vùng lỗi theo **giai đoạn** của request.

## 6. Lab 1 — Assume role giữa hai tài khoản Alibaba Cloud

**Mục tiêu:** triển khai ba policy ở mục 5 trong hai tài khoản lab, thử một thao tác được phép và các thao tác bị từ chối. Hai account phải thuộc phạm vi bạn được ủy quyền quản lý; không dùng dữ liệu production hoặc AccessKey tài khoản chủ.

### 6.1. Kiến trúc lab

```mermaid
sequenceDiagram
    actor Alice as Alice (RAM user, Account A)
    participant STS as Alibaba Cloud STS
    participant Role as oss-audit-reader (Account B)
    participant OSS as OSS bucket (Account B)
    Alice->>STS: AssumeRole(RoleArn B, RoleSessionName)
    STS->>STS: Kiểm policy B của Alice
    STS->>Role: Kiểm trust policy A trên role đích
    Role-->>STS: Cho phép Principal Alice
    STS-->>Alice: Temporary AccessKeyId, AccessKeySecret, SecurityToken, Expiration
    Alice->>OSS: GetObject ký bằng STS credentials
    OSS->>Role: Kiểm permission policy C
    Role-->>OSS: Allow GetObject trong bucket lab
    OSS-->>Alice: Trả object hoặc lỗi theo quyền hiện hành
```

### 6.2. Chuẩn bị

1. Trong Account A, có RAM user `alice-readonly` được quản lý theo chính sách đăng nhập an toàn. Chuẩn bị phương thức xác thực phù hợp cho CLI nếu thực hành API.
2. Trong Account B, tạo bucket lab `demo-audit-oss-2026` (hoặc tên khác hợp lệ), thêm object `reports/example.txt` với nội dung không nhạy cảm.
3. Kiểm tra quyền quản lý RAM của người thiết lập hai account. Người thiết lập phải có khả năng tạo role, gắn policy và chỉnh trust policy; **không** dùng thông tin xác thực root trong mã.
4. Ghi rõ hai Account ID; Account A là **nơi chứa caller**, Account B là **nơi sở hữu role và tài nguyên**.

### 6.3. Thực hiện ở Account B: tạo role và quyền đọc OSS

1. Đăng nhập bằng RAM administrator của Account B.
2. Mở **RAM console → Identities → Roles → Create Role**.
3. Chọn principal type **Cloud Account**, sau đó **Other Account** và nhập Account ID của A. Tạo role tên `oss-audit-reader`.
4. Mở chi tiết role, tab **Trust Policy → Edit Trust Policy** và thay principal `:root` rộng thành **ARN đúng của Alice** như Policy A. Lưu.
5. Tại phần quản lý quyền của role, tạo/gắn custom permission policy C cho đọc OSS bucket lab.
6. Xác nhận role có ARN `acs:ram::2000000000000002:role/oss-audit-reader` và không có quyền ngoài phạm vi đã dự kiến.

Các nhãn menu có thể khác nhẹ theo phiên bản console. Thay đổi trust policy cần thận trọng vì có thể cắt quyền của ứng dụng đang sử dụng role; trong lab mới tạo chưa có hệ thống phụ thuộc.

### 6.4. Thực hiện ở Account A: cho đúng caller AssumeRole

1. Đăng nhập RAM console Account A bằng người có quyền quản lý user.
2. Tạo custom policy B với `sts:AssumeRole` và `Resource` trỏ role trong Account B.
3. Gắn policy B cho `alice-readonly` (hoặc nhóm riêng dành cho đúng nhân sự).
4. Kiểm tra user không đồng thời được gắn một policy cho phép assume toàn bộ role hoặc có quyền quản trị rộng không cần thiết.
5. Bảo đảm Alice có thể xác thực an toàn trên console hoặc CLI, và có thiết lập MFA phù hợp với phương thức đăng nhập.

### 6.5. Cách kiểm tra qua console

1. Đăng nhập Alibaba Cloud Management Console với **RAM user Alice của Account A**.
2. Mở menu tài khoản ở góc trên bên phải, chọn **Switch Identity**.
3. Nhập Account ID đích (B) hoặc tên miền/alias được hỗ trợ, nhập role name `oss-audit-reader` rồi xác nhận.
4. Kiểm tra nhãn danh tính hiện tại cho thấy đang hoạt động với role trong **B**, không còn là user trực tiếp ở A.
5. Mở trang tài nguyên OSS liên quan. Nếu console thiếu API phụ trợ, ưu tiên xác nhận quyền qua OSS CLI/SDK với STS token hoặc cấp chính xác quyền hiển thị bổ sung.
6. Hoàn tất thao tác và chọn **Back to Logon Identity** để quay về Alice.

**Lưu ý:** sau khi switch, role session chỉ có các quyền của role đích. Một người có thể đang đăng nhập console bằng Alice nhưng thao tác thực tế mang danh tính `oss-audit-reader`; hãy kiểm tra góc tài khoản trước mỗi thao tác nhạy cảm.

### 6.6. Cách kiểm tra qua Alibaba Cloud CLI

Với môi trường lab đã có CLI và thông tin xác thực hợp lệ của **RAM user**, có thể dùng `AssumeRole` trực tiếp. Ví dụ cú pháp (không chạy khi chưa thay Account ID, role name và cấu hình profile của bạn):

```bash
aliyun sts AssumeRole \
  --RoleArn 'acs:ram::2000000000000002:role/oss-audit-reader' \
  --RoleSessionName 'alice-audit-lab' \
  --DurationSeconds 900 \
  --profile lab-alice
```

`lab-alice` chỉ là tên một CLI profile minh họa đã được cấu hình trước. Không chèn AccessKey ID/secret trực tiếp vào lệnh, tài liệu hay log. Lệnh thành công trả một đối tượng `Credentials` gồm `AccessKeyId`, `AccessKeySecret`, `SecurityToken` và `Expiration`. **Cả ba trường xác thực phải được coi là secret**, không sao chép output thật vào bài nộp hoặc màn hình chia sẻ.

Để CLI tự quản lý luồng nhận và làm mới temporary credentials, có thể tạo profile loại RAM role ARN rồi làm theo hướng dẫn tương tác:

```bash
aliyun configure --profile lab-observer --mode RamRoleArn
aliyun sts GetCallerIdentity --profile lab-observer
```

Khi cấu hình `lab-observer`, đặt role ARN của Account B, `RoleSessionName` dễ truy vết và phương thức chứng thực nguồn phù hợp. `GetCallerIdentity` giúp xác nhận danh tính hiện tại có ARN assumed role. Không đưa mẫu output chứa token thật vào Git, email hoặc issue.

Đối với ứng dụng Java/Spring Boot, sử dụng SDK Alibaba Cloud với credential provider hỗ trợ RAM role hoặc temporary credentials; ưu tiên thông tin xác thực đến từ workload identity/instance RAM role nếu ứng dụng chạy trên ECS thay vì lưu AccessKey dài hạn trong `application.yml`.

### 6.7. Kiểm tra quyền đúng phạm vi

| ID | Người gọi / session | Hành động | Mong đợi |
|---|---|---|---|
| R1 | Alice ở Account A | Gọi `AssumeRole` lên role trong B | **ALLOW** |
| R2 | RAM user khác không có policy B | Gọi `AssumeRole` lên role B | **DENY** |
| R3 | RAM user có policy B nhưng không có trong trust A | Gọi `AssumeRole` lên role B | **DENY** |
| R4 | STS session của `oss-audit-reader` | `GetObject` trên `reports/example.txt` của bucket lab | **ALLOW** |
| R5 | Cùng STS session | `PutObject` hoặc `DeleteObject` trên bucket lab | **DENY** nếu không có quyền bổ sung |
| R6 | Cùng STS session | Đọc object ở bucket ngoài phạm vi | **DENY** nếu không có cấp quyền khác |
| R7 | Caller cố assume role khác không nằm trong policy B | `AssumeRole` role khác | **DENY** nếu không có policy khác cho phép |

Với các ca DENY, sử dụng resource thử nghiệm và phương pháp đánh giá quyền hoặc lệnh không gây hậu quả khi thích hợp. R2/R3 có thể cấu hình trên hai user lab tạm thời; không thử bằng tài khoản production. Nếu R5/R6/R7 lại thành công, kiểm tra các policy bổ sung từ user, group, role và quyền theo tài nguyên.

**Biên bản lab tối thiểu:**

```text
Account A: [ID giả lập hoặc ID được phép công bố nội bộ]
Caller: alice-readonly
Account B: [ID giả lập hoặc ID được phép công bố nội bộ]
Target role: oss-audit-reader
Caller sts:AssumeRole policy: [tên policy]
Trust Principal: [ARN Alice, che ID nếu cần]
Role permission: [tên policy OSS read-only]
R1/R2/R3: ALLOW / DENY / DENY
R4/R5/R6/R7: ALLOW / DENY / DENY / DENY
GetCallerIdentity: [ARN đã che thông tin nhạy cảm]
```

## 7. Lab 2 — Assume role trong cùng một account

Nếu chưa có hai tài khoản lab, bạn vẫn có thể thực hành cùng nguyên lý trong **một Alibaba Cloud account**:

1. Tạo RAM user `lab-reader` và RAM role `test-oss-reader` trong cùng account.
2. Trong trust policy của role, dùng `Principal.RAM` là ARN chính xác của user `lab-reader` thuộc account đó.
3. Gắn cho user permission policy `sts:AssumeRole` chỉ trên ARN role `test-oss-reader`.
4. Gắn cho role policy `oss:GetObject`/`oss:ListObjects` trên bucket lab; không gắn trực tiếp cho user.
5. Thử **Switch Identity** hoặc CLI `AssumeRole`, rồi kiểm thử ALLOW đọc và DENY ghi/xóa như bảng R1–R7.

Không cần tài khoản khác để hiểu trust boundary: ranh giới vẫn nằm giữa **principal nguồn**, **role đích** và **tài nguyên**. Nếu thao tác đọc OSS thành công trước khi assume, cần kiểm tra có phải user nguồn đã được cấp quyền đọc trực tiếp hay không; trường hợp đó không chứng minh role hoạt động.

## 8. Workload role: ECS, ACK và ứng dụng Spring Boot

Khi dịch vụ Spring Boot trên ECS cần gọi OSS, thiết kế thường phù hợp hơn là:

1. Tạo một **RAM role có trusted entity là dịch vụ ECS**, trust policy chứa `Principal.Service = ecs.aliyuncs.com`.
2. Gắn permission policy tối thiểu chỉ cho phép ứng dụng đọc/ghi đúng bucket và prefix cần thiết.
3. Liên kết **instance RAM role** với ECS theo cơ chế quản lý role của Alibaba Cloud.
4. Cấu hình ứng dụng sử dụng credential provider chain/instance role credentials được SDK hỗ trợ, để nhận **STS credentials tạm thời**.
5. Kiểm tra quyền thực tế của workload; không đặt AccessKey dài hạn vào cấu hình, container image hoặc biến môi trường được chia sẻ rộng rãi.

Đối với ACK, cần chọn đúng cơ chế cấp danh tính workload theo tài liệu ACK/Alibaba Cloud được áp dụng (ví dụ role cho Pod qua cơ chế hỗ trợ), với trust policy dành cho principal tương ứng. Không sao chép máy móc `ecs.aliyuncs.com` sang OIDC/ACK hoặc serverless nếu loại principal khác.

**Phân biệt quan trọng:** cấp `ram:PassRole` cho một người hoặc dịch vụ để **gán/chuyển role cho tài nguyên khác** là một quyền riêng, khác với `sts:AssumeRole` để **trực tiếp đảm nhận role và lấy STS token**. Một user được phép tạo ECS instance và gắn role cần được đánh giá quyền thực hiện thao tác và quyền PassRole liên quan; từ đó **không** suy ra user được tự assume role. Kiểm tra tài liệu của dịch vụ để cấu hình đúng hành động và resource.

## 9. Trust policy cho SSO và các điều kiện bảo mật

Ngoài `Principal.RAM` và `Principal.Service`, trust policy có thể dùng `Principal.Federated` để tin cậy **identity provider** (IdP). Hai luồng phổ biến:

| Luồng | Danh tính chứng minh với STS | Thao tác | Ghi chú |
|---|---|---|---|
| RAM user / RAM role thông thường | RAM identity cùng policy `sts:AssumeRole` | `AssumeRole` | Phải qua cả caller policy và trust policy |
| SAML-based role SSO | SAML assertion từ IdP hợp lệ | `AssumeRoleWithSAML` | Kiểm tra trust policy và điều kiện SAML |
| OIDC-based federation | OIDC token của IdP được tin cậy | `AssumeRoleWithOIDC` | Kiểm tra OIDC provider, audience/subject và policy phù hợp |
| Workload cloud có instance/service role | Danh tính dịch vụ được nền tảng xác minh | Cơ chế dịch vụ đảm nhận role | Dùng service principal đúng loại, không sao chép credentials |

Với SAML/OIDC, việc xác thực ban đầu diễn ra ở IdP; không áp dụng máy móc yêu cầu cấp một RAM identity-based `sts:AssumeRole` policy cho người dùng bên ngoài như với RAM user. Phạm vi và tính chính xác của `Principal.Federated` và `Condition` trở thành điểm quyết định.

### 9.1. Điều kiện tin cậy bổ sung

Trust policy có thể kèm `Condition` để hạn chế tình huống assume, như điều kiện liên quan đến MFA, source IP, external ID hoặc thuộc tính federation, **nếu condition key và operator được Alibaba Cloud hỗ trợ cho hành động tương ứng**.

Các nguyên tắc khi bổ sung điều kiện:

- Chọn điều kiện dựa trên threat model. Với đối tác ngoài tài khoản, `ExternalId` có thể giúp giảm nhầm lẫn ủy quyền giữa các khách hàng nếu tích hợp hỗ trợ.
- Điều kiện về source IP có thể không phù hợp với workload có NAT, proxy hoặc IP thay đổi liên tục; xác minh đường đi thực tế trước khi áp dụng.
- Yêu cầu MFA trên con người phù hợp với môi trường tương tác, nhưng workload ECS không có quy trình nhập mã TOTP giống nhân viên.
- Không tự suy đoán tên condition key hoặc cấu trúc JSON; tham chiếu bảng condition keys chính thức trước khi đưa vào môi trường thật.
- Thay đổi từng điều kiện trong môi trường lab, thử cả đường ALLOW lẫn DENY để tránh vô tình khóa luồng vận hành.

## 10. Role session, thời hạn và session policy

Sau khi `AssumeRole` thành công, STS cấp bộ credentials có thời hạn. Các thuộc tính cần biết:

| Thành phần | Ý nghĩa | Thực hành |
|---|---|---|
| `RoleArn` | Role được yêu cầu đảm nhận | Dùng ARN chính xác, không chọn đại tên role |
| `RoleSessionName` | Tên phiên giúp phân biệt request/điều tra log | Dùng tên ngắn, ổn định theo hệ thống và gắn nguồn gọi |
| `DurationSeconds` | Thời hạn yêu cầu của STS credentials | Mặc định API thường 3.600 giây; tối thiểu 900 giây và bị giới hạn bởi max duration của role |
| `Policy` (không bắt buộc) | Session policy thu hẹp quyền ở lần assume | Chỉ cho phép giao quyền tối thiểu cần trong phiên |
| `Credentials` | AccessKey ID, AccessKey secret, SecurityToken và Expiration | Giữ bí mật cả ba yếu tố và làm mới trước khi hết hạn |

**Ví dụ thu hẹp quyền phiên:** role có quyền đọc toàn bộ object của bucket `demo-audit-oss-2026`, nhưng phiên này chỉ cần đọc đường dẫn `reports/2026/*`. Truyền session policy:

```json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": "oss:GetObject",
      "Resource": "acs:oss:*:*:demo-audit-oss-2026/reports/2026/*"
    }
  ]
}
```

Khi có session policy này, phiên không được tự động giữ quyền liệt kê object nếu session policy không cho phép hành động liệt kê. Cũng không thể dùng `Policy` để cấp `oss:DeleteObject` nếu role vốn không có quyền xóa.

Mỗi STS token hợp lệ tới lúc hết hạn được trả về; phát hành token mới **không tự động làm hết hiệu lực** token cũ. Khi nghi ngờ token bị lộ, cần kích hoạt quy trình xử lý sự cố và thu hồi quyền theo tài liệu STS/RAM mới nhất, chứ không chỉ đổi tên session.

## 11. Những lỗi cấu hình dễ gặp

| Triệu chứng | Nguyên nhân thường gặp | Cách xác minh và xử lý |
|---|---|---|
| `You are not authorized to do this action` ngay tại `AssumeRole` | Caller thiếu `sts:AssumeRole` hoặc resource ARN sai | Mở permission policy của caller và đối chiếu ARN role đích |
| Có policy `sts:AssumeRole` nhưng vẫn lỗi | `Principal` ở trust policy không khớp user/role/account nguồn | Mở **Trust Policy** role đích, đối chiếu Account ID, loại `user/` hoặc `role/`, tên và case |
| Alice assume được role A nhưng không vào được role B | Role chaining thiếu caller policy trên role A hoặc trust trên role B | Kiểm `sts:AssumeRole` của role A, rồi `Principal` của role B |
| Console **Switch Identity** không tìm ra role | Nhập nhầm ID account đích, alias hoặc role name | Xác minh role ARN và tên ở RAM console account sở hữu role |
| `AssumeRole` thành công nhưng `GetObject` bị `AccessDenied` | Role chưa được gắn quyền OSS, sai bucket ARN, session policy chặn hoặc có Deny | Xem permission policy của role, session policy, bucket policy và guardrail |
| User đọc OSS được dù không assume role | User nguồn có policy OSS trực tiếp | Kiểm lại `GetCallerIdentity` và quyền của danh tính đang ký request |
| Dùng AccessKey chủ tài khoản gọi `AssumeRole` bị lỗi | Alibaba Cloud account không phải principal hợp lệ để trực tiếp gọi API này | Dùng RAM user/role được cấp quyền, không dùng root |
| Service role ECS không thể bị user assume trực tiếp | Trust policy chỉ chứa `Principal.Service` | Dùng cơ chế instance role cho workload; không nới trust chỉ để tiện thử |
| STS token hoạt động rồi hết hạn | `Expiration` đã đến, ứng dụng không làm mới credentials | Dùng SDK credential provider phù hợp, làm mới theo hạn token |
| Đối tác được assume nhiều role hơn dự kiến | Caller có policy rộng và target role tin cậy cả account | Thu hẹp `sts:AssumeRole.Resource` và `Principal.RAM`; kiểm deny/guardrail |

Khi phân tích lỗi, bắt đầu từ câu hỏi: **“Không lấy được token hay đã có token nhưng API đích bị từ chối?”** Nếu thất bại ở `AssumeRole`, tập trung caller permission và trust policy. Nếu đã lấy được token, tập trung role permission, session policy và quyền của tài nguyên.

## 12. Kiểm toán, thay đổi trust và thu hồi quyền

Việc cấp/truy cập thông qua role là hành động có thể truy vết. **ActionTrail** có thể cung cấp thông tin cho các thao tác API như `AssumeRole`, quản lý RAM role và thay đổi policy, tùy cấu hình và khả năng lưu giữ sự kiện. Khi điều tra:

1. Ghi lại `RoleArn`, `RoleSessionName`, Account ID nguồn/đích, thời điểm UTC, thao tác API và mã lỗi; không lưu token/secret.
2. Xác minh caller thực sự là user/role nào; tránh kết luận chỉ từ tên hiển thị trên giao diện.
3. Đối chiếu thay đổi trust policy và permission policy gần thời điểm xảy ra sự cố.
4. Kiểm tra các sự kiện hoạt động trên OSS/ECS/RDS thực hiện bởi role session sau khi assume.
5. Nếu sử dụng role chaining, duy trì quy tắc đặt session name và cơ chế source identity/truy vết được hỗ trợ để nối chuỗi danh tính.

**Khi thu hồi quyền:** có thể gỡ `sts:AssumeRole` của caller hoặc xóa principal khỏi trust policy của role đích để chặn **những lần assume mới**. Tuy nhiên các STS token đã cấp có thể tiếp tục tồn tại tới khi hết hạn; khi cần ứng phó lộ token, tuân theo quy trình thu hồi quyền token của Alibaba Cloud (ví dụ thay đổi/thu hồi permission của role hoặc biện pháp được hỗ trợ cho sự cố khẩn cấp). Không giả định xóa trust principal sẽ ngay lập tức vô hiệu hóa mọi session cũ.

Thay đổi trust policy trên role đang được ECS, pipeline hoặc nhân viên sử dụng có thể gây gián đoạn. Trong production nên xét phạm vi phụ thuộc và kiểm thử trước khi cập nhật.

## 13. Nguyên tắc thiết kế quyền đảm nhận role an toàn

1. **Chỉ tin cậy principal cần thiết:** dùng ARN user/role cụ thể khi có thể; tránh `:root` của cả account nếu không thật sự cần.
2. **Giới hạn policy phía caller:** `sts:AssumeRole` với ARN role đích cụ thể, tránh `Resource: "*"` và quyền assume mọi role.
3. **Giới hạn permission phía role:** chỉ action và resource phục vụ một nhiệm vụ; tách role `test`/`staging`/`production`.
4. **Ưu tiên temporary credentials:** workload dùng role phù hợp; không đưa credentials vào source code, image, log hoặc kho lưu trữ tài liệu.
5. **Sử dụng session policy khi có nhiều mức truy cập:** phiên cụ thể được thu hẹp theo khách hàng, prefix hoặc tác vụ.
6. **Kiểm chứng hai đường:** test một hành động **ALLOW** và ít nhất một hành động **DENY** bằng đúng danh tính đã assume.
7. **Rà soát và kiểm toán định kỳ:** kiểm tra principal cũ, role không sử dụng, quyền vượt nhu cầu và dấu vết role chaining.
8. **Duy trì biện pháp khôi phục:** cân nhắc vòng đời tài khoản người gọi, policy bị sửa, token hết hạn và người chịu trách nhiệm xử lý `AccessDenied`.

Để kiểm soát rủi ro chi phí và vận hành, có thể tách một role chỉ đọc hóa đơn/giám sát và một role vận hành hạ tầng. RAM role không trực tiếp giới hạn chi phí; nó chỉ hạn chế khả năng thực hiện các API có thể tạo/xóa tài nguyên hoặc phát sinh chi phí.

## 14. Bài tập củng cố

**Tình huống:** Công ty có tài khoản `Dev` (A) và `Prod` (B). DevOps của A cần quan sát log ứng dụng trên B trong vòng 15 phút để phân tích một lỗi Spring Boot. Người này **không** được sửa ECS, xóa OSS, cấp quyền RAM hay thay đổi RDS.

**Nhiệm vụ:**

1. Vẽ sơ đồ `user/role nguồn → STS AssumeRole → role đích → Log Service` và ghi rõ vị trí từng policy.
2. Đề xuất trust policy chỉ tin cậy RAM user hoặc role chuyên trách từ A. Giải thích vì sao không nên mặc định tin cậy `acs:ram::<ACCOUNT_A>:root`.
3. Viết identity-based policy ở A chỉ cho `sts:AssumeRole` trên đúng ARN role quan sát `prod-log-observer` của B.
4. Mô tả permission policy gắn role ở B, chỉ cấp các API đọc log cần thiết trên resource scope phù hợp; tra cứu chính xác quyền SLS theo tài nguyên thật khi triển khai.
5. Dùng `DurationSeconds` bằng `900` cho phiên API thử nghiệm; kiểm tra người gọi bằng `GetCallerIdentity`.
6. Lập bảng thử ít nhất bốn ca: user đúng + trust đúng; user thiếu policy; user không trong trust; session đủ quyền đọc nhưng bị chặn khi sửa/xóa.
7. Mô tả cách thu hồi khả năng assume mới và cách ứng phó nếu token của phiên còn thời hạn bị lộ.

**Tiêu chí đạt:**

| Tiêu chí | Bằng chứng mong đợi |
|---|---|
| Giải thích đúng hai phía `Allow` | Sơ đồ và hai policy gắn đúng phía |
| Phân biệt trust/role permissions | Có policy riêng cho quyền đọc log của role |
| Kiểm soát principal cụ thể | Không cho toàn account nguồn assume mặc định |
| Duy trì thời hạn và truy vết | Có `RoleSessionName`, `DurationSeconds`, `GetCallerIdentity` |
| Kiểm tra quyền tối thiểu | Có các tình huống ALLOW/DENY và lý giải kết quả |
| Thu hồi an toàn | Phân biệt chặn assume mới với xử lý token đã phát hành |

### Câu hỏi tự kiểm tra

1. **Role có trust policy tin cậy Alice; Alice không có `sts:AssumeRole`. Alice vào được không?** Không. Trust policy là một vế; caller vẫn cần được cấp quyền `sts:AssumeRole` lên role đó.
2. **Alice có quyền `sts:AssumeRole` trên role R nhưng `Principal` của R chỉ tin cậy Bob. Điều gì xảy ra?** `AssumeRole` bị từ chối.
3. **Alice đã assume R. Yêu cầu OSS được xét theo quyền của Alice hay R?** Theo quyền của role session R (và các kiểm soát liên quan), không cộng tự động với quyền gốc của Alice.
4. **`Principal.RAM = acs:ram::<ACCOUNT_ID>:root` có cho root account gọi API `AssumeRole` không?** Không. Nó biểu thị các RAM principal thuộc account được tin cậy, không biến root thành caller hợp lệ.
5. **`ram:PassRole` có thay `sts:AssumeRole` không?** Không. PassRole liên quan đến giao/gán role cho dịch vụ, còn AssumeRole là hành động nhận STS credentials để đóng vai role.
6. **Có thể dùng session policy để cấp thêm `oss:DeleteObject` dù role chỉ có `oss:GetObject` không?** Không. Session policy chỉ giới hạn thêm quyền của role.
7. **Gỡ principal khỏi trust policy có làm toàn bộ STS token cũ tự hết hạn ngay không?** Không được giả định như vậy; phải xử lý session đã cấp theo cơ chế thu hồi/ứng cứu phù hợp.

## 15. Tài liệu chính thức để tra cứu

Các đường dẫn dưới đây thuộc Alibaba Cloud Documentation Center. Tên màn hình, action, phạm vi ARN và điều kiện có thể thay đổi theo phiên bản; trước khi áp dụng cho production cần kiểm tra hướng dẫn của dịch vụ và tài khoản thực tế.

1. [RAM — RAM role overview](https://www.alibabacloud.com/help/en/ram/user-guide/ram-role-overview): khái niệm role, trust policy, session, role chaining và permission policy.
2. [RAM — Assume a RAM role](https://www.alibabacloud.com/help/en/ram/user-guide/assume-a-ram-role): điều kiện assume, console Switch Identity, CLI/SDK và token duration.
3. [RAM — How RAM evaluates policies when a role is assumed](https://www.alibabacloud.com/help/en/ram/policy-evaluation-process-of-assuming-a-ram-role): lý do cả identity-based policy và trust policy đều phải cho phép.
4. [RAM — Modify the trust policy of a RAM role](https://www.alibabacloud.com/help/en/ram/user-guide/edit-the-trust-policy-of-a-ram-role): JSON principal cho account, user, role, ECS service và federation.
5. [RAM — Create a RAM role for a trusted Alibaba Cloud account](https://www.alibabacloud.com/help/en/ram/user-guide/create-a-ram-role-for-a-trusted-alibaba-cloud-account): các bước tạo role cùng tài khoản hoặc cross-account.
6. [RAM — FAQ about RAM roles and STS tokens](https://www.alibabacloud.com/help/en/ram/support/faq-about-ram-roles-and-sts-tokens): lỗi `AssumeRole`, session policy, thời hạn token và xử lý khi token bị lộ.
7. [RAM — Resource authorization reference](https://www.alibabacloud.com/help/en/ram/api-ram): action và định dạng ARN trong permission policy.
8. [RAM — Cross-account access by using a RAM role](https://www.alibabacloud.com/help/en/ram/use-cases/use-a-ram-role-to-grant-permissions-across-alibaba-cloud-accounts): ủy quyền và thu hồi quyền giữa tài khoản.

Sau bài này, người học cần nhận ra ba phạm vi độc lập trong một quyền truy cập thông qua RAM role: **caller nào được phép gọi `AssumeRole`**, **role đích tin cậy ai**, và **session của role được thao tác gì**. Chỉ khi xác định đúng cả ba, hệ thống mới có thể cấp quyền tạm thời có kiểm soát cho con người, ứng dụng và môi trường nhiều tài khoản trên Alibaba Cloud.
