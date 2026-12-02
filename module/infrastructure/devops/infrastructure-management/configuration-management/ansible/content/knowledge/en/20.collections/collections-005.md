# Khai báo `requirements.yml` và ghim phiên bản phụ thuộc trong Ansible Collections

Trong Ansible, một **collection** là gói nội dung có tên dạng `namespace.collection`, có thể chứa modules, plugins, roles và playbooks. Khi playbook dựa vào nội dung bên ngoài `ansible-core`, việc chạy được trên máy phát triển chưa có nghĩa là sẽ chạy giống hệt trong CI hoặc production. Mỗi máy điều khiển (*control node*) có thể đang cài những phiên bản collection khác nhau.

Tệp **`requirements.yml`** giúp khai báo những collection (và, nếu cần, role độc lập) mà dự án cần cài đặt. Kết hợp tệp này với chiến lược **ghim phiên bản** (*version pinning*) là cách cơ bản để triển khai cấu hình hạ tầng nhất quán qua inventory, playbook và nhiều máy. Đây là nội dung của chương **Collections** trong module `DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE`: học Ansible từ kết nối, module, biến Jinja2 và roles đến quản lý phụ thuộc, Vault và kiểm tra thay đổi trước khi triển khai.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Viết `requirements.yml` đúng cấu trúc cho nhiều collection.
- Phân biệt không ghi phiên bản, giới hạn khoảng phiên bản và ghim chính xác phiên bản.
- Cài đặt, liệt kê và kiểm tra collection bằng `ansible-galaxy`.
- Quản lý vị trí cài collection để môi trường phát triển và CI sử dụng đúng phiên bản.
- Phân biệt collection, role độc lập, `ansible-core` và thư viện Python của môi trường chạy.
- Nhận biết giới hạn của việc ghim phụ thuộc trực tiếp và cách kiểm soát phụ thuộc gián tiếp.
- Xây dựng quy trình nâng cấp có kiểm thử, thay vì để mỗi lần chạy tự chọn phiên bản mới.

## 2. Vì sao cần `requirements.yml`?

Giả sử playbook dùng module `ansible.posix.sysctl` để cấu hình một tham số kernel trên máy Linux:

~~~yaml
---
- name: Cấu hình máy Linux
  hosts: linux_servers
  become: true
  tasks:
    - name: Thiết lập vm.swappiness
      ansible.posix.sysctl:
        name: vm.swappiness
        value: "10"
        state: present
        reload: true
~~~

Module `ansible.posix.sysctl` thuộc collection `ansible.posix`. Chỉ cài `ansible-core` không bảo đảm collection này đã có sẵn; gói cộng đồng `ansible` có thể kèm một tập collection, nhưng thành phần và phiên bản có thể khác nhau theo bản phát hành.

Nếu máy A có `ansible.posix` phiên bản 1.x còn máy B có 2.x, module hoặc cách xử lý tham số có thể khác nhau. Khi dự án khai báo phụ thuộc, người khác có thể chuẩn bị môi trường theo một danh sách thống nhất:

~~~text
Dự án Ansible
  ├── requirements.yml (cần collection gì, phiên bản nào)
  ├── ansible.cfg      (tìm collection ở đâu)
  ├── inventory.ini    (quản lý máy nào)
  └── site.yml         (làm gì trên các máy)
             |
             v
ansible-galaxy collection install -r requirements.yml
             |
             v
Các collection được cài trên control node
             |
             v
ansible-playbook -i inventory.ini site.yml
~~~

`requirements.yml` là **danh sách yêu cầu cài đặt** mà `ansible-galaxy` đọc. Nó không phải playbook và không tự cài gì khi gọi `ansible-playbook`: bước cài đặt vẫn phải được thực hiện trong quá trình chuẩn bị máy hoặc pipeline.

## 3. Cú pháp cơ bản của `requirements.yml`

Với collection, cấu trúc tối thiểu là một khóa cấp cao `collections` chứa danh sách tên gói:

~~~yaml
---
collections:
  - ansible.posix
  - community.general
~~~

Đây là cấu trúc hợp lệ, nhưng **không ghim phiên bản**. Khi cần xác định phiên bản, dùng dạng đối tượng:

~~~yaml
---
collections:
  - name: ansible.posix
    version: "==1.5.4"
  - name: community.general
    version: "==8.5.0"
~~~

Hai số phiên bản trên là **ví dụ phát hành đã tồn tại**, dùng để minh họa cú pháp ghim. Chúng không phải khuyến nghị dùng phiên bản hiện hành cho production; phải kiểm tra tương thích với `ansible-core` và môi trường trước khi chọn.

Các thuộc tính chính trong từng phần tử `collections`:

| Trường | Ý nghĩa | Ví dụ |
|---|---|---|
| `name` | Tên collection đầy đủ `namespace.collection` hoặc đường dẫn/URI cho nguồn đặc biệt | `ansible.posix` |
| `version` | Phiên bản chính xác hoặc ràng buộc phiên bản; mặc định cho Galaxy là mới nhất phù hợp | `"==1.5.4"` |
| `source` | Máy chủ Galaxy/Automation Hub cung cấp collection | `https://galaxy.ansible.com` |
| `type` | Loại nguồn như `galaxy`, `git`, `file`, `url`, `dir`, `subdirs` | `galaxy` |
| `signatures` | URI chữ ký bổ sung để kiểm tra collection phân phối qua Galaxy server | Danh sách URI |

Ví dụ chỉ định rõ nơi tải:

~~~yaml
---
collections:
  - name: ansible.posix
    version: "==1.5.4"
    type: galaxy
    source: https://galaxy.ansible.com
~~~

Thông thường chỉ cần `name` và `version`; không bắt buộc khai báo `source` nếu hệ thống dùng Galaxy mặc định hoặc đã có máy chủ riêng trong cấu hình. Khi dùng Automation Hub nội bộ, cấu hình máy chủ và thông tin xác thực ở nơi thích hợp; tránh nhúng token hoặc mật khẩu vào tệp commit lên Git.

### Phân biệt với một số tệp dễ nhầm

| Tệp | Quản lý nội dung gì? |
|---|---|
| `requirements.yml` | Collections và roles độc lập được `ansible-galaxy` cài đặt |
| `requirements.txt` / `pyproject.toml` | Thư viện Python trên control node hoặc trong execution environment |
| `galaxy.yml` | Metadata của **một collection do bạn phát hành**, trong đó có thể khai báo phụ thuộc collection |
| `meta/main.yml` của role | Metadata, tùy chọn role dependencies của **một role** |
| `ansible.cfg` | Cấu hình cách Ansible chạy, tìm plugin và truy cập Galaxy |

Không thể dùng riêng `requirements.yml` để ghim phiên bản Python, `ansible-core` hoặc các thư viện hệ điều hành như `rsync`. Những phần đó cần cơ chế quản lý môi trường riêng.

## 4. Ba chiến lược ghim phiên bản

### 4.1. Không ghim: luôn mở khả năng nhận bản mới

~~~yaml
collections:
  - name: ansible.posix
~~~

Không có `version` tương đương yêu cầu `*`. Khi cài trong môi trường mới, công cụ có thể chọn phiên bản mới nhất phù hợp được công bố. Đây là lựa chọn thuận tiện cho thử nghiệm ngắn, nhưng thay đổi không kiểm soát có thể khiến pipeline của hai thời điểm khác nhau cài các phiên bản khác nhau.

### 4.2. Ghim theo khoảng phiên bản: cân bằng cập nhật và giới hạn tương thích

~~~yaml
collections:
  - name: ansible.posix
    version: ">=1.5.0,<2.0.0"
~~~

Lệnh cài đặt sẽ chọn **phiên bản mới nhất thỏa tất cả điều kiện** trong khoảng. Cách này hữu ích nếu dự án chấp nhận các bản cập nhật trong dòng 1.x, nhưng vẫn có rủi ro thay đổi hành vi giữa các lần cài đặt.

Các toán tử được hỗ trợ cho collection lấy từ Galaxy:

| Toán tử | Ví dụ | Ý nghĩa |
|---|---|---|
| `==` | `"==1.5.4"` | Chính xác phiên bản |
| `>=` | `">=1.5.0"` | Từ phiên bản này trở lên |
| `>` | `">1.5.0"` | Lớn hơn phiên bản |
| `<=` | `"<=1.6.0"` | Không vượt quá phiên bản |
| `<` | `"<2.0.0"` | Nhỏ hơn phiên bản |
| `!=` | `"!=1.5.2"` | Loại trừ phiên bản |
| `*` | `"*"` | Cho phép phiên bản mới nhất |

Có thể kết hợp bằng dấu phẩy:

~~~yaml
collections:
  - name: ansible.posix
    version: ">=1.5.0,!=1.5.2,<2.0.0"
~~~

**Luôn đặt biểu thức phiên bản trong dấu nháy** để YAML và shell không diễn giải nhầm các ký tự như `>`, `<` hoặc dấu phẩy. Ansible mặc định bỏ qua phiên bản *pre-release* khi giải quyết ràng buộc; nếu chủ ý dùng bản như `2.0.0-beta.1`, hãy yêu cầu chính xác bằng `"==2.0.0-beta.1"`.

### 4.3. Ghim chính xác: ổn định hơn cho CI và production

~~~yaml
collections:
  - name: ansible.posix
    version: "==1.5.4"
  - name: community.general
    version: "==8.5.0"
~~~

Khi dựng môi trường mới, các phụ thuộc **trực tiếp** ở trên được yêu cầu đúng phiên bản chỉ định. Điều này giúp thay đổi dependency trở thành một commit có thể code review.

Lưu ý quan trọng: **ghim các collection trực tiếp không đồng nghĩa toàn bộ môi trường đã được khóa tuyệt đối**. Một collection có thể khai báo collection phụ thuộc khác bằng khoảng phiên bản; nếu phiên bản phụ thuộc gián tiếp được giải quyết khác nhau, kết quả dựng môi trường vẫn có thể thay đổi. `ansible-core`, Python, hệ điều hành và thư viện ngoài cũng cần được kiểm soát.

### Nên chọn kiểu nào?

| Tình huống | Cách tiếp cận đề xuất | Đổi lại |
|---|---|---|
| Lab thử nghiệm | Không ghim hoặc khoảng rộng | Dễ dùng phiên bản mới, khó tái hiện lỗi |
| Dự án phát triển được kiểm thử liên tục | Khoảng phiên bản có giới hạn và CI tương thích | Vẫn có thể nhận bản mới khi cài lại |
| Triển khai production, môi trường kiểm toán, CI cần tái lập | Ghim chính xác các phiên bản đã được xác nhận | Cần chủ động nâng cấp định kỳ |
| Môi trường hoàn toàn offline | Ghim phiên bản + lưu trữ artifact và phụ thuộc cần thiết | Tốn công quản lý artifact |

Với hệ thống cần vận hành nhiều máy nhất quán, một quy trình thực tế là **thử nghiệm phiên bản mới ở staging**, sau đó cập nhật các bản ghim chính xác trong pull request và chạy kiểm tra trước khi phát hành.

## 5. Cài collection từ `requirements.yml`

Giả sử bạn đang đứng ở thư mục dự án chứa `requirements.yml`:

~~~bash
# Kiểm tra phiên bản Ansible hiện có trên máy điều khiển
ansible --version

# Cài các collection theo tệp requirements.yml
ansible-galaxy collection install -r requirements.yml

# Liệt kê các collection và phiên bản đã cài
ansible-galaxy collection list

# Đọc tài liệu của module thuộc collection cụ thể
ansible-doc -t module ansible.posix.sysctl
~~~

Theo mặc định, Ansible cài collection vào đường dẫn nằm trong cấu hình tìm collection, thường là `~/.ansible/collections/ansible_collections/`. Danh sách `ansible-galaxy collection list` có thể hiển thị **nhiều vị trí cài**. Hãy xem đường dẫn và phiên bản mà playbook thực sự tìm thấy, nhất là khi máy đã cài Ansible từ trước.

Nếu dùng phiên bản chính xác và collection tương ứng đã được cài, công cụ có thể bỏ qua việc cài lại. Tránh dùng `--upgrade` hoặc `--force` theo thói quen trong pipeline ổn định vì chúng thay đổi hành vi cài đặt; trước hết hãy kiểm soát phiên bản trong tệp yêu cầu và dựng môi trường sạch khi cần kiểm tra tính tái lập.

### Cài vào thư mục riêng của dự án

Cài collection cạnh playbook giúp giảm ảnh hưởng từ các collection cài toàn cục:

~~~bash
# Chạy tại thư mục gốc dự án
ansible-galaxy collection install -r requirements.yml -p ./collections

# Kiểm tra phiên bản ở đúng đường dẫn dự án
ansible-galaxy collection list -p ./collections
~~~

Tùy chọn `-p ./collections` xác định **thư mục cha**, công cụ sẽ tạo `ansible_collections` bên trong. Cấu trúc dự kiến:

~~~text
infra-ansible/
├── ansible.cfg
├── inventory.ini
├── requirements.yml
├── site.yml
└── collections/
    └── ansible_collections/
        ├── ansible/
        │   └── posix/
        └── community/
            └── general/
~~~

Để nhất quán vị trí tải và vị trí Ansible tìm plugin, có thể khai báo trong `ansible.cfg` của dự án:

~~~ini
[defaults]
collections_path = ./collections
~~~

Giá trị `collections_path` trỏ đến **thư mục cha** của `ansible_collections`, không phải trực tiếp đến `.../ansible_collections`. Hãy chạy các lệnh trong ngữ cảnh nạp đúng `ansible.cfg` và dùng `ansible-config dump --only-changed` để kiểm tra cấu hình có hiệu lực. Nếu không khai báo đường dẫn phù hợp, có thể cài thành công mà playbook vẫn không tìm được module.

**Có cần commit thư mục `collections/ansible_collections`?** Thông thường nhóm làm việc commit `requirements.yml` và `ansible.cfg`; bước build/CI tải artifact từ nguồn được quản lý. Trong môi trường offline hoặc có yêu cầu kiểm toán, có thể lưu artifact ở kho riêng với checksum/nguồn tải được ghi nhận. Không bắt buộc commit toàn bộ mã phụ thuộc vào repository dự án.

## 6. Dùng collection đã cài trong playbook

Ưu tiên gọi module bằng **Fully Qualified Collection Name (FQCN)** để thấy rõ xuất xứ và hạn chế nhập nhằng tên:

~~~yaml
---
- name: Quản lý thiết lập kernel trên Linux
  hosts: linux_servers
  become: true
  tasks:
    - name: Điều chỉnh khả năng swap
      ansible.posix.sysctl:
        name: vm.swappiness
        value: "10"
        state: present
        reload: true
~~~

Trong đó:

- `ansible.posix` là collection được khai báo trong `requirements.yml`.
- `sysctl` là tên module.
- `name`, `value` và `state` là tham số của module, **không phải** mục quản lý phiên bản.

Bằng cách dùng FQCN, người đọc có thể tra chính xác module qua `ansible-doc ansible.posix.sysctl`. Lệnh này dùng để kiểm tra môi trường cài đặt trước khi chạy tasks; bản thân việc đọc tài liệu không thay đổi máy đích.

## 7. Quản lý cả roles và collections trong một tệp

Ngoài `collections:`, tệp yêu cầu có thể chứa `roles:` dành cho role độc lập được cài theo cơ chế Ansible Galaxy cũ:

~~~yaml
---
roles:
  - name: geerlingguy.java
    version: "1.9.6"

collections:
  - name: ansible.posix
    version: "==1.5.4"
  - name: community.general
    version: "==8.5.0"
~~~

Phân biệt ba lệnh:

~~~bash
# Cài cả role độc lập và collection trong tệp trên
ansible-galaxy install -r requirements.yml

# Chỉ xử lý phần collections
ansible-galaxy collection install -r requirements.yml

# Chỉ xử lý phần roles
ansible-galaxy role install -r requirements.yml
~~~

**Lưu ý:** Ràng buộc **khoảng phiên bản** của collection không áp dụng như vậy cho role độc lập. Với role, hãy chỉ định đúng phiên bản/tag mong muốn (ví dụ `"1.9.6"`). Ansible cũng có giới hạn khi cài **cả role và collection trong cùng lệnh kèm đường dẫn cài tùy chỉnh**: có trường hợp các collection bị bỏ qua. Nếu cần tùy chỉnh đường dẫn, nên chạy các lệnh riêng cho `collection install` và `role install`, mỗi lệnh với đường dẫn phù hợp.

Một **role bên trong collection** (ví dụ `vendor.platform.web`) được phân phối cùng collection; không cần thêm nó vào `roles:` để cài riêng. `roles:` ở trên dành cho role Galaxy độc lập.

## 8. Phụ thuộc gián tiếp và mức độ tái lập thật sự

Một collection A có thể khai báo phụ thuộc B trong `galaxy.yml` của chính A. Khi cài A từ Galaxy, `ansible-galaxy` có thể giải quyết và tải B theo các ràng buộc do A cung cấp.

~~~mermaid
flowchart LR
    R["requirements.yml<br/>A == 2.3.0"] --> A["Collection A<br/>2.3.0"]
    A --> B["Collection B<br/>>=1.0.0,<2.0.0"]
    B --> C["Bản được chọn khi cài<br/>có thể thay đổi theo thời điểm"]
~~~

Ngay cả khi A được ghim chính xác, một bản B mới vẫn có thể xuất hiện và thỏa khoảng yêu cầu. Để thực hiện triển khai có tính tái lập cao:

1. **Ghim các phụ thuộc trực tiếp đã kiểm thử** trong `requirements.yml`.
2. **Kiểm tra phụ thuộc gián tiếp**, bổ sung ràng buộc phù hợp cho chúng nếu cần và nếu không xung đột với metadata của các collection khác.
3. **Cố định phiên bản `ansible-core` và Python** của control node/execution environment; kiểm tra `requires_ansible` và tài liệu tương thích của từng collection.
4. **Dùng artifact hoặc execution environment bất biến** cho cùng một đợt phát hành khi cần tái lập chính xác.
5. **Ghi nhận phiên bản thực tế sau khi dựng môi trường** bằng `ansible-galaxy collection list` cùng thông tin build; đối chiếu khi điều tra sự cố.

`requirements.yml` **không phải lockfile chuẩn** lưu đầy đủ cây phụ thuộc kèm checksum của mọi artifact. Đó là lý do chỉ ghim đầu vào trực tiếp chưa giải quyết toàn bộ vấn đề reproducibility.

### Kiểm tra xung đột phiên bản

Ví dụ, A yêu cầu `B>=2.0.0` nhưng dự án ghim `B==1.9.0`. Không có phiên bản B nào cùng lúc thỏa cả hai điều kiện. Hãy giải quyết bằng cách chọn phiên bản A/B tương thích, sau đó kiểm tra trong một môi trường sạch. Không nên cưỡng ép bỏ qua giải quyết phụ thuộc chỉ để cài được, vì lỗi có thể xuất hiện muộn khi chạy playbook.

### Khả năng tương thích với Ansible Core

Collection có thể khai báo yêu cầu về phiên bản Ansible mà nó hỗ trợ. Có thể kiểm tra:

~~~bash
ansible --version
ansible-galaxy collection list
ansible-doc -t module ansible.posix.sysctl
~~~

Việc cài đặt thành công chưa chứng minh mọi module đều tương thích với phiên bản `ansible-core` hiện tại hoặc với hệ điều hành máy đích. Cần kiểm tra metadata/tài liệu của collection và chạy bộ kiểm thử playbook ứng với môi trường thực tế.

## 9. Collection từ Git, tệp đóng gói và nguồn riêng

Khi collection chưa có trên Galaxy hoặc cần một bản sửa nội bộ, có thể chọn nguồn khác.

### Từ Git repository

~~~yaml
---
collections:
  - name: https://github.com/example-org/ansible-collection-platform.git
    type: git
    version: "v1.2.0"
~~~

Ví dụ trên dùng **địa chỉ minh họa** và tham chiếu một Git tag. Khác với `version` của Galaxy, trường `version` với `type: git` là **branch, tag hoặc commit-ish**. Một branch như `main` luôn có thể tiến lên; tag có thể bị sửa nếu quy trình quản lý repository không bảo vệ. Để tái lập tốt hơn, hãy trỏ đến commit hash cụ thể và kiểm soát nguồn.

Đừng nhúng token, mật khẩu vào URL Git trong `requirements.yml`. Dùng SSH key, credential manager hoặc cơ chế xác thực an toàn của nền tảng CI.

### Từ tệp collection đã đóng gói

~~~yaml
---
collections:
  - name: /opt/artifacts/ansible/ansible-posix-1.5.4.tar.gz
    type: file
~~~

Đường dẫn trên chỉ để minh họa và cần thay bằng artifact thực tế. Khi ghi đường dẫn tương đối trong tệp yêu cầu, Ansible diễn giải nó **theo thư mục làm việc khi chạy lệnh**, không tự động theo vị trí của `requirements.yml`. Vì vậy, trong CI nên dùng thư mục làm việc được quy định rõ ràng.

### Từ Galaxy/Automation Hub nội bộ

~~~yaml
---
collections:
  - name: company.platform
    version: "==2.4.1"
    type: galaxy
    source: https://automation-hub.example.org/
~~~

Các tên và URL trên là ví dụ giả định. Trong thực tế, phải cấu hình endpoint và credential của máy chủ Galaxy/Automation Hub, tốt nhất thông qua `ansible.cfg` cùng biến môi trường hoặc secret manager của CI. Chỉ định nguồn đáng tin cậy giúp tránh vô tình lấy nhầm gói cùng tên ở một registry khác.

## 10. Môi trường offline và kiểm tra tính toàn vẹn

Có thể tải trước collection cùng các phụ thuộc để chuyển vào mạng không có truy cập Galaxy:

~~~bash
# Trên máy có kết nối mạng
ansible-galaxy collection download -r requirements.yml -p ./offline-collections
~~~

Lệnh `download` tạo các gói collection và một tệp `requirements.yml` phục vụ cài đặt offline. Sau khi chuyển **cả thư mục** sang máy đích, đứng bên trong thư mục artifact đó:

~~~bash
cd offline-collections
ansible-galaxy collection install -r requirements.yml -p ../collections
~~~

Tệp `requirements.yml` được tạo cho bước offline này khác vai trò với tệp gốc trong Git: nó thường tham chiếu các gói đã tải và các phụ thuộc đã giải quyết. Hãy lưu dấu vết phiên bản, nguồn và checksum theo chính sách của nhóm để bảo đảm đúng artifact được triển khai.

Đối với collection có chữ ký từ máy chủ phân phối, `ansible-galaxy` hỗ trợ xác minh chữ ký (cần keyring và thiết lập tương ứng). Ví dụ chỉ minh họa cách khai báo chữ ký bổ sung:

~~~yaml
---
collections:
  - name: namespace.collection
    version: "==1.0.0"
    signatures:
      - https://example.org/signatures/namespace.collection-1.0.0.asc
~~~

URL là giả định, không thể dùng trực tiếp. Cơ chế này áp dụng với **distribution server** hỗ trợ chữ ký; không áp dụng tương tự cho các gói cài trực tiếp từ Git, thư mục nguồn hay URL/tệp tarball. Không thay kiểm tra nguồn, phiên bản và checksum bằng sự tin tưởng vào tên collection.

## 11. Quy trình đề xuất cho đội DevOps và CI/CD

Một quy trình rõ ràng giúp tránh tình trạng bản cài ở laptop, staging và production trôi sang những phiên bản khác nhau.

~~~mermaid
flowchart TD
    A["Đề xuất nâng phiên bản collection"] --> B["Sửa requirements.yml"]
    B --> C["Dựng control node / execution environment sạch"]
    C --> D["Cài collection và ghi nhận phiên bản"]
    D --> E["Syntax check, lint, kiểm tra tác động"]
    E --> F{"Đạt kiểm thử?"}
    F -- "Không" --> B
    F -- "Có" --> G["Review và phê duyệt thay đổi"]
    G --> H["Promote cùng artifact sang production"]
~~~

Các bước kiểm tra tiêu biểu tại thư mục dự án:

~~~bash
# 1. Dựng thư mục phụ thuộc của dự án từ danh sách đã duyệt
ansible-galaxy collection install -r requirements.yml -p ./collections

# 2. Ghi lại bản cài thực tế
ansible-galaxy collection list -p ./collections

# 3. Kiểm tra khả năng phân giải plugin
ansible-doc -t module ansible.posix.sysctl

# 4. Kiểm tra cú pháp playbook
ansible-playbook -i inventory.ini site.yml --syntax-check

# 5. Xem trước thay đổi trên máy thích hợp
ansible-playbook -i inventory.ini site.yml --check --diff
~~~

`--syntax-check` không cài phụ thuộc, còn `--check --diff` không bảo đảm mô phỏng đầy đủ tất cả module hoặc tác động tương tác giữa nhiều task. Với nội dung bí mật (Vault, token, password, key), chỉ dùng diff ở nơi không làm lộ dữ liệu; cấu hình `no_log` hoặc tắt diff cho các task nhạy cảm.

Trong CI, nên dùng image hoặc execution environment được xác định phiên bản, dựng lại trong môi trường sạch để phát hiện thiếu phụ thuộc, chạy lint/test thích hợp rồi dùng cùng image/artifact đã kiểm thử cho giai đoạn phát hành. Nếu cho phép tự tải lại từ mạng mỗi lần triển khai, cần hiểu rằng registry và phụ thuộc gián tiếp vẫn là nguồn gây khác biệt.

## 12. Các lỗi thường gặp và hướng xử lý

| Hiện tượng | Nguyên nhân thường gặp | Cách khắc phục |
|---|---|---|
| `couldn't resolve module/action` | Collection chưa cài, cài sai đường dẫn, hoặc dùng sai FQCN | Kiểm tra `ansible-galaxy collection list`, `collections_path` và tên module |
| Cài thành công nhưng playbook dùng bản khác | Có nhiều đường dẫn collection, Ansible dùng đường dẫn ưu tiên khác | Kiểm tra `ansible-config dump --only-changed` và cài nhất quán vào vị trí dự án |
| Hai lần dựng CI có bản khác nhau | Không ghi `version` hoặc dùng khoảng phiên bản | Ghim chính xác phiên bản đã kiểm thử và quản lý phụ thuộc gián tiếp |
| Giải quyết phụ thuộc thất bại | Hai yêu cầu phiên bản xung đột | Đối chiếu metadata và chọn tập phiên bản tương thích |
| Module báo không tương thích với `ansible-core` | Collection mới hơn/bắt buộc core khác | Chọn phiên bản tương thích hoặc nâng core qua quy trình kiểm thử |
| Role được cài nhưng collection thì không | Dùng lệnh chỉ cài role, hoặc cài hỗn hợp với custom path | Chạy `collection install` và `role install` riêng |
| Git dependency tự thay đổi | Dùng branch không cố định | Chuyển sang commit cụ thể, kiểm soát nguồn Git |
| Cài bằng `-p` nhưng Ansible không thấy | Cấu hình đường dẫn tìm collection không trùng thư mục cài | Đặt `collections_path` bằng **thư mục cha** của `ansible_collections` |

## 13. Bài thực hành

**Bài 1 — Kiểm tra một requirements file.** Tạo `requirements.yml` có `ansible.posix` ghim `"==1.5.4"` và `community.general` ghim `"==8.5.0"`; cài vào `./collections`, sau đó dùng `ansible-galaxy collection list -p ./collections` ghi lại phiên bản và đường dẫn. Chỉ thực hiện trên máy hoặc môi trường được phép tải collection.

**Bài 2 — So sánh phiên bản chính xác và khoảng phiên bản.** Trong một môi trường thử nghiệm riêng, đổi `ansible.posix` từ `"==1.5.4"` thành `">=1.5.0,<2.0.0"`. Dự đoán tác động trước khi dựng môi trường sạch rồi xem bản được chọn. Vì sao không nên mặc định đưa lựa chọn đó vào pipeline production?

**Bài 3 — Xử lý lỗi không thấy module.** Giả sử `ansible-galaxy collection list -p ./collections` hiển thị `ansible.posix` nhưng `ansible-doc ansible.posix.sysctl` không tìm thấy plugin. Hãy kiểm tra `ansible.cfg`, `collections_path` và thư mục làm việc; giải thích đường dẫn nào Ansible đang dùng.

**Bài 4 — Đánh giá tính tái lập.** Một dự án ghim collection A phiên bản `2.3.0`, nhưng A phụ thuộc B trong khoảng `>=1.0.0,<2.0.0`. Sau ba tháng, B có bản phát hành mới. Hãy chỉ ra những thứ phải kiểm soát thêm nếu đội yêu cầu tái lập đúng một đợt triển khai: collection B, phiên bản `ansible-core`, Python, artifact và môi trường chạy.

### Câu hỏi tự kiểm tra

1. Khác biệt giữa `version: "==1.5.4"` và `version: ">=1.5.0,<2.0.0"` là gì?
2. `ansible-galaxy collection install -r requirements.yml` có cài các role thuộc khóa `roles:` không?
3. Khi dùng `-p ./collections`, collection được đặt bên trong thư mục nào?
4. Vì sao khóa phiên bản trực tiếp chưa phải khóa đầy đủ phụ thuộc?
5. Khi một collection lấy từ Git, `version` nên ghi gì để tái lập tốt hơn tên branch?
6. `requirements.yml` có thay thế `requirements.txt` và việc ghim `ansible-core` không?

**Gợi ý đáp án:** (1) Một phiên bản cụ thể so với phiên bản mới nhất thỏa khoảng; (2) không, lệnh chỉ cài collections; (3) `./collections/ansible_collections/<namespace>/<collection>`; (4) có phụ thuộc gián tiếp và thành phần runtime khác; (5) commit hash cụ thể; (6) không.

## 14. Tóm tắt kiến thức cần nhớ

- `requirements.yml` là hợp đồng khai báo gói Ansible cần cài. Mỗi collection thường có `name` và `version`.
- Ghim bằng `==` giúp kiểm soát thay đổi; ràng buộc khoảng cho phép bản mới được chọn khi cài lại.
- Cài vào thư mục dự án với `ansible-galaxy collection install -r requirements.yml -p ./collections` và cấu hình `collections_path` tương ứng.
- Phân biệt lệnh cài collections và roles, đồng thời dùng FQCN trong playbook để chỉ rõ nguồn module.
- Khả năng tái lập phụ thuộc cả phiên bản `ansible-core`, môi trường Python, phụ thuộc gián tiếp và artifact, không chỉ một tệp YAML.
- Mọi lần nâng cấp cần được ghi nhận, thử nghiệm và chuyển qua các môi trường bằng cùng bộ phụ thuộc đã xác nhận.

## Tài liệu chính thức để đọc thêm

- [Ansible — Installing collections](https://docs.ansible.com/projects/ansible/latest/collections_guide/collections_installing.html): cú pháp `requirements.yml`, cài từ Galaxy/Git/file, ghim phiên bản và đường dẫn.
- [Ansible — Downloading collections](https://docs.ansible.com/projects/ansible/latest/collections_guide/collections_downloading.html): đóng gói collection và phụ thuộc cho môi trường offline.
- [Ansible — Verifying collections](https://docs.ansible.com/projects/ansible/latest/collections_guide/collections_verifying.html): kiểm tra collection đã cài và giới hạn của việc verify.
- [Ansible — Configuration Settings](https://docs.ansible.com/projects/ansible/latest/reference_appendices/config.html): `collections_path`, `ANSIBLE_COLLECTIONS_PATH` và các tùy chọn cấu hình.
