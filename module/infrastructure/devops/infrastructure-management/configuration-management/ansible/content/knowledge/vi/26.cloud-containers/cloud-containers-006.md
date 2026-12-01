# Quản lý Docker hoặc Podman bằng collection tương ứng

Khi tự động hóa máy chủ bằng Ansible, cài Docker hoặc Podman mới chỉ là bước chuẩn bị. Công việc vận hành còn bao gồm tải image, tạo network và volume, khởi chạy container với cấu hình mong muốn, giới hạn quyền, cập nhật phiên bản và kiểm tra sau triển khai. Để mô tả các công việc đó một cách có thể chạy lại, Ansible cung cấp **collection chuyên dụng theo container engine**: `community.docker` cho Docker và `containers.podman` cho Podman.

Bài học thuộc chương **Cloud và container** của lộ trình quản lý cấu hình hạ tầng bằng Ansible. Nó kết nối các khái niệm inventory, connection, playbook, modules, biến Jinja2, roles, collections, Ansible Vault và kiểm tra thay đổi trước khi vận hành nhiều máy nhất quán. Trọng tâm là **chọn đúng collection, module và điều kiện thực thi**, bởi Docker và Podman có cách vận hành khác nhau dù cùng sử dụng khái niệm container image.

> **Nguyên tắc:** Collection chỉ cung cấp logic tự động hóa. Engine Docker hoặc Podman, quyền truy cập engine, runtime dependencies, image và kết nối tới máy cần quản lý vẫn phải được chuẩn bị riêng.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt Docker Engine và Podman ở mức cần thiết để chọn Ansible collection.
- Gọi module bằng **FQCN** như `community.docker.docker_container` và `containers.podman.podman_container`.
- Xác định module thực thi ở **control node** hay **managed node**, và engine/container thực sự nằm trên máy nào.
- Viết playbook quản lý vòng đời container, image, port mapping và kiểm tra trạng thái.
- Hiểu sự khác nhau giữa Docker Compose v2, Podman pods và Podman Quadlet.
- Nhận diện những rủi ro của Docker socket, Podman rootless, secrets, volume, image tag và thao tác recreate.
- Áp dụng `--syntax-check`, `--check`, kiểm tra staging và pull request trong giới hạn mà các module hỗ trợ.

## 2. Chọn collection theo engine, không theo tên “container”

| Tiêu chí | Docker | Podman |
| --- | --- | --- |
| Container engine | Docker Engine (thường giao tiếp với Docker daemon) | Podman (kiến trúc daemonless cho thao tác cục bộ; có khả năng cung cấp API service khi cần) |
| Collection thường dùng | `community.docker` | `containers.podman` |
| Module vòng đời container | `community.docker.docker_container` | `containers.podman.podman_container` |
| Module image tiêu biểu | `community.docker.docker_image_pull` | `containers.podman.podman_image` |
| Module quản lý mạng | `community.docker.docker_network` | `containers.podman.podman_network` |
| Module quản lý volume | `community.docker.docker_volume` | `containers.podman.podman_volume` |
| Module dành cho registry login | `community.docker.docker_login` | `containers.podman.podman_login` |
| Cách tổ chức nhiều container thường gặp | Docker Compose v2 | Podman pods, Quadlet/systemd; Compose chỉ khi môi trường có thành phần tương thích được kiểm chứng |
| Truy cập engine khi quản lý máy Linux từ xa | Docker API/socket trên managed host, hoặc endpoint được bảo vệ | Lệnh `podman` trên managed host, dưới danh tính người dùng chạy module |
| Rootless | Có chế độ rootless tùy cấu hình engine | Rootless là kịch bản phổ biến; cần cấu hình user namespace, storage và phiên người dùng |

**Không hoán đổi tên module một cách máy móc.** Ví dụ, cả hai module quản lý container đều có `state: started`, nhưng có những tham số khác nhau:

```yaml
# Docker
community.docker.docker_container:
  name: lab_web
  image: docker.io/library/nginx:alpine
  state: started
  published_ports:
    - "127.0.0.1:8080:80"
```

```yaml
# Podman
containers.podman.podman_container:
  name: lab_web
  image: docker.io/library/nginx:alpine
  state: started
  publish:
    - "127.0.0.1:8080:80"
```

`published_ports` là tên tham số điển hình của module Docker; `publish` là tên chính thức trong module Podman (module Podman cũng có alias tương ứng). Các option khác như pull policy, khả năng cập nhật trực tiếp và cách restart cũng cần tra riêng từng module.

### “Collection” khác “engine” ở đâu?

Ansible collection được cài để Ansible **tìm được module và plugin**. Nó không tự cài Docker Engine hay Podman runtime trên máy đích, không tự tạo registry account và không cấp quyền chạy container.

- `ansible-galaxy collection install community.docker`: cài nội dung tự động hóa Docker.
- `ansible-galaxy collection install containers.podman`: cài nội dung tự động hóa Podman.
- Việc cài **Docker Engine/Podman** phải tuân theo hệ điều hành, repository và chính sách của máy được quản lý. Nếu bạn cài engine bằng Ansible, hãy tách thành role chuẩn bị host với quyền và version được kiểm soát.

`ansible-core` không bao gồm mặc định hai collection này. Gói Ansible cộng đồng có thể kèm một số collections, nhưng danh sách và version thay đổi; **kiểm tra môi trường thật** thay vì dựa vào giả định.

## 3. Control node, managed node và nơi container thực sự chạy

Ví dụ thường gặp là Ansible chạy trên một CI runner hoặc laptop Linux, điều phối hai nhóm máy chủ Linux:

```mermaid
flowchart LR
    G["Git / CI / Người vận hành"] --> C["Ansible control node<br/>ansible-core + collections"]
    C -->|"SSH + module"| D["Docker managed host<br/>Docker daemon / API"]
    C -->|"SSH + module"| P["Podman managed host<br/>podman executable"]
    D --> DC["Docker containers"]
    P --> PC["Podman containers"]
```

Trong mẫu quản lý host qua SSH:

1. **Control node** đọc inventory, template, roles và collection; chọn host và task.
2. **Ansible** chuyển module/tác vụ để thực thi trên **managed host**, bằng connection plugin `ansible.builtin.ssh` (hoặc cơ chế được cấu hình).
3. Module Docker trên host thực thi giao tiếp với **Docker daemon/API** theo socket hoặc endpoint được chỉ định.
4. Module Podman trên host thực thi gọi **lệnh `podman`** khả dụng cho user đó.
5. Engine chạy container **trên managed host**, trả thông tin về cho Ansible để báo `ok`, `changed` hoặc `failed`.

Sự phân biệt này giải thích hai lỗi phổ biến:

- Cài `community.docker` trên controller nhưng **máy đích chưa cài/chạy Docker Engine** vẫn không quản lý container được.
- Có `podman` trên laptop điều khiển nhưng **managed host không có lệnh `podman`** thì `containers.podman.podman_container` chạy trên managed host sẽ thất bại.

Ngoại lệ có chủ đích: có thể dùng `hosts: localhost` hoặc `delegate_to: localhost` để chạy module trên controller, hoặc kết nối Docker API từ xa bằng `docker_host`/connection phù hợp. Khi làm vậy phải phân biệt **máy thực thi module** với **máy chứa engine**. Trong bài, ta ưu tiên SSH trực tiếp vào host chứa engine để ví dụ rõ ràng.

## 4. Điều kiện trước khi chạy: Docker và Podman có yêu cầu khác nhau

### Phía control node

- Cài `ansible-core` và Python trong phiên bản được hỗ trợ.
- Cài đúng collection `community.docker` hoặc `containers.podman`.
- Cung cấp inventory, SSH key/credential, quyền Vault và các biến môi trường phù hợp.
- Xác minh version collection tương thích với version `ansible-core` và phiên bản container engine trên managed host.

Ví dụ:

```bash
ansible --version
ansible-galaxy collection install community.docker containers.podman
ansible-galaxy collection list
ansible-doc community.docker.docker_container
ansible-doc containers.podman.podman_container
```

Trong dự án thật, dùng file requirements khóa version sau khi đã chọn bộ phiên bản phù hợp, và cài cùng một bộ trên máy phát triển/CI/execution environment.

### Phía Docker managed host

- Linux có Docker Engine/daemon hoạt động và socket/API có thể truy cập từ user chạy task.
- Python interpreter mà Ansible dùng trên managed host cùng các Python dependencies **theo phiên bản module hiện dùng**.
- Kết nối đến registry nếu image chưa được tải về; dung lượng đĩa, network và filesystem đủ điều kiện.

Một điểm phiên bản quan trọng: **`community.docker.docker_container` ở các bản collection hiện hành không bắt buộc cài Docker SDK for Python**; module có mã giao tiếp Docker API được đóng gói trong collection. Những module khác, hoặc các bản collection cũ, có thể có yêu cầu khác. Vì vậy, không áp dụng quy tắc “mọi module Docker cần `pip install docker`” mà không đọc mục *Requirements*.

Docker socket mặc định thường là `/var/run/docker.sock`, nhưng có thể khác khi Docker chạy rootless hoặc với endpoint riêng. Quyền truy cập socket thường tương đương khả năng kiểm soát container ở mức đặc quyền cao; chỉ cấp cho tài khoản được phép.

### Phía Podman managed host

- Linux có binary `podman` trong `PATH` của user thực thi task.
- Tài khoản chạy Ansible có quyền sử dụng storage, network, cgroups và rootless namespace phù hợp.
- Python Ansible hỗ trợ trên managed host (nếu dùng SSH và các Ansible Python modules), đồng thời phiên bản Podman phải hỗ trợ tham số mà module yêu cầu.
- Registry authentication và storage được cấu hình **cho đúng user**; container rootless của user A không tự hiển thị như container của user B.

Kiểm tra thủ công từ **managed host** (chỉ đọc thông tin):

```bash
docker version
docker info
podman --version
podman info
```

Các lệnh trên được dùng tùy engine mà host thực sự cài; không cần cài cả hai engine trên mọi host.

## 5. Cấu trúc repository và inventory theo nhóm engine

Một cấu trúc có thể tái sử dụng:

```text
ansible-containers/
├── ansible.cfg
├── collections/
│   └── requirements.yml
├── inventories/
│   └── lab/
│       ├── hosts.yml
│       └── group_vars/
│           ├── docker_hosts.yml
│           └── podman_hosts.yml
└── playbooks/
    ├── docker-web.yml
    └── podman-web.yml
```

File `collections/requirements.yml` có thể bắt đầu bằng:

```yaml
---
collections:
  - name: community.docker
  - name: containers.podman
```

Để các kết quả lặp lại được, ở dự án production hãy bổ sung `version: "==X.Y.Z"` với **phiên bản đã kiểm chứng** cho từng collection. `X.Y.Z` chỉ là ký hiệu minh họa; không chép trực tiếp vào requirements rồi cho rằng đã khóa version.

```bash
ansible-galaxy collection install -r collections/requirements.yml
```

Inventory `inventories/lab/hosts.yml`:

```yaml
---
all:
  children:
    docker_hosts:
      hosts:
        docker-lab.example.test:
          ansible_host: docker-lab.example.test
    podman_hosts:
      hosts:
        podman-lab.example.test:
          ansible_host: podman-lab.example.test
```

Các hostname `.example.test` chỉ là **placeholder**; phải thay bằng DNS/IP của lab do bạn quản lý khi chạy thật. Việc tách nhóm giúp playbook không gửi module Docker đến host chỉ có Podman.

Ví dụ `inventories/lab/group_vars/docker_hosts.yml`:

```yaml
---
ansible_connection: ansible.builtin.ssh
ansible_user: ansible_runner
web_image: docker.io/library/nginx:alpine
web_host_port: 8080
```

Ví dụ `inventories/lab/group_vars/podman_hosts.yml`:

```yaml
---
ansible_connection: ansible.builtin.ssh
ansible_user: podman_runner
web_image: docker.io/library/nginx:alpine
web_host_port: 8081
```

Hai bộ biến thể hiện **cùng một ý định**: khởi chạy web image qua engine của host, nhưng vẫn giữ ngữ nghĩa khác nhau ở task. Nếu cần quản lý máy ở staging và production, có thể tách inventory/`group_vars` theo môi trường và sử dụng role để tái sử dụng task; đảm bảo biến có tên và precedence nhất quán.

## 6. Playbook Docker: chạy một container web

File `playbooks/docker-web.yml`:

```yaml
---
- name: Quản lý web container qua Docker Engine
  hosts: docker_hosts
  gather_facts: false
  become: true

  tasks:
    - name: Đảm bảo web container được tạo và đang chạy
      community.docker.docker_container:
        name: ansible_lab_web_docker
        image: "{{ web_image }}"
        state: started
        restart_policy: unless-stopped
        published_ports:
          - "127.0.0.1:{{ web_host_port }}:80"
      register: docker_web_result

    - name: Thông báo Ansible có áp dụng thay đổi hay không
      ansible.builtin.debug:
        msg: "Docker container changed={{ docker_web_result.changed }}"
```

Giải thích:

- `hosts: docker_hosts` chọn nhóm máy Docker trong inventory.
- `become: true` minh họa quyền nâng cấp để truy cập daemon/socket Docker của hệ thống. Trong môi trường thật, hãy thiết kế service account và chính sách quyền tối thiểu; không cấp sudo rộng không cần thiết.
- `image` nhận giá trị biến Jinja2 từ inventory.
- `state: started` yêu cầu container tồn tại và ở trạng thái chạy.
- `restart_policy: unless-stopped` là chính sách restart của Docker cho container, không thay cho health check ứng dụng.
- `published_ports` chỉ bind cổng 8080 trên **loopback của Docker host**, không công khai cổng này lên mọi interface.
- `register` thu kết quả task để log có thể cho biết Ansible có ghi nhận thay đổi.

Chạy từ gốc repository khi đã có **Docker host thật, kết nối SSH, daemon, quyền và registry**:

```bash
ansible-playbook -i inventories/lab/hosts.yml \
  playbooks/docker-web.yml --syntax-check

ansible-playbook -i inventories/lab/hosts.yml \
  playbooks/docker-web.yml --limit docker_hosts
```

Kiểm tra trên **Docker managed host**:

```bash
docker ps --filter name=ansible_lab_web_docker
curl -fsS http://127.0.0.1:8080/
```

Nếu Docker host từ xa, `127.0.0.1` trong lệnh `curl` là **chính Docker host**, không phải localhost của máy điều khiển. Bạn có thể đăng nhập vào lab host được phép quản lý hoặc chạy kiểm tra qua một cơ chế đã cấu hình phù hợp.

**Lưu ý:** image `nginx:alpine` thuận tiện cho demo nhưng tag `alpine` có thể thay đổi theo thời gian. Môi trường production nên dùng version/digest phù hợp với chính sách, kiểm tra lỗ hổng và kế hoạch cập nhật image có kiểm soát.

## 7. Playbook Podman: rootless và người sở hữu container

Podman hỗ trợ chế độ **rootless**, trong đó người dùng thông thường có thể chạy container với user namespace. Đây là khác biệt vận hành quan trọng vì mỗi user có storage, trạng thái container và runtime session riêng.

File `playbooks/podman-web.yml`:

```yaml
---
- name: Quản lý web container bằng Podman rootless
  hosts: podman_hosts
  gather_facts: false
  become: false

  tasks:
    - name: Đảm bảo web container Podman đang chạy
      containers.podman.podman_container:
        name: ansible_lab_web_podman
        image: "{{ web_image }}"
        state: started
        pull: missing
        publish:
          - "127.0.0.1:{{ web_host_port }}:80"
      register: podman_web_result

    - name: Thông báo trạng thái thay đổi Podman
      ansible.builtin.debug:
        msg: "Podman container changed={{ podman_web_result.changed }}"
```

Ở đây:

- `become: false` là lựa chọn có chủ đích để container thuộc `podman_runner`, user đăng nhập qua SSH.
- Module `containers.podman.podman_container` cần lệnh `podman` khả dụng **trên Podman managed host**; nó không tự cài Podman.
- `pull: missing` chỉ yêu cầu tải image nếu chưa có. Mô hình cập nhật image khi registry có bản mới cần được thiết kế riêng.
- `publish` sử dụng cú pháp port mapping của Podman, trong ví dụ bind cổng 8081 trên loopback của host.

Chạy:

```bash
ansible-playbook -i inventories/lab/hosts.yml \
  playbooks/podman-web.yml --syntax-check

ansible-playbook -i inventories/lab/hosts.yml \
  playbooks/podman-web.yml --limit podman_hosts
```

Kiểm tra trên **Podman managed host, bằng cùng user `podman_runner`**:

```bash
podman ps --filter name=ansible_lab_web_podman
curl -fsS http://127.0.0.1:8081/
```

Nếu đăng nhập bằng user khác hoặc dùng `sudo podman ps`, bạn có thể nhìn thấy **tập container khác**, rồi kết luận nhầm rằng container vừa được tạo không tồn tại. Đừng chuyển `become: true` một cách tùy tiện: như vậy có thể tạo container rootful dưới tài khoản root, khác hoàn toàn trạng thái rootless dự kiến.

**Giới hạn của ví dụ:** một container đang chạy thành công không tự bảo đảm nó khởi động đúng sau khi host reboot hoặc khi user session kết thúc. Với dịch vụ lâu dài, nên xem cách tích hợp **Quadlet/systemd**, user lingering, network và storage theo phiên bản Podman/distro cụ thể.

## 8. Vòng đời container và tính idempotent

Cả hai collection đều cho phép mô tả trạng thái mong muốn thay vì lúc nào cũng gọi lệnh `run`. Nhưng từng trạng thái và tham số có ngữ nghĩa riêng:

| Ý định | Docker `docker_container` | Podman `podman_container` |
| --- | --- | --- |
| Có container và đang chạy | `state: started` | `state: started` |
| Có container, chưa nhất thiết đang chạy | `state: present` | `state: present` |
| Đảm bảo container dừng | `state: stopped` | `state: stopped` |
| Gỡ container theo tên | `state: absent` | `state: absent` |
| Tạo lại vì thay đổi cấu hình | Module có thể recreate khi cần, có các option điều khiển | Module có thể recreate khi cần, có tùy chọn `recreate` |

**Idempotent** nghĩa là khi cùng trạng thái mong muốn đã đạt và không có dữ liệu làm thay đổi quyết định, chạy lại thường không tạo thay đổi ngoài ý muốn. Ví dụ chạy lại `state: started` với cùng image, port mapping và cấu hình có thể báo `ok` thay vì `changed`.

Điều cần lưu ý:

- **Thay đổi cấu hình thường dẫn đến recreate** container. Quá trình này có thể gây gián đoạn dù `state` vẫn là `started`.
- **Image tag có thể thay đổi** dù biểu thức YAML không đổi. Cần kiểm soát cách pull và cách nhận diện image để tránh cập nhật không chủ đích.
- Thay đổi port, volume, network, env hoặc image có thể buộc tạo container mới; các option trước đây không còn khai báo có thể không được giữ lại khi recreate.
- Các tham số ép restart/recreate thường khiến lần chạy sau vẫn báo `changed`; chỉ dùng khi thực sự cần.
- **Dữ liệu ghi trong filesystem tạm của container** có thể mất khi recreate/xóa. Dữ liệu cần bền vững phải có chiến lược volume/bind mount, backup và migration riêng.

Không nên dùng `state: absent` trong playbook cập nhật chỉ nhằm “dọn sạch trước khi chạy”; việc xóa container có thể gây downtime, làm mất dữ liệu nếu dùng storage không đúng, hoặc xóa nhầm container theo tên.

### Tách khái niệm “đang chạy” khỏi “khỏe mạnh”

Container `started` chỉ cho biết engine đang chạy container. Nó **không chứng minh** dịch vụ trong container xử lý request thành công, đã kết nối tới database hoặc sẵn sàng nhận traffic.

Quy trình deployment cần thêm health check, xác minh endpoint, logs/metrics, và chiến lược rollout/rollback. Khi dùng load balancer, thường cần kiểm tra sau triển khai trước khi mở traffic.

## 9. Image, network, volume và registry là các tài nguyên riêng

Một ứng dụng container thường cần nhiều loại tài nguyên:

| Tài nguyên | Docker collection | Podman collection | Điều cần chú ý |
| --- | --- | --- | --- |
| Image | `community.docker.docker_image_pull` | `containers.podman.podman_image` | Tag/digest, kiến trúc CPU, registry và policy pull |
| Container | `community.docker.docker_container` | `containers.podman.podman_container` | Env, command, port, restart, namespace |
| Network | `community.docker.docker_network` | `containers.podman.podman_network` | DNS, network driver, trùng tên và IP |
| Volume | `community.docker.docker_volume` | `containers.podman.podman_volume` | Quyền truy cập, SELinux, backup và cleanup |
| Registry login | `community.docker.docker_login` | `containers.podman.podman_login` | Credential, auth file và `no_log` |

Ví dụ Docker với volume riêng:

```yaml
- name: Tạo Docker volume chứa dữ liệu
  community.docker.docker_volume:
    name: app_data
    state: present

- name: Dùng volume của Docker cho ứng dụng
  community.docker.docker_container:
    name: app_docker
    image: "{{ app_image }}"
    state: started
    volumes:
      - "app_data:/var/lib/app"
```

Ví dụ này chỉ minh họa cách gắn volume, **không bảo đảm `app_image` thực sự ghi dữ liệu vào `/var/lib/app`**. Đường dẫn và quyền phải lấy từ tài liệu ứng dụng. Không trộn một volume Docker với Podman rồi giả định hai engine sẽ có cùng không gian storage.

Trong Podman rootless, volume/bind mount còn chịu ảnh hưởng bởi user mapping, UID/GID và SELinux label. Với hệ điều hành bật SELinux, một bind mount có thể cần cấu hình label theo tài liệu Podman; việc vô hiệu hóa SELinux hoàn toàn không phải cách xử lý thích hợp.

### Registry private và bí mật

Nếu dùng private registry, credential có thể được cung cấp cho module `docker_login` hoặc `podman_login`, lấy từ Ansible Vault hoặc hệ thống quản lý bí mật được cấp quyền. Ví dụ nguyên tắc:

```yaml
- name: Đăng nhập Docker registry nội bộ
  community.docker.docker_login:
    registry_url: registry.example.test
    username: "{{ registry_user }}"
    password: "{{ registry_password }}"
  no_log: true
```

Hai biến phải được cấp qua Vault/secret backend; không ghi mật khẩu thật trong repository. File auth do engine/client tạo ra cũng cần được bảo vệ theo quyền user. `no_log` giúp hạn chế Ansible in giá trị nhạy cảm, nhưng không thay thế việc bảo vệ tiến trình, filesystem, registry và CI artifacts.

## 10. Docker Compose v2 và Podman Quadlet không giống nhau

Nếu ứng dụng có nhiều service, network, volume và thứ tự phụ thuộc, Docker Compose v2 có thể là một cách thuận tiện để quản lý ứng dụng Docker:

```yaml
---
- name: Quản lý một dự án Docker Compose v2
  hosts: docker_hosts
  become: true
  tasks:
    - name: Triển khai dự án Compose đã có trên host
      community.docker.docker_compose_v2:
        project_src: /opt/example-compose
        state: present
```

Ở ví dụ này:

- `/opt/example-compose` là đường dẫn **trên host thực thi module** và đã chứa `compose.yaml`/`docker-compose.yml` hợp lệ; Ansible **không tự chép** file Compose đến đó.
- `community.docker.docker_compose_v2` yêu cầu **Docker CLI** và **Compose v2 CLI plugin** trong môi trường chạy module; nó không dùng cùng cơ chế nội bộ như `docker_container`.
- Module `community.docker.docker_compose` cũ dành cho Compose v1 đã bị loại khỏi các phiên bản `community.docker` hiện đại. Khi bảo trì playbook cũ, kiểm tra đường nâng cấp trước khi thay thế.
- Tính idempotent/diff của Compose v2 có giới hạn vì output của Docker Compose CLI có thể thay đổi giữa các phiên bản; không mặc định rằng `--diff` luôn cho diff đầy đủ.

Podman cung cấp khái niệm **pod** và tích hợp **Quadlet/systemd** để quản lý dịch vụ container khi host khởi động. Collection `containers.podman` có các module như `podman_pod` và `podman_quadlet`. Với một dịch vụ rootless cần chạy dài hạn, nên xem cách tạo Quadlet unit phù hợp với systemd user và cấu hình user lingering, thay vì chỉ đặt một container `state: started` rồi cho rằng tự chạy mãi.

**Không đổi Compose YAML sang Podman bằng cách thay namespace module.** Dù một số công cụ Podman có hỗ trợ tương thích Docker API và Compose trong những cấu hình nhất định, đặc điểm network, volumes, rootless, restart và tính tương thích cần được kiểm tra theo phiên bản cụ thể.

## 11. Rootful, rootless và ranh giới quyền

### Docker socket và daemon

Thao tác với Docker socket của hệ thống có khả năng cấp quyền cao trên host. Thành viên nhóm `docker` thường có khả năng tương đương root trong nhiều trường hợp, nên **không coi việc thêm user vào nhóm docker là một biện pháp giảm đặc quyền**. Chỉ những tài khoản/CI runner được phép mới có quyền tới socket/API.

Nếu dùng Docker API qua TCP, phải bảo vệ transport, xác thực và giới hạn mạng; không mở daemon API không được bảo vệ ra mạng nội bộ hoặc Internet.

### Podman rootless

Rootless thường giúp tách quyền của container khỏi root trên host, nhưng vẫn cần:

- User namespace/subuid/subgid được cấu hình hợp lệ.
- Phân quyền trên host path khi bind mount; mapping UID/GID có thể khác giữa host và container.
- Đúng đường dẫn storage và phiên user. `sudo podman` sẽ quản lý container rootful, không tự hiển thị container rootless.
- Kiểm tra cổng thấp, firewall và các hạn chế kernel/distro. Ví dụ dùng cổng 8081 để tránh phụ thuộc vào quyền bind cổng đặc quyền.
- Xem xét Quadlet/user systemd, lingering và điều kiện tồn tại dịch vụ sau reboot.

Không nên đặt `privileged: true` hoặc nới lỏng profile an ninh chỉ để bỏ qua lỗi permission. Với Docker và Podman, container runtime là một phần quan trọng của ranh giới bảo mật host.

## 12. Kiểm tra thay đổi trước khi rollout

Trước khi triển khai thật, dùng các lớp kiểm tra:

1. **Xác định runtime:** `ansible --version`, `ansible-galaxy collection list`, kiểm tra binary engine trên host và requirement module.
2. **Kiểm tra inventory:** `ansible-inventory --graph` và `--list-hosts` để tránh nhầm nhóm Docker/Podman hoặc staging/production.
3. **Cú pháp/chất lượng:** `ansible-playbook --syntax-check`, `ansible-lint` nếu có, xác minh FQCN và các option thực tế.
4. **Mô phỏng:** chạy `--check` và có thể `--diff` nếu module hỗ trợ, hiểu giới hạn của kết quả; một số hành động như pull image hoặc dựng network có thể không được dự đoán chính xác.
5. **Thử một host:** sử dụng `--limit` và image/service thử nghiệm, kiểm tra HTTP/health check trên managed host.
6. **Rollout:** triển khai theo từng nhóm, đo health/metrics, chuẩn bị khôi phục image và cấu hình nếu có lỗi.

Ví dụ:

```bash
ansible-inventory -i inventories/lab/hosts.yml --graph

ansible-playbook -i inventories/lab/hosts.yml \
  playbooks/docker-web.yml --list-hosts

ansible-playbook -i inventories/lab/hosts.yml \
  playbooks/docker-web.yml --syntax-check

ansible-playbook -i inventories/lab/hosts.yml \
  playbooks/docker-web.yml --check --diff --limit docker_hosts

ansible-playbook -i inventories/lab/hosts.yml \
  playbooks/podman-web.yml --syntax-check
```

**Giới hạn check mode:**

- Mức hỗ trợ `check_mode` và `diff_mode` khác nhau theo **từng module và version collection**. `docker_container` hỗ trợ mô phỏng thay đổi và có thể cung cấp diff; không suy ra `podman_container` hoặc `docker_compose_v2` giống hệt.
- Khi check mode không thật sự tải image hoặc tạo network, các task phụ thuộc vào trạng thái chưa tạo có thể thất bại hoặc cho dự đoán thiếu.
- Task đặt `check_mode: false` có thể chạy tác động thật dù playbook được gọi với `--check`; cần đọc playbook trước khi chạy trên host quan trọng.
- Thay đổi image/config có thể làm recreate container. Việc `--check` dự đoán `changed` không bảo đảm không có downtime hoặc mất dữ liệu khi chạy thật.
- `--diff` hoặc log container có thể chứa secrets, URL registry riêng hay cấu hình nhạy cảm; hạn chế log và dùng `no_log: true` hoặc `diff: false` ở task phù hợp.

Khi xây dựng pipeline, cần ghi nhận kết quả trên **đúng phiên bản Docker/Podman, Ansible và collection**, vì một hành vi thay đổi trong engine hoặc module có thể ảnh hưởng tới quá trình quản lý trạng thái.

## 13. Tổ chức roles, biến và CI/CD cho nhiều máy

Khi project lớn hơn, nên tách logic theo engine ở trong roles riêng:

```text
roles/
├── docker_web/
│   ├── defaults/main.yml
│   └── tasks/main.yml
└── podman_web/
    ├── defaults/main.yml
    └── tasks/main.yml
```

Các role có thể dùng biến chung ở mức ứng dụng như `web_image` và `web_host_port`, nhưng logic gọi module nên giữ rõ ràng theo Docker hoặc Podman. Khi ứng dụng có secret, lưu trong file được Ansible Vault mã hóa hoặc secret manager; role chỉ dùng tên biến, không chứa mật khẩu thật.

Một pipeline hợp lý:

```mermaid
flowchart LR
    A["PR đổi image/config"] --> B["Lint + syntax"]
    B --> C["Check mode và thử staging"]
    C --> D["Review + phê duyệt"]
    D --> E["Deploy theo inventory + limit"]
    E --> F["Health check và monitoring"]
    F --> G["Báo cáo version và kết quả"]
```

Trong PR, reviewer cần xác minh **image/tag/digest**, registry, thay đổi port, bind mount/volume, user chạy container, khả năng recreate, network reachability, secrets và sự khác nhau giữa staging/production. Thay một dòng `image: ...` vẫn có thể thay đổi toàn bộ binary, filesystem và hành vi ứng dụng bên trong container.

Khi xảy ra sự cố, **Git revert chỉ đưa mã nguồn về một phiên bản mong muốn**; cần triển khai lại image/config tương thích, khôi phục dữ liệu nếu cần và xác minh health/metrics. Không coi rollback image là rollback dữ liệu database.

## 14. Xử lý lỗi thường gặp

| Triệu chứng | Nơi kiểm tra đầu tiên | Hướng xử lý |
| --- | --- | --- |
| `couldn't resolve module/action 'community.docker.docker_container'` | Control node, collection search path | Cài và xác minh `community.docker` bằng `ansible-galaxy collection list`/`ansible-doc` |
| `couldn't resolve module/action 'containers.podman.podman_container'` | Control node | Cài `containers.podman`, xác minh collection version và FQCN |
| Docker daemon không truy cập được | Docker host | Kiểm tra engine, socket/API, quyền user, endpoint `docker_host` |
| Docker module gặp lỗi Python dependencies | Host thực thi module | Kiểm tra Python interpreter và mục *Requirements* của module/version, không tự giả định luôn cần Docker SDK |
| `podman: command not found` | Podman managed host | Cài Podman, kiểm tra `PATH` và user chạy task |
| Podman rootless “không tìm thấy container” | Podman managed host/user | Kiểm tra có đang dùng đúng user hay vô tình `become: true` |
| Container chạy nhưng không mở được cổng từ laptop | Bind address/network | `127.0.0.1:8080:80` chỉ nhận kết nối trên loopback của host; kiểm tra SSH tunnel/proxy hoặc thiết kế publish được phê duyệt |
| Bind mount thất bại với permission denied | Host filesystem, SELinux, namespace | Kiểm tra UID/GID, owner, label và chính sách; tránh vô hiệu bảo mật |
| Playbook luôn báo `changed` | Module/config/image | Xem image tag, tham số recreate/restart, idempotence và version collection |
| Thay image khiến mất dữ liệu hoặc gián đoạn | Vòng đời container và storage | Rà soát recreate, persistent volume, backup, migration và kế hoạch rollout |
| Podman container biến mất sau reboot | systemd/user session | Kiểm tra Quadlet/systemd, lingering và chính sách khởi động phù hợp |
| CI chạy được syntax nhưng deploy lỗi | Managed host/credential/runtime | Syntax không kiểm tra hết engine socket, quyền, registry, network và image |

### Cách chẩn đoán theo lớp

1. **Không tìm được module:** giải quyết collection/FQCN trên controller trước.
2. **Module đã tải nhưng không tìm được engine:** giải quyết Docker socket hoặc Podman binary và user ở host thực thi.
3. **Engine có nhưng registry/image lỗi:** kiểm tra tên image, DNS, TLS, credentials, CPU architecture và registry policy.
4. **Container được tạo nhưng ứng dụng lỗi:** kiểm tra log/health, env, file mounts, cổng và network.
5. **Chạy lại gây thay đổi:** phân tích container config, tag/digest, recreate policy và image cache.

Không cần tăng `-vvvv` rồi dán toàn bộ output vào issue công khai: log chi tiết có thể mang credential, đường dẫn nội bộ hoặc dữ liệu nhạy cảm.

## 15. Bài thực hành có kiểm soát

Giả sử một lab có:

- Một máy Linux `docker-lab.example.test` đã cài Docker Engine.
- Một máy Linux `podman-lab.example.test` đã cài Podman và rootless được thiết lập cho user `podman_runner`.
- Control node có `ansible-core`, `community.docker` và `containers.podman`.

**Nhiệm vụ:**

1. Tạo inventory tách `docker_hosts` và `podman_hosts`. Không dùng hostname ví dụ nếu chưa có máy thật.
2. Dùng `ansible-doc` xác nhận `docker_container` hỗ trợ `published_ports` và `podman_container` hỗ trợ `publish`.
3. Chạy `--syntax-check` cho hai playbook và xem `--list-hosts`.
4. Khi đã được cấp quyền trên lab, chạy Docker playbook trên đúng Docker host, Podman playbook trên đúng Podman host.
5. Kiểm tra container bằng `docker ps` hoặc `podman ps` **tại managed host với đúng user**; thử HTTP endpoint qua loopback của host đó.
6. Chạy lại playbook **không đổi cấu hình**; quan sát kết quả `changed`/`ok` và giải thích nếu vẫn có thay đổi.
7. Thử sửa `web_host_port` trên lab rồi dự đoán liệu container có thể bị recreate không. Thảo luận health check, downtime và cách quay lại.
8. Viết một PR giả định đổi image/tag, nêu rõ source image, tác động tới security, rollback và kế hoạch kiểm tra.

### Tiêu chí đạt

Một bài thực hành đạt yêu cầu khi người học xác định đúng **engine/collection**, làm rõ nơi thực thi module và container, không đưa mật khẩu vào inventory rõ, phân biệt runtime rootless, có kiểm chứng sức khỏe ứng dụng và biết giới hạn của check mode.

### Câu hỏi tự kiểm tra

**Câu 1.** Một máy cài Podman nhưng playbook dùng `community.docker.docker_container`. Có chắc chạy được không?

**Đáp án:** Không. Module Docker thường giao tiếp với Docker API/daemon. Một số cấu hình Podman có API tương thích Docker nhưng không thể coi tương thích là mặc định; hãy dùng `containers.podman.podman_container` cho Podman và kiểm tra môi trường thực tế.

**Câu 2.** Đã cài `community.docker` trên controller nhưng Docker host báo không truy cập được daemon. Thiếu gì?

**Đáp án:** Collection không tự cài/chạy daemon và không cấp quyền socket. Cần kiểm tra engine trên host, socket/endpoint, Python requirements và quyền tài khoản chạy module.

**Câu 3.** Với Podman rootless, thay `become: false` thành `become: true` có phải chỉ là thay quyền để “chạy chắc hơn”?

**Đáp án:** Không. Nó có thể chuyển container sang ngữ cảnh rootful, khác storage, danh tính, quyền và runtime; cần chọn theo thiết kế bảo mật.

**Câu 4.** Vì sao container `state: started` chưa đủ để nói ứng dụng đã sẵn sàng?

**Đáp án:** Vì đó là trạng thái tiến trình/container, chưa xác nhận dịch vụ đã khởi động xong hoặc trả lời request. Cần health check và kiểm tra ứng dụng.

**Câu 5.** Một module Docker báo thiếu `docker` Python SDK, trong khi tài liệu `community.docker.docker_container` hiện hành không yêu cầu SDK. Nên làm gì?

**Đáp án:** Kiểm tra chính xác module, collection version, Python interpreter và trang Requirements. Có thể bạn đang dùng module khác hoặc phiên bản cũ; không cài dependency một cách suy đoán.

**Câu 6.** Đổi image nhưng container bị recreate và dữ liệu trong container biến mất. Git revert có tự phục hồi dữ liệu không?

**Đáp án:** Không. Cần volume/storage và backup theo thiết kế; hoàn nguyên manifest chỉ thay lại trạng thái mong muốn, còn dữ liệu phải có cách phục hồi riêng.

## 16. Checklist trước khi vận hành container bằng Ansible

- [ ] Đã phân biệt Docker Engine và Podman trên từng managed host.
- [ ] Đã cài đúng `community.docker` hoặc `containers.podman` trên controller và xác minh bằng `ansible-doc`.
- [ ] Đã đối chiếu version `ansible-core`, collection, Python, Docker/Podman và plugin cần thiết.
- [ ] Đã xác định nơi module thực thi, nơi engine chạy, socket/API hoặc binary liên quan.
- [ ] Đã tổ chức inventory/variables tách đúng host, môi trường và quyền truy cập.
- [ ] Đã quyết định rootful/rootless, đúng account, filesystem ownership và SELinux khi cần.
- [ ] Đã chọn image có nguồn tin cậy, quản lý tag/digest, registry auth và secrets an toàn.
- [ ] Đã xem port mapping và network isolation, hạn chế mở cổng không cần thiết.
- [ ] Đã xem vòng đời, recreate, restart, volume bền vững và backup dữ liệu.
- [ ] Đã chạy lint/syntax/inventory, check mode nếu hỗ trợ và thử nghiệm trên lab.
- [ ] Đã chuẩn bị health check, monitoring, rollout từng phần và kế hoạch rollback.
- [ ] Đã lưu thay đổi qua Git/PR, khóa phiên bản dependencies và kiểm soát CI artifacts.

## Ghi nhớ

- **Docker → `community.docker`; Podman → `containers.podman`.** Collection không thay thế việc cài container engine.
- **FQCN/module có ý nghĩa riêng.** `docker_container` và `podman_container` cùng quản lý container nhưng không có bộ tham số và cách truy cập engine hoàn toàn giống nhau.
- **Module chạy ở đâu thì requirements của module phải có ở đó.** Trong mẫu SSH của bài, đó là managed host; container cũng chạy trên host chứa Docker/Podman.
- **Podman rootless phụ thuộc đúng user**, storage và runtime; đổi `become` có thể đổi hẳn tập container đang quản lý.
- **State started không bằng ứng dụng khỏe mạnh**, và container recreate có thể gây downtime/mất dữ liệu nếu thiếu persistent storage.
- **Quản lý production cần pin phiên bản, secrets, health checks và thử nghiệm**. `--check` là công cụ hỗ trợ dự đoán, không thay thế xác minh runtime.

### Tài liệu tham khảo

- [Ansible — community.docker collection](https://docs.ansible.com/projects/ansible/latest/collections/community/docker/index.html): danh sách modules và plugins cho Docker.
- [Ansible — community.docker.docker_container](https://docs.ansible.com/projects/ansible/latest/collections/community/docker/docker_container_module.html): vòng đời container, API, requirements, port mapping, check/diff và recreate.
- [Ansible — community.docker.docker_compose_v2](https://docs.ansible.com/projects/ansible/latest/collections/community/docker/docker_compose_v2_module.html): Docker Compose v2 CLI plugin và yêu cầu tương thích.
- [Ansible — containers.podman collection](https://docs.ansible.com/projects/ansible/latest/collections/containers/podman/): modules Podman, image, network, volume, pod và Quadlet.
- [Ansible — containers.podman.podman_container](https://docs.ansible.com/projects/ansible/latest/collections/containers/podman/podman_container_module.html): container state, `publish`, rootless và các tham số.
- [Ansible — Installing collections](https://docs.ansible.com/projects/ansible/latest/collections_guide/collections_installing.html): requirements và quản lý phiên bản collections.
- [Docker Documentation — Docker Engine](https://docs.docker.com/engine/): daemon, Docker API, security và containers.
- [Podman Documentation](https://docs.podman.io/): rootless, pods, Quadlet và systemd.
