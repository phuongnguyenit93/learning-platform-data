# Đánh giá nguồn gốc, bảo trì và chất lượng nội dung bên thứ ba

## 1. Vì sao phải đánh giá collection trước khi dùng?

Ansible giúp quản trị hạ tầng nhất quán bằng inventory, playbook, modules, variables và Jinja2. Để không phải viết lại mọi thao tác, người vận hành có thể sử dụng **collections** do cộng đồng, nhà cung cấp sản phẩm hoặc tổ chức bên ngoài phát hành. Một collection có thể cung cấp modules, roles, lookup/filter plugins, inventory plugins và các thành phần mở rộng khác. Đây là cách mở rộng khả năng tự động hóa rất hiệu quả, nhưng cũng tạo ra **phụ thuộc vào mã và quy trình phát hành của bên thứ ba**.

Ví dụ, một nhóm DevOps muốn dùng collection quản lý thiết bị mạng để cấu hình hàng trăm máy. Nếu collection bị bỏ bảo trì, dùng API đã hết hỗ trợ hoặc vô tình thay đổi thiết bị ngoài phạm vi dự kiến, rủi ro không chỉ nằm ở một task: toàn bộ playbook triển khai có thể mất tính ổn định. Ngược lại, một collection được kiểm soát nguồn gốc, tương thích phiên bản và kiểm thử có thể giúp triển khai nhanh, nhất quán và dễ truy vết hơn.

Trong module `DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE`, bài học này giúp bạn:

- Phân biệt **nguồn phát hành**, **đơn vị bảo trì** và **chứng cứ xác thực** của collection.
- Đánh giá sức khỏe dự án qua release, changelog, issue, lịch sử sửa lỗi, tài liệu và kiểm thử.
- Kiểm tra tương thích với `ansible-core`, Python, nền tảng được quản lý và dependencies.
- Lập tiêu chí chấp nhận/từ chối dựa trên rủi ro, thay vì chỉ dựa vào lượt tải hoặc số sao.
- Cố định phiên bản trong `requirements.yml`, kiểm tra nội dung và thử nghiệm trên môi trường hạn chế trước khi đưa vào vận hành.

> **Nguyên tắc trọng tâm:** Collection cài đặt thành công chưa chứng minh collection đáng tin hoặc phù hợp với hệ thống. Cần đánh giá cả **nguồn gốc → bảo trì → tính tương thích → hành vi thực tế → cách vận hành phiên bản**.

## 2. Collection đến từ đâu và chạy ở đâu?

Một collection thường được nhận diện bằng **FQCN** (`Fully Qualified Collection Name`) dạng `namespace.collection`, chẳng hạn `community.general`. Module trong collection được gọi bằng tên đầy đủ như `community.general.ini_file`. Tên namespace cho biết cách định danh trong hệ sinh thái Ansible, nhưng **không tự chứng minh độ an toàn** hoặc mức hỗ trợ thương mại.

| Kênh nhận collection | Điều cần kiểm tra | Điều không được mặc định suy ra |
| --- | --- | --- |
| [Ansible Galaxy](https://galaxy.ansible.com/) | Namespace, trang phát hành, bản phát hành, repo, tài liệu, đơn vị duy trì và dependencies | Có trên Galaxy đồng nghĩa đã qua kiểm toán bảo mật |
| Automation Hub do tổ chức/nhà cung cấp sử dụng | Nguồn lưu trữ, cơ chế kiểm duyệt nội dung, danh mục được phê duyệt, chính sách hỗ trợ và chữ ký nếu có | Mọi collection trong hub đều phù hợp với mọi phiên bản và môi trường |
| Git repository hoặc tarball cung cấp trực tiếp | Chủ sở hữu repo, commit/tag, cách build, hash của artifact, nơi tải và quyền truy cập | URL hoặc tên tag đủ đảm bảo artifact không bị thay thế |
| Registry/mirror nội bộ | Người phê duyệt, phiên bản đã kiểm thử, dấu vết nhập artifact, cơ chế kiểm soát quyền và cập nhật | Bản mirror tự động nhận được sửa lỗi mới hoặc đã loại bỏ mọi rủi ro nguồn gốc |

Một collection có thể được cài vào **máy điều khiển Ansible** hoặc **execution environment**, rồi được dùng khi chạy playbook trên các máy đích. Mức độ rủi ro phụ thuộc loại plugin:

- **Modules** có thể thực thi trên managed node, tùy module, loại kết nối và cơ chế Ansible; tác vụ cấu hình có thể chạy với `become: true`.
- **Lookup, filter, action, inventory và một số plugin khác** có thể thực thi trên controller hoặc execution environment, nơi có thể truy cập token, credential, inventory và dữ liệu CI/CD.
- Một collection có thể thêm **dependencies** tới các collections khác hoặc thư viện Python/API SDK. Cần kiểm tra cả chuỗi phụ thuộc.

Vì vậy, không nên chỉ hỏi “collection có làm đúng chức năng không?”, mà còn phải hỏi “**mã nào sẽ chạy, chạy ở đâu, với quyền gì và tiếp xúc dữ liệu nào?**”.

## 3. Lần theo chuỗi nguồn gốc của một bản phát hành

Quy trình đánh giá nên nối được các mắt xích:

```text
Tác giả / tổ chức chịu trách nhiệm
          |
          v
Repository nguồn + lịch sử thay đổi
          |
          v
Commit / tag / release được công bố
          |
          v
Artifact collection trên registry / hub
          |
          v
Phiên bản được cài trên controller / execution environment
          |
          v
Playbook / inventory thực sự sử dụng artifact đó
```

Mỗi mắt xích cung cấp một loại bằng chứng khác nhau:

| Câu hỏi | Bằng chứng nên thu thập | Dấu hiệu cần điều tra |
| --- | --- | --- |
| Ai chịu trách nhiệm? | Tổ chức phát hành, website chính thức, danh sách maintainers, chính sách bảo mật | Tài khoản không rõ danh tính, tên gần giống collection nổi tiếng |
| Mã nguồn thực tế ở đâu? | Link repository trên trang collection, lịch sử commit, cấu trúc source | Link hỏng, repo mới chuyển chủ mà không giải thích |
| Artifact có tương ứng bản phát hành? | Version, tag/release, metadata, manifest/hash hoặc chữ ký nếu được cung cấp | Tag/version không khớp, artifact lấy từ nguồn không xác định |
| Ai có quyền phát hành? | Quy trình release, tài khoản/nhóm phụ trách, quy tắc phê duyệt | Phát hành từ tài khoản cá nhân đã bỏ hoạt động |
| Phiên bản nào đang chạy? | `requirements.yml`, danh sách collections đã cài, image digest hoặc thông tin build môi trường | Nhiều môi trường tự dùng phiên bản “latest” khác nhau |

### Phân biệt tính toàn vẹn, tính xác thực và độ an toàn

Ba khái niệm này không thay thế cho nhau:

1. **Tính toàn vẹn:** nội dung artifact có thay đổi so với bản ghi/hash hoặc manifest được kiểm tra hay không.
2. **Tính xác thực nguồn:** artifact hoặc manifest có được xác nhận bởi khóa/chủ thể mà tổ chức thật sự tin cậy hay không.
3. **Độ an toàn và phù hợp:** code có lỗ hổng, hành vi ngoài dự kiến, phụ thuộc rủi ro hoặc không đáp ứng chính sách vận hành hay không.

Hash đối chiếu với một giá trị lấy **cùng một nguồn không đáng tin** chưa đủ chứng minh nguồn gốc. Chữ ký hợp lệ chứng minh quan hệ với một khóa ký đã tin cậy, nhưng **không** chứng minh code không có lỗi. Việc cài đặt thành công cũng không thay thế kiểm tra bảo mật hay kiểm thử thực tế.

## 4. Đọc metadata trước khi tin tưởng collection

Các collection thường có metadata khi phát triển trong `galaxy.yml`; sau khi được đóng gói sẽ có metadata phân phối, ví dụ `MANIFEST.json`. File `meta/runtime.yml` có thể nêu yêu cầu phiên bản `ansible-core` và thông tin chuyển hướng plugin.

Ví dụ **minh họa**, không đại diện cho một collection có thật:

```yaml
# galaxy.yml của một collection giả định
namespace: example_team
name: network_config
version: 1.4.2
readme: README.md
authors:
  - Example Team
description: Modules and roles for managing network configuration
license:
  - Apache-2.0
repository: https://example.invalid/example-team/network-config
issues: https://example.invalid/example-team/network-config/issues
dependencies:
  ansible.netcommon: ">=6.0.0,<8.0.0"
```

```yaml
# meta/runtime.yml của cùng ví dụ giả định
requires_ansible: ">=2.18.0"
```

Đọc các trường theo mục đích:

- `namespace`, `name`, `version`: định danh bản phát hành; đối chiếu với bản dự kiến trong `requirements.yml`.
- `repository`, `issues`, `authors`: điểm bắt đầu để kiểm tra người chịu trách nhiệm, cách nhận báo lỗi và khả năng liên hệ.
- `license` hoặc `license_file`: căn cứ để rà soát quyền sử dụng, sửa đổi và phân phối theo chính sách của tổ chức.
- `dependencies`: các collection phụ thuộc và khoảng phiên bản được chấp nhận; mỗi phụ thuộc lại cần được cân nhắc theo mức rủi ro.
- `requires_ansible` trong `meta/runtime.yml`: khai báo khả năng tương thích tối thiểu hoặc khoảng hỗ trợ `ansible-core`; phải so với phiên bản đang chạy trong CI/CD và production.

**Lưu ý:** Có metadata đúng định dạng chưa chắc dự án được bảo trì tốt hoặc tuyên bố tương thích đã được kiểm thử đầy đủ. Tùy phiên bản, một module còn có thể yêu cầu Python library, SDK, binary hoặc API cụ thể trên controller hay managed node. Hãy đọc yêu cầu của **đúng module/plugin sẽ dùng**, không chỉ README cấp collection.

## 5. Đánh giá tình trạng bảo trì

Collection chất lượng cần có đường đi rõ ràng từ lỗi được báo cáo đến bản sửa lỗi được phát hành. Khi xem repository và trang phát hành, đối chiếu các dấu hiệu:

| Tín hiệu | Cách đánh giá có ích | Cách diễn giải sai cần tránh |
| --- | --- | --- |
| **Release và changelog** | Thời điểm phát hành, nội dung thay đổi, sửa lỗi, thông báo breaking changes | Càng nhiều release càng an toàn; hoặc ít release luôn là bỏ bảo trì |
| **Issue và pull request** | Lỗi quan trọng có người phản hồi và được xử lý; issue nghiêm trọng có hướng khắc phục | Đếm tổng issue rồi kết luận dự án kém |
| **Maintainers** | Có nhóm hoặc cá nhân còn hoạt động, cách tiếp nhận thay đổi và kế hoạch duy trì | Một repo được nhiều người gắn sao có bảo đảm hỗ trợ |
| **CI và test trên các phiên bản** | Workflow chạy thường xuyên, kết quả gần đây, ma trận phiên bản phù hợp | Có badge xanh là mọi môi trường production đều an toàn |
| **Chính sách hỗ trợ** | Phiên bản còn nhận bản vá, quy trình công bố bảo mật, kênh liên hệ | Bản cũ có thể dùng mãi vì từng chạy ổn định |
| **Lịch sử thay đổi tương thích** | Thay đổi API, Python, `ansible-core`, module đã bị deprecated/removed | Nâng minor/major luôn tương thích ngược |

Không có ngưỡng “bao nhiêu ngày chưa commit là bỏ bảo trì” phù hợp cho mọi dự án. Một collection ít thay đổi vì chức năng ổn định có thể đáng tin hơn dự án thay code liên tục nhưng thiếu review. Tuy nhiên, nếu công nghệ phụ thuộc thay đổi nhanh mà collection không có sửa lỗi lâu ngày, rủi ro sẽ tăng.

### Câu hỏi cần trả lời bằng bằng chứng

1. Phiên bản định sử dụng có changelog hoặc release notes rõ không? Có thay đổi phá vỡ API không?
2. Maintainer có phản hồi các lỗi liên quan trực tiếp đến module mà đội ngũ sẽ dùng không?
3. Có báo cáo lỗ hổng chưa khắc phục, dependency hết hỗ trợ hoặc cảnh báo deprecation không?
4. Chính sách phiên bản, lịch hỗ trợ và điều kiện tương thích có được mô tả không?
5. Có người trong nhóm đủ năng lực vận hành khi maintainer ngừng hỗ trợ không?

Khi không tìm được bằng chứng, ghi **“chưa xác minh”** thay vì tự chấm điểm tốt. Nếu phụ thuộc ảnh hưởng cấu hình mạng, IAM, firewall hoặc secrets, thiếu bằng chứng quan trọng có thể là lý do dừng phê duyệt.

## 6. Đánh giá chất lượng triển khai và tài liệu

Collection có thể cài đặt được nhưng vẫn tạo playbook khó bảo trì. Hãy xem **đúng modules/roles/plugins dự định sử dụng** theo các tiêu chí:

| Nhóm | Điểm cần xem | Hậu quả nếu bỏ qua |
| --- | --- | --- |
| Tài liệu | Ví dụ playbook, đầy đủ options, mặc định, return values, supported platforms | Dùng sai tham số hoặc không xử lý lỗi được |
| Tính khai báo | Idempotence, `changed_when` phù hợp, check mode, diff mode | Chạy lại vẫn thay đổi hệ thống hoặc gây downtime |
| Xử lý lỗi | Thông báo lỗi hữu ích, xử lý timeout/retry, trạng thái trả về hợp lý | Khó chẩn đoán lỗi khi chạy trên hàng trăm host |
| Mã nguồn | Sử dụng module API đúng, tránh lệnh shell không cần thiết, kiểm soát đầu vào | Dễ có lỗi vận hành hoặc injection |
| Kiểm thử | `ansible-test sanity`, unit test, integration test, CI trên bản `ansible-core` dự định dùng | Lỗi API chỉ phát hiện khi production chạy |
| Tương thích | Python version, hệ điều hành, thiết bị, SDK, credentials, quyền truy cập | Chạy được ở localhost nhưng hỏng trên target |
| Secrets và logs | `no_log` cho thông tin nhạy cảm, không in token, quyền tối thiểu | Lộ mật khẩu hoặc token trong output/CI |

### Ví dụ kiểm tra tài liệu của một module

Giả sử nhóm đang xem xét `community.general.ini_file`. Sau khi cài đúng collection và phiên bản được duyệt:

```bash
ansible --version
ansible-galaxy collection list
ansible-doc -t module community.general.ini_file
```

Kết quả `ansible-doc` cho biết mô tả, tham số, ví dụ và khả năng hỗ trợ của module. Đọc tài liệu giúp chọn đúng module, nhưng nên tiếp tục kiểm tra trên phiên bản `ansible-core` và môi trường thực tế mà nhóm sử dụng. Luôn tham chiếu module bằng **FQCN** trong playbook để tránh nhầm plugin trùng tên từ collection khác.

### Kiểm thử mã nguồn collection

Trong repository nguồn của collection có cấu trúc phù hợp, công cụ `ansible-test` có thể dùng để kiểm tra:

```bash
# Chạy từ thư mục gốc của collection có đường dẫn dạng
# .../ansible_collections/<namespace>/<collection>/
ansible-test sanity --docker
ansible-test units --docker
ansible-test integration --docker
```

Các lệnh này dành cho **đánh giá nguồn hoặc pipeline phát triển collection**; không có nghĩa collection đã cài luôn có đủ source test, và integration tests có thể cần dịch vụ/credentials riêng. Hãy đọc nội dung test trước khi chạy, dùng môi trường cô lập và chỉ chạy những bộ phù hợp. Với người tiêu thụ collection, xem lịch sử kết quả CI và tự chạy các **bài kiểm thử chấp nhận playbook** trên hạ tầng thử nghiệm thường thiết thực hơn.

## 7. Đánh giá rủi ro bảo mật và chuỗi cung ứng

Những câu hỏi bảo mật cần gắn với **đường chạy của code**:

- Module/role có thay đổi firewall, IAM, tài khoản, file cấu hình hoặc lưu lượng mạng với quyền quản trị không?
- Lookup/filter/inventory/action plugin có chạy trên controller nơi chứa inventory, SSH keys hoặc secret manager credentials không?
- Collection có gọi API bên ngoài, tải file lúc chạy, chạy mã tùy ý, thực hiện shell command hoặc thực thi dependency khác không?
- Logs, callbacks hoặc module output có thể tiết lộ token/mật khẩu không?
- Có lỗ hổng công khai, sự cố khóa ký, tài khoản phát hành bị chiếm quyền hoặc bản release bị thu hồi không?

### Xác minh collection khi nhà phân phối có hỗ trợ chữ ký

Ansible hỗ trợ xác minh chữ ký GPG của **`MANIFEST.json`** khi máy chủ phân phối cung cấp chữ ký và tổ chức đã thiết lập keyring tin cậy. Ví dụ cú pháp:

```bash
# Chỉ dùng khi có keyring tin cậy và nguồn phát hành hỗ trợ ký
ansible-galaxy collection verify example_team.network_config \
  --keyring ~/.ansible/pubring.kbx
```

Lệnh trên dùng tên collection **giả định** và không thể chạy nguyên xi nếu collection không tồn tại. Khi thực hành, thay bằng FQCN được chọn và kiểm tra tài liệu nhà phân phối để biết có chữ ký hay không. **Không phải Galaxy server nào cũng hỗ trợ ký collections**. Khóa công khai phải được xác nhận từ kênh đáng tin cậy, không chỉ tải cùng trang với artifact rồi mặc nhiên tin khóa đó.

Nếu có chính sách bắt buộc chữ ký, cấu hình số chữ ký hợp lệ tối thiểu thay vì chấp nhận trường hợp không có chữ ký. Tài liệu Ansible mô tả lựa chọn `--required-valid-signature-count`; tùy chọn `+1` hoặc `+all` yêu cầu thất bại nếu không tìm được đủ chữ ký. Khi không có chữ ký, chọn cơ chế kiểm soát thay thế như registry nội bộ, artifact được phê duyệt, hash đã ghi nhận từ nguồn độc lập và kiểm tra nguồn/CI; **đừng báo cáo rằng đã xác thực danh tính nhà phát hành bằng GPG**.

Xác minh chữ ký, hash hoặc nội dung cài đặt không thay thế rà soát mã nguồn, kiểm tra dependencies, thử nghiệm hành vi và giám sát lỗ hổng. Không nên vô hiệu hóa kiểm tra TLS hay chữ ký chỉ để “cài cho chạy được”.

## 8. Cố định phiên bản và tái lập môi trường

Một playbook sử dụng các modules từ collection bên thứ ba cần ghi rõ **phiên bản đã kiểm thử**. Nếu mỗi lần chạy pipeline lại tải phiên bản mới nhất, kết quả có thể thay đổi dù playbook không được sửa.

Ví dụ `requirements.yml` cho collection công khai có thật `community.general` với **phiên bản minh họa 10.7.0**, không hàm ý đây là bản mới nhất hoặc bản phù hợp với mọi `ansible-core`:

```yaml
---
collections:
  - name: community.general
    version: "==10.7.0"
    source: https://galaxy.ansible.com
```

Thử cài trong thư mục collection riêng của dự án:

```bash
ansible-galaxy collection install -r requirements.yml -p ./collections
ansible-galaxy collection list -p ./collections
```

Đối chiếu danh sách collection thực tế với bản đã phê duyệt; `ansible-galaxy` có thể cài thêm **các collection dependencies**. Phiên bản gốc được chốt không tự động cố định tất cả dependencies nếu chúng được mô tả bằng khoảng phiên bản. Muốn tái lập môi trường đầy đủ, cần kiểm soát cả **đồ thị phụ thuộc**, phiên bản `ansible-core`, Python/SDK, hệ điều hành và image/container runtime.

**Điểm cần nhớ:** `requirements.yml` không phải lockfile toàn diện tương đương cơ chế khóa băm của một số trình quản lý gói khác. Hãy ghi nhận danh sách phiên bản cài thực tế, lưu bản phát hành đã kiểm chứng hoặc tạo execution environment được kiểm soát; khi cần độ tái lập cao, quản lý cả digest của image và artifact.

Ansible cũng có lệnh tải collection và dependencies để phục vụ triển khai offline:

```bash
ansible-galaxy collection download -r requirements.yml
```

Sau khi tải, lưu danh sách artifact, nguồn lấy, thời điểm phê duyệt và hash vào hồ sơ kiểm soát của tổ chức. Khi cài từ tarball hoặc nguồn trực tiếp, khả năng xác minh dựa trên server có thể khác so với cài theo FQCN từ Galaxy; cần chọn cách đối chiếu thích hợp với nguồn thực tế.

### Bài thử chấp nhận nhỏ trên localhost

Sau khi đảm bảo `community.general` ở phiên bản tương thích, tạo `probe_collection.yml`:

```yaml
---
- name: Kiểm thử module bên thứ ba trong môi trường cô lập
  hosts: localhost
  connection: local
  gather_facts: false
  tasks:
    - name: Ghi cấu hình minh họa vào file tạm
      community.general.ini_file:
        path: /tmp/ansible_collection_probe.ini
        section: service
        option: listen_port
        value: "8080"
        mode: "0600"
      register: ini_result

    - name: Quan sát trạng thái thay đổi
      ansible.builtin.debug:
        msg: "changed={{ ini_result.changed }}"
```

Chạy trên **máy thử nghiệm Linux**, nơi `/tmp/ansible_collection_probe.ini` là file có thể dùng cho thí nghiệm:

```bash
ansible-playbook -i 'localhost,' probe_collection.yml --syntax-check
ansible-playbook -i 'localhost,' probe_collection.yml --check --diff
ansible-playbook -i 'localhost,' probe_collection.yml
ansible-playbook -i 'localhost,' probe_collection.yml
```

Lần thực thi đầu có thể tạo hoặc điều chỉnh file; nếu dữ liệu đã giống yêu cầu thì module không cần thay đổi. Lần chạy thực tế kế tiếp **kỳ vọng** báo `changed: false` khi file đã ở trạng thái mong muốn. Đây là kiểm thử idempotence cho **một thao tác**, không đủ chứng minh toàn bộ collection idempotent. `--check` và `--diff` chỉ phản ánh khả năng hỗ trợ và hành vi của module liên quan; không coi check mode là bảo đảm hoàn toàn rằng mọi thay đổi production đều đã được mô phỏng.

Với modules chỉnh sửa tài nguyên cloud, thiết bị mạng hoặc tài khoản, thay ví dụ localhost bằng môi trường staging có dữ liệu và quyền phù hợp; cần kiểm tra các kịch bản lỗi, chạy lại, timeout, rollback và kết quả khi tài nguyên đã tồn tại.

## 9. Ma trận chấm điểm và tiêu chí chặn

Nhóm DevOps có thể dùng ma trận **đề xuất nội bộ** dưới đây để so sánh ứng viên. Đây không phải hệ thống chứng nhận chính thức của Ansible; hãy điều chỉnh trọng số theo mức ảnh hưởng tới hạ tầng.

| Tiêu chí | Điểm tối đa | Dấu hiệu đạt điểm cao |
| --- | ---: | --- |
| **Nguồn gốc và khả năng truy vết** | 25 | Nhà phát hành rõ, repo chính chủ, phiên bản/artifact truy vết được, bằng chứng phát hành đáng tin |
| **Bảo trì và phản ứng với lỗi** | 20 | Changelog có ích, maintainer còn hoạt động, xử lý lỗi nghiêm trọng và cập nhật dependency |
| **Chất lượng mã, docs và tests** | 25 | Module có tài liệu rõ, CI/sanity/unit/integration phù hợp, idempotence và xử lý lỗi ổn định |
| **Tương thích và dependencies** | 20 | `requires_ansible` phù hợp, hỗ trợ hệ điều hành/SDK/API đích, phụ thuộc được kiểm soát |
| **Vận hành và quản trị thay đổi** | 10 | Có người phụ trách nội bộ, pin phiên bản, thử nghiệm staging, kế hoạch nâng cấp/rollback |
| **Tổng** | **100** | |

Ngưỡng tham khảo: **từ 80** có thể xem xét phê duyệt nếu vượt tất cả tiêu chí bắt buộc; **65–79** chỉ cho phép thử nghiệm hạn chế và cần giảm rủi ro; **dưới 65** chưa nên đưa vào production. Điểm số không được dùng để vượt qua các **điều kiện chặn**.

Các trường hợp **không phê duyệt** dù điểm tổng cao:

1. Không thể xác minh nguồn phát hành hoặc phát hiện artifact/namespace có dấu hiệu giả mạo.
2. Có lỗ hổng nghiêm trọng liên quan đến cách dùng dự kiến mà chưa có biện pháp khắc phục/chấp nhận rủi ro phù hợp.
3. Không đáp ứng phiên bản `ansible-core`, nền tảng hay API cần sử dụng và chưa có phương án tương thích đã kiểm thử.
4. Giấy phép hoặc chính sách tổ chức không cho phép sử dụng.
5. Collection cần quyền hoặc quyền truy cập secrets không thể giới hạn ở mức chấp nhận được.

### Ví dụ đánh giá hai ứng viên giả định

Đội hạ tầng cần tự động hóa cấu hình firewall:

| Tiêu chí | Collection A | Collection B |
| --- | ---: | ---: |
| Nguồn gốc / 25 | 23 | 8 |
| Bảo trì / 20 | 18 | 4 |
| Chất lượng / 25 | 21 | 9 |
| Tương thích / 20 | 18 | 8 |
| Vận hành / 10 | 8 | 3 |
| **Tổng / 100** | **88** | **32** |

Đây là **dữ liệu minh họa**, không đánh giá dự án thực. Collection A có nguồn và lịch sử phát hành đối chiếu được, test chạy trên phiên bản yêu cầu và đã vượt kiểm thử staging. Collection B có source không rõ, thiếu release notes và modules không có test liên quan. A có thể được đưa vào vòng phê duyệt tiếp theo nếu không có điều kiện chặn; B nên bị loại hoặc yêu cầu bổ sung bằng chứng trước khi cân nhắc.

Đặc biệt, điểm “nhiều lượt tải” hoặc “nhiều sao” có thể là tín hiệu về độ phổ biến, **không phải tiêu chí quyết định tính an toàn**.

## 10. Quy trình đưa collection vào môi trường vận hành

### Bước 1 — Xác định nhu cầu và bề mặt rủi ro

Viết rõ: module/role/plugin nào cần dùng, thao tác sẽ thay đổi tài nguyên nào, số lượng host, quyền cần cấp, dữ liệu nhạy cảm có thể tiếp cận, môi trường chạy controller và phiên bản `ansible-core`.

### Bước 2 — Thu thập bằng chứng trước khi cài

Lưu FQCN, trang Galaxy/Hub, repository chính thức, người bảo trì, license, changelog, ngày và phiên bản release được xem xét, tình trạng issue bảo mật, `galaxy.yml`, `meta/runtime.yml`, dependencies và kết quả CI. Phân biệt bằng chứng **đã xác minh** với phần **chưa có thông tin**.

### Bước 3 — Kiểm tra nguồn và chọn artifact

So khớp phiên bản với tag/release, áp dụng cơ chế hash/chữ ký khi có, dùng registry hoặc mirror được tổ chức phê duyệt. Không bỏ qua bước này chỉ vì artifact có tên FQCN hợp lệ. Ghi nhận người hoặc nhóm quyết định chấp nhận rủi ro.

### Bước 4 — Thử nghiệm trong phạm vi hạn chế

Dùng `requirements.yml` và execution environment ổn định. Đọc tài liệu bằng `ansible-doc`, chạy `--syntax-check`, `--check --diff` khi được hỗ trợ, sau đó chạy thử trên host/tài khoản staging có quyền tối thiểu. Kiểm tra thay đổi thực tế, kết quả khi chạy lại, tình huống lỗi và rollback. Không đưa credentials production vào bộ thử nghiệm.

### Bước 5 — Phê duyệt và đưa vào pipeline

Ghi rõ phiên bản hoặc artifact digest, các dependencies, kết quả kiểm thử, owner nội bộ và chính sách cập nhật. Pipeline chỉ lấy artifact đã được phê duyệt. Nếu cần vận hành offline hoặc giảm rủi ro biến động nguồn ngoài, có thể phân phối thông qua kho nội bộ sau khi kiểm tra.

### Bước 6 — Theo dõi và xét duyệt lại

Theo dõi bản vá mới, advisory bảo mật, thay đổi `ansible-core`/SDK/API và tình trạng maintainers. Khi nâng cấp, đọc changelog và thử lại staging trước khi đổi phiên bản. Nếu xuất hiện sự cố chuỗi cung ứng, tạm dừng nhập bản mới, xác định phiên bản chịu ảnh hưởng, thu hồi credential liên quan nếu cần và chuyển sang artifact an toàn đã kiểm chứng.

```mermaid
flowchart TD
    A[Đề xuất collection] --> B[Kiểm tra nguồn và metadata]
    B --> C{Vượt điều kiện chặn?}
    C -- Không --> X[Từ chối hoặc yêu cầu bằng chứng]
    C -- Có --> D[Đánh giá bảo trì và chất lượng]
    D --> E[Chốt artifact và dependencies]
    E --> F[Kiểm thử trên staging]
    F --> G{Đạt tiêu chí chấp nhận?}
    G -- Không --> H[Khắc phục hoặc đổi ứng viên]
    H --> D
    G -- Có --> I[Phê duyệt và pin phiên bản]
    I --> J[Giám sát và xét duyệt nâng cấp]
```

## 11. Mẫu hồ sơ đánh giá có thể áp dụng ngay

Với mỗi collection được đề xuất, tạo một bản ghi tối thiểu:

```yaml
# Ví dụ hồ sơ kiểm soát nội bộ, KHÔNG phải cấu hình Ansible Galaxy
collection_review:
  fqcn: "example_team.network_config"
  version: "1.4.2"
  distribution: "internal-reviewed-hub"
  upstream_repository: "https://example.invalid/example-team/network-config"
  artifact_sha256: "<gia-tri-sha256-da-xac-minh>"
  owner: "team-devops"
  approved_for:
    - "staging"
  ansible_core_tested:
    - "2.18.x"
  platforms_tested:
    - "linux-controller"
    - "network-device-lab"
  score: 88
  blockers: []
  evidence:
    - "release-notes"
    - "compatibility-matrix"
    - "ci-results"
    - "staging-test-report"
  rollback: "restore previously approved execution environment"
  review_state: "example-only"
```

Trong hồ sơ thật, thay toàn bộ giá trị giả định bằng đường dẫn, mã phiên bản và bằng chứng đã thu thập. Nếu không có bằng chứng hash/chữ ký tin cậy, cần ghi rõ “chưa xác minh”, không điền hash mẫu. Hồ sơ nên có liên kết đến kết quả kiểm thử, người phê duyệt, ngày đánh giá và thời điểm cần xét lại theo chính sách của đội.

## 12. Bài tập thực hành và câu hỏi tự đánh giá

**Bài tập 1 — Đánh giá một collection dùng thật:** Chọn collection phù hợp với chức năng cần tự động hóa (ví dụ file cấu hình, mạng hoặc cloud). Tìm trang phát hành chính thức, source repo, `license`, `dependencies` và `requires_ansible`. Nêu rõ ít nhất ba bằng chứng có thể xác minh cùng hai điểm còn thiếu.

**Bài tập 2 — Kiểm tra khả năng tái lập:** Tạo `requirements.yml` với phiên bản chính xác đã chọn; chạy `ansible-galaxy collection install -r requirements.yml -p ./collections` trên máy thử nghiệm. Dùng `ansible-galaxy collection list -p ./collections` ghi lại các phiên bản thực tế, đặc biệt là dependencies. So sánh hai lần dựng môi trường xem có gì thay đổi.

**Bài tập 3 — Kiểm tra hành vi:** Dùng một module cụ thể để chạy `--syntax-check`, `--check --diff` và chạy thật trên môi trường thử nghiệm. Kiểm tra idempotence bằng lần chạy thứ hai, đồng thời ghi nhận thông tin lỗi và cách khôi phục nếu xảy ra thất bại.

**Bài tập 4 — Quyết định theo bằng chứng:** Giả định hai ứng viên có cùng tính năng, một ứng viên được bảo trì tốt nhưng thiếu hỗ trợ nền tảng đích, ứng viên còn lại tương thích nhưng repo không rõ tác giả. Áp dụng điều kiện chặn rồi nêu cách giải quyết, thay vì lấy tổng điểm để mặc nhiên duyệt một trong hai.

**Câu hỏi tự đánh giá:**

1. Vì sao việc tìm thấy collection trên Galaxy chưa đủ chứng minh tính an toàn?
2. Chữ ký hợp lệ của `MANIFEST.json` đảm bảo điều gì và chưa đảm bảo điều gì?
3. Phân biệt `dependencies` trong `galaxy.yml` và `requires_ansible` trong `meta/runtime.yml`.
4. Vì sao pin phiên bản collection ở `requirements.yml` chưa đảm bảo mọi máy đều có bộ dependencies giống hệt nhau?
5. Những dấu hiệu nào khiến bạn dừng phê duyệt dù collection có nhiều lượt tải?
6. Khi một collection yêu cầu credential quản trị cloud, bạn phải kiểm tra code chạy ở controller hay managed node như thế nào?

## 13. Những nguyên tắc cần ghi nhớ

Đánh giá nội dung Ansible bên thứ ba là một phần của **quản lý chuỗi cung ứng phần mềm và kiểm soát thay đổi hạ tầng**. Chọn collection dựa trên bằng chứng về nguồn phát hành, mức bảo trì, chất lượng code/tài liệu, tương thích kỹ thuật và kết quả kiểm thử đúng môi trường. Kiểm soát versions/dependencies, áp dụng quyền tối thiểu và lưu hồ sơ phê duyệt trước khi đưa vào production. Sau khi triển khai, tiếp tục theo dõi bảo mật và thay đổi upstream để duy trì khả năng vận hành nhất quán trên nhiều máy.

### Tài liệu chính thức để tra cứu

- [Ansible: Installing collections và requirements.yml](https://docs.ansible.com/projects/ansible/latest/collections_guide/collections_installing.html)
- [Ansible: Verifying collections, manifest và chữ ký](https://docs.ansible.com/projects/ansible/latest/collections_guide/collections_verifying.html)
- [Ansible: Collection structure và metadata](https://docs.ansible.com/projects/ansible/latest/dev_guide/developing_collections_structure.html)
- [Ansible: Testing collections bằng ansible-test](https://docs.ansible.com/projects/ansible/latest/dev_guide/developing_collections_testing.html)
- [Ansible: Downloading collections cho môi trường offline](https://docs.ansible.com/projects/ansible/latest/collections_guide/collections_downloading.html)
- [Ansible Galaxy: Community.General — ví dụ collection cộng đồng](https://galaxy.ansible.com/community/general)
