# Máy người dùng, máy chạy tự động và dịch vụ thực thi được quản lý

Mã Infrastructure as Code (IaC) có thể được chạy trên máy tính của kỹ sư, trên máy chạy tác vụ tự động trong CI/CD hoặc trong một dịch vụ thực thi IaC được quản lý. Cùng một cấu hình có thể tạo ra kết quả khác nhau nếu các môi trường thực thi dùng phiên bản công cụ, thông tin xác thực, biến đầu vào, quyền truy cập mạng hoặc state khác nhau.

Vì vậy, chọn nơi chạy lệnh IaC là một quyết định về vận hành và bảo mật. Môi trường thực thi cần tái lập được, có quyền vừa đủ, truy cập được các API cần thiết, bảo vệ state và bí mật, đồng thời lưu lại bằng chứng để người khác rà soát kết quả. Trong module `DEVOPS_IAC_FUNDAMENTALS`, các nguyên tắc này hỗ trợ việc quản lý phụ thuộc, kiểm soát sai lệch cấu hình và đưa thay đổi hạ tầng qua CI/CD an toàn.

## 1. Môi trường thực thi là gì?

**Môi trường thực thi (execution environment)** là máy hoặc dịch vụ nơi công cụ IaC được khởi chạy và xử lý cấu hình. Môi trường này cung cấp chương trình, thư viện, biến, danh tính, kết nối mạng và quyền cần thiết để đọc mã, tính toán kế hoạch, gọi provider hoặc API, cập nhật state và ghi nhận kết quả.

Một môi trường thực thi thường bao gồm:

- **Công cụ và phiên bản:** Terraform, OpenTofu, Pulumi hoặc CLI của nền tảng; phiên bản provider, plugin, module và thư viện liên quan.
- **Mã và dữ liệu đầu vào:** repository, tệp cấu hình, biến theo môi trường, file lock và các artifact được pipeline chuyển vào.
- **Danh tính thực thi:** người dùng, service account, workload identity hoặc role mà công cụ sử dụng để gọi API.
- **Kết nối mạng:** khả năng truy cập registry, backend state, cloud API, máy chủ quản lý cấu hình và các endpoint nội bộ.
- **State và khóa:** nơi đọc/ghi state, cơ chế khóa thao tác đồng thời và quyền truy cập tương ứng.
- **Đầu ra và nhật ký:** kế hoạch, log, kết quả kiểm thử, artifact và thông tin kiểm toán.

Điểm cần phân biệt là **nơi chạy công cụ** và **nơi tài nguyên được tạo** không nhất thiết giống nhau. Một runner trong CI có thể nằm trên máy chủ của tổ chức nhưng gọi API của cloud; một dịch vụ thực thi được quản lý có thể chạy lệnh trong workspace từ xa để thay đổi hạ tầng ở nhiều vùng khác nhau.

## 2. Chạy IaC trên máy người dùng

Máy người dùng (local workstation) là máy tính của kỹ sư hoặc người vận hành. Người dùng cài CLI, lấy mã nguồn, cấu hình biến và thông tin xác thực rồi chạy các lệnh kiểm tra, lập kế hoạch hoặc áp dụng.

Ví dụ một quy trình phát triển cục bộ với Terraform:

```shell
terraform fmt -check
terraform init
terraform validate
terraform plan
```

Các lệnh trên minh họa việc định dạng, khởi tạo provider/module, xác thực cấu hình và tạo kế hoạch. Lệnh `plan` thường cần quyền đọc state và truy vấn provider; `apply` sẽ thực hiện thay đổi thực tế nếu được xác nhận hoặc chạy theo chế độ tự động. Cú pháp và hành vi chi tiết có thể khác giữa các công cụ IaC.

### Ưu điểm

- Phản hồi nhanh khi viết mã, thử biểu thức và sửa lỗi.
- Dễ gỡ lỗi tương tác vì kỹ sư có thể xem log và thử lệnh ngay tại máy.
- Phù hợp học tập, phát triển module, kiểm tra cục bộ và tạo kế hoạch ban đầu.
- Không cần duy trì một runner riêng cho các thao tác đơn giản.

### Hạn chế và rủi ro

- Mỗi máy có thể cài phiên bản CLI, provider hoặc plugin khác nhau.
- Biến môi trường, tệp cấu hình cục bộ và cache có thể làm kết quả khó tái lập.
- Thông tin xác thực có thể tồn tại lâu trên máy, trong profile shell hoặc tệp cấu hình.
- Máy người dùng có thể không có kết nối ổn định đến backend state hoặc API nội bộ.
- Lệnh apply trực tiếp có thể bỏ qua bước review, phê duyệt và kiểm tra của tổ chức.
- Khó truy vết đầy đủ ai đã chạy lệnh nào với mã và đầu vào nào nếu không có quy trình ghi nhận.

Vì vậy, máy cá nhân thường phù hợp cho phát triển và kiểm tra. Với môi trường quan trọng, tổ chức nên quy định rõ ai được phép chạy apply, state nào được truy cập và cách lưu bằng chứng phê duyệt.

## 3. Chạy IaC trên máy tự động trong CI/CD

Máy chạy tự động (runner, agent hoặc worker) là môi trường được pipeline cấp phát để thực hiện công việc mà không cần người dùng chạy lệnh trực tiếp. Khi có commit, pull request hoặc yêu cầu phát hành, hệ thống CI/CD khởi chạy job trên runner, lấy mã và thực hiện các bước đã định nghĩa.

Runner có thể là:

- **Hosted runner:** máy thực thi do nhà cung cấp CI/CD quản lý và cấp phát theo job hoặc nhóm job.
- **Self-hosted runner:** máy ảo, máy vật lý hoặc container worker do tổ chức tự vận hành trong mạng và hạ tầng của mình.
- **Ephemeral runner:** runner được tạo cho một job hoặc một lượt chạy rồi hủy, giúp giảm dữ liệu tồn dư giữa các job.

Các kiểu này có thể kết hợp. Ví dụ, một tổ chức dùng hosted runner cho kiểm tra mã không cần truy cập nội bộ, nhưng dùng self-hosted runner trong mạng riêng để chạy bước triển khai cần truy cập endpoint chỉ mở trong mạng đó.

### Cấu trúc một job IaC

Một pipeline thường tách các bước theo trách nhiệm:

1. Lấy mã nguồn và xác định commit cần kiểm tra.
2. Cài đúng phiên bản CLI, provider và dependency đã khóa.
3. Chạy format, lint, validate và kiểm tra chính sách.
4. Lấy thông tin xác thực ngắn hạn phù hợp với môi trường đích.
5. Khởi tạo backend, đọc state và tạo plan.
6. Lưu plan làm artifact có kiểm soát và yêu cầu review/phê duyệt nếu cần.
7. Áp dụng đúng plan đã được chấp thuận.
8. Chạy kiểm tra sau triển khai, lưu log và kết quả.

Ví dụ pipeline giả định:

```yaml
stages:
  - validate
  - plan
  - apply

validate:
  stage: validate
  script:
    - terraform fmt -check
    - terraform init -backend=false
    - terraform validate

plan:
  stage: plan
  script:
    - terraform init
    - terraform plan -out=tfplan
  artifacts:
    paths:
      - tfplan

apply:
  stage: apply
  when: manual
  script:
    - terraform init
    - terraform apply tfplan
```

Đây là YAML minh họa theo phong cách pipeline; cú pháp thực tế phụ thuộc nền tảng CI/CD. Trong triển khai thật, cần bảo đảm artifact plan được bảo vệ, gắn với đúng commit và đầu vào, có thời hạn lưu hợp lý, đồng thời job apply sử dụng đúng workspace/backend và quyền được phê duyệt. Không nên xem ví dụ rút gọn này là cấu hình production hoàn chỉnh.

### Hosted runner và self-hosted runner

| Tiêu chí | Hosted runner | Self-hosted runner |
|---|---|---|
| Vận hành máy | Nhà cung cấp CI/CD quản lý phần lớn hạ tầng runner | Tổ chức chịu trách nhiệm vá lỗi, cập nhật, giám sát và mở rộng |
| Mạng nội bộ | Có thể bị giới hạn; phụ thuộc tính năng kết nối của dịch vụ | Có thể đặt trong VPC/VNet hoặc mạng nội bộ |
| Tùy biến | Phụ thuộc image và quyền cấu hình mà nhà cung cấp cho phép | Chủ động cấu hình hệ điều hành, công cụ và network |
| Cách ly job | Theo cơ chế cách ly của nhà cung cấp | Tổ chức phải thiết kế cách ly giữa job và repository |
| Chi phí vận hành | Ít công quản trị máy, có thể tính phí theo phút hoặc mức sử dụng | Tốn công duy trì và năng lực hạ tầng, nhưng kiểm soát môi trường tốt hơn |
| Trường hợp phù hợp | Kiểm tra mã và triển khai đến API công khai có kiểm soát | Tác vụ cần truy cập mạng riêng, công cụ đặc thù hoặc yêu cầu kiểm soát hạ tầng runner |

Self-hosted runner cần được bảo vệ như một hệ thống có quyền triển khai. Không nên cho job từ repository hoặc nhánh không tin cậy chạy trên runner có quyền truy cập production. Runner dùng chung cần có cách ly, giới hạn quyền, cập nhật bảo mật, xóa workspace và kiểm soát artifact sau mỗi lượt chạy.

## 4. Dịch vụ thực thi IaC được quản lý

Dịch vụ thực thi IaC được quản lý (managed IaC execution service) là nền tảng chuyên tổ chức và chạy các lượt thực thi IaC. Thay vì chỉ cung cấp máy runner chung, dịch vụ thường quản lý workspace, kết nối repository, biến và secret, state, plan, phê duyệt, lịch sử lượt chạy và quyền thành viên.

Ví dụ về mô hình này là HCP Terraform với remote operations, hoặc các nền tảng IaC được quản lý có chức năng tương tự. Tùy sản phẩm và gói dịch vụ, nền tảng có thể cung cấp:

- workspace riêng cho từng module, ứng dụng hoặc môi trường;
- thực thi plan/apply từ xa;
- quản lý state và khóa thao tác;
- liên kết repository để kích hoạt run theo thay đổi mã;
- biến đầu vào, biến môi trường và kho lưu secret;
- chính sách, phê duyệt, phân quyền và lịch sử hoạt động;
- worker/agent từ xa để kết nối đến mạng riêng khi nền tảng hỗ trợ.

### Luồng thực thi từ xa

Trong mô hình remote execution, người dùng hoặc pipeline gửi yêu cầu chạy và phiên bản mã đến dịch vụ. Dịch vụ chuẩn bị môi trường, lấy cấu hình, truy cập state, chạy plan và trình bày kết quả. Sau khi đáp ứng điều kiện phê duyệt, dịch vụ hoặc worker được ủy quyền thực hiện apply.

```mermaid
flowchart TD
    A[Commit hoặc yêu cầu chạy] --> B[Managed IaC service]
    B --> C[Chuẩn bị workspace và phiên bản công cụ]
    C --> D[Đọc state và chạy plan]
    D --> E[Hiển thị thay đổi và kiểm tra policy]
    E --> F{Được phê duyệt?}
    F -- Chưa --> G[Dừng hoặc yêu cầu chỉnh sửa]
    F -- Có --> H[Worker thực thi apply]
    H --> I[Cập nhật state và ghi lịch sử]
    I --> J[Thông báo kết quả]
```

Một dịch vụ quản lý có thể cung cấp khả năng remote execution hoàn toàn trên hạ tầng của nhà cung cấp, hoặc cho phép tổ chức cài agent/worker trong mạng riêng. Cần xác định rõ thành phần nào giữ state, thành phần nào thực thi provider và kết nối nào đi qua biên mạng của tổ chức.

### Lợi ích và điểm cần đánh giá

Managed execution giúp tập trung lịch sử run, state, phê duyệt và quyền truy cập. Nó giảm công xây dựng các cơ chế này trong pipeline riêng và giúp nhiều nhóm tuân theo cùng một quy trình.

Đổi lại, tổ chức cần đánh giá vị trí lưu state và secret, khả năng đáp ứng yêu cầu tuân thủ, kết nối đến API nội bộ, mô hình phân quyền, giới hạn sử dụng, chi phí, khả năng xuất hoặc khôi phục state và phương án khi dịch vụ không khả dụng. Dịch vụ được quản lý không tự động bảo đảm cấu hình an toàn; quyền, chính sách và quy trình vẫn cần được thiết kế đúng.

## 5. So sánh ba môi trường thực thi

| Tiêu chí | Máy người dùng | Runner CI/CD | Dịch vụ IaC được quản lý |
|---|---|---|---|
| Người khởi chạy | Kỹ sư hoặc người vận hành | Sự kiện pipeline hoặc người phê duyệt | Người dùng, API hoặc tích hợp repository |
| Mục tiêu thường gặp | Phát triển, gỡ lỗi, kiểm tra ban đầu | Kiểm tra tự động và triển khai lặp lại | Quản trị tập trung các lượt plan/apply và state |
| Tính nhất quán | Phụ thuộc cấu hình từng máy | Có thể chuẩn hóa bằng image và pipeline | Thường chuẩn hóa theo workspace và cấu hình dịch vụ |
| Danh tính | Người dùng hoặc profile cục bộ | Service account/workload identity của job | Danh tính và quyền được cấu hình trong dịch vụ/worker |
| State | Local hoặc remote backend | Thường dùng remote backend dùng chung | Có thể do dịch vụ quản lý trực tiếp |
| Phê duyệt | Thường theo quy trình thủ công | Tích hợp approval gate của CI/CD | Có thể tích hợp policy và approval trong dịch vụ |
| Khả năng truy cập mạng riêng | Theo mạng của máy người dùng | Theo vị trí runner và cấu hình mạng | Theo khả năng của dịch vụ hoặc agent/worker kết nối riêng |
| Kiểm toán | Cần tổ chức lưu lại lệnh và kết quả | Có log job, artifact và lịch sử pipeline | Có lịch sử run, quyền và sự kiện tập trung tùy dịch vụ |

Không có lựa chọn phù hợp cho mọi trường hợp. Có thể dùng máy cá nhân để phát triển, runner cho kiểm tra tự động và managed execution cho các lượt thay đổi production cần kiểm soát tập trung.

## 6. Chọn môi trường thực thi theo yêu cầu

Khi quyết định nơi chạy IaC, hãy trả lời các câu hỏi sau:

- **Ai cần khởi chạy?** Một kỹ sư, một pipeline hay nhiều nhóm có quy trình phê duyệt chung?
- **API đích nằm ở đâu?** Công khai trên Internet, trong VPC/VNet, trong trung tâm dữ liệu hay sau VPN/private endpoint?
- **State được quản lý thế nào?** Backend ở đâu, ai có quyền đọc/ghi, có khóa đồng thời, sao lưu và khôi phục không?
- **Có thể tái lập môi trường không?** Phiên bản CLI, provider, module, image runner và biến đầu vào có được khóa và ghi nhận không?
- **Danh tính có phù hợp không?** Có dùng quyền tối thiểu và thông tin xác thực ngắn hạn thay vì khóa dài hạn không?
- **Cần kiểm soát nào trước apply?** Review plan, policy check, phê duyệt theo môi trường hay lịch triển khai?
- **Cần lưu bằng chứng gì?** Commit, plan, log, người phê duyệt, phiên bản công cụ và kết quả sau triển khai có thể truy vết không?
- **Khi môi trường chạy bị lỗi thì sao?** Có thể chạy lại an toàn, khôi phục state hoặc chuyển sang runner khác không?

Gợi ý lựa chọn:

- Dùng máy người dùng cho thử nghiệm cục bộ và phát triển module, với tài khoản và workspace có phạm vi phù hợp.
- Dùng hosted runner cho các bước kiểm tra không cần truy cập mạng nội bộ; dùng self-hosted runner khi cần network riêng hoặc toolchain đặc thù.
- Cân nhắc managed IaC execution khi cần workspace, state, policy, phê duyệt và lịch sử run tập trung.
- Với thay đổi production, chuẩn hóa quy trình dùng chung, kiểm soát quyền và yêu cầu review plan trước khi apply, bất kể công cụ chạy ở đâu.

## 7. Chuẩn hóa môi trường thực thi

Môi trường thực thi nhất quán giúp giảm lỗi kiểu “máy tôi chạy được”. Một baseline nên xác định rõ:

1. **Phiên bản CLI:** pin phiên bản Terraform/OpenTofu hoặc công cụ tương ứng; nâng cấp theo quy trình có kiểm thử.
2. **Provider và module:** khai báo constraint hợp lý, commit lock file khi công cụ hỗ trợ và kiểm soát nguồn tải dependency.
3. **Hệ điều hành và image runner:** dùng image có phiên bản, cập nhật bản vá, loại bỏ công cụ không cần thiết.
4. **Biến đầu vào:** phân tách cấu hình theo môi trường, xác thực kiểu và miền giá trị; tránh để giá trị ngầm định phụ thuộc máy chạy.
5. **Thư mục làm việc:** xác định working directory, workspace, backend và cách lấy đúng phiên bản mã.
6. **Locale và biến môi trường:** chuẩn hóa các biến ảnh hưởng đến hành vi lệnh; không phụ thuộc shell profile cá nhân.
7. **Dependency cache:** dùng cache có kiểm soát và tránh tái sử dụng dữ liệu không tin cậy giữa các job.
8. **Kết quả chạy:** lưu log và artifact cần thiết, giới hạn thời hạn lưu và quyền tải xuống.

Không nên dùng `latest` cho mọi dependency quan trọng nếu mục tiêu là tái lập. Khi nâng phiên bản, tạo thay đổi riêng, đọc ghi chú phát hành, kiểm tra tương thích provider/module và xem lại kế hoạch trên môi trường thử nghiệm trước khi dùng ở production.

## 8. Danh tính, bí mật và quyền truy cập

Môi trường thực thi thường có quyền thay đổi hạ tầng nên cần được bảo vệ như một thành phần đặc quyền.

### Dùng danh tính riêng cho từng môi trường

Tách danh tính cho phát triển, thử nghiệm và production. Một job kiểm tra mã không cần quyền xóa tài nguyên production; một job plan có thể chỉ cần quyền đọc hoặc quyền truy vấn theo khả năng của provider, trong khi apply cần quyền thay đổi. Không cấp quyền rộng chỉ để tránh lỗi phân quyền.

Ưu tiên cơ chế danh tính liên kết hoặc thông tin xác thực ngắn hạn như workload identity, OIDC federation hoặc role assumption nếu nền tảng hỗ trợ. Nếu buộc phải dùng khóa dài hạn, lưu trong secret manager, xoay vòng, giới hạn phạm vi và không đưa vào mã hoặc log.

### Bảo vệ bí mật trong suốt lượt chạy

- Không ghi bí mật vào file cấu hình được commit, image runner hoặc artifact không kiểm soát.
- Mask secret trong log, nhưng không coi masking là biện pháp thay thế cho việc tránh in bí mật.
- Giới hạn quyền đọc biến nhạy cảm, state và plan; các file này có thể chứa thông tin nhạy cảm dù giao diện đã che một phần.
- Xóa workspace và dữ liệu tạm sau job; với runner tự quản lý, xác minh cả thư mục cache và vùng lưu artifact.
- Tách job từ pull request không tin cậy khỏi job có quyền truy cập secret hoặc runner đặc quyền.

## 9. Mạng, state và chạy đồng thời

Môi trường thực thi cần truy cập các endpoint cần thiết: registry của provider/module, backend state, API cloud, hệ thống danh tính, secret manager và dịch vụ nội bộ. Mở mạng quá rộng làm tăng bề mặt tấn công; hạn chế quá mức khiến plan hoặc apply thất bại. Hãy lập danh sách endpoint theo nhu cầu, kiểm soát DNS, proxy, firewall và private endpoint tương ứng.

State thường được dùng chung giữa nhiều lần chạy. Nếu hai job cùng áp dụng lên một state mà không có cơ chế khóa, chúng có thể ghi đè hoặc làm mất cập nhật của nhau. Dùng backend hỗ trợ locking hoặc cơ chế điều phối tương đương; tránh chạy đồng thời các thao tác thay đổi cùng một workspace. Nếu một job bị hủy, kiểm tra trạng thái khóa và lượt chạy trước khi tiếp tục.

Plan artifact cũng cần được bảo vệ. Plan có thể chứa giá trị cấu hình và thông tin nhạy cảm; chỉ cho phép job apply lấy đúng artifact được tạo từ commit, workspace, biến và state đã được phê duyệt. Nếu state hoặc đầu vào thay đổi sau khi tạo plan, cần tạo và review plan mới theo cơ chế của công cụ.

## 10. Các tình huống lỗi thường gặp

| Tình huống | Nguyên nhân có thể gặp | Cách xử lý |
|---|---|---|
| Local plan khác CI plan | Khác phiên bản CLI/provider, biến, workspace, backend hoặc danh tính | So sánh phiên bản, lock file, biến đầu vào, workspace và state nguồn |
| Runner không truy cập được API | DNS, proxy, firewall, VPN hoặc private endpoint chưa được cấu hình | Xác minh đường mạng và quyền truy cập từ chính runner |
| Apply thất bại giữa chừng | API lỗi, quota, timeout, quyền thiếu hoặc tài nguyên phụ thuộc chưa sẵn sàng | Đọc log và state, xác định tài nguyên đã thay đổi rồi tạo plan mới trước khi chạy lại |
| Hai job tranh chấp state | Chạy đồng thời trên cùng workspace/backend | Dùng locking và giới hạn concurrency theo workspace |
| Lộ thông tin xác thực trong log | Lệnh in biến, debug output hoặc script không che dữ liệu | Thu hồi/rotate bí mật, xóa artifact/log theo chính sách và sửa pipeline để tránh in giá trị |
| Runner giữ dữ liệu từ job trước | Workspace hoặc cache không được làm sạch | Dùng runner tạm thời hoặc xóa dữ liệu sau mỗi job, tách cache theo mức tin cậy |
| Apply dùng plan cũ | Artifact không gắn với commit hoặc đầu vào hiện tại | Gắn metadata, giới hạn thời hạn và yêu cầu tạo lại plan khi state/đầu vào thay đổi |

Khi một lượt chạy thất bại, không nên lập tức chạy lại apply nhiều lần. Trước tiên hãy xác định công cụ đã tạo hoặc thay đổi tài nguyên nào, state hiện tại ra sao, khóa có được giải phóng không và kế hoạch mới dự kiến làm gì.

## 11. Quy trình thực hành đề xuất

Một quy trình quản lý môi trường thực thi IaC có thể thực hiện theo các bước:

1. Chọn môi trường chạy theo nhu cầu: local cho phát triển, runner cho CI/CD hoặc managed service cho thực thi tập trung.
2. Chuẩn hóa image, phiên bản CLI, provider, module, lock file và working directory.
3. Cấp danh tính riêng theo job và môi trường; dùng quyền tối thiểu cùng thông tin xác thực ngắn hạn khi có thể.
4. Cấu hình network access có giới hạn đến registry, backend, API và secret manager.
5. Dùng backend state có kiểm soát truy cập, khóa đồng thời, sao lưu và quy trình phục hồi.
6. Tách validate, plan và apply; lưu artifact an toàn và yêu cầu phê duyệt theo mức độ ảnh hưởng.
7. Xác minh kết quả sau apply, ghi log kiểm toán và dọn dữ liệu tạm.
8. Kiểm tra định kỳ runner, quyền, dependency, cache, image và chính sách lưu artifact.

## 12. Tự kiểm tra

Với một repository IaC quản lý cả môi trường thử nghiệm và production, hãy trả lời:

- Kỹ sư có thể chạy lệnh nào trên máy cá nhân? Lệnh nào bắt buộc chạy qua pipeline?
- Runner cần ở mạng nào để truy cập backend state và API đích?
- Phiên bản CLI, provider, module và image runner được khóa ở đâu?
- Job plan và apply sử dụng danh tính nào, quyền khác nhau ra sao?
- Plan, state, log và secret được lưu ở đâu, ai có quyền đọc?
- Cơ chế nào ngăn hai lượt apply đồng thời lên cùng state?
- Khi job bị hủy hoặc thất bại giữa chừng, nhóm xác minh trạng thái và tiếp tục như thế nào?

Khi xác định rõ nơi chạy, danh tính, dependency, mạng, state và cơ chế phê duyệt, nhóm có thể tạo ra các lượt thực thi IaC nhất quán, dễ truy vết và an toàn hơn trong toàn bộ vòng đời hạ tầng.
