# Di chuyển with_* cũ sang loop với phép biến đổi dữ liệu phù hợp

Trong những playbook Ansible viết từ lâu, bạn thường gặp các cú pháp `with_items`, `with_dict`, `with_nested`, `with_together`, `with_subelements` hoặc `with_fileglob`. Các cú pháp này thuộc họ **vòng lặp `with_*`**, gắn với những lookup plugin tương ứng. Ở cách viết playbook hiện đại, **`loop`** cùng các bộ lọc Jinja2 và hàm `query()` thường dễ đọc, dễ tái sử dụng và thể hiện cấu trúc dữ liệu rõ ràng hơn.

Tuy nhiên, việc di chuyển **không đơn giản là thay chữ `with_items` thành `loop`**. Một số vòng lặp cũ *tự làm phẳng danh sách*, *tạo tích Descartes*, *ghép các danh sách theo vị trí*, *tạo cặp cha–con* hoặc *đọc tệp ở control node*. Nếu bỏ qua phép biến đổi tương ứng, playbook có thể vẫn chạy nhưng chọn sai phần tử, áp dụng nhầm host hoặc tạo ra cấu hình khác trước.

Bài học thuộc chương **Điều kiện và vòng lặp** của module tự động hóa cấu hình hạ tầng bằng Ansible. Nội dung kết hợp inventory, playbook, module FQCN, biến và Jinja2 để giúp bạn chuyển đổi có kiểm chứng; các ví dụ minh họa bằng `ansible.builtin.debug` trước khi áp dụng cho những module thay đổi cấu hình, roles và hệ thống nhiều máy.

**Mục tiêu:** Nhận diện hành vi của từng `with_*` phổ biến, chọn đúng `loop` + `flatten`/`dict2items`/`product`/`subelements`/`zip`/`query`, bảo toàn cấu trúc `item`, xử lý `when`/`register`/`loop_control` và xây dựng kế hoạch chuyển đổi an toàn.

## 1. Nguyên tắc cốt lõi: chuyển cả dữ liệu, không chỉ chuyển cú pháp

Với một task cũ:

```yaml
- name: In tung phan tu theo cach cu
  ansible.builtin.debug:
    msg: "{{ item }}"
  with_items:
    - alpha
    - beta
```

Bạn có thể viết:

```yaml
- name: In tung phan tu bang loop
  ansible.builtin.debug:
    msg: "{{ item }}"
  loop:
    - alpha
    - beta
```

Trong ví dụ đơn giản, kết quả hai cách gần như tương đương: `item` lần lượt là `alpha` và `beta`. Nhưng nếu dữ liệu là **danh sách lồng nhau** hoặc cặp dữ liệu phức tạp, biểu thức sau `loop` phải tạo ra **đúng dãy phần tử** mà vòng lặp cũ đã cung cấp.

Hãy xem việc migration theo bốn bước:

```text
Cú pháp with_* cũ
         |
         v
Xác định lookup/biến đổi ngầm và kiểu từng item
         |
         v
Tạo danh sách tương đương bằng Jinja2 hoặc query()
         |
         v
Dùng loop + kiểm tra when, item, register, loop_control
         |
         v
So sánh số lần chạy và kết quả theo từng host trước khi áp dụng
```

**Bảng định hướng nhanh:**

| Cú pháp cũ | Cách thay thế thường dùng | Điểm phải kiểm tra |
| --- | --- | --- |
| `with_list` | `loop: "{{ my_list }}"` | Đầu vào thực sự là list |
| `with_items` | `loop: "{{ my_items \| flatten(levels=1) }}"` | Giữ hành vi làm phẳng **một cấp** |
| `with_flattened` | `loop: "{{ nested \| flatten }}"` | Có cần làm phẳng tất cả cấp không? |
| `with_dict` | `loop: "{{ my_dict \| dict2items }}"` | `item.key`, `item.value` và thứ tự |
| `with_nested`, `with_cartesian` | `loop: "{{ a \| product(b) \| list }}"` | Số lượng/tổ hợp và `item.0`, `item.1` |
| `with_subelements` | `loop: "{{ parents \| subelements('children') }}"` | Các cặp cha–con và dữ liệu thiếu |
| `with_indexed_items` | `loop` + `loop_control.index_var` | Vị trí phần tử, cấu trúc `item` |
| `with_together` | `zip` hoặc `zip_longest` | Cách xử lý danh sách dài ngắn khác nhau |
| `with_sequence` | `range(...)` hoặc `query('ansible.builtin.sequence', ...)` | Kiểu số/chuỗi và định dạng |
| `with_fileglob` | `query('ansible.builtin.fileglob', pattern)` | File được tìm ở **control node** |
| `with_inventory_hostnames` | `query('ansible.builtin.inventory_hostnames', pattern)` | Kết quả là tên inventory, không phải IP |

Đây là **mẫu chuyển đổi**, không phải khẳng định mọi trường hợp đều đổi máy móc được. Với những lookup khác (ví dụ tìm file đầu tiên, dòng lệnh, lựa chọn ngẫu nhiên), hãy xem ý nghĩa của lookup và cân nhắc **bỏ vòng lặp** nếu tác vụ thực chất chỉ cần một giá trị.

## 2. Điều kiện đầu vào của loop: một danh sách phần tử

`loop` cần một **danh sách (list)** hoặc dữ liệu tuần tự phù hợp có thể được Ansible chuyển thành danh sách theo cơ chế của nó. Một chuỗi đơn lẻ, kể cả chuỗi chứa dấu phẩy, không được xem là danh sách phần tử đúng nghĩa.

Ví dụ đúng:

```yaml
vars:
  service_names:
    - nginx
    - chronyd

tasks:
  - name: Xem tung ten dich vu
    ansible.builtin.debug:
      msg: "{{ item }}"
    loop: "{{ service_names }}"
```

Với `service_names: "nginx,chronyd"`, không nên mong `loop` tự tách thành hai dịch vụ. Hãy **sửa dữ liệu nguồn thành YAML list** hoặc dùng phép tách có chủ đích nếu định dạng nguồn thật sự là chuỗi phân tách.

Ví dụ một biến có thể chứa nhiều phần tử do lookup trả về:

```yaml
- name: Duyet cac ten host trong nhom web
  ansible.builtin.debug:
    msg: "{{ item }}"
  loop: "{{ query('ansible.builtin.inventory_hostnames', 'web') }}"
```

`query()` trả về danh sách, trong khi `lookup()` thường trả chuỗi theo mặc định; với lookup bạn có thể yêu cầu `wantlist=True`:

```yaml
loop: "{{ lookup('ansible.builtin.inventory_hostnames', 'web', wantlist=True) }}"
```

**Chú ý vị trí thực thi:** Các lookup plugin thường được đánh giá ở phía control node/Ansible Execution Environment. `loop` chạy task lần lượt trên từng phần tử **cho mỗi host đã được play chọn**. Hai cơ chế này khác nhau: lookup tạo danh sách, còn module thực thi với từng phần tử trên host thuộc play.

## 3. with_items và with_flattened: giữ đúng mức làm phẳng

### 3.1. with_items làm phẳng một cấp

Giả sử dữ liệu:

```yaml
vars:
  package_sets:
    - [curl, jq]
    - [git]
```

Cách cũ:

```yaml
- name: In package theo with_items
  ansible.builtin.debug:
    msg: "{{ item }}"
  with_items: "{{ package_sets }}"
```

`with_items` có hành vi làm phẳng **một cấp** đối với danh sách lồng nhau. Dãy `item` theo ví dụ là `curl`, `jq`, `git`.

Nếu chuyển thành:

```yaml
- name: Loop truc tiep tren package_sets
  ansible.builtin.debug:
    msg: "{{ item }}"
  loop: "{{ package_sets }}"
```

thì `item` sẽ lần lượt là **`[curl, jq]`** và **`[git]`**, tức hai list chứ không phải ba chuỗi. Cách này có thể làm một module vốn chờ tên package đơn lẻ nhận sai kiểu dữ liệu.

**Cách tương đương:**

```yaml
- name: In package sau khi flatten mot cap
  ansible.builtin.debug:
    msg: "{{ item }}"
  loop: "{{ package_sets | flatten(levels=1) }}"
```

Hãy kiểm tra **một cấp** thật sự là mức bạn muốn. Nếu dữ liệu có ba tầng lồng nhau, `flatten(levels=1)` chỉ loại bỏ một tầng, không làm phẳng toàn bộ.

### 3.2. with_flattened làm phẳng sâu hơn

Ví dụ:

```yaml
vars:
  deep_items:
    - alpha
    - [beta, [gamma, delta]]
```

Cách cũ:

```yaml
- name: In tung phan tu tu with_flattened
  ansible.builtin.debug:
    msg: "{{ item }}"
  with_flattened: "{{ deep_items }}"
```

Mẫu chuyển đổi:

```yaml
- name: In tung phan tu sau khi flatten day du
  ansible.builtin.debug:
    msg: "{{ item }}"
  loop: "{{ deep_items | flatten }}"
```

Phép `flatten` không giới hạn cấp trong ví dụ sẽ tạo một dãy phẳng `alpha`, `beta`, `gamma`, `delta`.

**Không chọn `flatten` chỉ vì task bị lỗi kiểu list.** Có những tác vụ cần giữ nguyên list lồng nhau (ví dụ list nhiều tập rule, nhiều cụm server). Hãy xác định chính xác dữ liệu mà module mong đợi.

### 3.3. with_list không tự làm phẳng kiểu with_items

Với một list đã được thiết kế đúng, cách chuyển thường trực tiếp:

```yaml
# Cu
- name: Cu - with_list
  ansible.builtin.debug:
    var: item
  with_list: "{{ service_names }}"
```

```yaml
# Moi
- name: Moi - loop
  ansible.builtin.debug:
    var: item
  loop: "{{ service_names }}"
```

Khi thay `with_list`, không cần chèn `flatten` theo thói quen: hành vi dữ liệu mong muốn có thể là giữ nguyên từng phần tử của list.

## 4. with_dict: chuyển dictionary thành danh sách cặp khóa–giá trị

Giả sử cấu hình:

```yaml
vars:
  app_ports:
    api: 8080
    metrics: 9100
    admin: 9090
```

Cú pháp cũ:

```yaml
- name: Liet ke port bang with_dict
  ansible.builtin.debug:
    msg: "{{ item.key }}={{ item.value }}"
  with_dict: "{{ app_ports }}"
```

Mẫu mới:

```yaml
- name: Liet ke port bang loop
  ansible.builtin.debug:
    msg: "{{ item.key }}={{ item.value }}"
  loop: "{{ app_ports | dict2items }}"
```

Filter `dict2items` chuyển mapping thành list có dạng tương đương:

```yaml
- key: api
  value: 8080
- key: metrics
  value: 9100
- key: admin
  value: 9090
```

Vì thế biểu thức `item.key` và `item.value` vẫn có ý nghĩa. Không thể đưa dictionary trực tiếp vào `loop` rồi kỳ vọng Ansible tự tạo các cặp như `with_dict`.

### 4.1. Đặt tên trường theo nghiệp vụ

Bạn có thể thay `key` và `value` bằng tên rõ ràng hơn:

```yaml
- name: Xem tung cong cua ung dung
  ansible.builtin.debug:
    msg: "service={{ item.service }} port={{ item.port }}"
  loop: >-
    {{ app_ports | dict2items(key_name='service', value_name='port') }}
```

Khi đổi tên trường, phải cập nhật tất cả các tham chiếu tới `item.key`/`item.value` trong task.

### 4.2. Khi thứ tự là quan trọng

Không nên dựa vào thứ tự dictionary vô tình có được trong một file YAML để quyết định thứ tự thay đổi dịch vụ. Nếu cần thực thi ổn định theo **tên khóa**, sắp xếp rõ ràng:

```yaml
- name: Liet ke theo thu tu key
  ansible.builtin.debug:
    msg: "{{ item.key }}={{ item.value }}"
  loop: "{{ app_ports | dict2items | sort(attribute='key') }}"
```

Nếu nghiệp vụ yêu cầu thứ tự **phụ thuộc giữa các tác vụ** (ví dụ tạo user trước rồi mới tạo file), một danh sách có thứ tự hoặc nhiều task riêng thường rõ ràng hơn việc dùng dictionary và sắp xếp ngầm.

## 5. with_nested, with_cartesian và with_subelements

### 5.1. with_nested tạo mọi tổ hợp

Giả sử bạn cần tạo mọi cặp môi trường–vùng:

```yaml
vars:
  environments:
    - dev
    - prod
  regions:
    - north
    - south
```

Cách cũ:

```yaml
- name: Cac cap moi truong va vung
  ansible.builtin.debug:
    msg: "{{ item.0 }} / {{ item.1 }}"
  with_nested:
    - "{{ environments }}"
    - "{{ regions }}"
```

Cách mới:

```yaml
- name: Cac cap bang product
  ansible.builtin.debug:
    msg: "{{ item.0 }} / {{ item.1 }}"
  loop: "{{ environments | product(regions) | list }}"
```

Kết quả là **bốn tổ hợp**, không phải hai cặp theo vị trí:

```text
dev / north
dev / south
prod / north
prod / south
```

Filter `product` thực hiện **tích Descartes**: mỗi phần tử của danh sách bên trái kết hợp với mỗi phần tử bên phải. `| list` làm rõ rằng `loop` nhận một list kết quả, không chỉ một iterator.

`with_cartesian` cũng diễn đạt việc tạo các tổ hợp Cartesian; với ba danh sách, có thể dùng:

```yaml
loop: "{{ environments | product(regions, tiers) | list }}"
```

Ví dụ trên giả định biến `tiers` đã được khai báo. Số tổ hợp tăng theo phép nhân số phần tử của các danh sách; hãy kiểm tra quy mô trước khi áp dụng các module có tác dụng phụ.

### 5.2. with_subelements tạo cặp cha–con

Giả sử mỗi user có danh sách group riêng:

```yaml
vars:
  user_specs:
    - name: alice
      groups: [developers, monitoring]
    - name: bob
      groups: [operators]
```

Cách cũ:

```yaml
- name: Duyet user va tung group
  ansible.builtin.debug:
    msg: "{{ item.0.name }} -> {{ item.1 }}"
  with_subelements:
    - "{{ user_specs }}"
    - groups
```

Cách mới:

```yaml
- name: Duyet cap user-group
  ansible.builtin.debug:
    msg: "{{ item.0.name }} -> {{ item.1 }}"
  loop: "{{ user_specs | subelements('groups') }}"
```

Dữ liệu vòng lặp là các **cặp**: `item.0` chứa đối tượng user (cha), `item.1` chứa một group (con). Dãy trong ví dụ là:

```text
alice -> developers
alice -> monitoring
bob   -> operators
```

Nếu có đối tượng thiếu khóa `groups` và nghiệp vụ cho phép bỏ qua, có thể dùng tùy chọn được filter hỗ trợ:

```yaml
loop: "{{ user_specs | subelements('groups', skip_missing=True) }}"
```

Đừng tự động bỏ qua mọi dữ liệu thiếu: nếu mỗi user **bắt buộc** có group, việc báo lỗi và sửa đầu vào sẽ an toàn hơn.

### 5.3. product và subelements không thay thế nhau

Nếu `user_specs` có hai user và danh sách group tổng toàn hệ thống là `[developers, operators]`, dùng `product` sẽ ghép **mọi** user với **mọi** group. Nhưng `subelements` chỉ tạo những cặp mà từng user đã khai báo trong dữ liệu của chính họ.

Điểm khác này rất quan trọng với cấu hình quyền, tài khoản và access control: chuyển nhầm `with_subelements` sang `product` có thể cấp nhiều quyền hơn mong muốn.

## 6. with_indexed_items và loop_control: bảo toàn vị trí phần tử

`with_indexed_items` cung cấp cặp **chỉ số và giá trị**. Cách cũ thường truy cập `item.0` là chỉ số (từ 0), `item.1` là phần tử.

```yaml
- name: Cach cu voi with_indexed_items
  ansible.builtin.debug:
    msg: "index={{ item.0 }} value={{ item.1 }}"
  with_indexed_items:
    - alpha
    - beta
```

Cách mới nên dùng `loop_control.index_var`:

```yaml
- name: Cach moi voi loop_control.index_var
  ansible.builtin.debug:
    msg: "index={{ idx }} value={{ item }}"
  loop:
    - alpha
    - beta
  loop_control:
    index_var: idx
```

Khi chuyển đổi, cập nhật cả cách truy cập:

| Cách cũ | Cách mới |
| --- | --- |
| `item.0` | `idx` |
| `item.1` | `item` |
| `with_indexed_items` | `loop` + `loop_control.index_var` |

`idx` bắt đầu từ **0**. Nếu cần chỉ số bắt đầu từ **1**, bạn có thể dùng `idx + 1`.

Một lựa chọn khác là `loop_control.extended: true`, cho phép đọc thông tin như `ansible_loop.index` (bắt đầu từ 1), `ansible_loop.index0` (bắt đầu từ 0), `ansible_loop.first` và `ansible_loop.last`. Chỉ bật extended loop khi thực sự cần vì thông tin thêm có thể tăng chi phí bộ nhớ ở những vòng lặp lớn.

**Chú ý danh sách lồng nhau:** Nếu vòng lặp cũ dựa vào hành vi làm phẳng dữ liệu, phải kiểm tra và thêm `flatten(levels=1)` tương ứng **trước** khi áp dụng `index_var`; chỉ số sẽ thay đổi nếu số phần tử thay đổi.

## 7. with_together, with_sequence và các trường hợp không giống nhau

### 7.1. with_together: ghép theo vị trí, không phải tích Descartes

Giả sử:

```yaml
vars:
  server_names: [web01, web02]
  server_ports: [8081, 8082]
```

Cách cũ:

```yaml
- name: Ghép ten va port theo vi tri
  ansible.builtin.debug:
    msg: "{{ item.0 }}:{{ item.1 }}"
  with_together:
    - "{{ server_names }}"
    - "{{ server_ports }}"
```

Cách mới khi **hai danh sách có cùng độ dài**:

```yaml
- name: Ghep danh sach theo chi so
  ansible.builtin.debug:
    msg: "{{ item.0 }}:{{ item.1 }}"
  loop: "{{ server_names | zip(server_ports) | list }}"
```

Dữ liệu tạo ra gồm hai cặp: `web01:8081`, `web02:8082`. **Khác với `product`**, `zip` chỉ ghép phần tử theo cùng vị trí.

Nếu danh sách **khác độ dài**, `zip` thường dừng theo danh sách ngắn hơn, khiến phần tử còn lại bị bỏ. Trong khi đó, hành vi của `with_together` có thể giữ vị trí còn thiếu với giá trị đệm. Nếu cần bảo toàn tất cả vị trí, cân nhắc:

```yaml
loop: "{{ server_names | zip_longest(server_ports, fillvalue='MISSING') | list }}"
```

Nhưng đừng dùng placeholder rồi âm thầm cấu hình dịch vụ sai. Với các cặp hostname–port bắt buộc 1:1, **kiểm tra hai danh sách cùng độ dài** là cách an toàn hơn:

```yaml
- name: Dam bao du port cho moi server
  ansible.builtin.assert:
    that:
      - server_names | length == server_ports | length
    fail_msg: "Danh sach server va port phai cung do dai"
```

### 7.2. with_sequence: chú ý kiểu và định dạng

Cách cũ:

```yaml
- name: In so thu tu
  ansible.builtin.debug:
    msg: "index={{ item }}"
  with_sequence: start=1 end=3
```

Cách chuyển thường dùng:

```yaml
- name: In so bang range
  ansible.builtin.debug:
    msg: "index={{ item }}"
  loop: "{{ range(1, 4) | list }}"
```

Jinja2 `range(1, 4)` tạo `1, 2, 3`, với **điểm cuối không bao gồm**. Các phần tử là số nguyên, trong khi lookup `sequence` có thể cung cấp các chuỗi đã định dạng. Nếu task cũ phụ thuộc chuỗi có số 0 đầu, hãy giữ định dạng bằng lookup:

```yaml
- name: In ma duoc format thanh hai chu so
  ansible.builtin.debug:
    msg: "node-{{ item }}"
  loop: "{{ query('ansible.builtin.sequence', 'start=1 end=3 format=%02d') }}"
```

Kết quả logic là `node-01`, `node-02`, `node-03`, không phải `node-1`... Chọn `range` khi cần số nguyên để tính toán; chọn `sequence` khi cần giữ cách tạo/định dạng chuỗi của lookup.

### 7.3. with_random_choice và lookup chỉ chọn một giá trị

Một vòng lặp cũ với `with_random_choice` về bản chất **chọn ngẫu nhiên một phần tử**, không lặp qua toàn bộ danh sách. Nếu task chỉ cần một giá trị, có thể không cần `loop`:

```yaml
- name: Chon mot phan tu cho lab
  ansible.builtin.set_fact:
    chosen_color: "{{ ['red', 'blue', 'green'] | random }}"

- name: In gia tri da chon
  ansible.builtin.debug:
    var: chosen_color
```

Kết quả sẽ không tất định. Tránh dùng lựa chọn ngẫu nhiên để quyết định máy production, quyền truy cập, thứ tự migration hoặc cấu hình quan trọng nếu không có yêu cầu nghiệp vụ và cơ chế kiểm soát rõ ràng.

## 8. Các with_* lấy dữ liệu từ lookup plugin

Không phải vòng lặp nào cũng bắt đầu từ YAML list có sẵn. Một số `with_*` lấy dữ liệu từ **lookup plugin**, ví dụ `fileglob`, `inventory_hostnames` hoặc `lines`.

### 8.1. with_fileglob: tìm file trên control node

Cách cũ:

```yaml
- name: In cac file config cua du an
  ansible.builtin.debug:
    msg: "{{ item }}"
  with_fileglob:
    - "files/*.conf"
```

Cách mới:

```yaml
- name: In cac file config bang query
  ansible.builtin.debug:
    msg: "{{ item }}"
  loop: "{{ query('ansible.builtin.fileglob', playbook_dir ~ '/files/*.conf') }}"
```

`ansible.builtin.fileglob` tìm file **trên control node/Ansible Execution Environment**, không tìm file trên từng máy được quản lý qua SSH. Nó phù hợp để cung cấp `src` cho `ansible.builtin.copy` hoặc tìm template trong repository.

Ví dụ sao chép nhiều file từ controller lên host:

```yaml
- name: Copy cac file config cua du an
  ansible.builtin.copy:
    src: "{{ item }}"
    dest: "/tmp/{{ item | basename }}"
    mode: "0644"
  loop: "{{ query('ansible.builtin.fileglob', playbook_dir ~ '/files/*.conf') }}"
```

Nếu yêu cầu là liệt kê file **trên managed node**, `fileglob` không đúng công cụ. Với yêu cầu phù hợp, cân nhắc `ansible.builtin.find` (chạy trên managed node) rồi lặp qua `registered_result.files`.

### 8.2. with_inventory_hostnames: dùng query hoặc groups

Cách cũ:

```yaml
- name: In ten host
  ansible.builtin.debug:
    msg: "{{ item }}"
  with_inventory_hostnames: web
```

Cách mới:

```yaml
- name: In ten host bang query
  ansible.builtin.debug:
    msg: "{{ item }}"
  loop: "{{ query('ansible.builtin.inventory_hostnames', 'web') }}"
```

Kết quả là **tên host trong inventory**, không tự động là địa chỉ IP `ansible_host`.

Nếu bạn chỉ cần thành viên group đã biết, có thể sử dụng:

```yaml
loop: "{{ groups['web'] | default([]) }}"
```

Chọn một cách có ngữ nghĩa rõ ràng và tránh thao tác biến không cần thiết.

### 8.3. with_lines và chương trình trên controller

Lookup plugin `ansible.builtin.lines` có thể chạy chương trình/lệnh **trên controller** và trả các dòng cho vòng lặp. Khi chuyển `with_lines`, phải giữ ý thức về **vị trí thực thi lệnh** và rủi ro của chuỗi command, thay vì tưởng mỗi dòng được lấy bằng SSH từ managed node.

Ví dụ chỉ minh họa cơ chế với một lệnh được kiểm soát:

```yaml
- name: Duyet cac dong do controller tao
  ansible.builtin.debug:
    msg: "{{ item }}"
  loop: "{{ query('ansible.builtin.lines', 'echo alpha; echo beta') }}"
```

Không nối dữ liệu đầu vào không tin cậy vào chuỗi lệnh của lookup `lines` hoặc `pipe`. Nếu dữ liệu cần có trên host đích, sử dụng module thích hợp trên managed node thay vì chạy lệnh tại controller.

### 8.4. Không phải lúc nào cũng cần giữ một vòng lặp

Ví dụ logic cũ có thể dùng `with_first_found` để chọn **một** file phù hợp. Thay vì ép sang `loop`, đôi khi bạn có thể dùng trực tiếp `lookup('ansible.builtin.first_found', ...)` trong tham số module và xử lý trường hợp không có file theo yêu cầu. Tương tự, `with_file` dùng để đọc nội dung một file có thể được thay bằng `lookup('ansible.builtin.file', ...)` và sử dụng ngay giá trị.

**Quy tắc:** Hãy hỏi “task này thực sự cần **lặp nhiều lần**, hay chỉ cần **chọn một giá trị**?” trước khi quyết định cấu trúc mới.

## 9. Phép biến đổi Jinja2 giúp tạo danh sách chính xác

Sức mạnh của `loop` là bạn có thể **chuẩn hóa dữ liệu trước**, dùng cùng một cách xử lý cho nhiều nguồn inventory, file biến và lookup.

### 9.1. Lọc dữ liệu trước khi lặp

Giả sử:

```yaml
vars:
  app_components:
    - name: api
      enabled: true
      port: 8080
    - name: admin
      enabled: false
      port: 9090
    - name: metrics
      enabled: true
      port: 9100
```

Chỉ duyệt thành phần được bật:

```yaml
- name: In cong cac thanh phan enabled
  ansible.builtin.debug:
    msg: "{{ item.name }}:{{ item.port }}"
  loop: "{{ app_components | selectattr('enabled', 'equalto', true) | list }}"
```

Nếu chỉ cần tên:

```yaml
- name: In ten thanh phan enabled
  ansible.builtin.debug:
    msg: "{{ item }}"
  loop: >-
    {{ app_components
       | selectattr('enabled', 'equalto', true)
       | map(attribute='name')
       | list }}
```

Nên dùng `selectattr` để tạo rõ danh sách mong muốn khi việc lọc thuộc logic dữ liệu. Nếu điều kiện còn phụ thuộc kết quả runtime hoặc chính task đó, dùng `when` cho từng item cũng hợp lý.

### 9.2. Làm rõ giá trị thiếu và dữ liệu rỗng

Khi dữ liệu là tùy chọn, có thể dùng:

```yaml
loop: "{{ optional_items | default([]) }}"
```

Nếu một biến **bắt buộc**, không nên mặc định thành list rỗng vì playbook sẽ không làm gì và có thể báo `ok` mặc dù thiếu cấu hình. Hãy kiểm tra trước:

```yaml
- name: Kiem tra danh sach dau vao
  ansible.builtin.assert:
    that:
      - required_items is defined
      - required_items | length > 0
    fail_msg: "required_items phai duoc khai bao va khong rong"
```

Khi dữ liệu đến từ `include_vars`, `group_vars` hoặc lookup plugin, hãy kiểm tra cả **kiểu dữ liệu** và **số phần tử** trước khi thao tác với các thành phần nhạy cảm như user, firewall hoặc quyền truy cập.

### 9.3. Dùng biến dẫn xuất để review dễ hơn

Nếu phép biến đổi quá dài, có thể tính danh sách một lần bằng `ansible.builtin.set_fact`:

```yaml
- name: Tao danh sach dich vu se xu ly
  ansible.builtin.set_fact:
    active_component_names: >-
      {{ app_components
         | selectattr('enabled', 'equalto', true)
         | map(attribute='name')
         | list }}

- name: Bao cao tung dich vu
  ansible.builtin.debug:
    msg: "{{ item }}"
  loop: "{{ active_component_names }}"
```

Điều này đặc biệt hữu ích khi bạn cần **in danh sách dự kiến**, kiểm tra bằng `assert`, rồi mới truyền cho task quản lý trạng thái. Đừng lạm dụng `set_fact` nếu biểu thức đơn giản, vì nó tạo thêm biến runtime và có thể làm tăng sự phức tạp về độ ưu tiên biến.

## 10. Di chuyển when, register và loop_control đúng ngữ nghĩa

### 10.1. when được đánh giá cho mỗi phần tử

Ví dụ:

```yaml
vars:
  users:
    - name: alice
      enabled: true
    - name: bob
      enabled: false

tasks:
  - name: Chi xu ly user enabled
    ansible.builtin.debug:
      msg: "{{ item.name }}"
    loop: "{{ users }}"
    when: item.enabled | bool
```

`when` được đánh giá theo **từng item**. Vì vậy `alice` được xử lý, `bob` bị bỏ qua (`skipped`); không phải cả task luôn được thực thi hoặc bị bỏ qua một lần duy nhất.

Trong `when:`, viết biểu thức trực tiếp, **không** bao quanh bằng `{{ ... }}`. Nếu `enabled` là tùy chọn, dùng cách kiểm tra rõ ràng như `item.enabled | default(false) | bool`. Nếu trường đó bắt buộc, hãy kiểm tra dữ liệu thay vì che lỗi bằng mặc định.

### 10.2. register trong task có loop

```yaml
- name: Kiem tra tung file
  ansible.builtin.stat:
    path: "{{ item }}"
  loop:
    - /etc/os-release
    - /etc/hostname
  register: checked_files

- name: In ket qua tung phan tu
  ansible.builtin.debug:
    msg: "path={{ item.item }} exists={{ item.stat.exists | default(false) }}"
  loop: "{{ checked_files.results }}"
```

Khi task có loop, biến `checked_files` thường có khóa **`results`** là danh sách kết quả từng item. Trong mỗi kết quả, `item.item` ở vòng lặp thứ hai là **giá trị phần tử của vòng lặp thứ nhất**, còn `item.stat` là dữ liệu module trả về.

Sau migration, hãy kiểm tra code đọc `registered_var.results`, đặc biệt nếu bạn thay đổi **cấu trúc `item`** (ví dụ từ `item.0`/`item.1` sang một dictionary từ `dict2items`, hoặc từ cặp chỉ số sang `index_var`). Cú pháp sau `register` không tự động được cập nhật.

### 10.3. Tên biến loop khi lồng include_tasks

Khi một task gọi `include_tasks` trong loop, các task được include có thể có vòng lặp riêng. Nếu cả hai đều dùng biến mặc định `item`, dễ xảy ra va chạm tên.

Ví dụ ý tưởng:

```yaml
- name: Chay nhom task cho tung service
  ansible.builtin.include_tasks: service_tasks.yml
  loop: "{{ service_names }}"
  loop_control:
    loop_var: service_item
```

Bên trong `service_tasks.yml`, bạn có thể dùng `service_item` cho phần tử vòng ngoài và đặt `loop_var` khác cho vòng trong:

```yaml
- name: In endpoint cua service
  ansible.builtin.debug:
    msg: "{{ service_item }} -> {{ endpoint_item }}"
  loop: "{{ endpoint_names }}"
  loop_control:
    loop_var: endpoint_item
```

Đây là **hai đoạn thuộc hai file minh họa**, không phải một file playbook chạy độc lập. Trong cấu trúc dự án thật, `service_tasks.yml` cần có mặt ở đường dẫn mà Ansible có thể tìm.

### 10.4. label giúp đọc log nhưng không bảo vệ bí mật

Với item là dictionary lớn, output mặc định có thể rất dài:

```yaml
- name: In tung thanh phan
  ansible.builtin.debug:
    msg: "port={{ item.port }}"
  loop: "{{ app_components }}"
  loop_control:
    label: "{{ item.name }}"
```

`label` chỉ rút gọn **nhãn item trong output vòng lặp**, không che giá trị nhạy cảm trong output module hoặc log. Với secrets, dùng chiến lược quản lý dữ liệu và `no_log: true` ở task cần thiết; tránh đưa bí mật vào log hoặc `debug`.

## 11. Bài lab hoàn chỉnh: so sánh dữ liệu trước và sau migration

Lab sử dụng `localhost` và `ansible.builtin.debug`/`assert` để **không cần thay đổi hệ thống**. Bạn có thể dán nguyên playbook và chạy trên control node có Ansible.

### 11.1. Inventory và cấu trúc

```text
ansible-loop-migration-lab/
├── inventory.ini
└── migrate.yml
```

File `inventory.ini`:

```ini
[lab]
localhost ansible_connection=local
```

### 11.2. Playbook migrate.yml

```yaml
---
- name: Kiem tra chuyen with_* sang loop
  hosts: lab
  gather_facts: false

  vars:
    package_sets:
      - [curl, jq]
      - [git]

    service_ports:
      api: 8080
      metrics: 9100

    environments: [dev, prod]
    regions: [north, south]

    user_specs:
      - name: alice
        groups: [developers, monitoring]
      - name: bob
        groups: [operators]

    server_names: [web01, web02]
    server_ports: [8081, 8082]

  tasks:
    - name: Kiem tra so phan tu mong doi
      ansible.builtin.assert:
        that:
          - "(package_sets | flatten(levels=1) | length) == 3"
          - "(service_ports | dict2items | length) == 2"
          - "(environments | product(regions) | list | length) == 4"
          - "(user_specs | subelements('groups') | length) == 3"
          - "server_names | length == server_ports | length"
        fail_msg: "Du lieu vong lap khong nhu mong doi"

    - name: with_items -> flatten(levels=1)
      ansible.builtin.debug:
        msg: "package={{ item }}"
      loop: "{{ package_sets | flatten(levels=1) }}"
      loop_control:
        label: "{{ item }}"

    - name: with_dict -> dict2items
      ansible.builtin.debug:
        msg: "service={{ item.key }} port={{ item.value }}"
      loop: "{{ service_ports | dict2items | sort(attribute='key') }}"
      loop_control:
        label: "{{ item.key }}"

    - name: with_nested -> product
      ansible.builtin.debug:
        msg: "env={{ item.0 }} region={{ item.1 }}"
      loop: "{{ environments | product(regions) | list }}"

    - name: with_subelements -> subelements filter
      ansible.builtin.debug:
        msg: "user={{ item.0.name }} group={{ item.1 }}"
      loop: "{{ user_specs | subelements('groups') }}"

    - name: with_together -> zip
      ansible.builtin.debug:
        msg: "server={{ item.0 }} port={{ item.1 }}"
      loop: "{{ server_names | zip(server_ports) | list }}"

    - name: with_indexed_items -> index_var
      ansible.builtin.debug:
        msg: "position={{ idx }} server={{ item }}"
      loop: "{{ server_names }}"
      loop_control:
        index_var: idx

    - name: Xem tong quan truoc khi ap dung task thay doi
      ansible.builtin.debug:
        msg:
          packages: "{{ package_sets | flatten(levels=1) }}"
          service_count: "{{ service_ports | length }}"
          pair_count: "{{ environments | product(regions) | list | length }}"
          user_group_count: "{{ user_specs | subelements('groups') | length }}"
```

Các task chỉ in dữ liệu; không cài package, không sửa user, không đụng firewall. Vì vậy bạn có thể đối chiếu danh sách item một cách an toàn.

### 11.3. Chạy thử

Từ thư mục lab:

```bash
ansible --version
ansible-inventory -i inventory.ini --graph
ansible-playbook -i inventory.ini migrate.yml --syntax-check
ansible-playbook -i inventory.ini migrate.yml
```

**Kết quả logic mong đợi:**

| Phép biến đổi | Số phần tử | Dữ liệu điển hình |
| --- | ---: | --- |
| `flatten(levels=1)` | 3 | `curl`, `jq`, `git` |
| `dict2items` | 2 | `api/8080`, `metrics/9100` |
| `product` | 4 | `dev/north`, `dev/south`, `prod/north`, `prod/south` |
| `subelements` | 3 | `alice/developers`, `alice/monitoring`, `bob/operators` |
| `zip` | 2 | `web01/8081`, `web02/8082` |
| `index_var` | 2 | `0/web01`, `1/web02` |

Tập trung vào **số phần tử, kiểu item và dữ liệu kết quả**, không chỉ việc playbook báo `ok`. Bước `--syntax-check` không chứng minh mọi biểu thức với dữ liệu runtime đã đúng; phải chạy lab thực để xác nhận.

### 11.4. Thử một trường hợp cố ý sai

Hãy đổi `server_ports: [8081, 8082]` thành `server_ports: [8081]`, rồi chạy lại. Task `assert` phải phát hiện hai danh sách khác độ dài **trước khi chạy task `zip`**. Đây là bài học quan trọng: một biểu thức Jinja2 có thể hợp lệ về cú pháp nhưng **mất dữ liệu nghiệp vụ** nếu bạn chọn phép biến đổi không phù hợp.

## 12. Chiến lược kiểm chứng khi di chuyển playbook đang vận hành

Đối với playbook đang dùng trong môi trường thật, không nên thay toàn bộ `with_*` rồi chạy ngay trên production. Tách công việc thành những thay đổi nhỏ có thể review và kiểm tra.

### 12.1. Ghi nhận hành vi ban đầu

Trước khi sửa một task, xác định:

- Kiểu dữ liệu đầu vào (list, list lồng nhau, dictionary, chuỗi, kết quả lookup).
- **Số lần chạy** trước đây và cấu trúc mỗi `item`.
- `when` kiểm tra điều kiện nào theo từng phần tử.
- `register` được những task tiếp theo sử dụng như thế nào.
- Module gọi có thay đổi trạng thái thật hay chỉ đọc dữ liệu.
- Play chọn nhóm nào, có dùng `delegate_to`, `become` hoặc biến môi trường không.

Nếu không chắc, tạo phiên bản thử chỉ dùng `ansible.builtin.debug` trên dữ liệu mẫu trước khi sửa task thật.

### 12.2. Đặt phép biến đổi trong biểu thức rõ ràng

Ví dụ, viết:

```yaml
loop: "{{ package_sets | flatten(levels=1) }}"
```

thể hiện chính xác ý định hơn là sửa nguồn dữ liệu theo cách khó giải thích chỉ để làm vòng lặp chạy được. Với tổ hợp hoặc cặp cha–con, giữ tên filter `product` hoặc `subelements` ngay tại nơi sinh danh sách để người review thấy được ý nghĩa.

### 12.3. Kiểm tra từng môi trường và host được chọn

Trước khi chạy:

```bash
ansible-playbook -i inventories/dev/hosts.yml site.yml --syntax-check
ansible-playbook -i inventories/dev/hosts.yml site.yml --list-hosts
```

Sau đó, với module thay đổi trạng thái có hỗ trợ check/diff:

```bash
ansible-playbook -i inventories/dev/hosts.yml site.yml \
  --limit web01 --check --diff
```

Các đường dẫn và host ở đây minh họa một cấu trúc dự án, **không phải file phải tồn tại trong lab ở mục 11**. `--check` không mô phỏng được mọi module; `--diff` không bảo đảm có nội dung khác biệt cho mọi task. Dữ liệu nhạy cảm có thể lộ qua diff hoặc output nếu không được bảo vệ.

Đối với cấu hình quan trọng, hãy thử trên host lab, xác minh trạng thái sau thực thi, rồi mới mở rộng phạm vi. Trong các hệ thống sử dụng roles, collections và Vault, kiểm tra cả khả năng nạp dữ liệu bí mật, độ ưu tiên biến và phiên bản collections trong môi trường thực thi.

## 13. Những lỗi phổ biến khi migration

| Triệu chứng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| `Invalid data passed to 'loop', it requires a list` | `lookup()` trả chuỗi hoặc biến đầu vào không phải list | Dùng `query()`, `wantlist=True` hoặc chuẩn hóa dữ liệu nguồn |
| Trước có 3 item, sau chỉ còn 2 item | `with_items` tự làm phẳng một cấp nhưng `loop` giữ list lồng nhau | Dùng `flatten(levels=1)`; xác minh dãy phần tử |
| Module nhận một list thay vì một chuỗi | Thiếu phép `flatten` phù hợp | Kiểm tra kiểu của `item` bằng `debug` |
| `item.key` hoặc `item.value` undefined | Dictionary chưa được chuyển thành cặp | Dùng `dict2items` hoặc cập nhật tên trường theo output thực |
| Tạo quá nhiều tổ hợp | Dùng `product` khi nghiệp vụ cần `zip` hoặc `subelements` | Phân biệt tích Descartes, ghép theo vị trí và cặp cha–con |
| Bị mất server/port cuối | Dùng `zip` với hai list khác độ dài | Kiểm tra độ dài hoặc dùng `zip_longest` với quy tắc xử lý rõ ràng |
| Chỉ số thay đổi sau migration | `index_var` đi cùng danh sách đã thay số phần tử hoặc dùng chỉ số khác gốc | So sánh index 0-based/1-based, kiểm tra flatten |
| Fileglob không thấy file trên host | Lookup `fileglob` chạy trên controller, không phải managed node | Dùng `ansible.builtin.find` khi cần file ở managed node |
| `when` báo field không tồn tại | Cấu trúc `item` đã đổi sau filter | Xem output `debug`, sửa biểu thức `item.*` |
| Task downstream đọc register sai | `results[*].item` thay đổi cấu trúc | Kiểm tra từng kết quả và cập nhật consumer |
| Nested loops dùng sai item | Vòng ngoài và trong cùng tên biến `item` | Đặt `loop_control.loop_var` khác nhau |
| Dòng log dài hoặc lộ bí mật | Item là dictionary lớn, hoặc output chứa secret | Dùng `label` để dễ đọc và `no_log` để bảo vệ dữ liệu khi phù hợp |
| `--syntax-check` đạt nhưng cấu hình khác trước | Biểu thức hợp lệ nhưng dãy item hoặc thứ tự khác | So sánh dữ liệu và hành vi trên lab, không chỉ kiểm tra YAML |

Một quy trình chẩn đoán thực tế:

```text
Phát hiện khác biệt sau migration
        |
        v
In input và danh sách đã biến đổi (không có secret)
        |
        v
So sánh số phần tử và cấu trúc item
        |
        v
Kiểm tra when, loop_control, register
        |
        v
Kiểm tra module và nơi nó thực thi
        |
        v
Chạy thử trên host giới hạn / kiểm tra thay đổi
```

Một task mới chạy không lỗi **không đảm bảo tương đương về ngữ nghĩa** với task cũ. Đây là rủi ro lớn nhất của việc chuyển đổi tự động hàng loạt.

## 14. Bài tập tự đánh giá

### Bài 1 — Danh sách lồng nhau

Cho:

```yaml
vars:
  groups_of_files:
    - [a.txt, b.txt]
    - [c.txt]
```

Task cũ dùng `with_items: "{{ groups_of_files }}"` và in `item`. **Hỏi:** dùng `loop` với biểu thức nào để vẫn thu được 3 tên file?

**Đáp án:** `loop: "{{ groups_of_files | flatten(levels=1) }}"`.

### Bài 2 — Map và tên biến

Cho:

```yaml
vars:
  accounts:
    alice: developer
    bob: operator
```

**Hỏi:** dùng phép biến đổi nào để vẫn truy cập `item.key`, `item.value` như `with_dict`?

**Đáp án:**

```yaml
loop: "{{ accounts | dict2items }}"
```

Kết quả là hai dictionary với khóa `key` và `value`.

### Bài 3 — Product hay zip?

Cho `environments=[dev, prod]` và `regions=[north, south]`. Cần triển khai ứng dụng vào **mọi tổ hợp** môi trường–vùng.

**Đáp án:** dùng `environments | product(regions) | list`, tạo **4** tổ hợp. `zip` chỉ tạo **2** cặp theo vị trí và không đáp ứng yêu cầu.

### Bài 4 — Phép ghép cha–con

Mỗi user có danh sách group riêng. Bạn chỉ muốn xử lý đúng những group đã gắn với user đó, không ghép chéo mọi user với mọi group.

**Đáp án:** dùng `user_specs | subelements('groups')` thay vì `product`.

### Bài 5 — Chỉ số

Cách cũ sử dụng `with_indexed_items` và in `item.0` cho vị trí đầu tiên. Cách mới dùng `loop_control.index_var: idx`.

**Đáp án:** in `idx`; giá trị đầu tiên là **0**. Nếu cần nhãn thứ tự bắt đầu từ 1, dùng `idx + 1`.

### Bài 6 — Đường dẫn file ở đâu?

Task cũ dùng `with_fileglob: 'files/*.conf'` khi chạy play trên `web01` và `web02`.

**Đáp án:** plugin tìm file trên **control node/EE** trong ngữ cảnh đường tìm kiếm của Ansible. Mẫu mới thường là `loop: "{{ query('ansible.builtin.fileglob', playbook_dir ~ '/files/*.conf') }}"`. Nó không quét thư mục `files` trên mỗi máy web.

### Bài 7 — Bộ lọc theo điều kiện

Cho danh sách:

```yaml
app_components:
  - {name: api, enabled: true}
  - {name: admin, enabled: false}
  - {name: metrics, enabled: true}
```

Hãy tạo list tên thành phần được bật.

**Một lời giải:**

```yaml
loop: >-
  {{ app_components
     | selectattr('enabled', 'equalto', true)
     | map(attribute='name')
     | list }}
```

Dãy `item` là `api`, `metrics`. Nếu task thao tác cấu hình thật, kiểm tra cách khai báo `enabled` để không nhầm chuỗi `"false"` với boolean `false`.

## 15. Checklist trước khi chấp nhận thay đổi

- [ ] Đã xác định hành vi thực tế của `with_*` cũ, không chỉ tên cú pháp.
- [ ] `loop` nhận danh sách có đúng **số phần tử, kiểu dữ liệu, thứ tự và cấu trúc item** cần thiết.
- [ ] `with_items` được kiểm tra về `flatten(levels=1)`; `with_flattened` về `flatten`.
- [ ] `with_dict` dùng `dict2items` và các tham chiếu `item.key`/`item.value` vẫn đúng.
- [ ] Phân biệt `product` với `zip` và `subelements`; kiểm tra nguy cơ tạo tổ hợp ngoài ý muốn.
- [ ] Nếu dùng `zip`, xác minh độ dài các list hoặc có quy tắc rõ cho phần tử thiếu.
- [ ] Với vòng lặp chỉ số, đã đối chiếu `index_var` và cơ số chỉ số.
- [ ] Với lookup plugin, đã xác nhận dữ liệu đến từ control node/EE hay managed node và dùng `query()`/`wantlist=True` khi cần list.
- [ ] Đã rà `when`, `register.results`, `item`, `loop_control.loop_var` và các task phụ thuộc.
- [ ] Đã xem output có chứa thông tin nhạy cảm không; `label` không thay thế `no_log`.
- [ ] Đã thử biến đổi trên dữ liệu mẫu bằng `debug` và `assert` trước khi dùng module thay đổi hạ tầng.
- [ ] Đã kiểm tra `--syntax-check`, `--list-hosts`, phạm vi `--limit` và `--check --diff` với module có hỗ trợ.
- [ ] Khi chạy thật, đã xác minh trên một host/lab rồi mới mở rộng triển khai qua inventory và roles.

**Kết luận:** `loop` giúp vòng lặp Ansible tường minh hơn khi dữ liệu được chuẩn hóa bằng Jinja2 và `query()`. Nhưng một lần migration tốt phải **giữ nguyên ý nghĩa nghiệp vụ**: từ cách tạo `item`, điều kiện `when`, kết quả `register` đến số lượng thao tác và host được chọn. Khi chứng minh được sự tương đương trên dữ liệu thử nghiệm, bạn mới nên đưa cú pháp mới vào playbook cấu hình hạ tầng đang vận hành.

