# Sử dụng state pull hoặc state push trong quy trình phục hồi có kiểm soát

## Vì sao cần quy trình phục hồi Terraform state?

Terraform state ánh xạ các địa chỉ resource trong cấu hình với những đối tượng thực tế do provider quản lý. State còn lưu metadata và thuộc tính cần thiết để Terraform lập kế hoạch cho lần chạy tiếp theo. Nếu state bị mất, ghi đè nhầm, hỏng hoặc không còn phản ánh đúng hạ tầng, Terraform có thể đề xuất tạo lại, thay thế hoặc xóa tài nguyên đang tồn tại.

`terraform state pull` và `terraform state push` là hai lệnh cấp thấp để đọc và ghi state. `state pull` lấy state của backend/workspace hiện tại và xuất ra stdout; `state push` gửi một state file đã có lên backend/workspace hiện tại. Chúng hữu ích trong điều tra và phục hồi, nhưng `state push` có thể thay thế toàn bộ state đích. Dùng sai backend, workspace, lineage hoặc phiên bản state có thể làm mất binding và gây ra kế hoạch hạ tầng nguy hiểm.

Trong module **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM**, cần coi state như dữ liệu vận hành nhạy cảm. Phục hồi có kiểm soát phải xác minh đúng môi trường, dừng các writer đồng thời, lưu bản state hiện tại, đánh giá nguồn backup và metadata, thực hiện thao tác ghi với locking, rồi kiểm tra state cùng plan trước khi cho phép apply.

## Phân biệt state pull và state push

| Lệnh | Hướng dữ liệu | Tác dụng | Rủi ro chính |
|---|---|---|---|
| `terraform state pull` | Backend/workspace hiện tại → stdout | Xuất state hiện hành để đọc, lưu backup hoặc so sánh | File đầu ra có thể chứa secret và thuộc tính nhạy cảm |
| `terraform state push FILE` | File state cục bộ → backend/workspace hiện tại | Ghi state được chỉ định vào state đích | Có thể ghi đè state mới hơn hoặc state của nhầm workspace |

`state pull` là thao tác đọc. `state push` là thao tác ghi và cần được xem như một hoạt động phục hồi có ảnh hưởng trực tiếp tới state đang dùng. Lệnh push không hợp nhất từng resource giữa hai state và cũng không tự so sánh state với toàn bộ tài nguyên cloud để quyết định phần nào an toàn. Nó gửi state file được chọn lên state đích theo các kiểm tra bảo vệ của Terraform.

### Khi nào nên dùng state pull?

- Tạo bản sao state hiện tại trước khi sửa chữa hoặc phục hồi.
- Kiểm tra metadata như `lineage`, `serial` và phiên bản định dạng.
- Đối chiếu resource address và output trong state.
- Lưu bằng chứng trước/sau một thao tác quản trị state.
- Chuẩn bị state file để chuyển qua một quy trình phục hồi đã được phê duyệt.

### Khi nào state push có thể phù hợp?

- Backend state bị ghi đè nhầm và cần khôi phục một snapshot đã xác minh.
- Một state file đã được phục hồi từ bản backup đáng tin cậy cần được đưa trở lại đúng backend/workspace.
- Quy trình xử lý sự cố đã xác nhận state đích và state nguồn thuộc cùng một lineage, và việc thay thế toàn bộ state là cần thiết.

Nếu chỉ cần sửa một binding hoặc địa chỉ resource, ưu tiên các thao tác có phạm vi hẹp hơn như `terraform state mv`, `terraform state rm`, `terraform import` hoặc import block. Không dùng `state push` để giải quyết một thay đổi nhỏ khi có thể thao tác đúng resource address.

## State chứa những gì và vì sao phải bảo vệ?

State thường chứa:

- Resource address và resource type do Terraform quản lý.
- ID/ARN hoặc định danh từ provider.
- Thuộc tính được provider đọc hoặc trả về.
- Quan hệ dependency và metadata của instance resource.
- Output của root module.
- Metadata phục vụ đồng bộ state như lineage và serial.
- Một số giá trị nhạy cảm mà Terraform cần để quản lý resource.

Đánh dấu một output hoặc variable là `sensitive` chỉ hạn chế cách Terraform hiển thị giá trị trong một số đầu ra; nó không đồng nghĩa state file được mã hóa ở mọi nơi. File được tạo bằng `terraform state pull` phải được coi là dữ liệu nhạy cảm tương đương state backend.

Khi lưu backup cục bộ:

- Dùng thư mục chỉ người có thẩm quyền mới đọc được.
- Bật encryption at rest trên volume hoặc kho backup.
- Dùng quyền file tối thiểu; trên hệ Unix có thể đặt `umask 077` trước khi tạo file.
- Không commit state vào Git, không đính kèm vào ticket công khai và không gửi qua chat không được bảo vệ.
- Đặt retention và xóa an toàn khi hết thời hạn.
- Ghi metadata kiểm toán như người tạo, thời điểm, backend/workspace và mục đích backup mà không ghi secret.

Ví dụ tạo bản sao cục bộ trong shell Bash:

```bash
umask 077
terraform state pull > state-before-recovery.tfstate
```

Lệnh này ghi state của backend/workspace đang được chọn vào file. Hãy bảo đảm thư mục hiện tại nằm trong vùng lưu trữ được bảo vệ và không đồng bộ tự động tới kho công khai.

## Xác định đúng backend và workspace trước khi đọc hoặc ghi

`terraform state pull` và `terraform state push` làm việc với backend đã được khởi tạo trong working directory hiện tại và workspace đang được chọn. Vì vậy, cùng một lệnh có thể đọc hoặc ghi state khác nhau tùy backend configuration, workspace, account và credentials.

Trước khi chạy lệnh state, xác minh:

1. Đúng repository và working directory của root module.
2. Đúng backend type và backend configuration.
3. Đúng workspace hoặc state key.
4. Đúng cloud account, subscription, project và region nếu có liên quan.
5. Đúng danh tính credential và quyền thao tác state.
6. Không có pipeline hoặc người vận hành khác đang plan/apply/write state.

Có thể kiểm tra workspace hiện tại bằng:

```bash
terraform workspace show
```

Nếu quy trình yêu cầu workspace cụ thể, chọn rõ ràng rồi kiểm tra lại:

```bash
terraform workspace select production
terraform workspace show
```

Không dựa vào tên branch hoặc tên thư mục để kết luận workspace đang được chọn. Với backend dùng key, bucket, container hoặc project, hãy đối chiếu backend reference với hồ sơ môi trường đã được phê duyệt. Không in credential hoặc toàn bộ backend config ra log để chứng minh đích.

Nếu chưa chắc backend/workspace là đích cần phục hồi, dừng trước `state push`. Không thử một state file trên production chỉ để xem Terraform phản hồi thế nào.

## Hiểu lineage và serial

State file có metadata quan trọng để Terraform bảo vệ thao tác push:

| Trường | Ý nghĩa | Cách dùng khi phục hồi |
|---|---|---|
| `lineage` | Định danh lịch sử của một state lineage | So sánh để xác nhận hai state thuộc cùng một lịch sử quản lý |
| `serial` | Số thứ tự phiên bản state trong lineage | Phát hiện state file cũ hơn state đích |
| `version` | Phiên bản định dạng state file | Xác định khả năng tương thích của công cụ |
| `terraform_version` | Phiên bản Terraform ghi state | Hỗ trợ điều tra lịch sử và tương thích |

Khi push, Terraform mặc định kiểm tra lineage và serial. Nếu lineage không khớp hoặc serial của file được push thấp hơn serial state đích, Terraform thường từ chối để tránh ghi đè state không liên quan hoặc state mới hơn. Những kiểm tra này là hàng rào an toàn, không phải điều phiền toái cần bỏ qua.

`terraform state pull` có thể nâng cấp biểu diễn state đầu ra lên định dạng mới nhất tương thích với phiên bản Terraform cục bộ. Vì vậy, khi cần phục hồi lịch sử backend chính xác, hãy giữ snapshot/version native của backend làm nguồn backup chính; file pull là một bản xuất hữu ích để kiểm tra và lưu trữ, nhưng không nhất thiết là bản byte-for-byte của object backend.

Có thể xem metadata mà không sửa file:

```bash
jq '{version, terraform_version, lineage, serial}' state-before-recovery.tfstate
jq '{version, terraform_version, lineage, serial}' recovered.tfstate
```

Hai file nên được đối chiếu về lineage, serial và nguồn gốc. Nếu lineage khác nhau, hãy xác minh lại backend/workspace và nguồn backup. Không dùng `-force` để hợp thức hóa một state có thể thuộc môi trường khác.

## Quy trình phục hồi an toàn

Một quy trình phục hồi có kiểm soát nên đi qua các cổng sau:

1. **Tạm dừng writer:** khóa pipeline apply và yêu cầu người vận hành không ghi state trong thời gian phục hồi.
2. **Xác minh đích:** kiểm tra working directory, backend, workspace, account/project và identity.
3. **Lưu state hiện tại:** dùng `terraform state pull` và giữ file trong vùng bảo vệ.
4. **Chọn nguồn backup:** xác định thời điểm, lineage, serial, nguồn tạo và tính toàn vẹn của file cần phục hồi.
5. **Đối chiếu nội dung:** kiểm tra resource address, ID/ARN, output và trạng thái hạ tầng thực tế.
6. **Quyết định thao tác:** xác định có cần thay toàn bộ state hay chỉ sửa một số binding.
7. **Push có kiểm soát:** chỉ push file đã xác minh vào đúng backend/workspace, giữ locking mặc định.
8. **Đọc lại state:** pull state sau phục hồi, kiểm tra metadata và resource list.
9. **Lập plan:** chạy plan mới và review mọi create/update/delete/replace trước khi apply.
10. **Ghi audit:** lưu người thực hiện, người phê duyệt, backup nguồn, digest, thời gian và kết quả.

```mermaid
flowchart TD
  A[Incident or suspected state damage] --> B[Pause all state writers]
  B --> C[Verify backend, workspace and identity]
  C --> D[Pull and protect current state]
  D --> E[Inspect candidate backup and lineage/serial]
  E --> F{Same intended state lineage?}
  F -->|No| G[Stop and investigate source/target]
  F -->|Yes| H{Whole-state restore required?}
  H -->|No| I[Use targeted state operation or import]
  H -->|Yes| J[Push verified backup with locking]
  J --> K[Pull back and inspect state]
  I --> K
  K --> L[Create and review a fresh plan]
  L --> M[Approve next action and record audit]
```

Không rút ngắn quy trình bằng cách push backup ngay khi phát hiện lỗi. Nếu có một lần apply khác đã thành công sau thời điểm backup, state cũ có thể bỏ sót resource mới hoặc chứa binding đã thay đổi.

## Bước 1: dừng các thao tác ghi state

Trước khi phục hồi, ngăn các pipeline có thể chạy `terraform apply`, `state push`, `import` hoặc các lệnh state khác trên cùng backend/key/workspace. Nếu nhiều runner cùng sử dụng state, cần xác định run nào đang hoạt động và chờ thao tác hợp lệ kết thúc.

Backend có hỗ trợ locking sẽ dùng lock cho các thao tác ghi state theo cơ chế backend. Không tắt locking bằng `-lock=false` để làm cho lệnh push chạy nhanh hơn. Lock không thay thế điều phối pipeline: một job khác có thể chạy sau khi lock được nhả và ghi state mới, vì vậy cần đóng băng writer trong cửa sổ phục hồi.

Nếu có lock bị giữ, xác minh không còn operation đang chạy trước khi xử lý. Không dùng `terraform force-unlock` theo phản xạ; mở khóa sai có thể cho phép hai thao tác cùng ghi state.

## Bước 2: pull và bảo vệ state hiện tại

Trước khi ghi đè, lưu state hiện tại của đúng workspace làm điểm quay lại và bằng chứng sự cố:

```bash
umask 077
terraform workspace show
terraform state pull > state-before-push.tfstate
```

Kiểm tra file được tạo và đọc metadata:

```bash
test -s state-before-push.tfstate
jq '{version, terraform_version, lineage, serial}' state-before-push.tfstate
```

Không đưa nội dung state vào stdout của CI nếu log được chia sẻ rộng. Có thể ghi metadata không nhạy cảm vào incident record, còn file state phải ở kho bảo mật có kiểm soát.

Nếu backend hỗ trợ version history hoặc snapshot, ghi lại version ID của bản hiện tại trước khi phục hồi. Version history của backend thường là một lớp bảo vệ quan trọng vì nó có thể giữ các phiên bản state độc lập với file pull cục bộ.

## Bước 3: xác minh state backup sẽ phục hồi

Nguồn backup có thể là:

- Version/snapshot do backend quản lý.
- File state đã được pull và lưu trong kho backup có kiểm soát.
- Bản sao được tạo trong một quy trình recovery trước đó.

Với mỗi candidate, ghi nhận nguồn, thời điểm, backend/workspace gốc, người tạo, lineage, serial và digest. Nếu file được chuyển qua nhiều hệ thống, xác minh digest theo manifest đã lưu.

Ví dụ tính và kiểm tra SHA-256 trên Linux:

```bash
sha256sum recovered.tfstate > recovered.tfstate.sha256
sha256sum --check recovered.tfstate.sha256
```

Digest chỉ chứng minh file hiện tại khớp với digest đã tạo; nó không chứng minh file là bản backup đúng hoặc an toàn. Cần đối chiếu metadata và resource thực tế trước khi dùng.

Kiểm tra metadata của file candidate:

```bash
jq '{version, terraform_version, lineage, serial}' recovered.tfstate
```

Nếu `lineage` khác state hiện tại, dừng và điều tra. Có thể file thuộc workspace khác, state mới được tạo lại hoặc nguồn backup không đúng. Không đổi lineage bằng chỉnh sửa JSON và không dùng `-force` để vượt qua dấu hiệu này nếu chưa xác minh được nguồn gốc.

Nếu serial candidate thấp hơn serial state hiện tại, candidate có thể là snapshot cũ hơn. Điều này không tự động có nghĩa backup sai, nhưng phục hồi sẽ đưa state về một thời điểm trước đó và có thể làm mất binding được tạo sau snapshot. Cần xác định các thay đổi hạ tầng đã xảy ra kể từ thời điểm đó và có kế hoạch đối chiếu/import sau phục hồi.

## Bước 4: chọn push toàn bộ hay sửa binding có phạm vi hẹp

`terraform state push` thay thế state của đích bằng state file được chỉ định. Không có thao tác merge tự động để giữ resource mới từ state hiện tại đồng thời lấy một số resource từ backup cũ.

Chỉ nên cân nhắc push toàn bộ khi:

- Đã xác minh đúng backend/workspace và lineage.
- Có bản sao state hiện tại trước khi ghi.
- Candidate là bản backup đáng tin cậy và được chọn có chủ đích.
- Đã đánh giá thay đổi hạ tầng kể từ thời điểm backup.
- Có người có thẩm quyền phê duyệt thao tác phục hồi.
- Đã có kế hoạch post-recovery kiểm tra state và plan.

Nếu chỉ thiếu một resource binding, hãy cân nhắc `terraform import` hoặc import block. Nếu resource address đổi do refactor, cân nhắc `terraform state mv`. Nếu một binding không còn đúng và resource đã bị xóa thực tế, `terraform state rm` có thể phù hợp sau khi xác minh. Các lệnh này cũng có rủi ro, nhưng phạm vi thường hẹp hơn việc thay toàn bộ state.

## Bước 5: push state có kiểm soát

Khi candidate đã được xác minh và quyết định phục hồi toàn bộ state được phê duyệt, dùng `terraform state push` trên đúng working directory, backend và workspace:

```bash
terraform workspace show
terraform state push recovered.tfstate
```

Giữ locking mặc định. Nếu backend hỗ trợ lock timeout và môi trường có thời gian chờ chuẩn, có thể đặt timeout phù hợp:

```bash
terraform state push -lock-timeout=5m recovered.tfstate
```

Nếu Terraform từ chối do lineage hoặc serial, không lặp lại với `-force` chỉ để vượt qua lỗi. Hãy đọc diagnostic, xác minh đích và candidate, rồi quyết định liệu đây có phải một tình huống rollback state thực sự hay là dấu hiệu đang chọn nhầm file/workspace.

### Vai trò và rủi ro của `-force`

`-force` bỏ qua các kiểm tra bảo vệ lineage/serial khi push. Đây là tùy chọn nguy hiểm vì có thể ghi state không liên quan hoặc state cũ hơn lên backend hiện tại. Nó không sửa chữa nội dung state và không xác minh tài nguyên cloud.

Chỉ cân nhắc `-force` trong một kế hoạch phục hồi được phê duyệt khi:

- Backend/workspace đích đã được xác minh độc lập.
- Candidate có lineage đúng và nguồn backup đáng tin cậy.
- Serial thấp hơn là kết quả được hiểu rõ của việc phục hồi về snapshot cũ.
- Đã pull và lưu state hiện tại ngay trước thao tác.
- Đã đóng băng tất cả writer và giữ locking mặc định.
- Đã đánh giá resource được tạo/xóa sau snapshot và có kế hoạch reconcile.
- Người chịu trách nhiệm state đã phê duyệt và ghi lại lý do override.

Ví dụ cú pháp để tham khảo trong runbook đã được phê duyệt:

```bash
terraform state push -force recovered.tfstate
```

Không dùng `-force` để xử lý lineage mismatch chưa giải thích được. Nếu lineage không khớp, ưu tiên dừng và tìm đúng state. Không chỉnh tay `serial` hoặc `lineage` để làm cho push được chấp nhận; các trường này mang ý nghĩa lịch sử và đồng bộ của state.

## Bước 6: xác minh sau khi push

Sau khi push thành công, đọc lại state từ backend và so sánh với candidate:

```bash
umask 077
terraform state pull > state-after-push.tfstate
jq '{version, terraform_version, lineage, serial}' state-after-push.tfstate
terraform state list
```

Kiểm tra:

- Workspace/backend vẫn là đích dự kiến.
- Lineage và serial phù hợp với kết quả push.
- Resource address cần quản lý có mặt trong state.
- ID/ARN khớp với tài nguyên thực tế.
- Output quan trọng có giá trị hợp lý.
- Không có resource ngoài phạm vi môi trường bị đưa vào state.

Không chỉ so sánh số lượng resource. Hai state có cùng số lượng nhưng binding tới ID khác nhau vẫn có thể dẫn tới thay đổi phá hủy. Với resource quan trọng, dùng `terraform state show ADDRESS` để xem định danh và thuộc tính không nhạy cảm cần đối chiếu; tránh in toàn bộ state vào log.

## Bước 7: lập plan mới và review trước apply

Sau phục hồi state, chạy một plan mới để Terraform refresh và so sánh state với cấu hình cùng remote infrastructure. Plan là bước kiểm chứng, không phải bước tự động sửa mọi khác biệt.

```bash
terraform plan -out=post-recovery.tfplan
```

Review từng nhóm action:

| Action trong plan | Câu hỏi cần trả lời |
|---|---|
| Create | Resource có thật sự chưa tồn tại, hay state bị thiếu binding? Có nguy cơ tạo trùng không? |
| Update in-place | Giá trị nào bị thay đổi? Đây có phải drift đã được chấp nhận không? |
| Delete | Resource có còn được workload sử dụng không? Có phải do state backup không chứa binding mới? |
| Replace | Vì sao Terraform muốn thay resource? Có thể gây downtime hoặc mất dữ liệu không? |
| No changes | State, cấu hình và remote reality có thực sự nhất quán trong phạm vi Terraform quản lý không? |

Không apply một plan có destroy/replace ngoài dự kiến chỉ để “đồng bộ state”. Nếu state phục hồi cũ hơn hạ tầng, có thể cần import các resource được tạo sau snapshot hoặc thực hiện một quy trình reconcile riêng. Nếu plan có thay đổi nguy hiểm, dừng, giữ bằng chứng và điều tra trước khi apply.

`terraform plan -refresh-only` có thể giúp xem thay đổi remote nào sẽ được ghi nhận vào state, nhưng nó không khôi phục những binding đã mất khỏi state và không thay thế việc import resource. Dùng nó đúng mục đích: đồng bộ thông tin remote vào các resource mà state hiện tại đã biết.

## Các kịch bản phục hồi thường gặp

### Kịch bản 1: state hiện tại bị ghi đè nhầm

Nếu backend có version history, xác định version ngay trước thao tác sai. Lưu state hiện tại bằng `state pull`, xác minh snapshot trước đó cùng lineage, đánh giá các thay đổi đã xảy ra sau snapshot và phục hồi theo quy trình được phê duyệt. Nếu serial snapshot thấp hơn state hiện tại, Terraform có thể từ chối push; chỉ xử lý override khi đã chứng minh rollback là chủ đích và có approval.

### Kịch bản 2: file local state bị mất nhưng backend remote vẫn đúng

Nếu backend remote còn state tốt, khởi tạo đúng working directory/backend theo quy trình chuẩn rồi dùng `terraform state pull` để xuất state phục vụ kiểm tra hoặc backup. Không cần push một file cũ lên remote chỉ vì local file bị mất. Xác minh workspace và credentials trước khi tiếp tục plan.

### Kịch bản 3: một số resource binding bị mất

Nếu state còn lại phần lớn binding đúng nhưng thiếu một resource, ưu tiên import resource bị thiếu vào đúng address. Trước khi import, xác minh resource ID, provider alias, module address và workspace. Sau import, chạy plan để xác nhận Terraform không đề xuất tạo trùng hoặc thay resource.

### Kịch bản 4: backup thuộc workspace hoặc lineage khác

Dừng phục hồi. Kiểm tra backend key, workspace, account/project và nguồn backup. Không dùng `-force` để đẩy state của môi trường khác vào đích hiện tại. Tìm đúng snapshot hoặc khôi phục theo một kế hoạch migration state riêng nếu thực sự cần chuyển ownership.

### Kịch bản 5: state cũ hơn hạ tầng hiện tại

State backup có thể không chứa các resource được tạo sau thời điểm backup hoặc chứa thuộc tính trước lần cập nhật gần nhất. So sánh inventory, audit log, deployment history và ID/ARN. Sau khi push được phê duyệt, import các resource bị thiếu hoặc reconcile binding theo từng trường hợp; review plan mới trước khi apply bất kỳ thay đổi nào.

### Kịch bản 6: backend version history có bản phục hồi tốt

Nếu backend hỗ trợ khôi phục phiên bản object/state, ưu tiên dùng cơ chế snapshot/version native theo quy trình của backend. Sau khi restore, pull lại state để xác nhận metadata và resource list. Việc restore version ở backend vẫn cần kiểm tra lineage/serial, writer concurrency và plan hậu phục hồi; không giả định thao tác rollback backend tự giải quyết toàn bộ consistency.

## Locking và phối hợp nhiều người vận hành

State locking giúp ngăn các thao tác ghi đồng thời nếu backend hỗ trợ. Khi chạy `state push`, giữ locking mặc định và chỉ thao tác khi không có writer khác. Nếu cần `-lock-timeout`, chọn thời gian chờ phù hợp với runbook; không tắt lock để vượt qua một thao tác đang hoạt động.

Lock không giải quyết được mọi vấn đề concurrency. Pipeline khác có thể bắt đầu sau khi thao tác phục hồi kết thúc, nên cần:

- Tạm dừng pipeline apply trong cửa sổ recovery.
- Thông báo người vận hành không chạy lệnh state trên cùng backend/workspace.
- Ghi lại incident/change ID và người chịu trách nhiệm.
- Chỉ mở lại writer sau khi plan hậu phục hồi đã được review.
- Theo dõi lần apply đầu tiên sau recovery và giữ audit log.

Nếu dùng nhiều workspace hoặc nhiều state key, phạm vi đóng băng phải bao phủ đúng state bị ảnh hưởng và các pipeline có thể ghi vào nó. Không dừng toàn bộ hệ thống không liên quan nếu không cần thiết.

## Bảo vệ backup và bằng chứng phục hồi

Một bộ bằng chứng phục hồi tối thiểu nên có:

- Incident/change reference và lý do phục hồi.
- Backend reference và workspace đã xác minh.
- Người thực hiện, người phê duyệt và thời điểm.
- State pull trước thao tác và digest của file.
- Nguồn backup candidate, thời điểm, lineage và serial.
- Kết quả `state push` và có dùng `-force` hay không.
- State pull sau thao tác và digest.
- Plan hậu phục hồi, review decision và các action còn lại.
- Kết quả reconcile/import nếu có.

Không lưu bản state trong cùng nơi có quyền đọc rộng như log pipeline mặc định. Artifact phục hồi cần encryption, ACL, retention và audit phù hợp. Khi chia sẻ bằng chứng, ưu tiên metadata và digest; chỉ cấp quyền truy cập state file cho người thực sự cần.

## Những lỗi thường gặp

**Push nhầm workspace.** Cùng một file có thể được gửi vào state của môi trường khác. Kiểm tra workspace, backend reference, account và working directory ngay trước push.

**Dùng backup cũ mà không kiểm tra serial.** Backup có thể thiếu binding được tạo sau snapshot. So sánh serial và đối chiếu deployment history, không coi backup mới nhất trong thư mục cá nhân là nguồn đúng.

**Dùng `-force` để vượt qua mọi diagnostic.** Tùy chọn này bỏ qua kiểm tra lineage/serial, không sửa state và không chứng minh resource mapping đúng. Chỉ dùng cho rollback có chủ đích được phê duyệt.

**Coi state push là merge.** Push thay thế state đích bằng file nguồn; các binding không có trong file có thể biến mất. Nếu chỉ cần sửa một resource, dùng thao tác có phạm vi hẹp.

**Tắt locking.** `-lock=false` có thể cho phép writer khác thay đổi state trong lúc phục hồi. Giữ locking và đóng băng pipeline cùng phạm vi.

**Apply ngay sau khi push.** Plan có thể đề xuất create, delete hoặc replacement do state cũ. Luôn pull lại, kiểm tra resource address/ID và review plan mới.

**Tin rằng state pull là backup duy nhất.** File pull là bản xuất hữu ích nhưng có thể được nâng cấp định dạng bởi CLI; dùng version history/snapshot backend nếu có và lưu thêm bản sao bảo vệ.

**Đưa state vào Git hoặc log CI.** State có thể chứa secret và dữ liệu nội bộ. Lưu ở kho backup được mã hóa, giới hạn quyền và có retention.

**Dùng refresh-only để khôi phục binding bị mất.** Refresh-only chỉ cập nhật thuộc tính cho resource state đã biết; resource không có binding cần được import hoặc xử lý riêng.

## Checklist phục hồi state pull/push

| Hạng mục | Điều kiện đạt |
|---|---|
| Ownership | Có người chịu trách nhiệm và approval cho thao tác state write |
| Writer freeze | Pipeline và operator khác đã dừng ghi state liên quan |
| Backend/workspace | Đúng working directory, backend, key, workspace, account/project |
| Identity | Credential có quyền tối thiểu và đúng môi trường |
| Current backup | Đã pull và bảo vệ state hiện tại trước khi push |
| Candidate source | Backup có nguồn, thời điểm, lineage, serial và digest được xác minh |
| Lineage | Cùng state lineage dự kiến; mismatch được điều tra, không bypass tùy tiện |
| Serial | Hiểu rõ quan hệ serial và tác động của việc rollback về snapshot cũ |
| Push decision | Đã xác định cần thay toàn bộ state hay dùng thao tác targeted/import |
| Locking | Giữ locking mặc định; không dùng `-lock=false` để né concurrency |
| Force | Không dùng mặc định; nếu cần có approval và lý do phục hồi cụ thể |
| Post-push readback | Đã pull lại, kiểm tra lineage/serial, resource address và ID/ARN |
| Plan review | Plan mới đã được review; không apply destroy/replace ngoài dự kiến |
| Audit | Có incident/change ID, actor, approver, thời gian và kết quả |
| Backup security | State file được mã hóa, giới hạn quyền, không commit/log công khai |

## Kết luận

`terraform state pull` giúp xuất state của backend/workspace hiện tại để kiểm tra và lưu bản sao; `terraform state push` đưa một state file lên state đích và có thể thay thế toàn bộ binding đang được quản lý. Phục hồi an toàn cần dừng writer, xác minh backend/workspace, lưu state hiện tại, kiểm tra nguồn backup cùng lineage/serial, giữ locking và chỉ push khi đã xác định đúng đích. `-force` bỏ qua hàng rào lineage/serial nên chỉ được cân nhắc trong rollback có chủ đích, được phê duyệt và có bằng chứng đầy đủ. Sau push, pull lại state, kiểm tra resource ID và lập plan mới để review trước apply. Khi chỉ cần sửa một binding, ưu tiên import hoặc state operation có phạm vi hẹp. Quy trình này giảm nguy cơ ghi đè nhầm state, mất resource mapping và tạo thay đổi hạ tầng không mong muốn.
