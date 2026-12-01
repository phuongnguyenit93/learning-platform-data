# Quản lý cache inventory và độ mới của dữ liệu trong Ansible

## 1. Mục tiêu và tình huống thực tế

Trong hạ tầng có nhiều máy được tạo và hủy tự động, một tệp inventory cố định rất dễ lỗi thời. Ansible có thể lấy danh sách host, group và biến liên quan trực tiếp từ nguồn ngoài như AWS EC2, Azure, OpenStack, VMware, NetBox hoặc hệ thống quản lý tài sản thông qua **dynamic inventory plugin**. Tuy nhiên, truy vấn API mỗi lần chạy có thể chậm, chịu giới hạn số request, tạo chi phí hoặc thất bại tạm thời. Cache inventory giúp giảm số lần truy vấn, nhưng đồng thời tạo nguy cơ **Ansible đang làm việc với danh sách máy của một thời điểm trước đó**.

Ví dụ: một nhóm máy ứng dụng có sáu instance lúc 09:00. Tới 09:02, hệ thống autoscaling xóa một instance và tạo hai instance mới. Nếu Ansible vẫn dùng snapshot inventory được cache ở 09:00, playbook có thể tiếp tục cố kết nối đến instance đã bị xóa và chưa biết hai instance mới. Tối ưu tốc độ truy vấn vì vậy phải đi cùng yêu cầu về **độ mới dữ liệu (freshness)**.

Sau bài học, người học có thể:

- Phân biệt dữ liệu inventory động với facts thu thập từ máy đích và nhận biết các lớp cache có thể tồn tại.
- Cấu hình một inventory plugin hỗ trợ cache, chọn backend lưu trữ và thời hạn TTL.
- Giải thích cache hit, cache miss, hết hạn, làm mới và trường hợp API chưa phản ánh thay đổi.
- Sử dụng các cách kiểm tra inventory, chủ động làm mới hoặc vô hiệu hóa cache phù hợp với plugin.
- Thiết lập quy trình an toàn khi inventory có thể bị cũ, thiếu host, chứa host đã xóa hoặc khác nhau giữa các control node.

**Nguyên tắc:** cache là một bản sao dữ liệu để tăng hiệu năng, không phải nguồn sự thật duy nhất. Tùy vào tác vụ, kiểm tra độ mới inventory trước khi chạy có thể quan trọng hơn tiết kiệm một vài lệnh gọi API.

## 2. Ansible thực sự đang cache những gì?

### 2.1. Nguồn dữ liệu và các lớp cache

```mermaid
flowchart TD
    S["Nguồn sự thật: cloud API, CMDB, NetBox, hệ thống quản lý VM"]
    I["Inventory plugin chạy trên control node"]
    C{"Cache inventory còn dùng được?"}
    H["Cache hit: dùng snapshot đang lưu"]
    M["Cache miss/hết hạn/refresh: gọi API"]
    W["Lưu snapshot mới theo chính sách cache"]
    N["Tạo host, group và hostvars trong Ansible"]
    P["Chọn hosts cho playbook"]
    F["Kết nối máy đích, thu thập facts khi cần"]
    FC["Fact cache (nếu cấu hình riêng)"]
    S --> M --> W --> N
    I --> C
    C -- "Có" --> H --> N
    C -- "Không" --> M
    N --> P --> F --> FC
```

Sơ đồ là mô hình điển hình của **plugin có hỗ trợ caching**. Mỗi inventory plugin có thể xử lý API, key cache, lỗi và refresh khác nhau. Không phải inventory plugin nào cũng hỗ trợ cache, và một **inventory script tự viết** có thể có lớp cache riêng nằm ngoài khả năng điều khiển trực tiếp của Ansible.

| Loại dữ liệu | Nội dung | Ai tạo ra? | Khi nào có thể cũ? |
| --- | --- | --- | --- |
| **Inventory source data** | Danh sách VM/instance, tag, group, IP, metadata để kết nối | Inventory plugin/script gọi cloud API hoặc CMDB | Sau khi tạo/xóa/đổi tag/IP mà bản cache chưa được làm mới |
| **Host/group variables** | Biến do plugin suy ra từ metadata hoặc do `group_vars`, `host_vars` cấp | Inventory plugin, vars plugins và các nguồn biến | Khi metadata đổi, hoặc nguồn biến khác có vòng đời/cơ chế cache riêng |
| **Gathered facts** | Hệ điều hành, network interfaces, package facts... | `setup` hoặc fact-gathering modules chạy trên máy đích | Khi trạng thái máy thay đổi sau lần gather gần nhất |
| **Thông tin DNS/kết nối** | Phân giải DNS, phiên SSH, token xác thực... | Hệ điều hành, client SDK, connection plugin | Có thể lỗi thời độc lập với inventory |

**Inventory cache khác fact cache.** Inventory cache giúp không phải hỏi lại nguồn danh sách host; fact cache lưu kết quả thông tin thu thập từ từng host. Xóa hoặc làm mới fact cache **không bảo đảm** đã nạp danh sách instance mới từ cloud, và làm mới inventory **không tự cập nhật mọi facts** của máy đích.

### 2.2. Cache trong bộ nhớ và cache bền vững

Ansible cung cấp nhiều cache plugin:

- `ansible.builtin.memory` lưu dữ liệu trong bộ nhớ của **lần thực thi hiện tại**. Lần chạy Ansible mới không thể dựa vào cache này để tái sử dụng dữ liệu giữa các process.
- `ansible.builtin.jsonfile` lưu dữ liệu trong tệp, cho phép tái sử dụng giữa các lần chạy nếu đường dẫn, quyền truy cập và thời hạn cache phù hợp.
- Một số cache plugin khác có thể dùng hệ lưu trữ tập trung như cơ sở dữ liệu hoặc dịch vụ key–value; tính bền vững, chia sẻ và cách hết hạn phụ thuộc plugin cụ thể.

Đối với inventory, **caching mặc định không được bật**; mặc định của lựa chọn backend thường là memory nếu không chỉ rõ backend khác. Muốn tái sử dụng dữ liệu inventory giữa các job, cần bật cache ở plugin hỗ trợ và dùng backend tồn tại qua các job. Trong CI tạo runner mới cho mỗi job, cache lưu trong filesystem tạm có thể không tồn tại đến lần chạy tiếp theo.

## 3. Thiết kế thời hạn cache theo độ mới cần thiết

### 3.1. TTL là giới hạn sử dụng một snapshot, không phải thời điểm dữ liệu đổi

**TTL (time to live)** là thời hạn cache còn được coi là hợp lệ theo cơ chế của cache plugin. Ví dụ `cache_timeout: 300` nghĩa là thời hạn cấu hình là **300 giây (5 phút)**. Khi cache còn hạn, inventory plugin có thể lấy dữ liệu đã lưu. Khi cache hết hạn hoặc không tồn tại, plugin có thể truy vấn lại nguồn và tạo snapshot mới.

Giả sử ở 10:00:00, Ansible truy vấn và lưu 20 host. Một máy bị xóa lúc 10:01:00; đến 10:03:00 playbook khác có thể vẫn thấy tên host cũ. Sau khi hết hạn và truy vấn nguồn thành công, snapshot có thể mới hơn. Tuy nhiên:

- TTL không phải cam kết rằng dữ liệu mới sẽ có mặt **ngay sau tối đa 300 giây**. API nguồn có thể phản ánh thay đổi chậm, yêu cầu truy vấn bị lỗi, hoặc job không chạy lần nào để kích hoạt tải dữ liệu mới.
- Nếu plugin/script có nhiều lớp cache hoặc chính cloud/CMDB trả về dữ liệu cập nhật chậm, thời gian cũ thực tế có thể lớn hơn TTL.
- TTL là cấu hình của backend/plugin, không đồng nghĩa với thời hạn máy đích sẽ còn tồn tại hay kết nối được.

### 3.2. Cân bằng độ mới, chi phí và độ ổn định

| Loại tác vụ | Xu hướng TTL phù hợp | Lý do |
| --- | --- | --- |
| Tìm host mới cho autoscaling hoặc triển khai khẩn | Ngắn, có thể yêu cầu refresh trước job | Host thay đổi liên tục, bỏ sót máy mới ảnh hưởng phạm vi triển khai |
| Cấu hình thường kỳ cho một cụm tương đối ổn định | Trung bình, dựa trên số request và yêu cầu vận hành | Giảm áp lực API mà vẫn nạp thay đổi trong thời gian phù hợp |
| Báo cáo ít nhạy về thời gian | Dài hơn nếu nghiệp vụ cho phép | Ưu tiên tốc độ và chi phí truy vấn |
| Thu hồi quyền, xử lý sự cố, khắc phục khẩn cấp | Kiểm tra lại trực tiếp nguồn và danh sách đích đã xác minh | Không nên phụ thuộc vào snapshot có thể bỏ sót host hoặc chứa host đã xóa |

**Cách chọn TTL:** bắt đầu bằng yêu cầu nghiệp vụ “dữ liệu inventory được phép cũ tối đa bao lâu?”, rồi đo thời gian gọi API, giới hạn request, số lượng host thay đổi và thời gian lan truyền cập nhật của nguồn. Ví dụ với cụm staging thay đổi thường xuyên, nhóm có thể thử TTL **300 giây** rồi hiệu chỉnh dựa trên số liệu. Con số này là ví dụ cấu hình, không phải giá trị tối ưu áp dụng cho mọi tổ chức.

Nếu yêu cầu độ mới rất nghiêm ngặt, nên kiểm tra inventory trực tiếp trước lần chạy quan trọng thay vì chỉ giảm TTL xuống mức rất thấp; giảm TTL quá mức có thể tạo tải API và lỗi rate limit.

## 4. Ví dụ: bật cache cho dynamic inventory AWS EC2

Giả sử control node đã cài Ansible, collection `amazon.aws` và các SDK Python mà phiên bản collection đó yêu cầu. Người chạy có quyền **chỉ đọc mô tả EC2** trong tài khoản/phạm vi được phép thông qua IAM role hoặc cơ chế credentials phù hợp. Ví dụ sử dụng region `ap-southeast-1` và những instance có tag `Environment=staging`.

### 4.1. Tệp inventory plugin

Tạo tệp `inventories/staging.aws_ec2.yml`. Tên này kết thúc bằng `aws_ec2.yml` theo quy tắc nhận diện nguồn của plugin `amazon.aws.aws_ec2`:

```yaml
---
plugin: amazon.aws.aws_ec2
regions:
  - ap-southeast-1
filters:
  instance-state-name: running
  "tag:Environment": staging

cache: true
cache_plugin: ansible.builtin.jsonfile
cache_connection: /var/tmp/ansible-inventory-project-a
cache_prefix: project_a_ec2_
cache_timeout: 300
```

Các tham số có ý nghĩa:

| Khóa | Mục đích |
| --- | --- |
| `plugin` | Chọn inventory plugin thực hiện việc lấy host từ EC2. |
| `regions` và `filters` | Thu hẹp tài nguyên được truy vấn; kết quả sẽ không có host nằm ngoài các điều kiện lọc. |
| `cache: true` | Bật caching dữ liệu inventory source **nếu plugin hỗ trợ**. |
| `cache_plugin` | Chọn backend; `jsonfile` để cache có khả năng tồn tại qua các lần chạy. |
| `cache_connection` | Đường dẫn thư mục dữ liệu cache của backend `jsonfile`, trên control node. |
| `cache_prefix` | Tiền tố khóa/tệp cache để giảm nguy cơ va chạm giữa nguồn/cấu hình khác nhau. |
| `cache_timeout` | TTL, tính bằng giây; `300` tương đương năm phút. |

Đường dẫn cache phải được chuẩn bị trong môi trường chạy với quyền ghi cho tài khoản chạy Ansible và quyền đọc hạn chế. Ví dụ dưới đây minh họa thao tác trên **control node Linux**; trong CI/container nên chọn đường dẫn thuộc workspace hoặc volume riêng:

```bash
mkdir -p /var/tmp/ansible-inventory-project-a
chmod 700 /var/tmp/ansible-inventory-project-a
ansible-inventory -i inventories/staging.aws_ec2.yml --graph
```

Kết quả `--graph` thể hiện các host và group mà Ansible thực sự nhìn thấy sau khi xử lý plugin. Việc truy vấn ra host **không đồng nghĩa** control node đã có SSH/WinRM hoặc đường mạng đến các host đó. Nếu EC2 đang dùng địa chỉ private IP, control node cần chạy trong mạng có tuyến phù hợp hoặc thông qua jump host/VPN.

> **Giới hạn của ví dụ:** cú pháp trên dành cho `amazon.aws.aws_ec2`, không thể sao chép nguyên cho mọi inventory plugin. Tên tùy chọn, yêu cầu SDK, cache backend và điều kiện lọc phải được kiểm tra theo phiên bản collection đang chạy.

### 4.2. Cấu hình cache tại cấp `ansible.cfg`

Khi plugin hỗ trợ, có thể cấu hình chung trong `ansible.cfg` thay vì lặp lại toàn bộ tham số cho từng nguồn:

```ini
[inventory]
cache = true
cache_plugin = ansible.builtin.jsonfile
cache_connection = /var/tmp/ansible-inventory-project-a
cache_prefix = project_a_
cache_timeout = 300
```

Đây là **phương án thay thế**, không cần sử dụng đồng thời với toàn bộ các tham số cache trong tệp YAML của phần 4.1. Tùy plugin, tùy chọn ngay trong tệp nguồn có thể ghi đè mặc định chung. Một số plugin còn có thể nhận thiết lập qua biến môi trường, ví dụ `ANSIBLE_INVENTORY_CACHE` hoặc `ANSIBLE_INVENTORY_CACHE_TIMEOUT`. Khi gỡ lỗi, cần kiểm tra cấu hình thực sự có hiệu lực thay vì chỉ nhìn một file.

Có thể xem tùy chọn plugin và backend đang được hỗ trợ bằng:

```bash
ansible-doc -t inventory amazon.aws.aws_ec2
ansible-doc -t cache ansible.builtin.jsonfile
ansible-config dump --only-changed
```

**Tách inventory cache và fact cache:** nếu không cấu hình backend inventory riêng, Ansible có thể sử dụng backend fact cache đã thiết lập. Việc chia sẻ backend gây khó phân biệt và có thể làm một thao tác flush ảnh hưởng cả facts. Với môi trường vận hành, nên cân nhắc dùng đường dẫn/backend riêng cho inventory và facts.

## 5. Cache hit, cache miss, hết hạn và refresh

### 5.1. Hiểu các đường đi

| Tình huống | Hành vi thường gặp của plugin hỗ trợ cache | Điều nên kiểm tra |
| --- | --- | --- |
| Lần chạy đầu chưa có cache | Plugin truy vấn nguồn, tạo inventory và lưu kết quả nếu bật cache. | Credentials, số lượng host, thời gian API và khả năng ghi cache. |
| Cache còn hiệu lực | Plugin có thể trả về kết quả đã lưu để tránh truy vấn API. | Snapshot có quá cũ so với tác vụ sắp làm hay không. |
| Cache hết hạn hoặc key cache không còn | Plugin thường phải hỏi lại nguồn. | API có truy cập được không, dữ liệu mới có đúng bộ lọc không. |
| Chủ động yêu cầu làm mới | Inventory được nạp lại; plugin phải hỗ trợ cơ chế refresh tương ứng mới bảo đảm bỏ qua bản cache cũ. | Đối chiếu với nguồn sự thật và log truy vấn. |
| API lỗi khi cache hết hạn | Hành vi tùy plugin: có thể báo lỗi, có thể có chính sách dùng dữ liệu cũ riêng. | Không tự giả định hệ thống chắc chắn fallback thành công. |

**Cache miss không phải lỗi**: đó là lúc Ansible phải lấy dữ liệu mới. **Cache hit không phải bảo đảm dữ liệu đúng**: chỉ cho biết một bản đã lưu được sử dụng theo chính sách của cache.

### 5.2. Kiểm tra và yêu cầu làm mới từ CLI

Với nguồn `inventories/staging.aws_ec2.yml`:

```bash
# Xem snapshot mà inventory đang cung cấp
ansible-inventory -i inventories/staging.aws_ec2.yml --graph

# Yêu cầu làm mới cache trong phạm vi lệnh inventory
ansible-inventory -i inventories/staging.aws_ec2.yml --flush-cache --graph

# Xem các host và biến sau khi refresh (chỉ ở nơi log được bảo vệ)
ansible-inventory -i inventories/staging.aws_ec2.yml --list
```

Tùy phiên bản Ansible và inventory plugin, `--flush-cache` giúp ép xử lý refresh/bỏ qua cache hiện có; **cần xác nhận plugin đang dùng có tuân thủ yêu cầu refresh hay không**. Tùy backend, flush cũng có thể tác động đến các dữ liệu khác nếu dùng chung kho lưu trữ, đặc biệt khi inventory cache và fact cache chia sẻ backend. Không nên xem lệnh này là “xóa riêng đúng một host” trong mọi môi trường.

Khi vận hành thật, chạy lệnh refresh có chủ đích, ghi nhận thời điểm, tập host trước/sau, số host tăng/giảm và kiểm tra các thay đổi lớn với hệ thống nguồn. Tránh lưu output `--list` ra log công khai vì hostvars có thể chứa địa chỉ nội bộ, tag, metadata hoặc dữ liệu nhạy cảm.

### 5.3. `meta: refresh_inventory` trong playbook

Một playbook có thể yêu cầu Ansible nạp lại inventory bằng meta action:

```yaml
- name: Làm mới danh sách máy sau bước cấp phát
  ansible.builtin.meta: refresh_inventory
```

Action này yêu cầu thực thi lại nguồn inventory, phù hợp khi các bước trước vừa cấp phát hoặc xóa máy. Tuy nhiên có hai giới hạn:

1. **Không thay đổi tập host đang được play hiện tại lặp qua.** Muốn chạy các máy mới được phát hiện, thường cần một **play tiếp theo** chọn lại host pattern tương ứng, hoặc cách điều phối riêng phù hợp.
2. **Không thể tự xóa cache nội bộ của một script bên ngoài** nếu script đó không cung cấp cơ chế làm mới cho Ansible. Với inventory plugin hỗ trợ cache chuẩn, cơ chế refresh có thể yêu cầu plugin bỏ qua cache; phải kiểm tra cách plugin triển khai.

Đừng nhầm `refresh_inventory` với `meta: clear_facts`: hành động thứ hai giải quyết facts của các host liên quan, không có mục đích cập nhật danh sách máy từ cloud. Tương tự, các biến do vars plugin tải riêng có thể có vòng đời cache khác và không chắc được cập nhật chỉ nhờ refresh inventory.

### 5.4. Nếu phải xóa cache theo nguồn

Khi cache lỗi hoặc cấu hình lọc đã thay đổi, có thể cần xóa những entry cũ. Ưu tiên API/lệnh refresh chính thức của inventory plugin hoặc quy trình tạo mới backend cache của dự án. Không tự sửa cấu trúc JSON/key cache nội bộ, vì định dạng và cách đặt tên có thể thay đổi theo phiên bản plugin.

Nếu định thay hoặc xóa một thư mục cache, trước hết phải **xác nhận đúng đường dẫn, môi trường, chủ sở hữu và dữ liệu đang dùng chung**; thao tác xóa mù có thể ảnh hưởng job khác hoặc xóa cả fact cache. Các runner/volume được tách riêng theo dự án giúp đơn giản hóa xử lý này.

## 6. Độ mới dữ liệu còn phụ thuộc chính nguồn API

Xét trường hợp một VM được tạo ở thời điểm T0 nhưng cloud API chỉ trả về VM đó ở T0 + 20 giây. Nếu chạy inventory refresh ngay tại T0 + 5 giây, snapshot “mới lấy” vẫn có thể chưa chứa VM. Do đó cần phân biệt:

- **Thời điểm thay đổi thực tế**: VM được tạo/xóa hoặc tag thay đổi.
- **Thời điểm nguồn dữ liệu nhìn thấy thay đổi**: API đã phản ánh thông tin mới.
- **Thời điểm Ansible lấy snapshot**: plugin thực hiện truy vấn API thành công.
- **Thời điểm hết hạn cache**: một lần đọc sau đó có thể không còn dùng snapshot cũ.
- **Thời điểm playbook bắt đầu dùng host**: trong lần chạy đang diễn ra, host đã chọn không tự được thay thế liên tục bởi các snapshot mới.

Ví dụ, hai job dùng cùng một nguồn API nhưng chạy từ hai control node với cache riêng có thể nhìn thấy **hai tập host khác nhau**, ngay cả khi chạy gần như đồng thời. Nếu dùng cache bền vững chung, phải kiểm soát quyền truy cập, prefix/key, TTL và tình huống nhiều job cùng cập nhật dữ liệu. Nếu mỗi runner dùng cache riêng, hãy chấp nhận và đo chênh lệch hoặc buộc refresh ở điểm cần tính nhất quán.

**Hệ quả thực hành:** không kết luận một host đã bị xóa chỉ vì nó không có trong một snapshot; ngược lại, một host xuất hiện trong snapshot không bảo đảm nó còn chạy hoặc còn có thể kết nối ở thời điểm task thực thi.

## 7. Kiểm soát an toàn trước khi thao tác lên nhiều máy

### 7.1. Kiểm chứng phạm vi và tránh chạy nhầm

Trước một thay đổi quan trọng:

```bash
# Xem group và máy theo inventory đã được xử lý
ansible-inventory -i inventories/staging.aws_ec2.yml --graph

# Xem các máy mà playbook thực sự định tác động
ansible-playbook -i inventories/staging.aws_ec2.yml site.yml --list-hosts

# Kiểm tra cú pháp, chưa kết nối hoặc thay đổi managed node
ansible-playbook -i inventories/staging.aws_ec2.yml site.yml --syntax-check

# Xem trước các thay đổi nếu các module hỗ trợ check/diff
ansible-playbook -i inventories/staging.aws_ec2.yml site.yml --check --diff
```

`--list-hosts` chỉ xác minh phạm vi chọn host, chưa chứng minh mọi host đều còn tồn tại hay kết nối được. `--check` và `--diff` cũng có giới hạn tùy module, và không thay thế được thử nghiệm có kiểm soát. Với production, cần quy trình review danh sách đích, giới hạn phạm vi (`--limit`), chạy theo đợt (`serial`) và xác minh dịch vụ sau khi chạy khi phù hợp.

### 7.2. Guardrail với số host dự kiến

Nếu plugin tạo group `app` (được cấu hình riêng từ tag hoặc thuộc tính nguồn) và nhóm kỳ vọng **ít nhất hai máy**, có thể đặt kiểm tra trước play triển khai:

```yaml
---
- name: Xác nhận inventory đủ điều kiện trước triển khai
  hosts: localhost
  gather_facts: false
  vars:
    minimum_app_hosts: 2
  tasks:
    - name: Bảo đảm inventory có đủ máy thuộc app
      ansible.builtin.assert:
        that:
          - (groups.get('app', []) | length) >= minimum_app_hosts
        fail_msg: "Nhóm app có quá ít host; kiểm tra nguồn dữ liệu, bộ lọc và cache."

- name: Triển khai cho nhóm app đã kiểm tra
  hosts: app
  serial: 1
  tasks:
    - name: Kiểm tra kết nối và Python trên máy đích
      ansible.builtin.ping:
```

Đây là mẫu **ngưỡng số lượng** chứ chưa phải bảo đảm đầy đủ về tính đúng đắn của danh sách. Nếu nhóm có thể autoscale về một máy hợp lệ, điều kiện phải được điều chỉnh theo chính sách vận hành. Quan trọng hơn, group `app` phải tồn tại theo cấu hình plugin; ví dụ `aws_ec2` ở phần 4 chưa tạo group này vì chưa khai báo quy tắc group từ tag.

Nếu thực sự cần chắc chắn có **đúng** các máy dự kiến, hãy đối chiếu các ID hoặc tag/metadata của host từ nguồn đáng tin và yêu cầu xác nhận với những thay đổi vượt ngưỡng, thay vì chỉ đếm.

### 7.3. Chỉ số nên quan sát

| Chỉ số | Cách đo | Dấu hiệu cảnh báo |
| --- | --- | --- |
| **Tuổi snapshot** | Thời gian kể từ lần lấy inventory mới **thành công** (ghi nhận bên ngoài nếu plugin không công bố) | Vượt yêu cầu độ mới của nghiệp vụ |
| **Tỉ lệ cache hit/miss** | Log/metrics backend hoặc plugin hỗ trợ | Tăng miss đột ngột, mất lợi ích cache |
| **Thời gian tải inventory** | Thời gian chạy `ansible-inventory`/telemetry | API chậm, quá nhiều request, cache không hoạt động |
| **Lỗi truy vấn API** | Logs có kiểm soát, metric lỗi 4xx/5xx/rate limit | Không làm mới được inventory hoặc thiếu dữ liệu |
| **Chênh lệch số host** | So snapshot đã kiểm tra với lần trước và với nguồn | Mất đột ngột cả group, tăng host bất thường |
| **Unreachable trong playbook** | `PLAY RECAP`/callback logs | Có host cũ, mạng thay đổi hoặc biến kết nối sai |

Không phải inventory cache plugin nào cũng tự xuất metric thời điểm truy vấn thành công, tỉ lệ hit hoặc age. Muốn có SLA độ mới, có thể ghi những tín hiệu này trong pipeline điều phối bên ngoài mà không thay đổi code plugin.

## 8. Cách xử lý khi inventory không phản ánh hạ tầng thật

| Dấu hiệu | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| Tạo VM mới nhưng `--graph` chưa thấy | Cache còn hạn, API chưa nhất quán, bộ lọc tag/region chưa khớp | Kiểm tra VM và tag ở nguồn, thời điểm đồng bộ, yêu cầu refresh rồi so sánh |
| Máy đã xóa vẫn hiển thị | Snapshot cũ hoặc API chưa cập nhật | Kiểm tra TTL/cache key, làm mới và xác minh kết quả nguồn |
| Hai control node thấy số host khác nhau | Cache riêng, plugin/collection khác phiên bản, khác region/credentials | Đối chiếu tệp cấu hình, phiên bản, cache path và danh tính cloud |
| Cấu hình `cache: true` nhưng lần nào cũng gọi API | Backend chỉ dùng memory, path không bền vững, cache không ghi được, plugin không hỗ trợ | Đọc `ansible-doc`, kiểm tra backend/quyền và log, dùng runner lặp lại có kiểm soát |
| `--flush-cache` không thấy host mới | Plugin/script chưa hỗ trợ bỏ qua cache, hoặc nguồn API vẫn trả dữ liệu cũ | Kiểm tra plugin cụ thể và nguồn trực tiếp; không giả định đã refresh thành công |
| Lỗi API nhưng playbook vẫn có danh sách host | Có thể còn snapshot cũ hoặc job đang dùng inventory được nạp trước lỗi | Xác minh thời điểm lấy snapshot; thiết kế chính sách có cho phép dùng dữ liệu cũ hay không |
| Danh sách host đủ nhưng kết nối thất bại | IP/route/SSH/WinRM thay đổi, credential hết hạn, instance chưa sẵn sàng | Xem `ansible_host`, test kết nối, trạng thái VM và quyền truy cập |
| Cache chứa dữ liệu dự án/môi trường khác | Dùng chung path/prefix hoặc nguồn plugin bị cấu hình nhầm | Tách cache backend, prefix và quyền theo môi trường; kiểm tra cấu hình thực dùng |

Một lỗi rất dễ gây nhầm lẫn là **nhìn thấy ít host rồi cho rằng nguyên nhân luôn là TTL**. Inventory plugin còn có các bộ lọc region, instance state, tag, hostname, quyền IAM và quy tắc group. Cần kiểm tra tuần tự **nguồn dữ liệu → bộ lọc và quyền → cache → inventory Ansible → kết nối máy đích**.

## 9. Bảo mật và vận hành cache lâu dài

- **Giới hạn quyền truy cập:** cache có thể lưu hostname, private IP, tag và các biến host; cấp quyền chỉ cho tài khoản/job cần dùng.
- **Không lưu credential thô vào inventory hoặc cache tùy tiện:** sử dụng IAM role, workload identity hoặc cơ chế xác thực an toàn của SDK. Vault bảo vệ bí mật khi lưu trữ, nhưng không thay thế kiểm soát truy cập vào cache.
- **Tách môi trường:** production, staging và các tài khoản cloud nên có backend/namespace hoặc prefix rõ ràng; không dùng một cache path toàn hệ thống cho nhiều nhóm thiếu phân quyền.
- **Chính sách lưu trữ:** backend bền vững cần có cách hết hạn, dọn dẹp, sao lưu khi phù hợp và xử lý filesystem đầy; chỉ xóa sau khi xác định phạm vi và ảnh hưởng tới job khác.
- **Xác minh khi nâng cấp:** phiên bản `ansible-core`, collection và cache plugin có thể đổi cách tạo cache key hoặc xử lý cấu hình; nên thử trên bản dữ liệu đại diện.
- **Tránh log metadata nhạy cảm:** sử dụng `--graph` khi chỉ cần danh sách; `--list` và `--host` có thể lộ hostvars. Quản lý nơi lưu log và mức verbosity.

Trong automation pipeline, cần mô tả rõ **khi nào chấp nhận snapshot còn hạn** và **khi nào bắt buộc truy vấn lại nguồn**. Ví dụ: job báo cáo hàng giờ có thể dùng cache có TTL phù hợp; job thu hồi quyền hoặc triển khai vào fleet vừa autoscale cần xác nhận inventory mới hơn trước khi chạy.

## 10. Bài tập thực hành

**Tình huống:** Lúc 14:00, inventory plugin lưu 12 instance với `cache_timeout: 600`. Lúc 14:03, hệ thống xóa hai instance và tạo thêm ba instance. Một job mới chạy lúc 14:05; job tiếp theo chạy lúc 14:12. Giả định plugin và backend tuân thủ TTL, không có refresh chủ động, API hoạt động và phản ánh dữ liệu mới trước 14:12.

1. Job lúc 14:05 có thể nhìn thấy bao nhiêu host? Vì sao?
2. Job lúc 14:12 dự kiến nhìn thấy bao nhiêu host, nếu bộ lọc không đổi? Số lượng này có bảo đảm kết nối thành công không?
3. Nếu lúc 14:06 cần deploy ngay tới những instance mới, nên dùng thao tác kiểm chứng và refresh nào?
4. Tại sao `meta: refresh_inventory` không tự bổ sung host mới vào danh sách đang chạy của play hiện tại?
5. Khi dùng cache `jsonfile` cho inventory và facts chung backend, điều gì cần kiểm tra trước khi thực hiện flush?
6. Cần thêm những tín hiệu gì để phân biệt “cache đã cũ” với “nguồn API chưa trả về instance mới”?

**Gợi ý đáp án:** (1) Có thể vẫn thấy 12 host ở snapshot 14:00, vì 14:05 vẫn trong TTL 600 giây. (2) Dự kiến có 13 host (12 − 2 + 3) nếu truy vấn mới thành công, nhưng kết nối còn phụ thuộc trạng thái máy, mạng và quyền. (3) Kiểm tra danh sách nguồn, yêu cầu refresh phù hợp như `ansible-inventory --flush-cache` với plugin hỗ trợ rồi đối chiếu `--graph`/`--list` trong môi trường bảo vệ log. (4) Tập host của play hiện tại đã được chọn; chạy play mới để chọn lại. (5) Xác minh backend/namespace và phạm vi tác động của flush vì có thể xóa cả facts. (6) Ghi thời điểm thay đổi tài nguyên, thời điểm API đã phản ánh thay đổi và thời điểm lần tải inventory mới thành công.

## Tài liệu tham khảo

- [Ansible — Inventory plugins](https://docs.ansible.com/projects/ansible/latest/plugins/inventory.html)
- [Ansible — Cache plugins](https://docs.ansible.com/projects/ansible/latest/plugins/cache.html)
- [Ansible — amazon.aws.aws_ec2 inventory plugin](https://docs.ansible.com/projects/ansible/latest/collections/amazon/aws/aws_ec2_inventory.html)
- [Ansible — ansible-inventory CLI](https://docs.ansible.com/projects/ansible/latest/cli/ansible-inventory.html)
- [Ansible — ansible.builtin.meta: refresh_inventory](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/meta_module.html)
- [Ansible — Developing dynamic inventory](https://docs.ansible.com/projects/ansible/latest/dev_guide/developing_inventory.html)
