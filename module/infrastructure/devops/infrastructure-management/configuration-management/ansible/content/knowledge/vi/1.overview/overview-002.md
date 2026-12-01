# Trạng thái mong muốn, tính hội tụ và tính lặp lại không đổi (idempotence) trong Ansible

Khi quản trị hạ tầng bằng tay, người vận hành thường ghi lại **việc cần làm**: cài một gói, sửa một dòng cấu hình, khởi động một dịch vụ. Với Ansible, cách tiếp cận hiệu quả hơn là mô tả **kết quả cần duy trì**: gói đã được cài, nội dung tệp đúng với mẫu chuẩn, dịch vụ đang chạy và được bật khi khởi động máy. Ansible kết nối đến các máy trong inventory, thực thi các module qua playbook và đưa trạng thái thực tế về gần trạng thái đã mô tả.

Ba khái niệm nền tảng cho cách vận hành này là **trạng thái mong muốn** (*desired state*), **tính hội tụ** (*convergence*) và **tính lặp lại không đổi** (*idempotence*). Hiểu rõ sự khác nhau giữa chúng giúp viết playbook an toàn khi chạy nhiều lần, xử lý cấu hình bị thay đổi ngoài ý muốn (*configuration drift*) và dự đoán tác động trước khi triển khai trên nhiều máy.

## 1. Trạng thái mong muốn: mô tả đích đến

**Trạng thái thực tế** (*actual state*) là những gì đang tồn tại trên máy: phiên bản phần mềm, quyền của tệp, nội dung cấu hình, tiến trình đang chạy, tài khoản người dùng và các thiết lập khác. **Trạng thái mong muốn** là tập điều kiện mà người quản trị muốn hệ thống thỏa mãn sau khi Ansible chạy xong.

Ví dụ, với một máy chủ web:

| Đối tượng | Trạng thái thực tế ban đầu | Trạng thái mong muốn |
| --- | --- | --- |
| Gói `nginx` | Chưa được cài | Gói `nginx` có mặt |
| Tệp `/etc/nginx/nginx.conf` | Sai nội dung hoặc sai quyền | Khớp template, thuộc `root`, quyền `0644` |
| Dịch vụ `nginx` | Đang dừng | Đang chạy |
| Tự khởi động cùng hệ thống | Đang tắt | Được bật |

Trong playbook, những trạng thái này thường được thể hiện bằng tham số của module:

```yaml
- name: Đảm bảo gói nginx đã được cài
  ansible.builtin.apt:
    name: nginx
    state: present

- name: Đảm bảo dịch vụ nginx chạy và được bật khi khởi động
  ansible.builtin.service:
    name: nginx
    state: started
    enabled: true
```

Ở đây, `present` diễn tả sự có mặt của gói; `started` diễn tả trạng thái đang chạy; `enabled: true` diễn tả cấu hình tự khởi động. Nếu điều kiện đã đúng, module có thể hoàn tất mà không cần thực hiện thay đổi.

Một số giá trị trạng thái có ý nghĩa khác nhau theo module. Chẳng hạn, `state: latest` của module quản lý gói yêu cầu phiên bản mới nhất có sẵn trong nguồn gói đang cấu hình, nên kết quả có thể thay đổi khi kho gói phát hành phiên bản mới. `state: restarted` của module dịch vụ chủ động yêu cầu khởi động lại, khác với `state: started` chỉ bảo đảm dịch vụ đang chạy. Vì vậy, không thể hiểu mọi giá trị `state` như nhau.

### Đích cấu hình được hình thành từ đâu?

Trong Ansible, trạng thái mong muốn được xác định bởi sự kết hợp của:

- **Inventory**: chọn các máy thuộc phạm vi áp dụng, chẳng hạn nhóm `webservers`.
- **Playbook và task**: gọi module để bảo đảm từng điều kiện cụ thể.
- **Variables và biểu thức Jinja2**: quyết định giá trị cấu hình cho môi trường hoặc nhóm máy.
- **Template, role và collection**: tái sử dụng cách tạo cấu hình, tổ chức các bước và các module cần thiết.

Ví dụ, cùng một template có thể đặt `worker_connections` của Nginx bằng `512` ở môi trường thử nghiệm và `2048` ở môi trường sản xuất thông qua biến. Mỗi máy có thể có **giá trị đích khác nhau** nhưng vẫn sử dụng cùng một cách quản lý. Cần quản lý các biến và nguồn dữ liệu nhất quán để đích không tự thay đổi giữa các lần chạy.

Ansible thực hiện các task theo thứ tự trong playbook. Bản thân playbook vẫn chứa logic điều khiển như `when`, `loop`, handler và các lệnh có tác dụng phụ; không phải mọi task đều tự động mang tính khai báo hoặc idempotent chỉ vì chúng xuất hiện trong YAML.

## 2. Tính lặp lại không đổi (idempotence): chạy lại không gây thêm thay đổi

Một phép biến đổi trạng thái `T` được gọi là **idempotent** khi việc áp dụng hai lần có cùng tác động trạng thái như áp dụng một lần:

\[
T(T(S)) = T(S)
\]

Trong ngữ cảnh quản lý cấu hình: nếu môi trường và tham số đầu vào không đổi, sau khi task đã đưa đối tượng về trạng thái mong muốn thì chạy lại task đó **không cần thay đổi đối tượng thêm lần nữa**.

Ví dụ, `ansible.builtin.file` bảo đảm thư mục tồn tại với quyền đã chỉ định:

```yaml
- name: Đảm bảo thư mục ứng dụng có quyền phù hợp
  ansible.builtin.file:
    path: /opt/myapp
    state: directory
    owner: root
    group: root
    mode: '0755'
```

- **Lần đầu**: nếu thư mục chưa có hoặc metadata sai, Ansible tạo/sửa thư mục và thường báo `changed`.
- **Lần tiếp theo**: nếu trạng thái vẫn đúng, task thường báo `ok`; không có thao tác sửa mới.
- **Sau khi có drift**: nếu ai đó đổi quyền thư mục sang `0777`, lần chạy tiếp theo có thể báo `changed` vì Ansible sửa quyền về `0755`. Đây là hành vi đúng của một task idempotent.

Idempotence **không có nghĩa** là mỗi lần chạy luôn phải báo `changed=0`. Nó chỉ có nghĩa là việc chạy lại trong **cùng điều kiện đầu vào và cùng trạng thái đã đạt được** không tiếp tục gây thay đổi. Những tác động bên ngoài như người dùng sửa tệp, cập nhật kho gói hoặc biến cấu hình đổi có thể khiến một lần chạy về sau cần sửa chữa trạng thái.

Trong kết quả thực thi, `ok` và `changed` là các trạng thái mà module báo về, không phải bằng chứng tuyệt đối về tính đúng đắn. Một lệnh có thể báo `ok` dù dữ liệu nghiệp vụ chưa đúng nếu điều kiện kiểm tra quá yếu; ngược lại, một task có thể luôn báo `changed` dù thao tác bên dưới không tạo khác biệt hữu ích nếu module hay `changed_when` được cấu hình không phù hợp.

## 3. Tính hội tụ (convergence): các lần áp dụng đưa hệ thống về đích

**Hội tụ** là tính chất của quá trình áp dụng cấu hình: từ một trạng thái thực tế khác đích, việc thực thi các bước quản lý đưa hệ thống đến một trạng thái thỏa mãn các điều kiện mong muốn.

Với trạng thái ban đầu `S₀`, các lần áp dụng tạo thành chuỗi:

```text
S₀: Nginx chưa cài, dịch vụ chưa chạy
      │ Chạy playbook
      ▼
S₁: Nginx đã cài, cấu hình đã ghi; dịch vụ chưa chạy do lỗi tạm thời
      │ Khắc phục nguyên nhân, chạy playbook lại
      ▼
S*:  Nginx đã cài, cấu hình đúng, dịch vụ đang chạy và được bật
      │ Chạy lại trong cùng điều kiện
      ▼
S*:  Không cần thay đổi thêm
```

Trong ví dụ này, các task idempotent giúp **chạy lại an toàn** những bước đã thành công; các bước chưa đạt đích vẫn có cơ hội hoàn tất. Khả năng hội tụ thực tế phụ thuộc vào các điều kiện như cấu hình đích khả thi, máy có thể kết nối, quyền đủ để sửa đổi, nguồn gói sẵn có, dịch vụ khởi động được và không có tác nhân liên tục thay đổi trạng thái theo hướng ngược lại.

Ansible **không tự chạy liên tục như một bộ điều khiển nền** theo mặc định. Hệ thống chỉ được kiểm tra và sửa chữa tại thời điểm bạn kích hoạt playbook, qua pipeline hoặc lịch chạy. Hội tụ cũng không được bảo đảm nếu một task luôn thất bại, hai task áp đặt các giá trị mâu thuẫn, hoặc có thay đổi bên ngoài diễn ra không ngừng.

### Phân biệt ba khái niệm

| Khái niệm | Câu hỏi cần trả lời | Minh họa |
| --- | --- | --- |
| Trạng thái mong muốn | Hệ thống **cần như thế nào**? | Nginx được cài và đang chạy. |
| Hội tụ | Việc áp dụng cấu hình có **đưa hệ thống tới đích** không? | Từ máy chưa cài Nginx đến máy phục vụ được yêu cầu. |
| Idempotence | **Chạy lại** có gây thay đổi thừa khi đích đã đạt không? | Task `state: started` không khởi động lại dịch vụ đang chạy. |

Một lệnh `systemctl restart nginx` được chạy ở mọi lượt có thể giữ dịch vụ ở trạng thái chạy sau mỗi lượt, nhưng mỗi lần chạy vẫn làm gián đoạn tiến trình. Nó có thể góp phần đạt điều kiện cuối cùng, song **không idempotent về tác động vận hành**. Trái lại, một task có điều kiện kiểm tra quá sơ sài có thể không làm gì trong mọi lần chạy (trông có vẻ idempotent), nhưng không thể đưa hệ thống đến trạng thái đúng (không hội tụ).

## 4. Ví dụ đầy đủ: quản lý cấu hình Nginx bằng playbook

Ví dụ dưới đây giả định các máy trong nhóm `webservers` dùng Debian/Ubuntu, có thể SSH đến, tài khoản triển khai có quyền `become` và đã cài các thành phần cần thiết để Ansible quản lý máy đích.

**Inventory** (`inventory.ini`):

```ini
[webservers]
web01.example.com ansible_user=deploy
web02.example.com ansible_user=deploy
```

**Playbook** (`site.yml`):

```yaml
---
- name: Duy trì trạng thái máy chủ web
  hosts: webservers
  become: true

  vars:
    nginx_worker_connections: 1024

  tasks:
    - name: Đảm bảo gói nginx hiện diện
      ansible.builtin.apt:
        name: nginx
        state: present

    - name: Đảm bảo tệp cấu hình nginx đúng chuẩn
      ansible.builtin.template:
        src: templates/nginx.conf.j2
        dest: /etc/nginx/nginx.conf
        owner: root
        group: root
        mode: '0644'
        validate: 'nginx -t -c %s'
      notify: Nạp lại cấu hình nginx

    - name: Đảm bảo nginx chạy và tự khởi động
      ansible.builtin.service:
        name: nginx
        state: started
        enabled: true

  handlers:
    - name: Nạp lại cấu hình nginx
      ansible.builtin.service:
        name: nginx
        state: reloaded
```

**Template** (`templates/nginx.conf.j2`):

```nginx
user www-data;
worker_processes auto;
pid /run/nginx.pid;

events {
    worker_connections {{ nginx_worker_connections }};
}

http {
    include /etc/nginx/mime.types;
    default_type application/octet-stream;
    access_log /var/log/nginx/access.log;
    error_log /var/log/nginx/error.log;
    sendfile on;
    include /etc/nginx/conf.d/*.conf;
}
```

Trong ví dụ này, `ansible.builtin.apt` kiểm tra sự có mặt của gói trước khi cần cài; `ansible.builtin.template` chỉ thay tệp khi nội dung hoặc metadata cần cập nhật; `ansible.builtin.service` bảo đảm hai điều kiện `started` và `enabled`. Tham số `validate` yêu cầu kiểm tra cú pháp cấu hình ứng viên bằng `nginx -t` trước khi thay tệp đích. Lệnh kiểm tra có thể phụ thuộc vào môi trường và các tệp được include, vì vậy cần thử với cấu trúc Nginx thực tế của hệ thống.

Handler `Nạp lại cấu hình nginx` được thông báo qua `notify` khi task template báo có thay đổi. Nếu nhiều task thông báo cùng một handler, Ansible thường chỉ chạy handler đó một lần tại điểm xử lý handler tương ứng. Khi tệp không đổi, handler không được thông báo và không cần nạp lại cấu hình. Điều này giúp tránh việc reload/restart không cần thiết trong mỗi lượt chạy.

Diễn biến thường gặp:

| Lượt chạy | Trạng thái trước đó | Kỳ vọng |
| --- | --- | --- |
| Lần 1 | Gói chưa cài, tệp khác chuẩn, dịch vụ chưa chạy | Những task cần sửa báo `changed`; handler được gọi nếu template đổi. |
| Lần 2 | Không ai sửa hệ thống hoặc biến cấu hình | Các task báo `ok`, không gọi handler; recap có thể có `changed=0`. |
| Lần 3 | Người khác sửa `nginx.conf` | Template khôi phục nội dung và báo `changed`; handler nạp lại cấu hình. |

Các kết quả trên là **kỳ vọng minh họa**, không phải bản ghi thực thi. Chúng chỉ đúng nếu module hoạt động bình thường, cấu hình hợp lệ, điều kiện môi trường ổn định và không có thay đổi ngoài playbook.

## 5. Những task dễ phá vỡ idempotence

### 5.1. Chạy lệnh có tác dụng phụ mỗi lần

```yaml
- name: Ví dụ không idempotent - ghi thêm một dòng mỗi lần chạy
  ansible.builtin.shell: 'date >> /var/log/myapp-deploy.log'
```

Mỗi lần chạy, dòng mới được nối vào log, bất kể máy đã đạt trạng thái mong muốn hay chưa. Lệnh `shell`, `command`, script tự viết hoặc API tùy biến **không mặc nhiên idempotent**. Nếu mục tiêu là bảo đảm một dòng cấu hình xuất hiện đúng một lần, nên dùng module chuyên dụng như `ansible.builtin.lineinfile`, `template` hoặc `copy`, thay vì nối chuỗi bằng `echo >>`.

Nếu thực sự phải dùng lệnh khởi tạo một lần, có thể dùng điều kiện bảo vệ phù hợp:

```yaml
- name: Khởi tạo ứng dụng khi chưa có dấu hoàn thành
  ansible.builtin.command:
    cmd: /usr/local/bin/myapp-init
    creates: /var/lib/myapp/.initialized
```

`creates` khiến module bỏ qua lệnh nếu đường dẫn đã tồn tại. **Điều kiện bắt buộc** là chương trình `myapp-init` phải tự tạo tệp `/var/lib/myapp/.initialized` **sau khi** khởi tạo thành công; nếu không, guard không phản ánh đúng trạng thái. Dấu hoàn thành cũng không đủ nếu chương trình có thể hỏng một phần mà vẫn để lại dấu. Với cấu hình quan trọng, hãy kiểm tra điều kiện nghiệp vụ thực tế thay vì chỉ một tệp đánh dấu.

### 5.2. Ép thực hiện hành động mỗi lần

```yaml
- name: Luôn khởi động lại dịch vụ
  ansible.builtin.service:
    name: nginx
    state: restarted
```

`restarted` yêu cầu một lần restart khi task chạy. Để duy trì trạng thái dịch vụ, dùng `state: started`; khi cấu hình đổi, dùng handler để reload hoặc restart **chỉ khi có lý do**. Tương tự, `state: reloaded` yêu cầu nạp lại dịch vụ khi task được gọi, nên thường hợp lý hơn trong handler gắn với thay đổi cấu hình.

### 5.3. Giá trị đích thay đổi giữa các lần chạy

Những template có thời gian hiện tại, mã ngẫu nhiên không cố định hoặc kết quả truy vấn luôn biến động có thể sinh nội dung khác ở mỗi lượt, khiến task `template` liên tục báo `changed`. Các biến trong inventory, group vars, host vars và Jinja2 nên cho kết quả **ổn định khi đầu vào không đổi**. Nếu cần thay đổi phiên bản hoặc secret, hãy cập nhật nguồn giá trị có kiểm soát; với dữ liệu nhạy cảm có thể dùng Ansible Vault để mã hóa dữ liệu lưu trữ.

### 5.4. Cố che `changed` thay vì kiểm soát thay đổi

```yaml
- name: Ví dụ chỉ che kết quả changed, không làm lệnh idempotent
  ansible.builtin.shell: 'echo x >> /tmp/example.txt'
  changed_when: false
```

`changed_when: false` chỉ thay đổi **cách Ansible báo cáo**, không ngăn lệnh thực sự nối thêm dòng. Việc báo sai `changed` còn có thể làm mất tín hiệu cần thiết để `notify` handler hoặc để người vận hành phát hiện drift. Hãy ưu tiên module khai báo trạng thái và guard chính xác; chỉ dùng `changed_when` khi có thể giải thích rõ điều kiện thay đổi thật.

## 6. Kiểm tra playbook có đạt và giữ được trạng thái hay không

Quy trình thử nghiệm phù hợp trên môi trường phát triển hoặc staging:

1. **Kiểm tra cú pháp** để bắt lỗi YAML và cấu trúc playbook.
2. **Xem trước thay đổi** bằng check mode và diff mode, nếu các module liên quan hỗ trợ.
3. **Chạy thật lần đầu**; xem các task đã sửa đúng đối tượng và dịch vụ hoạt động như yêu cầu chưa.
4. **Chạy thật lần hai với cùng đầu vào**, khi không có tác động bên ngoài; rà soát các task còn báo `changed`.
5. **Tạo drift có kiểm soát trong môi trường thử nghiệm**, ví dụ sửa quyền tệp, rồi chạy lại và xác minh Ansible phát hiện, khôi phục đích.

```bash
ansible-playbook -i inventory.ini site.yml --syntax-check
ansible-playbook -i inventory.ini site.yml --check --diff
ansible-playbook -i inventory.ini site.yml
ansible-playbook -i inventory.ini site.yml
```

`--check` cố gắng dự đoán thay đổi mà không áp dụng chúng; kết quả có thể thiếu hoặc không chính xác với module không hỗ trợ check mode đầy đủ, các tác vụ phụ thuộc trạng thái vừa tạo và một số thao tác bên ngoài. `--diff` hiển thị khác biệt ở các task hỗ trợ diff, nên phải tránh làm lộ nội dung bí mật trong output hoặc log CI. Không được coi `--check` là bằng chứng chắc chắn rằng chạy thật sẽ thành công.

Trong phần recap, hãy phân biệt:

```text
ok=...  changed=...  unreachable=...  failed=...
```

`changed=0` trong lần chạy lại là một **tín hiệu tốt**, nhưng chưa đủ để kết luận chất lượng playbook. Cần kiểm tra kết quả thực tế: dịch vụ trả lời đúng, cấu hình hợp lệ, quyền truy cập phù hợp, không mất dữ liệu và các điều kiện đích đều được thỏa mãn. Nếu một task cứ báo `changed`, hãy xác định nguyên nhân cụ thể: giá trị đầu vào thay đổi, module không nhận biết trạng thái hiện tại, handler bị gọi vô cớ hay chính hệ thống có drift.

## 7. Vận hành nhiều máy: điều kiện để hội tụ đáng tin cậy

Với một nhóm máy trong inventory, Ansible áp dụng các task lên từng host. Mỗi host có thể có trạng thái ban đầu khác nhau: máy A đã cài Nginx, máy B chưa cài, máy C có cấu hình bị sửa thủ công. Cùng một playbook có thể khiến A báo `ok`, B và C báo `changed`, miễn là điều kiện đích của cả ba giống nhau hoặc được cá thể hóa có chủ đích bằng biến.

Để quản lý ổn định ở quy mô lớn:

- **Xác định nguồn cấu hình chuẩn**: đặt biến, template và role dưới quản lý phiên bản; hạn chế sửa tay ngoài quy trình.
- **Giữ thứ tự phụ thuộc rõ ràng**: ví dụ cài gói trước khi đặt cấu hình, đặt cấu hình trước khi reload dịch vụ.
- **Ưu tiên module chuyên dụng**: dùng `apt`, `package`, `file`, `template`, `service`, `user`... thay cho shell khi có module mô tả đúng trạng thái cần duy trì.
- **Giới hạn phạm vi triển khai**: áp dụng dần theo nhóm host và xác minh kết quả trước khi mở rộng; đặt biến riêng cho từng môi trường.
- **Xử lý lỗi thực tế**: đảm bảo playbook có thể chạy lại sau lỗi tạm thời; kiểm tra những bước không thể rollback đơn giản như migration dữ liệu hoặc thay đổi tài nguyên bên ngoài.
- **Phân biệt phát hiện và sửa drift**: chạy ở chế độ kiểm tra để quan sát là một hoạt động khác với chạy playbook thật để khôi phục trạng thái; cần chủ động lên lịch hoặc kích hoạt từng hoạt động.

Với các thay đổi mang tính phá hủy, chẳng hạn xóa dữ liệu hoặc thay đổi schema, một task có thể idempotent theo nghĩa kỹ thuật mà vẫn không an toàn về nghiệp vụ. Phải xem xét hậu quả, điều kiện tiên quyết và khả năng phục hồi, thay vì chỉ đánh giá bằng `changed=0` ở lượt thứ hai.

## 8. Tự kiểm tra kiến thức

1. Một task `service: state: started` chạy hai lần, lần hai không báo thay đổi. Điều đó minh họa tính chất nào? **Idempotence**, nếu đầu vào và trạng thái liên quan không đổi.
2. Máy đang thiếu gói ứng dụng. Playbook cài gói, ghi cấu hình và khởi động dịch vụ thành công. Điều gì đã diễn ra? **Hội tụ** từ trạng thái thực tế về trạng thái mong muốn.
3. Một template dùng timestamp mới ở mỗi lần chạy và luôn báo `changed`. Có thể sửa bằng cách nào? Chỉ sinh timestamp khi thực sự cần hoặc đưa giá trị ổn định vào biến được quản lý; không nên dùng `changed_when: false` để che sai lệch.
4. Chạy lại playbook và thấy `changed=0` thì đã đủ kết luận hệ thống đúng chưa? **Chưa**. Cần kiểm tra các điều kiện thực tế, nhất là kết quả vận hành và các module có báo đúng trạng thái hay không.
5. Sau khi ai đó sửa quyền tệp bằng tay, task `file` lại báo `changed` để sửa quyền. Task có mất idempotence không? **Không**. Đầu vào trạng thái thực tế đã thay đổi nên có công việc cần làm để quay lại đích.

Điểm cần ghi nhớ khi viết Ansible là: **trạng thái mong muốn xác định đích, hội tụ nói về khả năng đến đích, còn idempotence giúp lặp lại việc áp dụng mà không phát sinh thao tác thừa khi đích đã được duy trì**. Kết hợp ba yếu tố với inventory, biến, template, handler và kiểm tra trước/sau khi chạy sẽ giúp quản trị hạ tầng nhiều máy nhất quán và có thể dự đoán hơn.
