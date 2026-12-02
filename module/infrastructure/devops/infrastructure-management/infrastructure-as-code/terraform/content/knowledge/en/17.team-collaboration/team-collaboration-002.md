# Phân chia người viết cấu hình, người duyệt plan và người thực thi

Terraform có thể tạo, thay đổi và hủy hạ tầng thông qua một quy trình tự động. Vì một lần `apply` có thể tác động đến mạng, danh tính, dữ liệu và dịch vụ production, nhóm cần xác định ai được viết cấu hình, ai đánh giá kế hoạch thay đổi và ai được phép thực thi. Phân chia trách nhiệm giúp phát hiện lỗi trước khi triển khai, giới hạn quyền truy cập và tạo dấu vết kiểm toán cho mỗi thay đổi.

Ba vai trò này có thể được đảm nhiệm bởi các cá nhân hoặc nhóm khác nhau. Trong nhóm nhỏ, một người có thể kiêm nhiệm một số công việc, nhưng việc review và phê duyệt thay đổi quan trọng nên có người độc lập với tác giả. Quy trình cũng cần phân biệt phê duyệt mã nguồn với phê duyệt plan: mã HCL có thể hợp lệ nhưng plan vẫn chứa thay đổi ngoài dự kiến do state, provider, biến đầu vào hoặc hạ tầng thực tế.

Sau bài học này, người học có thể:

- Mô tả trách nhiệm của người viết cấu hình, người duyệt plan và người thực thi.
- Thiết kế quy trình pull request để review HCL trước khi lập kế hoạch triển khai.
- Đánh giá plan dựa trên resource actions, replacement, drift, unknown values và phạm vi tác động.
- Tổ chức phê duyệt độc lập và áp dụng nguyên tắc least privilege cho state/backend/provider.
- Dùng saved plan để bảo đảm executor thực thi đúng kế hoạch đã được review.
- Thiết kế pipeline CI/CD có kiểm tra, approval gate, state locking và audit trail.
- Xử lý thay đổi khẩn cấp, plan lỗi thời và các trường hợp ngoại lệ mà vẫn duy trì khả năng truy vết.

## 1. Vì sao cần phân chia vai trò?

Terraform biến cấu hình thành thao tác trên hạ tầng. Một thay đổi nhỏ trong HCL có thể làm Terraform thay thế database, mở rộng quyền IAM, thay đổi route hoặc hủy một resource đang phục vụ hệ thống. Nếu cùng một người tự viết, tự duyệt và tự thực thi mà không có kiểm soát bổ sung, lỗi cấu hình hoặc hiểu nhầm trong plan có thể đi thẳng vào production.

Phân chia vai trò tạo ra ba lớp kiểm soát:

1. **Chất lượng thay đổi:** người viết chịu trách nhiệm về cấu hình, mục đích và kiểm tra ban đầu.
2. **Đánh giá tác động:** người duyệt độc lập xem plan có thực hiện đúng ý định và có rủi ro ngoài dự kiến không.
3. **Quyền thực thi:** người hoặc pipeline được cấp credential phù hợp mới có thể thay đổi hạ tầng và state.

Các lớp này không chỉ là bước phê duyệt hành chính. Mỗi lớp cần có thông tin và quyền hạn đúng để thực hiện trách nhiệm. Người viết cần biết cấu trúc module và quy ước repository; người duyệt cần xem được plan cùng ngữ cảnh môi trường; executor cần dùng đúng artifact đã được chấp thuận và credential được kiểm soát.

## 2. Ba vai trò chính

### Người viết cấu hình (configuration author)

Người viết tạo hoặc chỉnh sửa HCL, module, biến, output, provider configuration và các tệp liên quan trong phạm vi thay đổi được giao.

Trách nhiệm chính:

- Làm rõ yêu cầu, phạm vi resource và môi trường bị ảnh hưởng.
- Viết cấu hình theo module interface, naming convention, tagging và policy của nhóm.
- Quản lý biến đầu vào, secret reference và provider alias đúng cách.
- Chạy các kiểm tra phù hợp như `terraform fmt`, `terraform validate` và kiểm thử module.
- Tạo pull request với mô tả mục tiêu, lý do, phạm vi, rủi ro và cách rollback.
- Giải thích các thay đổi resource, replacement và dependency mà tác giả dự kiến.
- Phản hồi review, cập nhật mã và yêu cầu tạo lại plan sau khi nội dung thay đổi.

Người viết không nên tự cấp cho mình quyền production rộng chỉ để tiện thử nghiệm. Việc viết mã và quyền thực thi là hai nhu cầu khác nhau. Tác giả có thể chạy plan trong môi trường phát triển hoặc pipeline có quyền đọc phù hợp, trong khi quyền apply production được giữ ở executor được kiểm soát.

### Người duyệt plan (plan reviewer)

Người duyệt kiểm tra kế hoạch mà Terraform tạo ra từ một commit, backend, workspace, provider và tập biến cụ thể. Họ đánh giá cả thay đổi HCL lẫn hành động mà Terraform dự định thực hiện.

Trách nhiệm chính:

- Xác nhận plan thuộc đúng repository, commit, backend, workspace, account/project và region.
- Đối chiếu plan với mục tiêu trong pull request.
- Kiểm tra số lượng resource tạo, cập nhật, thay thế và hủy.
- Tìm thay đổi nhạy cảm ở IAM, network, security group, encryption, database và storage.
- Điều tra drift, data source bị trì hoãn và giá trị unknown quan trọng.
- Đánh giá quota, capacity, chi phí, thời gian gián đoạn và phụ thuộc.
- Xác nhận artifact plan được bảo vệ và còn hợp lệ.
- Ghi nhận quyết định approve hoặc yêu cầu sửa với lý do cụ thể.

Reviewer cần có đủ ngữ cảnh để đánh giá plan nhưng không nhất thiết cần quyền apply. Trong nhiều tổ chức, reviewer cũng không cần quyền đọc raw state hoặc tải mọi artifact nhạy cảm; có thể dùng bản tóm tắt đã được làm sạch và một giao diện review được bảo vệ.

### Người thực thi (executor)

Executor là người hoặc pipeline được cấp quyền chạy `terraform apply` trên môi trường đích. Trong quy trình tự động, executor thường là job CI/CD chạy trên runner được bảo vệ, sử dụng service identity riêng.

Trách nhiệm chính:

- Xác nhận approval gate đã được đáp ứng.
- Lấy đúng saved plan đã được review và phê duyệt.
- Xác nhận commit, workspace, backend và môi trường khớp với plan.
- Dùng credential có quyền thay đổi cần thiết, ưu tiên credential ngắn hạn.
- Chạy apply trên đúng state và để backend thực hiện state locking.
- Theo dõi kết quả, diagnostic và trạng thái resource.
- Lưu log, artifact và bằng chứng thực thi theo chính sách.
- Báo cáo kết quả, thất bại hoặc thay đổi một phần cho nhóm liên quan.

Executor không tự ý chỉnh HCL, biến đầu vào hoặc plan sau khi được phê duyệt. Nếu phát hiện plan không còn phù hợp, cần dừng, tạo plan mới và đưa qua review lại.

## 3. Phân định trách nhiệm và quyền hạn

Bảng sau là mô hình tham khảo. Nhóm có thể điều chỉnh theo quy mô, mức rủi ro và hệ thống kiểm soát nội bộ.

| Hoạt động | Người viết | Người duyệt plan | Executor |
| --- | --- | --- | --- |
| Xác định yêu cầu và phạm vi | Chủ trì | Tham vấn | Được thông báo |
| Viết hoặc sửa HCL | Chịu trách nhiệm | Review | Không chỉnh sửa |
| Chạy fmt/validate và kiểm tra ban đầu | Thực hiện | Kiểm tra kết quả | Có thể kiểm tra lại trong pipeline |
| Tạo pull request | Thực hiện | Nhận yêu cầu review | Được thông báo |
| Tạo plan | Có thể khởi tạo qua pipeline | Xem và đánh giá | Không tự thay đổi artifact đã duyệt |
| Review plan | Cung cấp giải thích | Chịu trách nhiệm | Kiểm tra approval trước apply |
| Phê duyệt triển khai | Không tự phê duyệt thay đổi của mình nếu policy yêu cầu độc lập | Approve hoặc request changes | Chỉ thực thi khi đủ điều kiện |
| Apply production | Không mặc định có quyền | Không mặc định có quyền | Thực hiện bằng identity được cấp |
| Theo dõi sau apply | Hỗ trợ xác minh | Có thể kiểm tra kết quả | Báo cáo kết quả thực thi |

Nguyên tắc quan trọng là quyền được cấp theo nhiệm vụ. Người viết cần quyền commit vào nhánh làm việc; reviewer cần quyền đọc diff và plan; executor cần quyền ghi vào backend state và thay đổi tài nguyên ở phạm vi được giao. Không nên cấp quyền quản trị toàn bộ cloud account chỉ vì một người có nhiệm vụ review.

## 4. Quy trình từ thay đổi HCL đến apply

Một quy trình nhóm thường có các giai đoạn sau:

1. **Tạo nhánh thay đổi:** tác giả tạo branch riêng từ nhánh nền đã được bảo vệ.
2. **Viết cấu hình:** thay đổi HCL, biến, module hoặc policy theo yêu cầu.
3. **Kiểm tra ban đầu:** chạy định dạng, validate và các kiểm tra tự động không cần quyền production.
4. **Mở pull request:** mô tả mục tiêu, phạm vi, tác động dự kiến, rủi ro và phương án phục hồi.
5. **Review mã nguồn:** reviewer kiểm tra HCL, module interface, naming, security và khả năng bảo trì.
6. **Tạo plan:** pipeline chạy plan cho đúng commit và môi trường mục tiêu.
7. **Review plan:** người có thẩm quyền đối chiếu resource actions với yêu cầu và đánh giá rủi ro.
8. **Phê duyệt:** hệ thống ghi nhận người duyệt, commit và artifact được duyệt.
9. **Apply:** executor sử dụng đúng saved plan đã được phê duyệt.
10. **Xác minh sau triển khai:** kiểm tra state, output, health check, metric và trạng thái dịch vụ.
11. **Đóng thay đổi:** lưu bằng chứng, liên kết pull request với lần triển khai và ghi nhận vấn đề phát sinh.

```mermaid
flowchart TD
    A[Người viết tạo branch và sửa HCL] --> B[fmt, validate và kiểm tra tự động]
    B --> C[Pull request và review mã]
    C --> D[Pipeline tạo saved plan]
    D --> E[Người duyệt kiểm tra plan]
    E --> F{Được phê duyệt?}
    F -- Không --> G[Yêu cầu sửa hoặc đóng thay đổi]
    G --> A
    F -- Có --> H[Executor kiểm tra commit và artifact]
    H --> I[Apply saved plan]
    I --> J[Kiểm tra sau triển khai và lưu audit]
```

Nếu tác giả sửa HCL sau khi plan được tạo, plan cũ không còn đại diện cho nội dung mới. Pipeline cần tạo plan mới và reviewer phải đánh giá lại trước khi apply.

## 5. Review mã nguồn và review plan là hai việc khác nhau

Review mã nguồn trả lời câu hỏi: “Cấu hình này có được thiết kế đúng, dễ hiểu, an toàn và phù hợp quy ước không?” Review plan trả lời: “Với state, provider, biến và hạ tầng hiện tại, Terraform sẽ thực hiện thao tác gì?”

Một pull request có thể trông đơn giản nhưng plan cho thấy nhiều tác động:

- Một thay đổi thuộc tính buộc resource replacement.
- Provider mới đọc được drift và đề xuất khôi phục cấu hình.
- Một data source bị trì hoãn đến apply, làm output downstream unknown.
- Một alias provider trỏ nhầm account hoặc region.
- Một module-level `depends_on` khiến nhiều thao tác phải chờ.
- Một thay đổi module làm nhiều resource bị thay thế cùng lúc.

Ngược lại, một plan không có thay đổi chưa chứng minh mã nguồn tốt. Pull request vẫn cần review cấu trúc, quyền truy cập, secret handling, module interface và khả năng bảo trì.

Vì vậy, approval cho mã nguồn và approval cho plan nên được biểu diễn rõ ràng trong quy trình. Có thể cùng một người đảm nhiệm cả hai trong môi trường ít rủi ro nếu policy cho phép, nhưng với production quan trọng, nên có người độc lập xem plan sau khi pipeline tạo ra.

## 6. Checklist dành cho người viết cấu hình

Trước khi mở pull request, tác giả nên kiểm tra:

### Phạm vi và ý định

- Thay đổi giải quyết yêu cầu nào và thuộc môi trường nào?
- Resource, module, provider và state nào có thể bị ảnh hưởng?
- Có thay đổi nào ngoài phạm vi yêu cầu không?
- Có cần migration, backup, maintenance window hoặc phối hợp nhóm khác không?

### Chất lượng HCL

- Tên resource, biến, output và module có nhất quán không?
- Có thể dùng tham chiếu dữ liệu thay cho `depends_on` dư thừa không?
- Input/output module có phản ánh đúng hợp đồng dữ liệu không?
- `count` và `for_each` có khóa ổn định và biết được trong plan không?
- Provider alias có được gắn đúng cho resource và data source không?
- Lifecycle rule có phù hợp với uniqueness, quota và dependency không?

### Bảo mật

- Có secret hard-code hoặc ghi vào `.tfvars` được commit không?
- Biến và output nhạy cảm đã được đánh dấu phù hợp chưa?
- Có đưa dữ liệu nhạy cảm vào tag, tên resource hoặc log không?
- Provider identity có quyền tối thiểu và đúng môi trường không?

### Kiểm tra

```bash
terraform fmt -check -recursive
terraform init -lockfile=readonly
terraform validate
```

Các lệnh trên chỉ là kiểm tra cơ bản. Pipeline của dự án có thể bổ sung lint, static analysis, policy check, unit test hoặc kiểm thử module. Tác giả nên ghi rõ kiểm tra nào đã chạy và kiểm tra nào chưa thể thực hiện.

## 7. Checklist dành cho người duyệt plan

Reviewer nên bắt đầu bằng việc xác minh ngữ cảnh:

- Plan được tạo từ đúng commit và pull request chưa?
- Backend, state key, workspace và provider configuration có đúng môi trường không?
- Account/project, region và role có khớp mục tiêu không?
- Tệp biến và variable set có đúng phiên bản được dự kiến không?
- Provider lock file có nhất quán không?
- Plan có còn mới và chưa bị thay thế sau khi review không?

Sau đó đọc tác động:

| Hạng mục | Câu hỏi review |
| --- | --- |
| Create | Resource mới có đúng loại, tên, vùng, tài khoản và cấu hình không? |
| Update | Thuộc tính nào thay đổi tại chỗ? Có tác động runtime hoặc downtime không? |
| Replace | Vì sao phải thay thế? Tạo trước hay hủy trước? Có đủ tên, quota và capacity không? |
| Destroy | Resource nào bị hủy? Có chứa dữ liệu hoặc được hệ thống khác sử dụng không? |
| Drift | Có thay đổi ngoài Terraform không? Ai thực hiện và đã được chấp thuận chưa? |
| Unknown | Giá trị nào chưa biết đến apply? Có ảnh hưởng đến số lượng, địa chỉ hoặc quyền không? |
| Data source | Có bị trì hoãn do dependency hoặc provider target không? |
| Security | Có mở quyền, cổng mạng hoặc thay đổi encryption/secret không? |
| Cost/capacity | Có tăng chi phí, vượt quota hoặc cần capacity tạm thời không? |
| Dependency | Có dependency cycle hoặc `depends_on` quá rộng không? |

Reviewer nên yêu cầu tác giả giải thích các thay đổi không phù hợp với mục tiêu. Không approve chỉ dựa vào tổng kết “N to add, M to change, K to destroy”; phải đọc các resource quan trọng và thuộc tính có rủi ro.

## 8. Saved plan giúp executor thực thi đúng kế hoạch đã duyệt

Nếu executor chạy lại `terraform plan` hoặc `terraform apply` không kèm saved plan, kết quả có thể khác với plan mà reviewer đã xem do state, dữ liệu bên ngoài, biến đầu vào hoặc cấu hình đã thay đổi. Để liên kết review với execution, pipeline có thể lưu plan và apply đúng file đó.

Tạo saved plan:

```bash
terraform plan \
  -input=false \
  -var-file="production.tfvars" \
  -out="production.tfplan"
```

Xem plan trong môi trường được bảo vệ:

```bash
terraform show production.tfplan
```

Sau khi được phê duyệt, executor chạy:

```bash
terraform apply -input=false production.tfplan
```

Khi apply nhận saved plan, Terraform thực hiện kế hoạch đã lưu và không yêu cầu xác nhận tương tác như khi chạy apply không có plan file. Approval phải được thực hiện trước lệnh này.

### Gắn approval với đúng artifact

Một approval có ý nghĩa khi xác định được tối thiểu:

- Commit SHA hoặc revision của mã nguồn.
- Pull request hoặc change request liên quan.
- Backend và workspace mục tiêu.
- Provider version/lock file và bộ biến được sử dụng.
- Định danh artifact saved plan hoặc checksum của nó.
- Người duyệt và thời điểm phê duyệt.
- Executor và kết quả apply.

Nếu commit, biến, provider, workspace hoặc state thay đổi làm saved plan không còn hợp lệ, pipeline phải dừng và yêu cầu tạo plan mới. Plan mới cần được review và phê duyệt lại. Không cố áp dụng artifact cũ bằng cách bỏ qua kiểm tra bảo vệ.

### Bảo vệ saved plan

Saved plan có thể chứa giá trị nhạy cảm từ cấu hình, state và data source. Artifact cần được bảo vệ bằng quyền truy cập hạn chế, mã hóa khi lưu/truyền, thời gian lưu ngắn phù hợp và audit log. Không commit `.tfplan` vào Git hoặc đăng JSON plan thô vào pull request công khai.

Nếu reviewer dùng `terraform show -json` để policy engine phân tích, JSON cần được xử lý trong vùng bảo vệ. Chỉ xuất kết quả policy hoặc bản tóm tắt đã làm sạch; không in toàn bộ payload có thể chứa secret.

## 9. Phân quyền backend, provider và pipeline

Phân chia vai trò chỉ hiệu quả nếu quyền kỹ thuật phù hợp với trách nhiệm.

### Quyền của người viết

- Có quyền tạo branch và pull request.
- Có thể chạy kiểm tra cục bộ hoặc plan ở môi trường phát triển.
- Không cần quyền ghi state production nếu công việc không yêu cầu.
- Không lưu credential production lâu dài trên máy cá nhân.

### Quyền của người duyệt

- Có quyền đọc diff, kết quả kiểm tra và plan summary cần thiết.
- Có đủ ngữ cảnh để xác minh môi trường, provider target và rủi ro.
- Không mặc định có quyền apply hoặc sửa state.
- Quyền đọc raw plan/state cần được cấp riêng nếu review đòi hỏi và artifact chứa dữ liệu nhạy cảm.

### Quyền của executor

- Dùng service identity riêng cho từng môi trường hoặc phạm vi state.
- Có quyền đọc backend state, sử dụng state lock và ghi state khi apply.
- Có quyền thay đổi đúng nhóm resource cần quản lý, không mặc định là admin toàn tài khoản.
- Ưu tiên credential ngắn hạn, workload identity hoặc OIDC thay cho access key dài hạn.
- Chỉ chạy từ runner được bảo vệ và nhánh/revision đã được chấp thuận.

Backend cần hỗ trợ mã hóa, phân quyền, state locking, versioning hoặc backup theo yêu cầu vận hành. State và saved plan đều có thể chứa dữ liệu nhạy cảm; quyền truy cập phải được giới hạn. State locking ngăn các thao tác xung đột trên cùng state, nhưng không thay thế phê duyệt hay kiểm soát quyền apply.

## 10. Tổ chức pipeline CI/CD

Pipeline có thể tự động hóa các bước lặp lại để giảm lỗi thủ công. Một mô hình triển khai thường có hai giai đoạn logic:

**Giai đoạn kiểm tra và lập plan**

- Checkout đúng commit.
- Khởi tạo Terraform với lock file được giữ nguyên.
- Chạy fmt, validate và các kiểm tra policy.
- Chọn đúng backend, workspace và biến.
- Tạo saved plan.
- Sinh bản tóm tắt an toàn cho reviewer.
- Lưu artifact trong kho có kiểm soát.

**Giai đoạn apply**

- Xác nhận approval gate và revision.
- Lấy đúng saved plan artifact.
- Dùng executor identity có quyền ghi.
- Apply saved plan.
- Thu thập trạng thái và kết quả.
- Thực hiện post-deployment checks và lưu audit record.

Ví dụ lệnh cho giai đoạn plan:

```bash
terraform init -lockfile=readonly
terraform fmt -check -recursive
terraform validate
terraform plan -input=false -out=production.tfplan
```

Ví dụ giai đoạn apply sau approval:

```bash
terraform apply -input=false production.tfplan
```

Đây là chuỗi lệnh minh họa, không phải pipeline hoàn chỉnh. Hệ thống CI cần bảo đảm artifact được truyền an toàn giữa hai giai đoạn, giữ đúng revision và không để job apply nhận một file plan khác với file reviewer đã phê duyệt.

### Tách quyền plan và apply

Plan thường cần quyền đọc state và truy vấn tài nguyên qua provider. Apply cần thêm quyền tạo, cập nhật hoặc xóa resource. Có thể dùng identity khác nhau cho hai giai đoạn:

- Plan identity: quyền đọc/describe cần thiết và quyền truy cập state theo chính sách.
- Apply identity: quyền ghi đúng phạm vi resource cùng quyền cập nhật state.

Một số provider hoặc data source có thể cần quyền đọc bổ sung khi plan. Hãy cấp theo yêu cầu thực tế của cấu hình, không cấp quyền ghi rộng chỉ để plan chạy thành công.

## 11. State locking và triển khai đồng thời

Khi nhiều người hoặc pipeline làm việc trên cùng state, backend locking giúp ngăn các thao tác Terraform xung đột. Nếu một apply đang giữ lock, một tiến trình khác có thể phải chờ hoặc thất bại theo cấu hình timeout.

Ví dụ:

```bash
terraform plan -lock-timeout=5m
```

Không dùng `-lock=false` như giải pháp thông thường khi gặp lock. Tắt lock có thể cho phép hai tiến trình thao tác đồng thời trên cùng state và làm state không nhất quán.

State lock không phải hàng đợi phê duyệt. Nó không chứng minh plan đã được review, cũng không ngăn người có credential trực tiếp gọi API cloud. Cần kết hợp branch protection, approval gate, backend permission và quy trình incident.

### Hai pull request cùng thay đổi một state

Giả sử PR A và PR B cùng tạo plan từ một state ban đầu. PR A được apply trước và cập nhật state. Saved plan của PR B có thể không còn hợp lệ vì state đã thay đổi. Pipeline phải yêu cầu PR B tạo plan mới, review lại và phê duyệt lại.

Không nên apply plan B cũ bằng cách tắt lock hoặc bỏ qua stale plan check. Việc tạo plan mới có thể làm xuất hiện thay đổi bổ sung do PR A đã triển khai; reviewer cần xem lại toàn bộ diff mới.

## 12. Xử lý thay đổi sau khi review và các trường hợp ngoại lệ

### Tác giả sửa mã sau khi plan được duyệt

Mọi sửa đổi có thể ảnh hưởng đến plan. Pipeline phải gắn plan với commit cụ thể. Khi commit thay đổi, approval cũ không tự động áp dụng cho nội dung mới; tạo plan mới và yêu cầu review lại.

### Plan không còn hợp lệ

Nếu Terraform từ chối saved plan vì state đã thay đổi, hãy tạo plan mới. Xác minh nguyên nhân state thay đổi và kiểm tra các thao tác bổ sung. Không dùng `state push`, `-lock=false` hoặc thao tác thủ công để ép thực thi artifact cũ.

### Plan có drift ngoài dự kiến

Tạm dừng approval. Xác định ai hoặc hệ thống nào đã thay đổi resource, thay đổi có chủ đích không và có cần cập nhật HCL không. Nếu chỉ muốn ghi nhận trạng thái thực tế, review refresh-only plan riêng. Nếu cần đưa hạ tầng về cấu hình, review plan bình thường sau khi đã hiểu nguyên nhân drift.

### Thay đổi khẩn cấp (break-glass)

Trong incident, có thể cần quy trình khẩn cấp khác thời gian phê duyệt thông thường. Tuy vậy, cần xác định trước ai được kích hoạt quyền break-glass, phạm vi resource, thời hạn credential và cách ghi nhận hành động.

Quy trình tối thiểu nên gồm:

1. Ghi nhận incident, lý do và người chịu trách nhiệm.
2. Cấp credential tạm thời với phạm vi nhỏ nhất có thể.
3. Nếu thời gian cho phép, tạo và review plan trước apply.
4. Nếu phải thao tác trực tiếp, ghi lại lệnh, identity, resource ID và thời điểm.
5. Sau khi ổn định, đối soát state, import hoặc refresh nếu cần.
6. Tạo pull request đưa thay đổi thực tế về HCL.
7. Yêu cầu người độc lập review hậu kiểm và lưu bằng chứng.

Break-glass không nên trở thành con đường triển khai thông thường. Mọi ngoại lệ cần có thời hạn, lý do và hậu kiểm.

## 13. Ví dụ quy trình cho một thay đổi production

Giả sử nhóm cần đổi instance type cho một dịch vụ production. Người viết tạo branch, sửa biến môi trường hoặc input tương ứng và mở pull request. Pipeline chạy kiểm tra định dạng, validate và tạo saved plan từ commit của PR.

Plan cho thấy một instance được cập nhật tại chỗ, nhưng một instance khác cần replacement do thuộc tính thay đổi. Người duyệt kiểm tra:

- Instance replacement có nằm trong mục tiêu yêu cầu không?
- Có đủ quota và capacity để tạo bản mới không?
- Có cần `create_before_destroy` không và tên/địa chỉ có cho phép hai bản cùng tồn tại không?
- Load balancer, health check và ứng dụng có thể chuyển lưu lượng an toàn không?
- Plan có thay đổi IAM, security group hoặc storage ngoài dự kiến không?

Nếu plan hợp lệ, reviewer approve artifact gắn với commit SHA và môi trường production. Executor pipeline lấy đúng artifact, xác minh approval và apply bằng service identity. Sau apply, pipeline hoặc nhóm vận hành kiểm tra trạng thái instance, target health, metric lỗi và output Terraform.

Nếu tác giả sửa instance type sau approval hoặc một pipeline khác cập nhật cùng state trước khi apply, saved plan cũ không được dùng tiếp. Pipeline tạo plan mới và quay lại bước review.

## 14. Mẫu nội dung pull request và approval record

Pull request nên cung cấp thông tin đủ để reviewer hiểu thay đổi trước khi xem plan.

**Mẫu pull request:**

```markdown
## Mục tiêu
- Mô tả yêu cầu hoặc vấn đề cần giải quyết.

## Phạm vi
- Environment/workspace:
- Module/resource:
- Account/project/region:

## Thay đổi chính
- Các file hoặc module được sửa.
- Thay đổi provider, variable hoặc dependency nếu có.

## Tác động dự kiến
- Resource create/update/replace/destroy:
- Downtime hoặc ảnh hưởng dịch vụ:
- Quota, capacity và chi phí:

## Bảo mật
- Secret hoặc quyền IAM/network có thay đổi không?
- Artifact plan được lưu ở đâu và ai có quyền đọc?

## Kiểm tra
- fmt:
- validate:
- plan artifact/revision:
- policy checks:

## Phục hồi
- Cách rollback hoặc khôi phục nếu triển khai thất bại.
```

Approval record nên liên kết pull request, commit, plan artifact, workspace, reviewer, executor và kết quả apply. Không chỉ lưu một dòng “approved” không có tham chiếu tới artifact cụ thể.

## 15. Lỗi thường gặp khi phân chia vai trò

| Hiện tượng | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Tác giả tự approve thay đổi production | Branch protection hoặc approval rule chưa tách người viết và người duyệt. | Yêu cầu reviewer độc lập cho phạm vi production theo policy. |
| Reviewer chỉ đọc diff HCL | Quy trình không tạo hoặc không lưu plan. | Tạo plan cho đúng commit và yêu cầu review cả mã lẫn hành động. |
| Executor chạy plan mới tại thời điểm apply | Không dùng saved plan hoặc artifact không được gắn revision. | Apply đúng saved plan đã được duyệt; nếu stale thì tạo plan mới và review lại. |
| Pipeline dùng nhầm workspace | Workspace được chọn thủ công hoặc biến môi trường không nhất quán. | Xác minh backend/workspace trong job và đưa thông tin này vào approval record. |
| Plan artifact bị lộ | Artifact store hoặc JSON plan có quyền truy cập quá rộng. | Giới hạn quyền, mã hóa, retention và chỉ xuất summary đã làm sạch. |
| Hai pipeline thay đổi cùng state | Không có coordination hoặc xử lý stale plan. | Dùng backend locking, kiểm tra plan validity và tạo lại plan sau khi state đổi. |
| Reviewer có quyền apply không cần thiết | Quyền IAM gộp theo vai trò rộng. | Tách read/review và write/apply identity, cấp quyền tối thiểu. |
| Thay đổi khẩn cấp không được ghi nhận | Break-glass không có audit và hậu kiểm. | Ghi incident, identity, lệnh, resource ID và tạo PR đồng bộ HCL sau đó. |

## 16. Quy trình vận hành nhóm đề xuất

1. Tổ chức repository theo module và môi trường với quy ước ownership rõ ràng.
2. Bảo vệ nhánh chính, yêu cầu pull request và các kiểm tra tự động trước merge.
3. Quy định ai được viết, ai được review và ai được apply cho từng môi trường.
4. Tạo plan tự động từ commit và input đã xác định; lưu artifact có kiểm soát.
5. Yêu cầu reviewer độc lập xem plan có replacement, destroy, quyền nhạy cảm hoặc tác động production.
6. Gắn approval với commit, workspace và saved plan cụ thể.
7. Dùng executor identity riêng, credential ngắn hạn và backend state locking.
8. Apply đúng saved plan; nếu state hoặc cấu hình đổi thì tạo plan mới và review lại.
9. Kiểm tra health, metric, state và kết quả sau triển khai.
10. Lưu audit record và cập nhật runbook sau các thay đổi quan trọng hoặc ngoại lệ.

## 17. Checklist tổng hợp

**Người viết cấu hình**

- Yêu cầu và phạm vi thay đổi đã rõ chưa?
- HCL, module interface, provider và dependency có đúng thiết kế không?
- Secret và credential có được xử lý an toàn không?
- Kiểm tra ban đầu đã chạy và kết quả được ghi trong PR chưa?
- Tác động dự kiến, rủi ro và cách phục hồi đã được mô tả chưa?

**Người duyệt plan**

- Plan có thuộc đúng commit, backend, workspace và account không?
- Resource actions có khớp mục tiêu PR không?
- Replacement, destroy, drift và unknown values đã được giải thích chưa?
- IAM, network, encryption, dữ liệu và chi phí có thay đổi ngoài dự kiến không?
- Saved plan có được bảo vệ và còn hợp lệ không?
- Approval có được gắn với artifact cụ thể không?

**Executor**

- Approval gate và branch/revision đã hợp lệ chưa?
- Artifact plan có đúng checksum hoặc định danh đã được duyệt không?
- Credential có đúng môi trường và quyền tối thiểu không?
- Backend lock có được sử dụng không?
- Apply có hoàn tất và state có được cập nhật không?
- Health check, metric và kết quả sau triển khai đã được kiểm tra chưa?
- Log và audit record đã được lưu đúng chính sách chưa?

## Kết luận

Phân chia người viết cấu hình, người duyệt plan và người thực thi tạo ra quy trình kiểm soát thay đổi Terraform có thể truy vết. Người viết chịu trách nhiệm về HCL và ý định; reviewer độc lập đánh giá hành động thực tế trong plan; executor dùng identity được cấp để apply đúng saved plan đã phê duyệt. Khi kết hợp branch protection, least privilege, state locking, artifact bảo mật và hậu kiểm, nhóm giảm nguy cơ triển khai nhầm môi trường, thay đổi ngoài dự kiến hoặc mất dấu trách nhiệm khi vận hành hạ tầng.
