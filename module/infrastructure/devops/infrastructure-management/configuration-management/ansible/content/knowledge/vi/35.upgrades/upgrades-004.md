# Rà soát thay đổi templating từ ansible-core 2.19

**ansible-core 2.19** thay đổi sâu cơ chế đánh giá Jinja2 và dữ liệu biến của Ansible. Đây không đơn thuần là nâng phiên bản package: một số biểu thức vốn được các bản cũ chấp nhận dù sai kiểu, một số đoạn template được render nhiều lần, hoặc một số kết quả bị chuyển kiểu ngầm có thể **báo lỗi hoặc trả kiểu khác** sau khi nâng cấp. Ngược lại, việc phát hiện lỗi sớm và phân biệt chuỗi đáng tin cậy với dữ liệu từ nguồn bên ngoài giúp tăng tính an toàn, khả năng chẩn đoán và hiệu năng.

Bài thuộc chương **Nâng cấp** của module **DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE**. Nội dung gắn trực tiếp với inventory, playbook, roles, collections, filters, Jinja2, Vault, kiểm tra thay đổi trước khi chạy và vận hành nhiều host. Mục tiêu là **rà soát có hệ thống những chỗ dễ vỡ khi chuyển từ ansible-core 2.18 lên 2.19**, sửa theo cách giữ đúng ý định nghiệp vụ và thiết kế cổng kiểm thử trước khi triển khai.

Tài liệu nền chính là [Ansible-core 2.19 Porting Guide](https://docs.ansible.com/projects/ansible-core/2.19/porting_guides/porting_guide_core_2.19.html). Cần đọc cùng changelog của bản vá **2.19.x** thực tế mà tổ chức định cài. Những ví dụ trong bài là mẫu giáo dục; chúng không phải báo cáo đã chạy kiểm thử trên hạ tầng thật.

Sau bài học, bạn cần có khả năng:

1. Nhận diện **conditional không trả boolean**, cú pháp **multi-pass templating**, lỗi kiểu dữ liệu khi dùng **native Jinja**.
2. Hiểu **Data Tagging** và cơ chế **template trust** mới, không tìm cách bỏ qua kiểm soát bảo mật.
3. Sửa các trường hợp **range**, **None**, **undefined**, **default**, **omit** và đánh giá lười (*lazy templating*).
4. Rà cả **filter/lookup/inventory/vars plugin** tự phát triển, không chỉ các file playbook.
5. So sánh đầu ra trước/sau trên môi trường cô lập, giữ bằng chứng và xác định điều kiện cho phép nâng phiên bản production.

## 1. Phạm vi thay đổi và lý do phải kiểm tra kỹ

Trước 2.19, engine templating có nhiều hành vi kế thừa: các giá trị đôi lúc được ép thành chuỗi rồi phân tích lại thành literal, nhiều cấu trúc biến được render sâu ngay khi truy cập, và nhiều điều kiện nhận một giá trị truthy thay vì boolean thật. Những hành vi này có thể che lỗi trong playbook.

Từ 2.19, những thay đổi đáng chú ý gồm:

| Nhóm | Điểm khác biệt | Rủi ro khi nâng cấp |
| --- | --- | --- |
| **Conditional** | Yêu cầu kết quả boolean; loại bỏ chấp nhận truthy không đúng kiểu theo mặc định | **when**, **assert**, **failed_when**, **until** đang dùng chuỗi/list/dict thay vì biểu thức so sánh |
| **Template trust** | Chỉ chuỗi có nguồn gốc được tin cậy mới có thể được diễn giải như template | Dynamic inventory/vars/lookup plugin tự tạo chuỗi Jinja có thể không còn render |
| **Multi-pass** | Không hỗ trợ render lại cú pháp Jinja xuất hiện trong chuỗi đã được dựng | Điều kiện xây từ chuỗi và toán tử chèn động có thể lỗi |
| **Native Jinja** | Luôn dùng native mode, cải thiện giữ kiểu và không còn bước parse literal cuối | List bị ép string, giá trị None, kiểu dữ liệu bất ngờ |
| **Lazy templating** | Đánh giá các phần tử lồng nhau khi cần, cache trong phạm vi template operation | Filter/test trên container có undefined bên trong cho hành vi khác |
| **range** | Kết quả là range object; cần đổi rõ sang list khi dùng như list | Lỗi không lưu trữ được type range |
| **omit trong loop** | Placeholder không truyền xuyên từ loop item sang task như trước | Thuộc tính item bị thiếu và task báo undefined |
| **Thông báo lỗi** | Có thêm vị trí/nguồn biến và phát hiện undefined tốt hơn | Logic sai từng bị bỏ qua nay làm job FAIL |
| **Plugin/module nội bộ** | Thay đổi dữ liệu có gắn tag, custom types, lỗi và return JSON | Plugin tự viết cần chỉnh API/cách xử lý kiểu |

Không phải mọi playbook đều phải sửa. Nhiều template, vars files và module có sẵn vẫn tương thích. Vì thế, **không refactor hàng loạt chỉ vì đổi version**; hãy tìm những hành vi bị ảnh hưởng và kiểm chứng chúng bằng test thực tế.

### Hai lớp phải phân biệt

**Tính hợp lệ của code** khác **tính đúng sau áp dụng**:

- **Syntax check** có thể phát hiện YAML/playbook/module không parse được, nhưng không đảm bảo mọi conditional/lookup/template chỉ phát sinh lúc chạy đều được kiểm tra.
- **Runtime test** cần cho template có biến host, Vault, facts, plugin bên ngoài và task chạy trong từng nhánh.
- **Hậu kiểm nghiệp vụ** cần xác nhận file cấu hình sau render, trạng thái dịch vụ và dữ liệu nhận được thực sự đúng.

## 2. Ranh giới thực thi và nơi thay đổi ảnh hưởng

Templating và filter/lookup thường được xử lý **bên phía control node hoặc Execution Environment**. Vì vậy, khi upgrade ansible-core trong runner, ngay cả các host từ xa không đổi phiên bản OS cũng có thể nhận cấu hình render khác.

~~~mermaid
flowchart LR
    A[Git: playbooks, roles, vars, templates] --> B[Controller / EE dùng ansible-core 2.19]
    C[Inventory và dữ liệu từ plugin] --> B
    D[Vault / nguồn secret] --> B
    B --> E[Biểu thức Jinja + Data Tagging]
    E --> F[Module và task arguments]
    F --> G[Managed hosts / Network / Cloud API]
    G --> H[Hậu kiểm cấu hình và trạng thái]
~~~

Ví dụ một file **app.conf.j2** có thể dùng cùng role và inventory như trước, nhưng **loại dữ liệu Jinja trả về** khác, dẫn đến cổng ứng dụng, danh sách upstream hoặc giá trị JSON khác. Khi controller chạy trong container EE, phải kiểm tra chính image phiên bản mới, không chỉ Ansible cài trong laptop.

Cần chốt ít nhất: **Git commit**, **ansible-core patch version**, **Python**, **Jinja2**, **collections**, **EE image digest**, **inventory revision** và biến môi trường/credential source. Nếu nhiều yếu tố đổi cùng lúc, khó biết lỗi do đâu.

## 3. Conditionals từ 2.19: kết quả phải là boolean

Ansible 2.19 phát hiện điều kiện có kết quả không phải boolean và theo mặc định báo lỗi. Trong các bản cũ, nhiều giá trị như chuỗi không rỗng hoặc dict không rỗng bị coi là **truthy**, đôi khi làm che lỗi logic.

### 3.1. Chuỗi truthy không còn là điều kiện hợp lệ

**Không nên dùng:**

~~~yaml
---
- name: Ví dụ điều kiện sai kiểu
  hosts: localhost
  gather_facts: false
  tasks:
    - name: Điều kiện dựa vào chuỗi hostname
      ansible.builtin.debug:
        msg: Hostname tồn tại
      when: inventory_hostname
~~~

**Nên dùng boolean rõ ràng:**

~~~yaml
- name: Kiểm tra hostname không rỗng
  ansible.builtin.assert:
    that:
      - inventory_hostname is defined
      - inventory_hostname | length > 0
~~~

Biểu thức **inventory_hostname | length > 0** trả boolean. Với biến dạng chuỗi trong **when**, viết phép so sánh hoặc test có kết quả boolean, không dựa vào một chuỗi tự chuyển sang true.

### 3.2. Một phần của biểu thức bị đặt trong dấu nháy

**Sai ý định:**

~~~yaml
- name: Điều kiện có nhánh chuỗi luôn truthy
  ansible.builtin.assert:
    that:
      - "inventory_hostname is defined and 'inventory_hostname | length > 0'"
~~~

Phần sau **and** là một string literal, không phải lệnh kiểm tra độ dài. Sửa:

~~~yaml
- name: Điều kiện so sánh đúng
  ansible.builtin.assert:
    that:
      - inventory_hostname is defined and inventory_hostname | length > 0
~~~

### 3.3. YAML parsing có thể biến một expression thành dict

Trong YAML, dấu hai chấm và khoảng trắng có thể được hiểu là một mapping, khiến **assert.that** nhận object thay vì expression string.

**Dễ lỗi:**

~~~yaml
- name: Kiểm tra một message có dấu hai chấm
  ansible.builtin.assert:
    that:
      - result.msg == "key: value"
~~~

**An toàn hơn:**

~~~yaml
- name: Bảo toàn cả biểu thức dưới dạng string YAML
  ansible.builtin.assert:
    that:
      - 'result.msg == "key: value"'
~~~

Khi câu điều kiện chứa ký tự YAML đặc biệt, quote cả expression; không nhầm dấu quote bên trong expression với dấu quote của YAML.

### 3.4. Sai dấu phẩy hoặc thứ tự toán tử

Ví dụ **1 == 2,** không phải một boolean expression hợp lệ của Ansible. Một số lỗi cú pháp trước đây có thể bị che thành giá trị truthy. Tương tự, **~** nối chuỗi có thứ tự ưu tiên khác phép kiểm tra **is**:

~~~yaml
# Dễ ra biểu thức sai ý nghĩa
- ansible.builtin.assert:
    that:
      - inventory_hostname is contains "local" ~ "host"
~~~

Chỉ rõ ngoặc nếu muốn nối chuỗi rồi kiểm tra:

~~~yaml
- ansible.builtin.assert:
    that:
      - inventory_hostname is contains("local" ~ "host")
~~~

**Quy tắc nâng cấp:** với mọi điều kiện quan trọng, có thể trả lời rõ *biểu thức cuối cùng có kiểu boolean không?* và *nó có đúng ý định kiểm tra không?*. Đừng chỉ thêm **| bool** bừa bãi để làm 2.19 chấp nhận; phép chuyển đổi có thể che dữ liệu sai schema.

## 4. Không còn multi-pass templating cho biểu thức động

Trước đây có nội dung dựa vào việc một chuỗi được render Jinja rồi **được diễn giải thêm lần nữa như expression**. Mô hình đó không an toàn nếu chuỗi do nguồn ngoài điều khiển, bởi Jinja expression có thể thực thi code trên controller.

### 4.1. Không chèn dấu {{ }} bên trong conditional expression

**Không hợp lệ:**

~~~yaml
- name: Biểu thức bị lồng template
  ansible.builtin.assert:
    that:
      - "1 + {{ value }} == 2"
  vars:
    value: 1
~~~

**Đúng:**

~~~yaml
- name: Dùng tham chiếu biến trực tiếp trong expression
  ansible.builtin.assert:
    that:
      - 1 + value == 2
  vars:
    value: 1
~~~

Trong **when/that/failed_when/until**, dùng cú pháp expression Jinja trực tiếp, không bọc biến bằng **{{ }}**. Còn trong chuỗi cần render như **msg**, **dest** hoặc nội dung template, **{{ }}** có vai trò bình thường.

### 4.2. Không xây toán tử điều kiện từ một chuỗi

**Không nên dùng:**

~~~yaml
- name: Ghép toán tử động để quyết định PASS
  ansible.builtin.assert:
    that:
      - "inventory_hostname {{ comparison }} 'localhost'"
  vars:
    comparison: "=="
~~~

Biểu thức cần là code được định nghĩa bởi playbook, không phải một đoạn source được tạo động từ string. Nếu muốn chọn kiểu so sánh theo metadata, **khai báo các trường hợp hợp lệ**:

~~~yaml
- name: Chỉ hỗ trợ hai chế độ đã được duyệt
  ansible.builtin.assert:
    that:
      - comparison_mode in ['exact', 'prefix']
      - >-
        (comparison_mode == 'exact' and inventory_hostname == expected_name)
        or
        (comparison_mode == 'prefix' and inventory_hostname is match('^' ~ expected_prefix))
  vars:
    comparison_mode: exact
    expected_name: localhost
    expected_prefix: local
~~~

Lưu ý **expected_prefix** trong ví dụ phải là một pattern đã được kiểm soát; nếu giá trị từ bên ngoài được ghép vào regex, cần validate/escape phù hợp. Với dữ liệu chỉ cần kiểm tra tiền tố chuỗi, có thể chọn phép xử lý chuỗi an toàn thay vì tự xây regex.

**Không có lựa chọn “bật lại đánh giá nhiều lần” an toàn cho dữ liệu không tin cậy.** Cách sửa bền vững là tách **dữ liệu** khỏi **cú pháp biểu thức**.

## 5. Data Tagging và mô hình tin cậy mới của template

Một thay đổi mang ý nghĩa bảo mật lớn trong 2.19 là **đảo mô hình template trust**:

- **Trước 2.19:** phần lớn chuỗi được mặc định xem như có thể render Jinja, ngoại trừ các chuỗi được bọc dấu hiệu **unsafe** từ nguồn không tin cậy.
- **Từ 2.19:** chỉ chuỗi **được đánh dấu đến từ nguồn đáng tin** mới có thể được coi là template để render; chuỗi ngoài không có trust tag được sử dụng như dữ liệu.
- Dữ liệu không đáng tin **vẫn được tham chiếu bên trong template đáng tin**. Điều bị chặn là coi chính chuỗi không đáng tin ấy thành source Jinja và thực thi.

Sự khác biệt này quan trọng vì một chuỗi được trả về từ API, module hoặc inventory plugin có thể chứa ký tự giống biểu thức Jinja. Nó **không được phép tự trở thành code** chỉ vì một biến khác tham chiếu nó.

### Ví dụ mang tính khái niệm

Tưởng tượng module đọc một trường description từ API với giá trị văn bản:

~~~text
Hello {{ inventory_hostname }}
~~~

Nếu description đến từ nguồn bên ngoài không tin cậy, bạn không nên thiết kế playbook với kỳ vọng **dòng trên sẽ được render lại** thành hostname. Hãy coi nó là **text data**, có thể hiển thị hoặc ghi theo policy. Muốn tạo lời chào có hostname, đặt cú pháp Jinja trong template do bạn review:

~~~jinja2
Hello {{ inventory_hostname }}
~~~

Đừng “sửa” bằng cách tạo một cơ chế tùy ý render string trả từ API; điều đó có thể làm mất ranh giới tin cậy mà 2.19 chủ động bảo vệ.

### Nguồn thường được đánh dấu đáng tin

Theo Porting Guide, phần lớn chuỗi template đến từ **playbooks, roles, variable files và phần lớn inventory plugins built-in** được xử lý để giữ khả năng tương thích. Điều này **không đồng nghĩa mọi file/biến đều an toàn** nếu người không tin cậy có quyền sửa repository.

**Template trust tag là cơ chế engine**, còn Git review, phân quyền repository, Vault và hạn chế quyền runner vẫn bắt buộc.

### Khi cần điều tra chuỗi không được render

Tài liệu 2.19 mô tả biến môi trường thử nghiệm:

~~~bash
# Chỉ bật khi điều tra/lab, không phải giải pháp production lâu dài
_ANSIBLE_TEMPLAR_UNTRUSTED_TEMPLATE_BEHAVIOR=warning \
  ansible-playbook -i inventories/lab/hosts.yml site.yml
~~~

Giá trị được mô tả gồm **ignore** (mặc định: dùng như chuỗi gốc), **warning**, **error**. Tùy chọn này được Ansible ghi rõ là **experimental, có thể thay đổi**, và nên dùng để tìm nguồn string không đáng tin chứ không phải cấp trust cho chúng.

**Ranh giới đúng:** thay đổi cách thiết kế template hoặc nguồn dữ liệu; không gắn trust bừa bãi để cố phục hồi việc thực thi chuỗi không đáng tin.

## 6. Jinja native mode là chế độ duy nhất: giữ kiểu dữ liệu rõ ràng

Trước 2.19, Ansible có hai kiểu templating liên quan đến native/string mode; một số kết quả chuỗi còn được phân tích lại như Python literals. Từ 2.19, **native Jinja mode luôn được dùng** và **không còn bước đánh giá literal cuối**. Tùy chọn cấu hình chọn chế độ native cũ đã bị deprecated và không còn tác dụng.

Hệ quả thực tế: kết quả **list** vẫn là list khi pipeline filter xử lý phần tử theo kiểu dữ liệu, còn một filter tạo **chuỗi biểu diễn list** không được ngầm chuyển lại thành list.

### 6.1. Lỗi: áp dụng replace trực tiếp vào list

**Dễ lỗi kiểu:**

~~~yaml
- name: Dùng replace như filter chuỗi trên cả list
  ansible.builtin.debug:
    msg: "{{ ['test1', 'test2'] | replace('test', 'prod') }}"
~~~

**replace** xử lý string; khi nhận list, nó có thể tạo một string biểu diễn list. Kết quả giống văn bản **['prod1', 'prod2']** nhưng **kiểu thật là string**, không phải list.

**Sửa:**

~~~yaml
- name: Áp dụng replace cho từng phần tử
  ansible.builtin.debug:
    msg: >-
      {{
        ['test1', 'test2']
        | map('replace', 'test', 'prod')
        | list
      }}
~~~

Kết quả mang kiểu list gồm **prod1** và **prod2**. Việc thêm **| list** ở đây minh bạch rằng giá trị cuối là danh sách được materialize, thích hợp khi pass cho module nhận list.

### 6.2. Không phụ thuộc vào chuỗi “trông giống JSON/list”

Nếu nhận một chuỗi JSON từ API/file và muốn list/dict, **parse tường minh**:

~~~yaml
- name: Chuyển chuỗi JSON thành cấu trúc
  ansible.builtin.set_fact:
    parsed_items: "{{ json_payload | from_json }}"
~~~

Trong ví dụ, **json_payload** phải có nguồn và schema đã được kiểm tra, đồng thời giới hạn kích thước trước parse nếu là dữ liệu lớn. Không dựa vào hành vi cũ tự diễn giải một chuỗi giống **[1, 2]** thành list.

Khi bắt buộc chuyển sang chuỗi để ghi file/HTTP body, dùng **to_json**, **to_yaml**, **string** hoặc cơ chế render thích hợp, và chọn định dạng rõ ràng.

### 6.3. Xác nhận kiểu dữ liệu chứ không chỉ giá trị hiển thị

~~~yaml
- name: Ràng buộc schema đầu ra
  ansible.builtin.assert:
    that:
      - service_ports is sequence
      - service_ports is not string
      - service_ports | length == 2
      - service_ports[0] is integer
~~~

Một debug nhìn giống **[8080, 8443]** chưa chắc chứng minh biến có kiểu list; cần **assert/test** để giữ hợp đồng với module và template.

## 7. Giá trị None và chuỗi rỗng cần được phân biệt

Trong các bản trước, một số template trả **None** đã ngầm trở thành **chuỗi rỗng**. Từ 2.19, giá trị cuối có thể giữ **None**. Điều này ảnh hưởng input module, test **is none**, việc ghi file hoặc biến được dùng trong conditionals.

Ví dụ template không có nhánh else:

~~~yaml
- name: Biểu thức có thể trả None
  ansible.builtin.set_fact:
    display_text: |-
      {% if feature_enabled %}enabled{% endif %}
  vars:
    feature_enabled: false
~~~

Nếu thiết kế yêu cầu **display_text** luôn là chuỗi, trả giá trị mặc định **tường minh**:

~~~yaml
- name: Luôn trả text khi cần chuỗi
  ansible.builtin.set_fact:
    display_text: |-
      {% if feature_enabled %}enabled{% else %}{{ "" }}{% endif %}
  vars:
    feature_enabled: false
~~~

Nếu nghiệp vụ chấp nhận **None**, kiểm tra nó đúng nghĩa thay vì cố ép sang **""**:

~~~yaml
- name: Ví dụ xác định fallback cho nullable
  ansible.builtin.set_fact:
    output_text: "{{ maybe_text if maybe_text is not none else '' }}"
~~~

Mẫu trên giả định **maybe_text** đã được định nghĩa. Nếu biến còn có thể undefined, hãy xác định chính sách riêng bằng **is defined** và **default**.

**Chi tiết theo bản vá:** Porting Guide ghi rõ **từ ansible-core 2.19.1**, module options loại **string** chấp nhận **None** và chuyển thành chuỗi rỗng. Vì vậy, lỗi ở 2.19.0 và các bản vá sau có thể khác nhau. Tuy nhiên, **không dựa vào ép kiểu ngầm** khi logic nghiệp vụ cần phân biệt giá trị vắng mặt với chuỗi rỗng.

## 8. range() trả range object: đổi sang list khi cần

Jinja **range()** trước đây cho kết quả phụ thuộc ngữ cảnh/native mode. Từ 2.19, nó giữ **range object**, và một giá trị **range** độc lập không phải kiểu được hỗ trợ để lưu như biến kết quả cuối.

**Có thể lỗi ở vị trí cần một list:**

~~~yaml
- name: Loop với range chưa chuyển
  ansible.builtin.debug:
    msg: "{{ item }}"
  loop: "{{ range(0, 3) }}"
~~~

**Nên chuyển tường minh:**

~~~yaml
- name: Loop trên list có ba phần tử
  ansible.builtin.debug:
    msg: "{{ item }}"
  loop: "{{ range(0, 3) | list }}"
~~~

Với **range** lồng trong list, cũng phải quyết định bạn muốn giữ **dữ liệu list** hay chuỗi biểu diễn:

~~~yaml
- name: Chuyển từng range thành list
  ansible.builtin.debug:
    msg: "{{ [range(0, 2), range(7, 10)] | map('list') | list }}"
~~~

Tránh tạo range cực lớn rồi **| list** trong một biến chỉ để đếm số phần tử; việc materialize có thể tiêu tốn đáng kể RAM. Nếu cần danh sách thật, xác định giới hạn phần tử và kiểm soát size trước khi mở rộng.

## 9. Lazy templating: chỉ đánh giá phần tử được truy cập

2.19 trì hoãn nhiều thao tác resolve/recursive templating cho đến khi giá trị thực sự được sử dụng. Các kết quả trung gian có thể được cache trong **một template operation**, giảm việc render lặp những cấu trúc lớn.

Ví dụ:

~~~yaml
- name: Kiểm tra biến lồng với giá trị chưa xác định
  ansible.builtin.assert:
    that:
      - complex_var is defined
      - complex_var.nested is undefined
  vars:
    complex_var:
      nested: "{{ missing_reference }}"
~~~

Với lazy templating, container **complex_var** có thể được xem là đã định nghĩa ngay cả khi phần tử **nested** bên trong chưa resolve được. Khi truy cập chính **complex_var.nested**, lỗi/undefined mới bộc lộ.

### 9.1. default trên container không giống default trên field

~~~yaml
- name: Chỉ minh họa khác biệt về thời điểm truy cập
  ansible.builtin.assert:
    that:
      - complex_var is defined
      - (complex_var | default(fallback)).nested is undefined
      - complex_var.nested is undefined
  vars:
    complex_var:
      nested: "{{ missing_reference }}"
    fallback:
      nested: safe
~~~

**default(fallback)** ở cấp **complex_var** không có lý do để áp dụng, vì object container đã tồn tại. Nếu muốn fallback cho chính nested field, phải đặt logic vào **cấp field** và xét đúng trường hợp undefined:

~~~yaml
- name: Lấy fallback cho trường nested
  ansible.builtin.set_fact:
    effective_nested: "{{ complex_var.nested | default('safe') }}"
  vars:
    complex_var:
      nested: "{{ missing_reference }}"
~~~

Dùng default theo từng field có thể giúp logic rõ ràng hơn, nhưng **không nên mặc định che lỗi** nếu missing_reference phải là biến bắt buộc. Trong trường hợp đó hãy dùng **assert/mandatory** để dừng play thay vì silently fallback.

### 9.2. Tối ưu hóa không đồng nghĩa lỗi đã biến mất

Lazy evaluation có thể khiến lỗi trong nhánh dữ liệu **chưa dùng** không xuất hiện, hoặc xuất hiện **muộn hơn** khi plugin truy cập sâu. Vì vậy, khi nâng cấp:

- Kiểm tra field thực sự cần sử dụng, không chỉ test container **is defined**.
- Xác định biến nào bắt buộc bằng **assert**.
- Thêm test cho nhánh optional và nhánh có undefined.
- Với dữ liệu hostvars lớn, không serialize mọi biến chỉ để “kiểm tra” — thao tác đó có thể buộc engine đánh giá nhiều dữ liệu và có nguy cơ làm lộ secrets.

## 10. omit trong loop không truyền placeholder như trước

Placeholder **omit** được Ansible dùng để bỏ hẳn một tham số tùy chọn. Trong 2.19, giá trị resolve thành **omit** trong loop item có thể bị loại ngay khi item được template, thay vì “rò” sang bước template của task.

**Cách cũ dễ lỗi:**

~~~yaml
- name: Item có field được bỏ qua
  ansible.builtin.debug:
    msg: "{{ item.msg }}"
  loop:
    - msg: "{{ omit }}"
~~~

**Cách tương thích hơn:**

~~~yaml
- name: Chuyển undefined thành omit ở vị trí tham số task
  ansible.builtin.debug:
    msg: "{{ item.msg | default(omit) }}"
  loop:
    - msg: "{{ omit }}"
~~~

Ví dụ debug đơn giản giúp thấy cơ chế; trong thực tế **default(omit)** thường dùng ở **tham số module tùy chọn**. Khi key có thể vắng mặt trong loop item, dùng **item.key | default(omit)** ngay ở nơi truyền tham số cho module.

**Đừng dùng omit để bỏ qua một kiểm tra bảo mật bắt buộc.** Nếu file owner, IAM policy hay host scope phải được chỉ định, thiếu key nên làm task FAIL bằng assert trước, chứ không bỏ trường đó một cách im lặng.

## 11. Undefined được phát hiện rõ hơn ở filter và test

Một số filter/test Jinja cũ xử lý giá trị undefined bằng cách vô tình che lỗi. Trong 2.19, những tham chiếu sai đến phần tử của kết quả module có thể được phát hiện.

Ví dụ **stat** trả thuộc tính trạng thái trong **result.stat**:

**Sai:**

~~~yaml
- name: Kiểm tra stat với path không tồn tại
  ansible.builtin.stat:
    path: /does-not-exist
  register: file_result
  failed_when: file_result.exists is false
~~~

**Sửa:**

~~~yaml
- name: Kiểm tra chính xác schema stat result
  ansible.builtin.stat:
    path: /does-not-exist
  register: file_result
  failed_when: file_result.stat.exists is false
~~~

Trong ví dụ này **failed_when** làm task báo FAIL nếu path vắng mặt, nhằm mô tả chủ đích kiểm tra. Thực tế có thể dùng task **assert** riêng cho dễ đọc:

~~~yaml
- name: Yêu cầu file phải tồn tại
  ansible.builtin.assert:
    that:
      - file_result.stat.exists
~~~

Một lỗi schema kiểu **file_result.exists** có thể đã bị che khi đi qua **is false** ở bản cũ; nay nó không còn được xử lý như trường hợp giá trị false hợp lệ. Cần **đọc tài liệu return values của module**, không chỉ sửa bằng **| default(false)** để làm lỗi biến mất.

### Xử lý fallback phải đúng ý nghĩa

- **is defined**: biến/field có tồn tại không?
- **is undefined**: biến/field không tồn tại?
- **is none**: tồn tại nhưng giá trị là None?
- **| default(...)**: fallback cho undefined; khi cần xử lý giá trị false/empty cũng phải chọn rõ semantics của filter.
- **assert**: biểu đạt điều kiện nghiệp vụ bắt buộc phải đạt.

Nếu một trường bắt buộc từ API/module bị thiếu, **FAIL rõ ràng** thường an toàn hơn trả fallback rỗng rồi tiếp tục cấu hình production.

## 12. vars_files và giới hạn scope của biến

Porting Guide chỉ ra rằng một số tham chiếu biến undefined trong đường dẫn **vars_files** trước kia bị bỏ qua im lặng, còn từ 2.19 sẽ xuất hiện warning.

Ví dụ khó hoạt động theo mong đợi:

~~~yaml
---
- name: Ví dụ vars_files tham chiếu biến không có tại play scope
  hosts: all
  vars_files:
    - "{{ inventory_dir }}/vars_files/bar.yml"
  tasks:
    - ansible.builtin.debug:
        msg: Kiểm tra vars_files
~~~

**inventory_dir** trong ngữ cảnh này có thể là biến có scope theo host, không khả dụng ở thời điểm **vars_files** được xử lý ở play level. Tăng độ verbose không làm thay đổi quy tắc scope.

Thay vì dựa vào biến chưa có, có thể tổ chức đường dẫn **tương đối với playbook** hoặc dùng biến hợp lệ ở scope thích hợp, sau khi xác minh path resolution thực tế:

~~~yaml
---
- name: Nạp vars file cạnh playbook bằng đường dẫn đã kiểm soát
  hosts: all
  vars_files:
    - "{{ playbook_dir }}/vars_files/bar.yml"
  tasks:
    - ansible.builtin.assert:
        that:
          - example_setting is defined
~~~

Ví dụ giả định file **vars_files/bar.yml** tồn tại trong thư mục playbook. Với biến cấu hình riêng cho host/group, ưu tiên **group_vars/host_vars** hoặc cơ chế nạp biến ở task phù hợp thay vì buộc host-scoped variables xuất hiện tại play scope.

Warning là tín hiệu cần rà soát: một vars file lẽ ra phải nạp nhưng bị bỏ qua có thể khiến playbook dùng defaults không mong muốn.

## 13. bool filter và điều kiện async_status

Có hai trường hợp liên quan nhưng không hoàn toàn trùng với các thay đổi core engine.

### 13.1. bool filter phải nhận input được hỗ trợ

Từ 2.19, **ansible.builtin.bool** chỉ nhận một tập giá trị boolean quen thuộc, như **True/False**, **1/0**, chuỗi không phân biệt hoa thường **yes/no**, **on/off**, **true/false**, **"1"/"0"**. Các giá trị khác có thể cho deprecation warning, thay vì được chuyển đổi rộng theo truthiness của Python.

Ví dụ không nên dựa vào:

~~~yaml
- name: Không dùng bool để diễn giải chuỗi bất kỳ
  ansible.builtin.assert:
    that:
      - app_mode | bool
  vars:
    app_mode: enterprise
~~~

**enterprise** không phải một cách biểu diễn boolean. Nếu nghiệp vụ có danh sách mode, hãy kiểm tra membership:

~~~yaml
- name: Mode phải thuộc enum được duyệt
  ansible.builtin.assert:
    that:
      - app_mode in ['standard', 'enterprise']
  vars:
    app_mode: enterprise
~~~

Nếu input là một feature flag, chuẩn hóa schema tại nguồn để có boolean thật, rồi kiểm tra rõ ràng. Porting Guide ghi các coercion không hợp lệ có cảnh báo và dự kiến trở thành lỗi trong **ansible-core 2.23**; với việc nâng cấp sau 2.19, nên xử lý ngay thay vì hoãn.

### 13.2. async_status có các test phù hợp hơn integer truthy

Với tác vụ bất đồng bộ, không dùng trực tiếp các thuộc tính integer **started**/**finished** như boolean condition. Hãy dùng test plugin:

~~~yaml
- name: Theo dõi công việc async đang chạy
  ansible.builtin.async_status:
    jid: "{{ async_task.ansible_job_id }}"
  register: async_result
  until: async_result is finished
  retries: 12
  delay: 5
~~~

Ví dụ giả định **async_task** chứa **ansible_job_id** từ một task async đã chạy trước đó. **is finished** thể hiện kiểm tra boolean phù hợp, không dựa vào integer như **async_result.finished**. Cần xử lý timeout và trạng thái lỗi riêng; không coi việc polling kết thúc là bằng chứng nghiệp vụ thành công.

## 14. Các tác động đến plugin, module và collection tự phát triển

Nếu dự án có custom **filter, test, lookup, inventory, vars, action** hoặc Python module, phạm vi đánh giá phải vượt ngoài YAML.

### 14.1. trust_as_template chỉ dành cho nguồn đáng tin

Theo porting guide, plugin tự tạo **chuỗi có cú pháp Jinja cần được render** có thể phải sử dụng public API **trust_as_template** từ **ansible.template**, nhưng **chỉ khi thực sự xác định nguồn chuỗi là đáng tin cậy**.

~~~python
# Minh họa tên API trong tài liệu 2.19, không phải plugin hoàn chỉnh
from ansible.template import trust_as_template
~~~

Tài liệu 2.19 lưu ý phần hướng dẫn/API này **chưa đầy đủ**. Do đó, cần kiểm tra API và cách sử dụng chính xác trên bản core patch mà tổ chức chọn, viết unit/integration tests cho plugin; không tự suy ra rằng mọi string cần được gắn trust.

**Đặc biệt:** không gắn trust cho template string từ CMDB/API/user input có thể bị sửa bởi nguồn không tin cậy. Nếu muốn hiển thị dữ liệu đó trong một template, truyền nó như **data**, không như source code.

### 14.2. Giá trị có tag và custom Python types

Từ 2.19, nhiều giá trị biến được biểu diễn bằng các subclass Python có gắn metadata về nguồn gốc, trust hoặc deprecation. Các thư viện Python xử lý subclass của **str/list/dict** không đúng cách có thể cần chuyển đổi có kiểm soát.

Đừng dùng kiểm tra kiểu quá cứng như **type(x) is str** nếu hợp đồng chỉ cần string; xem xét **isinstance** hoặc giao diện được API của Ansible bảo đảm. Nhưng cũng đừng tự ép string mọi dữ liệu, làm mất metadata bảo mật mà engine cần.

### 14.3. EncryptedString và Vault

Porting Guide mô tả việc **AnsibleVaultEncryptedUnicode** được thay bằng **EncryptedString**. Plugin tự kiểm tra chính xác type wrapper cũ có thể không còn nhận ra giá trị Vault; plugin thông thường nên thao tác qua giao diện được hỗ trợ thay vì phụ thuộc vào implementation cũ.

**Không log đối tượng Vault/secret để kiểm tra type.** Khi cần debug, dùng dữ liệu giả, type summary đã kiểm soát và **no_log** cho task xử lý credential.

### 14.4. Keys của dict trong module result

Các module tự viết cần đảm bảo key của dict khi trả kết quả JSON là string:

~~~python
# Không nên trả mapping có key integer trực tiếp
resource_map = {123: "active"}

# Chuyển key về string có chủ đích
safe_map = {str(key): value for key, value in resource_map.items()}
module.exit_json(resource_map=safe_map)
~~~

Porting Guide nêu rằng 2.19 không còn ngầm chuyển các key **int/float/bool/None** về chuỗi trong một số ngữ cảnh module result như trước. Đây là thay đổi đáng rà soát nếu custom module trả JSON cấu trúc động.

### 14.5. Exception handling và undefined trong Jinja plugins

Filter/test plugin bắt **except Exception** quá rộng quanh code truy cập nested dict/list có thể che lỗi **Undefined** hoặc Vault, nhất là khi dữ liệu được resolve lười. Hãy:

- Bắt các exception cụ thể ở đoạn logic nhỏ nhất có thể.
- Không ép undefined thành false hoặc chuỗi rỗng vô điều kiện.
- Giữ bối cảnh lỗi bằng **raise ... from ...** khi re-raise.
- Tạo test nested undefined, Vault encrypted values và object có data tags.

Plugin API và helper nội bộ không phải lúc nào cũng ổn định giữa các minor releases; nên ưu tiên API được tài liệu hóa và pin ma trận hỗ trợ.

## 15. Lỗi có vị trí nguồn tốt hơn: dùng để chẩn đoán, không parse message

Data Tagging mở rộng việc theo dõi **nguồn gốc (provenance)** của giá trị qua nhiều bước: file, dòng, cột, nguồn biến từ CLI hoặc inventory plugin. Các lỗi 2.19 thường có thêm thông tin vị trí biểu thức.

Ví dụ lỗi có thể chỉ đến expression trong **when** hoặc **assert**, giúp tìm ra biến/field cụ thể. Tuy nhiên:

- **Thông điệp lỗi không phải API ổn định** để shell script tự parse.
- Không viết CI test dựa vào nguyên văn nội dung error message.
- Giới hạn log nếu output có thể lộ dữ liệu nhạy cảm.
- Dùng job exit code, task result, structured callback và hậu kiểm nghiệp vụ làm điều kiện PASS/FAIL.

Khi thật sự cần traceback chi tiết, tài liệu nêu biến **ANSIBLE_DISPLAY_TRACEBACK** với các giá trị như **error**, **warning**, **deprecated**, **always**, **never**; có thể kết hợp nhiều loại bằng dấu phẩy. Chỉ bật trong môi trường chẩn đoán được bảo vệ, vì traceback có thể hé lộ path, phiên bản package hoặc nội dung vận hành.

~~~bash
# Lab/troubleshooting trên runner đáng tin cậy
ANSIBLE_DISPLAY_TRACEBACK=error \
  ansible-playbook -i inventories/lab/hosts.yml migration-check.yml
~~~

Không bật traceback chi tiết trên pipeline có log công khai, và không biến việc “in hết biến” thành cách sửa lỗi.

## 16. Checklist rà soát repository Ansible trước khi nâng cấp

Trong PR nâng ansible-core, hãy kiểm tra theo những nhóm sau:

| Nhóm file/điểm kiểm tra | Cần tìm | Rủi ro |
| --- | --- | --- |
| **playbooks/*.yml** | when/until/failed_when có raw string, int, dict | Non-boolean conditional |
| **roles/** | assert.that, include/import conditions, handlers | Nhánh ít chạy che lỗi kiểu |
| **templates/*.j2** | filter xử lý sai kiểu, nhiều lần render, range | Native type và multi-pass |
| **group_vars/host_vars** | chuỗi trông như JSON, nullable fields | Không còn implicit literal conversion |
| **vars_files** | dùng host-scoped variable trong path | Warning/vars file không nạp |
| **loop/task args** | omit nằm trong item và được pass sang module | Key biến mất/undefined |
| **async tasks** | until: result.finished, started dạng integer | Điều kiện không còn boolean |
| **filters/tests custom** | except Exception, type(x) is ..., nested undefined | Lazy + tagged types |
| **inventory/vars plugins** | chuỗi template sinh từ dữ liệu ngoài | Template trust |
| **custom modules** | return JSON keys không phải string | Serialization error |
| **Vault/secrets** | wrapper type, filter, output/log | Rò secret hoặc sai xử lý |
| **CI/Execution Environment** | ansible-core patch, SDK, collection version | Test không đại diện cho production |

### Dấu hiệu dùng để tìm kiếm, không phải tự động sửa

Trong repo, có thể rà bằng tìm kiếm văn bản:

~~~bash
# Các từ khóa gợi ý; không kết luận chỉ từ kết quả grep
grep -RInE 'when:|failed_when:|until:|assert:|default\(omit\)' \
  playbooks roles

grep -RInE 'range\(|is defined|is undefined|from_json|to_json|vars_files:' \
  playbooks roles templates group_vars host_vars
~~~

Một quy tắc regex không thể hiểu đầy đủ YAML, Jinja và variable precedence. **Không tự sửa toàn bộ conditionals bằng một script thay thế chuỗi**. Mỗi vị trí phải đọc ngữ cảnh và test logic cần giữ.

Nếu dùng Windows PowerShell hoặc môi trường không có grep, sử dụng công cụ tìm kiếm văn bản tương đương trong workspace; nguyên tắc rà soát không thay đổi.

## 17. Thiết kế bài kiểm thử migration trên localhost

Trước khi đụng production, có thể tạo một **playbook canary chỉ chạy localhost**, không sử dụng credential thật và không thay đổi hệ thống. Nó thể hiện những pattern được khuyến nghị ở 2.19.

**migration-check.yml**:

~~~yaml
---
- name: Kiểm tra biểu thức an toàn khi nâng ansible-core
  hosts: localhost
  connection: local
  gather_facts: false

  vars:
    expected_name: localhost
    service_name: example-app
    original_names:
      - test1
      - test2
    desired_ports:
      - 8080
      - 8443
    optional_settings:
      enabled: true

  tasks:
    - name: Đảm bảo điều kiện trả boolean
      ansible.builtin.assert:
        that:
          - inventory_hostname == expected_name
          - service_name is string
          - service_name | length > 0
          - optional_settings.enabled is boolean
          - optional_settings.enabled

    - name: Map filter trên từng phần tử, giữ kiểu list
      ansible.builtin.set_fact:
        mapped_names: >-
          {{
            original_names
            | map('replace', 'test', 'prod')
            | list
          }}

    - name: Xác nhận cấu trúc sau render
      ansible.builtin.assert:
        that:
          - mapped_names is sequence
          - mapped_names is not string
          - mapped_names | length == 2
          - mapped_names[0] == 'prod1'
          - desired_ports is sequence
          - desired_ports is not string
          - desired_ports[0] is integer

    - name: Tạo danh sách số có kiểu dữ liệu rõ
      ansible.builtin.set_fact:
        test_indices: "{{ range(0, 3) | list }}"

    - name: Xác nhận range được chuyển sang list
      ansible.builtin.assert:
        that:
          - test_indices is sequence
          - test_indices is not string
          - test_indices | length == 3
          - test_indices[2] == 2

    - name: Xác nhận nested field đã được dùng đúng
      ansible.builtin.assert:
        that:
          - optional_settings is mapping
          - optional_settings.enabled is defined
          - optional_settings.enabled is boolean
~~~

Chạy trên môi trường thử đã cài đúng phiên bản:

~~~bash
ansible-playbook --version
ansible-playbook -i localhost, -c local migration-check.yml \
  --syntax-check
ansible-playbook -i localhost, -c local migration-check.yml
~~~

**Ý nghĩa giới hạn của lab:** nó kiểm tra một số expression dự kiến tương thích 2.19, **không chứng minh toàn bộ roles/collections của dự án tương thích**. Những pattern sai ở các mục trên nên được giữ làm ví dụ giáo dục riêng, không trộn vào pipeline bắt buộc PASS.

Nếu muốn thử hành vi lỗi, tạo test riêng trên môi trường lab với exit code được dự đoán và đảm bảo nó không thể chạy như deploy production.

## 18. So sánh ansible-core 2.18 với 2.19 trong môi trường cô lập

Một workflow nâng cấp đáng tin cậy sử dụng **hai môi trường độc lập**, giống nhau ở dữ liệu và chỉ khác biến số đang được đánh giá.

Ví dụ cấu trúc quản lý test (không phải yêu cầu tạo những file đó trong nhiệm vụ viết bài này):

~~~text
ansible-upgrade-test/
├── requirements-core218.txt
├── requirements-core219.txt
├── requirements-collections.yml
├── inventories/
│   └── lab/
│       └── hosts.yml
├── playbooks/
│   ├── migration-check.yml
│   ├── site.yml
│   └── verify.yml
└── templates/
    └── ...
~~~

Hai requirements file phải chứa **phiên bản patch cụ thể đã được chọn và tương thích**, chẳng hạn:

~~~text
# requirements-core218.txt, thay nội dung bằng bản đã phê duyệt
ansible-core==2.18.X

# requirements-core219.txt, file riêng, dùng bản patch đã duyệt
ansible-core==2.19.Y
~~~

**2.18.X/2.19.Y là placeholder, không phải phiên bản để pip cài được.** Hãy thay bằng số patch thực do nhóm nền tảng phê duyệt, sau đó dùng hai virtual environments hoặc hai EE images độc lập.

Trên Linux shell, khi requirements đã được chuẩn hóa:

~~~bash
python3 -m venv .venv-218
python3 -m venv .venv-219

.venv-218/bin/python -m pip install -r requirements-core218.txt
.venv-219/bin/python -m pip install -r requirements-core219.txt

.venv-218/bin/ansible-playbook --version
.venv-219/bin/ansible-playbook --version
~~~

Khi chạy test bằng **mỗi interpreter**, cần đảm bảo collections/SDK tương thích cũng được pin và cấu hình đường dẫn giống yêu cầu thử. Trong production, ưu tiên **Execution Environment image** có digest để tránh phụ thuộc môi trường máy build. Không cài hai phiên bản ansible-core đè nhau trong cùng virtual environment.

### Ma trận bằng chứng cần so sánh

| Tiêu chí | 2.18 baseline | 2.19 candidate | Điều kiện chấp nhận |
| --- | --- | --- | --- |
| Cú pháp và module resolution | Kết quả thật | Kết quả thật | Không lỗi không mong đợi |
| Conditionals | Đường đi của các nhánh | Đường đi tương đương | Các gate PASS/FAIL đúng ý nghĩa |
| Rendered config | File/checksum baseline | File/checksum candidate | Đúng schema và diff được duyệt |
| Kiểu biến | Test schema list/dict/int/bool | Test schema | Không bị ép kiểu sai |
| Lookup/filters/roles | Test integration | Test integration | Không lỗi trust/undefined |
| Vault secrets | Dùng dữ liệu thử riêng | Dùng dữ liệu thử riêng | Không lộ thông tin, giải mã hợp lệ |
| Idempotency | Lần chạy 1/2 | Lần chạy 1/2 | Không có thay đổi thừa |
| Check mode | Dự đoán | Dự đoán | Không tác động ngoài dự kiến |
| Hiệu năng | Thời gian/RSS | Thời gian/RSS | Không regression ngoài ngưỡng |
| Hậu kiểm | Service/health/version | Service/health/version | Cùng kết quả nghiệp vụ mong đợi |

**Không mặc định mọi thay đổi checksum đều là lỗi.** Một cải tiến có thể chuẩn hóa định dạng file có chủ đích. Nhưng mọi thay đổi output phải được review, đặc biệt nếu nó ảnh hưởng firewall, access control, routing, package version hoặc cấu hình chứa secrets.

## 19. Gắn migration vào CI/CD và triển khai theo đợt

Một chuỗi nâng cấp an toàn:

~~~mermaid
flowchart TD
    A[Chốt baseline core 2.18 + inventory + EE] --> B[PR nâng toolchain và rà Jinja]
    B --> C[Lint, syntax, unit tests]
    C --> D[Chạy migration-check và tests roles/collections]
    D --> E[Staging: render/apply + verify]
    E --> F{Kết quả và diff được duyệt?}
    F -- Không --> X[Sửa code hoặc giữ bản cũ]
    F -- Có --> G[Review và phê duyệt production]
    G --> H[Chạy preflight trên canary]
    H --> I[Apply + verify canary]
    I --> J{Canary đạt?}
    J -- Không --> X
    J -- Có --> K[Mở rộng theo từng batch]
    K --> L[Hậu kiểm và ghi manifest]
~~~

### Cổng PR

- **yamllint**, **ansible-lint** và **--syntax-check** với inventory test.
- Unit tests cho custom filters/lookup/inventory plugins và những expression chứa data tags.
- Kiểm tra role argument specs, input schema và các nhánh điều kiện bắt buộc.
- Không cấp SSH/Vault credential production cho job chạy code từ PR chưa tin cậy.
- Cố định và ghi phiên bản toolchain/collections/SDK để tránh việc kiểm tra trên môi trường khác deployment.

### Cổng staging

- Chạy playbook với dữ liệu và quy mô đại diện, nhưng credential tách biệt.
- So sánh output cấu hình template, checksum, các phần tử list/dict và hậu kiểm dịch vụ.
- Chạy cùng cả nhánh **điều kiện đúng và sai**, xử lý **None**, **undefined**, **omit**, **range**, API/lookup plugin tùy chọn.
- Kiểm tra **--check** trong phạm vi module hỗ trợ, sau đó áp dụng thật trong staging khi được phê duyệt.

### Cổng production

- Chỉ sử dụng **Git commit, EE image digest, inventory và bản patch đã được duyệt**.
- Xác nhận danh sách host bằng **--list-hosts**, chạy canary với **--limit** và hậu kiểm ngay sau đó.
- Không mở rộng rollout nếu **canary FAIL** hoặc có template warning chưa hiểu nguồn.
- Chuẩn bị bản EE 2.18 đã biết tốt, tài liệu rollback và khả năng phục hồi cấu hình/file đã bị thay đổi nếu cần.

**Rollback ansible-core không tự rollback cấu hình trên host.** Nếu bản mới đã render và triển khai file khác, phải có snapshot hoặc version trước cùng quy trình khôi phục và kiểm chứng ứng dụng.

## 20. Bảo mật: không “sửa tương thích” bằng cách nới quyền

Những thay đổi templating ở 2.19 có liên hệ trực tiếp tới bảo mật của **control node**, nơi Jinja plugin và lookup có thể thực thi logic với quyền của user chạy Ansible.

Tránh các biện pháp khắc phục sai:

- **Không** render lại chuỗi bất kỳ từ API/module result để cho nó trở thành code Jinja.
- **Không** tự gắn template trust lên mọi string do inventory/vars plugin trả về.
- **Không** dùng **ignore_errors** ở điều kiện bảo mật để làm job xanh.
- **Không** ép mọi kết quả thành string hoặc **| bool** mà chưa xác định schema đúng.
- **Không** đưa Vault password, SSH key, cloud token hoặc toàn bộ hostvars vào debug khi điều tra undefined.
- **Không** nâng ansible-core trực tiếp trên runner production đang dùng credential nhạy cảm mà bỏ qua kiểm thử tương thích.

Thay vào đó: tách **biểu thức đã review** và **dữ liệu không tin cậy**, ghi source/provenance bằng thông tin không nhạy cảm, giới hạn quyền API/host, dùng **no_log: true** ở task có secret và giữ quyền truy cập artifact phù hợp.

Với AWX/Controller, Job Template có **Execution Environment** riêng; đảm bảo EE candidate được thử trên cùng loại runner/credential scope nhưng trong môi trường staging. Nếu có workflow approval, không cho phép JT production bị launch trực tiếp để bỏ qua cổng phê duyệt.

## 21. Các lỗi phổ biến khi nâng lên 2.19

| Triệu chứng | Gốc lỗi thường gặp | Hướng sửa |
| --- | --- | --- |
| **Conditionals must have a boolean result** | Dùng string/int/dict như điều kiện truthy | Đổi thành phép so sánh/test boolean rõ ràng |
| **Conditional expressions must be strings** | YAML parse expression thành mapping | Quote toàn bộ expression ở **assert.that** |
| **Template delimiters are not supported in expressions** | Đặt **{{ }}** trong **when/that** | Tham chiếu biến trực tiếp |
| String Jinja từ API không được render | Nguồn không có template trust | Dùng làm dữ liệu, không render lại như code |
| List sau filter biến thành string | Áp filter string lên cả list | Dùng **map** trên từng phần tử |
| Giá trị rỗng bất ngờ là None | Template không có else | Quy định nullable/empty string rõ ràng |
| **Type 'range' is unsupported for variable storage** | range chưa đổi thành kiểu có thể lưu | **range(...) | list** với giới hạn hợp lý |
| **Undefined** xuất hiện muộn khi truy cập nested field | Lazy templating | Assert field cụ thể, kiểm tra nguồn |
| **item.msg** undefined | Omit bị loại ngay từ loop item | **item.msg | default(omit)** ở task arg |
| **result.exists** sai từ stat | Thiếu cấp **stat** của result | **result.stat.exists** |
| Warning khi xử lý **vars_files** | Biến host-scoped không có tại play scope | Dùng path/biến phù hợp play scope |
| until dùng integer finished | Async result không phải boolean | **async_result is finished** |
| Warning khi dùng **| bool** cho tên mode | Giá trị không thuộc tập boolean hợp lệ | Enum/test rõ ràng |
| Custom inventory string không render | Trust tag bị mất hoặc nguồn không đáng tin | Rà API/trust, không đánh dấu bừa |
| Custom filter che lỗi undefined | except Exception quá rộng | Bắt exception có chọn lọc |
| JSON return từ module có key integer | Không tự ép key về string | Chuyển key tường minh trong module |
| Plugin phụ thuộc wrapper Vault cũ | Kiểm tra type AnsibleVaultEncryptedUnicode | Rà EncryptedString và API hỗ trợ |
| Test trên laptop PASS, AWX FAIL | EE/collection/SDK khác | Thử bằng đúng image/revision AWX dùng |

Nhiều lỗi trong bảng trên là **lỗi logic vốn có** được 2.19 làm lộ ra, không nhất thiết là bug của ansible-core. Khi nghi ngờ regression thật, tạo **reproducer tối thiểu** trên localhost, ghi core patch version và tham chiếu porting guide/changelog trước khi báo issue upstream.

## 22. Bài tập thực hành

**Bài 1 — Boolean conditional.** Một task dùng **when: inventory_hostname**. Giải thích tại sao 2.19 có thể báo lỗi và viết lại theo điều kiện có ý nghĩa kiểm tra hostname hợp lệ.

**Bài 2 — Quoting YAML.** Một assertion so sánh result.msg với chuỗi có dấu **: **. Sửa biểu thức để YAML giữ nguyên string expression, rồi giải thích vì sao quote chỉ một phần là không đủ.

**Bài 3 — Multi-pass.** Một playbook xây điều kiện bằng cách chèn biến **comparison_operator** vào string expression. Thiết kế lại thành các lựa chọn so sánh được review trước và tách operator khỏi dữ liệu ngoài.

**Bài 4 — Native types.** Phân tích sự khác biệt giữa **list | replace(...)** và **list | map('replace', ...) | list**. Viết assert để xác nhận biến cuối thực sự là list và giữ đúng thứ tự phần tử.

**Bài 5 — None và empty string.** Một template chỉ có nhánh if mà không có else. Viết hai cách xử lý: trường hợp cho phép None và trường hợp bắt buộc luôn có chuỗi, có ví dụ assert.

**Bài 6 — range.** Viết task tạo list 0..99 và xác nhận chiều dài. Vì sao cần cân nhắc giới hạn khi **range(0, 10000000) | list**?

**Bài 7 — Lazy nested data.** Một dict tồn tại nhưng một field bên trong dùng biến undefined. So sánh **container is defined** với **container.field is defined** và cách đặt fallback ở đúng cấp.

**Bài 8 — omit.** Một loop item có **msg: "{{ omit }}"**. Hãy sửa task tham số tùy chọn bằng **default(omit)**, đồng thời nêu tình huống không được bỏ qua một tham số bắt buộc.

**Bài 9 — Kết quả module.** Một task **stat** đăng ký **file_result** và dùng **file_result.exists is false**. Sửa schema đúng và thiết kế assertion trả FAIL khi file policy bắt buộc bị thiếu.

**Bài 10 — Custom inventory plugin.** Plugin nạp trường description từ API rồi trả chuỗi có dấu Jinja. Phân biệt dữ liệu không tin cậy với template source, giải thích vì sao không được tự đánh dấu trust để render tất cả chuỗi.

**Bài 11 — Custom module.** Một module nội bộ trả dictionary key integer và dùng type check đối với wrapper Vault cũ. Liệt kê ít nhất bốn testcase sau khi nâng cấp 2.19.

**Bài 12 — CI matrix.** Thiết kế test matrix 2.18/2.19 cho một role render app.conf ở 20 host. Chỉ ra metadata phải pin, cách so sánh checksum, nhánh điều kiện cần test và tiêu chí dừng rollout.

**Bài 13 — Giải thích warning.** Một play dùng **vars_files** với biến chỉ có khi host được chọn; từ 2.19 có warning. Phân tích phạm vi biến và chọn cách nạp phù hợp hơn.

**Bài 14 — Hậu kiểm và rollback.** Sau khi nâng core, playbook chạy exit code 0 nhưng app.conf đổi từ list JSON thành string. Thiết kế chuỗi phát hiện trên staging/canary, dừng rollout và khôi phục được bản cấu hình trước.

## 23. Checklist nghiệm thu nâng cấp ansible-core 2.19

- [ ] Đã đọc Porting Guide **2.18 → 2.19** và changelog của bản **2.19.x** được chọn.
- [ ] Core, Python, Jinja2, collections, SDK và EE image được pin/ghi lại.
- [ ] **when/that/failed_when/until** đều trả boolean đúng ý nghĩa.
- [ ] Không còn multi-pass templating hay expression tự dựng từ chuỗi ngoài.
- [ ] Chuỗi từ API/module/inventory plugin được xử lý đúng **trust boundary**.
- [ ] Template trả **list/dict/int/string/None** đúng contract, không nhờ ép kiểu ngầm.
- [ ] **range** được chuyển kiểu khi cần; list lớn có giới hạn.
- [ ] Nested variables, **default**, **undefined** và **omit** được test theo trường hợp biên.
- [ ] **vars_files** dùng đúng phạm vi biến và đường dẫn.
- [ ] Custom filters/lookup/inventory/vars plugins có test Data Tagging và lazy evaluation.
- [ ] Custom modules trả JSON với string keys, xử lý Vault values và lỗi đúng schema.
- [ ] Không có workaround làm lộ secrets hoặc bỏ qua failure bắt buộc.
- [ ] Unit/integration tests chạy với bản core candidate và inventory lab.
- [ ] Staging đã render, apply và **hậu kiểm** đạt trên workload đại diện.
- [ ] Canary production PASS trước khi mở rộng batch.
- [ ] Có artifact ghi commit, EE digest, core patch, kết quả từng host và kế hoạch rollback.

## 24. Ghi nhớ

- **ansible-core 2.19 không chỉ đổi phiên bản; nó đổi cách đánh giá Jinja và nguồn gốc dữ liệu.**
- **Điều kiện phải trả boolean**, không lợi dụng truthiness của chuỗi/dict hoặc ép **| bool** không đúng schema.
- **Không dùng {{ }} trong expression** và không dựng expression động bằng string ngoài. Hãy giữ code được review và dữ liệu được truyền riêng.
- **Template trust** phân biệt chuỗi được phép render với dữ liệu từ nguồn không đáng tin. Không gắn trust vô điều kiện.
- **Native Jinja là chế độ duy nhất**; không dựa vào implicit literal conversion. Kiểm tra kiểu list, string, None bằng assert.
- **Lazy templating** làm thay đổi thời điểm field bên trong dict/list được đánh giá; kiểm tra đúng field và không che undefined quan trọng.
- **range, omit, bool filter, async_status và vars_files** là những nơi cần test có mục tiêu.
- **Custom collections/plugins** cũng phải được kiểm tra: trust API, tagged values, exception, Vault wrappers và JSON return keys.
- **Nâng cấp phải có bằng chứng**: so sánh core 2.18/2.19, chạy staging/canary, kiểm tra output/health và giữ đường rollback.

Khi rà soát đầy đủ những thay đổi templating của 2.19, nhóm vận hành có thể tận dụng cải tiến về bảo mật, hiệu năng và thông báo lỗi mà vẫn giữ được hợp đồng cấu hình Ansible trên nhiều máy. Thành công không phải là playbook hết cảnh báo bằng mọi giá, mà là **các điều kiện được diễn đạt đúng, dữ liệu được xử lý theo kiểu và nguồn tin cậy, và trạng thái hạ tầng sau nâng cấp đã được xác minh**.

### Tài liệu tham khảo

- [Ansible-core 2.19 Porting Guide — tài liệu chính thức](https://docs.ansible.com/projects/ansible-core/2.19/porting_guides/porting_guide_core_2.19.html).
- [Ansible Core Porting Guides — danh mục hướng dẫn chuyển phiên bản](https://docs.ansible.com/projects/ansible-core/2.19/porting_guides/core_porting_guides.html).
- [Templating (Jinja2) — Ansible Core Documentation](https://docs.ansible.com/projects/ansible-core/2.19/playbook_guide/playbooks_templating.html).

Các tài liệu tham khảo cung cấp chi tiết chính thức về những thay đổi. Khi sử dụng bài trong môi trường thật, hãy kiểm tra cả tài liệu collection/plugin và changelog của **bản vá ansible-core 2.19.x** đang triển khai.
