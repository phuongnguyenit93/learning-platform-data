# Khóa trạng thái và ngăn nhiều lần chạy ghi đồng thời

Terraform dùng state để ghi nhớ mối liên hệ giữa các địa chỉ tài nguyên trong cấu hình và các đối tượng thực tế trên nền tảng hạ tầng. Khi một người hoặc một pipeline chạy `plan`, `apply`, import hay thao tác quản lý state, công cụ cần đọc và có thể cập nhật cùng một dữ liệu trạng thái. Nếu hai tiến trình cùng đọc một phiên bản state rồi ghi kết quả độc lập, lần ghi sau có thể ghi đè thông tin của lần ghi trước. State khi đó có thể mất liên kết với tài nguyên thực tế hoặc khiến lần triển khai tiếp theo đưa ra kế hoạch sai.

**State locking** là cơ chế khóa state trong thời gian một thao tác cần quyền truy cập độc quyền đang diễn ra. Khóa giúp các tiến trình Terraform cùng dùng một state không ghi đồng thời lên nhau. Để khóa phát huy tác dụng, nhóm phải dùng backend hỗ trợ locking, bảo đảm mọi pipeline cùng một đơn vị quản lý trỏ đến đúng backend và state key, đồng thời không vô hiệu hóa khóa trong các lần chạy thông thường.

## Vì sao cần khóa state?

### State lưu thông tin quản lý tài nguyên

State không chỉ là danh sách tên tài nguyên. Nó lưu các địa chỉ Terraform, ID từ nhà cung cấp, thuộc tính cần thiết để đối chiếu, quan hệ phụ thuộc và metadata phục vụ quản lý. Khi apply, Terraform cập nhật state để phản ánh những thao tác đã thực hiện.

Ví dụ, một state có thể ghi rằng `aws_instance.web` tương ứng với instance ID `i-0123456789abcdef0`. Khi cấu hình được thay đổi, Terraform dùng state và dữ liệu đọc từ provider để xác định instance cần cập nhật, thay thế hay giữ nguyên.

Nếu hai tiến trình cùng ghi state mà không phối hợp, một tiến trình có thể không nhìn thấy thay đổi mà tiến trình kia vừa ghi. Điều này tạo ra race condition.

### Ví dụ về ghi đè do chạy đồng thời

Giả sử hai pipeline A và B cùng dùng một state:

1. A đọc state ở phiên bản ban đầu.
2. B cũng đọc chính phiên bản đó.
3. A tạo tài nguyên mới và ghi state đã cập nhật.
4. B thực hiện một thay đổi khác dựa trên dữ liệu cũ rồi ghi state của B.
5. Thông tin mà A vừa ghi có thể bị ghi đè hoặc không còn được thể hiện đầy đủ trong state cuối.

```text
                 State ban đầu
                  /        \
                 v          v
          Pipeline A     Pipeline B
             |              |
        đọc phiên bản 0  đọc phiên bản 0
             |              |
        tạo tài nguyên A    sửa tài nguyên B
             |              |
        ghi state A         ghi state B
             |              |
             +------> State cuối có nguy cơ mất cập nhật
```

Tài nguyên trên cloud không nhất thiết bị xóa ngay khi state mất thông tin. Tuy nhiên, Terraform có thể không còn quản lý đúng tài nguyên, lần apply tiếp theo có thể tạo trùng, báo lỗi hoặc đề xuất hành động nguy hiểm. Việc khôi phục khi đó tốn công hơn nhiều so với việc ngăn hai lần ghi đồng thời.

## State locking hoạt động như thế nào?

Khi một lệnh cần khóa state được chạy, Terraform yêu cầu backend cấp khóa cho state tương ứng. Nếu khóa được cấp, tiến trình tiếp tục thao tác. Trong thời gian đó, một tiến trình khác yêu cầu khóa trên cùng state sẽ phải chờ hoặc nhận lỗi khóa đang được giữ. Khi thao tác kết thúc bình thường, Terraform giải phóng khóa.

```text
Pipeline A                         Pipeline B
    |                                  |
    | yêu cầu khóa state               | yêu cầu khóa cùng state
    v                                  v
Backend cấp khóa cho A             Backend báo đang bị khóa
    |                                  |
    v                                  v
Đọc / tính plan / ghi state         Chờ hoặc kết thúc với lỗi
    |
    v
Hoàn tất và giải phóng khóa
    |
    +-------------------------------> B có thể yêu cầu khóa lại
```

Khóa có phạm vi theo state mà backend nhận diện. Hai tiến trình dùng cùng bucket nhưng hai state key khác nhau thường không tranh cùng một khóa state; hai tiến trình dùng cùng state key và cùng cơ chế backend locking sẽ được điều phối với nhau.

Terraform thường tự quản lý vòng đời khóa trong các thao tác cần bảo vệ state khi backend hỗ trợ. Nếu không lấy được khóa, Terraform dừng thao tác thay vì tiếp tục ghi đồng thời. Đây là hành vi bảo vệ quan trọng; lỗi “state locked” cần được điều tra theo chủ sở hữu và tiến trình đang giữ khóa.

## Khóa bảo vệ phạm vi nào?

### Khóa theo state, không phải khóa toàn bộ tài khoản cloud

State locking bảo vệ các thao tác Terraform cùng chia sẻ một state và backend có hỗ trợ khóa. Nó không khóa toàn bộ tài khoản cloud, project hoặc mạng. Một nhóm khác vẫn có thể thay đổi tài nguyên qua console, CLI của nhà cung cấp hoặc công cụ IaC khác nếu họ có quyền.

Khóa cũng không tự phối hợp hai state khác nhau cùng quản lý một tài nguyên. Nếu `prod/network.tfstate` và `prod/app.tfstate` cùng khai báo quyền sở hữu một đối tượng cloud, mỗi state có thể có khóa riêng và không biết state kia đang thao tác. Đây là lỗi thiết kế ranh giới sở hữu; mỗi tài nguyên nên có một đơn vị quản lý chính, còn các đơn vị khác tiêu thụ output hoặc giao diện được công bố.

### Workspace và state key

Với backend hỗ trợ nhiều workspace, mỗi workspace thường có state riêng theo đường dẫn hoặc định danh backend. Khóa được áp dụng cho state đang được chọn. Vì vậy, pipeline phải xác minh đúng workspace trước khi plan/apply; dùng workspace `prod` và `dev` khác nhau không tự động bảo đảm quyền truy cập được tách riêng.

Nếu hai pipeline chọn workspace khác nhau, chúng có thể không tranh cùng khóa dù cùng một backend. Nếu chúng vô tình cùng quản lý một tài nguyên, state locking không giải quyết được xung đột đó.

### Khóa không giữ suốt thời gian con người review plan

Khi tạo saved plan, Terraform khóa state trong lúc tạo kế hoạch rồi giải phóng khóa sau khi lệnh kết thúc. Người review có thể mất vài phút hoặc vài giờ trước khi apply. Trong khoảng thời gian đó, một pipeline khác có thể cập nhật state.

Khi áp dụng saved plan, Terraform kiểm tra plan còn phù hợp với state hiện tại hay không và có thể từ chối một plan đã cũ. Quy trình cần xử lý trường hợp này bằng cách tạo plan mới và review lại. Không nên giả định rằng khóa được giữ liên tục từ lúc tạo plan cho đến khi con người phê duyệt xong.

## Chọn backend có hỗ trợ locking

State có thể được lưu cục bộ hoặc trong remote backend. Khi nhiều người và pipeline cùng làm việc, remote backend có cơ chế locking phù hợp thường là lựa chọn cần thiết.

| Backend hoặc nền tảng | Cách khóa | Điểm cần lưu ý |
| --- | --- | --- |
| Local backend | Khóa file state cục bộ trên môi trường được hỗ trợ | Chỉ phối hợp các tiến trình dùng cùng file và môi trường; không phải giải pháp chia sẻ state đa máy |
| Amazon S3 backend | Có thể dùng lockfile của S3 với `use_lockfile` trên phiên bản Terraform hỗ trợ | Cần quyền đọc, tạo và xóa đối tượng lock; nên bật versioning cho state |
| AzureRM backend | Dùng cơ chế lease trên blob state | Cần cấu hình quyền truy cập và xử lý lease theo hướng dẫn backend |
| Google Cloud Storage backend | Dùng cơ chế khóa dựa trên thao tác có điều kiện của backend | Cần bucket và quyền truy cập được cấu hình đúng |
| HCP Terraform / Terraform Enterprise | Quản lý state và điều phối hoạt động workspace từ xa | Có queue và cơ chế thực thi theo workspace; cần cấu hình quyền workspace phù hợp |

Khả năng và chi tiết khóa phụ thuộc phiên bản Terraform và backend. Trước khi chọn backend, hãy xác nhận tài liệu của phiên bản đang ghim, cách khóa được tạo, quyền cần thiết, thời gian tồn tại của khóa và quy trình xử lý khóa bị bỏ lại.

## Ví dụ cấu hình khóa state trên Amazon S3

Với các phiên bản Terraform hỗ trợ S3 lockfile, có thể cấu hình backend như sau:

```hcl
terraform {
  backend "s3" {
    bucket       = "company-iac-state"
    key          = "production/network/terraform.tfstate"
    region       = "ap-southeast-1"
    encrypt      = true
    use_lockfile = true
  }
}
```

`use_lockfile = true` yêu cầu S3 backend dùng một đối tượng lockfile riêng để điều phối truy cập state. Cần dùng phiên bản Terraform có hỗ trợ tính năng này. Danh tính chạy Terraform phải có quyền phù hợp với state object và lockfile object; nếu thiếu quyền tạo hoặc xóa lockfile, thao tác có thể thất bại khi lấy hoặc giải phóng khóa.

S3 backend trước đây cũng hỗ trợ khóa qua DynamoDB bằng cấu hình `dynamodb_table`. Cơ chế DynamoDB locking đã được đánh dấu deprecated trong các phiên bản Terraform mới; với hệ thống hiện hữu, hãy kiểm tra hướng dẫn nâng cấp của phiên bản đang dùng và lập kế hoạch chuyển sang lockfile khi phù hợp. Không xóa bảng DynamoDB đang được sử dụng trước khi xác nhận mọi client đã chuyển sang cùng một cơ chế khóa.

S3 versioning nên được bật cho bucket state để hỗ trợ khôi phục phiên bản trước khi state bị cập nhật sai. Versioning là cơ chế lưu lịch sử đối tượng; nó không thay thế state locking.

## Lock timeout và hành vi khi state đang bị khóa

Nếu một tiến trình đang giữ khóa, tiến trình tiếp theo có thể chờ trong một khoảng thời gian xác định. Có thể cấu hình thời gian chờ bằng `-lock-timeout`:

```bash
terraform plan -lock-timeout=5m
terraform apply -lock-timeout=5m
```

Giá trị `5m` yêu cầu Terraform thử lấy khóa trong tối đa khoảng năm phút trước khi báo lỗi. Chọn timeout dựa trên thời gian chạy thực tế và cách tổ chức hàng đợi pipeline. Timeout dài không làm thao tác an toàn hơn; nó chỉ khiến tiến trình chờ lâu hơn.

Khi nhận lỗi khóa, cần kiểm tra:

- Có pipeline hoặc người dùng nào đang chạy plan/apply trên cùng state không?
- Job đó đang hoạt động, đang chờ hay đã thất bại?
- Có tiến trình cục bộ nào vẫn giữ phiên làm việc Terraform không?
- Backend có lỗi mạng, quyền hoặc lỗi dịch vụ khiến thao tác không thể giải phóng khóa không?
- Các job có vô tình cùng dùng một state key không?

Nếu tiến trình kia vẫn đang chạy, hãy chờ nó kết thúc hoặc điều phối hàng đợi. Không xóa lockfile, xóa bản ghi khóa hay chạy lệnh force-unlock chỉ để làm pipeline hiện tại tiếp tục.

## Xử lý khóa bị bỏ lại (stale lock)

Một tiến trình có thể bị dừng đột ngột do máy mất điện, runner bị hủy hoặc lỗi hệ thống. Tùy backend và cơ chế khóa, khóa có thể vẫn tồn tại sau khi tiến trình không còn hoạt động. Đây là tình huống cần điều tra cẩn thận.

### Xác minh trước khi mở khóa

Trước tiên, đọc thông tin khóa do Terraform hoặc backend cung cấp. Thông tin thường gồm lock ID, người tạo khóa, thao tác, phiên bản Terraform, thời điểm và đường dẫn state. Sau đó kiểm tra hệ thống CI, máy chạy và log để xác nhận tiến trình sở hữu khóa đã kết thúc thật sự.

Không kết luận khóa là stale chỉ vì nó tồn tại lâu. Một apply có thể chạy lâu do tài nguyên cần thời gian tạo; một pipeline có thể đang chờ API hoặc đang xử lý nhiều tài nguyên. Mở khóa khi tiến trình vẫn hoạt động có thể cho phép một tiến trình khác ghi state đồng thời.

### Dùng `terraform force-unlock` có kiểm soát

Khi đã xác nhận tiến trình giữ khóa không còn chạy và khóa không tự được giải phóng, có thể dùng lệnh:

```bash
terraform force-unlock LOCK_ID
```

Thay `LOCK_ID` bằng ID chính xác của khóa cần giải phóng. Chỉ người chịu trách nhiệm với state đó mới nên thực hiện. Lệnh này bỏ khóa trong backend; nó không khôi phục tài nguyên, không sửa state và không đảo ngược các thao tác cloud đã xảy ra.

Sau khi mở khóa, cần chạy plan đầy đủ để đối chiếu state với hạ tầng, xác định thao tác trước đó đã hoàn tất đến đâu và xử lý phần còn lại. Nếu state có dấu hiệu không nhất quán, hãy dừng triển khai và thực hiện quy trình khôi phục đã được review.

Không chỉnh sửa hoặc xóa lock metadata trực tiếp trong backend nếu chưa hiểu cơ chế của backend. Cũng không dùng `force-unlock` để vượt qua một khóa đang được tiến trình khác sử dụng.

## Vì sao không nên tắt khóa?

Terraform có tùy chọn `-lock=false` cho một số lệnh. Tùy chọn này bỏ qua cơ chế khóa state. Nó có thể làm lệnh chạy tiếp khi state đang bị giữ, nhưng cũng loại bỏ hàng rào ngăn ghi đồng thời.

```bash
# Không dùng trong quy trình triển khai thông thường
terraform apply -lock=false
```

Chỉ cân nhắc tắt khóa trong một tình huống điều tra đặc biệt, khi đã hiểu rõ backend, bảo đảm không có tiến trình khác truy cập state và có quy trình khôi phục cụ thể. Với pipeline hoặc môi trường nhiều người dùng, cần giữ locking mặc định và xử lý nguyên nhân tranh khóa.

## Khóa state trong CI/CD

Remote backend locking là lớp bảo vệ ở phía state. Pipeline cũng nên điều phối công việc để tránh nhiều job cùng tranh một state, giảm lỗi và thời gian chờ.

### Tuần tự hóa các thao tác ghi trên cùng state

CI/CD có thể dùng concurrency group hoặc hàng đợi theo định danh state. Khóa nhóm nên được tạo từ các thành phần ổn định như backend, state key và workspace, không chỉ từ tên nhánh.

Ví dụ khái niệm:

```text
Concurrency key:
  backend = s3://company-iac-state
  key     = production/network/terraform.tfstate
  workspace = default

Mọi job ghi cùng state dùng chung một hàng đợi.
```

Các thao tác apply, import, state mv hoặc thao tác khác có thể cập nhật state cần được tuần tự hóa theo state. Những plan có refresh cũng có thể cần khóa trong lúc đọc/đối chiếu; hãy để Terraform backend thực hiện locking và cấu hình pipeline theo hành vi của lệnh.

### Không hủy job apply đang chạy tùy tiện

Một số nền tảng CI cho phép hủy job cũ khi có job mới trong cùng concurrency group. Với apply, hủy tiến trình giữa chừng có thể để lại một phần thao tác đã hoàn tất và phần khác chưa thực hiện. Dù Terraform thường cố giải phóng khóa khi thoát, việc dừng đột ngột vẫn cần kiểm tra state và tài nguyên thực tế.

Nên xếp hàng các lần apply cùng state hoặc yêu cầu người vận hành xác nhận trước khi hủy job đang chạy. Nếu job bị hủy, lần chạy tiếp theo cần tạo plan mới dựa trên state hiện tại; không sử dụng lại một kế hoạch cũ mà chưa xác minh.

### Tách hàng đợi theo state, không khóa toàn bộ tổ chức

Hai state độc lập có thể được xử lý song song nếu không cùng quản lý tài nguyên và không có phụ thuộc triển khai cần điều phối. Dùng một concurrency group toàn cục có thể làm giảm hiệu suất không cần thiết. Ngược lại, dùng group theo branch có thể không ngăn hai nhánh khác nhau cùng ghi một state.

Hãy dùng định danh backend và state làm khóa điều phối. Với các root module có phụ thuộc qua output hoặc remote state, cần thêm thứ tự pipeline ở cấp hệ thống vì state locking không tự điều phối nhiều state.

## Locking không phải transaction và không thay thế backup

State lock ngăn các tiến trình hợp tác ghi đồng thời. Nó không biến một lần apply thành transaction nguyên tử. Nếu apply tạo thành công một số tài nguyên rồi thất bại ở bước sau, những thay đổi đã xảy ra có thể vẫn tồn tại. Terraform sẽ cập nhật state theo tiến trình thực hiện và kết quả provider trả về; sau lỗi, cần plan lại để hiểu trạng thái hiện tại.

Locking cũng không bảo vệ khỏi lỗi cấu hình, thao tác xóa nhầm, lỗi provider, thay đổi thủ công hoặc state bị hỏng. Vì vậy, cần kết hợp:

- **Versioning hoặc backup state:** giữ bản trước đó để có thể điều tra và khôi phục.
- **Mã hóa và kiểm soát quyền:** state có thể chứa dữ liệu nhạy cảm, nên chỉ cấp quyền cần thiết.
- **Audit:** ghi nhận ai hoặc pipeline nào đã đọc, ghi và thay đổi state.
- **Plan review:** kiểm tra hành động tạo, cập nhật, thay thế và xóa trước apply.
- **Quy trình khôi phục:** xác định cách phục hồi state và đối chiếu lại tài nguyên thực tế.

Với S3, bật versioning cho bucket là một biện pháp hữu ích. Với backend khác, dùng tính năng snapshot, version hoặc backup phù hợp. Backup phải được bảo vệ giống state chính và cần kiểm tra khả năng khôi phục định kỳ.

## Khôi phục và kiểm tra sau một lần chạy bị gián đoạn

Nếu một job bị lỗi hoặc bị dừng khi đang apply, hãy thực hiện theo trình tự:

1. Xác nhận job đã dừng và không còn tiến trình Terraform khác đang chạy trên state.
2. Kiểm tra trạng thái khóa; chỉ force-unlock khi xác nhận khóa bị bỏ lại.
3. Đọc log để biết thao tác cuối cùng đã bắt đầu hoặc hoàn tất.
4. Chạy `terraform plan` đầy đủ với đúng backend, workspace, provider và đầu vào.
5. Đối chiếu các tài nguyên thực tế với state và cấu hình mong muốn.
6. Nếu plan cho thấy thay đổi hợp lý, review và apply theo quy trình bình thường.
7. Nếu state mất liên kết hoặc có tài nguyên không được quản lý, điều tra trước khi import, move hoặc chỉnh sửa state.
8. Xác nhận lần plan tiếp theo không còn thay đổi ngoài dự kiến.

Một số lệnh hỗ trợ kiểm tra state:

```bash
# Liệt kê các địa chỉ tài nguyên trong state
terraform state list

# Xem chi tiết một địa chỉ
terraform state show aws_instance.web

# Tải bản state hiện tại để sao lưu an toàn
terraform state pull > state-backup.json
```

Tệp `state-backup.json` có thể chứa dữ liệu nhạy cảm. Lưu nó trong vị trí được mã hóa, giới hạn quyền đọc và không commit vào repository. Chỉ dùng `terraform state push` hoặc các lệnh chỉnh sửa state khi đã có kế hoạch, backup và review rõ ràng; ghi đè một state mới bằng bản cũ có thể làm mất cập nhật hợp lệ.

## Ví dụ quy trình hai pipeline cùng dùng một state

Giả sử pipeline `network-deploy` và `network-maintenance` đều cập nhật state `production/network`.

```text
Network deployment request       Network maintenance request
          |                                  |
          v                                  v
       Pipeline A                         Pipeline B
          |                                  |
          +---------------+------------------+
                          v
              Hàng đợi theo state key
                          |
                  A lấy khóa trước
                          |
                  A plan / apply
                          |
                  A giải phóng khóa
                          |
                  B lấy khóa sau
                          |
                  B plan / apply
                          |
                  B giải phóng khóa
```

Pipeline B không nên tái sử dụng plan được tạo trước khi A apply. Sau khi lấy khóa, B cần tạo hoặc xác minh plan dựa trên state hiện tại. Nếu mục tiêu hoặc đầu vào đã thay đổi, B phải tạo kế hoạch mới và yêu cầu review theo quy trình.

Nếu pipeline B chỉ đọc dữ liệu từ state khác, hãy dùng giao diện output được công bố và quyền đọc phù hợp. Không cần cho B quyền ghi state của A chỉ để lấy một ID mạng.

## Các lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| `Error acquiring the state lock` | Một tiến trình khác đang giữ khóa | Xác định owner và job; chờ hàng đợi hoặc điều phối tiến trình hiện tại |
| Khóa tồn tại sau khi job thất bại | Runner bị dừng hoặc mất kết nối trước khi giải phóng khóa | Xác minh không còn tiến trình; chỉ sau đó mới cân nhắc `force-unlock` |
| Pipeline liên tục chờ khóa | Nhiều job cùng state hoặc job cũ chạy quá lâu | Tuần tự hóa theo backend/key/workspace và điều chỉnh timeout hợp lý |
| Hai pipeline vẫn ghi đè state | Một pipeline dùng backend/key khác hoặc bỏ qua locking | Chuẩn hóa backend/state key và giữ locking; rà soát state trùng quyền sở hữu |
| Terraform không có khóa dù backend là remote | Backend không hỗ trợ, chưa bật hoặc cấu hình sai locking | Kiểm tra loại backend, phiên bản Terraform và cấu hình khóa |
| Không thể giải phóng khóa | Thiếu quyền xóa lockfile/lease hoặc backend lỗi | Kiểm tra quyền và log backend; không xóa metadata thủ công khi chưa xác minh |
| Apply bị hủy giữa chừng | Job bị cancel hoặc runner mất kết nối | Kiểm tra tiến trình, khóa, state và tài nguyên; tạo plan mới trước khi tiếp tục |
| State bị lệch sau khi dùng nhiều công cụ | Có công cụ khác thay đổi cùng tài nguyên hoặc cùng state | Xác định một chủ sở hữu, dùng giao diện trao đổi và đồng bộ quy trình thay đổi |

## Checklist thiết kế và vận hành state locking

Trước khi đưa một root module vào CI/CD, hãy kiểm tra:

- Backend có hỗ trợ state locking và tính năng đó đã được bật chưa?
- Phiên bản Terraform đang ghim có hỗ trợ cơ chế khóa đã cấu hình không?
- Mọi người và pipeline có dùng cùng backend, key và workspace cho cùng một state không?
- Quyền backend có cho phép tạo, đọc và giải phóng lock đúng cách không?
- CI/CD có tuần tự hóa thao tác ghi theo state thay vì theo branch không?
- Job apply có tránh bị hủy tùy tiện khi đang chạy không?
- Lock timeout có phù hợp với thời gian thao tác và hàng đợi không?
- Quy trình lỗi khóa có xác định owner trước khi chờ hoặc mở khóa không?
- `force-unlock` chỉ được dùng khi đã xác nhận tiến trình cũ kết thúc chưa?
- Có tránh dùng `-lock=false` trong triển khai thường xuyên không?
- State có versioning/backup, mã hóa và quyền đọc/ghi giới hạn không?
- Sau lỗi hoặc targeted operation, có tạo full plan mới để đối chiếu không?
- Có bảo đảm một tài nguyên chỉ do một state chính quản lý không?
- Có kiểm tra định kỳ khả năng khôi phục state từ backup không?

State locking là cơ chế phối hợp cần thiết khi nhiều người hoặc pipeline cùng vận hành một cấu hình Terraform. Khi backend khóa đúng state, CI/CD tuần tự hóa thao tác ghi, quyền được cấp phù hợp và quy trình khôi phục được chuẩn bị trước, nhóm giảm được nguy cơ mất cập nhật và state không còn khớp với hạ tầng. Khóa cần đi cùng backup, audit và review plan để bảo vệ toàn bộ vòng đời quản lý hạ tầng.
