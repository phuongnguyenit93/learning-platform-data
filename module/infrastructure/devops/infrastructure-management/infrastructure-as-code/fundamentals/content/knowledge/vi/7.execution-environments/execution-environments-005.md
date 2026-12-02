# Quyền đọc phục vụ xem trước và quyền ghi phục vụ áp dụng

Trong quy trình Infrastructure as Code (IaC), xem trước thay đổi và áp dụng thay đổi là hai hoạt động có mức tác động khác nhau. Khi xem trước, người thực hiện cần đọc cấu hình, state và thông tin tài nguyên hiện tại để tạo kế hoạch. Khi áp dụng, công cụ có thể tạo, sửa, thay thế hoặc xóa tài nguyên trên môi trường đích.

Vì vậy, môi trường thực thi nên tách danh tính và quyền hạn cho bước preview/plan với bước apply. Bước xem trước thường dùng quyền đọc đối với tài nguyên cloud; bước áp dụng dùng quyền ghi đúng phạm vi thay đổi đã được phê duyệt. Việc phân tách này giảm khả năng một pull request hoặc một job kiểm tra vô tình thay đổi hạ tầng, đồng thời giúp kiểm soát rõ ai có thể thực hiện hành động gây tác động.

## 1. Phân biệt xem trước và áp dụng

**Xem trước (preview/plan)** là quá trình tính toán những thay đổi công cụ dự kiến thực hiện khi so sánh cấu hình khai báo với state và dữ liệu đọc từ nền tảng. Với Terraform, lệnh `terraform plan` thường:

- Đọc cấu hình và các biến đầu vào.
- Đọc state hiện tại từ backend.
- Gọi provider để làm mới thông tin tài nguyên và đọc data source cần thiết.
- So sánh trạng thái đã biết với trạng thái mong muốn.
- Tạo danh sách hành động dự kiến như tạo mới, cập nhật tại chỗ, thay thế hoặc xóa.
- Có thể lưu kế hoạch thành file để người khác xem xét và job apply sử dụng sau đó.

**Áp dụng (apply)** là bước thực thi các hành động trong kế hoạch. Công cụ gọi API của nhà cung cấp để thay đổi tài nguyên, chờ các thao tác hoàn tất, đọc lại thông tin cần thiết và cập nhật state. Tùy thay đổi, apply có thể tạo tài nguyên mới, sửa cấu hình, thay thế máy chủ, cập nhật quyền hoặc xóa tài nguyên.

| Hoạt động | Mục tiêu | Quyền trên tài nguyên đích |
|---|---|---|
| Preview/plan | Hiểu tác động dự kiến | Chủ yếu quyền đọc và liệt kê tài nguyên, đọc metadata và truy vấn trạng thái |
| Apply | Thực hiện kế hoạch đã duyệt | Quyền đọc và các quyền tạo, cập nhật, thay thế hoặc xóa cần thiết |
| Xác minh sau apply | Xác nhận kết quả | Thường quyền đọc trạng thái, kiểm tra dịch vụ và telemetry |

Quyền đọc và quyền ghi ở đây nói về API quản lý tài nguyên. Một lệnh plan vẫn có thể cần quyền ghi ở backend để lấy hoặc giải phóng khóa state. Cần tách riêng quyền backend khỏi quyền thay đổi tài nguyên cloud để hiểu đúng mức quyền thực tế.

## 2. Những quyền cần có khi chạy preview/plan

Một job plan cần đủ quyền để đọc dữ liệu cần thiết và tính toán kế hoạch. Tùy provider và loại tài nguyên, các quyền đọc có thể bao gồm:

- Liệt kê tài nguyên trong project, subscription, account hoặc region được phép.
- Đọc thuộc tính máy ảo, mạng, subnet, firewall, database, storage và load balancer.
- Đọc metadata, trạng thái, tag, phiên bản và các quan hệ phụ thuộc.
- Đọc thông tin IAM hoặc policy để đánh giá cấu hình hiện tại khi plan cần.
- Đọc data source và các thông tin nền tảng được tham chiếu trong cấu hình.
- Đọc state từ backend và truy cập thông tin xác thực cần thiết cho provider.

Không phải mọi tài nguyên đều dùng cùng một tập quyền. Ví dụ, plan cho mạng có thể cần quyền mô tả VPC, subnet và route; plan cho IAM có thể cần quyền đọc role, policy và trust relationship. Cần xác định quyền dựa trên các API thực sự được provider gọi, không cấp quyền quản trị rộng chỉ để tránh lỗi thiếu quyền.

### Quyền đọc không đồng nghĩa với không có tác dụng phụ

Plan thường không thực hiện thay đổi tài nguyên được quản lý, nhưng không nên coi toàn bộ quá trình preview là hoàn toàn không có ghi hoặc không có tác dụng phụ:

- Backend có hỗ trợ locking có thể cần ghi một lock record khi plan bắt đầu và xóa lock record khi kết thúc.
- Provider hoặc data source có thể gọi API đọc, tạo tải truy vấn hoặc phát sinh chi phí theo cách tính của nền tảng.
- Một số data source bên ngoài hoặc chương trình được gọi từ cấu hình có thể thực thi lệnh trên runner. Nếu mã đó có tác dụng phụ, quyền cloud chỉ đọc không ngăn được thay đổi cục bộ hoặc thay đổi ở hệ thống khác.
- Plugin, provider và script là mã thực thi trong môi trường pipeline; cần kiểm soát nguồn gốc và phiên bản của chúng.

Do đó, job plan cần dùng mã đã được kiểm tra, chạy trong runner được kiểm soát và chỉ cấp credential cần thiết. Với pull request từ fork hoặc nguồn chưa tin cậy, không nên tự động cấp bí mật hay credential cloud có quyền truy cập môi trường nhạy cảm.

## 3. Những quyền cần có khi chạy apply

Apply cần các quyền để thực hiện chính xác các hành động trong plan. Một thay đổi có thể cần nhiều nhóm quyền khác nhau:

| Loại thay đổi | Quyền có thể cần |
|---|---|
| Tạo mạng và subnet | Tạo mạng, subnet, route, association và các thành phần liên quan |
| Cập nhật security group/firewall | Đọc và sửa rule trong phạm vi được phép |
| Tạo máy chủ | Tạo instance, gắn network interface, volume, profile hoặc role |
| Cập nhật máy chủ | Sửa thuộc tính được provider hỗ trợ; có thể cần quyền thay thế hoặc tạo lại |
| Quản lý danh tính | Tạo hoặc cập nhật role, policy và trust relationship được cho phép |
| Xóa tài nguyên | Xóa đúng loại tài nguyên và phạm vi đã được phê duyệt |
| Cập nhật dịch vụ dữ liệu | Sửa cấu hình database, storage hoặc backup policy theo kế hoạch |

Quyền apply cần tuân theo nguyên tắc quyền tối thiểu:

- Giới hạn theo account, project, subscription, region và resource group.
- Chỉ cho phép các hành động mà workload IaC thực sự cần.
- Tách quyền production khỏi dev và staging.
- Tách danh tính plan khỏi danh tính apply.
- Hạn chế quyền tạo hoặc sửa IAM, policy, key và trust relationship ở mức cần thiết; đây thường là nhóm quyền có tác động lớn.
- Không dùng credential quản trị toàn tổ chức cho mọi pipeline.
- Ưu tiên credential ngắn hạn hoặc workload identity thay cho access key dài hạn.

Không nên suy ra quyền apply chỉ từ tên tài nguyên. Một thay đổi thuộc tính có thể khiến provider thay thế toàn bộ tài nguyên; vì thế, plan có thể cần quyền tạo và xóa dù yêu cầu ban đầu chỉ là “cập nhật cấu hình”. Người rà soát phải đọc hành động cụ thể trước khi phê duyệt.

## 4. Phân biệt quyền provider và quyền state backend

Một pipeline Terraform thường tương tác với ít nhất hai vùng bảo vệ độc lập:

1. **Provider credentials:** quyền gọi API cloud hoặc dịch vụ đích để đọc và thay đổi tài nguyên.
2. **Backend credentials:** quyền đọc, ghi và khóa state trong nơi lưu trữ từ xa.

Hai loại quyền này có mục đích khác nhau. Job plan có thể chỉ cần quyền đọc tài nguyên cloud nhưng vẫn cần quyền tạo/xóa lock record ở backend. Job apply cần quyền cập nhật state sau khi thay đổi tài nguyên. Nếu state không thể ghi sau khi tài nguyên đã thay đổi, trạng thái thực tế và state có thể mất đồng bộ.

| Tác vụ | Provider/API tài nguyên | State backend |
|---|---|---|
| Plan | Đọc thông tin tài nguyên và data source | Đọc state; có thể tạo/xóa lock |
| Apply | Đọc và thay đổi tài nguyên theo plan | Đọc state, khóa và ghi state mới |
| Xác minh | Đọc tài nguyên và trạng thái dịch vụ | Thường không cần ghi state; chỉ truy cập khi cần đối chiếu |

Backend nên có kiểm soát truy cập riêng, mã hóa khi lưu và truyền, sao lưu, audit log và cơ chế khóa phù hợp. Không cấp quyền đọc state rộng cho người hoặc job không cần thiết, vì state có thể chứa giá trị nhạy cảm ngay cả khi đầu ra terminal đã che một số thuộc tính.

Không nên tắt state locking để xử lý lỗi quyền hoặc tránh chờ khóa. Hãy cấp đúng quyền lock/unlock cho backend và xử lý stale lock theo quy trình được kiểm soát. Chạy đồng thời nhiều apply trên cùng state mà không có khóa có thể làm mất tính nhất quán.

## 5. Tách danh tính trong CI/CD

Một thiết kế phổ biến sử dụng danh tính riêng cho các giai đoạn:

| Job | Danh tính | Quyền chính |
|---|---|---|
| Kiểm tra mã và policy tĩnh | Runner không có cloud credential hoặc quyền rất hạn chế | Đọc repository, chạy formatter/linter/scanner |
| Plan cho môi trường không nhạy cảm | Plan role | Đọc tài nguyên và state; quyền khóa backend cần thiết |
| Plan cho production | Production plan role | Đọc đúng tài nguyên production và state production; không có quyền thay đổi tài nguyên |
| Apply dev/staging | Apply role riêng theo môi trường | Thay đổi tài nguyên thuộc môi trường tương ứng và ghi state |
| Apply production | Production apply role | Quyền thay đổi giới hạn, chỉ cấp cho job sau phê duyệt |
| Xác minh | Verification role | Đọc trạng thái, gọi health check và truy vấn telemetry |

Danh tính riêng giúp audit log chỉ ra job nào đã đọc hoặc thay đổi tài nguyên. Khi pipeline dùng chung một credential cho tất cả bước, rất khó giới hạn tác động của job plan và khó chứng minh rằng bước apply đã được kiểm soát.

Với nền tảng hỗ trợ OIDC hoặc workload identity federation, CI/CD có thể nhận credential ngắn hạn dựa trên danh tính repository, branch, environment hoặc workflow. Điều kiện tin cậy nên giới hạn chặt nguồn phát hành token, chẳng hạn chỉ cho phép branch đã bảo vệ hoặc environment production đã được phê duyệt.

Nếu dùng access key tĩnh, cần lưu trong secret store của CI/CD, xoay vòng theo chính sách và không đưa vào file cấu hình, log hoặc artifact. Credential không được truyền từ job plan sang job apply dưới dạng chuỗi hoặc tệp có thể bị tải xuống bởi người không có quyền.

## 6. Quy trình preview, phê duyệt và apply

Một quy trình tham khảo cho Terraform:

```mermaid
flowchart TD
    A[Pull request] --> B[Lint, validate và policy check]
    B --> C[Plan role: đọc tài nguyên và state]
    C --> D[Tạo saved plan]
    D --> E[Rà soát diff và tác động]
    E --> F{Được phê duyệt?}
    F -- Không --> G[Yêu cầu chỉnh sửa]
    G --> A
    F -- Có --> H[Apply role: quyền ghi có giới hạn]
    H --> I[Apply đúng saved plan]
    I --> J[Xác minh tài nguyên và dịch vụ]
    J --> K[Ghi nhận kết quả]
```

Các bước cơ bản có thể dùng lệnh:

```bash
# Job preview/plan dùng danh tính chỉ đọc tài nguyên
terraform init
terraform validate
terraform plan -out=tfplan

# Người rà soát hoặc pipeline kiểm tra kế hoạch
terraform show tfplan

# Job apply chỉ chạy sau phê duyệt và dùng danh tính có quyền ghi
terraform apply tfplan
```

Đây là ví dụ lệnh; cách cấp credential cần được cấu hình riêng cho từng job. Không nên xuất credential plan thành biến có thể tái sử dụng cho apply. Apply phải dùng danh tính được cấp quyền ghi sau khi có phê duyệt hợp lệ.

### Giữ nguyên kế hoạch đã được phê duyệt

Nếu pipeline dùng saved plan, artifact cần được ràng buộc với:

- Commit SHA đã được review.
- Workspace hoặc state và môi trường đích.
- Phiên bản Terraform/OpenTofu và provider lock file.
- Biến đầu vào và các giá trị cấu hình đã dùng để tạo plan.
- Người hoặc quy tắc phê duyệt cùng thời điểm phê duyệt.

Job apply nên sử dụng đúng saved plan đã được duyệt. Nếu cấu hình, state hoặc đầu vào thay đổi khiến plan không còn hợp lệ, cần tạo plan mới và yêu cầu review lại. Không áp dụng một plan cũ chỉ vì plan đó từng được phê duyệt.

Saved plan có thể chứa dữ liệu nhạy cảm. Cần lưu nó trong artifact store có phân quyền, thời hạn lưu giữ và audit log; không commit vào Git, không đính kèm vào pull request công khai và không in toàn bộ nội dung nhạy cảm vào log.

## 7. Ví dụ về phạm vi quyền theo môi trường

Giả sử một nhóm có ba môi trường `dev`, `staging` và `production`. Có thể thiết kế quyền như sau:

| Danh tính | Dev | Staging | Production |
|---|---|---|---|
| Developer plan | Đọc tài nguyên, đọc state và khóa backend theo nhu cầu | Đọc tài nguyên được phép | Không có quyền truy cập hoặc chỉ đọc theo yêu cầu cụ thể |
| CI plan | Đọc tài nguyên và state | Đọc tài nguyên và state | Đọc tài nguyên và state bằng production plan role |
| CI apply | Ghi tài nguyên dev, ghi state dev | Ghi tài nguyên staging, ghi state staging | Không tự động dùng quyền production |
| Production apply job | Không cần | Không cần | Chỉ được cấp sau phê duyệt, quyền ghi giới hạn và ghi state production |
| Auditor | Đọc log và bằng chứng theo phạm vi | Đọc log và bằng chứng theo phạm vi | Đọc audit log và báo cáo, không có quyền apply |

Các role có thể dùng cùng một mẫu policy nhưng phải được giới hạn theo tài khoản hoặc resource group tương ứng. Không nên để biến `environment=production` trong pipeline là điều kiện duy nhất quyết định quyền; quyền thực tế phải được giới hạn ở phía IAM/cloud và trust policy.

## 8. Kiểm soát pull request và nguồn mã chưa tin cậy

Job plan thường chạy khi có pull request, nhưng mã trong pull request có thể thay đổi workflow, provider, data source hoặc script. Vì vậy, cấp quyền đọc production cho mọi pull request cũng cần được cân nhắc.

Một số nguyên tắc an toàn:

- Với pull request từ fork hoặc contributor chưa tin cậy, chạy formatter, lint, validate và policy tĩnh mà không cấp cloud secret.
- Chỉ chạy plan có credential khi nguồn mã, workflow và người gửi đáp ứng điều kiện tin cậy của tổ chức.
- Dùng runner tách biệt hoặc môi trường thực thi dùng một lần cho job có quyền truy cập state hay cloud.
- Hạn chế quyền đọc production nếu không cần thiết; có thể dùng môi trường kiểm thử hoặc dữ liệu mô phỏng cho bước kiểm tra ban đầu.
- Bảo vệ workflow file, action/plugin, provider và script được gọi trong job.
- Không cho phép artifact hoặc output do mã chưa tin cậy tạo ra tự động đi vào job apply có quyền cao mà không xác minh nguồn gốc.

Quyền đọc vẫn có thể tiết lộ thông tin nhạy cảm: metadata tài nguyên, tên nội bộ, cấu hình mạng, policy, tag và một số thuộc tính dịch vụ. Do đó, read-only không đồng nghĩa với quyền công khai. Cần giới hạn ai được xem kết quả plan, log và state.

## 9. Xác minh và audit sau apply

Sau khi apply, nên dùng danh tính xác minh có quyền đọc để kiểm tra:

- Tài nguyên đã tồn tại hoặc được cập nhật trong đúng account, project, region và môi trường.
- Các thuộc tính quan trọng khớp với yêu cầu và plan được duyệt.
- Không có thay đổi ngoài phạm vi hoặc tài nguyên bị xóa ngoài dự kiến.
- State đã được ghi thành công và có thể đọc lại.
- Health check, smoke test, log, metric và cảnh báo cho thấy dịch vụ hoạt động bình thường.
- Audit log liên kết được hành động với danh tính apply, pipeline run, commit và thời điểm thực thi.

Danh tính xác minh chỉ cần quyền đọc và truy vấn dịch vụ cần thiết. Không dùng role apply chỉ để xem kết quả sau triển khai. Nếu xác minh phát hiện sai lệch, hãy tạo yêu cầu sửa đổi và plan mới theo quy trình; không tự cấp thêm quyền cho job chỉ vì lần apply trước thất bại.

## 10. Những lỗi thường gặp khi phân quyền preview và apply

| Lỗi | Hệ quả | Cách khắc phục |
|---|---|---|
| Dùng một role có quyền ghi cho cả plan và apply | Job preview hoặc mã pull request có thể thay đổi hạ tầng | Tách plan role và apply role |
| Cho rằng plan không cần quyền backend ghi | Plan thất bại khi backend cần tạo/xóa lock | Cấp riêng quyền locking tối thiểu cho backend |
| Dùng role quản trị toàn tài khoản để tránh lỗi thiếu quyền | Phạm vi tác động quá lớn nếu pipeline bị xâm nhập | Xác định API cần thiết và giới hạn theo resource/environment |
| Dùng chung credential giữa dev và production | Lỗi hoặc mã độc ở dev có thể tác động production | Tách danh tính và trust policy theo môi trường |
| Apply tạo plan mới sau phê duyệt mà không review lại | Hành động thực tế có thể khác kế hoạch đã duyệt | Apply đúng saved plan hoặc yêu cầu phê duyệt lại |
| Lưu saved plan trong artifact công khai | Lộ thông tin nhạy cảm | Bảo vệ artifact và giới hạn thời gian truy cập |
| Chạy plan từ pull request chưa tin cậy với credential cloud | Mã độc có thể lấy thông tin hoặc gọi API đọc | Không cấp secret; dùng runner và luồng tin cậy |
| Tắt state locking để pipeline chạy song song | Có thể ghi đè hoặc làm hỏng state | Dùng locking và điều phối concurrency |
| Dùng apply role để kiểm tra sau triển khai | Quyền không cần thiết được sử dụng rộng rãi | Tạo verification role chỉ đọc |

## 11. Danh sách kiểm tra thiết kế quyền

- [ ] Plan và apply dùng danh tính riêng.
- [ ] Plan chỉ có quyền đọc tài nguyên đích và quyền backend cần thiết để đọc/locking state.
- [ ] Apply chỉ có quyền thay đổi tài nguyên thuộc môi trường được giao.
- [ ] Provider credentials và backend credentials được quản lý tách biệt.
- [ ] State backend có phân quyền, mã hóa, audit log, backup và locking.
- [ ] Production apply cần phê duyệt và được giới hạn bằng IAM/environment protection.
- [ ] Credential ngắn hạn được ưu tiên; bí mật không xuất hiện trong log hoặc repository.
- [ ] Saved plan gắn với commit, state, môi trường và phiên bản công cụ đã review.
- [ ] Pull request chưa tin cậy không được nhận credential nhạy cảm.
- [ ] Bước xác minh sau apply dùng quyền đọc và ghi nhận bằng chứng.

Phân tách quyền đọc phục vụ xem trước và quyền ghi phục vụ áp dụng giúp quy trình IaC dễ kiểm soát hơn. Khi danh tính, quyền provider, quyền backend và artifact kế hoạch được quản lý riêng, nhóm có thể cho phép nhiều người xem xét thay đổi trong khi chỉ job đã được phê duyệt mới có khả năng tác động đến hạ tầng.
