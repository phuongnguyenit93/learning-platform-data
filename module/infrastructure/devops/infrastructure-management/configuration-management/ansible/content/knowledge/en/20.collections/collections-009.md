# Đóng gói, phát hành và quản lý phiên bản collection nội bộ

Trong Ansible, một tổ chức thường có nhiều đội cùng vận hành máy chủ, dịch vụ và môi trường. Khi mỗi đội tự sao chép playbook, role hoặc module vào dự án riêng, các bản sửa lỗi dễ bị phân tán, cách cấu hình thiếu nhất quán và việc truy vết phiên bản đang chạy trở nên khó khăn.

**Collection nội bộ** giúp đóng gói một bộ năng lực Ansible dưới một tên thống nhất, chẳng hạn `acme.platform`, rồi phân phối tới các dự án sử dụng. Cùng một collection có thể chứa **roles, modules, plugins, playbooks, tài liệu và bài kiểm thử**. Đội hạ tầng có thể phát hành phiên bản mới theo quy trình kiểm soát, còn đội sử dụng chủ động chọn phiên bản đã được kiểm thử.

Bài học thuộc chương **Collections**, tập trung vào vòng đời của một collection nội bộ:

```mermaid
flowchart LR
    A["Phát triển và kiểm thử"] --> B["Cập nhật phiên bản"]
    B --> C["Build gói .tar.gz"]
    C --> D["Kiểm thử gói đã build"]
    D --> E["Phát hành lên Hub nội bộ"]
    E --> F["Dự án cài bản được chốt"]
    F --> G["Triển khai và theo dõi"]
    G --> H["Sửa lỗi / phát hành bản tiếp theo"]
    H --> A
```

Sau bài học, bạn có thể tạo metadata hợp lệ, build gói collection, đưa gói vào kho riêng có kiểm soát, quản lý tương thích và dependency, khóa phiên bản ở dự án tiêu thụ, đồng thời lập kế hoạch nâng cấp hoặc quay về bản đã chạy ổn định.

## 1. Collection khác role và playbook như thế nào?

Một **playbook** mô tả quy trình thực thi trên tập host. **Role** tổ chức các tác vụ và tài nguyên liên quan đến một trách nhiệm. **Collection** là đơn vị đóng gói và phân phối, có thể chứa nhiều role và nhiều loại plugin.

| Thành phần | Phạm vi chính | Ví dụ |
| --- | --- | --- |
| Playbook | Điều phối các bước trên inventory | Triển khai web rồi chạy hậu kiểm |
| Role | Đóng gói cấu hình theo nhiệm vụ | Thiết lập Nginx hoặc baseline hệ điều hành |
| Collection | Phân phối nhóm role, plugin và tài liệu cùng phiên bản | `acme.platform` phiên bản `1.3.0` |
| Galaxy / Automation Hub | Kho tiếp nhận và phục vụ gói collection | Kho nội bộ chỉ cho phép nhóm được cấp quyền tải và cài |

Trong playbook, tài nguyên của collection thường được gọi bằng **FQCN** (*Fully Qualified Collection Name*):

- Role: `acme.platform.os_baseline`.
- Module: `acme.platform.validate_config`.
- Module tích hợp sẵn: `ansible.builtin.template`.

Việc dùng FQCN giúp xác định rõ nguồn gốc module/role, nhất là khi có nhiều collection cùng chứa tên plugin tương tự.

**Tình huống sử dụng:** đội hạ tầng phát triển role `os_baseline` và module kiểm tra cấu hình. Thay vì copy mã vào từng dự án, họ phát hành `acme.platform`. Các dự án tự động hóa cấu hình máy chủ Linux có thể cài một bản xác định của collection, sau đó dùng cùng API biến, cùng cách cấu hình và cùng quy trình cập nhật.

## 2. Thiết kế namespace, tên và cấu trúc repository

Tên collection có dạng:

```text
<namespace>.<collection_name>
```

Với ví dụ `acme.platform`:

- `acme`: namespace xác định đơn vị sở hữu trong Hub hoặc Galaxy.
- `platform`: tên collection thể hiện nhóm năng lực cung cấp.
- `acme.platform`: định danh để tìm và cài collection.
- `1.3.0`: phiên bản độc lập của collection, không nhất thiết trùng phiên bản Ansible Core.

Quy ước dễ quản lý là sử dụng tên viết thường, ngắn gọn, có ý nghĩa và nhất quán giữa repository, metadata, pipeline CI và tài liệu tiêu thụ. Khi dùng kho riêng, namespace phải được cấp quyền cho đội phát hành.

Bạn có thể khởi tạo bộ khung bằng công cụ Ansible Galaxy:

```bash
ansible-galaxy collection init acme.platform
```

Lệnh này tạo cấu trúc collection cơ bản. Sau khi bổ sung các phần thực sự cần, một repository có thể có dạng:

```text
acme/
└── platform/
    ├── galaxy.yml
    ├── README.md
    ├── CHANGELOG.md
    ├── meta/
    │   └── runtime.yml
    ├── roles/
    │   └── os_baseline/
    │       ├── defaults/
    │       │   └── main.yml
    │       └── tasks/
    │           └── main.yml
    ├── plugins/
    │   └── modules/
    ├── docs/
    └── tests/
```

**Thư mục gốc collection** là nơi chứa `galaxy.yml`. Khi build, hãy chỉ đến thư mục gốc đó. `plugins/modules` chứa module tùy chỉnh nếu collection cần; một collection chỉ có role vẫn hợp lệ. `README.md` được dùng trong metadata để người tiêu thụ biết cách cài và sử dụng.

Các thư mục `tests`, `docs` và `CHANGELOG.md` phục vụ việc kiểm tra và theo dõi thay đổi. Không bắt buộc phải triển khai module tùy chỉnh chỉ để sử dụng collection: có thể bắt đầu bằng một hoặc vài role đã có giá trị tái sử dụng.

## 3. Khai báo metadata với `galaxy.yml`

`galaxy.yml` là metadata chính để công cụ build biết **tên, phiên bản, thông tin phát hành và các phụ thuộc collection**.

Ví dụ `acme/platform/galaxy.yml`:

```yaml
---
namespace: acme
name: platform
version: 1.3.0

readme: README.md
authors:
  - Infrastructure Team
description: Các role và plugin chuẩn hóa cấu hình hạ tầng nội bộ
license:
  - MIT
tags:
  - infrastructure
  - automation
  - devops

dependencies: {}

build_ignore:
  - .git
  - .github
  - .venv
  - dist
```

**Giải thích các trường quan trọng:**

| Trường | Tác dụng | Lưu ý |
| --- | --- | --- |
| `namespace`, `name` | Tạo định danh `acme.platform` | Phải khớp định danh được đăng ký/quản lý trong Hub |
| `version` | Xác định phiên bản gói phát hành | Mỗi lần phát hành nên dùng phiên bản mới |
| `readme` | Trỏ tới tệp hướng dẫn người dùng | Tệp phải tồn tại trong dự án |
| `authors`, `description`, `tags` | Giúp tìm, nhận diện và quản trị gói | Dùng thông tin thật của tổ chức |
| `license` | Khai báo giấy phép của nội dung | Ví dụ dùng `MIT` để minh họa; thay bằng giấy phép được tổ chức cho phép |
| `dependencies` | Khai báo collection khác mà gói phụ thuộc | Dùng ràng buộc phiên bản tương thích |
| `build_ignore` | Loại đường dẫn không cần đưa vào gói | Tránh đưa file tạm, repo Git hoặc dữ liệu nội bộ không dùng khi chạy |

Tệp này là metadata của **collection**. Không nhầm `dependencies` trong `galaxy.yml` với `dependencies` trong `roles/<role>/meta/main.yml`:

- `galaxy.yml.dependencies` chỉ ra **collection khác** cần có khi tiêu thụ gói.
- `roles/<role>/meta/main.yml.dependencies` chỉ ra **role phải được thực thi trước role hiện tại**.

Collection và role giải quyết hai tầng phụ thuộc khác nhau: phân phối thành phần và thứ tự thực thi tác vụ.

### 3.1. Khai báo phụ thuộc vào collection bên ngoài

Nếu `acme.platform` thực sự sử dụng plugin hoặc module của `ansible.posix`, bạn có thể khai báo:

```yaml
dependencies:
  ansible.posix: ">=1.5.0,<2.0.0"
```

Dãy phiên bản trên chỉ là **ví dụ về ràng buộc**: cần đối chiếu với phiên bản collection và Ansible Core đã kiểm thử trong tổ chức. Nếu không có dependency ngoài, giữ `dependencies: {}`.

Việc khai báo dependency giúp trình cài collection biết thêm những gói cần giải quyết; nó không bảo đảm mọi nguồn cài đều có phiên bản thỏa điều kiện. Kho nội bộ và pipeline vẫn phải xác nhận các gói phụ thuộc có sẵn và được cho phép.

### 3.2. Khai báo tương thích Ansible Core

Collection còn có thể công bố yêu cầu tương thích trong `meta/runtime.yml`:

```yaml
---
requires_ansible: ">=2.16.0"
```

Ví dụ này chỉ phù hợp khi các bài kiểm thử của tổ chức xác nhận hỗ trợ Ansible Core 2.16 trở lên. Trước mỗi lần phát hành, cần cân nhắc phiên bản controller thực tế và khả năng tương thích của các plugin. **Không dùng số phiên bản tối thiểu chỉ vì môi trường phát triển đang chạy được**; hãy đặt giới hạn dựa trên hỗ trợ và kiểm thử thực tế.

## 4. Tạo role tối giản có thể kiểm thử độc lập

Để minh họa vòng đời đóng gói, ta tạo một role chỉ kiểm tra tham số rồi in thông báo, không thay đổi trạng thái máy. Trong dự án thật, nội dung role có thể gồm `package`, `template`, `service` và các handler phù hợp.

**`roles/os_baseline/defaults/main.yml`**

```yaml
---
baseline_profile: standard
```

**`roles/os_baseline/tasks/main.yml`**

```yaml
---
- name: Kiểm tra profile cấu hình nền
  ansible.builtin.assert:
    that:
      - baseline_profile is string
      - baseline_profile | length > 0
    fail_msg: "baseline_profile phải là một chuỗi không rỗng"

- name: Công bố profile dự kiến
  ansible.builtin.debug:
    msg: "Áp dụng chuẩn nền với profile {{ baseline_profile }}"
```

Role này có hai đặc điểm quan trọng cho một collection dùng chung:

1. Đầu vào `baseline_profile` có giá trị mặc định rõ ràng; người gọi có thể truyền giá trị khác.
2. Tham số được kiểm tra trước khi sử dụng; nếu sai, lỗi có thông điệp cụ thể.

Sau khi cài collection, một dự án có thể gọi role qua FQCN:

**`verify.yml` của dự án tiêu thụ**

```yaml
---
- name: Kiểm tra role trong collection
  hosts: localhost
  gather_facts: false

  tasks:
    - name: Sử dụng role baseline từ collection
      ansible.builtin.import_role:
        name: acme.platform.os_baseline
      vars:
        baseline_profile: web
```

Kết quả chính phải có thông báo `Áp dụng chuẩn nền với profile web`. Khi collection mở rộng thêm module, lookup plugin hoặc filter plugin, hãy cung cấp ví dụ riêng cho từng API trong README.

## 5. Quy ước quản lý phiên bản nội bộ

Các collection thường dùng số phiên bản theo dạng **MAJOR.MINOR.PATCH** (*Semantic Versioning*), ví dụ `1.3.2`.

| Kiểu cập nhật | Ví dụ | Khi nào dùng |
| --- | --- | --- |
| PATCH | `1.3.0 → 1.3.1` | Sửa lỗi mà vẫn giữ hợp đồng đầu vào/đầu ra tương thích |
| MINOR | `1.3.0 → 1.4.0` | Bổ sung tính năng tương thích ngược hoặc thêm role/module mới |
| MAJOR | `1.3.0 → 2.0.0` | Thay đổi có thể làm playbook sử dụng bản cũ không còn hoạt động |

Đây là quy ước phát hành mà đội có thể lựa chọn áp dụng, không có nghĩa công cụ Galaxy tự xác định mức tăng cho bạn.

Ví dụ:

- Sửa điều kiện `when` gây bỏ sót một bản phân phối Linux, không đổi tên biến public: thường là PATCH.
- Thêm role `container_runtime` mà không ảnh hưởng role hiện có: thường là MINOR.
- Đổi biến bắt buộc từ `baseline_profile` thành `baseline_policy` và bỏ tên cũ: thay đổi phá vỡ tương thích, thường là MAJOR.

Mỗi bản phát hành nên đi kèm **CHANGELOG** ghi thay đổi đáng chú ý, sửa lỗi, yêu cầu nâng cấp và những hành vi bị loại bỏ. Ví dụ:

```markdown
## 1.3.1
- Sửa điều kiện chọn gói cho Ubuntu trong role os_baseline.
- Không thay đổi tên biến hoặc vai trò public.

## 1.3.0
- Thêm role os_baseline.
- Công bố các biến baseline_profile và mô tả cách sử dụng.
```

Khi thay đổi đầu vào, tên role hoặc FQCN công khai, hãy xem đây là thay đổi API của collection, không chỉ là thay đổi nội bộ repository.

### 5.1. Phân biệt hai loại phiên bản

- **Phiên bản collection:** `1.3.0` khai báo trong `galaxy.yml`, xác định bản artifact được build và phát hành.
- **Phiên bản Ansible Core:** ví dụ `2.16.x`, là phiên bản engine/controller chạy playbook.

Một collection `1.3.0` không nhất thiết đòi Ansible Core `1.3.0`. Tương thích Core nên được mô tả riêng qua `meta/runtime.yml` và ma trận thử nghiệm.

## 6. Build collection thành artifact

Trong ví dụ, giả sử repository đang chứa thư mục `acme/platform/` và bạn đang đứng tại thư mục cha chứa `acme/`.

Chạy build:

```bash
ansible-galaxy collection build ./acme/platform --output-path ./dist
```

Với `namespace: acme`, `name: platform`, `version: 1.3.0`, đầu ra dự kiến:

```text
dist/acme-platform-1.3.0.tar.gz
```

Đây là **artifact phân phối** của collection. Tệp `.tar.gz` ghi nhận nội dung và metadata để công cụ Ansible Galaxy cài đặt. Bên trong gói có thông tin manifest phục vụ xác định tài nguyên và phiên bản.

### 6.1. Kiểm tra artifact trước khi phát hành

Trên môi trường Linux/WSL/CI có công cụ `tar`, có thể xem danh sách file trong gói:

```bash
tar -tzf ./dist/acme-platform-1.3.0.tar.gz
```

Hãy xác nhận:

- Tên và phiên bản artifact đúng với `galaxy.yml`.
- Có role, plugin và tài liệu cần thiết để chạy.
- Không có `.env`, private key, token, file Vault password, log CI, thư mục `.git` hoặc dữ liệu nội bộ không được phép phân phối.
- Không vô tình loại bỏ template/module cần thiết qua `build_ignore`.
- Dependency được công bố hợp lý và tương thích với môi trường triển khai.

Một cách kiểm chứng hiệu quả hơn là **cài artifact vào môi trường sạch** rồi chạy playbook dùng FQCN, thay vì chỉ chạy playbook trực tiếp trên source tree.

### 6.2. Cài artifact vào một thư mục thử nghiệm

Các lệnh dưới đây minh họa trên Linux/WSL hoặc runner CI:

```bash
ansible-galaxy collection install \
  ./dist/acme-platform-1.3.0.tar.gz \
  -p ./sandbox/collections
```

Ansible đặt collection vào cấu trúc tương tự:

```text
sandbox/
└── collections/
    └── ansible_collections/
        └── acme/
            └── platform/
```

Để Ansible tìm đúng cây cài thử, đặt đường dẫn gốc collections trước khi chạy playbook:

```bash
ANSIBLE_COLLECTIONS_PATH="$(pwd)/sandbox/collections" \
  ansible-playbook -i localhost, -c local verify.yml
```

Điểm cần lưu ý: biến đường dẫn trỏ tới `sandbox/collections`, **không** trỏ trực tiếp vào thư mục `acme/platform`. Ví dụ `verify.yml` được trình bày ở mục 4.

Đây là cách kiểm tra gói đã build hoạt động khi được tiêu thụ bên ngoài repository nguồn.

## 7. Phát hành vào kho collection nội bộ

Nhiều tổ chức sử dụng **Private Automation Hub** hoặc một dịch vụ Galaxy API nội bộ để quản lý người xuất bản và người tiêu thụ. Công cụ `ansible-galaxy` hỗ trợ cấu hình máy chủ Galaxy có tên thay vì viết lại URL trong mọi lệnh.

Ví dụ file `ansible.cfg` dùng cho CI hoặc máy quản trị:

```ini
[galaxy]
server_list = corp_hub

[galaxy_server.corp_hub]
url = https://hub.example.invalid/api/galaxy/content/published/
```

Địa chỉ `example.invalid` chỉ là **placeholder**. Đường dẫn API thực tế tùy sản phẩm, cấu hình kho và phiên bản Hub đang dùng; kiểm tra URL do quản trị viên kho cung cấp. Trên một số hệ thống có bước upload vào repository trung gian, kiểm duyệt hoặc chuyển artifact sang vùng `published` trước khi người tiêu thụ có thể cài.

**Quản lý xác thực:** đừng commit API token vào `ansible.cfg`. Pipeline CI nên lấy token từ secret store và truyền qua cơ chế bảo mật mà phiên bản `ansible-galaxy`/Hub đang hỗ trợ. Với cấu hình server có tên `corp_hub`, Ansible Galaxy có thể nhận token qua biến môi trường `ANSIBLE_GALAXY_SERVER_CORP_HUB_TOKEN`; hệ thống thực tế cần xác minh cách cấp quyền, tên biến và endpoint được chấp nhận.

Khi artifact đã đạt tiêu chí phát hành và tài khoản có quyền publish, lệnh minh họa là:

```bash
ansible-galaxy collection publish \
  ./dist/acme-platform-1.3.0.tar.gz \
  --server corp_hub
```

Lệnh `publish` là thao tác **ghi lên kho**; chỉ chạy trong pipeline hoặc giai đoạn được phép phát hành, sau khi kiểm tra phiên bản, nội dung và quyền truy cập. Bản thân việc `build` thành công không đồng nghĩa artifact đã được phát hành.

Sau khi đẩy, hãy kiểm tra trạng thái import, kiểm duyệt và quyền đọc trên giao diện/API của Hub. Một lệnh publish thành công chưa chắc có nghĩa mọi nhóm tiêu thụ đều nhìn thấy gói ngay lập tức nếu kho có quy trình xét duyệt hoặc đồng bộ.

### 7.1. Phân quyền tối thiểu

Một mô hình vai trò phù hợp cho kho nội bộ:

| Vai trò | Quyền cần thiết |
| --- | --- |
| Đội phát triển collection | Sửa mã nguồn, mở yêu cầu review, chạy CI |
| Tài khoản phát hành CI | Upload/publish vào namespace được chỉ định |
| Đội sử dụng collection | Chỉ đọc/cài các phiên bản được cấp phép |
| Quản trị Hub | Quản lý namespace, repository, token và chính sách duyệt |

Tách token phát hành khỏi token chỉ đọc giúp giảm rủi ro khi một môi trường tiêu thụ bị lộ thông tin. Hạn chế log bí mật bằng cơ chế masking của CI; không đưa token, khóa SSH hay mật khẩu vào repository hoặc artifact.

## 8. Dự án tiêu thụ cài và khóa phiên bản

Sau khi collection đã có trong kho, dự án Ansible không nên phụ thuộc vào “bản mới nhất” một cách ngầm định. Hãy khai báo các collection cần thiết trong `requirements.yml`:

```yaml
---
collections:
  - name: acme.platform
    version: "==1.3.0"
```

Với `ansible.cfg` đã cấu hình `corp_hub`, cài gói vào đường dẫn dự án:

```bash
ansible-galaxy collection install \
  -r requirements.yml \
  --server corp_hub \
  -p ./vendor/collections
```

Sau đó cấu hình đường dẫn collection cho controller hoặc runner để playbook tìm các role/plugin đã cài. Với hệ thống dùng CI/Execution Environment, bước cài thường được thực hiện khi xây dựng image hoặc chuẩn bị workspace, thay vì mỗi lần chạy production mới đi tải từ mạng.

**Khóa chính xác** `==1.3.0` giúp tái lập cùng mã đã kiểm thử. Có thể dùng khoảng tương thích trong một dự án chủ động cập nhật:

```yaml
---
collections:
  - name: acme.platform
    version: ">=1.3.0,<2.0.0"
```

Tuy nhiên, khoảng này có thể chọn một bản mới hơn trong những lần cài sau. Với môi trường cần tái lập chính xác, hãy lưu một phiên bản đã chốt trong file requirements hoặc cơ chế lock được tổ chức áp dụng.

### 8.1. Kiểm tra bản thực tế đã cài

Công cụ có thể liệt kê collection và phiên bản đã cài:

```bash
ansible-galaxy collection list acme.platform
```

Nếu dùng đường dẫn riêng, hãy kiểm tra cả cấu hình đường dẫn mà controller nhìn thấy. Hai bản của cùng collection có thể tồn tại trong các collection path khác nhau; **thứ tự tìm kiếm** có thể khiến playbook nạp một bản không đúng kỳ vọng.

Đảm bảo môi trường CI, staging và production sử dụng cùng `requirements.yml`, cùng tập nguồn artifact đáng tin cậy, và quy trình cài được ghi lại. Khi debug, kiểm tra `ansible --version` để biết tệp cấu hình và thông tin đường dẫn đang được sử dụng.

## 9. Quy trình CI/CD cho một bản phát hành nội bộ

Việc gắn nhãn `v1.3.0` trong Git chỉ có ý nghĩa khi nhãn đó tương ứng với một artifact có thể tái tạo, kiểm tra và truy vết.

Một quy trình đề xuất gồm:

```mermaid
flowchart TD
    A["Pull request thay đổi role/plugin"] --> B["Review + lint + test"]
    B --> C{"Các kiểm tra đạt?"}
    C -- "Không" --> D["Sửa lỗi trong PR"]
    D --> B
    C -- "Có" --> E["Chốt version + CHANGELOG"]
    E --> F["Build artifact một lần"]
    F --> G["Cài artifact vào môi trường sạch"]
    G --> H{"Smoke/integration test đạt?"}
    H -- "Không" --> D
    H -- "Có" --> I["Duyệt phát hành"]
    I --> J["Publish vào Hub"]
    J --> K["Xác minh install + ghi nhận checksum"]
```

### 9.1. Các bước kiểm thử phù hợp

Tùy loại nội dung, pipeline có thể chạy:

1. **Lint YAML và Ansible:** kiểm tra cấu trúc và lỗi thông thường trong role/playbook.
2. **Sanity test:** dùng `ansible-test sanity` khi cấu trúc repository và công cụ đã được chuẩn bị theo quy ước Ansible collection.
3. **Unit test cho plugin:** kiểm chứng logic Python/filter/module nếu có.
4. **Integration test:** chạy role hoặc plugin trên controller và các môi trường thử nghiệm được hỗ trợ.
5. **Kiểm tra artifact:** cài tarball mới build vào một thư mục sạch rồi chạy ví dụ sử dụng FQCN.
6. **Rà soát tương thích:** đối chiếu `requires_ansible`, dependencies, biến đầu vào và tài liệu nâng cấp.
7. **Quét nội dung phát hành:** tìm secret vô tình đóng gói và xác minh giấy phép, nguồn mã, thay đổi ngoài dự kiến.

Ví dụ lệnh kiểm tra một playbook tiêu thụ đã cài collection:

```bash
ansible-playbook -i localhost, -c local verify.yml --syntax-check
ansible-playbook -i localhost, -c local verify.yml --check --diff
```

`--check` mô phỏng theo khả năng hỗ trợ của từng module; nó không bảo đảm phát hiện mọi lỗi runtime. Với role thực sự thay đổi hệ thống, hãy kết hợp kiểm thử trên host/VM dùng riêng cho staging.

### 9.2. Artifact và tính truy vết

Một bản phát hành tốt nên có bản ghi gắn kết:

```text
Git commit/tag  ->  galaxy.yml version  ->  collection tarball
                                     ->  checksum
                                     ->  Hub artifact/version
                                     ->  requirements.yml của dự án sử dụng
```

Ví dụ tạo checksum trên Linux:

```bash
sha256sum ./dist/acme-platform-1.3.0.tar.gz
```

Checksum giúp phát hiện artifact thay đổi giữa các bước chuyển giao. Nó **không thay thế** kiểm tra nguồn build đáng tin, chữ ký gói (nếu hệ thống hỗ trợ) hoặc quy trình phê duyệt phát hành.

Nên build **một lần** ở pipeline release rồi giữ đúng artifact đó cho kiểm thử và publish. Build lại từ mã nguồn ở từng môi trường có thể tạo khác biệt ngoài ý muốn do công cụ, dependency hoặc file được đóng gói thay đổi.

## 10. Nâng cấp, tương thích ngược và quay về phiên bản trước

Giả sử có ba dự án đang dùng:

| Dự án | Phiên bản đang chốt | Cách nâng cấp |
| --- | --- | --- |
| Inventory automation | `1.3.0` | Thử `1.3.1` ở CI, chốt lại nếu đạt |
| Web configuration | `1.2.4` | Đọc các thay đổi từ `1.2.4` đến `1.3.1`, kiểm tra biến và role |
| Legacy servers | `1.0.8` | Lên kế hoạch tương thích Core, OS và dependency trước khi nhảy phiên bản |

Không buộc tất cả nhóm đổi ngay sang bản mới. Mỗi dự án có thể lên lịch nâng cấp riêng, nhưng cần chính sách hỗ trợ các phiên bản cũ để tránh tồn tại vô hạn những bản chứa lỗi nghiêm trọng.

### 10.1. Nâng cấp an toàn

Giả sử `1.3.1` sửa lỗi trong role `os_baseline`:

1. Đọc CHANGELOG và so sánh thay đổi public API.
2. Kiểm tra ma trận Ansible Core, hệ điều hành, dependency và inventory.
3. Đổi version đã chốt ở `requirements.yml`.
4. Cài vào môi trường CI/staging sạch và chạy test.
5. Chạy `--check --diff` nơi phù hợp, triển khai hạn chế host bằng `--limit` khi đã xác nhận.
6. Quan sát kết quả vận hành trước khi mở rộng phạm vi.

### 10.2. Quay về bản đã được kiểm chứng

Nếu bản mới gây lỗi, dự án tiêu thụ có thể đổi `requirements.yml` về artifact cũ còn sẵn trên Hub, ví dụ `==1.3.0`, rồi triển khai lại bằng cùng quy trình chuẩn.

Lưu ý: **quay về phiên bản collection không tự động hoàn nguyên trạng thái máy**. Một role ở `1.3.1` có thể đã thay đổi file cấu hình, database hoặc quyền trên host. Kế hoạch rollback phải xét riêng dữ liệu và trạng thái hệ thống, backup, schema migration và khả năng idempotent của role cũ.

Đối với lỗi của collection đã phát hành, thông thường nên phát hành một bản sửa mới `1.3.2`; đừng âm thầm thay nội dung của artifact `1.3.1` dưới cùng định danh phiên bản. Việc giữ artifact bất biến giúp truy vết và tái lập chính xác.

## 11. Lỗi thường gặp khi đóng gói và phát hành

| Hiện tượng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| Build báo lỗi metadata | Thiếu `galaxy.yml`, version sai dạng hoặc tệp `readme` không tồn tại | Kiểm tra metadata tại đúng thư mục gốc collection |
| Build thành công nhưng role không được tìm thấy | Gói thiếu `roles/<role>/`, sai FQCN hoặc cài vào collections path khác | Kiểm tra tarball, nơi cài và tên `namespace.collection.role` |
| Cài từ Hub báo 401/403 | Token không hợp lệ, thiếu quyền đọc/publish hoặc sai endpoint | Đối chiếu cấu hình server, token và phân quyền namespace/repository |
| Publish bị từ chối vì version trùng | Đã tồn tại artifact cùng namespace/name/version hoặc chính sách không cho ghi đè | Tăng version sau khi xác nhận thay đổi và phát hành artifact mới |
| Cài collection báo thiếu dependency | Version không tương thích hoặc Hub không có gói phụ thuộc | Kiểm tra `galaxy.yml.dependencies`, kho nguồn và dải phiên bản |
| Máy CI chạy tốt nhưng máy triển khai lỗi | Khác Ansible Core, hệ điều hành, collection path hay biến | Ghi ma trận hỗ trợ và kiểm thử từ artifact trong môi trường tương ứng |
| Cài rồi vẫn thấy mã cũ | Controller đang nạp collection ở đường dẫn có ưu tiên cao hơn | Kiểm tra `ansible-galaxy collection list` và đường dẫn thực tế |
| Tarball lộ file không mong muốn | `build_ignore` thiếu hoặc repository chứa secret/file tạm | Kiểm tra file trước build, quét artifact và thay đổi pipeline |
| Nâng cấp minor gây lỗi playbook cũ | Thay đổi public API mà không công bố là breaking change | Cập nhật quy tắc Semantic Versioning và bổ sung kiểm thử tương thích |

Khi gỡ lỗi, nên xác định vấn đề nằm ở **nguồn phát hành**, **artifact**, **cài đặt**, **đường dẫn tìm collection** hay **tác vụ runtime**. Đây là các giai đoạn khác nhau nên cách khắc phục cũng khác nhau.

## 12. Bảo mật và quản trị kho collection

Collection có thể chứa mã Python, plugin và task chạy với quyền cao khi vận hành hạ tầng. Vì thế kho nội bộ không chỉ là nơi lưu trữ tarball mà còn là một mắt xích quan trọng trong chuỗi cung ứng phần mềm.

Một số nguyên tắc nên áp dụng:

- **Review mã nguồn và pipeline phát hành.** Chỉ tài khoản CI được ủy quyền mới có quyền publish vào namespace sản xuất.
- **Tách bí mật khỏi artifact.** Không đóng gói file khóa, token API, mật khẩu hoặc giá trị `ansible-vault` không phù hợp để phân phối. Dùng secret manager/Vault tại thời điểm chạy.
- **Chốt dependencies.** Đánh giá collection bên ngoài trước khi thêm vào `galaxy.yml`, biết rõ nguồn tải và ma trận phiên bản đã thử.
- **Quản lý quyền đọc.** Tổ chức nào hoặc môi trường nào được tải gói nội bộ phải tuân thủ phân quyền của Hub.
- **Lưu bản phát hành và nguồn tương ứng.** Tag, commit, checksum, changelog và các kết quả kiểm thử giúp điều tra khi có sự cố.
- **Kiểm thử trên môi trường đại diện.** Vai trò cấu hình máy nhiều OS phải được thử với những họ hệ điều hành và phiên bản Ansible đã cam kết.
- **Giám sát lỗi sau nâng cấp.** Ghi nhận host, playbook, version collection và thay đổi được áp dụng; dùng `--limit` và chiến lược triển khai theo đợt để giảm phạm vi tác động.

Trong tổ chức vận hành nhiều máy, cách quản lý này giúp các nhóm tái sử dụng tự động hóa mà vẫn biết **ai đã phát hành bản nào, chạy ở đâu và có thể tái tạo bản đó hay không**.

## 13. Thực hành: từ source tới bản phát hành thử

Giả sử bạn có một Hub nội bộ và quyền thích hợp để thử nghiệm trên namespace dành riêng cho môi trường thử.

**Bài 1 — Tạo bộ khung.** Khởi tạo `acme.platform` bằng `ansible-galaxy collection init`. Tạo `README.md` và điền `galaxy.yml` với version `0.1.0` cùng mô tả, authors và license thích hợp. Giải thích vai trò của từng trường.

**Bài 2 — Đóng gói role.** Tạo role `os_baseline` như mục 4. Viết playbook `verify.yml` dùng `ansible.builtin.import_role` với FQCN `acme.platform.os_baseline` và biến `baseline_profile: web`.

**Bài 3 — Build và kiểm tra gói.** Chạy `ansible-galaxy collection build`. Kiểm tra tarball bằng `tar -tzf`, cài artifact vào thư mục thử nghiệm và chạy `verify.yml`. Đảm bảo role được nạp từ artifact vừa build.

**Bài 4 — Quản lý phiên bản.** Thêm một biến tùy chọn cho role mà không phá vỡ API cũ. Chọn bản nâng phù hợp, cập nhật CHANGELOG, build bản mới và so sánh hai artifact.

**Bài 5 — Cài qua Hub.** Trên kho thử nghiệm do tổ chức cho phép, cấu hình server có tên, đưa token qua secret manager, publish artifact và cài lại bằng `requirements.yml` đã khóa phiên bản. Xác nhận bản cài có thể được gọi bằng FQCN.

**Bài 6 — Mô phỏng rollback.** Thay bản cài trong môi trường test từ `0.2.0` về `0.1.0`, chạy lại kiểm thử và giải thích vì sao thao tác này không nhất thiết đảo ngược mọi thay đổi đã xảy ra trên host.

### Câu hỏi tự kiểm tra

1. `galaxy.yml` khác `roles/<role>/meta/main.yml` ở điểm nào?
2. Để role `os_baseline` được gọi qua `acme.platform.os_baseline`, tên namespace và collection phải khai báo ở đâu?
3. Vì sao cần cài lại từ tarball sạch dù playbook chạy được trên source tree?
4. Khi nào nên tăng PATCH, MINOR hoặc MAJOR?
5. Đâu là sự khác biệt giữa quyền publish và quyền chỉ đọc trong Hub nội bộ?
6. Vì sao cài `>=1.3.0,<2.0.0` khó tái lập chính xác hơn `==1.3.0`?
7. Tại sao quay về bản collection cũ chưa chắc khôi phục được toàn bộ trạng thái hệ thống?

## Ghi nhớ

- **Collection là đơn vị phân phối** role, plugin và tài liệu Ansible theo định danh `namespace.name` và một phiên bản riêng.
- **`galaxy.yml`** mô tả metadata, dependency và version; **`meta/runtime.yml`** có thể công bố yêu cầu tương thích Ansible Core.
- **`ansible-galaxy collection build`** tạo artifact `.tar.gz`; hãy kiểm thử artifact sau build và kiểm tra nội dung trước khi publish.
- **Private Automation Hub/Galaxy API** giúp quản lý phát hành, namespace và quyền tải; thông tin xác thực phải được bảo vệ.
- **`requirements.yml` với phiên bản đã chốt** giúp dự án tiêu thụ triển khai lặp lại cùng mã đã kiểm thử.
- **CHANGELOG, test, tag, checksum và chính sách rollback** giúp việc nâng cấp collection nội bộ có thể kiểm chứng và vận hành an toàn.
