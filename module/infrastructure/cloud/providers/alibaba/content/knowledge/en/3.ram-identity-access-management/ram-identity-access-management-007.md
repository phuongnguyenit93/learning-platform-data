# Phân quyền truy cập tài nguyên giữa các tài khoản trên Alibaba Cloud

Trong module **CLOUD_PROVIDERS_ALIBABA**, người học xây dựng và vận hành ứng dụng trên Alibaba Cloud từ tài khoản, RAM, VPC, ECS, OSS, cơ sở dữ liệu đến container, serverless và tích hợp sự kiện. Khi tổ chức chia hệ thống thành nhiều tài khoản để cô lập môi trường, trách nhiệm và chi phí, vẫn xuất hiện nhu cầu truy cập có kiểm soát **từ một tài khoản đến tài nguyên của tài khoản khác**. Bài học thuộc chương **Danh tính và phân quyền RAM** này giải thích cơ chế cấp quyền đó, từ nguyên lý đến một ví dụ có thể kiểm chứng.

Tình huống trung tâm: đội vận hành ở **Tài khoản A** cần đọc log trong OSS bucket của **Tài khoản B**. Thay vì chia sẻ AccessKey lâu dài của B, quản trị viên B tạo một **RAM role** có quyền đọc bucket; danh tính được cho phép ở A sẽ **assume role** và nhận thông tin xác thực **STS tạm thời** để truy cập.

> Hai tầng cần phân biệt: **quyền giả định role** (ai được phép nhận vai trò) và **quyền của role** (sau khi nhận vai trò, được thao tác trên tài nguyên nào). Cả hai phải được cấu hình đúng; kết nối mạng, bucket policy và điều kiện dịch vụ cũng có thể ảnh hưởng kết quả cuối cùng.

## 1. Mục tiêu học tập

Hoàn thành bài này, bạn có thể:

- Mô tả mô hình **source account / target account**, danh tính nguồn, RAM role đích, **trust policy**, **identity policy** và **STS token**.
- Giải thích hai bước cho phép `sts:AssumeRole`, đồng thời phân biệt trust policy với policy cấp quyền truy cập OSS/ECS/RDS.
- Tạo một cấu hình minh họa quyền **chỉ đọc một OSS bucket** xuyên tài khoản, hạn chế phạm vi ARN theo nguyên tắc đặc quyền tối thiểu.
- Hiểu cách truy cập bằng **Switch Identity** trong console và bằng Alibaba Cloud CLI/SDK với temporary credentials.
- Phân biệt **RAM role cross-account**, **OSS bucket policy**, **CloudSSO** và **kết nối mạng liên VPC**.
- Xác minh danh tính thực thi, kiểm tra trường hợp thành công/thất bại và thiết kế quy trình thu hồi, giám sát, rà soát quyền.

## 2. Bài toán quản trị nhiều tài khoản

Một doanh nghiệp có thể chia tài khoản như sau:

| Tài khoản | Mục đích | Ví dụ tài nguyên |
| --- | --- | --- |
| `platform-shared` (A) | Chứa người vận hành và các công cụ quản trị tập trung | Danh tính RAM, hệ thống CI/CD, giám sát |
| `application-prod` (B) | Chạy hệ thống production | ECS, RDS, OSS bucket log, VPC |
| `application-dev` (C) | Phát triển và kiểm thử | ECS thử nghiệm, OSS và database không chứa dữ liệu thật |

Nếu một người ở A cần đọc log OSS của B, **tài khoản A không tự nhiên sở hữu hay được sử dụng tài nguyên B**. Chủ sở hữu bucket vẫn là B, còn A phải có cách được B ủy quyền. Yêu cầu thực tế thường gồm:

1. Người được cấp quyền phải có danh tính xác định; không chia sẻ mật khẩu hoặc AccessKey của chủ tài khoản B.
2. Chỉ được đọc bucket log đã chọn; không xóa object, thay đổi bucket policy hay đọc các bucket khác.
3. Có thể thu hồi quyền mà không cần thay đổi thông tin đăng nhập của cả công ty.
4. Nhật ký phải giúp truy vết **ai** dùng role, **vào lúc nào** và **thực hiện hành động nào**.
5. Nếu là ứng dụng tự động, phải có cách làm mới credential để phiên không bị gián đoạn khi STS hết hạn.

**RAM role** là danh tính ảo có policy nhưng **không có mật khẩu và AccessKey dài hạn**. Một principal được tin cậy có thể giả định role để nhận phiên quyền tạm thời. Các role có thể được giả định bởi RAM user, RAM role khác hoặc các principal phù hợp từng loại role.

### Thuật ngữ quan trọng

| Thuật ngữ | Diễn giải |
| --- | --- |
| **Source account** | Tài khoản đang chứa danh tính gốc thực hiện yêu cầu truy cập, trong ví dụ là A. |
| **Target/resource account** | Tài khoản sở hữu role và tài nguyên mục tiêu, trong ví dụ là B. |
| **Principal** | Danh tính gọi API, ví dụ RAM user ở A hoặc một RAM role ở A. |
| **RAM role** | Danh tính tạm được giả định, có ARN và policy riêng tại tài khoản đích. |
| **Trust policy** | Chính sách **gắn với RAM role**, quy định những principal nào được quyền giả định role và có thể kèm điều kiện. |
| **Caller identity policy** | Chính sách **gắn với RAM user/role nguồn**, cho phép gọi `sts:AssumeRole` lên ARN role đích. |
| **Role permission policy** | Chính sách **gắn với RAM role đích**, quy định những thao tác thực tế như `oss:GetObject` hoặc `ecs:DescribeInstances`. |
| **STS (Security Token Service)** | Dịch vụ phát hành bộ credential tạm thời khi yêu cầu assume role hợp lệ. |
| **Role session** | Phiên có `RoleSessionName` và thời hạn; hành động bằng credential tạm thời được thực thi với danh tính role. |
| **Resource-based policy** | Chính sách gắn trực tiếp với tài nguyên, ví dụ OSS bucket policy, có thể cho phép/từ chối principal từ tài khoản khác. |

## 3. Hai tầng ủy quyền và luồng AssumeRole

### 3.1. Những điều kiện phải thỏa mãn

Với thao tác **AssumeRole** thông thường từ RAM user/role ở A đến role ở B, RAM đánh giá đồng thời:

1. **Danh tính nguồn ở A** có policy cho phép action `sts:AssumeRole` trên **ARN role của B**.
2. **Trust policy của role tại B** có `Principal` khớp danh tính ở A và cho phép action `sts:AssumeRole`, đồng thời thỏa các điều kiện kèm theo.

Nếu một trong hai điều kiện không đạt, lời gọi AssumeRole bị từ chối. Sau khi được cấp STS, **policy của role B** và các chính sách, điều kiện liên quan đến tài nguyên quyết định quyền đọc/ghi thực tế. Một session policy tùy chọn trong `AssumeRole` có thể **giới hạn thêm**, không được mở rộng vượt quyền của role.

~~~mermaid
sequenceDiagram
    participant U as "RAM user/role ở A"
    participant STS as "Alibaba Cloud STS"
    participant R as "RAM role ở B"
    participant OSS as "OSS bucket ở B"
    U->>STS: AssumeRole(RoleArn B, RoleSessionName)
    STS->>U: Kiểm tra identity policy ở A
    STS->>R: Kiểm tra trust policy của role B
    alt Cả hai cho phép
        STS-->>U: Temporary AccessKey ID + Secret + SecurityToken + Expiration
        U->>OSS: Gọi API với credential STS của role B
        OSS->>OSS: Kiểm tra policy của role, bucket policy và điều kiện khác
        OSS-->>U: Kết quả Allow hoặc AccessDenied
    else Bị từ chối
        STS-->>U: AccessDenied / lỗi AssumeRole
    end
~~~

Điểm cần nhớ:

- **Được assume role không đồng nghĩa có quyền đọc OSS**. Một role mới tạo **chưa có quyền tài nguyên** cho đến khi được gắn access policy.
- **Được phép đọc OSS không đồng nghĩa được assume role**. Role B có thể có `oss:GetObject` nhưng principal ở A không được trust.
- Khi thực hiện yêu cầu bằng STS của role B, quyền sử dụng là **quyền của role B** (cộng các giới hạn session/resource), không phải tự động hợp nhất toàn bộ quyền của RAM user A và role B.
- **Tài khoản gốc (root account)** không trực tiếp gọi `AssumeRole` bằng API theo cơ chế này; phải sử dụng RAM user hoặc RAM role phù hợp. ARN `...:root` trong trust policy là cách chỉ **phạm vi tin cậy của tài khoản**, không phải hướng dẫn đăng nhập root rồi assume role.

### 3.2. Hai loại policy có cấu trúc khác nhau

| Thành phần | Nằm ở đâu? | Chứa gì? | Dùng khi nào? |
| --- | --- | --- | --- |
| **Trust policy** | RAM role của B | `Principal`, `Action: sts:AssumeRole` và `Condition` tùy chọn | STS quyết định **ai được giả định role**. |
| **Caller permission policy** | RAM user/role ở A | `Action: sts:AssumeRole`, `Resource` là ARN role ở B | STS quyết định **người gọi có được yêu cầu role đó không**. |
| **Role permission policy** | RAM role của B | `Action` theo dịch vụ, `Resource` là tài nguyên được thao tác, `Condition` | Sau khi assume role, dịch vụ xác định **role được làm gì**. |

Đây là ba chính sách **khác chức năng**. Lỗi phổ biến là thêm `oss:GetObject` vào trust policy, hoặc thêm `Principal` vào identity-based policy của RAM user; cả hai đều xuất phát từ việc nhầm chính sách tin cậy với chính sách quyền.

## 4. Ví dụ hoàn chỉnh: Account A chỉ đọc một OSS bucket của Account B

Các giá trị bên dưới là **dữ liệu minh họa**, không phải thông tin của tài khoản thật:

| Thuộc tính | Giá trị ví dụ |
| --- | --- |
| Source account A ID | `1111111111111111` |
| Source principal A | RAM user `audit-reader` |
| Target account B ID | `2222222222222222` |
| Target RAM role | `cross-account-oss-reader` |
| ARN role đích | `acs:ram::2222222222222222:role/cross-account-oss-reader` |
| OSS bucket tại B | `demo-b-audit-logs` (chỉ ví dụ; tên bucket thật phải hợp lệ và duy nhất) |
| Quyền cần cấp | Liệt kê object và tải nội dung object trong bucket; không được sửa/xóa |

### 4.1. Bước 1 — Tại B, tạo RAM role được A tin cậy

Người quản trị RAM trong tài khoản B mở **RAM Console → Identities → Roles → Create Role**, chọn principal type là **Cloud Account** và chỉ định **Other Account** với ID tài khoản A. Đặt tên role `cross-account-oss-reader`.

Khi cần giới hạn principal **cụ thể** ở A, chỉnh **trust policy** của role tại B theo ví dụ:

~~~json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": "sts:AssumeRole",
      "Principal": {
        "RAM": [
          "acs:ram::1111111111111111:user/audit-reader"
        ]
      }
    }
  ]
}
~~~

Ý nghĩa:

- `Principal.RAM` chỉ RAM user `audit-reader` thuộc A. **Chỉ danh tính này** (nếu còn thỏa các điều kiện khác) được phép assume role.
- `Action: sts:AssumeRole` là thao tác tin cậy; policy không cấp quyền OSS.
- Trust policy được cấu hình **ở B**, không đặt trong RAM user A.
- `Version: "1"` và cấu trúc `Statement` tuân theo cú pháp RAM policy.

**Biến thể cần thận trọng:** thay ARN user bằng `acs:ram::1111111111111111:root` sẽ cho phép **các danh tính RAM thuộc A** đáp ứng quyền gọi `sts:AssumeRole` có cơ hội assume role. Đây là tin cậy ở cấp tài khoản nguồn; không phải cấp quyền cho mỗi người riêng lẻ và không có nghĩa root account tự gọi AssumeRole. Để hạn chế phạm vi, ưu tiên ARN của **user/role cụ thể** và các điều kiện trust phù hợp.

**Ghi chú về A sử dụng RAM role thay vì RAM user:** có thể đặt `Principal.RAM` là ARN của một RAM role nguồn, ví dụ `acs:ram::1111111111111111:role/platform-operator`. Khi đó phải cấp `sts:AssumeRole` cho **role nguồn** và xét thêm quy tắc **role chaining**, gồm giới hạn thời lượng phiên.

### 4.2. Bước 2 — Tại B, gắn quyền OSS tối thiểu lên role

Tạo **custom RAM policy** ở B với tác vụ liệt kê và đọc object của một bucket cụ thể:

~~~json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": [
        "oss:ListObjects"
      ],
      "Resource": [
        "acs:oss:*:*:demo-b-audit-logs"
      ]
    },
    {
      "Effect": "Allow",
      "Action": [
        "oss:GetObject"
      ],
      "Resource": [
        "acs:oss:*:*:demo-b-audit-logs/*"
      ]
    }
  ]
}
~~~

Gắn policy này vào RAM role `cross-account-oss-reader` ở B.

Giải thích từng ARN:

- `acs:oss:*:*:demo-b-audit-logs` trỏ tới **bucket**, dùng cho `ListObjects`.
- `acs:oss:*:*:demo-b-audit-logs/*` trỏ tới **object trong bucket**, dùng cho `GetObject`.
- Policy không có `oss:PutObject`, `oss:DeleteObject` hoặc quyền quản trị bucket nên không **tự cấp** các thao tác đó.
- Dùng `oss:*` hoặc `AliyunOSSFullAccess` để “thử cho nhanh” có thể cấp quá nhiều quyền, không đáp ứng yêu cầu read-only.
- Với giao diện **OSS Console**, ngoài quyền nghiệp vụ trên còn có thể cần API đọc hỗ trợ. Cần xem API bị từ chối rồi bổ sung **đúng quyền tối thiểu**, không mặc định chuyển sang full access.
- Nếu bucket có **bucket policy** hoặc điều kiện bảo mật (mạng, mã hóa, khóa KMS...) ảnh hưởng yêu cầu, vẫn phải đáp ứng các điều kiện đó.

### 4.3. Bước 3 — Tại A, cho phép principal AssumeRole đích

Tạo **custom RAM policy** gắn cho `audit-reader` tại tài khoản A:

~~~json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": "sts:AssumeRole",
      "Resource": "acs:ram:*:2222222222222222:role/cross-account-oss-reader"
    }
  ]
}
~~~

ARN trong `Resource` chỉ role của B mà user A được assume. Cú pháp `acs:ram:*:<account-id>:role/<role-name>` dùng wildcard ở vị trí Region theo ví dụ RAM policy chính thức; khi gọi API, tham số `RoleArn` dùng ARN role chính xác `acs:ram::2222222222222222:role/cross-account-oss-reader`.

**Không nhất thiết dùng** system policy `AliyunSTSAssumeRoleAccess` trong môi trường production vì chính sách đó cho phép gọi `sts:AssumeRole` trên phạm vi **mọi RAM role** mà trust policy cho phép. Custom policy nêu trên giới hạn quyền gọi vào **một role đích**.

Tới đây, luồng cấp quyền đã có đầy đủ:

~~~text
Tài khoản A (nguồn)                        Tài khoản B (đích)
RAM user audit-reader                      RAM role cross-account-oss-reader
  └─ Identity policy:                       ├─ Trust policy: tin cậy audit-reader ở A
     sts:AssumeRole trên role B             └─ Permission policy:
           |                                   oss:ListObjects / oss:GetObject
           +----------- STS ----------------->  trên demo-b-audit-logs
                         |
                         v
               Temporary credentials của role B
                         |
                         v
                 OSS bucket thuộc B
~~~

### 4.4. Bước 4 — Đăng nhập/sử dụng role

**Cách A — Console (tương tác):** RAM user `audit-reader` đăng nhập tài khoản A, mở phần thông tin tài khoản và chọn **Switch Identity**. Nhập **Account ID của B** và tên role `cross-account-oss-reader`. Sau khi chuyển, giao diện và lệnh dịch vụ được thực thi theo quyền của role B. Ghi nhớ người dùng có thể cần quyền đọc phụ trợ để sử dụng OSS Console, dù SDK chỉ cần các API OSS nghiệp vụ.

**Cách B — Alibaba Cloud CLI (trong môi trường thực hành):**

~~~bash
# CLI phù hợp hỗ trợ profile RamRoleArn.
aliyun configure --profile AuditToB --mode RamRoleArn

# Nhập thông tin theo lời nhắc; dùng credential của A có quyền AssumeRole.
# Ram Role Arn:
# acs:ram::2222222222222222:role/cross-account-oss-reader
# Role Session Name: audit-reader-lab
# Expired Seconds: 900

# Xác minh danh tính được sử dụng THỰC SỰ.
aliyun sts GetCallerIdentity --profile AuditToB
~~~

Lời gọi `GetCallerIdentity` phải cho thấy đang sử dụng **role B** (thường hiển thị ARN của assumed role/session), trước khi thử đọc OSS bucket. Cấu hình `RamRoleArn` giúp CLI tự thực hiện assume role và lấy credential tạm thời để gọi API. Ví dụ này dùng AccessKey của RAM user nguồn để hướng dẫn cấu hình CLI; trong hệ thống thật nên ưu tiên định danh liên kết, role của workload hoặc cách quản lý credential không nhúng bí mật vào mã nguồn.

**Cách C — SDK/API:** một identity ở A gọi **STS `AssumeRole`** với `RoleArn`, `RoleSessionName` và thời lượng mong muốn; nếu thành công nhận:

~~~json
{
  "Credentials": {
    "AccessKeyId": "<temporary-access-key-id>",
    "AccessKeySecret": "<temporary-access-key-secret>",
    "SecurityToken": "<temporary-security-token>",
    "Expiration": "<expiration-in-utc>"
  }
}
~~~

Đây là **cấu trúc rút gọn minh họa** của kết quả STS, không phải toàn bộ response thực tế. Ứng dụng phải truyền đủ **bộ ba** `AccessKeyId`, `AccessKeySecret`, `SecurityToken` vào SDK credential provider phù hợp; chỉ dùng hai trường AccessKey mà thiếu security token sẽ không hợp lệ. Cần làm mới token trước khi hết hạn và tuyệt đối không ghi log token hoặc secret.

**Không chạy** policy ví dụ bằng thông tin tài khoản giả. Thay ID, bucket, role bằng dữ liệu hợp lệ trong môi trường thực hành đã được ủy quyền.

### 4.5. Bước 5 — Thử trường hợp được phép và bị từ chối

Kiểm thử quyền thành công là **một phép thử dương tính** và **một phép thử âm tính**:

| Thử nghiệm | Kết quả kỳ vọng |
| --- | --- |
| `audit-reader` ở A assume role của B | STS cấp credential tạm thời nếu đủ hai điều kiện `AssumeRole`. |
| Dùng credential role B gọi `sts:GetCallerIdentity` | Trả về danh tính assumed role/session của B. |
| Liệt kê object trong `demo-b-audit-logs` | Thành công nếu bucket và các điều kiện liên quan cho phép. |
| Tải object tồn tại trong `demo-b-audit-logs` | Thành công nếu policy và điều kiện tài nguyên cho phép. |
| Upload hoặc xóa object trong bucket | **AccessDenied** khi không có quyền khác bổ sung. |
| Đọc object từ bucket khác của B | **AccessDenied** khi không có quyền khác bổ sung. |
| RAM user khác của A không được trust thử assume role | `AssumeRole` bị từ chối. |
| Xóa quyền `sts:AssumeRole` của `audit-reader` ở A rồi thử xin token mới | `AssumeRole` bị từ chối. |

Có thể kiểm tra bằng OSS SDK/`ossutil` với credential STS tương ứng. Lệnh cụ thể phụ thuộc phiên bản công cụ; trước khi kết luận thiếu quyền cần phân biệt **API đang dùng**, **resource ARN**, **tài khoản sở hữu bucket**, **Region/endpoint OSS** và **loại credential thực thi**.

## 5. Chính sách tin cậy rộng, ExternalId và bảo vệ nhà cung cấp dịch vụ

### 5.1. Không mở quá rộng Principal

Giả sử B tin cậy toàn bộ A:

~~~json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Principal": {
        "RAM": [
          "acs:ram::1111111111111111:root"
        ]
      },
      "Action": "sts:AssumeRole"
    }
  ]
}
~~~

Điều này có thể thuận tiện khi A chịu trách nhiệm tự quản lý người dùng/role được phép truy cập B. Tuy nhiên, về quản trị, B đã mở một **ranh giới tin cậy lớn hơn**: các principal ở A có `sts:AssumeRole` phù hợp có thể xin phiên role B. Nếu một policy nguồn mới vô tình cấp quyền `AssumeRole` quá rộng, số người có thể truy cập B tăng theo.

Với đối tác bên ngoài, ưu tiên **trust specific role ARN**, hạn chế chính xác điều kiện và quy định cách phê duyệt thay đổi. Mọi thay đổi `Principal` của role nhạy cảm cần có đánh giá và nhật ký.

### 5.2. ExternalId và các điều kiện bổ sung

Trong một số kịch bản ủy quyền cho **bên thứ ba** dùng cùng hạ tầng quản trị nhiều khách hàng, có thể yêu cầu `sts:ExternalId` trong trust policy và chuyển đúng ExternalId ở lời gọi AssumeRole. Cơ chế này giúp giảm rủi ro *confused deputy*, tức một bên bị lợi dụng quyền làm thay cho khách hàng khác. ExternalId **không phải mật khẩu thay cho xác thực**, và chỉ phát huy tác dụng khi phía B kiểm tra điều kiện tương ứng.

Ngoài ExternalId, RAM trust policy có thể hỗ trợ thêm các điều kiện phù hợp từng kịch bản như nguồn gọi, MFA hoặc SourceIdentity. Kiểm tra cú pháp, giá trị context key và mức hỗ trợ của API/CLI trước khi áp dụng; tránh tạo policy không thể assume trong production.

### 5.3. Quản lý thời lượng và nội dung session

- **`RoleSessionName`** nên mang định danh có ý nghĩa truy vết nhưng không chứa bí mật; ActionTrail có thể dùng thông tin session để hỗ trợ điều tra.
- **`DurationSeconds`** cần phù hợp nhu cầu công việc và giới hạn role. STS token có ngày hết hạn; credential cũ không tự gia hạn.
- Với **role chaining** (role A assume role B), có quy tắc giới hạn thời lượng khác với assume trực tiếp. Không giả định mọi phiên đều được 12 giờ.
- Tham số **`Policy`** (session policy) khi assume role giúp giảm phạm vi quyền của một session: quyền có hiệu lực là phần giao giữa role policy và session policy, cùng các điều kiện liên quan.
- Nếu STS token bị lộ, áp dụng quy trình ứng phó và biện pháp thu hồi token theo tính năng RAM/STS hỗ trợ; chỉ xóa quyền gọi `AssumeRole` để chặn **token mới** không bảo đảm token đã phát hành sẽ hết hiệu lực tức thì.

## 6. Khi nào dùng RAM role, bucket policy, CloudSSO hoặc chia sẻ mạng?

Đây là các cơ chế giải quyết những bài toán gần nhau nhưng khác lớp.

| Cơ chế | Phù hợp nhất với | Kiểm soát chính | Điều cần tránh nhầm |
| --- | --- | --- | --- |
| **Cross-account RAM role + STS** | User, role hoặc ứng dụng ở A cần dùng quyền giới hạn với nhiều loại tài nguyên của B | Trust policy, quyền `sts:AssumeRole` ở A, policy của role B | Role tạo ở B không đồng nghĩa A được assume; token tạm thời phải được dùng đúng. |
| **OSS bucket policy** | Muốn cấp hoặc hạn chế quyền OSS trực tiếp ở cấp bucket, kể cả principal ở tài khoản khác | Resource-based policy gắn tại bucket, xét với các policy liên quan | Không tự tạo quyền đọc ECS/RDS; cần cú pháp principal phù hợp loại danh tính. |
| **CloudSSO + Resource Directory** | Doanh nghiệp quản lý user/group và đăng nhập nhiều tài khoản RD theo chuẩn tập trung | Access configuration, access assignment, provisioning vào tài khoản | Giải quyết truy cập của **con người** trong mô hình quản trị tổ chức; không thay mọi use case role-to-role hoặc workload. |
| **VPC Peering / CEN / PrivateLink / network access** | Dịch vụ giữa các VPC/Region cần kết nối private | Đường đi gói tin, route, security group, DNS, ACL | Kết nối mạng không tự cấp quyền IAM; IAM cũng không tự tạo đường truyền mạng. |
| **Service/workload role** | ECS, container hoặc function cần gọi API an toàn | Danh tính workload do nền tảng hỗ trợ và quyền RAM phù hợp | Không lưu AccessKey của root hoặc người vận hành trong image/source code. |

**Ví dụ kết hợp:** ECS ở A dùng một role dành cho workload để nhận credential ngắn hạn, role đó được cấp quyền `sts:AssumeRole` trên role đọc OSS ở B; role B trust role của A. Đường truy cập OSS còn tùy endpoint, route và chính sách bucket. Nếu ECS ở hai VPC khác nhau cần truy cập **IP riêng** của nhau thì cần **thiết kế kết nối mạng riêng**, dù đã có cả hai policy RAM. Truy cập OSS qua API không nhất thiết cần peering VPC; phụ thuộc endpoint và phương thức kết nối dùng thực tế.

**Trường hợp khác:** B dùng OSS bucket policy để cấp quyền trực tiếp cho một principal bên A, không dùng STS assume role. Với **assumed RAM role** trong OSS bucket policy, định dạng `Principal` có thể là `arn:sts::<uid>:assumed-role/<role-name>/<session-name>`, khác cú pháp `acs:ram::...:role/...` của RAM trust policy. Khi áp dụng cách này, cần xem tài liệu OSS về loại principal được hỗ trợ và điều kiện chính sách; không sao chép ARN từ trust policy sang bucket policy một cách máy móc.

## 7. Kiến trúc an toàn và vận hành lâu dài

### 7.1. Thiết kế quyền theo trách nhiệm

Bài toán quản lý ứng dụng production có thể phân thành ba role đích:

| Role tại tài khoản tài nguyên B | Principal nguồn được tin cậy | Quyền mục tiêu |
| --- | --- | --- |
| `prod-observer` | Nhóm vận hành chỉ đọc hoặc role giám sát ở A | Xem metadata ECS/RDS, trạng thái và log cần thiết |
| `prod-oss-reader` | Role xử lý báo cáo ở A | Chỉ đọc object theo bucket/prefix |
| `prod-maintenance` | Role vận hành có quy trình phê duyệt ở A | Các API thay đổi cấu hình đã được giới hạn, có logging |

Tạo **role theo tác vụ** và **ARN chính xác**. Chỉ cấp quyền IAM thực sự cần, dùng điều kiện, prefix bucket và policy tài nguyên khi dịch vụ hỗ trợ. Đừng sao chép `AdministratorAccess` hoặc wildcard `*` giữa nhiều tài khoản vì sẽ vô hiệu hóa mục tiêu cô lập.

Với hạ tầng sử dụng IaC, thay đổi trust và policy phải được đưa vào review, đặt tên role nhất quán, không đưa ID/secret thật vào source code, đồng thời xác minh tài khoản đích trước khi `apply` để tránh cấp sai hướng A → B.

### 7.2. Ma trận kiểm soát cần có

| Mục cần kiểm tra | Câu hỏi giám sát |
| --- | --- |
| **Danh tính nguồn** | Ai sở hữu RAM user/role A? Có MFA/IdP hoặc cơ chế workload identity phù hợp không? |
| **Trust policy** | B tin cậy chính xác user/role nào? Có tin cậy `root` ở cấp toàn tài khoản không? |
| **Caller policy** | A có `sts:AssumeRole` chỉ trên role cần dùng hay wildcard toàn bộ account? |
| **Role permissions** | Role B được làm gì với ECS, OSS, RDS? Có quyền ghi/xóa/quản trị không cần thiết không? |
| **STS session** | Session name có khả năng truy vết? Duration phù hợp? Token có được giữ kín và refresh đúng lúc? |
| **Tài nguyên** | Bucket policy và điều kiện endpoint, mã hóa, KMS, kết nối mạng có ảnh hưởng không? |
| **Audit** | Có nhật ký STS `AssumeRole`, thao tác dịch vụ và người yêu cầu? Có cảnh báo khi thao tác bất thường? |
| **Offboarding** | Khi nhân sự hoặc đối tác dừng hợp tác, ai thu hồi trust, caller policy, phiên và credential? |

### 7.3. Nhật ký và thu hồi quyền

Đối với mỗi cross-account role:

1. Bật hoặc xác nhận cơ chế ghi nhận **ActionTrail** theo yêu cầu quản trị; phân biệt log **gọi AssumeRole** và log **sử dụng role trên tài nguyên**.
2. Dùng `RoleSessionName` gắn với người dùng, quy trình hay workload; tránh đặt tên chung chung như `test` hoặc `admin` khiến audit khó phân biệt.
3. Theo dõi thất bại `AssumeRole`, thay đổi trust policy, cấp quyền mới cho role, thao tác nhạy cảm trên OSS/RDS/ECS.
4. Rà soát định kỳ các role không còn người sở hữu, trust quá rộng, access policy không còn cần, credential dài hạn của người/ứng dụng nguồn.
5. Khi kết thúc hợp tác, gỡ `sts:AssumeRole` ở nguồn hoặc chỉnh trust ở đích để ngăn cấp token mới; xử lý các token đã phát hành theo hướng dẫn thu hồi và thời hạn còn hiệu lực; kiểm tra không còn con đường truy cập khác qua bucket policy, RAM user độc lập hoặc vai trò khác.

**Nguyên tắc phân tách nhiệm vụ:** quản trị viên tài khoản B quyết định *quyền truy cập tài nguyên thuộc B*; quản trị viên tài khoản A quyết định *ai ở A được phép yêu cầu role*. Sự phối hợp hai bên tạo ranh giới trách nhiệm rõ ràng, đồng thời khiến cấu hình sai một phía có thể làm việc truy cập thất bại.

## 8. Những lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân cần kiểm tra | Cách xử lý |
| --- | --- | --- |
| `AssumeRole` bị `AccessDenied` | RAM user/role A thiếu `sts:AssumeRole` trên ARN role B | Kiểm tra policy của caller, `Action` và `Resource` ARN chính xác. |
| Caller có `sts:AssumeRole` nhưng vẫn bị từ chối | Trust policy B không có principal A, sai ARN hoặc `Condition` chưa thỏa | Đối chiếu `Principal.RAM` và điều kiện trust. |
| Role tạo được nhưng không đọc được OSS | Chưa gắn policy OSS cho role hoặc dùng sai credential | Kiểm tra role B permission policy và kết quả `GetCallerIdentity`. |
| `ListObjects` được nhưng `GetObject` lỗi | Thiếu ARN object, permission `GetObject` hoặc điều kiện bucket | Phân biệt bucket ARN và object ARN, kiểm tra object key/prefix. |
| CLI vẫn sử dụng quyền tài khoản A | Chọn nhầm profile hoặc chưa chuyển sang assumed role | Gọi `aliyun sts GetCallerIdentity --profile ...` trước API dịch vụ. |
| OSS SDK lỗi xác thực dù STS AssumeRole thành công | Thiếu `SecurityToken`, credential hết hạn hoặc nhầm endpoint/Region | Dùng credential provider có token và refresh; xem Expiration. |
| Người khác trong A assume được role ngoài dự kiến | Trust B dùng `...:root` và caller policy ở A quá rộng | Giới hạn trust đến user/role cụ thể và caller `Resource` chính xác. |
| Có quyền IAM nhưng gọi API tới private endpoint thất bại | Mạng, DNS, VPC route, security group hoặc endpoint không phù hợp | Kiểm tra lớp mạng riêng biệt với RAM. |
| OSS console yêu cầu thêm quyền nhưng SDK `GetObject` chạy được | Console gọi thêm API đọc hỗ trợ | Xem API bị deny và cấp quyền tối thiểu khi cần. |
| Đã gỡ quyền nhưng token cũ còn sử dụng | STS đã cấp phiên trước khi thay đổi | Kiểm tra thời hạn session, quy trình revoke STS token và log liên quan. |
| Caller là role A tiếp tục assume role B bị lỗi hoặc hết phiên sớm | Thiếu quyền chaining/trust, hạn mức duration áp dụng cho role chaining | Kiểm tra role A policy, role B trust, loại session và giới hạn thời gian. |

**Thứ tự chẩn đoán:** xác nhận ai đang gọi → kiểm tra caller policy của A → kiểm tra trust policy B → kiểm tra STS đã phát hành token chưa → kiểm tra danh tính dùng trên request → kiểm tra policy role B/session/resource → kiểm tra endpoint và mạng. Quy trình này giữ được nguyên tắc đặc quyền tối thiểu, tránh mở toàn quyền chỉ vì một lỗi cấu hình.

## 9. Bài thực hành vận dụng

### Tình huống A: Nhà cung cấp giám sát đọc log sản xuất

Một công ty sử dụng tài khoản `business-prod` để chạy API trên ECS và lưu access log tại OSS. Đối tác vận hành sử dụng tài khoản `vendor-ops`. Công ty chỉ cho phép đối tác đọc prefix `logs/` trong một bucket, không được xóa/sửa log và không được xem dữ liệu khách hàng ở prefix `private/`.

**Yêu cầu thiết kế:**

1. Xác định tài khoản nguồn, tài khoản đích, principal và role đích; vẽ luồng trust → assume role → STS → OSS.
2. Đề xuất trust policy chỉ tin cậy **một role cụ thể** từ tài khoản đối tác; giải thích vì sao không nên tin cậy toàn bộ tài khoản khi phạm vi hợp đồng hẹp.
3. Viết caller policy chỉ cho phép `sts:AssumeRole` lên ARN role tại tài khoản công ty.
4. Viết role permission policy chỉ cho phép tải object ở `logs/*`; xác định cách giới hạn `ListObjects` theo prefix và kiểm tra cú pháp condition phù hợp với OSS.
5. Thiết kế phép thử chứng minh đọc `logs/example.json` thành công nhưng tải `private/customer.csv` và xóa object thất bại.
6. Mô tả cách xử lý khi một credential STS bị lộ hoặc đối tác chấm dứt hợp đồng.

### Tình huống B: CI/CD của A triển khai thay đổi cấu hình ECS tại B

Pipeline chạy ở A cần thao tác với một số ECS thuộc B. Ứng dụng sử dụng danh tính workload từ một role A và phải assume role ở B.

Hãy phân biệt **role nguồn** với **role đích**, xác định lý do cần role chaining nếu nguồn đã là assumed role, chọn hạn mức quyền `ecs:...` phù hợp tác vụ cụ thể và nêu cách tránh nhúng AccessKey dài hạn vào pipeline. Đồng thời chỉ ra IAM không tự giải quyết đường truyền mạng hoặc quyền truy cập SSH/RDP vào hệ điều hành ECS.

### Tiêu chí đánh giá

- Có đủ **ba chính sách** (trust B, caller A và permission B) với đúng vị trí, `Action`, `Resource` và `Principal`.
- Dùng **ARN và account ID rõ ràng**; phân biệt ARN RAM role với ARN OSS bucket/object.
- Không cấp `AdministratorAccess` hoặc `AliyunSTSAssumeRoleAccess` trên mọi role nếu chỉ cần một role cụ thể.
- Giải thích STS token tạm thời, cách xác minh `GetCallerIdentity` và vì sao cần refresh/thu hồi credential.
- Có kiểm thử dương tính và âm tính, phân biệt lỗi IAM với lỗi mạng/dịch vụ.
- Chỉ ra được vai trò của audit, đối soát quyền khi nhân sự thay đổi và chấm dứt hợp tác.

### Câu hỏi tự kiểm tra

1. Role B đã trust RAM user A, nhưng user A không có policy `sts:AssumeRole`. Kết quả và cách khắc phục?
2. User A có quyền `sts:AssumeRole` vào role B, nhưng role B chưa được gắn policy OSS. User đọc bucket được không?
3. Vì sao không nên cấp trust principal `acs:ram::A:root` nếu chỉ một ứng dụng của A cần truy cập?
4. Khi gọi OSS API bằng STS, cần những trường credential nào? Khi nào phải làm mới?
5. Khác nhau giữa OSS bucket policy và quyền đọc OSS gắn trên RAM role B?
6. Một ECS ở A có quyền RAM để gọi RDS ở B có tự kết nối được tới private IP database không?
7. Nếu thay `RoleSessionName` thành một tên chung cho mọi người dùng, điều gì xảy ra với khả năng truy vết?

**Định hướng đáp án:** (1) `AssumeRole` từ chối, cần quyền caller; (2) không, role thiếu quyền tài nguyên; (3) tăng phạm vi tin cậy và rủi ro cấu hình caller quá rộng; (4) AccessKey ID, AccessKey Secret, SecurityToken và quản lý Expiration; (5) policy ở role điều khiển quyền identity, bucket policy là resource-based policy; (6) không, cần kiểm tra mạng và quyền database; (7) audit khó phân biệt phiên và người sử dụng.

## 10. Tổng kết và tài liệu tham khảo

Để phân quyền **giữa hai tài khoản Alibaba Cloud**, hãy luôn xác định **ai gọi**, **role của tài khoản nào được giả định**, **trust policy** có chấp nhận caller không, **caller policy** có cấp `sts:AssumeRole` vào đúng role không, và cuối cùng **role permission policy** có cấp đúng thao tác trên tài nguyên hay không. STS giới hạn thời gian sử dụng quyền; bucket policy, quy tắc mạng và policy tài nguyên bổ sung vẫn cần được kiểm tra. Phân tách tài khoản giúp vận hành ECS, OSS, RDS và các dịch vụ liên quan an toàn hơn khi quyền được cấp theo tác vụ, kiểm thử và ghi nhật ký rõ ràng.

### Tài liệu chính thức của Alibaba Cloud

- [RAM — Access resources across Alibaba Cloud accounts](https://www.alibabacloud.com/help/en/ram/use-cases/use-a-ram-role-to-grant-permissions-across-alibaba-cloud-accounts)
- [RAM — Assume a RAM role](https://www.alibabacloud.com/help/en/ram/user-guide/assume-a-ram-role)
- [RAM — How RAM evaluates policies when a role is assumed](https://www.alibabacloud.com/help/en/ram/policy-evaluation-process-of-assuming-a-ram-role)
- [RAM — Create a RAM role for a trusted Alibaba Cloud account](https://www.alibabacloud.com/help/en/ram/user-guide/create-a-ram-role-for-a-trusted-alibaba-cloud-account)
- [RAM — Modify the trust policy of a RAM role](https://www.alibabacloud.com/help/en/ram/user-guide/edit-the-trust-policy-of-a-ram-role)
- [RAM — FAQ about RAM roles and STS tokens](https://www.alibabacloud.com/help/en/ram/support/faq-about-ram-roles-and-sts-tokens)
- [Alibaba Cloud CLI — RAM role credentials](https://www.alibabacloud.com/help/en/cli/ram-role-credentials)
- [OSS — Cross-account access to OSS using a RAM role](https://www.alibabacloud.com/help/en/oss/user-guide/cross-account-access-by-ram-role)
- [OSS — Bucket Policy](https://www.alibabacloud.com/help/en/oss/user-guide/oss-bucket-policy)
- [RAM — Overview of RAM policies](https://www.alibabacloud.com/help/en/ram/policy-overview)
