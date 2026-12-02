# Lưu bằng chứng chạy và thông tin phiên bản phụ thuộc

Trong một hệ thống tự động hóa cấu hình hạ tầng bằng Ansible, câu hỏi sau triển khai không chỉ là **“pipeline có xanh không?”**. Khi một máy gặp sự cố sau vài ngày, đội vận hành cần biết **playbook nào đã chạy, trên những host nào, lấy biến từ đâu, chạy bằng phiên bản Ansible/collection/role nào, bước nào thực sự thay đổi trạng thái và kết quả kiểm tra sau triển khai là gì**.

Nếu chỉ giữ thông báo “job thành công”, rất khó tái lập lỗi hoặc phân biệt lỗi từ thay đổi cấu hình, thay đổi collection, inventory, gói hệ thống hay bí mật được xoay vòng. Vì vậy, mỗi lần chạy trong CI/CD nên sinh một **bộ bằng chứng chạy (*run evidence*)** có phạm vi rõ ràng, có dấu vết phiên bản và được lưu với chính sách truy cập, thời hạn và bảo mật phù hợp.

Bài học thuộc chương **Tích hợp CI/CD** của module Ansible, nối kiến thức về inventory, SSH/WinRM, playbook, module, Jinja2, roles, collections, Vault, `--check` và quản lý nhiều máy nhất quán.

Mục tiêu của bài học là xây dựng được quy trình **ghi nhận → kiểm tra → lưu trữ → tra cứu → sử dụng lại bằng chứng** để hỗ trợ audit, điều tra sự cố và quyết định nâng cấp/rollback mà không lộ secret.

## 1. Bằng chứng chạy khác với việc pipeline thành công

Một job CI có thể kết thúc mã 0 nhưng vẫn chưa chứng minh hệ thống đã đạt trạng thái đúng:

- Ansible có thể đã chạy trên **nhóm host sai** vì inventory hoặc `--limit` sai.
- Playbook có thể thành công dù một điều kiện `when` làm các task quan trọng bị skip.
- Task template báo `ok` nhưng dịch vụ chưa reload; endpoint ứng dụng chưa sẵn sàng.
- Package đã cài đặt, nhưng phiên bản của collection trên runner khác phiên bản đã kiểm thử.
- Job có thể dùng secret của môi trường khác hoặc load thêm biến qua extra vars.
- `ignore_errors` hoặc `rescue` có thể khiến một lỗi tác vụ không làm cả job thất bại.

Vì thế, bằng chứng nên trả lời **ai/cái gì/ở đâu/khi nào/bằng phiên bản nào/kết quả ra sao**, chứ không chỉ lưu ảnh chụp màn hình pipeline.

| Nhóm bằng chứng | Câu hỏi trả lời | Ví dụ |
| --- | --- | --- |
| **Nguồn chạy** | Mã nguồn nào? | Commit SHA, branch/tag, mã yêu cầu thay đổi |
| **Ngữ cảnh chạy** | Job nào, ai phê duyệt, môi trường nào? | CI run ID, staging, canary |
| **Công cụ và phụ thuộc** | Những phiên bản nào thực thi? | Ansible Core, Python, collections, roles, runner image |
| **Phạm vi** | Những host nào được chọn? | Inventory source, `--list-hosts`, giới hạn canary |
| **Tác động** | Task nào thay đổi hoặc bị lỗi? | Task results, `PLAY RECAP`, changed/failed/skipped |
| **Kiểm chứng** | Sau chạy hệ thống có đúng không? | Health check, smoke test, kết quả kiểm thử idempotence |
| **Artifact và tính toàn vẹn** | Có thể đối chiếu đúng bộ bằng chứng không? | Checksum SHA-256, nơi lưu, thời hạn |

Đừng nhầm **bằng chứng quan sát được** với **đảm bảo tuyệt đối**. Log phản ánh những gì công cụ đã báo cáo; muốn khẳng định ứng dụng hoạt động cần phép kiểm chứng trạng thái thực tế, và muốn khẳng định artifact đáng tin cần kiểm soát nguồn tạo, quyền ghi và cơ chế xác thực phù hợp.

## 2. Sơ đồ chuỗi bằng chứng trong CI/CD

Một quy trình tham khảo:

```mermaid
flowchart TD
    A["Commit / Pull request"] --> B["Kiểm tra cú pháp, lint, inventory"]
    B --> C["Cài phụ thuộc từ bản đã chốt"]
    C --> D["Ghi metadata và phiên bản thực tế"]
    D --> E["Check mode và triển khai được phê duyệt"]
    E --> F["Lưu exit code, task results, recap"]
    F --> G["Kiểm tra health / trạng thái cuối"]
    G --> H["Rà soát dữ liệu nhạy cảm"]
    H --> I["Upload artifact có quyền và thời hạn"]
    I --> J["Tra cứu khi audit, sự cố hoặc rollback"]
```

Mọi giai đoạn có thể thất bại, vì vậy nên giữ **bằng chứng tối thiểu ngay cả khi job thất bại**. Chẳng hạn nếu cài collection lỗi, kết quả đó cũng cần có commit, file yêu cầu phiên bản và thông báo lỗi; không được báo thành công giả chỉ vì job thu thập bằng chứng chạy sau cùng hoàn thành.

### Những dữ liệu tối thiểu nên có trong mỗi lần chạy

Một bộ bằng chứng đủ dùng thường bao gồm:

1. **Mã định danh:** CI run ID, thời gian bắt đầu/kết thúc theo UTC, commit SHA và môi trường.
2. **Nguồn/cấu hình thực thi:** tên playbook, inventory nguồn, loại thao tác (syntax-check, check hay apply), tham số giới hạn host và chiến lược batch.
3. **Phiên bản trên controller:** `ansible --version`, Python runtime và danh sách collection/role đã cài.
4. **Dấu vết dependency:** nội dung hoặc checksum của file requirements/lock đã được review; đường dẫn và nguồn artifact được phê duyệt.
5. **Kết quả:** exit code, tình trạng kết nối host, task changed/failed/skipped, phần recap và kết quả health.
6. **Chính sách lưu trữ:** đường dẫn artifact, phân quyền, hạn lưu giữ và liên kết tới deployment/change request.

Không nhất thiết lưu tất cả facts hoặc toàn bộ biến inventory. Những dữ liệu đó có thể chứa IP nội bộ, hostname, user name hoặc secret, trong khi không giúp ích trực tiếp cho việc chứng minh lần chạy.

## 3. Phiên bản nào phải được ghi nhận?

Trong Ansible, **phiên bản playbook và phiên bản công cụ không phải cùng một thứ**.

| Thành phần | Vì sao quan trọng? | Cách ghi nhận gợi ý |
| --- | --- | --- |
| Commit mã nguồn | Xác định playbook, role nội bộ, template, inventory được review | `git rev-parse HEAD` |
| Ansible Core | Ảnh hưởng cú pháp và hành vi module/engine | `ansible --version` |
| Python/controller runtime | Ảnh hưởng plugin, thư viện client và cách thực thi | `python3 --version`, thông tin runner/image |
| Collections | Chứa module và plugin ngoài `ansible.builtin` | `ansible-galaxy collection list` |
| Roles độc lập | Chứa logic tái sử dụng lấy từ Galaxy/Git | `ansible-galaxy role list` và requirements đã chốt |
| Python dependencies | Ví dụ thư viện kết nối WinRM, cloud SDK, Kubernetes client | Lockfile/pinned requirements và môi trường đã cài |
| Inventory/source | Quyết định host và biến theo môi trường | File/plugin inventory, commit, scope |
| Artifact ứng dụng | Xác định chính xác ứng dụng mà Ansible triển khai | Image digest, package checksum, release ID |
| OS/runner image | Ảnh hưởng executable và môi trường chạy controller | ID image, VM runner hoặc phiên bản base image |

**Không ghi mỗi `ansible --version` rồi coi tất cả dependency đã được chốt.** Phiên bản Ansible Core không mô tả đầy đủ collection bên ngoài; collection có vòng đời và version riêng.

Một bộ lệnh thu thập không sửa máy đích:

```bash
mkdir -p evidence

git rev-parse HEAD > evidence/commit.txt
git status --short > evidence/worktree-status.txt
ansible --version > evidence/ansible-version.txt
python3 --version > evidence/python-version.txt 2>&1
ansible-galaxy collection list > evidence/collections.txt
ansible-galaxy role list > evidence/roles.txt
```

Các lệnh trên chạy **trên controller**, không kết nối tới host đích. File `worktree-status.txt` giúp phát hiện job chạy từ workspace có thay đổi chưa commit. Với CI, thông thường nên yêu cầu workspace sạch hoặc chỉ sử dụng artifact mã nguồn bất biến từ commit đã chọn.

**Cảnh báo về đường dẫn:** output `ansible --version` và `ansible-galaxy collection list` có thể chứa đường dẫn cài đặt hoặc thông tin nội bộ của runner. Chỉ lưu trong hệ thống artifact được cấp quyền, không đăng công khai nếu có dữ liệu nhận dạng hạ tầng.

### 3.1. “Phiên bản yêu cầu” và “phiên bản đã cài” là hai bằng chứng khác nhau

File requirements trả lời **“pipeline dự định dùng bản nào?”**. Danh sách sau cài đặt trả lời **“môi trường thực tế nhìn thấy bản nào?”**.

Ví dụ một file `requirements.yml`:

```yaml
---
collections:
  - name: ansible.posix
    version: "==2.0.0"
```

Ví dụ một file `ci/requirements-tools.txt`:

```text
ansible-core==2.19.0
```

Các số phiên bản này **chỉ minh họa cách chốt phiên bản**; phải chọn bộ phiên bản đã được kiểm thử và còn phù hợp với chính sách hỗ trợ của tổ chức. Chốt trực tiếp `ansible-core` chưa tự khóa toàn bộ thư viện Python bắc cầu; nếu yêu cầu tái lập cao, sử dụng lockfile có hashes hoặc image controller được build và kiểm chứng.

Cài collection vào đường dẫn dự án:

```bash
ansible-galaxy collection install \
  -r requirements.yml \
  -p ./.ansible/collections
```

Nếu collection đã tồn tại trong một đường dẫn có độ ưu tiên cao hơn, playbook vẫn có thể nạp nhầm phiên bản. Vì vậy cần cố định `ANSIBLE_COLLECTIONS_PATH` hoặc cấu hình path được tổ chức quy định, rồi kiểm tra `ansible-galaxy collection list` trong **chính môi trường chạy playbook**.

### 3.2. Roles độc lập và roles bên trong collection

Với role đóng gói trong collection, ví dụ `acme.platform.os_baseline`, phiên bản collection `acme.platform` chính là mốc phát hành chứa role đó.

Với role cài từ Galaxy/Git bên ngoài collection, nên dùng file yêu cầu riêng và ghi nguồn/version đã chốt. Không xem tên role là đủ bằng chứng khi version đang tự trôi theo branch.

```yaml
# requirements-roles.yml — minh họa một role được quản lý riêng
---
roles:
  - name: os_baseline
    src: https://git.example.invalid/platform/os-baseline.git
    scm: git
    version: v1.4.2
```

`git.example.invalid` là địa chỉ minh họa. Thẻ `v1.4.2` chỉ tái lập đáng tin khi repository không cho phép di chuyển tag; tốt hơn là đối chiếu commit thực tế và sử dụng commit bất biến khi cần. Đối với phụ thuộc private, credential phải được cấp riêng trong CI, không nhúng token vào URL được lưu cùng bằng chứng.

## 4. Thiết kế thư mục artifact cho một lần chạy

Bộ artifact nên có **cấu trúc cố định** để dễ tự động tra cứu:

```text
evidence/
├── run-metadata.txt
├── commit.txt
├── worktree-status.txt
├── ansible-version.txt
├── python-version.txt
├── collections.txt
├── roles.txt
├── requirements-sha256.txt
├── target-scope.txt
├── syntax-check.log
├── execution.log
├── result.txt
└── health-result.txt
```

Không phải job nào cũng tạo đủ tất cả file; ví dụ nếu syntax-check thất bại, `execution.log` có thể không tồn tại. Chính vì vậy `result.txt` hoặc metadata của CI phải phân biệt **giai đoạn nào đã chạy, giai đoạn nào chưa chạy**.

Tên file không có ý nghĩa an ninh tự thân. Nếu artifact chứa danh sách host/địa chỉ nội bộ, phải giới hạn người xem; nếu chứa secret dù vô tình, cần xử lý như một sự cố bí mật thay vì chỉ giảm thời gian lưu trữ.

### Metadata nên biểu diễn thế nào?

Một bản ghi logic tối thiểu (giá trị dưới đây chỉ để minh họa):

```yaml
run_id: staging-1042
started_at_utc: "2026-11-20T03:45:00Z"
environment: staging
commit: 0123456789abcdef0123456789abcdef01234567
playbook: playbooks/deploy.yml
inventory_source: inventories/staging/hosts.yml
scope: staging-canary
mode: apply
ansible_core_version: "2.19.0"
collections_manifest: collections.txt
requirements_digest_file: requirements-sha256.txt
exit_code: 0
health_result: passed
```

Những giá trị như `exit_code`, `health_result` phải được **lấy từ kết quả thực thi**, không tự điền “passed” trước khi chạy. Số phiên bản và ngày tháng là giá trị mẫu, không đại diện cho hạ tầng nào đã được triển khai.

Nếu nền tảng CI cung cấp run ID, link job, người phê duyệt hoặc deployment ID, hãy liên kết thay vì sao chép mọi dữ liệu nhạy cảm. Cần một định danh chung để nối **thay đổi mã → lần chạy → artifact → tình trạng host**.

## 5. Ghi log thực thi và giữ đúng mã thoát

Để thu log, có thể redirect stdout/stderr vào file. Ví dụ trên **runner Linux được phép kết nối tới staging**, với secret đã được cấp an toàn:

```bash
mkdir -p evidence

set +e
ansible-playbook \
  -i inventories/staging/hosts.yml \
  playbooks/deploy.yml \
  --limit staging-canary \
  > evidence/execution.log 2>&1
rc=$?
set -e

printf 'exit_code=%s\n' "$rc" > evidence/result.txt
exit "$rc"
```

Cách viết này giữ lại file log cả khi playbook thất bại, đồng thời **không biến lỗi triển khai thành kết quả CI thành công**. Một pipeline không nên chỉ chạy `ansible-playbook ... || true` rồi upload artifact: thao tác đó có thể làm mất tín hiệu thất bại.

Lưu ý: việc redirect log không tự động xóa secret. Ansible có thể in thông tin task, host, message lỗi hoặc diff; các tác vụ nhạy cảm phải được thiết kế trước để tránh tiết lộ. Nếu job đã ghi secret vào log, cần thu hồi/đổi secret và xử lý artifact theo quy trình sự cố.

### Cách đọc `PLAY RECAP`

Ví dụ:

```text
PLAY RECAP ***************************************************************
staging-api-01 : ok=24 changed=3 unreachable=0 failed=0 skipped=2 rescued=0 ignored=0
staging-api-02 : ok=24 changed=0 unreachable=0 failed=0 skipped=2 rescued=0 ignored=0
```

Các con số trên chỉ là ví dụ. Chúng giúp trả lời **host nào có thay đổi**, nhưng không phải “chứng nhận” rằng mọi thay đổi đều đúng. `skipped` có thể là điều kiện hợp lệ hoặc làm thiếu một bước quan trọng. `rescued`, `ignored` có thể che đi lỗi đã được xử lý/bỏ qua có chủ đích; cần đọc task chi tiết.

Để dùng kết quả trong hệ thống báo cáo tự động, có thể cấu hình callback/event output được tổ chức chuẩn hóa để có **dữ liệu có cấu trúc**. Việc parse log văn bản bằng biểu thức chính quy dễ hỏng khi phiên bản Ansible, callback plugin hoặc định dạng log thay đổi. Nếu dùng AWX/Automation Controller hoặc runner có event artifact, cần hiểu các trường event và chính sách retention của nền tảng đó.

## 6. Ghi nhận phạm vi host mà không lộ quá nhiều dữ liệu

Trước khi chạy, có thể kiểm tra phạm vi:

```bash
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/deploy.yml --list-hosts \
  > evidence/target-scope.txt
```

Điều này giúp phát hiện việc dùng nhầm inventory hoặc phạm vi `--limit`. **Nếu lệnh triển khai thật có `--limit staging-canary`**, lệnh lưu phạm vi cũng phải dùng **chính cùng giới hạn đó**:

```bash
ansible-playbook -i inventories/staging/hosts.yml \
  playbooks/deploy.yml \
  --limit staging-canary --list-hosts \
  > evidence/target-scope.txt
```

Không lưu một danh sách host rộng hơn rồi coi đó là bằng chứng phạm vi thực tế. Bên cạnh tên inventory, lưu cả loại inventory (tĩnh hay plugin động), commit/config nguồn và thời điểm lấy snapshot.

**Với inventory động:** host có thể tăng/giảm giữa lúc liệt kê và lúc chạy. Khi yêu cầu kiểm toán chặt, cần cơ chế snapshot/đóng băng phạm vi host hoặc lấy dữ liệu sự kiện thực thi thực tế thay vì coi danh sách `--list-hosts` là bằng chứng duy nhất.

Không nên mặc định lưu toàn bộ output `ansible-inventory --list` vì có thể chứa host vars, thông tin cấu hình nội bộ hoặc dữ liệu nhạy cảm. Dùng danh sách host đã lọc và metadata tối thiểu phù hợp quyền người xem.

## 7. Ghi lại checksum và đối chiếu artifact

Checksum SHA-256 giúp phát hiện file thay đổi sau khi được tạo:

```bash
sha256sum requirements.yml ci/requirements-tools.txt \
  > evidence/requirements-sha256.txt
```

Có thể tính checksum của artifact ứng dụng và gắn với lần triển khai:

```bash
sha256sum dist/demo-api-1.2.3.tar.gz \
  > evidence/application-sha256.txt
```

Lệnh thứ hai giả định artifact thật đã có và được dùng trong job. Nếu triển khai container image, nên ghi **image digest** đã được resolve thay vì chỉ tag có thể thay đổi.

**Checksum không đủ để chứng minh tính xác thực.** Nếu kẻ tấn công thay cả artifact lẫn checksum trong cùng nơi lưu, phép so sánh vẫn có thể khớp. Đối với chuỗi cung ứng có rủi ro cao, nên kết hợp với chữ ký số/provenance, artifact storage bất biến, chính sách quyền và liên kết tới build đã được phê duyệt.

### Không lưu bí mật trong file requirements

Một file lock hoặc output dependency đôi khi có URL private registry chứa token nếu cấu hình sai. Hãy sử dụng credential thông qua secret store, không nhúng trong URL đã commit. Nếu định thu `pip freeze`, cần rà soát đầu ra trước khi upload vì các dependency dạng VCS/direct URL có thể vô tình chứa thông tin xác thực hoặc đường dẫn nhạy cảm.

## 8. Ví dụ workflow CI: lưu bằng chứng cả khi triển khai thất bại

Ví dụ dưới đây sử dụng **GitHub Actions** để minh họa ý tưởng. Bạn có thể chuyển cùng nguyên tắc sang GitLab CI, Jenkins hoặc hệ thống khác.

### Các giả định của ví dụ

- Repository có `playbooks/deploy.yml`, `requirements.yml`, `ci/requirements-tools.txt` và inventory `inventories/staging/hosts.yml`.
- Môi trường staging có nhóm `staging-canary` hợp lệ và playbook đã được review.
- Runner `self-hosted` có kết nối tới staging, có tài khoản SSH/WinRM được cấp quyền **qua cơ chế an toàn**. Ví dụ **không cấu hình việc cấp SSH key**, vì cách cấp phụ thuộc hạ tầng.
- Biến secret `ANSIBLE_VAULT_PASSWORD` đã được thiết lập trong kho bí mật của CI; workflow không in giá trị này.
- Runner đáng tin cậy, có Python 3, công cụ `sha256sum` và `bash`. Quyền người dùng và bước phê duyệt môi trường staging phải được cấu hình ở repository.
- Ví dụ chỉ chạy khi kích hoạt thủ công (`workflow_dispatch`). Không tự cho phép mọi pull request không tin cậy gọi tới runner có credential triển khai.

**`.github/workflows/ansible-staging.yml`**

```yaml
name: ansible-staging-evidence

on:
  workflow_dispatch:

permissions:
  contents: read

jobs:
  deploy-staging:
    runs-on: [self-hosted, linux, ansible-staging]
    environment: staging
    timeout-minutes: 45

    env:
      ANSIBLE_COLLECTIONS_PATH: ${{ github.workspace }}/.ansible/collections
      ANSIBLE_HOST_KEY_CHECKING: "True"

    steps:
      - name: Checkout nguồn đã chọn
        uses: actions/checkout@v4
        with:
          persist-credentials: false

      - name: Cài phiên bản công cụ và collection đã khai báo
        shell: bash
        run: |
          python3 -m venv .venv
          . .venv/bin/activate
          python -m pip install -r ci/requirements-tools.txt
          ansible-galaxy collection install \
            -r requirements.yml -p ./.ansible/collections

      - name: Thu metadata không nhạy cảm
        shell: bash
        run: |
          . .venv/bin/activate
          mkdir -p evidence
          git rev-parse HEAD > evidence/commit.txt
          git status --short > evidence/worktree-status.txt
          ansible --version > evidence/ansible-version.txt
          python --version > evidence/python-version.txt 2>&1
          ansible-galaxy collection list \
            -p ./.ansible/collections > evidence/collections.txt
          sha256sum requirements.yml ci/requirements-tools.txt \
            > evidence/requirements-sha256.txt
          printf 'environment=staging\nlimit=staging-canary\n' \
            > evidence/run-metadata.txt

      - name: Tạo file mở khóa Vault tạm thời
        shell: bash
        env:
          VAULT_PASSWORD: ${{ secrets.ANSIBLE_VAULT_PASSWORD }}
        run: |
          test -n "$VAULT_PASSWORD"
          umask 077
          printf '%s' "$VAULT_PASSWORD" \
            > "$RUNNER_TEMP/ansible-vault-pass"

      - name: Kiểm tra phạm vi và cú pháp
        shell: bash
        run: |
          . .venv/bin/activate
          ansible-playbook -i inventories/staging/hosts.yml \
            playbooks/deploy.yml --limit staging-canary \
            --vault-password-file "$RUNNER_TEMP/ansible-vault-pass" \
            --list-hosts > evidence/target-scope.txt
          ansible-playbook -i inventories/staging/hosts.yml \
            playbooks/deploy.yml --limit staging-canary \
            --vault-password-file "$RUNNER_TEMP/ansible-vault-pass" \
            --syntax-check \
            > evidence/syntax-check.log 2>&1

      - name: Triển khai canary và giữ mã thoát
        shell: bash
        run: |
          . .venv/bin/activate
          set +e
          ansible-playbook -i inventories/staging/hosts.yml \
            playbooks/deploy.yml --limit staging-canary \
            --vault-password-file "$RUNNER_TEMP/ansible-vault-pass" \
            > evidence/execution.log 2>&1
          rc=$?
          set -e
          printf 'exit_code=%s\n' "$rc" > evidence/result.txt
          exit "$rc"

      - name: Xóa mật khẩu Vault tạm thời
        if: always()
        shell: bash
        run: |
          if test -f "$RUNNER_TEMP/ansible-vault-pass"; then
            rm -f "$RUNNER_TEMP/ansible-vault-pass"
          fi

      - name: Lưu bằng chứng dù job thất bại
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: ansible-staging-${{ github.run_id }}
          path: evidence/
          retention-days: 14
          if-no-files-found: warn
```

Các bản `@v4` trong ví dụ là **mốc minh họa** và cần được đội vận hành kiểm tra/chốt theo chính sách chuỗi cung ứng đang áp dụng. Với pipeline có quyền truy cập hạ tầng nhạy cảm, cân nhắc ghim action bằng commit SHA đã kiểm duyệt và quản lý cập nhật định kỳ.

### Giải thích những điểm có chủ đích

1. **Nguồn code xác định:** job checkout commit tương ứng với lần chạy; `commit.txt` là định danh để đối chiếu.
2. **Dependency rõ ràng:** `requirements-tools.txt` và `requirements.yml` khai báo bản yêu cầu; `collections.txt` ghi bản có trong đường dẫn cài của job.
3. **Phạm vi đúng:** `--list-hosts` và lệnh triển khai đều sử dụng `--limit staging-canary`.
4. **Vault không ở artifact:** file password nằm trong `RUNNER_TEMP` với quyền hạn chế và được xóa sau chạy; giá trị secret không được ghi vào repository.
5. **Thất bại được báo đúng:** lệnh chạy Ansible lưu `rc` và `exit "$rc"`, không nuốt lỗi.
6. **Có bằng chứng khi fail:** bước upload dùng `if: always()`; nếu không tới bước triển khai, artifact chỉ có những file đã được sinh ở các bước trước.
7. **Có hạn lưu:** `retention-days` giới hạn thời gian artifact được hệ thống CI giữ; quyền đọc vẫn phải cấu hình riêng.

**Hạn chế của ví dụ:** runner có thể còn lưu file hoặc log trong workspace nếu cơ chế cleanup không được cấu hình đầy đủ. Với runner self-hosted, cần chính sách dọn workspace giữa job, credential tạm thời và cô lập job. `rm` file password không thay thế cơ chế bảo vệ host hoặc bảo đảm xóa dữ liệu khỏi mọi bản sao lưu.

### Một điều kiện bảo mật quan trọng

Workflow chủ động lưu `execution.log`. Nó **chỉ an toàn khi playbook và callback được thiết kế không tiết lộ secret**. Với task xử lý password, token hoặc file nhạy cảm, dùng `no_log: true` khi phù hợp, không in `register` chứa secret qua `debug`, không đưa `--diff` vào log triển khai nhạy cảm và rà soát cả thông báo lỗi module.

Nếu chính sách tổ chức không cho phép giữ log thô, thay bằng **bản tổng hợp tối thiểu đã được lọc** hoặc event record có trường cho phép. Không coi việc che chuỗi theo regex sau khi log đã ghi là biện pháp bảo vệ duy nhất.

## 9. Bằng chứng nào cần lưu sau bước kiểm tra sức khỏe?

Ansible có thể báo task chạy thành công nhưng application chưa sẵn sàng. Vì thế quy trình tốt nên có **một bước hậu kiểm độc lập**.

Ví dụ task health HTTP chạy trên host ứng dụng:

```yaml
- name: Kiểm tra API đã sẵn sàng sau triển khai
  ansible.builtin.uri:
    url: "http://127.0.0.1:{{ api_port }}/health"
    status_code: 200
    return_content: false
  register: api_health
  retries: 8
  delay: 2
  until: api_health.status == 200
```

Đặt task trong `post_tasks` sau các role/handler phù hợp để health check diễn ra khi cấu hình đã được áp dụng. Không lưu nguyên response nếu có header/token nhạy cảm. Đối với ứng dụng chỉ truy cập được qua load balancer, cân nhắc thêm **health check từ góc nhìn người dùng** thay vì chỉ gọi loopback của host.

Kết quả health nên được gắn vào deployment ID. Ví dụ:

```yaml
health_result:
  component: demo-api
  environment: staging
  scope: staging-canary
  expected_status: 200
  observed_status: 200
  result: passed
```

Đây là **minh họa cấu trúc dữ liệu**, không phải kết quả thực thi. Giá trị `observed_status` và `result` phải lấy từ phép thử đã chạy. Nếu health không đạt, phải báo thất bại đúng cấp độ; không tự động đổi nhãn thành passed vì Ansible vừa có `failed=0`.

## 10. Dữ liệu nhạy cảm: không phải thứ gì ghi được cũng nên lưu

Một số nguồn rò rỉ phổ biến:

- `ansible-inventory --list` có thể chứa biến host/group nội bộ.
- `-e password=...` để lộ secret qua command line, lịch sử shell hoặc log.
- `--diff` có thể in file cấu hình chứa token.
- `debug: var=...` có thể xuất nội dung của `register` hoặc facts chứa secret.
- Exception trace từ plugin cloud, URL private registry hoặc command có thể chứa credential.
- File environment, key SSH, file mở khóa Vault hoặc `ansible.cfg` có token không nên nằm trong artifact.

Quy tắc thực hành:

| Dữ liệu | Có nên lưu? | Cách xử lý |
| --- | --- | --- |
| Commit SHA, CI run ID, thời gian | Có | Lưu nguyên giá trị, liên kết đến job |
| Version Ansible/collection | Có, với quyền phù hợp | Rà soát đường dẫn và thông tin nội bộ |
| Số host, kết quả thay đổi theo host | Thường có | Giới hạn người xem; chỉ lưu tên host cần thiết |
| Inventory đầy đủ kèm secret | Không | Lưu nguồn/commit và host scope tối thiểu |
| Vault password, token, SSH private key | Không | Secret manager, tmp file/identity tạm thời |
| Diff file có secret | Không | `no_log`, tắt diff task nhạy cảm |
| Health status tổng hợp | Có | Lưu kết quả và correlation ID, tránh response nhạy cảm |
| Log thô | Tùy chính sách | Phân quyền, giới hạn thời hạn và xử lý sự cố rò rỉ |

### `no_log` có tác dụng gì?

`no_log: true` hạn chế output nhạy cảm của một task trong kết quả Ansible thông thường:

```yaml
- name: Ghi cấu hình chứa credential
  ansible.builtin.template:
    src: secret-config.j2
    dest: /etc/demo-api/secret.conf
    owner: root
    group: root
    mode: "0600"
  no_log: true
```

Điều đó không bảo vệ secret nếu bạn đã in nó ở **task khác**, trong lệnh shell, log của ứng dụng hoặc file artifact. Không được xem `no_log` như một cơ chế kiểm soát quyền thay cho Vault và secret store.

Nếu cần audit trạng thái file nhạy cảm, lưu metadata không nhạy cảm như “cấu hình đã cập nhật” và checksum theo chính sách, không ghi nội dung file. Bản thân checksum của secret giá trị nhỏ cũng có thể làm lộ thông tin qua đoán giá trị, nên phải đánh giá dữ liệu cụ thể trước khi lưu.

## 11. Phân biệt audit evidence, log vận hành và dữ liệu để rollback

Ba loại tài liệu có quan hệ nhưng không giống nhau:

| Loại | Mục đích | Ví dụ |
| --- | --- | --- |
| **Bằng chứng chạy** | Chứng minh phiên bản, phạm vi, tác vụ và kết quả trong một lần chạy | Commit, version, recap, health |
| **Log vận hành** | Điều tra tiến trình/service sau triển khai | Journald, Windows Event Log, application logs |
| **Đầu vào/artefact rollback** | Khôi phục một phiên bản đã được kiểm thử | Release package, image digest, file config được quản lý, backup |

Có bằng chứng chạy **không đồng nghĩa có thể rollback**. Một playbook có thể thay database schema, tạo user, chỉnh disk hoặc xoay secret. Quay lại commit cũ chưa chắc hoàn nguyên trạng thái dữ liệu.

Để hỗ trợ rollback, bằng chứng cần liên kết tới:

- Phiên bản ứng dụng và artifact checksum/digest được triển khai.
- Phiên bản playbook/role/collection tương thích với artifact đó.
- Biến và inventory của môi trường, nhưng **không sao lưu secret dạng rõ**.
- Kết quả health và kế hoạch bảo trì/khôi phục dữ liệu.
- Change request, phê duyệt hoặc bản phát hành đã được xác nhận ổn định.

### Ví dụ điều tra sự cố

Giả sử lúc 10:20 một host staging bắt đầu trả HTTP 500. Đội vận hành có thể:

1. Tìm deployment ID gần thời điểm đó.
2. Đối chiếu commit và version collection trong artifact.
3. Xem host nào có `changed>0` và task/template nào tác động.
4. Kiểm tra health ngay sau deploy và log vận hành sau thời điểm đó.
5. So sánh với lần triển khai trước thành công cùng môi trường.
6. Quyết định rollback artifact/config hoặc xử lý nguyên nhân khác, đồng thời lưu kết quả kiểm chứng sau khắc phục.

Không nên chỉ dựa vào một dòng “Deploy succeeded”, vì lỗi có thể do dependency ngoài, dịch vụ downstream hoặc thay đổi ngoài Ansible.

## 12. Retention, quyền truy cập và tính toàn vẹn

Bằng chứng chạy có giá trị khi người được phép có thể tìm thấy nó **đúng lúc và đúng phiên bản**, đồng thời người không được phép không thể đọc hoặc sửa.

Một chính sách lưu trữ nên trả lời:

- Artifact được lưu **ở đâu**? Trong CI, object storage, hệ thống audit hay Automation Controller?
- **Ai có quyền đọc?** Developer, SRE, security, auditor và nhóm quản lý môi trường có quyền khác nhau không?
- **Ai có quyền ghi/xóa?** Có tách khỏi người triển khai và quản trị hệ thống không?
- **Giữ bao lâu?** Staging, production và bản chạy liên quan sự cố có thời hạn khác nhau không?
- Có yêu cầu **artifact bất biến, versioning, chữ ký hoặc retention hold** không?
- Có quy định **ẩn host/IP nội bộ, bí mật, dữ liệu cá nhân** trước khi chuyển sang hệ thống tập trung không?

Ví dụ chính sách minh họa:

| Môi trường | Bằng chứng ưu tiên | Thời hạn minh họa | Phân quyền |
| --- | --- | --- | --- |
| Development | Tóm tắt job, phiên bản và lỗi | 7 ngày | Nhóm phát triển |
| Staging | Log đã kiểm soát và health test | 14 ngày | Development + vận hành |
| Production | Metadata, approval, task events, checksum và health | 90 ngày hoặc theo chính sách | Nhóm được ủy quyền, có audit |

Các mốc 7/14/90 ngày chỉ để minh họa cách phân tầng; phải dùng yêu cầu pháp lý, nội bộ và chính sách bảo mật thực tế để quyết định. Dữ liệu liên quan sự cố cần cơ chế bảo toàn theo quy trình điều tra, không tự xóa theo retention thông thường khi đã có yêu cầu lưu giữ.

## 13. Các lỗi thường gặp khi lưu bằng chứng CI/CD

| Dấu hiệu | Nguyên nhân thường gặp | Cách khắc phục |
| --- | --- | --- |
| Pipeline xanh dù Ansible lỗi | Dùng `|| true` hoặc không trả đúng exit code | Lưu `rc` rồi `exit "$rc"` |
| Job thất bại nhưng không có log | Upload chỉ chạy khi success | Upload trong bước `always()` hoặc cơ chế finally tương đương |
| Không tái lập được lỗi | Chỉ lưu commit, không lưu version collection/runner | Pin và ghi **bản yêu cầu lẫn bản cài thực tế** |
| Artifact có danh sách host sai | `--list-hosts` không dùng cùng `--limit` | Dùng chung inventory/scope của lệnh apply |
| Tác vụ chạy collection không mong muốn | Nhiều collections path, version bị shadow | Kiểm tra path và `ansible-galaxy collection list` trên runner |
| Log chứa token hoặc password | `debug`/`--diff` hoặc task nhạy cảm không `no_log` | Sửa playbook và quy trình thu log, xoay secret bị lộ |
| Metadata ghi “passed” trước khi chạy | Giá trị được hardcode | Tạo từ exit code và health result thực |
| Log bị mất sau khi job kết thúc | Không upload hoặc retention quá ngắn | Chính sách artifact và liên kết từ deployment |
| Thử rollback nhưng artifact cũ không còn | Chỉ lưu log, không giữ bản build/digest | Gắn bằng chứng tới kho artifact/version đã phê duyệt |
| Job cài `latest` mỗi lần | Phụ thuộc động làm thay đổi kết quả | Pin dependency, lock và ghi môi trường thực thi |
| Có `changed=0` nhưng ứng dụng không hoạt động | Chỉ dựa vào recap, thiếu verify | Bổ sung health check và hậu kiểm trạng thái |
| Không biết ai triển khai | Không lưu run ID/approval/link change | Liên kết run metadata với hệ thống CI và quy trình phê duyệt |

## 14. Bài tập thực hành

**Bài 1 — Bộ bằng chứng tối thiểu.** Viết danh sách trường cần lưu cho một job Ansible triển khai lên staging: commit, inventory, host scope, controller version, collection version, lệnh thực thi, exit code, recap và health. Giải thích trường nào giúp tái lập lỗi.

**Bài 2 — Pin dependency.** Tạo `requirements.yml` cho một collection thử nghiệm với version đã chốt và file `ci/requirements-tools.txt` cho Ansible Core. Cài vào môi trường lab rồi lưu `ansible --version`, `ansible-galaxy collection list`; so sánh bản yêu cầu với bản thực tế.

**Bài 3 — Giữ mã lỗi.** Trên controller thử nghiệm, dùng một playbook cố ý thất bại an toàn. Chạy qua script ở mục 5, xác minh `execution.log` và `result.txt` tồn tại, đồng thời job trả exit code khác 0.

**Bài 4 — Giới hạn host.** Dùng inventory có nhóm staging và production giả lập. Gọi `--list-hosts --limit staging-canary`, lưu output rồi giải thích vì sao snapshot phạm vi phải khớp với lệnh triển khai thật.

**Bài 5 — Rà soát bí mật.** Xét một playbook dùng Vault và template chứa token giả lập. Xác định nơi `debug`, `register` và `--diff` có thể làm lộ giá trị; đề xuất cách ghi bằng chứng không chứa secret.

**Bài 6 — Artifact khi job thất bại.** Chạy pipeline CI trên môi trường lab có quyền phù hợp, chủ động làm hỏng cú pháp một playbook và kiểm tra artifact có được lưu dù job báo failed không. Phân biệt những file có thể chưa được tạo với kết quả “chạy thành công”.

**Bài 7 — Điều tra và rollback.** Giả sử bản triển khai mới gây HTTP 500. Từ hai bộ bằng chứng trước/sau, xác định commit, collection version, host affected, các task changed và health. Viết quyết định khắc phục, giải thích vì sao rollback mã cấu hình chưa chắc phục hồi dữ liệu.

### Câu hỏi tự đánh giá

1. Vì sao thông báo CI “success” không đủ làm bằng chứng trạng thái ứng dụng?
2. Tại sao cần lưu cả phiên bản trong requirements và danh sách collection đã cài?
3. `ansible --version` có mô tả toàn bộ module của collection bên ngoài không?
4. Vì sao phải lưu `--list-hosts` với cùng `--limit` của lệnh triển khai?
5. Làm sao giữ log khi playbook thất bại mà vẫn trả job status thất bại?
6. Khi nào `--diff` hoặc `debug` có thể khiến artifact vi phạm quy tắc bảo mật?
7. SHA-256 giúp kiểm tra điều gì và không chứng minh được điều gì?
8. `changed=0` và `failed=0` có chứng minh endpoint đã sẵn sàng không?
9. Phải ghi gì để đối chiếu một lần deploy với một lần build artifact?
10. Vì sao lưu evidence không tự tạo được khả năng rollback an toàn?

## Ghi nhớ

- **Bằng chứng chạy** cần nối được **commit, dependency, inventory/scope, thực thi, kết quả và health**, không chỉ lưu màu xanh/đỏ của pipeline.
- **Pin và ghi nhận phiên bản thực tế** của Ansible Core, collections, roles, Python/runner và artifact giúp việc điều tra, tái lập hoặc nâng cấp có căn cứ.
- **Giữ đúng exit code** của Ansible và upload artifact ngay cả khi job thất bại; không dùng cơ chế bỏ qua lỗi để làm pipeline báo thành công.
- **Bảo mật log và artifact:** tránh đưa secret, inventory nhạy cảm, token hoặc diff bí mật vào bằng chứng; dùng Vault, `no_log`, phân quyền và retention.
- **Checksum, deployment ID, health check và chính sách lưu trữ** giúp truy vết, nhưng không thay thế kiểm thử trạng thái thực tế hoặc kế hoạch rollback dữ liệu.
