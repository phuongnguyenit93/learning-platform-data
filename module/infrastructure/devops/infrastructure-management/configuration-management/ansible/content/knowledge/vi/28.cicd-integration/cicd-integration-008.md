# Kiểm soát chạy đồng thời, cổng phê duyệt và thực thi lại trong CI/CD với Ansible

Ansible giúp các nhóm vận hành triển khai ứng dụng và đồng bộ cấu hình trên nhiều máy bằng một playbook. Khi tích hợp playbook vào CI/CD, vấn đề không còn là “lệnh có chạy thành công không?” mà còn là **đợt triển khai nào được phép chạy, ai phê duyệt, có quy trình khác đang sửa cùng máy hay không và sau một lần lỗi có thể chạy lại đến đâu**.

Hãy tưởng tượng hai pipeline production khởi động gần như đồng thời: pipeline A triển khai phiên bản `A`, pipeline B triển khai phiên bản `B`. Mỗi pipeline đều dùng `serial: 1` và mỗi task đều idempotent, nhưng hai lần chạy vẫn có thể xen kẽ trên cùng backend. Kết quả có thể là một số máy chạy A, một số máy chạy B, hoặc pipeline A ghi đè cấu hình mới từ B. Nếu pipeline thất bại sau khi đổi một nửa số máy, thao tác **rerun** cũng cần xác định trạng thái thực tế trước khi tiếp tục.

Bài học thuộc chương **Tích hợp CI/CD** của mô-đun `DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE`. Nó kết hợp inventory, kết nối, playbook, module, biến Jinja2, roles/collections, Ansible Vault và quy trình kiểm tra thay đổi để triển khai nhiều máy nhất quán, có kiểm soát. Trọng tâm là ba năng lực: **kiểm soát chạy đồng thời**, **cổng phê duyệt** và **thực thi lại an toàn**.

Sau bài này, bạn có thể:

- Xác định phạm vi xung đột giữa các deployment và thiết kế khóa triển khai (*deployment lock/mutex*) phù hợp.
- Phân biệt `serial`, `throttle`, `forks` của Ansible với khóa giữa **nhiều pipeline**.
- Thiết kế cổng phê duyệt production, bảo vệ workflow, runner, secrets và quyền kết nối.
- Áp dụng quy trình `preflight → approve → acquire lock → canary → verify → rollout → audit`.
- Đánh giá khả năng chạy lại khi playbook dừng giữa chừng, tránh ghi đè bản phát hành mới và kiểm chứng idempotency.
- Đọc một ví dụ GitHub Actions và đối chiếu với cơ chế tương ứng trong GitLab CI/CD.

## 1. Ba vấn đề khác nhau trong một hệ thống triển khai

| Vấn đề | Câu hỏi cần trả lời | Cơ chế chủ đạo |
| --- | --- | --- |
| **Chạy đồng thời** | Có tiến trình khác đang chỉnh cùng môi trường, host hoặc resource không? | Khóa theo phạm vi, hàng đợi, điều phối rollout |
| **Phê duyệt** | Ai được cho phép áp dụng thay đổi production ở phiên bản nào? | Protected environment, reviewer, branch protection, quyền CI |
| **Thực thi lại** | Lần chạy trước đã thực hiện đến đâu và thao tác nào còn an toàn để lặp lại? | Idempotency, trạng thái thực tế, artifact bất biến, health gate, audit |

Ba cơ chế hỗ trợ nhau nhưng không thay thế nhau. Có phê duyệt không ngăn được hai job đã duyệt chạy đồng thời. Có khóa không khẳng định bản phát hành đã qua kiểm thử. Task idempotent cũng không tự bảo đảm hai pipeline dùng **hai phiên bản mong muốn khác nhau** sẽ phối hợp chính xác.

```mermaid
flowchart TD
    A["Yêu cầu triển khai + định danh release"] --> B["Preflight: mã, inventory, phạm vi, policy"]
    B --> C{"Được phê duyệt?"}
    C -->|Không| X["Dừng hoặc chờ quyết định"]
    C -->|Có| D["Chiếm quyền triển khai độc quyền"]
    D --> E["Đối chiếu release + health hiện tại"]
    E --> F{"An toàn để bắt đầu?"}
    F -->|Không| R["Dừng, điều tra/khôi phục"]
    F -->|Có| G["Canary bằng Ansible"]
    G --> H{"Canary đạt?"}
    H -->|Không| R
    H -->|Có| I["Triển khai theo batch"]
    I --> J{"Kiểm tra sau triển khai đạt?"}
    J -->|Không| R
    J -->|Có| K["Ghi nhận kết quả và giải phóng khóa"]
```

Thứ tự kỹ thuật cụ thể giữa “đợi phê duyệt” và “chờ khóa” có thể khác giữa các nền tảng CI; sơ đồ thể hiện **các điều kiện phải được thỏa trước khi ghi lên production**, không khẳng định mọi engine luôn thực thi các bước quản trị theo cùng một thứ tự.

## 2. Vì sao `serial: 1` không ngăn hai pipeline xung đột?

Trong một playbook:

```yaml
---
- name: Cập nhật ứng dụng từng máy
  hosts: app
  serial: 1
  strategy: linear
  become: true
  roles:
    - example_app
```

`serial: 1` giới hạn mỗi **đợt host trong một lần chạy playbook** còn một máy. Nó hữu ích để duy trì công suất phục vụ hoặc quan sát tác động trước khi chuyển máy tiếp theo. Nhưng hai process `ansible-playbook` độc lập không biết có process kia đang chạy. Mỗi process có thể bắt đầu một host, hoặc cùng kết nối tới một host.

Ví dụ:

| Thời điểm | Pipeline A triển khai release A | Pipeline B triển khai release B |
| --- | --- | --- |
| 10:00 | Cập nhật `app01` lên A | Chưa chạy |
| 10:01 | Kiểm tra A trên `app01` | Cập nhật `app01` lên B |
| 10:02 | Tiếp tục `app02` lên A | Kiểm tra B trên `app01` |
| 10:03 | Tiếp tục `app03` lên A | Cập nhật `app02` lên B |

Trạng thái cuối cùng phụ thuộc thời gian và cách thiết kế task. Nếu pipeline A chạy một bước kiểm chứng sau khi B đã sửa `app01`, việc xác minh có thể sai hoặc gắn thành công cho nhầm phiên bản.

### Các mức điều khiển phạm vi chạy

| Cơ chế | Phạm vi | Điều **không** được bảo đảm |
| --- | --- | --- |
| `serial` | Số host trong mỗi batch của một play | Không ngăn process khác sửa cùng host |
| `throttle` | Số worker đồng thời cho một task/block cụ thể | Không là khóa chia sẻ giữa pipeline |
| `forks` | Số worker tối đa của một lần chạy Ansible | Không giới hạn các pipeline bên ngoài |
| `--limit` | Tập host đích của một lần chạy | Không phải phân quyền hoặc mutex |
| Job concurrency / resource group của CI | Những job được engine cùng quản lý theo một khóa | Không bảo vệ process chạy ngoài engine hoặc khóa ở hệ khác |
| Distributed/external deployment lock | Các tác nhân cùng tôn trọng một tài nguyên khóa chung | Không có tác dụng nếu một tác nhân bỏ qua quy ước khóa |

**Kết luận thiết kế:** cần xác định một **chủ thể sở hữu quyền triển khai** đối với tập máy hoặc tài nguyên có thể bị chỉnh chồng. Trong môi trường đơn giản, nhóm `production-app` là một khóa. Với hạ tầng phức tạp, scope có thể là cụm Kubernetes, backend load balancer hoặc nhóm host chia sẻ trạng thái. Khóa quá rộng gây chờ không cần thiết; khóa quá hẹp để lọt xung đột.

## 3. Chọn khóa triển khai theo phạm vi xung đột

### 3.1. Phạm vi khóa không chỉ là tên job

Ví dụ hai workflow tên `deploy-web` và `deploy-config` cùng sửa nhóm host `app`. Nếu chúng khai báo hai nhóm concurrency khác nhau, mỗi workflow có thể chạy riêng nhưng **vẫn xung đột trên cùng host**.

Cần liệt kê những thứ có thể bị thay đổi:

- Host được chọn bởi inventory và `--limit`.
- File, service, symlink release hoặc database migration chia sẻ.
- Backend load balancer, service mesh hoặc deployment slot.
- Khả năng xảy ra hai workflow khác repository hoặc một tác nhân vận hành thủ công sửa cùng đích.

Nếu `web-deploy` và `web-config` cùng sửa các file/service thuộc một cụm, chúng cần dùng **cùng phạm vi khóa**, hoặc cơ chế phân chia owner chính xác hơn. Đặt khóa theo chuỗi cố định `ansible-prod-web` trong mọi workflow liên quan là một cách khi tất cả nằm trong cùng repository.

### 3.2. GitHub Actions: `concurrency`

Với GitHub Actions, có thể đặt `concurrency` ở cấp workflow hoặc job:

```yaml
concurrency:
  group: ansible-prod-web
  cancel-in-progress: false
```

`group` là khóa, còn `cancel-in-progress: false` yêu cầu **không tự hủy job đang chạy** chỉ vì có job mới cùng khóa. Đối với triển khai, không nên tự ý hủy giữa task cấu hình, bởi có thể để lại release dở dang hoặc trạng thái LB chưa được hoàn nguyên.

Tuy nhiên, GitHub Actions concurrency **không phải hàng đợi FIFO bảo đảm giữ mọi yêu cầu**. Trong mô hình mặc định, với cùng group có thể có tối đa một run/job đang chạy và một run/job đang chờ; yêu cầu chờ mới có thể **thay thế yêu cầu đang chờ cũ**. Thứ tự bắt đầu cũng không được cam kết theo thời điểm tạo. Nếu mọi bản phát hành đều phải được xử lý theo đúng thứ tự, cần bộ điều phối/hàng đợi bên ngoài hoặc workflow được thiết kế phù hợp.

Concurrency group chỉ áp dụng trong phạm vi GitHub repository tương ứng. Một repository khác hoặc một lần chạy `ansible-playbook` từ laptop không tự tham gia khóa đó. Nếu production có nhiều lối thay đổi, phải bảo đảm tất cả đi qua cùng nền tảng điều phối hoặc dùng một dịch vụ khóa được các tác nhân tôn trọng.

### 3.3. Khóa theo môi trường, không theo số run

Tránh:

```yaml
# Không đạt mục tiêu mutex: mỗi lần chạy tạo một group riêng
concurrency:
  group: deploy-prod-${{ github.run_id }}
  cancel-in-progress: false
```

`github.run_id` khác nhau giữa các lần chạy, nên không có tác dụng chặn hai deployment tới cùng production. Nếu có nhiều môi trường thực sự độc lập, có thể dùng group dựa trên tên môi trường **đã được giới hạn lựa chọn**, ví dụ `deploy-${{ inputs.target_environment }}`. Với workflow production cố định, tên cố định `ansible-prod-web` dễ kiểm chứng hơn.

### 3.4. GitLab: `resource_group`

Trong GitLab CI/CD, hai job cùng có `resource_group` phù hợp có thể được tuần tự hóa khi cùng tranh chấp tài nguyên:

```yaml
deploy_production:
  stage: deploy
  resource_group: production-web
  environment:
    name: production
  script:
    - ansible-playbook -i inventories/prod/hosts.yml site.yml
```

Đây là ví dụ về **khóa**, chưa phải workflow production đầy đủ: job cần phê duyệt, secrets, điều kiện branch, runner và bộ kiểm tra tương ứng. GitLab có các lựa chọn thứ tự xử lý resource group tùy cấu hình; không mặc định coi mọi thiết lập là FIFO hoặc bảo vệ được pipeline bên ngoài GitLab.

## 4. Cổng phê duyệt production: phê duyệt điều gì?

Một cổng phê duyệt hữu ích cần gắn quyết định với **nội dung thay đổi cụ thể và phạm vi triển khai**. Tối thiểu người phê duyệt nên nhìn thấy:

| Thông tin | Câu hỏi kiểm tra |
| --- | --- |
| Release/artifact | Phiên bản nào, có digest hoặc commit bất biến không? |
| Code playbook và role | Revision đã qua kiểm thử, review là revision nào? |
| Inventory/host scope | Nhóm host, số lượng máy, canary, môi trường nào? |
| Kết quả thử nghiệm | Lint, syntax, Molecule, kiểm thử staging, readiness có đạt? |
| Thay đổi dự kiến | Gói/file/service/schema và rủi ro gián đoạn? |
| Phương án lỗi | Khi readiness fail hoặc mất kết nối thì dừng và rollback như thế nào? |
| Người yêu cầu | Ai đề xuất, vì sao cần triển khai, thuộc change nào? |

Cổng phê duyệt cần ở **trước khi job có thể sử dụng quyền production và bắt đầu thay đổi**, với chính sách phù hợp cho sự kiện tự động hoặc thao tác thủ công.

### 4.1. GitHub Actions: `environment: production`

Ví dụ:

```yaml
jobs:
  deploy:
    runs-on: [self-hosted, linux, ansible-prod]
    environment:
      name: production
    steps:
      - name: Triển khai
        run: ansible-playbook -i inventories/prod/hosts.yml site.yml
```

Khai báo `environment: production` liên kết job với environment có tên đó. **Chỉ riêng dòng này không tự bảo đảm có người phê duyệt**. Repository/organization cần thiết lập các quy tắc bảo vệ environment phù hợp như *required reviewers*, giới hạn branch/tag được phép deploy và chính sách cấp secrets. Khả năng cấu hình các quy tắc phụ thuộc gói dịch vụ, loại repository và chính sách tổ chức.

Nếu environment có required reviewers, job phải vượt cổng bảo vệ trước khi tiếp cận environment secrets và thực thi các bước triển khai tương ứng. Nhưng quyền sửa workflow, khả năng bypass phê duyệt, quyền chỉnh environment và quyền quản trị runner cũng cần được giới hạn; nếu không, một người có quyền quá rộng có thể vô hiệu hóa cổng mà không cần sửa chính playbook.

### 4.2. Phân quyền thực thi khác với quyền đọc mã

| Quyền | Ví dụ | Không tương đương |
| --- | --- | --- |
| Đọc repository | Xem playbook và inventory | Không mặc nhiên có Vault password prod |
| Sửa mã và mở pull request | Đề xuất thay đổi | Không mặc nhiên được merge hoặc deploy |
| Phê duyệt production | Cho phép job cụ thể qua gate | Không mặc nhiên được truy cập trực tiếp SSH |
| Đọc environment secret | Runner/job được cấp token | Không mặc nhiên nên được đọc artifact/log của mọi job |
| Kết nối host prod | SSH key, certificate hoặc tài khoản kết nối | Không tự xác định code nào được phép triển khai |

Một pipeline bảo vệ tốt cần cùng lúc kiểm soát **workflow source**, environment, vault/secret manager, runner, SSH/WinRM và quyền `become`. Ansible Vault bảo vệ dữ liệu đã mã hóa khi lưu trữ; nó không tự quyết định ai được phép dùng mật khẩu giải mã hoặc tránh rò rỉ secret ở runtime.

### 4.3. Cổng phê duyệt không phải thao tác “xem cho có”

Nếu sau khi phê duyệt, job mới tải artifact theo tag mutable như `latest`, nội dung thực chạy có thể **khác với thứ reviewer đã duyệt**. Hãy dùng định danh release bất biến, ví dụ commit SHA đầy đủ, artifact digest, và xác minh rằng artifact được triển khai thực sự khớp định danh đó.

Tương tự, nếu job có thể thay inventory hoặc danh sách host sau phê duyệt mà không cần review lại, phạm vi thay đổi được chấp thuận sẽ không còn chính xác. Các bước validate phải xác nhận target thực tế trước khi thao tác; mọi thay đổi phạm vi quan trọng nên yêu cầu phê duyệt lại.

## 5. Kịch bản mẫu: GitHub Actions chạy Ansible lên production

Ví dụ dưới đây tập trung vào **điều phối**, không tự tạo hạ tầng hay cấp danh tính production. Giả sử:

- Repository có workflow và playbook nằm trên nhánh `main` được bảo vệ.
- Đã cấu hình GitHub environment `production` với required reviewers và giới hạn branch phù hợp.
- Một runner Linux có nhãn `ansible-prod` đã được phê duyệt, có `ansible-core`, collections/roles cần thiết và quyền SSH tới đúng host production. Runner phải được cô lập, quản lý secrets và bảo vệ khỏi code không đáng tin.
- Secret `PROD_VAULT_PASSWORD` chỉ được cấp qua environment `production`.
- Inventory `inventories/prod/hosts.yml` có nhóm `app`, host canary tên `app-canary`; các host còn lại trong `app` là cùng một đợt rollout.
- Role `example_app` biết lấy một artifact bất biến theo biến `app_release_sha`, có health endpoint `GET /ready`, và có thể xác nhận release đang chạy.
- Artifact có full SHA-1 Git commit 40 ký tự làm **định danh trong bài**; trong hệ thống thực tế nên xác minh checksum/digest artifact, chữ ký và nguồn phát hành, thay vì mặc định một chuỗi SHA đầu vào tự chứng minh nội dung hợp lệ.

### 5.1. Ansible playbook bảo vệ điều kiện và kiểm tra phiên bản

**`site.yml`**

```yaml
---
- name: Deploy example-app theo từng máy
  hosts: app
  gather_facts: true
  become: true
  serial: 1
  strategy: linear
  any_errors_fatal: true

  vars:
    app_release_sha: "{{ lookup('ansible.builtin.env', 'DEPLOY_RELEASE_SHA') }}"

  pre_tasks:
    - name: Xác thực định danh release
      ansible.builtin.assert:
        that:
          - app_release_sha is match('^[0-9a-f]{40}$')
        fail_msg: "DEPLOY_RELEASE_SHA phải là commit SHA 40 ký tự hợp lệ."

  roles:
    - example_app

  post_tasks:
    - name: Đợi ứng dụng sẵn sàng trên host vừa cập nhật
      ansible.builtin.uri:
        url: http://127.0.0.1:8080/ready
        status_code: 200
        timeout: 5
      register: app_ready
      retries: 15
      delay: 4
      until: app_ready.status | default(0) == 200

    - name: Đọc release thực sự đang phục vụ
      ansible.builtin.uri:
        url: http://127.0.0.1:8080/version
        status_code: 200
        return_content: true
      register: app_version

    - name: Chỉ cho phép tiếp tục khi release khớp
      ansible.builtin.assert:
        that:
          - app_version.json.release == app_release_sha
        fail_msg: "Host chưa chạy release được yêu cầu."
```

Trong ví dụ này, ứng dụng phải có `/version` trả JSON dạng:

```json
{"release": "0123456789abcdef0123456789abcdef01234567"}
```

Role `example_app` và endpoint là **điều kiện giả định**, không phải tệp được bài học tạo thêm. Bạn cần triển khai role thực tế sao cho việc lấy artifact, kiểm tra digest, tạo symlink, restart dịch vụ và rollback đáp ứng hợp đồng của ứng dụng. Nếu ứng dụng không có `/version`, thay bằng cơ chế xác minh release đáng tin cậy khác.

`serial: 1` và `post_tasks` giúp mỗi host trong batch được xác minh trước khi chuyển batch tiếp theo; nhưng **nếu đã có pipeline khác chạy đồng thời, playbook này vẫn có thể bị xung đột**. Đó là nhiệm vụ của khóa tại CI.

### 5.2. Workflow có approval và concurrency lock

**`.github/workflows/deploy-production.yml`**

```yaml
name: Deploy Ansible production

on:
  workflow_dispatch:
    inputs:
      release_sha:
        description: "Commit SHA 40 ký tự của release đã được duyệt"
        required: true
        type: string

permissions:
  contents: read

jobs:
  deploy_production:
    if: github.ref == 'refs/heads/main'
    runs-on: [self-hosted, linux, ansible-prod]
    environment:
      name: production

    concurrency:
      group: ansible-prod-web
      cancel-in-progress: false

    timeout-minutes: 90

    steps:
      - name: Checkout workflow revision
        uses: actions/checkout@v4

      - name: Validate and deploy canary then remaining app hosts
        shell: bash
        env:
          DEPLOY_RELEASE_SHA: ${{ inputs.release_sha }}
          VAULT_PASSWORD: ${{ secrets.PROD_VAULT_PASSWORD }}
        run: |
          set -euo pipefail
          umask 077
          vault_file="$(mktemp)"
          trap 'rm -f "$vault_file"' EXIT
          printf '%s' "$VAULT_PASSWORD" > "$vault_file"

          ansible-playbook \
            -i inventories/prod/hosts.yml \
            site.yml \
            --vault-id "prod@$vault_file" \
            --syntax-check

          ansible-playbook \
            -i inventories/prod/hosts.yml \
            site.yml \
            --vault-id "prod@$vault_file" \
            --list-hosts

          ansible-playbook \
            -i inventories/prod/hosts.yml \
            site.yml \
            --vault-id "prod@$vault_file" \
            --limit app-canary

          ansible-playbook \
            -i inventories/prod/hosts.yml \
            site.yml \
            --vault-id "prod@$vault_file" \
            --limit 'app:!app-canary'
```

**Giải thích các chốt kiểm soát:**

1. `workflow_dispatch` yêu cầu người có quyền kích hoạt workflow cung cấp một `release_sha`. Nhánh `main` được kiểm tra ở job và phải được bảo vệ bằng quy tắc repository.
2. `environment: production` buộc job tuân theo quy tắc bảo vệ environment **được cấu hình bên ngoài YAML**; `PROD_VAULT_PASSWORD` là environment secret, không xuất hiện trong Git.
3. `concurrency.group: ansible-prod-web` dùng một khóa ổn định. Mọi workflow trong **cùng repository** có khả năng thay đổi backend web production cần dùng đúng khóa này.
4. `cancel-in-progress: false` tránh tự hủy một đợt đang chạy vì có yêu cầu mới.
5. `--list-hosts` hiển thị phạm vi inventory dự kiến trước khi triển khai, giúp phát hiện việc nhắm sai group.
6. Bước đầu chạy `--limit app-canary`. Nếu playbook canary thất bại, `set -e` ngừng script, không chạy lệnh rollout còn lại.
7. Bước sau dùng `'app:!app-canary'` để chọn các host trong nhóm `app` **ngoại trừ** canary. Cú pháp host pattern được đặt trong dấu nháy đơn để tránh shell xử lý ký tự `!` ngoài ý muốn.

`VAULT_PASSWORD` được chuyển thành file tạm có quyền hạn chế (`umask 077`), sau đó xóa bằng `trap` khi shell kết thúc bình thường. Đây chỉ là một ví dụ cấp mật khẩu trên runner: secret vẫn có thể tồn tại trong môi trường process, bộ nhớ và có thể còn file tạm nếu runner bị ngắt đột ngột. Production nên ưu tiên runner ngắn hạn/cô lập, secret manager hoặc cơ chế cấp credentials phù hợp; không coi file tạm và `trap` là bảo đảm xóa bí mật tuyệt đối.

Workflow trên giả định runner **đã có quyền kết nối SSH và quyền Ansible phù hợp**, nên không triển khai một khóa SSH bất kỳ trong ví dụ. Không nên cho một self-hosted runner đang giữ quyền production chạy mã từ pull request không đáng tin hoặc từ những workflow khác không được bảo vệ.

`actions/checkout@v4` được sử dụng để minh họa ngắn gọn; môi trường production nên cân nhắc pin action theo commit SHA đã được đánh giá, cố định phiên bản Ansible/collections và kiểm soát chuỗi cung ứng. Tương tự, việc nhập một `release_sha` hợp lệ về hình thức không có nghĩa nó đã được phát hành và phê duyệt; role hoặc pipeline phải xác thực nó thuộc danh sách artifact cho phép.

### 5.3. Điều workflow chưa tự động giải quyết

Mẫu trên **chưa có** kiểm tra công suất load balancer trước drain, canary smoke test qua đường người dùng, distributed lock giữa nhiều repository hoặc cơ chế xác nhận một đợt deploy trước đã thất bại giữa chừng. Trước production, phải bổ sung những điều kiện đó theo hạ tầng thực tế.

Đặc biệt, bước kiểm tra `--syntax-check` và `--list-hosts` có thể cần mật khẩu Vault nếu inventory hoặc `vars_files` chứa dữ liệu mã hóa. Vì vậy ví dụ thực hiện hai lệnh này **bên trong job đã qua cổng environment và sau khi có nguồn mật khẩu**. Có thể bổ sung preflight trước phê duyệt cho các kiểm tra không cần secrets như lint, test trên inventory giả và kiểm tra định dạng artifact. Không gỡ mã hóa chỉ để cho bước syntax chạy được.

`--check` cũng không bảo đảm mô phỏng đầy đủ deployment: những task tạo file, cài gói, thay service hoặc gọi API có thể có điều kiện riêng trong check mode. Sử dụng dry run nơi module hỗ trợ, nhưng quyết định release phải dựa thêm vào thử nghiệm staging/canary thật.

## 6. Quy trình thực thi lại: khác giữa retry, rerun và rollback

Khi một pipeline dừng, có ba hành động dễ bị nhầm:

| Hành động | Mục đích | Khi nào phù hợp |
| --- | --- | --- |
| **Retry/rerun** | Thử lại cùng release và cùng logic dự kiến | Lỗi tạm thời đã được khắc phục; trạng thái thực được kiểm chứng |
| **Resume có chọn host** | Tiếp tục trên những host chưa đạt | Có bằng chứng host nào đã đạt, phiên bản đã cố định, kiểm tra tiền điều kiện |
| **Rollback** | Đưa hệ thống về một phiên bản hoặc cấu hình trước đó | Release mới không đạt, cần kế hoạch phục hồi rõ ràng |

Rerun không tự động đồng nghĩa rollback. Chạy lại release A **sau khi một pipeline khác đã triển khai B** có thể thực chất là **hạ phiên bản**. Vì vậy phải kiểm tra “release hiện tại là gì, release nào mới nhất được chấp thuận và có một đợt deploy nào đang chờ/đang chạy không?” trước khi cho phép rerun.

### 6.1. Kịch bản lỗi giữa chừng

Giả sử nhóm `app` có bốn host:

| Host | Trước khi deploy | Sau khi pipeline lỗi ở host thứ ba |
| --- | --- | --- |
| `app01` | Release A | Release B, health đạt |
| `app02` | Release A | Release B, health đạt |
| `app03` | Release A | Có thể B một phần, health chưa đạt |
| `app04` | Release A | Chưa xử lý, vẫn A |

Sau lỗi, không thể dựa vào câu “pipeline fail” để kết luận mọi host vẫn là A, cũng không thể giả định rằng restart job sẽ bắt đầu từ vị trí cũ. Một lần chạy mới theo playbook mặc định thường chọn **lại toàn bộ host trong scope**, trừ khi bạn hạn chế `--limit`.

Trước khi rerun, cần:

1. **Giữ hoặc khôi phục quyền triển khai độc quyền** và chặn phiên rollout mới nếu còn sự cố chưa xử lý.
2. **Ghi nhận release đang phục vụ trên từng host**, tình trạng health/LB và tác động lên người dùng.
3. **Xác định cùng một artifact/revision** và bảo đảm nó còn truy xuất được, không dùng tag mutable đã đổi.
4. **Đánh giá tác động không idempotent**, như database migration, gửi notification, thay khóa, restart, schema hoặc task `shell`.
5. **Chọn resume hay rollback** theo tình trạng dịch vụ; không tự gán “rerun thành công” chỉ vì lệnh bắt đầu.

### 6.2. Thực thi lại toàn bộ và thực thi lại theo host

Nếu role idempotent và việc áp lại release B trên `app01`, `app02` là an toàn, chạy lại toàn bộ scope có thể là lựa chọn đơn giản:

```bash
# Ví dụ minh họa; chỉ thực hiện sau khi xác minh đúng release B
DEPLOY_RELEASE_SHA=0123456789abcdef0123456789abcdef01234567 \
ansible-playbook -i inventories/prod/hosts.yml site.yml \
  --limit app
```

Lệnh minh họa theo shell Unix. Trong thực tế, phải cấp mật khẩu Vault, danh tính SSH và quyền deploy đúng cách qua runner đã được phê duyệt; không chạy bên ngoài khóa CI chỉ vì muốn sửa nhanh.

Nếu cần chỉ thử trên `app03` sau khi đã phục hồi điều kiện tiên quyết:

```bash
DEPLOY_RELEASE_SHA=0123456789abcdef0123456789abcdef01234567 \
ansible-playbook -i inventories/prod/hosts.yml site.yml \
  --limit app03
```

`--limit` chỉ đổi **đích trong lần chạy**, không xác nhận rằng những host còn lại khỏe. Sau khi sửa lỗi `app03`, vẫn cần kiểm tra `app04` và trạng thái toàn cụm. Đừng dựa vào file `.retry` luôn có sẵn: tính năng tạo retry file phụ thuộc cấu hình/version và thường không phải nguồn chân lý đáng tin cậy cho tiến độ deploy.

### 6.3. Vì sao idempotency là điều kiện cần nhưng chưa đủ?

Role idempotent với **cùng đầu vào** sẽ tránh ghi đè một cấu hình đã đúng khi chạy lại. Tuy nhiên:

- `ansible.builtin.command` hoặc `shell` gửi một lệnh di chuyển dữ liệu có thể không idempotent nếu thiếu guard.
- `systemd_service: state: restarted` luôn cố restart khi chạy, kể cả không có thay đổi.
- Một database migration đã áp dụng có thể thất bại khi chạy lần hai hoặc không thể rollback.
- Artifact `latest` có thể trỏ sang một bản khác giữa hai lần chạy.
- Kết nối SSH bị cắt đúng lúc task ghi file có thể khiến log không biết chắc task đã hoàn tất hay chưa.

Thiết kế tốt cần kết hợp **module khai báo trạng thái**, `creates`/`removes` hoặc điều kiện phù hợp khi dùng lệnh, kiểm tra version trên host, quản lý handler và cơ chế giao dịch riêng đối với thao tác không thể lặp lại.

## 7. Cổng kiểm tra để quyết định có nên rerun

Trước một lần chạy lại sau lỗi, pipeline có thể thực hiện một giai đoạn **reconcile**:

```mermaid
flowchart TD
    A["Yêu cầu rerun release B"] --> B["Đọc audit/log + trạng thái host thực tế"]
    B --> C{"Có release mới hơn B đã triển khai?"}
    C -->|Có| X["Từ chối rerun như retry;<br/>tạo change/rollback mới nếu cần"]
    C -->|Không| D{"Có thao tác không idempotent<br/>hoặc migration chưa rõ trạng thái?"}
    D -->|Có| Y["Điều tra và chạy runbook riêng"]
    D -->|Không| E{"Host/health/capacity phù hợp?"}
    E -->|Không| Z["Dừng, phục hồi điều kiện"]
    E -->|Có| F["Rerun qua cùng approval + lock"]
    F --> G["Xác minh mọi host và trạng thái dịch vụ"]
```

Các câu hỏi nên được biểu diễn thành những phép kiểm có bằng chứng, không chỉ một checklist do người vận hành tự nhớ:

| Kiểm tra trước rerun | Dữ liệu nên đối chiếu |
| --- | --- |
| Revision workflow và playbook | Commit SHA đã chạy, những thay đổi workflow sau đó |
| Artifact | Digest/ID bản build, nơi lưu, tính bất biến, chữ ký nếu có |
| Inventory | Host hiện tại, host thay thế mới, group/region, canary |
| Trạng thái app | Phiên bản đang phục vụ, readiness, lỗi/latency |
| Trạng thái DB | Migration ID/schema, tính lặp lại và tương thích |
| Trạng thái load balancer | Member còn drain/maintenance, số backend healthy |
| Khóa triển khai | Có job khác, manual change hay incident freeze không |
| Phê duyệt | Còn phù hợp với **phạm vi và phiên bản** đang rerun không |

Trong một số nền tảng CI, nút *re-run job* chạy lại cùng workflow revision/commit của lần đầu; nhưng các hệ thống bên ngoài như artifact registry, secrets, host/IP và trạng thái cloud **có thể đã đổi**. Không thể suy từ việc “rerun cùng job” rằng môi trường được tái tạo y hệt.

### Rerun nên tái phê duyệt khi nào?

Nếu chỉ thử lại một lỗi mạng tạm thời trong cùng phạm vi và change window, tổ chức có thể cho phép theo quy tắc đã duyệt. Nếu thay artifact, thay inventory, đổi chính sách bảo mật, hết cửa sổ triển khai hoặc muốn rollback một release đã được thay bằng release mới, nên có quyết định phê duyệt phù hợp với change mới. Điều này phải được **cưỡng chế bởi CI/IAM**; một comment “đã được duyệt” trong log không tạo ra hàng rào kỹ thuật.

## 8. Không nên coi thời điểm job kết thúc là đã khôi phục hệ thống

Một lỗi sau task `drain`, `copy` hoặc `restart` có thể để lại trạng thái dở dang:

```text
app01: B, healthy
app02: B, healthy
app03: B, not ready / vẫn drain
app04: A, healthy
```

Nếu job thất bại rồi khóa được giải phóng, job B tiếp theo vẫn có thể chiếm khóa và bắt đầu thay đổi cụm đang bất ổn. **Mutex chỉ giới hạn đồng thời**, không quyết định trạng thái hạ tầng đã sẵn sàng cho deployment mới.

Cần thêm **health gate/incident gate** bên ngoài:

- Trước khi bắt đầu, kiểm tra tỷ lệ host healthy, release thực và tình trạng migration.
- Nếu phát hiện rollout dở dang, từ chối release mới và yêu cầu xử lý sự cố.
- Khi xử lý xong, đánh dấu incident resolved dựa trên trạng thái cụm đã được xác minh, không chỉ một job xanh.
- Có runbook khi runner dừng đột ngột và không chạy được cleanup.

Không đặt lệnh “enable member” vô điều kiện trong `always` hoặc `finally` chỉ để cleanup, vì một máy chưa sẵn sàng có thể bị đưa trở lại nhận lưu lượng. Cách khôi phục phụ thuộc loại thay đổi và các tiêu chí health.

## 9. Kết hợp với kiểm thử, audit và thông tin triển khai

Để đánh giá một lần triển khai, lưu **dữ liệu vận hành có ích** nhưng không phát tán bí mật:

| Trường audit | Ví dụ |
| --- | --- |
| Change/deployment ID | `prod-web-2026-12-01-01` |
| Workflow run ID và attempt | ID cùng số lần thực thi |
| Actor và approval | Người yêu cầu, reviewer, thời điểm phê duyệt |
| Source revision | Commit SHA của playbook/role và phiên bản collection |
| Release artifact | Digest hoặc mã immutable |
| Inventory scope | Environment, nhóm host, canary, số host thực |
| Bắt đầu/kết thúc | Timestamp từng phase, kết quả |
| Kết quả từng host | Release đang chạy, health status, batch |
| Tình trạng cuối cùng | Completed, partial, rolled back, cần điều tra |

Không lưu plaintext Vault password, SSH private key, token hoặc `--diff` chứa cấu hình bí mật vào artifact chỉ để “đủ log”. Với task nhạy cảm, dùng `no_log: true`; đồng thời giới hạn quyền đọc log/CI artifact và thời gian giữ dữ liệu.

### Preflight có thể gồm những gì?

Trong một pipeline thực tế, các bài kiểm tra thường được xếp theo mức chi phí và quyền:

1. **Không cần quyền production:** YAML syntax, `ansible-lint`, unit test, Molecule trên môi trường test, kiểm tra artifact, kiểm tra workflow và policy.
2. **Trước khi thay đổi production:** xác minh inventory/host scope, release được phê duyệt, quyền kết nối, số backend khỏe và trạng thái rollout trước đó.
3. **Canary:** triển khai ít host, xác minh trực tiếp trạng thái version/readiness, smoke test qua đường phục vụ.
4. **Batch tiếp theo:** triển khai có `serial`/`--limit`, quan sát metrics và dừng khi điều kiện không đạt.
5. **Sau triển khai:** so sánh desired/reality, ghi nhận trạng thái và phát hiện partial rollout.

`--check`/`--diff` có thể hỗ trợ quan sát nhưng chỉ phản ánh những gì module thực sự hỗ trợ. Trên máy mới, task mô phỏng cài package có thể không tạo thư mục cần cho task sau. Với secret, `--diff` còn có thể làm lộ bản rõ; không bật tùy tiện cho toàn bộ pipeline.

## 10. Các anti-pattern thường gặp

| Cách làm | Hậu quả | Giải pháp |
| --- | --- | --- |
| Chỉ dùng `serial: 1` để “chống chạy đồng thời” | Hai playbook độc lập vẫn chỉnh cùng host | Dùng deployment lock ở CI hoặc hệ điều phối chung |
| Đặt concurrency group bằng `github.run_id` | Mỗi run một group, không tranh khóa | Dùng group ổn định theo resource |
| `cancel-in-progress: true` cho mọi deploy | Có thể ngắt job sau khi chỉ thay đổi một phần máy | Không tự hủy deployment giữa chừng, dùng quy trình dừng an toàn |
| Tin GitHub concurrency là FIFO lưu mọi run | Yêu cầu đang chờ có thể bị thay thế | Dùng queue phù hợp nếu cần thực thi đủ và đúng thứ tự |
| Mỗi workflow dùng khóa tên khác nhau dù cùng backend | Không thật sự loại trừ xung đột | Chuẩn hóa khóa theo tài nguyên, đồng bộ các workflow |
| Gắn `environment: production` nhưng không cấu hình reviewers | Không có cổng phê duyệt thực tế | Thiết lập environment protection bên ngoài YAML |
| Dùng runner prod cho pull request không tin cậy | Code có thể tiếp cận quyền/secret cao | Cô lập runner, bảo vệ branch/workflow |
| Rerun release cũ sau khi đã có release mới | Vô tình hạ phiên bản hoặc ghi đè trạng thái | Đối chiếu release hiện tại và yêu cầu change phù hợp |
| Dùng `latest` hoặc artifact mutable | Lần rerun có thể triển khai nội dung khác | Dùng version/digest bất biến, xác minh nguồn |
| Cho phép rerun khi rollout trước còn dở dang | Chồng thay đổi lên hệ thống chưa ổn định | Dùng incident/health gate trước deploy mới |
| Bỏ qua task báo lỗi bằng `ignore_errors: true` | Pipeline xanh giả dù host chưa sẵn sàng | Phân biệt lỗi dự kiến, đưa fail về pipeline khi cần |
| Chỉ kiểm tra job exit code | Không biết release nào đang phục vụ trên từng máy | Xác minh readiness, version và metrics |
| In secrets vào CI để debug | Lộ credentials trong logs/artifacts | `no_log`, quyền artifact, dữ liệu test giả |
| Không đồng bộ quyền SSH/Vault với quyền deploy | Người ngoài luồng CI vẫn sửa prod | IAM/SSH/runner/secret manager cùng thực thi chính sách |

## 11. Bài tập tình huống

**Tình huống 1.** Hai workflow `deploy-app` và `update-config` cùng sửa một nhóm `app` production. Mỗi workflow có `concurrency.group` khác nhau. Vẫn có xung đột không?

> **Đáp án:** Có. Trong cùng repository, hai group khác nhau không loại trừ lẫn nhau. Phải dùng khóa theo resource chung hoặc tách chính xác tài nguyên do mỗi workflow sở hữu.

**Tình huống 2.** Một workflow dùng `group: deploy-${{ github.run_id }}`. Tại sao nó không khóa production giữa các lần chạy?

> **Đáp án:** Mỗi run có ID riêng nên có group riêng, tất cả đều có thể chạy đồng thời. Dùng khóa ổn định, ví dụ `ansible-prod-web`.

**Tình huống 3.** GitHub environment được đặt tên `production`, nhưng chưa cài required reviewers. Job đó đã có approval gate chưa?

> **Đáp án:** Chưa thể kết luận là có. Chỉ đặt tên environment không tự tạo bước phê duyệt; phải cấu hình protection rules và kiểm tra quyền bypass/branch.

**Tình huống 4.** Pipeline A đang deploy thì B và C cùng được yêu cầu, `cancel-in-progress: false`. Có thể chắc chắn A, B, C sẽ chạy lần lượt không?

> **Đáp án:** Không. A đang chạy không bị tự hủy, nhưng một yêu cầu pending mới có thể thay thế yêu cầu pending cũ và thứ tự không được bảo đảm như FIFO. Nếu cần giữ mọi yêu cầu, dùng queue/bộ điều phối phù hợp.

**Tình huống 5.** Job triển khai B lỗi ở máy thứ ba; hai máy đầu đã ở B, máy thứ tư vẫn A. Vì sao không thể chỉ nhấn rerun rồi coi như triển khai lại từ máy thứ ba?

> **Đáp án:** Rerun thường khởi động lại phạm vi job/playbook, có thể xử lý từ đầu. Cần biết phiên bản thực ở từng host, kiểm tra tính lặp lại, partial failure và chọn phạm vi có kiểm chứng.

**Tình huống 6.** Release C đã thay B vào sáng nay. Một người định rerun job cũ của B để sửa lỗi mạng. Rủi ro là gì?

> **Đáp án:** Có thể đưa các máy quay về B, trái với release mới đã được duyệt. Cần kiểm tra current release và coi hành động hạ phiên bản là một thay đổi/rollback có quy trình riêng.

**Tình huống 7.** Role dùng `systemd_service: state: restarted` không điều kiện; lần rerun nào cũng restart service. Có phải idempotent không?

> **Đáp án:** Không theo ý nghĩa tránh thay đổi không cần thiết. Nếu restart chỉ cần khi config/artifact đổi, dùng `notify`/handler hoặc điều kiện phù hợp và kiểm tra readiness đúng thời điểm.

**Tình huống 8.** Các workflow trong cùng GitHub repository dùng đúng concurrency group, nhưng nhân sự vận hành có thể SSH vào host và chạy `ansible-playbook` từ laptop. Đã có khóa tuyệt đối chưa?

> **Đáp án:** Chưa. Quyền SSH ngoài CI không tham gia khóa GitHub. Cần quy trình bắt buộc qua CI hoặc distributed lock và kiểm soát quyền truy cập thực.

**Tình huống 9.** Một deployment B thất bại, khóa CI đã giải phóng, nhưng LB vẫn drain một host. Có nên tự động chạy release C ngay không?

> **Đáp án:** Không nên. Mutex đã giải phóng không chứng minh cụm khỏe. Phải xác minh host/LB/health và giải quyết rollout dở dang trước khi thêm một thay đổi.

## 12. Checklist vận hành

Trước khi đưa playbook Ansible vào pipeline production, hãy kiểm tra:

| Kiểm tra | Điều kiện đạt |
| --- | --- |
| Chủ sở hữu thay đổi | Cùng một resource có nguồn điều phối rõ ràng |
| Phạm vi khóa | Bao phủ mọi workflow sửa cùng host/backend |
| Hành vi khi có run mới | Biết rõ cancel, pending replacement và chính sách queue |
| Cổng phê duyệt | Required reviewers/policy được bật và giới hạn người bypass |
| Quyền runner/secret | Không cấp quyền prod cho mã không đáng tin |
| Artifact | Immutable ID/digest được phê duyệt và xác minh |
| Inventory | Scope được kiểm tra trước khi sửa, canary rõ ràng |
| Convergence/idempotency | Role đã kiểm thử, hiểu task không idempotent |
| Health gate | Có trạng thái trước, trong và sau rollout |
| Rerun policy | Biết cách đối chiếu current release và partial failure |
| Khôi phục | Có runbook rollback, manual intervention, đường quản trị dự phòng |
| Audit | Lưu commit, artifact, người duyệt, host kết quả mà không lộ bí mật |

## 13. Ghi nhớ

1. **`serial`, `throttle` và `forks` chỉ điều khiển một lần chạy Ansible**; muốn chặn các pipeline khác phải có deployment lock chung.
2. **Đặt khóa theo tài nguyên có thể xung đột**, không theo run ID; hiểu giới hạn queue/cancellation của nền tảng CI.
3. **Phê duyệt gắn với một phiên bản và phạm vi cụ thể**. Environment YAML cần protection rules thật và quyền chạy được cưỡng chế tại CI/IAM.
4. **Rerun phải bắt đầu từ trạng thái thực tế**, không giả định job lỗi đã rollback hoặc sẽ tự tiếp tục từ task dở dang.
5. **Idempotency, artifact bất biến và kiểm tra health/version** là cơ sở để rerun an toàn; task không thể lặp lại cần hợp đồng riêng.
6. **Mutex không phải health gate**. Một lần deploy dở dang vẫn cần điều tra ngay cả khi khóa đã được giải phóng.
7. **Ansible Vault, quyền runner và audit** cần được thiết kế cùng workflow để secrets không lan qua log hoặc nhánh không đáng tin.

Tài liệu tham khảo: [Ansible — Strategies and execution](https://docs.ansible.com/ansible/latest/playbook_guide/playbooks_strategies.html), [Ansible — Error handling in playbooks](https://docs.ansible.com/ansible/latest/playbook_guide/playbooks_error_handling.html), [Ansible — Check mode](https://docs.ansible.com/ansible/latest/playbook_guide/playbooks_checkmode.html), [GitHub Actions — Control workflow concurrency](https://docs.github.com/en/actions/how-tos/write-workflows/choose-when-workflows-run/control-workflow-concurrency), [GitHub Actions — Manage environments for deployment](https://docs.github.com/en/actions/how-tos/deploy/configure-and-manage-deployments/manage-environments), [GitLab CI/CD — Resource groups](https://docs.gitlab.com/ci/resource_groups/).
