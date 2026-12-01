# Xây mô hình catalog liên kết dịch vụ, chủ sở hữu, kho mã và môi trường

Một Internal Developer Platform (IDP) cần một service catalog đủ tin cậy để lập trình viên tìm được dịch vụ, biết ai chịu trách nhiệm, mở đúng kho mã và hiểu dịch vụ có thể triển khai tới những môi trường nào. Catalog chỉ thực sự hữu ích khi các bản ghi được liên kết bằng định danh ổn định và các liên kết đó được kiểm tra.

Trong bài lab này, bạn xây một catalog mẫu cho dịch vụ **Orders API**. Bạn sẽ tạo bản ghi cho dịch vụ, đội sở hữu, kho mã và ba môi trường; nối chúng thành một mô hình có thể truy vấn; sau đó kiểm tra tính toàn vẹn bằng quy tắc thủ công và một chương trình xác thực tùy chọn. Bài lab chỉ tạo dữ liệu mô phỏng. Không cần truy cập hạ tầng thật và không thực hiện triển khai.

## Mục tiêu học tập

Sau khi hoàn thành, bạn có thể:

- Phân biệt bản ghi dịch vụ, đội sở hữu, kho mã và môi trường trong service catalog.
- Chọn định danh ổn định cho từng thực thể và biểu diễn quan hệ bằng ID tham chiếu.
- Xây dựng một bản ghi dịch vụ có liên kết tới đúng đội, kho mã và các môi trường.
- Phát hiện liên kết bị thiếu, định danh trùng, quyền sở hữu không nhất quán và chính sách môi trường không an toàn.
- Chuẩn bị bằng chứng để một nhóm nền tảng có thể đánh giá chất lượng catalog trước khi tích hợp vào IDP.

## Thời lượng và điều kiện tiên quyết

Thời lượng gợi ý: 90–120 phút.

Bạn cần biết đọc cấu trúc YAML cơ bản, hiểu khái niệm dịch vụ phần mềm, nhóm chịu trách nhiệm, kho mã Git và môi trường phát triển. Chuẩn bị một trình soạn thảo văn bản và một thư mục làm việc cục bộ. Nếu muốn chạy chương trình kiểm tra ở phần cuối, cần Python 3 và thư viện PyYAML.

Không cần tài khoản cloud, quyền quản trị cụm Kubernetes, quyền ghi vào kho mã dùng chung hoặc thông tin xác thực của hệ thống nội bộ.

## Kịch bản và mô hình cần xây dựng

Một nhóm thương mại điện tử đang đưa các dịch vụ vào IDP. Lập trình viên cần mở catalog và trả lời nhanh các câu hỏi:

1. Dịch vụ này là gì và đang ở trạng thái vòng đời nào?
2. Đội nào chịu trách nhiệm vận hành và tiếp nhận sự cố?
3. Kho mã chính thức nằm ở đâu?
4. Dịch vụ có những môi trường nào và chính sách triển khai của từng môi trường ra sao?

Bạn sẽ mô hình hóa một dịch vụ tên Orders API thuộc miền Commerce. Dịch vụ do đội Commerce Engineering sở hữu, mã nguồn nằm trong một kho Git nội bộ và có ba môi trường Development, Staging, Production.

Các quan hệ chính:

~~~mermaid
flowchart LR
    S["Service: svc-orders-api"]
    T["Team: team-commerce"]
    R["Repository: repo-orders-api"]
    D["Environment: env-dev"]
    ST["Environment: env-staging"]
    P["Environment: env-prod"]

    S -->|"owner_team_id"| T
    S -->|"repository_id"| R
    S -->|"environment_ids"| D
    S -->|"environment_ids"| ST
    S -->|"environment_ids"| P
    R -->|"owner_team_id"| T
~~~

Quan hệ được lưu bằng ID, không dựa vào tên hiển thị. Tên đội hoặc tên kho mã có thể thay đổi; ID ổn định giúp liên kết không bị hỏng khi thông tin trình bày thay đổi. Bản ghi Repository cũng lưu đội sở hữu để có thể phát hiện trường hợp dịch vụ và kho mã khai báo hai đội khác nhau.

## Phần 1 — Tạo cấu trúc catalog

Tạo thư mục làm việc với cấu trúc sau:

~~~text
catalog-lab/
  catalog/
    teams/
      team-commerce.yaml
    repositories/
      repo-orders-api.yaml
    environments/
      env-dev.yaml
      env-staging.yaml
      env-prod.yaml
    services/
      svc-orders-api.yaml
  tools/
    validate_catalog.py
  evidence/
~~~

Mỗi file YAML đại diện cho một thực thể. Cách chia thư mục theo loại thực thể giúp người quản lý catalog tìm và kiểm tra dữ liệu dễ dàng. Trong một nền tảng thật, dữ liệu có thể được lưu trong Git, cơ sở dữ liệu hoặc service catalog API; cấu trúc logic và quy tắc tham chiếu vẫn cần rõ ràng.

Trước khi nhập dữ liệu, thống nhất quy tắc đặt ID:

| Loại thực thể | Tiền tố | Ví dụ |
|---|---|---|
| Dịch vụ | `svc-` | `svc-orders-api` |
| Đội | `team-` | `team-commerce` |
| Kho mã | `repo-` | `repo-orders-api` |
| Môi trường | `env-` | `env-dev` |

ID phải duy nhất trong catalog, dễ đọc và không chứa thông tin thay đổi thường xuyên như tên người phụ trách hoặc tên nhánh Git. Không dùng URL làm ID vì URL có thể đổi khi di chuyển kho mã.

## Phần 2 — Khai báo đội sở hữu

Mở file `catalog/teams/team-commerce.yaml` và nhập:

~~~yaml
id: team-commerce
kind: team
name: Commerce Engineering
contact:
  channel: "#team-commerce"
  escalation: "on-call-commerce"
status: active
~~~

Bản ghi đội là nguồn tham chiếu cho quyền sở hữu. Trường `contact` chỉ chứa kênh liên hệ mẫu; trong catalog thực tế, hãy dùng kênh đã được tổ chức xác nhận và bảo đảm người dùng có quyền truy cập. Tránh ghi thông tin cá nhân hoặc bí mật vào catalog.

Kiểm tra:

- ID là `team-commerce` và được dùng nhất quán ở các bản ghi khác.
- Tên hiển thị giúp người đọc nhận biết đội.
- Có cách liên hệ hoặc chuyển cấp xử lý sự cố.
- Trạng thái `active` phản ánh đội còn chịu trách nhiệm.

Nếu tổ chức có khái niệm domain hoặc business unit, bạn có thể bổ sung sau khi schema catalog quy định rõ các trường đó. Không tự thêm trường tùy ý nếu bộ nhập dữ liệu của IDP chưa hỗ trợ.

## Phần 3 — Khai báo kho mã

Mở file `catalog/repositories/repo-orders-api.yaml`:

~~~yaml
id: repo-orders-api
kind: repository
name: Orders API source
url: "https://git.example.com/commerce/orders-api"
default_branch: main
visibility: internal
owner_team_id: team-commerce
status: active
~~~

URL trên là địa chỉ minh họa thuộc miền ví dụ, không phải kho mã thật. Khi thực hành trong môi trường riêng, chỉ thay bằng URL thử nghiệm mà bạn được phép sử dụng.

Trường `owner_team_id` trỏ về đội đã khai báo ở phần trước. Nhờ đó, catalog có thể hiển thị đội chịu trách nhiệm cho kho mã và đối chiếu với đội sở hữu dịch vụ.

Kiểm tra:

- `id` không trùng với ID của kho mã khác.
- URL có thể truy cập bởi đúng nhóm người dùng dự kiến; không đưa token hoặc thông tin xác thực vào URL.
- `default_branch` khớp với nhánh mặc định thực tế của kho mã mẫu.
- `owner_team_id` tồn tại trong tập bản ghi đội.

## Phần 4 — Khai báo các môi trường

Mỗi môi trường cần ID riêng, tên dễ hiểu, phân loại rõ ràng và chính sách triển khai. Tạo ba file sau.

File `catalog/environments/env-dev.yaml`:

~~~yaml
id: env-dev
kind: environment
name: Development
class: development
target_ref: platform-target-dev
deploy_policy:
  approval_required: false
  checks:
    - ci_passed
status: active
~~~

File `catalog/environments/env-staging.yaml`:

~~~yaml
id: env-staging
kind: environment
name: Staging
class: staging
target_ref: platform-target-staging
deploy_policy:
  approval_required: false
  checks:
    - ci_passed
    - integration_tests_passed
status: active
~~~

File `catalog/environments/env-prod.yaml`:

~~~yaml
id: env-prod
kind: environment
name: Production
class: production
target_ref: platform-target-prod
deploy_policy:
  approval_required: true
  approval_group: release-approvers
  checks:
    - ci_passed
    - integration_tests_passed
    - release_approved
status: active
~~~

`target_ref` là tham chiếu tới đích triển khai do hệ thống hạ tầng quản lý. Trong bài lab, các giá trị này chỉ là ID giả lập. Catalog không cần lưu kubeconfig, mật khẩu, khóa truy cập hoặc thông tin kết nối bí mật.

Chính sách mẫu thể hiện mức kiểm soát tăng dần theo môi trường. Development cho phép luồng tự động sau khi CI đạt; Staging yêu cầu thêm kiểm thử tích hợp; Production yêu cầu phê duyệt phát hành. Một tổ chức có thể áp dụng quy trình khác, nhưng chính sách Production phải được xác định rõ và không được vô tình nới lỏng khi sao chép cấu hình.

Kiểm tra từng file:

- `class` thuộc tập giá trị mà schema quy định, ở đây là `development`, `staging` hoặc `production`.
- `target_ref` có định dạng ID và được hệ thống nền tảng nhận diện trong môi trường thật.
- Môi trường Production có `approval_required: true`.
- Các bước kiểm tra trong `checks` phản ánh chính sách đã được nhóm nền tảng và nhóm dịch vụ thống nhất.

## Phần 5 — Kết nối các thực thể vào bản ghi dịch vụ

Mở file `catalog/services/svc-orders-api.yaml`:

~~~yaml
id: svc-orders-api
kind: service
name: Orders API
description: API quản lý vòng đời đơn hàng của miền Commerce.
domain: commerce
lifecycle: production
criticality: tier-2
owner_team_id: team-commerce
repository_id: repo-orders-api
environment_ids:
  - env-dev
  - env-staging
  - env-prod
documentation_url: "https://docs.example.com/services/orders-api"
tags:
  - commerce
  - backend
  - api
status: active
~~~

Đây là bản ghi trung tâm mà người dùng IDP thường mở đầu tiên. Các trường tham chiếu nối dịch vụ với đội, kho mã và môi trường. Trường `lifecycle` mô tả giai đoạn của dịch vụ; `criticality` mô tả mức độ quan trọng theo quy ước của tổ chức. Hai trường này không thay thế chính sách triển khai của môi trường.

Đọc lại bản ghi và lần theo từng liên kết:

1. Lấy `owner_team_id`, mở bản ghi đội và xác nhận đội tồn tại.
2. Lấy `repository_id`, mở bản ghi kho mã và xác nhận URL cùng đội sở hữu.
3. Lần lượt lấy từng ID trong `environment_ids`, mở bản ghi môi trường tương ứng.
4. Xác nhận Production yêu cầu phê duyệt.
5. Kiểm tra các URL tài liệu và kho mã là URL minh họa hợp lệ về cú pháp, không chứa thông tin xác thực.

Nếu một ID tham chiếu không có bản ghi tương ứng, catalog sẽ tạo liên kết hỏng. Nếu tên đội được sao chép trực tiếp vào nhiều file thay vì dùng ID, việc đổi tên sẽ buộc bạn cập nhật nhiều nơi và dễ tạo dữ liệu không nhất quán.

## Phần 6 — Kiểm tra tính toàn vẹn của catalog

Trước hết, dùng bảng kiểm thủ công:

| Quy tắc | Cách kiểm tra | Kết quả mong đợi |
|---|---|---|
| ID duy nhất | So sánh ID trong từng nhóm thực thể | Không có ID trùng |
| Chủ sở hữu dịch vụ hợp lệ | Đối chiếu `owner_team_id` với file đội | Tìm thấy `team-commerce` |
| Kho mã hợp lệ | Đối chiếu `repository_id` với file kho mã | Tìm thấy `repo-orders-api` |
| Chủ sở hữu thống nhất | So sánh đội của dịch vụ và kho mã | Cùng là `team-commerce` |
| Môi trường hợp lệ | Đối chiếu từng phần tử `environment_ids` | Tìm thấy đủ ba môi trường |
| Production có kiểm soát | Kiểm tra `approval_required` và `approval_group` | Bắt buộc phê duyệt |
| Không có bí mật | Rà soát URL và các trường văn bản | Không có token, mật khẩu hoặc khóa |

Ghi kết quả vào `evidence/catalog-validation.md`, gồm thời điểm kiểm tra, người thực hiện, số bản ghi theo loại, từng quy tắc PASS/FAIL và mô tả cách sửa lỗi. Không ghi token, mật khẩu hoặc dữ liệu nhạy cảm vào bằng chứng.

### Tùy chọn: tự động hóa kiểm tra tham chiếu

Nếu có Python 3, cài PyYAML trong môi trường làm việc phù hợp:

~~~bash
python -m pip install PyYAML
~~~

Tạo file `tools/validate_catalog.py` với nội dung:

~~~python
from pathlib import Path
import yaml

ROOT = Path("catalog")
errors = []


def load_records(folder_name):
    folder = ROOT / folder_name
    records = []

    for path in sorted(folder.glob("*.yaml")):
        try:
            data = yaml.safe_load(path.read_text(encoding="utf-8"))
        except Exception as exc:
            errors.append(f"{path}: YAML không hợp lệ: {exc}")
            continue

        if not isinstance(data, dict):
            errors.append(f"{path}: nội dung phải là một object YAML")
            continue

        data["_source"] = str(path)
        records.append(data)

    return records


def make_index(records, label):
    index = {}

    for record in records:
        record_id = record.get("id")
        source = record.get("_source", label)

        if not record_id:
            errors.append(f"{source}: thiếu id")
        elif record_id in index:
            errors.append(f"{source}: id bị trùng: {record_id}")
        else:
            index[record_id] = record

    return index


teams = make_index(load_records("teams"), "teams")
repositories = make_index(load_records("repositories"), "repositories")
environments = make_index(load_records("environments"), "environments")
services = make_index(load_records("services"), "services")

for repo in repositories.values():
    owner_id = repo.get("owner_team_id")
    if owner_id not in teams:
        errors.append(
            f"{repo['_source']}: owner_team_id không tồn tại: {owner_id}"
        )

for service in services.values():
    source = service["_source"]
    owner_id = service.get("owner_team_id")
    repo_id = service.get("repository_id")

    if owner_id not in teams:
        errors.append(f"{source}: owner_team_id không tồn tại: {owner_id}")

    repo = repositories.get(repo_id)
    if repo is None:
        errors.append(f"{source}: repository_id không tồn tại: {repo_id}")
    elif repo.get("owner_team_id") != owner_id:
        errors.append(
            f"{source}: đội sở hữu dịch vụ không khớp đội sở hữu kho mã"
        )

    env_ids = service.get("environment_ids", [])
    if not isinstance(env_ids, list):
        errors.append(f"{source}: environment_ids phải là một danh sách")
        continue

    for env_id in env_ids:
        env = environments.get(env_id)
        if env is None:
            errors.append(f"{source}: environment_id không tồn tại: {env_id}")
            continue

        policy = env.get("deploy_policy") or {}
        if (
            env.get("class") == "production"
            and policy.get("approval_required") is not True
        ):
            errors.append(
                f"{env['_source']}: Production phải yêu cầu phê duyệt"
            )

if errors:
    print("FAIL - Catalog có vấn đề:")
    for error in errors:
        print(f"- {error}")
    raise SystemExit(1)

print(
    "PASS - "
    f"{len(services)} service, "
    f"{len(teams)} team, "
    f"{len(repositories)} repository, "
    f"{len(environments)} environment; "
    "các tham chiếu đã kiểm tra đều hợp lệ."
)
~~~

Chạy từ thư mục `catalog-lab/`:

~~~bash
python tools/validate_catalog.py
~~~

Với bộ dữ liệu mẫu, kết quả mong đợi có dạng:

~~~text
PASS - 1 service, 1 team, 1 repository, 3 environment; các tham chiếu đã kiểm tra đều hợp lệ.
~~~

Chương trình kiểm tra cú pháp YAML, ID trong từng loại thực thể, tham chiếu đội và kho mã, tính nhất quán của quyền sở hữu, các môi trường được liên kết và yêu cầu phê duyệt cho Production. Đây là bộ kiểm tra tối thiểu cho bài lab; catalog thực tế còn cần schema validation, kiểm tra quyền truy cập URL, kiểm tra trạng thái nguồn dữ liệu và quy trình xử lý bản ghi lỗi.

## Phần 7 — Thử nghiệm lỗi và xác nhận khả năng phát hiện

Tạo một bản sao dữ liệu hoặc dùng nhánh làm việc riêng trước khi thử lỗi. Mỗi lần chỉ thay đổi một thuộc tính, chạy lại bảng kiểm hoặc chương trình xác thực, ghi lại thông báo và khôi phục dữ liệu đúng trước khi thử tình huống kế tiếp.

| Tình huống | Thay đổi thử nghiệm | Lỗi cần phát hiện | Cách khôi phục |
|---|---|---|---|
| Đội không tồn tại | Đổi `owner_team_id` thành `team-comerce` | Tham chiếu tới đội không có trong catalog | Đổi lại `team-commerce` |
| Kho mã không tồn tại | Đổi `repository_id` thành `repo-orders` | Không tìm thấy bản ghi kho mã | Đổi lại `repo-orders-api` |
| Chủ sở hữu lệch nhau | Đặt `owner_team_id` trong kho mã thành `team-platform` | Dịch vụ và kho mã có đội sở hữu khác nhau | Xác nhận chủ sở hữu chính thức rồi đồng bộ hai bản ghi |
| Môi trường không tồn tại | Thêm `env-qa` vào `environment_ids` nhưng không tạo bản ghi | Liên kết môi trường bị treo | Tạo bản ghi hợp lệ hoặc bỏ tham chiếu sai |
| Production thiếu phê duyệt | Đặt `approval_required: false` trong `env-prod.yaml` | Chính sách Production không đạt yêu cầu tối thiểu của lab | Khôi phục thành `true` |
| ID bị trùng | Sao chép một file môi trường và giữ nguyên ID | Hai bản ghi cùng định danh | Đặt ID riêng và cập nhật các tham chiếu liên quan |

Với mỗi tình huống, ghi lại ba điều: dữ liệu đã thay đổi, dấu hiệu xác thực phát hiện được và cách khôi phục. Nếu công cụ không phát hiện được một lỗi mà bảng kiểm yêu cầu, hãy ghi đó là khoảng trống của bộ xác thực và đề xuất một quy tắc bổ sung.

## Phần 8 — Đánh giá catalog dưới góc nhìn người dùng IDP

Sau khi mọi kiểm tra đạt, mô phỏng cách một lập trình viên sử dụng catalog. Từ bản ghi `svc-orders-api`, người dùng phải tìm được thông tin trong một lần tra cứu:

| Thông tin trên trang dịch vụ | Giá trị từ catalog |
|---|---|
| Tên dịch vụ | Orders API |
| Miền nghiệp vụ | commerce |
| Đội sở hữu | Commerce Engineering |
| Kênh hỗ trợ | `#team-commerce` |
| Kho mã | `https://git.example.com/commerce/orders-api` |
| Nhánh mặc định | `main` |
| Môi trường | Development, Staging, Production |
| Điều kiện Production | CI, kiểm thử tích hợp và phê duyệt phát hành |

Hãy tự trả lời:

- Người mới vào nhóm có biết liên hệ ai khi dịch vụ gặp sự cố không?
- Người dùng có thể mở đúng kho mã mà không cần tìm kiếm thủ công không?
- Có thể phân biệt môi trường thử nghiệm với Production không?
- Catalog có thể giải thích vì sao Production yêu cầu phê duyệt không?
- Nếu đội sở hữu thay đổi, cần cập nhật những bản ghi nào và làm thế nào để phát hiện bản ghi chưa được cập nhật?

Một trang catalog tốt giúp người dùng hành động tiếp theo với ít phỏng đoán hơn. Các liên kết phải dẫn tới nguồn có thẩm quyền, trạng thái phải được cập nhật và thông tin liên hệ phải có người chịu trách nhiệm duy trì.

## Sản phẩm bàn giao và bằng chứng

Hoàn tất bài lab khi thư mục làm việc có:

1. Một bản ghi đội trong `catalog/teams/`.
2. Một bản ghi kho mã trong `catalog/repositories/`.
3. Ba bản ghi môi trường trong `catalog/environments/`.
4. Một bản ghi dịch vụ trong `catalog/services/` liên kết đúng tới các bản ghi trên.
5. Kết quả kiểm tra tính toàn vẹn, gồm bảng PASS/FAIL hoặc đầu ra của chương trình xác thực.
6. Nhật ký thử lỗi và khôi phục trong `evidence/catalog-validation.md`.
7. Một ảnh chụp hoặc bản mô tả ngắn trang dịch vụ mô phỏng, thể hiện đội sở hữu, kho mã và môi trường.

Bằng chứng cần chỉ rõ phiên bản dữ liệu đã kiểm tra. Nếu bạn thay đổi catalog sau khi chạy xác thực, hãy chạy lại và lưu kết quả mới. Không dùng ảnh chụp cũ để chứng minh trạng thái hiện tại.

## Tiêu chí hoàn thành

- [ ] Có đủ bốn loại thực thể: service, team, repository và environment.
- [ ] Mọi ID tham chiếu từ dịch vụ đều trỏ tới bản ghi tồn tại.
- [ ] Đội sở hữu trong bản ghi dịch vụ khớp với đội sở hữu kho mã.
- [ ] Dịch vụ liên kết tới đủ Development, Staging và Production.
- [ ] Production yêu cầu phê duyệt và khai báo nhóm phê duyệt.
- [ ] Không có thông tin bí mật trong YAML, URL hoặc bằng chứng.
- [ ] Các tình huống lỗi đã được phát hiện và khôi phục.
- [ ] Kết quả xác thực cuối cùng là PASS và bằng chứng khớp với dữ liệu đã kiểm tra.

## An toàn và dọn dẹp

Bài lab dùng dữ liệu giả lập. Không nhập token, mật khẩu, khóa SSH, kubeconfig, connection string hoặc dữ liệu cá nhân vào catalog. Không dùng URL thật nếu bạn chưa được phép công bố liên kết đó cho người đọc catalog.

Không kết nối `target_ref` mẫu tới cụm Production và không kích hoạt pipeline triển khai. Trường Production trong bài chỉ minh họa metadata và chính sách. Nếu thực hiện thử nghiệm trên catalog dùng chung, hãy làm theo quy trình thay đổi của tổ chức, dùng quyền tối thiểu và được chủ sở hữu dữ liệu chấp thuận trước khi ghi.

Sau khi lưu bằng chứng, có thể xóa thư mục `catalog-lab/` cục bộ hoặc giữ lại trong kho bài tập riêng. Chỉ xóa dữ liệu do chính bạn tạo trong bài lab; không xóa catalog dùng chung, kho mã của nhóm hoặc tài nguyên môi trường thật.

## Xử lý sự cố thường gặp

| Hiện tượng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Trình phân tích báo lỗi YAML | Thụt lề không nhất quán, thiếu dấu `:`, dùng tab | Dùng dấu cách, căn lề nhất quán và kiểm tra lại dòng được báo |
| Không tìm thấy đội sở hữu | ID tham chiếu sai hoặc file đội chưa được tạo | Kiểm tra `id` trong file đội và `owner_team_id` ở dịch vụ/kho mã |
| Không tìm thấy kho mã | `repository_id` không khớp với `id` của file repository | Đối chiếu chính tả và hậu tố của ID |
| Chủ sở hữu không nhất quán | Đội trong dịch vụ khác đội trong repository | Xác minh quyền sở hữu thực tế rồi cập nhật các bản ghi có thẩm quyền |
| Không thấy môi trường trên trang dịch vụ | Thiếu ID trong `environment_ids` hoặc file môi trường không hợp lệ | Kiểm tra danh sách tham chiếu và bản ghi môi trường |
| Bộ xác thực báo Production thiếu phê duyệt | `approval_required` không phải giá trị boolean `true` hoặc thiếu nhóm phê duyệt | Đặt `approval_required: true`, khai báo `approval_group` và chạy lại |
| URL không mở được | URL ví dụ chưa được thay bằng địa chỉ hợp lệ trong môi trường thử nghiệm, hoặc quyền truy cập không phù hợp | Xác nhận URL và quyền với chủ sở hữu kho mã; không nhúng thông tin xác thực vào URL |
| Chương trình xác thực không chạy | Chưa cài PyYAML hoặc chạy sai thư mục | Cài PyYAML trong môi trường phù hợp và chạy lệnh từ `catalog-lab/` |

## Câu hỏi phản tư

1. Vì sao bản ghi dịch vụ nên tham chiếu đội và kho mã bằng ID thay vì sao chép tên hoặc URL vào nhiều nơi?
2. Nếu một đội đổi tên hoặc một kho mã được di chuyển, quy trình cập nhật catalog cần diễn ra như thế nào để không tạo liên kết hỏng?
3. Ai nên là chủ sở hữu dữ liệu của từng loại thực thể: nhóm nền tảng, nhóm dịch vụ hay nhóm quản trị danh mục? Vì sao?
4. Ngoài các kiểm tra trong bài lab, bạn sẽ bổ sung kiểm tra nào để phát hiện URL đã lỗi thời, đội không còn hoạt động hoặc môi trường không còn được cấp phép?
5. Khi catalog được dùng để mở quyền self-service, dữ liệu nào cần xác minh trước khi cho phép người dùng yêu cầu triển khai tới Production?

Hãy kết thúc bằng một đề xuất ngắn: chọn một quy tắc kiểm tra cần tự động hóa đầu tiên trong IDP của bạn, nêu lỗi mà quy tắc đó ngăn chặn và chỉ ra nhóm chịu trách nhiệm duy trì quy tắc.
# Xây mô hình catalog liên kết dịch vụ, chủ sở hữu, kho mã và môi trường

## 1. Giới thiệu bài thực hành

Bài thực hành này hướng dẫn người học xây dựng một mô hình Service Catalog có thể trả lời các câu hỏi vận hành cơ bản: service nào đang tồn tại, team nào chịu trách nhiệm, source code nằm ở đâu, service thuộc hệ thống nghiệp vụ nào và được liên kết với môi trường/tài nguyên nào.

Trong Internal Developer Platform (IDP), catalog là bản đồ để developer khám phá phần mềm và định tuyến công việc. Khi một service gặp sự cố, người trực cần tìm owner và runbook; khi cần thay đổi API, developer cần biết repository và consumer; khi kiểm tra một môi trường, platform operator cần biết workload nào liên quan. Nếu metadata phân tán hoặc không có quan hệ rõ ràng, các nhóm phải hỏi nhau qua chat, duy trì spreadsheet thủ công hoặc suy đoán từ tên repository.

Bài dùng Backstage Software Catalog làm ví dụ vì đây là một mô hình phổ biến cho developer portal. Các khái niệm vẫn áp dụng được cho catalog khác. Người học sẽ tạo các entity cho Domain, System, Group, Component, API và Resource; liên kết service với owner, repository, API và development environment; đăng ký descriptor vào catalog; rồi kiểm tra đồ thị quan hệ và chất lượng metadata.

Tình huống xuyên suốt là service `order-status-api` của team Commerce. Service có repository riêng, thuộc system `order-management`, cung cấp một API và phụ thuộc vào database cùng môi trường development. Tất cả dữ liệu đều là ví dụ trong sandbox.

## 2. Mục tiêu học tập

Sau bài thực hành, người học có thể:

- Giải thích vai trò của Software Catalog trong IDP.
- Phân biệt Domain, System, Component, API, Resource, Group và User.
- Xác định nguồn dữ liệu và owner của từng loại metadata.
- Viết descriptor YAML cho team, domain, system, service, API và resource.
- Liên kết service với owner, repository, API và environment/resource.
- Đăng ký hoặc đồng bộ catalog location theo quy trình của môi trường lab.
- Kiểm tra entity reference, relation, metadata và trạng thái ingestion.
- Nhận biết metadata stale, orphan entity và quan hệ khai báo sai.
- Đề xuất quy tắc quản trị để catalog duy trì độ tin cậy.

## 3. Kịch bản và mô hình mục tiêu

Team Commerce đang phát triển `order-status-api`, một REST API tra cứu trạng thái đơn hàng. Developer muốn từ một trang service có thể tìm được owner, repository, API contract, system nghiệp vụ, database dependency và môi trường development.

Mô hình mục tiêu:

```mermaid
flowchart TD
    D[Domain: commerce] --> S[System: order-management]
    G[Group: team-commerce] --> S
    G --> C[Component: order-status-api]
    S --> C
    C --> A[API: order-status-api]
    C --> E[Resource: commerce-development]
    C --> R[Resource: orders-db-development]
    C -. source location .-> REPO[Repository: order-status-api]
```

Sơ đồ mô tả quan hệ ở mức khái niệm. Trong Backstage, các entity core có quan hệ được tạo từ những field như `owner`, `system`, `providesApis` và `dependsOn`. Repository thường được hiển thị qua annotation/link tới source control; nó không mặc nhiên là một entity core riêng. Environment có thể được mô hình hóa như một Resource entity hoặc bằng một entity kind mở rộng nếu tổ chức cần quan hệ triển khai chuyên biệt.

## 4. Phạm vi lab và điều kiện an toàn

Thực hiện trong catalog sandbox hoặc namespace thử nghiệm. Không đăng ký descriptor có URL hoặc metadata nhạy cảm từ hệ thống production nếu chưa được phép.

Trước khi bắt đầu, xác nhận:

- Có quyền xem catalog và đăng ký location theo quy trình lab.
- Có repository thử nghiệm hoặc thư mục descriptor do người hướng dẫn cung cấp.
- Có team/group và project sandbox hợp lệ.
- Các URL source control, TechDocs và environment là URL thử nghiệm được phép chia sẻ.
- Không đưa token, password, private key, secret reference có thể truy cập hoặc dữ liệu khách hàng vào descriptor.
- Không khai báo owner giả để vượt qua quyền hoặc làm sai lệch trách nhiệm.
- Không đăng ký location rộng trỏ tới repository không thuộc phạm vi lab.

Nếu không có Backstage portal, có thể hoàn thành phần thiết kế descriptor và kiểm tra schema bằng công cụ catalog được môi trường cung cấp. Ghi rõ phần nào được mô phỏng và phần nào đã được catalog backend ingest thực tế.

## 5. Chuẩn bị và cấu trúc thư mục

Chuẩn bị một thư mục descriptor có thể được đăng ký làm catalog location. Cấu trúc minh họa:

```text
catalog-lab/
  group-team-commerce.yaml
  domain-commerce.yaml
  system-order-management.yaml
  resource-commerce-development.yaml
  resource-orders-db-development.yaml
  api-order-status.yaml
  catalog-info.yaml
```

Mỗi file khai báo một entity để người học dễ review, version hóa và tìm lỗi. Tổ chức có thể dùng cách bố trí khác miễn là catalog location có thể đọc được và entity reference nhất quán.

### 5.1. Ghi nhận source of truth

Trước khi viết descriptor, xác định hệ thống nào có thẩm quyền cho từng trường:

| Thông tin | Source of truth gợi ý | Ai chịu trách nhiệm |
|---|---|---|
| User và team membership | Identity/organization directory | Identity hoặc IT team |
| Team owner | Organization directory hoặc ownership registry | Team owner/engineering management |
| Service name và mô tả | Repository descriptor/service registry | Service owner |
| Repository URL | Source control provider | Service owner/SCM integration |
| System/domain | Domain ownership registry/catalog governance | Domain owner |
| Environment inventory | Platform/cloud inventory | Platform operations |
| Database/resource inventory | Cloud provider/resource controller | Resource owner/platform team |
| API contract | API specification trong repository hoặc schema registry | API owner |

Không nên để nhiều nguồn cùng có quyền sửa một trường mà không có quy tắc ưu tiên. Khi có xung đột, cần biết nguồn nào thắng và ai xử lý dữ liệu sai.

## 6. Hiểu các loại entity trong catalog

Backstage Software Catalog dùng entity để biểu diễn các đối tượng và quan hệ trong hệ sinh thái phần mềm.

| Entity kind | Ý nghĩa | Ví dụ |
|---|---|---|
| Domain | Phạm vi năng lực nghiệp vụ lớn | `commerce` |
| System | Nhóm component/resource cùng tạo ra một năng lực | `order-management` |
| Component | Một đơn vị phần mềm có thể phát triển/vận hành | `order-status-api` |
| API | Giao diện do component cung cấp hoặc tiêu thụ | `order-status-api` |
| Resource | Tài nguyên mà phần mềm sử dụng hoặc phụ thuộc | Database, queue, environment resource |
| Group | Nhóm/tổ chức sở hữu phần mềm | `team-commerce` |
| User | Người dùng trong tổ chức | Một developer hoặc service owner |
| Location | Nguồn chứa descriptor được catalog đọc | Repository hoặc URL catalog location |

`Template` cũng có thể xuất hiện trong catalog để mô tả template có thể khởi tạo component. Bài tập tập trung vào service, owner, repository và environment nên không yêu cầu tạo template entity.

### 6.1. Entity identity

Một entity được định danh bởi kind, namespace và name. Ví dụ:

```text
component:default/order-status-api
group:default/team-commerce
system:default/order-management
resource:default/commerce-development
```

Namespace thường là `default` trong lab đơn giản. Ở tổ chức nhiều tenant hoặc domain, cần quy ước namespace rõ ràng. Tên entity nên ổn định, dễ đọc và không phụ thuộc vào display title có thể thay đổi.

## 7. Bước 1 — Khai báo Group làm chủ sở hữu

Tạo file `group-team-commerce.yaml`:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Group
metadata:
  name: team-commerce
  description: Nhóm phát triển và vận hành các dịch vụ Commerce
spec:
  type: team
  children: []
  members: []
```

Trong lab, danh sách `members` để rỗng nếu membership được đồng bộ từ identity provider hoặc organization provider. Không tự điền tên người dùng không có thật. Nếu catalog nhận Group từ nguồn tổ chức, hãy dùng entity được đồng bộ thay vì tạo một Group trùng.

Kiểm tra:

- `kind` là `Group`.
- `metadata.name` khớp với owner reference sẽ dùng ở Component/System.
- Group có mô tả đủ để phân biệt với team khác.
- Membership được lấy từ nguồn có thẩm quyền.

**Điều kiện hoàn thành:** xác định được entity Group đại diện cho team owner và nguồn dữ liệu membership.

## 8. Bước 2 — Khai báo Domain và System

Domain biểu diễn phạm vi nghiệp vụ lớn; System gom những component, API và resource cùng phục vụ một năng lực.

Tạo `domain-commerce.yaml`:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Domain
metadata:
  name: commerce
  description: Năng lực nghiệp vụ thương mại và đơn hàng
spec:
  owner: group:default/team-commerce
```

Tạo `system-order-management.yaml`:

```yaml
apiVersion: backstage.io/v1alpha1
kind: System
metadata:
  name: order-management
  description: Hệ thống quản lý vòng đời và trạng thái đơn hàng
spec:
  owner: group:default/team-commerce
  domain: domain:default/commerce
```

Kiểm tra:

- Domain có owner chịu trách nhiệm.
- System tham chiếu đúng Domain.
- Component sẽ tham chiếu System bằng entity reference hợp lệ.
- Domain/System mô tả phạm vi có ý nghĩa, không chỉ lặp lại tên team.

**Điều kiện hoàn thành:** catalog model thể hiện được quan hệ nghiệp vụ `commerce` chứa system `order-management` và owner có thể xác định.

## 9. Bước 3 — Mô hình hóa môi trường và database dưới dạng Resource

Trong catalog core, có thể biểu diễn một môi trường hoặc resource hạ tầng bằng entity kind `Resource`. `spec.type` mô tả loại resource theo quy ước của tổ chức. Với lab này, dùng `environment` cho môi trường development và `database` cho database sandbox.

Tạo `resource-commerce-development.yaml`:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Resource
metadata:
  name: commerce-development
  description: Môi trường development dùng chung cho workload Commerce trong lab
  tags:
    - development
    - sandbox
  annotations:
    platform.example.com/environment-name: development
    platform.example.com/environment-scope: commerce-sandbox
spec:
  type: environment
  owner: group:default/team-commerce
  system: system:default/order-management
```

Tạo `resource-orders-db-development.yaml`:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Resource
metadata:
  name: orders-db-development
  description: Database sandbox phục vụ order-status-api
  tags:
    - database
    - development
spec:
  type: database
  owner: group:default/team-commerce
  system: system:default/order-management
```

Annotations trong ví dụ là metadata tùy tổ chức; chúng không tự tạo quan hệ hoặc xác minh environment. Giá trị phải được đồng bộ với inventory thực tế nếu dùng cho vận hành.

### 9.1. Environment entity có giới hạn gì?

Backstage core không áp đặt một `Environment` kind chuẩn cho mọi tổ chức. Dùng `Resource` là cách đơn giản để đưa môi trường vào catalog. Nếu cần quan hệ ngữ nghĩa riêng như `deployedTo`, trạng thái deployment theo release hoặc nhiều runtime target, tổ chức có thể xây custom entity/processor/plugin và định nghĩa relation đó. Không nên giả định annotation tùy chỉnh tự sinh relation trong đồ thị.

Trong bài lab, Component sẽ dùng relation core `dependsOn` để liên kết với environment resource và database resource. Cách này tạo đường dẫn khám phá; nếu hệ thống cần phân biệt rõ “phụ thuộc” với “được triển khai lên”, hãy bổ sung relation/plugin chuyên biệt ở bước thiết kế sau.

**Điều kiện hoàn thành:** có Resource entity cho development environment và database sandbox, mỗi entity có owner/system rõ ràng.

## 10. Bước 4 — Khai báo API và hợp đồng của service

API entity giúp catalog biểu diễn interface được component cung cấp. Tạo `api-order-status.yaml`:

```yaml
apiVersion: backstage.io/v1alpha1
kind: API
metadata:
  name: order-status-api
  description: API đọc trạng thái đơn hàng cho môi trường thử nghiệm
spec:
  type: openapi
  lifecycle: experimental
  owner: group:default/team-commerce
  definition: |
    openapi: 3.0.3
    info:
      title: Order Status API
      version: 1.0.0
    paths:
      /orders/{orderId}/status:
        get:
          summary: Lấy trạng thái đơn hàng
          parameters:
            - name: orderId
              in: path
              required: true
              schema:
                type: string
          responses:
            '200':
              description: Trạng thái đơn hàng
```

Đây là contract rút gọn cho bài thực hành, không phải API production hoàn chỉnh. Không đưa endpoint nội bộ nhạy cảm hoặc dữ liệu mẫu có thể nhận diện khách hàng vào catalog công khai.

**Điều kiện hoàn thành:** API entity có owner và definition; người học hiểu API entity mô tả contract chứ không phải runtime endpoint.

## 11. Bước 5 — Khai báo Component và liên kết các entity

Tạo `catalog-info.yaml` trong repository `order-status-api`:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: order-status-api
  description: REST API tra cứu trạng thái đơn hàng
  tags:
    - rest
    - commerce
  annotations:
    backstage.io/source-location: url:https://git.example.internal/commerce/order-status-api
    backstage.io/techdocs-ref: dir:.
  links:
    - url: https://git.example.internal/commerce/order-status-api
      title: Source repository
      type: repository
    - url: https://docs.example.internal/commerce/order-status-api
      title: Service documentation
      type: documentation
spec:
  type: service
  lifecycle: experimental
  owner: group:default/team-commerce
  system: system:default/order-management
  providesApis:
    - api:default/order-status-api
  dependsOn:
    - resource:default/commerce-development
    - resource:default/orders-db-development
```

Thay các URL ví dụ bằng URL sandbox được cấp. `backstage.io/source-location` giúp liên kết nguồn; `links` hiển thị đường dẫn thân thiện trên trang entity. Repository được thể hiện bằng source metadata/link, không cần tạo một Resource entity riêng trừ khi tổ chức có nhu cầu inventory repository như một tài nguyên độc lập.

Các relation chính được suy ra từ spec:

- `owner` tạo quan hệ sở hữu tới Group.
- `system` liên kết Component với System.
- `providesApis` liên kết Component với API mà nó cung cấp.
- `dependsOn` liên kết Component với Resource cần cho hoạt động.
- `System` tham chiếu Domain qua `domain` và owner qua `owner`.

**Điều kiện hoàn thành:** Component có owner, system, repository link, API relation và các resource dependency đúng với kịch bản.

## 12. Bước 6 — Kiểm tra entity reference và naming

Backstage entity reference có dạng `kind:namespace/name`. Một số trường cho phép dạng rút gọn, nhưng dùng dạng đầy đủ giúp review dễ hơn và giảm nhầm lẫn khi có namespace khác nhau.

Đối chiếu các reference trong lab:

| Trường | Entity reference mong đợi |
|---|---|
| Component owner | `group:default/team-commerce` |
| Component system | `system:default/order-management` |
| System domain | `domain:default/commerce` |
| System owner | `group:default/team-commerce` |
| Component provides API | `api:default/order-status-api` |
| Component depends on environment | `resource:default/commerce-development` |
| Component depends on database | `resource:default/orders-db-development` |

Kiểm tra lỗi thường gặp:

- Sai kind, ví dụ tham chiếu `user` thay vì `group`.
- Sai namespace hoặc name khác chữ hoa/thường.
- Entity được tham chiếu chưa được đăng ký.
- Owner trỏ tới team cũ hoặc Group không còn hoạt động.
- System trỏ tới Domain sai.
- API name trùng với Component nhưng bị nhầm kind.
- Relation được ghi vào trường không được catalog hỗ trợ.

Không giải quyết lỗi reference bằng cách tạo entity giả. Hãy xác minh source of truth và sửa descriptor hoặc nguồn đồng bộ theo quyền được giao.

## 13. Bước 7 — Đăng ký catalog location

Các descriptor chỉ xuất hiện trong catalog sau khi catalog backend được cấu hình để đọc chúng. Tùy môi trường, người học có thể đăng ký location qua UI, file cấu hình quản trị hoặc integration với source control.

Quy trình khái quát:

1. Đẩy descriptor vào repository sandbox hoặc chuẩn bị URL được phép.
2. Mở catalog import/register flow của môi trường lab.
3. Cung cấp location trỏ tới `catalog-info.yaml` hoặc nguồn chứa các entity descriptor.
4. Xác nhận loại location và quyền đăng ký.
5. Chờ catalog backend ingest và xử lý entity.
6. Mở từng entity để xem trạng thái và relation.

Không tự sửa cấu hình catalog backend hoặc thêm location toàn tổ chức nếu bài lab chỉ cấp quyền đăng ký một repository. Nếu catalog location được quản lý tập trung, gửi yêu cầu cho platform operator và ghi lại request reference.

### 13.1. Location và entity source

Location chỉ ra nơi catalog tìm descriptor; nó không phải owner của entity và không chứng minh nội dung đáng tin. Nguồn cần được giới hạn theo repository/path được phép. Một location quá rộng có thể khiến catalog ingest nhiều entity ngoài dự kiến.

**Điều kiện hoàn thành:** catalog đã ingest các entity được giao hoặc người học có bằng chứng rõ ràng về bước đang chờ operator.

## 14. Bước 8 — Xác minh entity trong catalog

Mở catalog và tìm lần lượt:

1. `team-commerce` trong Groups.
2. `commerce` trong Domains.
3. `order-management` trong Systems.
4. `order-status-api` trong Components.
5. `order-status-api` trong APIs.
6. `commerce-development` và `orders-db-development` trong Resources.

Với mỗi entity, kiểm tra:

- Kind, namespace và name đúng.
- Description dễ hiểu.
- Owner đúng và có thể mở Group.
- Quan hệ system/domain đúng.
- Repository/documentation links hoạt động.
- API relation hiển thị đúng.
- Resource dependency hiển thị đúng.
- Lifecycle phản ánh đúng trạng thái service.
- Source location và thời điểm cập nhật có thể xác định.

Không chỉ kiểm tra mỗi trang entity. Hãy đi theo liên kết từ Component sang owner, System, API và Resource, rồi quay lại Component để xác nhận đồ thị hai chiều phù hợp.

**Điều kiện hoàn thành:** người khác có thể tìm service và lần theo các quan hệ quan trọng mà không phải biết trước repository URL.

## 15. Bước 9 — Kiểm tra repository và nguồn code

Trên trang Component, mở Source repository link. Xác minh:

- URL trỏ tới repository đúng.
- Repository thuộc organization/project được mong đợi.
- README và `catalog-info.yaml` nằm ở source đã khai báo.
- Owner trong catalog phù hợp với CODEOWNERS hoặc quy trình ownership của repository nếu có.
- Branch/release policy được quản lý ở source control.
- Tài liệu TechDocs hoặc link documentation đúng service.

Repository URL trong catalog là metadata để khám phá, không tự chứng minh người đang xem có quyền đọc repository. Source control provider vẫn phải enforce quyền truy cập. Không đưa token hoặc credential vào annotation hay link.

### 15.1. Repository có cần entity riêng không?

Với phần lớn service, annotation và link tới source repository là đủ. Nếu tổ chức cần quản lý repository như tài nguyên độc lập — ví dụ có lifecycle, owner riêng, nhiều service dùng chung hoặc inventory compliance — có thể biểu diễn nó bằng Resource hoặc custom entity theo model nội bộ. Cần tránh tạo entity trùng lặp chỉ để hiển thị một URL.

## 16. Bước 10 — Xác minh môi trường và resource mapping

Mở Resource `commerce-development`. Kiểm tra description, owner, system, tags và annotations. So sánh thông tin với environment inventory hoặc nguồn lab được chỉ định.

Đối với database resource, kiểm tra:

- Tên logical resource và loại database.
- Owner và system.
- Environment scope là development.
- Service nào phụ thuộc vào resource.
- Link tới dashboard hoặc inventory nếu có.
- Metadata có ghi rõ thời điểm đồng bộ hoặc nguồn dữ liệu không.

Không đưa hostname, connection string, secret hoặc credential vào catalog metadata. Có thể hiển thị link tới hệ thống quản lý resource; quyền truy cập thực tế vẫn do hệ thống đó kiểm soát.

Nếu Resource entity không phản ánh trạng thái provider hiện tại, ghi nhận catalog freshness gap. Không tự tạo thêm resource entity mới để “sửa” một mapping chưa rõ; trước tiên xác minh resource ID và owner với inventory source.

## 17. Bước 11 — Khảo sát quan hệ từ các hướng khác nhau

Thử trả lời các câu hỏi bằng catalog:

- Từ service, ai là owner?
- Service thuộc system/domain nào?
- Service cung cấp API nào?
- Service phụ thuộc vào database và environment resource nào?
- Từ một Group, có thể tìm các service do team sở hữu không?
- Từ một System, có thể khám phá các component liên quan không?
- Từ API entity, có thể lần về component cung cấp API không?
- Từ Resource, có thể tìm service phụ thuộc vào nó không?

Catalog relation thường có hướng và loại cụ thể. Ví dụ `ownedBy` và `ownerOf` là hai hướng của quan hệ ownership; `dependsOn` và `dependencyOf` là hai hướng của dependency. UI có thể hiển thị các relation ở tab hoặc card khác nhau.

Nếu một hướng không hiển thị, kiểm tra entity source, relation support và plugin UI trước khi kết luận dữ liệu không tồn tại. Một annotation tùy chỉnh chỉ hiển thị giá trị; nó không tự tạo relation trong catalog graph.

## 18. Bước 12 — Kiểm tra chất lượng metadata

Một catalog chỉ hữu ích nếu metadata đủ, đúng và được duy trì. Đánh giá entity theo checklist:

| Tiêu chí | Câu hỏi |
|---|---|
| Completeness | Có name, description, owner, system và source link cần thiết không? |
| Correctness | Owner, relation, lifecycle và URL có đúng không? |
| Consistency | Naming/tag/type có theo convention không? |
| Freshness | Metadata được cập nhật khi source/owner/resource thay đổi không? |
| Traceability | Có thể biết descriptor đến từ repository/location nào không? |
| Discoverability | Developer có tìm được service bằng tên, tag, team hoặc domain không? |
| Accountability | Có owner và quy trình xử lý entity stale/orphan không? |

Có thể dùng một checklist tối thiểu cho service:

- Có một owner Group hợp lệ.
- Có System và Domain hợp lý.
- Có repository link hoạt động.
- Có description và lifecycle.
- Có API relation nếu service cung cấp API.
- Có Resource dependency quan trọng.
- Có tài liệu hoặc runbook link.

Không phải mọi service đều có cùng loại dependency. Nếu field không áp dụng, không nên tạo quan hệ giả chỉ để đạt đủ số lượng metadata.

## 19. Bước 13 — Xử lý orphan, stale và duplicate entity

Các lỗi dữ liệu catalog thường gặp:

- **Orphan entity:** owner, system hoặc source location không còn tồn tại.
- **Stale metadata:** repository, team hoặc resource đã đổi nhưng catalog chưa cập nhật.
- **Duplicate entity:** cùng một service được đăng ký từ nhiều location hoặc tên khác nhau.
- **Broken reference:** descriptor trỏ tới entity không được ingest.
- **Wrong ownership:** service được gán cho team không chịu trách nhiệm.
- **Retired entity vẫn active:** service đã ngừng nhưng catalog vẫn hiển thị như đang vận hành.

Quy trình xử lý:

1. Xác định entity và source location.
2. Kiểm tra source of truth của field bị sai.
3. Liên hệ owner hoặc platform operator phù hợp.
4. Sửa descriptor hoặc integration tại nguồn có thẩm quyền.
5. Chạy lại ingestion/refresh theo quy trình lab.
6. Xác minh relation và trạng thái mới.
7. Ghi nhận thay đổi và người chịu trách nhiệm.

Không xóa entity trực tiếp trong catalog chỉ để làm sạch giao diện nếu source vẫn còn và sẽ được ingest lại. Cần sửa hoặc retire ở nguồn có thẩm quyền.

## 20. Bước 14 — Quản trị ownership và vòng đời service

Catalog cần có quy tắc để ownership không bị mất khi team đổi tên, thành viên rời nhóm hoặc service chuyển domain.

Một mô hình quản trị nên xác định:

- Ai được tạo Component entity?
- Ai được thay đổi `owner`, `system` và lifecycle?
- Group membership được đồng bộ từ đâu?
- Ai chịu trách nhiệm khi owner không còn tồn tại?
- Khi service chuyển team, cần approval hoặc handover nào?
- Khi service retired, catalog entity và Resource liên quan được xử lý ra sao?
- Bao lâu cần xác nhận lại owner và link?

Ownership trong catalog giúp tìm người chịu trách nhiệm nhưng không tự cấp quyền. Authorization phải được kiểm tra từ identity provider và policy backend. Một người có thể xem service mà không có quyền sửa metadata hoặc deploy service đó.

## 21. Bước 15 — Thử thay đổi metadata theo quy trình source control

Nếu lab cho phép sửa repository, thay đổi một trường an toàn như `description` hoặc thêm tag phù hợp. Tạo pull request/commit theo quy trình được cung cấp, sau đó chờ catalog ingestion.

Quan sát:

- Có thể tìm thấy descriptor trong repository không?
- Pull request có review/owner phù hợp không?
- Catalog có cập nhật sau merge không?
- Có thể xác định thời điểm metadata được refresh không?
- Nếu descriptor sai schema, lỗi được hiển thị ở đâu?
- Có cách quay lại commit trước không?

Không thay owner, system hoặc resource dependency trong môi trường thật nếu chưa có sự đồng ý của owner. Bài lab chỉ yêu cầu thay đổi metadata an toàn trong sandbox.

## 22. Bước 16 — Thiết kế kiểm tra tự động cho catalog

Trong môi trường thực tế, kiểm tra catalog nên được tự động hóa ở CI hoặc ingestion pipeline. Các rule có thể gồm:

- Descriptor parse được và đúng API version/kind.
- `metadata.name` theo naming convention.
- Component có description và owner.
- Owner reference tồn tại trong organization catalog.
- System/domain reference hợp lệ.
- Repository URL nằm trong source control domain được phép.
- Lifecycle nằm trong tập giá trị được hỗ trợ.
- Link documentation có thể kiểm tra.
- Không có secret hoặc credential trong descriptor.
- Relation không trỏ tới entity không tồn tại.

Kiểm tra tự động không thể xác minh mọi khía cạnh nghiệp vụ. Ví dụ, owner reference có thể tồn tại nhưng team đó không thực sự chịu trách nhiệm. Cần kết hợp policy validation với xác nhận của owner và audit định kỳ.

## 23. Bước 17 — Mô tả môi trường theo mức chi tiết phù hợp

Một organization có thể có nhiều environment: development, test, staging, production, region hoặc cluster. Không nên tạo một entity cho từng deployment instance nếu catalog chỉ cần mô tả các environment class dùng chung.

Chọn mức mô hình hóa theo câu hỏi cần trả lời:

| Nhu cầu | Mô hình gợi ý |
|---|---|
| Chỉ cần cho biết service có development/staging/production | Resource entity cho từng environment class |
| Cần link tới cluster/namespace cụ thể | Resource entity và annotations/links từ inventory |
| Cần theo dõi từng deployment/release | Deployment plugin hoặc entity model chuyên biệt |
| Cần quan hệ `deployedTo` có ngữ nghĩa | Custom relation/processor hoặc plugin được quản trị |
| Cần xem runtime health | Tích hợp monitoring/deployment source of truth |

Không nên nhét toàn bộ deployment history vào một descriptor tĩnh. Catalog mô tả topology và ownership; trạng thái runtime thay đổi nhanh nên lấy từ hệ thống vận hành phù hợp.

## 24. Bước 18 — Tổng hợp bằng chứng và đánh giá mô hình

Sau khi ingest và kiểm tra, lập bảng bằng chứng:

| Đối tượng | Entity reference | Bằng chứng |
|---|---|---|
| Team owner | `group:default/team-commerce` | Group page và membership source |
| Domain | `domain:default/commerce` | Domain page |
| System | `system:default/order-management` | System page và Domain relation |
| Service | `component:default/order-status-api` | Component page, owner và system relation |
| API | `api:default/order-status-api` | API page và provides relation |
| Development environment | `resource:default/commerce-development` | Resource page và dependency relation |
| Database | `resource:default/orders-db-development` | Resource page và dependency relation |
| Repository | URL từ Component source metadata | Repository mở đúng và source descriptor |

Ghi thêm:

- Catalog location đã đăng ký.
- Thời điểm ingestion/refresh.
- Entity nào thiếu hoặc có warning.
- Relation nào không xuất hiện như mong đợi.
- Metadata nào cần xác minh với owner.
- Các giới hạn của mô hình environment/repository.

## 25. Troubleshooting

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra/xử lý |
|---|---|---|
| Entity không xuất hiện | Location chưa đăng ký hoặc ingestion lỗi | Kiểm tra catalog location và processing status |
| YAML parse error | Indentation, quoting hoặc cấu trúc sai | Kiểm tra descriptor và lỗi parser |
| Owner relation không có | Group reference sai hoặc Group chưa ingest | Kiểm tra kind/namespace/name và source Group |
| System không hiển thị Domain | Domain reference sai hoặc entity thiếu | Kiểm tra `spec.domain` và Domain entity |
| Repository link sai | URL không đúng hoặc annotation/link lỗi | Mở URL và kiểm tra source metadata |
| API không liên kết Component | `providesApis` reference sai | Kiểm tra API entity và entity reference |
| Resource không liên kết service | `dependsOn` thiếu hoặc reference sai | Kiểm tra Resource entities và field `dependsOn` |
| Environment không rõ nghĩa | Mô hình Resource quá chung hoặc custom relation chưa có | Ghi rõ semantics; thiết kế extension nếu cần |
| Entity trùng | Nhiều location khai báo cùng entity | Xác định source of truth và gỡ đăng ký trùng theo quy trình |
| Metadata cũ | Ingestion chưa refresh hoặc source đã đổi | Kiểm tra thời điểm đồng bộ và owner |
| Entity bị orphan | Group/System/Location đã bị xóa hoặc đổi tên | Sửa reference tại source có thẩm quyền |

Khi báo platform operator, cung cấp entity reference, catalog location, thời điểm, lỗi processing và source repository. Không gửi token hoặc secret trong ticket.

## 26. Dọn dẹp sau lab

Sau khi nộp bằng chứng:

1. Nếu repository/descriptor chỉ dùng cho lab, retire hoặc xóa theo hướng dẫn của người quản lý sandbox.
2. Gỡ catalog location thử nghiệm theo quy trình được cấp quyền.
3. Xác nhận entity lab không còn được ingest từ location khác.
4. Không xóa Group/System/Resource dùng chung nếu còn entity khác tham chiếu.
5. Nếu entity cần giữ lại cho lớp học, cập nhật lifecycle/description theo hướng dẫn thay vì xóa.
6. Thu hồi credential tạm nếu được cấp.
7. Ghi nhận resource và entity còn tồn tại để tránh orphan.

Catalog location và entity có thể được tái tạo từ source. Xóa một entity trong UI mà không sửa nguồn có thể khiến nó xuất hiện lại ở lần ingest tiếp theo.

## 27. Tiêu chí đánh giá

| Tiêu chí | Đạt khi |
|---|---|
| Entity model | Phân biệt đúng Domain, System, Group, Component, API và Resource |
| Ownership | Component/System có owner reference hợp lệ |
| Repository | Source location/link trỏ đúng repository sandbox |
| Environment | Environment được mô hình hóa và có semantics được giải thích |
| Relationships | System, API và Resource relations được kiểm tra trong catalog |
| Ingestion | Descriptor được ingest hoặc trạng thái lỗi được giải thích bằng evidence |
| Data quality | Nhận biết missing, stale, orphan và duplicate metadata |
| Governance | Xác định được source of truth và owner của từng trường |
| Safety | Không đưa secret hoặc metadata production trái phép vào catalog |
| Reflection | Đề xuất được cải tiến có căn cứ cho catalog model |

Nếu lab không có quyền đăng ký location, người học vẫn có thể đạt phần thiết kế bằng cách validate descriptor và trình bày bằng chứng kiểm tra tĩnh; cần đánh dấu phần ingestion là chưa thực hiện thay vì khẳng định đã hoàn tất.

## 28. Câu hỏi phản tư

- Developer có thể tìm owner mà không cần biết trước tên team không?
- Repository được liên kết từ Component bằng nguồn metadata nào?
- Khi owner chuyển team, nguồn nào cập nhật Group và Component?
- Environment nên là Resource, custom entity hay dữ liệu từ deployment plugin trong trường hợp này? Vì sao?
- Quan hệ `dependsOn` có đủ chính xác để mô tả environment hay cần relation `deployedTo`?
- Catalog có đang lưu trạng thái runtime dễ stale không?
- Ai được phép sửa owner và system metadata?
- Làm sao phát hiện service không còn owner hoặc repository đã bị archive?
- Những trường nào cần kiểm tra tự động trong CI?
- Nếu một service có nhiều repository hoặc nhiều environment, mô hình cần thay đổi thế nào?

## 29. Bài mở rộng

**A. Nhiều môi trường:** thêm Resource entity cho staging và production trong catalog sandbox. So sánh cách đặt tên, owner, scope và liên kết với Component. Không thêm endpoint hoặc credential thật.

**B. Nhiều service trong một System:** tạo một Component thử nghiệm thứ hai và cùng liên kết tới `order-management`. Quan sát System page và quan hệ ownership.

**C. Ownership handover:** mô phỏng đổi owner trong branch sandbox, cập nhật descriptor và xác minh relation sau ingestion. Ghi rõ quy trình phê duyệt cần có trong tổ chức.

**D. Catalog quality report:** liệt kê entity thiếu description, owner, source link hoặc documentation. Phân biệt lỗi dữ liệu với trường không áp dụng.

**E. Environment relation design:** đề xuất custom relation `deployedTo` và mô tả processor/plugin cần có để relation xuất hiện. Không khai báo relation tùy chỉnh trong catalog production nếu chưa triển khai processor hỗ trợ.

## 30. Kết luận

Bài thực hành xây dựng một catalog graph liên kết Domain, System, Group, Component, API và Resource để người dùng có thể lần từ service tới owner, repository, API contract và môi trường/tài nguyên liên quan. Descriptor chỉ có giá trị khi entity reference hợp lệ, source of truth rõ ràng và catalog location được quản trị.

Repository thường được liên kết qua source annotation và link; environment có thể được mô hình hóa như Resource hoặc bằng extension chuyên biệt tùy nhu cầu. Catalog giúp khám phá và hiểu topology, nhưng không thay thế authorization, resource inventory hay runtime monitoring. Khi ownership, freshness, lifecycle và quy trình sửa metadata được quản lý, catalog trở thành bản đồ đáng tin cậy để developer và platform team phối hợp trong suốt vòng đời service.
