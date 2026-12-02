# Chọn bằng chứng kiểm thử phù hợp thay vì chỉ dựa vào mã thoát thành công

Một lệnh kiểm thử kết thúc với mã thoát `0` chỉ cho biết tiến trình đó báo thành công theo cách nó được thiết kế. Điều đó chưa chứng minh hạ tầng đã đạt trạng thái mong muốn, policy đã được tuân thủ hay ứng dụng có thể phục vụ người dùng. Một script có thể trả về `0` dù không thực hiện assertion nào; một pipeline có thể bỏ qua lỗi của lệnh trước; một lệnh apply có thể hoàn tất trong khi health check của dịch vụ vẫn thất bại.

Vì vậy, khi kiểm thử Infrastructure as Code (IaC), cần chọn **bằng chứng trực tiếp cho từng yêu cầu**. Bằng chứng có thể là kết quả assertion, plan đã lưu, báo cáo policy, trạng thái tài nguyên từ API, kết quả kiểm tra kết nối hoặc chỉ số hành vi sau triển khai. Mã thoát vẫn hữu ích để điều khiển pipeline, nhưng phải được kết hợp với nội dung kết quả và tiêu chí chấp nhận rõ ràng.

Trong module **DEVOPS_IAC_FUNDAMENTALS**, IaC mô tả trạng thái hạ tầng mong muốn và quản lý phụ thuộc, state cùng sai lệch cấu hình. Bằng chứng kiểm thử giúp xác nhận từng lớp từ cấu hình đến tài nguyên thực tế, đồng thời tạo dấu vết để reviewer quyết định có thể tiếp tục triển khai hay cần điều tra thêm.

## Mã thoát cho biết điều gì?

Mã thoát (exit code hoặc exit status) là giá trị tiến trình trả về cho tiến trình gọi để biểu thị kết quả thực thi. Theo quy ước phổ biến trên Unix-like shell, `0` biểu thị thành công và giá trị khác `0` biểu thị một dạng thất bại hoặc trạng thái đặc biệt. Tuy nhiên, ý nghĩa cụ thể do từng chương trình quy định.

Ví dụ:

```bash
terraform validate
echo $?
```

Nếu `terraform validate` trả về `0`, Terraform đã xác nhận cấu hình hợp lệ theo các kiểm tra mà lệnh validate thực hiện. Kết quả đó không chứng minh API cloud có thể cấp phát tài nguyên, tài khoản có đủ quota, route hoạt động hay ứng dụng kết nối được database.

Một số lệnh còn dùng mã thoát để biểu thị trạng thái không phải lỗi. Ví dụ, `terraform plan -detailed-exitcode` có quy ước:

| Exit code | Ý nghĩa |
| ---: | --- |
| `0` | Plan thành công và không có thay đổi cần áp dụng |
| `1` | Có lỗi khi tạo plan |
| `2` | Plan thành công và có thay đổi được đề xuất |

Do đó, pipeline phải hiểu mã thoát theo hợp đồng của lệnh. Nếu coi mọi giá trị khác `0` là lỗi, pipeline có thể báo fail khi plan hợp lệ có thay đổi. Nếu coi mọi mã thoát khác `1` là pass mà không kiểm tra plan, pipeline có thể cho phép thay đổi chưa được review.

## Vì sao mã thoát thành công chưa đủ?

Có nhiều lý do khiến mã thoát không phản ánh đầy đủ chất lượng của hạ tầng:

- **Lệnh chỉ xác nhận một lớp:** `terraform validate` kiểm tra cấu hình, không kiểm tra hành vi cloud.
- **Không có assertion:** test chạy xong nhưng không so sánh kết quả thực tế với điều kiện mong muốn.
- **Lỗi bị che khuất:** script bỏ qua mã thoát của lệnh con, dùng `|| true`, `continue-on-error` hoặc xử lý exception nhưng vẫn trả về `0`.
- **Pipeline chỉ lấy mã thoát của lệnh cuối:** trong pipeline shell, lệnh trước có thể thất bại nhưng lệnh cuối thành công.
- **Kiểm tra sai đối tượng:** test đọc nhầm workspace, account, region, endpoint hoặc tài nguyên cũ.
- **Kết quả cũ:** pipeline dùng report hoặc artifact từ commit/lần chạy trước.
- **Phạm vi kiểm tra hẹp:** tài nguyên được tạo thành công nhưng DNS, IAM, network hoặc ứng dụng chưa sẵn sàng.
- **Test không chạy thực sự:** một bước bị skip nhưng pipeline vẫn đánh dấu thành công theo cấu hình cho phép bỏ qua.

Ví dụ script có thể che lỗi:

```bash
#!/usr/bin/env bash

terraform apply -auto-approve
echo "Apply step finished"
```

Nếu không bật xử lý lỗi và lệnh `echo` chạy thành công, mã thoát cuối cùng của script có thể là `0` dù `terraform apply` thất bại. Một cách an toàn hơn là:

```bash
#!/usr/bin/env bash
set -euo pipefail

terraform apply -auto-approve
echo "Terraform apply completed"
```

`set -e` làm script dừng khi một số lệnh đơn lẻ thất bại; `pipefail` giúp pipeline trả lỗi khi một lệnh trong pipeline thất bại; `-u` phát hiện biến chưa được khai báo. Đây là lớp bảo vệ hữu ích, nhưng không thay thế assertion và kiểm tra hành vi. Bash có các ngữ cảnh đặc biệt đối với `set -e` như điều kiện `if`, `&&`, `||` và command substitution; script phức tạp vẫn cần kiểm tra mã thoát tường minh.

## Bằng chứng kiểm thử là gì?

**Bằng chứng kiểm thử (test evidence)** là dữ liệu có thể kiểm tra được, cho thấy một yêu cầu hoặc tiêu chí chấp nhận đã được xác minh trong một bối cảnh cụ thể.

Ví dụ:

- Báo cáo `terraform validate` chứng minh cấu hình vượt qua kiểm tra schema/cấu trúc.
- Unit test report cho biết assertion về input, output hoặc logic module đã pass.
- Saved plan và kết quả policy cho thấy các hành động dự kiến không vi phạm quy tắc.
- API response hoặc truy vấn nền tảng xác nhận resource ID, thuộc tính và trạng thái thực tế.
- Kết quả kết nối xác nhận workload có thể truy cập database qua endpoint dự kiến.
- Smoke test xác nhận một request nghiệp vụ cơ bản hoạt động.
- Metric và log sau triển khai cho thấy lỗi, latency và availability nằm trong ngưỡng đã xác định.

Bằng chứng cần gắn với yêu cầu cụ thể. Chẳng hạn, nếu yêu cầu là “database không cho phép truy cập công khai”, một dòng log `terraform apply succeeded` không phải bằng chứng trực tiếp. Cần kiểm tra thuộc tính network/public access của database từ plan hoặc API, và khi phù hợp xác minh kết nối từ mạng không được phép bị từ chối.

## Xây dựng chuỗi từ yêu cầu đến bằng chứng

Trước khi chọn công cụ kiểm thử, hãy viết rõ điều cần chứng minh. Một chuỗi đơn giản gồm:

1. **Yêu cầu:** điều kiện mà hạ tầng hoặc ứng dụng phải đáp ứng.
2. **Tiêu chí chấp nhận:** giá trị hoặc hành vi có thể đo/quan sát để kết luận đạt.
3. **Phương pháp kiểm tra:** lệnh, assertion, truy vấn API hoặc phép thử cần thực hiện.
4. **Bằng chứng:** report, output, artifact hoặc quan sát được lưu lại.
5. **Quyết định:** pass, fail, inconclusive hoặc skipped theo quy tắc đã định.

Ví dụ:

| Yêu cầu | Tiêu chí chấp nhận | Kiểm tra | Bằng chứng |
| --- | --- | --- | --- |
| Storage phải mã hóa | Encryption được bật với key được phê duyệt | Đọc plan JSON và truy vấn thuộc tính storage sau apply | Policy report và API response đã lọc bí mật |
| Database không public | Public access bị tắt và không có đường mạng công khai trái phép | Policy check, API inspection và network test | Assertion report, thuộc tính DB và kết quả kết nối âm tính |
| Workload đọc được bucket cần thiết | Danh tính workload đọc được object kiểm thử trong bucket đích | Chạy request từ workload hoặc danh tính tương đương | Kết quả đọc object, principal và resource được xác minh |
| Workload không đọc bucket ngoài phạm vi | Request đến bucket không được phép bị từ chối | Negative access test | Mã lỗi/decision từ dịch vụ và danh tính dùng trong test |
| API phục vụ sau triển khai | Health endpoint và smoke request đạt tiêu chí | Gửi request qua DNS/Load Balancer | HTTP status, response assertion và thời điểm kiểm tra |
| Thay đổi không xóa database | Plan không chứa destroy/replacement database | Phân tích saved plan | Plan artifact và policy decision |

Tiêu chí cần đủ cụ thể để hai người khác nhau có thể đánh giá cùng một kết quả. “Database hoạt động tốt” quá mơ hồ; “kết nối TLS từ subnet ứng dụng thành công trong timeout 5 giây và truy vấn health table trả kết quả mong muốn” có thể kiểm tra được.

## Chọn bằng chứng theo từng tầng kiểm thử

### 1. Kiểm tra tĩnh: bằng chứng về cấu hình

Các lệnh như `terraform fmt -check`, `terraform validate`, TFLint và scanner cấu hình cho biết mã đáp ứng những quy tắc tĩnh nào.

Bằng chứng nên gồm:

- Tên lệnh và phiên bản công cụ.
- Repository revision hoặc commit SHA.
- Module/thư mục được kiểm tra.
- Kết quả từng rule hoặc test case, không chỉ tổng số pass.
- Các cảnh báo, ngoại lệ và lý do miễn trừ.

Ví dụ, `terraform validate` pass không chứng minh module có input hợp lệ với mọi tổ hợp. Cần có test case cho giá trị biên và đầu vào không hợp lệ để chứng minh validation hoạt động như dự kiến.

### 2. Unit/module test: bằng chứng từ assertion

Unit test cần kiểm tra kết quả cụ thể. Ví dụ với Terraform test:

```hcl
run "production_requires_flow_logs" {
  command = plan

  variables {
    environment      = "production"
    enable_flow_logs = true
  }

  assert {
    condition     = output.flow_logs_enabled == true
    error_message = "Production must enable VPC flow logs."
  }
}
```

Assertion chứng minh output trong test context có giá trị mong muốn. Nếu test dùng mock provider, bằng chứng chỉ áp dụng cho logic/configuration được mô phỏng; nó không chứng minh cloud API thật đã bật flow logs.

Test report nên chỉ ra tên `run` block, assertion, kết quả, phiên bản Terraform và việc provider nào được mock. Một con số “10 tests passed” mà không có tên test hoặc report chi tiết khó giúp reviewer biết yêu cầu nào đã được kiểm tra.

### 3. Plan/policy test: bằng chứng về thay đổi dự kiến

Saved plan là bằng chứng cho biết Terraform dự kiến làm gì với state và cấu hình tại thời điểm tạo. Có thể xuất JSON để kiểm tra hành động và thuộc tính:

```bash
terraform plan -out=tfplan
terraform show -json tfplan > tfplan.json
```

Policy engine có thể tạo báo cáo gồm:

- Quy tắc đã chạy và phiên bản policy bundle.
- Resource address bị kiểm tra.
- Giá trị hoặc hành động dẫn đến vi phạm.
- Kết quả pass/fail và ngoại lệ được chấp thuận.
- Hash hoặc định danh của plan được kiểm tra.

Plan là bằng chứng về thay đổi dự kiến, không phải bằng chứng tài nguyên sau apply thực sự có thuộc tính đó. Sau apply, cần truy vấn nền tảng hoặc kiểm tra hành vi nếu yêu cầu cần xác nhận trạng thái thực tế.

### 4. Integration test: bằng chứng từ nền tảng thật

Kiểm thử tích hợp nên xác nhận tài nguyên được tạo trong đúng account/project/region và có các thuộc tính cần thiết.

Ví dụ với AWS CLI, có thể truy vấn thuộc tính bucket encryption sau khi triển khai:

```bash
aws s3api get-bucket-encryption \
  --bucket "$BUCKET_NAME" \
  --query 'ServerSideEncryptionConfiguration.Rules[*].ApplyServerSideEncryptionByDefault.SSEAlgorithm' \
  --output text
```

Output cần được so sánh với giá trị mong muốn, chẳng hạn thuật toán mã hóa được chính sách cho phép. Chỉ việc lệnh trả về `0` không đủ nếu script không kiểm tra nội dung output. API có thể trả về cấu hình hợp lệ nhưng khác yêu cầu.

Một test tốt kiểm tra:

- Resource ID và phạm vi đích khớp với lần triển khai.
- Thuộc tính bảo mật và cấu hình quan trọng đúng giá trị.
- Quan hệ giữa các resource hoạt động, ví dụ subnet thuộc VPC mong muốn.
- Kết nối thực tế từ đúng network path và identity.
- Cleanup hoặc trạng thái cuối được xử lý theo kế hoạch.

### 5. End-to-end: bằng chứng về hành vi dịch vụ

Khi mục tiêu là ứng dụng hoạt động, hãy kiểm tra từ góc nhìn client hoặc workload. Ví dụ:

```bash
curl --fail --silent --show-error \
  --connect-timeout 3 \
  --max-time 10 \
  https://api.example.com/health
```

Lệnh trên trả mã thoát khác `0` nếu kết nối hoặc HTTP response gặp lỗi theo tùy chọn `--fail`. Nhưng nếu endpoint trả `200` với body báo ứng dụng chưa kết nối database, mã thoát vẫn có thể là `0`. Test cần kiểm tra nội dung phản hồi hoặc gọi một endpoint nghiệp vụ có assertion rõ.

Ví dụ kiểm tra body bằng Python:

```python
import json
import urllib.request

with urllib.request.urlopen("https://api.example.com/health", timeout=10) as response:
    payload = json.load(response)

assert payload["status"] == "healthy"
assert payload["dependencies"]["database"] == "ready"
```

Đây là ví dụ tối giản. Trong CI, cần xử lý TLS, xác thực, timeout, retry có giới hạn và báo lỗi đủ ngữ cảnh. Không ghi token hoặc dữ liệu nhạy cảm vào report.

### 6. Kiểm tra vận hành: bằng chứng theo thời gian

Một lần smoke test thành công không chứng minh dịch vụ ổn định trong nhiều giờ hoặc dưới tải. Với yêu cầu vận hành, bằng chứng cần lấy từ một khoảng thời gian và ngưỡng xác định:

- Availability trong cửa sổ quan sát.
- Error rate và tỷ lệ request thành công.
- Latency p95/p99 theo mục tiêu dịch vụ.
- CPU, memory, storage và network utilization.
- Số lần restart, failed health check hoặc event bất thường.
- Backup completion và kết quả restore test.
- Drift hoặc thay đổi ngoài băng được phát hiện.

Một biểu đồ không có khoảng thời gian, nguồn dữ liệu hoặc ngưỡng chấp nhận không đủ để kết luận. Report cần nêu rõ metric, cửa sổ đo, nguồn, điều kiện pass và những khoảng dữ liệu bị thiếu.

## Bằng chứng phải gắn với đúng lần chạy

Một report chỉ hữu ích nếu biết nó thuộc lần kiểm thử nào. Với IaC, nên ghi các thông tin ngữ cảnh:

| Thông tin | Vì sao cần |
| --- | --- |
| Commit SHA hoặc source revision | Xác định chính xác mã đã được kiểm tra |
| Run ID và thời điểm | Phân biệt các lần chạy và đánh giá độ mới |
| Module và working directory | Xác định phạm vi cấu hình |
| Terraform và provider versions | Giải thích khác biệt hành vi giữa phiên bản |
| Workspace/backend/state identity | Xác nhận đúng môi trường và state |
| Account/project/subscription và region | Tránh kiểm tra nhầm phạm vi đích |
| Input set hoặc biến môi trường không nhạy cảm | Tái hiện điều kiện kiểm thử |
| Test suite và phiên bản policy | Xác định quy tắc đã thực thi |
| Resource ID và operation ID | Liên kết bằng chứng với tài nguyên thật |
| Người/danh tính thực thi | Truy vết quyền và trách nhiệm |

Không đưa giá trị secret vào metadata. Nếu cần chứng minh dùng đúng secret version, chỉ ghi định danh phiên bản hoặc tham chiếu an toàn theo chính sách, không ghi giá trị bí mật.

## Phân biệt pass, fail, inconclusive và skipped

Không nên ép mọi kết quả thành hai trạng thái pass/fail. Trong vận hành thực tế, có trường hợp test không thể đưa ra kết luận.

| Trạng thái | Ý nghĩa | Cách xử lý |
| --- | --- | --- |
| PASS | Bằng chứng đáp ứng tiêu chí chấp nhận | Cho phép chuyển bước nếu các gate khác cũng đạt |
| FAIL | Bằng chứng cho thấy tiêu chí không đạt | Chặn release, điều tra và sửa nguyên nhân |
| INCONCLUSIVE | Thiếu dữ liệu hoặc kiểm tra không thể xác định kết quả | Không coi là pass; chạy lại hoặc bổ sung bằng chứng |
| SKIPPED | Test không được thực thi theo cấu hình hoặc điều kiện pipeline | Nêu lý do, owner và yêu cầu thay thế nếu test là bắt buộc |
| WAIVED | Có ngoại lệ được người có thẩm quyền chấp thuận | Ghi lý do, phạm vi, người duyệt và thời hạn hết hiệu lực |

Ví dụ, API cloud timeout trong lúc truy vấn encryption không chứng minh bucket không mã hóa; kết quả là inconclusive. Nếu test security bắt buộc, pipeline không nên chuyển sang pass chỉ vì lỗi đến từ mạng. Cần retry có giới hạn hoặc yêu cầu kiểm tra thay thế.

Một test bị skip vì không có credential cũng không phải pass. Nếu credential là điều kiện bắt buộc của pipeline, phải báo fail hoặc inconclusive theo chính sách. Chỉ dùng waiver khi có quy trình ngoại lệ rõ ràng và người có quyền phê duyệt.

## Thiết kế assertion có ý nghĩa

Assertion cần kiểm tra thuộc tính hoặc hành vi gắn trực tiếp với yêu cầu. Tránh những assertion quá yếu như:

- “Lệnh không crash”.
- “Có output không rỗng”.
- “Resource ID tồn tại”.
- “HTTP status là 200” mà không kiểm tra nội dung hoặc dependency.
- “Số test pass lớn hơn 0”.

Ví dụ, với yêu cầu subnet phải thuộc VPC production đã định, assertion cần so sánh `vpc_id` của subnet với VPC ID mong đợi, thay vì chỉ xác nhận subnet có một ID.

Với yêu cầu không public database, assertion nên kiểm tra trường public accessibility và các cấu hình mạng liên quan; với yêu cầu kết nối chỉ từ ứng dụng, cần thêm kiểm tra positive từ workload hợp lệ và negative từ nguồn không được phép.

### Kiểm tra positive và negative

Một kiểm tra positive xác nhận hành động hợp lệ được cho phép. Một kiểm tra negative xác nhận hành động không hợp lệ bị từ chối.

Ví dụ với IAM:

| Loại kiểm tra | Hành động | Kết quả mong đợi |
| --- | --- | --- |
| Positive | Workload đọc object trong bucket được cấp quyền | Thành công |
| Negative | Cùng workload đọc object trong bucket ngoài phạm vi | Bị từ chối |
| Positive | Pipeline đọc state backend của môi trường được giao | Thành công |
| Negative | Pipeline development ghi state production | Bị từ chối |

Negative test đặc biệt hữu ích cho bảo mật vì policy có thể quá rộng nhưng các luồng hợp lệ vẫn hoạt động. Bằng chứng cần ghi đúng principal, resource và action đã kiểm tra.

## Xử lý pipeline và mã thoát chính xác

Pipeline cần giữ lại cả mã thoát lẫn nội dung report. Một số thực hành:

- Bật chế độ xử lý lỗi phù hợp với shell và kiểm tra mã thoát của lệnh quan trọng.
- Với pipeline lệnh như `terraform plan | tee plan.log`, dùng `set -o pipefail` trong Bash để không chỉ nhận mã thoát của `tee`.
- Tránh `|| true` cho kiểm tra bắt buộc; nếu cần cho phép lỗi, hãy ghi rõ lỗi nào được chấp nhận và tạo trạng thái waiver.
- Không dùng `continue-on-error` cho bước security hoặc approval bắt buộc nếu không có gate thay thế.
- Lưu report có cấu trúc như JUnit XML, JSON hoặc SARIF nếu công cụ hỗ trợ.
- Xác minh report thuộc đúng run ID và commit hiện tại.
- Đặt timeout để test treo không bị hiểu nhầm là đang chạy bình thường vô thời hạn.

Ví dụ Bash bảo toàn lỗi khi vừa lưu output vừa chạy lệnh:

```bash
#!/usr/bin/env bash
set -euo pipefail

terraform plan -detailed-exitcode -out=tfplan 2>&1 | tee plan.log
```

Lệnh trên vẫn cần xử lý riêng exit code `2` của `terraform plan -detailed-exitcode`, vì `2` biểu thị plan có thay đổi chứ không phải lỗi. Có thể viết wrapper để phân biệt ba trường hợp và chỉ cho phép apply sau khi plan có thay đổi đã qua review. Không nên đổi mọi mã `2` thành pass mà không kiểm tra policy và approval.

Ví dụ logic xử lý:

```text
Chạy terraform plan -detailed-exitcode và lưu saved plan
Nếu exit code = 0:
    Xác nhận no-change; ghi bằng chứng plan
Nếu exit code = 2:
    Phân tích plan, chạy policy, yêu cầu review/approval
Nếu exit code = 1 hoặc giá trị khác:
    Đánh dấu lỗi và dừng
```

Mã thoát được xử lý đúng giúp pipeline không hiểu nhầm trạng thái. Tuy nhiên, quyết định release vẫn dựa vào plan artifact, policy report và approval phù hợp.

## Bảo vệ và lưu trữ bằng chứng

Plan, state, log, JSON report và test output có thể chứa thông tin nhạy cảm như giá trị biến, endpoint nội bộ, metadata tài nguyên hoặc secret đã bị lộ qua output. Cần áp dụng các biện pháp:

- Lưu artifact trong hệ thống có xác thực và phân quyền theo vai trò.
- Mã hóa khi truyền và khi lưu nếu hệ thống yêu cầu.
- Che hoặc loại bỏ token, password, private key và dữ liệu cá nhân.
- Không đưa `.tfstate`, saved plan hoặc JSON plan lên repository công khai.
- Giới hạn thời gian lưu theo nhu cầu kiểm toán và chính sách dữ liệu.
- Bảo đảm artifact có thể liên kết với run ID, commit và approval.
- Ghi nhận ai tải, xem hoặc phê duyệt artifact khi yêu cầu kiểm toán cần điều đó.
- Không chỉnh sửa report sau khi test để biến fail thành pass; nếu cần tạo bản tổng hợp, giữ liên kết tới kết quả gốc.

Nếu cần chứng minh artifact không bị thay đổi, có thể lưu checksum hoặc digest cùng metadata của lần chạy. Checksum hỗ trợ phát hiện nội dung thay đổi; nó không tự chứng minh nguồn tạo artifact đáng tin cậy. Cần kết hợp danh tính runner, provenance và quyền truy cập.

## Ma trận lựa chọn bằng chứng

| Mục tiêu cần chứng minh | Bằng chứng chính | Bằng chứng bổ sung | Không đủ nếu chỉ có |
| --- | --- | --- | --- |
| Cấu hình hợp lệ | Validate/lint report | Phiên bản tool/provider, commit | Pipeline exit code tổng |
| Không có thay đổi phá hủy ngoài ý muốn | Saved plan và policy report | Review của owner, plan JSON | `terraform validate` pass |
| Tài nguyên được tạo đúng | API inspection và thuộc tính thực tế | State show, resource ID | `terraform apply` exit 0 |
| Quyền được giới hạn | Positive/negative access test | Policy diff, principal/resource/action | IAM policy tạo thành công |
| Dịch vụ sẵn sàng | Health/smoke test và assertion response | Metric, log, trace | HTTP 200 đơn lẻ hoặc process running |
| Dịch vụ ổn định | Metric trong cửa sổ thời gian và ngưỡng SLO | Synthetic test, incident/log review | Một lần smoke test pass |
| Không có drift quan trọng | Plan/drift report theo lịch | API inspection, owner confirmation | State không thay đổi |
| Có thể phục hồi | Restore test và thời gian đo được | Backup job report, runbook | Backup job báo success |

Hãy chọn bằng chứng trực tiếp nhất có thể. Bằng chứng bổ sung giúp tăng độ tin cậy, nhưng không nên gom thật nhiều report không liên quan rồi kết luận hệ thống an toàn.

## Tổ chức evidence gate trong CI/CD

Một pipeline có thể yêu cầu các loại bằng chứng khác nhau trước khi cho phép bước tiếp theo:

```mermaid
flowchart TD
    A[Pull request và commit SHA] --> B[Static checks]
    B --> C[Unit/module test report]
    C --> D[Saved plan]
    D --> E[Policy report]
    E --> F{Bằng chứng đủ và đạt?}
    F -- Không --> G[Fail hoặc inconclusive; chặn bước tiếp]
    F -- Có --> H[Review và approval]
    H --> I[Apply đúng saved plan]
    I --> J[API/resource verification]
    J --> K[Integration và smoke test]
    K --> L{Hành vi đạt tiêu chí?}
    L -- Không --> M[Điều tra, rollback hoặc phục hồi]
    L -- Có --> N[Theo dõi metric và drift]
    N --> O[Lưu evidence bundle và đóng release]
```

Evidence bundle có thể chứa:

1. Metadata run: commit, run ID, tool versions, environment và state identity.
2. Static/lint/security reports.
3. Unit/module test reports.
4. Saved plan và policy result.
5. Approval record gắn với plan digest.
6. Apply result và resource identifiers.
7. API inspection, integration test và smoke test reports.
8. Monitoring snapshot hoặc link tới dashboard trong cửa sổ quan sát.
9. Cleanup/rollback result nếu có.

Không phải mọi pipeline cần lưu tất cả artifact vô thời hạn. Chọn thời gian lưu theo rủi ro, yêu cầu kiểm toán và chính sách dữ liệu. Điều quan trọng là người review có thể truy ngược từ quyết định release đến bằng chứng gốc.

## Ví dụ: xác minh database sau Terraform apply

Giả sử Terraform tạo database production với các yêu cầu: không public, bật mã hóa, chỉ workload trong subnet ứng dụng được kết nối và health check phải thành công.

Chỉ có `terraform apply` trả mã `0` chưa đủ. Có thể chia bằng chứng thành:

| Yêu cầu | Kiểm tra | Bằng chứng |
| --- | --- | --- |
| Không public | Đọc thuộc tính public accessibility từ API | API response và assertion `false` |
| Bật mã hóa | Kiểm tra storage encryption và key reference | API response đã lọc dữ liệu nhạy cảm và policy result |
| Chỉ subnet ứng dụng kết nối | Kiểm tra security group/network path và thử kết nối từ workload | Policy inspection, positive connection test |
| Mạng ngoài không kết nối được | Thử kết nối từ nguồn ngoài phạm vi | Negative test với kết quả bị từ chối |
| Database sẵn sàng | Poll trạng thái và thực hiện health query | Operation/resource status, query result và thời điểm |
| Ứng dụng sử dụng được database | Gọi API nghiệp vụ có đọc dữ liệu kiểm thử | Response assertion và log correlation ID |

Nếu API inspection pass nhưng kết nối từ workload fail, không thể kết luận toàn bộ yêu cầu đạt. Kết quả là fail hoặc inconclusive tùy nguyên nhân; cần điều tra DNS, route, firewall, IAM, secret và readiness. Bằng chứng phải cho biết lớp nào đã đạt và lớp nào chưa đạt.

## Checklist đánh giá bằng chứng trước release

- [ ] Mỗi yêu cầu quan trọng có tiêu chí chấp nhận cụ thể.
- [ ] Mỗi tiêu chí có một phép kiểm tra và bằng chứng tương ứng.
- [ ] Test thực sự chạy; không bị skip hoặc lỗi bị che khuất.
- [ ] Mã thoát được diễn giải theo đúng hợp đồng của từng lệnh.
- [ ] Assertion kiểm tra giá trị/hành vi, không chỉ kiểm tra tiến trình kết thúc.
- [ ] Bằng chứng thuộc đúng commit, run ID, environment, workspace và state.
- [ ] Plan được review là đúng saved plan được apply.
- [ ] Có kiểm tra tài nguyên thật khi yêu cầu liên quan đến API hoặc trạng thái cloud.
- [ ] Có kiểm tra hành vi/negative test cho các yêu cầu bảo mật phù hợp.
- [ ] Kết quả inconclusive hoặc skipped không bị coi là pass.
- [ ] Artifact và report được bảo vệ, không làm lộ secret.
- [ ] Có người chịu trách nhiệm cho ngoại lệ và rủi ro còn lại.

## Những sai lầm thường gặp

- **Đồng nhất exit code `0` với hệ thống đúng.** Exit code chỉ phản ánh kết quả theo hợp đồng của tiến trình.
- **Không có assertion cụ thể.** Test có thể pass dù không kiểm tra điều kiện cần chứng minh.
- **Chỉ lưu summary.** Một dòng “all checks passed” không cho biết test nào đã chạy và yêu cầu nào được xác minh.
- **Bỏ qua lỗi trong script hoặc pipeline.** `|| true`, `continue-on-error` hoặc thiếu `pipefail` có thể che thất bại.
- **Dùng bằng chứng cũ.** Report từ commit hoặc run khác không chứng minh mã hiện tại đã được kiểm tra.
- **Nhầm plan với trạng thái thực tế.** Plan mô tả thay đổi dự kiến; API inspection và behavior test xác nhận kết quả sau apply.
- **Coi inconclusive là pass.** Thiếu dữ liệu không phải bằng chứng đạt yêu cầu.
- **Chỉ kiểm tra positive path.** Quyền quá rộng có thể không lộ ra nếu không có negative test.
- **Lưu artifact không an toàn.** Plan, state và report có thể chứa thông tin nhạy cảm.
- **Không kiểm tra nguồn và tính toàn vẹn của report.** Artifact có thể bị thay thế hoặc gắn nhầm lần chạy.

## Bài tập tự kiểm tra

Một pipeline IaC báo xanh với exit code `0`. Log cho thấy `terraform apply` hoàn tất, nhưng bước kiểm tra kết nối database đã bị skip do thiếu credential. Reviewer cần quyết định có cho phép release không.

Hãy trả lời:

1. Exit code `0` chứng minh điều gì và không chứng minh điều gì?
2. Trạng thái của kiểm tra kết nối là pass, fail, inconclusive hay skipped?
3. Bằng chứng nào cần bổ sung để xác nhận database sẵn sàng và workload kết nối được?
4. Nếu credential không thể cấp trong pipeline hiện tại, có thể dùng phép kiểm tra thay thế nào mà vẫn chứng minh đúng yêu cầu?
5. Report bổ sung cần gắn với commit, environment và run ID nào?
6. Ai có quyền chấp thuận ngoại lệ nếu kiểm tra kết nối là một gate bắt buộc?

Gợi ý: exit code chỉ cho biết các tiến trình được thực thi đã báo thành công theo hợp đồng của chúng. Kết nối bị skip không phải pass. Cần chạy kiểm tra từ danh tính và network path tương đương workload, xác minh trạng thái database qua API và có health query hoặc smoke test. Nếu không có đủ quyền để thực hiện, kết quả là inconclusive hoặc waiver có phê duyệt rõ ràng; không nên tự động cho phép release.

Khi đánh giá một pipeline IaC, hãy hỏi **bằng chứng nào chứng minh từng yêu cầu đã đạt**, thay vì chỉ hỏi lệnh cuối cùng trả mã gì. Mã thoát giúp điều khiển luồng thực thi; assertion, plan, policy report, API inspection và kiểm tra hành vi mới cho biết hệ thống đã đáp ứng mục tiêu đến đâu. Kết hợp các bằng chứng có nguồn gốc rõ ràng, đúng môi trường và được bảo vệ sẽ giúp quyết định release có thể kiểm tra, giải thích và truy vết.
