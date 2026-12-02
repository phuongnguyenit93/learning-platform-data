# Phân biệt hoàn tác cấu hình với khôi phục dữ liệu và tài nguyên đã bị hủy

## Mục tiêu bài học

Sau bài học, bạn có thể:

- Phân biệt việc đưa cấu hình Terraform về phiên bản trước với việc phục hồi dữ liệu hoặc tài nguyên đã bị xóa.
- Giải thích state, mã Terraform, snapshot và bản sao lưu dữ liệu bảo vệ những thứ khác nhau.
- Chọn quy trình khôi phục phù hợp khi thay đổi cấu hình gây lỗi, resource bị thay thế, resource bị destroy hoặc dữ liệu bị hỏng.
- Lập kế hoạch phục hồi có kiểm soát, gồm xác minh điểm khôi phục, tạo tài nguyên đích, phục hồi dữ liệu và chuyển lưu lượng.
- Thiết kế RPO, RTO, chính sách lưu giữ và kiểm thử restore để giảm thời gian gián đoạn và nguy cơ mất dữ liệu.

## Bốn thứ cần phân biệt

Trong một hệ thống được quản lý bằng Terraform, “rollback” và “restore” thường được dùng thay thế nhau trong giao tiếp hằng ngày. Tuy nhiên, chúng mô tả các hành động khác nhau. Trước khi xử lý sự cố, cần xác định chính xác thứ cần khôi phục.

| Thành phần | Nó lưu giữ điều gì? | Nó giúp khôi phục điều gì? | Nó không tự khôi phục điều gì? |
|---|---|---|---|
| Mã Terraform và cấu hình liên quan | Khai báo mong muốn, module, biến, phiên bản provider và quy trình triển khai | Phiên bản cấu hình đã được review; có thể lập kế hoạch đưa hạ tầng về cấu hình đó | Dữ liệu đã bị xóa hoặc nội dung bên trong database/volume |
| Terraform state | Liên kết giữa resource address và ID/thuộc tính Terraform đã ghi nhận | Khả năng tiếp tục quản lý đúng các đối tượng từ xa | Máy chủ, bucket, database hoặc dữ liệu đã bị xóa |
| Backup/snapshot dữ liệu | Nội dung dữ liệu tại một thời điểm hoặc chuỗi thay đổi có thể phục hồi | Dữ liệu database, file, volume hoặc object theo khả năng của hệ thống backup | Mã Terraform và toàn bộ quan hệ quản lý hạ tầng |
| Bản sao lưu cấu hình vận hành | Manifest, Helm values, policy, cấu hình ứng dụng, tài liệu và thông tin cần thiết để tái tạo môi trường | Cấu hình dịch vụ và quy trình triển khai đã được lưu | Dữ liệu runtime nếu không có backup dữ liệu riêng |

Một bản state cũ không phải snapshot của ổ đĩa. Một commit Git cũ không chứa các bản ghi database. Một snapshot database cũng không chứa cấu hình mạng, IAM hay module Terraform. Khôi phục hệ thống hoàn chỉnh thường cần phối hợp nhiều nguồn này.

## Hoàn tác cấu hình Terraform là gì?

Terraform mô tả trạng thái mong muốn của hạ tầng. Khi cấu hình trong Git thay đổi, `terraform plan` so sánh cấu hình đó với state và trạng thái từ xa mà provider quan sát được, rồi đề xuất các thao tác cần thiết.

Giả sử một máy ảo đang dùng loại `small`. Một commit thay đổi loại máy thành `large` và lần apply đã thành công. Nếu thay đổi này gây vấn đề, nhóm vận hành có thể revert commit trong Git để cấu hình quay lại `small`, sau đó tạo plan mới. Nếu provider hỗ trợ cập nhật thuộc tính đó tại chỗ, plan có thể đề xuất update. Nếu thay đổi loại máy yêu cầu thay thế resource, plan có thể đề xuất destroy/create hoặc create/destroy theo lifecycle và khả năng provider.

Ví dụ cấu hình minh họa:

```hcl
resource "example_compute_instance" "app" {
  name         = "catalog-api"
  machine_type = "small"
}
```

Khi revert cấu hình, Terraform cố gắng làm cho resource được quản lý phù hợp với khai báo mới. Nó không tua ngược mọi sự kiện đã xảy ra trong máy ảo. Các file đã ghi, giao dịch database, message đã gửi, thay đổi DNS đã được cache hoặc thao tác của người dùng vẫn có thể tồn tại.

Do đó, hoàn tác cấu hình thường phù hợp khi lỗi nằm ở tham số hạ tầng hoặc cấu hình dịch vụ và resource vẫn còn dữ liệu cần giữ. Trước khi apply plan revert, cần xác định thuộc tính nào được cập nhật tại chỗ và thuộc tính nào buộc thay thế resource.

## Khôi phục dữ liệu và tài nguyên đã bị hủy là gì?

Khôi phục dữ liệu nghĩa là lấy nội dung từ một nguồn backup hoặc cơ chế phục hồi đã được thiết kế trước đó, rồi đưa nội dung đó vào một đích có thể sử dụng. Nguồn có thể là snapshot volume, bản backup database, point-in-time recovery, object versioning, bản sao lưu file hoặc bản sao ở vùng khác.

Khôi phục tài nguyên nghĩa là tạo lại hoặc phục hồi đối tượng hạ tầng cần thiết để workload hoạt động. Đối tượng mới có thể có ID, địa chỉ IP, endpoint hoặc metadata khác với đối tượng đã bị hủy. Với dịch vụ dữ liệu được quản lý, thao tác restore từ snapshot thường tạo ra một instance mới; cần cập nhật tham chiếu, DNS, secret hoặc cấu hình ứng dụng để chuyển sang instance mới.

Ví dụ, nếu một database bị xóa, revert commit Terraform có thể khiến Terraform đề xuất tạo một database mới theo cấu hình. Database mới thường rỗng. Để khôi phục các bản ghi, cần chọn snapshot hoặc điểm phục hồi phù hợp, thực hiện restore theo cơ chế của nhà cung cấp, xác minh dữ liệu rồi mới chuyển ứng dụng sang endpoint đã phục hồi.

Nếu tài nguyên không có backup, snapshot hoặc cơ chế phục hồi khác, Terraform không thể tái tạo dữ liệu đã mất chỉ từ HCL hay state. Việc tạo lại resource chỉ tái tạo vỏ hạ tầng theo cấu hình.

## Phân loại tình huống trước khi hành động

| Tình huống | Hành động thường phù hợp | Điều phải xác minh trước |
|---|---|---|
| Cấu hình mới gây lỗi, resource vẫn còn | Revert cấu hình, tạo plan và apply có kiểm soát | Plan có yêu cầu thay thế resource hay thay đổi dữ liệu không |
| Một thuộc tính bị đổi sai nhưng provider hỗ trợ update tại chỗ | Sửa cấu hình về giá trị đúng và apply | Tác động phụ thuộc, thời gian gián đoạn và khả năng đảo ngược |
| Resource bị thay thế trong một lần apply | Xác định resource cũ còn tồn tại không; kiểm tra backup và dữ liệu trên resource mới | ID cũ/mới, lifecycle ordering, bản backup gần nhất và trạng thái workload |
| Resource bị destroy ngoài ý muốn | Tạo lại hoặc restore resource từ snapshot/backup, sau đó đồng bộ Terraform | Tài nguyên đã thực sự bị xóa chưa, có soft-delete/recovery window không |
| Dữ liệu bị xóa hoặc hỏng nhưng resource vẫn tồn tại | Point-in-time recovery, restore snapshot hoặc phục hồi có chọn lọc | Thời điểm dữ liệu bắt đầu hỏng và khả năng giữ các giao dịch hợp lệ sau điểm backup |
| Terraform state bị hỏng hoặc mất | Khôi phục đúng phiên bản state hoặc import các resource hiện hữu | Backend, lineage, serial, lock và tập tài nguyên thực tế |
| Cả vùng triển khai không còn hoạt động | Dựng môi trường thay thế và phục hồi dữ liệu từ bản sao ngoài vùng lỗi | Khả năng truy cập backup, khóa mã hóa, DNS, danh tính và phụ thuộc liên vùng |

Một sự cố có thể thuộc nhiều hàng. Chẳng hạn, một lần apply thay thế database có thể đồng thời làm thay đổi endpoint và khiến ứng dụng ghi dữ liệu vào instance mới. Cần xác định cả trạng thái hạ tầng lẫn tính toàn vẹn dữ liệu.

## RPO và RTO định hình cách phục hồi

Hai mục tiêu thường dùng để thiết kế backup và recovery:

- **RPO (Recovery Point Objective)** là lượng dữ liệu tối đa tổ chức chấp nhận mất, thường biểu diễn bằng thời gian. RPO 15 phút có nghĩa là khi phục hồi, mục tiêu là không mất quá khoảng 15 phút thay đổi dữ liệu trước thời điểm sự cố, nếu cơ chế backup đáp ứng được.
- **RTO (Recovery Time Objective)** là khoảng thời gian mục tiêu để đưa dịch vụ trở lại mức hoạt động chấp nhận được. RTO 2 giờ có nghĩa là quy trình phục hồi cần hoàn tất trong khoảng thời gian đó.

RPO nhỏ thường đòi hỏi backup thường xuyên, transaction log, replication hoặc point-in-time recovery. RTO nhỏ thường đòi hỏi tự động hóa, tài nguyên dự phòng, runbook rõ ràng và diễn tập. Replication có thể sao chép cả thao tác xóa hoặc dữ liệu hỏng; vì vậy replication không thay thế backup có lịch sử và điểm phục hồi độc lập.

<text weight="semibold">Ví dụ về mục tiêu phục hồi</text>

| Dịch vụ | RPO minh họa | RTO minh họa | Cơ chế có thể cân nhắc |
|---|---:|---:|---|
| Database giao dịch | 5–15 phút | 1 giờ | Backup tự động, transaction log và point-in-time recovery |
| File dùng chung | 4 giờ | 4 giờ | Snapshot định kỳ, versioning và bản sao ở vùng khác |
| Môi trường kiểm thử có thể tái tạo | 24 giờ | 1 ngày | Terraform từ Git, image chuẩn và dữ liệu mẫu |

Các con số trên chỉ minh họa cách diễn đạt mục tiêu. Nhóm dịch vụ cần xác định RPO/RTO theo yêu cầu nghiệp vụ, chi phí, khả năng kỹ thuật và thời gian thực tế đã đo qua diễn tập.

## Thiết kế backup cho dữ liệu và hạ tầng

### Database

Chọn cơ chế phù hợp với engine và dịch vụ đang dùng: backup đầy đủ, incremental backup, transaction log hoặc point-in-time recovery. Kiểm tra backup có nhất quán với transaction hay không, thời gian giữ bản backup, giới hạn phục hồi và cách khôi phục khóa mã hóa.

Với database đang chạy, snapshot ở mức storage có thể chỉ đảm bảo nhất quán theo kiểu crash-consistent tùy dịch vụ. Nếu ứng dụng yêu cầu nhất quán giao dịch, cần cơ chế backup-aware của database hoặc dịch vụ được quản lý. Khi restore, kiểm tra schema, quyền, extension, phiên bản engine, collation và khả năng tương thích ứng dụng.

### Volume và hệ thống file

Snapshot volume thường ghi lại trạng thái block tại một thời điểm. Với hệ thống có nhiều volume hoặc ứng dụng ghi đồng thời, cần cơ chế quiesce hoặc snapshot nhóm để tránh phục hồi các volume ở những thời điểm không tương thích. Kiểm tra filesystem, mount options, encryption key và thứ tự gắn volume trước khi khởi động workload.

### Object storage

Versioning, retention policy, object lock hoặc bản sao chéo vùng có thể giúp phục hồi object bị ghi đè hay xóa. Phải hiểu chính sách lifecycle và quyền xóa version: versioning không bảo vệ nếu mọi version đều bị xóa bởi danh tính có quyền phù hợp. Kiểm tra khả năng phục hồi metadata, ACL, tag và khóa mã hóa cùng nội dung object.

### Image và cấu hình triển khai

Lưu image đã phát hành theo digest hoặc phiên bản bất biến; giữ lại image cũ đủ lâu cho thời gian rollback. Lưu manifest, Helm chart, values, cấu hình policy và phiên bản module trong Git hoặc kho artifact có kiểm soát. Bảo vệ secret trong secret manager và có kế hoạch phục hồi khóa; không lưu secret thô vào repository.

### Terraform state và backend

State cần được bảo vệ riêng với backup dữ liệu ứng dụng. Dùng remote backend có kiểm soát truy cập, mã hóa, khóa khi hỗ trợ và versioning hoặc cơ chế snapshot phù hợp. Giới hạn quyền đọc state vì state có thể chứa giá trị nhạy cảm. Ghi lại cách khôi phục state và kiểm thử trong môi trường an toàn.

## Vai trò của Terraform trong quy trình recovery

Terraform có thể tạo lại hạ tầng đích, nhưng cần tách rõ bước dựng resource với bước phục hồi nội dung dữ liệu.

Một quy trình thường gặp:

1. Khôi phục cấu hình hạ tầng từ phiên bản Git đã review hoặc từ cấu hình DR đã chuẩn bị.
2. Chạy `terraform plan` để xác định resource cần tạo lại và các thay đổi phụ thuộc.
3. Tạo resource đích theo cấu hình, có thể là database instance, volume, bucket hoặc máy chủ mới.
4. Dùng cơ chế backup của dịch vụ để restore dữ liệu vào resource đích.
5. Xác minh tính toàn vẹn dữ liệu và cấu hình bảo mật.
6. Cập nhật endpoint, DNS, secret hoặc output mà ứng dụng sử dụng.
7. Kiểm thử ứng dụng và chuyển lưu lượng theo kế hoạch.
8. Sau khi xác nhận ổn định, cập nhật tài liệu, backup policy và trạng thái vận hành.

Trong một số dịch vụ, thao tác restore tạo resource mới từ một recovery point. Khi đó, cần quyết định Terraform sẽ quản lý resource mới bằng cách nào: cập nhật cấu hình để tạo đúng resource, dùng data source nếu resource do quy trình khác sở hữu, hoặc import resource đã được tạo thủ công theo quy trình được kiểm soát. Không để Terraform và công cụ phục hồi cùng tạo hoặc sửa một đối tượng mà không có ranh giới sở hữu.

### Ví dụ cấu hình bảo vệ database

Ví dụ HCL sau minh họa một dịch vụ database giả định. Tên resource và thuộc tính mang tính khái niệm; provider thực tế có thể dùng schema và tên khác.

```hcl
resource "example_database" "orders" {
  name              = "orders-production"
  backup_retention  = 14
  deletion_protect  = true
  backup_window     = "02:00-03:00"

  lifecycle {
    prevent_destroy = true
  }
}
```

Các thiết lập trên minh họa hai lớp bảo vệ khác nhau. `deletion_protect` đại diện cho cơ chế bảo vệ xóa ở phía dịch vụ nếu provider hỗ trợ; `prevent_destroy` là guard trong Terraform khi resource vẫn còn trong cấu hình. Tên và khả năng thực tế phụ thuộc provider.

`prevent_destroy` không phải backup và không bảo đảm resource không thể bị xóa bằng mọi con đường. Nếu block resource bị xóa khỏi cấu hình, lifecycle rule trong block đó cũng không còn để chặn kế hoạch destroy. Người có quyền trên console hoặc API vẫn có thể xóa resource nếu không có cơ chế bảo vệ phía dịch vụ. Vì vậy, phải kết hợp backup, deletion protection, IAM, review plan và diễn tập restore.

### Tránh nhầm state recovery với data recovery

Nếu backend state bị lỗi, khôi phục state đúng phiên bản có thể giúp Terraform nhận lại liên kết với resource. Nhưng thao tác này không phục hồi database, file hay volume đã bị xóa. Ngược lại, restore database từ snapshot không tự cập nhật Terraform state hoặc cấu hình endpoint.

Khi phục hồi state, cần đóng băng các lần apply, xác định backend/workspace, kiểm tra lineage và serial, sao lưu bản state hiện tại rồi so sánh với lịch sử backend. Một state cũ có thể không chứa resource được tạo sau thời điểm backup. Nếu ghi đè state cũ mà không đối chiếu, Terraform có thể mất binding tới tài nguyên đang tồn tại và đề xuất tạo trùng. Chỉ sử dụng quy trình state recovery đã được kiểm chứng; không chỉnh sửa JSON state bằng tay như cách sửa lỗi thông thường.

## Runbook: resource có dữ liệu bị destroy ngoài ý muốn

Giả sử một database production bị xóa sau một lần apply nhầm. Runbook có thể thực hiện như sau.

### 1. Ngăn sự cố lan rộng

- Dừng pipeline hoặc lịch tự động có thể tiếp tục thay đổi cùng môi trường.
- Xác nhận không còn apply khác đang chạy và giữ nguyên state/backend hiện tại.
- Ghi nhận thời điểm, commit, plan artifact, người thực hiện, resource address, ID và request ID của thao tác xóa.
- Hạn chế thao tác thủ công lên các tài nguyên còn lại cho đến khi xác định phụ thuộc.

### 2. Xác định khả năng phục hồi

- Kiểm tra dịch vụ có soft-delete, recycle bin hoặc recovery window không.
- Tìm backup/snapshot gần nhất và xác định thời điểm dữ liệu bắt đầu bị ảnh hưởng.
- Xác minh backup còn truy cập được, khóa mã hóa còn khả dụng và tài khoản phục hồi có quyền cần thiết.
- Xác định RPO/RTO áp dụng và chọn điểm phục hồi phù hợp.

### 3. Dựng đích phục hồi

- Revert cấu hình nếu commit gây xóa resource là nguyên nhân và cấu hình cũ vẫn phù hợp.
- Lập plan để tạo resource đích hoặc thực hiện restore theo cơ chế dịch vụ.
- Review tên, vùng, mạng, IAM, encryption, dung lượng, phiên bản engine và chính sách bảo vệ xóa.
- Nếu restore tạo một resource ID mới, ghi nhận ID và endpoint mới.

### 4. Phục hồi và kiểm tra dữ liệu

- Restore snapshot hoặc point-in-time backup vào resource đích.
- Kiểm tra log phục hồi, schema, số lượng bản ghi, checksum hoặc kiểm tra toàn vẹn phù hợp.
- Chạy kiểm thử đọc/ghi với tài khoản ứng dụng trong môi trường kiểm soát.
- Xác định phần dữ liệu phát sinh sau điểm backup có thể cần đối soát hoặc tái nhập.

### 5. Chuyển dịch vụ trở lại hoạt động

- Cập nhật secret, endpoint, DNS hoặc cấu hình kết nối theo quy trình.
- Kiểm tra kết nối, quyền truy cập, latency và health check.
- Chuyển lưu lượng từng bước nếu kiến trúc hỗ trợ; theo dõi lỗi và hiệu năng.
- Giữ resource cũ hoặc bản backup liên quan trong thời gian đối soát nếu chính sách cho phép.

### 6. Đồng bộ Terraform và đóng sự cố

- Xác nhận resource được Terraform quản lý đúng bằng cấu hình, state hoặc import theo quy trình.
- Chạy plan để chắc chắn không có thao tác destroy/replace ngoài dự kiến.
- Ghi lại thời gian phục hồi thực tế, lượng dữ liệu mất, nguyên nhân và các bước cần cải thiện.
- Cập nhật runbook, alert, quyền phê duyệt và bài diễn tập tiếp theo.

## Ví dụ: revert cấu hình và restore database là hai việc khác nhau

Một thay đổi Terraform cập nhật tham số storage của database. Provider yêu cầu thay thế instance thay vì cập nhật tại chỗ. Trong quá trình apply, instance cũ bị xóa và instance mới được tạo. Ứng dụng bắt đầu kết nối đến endpoint mới nhưng database trống.

Nhóm vận hành revert commit để đưa tham số storage về cấu hình cũ. Plan cho thấy Terraform sẽ điều chỉnh instance theo cấu hình đã revert, nhưng điều đó không tự đưa các bản ghi cũ trở lại. Nhóm cần xác định snapshot hoặc point-in-time recovery trước khi sự cố, restore dữ liệu vào một database phù hợp, xác minh dữ liệu và cập nhật endpoint cho ứng dụng.

Nếu snapshot restore tạo ra database với ID mới, cấu hình Terraform cần phản ánh đúng đối tượng mới. Có thể cập nhật resource theo quy trình tạo mới hoặc import nếu resource được phục hồi bên ngoài Terraform. Sau đó chạy plan và kiểm tra các thay đổi dự kiến. Chỉ khi dữ liệu, quyền và kết nối đã được xác minh mới chuyển ứng dụng sang database phục hồi.

Ví dụ này cho thấy có thể cần cả ba thao tác: revert cấu hình, restore dữ liệu và đồng bộ Terraform state. Mỗi thao tác giải quyết một phần khác nhau của sự cố.

## Chính sách backup có thể kiểm chứng

Một chính sách backup có ích cần trả lời được các câu hỏi sau:

| Thuộc tính | Câu hỏi cần trả lời |
|---|---|
| Phạm vi | Database, volume, object, file, cấu hình, image và state nào cần bảo vệ? |
| Lịch chạy | Backup toàn phần, incremental, log hoặc snapshot chạy với tần suất nào? |
| RPO | Có thể mất tối đa bao nhiêu dữ liệu theo từng dịch vụ? |
| RTO | Dịch vụ cần hoạt động trở lại trong bao lâu? |
| Lưu giữ | Giữ bao nhiêu bản, trong bao lâu và theo quy định nào? |
| Vị trí | Backup có nằm ngoài vùng lỗi hoặc tài khoản vận hành chính không? |
| Bảo mật | Dữ liệu được mã hóa bằng khóa nào, ai có quyền đọc, xóa hoặc restore? |
| Tính bất biến | Có chống xóa hoặc sửa backup bởi tài khoản bị xâm nhập không? |
| Kiểm thử | Ai thực hiện restore thử, tần suất bao lâu và lưu bằng chứng ở đâu? |
| Phụ thuộc | Có cần DNS, IAM, KMS, network, image hoặc artifact nào để phục hồi không? |

Áp dụng nguyên tắc 3-2-1 như một điểm khởi đầu: có nhiều bản sao, lưu trên nhiều loại hoặc miền lưu trữ độc lập, và có ít nhất một bản ở vị trí khác. Với môi trường quan trọng, cân nhắc thêm bản sao bất biến/offline và tách quyền quản trị backup khỏi quyền quản trị workload. Số lượng bản sao không thay thế việc kiểm tra restore.

Backup thành công chỉ cho biết tác vụ ghi backup hoàn tất theo tín hiệu của hệ thống. Nó chưa chứng minh ứng dụng có thể sử dụng dữ liệu sau khi phục hồi. Hãy diễn tập restore định kỳ, đo RTO thực tế, xác minh RPO thực tế và ghi lại các phụ thuộc bị thiếu.

## Những sai lầm thường gặp

**“Revert commit sẽ khôi phục dữ liệu.”** Revert chỉ đưa mã cấu hình về phiên bản trước. Dữ liệu cần được phục hồi từ backup hoặc cơ chế riêng.

**“Terraform state là bản backup của toàn bộ hạ tầng.”** State lưu binding và thuộc tính Terraform quản lý. Nó không chứa bản sao có thể boot của máy ảo hoặc nội dung database.

**“Tạo lại database là khôi phục database cũ.”** Resource mới thường bắt đầu rỗng. Cần restore nội dung và kiểm tra tính nhất quán.

**“Replication thay thế backup.”** Replication có thể truyền cả thao tác xóa hoặc dữ liệu bị hỏng. Cần lịch sử backup và điểm phục hồi độc lập.

**“prevent_destroy bảo vệ dữ liệu trong mọi trường hợp.”** Đây là guard trong kế hoạch Terraform khi block còn hiện diện; nó không thay thế IAM, deletion protection phía dịch vụ và backup.

**“Snapshot nào cũng nhất quán ứng dụng.”** Snapshot có thể chỉ nhất quán ở mức crash. Database hoặc ứng dụng nhiều volume có thể cần cơ chế quiesce hay backup-aware.

**“Backup thành công nghĩa là restore chắc chắn thành công.”** Backup có thể thiếu khóa, quyền, metadata, phiên bản engine hoặc phụ thuộc mạng. Cần kiểm thử phục hồi thực tế.

## Checklist trước khi xác nhận phục hồi

- [ ] Đã phân loại rõ việc cần làm: revert cấu hình, phục hồi state, tạo lại resource hay restore dữ liệu.
- [ ] Đã xác định resource address, ID cũ/mới, workspace, backend và vùng triển khai.
- [ ] Đã dừng các pipeline có thể tiếp tục thay đổi môi trường và xác minh lock.
- [ ] Đã xác định điểm backup, RPO/RTO và khả năng truy cập khóa mã hóa.
- [ ] Đã kiểm tra plan trước khi tạo hoặc thay thế resource.
- [ ] Đã restore vào đích phù hợp và kiểm tra tính toàn vẹn dữ liệu.
- [ ] Đã cập nhật endpoint, DNS, secret và quyền truy cập cần thiết.
- [ ] Đã chạy kiểm thử ứng dụng và xác nhận health/metrics trước khi chuyển lưu lượng.
- [ ] Đã xác minh Terraform state quản lý đúng tài nguyên và plan không đề xuất xóa ngoài dự kiến.
- [ ] Đã ghi nhận RPO/RTO thực tế, nguyên nhân và bằng chứng diễn tập.

## Kết luận

Hoàn tác cấu hình Terraform đưa khai báo hạ tầng về một phiên bản mong muốn và cho Terraform lập kế hoạch điều chỉnh resource. Khôi phục dữ liệu hoặc tài nguyên đã bị hủy cần nguồn backup, snapshot hoặc cơ chế phục hồi riêng. State giúp Terraform tiếp tục quản lý đối tượng, còn Git lưu lịch sử cấu hình; cả hai đều không thay thế backup dữ liệu.

Khi thiết kế recovery, hãy xác định đúng thứ cần phục hồi, chọn điểm khôi phục theo RPO, tổ chức các bước theo RTO và kiểm tra dữ liệu trước khi chuyển dịch vụ trở lại hoạt động. Backup chỉ có giá trị vận hành khi quy trình restore đã được thử nghiệm và có thể thực hiện bởi người trực sự cố.
