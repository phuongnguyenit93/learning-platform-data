# Kiểm tra nội dung mở rộng bằng `ansible-test` theo loại kiểm thử

## 1. Vì sao mã mở rộng Ansible cần một quy trình kiểm thử riêng?

Ansible đã cung cấp nhiều modules, plugins và collections để quản lý hạ tầng. Tuy nhiên, khi tổ chức cần một filter Jinja2 chuyên dụng, module tương tác API nội bộ, inventory plugin cho CMDB hoặc connection plugin cho thiết bị đặc thù, đội phát triển có thể phải viết **nội dung mở rộng**. Nội dung này trở thành một phần của đường thực thi playbook: một lỗi nhỏ có thể khiến hàng chục máy được cấu hình sai hoặc làm lộ secrets.

Ví dụ, một nhóm phát triển filter `normalize_label` để chuyển tên dịch vụ thành nhãn hợp lệ. Filter phải xử lý đúng chuỗi bình thường, từ chối dữ liệu không hợp lệ, có tài liệu rõ ràng và hoạt động khi Ansible thực sự render template. Chỉ chạy thử một lần bằng `ansible-playbook` chưa đủ; cần kiểm thử logic, cấu trúc plugin và khả năng tích hợp.

**`ansible-test`** là công cụ kiểm thử dành cho mã nguồn `ansible-core` và Ansible Collections. Nó giúp chạy các nhóm kiểm tra khác nhau, quan trọng nhất là:

- **Sanity tests:** phát hiện lỗi cú pháp, chuẩn mã, metadata, tài liệu module/plugin và các quy ước của Ansible.
- **Unit tests:** kiểm tra logic Python có đầu vào/đầu ra xác định trong môi trường cô lập, thường dùng `pytest` và mocks.
- **Integration tests:** chạy modules/plugins trong quy trình Ansible thực, xác minh cả kết quả trả về lẫn trạng thái hệ thống.

Trong chương **Mở rộng Ansible** của module `DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE`, bài học liên kết kiến thức inventory, playbook, modules, roles, collections, biến Jinja2, Ansible Vault và việc kiểm tra thay đổi trước khi vận hành nhiều máy nhất quán.

Sau bài học, bạn sẽ:

1. Chọn đúng loại kiểm thử theo rủi ro và loại nội dung mở rộng.
2. Chuẩn bị đường dẫn collection, phiên bản `ansible-core` và môi trường kiểm thử cô lập.
3. Dùng `ansible-test sanity` để kiểm tra chuẩn Ansible, kể cả tài liệu và metadata.
4. Viết unit tests cho filter/plugin Python và dùng `ansible-test units`.
5. Tạo integration target với tasks/assertions, chạy bằng `ansible-test integration`.
6. Đánh giá idempotence, check mode, diff mode, failure paths và cleanup của custom module.
7. Thu thập coverage, tổ chức CI gates, phân loại lỗi và giới hạn ảnh hưởng khi test trên hạ tầng.

> **Phạm vi:** Bài minh họa kỹ thuật kiểm thử nội dung mở rộng trong **collection source tree**. Các ví dụ mã chỉ là bài thực hành; không chạy kiểm thử tích hợp có tác động lên production. `ansible-test` không tự thay thế kiểm duyệt mã nguồn, quét secrets hoặc kiểm thử hiệu năng và an ninh chuyên biệt.

## 2. Chọn đúng loại test: câu hỏi nào cần trả lời?

| Loại kiểm thử | Câu hỏi chính | Đối tượng phù hợp | Dạng lỗi phát hiện |
| --- | --- | --- | --- |
| **Sanity** | Mã và metadata có tuân thủ quy ước Ansible không? | Modules, plugins, tài liệu, YAML, package layout | Cú pháp, import, format, argspec/docs, tên file, style |
| **Unit** | Một hàm/nhánh logic có trả kết quả đúng trong điều kiện cô lập không? | Filters, lookups, module_utils, parser, helpers, logic modules có mock | Xử lý giá trị biên, ngoại lệ, chuyển đổi dữ liệu, branching |
| **Integration** | Khi Ansible tải plugin hoặc chạy module thật, hành vi có đúng không? | Modules, filters, lookups, inventory, connection/action plugins | Loader, options, result schema, thay đổi trạng thái, idempotence, check mode |
| **Manual/system validation bổ sung** | Hệ thống thực với credentials, OS, traffic và quyền có an toàn không? | Cloud/network modules, external API, rollout, performance | Tương thích môi trường, race, quota, policy, resilience |

Ba nhóm đầu **bổ sung nhau**; kết quả sanity PASS không có nghĩa module thực thi đúng. Unit PASS không chắc plugin loader tìm được tên FQCN, còn integration PASS trong một container không chứng minh module tương thích với mọi phiên bản OS/cloud API.

```mermaid
flowchart TD
    A["Thay đổi mã collection"] --> B["Sanity: cú pháp, docs, metadata"]
    B --> C{"PASS?"}
    C -- Không --> X["Sửa cấu trúc / tài liệu / lint"]
    C -- Có --> D["Unit: logic, boundary, exceptions"]
    D --> E{"PASS?"}
    E -- Không --> Y["Sửa logic / mocks"]
    E -- Có --> F["Integration: Ansible loader + modules + state"]
    F --> G{"PASS?"}
    G -- Không --> Z["Sửa test target / API / runtime"]
    G -- Có --> H["Kiểm tra bảo mật và môi trường hỗ trợ"]
    H --> I["Review + CI gate + phát hành versioned collection"]
```

Nguyên tắc phát triển: **một lỗi được phát hiện ở lớp thấp nên sửa tại lớp đó**, không tạo integration test chậm chỉ để kiểm tra một hàm chuyển chuỗi đơn giản. Ngược lại, khi module phải quản lý tài nguyên ngoài hệ thống, cần integration test để xác minh trạng thái thực sau khi tác vụ chạy.

## 3. Cấu trúc collection mà `ansible-test` nhận diện

Trong một project phát triển collection, thư mục làm việc phải có đoạn đường dẫn:

```text
.../ansible_collections/<namespace>/<collection_name>/
```

Ví dụ giả định collection `examplecorp.ops_tools`:

```text
workspace/
└── ansible_collections/
    └── examplecorp/
        └── ops_tools/                       # Chạy ansible-test tại đây
            ├── galaxy.yml
            ├── README.md
            ├── plugins/
            │   ├── filter/
            │   │   ├── slugify_label.py
            │   │   └── normalize_label.yml     # Tài liệu sidecar của filter
            │   ├── modules/
            │   │   └── demo_marker.py       # Tùy chọn khi học custom module
            │   └── module_utils/
            │       └── shared_utils.py      # Nếu module cần helper chung
            └── tests/
                ├── unit/
                │   └── plugins/
                │       └── filter/
                │           └── test_slugify_label.py
                └── integration/
                    └── targets/
                        └── filter_slugify_label/
                            ├── tasks/
                            │   └── main.yml
                            └── aliases       # Khi test group của collection yêu cầu
```

Trong bài, ba file chính được trình bày cụ thể là filter plugin, unit test và integration target. `demo_marker.py` và `shared_utils.py` trong sơ đồ chỉ **minh họa những vị trí mở rộng có thể có**, không phải file bắt buộc hoặc nội dung đã được cung cấp. Không thêm chúng nếu chưa có yêu cầu phát triển module.

`galaxy.yml` tối thiểu để định danh collection, ví dụ:

```yaml
---
namespace: examplecorp
name: ops_tools
version: 0.1.0
readme: README.md
authors:
  - Platform Team
description: Plugin và module thử nghiệm nội bộ cho Ansible
license:
  - MIT
tags:
  - infrastructure
  - testing
```

**Lưu ý:** `examplecorp` là namespace **giả định** và `MIT` chỉ minh họa trường license; dự án thật phải dùng namespace, giấy phép và metadata đã được tổ chức phê duyệt. `README.md` cần thực sự tồn tại khi đóng gói collection.

### Vì sao thư mục đúng rất quan trọng?

`ansible-test` dành cho collection phải chạy tại **gốc collection** dưới đường dẫn `ansible_collections/<namespace>/<name>`. Nếu chạy ở thư mục repository cấp trên hoặc một thư mục plugin bất kỳ, công cụ có thể không tìm thấy collection, tests hoặc dependencies. Bộ kiểm thử collection có cơ chế cấu hình/đường dẫn riêng; không giả định rằng biến `ANSIBLE_COLLECTIONS_PATHS` của một lần `ansible-playbook` sẽ sửa được mọi vấn đề discovery của `ansible-test`.

Đối với repository Git, kiểm tra `.gitignore`: các tệp test bị Git bỏ qua có thể cũng bị `ansible-test` bỏ qua, tạo ra tình trạng “PASS” vì **test chưa từng được chạy**.

## 4. Chuẩn bị môi trường kiểm thử tái lập được

### 4.1. Điều kiện tối thiểu

- Python và `ansible-core` phù hợp với các phiên bản collection cần hỗ trợ.
- Binary `ansible-test` đi cùng bản `ansible-core` đang dùng.
- Source tree đúng cấu trúc collection như mục 3.
- Docker hoặc Podman khi muốn chạy bộ test trong containers do `ansible-test` quản lý.
- Dependencies Python/system và các collections phụ thuộc khi bộ test cần.

Các lệnh kiểm tra trong **môi trường phát triển/lab**:

```bash
ansible --version
ansible-test --help
ansible-test sanity --help
ansible-test units --help
ansible-test integration --help
```

Nếu có Docker/Podman, `--docker default` là cách được khuyến nghị cho **sanity** và **unit tests** để có môi trường nhất quán. Integration tests có thể dùng `--docker default` cho target độc lập với OS, còn test cần một distro/service cụ thể nên chọn image được `ansible-test integration --help` liệt kê. Không dùng một image mặc định cho mọi test platform-dependent rồi mặc định kết quả tương đương production.

### 4.2. Môi trường thực thi của test khác EE chạy production

EE (Execution Environment) của AWX/Automation Controller thường chứa `ansible-core`, collections, Python/system dependencies phục vụ **job vận hành**. Còn `ansible-test --docker` tạo **test container** theo định nghĩa của ansible-test để thực thi test runner.

Hai môi trường có thể khác phiên bản Python, OS, dependencies hoặc quyền. Vì vậy:

1. Kiểm tra logic/cú pháp trong test container trước.
2. Kiểm tra compatibility trên các phiên bản Python/Ansible được collection công bố hỗ trợ.
3. Nếu collection được đưa vào EE của tổ chức, bổ sung bài smoke test trong chính EE image sẽ dùng ở staging.

**Không coi** `ansible-test units --docker` đã PASS là bằng chứng EE của AWX có đầy đủ SDK như Boto3 hoặc Kubernetes Python client, hoặc credentials production đã hoạt động.

### 4.3. Chốt phiên bản và cấu hình test

Với CI, cần ghi lại bản `ansible-core`, Python, collection source revision, image và container runtime. Một số collection cần các file dependencies riêng, ví dụ `tests/unit/requirements.txt` cho unit tests và các file cấu hình integration theo framework. Chỉ cài dependencies đã phê duyệt trong môi trường cô lập.

Không mặc định một lệnh chạy tất cả các bản Python; khi cần ma trận hỗ trợ, chạy nhiều jobs với `ansible-core`/Python phù hợp. `--python <version>` chọn interpreter test khi môi trường hỗ trợ, nhưng **không biến một container chỉ có Python 3.12 thành container có mọi Python version**.

## 5. Sanity tests: kiểm tra chuẩn mã, plugin và tài liệu

Sanity là tầng kiểm tra nhanh nhất trước khi dùng credentials hoặc tạo tài nguyên. Nó gồm nhiều kiểm tra tĩnh và kiểm tra khả năng import tùy loại nội dung, chẳng hạn:

| Sanity test | Kiểm tra chủ yếu | Tình huống đáng chú ý |
| --- | --- | --- |
| `compile` | Cú pháp Python có thể biên dịch | Thiếu dấu hai chấm, thụt lề sai |
| `import` | Mã có thể import trong ngữ cảnh Ansible quy định | Import-time side effect hoặc dependency không phù hợp |
| `validate-modules` | Metadata, docs, argspec, conventions cho modules | `DOCUMENTATION`, `EXAMPLES`, `RETURN`, options sai |
| `ansible-doc` | Khả năng đọc/tạo tài liệu plugin/module | Docs không khớp hoặc không parse được |
| `pep8`, `pylint` | Style và các lỗi chất lượng Python được hỗ trợ | Unused imports, code patterns không phù hợp |
| `yamllint` | Cấu trúc và style YAML trong phạm vi kiểm tra | YAML sai định dạng, indentation |
| `shellcheck` | Mẫu shell scripts thuộc phạm vi kiểm tra | Shell script dễ lỗi quoting, escaping |
| `shebang`, `line-endings` | Chuẩn file và dòng lệnh | CRLF/sai shebang trong file nhạy cảm |

Danh sách thực tế thay đổi theo phiên bản `ansible-core`. Luôn dùng:

```bash
# Thực hiện trong thư mục .../ansible_collections/examplecorp/ops_tools
ansible-test sanity --list-tests

# Chạy toàn bộ những sanity checks được bật cho collection.
ansible-test sanity --docker default -v

# Chỉ chạy một test để tập trung chẩn đoán, không thay full suite.
ansible-test sanity --docker default --test validate-modules -v
```

`--test validate-modules` rất hữu ích khi phát triển custom module, nhưng nếu collection chỉ chứa filter plugin thì có thể không có module để validate. Muốn hiểu chính xác những files/tests đã được thu thập, kiểm tra đầu ra và danh sách tests; đừng diễn giải “không có lỗi” thành “mọi nội dung đã được kiểm thử”.

### 5.1. Sanity có bắt lỗi logic sai không?

Không nhất thiết. Một hàm như:

```python
def normalize_label(value):
    return "fixed-label"
```

có thể có cú pháp hợp lệ và style đúng, nhưng rõ ràng không thực hiện việc chuẩn hóa theo đầu vào. Sanity không phải phép thử “đúng nghiệp vụ”; cần unit test với nhiều input và integration test để xác nhận plugin được Ansible tải, gọi đúng.

### 5.2. Không tự ý tắt sanity test để pipeline xanh

Khi sanity báo lỗi, đọc tên test và message, sửa mã/docs rồi chạy lại. Việc cấu hình ignore/skip một cách vô tội vạ khiến quy trình không còn phát hiện regression. Nếu một trường hợp thật sự không áp dụng, cần mô tả lý do và giới hạn phạm vi ignore theo conventions của collection đang dùng, được review và tránh bỏ qua toàn bộ thư mục.

`ansible-lint` có thể kiểm tra conventions của playbooks/roles, nhưng đó là **công cụ khác**; `ansible-lint`, `yamllint` và `ansible-test sanity` bổ sung nhau, không được xem các lệnh là đồng nghĩa.

## 6. Ví dụ filter plugin: một phần mở rộng có thể kiểm tra đủ ba tầng

Ta xây dựng filter `normalize_label` giúp chuyển tên dịch vụ thành slug chứa chữ cái ASCII thường, chữ số và dấu gạch ngang. Ví dụ:

| Input | Output mong muốn |
| --- | --- |
| `" Catalog WEB 01 "` | `"catalog-web-01"` |
| `"api__prod"` | `"api-prod"` |
| `"DB-Primary"` | `"db-primary"` |
| `"---"` | Báo lỗi vì kết quả không còn ký tự hợp lệ |
| `None` hoặc `42` | Báo lỗi vì không phải chuỗi |

Định nghĩa hành vi này trước khi viết plugin tạo ra một **hợp đồng rõ ràng** để kiểm thử.

Tệp `plugins/filter/slugify_label.py` trong `examplecorp.ops_tools`:

```python
import re

from ansible.errors import AnsibleFilterError


def normalize_label(value):
    """Chuyển một tên dịch vụ thành slug ASCII, từ chối giá trị rỗng."""
    if not isinstance(value, str):
        raise AnsibleFilterError("normalize_label expects a string")

    result = re.sub(r"[^a-z0-9]+", "-", value.strip().lower()).strip("-")
    if not result:
        raise AnsibleFilterError("normalize_label cannot be empty")
    return result


class FilterModule:
    def filters(self):
        return {"normalize_label": normalize_label}
```

Đây là filter **dành cho ví dụ**, chưa tối ưu cho tên quốc tế: các chữ cái ngoài ASCII sẽ bị thay bằng dấu `-`, nên đầu vào tiếng Việt có dấu có thể cho kết quả không mong muốn. Nếu yêu cầu Unicode, cần quyết định chiến lược normalization/transliteration riêng và bổ sung test.

Filter plugin không tự yêu cầu Ansible kết nối đến managed nodes: nó được nạp và thực thi trong môi trường điều khiển khi Ansible đánh giá Jinja2. Vì vậy **unit test** có thể kiểm tra logic Python trực tiếp, còn **integration test** kiểm tra việc Ansible gọi được filter qua FQCN.

### 6.1. Cung cấp tài liệu filter để qua sanity/docs

Với `ansible-core` hỗ trợ tài liệu filter/test plugins (từ 2.14), có thể tạo **YAML sidecar** nằm cạnh file Python, đặt theo tên filter được export: `plugins/filter/normalize_label.yml`. Đây là file **trong collection thực hành của người học**, không phải một file cần tạo thêm trong nhiệm vụ viết bài.

```yaml
---
DOCUMENTATION:
  name: normalize_label
  short_description: Normalize a service name into a lowercase ASCII label
  description:
    - Converts a service name to lowercase ASCII letters, digits and hyphens.
    - Rejects non-string inputs and inputs without valid characters.
  positional: _input
  options:
    _input:
      description:
        - Service name to normalize.
      type: str
      required: true
EXAMPLES: |
  # Produces catalog-web-01
  {{ ' Catalog WEB 01 ' | examplecorp.ops_tools.normalize_label }}
RETURN:
  _value:
    description: Normalized ASCII service label.
    type: str
```

Nếu một Python file đăng ký nhiều filters, thường cần tài liệu sidecar **riêng theo từng filter được công bố**. Với plugin hoặc phiên bản framework khác, có thể dùng định dạng tài liệu Python tương ứng theo hướng dẫn chính thức. `ansible-doc` cung cấp phép thử bổ sung:

```bash
ansible-doc -t filter examplecorp.ops_tools.normalize_label
ansible-test sanity --docker default --test ansible-doc -v
```

**Lưu ý:** Đoạn ví dụ tài liệu và plugin mô tả quy tắc chuyển sang ASCII, không hỗ trợ chuyển tự tiếng Việt; nếu dự án đặt yêu cầu về Unicode, phải cập nhật cả implementation, DOCUMENTATION, unit và integration tests để tránh sai lệch hợp đồng hành vi.

## 7. Unit tests: cô lập logic, test input biên và lỗi

Unit test cho collection thường đặt dưới `tests/unit/plugins/` theo loại plugin. Với filter trên, dùng:

`tests/unit/plugins/filter/test_slugify_label.py`:

```python
import pytest

from ansible.errors import AnsibleFilterError
from ansible_collections.examplecorp.ops_tools.plugins.filter.slugify_label import (
    FilterModule,
    normalize_label,
)


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        (" Catalog WEB 01 ", "catalog-web-01"),
        ("api__prod", "api-prod"),
        ("DB-Primary", "db-primary"),
        ("api-v2", "api-v2"),
    ],
)
def test_normalize_label_valid(raw, expected):
    assert normalize_label(raw) == expected


@pytest.mark.parametrize("invalid", [None, 42, ["app"]])
def test_normalize_label_rejects_non_string(invalid):
    with pytest.raises(AnsibleFilterError, match="expects a string"):
        normalize_label(invalid)


def test_normalize_label_rejects_empty_result():
    with pytest.raises(AnsibleFilterError, match="cannot be empty"):
        normalize_label("---")


def test_filter_is_exported_under_expected_name():
    registered_filters = FilterModule().filters()
    assert "normalize_label" in registered_filters
    assert registered_filters["normalize_label"]("Web API") == "web-api"
```

Test kiểm tra **kết quả đúng**, các input sai có chủ đích và việc plugin đăng ký tên filter mong muốn. Đây vẫn chưa phải bằng chứng rằng Ansible loader sẽ tìm plugin bằng FQCN khi render playbook; điều đó được kiểm thử ở tầng integration.

### Chạy unit test

Từ **gốc collection**:

```bash
ansible-test units --docker default -v

# Chỉ chạy file đang phát triển:
ansible-test units --docker default -v \
  tests/unit/plugins/filter/test_slugify_label.py

# Xem options được phiên bản hiện tại hỗ trợ:
ansible-test units --help
```

`ansible-test units` sử dụng cơ chế Python test runner (phổ biến là `pytest`). Chạy trong container giúp giảm khác biệt dependencies giữa laptops, nhưng môi trường đóng kín vẫn có thể thiếu package đặc thù của collection; nếu test cần dependency, khai báo phù hợp thay vì dùng `pip install` thủ công vào hệ thống production.

### Unit test có nên gọi cloud API hoặc SSH thật?

Thông thường **không**. Unit test nên cô lập logic bằng mocks, stubs hoặc fixtures có kiểm soát:

- Với API client, fake responses cho thành công, timeout, rate-limit và invalid payload.
- Với parser, dùng các dữ liệu đầu vào mẫu, kiểm tra nhiều định dạng và dữ liệu sai.
- Với helper của module, kiểm tra diff/result transformations mà không chạm filesystem thật.

Nếu test cần credentials, một database sống hoặc router thật mới chạy được, đó có thể là **integration/system test**, không còn là unit test cô lập. Đừng nhúng cloud keys, mật khẩu SSH hoặc API tokens vào unit fixtures.

## 8. Integration tests: để Ansible thực sự tải filter và thực thi task

Integration test của collection thường là một **test target** tại `tests/integration/targets/<target_name>/`. Với modules, tên target có thể trùng tên module; với plugin khác, nên thêm tiền tố loại plugin, ví dụ `filter_slugify_label` hoặc `lookup_foo`.

Tệp `tests/integration/targets/filter_slugify_label/tasks/main.yml`:

```yaml
---
- name: Kiểm tra filter khi Ansible đánh giá Jinja2
  ansible.builtin.assert:
    that:
      - "(' Catalog WEB 01 ' | examplecorp.ops_tools.normalize_label) == 'catalog-web-01'"
      - "('api__prod' | examplecorp.ops_tools.normalize_label) == 'api-prod'"
      - "('DB-Primary' | examplecorp.ops_tools.normalize_label) == 'db-primary'"
    fail_msg: "Filter qua FQCN trả kết quả không đúng"

- name: Xác nhận kết quả filter dùng được làm biến task
  ansible.builtin.set_fact:
    generated_label: "{{ 'Service API 02' | examplecorp.ops_tools.normalize_label }}"

- name: Xác minh kết quả trong context playbook
  ansible.builtin.assert:
    that:
      - generated_label == 'service-api-02'
```

`ansible-test integration` sẽ chạy target dưới cơ chế Ansible test harness, nạp plugin qua FQCN và phát hiện những lỗi như plugin không được tìm thấy, hàm `filters()` đăng ký sai tên hoặc lỗi đánh giá Jinja2.

Nếu conventions CI của collection yêu cầu `aliases` cho target integration, tệp `tests/integration/targets/filter_slugify_label/aliases` có thể khai báo nhóm phù hợp, ví dụ:

```text
shippable/posix/group1
```

Giá trị nhóm phải phù hợp chính sách và phiên bản test runner của dự án, không nên sao chép `group1` như mặc định cho mọi loại test. Alias test target ảnh hưởng cách chọn và chia nhóm trong CI; kiểm tra `ansible-test integration --list-targets` và quy ước hiện hành.

### Chạy integration test cô lập

```bash
ansible-test integration --list-targets

# Target chỉ dùng filter và assert: phù hợp test container mặc định.
ansible-test integration filter_slugify_label --docker default -v

# Nếu cần thêm log để chẩn đoán:
ansible-test integration filter_slugify_label --docker default -vvv
```

Với integration test cần OS services hoặc package manager thực, chọn một test container có distro được hỗ trợ thay cho `default` khi cần. Lệnh ví dụ `--docker fedora` chỉ phù hợp **nếu tên image đó có trong danh sách `--help` của phiên bản bạn đang dùng**.

> **Quan trọng:** Không chạy tùy tiện `ansible-test integration` nhắm vào remote inventory production. Integration targets có thể tạo/xóa users, files, services hoặc gọi API. Hãy chọn container, VM hoặc account/cluster test được cấp quyền và có cleanup.

## 9. Kiểm thử custom module: cần gì thêm ngoài filter plugin?

Filter plugin chỉ biến đổi dữ liệu; **custom module** có thể tạo tệp, quản lý dịch vụ, gọi API và thay đổi trạng thái thật. Do đó integration test cần kiểm tra nhiều nhánh hơn.

### 9.1. Vòng kiểm thử cơ bản của một module idempotent

Giả sử module nội bộ giả định `examplecorp.ops_tools.lab_marker` quản lý một resource tên `marker` trong môi trường test. Một integration target tốt cần xác minh:

1. **Trạng thái ban đầu:** resource chưa tồn tại.
2. **Check mode trước khi tạo:** module dự kiến báo `changed: true` nhưng **không tạo** resource.
3. **Tạo thật:** module báo `changed: true` và resource thực sự xuất hiện.
4. **Lặp lại không thay đổi:** cùng input cho `changed: false`.
5. **Check mode sau khi đã đúng trạng thái:** báo `changed: false` và không đụng resource.
6. **Thay đổi cấu hình:** module báo thay đổi đúng khi input khác.
7. **Dữ liệu sai/thiếu quyền:** trả về lỗi có ý nghĩa, không để trạng thái nửa chừng khó phục hồi.
8. **Cleanup:** xóa resource test theo quy trình được kiểm soát, kể cả khi test thất bại nếu có thể.

Ví dụ **phác thảo task**, chỉ dùng nếu module `lab_marker` đã được tự phát triển và cung cấp theo contract tương ứng:

```yaml
---
- name: Dự đoán việc tạo marker trong check mode
  examplecorp.ops_tools.lab_marker:
    name: demo-ci
    state: present
  check_mode: true
  register: predicted

- name: Kiểm tra module dự đoán sẽ thay đổi
  ansible.builtin.assert:
    that:
      - predicted is changed

- name: Tạo marker thật trong môi trường lab
  examplecorp.ops_tools.lab_marker:
    name: demo-ci
    state: present
  register: created

- name: Kiểm tra lần tạo thật có thay đổi
  ansible.builtin.assert:
    that:
      - created is changed

- name: Chạy lại cùng input
  examplecorp.ops_tools.lab_marker:
    name: demo-ci
    state: present
  register: repeated

- name: Xác nhận idempotence
  ansible.builtin.assert:
    that:
      - repeated is not changed
```

Đoạn này là **thiết kế test mẫu**, không phải module có sẵn trong Ansible hay file đã được tạo trong collection minh họa. Với module thật, phải thêm phép đo trạng thái độc lập, ví dụ `stat` cho tệp, truy vấn API `GET` hoặc truy vấn database để xác minh resource thực sự tồn tại. **Không chỉ tin cờ `changed` của chính module đang kiểm thử.**

### 9.2. Check mode và diff mode

Nếu module tuyên bố hỗ trợ `check_mode`, integration test cần xác nhận task **không thật sự thay đổi hệ thống** khi `check_mode: true`, nhưng kết quả dự đoán phù hợp. Với `diff`, kiểm tra rằng phần before/after không chứa secret và thể hiện thay đổi có ý nghĩa khi tính năng được hỗ trợ.

Đừng mặc định mọi loại module đều hỗ trợ check/diff. Nếu `check_mode` không được hỗ trợ, hãy kiểm thử và ghi tài liệu hành vi thực tế thay vì tự gán `changed: false` một cách đánh lừa.

### 9.3. Error paths và tính an toàn

Kiểm thử các trường hợp đường dẫn không hợp lệ, input mâu thuẫn, API từ chối, timeout hoặc resource không tồn tại. Thất bại có thể được thu vào `register` để assert, nhưng test phải phân biệt **thất bại mong đợi** với lỗi hạ tầng. Ví dụ:

```yaml
- name: Thử tên marker không hợp lệ — lỗi được mong đợi
  examplecorp.ops_tools.lab_marker:
    name: ""
    state: present
  register: invalid_result
  ignore_errors: true

- name: Xác nhận module từ chối input sai
  ansible.builtin.assert:
    that:
      - invalid_result is failed
```

Nếu cần chứng minh error message hoặc mã lỗi, bổ sung assertions với nội dung ổn định; đừng match toàn bộ traceback và đường dẫn tạm do Python/OS tạo ra. Không lạm dụng `ignore_errors: true` khiến test kết thúc xanh dù module hoạt động sai.

## 10. Chọn strategy kiểm thử theo loại nội dung mở rộng

| Nội dung mở rộng | Sanity | Unit | Integration |
| --- | --- | --- | --- |
| Filter Jinja2 | Cú pháp/import/style | Biến đổi chuỗi, dữ liệu rỗng, ngoại lệ | `assert` qua filter FQCN khi Ansible render template |
| Lookup plugin | Import/docs/style | Mock nguồn dữ liệu, timeout, parse | Lookup từ một task trong playbook test |
| Inventory plugin | Metadata/options, YAML và Python | Parser, mapping hosts/groups/vars, mock API | `ansible-inventory` trên dữ liệu test, kiểm tra host/group/vars |
| Custom module | `validate-modules`, docs, argspec | Hàm xử lý input, diff, lỗi, mock SDK | Tạo/đọc/cập nhật/xóa tài nguyên test, idempotence/check mode |
| Module_utils | Python style/import | Helpers, serialization, validations | Kiểm tra gián tiếp qua module sử dụng helper |
| Action plugin | Docs/argspec phù hợp loại plugin | Logic phía controller, mocks | Task Ansible sử dụng action thật |
| Connection plugin | Plugin conventions/import | Parse/auth/packet handling ở mức cô lập | Kết nối tới thiết bị/dịch vụ test phù hợp |
| Cloud/network plugin | Docs/import và validation | Mock API/device responses, retry và lỗi | Sandbox account/thiết bị test, quota, credential hạn chế |

Đối với network/cloud, có những integration targets yêu cầu credentials hoặc hạ tầng không sẵn có trong CI chung. Chúng cần được phân loại và ghi rõ yêu cầu, có thể chỉ chạy trong CI chuyên dụng; **không dùng credentials production** chỉ để đạt mức coverage mong muốn.

## 11. Coverage: biết phần nào chưa được kiểm thử

Code coverage giúp nhận diện mã Python được chạy trong quá trình tests, nhưng không chứng minh đầy đủ hành vi đúng. Ví dụ, một hàm có 100% line coverage vẫn có thể chưa kiểm tra lỗi timeout, data race hoặc hành vi khi API trả kết quả bất thường.

Các lệnh thường dùng:

```bash
# Thu thập dữ liệu coverage trong unit tests.
ansible-test units --docker default --coverage -v

# Xem tỷ lệ phủ tại terminal.
ansible-test coverage report

# Sinh báo cáo HTML để xem từng đoạn mã chưa được phủ.
ansible-test coverage html

# Xóa dữ liệu coverage cũ trước chu kỳ đo mới, khi cần.
ansible-test coverage erase
```

Theo tài liệu, báo cáo HTML được tạo trong vùng kết quả test runner (đường dẫn mặc định có thể khác giữa kiểm thử `ansible-core` và collection). **Không hardcode vị trí output khi chưa kiểm tra phiên bản `ansible-test`**. Khi CI tải coverage artifact, phải loại dữ liệu chứa secret, credential và thông tin môi trường nhạy cảm.

**Coverage nên phục vụ quyết định**, không là chỉ số duy nhất để thưởng/phạt. Một module quan trọng cần coverage cho paths lỗi, check mode, idempotence và rollback hơn là chỉ đạt tỷ lệ dòng cao.

### Coverage từ integration có hữu ích không?

Có, nếu loại test và phiên bản runner hỗ trợ collection coverage. Có thể xem `ansible-test integration --help` và dùng `--coverage` khi hỗ trợ. Tuy nhiên, integration coverage có thể phức tạp khi module thực thi trên nhiều loại host/container hoặc subprocess; cần kiểm tra môi trường thu thập thay vì giả định mọi mã đều được instrument.

## 12. Tổ chức CI gates cho collection

Quy trình tốt thường đi từ **nhanh/ít rủi ro** tới **chậm/có tương tác**:

```mermaid
flowchart TD
    A["Commit/PR được kiểm tra"] --> B["Sanity suite"]
    B --> C{"PASS?"}
    C -- Không --> STOP["Chặn merge, sửa mã/docs"]
    C -- Có --> D["Unit tests + coverage"]
    D --> E{"PASS?"}
    E -- Không --> STOP
    E -- Có --> F["Integration targets không cần secrets"]
    F --> G{"PASS?"}
    G -- Không --> STOP
    G -- Có --> H["Integration có external services trong sandbox được cấp phép"]
    H --> I["Review kết quả, policy/security, release collection"]
```

**Vì sao không cấp credentials cloud cho job PR đầu tiên?** Sanity/unit tests nên chạy trên mã từ PR mà không được trao token có quyền hạ tầng. Integration tests thật chỉ chạy trong môi trường cô lập và sau điều kiện tin cậy/phê duyệt; mỗi secret cần phạm vi và TTL tối thiểu.

### 12.1. Mẫu GitHub Actions mang tính hướng dẫn

Workflow minh họa dưới đây giả định repository **chỉ chứa source của collection**. Checkout vào đường dẫn `ansible_collections/examplecorp/ops_tools` để `ansible-test` nhận ra cấu trúc. Nó **không cấp secrets**, chỉ chạy sanity, unit và integration của filter:

```yaml
name: Test examplecorp.ops_tools collection

on:
  pull_request:
  push:
    branches: [main]

permissions:
  contents: read

jobs:
  validate:
    runs-on: ubuntu-latest
    timeout-minutes: 30
    steps:
      - name: Checkout collection vào đúng cây thư mục
        uses: actions/checkout@v4
        with:
          path: ansible_collections/examplecorp/ops_tools

      - name: Cài ansible-test từ ansible-core
        run: python -m pip install ansible-core

      - name: Sanity
        working-directory: ansible_collections/examplecorp/ops_tools
        run: ansible-test sanity --docker default -v

      - name: Unit
        working-directory: ansible_collections/examplecorp/ops_tools
        run: ansible-test units --docker default -v

      - name: Integration cho filter độc lập
        working-directory: ansible_collections/examplecorp/ops_tools
        run: ansible-test integration filter_slugify_label --docker default -v
```

**Không dùng workflow này nguyên xi làm chuẩn production:** phiên bản `actions/checkout`, `ansible-core`, Python và test container phải được **pin** bằng commit SHA/phiên bản được tổ chức phê duyệt. Pipeline còn cần quy định về runner, container engine, network access, CPU/memory, log retention và artifact provenance. Collection có dependencies riêng cũng cần đưa những collections phụ thuộc vào cùng root hoặc cấu hình runner theo đúng hướng dẫn `ansible-test`; không mặc định chạy thành công trong repo rỗng.

### 12.2. Ma trận Python và Ansible

Nếu collection hỗ trợ nhiều phiên bản Python hoặc `ansible-core`, có thể tạo các jobs kiểm thử trên **ma trận tương thích đã công bố**, chẳng hạn 2 phiên bản `ansible-core` và các Python tương ứng. Không yêu cầu test trên một Python version mà bản Ansible/test container đó không còn hỗ trợ.

Lệnh minh họa chạy unit test trên Python cụ thể (chỉ khi runner hỗ trợ):

```bash
ansible-test units --docker default --python 3.13 \
  tests/unit/plugins/filter/test_slugify_label.py
```

`--python` dùng để chọn runtime cho test theo khả năng hiện có, **không tự tải mọi bản Python trong môi trường tùy ý**. Đối với Windows, network devices hoặc cloud, cần cấu hình test target và môi trường chuyên biệt thay vì áp một ma trận Python duy nhất lên toàn bộ đối tượng.

## 13. Tách “kiểm thử collection” khỏi “kiểm thử playbook của người dùng”

Sự khác biệt quan trọng:

| Việc cần kiểm tra | Công cụ/cách phù hợp |
| --- | --- |
| Module hoặc plugin bạn tự viết tuân thủ quy ước Ansible | `ansible-test sanity` |
| Logic Python trong plugin/filter/module_utils | `ansible-test units` |
| Module/plugin được Ansible loader gọi và xử lý đúng | `ansible-test integration` với target |
| Playbook/YAML vận hành của đội có cú pháp hợp lệ | `ansible-playbook --syntax-check`, phù hợp với inventory/collections |
| Playbook có đúng quy ước và các patterns an toàn | `ansible-lint` và review |
| Task dự báo thay đổi gì trên hạ tầng | `ansible-playbook --check --diff` khi module hỗ trợ |
| Thay đổi thực tế đúng và không ảnh hưởng dịch vụ | Staging/canary integration, health checks, monitoring |

`ansible-test` **không phải lệnh thay thế trực tiếp** cho `ansible-playbook --check` hoặc `--syntax-check`. Nó là công cụ kiểm thử **mã nguồn Ansible/collection** với conventions và test harness riêng.

Với một repository chỉ chứa playbooks/roles mà **không được tổ chức như collection**, không cần ép toàn bộ dự án thành collection chỉ để chạy `ansible-test`. Có thể kiểm tra bằng `ansible-lint`, `ansible-playbook --syntax-check` và các test jobs phù hợp. Nếu sản phẩm của bạn là collection chứa roles/plugins/modules, `ansible-test` trở nên quan trọng.

## 14. Đọc và xử lý lỗi `ansible-test`

| Hiện tượng | Nguyên nhân thường gặp | Kiểm tra/khắc phục |
| --- | --- | --- |
| `ansible-test` không nhận ra collection root | Chạy ở sai thư mục; đường dẫn thiếu `ansible_collections/namespace/name` | Chuyển working directory vào gốc collection |
| `couldn't resolve module/action` trong integration | Plugin/collection không được loader tìm thấy, sai FQCN hoặc dependencies | Kiểm tra layout, tên collection, file plugin, collections phụ thuộc |
| `sanity --test validate-modules` báo docs lỗi | DOCUMENTATION/EXAMPLES/RETURN hoặc argspec không khớp | Sửa metadata theo module docs và conventions |
| `sanity import` lỗi | Dependency không phù hợp hoặc import-time side effects | Xem import path; trì hoãn import dependency tùy ngữ cảnh; khai báo requirements |
| `units` báo `ModuleNotFoundError` | Thiếu dependency trong Python môi trường test | Xem `tests/unit/requirements.txt`, version và import path |
| `units` PASS nhưng integration FAIL | Logic đúng khi gọi Python trực tiếp, loader/task behavior sai | Xác minh FQCN, context Jinja2, options và result schema |
| Integration target không được liệt kê | Sai đường dẫn `tests/integration/targets`, naming hoặc file bị ignore | `ansible-test integration --list-targets`, kiểm tra Git ignore |
| `--docker` không chạy | Docker/Podman daemon hoặc quyền socket/cgroup/SELinux | Kiểm tra container runtime theo hướng dẫn runner và policy |
| Container có Python khác mong muốn | `--python` không tương thích image hoặc core | Xem `--help`, chọn test image/version Python phù hợp |
| Integration thay đổi môi trường thật | Test dùng inventory/credentials sai hoặc chạy ngoài môi trường cô lập | Dừng test, rollback tài nguyên, hạn chế quyền và tách sandbox |
| Test mất thời gian hoặc bị flake | Phụ thuộc mạng/API sống, timing, thứ tự chạy, cleanup chưa tốt | Cô lập fixtures, timeout rõ, retry hạn chế, phân tích race |
| Coverage quá thấp dù tests PASS | Nhiều branches không được gọi hoặc runner không instrument mã tương ứng | Bổ sung tests cho paths quan trọng, kiểm tra cách thu thập coverage |

### Một chuỗi chẩn đoán tiết kiệm thời gian

```text
1. Xác nhận gốc collection, path và ansible-core version
2. ansible-test sanity --list-tests / integration --list-targets
3. Chạy đúng test hoặc target đang lỗi, tăng -v/-vvv có kiểm soát
4. Đọc lỗi ở layer tương ứng: import/docs/pytest/Jinja2/API/connection
5. Kiểm tra dependency và Python của đúng test container
6. Tạo regression test tối thiểu nếu là lỗi mới
7. Sửa mã hoặc fixture, chạy lại target đó
8. Chạy lại full sanity + units + integration phù hợp
9. Kiểm tra CI và môi trường hỗ trợ trước khi phát hành
```

Không công khai toàn bộ output test nếu có inventory nội bộ hoặc credential được injection. `-vvv` có thể làm log lớn hoặc chứa dữ liệu nhạy cảm khi chạy các integration tests trên API thật.

## 15. Thiết kế một bộ integration tests đáng tin cậy

**Một test tốt không chỉ kiểm tra câu lệnh chạy mà phải chứng minh trạng thái mong muốn.** Với custom module quản lý file, tài nguyên cloud hoặc thiết bị mạng, hãy kết hợp nhiều lớp xác minh:

| Câu hỏi kiểm thử | Điều kiện cần chứng minh |
| --- | --- |
| Module tạo resource đúng? | Resource có thật, xác nhận bằng phương pháp độc lập |
| Idempotence đúng? | Chạy lại input không đổi trả `changed: false` và không tạo thay đổi phụ |
| Check mode đúng? | Dự báo thay đổi nhưng không thay đổi thực tế |
| Diff mode đúng? | Before/after chính xác, không lộ secret |
| Error handling đúng? | Input sai hoặc thiếu quyền tạo lỗi rõ, không làm hỏng trạng thái |
| Cleanup đúng? | Test không để lại resource, tài khoản hoặc file không mong muốn |
| Version compatibility đúng? | Chạy trên Python/ansible-core/API versions đã công bố |
| Credential scope đúng? | Test dùng danh tính sandbox, không có quyền production |

### Fixture và isolation

Nên tạo resource bằng tên riêng theo lần test hoặc bằng `tempfile`/namespace tài nguyên thử nghiệm. Tránh dùng tên cố định dễ va chạm giữa hai CI jobs. Với các tests có side effects, tạo cleanup trong `always` khi thích hợp, hoặc trong teardown fixture, nhưng cũng phải có cơ chế dọn tài nguyên tồn dư khi runner bị hủy đột ngột.

Không dựa vào việc test chạy “một mình trên laptop” để giả định chạy song song trong CI cũng an toàn. Nếu API có rate limit chung, giới hạn số jobs/targets đồng thời; không tăng `forks` đến mức làm tài nguyên test bị khóa hoặc phát sinh HTTP 429.

### Tests có external dependency không nên trở thành unit tests giả

Một unit test được viết “gọi API cloud thật rồi assert JSON” dễ bị flaky do mạng/quota và cần credentials. Hãy mock lớp SDK ở unit tests, còn integration tests chạy với tài khoản thử nghiệm hoặc container service có lifecycle được kiểm soát.

## 16. Bài tập thực hành

### Bài tập 1 — Phân loại test theo yêu cầu

Cho bốn lỗi: (a) custom module thiếu `DOCUMENTATION`, (b) filter trả sai slug khi có hai dấu `-` liên tiếp, (c) plugin tải được ở Python nhưng Ansible không thấy qua FQCN, (d) module báo `changed: false` sau khi tạo resource thật. Hãy chọn sanity, unit hoặc integration làm lớp test chính và giải thích vì sao các lớp còn lại vẫn cần.

### Bài tập 2 — Cài đặt filter và unit tests

Tạo collection lab `examplecorp.ops_tools` theo cấu trúc mục 3; thêm `plugins/filter/slugify_label.py` và `tests/unit/plugins/filter/test_slugify_label.py`. Bổ sung test cho input toàn dấu cách, ký tự Unicode và các trường hợp dấu gạch ngang liên tiếp. Xác nhận hành vi mong muốn trước khi sửa plugin.

### Bài tập 3 — Chạy sanity một cách có chọn lọc

Trong gốc collection, chạy `ansible-test sanity --list-tests`, toàn bộ sanity rồi riêng `--test compile` hoặc `--test import`. Thử đưa một lỗi Python syntax có chủ đích **trong lab**, xác nhận sanity phát hiện, sửa lỗi và chạy lại. Không thêm ignore để làm mất lỗi.

### Bài tập 4 — Integration filter qua FQCN

Tạo target `filter_slugify_label` với `tasks/main.yml` ở mục 8. Chạy `ansible-test integration --list-targets` và đúng target trong Docker. Cố ý đổi tên filter được export trong `FilterModule.filters()`, quan sát lỗi loader/evaluation, khôi phục và xác nhận PASS.

### Bài tập 5 — Thiết kế kiểm thử custom module

Cho một module giả định tạo ConfigMap hoặc một file marker trong lab. Viết test plan cho tạo mới, chạy lặp idempotent, check mode không thay đổi thật, input sai, permission denied, cleanup và đối chiếu trạng thái bằng công cụ độc lập. Chỉ ra bước nào nhất thiết phải là integration test.

### Bài tập 6 — CI không dùng production secrets

Xem workflow minh họa mục 12, đề xuất cách pin `ansible-core`, GitHub Actions SHA và collection dependencies. Tách job sanity/unit không có credentials khỏi integration job cần sandbox API; giới hạn permissions và thời hạn secret của job sandbox.

### Bài tập 7 — Coverage và regression

Giả sử một lỗi mới khiến `normalize_label(None)` trả về chuỗi rỗng thay vì báo `AnsibleFilterError`. Viết test thất bại trước, sửa mã, chạy lại unit target và so sánh coverage. Giải thích vì sao việc tăng coverage chưa đủ nếu test chưa assert đúng giá trị/exception.

### Câu hỏi tự đánh giá

1. `ansible-test sanity` khác `ansible-test units` và `ansible-test integration` ở mục tiêu nào?
2. Vì sao phải chạy `ansible-test` ở thư mục `ansible_collections/<namespace>/<name>`?
3. `ansible-test units --docker default` có tương đương chạy playbook trong EE production không?
4. Tại sao unit test import được filter chưa chứng minh Ansible dùng được tên filter qua FQCN?
5. Đối với custom module, vì sao cần xác minh trạng thái bằng một module/API khác?
6. Vì sao chạy lại module và thấy `changed: false` là một đặc tính quan trọng?
7. Khi nào integration test phải chạy trên hệ thống sandbox có credentials, và vì sao không dùng production?
8. `ansible-lint` và `ansible-playbook --syntax-check` có thay thế hoàn toàn `ansible-test` không?
9. Vì sao code coverage 100% vẫn có thể bỏ sót bug?
10. Nếu integration target không xuất hiện trong `--list-targets`, bạn cần kiểm tra điều gì trước tiên?

## 17. Kết luận: phối hợp các loại test theo rủi ro

**Sanity** giúp đảm bảo nội dung mở rộng tuân thủ chuẩn Ansible; **unit** chứng minh từng nhánh logic Python; **integration** xác nhận modules/plugins hoạt động khi Ansible thực sự tải và thực thi chúng. Để phát triển một collection bền vững, tổ chức mã đúng đường dẫn `ansible_collections/namespace/name`, chạy `ansible-test` từ gốc collection, giữ tests gần plugin cần kiểm tra, xây dựng fixture cô lập và luôn xác minh hành vi thực tế, đặc biệt idempotence, check mode và lỗi dự kiến.

Đưa các phép kiểm tra nhanh vào mỗi pull request, chỉ chạy tests có side effects trong môi trường sandbox với quyền tối thiểu, pin versions/dependencies và ghi lại kết quả CI. Khi nội dung mở rộng được dùng trong roles, inventory, playbook hoặc Execution Environment vận hành production, tiếp tục kiểm tra compatibility, bảo mật và health thực tế. `ansible-test` là **điểm kiểm soát chất lượng cho mã mở rộng**, không phải giấy bảo đảm mọi thay đổi hạ tầng đều an toàn.

### Tài liệu tham khảo chính thức

- [Ansible: Testing collections — cấu trúc và ví dụ lệnh](https://docs.ansible.com/projects/ansible/latest/dev_guide/developing_collections_testing.html)
- [Ansible: Testing Ansible and Collections — cấu hình runner, container, venv và coverage](https://docs.ansible.com/projects/ansible/latest/dev_guide/testing_running_locally.html)
- [Ansible: Sanity Tests — cách chạy và lựa chọn `--test`](https://docs.ansible.com/projects/ansible/latest/dev_guide/testing_sanity.html)
- [Ansible: Sanity Tests index — danh sách kiểm tra dành cho collections](https://docs.ansible.com/projects/ansible/latest/dev_guide/testing/sanity/index.html)
- [Ansible: Unit Tests — pytest, fixtures và coverage](https://docs.ansible.com/projects/ansible/latest/dev_guide/testing_units.html)
- [Ansible: Integration Tests — chạy test targets](https://docs.ansible.com/projects/ansible/latest/dev_guide/testing_integration.html)
- [Ansible: Understanding integration tests — state, idempotence và check mode](https://docs.ansible.com/projects/ansible/latest/community/collection_contributors/collection_integration_about.html)
- [Ansible: Running integration tests for collections](https://docs.ansible.com/projects/ansible/latest/community/collection_contributors/collection_integration_running.html)
- [Ansible: Writing integration tests and target naming](https://docs.ansible.com/projects/ansible/latest/dev_guide/developing_collections_testing.html#adding-integration-tests)
- [Ansible: Developing plugins — Filter plugins](https://docs.ansible.com/projects/ansible/latest/plugins/filter.html)
- [Ansible: Adjacent YAML documentation files for filters and tests](https://docs.ansible.com/projects/ansible/latest/dev_guide/sidecar.html)
- [Ansible: Validating tasks with check mode and diff mode](https://docs.ansible.com/projects/ansible/latest/playbook_guide/playbooks_checkmode.html)
- [Ansible: Creating modules — documentation and argument specification](https://docs.ansible.com/projects/ansible/latest/dev_guide/developing_modules_documenting.html)
