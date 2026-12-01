# Ghim phiên bản mới, lưu bằng chứng kiểm tra và chuẩn bị quay lại phiên bản cũ

Nâng cấp Ansible không kết thúc ở việc thay `ansible-core` hoặc cài một phiên bản collection mới. Với một hệ thống đang cấu hình hàng chục hay hàng trăm máy, người vận hành còn phải trả lời được ba câu hỏi: **Chính xác phiên bản nào đã được phát hành? Bằng chứng nào chứng minh tổ hợp đó đã được kiểm tra? Nếu có sự cố, làm thế nào để quay lại mà không khiến trạng thái hạ tầng tệ hơn?**

Ví dụ, một nhóm nâng Execution Environment (EE) của AWX/Automation Controller và collection quản lý Nginx. Job thử nghiệm thành công, nhưng một host production không khởi động lại được dịch vụ do cấu hình mới không tương thích. Đổi EE về bản cũ có thể giúp chạy lại playbook trước đây, nhưng **không tự hoàn nguyên file đã được template mới ghi lên host**. Nếu bản nâng cấp còn chạy database migration, việc rollback công cụ có thể không xử lý được schema hoặc dữ liệu đã biến đổi.

Bài học thuộc chương **Nâng cấp** của mô-đun `DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE`. Chúng ta sử dụng kiến thức inventory, playbook, module, Jinja2, roles, collections, Ansible Vault và kiểm tra thay đổi để xây dựng quy trình **pin phiên bản → tạo ứng viên → thu thập bằng chứng → phê duyệt → canary/rollout → quyết định giữ hay quay lại**. Nội dung tập trung vào khả năng tái lập và phục hồi; không phải hướng dẫn tự động cập nhật lên mọi bản mới nhất.

Sau bài này, bạn có thể:

- Ghim phiên bản của `ansible-core`, collections, Python SDK, EE image và revision playbook/role thành một **tổ hợp phát hành được xác định**.
- Phân biệt **tag**, **version**, **commit SHA**, **artifact digest** và tác dụng của từng cách định danh.
- Lưu bằng chứng lint, syntax, kiểm thử Molecule/integration, inventory scope, idempotency, canary và xác minh ứng dụng.
- Thiết kế bản ghi nâng cấp có thể truy vết từ yêu cầu thay đổi đến artifact thực chạy.
- Viết runbook rollback cả **môi trường thực thi** lẫn **cấu hình đã đổi trên managed hosts**.
- Nhận biết các trường hợp không thể rollback bằng cách chạy lại role cũ: migration, dữ liệu đã ghi, rotating credentials, cloud resource đã thay thế.
- Áp dụng cổng quyết định, khóa triển khai, môi trường staging và cách xử lý lần chạy lỗi giữa chừng.

## 1. Vì sao “đã pin” và “đã test” phải đi cùng nhau?

Một cấu hình có thể được ghim chặt vào phiên bản **không tương thích**. Ngược lại, một bài kiểm thử có thể chạy thành công trên môi trường chứa `latest`, nhưng khi phát hành thì `latest` đã trỏ sang một artifact khác. Cần kết nối **định danh bất biến** với **bằng chứng của chính định danh ấy**.

```mermaid
flowchart TD
    A["Mã playbook/role tại commit được duyệt"] --> M["Release manifest"]
    B["ansible-core + collections + Python SDK đã pin"] --> M
    C["EE image theo digest bất biến"] --> M
    D["Inventory + biến cấu hình theo môi trường"] --> M
    M --> T["Lint, syntax, Molecule, integration"]
    T --> E["Evidence package: phiên bản, kết quả, timestamp"]
    E --> G{"Có đạt tiêu chí và được phê duyệt?"}
    G -->|Không| R["Giữ phiên bản đang vận hành"]
    G -->|Có| K["Canary và rollout có giám sát"]
    K --> H{"Health, idempotency, drift đạt?"}
    H -->|Có| S["Ghi nhận phiên bản đang chạy"]
    H -->|Không| X["Dừng rollout, đánh giá rollback"]
```

| Khái niệm | Ý nghĩa | Giới hạn |
| --- | --- | --- |
| **Pin version** | Yêu cầu một phiên bản cụ thể của package/collection | Registry hoặc nguồn phân phối cần được bảo vệ; version không tự chứng minh artifact đáng tin |
| **Commit SHA** | Gắn mã nguồn với một commit Git cụ thể | Không tự khóa EE hoặc dependencies tải ở runtime |
| **Image digest** | Xác định nội dung của OCI/container image cụ thể | Không chứng minh playbook, inventory và secret được cấp lúc chạy là giống nhau |
| **Evidence** | Chứng cứ kiểm tra trên một tổ hợp đã xác định | Chỉ có giá trị với phạm vi scenario, môi trường và thời điểm đã thực sự kiểm thử |
| **Rollback plan** | Hướng xử lý khi nâng cấp không đạt | Không mặc nhiên có thể đảo mọi side effect hay dữ liệu đã thay đổi |

**Điểm kiểm soát trọng yếu:** bản build được kiểm thử ở staging nên là **cùng digest artifact** được chạy ở production. Nếu mỗi môi trường tự build lại từ cùng một tag nhưng khác thời điểm, hai lần chạy có thể dùng các dependencies khác nhau.

## 2. Những thành phần cần được ghim

### 2.1. Tổ hợp phiên bản của một đợt nâng cấp

Giả sử tổ chức đang phát hành một nhóm role cấu hình web server. Hồ sơ của bản ứng viên có thể gồm:

```text
Release: config-web-r27
Source revision: Git commit đã được review
Controller runtime: Python + ansible-core đã xác định
Collections: community.general, ansible.posix, ...
Python SDK: các package cần cho plugins được dùng
Execution Environment: OCI image theo digest
Role vars: profile ứng dụng, package list, service config
Inventory: tên môi trường, tập host và thời điểm đồng bộ
Target matrix: Ubuntu 22.04/24.04 hoặc các OS đã hỗ trợ
Evidence: kết quả CI, staging, canary và thời điểm kiểm tra
Rollback reference: release trước đã xác minh còn sẵn
```

Các mục trên có **chủ sở hữu khác nhau**: Git chứa playbook và vai trò; manifest quản lý dependencies; registry lưu EE; inventory/source có thể do SCM hoặc cloud quản lý; secrets được phát hành qua Ansible Vault/secret manager. Không cần đưa tất cả vào một file duy nhất, nhưng phải có **bản ghi phát hành liên kết chúng**.

### 2.2. Ghim `ansible-core` và công cụ Python

Ví dụ file dependency dành cho **controller/CI test**:

**`requirements-test.txt`**

```text
ansible-core==2.18.6
ansible-lint==25.4.0
molecule==25.3.1
```

Các số phiên bản chỉ minh họa **cú pháp exact pin**, **không phải** khuyến nghị phiên bản hiện hành hoặc lời khẳng định ba package này tương thích với nhau. Khi triển khai thật, hãy chọn phiên bản có thật, còn được hỗ trợ và đã kiểm thử trong cùng Python runtime.

Điều quan trọng:

- `==` chỉ định exact Python package version, khác với để trống version hoặc một dải `>=`.
- Một file chỉ ghim **top-level packages** chưa chắc khóa mọi dependency gián tiếp. Khi cần tái lập nghiêm ngặt, dùng lock/constraints có kiểm soát và kiểm tra integrity của artifacts theo hệ thống quản lý Python của tổ chức.
- Nếu EE được build từ file dependency khác với CI test, kết quả CI không phản ánh chính xác runtime production.
- Không chạy `pip install --upgrade ...` trực tiếp trên production controller để xem có lỗi không; build một môi trường ứng viên cô lập trước.

### 2.3. Ghim collections trong `requirements.yml`

Ví dụ:

**`collections/requirements.yml`**

```yaml
---
collections:
  - name: community.general
    version: "10.4.0"
  - name: ansible.posix
    version: "2.0.0"
```

Đây cũng là các **giá trị minh họa định dạng**. Không sao chép chúng thành phiên bản production trước khi kiểm tra availability, `requires_ansible`, tài liệu module và phạm vi hỗ trợ.

Cài vào root riêng:

```bash
ansible-galaxy collection install \
  -r collections/requirements.yml \
  -p ./.ansible/collections

ansible-galaxy collection list -p ./.ansible/collections
```

Trong Ansible, collection cần được tìm ở cấu trúc `ansible_collections/<namespace>/<collection>` dưới collection search root. Vì vậy sau khi cài phải kiểm tra `collections_path`, `ANSIBLE_COLLECTIONS_PATH` và file `ansible.cfg` hiệu lực; **cài thành công vào một đường dẫn không chứng minh Job Template hoặc CI dùng đường dẫn đó**.

Với production, nên lưu các artifact collection đã được tổ chức kiểm tra trong nguồn được kiểm soát. Exact version trong manifest giảm tính biến động nhưng **không tự giải quyết rủi ro registry hoặc artifact bị thay đổi/thay thế bởi nguồn không tin cậy**.

### 2.4. Ghim Python SDK của module và plugin

Collection có thể cần thư viện Python ngoài Ansible:

| Module/plugin | Phụ thuộc có thể cần | Nơi kiểm tra |
| --- | --- | --- |
| Cloud AWS module hoặc inventory plugin | `boto3`, `botocore` và phụ thuộc liên quan | Python của controller/EE khi thực thi tại đó |
| Filter `json_query` hoặc plugin tương tự | `jmespath` theo tài liệu plugin | Controller/EE |
| Module Linux thực thi qua SSH | Python/interpreter và các library trên managed host | Máy đích |
| Network connection plugin | Collections và transport SDK theo nền tảng | Controller/EE |

Nếu library cần trên managed node, việc pin trong EE **không tự cài nó lên managed node**. Phải ghi rõ **nơi thực thi** của module và lựa chọn tương thích theo từng môi trường.

### 2.5. Ghim EE theo digest, không dựa vào tag mutable

Ví dụ tham chiếu khái niệm:

```text
registry.example.org/platform/ansible-ee:release-r27
registry.example.org/platform/ansible-ee@sha256:<digest_64_ky_tu_hex>
```

Dòng thứ nhất là tag dễ đọc, **có thể trỏ sang image khác nếu registry cho phép sửa tag**. Dòng thứ hai đại diện cho tham chiếu theo **digest nội dung**. Trong vận hành thật, thay placeholder bằng SHA-256 digest hợp lệ do registry trả về và kiểm tra quyền truy xuất image.

Trong AWX/Automation Controller, Job Template được gán EE cụ thể. Cần xác minh tag/digest của **EE mà job thực sự sử dụng**, bao gồm job staging và production; việc một image mới đã được push lên registry không tự đổi mọi Job Template.

### 2.6. Ghim mã nguồn và inventory

Khi phát hành, ghi nhận:

```bash
# Từ repository đã được checkout cho release
git rev-parse HEAD
git status --porcelain
```

`git rev-parse HEAD` lấy commit hiện tại; `git status --porcelain` giúp xác nhận có thay đổi chưa commit. Lý tưởng là artifact được build từ **commit đã review và workspace sạch**. Không dùng một nhánh có thể tiến lên như `main` làm định danh duy nhất cho bản rollback.

Inventory có thể là dữ liệu động, nhất là khi autoscaling tạo máy không thông qua mỗi lần deploy. Không nhất thiết phải lưu bản sao đầy đủ chứa thông tin nhạy cảm vào artifact công khai. Cần ít nhất lưu **inventory source/version, thời điểm sync, environment, host scope được phép và số lượng host thực** để xác định đợt triển khai đã hướng tới đâu.

## 3. Xây dựng một release manifest có thể kiểm tra

Release manifest là bản ghi mô tả chính xác *thứ được yêu cầu triển khai*. Có thể lưu cùng pipeline hoặc trong hệ thống quản lý phát hành đã được bảo vệ.

**Ví dụ minh họa `release-record.yml`:**

```yaml
---
release_id: config-web-r27
environment: staging
change_id: CHG-EXAMPLE-127

source:
  repository: git.example.org/platform/ansible-config
  commit: "0123456789abcdef0123456789abcdef01234567"

runtime:
  ansible_core: "2.18.6"
  ee_image: "registry.example.org/platform/ansible-ee"
  ee_digest: "sha256:REPLACE_WITH_ACTUAL_DIGEST"

collections:
  community.general: "10.4.0"
  ansible.posix: "2.0.0"

targets:
  inventory_source: "staging-app-from-scm"
  host_group: "app"
  approved_limit: "app-staging"
  expected_host_count: 3

evidence:
  suite: "ci-upgrade-compat"
  run_id: "CI-EXAMPLE-902"
  status: "pending"

rollback:
  previous_release: "config-web-r26"
  runbook: "RUNBOOK-UPGRADE-ROLLBACK"
```

Manifest trên là **hợp đồng minh họa của nhóm**, không phải schema mặc định mà Ansible, AWX hoặc GitHub Actions tự nhận diện. Các giá trị `example`, digest giả và host count phải được thay bằng dữ liệu từ hệ thống thực; không được ghi `passed` hay `successful` khi chưa có kết quả thực.

**Đừng đưa secrets vào manifest**: không lưu Vault password, private key, bearer token, cloud API key hay nội dung nhạy cảm của `hostvars`. Nếu cần truy xuất một bí mật cụ thể, lưu **tên hoặc phiên bản của secret trong secret manager** và kiểm soát quyền đọc ở nơi cấp phát.

### Bản ứng viên và bản được phê duyệt

Cần phân biệt:

| Trạng thái | Ý nghĩa |
| --- | --- |
| **Candidate** | Đã build một tổ hợp phiên bản mới, chưa đủ bằng chứng |
| **Tested** | Đã qua bộ kiểm tra đã định nghĩa, trên phạm vi cụ thể |
| **Approved** | Được phép triển khai theo môi trường/phạm vi/cửa sổ đã phê duyệt |
| **Canary passed** | Phần nhỏ môi trường thực đạt tiêu chí quan sát |
| **Rolled out** | Toàn bộ scope được triển khai và xác minh |
| **Rolled back / Partially recovered** | Đã khôi phục hoặc vẫn còn trạng thái cần xử lý |

Chỉ thay nhãn `status` trong manifest không làm quy trình trở nên an toàn. Pipeline cần chặn khi thiếu bằng chứng, approval hoặc release identity không khớp. Việc duyệt phải gắn với **artifact/digest, revision và phạm vi cụ thể**, không phải chấp thuận một tên tag có thể thay đổi nội dung.

## 4. Ghim phiên bản trong Execution Environment

Đối với controller hoặc AWX chạy bằng EE, môi trường thực thi phải được build có kiểm soát. `ansible-builder` cung cấp một cách mô tả dependencies trong `execution-environment.yml` và tạo OCI image.

**Ví dụ `execution-environment.yml` theo mô hình định nghĩa EE version 3:**

```yaml
---
version: 3

images:
  base_image:
    name: "registry.example.org/platform/ee-base@sha256:REPLACE_WITH_VALID_DIGEST"

dependencies:
  ansible_core:
    package_pip: "ansible-core==2.18.6"
  ansible_runner:
    package_pip: "ansible-runner==2.4.0"
  galaxy: "collections/requirements.yml"
  python: "requirements-runtime.txt"
```

**Ví dụ `requirements-runtime.txt`:**

```text
boto3==1.35.25
botocore==1.35.25
jmespath==1.0.1
```

Tất cả versions và base image ở ví dụ chỉ để minh họa cách pin, **không phải bộ đã được xác minh tương thích**. `REPLACE_WITH_VALID_DIGEST` phải được thay bằng digest hợp lệ, base image phải có quyền pull, và các dependencies phải đáp ứng requirements của collection/module được chọn. Không dùng ví dụ nguyên trạng để build sản phẩm.

Với builder/EE version khác, tham số YAML hoặc các tên file có thể khác: hãy đối chiếu tài liệu `ansible-builder` của phiên bản tổ chức dùng.

Quy trình khái niệm:

```bash
# Build trong môi trường build được phê duyệt
ansible-builder build \
  -f execution-environment.yml \
  -t registry.example.org/platform/ansible-ee:release-r27

# Kiểm tra versions trong đúng image candidate
# Cách chạy phụ thuộc container runtime và chính sách runner
podman run --rm registry.example.org/platform/ansible-ee:release-r27 \
  ansible --version

podman run --rm registry.example.org/platform/ansible-ee:release-r27 \
  ansible-galaxy collection list
```

Việc `podman run ... ansible --version` có chạy trực tiếp được hay không phụ thuộc **entrypoint/command cấu hình của EE**; một số image cần chỉ rõ entrypoint hoặc dùng cách inspect được pipeline hỗ trợ. Ý chính là **thực hiện kiểm tra trong chính image dự kiến triển khai**, không chỉ trên máy build.

Sau khi push image, lấy digest thực từ registry/container runtime theo cơ chế được phê duyệt, **ghi vào manifest**, rồi dùng chính digest đó khi tạo job staging và production. Nếu thay đổi bất kỳ dependency nào, build tạo ứng viên mới và cần bằng chứng mới; không ghi đè một bản đã được phê duyệt bằng tag cũ.

### Chỉ exact pin top-level chưa chắc khóa mọi byte

Ngay cả khi danh sách trên đã ghi `==`, vẫn cần suy nghĩ về:

- Python transitive dependencies chưa được khóa.
- Base image thay đổi nếu chỉ dùng tag.
- OS packages hoặc repository được tải ở build time.
- Nguồn Galaxy có thể không được mirror/provenance kiểm soát.
- Thư viện tải thêm **khi job chạy** do playbook gọi `pip`/`apt` với `latest`.
- Inventory, `extra_vars`, API hoặc secrets thay đổi giữa staging và production.

Vì vậy “reproducible enough” cần được định nghĩa bằng artifact digest, lock/constraints, kiểm soát nguồn và bằng chứng thực thi. Ghim là **cơ chế giảm biến động**, không phải bảo đảm mọi yếu tố bên ngoài bất biến.

## 5. Lưu bằng chứng kiểm tra: từ một dòng log đến quyết định phát hành

Một thay đổi chỉ nên được công nhận đã kiểm tra nếu có thể truy vấn lại **kiểm tra nào đã chạy, trên phiên bản nào, ở đâu, lúc nào, ai chịu trách nhiệm và kết quả thực tế ra sao**.

### 5.1. Phân loại bằng chứng cần lưu

| Lớp kiểm tra | Bằng chứng | Ý nghĩa |
| --- | --- | --- |
| **Build/provenance** | Commit, dependency manifest, EE digest, builder version | Định danh mã và môi trường thực thi |
| **Static checks** | YAML/syntax, `ansible-lint`, policy checks | Phát hiện lỗi cú pháp và quy ước trước khi kết nối host |
| **Collection/API** | `ansible-doc`, versions collection, requirements đã duyệt | Xác minh plugin được phân giải và option tồn tại |
| **Functional lab** | Molecule converge/idempotence/verify, tests từng OS | Kiểm chứng role trên nền tảng đại diện |
| **Staging** | Kết quả playbook, diff có kiểm soát, health check, version ứng dụng | Quan sát tác động thực ở môi trường thử |
| **Canary** | Host scope, thời điểm, readiness/metrics, release thực tế | Dấu hiệu an toàn trước rollout |
| **Production rollout** | Batch outcome, host final state, lỗi/rollback | Ghi nhận kết quả thực thay vì chỉ exit code |
| **Approval** | Reviewer, quyết định, thay đổi đã duyệt, thời điểm | Chứng minh quyền và phạm vi được phê duyệt |

Không phải tổ chức nào cũng cần lưu mọi stdout đầy đủ. Với dữ liệu nhạy cảm, **bản tóm tắt có kiểm chứng và artifact được bảo vệ** có thể an toàn hơn một file log thô chứa token, đường dẫn nội bộ, IP hoặc output module.

### 5.2. Dữ liệu tối thiểu cho mỗi test run

Ví dụ một bản ghi **không chứa bí mật**:

```yaml
---
test_run: "CI-EXAMPLE-902"
release_id: "config-web-r27"
source_commit: "0123456789abcdef0123456789abcdef01234567"
ee_digest: "sha256:REPLACE_WITH_VALID_DIGEST"
started_at_utc: "2026-12-01T01:00:00Z"
finished_at_utc: "2026-12-01T01:05:00Z"
suite: "molecule-web-ubuntu"
platform: "ubuntu-24.04-test-vm"
result: "passed"
checks:
  - "converge"
  - "idempotence"
  - "verify-http"
artifact_sha256: "REPLACE_WITH_TEST_LOG_DIGEST"
```

Các timestamp/result **chỉ là mẫu minh họa cấu trúc**, không phải test đã được thực hiện. Trong pipeline thật phải sinh giá trị từ job, đối chiếu exit status và bằng chứng thực tế trước khi đánh dấu `passed`.

`artifact_sha256` cho phép nhận diện một file bằng chứng cụ thể nhưng **không tự xác nhận ai đã tạo file hoặc nội dung đó đáng tin**. Kết hợp với lưu trữ có kiểm soát truy cập, thời gian giữ, nhật ký sửa đổi và provenance/signature khi chính sách yêu cầu.

### 5.3. Lưu đủ log nhưng không rò rỉ credentials

Một log có thể chứa:

- `stdout`/`stderr` của module hoặc các biến từ `debug`.
- Diff của file render Jinja2, gồm cả file chứa secret.
- Địa chỉ nội bộ, hostnames, user names hoặc dữ liệu CMDB.
- Kết quả gọi API cloud hoặc hệ thống secret.

Trước khi lưu artifact, cần phân loại dữ liệu và thiết lập quyền đọc. Dùng `no_log: true` cho task liên quan bí mật và `diff: false` đối với file cấu hình nhạy cảm. **Ansible Vault chỉ mã hóa dữ liệu lúc lưu trữ**, không tự ngăn secret bị in ra log sau khi giải mã. Không hiển thị toàn bộ `hostvars` hoặc biến môi trường của runner để làm bằng chứng.

Lưu tối thiểu: exit code, những task đạt/trượt, thời điểm, commit/EE digest, nhóm host và bản tóm tắt đã được làm sạch. Khi cần log sâu để điều tra, dùng kênh nội bộ có quyền hạn và thời hạn lưu giữ phù hợp.

## 6. Bằng chứng nào thực sự chứng minh upgrade an toàn?

Không phép kiểm nào đơn lẻ đủ cho mọi loại nâng cấp. Mỗi lớp kiểm tra có giới hạn:

| Công cụ/phương pháp | Xác minh được | Không tự chứng minh |
| --- | --- | --- |
| `ansible --version` | Core, Python và config của phiên đang chạy | Collection/role đúng nghiệp vụ |
| `ansible-galaxy collection list` | Collection xuất hiện ở một search root | API, runtime và EE production đúng |
| `ansible-doc -t module` | Module FQCN và options nhận diện được | Module chạy đúng trên host/API |
| `--syntax-check` | Cú pháp, một số lỗi parse/resolution | Hành vi runtime và tất cả dynamic includes |
| `ansible-lint` | Quy tắc/anti-pattern tĩnh | Security hoặc correctness toàn diện |
| `--check --diff` | Dự kiến thay đổi ở các module có hỗ trợ | Mô phỏng hoàn chỉnh, không làm lộ secret |
| Molecule | Kết quả scenario theo platform đã chọn | Mọi OS, production topology và dữ liệu thật |
| Staging integration | Hành vi trên môi trường thử phù hợp | Tác động với lưu lượng và dữ liệu production |
| Canary | Hành vi trên một phần hệ thống thật | Mọi batch hoặc trường hợp ít gặp |
| Production health gate | Trạng thái thực sau triển khai | Mọi tác động dài hạn hoặc dữ liệu không thể đảo |

**Ví dụ:** `molecule test` cho role web trên Ubuntu 24.04 có thể đạt, nhưng nếu inventory production còn Ubuntu 20.04 hoặc Rocky Linux 9, phải có bằng chứng tương ứng hoặc **giảm phạm vi phát hành**. Đừng ghi “supports all Linux” khi thực tế chỉ test một image.

### Hai phép thử đặc biệt quan trọng

**Idempotency:** chạy role hai lần cùng đầu vào và môi trường; kiểm tra lần hai không thay đổi ngoài hợp đồng đã định. Một task dùng `shell` với timestamp có thể báo `changed` mỗi lần, khiến việc rerun/rollback khó kiểm soát.

**Tương đương nghiệp vụ:** kết quả cuối phải đáp ứng service health, version, file permissions, connectivity, dữ liệu và chỉ số ứng dụng. `changed: false` không chứng minh ứng dụng hoạt động; một playbook không làm gì cũng có thể idempotent.

## 7. Quy trình tạo bằng chứng trong CI

Tùy hệ thống CI, có thể tách thành các phase:

```mermaid
flowchart TD
    A["Candidate manifest + commit"] --> B["Build EE có pin dependencies"]
    B --> C["Ghi digest và version thực tế"]
    C --> D["Lint / ansible-doc / syntax"]
    D --> E["Molecule / test matrix"]
    E --> F["Staging integration"]
    F --> G{"Tất cả quality gates đạt?"}
    G -->|Không| X["Lưu evidence thất bại, không phát hành"]
    G -->|Có| H["Gắn evidence với artifact digest"]
    H --> I["Review + approval production"]
    I --> J["Canary bằng đúng artifact"]
    J --> K{"Canary đạt?"}
    K -->|Không| R["Dừng và chạy runbook xử lý"]
    K -->|Có| L["Rollout từng batch + audit"]
```

Ví dụ lệnh trong một job test đã được cấu hình đúng dependencies:

```bash
# In thông tin không nhạy cảm về bản đang dùng
ansible --version
ansible-galaxy collection list

# Kiểm tra module dùng thật trong role
ansible-doc -t module community.general.ini_file

# Xác minh cú pháp và phạm vi lab
ansible-playbook -i inventories/lab/hosts.yml site.yml --syntax-check
ansible-playbook -i inventories/lab/hosts.yml site.yml --list-hosts

# Test role trên platform lab đã được chuẩn bị
molecule test -s default
```

Lệnh là khung quy trình. Nó chỉ chạy khi repository có đúng playbook, inventory và Molecule scenario, cùng các collections/driver cần thiết. **Không được giả định kết quả xanh khi chưa chạy thật**. CI nên fail ngay khi một lệnh bắt buộc thất bại, và không tự chuyển trạng thái `approved` khi một test đã bị skip.

### Khóa artifact đã được kiểm thử

Trong một pipeline thực tế:

1. **Build một lần** từ commit được duyệt.
2. **Ghi digest** của EE và mã nguồn/artifact liên quan.
3. **Kiểm thử chính artifact ấy** trong staging.
4. **Promote artifact theo digest** sang môi trường được phép, thay vì build lại từ tag.
5. **Kiểm tra digest trước khi launch** production.

Nếu một người cập nhật `requirements.yml` hoặc Docker base image giữa bước test và triển khai, đó là **một candidate mới**. Không dùng bằng chứng của candidate cũ để phê duyệt candidate mới.

## 8. Quản lý bằng chứng qua các lần chạy lại

Khi job lỗi rồi được rerun, cần giữ cả **lần chạy đầu** và **lần chạy lại**, không ghi đè lịch sử để chỉ còn trạng thái cuối `passed`.

Ví dụ timeline:

| Run | Release/digest | Kết quả | Diễn giải |
| --- | --- | --- | --- |
| `CI-902`, attempt 1 | `config-web-r27`, digest D | Failed ở verify HTTP | Chưa đủ bằng chứng |
| `CI-902`, attempt 2 | `config-web-r27`, digest D | Passed sau khi sửa network test | Cần ghi rõ lý do và thay đổi môi trường |
| `CI-903`, attempt 1 | `config-web-r27b`, digest E | Passed | Đây là artifact khác, cần evidence riêng |

Đừng ghi nhận hai digest khác nhau như một lần kiểm thử duy nhất. Tương tự, nếu job rerun nhưng đã đọc lại secret/host inventory mới hoặc tag image mutable, **đầu vào vận hành có thể khác** dù commit workflow không đổi.

### Bằng chứng cho rollback cũng phải được chuẩn bị trước

Trước khi đưa bản `r27` vào production, cần chứng minh:

- Artifact **`r26` còn tồn tại** và có thể pull/chạy được.
- Playbook/role `r26` có thể đọc inventory và secrets của môi trường hiện tại.
- Cấu hình/tệp do `r27` ghi có thể được `r26` tạo lại hoặc có bản backup phù hợp.
- Không có migration không tương thích đã xảy ra hoặc có runbook khôi phục dữ liệu riêng.
- Người có quyền thực hiện rollback, cổng phê duyệt và cách chiếm khóa triển khai đã rõ.

Nếu không kiểm tra các điều kiện này, “rollback bằng cách đổi lại tag cũ” chỉ là một **giả định**, không phải phương án phục hồi đã được xác minh.

## 9. Hai lớp rollback phải tách riêng

Đây là điểm cốt lõi nhất của bài học.

### Lớp A — Rollback bộ công cụ thực thi

Hành động có thể gồm:

- Chuyển Job Template từ EE digest ứng viên về EE digest cũ.
- Chạy lại Project revision/collection manifest trước đó.
- Khôi phục cấu hình controller/CI workflow tương thích.
- Giữ nguyên các điều kiện credential, inventory và mạng đã được xác thực.

Điều đó giúp **khôi phục khả năng chạy bộ Ansible cũ**, nhưng không xóa mọi thay đổi mà bộ mới đã tạo.

### Lớp B — Rollback trạng thái trên managed hosts hoặc API

Hành động có thể gồm:

- Triển khai lại template/config cũ, sau đó validate cú pháp và restart/reload an toàn.
- Đổi symlink ứng dụng sang release trước nếu artifact còn sẵn.
- Khôi phục một bản backup có thể kiểm chứng của tệp hoặc cơ sở dữ liệu, nếu cần.
- Revert cloud resource/cluster workload theo owner và IaC được giao.
- Phục hồi thành viên load balancer/health của từng node theo trạng thái thực tế.

Một playbook `r26` **không tự biết** `r27` đã chỉnh gì nếu cấu hình đó không thuộc phần state mà `r26` quản lý. Vì vậy phải xác định **bộ công cụ cũ có đủ khả năng đưa trạng thái thực về mục tiêu được duyệt không**.

```mermaid
flowchart TD
    A["Upgrade r27 gặp sự cố"] --> B["Khóa triển khai, dừng rollout mới"]
    B --> C["Xác định trạng thái host/app/schema thực tế"]
    C --> D{"Có thay đổi dữ liệu hoặc API không đảo được?"}
    D -->|Có| E["Incident/runbook phục hồi dữ liệu chuyên biệt"]
    D -->|Không| F["Khôi phục artifact/config r26 phù hợp"]
    E --> G["Xác minh dữ liệu và tính tương thích"]
    F --> G
    G --> H["Chạy EE/playbook tương thích dưới phê duyệt"]
    H --> I["Health + version + inventory verification"]
    I --> J{"Toàn bộ scope đã ổn định?"}
    J -->|Không| K["Giữ incident, không tự đóng thay đổi"]
    J -->|Có| L["Ghi nhận rollback và mở lại traffic có kiểm soát"]
```

**Không cố rollback mù** trước khi hiểu hệ thống đang ở trạng thái gì. Ví dụ, nếu một phần host đã nhận config mới, một phần vẫn cũ và một phần đang `drain`, phải xác minh từng host và trạng thái load balancer trước khi gọi một lệnh “restore all”.

## 10. Phân loại tác động: dễ đảo, có điều kiện và khó đảo

| Thao tác nâng cấp | Khả năng khôi phục | Điều kiện cần trước khi triển khai |
| --- | --- | --- |
| Thay file cấu hình do role sở hữu | Thường có thể ghi lại bản cũ | Template cũ, backup và kiểm tra cú pháp/service |
| Đổi symlink tới artifact phiên bản | Thường có thể chuyển lại | Bản cũ còn trên máy/registry, dữ liệu tương thích |
| Cài package version mới | Phụ thuộc package manager/repository | Bản package cũ còn sẵn, có thể downgrade và không phá dependency |
| Restart/reload service | Không phải rollback nội dung | Health check và phương án khôi phục cấu hình |
| Đổi firewall/routing/network | Có thể làm mất kênh quản trị | OOB access, timer/rollback tự động khi hợp lệ |
| Xoay SSH key/credential | Cần kế hoạch cấp lại quyền | Đường truy cập dự phòng, kiểm tra key mới/cũ |
| Thay VM/container | Có thể mất state cục bộ | Image, artifact, persistent volume và inventory mới |
| Database schema migration | Có thể khó hoặc không đảo được | Backup, kiểm tra phục hồi, chiến lược expand-contract |
| Xóa dữ liệu/tài nguyên | Có thể không hoàn tác nếu thiếu backup | Quy trình phê duyệt và recovery riêng |

Không dùng câu “Ansible idempotent nên rollback được” để suy ra khả năng đảo ngược. **Idempotency** nghĩa là lặp lại cùng trạng thái mong muốn không gây thay đổi ngoài ý định; **reversibility** nghĩa là có thể quay về trạng thái trước. Hai thuộc tính khác nhau.

## 11. Xây dựng runbook rollback thực tế

Một runbook tốt phải được đọc và thực thi được bởi người không phải tác giả playbook, trong điều kiện sự cố đang diễn ra.

### 11.1. Mẫu runbook

**Tên:** `Rollback Ansible configuration release r27 → r26`.

**Điều kiện kích hoạt:** canary fail, health dưới ngưỡng, error rate vượt ngưỡng hoặc phát hiện cấu hình không tương thích. Ngưỡng cụ thể do đội dịch vụ xác định trước.

**Đầu vào phải xác minh:** release hiện tại, target release `r26`, image digest đã duyệt, Git commit, inventory/group chính xác, trạng thái từng host, backup/config cũ, quyền CI/AWX và người ra quyết định.

**Trình tự:**

1. Dừng **đợt rollout mới** và giữ/chiếm khóa triển khai theo quy trình incident.
2. Đọc job history, tập host đã xử lý, service health, LB members và tình trạng dữ liệu.
3. Phân loại lỗi: chỉ ở EE, ở config/role, ở dữ liệu hay ở hạ tầng ngoài phạm vi Ansible.
4. Xác minh artifact `r26` và cách chạy có thể truy cập, không dùng `latest` hoặc một đường dẫn mơ hồ.
5. Xác nhận rollback không làm mất dữ liệu/migration hoặc ảnh hưởng hệ thống khác; nếu có thì chuyển sang runbook phục hồi riêng.
6. Phê duyệt thay đổi khẩn cấp theo chính sách; giới hạn **inventory và `--limit`**.
7. Khôi phục cấu hình/artifact từng host hoặc theo batch nhỏ, xác minh service và release sau mỗi batch.
8. Xác minh toàn nhóm và đường truy cập của người dùng, không chỉ exit code.
9. Ghi rõ host nào đã phục hồi, host nào còn lỗi, artifact dùng và người chịu trách nhiệm.
10. Đóng incident/đợt nâng cấp **chỉ khi hậu điều kiện thực tế đạt**.

Runbook phải chỉ ra đường quản trị dự phòng khi SSH/WinRM/network bị mất. Nếu task nâng cấp tác động firewall hoặc network device, không giả định có thể kết nối lại bằng chính playbook vừa làm đứt kết nối.

### 11.2. Ví dụ playbook xác minh bản phục hồi

**`verify-release.yml`** — ví dụ cho ứng dụng demo cung cấp hai endpoint HTTP:

```yaml
---
- name: Kiểm tra release và readiness trên host được chọn
  hosts: app
  gather_facts: false
  serial: 1

  vars:
    expected_release: "{{ lookup('ansible.builtin.env', 'EXPECTED_RELEASE') }}"

  pre_tasks:
    - name: Chỉ cho phép release ID theo định dạng đã duyệt
      ansible.builtin.assert:
        that:
          - expected_release is match('^config-web-r[0-9]+$')
        fail_msg: "EXPECTED_RELEASE không có định dạng được phép."

  tasks:
    - name: Kiểm tra HTTP readiness tại host
      ansible.builtin.uri:
        url: http://127.0.0.1:8080/ready
        status_code: 200
        timeout: 5
      register: readiness
      retries: 10
      delay: 3
      until: readiness.status | default(0) == 200

    - name: Đọc release ID của ứng dụng
      ansible.builtin.uri:
        url: http://127.0.0.1:8080/version
        return_content: true
        status_code: 200
      register: version_response

    - name: Xác nhận host thật sự phục vụ release mong muốn
      ansible.builtin.assert:
        that:
          - version_response.json.release == expected_release
        fail_msg: "Host chưa chạy release được yêu cầu."
```

Ví dụ giả định `GET /version` trả JSON dạng `{"release":"config-web-r26"}` và `GET /ready` trả 200 khi ứng dụng khỏe. Đây là **giao diện demo**, không phải endpoint mặc định của Ansible hay mọi ứng dụng. Playbook kiểm tra giả định module `uri` chạy trên managed host Linux có Python, và cổng 8080 có thể truy cập qua loopback. Khi ứng dụng thật không có endpoint này, thay bằng cơ chế xác minh được hệ thống cung cấp.

Lệnh minh họa dùng qua runner/EE được phép:

```bash
# Ví dụ minh họa; không thực thi ngoài quy trình rollback được duyệt
EXPECTED_RELEASE=config-web-r26 \
ansible-playbook \
  -i inventories/prod/hosts.yml \
  verify-release.yml \
  --limit app-canary
```

**Quan trọng:** đây là playbook **verify** không thực hiện rollback. Rollback là một playbook/role hoặc runbook riêng đã được kiểm thử, có điều kiện và approval. Không che bước restore phức tạp bằng một lệnh giả “ansible-playbook rollback.yml” khi chưa thiết kế nội dung và bảo đảm quyền/trạng thái.

### 11.3. Khi rollback cần restore file

Giả sử role sử dụng `ansible.builtin.template` cho `/etc/example-app/app.conf`. Phương án rollback có thể là:

```yaml
---
- name: Khôi phục template phiên bản đã duyệt trên máy lab
  hosts: app_lab
  become: true
  serial: 1

  tasks:
    - name: Đặt cấu hình app từ template r26 trong repository đã pin
      ansible.builtin.template:
        src: app-r26.conf.j2
        dest: /etc/example-app/app.conf
        owner: root
        group: root
        mode: "0640"
        validate: "/usr/local/bin/check-example-config %s"
      notify: Reload example-app

  handlers:
    - name: Reload example-app
      ansible.builtin.service:
        name: example-app
        state: reloaded
```

Đoạn này chỉ là **mẫu cho lab giả định**: script `/usr/local/bin/check-example-config` và service `example-app` phải thực sự tồn tại, hỗ trợ kiểm tra/reload. Trên production, dùng trình kiểm tra cú pháp có thật của dịch vụ; nếu không có, không đưa nguyên lệnh `validate` này vào playbook. Bản template `app-r26.conf.j2` phải là **mã đã phê duyệt**, không bị sửa khi rollback.

`validate` giúp kiểm tra tệp tạm trước khi thay thế tại đích theo khả năng module, nhưng **không chứng minh service hoặc toàn cụm hoạt động**. Cần thêm health/version checks, tình trạng dữ liệu và load balancer.

## 12. Điều gì xảy ra nếu rollback bị chặn bởi migration?

Ví dụ một bản nâng cấp đổi định dạng file cấu hình và đồng thời migrate database schema từ `schema-1` lên `schema-2`. Sau upgrade:

```text
app01: release r27, schema-2
app02: release r27, schema-2
app03: release r26, schema-2
```

Nếu release `r26` **không đọc được schema-2**, chỉ đổi EE/playbook về `r26` có thể khiến dịch vụ ngừng hoạt động trên tất cả host. Lúc này cần xét:

- Có chiến lược **expand-contract** cho schema để cả hai release đọc được trong giai đoạn chuyển đổi không?
- Có backup được kiểm tra restore không?
- Migration có hỗ trợ đảo ngược mà không mất dữ liệu mới phát sinh không?
- Dữ liệu mới đã được ghi trong thời gian `r27` hoạt động sẽ xử lý thế nào?
- Có cần roll **forward** một bản sửa lỗi tương thích thay vì roll back không?

Đối với hệ thống trạng thái lớn, lựa chọn an toàn có thể là **fix forward** với patch có kiểm soát, hoặc phục hồi dữ liệu có đánh giá RPO/RTO. Ansible không tự biến một migration không đảo được thành thao tác idempotent/rollback.

## 13. Rollback sau một lần chạy dở dang

Một lỗi giữa chừng thường tạo ra trạng thái không đồng nhất:

| Host | Trước nâng cấp | Khi job r27 thất bại |
| --- | --- | --- |
| `app01` | r26 | r27, healthy |
| `app02` | r26 | r27, healthy |
| `app03` | r26 | r27, service fail |
| `app04` | r26 | Chưa xử lý, vẫn r26 |

Không thể chỉ dựa vào trạng thái job `failed` để kết luận tất cả host còn r26. Cần thu thập **version trên từng host** và health, đồng thời cân nhắc những side effects đã thực hiện.

### Lựa chọn xử lý

| Tình hình thực tế | Lựa chọn có thể xem xét |
| --- | --- |
| Lỗi chỉ do mạng tạm thời, role idempotent và release r27 vẫn được duyệt | Rerun có khóa/kiểm tra hiện trạng và giới hạn host phù hợp |
| r27 làm hỏng cấu hình nhưng r26 còn tương thích | Rollback file/artifact và chạy verify theo batch |
| r27 thay schema không tương thích với r26 | Chuyển sang runbook dữ liệu hoặc fix forward |
| r27 đã thay credential và khóa cũ bị thu hồi | Đánh giá đường truy cập khẩn cấp trước khi chạy role cũ |
| r27 đã thay VM/cloud resource | Cần owner IaC/backup/inventory mới, không chỉ đổi collection |

**Không xóa job history rồi chạy lại cho sạch log.** Giữ bằng chứng lần lỗi và quá trình phục hồi, để biết host nào đã nhận thay đổi và giúp tránh chạy trùng thao tác không idempotent.

## 14. Approval, khóa triển khai và quyền thực thi

Một runbook rollback chỉ có ích nếu trong sự cố nhóm **thật sự có quyền** chạy đúng artifact và không bị một rollout khác ghi đè.

### Các điều kiện tối thiểu

1. Chỉ một quy trình được phép thay đổi **cùng nhóm host/tài nguyên** tại một thời điểm, thông qua deployment lock hoặc cơ chế điều phối chung.
2. Có người/nhóm chịu trách nhiệm quyết định rollback; quy tắc break-glass nếu có phải được kiểm soát và ghi log.
3. Job rollback sử dụng **project revision và EE digest cụ thể**, không tự pull bản `latest` hoặc branch đã tiến lên.
4. Machine credential, Vault credential và inventory được cấp đúng môi trường; không đưa mật khẩu vào extra vars/log.
5. `--limit` và inventory scope được kiểm tra trước khi chạy, ưu tiên canary hoặc host đang lỗi theo runbook.
6. Nếu job nâng cấp bị hủy đột ngột, cần kiểm tra trạng thái thực tế trước khi cho job khác chạy; khóa được giải phóng **không chứng minh** hệ thống khỏe.

### Cổng phê duyệt cần nhìn thấy gì?

| Trường | Giá trị kỳ vọng |
| --- | --- |
| Change ID | Dấu vết yêu cầu nâng cấp/rollback |
| Candidate release + digest | Bản dự định triển khai, không phải tag mutable |
| Previous release + digest | Bản có thể khôi phục |
| Test evidence | Suite, platform, kết quả, artifact ID |
| Host scope | Nhóm, số host, canary, môi trường |
| Runtime risk | Package changes, service reload, network, migration |
| Recovery criteria | Điều kiện quyết định rollback/fix forward |
| Approver + timestamp | Quyền và cửa sổ thay đổi |

Approval không nên chỉ là một comment “OK” trên Git mà job có thể bỏ qua. CI/AWX cần có cơ chế kỹ thuật chặn job production cho đến khi approval hợp lệ, còn runner/credentials phải được giới hạn để không thể đi vòng qua cổng.

## 15. Một kế hoạch nâng cấp có rollback được kiểm thử

### Giai đoạn A — Chuẩn bị

1. **Khảo sát bản đang chạy**: EE digest, Git commit, Ansible core, collections, Python SDK, target OS/API, inventory source.
2. **Đánh giá yêu cầu tương thích**: metadata `requires_ansible`, API module, Python phiên bản, hỗ trợ OS/thiết bị; lưu các điểm không chắc chắn.
3. **Lưu bản cũ**: xác minh artifact/EE/playbook/role đã pin còn truy xuất được, backup cấu hình/dữ liệu và cách restore khi cần.
4. **Định nghĩa health criteria**: bản phát hành thực tế, endpoint, service state, error rate, số host healthy, SLA phù hợp.
5. **Build ứng viên** từ manifest mới, pin base image/dependencies; ghi digest.
6. **Chạy CI và test matrix**; lưu log đã làm sạch, versions, kết quả và người phê duyệt.

### Giai đoạn B — Thực thi

1. Xác nhận không có incident hoặc deployment khác đang tác động cùng scope.
2. Chốt artifact digest, host scope và version được phê duyệt.
3. Đưa ứng viên vào **staging** và xác minh, không rebuild từ tag sau đó.
4. Lấy approval production; chiếm khóa triển khai.
5. Triển khai **canary**, kiểm tra application version, readiness, metrics và trạng thái thực.
6. Mở rộng theo `serial`/batch; dừng nếu health gate không đạt.
7. Ghi nhận kết quả mọi host và phiên bản thực, kể cả host bị skip/unreachable.

### Giai đoạn C — Đóng thay đổi hoặc khôi phục

- **Nếu đạt:** đánh dấu release đã phát hành, lưu evidence, metadata và đường rollback.
- **Nếu lỗi:** dừng rollout; xem side effects, quyết định rollback hay fix forward, chạy runbook được duyệt.
- **Nếu chưa phục hồi hoàn toàn:** trạng thái là **partial/incident open**, không đánh dấu completed chỉ vì playbook rollback trả exit code 0.

```mermaid
flowchart TD
    A["Baseline + backup r26"] --> B["Candidate + manifest r27"]
    B --> C["CI / staging evidence"]
    C --> D{"Approve?"}
    D -->|Không| X["Tiếp tục dùng r26"]
    D -->|Có| E["Lock + canary"]
    E --> F{"Health đạt?"}
    F -->|Không| R["Phân loại tác động, rollback/fix forward"]
    F -->|Có| G["Batch rollout"]
    G --> H{"Toàn bộ scope đạt?"}
    H -->|Không| R
    H -->|Có| I["Lưu release record và audit"]
    R --> J["Kiểm tra lại phiên bản, dữ liệu và health"]
    J --> K{"Đã phục hồi?"}
    K -->|Không| L["Giữ incident, điều tra tiếp"]
    K -->|Có| M["Ghi nhận kết quả phục hồi"]
```

## 16. Cách kiểm thử khả năng quay lại mà không đụng production

Một **rollback drill** được thực hiện trên môi trường lab/staging có thể cho thấy các giả định sai trước khi cần dùng trong sự cố thật.

### Bài tập diễn tập trên hai release giả định

Giả sử role tạo file cấu hình cho dịch vụ demo. Bản r26 viết:

```ini
[app]
mode=stable
```

Bản r27 viết:

```ini
[app]
mode=optimized
```

Diễn tập:

1. Tạo VM hoặc container test cô lập với cùng OS và quyền như môi trường mục tiêu.
2. Dùng **EE/playbook r26** cấu hình file; ghi nhận checksum, mode và health giả lập.
3. Dùng **EE/playbook r27** thực hiện upgrade; xác minh file đổi theo hợp đồng.
4. Kích hoạt điều kiện rollback giả định, chặn các job khác trên cùng test host.
5. Dùng **EE/playbook r26 đã pin** khôi phục file; kiểm tra mode/content.
6. Chạy lại playbook r26 để quan sát idempotency.
7. Xác minh dịch vụ đáp ứng đúng hậu điều kiện; lưu bằng chứng rằng đường quay lại đã được thử nghiệm.

Không cần tạo thêm role/EE thật ngay trong bài này. Các bước mô tả **thiết kế diễn tập**, không phải kết quả đã thực thi. Với dịch vụ thật, file nội dung đúng chỉ là một tiêu chí; còn cần kiểm tra service reload, phiên bản thực, dependency và dữ liệu.

### Bằng chứng của rollback drill

| Điểm kiểm tra | Dữ liệu nên ghi |
| --- | --- |
| Baseline r26 | Git revision, EE digest, trạng thái file/service |
| Candidate r27 | Revision/digest, thay đổi dự kiến |
| Sau upgrade | Trạng thái thực và check results |
| Sau rollback | Trạng thái r26, health và idempotency |
| Lỗi phát sinh | Task fail, quyền, dependency hoặc thời gian khôi phục |
| Giới hạn diễn tập | Chỉ test một OS? Không có lưu lượng? Không có DB? |

Một rollback drill trên **file tĩnh** không chứng minh rằng database migration production rollback được. Cần diễn tập riêng cho các side effects đúng bản chất hệ thống.

## 17. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách làm phù hợp |
| --- | --- | --- |
| Cài `ansible-core` và collections bản mới nhất tại thời điểm chạy | Hai job cùng source có thể dùng bản khác nhau | Pin versions và lock dependencies trong EE |
| Ghim Git branch `main` thay vì commit | Branch tiến lên, khó tái tạo rollback | Ghi commit SHA đã duyệt |
| Chỉ lưu tên EE tag, không lưu digest | Tag có thể bị thay image | Dùng digest khi xét artifact thực thi |
| CI test trên laptop, production dùng EE khác | Evidence không đại diện cho production | Test trong đúng candidate EE |
| Lưu mỗi trạng thái “passed” | Không biết test nào chạy, phạm vi nào | Lưu run ID, revisions, environment, checks, timestamps |
| Chỉ lưu full stdout không kiểm duyệt | Dễ lộ secrets/host metadata | Lưu tối thiểu và kiểm soát log/artifact |
| Không giữ EE và package cũ | Không có artifact để quay lại | Xác minh retention và quyền pull trước rollout |
| Cho rằng đổi EE cũ sẽ đảo config mới | File/DB/service vẫn mang trạng thái mới | Có runbook rollback state riêng |
| Không kiểm tra migration | Release cũ có thể không đọc được dữ liệu mới | Expand-contract, backup, restore drill hoặc fix forward |
| Rerun job cũ khi bản mới hơn đã deploy | Có thể vô tình downgrade | Kiểm tra release hiện tại và approval riêng |
| Bỏ qua job fail giữa chừng | Host có trạng thái hỗn hợp | Xác minh từng host, audit, xử lý partial rollout |
| `--check` đạt nên không cần canary | Check mode không mô phỏng mọi module | Có integration và canary thật |
| Bỏ qua host `UNREACHABLE` nhưng đóng thay đổi | Không bảo đảm toàn bộ scope đạt | Xem host scope và health thực |
| Bật `--diff` cho secret config | Có thể ghi plaintext vào log | `diff: false`, `no_log`, bảo vệ artifacts |
| Không khóa deploy trong lúc rollback | Job khác có thể ghi đè kết quả phục hồi | Dùng mutex/điều phối chung và incident gate |
| Dùng `latest` cho package trên managed host | Cấu hình có thể đổi giữa hai lần chạy | Pin phiên bản package/artifact khi hợp đồng cần |

## 18. Tình huống thực hành

**Tình huống 1 — Có pin version nhưng build không tái lập.** Nhóm ghi `ansible-core==...`, `community.general` exact version, nhưng base EE dùng tag `latest`. Có thể khẳng định hai lần build sẽ giống nhau không?

> **Gợi ý:** Không. Base image có thể thay đổi; dependencies gián tiếp và OS packages cũng có thể khác. Cần pin base digest và kiểm soát dependency source/lock, sau đó dùng chính image digest đã kiểm thử.

**Tình huống 2 — Bằng chứng không gắn artifact.** Staging kiểm thử EE digest A, production được chạy với EE digest B có cùng tên tag. Phê duyệt staging còn đủ không?

> **Gợi ý:** Không. Đây là hai artifact khác nhau; phải chứng minh B tương đương theo cơ chế kiểm soát artifact hoặc kiểm thử lại B theo quality gates của tổ chức.

**Tình huống 3 — Rollback chỉ đổi EE.** Bản mới ghi tệp Nginx không tương thích rồi job lỗi. Sau đó Job Template đổi về EE cũ nhưng Nginx vẫn không start. Vì sao?

> **Gợi ý:** Đổi EE chỉ đổi môi trường chạy Ansible, không tự restore file trên host. Cần chạy role/template cũ hoặc restore backup, validate cấu hình, khởi chạy lại service và kiểm tra health.

**Tình huống 4 — Database migration.** Release r27 migrate DB schema khiến r26 không thể đọc được. Có nên tự rollback code và role trước không?

> **Gợi ý:** Không thể mặc định. Cần đánh giá migration, dữ liệu được ghi sau nâng cấp, backup/restore và chiến lược fix forward hoặc expand-contract; tránh tự đảo khi chưa có đường khôi phục an toàn.

**Tình huống 5 — Rerun sau lỗi mạng.** Một job canary lỗi vì SSH timeout, nhưng đã có một phần task chạy trước khi mất kết nối. Nhấn rerun có đủ không?

> **Gợi ý:** Chưa. Phải kiểm tra release/file/service thực tế, những task không idempotent và lock; sau đó rerun cùng artifact hoặc phục hồi theo runbook được duyệt.

**Tình huống 6 — Evidence có secrets.** CI lưu toàn bộ `ansible-playbook --diff` để làm chứng cứ, trong đó task render file chứa DB password. Cần thay đổi gì?

> **Gợi ý:** Không lưu secret dạng plaintext. Giới hạn `--diff` hoặc đặt `diff: false`, `no_log: true` với task nhạy cảm, hạn chế quyền log và lưu các bằng chứng khác không chứa giá trị bí mật.

**Tình huống 7 — Collection cũ không còn trên registry.** Runbook ghi “cài lại collection 9.x” nhưng registry đã xóa artifact. Đã chuẩn bị rollback đủ chưa?

> **Gợi ý:** Chưa. Cần bảo đảm có thể truy xuất exact artifact đã phê duyệt từ nguồn retention/mirror hoặc giữ EE digest cũ đã kiểm tra trước deployment.

**Tình huống 8 — Ubuntu canary đạt, Rocky lỗi.** CI chỉ test Ubuntu, trong khi inventory production có cả Rocky Linux. Có nên tiếp tục batch Rocky không?

> **Gợi ý:** Không nếu chưa có bằng chứng tương thích. Cần test OS target phù hợp hoặc thu hẹp phạm vi nâng cấp, xem package names, Python và service handling.

**Tình huống 9 — Đổi tag EE trong AWX.** Nhóm push image mới với tag cũ; Job Template chỉ ghi tag đó. Làm sao biết job chạy artifact nào?

> **Gợi ý:** Xem image digest thực dùng khi job thực thi, registry resolution và record job. Tốt hơn là gắn artifact bất biến/digest và lưu trong release manifest để tránh mơ hồ.

**Tình huống 10 — Rollback canary thành công.** Test rollback trên một VM không có dữ liệu DB và không có LB. Có thể công bố rollback production đã được chứng minh hoàn toàn?

> **Gợi ý:** Không. Đó chỉ là bằng chứng ở phạm vi một VM/role. Cần kiểm thử hoặc lập runbook riêng cho migration, nhiều host, LB, credentials và các phụ thuộc production.

## 19. Checklist kết thúc trước khi phê duyệt nâng cấp

| Hạng mục | Tiêu chí đạt |
| --- | --- |
| Source revision | Commit playbook/role đã review, workspace sạch |
| `ansible-core` | Exact version được kiểm tra trong đúng EE |
| Collections | FQCN, exact versions, metadata hỗ trợ và nguồn đáng tin |
| Python/SDK | Dependency đủ và ở đúng nơi plugin/module chạy |
| EE | Image digest bất biến, có quyền pull và retention |
| Inventory | Environment/source/host scope được xác nhận, không chọn nhầm host |
| Test evidence | Lint/syntax/Molecule/integration có run ID, kết quả thật |
| Test matrix | OS/API và phiên bản đích trong phạm vi đã hỗ trợ |
| Security | Không có secrets trong manifest, diff, logs, artifacts |
| Staging | Chạy trên đúng artifact ứng viên và xác minh trạng thái thực |
| Approval | Người phê duyệt thấy candidate/digest, scope và rủi ro |
| Deploy lock | Không có job khác sửa cùng tài nguyên trong khi rollout/rollback |
| Canary | Readiness, release version, errors và metrics đạt |
| Previous release | EE/playbook/config/backup trước còn dùng được |
| Rollback drill | Có bằng chứng khôi phục tương ứng với những tác động quan trọng |
| Side effects | Migration, credential rotation, xóa dữ liệu đã có phương án |
| Audit | Kết quả từng batch, từng host, trạng thái partial và recovery được ghi lại |

## 20. Ghi nhớ

1. **Ghim một tổ hợp phiên bản, không chỉ một package.** `ansible-core`, collection, SDK, EE, Git revision và target matrix đều ảnh hưởng kết quả.
2. **Bản đã kiểm thử phải là bản được phát hành.** Commit và image digest giúp liên kết bằng chứng với đúng mã/artifact.
3. **Lưu bằng chứng kiểm tra có ngữ cảnh:** test gì, ở đâu, trên phiên bản nào, kết quả nào và có giới hạn gì; không tự ghi `passed` khi chưa chạy.
4. **Bảo vệ dữ liệu trong evidence:** Ansible Vault không tự bảo vệ runtime logs; xử lý `no_log`, `--diff`, quyền artifact và secrets đúng cách.
5. **Tách rollback runtime khỏi rollback trạng thái.** Đổi EE về bản cũ không tự hoàn nguyên file, service, DB, cloud resource hoặc credentials.
6. **Idempotency không đồng nghĩa reversibility.** Các thay đổi khó đảo phải có backup, runbook, fix-forward strategy hoặc quyết định không nâng cấp.
7. **Thử đường quay lại trước production.** Giữ exact artifact cũ, diễn tập rollback phù hợp và xác nhận người vận hành có quyền thực hiện.
8. **Không đóng sự cố khi hệ thống còn partial.** Dùng health, version, host scope và audit làm tiêu chí quyết định, không chỉ exit code của job.

Tài liệu tham khảo: [Ansible — Installing collections](https://docs.ansible.com/ansible/latest/collections_guide/collections_installing.html), [Ansible — Using collections](https://docs.ansible.com/ansible/latest/collections_guide/collections_using_playbooks.html), [Ansible Builder — Execution environment definition](https://ansible.readthedocs.io/projects/builder/en/stable/definition/), [Ansible — Playbook check and diff mode](https://docs.ansible.com/ansible/latest/playbook_guide/playbooks_checkmode.html), [Ansible — Error handling](https://docs.ansible.com/ansible/latest/playbook_guide/playbooks_error_handling.html), [Ansible — Testing strategies](https://docs.ansible.com/ansible/latest/reference_appendices/test_strategies.html), [Ansible Vault](https://docs.ansible.com/ansible/latest/vault_guide/index.html).
