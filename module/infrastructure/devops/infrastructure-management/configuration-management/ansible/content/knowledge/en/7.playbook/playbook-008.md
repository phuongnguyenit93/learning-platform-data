# Đọc PLAY RECAP và phân biệt thành công với đúng trạng thái mong muốn

## 1. Vì sao PLAY RECAP quan trọng nhưng chưa đủ?

Ansible giúp tự động hóa cấu hình nhiều máy bằng **inventory**, kết nối, **playbook**, module và biến Jinja2. Người vận hành thường kết thúc một lượt chạy bằng cách nhìn vào phần `PLAY RECAP`. Đây là bản tóm tắt kết quả thực thi trên **từng host**: bao nhiêu tác vụ được ghi nhận là thành công, có thay đổi, bị bỏ qua, thất bại hoặc không thể kết nối.

Tuy nhiên, có hai câu hỏi khác nhau:

1. **Playbook đã chạy thành công theo các điều kiện mà Ansible biết chưa?** Câu trả lời đến từ kết quả task, trạng thái lỗi, mã thoát và `PLAY RECAP`.
2. **Hệ thống thực sự đang ở trạng thái mong muốn và đáp ứng yêu cầu vận hành chưa?** Câu trả lời còn cần kiểm tra tài nguyên, cấu hình, dịch vụ, hành vi ứng dụng và phạm vi máy đã xử lý.

Một playbook có `failed=0` vẫn có thể cấu hình nhầm môi trường, chạy lệnh không làm được điều người viết mong muốn, hoặc bỏ qua bước kiểm tra sức khỏe ứng dụng. Ngược lại, `changed>0` không tự chứng minh ứng dụng đã sẵn sàng.

**Mục tiêu của bài:** đọc đúng ý nghĩa các chỉ số `PLAY RECAP`, nhận ra những trường hợp chỉ số có thể gây hiểu nhầm, và xây dựng bước **hậu kiểm (post-deployment verification)** để xác nhận hệ thống đạt trạng thái mong muốn. Chủ đề này đặc biệt hữu ích khi chạy cùng một playbook qua nhiều host, tái sử dụng roles/collections, dùng handlers, kiểm tra trước thay đổi và vận hành Ansible trong CI/CD.

## 2. Đọc một PLAY RECAP điển hình

Giả sử playbook cấu hình Nginx trên hai host. Sau khi chạy, phần cuối màn hình có thể hiển thị:

~~~text
PLAY RECAP ***********************************************************
web01.example.internal : ok=5  changed=2  unreachable=0  failed=0  skipped=1  rescued=0  ignored=0
web02.example.internal : ok=5  changed=0  unreachable=0  failed=0  skipped=1  rescued=0  ignored=0
~~~

Đây là **kết quả giả định để học cách đọc**, không phải số liệu thu được từ một playbook đang chạy. Cách trình bày có thể khác theo phiên bản Ansible và callback plugin, nhưng ý nghĩa các bộ đếm thông dụng là:

| Trường | Diễn giải thực tế | Điều không thể tự suy ra |
|---|---|---|
| `ok` | Số kết quả tác vụ được Ansible ghi nhận hoàn thành thành công trên host, bao gồm tác vụ có thay đổi | Không có nghĩa mọi yêu cầu nghiệp vụ đã được kiểm chứng |
| `changed` | Số kết quả tác vụ mà module/điều kiện của task **báo đã thay đổi** | Không phải số file, package, dòng cấu hình hoặc resource đã đổi; cũng không bảo đảm thay đổi đúng |
| `unreachable` | Số lần host bị ghi nhận không thể truy cập qua connection plugin ở lượt chạy đó | Không có nghĩa host thực sự tắt hoặc toàn bộ mạng gặp lỗi |
| `failed` | Số kết quả thất bại **chưa được xử lý để tiếp tục như thành công** trong thống kê của lượt chạy | `failed=0` không loại trừ lỗi đã bỏ qua, được cứu bằng `rescue` hay lỗi logic nghiệp vụ |
| `skipped` | Số kết quả task không được thực hiện do điều kiện, tags, check mode hoặc cơ chế bỏ qua tương ứng | Không có nghĩa task đã đạt trạng thái mong muốn |
| `rescued` | Số thất bại được xử lý theo khối `block`/`rescue` | Không bảo đảm tình trạng sau khi phục hồi đã đạt yêu cầu |
| `ignored` | Số lỗi được cho phép bỏ qua, ví dụ task có `ignore_errors: true` | Không có nghĩa thao tác bị lỗi trở thành thành công về nghiệp vụ |

Một số điểm dễ nhầm:

- `ok` và `changed` **không phải hai tập tác vụ loại trừ nhau**. Tác vụ hoàn thành và báo có thay đổi thường được tính trong `ok` **và** `changed`. Vì vậy, không cộng `ok + changed` để tính tổng tác vụ thành công.
- Bộ đếm theo **host**, không phải tổng số máy của một nhóm hay số lần thay đổi vật lý. Một task có loop, retry hoặc handler có thể tạo thống kê không tương ứng một-một với các dòng YAML mà người học nhìn thấy.
- `gather_facts`, handlers và các task được đưa vào qua role/import/include có thể xuất hiện trong diễn biến và thống kê, tùy cách chúng thực thi.
- Một host không có dòng trong recap có thể **chưa được chọn** bởi `hosts:`/`--limit`, chứ không nhất thiết là lỗi kết nối. Phải đối chiếu trước với danh sách host mục tiêu.

Từ ví dụ trên có thể nói: ở lượt chạy minh họa, cả hai host đều không có lỗi kết nối hoặc thất bại chưa xử lý được thống kê; `web01` có hai kết quả báo thay đổi còn `web02` không có kết quả báo thay đổi. **Chưa đủ căn cứ** để khẳng định Nginx phục vụ đúng nội dung, cấu hình an toàn hay ứng dụng phía sau hoạt động.

## 3. Hiểu trình tự PLAY/TASK/RECAP

Trên đầu một lượt chạy, Ansible thường liệt kê tên play và từng task:

~~~text
PLAY [Cấu hình máy web] ***********************************************

TASK [Gathering Facts] ***********************************************
ok: [web01.example.internal]

TASK [Cài Nginx] *****************************************************
changed: [web01.example.internal]

TASK [Bảo đảm Nginx đang chạy] ****************************************
ok: [web01.example.internal]

PLAY RECAP ***********************************************************
web01.example.internal : ok=3  changed=1  unreachable=0  failed=0  skipped=0  rescued=0  ignored=0
~~~

Ba nhãn kết quả thường thấy trong log:

- `ok: [host]`: tác vụ thành công, thường không có thay đổi được báo cáo.
- `changed: [host]`: tác vụ thành công và Ansible ghi nhận `changed=true`; đó cũng là kết quả thuộc nhóm thành công.
- `fatal: [host]: FAILED!` hoặc `UNREACHABLE!`: tác vụ lỗi hoặc không thể kết nối, cần xem nguyên nhân trước khi kết luận về host đó.

`PLAY RECAP` là **thống kê cuối lượt chạy**, không thay thế việc xem lỗi cụ thể ở task. Nếu `failed=1`, hãy quay lên tìm tên task, host, thông tin `msg`, `rc`, `stdout`/`stderr` và điều kiện liên quan. Không nên chỉ nhìn tổng số lỗi rồi phỏng đoán nguyên nhân.

## 4. Phân biệt các loại kết quả

### 4.1. `ok`: câu lệnh được báo là hoàn thành

Giả sử task kiểm tra hostname:

~~~yaml
- name: Đọc tên máy
  ansible.builtin.command: hostname
  register: host_result
  changed_when: false
~~~

`changed_when: false` phù hợp vì mục đích là **đọc** thông tin. Nếu lệnh chạy thành công, task thường được ghi `ok`; điều đó chỉ nói lệnh `hostname` đã hoàn thành theo kiểm tra của Ansible. Nó không chứng minh hostname khớp chuẩn đặt tên, DNS hợp lệ hay máy có đúng vai trò mà inventory mô tả.

Muốn xác minh quy tắc mong muốn, phải **so sánh kết quả với điều kiện chấp nhận**:

~~~yaml
- name: Bảo đảm hostname đúng giá trị dự kiến
  ansible.builtin.assert:
    that:
      - host_result.stdout == expected_hostname
    fail_msg: "Hostname trên máy không khớp expected_hostname"
~~~

`expected_hostname` cần có giá trị đúng cho từng host, ví dụ từ inventory/host_vars đã được quản trị. Task `assert` là một kiểm tra có ý nghĩa; nếu điều kiện sai thì playbook báo thất bại thay vì chỉ “đọc được hostname”.

### 4.2. `changed`: Ansible báo đã tác động, chưa khẳng định đúng

Với module trạng thái:

~~~yaml
- name: Bảo đảm thư mục ứng dụng tồn tại
  ansible.builtin.file:
    path: /opt/myapp
    state: directory
    owner: root
    group: root
    mode: "0755"
~~~

Nếu thư mục chưa tồn tại hoặc metadata sai, module thường thay đổi để đạt giá trị khai báo và trả `changed=true`. Nếu trạng thái đã đúng, chạy lại thường trả `ok`/`changed=false`. Đây là hành vi **idempotent** của tác vụ trong phạm vi module và điều kiện thực tế.

Nhưng với lệnh tùy ý:

~~~yaml
- name: Hiển thị phiên bản ứng dụng
  ansible.builtin.command: /usr/local/bin/myapp --version
~~~

`command` thường báo `changed` khi lệnh được thực thi, dù chỉ in phiên bản. Việc thêm `changed_when: false` giúp thống kê phản ánh bản chất tác vụ đọc:

~~~yaml
- name: Hiển thị phiên bản ứng dụng
  ansible.builtin.command: /usr/local/bin/myapp --version
  changed_when: false
~~~

Ngược lại, cố tình gắn `changed_when: false` cho một lệnh thực sự sửa file **chỉ che tín hiệu báo cáo**, không làm cho tác vụ trở nên idempotent. Một task có `changed=0` không chứng minh không có bất kỳ tác động bên ngoài nào.

### 4.3. `failed` và `unreachable`: hai lớp vấn đề khác nhau

`failed` thường phản ánh **task đã tới bước thực thi/đánh giá rồi thất bại**, ví dụ package không tồn tại, lệnh trả mã lỗi, assert sai hoặc service không thể start. `unreachable` thường cho biết Ansible không thể giao tiếp qua connection plugin, ví dụ sai host, cổng, xác thực SSH hoặc host key.

Một trường hợp điển hình:

~~~text
fatal: [web01.example.internal]: UNREACHABLE! => {"msg": "Failed to connect ..."}
~~~

Trước khi thử lại cần kiểm tra inventory, DNS/địa chỉ, cổng, SSH host key, SSH user và credential. **Không** tắt xác minh host key chỉ để bỏ qua cảnh báo.

Ví dụ khác:

~~~text
fatal: [web01.example.internal]: FAILED! => {"msg": "Could not find the requested service"}
~~~

Trong tình huống này, kết nối đã đi xa hơn bước SSH; cần kiểm tra tên service, công cụ quản lý dịch vụ, gói đã cài và môi trường hệ điều hành. Lỗi một task có thể khiến các task tiếp theo của host đó không chạy, nên máy có thể ở **trạng thái triển khai dở dang**.

### 4.4. `skipped`: không chạy không có nghĩa là đạt chuẩn

Ví dụ:

~~~yaml
- name: Cài Nginx trên Debian/Ubuntu
  ansible.builtin.apt:
    name: nginx
    state: present
  when: ansible_facts.os_family == "Debian"
~~~

Task có thể bị `skipped` trên host không thuộc họ Debian. Điều đó hợp lý nếu role còn nhánh khác quản lý package trên RHEL; nhưng nếu không có nhánh thay thế, một host có thể **không bao giờ được cấu hình**. Muốn kiểm tra đầy đủ, cần đối chiếu điều kiện `when`, tags, danh sách host và yêu cầu hệ điều hành.

Ở check mode, một số task không hỗ trợ mô phỏng cũng có thể bị bỏ qua. Nếu chỉ nhìn `failed=0` và `skipped>0` mà không điều tra, sẽ dễ tưởng nhầm mọi yêu cầu đã được đánh giá.

### 4.5. `ignored` và `rescued`: lỗi được xử lý, vẫn phải đánh giá hậu quả

Ví dụ có chủ đích bỏ qua lỗi:

~~~yaml
- name: Kiểm tra công cụ phụ trợ tùy chọn
  ansible.builtin.command: /usr/local/bin/optional-diagnostic
  register: diagnostic_result
  ignore_errors: true
  changed_when: false
~~~

Nếu công cụ không tồn tại hoặc trả mã lỗi, task có thể tăng bộ đếm `ignored` và play vẫn chạy tiếp. Phù hợp hay không phụ thuộc nghiệp vụ: có thể bỏ qua bước chẩn đoán phụ, nhưng **không nên bỏ qua** lỗi cài gói quan trọng chỉ để đạt `failed=0`.

Với `block`/`rescue`:

~~~yaml
- name: Thử một thao tác và phục hồi nếu lỗi
  block:
    - name: Thực hiện cập nhật
      ansible.builtin.command: /usr/local/bin/appctl update
  rescue:
    - name: Chạy thao tác phục hồi đã được thiết kế
      ansible.builtin.command: /usr/local/bin/appctl rollback
~~~

Đây là ví dụ ý tưởng; giả định `appctl` có các lệnh `update`/`rollback` và cơ chế rollback đúng. Nếu task trong `block` lỗi nhưng `rescue` chạy thành công, Ansible có thể ghi `rescued` và không xem lỗi đó là thất bại chưa được xử lý ở cuối lượt chạy. **Vẫn cần kiểm tra ứng dụng sau rollback**: việc thực thi `rollback` thành công không tự bảo đảm phiên bản cũ hoạt động hoặc dữ liệu đã nhất quán.

## 5. Ba câu kết luận khác nhau

Để tránh quá tin vào `PLAY RECAP`, phân biệt rõ ba kết luận:

| Kết luận | Bằng chứng cần có | Ví dụ phản chứng |
|---|---|---|
| **Lệnh/playbook chạy xong** | Quá trình kết thúc và có mã thoát/recap | Playbook kết thúc nhưng chỉ chọn một host thay vì mười host |
| **Các task được Ansible xem là thành công** | Không có lỗi chưa xử lý trên các host mục tiêu; đọc kỹ `failed`, `unreachable`, `ignored`, `rescued` và log | Task `command` trả 0 nhưng công cụ không áp dụng thay đổi mong đợi |
| **Trạng thái mong muốn được đáp ứng** | Kiểm tra rõ package, file, service, cấu hình, endpoint và tiêu chí nghiệp vụ trên **đúng các host/đối tượng cần quản lý** | Nginx chạy nhưng website trả lỗi 503 hoặc vẫn dùng cấu hình cũ |

Số liệu recap là **bằng chứng về quá trình thực thi**. Để chứng minh trạng thái mong muốn, cần kết hợp với các kiểm tra độc lập hoặc điều kiện chấp nhận đã khai báo.

Ví dụ: `ok=8 changed=0 failed=0 unreachable=0` trên tất cả máy web là dấu hiệu tốt về khả năng chạy lại ổn định, nhưng có thể do các task chỉ đọc, bị đặt `changed_when: false` hoặc cấu hình mong muốn vốn đã sai. Ngược lại, `changed=2` sau một lần triển khai hợp lệ không phải vấn đề nếu hai thay đổi đó được dự kiến.

## 6. Ví dụ hoàn chỉnh: cấu hình Nginx và kiểm tra trạng thái

Giả sử inventory có nhóm `web` gồm các máy Ubuntu/Debian, control node kết nối SSH thành công và tài khoản được phép nâng quyền bằng `sudo`. Mục tiêu vận hành là:

- Gói `nginx` phải được cài.
- Dịch vụ `nginx` phải đang chạy và được bật khi máy khởi động.
- HTTP tại `http://127.0.0.1/` trên **từng máy web** phải trả mã `200`.

Playbook `nginx-verify.yml`:

~~~yaml
---
- name: Cấu hình và xác minh Nginx trên các máy web
  hosts: web
  become: true
  tasks:
    - name: Bảo đảm Nginx đã được cài
      ansible.builtin.apt:
        name: nginx
        state: present

    - name: Bảo đảm Nginx đang chạy và được bật lúc khởi động
      ansible.builtin.service:
        name: nginx
        state: started
        enabled: true

    - name: Xác minh máy web phục vụ HTTP thành công
      ansible.builtin.uri:
        url: http://127.0.0.1/
        method: GET
        status_code: 200
      register: http_check
      become: false
      changed_when: false
      retries: 5
      delay: 2
      until: (http_check.status | default(0)) == 200
~~~

Trong ví dụ này, yêu cầu `HTTP 200` chỉ hợp lý nếu ứng dụng/Nginx của hệ thống được thiết kế phục vụ đúng URL đó. Một ứng dụng khác có thể cần kiểm tra `/health`, xác thực TLS, header, nội dung phản hồi hoặc truy cập qua load balancer. `127.0.0.1` là địa chỉ loopback **của mỗi managed node**, vì module `uri` chạy trên host tương ứng (trừ khi playbook cấu hình delegate khác).

Giả sử một lần chạy đầu có Nginx chưa được cài. Một kết quả **minh họa có thể xuất hiện**:

~~~text
PLAY RECAP ***********************************************************
web01.example.internal : ok=4  changed=2  unreachable=0  failed=0  skipped=0  rescued=0  ignored=0
web02.example.internal : ok=4  changed=1  unreachable=0  failed=0  skipped=0  rescued=0  ignored=0
~~~

Tại sao có thể là `ok=4` dù playbook có ba task chính? Mặc định Ansible còn chạy tác vụ `Gathering Facts` trước các task được khai báo, và tác vụ này được tính vào recap khi thành công. Số `changed` phụ thuộc trạng thái thực tế trước khi chạy. Với thay đổi ở package/service, các module tương ứng có thể báo thay đổi; task `uri` được đặt `changed_when: false` vì nó **chỉ kiểm tra HTTP**.

Trong kết quả này, có thể kết luận:

1. Những module/kiểm tra được liệt kê đều được Ansible ghi nhận thành công trên cả hai host.
2. Nginx đã được yêu cầu cài/chạy qua module trạng thái; HTTP local trả 200 trong lúc playbook kiểm tra.
3. Vẫn chưa thể khẳng định người dùng bên ngoài truy cập được website qua DNS, load balancer, firewall hoặc rằng nghiệp vụ hoạt động đúng. Muốn kết luận rộng hơn cần kiểm tra đúng chuỗi truy cập thật của người dùng.

Nếu sau khi cấu hình đã ổn định, chạy lại cùng playbook và cùng inventory mà thấy:

~~~text
PLAY RECAP ***********************************************************
web01.example.internal : ok=4  changed=0  unreachable=0  failed=0  skipped=0  rescued=0  ignored=0
web02.example.internal : ok=4  changed=0  unreachable=0  failed=0  skipped=0  rescued=0  ignored=0
~~~

đó là một **tín hiệu tốt về khả năng chạy lại ổn định**. Song bằng chứng mạnh hơn đến từ việc các task hậu kiểm vẫn thành công và tiêu chí vận hành thực sự được kiểm chứng.

### Bổ sung kiểm tra nội dung khi HTTP 200 chưa đủ

Giả sử endpoint `/health` trả JSON có cấu trúc `{"status":"ok"}`. Khi đó có thể kiểm tra cả nội dung:

~~~yaml
- name: Gọi endpoint health của ứng dụng
  ansible.builtin.uri:
    url: http://127.0.0.1:8080/health
    method: GET
    status_code: 200
    return_content: true
  register: health
  changed_when: false

- name: Xác nhận ứng dụng sẵn sàng
  ansible.builtin.assert:
    that:
      - health.json is defined
      - health.json.status | default('') == 'ok'
    fail_msg: "Health endpoint chưa trả trạng thái ok"
~~~

Đoạn này chỉ áp dụng khi **hợp đồng của ứng dụng thực sự** quy định endpoint, cổng và schema JSON đó. Một mã HTTP 200 trả trang lỗi HTML hoặc thông tin không đúng mong đợi không nên được xem là “đạt yêu cầu” chỉ vì task `uri` không thất bại.

## 7. Mã thoát lệnh và kết quả trên CI/CD

Khi chạy:

~~~bash
ansible-playbook -i inventory.ini nginx-verify.yml \
  --limit 'web01.example.internal'
~~~

quy trình CI/CD thường dựa vào **exit status** của `ansible-playbook` để biết bước thực thi thành công hay thất bại. Thông thường mã `0` nghĩa là Ansible kết thúc không có lỗi khiến lệnh thất bại; mã khác `0` cho biết có vấn đề ở cú pháp, chạy task, kết nối hoặc điều kiện khác theo mã mà Ansible trả về.

**Mã thoát 0 vẫn không phải bằng chứng đầy đủ rằng hệ thống đúng trạng thái**. Ví dụ:

- `ignore_errors: true` có thể cho phép play tiếp tục sau một task lỗi.
- `block/rescue` có thể xử lý một thất bại và để run kết thúc thành công.
- `failed_when: false` có thể khiến một lệnh trả lỗi được đánh giá không thất bại.
- Task chỉ được áp dụng cho một phần host vì `hosts:`, `--limit`, `when` hoặc tags.
- Playbook thiếu bước kiểm tra tiêu chí vận hành thực tế.

Vì vậy, pipeline nên yêu cầu **mã thoát phù hợp + tập host đúng + các assertion/health check cần thiết đạt**, rồi mới coi đợt thay đổi là đáp ứng yêu cầu.

Trong môi trường CI, kết quả sự kiện/task còn có thể được lưu dưới định dạng máy đọc qua callback plugin hoặc công cụ quản lý Ansible. Không nên dựa hoàn toàn vào việc tách chuỗi văn bản của một callback cụ thể, vì định dạng màn hình có thể thay đổi theo cấu hình, plugin và phiên bản.

## 8. Khi nào `changed=0` mới là tín hiệu tốt?

Ansible thường được dùng để diễn đạt trạng thái mong muốn bằng các module hỗ trợ tính **idempotent**. Với cùng tài nguyên và cùng điều kiện, sau một lượt áp dụng thành công, chạy lại thường không cần thay đổi thêm.

~~~mermaid
flowchart TD
    A["Khai báo trạng thái mong muốn"] --> B["Chạy playbook trên đúng host"]
    B --> C["Đọc PLAY RECAP và task output"]
    C --> D{"Có lỗi hoặc host chưa được xử lý?"}
    D -->|"Có"| E["Điều tra, khắc phục, chạy lại có kiểm soát"]
    D -->|"Không"| F["Hậu kiểm cấu hình và hành vi thực"]
    F --> G{"Đạt tiêu chí chấp nhận?"}
    G -->|"Không"| H["Sửa yêu cầu/task hoặc điều kiện môi trường"]
    G -->|"Có"| I["Có thể chạy lại để quan sát idempotence"]
    I --> J["changed=0 thường là dấu hiệu hội tụ"]
    J --> K["Tiếp tục giám sát drift và sức khỏe"]
~~~

Muốn dùng `changed=0` làm bằng chứng có ý nghĩa, cần ít nhất các điều kiện:

1. Playbook thực sự chọn **đúng host và tài nguyên** theo kế hoạch.
2. Các task quản lý trạng thái đã chạy, không bị bỏ qua hoặc bị che lỗi ngoài ý muốn.
3. Logic `changed_when` phản ánh đúng việc thay đổi; module hỗ trợ phát hiện trạng thái thật.
4. Lần chạy trước đã áp dụng trạng thái mong muốn, và lần kiểm tra mới không có drift quan trọng.
5. Các điều kiện chấp nhận được kiểm tra trực tiếp bằng module đọc trạng thái, `assert` hoặc bài kiểm thử ứng dụng thích hợp.

Ví dụ `changed=0` ở một playbook chỉ có `debug` hoặc `command` đã gắn `changed_when: false` **không cho biết gì** về việc cấu hình đã đúng. Ngay cả playbook idempotent vẫn có thể mô tả **một mục tiêu sai**: hội tụ về cấu hình không phù hợp vẫn là “hội tụ”, không phải thành công về nghiệp vụ.

### Drift sau khi chạy

Giả sử Ansible đã đặt `state: started` cho Nginx rồi một người khác dừng dịch vụ sau đó. `PLAY RECAP` của lượt chạy trước vẫn giữ `failed=0` và có thể `changed=0`, nhưng **trạng thái hiện tại** của máy đã đổi. Ansible thường chỉ phát hiện/sửa sai lệch trong lần chạy tiếp theo hoặc khi một hệ thống khác kích hoạt playbook.

Vì vậy, báo cáo recap là **ảnh chụp của thời điểm thực thi**, không phải một cam kết rằng trạng thái vẫn đúng mãi mãi. Trong môi trường production cần kết hợp giám sát liên tục và lịch chạy cấu hình phù hợp.

## 9. Check mode: kết quả dự kiến không phải kết quả áp dụng

Để xem trước thay đổi:

~~~bash
ansible-playbook -i inventory.ini nginx-verify.yml \
  --limit 'web01.example.internal' \
  --check --diff
~~~

`--check` yêu cầu các module hỗ trợ chế độ mô phỏng báo **thay đổi dự kiến** mà không thực hiện thao tác thay đổi bình thường; `--diff` hiển thị khác biệt nếu module hỗ trợ. Do đó, trong check mode, `changed=2` có thể nghĩa là **hai task dự đoán cần thay đổi**, chứ không phải hệ thống đã được cập nhật.

Không nên suy luận trực tiếp từ `PLAY RECAP` của check mode:

| Kết quả trong check mode | Cách hiểu thận trọng |
|---|---|
| `changed>0` | Có tác vụ dự đoán cần thay đổi; chưa có nghĩa đã áp dụng |
| `changed=0` | Những task có thể dự đoán báo không cần thay đổi; còn khả năng task bị bỏ qua hoặc không hỗ trợ check mode |
| `skipped>0` | Cần xác định task bị bỏ qua do điều kiện hay do giới hạn check mode |
| `failed>0` | Có lỗi kiểm tra hoặc giả lập; đôi khi phụ thuộc trạng thái chưa được tạo do check mode |
| `failed=0` | Chưa chứng minh run thật sẽ thành công hay endpoint vẫn đúng sau triển khai |

Ví dụ playbook có task tạo file và task kế tiếp đọc file đó. Trong check mode, task đầu có thể chỉ dự đoán tạo file mà không tạo thật, khiến task thứ hai báo lỗi hoặc bị skip. Đây không nhất thiết là một lỗi mà run thật sẽ gặp; ngược lại, check mode cũng không khám phá mọi lỗi phát sinh khi ghi thật.

Do đó, quy trình an toàn là **xem đúng host → syntax/check/diff có nhận thức về giới hạn → chạy thật → xác minh sau chạy → giám sát**. Không dùng kết quả check mode thay cho hậu kiểm production.

## 10. Những tình huống PLAY RECAP gây hiểu nhầm

| Tình huống | Recap có thể trông thế nào? | Kết luận đúng |
|---|---|---|
| Chạy lệnh `echo` qua `command` mà không đặt `changed_when` | `changed=1 failed=0` | Lệnh chạy và báo changed, chưa có cấu hình nào được xác nhận |
| Dùng `changed_when: false` cho lệnh ghi dữ liệu | `changed=0 failed=0` | Báo cáo bị làm sai lệch; dữ liệu vẫn có thể đã thay đổi |
| Bỏ qua lỗi cài package thiết yếu bằng `ignore_errors` | `failed=0 ignored>0` | Đợt chạy có lỗi bị bỏ qua; không được kết luận package đã cài |
| Task kiểm tra chỉ chạy khi `ansible_facts.os_family == 'Debian'` | `skipped>0 failed=0` trên host khác | Host đó có thể chưa được kiểm tra hoặc chưa được cấu hình |
| Playbook chọn nhầm nhóm staging thay vì production | Tất cả host được chọn đều `failed=0` | Thực thi thành công trên **sai phạm vi** |
| Service chạy nhưng ứng dụng trả lỗi 503 | `failed=0` nếu không có HTTP check | Cần kiểm tra hành vi ứng dụng, không chỉ trạng thái service |
| Chạy `--check` | `changed>0 failed=0` | Đây là dự đoán; thay đổi chưa được áp dụng |
| Bắt đầu task rollback trong `rescue` và rollback xong | `rescued>0`, có thể không còn failed chưa xử lý | Cần hậu kiểm trạng thái sau phục hồi |
| Host có `unreachable>0` | Các task chưa thể chạy tại host | Không được xem host đó đã được cấu hình hoặc kiểm tra |
| Chạy lần hai thấy `changed=0` nhưng cấu hình mong muốn sai | Recap “đẹp” | Hệ thống có thể hội tụ về trạng thái sai; cần tiêu chí chấp nhận độc lập |

Một điểm quan trọng khi trình bày báo cáo: thay vì ghi “triển khai thành công 100% vì failed=0”, nên ghi rõ **đã xử lý những host nào**, **đã kiểm tra những điều kiện nào**, **có ngoại lệ gì**, và **phần nào chưa được xác minh**.

## 11. Quy trình kiểm tra kết quả trước khi kết luận thành công

Khi vận hành một playbook có khả năng tác động đến nhiều máy, có thể thực hiện tuần tự:

1. **Xác định mục tiêu:** viết tiêu chí có thể kiểm chứng, ví dụ “Nginx chạy, khởi động cùng hệ thống, endpoint /health trả 200 và trạng thái JSON là ok”.
2. **Xác minh phạm vi:** dùng đúng inventory, nhóm và tham số `--limit`; chạy `ansible-playbook -i inventory.ini nginx-verify.yml --list-hosts` để thấy host của từng play.
3. **Kiểm tra trước thay đổi:** dùng `--syntax-check`, sau đó `--check --diff` khi các module hỗ trợ và đánh giá những task có thể bị bỏ qua.
4. **Chạy trên một tập nhỏ:** áp dụng thử một host/canary, xem lỗi ở từng task và kiểm tra sức khỏe ứng dụng.
5. **Chạy trên phạm vi đã duyệt:** dùng đúng inventory/commit/biến; tránh biến môi trường và đầu vào nhạy cảm không được kiểm soát.
6. **Đọc đầy đủ recap:** đối chiếu từng host được kỳ vọng với `ok`, `changed`, `failed`, `unreachable`, `skipped`, `rescued`, `ignored` và mã thoát.
7. **Hậu kiểm từng host và cả dịch vụ:** xác minh file, mode, package, service và endpoint theo tiêu chí; kiểm tra ngoài host qua load balancer nếu bài toán yêu cầu.
8. **Theo dõi sau triển khai:** xác định ngưỡng giám sát, xử lý drift, ghi nhận các host còn tồn đọng và kế hoạch khắc phục.

Khi có nhiều roles/collections, việc kiểm tra tiêu chí cuối cùng nên được đặt ở ranh giới yêu cầu hệ thống. Không nên chỉ tin rằng mỗi role báo `ok` là toàn bộ dịch vụ ghép từ các role đã hoạt động đúng.

### Ví dụ câu lệnh kiểm tra theo đợt

~~~bash
# 1. Kiểm tra cú pháp
ansible-playbook -i inventory.ini nginx-verify.yml --syntax-check

# 2. Xác nhận host thực sự thuộc đợt chạy
ansible-playbook -i inventory.ini nginx-verify.yml \
  --limit 'web01.example.internal' --list-hosts

# 3. Xem thay đổi dự kiến (nếu module hỗ trợ)
ansible-playbook -i inventory.ini nginx-verify.yml \
  --limit 'web01.example.internal' --check --diff

# 4. Áp dụng và thực thi cả bước hậu kiểm
ansible-playbook -i inventory.ini nginx-verify.yml \
  --limit 'web01.example.internal'
~~~

Lưu ý các lệnh trên dùng inventory/host minh họa. Bước `uri` yêu cầu một endpoint đang hoạt động với hành vi đúng như đã mô tả; bản thân bước kiểm tra cũng có thể thất bại nếu endpoint không tồn tại, dù dịch vụ đã start. Khi xác định tiêu chí hậu kiểm, cần thống nhất chúng với hợp đồng của ứng dụng.

## 12. Tự đánh giá: đọc recap và đưa ra quyết định

### Tình huống A — Task có thay đổi và không lỗi

~~~text
web01 : ok=7 changed=3 unreachable=0 failed=0 skipped=0 rescued=0 ignored=0
~~~

**Câu hỏi:** Đã có thể kết luận dịch vụ sẵn sàng phục vụ người dùng cuối chưa?

**Gợi ý:** Chưa. Chỉ biết Ansible ghi nhận các task hoàn thành trên host và có ba kết quả báo thay đổi. Cần kiểm tra tiêu chí sẵn sàng tương ứng và đường truy cập thật của người dùng.

### Tình huống B — Không có thay đổi

~~~text
web02 : ok=7 changed=0 unreachable=0 failed=0 skipped=0 rescued=0 ignored=0
~~~

**Câu hỏi:** Vì sao đây là dấu hiệu tốt đối với một playbook cấu hình idempotent, nhưng chưa đủ bằng chứng?

**Gợi ý:** Có thể mọi tài nguyên đã ở trạng thái được khai báo. Tuy nhiên, các task có thể chỉ đọc, dùng `changed_when` sai, bị áp dụng lên host sai hoặc khai báo một trạng thái sai với yêu cầu thực.

### Tình huống C — Một lỗi bị bỏ qua

~~~text
web03 : ok=6 changed=1 unreachable=0 failed=0 skipped=0 rescued=0 ignored=1
~~~

**Câu hỏi:** Có thể gộp host này vào nhóm “không có lỗi” chỉ vì `failed=0` không?

**Gợi ý:** Không. Cần tìm task đã bị bỏ qua, lý do dùng `ignore_errors` và tác động đến mục tiêu cuối. Nếu lỗi nằm ở bước cài package thiết yếu, cần coi là chưa đạt và xử lý.

### Tình huống D — Một host không kết nối được

~~~text
web04 : ok=0 changed=0 unreachable=1 failed=0 skipped=0 rescued=0 ignored=0
~~~

**Câu hỏi:** Host đã được xác minh cấu hình chưa?

**Gợi ý:** Chưa. Cần kiểm tra host key, DNS/IP, SSH user, quyền truy cập/cổng và kết nối. Không coi `failed=0` là thành công khi `unreachable>0`.

### Tình huống E — Chạy trong check mode

~~~text
web05 : ok=6 changed=2 unreachable=0 failed=0 skipped=1 rescued=0 ignored=0
~~~

**Câu hỏi:** Nếu có `--check` trong lệnh chạy, “changed=2” có nghĩa gì?

**Gợi ý:** Có thể là hai thay đổi được **dự đoán** bởi module hỗ trợ check mode; chưa thể kết luận đã có hai thay đổi thực tế. Cần làm rõ task nào bị skipped, chạy thật trong quy trình được duyệt và kiểm tra trạng thái sau đó.

### Câu hỏi tổng hợp

1. `ok=5` và `changed=2` có nghĩa là có bảy task thành công trên host không? Vì sao?
2. Một playbook có `failed=0` nhưng `rescued=1`: nên tìm thông tin gì trước khi báo thành công?
3. Viết hai ví dụ về điều kiện chấp nhận mà `PLAY RECAP` không trực tiếp chứng minh được.
4. Khi chạy lại playbook cùng cấu hình, `changed=0` hỗ trợ nhận định gì về idempotence? Điều kiện nào làm nhận định đó không còn đáng tin?
5. Tại sao cần dùng `--list-hosts` trước khi kết luận mọi máy production đã được xử lý?

**Gợi ý trả lời ngắn:** (1) Không; kết quả changed thường đã được tính trong ok. (2) Task lỗi ban đầu, hành động phục hồi, kết quả hậu kiểm. (3) Ví dụ endpoint trả 200 với JSON đúng schema và người dùng truy cập được qua load balancer. (4) Hỗ trợ nhận định playbook đã hội tụ với trạng thái khai báo; vô hiệu nếu task bị skip, che changed hoặc trạng thái khai báo sai. (5) Recap chỉ nói về các host đã tham gia lượt chạy, không tự chứng minh danh sách đó trùng tập production mong muốn.

**Điểm nhớ để vận hành:** `PLAY RECAP` trả lời “Ansible đã ghi nhận điều gì trong lần chạy này?”. Để trả lời “Hệ thống đã đúng trạng thái mong muốn chưa?”, phải kết hợp tập host được chọn, ý nghĩa các task, xử lý ngoại lệ, hậu kiểm và tiêu chí nghiệp vụ cụ thể.
