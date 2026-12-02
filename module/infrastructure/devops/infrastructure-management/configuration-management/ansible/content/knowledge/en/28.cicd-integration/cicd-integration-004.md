# Cấp thông tin xác thực ngắn hạn hoặc có phạm vi giới hạn cho CI

## 1. Bài toán: pipeline phải có quyền, nhưng không nên giữ quyền vô thời hạn

Khi tích hợp Ansible vào CI/CD, pipeline cần xác thực để đọc inventory, truy cập các máy được quản lý, gọi API cloud, lấy bí mật và đôi khi thay đổi cấu hình production. Cách đơn giản là tạo một tài khoản quản trị rồi lưu mật khẩu hoặc SSH private key dưới dạng secret của hệ thống CI. Nhưng nếu runner, workflow hoặc một dependency bị xâm nhập, kẻ tấn công có thể sử dụng credential đã lấy **ngay cả sau khi job kết thúc**, đặc biệt khi credential có quyền rộng và không có thời điểm hết hạn.

**Thông tin xác thực ngắn hạn** (short-lived credentials) tự hết hiệu lực sau một khoảng thời gian ngắn, ví dụ token phiên 15 phút hoặc SSH certificate có thời hạn vài phút. **Thông tin xác thực có phạm vi giới hạn** (scoped credentials) chỉ cho phép đúng hành động cần thiết, chẳng hạn đọc danh sách máy staging hoặc cấu hình một nhóm host, thay vì toàn bộ tài khoản cloud/cluster.

Hai tính chất này bổ sung cho nhau: token hết hạn nhanh vẫn nguy hiểm nếu có quyền `Administrator` trong 15 phút; một token chỉ đọc cũng có thể bị lạm dụng lâu dài nếu không bao giờ hết hạn. CI tốt nên dùng **định danh workload có thể xác minh, quyền tối thiểu, thời hạn ngắn và kiểm soát môi trường**.

Trong module `DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE`, bài học vận dụng inventory, playbook, modules, roles, collections, Jinja2, Ansible Vault và các bước kiểm tra trước khi chạy để cấp quyền CI hợp lý và vận hành nhiều máy nhất quán.

Sau bài học, bạn có thể:

1. Phân biệt **danh tính CI**, **token xác thực**, **credential phiên làm việc** và **quyền thực thi**.
2. Giải thích cơ chế OIDC federation để CI lấy credential ngắn hạn mà không lưu cloud access key dài hạn.
3. Thiết kế quyền cloud API, SSH vào managed nodes, `become` và secret manager theo từng công việc.
4. Viết một workflow CI và playbook Ansible mẫu sử dụng AWS STS credential tạm thời cho công việc chỉ đọc.
5. Hiểu cách SSH certificate và dynamic secrets giảm rủi ro khi cấu hình server qua Ansible.
6. Kiểm tra claim, expiration, logs, phạm vi host và cách ứng phó khi credential bị lộ hoặc hết hạn giữa job.

> **Phân biệt quan trọng:** Ansible Vault mã hóa giá trị **khi lưu trữ**; nó không tự biến mật khẩu SSH hoặc API key thành thông tin xác thực ngắn hạn. Muốn giảm tuổi thọ credential phải sử dụng cơ chế phát hành, hết hạn và thu hồi của hệ thống xác thực tương ứng.

## 2. Ai đang xác thực với ai?

Trong một pipeline, ít nhất có bốn chủ thể cần phân biệt:

| Chủ thể | Ví dụ | Vai trò |
| --- | --- | --- |
| **Hệ thống CI/runner** | GitHub Actions, GitLab CI, Jenkins agent | Chạy workflow, build artifacts và gọi Ansible |
| **Identity provider (IdP)** | OIDC issuer của CI | Xác nhận job đến từ repo, ref/branch, môi trường hoặc workflow nhất định |
| **Credential issuer/broker** | AWS STS, cloud workload identity federation, secret manager, SSH certificate authority | Kiểm tra danh tính CI và phát hành credential đúng phạm vi/thời hạn |
| **Hệ thống đích** | Cloud API, Linux SSH, Kubernetes API, network devices | Quyết định có chấp nhận credential và cho phép hành động hay không |

Luồng điển hình của OIDC federation:

```mermaid
flowchart TD
    A["Job CI trên runner"] --> B["Yêu cầu OIDC token từ CI issuer"]
    B --> C["JWT có iss, aud, sub, exp và claims"]
    C --> D["Credential broker / STS xác minh token và trust policy"]
    D --> E{"Danh tính và claims hợp lệ?"}
    E -- Không --> X["Từ chối phát hành quyền"]
    E -- Có --> F["Cấp credential thời hạn ngắn + quyền giới hạn"]
    F --> G["Ansible trong đúng job"]
    G --> H["Cloud API / SSH / Kubernetes theo quyền được cấp"]
    H --> I["Log kiểm toán và kiểm tra kết quả"]
```

CI thường nhận một **OIDC ID token** có chữ ký và dùng nó để đổi lấy credential của hệ thống đích. Token OIDC chứng minh danh tính job khi bên nhận xác minh đầy đủ; nó **không tự trở thành** SSH private key hoặc AWS access key. AWS STS có thể đổi token thành AWS session credentials; một SSH CA/broker có thể xác minh token rồi ký public key dùng để đăng nhập host.

### Các thuộc tính cần kiểm tra trên OIDC token

| Thuộc tính | Ý nghĩa | Kiểm soát cần có |
| --- | --- | --- |
| `iss` (issuer) | Ai phát hành token | Chỉ chấp nhận issuer CI đã đăng ký tin cậy |
| `aud` (audience) | Token dành cho dịch vụ/broker nào | Phải khớp audience broker yêu cầu, tránh dùng sai mục đích |
| `sub` (subject) | Danh tính job/repo/branch/environment theo quy tắc của IdP | Giới hạn đúng repo và protected ref/environment, tránh wildcard rộng |
| `exp`, `nbf`, `iat` | Thời gian hết hạn, bắt đầu có hiệu lực và phát hành | Kiểm tra thời gian token còn hợp lệ, clock skew và TTL |
| Các claims bổ sung | Repository, workflow, run, environment, actor nếu IdP cung cấp | Chỉ tin claims sau xác minh chữ ký và theo chính sách của broker |

Một JWT trông giống JSON hợp lệ chưa chứng minh nó đáng tin: broker phải xác minh chữ ký bằng khóa của issuer được tin cậy, kiểm tra `iss`, `aud`, thời hạn và các điều kiện danh tính. **Không đọc payload JWT rồi tự coi các trường là đáng tin**. Bên nhận cũng phải chấp nhận đúng loại token cho mục đích xác thực đó.

## 3. So sánh các phương án cấp credential cho CI

| Phương án | Thời hạn | Phạm vi điển hình | Ưu điểm | Giới hạn |
| --- | --- | --- | --- | --- |
| **OIDC federation → cloud STS** | Theo session, thường tính bằng phút/giờ | IAM role và policy của job | Không cần lưu cloud access key dài hạn trong CI | Phải cấu hình trust policy chính xác và tránh role quá rộng |
| **OIDC federation → secret broker** | Token/lease có TTL | Policy theo path, role, namespace | Dynamic credentials có thể được cấp/thu hồi riêng | Cần vận hành broker và lifecycle của lease |
| **SSH user certificate ngắn hạn** | Theo thời hạn trên cert | Principal, username, host/domain theo chính sách SSH CA | Không cần lưu một private key SSH dài hạn cho mọi job | Phải có SSH CA, trust cấu hình trên host và signer an toàn |
| **Kubernetes ServiceAccount token qua TokenRequest** | Thời hạn do API server giới hạn | RBAC theo namespace/resources/verbs | Có thể phục vụ job cần thao tác Kubernetes API | Token vẫn là bearer credential, phải bảo vệ và xử lý rotation |
| **API token cố định nhưng scope hẹp** | Đến khi thu hồi/hết hạn do nhà cung cấp | Resource/actions cụ thể | Dùng được khi dịch vụ không hỗ trợ federation | Rủi ro tồn lưu lâu; cần rotation, kiểm toán và hạn chế sử dụng |
| **SSH key/mật khẩu dùng chung, quyền cao** | Thường dài hạn | Nhiều host hoặc quyền quản trị | Dễ bắt đầu | Rủi ro cao, khó truy vết và khó thu hồi chọn lọc |

Không phải hệ thống nào cũng phát hành credential động. Khi bắt buộc dùng static secret, hãy thiết lập **scope nhỏ nhất, một credential cho một môi trường và mục đích, expiration/rotation phù hợp, lưu trong secret store có kiểm soát và quy trình thu hồi rõ ràng**.

## 4. Thiết kế quyền tối thiểu dựa trên công việc

Trước khi cấp credential, hãy mô tả chính xác **job sẽ làm gì**. Ví dụ:

| Loại job | Hành động cần thiết | Quyền nên cấp | Quyền không nên cấp |
| --- | --- | --- | --- |
| Lint/syntax test | `ansible-lint`, `--syntax-check` trên file | Đọc repository và dependencies đã phê duyệt | Production cloud/SSH credentials |
| Kiểm tra inventory cloud staging | Liệt kê instance được định danh bằng tag | Quyền đọc API tương ứng trong account/region staging | Tạo/xóa instance hoặc truy cập production |
| Kiểm tra trạng thái server | SSH vào nhóm host staging, thực thi task chỉ đọc | Principal SSH của job đọc; không `become` nếu không cần | SSH mọi host bằng tài khoản root |
| Triển khai staging | Quản lý đúng ứng dụng/dịch vụ staging | Quyền ghi có giới hạn đối với nhóm tài nguyên | Sửa IAM, network, tất cả tài khoản/cluster |
| Triển khai production | Chỉ vào hosts/namespace mục tiêu, theo approval | Quyền riêng cho protected environment với TTL phù hợp | Tái sử dụng credential staging hoặc credential admin chung |

**Hai lớp kiểm soát độc lập** cần đi cùng nhau:

- **Bên phát hành credential:** trust policy quyết định job nào *được nhận credential*. Ví dụ chỉ workflow từ protected branch của repository được cấp role staging.
- **Bên sử dụng credential:** IAM/RBAC/sudoers/SSH principals quyết định credential đó *được phép làm gì*. Trust policy chặt nhưng role mang quyền quản trị rộng vẫn là thiết kế yếu.

Riêng Ansible còn có **phạm vi inventory**. `--limit web_staging` giúp giảm phạm vi vận hành, nhưng **không thay thế** IAM/RBAC/SSH policy; người lấy được credential rộng vẫn có thể truy cập mục tiêu khác ngoài playbook đã review.

## 5. Ví dụ hoàn chỉnh: GitHub Actions OIDC → AWS STS → Ansible chỉ đọc

Phần này minh họa một CI job **đọc danh sách EC2 staging** thông qua collection `amazon.aws`. Job lấy credential tạm thời bằng OIDC, không lưu `AWS_ACCESS_KEY_ID`/`AWS_SECRET_ACCESS_KEY` dài hạn trong GitHub repository secrets.

> Các tên tài khoản, repository, role, region và tài nguyên trong ví dụ là **giả định**. Ví dụ cần cloud account, OIDC provider và IAM role đã được quản trị viên thiết lập; không thể chạy nguyên xi trên một tài khoản chưa cấu hình trust.

### 5.1. Tạo trust policy cho role ở phía AWS

Giả sử repo GitHub là `example-org/infra-ansible`, workflow chỉ được phép lấy role khi chạy từ branch `main`. Role ở account AWS ví dụ `111122223333` có trust policy:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "AllowOnlyApprovedRepositoryMain",
      "Effect": "Allow",
      "Principal": {
        "Federated": "arn:aws:iam::111122223333:oidc-provider/token.actions.githubusercontent.com"
      },
      "Action": "sts:AssumeRoleWithWebIdentity",
      "Condition": {
        "StringEquals": {
          "token.actions.githubusercontent.com:aud": "sts.amazonaws.com",
          "token.actions.githubusercontent.com:sub": "repo:example-org/infra-ansible:ref:refs/heads/main"
        }
      }
    }
  ]
}
```

Các điểm cần hiểu:

1. `Principal.Federated` yêu cầu OIDC provider `token.actions.githubusercontent.com` đã tồn tại và được cấu hình tin cậy trong đúng AWS account.
2. `aud: sts.amazonaws.com` ràng buộc token được cấp cho AWS STS.
3. `sub` ở ví dụ giới hạn **đúng repository và branch main**. Nếu không giới hạn, workflow từ repo hoặc nhánh không được tin cậy có thể lấy quyền.
4. Nếu workflow dùng **GitHub Environment** (ví dụ `environment: production`), định dạng `sub` mặc định có thể chuyển thành dạng `repo:example-org/infra-ansible:environment:production`. Khi đó phải cập nhật trust policy và áp dụng **environment protection rules**; không giả định trust policy theo branch ở trên vẫn khớp.

Không nên dùng `StringLike` với wildcard `repo:example-org/*` hoặc `repo:*` để “cho dễ chạy” vì làm rộng nguồn cấp quyền. Tách role theo staging/production, yêu cầu phê duyệt khi lấy quyền production và chỉ cho phép workflow trusted.

### 5.2. Policy quyền đọc thực sự của role

Trust policy chỉ quyết định **ai được assume role**. Quyền khi đã assume được xác định bởi identity policy gắn vào role. Với ví dụ chỉ liệt kê EC2 trong region `ap-southeast-1`:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "DescribeStagingInventoryRegion",
      "Effect": "Allow",
      "Action": "ec2:DescribeInstances",
      "Resource": "*",
      "Condition": {
        "StringEquals": {
          "aws:RequestedRegion": "ap-southeast-1"
        }
      }
    }
  ]
}
```

Một số hành động `Describe`, bao gồm `ec2:DescribeInstances`, **không hỗ trợ giới hạn quyền theo từng instance ARN**, nên `Resource: "*"` được dùng cho hành động đó. Điều kiện region giới hạn nơi gọi API; filter theo tag ở playbook **chỉ lọc kết quả truy vấn**, không tạo ranh giới phân quyền bổ sung. Nếu bắt buộc phân tách dữ liệu staging và production mạnh hơn, hãy dùng account hoặc ranh giới IAM phù hợp, không dựa vào filter tag ở playbook.

Role chỉ có quyền đọc và không có quyền `ec2:TerminateInstances`, `iam:PassRole` hoặc `iam:*`. Kiểm tra các chính sách khác, permission boundary và SCP nếu tổ chức sử dụng; không mặc định một policy ví dụ mô tả toàn bộ quyền thực tế.

### 5.3. Playbook Ansible đọc trạng thái cloud

Tệp minh họa `playbooks/verify-staging-ec2.yml`:

```yaml
---
- name: Xác minh danh sách EC2 staging từ CI
  hosts: localhost
  connection: local
  gather_facts: false

  vars:
    target_region: ap-southeast-1
    target_environment: staging

  tasks:
    - name: Chỉ cho phép chế độ truy vấn staging dự kiến
      ansible.builtin.assert:
        that:
          - target_region == 'ap-southeast-1'
          - target_environment == 'staging'

    - name: Đọc EC2 instances gắn tag môi trường
      amazon.aws.ec2_instance_info:
        region: "{{ target_region }}"
        filters:
          "tag:Environment": "{{ target_environment }}"
      register: ec2_inventory
      no_log: true

    - name: Chỉ in số lượng, không công khai inventory nhạy cảm
      ansible.builtin.debug:
        msg: "Số EC2 instances được trả về: {{ ec2_inventory.instances | length }}"
```

Module `amazon.aws.ec2_instance_info` được chạy tại controller và sử dụng AWS credentials theo cơ chế mặc định của AWS SDK/Boto3. Credential do job tạm thời cấp sẽ có trong môi trường tác vụ sau bước assume role. `no_log: true` giúp Ansible không ghi toàn bộ response ra console, nhưng không ngăn được mã độc trong workflow đọc credential đã cấp trên runner.

### 5.4. Workflow GitHub Actions minh họa

Tệp `.github/workflows/verify-staging-ec2.yml`:

```yaml
name: Verify staging EC2 through Ansible

on:
  workflow_dispatch:

permissions:
  contents: read

jobs:
  verify-staging:
    if: github.ref == 'refs/heads/main'
    runs-on: ubuntu-latest
    timeout-minutes: 15
    permissions:
      contents: read
      id-token: write
    steps:
      - name: Checkout repository
        uses: actions/checkout@v4

      - name: Setup Python
        uses: actions/setup-python@v5
        with:
          python-version: "3.12"

      - name: Install approved Ansible dependencies
        run: |
          python -m pip install -r ci/requirements-python.txt
          ansible-galaxy collection install -r requirements.yml

      - name: Exchange GitHub OIDC token for AWS session
        uses: aws-actions/configure-aws-credentials@v4
        with:
          aws-region: ap-southeast-1
          role-to-assume: arn:aws:iam::111122223333:role/ansible-ci-staging-read
          role-duration-seconds: 900
          role-session-name: ansible-ci-staging-read

      - name: Verify cloud inventory using Ansible
        run: ansible-playbook -i 'localhost,' playbooks/verify-staging-ec2.yml
```

Workflow dùng trigger thủ công `workflow_dispatch`, kiểm tra branch `main` và cấp `id-token: write` **chỉ trong job cần federation**. Permission này cho phép job xin GitHub OIDC token; nó **không có nghĩa** job được quyền ghi vào mọi repository hoặc tự động được cấp AWS role. Role chỉ được cấp nếu AWS trust policy khớp.

Hai file phụ thuộc cần chuẩn bị trong repository thực tế:

```yaml
# requirements.yml — minh họa cấu trúc, thay version bằng bản đã kiểm thử
---
collections:
  - name: amazon.aws
    version: "<VERSION_DA_PHE_DUYET>"
```

```text
# ci/requirements-python.txt — minh họa, cần pin version trong CI thật
ansible-core
boto3
botocore
```

**Quan trọng:** `<VERSION_DA_PHE_DUYET>` là placeholder; phải thay bằng **phiên bản collection thực tế được nhóm thử nghiệm và chấp thuận** trước khi chạy. Tương tự, trong production nên pin các thư viện Python, collection, GitHub Actions bằng **commit SHA** đáng tin cậy, tránh chạy dependency thay đổi âm thầm. Một workflow chạy đúng chỉ chứng minh việc kết nối đã hoạt động ở thời điểm kiểm thử; không thể từ đó kết luận mọi vai trò cloud có quyền phù hợp.

### 5.5. Vì sao đây là credential ngắn hạn?

`aws-actions/configure-aws-credentials` sử dụng OIDC để gọi AWS STS `AssumeRoleWithWebIdentity` theo trust policy đã thiết lập. AWS cấp temporary access key, secret key và session token cho role; trong ví dụ `role-duration-seconds: 900` yêu cầu phiên khoảng **15 phút**, miễn là chính sách và giới hạn dịch vụ chấp nhận. Session sẽ hết hạn, không cần lưu access key dài hạn trong GitHub secrets.

Luồng phân quyền:

```text
GitHub job trên main
  -> GitHub OIDC token (chỉ job có id-token: write)
  -> AWS STS kiểm tra aud, sub, issuer, thời hạn
  -> IAM role ansible-ci-staging-read
  -> temporary AWS credentials, TTL khoảng 15 phút
  -> amazon.aws.ec2_instance_info
  -> chỉ được gọi ec2:DescribeInstances trong region được phép
```

Nếu job bị chiếm quyền ngay khi credential còn hiệu lực, kẻ tấn công vẫn có thể gọi API trong phạm vi role **cho đến khi session hết hạn hoặc quyền bị chặn**. Credential tạm thời giảm thời gian khai thác, không vô hiệu hóa mọi rủi ro ngay lập tức. Vì vậy cần hạn chế code không đáng tin, quyền action, network egress, log và theo dõi CloudTrail.

## 6. Với Ansible SSH đến Linux: SSH certificate ngắn hạn

Cloud STS credentials cấp ở ví dụ trên **không tự cấp quyền SSH** đến EC2 hoặc máy Linux khác. Nếu pipeline cần thực thi playbook cấu hình trên host, hãy thiết kế thêm kênh xác thực SSH riêng.

Một phương án là **OpenSSH user certificates** do SSH CA của tổ chức ký:

1. Runner tạo **private/public key mới cho mỗi job**. Private key chỉ nằm trên runner cô lập và bị hủy khi job kết thúc.
2. Job cung cấp OIDC token và public key cho **dịch vụ ký SSH**. Dịch vụ này xác minh issuer, audience, repository, môi trường, quyền được yêu cầu và thời hạn.
3. Dịch vụ ký public key thành SSH certificate với `valid_before` ngắn, `principals` cụ thể và các critical options thích hợp.
4. Các máy Linux đích tin **public key của SSH CA**, và chỉ chấp nhận principals được cấp cho tài khoản đích.
5. Ansible dùng private key theo job kèm certificate công khai tương ứng để SSH vào các host được phép.

```mermaid
flowchart LR
    A["CI tạo SSH keypair tạm thời"] --> B["Broker xác minh OIDC"]
    B --> C["SSH CA ký public key: TTL + principal"]
    C --> D["Runner nhận cert, giữ private key"]
    D --> E["Ansible SSH"]
    E --> F["sshd xác minh cert và trusted CA/principal"]
    F --> G["Tài khoản triển khai giới hạn"]
```

### 6.1. Cấu hình phía máy được quản lý

Ví dụ trên Linux host (do bộ phận hạ tầng áp dụng sau khi đã thiết lập SSH CA đúng quy trình), `sshd_config` có thể chứa:

```text
TrustedUserCAKeys /etc/ssh/trusted_ci_user_ca.pub
AuthorizedPrincipalsFile /etc/ssh/auth_principals/%u
```

Tài khoản `ansible-deploy` được cấu hình chỉ chấp nhận principal, ví dụ `ci-staging-config` trong `/etc/ssh/auth_principals/ansible-deploy`. Public key CA phải được phân phối an toàn; **private key SSH CA tuyệt đối không đưa vào runner CI**. Principal phải phù hợp nhóm host và môi trường.

Sau đó, bộ phận vận hành thiết lập thêm chính sách tài khoản, quyền truy cập host và quyền `sudo/become` theo nhu cầu. Việc có SSH certificate hợp lệ chỉ cho phép **xác thực SSH**; nó không tự tạo ra quyền root. Nếu dùng `sudoers`, giới hạn quyền theo lệnh được phê duyệt và thiết kế module phù hợp; không cấp `NOPASSWD: ALL` cho mọi job chỉ vì Ansible cần cấu hình một dịch vụ.

### 6.2. Các bước phía runner

Ví dụ lệnh Linux runner sau khi đã có biến `RUNNER_TEMP` của CI và đã thiết lập broker:

```bash
# Tạo private/public key mới cho chính job này.
ssh-keygen -q -t ed25519 -N '' -f "$RUNNER_TEMP/ansible_ci"
chmod 600 "$RUNNER_TEMP/ansible_ci"

# Dịch vụ ký SSH được ủy quyền xác thực OIDC rồi trả certificate.
# Đặt certificate do dịch vụ ký trả về tại:
# "$RUNNER_TEMP/ansible_ci-cert.pub"
# Không ký bằng private key CA trong runner.

# Xem principal và thời hạn của certificate công khai, không in private key.
ssh-keygen -L -f "$RUNNER_TEMP/ansible_ci-cert.pub"

# Ansible sử dụng key tạm thời và certificate cùng basename.
ANSIBLE_PRIVATE_KEY_FILE="$RUNNER_TEMP/ansible_ci" \
  ansible-playbook -i inventories/staging/hosts.yml site.yml \
  --limit web_staging --syntax-check
```

`--syntax-check` trong lệnh cuối **không thực sự SSH** tới thiết bị. Khi cần xác minh đăng nhập, thực thi một playbook **chỉ đọc** qua inventory staging rồi mới triển khai tác vụ thay đổi. Đoạn trên cố ý không đưa lệnh gọi broker vì API ký cert phụ thuộc hệ thống của tổ chức. Phải có bước lấy certificate hợp lệ trước khi dùng Ansible.

OpenSSH tự tìm tệp certificate có tên `<private-key>-cert.pub` cạnh private key khi cấu hình phù hợp; cũng có thể cấu hình tường minh `CertificateFile` trong SSH config. Thời hạn vài phút đến vài chục phút tùy yêu cầu triển khai; đừng phát cert quá ngắn khiến deployment đang chạy bị gián đoạn khi cần thiết lập **kết nối SSH mới**.

**Cần phân biệt:** Thời hạn SSH certificate được xác nhận khi tạo kết nối. Một kết nối SSH đang tồn tại có thể tiếp tục hoạt động sau thời điểm cert hết hạn, tùy cơ chế phiên và cấu hình. TTL không phải nút ngắt tức thời mọi phiên. Muốn ứng phó khẩn cấp, cần khả năng cô lập runner, ngắt phiên, thu hồi quyền hoặc dùng danh sách chứng chỉ/CA bị thu hồi theo thiết kế.

## 7. Khi dùng Secret Manager hoặc Vault để cấp credential động

Một số môi trường không dùng cloud IAM trực tiếp mà cần mật khẩu database, token API của thiết bị, token dịch vụ hoặc SSH certificate. Trong trường hợp đó, pipeline có thể xác thực với **secret manager** qua OIDC/JWT hoặc workload identity, rồi yêu cầu cấp **dynamic secrets** với TTL:

```text
CI workload identity (OIDC)
      |
      v
Secret broker xác thực issuer/audience/subject
      |
      v
Token của broker: policy theo path/role + TTL
      |
      v
Yêu cầu credential động: lease + TTL + khả năng revoke
      |
      v
Ansible chạy đúng tác vụ được phép
      |
      v
Job kết thúc: revoke nếu hỗ trợ + TTL tự hết hạn
```

Ví dụ policy có thể cho phép job staging **chỉ đọc** một secret path hoặc xin credential giới hạn cho nhóm database staging; job production phải dùng role và phê duyệt riêng. Broker phải xác minh identity thực sự của job và thực thi policy tại server. Việc pipeline tự ghi biến `ENVIRONMENT=staging` chưa đủ chứng minh nó được quyền staging.

Trong playbook, nếu credential đã được truyền an toàn từ broker vào biến `scoped_api_token`, có thể dùng:

```yaml
---
- name: Kiểm tra API với token đã được cấp phạm vi nhỏ
  hosts: localhost
  connection: local
  gather_facts: false
  tasks:
    - name: Gọi API kiểm tra trạng thái bằng token tạm
      ansible.builtin.uri:
        url: "{{ target_health_api_url }}"
        method: GET
        headers:
          Authorization: "Bearer {{ scoped_api_token }}"
        validate_certs: true
        status_code: [200]
        timeout: 10
      no_log: true
```

Trong ví dụ, `target_health_api_url` và `scoped_api_token` là dữ liệu do môi trường đáng tin cậy cấp, không phải giá trị hardcode. `no_log: true` hạn chế việc task ghi token hoặc response vào log; **không** ngăn mã độc có quyền chạy trên runner đọc token từ biến, file hoặc process memory. Phải giới hạn cả môi trường thực thi và quyền của các bước workflow.

### Ansible Vault khác credential động

| Tính chất | Ansible Vault | Credential động từ issuer/broker |
| --- | --- | --- |
| Mục tiêu | Mã hóa dữ liệu trong file/chuỗi khi lưu trữ | Phát hành quyền truy cập trong một khoảng thời gian |
| Thời hạn | Không tự hết hạn theo file mã hóa | Có TTL, session hoặc lease do hệ thống cấp |
| Thu hồi | Đổi hoặc vô hiệu hóa secret gốc, thay đổi quyền truy cập | Có thể revoke session/lease/role hoặc chờ hết TTL tùy hệ thống |
| Nguy cơ sau khi giải mã | Giá trị có thể tồn tại trong memory/log nếu sử dụng sai | Giá trị cũng có thể lộ trong job; TTL hạn chế cửa sổ lạm dụng |
| Phù hợp | Bảo vệ dữ liệu cấu hình nhạy cảm lưu trong Git | CI cần truy cập tạm thời đến cloud/API/SSH |

Có thể dùng **cả hai**: Vault bảo vệ dữ liệu cấu hình lưu trữ, còn runtime token hoặc SSH certificate được cấp ngắn hạn để pipeline thực thi. Không bao giờ để mật khẩu giải mã Vault và chính secrets của production cùng phạm vi truy cập với mọi pipeline PR.

## 8. Quy trình CI/CD nhiều giai đoạn và điểm cấp credential

Một pipeline Ansible nên thiết kế theo nguyên tắc **chỉ phát hành credential khi thật sự cần**:

```mermaid
flowchart TD
    A["PR hoặc commit"] --> B["Lint + syntax check, không có production secrets"]
    B --> C{"Review và policy checks đạt?"}
    C -- Không --> X["Dừng"]
    C -- Có --> D["Build môi trường Ansible với dependency đã pin"]
    D --> E["Staging job được tin cậy"]
    E --> F["Lấy credential staging ngắn hạn"]
    F --> G["--list-hosts, --check, kiểm tra thực tế staging"]
    G --> H{"Đạt acceptance tests?"}
    H -- Không --> Y["Rollback staging / điều tra"]
    H -- Có --> I["Production approval theo policy"]
    I --> J["Lấy credential production riêng, TTL phù hợp"]
    J --> K["Rollout giới hạn batch + xác minh hậu thay đổi"]
    K --> L["Audit, revoke nếu hỗ trợ, đóng session"]
```

### Vòng 1 — PR không có quyền production

Chạy lint, syntax check, kiểm tra YAML/roles/collections, unit tests. Với những kiểm tra không cần hệ thống đích, tránh tạo cloud STS session hay nạp SSH credential. Đặc biệt, không chạy workflow có quyền ghi production trên code chưa được tin cậy từ pull request của fork.

### Vòng 2 — staging với quyền riêng

Sau khi code được review, job staging mới yêu cầu credential. Xác nhận inventory và giới hạn:

```bash
ansible-playbook -i inventories/staging/hosts.yml site.yml --list-hosts
ansible-playbook -i inventories/staging/hosts.yml site.yml --syntax-check
ansible-playbook -i inventories/staging/hosts.yml site.yml \
  --check --diff --limit web_staging
```

`--check` và `--diff` chỉ phản ánh mức hỗ trợ của các modules và có thể vẫn truy cập dịch vụ thật để đọc trạng thái. Không xem nó là sandbox hoặc bảo đảm không có side effect với **mọi** plugin/command. Với hệ thống nhạy cảm, cần kiểm tra từng module, dùng staging cô lập và không cho chạy lệnh tùy ý từ PR không đáng tin.

### Vòng 3 — production sau phê duyệt

Tách role/service account cho production; dùng protected environment, approval, kiểm tra artifact và commit đã phê duyệt trước khi cấp credential. Nếu cần SSH vào host, xác định đúng nhóm host và quyền `become`. Dùng `serial`/`--limit` theo kế hoạch triển khai, kiểm tra sức khỏe sau mỗi batch và có rollback.

Đối với GitHub Actions, cần cân nhắc rủi ro khi dùng `pull_request_target` hoặc khi checkout và chạy code từ nguồn chưa được tin cậy trong job có thể xin OIDC token. Chỉ job có source code đã được kiểm soát và điều kiện tin cậy khớp bên broker mới nên được phát credential có quyền ghi.

## 9. TTL ngắn đến mức nào là đủ?

Không có một TTL phù hợp mọi job. Cần cân bằng **cửa sổ rủi ro** và **thời lượng thao tác hợp lệ**:

| Công việc | Cách tiếp cận TTL | Cần chú ý |
| --- | --- | --- |
| Kiểm tra API chỉ đọc trong vài phút | Session ngắn, ví dụ 10–15 phút nếu issuer cho phép | Chỉ tạo trước bước dùng; hết hạn sớm vẫn dễ chạy lại |
| Deploy một nhóm host nhỏ | TTL đủ cho thời gian tối đa hợp lý của batch | Dự phòng connect/retry, tăng sự cố nếu phiên hết hạn giữa batch |
| Rolling deployment dài | Tách thành các giai đoạn/batch hoặc hỗ trợ cấp lại token an toàn | Không dùng một session sắp hết hạn cho toàn bộ chiến dịch |
| SSH certificate | TTL theo thời gian cần tạo **kết nối mới**, ví dụ khoảng 10–30 phút trong lab | Kết nối đang mở không nhất thiết bị đóng khi cert hết hạn |
| Dynamic database/API credentials | TTL theo lease của broker và công việc | Nếu cần gia hạn, phải xử lý renew/revoke và trường hợp mất kết nối |

**Không thể suy luận** rằng “token 15 phút tức chỉ được tác động 15 phút”. Nếu lệnh đã thay đổi hạ tầng trước khi token hết hạn, thay đổi đó tồn tại sau đó. Trong các hệ thống cho phép session tiếp tục tồn tại hoặc renew, cần có kiểm soát phiên, kiểm toán và khả năng dừng rollout/thu hồi.

Nên đo thời lượng thực tế của job và chọn TTL với biên phù hợp theo chính sách. Cấp credential **sau** các bước build/lint dài, càng gần lúc sử dụng càng tốt. Tránh gia hạn vô hạn để che giấu một thiết kế workflow kéo dài bất thường.

## 10. Chống rò rỉ credential trong Ansible và runner

### Những kênh dễ lộ bí mật

| Kênh | Ví dụ sai | Cách giảm rủi ro |
| --- | --- | --- |
| Log task | `debug: var=ansible_password`, in kết quả module có token | Dùng `no_log: true` cho task nhạy cảm; chỉ in thông tin đã loại bí mật |
| Command-line arguments | Truyền `-e "api_token=..."` trong shell | Không đặt token trực tiếp trên command line; dùng integration/lookup/secret file an toàn |
| Environment variables | Dùng `env` hoặc `printenv` trong workflow | Chỉ cấp env cho bước cần dùng, tránh log và cô lập job |
| Artifact và cache | Lưu kubeconfig, SSH key, dynamic secret vào build cache | Không cache credentials; kiểm tra upload artifact và quyền truy cập |
| Verbose network logs | Bật `-vvvv` hoặc persistent connection logging | Giới hạn mức log, tắt ghi credential, bảo vệ log khi cần debug |
| Runner không cô lập | Dùng chung workspace chứa private key từ job trước | Runner ephemeral/isolated, dọn workspace và secret file đúng cách |
| Supply chain | Chạy action hoặc script từ nguồn không được kiểm duyệt | Pin dependencies/actions theo version/SHA phê duyệt, review scripts |

Đừng dựa hoàn toàn vào cơ chế masking của CI: nếu secret được biến đổi (Base64, chia chuỗi, encode, substring), hệ thống log có thể không nhận ra để che. Việc một giá trị bị mask **không chứng minh** secret chưa từng đi ra khỏi runner.

### Ví dụ xử lý tham số có secret trong Ansible

```yaml
- name: Yêu cầu một API dùng token riêng của job
  ansible.builtin.uri:
    url: "{{ api_base_url }}/status"
    method: GET
    headers:
      Authorization: "Bearer {{ job_api_token }}"
    validate_certs: true
  register: private_api_response
  no_log: true

- name: Chỉ công khai kết quả đã kiểm tra
  ansible.builtin.assert:
    that:
      - private_api_response.status == 200
    fail_msg: "API không sẵn sàng"
```

Nếu response có dữ liệu nhạy cảm, đừng đưa `private_api_response` vào `debug` hoặc lưu file artifact. Dù `no_log` hạn chế output của task, nếu workflow cho phép script không đáng tin chạy cùng runner thì script đó có thể đọc token đang nằm trong môi trường. Vì vậy, **bảo vệ thời điểm cấp credential và cô lập job** quan trọng tương đương cách xử lý biến trong Ansible.

### Những quyền cần giới hạn thêm

- **SSH host:** tài khoản triển khai riêng, principals theo môi trường, quyền đăng nhập nhóm host cần thiết. Chỉ cấp `become` cho tác vụ thật sự đòi hỏi nâng quyền.
- **Cloud IAM:** một role cho từng giai đoạn và mục đích, actions tối thiểu, ràng buộc account/region/resource nơi API hỗ trợ.
- **Kubernetes:** ServiceAccount riêng với `Role/RoleBinding` namespace-scoped, giới hạn resources/verbs; tránh `cluster-admin`.
- **Secret manager:** policy theo path và TTL, không cho job staging đọc secret production.
- **CI platform:** quyền repository read-only mặc định; OIDC token chỉ ở job cần; protected refs, approvals và audit logs.

## 11. Xử lý lỗi, credential hết hạn và sự cố an ninh

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| AWS STS `AccessDenied` khi assume role | Trust policy không khớp `aud`/`sub`/issuer, role ARN sai | Đối chiếu repo, ref, environment, audience và provider cấu hình trên AWS |
| OIDC hoạt động trên main nhưng fail ở environment job | Subject claim thay đổi khi job có `environment` | Điều chỉnh trust policy theo claim thực và thiết lập protection rules cho environment |
| AWS API trả `AccessDenied` sau khi assume thành công | Role được nhận nhưng thiếu action hoặc permission boundary/SCP chặn | Phân biệt lỗi trust với lỗi quyền; cấp đúng action tối thiểu |
| Credential `ExpiredToken` giữa job | Session TTL ngắn so với job hoặc token được tạo quá sớm | Tách bước, cấp lại phiên hợp lệ tại điểm cần, cân nhắc chia batch; tránh vô hạn gia hạn |
| SSH báo `Permission denied (publickey)` | Certificate hết hạn, CA không được tin, principal sai hoặc username sai | Kiểm tra `ssh-keygen -L`, trusted CA, principals và sshd logs |
| SSH đăng nhập được nhưng Ansible `become` lỗi | SSH authentication và sudo policy là hai lớp khác nhau | Cấp quyền sudo thật sự cần hoặc điều chỉnh task, không mở toàn quyền mặc định |
| Secret broker trả 403 | JWT role, path policy hoặc audience không hợp lệ | Kiểm tra token trust, claim bindings, policy path, không đưa token vào log |
| Job kiểm tra syntax pass nhưng không truy cập host | `--syntax-check` không chứng minh quyền SSH/cloud | Chạy playbook chỉ đọc và giới hạn trên lab/staging |
| Token xuất hiện trong CI log | Task/debug/verbose/shell in secret; masking không bảo vệ được | Ngừng job, thu hồi credential hoặc chặn quyền, xóa log theo policy và điều tra phạm vi ảnh hưởng |
| Pipeline dùng nhầm production role | ARN/namespace sai, workflow cấp quyền rộng | Tách role, account, protected environment và kiểm tra trước khi phát quyền |

### Khi nghi ngờ credential bị lộ

1. **Dừng job** và cô lập runner/workflow liên quan, bảo toàn bằng chứng theo quy trình ứng phó.
2. **Vô hiệu hóa khả năng phát hành mới** bằng cách chặn trust policy, secret broker role hoặc quyền CI nếu cần.
3. **Thu hồi hoặc hạn chế session đã cấp** bằng cơ chế của nhà cung cấp. Không coi thay đổi trust policy luôn thu hồi tức thời mọi session đã phát hành trước đó.
4. Kiểm tra audit logs của cloud, SSH CA, API gateway, Kubernetes hoặc secret manager: danh tính, thời điểm, hành động, tài nguyên bị tác động.
5. **Xoay vòng các secret lâu dài** có thể đã lộ, thu hồi SSH certificates/keys hoặc kết thúc sessions nếu hệ thống hỗ trợ, sửa quyền và điều kiện phát hành.
6. Khôi phục cấu hình/tài nguyên nếu phát hiện thay đổi trái phép; sau đó sửa pipeline trước khi bật lại.

Nếu job đã triển khai một thay đổi có tác động ngoài mong muốn, việc credential hết hạn **không tự rollback** hệ thống. Phải có kế hoạch khôi phục và kiểm tra trạng thái thực tế.

## 12. Kiểm tra một thiết kế cấp quyền CI trước khi phê duyệt

Một checklist ngắn giúp reviewer nhận ra phạm vi rộng hoặc thời hạn quá dài:

| Câu hỏi kiểm tra | Bằng chứng mong muốn |
| --- | --- |
| Credential được cấp cho **job nào**? | Repo/workflow/ref/environment và claims ràng buộc rõ trong trust policy |
| Ai xác minh token? | OIDC provider có chữ ký, issuer, audience và subject xác định |
| Credential sống bao lâu? | TTL/session duration phù hợp thời lượng việc cần làm và chính sách |
| Credential được phép làm gì? | IAM/RBAC/sudo/SSH principals, đúng host/account/namespace/action |
| Có phân biệt staging và production? | Role, trust, identity, environment và approval riêng |
| Có thể truy vết không? | Logs cấp token, assume role, SSH CA issuance, CI run ID, cloud audit |
| Credential nằm ở đâu và có bị in ra không? | Runner cô lập, secret store, `no_log` và log kiểm duyệt |
| Khi hết hạn giữa triển khai thì sao? | Runbook retry/refresh có kiểm soát, trạng thái partial deploy và rollback |
| Thu hồi bằng cách nào? | Revoke lease/session khi hỗ trợ, chặn issuance mới, cô lập runner |
| Tác vụ có cần credential ngay từ đầu? | Chỉ cấp sau khi lint/build/review, trước bước cần truy cập |

**Ví dụ đối chiếu:** Workflow `verify-staging` chạy `--syntax-check` trên PR và không lấy credentials. Chỉ sau khi commit được đưa lên branch được phê duyệt, job đọc cloud mới xin OIDC token để assume role `ansible-ci-staging-read` trong 15 phút. Đây là một thiết kế giảm cả **thời gian tồn tại quyền** và **bề rộng thao tác**.

## 13. Bài tập thực hành

### Bài tập 1 — Phân loại credential

Một pipeline dùng các giá trị: GitHub OIDC ID token, AWS STS session token, SSH certificate được CA ký, private key SSH của job và mật khẩu được Ansible Vault mã hóa. Hãy phân biệt giá trị nào chứng minh danh tính ban đầu, giá trị nào cho phép truy cập hệ thống đích, giá trị nào có TTL tự nhiên, và giá trị nào vẫn cần chính sách thu hồi riêng.

### Bài tập 2 — Đọc và thu hẹp trust policy

Trong ví dụ AWS, thử thay `sub` thành wildcard cho tất cả repositories rồi phân tích rủi ro. Khôi phục điều kiện theo đúng `repo:example-org/infra-ansible:ref:refs/heads/main`. Giải thích tại sao `aud` và `iss` cũng cần được xác minh và vì sao môi trường GitHub được bảo vệ có thể làm thay đổi định dạng `sub`.

### Bài tập 3 — Chạy CI read-only trên cloud sandbox

Trong AWS sandbox được cấp quyền, tạo role có trust và policy đọc riêng, dùng GitHub workflow minh họa sau khi thay các giá trị giả định và pin dependency. Chạy playbook chỉ đọc `verify-staging-ec2.yml`, ghi nhận session TTL và xem audit log tương ứng. Đảm bảo việc cố tình gọi một hành động `TerminateInstances` được **từ chối**, không thử trên tài nguyên có giá trị.

### Bài tập 4 — Thiết kế SSH certificate cho Ansible

Vẽ chuỗi `CI job → OIDC → SSH signing broker → SSH certificate → Linux host`. Xác định principal dùng cho staging, thời hạn cert, cách phát hành public CA cho máy đích và cách giới hạn sudo. Giải thích vì sao không đặt private key CA vào GitHub secrets hoặc runner.

### Bài tập 5 — TTL và job dài

Một deployment có 8 batches, mỗi batch cần tối đa 6 phút; STS session chỉ 15 phút. Hãy đề xuất cách tách giai đoạn hoặc cấp lại session có kiểm soát giữa các batches. Nêu điều phải làm nếu credential hết hạn sau khi batch 3 đã cập nhật một phần host.

### Bài tập 6 — Kiểm tra lộ secret

Một workflow chạy `set -x`, đưa token vào `--extra-vars` trên dòng lệnh và upload toàn bộ workspace làm artifact. Hãy chỉ ra những vị trí có khả năng lộ secret, đề xuất cách truyền credential qua integration/secret manager và điều chỉnh quyền của job.

### Câu hỏi tự đánh giá

1. OIDC ID token và AWS STS credential khác nhau về mục đích gì?
2. Vì sao một IAM role có trust policy đúng vẫn có thể nguy hiểm?
3. Khi dùng `--limit` trong Ansible, liệu điều đó có làm credential chỉ còn truy cập được host trong `--limit`?
4. Vì sao `no_log: true` không bảo vệ được token khỏi một script độc hại chạy cùng job?
5. Ansible Vault có tự làm mật khẩu SSH hết hạn không?
6. Vì sao một SSH certificate hết hạn không bảo đảm mọi kết nối đã thiết lập bị ngắt tức thời?
7. Tại sao phải tách credential staging và production ngay cả khi cả hai môi trường dùng cùng playbook?
8. Nếu AWS session hết hạn giữa rolling deployment, thay đổi đã áp dụng trước đó có tự rollback không?

## 14. Ghi nhớ khi vận hành

Cấp credential cho Ansible CI/CD là bài toán kết hợp **danh tính job, thời hạn sống và giới hạn quyền**. Ưu tiên OIDC federation để trao đổi lấy cloud STS session, secret manager lease hoặc SSH certificate ngắn hạn. Tách quyền theo môi trường và mục đích; kiểm soát issuer/audience/subject cùng IAM/RBAC/sudo/SSH principals. Chỉ phát hành quyền khi bước CI thực sự cần, bảo vệ runner và logs, xác minh phạm vi inventory trước khi chạy, đồng thời chuẩn bị cách xử lý expiration, revoke và rollback. Ansible Vault tiếp tục hữu ích cho dữ liệu bí mật lưu trữ, nhưng **không thay thế** các cơ chế phát hành và thu hồi credential ngắn hạn.

### Tài liệu tham khảo

- [Ansible: Protecting sensitive data with Ansible Vault](https://docs.ansible.com/projects/ansible/latest/vault_guide/index.html)
- [Ansible: Logging Ansible output và `no_log`](https://docs.ansible.com/projects/ansible/latest/reference_appendices/logging.html)
- [Ansible: Variables and precedence](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_variables.html)
- [Ansible: `amazon.aws.ec2_instance_info` module](https://docs.ansible.com/projects/ansible/latest/collections/amazon/aws/ec2_instance_info_module.html)
- [GitHub Docs: Configuring OpenID Connect in Amazon Web Services](https://docs.github.com/en/actions/how-tos/secure-your-work/security-harden-deployments/oidc-in-aws)
- [GitHub Docs: OpenID Connect reference và subject claims](https://docs.github.com/en/actions/reference/security/oidc)
- [GitHub Docs: Automatic token authentication và quyền `GITHUB_TOKEN`](https://docs.github.com/en/actions/security-for-github-actions/security-guides/automatic-token-authentication)
- [AWS IAM: Creating a role for OpenID Connect federation](https://docs.aws.amazon.com/IAM/latest/UserGuide/id_roles_create_for-idp_oidc.html)
- [AWS STS: AssumeRoleWithWebIdentity](https://docs.aws.amazon.com/STS/latest/APIReference/API_AssumeRoleWithWebIdentity.html)
- [AWS IAM: Session duration and temporary credentials](https://docs.aws.amazon.com/IAM/latest/UserGuide/id_credentials_temp.html)
- [OpenSSH: ssh-keygen certificate options](https://man.openbsd.org/ssh-keygen)
- [OpenSSH: sshd_config trusted user certificate authorities](https://man.openbsd.org/sshd_config)
- [HashiCorp Vault: JWT/OIDC authentication](https://developer.hashicorp.com/vault/docs/auth/jwt)
- [HashiCorp Vault: Dynamic secrets và leases](https://developer.hashicorp.com/vault/docs/concepts/lease)
