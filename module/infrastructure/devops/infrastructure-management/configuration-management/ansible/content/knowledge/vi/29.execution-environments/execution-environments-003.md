# Khai báo execution-environment.yml cho ansible-builder

Khi phát triển playbook Ansible trên máy cá nhân, người vận hành thường cài một tập phiên bản **ansible-core**, **collections**, **Python packages** và công cụ hệ thống riêng. Nhưng khi chuyển playbook sang runner CI/CD, Automation Controller hoặc máy của đồng nghiệp, một module có thể lỗi vì thiếu SDK, khác phiên bản collection hoặc không tìm thấy chương trình hệ điều hành cần thiết.

**Ansible Execution Environment (EE)** giải quyết vấn đề này bằng cách đóng gói các thành phần phục vụ **thực thi automation** vào một container image. Tệp **execution-environment.yml** mô tả cách tạo image bằng **ansible-builder**, bao gồm image nền, Ansible, collections, thư viện Python, gói hệ thống và các bước build bổ sung.

Bài thuộc chương **Môi trường thực thi** của module tự động hóa cấu hình hạ tầng bằng Ansible (**DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE**). Nội dung liên hệ việc khai báo EE với inventory, SSH/WinRM, playbook, module, Jinja2, roles, collections, Vault và quy trình kiểm tra thay đổi trước khi chạy trên nhiều máy.

Sau bài học, bạn có thể:

1. Giải thích vì sao cần EE và phân biệt **môi trường thực thi** với **máy được quản lý**.
2. Khai báo đúng cấu trúc **version: 3** của **execution-environment.yml** cho ansible-builder.
3. Phân biệt dependency từ **Galaxy**, **pip**, **system/bindep** và những thành phần phải có sẵn trên managed node.
4. Tạo build context, xây image EE và kiểm tra những thành phần được đóng gói.
5. Kiểm soát phiên bản, thông tin xác thực, tính tái lập và các lỗi thường gặp khi đưa EE lên CI/CD hoặc Automation Controller.

## 1. Execution Environment là gì?

Một **Execution Environment** là container image chứa toolchain cần thiết để Ansible chạy automation. Nó thường gồm:

| Thành phần | Vai trò | Ví dụ |
| --- | --- | --- |
| Base image | Nền hệ điều hành, Python, package manager hoặc các tiện ích sẵn có | Image nền được phê duyệt |
| ansible-core | Engine xử lý inventory, playbook, plugins và các module built-in | **ansible-playbook**, **ansible-inventory** |
| ansible-runner | Thành phần hỗ trợ tổ chức và chạy automation trong một số hệ thống điều phối | **ansible-runner** |
| Collections | Module, plugin, role và tài nguyên phân phối theo namespace | **ansible.posix**, **community.general**, **kubernetes.core** |
| Python packages | SDK hoặc thư viện mà module/plugin import | **jmespath**, **boto3**, **kubernetes** |
| System packages | Executable hoặc thư viện OS mà một plugin/module cần | **git**, SSH client, Kerberos libraries |
| Build customization | Bổ sung lệnh build cần thiết và được review | Kiểm tra dependencies, cài certificate CA |

EE giúp các thành viên nhóm và CI runner dùng cùng **toolchain đã được công bố**, thay vì phụ thuộc vào trạng thái ngẫu nhiên của từng laptop.

### EE không phải môi trường của mọi máy đích

Cần phân biệt nơi mã thực thi:

~~~text
Control node / CI runner
  └── Container image: Ansible EE
        ├── ansible-core + collections
        ├── Python SDK / OS tools
        ├── inventory + playbook được cung cấp lúc chạy
        └── SSH, WinRM, network_cli, API...
               │
               ├── Máy chủ Linux / Windows
               ├── Thiết bị mạng
               └── Cloud API / Kubernetes API
~~~

- Một module như **ansible.builtin.template** thường dùng Ansible trên control node để render Jinja2, sau đó áp dụng kết quả lên host đích qua kết nối thích hợp.
- Các module dùng Python trên **managed Linux node** vẫn có thể cần Python và thư viện tương ứng **trên chính máy đó**; EE không tự cài SDK lên tất cả host từ xa.
- Với những cloud/Kubernetes API module được chạy bằng **hosts: localhost**, SDK thường cần nằm trong **EE** vì module đang gọi API từ môi trường thực thi.
- Với thiết bị mạng dùng **network_cli**, collection và transport/plugin cần tồn tại trong EE, trong khi thiết bị có thể không có Python.

**Kết luận:** phải xác định **module chạy ở đâu** trước khi thêm dependency. Việc cài thư viện vào EE chỉ giải quyết vấn đề của phía thực thi EE, không sửa được mọi lỗi trên host đích.

## 2. Mục đích và cấu trúc của execution-environment.yml

**execution-environment.yml** là **bản kê cách xây image**, không phải playbook và không phải inventory. Trong định nghĩa schema **version 3**, các nhóm khóa quan trọng gồm:

| Khóa | Ý nghĩa | Khi nào dùng |
| --- | --- | --- |
| **version** | Phiên bản **schema của định nghĩa EE** | Với mẫu bài này là **3** |
| **images.base_image.name** | Image nền dùng để xây EE | Cần chọn image đủ thành phần và nguồn đáng tin |
| **dependencies.ansible_core** | Cách cung cấp ansible-core, thường qua pip | Khi cần kiểm soát phiên bản engine |
| **dependencies.ansible_runner** | Cách cung cấp ansible-runner | Khi runner/controller yêu cầu |
| **dependencies.galaxy** | Tệp danh sách collections/roles từ Galaxy | Khi playbook dùng module/role bên ngoài core |
| **dependencies.python** | Tệp yêu cầu Python packages | SDK, plugin dependency |
| **dependencies.system** | Tệp **bindep** kê OS packages | Các công cụ hoặc thư viện hệ thống |
| **additional_build_steps** | Lệnh bổ sung tại các giai đoạn build | CA certificates, kiểm tra phụ thuộc, custom setup |
| **options** | Một số lựa chọn build nâng cao | Chỉ đặt khi base image/build cần |

Giá trị **version: 3** là **schema**, không phải phiên bản của **ansible-core** hay **ansible-builder**. Muốn dùng schema này, công cụ builder được cài phải hỗ trợ định nghĩa v3.

### Một số điều dễ nhầm

- **execution-environment.yml** không bắt buộc chứa đường dẫn inventory, SSH private key hoặc mật khẩu Vault.
- Tệp này mô tả **image build-time**; quyền kết nối đến host đích, mounts, secrets và thông số chạy được cung cấp **runtime**.
- Phần **dependencies.galaxy** trỏ tới file yêu cầu Galaxy; bản thân file đó phải đúng cấu trúc của **ansible-galaxy collection install -r**.
- **dependencies.python** dùng cú pháp yêu cầu Python/pip, không phải cú pháp Galaxy.
- **dependencies.system** dùng tệp **bindep** cho gói hệ điều hành, không phải danh sách lệnh shell bất kỳ.
- Nếu image nền đã có ansible-core, ansible-runner hoặc thư viện khác, cần xác định các thành phần sẽ được cài/ghi đè khi build để tránh xung đột phiên bản.

## 3. Cấu trúc project minh họa

Một project dành cho thực hành:

~~~text
ansible-ee-demo/
├── execution-environment.yml
├── requirements.yml
├── requirements.txt
├── bindep.txt
├── playbooks/
│   └── verify-ee.yml
└── inventories/
    └── local.ini
~~~

Vai trò của từng tệp:

| Tệp | Nội dung |
| --- | --- |
| **execution-environment.yml** | Định nghĩa EE được ansible-builder đọc |
| **requirements.yml** | Các collections được cài từ Ansible Galaxy hoặc nguồn phê duyệt |
| **requirements.txt** | Các thư viện Python cần cho module/plugin |
| **bindep.txt** | Các gói OS cần cho EE, theo nền tảng package manager |
| **playbooks/verify-ee.yml** | Playbook thử để xác nhận collection/module chạy được |
| **inventories/local.ini** | Inventory thử nghiệm không kết nối tới production |

Tổ chức nên giữ các file dependency trong Git và review chúng như code. Các phiên bản của **ansible-builder**, Python và container runtime được kiểm soát bên ngoài nội dung image (ví dụ trong tài liệu toolchain hoặc image build của CI).

## 4. Ví dụ execution-environment.yml theo schema v3

Đây là một **định nghĩa phục vụ học tập**. Người dùng cần có khả năng pull base image và truy cập nguồn package/collection tương ứng. Thẻ **latest** dùng để minh họa cú pháp, **không phù hợp để cam kết build tái lập trong production**.

~~~yaml
# execution-environment.yml
---
version: 3

images:
  base_image:
    name: quay.io/ansible/creator-ee:latest

dependencies:
  ansible_core:
    package_pip: ansible-core
  ansible_runner:
    package_pip: ansible-runner
  galaxy: requirements.yml
  python: requirements.txt
  system: bindep.txt
~~~

Giải thích từng thành phần:

- **version: 3:** chọn phiên bản schema của ansible-builder.
- **images.base_image.name:** định danh image được dùng làm nền; registry có thể yêu cầu xác thực hoặc image tag có thể thay đổi theo thời gian.
- **dependencies.ansible_core.package_pip:** yêu cầu cài engine Ansible bằng Python package.
- **dependencies.ansible_runner.package_pip:** yêu cầu cài ansible-runner. Đây là dependency thường gặp trong EE dùng với công cụ điều phối.
- **dependencies.galaxy:** dẫn tới tệp chứa Ansible collections.
- **dependencies.python:** các package Python bổ sung như jmespath hoặc cloud SDK.
- **dependencies.system:** các công cụ OS cần trong image.

**Không xem ví dụ này là bản production đã pin:** cả base image **latest**, **ansible-core** và **ansible-runner** đều chưa cố định phiên bản. Trong môi trường triển khai thật, dùng base image bằng **digest bất biến** được phê duyệt và pin các phiên bản đã vượt qua ma trận kiểm thử.

### Vì sao cần cả core, runner và collection?

**ansible-core** có module built-in nhưng không gồm tất cả tích hợp ngoài. **Collections** phân phối các plugin/module mới hoặc tách biệt như Kubernetes, cloud, network devices; **ansible-runner** hỗ trợ môi trường điều phối ghi nhận và thực thi Ansible theo một giao diện riêng. Những thành phần này có vòng đời và tương thích riêng, nên không thể suy ra rằng cài một bản Ansible nào đó là đủ cho mọi playbook.

## 5. Khai báo collections trong requirements.yml

Tệp **requirements.yml** có thể khai báo một hoặc nhiều collections. Ví dụ:

~~~yaml
# requirements.yml
---
collections:
  - name: ansible.posix
    version: "1.5.4"
~~~

Version **1.5.4** chỉ phục vụ ví dụ minh họa về cách **pin phiên bản**, không phải khuyến nghị dùng bản đó trong dự án mới. Trước khi triển khai, hãy chọn phiên bản collection hiện được tổ chức cho phép và kiểm tra tương thích với ansible-core đã chọn.

Đối với module có nhiều hệ sinh thái, bạn có thể bổ sung các collection **thực sự được playbook dùng**, như:

| Nhiệm vụ | Collection thường liên quan | Cần kiểm chứng thêm |
| --- | --- | --- |
| Hệ thống Linux | **ansible.posix** | Module cụ thể và các executable phụ trợ |
| Cloud AWS | **amazon.aws** | boto3/botocore, API, quyền IAM |
| Kubernetes | **kubernetes.core** | Python Kubernetes SDK, kubeconfig, RBAC |
| Container Docker | **community.docker** | Docker API, socket/endpoint, dependencies của module |
| Thiết bị Cisco IOS | **cisco.ios**, **ansible.netcommon** | network_cli, loại OS, quyền thiết bị |

Không cần cài toàn bộ collections chỉ để “đề phòng”. Mỗi collection có thể kéo theo gói phụ thuộc, tăng kích thước image và bề mặt lỗi/bảo mật.

### Collection có thể tự mô tả dependencies

Khi build, **ansible-builder** có thể phân tích metadata/dependency của collections để thu thập thêm yêu cầu Python và system. Tuy nhiên:

- Không phải mọi dependency nghiệp vụ đều được collection mô tả đầy đủ.
- Một số requirements là **tùy chọn** cho module/plugin cụ thể, không cần cho toàn bộ collection.
- Những phiên bản khác nhau có thể khai báo hoặc xử lý dependency khác nhau.
- Một gói cần ở **managed node** không thể giải quyết chỉ bằng cách đặt vào image EE.

Do đó, việc khai báo thủ công các yêu cầu trong **requirements.txt** hoặc **bindep.txt** vẫn cần thiết khi bản thân playbook/role sử dụng thư viện bên ngoài.

## 6. Khai báo Python packages trong requirements.txt

Tệp **requirements.txt** dùng cú pháp pip:

~~~text
# requirements.txt
jmespath==1.0.1
~~~

Đây là một ví dụ gọn cho thư viện **jmespath**, thường dùng khi thao tác truy vấn JSON với plugin phù hợp. Có thể bổ sung package của cloud API, nhưng phải xem **Requirements** của module đang dùng trong phiên bản collection thực tế.

Ví dụ nhu cầu phụ thuộc theo tác vụ:

| Công việc | SDK thường gặp | SDK nằm ở đâu? |
| --- | --- | --- |
| AWS EC2 qua module gọi API local | **boto3**, **botocore** | EE / Python interpreter chạy module local |
| Kubernetes API qua module local | **kubernetes** | EE / Python interpreter được chọn |
| Module cần JMESPath | **jmespath** | Interpreter thực thi plugin/filter/module tương ứng |
| Module Python trên một managed Linux node | Package theo yêu cầu của module | Thường phải có trên **managed node** |

**Pin version** giúp giảm thay đổi bất ngờ, nhưng cần dùng resolver và test để kiểm tra package tương thích với Python, ansible-core, collection và base OS. Đừng tùy tiện pin hai thư viện cùng hệ sinh thái ở các phiên bản không tương thích rồi chỉ kiểm tra xem pip có cài xong không.

### Interpreter là ranh giới quan trọng

Giả sử SDK được cài trong Python **/usr/local/bin/python3** của EE nhưng module dùng **/usr/bin/python3** ở môi trường khác. Bạn vẫn có thể gặp lỗi **ModuleNotFoundError**, dù lệnh **pip list** ở một interpreter cho thấy package đã có.

Khi kiểm tra, nên ghi rõ Python thực tế được dùng:

~~~bash
ansible-playbook --version
python3 --version
python3 -m pip show jmespath
python3 -c "import sys; print(sys.executable)"
~~~

Nếu playbook gọi API local, có thể chỉ định interpreter phù hợp với môi trường đang chạy Ansible:

~~~yaml
---
- name: Gọi module từ chính execution environment
  hosts: localhost
  connection: local
  gather_facts: false
  vars:
    ansible_python_interpreter: "{{ ansible_playbook_python }}"

  tasks:
    - name: Hiển thị đường dẫn interpreter của Ansible
      ansible.builtin.debug:
        var: ansible_playbook_python
~~~

Đây là ví dụ an toàn trên localhost, không yêu cầu SSH đến host production.

## 7. Khai báo gói hệ thống với bindep.txt

Một số plugin/module cần executable hoặc thư viện OS, ví dụ SSH client, công cụ Git, thư viện LDAP/Kerberos, compiler ở giai đoạn build. **bindep** cung cấp cú pháp biểu đạt những gói đó theo platform, để ansible-builder xử lý phù hợp với base image.

Ví dụ **bindep.txt**:

~~~text
# bindep.txt
openssh-clients [platform:rpm]
openssh-client [platform:dpkg]
~~~

Hai dòng mô tả gói SSH client tương ứng với nhóm hệ thống dùng package manager kiểu RPM hoặc Debian/dpkg. Khi dùng base image thực tế, cần kiểm tra package có đúng tên và repository có sẵn hay không.

Phân biệt:

- **Python package** được quản lý qua pip, thường khai báo ở **requirements.txt**.
- **System package** được quản lý bởi package manager của base image, khai báo trong **bindep.txt**.
- **Collection** được cài qua Ansible Galaxy, khai báo trong **requirements.yml**.
- **Binary hoặc thư viện chỉ cần khi build** có thể được xử lý theo quy tắc bindep/profile build, thay vì để cả compiler vào runtime image một cách không cần thiết.

Không đưa lệnh kiểu **apt install ...** hay **dnf install ...** trực tiếp vào **bindep.txt**; đó không phải cú pháp của bindep. Nếu cần các bước cài bổ sung đặc thù, có thể dùng **additional_build_steps** nhưng nên ưu tiên cơ chế dependency chuẩn để dễ bảo trì và kiểm toán.

## 8. Additional build steps: dùng khi nào?

Schema v3 cho phép bổ sung lệnh ở các giai đoạn xây dựng image. Ví dụ kiểm tra Python dependencies sau khi đã cài:

~~~yaml
---
version: 3

images:
  base_image:
    name: quay.io/ansible/creator-ee:latest

dependencies:
  ansible_core:
    package_pip: ansible-core
  ansible_runner:
    package_pip: ansible-runner
  galaxy: requirements.yml
  python: requirements.txt
  system: bindep.txt

additional_build_steps:
  append_final:
    - RUN python3 -m pip check
~~~

**append_final** chạy thêm chỉ thị build ở giai đoạn cuối, giúp phát hiện một số package Python không thỏa ràng buộc đã khai báo. Nó **không chứng minh** module Ansible tương thích với mọi API hoặc playbook chạy đúng nghiệp vụ.

Những trường hợp có thể hợp lý khi dùng build steps:

- Cài CA certificate nội bộ đã được tổ chức tin cậy và đưa vào image theo quy trình.
- Cấu hình cho một package phụ thuộc vào đường dẫn đặc biệt của hệ điều hành nền.
- Thực hiện phép kiểm tra không làm lộ secrets.
- Gắn metadata build đã được xác minh.

**Không sử dụng build step để chép SSH key, mật khẩu Vault, cloud credential hay token Git vào image.** Chúng có thể nằm trong layer/cache/log của image ngay cả khi một bước sau đó xóa file. Nếu cần truy cập registry hoặc Galaxy riêng trong quá trình build, dùng cơ chế cấp credential ngắn hạn của nền tảng build theo chính sách; xác minh rằng secrets không được lưu vào image/artifact.

### Tránh lạm dụng tùy chỉnh

Một định nghĩa EE có quá nhiều **RUN curl | sh**, cài package từ nguồn không được pin hoặc sửa hệ thống tùy ý sẽ khó tái lập và dễ bị lỗi bảo mật. Chỉ bổ sung bước ngoài chuẩn khi có lý do rõ, đi kèm review và kiểm thử.

## 9. Tạo build context và xây image bằng ansible-builder

Để chạy ví dụ cần:

- **ansible-builder** hỗ trợ schema v3 được cài trên máy build.
- Container engine phù hợp như **Podman** hoặc **Docker**.
- Kết nối tới nguồn base image, PyPI/registry Python, collection registry và OS repositories.
- Các tệp **execution-environment.yml**, **requirements.yml**, **requirements.txt**, **bindep.txt** tồn tại trong thư mục project.

Kiểm tra toolchain:

~~~bash
ansible-builder --version
podman --version
~~~

Nếu dùng Docker, thay **podman** bằng container engine thực tế và truyền lựa chọn tương ứng cho builder.

### 9.1. Chỉ sinh build context trước

~~~bash
ansible-builder create -f execution-environment.yml
~~~

Lệnh **create** sinh ngữ cảnh build và các file cần cho container build mà không trực tiếp xây image. Đây là bước hữu ích để kiểm tra:

- Các file requirements được tìm đúng vị trí.
- Cấu trúc định nghĩa EE và bước build được chuyển thành context.
- Những gì sẽ cài vào image không có bất kỳ credential hoặc file riêng tư bị đưa vào ngoài chủ đích.
- Những lệnh RUN phát sinh có phù hợp với base image và chính sách hệ thống hay không.

**Không coi create thành công là chứng minh image có thể build.** Các lỗi tải package, package manager, mạng và xung đột SDK thường chỉ xuất hiện trong bước build.

### 9.2. Build image

~~~bash
ansible-builder build \
  -f execution-environment.yml \
  -t localhost/ansible-ee-demo:lab \
  --container-runtime podman
~~~

Tên **localhost/ansible-ee-demo:lab** là tên image local dành cho thực hành, chưa phải registry image đã publish. Nếu sử dụng Docker, đổi tham số **--container-runtime** thành **docker** và kiểm tra Docker daemon đã được chuẩn bị.

Đối với production, nên:

1. Build từ **commit đã được review**.
2. Dùng base image có **digest bất biến**.
3. Pin ansible-core, runner, collections và SDK theo ma trận đã kiểm thử.
4. Ghi log, phiên bản toolchain, thời điểm build và kết quả quét lỗ hổng.
5. Đưa image lên registry đã phê duyệt, sử dụng digest/tag không bị ghi đè cho deployment.
6. Giữ metadata nguồn và cơ chế xác minh image integrity khi pull.

**Không khẳng định build thành công khi chưa thật sự chạy lệnh trên môi trường của bạn.** Bài học cung cấp mẫu và các bước kiểm tra, không phải log một image đã được tạo trong phiên làm việc này.

## 10. Kiểm chứng nội dung image sau build

Sau build, nên xác nhận **những gì thực sự nằm trong EE**, thay vì tin hoàn toàn vào tệp khai báo.

Ví dụ kiểm tra bằng Podman:

~~~bash
# Xem image local có tồn tại không
podman images localhost/ansible-ee-demo

# Kiểm tra binary, phiên bản Ansible và collections trong image
podman run --rm --entrypoint /bin/sh \
  localhost/ansible-ee-demo:lab -c \
  "ansible-playbook --version && ansible-galaxy collection list"

# Kiểm tra một Python dependency
podman run --rm --entrypoint /bin/sh \
  localhost/ansible-ee-demo:lab -c \
  "python3 -c 'import jmespath; print(jmespath.__version__)'"
~~~

Các lệnh giả định image có **/bin/sh** và **python3** theo cấu trúc base image đã chọn. Nếu base image đặc thù không có shell/đường dẫn đó, sử dụng entrypoint/command phù hợp. Cũng cần xác nhận binary được kiểm tra nằm trong đúng Python environment mà Ansible sử dụng.

### Playbook smoke test

**inventories/local.ini**:

~~~ini
[local]
localhost ansible_connection=local
~~~

**playbooks/verify-ee.yml**:

~~~yaml
---
- name: Smoke test execution environment
  hosts: local
  gather_facts: false

  tasks:
    - name: Kiểm tra module built-in hoạt động
      ansible.builtin.assert:
        that:
          - inventory_hostname == 'localhost'

    - name: Hiển thị Python thực thi Ansible
      ansible.builtin.debug:
        msg: "Python: {{ ansible_playbook_python }}"
~~~

Playbook này kiểm tra các tác vụ built-in trên localhost. Để kiểm tra **ansible.posix** thật sự, dùng **ansible-doc** như bước riêng dưới đây, và tốt hơn nữa là viết một test gọi module cụ thể trên host thử có điều kiện phù hợp. **Không tính task bị bỏ qua (skipped) là bằng chứng module đã hoạt động.**

Một smoke test ngắn gọn đáng tin hơn là:

~~~bash
podman run --rm --entrypoint /bin/sh \
  localhost/ansible-ee-demo:lab -c \
  "ansible-doc -t module ansible.posix.sysctl >/dev/null && echo COLLECTION_OK"
~~~

Task/module được dùng ở đây chỉ để xác minh **module được phân giải**, không thực hiện thay đổi sysctl trên host.

### Kiểm chứng trong Ansible Navigator hoặc controller

Trong hệ sinh thái hỗ trợ EE, có thể chọn image khi chạy playbook. Ví dụ với **ansible-navigator** đã được cài và cấu hình:

~~~bash
ansible-navigator run playbooks/verify-ee.yml \
  -i inventories/local.ini \
  --mode stdout \
  --execution-environment true \
  --execution-environment-image localhost/ansible-ee-demo:lab
~~~

Tùy phiên bản **ansible-navigator**, cú pháp option hoặc cấu hình mặc định có thể thay đổi; xem help của phiên bản được dùng. Khi chạy trong Automation Controller, image EE cần có trong registry mà execution node có quyền pull, và Job Template phải trỏ đúng image/credential/inventory. Chỉ định EE không tự cho phép truy cập mạng hoặc cấp SSH key.

## 11. Giữ tính tái lập và kiểm soát phiên bản

Một EE build từ **latest** có thể thay đổi sau vài tuần dù file YAML vẫn giống hệt. Vì vậy cần nghĩ tới **reproducibility** ngay từ khi khai báo.

| Đối tượng | Nguy cơ khi không pin | Cách kiểm soát |
| --- | --- | --- |
| Base image | OS/Python/system packages thay đổi | Chốt image digest được phê duyệt |
| ansible-core | Module/connection behavior đổi | Pin phiên bản, kiểm thử upgrade |
| ansible-runner | Khác giao diện runner/controller | Pin phiên bản phù hợp platform |
| Collections | Module options, plugin behavior đổi | Pin version trong requirements.yml |
| Python SDK | API/typing/dependency thay đổi | Pin/lock, dùng resolver và pip check |
| System packages | Package repository phát hành bản mới | Kiểm soát base OS/repository/snapshot phù hợp |
| Build tools | ansible-builder/container engine đổi | Ghi version và CI image build |
| Runtime inputs | Inventory, vars, Vault, credential thay đổi | Ghi revision/nguồn bí mật, kiểm tra trước chạy |

Mẫu diễn đạt cho production (cố ý dùng placeholder, **chưa thể build cho tới khi được thay**):

~~~yaml
---
version: 3

images:
  base_image:
    name: "registry.example.invalid/approved/ee-base@sha256:REPLACE_WITH_DIGEST"

dependencies:
  ansible_core:
    package_pip: "ansible-core==REPLACE_WITH_APPROVED_VERSION"
  ansible_runner:
    package_pip: "ansible-runner==REPLACE_WITH_APPROVED_VERSION"
  galaxy: requirements.yml
  python: requirements.txt
  system: bindep.txt
~~~

**Digest** nhận diện nội dung image bất biến trong registry, không tương đương với tag tùy ý có thể thay đổi. Nếu dự án có multi-architecture images, cần kiểm tra manifest/digest và kiến trúc tương ứng với runner thực tế.

### Sự khác biệt giữa “đúng YAML” và “đúng image”

Một pipeline chỉ chạy YAML lint cho **execution-environment.yml** có thể bỏ sót:

- Base image không tồn tại hoặc cần credential chưa cấu hình.
- Package Python không tương thích với interpreter.
- OS package không có trong repository của base image.
- Collection yêu cầu ansible-core cao hơn version được pin.
- Một plugin cần executable hệ thống nhưng bindep chưa khai báo.
- Module gọi cloud API nhưng runner không có network hoặc quyền.
- Thiết bị đích cần interpreter hoặc SDK riêng.

Do đó, kiểm thử EE phải gồm **parse → create → build → inspect → smoke test → integration test** trên hạ tầng thử trước khi công bố phiên bản production.

## 12. Gắn EE vào CI/CD và quản lý secrets

Một pipeline tham khảo:

~~~mermaid
flowchart TD
    A[Thay đổi EE YAML hoặc dependencies] --> B[PR: lint + review]
    B --> C[ansible-builder create]
    C --> D[Build image với nguồn pin]
    D --> E[Kiểm tra package, collection, Python SDK]
    E --> F[Smoke test + integration test]
    F --> G{Tất cả PASS?}
    G -- Không --> H[Chặn phát hành]
    G -- Có --> I[Quét image, ghi metadata, publish digest]
    I --> J[Staging sử dụng đúng EE image]
    J --> K[Verify playbook + inventory]
    K --> L[Phê duyệt production]
    L --> M[Deploy với image digest đã duyệt]
~~~

Một pipeline có thể lưu báo cáo:

~~~yaml
---
ee_build:
  git_commit: "REPLACE_WITH_CONFIG_REPO_COMMIT"
  ansible_builder_version: "REPLACE_WITH_ACTUAL_VERSION"
  base_image_digest: "REPLACE_WITH_DIGEST"
  ee_image_digest: "REPLACE_WITH_BUILT_IMAGE_DIGEST"
  test_result: "passed"
~~~

Đây chỉ là mẫu metadata; không ghi **passed** nếu build và test chưa thực sự hoàn thành.

### Secrets có nên đưa vào image?

**Không.** Execution Environment nên chứa **mã và các dependency không nhạy cảm**, không chứa credential vận hành:

- Không đặt **ansible_password**, **ansible_become_password**, SSH private key hay Vault password trong **execution-environment.yml**.
- Không COPY tệp **~/.ssh/** hoặc **vault-password.txt** vào image ở build steps.
- Không nhúng cloud access key vào image layers hoặc ENV mặc định.
- Đối với Galaxy/registry nội bộ cần xác thực khi build, dùng cơ chế secret tạm do nền tảng build cung cấp, review khả năng xuất hiện trong layer/cache/log.
- Khi chạy, cấp credential qua secret manager/CI secret store/controller credential, giới hạn quyền và vòng đời.
- Dùng **no_log: true** ở task xử lý bí mật, tránh output/diff làm lộ token hoặc cấu hình chứa password.

Bảo đảm runner production chỉ sử dụng image EE đã kiểm thử, không tự pull **latest** từ nguồn không kiểm soát rồi sử dụng với secret production.

### Khác biệt giữa build-time và runtime

| Thời điểm | Có gì? | Không nên nhầm với |
| --- | --- | --- |
| Build-time | Base image, Galaxy/Python/system packages, custom steps | Inventory/credentials production lúc chạy |
| Runtime | EE image + playbook/inventory được mount/cung cấp + credentials đúng môi trường | Tự động cài SDK mới vào image |
| Managed node | Python, package manager, dịch vụ và file của host đích | Các thư viện chỉ nằm trong EE container |

Nếu thay đổi inventory hoặc secret của môi trường, có thể không cần rebuild EE; ngược lại, nếu thêm Python SDK/module vào EE, phải build/publish phiên bản image mới rồi kiểm thử. Việc tách riêng các lớp này giúp CI/CD rõ ràng và giảm rủi ro phân phối secrets.

## 13. Xử lý các lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| ansible-builder không hiểu **version: 3** | Phiên bản builder quá cũ | Xác nhận version và nâng theo ma trận hỗ trợ |
| Không tìm thấy **requirements.yml** | Đường dẫn tính từ định nghĩa/build context không khớp | Kiểm tra project layout, tệp được khai báo và context |
| Không pull được base image | Tag sai, registry chặn, thiếu credential hoặc TLS | Kiểm tra registry, digest, certificate và quyền pull |
| Module FQCN không tồn tại | Thiếu collection hoặc version không có module đó | Xem **ansible-galaxy collection list** và **ansible-doc** |
| Lỗi **ModuleNotFoundError: boto3** | SDK chưa cài trong interpreter thực thi module | Xác định module chạy local/remote, kiểm tra đúng Python |
| Python packages xung đột | Pin phiên bản không tương thích | Kiểm tra pip resolver, **pip check**, lockfile và CI |
| Không tìm thấy SSH/rsync executable | Thiếu system package | Cập nhật **bindep.txt** và build lại |
| Lỗi package not found khi build | Package name không khớp base OS | Xem package manager và selector **platform:rpm/dpkg** |
| Build thành công, playbook lỗi Authentication | Credential runtime không đúng/không được cấp | Xem inventory, credential source và quyền; không đưa secret vào image |
| Playbook chạy ngoài EE vẫn PASS nhưng trong EE FAIL | SDK/collection/runtime khác nhau | Chạy smoke test bằng **chính EE image** |
| Container không thấy tệp playbook | Workdir/mount/project path không đúng | Kiểm tra cơ chế mount/workdir của runner/controller |
| Image rất lớn | Cài compiler, package hoặc collections không cần | Rà dependencies và loại phần không sử dụng |
| Cùng định nghĩa nhưng build khác nhau | latest tag, floating package và registry đổi | Pin digest/version, giữ dependency lock và metadata |
| Module cloud chạy local được nhưng host khác lỗi | Interpreter khác hoặc SDK cần trên managed host | Xác định execution locality, sửa nơi đặt dependency |

### Quy trình chẩn đoán theo lớp

1. **Schema:** builder parse được definition không?
2. **Build context:** requirements và build steps có đúng đường dẫn không?
3. **Image:** container có đúng Ansible, collection, SDK, executable không?
4. **Runtime:** runner/container có thấy project, inventory, secrets và mạng không?
5. **Managed host/API:** kết nối, quyền, interpreter và dịch vụ đích có sẵn không?
6. **Hậu kiểm:** task thực sự đưa hạ tầng về trạng thái mong muốn chưa?

Đi đúng thứ tự này giúp tránh một lỗi rất phổ biến: **thêm SDK vào image để xử lý lỗi AccessDenied**, trong khi nguyên nhân thực tế là IAM/RBAC hoặc sai identity.

## 14. Checklist review cho execution-environment.yml

Trước khi merge một thay đổi EE, có thể dùng danh sách sau:

- [ ] **version: 3** được hỗ trợ bởi phiên bản ansible-builder của CI.
- [ ] **Base image** đến từ nguồn tin cậy, kiến trúc phù hợp, được pin digest cho production.
- [ ] Phiên bản **ansible-core**, **ansible-runner**, collections và Python packages đã được xác minh tương thích.
- [ ] Những SDK cần chạy local có trong EE; dependency của managed node được xử lý riêng.
- [ ] **requirements.yml**, **requirements.txt** và **bindep.txt** đều tồn tại và đúng định dạng.
- [ ] Build steps không chép secrets, không tải script tùy ý chưa được kiểm chứng.
- [ ] **ansible-builder create** và **ansible-builder build** đạt trên runner kiểm thử.
- [ ] **ansible-doc** và các bước import Python xác nhận module/SDK cần thiết có trong image.
- [ ] Smoke test và integration test chạy **bằng chính EE image** dự kiến deploy.
- [ ] Image đã được quét, gắn metadata phiên bản, publish dưới digest hoặc tag bất biến.
- [ ] Quyền pull/push registry và quyền truy cập runner/controller được giới hạn đúng vai trò.
- [ ] Credentials, inventory, Vault password chỉ được cấp **lúc chạy**, không nhúng trong image.
- [ ] Có phương án dùng lại EE image đã biết tốt khi bản mới gây lỗi.

Checklist không thay thế kiểm thử chuyên môn, nhưng giúp đưa các phụ thuộc vô hình thành tiêu chí kiểm soát rõ ràng trong pull request và CI/CD.

## 15. Bài tập thực hành

**Bài 1 – Phân biệt nơi cài dependency.** Một playbook chạy **kubernetes.core.k8s_info** trên **localhost** trong EE nhưng báo thiếu Python Kubernetes SDK. Hãy xác định nơi phải cài SDK và giải thích vì sao cài SDK trên worker node Kubernetes chưa đủ.

**Bài 2 – Thiết kế definition.** Viết một **execution-environment.yml** schema v3 gồm **images.base_image**, **ansible_core**, **ansible_runner**, **galaxy**, **python** và **system**. Mô tả đường dẫn của từng tệp yêu cầu và chức năng của chúng.

**Bài 3 – Bộ phụ thuộc.** Một role dùng **ansible.posix**, filter cần jmespath và một task cần SSH client. Hãy phân loại từng dependency vào **requirements.yml**, **requirements.txt** hay **bindep.txt**. Có thành phần nào cần kiểm tra ở managed node không?

**Bài 4 – Tìm nguyên nhân ModuleNotFoundError.** SDK đã nằm trong EE, nhưng một task được chạy trên managed host vẫn lỗi import Python. Nêu các bước xác định **ansible_python_interpreter** và nơi module thực thi trước khi thay đổi image.

**Bài 5 – Reproducibility.** Một đội dùng base image **latest**, ansible-core không pin và collection không pin. Sau hai tuần, cùng source code cho kết quả khác nhau. Đề xuất cách khóa base digest, package, collection và lưu metadata build để điều tra.

**Bài 6 – CI bảo mật.** Một developer đề xuất dùng **additional_build_steps** để COPY SSH private key vào image nhằm giải quyết lỗi kết nối. Chỉ ra rủi ro với layer/cache/registry và thiết kế cách cấp credential runtime an toàn hơn.

**Bài 7 – Điều tra lỗi build.** **ansible-builder create** thành công nhưng **build** thất bại vì gói **openssh-clients** không tồn tại trên base image Debian. Đề xuất sửa **bindep.txt** theo đúng platform và cách xác nhận tên package.

**Bài 8 – Tạo cổng phát hành.** Thiết kế pipeline PR kiểm tra schema/versions, build, smoke test, scan, publish image rồi triển khai staging trước production. Định nghĩa tiêu chí PASS/FAIL cho từng bước.

**Bài 9 – Chọn bằng chứng.** Khi build EE mới, cần lưu những thông tin nào để trả lời: “Đã chạy Ansible từ commit nào, với collection phiên bản nào, từ image digest nào và test gì đã PASS?” Hãy thiết kế manifest không chứa secrets.

## 16. Ghi nhớ

- **execution-environment.yml là bản định nghĩa build image**, không phải playbook triển khai hay nơi chứa secrets.
- Với ansible-builder schema **version: 3**, các nhóm quan trọng là **images**, **dependencies** (core, runner, Galaxy, Python, system) và khi cần là **additional_build_steps**.
- **Collection**, **Python SDK** và **OS executable** là các loại dependency khác nhau; phải đặt vào tệp và môi trường phù hợp.
- **EE không thay thế managed-node dependencies.** Xác định module thực thi ở control node, container runner hay host đích trước khi xử lý lỗi.
- **Đúng YAML chưa đủ:** cần tạo context, build image, kiểm tra phiên bản, chạy smoke test và integration test.
- **Pin version/digest** cho môi trường thật; kiểm tra kỹ base image, package repositories và version matrix.
- **Không nhúng Vault password, SSH key hoặc cloud token trong image.** Cấp credentials lúc chạy với quyền tối thiểu và bảo vệ log/artifact.
- **Dùng cùng EE image** từ CI qua staging tới production để giảm khác biệt toolchain và tăng khả năng truy vết.

Khi được khai báo và kiểm chứng đúng, Execution Environment giúp Ansible vận hành ổn định hơn trên nhiều máy và nhiều môi trường: playbook, collections, SDK và các công cụ cần thiết đi cùng một image được quản lý phiên bản, còn quyền truy cập và dữ liệu cấu hình được cấp đúng thời điểm triển khai.
