# Chọn phần thực thi bằng --tags hoặc --skip-tags

Trong một playbook Ansible dùng lại cho nhiều môi trường, không phải lần chạy nào cũng cần cài gói, cập nhật cấu hình, triển khai ứng dụng và kiểm tra dịch vụ. **Tag** là nhãn gắn vào task hoặc nhóm task để người vận hành chọn phần công việc cần chạy. Hai tùy chọn **--tags** và **--skip-tags** của lệnh **ansible-playbook** cho phép chọn hoặc loại trừ các phần đó mà không phải sao chép, xóa hay tạm bình luận task.

Bài học thuộc chương **Tái sử dụng** của nội dung quản lý cấu hình hạ tầng bằng Ansible. Mục tiêu là tổ chức cùng một playbook/role thành những phần có thể gọi lại an toàn trên nhiều máy chủ, kết hợp được với inventory, biến, module, kiểm tra trước khi áp dụng thay đổi và cách vận hành nhất quán.

## 1. Tag thay đổi *task nào được chạy*, không thay đổi thứ tự task

Mỗi task có thể mang một hoặc nhiều nhãn:

~~~yaml
- name: Cài gói phục vụ vận hành
  ansible.builtin.package:
    name: curl
    state: present
  tags:
    - packages
    - baseline
~~~

Trong ví dụ, task có cả hai tag **packages** và **baseline**. Có thể chọn task bằng một trong hai nhãn. Khi một task mang nhiều tag, việc chọn dùng điều kiện *khớp ít nhất một tag*; việc loại trừ bằng **--skip-tags** có hiệu lực nếu *khớp bất kỳ tag nào cần bỏ qua*.

- **Không truyền --tags**: chạy các task thông thường, trừ task có tag đặc biệt **never** (xem mục 4) và các task bị loại bởi **--skip-tags**.
- **--tags tên_tag**: chỉ chọn các task phù hợp tên tag được yêu cầu; task **always** là ngoại lệ quan trọng.
- **--tags tag_a,tag_b**: chọn hợp của hai nhóm tag, không đòi task phải có đủ cả hai.
- **--skip-tags tên_tag**: loại task mang tag đó khỏi tập task sẽ chạy.
- **Kết hợp cả hai**: chọn bằng **--tags**, sau đó loại bằng **--skip-tags**; loại trừ được ưu tiên ngay cả khi task đồng thời có một tag được chọn.

Tag **không** thay thế điều kiện **when**, phạm vi máy trong **hosts**/**--limit**, quyền truy cập, kết quả kiểm tra **check mode**, hoặc thứ tự task trong playbook. Task được chọn vẫn chỉ chạy trên host thuộc play và chỉ khi những điều kiện áp dụng cho nó cho phép.

## 2. Thực hành với playbook có thể chạy trên localhost

Tạo tệp **demo-tags.yml** sau. Các task chỉ in thông báo bằng module **ansible.builtin.debug**, nên có thể quan sát bộ lọc tag trước khi áp dụng vào hạ tầng thật.

~~~yaml
---
- name: Minh họa bộ lọc tag
  hosts: all
  gather_facts: false

  tasks:
    - name: A - Cài đặt gói
      ansible.builtin.debug:
        msg: "packages"
      tags: [packages, baseline]

    - name: B - Cập nhật cấu hình
      ansible.builtin.debug:
        msg: "config"
      tags: [config, baseline]

    - name: C - Triển khai ứng dụng
      ansible.builtin.debug:
        msg: "deploy"
      tags: [deploy]

    - name: D - Kiểm tra sau triển khai
      ansible.builtin.debug:
        msg: "verify"
      tags: [verify]

    - name: E - Kiểm tra bắt buộc
      ansible.builtin.debug:
        msg: "preflight"
      tags: [always]

    - name: F - Thao tác bảo trì thủ công
      ansible.builtin.debug:
        msg: "manual"
      tags: [never, manual]

    - name: G - Task không gắn tag
      ansible.builtin.debug:
        msg: "untagged"
~~~

Dùng inventory nội tuyến **localhost,** cùng kết nối local:

~~~bash
ansible-playbook -i 'localhost,' -c local demo-tags.yml
ansible-playbook -i 'localhost,' -c local demo-tags.yml --tags config
ansible-playbook -i 'localhost,' -c local demo-tags.yml --tags baseline
ansible-playbook -i 'localhost,' -c local demo-tags.yml --skip-tags deploy
ansible-playbook -i 'localhost,' -c local demo-tags.yml --tags baseline --skip-tags config
ansible-playbook -i 'localhost,' -c local demo-tags.yml --tags manual
~~~

Với playbook minh họa trên, kết quả chọn task là:

| Cách gọi | Task được thực thi | Lý do |
| --- | --- | --- |
| Không có bộ lọc tag | A, B, C, D, E, G | F mang **never** nên bị bỏ qua theo mặc định. |
| **--tags config** | B, E | B khớp **config**; E mang **always**. |
| **--tags baseline** | A, B, E | A và B có **baseline**; E mang **always**. |
| **--skip-tags deploy** | A, B, D, E, G | C bị loại; F vẫn bị bỏ qua. |
| **--tags baseline --skip-tags config** | A, E | B có cả **baseline** và **config**, nhưng bị loại bởi **--skip-tags config**. |
| **--tags manual** | E, F | F được yêu cầu tường minh qua tag **manual** dù có **never**. |

**Điểm cần hiểu:** một task không gắn tag, như G, được chạy trong lần chạy thông thường nhưng không tự động được chọn khi giới hạn bằng **--tags config**. Ngược lại, **--skip-tags config** chỉ loại những task mang **config**; các task khác vẫn đủ điều kiện chạy.

## 3. Cú pháp dòng lệnh và cách phối hợp

Khi cần triển khai vài công đoạn, truyền nhiều tag cách nhau bằng dấu phẩy:

~~~bash
ansible-playbook -i inventory.ini site.yml --tags "packages,config"
ansible-playbook -i inventory.ini site.yml --skip-tags "deploy,restart"
ansible-playbook -i inventory.ini site.yml --tags "baseline,verify" --skip-tags "restart"
~~~

Có thể sử dụng các tag đặc biệt phục vụ việc lựa chọn:

| Giá trị | Ý nghĩa thực hành |
| --- | --- |
| **--tags all** | Yêu cầu nhóm task thông thường theo cách chạy toàn bộ; quy tắc của **never** vẫn cần được lưu ý. |
| **--tags tagged** | Chọn các task có gắn tag, với các quy tắc đặc biệt của **always** và **never**. |
| **--tags untagged** | Chọn task không được gắn tag; task **always** vẫn có cơ chế ưu tiên riêng. |
| **--tags never** | Chủ động chọn các task có tag **never**. |

Trong vận hành, nên dùng nhãn có ý nghĩa nghiệp vụ hoặc công đoạn, như **packages**, **config**, **deploy**, **verify**, **database**, **web**. Tên tag phân biệt chữ hoa/chữ thường; duy trì một quy ước chữ thường, dấu gạch dưới cho các nhãn gồm nhiều từ, và ghi lại nhóm tag hỗ trợ trong tài liệu vận hành.

## 4. Hai tag đặc biệt: always và never

### always: task được ưu tiên ngay cả khi giới hạn tag

Task có **tags: always** thường vẫn chạy khi người vận hành gọi **--tags web**, **--tags deploy** hoặc một nhóm tag bất kỳ khác. Để bỏ qua nó, có thể chỉ rõ **--skip-tags always**:

~~~bash
ansible-playbook -i 'localhost,' -c local demo-tags.yml --tags config --skip-tags always
~~~

Với ví dụ này, chỉ còn task B. Hành vi **always** không vượt qua điều kiện **when: false**, task include động không được nạp hoặc play không áp dụng cho host. Trong các play có **gather_facts: true**, bước thu thập facts cũng thường được Ansible xử lý theo cơ chế **always**; do đó giới hạn tag không đồng nghĩa tự động bỏ qua việc thu thập facts. Nếu không cần facts, có thể đặt **gather_facts: false** một cách có chủ đích.

Chỉ dùng **always** cho bước thực sự phải có ở hầu hết lượt chạy, chẳng hạn xác minh điều kiện đầu vào. Lạm dụng nó khiến các lần chạy chọn lọc vẫn thực hiện nhiều việc ngoài dự kiến.

### never: task phải được chọn tường minh

Task có **tags: never** được bỏ qua trong lượt chạy bình thường; nó chỉ phù hợp với những thao tác người vận hành chủ động gọi đến, chẳng hạn tái khởi động có kiểm soát hoặc một bước bảo trì đặc biệt:

~~~yaml
- name: Chủ động khởi động lại dịch vụ web
  ansible.builtin.service:
    name: nginx
    state: restarted
  tags:
    - never
    - manual_restart
~~~

Muốn chọn task đó:

~~~bash
ansible-playbook -i inventory.ini site.yml --tags manual_restart
~~~

Việc chọn **manual_restart** chỉ tác động đến bộ lọc task, **không** xác nhận rằng khởi động lại là an toàn trên tất cả host. Vẫn cần giới hạn host phù hợp, kiểm tra trạng thái và bảo đảm quyền thực thi.

## 5. Tag được kế thừa trong play, block và role như thế nào?

Tag có thể đặt ở cấp task hoặc cấp rộng hơn. Đặt tag cho **play** hay **block** làm các task bên trong thừa hưởng tag. Ví dụ:

~~~yaml
- name: Chuẩn hóa nhóm web
  hosts: web
  become: true
  tags: [web]

  tasks:
    - name: Cài nginx
      ansible.builtin.package:
        name: nginx
        state: present
      tags: [packages]

    - name: Cấu hình và khởi động dịch vụ
      block:
        - name: Bật nginx khi khởi động
          ansible.builtin.service:
            name: nginx
            enabled: true

        - name: Bảo đảm nginx đang chạy
          ansible.builtin.service:
            name: nginx
            state: started
      tags: [service]
~~~

Tất cả task trong play được thừa hưởng **web**. Task cài gói có cả **web** và **packages**; hai task dịch vụ có cả **web** và **service**. Vì vậy **--tags web** chọn tất cả các task trong play, trong khi **--tags service** chỉ chọn hai task thuộc block dịch vụ. Một lưu ý thiết kế: nếu gắn một tag quá rộng trên toàn play, việc dùng tag đó sẽ khó phân biệt các công đoạn nhỏ.

Đối với role được khai báo tĩnh trong **roles:**, tag đặt ở lời khai báo role cũng được truyền đến các task của role:

~~~yaml
- name: Áp dụng baseline
  hosts: servers
  roles:
    - role: common
      tags: [baseline]
~~~

Các lệnh nạp tĩnh như **ansible.builtin.import_tasks** và **ansible.builtin.import_role** cũng kế thừa tag vào task được nhập:

~~~yaml
- name: Nạp các task web theo cách tĩnh
  ansible.builtin.import_tasks: tasks/web.yml
  tags: [web]
~~~

Với cách tổ chức này, **--tags web** chọn các task trong tệp **tasks/web.yml**. Tag là một phương tiện để tổ chức nội dung dùng lại cùng với role/collection, nhưng thiết kế role vẫn cần idempotent và khai báo phụ thuộc rõ ràng.

## 6. Cẩn thận với include động: include_tasks và include_role

**ansible.builtin.include_tasks** và **ansible.builtin.include_role** nạp nội dung **lúc chạy**. Tag đặt trên câu lệnh include động mặc định chỉ điều khiển *chính câu lệnh include*, không tự động truyền tag đó cho các task bên trong. Đây là nguyên nhân phổ biến khiến lệnh **--tags web** có vẻ đã nạp được tệp nhưng task trong tệp không chạy.

Ví dụ dễ gây hiểu nhầm:

~~~yaml
- name: Nạp bước kiểm tra web
  ansible.builtin.include_tasks: tasks/verify-web.yml
  tags: [verify]
~~~

Nếu các task trong **tasks/verify-web.yml** không có tag **verify**, chúng có thể bị lọc ra khi chạy **--tags verify**. Cách xử lý là gắn tag phù hợp cho task bên trong, hoặc dùng tham số **apply** để truyền tag cho nội dung được include:

~~~yaml
- name: Nạp và gắn tag cho các bước kiểm tra web
  ansible.builtin.include_tasks:
    file: tasks/verify-web.yml
    apply:
      tags: [verify]
  tags: [verify]
~~~

Lúc này tag ở dòng include giúp câu lệnh nạp được chọn, còn **apply.tags** gắn **verify** vào các task được nạp. Tương tự với role động:

~~~yaml
- name: Nạp role web theo yêu cầu
  ansible.builtin.include_role:
    name: web
    apply:
      tags: [web]
  tags: [web]
~~~

Một cách khác là gắn **always** cho câu lệnh include và tag chi tiết cho task bên trong, nhưng phải cân nhắc vì include sẽ được xử lý trong nhiều lượt chạy hơn. Ưu tiên **import** khi cần kế thừa tag tĩnh đồng nhất; dùng **include** khi thật sự cần nạp động theo điều kiện hoặc vòng lặp, đồng thời thiết kế tag cho cả lời gọi và phần nội dung.

**Giới hạn khi xem trước:** **--list-tasks** và **--list-tags** không thể luôn hiển thị đầy đủ các task/tag sẽ xuất hiện bên trong include động, do nội dung đó chỉ được xác định trong lúc chạy.

## 7. Áp dụng vào quy trình vận hành nhiều máy

Giả sử một hệ thống dùng các nhóm inventory **web**, **app**, **db** và playbook **site.yml** có task gắn tag **packages**, **config**, **deploy**, **verify**. Khi chỉ cần cập nhật cấu hình trên một nhóm web, quy trình có thể như sau:

~~~bash
# Kiểm tra cú pháp playbook
ansible-playbook -i inventory.ini site.yml --syntax-check

# Xem các host trong phạm vi, rồi xem task/tag có thể liệt kê được
ansible-playbook -i inventory.ini site.yml --limit web --list-hosts
ansible-playbook -i inventory.ini site.yml --tags config --list-tasks
ansible-playbook -i inventory.ini site.yml --list-tags

# Xem trước thay đổi cho một máy, nếu module hỗ trợ check/diff
ansible-playbook -i inventory.ini site.yml --limit web-canary --tags config --check --diff

# Thực thi sau khi đã kiểm tra; mở rộng phạm vi theo kế hoạch
ansible-playbook -i inventory.ini site.yml --limit web --tags config
~~~

Đây là ví dụ quy trình; **web-canary** phải tồn tại trong inventory thực tế. Tùy môi trường, có thể cần thêm tham số SSH, sudo, Ansible Vault hay biến đầu vào tương ứng với playbook.

Các tham số đảm nhiệm những vai trò khác nhau:

| Thành phần | Câu hỏi được giải quyết |
| --- | --- |
| **-i inventory.ini** | Kết nối với tập host nào và dùng cấu hình inventory nào? |
| **--limit web** | Thu hẹp lượt chạy còn những host nào? |
| **--tags config** | Chạy nhóm task nào trong playbook? |
| **--skip-tags deploy** | Loại công đoạn nào khỏi lượt chạy? |
| **--check** | Thử mô phỏng thay đổi ở những module có hỗ trợ check mode ra sao? |
| **--diff** | Hiển thị khác biệt nội dung ở những module có hỗ trợ diff ra sao? |
| **--list-hosts**, **--list-tasks**, **--list-tags** | Kiểm tra phạm vi tĩnh trước khi chạy đến đâu? |

**--check** không bảo đảm mô phỏng đầy đủ: một số module không hỗ trợ, hoặc task sau phụ thuộc vào thay đổi chưa thực sự xảy ra. **--diff** cũng chỉ hiển thị khi module hỗ trợ; cần chú ý dữ liệu nhạy cảm có thể xuất hiện trong đầu ra diff. Với secrets hãy dùng Vault, chính sách truy cập phù hợp và **no_log** cho task cần thiết; tag không phải cơ chế bảo vệ bí mật.

## 8. Những lỗi thiết kế thường gặp

| Hiện tượng | Nguyên nhân điển hình | Cách khắc phục |
| --- | --- | --- |
| Chạy **--tags config** rồi task thất bại vì gói chưa được cài | Tag chỉ chọn task, không tự chạy công đoạn phụ thuộc | Tạo baseline trước; xác định trạng thái tiên quyết; hoặc thiết kế task/role idempotent có thể chạy độc lập. |
| **--tags web** không chạy task bên trong **include_tasks** | Tag chỉ gắn trên include động | Gắn tag vào task con hoặc dùng **apply.tags** cùng tag trên include. |
| **--tags baseline** vẫn chạy task dự kiến chỉ dành cho web | Có tag được kế thừa từ play, block hoặc role | Kiểm tra các tag khai báo ở cấp cha; đặt tag theo phạm vi thực sự cần. |
| Một task đã được chọn nhưng vẫn bị bỏ qua | Task có **when** không thỏa, host bị giới hạn hoặc có **--skip-tags** | Xem điều kiện, inventory, tag được thừa hưởng và các bộ lọc dòng lệnh. |
| **--list-tasks** thiếu task sẽ xuất hiện lúc chạy | Nạp nội dung động | Kiểm tra **include_tasks/include_role**, đánh giá riêng nội dung động. |
| Task được gắn **never** vẫn chạy trong một lượt chọn lọc | Người vận hành đã chọn một tag khác cũng có trên task | Kiểm tra toàn bộ tag trên task, đặc biệt thao tác bảo trì. |
| Chạy riêng tag làm dịch vụ không được restart như dự kiến | Task thay đổi hoặc task thông báo cho handler không chạy; handler chỉ chạy khi được thông báo theo điều kiện của Ansible | Xem luồng **notify/handlers** và thử quy trình trọn vẹn ở môi trường an toàn. |

Nên tổ chức tag theo các công đoạn có ý nghĩa và có thể thử độc lập. Tránh coi tag là công tắc đảm bảo an toàn tuyệt đối: các phần được chọn vẫn phải có đầu vào hợp lệ, phụ thuộc rõ ràng và hành vi lặp lại nhất quán. Nếu một nhóm task chỉ chạy đúng sau một chuỗi bước bắt buộc, hãy biểu diễn phụ thuộc đó trong thiết kế playbook/role hoặc quy trình thực thi.

## 9. Bài tập tự kiểm tra

Dựa trên **demo-tags.yml** ở mục 2, dự đoán và sau đó kiểm chứng bằng **--list-tasks** hoặc chạy local:

1. Lệnh nào chỉ chọn task triển khai C cùng với task **always** E?
2. Lệnh nào chạy các task mặc định nhưng bỏ qua phần **config**?
3. Vì sao kết hợp **--tags baseline --skip-tags packages** không chạy task A dù A có **baseline**?
4. Nếu chuyển task D vào **tasks/verify.yml** và nạp bằng **include_tasks**, cần làm gì để **--tags verify** vẫn chạy D?
5. Nếu muốn chạy đúng task không gắn tag G (ngoại trừ cơ chế đặc biệt **always**), dùng giá trị tag đặc biệt nào?

<details>
<summary>Đáp án gợi ý</summary>

1. Dùng **--tags deploy**; C khớp **deploy**, E có **always**.
2. Dùng **--skip-tags config**; task B bị loại, các task thông thường khác vẫn được xét.
3. **--skip-tags packages** loại A vì A mang tag **packages**, bất kể còn mang **baseline**.
4. Gắn **verify** vào task D, hoặc cấu hình **apply.tags: [verify]** trên include và **tags: [verify]** cho chính câu lệnh include.
5. Dùng **--tags untagged**; quy tắc riêng của **always** vẫn có thể khiến E chạy.

</details>

## 10. Ghi nhớ khi tái sử dụng playbook

- **--tags** chọn công đoạn; **--skip-tags** loại công đoạn. Khi cả hai cùng áp dụng, tag bị bỏ qua thắng tag được chọn.
- Tag có thể đến từ task hoặc cấp cha; **import** tĩnh truyền tag xuống task, còn **include** động cần xử lý rõ tag của lời gọi và task được nạp.
- **always** và **never** là hai ngoại lệ quan trọng phải được kiểm tra khi chọn một phần playbook.
- Kết hợp tag với **inventory**, **--limit**, **--list-tasks**, **--check** và **--diff** để thu hẹp phạm vi, dự đoán và kiểm tra thay đổi trước khi tác động lên nhiều host.
- Viết các task/role theo hướng **idempotent** và quản lý phụ thuộc tường minh; tag giúp tái sử dụng cùng playbook nhưng không tự bảo đảm từng phần có thể chạy độc lập.
