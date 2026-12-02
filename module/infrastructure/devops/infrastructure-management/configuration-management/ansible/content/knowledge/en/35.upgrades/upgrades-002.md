# Đọc changelog, porting guide và vòng đời hỗ trợ trước nâng cấp

Nâng cấp Ansible không đơn thuần là chạy `pip install --upgrade ansible-core` hoặc cập nhật image trong AWX/Automation Controller. Một phiên bản mới có thể sửa lỗ hổng bảo mật, bổ sung module và cải thiện hiệu năng, nhưng cũng có thể **đổi cách diễn giải kết quả task, loại bỏ tham số đã deprecated, nâng yêu cầu Python hoặc thay đổi phiên bản collection**. Nếu nâng cấp mà chưa hiểu thay đổi, playbook vẫn đúng YAML nhưng cấu hình hạ tầng không còn hội tụ như trước.

Ba nguồn tài liệu cần đọc trước khi chấp thuận nâng cấp là:

1. **Changelog / release notes:** ghi những sửa lỗi, tính năng, thay đổi và deprecation xuất hiện trong từng bản phát hành.
2. **Porting guide:** chỉ ra thay đổi hành vi, breaking changes, tham số hoặc API phải sửa khi chuyển từ một phiên bản sang phiên bản khác.
3. **Vòng đời hỗ trợ (*release and maintenance lifecycle*):** cho biết phiên bản đang ở giai đoạn nhận bản vá thông thường, critical/security, hay đã hết hỗ trợ; đồng thời nêu dải Python, PowerShell và platform có thể dùng.

Bài thuộc chương **Nâng cấp** của lộ trình tự động hóa cấu hình hạ tầng bằng Ansible. Nội dung hướng dẫn phân tích cả `ansible-core`, gói cộng đồng `ansible`, collections/roles, runtime Python, execution environment (EE) và hệ thống mục tiêu; sau đó biến thông tin tài liệu thành **danh sách thay đổi, ma trận tương thích, bài kiểm thử, kế hoạch rollout và rollback**.

> **Mốc tham chiếu:** các ví dụ phiên bản/lifecycle trong bài được đối chiếu với tài liệu chính thức vào **01/12/2026**. Lịch phát hành có thể được điều chỉnh; luôn kiểm tra lại link chính thức ngay trước mỗi đợt nâng cấp. Không suy luận tình trạng hỗ trợ chỉ từ số phiên bản.

## 1. Trước tiên phải biết đang nâng cấp thành phần nào

Ansible ngày nay không phải một package duy nhất. Một hệ thống triển khai có thể kết hợp nhiều thành phần với lịch phát hành riêng.

| Thành phần | Ví dụ | Tại sao đọc tài liệu riêng? |
| --- | --- | --- |
| **`ansible-core`** | `2.21.x` → `2.22.x` | Engine, builtin modules/plugins, Python support, cách xử lý task và callback. |
| **Gói cộng đồng `ansible`** | `14.x` → `15.x` | Bao gồm `ansible-core` cùng bộ collection được chọn; mỗi major có thể nâng collection. |
| **Collections** | `community.general`, `ansible.posix`, `cisco.ios` | Module/plugin, schema, FQCN, phụ thuộc Python, `requires_ansible` và deprecations theo collection. |
| **Roles** | Role nội bộ hoặc lấy từ Galaxy/Git | Variables, defaults, handlers, điều kiện OS, nhiệm vụ cấu hình và hợp đồng của role. |
| **Execution Environment** | Image trong registry theo digest | Python, `ansible-core`, collections, thư viện OS và SSH client được đóng gói vào image. |
| **Phụ thuộc controller** | Python, `jinja2`, `cryptography`, `pywinrm` | Cách kết xuất template, kết nối, plugin và API phía máy điều khiển. |
| **Managed nodes** | Ubuntu/Debian, Rocky, Windows, router | Python/PowerShell, API, package manager, service, privilege escalation và compatibility của module. |

Ví dụ một job có thể dùng **AWX** với EE chứa `ansible-core` 2.21, collection `cisco.ios` do dự án cài riêng và kết nối tới router bằng `network_cli`. Nâng core lên 2.22 **không tự nâng collection được cài độc lập**, và cũng **không cài Python mới trên router hoặc máy Linux đích**.

### `ansible` khác `ansible-core` như thế nào?

- `ansible-core` chứa bộ máy thực thi, ngôn ngữ playbook, builtin modules và plugin nền tảng; người dùng chọn và cài các collection bổ sung.
- Gói `ansible` của cộng đồng kết hợp `ansible-core` với một bộ collections được chọn. Nó sử dụng **hệ phiên bản khác** so với `ansible-core`.

Ví dụ tại mốc tham chiếu, **Ansible 15** là gói cộng đồng dựa trên **ansible-core 2.22**. Không được nhầm “Ansible 15” với “ansible-core 2.15”; chúng không phải cùng một nhánh hoặc phép viết tắt của nhau.

```mermaid
flowchart TD
    A["Đề xuất nâng cấp Ansible"] --> B{"Đang thay thành phần nào?"}
    B --> C["ansible-core / engine"]
    B --> D["ansible community package"]
    B --> E["Collection / role"]
    B --> F["EE image / Python / OS"]
    C --> G["Core changelog + core porting guide"]
    D --> H["Community changelog + package porting guide"]
    E --> I["Collection changelog + requires_ansible"]
    F --> J["Image manifest + OS/Python support"]
    G --> K["Ma trận tương thích và regression tests"]
    H --> K
    I --> K
    J --> K
    K --> L["Staging, canary, kiểm chứng, rollout"]
```

## 2. Ba nguồn thông tin trả lời ba câu hỏi khác nhau

| Nguồn | Câu hỏi cần trả lời | Kết quả phải ghi nhận |
| --- | --- | --- |
| **Changelog** | Có những tính năng, bugfix, thay đổi hành vi và deprecation gì giữa hai phiên bản? | Danh sách thay đổi ảnh hưởng đến playbook/module/plugin đang dùng. |
| **Porting guide** | Muốn tương thích phiên bản mới thì phải sửa mã, tham số, biến hoặc quy trình nào? | Các tác vụ có owner, bằng chứng test và mức ưu tiên sửa. |
| **Release/maintenance lifecycle** | Phiên bản cũ/mới còn được hỗ trợ không? Python và platform có hợp lệ không? | Quyết định về deadline nâng cấp và những tổ hợp được phép chạy. |

Không nguồn nào thay thế hoàn toàn nguồn còn lại.

- **Đọc changelog mà bỏ qua porting guide:** có thể bỏ lỡ một thay đổi cần sửa code được giải thích đầy đủ trong hướng dẫn chuyển phiên bản.
- **Đọc porting guide mà không xem changelog:** có thể không biết một lỗi/module/plugin quan trọng đã được sửa ở bản patch sau.
- **Chỉ xem phiên bản “mới nhất”:** có thể chọn bản không tương thích với Python của control node hoặc collection được dùng.
- **Chỉ chạy syntax check:** không chứng minh module đã triển khai đúng tài nguyên, dịch vụ khỏe mạnh hoặc callback không làm lộ dữ liệu.

**Một thay đổi được đọc không đồng nghĩa đã được xử lý.** Hãy ghi lại thành một mục trong bảng tác động và một bài test cụ thể cho dự án.

## 3. Hiểu vòng đời hỗ trợ của Ansible

### 3.1. Các giai đoạn bảo trì của `ansible-core`

Theo chính sách cộng đồng, `ansible-core` duy trì mô hình hỗ trợ theo **ba nhánh phát hành** với mức độ sửa lỗi giảm dần:

1. **Giai đoạn mới nhất:** nhận sửa lỗi thông thường, sửa lỗi nghiêm trọng và bản vá bảo mật theo chính sách.
2. **Giai đoạn kế tiếp:** tập trung vào sửa lỗi nghiêm trọng và bảo mật.
3. **Giai đoạn cuối:** tập trung vào bản vá bảo mật.
4. **EOL (*end of life*):** không còn nhận bảo trì từ dự án cho nhánh đó.

Cần phân biệt:

- **General availability (GA):** bản chính thức đã được phát hành.
- **Critical fixes:** giai đoạn bảo trì có phạm vi giới hạn so với nhánh mới nhất.
- **Security-only:** chỉ còn sửa bảo mật theo chính sách công bố.
- **EOL:** bản cũ vẫn có thể chạy, nhưng không còn cam kết nhận bản vá; rủi ro CVE tăng.

Các tên giai đoạn trong bảng hỗ trợ đại diện cho **mốc chuyển trạng thái**, không phải lời hứa rằng mỗi vấn đề cụ thể đều có bản vá.

### 3.2. Ví dụ vòng đời tại 01/12/2026

Theo bảng chính thức **Releases and maintenance**:

| `ansible-core` | Giai đoạn tại mốc ví dụ | Mốc EOL công bố | Python control node |
| --- | --- | --- | --- |
| **2.22** | Nhánh GA mới (ra mắt 11/2026). | **05/2028** | **3.13–3.15** |
| **2.21** | Đã bước sang giai đoạn bảo trì critical từ 11/2026. | **11/2027** | **3.12–3.14** |
| **2.20** | Giai đoạn security từ 11/2026. | **05/2027** | **3.12–3.14** |
| **2.19** | EOL vào 11/2026. | **11/2026** | **3.11–3.13** |

Đây là **snapshot có ngày** chứ không phải bảng để dùng mãi về sau. Trước khi nâng cấp, phải xác nhận các mốc mới nhất trong [bảng vòng đời chính thức](https://docs.ansible.com/projects/ansible/latest/reference_appendices/release_and_maintenance.html).

**Hai kết luận quan trọng:**

- “2.19 vẫn thực thi được” **không có nghĩa** “2.19 tiếp tục được duy trì và nhận bản vá”.
- “2.22 mới hơn 2.21” **không có nghĩa** có thể dùng nguyên Python **3.12** trên controller. Bảng cho thấy core 2.22 **không hỗ trợ Python 3.12 trên control node**. Phải nâng runtime controller/EE hoặc chọn kế hoạch khác trước khi đổi core.

### 3.3. Python ở máy điều khiển khác Python ở máy đích

Đọc riêng hai cột support:

| Mặt kiểm tra | `ansible-core` 2.21 | `ansible-core` 2.22 |
| --- | --- | --- |
| **Python của control node** | 3.12–3.14 | 3.13–3.15 |
| **Python trên managed Linux target** | 3.9–3.14 | 3.9–3.15 |

Ví dụ **Python 3.13** trên control node là điểm chung để thử hai phiên bản core trong lab. Nhưng một managed node có Python **3.8** không được cả 2.21 lẫn 2.22 hỗ trợ theo bảng trên. Đừng khắc phục thiếu Python trên target bằng cách chỉ nâng Python bên trong EE: module Python trên Linux đích vẫn cần interpreter hợp lệ **trên đích**.

Với Windows, phải kiểm tra phiên bản Windows Server/PowerShell, connection plugin và tình trạng hỗ trợ chính thức của hệ điều hành. Với router/switch, phải kiểm tra collection và network OS; không giả định thiết bị mạng có Python giống Linux.

### 3.4. Gói cộng đồng có vòng đời riêng

Gói `ansible` cộng đồng **không theo cùng chu kỳ bảo trì ba nhánh** của core. Tại mốc ví dụ, tài liệu ghi:

- **Ansible 15.x:** nhánh cộng đồng hiện hành, dựa trên core **2.22**.
- **Ansible 14.x:** dựa trên core **2.21**, công bố mốc EOL **12/2026**.
- Các nhánh gói cộng đồng cũ hơn có thể đã hết hỗ trợ.

Khi nâng từ gói `ansible` 14 lên 15, cần đọc **cả package porting guide** lẫn **core 2.22 porting guide** và thay đổi trong **các collections** được cập nhật. Kế hoạch chỉ nâng core khác kế hoạch thay cả community package.

## 4. Cách đọc changelog có hệ thống

Changelog thường dài và chứa nhiều dòng không liên quan đến dự án. Thay vì đọc tuần tự rồi quên, hãy lọc theo **đường nâng cấp** và **thành phần đang dùng**.

### 4.1. Xác định dải phiên bản thật

Ví dụ:

```text
Hiện trạng: ansible-core 2.21.x
Dự kiến:   ansible-core 2.22.x
Không dùng: ansible community package, chỉ cài collections được chọn
Python controller: 3.13
EE: image có tag/digest đã lưu
Targets: Ubuntu 22.04/24.04 và một số network devices
```

Không đủ nếu chỉ viết “nâng Ansible”. Phải biết bản patch đang chạy, bản patch định dùng, nền tảng controller và các collections. Khi nâng qua nhiều nhánh (ví dụ 2.19 → 2.22), cần đọc **porting guide/changelog của từng bước trung gian**, không chỉ tài liệu bản cuối cùng.

### 4.2. Tìm các mục tác động cao

Ưu tiên đọc theo thứ tự:

1. **Breaking changes/behavior changes:** logic có thể cho kết quả khác dù syntax vẫn hợp lệ.
2. **Removed/deprecated APIs:** module, tham số, callback, filter hoặc connection settings bị đổi/loại bỏ.
3. **Security fixes:** thay đổi liên quan quyền, secret masking, logging, TLS hoặc kết nối.
4. **Requirements:** Python controller/target, PowerShell, Galaxy collections và thư viện hệ thống.
5. **Bug fixes:** sửa lỗi trùng với workaround dự án đang dùng; workaround cũ có thể không còn cần.
6. **New features:** tính năng mới hữu ích nhưng không bắt buộc phải dùng ngay.

Tập trung vào đúng module/FQCN và tính năng dự án sử dụng: `ansible.builtin.template`, `ansible.builtin.copy`, `community.general.*`, `cisco.ios.*`, `network_cli`, `Vault`, callbacks, Jinja2 hoặc plugin tùy chỉnh.

### 4.3. Ghi một bảng tác động thay vì ghi chú chung

| Mục phát hành | Đường mã bị ảnh hưởng | Rủi ro | Test/việc cần làm |
| --- | --- | --- | --- |
| Thay cách che secret trong callback. | Plugin xuất JSON log từ kết quả task. | Parser cũ đọc placeholder sai; log lọt dữ liệu nhạy cảm. | Test callback với token giả, schema dữ liệu và kết quả masked. |
| Tăng Python tối thiểu của control node. | EE/venv chạy Python 3.12. | Không cài/chạy được phiên bản mới. | Chuẩn bị EE Python 3.13 và thử mọi plugin. |
| Thay đổi collection resource module. | Role quản lý interface/router. | `merged`/`replaced` có thể tạo diff khác. | `rendered`, `gathered` và lab network riêng. |
| Thay đổi module/parameter deprecated. | Task gọi option cũ. | Warning hoặc thất bại khi nâng tiếp. | Tìm FQCN/parameter, sửa code, lint và integration test. |

Bảng trên là **phương pháp phân tích**, không khẳng định mọi dòng là thay đổi đã xảy ra ở core 2.22. Chỉ đưa một dòng thành **sự thật của release** sau khi đối chiếu nguồn phát hành tương ứng.

### 4.4. Đừng bỏ qua patch release

Porting guide thường nêu thay đổi khi chuyển **nhánh**; changelog từng bản patch ghi thêm lỗi được sửa, hồi quy, thay đổi ở plugin cụ thể và đôi khi các cảnh báo bổ sung. Nếu dùng `2.22.0` để test nhưng production định chạy một bản `2.22.z` mới hơn, cần đọc changelog trong khoảng đó và chạy regression trên **đúng patch sẽ deploy**.

Ví dụ thực tế: changelog của `ansible-core 2.22.1` ghi **ngày phát hành 30/11/2026**, và có bản sửa bảo mật liên quan việc xác thực tên collection trước khi sử dụng làm đường dẫn cài đặt trong `ansible-galaxy collection install` (CVE-2026-130644). Đây là loại thông tin **porting guide cấp nhánh không thay thế được**. Chi tiết và phạm vi bản vá phải được xem trong [changelog 2.22 chính thức](https://github.com/ansible/ansible/blob/stable-2.22/changelogs/CHANGELOG-v2.22.rst), không suy diễn rằng mọi bản 2.22 đều đã chứa fix.

Ngoài ra, version range như `ansible-core>=2.22,<2.23` có thể tự chọn patch mới khi tạo EE, khiến hai build từ cùng source ra môi trường khác nhau. Nếu yêu cầu tái lập, pin bản patch và image digest trong quy trình phát hành.

## 5. Cách đọc porting guide: từ “cảnh báo” thành thay đổi có thể kiểm chứng

Porting guide giúp trả lời: **“Tôi phải sửa gì nếu muốn cùng playbook chạy với bản mới?”**

### 5.1. Kiểm tra đúng loại guide

- **Core Porting Guides:** dành cho `ansible-core`, runtime, builtins, callbacks, plugin API, connection.
- **Ansible Community Package Porting Guides:** dành cho gói cộng đồng, gồm các collection được đóng gói và core tương ứng.
- **Collection release notes/CHANGELOG:** dành cho `cisco.ios`, `community.general`, `ansible.posix`, `ansible.windows`, v.v.
- **Vendor/product guides:** dành cho AWX, Automation Controller, Galaxy, Automation Hub, EE builder và sản phẩm chạy job nếu chính chúng được nâng.

Không coi guide của core là đủ để bảo đảm collection bên ngoài tương thích.

### 5.2. Ví dụ thực tế: core 2.21 → 2.22 thay cơ chế masking

Porting guide của **ansible-core 2.22** mô tả cơ chế che các secret đã đăng ký trong output của Ansible. Ví dụ dữ liệu được giải mã từ Vault và các option nhạy cảm có thể hiển thị dưới dạng:

```text
$REDACTED$
```

Đây là thay đổi đáng chú ý vì:

- Giá trị thật vẫn được task sử dụng; **che output không mã hóa biến runtime**.
- Custom callback hoặc script từng chờ chuỗi `VALUE_SPECIFIED_IN_NO_LOG_PARAMETER` cần được xem lại.
- Trường kết quả trước đây là số có thể thành **chuỗi** trong output khi trùng một secret đã đăng ký, ảnh hưởng chương trình phân tích JSON hoặc log.
- Callback tự viết chuyển dữ liệu ra file/HTTP phải kiểm soát thêm những trường **ngoài `result.result`** khi ghi qua kênh không đi qua `Display`.
- `ANSIBLE_DEBUG=1` hoặc persistent connection logging của network devices vẫn có thể lộ dữ liệu; masking không phải đảm bảo mọi log đều an toàn.

**Cách chuyển thông tin guide thành test:**

1. Xác định các callback, log forwarder và job wrapper đang đọc Ansible task result.
2. Chạy core cũ và core mới với **secret giả**, không dùng credential production.
3. So sánh schema và giá trị của các trường đã được masking; không so raw JSON toàn bộ vì thời gian/task IDs có thể khác.
4. Đảm bảo callback không lỗi kiểu dữ liệu và không tự viết lại token rõ ra file.
5. Giữ `no_log: true` và `diff: false` trên task nhạy cảm, ngay cả khi core mới che thêm secret.

Một guide như vậy cho thấy **bản nâng cấp có thể tác động hệ thống quan sát/logging**, dù task cấu hình file vẫn chạy thành công.

### 5.3. Phân biệt deprecated, removed và behavior changed

| Thuật ngữ | Ý nghĩa | Đối sách |
| --- | --- | --- |
| **Deprecated** | Tính năng vẫn có thể hoạt động nhưng được lên kế hoạch bỏ/đổi ở bản sau. | Ghi deadline, sửa sớm, test trước khi bản bị loại bỏ. |
| **Removed** | Tên API/module/parameter không còn được hỗ trợ. | Tìm phương án thay thế và sửa trước khi chạy bản mới. |
| **Behavior changed** | Cú pháp vẫn đúng nhưng cách tính hoặc kết quả có thể khác. | Regression test dựa trên **hậu điều kiện**, không chỉ syntax. |
| **New requirement** | Tăng Python, collection, backend hoặc system dependency. | Xác nhận compatibility matrix, chuẩn bị runtime và target. |
| **Bug fix** | Sửa cách hoạt động trước đây bị xem là lỗi. | Xem workaround cũ có cần gỡ hay không; chạy test tránh double-fix. |

**Không tự cho rằng deprecation warning là “vô hại”.** Nó thường là khoảng thời gian quý giá để cập nhật playbook trước bản phá tương thích. Đồng thời, **không tùy tiện thay đổi logic chỉ để tắt warning** khi chưa hiểu hành vi mới.

## 6. Lập ma trận tương thích trước khi nâng cấp

Ma trận tối thiểu nên bao phủ:

| Trục | Câu hỏi |
| --- | --- |
| **`ansible-core`** | Phiên bản cũ/mới có chính thức hỗ trợ và còn bảo trì không? |
| **Python trên controller/EE** | Interpreter có thuộc dải được hỗ trợ của bản core mới? |
| **Python trên Linux target** | Module Python có chạy được trên các máy Debian/Ubuntu/RHEL hiện có? |
| **Collection** | `requires_ansible`, changelog, phiên bản module, dependency Python có phù hợp không? |
| **Network OS/Windows** | Plugin và PowerShell, firmware/API được collection hỗ trợ? |
| **Custom plugins** | Callback, lookup/filter, action, inventory plugin có phụ thuộc API bị đổi? |
| **Credential/Vault** | Cách nạp secret, callback, masking và Vault ID hoạt động như kỳ vọng? |
| **AWX/Controller & EE** | Platform hỗ trợ image mới? Runtime có đủ interpreter, collections và credential mounts? |
| **Inventory và scope** | `--limit`, group/host vars và dynamic inventory có còn kết quả như cũ? |

### 6.1. Ví dụ ma trận cho core 2.21 → 2.22

| Test cell | Core | Python controller | Target | Mục đích |
| --- | --- | --- | --- | --- |
| B1 — baseline | 2.21.x | 3.13 | Ubuntu lab với Python hỗ trợ | Đo hành vi đã đạt. |
| C1 — candidate | 2.22.x | 3.13 | Cùng snapshot Ubuntu lab | So thay đổi core. |
| B2 — baseline | 2.21.x | 3.13 | Network lab + collection đã pin | So cấu hình `rendered`/`gathered` và kết nối. |
| C2 — candidate | 2.22.x | 3.13 | Cùng network lab, cùng collection | Phát hiện plugin/module regression. |
| C3 — callback | 2.22.x | 3.13 | Host lab có secret giả | Kiểm tra masking, callback và logging. |

Đây là **kế hoạch test**, không phải kết quả test đã chạy. Cần bổ sung các tổ hợp OS/collection thực tế mà dự án cam kết hỗ trợ.

**Điểm quan trọng:** tăng số lượng matrix cells không có ích nếu chúng dùng cùng image/host nhưng chỉ đổi nhãn. Mỗi ô phải xác nhận **phiên bản thật** của Ansible, Python, collection và OS.

### 6.2. Phụ thuộc collection không tự nâng theo core

Một collection cài thủ công bằng `ansible-galaxy collection install` **không tự được nâng** chỉ vì `ansible-core` được nâng. Tùy cách cài đặt, nó còn có thể nằm ở path khác giữa venv, EE và tài khoản chạy CI.

Ví dụ file pin cho dự án:

```yaml
---
collections:
  - name: ansible.posix
    version: "2.1.0"
```

Phiên bản trong ví dụ chỉ là một cách mô tả pin; **phải kiểm tra bản đó tồn tại, còn được hỗ trợ và có `requires_ansible` phù hợp** trước khi dùng. Khi chuyển sang collection phiên bản mới, đọc **changelog của chính collection**, không gộp thay đổi vào “nâng core” rồi bỏ qua.

```bash
ansible-galaxy collection list
ansible-doc ansible.posix.sysctl
ansible-galaxy collection install -r requirements.yml
```

Trong môi trường CI/EE, pin trong một source of truth và xây lại image từ cấu hình đã review. Lưu image digest sau build; một tag mutable như `latest` không đủ để truy vết kết quả.

## 7. Thực hành lab: so sánh hai nhánh `ansible-core` mà không ghi đè môi trường

Để kiểm tra khả năng nạp playbook và hành vi với **core 2.21** và **2.22**, dùng hai virtual environment riêng trên Linux/WSL có **Python 3.13**. Bài lab chỉ dùng `ansible.builtin` và tạo một file trong `/tmp` trên **localhost của lab**, không yêu cầu credential production.

Cấu trúc:

```text
ansible-upgrade-lab/
├── inventory.ini
├── configure.yml
├── verify.yml
├── .venv-core-221/
└── .venv-core-222/
```

Các thư mục `.venv-*` là môi trường tạo cục bộ, **không commit vào Git**. Giữ file playbook và inventory giống hệt giữa hai lượt thử; dùng đường lệnh tuyệt đối/tương đối tới binary của từng venv thay vì để `PATH` chọn nhầm Ansible.

### 7.1. Tạo hai runtime riêng

```bash
python3.13 -m venv .venv-core-221
python3.13 -m venv .venv-core-222

.venv-core-221/bin/python -m pip install 'ansible-core==2.21.0'
.venv-core-222/bin/python -m pip install 'ansible-core==2.22.0'

.venv-core-221/bin/ansible --version
.venv-core-222/bin/ansible --version
```

Đây là ví dụ chọn bản `.0` để người học thấy khác biệt giữa **hai nhánh**. Trong thực tế, nên dùng **patch cụ thể đã được đánh giá và công bố trong kế hoạch nâng cấp**, không mặc định bản `.0` là phiên bản đáng triển khai nhất. Nếu kho package nội bộ không có phiên bản được chọn, chọn bản patch đã được xác minh và ghi lại trong test matrix.

**Không cài đè core 2.22 lên venv đang dùng production**. Hai venv riêng tránh kết quả bị nhiễm do nâng/hạ trực tiếp dependency giữa hai lần chạy. Nếu dùng EE, nên có **hai image có digest riêng** thay vì hai venv.

### 7.2. Inventory lab cục bộ

**`inventory.ini`**:

```ini
[lab]
localhost ansible_connection=local
```

Bằng `connection=local`, task chạy trên chính máy lab nơi gọi Ansible. Nếu gọi từ container EE, localhost nằm **trong container**, không phải host chạy Docker/Podman. Ví dụ này nhằm kiểm tra engine và builtin module trên môi trường dễ tái lập; không thay thế việc thử SSH, `become` hay collection trong một môi trường gần production.

### 7.3. Playbook cấu hình một tài nguyên đơn giản

**`configure.yml`**:

```yaml
---
- name: Kiểm tra hành vi core khi quản lý file lab
  hosts: lab
  gather_facts: false

  vars:
    banner_path: /tmp/ansible-upgrade-banner.txt
    banner_text: "Managed by Ansible upgrade lab"

  tasks:
    - name: Tạo file banner và quyền truy cập khai báo
      ansible.builtin.copy:
        dest: "{{ banner_path }}"
        content: "{{ banner_text }}\n"
        mode: "0644"
```

Nếu host đã có banner đúng nội dung, lần chạy sau phải không có thay đổi cần thiết; nếu file bị sửa thủ công, Ansible sẽ hội tụ lại. Đây là hành vi phải xác minh, không chỉ tin vào `changed` của lượt đầu.

### 7.4. Playbook verify độc lập với implementation

**`verify.yml`**:

```yaml
---
- name: Kiểm chứng đầu ra của cả hai nhánh core
  hosts: lab
  gather_facts: false

  tasks:
    - name: Đọc metadata banner
      ansible.builtin.stat:
        path: /tmp/ansible-upgrade-banner.txt
      register: banner_stat

    - name: Xác nhận banner là file thường với mode 0644
      ansible.builtin.assert:
        that:
          - banner_stat.stat.exists | default(false)
          - banner_stat.stat.isreg | default(false)
          - banner_stat.stat.mode | default('') == '0644'
        fail_msg: "Banner không tồn tại hoặc sai loại/mode"

    - name: Đọc nội dung banner tại nơi thực thi
      ansible.builtin.slurp:
        src: /tmp/ansible-upgrade-banner.txt
      register: banner_content

    - name: Kiểm tra nội dung đúng hợp đồng
      ansible.builtin.assert:
        that:
          - (banner_content.content | b64decode) == 'Managed by Ansible upgrade lab\n'
        fail_msg: "Nội dung file không đạt yêu cầu"

    - name: Dự báo lần chạy lặp lại
      ansible.builtin.copy:
        dest: /tmp/ansible-upgrade-banner.txt
        content: "Managed by Ansible upgrade lab\n"
        mode: "0644"
      check_mode: true
      register: banner_idempotence

    - name: Không có thay đổi không cần thiết khi chạy lại
      ansible.builtin.assert:
        that:
          - not banner_idempotence.changed
        fail_msg: "File chưa hội tụ hoàn toàn"
```

`stat`/`slurp` đọc file thật; `assert` xác nhận các điều kiện nghiệm thu đã định nghĩa. Dữ liệu kiểm tra ở `verify.yml` được viết độc lập với biến `banner_text` của `configure.yml`, giảm nguy cơ cả deploy và verify cùng đọc một giá trị sai rồi vẫn báo pass.

### 7.5. Thực hiện baseline rồi candidate

```bash
# Nhánh cũ - syntax
.venv-core-221/bin/ansible-playbook -i inventory.ini configure.yml --syntax-check
.venv-core-221/bin/ansible-playbook -i inventory.ini verify.yml --syntax-check

# Xác nhận phạm vi host, không suy luận từ tên playbook
.venv-core-221/bin/ansible-playbook -i inventory.ini configure.yml --list-hosts

# Nhánh cũ - chạy thật và xác nhận
.venv-core-221/bin/ansible-playbook -i inventory.ini configure.yml
.venv-core-221/bin/ansible-playbook -i inventory.ini verify.yml

# Nhánh mới - syntax và chạy thật
.venv-core-222/bin/ansible-playbook -i inventory.ini configure.yml --syntax-check
.venv-core-222/bin/ansible-playbook -i inventory.ini verify.yml --syntax-check
.venv-core-222/bin/ansible-playbook -i inventory.ini configure.yml --list-hosts

.venv-core-222/bin/ansible-playbook -i inventory.ini configure.yml
.venv-core-222/bin/ansible-playbook -i inventory.ini verify.yml

# Lặp lại bằng nhánh mới, kiểm tra không phát sinh thay đổi ngoài dự kiến
.venv-core-222/bin/ansible-playbook -i inventory.ini configure.yml
.venv-core-222/bin/ansible-playbook -i inventory.ini verify.yml
```

**Giới hạn quan trọng của lab:** lượt baseline có thể tạo file, còn candidate chỉ thấy file đã đúng; vì vậy các lệnh này chủ yếu kiểm tra **compatibility và idempotency của trạng thái đã hội tụ**, **không phải phép đo benchmark tốc độ triển khai công bằng** và không so được đường “fresh install” của hai core.

Nếu muốn kiểm thử hai nhánh cùng **trạng thái ban đầu**, hãy tạo hai VM/container lab độc lập hoặc khôi phục **cùng snapshot** trước mỗi lượt. Khi đánh giá upgrade thật, cần chạy role/collection cùng inventory staging và kiểm tra đủ hậu điều kiện chứ không chỉ một file mẫu.

### 7.6. So sánh kết quả hợp lý

| Điều cần so | Được coi là đạt khi… |
| --- | --- |
| Syntax | Cả hai runtime nạp được playbook/collections cần thiết. |
| Host selection | Cùng số host, cùng inventory, không lọt production. |
| Correctness | Sau deploy, file/module/service đạt điều kiện nghiệm thu. |
| Idempotency | Lần chạy tiếp theo không có thay đổi không cần thiết. |
| Secrets | Chỉ dùng dữ liệu giả trong lab; callbacks/logs không lộ dữ liệu nhạy cảm. |
| Warnings | Mọi deprecation mới được phân loại; có owner và deadline sửa. |
| Stability | Không tăng `failed`/`unreachable`/timeout trong môi trường tương đương. |

Với playbook thực, nên thêm `ansible-lint` và Molecule/`ansible-test` phù hợp; kiểm tra nhiều OS, package, service, API và network devices. `--check --diff` hữu ích để dự báo thay đổi nhưng **không mô phỏng toàn bộ tác động**, đặc biệt khi có migration, handler, API hay job bất đồng bộ.

## 8. Quy trình nâng cấp thực tế theo từng chặng

Một quy trình an toàn nên tách rõ **chuẩn bị**, **kiểm chứng**, **thay runtime** và **rollback**:

```mermaid
flowchart TD
    A["Kiểm kê version / host / collections / EE"] --> B["Đọc lifecycle + changelog + porting guide"]
    B --> C{"Compatibility matrix đạt?"}
    C -->|Không| D["Giải quyết Python / collection / OS trước"]
    D --> C
    C -->|Có| E["Build candidate trong venv/EE riêng"]
    E --> F["Syntax, lint, unit, integration, security tests"]
    F --> G{"Hậu điều kiện và idempotency đạt?"}
    G -->|Không| H["Sửa / giữ baseline"]
    G -->|Có| I["Staging: full inventory, health và rollback rehearsal"]
    I --> J{"Staging đạt tiêu chí?"}
    J -->|Không| H
    J -->|Có| K["Canary / batch production có phê duyệt"]
    K --> L{"Health và drift đạt?"}
    L -->|Không| M["Dừng rollout, khôi phục runtime đã duyệt"]
    L -->|Có| N["Ghi nhận version, digest, kết quả và lịch bảo trì"]
```

### Bước 1 — Chụp hiện trạng

Trên **control node hoặc trong EE đang chạy thật**:

```bash
ansible --version
python3 --version
ansible-galaxy collection list
ansible-config dump --only-changed
```

Các lệnh trên giúp biết runtime, nhưng chỉ chính xác khi chạy trong **đúng môi trường của job**. Nếu AWX chạy trong EE, `ansible --version` trên laptop không chứng minh phiên bản job AWX sử dụng. Với EE, lưu image digest; với Python venv, lưu package inventory, pin và nền tảng OS.

Có thể ghi thông tin trong hồ sơ nâng cấp:

```yaml
---
upgrade_plan:
  component: ansible-core
  baseline: "2.21.x"
  candidate: "2.22.x"
  controller_python: "3.13"
  ee_image_digest: "REPLACE_WITH_ACTUAL_SHA256_DIGEST"
  target_inventory: "staging"
  owner: "platform-team"
  rollback_asset: "baseline EE image retained in registry"
```

Đây là **mẫu hồ sơ kế hoạch**, không phải Ansible config hoặc image có thật. Giữ thông tin này trong hệ thống change management/CI phù hợp; không đưa credential vào hồ sơ.

### Bước 2 — Ghi bảng tương thích trước khi build

Kiểm tra dải Python của core, dependencies Python/OS của collections, runtime trên managed nodes, đường SSH/WinRM/network_cli, API/hệ thống phụ thuộc và policy Controller. **Không cố “cho qua” một tổ hợp unsupported bằng cách tắt warning**.

### Bước 3 — Xây runtime riêng và giữ baseline

- Với venv: tạo venv mới theo Python và bản core đã pin; không sửa venv production tại chỗ.
- Với EE: build image candidate mới, lưu SBOM/manifest và image digest; không ghi đè tag mà job đang chạy nếu chưa kiểm tra.
- Với community package: ghi cả phiên bản `ansible` lẫn core/collection thực tế.
- Với Galaxy collection: ghi `requirements.yml` và xác minh `requires_ansible` của các collection đã chọn.

### Bước 4 — Test chức năng và hành vi

Thực hiện ít nhất:

1. `--syntax-check` trên các playbook dùng trong production.
2. `ansible-lint` theo rule/profile đã được duyệt.
3. Unit/integration tests cho custom plugins và roles.
4. Converge trên staging, kiểm chứng file/package/service/API sau chạy.
5. Idempotency khi chạy lại cùng input.
6. Test mật khẩu Vault, callback logs, secret masking và `no_log` với dữ liệu giả.
7. Kết nối SSH/WinRM/network_cli, quyền `become`, dynamic inventory và các host yếu/khác OS.
8. Kiểm tra failure/rollback: một host unreachable, một task lỗi, một phiên bản collection không tương thích.

**Không dùng exit code 0 làm bằng chứng duy nhất.** Job có thể chạy thành công nhưng config sai hoặc task cần thiết bị skip. Bài verify phải kiểm tra độc lập trạng thái thực.

### Bước 5 — Rollout theo phạm vi

Trong staging, chạy inventory tương đương production, dùng `--limit`/`serial` và số fork có kiểm soát, đo memory/CPU của EE và thông lượng. Ở production, bắt đầu từ canary và tiếp tục sau khi health/SLO đạt trong thời gian quan sát đã định.

Không thay đồng thời core, toàn bộ collections, base OS và playbook lớn khi có thể tách từng bước. Nếu bắt buộc nâng đồng thời do support constraints, tăng phạm vi test và giữ bản phát hành đồng bộ có thể phục hồi.

### Bước 6 — Rollback có điều kiện

Rollback Ansible runtime có thể là trỏ job về **EE digest cũ**, chọn lại venv/automation worker cũ, hoặc khôi phục package versions đã pin. Tuy nhiên:

- **Chuyển về engine cũ không tự hoàn tác** cấu hình mà engine mới đã thay đổi trên managed nodes.
- Collection mới có thể đã tạo dữ liệu/schema/resource mà collection cũ không còn hiểu.
- Secrets, API token, fact cache, host inventory và config đã đổi không tự quay về.
- Một nâng cấp có migration của AWX/Controller hoặc database có thể không tương thích ngược; phải theo tài liệu sản phẩm và backup/restore riêng.

Vì vậy, cần hai đường: **runtime rollback** (đưa Ansible controller về bản cũ) và **configuration/service recovery** (khôi phục trạng thái target hoặc ứng dụng) nếu playbook đã thay đổi hạ tầng thật.

## 9. Đọc vòng đời theo hướng quản trị rủi ro bảo mật

Số phiên bản không chỉ nói về tính năng. Một nhánh đã EOL có thể chứa lỗ hổng chưa được sửa; với Ansible, hậu quả ảnh hưởng tới việc lưu credential, kết nối SSH, WinRM/API và cấu hình hàng loạt máy.

Dùng bảng theo dõi:

| Hạng mục | Ví dụ cần ghi | Người chịu trách nhiệm |
| --- | --- | --- |
| Mốc EOL của core/community | Phiên bản và tháng/ngày công bố trong support matrix. | Platform/DevOps. |
| Rủi ro CVE | Bản vá có trong patch mới hay không? | Security + Platform. |
| Phạm vi bị ảnh hưởng | EE nào, project nào, job template nào, bao nhiêu target. | Automation owner. |
| Trở ngại tương thích | Python, collection, host OS, callback, custom plugin. | Owners của dependency. |
| Ngày thử nghiệm | Kết quả syntax/integration/idempotency/security. | QA/DevOps. |
| Kế hoạch triển khai | Staging, canary, maintenance window, approval. | Operations. |
| Phục hồi | EE image cũ, snapshot và phương án kiểm chứng. | Incident/Operations. |

**Không trì hoãn vô hạn** nâng cấp chỉ vì bản cũ vẫn chạy. Đồng thời, cũng **không nâng vội** một nhánh mới nếu controller Python, collections và quyền truy cập chưa đáp ứng yêu cầu. Chọn phiên bản được hỗ trợ **và** phù hợp thực tế, có thời hạn xử lý phần không tương thích.

Một đợt nâng patch nhằm sửa CVE cũng cần đọc changelog patch, xác nhận dependencies, chạy regression và có đường rollback. Với sự cố bảo mật nghiêm trọng, thời gian kiểm thử có thể được điều chỉnh theo chính sách ứng cứu; không bỏ qua kiểm soát credential và tác động lên nhiều host.

## 10. Các tình huống lỗi nâng cấp thường gặp

| Triệu chứng | Nơi xem đầu tiên | Hướng xử lý |
| --- | --- | --- |
| Không cài được core mới bằng pip | Python controller ngoài dải hỗ trợ hoặc dependency conflict. | Đọc support matrix và yêu cầu Python; tạo venv/EE hợp lệ. |
| `couldn't resolve module/action` | Collection bị thiếu, FQCN đổi, path khác. | `ansible-galaxy collection list`, changelog/porting guide của collection. |
| Syntax pass nhưng task trả kết quả khác | Behavior change, module arg hoặc collection phiên bản mới. | So `before`/`after`, hậu điều kiện, module docs và changelog. |
| Callback JSON parser lỗi khi nâng core 2.22 | Giá trị được masking đổi sang `$REDACTED$` hoặc schema do callback thay đổi. | Đọc porting guide, sửa callback/parser, test bằng secret giả. |
| Controller chạy được nhưng module remote lỗi | Python target, `become`, package hoặc OS chưa hỗ trợ. | Đọc controller-vs-target support, kiểm tra interpreter trên managed node. |
| Network playbook thay diff/lệnh | Collection/network OS hoặc resource model thay đổi. | `rendered`/`gathered`, backup và thử trên lab tương ứng. |
| CI pass nhưng AWX job lỗi | EE image, mount, credentials hoặc phiên bản runtime khác. | So đúng image digest, inventory, project revision và job logs. |
| Cùng version label nhưng hành vi khác | Tag EE được ghi đè, dependency version range hoặc Galaxy path khác. | Ghi image digest và dependencies thực tế; build reproducible. |
| Warning deprecation kéo dài | Không có owner hoặc deadline trước phiên bản loại bỏ. | Chuyển warning thành backlog/test và chặn release gần removal. |
| Rollback engine xong nhưng service vẫn lỗi | Config/data trên target đã bị sửa bởi version mới. | Điều tra thay đổi hạ tầng, dùng playbook khôi phục/snapshot theo chính sách. |

## 11. Những nhầm lẫn cần tránh

**“Changelog chỉ có tính năng mới, không cần đọc nếu playbook cũ vẫn chạy.”** Không đúng. Changelog còn ghi bugfix, security fix, deprecation, thay đổi API và điều kiện phụ thuộc.

**“Porting guide của core đã bao phủ mọi collection.”** Không đúng. Collections có vòng đời, changelog và `requires_ansible` riêng; package cộng đồng còn kết hợp nhiều collection.

**“Cài gói `ansible` 15 tương đương cài `ansible-core` 15.”** Không đúng. Ansible 15 dựa trên core 2.22 ở thời điểm tham chiếu.

**“Python trong EE mới là đủ, managed nodes không cần kiểm tra.”** Không đúng. Module chạy qua SSH trên Linux target thường cần Python tương thích ở target.

**“Bản cũ còn chạy thì chắc chắn còn nhận bản vá.”** Không đúng. Sau EOL, phần mềm có thể chạy nhưng không được cộng đồng bảo trì.

**“Nâng core tự nâng collection đã cài thủ công.”** Không đúng. Cần quản lý Galaxy requirements và kiểm tra phiên bản thực trong đúng runtime.

**“Chỉ cần `--syntax-check` là có thể rollout.”** Không đúng. Syntax không kiểm chứng kết nối, idempotency, hậu điều kiện, health dịch vụ hay callback.

**“Rollback EE image sẽ hoàn tác mọi thay đổi trên host.”** Không đúng. Đó là rollback môi trường điều khiển, không phải phục hồi dữ liệu/cấu hình đã ghi.

**“Bản mới luôn an toàn hơn chỉ vì mới nhất.”** Không đủ cơ sở. Phải xét security maintenance và compatibility của toàn stack; khi bản mới cần nâng Python/OS, có thể phải làm từng chặng.

## 12. Checklist trước khi phê duyệt nâng cấp

- [ ] Biết rõ nâng **`ansible-core`**, gói `ansible`, collection, role, Python, EE hay platform nào.
- [ ] Ghi chính xác phiên bản baseline và candidate, gồm patch, Git revision và EE image digest.
- [ ] Đọc changelog trong **toàn bộ khoảng phiên bản** sẽ đi qua, không chỉ bản cuối.
- [ ] Đọc đúng core/package/collection **porting guide** và liệt kê breaking changes.
- [ ] Kiểm tra deprecations, ngày removal, thay đổi FQCN/module/parameter và custom plugin API.
- [ ] Xem vòng đời **GA/critical/security/EOL** của các nhánh trước khi quyết định.
- [ ] Xác minh Python **control node** và Python **managed node** là hai yêu cầu khác nhau.
- [ ] Kiểm tra collection `requires_ansible`, system libs, network OS/PowerShell và phụ thuộc target.
- [ ] Không dùng version ranges/tag mutable không kiểm soát nếu cần reproducibility.
- [ ] Có test syntax, lint, integration, converge, verify, idempotency và failure/rollback.
- [ ] Với core 2.22+, test callback/log/parser/secret masking bằng dữ liệu giả.
- [ ] Inventory, Vault IDs, credentials, permission và network routes được giữ đúng phạm vi.
- [ ] Có môi trường staging và canary đại diện, bao gồm các OS/host quan trọng.
- [ ] Có baseline runtime còn được lưu, cùng quy trình khôi phục **trạng thái target** nếu cần.
- [ ] Có owner xử lý từng điểm không tương thích và quyết định GO/HOLD/REJECT rõ ràng.
- [ ] Ghi lại kết quả test, artifacts đã che secret và thông tin phiên bản triển khai thực tế.

**Kết luận:** nâng cấp Ansible an toàn bắt đầu bằng **đọc đúng tài liệu cho đúng thành phần**. Changelog cho biết điều gì đã thay đổi; porting guide chỉ ra điều gì cần sửa; vòng đời hỗ trợ cho biết khi nào phải nâng và những môi trường nào còn được bảo trì. Khi những nguồn này được chuyển thành **ma trận tương thích, bài kiểm chứng hành vi, kế hoạch triển khai theo đợt và phương án khôi phục**, đội DevOps mới có cơ sở nâng cấp engine, collections và execution environments mà không làm giảm độ nhất quán của hạ tầng.

### Tài liệu chính thức

- [Ansible — Releases and maintenance: core/community lifecycle, support matrix](https://docs.ansible.com/projects/ansible/latest/reference_appendices/release_and_maintenance.html)
- [Ansible — ansible-core 2.22 changelog, gồm các bản patch](https://github.com/ansible/ansible/blob/stable-2.22/changelogs/CHANGELOG-v2.22.rst)
- [Ansible — Community Ansible 15 changelog](https://github.com/ansible-community/ansible-build-data/blob/main/15/CHANGELOG-v15.md)
- [Ansible — Ansible Core Porting Guides](https://docs.ansible.com/projects/ansible/latest/porting_guides/core_porting_guides.html)
- [Ansible — ansible-core 2.22 Porting Guide](https://docs.ansible.com/projects/ansible-core/2.22/porting_guides/porting_guide_core_2.22.html)
- [Ansible — Community Package Porting Guides](https://docs.ansible.com/projects/ansible/latest/porting_guides/porting_guides.html)
- [Ansible — Ansible 15 Porting Guide](https://docs.ansible.com/projects/ansible/latest/porting_guides/porting_guide_15.html)
- [Ansible — Installing collections and requirements.yml](https://docs.ansible.com/projects/ansible/latest/collections_guide/collections_installing.html)
- [Ansible — Check mode and diff mode](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_checkmode.html)
- [Ansible — Variable precedence](https://docs.ansible.com/projects/ansible/latest/reference_appendices/general_precedence.html)
- [Ansible — Ansible Vault](https://docs.ansible.com/projects/ansible/latest/vault_guide/index.html)
