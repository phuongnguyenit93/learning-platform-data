# Chuẩn bị phương án khôi phục và đánh giá giới hạn hạ phiên bản state

**Chương: Quản lý phiên bản**

Trong module **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM**, người học thực hành quản lý hạ tầng bằng Terraform và HCL, từ provider, resource, module đến quy trình plan/apply và đồ thị phụ thuộc. Khi nâng cấp Terraform CLI hoặc provider, cấu trúc state có thể được cập nhật để phù hợp với phiên bản mới. Nếu sau đó cần quay lại phiên bản cũ, việc khôi phục không đơn giản là cài lại binary cũ hoặc chép một file state cũ vào backend.

Một kế hoạch khôi phục cần phân biệt ba đối tượng: mã cấu hình HCL, phiên bản Terraform/provider và state snapshot. Mỗi đối tượng có vòng đời và giới hạn tương thích riêng. Rollback mã cấu hình có thể đưa hệ thống về một phiên bản HCL trước đó; downgrade CLI hoặc provider có thể bị giới hạn bởi định dạng state và schema đã được nâng cấp; restore state snapshot chỉ khôi phục dữ liệu Terraform ghi nhớ, không tự đưa tài nguyên cloud trở lại trạng thái cũ.

Bài học này trình bày cách chuẩn bị snapshot trước nâng cấp, hiểu lineage và serial, đánh giá khả năng tương thích khi hạ phiên bản, khôi phục state từ backend hoặc bản sao, và xác minh hạ tầng sau khi phục hồi.

## 1. Phân biệt rollback cấu hình, downgrade công cụ và restore state

Ba thao tác thường bị gọi chung là rollback nhưng giải quyết các vấn đề khác nhau:

| Thao tác | Thành phần được đưa về trước | Điều không tự động xảy ra |
|---|---|---|
| Revert cấu hình | HCL, module source, biến và lock file trong repository | Không tự khôi phục state hoặc tài nguyên đã thay đổi |
| Downgrade Terraform/provider | Binary Terraform CLI hoặc provider plugin | Không bảo đảm phiên bản cũ đọc được state/schema mới |
| Restore state | State snapshot đã lưu trước đó | Không đảo ngược thay đổi đã thực hiện trên cloud |

Ví dụ, một lần apply đã thay đổi loại instance và cập nhật state. Revert commit HCL chỉ đưa cấu hình về giá trị cũ; plan tiếp theo có thể đề xuất thay đổi instance trở lại. Nếu muốn dùng Terraform CLI cũ, còn phải kiểm tra state format và provider schema. Nếu restore state snapshot trước lần apply, hạ tầng vẫn có thể đang ở loại instance mới, do đó state và thực tế có thể lệch nhau.

Trước khi chọn phương án, cần xác định mục tiêu phục hồi: đưa mã nguồn về bản ổn định, khôi phục khả năng chạy Terraform, khôi phục dữ liệu state bị hỏng hay đưa hạ tầng thực tế về trạng thái trước sự cố.

## 2. State snapshot lưu những gì?

Terraform State là dữ liệu Terraform dùng để ghi nhớ binding giữa resource address và đối tượng thực tế, cùng các thuộc tính và metadata cần thiết để lập kế hoạch. Một snapshot có thể chứa:

- Resource instances và module instances đang được quản lý.
- Định danh do provider trả về, như VPC ID, instance ID hoặc database identifier.
- Thuộc tính resource đã được đọc hoặc ghi nhận.
- Provider configuration association cần cho vòng đời resource.
- Root module outputs.
- Metadata về định dạng state, lineage và serial.

State không phải bản sao đầy đủ của hạ tầng cloud. Nó cũng không phải bản backup của dữ liệu ứng dụng, volume hay database. Khôi phục state không đồng nghĩa khôi phục dữ liệu nghiệp vụ hoặc cấu hình dịch vụ bên ngoài Terraform.

State có thể chứa thông tin nhạy cảm, kể cả thuộc tính được đánh dấu sensitive. Mọi bản sao state, file pull, backup và artifact khôi phục cần được bảo vệ như dữ liệu nhạy cảm.

## 3. State format version, Terraform version, lineage và serial

Một state snapshot có metadata giúp Terraform xác định định dạng và lịch sử của nó:

| Metadata | Vai trò |
|---|---|
| State format version | Cho biết phiên bản định dạng dữ liệu state |
| Terraform version | Phiên bản Terraform đã ghi snapshot |
| Lineage | Định danh dòng lịch sử của state |
| Serial | Số thứ tự snapshot trong cùng lineage |

**Lineage** giúp phân biệt các state độc lập. Khi phục hồi hoặc đẩy state, cần chắc chắn snapshot thuộc đúng state và workspace. Không lấy state từ một môi trường khác chỉ vì tên resource giống nhau.

**Serial** giúp nhận biết snapshot nào mới hơn trong cùng lineage. Một snapshot cũ có thể có serial thấp hơn state hiện tại. Terraform sử dụng lineage và serial như một phần của các kiểm tra bảo vệ khi ghi state.

Không sửa thủ công các trường metadata này để vượt qua lỗi tương thích hoặc ghi đè. Thay đổi sai có thể khiến Terraform chấp nhận một snapshot không đúng nguồn hoặc từ chối thao tác cần thiết.

## 4. Vì sao hạ phiên bản Terraform có thể không khả thi?

Terraform CLI mới có thể ghi state theo định dạng hoặc metadata mà CLI cũ không hiểu. Một CLI cũ có thể từ chối đọc state được ghi bởi phiên bản mới hơn. Việc hạ binary không tự chuyển state về định dạng cũ.

Các giới hạn cần đánh giá:

- State format mới có thể không được CLI cũ hỗ trợ.
- Một số tính năng cấu hình hoặc cú pháp HCL mới có thể không tồn tại trong CLI cũ.
- Provider plugin mới có thể ghi schema state mà provider cũ không đọc được.
- Module hoặc provider source có thể yêu cầu Terraform version cao hơn.
- Lock file và các ràng buộc phiên bản có thể không phù hợp với toolchain cũ.

Không giả định rằng mọi phiên bản Terraform có thể đọc state của mọi phiên bản khác. Khả năng tương thích cần được xác minh theo phiên bản cụ thể, tài liệu phát hành và thử nghiệm trên bản sao state trong môi trường cô lập.

## 5. Provider schema có thể khiến downgrade khó hơn

Provider định nghĩa schema cho resource và data source. Khi nâng cấp provider, provider mới có thể thay đổi cách biểu diễn thuộc tính hoặc thực hiện state migration để chuyển dữ liệu cũ sang schema mới.

Một số thay đổi tương thích ngược; một số thay đổi cần migration; một số phiên bản provider cũ không thể hiểu state đã được provider mới ghi lại.

Ví dụ về rủi ro:

1. Provider phiên bản cũ lưu thuộc tính theo schema A.
2. Provider mới nâng cấp state sang schema B khi đọc hoặc ghi resource.
3. Sau đó người vận hành khôi phục lock file để dùng provider cũ.
4. Provider cũ không hiểu schema B và có thể báo lỗi khi refresh, plan hoặc thao tác resource.

Không phải mọi provider upgrade đều thay đổi schema state, nhưng cần xem changelog và migration notes trước khi nâng cấp. Không dựa vào việc provider cũ vẫn cài được để kết luận nó có thể quản lý state hiện tại.

## 6. Lock file và ràng buộc phiên bản

File **.terraform.lock.hcl** ghi nhận phiên bản provider đã được chọn cùng checksum của package. Nó giúp các lần khởi tạo trong cùng cấu hình dùng provider nhất quán.

Ví dụ ràng buộc provider:

~~~hcl
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}
~~~

Ràng buộc trên cho phép các phiên bản tương thích trong nhánh 5.x theo quy tắc pessimistic constraint. Lock file ghi nhận phiên bản cụ thể được chọn trong quá trình khởi tạo.

Khi nâng cấp có chủ đích, **terraform init -upgrade** có thể chọn phiên bản provider mới thỏa mãn constraint và cập nhật lock file. Đây không phải lệnh rollback. Nếu cần quay về provider version trước đó, cần xác định constraint cho phép phiên bản đó, khôi phục hoặc cập nhật lock file có kiểm soát, rồi xác minh state schema có tương thích.

Không xóa lock file để xử lý lỗi downgrade. Xóa file có thể khiến Terraform chọn phiên bản provider khác và làm tăng số biến cần kiểm tra.

## 7. Chuẩn bị trước khi nâng cấp Terraform hoặc provider

Một phương án phục hồi nên được chuẩn bị trước khi chạy nâng cấp:

1. Ghi nhận Terraform CLI version hiện tại.
2. Ghi nhận provider versions từ lock file.
3. Ghi nhận module source và version/ref.
4. Xác định backend, workspace và state key đang sử dụng.
5. Chạy plan và lưu kết quả review theo quy trình.
6. Tạo state snapshot hoặc backup trước nâng cấp.
7. Xác minh bản backup đọc được và thuộc đúng lineage/workspace.
8. Đọc changelog, deprecation và state migration notes của Terraform/provider.
9. Kiểm tra phiên bản cũ có thể đọc state sau nâng cấp hay không.
10. Xác định người chịu trách nhiệm và điều kiện dừng/khôi phục.

Ví dụ ghi nhận toolchain:

~~~bash
terraform version
terraform providers
terraform workspace show
terraform state list
~~~

Lưu ý rằng các lệnh đọc state có thể hiển thị dữ liệu nhạy cảm. Không đưa output đầy đủ vào log công khai hoặc ticket có quyền truy cập rộng.

## 8. Tạo bản sao state trước thay đổi

Với state có thể truy cập qua Terraform CLI, có thể xuất snapshot hiện tại:

~~~bash
terraform state pull > state-before-upgrade.tfstate
~~~

File tạo ra chứa state snapshot và có thể bao gồm secret hoặc thuộc tính nhạy cảm. Lưu file trong kho backup riêng tư, mã hóa theo chính sách, giới hạn quyền truy cập và đặt thời hạn lưu.

Với remote backend, nên bật versioning hoặc state history theo khả năng dịch vụ:

| Backend | Cơ chế lưu phiên bản cần xem xét |
|---|---|
| Amazon S3 | Bucket versioning và quyền truy cập object versions |
| Google Cloud Storage | Object versioning và retention |
| Azure Blob Storage | Blob versioning, soft delete hoặc snapshot theo dịch vụ |
| HCP Terraform/Terraform Enterprise | State version history và quyền restore |
| Local backend | Bản sao state được bảo vệ và file backup do quy trình quản lý |

Không mặc định các tính năng versioning đã bật. Cần kiểm tra cấu hình backend, quyền đọc/khôi phục và thử nghiệm quy trình phục hồi trước khi dựa vào chúng.

## 9. Khác biệt giữa backup state và backup dữ liệu hạ tầng

Backup state bảo vệ dữ liệu Terraform dùng để theo dõi resource. Nó không backup dữ liệu trong database, file system, object storage hoặc hệ thống ứng dụng.

| Loại backup | Phục hồi được gì? | Ví dụ |
|---|---|---|
| Terraform state snapshot | Binding, thuộc tính và outputs mà Terraform đã ghi nhận | State trước lần nâng cấp |
| Backup cấu hình | HCL, module source, biến và lock file | Git commit hoặc release tag |
| Backup dữ liệu dịch vụ | Dữ liệu ứng dụng và nội dung lưu trữ | Database snapshot, object version, volume backup |
| Backup backend | State object và lịch sử phiên bản theo dịch vụ | S3 object version hoặc HCP state version |

Một kế hoạch rollback database cần backup dữ liệu database và quy trình restore riêng. Khôi phục Terraform state cũ không thể khôi phục bản ghi đã bị xóa khỏi database.

## 10. Phục hồi state từ remote backend

Nếu state bị hỏng hoặc một lần nâng cấp ghi snapshot không mong muốn, có thể cần khôi phục phiên bản trước từ backend. Trình tự tổng quát:

1. Dừng các pipeline và thao tác Terraform đang ghi vào state.
2. Xác nhận đúng backend, workspace và state key.
3. Ghi lại state hiện tại để có điểm phục hồi nếu cần.
4. Chọn snapshot trước sự cố dựa trên thời điểm, lineage và serial.
5. Thực hiện restore bằng cơ chế được backend hỗ trợ.
6. Xác minh quyền truy cập, version và trạng thái khóa.
7. Chạy plan để so sánh state đã phục hồi với hạ tầng hiện tại.
8. Chỉ tiếp tục apply sau khi hiểu mọi thay đổi mà plan đề xuất.

Với S3, có thể cần khôi phục object version đã chọn theo quy trình quản trị bucket. Với GCS hoặc Azure Blob, dùng cơ chế khôi phục object/blob version tương ứng. Với HCP Terraform, sử dụng state version history theo quyền và quy trình của workspace.

Không thay object state trong khi một apply khác đang chạy. State locking giúp phối hợp các thao tác Terraform, nhưng thao tác khôi phục trực tiếp qua storage console/API cũng phải được điều phối để tránh ghi đè state mới.

## 11. Khôi phục local state

Với local backend, state thường nằm trong file **terraform.tfstate**. Tùy thao tác, Terraform có thể tạo file backup **terraform.tfstate.backup**. Người vận hành cũng có thể lưu bản sao riêng trước khi nâng cấp.

Quy trình khôi phục local:

1. Dừng mọi tiến trình Terraform đang dùng thư mục làm việc.
2. Sao lưu file state hiện tại trước khi thay đổi.
3. Xác định bản backup đúng root module và workspace.
4. Đối chiếu thời điểm, lineage và serial nếu có.
5. Khôi phục file theo quy trình nội bộ.
6. Chạy lệnh đọc state và plan để xác minh.

Không dùng một file state lấy từ máy khác hoặc workspace khác nếu chưa xác minh nguồn gốc. File cùng tên không có nghĩa là cùng state.

## 12. Dùng terraform state push một cách thận trọng

Terraform có lệnh **terraform state push** để ghi state file vào state hiện tại. Đây là thao tác nhạy cảm vì có thể thay thế snapshot đang được backend quản lý.

Ví dụ cú pháp:

~~~bash
terraform state push recovered.tfstate
~~~

Terraform thực hiện các kiểm tra bảo vệ, bao gồm kiểm tra lineage và serial trong những tình huống tương ứng. Nếu dữ liệu không phù hợp, lệnh có thể bị từ chối để tránh ghi đè state mới hơn hoặc state thuộc một lineage khác.

Tùy chọn **-force** bỏ qua một số kiểm tra bảo vệ. Không dùng tùy chọn này như cách xử lý lỗi thông thường. Chỉ cân nhắc trong quy trình phục hồi được phê duyệt, sau khi đã xác minh nguồn snapshot, backend, workspace, lineage, serial và đã sao lưu state hiện tại.

State push không thay đổi tài nguyên cloud. Sau khi ghi state, luôn cần plan và đối chiếu với thực tế trước khi apply.

## 13. Đánh giá khả năng hạ Terraform CLI

Trước khi chạy CLI cũ, hãy kiểm tra:

- Phiên bản cũ có hỗ trợ state format hiện tại không?
- Cấu hình HCL có dùng cú pháp hoặc tính năng chỉ có ở phiên bản mới không?
- Provider requirements có cho phép chạy với CLI cũ không?
- Các module được gọi có khai báo required_version cao hơn không?
- Provider versions trong lock file có tương thích với CLI cũ không?
- Có thể thử trên bản sao state và backend cô lập không?

Ràng buộc **required_version** giúp khai báo phiên bản Terraform mà cấu hình hỗ trợ:

~~~hcl
terraform {
  required_version = ">= 1.5.0, < 2.0.0"
}
~~~

Ràng buộc này là kiểm tra tương thích của cấu hình; nó không tự cài đặt đúng binary và không chuyển state về định dạng cũ.

Nếu CLI cũ từ chối state do phiên bản mới ghi, không cố sửa trường version trong JSON hoặc ép lệnh ghi state. Hãy dùng phiên bản Terraform tương thích để phục hồi, hoặc khôi phục snapshot được tạo trước lần nâng cấp và xác minh trên môi trường cô lập.

## 14. Đánh giá khả năng downgrade provider

Để quay lại provider version cũ:

1. Xác định provider version trước nâng cấp từ lock file hoặc commit đã phát hành.
2. Kiểm tra constraint trong root và child modules có cho phép phiên bản đó không.
3. Đọc changelog của các phiên bản liên quan để tìm state migration hoặc breaking changes.
4. Khôi phục lock file hoặc điều chỉnh constraint trong một thay đổi được review.
5. Chạy init trong môi trường thử nghiệm với provider version dự kiến.
6. Kiểm tra provider có đọc được state snapshot hiện tại không.
7. Chạy plan và xác định mọi thay đổi bất thường.

Khôi phục lock file chỉ chọn lại provider package; nó không tự đảo ngược state schema đã được nâng cấp. Nếu provider mới đã chuyển state sang schema mà bản cũ không hỗ trợ, có thể cần phục hồi state snapshot trước lần migration, sau khi đánh giá tác động lên hạ tầng thực tế.

Không downgrade provider chỉ vì một resource có lỗi. Xác định lỗi do cấu hình, API, quyền, provider bug hay schema trước khi quyết định.

## 15. Vì sao restore state cũ có thể tạo drift?

Giả sử state S0 ghi nhận instance có loại **t3.small**. Một lần apply sau đó đổi instance thành **t3.medium** và ghi state S1. Nếu khôi phục S0, state lại ghi nhận giá trị cũ trong khi cloud vẫn đang chạy **t3.medium**.

Khi chạy plan, Terraform refresh có thể đọc giá trị thực tế và đề xuất thay đổi để đưa hạ tầng về cấu hình hiện tại. Tùy cấu hình, provider và hành động đã xảy ra, plan có thể đề xuất update, replacement hoặc những thay đổi khác.

Điều này cho thấy:

- Restore state không phải rollback tài nguyên.
- Snapshot cũ có thể không phản ánh các thay đổi cloud đã xảy ra sau đó.
- Một plan sau restore là bắt buộc để xác định chênh lệch.
- Không apply tự động chỉ vì state đã được khôi phục thành công.

Nếu hạ tầng thực tế là trạng thái mong muốn, có thể cần cập nhật HCL hoặc dùng quy trình refresh-only đã review để ghi nhận thực tế. Nếu muốn đưa hạ tầng về trạng thái trước sự cố, phải lập kế hoạch thay đổi cloud riêng, có đánh giá downtime và dữ liệu.

## 16. Phân biệt phục hồi state và phục hồi hạ tầng

| Mục tiêu | Hành động chính | Bằng chứng cần kiểm tra |
|---|---|---|
| State snapshot bị hỏng | Restore snapshot hợp lệ | Lineage, serial, state list và plan |
| HCL phát hành lỗi | Revert commit hoặc release cấu hình | Diff, validate và plan |
| Provider mới gây lỗi | Đánh giá downgrade hoặc bản vá provider | Changelog, lock file và plan trên bản sao |
| Terraform CLI mới không tương thích công cụ cũ | Giữ toolchain tương thích hoặc khôi phục snapshot phù hợp | CLI version và state format |
| Cloud resource bị thay đổi ngoài ý muốn | Kế hoạch khôi phục tài nguyên qua provider/API | Backup dịch vụ, plan, health check |
| Dữ liệu ứng dụng bị mất | Restore backup dữ liệu của dịch vụ | Kiểm tra tính toàn vẹn và RPO/RTO |

Trong một sự cố thực tế, có thể cần phối hợp nhiều hành động. Hãy xác định thứ tự để state, HCL và hạ tầng cuối cùng hội tụ về cùng một trạng thái được chấp nhận.

## 17. Quy trình khôi phục sau một lần nâng cấp thất bại

Một quy trình có kiểm soát có thể thực hiện như sau:

1. **Đóng băng thay đổi:** tạm dừng các pipeline apply và thao tác thủ công trên state.
2. **Xác định phạm vi:** ghi nhận root module, workspace, backend, Terraform version và provider versions.
3. **Thu thập bằng chứng:** giữ log, plan artifact, commit, lock file và state snapshot hiện tại.
4. **Chọn mục tiêu:** quyết định cần revert HCL, downgrade CLI/provider, restore state hay phục hồi tài nguyên cloud.
5. **Kiểm tra tương thích:** đánh giá state format, provider schema và module constraints.
6. **Khôi phục trên bản sao:** thử toolchain và snapshot trong môi trường cô lập trước khi thay production state.
7. **Thực hiện phục hồi:** dùng quy trình backend hoặc Terraform phù hợp, có người chịu trách nhiệm.
8. **Plan và review:** đọc toàn bộ create/update/delete/replace và xác minh account, region, workspace.
9. **Apply có kiểm soát:** chỉ apply khi plan phản ánh đúng mục tiêu phục hồi và được phê duyệt.
10. **Xác minh sau phục hồi:** kiểm tra tài nguyên, dữ liệu dịch vụ, outputs, log và state mới.
11. **Mở lại pipeline:** cập nhật toolchain pinning và ghi nhận quyết định phục hồi.

~~~mermaid
flowchart TD
    A[Upgrade thất bại] --> B[Đóng băng apply và giữ bằng chứng]
    B --> C{Mục tiêu phục hồi?}
    C -->|HCL hoặc module| D[Revert cấu hình và review plan]
    C -->|CLI hoặc provider| E[Kiểm tra tương thích phiên bản và state]
    C -->|State snapshot| F[Chọn snapshot đúng backend và workspace]
    C -->|Tài nguyên hoặc dữ liệu| G[Phục hồi dịch vụ theo backup riêng]
    E --> H[Thử trên môi trường cô lập]
    F --> H
    D --> I[Plan và review toàn bộ tác động]
    G --> I
    H --> I
    I --> J[Apply có phê duyệt nếu cần]
    J --> K[Xác minh state và hạ tầng]
~~~

## 18. Những sai lầm thường gặp khi downgrade hoặc restore

| Sai lầm | Hậu quả | Cách xử lý |
|---|---|---|
| Cài Terraform CLI cũ rồi chạy ngay trên state mới | CLI cũ có thể không đọc được state format | Kiểm tra tương thích trên bản sao trước |
| Nghĩ restore state sẽ rollback cloud | State và tài nguyên thực tế lệch nhau | Plan và phục hồi hạ tầng riêng |
| Dùng state backup của workspace khác | Binding có thể trỏ sai tài nguyên | Xác minh backend, key, workspace và lineage |
| Dùng provider cũ sau khi state đã migration | Provider cũ có thể không hiểu schema mới | Kiểm tra changelog và thử state copy |
| Xóa lock file để downgrade | Terraform có thể chọn provider khác ngoài dự kiến | Khôi phục lock file có kiểm soát |
| Dùng init -upgrade khi muốn quay về bản cũ | Provider có thể được nâng cấp tiếp | Pin version và quản lý lock file |
| Dùng state push -force để vượt mọi lỗi | Có thể ghi đè state đúng hoặc sai lineage | Chỉ dùng quy trình phục hồi được phê duyệt |
| Chỉnh tay state JSON để đổi format version | Làm sai cấu trúc và metadata | Dùng Terraform/backend recovery được hỗ trợ |
| Không dừng pipeline trước khi restore | Một apply khác có thể ghi đè snapshot vừa phục hồi | Đóng băng thao tác và điều phối lock |
| Không chạy plan sau restore | Bỏ sót drift và replacement | Review plan trước mọi apply |
| Chỉ backup state mà không backup dữ liệu | Không khôi phục được nội dung ứng dụng | Dùng backup riêng cho dịch vụ dữ liệu |

## 19. Checklist trước khi phê duyệt downgrade hoặc restore

- [ ] Đã xác định mục tiêu là revert HCL, downgrade CLI/provider, restore state hay rollback hạ tầng.
- [ ] Đã ghi nhận Terraform version, provider versions và module source/ref.
- [ ] Đã xác nhận backend, workspace và state key.
- [ ] Đã có bản sao state hiện tại được bảo vệ.
- [ ] Snapshot phục hồi thuộc đúng lineage và workspace.
- [ ] Đã đánh giá state format compatibility với Terraform CLI dự kiến.
- [ ] Đã kiểm tra provider schema migration và khả năng đọc state của provider cũ.
- [ ] Lock file và version constraints đã được review.
- [ ] Các pipeline apply khác đã dừng hoặc được điều phối.
- [ ] Đã thử phục hồi trên bản sao hoặc môi trường cô lập khi có thể.
- [ ] Đã xác định riêng backup dữ liệu dịch vụ nếu cần rollback dữ liệu.
- [ ] Đã chạy plan sau restore và review mọi hành động.
- [ ] Có người chịu trách nhiệm xác minh sau phục hồi.
- [ ] Có audit record cho snapshot, quyết định và kết quả phục hồi.

## 20. Kết luận

Hạ phiên bản Terraform hoặc provider có thể bị giới hạn bởi state format, HCL features, provider schema migration và yêu cầu của module. Lock file giúp tái lập provider version nhưng không tự đảo ngược state migration. Restore state snapshot cũng chỉ khôi phục dữ liệu Terraform ghi nhớ, không tự đưa tài nguyên cloud hoặc dữ liệu ứng dụng về trạng thái cũ.

Hãy chuẩn bị snapshot trước nâng cấp, ghi nhận lineage/serial, bảo vệ bản sao state và xác minh khả năng tương thích trên môi trường cô lập. Khi cần phục hồi, dừng các thao tác ghi, xác định đúng backend/workspace, chọn snapshot hợp lệ, chạy plan và đối chiếu với hạ tầng thực tế trước khi apply. Tách rõ phục hồi state, rollback cấu hình và phục hồi dữ liệu giúp giảm nguy cơ làm sai lệch state hoặc gây thêm gián đoạn trong quá trình xử lý sự cố.
