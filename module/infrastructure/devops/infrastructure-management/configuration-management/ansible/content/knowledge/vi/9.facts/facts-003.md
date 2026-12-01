# Lựa chọn `gather_subset` và lọc thông tin cần thu thập trong Ansible

Khi chạy playbook quản lý nhiều máy, Ansible thường thu thập **facts** trước khi thực hiện các tác vụ. Facts cho biết hệ điều hành, kiến trúc CPU, thông tin mạng, ổ đĩa, môi trường Python hoặc trạng thái ảo hóa của từng máy. Chúng giúp playbook quyết định dùng trình quản lý gói nào, chọn template nào và áp dụng cấu hình phù hợp.

Tuy nhiên, không phải playbook nào cũng cần tất cả facts. Một tác vụ chỉ phân biệt Debian với Red Hat không cần quét đầy đủ các giao diện mạng và thiết bị lưu trữ. Trong hạ tầng lớn, việc thu thập quá nhiều dữ liệu có thể tăng thời gian chạy, tạo log khó đọc và làm lộ metadata không cần thiết.

Ansible cung cấp hai công cụ có mục đích khác nhau: **`gather_subset` chọn nhóm thông tin cần thu thập** và **`filter` lọc các khóa fact được trả về bởi module `ansible.builtin.setup`**. Bài học này hướng dẫn sử dụng hai công cụ đúng phạm vi để vận hành hạ tầng bằng playbook, inventory và biến Jinja2 nhất quán.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt tự động thu thập facts với gọi `ansible.builtin.setup` theo yêu cầu.
- Chọn `gather_subset` phù hợp, hiểu tác dụng của `all`, `min`, `!all` và `!min`.
- Dùng `filter` để chọn các khóa cấp đầu trong facts trả về, kể cả mẫu ký tự đại diện.
- Phân biệt **giảm lượng dữ liệu thu thập** và **giảm lượng dữ liệu hiển thị**.
- Truy cập facts đúng cách qua `ansible_facts`, kiểm tra trường thiếu và xử lý khác biệt giữa các hệ điều hành.
- Thực hành trên localhost, kiểm tra cấu hình và tránh đưa facts nhạy cảm vào log.

## 1. Facts là gì và được thu thập khi nào?

**Facts** là các dữ liệu được Ansible khám phá từ máy được quản lý, ví dụ:

| Nhóm thông tin | Fact thường gặp | Ứng dụng |
| --- | --- | --- |
| Hệ điều hành | `ansible_facts['distribution']`, `ansible_facts['os_family']` | Chọn gói và template phù hợp với Debian/Red Hat. |
| Phiên bản nền tảng | `ansible_facts['distribution_major_version']` | Áp dụng quy tắc tương thích theo phiên bản. |
| Hệ quản lý gói | `ansible_facts['pkg_mgr']` | Hỗ trợ chọn cách quản lý phần mềm. |
| Mạng | `ansible_facts['default_ipv4']`, `ansible_facts['interfaces']` | Nhận diện địa chỉ hoặc giao diện phục vụ cấu hình. |
| Tài nguyên phần cứng | `ansible_facts['memtotal_mb']`, `ansible_facts['devices']` | Tính dung lượng hoặc kiểm tra tài nguyên. |
| Ảo hóa | `ansible_facts['virtualization_type']` | Phân biệt các môi trường thực thi. |
| Python | `ansible_facts['python']` | Kiểm tra Python trên máy đích. |

Tên fact và dữ liệu có thể khác nhau tùy hệ điều hành, quyền của tài khoản kết nối, phiên bản Ansible và những chương trình hỗ trợ có mặt trên máy đích. Không nên giả định mọi host đều có toàn bộ khóa trong bảng.

### Tự động thu thập đầu play

Với phần lớn playbook dành cho máy POSIX, Ansible tự gọi cơ chế thu thập facts ở đầu mỗi play khi `gather_facts` được bật. Cơ chế `ansible.builtin.gather_facts` thường sử dụng module `ansible.builtin.setup` làm nguồn mặc định.

```yaml
---
- name: Kiem tra he dieu hanh
  hosts: web
  gather_facts: true
  tasks:
    - name: In ho he dieu hanh
      ansible.builtin.debug:
        msg: "OS family: {{ ansible_facts['os_family'] }}"
```

Khi play bắt đầu, Ansible cần kết nối và chạy bước lấy facts **trước khi** thực hiện task `debug`. Vì vậy, ngay cả một play chỉ hiển thị thông báo cũng có thể cần truy cập máy đích nếu bật `gather_facts`.

Nếu không cần facts, tắt thu thập tự động:

```yaml
- name: Chi hien thi ten inventory host
  hosts: web
  gather_facts: false
  tasks:
    - name: In ten host
      ansible.builtin.debug:
        msg: "{{ inventory_hostname }}"
```

`inventory_hostname` là một biến đặc biệt đến từ tên host trong inventory, không phụ thuộc vào bước lấy facts. Trong khi đó, `ansible_facts['os_family']` có thể chưa tồn tại nếu bạn tắt thu thập và chưa có fact được nạp từ nguồn khác.

### Gọi `setup` theo nhu cầu

Thay vì lấy facts lúc bắt đầu play, bạn có thể chỉ định rõ thời điểm và phạm vi thu thập bằng một task:

```yaml
- name: Lay thong tin he thong khi can
  hosts: web
  gather_facts: false
  tasks:
    - name: Thu thap facts duoc chon
      ansible.builtin.setup:
        gather_subset:
          - '!all'
          - '!min'
          - distribution
          - os_family

    - name: In phan loai he dieu hanh
      ansible.builtin.debug:
        msg: "{{ ansible_facts.get('os_family', 'khong-co-du-lieu') }}"
```

Task `setup` trả về facts và thông thường cập nhật biến `ansible_facts` cho host. Ví dụ chỉ yêu cầu nhóm phân phối hệ điều hành và OS family, thay vì tất cả thông tin có thể thu thập.

## 2. `gather_subset`: chọn nhóm facts cần lấy

`gather_subset` là **danh sách tên nhóm facts** mà cơ chế thu thập được yêu cầu lấy. Trên máy POSIX với `ansible.builtin.setup`, giá trị mặc định là `['all']`, nghĩa là thu thập các nhóm facts mà module hỗ trợ theo cấu hình mặc định.

Những nhóm thường dùng:

| Tên subset | Thông tin chính | Tình huống phù hợp |
| --- | --- | --- |
| `min` | Tập facts cơ bản tối thiểu của module. | Chỉ cần metadata nền tảng ở mức cơ bản. |
| `distribution`, `os_family` | Thông tin về bản phân phối và họ hệ điều hành. | Chọn tác vụ, template hoặc gói phù hợp hệ điều hành. |
| `pkg_mgr` | Trình quản lý gói phát hiện được. | Logic liên quan cài đặt phần mềm. |
| `network`, `interfaces`, `default_ipv4` | Thông tin mạng và các giao diện. | Cấu hình dịch vụ theo IP/giao diện. |
| `hardware`, `devices`, `mounts` | Phần cứng, thiết bị và phân vùng gắn kết. | Kiểm tra tài nguyên hoặc cấu hình ổ đĩa. |
| `virtual`, `virtualization_type` | Thông tin ảo hóa. | Phân biệt VM hoặc môi trường ảo hóa. |
| `python`, `python_version` | Python được phát hiện trên host. | Kiểm tra môi trường thực thi module. |
| `service_mgr` | Hệ quản lý dịch vụ, nếu phát hiện được. | Hỗ trợ thao tác dịch vụ. |
| `env` | Một phần biến môi trường của tiến trình trên host. | Chỉ khi thật sự cần chẩn đoán môi trường. |
| `local` | Custom facts ở `facts.d` theo cấu hình. | Đọc thông tin do tổ chức cung cấp. |

Danh sách đầy đủ gồm nhiều subset khác và có thể thay đổi theo phiên bản Ansible; tra `ansible-doc ansible.builtin.setup` khi cần. Một subset như `network` hoặc `hardware` **không tương ứng một khóa duy nhất**: nó có thể tạo nhiều khóa fact và phát sinh chi phí thu thập khác nhau giữa các hệ thống.

### 2.1. Cú pháp `all`, `!all` và `!min`

Đây là phần dễ hiểu nhầm nhất:

| `gather_subset` | Ý nghĩa đối với `setup` |
| --- | --- |
| Không khai báo hoặc `['all']` | Thu thập đầy đủ các nhóm facts mặc định mà module hỗ trợ. |
| `['!all']` | Bỏ phần lớn nhóm mở rộng, **vẫn thu thập subset tối thiểu** `min`. |
| `['!all', '!min']` | Loại cả tập `all` và `min`, không yêu cầu thu thập facts trong các tập mặc định. |
| `['!all', '!min', 'distribution', 'os_family']` | Chỉ yêu cầu các subset được liệt kê tường minh. |
| `['network', 'virtual']` | Chọn các nhóm mở rộng tương ứng, **cùng** subset tối thiểu theo quy tắc của module. |
| `['all', '!hardware', '!network']` | Lấy tập rộng nhưng loại các nhóm đã phủ định theo quy tắc subset của module. |

Khi muốn thực sự giới hạn thu thập cho một số nhóm nhỏ, nên dùng cả `'!all'` và `'!min'` rồi **bổ sung** các subset cần thiết. Chỉ dùng `'!all'` vẫn lấy tập tối thiểu và có thể chứa nhiều dữ liệu hơn dự định.

Trong YAML, các mục bắt đầu bằng dấu `!` **phải được đặt trong dấu nháy** để không bị parser YAML hiểu là ký hiệu tag.

```yaml
gather_subset:
  - '!all'
  - '!min'
  - distribution
  - os_family
```

Chú ý `'!all'` trong ví dụ là một **chuỗi tên subset**, không phải toán tử phủ định của Jinja2 và không liên quan đến host pattern trong inventory.

### 2.2. Chọn subset ở cấp play

`gather_subset` là một từ khóa hợp lệ ở **cấp play** để truyền lựa chọn cho plugin thu thập facts tự động:

```yaml
---
- name: Lay facts ve he dieu hanh o dau play
  hosts: web
  gather_facts: true
  gather_subset:
    - '!all'
    - '!min'
    - distribution
    - os_family
    - pkg_mgr
  tasks:
    - name: In ten he dieu hanh va trinh quan ly goi
      ansible.builtin.debug:
        msg:
          - "OS family: {{ ansible_facts.get('os_family', 'unknown') }}"
          - "Package manager: {{ ansible_facts.get('pkg_mgr', 'unknown') }}"
```

Cấu hình này phù hợp khi **mọi task trong play** cần cùng một tập facts ban đầu. Nếu `gather_facts: false`, Ansible không thực hiện bước tự động lấy facts chỉ vì đã có `gather_subset`; khi ấy phải gọi `setup` rõ ràng ở task nếu muốn thu thập.

Khi có nhiều mô-đun thu thập facts được cấu hình hoặc máy đích thuộc nền tảng đặc biệt, tập tên subset hỗ trợ có thể khác `ansible.builtin.setup`. Với Windows hay thiết bị mạng, hãy tra tài liệu của module/collection thực tế; không bê nguyên danh sách subset của Linux/POSIX sang các nền tảng khác.

### 2.3. Chọn subset trong task `setup`

```yaml
- name: Lay facts mang va dia chi IPv4 mac dinh
  ansible.builtin.setup:
    gather_subset:
      - '!all'
      - '!min'
      - network
      - default_ipv4
```

Mẫu trên có thể được dùng trong play đã tắt `gather_facts` tự động để chỉ truy vấn thông tin mạng tại thời điểm thực sự cần. Những facts liên quan mạng phụ thuộc hệ điều hành, lệnh hệ thống (chẳng hạn `ip` trên một số Linux) và quyền truy cập. Nên kiểm tra khóa tồn tại trước khi lấy địa chỉ IPv4 từ kết quả.

## 3. `filter`: lọc các khóa fact được trả về

Trong module `ansible.builtin.setup`, `filter` nhận một chuỗi hoặc danh sách mẫu ký tự đại diện kiểu shell (*fnmatch*). Nó **lọc các khóa con cấp đầu** ngay dưới `ansible_facts` trong kết quả trả về.

Ví dụ:

```yaml
- name: Chi tra ve cac fact ve ban phan phoi OS
  ansible.builtin.setup:
    filter:
      - 'ansible_distribution'
      - 'ansible_distribution_*'
      - 'ansible_os_family'
```

Trong kết quả thô của `setup`, có thể thấy các khóa như `ansible_distribution`, `ansible_distribution_version`, `ansible_distribution_major_version` và `ansible_os_family`, tùy máy đích.

**Điểm then chốt:** `filter` chỉ quyết định khóa nào **được trả về**, không có chức năng yêu cầu module bỏ qua việc thu thập các nhóm facts khác. Nếu gọi `setup` với mặc định `all` và chỉ đặt `filter: 'ansible_distribution*'`, module vẫn có thể thực hiện nhiều bước khảo sát hệ thống trước khi lọc đầu ra.

### 3.1. Một vài mẫu `filter` thường dùng

| Mẫu filter | Ý nghĩa |
| --- | --- |
| `'ansible_distribution'` | Chỉ khóa có tên chính xác `ansible_distribution`. |
| `'ansible_distribution*'` | Các khóa bắt đầu bằng `ansible_distribution`. |
| `'ansible_*_mb'` | Các khóa tương ứng kiểu dung lượng với hậu tố `_mb`, nếu có. |
| `'ansible_default_ipv4'` | Cả giá trị dictionary của khóa IPv4 mặc định, nếu có. |
| `'ansible_env'` | Toàn bộ dictionary môi trường của tiến trình lấy facts, nếu có. |

Mẫu `'ansible_default_ipv4.address'` **không** truy cập thuộc tính `address` sâu bên trong `ansible_default_ipv4`. `filter` chỉ lọc tên khóa cấp đầu; để lấy một giá trị lồng nhau, phải truy cập bằng Jinja2 sau khi nhận fact:

```yaml
- name: Lay dia chi IPv4 mac dinh neu co
  ansible.builtin.debug:
    msg: "{{ ansible_facts.get('default_ipv4', {}).get('address', 'khong-co-ipv4') }}"
```

Kết quả phụ thuộc vào việc subset liên quan đã được thu thập và hệ thống có route/giao diện phù hợp. `get` với giá trị dự phòng giúp tránh lỗi do một trường vắng mặt.

### 3.2. Kết hợp `gather_subset` và `filter`

Khi mục tiêu vừa giảm việc khảo sát vừa thu gọn dữ liệu trả về, kết hợp hai tham số:

```yaml
- name: Thu thap dung nhom va chi tra ve thong tin OS
  ansible.builtin.setup:
    gather_subset:
      - '!all'
      - '!min'
      - distribution
      - os_family
    filter:
      - 'ansible_distribution*'
      - 'ansible_os_family'
```

Các subset yêu cầu module tập trung vào thông tin hệ điều hành; filter giúp kết quả chỉ chứa nhóm khóa cần quan sát. Một số fact phụ trợ có thể vẫn được lấy nội bộ để tính fact đã yêu cầu.

| Công cụ | Điều khiển gì? | Có giúp giảm công thu thập? | Có lọc sâu dictionary không? |
| --- | --- | --- | --- |
| `gather_subset` | Nhóm thông tin mà module cố gắng thu thập. | **Có thể**, khi loại nhóm tốn chi phí. | Không, chọn theo nhóm fact. |
| `filter` của `setup` | Tên khóa cấp đầu trong kết quả facts. | **Không** phải cơ chế giảm lượng khảo sát. | Không. |
| Biểu thức Jinja2 | Giá trị được đọc hoặc hiển thị trong task/template. | Không thay đổi việc thu thập trước đó. | Có, khi dữ liệu đã hiện diện. |
| `gather_facts: false` | Bỏ bước thu thập facts tự động ở đầu play. | Có, vì bỏ bước tự động. | Không liên quan. |

Một điểm cần phân biệt thêm: `filter` là tham số của **module `setup`**, không phải từ khóa `filter:` độc lập ở cấp play. Muốn lọc đầu ra tại thời điểm thu thập, dùng task `ansible.builtin.setup` hoặc đọc những trường cần thiết trong các task tiếp theo.

## 4. Truy cập facts sau khi thu thập

Đầu ra thô của module `setup` chứa dictionary `ansible_facts` với các khóa thường có tiền tố `ansible_`, chẳng hạn `ansible_distribution`. Nhưng khi Ansible đưa dữ liệu vào biến host `ansible_facts` để dùng trong playbook, cách tham chiếu được khuyến nghị là tên **không có** tiền tố:

```yaml
tasks:
  - name: In he dieu hanh da thu thap
    ansible.builtin.debug:
      msg: "{{ ansible_facts['distribution'] }}"
```

Một số facts cũng có thể được Ansible đưa ra thành biến cấp cao như `ansible_distribution`, nhưng cơ chế này phụ thuộc cấu hình `INJECT_FACTS_AS_VARS`. Dùng `ansible_facts['distribution']` nhất quán sẽ giúp biểu đạt rõ nguồn dữ liệu.

Nếu gọi `setup` rồi muốn kiểm tra **đúng các khóa mà lần gọi đó trả về**, có thể đăng ký kết quả vào biến:

```yaml
- name: Thu thap va dang ky ket qua
  ansible.builtin.setup:
    gather_subset:
      - '!all'
      - '!min'
      - distribution
    filter:
      - 'ansible_distribution*'
  register: os_setup_result

- name: Liet ke ten khoa trong ket qua setup vua chay
  ansible.builtin.debug:
    msg: "{{ os_setup_result.ansible_facts.keys() | list }}"
```

**Lưu ý về trạng thái facts đã có:** thu thập lại với subset hẹp hoặc dùng filter **không tự xóa** các facts đã có từ bước thu thập trước, từ fact cache hay từ nguồn dữ liệu khác. Nếu muốn so sánh chính xác lượng dữ liệu trả về của hai cách gọi, hãy xem biến `register` của từng lần gọi thay vì suy ra từ toàn bộ `ansible_facts` đang có trên host.

### Facts khác biến inventory

`inventory_hostname`, `groups` và `group_names` là các biến đặc biệt liên quan đến inventory/Ansible; chúng có thể tồn tại mà không cần `setup`. Ngược lại, thông tin `ansible_facts['distribution']` thường cần thu thập hoặc nạp từ cache.

Không nên nhầm `ansible_host` (địa chỉ kết nối từ inventory) với `ansible_facts['default_ipv4']['address']` (địa chỉ mặc định được khảo sát trên máy đích). Hai giá trị này có thể khác nhau khi máy có nhiều card mạng, NAT hoặc truy cập qua bastion.

## 5. Kiểm tra qua lệnh ad hoc

Có thể dùng lệnh `ansible` gọi `setup` trực tiếp mà không tạo playbook. Ví dụ dưới đây chạy **chỉ trên localhost** ở máy POSIX, không sử dụng SSH đến máy khác:

```bash
# Thu thap facts theo mac dinh.
ansible -i 'localhost,' localhost -c local -m ansible.builtin.setup

# Chi lay subset toi thieu.
ansible -i 'localhost,' localhost -c local -m ansible.builtin.setup \
  -a 'gather_subset=!all'

# Bo min, chi lay thong tin phan phoi he dieu hanh.
ansible -i 'localhost,' localhost -c local -m ansible.builtin.setup \
  -a 'gather_subset=!all,!min,distribution,os_family'

# Vua chon subset, vua loc cac khoa duoc tra ve.
ansible -i 'localhost,' localhost -c local -m ansible.builtin.setup \
  -a 'gather_subset=!all,!min,distribution,os_family filter=ansible_distribution*'
```

Trong tham số `-a`, các subset được liệt kê bằng dấu phẩy; dấu nháy đơn bên ngoài giúp Bash/Zsh giữ ký tự `!` và `*` nguyên vẹn. Đây là cú pháp shell kiểu POSIX; PowerShell có quy tắc trích dẫn riêng.

So sánh các đầu ra để nhận thấy lệnh mặc định thường trả về nhiều thông tin, còn lệnh giới hạn subset và filter chỉ hiển thị các khóa được chọn. **Đừng kết luận thời gian chạy chắc chắn giảm theo một tỷ lệ cố định**: chi phí tùy hệ điều hành, công cụ được cài, kết nối, plugin facts và dữ liệu đã cache.

## 6. Bài thực hành có thể lặp lại với playbook

Bài thực hành sử dụng `localhost` để người học xác minh cú pháp và cách truy cập dữ liệu mà không cần thiết lập máy đích. Ansible phải được cài trên môi trường POSIX có Python phù hợp để chạy `ansible.builtin.setup`.

### Bước 1 — Tạo playbook chỉ lấy nhóm OS

```bash
mkdir -p ~/ansible-facts-lab
cd ~/ansible-facts-lab

cat > limited-facts.yml <<'EOF'
---
- name: Thuc hanh gather_subset va filter
  hosts: localhost
  connection: local
  gather_facts: false
  tasks:
    - name: Chi thu thap subset he dieu hanh
      ansible.builtin.setup:
        gather_subset:
          - '!all'
          - '!min'
          - distribution
          - os_family
        filter:
          - 'ansible_distribution*'
          - 'ansible_os_family'
      register: setup_result

    - name: In cac khoa tu ket qua vua thu thap
      ansible.builtin.debug:
        msg: "{{ setup_result.ansible_facts.keys() | list | sort }}"

    - name: Hien thi gia tri da chon
      ansible.builtin.debug:
        msg:
          - "Distribution: {{ ansible_facts.get('distribution', 'unknown') }}"
          - "OS family: {{ ansible_facts.get('os_family', 'unknown') }}"

    - name: Xac minh co thong tin he dieu hanh
      ansible.builtin.assert:
        that:
          - ansible_facts.get('os_family') is not none
        fail_msg: "Khong thu thap duoc OS family tren host nay"
EOF
```

Play đặt `gather_facts: false` để việc lấy facts chỉ diễn ra ở task `setup` được viết rõ. Task đầu đăng ký kết quả thô, task tiếp theo liệt kê các khóa thực sự được trả về; task còn lại đọc dữ liệu qua biến host `ansible_facts`.

### Bước 2 — Kiểm tra và chạy

```bash
ansible-playbook -i 'localhost,' limited-facts.yml --syntax-check
ansible-playbook -i 'localhost,' limited-facts.yml
```

Kết quả mong đợi: danh sách khóa đầu ra có những tên như `ansible_distribution`, `ansible_distribution_version` hoặc `ansible_os_family`, tùy hệ thống. Thông báo thứ hai hiển thị tên phân phối và OS family. Task `assert` thành công nếu `os_family` được phát hiện.

Những giá trị như `Ubuntu`, `Debian`, `RedHat` hoặc `Darwin` chỉ là ví dụ; không cố định đầu ra cho mọi máy. Nếu một trường không có, hãy kiểm tra subset, khả năng thu thập facts và lỗi module trước khi dùng giá trị đó trong điều kiện triển khai.

### Bước 3 — Chỉ đổi `filter` và quan sát

Giữ nguyên `gather_subset`, nhưng thay danh sách `filter` bằng:

```yaml
filter:
  - 'ansible_distribution'
```

Chạy lại playbook: biến `setup_result.ansible_facts` sẽ chỉ chứa các khóa phù hợp filter; `ansible_os_family` có thể không còn nằm trong kết quả được trả về của lần gọi này. Tuy nhiên, điều đó **không chứng minh** module đã không khảo sát OS family để xác định distribution. Task `assert` được viết dựa trên `ansible_facts['os_family']` có thể không đạt vì filter đã loại khóa đó khỏi dữ liệu được đưa vào, trừ khi host còn giá trị từ nguồn khác.

Khôi phục filter ban đầu trước khi tiếp tục để task kiểm chứng hoạt động nhất quán.

### Bước 4 — Thay subset, giữ filter

Thử thay subset bằng:

```yaml
gather_subset:
  - '!all'
```

Khi chỉ dùng `'!all'`, Ansible vẫn có thể trả về các facts nằm trong `min` nếu chúng khớp filter. Sau đó khôi phục `'!all'`, `'!min'`, `distribution` và `os_family` để so sánh. Việc một khóa xuất hiện hay vắng mặt phụ thuộc nhóm thu thập và nội dung hệ điều hành hỗ trợ.

### Bước 5 — Mở rộng sang tập mạng (tùy chọn)

Trên máy Linux có thông tin mạng phù hợp, thử yêu cầu `network` và `default_ipv4`:

```yaml
- name: Doc IPv4 mac dinh neu co
  ansible.builtin.setup:
    gather_subset:
      - '!all'
      - '!min'
      - network
      - default_ipv4
    filter:
      - 'ansible_default_ipv4'
```

Đây chỉ là một task riêng để tìm hiểu; nếu thêm vào playbook thực hành, hãy đặt nó trong danh sách `tasks` cùng cấp với các task khác. Không giả định dictionary `default_ipv4` luôn chứa `address`: máy có thể không có default route IPv4, thiếu công cụ hệ điều hành hoặc không đủ quyền đọc thông tin mạng.

## 7. Hiệu năng, tính đúng đắn và bảo mật khi tối ưu facts

### Giới hạn subset theo nhu cầu thật

Với nhiều host, thu thập đầy đủ facts trên mỗi máy có thể chiếm đáng kể thời gian. Nếu chỉ cần chọn package manager và OS family, cấu hình subset tương ứng giúp tránh những nhóm thu thập không liên quan. Để đánh giá hiệu quả, nên đo thời gian trên môi trường thực tế với số máy và mạng đại diện, sau đó so sánh **cùng một playbook** trước và sau khi thay đổi.

Không dùng `filter` như một biện pháp tối ưu thời gian thay cho `gather_subset`: filter chỉ chọn các khóa được trả về. Nếu phần việc còn lại trong playbook vẫn truy cập facts của `network` hay `hardware`, giới hạn subset quá chặt có thể làm task thất bại. Trước khi tối ưu, hãy rà soát mọi tham chiếu đến `ansible_facts` trong điều kiện, template và các roles đang chạy.

### Dữ liệu đã cache có thể khác dữ liệu vừa thu thập

Theo cấu hình mặc định, Ansible có thể giữ facts trong bộ nhớ của lần chạy; nhiều hệ thống bật fact caching lâu hơn để tăng tốc. Một fact có thể đến từ cache hoặc từ task thu thập trước đó. Trong khi đó, `gather_subset` chỉ điều khiển lần thu thập đang diễn ra.

Đừng coi việc đổi từ `all` sang `distribution` là thao tác xóa toàn bộ facts khác đang có. Khi điều tra vấn đề, kiểm tra cấu hình fact cache và đối chiếu với kết quả task `setup` vừa `register`. Dữ liệu cache có thể cũ nếu trạng thái máy đã thay đổi kể từ lần thu thập trước.

### `filter` không phải cơ chế che giấu dữ liệu nhạy cảm

Các subset như `env`, `network` và `hardware` có thể chứa biến môi trường, IP, thông tin thiết bị, định danh hệ thống hoặc metadata nội bộ. Một số môi trường có thể vô tình đặt token trong biến môi trường. **Không in toàn bộ `ansible_facts` ra log CI hay ticket công khai** khi chưa rà soát dữ liệu.

`filter` chỉ giảm phạm vi đầu ra của một lần gọi `setup`, không phải ranh giới kiểm soát quyền truy cập và không bảo đảm những dữ liệu đã có trong fact cache, kết quả task khác hoặc log cũ sẽ được xóa. Hãy hạn chế thu thập thông tin không cần thiết, bảo vệ fact cache, phân quyền xem log, và cân nhắc `no_log: true` cho tác vụ có thể làm lộ bí mật. `no_log` bảo vệ đầu ra task theo cơ chế Ansible, nhưng không thay thế chính sách quản lý secrets như Ansible Vault.

### Khác biệt nền tảng và phiên bản

`gather_subset` của `ansible.builtin.setup` không phải là danh sách chung cho mọi facts module. Thiết bị mạng có thể dùng tên subset khác cho operational facts; riêng Windows sử dụng module có các khả năng khác, và tài liệu `ansible.builtin.setup` nêu rằng chức năng `filter` không được hỗ trợ theo cách tương tự trên Windows. Khi quản lý nhiều loại thiết bị, nên xem tài liệu module thực tế và thử nghiệm riêng cho từng nhóm.

Nếu một module facts không hỗ trợ tham số bạn truyền, tự động thu thập facts có thể báo lỗi. Khi cấu hình nhiều facts modules, các tùy chọn truyền qua `gather_facts` phải được những module tương ứng hỗ trợ.

## 8. Xử lý sự cố thường gặp

| Triệu chứng | Nguyên nhân thường gặp | Cách kiểm tra / xử lý |
| --- | --- | --- |
| Fact `os_family` không tồn tại | Chưa thu thập facts, subset không bao gồm thông tin này hoặc filter loại khóa tương ứng. | Kiểm tra `gather_facts`, `gather_subset`, `filter`, thử `setup` với `os_family`. |
| `'!all'` vẫn trả nhiều khóa | Subset `min` vẫn được lấy. | Thử thêm `'!min'` rồi chỉ định nhóm thật sự cần. |
| `filter` giảm dữ liệu in ra nhưng thời gian gần như không đổi | Module vẫn thu thập nhóm `all`, rồi mới lọc kết quả. | Chọn `gather_subset` thích hợp và đo lại. |
| Không lọc được `default_ipv4.address` | `filter` chỉ kiểm tra tên khóa cấp đầu. | Lọc `ansible_default_ipv4`, sau đó đọc `ansible_facts['default_ipv4']['address']` an toàn qua `get`. |
| YAML báo lỗi với `!all` | Dấu `!` không được nháy, YAML hiểu là tag. | Viết `'!all'` và `'!min'`. |
| Fact mạng thiếu dù đã chọn `network` | Thiếu default route, lệnh `ip` hoặc công cụ hỗ trợ, khác biệt hệ điều hành. | Kiểm tra hệ thống, công cụ và key có thật; dùng `get`/fallback. |
| Facts vẫn xuất hiện sau khi thu hẹp subset | Đã có facts từ cache, lần setup trước hoặc nguồn khác. | Kiểm tra fact cache và `register` kết quả lần gọi hiện tại. |
| Play chậm ở bước `Gathering Facts` | Subset rộng, nhiều host, mạng chậm hoặc module/platform thu thập tốn thời gian. | Giảm subset, kiểm tra khả năng kết nối; cân nhắc `gather_timeout` và đo trên môi trường thử nghiệm. |
| `gather_facts: false` nhưng đọc `ansible_facts['distribution']` bị lỗi | Chưa có facts hay cache tương ứng. | Gọi `ansible.builtin.setup` trước khi dùng hoặc kiểm tra `is defined`. |
| Có facts nhưng playbook đọc sai tên khóa | Lẫn `ansible_distribution` thô với `ansible_facts['distribution']`. | Xem kết quả `setup` và cách Ansible đưa dữ liệu vào host vars. |
| Mẫu không hoạt động trên Windows hoặc network device | Tên subset và mức hỗ trợ `filter` khác module POSIX. | Đọc tài liệu plugin facts của nền tảng đó trước khi áp dụng. |

Khi cần điều tra trên máy đích, bắt đầu bằng lệnh chỉ đọc `ansible -i ... HOST -m ansible.builtin.setup -a 'gather_subset=...'`, sau đó giới hạn đầu ra và xem chính xác các khóa trả về. Đừng tăng độ chi tiết log một cách vô hạn trên môi trường có thông tin nhạy cảm.

## 9. Câu hỏi tự kiểm tra

1. Một play chỉ cần biết hệ điều hành, nhưng `setup` đang thu thập `all`. Bạn nên ưu tiên `gather_subset` hay `filter` để giảm công thu thập?
2. Khác biệt giữa `gather_subset: ['!all']` và `gather_subset: ['!all', '!min']` là gì?
3. Nếu muốn chỉ yêu cầu thông tin `distribution` và `os_family`, danh sách subset nên viết thế nào?
4. Vì sao `filter: ['ansible_distribution*']` không chứng minh rằng Ansible không khảo sát thông tin phần cứng?
5. Có thể dùng `filter: ['ansible_default_ipv4.address']` để chỉ trả về khóa `address` lồng nhau không?
6. Khi `gather_facts: false`, `inventory_hostname` và `ansible_facts['os_family']` khác nhau thế nào về khả năng sẵn có?
7. Vì sao sau khi thay subset, một số facts cũ vẫn có thể được tham chiếu?
8. Lý do gì khiến việc lọc facts không đủ để bảo đảm dữ liệu nhạy cảm không bị lưu trong log/cache?

**Gợi ý trả lời:** (1) `gather_subset`; (2) `!all` vẫn giữ `min`, `!all,!min` bỏ luôn tập tối thiểu; (3) `['!all', '!min', 'distribution', 'os_family']`; (4) filter chỉ lọc khóa được trả về; (5) không, phải lọc khóa cấp đầu rồi dùng Jinja2 để truy cập sâu; (6) tên host từ inventory có sẵn, còn OS family thường cần thu thập/cache; (7) dữ liệu có thể còn từ lần lấy trước hoặc cache; (8) các nguồn và đầu ra khác vẫn có thể lưu dữ liệu, cần kiểm soát thu thập, quyền và log.

## Tài liệu tham khảo

- [Ansible — `ansible.builtin.setup` module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/setup_module.html)
- [Ansible — `ansible.builtin.gather_facts` module](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/gather_facts_module.html)
- [Ansible — Discovering variables: facts and magic variables](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_vars_facts.html)
- [Ansible — Playbook keywords: `gather_facts`, `gather_subset`, `gather_timeout`](https://docs.ansible.com/projects/ansible/latest/reference_appendices/playbooks_keywords.html)
- [Ansible — Fact caching](https://docs.ansible.com/projects/ansible/latest/plugins/cache.html)
