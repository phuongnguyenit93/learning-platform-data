# Đánh giá policy as code với Sentinel hoặc công cụ tương đương

## Vì sao cần policy as code cho Terraform?

Terraform mô tả hạ tầng mong muốn và tạo plan để cho biết những thay đổi sẽ xảy ra. Tuy nhiên, một cấu hình hợp lệ về cú pháp và một plan có thể apply thành công vẫn có thể vi phạm tiêu chuẩn của tổ chức. Ví dụ, một resource có thể thiếu tag owner, một bucket có thể không bật encryption, một instance có thể dùng loại máy quá lớn hoặc một thay đổi production có thể mở cổng quản trị ra Internet.

Policy as code biến các quy tắc quản trị thành mã có thể review, kiểm thử và thực thi tự động. Thay vì chỉ dựa vào checklist thủ công, pipeline có thể đánh giá plan trước khi cho phép apply. Policy có thể kiểm tra bảo mật, tuân thủ, naming, tagging, vùng triển khai, loại tài nguyên, giới hạn chi phí và các điều kiện riêng của nền tảng.

Trong module **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM**, policy as code bổ sung một lớp kiểm soát giữa plan và apply. Sentinel là ngôn ngữ policy tích hợp trong Terraform Enterprise và HCP Terraform theo các tính năng sản phẩm tương ứng. OPA/Rego, Conftest hoặc công cụ tương đương có thể đánh giá dữ liệu cấu hình và plan ở bên ngoài pipeline. Dù chọn công cụ nào, quy trình cần xác định rõ dữ liệu đầu vào, mức độ chặn, ngoại lệ, quyền phê duyệt và bằng chứng đánh giá.

## Policy as code nằm ở đâu trong quy trình Terraform?

Một luồng triển khai phổ biến gồm các bước:

1. Developer tạo commit chứa HCL, module version và provider lock file.
2. CI kiểm tra format, validate và các bài test phù hợp.
3. Terraform tạo saved plan trên đúng backend, workspace và environment.
4. Công cụ policy đọc cấu hình hoặc plan để đánh giá các quy tắc.
5. Kết quả policy được lưu cùng commit, run ID và plan artifact.
6. Nếu policy bắt buộc đều đạt, người có thẩm quyền review và phê duyệt.
7. Apply job dùng đúng saved plan đã được đánh giá và phê duyệt.
8. Pipeline lưu kết quả apply, audit event và thông tin hậu kiểm.

```mermaid
flowchart TD
  A[Commit HCL and lock file] --> B[Format, validate and test]
  B --> C[Terraform plan]
  C --> D[Policy evaluation]
  D --> E{Mandatory policies pass?}
  E -->|No| F[Block and report violations]
  E -->|Yes| G[Review and approval]
  G --> H[Apply the reviewed saved plan]
  H --> I[Record result and audit trail]
```

Policy gate nên đánh giá chính plan sẽ được apply. Nếu đánh giá một plan rồi apply một plan khác, kết quả policy không còn chứng minh được thay đổi thực tế tuân thủ quy tắc. Nếu state thay đổi khiến saved plan bị stale, cần tạo plan mới và chạy policy lại.

## Phân biệt policy với validation và condition trong HCL

Terraform có nhiều lớp kiểm tra; mỗi lớp giải quyết một loại vấn đề.

| Cơ chế | Phạm vi | Ví dụ | Vai trò |
|---|---|---|---|
| Variable validation | Input của module | Port nằm trong khoảng hợp lệ | Bảo vệ hợp đồng đầu vào |
| Preconditions/postconditions | Điều kiện trước hoặc sau thao tác resource | Subnet thuộc đúng VPC; provider trả về ID | Kiểm tra quan hệ và kết quả của cấu hình |
| Check assertions | Điều kiện vận hành mang tính cảnh báo | Health endpoint phản hồi | Cảnh báo khi assertion không đạt, không phải policy gate bắt buộc |
| Policy as code | Quy tắc quản trị trên cấu hình, plan hoặc metadata | Không cho tạo public bucket; giới hạn loại instance production | Chặn hoặc cảnh báo thay đổi vi phạm tiêu chuẩn tổ chức |

Validation và lifecycle conditions thường thuộc module vì chúng mô tả điều kiện cần để module hoạt động đúng. Policy as code thường thuộc nhóm nền tảng, bảo mật, compliance hoặc quản trị chi phí vì quy tắc có thể áp dụng cho nhiều module và workspace. Một quy tắc không được triển khai nếu thiếu encryption có thể được kiểm tra cả trong module và ở policy cấp tổ chức: module giúp developer phát hiện sớm, policy gate tạo lớp kiểm soát độc lập trước apply.

## Chọn dữ liệu đầu vào cho policy

Policy chỉ có thể đánh giá những dữ liệu được cung cấp. Cần chọn đúng nguồn cho từng loại quy tắc.

| Dữ liệu | Có thể kiểm tra | Giới hạn |
|---|---|---|
| HCL/configuration | Provider/module source, input, naming, cấu trúc resource, một số giá trị khai báo | Không phải mọi giá trị cuối cùng đều biết trước plan; có thể bỏ sót thay đổi phát sinh từ state hoặc provider |
| Terraform plan JSON | Resource thay đổi, action, thuộc tính before/after, giá trị unknown và sensitive metadata | Chỉ phản ánh plan đã tạo; file JSON có thể chứa dữ liệu nhạy cảm |
| State | Các resource đang được Terraform quản lý và thuộc tính đã ghi nhận | Không đại diện cho toàn bộ tài nguyên trong account; state có thể cũ nếu chưa refresh |
| Workspace/run metadata | Environment, workspace, project, actor, VCS commit, pipeline context | Phải được truyền và xác thực đúng; không suy luận environment chỉ từ tên branch |
| Cost estimate | Chi phí ước tính theo resource, region, usage assumption và thay đổi | Là ước tính phụ thuộc dữ liệu giá/usage; không phải hóa đơn cuối cùng |

Với quy tắc kiểm soát thay đổi, plan JSON thường là đầu vào hữu ích vì thể hiện những resource sẽ được tạo, cập nhật, thay thế hoặc xóa. Với quy tắc về module source hoặc cấu trúc repository, có thể cần kiểm tra HCL hoặc metadata build. Với ngân sách, cần kết hợp plan/resource estimate với giả định về thời gian chạy và mức sử dụng.

Không giả định plan JSON chứa mọi giá trị đã biết. Một thuộc tính có thể nằm trong `after_unknown` vì provider chỉ xác định nó sau apply. Nếu policy bắt buộc phải chứng minh một điều kiện trước khi apply, hãy quy định rõ cách xử lý giá trị unknown: từ chối khi không thể chứng minh an toàn, hoặc chuyển sang một bước kiểm tra khác có thể xác minh điều kiện trước khi cho phép triển khai. Không âm thầm coi unknown là đạt.

## Sentinel trong Terraform Enterprise và HCP Terraform

Sentinel là ngôn ngữ policy as code có thể được dùng để đánh giá các run trong Terraform Enterprise và HCP Terraform. Tổ chức quản lý policy dưới dạng policy set, liên kết policy set với phạm vi áp dụng như workspace hoặc project theo khả năng sản phẩm đang sử dụng. Khi run tạo plan, policy engine đánh giá dữ liệu Terraform được cung cấp và trả kết quả theo enforcement level.

Sentinel có thể import dữ liệu từ các thư viện như `tfplan/v2`, `tfconfig/v2` và `tfstate/v2`. Các import này cung cấp góc nhìn khác nhau:

- `tfplan/v2` hỗ trợ kiểm tra thay đổi dự kiến trong plan.
- `tfconfig/v2` hỗ trợ kiểm tra cấu hình đã khai báo.
- `tfstate/v2` hỗ trợ kiểm tra thông tin state hiện có.

Chọn import phù hợp với quy tắc. Ví dụ, policy không cho tạo instance ngoài danh sách loại máy được phép nên dựa trên resource changes trong plan; policy kiểm tra cấu trúc module hoặc nguồn provider có thể cần dữ liệu cấu hình.

### Enforcement levels

Sentinel cung cấp các mức enforcement phổ biến:

| Mức | Khi policy không đạt | Khi nên dùng |
|---|---|---|
| `advisory` | Ghi nhận cảnh báo nhưng không chặn run | Giai đoạn thử nghiệm, đo tỷ lệ vi phạm hoặc khuyến nghị chưa bắt buộc |
| `soft-mandatory` | Chặn theo mặc định; người có quyền override có thể cho phép tiếp tục và cần ghi nhận ngoại lệ | Quy tắc bắt buộc nhưng có quy trình exception được kiểm soát |
| `hard-mandatory` | Không cho override để tiếp tục run | Quy tắc bảo mật hoặc tuân thủ không được phép bỏ qua trong luồng đó |

Không nên đưa mọi quy tắc vào `hard-mandatory` ngay từ ngày đầu. Bắt đầu bằng advisory cho quy tắc mới giúp quan sát tác động và sửa false positive; sau khi policy ổn định, nâng mức enforcement theo phân loại rủi ro. Tuy nhiên, quy tắc bảo vệ dữ liệu hoặc ngăn hành động nguy hiểm cần được đặt ở mức chặn phù hợp ngay từ đầu, không kéo dài giai đoạn cảnh báo nếu rủi ro đã rõ.

### Ví dụ Sentinel: yêu cầu tag Owner trên resource được tạo hoặc cập nhật

Ví dụ sau minh họa cách dùng plan import để kiểm tra resource managed có action create/update. Các thuộc tính và cú pháp cụ thể cần được xác nhận theo phiên bản Sentinel và import library mà tổ chức đang dùng.

```sentinel
import "tfplan/v2" as tfplan

main = rule {
  all tfplan.resource_changes as _, rc {
    rc.mode is not "managed" or
    not (rc.change.actions contains "create" or rc.change.actions contains "update") or
    rc.change.after.tags contains "Owner"
  }
}
```

Policy bỏ qua data resources và các thay đổi không tạo/cập nhật resource. Với resource được tạo hoặc cập nhật, map `tags` phải có khóa `Owner`. Trong thực tế, cần quyết định cách xử lý resource type không hỗ trợ tag, tag có giá trị unknown và trường hợp thay đổi chỉ xóa resource. Có thể thêm allowlist theo resource type hoặc quy tắc riêng cho dịch vụ không hỗ trợ tag; không nên tạo ngoại lệ rộng cho toàn bộ module chỉ vì một loại resource đặc biệt.

### Ví dụ Sentinel: giới hạn loại EC2 instance

```sentinel
import "tfplan/v2" as tfplan

allowed_instance_types = [
  "t3.micro",
  "t3.small",
  "t3.medium",
]

main = rule {
  all tfplan.resource_changes as _, rc {
    rc.type is not "aws_instance" or
    not (rc.change.actions contains "create" or rc.change.actions contains "update") or
    rc.change.after.instance_type in allowed_instance_types
  }
}
```

Quy tắc này giới hạn instance type trong danh sách cho phép đối với các instance được tạo hoặc cập nhật. Danh sách cần được quản lý theo môi trường và chính sách chi phí; một loại máy phù hợp cho dev chưa chắc phù hợp cho production. Nếu instance type là unknown tại plan time, policy cần xử lý theo nguyên tắc fail closed hoặc có bước xác minh được phê duyệt, thay vì coi điều kiện chưa biết là đạt.

## OPA và Rego như một lựa chọn tương đương

Open Policy Agent (OPA) là policy engine tổng quát. Rego là ngôn ngữ policy của OPA. Với Terraform, một cách tích hợp phổ biến là tạo plan, xuất plan JSON rồi dùng Conftest hoặc OPA để đánh giá tài liệu JSON đó trong CI.

Ví dụ luồng lệnh:

```bash
terraform plan -out=tfplan
terraform show -json tfplan > plan.json
conftest test plan.json --policy policy/
```

Lệnh `terraform show -json` chuyển saved plan thành JSON để policy engine đọc. File `plan.json` có thể chứa giá trị nhạy cảm đã được giải mã trong biểu diễn JSON; cần giữ nó trong workspace tạm được bảo vệ, giới hạn quyền đọc và xóa theo chính sách sau khi đánh giá. Không upload plan JSON vào artifact công khai hoặc log CI.

### Ví dụ Rego: bắt buộc tag Owner khi tạo resource managed

Ví dụ dùng cú pháp Rego v1:

```rego
package terraform.policy

deny contains message if {
  some rc in input.resource_changes
  rc.mode == "managed"
  "create" in rc.change.actions
  not rc.change.after.tags.Owner
  message := sprintf("%s thiếu tag Owner; bổ sung tags.Owner trong cấu hình resource", [rc.address])
}
```

Policy tạo một thông điệp từ chối cho mỗi resource managed được tạo mà không có `tags.Owner`. Cần kiểm tra dữ liệu `after` và `tags` có thể unknown hoặc không tồn tại với từng resource type; trong policy production nên phân loại resource không hỗ trợ tag và xử lý unknown rõ ràng. Cú pháp Rego có khác biệt giữa phiên bản OPA; đồng bộ version OPA/Conftest và kiểm tra policy bằng bộ test trước khi đưa vào pipeline.

Chạy policy test và đánh giá fixture:

```bash
opa test policy/ -v
conftest test plan.json --policy policy/
```

Conftest quy ước các rule như `deny` để xác định kết quả fail. Khi tổ chức dùng một convention khác, cần thống nhất schema kết quả để pipeline hiểu chính xác policy pass, fail hoặc không thể đánh giá.

## Sentinel hay OPA: chọn theo môi trường vận hành

| Tiêu chí | Sentinel | OPA/Rego với Conftest |
|---|---|---|
| Tích hợp | Tích hợp policy workflow trong Terraform Enterprise/HCP Terraform theo tính năng được cấp | Có thể chạy độc lập trong CI hoặc hệ thống policy hỗ trợ OPA |
| Ngôn ngữ | Sentinel | Rego |
| Dữ liệu | Import libraries cho plan, config và state | JSON hoặc input document do pipeline cung cấp |
| Enforcement | Advisory, soft-mandatory, hard-mandatory | Pipeline tự quy định warning, blocking và exception flow |
| Quản lý policy | Policy sets gắn với phạm vi workspace/project | Repository, bundle hoặc policy service do tổ chức quản lý |
| Phù hợp | Muốn policy gate gắn trực tiếp với run Terraform trong nền tảng hỗ trợ Sentinel | Muốn dùng một policy engine chung cho Terraform và nhiều hệ thống khác |
| Vận hành | Cần quản lý policy set, enforcement và quyền override | Cần quản lý version engine, input contract, pipeline exit code và artifact |

Hãy xác minh khả năng tích hợp, giấy phép, edition và giới hạn hiện tại của nền tảng đang dùng. Sentinel có tích hợp native trong Terraform Enterprise/HCP Terraform theo phạm vi sản phẩm; OPA có thể được gọi từ CI hoặc tích hợp qua cơ chế policy/run task được hỗ trợ. Không giả định mọi workspace hoặc mọi gói dịch vụ đều có cùng tính năng.

## Thiết kế policy cho bảo mật và tuân thủ

Policy bảo mật nên chuyển tiêu chuẩn có thể kiểm chứng thành quy tắc cụ thể. Một số nhóm quy tắc thường gặp:

| Nhóm | Ví dụ kiểm soát | Câu hỏi policy cần trả lời |
|---|---|---|
| Network exposure | Không tạo security group mở SSH/RDP ra `0.0.0.0/0` | CIDR và port có vượt phạm vi được phép không? |
| Storage | Bucket phải bật encryption và block public access | Resource sau plan có cấu hình bảo vệ bắt buộc không? |
| Identity | Role policy không được cấp quyền wildcard ngoài allowlist | Principal, action và resource có quá rộng không? |
| Encryption | Database, volume và queue phải dùng encryption theo chuẩn | Key và encryption setting có đáp ứng môi trường không? |
| Location | Production chỉ triển khai ở region được duyệt | Provider/resource có trỏ tới region hợp lệ không? |
| Tagging | Resource phải có owner, environment, cost center | Tag bắt buộc có mặt và có giá trị hợp lệ không? |
| Resource lifecycle | Không xóa database production nếu thiếu approval hoặc backup plan | Plan có action destroy/replacement rủi ro cao không? |

Policy nên kiểm tra cả action và giá trị sau thay đổi. Ví dụ, quy tắc chặn public access chỉ xét resource mới tạo có thể bỏ sót một resource hiện hữu được cập nhật để trở nên public. Tương tự, policy chỉ kiểm tra HCL mà không kiểm tra plan có thể bỏ sót giá trị cuối cùng do module, default hoặc provider tính ra.

Không nên viết policy dựa trên một tên resource cụ thể nếu cùng tiêu chuẩn cần áp dụng cho nhiều provider hoặc module. Có thể tạo abstraction hoặc bộ rule theo resource type, nhưng cần kiểm thử từng schema vì thuộc tính encryption, public access và tags không đồng nhất giữa các dịch vụ.

## Đánh giá policy về chi phí

Policy chi phí giúp phát hiện thay đổi có khả năng vượt ngân sách trước khi apply. Các quy tắc thường gặp:

- Giới hạn loại instance hoặc database class theo môi trường.
- Chặn resource có chi phí cao nếu không có approval hoặc cost center.
- Cảnh báo khi chi phí tháng ước tính tăng vượt ngưỡng so với baseline.
- Yêu cầu owner và environment tag để phân bổ chi phí.
- Phát hiện tài nguyên có thể chạy liên tục hoặc lưu trữ không giới hạn.
- Yêu cầu xác nhận với thay đổi có chi phí cam kết hoặc retention dài hạn.

Terraform plan JSON mô tả resource changes nhưng không tự cung cấp hóa đơn tương lai chính xác. Có thể tích hợp công cụ ước tính chi phí như Infracost hoặc dịch vụ nội bộ để bổ sung cost estimate vào policy input. Khi đánh giá chi phí, ghi rõ giả định về region, usage hours, storage, traffic, discount và thời gian chạy.

Ví dụ một ngưỡng kiểm soát:

| Environment | Ngưỡng tăng chi phí ước tính mỗi tháng | Hành động |
|---|---:|---|
| dev | 100 USD | Cảnh báo và yêu cầu owner xác nhận |
| staging | 300 USD | Yêu cầu review của nhóm nền tảng |
| production | 1.000 USD | Yêu cầu approval của người chịu trách nhiệm ngân sách |

Các con số chỉ là ví dụ minh họa; tổ chức cần đặt ngưỡng theo ngân sách và mô hình vận hành thật. Không nên hard-code một con số duy nhất cho mọi project nếu mức chi phí hợp lý khác nhau đáng kể. Có thể dùng budget metadata theo workspace/project và policy kiểm tra ngưỡng tương ứng.

## Policy cần hiểu unknown, sensitive và resource actions

Plan JSON có thể chứa các trường `after_unknown` và `after_sensitive`. Policy cần hiểu những trường này để tránh kết luận sai.

- **Known value:** policy có thể kiểm tra giá trị trực tiếp trong `change.after`.
- **Unknown value:** provider chỉ xác định giá trị sau apply; policy phải đánh dấu không thể chứng minh điều kiện, hoặc dùng một bước kiểm tra khác được quy định.
- **Sensitive value:** giá trị có thể bị che trong hiển thị thông thường nhưng vẫn có mặt trong dữ liệu nhạy cảm; không ghi giá trị đó vào diagnostic hoặc log.
- **Delete action:** `change.after` có thể không có giá trị như resource đang tồn tại; policy cần phân biệt delete với create/update.
- **Replacement:** actions có thể gồm delete và create; cần quyết định policy đánh giá phần cấu hình sau replacement và rủi ro mất dữ liệu như thế nào.
- **Data resource:** thường không phải resource managed cần áp dụng cùng rule tạo hạ tầng; lọc `mode` phù hợp.

Không nên dùng điều kiện kiểu “field không tồn tại thì coi như pass” cho một thuộc tính bảo mật bắt buộc. Nếu dữ liệu unknown, policy nên giải thích không thể chứng minh tuân thủ và nêu cách làm rõ, ví dụ khai báo giá trị cụ thể, tách bước tạo dependency hoặc dùng một policy input đã được xác minh.

## Quản lý ngoại lệ policy

Một số thay đổi cần ngoại lệ có kiểm soát, ví dụ một workload legacy cần port đặc biệt hoặc một migration tạm thời phải dùng loại instance ngoài danh sách chuẩn. Ngoại lệ không nên là cách tắt policy vĩnh viễn.

Một request ngoại lệ nên có:

1. Policy ID và resource address bị vi phạm.
2. Lý do kỹ thuật và tác động nếu không cấp ngoại lệ.
3. Owner chịu trách nhiệm và người phê duyệt.
4. Ticket/change request liên quan.
5. Phạm vi chính xác: workspace, environment, resource type hoặc một lần run.
6. Thời điểm hết hạn và kế hoạch loại bỏ ngoại lệ.
7. Bằng chứng bù trừ như network restriction, monitoring hoặc backup.

Với Sentinel, soft-mandatory có thể cho phép override bởi người có quyền; cần lưu lý do và audit theo quy trình tổ chức. Với OPA chạy trong CI, pipeline phải có cơ chế exception được review, có thời hạn và ghi metadata; không nên thêm một biến `skip_policy=true` mà bất kỳ commit nào cũng có thể bật.

Không dùng ngoại lệ để bỏ qua quy tắc pháp lý hoặc yêu cầu bảo mật không được phép miễn trừ. Policy hard-mandatory hoặc cơ chế tương đương cần bảo vệ các điều kiện đó.

## Kiểm thử và versioning policy

Policy cũng là mã nguồn và có thể sai. Một policy mới có thể chặn nhầm nhiều workspace, bỏ sót một resource type hoặc diễn giải sai trường unknown. Cần quản lý policy theo vòng đời riêng:

- Lưu policy trong repository có version control.
- Review thay đổi bởi người hiểu tiêu chuẩn và schema Terraform.
- Pin version của Sentinel libraries, OPA, Conftest và dữ liệu fixture phù hợp.
- Viết test cho trường hợp pass, fail, delete, update, replacement, unknown và resource không thuộc phạm vi.
- Chạy policy test trước khi publish policy set hoặc cập nhật pipeline.
- Thử policy mới ở advisory/report-only trên một phạm vi nhỏ nếu rủi ro cho phép.
- Theo dõi tỷ lệ vi phạm, false positive và thời gian xử lý ngoại lệ.
- Có quy trình rollback policy version nếu thay đổi gây ảnh hưởng ngoài dự kiến.

Ví dụ cấu trúc test cho OPA:

```rego
package terraform.policy_test

import rego.v1

test_created_instance_without_owner_is_denied if {
  violations := data.terraform.policy.deny with input as {
    "resource_changes": [{
      "address": "aws_instance.api",
      "mode": "managed",
      "change": {
        "actions": ["create"],
        "after": {"tags": {"Environment": "production"}}
      }
    }]
  }
  count(violations) > 0
}
```

Test cung cấp fixture bằng `with input as` cho policy package rồi xác nhận có ít nhất một vi phạm. Trong repository thực tế, cần bổ sung test cho trường hợp có tag hợp lệ và xác nhận tập thông điệp deny; không chỉ kiểm tra số lượng kết quả của một fixture.

Với Sentinel, dùng test fixture cho các policy và kiểm tra các enforcement outcome trước khi gắn policy set vào workspace quan trọng. Tên lệnh và cách bố trí test phụ thuộc phiên bản Sentinel CLI; thống nhất cách chạy trong repository và CI.

## Ghi log và truy vết quyết định policy

Mỗi lần đánh giá policy nên tạo bằng chứng có thể liên kết với Terraform run:

| Trường | Ý nghĩa |
|---|---|
| `policy_set` / `policy_bundle` | Bộ policy được đánh giá |
| `policy_version` | Commit hoặc release của policy |
| `policy_id` | Quy tắc cụ thể đã pass/fail |
| `run_id` | Terraform/CI run tương ứng |
| `commit_sha` | Commit đã tạo cấu hình và plan |
| `workspace` / `environment` | Phạm vi state và môi trường |
| `enforcement_level` | Advisory, soft-mandatory, hard-mandatory hoặc mức tương đương |
| `result` | Pass, fail, warning hoặc evaluation error |
| `exception_ref` | Ticket/approval nếu có override |
| `evaluated_at` | Thời điểm policy được đánh giá |

Diagnostic nên nêu policy ID, resource address, giá trị không nhạy cảm và hướng khắc phục. Không in toàn bộ plan JSON, state hoặc giá trị secret vào log. Lưu link tới artifact có kiểm soát thay vì sao chép nội dung nhạy cảm.

Khi policy evaluation bị lỗi do engine, import library hoặc dữ liệu đầu vào không hợp lệ, cần phân biệt `evaluation_error` với `policy_fail`. Pipeline không nên tự coi lỗi engine là policy pass. Với quy tắc bảo mật quan trọng, xác định rõ hành vi fail-closed khi không thể đánh giá.

## Tích hợp policy vào CI/CD

Một pipeline ngoài HCP Terraform có thể chạy OPA/Conftest sau khi tạo plan JSON:

```bash
terraform init -lockfile=readonly
terraform validate
terraform plan -out=tfplan
terraform show -json tfplan > plan.json
conftest test plan.json --policy policy/
```

Đây là chuỗi bước rút gọn. Pipeline thực tế cần xử lý exit code, lưu plan artifact an toàn, ghi commit/run metadata, kiểm tra exception và đảm bảo apply dùng đúng saved plan đã được policy đánh giá. Không chạy `terraform plan` lại ở job apply rồi dùng kết quả policy của plan cũ.

Với HCP Terraform/Terraform Enterprise, policy set có thể được gắn vào workspace hoặc phạm vi hỗ trợ để đánh giá run trong nền tảng. Dù policy được đánh giá trong nền tảng hay bên ngoài CI, cần có một nguồn kết quả đáng tin cậy và một đường apply không thể bỏ qua policy gate bằng cách gọi lệnh khác.

Kiểm soát quyền pipeline:

- Pull request chỉ chạy plan và policy trong phạm vi credential an toàn; fork không đáng tin cậy không được nhận secret production.
- Apply production chỉ chạy từ workflow được bảo vệ và danh tính có quyền tối thiểu.
- Policy source/version được cố định trong mỗi run.
- Saved plan và plan JSON được lưu trong artifact store có ACL và retention.
- Apply chỉ dùng artifact có commit, workspace, backend, digest và approval phù hợp.
- Exception phải được phê duyệt bởi người có thẩm quyền, không chỉ dựa vào biến do author tự đặt.

## Những lỗi thường gặp

**Policy đánh giá HCL nhưng bỏ qua plan cuối cùng.** Module và provider có thể tạo ra giá trị hoặc hành động khác với suy đoán từ file nguồn. Với quy tắc về thay đổi resource, đánh giá plan JSON hoặc tfplan import phù hợp.

**Coi exit code của policy engine là cùng ý nghĩa với Terraform plan.** Pipeline cần phân loại riêng exit code Terraform, policy pass/fail và lỗi engine. Không gộp tất cả thành một trạng thái boolean.

**Policy fail vì field unknown.** Xác định thuộc tính có thể unknown tại plan, rồi quy định fail-closed, defer có kiểm soát hoặc bước xác minh khác. Không mặc định unknown là compliant.

**Policy kiểm tra delete như create.** Resource bị xóa có thể không có `change.after`. Lọc theo action và xác định riêng các quy tắc bảo vệ dữ liệu khi destroy/replacement.

**Bỏ qua resource type không hỗ trợ tags.** Dùng rule theo loại resource và allowlist hẹp có lý do; không tạo ngoại lệ toàn cục làm mất kiểm soát tagging.

**Đưa plan JSON vào log công khai.** Plan JSON có thể chứa dữ liệu nhạy cảm. Lưu file trong vùng tạm được bảo vệ và chỉ ghi metadata cần thiết vào log.

**Dùng advisory cho quy tắc bắt buộc quá lâu.** Cảnh báo không ngăn apply. Sau giai đoạn thử nghiệm, chuyển quy tắc quan trọng sang enforcement chặn phù hợp và giám sát ngoại lệ.

**Override không có thời hạn.** Ngoại lệ cần owner, ticket, phạm vi, approval và expiry; tránh policy skip vĩnh viễn.

**Apply một plan khác với plan đã được đánh giá.** Policy result không còn áp dụng cho artifact khác. Gắn digest và provenance, rồi apply đúng saved plan.

**Policy engine lỗi nhưng pipeline vẫn tiếp tục.** Evaluation error phải được phân biệt với pass. Xác định fail-closed cho quy tắc quan trọng và có cảnh báo khi engine không chạy được.

## Checklist trước khi áp dụng policy gate

| Hạng mục | Điều kiện đạt |
|---|---|
| Mục tiêu | Mỗi policy có mục đích bảo mật, tuân thủ, chuẩn hóa hoặc chi phí rõ ràng |
| Input | Chọn đúng config, plan, state, metadata hoặc cost estimate |
| Scope | Policy set áp dụng đúng workspace/project/environment |
| Enforcement | Phân loại advisory, soft-mandatory, hard-mandatory hoặc hành vi CI tương đương |
| Unknown values | Có quy tắc xử lý unknown và sensitive rõ ràng |
| Actions | Phân biệt create, update, delete, replacement và data resource |
| Tests | Có fixture pass/fail/unknown/delete và test regression |
| Versioning | Policy engine, policy bundle và input schema được pin/review |
| Exceptions | Có ticket, owner, approval, phạm vi và thời hạn |
| CI/CD | Apply dùng đúng saved plan đã được đánh giá và phê duyệt |
| Security | Plan JSON, state, log và credential được bảo vệ |
| Audit | Có policy version, run ID, commit SHA, result và exception reference |
| Operations | Có cảnh báo khi policy engine lỗi và quy trình rollback policy |

## Kết luận

Policy as code giúp chuyển tiêu chuẩn bảo mật, tuân thủ và chi phí thành các quy tắc có thể kiểm thử và thực thi trước khi apply Terraform. Sentinel phù hợp khi cần policy workflow tích hợp trong Terraform Enterprise/HCP Terraform; OPA/Rego với Conftest phù hợp khi tổ chức muốn đánh giá plan JSON trong CI hoặc dùng chung policy engine cho nhiều nền tảng. Hãy chọn đúng dữ liệu đầu vào, phân biệt cảnh báo với enforcement bắt buộc, xử lý unknown và sensitive values rõ ràng, kiểm thử policy như mã nguồn và quản lý ngoại lệ có thời hạn. Quan trọng nhất, policy phải đánh giá đúng saved plan sẽ được apply; kết quả, version, approval và artifact cần được liên kết để tạo bằng chứng truy vết đáng tin cậy.
