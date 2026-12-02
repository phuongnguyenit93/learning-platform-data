# Phát hành image bất biến và sử dụng thống nhất giữa máy cá nhân, CI và Controller

Một playbook Ansible có thể chạy đúng trên laptop nhưng lại thất bại trong CI hoặc Automation Controller vì mỗi nơi đang dùng một phiên bản `ansible-core`, collection, Python library hoặc công cụ hệ thống khác nhau. Dự án có thể đã ghim `requirements.yml` nhưng thiếu thư viện trên Controller; hoặc ba nơi cùng chạy `ansible-ee:latest`, trong khi tag đó trỏ tới các image khác nhau ở từng thời điểm.

**Ansible Execution Environment (EE)** đóng gói runtime Ansible và phụ thuộc thành container image. Để có tính nhất quán thực sự, đội DevOps cần **build một lần, kiểm thử, phát hành image vào registry, ghi nhận digest rồi dùng cùng digest** trên máy cá nhân, CI và Controller. Việc dùng chung tên tag hoặc build lại riêng ở từng môi trường không tương đương với sử dụng cùng artifact.

Bài học thuộc chương **Môi trường thực thi** của module `DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE`. Nội dung nối tiếp kiến thức inventory, kết nối, playbook, modules, Jinja2, roles, collections, Ansible Vault và kiểm tra thay đổi trước khi chạy, để tự động hóa hạ tầng nhiều máy một cách nhất quán và có khả năng truy vết.

> **Quy tắc cốt lõi:** Build một EE trong pipeline đáng tin cậy, xác minh nội dung, push lên registry và phân phối tham chiếu `registry/repository@sha256:digest` của **manifest đã phát hành**. Giữ image đó bất biến; khi cần cập nhật dependency hoặc vá CVE, tạo **release mới** thay vì sửa image cũ.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Nêu rõ thành phần nào nằm trong EE và thành phần nào được cấp vào container lúc chạy.
- Phân biệt `container image`, `image tag`, `digest`, `image ID`, `container` và `release manifest`.
- Viết `execution-environment.yml` theo **Ansible Builder schema v3**, khai báo Ansible, collections, Python và system packages.
- Build, kiểm tra, push EE rồi thu thập digest của image được registry lưu.
- Dùng EE theo cùng digest với `ansible-navigator` trên laptop, lệnh container trong CI và Job Template của Controller/AWX.
- Xử lý những ngoại lệ do kiến trúc CPU, project commit, inventory, runtime mounts, network và credentials khác nhau.
- Chẩn đoán drift, version conflict và lỗi registry/pull policy.
- Thiết kế release, promotion, kiểm soát chuỗi cung ứng, rollback và quản lý secret an toàn.

## 2. EE chứa gì và không chứa gì?

Một EE là **container image dùng để chạy Ansible từ control node**. Thành phần điển hình:

| Thành phần | Ví dụ | Lý do đóng gói |
|---|---|---|
| Base OS và thư viện hệ thống | RPM-based base, OpenSSH client, Git | Cung cấp môi trường thực thi nhất quán |
| `ansible-core` | Phiên bản được dự án kiểm thử | Xác định engine, module builtin, cách xử lý playbook |
| `ansible-runner` | Runner tương thích | Hỗ trợ tích hợp các công cụ tự động hóa và Controller |
| Ansible collections | `ansible.posix`, `community.general` | Module/plugin cần cho playbook |
| Python packages | `jmespath`, `netaddr`, `pywinrm` nếu cần | Phụ thuộc Python của plugin/module phía controller |
| Public CA certificates | CA nội bộ được phê duyệt | Xác minh endpoint TLS phù hợp |

**Không đóng gói vào image:** Vault password, SSH private key, production API token, tài khoản cloud, inventory bí mật, khóa ký riêng hoặc file cấu hình chứa credential. Những thứ này phải do Vault, secret manager, Controller Credential hoặc kênh cấp runtime bảo vệ và chỉ xuất hiện trong job được phép sử dụng.

### Phân biệt EE và các đầu vào khác của Ansible

~~~mermaid
flowchart TB
    A["EE image<br/>Ansible, Runner, Collections<br/>Python, OS packages"] --> J["Ansible job"]
    B["Project revision<br/>Playbook, roles, templates"] --> J
    C["Inventory / extra vars / ansible.cfg"] --> J
    D["Credential được cấp lúc chạy<br/>SSH, Vault, cloud API"] --> J
    E["Container engine / network<br/>mounts / CPU architecture"] --> J
    J --> F["Managed nodes<br/>Linux, Windows, network devices"]
~~~

EE chuẩn hóa **runtime** nhưng không thay thế Git commit, inventory, quyền truy cập, network, vault hoặc trạng thái của managed node. Hai job chạy cùng EE digest vẫn có thể khác kết quả nếu một job có project revision cũ, inventory khác hoặc thiếu quyền kết nối.

## 3. Vì sao tag không đồng nghĩa image bất biến?

Một image thường được tham chiếu bằng tag:

~~~text
registry.example.invalid/infra/ansible-ee:2026.12.01-1
~~~

Tag là **tên tham chiếu** dễ đọc nhưng về nguyên tắc có thể bị ghi đè, trừ khi registry thực thi chính sách immutable tags. Với `:latest`, khả năng hai thời điểm kéo hai image khác nhau càng cao.

Một tham chiếu dựa trên digest:

~~~text
registry.example.invalid/infra/ansible-ee@sha256:<64-ký-tự-hex>
~~~

`<64-ký-tự-hex>` chỉ là chỗ giữ chỗ mô tả cấu trúc, **không phải digest hợp lệ để kéo image**. Giá trị thật được lấy từ registry sau khi push. Digest xác định nội dung OCI image manifest; khi manifest đổi, hash đổi.

| Loại tham chiếu | Công dụng | Mức ổn định |
|---|---|---|
| `:latest` | Lab nhanh | Thấp; tag có thể thay đổi |
| `:2026.12.01-1` | Định danh release cho con người | Tốt nếu registry chống ghi đè tag |
| `@sha256:...` | Thực thi một artifact cụ thể | Mạnh nhất cho nhận diện image |
| Local image ID | Phục vụ quản lý image trong container engine | Không nên dùng thay registry manifest digest |

**Một digest không đảm bảo registry sẽ giữ artifact mãi mãi.** Nếu registry xóa image/layers, có thể không pull lại được. Khi yêu cầu rollback hoặc kiểm toán dài hạn, cần retention policy, mirror hoặc lưu trữ OCI artifact.

### Trường hợp multi-architecture

Một OCI index/manifest list có thể chứa bản `linux/amd64` và `linux/arm64`. Cùng **index digest** có thể dẫn đến các manifest theo kiến trúc khác nhau. Vì vậy:

- Ghi rõ kiến trúc của laptop, CI runner và execution nodes.
- Kiểm thử từng kiến trúc được hỗ trợ.
- Nếu cần môi trường sát nhau nhất, dùng cùng platform, ví dụ `linux/amd64`; trên macOS/Windows laptop, container chạy trong Linux VM hoặc WSL.
- Khi điều tra drift, so digest của manifest được runtime sử dụng, không chỉ index digest.

**Cùng image digest không đồng nghĩa mọi file, host kernel, mount và network đều giống nhau.**

## 4. Quy trình một image cho ba nơi

~~~mermaid
flowchart TD
    A["EE definition + dependency pins<br/>Git commit"] --> B["Trusted EE build pipeline"]
    B --> C["Build image ứng viên"]
    C --> D["Verify deps, smoke/integration tests<br/>scan + SBOM"]
    D --> E{"Đạt gate?"}
    E -- Không --> X["Dừng, không publish"]
    E -- Có --> F["Push vào container registry"]
    F --> G["Lấy registry digest"]
    G --> H["Release manifest được bảo vệ"]
    H --> L["Laptop / ansible-navigator"]
    H --> M["CI / syntax + integration tests"]
    H --> N["Controller / Job Template"]
~~~

Pipeline chỉ xây image khi source EE hoặc dependency thay đổi. CI kiểm tra playbook, laptop và Controller **pull image đã phê duyệt**; chúng không tự chạy `pip install` hoặc `ansible-galaxy collection install` phiên bản mới mỗi lần bắt đầu job.

Cần ghi nhận **hai định danh** cho mỗi lần triển khai:

1. `ee_image_ref` theo digest: môi trường thực thi.
2. Git commit hoặc `project_revision`: playbook/roles/templates được chạy.

Nếu thay project commit mà giữ EE digest, đó là một bản phát hành automation mới. Nếu thay EE mà giữ project commit, vẫn cần kiểm thử lại tổ hợp này vì runtime đã khác.

## 5. Khai báo EE theo Ansible Builder v3

Ansible Builder đọc `execution-environment.yml`, tạo build context và Dockerfile/Containerfile, rồi nhờ Podman/Docker xây image. Schema Builder 3.x dùng `version: 3`. Builder hiện yêu cầu **base image RPM-based** có `dnf` hoặc `microdnf`; không tự đổi sang Ubuntu/Debian/Alpine mà mong hoạt động tương tự.

Cấu trúc ví dụ:

~~~text
ansible-project/
├── execution-environment.yml
├── requirements.yml
├── requirements.txt
├── bindep.txt
├── playbooks/
│   ├── verify-ee.yml
│   └── site.yml
├── inventories/
│   ├── lab/hosts.yml
│   └── production/hosts.yml
└── release/
    └── ee-image-ref.txt      # Được pipeline phát hành ghi nhận
~~~

### 5.1. `execution-environment.yml`

~~~yaml
---
version: 3

images:
  base_image:
    # Ví dụ base image để học, tag này có thể thay đổi theo thời gian.
    # Production cần pin base đã duyệt bằng @sha256:digest thực tế.
    name: quay.io/centos/centos:stream9

dependencies:
  ansible_core:
    package_pip: ansible-core==2.18.8
  ansible_runner:
    package_pip: ansible-runner==2.4.1
  galaxy: requirements.yml
  python: requirements.txt
  system: bindep.txt

options:
  package_manager_path: /usr/bin/dnf
~~~

Các phiên bản `ansible-core==2.18.8` và `ansible-runner==2.4.1` **chỉ là ví dụ về cú pháp ghim**, không phải khuyến nghị phiên bản hiện hành cho production. Khi tạo môi trường thực, chọn bộ phiên bản còn được hỗ trợ và tương thích với Collections, Builder, Python, Controller và hệ điều hành đích.

Bản thân `quay.io/centos/centos:stream9` là **tag mutable**. Để build lặp lại đáng tin hơn, thay base image bằng **digest đã kiểm tra** từ nguồn đáng tin, giới hạn bản package và kiểm soát repository dùng khi build.

### 5.2. `requirements.yml` dành cho Ansible Collections

~~~yaml
---
collections:
  - name: ansible.posix
    version: "==2.0.0"
  - name: community.general
    version: "==10.6.0"
~~~

Hai phiên bản là ví dụ minh họa. Với production, lựa chọn phụ thuộc playbook và khả năng tương thích `requires_ansible`. Một collection có thể phụ thuộc collection, Python hoặc gói hệ thống khác; **pin phần tử trực tiếp chưa có nghĩa toàn bộ cây phụ thuộc được khóa tuyệt đối**.

### 5.3. `requirements.txt` dành cho Python

~~~text
jmespath==1.0.1
netaddr==1.3.0
~~~

Tránh chỉ khai báo `requests>=2` hoặc cài theo `latest` trong image production. Khi cần tái lập cao, sử dụng lock/constraint và nguồn gói được kiểm soát, kiểm tra cả phụ thuộc gián tiếp.

### 5.4. `bindep.txt` dành cho system packages

~~~text
git [platform:rpm]
openssh-clients [platform:rpm]
~~~

Đây là định dạng `bindep` cho hệ thống RPM. Không nhầm file này với `apt requirements` hoặc `pip requirements`. Chỉ đưa gói thực sự cần vào image, vì mỗi thư viện/binary làm tăng kích thước và diện tích phải vá.

| Thành phần cấu hình | Tác dụng |
|---|---|
| `images.base_image.name` | Nền hệ điều hành và thư viện ban đầu |
| `dependencies.ansible_core` | Phiên bản Ansible engine |
| `dependencies.ansible_runner` | Phiên bản runtime Runner |
| `dependencies.galaxy` | Collections và roles theo requirements |
| `dependencies.python` | Thư viện Python |
| `dependencies.system` | Gói RPM qua bindep |
| `options.package_manager_path` | `dnf` hoặc `microdnf` tương thích base |

**Không đưa Vault password, private key, API token hay registry secret vào các file build này.** Copy secret vào một layer rồi xóa ở layer sau **không xóa nội dung khỏi layer trước**.

## 6. Tạo build context và build image

Máy build cần `ansible-builder`, container engine Podman hoặc Docker, cùng quyền truy cập các registry/repository cần thiết. Kiểm tra công cụ:

~~~bash
ansible-builder --version
podman --version
~~~

### Tạo Containerfile để review

~~~bash
# Đứng ở thư mục chứa execution-environment.yml
ansible-builder create
~~~

`create` chỉ tạo context và build instruction, **chưa chạy build**. Đây là thời điểm xem các bước cài Python, collections, gói OS và file được copy. Đừng đưa credential vào context hoặc build logs.

### Build image

~~~bash
IMAGE_TAG="registry.example.invalid/infra/ansible-ee:2026.12.01-1"

ansible-builder build \
  --container-runtime podman \
  --tag "$IMAGE_TAG"
~~~

`registry.example.invalid` là tên miền dành riêng cho ví dụ, không hoạt động nếu chưa được thay bằng registry thật. Builder sẽ tạo các stage `Base`, `Galaxy`, `Builder` và `Final` để tập hợp dependency thành image.

**Không thể suy ra cùng image digest sau hai lần build chỉ từ việc dùng lại một file YAML.** Kết quả còn phụ thuộc base tag/digest, phiên bản Builder, thời điểm repository RPM/PyPI/Galaxy cung cấp package, kiến trúc, build arguments và thứ tự dependency.

### Kiểm tra nội dung image vừa build

~~~bash
podman run --rm \
  --entrypoint /bin/sh \
  "$IMAGE_TAG" \
  -c 'ansible --version && ansible-runner --version && ansible-galaxy collection list'

podman run --rm \
  --entrypoint /bin/sh \
  "$IMAGE_TAG" \
  -c 'python3 -m pip show jmespath netaddr'
~~~

Kết quả `ansible --version` và `collection list` **trong EE** là thông tin cần lưu vào build report; chạy lệnh bên ngoài container trên laptop không chứng minh EE đang có phiên bản đó.

## 7. Kiểm thử trước khi phát hành

Build thành công không đủ điều kiện phát hành production. Bộ kiểm tra tối thiểu nên có:

- **Package validation:** Ansible, Runner, Python và Collections đúng phiên bản dự kiến.
- **Plugin validation:** `ansible-doc -t module` hoặc import thử plugin/module thực sự cần.
- **Syntax validation:** `ansible-playbook --syntax-check` trên playbook của project với input lab hợp lệ.
- **Smoke test:** chạy một playbook `localhost` trong EE.
- **Integration test:** kết nối được tới Linux/Windows/network device lab bằng credential lab, không dùng secret production.
- **Idempotence/health:** chạy thử trên môi trường staging, kiểm tra postconditions và `--check --diff` khi module có hỗ trợ.
- **Security checks:** scan CVEs, SBOM, kiểm tra nguồn base/collections, registry permissions và policy.
- **Runtime checks:** UID, mount đường dẫn project, quyền đọc file, CA và network của môi trường thực thi dự kiến.

Ví dụ `playbooks/verify-ee.yml`:

~~~yaml
---
- name: Smoke test runtime Ansible trong EE
  hosts: localhost
  connection: local
  gather_facts: false

  tasks:
    - name: Xác nhận Ansible có thông tin phiên bản
      ansible.builtin.assert:
        that:
          - ansible_version.full is defined
          - ansible_playbook_python is defined
        success_msg: "Ansible runtime trong EE sẵn sàng."

    - name: In metadata không nhạy cảm phục vụ audit
      ansible.builtin.debug:
        msg:
          - "Ansible: {{ ansible_version.full }}"
          - "Python: {{ ansible_playbook_python }}"
~~~

Smoke test này chỉ xác minh runtime căn bản, **không** thử mọi collection hoặc kết nối production. Với `hosts: localhost` bên trong EE, “localhost” chính là **container** (theo cơ chế runtime), không phải máy laptop vật lý.

Chạy bằng Navigator trên image local vừa build:

~~~bash
ansible-navigator run playbooks/verify-ee.yml \
  -i 'localhost,' \
  --execution-environment-image "$IMAGE_TAG" \
  --mode stdout \
  --pull-policy never
~~~

`--pull-policy never` bảo đảm không tự pull thêm image; lệnh sẽ lỗi nếu image chưa có trong local store của container engine đang dùng. Đây là lựa chọn hợp lý khi kiểm tra đúng artifact vừa build.

## 8. Push image và lấy digest của manifest đã phát hành

Chỉ pipeline phát hành được phê duyệt mới có quyền push lên repository EE chính thức. Cấp registry credential qua pipeline secret store hoặc tương tác an toàn; không nhúng mật khẩu vào `Containerfile`, `requirements.yml` hay command line có history.

~~~bash
# Đăng nhập minh họa. Phải thay registry.example.invalid bằng registry thật.
podman login registry.example.invalid
~~~

Với Podman, tùy chọn `--digestfile` giúp ghi digest của manifest **sau khi push**:

~~~bash
IMAGE_TAG="registry.example.invalid/infra/ansible-ee:2026.12.01-1"
DIGEST_FILE="./published-digest.txt"

podman push --digestfile "$DIGEST_FILE" "$IMAGE_TAG"

# Trong ví dụ, IMAGE_TAG có dạng repository:tag và không dùng port tùy ý.
REPOSITORY="${IMAGE_TAG%:*}"
DIGEST="$(cat "$DIGEST_FILE")"
EE_REF="${REPOSITORY}@${DIGEST}"

printf '%s\n' "$EE_REF"
~~~

Ở đây biểu thức shell `${IMAGE_TAG%:*}` minh họa tách tag khỏi tên repository. Nếu registry có hostname với port (ví dụ `host:5000`), phải dùng cách parse OCI reference đáng tin cậy thay vì cắt chuỗi tùy tiện. Đối với đa kiến trúc, phân biệt digest của image index với manifest của từng platform.

**Tại sao lấy digest sau khi push?** Container engine có thể chuyển đổi định dạng hoặc compression khi đưa image lên registry. Image ID local không nhất thiết bằng digest của manifest mà người dùng sẽ pull. Mốc phát hành đúng là **repository@digest của artifact mà registry đã lưu**.

### Release manifest

Ví dụ mô tả một bản ghi phát hành:

~~~yaml
# Cấu trúc mẫu; những giá trị trong <...> cần thay bằng dữ liệu thật
release: "2026.12.01-1"
image: "registry.example.invalid/infra/ansible-ee@sha256:<digest-thực-tế>"
ee_definition_commit: "<git-commit-da-duyet>"
ansible_core: "2.18.8"
ansible_runner: "2.4.1"
platform: "linux/amd64"
security_gate: "approved"
~~~

Tệp `release/ee-image-ref.txt` hoặc một release artifact tương đương được pipeline tạo từ **giá trị đã xác minh**, chứ không phải do người dùng tự điền một hash. Khi promote sang registry mirror khác, nếu manifest bị chuyển định dạng hoặc digest thay đổi, phải xác minh artifact tại registry đích và ghi lại tham chiếu mới theo chính sách.

### Tag, digest và tính bất biến

| Định danh | Dễ đọc? | Bị thay đổi mà giữ cùng tên? | Khi nào dùng |
|---|---|---|---|
| `:latest` | Có | Có | Thử nghiệm không cần tái lập |
| `:2026.12.01-1` | Có | Có nếu registry cho ghi đè | Release label và giao tiếp |
| `@sha256:...` | Ít | Không thể chuyển sang manifest khác mà giữ digest | **CI, laptop, Controller, rollback** |

Nếu registry xóa artifact, digest vẫn định danh đúng nội dung nhưng không còn pull được. Vì vậy retention/mirror/backup là một phần của chiến lược phát hành bất biến.

## 9. Dùng đúng image trên máy cá nhân

Người phát triển dùng Linux/macOS/Windows với Linux container runtime phù hợp và `ansible-navigator`. Trước hết nhận tham chiếu digest từ release manifest đã được phê duyệt.

~~~bash
EE_REF="$(cat release/ee-image-ref.txt)"

# Pull image theo digest
podman pull "$EE_REF"

# Kiểm tra engine/runtime trong EE
ansible-navigator exec \
  --execution-environment-image "$EE_REF" \
  --pull-policy never \
  -- ansible --version

# Kiểm tra playbook bằng chính runtime image đó
ansible-navigator run playbooks/site.yml \
  -i inventories/lab/hosts.yml \
  --execution-environment-image "$EE_REF" \
  --mode stdout \
  --pull-policy never \
  --syntax-check

# Xem trước thay đổi ở môi trường lab
ansible-navigator run playbooks/site.yml \
  -i inventories/lab/hosts.yml \
  --execution-environment-image "$EE_REF" \
  --mode stdout \
  --pull-policy never \
  --check --diff
~~~

`--pull-policy missing` cũng có thể dùng để tự pull đúng digest khi chưa có local; `never` chủ động yêu cầu pull trước. Tùy cấu hình, Navigator sử dụng Podman hoặc Docker. Container engine có kho image riêng, nên đã `podman pull` không có nghĩa Docker cũng nhìn thấy image; chọn cùng engine bằng cấu hình Navigator hoặc `--container-engine` khi cần.

**Không xem `--check --diff` là chứng minh toàn bộ thay đổi an toàn.** Nhiều module mô phỏng không đầy đủ; `--diff` có thể làm lộ secret khi thay đổi file nhạy cảm. Chỉ dùng inventory lab và log được quản lý, bổ sung integration tests thật trước production.

### Các khác biệt laptop vẫn có thể gây lỗi

- Workspace bind mount, file mode và thư mục làm việc khác.
- SSH agent, `~/.ssh`, file Vault hoặc CA nội bộ không mặc nhiên nằm trong image.
- Kết nối VPN, DNS, proxy trên laptop khác execution node của Controller.
- Mac/Windows dùng VM/WSL có kernel, network và architecture riêng.
- Nếu dùng thêm local `ANSIBLE_COLLECTIONS_PATH` hoặc mount plugin bên ngoài image, bạn đã thay đổi dependency thực thi, dù digest không đổi.

## 10. Dùng EE trong CI mà không build lại

Một job CI phải **nhận image digest từ nguồn đã duyệt** rồi chạy playbook/test trong image ấy, thay vì tự kéo collection mới hoặc build EE tại từng lần chạy.

Ví dụ GitHub Actions dành cho kiểm tra syntax, giả định `ee-image-ref.txt` được cấp từ nguồn được bảo vệ và Docker có sẵn:

~~~yaml
name: Validate Ansible with approved EE

on:
  pull_request:
    branches: [main]

permissions:
  contents: read

jobs:
  syntax:
    runs-on: ubuntu-latest
    timeout-minutes: 20

    steps:
      - name: Checkout PR for isolated testing
        uses: actions/checkout@v4
        with:
          persist-credentials: false

      - name: Select trusted EE
        shell: bash
        env:
          # Ví dụ: repository/org variable được quản trị ngoài PR.
          EE_REF: ${{ vars.APPROVED_EE_REF }}
        run: |
          set -euo pipefail
          test -n "$EE_REF"
          case "$EE_REF" in
            registry.example.invalid/infra/ansible-ee@sha256:*) ;;
            *) echo "Image ref không được chấp nhận" >&2; exit 1 ;;
          esac
          printf 'EE_REF=%s\n' "$EE_REF" >> "$GITHUB_ENV"

      - name: Pull approved EE by digest
        run: docker pull "$EE_REF"

      - name: Syntax-check inside EE
        shell: bash
        run: |
          docker run --rm \
            -v "$PWD:/work:ro" \
            -w /work \
            --entrypoint ansible-playbook \
            "$EE_REF" \
            -i inventories/lab/hosts.yml \
            playbooks/site.yml --syntax-check
~~~

Đây là **mẫu kiến trúc**, chưa phải workflow có thể chạy nguyên xi: `registry.example.invalid`, các đường dẫn và `APPROVED_EE_REF` cần cấu hình thật. Với third-party actions production nên pin **full commit SHA được xác minh**, thay vì chỉ dùng `actions/checkout@v4` như ví dụ đơn giản.

**Ranh giới an toàn:** CI của PR chưa được tin cậy có thể thực thi code/plugin do PR cung cấp. Vì vậy **không cấp production secrets, network đến production hoặc quyền push image** cho job PR; chạy trên runner cô lập. Tham chiếu `APPROVED_EE_REF` phải lấy từ cấu hình được bảo vệ **ngoài nội dung PR**, vì người gửi PR có thể sửa tệp trong repository. Một digest có cú pháp hợp lệ cũng không đảm bảo image đáng tin nếu attacker có thể tự chọn registry/image.

Job build EE và job kiểm tra PR là hai loại công việc khác nhau:

| Job | Nhiệm vụ | Credential được cấp |
|---|---|---|
| EE candidate build | Dựng image mới khi dependency thay đổi | Quyền đọc nguồn dependency được phê duyệt |
| EE verification | Scan, kiểm thử, tạo SBOM/provenance | Lab/test credentials, không production |
| EE publish | Push image đã qua gate, ghi digest | **Registry push credential**, chỉ pipeline tin cậy |
| Playbook PR CI | Lint/syntax/integration trong EE đã duyệt | Token chỉ đọc và lab data |
| Production deployment | Dùng EE digest đã duyệt và project revision đã merge | Production credentials, runner và network được bảo vệ |

## 11. Chọn cùng EE trong Automation Controller/AWX

**Automation Controller** điều phối Job Templates, Project, Inventory, Credentials và các execution nodes. EE là image runtime mà job template được cấu hình sử dụng.

Quy trình khái quát (tên menu khác nhau theo Controller/AAP/AWX version):

1. Vào khu vực **Execution Environments** trong Controller.
2. Tạo bản ghi EE, đặt tên dạng `infra-ee-2026.12.01-1`.
3. Điền trường **Image** là `registry/repository@sha256:<digest-thật>` **nếu phiên bản Controller/runtime chấp nhận tham chiếu digest**.
4. Nếu UI/phiên bản chỉ hỗ trợ tag, dùng **immutable tag do registry bảo vệ** rồi đối chiếu digest image thực tế trên execution node.
5. Chọn **Registry Credential** cho private registry, tách biệt với Machine/SSH/WinRM/Vault Credential.
6. Cấu hình pull policy phù hợp, giới hạn Organization/RBAC.
7. Gắn EE này vào **Job Template** của project và kiểm tra inventory, project revision, secrets, extra vars được phép.
8. Chạy job staging/canary, xác minh health và phiên bản runtime thực tế rồi mới mở rộng.

### Pull policy làm gì?

| Pull policy | Hành vi | Nguy cơ khi tag mutable |
|---|---|---|
| **Always pull** | Cố pull trước mỗi job | Tag có thể trỏ tới image mới mà không đổi Job Template |
| **Only pull if not present** | Dùng local image khi đã có | Các execution nodes có thể lưu bản cũ khác nhau |
| **Never pull** | Chỉ chạy image đã tồn tại | Node thiếu image gây lỗi; cần phân phối trước |

Với `repository@digest`, mọi pull hợp lệ đều phải khớp manifest được định danh; pull policy chỉ còn quyết định cách tải/cache và điều kiện offline. Với tag thường, **pull policy không thay thế digest pin**.

### Vì sao Controller có thể khác laptop dù image giống nhau?

| Khía cạnh | Laptop | CI | Controller |
|---|---|---|---|
| EE digest | Release manifest | Trusted CI variable | EE object / Job Template |
| Project source | Working tree có thể chưa commit | PR SHA/merge commit | Project sync revision |
| Inventory | Dev/lab | Lab/test | Controller Inventory |
| Secrets | Lab/user credential | Tài khoản test | Controller Credential |
| Runtime mount | Workspace cá nhân | CI workspace | Runner mounts |
| Network | VPN/proxy cá nhân | Runner network | Execution node/mesh |
| Platform | Có thể ARM64 | Thường x86_64 | Tùy execution node |
| Logging | Terminal | CI artifact/logs | Job events, RBAC, retention |

**Cùng image digest là điều kiện cần cho toolchain nhất quán, không phải toàn bộ điều kiện đủ.** Ghi lại cả project commit, inventory, runtime, quyền/credential scope và kết quả postconditions khi audit.

## 12. Promotion dev → staging → production

Đừng dựng ba image “tương tự” cho ba môi trường nếu mục tiêu là sử dụng đúng bản đã được kiểm thử. Thay vào đó:

~~~text
EE Candidate (digest A)
     |
     +----> Kiểm thử toolchain / security scan
     |
     +----> Staging: project commit X, digest A
     |
     +----> Phê duyệt + lưu release manifest
     |
     +----> Production: project commit X, digest A
~~~

Nội dung **thay đổi hợp lệ** giữa staging và production gồm inventory, credentials được cấp khi chạy và các biến cấu hình có kiểm soát. **Không** cho phép job production tự cài thêm collection hoặc dùng một image được rebuild riêng sau khi staging đã đạt.

Nếu phải đẩy image qua registry mirror hoặc region khác, xác minh artifact sau copy; thay đổi compression/manifest index có thể làm digest tại registry đích khác. Không tự khẳng định hai manifest là cùng artifact khi chưa có bằng chứng.

### Phát hành nên ghi gì?

~~~yaml
# Release manifest chỉ để minh họa
ee_image_ref: "registry.example.invalid/infra/ansible-ee@sha256:<digest-thật>"
ee_definition_commit: "<git-sha-nguồn>"
automation_project_commit: "<git-sha-playbook>"
platform: "linux/amd64"
inventory_release: "production-2026.12"
approval: "change-record-1234"
~~~

Những giá trị trong dấu `<...>` là placeholder. **Không** ghi Vault password, token, khóa SSH vào manifest, job logs hoặc image labels. Có thể thêm SBOM, chữ ký, scan result và provenance cho audit.

## 13. Rollback EE và giới hạn của rollback

Nếu EE mới nâng collection rồi gây lỗi, hãy sử dụng **digest của EE trước** cùng với **project commit đã được kiểm thử với EE đó**. Không sửa image cũ hoặc ghi đè tag `latest`.

~~~text
Release A: EE digest A + Project commit X -> PASS
Release B: EE digest B + Project commit Y -> FAIL

Rollback được kiểm soát:
  EE digest A + Project commit X
  xác minh canary -> tiếp tục rollout nếu đạt
~~~

**Rollback EE không tự hoàn tác trạng thái managed node.** Playbook có thể đã thay database, package, firewall, route hoặc file cấu hình. Cần rollback riêng ở lớp hạ tầng/dữ liệu, không chỉ chọn lại image trong Controller.

Một bản rollback có giá trị khi:

- Registry vẫn giữ artifact digest cũ.
- Dependency/runtime cũ còn tương thích với project revision dự kiến.
- Cấu hình inventory/secret được xác minh.
- Có kênh truy cập managed nodes và test sau phục hồi.
- Những thao tác không đảo được đã được xác định từ trước.

## 14. Những dạng drift thường gặp

| Drift | Triệu chứng | Cách xử lý |
|---|---|---|
| Tag drift | `:latest` trỏ sang image khác sau một đợt build | Pin manifest digest và immutable tags |
| Base drift | Build lại từ `stream9` mutable cho kết quả mới | Ghim base image digest |
| Galaxy drift | Collection/role được tự động nâng | Ghim direct deps, kiểm tra transitive deps |
| Python drift | Plugin báo import hoặc signature khác | Lock/constraint Python, test dependency tree |
| System drift | RPM repository thay đổi | Mirror/snapshot gói, kiểm soát base |
| Runner drift | UID, working directory, mount khác | Chuẩn hóa runtime configuration và test trên Controller |
| Project drift | Laptop chạy code chưa commit | Ghi rõ Git revision, chạy test trên commit chính thức |
| Image-store drift | Podman đã pull, Docker không có image | Dùng cùng container engine hoặc pull đúng engine |
| Architecture drift | AMD64 pass nhưng ARM64 fail | Test platform, image index, native libraries |
| Credential drift | Controller thiếu SSH hoặc vault ID | Cấp secret đúng lúc chạy, không bake vào image |
| Network drift | Laptop qua VPN, Controller không có route | Test từ execution node thật |
| Registry drift | Một node giữ cache cũ | Digest pin, audit pull policy và cache |

**Không chữa lỗi thiếu dependency bằng cách SSH vào execution node rồi `pip install` hoặc `ansible-galaxy install` thủ công.** Container mới có thể xóa thay đổi này, các node khác không đồng bộ. Sửa EE definition, build release mới, kiểm thử và promote digest mới.

## 15. An ninh cho chuỗi cung ứng EE

Một EE chạy plugins/collections Python có thể kết nối hạ tầng quan trọng. Nó là artifact có khả năng thực thi mã, không phải một file cấu hình vô hại.

### Không nhúng secret vào layer

~~~yaml
# MẪU KHÔNG AN TOÀN - không sử dụng
additional_build_steps:
  append_final:
    - RUN echo 'VAULT_PASSWORD=secret' > /etc/ansible/vault-password
~~~

Xóa file trong một lệnh build/layer sau không bảo đảm secret biến mất khỏi lịch sử/layer cũ. Thay vào đó, credential dùng để build từ private sources được cấp qua cơ chế an toàn của build pipeline; credential để chạy playbook được cấp **khi thực thi**.

### Những kiểm soát nên có

- Trusted build pipeline riêng: PR không tin cậy không được push image production.
- Base image và dependencies được pin, có nguồn gốc kiểm soát.
- Registry có TLS đáng tin cậy, RBAC, immutable tags và retention.
- Quét CVE/license, lập SBOM và provenance, ký/xác minh image nếu hệ thống hỗ trợ.
- Giới hạn ai được sửa EE definition, scripts, requirements và pipeline phát hành.
- Không mount Docker socket đặc quyền hoặc credential production vào runner kiểm thử PR.
- Kiểm soát image digest trên execution nodes, log job và artifact.
- Khi cần vá CVE, tạo **digest mới**, chạy gate và cập nhật theo quy trình; “immutable” không nghĩa là image cũ an toàn vĩnh viễn.

## 16. Checklist trước khi triển khai production

| Điều cần xác nhận | Bằng chứng cần có |
|---|---|
| EE definition đúng schema Builder v3? | Version và build logs |
| Base image đã được phê duyệt? | Tên registry và base digest |
| Ansible/Runner/Collections đúng phiên bản? | Output chạy **trong EE** |
| Python/system packages đủ và được kiểm soát? | Lock/requirements, scan và smoke test |
| Image đã được kiểm thử thật? | Kết quả syntax/integration/idempotence trên lab |
| Digest lấy từ manifest sau push? | OCI ref, push report |
| Release manifest từ nguồn tin cậy? | Signed/approved manifest hoặc protected config |
| Laptop, CI, Controller dùng cùng digest? | Navigator/CI variables/Controller EE object |
| Platform và runtime tương thích? | OS/arch/mounts/connection validation |
| PR có được tiếp cận credential production? | **Không**; kiểm tra quyền runner và workflow |
| Controller có registry credential phù hợp? | Pull thành công từ execution node |
| Project revision/inventory được ghi lại? | Job record, commit SHA, inventory |
| Đã có phương án rollback? | EE digest cũ, project commit tương thích, backup |
| Có postcondition/healthcheck? | Kết quả trên canary và môi trường staging |

## 17. Bài thực hành

### Bài 1 — Phân loại thành phần

Chọn những thành phần nên nằm trong EE: `ansible-core`, `ansible.posix`, `jmespath`, `ansible-runner`, `vault password`, `SSH private key`, `inventory production`, `Git commit của playbook`. Giải thích vì sao những thành phần còn lại phải được cấp từ project hoặc runtime.

### Bài 2 — Tạo và kiểm tra EE Builder v3

Tạo các file mẫu ở mục 5 trong một repository lab. Dùng `ansible-builder create` để xem Containerfile, rồi build image với tag lab. Chạy `ansible --version` và `ansible-galaxy collection list` trong container. Vì sao hai lần build từ cùng `version: 3` chưa chắc có cùng digest?

### Bài 3 — Phát hành theo digest

Trong registry thử nghiệm, push một image EE bằng tag release và lấy digest bằng `podman push --digestfile`. Tạo release manifest chứa tham chiếu `repository@digest` và dùng giá trị đó chạy `ansible-navigator`. So sánh với hành vi của tag mutable.

### Bài 4 — Điều tra sự khác nhau giữa laptop và Controller

Hai job dùng cùng EE digest nhưng một job báo thiếu file `~/.config/app.yml` và job kia thành công. Hãy so `project revision`, user, home directory, bind mounts, `ansible.cfg` và runtime working directory. Đề xuất cách dùng đường dẫn gắn với `playbook_dir` hoặc biến cấu hình rõ ràng.

### Bài 5 — Nâng cấp collection có kiểm soát

EE A dùng collection cũ; EE B nâng collection rồi gây lỗi tại staging. Hãy xác định phải rollback **EE digest**, **project commit** và **trạng thái hạ tầng** nào. Vì sao chỉ chuyển tag `latest` về bản cũ không phải phương án truy vết tin cậy?

### Bài 6 — Thiết kế CI/CD an toàn

Hãy vẽ pipeline gồm build candidate EE, scan/test, publish digest, validate playbook PR và deploy production. Nêu job nào có quyền push registry, job nào có Vault/SSH production secrets và vì sao job PR không được dùng quyền đó dù chỉ chạy syntax check.

### Câu hỏi ôn tập

1. Vì sao tag có thể trỏ tới image khác khi giữ nguyên tên?
2. Digest nhận diện image manifest hay chỉ một tên release?
3. Vì sao cần lấy registry digest sau push, không dùng image ID local?
4. `ansible-builder create` và `ansible-builder build` khác nhau thế nào?
5. EE có chứa Vault password hoặc SSH private key không?
6. Vì sao cùng EE digest vẫn có thể cho kết quả khác khi inventory hoặc project commit thay đổi?
7. `--pull-policy never` có ý nghĩa gì?
8. Vì sao phải thử từng CPU architecture khi dùng OCI multi-arch index?
9. Controller Registry Credential có giống Machine Credential không?
10. Vì sao không nên cài thêm Python package trực tiếp trên execution node?
11. Một EE cũ có digest cố định có tự vá CVE không?
12. Rollback image có khôi phục được database/route đã bị playbook thay đổi không?

**Gợi ý:** (1) tag mutable; (2) manifest content; (3) push có thể thay manifest/compression; (4) create sinh context, build tạo image; (5) không; (6) đó là các đầu vào độc lập; (7) chỉ dùng image local; (8) mỗi platform có thể là manifest khác nhau; (9) không; (10) tạo drift ngoài image; (11) không, phải build và promote image mới; (12) không.

## 18. Tóm tắt

- **Execution Environment** đóng gói Ansible, Runner, Collections và Python/OS dependencies thành một runtime container.
- Để phát hành bất biến, **build một lần**, test, push và ghi `repository@sha256:digest` thực tế từ registry.
- Máy cá nhân, CI và Controller phải dùng **cùng digest đã phê duyệt**, không tự build lại hoặc kéo một tag có thể thay đổi.
- Ansible Builder v3 giúp mô tả runtime nhưng tính tái lập còn phụ thuộc base digest, transitive dependencies, repository và build toolchain.
- Cùng EE không đồng nghĩa mọi kết quả giống nhau: còn project revision, inventory, secrets, network, platform và volume mounts.
- Không bake production credentials vào image. Cần registry RBAC, kiểm tra nguồn gốc, scan, release manifest và kiểm soát quyền pipeline.
- Rollback EE giúp phục hồi runtime, **không tự rollback trạng thái máy đích**.

## Tài liệu chính thức

- [Ansible Builder — Execution environment definition v3](https://docs.ansible.com/projects/builder/en/latest/definition/): schema `version: 3` và các nhóm dependencies.
- [Ansible Builder — CLI usage](https://docs.ansible.com/projects/builder/en/latest/usage/): `ansible-builder create`, `build`, `--tag` và Podman/Docker.
- [Ansible Builder — Installation](https://docs.ansible.com/projects/builder/en/latest/installation/): yêu cầu base RPM và công cụ build.
- [Ansible — Running your execution environment](https://docs.ansible.com/projects/ansible/latest/getting_started_ee/run_execution_environment.html): chạy playbook trong EE bằng Navigator.
- [Ansible Navigator — Settings](https://docs.ansible.com/projects/navigator/settings/): image selection, pull policy, stdout và container runtime.
- [Ansible Runner — Execution environments](https://docs.ansible.com/projects/runner/en/latest/execution_environments/): Runner, container isolation và registry protected.
- [Ansible AWX — Execution Environments](https://docs.ansible.com/projects/awx/en/24.6.1/userguide/execution_environments.html): gắn image, registry credential và pull policy vào Job Template.
- [Red Hat Automation Controller — Execution environments](https://docs.redhat.com/en/documentation/red_hat_ansible_automation_platform/2.5/html/using_automation_execution/assembly-controller-execution-environments): cấu hình EE trong Controller.
- [Podman — Push](https://docs.podman.io/en/stable/markdown/podman-push.1.html): `--digestfile` ghi digest sau khi push.
