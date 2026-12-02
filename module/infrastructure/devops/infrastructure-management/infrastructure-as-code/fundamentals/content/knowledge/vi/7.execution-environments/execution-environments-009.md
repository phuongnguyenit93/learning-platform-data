# Kiểm tra môi trường đích trước khi cho phép thay đổi

Một lệnh IaC có thể tạo, cập nhật, thay thế hoặc xóa nhiều tài nguyên trong một lần chạy. Nếu pipeline dùng nhầm tài khoản cloud, subscription, project, region, workspace hoặc backend state, một cấu hình hợp lệ vẫn có thể tác động đến môi trường ngoài dự kiến. Chẳng hạn, một pull request chỉ nhằm cập nhật staging nhưng runner lại nhận thông tin xác thực của production; lệnh `terraform apply` khi đó có thể thay đổi tài nguyên production.

Vì vậy, trước khi cho phép thay đổi hạ tầng, nhóm cần xác minh rõ **môi trường đích**, **danh tính thực thi**, **phạm vi state** và **quyền được cấp**. Việc kiểm tra nên được tự động hóa thành một cổng preflight trong pipeline CI/CD và phải dừng ngay khi có thông tin không khớp.

## 1. Môi trường đích gồm những thành phần nào?

“Môi trường đích” không chỉ là tên `dev`, `staging` hay `prod`. Một lần thực thi IaC thường phụ thuộc vào nhiều thông tin cùng lúc:

| Thành phần | Cần xác minh | Ví dụ |
|---|---|---|
| Nền tảng và tenant | Đúng tổ chức hoặc tenant được phê duyệt | AWS account, Azure tenant |
| Account, subscription hoặc project | Đúng phạm vi sở hữu tài nguyên | AWS account ID, Azure subscription ID, GCP project ID |
| Region hoặc zone | Đúng khu vực triển khai | `ap-southeast-1` |
| Danh tính thực thi | Đúng user, role hoặc service account | IAM role dành cho pipeline staging |
| Workspace hoặc stack | Đúng tập tài nguyên được quản lý | Terraform workspace `staging`, Pulumi stack `orders/staging` |
| Backend và state | Đúng nơi lưu trạng thái của môi trường | Bucket và object key riêng cho staging |
| Bộ biến đầu vào | Đúng file biến, secret và cấu hình môi trường | `staging.tfvars` |
| Quyền thực thi | Đúng quyền và mức phê duyệt cho thao tác | Role chỉ được thay đổi tài nguyên staging |

Các giá trị này cần nhất quán với nhau. Ví dụ, workspace tên `staging` nhưng AWS credentials lại thuộc account production vẫn là cấu hình nguy hiểm. Tương tự, account đúng nhưng backend state trỏ đến state của môi trường khác cũng có thể làm công cụ lập kế hoạch trên phạm vi sai.

## 2. Xác minh danh tính và phạm vi cloud

Trước khi chạy plan hoặc apply, pipeline cần xác nhận danh tính mà CLI hoặc provider thực sự sử dụng. Không nên chỉ dựa vào tên profile, tên biến hoặc nhãn môi trường do người chạy tự nhập.

### 2.1. AWS

Với AWS, lệnh `sts get-caller-identity` trả về account ID và ARN của danh tính hiện tại. Pipeline có thể so sánh account ID và role với giá trị mong đợi:

```bash
aws sts get-caller-identity
```

Kết quả có thể gồm:

```json
{
  "UserId": "AROAEXAMPLE:ci-session",
  "Account": "123456789012",
  "Arn": "arn:aws:sts::123456789012:assumed-role/iac-deployer-staging/ci-session"
}
```

Account ID cho biết lệnh đang chạy trong tài khoản nào; ARN cho biết danh tính hoặc role được sử dụng. Nhóm nên so sánh cả hai để tránh trường hợp pipeline dùng đúng account nhưng assume nhầm role có quyền rộng hơn dự kiến.

### 2.2. Azure và Google Cloud

Với Azure CLI, có thể kiểm tra subscription và tenant đang được chọn:

```bash
az account show --query "{subscription:id, tenant:tenantId, name:name}" -o json
```

Với Google Cloud CLI, có thể kiểm tra project và tài khoản đang hoạt động:

```bash
gcloud config get-value project
gcloud auth list --filter=status:ACTIVE
```

Các lệnh trên chỉ là bước quan sát. Pipeline vẫn phải so sánh kết quả với ID mong đợi được lưu trong cấu hình bảo vệ của môi trường. Tên hiển thị của subscription hoặc project có thể giống nhau; nên ưu tiên ID ổn định thay vì chỉ so sánh tên.

## 3. Xác minh region, workspace, stack và backend

Ngay cả khi danh tính đúng, pipeline vẫn cần xác minh nơi công cụ sẽ quản lý tài nguyên và nơi state được lưu.

### 3.1. Region hoặc location

Region có thể được cấu hình ở provider, biến đầu vào, biến môi trường hoặc tham số pipeline. Nếu các nguồn cấu hình mâu thuẫn, công cụ có thể triển khai ở vùng ngoài dự kiến.

Nên chọn một nguồn cấu hình chuẩn cho từng môi trường, truyền rõ giá trị đó vào provider và kiểm tra lại trước khi plan. Ví dụ với Terraform:

```hcl
variable "aws_region" {
  type = string
}

provider "aws" {
  region = var.aws_region
}
```

Pipeline staging truyền `aws_region=ap-southeast-1`; pipeline production dùng giá trị đã được phê duyệt cho production. Không nên để region phụ thuộc ngầm vào cấu hình cá nhân trên máy runner.

### 3.2. Terraform workspace

Terraform workspace cho phép một cấu hình làm việc với nhiều state riêng biệt. Có thể xem workspace hiện tại bằng:

```bash
terraform workspace show
```

Trước khi chạy plan, pipeline cần so sánh tên workspace với môi trường được chọn. Nếu không khớp, pipeline phải dừng và yêu cầu sửa cấu hình.

Tuy nhiên, workspace chỉ là một cơ chế phân chia state trong một backend. Workspace không tự tạo ranh giới bảo mật mạnh giữa các môi trường. Với production, nhóm nên cân nhắc backend, quyền truy cập và pipeline riêng để giảm khả năng một thao tác ở staging tác động đến production.

### 3.3. Pulumi stack và CloudFormation stack

Pulumi có thể xác định stack đang chọn bằng:

```bash
pulumi stack
```

Tên stack nên gắn rõ dự án và môi trường, chẳng hạn `orders/staging` hoặc `orders/production`. Pipeline cần kiểm tra stack hiện tại trước khi chạy `pulumi preview` hoặc `pulumi up`.

Với CloudFormation, cần xác minh AWS account, region và tên stack trước khi tạo hoặc cập nhật. Một stack có tên giống nhau ở hai region hoặc hai account vẫn là hai phạm vi tài nguyên khác nhau. Nên truyền rõ region và stack name trong pipeline, sau đó kiểm tra stack tồn tại thuộc đúng account và region dự kiến.

### 3.4. Backend và state

Backend state cần được xác minh độc lập với provider. Với Terraform, backend có thể nằm ở một bucket hoặc dịch vụ state khác, thậm chí ở account riêng. Vì thế, xác nhận AWS account dùng để tạo tài nguyên chưa đủ để chứng minh backend đang trỏ đúng state.

Nhóm nên kiểm soát:

- Tên backend và vị trí lưu state.
- Bucket/container, key hoặc prefix theo môi trường.
- Workspace mapping và cơ chế khóa.
- Account hoặc role được phép đọc, ghi state.
- Mã hóa, sao lưu, lịch sử phiên bản và quyền khôi phục.

Không nên ghi thông tin xác thực hoặc bí mật backend trực tiếp vào mã nguồn. Dùng cơ chế cấp phát credentials an toàn của runner hoặc secret manager. Không đưa state vào log công khai; state có thể chứa thuộc tính nhạy cảm của tài nguyên.

## 4. Ví dụ preflight cho Terraform trên AWS

Ví dụ sau kiểm tra account, role, region và workspace trước khi tạo plan. Các giá trị mong đợi được truyền từ cấu hình bảo vệ của pipeline. Script dừng nếu bất kỳ điều kiện nào không đạt.

```bash
#!/usr/bin/env bash
set -euo pipefail

: "${EXPECTED_AWS_ACCOUNT_ID:?EXPECTED_AWS_ACCOUNT_ID is required}"
: "${EXPECTED_IAC_ROLE_NAME:?EXPECTED_IAC_ROLE_NAME is required}"
: "${EXPECTED_AWS_REGION:?EXPECTED_AWS_REGION is required}"
: "${EXPECTED_TF_WORKSPACE:?EXPECTED_TF_WORKSPACE is required}"
: "${TF_VAR_FILE:?TF_VAR_FILE is required}"
: "${AWS_REGION:?AWS_REGION is required}"

ACTUAL_ACCOUNT_ID="$(aws sts get-caller-identity --query Account --output text)"
ACTUAL_ARN="$(aws sts get-caller-identity --query Arn --output text)"

if [[ "$ACTUAL_ACCOUNT_ID" != "$EXPECTED_AWS_ACCOUNT_ID" ]]; then
  echo "Preflight failed: unexpected AWS account." >&2
  exit 1
fi

case "$ACTUAL_ARN" in
  "arn:aws:sts::${EXPECTED_AWS_ACCOUNT_ID}:assumed-role/${EXPECTED_IAC_ROLE_NAME}/"*)
    ;;
  *)
    echo "Preflight failed: unexpected IAM role." >&2
    exit 1
    ;;
esac

if [[ "$AWS_REGION" != "$EXPECTED_AWS_REGION" ]]; then
  echo "Preflight failed: unexpected AWS region." >&2
  exit 1
fi

terraform init -input=false

ACTUAL_WORKSPACE="$(terraform workspace show)"
if [[ "$ACTUAL_WORKSPACE" != "$EXPECTED_TF_WORKSPACE" ]]; then
  echo "Preflight failed: unexpected Terraform workspace." >&2
  exit 1
fi

terraform validate
terraform plan \
  -input=false \
  -var-file="$TF_VAR_FILE" \
  -var="aws_region=$EXPECTED_AWS_REGION" \
  -out=tfplan
```

Ví dụ giả định runner đã được cấp AWS credentials và các biến môi trường mong đợi từ cấu hình bảo vệ; AWS CLI và Terraform provider dùng cùng chuỗi credentials. Nếu provider dùng `assume_role`, profile riêng hoặc provider alias đến account khác, cần kiểm tra danh tính hiệu lực của từng provider đích. `AWS_REGION` phải được thiết lập rõ trước khi chạy script. Trong một pipeline hoàn chỉnh, nhóm cũng phải xác minh backend bucket/key hoặc workspace mapping theo môi trường trước khi cho phép thao tác state; backend có thể dùng danh tính riêng với provider.

Script chỉ tạo plan. Sau đó pipeline có thể lưu plan ở nơi hạn chế quyền truy cập, trình bày kết quả cho reviewer và yêu cầu phê duyệt theo chính sách môi trường. Chỉ bước triển khai đã được bảo vệ mới được phép apply đúng plan đã duyệt. Nếu cấu hình hoặc đầu vào thay đổi sau khi plan được tạo, cần tạo và review plan mới.

## 5. Đưa preflight vào pipeline CI/CD

Preflight nên chạy ở đầu job triển khai, trước những bước có thể thay đổi hạ tầng. Một pipeline có thể được tổ chức theo trình tự:

```mermaid
flowchart TD
    A["Pull request hoặc yêu cầu triển khai"] --> B["Chọn môi trường từ cấu hình được bảo vệ"]
    B --> C["Cấp credentials theo môi trường"]
    C --> D["Kiểm tra account, tenant hoặc project"]
    D --> E["Kiểm tra region và danh tính thực thi"]
    E --> F["Kiểm tra workspace, stack và backend state"]
    F --> G["Validate và tạo plan / preview"]
    G --> H["Review tác động và phê duyệt"]
    H --> I["Áp dụng thay đổi"]
    I --> J["Kiểm tra sau triển khai"]
```

Các bước kiểm tra phải có khả năng làm pipeline thất bại. Nếu script chỉ in cảnh báo nhưng vẫn chạy tiếp, nó không tạo được cổng bảo vệ thực sự.

Một số nguyên tắc triển khai:

- Lấy môi trường từ branch, tag, release hoặc lựa chọn đã được pipeline giới hạn; không cho phép đầu vào tùy ý quyết định role production.
- Dùng credentials ngắn hạn và role riêng cho từng môi trường nếu nền tảng hỗ trợ.
- Cấu hình account ID, tenant ID, project ID, region, workspace và backend mong đợi thành biến bảo vệ hoặc cấu hình được review.
- Đưa preflight vào mọi đường triển khai, kể cả chạy thủ công qua workflow dispatch.
- Chặn apply khi account, role, workspace hoặc state không khớp.
- Yêu cầu phê duyệt bổ sung cho production và các thao tác có thể thay thế hoặc xóa tài nguyên.
- Lưu kết quả kiểm tra cùng commit, plan, người phê duyệt và lần triển khai để phục vụ truy vết.

## 6. Phân quyền theo môi trường

Kiểm tra môi trường giúp phát hiện cấu hình sai, nhưng phân quyền mới giới hạn mức độ tác động nếu một bước kiểm tra bị thiếu hoặc bị cấu hình sai.

Nên cấp quyền tối thiểu theo mục đích:

| Môi trường | Danh tính pipeline | Phạm vi quyền gợi ý |
|---|---|---|
| Development | Role dành cho dev | Tạo và cập nhật tài nguyên trong account/project dev |
| Staging | Role dành cho staging | Thay đổi tài nguyên staging, không có quyền production |
| Production | Role triển khai production | Chỉ cấp cho workflow được bảo vệ và sau phê duyệt |

Không nên dùng một access key hoặc role có quyền quản trị toàn bộ tổ chức cho tất cả môi trường. Khi có thể, dùng federation hoặc OIDC để runner nhận credentials ngắn hạn; giới hạn trust policy theo repository, branch, workflow hoặc môi trường đã phê duyệt.

Với production, có thể tách quyền đọc để lập plan và quyền ghi để apply. Việc tách này cần được thiết kế theo khả năng của provider và công cụ, vì plan đôi khi cần quyền đọc bổ sung hoặc thao tác phụ trợ. Dù dùng mô hình nào, quyền ghi production nên được giới hạn cho job đã qua review và phê duyệt.

## 7. Xử lý khi kiểm tra thất bại

Preflight thất bại là tín hiệu phải dừng trước khi thay đổi hạ tầng. Người vận hành cần đọc nguyên nhân và xác định lớp cấu hình nào không khớp.

| Tình huống | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Sai account hoặc project | Runner nhận nhầm credentials hoặc cấu hình môi trường | Kiểm tra danh tính, role assumption và biến bảo vệ |
| Sai region | Biến đầu vào, provider hoặc cấu hình CLI không thống nhất | Xác định nguồn region chuẩn và truyền rõ giá trị |
| Sai workspace/stack | Job chọn nhầm state hoặc stack | Dừng job, xác minh phạm vi rồi chọn lại bằng quy trình được kiểm soát |
| Sai backend hoặc state key | Cấu hình backend hoặc mapping môi trường bị nhầm | Kiểm tra bucket/key/prefix, quyền và lịch sử state |
| Role không đúng | Trust policy hoặc cấu hình assume role sai | Sửa cấu hình cấp credentials và kiểm tra quyền |
| Thiếu biến đầu vào | File biến hoặc secret chưa được gắn với môi trường | Bổ sung qua secret manager hoặc cấu hình pipeline được bảo vệ |
| Plan có thay đổi ngoài dự kiến | Drift, dependency hoặc đầu vào sai | Không apply; điều tra plan và trạng thái thực tế |

Không nên khắc phục bằng cách bỏ qua bước kiểm tra hoặc thay giá trị mong đợi cho đến khi pipeline chạy qua. Mọi điều chỉnh đối với môi trường đích cần được xác nhận với cấu hình triển khai đã được phê duyệt.

## 8. Kiểm tra lại sau khi thay đổi

Preflight xác nhận điểm bắt đầu của lần triển khai. Sau khi apply, nhóm vẫn cần xác minh tài nguyên được tạo hoặc cập nhật trong đúng môi trường.

Các kiểm tra sau triển khai có thể gồm:

- Truy vấn account, project, region và danh tính đã dùng trong job.
- Xác nhận tài nguyên có ID, tên, tag và thuộc tính đúng yêu cầu.
- Kiểm tra trạng thái ứng dụng, kết nối mạng, quyền và dịch vụ phụ thuộc.
- Kiểm tra state đã được cập nhật và không có lỗi khóa hoặc ghi state.
- Lưu plan, kết quả apply, commit và thông tin phê duyệt theo chính sách lưu trữ.
- Thiết lập giám sát để phát hiện thay đổi ngoài quy trình và sai lệch cấu hình.

Nếu kiểm tra sau triển khai thất bại, nhóm cần đánh giá tác động trước khi chạy lại hoặc rollback. Rollback hạ tầng không luôn khôi phục được dữ liệu; cơ sở dữ liệu, object storage và các tài nguyên có trạng thái cần quy trình phục hồi riêng.

## 9. Những sai lầm cần tránh

- **Chỉ kiểm tra tên môi trường:** biến `ENV=staging` không chứng minh credentials, provider và backend thực sự thuộc staging.
- **Chỉ kiểm tra account ID:** cùng account vẫn có thể dùng nhầm role hoặc quyền quá rộng.
- **Xem workspace là ranh giới bảo mật:** workspace giúp tách state nhưng không thay thế account, role, backend và quyền riêng.
- **Bỏ qua backend:** provider có thể trỏ đúng môi trường trong khi state lại thuộc môi trường khác.
- **Dựa vào cấu hình cá nhân của runner:** profile, region hoặc context còn sót từ lần chạy trước có thể làm thay đổi đích triển khai.
- **Tự động chuyển workspace khi không khớp:** thao tác chọn workspace sai có thể khiến pipeline làm việc trên state ngoài dự kiến; cần dừng và xác minh.
- **Cho phép bỏ qua preflight:** cờ skip hoặc đường chạy đặc biệt có thể vô hiệu hóa lớp bảo vệ quan trọng.
- **Dùng cùng credentials cho mọi môi trường:** một lỗi cấu hình có thể mở rộng phạm vi tác động đến production.
- **Apply lại plan cũ sau khi đầu vào thay đổi:** plan cần được tạo và review lại khi cấu hình hoặc trạng thái môi trường đã thay đổi.

## Kết luận

Kiểm tra môi trường đích là cổng bảo vệ cần có trước khi IaC được phép thay đổi hạ tầng. Nhóm cần xác minh account hoặc project, region, danh tính và role, workspace hoặc stack, backend state, biến đầu vào và quyền thực thi. Khi được tự động hóa trong CI/CD, preflight giúp phát hiện sớm cấu hình sai, ngăn triển khai nhầm môi trường và tạo bằng chứng truy vết. Kết hợp kiểm tra này với quyền tối thiểu, phê duyệt production, review plan và xác minh sau triển khai giúp quy trình IaC an toàn và có thể dự đoán hơn.
