# Bật fact cache và kiểm soát độ mới hoặc dữ liệu nhạy cảm trong Ansible

## 1. Vấn đề cần giải quyết: lấy facts nhanh nhưng vẫn đáng tin cậy

Khi chạy playbook trên nhiều máy, Ansible thường thu thập **facts** trước những task thông thường: hệ điều hành, phiên bản, kiến trúc, thông tin mạng, ổ đĩa hoặc các thuộc tính do plugin thu thập. Những dữ liệu này giúp chọn module, dựng cấu hình bằng Jinja2 và đặt điều kiện `when`, chẳng hạn cài gói bằng `apt` trên Debian hoặc dùng cách khác cho một nền tảng khác.

Thu thập facts từ hàng trăm máy có chi phí: Ansible cần kết nối, xác thực và chạy công việc trên từng host. Khi các facts ít thay đổi, **fact cache** cho phép lưu lại chúng để những play hoặc lần chạy tiếp theo có thể sử dụng mà không phải luôn thu thập đầy đủ. Đổi lại, dữ liệu được lưu có thể đã cũ hoặc chứa thông tin vận hành nhạy cảm.

Ví dụ: lúc 08:00, Ansible thu thập facts của `web01` và lưu địa chỉ mạng, hệ điều hành, dung lượng RAM. Lúc 08:15, máy được thay IP và gắn thêm ổ đĩa. Nếu playbook lúc 08:20 đọc facts trong cache thay vì thu thập lại, quyết định dựa trên `ansible_facts` có thể không phản ánh trạng thái hiện tại. Thời hạn cache, chính sách gather và yêu cầu của từng task phải được thiết kế cùng nhau.

Sau bài học, người học có thể:

- Phân biệt facts đang có trong bộ nhớ, facts lưu qua nhiều lần chạy và **inventory cache**.
- Bật fact cache với backend phù hợp, cấu hình TTL, hiểu `gathering` và `gather_facts`.
- Kiểm chứng một lần chạy dùng dữ liệu cached hay dữ liệu vừa thu thập, chủ động làm mới khi cần.
- Hiểu khác biệt giữa gathered facts và các biến được tạo bằng `set_fact cacheable: true`.
- Bảo vệ facts nhạy cảm trong file/Redis, log, backup và pipeline; lựa chọn dữ liệu nào **không nên cache**.

**Nguyên tắc:** cache tối ưu quá trình đọc dữ liệu, nhưng không tự bảo đảm facts còn mới, chính xác hay an toàn. Những quyết định rủi ro cao phải có quy tắc xác minh trạng thái thật ở thời điểm phù hợp.

## 2. Facts là gì và chúng xuất hiện ở đâu?

### 2.1. Gathered facts của từng host

Với máy Linux điển hình, một play có thể bật thu thập:

```yaml
---
- name: Tìm hiểu hệ điều hành trước khi cấu hình
  hosts: web
  gather_facts: true
  tasks:
    - name: Hiển thị họ hệ điều hành và kiến trúc
      ansible.builtin.debug:
        msg: >-
          {{ inventory_hostname }}:
          {{ ansible_facts['os_family'] }},
          {{ ansible_facts['architecture'] }}
```

Khi `gather_facts: true`, Ansible chạy cơ chế fact gathering cho các host được chọn trước task thông thường, thường sử dụng module `ansible.builtin.setup` trên Unix/Linux. Facts được gắn với **từng inventory host** và truy cập qua dictionary `ansible_facts`. Tập key khả dụng khác nhau theo nền tảng, collection, phiên bản Ansible, phương thức gather và tập subset đã yêu cầu.

Ví dụ, `ansible_facts['os_family']` hữu ích cho điều kiện chọn nền tảng, còn `ansible_facts['default_ipv4']['address']` có thể không tồn tại nếu máy không có cấu hình mạng tương ứng hoặc subset gathering không thu thập thông tin đó. Nếu một field có thể thiếu, hãy kiểm tra sự tồn tại trước khi truy cập:

```yaml
- name: Chỉ dùng thông tin IPv4 khi có
  ansible.builtin.debug:
    msg: "{{ ansible_facts['default_ipv4']['address'] }}"
  when:
    - ansible_facts['default_ipv4'] is defined
    - ansible_facts['default_ipv4']['address'] is defined
```

Các biến tiện ích `ansible_distribution`, `ansible_os_family` có thể được inject từ facts theo cấu hình tương thích. Để rõ nguồn và giảm lệ thuộc vào kiểu inject, bài này ưu tiên truy cập `ansible_facts[...]`.

### 2.2. Phân biệt ba loại dữ liệu dễ bị nhầm

| Dữ liệu | Chứa gì? | Thường được lấy từ đâu? | Cache/độ mới |
| --- | --- | --- | --- |
| **Inventory** | Danh sách host/group, địa chỉ kết nối, biến host/group | Inventory tĩnh, inventory plugin hoặc script động | Inventory plugin có thể có **inventory cache** độc lập |
| **Gathered facts** | OS, IP, RAM, mạng, phần cứng, metadata máy đích | `setup`/fact gathering và các facts plugin | Fact cache lưu theo host; cần TTL và chính sách thu thập |
| **Kết quả runtime** | `register`, `set_fact`, kết quả tác vụ, dữ liệu phát sinh | Task trong playbook | `register` và `set_fact` thông thường chỉ tồn tại trong phiên chạy; một số `set_fact` có thể được cache khi `cacheable: true` |

Inventory cache và fact cache **không cùng mục đích**: inventory cache giảm truy vấn nguồn danh sách máy; fact cache giảm thu thập dữ liệu **trên** các máy đã biết. Làm mới inventory không bảo đảm có facts mới, và xóa fact cache không khiến dynamic inventory tự truy vấn lại cloud API.

### 2.3. Luồng sử dụng và thời điểm dữ liệu cũ

```mermaid
flowchart TD
    A["Play chọn host từ inventory"]
    B["Chính sách: gather_facts và gathering"]
    C{"Cần thu thập lại?"}
    D["Dùng gathered facts có sẵn trong hostvars/cache"]
    E["Kết nối máy đích và thu thập facts"]
    F["Cập nhật bộ facts, backend cache nếu bật"]
    G["Task/role/Jinja2 dùng ansible_facts"]
    H["Trạng thái máy đích thay đổi sau lúc gather"]
    A --> B --> C
    C -- "Không" --> D --> G
    C -- "Có" --> E --> F --> G
    G --> H
    H -. "Facts có thể cũ cho lần đọc tiếp theo" .-> D
```

Quyết định có gather lại phụ thuộc `gather_facts`, cấu hình `gathering`, dữ liệu đã tồn tại, cache backend, TTL và cách facts được nạp. Không phải task nào cũng cần đọc facts, và việc bật cache không đồng nghĩa Ansible sẽ tự tránh gather trong mọi trường hợp.

## 3. Bộ nhớ, cache bền vững và backend

### 3.1. Mặc định: cache trong bộ nhớ của process

Backend fact cache mặc định của Ansible là `memory`. Nó giữ facts trong bộ nhớ của tiến trình đang chạy nên hữu ích khi một playbook có nhiều play cùng xử lý một host. Khi kết thúc `ansible-playbook`, dữ liệu trong memory cache không còn để một tiến trình mới tái sử dụng.

Muốn chia sẻ facts **giữa các lần chạy độc lập**, cần cấu hình một backend bền vững, chẳng hạn:

- `ansible.builtin.jsonfile`: lưu dữ liệu ở các file JSON trên control node; đơn giản để học, nhưng cần quản lý quyền, dung lượng, tuổi dữ liệu và đường dẫn theo môi trường.
- `community.general.redis` (khi collection và các thành phần phụ thuộc được cài và cấu hình): dùng một dịch vụ Redis để lưu dữ liệu; cần bảo vệ xác thực, kết nối và thời hạn sống của các bản ghi.
- Cache plugin khác tùy phiên bản Ansible/collection: mỗi loại có tùy chọn, giới hạn kích thước, cơ chế hết hạn và khả năng chia sẻ riêng.

**Cache plugin không phải cơ sở dữ liệu đáng tin cậy để lưu trạng thái nghiệp vụ.** Nó có thể bị dọn dẹp, hết hạn, được cập nhật bởi các lần chạy khác hoặc mất dữ liệu khi runner/volume bị thay thế.

### 3.2. Ví dụ bật `jsonfile` và TTL một giờ

Giả sử nhóm đang thử nghiệm trên control node Linux riêng, tài khoản vận hành có quyền tạo thư mục. Thư mục cache ở ví dụ là nơi lưu dữ liệu phát sinh, cần được phân quyền giới hạn và không đưa vào Git.

```bash
mkdir -p /var/tmp/ansible-facts-lab
chmod 700 /var/tmp/ansible-facts-lab
```

**`ansible.cfg`** nằm trong dự án mà Ansible sẽ nạp:

```ini
[defaults]
inventory = ./inventory.ini
fact_caching = jsonfile
fact_caching_connection = /var/tmp/ansible-facts-lab
fact_caching_timeout = 3600
gathering = smart
```

| Thiết lập | Chức năng |
| --- | --- |
| `fact_caching = jsonfile` | Chọn backend lưu facts trên ổ đĩa thay cho memory. |
| `fact_caching_connection` | Nơi lưu cache trên control node, phải ghi được và tránh chia sẻ tùy tiện. |
| `fact_caching_timeout = 3600` | Thời gian facts trong cache được xem là hợp lệ, tính theo giây: một giờ. |
| `gathering = smart` | Cho phép Ansible tránh gather lại ở những host đã có facts phù hợp, theo chính sách caching. |
| `inventory = ./inventory.ini` | Chọn inventory cho dự án, độc lập với backend fact cache. |

Lưu ý `ansible.cfg` có quy tắc tìm file và mức ưu tiên riêng. Một file `ansible.cfg` nằm trong thư mục dự án **không chắc được dùng** nếu môi trường đã đặt `ANSIBLE_CONFIG` hoặc Ansible được chạy từ nơi khác. Xác minh cấu hình đang có hiệu lực:

```bash
ansible-playbook --version
ansible-config dump --only-changed
```

Hãy đối chiếu đường dẫn config đang được dùng và ba giá trị `fact_caching`, `fact_caching_connection`, `fact_caching_timeout`. Không nên chỉ dựa vào sự tồn tại của file `ansible.cfg` mà kết luận cache đã bật.

### 3.3. Bộ nhớ cache và nơi chạy playbook

Với backend `jsonfile`, mỗi control node hoặc runner có thể giữ **một bản cache khác nhau**. Nếu CI dựng container mới mỗi job và không gắn volume bền vững, file cache của job trước sẽ biến mất. Nếu nhiều job dùng chung thư mục, cần kiểm soát việc ghi đồng thời, xung đột theo hostname, quyền truy cập, tách môi trường và phiên bản Ansible. Backend tập trung cũng không tự giải quyết vấn đề: nó chỉ thay đổi cách chia sẻ dữ liệu, còn độ mới vẫn phụ thuộc thời điểm thu thập.

Đặc biệt, host có cùng tên inventory trong hai môi trường khác nhau có thể gây nhầm lẫn nếu thiết kế cache chung không phân vùng hợp lý. Cách an toàn là tách backend/thư mục/namespace theo dự án, môi trường, chủ sở hữu và chính sách bảo mật.

## 4. Quan hệ giữa `gather_facts`, `gathering` và cache

Một số người bật `fact_caching` rồi vẫn thấy task `Gathering Facts` xuất hiện ở mỗi lần chạy. Đó là vì **có cache** và **chính sách khi nào gather** là hai lựa chọn khác nhau.

| Thiết lập | Ý nghĩa chính | Ảnh hưởng cần nhớ |
| --- | --- | --- |
| `gather_facts: true` | Cho phép thu thập facts đầu play | Thời điểm gather thực tế còn phụ thuộc `gathering` và cache đang có |
| `gather_facts: false` | Không tự thực hiện bước gather đầu play | Task vẫn có thể thấy facts đã có trong bộ nhớ hoặc cache; không bảo đảm chúng mới |
| `gathering = implicit` | Chính sách thường dùng mặc định: gather khi được bật cho play | Không phải lựa chọn tối ưu để cố gắng tái sử dụng cache thay cho gather trên mỗi play |
| `gathering = smart` | Ưu tiên không gather lại khi facts đã có và còn dùng được | Hữu ích khi cache bền vững và facts có thể chấp nhận độ trễ |
| `gathering = explicit` | Chỉ gather khi play yêu cầu rõ ràng `gather_facts: true` | Phù hợp khi muốn chủ động hơn về thời điểm thu thập |
| `ansible.builtin.setup` | Task chủ động thu thập facts ở vị trí được gọi | Có thể làm mới đúng lúc trước task cần trạng thái hiện tại |

**Không nên hiểu `gather_facts: false` là “tắt fact cache”.** Nó chỉ tắt bước gather tự động của play. Nếu facts cũ vẫn được nạp từ cache, task tham chiếu `ansible_facts[...]` vẫn có thể dùng chúng, tạo lỗi tinh vi nếu lập trình viên tưởng thông tin đó được thu thập mới.

Ngược lại, `gather_facts: true` kết hợp `gathering = smart` có thể **không gather lại** khi cache còn hợp lệ. Khi cần quyết định dựa trên thông tin mới nhất, phải có cơ chế refresh rõ ràng thay vì giả định có bật `gather_facts` là đủ.

## 5. Thực hành: ghi fact cache rồi dùng lại qua lần chạy khác

Ví dụ dưới đây có hai host Linux và một cache backend `jsonfile`. Cấu trúc mô phỏng:

```text
ansible-facts-demo/
├── ansible.cfg
├── inventory.ini
├── collect.yml
└── consume.yml
```

**`inventory.ini`**:

```ini
[web]
web01 ansible_host=192.0.2.11 ansible_user=deployer
web02 ansible_host=192.0.2.12 ansible_user=deployer
```

Các IP `192.0.2.x` là địa chỉ dành cho tài liệu. Để chạy thật, thay bằng máy có thể kết nối được, đã có Python/SSH phù hợp và cấu hình quyền truy cập an toàn.

### 5.1. Thu thập và lưu facts

**`collect.yml`**:

```yaml
---
- name: Thu thập facts và lưu qua backend đã cấu hình
  hosts: web
  gather_facts: true
  tasks:
    - name: Ghi nhận thông tin hệ điều hành
      ansible.builtin.debug:
        msg: >-
          {{ inventory_hostname }}:
          {{ ansible_facts['distribution'] }}
          {{ ansible_facts['distribution_version'] }}
```

Chạy:

```bash
ansible-playbook -i inventory.ini collect.yml
```

Với `ansible.cfg` đã cấu hình và `gathering = smart`, lần đầu khi chưa có cache hợp lệ, Ansible sẽ gather cho từng host và backend có thể lưu kết quả. Không chỉnh sửa trực tiếp các file cache vì định dạng, key và cách đặt tên có thể thay đổi theo plugin/phiên bản.

### 5.2. Đọc lại mà không chủ động gather

**`consume.yml`**:

```yaml
---
- name: Sử dụng facts đã có từ bộ nhớ hoặc backend cache
  hosts: web
  gather_facts: false
  tasks:
    - name: Xác nhận đã có facts cho từng host
      ansible.builtin.assert:
        that:
          - ansible_facts['os_family'] is defined
        fail_msg: >-
          Không có facts hợp lệ cho {{ inventory_hostname }}.
          Thu thập lại trước khi dùng.

    - name: Dùng thông tin trong fact cache
      ansible.builtin.debug:
        msg: "{{ inventory_hostname }} thuộc họ {{ ansible_facts['os_family'] }}"
```

Chạy một lần `ansible-playbook` riêng:

```bash
ansible-playbook -i inventory.ini consume.yml
```

Nếu cache đã được nạp và host có facts hợp lệ, task `assert` sẽ thành công; đây là minh họa về **dữ liệu còn dùng được ở lần chạy khác**. Nếu cache không tồn tại, đã hết hạn hoặc host được chọn chưa từng được thu thập, task sẽ báo thiếu facts. Trường hợp thiếu cache không nên được coi là lỗi bảo mật hoặc lỗi hệ thống; đó là tín hiệu cần gather.

**Lưu ý kiểm chứng:** `consume.yml` chạy với `gather_facts: false`; nó chứng minh play đã đọc được facts, **không chứng minh các facts này phản ánh trạng thái máy ngay bây giờ**. Cần đo tuổi dữ liệu và quyết định theo yêu cầu của từng tác vụ.

## 6. TTL, độ mới và khi nào cần làm mới

### 6.1. TTL là giới hạn chấp nhận bản lưu, không phải lịch tự động

Giả sử `fact_caching_timeout = 3600`. Lúc 09:00, Ansible lấy facts của `web01` và lưu cache. Lúc 09:15, máy đổi địa chỉ IP. Nếu một play chỉ đọc cache lúc 09:20, giá trị `ansible_facts` có thể vẫn chứa IP cũ. Đến sau 10:00, cache có thể được xem là hết hạn; **nhưng không có nghĩa một tiến trình nền của Ansible tự gather lại đúng 10:00**. Facts mới chỉ có sau khi một quá trình Ansible thích hợp thu thập lại.

Một lần gather thành công cũng chưa chắc bảo đảm dữ liệu chính xác tuyệt đối: trạng thái máy có thể thay đổi ngay sau lúc lấy mẫu, module chỉ thu thập một phần hoặc thiếu quyền đọc thông tin hệ thống.

| Ngữ cảnh | Yêu cầu độ mới | Gợi ý áp dụng |
| --- | --- | --- |
| Hiển thị thông tin OS cho báo cáo ít thay đổi | Có thể chấp nhận facts được cache | TTL hợp lý, xem thời điểm snapshot nếu cần |
| Chọn role theo hệ điều hành của máy ổn định | Có thể dùng cache với chính sách kiểm tra định kỳ | Ghi rõ baseline OS và cơ chế làm mới khi nâng cấp |
| Quyết định dựa vào IP sau thay đổi network | Cần thông tin mới | Gather lại subset liên quan trước quyết định |
| Tự động phân vùng/format disk mới | Yêu cầu xác minh rất mới, tính rủi ro cao | Thu thập trạng thái storage trực tiếp và kiểm tra điều kiện an toàn |
| Kiểm tra bảo mật, phản ứng sự cố | Ưu tiên dữ liệu hiện tại | Không quyết định chỉ dựa vào cache chưa xác minh |

TTL là lựa chọn theo **tính chất dữ liệu và nghiệp vụ**, không có một con số tối ưu dùng cho mọi hệ thống. TTL càng dài càng ít kết nối để gather, nhưng tăng khoảng thời gian dữ liệu cũ có thể được đọc.

### 6.2. Thu thập lại bằng `setup` tại điểm cần thiết

Nếu play bình thường dùng cached facts nhưng trước một task quan trọng cần thông tin hệ thống mới, hãy gather có chủ đích:

```yaml
---
- name: Kiểm tra hệ điều hành với facts mới
  hosts: web
  gather_facts: false
  tasks:
    - name: Thu thập lại facts tối thiểu trước khi chọn tác vụ
      ansible.builtin.setup:
        gather_subset:
          - "!all"
          - "min"

    - name: Kiểm tra đã lấy được họ hệ điều hành
      ansible.builtin.assert:
        that:
          - ansible_facts['os_family'] is defined

    - name: Hiển thị thông tin vừa lấy
      ansible.builtin.debug:
        msg: "{{ inventory_hostname }}: {{ ansible_facts['os_family'] }}"
```

`gather_subset` giúp chỉ lấy nhóm facts cần thiết. Ví dụ `!all` và `min` yêu cầu tập tối thiểu theo cách `setup` hỗ trợ; nếu cần IP, disks hoặc mounts, phải chọn những subset có dữ liệu tương ứng. Thu thập một subset mới **không phải xóa sạch mọi fact đã có trước đó**: các field từ cache khác vẫn có thể tồn tại trong ngữ cảnh nếu chưa được dọn.

Nếu muốn một tập facts thật sự sạch và chủ động gather lại, có thể kết hợp `clear_facts` với `setup`, nhưng phải hiểu tác động lên cache của các host tham gia.

### 6.3. Xóa facts bằng `meta: clear_facts`

```yaml
---
- name: Làm mới facts từ đầu cho nhóm web
  hosts: web
  gather_facts: false
  tasks:
    - name: Xóa gathered facts cũ khỏi host và fact cache
      ansible.builtin.meta: clear_facts

    - name: Thu thập lại facts
      ansible.builtin.setup:

    - name: Xác nhận thông tin mới
      ansible.builtin.debug:
        msg: "{{ ansible_facts['distribution'] }}"
```

`ansible.builtin.meta: clear_facts` xóa gathered facts của các host nằm trong phạm vi play, bao gồm dữ liệu trong persistent fact cache khi có. Đây là thao tác có tác động đến **bản ghi cache**, nên cần tính đến job khác đang dùng chung backend. Nó **không xóa** những host-level variable có độ ưu tiên cao do `set_fact` tạo ở thời điểm chạy hiện tại, cho dù `set_fact` từng dùng `cacheable: true`; phần sau giải thích lý do.

Với `ansible-playbook`, tùy chọn `--flush-cache` cũng có thể xóa fact cache trước khi chạy. Phạm vi flush thường rộng hơn một tác vụ refresh trên từng host: cần kiểm tra backend đang dùng, lượng host bị ảnh hưởng và cách chạy job trước khi áp dụng vào môi trường dùng chung.

**Khác với inventory:** `ansible-inventory --flush-cache` phục vụ thao tác với inventory/cache của nguồn inventory, còn `ansible-playbook --flush-cache` hướng đến fact cache của quá trình playbook. Không xem hai lệnh đó như hai cách hoàn toàn tương đương để cập nhật dữ liệu.

### 6.4. Theo dõi tuổi dữ liệu bằng gì?

Một cache file có thời điểm ghi không chứng minh mọi trường trong đó vẫn mới; một số facts có thể được tạo ở những thời điểm khác nhau. Tương tự, `ansible_facts['date_time']` (nếu có) phản ánh thời điểm hệ thống trả về thông tin thời gian ở lần gather, chứ không phải đồng hồ giám sát cache chuyên dụng hoặc cam kết độ tươi.

Trong pipeline cần đảm bảo SLA độ mới, nên ghi thời điểm gather **thành công** và host/nguồn tương ứng vào telemetry hoặc metadata được quản lý riêng. Nếu dựa vào clock giữa các host, cần xét sai lệch thời gian. Trước quyết định rủi ro cao, kiểm tra trực tiếp thuộc tính cần dùng thay vì chỉ kiểm tra age của cache.

## 7. `set_fact cacheable: true` có hai lớp độ ưu tiên

`set_fact` thường tạo **host-scoped variable** dùng được trong các play tiếp theo của cùng lần chạy, nhưng không mặc định lưu xuyên các lần gọi `ansible-playbook`. Khi bật `cacheable: true`, Ansible tạo thêm dữ liệu kiểu `ansible_fact` có thể được ghi vào fact cache bền vững:

```yaml
- name: Tạo thông tin có thể dùng lại khi fact cache được bật
  ansible.builtin.set_fact:
    app_release_channel: stable
    cacheable: true
```

Điểm dễ nhầm là `set_fact cacheable: true` tạo **hai cách biểu diễn** trong lần chạy hiện tại:

1. Một host variable có độ ưu tiên cao được tạo bởi `set_fact`, dùng ngay trong lần chạy.
2. Một bản thuộc `ansible_facts` có độ ưu tiên thấp hơn, có thể lưu để dùng trong lần chạy sau nếu backend persistent fact cache đã được cấu hình.

Do vậy:

- Dùng `ansible.builtin.meta: clear_facts` có thể xóa bản fact được cache, **nhưng chưa xóa host variable độ ưu tiên cao của lần chạy hiện tại**.
- Ở lần chạy mới, bản đọc từ fact cache có độ ưu tiên khác với host variable gốc, nên một biến ở nguồn khác có thể ghi đè nó.
- `cacheable: true` chỉ cho phép caching khi backend hỗ trợ và được cấu hình; nó không biến thông tin thành giá trị tồn tại vĩnh viễn.
- Không đặt token, mật khẩu hoặc thông tin đăng nhập vào `set_fact cacheable: true` chỉ để tiện tái sử dụng, vì dữ liệu có thể được ghi xuống backend và bị người khác đọc.

**Ghi nhớ:** `register` lưu kết quả module vào host variable của lần chạy, nhưng **không tự được lưu vào fact cache** giống như `set_fact cacheable: true`. Nếu thực sự cần lưu dữ liệu kết quả qua nhiều lần chạy, hãy thiết kế cách lưu rõ ràng, kiểm soát TTL/quyền và tránh biến fact cache thành kho lưu trạng thái quan trọng.

## 8. Dữ liệu nhạy cảm có thể xuất hiện trong facts

Fact gathering trên một máy có thể trả về nhiều hơn thứ người vận hành định dùng. Tùy hệ điều hành, plugin và custom facts, dữ liệu bao gồm hostname, private IP, subnet, địa chỉ MAC, tên interface, mount points, dung lượng disk, phiên bản phần mềm, tên người dùng, hoặc những thông tin môi trường đặc biệt. Những dữ liệu này có thể hỗ trợ kẻ tấn công suy luận cấu trúc nội bộ nếu cache bị đọc trái phép.

Đặc biệt, môi trường ứng dụng đôi khi có **environment variables** hoặc custom facts do doanh nghiệp tự tạo. Nếu chúng chứa secrets, một lượt gather hoặc task `set_fact cacheable` có thể vô tình lưu dữ liệu nhạy cảm vào cache. Không mặc định rằng vì dùng `ansible-vault` để mã hóa `group_vars` thì dữ liệu được giải mã khi chạy và sau đó đưa vào fact cache cũng được mã hóa.

### 8.1. Lựa chọn dữ liệu thu thập

Nếu chỉ cần OS family cho điều kiện, hạn chế thông tin gather khi phù hợp:

```yaml
- name: Chỉ lấy thông tin tối thiểu cần cho logic
  ansible.builtin.setup:
    gather_subset:
      - "!all"
      - "min"
```

`gather_subset` giúp giảm dữ liệu thu thập, thời gian và bề mặt rò rỉ; nhưng **không phải cơ chế lọc secrets hoàn chỉnh**. Việc một subset có chứa thông tin nhạy cảm hay không phụ thuộc vào module, OS và plugin. Khi sử dụng custom facts (`ansible_local`), phải review nội dung do ứng dụng của nhóm ghi ra.

### 8.2. Kiểm soát backend, quyền truy cập và vòng đời

| Rủi ro | Cách kiểm soát |
| --- | --- |
| File cache JSON bị người dùng khác đọc | Tạo thư mục riêng với quyền hạn chế, kiểm tra quyền trên file sinh ra và account chạy Ansible |
| Cache Redis bị truy cập qua mạng | Phân quyền, xác thực, TLS khi khả dụng, cô lập mạng, giới hạn client truy cập |
| Hai dự án dùng chung cache | Tách namespace/backend/đường dẫn theo môi trường và chủ sở hữu |
| Cache được commit hoặc upload cùng artifact CI | Loại trừ thư mục cache khỏi Git, backup và job artifacts không cần thiết |
| Dữ liệu tồn tại quá lâu | Thiết lập TTL theo chính sách, dọn dữ liệu hết hạn và có quy trình xử lý khi thay đổi quyền |
| Secrets bị in trong log | Tránh `debug var=ansible_facts` hàng loạt; áp dụng `no_log: true` khi task có thể lộ dữ liệu nhạy cảm |
| Vault bị hiểu là bảo vệ mọi dữ liệu runtime | Vault chỉ mã hóa những dữ liệu được quản lý bằng Vault lúc lưu trữ; cần bảo vệ riêng backend fact cache |

**`no_log: true` chỉ giới hạn hiển thị output của task theo hành vi Ansible; nó không mặc nhiên ngăn fact cache ghi dữ liệu.** Nếu giá trị không nên tồn tại trong cache, phải xử lý tại nguồn thu thập hoặc thiết kế lại cách lưu trữ, chứ không chỉ che nó khỏi màn hình.

Khi dùng cache trong CI, tránh để thư mục cache nằm trong workspace được upload thành artifact hoặc được chia sẻ ngoài phạm vi dự án. Nếu dùng host snapshot phục vụ kiểm toán, hãy lưu bản đã được lọc và phân quyền trong hệ thống chuyên dụng; không công khai toàn bộ `ansible_facts`.

## 9. Vận hành cache và kiểm tra sự cố

### 9.1. Checklist trước khi bật cache trên nhiều host

1. Xác định facts nào playbook thật sự sử dụng, yêu cầu độ mới và nhóm host áp dụng.
2. Chọn backend phù hợp với vòng đời control node/runner; thiết kế cách tách staging và production.
3. Bật `fact_caching`, đặt `fact_caching_timeout` và chọn `gathering` có chủ đích.
4. Kiểm tra Ansible đang đọc đúng `ansible.cfg` và có quyền ghi cache.
5. Chạy gather trong môi trường thử, quan sát lần chạy tiếp theo rồi xác minh dữ liệu hết hạn hoặc chủ động refresh.
6. Review dữ liệu được ghi và log để xác nhận không lưu secrets; thiết lập quyền file/backend và retention.
7. Với task quan trọng, thêm bước gather/verify phù hợp ngay trước khi ra quyết định thay đổi hạ tầng.

### 9.2. Chẩn đoán khi facts không như mong đợi

| Triệu chứng | Nguyên nhân có thể | Kiểm tra |
| --- | --- | --- |
| Mỗi lần chạy đều `Gathering Facts` | Chưa bật `gathering = smart`, không có cache hợp lệ hoặc TTL hết hạn | `ansible-config dump --only-changed`, đường dẫn cache, policy gather |
| `gather_facts: false` nhưng vẫn thấy facts | Cache cũ, facts đã thu trong play trước hoặc được cấp bởi nguồn khác | Kiểm tra lúc gather gần nhất, đặt điều kiện yêu cầu dữ liệu mới |
| `ansible_facts['os_family'] is undefined` | Chưa gather, cache trống/hết hạn, facts subset quá hẹp | Chạy `setup` phù hợp, kiểm tra host/interpreter |
| Chạy trên CI không thấy cache từ lần trước | Runner mới, đường dẫn cache không được giữ hoặc khác account | Kiểm tra volume và danh tính runner, quyền ghi đọc |
| Hai control node báo facts khác nhau | Snapshot ở hai backend/TTL khác nhau, phiên bản plugin hoặc quyền khác nhau | Đối chiếu config, thời điểm gather và nguồn facts |
| Mạng/đĩa đã đổi nhưng facts vẫn cũ | Sử dụng snapshot cache hoặc facts từ bước gather trước thay đổi | Gather lại subset liên quan, kiểm tra trạng thái thật |
| `clear_facts` xong nhưng tên biến từ `set_fact` vẫn có | Host variable độ ưu tiên cao vẫn tồn tại trong lần chạy | Phân biệt hai bản của `set_fact cacheable`; kiểm tra lại ở lần chạy mới |
| Cache không ghi được | Path thiếu, permission, disk đầy, plugin chưa cài hoặc cấu hình sai | Kiểm tra `fact_caching_connection`, backend, account và lỗi runtime |
| Secret xuất hiện trong cache dù task có `no_log` | `no_log` không điều khiển việc lưu facts | Xóa và thu hồi dữ liệu lộ theo quy trình; hạn chế nguồn gather/caching |

### 9.3. Chỉ số nên theo dõi

- **Thời gian fact gathering** theo host và tổng thời gian play: có giảm sau khi bật cache không?
- **Tỉ lệ cache hit/miss và số lần hết hạn** nếu backend/plugin cung cấp metric; nếu không, đo gián tiếp thời gian gather và số host cần thu thập.
- **Tuổi facts** so với yêu cầu nghiệp vụ và thời điểm thay đổi máy.
- **Tỷ lệ task lỗi vì facts thiếu hoặc sai**: `undefined`, sai OS hoặc sai địa chỉ mạng.
- **Dung lượng/permission của backend** và số host có bản ghi đã hết hạn.

Không phải plugin nào cũng tự xuất tuổi snapshot hay hit/miss. Nếu cần cam kết độ mới, phải ghi telemetry bổ sung và có quy trình kiểm chứng.

## 10. Bài tập tự kiểm tra

**Tình huống:** Một nhóm có 50 máy Linux. Control node dùng `jsonfile` với `fact_caching_timeout = 7200` và `gathering = smart`. Lúc 10:00 hệ thống gather facts của tất cả host; lúc 10:30 một máy tăng RAM và thay đổi địa chỉ mạng. Một job khác chạy lúc 11:00 trên nhóm đó.

1. Job lúc 11:00 có chắc nhìn thấy RAM và IP mới không? Vì sao?
2. Nếu muốn task quyết định theo RAM mới nhất trước khi thay đổi cấu hình, nên thêm bước gì?
3. Tại sao `gather_facts: false` không bảo đảm `ansible_facts` rỗng?
4. Sự khác nhau giữa `ansible-playbook --flush-cache` và `ansible-inventory --flush-cache` là gì?
5. Nếu role chạy `set_fact: {cacheable: true}` với một biến API token, vấn đề có thể phát sinh ở đâu? `no_log: true` có giải quyết triệt để không?
6. Vì sao runner CI tạo container mới mỗi lần có thể không thấy cache dù đã cấu hình `jsonfile`?

**Gợi ý đáp án:** (1) Không, cache đang còn TTL và chính sách `smart` có thể bỏ qua gather. (2) Gather lại subset phù hợp bằng `setup`, kiểm tra giá trị/điều kiện quan trọng trước thay đổi. (3) Facts có thể đã có từ cache hoặc play trước. (4) Tùy chọn playbook hướng đến fact cache; tùy chọn inventory hướng đến thao tác làm mới nguồn inventory, hai loại dữ liệu khác nhau. (5) Token có thể bị lưu xuống backend; `no_log` chỉ giảm hiển thị output, cần bỏ dữ liệu nhạy cảm khỏi cache và bảo vệ nguồn/backend. (6) Filesystem trong container không tồn tại sau job nếu không có volume/artifact cache được quản lý an toàn.

## Tài liệu tham khảo

- [Ansible — Caching facts](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_vars_facts.html#caching-facts)
- [Ansible — Cache plugins](https://docs.ansible.com/projects/ansible/latest/plugins/cache.html)
- [Ansible — ansible.builtin.jsonfile cache plugin](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/jsonfile_cache.html)
- [Ansible — ansible.builtin.setup module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/setup_module.html)
- [Ansible — ansible.builtin.meta module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/meta_module.html)
- [Ansible — ansible.builtin.set_fact module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/set_fact_module.html)
- [Ansible — Ansible configuration settings](https://docs.ansible.com/projects/ansible/latest/reference_appendices/config.html)
