# Nhận đầu vào qua survey hoặc biến được cho phép lúc chạy

Trong Ansible AWX và Automation Controller, cùng một **Job Template** có thể được sử dụng để triển khai nhiều lần với các đầu vào khác nhau: mã phiên bản cần phát hành, khu vực staging, cờ xác nhận thay đổi hoặc tham số cấu hình. Nếu sửa trực tiếp playbook hay inventory sau mỗi lần chạy, đội vận hành dễ tạo khác biệt khó kiểm soát giữa các môi trường. **Survey** và **Prompt on Launch** giúp nhận đầu vào tại thời điểm khởi chạy (*launch time*), trong khi playbook, project, inventory, credentials và execution environment có thể được quản lý nhất quán.

Điểm quan trọng của bài học thuộc chương **AWX và Controller** là phân biệt:

- **Survey:** form có câu hỏi và tên biến định sẵn để người chạy điền hoặc chọn. Đây là hợp đồng đầu vào có cấu trúc, dễ hướng dẫn và giới hạn.
- **Prompt on Launch → Variables:** cho phép người chạy cung cấp **extra variables** bổ sung lúc khởi chạy, với phạm vi linh hoạt hơn và cần được quản trị cẩn thận.
- **Quyền khởi chạy và quyền sử dụng tài nguyên:** được quyết định bởi quyền của AWX/Controller, inventory, credential, project, job template và chính sách triển khai; **không phải do tên survey hay tên biến tự cấp quyền**.

Bài hướng dẫn xây một Job Template staging đơn giản, thiết kế survey, xác nhận cơ chế cho phép biến khi gọi API, dùng `ansible.builtin.assert` kiểm tra dữ liệu trong playbook và kiểm soát rủi ro khi vận hành nhiều host. Các bước mô tả giao diện phổ biến; tên trường có thể khác đôi chút giữa AWX và từng phiên bản Automation Controller.

## 1. Job Template nhận những đầu vào nào?

Một Job Template thường kết hợp nhiều nguồn:

| Nguồn | Vai trò | Có nên để người khởi chạy thay đổi không? |
| --- | --- | --- |
| **Project / Playbook / revision** | Xác định mã tự động hóa cần chạy. | Thường chọn trước, đổi qua review; branch override chỉ mở khi thật sự cần. |
| **Inventory** | Xác định các host và nhóm host có thể được nhắm đến. | Nên cố định cho job nhạy cảm; mở Prompt on Launch khi đã có ràng buộc quyền. |
| **Credentials** | Cấp SSH/API/secret cho job. | Không nên mở rộng tùy tiện; người chạy phải có quyền sử dụng credential hợp lệ. |
| **Execution Environment** | Chứa Ansible, collections và dependencies phía controller. | Nên chọn bản image đã kiểm thử cho job. |
| **Template variables / inventory variables** | Cấu hình mặc định của Ansible. | Cần hiểu độ ưu tiên và khả năng bị override. |
| **Survey answers** | Đầu vào được định nghĩa bằng câu hỏi và tên biến. | Phù hợp để cho phép lựa chọn đã được thiết kế trước. |
| **Extra variables được Prompt on Launch cho phép** | Giá trị truyền khi khởi chạy ngoài những câu hỏi survey. | Chỉ bật khi người dùng thực sự cần quyền thay đổi biến ngoài survey. |
| **Limit / Tags / Job Type / Verbosity…** | Điều chỉnh phạm vi và cách chạy theo từng trường có Prompt on Launch. | Xem xét từng trường riêng; không coi tất cả là biến `extra_vars`. |

**Inventory, credential, project và limit không phải các biến survey chỉ vì chúng cùng xuất hiện ở màn hình Launch.** Chúng là những tùy chọn khởi chạy với quyền và quy tắc cho phép riêng của Job Template. Một survey hỏi `target_environment` không tự làm AWX chuyển inventory sang production; sự thay đổi inventory phải đến từ cấu hình job hoặc trường inventory được cho phép lúc chạy.

### Dòng dữ liệu từ người chạy đến playbook

```mermaid
flowchart TD
    A["Job Template: project, playbook,<br/>inventory, EE, credentials"] --> D["Launch job"]
    B["Survey: các câu hỏi có tên biến"] --> E["extra_vars được chấp nhận"]
    C["Prompt on Launch: Variables<br/>(nếu được bật)"] --> E
    E --> D
    D --> F["Ansible playbook chạy trong EE"]
    F --> G["assert: kiểm tra input"]
    G -->|Hợp lệ| H["Thực thi task trên inventory được chọn"]
    G -->|Không hợp lệ| I["Job fail trước thay đổi"]
```

AWX/Controller xác định những giá trị được phép nhận lúc khởi chạy; Ansible sau đó đánh giá và sử dụng giá trị theo quy tắc **variable precedence**. Đây là hai lớp kiểm soát khác nhau.

## 2. Phân biệt survey với Prompt on Launch → Variables

| Tiêu chí | Survey | Prompt on Launch cho Variables |
| --- | --- | --- |
| Cách nhập | Các câu hỏi có nhãn, mô tả, kiểu và lựa chọn. | Vùng nhập extra variables/YAML hoặc giá trị truyền qua API và công cụ gọi job. |
| Tên biến được dự kiến | Mỗi câu hỏi gắn với một `variable` cụ thể, ví dụ `release_id`. | Có thể truyền các tên biến khác tùy cấu hình template và phiên bản nền tảng. |
| Trải nghiệm người dùng | Dễ hướng dẫn, thuận tiện cho người vận hành không muốn sửa YAML. | Linh hoạt nhưng dễ gõ sai và khó review nếu không có hợp đồng đầu vào. |
| Giới hạn sẵn có | Required, kiểu câu hỏi, danh sách lựa chọn, độ dài/giá trị tối thiểu-tối đa tùy kiểu. | Không tự có ràng buộc theo từng key như một câu hỏi survey. |
| Tác động với Ansible | Câu trả lời trở thành biến đầu vào ở mức extra vars. | Giá trị được chấp nhận cũng trở thành extra vars. |
| Rủi ro | Người dùng vẫn có thể nhập dữ liệu không phù hợp nghiệp vụ; password có thể lộ nếu task in ra. | Có thể override các biến ngoài dự kiến và thay đổi hành vi playbook khi được mở quá rộng. |

**Quy tắc quan trọng:** Khi survey được bật, các biến **được định nghĩa bởi survey** có thể được cung cấp cho Job Template như đầu vào launch, kể cả khi không bật **Prompt on Launch cho Variables**. Việc cho phép những biến khảo sát **không đồng nghĩa cho phép tùy ý mọi tên extra var**. Với các biến nằm ngoài survey, quyền nhận chúng phụ thuộc cờ Prompt on Launch cho Variables và cấu hình Controller.

Khi gọi API launch, một trường gửi lên nhưng **không được Job Template cho phép** có thể bị bỏ qua, thay vì được áp dụng. Phải đọc phản hồi launch (bao gồm `ignored_fields` nếu có), inspect job và thử nghiệm trên phiên bản đang dùng; **không được mặc định rằng HTTP thành công nghĩa là mọi input đã được chấp nhận**.

### Survey là form nhập liệu, không phải hệ thống phân quyền

Một câu hỏi `deployment_environment` có lựa chọn `staging` không tự hạn chế quyền truy cập vào máy production nếu Job Template lại dùng inventory và credential production. Ngược lại, một người có quyền launch job staging không tự được phép sử dụng credential hoặc inventory production chỉ bằng cách nhập chuỗi `production` vào survey.

Phân quyền thật cần thiết lập trên **organization/team/user, role và quyền đối với Job Template, Inventory, Credentials, Project**, cùng những điều kiện approval/CI phù hợp. Danh sách lựa chọn survey giúp giảm sai sót giao diện, **không thay thế RBAC, policy của hệ thống và kiểm tra đầu vào trong playbook**.

## 3. Kịch bản: triển khai file thông báo trên staging

Giả sử đội vận hành muốn có một job dùng chung để ghi một file thông báo công khai lên các máy lab/staging. Người chạy được phép chọn **mã release** và **khu vực thử nghiệm**, nhưng không được dùng job này để chuyển sang production.

Cấu hình Job Template sẽ cố định:

- **Project:** repository Ansible được quản lý qua Git và đã review.
- **Playbook:** `site.yml`.
- **Inventory:** nhóm host staging do quản trị viên cấu hình.
- **Credential:** tài khoản SSH chỉ đủ quyền trên staging.
- **Execution Environment:** image Ansible và dependencies đã kiểm thử.
- **Survey:** `release_id`, `deploy_region`.
- **Prompt on Launch → Variables:** **tắt** để hạn chế những biến ngoài survey.
- **Prompt on Launch → Inventory/Credentials:** **tắt** trong ví dụ nhằm tránh chuyển target hoặc credential ngoài phạm vi.

Job này chỉ dùng file trong `/var/tmp` và không chứa secret. Với ứng dụng thật, có thể thay phần task bằng role deploy đã kiểm chứng; cơ chế nhận và kiểm tra đầu vào tương tự.

### 3.1. Inventory dành cho staging

**`inventory.ini`**:

```ini
[staging]
stg-app-01.example.internal ansible_user=automation
stg-app-02.example.internal ansible_user=automation
```

Tên host và user chỉ minh họa; hãy dùng máy thử nghiệm mà bạn được phép quản trị. Nếu sử dụng inventory động trong AWX, nhóm `staging` vẫn cần được xác nhận bằng dữ liệu đồng bộ thực, không suy ra từ một chuỗi người dùng nhập.

### 3.2. Playbook chấp nhận input có kiểm soát

**`site.yml`**:

```yaml
---
- name: Thử nghiệm survey AWX trên nhóm staging
  hosts: staging
  gather_facts: false
  serial: 1

  vars:
    allowed_regions:
      - hcm
      - hn

  pre_tasks:
    - name: Xác nhận release ID được truyền đúng định dạng
      ansible.builtin.assert:
        that:
          - release_id is defined
          - release_id is string
          - release_id is match('^[A-Za-z0-9][A-Za-z0-9._-]{0,39}$')
        fail_msg: "release_id phải là chuỗi 1–40 ký tự an toàn"

    - name: Giới hạn khu vực staging được phép chọn
      ansible.builtin.assert:
        that:
          - deploy_region is defined
          - deploy_region in allowed_regions
        fail_msg: "deploy_region chỉ được là hcm hoặc hn"

  tasks:
    - name: Tạo file thông báo công khai theo input đã duyệt
      ansible.builtin.copy:
        dest: /var/tmp/awx-survey-demo.txt
        content: |
          Managed by Ansible AWX
          Release: {{ release_id }}
          Region: {{ deploy_region }}
        mode: "0644"
```

Các test `assert` chạy **trước khi ghi file**, giúp từ chối giá trị không hợp lệ ngay cả khi job bị gọi qua API, webhook hoặc một cách không đi qua giao diện survey. Regex giới hạn ký tự của `release_id` để tránh ký tự điều khiển, khoảng trắng và dấu phân cách đường dẫn; `deploy_region` dùng allowlist.

**Đừng nhầm assert với ranh giới ủy quyền.** `allowed_regions` là một biến Ansible trong ví dụ; nếu một job được phép nhận **extra vars tùy ý**, người chạy có thể cố override cả biến này. Đối với thao tác nhạy cảm, quyền thực tế phải được giới hạn bằng inventory, credential, RBAC, Job Template, approval và policy ngoài playbook. Không xây bảo mật production chỉ dựa trên một biến playbook có thể bị override.

Ví dụ chỉ dùng nội dung công khai. Với mật khẩu, private key hay API token, phải dùng credential/secret manager hoặc Ansible Vault, đồng thời tránh `debug` và thiết lập `no_log: true` phù hợp.

### 3.3. Chạy thử trước khi tạo Job Template

Trên máy điều khiển có Ansible, inventory và SSH hợp lệ:

```bash
# Phân tích playbook mà không thay đổi host
ansible-playbook -i inventory.ini site.yml --syntax-check

# Xác nhận nhóm host nhận tác vụ
ansible-playbook -i inventory.ini site.yml --list-hosts

# Dự báo thay đổi với input được cho phép
ansible-playbook -i inventory.ini site.yml \
  -e release_id=2026.12.01-rc1 \
  -e deploy_region=hcm \
  --check --diff \
  --limit stg-app-01.example.internal

# Chạy thật trên một host staging sau khi kiểm tra
ansible-playbook -i inventory.ini site.yml \
  -e release_id=2026.12.01-rc1 \
  -e deploy_region=hcm \
  --limit stg-app-01.example.internal
```

`-e`/`--extra-vars` ở lệnh CLI là đầu vào mức ưu tiên cao. Thử nghiệm này giúp biết playbook xử lý biến đúng **nhưng không chứng minh AWX đã cấu hình survey hoặc quyền launch đúng**; phải kiểm thử lại qua Job Template thực tế. `--check --diff` có giới hạn theo module và có thể in thông tin nhạy cảm nếu dùng với dữ liệu khác.

## 4. Thiết kế survey trong Job Template

Sau khi tạo Project, Inventory, Credential và Execution Environment, tạo một Job Template trỏ vào `site.yml` rồi mở phần **Survey** (hoặc trình soạn survey tương đương của phiên bản Controller). Bật survey và định nghĩa câu hỏi có tên biến rõ ràng:

| Thuộc tính | Câu hỏi 1 | Câu hỏi 2 |
| --- | --- | --- |
| Prompt hiển thị | “Mã release cần kiểm tra?” | “Khu vực staging?” |
| Description | Ví dụ `2026.12.01-rc1`, không chứa khoảng trắng. | Chọn khu vực được vận hành cho job này. |
| Variable | `release_id` | `deploy_region` |
| Type | **Text** | **Multiple Choice (single select)** |
| Required | Có | Có |
| Default | Không đặt hoặc giá trị được review. | `hcm` nếu phù hợp chính sách. |
| Options/ràng buộc | Độ dài 1–40 ký tự, nếu phiên bản UI hỗ trợ giới hạn này. | `hcm` và `hn`, mỗi lựa chọn một dòng trong phần choices. |

Các kiểu câu hỏi survey thường gồm text, textarea, password, lựa chọn một/nhiều giá trị và những kiểu số tùy phiên bản. Không mặc định mọi kiểu cho ra cùng loại dữ liệu Python/YAML: ví dụ multi-select có thể là danh sách, còn chuỗi `"false"` không giống boolean `false`.

**Tại sao chọn tên biến rõ ràng?** Tên `release_id`/`deploy_region` nói trực tiếp ý nghĩa nghiệp vụ; dễ xem log và viết `assert`. Không dùng tên chung như `config` hoặc `env` nếu nó dễ đè lên biến quan trọng đã được role hoặc inventory sử dụng.

### Bắt buộc, mặc định và giá trị trống

Với survey, điều kiện `Required` giúp giảm thao tác thiếu đầu vào ở UI, nhưng **không nên dựa hoàn toàn vào form**. Tùy kiểu câu hỏi và phiên bản Controller, một giá trị tùy chọn không được điền có thể không được truyền hoặc có thể có biểu diễn rỗng riêng; playbook cần chủ động xác định chính sách cho **undefined**, chuỗi rỗng, `null` và giá trị mặc định.

Nếu đầu vào là bắt buộc theo nghiệp vụ, hãy đánh dấu **Required** trong survey **và** kiểm tra trong playbook bằng `assert`. Nếu đầu vào tùy chọn, dùng `default` có chủ đích và kiểm thử trường hợp bị bỏ trống. Với secret, không đặt default là giá trị nhạy cảm trong survey hoặc mã nguồn.

### Không tự coi choices là danh sách kiểm soát quyền

Lựa chọn `hcm`/`hn` giúp người dùng không phải gõ tự do. Nhưng nếu quyền sử dụng tài nguyên AWX được cấu hình quá rộng, một API client hoặc một người có quyền sửa Job Template có thể thay điều kiện nhập. Vì vậy, **ràng buộc quan trọng phải được bảo vệ ở lớp cấp quyền và môi trường chạy**, rồi kiểm tra thêm bằng code. Survey không phải tường lửa giữa staging và production.

## 5. Cơ chế cho phép nhận extra vars khi khởi chạy

Đầu vào survey và extra vars cuối cùng đều đến với Ansible dưới dạng biến có thể sử dụng như `{{ release_id }}`. Nhưng Controller không cho phép mọi biến truyền tới Job Template theo cùng một cách.

### Trường hợp A — Chỉ có survey, không mở Prompt on Launch cho Variables

Giả sử survey định nghĩa `release_id` và `deploy_region`, còn **Prompt on Launch → Variables = off**.

- Người chạy có thể trả lời các câu hỏi survey đã bật.
- API launch có thể được cung cấp các biến trùng tên survey theo cơ chế nền tảng.
- Một biến tùy ý như `ansible_become`, `target_inventory` hoặc `allowed_regions` **không tự được chấp nhận** chỉ vì người dùng có quyền Launch.
- Cần đọc kết quả API và job details để biết trường nào thực sự được chấp nhận; không dựa vào giả định.

Đây là cấu hình được khuyến nghị cho bài lab vì yêu cầu đầu vào hẹp và có thể mô tả bằng câu hỏi.

### Trường hợp B — Bật Prompt on Launch cho Variables

Khi bật **Variables** trong Prompt on Launch, người khởi chạy có thể đưa thêm extra vars mà không nhất thiết đi qua danh sách câu hỏi survey. Tính năng này có ích cho playbook tổng quát hoặc quy trình được quản lý bởi operator tin cậy nhưng làm tăng vùng cần kiểm soát.

Ví dụ một người có thể gửi biến `allowed_regions` hoặc một biến role chưa từng dự kiến công khai. **Extra vars của Ansible có độ ưu tiên rất cao**, nên chúng có thể ghi đè biến trong play, role defaults, group_vars hoặc host_vars. Vì vậy:

1. Không bật biến tùy ý cho một template production chỉ vì muốn tiết kiệm thời gian tạo survey.
2. Xác định hợp đồng biến đầu vào và phân loại biến nào có thể override.
3. Phân quyền Launch/Modify phù hợp; chỉ những người hoặc service account được phê duyệt mới có quyền dùng job nhạy cảm.
4. Hạn chế và kiểm tra **Inventory**, **Credentials**, **Limit** và quyền truy cập target riêng biệt.
5. Dùng assert/validation hoặc một policy gate được kiểm soát ngoài extra vars đối với tham số nguy hiểm.

### Độ ưu tiên biến là yếu tố bảo mật và độ đúng

Giả sử inventory khai báo:

```yaml
---
release_id: "2026.11.30.1"
deploy_region: hcm
```

Nếu survey truyền `release_id: "2026.12.01-rc1"`, Ansible dùng giá trị extra var đã được Controller chấp nhận thay vì giá trị inventory. Đây là hành vi đúng của **variable precedence**, không phải lỗi AWX.

Vì extra vars có thể override nhiều loại biến, nên **đừng đặt một biến mang ý nghĩa phân quyền như `is_production_admin` rồi nghĩ rằng nó bất biến** nếu người dùng có thể đưa extra vars cùng tên. Quyền thật phải nằm ở Controller, credential store, inventory được quản trị và quy trình phê duyệt chứ không chỉ ở biểu thức Jinja2.

## 6. Khởi chạy từ UI và quan sát kết quả

Sau khi bật survey, lưu Job Template và dùng nút **Launch** (hoặc hành động khởi chạy tương đương), người vận hành thực hiện:

1. Xác nhận tên Job Template, **Inventory**, **Project/Playbook**, Credential và Execution Environment.
2. Nhập `release_id = 2026.12.01-rc1`, chọn `deploy_region = hcm`.
3. Review những trường Prompt on Launch khác **nếu template có bật**.
4. Khởi chạy và kiểm tra job ID, inventory/host summary, input được nhận và trạng thái `successful`/`failed`.
5. Xem log của `assert`, task `copy`, recap và bằng chứng kiểm tra file trên host staging.
6. Chạy lại cùng giá trị trên cùng host để quan sát idempotency đối với file được quản lý.

**Không suy ra “successful” nghĩa là đã triển khai đúng production, đúng phiên bản hoặc đúng dữ liệu chỉ vì job trả exit code 0.** Việc đọc và xác minh trạng thái thực tế vẫn cần thiết, đặc biệt với dịch vụ, ứng dụng và dữ liệu nhạy cảm.

### Nên để ý gì trong phần job details?

- Job thực sự dùng **revision** project nào và **execution environment** nào?
- Inventory và giới hạn host có đúng scope staging không?
- Những câu trả lời survey nào đã thành giá trị đầu vào?
- Có lỗi `assert`, host `unreachable`, task `skipped` hoặc `failed` không?
- Có thay đổi dự kiến hay không, và lần chạy lại có `changed=0` cho tài nguyên đã hội tụ không?

Không nên in toàn bộ `hostvars` hoặc `extra_vars` ra job stdout để debug vì chúng có thể chứa secret hoặc dữ liệu nhạy cảm. Chỉ in thông tin không nhạy cảm và cần thiết.

## 7. Khởi chạy bằng API: cùng quy tắc cho phép input

AWX và Controller thường cung cấp REST API v2. Với một Job Template có ID là `42`, endpoint thường có dạng:

```text
GET  /api/v2/job_templates/42/launch/
POST /api/v2/job_templates/42/launch/
```

**GET** giúp kiểm tra thông tin khởi chạy, các trường có thể hoặc cần prompt và yêu cầu credential/password tại thời điểm đó. Phản hồi phụ thuộc phiên bản Controller và cấu hình Job Template. **POST** tạo một job từ template với những giá trị được phép.

Ví dụ **payload minh họa** cho POST (biến `extra_vars` được biểu diễn thành chuỗi JSON được escape, định dạng được AWX API hỗ trợ):

```json
{
  "extra_vars": "{\"release_id\": \"2026.12.01-rc1\", \"deploy_region\": \"hcm\"}"
}
```

Đây là ví dụ nội dung request, **không phải lời khuyên đưa credential vào file JSON trong Git**. Client phải xác thực tới Controller bằng token hoặc credential do tổ chức cấp quyền, truyền qua cơ chế an toàn. Một số SDK/phiên bản API có thể chuẩn hóa dữ liệu theo cách khác; xem schema của endpoint đang triển khai và thử trên staging.

Với cấu hình survey như bài lab, API caller chỉ nên gửi hai biến được công khai. Nếu gửi thêm `allowed_regions` khi **Prompt on Launch cho Variables đã tắt**, không được tin rằng giá trị đó sẽ áp dụng. Hãy xem trường `ignored_fields` hoặc thông tin tương đương trong phản hồi (khi API cung cấp), đồng thời kiểm tra job input thực tế.

### HTTP thành công không xác nhận mọi trường được dùng

Một client gửi:

```json
{
  "extra_vars": "{\"release_id\": \"2026.12.01-rc1\", \"deploy_region\": \"hcm\", \"unexpected_override\": \"yes\"}"
}
```

Trong ví dụ, `unexpected_override` **không được định nghĩa trong survey**. Nếu template không bật Prompt on Launch cho Variables, Controller có thể bỏ qua hoặc từ chối đầu vào không được cho phép tùy trường/phiên bản; client cần xử lý tình huống này rõ ràng và không tiếp tục triển khai dựa trên giả định rằng biến đã vào Ansible.

Một quy trình gọi API đáng tin:

1. Xác định đúng Job Template ID và kiểm tra thông tin launch đã công bố.
2. Chuẩn bị payload chỉ với những biến mà template cho phép.
3. Gửi request bằng một danh tính được cấp quyền Launch.
4. Kiểm tra response, mọi cảnh báo/trường bị bỏ qua và job ID thực tế.
5. Theo dõi trạng thái job tới khi kết thúc, kiểm tra host results và hậu điều kiện.
6. Ghi audit trail của quyết định triển khai mà không lưu secret ở dạng rõ.

Cần phân biệt HTTP 200/201/202 do endpoint trả về với trạng thái cuối cùng của Ansible job. **Một request tạo job thành công không đồng nghĩa playbook đã chạy thành công.**

## 8. Validate ở nhiều lớp: UI, controller, playbook và hạ tầng

Các câu trả lời survey đi vào luồng tự động hóa; nếu chúng ảnh hưởng tới tên file, image tag, địa chỉ host, câu lệnh hoặc API request, phải đánh giá dữ liệu như **đầu vào bên ngoài**, kể cả khi người nhập có tài khoản nội bộ.

| Lớp | Ví dụ kiểm soát | Giới hạn |
| --- | --- | --- |
| **Survey UI** | Text, required, lựa chọn `hcm`/`hn`, độ dài. | Không phải cơ chế cấp quyền; không thay thế validation runtime. |
| **Controller Launch** | Chỉ chấp nhận các trường survey/Prompt on Launch được bật; RBAC cho Job Template. | Không biết mọi điều kiện nghiệp vụ bên trong playbook. |
| **Playbook** | `ansible.builtin.assert` kiểm tra kiểu, regex, allowlist. | Nếu người chạy có thể override cả biến guard, không thể dùng guard như ranh giới quyền. |
| **Inventory & Credentials** | Cố định inventory staging và account chỉ có quyền staging. | Cần quản trị quyền sửa template/inventory, không chỉ quyền launch. |
| **Hệ thống triển khai** | Approval, maintenance window, canary, audit và rollback. | Không thể thay bằng một giá trị bool do survey cung cấp. |
| **Managed node** | SSH/`become`, quyền filesystem, network policy. | Host phải có quyền và trạng thái phù hợp; UI không bảo đảm. |

### Không dùng giá trị survey làm câu lệnh shell chưa kiểm soát

Ví dụ **không nên dùng**:

```yaml
- name: Ví dụ nguy hiểm, không sử dụng
  ansible.builtin.shell: "deploy-tool --release {{ release_id }}"
```

Đưa input trực tiếp vào chuỗi shell có nguy cơ diễn giải ký tự đặc biệt hoặc thực hiện tác động ngoài ý muốn. Nên dùng module Ansible khai báo trạng thái, tham số được tách rõ ràng, hoặc `ansible.builtin.command` với `argv` khi bắt buộc gọi một chương trình ngoài:

```yaml
- name: Minh họa cách truyền tham số không qua shell
  ansible.builtin.command:
    argv:
      - /usr/local/bin/deploy-tool
      - --release
      - "{{ release_id }}"
  changed_when: false
```

Lệnh trên **chỉ minh họa cấu trúc argv**, không phải task deployment hoàn chỉnh: `deploy-tool` phải tồn tại và `changed_when: false` chỉ phù hợp nếu đó là thao tác không làm thay đổi hệ thống. Nếu chương trình thực sự triển khai hoặc sửa tài nguyên, phải khai báo đúng `changed_when` và có cơ chế kiểm chứng; không che thay đổi bằng `false` để làm đẹp kết quả.

Dù dùng `argv`, giá trị vẫn cần được kiểm tra theo hợp đồng nghiệp vụ và chỉ được phép nhắm đến các tài nguyên hợp lệ.

### Không coi survey password là secret manager

Survey có thể có kiểu **Password**, hiển thị dưới dạng được che theo khả năng của UI. Nhưng khi giá trị đi vào playbook, một task có thể vô tình ghi nó vào log, file, command arguments hoặc kết quả lỗi. Với credential lâu dài hoặc production secret, ưu tiên **Controller Credentials**, secret management integration và Ansible Vault theo chính sách; dùng `no_log: true` ở tác vụ cần bảo vệ đầu ra.

Không nhập bí mật vào phần mô tả câu hỏi, default, tên job, nhãn release hoặc Git commit message. Lựa chọn kiểu Password chỉ làm thay đổi cách nhận/hiển thị; **không cấp quyền truy cập cũng không bảo đảm mọi downstream log đều đã được che**.

## 9. Survey cho workflow và sự khác biệt với Job Template

Một số hệ thống dùng **Workflow Job Template** để nối nhiều job: kiểm tra đầu vào, build, deploy staging, approval và triển khai production. Workflow có thể cũng cho phép survey hoặc extra vars ở thời điểm launch, nhưng **quy tắc truyền biến giữa các node**, Prompt on Launch ở từng template con, credentials và phạm vi inventory cần được kiểm tra trên phiên bản Controller đang dùng.

Không giả định rằng một survey ở workflow tự động cho phép tất cả node nhận mọi extra var hoặc rằng một node staging có quyền triển khai production. Nên thiết kế hợp đồng rõ cho từng bước:

- Node **validate** kiểm tra input và bảo đảm release/target có trong danh sách được phê duyệt.
- Node **staging** chỉ có inventory/credential staging.
- Node **approval** yêu cầu người được cấp quyền xác nhận trước thay đổi nhạy cảm.
- Node **production** dùng job template/inventory/credential production riêng, có policy và audit.

Khi chia sẻ biến từ workflow xuống job, kiểm tra **thực tế giá trị đã được chấp nhận và độ ưu tiên của nó**, không suy diễn dựa vào tên survey hay trường người dùng nhìn thấy.

## 10. Kiểm thử tình huống đầu vào và quyền truy cập

Một bộ kiểm thử đầu vào có thể được lập trước khi công khai Job Template:

| Ca thử | Input/điều kiện | Kỳ vọng |
| --- | --- | --- |
| **Hợp lệ** | `release_id=2026.12.01-rc1`, `deploy_region=hcm`. | Survey chấp nhận; `assert` pass; chạy trong inventory staging. |
| **Thiếu bắt buộc** | Không điền `release_id`. | UI yêu cầu nhập; nếu vẫn tới runtime, `assert` phải fail trước khi ghi file. |
| **Sai định dạng** | `release_id=../production`. | Regex từ chối, không chạy task ghi file. |
| **Ngoài allowlist** | `deploy_region=prod`. | Câu hỏi choice không cho chọn; nếu lọt runtime, `assert` fail. |
| **Biến ngoài survey** | Gửi `unexpected_override=yes` trong API khi Variables Prompt on Launch tắt. | Không được áp dụng; kiểm tra phản hồi và job input. |
| **Variables Prompt on Launch bật** | Gửi một biến ngoài survey bằng tài khoản được phép. | Kiểm tra input có được chấp nhận không và ảnh hưởng của extra vars precedence. |
| **Sai quyền** | Người không có quyền Launch Job Template. | Controller không cho khởi chạy job, độc lập với dữ liệu survey. |
| **Tài nguyên không được phép** | Thử thay inventory/credential production khi các Prompt on Launch này tắt. | Không được đổi resource của job bằng input launch; xác nhận phản hồi. |
| **Host lỗi** | SSH không kết nối được tới host staging. | Job báo `unreachable`; không đánh dấu là triển khai thành công. |
| **Chạy lại** | Cùng release, region và inventory. | Task `copy` thường `changed=0` nếu file đã đúng và không có tác động bên ngoài. |

Để kiểm thử API, hãy dùng **Controller staging**, tài khoản test và credential test, không dùng secret production. Cần xem kết quả ở cả API response và trạng thái job/host; không chỉ nhìn trạng thái request được chấp nhận.

## 11. Xử lý lỗi thường gặp

| Hiện tượng | Nguyên nhân cần kiểm tra | Hướng xử lý |
| --- | --- | --- |
| Khi Launch không xuất hiện survey | Survey chưa được bật, không có câu hỏi, hoặc Job Template chưa được lưu đúng. | Kiểm tra cấu hình Survey của đúng template và phiên bản UI. |
| Playbook báo `release_id is undefined` | Tên `variable` không khớp, câu hỏi tùy chọn bỏ trống hoặc survey chưa được kích hoạt. | So tên biến, Required và kết quả input đã nhận; thêm validation. |
| API gửi biến nhưng job không sử dụng | Key ngoài survey, Prompt on Launch cho Variables chưa bật, trường bị bỏ qua hoặc thứ tự biến khác. | Xem launch config, `ignored_fields`/response và job extra vars đã chấp nhận. |
| Biến inventory bị override ngoài dự kiến | Survey hoặc extra vars có độ ưu tiên cao hơn biến thông thường. | Đổi tên, thu hẹp quyền nhập, không cho arbitrary variables nếu không cần. |
| UI survey có lựa chọn hợp lệ nhưng job chạy trên host sai | Inventory, Limit hoặc Credential của template sai/cho prompt quá rộng. | Khóa inventory/credentials cho job, review nhóm host bằng `--list-hosts` và RBAC. |
| Job báo successful nhưng file không đúng | Task bị skip, sai `hosts`/`when`, sai đường dẫn hoặc test hậu điều kiện chưa có. | Thêm `stat`/`slurp`/`assert` hoặc test nghiệp vụ phù hợp. |
| Mật khẩu nhập qua survey xuất hiện ở log | Task in biến, lỗi module hoặc command arguments làm lộ giá trị. | Thu hồi/luân chuyển secret bị lộ, sửa task, dùng credential store và `no_log`. |
| Job được tạo nhưng không thể chạy | Thiếu credential, host unreachable, EE thiếu collection hoặc quyền thực thi. | Kiểm tra project sync, EE, inventory, SSH/`become` và quyền job. |
| Workflow survey có giá trị nhưng node khác không nhận | Cơ chế truyền extra vars, job template con hoặc policy prompt khác nhau. | Kiểm tra dữ liệu từng node và hợp đồng biến trong workflow. |

### Quan sát theo đúng nguyên nhân

Sự cố có thể nằm ở bốn tầng: **UI khảo sát**, **API/permission khi launch**, **variable precedence trong Ansible**, hoặc **trạng thái trên managed node**. Hãy cô lập tầng lỗi trước khi thay đổi survey hoặc mở rộng quyền. Bật Prompt on Launch cho mọi field thường **không phải cách sửa thích hợp** khi nguyên nhân là sai key, thiếu credentials hay lỗi playbook.

## 12. Checklist đưa Job Template có survey vào vận hành

- [ ] Project, Git revision, Playbook và Execution Environment đã được review.
- [ ] Inventory và Credential có phạm vi đúng môi trường, không cấp quyền rộng hơn mức cần thiết.
- [ ] Người được phép Launch và Modify được phân quyền theo vai trò thực tế.
- [ ] Survey chỉ hỏi những thông tin người vận hành được phép điều chỉnh.
- [ ] Tên biến survey rõ ràng, không vô tình ghi đè biến điều khiển quan trọng.
- [ ] Type, Required, choices, default và giới hạn đầu vào đã được kiểm tra.
- [ ] Khi không cần biến tùy ý, **Prompt on Launch cho Variables được tắt**.
- [ ] Những Prompt on Launch khác (inventory, credentials, limit, branch…) được xem xét riêng.
- [ ] Playbook dùng `assert`/allowlist/regex và từ chối input sai trước task thay đổi.
- [ ] Không đưa input trực tiếp vào shell command; không cho user tự quyết định phạm vi production chỉ bằng biến survey.
- [ ] Secret dùng Credential/Vault/secret manager theo chính sách; log và task được bảo vệ.
- [ ] API client kiểm tra trường bị bỏ qua, job ID, kết quả job và hậu điều kiện.
- [ ] Đã thử ca hợp lệ, ca thiếu, sai kiểu, sai quyền, biến ngoài survey và host unreachable.
- [ ] Đã xác minh trạng thái thực trên một host staging và lần chạy lại có idempotent trong phạm vi quản lý.
- [ ] Có audit trail, cơ chế approval và quy trình rollback phù hợp nếu triển khai ứng dụng thật.

**Điểm cần nhớ:** Survey cung cấp một hợp đồng đầu vào có câu hỏi rõ ràng; Prompt on Launch cho Variables mở thêm khả năng truyền extra vars tại thời điểm chạy; Controller quyết định **đầu vào nào được nhận**, còn Ansible xử lý **độ ưu tiên và hành vi của biến**. Cả hai cơ chế không thay thế phân quyền tài nguyên, quản lý bí mật và kiểm chứng trạng thái. Với các lớp kiểm soát đúng vị trí, đội DevOps có thể tái sử dụng Job Template để cấu hình nhiều máy nhất quán mà vẫn giữ được khả năng review, giới hạn rủi ro và theo dõi từng lần thực thi.

### Tài liệu chính thức

- [AWX User Guide — Job Templates, Surveys and Prompt on Launch](https://ansible.readthedocs.io/projects/awx/en/latest/userguide/job_templates.html)
- [AWX User Guide — Job details and launching jobs](https://ansible.readthedocs.io/projects/awx/en/latest/userguide/jobs.html)
- [AWX API Reference](https://ansible.readthedocs.io/projects/awx/en/latest/rest_api/)
- [Ansible — Using variables and variable precedence](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_variables.html)
- [Ansible — Understanding variable precedence](https://docs.ansible.com/projects/ansible/latest/reference_appendices/general_precedence.html)
- [Ansible — ansible.builtin.assert](https://docs.ansible.com/projects/ansible/latest/collections/ansible/builtin/assert_module.html)
- [Ansible — Check mode and diff mode](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_checkmode.html)
