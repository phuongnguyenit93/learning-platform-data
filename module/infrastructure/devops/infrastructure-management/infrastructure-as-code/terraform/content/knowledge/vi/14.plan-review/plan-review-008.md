# Đọc plan dạng JSON để hỗ trợ công cụ kiểm tra tự động

## 1. Vì sao cần plan ở dạng JSON?

Terraform tạo kế hoạch triển khai bằng cách so sánh cấu hình mong muốn với state và thông tin provider đọc được từ hạ tầng. Khi chạy `terraform plan`, người vận hành thường đọc bản tóm tắt dạng văn bản để xem resource nào sẽ được tạo, cập nhật, thay thế hoặc xóa.

Trong quy trình tự động, chỉ đọc văn bản có thể không đủ. Công cụ kiểm tra cần biết chính xác resource nào thay đổi, hành động nào được đề xuất, thuộc tính nào chưa xác định và output nào bị ảnh hưởng. Phân tích văn bản tự do dễ bị lỗi khi định dạng hiển thị thay đổi hoặc khi Terraform bổ sung thông tin mới.

Terraform cung cấp định dạng JSON cho plan để công cụ khác có thể đọc cấu trúc dữ liệu ổn định hơn. JSON có thể được dùng để:

- Kiểm tra một plan có đề xuất xóa hoặc thay thế resource quan trọng hay không.
- Phát hiện resource mới được tạo ngoài danh sách cho phép.
- Áp dụng chính sách về vùng triển khai, loại máy, nhãn hoặc cấu hình mạng.
- So sánh thay đổi giữa các lần triển khai.
- Tạo báo cáo review cho pull request hoặc pipeline.
- Chặn quy trình khi dữ liệu đầu vào chưa đủ để đánh giá an toàn.

JSON plan không tự quyết định thay đổi có an toàn hay không. Nó cung cấp dữ liệu có cấu trúc để chính sách của tổ chức phân tích. Kết quả kiểm tra vẫn cần được đặt trong ngữ cảnh module, workspace, backend, môi trường và quy trình phê duyệt.

## 2. Tạo saved plan và xuất JSON

Để lấy biểu diễn JSON của một kế hoạch cụ thể, trước tiên tạo saved plan bằng `terraform plan -out`:

```bash
terraform plan -out=tfplan
```

Lệnh này lưu kế hoạch đã tính toán vào tệp `tfplan`. Sau đó dùng `terraform show -json` để xuất plan thành một JSON document:

```bash
terraform show -json tfplan > tfplan.json
```

Kết quả là một tài liệu JSON có cấu trúc, mô tả kế hoạch đã lưu. Công cụ tự động có thể đọc tệp này để kiểm tra resource changes, output changes, thông tin unknown và các trường khác.

Có thể hình dung quy trình như sau:

```mermaid
flowchart TD
    A["Cấu hình HCL + state"] --> B["terraform plan -out=tfplan"]
    B --> C["Saved plan"]
    C --> D["terraform show -json tfplan"]
    D --> E["JSON plan document"]
    E --> F["Parser / policy checks"]
    F --> G{"Kết quả kiểm tra"}
    G -->|Đạt| H["Review và approval"]
    G -->|Không đạt| I["Dừng pipeline và điều tra"]
    H --> J["terraform apply tfplan"]
```

Dùng cùng saved plan cho bước xuất JSON, review và apply giúp các bước kiểm tra gắn với đúng kế hoạch đã được tạo. Nếu sau khi review lại chạy một lệnh plan mới, kế hoạch mới có thể khác với JSON đã kiểm tra; pipeline cần tạo lại và kiểm tra lại artifact tương ứng.

### Không nhầm hai cách xuất JSON

Terraform có hai giao diện JSON thường gặp:

| Cách dùng | Mục đích | Dữ liệu |
|---|---|---|
| `terraform show -json tfplan` | Xuất saved plan hoặc state thành JSON document | Cấu trúc plan/state để phân tích resource và output |
| `terraform plan -json` | Xuất thông tin giao diện của quá trình plan theo dạng machine-readable | Một luồng JSON events mô tả tiến trình và thông báo |

Nếu cần kiểm tra các trường như `resource_changes`, `planned_values` hoặc `output_changes`, hãy dùng JSON document từ `terraform show -json`. Luồng `terraform plan -json` phục vụ tích hợp giao diện và theo dõi tiến trình; nó không phải cùng một cấu trúc với plan JSON document.

## 3. Cấu trúc tổng thể của plan JSON

Một plan JSON document thường có các trường cấp cao như:

| Trường | Ý nghĩa |
|---|---|
| `format_version` | Phiên bản định dạng JSON của Terraform |
| `terraform_version` | Phiên bản Terraform tạo ra plan |
| `planned_values` | Giá trị dự kiến sau khi áp dụng plan |
| `resource_changes` | Các thay đổi được đề xuất cho resource |
| `resource_drift` | Những sai lệch thực tế Terraform phát hiện so với state trước đó |
| `output_changes` | Thay đổi dự kiến của các output |
| `prior_state` | Biểu diễn state trước khi áp dụng plan |
| `configuration` | Cấu trúc cấu hình Terraform liên quan đến plan |
| `checks` | Kết quả hoặc trạng thái các điều kiện kiểm tra trong plan |
| `relevant_attributes` | Các thuộc tính liên quan đến những thay đổi hoặc đánh giá của plan |

Không phải mọi trường đều xuất hiện trong mọi plan. Một trường có thể bị thiếu, có giá trị rỗng hoặc chứa thông tin phụ thuộc vào phiên bản Terraform và nội dung cấu hình. Consumer nên xử lý trường tùy chọn một cách an toàn.

Ví dụ minh họa rút gọn:

```json
{
  "format_version": "1.2",
  "terraform_version": "1.x",
  "planned_values": {
    "root_module": {
      "resources": []
    }
  },
  "resource_changes": [],
  "output_changes": {}
}
```

Đây chỉ là ví dụ cấu trúc để minh họa các trường chính, không phải một plan hoàn chỉnh để đưa vào Terraform. Phiên bản định dạng thực tế do Terraform ghi trong `format_version`; công cụ cần đọc giá trị đó thay vì giả định cố định theo ví dụ.

## 4. Kiểm tra format_version và terraform_version

Trước khi phân tích nội dung, consumer nên kiểm tra metadata của tài liệu:

- `format_version` cho biết phiên bản schema JSON mà Terraform sử dụng.
- `terraform_version` cho biết phiên bản CLI tạo ra plan.

Hai trường này có mục đích khác nhau. Không nên dùng `terraform_version` thay cho `format_version` để quyết định parser có hiểu cấu trúc JSON hay không.

### Quy tắc tương thích cho consumer

Một công cụ kiểm tra tự động nên:

1. Đọc `format_version` trước khi truy cập các trường sâu hơn.
2. Từ chối hoặc yêu cầu nâng cấp parser nếu gặp major format version không được hỗ trợ.
3. Chấp nhận thay đổi tương thích trong phạm vi minor version theo chính sách đã thiết kế.
4. Bỏ qua trường mới mà parser không sử dụng, thay vì mặc định chúng không hợp lệ.
5. Xử lý trường tùy chọn hoặc bị thiếu một cách rõ ràng.
6. Ghi lại `terraform_version` để phục vụ điều tra và tái tạo kết quả.

Không nên giả định mọi phiên bản Terraform đều xuất JSON giống hệt nhau. Khi nâng cấp Terraform CLI, hãy kiểm tra tài liệu định dạng JSON và chạy bộ kiểm thử consumer với plan được tạo từ phiên bản mới.

Nếu parser không nhận diện được định dạng, cách an toàn là dừng bước policy check và yêu cầu cập nhật công cụ. Không nên tiếp tục triển khai chỉ vì parser không tìm thấy trường cần kiểm tra.

## 5. Đọc resource_changes

Trường `resource_changes` là nơi quan trọng để biết resource nào có thay đổi. Mỗi phần tử thường mô tả một resource address, loại resource, provider và nội dung thay đổi.

Một phần tử có cấu trúc khái niệm như sau:

```json
{
  "address": "aws_instance.app",
  "mode": "managed",
  "type": "aws_instance",
  "name": "app",
  "provider_name": "registry.terraform.io/hashicorp/aws",
  "change": {
    "actions": ["update"],
    "before": {
      "instance_type": "t3.small"
    },
    "after": {
      "instance_type": "t3.medium"
    },
    "after_unknown": {},
    "before_sensitive": {},
    "after_sensitive": {}
  }
}
```

Các trường thường được dùng:

- `address`: địa chỉ resource trong cấu hình/state, có thể bao gồm module path và instance key.
- `mode`: loại đối tượng, thường là managed resource hoặc data resource.
- `type`: loại resource.
- `name`: tên cục bộ của resource.
- `provider_name`: source address của provider.
- `change`: mô tả hành động và các giá trị trước/sau.

Địa chỉ resource rất quan trọng khi tạo báo cáo hoặc áp dụng policy. Không nên chỉ dựa vào `name`, vì nhiều module hoặc resource type khác nhau có thể dùng cùng tên cục bộ. Dùng `address` đầy đủ để phân biệt đối tượng.

### Các hành động trong change.actions

Trường `change.actions` là một mảng mô tả hành động Terraform dự kiến:

| Giá trị thường gặp | Ý nghĩa |
|---|---|
| `["no-op"]` | Không cần thay đổi |
| `["create"]` | Tạo resource |
| `["read"]` | Đọc data source |
| `["update"]` | Cập nhật resource |
| `["delete"]` | Xóa resource |
| `["delete", "create"]` | Thay thế theo thứ tự xóa cũ rồi tạo mới |
| `["create", "delete"]` | Thay thế theo thứ tự tạo mới rồi xóa cũ |

Hai hành động liên tiếp trong mảng biểu thị một thao tác replace. Thứ tự cho biết chiến lược thay thế mà plan dự kiến, có thể chịu ảnh hưởng của lifecycle như `create_before_destroy`.

Policy cần kiểm tra cả hai dạng replace. Chỉ tìm `"delete"` như một phần tử đơn lẻ sẽ bỏ sót resource bị thay thế vì hành động xóa nằm trong mảng có nhiều phần tử.

Ví dụ, một quy tắc chặn xóa có thể cần phát hiện:

- `["delete"]`: resource bị xóa.
- `["delete", "create"]`: resource bị thay thế theo hướng xóa trước.
- `["create", "delete"]`: resource bị thay thế theo hướng tạo trước.

Tùy chính sách, nhóm có thể phân loại replace riêng với delete để người review hiểu đúng mức độ tác động.

## 6. So sánh before và after

Trong `change`, hai trường quan trọng là:

- `before`: giá trị resource theo trạng thái trước khi áp dụng.
- `after`: giá trị dự kiến sau khi áp dụng.

Ví dụ:

```json
{
  "change": {
    "actions": ["update"],
    "before": {
      "instance_type": "t3.small",
      "tags": {
        "Environment": "dev"
      }
    },
    "after": {
      "instance_type": "t3.medium",
      "tags": {
        "Environment": "test"
      }
    }
  }
}
```

Từ hai phần này, công cụ có thể phát hiện loại máy được nâng cấp và tag môi trường thay đổi. Policy có thể yêu cầu review bổ sung nếu resource production bị đổi loại máy hoặc nếu tag bắt buộc bị xóa.

Không nên giả định `before` và `after` luôn có đầy đủ mọi thuộc tính. Một thuộc tính có thể không xuất hiện, có giá trị null, unknown hoặc được đánh dấu sensitive. Cần phân biệt các trường hợp đó thay vì coi tất cả là cùng một giá trị rỗng.

### replace_paths

Một số plan cung cấp `replace_paths` để chỉ ra các đường dẫn thuộc tính khiến resource phải được thay thế. Thông tin này hữu ích khi muốn giải thích vì sao Terraform đề xuất replace.

Ví dụ minh họa:

```json
{
  "change": {
    "actions": ["delete", "create"],
    "replace_paths": [
      ["availability_zone"]
    ]
  }
}
```

Trong ví dụ, thay đổi thuộc tính `availability_zone` được chỉ ra là nguyên nhân dẫn đến thay thế. Consumer có thể đưa thông tin này vào báo cáo để reviewer hiểu thay đổi nào gây ra replace.

Không phải mọi resource change đều có `replace_paths`. Hãy xử lý trường thiếu như một trường hợp hợp lệ và không suy luận nguyên nhân thay thế nếu JSON không cung cấp đủ dữ liệu.

## 7. Xử lý giá trị unknown

Khi plan được tạo, một số giá trị chưa thể xác định cho đến khi resource dependency được tạo hoặc provider trả kết quả. Terraform biểu diễn các giá trị đó bằng cơ chế unknown.

Trong JSON plan:

- `after` có thể dùng `null` tại vị trí chưa biết.
- `after_unknown` đánh dấu các thuộc tính chưa biết trong kết quả dự kiến.
- Với object hoặc collection lồng nhau, `after_unknown` có thể là một cấu trúc tương ứng để chỉ ra chính xác nhánh nào unknown.

Ví dụ:

```json
{
  "change": {
    "actions": ["create"],
    "after": {
      "ami": "ami-example",
      "private_ip": null,
      "tags": {
        "Environment": "dev"
      }
    },
    "after_unknown": {
      "ami": false,
      "private_ip": true,
      "tags": false
    }
  }
}
```

Ở đây, `private_ip` chưa biết trước khi tạo resource. Giá trị `null` trong `after` không đủ để kết luận thuộc tính sẽ có giá trị null thực tế; cần đọc `after_unknown` để biết đây là giá trị unknown.

Điều này đặc biệt quan trọng với policy. Nếu công cụ chỉ kiểm tra `after.private_ip == null`, nó có thể nhầm giữa giá trị thực sự null và giá trị chưa được xác định.

Một chính sách kiểm tra vùng triển khai, CIDR hoặc public exposure nên quyết định rõ cách xử lý khi dữ liệu liên quan unknown:

- Có thể trì hoãn đánh giá cho đến khi có giá trị.
- Có thể yêu cầu review thủ công.
- Có thể từ chối plan nếu thuộc tính bắt buộc phải biết trước.
- Có thể đánh giá các thuộc tính đầu vào đã biết thay vì thuộc tính đầu ra unknown.

Không nên coi unknown là giá trị an toàn mặc định. Unknown nghĩa là công cụ chưa đủ thông tin để kết luận.

## 8. Nhận diện dữ liệu sensitive

Terraform có thể đánh dấu thuộc tính hoặc output là sensitive trong cấu hình. Trong plan JSON, các trường như `before_sensitive`, `after_sensitive` và `sensitive_values` cung cấp metadata về những vị trí chứa dữ liệu nhạy cảm.

Ví dụ:

```json
{
  "change": {
    "actions": ["update"],
    "before": {
      "password": "old-secret-value"
    },
    "after": {
      "password": "new-secret-value"
    },
    "before_sensitive": {
      "password": true
    },
    "after_sensitive": {
      "password": true
    }
  }
}
```

Các mask sensitive cho biết thuộc tính nào được đánh dấu nhạy cảm. Tuy nhiên, không nên cho rằng JSON plan đã tự động che hoặc loại bỏ giá trị secret. Giá trị thực tế vẫn có thể xuất hiện trong `before`, `after`, output hoặc các phần khác của JSON.

Vì vậy, cần xem saved plan và JSON plan như dữ liệu nhạy cảm:

- Không in toàn bộ JSON ra log CI/CD.
- Không đưa nội dung plan vào comment công khai của pull request.
- Hạn chế quyền tải artifact plan.
- Mã hóa nơi lưu trữ và truyền tải artifact theo chính sách tổ chức.
- Đặt thời hạn lưu giữ phù hợp.
- Không ghi giá trị secret vào báo cáo policy.
- Chỉ lưu các trường đã được chọn lọc và làm sạch khi cần tạo báo cáo.

Thuộc tính `sensitive = true` giúp kiểm soát cách hiển thị trong một số giao diện Terraform, nhưng không thay thế bảo vệ state, saved plan, JSON artifact hoặc log.

## 9. Đọc planned_values và output_changes

### planned_values

`planned_values` mô tả giá trị dự kiến của các resource và output sau khi plan được áp dụng. Nó hữu ích khi công cụ cần đánh giá trạng thái mục tiêu, không chỉ những resource có thay đổi.

Cấu trúc resource thường nằm dưới `planned_values.root_module.resources`, và module con có thể xuất hiện trong `child_modules`.

Ví dụ rút gọn:

```json
{
  "planned_values": {
    "root_module": {
      "resources": [
        {
          "address": "aws_s3_bucket.logs",
          "type": "aws_s3_bucket",
          "name": "logs",
          "values": {
            "bucket": "example-audit-logs"
          }
        }
      ],
      "child_modules": []
    }
  }
}
```

Một số giá trị có thể unknown hoặc không xuất hiện. Consumer không nên coi planned_values là bản ghi đầy đủ mọi giá trị cuối cùng khi còn các thuộc tính chỉ được provider xác định trong apply.

### output_changes

`output_changes` mô tả thay đổi của các output trong root module:

```json
{
  "output_changes": {
    "application_endpoint": {
      "actions": ["update"],
      "before": "https://old.example.internal",
      "after": "https://new.example.internal",
      "after_unknown": false,
      "before_sensitive": false,
      "after_sensitive": false
    }
  }
}
```

Công cụ có thể dùng trường này để tạo báo cáo về output thay đổi. Tuy nhiên, nếu output nhạy cảm, không được đưa giá trị vào log hoặc báo cáo không được bảo vệ.

Output không thay thế `resource_changes`. Một resource có thể thay đổi nhưng output không đổi; ngược lại, output có thể thay đổi do giá trị phụ thuộc khác. Nên kiểm tra cả hai tùy mục đích policy.

## 10. Phân biệt planned changes với resource drift

`resource_changes` mô tả các hành động Terraform dự định thực hiện theo plan. `resource_drift` mô tả các khác biệt mà Terraform phát hiện giữa state trước đó và trạng thái thực tế được provider đọc lại.

Ví dụ:

- State ghi máy ảo dùng `t3.small`.
- Một người thay đổi trực tiếp trên cloud console thành `t3.medium`.
- Khi refresh trong quá trình plan, Terraform phát hiện giá trị thực tế khác state.
- `resource_drift` có thể thể hiện khác biệt đó.

Drift và planned change có quan hệ nhưng không đồng nghĩa:

| Trường | Trả lời câu hỏi |
|---|---|
| `resource_drift` | Hạ tầng thực tế đã lệch khỏi state trước đó ở đâu? |
| `resource_changes` | Terraform dự định làm gì để đạt trạng thái theo cấu hình? |
| `planned_values` | Trạng thái dự kiến sau khi áp dụng plan là gì? |

Một resource có drift có thể được cập nhật về cấu hình mong muốn, được chấp nhận theo thay đổi mới hoặc có một hành động khác tùy cấu hình và provider. Công cụ kiểm tra nên xem cả drift lẫn hành động dự kiến để phân biệt phát hiện sai lệch với quyết định khắc phục.

Không nên tự động coi mọi drift là lỗi cần xóa hoặc sửa ngay. Có thể đó là thay đổi có chủ đích cần được đưa trở lại cấu hình; cũng có thể là thao tác ngoài quy trình cần điều tra.

## 11. Xây dựng policy checks từ JSON plan

Một công cụ kiểm tra tự động thường thực hiện các bước:

1. Đọc JSON document và xác minh `format_version`.
2. Xác nhận `terraform_version` nằm trong phạm vi đã kiểm thử.
3. Duyệt `resource_changes`.
4. Phân loại hành động trong `change.actions`.
5. Kiểm tra thuộc tính trước/sau và các mask unknown/sensitive.
6. Áp dụng quy tắc theo resource type, address, module hoặc môi trường.
7. Tạo kết quả pass, warning hoặc fail cùng lý do.
8. Chỉ cho phép bước approval tiếp tục khi policy đạt yêu cầu.

Một số ví dụ policy:

| Chính sách | Dữ liệu cần kiểm tra |
|---|---|
| Không xóa database production | `address`, `change.actions`, tag hoặc metadata môi trường |
| Không tạo bucket không mã hóa | `type`, `change.after`, trạng thái unknown của thuộc tính mã hóa |
| Không mở cổng quản trị ra Internet | Rule ingress trong `after`, CIDR và port |
| Bắt buộc tag Owner | Tag trong `planned_values` hoặc `change.after` |
| Cảnh báo thay thế máy chủ | `change.actions` và `replace_paths` |
| Kiểm tra drift | `resource_drift` và địa chỉ resource |
| Review output endpoint | `output_changes` và sensitive masks |

Policy cần được thiết kế theo schema thực tế của từng resource type. Không nên giả định mọi provider dùng cùng tên thuộc tính hoặc cùng cấu trúc lồng nhau.

### Ví dụ truy vấn JSON với jq

Có thể dùng `jq` để trích xuất các resource có hành động delete hoặc replace:

```bash
jq -r '
  .resource_changes[]?
  | select(
      (.change.actions | index("delete")) != null
    )
  | [.address, (.change.actions | join(","))]
  | @tsv
' tfplan.json
```

Truy vấn này liệt kê địa chỉ và chuỗi hành động của resource có chứa hành động delete. Nó sẽ bao gồm cả resource bị xóa và resource bị thay thế; nếu policy cần phân loại riêng, hãy kiểm tra chính xác toàn bộ mảng `actions`.

Ví dụ lọc riêng hành động xóa thuần:

```bash
jq -r '
  .resource_changes[]?
  | select(.change.actions == ["delete"])
  | .address
' tfplan.json
```

Ví dụ liệt kê resource được tạo:

```bash
jq -r '
  .resource_changes[]?
  | select(.change.actions == ["create"])
  | .address
' tfplan.json
```

Các ví dụ trên chỉ minh họa cách truy vấn. Trong pipeline thực tế, cần xử lý trường thiếu, JSON lỗi, version không hỗ trợ và dữ liệu sensitive; không nên chỉ dựa vào một lệnh lọc ngắn để quyết định apply production.

## 12. Thiết kế kết quả policy rõ ràng

Một công cụ policy nên trả kết quả có cấu trúc, giải thích được vì sao plan được chấp nhận hoặc từ chối. Ví dụ:

```json
{
  "result": "blocked",
  "checks": [
    {
      "name": "no-production-database-delete",
      "status": "failed",
      "resource": "aws_db_instance.production",
      "reason": "Plan contains a delete action for a production database."
    },
    {
      "name": "required-owner-tag",
      "status": "passed"
    }
  ]
}
```

Kết quả minh họa này là output của công cụ policy, không phải cấu trúc do Terraform tạo ra.

Nên phân biệt ít nhất ba trạng thái:

- **Pass:** dữ liệu đủ và không vi phạm chính sách.
- **Warn:** phát hiện điều cần reviewer chú ý nhưng chưa đủ căn cứ để tự động chặn.
- **Fail:** vi phạm chính sách hoặc thiếu dữ liệu bắt buộc để đánh giá an toàn.

Nếu parser không hỗ trợ format version, không đọc được JSON hoặc không thể xác định thuộc tính quan trọng vì unknown, không nên tự động coi là pass. Có thể trả trạng thái fail hoặc review-required tùy mức độ rủi ro.

Kết quả policy nên chỉ chứa resource address, tên rule và lý do cần thiết. Tránh sao chép toàn bộ `before`, `after` hoặc output có thể chứa secret vào báo cáo.

## 13. Tích hợp JSON plan vào CI/CD

Một pipeline có thể tách thành các giai đoạn:

```mermaid
flowchart TD
    A["Pull request / commit"] --> B["terraform init"]
    B --> C["terraform validate"]
    C --> D["terraform plan -out=tfplan"]
    D --> E["terraform show -json tfplan"]
    E --> F["JSON parser và policy checks"]
    F --> G{"Policy đạt?"}
    G -->|Không| H["Fail pipeline và báo lý do"]
    G -->|Có| I["Review / approval"]
    I --> J["Apply saved plan"]
    J --> K["Ghi nhận kết quả triển khai"]
```

Các điểm cần bảo đảm:

- Plan và JSON được tạo từ cùng một commit, cấu hình, workspace và backend.
- Artifact plan được gắn với đúng lần chạy pipeline.
- JSON parser kiểm tra format version và xử lý trường tùy chọn.
- Policy không chỉ tìm chuỗi trong output mà đọc cấu trúc JSON.
- Approval gate tham chiếu đúng saved plan đã kiểm tra.
- Nếu cấu hình, state hoặc plan thay đổi, cần tạo và kiểm tra lại artifact.
- Saved plan và JSON artifact được bảo vệ như dữ liệu nhạy cảm.
- Log chỉ chứa thông tin cần thiết để review, không in secret.

Khi đã kiểm tra saved plan, bước apply nên dùng chính tệp plan đó:

```bash
terraform apply tfplan
```

Không chạy một `terraform apply` mới không có saved plan nếu mục tiêu là bảo đảm artifact đã review chính là artifact được triển khai. Nếu saved plan không còn hợp lệ do state hoặc cấu hình thay đổi, hãy tạo plan mới và chạy lại policy checks.

## 14. Lỗi thường gặp khi đọc plan JSON

| Lỗi | Hệ quả | Cách xử lý |
|---|---|---|
| Phân tích `terraform plan -json` như plan document | Không tìm thấy `resource_changes` ở dạng mong đợi | Dùng `terraform show -json tfplan` cho plan document |
| Bỏ qua `format_version` | Parser có thể đọc sai schema mới | Kiểm tra phiên bản định dạng trước khi parse |
| Chỉ tìm `["delete"]` | Bỏ sót replace có hành động delete | Phân tích toàn bộ mảng `actions` |
| Xem null là giá trị cuối cùng | Nhầm unknown với null thực | Kiểm tra `after_unknown` |
| Bỏ qua sensitive masks | Có thể làm lộ secret trong báo cáo | Kiểm tra mask và bảo vệ toàn bộ artifact |
| Chỉ đọc `resource_changes` | Bỏ qua drift hoặc output changes | Kiểm tra thêm `resource_drift`, `planned_values`, `output_changes` khi phù hợp |
| Giả định mọi trường đều có mặt | Parser lỗi với trường tùy chọn | Xử lý trường thiếu và collection rỗng |
| Apply một plan khác với plan đã kiểm tra | Policy không còn gắn với thay đổi thực tế | Apply saved plan đã review |

Một consumer tốt phải xử lý dữ liệu không đầy đủ và phiên bản mới một cách có chủ đích. Không nên âm thầm bỏ qua lỗi parse rồi cho pipeline tiếp tục.

## 15. Quy trình review plan JSON trước khi triển khai

Khi xây dựng hoặc vận hành công cụ kiểm tra, có thể dùng checklist sau:

1. Xác minh đúng thư mục root module, workspace và backend.
2. Khởi tạo provider theo lock file đã review.
3. Tạo saved plan từ commit cần triển khai.
4. Xuất JSON bằng `terraform show -json`.
5. Kiểm tra `format_version` và `terraform_version`.
6. Đọc `resource_changes` để phân loại create, update, delete và replace.
7. Kiểm tra `before`, `after`, `after_unknown` và các sensitive masks.
8. Kiểm tra `resource_drift` nếu cần đánh giá sai lệch thực tế.
9. Kiểm tra `planned_values` và `output_changes` theo policy.
10. Tạo báo cáo pass/warn/fail mà không làm lộ secret.
11. Yêu cầu reviewer phê duyệt đúng saved plan.
12. Apply chính saved plan đã kiểm tra và lưu kết quả triển khai.

Với resource quan trọng như database, network gateway hoặc bucket lưu dữ liệu, policy nên xác định rõ hành động nào cần chặn, hành động nào cần approval bổ sung và trường hợp nào phải yêu cầu người vận hành đánh giá thủ công.

## 16. Ghi nhớ

`terraform show -json tfplan` xuất saved plan thành một JSON document để công cụ tự động đọc cấu trúc thay đổi. `format_version` giúp xác định schema, `resource_changes` mô tả hành động theo từng resource, `planned_values` thể hiện trạng thái dự kiến, `output_changes` mô tả output và `resource_drift` phản ánh sai lệch được phát hiện.

Khi phân tích, hãy xử lý đầy đủ các dạng action, phân biệt unknown với null, đọc sensitive masks và bảo vệ artifact vì JSON có thể chứa dữ liệu nhạy cảm. Công cụ policy cần xử lý version và trường tùy chọn, giải thích rõ pass/warn/fail, rồi gắn kết quả review với chính saved plan được apply. Cách làm này giúp tự động hóa kiểm tra mà vẫn giữ được khả năng truy vết và kiểm soát thay đổi hạ tầng.
