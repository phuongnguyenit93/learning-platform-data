# Ngăn chạy đồng thời bằng khóa state và điều phối pipeline

Khi nhiều người hoặc nhiều pipeline cùng chạy Terraform trên một state, các thao tác có thể xung đột. Hai job cùng lập kế hoạch từ một phiên bản state cũ, một job apply trong khi job khác đang cập nhật state, hoặc hai pipeline cùng triển khai một root module có thể tạo ra kết quả khó dự đoán. Terraform dùng state locking để bảo vệ các thao tác trên cùng state khi backend hỗ trợ khóa. CI/CD cần bổ sung cơ chế điều phối để các job được xếp hàng theo đúng phạm vi state.

Trong module **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM**, state là nguồn ghi nhận quan hệ giữa resource address và tài nguyên thực tế. Bài học này trình bày state lock hoạt động ra sao, phạm vi mà khóa bảo vệ, cách cấu hình thời gian chờ, xử lý stale lock, thiết kế concurrency group và tổ chức pipeline plan/apply để tránh hai lần triển khai cạnh tranh.

## Mục tiêu

Sau bài học, người học có thể:

- Giải thích race condition có thể xảy ra khi nhiều Terraform process dùng chung state.
- Mô tả state locking và điều kiện backend cần hỗ trợ khóa.
- Xác định phạm vi khóa theo backend, state key và workspace.
- Phân biệt state lock với CI concurrency, provider parallelism và cloud resource lock.
- Dùng `-lock-timeout` để chờ khóa theo thời gian có giới hạn.
- Nhận diện và xử lý stale lock đúng quy trình; hiểu rủi ro của `force-unlock` và `-lock=false`.
- Thiết kế pipeline group theo state identity để serialize các thao tác cạnh tranh.
- Cho phép triển khai song song các state độc lập nhưng kiểm soát dependency dùng chung.
- Tổ chức plan, approval và apply để tránh dùng saved plan lỗi thời.

## 1. Vì sao cần ngăn chạy đồng thời?

State chứa thông tin Terraform dùng để biết resource nào đang được quản lý, ID thực tế và các thuộc tính gần nhất mà provider đã ghi nhận. Nếu hai tiến trình cùng đọc một state rồi cập nhật theo những giả định khác nhau, chúng có thể tạo ra race condition.

Ví dụ:

1. Pipeline A đọc state phiên bản 10 và lập plan.
2. Pipeline B cũng đọc state phiên bản 10.
3. Pipeline A apply, tạo resource mới và ghi state phiên bản 11.
4. Pipeline B tiếp tục dựa trên plan được tạo từ state phiên bản 10.
5. Nếu không có cơ chế khóa và kiểm tra tính hợp lệ, B có thể cố ghi dữ liệu không còn phù hợp hoặc gặp lỗi khi state đã thay đổi.

Các hậu quả có thể gồm:

- State bị ghi đè hoặc mất cập nhật nếu backend/tooling không bảo vệ đúng.
- Plan không còn phản ánh state mới nhất.
- Hai job cùng tạo hoặc thay thế một tài nguyên.
- Một job xóa resource mà job khác vừa thay đổi.
- Pipeline thất bại giữa chừng và để lại trạng thái cần điều tra.
- Người vận hành khó xác định job nào là owner của lần thay đổi.

State locking và pipeline orchestration giảm nguy cơ các tiến trình cạnh tranh trên cùng state.

## 2. State lock bảo vệ điều gì?

State lock là cơ chế phối hợp truy cập state được backend hỗ trợ. Khi một Terraform operation cần khóa, Terraform yêu cầu backend cấp lock trước khi thực hiện phần công việc liên quan. Nếu một tiến trình khác đang giữ lock, tiến trình mới thường phải chờ hoặc kết thúc với lỗi lock contention.

Lock giúp ngăn nhiều Terraform process cùng lúc thực hiện các thao tác có thể ghi hoặc cập nhật state của cùng một state identity.

Điểm cần nhớ:

- Lock gắn với một state cụ thể, không phải toàn bộ repository.
- Lock được cấp và giải phóng theo vòng đời operation.
- Backend phải hỗ trợ locking thì Terraform mới có thể dùng cơ chế này.
- Lock không thay thế backup, versioning hoặc kiểm soát quyền truy cập state.
- Lock không khóa trực tiếp cloud API hoặc ngăn operator thay đổi tài nguyên ngoài Terraform.

Terraform tự động sử dụng state locking cho các operation cần khóa khi backend hỗ trợ. Người vận hành không cần tự tạo một lock file thủ công cho mỗi lần chạy.

## 3. Backend quyết định cơ chế locking

Terraform backend chịu trách nhiệm lưu state và, nếu hỗ trợ, phối hợp locking giữa các client. Cơ chế triển khai tùy backend:

- Một số backend dùng lock object hoặc lock file riêng.
- Một số backend dùng lease hoặc primitive khóa của hệ thống lưu trữ.
- HCP Terraform/Terraform Enterprise điều phối run và state trong workspace.
- Một số backend local hoặc backend không hỗ trợ locking không cung cấp cùng mức bảo vệ khi nhiều máy truy cập.

Không được giả định mọi backend đều có locking. Trước khi thiết kế pipeline, hãy kiểm tra tài liệu backend và xác nhận cơ chế khóa đang bật trong cấu hình thực tế.

Với backend remote, quyền truy cập state và lock metadata phải được cấp riêng cho identity chạy Terraform. Nếu pipeline có quyền đọc/ghi state nhưng không có quyền tạo hoặc cập nhật lock metadata, operation có thể thất bại.

## 4. Phạm vi của lock: backend, key và workspace

Để điều phối chính xác, cần xác định state identity. Thông thường, state identity được xác định bởi backend configuration và vị trí state cụ thể, chẳng hạn bucket/container, key/path và workspace.

Ví dụ một nhóm root module có các state:

| Root module | Backend key | Workspace | Phạm vi điều phối |
| --- | --- | --- | --- |
| `network-dev` | `terraform/network/dev.tfstate` | `default` | Một nhóm lock riêng |
| `network-prod` | `terraform/network/prod.tfstate` | `default` | Một nhóm lock riêng |
| `application-prod` | `terraform/application/prod.tfstate` | `default` | Một nhóm lock riêng |

Pipeline cần dùng cùng concurrency key cho mọi job có thể truy cập cùng state identity. Nếu key chỉ dựa trên tên repository, các môi trường độc lập có thể bị serialize không cần thiết. Nếu key chỉ dựa trên tên môi trường mà bỏ qua state path, các state khác nhau trong cùng môi trường có thể bị xếp chung hoặc state giống nhau có thể bị bỏ sót.

Hãy xây concurrency key từ các thành phần xác định state, ví dụ:

```text
<backend-id>/<state-key>/<workspace>
```

Không đưa secret hoặc credential vào concurrency key. Dùng định danh logic ổn định và không nhạy cảm.

## 5. Một state chỉ nên có một thao tác ghi tại một thời điểm

Đối với cùng state, các thao tác plan/apply có thể cạnh tranh lock. Backend locking giúp Terraform không đồng thời tiến hành những operation cần khóa. Pipeline orchestration nên bổ sung hàng đợi rõ ràng để người vận hành biết job nào đang chạy và job nào đang chờ.

Ví dụ:

```text
State: production/network

Job A: apply commit 1  -> RUNNING
Job B: apply commit 2  -> QUEUED
Job C: plan commit 3   -> QUEUED hoặc chạy sau theo policy
```

Khi A kết thúc, pipeline có thể cho B chạy. Tuy nhiên, plan của B hoặc C được tạo trước khi A apply có thể đã cũ. Vì vậy, job được chạy sau cần tạo plan mới từ state hiện tại thay vì mặc định dùng plan đã tạo trước đó.

State lock thường chỉ được giữ trong thời gian Terraform operation thực hiện, không nên giữ xuyên suốt thời gian con người chờ approval. Pipeline queue và state lock là hai lớp khác nhau: queue điều phối thứ tự job; backend lock bảo vệ state trong operation thực tế.

## 6. Lock trong plan và apply

`terraform plan` thông thường cũng sử dụng state lock khi backend hỗ trợ, vì plan có thể cần đọc state và thực hiện refresh. Lock được giải phóng khi operation kết thúc.

Khi tạo saved plan:

```bash
terraform plan -out=production.tfplan
```

Terraform không giữ state lock trong suốt thời gian reviewer xem plan. Khi apply saved plan:

```bash
terraform apply production.tfplan
```

Terraform sẽ lấy lock phù hợp trong quá trình apply. Nếu state đã thay đổi kể từ lúc plan được tạo, saved plan có thể không còn hợp lệ và Terraform có thể từ chối apply. Pipeline cần tạo plan mới sau khi xử lý state change thay vì cố vượt qua kiểm tra.

Không nhầm việc saved plan tồn tại với việc state đang bị khóa. Artifact plan là kết quả tính toán được lưu; lock là cơ chế đồng bộ tạm thời của backend.

## 7. Chờ lock bằng -lock-timeout

Nếu state đang được một operation khác sử dụng, Terraform có thể chờ một khoảng thời gian trước khi báo lỗi. Dùng `-lock-timeout` để chỉ định thời gian chờ:

```bash
terraform plan -lock-timeout=5m
terraform apply -lock-timeout=5m
```

Giá trị `5m` là ví dụ; có thể chọn khoảng thời gian phù hợp với thời lượng operation và SLA pipeline.

`-lock-timeout` hữu ích khi:

- Một apply khác đang chạy và dự kiến sớm hoàn tất.
- Pipeline có nhiều job cùng state nhưng backend lock vẫn là lớp bảo vệ cuối.
- Một operation ngắn cần được xếp hàng thay vì fail ngay lập tức.

Nó không:

- Tạo thêm lock hoặc tăng quyền của pipeline.
- Giải phóng lock đang bị giữ.
- Bảo đảm job sẽ thành công sau khi hết thời gian chờ.
- Thay thế concurrency group hoặc queue của CI/CD.

Nếu lock bị giữ lâu bất thường, hãy điều tra job owner trước khi tăng timeout vô hạn.

## 8. Vì sao không nên dùng -lock=false?

`-lock=false` yêu cầu Terraform bỏ qua state locking cho operation tương ứng:

```bash
terraform plan -lock=false
```

Đây là lựa chọn rủi ro khi nhiều người hoặc pipeline có thể truy cập cùng state. Hai operation có thể đọc/ghi cạnh tranh, dẫn đến state conflict hoặc kết quả plan/apply không còn nhất quán.

Không dùng `-lock=false` để:

- Làm pipeline chạy nhanh hơn khi lock contention.
- Vượt qua thông báo “state locked”.
- Cho phép nhiều apply production đồng thời.
- Tránh điều tra một job đang chạy hoặc bị treo.

Nếu backend không hỗ trợ locking, `-lock=false` không tạo ra bảo vệ thay thế; cần chọn backend hoặc mô hình vận hành có cơ chế đồng bộ phù hợp trước khi cho nhiều runner dùng chung state.

## 9. Xử lý stale lock và force-unlock

Lock có thể còn tồn tại sau khi runner bị crash, máy mất kết nối hoặc tiến trình bị kết thúc bất thường. Trước khi can thiệp, cần xác định lock có thực sự stale hay không.

Quy trình điều tra:

1. Đọc lock ID, operation, user/identity, hostname và thời điểm được backend cung cấp.
2. Kiểm tra CI/CD xem job tương ứng còn chạy, đang chờ hoặc bị treo không.
3. Kiểm tra process/runner và log để xác nhận operation đã kết thúc.
4. Hỏi owner nếu không thể xác định từ log tự động.
5. Chỉ force-unlock khi chắc chắn operation giữ lock không còn hoạt động.

Lệnh force-unlock:

```bash
terraform force-unlock LOCK_ID
```

Lệnh này xóa lock được chỉ định. Nếu tiến trình cũ vẫn đang chạy, mở khóa có thể cho phép một operation khác ghi state đồng thời và gây hỏng dữ liệu.

`force-unlock` không phải thao tác cleanup thông thường. Không tự động chạy trong pipeline khi gặp lock contention. Chỉ người vận hành có thẩm quyền mới nên thực hiện sau khi xác minh lock stale và đúng state.

## 10. State lock không phải cloud resource lock

State lock bảo vệ state Terraform, không ngăn người dùng hoặc hệ thống khác thay đổi tài nguyên trên cloud.

Ví dụ:

- Terraform đang giữ state lock cho `production/network`.
- Một operator mở cloud console và thay đổi route table.
- Cloud API vẫn có thể chấp nhận thay đổi thủ công vì state lock không phải khóa route table.
- Terraform chỉ có thể phát hiện thay đổi đó trong lần refresh/plan tiếp theo nếu provider đọc được thuộc tính.

Vì vậy, cần kết hợp state locking với IAM, change management, audit log và chính sách hạn chế thay đổi thủ công. State lock ngăn các Terraform process cạnh tranh trên cùng state; nó không thay thế kiểm soát thay đổi ngoài Terraform.

## 11. Điều phối pipeline theo state identity

CI/CD cần ngăn các job có thể ghi cùng state chạy cạnh tranh. Hãy dùng concurrency group hoặc resource queue của nền tảng CI.

Ví dụ pseudocode YAML, tên thuộc tính cần điều chỉnh theo CI platform:

```yaml
jobs:
  terraform_apply:
    concurrency:
      group: terraform-${BACKEND_ID}-${STATE_KEY}-${WORKSPACE}
      cancel-in-progress: false
    steps:
      - run: terraform init
      - run: terraform plan -lock-timeout=5m -out=tfplan
      - run: terraform apply -lock-timeout=5m tfplan
```

Đây là minh họa cấu trúc, không phải YAML dùng nguyên trạng cho mọi CI platform. Cần bảo đảm group key được tính từ state identity và concurrency scope bao phủ mọi workflow có thể ghi cùng state.

Các nguyên tắc:

- Dùng cùng group key cho plan/apply jobs cùng state khi nền tảng hỗ trợ.
- Không hủy một apply production đang chạy chỉ vì commit mới xuất hiện.
- Nếu job bị hủy trước khi Terraform kết thúc, kiểm tra runner và lock trước khi chạy lại.
- Serialize apply production; giới hạn người có quyền tạo bypass.
- Không giữ state lock trong thời gian chờ approval.
- Job chạy sau cần tạo plan mới nếu state đã thay đổi.

## 12. Tách concurrency giữa các state độc lập

Không cần serialize toàn bộ Terraform trong một repository nếu các root module dùng state riêng và không có tài nguyên dùng chung cần phối hợp.

Ví dụ:

```text
terraform/network/development  -> state A
terraform/network/production   -> state B
terraform/application/dev      -> state C
terraform/application/prod     -> state D
```

Các job A, B, C và D có thể chạy song song nếu:

- Backend/state identity thực sự độc lập.
- Không có hai state cùng quản lý một remote resource.
- Không có dependency vận hành cần thứ tự giữa các job.
- Cloud API quota và giới hạn nền tảng cho phép.

Nếu application production cần network production vừa được cập nhật, pipeline cần tạo dependency giữa hai stage. State lock riêng không tự sắp xếp thứ tự triển khai giữa các state.

## 13. Một resource không nên được quản lý bởi nhiều state

Hai state độc lập có thể có lock độc lập. Nếu cả hai cùng quản lý một remote resource, hai lock không bảo vệ được nhau vì mỗi backend state coi mình là owner riêng.

Ví dụ không an toàn:

- State A quản lý `aws_security_group.shared`.
- State B cũng import cùng security group đó.
- Pipeline A và B chạy song song, mỗi pipeline chỉ lock state của mình.
- Hai plan có thể đề xuất thay đổi trái ngược lên cùng một security group.

Hãy xác định một owner Terraform duy nhất cho mỗi remote resource. Các state khác nên tiêu thụ output hoặc dữ liệu được công bố qua interface rõ ràng, thay vì import lại cùng tài nguyên.

## 14. Điều phối dependency giữa nhiều state

Khi chia hạ tầng thành nhiều state, dependency graph của Terraform không tự mở rộng qua các root module độc lập. CI/CD cần điều phối thứ tự:

```mermaid
flowchart TD
    A[Network plan/apply] --> B[Publish network outputs]
    B --> C[Application plan/apply]
    C --> D[Smoke tests]
    D --> E[Monitoring plan/apply]
```

Pipeline nên:

1. Apply state nền tảng trước.
2. Công bố output cần thiết qua interface được kiểm soát.
3. Chạy plan mới cho state tiêu thụ output.
4. Apply theo thứ tự đã review.
5. Dừng chuỗi nếu stage trước thất bại hoặc output chưa sẵn sàng.

Không dùng một concurrency group toàn cục để thay thế dependency graph. Group toàn cục có thể làm mọi job tuần tự nhưng không chứng minh thứ tự dependency đúng.

## 15. HCP Terraform và run queue

HCP Terraform/Terraform Enterprise cung cấp cơ chế quản lý run theo workspace. Các run tác động lên cùng workspace được đưa qua hàng đợi và thực hiện theo cơ chế điều phối của dịch vụ. Đây là một lớp orchestration bổ sung bên cạnh state locking.

Khi dùng remote execution:

- Dùng workspace riêng cho mỗi state/environment có vòng đời độc lập.
- Cấu hình VCS trigger, run trigger và quyền workspace theo chính sách.
- Kiểm tra run đang pending, planning, awaiting approval hoặc applying trước khi xử lý lại.
- Không cố chạy một pipeline ngoài dịch vụ với backend credentials có quyền ghi cùng state nếu không có phối hợp.
- Dùng run queue và policy của workspace thay vì tạo nhiều đường apply độc lập.

Workspace queue không giải quyết ownership sai nếu hai workspace khác nhau cùng quản lý một remote resource. Ranh giới state và ownership vẫn phải được thiết kế rõ.

## 16. Plan, approval và apply không nên giữ khóa quá lâu

Một pipeline production thường có bước review thủ công. Không nên giữ state lock trong suốt thời gian con người xem plan, vì lock có thể chặn các operation khác trong nhiều phút hoặc nhiều giờ.

Luồng hợp lý:

1. Job plan lấy state lock, refresh và tạo saved plan.
2. Job plan kết thúc và giải phóng lock.
3. Reviewer xem summary/plan artifact và phê duyệt.
4. Job apply được đưa vào concurrency queue của state.
5. Terraform apply lấy lock mới và kiểm tra saved plan còn hợp lệ với state.
6. Nếu state đã thay đổi khiến plan không còn hợp lệ, tạo plan mới và yêu cầu review lại theo policy.

Saved plan không phải reservation giữ chỗ trên state. Một pipeline khác có thể hoàn thành operation giữa plan và apply. Vì vậy, apply cần tôn trọng tính hợp lệ của saved plan và không bypass lỗi stale plan.

## 17. Retry và xử lý lỗi lock contention

Khi pipeline nhận lỗi lock contention, không nên retry vô hạn hoặc force-unlock tự động.

Một retry policy hợp lý:

- Dùng `-lock-timeout` phù hợp với thời lượng operation bình thường.
- Giới hạn số lần retry ở cấp CI.
- Thêm backoff nếu nền tảng queue không tự xử lý.
- Ghi state identity, lock ID và job URL vào log.
- Khi hết retry, chuyển sang trạng thái chờ điều tra thay vì bỏ khóa.
- Nếu lock stale, yêu cầu xác minh owner trước force-unlock.

Không retry một saved plan cũ sau khi state đã thay đổi. Hãy tạo plan mới trong đúng backend/workspace và review lại.

## 18. Lock timeout khác pipeline timeout

Hai timeout này giải quyết vấn đề khác nhau:

| Timeout | Kiểm soát | Ví dụ |
| --- | --- | --- |
| `-lock-timeout` | Thời gian Terraform chờ backend cấp state lock | `-lock-timeout=5m` |
| CI job timeout | Thời gian tối đa một job được phép chạy | 30 phút theo policy runner |
| Approval timeout | Thời gian chờ người review | Theo release policy |
| Backend/API timeout | Thời gian chờ request tới storage/provider | Theo backend/provider |

Tăng CI job timeout không giúp lấy được state lock. Tăng lock timeout cũng không xử lý một provider call bị treo hoặc approval chậm. Hãy xác định đúng loại timeout trước khi điều chỉnh.

## 19. Logging và audit cho state lock

Khi có nhiều pipeline, cần biết ai đang giữ lock và operation nào đang chờ.

Nên ghi nhận:

- Repository và commit SHA.
- Root module directory.
- Backend ID, state key và workspace (không ghi credential).
- CI run ID, job URL và identity thực thi.
- Operation: plan, apply, refresh-only hoặc thao tác state.
- Thời gian bắt đầu/kết thúc và lock timeout.
- Lock ID/metadata nếu backend cung cấp.
- Người phê duyệt và kết quả apply.

Không ghi access key, token hoặc nội dung secret vào log. Dùng log của backend và CI để truy vết lock owner khi cần.

## 20. Lỗi thường gặp và cách xử lý

| Biểu hiện | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| `Error acquiring the state lock` | Một operation khác đang giữ lock | Kiểm tra job owner; chờ hoặc dùng lock timeout hợp lý. |
| Pipeline chờ lock rồi timeout | Job trước kéo dài hoặc lock stale | Kiểm tra CI run và backend metadata; không force-unlock khi chưa xác minh. |
| Hai apply cùng state chạy đồng thời ở CI | Concurrency group thiếu hoặc key không chính xác | Serialize theo backend/state key/workspace. |
| Dev và prod bị xếp hàng chung | Group key quá rộng, chỉ dùng tên repository | Tách group theo state identity. |
| Hai job không xung đột lock nhưng sửa cùng resource | Resource bị quản lý bởi hai state | Thiết lập owner duy nhất và chuyển ownership có kiểm soát. |
| `force-unlock` làm phát sinh state conflict | Tiến trình cũ vẫn chạy khi lock bị xóa | Dừng thao tác; xác minh process và khôi phục theo quy trình state recovery. |
| Saved plan không apply được | State đã thay đổi kể từ lúc tạo plan | Tạo plan mới và review lại. |
| Lock không hoạt động trên backend | Backend không hỗ trợ hoặc quyền lock metadata thiếu | Kiểm tra backend docs, cấu hình và IAM permissions. |
| `-lock=false` được thêm từ wrapper | Script/alias/CI args vô tình tắt lock | Loại bỏ flag và kiểm tra environment/wrapper. |
| Apply bị hủy giữa chừng | Runner timeout hoặc cancel | Kiểm tra process, lock, state và remote object trước khi chạy lại. |

## 21. Checklist thiết kế concurrency cho CI/CD

Trước khi bật pipeline cho một root module, xác nhận:

- Backend có hỗ trợ state locking và lock đã được cấu hình đúng.
- Mọi job truy cập cùng state dùng cùng concurrency key.
- Key phản ánh backend, state path/key và workspace.
- Production apply không bị cancel tự động khi có commit mới.
- `-lock-timeout` có giá trị hữu hạn phù hợp.
- Không có wrapper hoặc environment variable tự thêm `-lock=false`.
- Approval không giữ backend lock trong thời gian chờ.
- Saved plan được tạo và apply trong đúng context.
- Plan cũ được tạo lại nếu state thay đổi.
- Các state độc lập có thể chạy song song khi không có dependency chung.
- Mỗi remote resource chỉ có một state owner.
- `force-unlock` cần người có thẩm quyền và xác minh stale lock.
- Log có đủ thông tin truy vết nhưng không chứa secret.

## 22. Bài thực hành

Mục tiêu là mô phỏng hai pipeline cùng tác động lên một state và thiết kế concurrency key. Không cần tạo hạ tầng cloud thật; có thể dùng `terraform_data` và backend local để quan sát cấu trúc, sau đó mô tả cách triển khai với remote backend hỗ trợ locking.

Root module minh họa:

```hcl
variable "deployment_name" {
  type = string
}

resource "terraform_data" "deployment" {
  input = {
    name = var.deployment_name
  }
}

output "deployment_id" {
  value = terraform_data.deployment.id
}
```

Thực hiện:

1. Khởi tạo state lab riêng và chạy plan/apply một lần.
2. Mô tả hai job A và B cùng dùng backend/state key/workspace đó.
3. Thiết kế concurrency group key từ backend ID, state key và workspace.
4. Viết pseudocode pipeline để B chờ A kết thúc trước khi apply.
5. Thêm `-lock-timeout=5m` vào lệnh plan/apply và giải thích điều gì xảy ra khi lock không được cấp trong thời gian đó.
6. Mô tả vì sao không dùng `-lock=false` để vượt qua contention.
7. Tạo một state lab thứ hai với key khác và xác định trường hợp nào có thể chạy song song.
8. Mô tả quy trình điều tra lock stale trước khi dùng `terraform force-unlock`.
9. Mô tả điều gì xảy ra nếu state thay đổi trong thời gian reviewer đang chờ approval cho saved plan.
10. Dùng `terraform destroy` trong state lab để dọn resource thử nghiệm.

Trong báo cáo, lập bảng cho từng job gồm backend, state key, workspace, concurrency group, operation, lock timeout và điều kiện được phép chạy song song.

## Tự kiểm tra

- Vì sao hai Terraform process dùng chung state có thể tạo race condition?
- Backend locking bảo vệ điều gì và không bảo vệ điều gì?
- State identity được xác định từ những thành phần nào?
- Vì sao `terraform plan` cũng có thể cần state lock?
- `-lock-timeout` khác CI job timeout như thế nào?
- Vì sao không nên dùng `-lock=false` trong pipeline production?
- Khi nào `terraform force-unlock` được phép sử dụng?
- Vì sao state lock không ngăn operator sửa resource trên cloud console?
- Làm thế nào để cho phép dev/prod chạy song song mà vẫn serialize cùng một state?
- Vì sao saved plan cần được tạo lại khi state thay đổi trước apply?
- HCP Terraform run queue hỗ trợ điều phối ra sao và giới hạn gì?
