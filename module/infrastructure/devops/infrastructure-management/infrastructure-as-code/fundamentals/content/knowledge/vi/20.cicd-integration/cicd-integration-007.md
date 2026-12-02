# Quản lý kết quả xem trước như dữ liệu có thể chứa thông tin nhạy cảm

Trong quy trình Infrastructure as Code (IaC), bước xem trước thay đổi thường tạo ra kết quả để kỹ sư và người phê duyệt hiểu Terraform hoặc công cụ triển khai dự kiến làm gì. Với Terraform, kết quả này thường là plan hiển thị trên terminal, saved plan, bản JSON của plan hoặc bản tóm tắt được đưa vào pull request và CI/CD.

Kết quả xem trước rất hữu ích cho review, nhưng có thể chứa nhiều thông tin hơn phần văn bản hiển thị trên màn hình. Nó có thể bao gồm giá trị cấu hình, địa chỉ mạng, tên tài khoản, ARN, endpoint nội bộ, dữ liệu đọc từ state, giá trị đầu vào và cả secret. Đặc biệt, saved plan và đầu ra JSON cần được xử lý như dữ liệu nhạy cảm ngay cả khi cấu hình đã đánh dấu một số thuộc tính là `sensitive`.

Nguyên tắc vận hành là chỉ công bố phần thông tin cần cho người review, đồng thời bảo vệ plan đầy đủ như một artifact có thể chứa dữ liệu nhạy cảm. Việc che một vài dòng trong log không thay thế phân loại dữ liệu, giới hạn quyền truy cập, mã hóa, thời hạn lưu và kiểm soát vòng đời artifact.

## Kết quả xem trước IaC gồm những gì?

Kết quả xem trước không chỉ là một đoạn diff văn bản. Tùy công cụ và cách xuất, nó có thể gồm:

| Loại kết quả | Nội dung | Cách sử dụng thường gặp |
| --- | --- | --- |
| Terminal plan | Mô tả resource sẽ tạo, cập nhật, thay thế hoặc hủy | Kỹ sư đọc nhanh trong quá trình phát triển |
| Saved plan | Artifact nhị phân lưu kế hoạch đã tính toán | Dùng để review và apply đúng kế hoạch đó |
| Plan JSON | Cấu trúc máy đọc được của plan | Policy engine, dashboard hoặc công cụ tạo báo cáo |
| Plan summary | Số lượng hành động và các resource quan trọng | Comment trong pull request hoặc giao diện phê duyệt |
| Policy result | Finding, decision, severity và rule đã chạy | Chặn, cảnh báo hoặc yêu cầu phê duyệt bổ sung |
| Log của pipeline | Lệnh đã chạy, trạng thái job và một phần đầu ra | Điều tra và audit quá trình triển khai |

Các dạng này có mức độ nhạy cảm khác nhau nhưng không nên mặc định rằng bản dễ đọc là an toàn để chia sẻ. Một plan summary vẫn có thể tiết lộ tên database, account ID, subnet, địa chỉ IP hoặc thay đổi cấu trúc mạng. Saved plan và JSON có thể chứa thêm các giá trị cấu hình cần bảo vệ.

### Terraform plan và các lệnh xuất dữ liệu

Một quy trình phổ biến tạo saved plan và bản hiển thị như sau:

```bash
terraform plan -input=false -out=tfplan

# Tạo bản hiển thị để người review đọc
terraform show -no-color tfplan > tfplan.txt

# Tạo cấu trúc JSON cho policy engine hoặc công cụ khác
terraform show -json tfplan > tfplan.json
```

`tfplan` là artifact được dùng ở bước apply. `tfplan.txt` là bản biểu diễn dễ đọc; `tfplan.json` là dữ liệu có cấu trúc để xử lý tự động. Không nên coi `tfplan.txt` hoặc `tfplan.json` là bản thay thế an toàn cho saved plan. Chúng có thể chứa thông tin nhạy cảm và cần được phân loại, bảo vệ riêng.

### Những loại thông tin có thể xuất hiện

Kết quả xem trước có thể để lộ:

- **Bí mật xác thực:** mật khẩu, token, private key, connection string hoặc credential được đưa vào cấu hình.
- **Thông tin mạng:** CIDR nội bộ, subnet, route, security group, firewall rule, địa chỉ IP và hostname riêng.
- **Thông tin nhận diện:** account/project/subscription ID, ARN, tên resource, tên database và tên bucket.
- **Thông tin kiến trúc:** quan hệ phụ thuộc, topology, vùng triển khai, endpoint và dịch vụ nội bộ.
- **Thông tin dữ liệu:** tên schema, tên bảng, thuộc tính hoặc một phần giá trị được đọc từ data source.
- **Thông tin vận hành:** biến đầu vào, tag, cấu hình backup, policy và hành động thay thế/hủy.
- **Dữ liệu state:** thuộc tính trước và sau thay đổi mà provider hoặc Terraform dùng để lập kế hoạch.

Ngay cả khi không có password hay token, các thông tin trên vẫn có thể giúp người khác hiểu cấu trúc hệ thống hoặc chuẩn bị một cuộc tấn công có mục tiêu. Mức độ bảo vệ cần dựa trên nội dung thực tế và chính sách phân loại dữ liệu của tổ chức.

## Vì sao `sensitive` không làm plan trở thành dữ liệu an toàn?

Terraform hỗ trợ đánh dấu input, output và một số giá trị là `sensitive`. Đánh dấu này giúp che giá trị trong một số hiển thị thông thường, nhưng không phải cơ chế mã hóa hay loại bỏ giá trị khỏi mọi artifact.

```hcl
variable "database_password" {
  type      = string
  sensitive = true
}

output "database_password" {
  value     = var.database_password
  sensitive = true
}
```

Terraform có thể che giá trị trong giao diện plan thông thường. Tuy vậy:

- Saved plan có thể lưu dữ liệu cần thiết để thực hiện kế hoạch, bao gồm giá trị nhạy cảm.
- `terraform show -json` có thể biểu diễn giá trị nhạy cảm ở dạng rõ; trường metadata đánh dấu nhạy cảm không đồng nghĩa giá trị đã bị xóa.
- State có thể lưu giá trị nhạy cảm được provider quản lý.
- Giá trị không được đánh dấu `sensitive` vẫn có thể là thông tin nội bộ hoặc bí mật theo chính sách tổ chức.
- Log debug của Terraform hoặc provider có thể ghi thông tin mà bản hiển thị bình thường đã che.

Do đó, phải bảo vệ saved plan, plan JSON và state theo quyền truy cập tương ứng, không chỉ dựa vào việc HCL có khai báo `sensitive = true` hay không.

### Phân biệt che hiển thị và bảo vệ dữ liệu

| Cơ chế | Giúp ích ở đâu | Không bảo đảm điều gì |
| --- | --- | --- |
| `sensitive = true` | Che một số giá trị trong đầu ra CLI thông thường | Không tự mã hóa state/plan hoặc loại bỏ giá trị khỏi JSON |
| Mask secret trong CI | Che một số giá trị đã đăng ký khi xuất log | Không che mọi dạng mã hóa, biến đổi, substring hoặc artifact tải lên |
| Xóa comment pull request | Gỡ một bản hiển thị khỏi giao diện | Không xóa bản sao, notification, cache hoặc log đã tạo |
| Hash artifact | Giúp kiểm tra nội dung có thay đổi không | Không che nội dung và không mã hóa artifact |
| Mã hóa artifact store | Bảo vệ dữ liệu lưu trữ theo cơ chế quản lý khóa | Không ngăn người có quyền hợp lệ tải và đọc artifact |
| Phân quyền tải artifact | Hạn chế người có thể đọc | Không thay thế mã hóa, audit và retention |

Một giá trị có thể được che trong terminal nhưng vẫn xuất hiện trong saved plan. Một log có thể mask secret chính xác nhưng không mask URL đã encode hoặc một chuỗi được ghép từ nhiều phần. Hãy xem masking là lớp hỗ trợ, không phải ranh giới bảo mật chính.

## Phân loại và xử lý từng loại artifact

Nên xác định trước artifact nào được tạo, ai cần đọc và thời gian lưu bao lâu.

| Artifact | Mức xử lý khuyến nghị | Lưu ý |
| --- | --- | --- |
| Saved plan binary | Nhạy cảm cao; lưu riêng, mã hóa và giới hạn quyền | Có thể chứa giá trị nhạy cảm và thông tin state cần cho apply |
| Plan JSON | Nhạy cảm cao; chỉ cấp cho policy job và người thực sự cần | Dễ bị đọc bằng script; giá trị nhạy cảm có thể hiện rõ |
| Raw terminal output | Nội bộ; kiểm tra trước khi đẩy vào log hoặc comment | Có thể chứa tên resource, địa chỉ mạng và một số giá trị không được che |
| Sanitized summary | Có thể chia sẻ cho nhóm review theo phạm vi | Phải loại bỏ giá trị bí mật và metadata vượt nhu cầu |
| Policy report | Nội bộ hoặc nhạy cảm tùy finding | Có thể tiết lộ điểm yếu, resource và rule vi phạm |
| Debug log | Nhạy cảm cao | Có thể chứa request/response, header, token hoặc dữ liệu provider |
| State snapshot | Nhạy cảm cao nhất theo chính sách state | Có thể chứa nhiều giá trị cấu hình và secret |

Không phải mọi tổ chức cần cùng một nhãn phân loại. Điều quan trọng là xác định chủ sở hữu, nơi lưu, người đọc, thời hạn và cách xóa cho từng loại artifact.

## Tạo bản tóm tắt an toàn cho pull request

Người review thường cần biết phạm vi thay đổi và rủi ro chính, không cần đọc mọi giá trị trước/sau. Vì vậy, có thể tạo summary đã làm sạch thay vì đưa raw plan hoặc JSON vào comment.

Một summary an toàn có thể gồm:

- Commit SHA và môi trường dự kiến.
- Account/project hoặc vùng ở dạng đã được tổ chức cho phép công bố.
- Tổng số resource tạo, cập nhật, thay thế và hủy.
- Danh sách resource address cần review nếu tên không bị phân loại nhạy cảm.
- Các hành động rủi ro cao như mở ingress, thay IAM policy, xóa database hoặc thay đổi encryption.
- Kết quả policy check và mã finding.
- Link tới artifact riêng tư dành cho người có quyền.
- Thời điểm tạo và thời hạn hiệu lực của plan.

Ví dụ summary:

```text
Terraform preview — staging
Commit: 7a91d0e4
Plan ID: plan-1842

Actions:
  3 to add
  2 to change
  0 to destroy

Review highlights:
  - Security group rule updated
  - Application role policy updated
  - Database resource unchanged

Policy: PASS (platform-baseline 2.3.0)
Sensitive values: omitted
Full plan: restricted artifact link
Expires: 2 hours after creation
```

Đây là ví dụ minh họa. Trong thực tế, ngay cả tên resource hoặc environment cũng cần được kiểm tra theo chính sách chia sẻ. Summary không nên in raw before/after values, secret, connection string, private endpoint hoặc toàn bộ JSON plan.

### Không dùng regex đơn giản để làm sạch mọi dữ liệu

Tìm chuỗi như `password=` hoặc `token` rồi thay bằng `***` có thể bỏ sót giá trị nằm trong object lồng nhau, chuỗi encode hoặc thuộc tính có tên khác. Cách tốt hơn là dùng parser hiểu schema plan và phân loại theo đường dẫn thuộc tính, metadata sensitive, loại resource và quy tắc của tổ chức.

Nếu công cụ tạo summary không thể xác định một giá trị có an toàn để công bố hay không, hãy bỏ giá trị đó khỏi summary. Có thể giữ lại action, tên rule hoặc thông tin định lượng đã được phê duyệt để reviewer hiểu tác động mà không cần thấy nội dung bí mật.

### Tách summary khỏi saved plan

Summary được chia sẻ rộng hơn; saved plan chỉ cấp cho reviewer và apply job có quyền cần thiết. Không dùng cùng một artifact chứa raw plan rồi đặt quyền truy cập rộng chỉ vì nó cũng có bản tóm tắt bên trong.

Nếu nền tảng CI/CD hỗ trợ nhiều artifact, hãy lưu summary và raw plan thành hai đối tượng có policy truy cập khác nhau. Nếu không, lưu raw plan ở artifact store riêng và chỉ đưa summary vào giao diện pull request.

## Bảo vệ artifact trong CI/CD

### Lưu trữ riêng tư và mã hóa

Saved plan, plan JSON và state cần được lưu trong artifact store hoặc backend được tổ chức phê duyệt. Bật mã hóa khi lưu và khi truyền; quản lý khóa theo chính sách; giới hạn quyền tải xuống và truy cập theo môi trường.

Không đưa plan vào:

- Repository Git hoặc pull request patch.
- Artifact công khai hoặc trang build công khai.
- Cache dùng chung giữa repository hoặc nhóm không cùng mức tin cậy.
- Container image hoặc package phát hành cho người dùng.
- Ticket, chat hoặc email không có kiểm soát truy cập phù hợp.

Không nên cho rằng repository private đồng nghĩa mọi contributor, app integration, bot hoặc người có quyền đọc artifact đều được phép xem raw plan production.

### Quyền truy cập theo vai trò

Phân quyền riêng cho người tạo plan, người review, người apply và quản trị artifact:

| Vai trò | Quyền phù hợp | Quyền cần tránh nếu không cần |
| --- | --- | --- |
| Source scan job | Đọc mã nguồn và ghi summary scan | Đọc state hoặc tải plan production |
| Plan job | Đọc đúng backend/state và ghi plan vào kho riêng | Xóa lịch sử audit hoặc đọc mọi secret runtime |
| Plan reviewer | Đọc summary và raw plan nếu nhiệm vụ yêu cầu | Ghi đè artifact hoặc apply hạ tầng |
| Apply job | Đọc đúng saved plan đã duyệt và đảm nhận role triển khai | Duyệt chính thay đổi hoặc tải plan của mọi môi trường |
| Artifact administrator | Quản lý retention, quyền và sự cố artifact | Đồng thời có quyền triển khai production nếu không có lý do |

Dùng workload identity/OIDC và credential ngắn hạn cho pipeline khi có thể. Job chỉ nên nhận quyền đọc artifact và state ở phạm vi cần thiết. Tách quyền đọc plan khỏi quyền apply giúp giảm khả năng một người hoặc job có thể vừa thay đổi nội dung vừa tự phê duyệt.

### Artifact ID và tính toàn vẹn

Mỗi plan nên có ID duy nhất gắn với commit, môi trường, backend/state key, workspace và thời điểm tạo. Có thể tính SHA-256 để phát hiện artifact bị thay đổi:

```bash
sha256sum tfplan > tfplan.sha256

# Trước khi apply
sha256sum -c tfplan.sha256
```

Hash chỉ kiểm tra tính toàn vẹn; nó không che nội dung hoặc chứng minh artifact được tạo từ nguồn tin cậy. Cần lưu hash trong manifest/approval record được bảo vệ và liên kết với pipeline run, commit SHA cùng target. Nếu cần xác thực nguồn gốc mạnh hơn, dùng chữ ký hoặc attestation theo khả năng nền tảng.

### Apply đúng saved plan đã được review

Nếu quy trình yêu cầu review một plan cụ thể, apply job nên tải đúng saved plan đã được duyệt và chạy:

```bash
terraform apply -input=false tfplan
```

Không tạo một plan mới sau approval rồi apply plan mới mà không review lại. Nếu saved plan bị stale do state thay đổi, hoặc commit, biến, module, provider hay target thay đổi, cần tạo plan mới và xin approval mới.

Saved plan phải được bảo vệ đến khi apply hoặc hết hạn. Khi không còn dùng, xóa theo chính sách retention; không lưu vô thời hạn trong workspace runner hoặc cache.

## Hạn chế rò rỉ qua log và giao diện CI

### Log pipeline

Chỉ in các thông tin cần để vận hành. Tránh:

- `cat tfplan.json` hoặc in toàn bộ saved plan JSON.
- Bật shell tracing (`set -x`) quanh lệnh có secret hoặc biến nhạy cảm.
- Bật `TF_LOG=TRACE` trong pipeline production mà không có đánh giá và bảo vệ phù hợp.
- In toàn bộ environment variables hoặc provider request/response.
- Ghi nội dung secret vào error message khi lệnh thất bại.

Terraform/provider debug logs có thể chứa dữ liệu chi tiết hơn đầu ra thông thường. Khi cần điều tra, chỉ bật mức log tối thiểu trong thời gian ngắn, giới hạn quyền đọc và kiểm tra redaction trước khi chia sẻ.

### Masking trong CI không phải cơ chế duy nhất

Nhiều CI platform có secret masking, nhưng thường chỉ che giá trị đã đăng ký hoặc một số dạng khớp. Giá trị đã encode, cắt nhỏ, nối chuỗi, chuyển thành base64 hoặc xuất trong cấu trúc khác có thể không được mask.

Không cố tình biến đổi secret để vượt masking. Thay vào đó, không đưa secret vào log ngay từ đầu; dùng secret manager, file/pipe tạm được bảo vệ hoặc SDK; và kiểm tra đầu ra của công cụ trước khi phát hành.

### Comment và notification

Comment pull request có thể được gửi qua email, chat integration hoặc notification bot và tồn tại trong nhiều hệ thống. Xóa comment sau đó không bảo đảm các bản sao đã biến mất. Chỉ đưa summary đã làm sạch vào comment. Không đăng raw plan, state, plan JSON hoặc ảnh chụp màn hình chứa dữ liệu nhạy cảm.

Nếu một plan đã bị đăng nhầm, xử lý như một sự cố rò rỉ dữ liệu: gỡ bản công khai, thu hẹp quyền, điều tra notification và bản sao, đánh giá secret/state có trong đó và thu hồi credential nếu cần. Không chỉ xóa comment rồi coi sự cố đã kết thúc.

## Kiểm soát workspace, cache và runner

Plan có thể còn lại trong filesystem sau khi job kết thúc. Runner dùng chung hoặc runner tự quản lý cần có cơ chế cô lập job và dọn dẹp đáng tin cậy.

- Dùng runner ephemeral hoặc workspace riêng cho mỗi lần chạy khi phù hợp.
- Đặt quyền file hạn chế cho `tfplan`, `tfplan.json` và file biến.
- Không cache saved plan, state hoặc file chứa secret giữa các job.
- Không tái sử dụng workspace production cho job từ pull request không tin cậy.
- Dọn artifact tạm và thư mục làm việc sau khi job hoàn tất.
- Giới hạn quyền truy cập host, volume, cache và log của runner.
- Tách runner có quyền production khỏi runner chạy code từ fork hoặc pull request bên ngoài.

Xóa file trong workspace là một bước vệ sinh, nhưng không thay thế việc bảo vệ artifact store, disk snapshot, backup và log. Với runner tự quản lý, cần hiểu vòng đời ổ đĩa và cách dữ liệu được lưu giữa các job.

## Thời hạn lưu và xóa artifact

Thời gian lưu nên dựa trên mục đích và mức độ nhạy cảm:

| Loại dữ liệu | Thời hạn gợi ý theo mục đích | Lý do |
| --- | --- | --- |
| Raw saved plan | Ngắn, chỉ đủ thời gian review/apply và xử lý ngắn hạn | Có thể chứa giá trị nhạy cảm; không cần lưu lâu sau khi hết hiệu lực |
| Plan JSON | Ngắn tương tự raw plan | Có thể hiển thị giá trị rõ và dễ bị công cụ khác đọc |
| Sanitized summary | Có thể lưu lâu hơn theo yêu cầu review/audit | Ít dữ liệu nhạy cảm hơn nếu được làm sạch đúng cách |
| Policy report | Theo yêu cầu kiểm soát và điều tra | Có thể tiết lộ điểm yếu hoặc kiến trúc |
| Approval/deployment record | Theo thời hạn audit của tổ chức | Cần truy vết quyết định và kết quả triển khai |
| State backup | Theo chính sách backup/state riêng | Có thể chứa dữ liệu nhạy cảm và cần phục hồi quản lý |

Không có một thời hạn chung cho mọi tổ chức. Cần xác định ai được cấu hình retention, ai có quyền xóa sớm và cách xử lý legal hold hoặc yêu cầu kiểm toán. Raw plan cũ không còn hiệu lực nên được xóa khỏi nơi lưu tạm và artifact store theo chính sách.

## Khi plan hoặc artifact bị lộ

Nếu raw plan, plan JSON hoặc state bị truy cập trái phép, trước tiên xác định nội dung nào đã lộ và ai có thể đã tải xuống. Đừng giả định chỉ vì một trường được đánh dấu `sensitive` nên không có secret trong artifact.

Quy trình phản ứng có thể gồm:

1. **Cô lập artifact:** thu hồi link, giới hạn quyền, dừng chia sẻ và gỡ artifact khỏi vị trí công khai nếu có thể.
2. **Bảo toàn bằng chứng:** lưu artifact ID, hash, log truy cập, pipeline run ID, thời gian và danh tính liên quan trong kho điều tra được kiểm soát.
3. **Phân loại nội dung đã lộ:** xác định có secret, state, account ID, topology hoặc dữ liệu nhạy cảm nào trong artifact.
4. **Thu hồi/rotation:** nếu có credential hoặc secret, đánh giá nguy cơ sử dụng và rotate/disable theo quy trình incident response.
5. **Kiểm tra bản sao:** xem log, cache, notification, PR comment, artifact mirror và runner workspace.
6. **Đánh giá truy cập:** xác định ai đã xem/tải artifact, liệu có truy cập hạ tầng hoặc dữ liệu sau đó không.
7. **Khắc phục nguyên nhân:** sửa quyền, retention, workflow, redaction hoặc cách tạo summary.
8. **Xác minh:** kiểm tra artifact không còn được chia sẻ ngoài phạm vi và credential cũ không còn hoạt động nếu đã rotate.

Nếu chỉ lộ topology hoặc metadata, vẫn cần đánh giá mức độ nhạy cảm theo chính sách tổ chức. Không phải mọi artifact lộ đều đòi hỏi rotate tất cả credential; quyết định cần dựa trên nội dung, phạm vi truy cập và bằng chứng sử dụng.

## Thiết kế một quy trình preview an toàn

Một pipeline IaC có thể tách phần hiển thị với phần thực thi:

```text
Pull Request / commit đã xác định
          |
          v
Kiểm tra mã và policy tĩnh
          |
          v
Xác minh môi trường, backend, workspace và identity
          |
          v
Terraform plan -> saved plan
          |
          +-------------------------------+
          |                               |
          v                               v
Plan JSON trong vùng riêng        Sanitized summary
          |                               |
          v                               v
Policy scan / kiểm soát            Pull request / review UI
          |                               |
          +---------------+---------------+
                          |
                          v
              Approval gắn plan hash
                          |
                          v
              Apply đúng saved plan
                          |
                          v
              Xóa artifact theo retention
```

### Bước 1: tạo plan trong job tin cậy

Job plan checkout commit bất biến, dùng Terraform/provider/module đã ghim và xác minh đúng backend, workspace, account/project, region. Job chỉ nhận quyền đọc state và metadata cần thiết. Không cấp runtime secret của ứng dụng nếu plan không cần.

### Bước 2: lưu raw artifact trong vùng hạn chế

Saved plan và JSON được lưu trong artifact store riêng tư, mã hóa, có ID và hash. Chỉ policy job, reviewer được chỉ định và apply job có quyền truy cập. Không dùng artifact public hoặc cache chung.

### Bước 3: tạo summary đã làm sạch

Summary generator đọc plan theo schema, loại bỏ secret và các giá trị bị phân loại, chỉ giữ action và metadata được phép. Nếu không chắc một giá trị có an toàn để công bố, không đưa nó vào summary. Pull request chỉ nhận summary và link đến vùng artifact riêng.

### Bước 4: phê duyệt đúng plan

Approval record tham chiếu commit SHA, môi trường, state key, workspace, plan artifact ID và hash. Nếu bất kỳ thành phần nào thay đổi hoặc plan stale, tạo plan mới và yêu cầu phê duyệt lại.

### Bước 5: apply và dọn dẹp

Apply job tải đúng saved plan, xác minh hash và target lần cuối, rồi chạy `terraform apply tfplan`. Sau khi hoàn tất, lưu deployment record và giữ artifact trong thời hạn cần thiết. Xóa raw plan/JSON khỏi runner và artifact store khi hết hạn theo chính sách.

## Ví dụ pipeline minh họa

Đoạn pseudocode dưới đây minh họa cách phân tách artifact nhạy cảm và summary có thể chia sẻ. Cú pháp cụ thể phụ thuộc CI platform và công cụ tạo summary.

```yaml
jobs:
  plan:
    permissions:
      contents: read
    steps:
      - checkout:
          commit: $DEPLOY_COMMIT_SHA
      - run: terraform init -input=false -lockfile=readonly
      - run: terraform plan -input=false -out=tfplan
      - run: terraform show -json tfplan > tfplan.json
      - run: plan-summary --input tfplan.json --output summary.md --redact-by-policy
      - run: sha256sum tfplan > tfplan.sha256
      - upload-private-artifact:
          name: protected-plan
          files: [tfplan, tfplan.json, tfplan.sha256]
          retention: short
      - upload-review-artifact:
          name: sanitized-preview
          files: [summary.md]
          retention: review-window

  approve:
    needs: plan
    protected-environment: production
    review:
      artifact: sanitized-preview
      bind-to: protected-plan-id-and-hash

  apply:
    needs: approve
    steps:
      - download-private-artifact:
          name: protected-plan
      - run: sha256sum -c tfplan.sha256
      - run: terraform init -input=false -lockfile=readonly
      - run: terraform apply -input=false tfplan
```

Đây là pseudocode, không phải workflow chạy trực tiếp. Trong triển khai thật, cần bảo đảm summary generator thực sự làm sạch theo schema; approval gắn với artifact ID/hash không thể thay đổi; apply job checkout đúng commit và xác minh target; artifact store có quyền, mã hóa và retention phù hợp. Không cấp cloud credential cho job chỉ cần format hoặc source scan.

## Những sai lầm thường gặp

| Sai lầm | Rủi ro | Cách xử lý |
| --- | --- | --- |
| Cho rằng `sensitive = true` loại secret khỏi plan/state | Giá trị vẫn có thể được lưu hoặc hiện trong JSON | Bảo vệ raw plan, JSON và state như dữ liệu nhạy cảm |
| Đăng toàn bộ plan vào pull request | Rò rỉ topology, ID, endpoint hoặc secret | Chỉ đăng summary đã làm sạch |
| Dùng log masking làm biện pháp duy nhất | Bỏ sót giá trị biến đổi hoặc artifact | Ngăn secret đi vào log từ đầu |
| Lưu plan trong artifact public | Người ngoài có thể tải dữ liệu nhạy cảm | Artifact riêng tư, mã hóa và RBAC |
| Cache `tfplan` giữa các job | Job khác hoặc repository khác có thể đọc artifact cũ | Không cache plan/state; dùng artifact ID riêng và ngắn hạn |
| Giữ raw plan vô thời hạn | Tăng thời gian phơi bày và phạm vi truy cập | Retention ngắn, xóa theo chính sách |
| Hash plan rồi cho rằng đã bảo mật | Hash không mã hóa nội dung | Kết hợp encryption và access control |
| Apply một plan khác với plan đã review | Thực thi thay đổi chưa được phê duyệt | Gắn approval với plan ID/hash và apply đúng saved plan |
| Bật debug log lâu dài | Có thể ghi request, response và secret | Chỉ bật có kiểm soát trong thời gian điều tra |
| Xóa comment nhưng không điều tra bản sao | Notification, cache và log vẫn có thể chứa nội dung | Xử lý như incident, kiểm tra mọi bản sao và truy cập |

## Checklist trước khi công bố kết quả preview

- Đã xác định artifact nào là raw plan, JSON, summary và log chưa?
- Raw plan/JSON có được phân loại là dữ liệu nhạy cảm không?
- Có secret, endpoint nội bộ, account ID, IP hoặc topology cần hạn chế không?
- `sensitive` có bị hiểu nhầm là mã hóa hoặc loại bỏ giá trị không?
- Summary có được tạo bằng parser/schema phù hợp thay vì regex đơn giản không?
- Summary chỉ chứa thông tin reviewer thực sự cần không?
- Raw artifact có nằm trong kho riêng tư, được mã hóa và giới hạn quyền không?
- Plan ID/hash có được liên kết với commit, môi trường, state và approval không?
- Apply job có dùng đúng saved plan đã review không?
- Log, debug trace, PR comment và notification có tránh dữ liệu nhạy cảm không?
- Runner workspace, cache và artifact tạm có được cô lập và dọn dẹp không?
- Retention, quyền xóa và audit truy cập có được xác định không?
- Có quy trình phản ứng khi plan hoặc state bị lộ không?

## Checklist vận hành định kỳ

- Rà soát ai có quyền tải raw plan và plan JSON của từng môi trường.
- Kiểm tra artifact hết hạn đã được xóa khỏi store, cache và runner workspace.
- Kiểm tra log và pull request comment có vô tình chứa giá trị nhạy cảm không.
- Xác minh summary generator và policy redaction được test với dữ liệu lồng nhau, giá trị unknown và thuộc tính sensitive.
- Ghim và cập nhật phiên bản Terraform, provider, module và công cụ tạo summary có kiểm soát.
- Theo dõi plan artifact được tải hoặc truy cập bất thường.
- Kiểm tra approval có gắn với đúng plan hash và target không.
- Diễn tập quy trình thu hồi artifact và xử lý khi plan/state bị lộ.

Kết quả xem trước là một phần quan trọng của kiểm soát thay đổi IaC, nhưng cũng là một nguồn dữ liệu có thể tiết lộ cấu hình và bí mật. Khi tách raw plan khỏi summary, bảo vệ artifact theo quyền tối thiểu, hạn chế log và cache, đặt thời hạn lưu rõ ràng, rồi apply đúng saved plan đã được review, tổ chức vừa giữ được khả năng kiểm tra thay đổi vừa giảm nguy cơ rò rỉ thông tin qua CI/CD.
