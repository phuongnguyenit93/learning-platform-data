# Quản lý vòng đời run, phê duyệt, hủy và tình huống chạy đồng thời

## Mục tiêu

Trong HCP Terraform và Terraform Enterprise, một lần thay đổi hạ tầng được tổ chức thành một run. Run tiếp nhận phiên bản cấu hình, lấy state và input của workspace, tạo plan, thực hiện các bước kiểm tra, chờ phê duyệt nếu cần rồi mới apply. Quản lý run đúng cách giúp nhóm biết thay đổi nào đang chờ, ai được phép áp dụng, khi nào nên hủy và cách tránh nhiều pipeline cùng tác động lên một state.

Một run không chỉ là lệnh `terraform apply` chạy trên máy cá nhân. Nó là một quy trình có trạng thái, quyền truy cập, hàng đợi, policy, approval và audit trail. Khi nhiều người hoặc pipeline cùng gửi thay đổi, HCP Terraform điều phối run theo workspace và state; nhưng việc xếp hàng không tự giải quyết mọi xung đột giữa các workspace cùng thao tác lên một tài nguyên cloud.

Bài học thuộc module `DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM`. Module hướng dẫn thực hành quản lý hạ tầng bằng Terraform và HCL, từ provider, resource, module đến quy trình `plan`/`apply` và đồ thị phụ thuộc; đồng thời giúp bạn bảo vệ state, sử dụng backend và khóa, phát hiện drift, kiểm thử thay đổi và tích hợp CI/CD để triển khai hạ tầng có kiểm soát. Trong chương `HCP Terraform và Enterprise`, bài này tập trung vào vòng đời run, cơ chế phê duyệt, hủy run an toàn và xử lý tình huống chạy đồng thời.

Sau khi hoàn thành, bạn có thể:

- Mô tả các giai đoạn chính của một HCP Terraform run từ lúc tạo tới khi kết thúc.
- Phân biệt speculative plan với run có thể apply.
- Giải thích vai trò của policy check, cost estimation, manual confirmation và auto-apply.
- Chọn thời điểm discard, cancel hoặc force-cancel theo trạng thái run.
- Hiểu hàng đợi run và phạm vi điều phối theo workspace.
- Xử lý nhiều PR, pipeline hoặc người vận hành cùng gửi run.
- Nhận biết stale plan, state lock, run bị kẹt và xung đột giữa các workspace.
- Thiết kế concurrency control trong CI/CD kết hợp với hàng đợi của HCP Terraform.
- Dùng quyền, approval và audit trail để kiểm soát thay đổi production.

## Run là gì?

Run là một lần Terraform thực hiện quy trình lập kế hoạch hoặc áp dụng cấu hình trong một workspace. Run gắn với các thông tin như:

- Workspace và state mà run sử dụng.
- Phiên bản cấu hình hoặc commit nguồn.
- Terraform CLI version và provider dependencies.
- Biến đầu vào, variable set và workspace settings.
- Plan được tạo ra cùng các resource actions.
- Kết quả policy checks, cost estimation hoặc run tasks nếu được cấu hình.
- Người hoặc token khởi tạo run, người phê duyệt và thời điểm apply.

Một workspace thường đại diện cho một ranh giới state và môi trường quản lý. Run của workspace đó đọc/ghi state tương ứng và được HCP Terraform điều phối trong hàng đợi của workspace. Các workspace khác có hàng đợi riêng; vì vậy hai run ở hai workspace khác nhau vẫn có thể cùng tác động lên một tài nguyên cloud nếu cấu hình ownership không được thiết kế rõ.

## Các cách tạo run

HCP Terraform hỗ trợ nhiều cách khởi tạo run:

| Cách tạo | Mô tả | Trường hợp thường dùng |
|---|---|---|
| VCS-driven workflow | Thay đổi commit/branch/PR trong repository đã kết nối tạo run theo cấu hình workspace | Quy trình review hạ tầng qua pull request và merge |
| CLI-driven workflow | Terraform CLI kết nối HCP Terraform remote backend để khởi tạo plan/apply từ máy hoặc pipeline | Developer và CI/CD muốn dùng lệnh Terraform nhưng thực thi remote |
| API/UI | Người dùng hoặc hệ thống tích hợp tạo run qua giao diện/API | Điều phối vận hành, automation hoặc run thủ công có kiểm soát |
| Run trigger | Một workspace kích hoạt workspace phụ thuộc theo quan hệ đã cấu hình | Chuỗi triển khai giữa các state có dependency |

Dù được tạo bằng cách nào, run vẫn phải tuân theo quyền workspace, policy, hàng đợi và quy tắc approval. Không nên để một pipeline tự tạo run rồi bypass quy trình phê duyệt chỉ vì nó sử dụng API hoặc CLI.

## Vòng đời chính của run

Các tên trạng thái cụ thể có thể khác nhau giữa giao diện, API và phiên bản HCP Terraform/Terraform Enterprise. Về mặt vận hành, có thể chia vòng đời thành các giai đoạn:

```mermaid
flowchart TD
    A[Run được tạo] --> B[Chờ hàng đợi]
    B --> C[Chuẩn bị và lập plan]
    C --> D[Cost estimation và policy checks]
    D --> E{Plan được chấp nhận?}
    E -->|Không| F[Errored hoặc policy failed]
    E -->|Có, cần duyệt| G[Chờ confirmation]
    E -->|Có, auto-apply| H[Applying]
    G -->|Confirm| H
    G -->|Discard hoặc cancel| I[Kết thúc không apply]
    H --> J{Apply thành công?}
    J -->|Có| K[Applied]
    J -->|Không| L[Errored]
```

### 1. Tạo và xếp hàng

Khi có thay đổi từ VCS, CLI, API hoặc UI, HCP Terraform tạo run và đưa vào hàng đợi của workspace. Run có thể phải chờ run trước đó hoàn tất, bị hủy hoặc được xử lý theo chính sách workspace.

Ở giai đoạn này, kiểm tra workspace, commit, actor, trigger và loại run. Nếu run được tạo từ PR, xác định đó là speculative plan hay run có quyền apply. Không nhầm một run đang chờ với một run đã bắt đầu thay đổi hạ tầng.

### 2. Chuẩn bị và lập plan

HCP Terraform lấy cấu hình, phiên bản Terraform, provider dependencies, variables và state cần thiết. Terraform refresh resource theo provider rồi tạo plan mô tả các hành động dự kiến.

Plan có thể gồm create, update, delete, replace hoặc không có thay đổi. Đọc kỹ resource address, hành động và thuộc tính nhạy cảm. Plan là đề xuất thay đổi; nó chưa chứng minh apply sẽ thành công và chưa có nghĩa tài nguyên thật đã được sửa.

### 3. Cost estimation và policy checks

Nếu workspace/tổ chức bật tính năng phù hợp, run có thể đi qua cost estimation, Sentinel policy checks, policy-as-code hoặc run tasks. Các kiểm tra này giúp phát hiện chi phí vượt ngưỡng, vi phạm tiêu chuẩn bảo mật hoặc thiếu điều kiện tích hợp.

Policy có thể được cấu hình ở chế độ advisory hoặc mandatory. Advisory thường cho phép run tiếp tục nhưng ghi nhận cảnh báo; mandatory có thể ngăn run được confirm/apply cho tới khi vi phạm được giải quyết hoặc ngoại lệ được phê duyệt theo chính sách.

Không mặc định mọi policy failure đều có thể override. Người có quyền override và cách xử lý phụ thuộc enforcement level, quyền tổ chức và cấu hình policy. Mọi ngoại lệ production cần có lý do và audit trail.

### 4. Chờ phê duyệt hoặc tự động apply

Sau khi plan và các bước kiểm tra hoàn tất, run có thể:

- Chờ người dùng có quyền xác nhận apply.
- Tự chuyển sang apply nếu workspace bật auto-apply và run đáp ứng điều kiện.
- Kết thúc mà không apply nếu là speculative plan hoặc run chỉ lập kế hoạch.
- Dừng ở trạng thái lỗi/policy failure cần xử lý.

Manual confirmation tạo một điểm kiểm soát trước khi thay đổi hạ tầng. Reviewer cần xem plan, policy result, cost estimate, nguồn commit và môi trường. Auto-apply phù hợp hơn với môi trường rủi ro thấp hoặc quy trình đã có các gate khác đủ mạnh; không nên bật rộng cho production nếu yêu cầu phê duyệt thủ công.

### 5. Apply và hoàn tất

Khi run được xác nhận, Terraform thực hiện các hành động trong plan và cập nhật state. Apply có thể mất thời gian, gọi nhiều API và thất bại một phần nếu provider/API gặp lỗi.

Khi thành công, run kết thúc ở trạng thái applied và state mới được lưu. Khi lỗi, đọc log và state hiện tại trước khi retry; không giả định mọi resource đã rollback. Terraform apply không phải giao dịch nguyên tử trên toàn bộ cloud.

## Speculative plan và run có thể apply

Speculative plan thường được dùng để xem tác động của một PR mà không thực hiện apply. Nó giúp reviewer thấy resource actions trước khi merge. Speculative plan không phải là plan được phê duyệt để triển khai production.

| Tiêu chí | Speculative plan | Run có thể apply |
|---|---|---|
| Mục đích | Review tác động của thay đổi | Thực hiện thay đổi hạ tầng |
| Thời điểm thường gặp | Pull request hoặc yêu cầu plan-only | Commit đã merge hoặc run được khởi tạo có quyền apply |
| Apply | Không apply | Có thể apply sau confirmation hoặc auto-apply |
| Dữ liệu | Plan phản ánh cấu hình/state tại thời điểm chạy | Plan được dùng cho bước apply của run |
| Giá trị phê duyệt | Hỗ trợ review, không thay approval apply | Có thể đi qua policy và approval gate |

Sau khi PR được merge, pipeline thường tạo run mới trên commit đã merge. Không nên coi speculative plan trước merge là bằng chứng đủ để apply sau merge, vì cấu hình, state, variables hoặc dependency có thể đã thay đổi.

## Manual confirmation và auto-apply

### Manual confirmation

Manual confirmation yêu cầu người có quyền phù hợp xem plan và xác nhận apply. Đây là điểm phù hợp để kiểm soát các thay đổi có rủi ro, ví dụ:

- Xóa hoặc thay thế database, network gateway hoặc storage có dữ liệu.
- Thay đổi IAM, security group, public access hoặc encryption.
- Thay đổi production capacity hoặc kiến trúc vùng sẵn sàng.
- Thay đổi state ownership, backend hoặc workspace boundary.
- Thay đổi có cost estimate lớn hoặc policy exception.

Người duyệt nên kiểm tra:

1. Run có đúng workspace và môi trường không?
2. Commit/branch có phải phiên bản đã review không?
3. Plan có resource destroy/replace nào không?
4. Có thay đổi quyền, network, secret hoặc dữ liệu không?
5. Policy/cost check có pass hoặc có exception được duyệt không?
6. Run có còn mới và state có thay đổi kể từ lúc plan không?
7. Có change window, backup và rollback/restore plan phù hợp không?

Approval không thay thế việc đọc plan. Một nút Confirm không nên được bấm chỉ vì pipeline đã xanh.

### Auto-apply

Auto-apply cho phép run apply sau khi các điều kiện của workspace và policy được thỏa mãn, không cần người dùng bấm confirm cho từng run. Cơ chế này giúp tăng tốc nhưng cần thiết kế giới hạn:

- Chỉ bật ở workspace phù hợp với mức rủi ro.
- Dùng branch protection và required review trước khi merge.
- Có policy mandatory cho các điều kiện bảo mật quan trọng.
- Có concurrency control để tránh nhiều nguồn thay đổi đồng thời.
- Có thông báo run, audit và khả năng dừng quy trình.
- Không cấp quyền apply rộng cho PR chưa được review.

Auto-apply không có nghĩa bỏ qua policy checks hoặc mọi kiểm soát khác. Nó chỉ thay đổi bước confirmation của run theo cấu hình workspace.

## Discard, cancel và force-cancel

Các thao tác này không giống nhau. Chọn thao tác theo trạng thái run và việc Terraform đã bắt đầu apply hay chưa.

| Thao tác | Mục đích | Khi phù hợp |
|---|---|---|
| Discard | Bỏ một plan đã tạo nhưng không muốn áp dụng | Plan đang chờ confirmation và đã lỗi thời hoặc không còn được chấp thuận |
| Cancel | Yêu cầu dừng run đang chờ hoặc đang thực hiện ở giai đoạn có thể hủy | Run được khởi tạo nhầm, không còn cần hoặc cần ngăn bước tiếp theo |
| Force-cancel | Buộc kết thúc run khi cancel thông thường không giải quyết được tình trạng bị kẹt | Trường hợp vận hành đặc biệt sau khi xác minh tác động và phối hợp owner |

Tên thao tác và trạng thái khả dụng có thể thay đổi theo phiên bản hoặc loại run. Luôn kiểm tra trạng thái hiện tại và hướng dẫn chính thức trước khi force-cancel.

### Khi nào discard?

Dùng discard khi plan đã sẵn sàng nhưng không còn phù hợp để apply. Ví dụ PR mới đã thay thế PR cũ, reviewer phát hiện plan có thay đổi ngoài phạm vi hoặc cửa sổ triển khai đã kết thúc.

Discard không hoàn nguyên resource thật vì plan chưa được apply. Nó đóng run/plan đó để nhóm tạo run mới khi cần. Nếu plan đã apply, discard không thể undo thay đổi.

### Khi nào cancel?

Cancel phù hợp khi run chưa bắt đầu apply hoặc đang ở giai đoạn có thể dừng an toàn. Ví dụ một run được khởi tạo nhầm hoặc một pipeline gửi duplicate run. Khi run đang apply, cancel có thể dừng tiến trình nhưng không bảo đảm các thao tác đã thực hiện được rollback.

Trước khi cancel run đang apply:

- Xác định resource nào đã được tạo/cập nhật/xóa.
- Xem log để hiểu thao tác đang diễn ra.
- Trao đổi với owner nếu run ảnh hưởng production.
- Sau khi run dừng, kiểm tra state và remote reality.
- Tạo plan mới để xác định trạng thái còn lại.

Không cancel chỉ vì run mất nhiều thời gian nếu chưa biết provider/API đang làm gì. Một thao tác cloud có thể đã hoàn tất dù runner chưa nhận được phản hồi.

### Force-cancel và rủi ro

Force-cancel là biện pháp vận hành đặc biệt khi run không phản hồi hoặc cancel thông thường không hoàn tất. Dừng tiến trình cưỡng bức có thể khiến nhóm không biết chính xác những API call nào đã thành công và state đã được cập nhật đến đâu.

Sau force-cancel:

1. Không lập tức khởi chạy một apply khác trên cùng state.
2. Kiểm tra trạng thái run, state version và lock.
3. Đối chiếu resource thật bằng API/cloud console hoặc inventory đáng tin cậy.
4. Xác định resource nào đã hoàn tất, resource nào còn dang dở.
5. Chạy plan mới để Terraform refresh và đánh giá chênh lệch.
6. Chỉ mở lại triển khai khi state và remote reality đã được hiểu rõ.

Không tự xóa lock hoặc sửa state thủ công để “mở khóa nhanh”. Nếu lock còn tồn tại, điều tra owner/run ID và dùng cơ chế recovery được tài liệu hóa.

## Hàng đợi run và state locking

HCP Terraform điều phối run theo workspace. Các run cần cùng state không nên apply đồng thời. Hàng đợi giúp tuần tự hóa quy trình và tránh hai run cùng đọc một state cũ rồi ghi đè kết quả của nhau.

State locking và run queue có liên quan nhưng không đồng nghĩa:

- Run queue điều phối thứ tự các run trong workspace.
- State lock bảo vệ thao tác đọc/ghi state khỏi các tiến trình cạnh tranh theo cơ chế backend.
- Cloud API/resource lock (nếu nền tảng có) bảo vệ một số thao tác tài nguyên riêng, không thay thế state locking.
- CI concurrency group có thể giảm số run trùng được gửi lên HCP Terraform, nhưng không thay thế hàng đợi phía HCP Terraform.

Một workspace có thể có run đang chạy và các run khác đang chờ. Run speculative plan có hành vi khác run apply-capable; đừng giả định mọi loại run chiếm cùng một vị trí hoặc khóa theo cùng cách. Dùng trạng thái run và tài liệu HCP Terraform để xác định điều gì đang chặn hàng đợi.

## Tình huống nhiều người hoặc pipeline gửi run

Giả sử hai pull request cùng thay đổi module network và hai pipeline gửi run cho workspace `network-prod` gần như đồng thời.

1. Run A bắt đầu plan từ state version N.
2. Run B được đưa vào hàng đợi workspace.
3. Run A được confirm và apply, cập nhật state thành version N+1.
4. Run B được xử lý theo quy trình hàng đợi và phải đánh giá lại cấu hình/state hiện tại.
5. Reviewer cần xem plan mới nhất của Run B trước khi apply.

Không nên áp dụng một saved plan cũ sau khi state đã thay đổi. Plan phụ thuộc vào snapshot state và input tại thời điểm tạo; nếu state đã thay đổi, Terraform có thể từ chối áp dụng vì plan không còn phù hợp. Hãy tạo run mới và review diff mới.

### PR mới thay thế PR cũ

Khi PR mới được push, speculative plan cũ có thể không còn phản ánh commit hiện tại. Dùng cơ chế cancel/discard hoặc quy tắc workflow để giảm run dư thừa; luôn gắn plan với commit SHA. Không dùng plan của commit cũ để đại diện cho commit mới.

### Pipeline retry tạo duplicate run

Một job retry sau timeout có thể không biết request trước đã tạo run hay chưa. Nếu gửi lại API request mà không kiểm tra, pipeline có thể tạo nhiều run. Thiết kế automation nên ghi lại run ID, kiểm tra trạng thái request trước khi retry và dùng cơ chế idempotency nếu API/workflow hỗ trợ.

### Một người confirm trong khi pipeline khác đang cập nhật

Approval cần gắn với đúng run và plan đã review. Nếu run khác thay đổi state hoặc source, không dùng approval cũ cho một plan mới. Hệ thống nên yêu cầu review lại khi run/plan thay đổi.

## Concurrency giữa nhiều workspace

Hàng đợi theo workspace không ngăn hai workspace khác nhau cùng quản lý một tài nguyên cloud. Ví dụ:

- Workspace `network-prod` tạo VPC.
- Workspace `application-prod` cũng khai báo hoặc thay đổi cùng VPC.
- Hai run độc lập có thể cùng thực hiện vì chúng dùng state khác nhau.

Đây là vấn đề ownership và kiến trúc state, không chỉ là vấn đề queue. Một resource nên có một state owner rõ ràng. Workspace khác nên tiêu thụ output/reference qua remote state hoặc service catalog, không khai báo lại resource đã thuộc owner khác.

Với nhiều state có dependency, điều phối theo thứ tự:

1. Apply state nền tảng trước, ví dụ network hoặc shared services.
2. Xác minh output/contract được công bố.
3. Khởi tạo run cho state consumer.
4. Nếu state nền tảng thay đổi, đánh giá lại consumer theo dependency policy.

Run trigger có thể hỗ trợ chuỗi workspace, nhưng không thay thế kiểm soát ownership, versioning của output hoặc xử lý vòng phụ thuộc.

## Kết hợp HCP Terraform queue với CI concurrency

CI/CD có thể gửi nhiều event cho cùng một workspace: nhiều commit, push liên tiếp, manual dispatch hoặc retry. Dùng concurrency group theo định danh state để giảm run trùng.

Ví dụ GitHub Actions:

```yaml
name: Terraform production

on:
  push:
    branches: [main]

concurrency:
  group: terraform-network-production
  cancel-in-progress: false

jobs:
  plan:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@<PINNED_FULL_COMMIT_SHA>
      - name: Create HCP Terraform run
        run: ./scripts/create-hcp-run.sh
```

`<PINNED_FULL_COMMIT_SHA>` và script là chỗ giữ chỗ minh họa. Workflow thật phải dùng action đã pin và script/API được review. Với job có apply, không nên đặt `cancel-in-progress: true` một cách tùy tiện: một commit mới có thể hủy job đang apply và để lại trạng thái cần điều tra. Chọn chính sách queue/cancel theo loại job và rủi ro môi trường.

Concurrency group cần phản ánh state identity, ví dụ organization/project/workspace hoặc backend key. Nếu hai workflow khác nhau dùng group name khác nhau nhưng cùng workspace, CI concurrency không tuần tự hóa chúng; HCP Terraform queue vẫn là lớp điều phối cuối cùng.

### Khi nào cho phép chạy song song?

Có thể chạy song song nếu các run tác động tới state độc lập và không cùng ownership tài nguyên. Ví dụ `dev` và `staging` có state riêng, resource riêng và quota phù hợp có thể chạy song song. Tuy nhiên, nếu hai workspace cùng sửa DNS zone, IAM policy hoặc shared network resource, cần một owner hoặc một quy trình điều phối chung.

Không tối ưu tốc độ bằng cách tăng concurrency khi chưa hiểu state/resource boundary. Một pipeline nhanh nhưng có thể ghi đè hoặc phá hủy resource sẽ tạo chi phí vận hành lớn hơn.

## Run bị kẹt, timeout hoặc lỗi

Một run có thể kéo dài do provider API, resource creation, policy service, run task hoặc runner không phản hồi. Trước khi retry/cancel:

1. Xác định trạng thái hiện tại và bước đang thực hiện.
2. Đọc log gần nhất và xem provider/resource address nào đang chạy.
3. Kiểm tra API cloud xem thao tác đã hoàn tất hay đang pending.
4. Kiểm tra run queue có bị chặn bởi một run khác không.
5. Kiểm tra policy check/run task đang chờ hay thất bại.
6. Phối hợp owner để quyết định tiếp tục, discard, cancel hoặc force-cancel.

Nếu run lỗi trong apply, không giả định state và remote resource đã rollback. Terraform có thể đã tạo một số resource và ghi state một phần. Khi có thể tiếp tục an toàn, tạo run mới để refresh và đánh giá state hiện tại.

### Retry có kiểm soát

Retry phù hợp khi lỗi tạm thời và có thể xác định nguyên nhân, ví dụ API rate limit hoặc network interruption. Trước khi retry:

- Kiểm tra run trước đã kết thúc hay vẫn hoạt động.
- Không gửi duplicate apply cho cùng state.
- Xác minh state lock và queue status.
- Xác định có cần tạo plan mới không.
- Áp dụng exponential backoff cho lỗi dịch vụ tạm thời nếu automation gọi API.
- Giữ run ID và log để audit.

Không retry liên tục khi lỗi là policy failure, invalid configuration hoặc permission denied. Những lỗi này cần sửa nguyên nhân hoặc có approval exception.

## Quyền và vai trò trong vòng đời run

Tách quyền khởi tạo, xem, confirm, discard/cancel và apply theo trách nhiệm tổ chức. Tên role/quyền cụ thể phụ thuộc HCP Terraform/Terraform Enterprise edition và policy của organization, nhưng nguyên tắc là:

| Vai trò | Trách nhiệm |
|---|---|
| Developer | Tạo PR, xem speculative plan và sửa cấu hình |
| Reviewer | Review source, plan và tác động của thay đổi |
| Workspace operator | Quản lý workspace settings, variables và run queue |
| Approver | Confirm apply hoặc duyệt exception theo policy |
| Platform administrator | Quản lý organization, project, workspace, policy và quyền |
| Automation identity | Tạo run theo phạm vi được cấp; không mặc định có quyền override policy |

Production nên yêu cầu reviewer/approver phù hợp và tránh để cùng một identity vừa tạo thay đổi vừa tự phê duyệt khi chính sách yêu cầu separation of duties. Token automation chỉ có quyền tối thiểu cần thiết và cần rotation/expiry.

## Audit trail và khả năng truy vết

Với mỗi run quan trọng, cần có khả năng trả lời:

- Ai hoặc hệ thống nào tạo run?
- Run đến từ commit, branch, PR hoặc API request nào?
- Workspace/state nào bị tác động?
- Terraform CLI/provider versions nào được dùng?
- Plan có resource actions nào?
- Policy/cost/run tasks có kết quả gì?
- Ai đã confirm, discard hoặc cancel?
- Run kết thúc khi nào và state version nào được tạo?
- Nếu lỗi hoặc force-cancel, ai xử lý và đã xác minh remote reality ra sao?

Không đưa raw state, secret hoặc plan JSON vào audit comment công khai. Lưu run metadata, commit SHA, resource addresses và kết quả đã làm sạch; giữ plan artifact ở vùng bảo vệ quyền truy cập.

## Lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân thường gặp | Cách xử lý |
|---|---|---|
| Run ở trạng thái pending lâu | Có run khác đang chiếm workspace queue hoặc workspace bị giới hạn concurrency | Xác định run đang chạy, xem queue và chỉ cancel run dư thừa sau khi đánh giá |
| Plan cũ không thể apply | State/configuration đã thay đổi hoặc plan không còn hợp lệ | Tạo run/plan mới, review lại thay đổi |
| Speculative plan bị nhầm là plan production | Không phân biệt PR plan với run có thể apply | Kiểm tra run type, source commit và workspace workflow |
| Run chờ confirmation nhưng không ai duyệt | Chưa có approver, reviewer không có quyền hoặc change window chưa mở | Xác định approver/permission và thời hạn; discard nếu plan hết hiệu lực |
| Auto-apply thay đổi ngoài thời điểm mong muốn | Workspace bật auto-apply và trigger không được giới hạn | Review auto-apply setting, branch protection và trigger conditions |
| Cancel run apply nhưng resource vẫn tồn tại | Một số API call đã hoàn tất trước khi dừng | Kiểm tra state và remote reality; chạy plan mới trước khi tiếp tục |
| Force-cancel xong state không rõ | Run bị dừng cưỡng bức giữa các thao tác | Dừng apply khác, kiểm tra lock/state version/resource thật và thực hiện recovery có kiểm soát |
| Hai workspace thay đổi cùng resource | Resource ownership trùng giữa state | Chọn một owner, chuyển state/ownership và dùng output contract cho consumer |
| CI tạo nhiều run giống nhau | Retry/event trùng hoặc không có concurrency group | Ghi run ID, kiểm tra trạng thái trước retry và dùng concurrency theo state identity |
| Một workflow hủy job apply khi có commit mới | `cancel-in-progress: true` áp dụng cho job đang thay đổi hạ tầng | Tách concurrency policy cho plan và apply; không hủy apply một cách mù quáng |
| Policy failure bị override không có lý do | Quyền override rộng hoặc thiếu audit | Giới hạn quyền, yêu cầu justification và approval, kiểm tra policy enforcement |

## Checklist vận hành run production

- [ ] Run gắn với đúng workspace và state owner.
- [ ] Source commit/branch đã được review và bảo vệ.
- [ ] Phân biệt speculative plan với run có thể apply.
- [ ] Plan được review resource actions, destroy/replace và dữ liệu nhạy cảm.
- [ ] Cost estimation và policy checks đã được xử lý.
- [ ] Manual confirmation/auto-apply phù hợp với mức rủi ro.
- [ ] Người confirm có quyền và trách nhiệm phù hợp.
- [ ] Run queue và concurrency policy không tạo apply đồng thời trên cùng state.
- [ ] Không có workspace khác cùng sở hữu resource đang thay đổi.
- [ ] Saved plan còn hợp lệ với state/configuration hiện tại.
- [ ] Cancel/discard được dùng đúng trạng thái; force-cancel có runbook.
- [ ] Sau lỗi/cancel, state và remote reality được kiểm tra trước retry.
- [ ] CI retry có run ID, backoff và idempotency strategy phù hợp.
- [ ] Approval, policy exception và kết quả apply có audit trail.
- [ ] State, plan và log được bảo vệ như dữ liệu nhạy cảm.

## Bài tự kiểm tra

1. Một HCP Terraform run gồm những giai đoạn chính nào?
2. Speculative plan khác run có thể apply ở mục đích và vòng đời ra sao?
3. Manual confirmation và auto-apply phù hợp với môi trường nào?
4. Khi nào nên discard một plan đã chờ confirmation?
5. Vì sao cancel một run đang apply không bảo đảm rollback tài nguyên?
6. Force-cancel có thể để lại những tình huống nào cần điều tra?
7. Run queue và state locking khác nhau ở phạm vi bảo vệ nào?
8. Vì sao hai workspace khác nhau vẫn có thể cùng sửa một resource?
9. CI concurrency group cần được đặt theo định danh nào?
10. Khi pipeline retry sau timeout, cần kiểm tra gì để tránh tạo duplicate run?

Bạn hoàn thành bài khi có thể theo dõi một run từ lúc tạo đến apply, lựa chọn đúng thao tác discard/cancel, xử lý run bị lỗi hoặc kẹt, và thiết kế concurrency control dựa trên workspace/state ownership thay vì chỉ dựa vào số lượng job CI.

Trong HCP Terraform và Terraform Enterprise, run lifecycle là một quy trình có trạng thái, quyền và audit. Hãy review plan trước khi confirm, giới hạn auto-apply theo rủi ro, chỉ cancel/force-cancel sau khi hiểu trạng thái thao tác và bảo đảm mỗi resource có một state owner. Kết hợp hàng đợi workspace với CI concurrency, approval và run ID để triển khai có thể truy vết ngay cả khi nhiều người hoặc pipeline hoạt động đồng thời.

## Tài liệu tham khảo

- [HCP Terraform: Runs](https://developer.hashicorp.com/terraform/cloud-docs/run)
- [HCP Terraform: Run states](https://developer.hashicorp.com/terraform/cloud-docs/run/states)
- [HCP Terraform: Run queue](https://developer.hashicorp.com/terraform/cloud-docs/run/queue)
- [HCP Terraform: Workspace settings](https://developer.hashicorp.com/terraform/cloud-docs/workspaces/settings)
