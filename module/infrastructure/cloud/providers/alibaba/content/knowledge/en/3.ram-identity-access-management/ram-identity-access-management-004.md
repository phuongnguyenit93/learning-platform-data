# Thiết kế quyền tối thiểu theo vai trò công việc với Alibaba Cloud RAM

## 1. Bài toán và mục tiêu

Trong một hệ thống chạy trên Alibaba Cloud, lập trình viên cần xem log và triển khai ở môi trường Dev; người vận hành cần xử lý sự cố Production; ứng dụng phải đọc tệp từ OSS; đội bảo mật cần kiểm tra hoạt động tài khoản. Nếu tất cả đều được cấp `AdministratorAccess`, bất kỳ danh tính bị lộ hoặc thao tác nhầm nào cũng có thể ảnh hưởng đến ECS, OSS, RDS, mạng và dữ liệu của toàn hệ thống.

**Quyền tối thiểu (principle of least privilege)** là nguyên tắc chỉ cấp những hành động, trên những tài nguyên, trong những điều kiện và khoảng thời gian cần thiết để hoàn thành một nhiệm vụ đã xác định. Đây là một nguyên tắc nền tảng trong chương **Danh tính và phân quyền RAM** của module **CLOUD_PROVIDERS_ALIBABA**: khi triển khai VPC, ECS, OSS, cơ sở dữ liệu, container, serverless hay tích hợp sự kiện, mỗi người và mỗi workload cần có danh tính cùng phạm vi quyền rõ ràng.

Sau bài học, người học có thể:

- Chuyển yêu cầu công việc thành ma trận **vai trò – hành động – tài nguyên – điều kiện** có thể kiểm chứng.
- Phân biệt RAM User, RAM User Group, RAM Role, system policy, custom policy, trust policy và STS.
- Viết, đọc và rà soát một RAM Policy JSON có phạm vi cụ thể.
- Thiết kế truy cập tạm thời và quyền liên tài khoản cho người vận hành, ứng dụng và CI/CD.
- Kiểm tra quyền được phép lẫn quyền phải bị từ chối, tìm nguyên nhân `AccessDenied`, thu hồi quyền không còn dùng.

Ví dụ xuyên suốt: công ty có ứng dụng **Orders** chạy trên ECS hoặc ACK, lưu báo cáo tại OSS, dùng RDS và tách môi trường `Dev` và `Production`. Có các nhóm Developer, Production Operator, Security Auditor và một pipeline CI/CD.

## 2. Từ vai trò công việc đến quyền thực tế

Một chức danh như *Developer* hoặc *DevOps* chưa đủ để cấp quyền. Cần xác định công việc cụ thể và giới hạn của nó.

| Câu hỏi thiết kế | Ví dụ đối với ứng dụng Orders |
| --- | --- |
| **Ai** cần thực hiện? | Developer thuộc nhóm Orders hoặc workload `orders-api` |
| **Làm việc gì?** | Đọc log, xem thông tin ECS, tải đối tượng báo cáo từ OSS |
| **Bằng API/action nào?** | Ví dụ `ecs:DescribeInstances`, `oss:GetObject`; tra cứu action thực tế theo dịch vụ |
| **Trên tài nguyên nào?** | Chỉ máy chủ Dev hoặc các đối tượng `reports/*` trong bucket chỉ định |
| **Ở đâu?** | Tài khoản Dev; Region/VPC theo chính sách được dịch vụ hỗ trợ |
| **Trong điều kiện nào?** | Danh tính được xác thực, phiên truy cập phù hợp, có thể có MFA/IP hoặc điều kiện Tag nếu được hỗ trợ |
| **Trong bao lâu?** | Đủ thời gian thực hiện việc; ưu tiên quyền tạm thời qua role |
| **Ai phê duyệt và rà soát?** | Chủ sở hữu ứng dụng và nhóm an ninh theo mức nhạy cảm |

Một mẫu yêu cầu quyền tốt:

> Nhóm Developer cần đọc danh sách ECS thuộc môi trường Dev và tải các báo cáo thử nghiệm từ `oss://orders-dev-reports/reports/` để điều tra lỗi. Họ không cần sửa security group, xóa OSS object, đọc dữ liệu khách hàng Production hay quản trị RAM.

Yêu cầu này có thể được chuyển thành chính sách RAM, kiểm thử và đánh giá sau khi cấp.

**Phương trình tư duy:**

```text
Quyền cần cấp =
  tập hành động tối thiểu
  + phạm vi tài nguyên cụ thể
  + điều kiện hợp lệ
  + danh tính / phiên được kiểm soát
  + thời hạn sử dụng và người chịu trách nhiệm
```

Không phải mọi dịch vụ đều cho phép giới hạn từng API đến từng resource ARN hoặc điều kiện theo cùng một cách. Khi một action bắt buộc dùng `Resource: "*"`, vẫn có thể thu hẹp bằng cách chỉ cho phép action đọc cần thiết, dùng tài khoản riêng, điều kiện được hỗ trợ và các lớp kiểm soát khác.

## 3. Các thành phần RAM cần phân biệt

| Thành phần | Công dụng | Lưu ý khi thiết kế quyền tối thiểu |
| --- | --- | --- |
| **Alibaba Cloud Account** | Chủ sở hữu tài nguyên cloud và ranh giới quản trị tài khoản | Hạn chế sử dụng danh tính tài khoản gốc cho công việc hằng ngày |
| **RAM User** | Danh tính thuộc một tài khoản, có thể dùng console và/hoặc lập trình theo cấu hình | Không cấp quyền rộng; hạn chế AccessKey dài hạn |
| **RAM User Group** | Gom người dùng có cùng nhu cầu quyền để quản lý gán policy | Phù hợp với nhóm nhân sự có trách nhiệm giống nhau |
| **RAM Role** | Danh tính được principal tin cậy đảm nhận, nhận thông tin xác thực tạm thời | Phù hợp cho CI/CD, workload, truy cập xuyên tài khoản và quyền nâng cao có kiểm soát |
| **Trust Policy** | Xác định *ai có thể đảm nhận* RAM Role, theo điều kiện nào | Không thể thay thế policy xác định thao tác role được phép làm |
| **Permission Policy** | Xác định *hành động nào* trên *tài nguyên nào*, trong *điều kiện nào* | Gắn vào RAM User, User Group hoặc RAM Role tùy tình huống |
| **System Policy** | Chính sách do Alibaba Cloud định nghĩa sẵn | Tiện khởi đầu nhưng có thể rộng hơn nhu cầu thực tế |
| **Custom Policy** | Chính sách tự định nghĩa bằng JSON hoặc trình chỉnh sửa trực quan | Dùng để giới hạn action, resource và condition sát nhiệm vụ |
| **Security Token Service (STS)** | Cấp thông tin xác thực tạm thời khi đảm nhận role | Tránh giữ AccessKey quyền cao trong mã nguồn hoặc pipeline |
| **CloudSSO** | Quản trị và liên kết danh tính để truy cập nhiều tài khoản | Giúp quản lý vòng đời truy cập người dùng trong tổ chức |
| **Resource Directory / Control Policy** | Quản trị tài khoản và ràng buộc cấp tổ chức | Control Policy giới hạn quyền khả dụng, không tự cấp quyền |

**RAM User Group và RAM Role khác nhau:** User Group chứa RAM Users để gán chính sách chung. RAM Role không có danh sách thành viên cố định; người hoặc dịch vụ phải được trust policy tin cậy và thực hiện cơ chế đảm nhận role. Khi đó STS tạo thông tin xác thực của phiên.

**RAM Policy và OSS Bucket Policy khác nhau:** RAM Policy là chính sách gắn với danh tính; một số dịch vụ như OSS còn có resource-based policy. Quyết định truy cập có thể chịu tác động từ nhiều lớp chính sách, bao gồm giới hạn tổ chức và chính sách của tài nguyên.

## 4. Cách RAM đánh giá quyền

Một RAM principal mới không được tự động cấp toàn quyền. Theo mô hình RAM, yêu cầu không có `Allow` phù hợp bị từ chối theo mặc định; một `Deny` tường minh phù hợp có ưu tiên hơn `Allow`. Còn có thể tồn tại các giới hạn từ session policy, trust policy, resource policy hoặc Control Policy tùy ngữ cảnh.

```mermaid
flowchart TD
    A["Danh tính gửi yêu cầu API"] --> B["Xác thực danh tính và phiên"]
    B --> C{"Policy và giới hạn áp dụng"}
    C -->|Có Deny hiệu lực| D["Từ chối"]
    C -->|Không có Allow hiệu lực| D
    C -->|Có Allow, không bị chặn| E["Dịch vụ kiểm tra điều kiện còn lại"]
    E -->|Hợp lệ| F["Cho phép"]
    E -->|Không hợp lệ| D
```

Sơ đồ là mô hình đơn giản phục vụ học tập; chi tiết phụ thuộc loại policy và dịch vụ. **Không bao giờ mặc định rằng nhiều policy `Allow` có thể vô hiệu hóa một `Deny` tường minh.**

Khi đánh giá một lỗi truy cập, hỏi theo thứ tự: danh tính hiện tại là ai, API nào được gọi, đối tượng ARN nào bị truy cập, session/role có đúng không, policy gắn trực tiếp hoặc qua group là gì, có `Deny` hoặc điều kiện nào ảnh hưởng không.

## 5. Xây dựng danh mục vai trò công việc

Thiết kế theo **nhiệm vụ**, tránh tạo một nhóm `DevOps-FullAdmin` chung cho mọi môi trường.

| Vai trò công việc | Quyền cần có (ví dụ) | Quyền nên loại bỏ | Hình thức danh tính gợi ý |
| --- | --- | --- | --- |
| **Developer – Dev** | Xem ECS Dev, đọc log Dev, đọc dữ liệu OSS thử nghiệm; có quyền sửa Dev khi được phê duyệt | Quyền vào Production, thay đổi RAM, xóa log kiểm toán | CloudSSO/RAM Group hoặc role Dev |
| **QA/Test Engineer** | Gọi API kiểm thử, xem log thử nghiệm, tạo dữ liệu test được kiểm soát | Đọc PII Production, sửa cấu hình bảo mật | Group/role QA phạm vi NonProduction |
| **Production Deployer** | Cập nhật artifact, deployment hoặc cấu hình ứng dụng được phép | Quản trị RAM, thay đổi kết nối mạng toàn hệ thống, xóa DB | RAM Role triển khai có thời hạn |
| **Production Operator/SRE** | Đọc metric, log, trạng thái ECS/ACK/RDS; thao tác khắc phục sự cố được quy định | Xem secret vượt phạm vi, xóa tài nguyên/dữ liệu tùy ý | Role vận hành, quyền nhạy cảm theo phiên |
| **Security Auditor** | Đọc cấu hình, log kiểm toán và kết quả đánh giá tuân thủ | Sửa ứng dụng hoặc xóa log | Role đọc audit, tách khỏi operator |
| **DBA/Backup Operator** | Vận hành sao lưu/khôi phục theo quy trình | Toàn quyền tài khoản hoặc thay đổi dịch vụ không liên quan | Role riêng cho nhiệm vụ DB |
| **CI/CD Pipeline** | Đưa bản build đã duyệt lên tài nguyên xác định | Cấp quyền RAM mới, truy cập bucket không liên quan | RAM Role + STS, tùy nguồn danh tính |
| **Finance/FinOps** | Đọc hóa đơn và báo cáo chi phí cần thiết | Đọc nội dung dữ liệu ứng dụng hoặc chỉnh security group | Role hoặc nhóm quyền billing theo phạm vi hỗ trợ |
| **Emergency Operator** | Thao tác khẩn cấp theo kịch bản đã định | Quyền thường trực, không giám sát | Role đặc quyền tạm thời, cần phê duyệt và audit |

Không nên dùng một policy cho tất cả các hàng. Một cá nhân có thể mang nhiều vai trò công việc nhưng mỗi phiên nên sử dụng đúng vai trò cần thiết. Ví dụ Developer được trực on-call có thể chuyển sang role xử lý sự cố Production theo quy trình thay vì mang quyền Production suốt ngày.

### 5.1. Ma trận quyền mẫu

Ví dụ ký hiệu: `R` = xem/đọc trong phạm vi đã nêu; `W` = thay đổi trong phạm vi đã nêu; `—` = không cấp quyền theo vai trò.

| Phạm vi thao tác | Dev | QA | Prod Deployer | Prod SRE | Security Auditor |
| --- | :---: | :---: | :---: | :---: | :---: |
| Xem ECS/metric ở Dev | R | R | — | — | R |
| Chỉnh cấu hình ứng dụng ở Dev | W | — | — | — | — |
| Xem cấu hình ECS/ACK Production | — | — | R | R | R |
| Triển khai ứng dụng Production | — | — | W | — | — |
| Thao tác vận hành Production được chỉ định | — | — | — | W | — |
| Đọc object `orders-dev-reports/reports/*` | R | R | — | — | — |
| Xem log kiểm toán đã phân quyền | — | — | — | R | R |
| Thay đổi RAM User/Policy | — | — | — | — | — |

Quyền chỉnh RAM thuộc nhóm quản trị danh tính riêng, kèm phê duyệt và ghi log. Bảng trên là **yêu cầu nghiệp vụ**; khi triển khai phải chuyển `R/W` thành đúng mã API và ARN của từng dịch vụ. Trong thực tế, một thao tác console có thể gọi thêm API đọc phụ trợ; không nên mở rộng thành `service:*` chỉ vì giao diện thiếu một quyền.

## 6. Thiết kế RAM Policy từ yêu cầu cụ thể

### 6.1. Cấu trúc chuẩn của policy

RAM Permission Policy dùng JSON gồm `Version: "1"` và mảng `Statement`. Mỗi statement thường có `Effect`, `Action` hoặc `NotAction`, `Resource`, và có thể có `Condition`.

```json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": ["service:ActionName"],
      "Resource": ["resource-arn"]
    }
  ]
}
```

Đây là **mẫu cú pháp**, với `service:ActionName` và `resource-arn` là chỗ trống; cần thay bằng action/ARN được tài liệu ủy quyền của dịch vụ hỗ trợ trước khi sử dụng.

| Trường | Ý nghĩa | Câu hỏi rà soát |
| --- | --- | --- |
| `Version` | Phiên bản ngôn ngữ policy; RAM dùng `"1"` | Có đúng giá trị được hỗ trợ? |
| `Effect` | `Allow` hoặc `Deny` | Có vô tình thêm quyền quá rộng? |
| `Action` | Tập API được phép hoặc bị chặn | Có dùng `*` hoặc `service:*` khi không cần? |
| `Resource` | Tài nguyên hoặc ARN áp dụng | Action có hỗ trợ cấp tài nguyên? ARN có đúng bucket/instance/account? |
| `Condition` | Điều kiện bổ sung nếu action/dịch vụ hỗ trợ | Điều kiện có tác dụng đúng trên API được dùng? |

### 6.2. Ví dụ cụ thể: chỉ đọc báo cáo OSS trong một thư mục

Nhiệm vụ: nhóm phân tích chỉ cần liệt kê và tải các báo cáo dưới `reports/` của bucket `orders-dev-reports`, không được tải đối tượng ở `private/`, tải lên, xóa file hay sửa bucket.

```json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": "oss:ListObjects",
      "Resource": "acs:oss:*:*:orders-dev-reports",
      "Condition": {
        "StringLike": {
          "oss:Prefix": [
            "reports",
            "reports/*"
          ]
        }
      }
    },
    {
      "Effect": "Allow",
      "Action": "oss:GetObject",
      "Resource": "acs:oss:*:*:orders-dev-reports/reports/*"
    }
  ]
}
```

Điểm quan trọng:

- `oss:ListObjects` cần dùng ARN của **bucket**, sau đó dùng `oss:Prefix` để thu hẹp phạm vi liệt kê. Chỉ viết `Resource` là `.../reports/*` cho `ListObjects` là sai cấp tài nguyên.
- `oss:GetObject` có thể giới hạn đến **object prefix**; ở đây là `reports/*`.
- Không cấp `oss:PutObject`, `oss:DeleteObject`, `oss:PutBucketAcl` hoặc `oss:*`. Nếu không có policy khác cho phép, những hành động đó bị từ chối.
- Ví dụ ưu tiên gọi qua SDK/API đã biết bucket và đường dẫn. Console có thể cần các quyền đọc phụ trợ như liệt kê bucket hoặc xem metadata; chỉ bổ sung chính xác action cần cho thao tác giao diện nếu mục tiêu học tập yêu cầu.
- Phải thay bucket thực và thử trên tài khoản lab. Một policy khác gắn cùng danh tính hoặc resource-based policy có thể ảnh hưởng kết quả cuối cùng; không suy ra quyền thực tế chỉ bằng cách đọc riêng JSON trên.

**Ca kiểm chứng:**

| Yêu cầu thử | Kỳ vọng của vai trò chỉ có policy trên |
| --- | --- |
| `ListObjects` với prefix `reports/` | Cho phép |
| `GetObject` đối với `reports/summary.csv` | Cho phép |
| `GetObject` đối với `private/customer.csv` | Từ chối |
| `PutObject` vào `reports/new.csv` | Từ chối |
| `DeleteObject` đối với `reports/summary.csv` | Từ chối |
| `ListObjects` không có prefix hoặc prefix `private/` | Từ chối khi không có Allow khác |

Nếu thao tác trong bucket báo lỗi dù chính sách JSON có vẻ hợp lệ, kiểm tra đúng tài khoản, tên bucket, object key, phân biệt prefix có dấu `/`, quyền từ RAM Group/role, bucket policy và thông tin xác thực hiện tại.

### 6.3. Ví dụ nhận diện quyền thừa

Chính sách sau **không phù hợp** với nhiệm vụ chỉ đọc báo cáo:

```json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": "oss:*",
      "Resource": "*"
    }
  ]
}
```

Nó cho phép rất nhiều thao tác OSS trên phạm vi rộng hơn nhu cầu. Phương án sửa là thay bằng các action đọc `oss:ListObjects` và `oss:GetObject` với bucket/prefix được chỉ định như mục 6.2. Tương tự, không nên gán `AliyunECSFullAccess` chỉ để người vận hành xem danh sách ECS; hãy cân nhắc policy đọc hoặc custom policy phù hợp và kiểm tra các action đọc phụ trợ cần thiết.

## 7. Thiết kế quyền tối thiểu cho ứng dụng và pipeline

### 7.1. Workload chạy trên cloud

Ứng dụng `orders-api` chạy trên ECS chỉ cần đọc dữ liệu cấu hình từ OSS và ghi một prefix báo cáo. Không có lý do để đặt AccessKey quản trị trong biến môi trường hoặc mã nguồn.

Thiết kế đề xuất:

1. Tạo RAM Role dành riêng cho workload, ví dụ `orders-dev-app-role`.
2. Thiết lập đúng loại trusted entity theo cách dịch vụ chạy workload hỗ trợ.
3. Gắn custom policy chỉ cho các hành động OSS cần thiết trên bucket/prefix và quyền dịch vụ phụ trợ thực sự được sử dụng.
4. Cấu hình workload nhận thông tin xác thực tạm thời bằng cơ chế của dịch vụ/SDK phù hợp; ưu tiên credential provider chain có hỗ trợ role.
5. Kiểm thử đọc/ghi hợp lệ, thử truy cập prefix không thuộc ứng dụng và xác minh bị từ chối.

Với ACK, Function Compute, ECS hoặc dịch vụ sự kiện, cơ chế gán role cho workload có thể khác nhau; phải sử dụng đúng mô hình danh tính được sản phẩm hỗ trợ. **Một role cho toàn bộ cụm** có thể vẫn quá rộng nếu trong cụm có nhiều ứng dụng với mức tin cậy khác nhau.

### 7.2. Pipeline triển khai xuyên tài khoản

Giả sử pipeline ở tài khoản Shared Tooling cần triển khai duy nhất ứng dụng Orders sang tài khoản Production.

```text
Developer / hệ thống CI
       |
       v
Nhận diện và kiểm tra bản build được phép triển khai
       |
       v
Danh tính của pipeline tại Shared Tooling
       |
       | yêu cầu sts:AssumeRole
       v
RAM Role "orders-prod-deployer" ở tài khoản Production
       |
       | STS: phiên tạm thời, role policy thu hẹp
       v
Thao tác triển khai đúng ứng dụng / đúng tài nguyên
```

Cần đủ hai nhóm cấu hình:

1. **Bên gọi:** danh tính pipeline có quyền `sts:AssumeRole` trên **đúng ARN của role đích**, thay vì được assume mọi role trong mọi tài khoản.
2. **Bên được gọi:** trust policy của `orders-prod-deployer` tin cậy đúng principal nguồn; permission policy gắn với role chỉ cho phép các API triển khai cần thiết. Nếu dùng session policy để thu hẹp phạm vi theo một lần chạy, quyền phiên không thể vượt quá quyền role.

Một ví dụ permission policy **ở phía danh tính gọi STS**:

```json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": "sts:AssumeRole",
      "Resource": "acs:ram:*:1234567890123456:role/orders-prod-deployer"
    }
  ]
}
```

Số tài khoản trong ví dụ là giả định; thay bằng ID tài khoản Production và kiểm tra ARN role thực. Policy này chỉ quy định role nào được xin đảm nhận, **không phải** quyền triển khai ECS/ACK/OSS. Nếu trust policy của role đích không tin cậy principal nguồn, lệnh `AssumeRole` vẫn thất bại.

**Phân tách nhiệm vụ:** CI kiểm thử và tạo artifact; người/qui tắc kiểm duyệt quyết định phát hành; role deploy chỉ được cập nhật workload Orders đã chỉ định; role quản trị RAM và role xóa database được giữ riêng. Thông tin phiên được ghi lại bằng tên phiên có ý nghĩa để hỗ trợ truy vết.

### 7.3. Quyền nâng cao tạm thời cho con người

Người vận hành có thể cần khởi động lại ECS Production khi xảy ra sự cố, nhưng quyền này không cần tồn tại suốt ngày. Thiết kế có hai mức:

- **Phiên thường:** xem trạng thái ECS, metric, log, cấu hình cần thiết để chẩn đoán.
- **Phiên can thiệp:** sau khi có yêu cầu và phê duyệt, người vận hành đảm nhận role cho thao tác điều chỉnh cụ thể, với MFA và giới hạn thời gian nếu có thể áp dụng.

Sau ca xử lý, kiểm tra sự kiện trong ActionTrail và thu hồi quyền/điều kiện kích hoạt nếu cấp riêng cho sự cố. Khi cần *break-glass*, vẫn phải có trách nhiệm rõ, bảo vệ xác thực và quy trình hậu kiểm.

## 8. Điều kiện và phạm vi chính sách

Giảm quyền có thể thực hiện theo nhiều chiều; không chỉ bằng cách rút ngắn danh sách API.

| Chiều thu hẹp | Ví dụ | Giới hạn cần lưu ý |
| --- | --- | --- |
| **Action** | Cho `oss:GetObject` thay vì `oss:*` | Phải kiểm tra các API thực sự được gọi |
| **Resource** | Chỉ `acs:oss:*:*:orders-dev-reports/reports/*` | Không phải action nào cũng hỗ trợ ARN từng tài nguyên |
| **Condition** | `oss:Prefix` cho `ListObjects`; điều kiện IP/MFA nếu dịch vụ và action hỗ trợ | Cú pháp condition key/operator phải đúng, kiểm tra trên API thực |
| **Môi trường** | Vai trò Dev chỉ tồn tại trong tài khoản Dev | Tài khoản riêng giúp thu hẹp ảnh hưởng |
| **Danh tính** | Pipeline chỉ assume một role đích đã chỉ định | Trust policy và quyền phía gọi đều phải khớp |
| **Thời gian** | STS session thời hạn ngắn; cấp quyền nâng cao theo sự kiện | Thời hạn tùy cơ chế session và cấu hình hỗ trợ |
| **Phân nhóm tài nguyên** | Resource Group/Tag theo `Project=Orders` | Việc ủy quyền dựa trên Tag/Resource Group phụ thuộc năng lực từng dịch vụ |

Đừng coi Tag là ranh giới bảo mật hoàn chỉnh nếu chưa xác nhận cách API đánh giá điều kiện Tag và ai có quyền sửa Tag. Người có quyền tự thay nhãn trên tài nguyên có thể làm mất ý nghĩa của chính sách dựa trên nhãn nếu thiết kế không hạn chế thao tác đó.

## 9. Quy trình triển khai từ yêu cầu đến policy

### Bước 1: Thu thập yêu cầu nhiệm vụ

Mỗi yêu cầu quyền cần có: người/ứng dụng đề xuất, chủ sở hữu, danh tính dự kiến, hành động cần làm, account và resource đích, lý do, thời hạn, phạm vi môi trường và bài kiểm thử chứng minh hoàn thành nhiệm vụ.

**Ví dụ hồ sơ:** `ORDERS-DEV-READ-REPORTS` — Developer xem báo cáo thử nghiệm trong bucket `orders-dev-reports`, không có quyền ghi/xóa, chủ sở hữu là đội Orders.

### Bước 2: Phân tích API thực tế

Dùng tài liệu **Authorization information** của từng dịch vụ để tra API action, Resource ARN, hỗ trợ Condition, quyền phụ trợ. Giao diện console đôi khi gọi nhiều API hơn SDK. Nếu hệ thống cần nhiều dịch vụ, tách policy theo mảng quyền có thể rà soát như `orders-oss-read`, `orders-ecs-observe` và `orders-deploy`.

### Bước 3: Chọn danh tính và cách nhận credential

Với con người, ưu tiên xác thực tập trung, MFA và nhóm/role theo chức năng. Với chương trình, ưu tiên role và STS; chỉ dùng AccessKey dài hạn khi yêu cầu kỹ thuật thực sự không có cách tốt hơn, và khi đó phải lưu an toàn, giới hạn quyền, luân chuyển và giám sát.

### Bước 4: Viết custom policy và rà soát

Chỉ thêm `Allow` cần thiết; chỉ sử dụng `Deny` khi có mục tiêu chặn rõ và đã hiểu tác động. Chia statement theo loại resource khi action khác nhau. Thay chỗ trống ARN chính xác, dùng trình kiểm tra cú pháp/điều kiện trong RAM Console và người rà soát độc lập.

Không được coi `Action: "*"`, `NotAction`, `Resource: "*"` hay policy system full access là lựa chọn mặc định. `NotAction` kết hợp với `Allow` có thể tạo quyền rất rộng.

### Bước 5: Gán policy và thử ở phạm vi hẹp

Gắn policy vào RAM Group/User/Role phù hợp; thử trong tài khoản Dev hoặc môi trường lab. Kiểm tra cùng danh tính và cách đăng nhập mà người dùng/ứng dụng thật sẽ dùng. Một người có quyền thừa từ group khác có thể làm phép thử cho kết quả sai nếu chỉ nhìn một policy.

### Bước 6: Đưa vào Production có kiểm soát

Xác nhận chủ sở hữu, thời hạn, dấu vết phê duyệt, bản policy đã được lưu phiên bản và phương án rollback. Với thay đổi liên tài khoản hay chính sách tổ chức, thử tình huống bị chặn trước khi áp dụng rộng.

### Bước 7: Giám sát và thu hồi

Theo dõi hoạt động có liên quan trong ActionTrail, rà soát policy không dùng, role không còn được đảm nhận và thông tin xác thực tồn đọng. Dùng các khả năng phân tích quyền truy cập/overprivileged access khi được bật trong tài khoản, nhưng kiểm chứng bằng nhu cầu thực tế trước khi thu hồi để tránh làm ngừng hệ thống.

## 10. Kiểm chứng cả tình huống được phép và bị chặn

Một bài kiểm tra quyền tối thiểu **chưa đạt** nếu chỉ xác nhận API mong muốn chạy thành công. Cần chứng minh quyền vượt phạm vi bị từ chối.

| Test ID | Danh tính / thao tác | Kỳ vọng | Bằng chứng |
| --- | --- | --- | --- |
| T01 | Developer Dev: xem ECS Dev | Thành công | API response, identity/session và account đích |
| T02 | Developer Dev: sửa security group Production | `AccessDenied` | Request ID hoặc nhật ký truy cập |
| T03 | Role báo cáo: tải `reports/summary.csv` | Thành công | Response object đúng đường dẫn |
| T04 | Role báo cáo: tải `private/customer.csv` | `AccessDenied` | Error/request ID |
| T05 | Role báo cáo: xóa `reports/summary.csv` | `AccessDenied` | Request ID, xác nhận object còn tồn tại |
| T06 | Pipeline: assume role triển khai được chỉ định | Thành công với phiên tạm thời | Danh tính role và thời hạn token |
| T07 | Pipeline: assume role RAM admin khác | `AccessDenied` | STS error, kiểm tra trust/caller policy |
| T08 | Auditor: đọc log được cấp | Thành công | Kết quả truy vấn và danh tính |
| T09 | Auditor: thay đổi workload | `AccessDenied` | API error |

Chỉ đánh giá **kết quả phân quyền** khi đã xác nhận cú pháp request và resource tồn tại. Ví dụ `NoSuchKey` khi thử `GetObject` với đường dẫn không có thật không chứng minh rằng hệ thống đã chặn quyền; cần dùng object tồn tại ở vùng không được phép. Tương tự, lỗi thiếu kết nối mạng không phải bằng chứng chính sách RAM đúng.

Khi dùng policy mới, nên chạy test với phiên đăng nhập/STS mới để tránh đánh giá nhầm do credential hoặc kết quả cache của ứng dụng.

## 11. Khắc phục lỗi và nguy cơ thường gặp

| Hiện tượng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| Có policy `Allow` nhưng API bị từ chối | Sai role/session, sai ARN, policy `Deny` hiệu lực, resource policy hoặc Control Policy | Lấy request ID, kiểm tra policy áp dụng và điều kiện |
| `sts:AssumeRole` bị từ chối | Caller không được phép assume role cụ thể hoặc trust policy không tin cậy caller | Kiểm tra cả hai phía; không mở trust toàn tài khoản chỉ để khắc phục nhanh |
| OSS `GetObject` được nhưng console không mở được bucket | Giao diện cần `ListBuckets`, `GetBucketInfo` hoặc quyền đọc phụ trợ khác | Thêm đúng action cần thiết sau khi xác minh, tránh cấp `oss:*` |
| `ListObjects` trả `AccessDenied` | Dùng object ARN thay vì bucket ARN, sai `oss:Prefix` | Dùng bucket ARN cho list, condition cho prefix |
| Operator có thể xóa thêm tài nguyên | Policy quá rộng hoặc có Allow thừa qua RAM Group/role khác | Liệt kê tổng quyền đang có, thu hẹp action và resource |
| Workload có AccessKey hết hạn hoặc bị lộ | Dùng credential dài hạn trong code/pipeline | Chuyển sang role/STS theo cơ chế dịch vụ hỗ trợ |
| Tài khoản kiểm toán không thấy log | Chưa cấu hình nguồn log, quyền ghi/đọc hoặc phạm vi thu thập | Kiểm tra ActionTrail, cấu hình tích hợp và thời gian lưu |
| Sau thu hồi quyền hệ thống dừng hoạt động | Chưa rà soát dependency API và phiên đang sử dụng | Phân tích usage, thử nghiệm, rollback theo quy trình |

**Cẩn trọng với quyền nâng cấp đặc quyền:** một người dù không có `AdministratorAccess` trực tiếp nhưng được phép sửa RAM policy, cấp policy cho chính mình, tạo role tin cậy quá rộng hoặc điều khiển workload có role quyền cao vẫn có thể leo thang đặc quyền. Vì thế các quyền về RAM, quản lý credential, pass-role/assume-role, sửa trust policy và sửa pipeline cần được xem như quyền nhạy cảm, không phải quyền quản trị thông thường.

Trong RAM Console, tính năng chẩn đoán quyền có thể dùng request ID hoặc dữ liệu chẩn đoán của lỗi để xác định lý do `AccessDenied`; tính năng phân tích quyền có thể hỗ trợ tìm quyền không sử dụng hoặc cấp quá mức, tùy phạm vi dịch vụ và tính năng được bật.

## 12. Bài thực hành: thiết kế quyền cho hệ thống Orders

**Bối cảnh:** doanh nghiệp có ba tài khoản Alibaba Cloud: `orders-dev`, `orders-prod`, `shared-tools`. Dev cần xem ECS và đọc báo cáo; pipeline chỉ triển khai vào Production; Security chỉ đọc log và cấu hình. Tài khoản Production chứa RDS có dữ liệu khách hàng và OSS bucket `orders-prod-private`.

**Yêu cầu đầu ra:**

1. Liệt kê ít nhất bốn vai trò: Developer, Production Deployer, Production Operator, Security Auditor. Với từng vai trò, nêu chủ sở hữu, phương thức xác thực, thời hạn quyền và phạm vi tài khoản.
2. Lập ma trận các hành động chính trên ECS/ACK, OSS, RDS, RAM và hệ thống log; chỉ ra quyền có thể gây lộ dữ liệu hoặc xóa tài nguyên.
3. Viết custom policy JSON cho người đọc báo cáo OSS prefix `reports/`; không cho `PutObject` và `DeleteObject`. Chứng minh `ListObjects` dùng bucket ARN còn `GetObject` dùng object ARN.
4. Mô tả trust policy và permission policy cần có để pipeline từ `shared-tools` đảm nhận role `orders-prod-deployer`, chỉ rõ ai là principal tin cậy và danh tính nguồn phải có quyền STS nào.
5. Viết tối thiểu **ba test Allow và ba test Deny**, có tài nguyên thật hoặc giả lập tương đương, cách thu thập kết quả và điều kiện đạt.
6. Đề xuất cơ chế rà soát quyền định kỳ, cách thu hồi quyền khi thành viên rời nhóm và quy trình cấp quyền khẩn cấp có audit.

**Tiêu chí hoàn thành:** policy đúng cú pháp và ARN theo dịch vụ; quyền được giới hạn theo hành động/tài nguyên; role và trust chính xác; không dùng quyền toàn tài khoản khi nhiệm vụ không cần; kết quả test Deny có bằng chứng; ma trận khớp với chính sách triển khai.

Với môi trường lab có quyền thao tác, có thể tạo RAM Role/User Group và bucket thử nghiệm, rồi chạy các yêu cầu bằng SDK/CLI. Không thử tạo hay xóa tài nguyên thật trong tài khoản Production đang có người dùng; các phép thử Deny nên được thực hiện trên dữ liệu lab và dùng tài nguyên giả định phù hợp.

## 13. Checklist rà soát trước khi cấp quyền

- [ ] Vai trò và tác vụ đã mô tả bằng hành động cụ thể, có người phê duyệt.
- [ ] Môi trường/tài khoản/tài nguyên đích và thời hạn quyền được xác định.
- [ ] Policy không có wildcard hành động hoặc tài nguyên ngoài phạm vi cần thiết.
- [ ] Dùng RAM Role/STS cho workload hoặc quyền tạm thời khi phù hợp.
- [ ] Trust policy chỉ tin cậy principal cần thiết; caller được phép assume đúng role.
- [ ] Đã rà soát toàn bộ policy áp dụng qua user, group, role, tài nguyên và tổ chức.
- [ ] Đã chạy test thành công và test bị từ chối với resource tồn tại thực.
- [ ] Có bằng chứng kiểm thử, log audit, người chịu trách nhiệm và lịch rà soát.
- [ ] Có cách thu hồi hoặc rollback mà không làm đứt hoạt động quan trọng.

Thiết kế quyền tối thiểu là một quy trình lặp: bắt đầu từ nhiệm vụ nhỏ, cấp phạm vi hẹp, kiểm chứng bằng hành động thật, quan sát usage và thu hẹp khi quyền không còn cần. Trong Alibaba Cloud, **RAM cung cấp quyền**, còn thiết kế tài khoản Resource Directory, mạng, bảo vệ dữ liệu, giám sát và ngân sách tạo thêm những ranh giới vận hành cần thiết.

## 14. Tài liệu tham khảo chính thức

Các tài liệu sau giúp tra cú pháp, hành động và quy trình mới nhất khi thực hiện trên Alibaba Cloud:

- [RAM — Policy structure and syntax](https://www.alibabacloud.com/help/en/ram/policy-structure-and-syntax)
- [RAM — Overview of RAM policies](https://www.alibabacloud.com/help/en/ram/policy-overview)
- [RAM — Create a custom policy](https://www.alibabacloud.com/help/en/ram/create-a-custom-policy)
- [RAM — RAM role overview](https://www.alibabacloud.com/help/en/ram/user-guide/ram-role-overview)
- [RAM — Assume a RAM role](https://www.alibabacloud.com/help/en/ram/user-guide/assume-a-ram-role)
- [OSS — Control bucket and directory access with RAM policies](https://www.alibabacloud.com/help/en/oss/user-guide/access-control-base-on-ram-policy)
- [RAM — Identify overprivileged access](https://www.alibabacloud.com/help/en/ram/identify-over-authorization)

**Ghi chú triển khai:** quyền API, ARN, condition key, khả năng giới hạn theo tài nguyên và giao diện console có thể thay đổi. Phải đối chiếu tài liệu authorization của dịch vụ cụ thể và kiểm thử trong tài khoản phù hợp trước khi áp dụng vào Production.
