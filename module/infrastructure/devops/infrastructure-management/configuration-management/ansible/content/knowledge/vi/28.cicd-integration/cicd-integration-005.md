# Ngăn mã từ pull request không tin cậy tiếp cận bí mật production khi tích hợp Ansible vào CI/CD

Khi đưa Ansible vào CI/CD, một pull request (PR) thường cần chạy `ansible-lint`, kiểm tra YAML, kiểm tra playbook, roles và collections trước khi người duyệt hợp nhất mã. Nhưng **nội dung trong PR chưa được duyệt phải được xem là dữ liệu hoặc mã không tin cậy**: người gửi có thể sửa playbook, Jinja2 template, lookup/filter plugin, dependency hoặc thậm chí các file cấu hình CI.

Nếu job kiểm tra PR đồng thời có quyền đọc mật khẩu Vault, khóa SSH production, token cloud hoặc truy cập mạng quản trị nội bộ, mã trong PR có thể khai thác quyền của job để **đọc hoặc sử dụng các bí mật ấy**. Đối với Ansible, rủi ro không chỉ đến từ lệnh `shell` hiển nhiên: plugin, lookup, task, collection, script cài dependency và các công cụ chạy trong pipeline cũng có thể thực thi mã.

Mục tiêu của bài là thiết kế một **ranh giới tin cậy rõ ràng**:

- **PR validation:** chạy trên môi trường cô lập, token tối thiểu, không có secret production và không có đường mạng cần thiết để quản trị production.
- **Production deployment:** chỉ chạy từ nguồn đã được rà soát và hợp nhất theo chính sách, trên runner được tin cậy, sau các bước bảo vệ môi trường; chỉ lúc đó mới được cấp quyền và credential production.

Bài thuộc chương **Tích hợp CI/CD** của module `DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE`. Các nội dung về inventory, kết nối, playbook, module, Jinja2, roles, collections và Ansible Vault được vận dụng để tự động hóa cấu hình trên nhiều máy một cách nhất quán, kiểm tra thay đổi trước khi áp dụng và giữ an toàn cho bí mật vận hành.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích vì sao nội dung PR phải được xem là nguồn **không tin cậy** cho đến khi vượt qua quy trình review và hợp nhất.
2. Phân biệt **quyền chạy code**, **quyền đọc secret**, **quyền mạng tới production** và **quyền ghi repository** trong một CI job.
3. Nhận biết các mẫu rủi ro khi dùng `pull_request_target`, `workflow_run`, workflow đặc quyền, runner dùng chung, cache và artifact từ PR.
4. Thiết kế workflow kiểm tra Ansible cho PR mà **không cần** giải mã Vault production hoặc kết nối tới host production.
5. Thiết kế workflow triển khai tách biệt, chạy từ nhánh đã bảo vệ và có điều kiện cấp quyền production.
6. Áp dụng `permissions` tối thiểu, môi trường được bảo vệ, phân quyền runner, credential ngắn hạn và chính sách mã nguồn.
7. Hiểu vì sao `no_log`, masking secret hoặc mã hóa Vault **không thể bảo vệ credential nếu kẻ tấn công có khả năng thực thi mã ngay trong job chứa secret**.
8. Xây dựng checklist và bài kiểm thử nhằm phát hiện thay đổi CI/CD có thể vượt ranh giới tin cậy.

## 2. Mô hình đe dọa: PR đến từ đâu?

Không phải mọi PR có mức tin cậy như nhau. Tuy nhiên, **quyền gửi PR không tương đương quyền triển khai production**.

| Nguồn thay đổi | Ví dụ | Mức tin cậy nên giả định ban đầu |
|---|---|---|
| PR từ fork bên ngoài | Người đóng góp sửa role, playbook hoặc workflow | Không tin cậy |
| PR từ branch cùng repository | Thành viên có quyền push branch nhưng không có quyền production | Vẫn phải qua chính sách review/gate |
| PR từ bot phụ thuộc | Bot nâng phiên bản action/collection/Python dependency | Phải kiểm tra nguồn gói, thay đổi workflow và supply chain |
| PR từ người có quyền production | Nhân viên vận hành đề xuất cập nhật config | Nội dung PR vẫn cần review, kiểm thử và quy trình hợp nhất |
| Commit trên nhánh release/main được bảo vệ | Mã đã qua chính sách review và required checks | Có thể được cấp quyền triển khai theo chính sách, **không mặc nhiên an toàn tuyệt đối** |

Đặc biệt, **PR từ branch cùng repository không nên tự động được gắn secret chỉ vì người gửi là thành viên đội**. Ở nhiều nền tảng CI, chính sách cấp secret cho PR nội bộ khác với PR từ fork. Hãy thiết kế workflow không yêu cầu production secret trong mọi job PR, bất kể nguồn gửi.

### Tài sản cần bảo vệ

- `ansible_password`, `ansible_become_password`, vault password và khóa SSH dùng kết nối host production.
- Token cloud/IAM, kubeconfig, credential của network device, Windows WinRM, private registry, artifact storage.
- Quyền OIDC có thể đổi lấy cloud credential dù bản thân token chưa có trong cấu hình dưới dạng secret cố định.
- Access token của CI (ví dụ `GITHUB_TOKEN`) có quyền đọc/ghi repository, tạo release, thay workflow hoặc ghi artifacts.
- **Đường mạng** từ runner đến máy production qua SSH, WinRM, NETCONF, API hoặc mạng quản trị; đôi khi chỉ có đường mạng đã đủ để gây tác động.
- File cấu hình được mã hóa, log và artifact có thể chứa giá trị đã giải mã, inventory và thông tin topology nhạy cảm.

Một bí mật production có thể bị lợi dụng theo **hai cách**: lấy ra để dùng sau, hoặc sử dụng ngay trong một job có quyền kết nối production. Vì vậy, “không in mật khẩu ra log” là cần thiết nhưng chưa đủ.

## 3. Ranh giới tin cậy giữa PR CI và production CD

~~~mermaid
flowchart LR
    A["PR chưa duyệt<br/>playbook, plugins, requirements"] --> B["PR CI<br/>runner cô lập"]
    B --> C["Lint / syntax / test<br/>không có prod secrets"]
    C --> D["Review + required checks<br/>protected branch"]
    D --> E["Commit đã hợp nhất<br/>main/release"]
    E --> F["Deployment job<br/>protected environment"]
    F --> G["Credential có giới hạn<br/>+ đường mạng prod"]
    G --> H["Ansible apply<br/>production inventory"]
    B -. "Bị chặn" .-> G
~~~

**Bốn ranh giới độc lập** cần kiểm tra:

| Ranh giới | PR CI được phép? | Production CD được phép? |
|---|---|---|
| Thực thi mã từ PR | Có, nhưng **chỉ trong môi trường cô lập** | Không lấy lại mã PR chưa duyệt để chạy với đặc quyền |
| Đọc/giải mã secret production | Không | Có, sau khi đủ điều kiện bảo vệ |
| Kết nối quản trị tới production | Không | Có, từ runner riêng được phép |
| Ghi repository/release/artifact tin cậy | Tối thiểu hoặc không | Chỉ khi công việc thật sự yêu cầu |

Ngay cả khi PR CI chỉ có token đọc repository, việc cho job chạy trên **self-hosted runner có sẵn SSH key production hoặc đường mạng nội bộ** vẫn vi phạm ranh giới. Quyền kiểm soát phải xét **cả danh tính, secret, máy chạy và mạng**, không chỉ một biến môi trường.

## 4. Vì sao Ansible code từ PR có khả năng thực thi mã?

Trong Ansible, nhiều tệp thường được coi là “cấu hình” nhưng khi chạy có thể khiến controller thực thi mã hoặc truy cập tài nguyên:

| Thành phần PR có thể sửa | Rủi ro nếu chạy với quyền production |
|---|---|
| Playbook/role tasks | Gọi `command`, `shell`, `script`, `uri` hoặc module khác để gửi dữ liệu ra ngoài hoặc sửa máy đích |
| Jinja2 templates và lookup/filter | Lookup và filter có thể chạy trong quá trình render trên **control node**; plugin tùy chỉnh có thể chạy Python |
| `library/`, `filter_plugins/`, `lookup_plugins/`, `action_plugins/` | Mã plugin do dự án cung cấp có thể được tải/thực thi bởi Ansible |
| `ansible.cfg` | Có thể thay đổi đường dẫn plugin, callbacks, inventory hoặc cách Ansible vận hành |
| Dynamic inventory / inventory plugins | Có thể chạy chương trình hoặc gọi endpoint trong quá trình lấy danh sách máy |
| `requirements.yml`, `ci/requirements.txt` | Có thể thay nguồn hoặc phiên bản dependency, đưa mã bên ngoài vào quá trình cài |
| Workflow YAML, script, Makefile | Có thể thay thứ tự bước, câu lệnh chạy hoặc cách xử lý credential |
| Artifact, cache, report từ PR | Có thể chứa file độc hại được job đặc quyền dùng lại nếu không xác minh |

**Hệ quả:** `ansible-playbook --syntax-check`, `ansible-lint` và `ansible-playbook --check` là các bước kiểm tra hữu ích, nhưng **không phải sandbox bảo mật** cho mã PR. Tùy plugin, dependency và cấu hình, công cụ vẫn có thể tải hoặc thực thi mã ở controller. Check mode cũng không hứa rằng mọi module tuyệt đối không có side effect khi nội dung không tin cậy.

Do đó, PR CI phải chạy trên runner **không có credential và không thể truy cập production**, kể cả khi mục đích công bố là “chỉ lint”.

## 5. Hai thiết kế CI/CD: sai và đúng

### Thiết kế sai: dùng một job cho cả PR test và deployment

~~~mermaid
flowchart TD
    A["PR từ fork hoặc branch nội bộ"] --> B["Runner có prod SSH/Vault secret"]
    B --> C["Checkout nội dung PR"]
    C --> D["ansible-lint / syntax-check / playbook"]
    D --> E["PR code có thể sử dụng quyền của runner"]
    E --> F["Đọc secret hoặc thay đổi production"]
~~~

Rủi ro xuất hiện **ngay khi mã PR được thực thi** trong môi trường có quyền production, không cần chờ đến lệnh deploy cuối cùng. Một điều kiện `if` chặn bước deploy chưa đủ nếu bước kiểm thử trước đó vẫn chạy mã PR trên runner đặc quyền.

### Thiết kế đúng: hai loại workflow tách ranh giới

~~~text
PR event
  |
  +-- validate-pr.yml
      - GitHub-hosted/isolated runner
      - GITHUB_TOKEN chỉ đọc
      - Không vault password, SSH key hay prod inventory secrets
      - Không có quyền mạng quản trị production
      - Lint/syntax/unit test trên dữ liệu giả
      - Kết quả chỉ là tín hiệu cho review

Protected main branch (push sau merge)
  |
  +-- deploy-prod.yml
      - Protected environment, approval và branch restrictions
      - Trusted deployment runner / identity, quyền tối thiểu
      - Cấp credential production tại lúc chạy
      - Chạy Ansible theo inventory và artifact đã duyệt
      - Canary, postcondition, audit và rollback
~~~

Đây là mô hình ví dụ dùng **GitHub Actions**. Trên GitLab CI hoặc Jenkins, nguyên lý vẫn là phân tách **untrusted merge request/build agents** khỏi **protected deployment stage/agents/credentials**.

## 6. GitHub Actions: hiểu đúng các trigger liên quan PR

| Trigger | Workflow thường lấy từ đâu? | Rủi ro với secret/quyền |
|---|---|---|
| `pull_request` | Workflow/code trong ngữ cảnh PR merge ref; chạy test nội dung PR | PR từ fork theo mặc định không được nhận repository secrets (ngoại trừ `GITHUB_TOKEN` bị hạn chế); **vẫn cần tránh gán secret cho PR nội bộ** |
| `pull_request_target` | Workflow từ nhánh base/default, với ngữ cảnh có thể có quyền cao | **Rất nguy hiểm nếu checkout rồi chạy PR head/merge code** trong job có secret |
| `workflow_run` | Workflow chạy sau một workflow khác; có thể là ngữ cảnh đặc quyền | **Nguy hiểm nếu tải artifact/cache/code chưa tin cậy từ PR và chạy nó** |
| `push` trên nhánh được bảo vệ | Commit vừa được đẩy/hợp nhất vào nhánh được bảo vệ | Có thể dùng cho deployment nếu branch protection và workflow được kiểm soát |
| `workflow_dispatch` | Workflow được chạy thủ công trên ref người dùng chọn được | Cần kiểm tra ref/permission; tránh cho job production checkout một branch chưa duyệt |
| `issue_comment` | Trigger bởi bình luận; workflow có thể có quyền cao | Không coi văn bản lệnh/comment là quyền phê duyệt hoặc nguồn mã an toàn |

**Tình huống nguy hiểm nổi tiếng:** một workflow `pull_request_target` có quyền đọc secret và dùng `actions/checkout` với `ref` là SHA của PR, rồi chạy `make test`, `pip install`, `ansible-lint` hoặc `ansible-playbook` trên nội dung đã checkout. Người gửi PR có thể thay đổi chương trình mà bước tiếp theo thực thi.

**Không phải `pull_request_target` tự nó luôn chạy mã PR.** Khi dùng đúng mặc định, workflow lấy mã từ nhánh base. Rủi ro trọng tâm là **đưa code/artifact PR vào một workflow có quyền cao rồi thực thi hoặc diễn giải như mã**. Quy tắc phòng vệ là: ưu tiên `pull_request` cho kiểm thử PR; chỉ dùng các trigger đặc quyền khi có nhu cầu đã được phân tích và không thực thi mã PR không tin cậy.

GitHub có thể thay đổi/chặn một số kiểu checkout PR trong workflow đặc quyền theo chính sách Actions. Vì vậy, luôn đối chiếu tài liệu chính thức và chính sách tổ chức, không dựa vào việc một workflow nguy hiểm “đã từng chạy được”.

## 7. Workflow 1: kiểm tra PR không có bí mật production

Ví dụ tệp `.github/workflows/validate-pr.yml` được đưa vào repository và dùng cho thay đổi Ansible:

~~~yaml
name: Validate untrusted Ansible PR

on:
  pull_request:
    branches: [main]

# Chỉ cấp quyền đọc; không cho workflow PR ghi repository
permissions:
  contents: read

jobs:
  validate:
    name: Lint and syntax checks
    runs-on: ubuntu-latest
    timeout-minutes: 20

    steps:
      - name: Checkout PR merge commit
        uses: actions/checkout@v4
        with:
          persist-credentials: false

      - name: Create disposable Python environment
        shell: bash
        run: |
          set -euo pipefail
          python3 -m venv .venv
          source .venv/bin/activate

          # ci/requirements.txt phải mô tả toolchain được quản lý.
          python -m pip install -r ci/requirements.txt
          ansible-galaxy collection install -r requirements.yml

          ansible-lint .
          ansible-playbook \
            -i inventories/lab/hosts.yml \
            playbooks/site.yml \
            --syntax-check
~~~

**Điều kiện của ví dụ:** repository chứa `ci/requirements.txt`, `requirements.yml`, `inventories/lab/hosts.yml` và `playbooks/site.yml`; đường dẫn cần điều chỉnh cho dự án. Trong thực tế, hãy ghim phiên bản toolchain/collections đã kiểm thử và **pin các third-party actions bằng full commit SHA** sau khi xác minh nguồn. `actions/checkout@v4` ở đây minh họa cách dùng action, không nhằm khẳng định đây là phiên bản mới nhất.

### Các thuộc tính an toàn cần được duy trì

1. `pull_request` dùng để nhận nội dung PR, **không yêu cầu môi trường production**.
2. `permissions: contents: read` giảm quyền `GITHUB_TOKEN`; `persist-credentials: false` tránh lưu token vào Git config của workspace sau checkout.
3. Runner của PR thuộc pool cô lập, không gắn vào mạng quản trị production và không có secret sẵn trên đĩa, Docker socket đặc quyền hoặc cloud instance metadata có quyền cao.
4. **Không tham chiếu** `secrets.PROD_*`, SSH private key, vault password, production inventory đã giải mã hoặc OIDC role có quyền production trong workflow PR.
5. `ansible-lint`/`--syntax-check` vẫn xử lý nội dung có thể không tin cậy. Chúng được chạy **chỉ vì môi trường đã bị hạn chế quyền**, không phải vì công cụ chắc chắn không thể thực thi mã.
6. Không tải cache hoặc artifact từ PR để sử dụng lại trong job deployment có quyền cao khi chưa có cơ chế thẩm định và ranh giới tin cậy phù hợp.

Ở pipeline PR, chỉ cần validate cấu trúc và logic không cần bí mật, dùng inventory giả/lab và các cấu hình đầu vào không nhạy cảm. Nếu playbook cần biến để parse, cung cấp **giá trị giả** tương thích schema hoặc tách test unit/role khỏi logic production. Không dùng Vault password production chỉ để “chạy được syntax check”.

### Nếu PR yêu cầu test tích hợp thì sao?

Dựng môi trường test **tách hoàn toàn** khỏi production: credential lab ngắn hạn, dữ liệu giả, service giả hoặc lab network không kết nối tới mạng quản trị. Trong trường hợp đó cũng cần xem xét rằng kẻ tạo PR có thể kiểm soát code và dùng credential lab; vì vậy phải chấp nhận được việc credential lab bị lộ, giới hạn quyền, thời gian sống và nguồn tài nguyên.

## 8. Workflow 2: triển khai từ nhánh tin cậy với môi trường production được bảo vệ

Workflow deployment nên kích hoạt từ commit đã hợp nhất vào nhánh được bảo vệ, rồi truy cập credential production **chỉ trong job triển khai**. Ví dụ tệp `.github/workflows/deploy-prod.yml`:

~~~yaml
name: Deploy Ansible to production

on:
  push:
    branches: [main]

permissions:
  contents: read

concurrency:
  group: ansible-production
  cancel-in-progress: false

jobs:
  deploy:
    if: github.ref == 'refs/heads/main'
    # Cấu hình Environment production trong Settings trước khi dùng.
    environment: production

    # Chỉ runner triển khai đã được kiểm soát có label này.
    runs-on: [self-hosted, prod-deploy]
    timeout-minutes: 30

    steps:
      - name: Checkout reviewed main commit
        uses: actions/checkout@v4
        with:
          persist-credentials: false

      - name: Deploy approved playbook
        shell: bash
        env:
          PROD_VAULT_PASSWORD: ${{ secrets.PROD_VAULT_PASSWORD }}
        run: |
          set -euo pipefail
          test -n "$PROD_VAULT_PASSWORD"

          # Chỉ job này mới có credential. Không in plaintext vào log.
          umask 077
          vault_file="$(mktemp)"
          trap 'rm -f "$vault_file"' EXIT
          printf '%s\n' "$PROD_VAULT_PASSWORD" > "$vault_file"

          ansible-playbook \
            -i inventories/production/hosts.yml \
            playbooks/site.yml \
            --syntax-check \
            --vault-password-file "$vault_file"

          # Giai đoạn canary; mở rộng sau khi có health gate phù hợp.
          ansible-playbook \
            -i inventories/production/hosts.yml \
            playbooks/site.yml \
            --vault-password-file "$vault_file" \
            --limit prod_canary
~~~

**Giả định bắt buộc của ví dụ:**

- Nhánh `main` đã có branch protection/ruleset: review bắt buộc, required CI checks, giới hạn ai được push, CODEOWNERS cho playbook, workflow và inventory nhạy cảm.
- GitHub Environment tên `production` đã được thiết lập với deployment branch restrictions và cơ chế approval phù hợp với gói dịch vụ, chính sách tổ chức. Kiểm tra tính khả dụng của từng protection rule theo plan.
- Secret `PROD_VAULT_PASSWORD` là **environment secret** của `production`; chỉ job đã qua gate môi trường mới được cấp.
- Self-hosted runner nhãn `prod-deploy` là runner **dành riêng cho trusted deployment**, tốt nhất được tạo mới cho mỗi job và hủy sau job, không dùng để chạy PR. Nó có `ansible-core`, collections, SSH/WinRM access và các dependency đã kiểm soát.
- `prod_canary` là group thật trong inventory production. Ví dụ chỉ triển khai canary, chưa tự triển khai toàn cụm; việc mở rộng cần healthcheck/gate và quy trình riêng.
- Chỉ sử dụng tệp sau khi đã điều chỉnh đường dẫn, biến và chính sách an toàn; ví dụ **không phải một workflow có thể copy rồi deploy ngay tới production bất kỳ**.

### Cấp secret cho Ansible như thế nào?

Đoạn ví dụ tạo tệp password Vault tạm thời bằng `mktemp` với `umask 077`; sau đó chuyển `--vault-password-file` vào Ansible và xóa file khi shell kết thúc. Điều này tránh ghi password trực tiếp trong command line hoặc file được commit.

Tuy nhiên, **password vẫn tồn tại trong môi trường job và trong tệp tạm** trong thời gian dùng. Quyền `0600` và xóa khi kết thúc chỉ là biện pháp giảm rủi ro. Nếu runner bị chiếm quyền, attacker vẫn có thể đọc credential khi job chạy. Với môi trường yêu cầu cao hơn:

- Ưu tiên secret manager và credential ngắn hạn được cấp cho **deployment identity** có phạm vi hẹp.
- Với cloud hỗ trợ OIDC, trao đổi OIDC token để lấy credential ngắn hạn, khóa trust policy vào đúng repository/workflow/environment/nhánh theo khả năng của provider. Đừng cấp OIDC quyền production trong job PR.
- Giới hạn time-to-live, người được xem logs, quyền tạo workflow, quyền truy cập runner và inventory.
- Không để password Vault trong `ansible.cfg` hoặc log/artefact dùng chung giữa PR và deployment.
- Bảo vệ cả dữ liệu **sau khi giải mã** bằng `no_log: true`, `diff: false` ở task nhạy cảm và quyền file tương ứng.

**Kết luận về tính an toàn của workflow:** Mã từ PR **không trực tiếp chạy trong job này**. Nó chỉ có thể tới đây **sau khi được review và hợp nhất vào nhánh được bảo vệ**. Đây là nguyên tắc trust promotion, không phải bằng chứng rằng một bản merge đã hoàn toàn không còn lỗi hoặc mã độc; review và dependency verification vẫn phải làm tốt.

## 9. Chính sách nhánh và environment quan trọng không kém YAML

Chỉ đặt `if: github.ref == 'refs/heads/main'` trong job chưa đủ. Một thay đổi workflow đã được merge sai, một người được phép push trực tiếp hoặc một token đặc quyền bị lộ vẫn có thể làm job chạy mã không mong muốn.

Để duy trì ranh giới tin cậy:

| Kiểm soát | Mục đích |
|---|---|
| **Branch protection / ruleset** | Giới hạn push trực tiếp, bắt buộc PR review và required checks |
| **CODEOWNERS** | Buộc người phụ trách duyệt thay đổi `.github/workflows/`, `ansible.cfg`, `requirements.yml`, `inventories/production/`, roles và plugins |
| **Environment production** | Chỉ cấp environment secrets sau khi job đáp ứng deployment protection rules |
| **Required reviewers / prevent self-review** | Tránh một người tự phát hành thay đổi chưa được kiểm tra độc lập khi chức năng có sẵn |
| **Deployment branch restrictions** | Chỉ nhánh/tag được duyệt có quyền deploy |
| **Least-privilege `GITHUB_TOKEN`** | Giảm quyền ghi repository, release hoặc workflows không cần thiết |
| **Runner riêng cho production** | Không mang credential/network tới job PR; giảm nguy cơ persistence từ untrusted code |
| **Artifact provenance và digest** | Đảm bảo deploy đúng nội dung đã kiểm thử/được duyệt |
| **Dependency pins** | Hạn chế tự chọn bản mới của action, collection và Python package vào lúc deploy |
| **Audit + revoke/rotate** | Truy vết người duyệt, version, job và ứng phó nếu credential bị lộ |

**Lưu ý theo sản phẩm:** Tính khả dụng của required reviewers và các deployment protection rules khác nhau theo loại repo/plan. Đọc tài liệu GitHub của tổ chức trước khi coi việc viết `environment: production` là đã bật đầy đủ bảo vệ.

### Review thay đổi trong chính hệ thống CI

Những file cần code review kỹ:

~~~text
.github/workflows/*.yml
ci/*.sh
ci/requirements.txt
requirements.yml
ansible.cfg
inventories/production/*
roles/*/tasks/*
roles/*/defaults/*
filter_plugins/*
lookup_plugins/*
action_plugins/*
library/*
playbooks/*.yml
~~~

Một PR có thể không sửa workflow, nhưng thay `ansible.cfg` để tải một callback/plugin không mong muốn. Vì vậy reviewer cần đánh giá **đường thực thi thực tế** của playbook và dependency, không chỉ xem logic từ vài task có vẻ vô hại.

## 10. Bẫy `pull_request_target`: workflow đặc quyền checkout mã PR

Ví dụ một mẫu **không an toàn, chỉ để nhận diện trong review**:

~~~yaml
# MẪU NGUY HIỂM - KHÔNG ĐƯA VÀO REPOSITORY THẬT
on:
  pull_request_target:

jobs:
  unsafe:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
        with:
          ref: ${{ github.event.pull_request.head.sha }}
      - run: make test
~~~

Giả sử job có thể truy cập repository secrets hoặc `GITHUB_TOKEN` đặc quyền. Ở đây bước `checkout` lấy nội dung PR, còn `make test` chạy `Makefile` do người gửi PR kiểm soát. Thay `make test` bằng `ansible-playbook --syntax-check` hoặc `ansible-lint` **không biến môi trường đặc quyền thành an toàn**, vì công cụ có thể xử lý plugin/dependency do PR cung cấp.

**Cách giảm rủi ro:** dùng `pull_request` với quyền đọc cho CI kiểm thử. Nếu một workflow đặc quyền thực sự phải phản hồi PR (ví dụ gán nhãn), chỉ xử lý thông tin PR **như dữ liệu**, không checkout/chạy mã PR và không đưa giá trị từ PR trực tiếp vào các biểu thức shell chưa được escape.

### Script injection từ metadata của PR

Bên cạnh nội dung Git, các trường như **PR title, branch name, issue comment, file path** có thể chứa chuỗi do attacker tạo. Tránh chèn trực tiếp giá trị vào shell script:

~~~yaml
# RỦI RO: nội dung PR title được ghép vào cú pháp shell
- run: echo "${{ github.event.pull_request.title }}"
~~~

Thay vì vậy, nếu cần dùng chuỗi metadata, đưa vào biến môi trường và xử lý như dữ liệu; vẫn phải kiểm tra/escape khi truyền tiếp tới shell hoặc công cụ khác:

~~~yaml
- name: Ghi nhận title như dữ liệu
  env:
    PR_TITLE: ${{ github.event.pull_request.title }}
  run: |
    printf '%s\n' "$PR_TITLE"
~~~

Mục tiêu ở đây là **tránh biến dữ liệu do người dùng nhập thành cú pháp thực thi**. Dù đã escape, cũng không nên in trường dữ liệu nhạy cảm hoặc dài tùy ý lên log.

## 11. Bẫy `workflow_run`, artifacts và cache poisoning

Một đội đôi khi xây hai workflow:

1. `pull_request`: build/test trên runner không có secret, tạo artifact.
2. `workflow_run`: thấy workflow PR thành công, tải artifact và chạy script/Ansible với production secrets.

**Đây không tự động là một trust boundary an toàn.** Workflow thứ hai chạy trong ngữ cảnh khác và có thể có quyền cao hơn. Nếu nó tải artifact hoặc code do PR kiểm soát và **thực thi nội dung đó**, attacker vẫn có thể tác động tới production. Tương tự với việc job có quyền cao khôi phục cache chứa dependency/binary do PR ghi.

~~~mermaid
flowchart TD
    A["PR không tin cậy"] --> B["CI không có secret"]
    B --> C["Artifact/cache do PR tạo"]
    C --> D["Privileged workflow_run"]
    D --> E["Giải nén và chạy artifact như mã"]
    E --> F["Nguy cơ sử dụng prod credentials"]
~~~

Để tách biệt đúng:

- **Không thực thi** shell script, plugin, binary, template có khả năng chạy mã, hoặc lệnh Ansible lấy trực tiếp từ artifact PR trong job có quyền production.
- Dựng lại artifact cần triển khai **từ commit được bảo vệ sau merge**, trong môi trường tin cậy, rồi ghi nhận digest/provenance.
- Nếu workflow đặc quyền chỉ cần đọc kết quả PR, giới hạn ở **dữ liệu được phân tích và validate chặt**: ví dụ mã trạng thái hoặc số liệu không có khả năng kích hoạt lệnh. Không coi tên file hay chuỗi từ artifact là tham số shell tin cậy.
- Không chia cache có khả năng ghi bởi PR cho runner hoặc workflow đặc quyền; kiểm tra chính sách cache của GitHub Actions, và không bật quyền ghi cho low-trust job chỉ vì cần tăng tốc build.
- Nếu phải tái dùng binary đã build, cần một quy trình promotion đáng tin cậy: kiểm tra đúng SHA nguồn, chữ ký/provenance, digest, nguồn build và trạng thái review, thay vì chỉ tin tên artifact hoặc việc một job PR trả màu xanh.

**Ví dụ suy nghĩ:** `ansible-lint` trả thành công không xác minh nội dung của một script do PR đẩy vào artifact. Nếu deployment job sau đó tải script ấy rồi gọi `bash`, người gửi PR có thể kiểm soát bước chạy có credential. Đây là vượt ranh giới tin cậy dù hai workflow đã tách thành hai tệp YAML.

## 12. Phân quyền runner: bí mật không chỉ nằm trong biến `secrets`

### GitHub-hosted runners cho PR

Runner do GitHub cấp thường là môi trường mới cho mỗi job. Đây là lựa chọn tiện để chạy mã PR không tin cậy **khi không cấp secret, token mạnh hoặc truy cập mạng production**. Tuy vậy, nó vẫn có thể kết nối Internet, gửi yêu cầu ra ngoài và tải dependency; vì vậy hạn chế `GITHUB_TOKEN`, cấm production credential và xét nguồn tải dependency.

### Self-hosted runner cho production

Self-hosted runner thường có đường tới hệ thống nội bộ mà GitHub-hosted runner không có. Runner này trở thành một phần của bề mặt tấn công production:

- Không đăng ký runner production để nhận job `pull_request` hoặc job chạy code từ fork.
- Không cho runner production dùng chung workspace, home directory, cache, Docker daemon/socket, SSH agent hoặc credential với runner PR.
- Ưu tiên **ephemeral runner** được tạo mới, xóa sau job; nếu runner tồn tại lâu, cần đánh giá thêm persistence, cleanup và cô lập.
- Chỉ cho phép runner production kết nối những host/port cần thiết qua firewall/ACL, ví dụ SSH tới bastion hoặc WinRM tới nhóm Windows được quản lý.
- Tránh IAM/role mặc định có quyền quá rộng từ metadata service của VM chạy runner.
- Cập nhật runner, OS, Ansible và collections; ghi nhận phiên bản đúng của deployment run.

### “Không đặt secret ở environment variable” có đủ chưa?

Không. Nếu runner có `~/.ssh/id_rsa` production, `~/.aws/credentials`, Kubernetes service account token, file Vault password hoặc socket tới một process có quyền cao, mã PR có thể đọc hoặc dùng chúng **dù GitHub Actions không gán `secrets.PROD_PASSWORD`**.

Nguyên tắc an toàn là: job PR phải chạy trên tài nguyên tính toán mà **việc thực thi mã PR có chủ đích không đem lại đường truy cập bí mật hoặc quyền production**.

## 13. Bảo vệ Ansible Vault và credential khi deploy

### Vault bảo vệ dữ liệu khi lưu, không bảo vệ mã có quyền giải mã

Vault cho phép commit ciphertext vào Git. Ví dụ file `group_vars/production/vault.yml` chứa biến đã mã hóa. Tuy nhiên, nếu job PR nhận cùng Vault password production, **mã PR có thể gọi `ansible-vault view` hoặc sử dụng Ansible để lấy plaintext**.

Không có cấu hình `no_log`, callback masking hay `diff: false` nào có thể ngăn một attacker **có quyền chạy chương trình và có password** chủ động lấy bí mật hoặc sử dụng ngay quyền kết nối.

| Biện pháp | Bảo vệ được | Giới hạn |
|---|---|---|
| **Ansible Vault** | Ciphertext khi lưu ở Git/disk | Không giữ plaintext mãi mã hóa trong khi chạy |
| **`no_log: true`** | Che output task do Ansible quản lý | Không ngăn code tùy ý sử dụng secret trong job |
| **`diff: false`** | Ngăn xuất diff của task | Không che stdout/app logs bên ngoài |
| **GitHub secret masking** | Che các giá trị nhận diện được trong log | Không chặn attacker gửi dữ liệu qua mạng hoặc biến đổi secret |
| **Environment approvals** | Trì hoãn/giới hạn thời điểm cấp environment secrets | Không bảo đảm nếu workflow sau approval chạy mã PR chưa duyệt |
| **OIDC token ngắn hạn** | Giảm phụ thuộc credential dài hạn | Nếu cấp nhầm cho PR, attacker vẫn dùng quyền được cấp trong thời hạn token |
| **Network isolation** | Chặn job không tin cậy kết nối thẳng tới production | Cần kết hợp với quyền/secret để bảo vệ hệ thống khác |

### Secret trong argument, log và diff

Không truyền password qua đối số lệnh hoặc extra-vars literal:

~~~bash
# KHÔNG KHUYẾN NGHỊ: có thể lộ trong process list, history/log
ansible-playbook -i inventories/production/hosts.yml playbooks/site.yml \
  -e 'ansible_password=REAL_PASSWORD'
~~~

Thay vào đó, cấp secret qua Vault/secret manager và giới hạn scope; đặt `no_log: true` và `diff: false` cho task nhạy cảm. `--check --diff` trên playbook chứa cấu hình bí mật có thể làm lộ nội dung trong output khi module hỗ trợ diff, vì vậy không in diff production tùy tiện lên log CI.

**Ansible Vault từ `ansible-core 2.22` có cơ chế đăng ký và che một số secret trong output do Ansible kiểm soát**, nhưng vẫn không thay đổi ranh giới: code có quyền giải mã có thể sử dụng plaintext. Không dựa vào cơ chế masking để cấp Vault password cho job PR.

### OIDC: quyền ngắn hạn nhưng phải khóa vào danh tính đáng tin

Khi nền tảng cloud và CI hỗ trợ OIDC, job deployment có thể nhận token ngắn hạn thay vì lưu cloud access key lâu dài. Cần thiết lập **trust policy** ở cloud/secret manager để chỉ cho phép đúng repository, nhánh/workflow/environment được phê duyệt.

Trên GitHub Actions, job muốn xin ID token thường cần `permissions: id-token: write` và bước đăng nhập của cloud provider. **Chỉ bật quyền đó cho job thực sự cần OIDC**, đồng thời ràng buộc policy phía cloud, không coi việc có quyền `id-token: write` là đủ an toàn.

Các claim và định dạng subject của OIDC có thể thay đổi theo loại repository và chính sách GitHub; kiểm tra [OIDC reference](https://docs.github.com/en/actions/reference/security/oidc) và các claim thực tế của tổ chức trước khi viết trust policy. Không sao chép một chuỗi `sub` mẫu từ tài liệu vào production khi chưa kiểm tra.

## 14. Kiểm soát supply chain cho Ansible trong pipeline

Mã PR có thể thay dependency để tải phiên bản khác của collection hoặc package Python. Ngay cả khi đã merge, workflow deployment cũng cần kiểm soát nguồn phụ thuộc:

| Thành phần | Kiểm soát gợi ý |
|---|---|
| `ansible-core` | Ghim phiên bản đã kiểm thử trong image/toolchain của deployment |
| Collections | Ghim phiên bản trực tiếp trong `requirements.yml`, xem phụ thuộc gián tiếp và nguồn Galaxy/Automation Hub |
| Roles bên ngoài | Ghim version/tag/commit phù hợp, rà soát nội dung được đưa vào |
| Python packages | Dùng lockfile/hash hoặc image được duyệt thay vì tự chọn bản mới khi deploy |
| GitHub Actions | Pin bên thứ ba bằng **full commit SHA**, quản lý quyền `GITHUB_TOKEN` |
| Container/execution environment | Sử dụng digest bất biến; quét và xây lại có quy trình |
| Artifacts | Ghi SHA-256/digest, xác minh provenance/chữ ký khi có, không tin artifact PR như artifact production |
| Plugins | Review lookup/filter/callback/action plugin do repository hoặc collection cung cấp |

Ví dụ `requirements.yml` ghim collection:

~~~yaml
---
collections:
  - name: ansible.posix
    version: "==1.5.4"
  - name: community.general
    version: "==8.5.0"
~~~

Các số phiên bản là **ví dụ để minh họa cú pháp**, không phải đề xuất phiên bản production hiện hành. Phải kiểm tra tương thích với phiên bản `ansible-core` và inventory/môi trường thực tế trước khi dùng.

**Không dùng `ansible-galaxy collection install -r requirements.yml --upgrade` trong bước deploy production như cách cập nhật ngẫu nhiên.** Nếu cần nâng dependency, hãy cập nhật manifest có review, chạy test và đóng gói lại môi trường deployment đã xác minh.

## 15. Đừng dùng approval như một giấy phép cho PR code

Có ít nhất ba kiểu “approval” khác nhau:

1. **Approval chạy CI từ fork:** người duyệt cho phép job PR được chạy. Điều này chỉ nên mở quyền *tính toán bị giới hạn*, **không chuyển job thành môi trường có production secrets**.
2. **PR code review + merge:** thay đổi được hợp nhất vào nhánh bảo vệ sau kiểm thử và review.
3. **Deployment environment approval:** người được giao quyền cho phép một **job triển khai đã xác định** tiếp cận production.

Một lỗi phổ biến là chỉ có bước 3 rồi chạy chính mã `pull_request.head.sha` sau khi reviewer bấm Approve. **Approval không biến mã chưa duyệt thành mã an toàn**, nếu workflow đặc quyền vẫn tải về nội dung do attacker gửi. Cần duy trì nguyên tắc deployment chạy từ **nguồn tin cậy được xác định và ghi nhận**, có review trên chính nội dung sẽ được thực thi.

### Ai có thể tự ý đổi workflow?

Nếu một người có thể sửa `.github/workflows/deploy-prod.yml` rồi merge không cần review, họ có thể làm thay đổi cách job nhận secret và lệnh thực thi. Vì vậy, bảo vệ thư mục workflow, script CI và cấu hình Ansible liên quan đến deploy là yêu cầu nền tảng, không chỉ bảo vệ file application.

## 16. Kiểm thử ranh giới an toàn mà không dùng secret thật

Một bài kiểm tra tốt không cần thử “đánh cắp” credential. Có thể dùng **giá trị giả** và cơ chế kiểm tra quyền để xác minh job PR không được cấp production credential:

| Phép kiểm tra trong môi trường thử nghiệm | Kết quả mong muốn |
|---|---|
| PR workflow không khai báo environment production | PR CI vẫn chạy lint/syntax bình thường |
| PR workflow không tham chiếu `secrets.PROD_*` | Không có bước nào dùng biến production |
| PR runner không có route đến IP quản trị production | Không thể SSH/WinRM/NETCONF vào production |
| `GITHUB_TOKEN` có `contents: read` | Các thao tác yêu cầu quyền ghi repo bị từ chối |
| PR chỉnh `ansible.cfg`/plugin tùy ý | Chỉ tác động trong runner cô lập, không có quyền production |
| PR thay `requirements.yml` | CI chỉ tải dependency trong môi trường không có secret |
| PR tạo artifact/script | Deployment workflow không thực thi artifact đó |
| Merge vào main đã qua required reviews | Job deployment dùng commit đã hợp nhất và đúng release artifact |
| Environment production chặn ref ngoài policy | Job ngoài nhánh/tag cho phép không nhận credential |
| Runner production có đủ bảo vệ | Không có workspace/secret/cache còn sót từ PR |

**Không thử bằng token production thật, không cho phép in credential ra log và không cố làm lộ secret để xem masking có hoạt động hay không.** Nếu cần xác minh masking/output, dùng một chuỗi giả trong môi trường cô lập rồi đối chiếu log.

### Kiểm tra cấu hình workflow

Khi code review, nên kiểm tra:

- Event nào có thể kích hoạt job?
- Workflow code được lấy từ nhánh nào?
- Job checkout mã nào bằng `ref` nào?
- Bước nào thực sự thực thi nội dung checkout hoặc artifact?
- `permissions` của token là gì?
- Secret hoặc OIDC role nào có mặt ở từng job?
- Runner nào thực thi job, có đường mạng tới đâu?
- Artifact/cache đến từ workflow/actor nào?
- Ai được sửa workflow và ai được merge vào nhánh tin cậy?
- Nếu job production thất bại hoặc kết nối Ansible bị ngắt, có phương án dừng rollout/rollback không?

Không chỉ nhìn tên job “lint” hoặc “dry run” để kết luận nó không thể thực thi mã hoặc không cần bảo vệ.

## 17. Áp dụng nguyên lý cho GitLab CI và Jenkins

GitHub Actions chỉ là một ví dụ. Trên nền tảng khác, vẫn phải có **ranh giới giữa merge request job và protected deployment job**.

| Nhu cầu | GitHub Actions | GitLab CI/CD | Jenkins |
|---|---|---|---|
| Kiểm thử code chưa duyệt | `pull_request` job không secrets | Merge request pipeline với runner/variables bị giới hạn | Multibranch/PR job trên agent cô lập |
| Bảo vệ secret production | Environment secrets + rules | Protected variables/environments + approvals | Credentials store cấp riêng cho deploy job |
| Chỉ triển khai nguồn đã duyệt | Protected branch + push workflow | Protected branch/tag và deployment rules | Trusted branch/release pipeline sau approval |
| Tách runner/agent | PR runner và prod runner khác pool | Tags/runner protection và network segmentation | Labels/nodes riêng, không dùng workspace/credential chung |
| Nâng quyền tạm thời | Environment gate/OIDC | Credentials theo environment / workload identity nếu có | Credential binding có phạm vi, identity ngắn hạn khi có |
| Tránh artifact poisoning | Không chạy artifact PR trong workflow có quyền cao | Không dùng artifact của MR như code trusted | Không load script/plugin PR vào job có credentials |

**Lưu ý:** Mô hình cấp protected variables cho merge request trên GitLab có ngoại lệ theo thiết lập dự án và trạng thái protected của source/target branches. Tương tự, plugin Jenkins có cách xử lý credential/PR riêng. Cần kiểm tra cấu hình thực tế; không suy luận từ tên “protected” rằng mọi MR không bao giờ nhận được secret.

## 18. Các lỗi thiết kế phổ biến

| Thiết kế hoặc triệu chứng | Vì sao nguy hiểm? | Hướng xử lý |
|---|---|---|
| PR chạy trên self-hosted runner có SSH key prod | PR code có thể dùng khóa sẵn trên máy | Dời PR sang runner cô lập; tách mạng và credential |
| PR workflow cần Vault password để syntax-check | Secret cấp cho code chưa duyệt | Dùng biến giả, schema test, lab inventory |
| `pull_request_target` checkout PR head rồi chạy test | Ngữ cảnh đặc quyền thực thi code attacker | Chuyển sang `pull_request` job không secret |
| `workflow_run` tải script từ artifact PR rồi chạy | Vượt trust boundary qua artifact | Dùng mã đã merge, rebuild/verify từ nguồn tin cậy |
| Repo-level secret prod dùng trong mọi job | Dễ bị cấp sai cho workflow không liên quan | Dùng environment secret/vault riêng và policy |
| Runner PR và prod chia Docker socket/cache | Có thể làm lộ credential hoặc cấy mã cho job sau | Dùng runner ephemeral/pool riêng, cô lập cache/artifact |
| Bật `id-token: write` cho tất cả workflow | PR có thể xin token và đổi sang quyền cloud nếu trust policy yếu | Chỉ job cần OIDC có quyền, khóa trust policy cloud |
| Job prod nhận `workflow_dispatch` trên ref tùy ý | Có thể checkout branch chưa được review | Hạn chế source/ref và bảo vệ environment |
| Masking log được coi là bảo vệ tuyệt đối | Kẻ tấn công có thể sử dụng hoặc truyền secret qua đường khác | Ngăn code không tin cậy có secret từ đầu |
| Pin dependency không có review | Có thể tải plugin/action chứa mã độc hoặc thay đổi lúc deploy | Review manifest, pin commit/digest, kiểm tra nguồn |
| Cấp quyền deploy cho mọi PR đã pass lint | Lint không chứng minh code đáng tin | Review, branch protection, protected deployment gates |
| Deploy nhiều máy song song không có canary | Lỗi cấu hình lan rộng | Giới hạn scope, test và rollout theo đợt |

## 19. Quy trình vận hành đề xuất

~~~mermaid
flowchart TD
    A["PR gửi lên"] --> B["PR CI không có prod secrets/network"]
    B --> C["Lint, syntax, test dữ liệu giả"]
    C --> D{"Đạt kiểm tra?"}
    D -- Không --> A
    D -- Có --> E["Review mã, workflows, dependencies"]
    E --> F["Merge vào protected main"]
    F --> G["Trusted build + digest/provenance"]
    G --> H["Production environment gate"]
    H --> I["Runner prod riêng; cấp credential ngắn hạn"]
    I --> J["Ansible syntax/preflight, canary apply"]
    J --> K{"Postcondition / health đạt?"}
    K -- Không --> L["Dừng rollout; ứng phó và rollback"]
    K -- Có --> M["Triển khai tiếp có kiểm soát"]
    M --> N["Audit, monitor, revoke/rotate theo policy"]
~~~

Bốn điểm cần thống nhất trong team:

1. **Ai được quyền đề xuất thay đổi?** Gần như mọi contributor có thể mở PR; đây là quyền thấp.
2. **Ai được quyền phê duyệt mã sẽ chạy trên production?** Chủ sở hữu code, platform/DevOps và các reviewer theo policy.
3. **Ai được quyền cấp danh tính production cho một job?** Deployment environment/secret manager và chính sách phát hành.
4. **Job nào được thực sự kết nối và thay đổi production?** Chỉ trusted deployment job trên runner và network được xác định rõ.

Sự nhất quán trên nhiều máy đến từ một artifact/commit đã duyệt, cùng bộ Ansible/collections đã kiểm soát, inventory đúng, preflight và kiểm tra kết quả. Một pipeline an toàn không chỉ ngăn lộ secret mà còn giúp mỗi thay đổi được ghi nhận, kiểm tra trước và khôi phục khi thất bại.

## 20. Bài thực hành

### Bài 1 — Phân loại quyền của các job

Bạn có ba job:

- `lint-pr`: chạy `pull_request`, GitHub-hosted runner, `contents: read`, không secret.
- `dry-run-pr`: chạy PR, có `PROD_VAULT_PASSWORD` và đường SSH tới production, chỉ dùng `ansible-playbook --check`.
- `deploy-prod`: chạy sau merge trên protected `main`, environment `production` và prod runner riêng.

Hãy cho biết job nào **vi phạm** ranh giới tin cậy và tại sao `--check` không làm job đó an toàn.

### Bài 2 — Nhận diện workflow nguy hiểm

Trong workflow `pull_request_target`, một task checkout `github.event.pull_request.head.sha` và task tiếp chạy `ansible-lint .`. Hãy xác định mã được thực thi từ đâu, quyền job có thể có, và cách sửa thiết kế để PR vẫn được kiểm tra.

### Bài 3 — Review pull request thay đổi plugin

Một contributor chỉ thêm tệp vào `filter_plugins/` và sửa `playbooks/site.yml` để sử dụng filter đó. CI PR chạy lint trên GitHub-hosted runner không secret. Deployment workflow chạy từ protected main sau merge. Hãy mô tả **hai lớp bảo vệ** còn cần thiết trước khi filter xuất hiện trong job production.

Gợi ý: review mã/plugin và dependency trước merge; deployment gate/trusted runner cùng quyền tối thiểu sau merge.

### Bài 4 — Thiết kế môi trường test tích hợp

Bạn muốn chạy integration test cho role cấu hình Nginx từ PR. Hãy thiết kế inventory, secret và runner của môi trường test sao cho contributor có thể kiểm tra chức năng nhưng **không đọc được bí mật production** và không truy cập mạng production.

### Bài 5 — Phân tích artifact poisoning

Workflow PR tạo artifact `deploy-bundle.tar.gz`. Workflow `workflow_run` tải artifact rồi giải nén, gọi `./install.sh` với credential production. Hãy giải thích đường tấn công và đề xuất cách promotion artifact đáng tin cậy sau merge.

### Bài 6 — Thiết kế rollback không làm lộ secret

Một deployment từ main đã qua approval gặp lỗi ở host canary. Hãy xác định sự kiện dừng rollout, cách kiểm tra log an toàn, cách dùng artifact cũ đã xác minh và các bước thu hồi credential nếu log chứa dữ liệu nhạy cảm. Vì sao không nên bật `-vvvv` và `--diff` bừa bãi trên production?

### Câu hỏi ôn tập

1. Vì sao `ansible-lint` trên mã PR vẫn phải chạy trên runner cô lập?
2. Repo secret khác environment secret ở điểm kiểm soát truy cập?
3. Vì sao `pull_request_target` + checkout PR head + chạy lệnh là mẫu nguy hiểm?
4. `workflow_run` có tự động làm artifact PR trở nên đáng tin không?
5. `GITHUB_TOKEN` chỉ đọc đã đủ an toàn nếu runner có SSH key production chưa?
6. Vault bảo vệ secret trong Git có ngăn người có vault password và quyền chạy lệnh giải mã không?
7. Khi nào nên cấp `id-token: write` và cần điều kiện gì ở cloud?
8. Vì sao deployment job nên lấy commit đã hợp nhất vào protected main?
9. Cần bảo vệ thêm những file nào ngoài `.github/workflows/`?
10. Khác biệt giữa approval chạy PR CI và approval cấp production credential là gì?

**Gợi ý đáp án:** (1) lint có thể tải/đánh giá plugin/dependency; (2) environment secret chỉ đến job tham chiếu environment sau các protection rules áp dụng; (3) quyền cao chạy mã attacker; (4) không; (5) chưa, còn credential/mạng của runner; (6) không; (7) chỉ job trusted cần OIDC, có trust policy giới hạn repo/ref/environment; (8) vì commit đã qua quy trình review/merge; (9) inventory, ansible.cfg, requirements, scripts, plugins và roles; (10) một bước chỉ cho mã chưa duyệt chạy trong môi trường hạn chế, bước kia cho trusted deployment tiếp cận tài nguyên production.

## 21. Tóm tắt và nguyên tắc hành động

**Không cấp quyền production cho mã PR chưa được tin cậy.** Điều này bao gồm secret, vault password, SSH key, cloud role, quyền ghi repository và **đường mạng từ runner tới production**.

Một kiến trúc phù hợp thường có hai lớp pipeline: **PR validation không có đặc quyền**, và **deployment chỉ từ mã đã hợp nhất vào nhánh được bảo vệ** với environment gate, runner riêng, quyền tối thiểu, dependency được kiểm soát và kiểm tra kết quả trên canary. Đừng biến `pull_request_target`, `workflow_run`, artifact hoặc cache thành cầu nối để thực thi mã PR với quyền production.

Ansible Vault bảo vệ ciphertext ở nơi lưu trữ; `no_log` và masking bảo vệ một phần output. Ranh giới bảo vệ quan trọng nhất vẫn là **mã nào được phép chạy trong ngữ cảnh chứa credential**. Thiết kế tốt bắt đầu bằng cách không đặt credential vào ngữ cảnh không đáng tin, thay vì hy vọng che được nó sau khi mã đã chạy.

## Tài liệu chính thức tham khảo

- [GitHub Actions — Secure use reference](https://docs.github.com/en/actions/reference/security/secure-use): cách xử lý code chưa tin cậy, giới hạn token, runners, dependency, cache và artifact.
- [GitHub Actions — Securely using pull_request_target](https://docs.github.com/en/actions/reference/security/securely-using-pull_request_target): sự khác nhau giữa `pull_request` và `pull_request_target`, các mẫu checkout nguy hiểm và bảo vệ mặc định.
- [GitHub Actions — Using secrets in workflows](https://docs.github.com/en/actions/how-tos/write-workflows/choose-what-workflows-do/use-secrets): cách cấp secret, giới hạn cho fork PR, OIDC và masking.
- [GitHub Actions — Managing environments](https://docs.github.com/en/actions/how-tos/deploy/configure-and-manage-deployments/manage-environments): environment secrets, protection rules, approval và giới hạn nhánh deployment.
- [GitHub Actions — Compromised runners](https://docs.github.com/en/actions/concepts/security/compromised-runners): rủi ro khi job không tin cậy có quyền truy cập vào runner hoặc network.
- [GitHub Actions — OpenID Connect reference](https://docs.github.com/en/actions/reference/security/oidc): claims, subject format và điều kiện cấp cloud identity.
- [Ansible — Ansible Vault](https://docs.ansible.com/projects/ansible/latest/vault_guide/vault.html): mã hóa data at rest và giới hạn khi dữ liệu được giải mã.
- [Ansible — Check mode và diff mode](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_checkmode.html): phạm vi mô phỏng và nguy cơ lộ secret trong diff.
- [Ansible — Installing collections](https://docs.ansible.com/projects/ansible/latest/collections_guide/collections_installing.html): khai báo `requirements.yml`, ghim phiên bản và kiểm soát phụ thuộc.
