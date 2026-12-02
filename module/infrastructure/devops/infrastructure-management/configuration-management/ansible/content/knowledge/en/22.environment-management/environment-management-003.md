# Thiết kế `group_vars` và `host_vars` tránh sao chép không cần thiết

## 1. Bài toán: nhiều máy, nhiều môi trường, một nguồn cấu hình đáng tin

Trong quản trị hạ tầng với Ansible, inventory xác định **máy nào** sẽ được quản lý; `group_vars` và `host_vars` mô tả **cấu hình nào** áp dụng cho từng nhóm hoặc từng máy. Khi số lượng máy tăng, cách dễ làm nhưng khó duy trì là chép cùng một tập biến vào mọi host hoặc mỗi môi trường. Hệ quả là một thay đổi nhỏ, chẳng hạn chuyển cổng ứng dụng hoặc đổi đường dẫn health check, phải sửa hàng chục tệp. Chỉ cần quên một tệp, playbook đã có thể tạo ra trạng thái không nhất quán.

Giả sử đội DevOps vận hành ứng dụng `catalog` ở **staging** và **production**:

- Cả hai môi trường đều chạy dịch vụ web với cổng mặc định `8080` và đường dẫn health check `/health`.
- Staging dùng mức ghi log `debug`; production dùng `warning`.
- Riêng một web host trong staging phải chạy ở cổng `8181` do có thử nghiệm tương thích.
- Các máy database chia sẻ cùng một cổng kết nối, nhưng không cần các biến chỉ dành cho web.

Thiết kế tốt là **khai báo mỗi giá trị tại phạm vi hẹp nhất có thể dùng chung hợp lý**, chỉ bổ sung phần khác biệt ở môi trường hoặc host. Đây là nền tảng của việc tổ chức inventory, kết nối, playbook, roles, Jinja2 và kiểm tra thay đổi trước khi chạy trên nhiều máy nhất quán trong module `DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE`.

Sau bài học, bạn sẽ biết cách:

1. Tổ chức `group_vars/all`, biến của nhóm chức năng, biến môi trường và `host_vars`.
2. Thiết kế cây nhóm để tận dụng quy tắc kế thừa biến thay vì sao chép.
3. Dự đoán ưu tiên biến khi một host thuộc nhiều nhóm hoặc được khai báo tại nhiều nguồn.
4. Tránh các lỗi thường gặp như ghi đè nguyên dictionary, trùng tên biến và đặt biến quá rộng.
5. Kiểm tra cấu hình thực tế theo từng host bằng `ansible-inventory` trước khi chạy playbook.

## 2. Phân biệt bốn lớp biến trong inventory

| Vị trí | Phạm vi | Nên lưu | Ví dụ |
| --- | --- | --- | --- |
| `group_vars/all.yml` | Tất cả host trong inventory được nạp | Giá trị thật sự chung cho mọi máy trong phạm vi dự án | `service_name`, múi giờ chung |
| `group_vars/webservers.yml` hoặc `group_vars/dbservers.yml` | Các host thuộc nhóm chức năng | Giá trị chung cho một loại máy | `app_listen_port`, `db_listen_port` |
| `group_vars/staging.yml`, `group_vars/production.yml` | Các host thuộc nhóm môi trường | Giá trị khác nhau theo môi trường | `deploy_env`, `app_log_level` |
| `host_vars/<inventory_hostname>.yml` | Một host cụ thể | Ngoại lệ có nguyên nhân rõ ràng | Cổng tạm thời của `stage-web-02` |

`group_vars` và `host_vars` không phải từ khóa viết bên trong playbook. Đây là quy ước thư mục và tệp do vars plugin `host_group_vars` của Ansible nạp. Tệp có thể dùng phần mở rộng `.yml`, `.yaml`, `.json` hoặc không có phần mở rộng khi phù hợp với cấu hình plugin; ví dụ trong bài dùng YAML.

Đối với biến cấu hình có thể tùy chỉnh của **role**, thường nên để giá trị mặc định tổng quát ở `roles/<role>/defaults/main.yml`, rồi đặt giá trị phụ thuộc môi trường hoặc inventory vào `group_vars`. Cách này giúp role tái sử dụng ở nhiều dự án mà không buộc mọi inventory sao chép mặc định của role.

**Nguyên tắc lựa chọn:** nếu cần đổi một giá trị cho tất cả máy thuộc một nhóm, giá trị đó nên nằm trong biến của nhóm; nếu chỉ một máy khác nhóm, dùng `host_vars`; nếu nhiều máy phải chép cùng một ngoại lệ, hãy cân nhắc tạo nhóm mới có tên mang ý nghĩa nghiệp vụ.

## 3. Cấu trúc thư mục giữ phần chung tại một nơi

Một cấu trúc dự án dễ duy trì:

```text
ansible-project/
├── verify.yml
├── site.yml
├── group_vars/
│   ├── all.yml                # Mặc định chung của dự án
│   ├── webservers.yml         # Chung cho webservers ở mọi môi trường
│   └── dbservers.yml          # Chung cho dbservers ở mọi môi trường
└── inventories/
    ├── staging/
    │   ├── hosts.yml
    │   ├── group_vars/
    │   │   └── staging.yml    # Chỉ các biến của môi trường staging
    │   └── host_vars/
    │       └── stage-web-02.yml
    └── production/
        ├── hosts.yml
        └── group_vars/
            └── production.yml # Chỉ các biến của môi trường production
```

Thiết kế này sử dụng **hai nguồn biến hợp lệ**:

- `group_vars/` đặt cạnh playbook (`verify.yml`, `site.yml`): lưu những cấu hình dùng chung cho nhiều inventory.
- `group_vars/` và `host_vars/` đặt cạnh tệp inventory: lưu những cấu hình riêng của môi trường hoặc host.

Theo cơ chế mặc định của `host_group_vars`, `ansible-playbook` có thể tìm biến tương ứng từ vị trí của inventory và từ thư mục chứa playbook. Với các lệnh khác như `ansible-inventory`, khi cần đọc cả biến đặt cạnh playbook, hãy chỉ rõ `--playbook-dir`. Không nên đặt cùng một tên biến ở cả hai nơi rồi mặc nhiên kỳ vọng chúng được cộng gộp: biến có độ ưu tiên cao hơn sẽ ghi đè.

Sơ đồ kế thừa nhóm trong ví dụ:

```mermaid
flowchart TD
    A["all: cấu hình chung"] --> B["staging hoặc production: cấu hình môi trường"]
    B --> C["webservers: cấu hình web"]
    B --> D["dbservers: cấu hình database"]
    C --> E["Host web: ngoại lệ host_vars nếu có"]
    D --> F["Host database"]
```

Đường từ `all` đến host mô tả **các lớp áp dụng**. Ansible gom biến inventory về từng host trước khi thực thi các tasks; đối với các giá trị trùng tên, lớp con ghi đè lớp cha theo quy tắc ưu tiên.

## 4. Xây dựng inventory staging và production

### 4.1. Inventory staging

Tệp `inventories/staging/hosts.yml`:

```yaml
---
all:
  children:
    staging:
      children:
        webservers:
          hosts:
            stage-web-01:
              ansible_host: 192.0.2.11
            stage-web-02:
              ansible_host: 192.0.2.12
        dbservers:
          hosts:
            stage-db-01:
              ansible_host: 192.0.2.21
```

### 4.2. Inventory production

Tệp `inventories/production/hosts.yml`:

```yaml
---
all:
  children:
    production:
      children:
        webservers:
          hosts:
            prod-web-01:
              ansible_host: 192.0.2.101
            prod-web-02:
              ansible_host: 192.0.2.102
        dbservers:
          hosts:
            prod-db-01:
              ansible_host: 192.0.2.121
```

Các địa chỉ `192.0.2.0/24` trong ví dụ thuộc dải được dành cho tài liệu; hãy thay bằng địa chỉ hoặc tên DNS thực khi áp dụng. Trong thực tế, `ansible_host` xác định đích kết nối, còn tên `stage-web-01` là `inventory_hostname` để Ansible tìm đúng `host_vars/stage-web-01.yml` nếu tệp đó tồn tại.

Ở staging, `webservers` là nhóm **con** của `staging`. Vì vậy, một host trong `webservers` nhận biến từ `all`, `staging`, `webservers` và biến riêng của host nếu có. Tương tự ở production, host nhận biến từ `all`, `production` và nhóm chức năng tương ứng.

Để tránh vô tình trộn hai môi trường trong một lần chạy, mỗi lần chỉ truyền đúng inventory mong muốn:

```bash
ansible-inventory -i inventories/staging/hosts.yml --graph
ansible-inventory -i inventories/production/hosts.yml --graph
```

Ansible cho phép nhận nhiều nguồn inventory cùng lúc. Nhưng nếu nạp cả staging và production không chủ đích, các nhóm trùng tên như `webservers` có thể chứa host từ cả hai môi trường; playbook nhắm `hosts: webservers` lúc đó có thể tác động đến cả hai. Hãy kiểm tra `--graph` và `--limit` trong quy trình chạy thực tế.

## 5. Viết biến chung một lần, chỉ khai báo khác biệt

### 5.1. Biến chung của dự án

Tệp `group_vars/all.yml` cạnh playbook:

```yaml
---
service_name: catalog
service_timezone: UTC
```

Đây là hai giá trị mà mọi host trong cả hai inventory cần dùng. Nếu một biến chỉ có ý nghĩa đối với web, không nên đặt vào `all` chỉ vì muốn tiện quản lý.

### 5.2. Biến chung của các nhóm chức năng

Tệp `group_vars/webservers.yml`:

```yaml
---
app_listen_port: 8080
app_healthcheck_path: /health
```

Tệp `group_vars/dbservers.yml`:

```yaml
---
db_listen_port: 5432
db_backup_enabled: true
```

Như vậy, staging và production đều lấy cùng một cổng web mặc định mà không phải sao chép `app_listen_port: 8080` vào hai thư mục inventory. Máy database không nhận biến `app_listen_port`, vì nó không thuộc nhóm `webservers`.

### 5.3. Biến môi trường

Tệp `inventories/staging/group_vars/staging.yml`:

```yaml
---
deploy_env: staging
app_log_level: debug
```

Tệp `inventories/production/group_vars/production.yml`:

```yaml
---
deploy_env: production
app_log_level: warning
```

Chỉ hai giá trị thực sự khác nhau được khai báo ở từng môi trường. Nếu cả hai đều dùng `/health`, không cần lặp lại biến đó. Nếu có quy tắc bảo mật, thời gian bảo trì hoặc endpoint khác nhau theo môi trường, hãy đặt chúng vào các tệp này khi chúng áp dụng hợp lý cho mọi host thuộc nhóm.

### 5.4. Ngoại lệ của một host

Tệp `inventories/staging/host_vars/stage-web-02.yml`:

```yaml
---
# Ngoại lệ tạm thời: thử nghiệm tương thích với ứng dụng đang chạy song song.
app_listen_port: 8181
```

Khi thực thi trên `stage-web-02`, giá trị này ghi đè `app_listen_port: 8080` của `webservers`. Không cần sao chép các biến `service_name`, `app_healthcheck_path`, `deploy_env` hay `app_log_level` vào tệp host này.

### Kết quả cấu hình hiệu lực kỳ vọng

| Host | `service_name` | `deploy_env` | `app_log_level` | `app_listen_port` |
| --- | --- | --- | --- | ---: |
| `stage-web-01` | `catalog` | `staging` | `debug` | 8080 |
| `stage-web-02` | `catalog` | `staging` | `debug` | 8181 |
| `prod-web-01` | `catalog` | `production` | `warning` | 8080 |
| `prod-web-02` | `catalog` | `production` | `warning` | 8080 |

Nếu cần đổi đường dẫn health check của **tất cả webservers**, chỉ sửa một chỗ: `group_vars/webservers.yml`. Nếu cần đổi mức log **chỉ tại production**, sửa `inventories/production/group_vars/production.yml`. Nếu ngoại lệ cổng của `stage-web-02` không còn, xóa đúng khai báo ngoại lệ để host tự quay về giá trị chung của nhóm.

## 6. Hiểu chính xác thứ tự ưu tiên biến

Đối với các biến inventory, Ansible thường chọn giá trị theo thứ tự từ thấp đến cao:

```text
all  <  nhóm cha  <  nhóm con  <  host
```

Ví dụ với `stage-web-02`:

1. `all` cho biết `service_name: catalog`.
2. `staging` bổ sung `deploy_env: staging` và `app_log_level: debug`.
3. `webservers` bổ sung `app_listen_port: 8080`.
4. `host_vars/stage-web-02.yml` ghi đè riêng `app_listen_port` thành `8181`.

Đây là **thứ tự của các lớp inventory**. Ngoài inventory, Ansible còn có các nguồn có độ ưu tiên khác: `roles/*/defaults/main.yml` thường thấp hơn biến inventory; `play vars` và nhiều biến ở mức task/role có thể ưu tiên hơn inventory; biến truyền bằng `-e` (`extra vars`) có độ ưu tiên rất cao. Vì vậy, khi debug một biến, đừng chỉ kiểm tra `host_vars` mà phải xem playbook hoặc role có khai báo cùng tên hay không.

### Một host thuộc nhiều nhóm cùng cấp

Giả sử một host thuộc cả `webservers` và `monitoring_agents` nhưng hai nhóm cùng cấp đều khai báo `app_listen_port`. Trong cấu hình mặc định, Ansible có thứ tự nạp các nhóm cùng cấp và một giá trị có thể ghi đè giá trị kia. Thứ tự này mặc định dựa trên tên nhóm theo ASCII; trong những trường hợp cần chủ động điều khiển, `ansible_group_priority` có thể được thiết lập **trong nguồn inventory**, không đặt nó trong `group_vars/`.

Tuy vậy, khi thiết kế mới nên ưu tiên **không khai báo cùng một biến với hai ý nghĩa khác nhau ở các nhóm giao nhau**. Có thể dùng tên cụ thể hơn như `web_app_listen_port` và `monitoring_agent_port`. Nếu cần cấu hình chuyên biệt cho tổ hợp nhóm, tạo nhóm có ý nghĩa rõ hoặc truyền giá trị theo role/host một cách có chủ đích. Chỉ dùng `ansible_group_priority` khi hiểu rõ quan hệ nhóm và phải tài liệu hóa lý do.

## 7. Cẩn thận với dictionary: mặc định Ansible thay thế, không trộn sâu

Một lỗi phổ biến là nghĩ rằng Ansible tự ghép từng khóa của mọi dictionary từ `all` và nhóm cụ thể.

Giả sử `group_vars/all.yml` có:

```yaml
---
app_settings:
  retries: 3
  timeout: 10
```

Và `group_vars/webservers.yml` có:

```yaml
---
app_settings:
  timeout: 20
```

Với thiết lập mặc định `hash_behaviour=replace`, tại web host, giá trị `app_settings` từ nhóm có ưu tiên cao hơn **thay thế toàn bộ dictionary**. Kết quả có thể chỉ còn `timeout: 20`, không giữ `retries: 3` như nhiều người lầm tưởng.

### Cách 1: dùng các biến độc lập cho giá trị độc lập

`group_vars/all.yml`:

```yaml
---
app_retry_count: 3
app_request_timeout: 10
```

`group_vars/webservers.yml`:

```yaml
---
app_request_timeout: 20
```

`app_retry_count` vẫn là 3; chỉ `app_request_timeout` được thay đổi. Đây thường là cách ít gây bất ngờ nhất nếu số lượng tham số không quá lớn.

### Cách 2: ghép dictionary một cách tường minh

Nếu cần tổ chức cấu hình theo dictionary, đặt phần mặc định và phần ghi đè dưới **hai tên khác nhau**:

`group_vars/all.yml`:

```yaml
---
app_settings_defaults:
  retries: 3
  timeout: 10
```

`group_vars/webservers.yml`:

```yaml
---
app_settings_overrides:
  timeout: 20
```

Tại task hoặc role sử dụng cấu hình:

```yaml
- name: Hiển thị cấu hình ứng dụng đã ghép
  ansible.builtin.debug:
    var: app_settings_effective
  vars:
    app_settings_effective: >-
      {{ app_settings_defaults |
         combine(app_settings_overrides | default({}), recursive=True) }}
```

Kết quả có cả `retries: 3` và `timeout: 20`. Cách này cho phép kiểm soát điểm ghép bằng filter Jinja2 `combine(recursive=True)`. Nếu các dictionary còn chứa lists, cần quyết định chính sách xử lý lists (`list_merge`), không mặc nhiên coi mọi danh sách đều được ghép theo mong muốn.

**Không nên bật `hash_behaviour=merge` toàn cục chỉ để sửa một trường hợp**, vì nó làm thay đổi ý nghĩa kết hợp biến trên diện rộng và khiến playbook khó dự đoán giữa các controller có cấu hình khác nhau. Ưu tiên biểu diễn ý định ghép bằng `combine` tại đúng điểm sử dụng.

## 8. Kiểm tra biến hiệu lực mà chưa thay đổi máy đích

Sử dụng `ansible-inventory` để quan sát kết quả sau khi Ansible tải inventory và các tệp biến. Từ thư mục `ansible-project/`:

```bash
# Xem phân cấp nhóm trong staging.
ansible-inventory -i inventories/staging/hosts.yml --graph

# Đọc biến host, gồm group_vars ở cạnh playbook nhờ --playbook-dir.
ansible-inventory -i inventories/staging/hosts.yml \
  --playbook-dir . --host stage-web-01 --yaml

ansible-inventory -i inventories/staging/hosts.yml \
  --playbook-dir . --host stage-web-02 --yaml

ansible-inventory -i inventories/production/hosts.yml \
  --playbook-dir . --host prod-web-01 --yaml
```

Đối chiếu `app_listen_port`, `app_log_level` và `deploy_env` với bảng ở mục 5. Cách kiểm tra này không yêu cầu Ansible kết nối SSH đến các managed nodes. Nếu không chỉ rõ `--playbook-dir`, các lệnh kiểm tra inventory có thể không nạp những tệp biến đặt cạnh playbook; khi ấy kết quả hiển thị sẽ thiếu phần chung dù playbook thực tế có đọc được chúng.

### Playbook xác nhận hợp đồng cấu hình

Tạo `verify.yml` ở thư mục gốc dự án:

```yaml
---
- name: Xác nhận thiết kế inventory trước khi triển khai
  hosts: webservers
  gather_facts: false
  tasks:
    - name: Xác nhận các biến bắt buộc và giá trị hợp lệ
      ansible.builtin.assert:
        that:
          - deploy_env in ['staging', 'production']
          - service_name is defined
          - app_healthcheck_path is defined
          - app_listen_port | int >= 1
          - app_listen_port | int <= 65535
        fail_msg: "Cấu hình chưa hợp lệ cho {{ inventory_hostname }}"

    - name: Hiển thị cấu hình không nhạy cảm của từng host
      ansible.builtin.debug:
        msg: >-
          host={{ inventory_hostname }}
          env={{ deploy_env }}
          service={{ service_name }}
          port={{ app_listen_port }}
          health={{ app_healthcheck_path }}
```

Kiểm tra cú pháp và chạy thử riêng từng môi trường:

```bash
ansible-playbook -i inventories/staging/hosts.yml verify.yml --syntax-check
ansible-playbook -i inventories/staging/hosts.yml verify.yml --check

ansible-playbook -i inventories/production/hosts.yml verify.yml --syntax-check
ansible-playbook -i inventories/production/hosts.yml verify.yml --check
```

Hai task trên chỉ xác nhận biến và in thông tin, không sửa cấu hình host. Khi chuyển sang playbook triển khai thật, chạy thêm `--limit` để giới hạn host, `--check` và `--diff` khi modules hỗ trợ, trước khi thực thi thay đổi. Kiểm tra cú pháp không thay thế kiểm tra giá trị runtime; check mode cũng không bảo đảm mọi module đều mô phỏng đầy đủ.

**Cẩn trọng với bí mật:** `ansible-inventory --host` có thể hiển thị biến nhạy cảm nếu chúng hiện diện trong inventory. Không chia sẻ đầu ra, log CI hoặc ảnh chụp chứa token, mật khẩu. Trong môi trường thật, hãy kiểm soát quyền truy cập và dùng Ansible Vault hoặc secret manager cho dữ liệu bí mật.

## 9. Khi nào nên tạo nhóm mới thay vì thêm `host_vars`?

Giả sử production có 30 web hosts, trong đó 10 hosts phải dùng `app_listen_port: 9090` để phục vụ một ứng dụng phụ. Nếu sao chép giá trị 9090 vào 10 tệp `host_vars`, việc thay đổi về sau lại đòi hỏi 10 lần sửa.

Thay vào đó, tạo **một nhóm có ý nghĩa nghiệp vụ** như `web_api_workers` và đặt:

`group_vars/web_api_workers.yml`:

```yaml
---
app_listen_port: 9090
```

Đưa những hosts tương ứng vào nhóm này. Khi thiết kế quan hệ nhóm, cần xác định rõ `web_api_workers` là nhóm con của nhóm nào và liệu host còn thuộc nhóm `webservers` hay không; nếu hai nhóm cùng cấp đều định nghĩa `app_listen_port`, áp dụng quy tắc xung đột ở mục 6. Một phương án rõ ràng là tổ chức `web_api_workers` thành nhóm con của `webservers`, để biến của nhóm con chủ động ghi đè biến cha.

```mermaid
flowchart TD
    A[webservers] --> B[web_api_workers]
    A --> C[web_frontend_workers]
    B --> D[web-api-01]
    B --> E[web-api-02]
    C --> F[web-frontend-01]
```

Ví dụ này nhấn mạnh tiêu chí: **nếu cùng một ngoại lệ áp dụng cho nhiều host theo một đặc điểm ổn định, đặc điểm đó nên trở thành group**. `host_vars` vẫn phù hợp cho khác biệt thật sự cá biệt như địa chỉ kết nối, tên thiết bị hoặc ngoại lệ được ghi nhận trong quá trình bảo trì.

## 10. Những lỗi thiết kế thường gặp

| Dấu hiệu | Nguyên nhân | Cách khắc phục |
| --- | --- | --- |
| Mọi host có một tệp `host_vars` chứa hàng chục dòng giống nhau | Đặt cấu hình dùng chung ở cấp host | Chuyển phần chung sang `group_vars/all` hoặc nhóm chức năng; chỉ giữ ngoại lệ |
| Tệp staging và production giống nhau gần hết | Sao chép cấu hình giữa môi trường | Chuyển mặc định chung sang `group_vars` cạnh playbook/role defaults; để lại phần khác biệt |
| Biến từ `group_vars/webservers.yml` không xuất hiện | Sai tên nhóm, host không thuộc nhóm, sai vị trí tệp hoặc lệnh không nạp playbook vars | Dùng `--graph`, kiểm tra tên chính xác và `--playbook-dir` |
| Host nhận giá trị không dự kiến | Host thuộc nhiều nhóm có biến trùng tên; play/role/`-e` cũng có thể ghi đè | Xem cây nhóm, từng nguồn khai báo và quy tắc precedence; đổi tên biến nếu có hai ý nghĩa |
| Biến dictionary bị mất các khóa mặc định | `hash_behaviour=replace` | Dùng biến độc lập hoặc `combine(recursive=True)` tại điểm cần ghép |
| Chạy staging nhưng ảnh hưởng production | Nạp cùng lúc nhiều inventory hoặc dùng nhóm trùng tên, không giới hạn host | Chọn đúng nguồn `-i`, dùng `--graph`, `--limit`, xác nhận danh sách host |
| Mật khẩu bị commit trong `group_vars` | Dùng YAML plaintext cho bí mật | Ansible Vault/secret manager, chính sách truy cập, `no_log` khi thích hợp |
| Sửa giá trị trong inventory mà role không đổi hành vi | Role định nghĩa biến trùng tên trong `vars/main.yml` hoặc task vars có ưu tiên cao | Chuyển tham số có thể tùy chỉnh vào role defaults; kiểm tra thứ tự ưu tiên |
| Thử `ansible-inventory --host` không thấy biến chung cạnh playbook | Thiếu `--playbook-dir` khi chạy từ CLI không phải `ansible-playbook` | Chỉ rõ `--playbook-dir .` hoặc đặt biến ở vị trí inventory theo chủ đích |

### Các điểm nên rà soát định kỳ

1. Tệp `host_vars` nào có hơn một nửa số dòng trùng với các host khác? Đây có thể là dấu hiệu cần tạo nhóm.
2. Giá trị cấu hình nào xuất hiện giống nhau ở staging và production? Đưa về một chỗ chung nếu đúng là cùng một hợp đồng.
3. Có biến nào được đặt tên quá chung như `port`, `path`, `user` gây đụng nhau giữa roles không? Đặt tiền tố cụ thể.
4. Có dictionary nào dựa vào hành vi “merge ngầm” không? Kiểm tra `hash_behaviour` và diễn đạt rõ cách kết hợp biến.
5. Có tệp biến chứa bí mật dạng plaintext hoặc được in ra trong log/debug không? Thực hiện kiểm soát bí mật trước khi chạy production.

## 11. Tổ chức file lớn bằng thư mục biến

Với nhóm có nhiều biến, Ansible cũng hỗ trợ `group_vars/<group_name>/` là một **thư mục** chứa nhiều tệp thay cho một tệp `group_vars/<group_name>.yml`. Ví dụ, sau khi phát triển thêm cấu hình của production, có thể chuyển:

```text
inventories/production/group_vars/
└── production/
    ├── 10-runtime.yml
    ├── 20-monitoring.yml
    └── 90-secrets.yml
```

Lúc này thay thế `production.yml` bằng thư mục `production/`, tránh duy trì hai nơi cùng khai báo một biến. Các tệp trong thư mục chứa biến của cùng nhóm và được Ansible nạp theo thứ tự tên; tuy vậy, không nên dùng thứ tự tên file làm cơ chế ghi đè những giá trị quan trọng. Hãy phân chia theo trách nhiệm, tránh lặp cùng tên biến.

`90-secrets.yml` chỉ nên là **tệp được mã hóa bằng Ansible Vault** hoặc cách tham chiếu bí mật an toàn tùy quy trình của tổ chức. Không commit mật khẩu plaintext rồi mong rằng nó an toàn chỉ vì nằm trong `group_vars`. Vault bảo vệ dữ liệu lúc lưu trữ; khi tác vụ dùng bí mật, vẫn cần bảo vệ log, quyền thực thi và output.

Không cần tách một nhóm thành nhiều tệp quá sớm. Với 5–10 biến dễ đọc, một `group_vars/webservers.yml` thường rõ ràng hơn nhiều tệp nhỏ.

## 12. Bài tập tự thực hành

**Bài tập 1 — Phân loại biến.** Với ứng dụng có 3 web hosts staging, 5 web hosts production và 2 database hosts, hãy quyết định vị trí cho các biến: tên ứng dụng, cổng web mặc định, mức log production, địa chỉ một host thử nghiệm, cổng database và token API. Giải thích tại sao mỗi biến thuộc `all`, nhóm, host hoặc kho bí mật.

**Bài tập 2 — Tìm nguyên nhân ghi đè.** Bổ sung `app_listen_port: 9000` vào `group_vars/all.yml` nhưng giữ 8080 ở `group_vars/webservers.yml` và 8181 ở `host_vars/stage-web-02.yml`. Dự đoán giá trị cho ba host `stage-web-01`, `stage-web-02`, `prod-web-01`, rồi xác minh bằng `ansible-inventory --host --playbook-dir .`. Giải thích vai trò của nhóm con và host.

**Bài tập 3 — Loại bỏ sao chép.** Giả định năm host dùng cùng cấu hình retry, timeout và health check nhưng các tệp `host_vars` đều chép giống nhau. Hãy gom biến vào đúng nhóm và để lại chỉ các ngoại lệ; dùng `ansible-inventory` so sánh trước/sau để đảm bảo không làm đổi giá trị hiệu lực.

**Bài tập 4 — Phát hiện lỗi dictionary.** Khai báo `app_settings` trong `all` và `webservers` như mục 7. Quan sát kết quả rồi sửa theo phương án dùng `combine(recursive=True)`. Ghi nhận vì sao kiểu tổ chức mới dễ kiểm tra hơn.

**Bài tập 5 — Bảo vệ phạm vi triển khai.** Chạy `--graph` riêng cho staging và production. Viết lệnh syntax-check và check-mode cho từng môi trường; nêu rủi ro nếu một pipeline đưa cùng lúc cả hai inventory nhưng lại nhắm `hosts: webservers`.

### Câu hỏi tự đánh giá

- Tại sao một ngoại lệ ảnh hưởng 12 hosts nên được cân nhắc chuyển thành nhóm thay vì giữ 12 bản `host_vars`?
- Vì sao tệp `group_vars/webservers.yml` chỉ có tác dụng nếu inventory thực sự có nhóm `webservers` phù hợp?
- Theo quy tắc inventory, khi biến cùng tên xuất hiện ở `all`, `staging`, `webservers` và `stage-web-02`, giá trị nào có ưu tiên cao nhất?
- Vì sao `group_vars/all.yml` trong thư mục playbook có thể chưa xuất hiện khi chạy `ansible-inventory` nếu thiếu `--playbook-dir`?
- Khi nào nên dùng nhiều biến scalar và khi nào cần `combine(recursive=True)` để ghép dictionary?

## 13. Kết luận vận hành

Một cấu trúc `group_vars` và `host_vars` tốt phản ánh **những điểm giống và khác thực sự của hạ tầng**, không phản ánh thói quen chép file. Hãy đặt giá trị chung trong `all` hoặc nhóm chức năng, giá trị môi trường trong nhóm môi trường và ngoại lệ tại host; tách các vai trò bằng tên biến rõ ràng. Kiểm tra biến đã hợp nhất theo từng host bằng `ansible-inventory`, xác nhận phạm vi host bằng `--graph` và chỉ chuyển sang thực thi thay đổi sau khi chạy các kiểm tra playbook phù hợp. Cách làm này giảm số điểm phải chỉnh sửa, hạn chế sai khác không chủ ý và giúp quản lý nhiều máy nhất quán.

### Tài liệu tham khảo chính thức

- [Ansible: How to build your inventory — group vars, host vars và kế thừa nhóm](https://docs.ansible.com/projects/ansible/latest/inventory_guide/intro_inventory.html)
- [Ansible: Using variables — precedence và phạm vi biến](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_variables.html)
- [Ansible: Sample Ansible setup — cấu trúc inventory theo môi trường](https://docs.ansible.com/projects/ansible/latest/tips_tricks/sample_setup.html)
- [Ansible: Inventory CLI — kiểm tra biến theo host](https://docs.ansible.com/projects/ansible/latest/cli/ansible-inventory.html)
- [Ansible: Vault — bảo vệ biến bí mật](https://docs.ansible.com/projects/ansible/latest/vault_guide/index.html)
