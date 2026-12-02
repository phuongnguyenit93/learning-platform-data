# Mô phỏng provider và giới hạn của môi trường giả lập

Kiểm thử Infrastructure as Code (IaC) cần xác nhận cấu hình tạo ra kế hoạch đúng, các module kết nối với nhau đúng cách và những quy tắc quan trọng được giữ vững. Tuy nhiên, nhiều kiểm thử không cần gọi API cloud thật. Mô phỏng provider hoặc dùng môi trường giả lập giúp kiểm tra logic nhanh, lặp lại và ít tốn kém hơn.

Mô phỏng cũng có giới hạn. Một provider giả lập có thể tạo ra ID và thuộc tính mẫu, nhưng không chứng minh rằng provider thật gọi API đúng, danh tính có đủ quyền, dịch vụ cloud chấp nhận cấu hình hay ứng dụng hoạt động trong môi trường thực. Vì vậy, cần hiểu rõ mục tiêu của từng lớp kiểm thử và kết hợp mock với kiểm thử tích hợp trên môi trường cô lập.

## 1. Vì sao cần mô phỏng khi kiểm thử IaC?

Một lần triển khai hạ tầng thực có thể tạo chi phí, tiêu thụ quota, thay đổi mạng, cấp quyền hoặc tạo tài nguyên khó dọn dẹp. Nếu mọi thay đổi nhỏ đều phải gọi cloud, vòng lặp phát triển sẽ chậm và khó tái lập. Môi trường giả lập cho phép kiểm tra một phần hành vi mà không cần tạo tài nguyên thật.

Mô phỏng hữu ích khi cần:

- Kiểm tra module có truyền đúng biến và thuộc tính vào resource hay không.
- Kiểm tra điều kiện, vòng lặp, tên tài nguyên, nhãn và cấu trúc đầu vào.
- Kiểm tra output và quan hệ dữ liệu giữa các module.
- Tạo các trường hợp thành công, lỗi hoặc giá trị biên có thể lặp lại.
- Kiểm tra logic mà không cần credential truy cập cloud.
- Chạy kiểm thử nhanh trong pull request với chi phí thấp.

Mô phỏng không phải bản thay thế cho mọi kiểm thử. Nó phù hợp để xác nhận logic và hợp đồng đã biết; những hành vi phụ thuộc provider thật, API, mạng và dịch vụ cần được kiểm tra ở lớp khác.

## 2. Provider mock là gì?

Trong Terraform, provider là thành phần kết nối Terraform Core với API của một nền tảng hoặc dịch vụ. Provider thật xác thực, đọc tài nguyên, chuyển đổi thuộc tính và gọi API để tạo, cập nhật hoặc xóa tài nguyên.

**Mock provider** thay provider thật bằng một phiên bản giả lập trong lúc chạy kiểm thử. Mock provider cung cấp dữ liệu giả cho các thuộc tính được tính toán và mô phỏng phản hồi của resource hoặc data source. Nhờ đó, Terraform có thể đánh giá cấu hình và chạy các assertion mà không cần thực hiện thao tác tương ứng trên cloud thật.

Terraform hỗ trợ mock provider trong native test framework từ phiên bản 1.7. Các test thường được viết trong tệp `.tftest.hcl` hoặc `.tftest.json` và chạy bằng `terraform test`.

Mock provider có thể giúp kiểm tra:

- Giá trị đầu vào được truyền đến resource có đúng không.
- Các thuộc tính cấu hình có phản ánh lựa chọn của người gọi không.
- Điều kiện và biểu thức trong module có tạo ra kết quả dự kiến không.
- Output có công bố đúng dữ liệu mà caller cần không.
- Cấu hình có thể được lập kế hoạch với các phản hồi giả định hay không.

Mock provider không thực thi logic của provider thật. Nó không chứng minh API cloud chấp nhận yêu cầu, credential hợp lệ hoặc tài nguyên thực tế có thể được tạo.

Mock provider vẫn dựa vào schema của provider mà cấu hình sử dụng. Vì vậy, dự án thường cần chạy `terraform init` để cài đặt provider plugin trước khi test; lần khởi tạo đầu tiên có thể cần kết nối đến registry hoặc dùng cache/provider mirror đã chuẩn bị. Điểm mock loại bỏ là việc gọi API cloud trong test, không phải mọi yêu cầu cài đặt dependency của Terraform.

## 3. Ví dụ dùng mock provider trong Terraform test

Giả sử module tạo một S3 bucket và công bố tên bucket. Cấu hình đơn giản có thể là:

```hcl
variable "bucket_name" {
  description = "Tên bucket lưu artifact"
  type        = string
  nullable    = false
}

resource "aws_s3_bucket" "artifacts" {
  bucket = var.bucket_name

  tags = {
    ManagedBy = "Terraform"
    Purpose   = "artifact-storage"
  }
}

output "bucket_name" {
  value = aws_s3_bucket.artifacts.bucket
}
```

Test file `bucket.tftest.hcl` có thể dùng mock provider để kiểm tra tên được truyền đúng:

```hcl
mock_provider "aws" {}

run "uses_requested_bucket_name" {
  command = plan

  variables {
    bucket_name = "iac-test-artifacts-example"
  }

  assert {
    condition     = aws_s3_bucket.artifacts.bucket == "iac-test-artifacts-example"
    error_message = "Module phải dùng đúng bucket_name do caller cung cấp."
  }
}
```

Chạy kiểm thử trong thư mục cấu hình:

```bash
terraform init
terraform test
```

Trong test này, Terraform sử dụng mock provider `aws`. Assertion kiểm tra thuộc tính cấu hình của resource trong lần chạy plan. Test không tạo bucket thật và không xác minh quyền IAM, chính sách bucket hay khả năng truy cập S3.

Ví dụ minh họa kiểm tra hợp đồng module. Trong dự án thực tế, cần bổ sung test cho tên không hợp lệ, nhãn bắt buộc, encryption settings, versioning và các quy tắc khác của module.

## 4. Dữ liệu giả lập và override

Mock provider có thể tạo giá trị giả cho các thuộc tính mà provider thật thường trả về sau khi tạo hoặc đọc resource. Tuy nhiên, giá trị tự sinh có thể không phù hợp với mọi assertion hoặc kịch bản. Khi cần một phản hồi cụ thể, Terraform test hỗ trợ các cơ chế override resource và data source.

Ví dụ về mục tiêu kiểm thử:

- Data source trả về một AMI đã được phê duyệt.
- Resource trả về ID có định dạng cố định để module khác tham chiếu.
- Một data source trả về danh sách subnet cụ thể để kiểm tra lựa chọn vùng.
- Một resource có thuộc tính computed cần giá trị dự đoán để assertion ổn định.

Override nên mô phỏng phản hồi hợp lý theo schema và định dạng thực tế. Nếu mock trả một ID không hợp lệ, tên vùng không tồn tại hoặc thuộc tính không thể xuất hiện trong API thật, test có thể thành công nhưng ít giá trị.

Khi viết test, cần tách rõ giá trị do cấu hình đặt và giá trị do provider trả về. Kiểm tra biến đầu vào thường không cần override; kiểm tra logic phụ thuộc kết quả API có thể cần dữ liệu giả được kiểm soát.

## 5. Các dạng môi trường giả lập

Không phải mọi hình thức mô phỏng đều giống nhau. Một số loại thường gặp:

| Cách tiếp cận | Mô phỏng điều gì? | Phù hợp để kiểm tra | Giới hạn chính |
|---|---|---|---|
| Mock provider trong Terraform test | Phản hồi provider ở cấp Terraform | Cấu hình resource, module, output và logic plan | Không kiểm tra provider thật hoặc API cloud |
| Override data/resource | Giá trị trả về cụ thể của resource hoặc data source | Kịch bản biên và dữ liệu xác định | Có thể quá xa thực tế nếu fixture sai |
| HTTP stub/mock server | Phản hồi API theo request được định nghĩa | Client, tích hợp HTTP và xử lý lỗi | Không mô phỏng toàn bộ semantics của dịch vụ |
| Cloud emulator | Một phần API và dịch vụ cloud | Tích hợp giữa nhiều thành phần trong môi trường cục bộ | Không bảo đảm tương thích hoàn toàn với cloud thật |
| Sandbox cloud | Tài nguyên thật trong account/project cô lập | Provider, IAM, API, quota, networking và hành vi dịch vụ | Có chi phí, cần quyền và dọn dẹp |

Ví dụ cloud emulator có thể cung cấp API tương tự một số dịch vụ object storage, queue hoặc database. Emulator phù hợp để kiểm tra luồng tích hợp và phát triển cục bộ, nhưng mức hỗ trợ thường chỉ bao phủ một tập con của dịch vụ thật. Cần kiểm tra tính năng cụ thể trước khi dựa vào emulator.

Sandbox cloud sử dụng dịch vụ thật trong account hoặc project riêng. Đây là môi trường có độ tin cậy cao hơn cho kiểm thử tích hợp, nhưng không nên dùng account production hoặc dữ liệu người dùng thật.

## 6. Mock, emulator và sandbox khác nhau thế nào?

Ba cách tiếp cận có mức độ thực tế và chi phí khác nhau:

1. **Mock** thay thế provider hoặc phản hồi bằng dữ liệu được điều khiển. Nó nhanh, ổn định và thích hợp cho kiểm tra logic có phạm vi hẹp.
2. **Emulator** triển khai một phần giao diện hoặc hành vi dịch vụ để nhiều thành phần có thể tương tác. Nó kiểm tra được nhiều luồng hơn mock đơn lẻ, nhưng chỉ tương thích với tập tính năng đã mô phỏng.
3. **Sandbox thật** gọi provider và API của nền tảng thật trong một phạm vi cô lập. Nó kiểm tra được xác thực, quyền, API và các hành vi dịch vụ thật, nhưng chậm hơn và có thể phát sinh chi phí.

Không có một mức mô phỏng nào phù hợp cho mọi câu hỏi. Nếu muốn kiểm tra module có truyền đúng `subnet_id`, mock có thể đủ. Nếu muốn xác minh provider có tạo subnet và gắn route đúng trên cloud, cần sandbox thật.

## 7. Những gì mock provider không thể chứng minh

Mock provider không thay thế được các kiểm tra sau:

### Tính đúng đắn của provider thật

Mock không gọi mã triển khai API của provider thật. Nó không phát hiện lỗi chuyển đổi thuộc tính, lỗi request, lỗi retry, lỗi polling thao tác bất đồng bộ hoặc lỗi tương thích giữa phiên bản provider và API.

### Xác thực và phân quyền

Mock không xác minh access key, workload identity, role, policy, token expiry hoặc quyền trên account/subscription. Một test chạy xanh không chứng minh pipeline production có quyền cần thiết hay quyền đã được giới hạn đúng.

### Ràng buộc và trạng thái của dịch vụ

Mock không xác nhận quota, giới hạn tên, vùng hỗ trợ, giới hạn kích thước, trạng thái phụ thuộc hoặc chính sách của dịch vụ cloud. Các ràng buộc này có thể chỉ được phát hiện khi API thật nhận yêu cầu.

### Mạng và tích hợp thật

Mock không kiểm tra DNS, route, firewall, TLS, endpoint riêng, kết nối giữa các dịch vụ hoặc khả năng truy cập từ môi trường chạy thực tế.

### Hành vi bất đồng bộ và nhất quán

Mock thường trả phản hồi được xác định trước. Nó không tái hiện đầy đủ thời gian provisioning, eventual consistency, throttling, retry, timeout và lỗi gián đoạn của hệ thống phân tán.

### Vận hành và bảo mật runtime

Mock không chứng minh ứng dụng hoạt động, backup có thể restore, log được gửi đúng nơi, cảnh báo được kích hoạt hoặc tài nguyên chống chịu được tải và lỗi.

## 8. Rủi ro khi tin quá mức vào môi trường giả lập

Môi trường giả lập có thể tạo cảm giác an toàn giả nếu nhóm không hiểu phạm vi của nó.

- **Fixture quá lý tưởng:** mock luôn trả dữ liệu hợp lệ, trong khi API thật có thể trả null, thiếu trường hoặc lỗi tạm thời.
- **Schema không thực tế:** dữ liệu giả khác định dạng thật khiến test không phát hiện lỗi xử lý.
- **Thiếu lỗi và trường hợp biên:** test chỉ kiểm tra happy path, không thử access denied, not found, throttling hoặc timeout.
- **Mô phỏng không đầy đủ:** emulator hỗ trợ một số API nhưng thiếu tính năng hoặc hành vi quan trọng của dịch vụ thật.
- **Khác biệt phiên bản:** mock và provider thật có thể không đồng bộ với schema hoặc API đang triển khai.
- **Không kiểm tra dọn dẹp:** test giả lập không phát hiện resource thật bị bỏ sót sau destroy hoặc lỗi teardown.
- **Bỏ qua bảo mật:** môi trường test có thể dùng quyền quá rộng hoặc dữ liệu không được bảo vệ vì cho rằng chỉ là thử nghiệm.

Để giảm các rủi ro này, hãy ghi rõ test đang xác minh điều gì, tạo fixture có nguồn gốc và định dạng hợp lý, bổ sung trường hợp lỗi và duy trì một số kiểm thử tích hợp với nền tảng thật.

## 9. Thiết kế test case cho mock có giá trị

Mock chỉ hữu ích khi dữ liệu và assertion phản ánh một yêu cầu cụ thể. Một bộ test nên bao gồm:

- **Happy path:** đầu vào hợp lệ tạo cấu hình và output như mong đợi.
- **Validation failure:** thiếu giá trị bắt buộc, sai kiểu hoặc vượt miền giá trị.
- **Boundary cases:** số lượng tối thiểu/tối đa, danh sách rỗng, chuỗi có khoảng trắng hoặc trường optional.
- **Provider response variants:** ID, endpoint hoặc danh sách data source khác nhau.
- **Failure scenarios:** tài nguyên không tìm thấy, quyền bị từ chối hoặc dữ liệu trả về không đầy đủ, trong phạm vi cơ chế test có thể mô phỏng.
- **Module composition:** output module A được truyền đúng sang input module B.
- **Policy conditions:** cấu hình vi phạm và cấu hình hợp lệ đều được kiểm tra.

Không nên viết assertion chỉ xác nhận resource tồn tại trong cấu hình. Hãy kiểm tra các thuộc tính quan trọng đối với yêu cầu: vùng, encryption, tags, ingress rules, backup settings, identity scope hoặc output contract.

Đối với mỗi policy quan trọng, cần có ít nhất một test chứng minh cấu hình đạt chuẩn và một test chứng minh cấu hình vi phạm bị phát hiện. Điều này giúp tránh trường hợp policy luôn trả kết quả pass do lỗi logic.

## 10. Kết hợp mock với kiểm thử nhiều lớp

Một quy trình kiểm thử IaC có thể tổ chức theo các lớp sau:

| Lớp kiểm thử | Công cụ hoặc cách chạy | Mục tiêu |
|---|---|---|
| Kiểm tra tĩnh | `terraform fmt -check`, `terraform validate` | Phát hiện lỗi định dạng, cú pháp và kiểu cấu hình |
| Unit/module test | `terraform test` với mock provider | Kiểm tra logic, input/output và điều kiện module |
| Policy test | Policy as Code với plan fixture | Xác minh quy tắc bảo mật và tuân thủ |
| Integration test | Provider thật trong sandbox hoặc emulator phù hợp | Kiểm tra tương tác giữa module, provider và API |
| Acceptance test | Tạo tài nguyên thật rồi xác minh bằng API hoặc CLI | Kiểm tra kết quả triển khai và hành vi dịch vụ |
| Operational test | Smoke test, monitoring, restore hoặc failover exercise | Kiểm tra khả năng vận hành và phục hồi |

Không phải mọi thay đổi đều cần chạy toàn bộ các lớp. Một thay đổi mô tả hoặc validation có thể chỉ cần static và unit test. Một thay đổi IAM, network, database hoặc provider version thường cần thêm integration test trong sandbox và review sâu hơn.

## 11. Dùng sandbox an toàn

Khi cần kiểm tra với provider và API thật, hãy tạo một sandbox có ranh giới rõ ràng:

1. Dùng account, subscription hoặc project riêng cho test.
2. Cấp danh tính riêng với quyền tối thiểu cần thiết.
3. Không dùng dữ liệu production hoặc secret production.
4. Đặt budget, quota và giới hạn tài nguyên.
5. Dùng tên và tag để nhận diện tài nguyên kiểm thử.
6. Tạo tài nguyên có TTL hoặc lịch dọn dẹp.
7. Kiểm tra plan trước apply và giới hạn phạm vi thay đổi.
8. Xác minh kết quả bằng API thật.
9. Chạy destroy hoặc cleanup và kiểm tra tài nguyên còn sót.
10. Lưu log và kết quả mà không ghi bí mật.

Sandbox vẫn có thể gây chi phí hoặc tác động nếu cấu hình sai. Cần bảo vệ nó như một môi trường thật, nhưng với phạm vi và dữ liệu phù hợp cho thử nghiệm.

## 12. Ví dụ quy trình từ mock đến sandbox

Một nhóm thay đổi module mạng để thêm subnet riêng. Nhóm có thể kiểm thử theo thứ tự:

1. Chạy `terraform fmt -check` và `terraform validate` để kiểm tra cú pháp và cấu trúc.
2. Dùng mock provider để xác nhận module nhận CIDR, zone và tags đúng; kiểm tra output subnet ID được nối sang module ứng dụng.
3. Chạy policy test để xác nhận subnet production không bị gán public IP ngoài ý muốn và có tags bắt buộc.
4. Triển khai module trong sandbox cloud với provider thật, xác minh subnet, route table và network ACL qua API.
5. Chạy kiểm tra kết nối từ workload thử nghiệm và xác minh không có đường truy cập ngoài chính sách.
6. Dọn tài nguyên sandbox và xác nhận không còn resource hoặc state lock.
7. Lưu test report, plan summary, commit và phiên bản provider làm bằng chứng.

Mock test giúp phát hiện lỗi giao diện trước khi dùng cloud. Sandbox xác minh những điều mock không thể biết: API thực, quyền, network và hành vi dịch vụ. Nếu test sandbox thất bại, nhóm có thể dùng log và audit event để xác định lỗi nằm ở cấu hình, provider, IAM hay nền tảng.

## 13. Quản lý dữ liệu test và tính lặp lại

Test tốt cần có kết quả có thể lặp lại. Đối với mock:

- Dùng fixture xác định thay vì phụ thuộc giá trị ngẫu nhiên khi assertion cần so sánh chính xác.
- Ghi rõ phiên bản Terraform và provider hỗ trợ test.
- Giữ test cùng repository với module để thay đổi giao diện được kiểm tra trong pull request.
- Không đưa credential thật vào test fixture.
- Tạo dữ liệu đại diện cho phản hồi thật và cập nhật khi schema provider thay đổi.
- Kiểm tra test thực sự dùng mock provider, tránh vô tình gọi provider thật do thiếu khai báo.

Đối với sandbox:

- Ghi lại account/project, region, commit và toolchain.
- Cấp credential tạm thời và thu hồi sau test.
- Đặt timeout, budget và giới hạn tài nguyên.
- Dọn tài nguyên trong bước teardown kể cả khi test thất bại.
- Lưu kết quả và log đã lọc dữ liệu nhạy cảm.

Không nên lưu state, plan hoặc output có bí mật vào artifact công khai. Tệp plan và state có thể chứa thông tin nhạy cảm ngay cả khi test chỉ dùng dữ liệu thử nghiệm.

## 14. Khi nào nên dùng mock, emulator hay sandbox?

| Câu hỏi cần trả lời | Lựa chọn phù hợp ban đầu |
|---|---|
| Module có truyền đúng input và tạo output đúng không? | Mock provider |
| Điều kiện và validation có hoạt động không? | Mock provider và `terraform test` |
| Logic có xử lý nhiều phản hồi data source không? | Mock/override dữ liệu |
| Nhiều thành phần có giao tiếp qua API tương tự nhau không? | Emulator hoặc mock server |
| Provider thật có gọi API và tạo tài nguyên đúng không? | Sandbox cloud |
| Role có đủ quyền và không quá rộng không? | Sandbox cùng IAM/policy review |
| Dịch vụ có hoạt động khi provisioning chậm hoặc bị throttling không? | Sandbox và kiểm thử lỗi có kiểm soát |
| Backup, networking và runtime có đáp ứng yêu cầu không? | Integration/acceptance/operational test trên môi trường phù hợp |

Nếu chưa rõ câu hỏi kiểm thử là gì, hãy mô tả điều cần chứng minh trước rồi chọn môi trường. Chọn mock chỉ vì nó nhanh có thể để lại rủi ro chưa được kiểm tra; chọn sandbox cho mọi thay đổi lại làm tăng chi phí và thời gian không cần thiết.

## 15. Những điểm cần ghi nhớ

- Mock provider thay provider thật bằng phản hồi giả trong phạm vi kiểm thử Terraform.
- Terraform hỗ trợ mock provider trong native test framework từ phiên bản 1.7.
- Mock phù hợp để kiểm tra logic module, input/output, biểu thức, tags và các trường hợp dữ liệu xác định.
- Override giúp tạo phản hồi cụ thể, nhưng fixture cần phản ánh schema và định dạng thực tế.
- Mock không kiểm tra provider thật, API, IAM, quota, network, eventual consistency hoặc runtime.
- Emulator mô phỏng một phần dịch vụ; không bảo đảm tương thích đầy đủ với cloud thật.
- Sandbox kiểm tra provider và API thật trong phạm vi cô lập, nhưng cần quản lý quyền, chi phí và cleanup.
- Kết hợp static test, mock test, policy test, integration test và operational test theo mức rủi ro.
- Ghi rõ phạm vi kiểm thử để tránh diễn giải kết quả pass vượt quá những gì test đã chứng minh.

Mô phỏng provider giúp kiểm thử IaC nhanh và có tính lặp lại, đặc biệt với logic module và hợp đồng cấu hình. Giá trị của nó nằm ở việc kiểm tra đúng phạm vi đã chọn. Để xác nhận hạ tầng hoạt động trong thực tế, nhóm vẫn cần kiểm thử với provider thật, API thật và môi trường cô lập, sau đó xác minh hành vi và dọn dẹp tài nguyên.
