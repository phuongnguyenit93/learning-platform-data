# Ngăn hai người cùng apply lên một phạm vi hạ tầng

Khi nhiều kỹ sư hoặc pipeline cùng vận hành Terraform, hai tiến trình có thể cùng đọc một state rồi cố gắng thay đổi hạ tầng trong thời gian gần nhau. Nếu không có cơ chế phối hợp, một tiến trình có thể làm state thay đổi trong lúc tiến trình khác đang lập kế hoạch hoặc thực thi. Kết quả có thể là saved plan lỗi thời, thay đổi bị ghi đè, resource trùng lặp hoặc state không phản ánh đúng hạ tầng.

Terraform state locking giúp tuần tự hóa các thao tác trên cùng state khi backend hỗ trợ khóa. Tuy nhiên, khóa state chỉ bảo vệ một phạm vi state cụ thể; nó không phải khóa toàn bộ tài khoản cloud, không ngăn thay đổi thủ công ngoài Terraform và không tự phối hợp các state khác nhau cùng quản lý một resource. Vì vậy, nhóm cần kết hợp remote backend có locking, quy tắc concurrency trong CI/CD, phân chia ownership và quy trình xử lý plan lỗi thời.

Sau bài học này, người học có thể:

- Giải thích rủi ro khi hai tiến trình Terraform cùng apply trên một phạm vi state.
- Phân biệt state locking, dependency graph và CI/CD concurrency control.
- Cấu hình backend có state locking và sử dụng `-lock-timeout` phù hợp.
- Thiết kế concurrency key dựa trên backend, state key và workspace.
- Nhận biết giới hạn của locking khi nhiều state cùng quản lý một tài nguyên.
- Xử lý saved plan bị stale và lock bị kẹt một cách an toàn.
- Thiết kế quy trình phối hợp cho local development, CI/CD và môi trường production.

## 1. Vì sao hai lần apply đồng thời nguy hiểm?

Terraform tính toán thay đổi dựa trên cấu hình, state và thông tin provider đọc được tại thời điểm lập kế hoạch. Giả sử hai kỹ sư A và B cùng bắt đầu từ một state có serial S:

1. A chạy plan và thấy cần tạo security group.
2. B cũng chạy plan từ cùng state S và thấy một kế hoạch khác.
3. A apply thành công, tạo resource và cập nhật state lên serial mới.
4. B tiếp tục apply một kế hoạch dựa trên state cũ.

Nếu không có khóa và kiểm tra tính hợp lệ của plan, B có thể thực hiện thao tác dựa trên thông tin không còn đúng. Một số backend/provider có thể từ chối thao tác hoặc phát hiện xung đột, nhưng không nên dựa vào API cloud để bảo vệ tính nhất quán của state.

Các rủi ro thường gặp:

- Hai tiến trình cùng tạo resource tương tự, gây trùng lặp hoặc xung đột tên.
- Một tiến trình cập nhật resource trong lúc tiến trình khác đang thay thế hoặc hủy nó.
- Saved plan được tạo từ state cũ và không còn hợp lệ khi apply.
- Một tiến trình ghi state mới trong khi tiến trình khác chuẩn bị ghi state cũ.
- Người vận hành nhầm lẫn giữa kết quả của hai lần apply và khó xác định trạng thái cuối cùng.
- Resource được tạo thành công nhưng state không được cập nhật đúng do tiến trình khác can thiệp.

Đặc biệt với database, network, IAM, storage hoặc tài nguyên dùng chung, thao tác đồng thời có thể gây ảnh hưởng rộng hơn một lần triển khai ứng dụng thông thường.

## 2. State locking bảo vệ điều gì?

State locking là cơ chế backend dùng để ngăn nhiều thao tác Terraform cùng lúc ghi hoặc thao tác không an toàn trên một state. Khi một lệnh cần khóa state, Terraform yêu cầu backend cấp lock. Nếu state đang bị khóa bởi một tiến trình khác, lệnh mới sẽ chờ hoặc kết thúc với thông báo lock tùy thời gian chờ được cấu hình.

Khi thao tác hoàn tất, Terraform giải phóng lock. Nếu tiến trình bị dừng bất thường, backend có thể còn thông tin lock để người vận hành điều tra.

```mermaid
sequenceDiagram
    participant A as Terraform A
    participant B as Terraform B
    participant S as Remote backend/state
    A->>S: Yêu cầu lock
    S-->>A: Cấp lock
    B->>S: Yêu cầu lock
    S-->>B: State đang bị khóa
    A->>S: Đọc/ghi state và hoàn tất
    A->>S: Giải phóng lock
    S-->>B: Có thể cấp lock
    B->>S: Tiếp tục thao tác sau khi lấy lock
```

State locking có hiệu lực đối với các tiến trình sử dụng cùng backend và cùng state identity. Khi backend không hỗ trợ locking, Terraform không thể tự tạo cơ chế phối hợp tương đương giữa nhiều máy hoặc nhiều pipeline.

### Lock không phải là khóa toàn bộ hạ tầng

State lock bảo vệ state được backend quản lý. Nó không ngăn:

- Người dùng chỉnh resource trực tiếp qua cloud console hoặc CLI của nhà cung cấp.
- Một công cụ khác gọi API cloud mà không sử dụng Terraform state đó.
- Hai Terraform root module dùng hai state khác nhau nhưng cùng quản lý một remote resource.
- Hai state độc lập cùng tạo resource có tên hoặc phạm vi ảnh hưởng trùng nhau.
- Một tiến trình thay đổi state khác, backend khác hoặc workspace khác.

Do đó, cần phối hợp state locking với quyền IAM, quy trình change management, audit log và quy tắc ownership resource.

## 3. Backend remote là nền tảng cho phối hợp nhóm

Khi mỗi kỹ sư dùng một bản state local riêng, mỗi máy có thể lập kế hoạch từ một trạng thái khác nhau. File lock local chỉ bảo vệ những tiến trình cùng truy cập file đó; nó không tạo một khóa chung cho các bản sao trên máy khác.

Trong môi trường nhóm, nên dùng remote backend phù hợp để các thành viên và pipeline cùng làm việc trên một state trung tâm. Backend cần hỗ trợ:

- Lưu state tập trung và truy cập theo quyền.
- State locking cho các thao tác cần bảo vệ.
- Mã hóa khi lưu và truyền theo cấu hình dịch vụ.
- Versioning hoặc backup để khôi phục state.
- Audit log hoặc lịch sử thao tác khi nền tảng hỗ trợ.
- Phân tách state theo môi trường và phạm vi quản lý.

Ví dụ cấu hình backend minh họa:

```hcl
terraform {
  backend "s3" {
    bucket       = "company-terraform-state"
    key          = "platform/production/network.tfstate"
    region       = "ap-southeast-1"
    encrypt      = true
    use_lockfile = true
  }
}
```

Đây là ví dụ cho AWS S3 backend với cơ chế native lock file, được hỗ trợ từ Terraform 1.10 trở lên; cần đối chiếu tài liệu backend và phiên bản Terraform đang triển khai. Backend khác có cơ chế locking và tham số riêng. Không sao chép cấu hình này sang backend khác hoặc phiên bản không hỗ trợ.

Remote backend không tự động bảo đảm toàn bộ quy trình an toàn. Nhóm vẫn cần phân quyền bucket/container, bảo vệ credential, xác minh state key, cấu hình workspace và kiểm tra cơ chế backup/locking thực tế.

### Cùng state identity mới dùng chung lock

Backend location thường được xác định bởi backend type, cấu hình storage, state key hoặc path và workspace. Nếu hai người dùng cùng một bucket nhưng khác key, họ đang thao tác trên hai state khác nhau và không dùng chung state lock.

Ví dụ:

| Cấu hình | State identity | Khóa có dùng chung? |
| --- | --- | --- |
| Cùng backend, cùng key, cùng workspace | Một state | Có, nếu backend hỗ trợ locking. |
| Cùng backend, khác key | Hai state | Không. |
| Cùng key nhưng workspace khác | Hai state độc lập | Không. |
| Cùng tên workspace nhưng backend khác | Hai state location | Không. |

Không nên chỉ kiểm tra tên bucket hoặc tên workspace để kết luận hai lệnh đang chia sẻ state. Cần xác định đầy đủ backend configuration, key/path và workspace mapping.

## 4. Locking trong các lệnh Terraform

Terraform tự động yêu cầu state lock cho các thao tác cần bảo vệ state nếu backend hỗ trợ. Khi gặp lock đang được giữ, có thể yêu cầu chờ một khoảng thời gian:

```bash
terraform plan -lock-timeout=5m
terraform apply -lock-timeout=5m
```

`-lock-timeout` đặt thời gian chờ lấy lock. Nếu hết thời gian mà chưa lấy được, lệnh sẽ báo lỗi. Chọn timeout theo thời gian triển khai và chính sách pipeline; timeout dài không giải quyết được một tiến trình bị treo hoặc một lock stale.

Không tắt locking để làm lệnh chạy tiếp:

```bash
# Không dùng như cách xử lý xung đột thông thường
terraform apply -lock=false
```

Khi dùng `-lock=false`, Terraform bỏ qua state locking. Nếu một tiến trình khác đang thao tác trên cùng state, hai tiến trình có thể xung đột và gây mất nhất quán. Chỉ cân nhắc trong tình huống đặc biệt đã được đánh giá đầy đủ, không dùng trong pipeline triển khai nhóm.

### Plan có giữ lock trong suốt thời gian chờ approval không?

Không. Lệnh `terraform plan` có thể lấy lock trong lúc đọc/refresh state và xây dựng plan, sau đó giải phóng lock khi lệnh kết thúc. Khi plan được gửi cho reviewer và chờ approval, lock không được giữ xuyên suốt khoảng chờ đó.

Điều này cho phép các hoạt động khác tiếp tục sử dụng state. Nếu một lần apply khác cập nhật state trước khi saved plan được áp dụng, saved plan cũ có thể bị Terraform từ chối vì không còn khớp với state hiện tại. Pipeline cần tạo plan mới và review lại.

## 5. State lock khác gì dependency graph và concurrency control?

Ba cơ chế thường bị nhầm lẫn:

| Cơ chế | Phạm vi bảo vệ | Mục đích |
| --- | --- | --- |
| Dependency graph | Các resource/module trong một lần chạy Terraform | Sắp xếp thứ tự thao tác và tận dụng thực thi song song. |
| State locking | Một state identity trong backend | Ngăn các thao tác Terraform xung đột trên cùng state. |
| CI/CD concurrency control | Các job trong phạm vi được nền tảng CI quản lý | Tuần tự hóa hoặc giới hạn job cùng tác động một môi trường/state. |

`depends_on` không khóa state và không ngăn hai pipeline cùng chạy. `-parallelism` giới hạn số thao tác song song trong một tiến trình Terraform, không tuần tự hóa nhiều tiến trình độc lập. CI concurrency group cũng không thay thế backend lock vì người dùng có thể chạy Terraform ngoài pipeline.

Thiết kế tốt sử dụng cả ba lớp theo đúng mục tiêu: dependency graph cho thứ tự resource, backend locking cho state, và CI concurrency để điều phối công việc triển khai của nhóm.

## 6. Thiết kế concurrency key theo state scope

Pipeline cần xác định những job nào không được chạy apply đồng thời. Khóa concurrency nên đại diện cho đúng state identity, thường bao gồm:

- Module hoặc stack quản lý.
- Môi trường.
- Backend hoặc state storage location.
- State key/path.
- Workspace nếu backend dùng workspace.

Ví dụ giá trị khóa logic:

```text
terraform:aws:company-state:platform/production/network.tfstate:default
```

Mọi workflow có thể thay đổi state này phải sử dụng cùng một concurrency key. Nếu mỗi workflow tự thêm tên workflow vào key, hai workflow khác nhau có thể vô tình chạy song song dù cùng sửa một state.

Ngược lại, không nên dùng một khóa quá rộng cho toàn bộ Terraform repository nếu các state thực sự độc lập và có thể triển khai song song an toàn. Phạm vi khóa cần phản ánh ranh giới state và rủi ro tài nguyên.

### Ví dụ GitHub Actions

```yaml
name: Terraform production apply

on:
  workflow_dispatch:

concurrency:
  group: terraform-${{ vars.TF_STATE_SCOPE }}
  cancel-in-progress: false

jobs:
  apply:
    runs-on: ubuntu-latest
    environment: production
    steps:
      - uses: actions/checkout@v4

      - name: Terraform init
        run: terraform init -lockfile=readonly

      - name: Apply approved plan
        run: terraform apply -input=false production.tfplan
```

`TF_STATE_SCOPE` phải được đặt cùng một giá trị cho mọi workflow có thể apply cùng state. `cancel-in-progress: false` tránh yêu cầu hủy job đang chạy khi có job mới cùng concurrency group. GitHub Actions concurrency group giới hạn số lần chạy đồng thời trong phạm vi group, nhưng không phải hàng đợi FIFO không giới hạn; một job đang chờ có thể bị thay thế bởi job pending mới hơn. Nếu tổ chức cần giữ mọi yêu cầu triển khai theo thứ tự, hãy dùng cơ chế run queue phù hợp.

Ví dụ chỉ minh họa cơ chế concurrency; một workflow production cần thêm bước tạo plan, approval gate, tải đúng saved plan, xác minh revision, credential và post-deployment checks. Backend lock vẫn cần được bật để bảo vệ state trước cả những thao tác không đi qua workflow này.

### Đừng tạo key khác nhau cho cùng state

Ví dụ sai về ý tưởng:

```yaml
concurrency:
  group: terraform-${{ github.workflow }}-${{ vars.TF_STATE_SCOPE }}
```

Nếu hai workflow có tên khác nhau nhưng cùng state scope, group cũng khác nhau và hai job vẫn có thể chạy song song. Chỉ thêm tên workflow khi mục tiêu là cô lập riêng workflow đó và đã chứng minh không có workflow nào khác tác động cùng state.

## 7. Nhiều state cùng quản lý một phạm vi hạ tầng

Backend lock chỉ phối hợp các tiến trình cùng state identity. Nếu hai root module dùng hai state riêng nhưng cùng quản lý một remote resource, mỗi state có lock riêng. Hai tiến trình vẫn có thể cùng thay đổi resource đó.

Ví dụ:

- Stack `network` quản lý security group `application-sg` trong `network.tfstate`.
- Stack `application` cũng khai báo resource cho cùng security group trong `application.tfstate`.

Hai state không chia sẻ lock. Một pipeline có thể sửa security group trong khi pipeline kia thay thế hoặc xóa nó. Đây là lỗi ownership và phân chia state, không thể giải quyết chỉ bằng tăng lock timeout.

### Một remote resource nên có một chủ sở hữu state

Nhóm nên xác định state nào là nguồn quản lý chính thức của mỗi resource. Stack khác cần thông tin nên nhận qua module output, remote state output hoặc giao diện dữ liệu được thiết kế rõ ràng; không khai báo lại cùng một resource để “cùng quản lý”.

Khi chuyển ownership giữa state, cần có quy trình migration có kiểm soát:

1. Xác định địa chỉ cũ, địa chỉ mới và remote ID.
2. Tạm dừng pipeline có thể thay đổi cả hai state.
3. Sao lưu hai state và xác minh backend/workspace.
4. Thực hiện state move hoặc remove/import theo quy trình phù hợp.
5. Chạy plan trên cả hai stack để xác nhận không có resource bị tạo trùng hoặc hủy nhầm.
6. Chỉ mở lại pipeline khi ownership mới đã rõ ràng.

Không tự ý chạy `terraform state rm` ở state cũ rồi apply state mới khi chưa có kế hoạch chuyển giao. Khoảng thời gian không có mapping có thể khiến một pipeline khác tạo lại resource.

## 8. Saved plan và xung đột giữa hai pull request

Saved plan giúp reviewer và executor dùng cùng một kế hoạch. Tuy nhiên, nó không khóa state trong toàn bộ thời gian chờ approval.

Giả sử PR A và PR B cùng tạo saved plan từ state serial 20:

1. A tạo `plan-A` từ serial 20.
2. B tạo `plan-B` từ serial 20.
3. A được duyệt và apply; state được cập nhật lên serial 21.
4. B được duyệt sau đó nhưng `plan-B` vẫn dựa trên serial 20.
5. Terraform phát hiện saved plan không còn phù hợp và từ chối apply.

Đây là hành vi bảo vệ. Không nên cố vượt qua bằng `-lock=false`, `state push -force` hoặc tạo lại state thủ công.

Quy trình xử lý:

1. Giữ nguyên PR B và thông báo plan cũ đã stale.
2. Lấy trạng thái mới nhất của branch/commit theo chính sách repository.
3. Tạo plan mới từ state hiện tại và cùng bộ biến mục tiêu.
4. So sánh thay đổi mới với mục tiêu PR B.
5. Yêu cầu reviewer xem lại plan mới và phê duyệt lại.
6. Apply đúng saved plan mới sau approval.

Nếu PR A thay đổi cùng resource mà PR B định sửa, có thể cần rebase hoặc phối hợp thiết kế trước khi tạo plan lại.

## 9. Run queue trong nền tảng quản lý Terraform

Một số nền tảng quản lý Terraform cung cấp run queue theo workspace. Với Terraform Cloud hoặc HCP Terraform, các run trong cùng workspace được điều phối theo cơ chế hàng đợi để tránh thực thi đồng thời trên cùng workspace state. Quy trình này có thể kết hợp policy check, approval và remote execution.

Run queue giúp nhóm không phải tự xây toàn bộ logic điều phối cho workspace đó. Tuy nhiên, cần hiểu phạm vi:

- Queue gắn với workspace/state của nền tảng.
- Hai workspace khác nhau không tự động có chung một queue chỉ vì chúng thao tác cùng cloud account.
- Nếu nhiều workspace quản lý cùng một resource, vẫn cần xử lý ownership và phối hợp liên workspace.
- Thao tác trực tiếp ngoài nền tảng hoặc thay đổi qua API cloud không nằm trong run queue.

Nếu dùng Terraform CLI với remote backend thông thường, hãy kiểm tra tính năng locking và giới hạn của backend cụ thể. Không mặc định mọi remote backend đều cung cấp run queue, policy approval hoặc remote execution.

## 10. Lock bị kẹt và cách xử lý

Lock có thể còn tồn tại khi tiến trình Terraform bị crash, runner mất kết nối hoặc job bị kết thúc bất thường. Khi đó, lệnh tiếp theo có thể báo state đang bị khóa và cung cấp lock ID cùng thông tin người giữ khóa.

Trước khi can thiệp, xác minh:

- Job hoặc tiến trình đã giữ lock còn đang chạy không.
- Runner có đang trong trạng thái chờ API hoặc retry không.
- Có một phiên apply khác đang thực hiện thay đổi không.
- Lock ID thuộc đúng backend, workspace và state đang điều tra không.
- Có log và thời điểm bắt đầu/kết thúc của tiến trình giữ lock không.

### Không force-unlock khi chưa xác minh

`terraform force-unlock LOCK_ID` giải phóng lock theo ID được cung cấp. Lệnh này có thể nguy hiểm nếu tiến trình gốc vẫn đang chạy: một tiến trình khác có thể lấy lock và thao tác cùng state.

Chỉ dùng force-unlock khi đã xác minh lock là stale, tiến trình giữ lock không còn hoạt động và người vận hành có quyền thực hiện theo quy trình. Lấy đúng lock ID từ thông báo của Terraform/backend; không đoán ID và không dùng lệnh để xử lý một job chỉ đang chạy lâu.

```bash
terraform force-unlock 12345678-90ab-cdef-1234-567890abcdef
```

Sau khi giải phóng lock, kiểm tra state và tạo plan mới. Không tiếp tục dùng saved plan được tạo trước sự cố nếu state hoặc tiến trình đã thay đổi.

### Nếu không xác định được tiến trình giữ lock

Không xóa lock record trực tiếp khỏi storage. Thu thập lock metadata, kiểm tra runner, audit log và trạng thái backend. Nếu cần, nhờ quản trị backend xác minh theo quy trình vận hành. Việc xóa lock sai có thể làm mất cơ chế bảo vệ cho một apply đang hoạt động.

## 11. Vai trò của `-parallelism`

Terraform có thể thực thi nhiều thao tác độc lập trong cùng một lần chạy dựa trên dependency graph. Tùy chọn `-parallelism` giới hạn số thao tác song song trong tiến trình đó:

```bash
terraform apply -parallelism=5
```

Giới hạn này hữu ích khi provider API có rate limit hoặc hệ thống cần giảm tải. Nhưng nó không ngăn một người khác chạy lệnh Terraform thứ hai trên cùng state. Hai tiến trình có thể mỗi tiến trình chạy với `-parallelism=1` mà vẫn xung đột nếu không có state locking.

Không dùng `-parallelism=1` thay cho backend lock hoặc CI concurrency. Đây là hai lớp kiểm soát khác nhau.

## 12. Thay đổi ngoài Terraform và thao tác khẩn cấp

State lock không thể ngăn người vận hành thay đổi cloud console, script riêng hoặc công cụ khác. Nếu nhiều nhóm có quyền sửa cùng một tài nguyên, cần quy định rõ nguồn thay đổi chính thức và cách đồng bộ về Terraform.

Trong sự cố khẩn cấp:

1. Ghi nhận incident, người chịu trách nhiệm và phạm vi tài nguyên.
2. Xác định có pipeline Terraform đang giữ lock hoặc chuẩn bị apply không.
3. Nếu phải thao tác trực tiếp, thông báo cho nhóm sở hữu state và tạm dừng pipeline liên quan.
4. Ghi lại remote ID, hành động, thời điểm và identity thực hiện.
5. Sau khi ổn định, chạy plan để xác định drift.
6. Cập nhật HCL hoặc dùng refresh-only/import theo mục tiêu quản lý.
7. Yêu cầu review độc lập trước khi tiếp tục apply bình thường.

Không chạy Terraform apply đồng thời với một thao tác thủ công đang thay đổi cùng resource. Nếu không thể tránh khoảng thời gian đó, cần có người điều phối và xác nhận trạng thái trước khi tiếp tục.

## 13. Ví dụ thực hành: hai pipeline cùng deploy network stack

Giả sử hai workflow có thể thay đổi `platform/production/network.tfstate`: một workflow chạy khi pull request được merge, workflow còn lại được kích hoạt thủ công để sửa lỗi production.

Nếu mỗi workflow có concurrency group riêng, cả hai có thể cùng chạy. Backend state lock có thể tuần tự hóa thao tác thực sự trên cùng state, nhưng job thứ hai vẫn cần xử lý khi plan cũ không còn phù hợp.

Thiết kế lại:

- Cả hai workflow dùng cùng concurrency key `terraform-platform-production-network`.
- Cả hai dùng cùng backend key và workspace.
- Backend locking vẫn được bật.
- Plan được tạo và review cho đúng commit và bộ biến.
- Apply chỉ dùng saved plan đã được phê duyệt.
- Nếu state thay đổi trước khi apply, pipeline tạo plan mới và yêu cầu review lại.
- Workflow khẩn cấp dùng cùng state scope, đồng thời ghi incident và audit record.

Nếu một workflow khác quản lý security group nằm trong network stack nhưng dùng state khác, concurrency key riêng không bảo vệ security group khỏi thay đổi chéo. Nhóm phải chuyển về một owner state hoặc xây dựng cơ chế phối hợp ở cấp cao hơn cho các stack có tài nguyên giao nhau.

## 14. Lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| `Error acquiring the state lock` | Một tiến trình khác đang thao tác trên cùng state hoặc lock cũ chưa được giải phóng. | Xác định tiến trình và chờ; chỉ force-unlock khi đã xác minh stale lock. |
| Hai workflow vẫn chạy song song | Concurrency key khác nhau dù cùng state. | Dùng một key thống nhất dựa trên state identity cho mọi workflow. |
| Saved plan bị từ chối khi apply | State đã thay đổi sau khi plan được tạo. | Tạo plan mới, review và approve lại. |
| Hai stack cùng sửa một resource | Resource bị quản lý bởi nhiều state độc lập. | Xác định một owner state và migration ownership có kiểm soát. |
| Job chờ lock quá lâu | Apply trước chạy lâu, runner treo hoặc lock stale. | Kiểm tra log, backend metadata và tiến trình; không tắt lock tùy tiện. |
| Dùng `-parallelism=1` nhưng vẫn có xung đột | Tùy chọn chỉ giới hạn song song bên trong một tiến trình. | Bật backend locking và CI concurrency. |
| Local state trên nhiều máy không đồng bộ | Mỗi máy có bản state riêng. | Chuyển sang remote backend chung có locking và backup. |
| Thay đổi thủ công trong lúc Terraform chạy | Thay đổi ngoài state lock. | Điều phối change window, quyền cloud và quy trình cập nhật drift. |
| Force-unlock làm phát sinh xung đột mới | Tiến trình gốc vẫn hoạt động khi lock bị xóa. | Chỉ force-unlock sau khi xác minh chắc chắn không còn tiến trình giữ lock. |

## 15. Quy trình vận hành để ngăn apply đồng thời

1. **Xác định state scope:** ghi rõ backend, key/path, workspace và stack owner.
2. **Dùng remote backend chung:** mọi người và pipeline của stack cùng truy cập đúng state location.
3. **Bật state locking:** xác minh backend hỗ trợ và Terraform thực sự lấy lock khi thao tác.
4. **Chuẩn hóa CI concurrency:** tất cả workflow có thể apply cùng state phải dùng chung concurrency key.
5. **Dùng saved plan:** gắn plan với commit, workspace, biến và artifact được review.
6. **Kiểm tra stale plan:** nếu state đổi trong lúc chờ approval, tạo plan mới và review lại.
7. **Giữ ownership resource rõ ràng:** không để nhiều state độc lập cùng quản lý một remote resource.
8. **Giới hạn quyền apply:** dùng executor identity và protected environment cho production.
9. **Điều phối thay đổi thủ công:** thông báo, change window và audit cho các thao tác ngoài Terraform.
10. **Theo dõi lock và run queue:** phát hiện job treo, lock stale và triển khai chờ quá lâu.
11. **Đối soát sau apply:** kiểm tra state, remote resource và kết quả dịch vụ.

## 16. Checklist review

Trước khi cho phép nhiều người hoặc pipeline làm việc trên một stack:

- Tất cả tiến trình có dùng đúng backend, key/path và workspace không?
- Backend có state locking và cơ chế backup/versioning phù hợp không?
- Có workflow nào dùng concurrency key khác cho cùng state không?
- Concurrency group có vô tình bao gồm tên workflow khiến các pipeline cùng state không được tuần tự hóa không?
- Saved plan có được gắn với commit và state hiện tại không?
- Pipeline có tạo lại plan và yêu cầu review lại khi plan stale không?
- Có state khác cùng quản lý một remote resource không?
- Có quy trình xử lý lock stale và force-unlock có kiểm soát không?
- Có ai hoặc công cụ nào có thể thay đổi cloud resource ngoài Terraform không?
- Quyền plan, apply, backend và cloud API có được phân tách theo least privilege không?
- Log, plan artifact và state có được bảo vệ không?
- Có audit record cho người tạo plan, người duyệt và executor không?

## Kết luận

Để ngăn hai người cùng apply lên một phạm vi hạ tầng, nhóm cần xác định chính xác state identity và sử dụng backend có state locking. CI/CD phải dùng chung concurrency key cho mọi workflow có thể thay đổi cùng state, còn saved plan phải được tạo lại và review lại nếu state thay đổi trong lúc chờ approval. Lock không bảo vệ các state khác nhau, thao tác thủ công hay resource bị nhiều stack cùng quản lý; vì vậy ownership, phân quyền và quy trình điều phối thay đổi là các lớp kiểm soát cần thiết bên cạnh state locking.
