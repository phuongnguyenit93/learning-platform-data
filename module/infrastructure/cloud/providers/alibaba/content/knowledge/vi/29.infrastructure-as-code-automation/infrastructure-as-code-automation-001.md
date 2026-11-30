# Alibaba Cloud CLI và lựa chọn profile thực thi

## 1. Bối cảnh và mục tiêu

Trong module **CLOUD_PROVIDERS_ALIBABA**, người học xây dựng và vận hành ứng dụng trên Alibaba Cloud từ tài khoản, RAM, VPC, ECS, OSS, RDS đến container, serverless và các dịch vụ sự kiện. Khi hạ tầng được triển khai ở nhiều account, region và môi trường **dev/staging/production**, thao tác thủ công qua console khó lặp lại và dễ nhầm phạm vi. **Alibaba Cloud CLI** cung cấp chương trình `aliyun` để gọi các API từ terminal, đưa vào script, quy trình CI/CD và công việc kiểm tra hạ tầng.

Bài thuộc chương **IaC và tự động hóa**, tập trung vào một quyết định vận hành quan trọng: **lệnh đang chạy bằng danh tính nào, ở account/region nào và chọn profile theo cơ chế gì?** Một lệnh đúng cú pháp nhưng dùng nhầm profile có thể trả dữ liệu không mong muốn hoặc thay đổi nhầm tài nguyên.

Sau bài này, người học có thể:

- Phân biệt **CLI, credential, profile, principal, region, endpoint** và quyền RAM.
- Kiểm tra phiên bản, cú pháp lệnh OpenAPI cũ và cú pháp plugin của CLI mới.
- Tạo, xem, sửa, chuyển, xóa profile bằng nhóm lệnh `aliyun configure`.
- Giải thích thứ tự ưu tiên chọn profile: **`--profile` → `ALIBABA_CLOUD_PROFILE` → active profile**.
- Chọn phương thức xác thực OAuth, CloudSSO, EcsRamRole, OIDC/RRSA, RamRoleArn hoặc STS theo nơi chạy.
- Xác minh `AccountId`, `Arn` và region trước thao tác; viết script an toàn cho nhiều môi trường.
- Liên hệ CLI với IaC/automation và xử lý lỗi thường gặp mà không để lộ credential.

## 2. Mô hình hoạt động của Alibaba Cloud CLI

CLI gọi Alibaba Cloud OpenAPI qua HTTPS sau khi lấy credential, ký request và định tuyến tới endpoint thích hợp. **Profile** chỉ đóng gói cấu hình và cách lấy credential; không tự cấp quyền. Quyền thực tế do danh tính RAM, chính sách RAM/trust policy và các điều kiện khác của dịch vụ quyết định.

| Thuật ngữ | Vai trò | Ví dụ | Nguy cơ nếu nhầm |
| --- | --- | --- | --- |
| CLI | Công cụ quản lý cloud bằng terminal | `aliyun` | Tưởng CLI tự theo dõi trạng thái như IaC khai báo |
| Credential | Thông tin để xác thực API | OAuth token, STS, AccessKey | Lưu khóa dài hạn trong mã nguồn |
| Profile | Bộ cấu hình có tên, gồm mode và region mặc định | `dev-readonly`, `prod-deploy` | Profile tên prod nhưng thực sự đăng nhập account test |
| Principal | Danh tính được xác thực ở phía Alibaba Cloud | RAM user, assumed RAM role | Chỉ kiểm tra tên profile mà bỏ qua ARN |
| RAM policy | Quyền của principal đối với action/resource | `ecs:DescribeInstances` | STS thành công nhưng API ECS báo không có quyền |
| Region | Vùng triển khai, tìm kiếm tài nguyên | `cn-hangzhou`, `ap-southeast-1` | Query trống do khác region |
| Endpoint | Host của API hoặc endpoint riêng theo khả năng dịch vụ | ECS endpoint của region | Mạng hiện tại không truy cập được VPC endpoint |

~~~mermaid
flowchart LR
  A["Kỹ sư / CI runner"] -->|"lệnh + tham số"| B["Alibaba Cloud CLI"]
  B --> C["Chọn profile"]
  C --> D["Lấy credential<br/>OAuth / RAM / STS / OIDC"]
  D --> E["Ký request và gọi endpoint API"]
  E --> F["Alibaba Cloud<br/>xác thực + kiểm tra quyền"]
  F --> G["Kết quả JSON hoặc lỗi"]
  G --> B
~~~

Từ sơ đồ có ba điều cần nhớ. Thứ nhất, **profile không đồng nghĩa account**: nhiều profile có thể dùng chung account và một profile có thể dùng role có quyền ở phạm vi khác nhau. Thứ hai, **region có thể được ghi đè ở mỗi lệnh**. Thứ ba, tên profile không phải cơ chế phân quyền; chỉ role/RAM policy và quyền tài nguyên mới quyết định API nào được phép gọi.

## 3. Chuẩn bị CLI và nhận diện cú pháp

### 3.1. Cài đặt và kiểm tra phiên bản

Alibaba Cloud CLI hỗ trợ Linux, macOS, Windows và có sẵn trong Alibaba Cloud Shell. Theo tài liệu chính thức cập nhật năm 2026, **các phiên bản dưới 3.3.0 đã hết bảo trì**, vì vậy nên sử dụng bản được hỗ trợ và cố định phiên bản trong môi trường tự động hóa khi cần tính lặp lại.

| Môi trường | Hướng cài đặt | Lưu ý |
| --- | --- | --- |
| Windows | Gói cài/PowerShell installer chính thức | Đảm bảo `aliyun.exe` có trong `PATH` |
| macOS | Homebrew hoặc gói cài của Alibaba Cloud | Kiểm tra kiến trúc phù hợp |
| Linux | Gói nhị phân hoặc script cài chính thức sau khi xem xét nguồn | Kiểm soát phiên bản và quyền chạy |
| Cloud Shell | CLI cài sẵn, credential tạm theo danh tính đăng nhập | Không cần lưu một AccessKey mới chỉ để thực hành |

~~~bash
# Kiểm tra công cụ, chưa truy cập tài nguyên cloud.
aliyun version
aliyun --help
aliyun configure --help
~~~

CLI phiên bản mới sử dụng **plugin theo dịch vụ**. Một số lệnh tải plugin khi gọi lần đầu, tùy bản và cấu hình; CI runner nên chuẩn bị sẵn plugin/phiên bản thay vì phụ thuộc tải động trong lúc triển khai.

### 3.2. Phân biệt cú pháp OpenAPI/legacy và plugin

Alibaba Cloud CLI có thể sử dụng **tên API ở dạng PascalCase** hoặc **tên plugin ở dạng kebab-case**. Tham số cũng khác nhau; không trộn lẫn:

~~~bash
# Lệnh truyền thống: Operation và tên tham số của OpenAPI.
aliyun ecs DescribeInstances --RegionId cn-hangzhou --help

# Lệnh plugin đời mới: tên operation và tham số dạng kebab-case.
aliyun ecs describe-instances --help
~~~

Hai ví dụ chỉ **đọc danh sách ECS**, với cách truyền region tương ứng:

~~~bash
# API truyền thống:
aliyun ecs DescribeInstances \
  --RegionId cn-hangzhou \
  --profile dev-readonly

# Plugin CLI mới:
aliyun ecs describe-instances \
  --biz-region-id cn-hangzhou \
  --profile dev-readonly
~~~

Các lệnh trên là ví dụ cho CLI hỗ trợ các operation tương ứng; nếu bản cài không nhận flag, xem `--help` của **đúng operation**. Không suy từ một lệnh rằng mọi service dùng cùng tên tham số.

## 4. Chọn phương thức xác thực cho profile

CLI hỗ trợ nhiều **credential mode**. Loại được dùng phụ thuộc nơi chạy CLI và cách tổ chức quản lý danh tính:

| Nơi chạy | Mode thường phù hợp | Cơ chế xác thực | Điều phải kiểm tra |
| --- | --- | --- | --- |
| Laptop/workstation có trình duyệt | **OAuth** | Đăng nhập qua trình duyệt, có thể hỗ trợ MFA | Tổ chức đã cấu hình OAuth cho RAM user; quyền RAM tối thiểu |
| Doanh nghiệp dùng SSO và Resource Directory | **CloudSSO** | Chọn account và access configuration sau đăng nhập SSO | Account, role và access configuration được cấp |
| ECS hoặc ECI instance | **EcsRamRole** | CLI lấy credential tạm qua Instance Metadata Service (IMDS) | Role đã gắn instance, quyền role đúng, IMDS được bảo vệ |
| ACK/ACS Pod có RRSA | **OIDC** | Token của service account → STS AssumeRoleWithOIDC | OIDC provider, trust policy, token file, role ARN |
| Máy có danh tính nguồn được phép assume role | **RamRoleArn** | STS AssumeRole để nhận quyền role đích | Quyền AssumeRole, trust policy, source credentials |
| Chuyển tiếp qua một role nguồn | **ChainableRamRoleArn** | Assume role từ source profile | Chuỗi trust/permission, session và TTL |
| Hệ thống có token STS được cấp thủ công | **StsToken** | AccessKey tạm + security token | Token hết hạn phải được thay mới |
| Broker credential riêng | **External** / **CredentialsURI** | Tải credential động từ chương trình/URI | Chặn rò rỉ, kiểm soát nguồn cấp và timeout |
| Tương thích cũ, chưa có phương án khác | **AK** | AccessKey ID và Secret dài hạn | Hạn chế dùng, không đặt trong Git hoặc CI YAML |

**Nguyên tắc:** ưu tiên danh tính ngắn hạn và cơ chế phù hợp với workload; không tạo AccessKey của tài khoản gốc. Profile chỉ chứa cấu hình để **nhận** danh tính, còn quyền thực thi phụ thuộc role và policy.

### 4.1. Máy phát triển: OAuth

~~~bash
# Cấu hình tương tác, hoàn tất xác thực ở trình duyệt.
aliyun configure --mode OAuth --profile dev-readonly
~~~

CLI lần lượt yêu cầu lựa chọn nơi đăng nhập, thao tác xác thực trên trình duyệt và thông tin mặc định như region, ngôn ngữ. Với RAM user, quản trị viên có thể phải tạo ứng dụng OAuth/ủy quyền trước. Sau khi cấu hình thành công, profile mới thường trở thành **active**.

~~~bash
aliyun configure list
aliyun configure get --profile dev-readonly profile mode region
aliyun sts get-caller-identity --profile dev-readonly
~~~

### 4.2. ECS/ECI: RAM role gắn instance

Trước khi cấu hình, quản trị viên gắn RAM role có policy tối thiểu với ECS/ECI. Trên **chính instance đó**, dùng:

~~~bash
aliyun configure --mode EcsRamRole --profile ecs-ops-readonly
aliyun sts get-caller-identity --profile ecs-ops-readonly
~~~

Có thể dùng non-interactive khi provisioning:

~~~bash
aliyun configure set \
  --profile ecs-ops-readonly \
  --mode EcsRamRole \
  --ram-role-name ECSOpsReadOnly \
  --region cn-hangzhou
~~~

EcsRamRole tự lấy và làm mới STS từ IMDS theo cấu hình hiện hành; không phải nhập AccessKey dài hạn. **Không dùng mode này trên laptop**, vì laptop không có metadata service/role của ECS. Cần chặn việc workload không tin cậy truy cập quyền instance quá rộng.

### 4.3. Tác vụ assume role và workload OIDC

~~~bash
# Cấu hình tương tác khi có danh tính nguồn và role đích được cấp quyền.
aliyun configure --mode RamRoleArn --profile staging-deploy
~~~

**RamRoleArn** dựa vào một danh tính nguồn có quyền gọi STS AssumeRole và trust policy của role đích. Nếu mode này dùng AccessKey nguồn, AccessKey vẫn là bí mật dài hạn phải được bảo vệ; không được cho rằng assume role sẽ làm nguồn credential biến mất. **ChainableRamRoleArn** cho phép dùng một source profile theo chuỗi role khi phù hợp.

Trong ACK với **RRSA**, Pod có thể được cấp các biến môi trường `ALIBABA_CLOUD_OIDC_PROVIDER_ARN`, `ALIBABA_CLOUD_OIDC_TOKEN_FILE` và `ALIBABA_CLOUD_ROLE_ARN`. Chọn mode **OIDC** khi đã cấu hình provider, service account, webhook và trust policy; không copy token hoặc AccessKey vào image container.

## 5. Tạo, xem, sửa, chuyển và xóa profile

### 5.1. Bộ lệnh `aliyun configure`

| Lệnh | Tác dụng | Có thay active? |
| --- | --- | --- |
| `aliyun configure --mode OAuth --profile dev` | Tạo profile bằng wizard | Có, sau khi cấu hình |
| `aliyun configure list` | Xem các profile, mode và dấu `*` của active | Không |
| `aliyun configure get --profile dev profile mode region` | Xem các trường không nhạy cảm | Không |
| `aliyun configure switch --profile dev` | Chuyển profile mặc định cho các lệnh sau | **Có** |
| `aliyun configure set --profile dev --region cn-shanghai` | Sửa region mặc định | **Có**: profile được sửa trở thành active |
| `aliyun configure delete --profile dev` | Xóa profile cục bộ | Có thể đổi active nếu xóa profile đang active |

Ví dụ một máy đã được cấu hình ba profile:

~~~bash
aliyun configure list
aliyun configure get --profile dev-readonly profile mode region
aliyun configure get --profile staging-deploy profile mode region
aliyun configure get --profile prod-readonly profile mode region

# Chuyển active khi thao tác tương tác.
aliyun configure switch --profile dev-readonly
aliyun configure list

# Cập nhật region; lệnh này cũng chuyển active về dev-readonly.
aliyun configure set --profile dev-readonly --region cn-hangzhou
~~~

**Chú ý:** không chạy `aliyun configure get --profile tên` không có danh sách trường rồi chia sẻ kết quả. Lệnh này có thể in thông tin credential/token. Chỉ truy xuất `profile mode region` khi cần chẩn đoán, xử lý dữ liệu nhạy cảm theo chính sách nội bộ.

### 5.2. Cấu hình được lưu ở đâu?

| Hệ điều hành | Đường dẫn thường gặp |
| --- | --- |
| Linux/macOS | `~/.aliyun/config.json` |
| Windows | `C:\Users\<USER_NAME>\.aliyun\config.json` |

Tệp cấu hình có thể chứa AccessKey, STS token hoặc token refresh, tùy mode. Phân quyền filesystem chặt, không đưa file này vào Git, không gửi như tài liệu minh họa và không dùng chung giữa người dùng. Lệnh `configure delete` chỉ xóa profile tại máy; **không thu hồi** credential/role phía cloud. Nếu nghi ngờ lộ khóa cần thu hồi hoặc xoay khóa ở IAM/nguồn cấp tương ứng.

### 5.3. Dấu `*` biểu thị gì?

~~~text
Profile          | Credential          | Valid | Region       | Language
---------------- | ------------------- | ----- | ------------ | --------
dev-readonly *   | OAuth:...           | Valid | cn-hangzhou  | en
staging-deploy   | RamRoleArn:...      | Valid | cn-shanghai  | en
prod-readonly    | CloudSSO:...       | Valid | ap-southeast-1 | en
~~~

Bảng trên **chỉ minh họa**. Dấu `*` chỉ **active profile**. Lệnh có `--profile` hoặc có biến `ALIBABA_CLOUD_PROFILE` có thể dùng profile khác với dấu sao; script production không nên dựa vào dấu sao.

## 6. Thứ tự ưu tiên lựa chọn profile thực thi

Tài liệu chính thức xác định thứ tự **chọn profile** từ cao xuống thấp:

1. **`--profile <name>`** trên chính lệnh CLI: cao nhất, chỉ cho lần gọi đó.
2. **`ALIBABA_CLOUD_PROFILE`** trong môi trường tiến trình: dùng khi lệnh không có `--profile`.
3. **Active profile**, đánh dấu `*` trong `aliyun configure list`: dùng khi không có cả hai override ở trên.

~~~mermaid
flowchart TD
  S["Chạy lệnh aliyun"] --> A{"Có --profile?"}
  A -->|"Có"| P["Dùng profile từ tham số lệnh"]
  A -->|"Không"| B{"Có ALIBABA_CLOUD_PROFILE?"}
  B -->|"Có"| E["Dùng profile từ môi trường"]
  B -->|"Không"| C["Dùng active profile (*)"]
  P --> X["Lấy credential, xác định identity/region"]
  E --> X
  C --> X
  X --> V["Xác minh AccountId, ARN và quyền"]
~~~

### 6.1. Bài thử thứ tự ưu tiên trên Bash

Giả sử có `dev-readonly`, `staging-deploy` và `prod-readonly`:

~~~bash
# Đặt active = dev.
aliyun configure switch --profile dev-readonly

# Dùng active dev khi không có override.
aliyun sts get-caller-identity

# Đặt override của terminal Bash này.
export ALIBABA_CLOUD_PROFILE=staging-deploy

# Dùng staging (vì environment override active).
aliyun sts get-caller-identity

# Dùng prod (vì --profile override environment).
aliyun sts get-caller-identity --profile prod-readonly

# Bỏ override: trở về dev active.
unset ALIBABA_CLOUD_PROFILE
aliyun sts get-caller-identity
~~~

**PowerShell trên Windows** có cú pháp môi trường khác:

~~~powershell
$env:ALIBABA_CLOUD_PROFILE = "staging-deploy"
aliyun sts get-caller-identity
aliyun sts get-caller-identity --profile prod-readonly

# Dọn biến trong phiên PowerShell hiện tại.
Remove-Item Env:ALIBABA_CLOUD_PROFILE
~~~

Không gán `HOME` hay biến hệ thống chung để làm ví dụ. Nếu muốn job chỉ dùng credential do CI cấp qua môi trường và **bỏ qua** file cấu hình, có thể dùng `ALIBABA_CLOUD_IGNORE_PROFILE=TRUE` (đúng chữ hoa như tài liệu), nhưng phải kiểm chứng lại cách nạp credential của job; chế độ này có thể khiến profile từ file không được sử dụng.

### 6.2. Bảng quyết định profile

Giả sử active là `dev-readonly` và `ALIBABA_CLOUD_PROFILE=staging-deploy`:

| Lệnh/tình huống | Profile thực dùng | Lý do |
| --- | --- | --- |
| `aliyun sts get-caller-identity` | `staging-deploy` | Biến môi trường thắng active |
| `aliyun sts get-caller-identity --profile dev-readonly` | `dev-readonly` | Tham số thắng biến môi trường |
| `aliyun ecs DescribeInstances --RegionId cn-hangzhou --profile prod-readonly` | `prod-readonly` | `--profile` tường minh |
| Bỏ biến môi trường rồi gọi không `--profile` | `dev-readonly` | Trở về active |
| `aliyun configure set --profile prod-readonly --region ap-southeast-1` | Active trở thành `prod-readonly` | `configure set` có tác dụng phụ |

### 6.3. Region và endpoint khác profile

`--profile` quyết định credential/profile; **`--region`** có thể ghi đè region mặc định của profile. Các operation còn có tham số nghiệp vụ như `--RegionId` ở OpenAPI truyền thống hoặc `--biz-region-id` ở plugin. Xem help để truyền đúng region cho request:

~~~bash
aliyun ecs DescribeInstances \
  --RegionId cn-hangzhou \
  --profile dev-readonly

aliyun ecs describe-instances \
  --biz-region-id cn-hangzhou \
  --profile dev-readonly
~~~

**`--endpoint`** cho phép chọn endpoint cụ thể; **`--endpoint-type vpc`** chỉ phù hợp khi mạng có đường đến endpoint VPC theo hỗ trợ. Sai endpoint/region có thể khiến request thất bại hoặc không nhìn thấy tài nguyên. Không mặc định mọi API đa vùng hoạt động giống nhau.

## 7. Xác minh danh tính thật trước khi thao tác

Tên profile không chứng minh account hay quyền. Dùng STS để xác minh **principal thực**:

~~~bash
aliyun sts get-caller-identity --profile prod-readonly
~~~

Kết quả khái niệm:

~~~json
{
  "AccountId": "1234567890123456",
  "Arn": "acs:ram::1234567890123456:assumed-role/ProdReadOnly/example-session",
  "IdentityType": "AssumedRoleUser"
}
~~~

So sánh **AccountId + ARN/role** với allowlist quản trị cung cấp. Gọi STS thành công **chỉ chứng tỏ xác thực hoạt động**, không có nghĩa principal được phép truy vấn ECS hoặc xóa OSS.

Sau khi identity đúng, mới gọi truy vấn đọc:

~~~bash
aliyun ecs DescribeInstances \
  --RegionId ap-southeast-1 \
  --profile prod-readonly
~~~

Nếu nhận `AccessDenied`, kiểm tra quyền action/resource, trust policy và ràng buộc liên quan. Không tự chuyển sang một profile admin chỉ để làm cho lệnh hết lỗi.

### 7.1. Quy ước profile đa môi trường

| Profile minh họa | Quyền dự kiến | Region ví dụ | Mục đích |
| --- | --- | --- | --- |
| `dev-readonly` | Read-only, account dev | `cn-hangzhou` | Kiểm kê và học CLI |
| `dev-deploy` | Deployment role, account dev | `cn-hangzhou` | Thử phát hành |
| `staging-deploy` | Deployment role, staging | `cn-shanghai` | Kiểm thử trước production |
| `prod-readonly` | Read-only, account prod | `ap-southeast-1` | Audit và giám sát |
| `prod-deploy` | Deployment role prod có phê duyệt | `ap-southeast-1` | Phát hành có kiểm soát |

Tên account/region trong bảng là **ví dụ giả định**, không phản ánh account thật. Profile có tên `readonly` vẫn có thể mang quyền rộng nếu RAM policy cấp sai; cần kiểm tra ở phía cloud.

### 7.2. Script Bash fail-closed theo account

Ví dụ chỉ thực hiện truy vấn **read-only**, dùng `jq` để phân tích JSON và yêu cầu cấu hình biến từ trước. Không in token/secret ra log:

~~~bash
#!/usr/bin/env bash
set -euo pipefail

# Ví dụ: truyền các biến từ môi trường đã kiểm soát.
# PROFILE_NAME=dev-readonly
# REGION_ID=cn-hangzhou
# EXPECTED_ACCOUNT_ID=1234567890123456

if [[ -z "${PROFILE_NAME:-}" || -z "${REGION_ID:-}" || -z "${EXPECTED_ACCOUNT_ID:-}" ]]; then
  echo "Thiếu tham số profile, region hoặc expected account" >&2
  exit 1
fi

identity_json="$(aliyun sts get-caller-identity --profile "$PROFILE_NAME")"
actual_account_id="$(printf '%s' "$identity_json" | jq -r '.AccountId // empty')"
actual_arn="$(printf '%s' "$identity_json" | jq -r '.Arn // empty')"

if [[ "$actual_account_id" != "$EXPECTED_ACCOUNT_ID" ]]; then
  echo "Sai account: từ chối truy vấn" >&2
  exit 1
fi

# Ràng buộc role mẫu, cần thay bằng danh sách ARN thực tế được phê duyệt.
case "$actual_arn" in
  *":assumed-role/DevReadOnly/"*|*":assumed-role/ProdReadOnly/"*)
    ;;
  *)
    echo "Sai role: từ chối truy vấn" >&2
    exit 1
    ;;
esac

echo "Danh tính và account hợp lệ; bắt đầu truy vấn ECS" >&2
aliyun ecs DescribeInstances \
  --RegionId "$REGION_ID" \
  --profile "$PROFILE_NAME"
~~~

Ở production nên so sánh **allowlist ARN đầy đủ** thay vì mẫu `case` và kiểm tra dữ liệu đầu vào đáng tin cậy. Đoạn script minh họa cách từ chối hoạt động khi xác minh sai, chưa phải hệ thống phân quyền toàn diện. Nếu principal có nhiều role session hoặc API thay đổi định dạng ARN, cập nhật kiểm tra theo danh tính đã được cấp phép.

## 8. Profile trong CI/CD và liên hệ Infrastructure as Code

### 8.1. Chọn credential cho pipeline

CI runner nên dùng **role hoặc token ngắn hạn** và tránh sao chép `~/.aliyun/config.json` chứa AccessKey vào image. Tùy nơi chạy:

- **Runner trên ECS:** ưu tiên `EcsRamRole` với RAM role đúng phạm vi.
- **Runner trong ACK có RRSA:** dùng OIDC/STS theo service account và role riêng của workload.
- **Runner bên ngoài Alibaba Cloud:** cân nhắc federation OIDC hoặc credential broker để nhận thông tin tạm thời.
- **Pipeline thuộc tổ chức sử dụng CloudSSO:** xác nhận phương thức không tương tác hỗ trợ theo sản phẩm/runner; CloudSSO đăng nhập trình duyệt không phù hợp để ép chạy vô hạn trong job headless.

Pipeline phải xác minh AccountId, role và region ngay trước thao tác; thiết kế cho môi trường dev/staging/prod dùng **đúng quyền**. Nếu đã dùng biến môi trường cấp credential động, phải hiểu `ALIBABA_CLOUD_IGNORE_PROFILE` và thứ tự ưu tiên, tránh kết hợp nhiều nguồn bí mật mâu thuẫn.

### 8.2. CLI và IaC khác nhau thế nào?

| Nhu cầu | Alibaba Cloud CLI | ROS / Terraform |
| --- | --- | --- |
| Truy vấn nhanh tài nguyên | Phù hợp, trả kết quả API | Có thể dùng data source/template nhưng nhiều bước |
| Gọi một operation cụ thể | Lệnh imperative | Tùy resource/provider hỗ trợ |
| Khai báo trạng thái hạ tầng mong muốn | Phải tự kiểm tra và bảo trì script | Có template/state, plan/change set theo công cụ |
| Nhiều account/region | Tường minh `--profile`, region trên từng lệnh | Tường minh provider, credential và region |
| Kiểm soát trước deploy | STS preflight, policy và review lệnh | Preflight + plan/change set + approval |

CLI giúp kiểm tra điều kiện trước khi chạy ROS/Terraform hoặc vận hành tài nguyên đã tạo. **Profile CLI không mặc nhiên là profile của Terraform/ROS**: công cụ khác có cơ chế chọn credential riêng; cần cấu hình và kiểm thử riêng.

### 8.3. Bảo vệ thao tác có nguy cơ thay đổi/xóa tài nguyên

Theo tài liệu CLI đời mới, **safety policy ở phía client** có thể áp dụng rule `allow`, `deny` hoặc `confirm` (tính năng có từ bản hỗ trợ tương ứng, tài liệu nêu v3.3.14+). Đây là lớp phòng lỗi vận hành bổ sung, **không thay thế RAM IAM**. Với production, quy trình cần phân quyền tối thiểu, review/approval, kiểm tra danh tính, xem thay đổi dự kiến và có kế hoạch rollback. Không đặt `--yes` hoặc biến bỏ qua xác nhận toàn cục chỉ để pipeline chạy qua mọi cảnh báo.

## 9. Cách xử lý lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| `unknown profile dev` | Profile chưa tạo, bị xóa hoặc gõ sai tên | `aliyun configure list`, tạo/sửa đúng tên |
| `unknown profile default` | Không còn cấu hình profile hợp lệ | Kiểm tra cấu hình CLI và khởi tạo lại theo tài liệu |
| STS trả account khác mong muốn | `--profile`/environment ghi đè active, credential sai | Kiểm tra `ALIBABA_CLOUD_PROFILE` và `sts get-caller-identity --profile ...` |
| `Forbidden.NoPermission`, `AccessDenied` | RAM policy/trust policy hoặc phạm vi resource chưa cho phép | Kiểm tra ARN thật trước, sau đó so policy và điều kiện tài nguyên |
| StsToken hết hạn | Token thủ công không được làm mới | Xin token mới hoặc chuyển sang mode tự refresh |
| EcsRamRole lỗi trên laptop | Không chạy trên ECS/ECI có IMDS | Dùng OAuth hoặc CloudSSO ở laptop |
| OIDC trong Pod thất bại | Chưa cấu hình RRSA/token file/role trust | Kiểm tra service account, provider, ARN và STS |
| ECS query trống | Sai account/region, filter hoặc không có instance | So AccountId, region và tham số query |
| `unknown flag --RegionId` | Gọi plugin command bằng tham số legacy | Chạy `--help` của đúng operation, dùng `--biz-region-id` khi phù hợp |
| Không kết nối được endpoint | Sai host/region hoặc đang dùng VPC endpoint từ Internet | Bỏ override không cần thiết, kiểm tra route/endpoint |
| Lệnh dev được mà prod bị từ chối | Role/policy khác; không phải lỗi chọn profile | Dùng profile đúng và yêu cầu cấp quyền phù hợp, tránh chuyển quyền admin bừa |

Chuỗi kiểm tra từ ít rủi ro đến nhiều thông tin hơn:

~~~bash
# 1. CLI và cấu hình được phép xem.
aliyun version
aliyun configure list
aliyun configure get --profile dev-readonly profile mode region

# 2. Xác thực, role, account thực tế.
aliyun sts get-caller-identity --profile dev-readonly

# 3. Help của operation tương ứng.
aliyun ecs DescribeInstances --help
aliyun ecs describe-instances --help

# 4. Truy vấn đọc với region/profile tường minh.
aliyun ecs DescribeInstances \
  --RegionId cn-hangzhou \
  --profile dev-readonly
~~~

Không gửi output đầy đủ của `configure get`, raw `config.json` hoặc token vào ticket/chat/log. Khi debug môi trường, trên Bash có thể kiểm tra `ALIBABA_CLOUD_PROFILE` bằng `printenv ALIBABA_CLOUD_PROFILE` và trên PowerShell dùng `$env:ALIBABA_CLOUD_PROFILE`.

## 10. Thực hành: chọn đúng profile cho ba môi trường

**Bối cảnh:** một ứng dụng Java/Spring Boot chạy trên ECS/ACK, dùng OSS và RDS; nhóm có dev ở `cn-hangzhou`, staging ở `cn-shanghai` và prod ở `ap-southeast-1`. Bạn được cấp quyền đọc để kiểm kê ECS; yêu cầu chứng minh mỗi truy vấn chạy bằng đúng principal.

### Bước 1 — Chuẩn bị profile và thông tin chuẩn

Kiểm tra `aliyun version`. Tạo hoặc nhận từ quản trị viên ba profile `dev-readonly`, `staging-readonly`, `prod-readonly` bằng mode thích hợp. Nhận **account ID/role ARN dự kiến** qua nguồn nội bộ được phép. Không suy đoán account từ tên.

### Bước 2 — Xác minh profile và identity

~~~bash
aliyun configure list
aliyun configure get --profile dev-readonly profile mode region
aliyun configure get --profile staging-readonly profile mode region
aliyun configure get --profile prod-readonly profile mode region

aliyun sts get-caller-identity --profile dev-readonly
aliyun sts get-caller-identity --profile staging-readonly
aliyun sts get-caller-identity --profile prod-readonly
~~~

Ghi `AccountId`, `Arn` và region, **không ghi secret**.

### Bước 3 — Thử thứ tự ưu tiên

Chuyển active thành dev bằng `configure switch`. Gọi STS không `--profile` và ghi AccountId. Đặt `ALIBABA_CLOUD_PROFILE=staging-readonly`, gọi lại và ghi kết quả. Dù biến đang trỏ staging, thêm `--profile prod-readonly` để chứng minh CLI chọn prod. Cuối cùng bỏ biến môi trường và xác minh active vẫn dev.

### Bước 4 — Truy vấn ECS read-only

~~~bash
aliyun ecs DescribeInstances \
  --RegionId cn-hangzhou \
  --profile dev-readonly

aliyun ecs DescribeInstances \
  --RegionId cn-shanghai \
  --profile staging-readonly

aliyun ecs DescribeInstances \
  --RegionId ap-southeast-1 \
  --profile prod-readonly
~~~

Chỉ thực hiện sau khi principal/region được xác minh; kết quả rỗng không tự động là lỗi, và `AccessDenied` phải được điều tra bằng RAM policy, không được tự cấp role admin.

### Bước 5 — Thử lỗi an toàn và lập báo cáo

Truyền `--profile unknown-lab` vào lệnh **STS read-only** để xem CLI từ chối tên sai. Thử override môi trường với `--profile`. Lập bảng:

| Mục | Dev | Staging | Prod |
| --- | --- | --- | --- |
| Profile | `dev-readonly` | `staging-readonly` | `prod-readonly` |
| Credential mode | Giá trị thực tế | Giá trị thực tế | Giá trị thực tế |
| Region dự kiến | `cn-hangzhou` | `cn-shanghai` | `ap-southeast-1` |
| Account ID dự kiến/thực tế | So khớp | So khớp | So khớp |
| ARN/role thực tế | Đã xác minh | Đã xác minh | Đã xác minh |
| ECS query | Kết quả hoặc lỗi đã phân tích | Tương tự | Tương tự |
| Kết luận | Đúng/sai môi trường và lý do | Đúng/sai và lý do | Đúng/sai và lý do |

**Tiêu chí đạt:** giải thích đúng thứ tự ưu tiên chọn profile; chứng minh danh tính và region trước truy vấn; phân biệt lỗi credential, lỗi quyền và lỗi tham số; không để lộ AccessKey/token.

## 11. Câu hỏi tự kiểm tra và sai lầm phổ biến

1. Active là `dev`, biến môi trường là `staging`, lệnh có `--profile prod`. Lệnh nào được dùng? Lệnh sau không có `--profile` sẽ chọn gì?
2. Vì sao `aliyun configure set --profile prod --region cn-shanghai` có thể ảnh hưởng các lệnh kế tiếp của terminal?
3. Nếu STS chạy thành công nhưng ECS báo `AccessDenied`, phải kiểm tra những lớp nào?
4. Profile có tên `prod-readonly` đã chắc chắn có quyền read-only chưa? Phân biệt **tên profile** và **RAM policy thực tế**.
5. Vì sao `EcsRamRole` không hoạt động trên laptop? ACK có RRSA nên dùng mode nào?
6. Khi dùng OpenAPI truyền thống và lệnh plugin, tham số region có thể khác nhau thế nào?
7. Vì sao không thể coi file `~/.aliyun/config.json` như một file cấu hình bình thường để commit vào Git?
8. Sử dụng CLI trước khi chạy Terraform/ROS đem lại bước kiểm chứng nào, và vì sao provider IaC vẫn cần cấu hình credential riêng?

Lỗi tư duy cần tránh là **“tôi đã switch sang dev nên mọi lệnh luôn chạy dev”**; một biến môi trường hoặc `--profile` có thể đổi quyết định thực thi. Tương tự, đổi region không đổi account, và STS thành công không đồng nghĩa với quyền thao tác tài nguyên.

## 12. Tài liệu tham khảo chính thức

Các tài liệu Alibaba Cloud dưới đây dùng để đối chiếu CLI thực tế tại thời điểm triển khai:

1. [Alibaba Cloud CLI — giới thiệu sản phẩm](https://www.alibabacloud.com/help/en/cli/what-is-alibaba-cloud-cli).
2. [Cài đặt, nâng cấp và gỡ CLI](https://www.alibabacloud.com/help/en/cli/install-update-alibaba-cloud-cli).
3. [Bắt đầu sử dụng Alibaba Cloud CLI](https://www.alibabacloud.com/help/en/cli/quickly-start-using-alibaba-cloud-cli).
4. [Cấu hình và quản lý credential/profile](https://www.alibabacloud.com/help/en/cli/configure-credentials).
5. [Biến môi trường của Alibaba Cloud CLI](https://www.alibabacloud.com/help/en/cli/environment-variables).
6. [Tham số toàn cục của CLI](https://www.alibabacloud.com/help/en/cli/command-line-options).
7. [Tham số operation và hướng dẫn `--help`](https://www.alibabacloud.com/help/en/cli/understanding-command-line-parameters).
8. [Mode EcsRamRole cho ECS/ECI](https://www.alibabacloud.com/help/en/cli/ecs-ram-role).
9. [RamRoleArn và ChainableRamRoleArn](https://www.alibabacloud.com/help/en/cli/ram-role-credentials).
10. [OIDC, CloudSSO và credential nâng cao](https://www.alibabacloud.com/help/en/cli/other-credentials-oidc-cloudsso-external-credentialsuri-bearertoken).
11. [Safety policy cho Alibaba Cloud CLI](https://www.alibabacloud.com/help/en/cli/safety-policy).

Trong một quy trình tự động hóa đáng tin cậy, mỗi lệnh cần có **profile, danh tính thật, account ID, region và quyền đã được kiểm tra**. Việc chọn profile tường minh giúp script lặp lại nhất quán; kiểm soát phía server và preflight giúp giảm nguy cơ thao tác nhầm giữa dev, staging và production.
