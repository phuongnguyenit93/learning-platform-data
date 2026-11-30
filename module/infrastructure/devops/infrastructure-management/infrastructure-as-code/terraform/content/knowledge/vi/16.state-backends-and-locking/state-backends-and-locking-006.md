# Xử lý tranh chấp khóa, thời gian chờ và tiến trình đang chạy

Terraform state là dữ liệu dùng chung giữa những lần chạy CLI, người vận hành và pipeline triển khai. Nếu hai tiến trình cùng ghi một state tại một thời điểm, thay đổi của tiến trình này có thể ghi đè hoặc làm sai lệch kết quả của tiến trình kia. State locking giúp Terraform tuần tự hóa các thao tác cần bảo vệ state, còn tùy chọn thời gian chờ cho phép một tiến trình đợi lượt thay vì thất bại ngay khi state đang bị khóa.

Trong module **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM**, backend quyết định nơi lưu state và cơ chế locking mà Terraform có thể sử dụng. Bài học này tập trung vào cách nhận diện tranh chấp khóa, đọc thông tin lock, cấu hình thời gian chờ, xác định tiến trình còn hoạt động hay đã bị treo và xử lý stale lock mà không làm gián đoạn một lần triển khai hợp lệ.

## Mục tiêu

Sau bài học, người học có thể:

- Giải thích vì sao Terraform cần state locking khi nhiều tiến trình dùng chung state.
- Nhận diện thông tin của tiến trình đang giữ khóa từ lỗi lock acquisition.
- Dùng `-lock-timeout` để chờ một khoảng thời gian phù hợp.
- Phân biệt lock đang được sử dụng với stale lock sau khi tiến trình kết thúc bất thường.
- Phối hợp concurrency trong CI/CD để tránh nhiều job cùng ghi một state.
- Sử dụng `terraform force-unlock` đúng điều kiện và hiểu rủi ro khi gỡ nhầm khóa.
- Xây dựng quy trình xử lý lock contention theo backend và workspace cụ thể.

## 1. Vì sao Terraform khóa state?

State là nguồn dữ liệu chung ghi nhận mối liên hệ giữa resource address và tài nguyên thực tế. Khi nhiều tiến trình cùng đọc, refresh hoặc ghi state, chúng có thể làm việc dựa trên những phiên bản state khác nhau.

Ví dụ hai pipeline cùng triển khai một workspace:

1. Pipeline A đọc state và bắt đầu cập nhật resource mạng.
2. Pipeline B đọc cùng state trước khi A hoàn tất.
3. A ghi state mới sau khi apply.
4. B tiếp tục thao tác dựa trên thông tin cũ và có thể tạo ra xung đột hoặc ghi đè trạng thái vừa cập nhật.

State locking giúp Terraform bảo đảm chỉ một thao tác phù hợp được giữ quyền thao tác với state tại một thời điểm. Khi một tiến trình đã lấy được khóa, tiến trình khác cần chờ hoặc nhận lỗi không lấy được khóa.

```mermaid
sequenceDiagram
    participant A as Pipeline A
    participant B as Pipeline B
    participant S as State backend
    A->>S: Acquire lock
    S-->>A: Lock granted
    B->>S: Acquire lock
    S-->>B: Lock held by A
    A->>S: Read/refresh/apply and write state
    A->>S: Release lock
    S-->>B: Lock available
    B->>S: Acquire lock
    S-->>B: Lock granted
```

Locking không phải cơ chế khóa toàn bộ cloud account hoặc toàn bộ backend. Nó thường bảo vệ một state cụ thể, được xác định bởi backend, workspace và state key/path. Hai root module dùng hai state độc lập có thể hoạt động đồng thời nếu không chia sẻ cùng state.

## 2. Khi nào Terraform sử dụng state lock?

Terraform tự động yêu cầu state lock cho các thao tác cần bảo vệ state nếu backend hỗ trợ locking. Những thao tác như plan có refresh, apply và các lệnh thay đổi state thường cần phối hợp với backend để tránh xung đột. Các lệnh chỉ đọc thông tin cục bộ hoặc hiển thị dữ liệu không nhất thiết cần khóa.

Việc locking có được sử dụng hay không phụ thuộc backend và cấu hình của nó. Nếu backend không hỗ trợ locking, Terraform không thể cung cấp cùng mức bảo vệ chống ghi đồng thời ở tầng backend.

Một số ví dụ backend:

- Local backend có cơ chế khóa phù hợp với các tiến trình dùng chung state trên hệ thống file.
- S3 backend hỗ trợ locking bằng lock file khi bật `use_lockfile` trong các phiên bản Terraform tương thích.
- HCP Terraform/Terraform Cloud quản lý state và điều phối hoạt động workspace theo cơ chế riêng của dịch vụ.
- Backend khác có thể dùng lease, conditional write hoặc cơ chế locking do dịch vụ lưu trữ cung cấp.

Hãy đọc tài liệu backend đúng phiên bản trước khi thiết kế quy trình concurrency. Không giả định mọi backend dùng cùng định dạng lock hoặc cùng cách gỡ khóa.

## 3. Nhận diện lỗi không lấy được khóa

Khi một tiến trình khác đang giữ khóa, Terraform có thể báo lỗi dạng:

```text
Error: Error acquiring the state lock

Error message: state blob is already locked

Lock Info:
  ID:        8f3a...example-lock-id
  Path:      platform/dev/terraform.tfstate
  Operation: OperationTypeApply
  Who:       runner@build-agent-01
  Version:   1.x
  Created:   2026-11-30 08:30:00.000000000 UTC
  Info:
```

Đây là ví dụ minh họa. Tên trường và nội dung lỗi cụ thể thay đổi theo backend, nhưng thông tin lock thường giúp xác định:

- **ID:** mã nhận diện lần khóa. Đây là giá trị cần thiết nếu sau này phải dùng `terraform force-unlock`.
- **Path:** state key hoặc vị trí mà khóa bảo vệ.
- **Operation:** loại thao tác đang giữ khóa, ví dụ apply hoặc plan.
- **Who:** người dùng, máy hoặc runner đã tạo khóa.
- **Version:** phiên bản Terraform của tiến trình giữ khóa, nếu backend cung cấp.
- **Created:** thời điểm khóa được tạo.
- **Info:** thông tin bổ sung do tiến trình hoặc backend cung cấp.

Đừng chỉ dựa vào thời gian `Created` để kết luận khóa đã stale. Một lần apply có thể chạy lâu vì provider chờ API, tạo resource lớn hoặc chờ dịch vụ hội tụ. Hãy xác minh tiến trình và log trước khi gỡ khóa.

## 4. Phân biệt lock contention và tiến trình bị treo

Lock contention là tình huống một tiến trình hợp lệ đang giữ khóa và tiến trình khác muốn sử dụng cùng state. Đây có thể là trạng thái bình thường khi nhiều người hoặc job triển khai cùng lúc.

Một tiến trình có thể thực sự đang hoạt động nếu:

- Pipeline vẫn ở trạng thái running.
- Runner còn tồn tại và có log mới.
- Terraform đang chờ provider hoặc API hoàn tất thao tác.
- Cloud console/API cho thấy resource đang được tạo, cập nhật hoặc xóa.
- Job có thời gian thực thi dài nhưng vẫn tiến triển.

Một lock có thể đã stale nếu:

- Runner hoặc máy chạy Terraform đã kết thúc bất thường.
- Job bị hủy hoặc timeout trước khi Terraform kịp giải phóng khóa.
- Process Terraform không còn tồn tại nhưng backend vẫn ghi nhận lock.
- Log cho thấy tiến trình đã chết, trong khi state backend vẫn còn lock metadata.
- Không có job nào khác đang thao tác cùng workspace/state key.

Không có một ngưỡng thời gian cố định để xác định stale lock cho mọi hệ thống. Hãy kết hợp trạng thái pipeline, process, log, thời điểm lock, trạng thái API và thông tin backend. Nếu không xác định được tiến trình sở hữu, hãy nhờ người vận hành backend hoặc nhóm chịu trách nhiệm workspace xác minh trước khi thay đổi lock.

## 5. Dùng -lock-timeout để chờ khóa

Mặc định, khi Terraform không lấy được lock, lệnh thường thất bại ngay thay vì đợi vô hạn. Có thể chỉ định thời gian chờ bằng tùy chọn `-lock-timeout`:

```bash
# Chờ tối đa 2 phút để lấy state lock
terraform plan -lock-timeout=2m

# Chờ tối đa 5 phút khi apply
terraform apply -lock-timeout=5m
```

Giá trị là khoảng thời gian theo cú pháp duration, ví dụ `30s`, `2m` hoặc `1m30s`. Nếu khóa được giải phóng trong khoảng chờ, Terraform tiếp tục thao tác. Nếu hết thời gian mà vẫn không lấy được khóa, lệnh kết thúc với lỗi lock acquisition.

### Chọn thời gian chờ phù hợp

Thời gian chờ nên dựa trên thời lượng thường gặp của thao tác và SLA của pipeline:

| Tình huống | Cách chọn thời gian chờ |
| --- | --- |
| Lab cá nhân, thao tác ngắn | Có thể dùng thời gian ngắn hoặc mặc định để phát hiện xung đột sớm. |
| Nhiều job dùng chung state | Chọn thời gian chờ đủ cho một job thông thường hoàn tất. |
| Apply có resource tạo lâu | Dựa trên thời lượng triển khai thực tế và giới hạn thời gian pipeline. |
| Pipeline production có hàng đợi riêng | Dùng concurrency queue trước; lock timeout là lớp bảo vệ bổ sung. |
| Tiến trình cũ không rõ trạng thái | Không kéo dài chờ vô hạn; điều tra owner và backend. |

Thời gian chờ dài không sửa được lock stale, cũng không làm tiến trình giữ khóa chạy nhanh hơn. Nếu tiến trình đang treo hoặc backend mất kết nối, cần chẩn đoán nguyên nhân thay vì chỉ tăng timeout.

## 6. Vì sao không nên dùng -lock=false trong vận hành bình thường?

Terraform có tùy chọn `-lock=false` để bỏ qua việc yêu cầu state lock ở các lệnh hỗ trợ tùy chọn này:

```bash
terraform plan -lock=false
```

Tùy chọn này có thể hữu ích trong một số thao tác đọc/chẩn đoán rất cụ thể khi người vận hành hiểu rõ trạng thái backend, nhưng nó loại bỏ lớp bảo vệ concurrency cho lệnh đó. Nếu một tiến trình khác đang apply hoặc ghi state, lệnh không khóa có thể đọc dữ liệu không nhất quán hoặc góp phần tạo ra xung đột.

Không dùng `-lock=false` để vượt qua lỗi lock trong pipeline triển khai thông thường. Hãy chờ tiến trình hợp lệ hoàn tất, điều phối job hoặc xử lý stale lock theo quy trình.

`-lock=false` cũng không có nghĩa Terraform sẽ bỏ qua state. Lệnh vẫn có thể đọc state và tương tác với provider; chỉ cơ chế locking bị tắt.

## 7. Kiểm tra tiến trình đang giữ khóa

Khi nhận lỗi lock, hãy kiểm tra theo thứ tự:

1. Đọc Lock Info để lấy ID, path, operation, owner và thời điểm tạo.
2. Xác nhận backend, workspace và state key mà lệnh hiện tại đang sử dụng.
3. Kiểm tra pipeline hoặc job có owner tương ứng còn running không.
4. Mở log của runner để xác định Terraform đang ở bước nào.
5. Kiểm tra process trên runner nếu có quyền truy cập.
6. Kiểm tra API hoặc console của nền tảng xem resource có đang được tạo/cập nhật không.
7. Trao đổi với owner trước khi hủy hoặc gỡ khóa nếu tiến trình vẫn có thể hoạt động.

Một số lệnh giúp xác nhận context:

```bash
terraform workspace show
terraform workspace list
terraform version
```

Với hệ thống CI/CD, tìm job theo commit, branch, pipeline ID hoặc runner name trong Lock Info. Với backend quản lý tập trung, kiểm tra lịch sử operation và lock status qua giao diện hoặc API chính thức.

## 8. Xử lý tiến trình đang chạy hợp lệ

Nếu tiến trình sở hữu khóa vẫn đang hoạt động, cách xử lý đúng thường là để nó hoàn tất và cho tiến trình đang chờ thử lấy khóa lại.

Thực hiện:

1. Xác nhận job owner đang chạy đúng workspace và state key.
2. Theo dõi log và tiến độ của job.
3. Không chạy một apply khác lên cùng state.
4. Không dùng `terraform force-unlock` khi tiến trình vẫn hoạt động.
5. Nếu job bị kẹt ở một thao tác provider, điều tra timeout hoặc API error của provider trước.
6. Sau khi job kết thúc, xác nhận lock đã được giải phóng và state có thể đọc được.
7. Chạy lại plan từ cấu hình mới nhất; không dùng saved plan cũ nếu state đã thay đổi.

Nếu job cần hủy, ưu tiên hủy qua hệ thống CI/CD để Terraform có cơ hội kết thúc và giải phóng khóa theo quy trình. Hủy cưỡng bức process hoặc runner có thể khiến backend còn lock metadata; sau đó cần kiểm tra state và lock trước khi chạy lại.

## 9. Stale lock và khi nào cần force-unlock

Stale lock là khóa còn tồn tại ở backend dù tiến trình đã tạo nó không còn hoạt động. Tình huống này có thể xuất hiện khi máy chạy bị tắt, process bị kill, runner mất kết nối hoặc thao tác bị hủy bất thường.

Terraform cung cấp:

```bash
terraform force-unlock LOCK_ID
```

Lệnh này yêu cầu backend giải phóng khóa có ID được chỉ định. Nó không sửa resource, không khôi phục state và không hủy một thao tác cloud đang chạy. Vì vậy, chỉ dùng khi đã xác minh tiến trình giữ khóa không còn hoạt động và không có thao tác ghi state nào đang diễn ra.

Trước khi force-unlock, cần xác nhận:

- Đang ở đúng root module, backend, workspace và state key.
- Lock ID khớp chính xác với lock cần xử lý.
- Job/process owner đã kết thúc và không thể tiếp tục ghi state.
- Không có apply, import hoặc state mutation khác đang chạy.
- State hiện tại đã được kiểm tra hoặc có phương án backup phù hợp.
- Người chịu trách nhiệm state/backend đồng ý với thao tác nếu môi trường yêu cầu phê duyệt.

Không dùng `force-unlock` chỉ vì đã chờ lâu hoặc vì thông báo lock gây cản trở pipeline. Gỡ một khóa còn hoạt động có thể cho phép hai tiến trình ghi cùng state và làm hỏng mapping tài nguyên.

## 10. Quy trình force-unlock an toàn

Khi đã xác minh stale lock, có thể thực hiện quy trình:

1. Dừng hoặc vô hiệu hóa job cũ để nó không thể khởi động lại và tiếp tục ghi state.
2. Xác nhận lock metadata lần cuối, đặc biệt là ID và state path.
3. Đảm bảo không còn process Terraform nào dùng state đó.
4. Nếu state còn đọc được, lưu một bản sao theo quy trình bảo mật.
5. Chạy lệnh force-unlock trong đúng root module/backend/workspace:

```bash
terraform force-unlock 8f3a...example-lock-id
```

6. Xác nhận thao tác gỡ khóa thành công theo phản hồi Terraform/backend.
7. Kiểm tra state bằng lệnh phù hợp và xác nhận backend hoạt động bình thường.
8. Chạy plan mới, review mọi hành động và chỉ tiếp tục apply sau khi xác nhận trạng thái thực tế.
9. Ghi lại sự cố, nguyên nhân stale lock và biện pháp ngăn tái diễn.

Terraform có thể yêu cầu xác nhận tương tác trước khi gỡ khóa. Tùy chọn `-force` bỏ qua xác nhận đó:

```bash
terraform force-unlock -force LOCK_ID
```

Chỉ sử dụng `-force` trong quy trình tự động đã có xác minh chắc chắn và quyền hạn phù hợp. Nó không làm thao tác an toàn hơn; nó chỉ bỏ bước xác nhận tương tác.

## 11. Không xóa lock file hoặc lock record thủ công

Một số backend dùng lock file, object, lease hoặc bản ghi trong dịch vụ lưu trữ. Không xóa các đối tượng đó bằng console, CLI của cloud hoặc thao tác file hệ thống chỉ vì thấy tên file có vẻ là lock.

Xóa thủ công có thể:

- Bỏ qua quy trình kiểm tra owner của Terraform.
- Xóa nhầm khóa của tiến trình đang hoạt động.
- Làm mất metadata cần thiết để backend xác nhận quyền sở hữu.
- Gây sai lệch giữa trạng thái lock ở client và backend.
- Làm tăng nguy cơ ghi đồng thời vào state.

Ưu tiên `terraform force-unlock` khi lock thực sự stale và backend hỗ trợ thao tác này. Với dịch vụ quản lý state có quy trình unlock riêng, dùng giao diện hoặc API chính thức của dịch vụ và tuân theo hướng dẫn của nhà cung cấp.

## 12. Khác biệt giữa lock, state version và state serial

State lock, state versioning và metadata version của state có liên quan nhưng giải quyết các vấn đề khác nhau:

| Cơ chế | Mục đích | Không thay thế cho |
| --- | --- | --- |
| Lock | Điều phối thao tác đồng thời trên cùng state. | Backup hoặc version history. |
| State versioning | Giữ các phiên bản state để xem/khôi phục. | Khóa writer đang hoạt động. |
| State serial/lineage | Giúp Terraform nhận diện phiên bản và nguồn gốc state khi kiểm tra ghi/khôi phục. | Locking tại thời điểm chạy. |
| Backend conditional write/lease | Ngăn ghi đè không hợp lệ theo cơ chế của dịch vụ. | Quy trình review và backup. |

Một backend có thể kết hợp nhiều cơ chế. Dù state có versioning, hai tiến trình vẫn cần locking hoặc concurrency control để phối hợp. Ngược lại, lock được giải phóng không có nghĩa state trước đó đã được backup.

## 13. Điều phối concurrency trong CI/CD

Nếu nhiều pipeline có thể triển khai cùng một môi trường, nên giới hạn concurrency theo state key hoặc workspace. Ví dụ, các job của cùng môi trường production được đưa vào một nhóm hàng đợi; các môi trường dev độc lập có thể chạy đồng thời nếu chúng dùng state riêng.

Các thực hành phù hợp:

- Đặt concurrency group theo môi trường và state key, không chỉ theo repository.
- Không chạy hai apply song song lên cùng workspace.
- Tách state theo ranh giới quản lý và vòng đời phù hợp.
- Dùng queue hoặc deployment environment trong CI/CD nếu nền tảng hỗ trợ.
- Cấu hình `-lock-timeout` đủ cho hàng đợi dự kiến nhưng vẫn có giới hạn.
- Bảo đảm job bị hủy có bước kết thúc và xử lý lock theo hướng dẫn runner.
- Ghi nhận commit, workspace, backend, pipeline ID và người phê duyệt trong log triển khai.

Plan cũng có thể cần lock tùy thao tác refresh và backend. Do đó, nếu nhiều plan chạy song song trên cùng state, chúng vẫn có thể cạnh tranh khóa dù không cùng apply. Có thể xếp hàng các thao tác cần state hoặc tối ưu quy trình để giảm thời gian giữ lock, nhưng không tắt locking chỉ để tăng concurrency.

## 14. Backend-specific locking

Mỗi backend có cơ chế khóa và công cụ chẩn đoán riêng. Ví dụ với S3 backend hiện đại, có thể bật lock file:

```hcl
terraform {
  backend "s3" {
    bucket       = "company-terraform-state"
    key          = "platform/prod/terraform.tfstate"
    region       = "ap-southeast-1"
    encrypt      = true
    use_lockfile = true
  }
}
```

Với S3 backend, lock file được tạo cạnh state object theo quy ước của backend. Cần bảo đảm IAM policy cho phép các thao tác cần thiết trên state và lock object, đồng thời bật versioning cho bucket nếu cần lịch sử state. Không chỉnh sửa hoặc xóa lock object thủ công để giải quyết contention.

Một số cấu hình cũ dùng DynamoDB table để locking cho S3 backend. Cơ chế DynamoDB locking đã được đánh dấu deprecated trong tài liệu Terraform hiện hành; với hệ thống đang dùng, hãy kiểm tra phiên bản Terraform, hướng dẫn migration và chính sách của tổ chức trước khi thay đổi backend. Không thay cơ chế locking production chỉ để xử lý một lock tạm thời.

Với HCP Terraform/Terraform Cloud, kiểm tra workspace đang chạy operation nào và dùng cơ chế queue/cancel/unlock chính thức của dịch vụ. Với backend khác, kiểm tra lease, lock record hoặc concurrency policy theo tài liệu nhà cung cấp.

## 15. Lỗi thường gặp và cách xử lý

| Biểu hiện | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| `Error acquiring the state lock` | Có tiến trình khác giữ cùng state | Đọc Lock Info và xác minh owner trước khi chờ hoặc xử lý. |
| Hết `-lock-timeout` | Job giữ lock chạy lâu hơn thời gian chờ | Kiểm tra tiến trình; điều chỉnh timeout theo thời lượng thực tế nếu phù hợp. |
| Lock còn sau khi runner bị hủy | Process kết thúc bất thường trước khi release lock | Xác minh runner đã dừng, sau đó xử lý stale lock theo quy trình. |
| Không tìm thấy lock ID hoặc force-unlock thất bại | Sai backend/workspace, lock đã được giải phóng hoặc ID không khớp | Xác nhận state path và lock metadata hiện tại. |
| Permission denied khi acquire/release | IAM/ACL thiếu quyền với state hoặc lock object | Kiểm tra quyền backend và audit log. |
| Backend không hỗ trợ locking | Loại backend hoặc cấu hình không có cơ chế lock | Dùng backend có concurrency control hoặc điều phối writer bên ngoài. |
| Nhiều pipeline liên tục tranh khóa | CI/CD không giới hạn concurrency theo state | Tạo queue/concurrency group và phân tách state phù hợp. |
| Người vận hành muốn xóa lock file trực tiếp | Chưa hiểu backend lock protocol | Dùng cơ chế unlock chính thức sau khi xác minh stale lock. |
| Force-unlock xong plan đề xuất nhiều thay đổi | State có thể không đồng bộ sau lần chạy bị gián đoạn | Xác minh resource thực tế, state và tạo plan mới để review. |

## 16. Quy trình xử lý lock contention

Khi một lệnh Terraform không lấy được khóa, thực hiện theo thứ tự:

1. Dừng việc retry liên tục để tránh tạo thêm áp lực lên backend.
2. Đọc toàn bộ Lock Info và ghi nhận ID, path, operation, owner, thời điểm tạo.
3. Xác nhận backend, workspace và state key của lệnh đang chạy.
4. Tìm pipeline/process owner và xác định nó đang hoạt động, đang chờ hay đã kết thúc.
5. Nếu tiến trình còn hoạt động, chờ nó hoàn tất hoặc phối hợp hủy qua CI/CD.
6. Nếu tiến trình đã kết thúc và lock còn tồn tại, xác minh không còn writer và xử lý stale lock theo backend.
7. Dùng `-lock-timeout` hợp lý cho lần chạy tiếp theo.
8. Kiểm tra state, chạy plan mới và review mọi hành động bất thường.
9. Ghi nhận nguyên nhân, thời lượng giữ lock và cải tiến concurrency nếu cần.

Không gỡ lock khi chưa xác định được owner. Nếu có nghi ngờ về trạng thái state hoặc tiến trình đang chạy, dừng apply và chuyển cho người quản trị backend/state xác minh.

## 17. Bài thực hành

Mục tiêu là mô phỏng lock contention trên một local backend trong thư mục lab riêng. Không thực hiện trên state production và không dùng `force-unlock` với state đang được nhóm khác sử dụng.

Tạo cấu hình tối giản:

```hcl
terraform {
  required_version = ">= 1.4.0"
}

resource "terraform_data" "lab" {
  input = {
    purpose = "state-lock-lab"
  }
}
```

Thực hiện các yêu cầu:

1. Chạy `terraform init` và tạo state lab bằng `terraform apply`.
2. Mở hai terminal tại cùng thư mục lab và xác nhận chúng dùng cùng backend/workspace.
3. Trong terminal A, chạy một thao tác Terraform đủ lâu trong môi trường lab để quan sát lock; không thêm sleep/script vào repository dùng chung.
4. Trong terminal B, chạy `terraform plan` và quan sát hành vi khi state đang bị khóa.
5. Thử `terraform plan -lock-timeout=30s` và ghi lại thời gian chờ cũng như kết quả.
6. Đọc Lock Info và xác định ID, path, operation, owner và thời điểm tạo.
7. Để terminal A kết thúc bình thường, xác nhận lock được giải phóng và terminal B có thể chạy lại.
8. Giải thích vì sao không nên dùng `-lock=false` hoặc force-unlock khi A vẫn đang hoạt động.
9. Dùng `terraform destroy` trong thư mục lab để dọn resource thử nghiệm.

Trong báo cáo, mô tả một tình huống stale lock sau khi runner bị dừng đột ngột và viết checklist xác minh trước khi dùng `terraform force-unlock LOCK_ID`. Không cần tạo stale lock thật để hoàn thành bài tập.

## Tự kiểm tra

- State locking bảo vệ điều gì khi nhiều tiến trình dùng chung backend?
- Vì sao một lệnh plan cũng có thể gặp tranh chấp khóa?
- Lock Info cho biết những thông tin nào về tiến trình sở hữu?
- `-lock-timeout=5m` có tác dụng gì khi lock được giải phóng trước thời hạn?
- Khi nào nên chờ tiến trình và khi nào có thể xem lock là stale?
- Vì sao `-lock=false` có thể gây rủi ro cho state?
- Điều kiện nào phải được xác minh trước khi dùng `terraform force-unlock`?
- Vì sao không nên xóa lock file hoặc lock record bằng tay?
- Locking khác versioning và state serial như thế nào?
- CI/CD nên điều phối concurrency theo workspace/state key ra sao?
