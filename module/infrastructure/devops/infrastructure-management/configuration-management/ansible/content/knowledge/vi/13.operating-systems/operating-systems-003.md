# Điều khiển dịch vụ bằng service hoặc systemd_service

Dịch vụ nền là thành phần quan trọng của hạ tầng Linux: web server phải chạy để nhận yêu cầu, database phải sẵn sàng để ứng dụng truy cập, còn agent giám sát phải khởi động cùng hệ thống để gửi dữ liệu. Khi quản lý các máy bằng Ansible, bạn có thể điều khiển những dịch vụ này bằng hai module tích hợp: **`ansible.builtin.service`** và **`ansible.builtin.systemd_service`**.

Hai module có mục đích gần nhau nhưng mức độ chuyên biệt khác nhau:

- **`ansible.builtin.service`** cung cấp giao diện chung để quản lý dịch vụ trên nhiều hệ thống init/service manager khác nhau. Đây thường là lựa chọn phù hợp khi playbook cần chạy trên nhiều bản phân phối hoặc không phụ thuộc riêng vào systemd.
- **`ansible.builtin.systemd_service`** làm việc trực tiếp với systemd và cung cấp các thao tác đặc thù như nạp lại cấu hình unit, mask/unmask unit hoặc chọn scope.

Bài này thuộc chương **Hệ điều hành** của module tự động hóa cấu hình hạ tầng bằng Ansible. Bạn sẽ hiểu trạng thái dịch vụ và trạng thái tự khởi động, viết task idempotent, phối hợp service với handler khi file cấu hình thay đổi, chọn đúng module, kiểm tra quyền và xử lý lỗi trong quá trình vận hành nhiều máy.

## 1. Dịch vụ Linux và vai trò của service manager

Một dịch vụ (service) thường là tiến trình chạy nền để cung cấp chức năng, ví dụ `nginx`, `sshd`, `cron` hoặc `postgresql`. Hệ điều hành cần một cơ chế quản lý vòng đời của các dịch vụ: khởi động, dừng, giám sát, khởi động lại sau lỗi và tự chạy khi máy khởi động.

Trên nhiều bản phân phối Linux hiện nay, **systemd** là service manager. Các unit file mô tả dịch vụ và quan hệ phụ thuộc, thường nằm trong những thư mục như `/etc/systemd/system` hoặc thư mục unit do gói hệ thống cài đặt. Lệnh `systemctl` là giao diện quản trị tương ứng.

Một số hệ thống hoặc môi trường tối giản có thể dùng SysVinit, OpenRC hoặc cơ chế khác. Module `ansible.builtin.service` nhằm cung cấp cách điều khiển thống nhất hơn; module `ansible.builtin.systemd_service` dùng API/CLI của systemd và do đó yêu cầu managed node có systemd phù hợp.

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Service manager | Thành phần quản lý vòng đời dịch vụ | systemd |
| Service/unit | Đối tượng dịch vụ được quản lý | `nginx.service`, `sshd.service` |
| Running state | Dịch vụ hiện đang chạy hay dừng | `active`, `inactive` |
| Boot enablement | Dịch vụ có được cấu hình để tự chạy khi boot không | `enabled`, `disabled` |
| Masked unit | Unit bị chặn khởi động qua cơ chế systemd | `masked` |
| Daemon reload | Yêu cầu systemd đọc lại unit definitions | `systemctl daemon-reload` |
| Restart | Dừng và khởi động lại dịch vụ | `systemctl restart nginx` |
| Reload | Yêu cầu dịch vụ đọc lại cấu hình theo khả năng hỗ trợ | `systemctl reload nginx` |

Cần phân biệt **dịch vụ đang chạy** và **dịch vụ được bật khi khởi động**. Một dịch vụ có thể đang chạy nhưng bị disable, hoặc đã enable nhưng hiện đang dừng. Hai trạng thái này được điều khiển bằng hai tham số riêng của Ansible.

## 2. Chọn service hay systemd_service

### 2.1. ansible.builtin.service: giao diện chung

Dùng module `ansible.builtin.service` khi muốn viết playbook ít phụ thuộc service manager cụ thể:

```yaml
- name: Dam bao web server dang chay va tu khoi dong
  ansible.builtin.service:
    name: nginx
    state: started
    enabled: true
  become: true
```

Module này có thể làm việc với nhiều service manager thông qua cơ chế phù hợp trên host. Các tham số phổ biến:

- `name`: tên dịch vụ cần quản lý.
- `state`: trạng thái cần đạt, ví dụ `started`, `stopped`, `restarted`, `reloaded`.
- `enabled`: có bật dịch vụ tự khởi động khi boot hay không.

`service` là lựa chọn tốt khi cùng một role phải hỗ trợ các hệ điều hành có service manager khác nhau và chỉ cần các thao tác vòng đời cơ bản. Tuy nhiên, giao diện chung không bao gồm mọi khả năng riêng của systemd.

### 2.2. ansible.builtin.systemd_service: điều khiển systemd cụ thể

Khi biết managed node dùng systemd và cần các tính năng riêng, dùng:

```yaml
- name: Dam bao nginx chay tren systemd
  ansible.builtin.systemd_service:
    name: nginx.service
    state: started
    enabled: true
  become: true
```

FQCN chính xác là **`ansible.builtin.systemd_service`**. Trong tài liệu Ansible cũ có thể gặp tên module `systemd`; hãy ưu tiên tên đầy đủ theo phiên bản `ansible-core` đang sử dụng và kiểm tra bằng `ansible-doc`.

Module này hỗ trợ thêm các tham số như:

- `daemon_reload`: yêu cầu systemd đọc lại unit files.
- `daemon_reexec`: yêu cầu systemd manager thực thi lại chính nó trong trường hợp cần thiết.
- `masked`: mask hoặc unmask unit.
- `scope`: chọn `system`, `user` hoặc `global` theo phạm vi unit và ngữ cảnh quyền.
- `no_block`: gửi yêu cầu mà không chờ thao tác dịch vụ hoàn tất trong một số trường hợp hỗ trợ.

Không dùng tham số đặc thù systemd với module `service` chỉ vì tên tham số có vẻ hợp lý. Nếu task cần `daemon_reload`, `masked` hoặc quản lý scope systemd, chọn `systemd_service`.

### 2.3. Bảng quyết định

| Nhu cầu | Lựa chọn phù hợp |
| --- | --- |
| Khởi động/dừng dịch vụ với cú pháp chung trên nhiều hệ thống | `ansible.builtin.service` |
| Đảm bảo dịch vụ chạy và enabled trên Linux dùng systemd | Cả hai module đều có thể phù hợp; chọn theo phạm vi tương thích của role |
| Nạp lại unit definitions sau khi thay đổi unit file | `ansible.builtin.systemd_service` với `daemon_reload: true` |
| Mask/unmask một unit | `ansible.builtin.systemd_service` |
| Quản lý systemd user scope | `ansible.builtin.systemd_service` với `scope: user` và môi trường người dùng phù hợp |
| Cùng một role hỗ trợ Linux systemd và hệ thống init khác | Thường ưu tiên `service`, kết hợp biến/điều kiện nếu có khác biệt nền tảng |

Bạn có thể tìm service manager qua facts:

```yaml
- name: Hien thi service manager
  ansible.builtin.debug:
    var: ansible_facts['service_mgr']
```

Task này cần facts đã được thu thập, ví dụ `gather_facts: true`. `ansible_facts['service_mgr']` thường trả về tên manager như `systemd` trên những hệ thống được nhận diện. Đừng giả định mọi managed node đều dùng systemd chỉ vì control node đang dùng systemd.

## 3. Điều khiển trạng thái bằng state

Tham số `state` mô tả trạng thái mong muốn của dịch vụ.

| State | Ý nghĩa | Tình huống dùng |
| --- | --- | --- |
| `started` | Dịch vụ phải ở trạng thái chạy | Đảm bảo web server sẵn sàng |
| `stopped` | Dịch vụ phải dừng | Dừng dịch vụ đã ngừng sử dụng |
| `restarted` | Thực hiện thao tác restart | Buộc dịch vụ dừng rồi khởi động lại |
| `reloaded` | Yêu cầu dịch vụ nạp lại cấu hình nếu được hỗ trợ | Áp dụng cấu hình mới mà không cần restart toàn bộ |

### 3.1. started và stopped có tính idempotent

Ví dụ:

```yaml
- name: Dam bao nginx dang chay
  ansible.builtin.service:
    name: nginx
    state: started
```

Nếu nginx đang dừng, module sẽ khởi động dịch vụ. Nếu nginx đã chạy, module thường không cần thay đổi trạng thái và task có thể báo `changed: false`.

Tương tự:

```yaml
- name: Dam bao dich vu cu da dung
  ansible.builtin.service:
    name: legacy-agent
    state: stopped
```

Nếu dịch vụ đã dừng thì không cần dừng lại lần nữa. Đây là ví dụ về **idempotence**: playbook mô tả trạng thái cuối cần đạt thay vì chỉ phát lệnh thủ công.

### 3.2. restarted và reloaded khác nhau

`restarted` yêu cầu restart dịch vụ mỗi khi task thực thi. Nếu đặt trực tiếp trong một play chạy thường xuyên, dịch vụ có thể bị restart ở mọi lần chạy dù cấu hình không thay đổi.

`reloaded` yêu cầu dịch vụ nạp lại cấu hình theo khả năng của service manager/dịch vụ. Nó không đồng nghĩa mọi tiến trình được restart; một dịch vụ có thể không hỗ trợ reload hoặc có hành vi riêng.

Trong cấu hình hạ tầng, nên dùng **handler** để chỉ reload/restart khi file cấu hình thực sự thay đổi, thay vì đặt task `restarted` ở mỗi lần chạy.

### 3.3. Không nhầm trạng thái dịch vụ với trạng thái enablement

```yaml
- name: Dung service nhung van cho phep tu khoi dong
  ansible.builtin.service:
    name: nginx
    state: stopped
    enabled: true
  become: true
```

Đây là trạng thái có thể xảy ra: nginx hiện dừng, nhưng vẫn được cấu hình để tự khởi động ở lần boot sau. Nếu mục tiêu là xóa khỏi cấu hình khởi động, cần `enabled: false` riêng:

```yaml
- name: Dung va vo hieu hoa nginx khi khong con su dung
  ansible.builtin.service:
    name: nginx
    state: stopped
    enabled: false
  become: true
```

Không suy ra `state: stopped` sẽ tự đặt `enabled: false`; hãy khai báo cả hai theo yêu cầu vận hành.

## 4. Bật và tắt tự khởi động bằng enabled

Tham số `enabled` quản lý cấu hình để dịch vụ được khởi động tự động khi hệ điều hành boot.

```yaml
- name: Bat tu khoi dong cho sshd
  ansible.builtin.service:
    name: sshd
    enabled: true
  become: true
```

```yaml
- name: Khong tu khoi dong dich vu demo
  ansible.builtin.service:
    name: demo-agent
    enabled: false
  become: true
```

Không cần đưa `state` vào task nếu chỉ muốn điều chỉnh enablement; tuy nhiên, hãy cân nhắc liệu trạng thái đang chạy có cần được đảm bảo đồng thời không. Nếu muốn dịch vụ vừa chạy vừa tự khởi động:

```yaml
- name: Chay va enable cron
  ansible.builtin.service:
    name: cron
    state: started
    enabled: true
  become: true
```

Tên dịch vụ có thể khác giữa bản phân phối, ví dụ `cron` và `crond`, hoặc `ssh` và `sshd`. Kiểm tra tên unit thật trên từng OS, không mặc định một tên service áp dụng cho mọi nền tảng.

## 5. Tính năng riêng của systemd_service

### 5.1. daemon_reload: nạp lại unit definitions

Khi bạn thay đổi hoặc cài đặt một file unit systemd, systemd manager cần được yêu cầu đọc lại các định nghĩa unit. Đây là mục đích của:

```yaml
- name: Nạp lại unit definitions của systemd
  ansible.builtin.systemd_service:
    daemon_reload: true
  become: true
```

`daemon_reload: true` tương ứng với thao tác `systemctl daemon-reload`. Nó **không đồng nghĩa** reload cấu hình ứng dụng bên trong dịch vụ và cũng không tự restart dịch vụ đang chạy.

Quy trình thường là:

1. Cài hoặc thay đổi unit file.
2. Gọi `daemon_reload: true` để systemd đọc lại định nghĩa.
3. Dùng `state: started`, `restarted` hoặc thao tác khác nếu cần thay đổi vòng đời service.

Ví dụ:

```yaml
- name: Cai unit file cho demo-worker
  ansible.builtin.copy:
    src: files/demo-worker.service
    dest: /etc/systemd/system/demo-worker.service
    owner: root
    group: root
    mode: "0644"
  notify: Reload systemd and restart demo-worker
  become: true

handlers:
  - name: Reload systemd and restart demo-worker
    ansible.builtin.systemd_service:
      name: demo-worker.service
      daemon_reload: true
      state: restarted
    become: true
```

Trong ví dụ này, handler chỉ được kích hoạt khi task `copy` báo changed. Khi chạy handler, `daemon_reload` yêu cầu systemd đọc unit mới trước thao tác restart.

### 5.2. daemon_reexec không phải lựa chọn mặc định

`daemon_reexec: true` yêu cầu systemd manager thực thi lại chính nó. Đây là thao tác chuyên biệt, không nên dùng thay cho `daemon_reload` khi bạn chỉ sửa unit file. Hãy tham khảo tài liệu module/systemd và quy trình vận hành của bản phân phối trước khi dùng; thao tác không cần thiết có thể gây gián đoạn hoặc khó chẩn đoán.

### 5.3. Mask và unmask unit

Mask một unit ngăn systemd khởi động nó thông qua liên kết unit bị trỏ tới `/dev/null` trong cơ chế systemd.

```yaml
- name: Chan service maintenance-tool khoi dong
  ansible.builtin.systemd_service:
    name: maintenance-tool.service
    masked: true
    state: stopped
  become: true
```

Bỏ mask:

```yaml
- name: Cho phep maintenance-tool khoi dong lai
  ansible.builtin.systemd_service:
    name: maintenance-tool.service
    masked: false
  become: true
```

`masked: true` mạnh hơn `enabled: false`: disable chỉ bỏ cấu hình tự khởi động, còn mask chặn cả các yêu cầu khởi động thông thường. Chỉ mask khi chính sách hệ thống yêu cầu; có thể làm hỏng dịch vụ khác nếu unit đang được dùng làm dependency.

### 5.4. Scope system, user và global

`systemd_service` hỗ trợ phạm vi unit:

- `system`: unit cấp hệ thống, thường là lựa chọn mặc định; việc quản trị thường cần quyền root.
- `user`: unit của user manager; tiến trình Ansible cần môi trường user session phù hợp, thường liên quan `XDG_RUNTIME_DIR` và user bus.
- `global`: thao tác enable/disable ở phạm vi user manager toàn cục theo hỗ trợ của systemd.

Ví dụ minh họa cho user service:

```yaml
- name: Dam bao service user cua deploy dang chay
  ansible.builtin.systemd_service:
    name: sync-agent.service
    scope: user
    state: started
  become: false
  environment:
    XDG_RUNTIME_DIR: "/run/user/1001"
```

Ví dụ này chỉ đúng khi user manager của tài khoản tương ứng đã tồn tại và có môi trường bus phù hợp. Chỉ đặt `XDG_RUNTIME_DIR` không đảm bảo user manager đã sẵn sàng; phải kiểm tra cấu hình session và quyền của người dùng. Không chuyển ví dụ user scope sang production nếu chưa hiểu vòng đời user manager.

### 5.5. no_block và trạng thái bất đồng bộ

`no_block: true` yêu cầu gửi lệnh quản lý unit mà không chờ job hoàn tất trong một số trường hợp. Task có thể kết thúc trước khi dịch vụ thực sự đạt trạng thái cuối. Nếu task tiếp theo phụ thuộc dịch vụ đã sẵn sàng, bạn phải có bước kiểm tra/đợi phù hợp, thay vì giả định lệnh gửi đi đồng nghĩa dịch vụ đã chạy.

Không dùng `no_block` để che lỗi khởi động; log và trạng thái unit vẫn cần được kiểm tra.

## 6. Phối hợp copy/template với handler

Mô hình phổ biến trong Ansible là **đưa cấu hình về trạng thái mong muốn**, sau đó chỉ reload/restart dịch vụ khi cấu hình thực sự thay đổi.

```yaml
---
- name: Cau hinh nginx tren may web
  hosts: web
  become: true

  tasks:
    - name: Tao file cau hinh nginx
      ansible.builtin.template:
        src: templates/nginx.conf.j2
        dest: /etc/nginx/nginx.conf
        owner: root
        group: root
        mode: "0644"
        validate: "nginx -t -c %s"
      notify: Validate and reload nginx

    - name: Dam bao nginx dang chay va enabled
      ansible.builtin.service:
        name: nginx
        state: started
        enabled: true

  handlers:
    - name: Validate and reload nginx
      ansible.builtin.service:
        name: nginx
        state: reloaded
```

Giải thích:

- `template` render Jinja2 ở control node rồi đưa file cấu hình lên managed node.
- `validate` chạy lệnh kiểm tra cú pháp theo cơ chế module trước khi thay thế file đích (đối số `%s` đại diện file tạm).
- `notify` thông báo handler khi task thay đổi.
- Handler được thực thi ở giai đoạn handler của play (trừ khi dùng `meta: flush_handlers`), và chỉ chạy khi được notify.
- Task service bảo đảm dịch vụ chạy và được bật khi boot, kể cả khi không có thay đổi trong file cấu hình.

Ở đây sử dụng `state: reloaded` vì giả sử nginx hỗ trợ reload cấu hình. Nếu thay đổi yêu cầu restart toàn bộ tiến trình hoặc ứng dụng không hỗ trợ reload, chọn `restarted` theo yêu cầu. Không nên restart chỉ vì thói quen; restart có thể gây gián đoạn.

### 6.1. Handler có thể bị bỏ qua khi task sau lỗi

Mặc định, nếu một task báo lỗi trên host sau khi đã notify handler nhưng trước khi handlers chạy, handler đã được notify có thể không được thực thi trên host đó. Điều này có nghĩa file đã được thay đổi nhưng service chưa được reload.

Với một quy trình cần đảm bảo handler chạy ngay sau nhóm task, có thể cân nhắc `meta: flush_handlers`, nhưng chỉ dùng khi bạn hiểu thứ tự và tác động:

```yaml
- name: Chay handler da notify ngay luc nay
  ansible.builtin.meta: flush_handlers
```

Không thêm `flush_handlers` tùy tiện vào mọi play; nó làm thay đổi thời điểm áp dụng cấu hình và cần được kiểm thử.

## 7. Quyền quản trị và kiểm tra trạng thái trên hệ thống

Điều khiển system service thường cần quyền quản trị. Trong playbook, `become: true` yêu cầu Ansible nâng quyền cho task:

```yaml
- name: Quan ly dich vu voi quyen quan tri
  ansible.builtin.systemd_service:
    name: nginx
    state: started
    enabled: true
  become: true
```

Tài khoản SSH cần được cấp quyền sudo phù hợp. Nếu sudo yêu cầu mật khẩu, có thể chạy với `--ask-become-pass` (`-K`) theo chính sách của tổ chức. Không đưa mật khẩu sudo vào playbook, inventory hoặc dòng lệnh dưới dạng văn bản thuần.

Các lệnh chỉ đọc hữu ích trên managed node:

```bash
systemctl status nginx
systemctl is-active nginx
systemctl is-enabled nginx
systemctl cat nginx
systemctl list-unit-files --type=service
journalctl -u nginx --no-pager -n 50
```

Chúng giúp phân biệt:

- Dịch vụ có đang chạy không (`is-active`).
- Dịch vụ có được enable khi boot không (`is-enabled`).
- Unit definition thực tế được lấy từ đâu (`cat`).
- Log gần đây có lỗi khởi động hay không (`journalctl`).

Trên các hệ thống không dùng systemd, `systemctl` không khả dụng; khi đó kiểm tra bằng công cụ tương ứng hoặc dùng module `service` phù hợp.

### 7.1. Service manager có thể khác nhau giữa các host

Khi role hỗ trợ nhiều hệ điều hành, hãy dùng facts và biến theo nền tảng để chọn module hoặc tên dịch vụ phù hợp. Ví dụ:

```yaml
- name: Hien thi he dieu hanh va service manager
  ansible.builtin.debug:
    msg:
      distribution: "{{ ansible_facts['distribution'] }}"
      service_manager: "{{ ansible_facts['service_mgr'] | default('unknown') }}"
  when: ansible_facts is defined
```

Đừng viết task systemd cho mọi host chỉ vì một vài host dùng systemd. Nếu có hệ thống không tương thích, cần tách task bằng điều kiện hoặc thiết kế role theo khả năng nền tảng.

## 8. Kiểm tra thay đổi bằng check mode và đọc kết quả

Cả `ansible.builtin.service` và `ansible.builtin.systemd_service` hỗ trợ check mode theo tài liệu module; tuy nhiên kết quả mô phỏng vẫn phụ thuộc trạng thái hiện tại, nền tảng và thao tác cụ thể.

Ví dụ:

```bash
ansible-playbook -i inventory.ini service.yml \
  --limit web01 --check --diff
```

Khi đọc kết quả, chú ý:

| Kết quả | Ý nghĩa |
| --- | --- |
| `ok`, `changed: false` | Trạng thái đã đúng hoặc task không cần thay đổi |
| `changed: true` ở check mode | Ansible dự đoán cần thay đổi theo khả năng mô phỏng của module |
| `failed: true` | Module không đạt yêu cầu, xem `msg` và điều kiện hệ thống |
| `UNREACHABLE` | Ansible không kết nối được host; chưa thể kết luận dịch vụ sai trạng thái |

`--check` không thể chứng minh một service chắc chắn khởi động thành công, vì mô phỏng không thực sự khởi động nó. `--diff` thường hữu ích hơn với file template/copy; module service không nhất thiết cung cấp nội dung diff.

Quy trình an toàn:

1. Kiểm tra inventory và host pattern.
2. Xác minh service name/unit đúng với bản phân phối.
3. Chạy `--syntax-check` và `--list-hosts`.
4. Chạy check mode trên một host hoặc VM lab.
5. Xem xét tác động: start/stop/restart, enable/disable, mask và dependency.
6. Triển khai thật trên phạm vi nhỏ; kiểm tra lại `systemctl is-active`, `is-enabled` và log.
7. Mở rộng sang nhóm còn lại khi trạng thái đã được xác nhận.

## 9. Bài thực hành: quản lý một service systemd trong lab

Bài lab này cần một **VM Linux thử nghiệm chạy systemd** và tài khoản được phép sudo. Hãy dùng dịch vụ có sẵn, ít ảnh hưởng như `cron` hoặc một dịch vụ demo đã chuẩn bị. Tên service khác nhau theo bản phân phối; ví dụ Ubuntu thường dùng `cron`, một số hệ thống khác dùng `crond`.

Không thực hiện bài lab trên máy production hoặc dịch vụ trọng yếu nếu chưa được phép.

### 9.1. Inventory

```ini
[lab]
lab01 ansible_host=192.0.2.31 ansible_user=deploy ansible_become=true
```

Địa chỉ `192.0.2.31` chỉ là ví dụ dành cho tài liệu. Hãy thay bằng địa chỉ VM của bạn, cấu hình SSH key và quyền sudo hợp lệ.

### 9.2. Playbook service.yml

Ví dụ cho host Ubuntu dùng dịch vụ `cron`:

```yaml
---
- name: Dam bao cron chay va tu khoi dong
  hosts: lab
  gather_facts: true
  become: true

  tasks:
    - name: Xem service manager
      ansible.builtin.debug:
        var: ansible_facts['service_mgr']

    - name: Dam bao cron dang chay va enabled
      ansible.builtin.service:
        name: cron
        state: started
        enabled: true

    - name: Thu thap trang thai sau khi quan ly
      ansible.builtin.command:
        argv:
          - systemctl
          - is-active
          - cron
      register: cron_active
      changed_when: false
      when: ansible_facts['service_mgr'] == 'systemd'

    - name: Xac nhan cron dang active
      ansible.builtin.assert:
        that:
          - cron_active.rc == 0
      when: ansible_facts['service_mgr'] == 'systemd'
```

Task `command` chỉ dùng để đọc trạng thái sau khi module quản lý service. `changed_when: false` nói rõ tác vụ kiểm tra không chủ đích thay đổi trạng thái. Nếu dùng bản phân phối có tên dịch vụ là `crond`, thay tên service cho phù hợp.

### 9.3. Kiểm tra trước và thực thi

```bash
ansible-inventory -i inventory.ini --graph
ansible-playbook -i inventory.ini service.yml --syntax-check
ansible-playbook -i inventory.ini service.yml --list-hosts
ansible-playbook -i inventory.ini service.yml --limit lab01 --check
```

Sau khi kiểm tra host và tác động, chạy thật trong VM lab:

```bash
ansible-playbook -i inventory.ini service.yml --limit lab01
```

Kết quả mong đợi là service ở trạng thái active và được cấu hình enabled. Task `assert` phải thành công nếu `systemctl is-active cron` trả mã thoát 0.

### 9.4. Quan sát tính idempotent

Chạy lại:

```bash
ansible-playbook -i inventory.ini service.yml --limit lab01
```

Nếu dịch vụ vẫn chạy và enabled, task `service` thường báo `changed: false`. Điều này cho thấy module quản lý trạng thái mong muốn, thay vì restart vô điều kiện.

Nếu muốn thử module systemd chuyên biệt, thay task service bằng:

```yaml
- name: Dam bao cron chay bang systemd_service
  ansible.builtin.systemd_service:
    name: cron.service
    state: started
    enabled: true
```

Chỉ dùng biến thể này khi host thực sự chạy systemd và tên unit chính xác. Không chạy song song cả hai task chỉ để quản lý cùng một service nếu không có mục đích khác biệt.

## 10. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Kiểm tra / hướng xử lý |
| --- | --- | --- |
| `Could not find the requested service` | Sai tên service, package chưa cài, unit chưa tồn tại | Kiểm tra `systemctl list-unit-files`, tên `cron`/`crond`, package và unit |
| `System has not been booted with systemd` | Host/container không dùng systemd làm PID 1 hoặc môi trường không hỗ trợ systemd | Kiểm tra service manager; dùng module/phương án phù hợp với môi trường |
| `Failed to connect to bus` | systemd user/system bus không khả dụng, sai scope hoặc session | Xem bus, `XDG_RUNTIME_DIR`, quyền và ngữ cảnh user manager |
| `Permission denied` khi start/stop | Thiếu quyền quản trị | Dùng `become: true` nếu được cấp; kiểm tra sudo policy |
| Unit file thay đổi nhưng systemd không nhận | Chưa gọi daemon reload hoặc file đặt sai nơi | Dùng `ansible.builtin.systemd_service: daemon_reload: true`, kiểm tra unit path |
| Service active nhưng không tự chạy khi boot | `enabled` chưa được đặt hoặc unit có chính sách riêng | Quản lý `enabled: true`; kiểm tra `systemctl is-enabled` |
| Service enabled nhưng không chạy | Enablement không đồng nghĩa running state | Đặt cả `state: started` và `enabled: true`; đọc journal |
| `reloaded` thất bại | Service không hỗ trợ reload hoặc unit không tương thích | Kiểm tra tài liệu dịch vụ; dùng restart nếu yêu cầu nghiệp vụ cho phép |
| Task báo changed ở mọi lần chạy | Dùng `state: restarted` hoặc task có chủ ý restart mỗi lần | Chuyển sang `started` để đảm bảo running; dùng handler cho reload/restart theo thay đổi |
| Handler không chạy dù cấu hình đổi | Task sau lỗi trên host trước thời điểm handler chạy | Kiểm tra output notify/failure; cân nhắc `flush_handlers` theo luồng |
| Service name khác giữa OS | Quy tắc đặt tên gói/unit khác nền tảng | Dùng facts và biến theo distribution hoặc group vars |
| `--check` đạt nhưng service thật không lên | Check mode không thực sự khởi động tiến trình | Thử trong lab, chạy thật có kiểm soát và kiểm tra active/log |
| Mask khiến dịch vụ không thể start | Unit đang bị mask | Kiểm tra `systemctl is-enabled`/unit state; unmask theo chính sách trước khi start |

### 10.1. Quy trình chẩn đoán có thứ tự

```text
Ansible chọn đúng managed host?
           |
           v
Host dùng service manager nào?
           |
           v
Service/unit có tồn tại và đúng tên?
           |
           v
Tài khoản có quyền cần thiết?
           |
           v
State và enabled đã được khai báo đúng?
           |
           v
Systemd có cần daemon_reload / unmask?
           |
           v
Đọc systemctl status và journalctl
```

Khi service không khởi động, đừng lặp đi lặp lại task restart mà chưa đọc log. Một service có thể không lên do cấu hình sai, port đã được tiến trình khác dùng, dependency thiếu, permission hoặc file môi trường không tồn tại.

## 11. Quy ước thiết kế cho roles và nhiều hệ điều hành

Trong role quản lý dịch vụ, nên tách **tên dịch vụ**, **trạng thái mong muốn** và **cơ chế điều khiển** thành biến có ngữ nghĩa:

```yaml
# Vi du defaults/main.yml
---
app_service_name: nginx
app_service_state: started
app_service_enabled: true
app_service_action: service
```

Trong task:

```yaml
- name: Quan ly dich vu ung dung
  ansible.builtin.service:
    name: "{{ app_service_name }}"
    state: "{{ app_service_state }}"
    enabled: "{{ app_service_enabled }}"
  become: true
```

Nếu role cần tính năng systemd riêng, có thể tổ chức nhánh task theo biến hoặc facts:

```yaml
- name: Nap lai unit definitions neu can
  ansible.builtin.systemd_service:
    daemon_reload: true
  when:
    - ansible_facts['service_mgr'] == 'systemd'
    - app_unit_changed | default(false) | bool
  become: true
```

`app_unit_changed` có thể là kết quả đã được thiết kế từ một task copy/template; không tự mặc định biến này tồn tại. Trong một role tốt, biến cần thiết phải có default hoặc được kiểm tra trước khi dùng.

Một số quy ước hữu ích:

- Không hardcode `nginx` nếu role dự kiến hỗ trợ nhiều hệ điều hành có tên service khác.
- Không restart dịch vụ ở mọi lần chạy; dùng `started` để đảm bảo trạng thái và handler để phản ứng khi cấu hình thay đổi.
- Chỉ dùng `systemd_service` khi cần khả năng systemd hoặc khi phạm vi triển khai đảm bảo systemd.
- Tách system service và user service; không dùng scope `user` mà không đảm bảo user manager đang tồn tại.
- Kiểm tra service manager và tên unit trên mọi nhóm OS được hỗ trợ.
- Thu thập trạng thái sau khi thay đổi, đọc log khi lỗi và giới hạn triển khai theo inventory/serial hoặc `--limit` phù hợp.

## 12. Bài tập tự kiểm tra

**Câu 1.** `state: started` và `enabled: true` có cùng ý nghĩa không?

**Đáp án:** Không. `started` đảm bảo dịch vụ đang chạy hiện tại; `enabled` cấu hình tự khởi động khi boot. Có thể cần cả hai.

**Câu 2.** Bạn vừa thay file `/etc/systemd/system/demo.service`. Thao tác nào yêu cầu systemd đọc lại unit definitions?

**Đáp án:** Dùng `ansible.builtin.systemd_service` với `daemon_reload: true`. Sau đó quyết định có cần start/restart dịch vụ hay không.

**Câu 3.** Khi role chạy trên cả Linux dùng systemd và hệ thống init khác, module nào thường phù hợp hơn cho thao tác start/stop cơ bản?

**Đáp án:** `ansible.builtin.service`, vì cung cấp giao diện chung. Nếu cần tính năng systemd riêng thì phải tách theo nền tảng hoặc dùng module systemd chuyên biệt trên host tương thích.

**Câu 4.** Tại sao tránh đặt `state: restarted` trong task luôn chạy?

**Đáp án:** Vì nó yêu cầu restart mỗi lần task thực thi, có thể gây gián đoạn và làm mất lợi ích idempotence. Hãy dùng `state: started` cho trạng thái mong muốn và handler khi cấu hình đổi.

**Câu 5.** Nếu service báo active nhưng sau reboot không tự chạy, cần kiểm tra tham số nào?

**Đáp án:** Kiểm tra `enabled` và `systemctl is-enabled`; running và boot enablement là hai trạng thái khác nhau.

**Câu 6.** `masked: true` khác `enabled: false` thế nào?

**Đáp án:** Disable bỏ cấu hình tự khởi động; mask chặn yêu cầu start thông thường thông qua systemd. Mask mạnh hơn và cần sử dụng thận trọng.

**Câu 7.** `--check` trả về không có lỗi có chứng minh service sẽ khởi động thành công không?

**Đáp án:** Không. Check mode chỉ mô phỏng trong khả năng hỗ trợ; cần chạy thật trong môi trường thử nghiệm có kiểm soát và kiểm tra status/log.

## 13. Checklist trước khi quản lý service trong môi trường thật

- [ ] Đã xác định service manager và tên unit chính xác trên từng bản phân phối.
- [ ] Đã chọn `ansible.builtin.service` cho nhu cầu chung hoặc `ansible.builtin.systemd_service` khi cần tính năng systemd.
- [ ] Đã hiểu trạng thái hiện tại (`state`) và cấu hình tự khởi động (`enabled`) là hai điều riêng biệt.
- [ ] Không dùng `restarted` ở task chạy thường xuyên nếu không có lý do; ưu tiên handler theo thay đổi cấu hình.
- [ ] Khi thay unit file, đã dùng `daemon_reload: true`; phân biệt thao tác này với reload cấu hình ứng dụng.
- [ ] Đã xem xét tác động của `masked`, `scope`, `no_block` và `daemon_reexec` trước khi dùng.
- [ ] Tài khoản có quyền cần thiết, `become` và sudo được cấu hình theo chính sách.
- [ ] Đã kiểm tra cấu hình trước khi reload/restart và bảo vệ nội dung nhạy cảm trong output/diff.
- [ ] Đã chạy `--syntax-check`, xem `--list-hosts` và thử `--check` trên phạm vi hẹp.
- [ ] Sau khi chạy thật, đã kiểm tra active/enabled và log trên host; không chỉ dựa vào trạng thái Ansible báo.
- [ ] Đã thử trên một host/lab và xác nhận không ảnh hưởng dependency trước khi triển khai nhiều máy.

**Ghi nhớ:** `ansible.builtin.service` phù hợp cho thao tác vòng đời dịch vụ có tính phổ quát; `ansible.builtin.systemd_service` dành cho những khả năng riêng của systemd như daemon reload, mask và scope. Kết hợp đúng `state`, `enabled`, handlers, quyền quản trị và kiểm tra sau triển khai giúp dịch vụ chạy ổn định, được quản lý idempotent và nhất quán trên nhiều máy.

