# Kiểm thử tích hợp trên môi trường tách biệt

Kiểm thử tích hợp Infrastructure as Code (IaC) xác minh rằng các thành phần hạ tầng được tạo ra có thể phối hợp đúng trên nền tảng thực tế. Một cấu hình có thể vượt qua kiểm tra cú pháp và tạo plan hợp lệ nhưng vẫn gặp lỗi khi tài nguyên kết nối với nhau, quyền truy cập không đủ, DNS chưa phân giải hoặc dịch vụ phụ thuộc chưa sẵn sàng.

Để kiểm tra các hành vi đó mà không ảnh hưởng hệ thống đang vận hành, nhóm nên triển khai vào **môi trường thử nghiệm tách biệt**. Môi trường này có tài khoản hoặc project, state, danh tính thực thi, mạng và dữ liệu kiểm thử được kiểm soát. Sau khi kiểm tra, tài nguyên thử nghiệm cần được thu hồi và xác minh đã dọn sạch.

## 1. Kiểm thử tích hợp IaC xác minh điều gì?

Kiểm thử tích hợp tập trung vào sự phối hợp giữa nhiều thành phần sau khi cấu hình được triển khai. Các câu hỏi thường gặp:

- VPC, subnet, route và firewall có tạo thành đường kết nối đúng không?
- Máy chủ có được đặt vào subnet mong muốn và nhận đúng role không?
- Load balancer có thể kết nối đến workload và nhận health check thành công không?
- DNS có phân giải đến endpoint dự kiến không?
- Ứng dụng có thể đọc hoặc ghi vào bucket, database hay dịch vụ phụ thuộc bằng đúng danh tính không?
- Các chính sách bảo mật có cho phép luồng hợp lệ và từ chối luồng không được phép không?
- Khi thay đổi hoặc hủy một thành phần, các thành phần liên quan có xử lý đúng không?

Kiểm thử tích hợp khác với các lớp kiểm tra trước đó:

| Lớp kiểm tra | Mục tiêu | Ví dụ |
|---|---|---|
| Format và lint | Phát hiện lỗi định dạng và quy ước mã | Kiểm tra HCL, YAML hoặc quy tắc đặt tên |
| Validate và schema | Kiểm tra cú pháp, kiểu và cấu trúc cấu hình | Terraform validate |
| Unit test | Kiểm tra logic nhỏ hoặc module với dữ liệu đầu vào xác định | Kiểm tra hàm tạo biến hoặc điều kiện policy |
| Plan và policy test | Kiểm tra thay đổi dự kiến và quy tắc tổ chức | Phát hiện tài nguyên public hoặc thiếu mã hóa |
| Integration test | Xác minh tài nguyên và các kết nối hoạt động trên nền tảng | Triển khai VPC, máy chủ, role rồi kiểm tra truy cập dịch vụ |
| End-to-end test | Kiểm tra hành trình của một luồng sử dụng hoàn chỉnh | Client truy cập endpoint, xác thực và đọc dữ liệu |

Một lần apply thành công chỉ cho biết công cụ đã hoàn thành các thao tác mà provider báo cáo. Nó chưa chứng minh rằng toàn bộ đường đi mạng, quyền truy cập hoặc dịch vụ ứng dụng hoạt động đúng.

## 2. Vì sao cần môi trường tách biệt?

Kiểm thử tích hợp thường tạo, sửa và xóa tài nguyên thật. Nếu dùng chung môi trường sản xuất hoặc state của hệ thống đang chạy, một lỗi trong test có thể làm gián đoạn dịch vụ, xóa dữ liệu hoặc thay đổi quyền truy cập ngoài dự kiến.

Môi trường tách biệt giúp:

- Giới hạn phạm vi ảnh hưởng của thao tác tạo, thay thế và xóa.
- Cấp quyền vừa đủ cho pipeline kiểm thử mà không dùng credential sản xuất.
- Tạo dữ liệu thử nghiệm có thể xóa và tái tạo.
- Chạy nhiều lần kiểm thử mà không ghi đè state của môi trường khác.
- Mô phỏng cấu hình gần với thực tế trong một ranh giới chi phí và bảo mật được kiểm soát.
- Thu hồi tài nguyên sau mỗi lần chạy mà không ảnh hưởng workload dùng chung.

Mức cô lập nên phù hợp với tác động của bài kiểm thử. Test chỉ kiểm tra một module nhỏ có thể dùng một project hoặc namespace riêng. Test liên quan IAM, mạng, quyền quản trị, database hoặc chính sách tổ chức nên dùng tài khoản/subscription/project chuyên biệt với ranh giới quyền rõ ràng.

## 3. Thiết kế ranh giới môi trường thử nghiệm

Một môi trường tích hợp an toàn cần cô lập nhiều lớp cùng lúc:

| Lớp | Cách tách biệt | Mục đích |
|---|---|---|
| Tài khoản hoặc project cloud | Dùng account, subscription hoặc project dành cho test khi phù hợp | Ngăn thao tác nhầm sang tài nguyên sản xuất |
| State và backend | Dùng state key hoặc backend riêng cho mỗi môi trường/lần chạy | Tránh ghi đè ánh xạ tài nguyên của môi trường khác |
| Danh tính thực thi | Dùng role/service account riêng, quyền tối thiểu | Giới hạn tài nguyên và hành động mà pipeline có thể thực hiện |
| Mạng | Dùng VPC/VNet, subnet, firewall và DNS test riêng | Ngăn lưu lượng kiểm thử đi vào hệ thống thật |
| Tên tài nguyên | Gắn tiền tố hoặc mã định danh của lần chạy | Tránh trùng tên khi chạy song song |
| Dữ liệu | Dùng dữ liệu tổng hợp hoặc bản sao đã loại bỏ thông tin nhạy cảm | Không làm lộ dữ liệu sản xuất |
| Secret | Dùng secret scope riêng và giá trị dành cho test | Tránh tái sử dụng credential sản xuất |
| Lưu trữ kết quả | Tách log, plan artifact và báo cáo kiểm thử | Hỗ trợ truy vết và dọn dẹp đúng phạm vi |

Ví dụ, mỗi lần chạy pipeline có thể tạo một môi trường mang mã định danh như test-4821. Mã này được dùng trong tên tài nguyên, state key, tag và log. Khi chạy đồng thời, test-4821 và test-4822 không dùng chung state hoặc tên tài nguyên.

Không nên dựa vào tên workspace Terraform như ranh giới bảo mật duy nhất. Workspace giúp tách state logic trong một cấu hình/backend, nhưng không tự tạo account, project, credential hay quyền truy cập riêng. Với test có tác động lớn, cần ranh giới tài khoản và quyền ở nền tảng.

## 4. Cô lập state và danh tính thực thi

State chứa ánh xạ giữa địa chỉ cấu hình và tài nguyên thực tế, đồng thời có thể chứa thuộc tính nhạy cảm. Môi trường kiểm thử cần state riêng để thao tác thử nghiệm không ảnh hưởng đến state phát triển hoặc sản xuất.

Một số nguyên tắc:

- Mỗi môi trường hoặc lần chạy ephemeral có backend key riêng.
- Bật khóa state khi backend hỗ trợ để tránh nhiều tiến trình cùng sửa một state.
- Giới hạn quyền đọc/ghi state cho đúng danh tính pipeline.
- Không sao chép state sản xuất sang test nếu không có quy trình bảo vệ và loại bỏ dữ liệu nhạy cảm phù hợp.
- Xóa state theo quy trình sau khi tài nguyên đã được thu hồi và kết quả cần thiết đã được lưu.

Danh tính chạy test chỉ nên có quyền trên account/project test và các dịch vụ cần thiết. Nếu kiểm thử một chính sách từ chối truy cập, cần tách danh tính kiểm thử quyền đó khỏi danh tính có quyền tạo hạ tầng, để kết quả không bị sai lệch do quyền quản trị quá rộng.

Các secret dùng trong test phải được cấp riêng. Không đưa access key, mật khẩu hoặc token vào tệp biến, mã nguồn, plan artifact hay log. Nếu cần kiểm tra tích hợp với secret manager, hãy tạo secret giả lập hoặc secret có vòng đời ngắn trong scope thử nghiệm.

## 5. Quy trình kiểm thử tích hợp điển hình

Một pipeline kiểm thử tích hợp có thể thực hiện theo trình tự:

~~~mermaid
flowchart TD
    A["Nhận commit và đầu vào test"] --> B["Tạo danh tính và phạm vi cô lập"]
    B --> C["Khởi tạo backend/state riêng"]
    C --> D["Format, validate và policy checks"]
    D --> E["Tạo plan và rà soát"]
    E --> F["Apply vào môi trường test"]
    F --> G["Kiểm tra tài nguyên qua API"]
    G --> H["Kiểm tra kết nối và hành vi dịch vụ"]
    H --> I{"Tất cả assertion đạt?"}
    I -->|"Có"| J["Lưu báo cáo và artifact"]
    I -->|"Không"| K["Lưu lỗi và bằng chứng"]
    J --> L["Destroy và xác minh cleanup"]
    K --> L
    L --> M["Thu hồi state, credential và môi trường test"]
~~~

### Bước 1: Chuẩn bị đầu vào

Xác định commit, phiên bản Terraform/provider/module, biến môi trường và dữ liệu thử nghiệm. Cố định dependency để kết quả có thể tái lập. Tạo mã lần chạy duy nhất và gắn nó vào tên tài nguyên, tag và state key.

### Bước 2: Kiểm tra trước khi triển khai

Chạy format, validate, unit test và policy check. Những lỗi cú pháp, kiểu dữ liệu hoặc vi phạm chính sách nên được phát hiện trước khi tạo tài nguyên có chi phí.

### Bước 3: Tạo plan

Tạo plan trong đúng backend, workspace và danh tính dành cho test. Kiểm tra plan có đúng account/project, region và phạm vi tài nguyên không. Nếu test dự kiến tạo một VPC và một máy chủ nhưng plan chứa thao tác xóa tài nguyên ngoài phạm vi, cần dừng trước khi apply.

### Bước 4: Triển khai

Áp dụng cấu hình vào môi trường test. Lưu kết quả apply, resource IDs, output và thông tin phiên bản để dùng cho các bước xác minh.

### Bước 5: Kiểm tra tích hợp

Kiểm tra cả trạng thái tài nguyên lẫn hành vi giữa chúng. Ví dụ, xác minh máy chủ có đúng subnet, role có đúng policy, DNS có phân giải, load balancer có health check và ứng dụng có thể truy cập dịch vụ phụ thuộc.

### Bước 6: Thu hồi và xác minh

Hủy tài nguyên thử nghiệm theo phạm vi đã tạo, sau đó kiểm tra lại trên API hoặc inventory để xác nhận không còn tài nguyên ngoài ý muốn. Chỉ xóa state sau khi đã xử lý các tài nguyên do state đó theo dõi.

## 6. Kiểm tra cấu hình và trạng thái qua API

Sau khi apply, nên xác minh tài nguyên qua API hoặc data source của nền tảng thay vì chỉ dựa vào output mà công cụ vừa ghi nhận.

Ví dụ, với một môi trường mạng:

- VPC có đúng dải CIDR và trạng thái available không?
- Subnet có thuộc đúng VPC và đúng vùng không?
- Route table có route cần thiết không?
- Security group có đúng rule vào/ra không?
- Máy chủ có được gắn vào subnet và security group dự kiến không?

Với lưu trữ:

- Bucket có bật mã hóa và chặn public access không?
- Danh tính workload có đúng quyền đọc/ghi không?
- Chính sách retention hoặc lifecycle có được áp dụng không?
- Một đối tượng thử nghiệm có thể được ghi và đọc lại không?

Với DNS và load balancing:

- Bản ghi có trỏ đến đích mong muốn không?
- Tên miền có phân giải từ mạng test không?
- Target có được đánh dấu healthy không?
- Kết nối TLS có dùng chứng thư và hostname đúng không?

API có thể cập nhật bất đồng bộ. Nếu một tài nguyên vừa được tạo, test nên chờ điều kiện sẵn sàng theo timeout có giới hạn và polling có khoảng nghỉ, thay vì truy vấn liên tục hoặc coi trạng thái pending ban đầu là lỗi ngay lập tức.

## 7. Kiểm tra kết nối và hành vi thực tế

Kiểm tra tích hợp cần xác minh đường đi giữa các thành phần từ góc nhìn của workload. Một security group có thể tồn tại và có rule hợp lệ về cú pháp nhưng ứng dụng vẫn không kết nối được vì route table, DNS, network ACL hoặc firewall ở lớp khác.

Ví dụ với ứng dụng web:

1. Từ máy kiểm thử trong subnet phù hợp, phân giải tên miền ứng dụng.
2. Kết nối đến load balancer qua cổng HTTPS.
3. Kiểm tra chứng thư TLS, hostname và phản hồi health endpoint.
4. Xác minh load balancer chuyển yêu cầu đến target khỏe mạnh.
5. Kiểm tra ứng dụng đọc được cấu hình hoặc secret cần thiết.
6. Gửi một bản ghi thử vào storage hoặc database test rồi đọc lại.
7. Thử một hành động không được phép để xác nhận policy từ chối đúng.

Các bài kiểm tra âm (negative tests) quan trọng không kém kiểm tra thành công. Ví dụ, danh tính ứng dụng được phép ghi log vào bucket nhưng không được phép đọc secret quản trị hoặc xóa bucket. Điều này giúp xác minh quyền được cấp đúng phạm vi.

Không dùng dữ liệu khách hàng thật để kiểm tra. Tạo dữ liệu tổng hợp có thể xóa, giới hạn kích thước và tránh đưa thông tin cá nhân hoặc bí mật vào log.

## 8. Ví dụ cấu hình kiểm thử với Terraform

Giả sử root module tạo mạng riêng và công bố VPC ID. Có thể tạo một tệp test riêng để xác minh output sau khi áp dụng:

~~~hcl
run "network_is_created" {
  command = apply

  variables {
    vpc_cidr = "10.90.0.0/16"
  }

  assert {
    condition     = output.vpc_id != ""
    error_message = "VPC ID must be available after apply."
  }
}
~~~

Tệp test dùng cú pháp Terraform test và cần đặt trong phạm vi test mà phiên bản Terraform của dự án hỗ trợ. Assertion trên kiểm tra output đã được tạo; để kiểm thử tích hợp đầy đủ, cần bổ sung các assertion về thuộc tính thực tế, data source hoặc bước kiểm tra từ bên ngoài như API, DNS và kết nối ứng dụng.

Một pipeline có thể triển khai root module bằng state key riêng cho từng lần chạy:

~~~bash
terraform init -backend-config="key=integration-tests/test-4821/terraform.tfstate"
terraform validate
terraform plan -out=test.tfplan
terraform apply test.tfplan
terraform output -json
~~~

Sau khi hoàn tất kiểm tra, pipeline thu hồi môi trường trong bước cleanup:

~~~bash
terraform destroy -var-file="integration.tfvars"
~~~

Các lệnh trên chỉ là minh họa cho root module dùng backend đã cấu hình và tài khoản thử nghiệm dùng riêng. Trong pipeline thật, cần truyền mã lần chạy bằng biến được kiểm soát, bảo vệ plan/state artifact và bảo đảm bước destroy chỉ trỏ đến đúng state test. Không chạy lệnh hủy với credential hoặc backend sản xuất.

## 9. Quản lý môi trường ephemeral

Môi trường ephemeral được tạo cho một lần kiểm thử hoặc một nhánh thay đổi rồi thu hồi sau đó. Mô hình này giúp mỗi lần chạy có phạm vi độc lập và giảm việc các test ảnh hưởng lẫn nhau.

Để quản lý môi trường ephemeral:

- Sinh mã định danh duy nhất cho mỗi lần chạy.
- Gắn tag như test-run, owner, commit và thời điểm hết hạn.
- Dùng state riêng và backend key không trùng.
- Đặt giới hạn quota và ngân sách cho account/project test.
- Đặt timeout tối đa cho pipeline và thời gian tồn tại của môi trường.
- Có bước cleanup luôn được thực hiện sau test, kể cả khi assertion thất bại.
- Dùng tác vụ dọn dẹp định kỳ để tìm tài nguyên có tag test đã quá hạn.

Cleanup nên idempotent: nếu tài nguyên đã được xóa, lần chạy cleanup tiếp theo không tạo lỗi nghiêm trọng hoặc xóa nhầm tài nguyên khác. Khi cleanup thất bại, giữ lại thông tin state và log đủ để điều tra; không xóa dấu vết trước khi biết tài nguyên nào còn tồn tại.

Không phải mọi tài nguyên đều có thể hủy ngay. Một số dịch vụ có thời gian xóa dài, giới hạn API hoặc yêu cầu xóa dữ liệu trước. Pipeline cần timeout hợp lý và cơ chế theo dõi tài nguyên còn sót lại.

## 10. Chạy test song song mà không xung đột

Nhiều pull request hoặc nhánh có thể chạy integration test cùng lúc. Nếu các lần chạy dùng chung tên bucket, DNS record, state key hoặc subnet, chúng có thể ghi đè hoặc xóa tài nguyên của nhau.

Để tránh xung đột:

- Dùng mã lần chạy duy nhất trong tên tài nguyên và state key.
- Tách namespace, account/project hoặc vùng theo chính sách.
- Không để hai pipeline cùng thao tác một state nếu chưa có cơ chế khóa.
- Tránh dùng DNS zone hoặc IAM role dùng chung nếu test cần thay đổi chúng.
- Cấp quyền cleanup chỉ cho tài nguyên mang mã lần chạy tương ứng.
- Ghi nhận quan hệ giữa commit, pipeline run, state key và resource tags.

Nếu tài nguyên có tên toàn cục và không thể thêm hậu tố, có thể dùng một account test riêng cho mỗi worker hoặc điều phối khóa cho tài nguyên dùng chung. Chạy song song chỉ an toàn khi ranh giới tài nguyên và quyền sở hữu đủ rõ.

## 11. Kiểm thử lỗi và tình huống biên

Một bài integration test tốt nên kiểm tra cả tình huống thành công và thất bại:

| Tình huống | Điều cần xác minh |
|---|---|
| Tạo tài nguyên phụ thuộc | Thành phần nền tảng sẵn sàng trước workload |
| Thiếu quyền API | Pipeline báo lỗi rõ và không tiếp tục thao tác không hợp lệ |
| DNS chưa lan truyền | Test chờ trong giới hạn và phân biệt timeout với sai bản ghi |
| Firewall chặn lưu lượng | Kết nối thất bại đúng như policy dự kiến |
| Dịch vụ chưa healthy | Pipeline chờ hoặc thất bại theo timeout đã định |
| Apply bị gián đoạn | Lần chạy tiếp theo đọc state và trạng thái thật trước khi tiếp tục |
| Cleanup bị gián đoạn | Có thể tiếp tục thu hồi và xác định tài nguyên còn sót |
| Hai lần chạy đồng thời | Không ghi đè state hoặc xóa tài nguyên của lần chạy khác |

Các tình huống lỗi nên được thực hiện trong phạm vi test được kiểm soát. Không thử gây mất kết nối, thu hồi quyền hoặc xóa tài nguyên trên hệ thống dùng chung chỉ để mô phỏng sự cố.

## 12. Bảo vệ dữ liệu, secret và bằng chứng kiểm thử

Môi trường test vẫn có thể chứa thông tin nhạy cảm như token, khóa, cấu hình mạng nội bộ hoặc state. Vì vậy:

- Dùng secret dành riêng cho test và đặt thời hạn phù hợp.
- Hạn chế quyền truy cập vào state, plan, output và log.
- Không ghi secret vào output công khai hoặc artifact pipeline.
- Dùng dữ liệu tổng hợp thay cho bản sao dữ liệu sản xuất.
- Xóa hoặc vô hiệu hóa credential test sau khi kết thúc.
- Giới hạn quyền truy cập vào endpoint test từ các nguồn được phép.
- Giữ lại báo cáo, log và kết quả assertion cần thiết nhưng không giữ dữ liệu bí mật.

Bằng chứng kiểm thử nên cho biết commit, phiên bản provider, đầu vào, account/project, mã lần chạy, kết quả plan, các assertion và trạng thái cleanup. Những thông tin này giúp tái hiện lỗi mà không cần giữ toàn bộ môi trường hoặc dữ liệu nhạy cảm.

## 13. Tiêu chí hoàn tất một lần kiểm thử tích hợp

Một lần kiểm thử chỉ nên được đánh dấu thành công khi:

1. Môi trường được tạo trong đúng account/project và state dành cho test.
2. Các tài nguyên quan trọng có thuộc tính và quan hệ đúng như mong đợi.
3. Các luồng mạng, DNS, TLS và quyền truy cập cần thiết đã được kiểm tra.
4. Các hành động bị cấm đã được xác minh là bị từ chối.
5. Workload hoặc dịch vụ thực hiện được hành vi cần kiểm tra.
6. Không có lỗi chưa giải thích hoặc tài nguyên ngoài phạm vi.
7. Cleanup hoàn tất và tài nguyên còn lại đã được xác minh.
8. Báo cáo và log cần thiết được lưu mà không làm lộ secret.

Nếu test chức năng thành công nhưng cleanup thất bại, pipeline cần báo trạng thái riêng hoặc đánh dấu chưa hoàn tất. Tài nguyên còn sót có thể tiếp tục phát sinh chi phí và tạo rủi ro bảo mật.

## 14. Nguyên tắc tổ chức kiểm thử tích hợp

- Dùng account, project hoặc namespace riêng phù hợp với mức độ tác động của test.
- Tách state, backend, credential, mạng và dữ liệu khỏi môi trường đang vận hành.
- Cố định phiên bản công cụ, provider và module để kết quả có thể tái lập.
- Kiểm tra cả cấu hình qua API và hành vi kết nối từ góc nhìn workload.
- Bao gồm positive test, negative test, lỗi giữa chừng và cleanup.
- Dùng môi trường ephemeral với tên và state key duy nhất cho mỗi lần chạy.
- Giới hạn quyền, quota, thời gian tồn tại và ngân sách của môi trường thử nghiệm.
- Bảo đảm cleanup chạy ngay cả khi test thất bại và có cơ chế phát hiện tài nguyên còn sót.
- Lưu bằng chứng gắn với commit và lần chạy để điều tra, không lưu secret hoặc dữ liệu nhạy cảm không cần thiết.

Kiểm thử tích hợp trên môi trường tách biệt giúp xác minh hạ tầng IaC hoạt động như một hệ thống thực tế. Khi tài nguyên, state, danh tính, dữ liệu và vòng đời test được cô lập, nhóm có thể kiểm tra kết nối và hành vi thật, phát hiện lỗi trước khi phát hành và thu hồi môi trường mà không làm ảnh hưởng các hệ thống khác.
