# Kiểm thử tương thích và chuẩn bị hướng dẫn nâng cấp cho người dùng

## 1. Vì sao module cần kiểm thử tương thích?

Terraform module thường được nhiều root module và nhiều nhóm sử dụng. Một thay đổi nhỏ trong input, output, provider constraint hoặc địa chỉ resource có thể ảnh hưởng đến những môi trường đã triển khai từ trước. Module vẫn có thể vượt qua `terraform validate` trong repository của tác giả nhưng gây lỗi khi được gọi từ một root module khác, dùng provider version khác hoặc nâng cấp state hiện hữu.

Kiểm thử tương thích giúp xác nhận module hoạt động trong phạm vi phiên bản đã công bố và giữ được hợp đồng mà người dùng đang phụ thuộc. Hướng dẫn nâng cấp giúp người dùng hiểu điều gì thay đổi, cần chỉnh cấu hình nào, state có cần migration không và phải kiểm tra gì trước khi apply.

Hai hoạt động cần đi cùng nhau:

- **Compatibility testing** cung cấp bằng chứng kỹ thuật rằng module hoạt động với các phiên bản Terraform/provider và các cách gọi được hỗ trợ.
- **Upgrade guidance** chuyển các thay đổi kỹ thuật thành các bước cụ thể để người dùng nâng cấp an toàn.

Một bản phát hành chỉ có changelog ngắn mà không nêu tác động đến state hoặc resource lifecycle thường chưa đủ cho module quản lý hạ tầng quan trọng.

## 2. Xác định các chiều tương thích

Không nên xem tương thích chỉ là việc cấu hình có parse được hay không. Một module có nhiều hợp đồng khác nhau cần được kiểm tra:

| Chiều tương thích | Nội dung cần xác nhận | Ví dụ rủi ro |
| --- | --- | --- |
| Terraform CLI | Phiên bản CLI thấp nhất và các phiên bản được hỗ trợ | Dùng cú pháp hoặc tính năng chỉ có ở CLI mới hơn |
| Provider | Source address và dải phiên bản provider | Thuộc tính resource đổi tên hoặc thay đổi hành vi |
| Module interface | Tên, kiểu, default và validation của input/output | Đổi input bắt buộc làm root module cũ không validate |
| Resource address | Địa chỉ resource/module trong state | Đổi tên resource khiến Terraform đề xuất destroy/create |
| Hành vi hạ tầng | Kết quả tạo, cập nhật, thay thế và xóa | Thay default khiến nhiều máy chủ bị replacement |
| Examples | Cách gọi module của người dùng | Ví dụ không còn hoạt động với giao diện mới |
| Nền tảng/API | Dịch vụ, region hoặc tính năng provider sử dụng | API thay đổi hoặc tính năng không có ở một region |
| Vận hành | Backup, migration, rollback và deprecation | Người dùng không thể quay lại phiên bản trước một cách an toàn |

Trước khi thiết kế test, hãy viết rõ module hỗ trợ phiên bản Terraform và provider nào, input/output công khai nào được cam kết, cũng như những thay đổi nào có thể ảnh hưởng đến tài nguyên đã tồn tại.

## 3. Công bố phạm vi phiên bản được hỗ trợ

Module khai báo phiên bản Terraform và provider trong khối `terraform`:

```hcl
terraform {
  required_version = ">= 1.5.0, < 2.0.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = ">= 5.0, < 7.0"
    }
  }
}
```

Các ràng buộc trên chỉ là ví dụ minh họa. Dải phiên bản thực tế phải dựa trên phiên bản thấp nhất đã kiểm thử và phiên bản provider mà module thật sự hỗ trợ. Không khai báo một dải rộng chỉ vì cấu hình hiện tại tình cờ validate được.

`required_version` mô tả phạm vi Terraform CLI có thể sử dụng module. `required_providers` mô tả provider source và các phiên bản provider được chấp nhận. Root module tiêu thụ module cần thỏa mãn đồng thời ràng buộc của chính nó và tất cả module con.

Với module tái sử dụng, nên tránh ràng buộc quá hẹp nếu không có lý do kỹ thuật. Ràng buộc quá rộng lại có thể cho phép phiên bản chưa được kiểm thử. Hãy chọn phạm vi có bằng chứng, ghi rõ trong README và mở rộng sau khi bổ sung kiểm thử.

## 4. Xây dựng ma trận tương thích

Ma trận giúp nhóm xác định tổ hợp phiên bản nào cần kiểm tra. Không nhất thiết phải chạy mọi tổ hợp có thể có; ưu tiên các điểm biên và các phiên bản mà người dùng thực sự được cam kết hỗ trợ.

Ví dụ ma trận cho một module AWS:

| Terraform CLI | AWS provider | Mục đích |
| --- | --- | --- |
| Phiên bản tối thiểu công bố | Phiên bản thấp nhất trong dải | Xác nhận module chạy với cấu hình tối thiểu được hỗ trợ |
| Phiên bản tối thiểu công bố | Phiên bản mới nhất được hỗ trợ | Kiểm tra thay đổi provider trong khi giữ CLI ở ngưỡng thấp |
| Phiên bản CLI ổn định hiện hành của nhóm | Phiên bản thấp nhất | Phát hiện khác biệt giữa CLI cũ và mới |
| Phiên bản CLI ổn định hiện hành của nhóm | Phiên bản mới nhất được hỗ trợ | Kiểm tra tổ hợp mục tiêu thường dùng |
| Phiên bản CLI mới đang đánh giá | Provider mới dự kiến hỗ trợ | Phát hiện sớm thay đổi trước khi mở rộng constraint |

Ma trận cần ghi rõ tổ hợp nào là bắt buộc, tổ hợp nào chỉ là thử nghiệm trước phát hành. Nếu một provider major version chưa được hỗ trợ, không nên để người dùng suy luận rằng module đã tương thích chỉ vì version constraint cho phép cài đặt.

Khi số provider hoặc phiên bản tăng, có thể dùng chiến lược kiểm thử theo biên: phiên bản tối thiểu, phiên bản khuyến nghị và phiên bản mới nhất trong dải hỗ trợ. Những tổ hợp có lịch sử lỗi hoặc thay đổi API lớn nên được bổ sung riêng.

## 5. Kiểm tra lock file và cách chọn provider version

Root module tiêu thụ module thường có `.terraform.lock.hcl` ghi lại provider version cụ thể và checksum. Tệp này giúp các lần khởi tạo trong cùng root module dùng lựa chọn provider nhất quán.

Trong kiểm thử tương thích:

- Dùng `terraform init` để kiểm tra tổ hợp được khóa trong lock file.
- Dùng `terraform init -upgrade` trong một job hoặc nhánh kiểm thử riêng để đánh giá phiên bản mới trong constraint.
- Review thay đổi lock file thay vì tự động commit mọi nâng cấp.
- Kiểm tra provider source address, không chỉ local name như `aws`.
- Không chia sẻ lock file của một root module như thể nó khóa phiên bản module Registry; provider và module source có cơ chế chọn phiên bản khác nhau.

Một module Registry có `version` trong module block; module Git thường được pin bằng tag hoặc commit ref. Provider version được giải quyết theo `required_providers` và lock file của root module tiêu thụ.

## 6. Kiểm thử cấu hình và giao diện module

Các kiểm tra tĩnh là lớp đầu tiên:

```bash
terraform fmt -check -recursive
terraform init -backend=false
terraform validate
```

`terraform fmt -check -recursive` kiểm tra định dạng các tệp Terraform trong cây thư mục. `terraform init -backend=false` khởi tạo provider/module mà không kết nối backend state của môi trường thật. `terraform validate` kiểm tra cấu trúc và tính hợp lệ nội bộ của cấu hình.

Những lệnh này không chứng minh resource có thể được tạo thành công trên cloud, không xác nhận mọi giá trị đầu vào thực tế và không thay thế plan hoặc integration test. Cần kết hợp với các kiểm tra khác.

### 6.1. Kiểm tra input contract

Với mỗi input, kiểm tra:

- Tên và kiểu dữ liệu có đúng với README không?
- Biến bắt buộc có validation phù hợp không?
- Default có an toàn và có thể dự đoán không?
- Map/list có xử lý đúng trường hợp rỗng, một phần tử và nhiều phần tử không?
- Các khóa định danh có duy nhất và ổn định không?
- Thông báo lỗi có giúp người dùng sửa đầu vào không?

Ví dụ biến CIDR cần từ chối chuỗi không hợp lệ hoặc giá trị không thuộc phạm vi module hỗ trợ. Với các quy tắc phức tạp, có thể kiểm tra bằng Terraform test hoặc test harness bên ngoài.

### 6.2. Kiểm tra output contract

Kiểm tra output có tên và kiểu như tài liệu công bố. Nếu người dùng tham chiếu `module.network.vpc_id`, đổi tên output có thể làm cấu hình downstream không validate. Output nhạy cảm cần được đánh dấu và tài liệu phải nhắc rằng state vẫn chứa dữ liệu cần bảo vệ.

Nếu output là map theo khóa `for_each`, giữ ổn định ý nghĩa khóa qua các phiên bản. Thay đổi từ list sang map hoặc ngược lại có thể là thay đổi phá vỡ hợp đồng dù tên output không đổi.

## 7. Kiểm thử các examples như root module của người dùng

Mỗi example nên được kiểm tra từ chính thư mục của nó, vì đó là cách người dùng thực sự gọi module:

```text
examples/
  basic/
    main.tf
    variables.tf
    outputs.tf
  existing-network/
    main.tf
    variables.tf
    outputs.tf
```

Với từng example, kiểm tra:

1. Source path hoặc Registry/Git ref có hợp lệ không?
2. Provider requirements và version constraint có đầy đủ không?
3. Input có thể cung cấp bằng biến hoặc giá trị mặc định an toàn không?
4. Output có được tham chiếu đúng tên và kiểu không?
5. Ví dụ có phụ thuộc credential hoặc tệp cục bộ không được công bố không?
6. Plan có tạo đúng phạm vi resource như mô tả không?
7. Hướng dẫn destroy có giải thích tác động và dữ liệu cần giữ không?

Examples không nên chỉ là đoạn HCL trong README không thể chạy. Một root module độc lập cho phép nhóm kiểm tra chính xác giao diện công khai và phát hiện khi module thay đổi làm ví dụ cũ không còn hợp lệ.

## 8. Dùng terraform test để kiểm tra hành vi

Terraform có framework `terraform test`, sử dụng các tệp `.tftest.hcl` hoặc `.tftest.json`. Framework được giới thiệu từ Terraform 1.6.0. Test có thể chạy lệnh plan hoặc apply và kiểm tra điều kiện bằng các khối `assert`.

Ví dụ tệp `tests/network.tftest.hcl`:

```hcl
run "validates_network_configuration" {
  command = plan

  variables {
    name       = "test-network"
    cidr_block = "10.60.0.0/16"
    tags = {
      Environment = "test"
    }
  }

  assert {
    condition     = aws_vpc.main.cidr_block == "10.60.0.0/16"
    error_message = "VPC phải dùng đúng CIDR đầu vào."
  }
}
```

Test minh họa giả định module có biến `name`, `cidr_block`, `tags` và resource `aws_vpc.main`. Cần điều chỉnh địa chỉ và biến theo module thực tế.

Chạy test bằng:

```bash
terraform test
```

Test có thể dùng provider thật, nên một số cấu hình cần credential hoặc kết nối dịch vụ. Với Terraform 1.7 trở lên, framework hỗ trợ mock provider để kiểm tra nhiều trường hợp mà không gọi API cloud thật:

```hcl
mock_provider "aws" {}

run "plans_network_without_cloud_credentials" {
  command = plan

  variables {
    name       = "test-network"
    cidr_block = "10.60.0.0/16"
  }

  assert {
    condition     = aws_vpc.main.cidr_block == "10.60.0.0/16"
    error_message = "CIDR của VPC phải khớp với đầu vào."
  }
}
```

Mock provider phù hợp để kiểm tra cấu hình và logic trong plan; nó không chứng minh API thật chấp nhận mọi thuộc tính hoặc dịch vụ có thể tạo resource. Cần giữ một số integration test với provider thật ở môi trường được kiểm soát.

### 8.1. Phân biệt plan test và apply test

Test dùng `command = plan` kiểm tra kết quả lập kế hoạch mà không yêu cầu triển khai tài nguyên thật. Test dùng `command = apply` có thể tạo tài nguyên thật nếu không mock provider hoặc không dùng môi trường kiểm thử phù hợp.

Terraform test quản lý state riêng cho lần test và có cơ chế cleanup các tài nguyên do apply test tạo. Dù vậy, không nên giả định cleanup sẽ luôn thành công trong mọi sự cố API hoặc môi trường. Hãy kiểm tra kỹ test trước khi chạy, dùng account/project riêng và theo dõi tài nguyên sau test.

Không chạy apply test trên production. Tài nguyên test cần có tên/tag dễ nhận diện, giới hạn quyền và chính sách dọn dẹp rõ ràng.

## 9. Kiểm thử tích hợp với provider thật

Một số hành vi chỉ có thể xác nhận khi gọi API thật: quyền IAM, quy tắc mạng, thuộc tính được dịch vụ chấp nhận, import, cập nhật tại chỗ và replacement. Integration test nên chạy trong tài khoản hoặc project sandbox.

Một quy trình có thể gồm:

1. Cấp danh tính test có quyền tối thiểu cần thiết.
2. Khởi tạo backend/state riêng cho test hoặc dùng cơ chế test cô lập.
3. Chạy plan và review phạm vi tạo tài nguyên.
4. Apply trong môi trường sandbox.
5. Kiểm tra outputs, resource attributes và API/service health.
6. Thử thay đổi input quan trọng để kiểm tra update/replacement behavior.
7. Kiểm tra destroy và xác nhận tài nguyên test được dọn.
8. Lưu log, provider version, Terraform version và kết quả.

Không nên dùng state production cho integration test. Dữ liệu test, quyền cloud và tài nguyên cần được cô lập để test thất bại không ảnh hưởng dịch vụ thật.

## 10. Kiểm thử tính tương thích của state và resource address

Module có thể thay đổi cấu trúc nội bộ trong khi người dùng đã có resource instance trong state. Vì vậy, compatibility test cần kiểm tra nâng cấp từ cấu hình cũ sang cấu hình mới, không chỉ test một lần triển khai mới.

Các thay đổi cần chú ý:

- Đổi tên resource hoặc data source.
- Chuyển resource vào module con hoặc ra khỏi module.
- Đổi khóa `for_each` hoặc cách dùng `count`.
- Đổi kiểu input/output.
- Thay đổi default làm resource bị replacement.
- Đổi provider source hoặc yêu cầu provider version mới.
- Thay đổi cách tạo hoặc quản lý một resource đã tồn tại.

Khi đổi địa chỉ resource mà muốn giữ đối tượng hiện hữu, dùng `moved` block:

```hcl
moved {
  from = aws_subnet.private
  to   = aws_subnet.application
}
```

Với module đã phát hành, giữ `moved` block trong các phiên bản mà người dùng cần đi qua để Terraform có thể chuyển địa chỉ state. Nếu có nhiều bước đổi cấu trúc, cung cấp đường dẫn migration theo phiên bản và kiểm tra plan từ state cũ.

Không dùng `terraform state mv` như một bước tự động trong mọi lần nâng cấp nếu có thể cung cấp `moved` block. Nếu phải dùng thao tác state thủ công, hướng dẫn cần yêu cầu backup, đúng backend/workspace, locking và review plan sau migration.

## 11. Phân loại thay đổi theo mức độ tương thích

Semantic Versioning (SemVer) cung cấp quy ước để người dùng hiểu mức độ thay đổi của module:

| Loại phiên bản | Thay đổi thường gặp | Ví dụ |
| --- | --- | --- |
| Patch `x.y.Z` | Sửa lỗi không thay đổi hợp đồng công khai | Sửa lỗi mô tả, điều kiện validation hoặc logic không phá vỡ hành vi cam kết |
| Minor `x.Y.0` | Thêm chức năng tương thích ngược | Thêm input tùy chọn, output mới hoặc example mới |
| Major `X.0.0` | Thay đổi phá vỡ tương thích | Xóa/đổi tên input hoặc output, đổi kiểu, đổi default gây tác động lớn |

Terraform module có thể có breaking change về state hoặc hạ tầng ngay cả khi tên input/output không đổi. Ví dụ đổi resource address mà không có migration có thể làm Terraform đề xuất destroy/create; thay đổi thuộc tính bất biến có thể thay thế resource; đổi default có thể tác động mọi consumer.

Vì vậy, khi chọn SemVer, hãy đánh giá cả API HCL, địa chỉ state, hành vi resource và yêu cầu vận hành. Không dùng patch version cho thay đổi có thể làm mất dữ liệu hoặc buộc người dùng sửa cấu hình.

## 12. Chuẩn bị changelog cho mỗi lần phát hành

Changelog nên mô tả thay đổi theo tác động tới người tiêu thụ, không chỉ liệt kê tệp đã sửa. Có thể chia thành:

- **Added:** input/output hoặc tính năng mới.
- **Changed:** hành vi, default, provider constraint hoặc cách tạo resource được điều chỉnh.
- **Deprecated:** giao diện cũ vẫn còn nhưng sẽ bị loại bỏ ở phiên bản tương lai.
- **Fixed:** lỗi được sửa và ảnh hưởng của bản sửa.
- **Removed:** thành phần bị loại bỏ và cách thay thế.
- **Migration:** bước bắt buộc để chuyển state hoặc cấu hình.

Ví dụ mục changelog:

```markdown
## 3.0.0 - 2026-11-30

### Changed
- Đổi input `subnet_cidrs` từ list(string) sang map(object(...)) để giữ khóa ổn định.

### Migration
- Chuyển cấu hình đầu vào sang map theo tên subnet.
- Các địa chỉ instance được ánh xạ bằng moved blocks trong module.
- Chạy plan ở môi trường test và kiểm tra không có destroy ngoài dự kiến.

### Compatibility
- Terraform >= 1.5.0
- AWS provider >= 5.0, < 7.0
```

Ngày, phiên bản và nội dung ở đây chỉ là ví dụ. Changelog thực tế phải phản ánh đúng release được phát hành.

## 13. Viết upgrade guide theo từng đường nâng cấp

Upgrade guide nên cho người dùng biết điểm xuất phát, phiên bản đích, các thay đổi cần làm và cách xác nhận thành công. Không nên chỉ viết “đổi version trong module block rồi chạy init”.

Một hướng dẫn nâng cấp cần có:

1. **Phạm vi:** phiên bản nguồn nào được hỗ trợ và phiên bản đích nào đang hướng dẫn.
2. **Điều kiện trước:** Terraform CLI, provider, quyền, backup và trạng thái backend/workspace.
3. **Thay đổi giao diện:** input/output đổi tên, đổi kiểu, thêm hoặc xóa.
4. **Thay đổi resource:** resource address, `count`/`for_each`, provider mapping và lifecycle.
5. **Migration state:** `moved` blocks, thao tác state cần thiết hoặc thay đổi không thể tự động chuyển.
6. **Các bước thực hiện:** chỉnh HCL, init, validate, plan và review.
7. **Kiểm tra sau nâng cấp:** output, resource ID, health check và drift.
8. **Phương án xử lý lỗi:** dừng ở bước nào, giữ artifact nào và liên hệ ai.
9. **Giới hạn rollback:** trường hợp nào có thể quay lại version cũ và trường hợp cần forward-fix.

Nếu hỗ trợ nâng cấp từ nhiều major version cũ, nên viết đường nâng cấp riêng hoặc bảng đường đi. Ví dụ `1.x -> 2.x -> 3.x` có thể cần hai bước migration khác nhau; không mặc định người dùng có thể nhảy thẳng từ mọi phiên bản cũ lên bản mới.

## 14. Mẫu upgrade guide cho người dùng

Ví dụ mẫu cho thay đổi từ module `2.x` lên `3.0.0`:

```markdown
# Upgrade guide: 2.x to 3.0.0

## Before you begin
- Xác nhận Terraform >= 1.5.0.
- Tạo backup state theo quy trình của backend.
- Ghi lại workspace và môi trường đang nâng cấp.
- Đọc changelog 3.0.0 và xác định các input đang dùng.

## Breaking changes
- `subnet_cidrs` dạng list(string) được thay bằng `subnets` dạng map(object(...)).
- Output `subnet_ids` nay là map theo khóa subnet.

## Update configuration
1. Chuyển list CIDR thành map có khóa ổn định.
2. Cập nhật tham chiếu output trong root module.
3. Đổi module version sang 3.0.0.

## Migrate and review
1. Chạy terraform init -upgrade.
2. Chạy terraform validate.
3. Chạy terraform plan -out=tfplan.
4. Kiểm tra moved block và xác nhận không có destroy ngoài dự kiến.
5. Review/approve plan theo quy trình môi trường.
6. Apply saved plan đã duyệt.

## Verify
- Kiểm tra VPC/subnet IDs và route table associations.
- Chạy health check cho workload phụ thuộc.
- Xác nhận không còn drift ngoài dự kiến.
```

Ví dụ trên là khuôn mẫu; các bước migration phải được thay bằng đúng input/output, resource address và điều kiện của module thực tế. Không hướng dẫn người dùng apply nếu chưa xác định rõ thao tác destroy/replacement.

## 15. Thiết kế lộ trình deprecation

Khi muốn loại bỏ input hoặc output, nên có giai đoạn deprecation nếu có thể:

1. Công bố giao diện mới và cách thay thế giao diện cũ.
2. Đánh dấu phần cũ trong README và changelog là deprecated.
3. Giữ tương thích trong một hoặc nhiều minor release nếu thiết kế cho phép.
4. Thêm cảnh báo hoặc validation phù hợp nếu người dùng còn truyền cấu hình cũ.
5. Nêu phiên bản dự kiến loại bỏ và thời gian chuyển đổi.
6. Loại bỏ trong major release cùng migration guide.

Không phải mọi thay đổi đều có thể hỗ trợ song song hai giao diện. Nếu không thể duy trì tương thích, hãy nói rõ lý do, phạm vi ảnh hưởng và phương án chuyển đổi.

Deprecation không chỉ áp dụng cho input/output. Nó cũng có thể liên quan provider alias, resource type, module source, output shape, cách tổ chức state hoặc một tính năng cloud sắp ngừng hỗ trợ.

## 16. Rollback và giới hạn khi nâng cấp

Rollback module không phải lúc nào cũng chỉ là đổi version về bản cũ. Sau khi apply phiên bản mới, state có thể đã được chuyển địa chỉ, resource đã bị thay thế hoặc thuộc tính hạ tầng đã thay đổi. Phiên bản cũ có thể không hiểu state mới hoặc lập kế hoạch thay đổi ngược ngoài ý muốn.

Trước khi phát hành, hãy xác định:

- Có thể quay lại version cũ trước apply hay không?
- Sau khi apply, có migration state một chiều nào không?
- `moved` block của phiên bản mới có cần giữ lại để consumer nâng cấp từ các phiên bản cũ hơn không?
- Có thể phục hồi bằng forward-fix thay vì downgrade không?
- Backup state và snapshot dữ liệu nào cần có trước khi triển khai?
- Resource replacement có làm mất dữ liệu hoặc thay đổi endpoint không?

Nếu migration đã được áp dụng, hướng dẫn nên nói rõ downgrade có được hỗ trợ hay không. Khi không thể rollback an toàn, nêu phương án forward-fix, khôi phục backup hoặc chuyển state có kiểm soát. Không hứa rằng đổi module version về cũ sẽ tự đảo ngược các thay đổi trên cloud.

## 17. Tự động hóa compatibility checks trong CI

CI có thể chia kiểm tra thành nhiều tầng để phản hồi nhanh và kiểm soát chi phí:

| Tầng | Kiểm tra | Khi nào chạy |
| --- | --- | --- |
| Nhanh | Format, validate, kiểm tra cấu trúc và tài liệu | Mỗi pull request |
| Module tests | `terraform test` với plan và mock provider khi phù hợp | Mỗi pull request |
| Example tests | Init/validate/plan các example độc lập | Mỗi pull request hoặc trước release |
| Version matrix | CLI/provider tối thiểu và phiên bản khuyến nghị | Pull request quan trọng và lịch định kỳ |
| Integration | Provider thật trong sandbox, apply/verify/destroy | Trước release hoặc thay đổi rủi ro cao |
| Upgrade test | Nâng state/config từ phiên bản cũ sang mới | Trước major release hoặc migration |

Pipeline nên lưu Terraform version, provider version, lock file, test result và log theo từng job. Nếu một tổ hợp phiên bản không còn được hỗ trợ, cập nhật ma trận và README trong cùng thay đổi.

Không nên chạy mọi integration test trên mỗi commit nếu chi phí hoặc thời gian quá lớn. Có thể chạy lớp kiểm tra nhanh thường xuyên và chạy kiểm thử provider thật theo lịch, trước release hoặc khi thay đổi resource quan trọng.

## 18. Checklist trước khi phát hành phiên bản mới

- [ ] Phạm vi Terraform CLI và provider version được công bố rõ.
- [ ] Ma trận tương thích đã kiểm tra các phiên bản biên quan trọng.
- [ ] Format, init và validate đều đạt.
- [ ] Input/output contract có kiểm thử và tài liệu đồng bộ.
- [ ] Examples độc lập được khởi tạo và lập plan thành công.
- [ ] Terraform tests bao phủ logic và trường hợp lỗi quan trọng.
- [ ] Integration tests được chạy cho thay đổi cần provider thật.
- [ ] Resource address và state migration đã được đánh giá.
- [ ] Moved blocks được cung cấp và giữ lại khi cần.
- [ ] SemVer phản ánh đúng mức độ breaking change.
- [ ] Changelog mô tả tác động đến người dùng.
- [ ] Upgrade guide có bước trước/sau, migration và kiểm tra.
- [ ] Deprecation và thời điểm loại bỏ được công bố.
- [ ] Rollback/forward-fix và backup requirements được giải thích.
- [ ] Artifact, log và test evidence được lưu theo chính sách.

## 19. Kết luận

Kiểm thử tương thích cần bao phủ Terraform CLI, provider, input/output contract, resource address, hành vi hạ tầng, examples và state migration. Ma trận phiên bản giúp xác định tổ hợp tối thiểu và khuyến nghị; `terraform validate`, `terraform test`, example tests và integration tests cung cấp bằng chứng ở các mức khác nhau.

Hướng dẫn nâng cấp cần chỉ rõ phiên bản nguồn/đích, breaking changes, cách cập nhật input/output, migration state, quy trình plan/review/apply, kiểm tra sau triển khai và giới hạn rollback. Kết hợp SemVer, changelog, deprecation policy và CI compatibility checks giúp người dùng nâng cấp module có dự đoán, giữ được tài nguyên hiện hữu và giảm nguy cơ thay đổi ngoài ý muốn.
