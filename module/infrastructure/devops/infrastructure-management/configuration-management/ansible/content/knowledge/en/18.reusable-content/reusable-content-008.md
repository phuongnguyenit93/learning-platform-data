# Hiểu tags `always`, `never` và giới hạn của liệt kê task động

Trong Ansible, `tags` giúp chọn phần công việc cần thực hiện khi một playbook có nhiều bước: cài gói, triển khai cấu hình, kiểm tra, khắc phục sự cố hoặc chạy bảo trì. Hai tag đặc biệt `always` và `never` thay đổi quy tắc chọn task mặc định. Khi kết hợp chúng với `include_tasks` hoặc `include_role`, người vận hành còn phải hiểu một giới hạn quan trọng: **`--list-tasks` và `--list-tags` không nhìn thấy nội dung được nạp động trong lúc liệt kê**.

Bài này thuộc chương **Tái sử dụng**, nằm trong lộ trình tự động hóa cấu hình hạ tầng bằng Ansible. Kiến thức liên hệ trực tiếp tới cách tổ chức playbook, roles, biến, kiểm tra thay đổi trước khi chạy và vận hành nhất quán nhiều máy. Trọng tâm là dự đoán đúng task nào được chọn, task nào bị bỏ qua và phần nào công cụ liệt kê chưa thể hiển thị.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích quy tắc của `tags: always` và `tags: never`, bao gồm trường hợp một task có nhiều tag.
- Dự đoán tác động của `--tags`, `--skip-tags` và thứ tự ưu tiên giữa chúng.
- Phân biệt cách kế thừa tag của `import_tasks`/`import_role` với cách nạp động `include_tasks`/`include_role`.
- Giải thích vì sao task và tag trong một dynamic include có thể vắng mặt ở kết quả `--list-tasks` hoặc `--list-tags` dù vẫn được chạy khi playbook thực thi.
- Chọn cách viết playbook để lọc tag rõ ràng và kiểm tra thay đổi có kiểm soát.

## 2. Nền tảng: tag chọn task như thế nào?

Một task có thể mang không, một hoặc nhiều tag:

```yaml
- name: Cấu hình dịch vụ web
  ansible.builtin.template:
    src: nginx.conf.j2
    dest: /etc/nginx/nginx.conf
  tags: [web, config]
```

Việc gắn tag không tự kích hoạt một tập task riêng; nó cung cấp nhãn để Ansible lọc khi chạy. Những cách gọi thường gặp:

| Lệnh | Ý nghĩa |
| --- | --- |
| `ansible-playbook site.yml` | Chạy các task đủ điều kiện theo mặc định; task chỉ gắn `never` bị bỏ qua. |
| `ansible-playbook site.yml --tags config` | Chọn task có tag `config` và các task đủ điều kiện mang `always`. |
| `ansible-playbook site.yml --tags "config,web"` | Chọn task phù hợp với **ít nhất một** trong hai tag, cùng các task `always`. |
| `ansible-playbook site.yml --skip-tags web` | Loại các task có tag `web`, dù chúng cũng mang tag khác. |
| `ansible-playbook site.yml --tags all` | Chọn mọi task thông thường nhưng vẫn bỏ qua task chỉ được bảo vệ bởi `never`. |
| `ansible-playbook site.yml --tags "all,never"` | Yêu cầu cả nhóm task vốn bị `never` loại khỏi lần chạy mặc định. |

Ansible còn hỗ trợ bộ chọn `tagged` (task có tag) và `untagged` (task không có tag). Đây là **bộ chọn khi gọi lệnh**, không nên dùng thay cho nhãn nghiệp vụ. Khi có `--skip-tags` và `--tags` cùng lúc, **quy tắc bỏ qua thắng quy tắc chọn**.

Hai bước cần được phân biệt:

1. **Chọn task theo tag:** một task không được chọn sẽ không đi tới bước chạy như bình thường.
2. **Đánh giá điều kiện/thực thi:** task đã được chọn vẫn có thể bị `when: false` chặn, thất bại do thiếu quyền hoặc gặp điều kiện vận hành khác. `always` không bỏ qua `when`.

## 3. `always`: mặc định được chọn, vẫn có thể bị loại

`always` là tên tag được Ansible dành riêng. Task gắn `always` thường được chọn cả khi người vận hành đang lọc bằng một tag không liên quan:

```yaml
- name: Hiển thị môi trường mục tiêu
  ansible.builtin.debug:
    msg: "Deploy vào {{ inventory_hostname }}"
  tags: always

- name: Áp dụng cấu hình web
  ansible.builtin.debug:
    msg: "Cấu hình web"
  tags: web
```

Với `--tags web`, cả task hiển thị môi trường và task cấu hình web đều được chọn. Với `--tags database`, task `always` vẫn được chọn, còn task `web` bị bỏ qua.

Tuy nhiên, tên `always` **không có nghĩa là bất khả xâm phạm**:

- `--skip-tags always` loại task mang `always`.
- `--skip-tags web` cũng loại một task mang đồng thời `[always, web]`.
- `when` và các điều kiện chạy khác vẫn có hiệu lực.
- Task `always` nằm trong một dynamic include không được thực thi nếu bản thân include không được chọn để mở; tag con không thể tự làm Ansible đi vào một nhánh include đã bị bỏ qua.

**Liên quan tới thu thập facts:** task ngầm định `Gathering Facts` thường có tag `always`. Vì thế, một lệnh `--tags config` không có nghĩa Ansible chắc chắn bỏ thu thập facts. Có ngoại lệ khi play được gắn tag và bị loại, hoặc khi chủ động skip các tag liên quan. Nếu play không cần facts, đặt `gather_facts: false` để thể hiện ý định rõ ràng. Tác vụ xác thực đối số role của Ansible cũng có thể mang tag `always`.

Một chi tiết dễ nhầm: `tags: always` khác hoàn toàn với mục `always:` trong cấu trúc xử lý lỗi `block`/`rescue`/`always`. Mục `always:` là nhánh chạy sau block; nó **không tự cấp tag `always`** cho các task bên trong.

## 4. `never`: loại khỏi lần chạy mặc định, có thể gọi chủ đích

`never` cũng là tag đặc biệt. Task chỉ gắn `never` sẽ bị bỏ qua trong lần chạy mặc định, kể cả khi chọn `--tags all`:

```yaml
- name: In biến chẩn đoán khi được yêu cầu
  ansible.builtin.debug:
    var: hostvars[inventory_hostname]
  tags: [never, diagnose]
```

Task trên có **hai** cách gọi hợp lệ: `--tags never` hoặc `--tags diagnose`. Điều quan trọng là `never` không tạo một khóa bảo vệ tuyệt đối khi task đồng thời mang tag khác.

| Cách chạy | Task mang `[never, diagnose]` |
| --- | --- |
| Không truyền `--tags` | Bỏ qua |
| `--tags all` | Bỏ qua |
| `--tags never` | Được chọn |
| `--tags diagnose` | Được chọn |
| `--tags "all,never"` | Được chọn |
| `--tags diagnose --skip-tags never` | Bị loại vì `--skip-tags` có ưu tiên cao hơn |

**Cẩn trọng khi kế thừa tag.** Nếu một task gắn `never` nằm trong play, block, role hoặc static import được gắn thêm tag `maintenance`, task có thể được gọi bằng `--tags maintenance`. Tương tự, nếu dynamic include dùng `apply: {tags: maintenance}`, task con có thể nhận thêm tag này. Vì vậy, `never` phù hợp để thiết kế tác vụ chạy theo yêu cầu, nhưng không phải cơ chế phân quyền hoặc phê duyệt thay đổi. Các bước nguy hiểm vẫn cần điều kiện `when`, giới hạn inventory, quyền truy cập và quy trình vận hành thích hợp.

## 5. Thực hành: một playbook, nhiều cách chọn task

Ví dụ sau chạy trên chính máy điều khiển và chỉ dùng `ansible.builtin.debug`; nó không sửa cấu hình hệ thống. Tạo hai file:

**File `site.yml`**

```yaml
---
- name: Minh họa special tags và dynamic include
  hosts: localhost
  connection: local
  gather_facts: false

  tasks:
    - name: A - Thông báo luôn được chọn
      ansible.builtin.debug:
        msg: "A: always"
      tags: [always]

    - name: B - Nạp các tác vụ vận hành
      ansible.builtin.include_tasks: tasks/operations.yml
      tags: [ops]

    - name: C - Chẩn đoán chỉ khi yêu cầu
      ansible.builtin.debug:
        msg: "C: diagnose"
      tags: [never, diagnose]

    - name: D - Công việc thông thường không có tag
      ansible.builtin.debug:
        msg: "D: untagged"
```

**File `tasks/operations.yml`**

```yaml
---
- name: B1 - Kiểm tra trạng thái vận hành
  ansible.builtin.debug:
    msg: "B1: ops"
  tags: [ops]

- name: B2 - Kiểm tra chuyên sâu theo yêu cầu
  ansible.builtin.debug:
    msg: "B2: never + ops"
  tags: [never, ops]
```

Chạy các biến thể sau, chú ý tên các task thực sự được chọn:

| Lệnh (đối số sau `ansible-playbook site.yml`) | Kết quả mong đợi |
| --- | --- |
| *(không có)* | A, B (include), B1, D. B2 và C bị bỏ qua vì `never`. |
| `--tags ops` | A, B, B1, B2. B2 chạy vì có thêm tag `ops` đã được yêu cầu. |
| `--tags diagnose` | A, C. B không được chọn, nên B1/B2 chưa hề được nạp. |
| `--tags never` | A, C. B2 **không** chạy vì task B (include) chỉ có tag `ops` và đã bị bỏ qua. |
| `--tags "all,never"` | A, B, B1, B2, C, D. |
| `--tags ops --skip-tags never` | A, B, B1. B2 bị loại dù có tag `ops`. |
| `--skip-tags always` | B, B1, D. A bị loại; B2/C vẫn được lọc theo `never`. |

Ví dụ kiểm tra trực tiếp:

```bash
ansible-playbook -i localhost, site.yml
ansible-playbook -i localhost, site.yml --tags ops
ansible-playbook -i localhost, site.yml --tags never
ansible-playbook -i localhost, site.yml --tags ops --skip-tags never
```

Hai bài học đáng nhớ từ thí nghiệm:

1. `never` đi cùng một tag thông thường có thể được chọn bằng tag thông thường đó.
2. Với `include_tasks`, **task bên trong chỉ được xét sau khi chính include đã được chọn và thực hiện**. Vì vậy, `--tags never` không tự xuyên qua một include chỉ mang `ops` để tìm B2.

## 6. Static import và dynamic include khác nhau ở đâu?

Ansible có hai nhóm cơ chế tái sử dụng task và role:

- **Nạp tĩnh:** `ansible.builtin.import_tasks`, `ansible.builtin.import_role` và roles khai báo ở cấp play. Nội dung được mở rộng trong giai đoạn phân tích playbook.
- **Nạp động:** `ansible.builtin.include_tasks`, `ansible.builtin.include_role`. Ansible chỉ tải nội dung khi chạy tới task include, sau khi các điều kiện ở đó cho phép.

| Đặc điểm | `import_tasks` / `import_role` | `include_tasks` / `include_role` |
| --- | --- | --- |
| Thời điểm xuất hiện các task con | Khi phân tích playbook (tĩnh) | Trong lúc chạy, khi tới include |
| Tag đặt ở câu lệnh gọi | Kế thừa xuống các task con | Mặc định chỉ áp dụng cho task include |
| `--list-tasks` | Liệt kê được task con | Không liệt kê được task con |
| `--list-tags` | Nhìn thấy tag của task con | Không biết tag chỉ có trong phần nạp động |
| Dùng vòng lặp ngay trên câu lệnh gọi | Không dùng như dynamic include | Hỗ trợ vòng lặp |
| Phù hợp khi | Cấu trúc task ổn định, muốn dễ quan sát trước khi chạy | Quyết định nạp task dựa trên điều kiện hoặc biến lúc chạy |

Ví dụ hai cách viết trông gần giống nhau nhưng khác về kế thừa tag:

```yaml
# Tĩnh: tag deploy lan tới task bên trong deploy.yml.
- name: Nạp tĩnh các bước triển khai
  ansible.builtin.import_tasks: tasks/deploy.yml
  tags: deploy

# Động: tag deploy chỉ chọn chính task include.
- name: Nạp động các bước triển khai
  ansible.builtin.include_tasks: tasks/deploy.yml
  tags: deploy
```

Trong ví dụ động, gọi `--tags deploy` sẽ cho phép Ansible nạp file `deploy.yml`, nhưng các task con không mang `deploy` hoặc `always` có thể vẫn bị lọc. Đây là nguyên nhân phổ biến khiến người học nói rằng "include đã chạy nhưng bên trong chẳng có gì chạy".

### Cách A: Chọn từng task bên trong include

Nếu muốn các task con tự định nghĩa nhãn riêng, hãy cho phép include được đi vào và sau đó lọc theo tag con:

```yaml
# site.yml
- name: Nạp tác vụ có thể chọn từng phần
  ansible.builtin.include_tasks: tasks/maintenance.yml
  tags: always
```

```yaml
# tasks/maintenance.yml
- name: Kiểm tra cấu hình
  ansible.builtin.debug:
    msg: "Kiểm tra"
  tags: config

- name: Kiểm tra log
  ansible.builtin.debug:
    msg: "Đọc log"
  tags: logs
```

Với `--tags config`, include mang `always` được đi qua, sau đó chỉ task `Kiểm tra cấu hình` được chọn. Với `--tags logs`, task kiểm tra log được chọn. Dùng cách này có chủ đích: gắn `always` cho include nghĩa là nó sẽ được Ansible xem xét ở mọi lần chạy, kể cả khi chọn tag khác; bạn vẫn phải kiểm soát `when` hoặc tham số nạp file nếu cần.

### Cách B: Gắn chung một tag cho mọi task được include

Nếu toàn bộ các task con cần nhận cùng tag, dùng `apply` và đồng thời gắn tag cho chính include:

```yaml
- name: Nạp và chọn mọi task cấu hình ứng dụng
  ansible.builtin.include_tasks:
    file: tasks/app.yml
    apply:
      tags: app
  tags: app
```

Ở đây `tags: app` bên ngoài giúp include được chọn khi gọi `--tags app`; `apply.tags: app` thêm nhãn `app` cho các task con. **Chỉ thêm `apply` mà quên tag cho include** có thể khiến cả nhánh bị lọc bỏ trước khi `apply` có cơ hội tác dụng. Ngoài ra, nếu task con đã có `never`, việc thêm `app` cho task đó khiến `--tags app` có thể chạy nó. Hãy cân nhắc thay đổi này khi áp dụng `apply` trên tập task có tác vụ bảo trì nhạy cảm.

### Cách C: Ưu tiên import tĩnh khi cần khả năng quan sát trước

Nếu không cần chọn đường dẫn hay số lần nạp theo dữ liệu lúc chạy, `import_tasks` thường giúp quan sát dễ hơn:

```yaml
- name: Nhập các bước cấu hình cố định
  ansible.builtin.import_tasks: tasks/app.yml
  tags: app
```

Khi đó các task con và tag của chúng xuất hiện trong kết quả liệt kê. Tuy vậy, việc kế thừa tag `app` vẫn có thể khiến task con mang `never` được chọn bằng `--tags app`. Tính hiển thị cao hơn không thay thế cho việc xem xét logic lọc tag.

## 7. Vì sao `--list-tasks` và `--list-tags` chưa phải bức tranh đầy đủ?

Hai tùy chọn đọc trước playbook hữu ích:

```bash
ansible-playbook -i localhost, site.yml --list-tags
ansible-playbook -i localhost, site.yml --list-tasks
ansible-playbook -i localhost, site.yml --tags ops --list-tasks
```

- `--list-tags` hiển thị các tag mà Ansible nhận diện được tại thời điểm liệt kê.
- `--list-tasks` hiển thị các task mà Ansible có thể xác định trong pha phân tích và lọc tương ứng; nó không thực thi task.
- Với dynamic include, trình liệt kê thường chỉ thấy **task include** (nếu nó phù hợp bộ lọc), không mở rộng B1/B2 bên trong `tasks/operations.yml`.
- Một tag chỉ tồn tại ở task con được include động có thể **không hiện trong `--list-tags`**. Việc vắng mặt trong danh sách không chứng minh rằng tag hoặc task ấy không tồn tại.

Lý do không phải lỗi hiển thị. Nội dung nạp động có thể phụ thuộc vào `when`, kết quả task trước, biến inventory, tên file được dựng bằng Jinja2 hoặc một vòng lặp. Tại thời điểm chỉ liệt kê, Ansible chưa có đầy đủ các quyết định và dữ liệu của giai đoạn thực thi.

Ví dụ, mẫu sau không có một tập task con cố định để lệnh liệt kê mở rộng:

```yaml
- name: Chọn công việc theo loại máy
  ansible.builtin.include_tasks: "tasks/{{ ansible_os_family | lower }}.yml"
  tags: always
```

Tên file trong include sẽ chỉ được xác định khi các biến liên quan sẵn có ở lúc nạp. Khi dùng biến như `ansible_os_family` trong thực tế, nhớ cấu hình việc thu thập facts hoặc cung cấp biến phù hợp; đừng cho rằng việc đặt tag `always` tự tạo ra biến đó.

**Kết luận vận hành quan trọng:** kết quả `--list-tasks` là một góc nhìn của playbook ở thời điểm phân tích, không phải cam kết liệt kê mọi task sẽ xuất hiện khi playbook chạy. Nó đặc biệt không đủ để đánh giá tác động của một playbook dùng nhiều dynamic includes.

## 8. Quy trình kiểm tra an toàn trước khi thay đổi nhiều máy

Với playbook quản lý cấu hình hệ thống thật, nên kết hợp nhiều lớp kiểm tra:

1. **Kiểm tra cấu trúc:** dùng `--syntax-check` để phát hiện vấn đề cú pháp/định nghĩa có thể kiểm tra được; nó không bảo đảm mọi nhánh dynamic include đều hợp lệ với mọi giá trị biến.
2. **Liệt kê:** dùng `--list-tags` và `--list-tasks` với đúng `--tags`/`--skip-tags` dự định để hiểu phần được hiển thị tĩnh.
3. **Đọc các include động:** rà soát trực tiếp file task/role mà include có thể nạp, các nhãn bên trong, `apply`, `when` và biến dựng đường dẫn; không suy luận toàn bộ từ output `--list-tasks`.
4. **Dự đoán thay đổi:** chạy `--check --diff` khi module hỗ trợ. Check mode mô phỏng thay đổi trong phạm vi module hỗ trợ và không bảo đảm dự đoán hoàn hảo cho mọi module hoặc mọi logic lúc chạy.
5. **Thu hẹp phạm vi:** thử với inventory/staging và `--limit` phù hợp; kiểm tra kết quả trước khi mở rộng sang nhiều máy.

Ví dụ câu lệnh trong một quy trình kiểm tra:

```bash
ansible-playbook -i inventory.ini site.yml --syntax-check
ansible-playbook -i inventory.ini site.yml --tags config --list-tasks
ansible-playbook -i inventory.ini site.yml --tags config --check --diff --limit staging
```

Chạy `--check --diff` với hiểu biết về module và đích kết nối; những tùy chọn này không thay thế thử nghiệm trên môi trường an toàn hoặc quy trình phê duyệt khi thay đổi hạ tầng quan trọng.

## 9. Các lỗi suy luận thường gặp

| Ngộ nhận | Diễn giải đúng |
| --- | --- |
| "`always` chạy bất kể điều kiện nào." | `--skip-tags`, `when` hoặc include cha không được chọn vẫn có thể ngăn task chạy. |
| "`never` bảo đảm chỉ có `--tags never` mới chạy." | Một tag khác trên cùng task (kể cả tag được kế thừa/thêm bằng `apply`) cũng có thể chọn task. |
| "`--tags never` sẽ tìm mọi task `never` ở mọi file." | Không thể đi vào dynamic include nếu chính include bị lọc bỏ. |
| "Gắn `tags: deploy` vào `include_tasks` thì các task con có `deploy`." | Include động không kế thừa tag xuống task con theo mặc định; dùng tag ở task con hoặc `apply.tags`. |
| "`--list-tasks` không hiện task B2, vậy B2 không thể chạy." | Task con của dynamic include không được mở rộng trong bước liệt kê. |
| "`--list-tags` là danh sách tag đầy đủ của mọi file." | Tag nằm riêng trong nội dung include động có thể vắng mặt. |
| "`--tags config` bảo đảm không chạy task nào khác." | Task `always` vẫn có thể được chọn; áp dụng thêm quy tắc của include và `--skip-tags`. |

## 10. Bài tập tự kiểm tra

Xét phần playbook sau:

```yaml
- name: Nạp bảo trì
  ansible.builtin.include_tasks:
    file: tasks/maintenance.yml
    apply:
      tags: maintenance
  tags: maintenance
```

Giả sử `tasks/maintenance.yml` có một task `M` gắn `tags: never` và một task `N` không có tag.

1. Với `--tags maintenance`, task nào có thể được chọn?
2. Nếu thay `include_tasks` bằng `import_tasks` và bỏ phần `apply`, `--list-tasks` có hiển thị M và N không?
3. Nếu giữ include động nhưng bỏ `tags: maintenance` ngoài cùng, `--tags maintenance` có bảo đảm đi vào include không?

**Đáp án và giải thích:**

1. Cả M và N có thể được chọn: `apply` đã thêm `maintenance` vào chúng. M tuy mang `never` vẫn có thêm tag `maintenance` được yêu cầu. Điều kiện `when`, nếu có, vẫn được xét.
2. Có. Import tĩnh được mở rộng trong pha phân tích, nên các task con xuất hiện trong `--list-tasks`; tag ở import cũng kế thừa xuống task con.
3. Không. `apply` chỉ ảnh hưởng sau khi include được thực thi. Nếu include không có tag `maintenance` (và không có `always` hay lý do chọn khác), bộ lọc có thể bỏ qua nó trước khi đọc file.

## Ghi nhớ

- **`always`**: được chọn theo mặc định kể cả khi lọc tag khác, nhưng có thể bị `--skip-tags`, điều kiện hoặc include cha ngăn lại.
- **`never`**: bị bỏ qua mặc định; `--tags never` **hoặc một tag khác trên cùng task** có thể kích hoạt.
- **Dynamic include**: tag trên include không tự động lan xuống task con; cần gắn tag phù hợp, dùng `apply` hoặc thiết kế import tĩnh nếu phù hợp.
- **Giới hạn liệt kê**: `--list-tasks` và `--list-tags` không mở rộng nội dung của `include_tasks`/`include_role`; cần kiểm tra cả file được nạp và chạy thử theo quy trình phù hợp.

### Tài liệu tham khảo

- [Ansible Community Documentation — Tags](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_tags.html): các tag đặc biệt, chọn/bỏ tag và giới hạn `--list-*`.
- [Ansible Community Documentation — Reusing Ansible artifacts](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_reuse.html): so sánh nạp tĩnh và nạp động.
- [Ansible Community Documentation — ansible.builtin.include_tasks](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/include_tasks_module.html): cú pháp `apply` và hành vi include.
