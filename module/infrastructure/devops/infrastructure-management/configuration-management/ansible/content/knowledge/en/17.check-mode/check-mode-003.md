# Kết hợp --check, --diff và --limit trên phạm vi thử nghiệm

## 1. Mục tiêu của bước xem trước

Một playbook Ansible có thể tác động đến package, file cấu hình, quyền truy cập, service và tài nguyên bên ngoài trên nhiều máy. Trước khi triển khai rộng, người vận hành cần biết thay đổi dự kiến là gì, nội dung nào sẽ đổi và host nào thuộc phạm vi.

Ba tùy chọn giải quyết ba câu hỏi khác nhau:

- **--check:** chạy check mode, yêu cầu module mô phỏng thay đổi dự kiến thay vì thực hiện thao tác thay đổi thông thường.
- **--diff:** yêu cầu hiển thị khác biệt trước/sau do module hỗ trợ cung cấp.
- **--limit:** giới hạn tập host được chọn trong inventory cho lượt chạy, ví dụ một host canary.

Kết hợp ba tùy chọn tạo bước xem trước có phạm vi nhỏ: chọn host thử nghiệm, mô phỏng thay đổi và quan sát diff. Đây là công cụ hỗ trợ quyết định, không phải cam kết run thật sẽ hoàn toàn giống preview.

## 2. Hiểu từng tùy chọn

### 2.1. --check: dự đoán thay đổi

~~~bash
ansible-playbook -i inventory.ini site.yml --check
~~~

Check mode yêu cầu module có hỗ trợ đánh giá trạng thái dự kiến mà không áp dụng thay đổi bình thường.

| Trạng thái | Ý nghĩa trong check mode |
|---|---|
| ok | Không dự kiến cần thay đổi, hoặc task chỉ đọc |
| changed | Module dự đoán cần thay đổi nếu chạy thật |
| skipping | Task bị bỏ qua do điều kiện, tags hoặc giới hạn check mode |
| failed | Đánh giá trong check mode gặp lỗi; cần đọc task và thông báo |

changed trong check mode không có nghĩa thay đổi đã được áp dụng. Module template có thể dự đoán nội dung file đích cần đổi, nhưng file trên managed node chưa được ghi trong lượt mô phỏng.

Check mode có giới hạn:

- Không phải mọi module đều hỗ trợ check mode đầy đủ.
- Task command/shell tùy ý không tự biết lệnh có side effect gì. creates hoặc removes có thể hỗ trợ dự đoán ở mức đơn giản.
- Task sau phụ thuộc output của task trước có thể không có dữ liệu như run thật. Ví dụ task đầu dự kiến tạo file nhưng không tạo file; task sau đọc file có thể lỗi hoặc bị skip.
- Nhánh when dùng dữ liệu register có thể được đánh giá khác nếu output mô phỏng không đầy đủ.
- API ngoài, restart service và trạng thái runtime không phải lúc nào cũng mô phỏng được.

Check mode không phải sandbox hoàn chỉnh hay transaction có rollback. Phải xác định task/module nào không hỗ trợ và cách kiểm tra thay thế.

### 2.2. --diff: xem nội dung trước/sau

~~~bash
ansible-playbook -i inventory.ini site.yml --check --diff
~~~

--diff yêu cầu module cung cấp khác biệt trước/sau. Nó hữu ích với template, copy và một số module quản lý file/cấu hình. Diff không đảm bảo mọi thay đổi đều hiển thị: module phải hỗ trợ diff; tài nguyên binary hoặc phức tạp có thể không có biểu diễn văn bản; no_log hoặc chính sách bảo vệ dữ liệu có thể ẩn đầu ra. Diff cũng không tự cho thấy mọi side effect bên ngoài Ansible.

**Bảo mật:** Diff có thể chứa password, token, private key, connection string hoặc dữ liệu cá nhân được render vào file. Chỉ bật diff ở môi trường/kênh log được phép. Với task nhạy cảm, dùng no_log: true và bảo vệ nguồn secret; không chia sẻ output diff công khai.

### 2.3. --limit: thu hẹp host mục tiêu

~~~bash
# Một host
ansible-playbook -i inventory.ini site.yml --limit web01.example.internal

# Một nhóm
ansible-playbook -i inventory.ini site.yml --limit web_canary

# Nhiều host hoặc loại trừ
ansible-playbook -i inventory.ini site.yml --limit 'web01:web02'
ansible-playbook -i inventory.ini site.yml --limit 'web:!web03'
~~~

Pattern phải khớp inventory hostname hoặc group. Luôn xác minh bằng --list-hosts trước khi chạy.

--limit giới hạn host được chọn cho play, nhưng không đảm bảo mọi side effect chỉ xảy ra trên host đó:

- Task có delegate_to có thể thực thi trên host khác như localhost hoặc load balancer.
- run_once, local_action, API call hoặc task tác động hệ thống ngoài vẫn có thể tạo thay đổi ngoài managed host.
- Play khác trong cùng playbook có host pattern riêng; cần xem phạm vi cho từng play.

Không dùng tên --limit như hàng rào bảo vệ side effect. Phải đọc delegation và các lệnh gọi hệ thống ngoài.

## 3. Kết hợp cả ba trên host canary

Giả sử web01.example.internal là host canary trong nhóm web:

~~~bash
ansible-playbook -i inventory.ini site.yml \
  --limit web01.example.internal \
  --check \
  --diff
~~~

Lệnh này chọn host canary, mô phỏng thay đổi mà module hỗ trợ và hiển thị diff có sẵn.

Trước đó nên kiểm tra cú pháp và phạm vi:

~~~bash
ansible-playbook -i inventory.ini site.yml --syntax-check
ansible-playbook -i inventory.ini site.yml \
  --limit web01.example.internal --list-hosts
ansible-playbook -i inventory.ini site.yml \
  --limit web01.example.internal --check --diff
~~~

--syntax-check kiểm tra cấu trúc/cú pháp playbook, không chứng minh biến runtime, kết nối hoặc ứng dụng đều hợp lệ. --list-hosts liệt kê host được chọn, không dự đoán task nào được chạy qua when, tags hay điều kiện khác.

### Ví dụ task quản lý file

~~~yaml
- name: Bảo đảm thư mục ứng dụng tồn tại
  ansible.builtin.file:
    path: /opt/catalog
    state: directory
    owner: root
    group: root
    mode: "0755"

- name: Sinh cấu hình Nginx
  ansible.builtin.template:
    src: templates/catalog.conf.j2
    dest: /etc/nginx/conf.d/catalog.conf
    owner: root
    group: root
    mode: "0644"
    validate: "/usr/sbin/nginx -t -c %s"
  notify: Reload Nginx
~~~

Trong check mode, task có thể báo changed nếu dự đoán thư mục hoặc file cần đổi. Với template, --diff có thể trình bày phần nội dung trước/sau. Đây chỉ là dự đoán; file chưa được ghi bởi lượt mô phỏng. Khả năng validate chạy được còn phụ thuộc binary, file tạm, cấu trúc config và hỗ trợ check mode của module.

## 4. Quy trình rollout từ canary

~~~mermaid
flowchart TD
    A["Chuẩn bị inventory, vars, playbook"] --> B["syntax-check"]
    B --> C["list-hosts với limit canary"]
    C --> D["check + diff"]
    D --> E{"Phạm vi và diff đúng?"}
    E -->|"Không"| F["Sửa playbook/vars rồi kiểm tra lại"]
    F --> B
    E -->|"Có"| G["Áp dụng thật trên canary"]
    G --> H["Hậu kiểm service, file, health"]
    H --> I{"Canary đạt tiêu chí?"}
    I -->|"Không"| J["Dừng rollout, điều tra/rollback"]
    I -->|"Có"| K["Mở rộng theo batch"]
    K --> L["Hậu kiểm toàn bộ phạm vi"]
~~~

Quy trình tham khảo:

1. Chuẩn bị inventory, group/host vars, credentials và collections; xác minh môi trường và biến bắt buộc.
2. Rà soát delegate_to, run_once, local_action, API call và side effect ngoài managed host.
3. Chạy syntax-check, rồi list-hosts cho pattern limit.
4. Chạy check/diff trên canary và đọc output từng task.
5. Áp dụng thật trên canary, kiểm tra file, service, endpoint, log và tiêu chí nghiệp vụ.
6. Chỉ mở rộng khi canary đạt; triển khai theo batch và có điều kiện dừng/rollback.

Có thể dùng serial trong play để chia batch:

~~~yaml
- name: Triển khai web theo batch
  hosts: web
  serial: 2
  max_fail_percentage: 0
  tasks:
    - name: Áp dụng cấu hình
      ansible.builtin.template:
        src: templates/app.conf.j2
        dest: /etc/myapp/app.conf
        owner: root
        group: root
        mode: "0644"
~~~

serial: 2 chia host thành batch hai máy. max_fail_percentage điều khiển ngưỡng lỗi làm play dừng nhưng không thay thế health check hoặc rollback. --limit chọn tập host; serial chia batch trong tập đó. Có thể kết hợp cả hai.

## 5. Vì sao check mode khác run thật?

| Tình huống | Check mode | Run thật |
|---|---|---|
| Module file/template hỗ trợ check | Có thể dự đoán nội dung/quyền cần đổi | Ghi file và metadata thực tế |
| Task tạo user, task sau đọc home | User/home có thể chưa tồn tại | Task sau có thể thấy trạng thái vừa tạo |
| command/shell tùy ý | Không biết đầy đủ side effect; cần creates/removes hoặc xử lý riêng | Lệnh có thể thực sự thay đổi hệ thống |
| register phụ thuộc task trước | Output mô phỏng có thể thiếu | Có output từ module đã thực thi |
| Handler được notify | Không nhất thiết chạy giống run thật | Handler chạy theo thay đổi thực tế được báo |
| Module/API ngoài | Hỗ trợ mô phỏng tùy module | Có thể tạo/xóa tài nguyên thật |
| Module không hỗ trợ check | Có thể skip hoặc không dự đoán đầy đủ | Chạy logic thật theo module |

Ví dụ command có điều kiện file:

~~~yaml
- name: Tạo marker nếu chưa tồn tại
  ansible.builtin.command:
    argv:
      - /usr/local/bin/create-marker
  args:
    creates: /var/lib/myapp/initialized.marker
~~~

creates giúp bỏ qua lệnh nếu file đã tồn tại và cung cấp tín hiệu trạng thái đơn giản. Chỉ dùng khi marker đại diện đáng tin cho trạng thái mong muốn. Nếu command có nhiều side effect, ưu tiên module idempotent chuyên dụng. Không dùng check_mode: false tùy tiện để ép task thay đổi chạy trong lượt preview.

## 6. --limit trong playbook nhiều nhóm và delegation

Giả sử playbook có các play database, web và load balancer. Chạy --limit web01 có thể khiến hai play database/load_balancer không có host được chọn. Nếu web phụ thuộc DB đã cập nhật, không thể mặc định dependency đã được thực hiện. Chọn phạm vi gồm dependency, tách workflow hoặc xác minh dependency bằng bước riêng.

Một task delegate có thể tác động hệ thống ngoài host:

~~~yaml
- name: Đăng ký backend qua API từ control node
  ansible.builtin.uri:
    url: https://lb.example.internal/api/backends
    method: POST
    body_format: json
    body:
      hostname: "{{ inventory_hostname }}"
    status_code: 200
  delegate_to: localhost
~~~

Task thuộc host web được chọn nhưng request thực thi trên localhost và có thể tác động load balancer. --limit không phải hàng rào bảo vệ cho API side effect. Phải rà soát delegate_to, run_once, local_action và tích hợp ngoài.

Tags cũng ảnh hưởng task được thực hiện. Xem:

~~~bash
ansible-playbook -i inventory.ini site.yml --list-tags
~~~

Kết hợp --limit, --tags và --skip-tags cần được ghi rõ trong kế hoạch để không bỏ sót bước chuẩn bị hoặc hậu kiểm.

## 7. Bảo vệ dữ liệu khi dùng diff

Template có thể render password, token, private key, connection string hoặc dữ liệu cá nhân. Ví dụ:

~~~yaml
- name: Sinh file credentials
  ansible.builtin.template:
    src: templates/credentials.ini.j2
    dest: /etc/myapp/credentials.ini
    owner: root
    group: root
    mode: "0600"
  no_log: true
~~~

no_log hạn chế dữ liệu task xuất hiện trong output, kể cả diff liên quan. Nó không bảo vệ file đích, backup, nguồn secret hay log bên ngoài Ansible. Dùng Vault/secret manager và quyền file phù hợp. Không in output chứa bí mật rồi mới tìm cách che sau.

## 8. Đọc kết quả preview

Ví dụ recap trong check mode:

~~~text
PLAY RECAP ************************************************************
web01.example.internal : ok=4 changed=2 unreachable=0 failed=0 skipped=1 rescued=0 ignored=0
~~~

- changed=2: hai kết quả task dự đoán cần thay đổi; chưa áp dụng.
- skipped=1: tìm task bị skip và lý do.
- failed=0: không chứng minh mọi yêu cầu đã được kiểm tra.
- unreachable=0: không có host bị ghi nhận unreachable trong lượt chạy.

| Kết quả | Quyết định |
|---|---|
| Diff đúng, host đúng, không skip task quan trọng | Có thể chuyển sang canary run thật |
| Diff chứa giá trị ngoài dự kiến | Dừng, kiểm tra biến/precedence/template |
| Host bị limit sai hoặc thiếu dependency | Sửa phạm vi trước khi chạy |
| Task quan trọng không hỗ trợ check mode | Thiết kế kiểm tra riêng hoặc thử canary an toàn |
| Diff chứa secret | Không chia sẻ output; bảo vệ hoặc ẩn task nhạy cảm |
| failed hoặc unreachable khác 0 | Không mở rộng; điều tra |
| skipped chưa giải thích được | Chưa kết luận; kiểm tra điều kiện và phạm vi |

Đọc output từng task, không chỉ nhìn recap. Nếu probe readiness bị skip, không được coi dịch vụ đã khỏe.

## 9. Lệnh mẫu theo giai đoạn

~~~bash
# Cú pháp
ansible-playbook -i inventory.ini site.yml --syntax-check

# Tags và host canary
ansible-playbook -i inventory.ini site.yml --list-tags
ansible-playbook -i inventory.ini site.yml --limit web01 --list-hosts

# Preview
ansible-playbook -i inventory.ini site.yml --limit web01 --check --diff

# Áp dụng thật trên canary sau khi review
ansible-playbook -i inventory.ini site.yml --limit web01

# Mở rộng nhóm web sau khi canary đạt tiêu chí
ansible-playbook -i inventory.ini site.yml --limit web
~~~

Lệnh cuối có thể bao gồm lại canary. Nếu muốn loại nó, dùng pattern loại trừ đúng cú pháp và xác minh bằng --list-hosts. Trước run thật, kiểm tra inventory, extra vars, vault IDs và working directory; cùng playbook nhưng đầu vào khác có thể tạo diff khác.

## 10. Lỗi thường gặp

| Triệu chứng | Nguyên nhân | Hướng xử lý |
|---|---|---|
| Check báo changed nhưng file không đổi | Đây là dự đoán | Run thật trên canary sau review |
| Check bỏ qua task cần thiết | Module/task không hỗ trợ hoặc điều kiện chưa đạt | Đọc tài liệu module và kiểm tra riêng |
| Diff trống | Module không hỗ trợ diff, no_log hoặc không có diff dạng text | Xác minh module an toàn |
| Check lỗi vì file chưa tồn tại | Task trước chỉ dự kiến tạo file | Tách kiểm tra hoặc thử canary thật |
| Limit chọn nhầm host | Pattern sai hoặc nhầm inventory_hostname với ansible_host | Dùng list-hosts và inventory graph |
| Dependency không chạy | Dependency không nằm trong limit | Sửa scope hoặc tách workflow |
| Delegate vẫn gọi API ngoài | Side effect qua localhost/delegate | Rà soát delegation và tác động ngoài host |
| Diff làm lộ secret | File nhạy cảm được render | no_log, Vault, hạn chế output |
| Preview đạt nhưng run thật lỗi | Check mode không mô phỏng runtime đầy đủ | Canary thật và hậu kiểm |
| failed=0 nhưng thiếu bước | Task bị skipped/ignored/rescued | Đọc output từng task, xác minh tiêu chí |

## 11. Checklist trước khi chạy

- [ ] Chọn đúng inventory và môi trường.
- [ ] Chạy --syntax-check.
- [ ] Dùng --list-hosts với pattern --limit.
- [ ] Rà soát delegate_to, run_once, local_action, API và side effect ngoài host.
- [ ] Chạy --check --diff trên canary; hiểu changed là dự đoán.
- [ ] Điều tra task skipped/failed/unreachable/ignored/rescued liên quan yêu cầu.
- [ ] Kiểm tra diff, quyền file, nội dung render và secret exposure.
- [ ] Xác định module không hỗ trợ check mode và cách kiểm tra riêng.
- [ ] Áp dụng thật trên canary và hậu kiểm service/endpoint/tài nguyên.
- [ ] Mở rộng theo batch với tiêu chí dừng và phương án khôi phục.

## 12. Bài tập thực hành và tự kiểm tra

### Tình huống A — Preview một host

Inventory có 20 host web. Bạn muốn xem trước file Nginx trên web03 mà chưa áp dụng thay đổi. Viết lệnh phù hợp.

**Gợi ý:**

~~~bash
ansible-playbook -i inventory.ini site.yml --limit web03 --check --diff
~~~

Nên chạy thêm --list-hosts để xác minh web03 là đúng inventory host.

### Tình huống B — Diff chứa secret

Một template sinh file database credentials. Preview làm password xuất hiện trong log CI. Cần xử lý thế nào?

**Gợi ý:** Tách task nhạy cảm, dùng no_log: true, bảo vệ Vault/secret manager và log storage; không chia sẻ output đã lộ bí mật.

### Tình huống C — Thiếu dependency

Playbook có play database rồi play web. Bạn chạy --limit web01, nhưng web cần endpoint DB được cập nhật trong play đầu. Vì sao không thể mặc định DB đã được xử lý?

**Gợi ý:** Play database có thể không có host trong limit. Chọn phạm vi gồm dependency, tách workflow hoặc xác minh DB bằng bước riêng.

### Tình huống D — Module bị bỏ qua

Check mode kết thúc failed=0, nhưng task chạy lệnh tùy chỉnh bị skip. Có thể triển khai toàn bộ không?

**Gợi ý:** Chưa. Xác định vì sao task không hỗ trợ hoặc không chạy trong check mode, thiết kế phương pháp kiểm tra riêng và thử canary thật.

### Câu hỏi tổng hợp

1. Phân biệt vai trò của --check, --diff và --limit.
2. Trong check mode, changed=1 có nghĩa thay đổi đã được ghi lên managed node không?
3. --limit web01 có ngăn delegate_to localhost gọi API ngoài không?
4. Vì sao --list-hosts không cho biết task nào bị skip bởi when?
5. serial: 2 khác --limit thế nào?
6. Vì sao phải xem xét secret trước khi bật --diff?
7. Khi nào có thể chuyển từ check mode sang run thật trên canary?

**Gợi ý trả lời:** (1) Check mô phỏng, diff trình bày khác biệt được hỗ trợ, limit chọn host. (2) Không; đó là dự đoán. (3) Không; task delegate có thể tác động localhost/API. (4) List-hosts chỉ chọn host, không thực thi điều kiện task. (5) Serial chia batch trong tập host; limit thu hẹp tập host. (6) Diff có thể in nội dung bí mật ra output/log. (7) Khi scope, biến và diff đã được review, task skip/không hỗ trợ đã được xử lý và có tiêu chí canary/hậu kiểm rõ.

**Ghi nhớ:** Kết hợp --limit, --check và --diff để kiểm soát phạm vi và xem trước thay đổi. Preview chỉ là một lớp kiểm tra. Muốn rollout an toàn, phải hiểu module hỗ trợ check/diff đến đâu, kiểm tra side effect ngoài host, bảo vệ secrets, chạy thật trên canary, hậu kiểm rồi mới mở rộng.
