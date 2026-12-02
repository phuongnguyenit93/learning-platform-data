# Xây dựng image, ghim nguồn phụ thuộc và kiểm tra nội dung của Ansible Execution Environment

## 1. Vấn đề cần giải quyết

Một playbook Ansible có thể chạy tốt trên laptop nhưng thất bại trong CI hoặc Automation Controller vì khác phiên bản `ansible-core`, thiếu collection, sai Python SDK, không có system package hoặc sử dụng nguồn tải dependency khác. **Execution Environment (EE)** giải quyết phần lớn bài toán đó bằng cách đóng gói môi trường chạy Ansible thành **container image** gồm các công cụ và thư viện đã được lựa chọn.

Tuy nhiên, chỉ tạo được image chưa đủ. Nếu base image dùng tag `latest`, các Python package chỉ ghi `>=`, còn collections được cài không ghi version, hai lần build từ cùng một commit vẫn có thể tạo ra hai image **khác nội dung**. Để triển khai cấu hình nhất quán trên nhiều máy, cần đồng thời:

1. **Mô tả** image cần chứa những gì.
2. **Ghim** phiên bản, nguồn phân phối và khi cần cả digest/hash.
3. **Xây dựng** image trong môi trường có kiểm soát.
4. **Kiểm tra nội dung thực tế** của image sau khi build, không chỉ nhìn file khai báo.
5. **Phát hành và sử dụng** image theo digest hoặc bản đã được phê duyệt trong CI/Controller.

Bài học thuộc chương **Môi trường thực thi**, tiếp nối kiến thức inventory, kết nối, playbook, modules, collections, roles, Jinja2, Vault và kiểm tra thay đổi trước khi chạy của lộ trình quản lý cấu hình hạ tầng bằng Ansible.

Sau bài này, bạn có thể giải thích các tầng dependency của EE, viết định nghĩa `execution-environment.yml` cho Ansible Builder 3.x, xây dựng image, kiểm chứng collections/Python packages, áp dụng kiểm soát chuỗi cung ứng và chẩn đoán lỗi do khác môi trường.

> **Phạm vi:** Các lệnh và phiên bản dùng để minh họa cách thiết kế. Trước khi build thật, cần thay địa chỉ registry giả định và các bản ví dụ bằng bản phù hợp với nền tảng của tổ chức. Bài không giả định đã có quyền đăng nhập vào registry hay có sẵn Podman/Docker trên máy người học.

## 2. Execution Environment chứa gì và chạy ở đâu?

```mermaid
flowchart TD
    S[Source: EE definition + requirements + chính sách nguồn] --> B[ansible-builder]
    B --> I[OCI image: ansible-core + runner + collections + SDK + RPM]
    I --> R[CI runner hoặc Automation Controller]
    R --> A[ansible-playbook]
    A --> H[Managed hosts qua SSH / WinRM / API]
```

| Thành phần | Vai trò | Điểm cần kiểm chứng |
|---|---|---|
| **Base image** | Cung cấp hệ điều hành, Python và công cụ nền | Nhà phát hành, nguồn registry, kiến trúc CPU, digest, lỗ hổng |
| **`ansible-core`** | Chạy playbook, inventory, modules và connection plugins | Version và Python interpreter |
| **`ansible-runner`** | Hỗ trợ chạy Ansible từ công cụ điều phối | Version phù hợp với nền tảng điều khiển |
| **Collections** | Modules, roles, plugins theo namespace | Tên, version, nguồn, dependency, chữ ký nếu có |
| **Python packages** | SDK cho cloud, Kubernetes, HTTP, crypto và plugin | Version, dependency resolution, interpreter và index |
| **System packages** | Công cụ hoặc thư viện hệ điều hành như Git, SSH, `rsync` | Repository RPM, package/version thực sự cài |
| **Cấu hình runtime** | CA certificates, plugin paths, locale, cấu hình cần thiết | Không chứa secret cố định; hoạt động trên runner/Controller |

**EE không phải managed node.** Container EE thường chạy ở nơi điều khiển job, kết nối ra các máy được quản lý hoặc API. Gói Python có sẵn bên trong EE **không tự xuất hiện trên managed host**. Ví dụ module chạy từ xa trên Linux có thể cần thư viện tại host đích, trong khi module cloud dùng `delegate_to: localhost` thường cần SDK ngay trong EE.

**EE cũng không phải Docker image của ứng dụng cần triển khai.** Một image EE có thể chứa `ansible-core`, `kubernetes.core` và `kubectl`/SDK để điều khiển hạ tầng; image ứng dụng lại chứa chính phần mềm phục vụ người dùng. Hai loại image có quy trình vòng đời và quyền truy cập khác nhau.

### Khi nào EE đặc biệt hữu ích?

- Các thành viên cùng chạy Ansible nhưng dùng hệ điều hành/laptop khác nhau.
- Runner CI/CD cần bộ `ansible-core`, collection và SDK trùng môi trường production.
- Automation Controller/AWX chạy jobs bằng image đã quản lý và được phê duyệt.
- Nhiều roles dùng kết hợp plugin SSH, Ansible Vault, AWS, Kubernetes hoặc network APIs.
- Tổ chức cần quét lỗ hổng, truy vết nguồn dependency, lưu bản đã phát hành và có khả năng rollback.

## 3. Công cụ xây dựng: Ansible Builder và container runtime

**Ansible Builder** nhận tệp định nghĩa YAML, tạo build context và `Containerfile`/`Dockerfile`, sau đó có thể yêu cầu **Podman** hoặc **Docker** xây image. Với Ansible Builder **3.x**, tệp định nghĩa dùng `version: 3`; schema này khác các mẫu cũ của Builder v1.

| Công cụ/lệnh | Mục đích |
|---|---|
| `ansible-builder create` | Sinh build context và build instructions, **chưa build image** |
| `ansible-builder build` | Sinh build context rồi build image bằng container runtime |
| `podman images` / `docker images` | Xem các image cục bộ |
| `podman run` / `docker run` | Chạy lệnh bên trong image để xác minh nội dung |
| `ansible-galaxy collection list` | Liệt kê collections thực sự có trong môi trường hiện tại |
| `ansible-doc` | Tra tài liệu module/plugin theo FQCN trong runtime |
| `python -m pip list` | Liệt kê Python packages trong interpreter hiện tại |

Kiểm tra công cụ trên máy build:

```bash
ansible-builder --version
podman --version
# Neu su dung Docker thay Podman:
docker --version
```

Theo yêu cầu của Ansible Builder 3.x trong tài liệu chính thức, **base image phải thuộc hệ RPM có trình quản lý gói dnf hoặc microdnf** được hỗ trợ. Không chọn trực tiếp `python:3.12-slim` (Debian), Ubuntu hoặc Alpine làm base rồi mặc định Builder sẽ hoạt động giống Dockerfile tự viết. Nếu cần image nền tùy biến, trước hết xác minh package manager, kiến trúc, Python và chính sách phân phối.

Builder sử dụng nhiều giai đoạn như **Base → Galaxy → Builder → Final**: cài nền Ansible, tải collections, giải quyết dependencies, rồi đưa thành phần cần thiết vào image cuối. Không phải mọi thứ được tải trong bước build sẽ còn ở image cuối; **kiểm tra trên final image** mới trả lời nội dung runtime thực sự có gì.

## 4. Mô hình file dự án để build có thể tái tạo

Ví dụ một dự án cần các module `ansible.posix` và `community.general`, Python thư viện `jmespath` cho JSON query, cùng công cụ hệ thống `rsync`:

```text
ee-project/
├── execution-environment.yml
├── requirements.yml
├── requirements.txt
├── bindep.txt
├── inventory/
│   └── ci.yml
├── playbooks/
│   └── smoke.yml
└── .github/
    └── workflows/
        └── ee-build.yml
```

Các tệp trên là ví dụ về **cấu trúc sẽ tạo trong một dự án thực hành**; bài học hiện tại không tạo những tệp đó trong repository. Nếu doanh nghiệp đã có image EE chuẩn, có thể mở rộng từ image đó và chỉ thêm dependency thực sự cần.

### Bảng quản lý lớp phụ thuộc

| Nguồn | Khóa ban đầu | Cần làm thêm để kiểm soát chặt |
|---|---|---|
| Base image | `registry/repo:tag` | Ghim OCI digest `@sha256:...`, xác minh publisher/chữ ký |
| Ansible core/runner | `==` version | Kiểm tra versions và dependency Python được giải quyết |
| Galaxy collections | `namespace.name` + `version` | Kiểm tra transitive collection deps và chữ ký/nguồn registry |
| Pip packages | `package==version` | Kiểm soát index, hashes/lockfile và transitive packages |
| System/RPM | Gói trong `bindep.txt` | Repo snapshot, module stream, RPM NEVRA, GPG và trạng thái cập nhật |
| Image đã build | `repo:release-tag` | Ghi lại **image digest**, scan, manifest/SBOM và phê duyệt |

**Phân biệt `pin` và `lock`:** Ghi `ansible-core==2.17.9` là ghim **phiên bản trực tiếp**, nhưng không nhất thiết khóa mọi dependency gián tiếp. Ghi `community.general==10.4.0` giúp khóa collection trực tiếp, nhưng collection khác được nó yêu cầu theo khoảng phiên bản có thể thay đổi. **Image digest** khóa nội dung image cuối cùng đã được phát hành, còn khả năng **rebuild byte-for-byte** cần kiểm soát thêm nguồn, hệ sinh thái package, timestamp và công cụ build.

## 5. Viết `execution-environment.yml` theo schema Builder 3.x

Định nghĩa dưới đây trình bày cấu trúc hợp lệ của Ansible Builder 3.x. Các số version chỉ là **ví dụ chọn cho lab**, không phải tuyên bố bộ dependency này đã được kiểm thử trên mọi nền tảng. Dòng base image dùng tag đơn giản để dễ minh họa build; mục 7 sẽ hướng dẫn chuyển sang image reference khóa digest.

```yaml
# execution-environment.yml
---
version: 3

images:
  base_image:
    name: docker.io/redhat/ubi9:latest

dependencies:
  ansible_core:
    package_pip: ansible-core==2.17.9
  ansible_runner:
    package_pip: ansible-runner==2.4.0
  galaxy: requirements.yml
  python: requirements.txt
  system: bindep.txt
```

Giải thích các khóa:

- `version: 3`: chọn đúng schema định nghĩa EE cho Ansible Builder 3.x.
- `images.base_image.name`: nguồn base image RPM. `latest` cố tình **chưa an toàn cho tái tạo**; phải chuyển sang digest đã được phê duyệt trước khi build image sản xuất.
- `dependencies.ansible_core.package_pip`: định phiên bản Ansible thực thi trong container.
- `dependencies.ansible_runner.package_pip`: định phiên bản runner cho hệ điều phối.
- `dependencies.galaxy`: đường dẫn tệp collection requirements.
- `dependencies.python`: tệp dependency pip được cài vào image cuối.
- `dependencies.system`: tệp system packages theo cú pháp **bindep**.

Đây là mẫu tối giản; Builder v3 còn hỗ trợ `additional_build_files`, `additional_build_steps`, `build_arg_defaults`, `options`. Chỉ thêm khi có nhu cầu rõ ràng, và đừng dùng `RUN curl ... | bash` không kiểm soát để kéo thêm công cụ ngoài nguồn đã duyệt.

### 5.1. Ghim collections bằng `requirements.yml`

```yaml
# requirements.yml
---
collections:
  - name: ansible.posix
    version: '2.0.0'
  - name: community.general
    version: '10.4.0'
```

Cần kiểm tra các bản này có trên **Galaxy/Automation Hub đã được phê duyệt** và tương thích với phiên bản `ansible-core` và Python đã chọn. Nếu collection phụ thuộc collection khác, quá trình giải quyết dependency có thể kéo thêm bản ngoài danh sách trực tiếp; sau build phải liệt kê toàn bộ collection và đối chiếu với danh sách mong muốn.

Trong dự án thật, không dùng một `requirements.yml` có version range rộng nếu mục tiêu là reproducibility mạnh. Không pin theo nhánh Git có thể thay đổi nếu bạn muốn biết chính xác nội dung từng build; khi bắt buộc lấy từ Git, khóa commit và kiểm soát nguồn.

### 5.2. Ghim pip dependencies bằng `requirements.txt`

```text
# requirements.txt
jmespath==1.0.1
requests==2.32.3
```

Không liệt kê `ansible-core` và `ansible-runner` thêm lần nữa trong tệp này vì chúng đã khai báo ở hai khóa riêng. Với thư viện cloud như `boto3`/`botocore`, Kubernetes SDK hoặc plugin network, chọn bản phù hợp tài liệu collection và Python runtime; tránh đặt `latest` hoặc một khoảng rất rộng mà không kiểm thử.

**Ghim trực tiếp chưa khóa toàn bộ dependency bắc cầu**. `requests==2.32.3` còn phụ thuộc các package khác; pip có thể giải quyết bản phù hợp khác ở thời điểm khác. Với yêu cầu chặt chẽ, dùng constraints/lockfile do công cụ đã phê duyệt tạo, kiểm tra hashes khi cài và xây từ index hoặc wheelhouse được kiểm soát. Khi dùng pip `--require-hashes`, các gói transitively resolved cũng cần được khóa/hash đúng theo chính sách pip; phải thiết kế quy trình tương thích với cách Builder cài các requirements do collection khai báo.

### 5.3. System dependencies bằng `bindep.txt`

```text
# bindep.txt
rsync [platform:rpm]
git [platform:rpm]
```

Các dòng này yêu cầu các package tương ứng khi build trên nền RPM. **Không coi cú pháp bindep là lockfile RPM**: package manager vẫn chọn bản từ repository đang cấu hình. Để tái tạo và kiểm toán, dùng repository snapshot hoặc mirror được kiểm soát; sau build lấy danh sách RPM thực sự được cài trong image.

Khi dùng collection có yêu cầu Python/system dependencies, Ansible Builder có thể **introspect metadata của collection** và tự bổ sung các dependency đó. Tuy nhiên, có thể có package bị exclude, bị thay đổi theo phiên bản hoặc cần kho riêng. Không được chỉ nhìn tệp `requirements.txt` của dự án rồi khẳng định đó là toàn bộ nội dung image cuối.

## 6. Quy trình build image bằng Ansible Builder

Trước khi build, kiểm tra `execution-environment.yml` và ba tệp requirements đều nằm đúng nơi; máy build đã cài Ansible Builder 3.x và Podman/Docker phù hợp. Ví dụ dưới đây dùng **Podman**.

### 6.1. Xem build context trước khi thực thi

```bash
cd ee-project

# Sinh context va Containerfile; chua tao image.
ansible-builder create \
  --file execution-environment.yml \
  --context context
```

Lệnh `create` sinh nội dung build để bạn kiểm tra nguồn image, những giai đoạn cài collection, Python/system packages và lệnh tùy biến. `context/` là output do Builder tạo, không phải một input bảo mật đã được duyệt; nên loại khỏi source control nếu không có yêu cầu lưu lại, nhưng có thể lưu **bản build context tương ứng bản phát hành** như một artifact kiểm toán trong kho bảo vệ.

### 6.2. Build image cục bộ

```bash
ansible-builder build \
  --file execution-environment.yml \
  --tag localhost/ansible-ee-demo:0.1.0 \
  --container-runtime podman

# Xem image vua build.
podman images
```

Trong môi trường dùng Docker, đổi `--container-runtime docker` và dùng `docker images`. Tên `localhost/ansible-ee-demo:0.1.0` chỉ là **tag cục bộ cho thử nghiệm**. Một tag không chứng minh image chưa từng bị ghi đè; khi phát hành cần gắn thêm digest từ registry.

Điều kiện build thành công còn phụ thuộc mạng và nguồn gói. Nếu `galaxy`, pip index hoặc RPM repositories yêu cầu đăng nhập, CI/build runner cần **credential tạm** và cấu hình registry hợp lệ; không đặt password/token trực tiếp vào các tệp đã commit hoặc `ARG` lưu trong build history.

### 6.3. Phân biệt build thất bại với chạy playbook thất bại

| Giai đoạn | Lỗi ví dụ | Nơi kiểm tra |
|---|---|---|
| Base | Không tải được UBI9; sai registry/architecture | Quyền pull, mạng, digest, tương thích kiến trúc |
| Galaxy | Collection/version không tồn tại hoặc nguồn yêu cầu quyền | `requirements.yml`, registry được phép, token, chữ ký |
| Python dependency | Pip không giải được phiên bản hoặc không có wheel | Python version, index, pip resolution, system build tools |
| RPM dependency | Package không tồn tại trong repo | `bindep.txt`, repository snapshot, package manager |
| Final | Copy/install thất bại, xung đột package | Build log, nội dung stages và cấu hình Builder |
| Runtime | `ansible-doc` không tìm thấy module; SDK thiếu | **Chạy lệnh trong final image**, không chỉ trong build host |

Builder thành công không bảo đảm playbook thành công trên host thật; cần thêm kiểm tra content và smoke test ở các mục tiếp theo.

## 7. Ghim nguồn phụ thuộc: từ version đến digest

### 7.1. Base image: đừng chỉ dựa vào tag

Tag `latest`, `9` hoặc `stable` có thể được nhà phát hành cập nhật tới image khác. Khi hệ thống cần tái tạo đúng bản đã duyệt, hãy lấy **OCI image digest** từ registry tin cậy và ghi tham chiếu theo dạng:

```yaml
# Chi la vi du tham chieu; PHẢI thay <approved-digest> bang SHA-256 that.
images:
  base_image:
    name: docker.io/redhat/ubi9:latest@sha256:<approved-digest>
```

**Dòng này cố ý có placeholder nên không build được nguyên văn.** Trong dự án thật, digest là chuỗi SHA-256 64 ký tự tương ứng manifest đã xác minh, không tự tính bằng cách băm tên tag. Với image đa kiến trúc, phân biệt **digest của manifest list/index** và **digest image theo kiến trúc**; kiểm tra image chọn đúng kiến trúc máy build và nơi chạy EE. Khi kéo image qua mirror nội bộ, xác minh mapping và chữ ký theo nguồn gốc được phê duyệt.

Một cách quan sát digest/image đã tải trên máy có Podman:

```bash
podman pull docker.io/redhat/ubi9:latest
podman images --digests
podman image inspect docker.io/redhat/ubi9:latest
```

Đối chiếu digest với registry/publisher chính thức, ghi vào manifest phát hành và review trước khi thay thế dòng `images.base_image.name`. `podman image inspect` có thể hiển thị nhiều thông tin khác nhau theo phiên bản engine; **không sao chép image ID cục bộ và gọi nhầm là registry digest**.

### 7.2. Galaxy và Automation Hub: ghim nguồn, không chỉ tên

Hai registry khác nhau có thể cung cấp nội dung cùng tên `namespace.collection` hoặc chính sách phê duyệt khác nhau. Chọn một nguồn phân phối đã được tổ chức công nhận:

- Galaxy công khai cho học tập hoặc nội dung cộng đồng đã được rà soát.
- Automation Hub hoặc private Automation Hub với quyền truy cập, nguồn phát hành và quy tắc chứng nhận/hỗ trợ được áp dụng.
- Mirror/registry nội bộ được đồng bộ từ nguồn đã xác minh, phục vụ môi trường không kết nối Internet.

Ngoài `requirements.yml`, còn phải cấu hình **Galaxy server list, quyền và chứng chỉ CA** trên builder. Ví dụ `ansible.cfg` chỉ khai báo URL (địa chỉ ví dụ phải thay bằng Hub thật):

```ini
# ansible.cfg - chi chua endpoint, KHONG chua token.
[galaxy]
server_list = company_hub

[galaxy_server.company_hub]
url = https://hub.example.test/api/galaxy/content/published/
```

Trong Builder v3, có thể thêm file cấu hình vào build context qua `additional_build_files` và đưa nó vào bước Galaxy bằng `additional_build_steps`:

```yaml
# Bo sung vao execution-environment.yml neu can Hub noi bo.
additional_build_files:
  - src: files/ansible.cfg
    dest: configs

additional_build_steps:
  prepend_galaxy:
    - COPY _build/configs/ansible.cfg /etc/ansible/ansible.cfg
```

Đoạn này **giả định cấu hình được đặt tại `files/ansible.cfg`**, không phải tệp `ansible.cfg` ở thư mục gốc. Giữ đường dẫn và tên tệp nhất quán khi triển khai mẫu. File cấu hình **không có token** nên có thể đưa vào build context; credentials để tải từ Hub phải được cấp an toàn ở thời gian build theo cơ chế của runner/container engine. Không đưa token vào `additional_build_files`, `additional_build_steps`, `build_args`, `ENV` hay layer history.

### 7.3. Xác minh chữ ký collection khi nguồn hỗ trợ

Khi distribution server cung cấp chữ ký collection và tổ chức có public key/keyring phù hợp, Ansible Builder hỗ trợ đưa keyring vào quy trình build:

```bash
# Path keyring la vi du; phai duoc cap tu nguon tin cay.
ansible-builder build \
  --file execution-environment.yml \
  --tag localhost/ansible-ee-demo:0.1.0 \
  --galaxy-keyring /secure/path/approved-collections.kbx
```

Keyring phải chứa **khóa công khai được xác minh độc lập**; không chấp nhận một key mới chỉ vì registry trả nó về trong cùng luồng không tin cậy. Chữ ký Galaxy chỉ được xác minh khi registry/kiểu cài đặt hỗ trợ; bản cài từ Git, source directory hoặc URL tarball không tự có cùng cơ chế xác minh chữ ký Galaxy. Nếu cần bắt buộc tối thiểu một chữ ký hợp lệ, cấu hình chính sách chữ ký một cách tường minh và thử trường hợp thiếu/chữ ký sai.

Theo tài liệu CLI, nếu không truyền `--galaxy-keyring`, Builder **không tự bật signature verification** cho collections. Đồng thời, xác minh chữ ký collection không đồng nghĩa mọi Python wheel/RPM/base image cũng đã được xác thực; đó là các tầng kiểm soát khác nhau.

### 7.4. Python và RPM: phiên bản chưa phải nguồn tin cậy

`==` ngăn pip tự nâng gói trực tiếp lên bản mới, nhưng nếu dùng một index không đáng tin hoặc index mutable, một version còn có thể đến từ nguồn khác kỳ vọng. Mức kiểm soát cao hơn bao gồm:

1. Chọn pip index được phép và cấu hình CA/TLS.
2. Dùng dependency lockfile và hashes cho các wheel/sdist nếu phù hợp pipeline.
3. Hạn chế dependency confusion khi đồng thời có private và public index.
4. Dùng RPM repository snapshot, GPG verification và kiểm tra phiên bản hệ thống sau build.
5. Ghi lại kết quả resolution thực tế và kiểm tra software composition/security scan.

Không gắn secret registry vào URL `https://user:password@...` được commit hoặc ghi trong log. Dùng credential injection/secret mount được CI và container engine hỗ trợ; với mỗi giải pháp phải kiểm tra xem secret có đi vào layer/history hoặc build context hay không.

## 8. Kiểm tra nội dung **bên trong final image**

Tệp định nghĩa là **ý định** của người build; image cuối cùng là **thực tế** runner sẽ thực thi. Vì vậy phải chạy kiểm tra bên trong image đã tạo, không chỉ kiểm tra `ansible-builder build` trả exit code 0.

### 8.1. Kiểm tra Ansible, Runner và Python

```bash
podman run --rm \
  --entrypoint /bin/sh \
  localhost/ansible-ee-demo:0.1.0 \
  -c 'ansible --version && python -m pip --version && python -m pip list'
```

Nếu base image cấu hình Python interpreter không trùng lệnh `python`, có thể phải dùng `python3` hoặc interpreter cụ thể. Kiểm tra **đúng interpreter mà Ansible sử dụng**, không suy ra từ một lệnh `pip list` chạy bằng môi trường khác.

Bạn có thể đối chiếu `ansible --version` với bản trong EE definition, và kiểm tra `ansible-runner` từ Python metadata:

```bash
podman run --rm \
  --entrypoint /bin/sh \
  localhost/ansible-ee-demo:0.1.0 \
  -c 'python -m pip show ansible-runner ansible-core jmespath requests'
```

Nếu output thiếu package đã khai báo, cần xem build logs, đường dẫn interpreter, bước giải quyết dependencies và lớp final. **Không đánh dấu image đạt chỉ vì package có trong tệp `requirements.txt`.**

### 8.2. Kiểm tra toàn bộ collections và FQCN

```bash
podman run --rm \
  --entrypoint /bin/sh \
  localhost/ansible-ee-demo:0.1.0 \
  -c 'ansible-galaxy collection list && ansible-doc -t module ansible.posix.synchronize'
```

Ngoài các collection đã khai báo trực tiếp, liệt kê **mọi** collection xuất hiện trong output; chúng có thể được thêm do dependency bắc cầu hoặc có sẵn trong base. Kiểm tra FQCN mà playbook thực sự gọi, ví dụ `ansible.posix.synchronize` cần cả công cụ `rsync` phù hợp trên nơi thực thi. Với `community.general`, chọn module thực tế của dự án và dùng `ansible-doc -t module <FQCN>` để xác minh có tồn tại trong bản đã cài.

### 8.3. Kiểm tra system packages

Nếu base dựa trên RPM và có các công cụ RPM:

```bash
podman run --rm \
  --entrypoint /bin/sh \
  localhost/ansible-ee-demo:0.1.0 \
  -c 'rpm -q rsync git && rpm -qa'
```

Lệnh `rpm -q` giúp xác minh `rsync`/`git` hiện diện; `rpm -qa` cho biết phiên bản package thực tế. Một số image rất tối giản có thể thiếu công cụ truy vấn; khi đó có thể kiểm chứng qua chương trình thực thi (`command -v`), SBOM hoặc image inspection theo công cụ của tổ chức. Chỉ liệt kê package không chứng minh package không có lỗ hổng; cần quét CVE/policy riêng.

### 8.4. Kiểm tra runtime trong container, không chỉ liệt kê package

```bash
podman run --rm \
  --entrypoint /bin/sh \
  localhost/ansible-ee-demo:0.1.0 \
  -c 'ansible-doc -t module ansible.builtin.uri >/dev/null && command -v rsync && python -c "import jmespath, requests; print(jmespath.__version__, requests.__version__)"'
```

Kiểm tra này phát hiện trường hợp Python package được cài nhưng import lỗi, binary không nằm trên `PATH`, hoặc runtime thiếu module. Tuy nhiên, **smoke test vẫn chưa chứng minh kết nối được production**: credentials, CA, WinRM/SSH và cloud API của môi trường đích phải được kiểm thử riêng.

## 9. Tạo smoke test Ansible chạy ngay trong EE

Sau khi đã xác nhận version/module, cần kiểm tra việc Ansible thực sự phân tích và thực thi được playbook trong final image. Ta tạo một play đơn giản **chỉ chạy localhost**, không đòi credential production, có assertion kiểm tra kết quả lọc dữ liệu thay vì chỉ kiểm tra một task không báo lỗi:

```yaml
# playbooks/smoke.yml
---
- name: Verify EE runtime and JMESPath filter
  hosts: localhost
  connection: local
  gather_facts: false
  vars:
    ansible_python_interpreter: "{{ ansible_playbook_python }}"
    records:
      - name: app01
        ready: true
      - name: app02
        ready: false
  tasks:
    - name: Query JSON-like structure with community.general
      ansible.builtin.set_fact:
        ready_names: "{{ records | community.general.json_query('[?ready==`true`].name') }}"

    - name: Assert filter returned expected data
      ansible.builtin.assert:
        that:
          - ready_names == ['app01']
```

**Lưu ý về ví dụ mã:** Trong JMESPath, dấu backtick bao quanh literal `true`. Biểu thức được đặt trong chuỗi YAML nên phải giữ đúng cách trích dẫn khi chuyển vào role thực tế. Một task bị `skipped` không chứng minh filter/module hoạt động; ở đây `set_fact` thật sự gọi filter và `assert` kiểm tra kết quả.

Với một container engine có thể mount thư mục dự án:

```bash
# Chay tu thu muc ee-project; thu muc source chi duoc mount read-only.
podman run --rm \
  --mount type=bind,src="$PWD",dst=/runner/project,ro \
  --workdir /runner/project \
  --entrypoint /bin/sh \
  localhost/ansible-ee-demo:0.1.0 \
  -c 'ansible-playbook -i localhost, playbooks/smoke.yml'
```

Ở đây `-i localhost,` là dạng inventory một host của Ansible (dấu phẩy quan trọng). Play khai báo `connection: local` và chỉ chạy trong EE. Bind mount read-only ngăn container thay đổi nội dung nguồn; nó **không tự ngăn mọi thao tác mạng hoặc các quyền nâng cao** nếu engine được cấu hình cho phép. Không mount `~/.aws`, Docker socket hoặc Vault secrets vào smoke test nếu không cần.

### Nâng smoke test lên kiểm thử tích hợp

Một image đã qua smoke test local vẫn cần thử với **inventory staging** cho kết nối SSH/WinRM, Ansible Vault, SDK cloud và API thật. Nên tách giai đoạn: kiểm tra cấu hình build → build → introspection → smoke test → integration staging → duyệt/publish → dùng trong production. Không sử dụng `--check` như bằng chứng mọi API hay module đã thực hiện đầy đủ thao tác.

## 10. Ghi nhận phần mềm thực tế: manifest, SBOM và kiểm tra bảo mật

Sau khi build, nên tạo **manifest** từ dữ liệu image đã tạo:

```bash
# Luu danh sach pip packages de doi chieu.
podman run --rm --entrypoint /bin/sh localhost/ansible-ee-demo:0.1.0 \
  -c 'python -m pip freeze'

# Luu danh sach Galaxy collections va RPM.
podman run --rm --entrypoint /bin/sh localhost/ansible-ee-demo:0.1.0 \
  -c 'ansible-galaxy collection list && rpm -qa'
```

Kết quả này hỗ trợ so sánh bản build trước và sau, nhưng **không phải SBOM đầy đủ**: nó không thể hiện đầy đủ thông tin nguồn, package nằm trong image nền, license hoặc các thành phần không do pip/RPM quản lý. Khi tổ chức có công cụ tạo SBOM theo CycloneDX/SPDX như Syft hoặc giải pháp tương đương, nên quét **final image** và lưu SBOM đi kèm artifact/image digest.

### Tối thiểu phải xác minh những gì?

| Kiểm tra | Dữ liệu thu thập | Lý do |
|---|---|---|
| Image ID và digest | Registry reference, repo digest, architecture, image metadata | Xác định image **chính xác** đang được chạy |
| `ansible --version` | Ansible core, Python interpreter, module paths | Phát hiện khác runtime |
| `ansible-galaxy collection list` | Namespace, version, path | Xem cả collection trực tiếp và transitive |
| `ansible-doc` | Module FQCN cụ thể | Xác nhận collection chứa tính năng playbook cần |
| `pip freeze` | Python packages và versions | Kiểm tra resolution thực tế |
| `rpm -qa` | System packages và versions | Kiểm tra nguồn OS/runtime dependencies |
| SBOM | Thành phần, version, identifiers, dependency metadata | Phân tích chuỗi cung ứng và kiểm toán |
| Vulnerability scan | Findings theo policy, package/OS CVEs | Phát hiện rủi ro đã biết |
| Signature/attestation | Bằng chứng nguồn build và publisher | Đánh giá tính xác thực và provenance |

**Không phải mọi CVE đều dẫn đến cùng mức độ rủi ro.** Cần xét phiên bản hệ điều hành, tình trạng fix/backport của vendor, khả năng tiếp cận và chính sách tổ chức. Ngược lại, đừng bỏ qua kết quả quét chỉ vì playbook có thể chạy bình thường.

### Thu thập bằng chứng sau build

Thực tế nên có một báo cáo cho mỗi image release:

```text
EE release: registry.example.test/automation/ansible-ee:1.0.0
Image digest: sha256:<image-digest-duoc-xac-minh>
Build source: <Git commit / build job ID>
Base image digest: sha256:<base-digest-da-duyet>
ansible-core: <version-thuc-te>
ansible-runner: <version-thuc-te>
Collections: <danh-sach-ten-version-thuc-te>
Python/RPM: <manifest-da-thu-thap>
Smoke test: PASS / FAIL
Vulnerability policy: PASS / FAIL
Signer/provenance: <nguon-xac-minh>
```

Đây là **mẫu báo cáo**, không phải một kết quả build đã chạy trong bài. Các placeholder không được điền bằng giá trị phỏng đoán. Báo cáo và SBOM phải trỏ đến đúng digest image, không chỉ một tag dễ bị ghi đè.

## 11. Push image lên registry và dùng theo digest

Giả sử image đã build và qua các cổng kiểm tra. Người vận hành có quyền với registry nội bộ có thể gắn tag và push:

```bash
# Ten registry chi minh hoa, khong phai dia chi duoc cap san.
podman tag localhost/ansible-ee-demo:0.1.0 \
  registry.example.test/automation/ansible-ee:1.0.0

# Dang nhap qua co che credential duoc phep truoc khi push.
podman push registry.example.test/automation/ansible-ee:1.0.0
```

Quyền đăng nhập registry cần được cấp bằng secret store hoặc cách quản lý credential phù hợp; tránh `podman login -p <password>` khiến mật khẩu xuất hiện trong lịch sử hoặc process arguments. Dùng `--password-stdin` hoặc cơ chế login của CI khi được hỗ trợ, và không in token trong log.

Sau khi push, lấy **digest của image tại registry** (qua output của lệnh push hoặc registry API/inspection phù hợp), rồi xác minh bản được đăng ký:

```text
registry.example.test/automation/ansible-ee@sha256:<verified-image-digest>
```

Trong môi trường hỗ trợ, tham chiếu này có thể được đặt làm **Execution Environment image** của Job Template hoặc dùng trong CI. Nếu Controller chỉ được cấu hình bằng tag, phải bảo đảm tag được quản lý theo chính sách không ghi đè và danh sách allowed image được kiểm soát. Trong quy trình chặt chẽ, **pull/run theo digest** giúp tránh việc tag bị di chuyển giữa lúc phê duyệt và lúc chạy.

**Không nhầm digest của base image với digest của final EE image.** Image cuối có thêm ansible-core, runner, collections, RPM và Python packages; nó phải có digest riêng. Digest của final image được xác định **sau** build/push, không thể lấy trước từ tên tệp `execution-environment.yml`.

## 12. Đặt EE vào CI/CD và Automation Controller/AWX

### 12.1. Pipeline build EE

```mermaid
flowchart TD
    A[Commit: definition và dependency files] --> B[Kiểm tra cú pháp + nguồn được phê duyệt]
    B --> C[ansible-builder create]
    C --> D[ansible-builder build]
    D --> E[Kiểm tra contents trong final image]
    E --> F[Smoke test + integration]
    F --> G[SBOM, vulnerability + signature policy]
    G --> H{Đạt mọi quality gates?}
    H -- Không --> X[Dừng publish, sửa nguồn hoặc dependency]
    H -- Có --> I[Push image]
    I --> J[Record digest + provenance]
    J --> K[Phê duyệt sử dụng EE trong Controller]
```

Các bước **không cần credential production** (lint định nghĩa, đọc versions, unit smoke test) có thể chạy trên pull request trong môi trường cô lập. Các bước build từ private Hub, scan/publish và gắn image vào Controller có thể cần runner/credential được bảo vệ và approval. Không cấp token registry production cho PR từ nguồn chưa được tin cậy.

Một ví dụ skeleton shell của job CI sau khi đã cài Podman và Ansible Builder:

```bash
set -euo pipefail

ansible-builder create --file execution-environment.yml --context context
ansible-builder build --file execution-environment.yml \
  --tag localhost/ansible-ee-demo:0.1.0 \
  --container-runtime podman

podman run --rm --entrypoint /bin/sh localhost/ansible-ee-demo:0.1.0 \
  -c 'ansible --version && ansible-galaxy collection list && python -m pip list'

podman run --rm --entrypoint /bin/sh localhost/ansible-ee-demo:0.1.0 \
  -c 'ansible-doc -t module ansible.posix.synchronize >/dev/null && command -v rsync'

# Chi khi da ket qua test va policy PASS, chuyen sang buoc sign/publish rieng.
```

Nếu pipeline có bước quét image/SBOM độc lập, nó phải chạy trên **image ID/digest đã build**, không lấy lại `latest` từ registry rồi quét một image khác. Cần bảo vệ quyền sửa workflow và tag, ghi lại Git SHA, phiên bản Builder, image architecture và digest để truy vết.

### 12.2. Sử dụng với Automation Controller/AWX

Trong Automation Controller/AWX, người quản trị đăng ký image EE đã kiểm chứng, cấu hình credential để **pull image** nếu registry riêng tư và gắn EE cho Job Template hoặc cấu hình mặc định phù hợp. Khi job chạy, modules/collections/Python SDK của EE là thành phần trong image đã đăng ký, **không phải** bộ thư viện tùy ý được cài trên laptop người vận hành.

| Đối tượng Controller | Liên hệ với EE |
|---|---|
| Execution Environment | Chỉ tới image registry đã được phê duyệt |
| Container Registry Credential | Cho phép Controller/runner pull image nếu cần |
| Project | Cung cấp playbook và roles theo revision Git |
| Inventory | Xác định managed hosts hoặc API targets |
| Machine/Vault/Cloud Credentials | Cấp quyền kết nối và giải mã cho job khi chạy, **không bake vào image** |
| Job Template | Gắn EE, project, inventory và credentials |

**Registry credential để pull image**, **Ansible Vault password để giải mã biến**, **SSH credential để vào managed host**, và **API token để thao tác cloud** là bốn mục đích khác nhau. Không trộn chúng trong Dockerfile hoặc tệp build. Cấp từng credential ở giai đoạn được phép, theo RBAC và principle of least privilege.

### 12.3. Cập nhật EE không tự nâng playbook

Thay đổi image EE có thể nâng `ansible-core`, collection hoặc SDK làm module đổi hành vi dù mã playbook **không đổi**. Vì vậy cần review như một thay đổi phần mềm:

1. Tạo bản image mới, không ghi đè image release cũ.
2. Chạy test syntax, Molecule và integration với **EE mới**.
3. So sánh manifest/SBOM và các breaking changes của collection.
4. Cập nhật Job Template hoặc CI image reference theo quy trình approval.
5. Theo dõi job thực tế, và giữ digest cũ để rollback nếu chính sách cho phép.

Đừng sửa tất cả jobs dùng EE cùng lúc nếu vai trò hoặc inventory có mức rủi ro khác nhau; có thể triển khai theo canary job hoặc dự án thử nghiệm trước.

## 13. Xử lý các tình huống thường gặp khi build hoặc chạy EE

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Builder báo schema không hợp lệ | Dùng file v1 với Builder 3.x, sai top-level key hoặc thụt lề | Kiểm tra `version: 3`, so với schema/tài liệu bản Builder thực tế |
| Base image không được hỗ trợ | Image dùng Alpine/Debian hoặc không có dnf/microdnf | Chọn RPM-based base tương thích hoặc xây bằng quy trình khác đã được phép |
| Lỗi pull base image | Tag/digest sai, không có quyền registry hoặc chứng chỉ không được tin cậy | Kiểm tra repo, digest, CA, image architecture và pull credential |
| Galaxy tải thất bại | Collection/version không tồn tại trong Hub, token thiếu hoặc registry sai | Xem `requirements.yml`, `ansible.cfg`, server list và quyền truy cập |
| Collection cài được nhưng module thiếu | Bản collection khác kỳ vọng, FQCN sai, path khác | Chạy `ansible-galaxy collection list` và `ansible-doc` **trong final image** |
| Pip resolver báo conflict | SDK yêu cầu những Python versions không tương thích | Đối chiếu Ansible core, collection runtime và Python requirements; chọn bộ tương thích |
| Module cloud báo `No module named boto3` | SDK chưa được cài vào interpreter nơi module chạy | Kiểm tra `python -m pip list` trong EE hoặc trên delegated host đúng chỗ |
| `rsync`/Git không tồn tại | `bindep.txt` thiếu hoặc system dependency không có tại repo | Xem output build, `rpm -q`, command path và RPM source |
| Local chạy được, Controller không chạy | Controller dùng EE image/tag/digest khác hoặc kiến trúc khác | Xem Job Template và image thực sự được pull ở execution node |
| Lỗi TLS tới Galaxy/PyPI/cloud | Thiếu CA nội bộ, endpoint/proxy sai | Cấu hình trust store cho **đúng stage** của build và runtime; không tắt TLS bừa bãi |
| Build lại cùng Git SHA nhưng digest khác | Base tag di chuyển, package repos/index thay đổi, build không deterministic | So sánh image base digest, bản transitive, RPM repos và build-tool version |
| Scan phát hiện CVE | Base OS hoặc package có lỗ hổng đã biết | Đối chiếu advisory của vendor, cập nhật bản vá, build lại và kiểm thử |
| Runner không pull được private EE | Thiếu registry credential hoặc quyền namespace | Cấp quyền pull đúng phạm vi, kiểm tra certificate và image reference |
| Module Ansible cần trên managed node vẫn lỗi | Dependency nằm sai phía điều khiển/managed host | Đọc tài liệu module: thư viện cần ở control/EE hay máy đích |

### Tư duy khắc phục lỗi theo từng tầng

Đừng bắt đầu bằng cách nâng mọi package lên `latest`. Hãy lần lượt kiểm tra:

1. **Nguồn:** URL, tên repo, quyền truy cập, version/digest có đúng không?
2. **Build:** Ansible Builder 3.x và container runtime đã tạo image thành công chưa?
3. **Nội dung:** `ansible --version`, `pip list`, `ansible-galaxy collection list`, `rpm -qa` trong image cuối là gì?
4. **Thực thi:** Task chạy trên EE, delegated host hay managed node? Dependency phải hiện diện ở đâu?
5. **Bảo mật:** CA, SSH/Vault/cloud credential, proxy và quyền đọc registry đã cấp đúng phạm vi chưa?
6. **Ứng dụng:** Playbook và các dịch vụ trên host đích có thực sự đạt trạng thái cuối và chạy lặp lại ổn định không?

**Không kết luận lỗi image chỉ từ thông báo `MODULE FAILURE`.** Một module có thể nằm đúng trong EE nhưng lỗi do SSH, `become`, thiếu thư viện trên managed node hoặc quyền đối với cloud API. Kiểm tra vị trí thực thi module trước khi thay đổi image.

## 14. Nâng cấp và luân chuyển image có kiểm soát

Sau một thời gian, base image, Python runtime và collection cũ sẽ có bản vá mới. Một EE không nên giữ nguyên mãi chỉ vì đã từng đạt kiểm thử, nhưng việc nâng cấp cũng không nên tiến hành đồng thời với mọi thay đổi application.

### Quy trình cập nhật an toàn

1. Mở yêu cầu nâng cấp riêng, chọn mục tiêu rõ: CVE base OS, bản Ansible core mới, collection deprecation hoặc SDK API thay đổi.
2. Lấy bản base image mới từ registry đã duyệt và **ghi digest**. Không chỉ đổi `latest` mà không kiểm tra.
3. Cập nhật `requirements.yml`, Python lock/constraints và RPM snapshot nếu phù hợp.
4. Chạy Builder, lưu build metadata, đối chiếu manifest cũ–mới và quét lỗ hổng.
5. Chạy lint/syntax, Molecule và integration bằng **EE mới** trên môi trường đại diện.
6. Phát hành image dưới tag phiên bản mới; ghi digest và bằng chứng phê duyệt.
7. Chuyển một nhóm Job Template hoặc canary pipeline sang image mới; theo dõi kết quả.
8. Chuyển các job còn lại có kiểm soát, giữ khả năng quay lại digest cũ trong thời gian được cho phép.

Không sửa file `execution-environment.yml` trực tiếp trên nhánh production để né kiểm tra. Vòng đời EE nên có owner, lịch rà soát, chính sách chữ ký và kế hoạch xử lý khi registry bị mất quyền truy cập hoặc bản image cũ bị thu hồi.

### Không nhầm rollback image với rollback hạ tầng

Gắn lại EE image cũ chỉ thay đổi **bộ công cụ Ansible để chạy job tiếp theo**. Điều đó **không tự hoàn tác** các thay đổi mà playbook mới đã thực hiện trên managed host hay cloud. Nếu deployment đã sửa database, service hoặc network, cần kế hoạch rollback cấu hình và dữ liệu riêng.

## 15. Bài tập thực hành và hướng giải

### Bài tập A — Vì sao hai lần build khác nhau?

**Đề:** Repository không đổi, nhưng build hôm thứ Hai và hôm thứ Sáu tạo hai image có digest khác nhau. EE definition dùng `docker.io/redhat/ubi9:latest` và `community.general` không ghi version. Điều gì có thể đã xảy ra?

**Gợi ý:** Base tag hoặc collection được cập nhật giữa hai lần build; pip/RPM dependencies gián tiếp cũng có thể thay đổi. Ghim base digest, version collection, kiểm soát pip/RPM source và lưu manifest nội dung để so sánh.

### Bài tập B — File đã ghim version nhưng image thiếu module

**Đề:** `requirements.yml` khai báo `community.general`, nhưng Controller báo không tìm thấy module `community.general.ufw`. Cần kiểm tra gì trước?

**Gợi ý:** Xác định Controller dùng image nào, chạy `ansible-galaxy collection list` và `ansible-doc -t module community.general.ufw` trong **image thực tế**. Sau đó kiểm tra version và paths, không chỉ đọc tệp requirements trên laptop.

### Bài tập C — Python SDK nằm sai máy

**Đề:** EE chứa `boto3`, nhưng task `amazon.aws.ec2_instance_info` được `delegate_to: api_runner` lại lỗi `No module named boto3`. Tại sao?

**Gợi ý:** Python SDK phải có trong môi trường **nơi module thực thi**. Nếu task delegate đến Linux gateway, hãy kiểm tra interpreter/SDK trên gateway hoặc chuyển việc gọi AWS API về localhost trong EE khi chính sách mạng cho phép.

### Bài tập D — Token Galaxy lọt vào image history

**Đề:** Một người đưa token Automation Hub vào `RUN` và `ENV` trong `additional_build_steps` để sửa lỗi `401`. Vấn đề là gì?

**Gợi ý:** Token có thể xuất hiện trong source, build logs, image layers/history hoặc artifact. Cần thu hồi token đã lộ, xây lại từ nguồn sạch và dùng cơ chế secret injection ở thời gian build được container runtime/CI hỗ trợ.

### Bài tập E — Phân biệt pinning và kiểm tra signature

**Đề:** EE pin `community.general:10.4.0` từ một mirror nhưng không có signature verification. Có thể tuyên bố đã xác minh tác giả và tính toàn vẹn nguồn collection chưa?

**Gợi ý:** Chưa. Version chỉ chỉ định release được yêu cầu. Cần xác minh publisher/registry, public key tin cậy và chữ ký nếu distribution server hỗ trợ, hoặc cơ chế kiểm soát nguồn/provenance khác. Ngoài ra phải kiểm tra collection **thực sự đã cài**.

### Bài tập F — Smoke test xanh nhưng deployment thất bại

**Đề:** `ansible --version`, `pip list` và smoke test `localhost` đều đạt. Khi chạy production, playbook không kết nối được WinRM. Có phải CI build sai?

**Gợi ý:** Không đủ cơ sở. Kiểm tra dependency WinRM (như `pywinrm`), connection plugin, mạng tới Windows, TLS CA, credential và listener WinRM. Smoke test local không xác minh kết nối managed host.

### Bài tập G — Tag mới hay image digest mới?

**Đề:** CI báo đã push `registry.example.test/automation/ansible-ee:1.0.0`. Tuần sau một người push lại tag đó với image khác. Controller có thể chạy nội dung khác không?

**Gợi ý:** Có thể. Tag có thể di chuyển nếu registry không cấm overwrite. Ghi digest image đã phê duyệt, dùng immutable tags hoặc tham chiếu theo digest khi nền tảng hỗ trợ, và kiểm tra image đã được pull trước khi cho job production chạy.

### Bài tập H — Dùng Ansible Builder `introspect` để kết luận image an toàn?

**Đề:** Một build step chạy `ansible-builder introspect` trên collections rồi cho rằng image final đã được kiểm tra đủ và không có CVE. Kết luận đó đúng không?

**Gợi ý:** Không. `introspect` chủ yếu phân tích Python/system dependencies được khai báo từ collection, **không phải** công cụ kiểm tra đầy đủ final image hay quét CVE. Cần chạy xác minh trong final image, tạo SBOM và scan bảo mật riêng.

## 16. Checklist trước khi phê duyệt image EE

- [ ] Định nghĩa dùng đúng schema Ansible Builder 3.x (`version: 3`) và base RPM hỗ trợ.
- [ ] Đã xác minh base image đúng publisher, kiến trúc, tag/digest và chính sách chữ ký.
- [ ] Đã khóa phiên bản `ansible-core`, `ansible-runner`, collections và Python packages trực tiếp.
- [ ] Đã đánh giá dependencies bắc cầu, RPM source, pip index, Galaxy/Hub source và trạng thái certificate.
- [ ] Không có password, token, private key hoặc thông tin xác thực thật trong definition, Dockerfile, build args, layers hay log.
- [ ] `ansible-builder create` tạo context đúng; `ansible-builder build` build thành công trên runner được phép.
- [ ] Đã xác minh `ansible --version`, `pip list`, `rpm -qa`, `ansible-galaxy collection list` **trong final image**.
- [ ] Đã kiểm tra FQCN của các module thực sự dùng bằng `ansible-doc`.
- [ ] Đã thực thi smoke test có assertion, và integration với inventory/credential staging phù hợp.
- [ ] Đã tạo manifest/SBOM, quét lỗ hổng và đánh giá chính sách provenance/chữ ký.
- [ ] Đã lưu Git SHA, build job, base digest, final image digest và bằng chứng kiểm chứng.
- [ ] Đã publish image lên registry được phép, hạn chế ghi đè tag và cấu hình quyền pull phù hợp.
- [ ] CI/Controller thực sự tham chiếu **đúng image đã duyệt**; không tự chọn `latest`.
- [ ] Có owner, kế hoạch nâng phiên bản, kiểm tra định kỳ và phương án quay lại image cũ.

## 17. Tài liệu tham khảo chính thức

- [Ansible Builder — Execution environment definition (schema v3)](https://docs.ansible.com/projects/builder/en/latest/definition/): cấu trúc `version: 3`, `images`, `dependencies` và build steps.
- [Ansible Builder — CLI Usage](https://docs.ansible.com/projects/builder/en/latest/usage/): `create`, `build`, container runtime, keyring và các tham số điều khiển build.
- [Ansible Builder — Collection-level dependencies](https://docs.ansible.com/projects/builder/en/latest/collection_metadata/): cách Builder introspect requirements khai báo trong collection.
- [Ansible — Installing collections](https://docs.ansible.com/projects/ansible/latest/collections_guide/collections_installing.html): cách chọn registry và signature verification khi cài collections.
- [Ansible — Verifying collections](https://docs.ansible.com/projects/ansible/latest/collections_guide/collections_verifying.html): kiểm tra consistency và chữ ký của collection đã cài.
- [Ansible Navigator — Subcommands](https://docs.ansible.com/projects/navigator/subcommands/): dùng Navigator để xem image/collections và chạy lệnh trong EE.

Tài liệu được liên kết theo phiên bản trực tuyến mới nhất; **khi dự án dùng Ansible Builder hoặc collection phiên bản cũ, đối chiếu tài liệu đúng phiên bản đang chạy**. Mẫu version và URL trong bài phục vụ giải thích quy trình, không phải một image production đã được build hoặc kiểm chứng.

**Kết luận:** Execution Environment giúp thống nhất bộ công cụ Ansible chạy trong CI và nền tảng điều khiển, nhưng **không tự tạo ra reproducibility hay bảo mật chuỗi cung ứng**. Để triển khai ổn định, cần ghim base và nguồn phụ thuộc, kiểm soát resolution, build trong môi trường đáng tin cậy, xác minh **nội dung final image**, rồi phát hành và sử dụng image theo digest cùng bằng chứng kiểm thử. Đây là nền tảng để vận hành nhiều máy bằng inventory, roles, collections và Vault một cách nhất quán.
