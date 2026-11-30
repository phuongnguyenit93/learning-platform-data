# Kiểm tra kết quả cleanup và phát hiện tài nguyên kiểm thử còn sót

## Vì sao cần xác minh cleanup sau mỗi lần kiểm thử?

Kiểm thử Terraform có thể tạo tài nguyên thật trên cloud. Một bài test dùng `command = apply` có thể tạo VPC, subnet, security group, máy ảo, database hoặc bucket để xác minh cấu hình. Sau khi kiểm thử, các tài nguyên tạm cần được hủy đúng cách để tránh phát sinh chi phí, giữ lại quyền truy cập không cần thiết hoặc làm nhiễu các lần kiểm thử tiếp theo.

Cleanup là một phần của kết quả kiểm thử. Một bài test chỉ được xem là hoàn tất về mặt vận hành khi cả hai việc đều đạt: assertion xác nhận hành vi mong muốn và tài nguyên tạm đã được xử lý theo chính sách. Test báo PASS nhưng để lại một database có chi phí cao vẫn là một quy trình chưa đạt.

Trong module **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM**, cần biết Terraform test tự dọn những tài nguyên nào, cách nhận biết cleanup thất bại và cách tìm tài nguyên còn sót sau khi state tạm đã biến mất. Việc xác minh phải dựa trên danh tính của từng lần chạy, inventory từ nền tảng và quy tắc retention đã thống nhất.

## Terraform test quản lý vòng đời tài nguyên kiểm thử như thế nào?

Terraform có framework kiểm thử tích hợp qua lệnh `terraform test` và các tệp `.tftest.hcl`. Một `run` block có thể dùng `command = plan` để kiểm tra kế hoạch hoặc `command = apply` để tạo tài nguyên thật và xác minh kết quả.

Ví dụ một bài test tạo network:

```hcl
# tests/network.tftest.hcl
run "create_test_network" {
  command = apply

  variables {
    name     = "orders-test"
    vpc_cidr = "10.91.0.0/16"
  }

  assert {
    condition     = output.vpc_id != ""
    error_message = "Module phải công bố VPC ID sau khi tạo network kiểm thử."
  }
}
```

`command = plan` không apply thay đổi lên hạ tầng; `command = apply` thực hiện apply trong môi trường test. Terraform test tạo state riêng cho quá trình kiểm thử và cố gắng hủy các tài nguyên do các run tạo ra khi quá trình kiểm thử kết thúc. Cleanup cũng được thực hiện khi test thất bại, nhưng bản thân thao tác destroy có thể gặp lỗi, ví dụ do quyền bị thu hồi, dependency chưa được xóa, resource có deletion protection hoặc dịch vụ cloud chưa hoàn tất thao tác bất đồng bộ.

Vì vậy, hãy đọc kết quả cuối của `terraform test` và diagnostic liên quan đến cleanup. Không suy ra rằng tất cả tài nguyên đã biến mất chỉ từ việc assertion trước đó thành công. Nếu cleanup báo lỗi hoặc kết quả không rõ ràng, cần thực hiện bước xác minh inventory độc lập.

Terraform CLI có tùy chọn `-no-cleanup` để giữ lại tài nguyên được tạo trong quá trình test, thường dùng khi cần điều tra lỗi:

```bash
terraform test -verbose
terraform test -no-cleanup -verbose
```

Lệnh thứ hai cố ý không dọn tài nguyên sau test. Chỉ dùng khi đã có người chịu trách nhiệm, mã nhận diện lần chạy và kế hoạch cleanup tiếp theo. Không bật `-no-cleanup` mặc định trong pipeline thường xuyên.

`terraform test` chỉ có thể dọn những tài nguyên thuộc state và vòng đời mà test framework quản lý. Tác dụng phụ bên ngoài Terraform, tài nguyên được tạo bởi một công cụ khác hoặc dữ liệu ghi vào dịch vụ bên ngoài có thể cần quy trình dọn riêng.

## Phân biệt test PASS với cleanup PASS

Kết quả kiểm thử nên được đánh giá theo hai nhóm độc lập:

| Kết quả assertion/test | Kết quả cleanup | Cách hiểu |
|---|---|---|
| PASS | PASS | Hành vi đạt yêu cầu và tài nguyên tạm đã được xử lý |
| FAIL | PASS | Test phát hiện lỗi; cleanup đã dọn tài nguyên được quản lý |
| PASS | FAIL | Hành vi được kiểm tra đạt nhưng còn tài nguyên hoặc cleanup gặp lỗi; phải xử lý trước khi đóng job |
| FAIL | FAIL | Có lỗi chức năng và rủi ro tài nguyên còn sót; cần giữ log, định danh tài nguyên và chuyển sang quy trình khôi phục |

Một pipeline có thể hiển thị test run thành công nhưng vẫn có bước inventory hậu kiểm riêng. Nên lưu kết quả assertion, thông tin cleanup và kết quả truy vấn tài nguyên còn tồn tại như các bằng chứng khác nhau. Không gộp chúng thành một trạng thái “test passed” duy nhất.

## Gắn định danh duy nhất cho tài nguyên kiểm thử

Để phát hiện tài nguyên còn sót, cần nhận diện được tài nguyên nào thuộc một lần test cụ thể. Tên chung như `test-vpc` hoặc `temp-db` không đủ nếu nhiều pipeline có thể chạy đồng thời.

Nên truyền một mã lần chạy ổn định từ CI hoặc người chạy test, ví dụ `ci-8421`, rồi gắn tag vào các tài nguyên hỗ trợ tagging:

```hcl
variable "test_run_id" {
  description = "Mã duy nhất của lần kiểm thử, do pipeline cấp."
  type        = string
}

variable "environment" {
  type    = string
  default = "test"
}

resource "aws_vpc" "test" {
  cidr_block = var.vpc_cidr

  tags = {
    Name        = "orders-${var.test_run_id}"
    ManagedBy   = "terraform-test"
    TestRun     = var.test_run_id
    Environment = var.environment
  }
}
```

Các resource con như subnet, security group, instance và log group cũng nên mang cùng mã `TestRun` nếu provider hỗ trợ tag. Khi đó, nhóm có thể truy vấn đúng tài nguyên của một lần chạy mà không đụng đến tài nguyên của pipeline khác.

Nếu dịch vụ không hỗ trợ tag, dùng tên có prefix hoặc suffix riêng theo run ID, hoặc ghi lại ID/ARN sau khi tạo. Không dùng tag `Environment=test` làm tiêu chí xóa duy nhất vì có thể có nhiều hệ thống test cùng chia sẻ account.

Không nên tự tạo mã ngẫu nhiên trong từng resource nếu các tài nguyên cần được gom thành một nhóm cleanup. Hãy tạo mã run ở pipeline hoặc lớp gọi root module rồi truyền xuống để mọi resource dùng cùng một giá trị.

## Tạo inventory kỳ vọng trước khi chạy test

Một quy trình cleanup có thể xác minh được cần biết test dự kiến tạo những gì. Trước khi chạy, xác định:

- Danh sách resource type mà test có thể tạo.
- Các ID/ARN hoặc tên tài nguyên sau khi apply.
- Tag và naming convention dùng để nhận diện.
- Những resource có retention hoặc deletion protection.
- Các tài nguyên phụ thuộc và thứ tự cần xóa.
- Những dữ liệu bên ngoài state cần cleanup riêng.

Ví dụ inventory cho một test network và application:

| Nhóm | Tài nguyên dự kiến | Khóa nhận diện |
|---|---|---|
| Network | VPC | `TestRun=ci-8421` |
| Network | Subnet, route table, security group | Cùng `TestRun=ci-8421` |
| Compute | EC2 instance | Cùng `TestRun=ci-8421` |
| Logging | Log group | Prefix `/terraform-test/ci-8421/` |
| Storage | S3 bucket | Tên chứa `ci-8421` và tag tương ứng |

Inventory kỳ vọng là cơ sở để so sánh sau cleanup. Nếu một resource không hỗ trợ tag hoặc không thể liệt kê bằng API chung, hãy ghi lại ID/ARN từ output hoặc log của test. Không chờ đến khi cleanup thất bại mới tìm cách suy đoán tài nguyên thuộc lần chạy nào.

## Xác minh tài nguyên còn sót bằng inventory của cloud

Sau khi `terraform test` kết thúc, truy vấn nền tảng theo tag hoặc tên của lần chạy. Ví dụ với AWS Resource Groups Tagging API:

```bash
aws resourcegroupstaggingapi get-resources \
  --tag-filters Key=ManagedBy,Values=terraform-test Key=TestRun,Values=ci-8421 \
  --query 'ResourceTagMappingList[].ResourceARN' \
  --output text
```

Nếu kết quả còn ARN, đối chiếu với inventory kỳ vọng và xác định đó là tài nguyên còn sót hay tài nguyên được giữ lại có chủ đích. API tagging chỉ tìm được những resource được hỗ trợ và có tag phù hợp; một kết quả rỗng không chứng minh mọi dịch vụ trong account đều không còn tài nguyên liên quan.

Có thể kiểm tra thêm bằng API chuyên biệt của từng dịch vụ. Ví dụ, liệt kê EC2 instance theo tag lần chạy:

```bash
aws ec2 describe-instances \
  --filters Name=tag:ManagedBy,Values=terraform-test Name=tag:TestRun,Values=ci-8421 \
  --query 'Reservations[].Instances[].[InstanceId,State.Name]' \
  --output table
```

Với resource quan trọng như database, bucket hoặc load balancer, hãy dùng API inventory tương ứng để xác minh trạng thái và thuộc tính retention. Kết quả truy vấn cần được giới hạn đúng account, region và run ID; không chạy lệnh xóa trên toàn bộ tài nguyên có tag chung.

Một số API inventory có độ trễ nhất quán hoặc cập nhật trạng thái bất đồng bộ. Nếu vừa destroy xong mà resource vẫn xuất hiện trong truy vấn, kiểm tra trạng thái dịch vụ và thử lại theo khoảng thời gian có giới hạn. Phân biệt resource đã ở trạng thái deleting với resource vẫn active; không kết luận cleanup thất bại chỉ từ một kết quả tức thời.

## Đối chiếu Terraform state với tài nguyên thực tế

Terraform state giúp biết những địa chỉ mà một state đang quản lý:

```bash
terraform workspace show
terraform state list
```

Với resource còn trong state, có thể đọc thuộc tính bằng `terraform state show`. Tuy nhiên, state list rỗng không có nghĩa account cloud không còn tài nguyên kiểm thử. Test framework có thể đã dọn hoặc xóa state tạm trong khi một resource bị bỏ sót vẫn còn trên nền tảng; resource tạo thủ công hoặc bởi provider phụ trợ cũng có thể không nằm trong state đó.

Normal plan và refresh-only plan chỉ refresh các resource mà state hiện tại đã biết. Chúng không tự động quét toàn bộ account để tìm remote object không có binding. Do đó, cần kết hợp:

- **State inspection** để tìm binding còn tồn tại trong state.
- **Cloud inventory** để tìm remote object mang tag hoặc tên của test run.
- **Test logs/outputs** để đối chiếu ID/ARN đã tạo.
- **Cleanup diagnostics** để biết resource nào destroy thất bại và vì sao.

Nếu test dùng `-no-cleanup`, cần lưu lại trạng thái và thông tin định danh đủ để chạy cleanup sau đó. Nếu state tạm không còn sẵn, không thể dùng `terraform state list` từ root configuration khác để suy ra những tài nguyên đã tạo. Dùng inventory và ID đã ghi nhận để xác định đối tượng trước khi chọn cách dọn.

## Phân loại tài nguyên còn sót

Không phải mọi tài nguyên xuất hiện sau test đều là orphan cần xóa. Phân loại trước khi hành động:

| Loại | Dấu hiệu | Cách xử lý |
|---|---|---|
| Cleanup thất bại | Log destroy báo lỗi; resource vẫn active | Xác định lỗi quyền, dependency, retention hoặc API rồi cleanup lại |
| Đang xóa | API trả trạng thái `deleting` hoặc tương đương | Chờ trong thời hạn quy định và xác minh lại |
| Giữ lại có chủ đích | Có retention policy, snapshot hoặc artifact phục vụ điều tra | Đối chiếu ticket/policy và ghi nhận owner, thời hạn giữ |
| Resource không được quản lý | Có tag/name của test run nhưng không còn trong state | Xác minh ID/ARN, owner và nguồn tạo trước khi dọn |
| Resource thuộc test run khác | Tag `TestRun` hoặc owner khác | Không xóa; chuyển kết quả cho đúng pipeline/owner |
| False positive | API inventory trả dữ liệu cũ hoặc resource đã được tái sử dụng hợp lệ | Xác minh trạng thái hiện tại và lịch sử trước khi đóng cảnh báo |

Chỉ cleanup khi có đủ bằng chứng tài nguyên thuộc đúng test run và không có yêu cầu giữ lại. Tag là tín hiệu nhận diện, không phải quyền tự động xóa. Một tag có thể bị gắn sai hoặc tồn tại trên tài nguyên dùng chung.

## Dọn tài nguyên còn sót an toàn

Ưu tiên dọn bằng state và cấu hình đã tạo ra tài nguyên. Nếu state của test còn tồn tại, xác nhận backend/workspace, xem `terraform state list`, kiểm tra các resource cần xóa rồi dùng quy trình destroy trên đúng state cô lập. Không chạy `terraform destroy` từ root module production hoặc từ một state khác chỉ vì tên resource giống nhau.

Nếu state tạm không còn, có thể cần một root configuration cleanup riêng hoặc công cụ/API của nhà cung cấp cloud. Trước khi xóa, xác minh chính xác ID/ARN, account, region, dependency và dữ liệu cần giữ. Với resource chưa được Terraform quản lý, có thể nhập nó vào một state cleanup tạm theo quy trình ownership phù hợp rồi destroy; chỉ làm khi đã xác nhận không có hệ thống khác đang quản lý cùng đối tượng.

Không dùng một lệnh xóa rộng theo tag `Environment=test` hoặc `ManagedBy=terraform-test` nếu chưa lọc theo `TestRun` và kiểm tra từng đối tượng. Pipeline chạy đồng thời có thể đang dùng tài nguyên có cùng tag chung.

### Thứ tự dependency khi cleanup

Các resource phụ thuộc thường cần được xóa theo thứ tự ngược với thứ tự tạo. Ví dụ, xóa instance và load balancer trước, sau đó security group/subnet, cuối cùng mới xóa VPC. Terraform graph xử lý thứ tự khi destroy các resource cùng state; nếu cleanup thủ công hoặc chia nhiều state, nhóm phải xác định thứ tự đó trong runbook.

### Những resource có retention hoặc deletion protection

Một số resource không thể xóa ngay:

- S3 bucket phải rỗng; bucket versioning có thể còn object version và delete marker.
- Database có thể bật deletion protection hoặc yêu cầu final snapshot.
- Load balancer có thể bật thuộc tính deletion protection.
- Log group hoặc snapshot có thể có retention policy.
- Tài nguyên dùng chung có thể được cố ý giữ lại sau test.

Đừng vô hiệu hóa retention hoặc deletion protection chỉ để làm pipeline xanh. Xác định chính sách test: resource nào được phép xóa, resource nào phải tạo snapshot, và artifact nào được giữ trong thời hạn cụ thể. Ghi nhận owner và thời điểm hết hạn cho tài nguyên được giữ lại.

## Thiết kế cleanup ngay từ lúc viết test

Cleanup dễ xác minh hơn nếu được thiết kế cùng test, thay vì bổ sung sau khi đã có orphan.

### Dùng phạm vi cô lập

Chạy test trong account/project hoặc subscription dành cho thử nghiệm nếu có thể. Dùng backend/state riêng, credential tối thiểu và quota giới hạn. Không chạy test tạo/xóa tài nguyên trên state production.

### Dùng naming và tagging nhất quán

Gắn `ManagedBy`, `TestRun`, `Environment` và owner vào resource hỗ trợ tag. Với tài nguyên không hỗ trợ tag, ghi ID/ARN hoặc đặt tên theo prefix có thể truy vấn. Không đưa secret vào tag vì tag có thể xuất hiện trong log và inventory API.

### Đặt timeout và chính sách retention

Xác định thời gian tối đa cho test và cleanup. Resource giữ lại để debug phải có người chịu trách nhiệm và thời hạn hết hạn. Tránh giữ vô thời hạn chỉ vì một lần test thất bại.

### Tách cleanup khỏi assertion chức năng

Giữ kết quả test assertion và cleanup verification riêng. Nếu assertion thất bại nhưng cleanup thành công, báo lỗi chức năng. Nếu assertion thành công nhưng cleanup thất bại, báo lỗi vận hành và không đánh dấu pipeline hoàn tất.

## Tích hợp kiểm tra cleanup trong CI/CD

Một pipeline có thể triển khai theo trình tự:

```mermaid
flowchart TD
  A[Generate unique test run ID] --> B[Run terraform test]
  B --> C[Collect test and cleanup diagnostics]
  C --> D[Query cloud inventory by TestRun]
  D --> E{Any unexpected resources?}
  E -->|No| F[Record cleanup PASS]
  E -->|Yes| G[Classify owner and retention]
  G --> H[Safe cleanup or escalation]
  H --> I[Verify inventory again]
  I --> J[Record final result]
```

Các bước CI nên:

1. Tạo run ID duy nhất và truyền vào Terraform variables.
2. Chạy `terraform test` với cleanup mặc định; chỉ dùng `-no-cleanup` trong job debug có kiểm soát.
3. Thu thập log, test result và thông tin ID/ARN của resource.
4. Truy vấn inventory theo `TestRun` trong đúng account và region.
5. So sánh với danh sách resource được phép giữ lại.
6. Nếu còn tài nguyên ngoài dự kiến, xác định owner và nguyên nhân trước khi cleanup.
7. Truy vấn lại sau cleanup để xác nhận resource đã biến mất hoặc chuyển sang trạng thái retention đã được phê duyệt.
8. Lưu kết quả cleanup, thời gian xử lý và các resource được giữ lại vào artifact/log được bảo vệ.

Job cleanup cần có quyền tối thiểu đủ để đọc inventory và xóa đúng loại tài nguyên của test. Không cấp quyền xóa toàn bộ account chỉ để đơn giản hóa cleanup. Nếu cần quyền cao hơn để xử lý một resource đặc biệt, tách bước đó thành quy trình có phê duyệt.

## Theo dõi chi phí và tài nguyên tồn đọng

Tài nguyên còn sót có thể phát sinh chi phí ngay cả khi test job đã kết thúc. Một quy trình trưởng thành nên theo dõi:

- Số lượng resource còn tồn tại sau mỗi test run.
- Số lần cleanup thất bại theo resource type.
- Thời gian từ khi test kết thúc đến khi tài nguyên được xác nhận đã xóa.
- Chi phí ước tính hoặc nhóm dịch vụ có chi phí cao.
- Số resource được giữ lại có chủ đích và ngày hết hạn.
- Tỷ lệ false positive từ inventory API.

Có thể đặt ngưỡng cảnh báo khi tài nguyên thử nghiệm tồn tại quá thời hạn. Với môi trường nhiều nhóm, báo cáo cần chứa owner và TestRun để người nhận biết ai chịu trách nhiệm. Không tự động xóa tài nguyên chỉ vì đã quá hạn nếu chưa xác minh owner, retention và tác động của việc xóa.

## Những lỗi thường gặp

**Cho rằng `terraform test` luôn dọn sạch mọi thứ.** Test framework cố gắng destroy tài nguyên thuộc test state, nhưng destroy có thể thất bại hoặc tác dụng phụ ngoài state không được quản lý. Đọc cleanup diagnostics và kiểm tra inventory.

**Dùng `-no-cleanup` trong pipeline thông thường.** Tùy chọn này cố ý giữ tài nguyên. Chỉ dùng cho điều tra và phải ghi nhận run ID, owner, ID/ARN cùng thời hạn cleanup.

**Dựa vào `terraform state list` để tìm mọi tài nguyên còn sót.** State chỉ liệt kê binding đã biết; resource ngoài state cần được tìm qua inventory của nền tảng hoặc ID từ log.

**Dùng tag chung để xóa toàn bộ tài nguyên test.** Có thể xóa nhầm tài nguyên của pipeline khác hoặc tài nguyên dùng chung. Lọc theo run ID và xác minh từng đối tượng.

**Coi resource đang deleting là orphan.** API có thể cập nhật chậm. Kiểm tra trạng thái dịch vụ và thử lại trong khoảng thời gian giới hạn.

**Bỏ qua bucket không rỗng hoặc deletion protection.** Cleanup cần xử lý object version, snapshot, retention và protection theo chính sách; không tắt bảo vệ tùy tiện.

**Chỉ kiểm tra cleanup khi test PASS.** Test FAIL vẫn có thể đã tạo một phần tài nguyên. Cleanup verification phải chạy sau mọi kết quả, kể cả khi assertion hoặc apply thất bại.

**Dùng state production để dọn tài nguyên test.** Điều này có thể ảnh hưởng tài nguyên thật. Luôn xác minh state, backend, workspace, account và region trước thao tác phá hủy.

## Checklist xác minh cleanup

| Hạng mục | Điều kiện đạt |
|---|---|
| Run identity | Mỗi lần test có mã nhận diện duy nhất |
| Expected inventory | Đã biết resource type, ID/ARN hoặc quy tắc tag/name |
| Test result | Assertion result được ghi nhận riêng với cleanup result |
| Terraform cleanup | Log xác nhận destroy đã chạy hoặc ghi rõ lý do không chạy |
| Inventory check | Truy vấn đúng account, region và TestRun sau khi test kết thúc |
| State check | Đã đối chiếu state nếu state test còn sẵn; không coi state rỗng là bằng chứng duy nhất |
| Leftover classification | Phân biệt resource active, đang xóa, retention và false positive |
| Safe deletion | Đã xác minh owner, ID/ARN, dependency và dữ liệu trước khi xóa |
| Retention | Resource được giữ lại có lý do, owner và thời hạn |
| Recheck | Inventory được truy vấn lại sau cleanup bổ sung |
| CI result | Job chỉ hoàn tất khi cleanup đạt hoặc ngoại lệ đã được phê duyệt |
| Audit/cost | Có log, thời gian cleanup và số resource còn tồn tại |

## Kết luận

Kiểm tra cleanup cần xác minh cả kết quả test lẫn trạng thái tài nguyên sau khi test kết thúc. Terraform test cố gắng hủy các resource được tạo bởi run có apply, nhưng cleanup có thể thất bại và `-no-cleanup` cố ý giữ lại tài nguyên. Hãy gắn mã duy nhất cho từng lần chạy, lập inventory kỳ vọng, đọc cleanup diagnostics, đối chiếu state với inventory cloud và phân loại resource còn lại trước khi xóa. Dọn theo đúng state hoặc ID/ARN đã xác minh, tôn trọng dependency và retention, rồi truy vấn lại để xác nhận. Khi cleanup verification được tích hợp vào CI/CD, nhóm có thể phát hiện tài nguyên kiểm thử còn sót, kiểm soát chi phí và tránh xóa nhầm hạ tầng dùng chung hoặc production.
