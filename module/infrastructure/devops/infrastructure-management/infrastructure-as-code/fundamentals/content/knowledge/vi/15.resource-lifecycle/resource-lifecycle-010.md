# Vì sao hoàn tác commit không bảo đảm khôi phục tài nguyên hoặc dữ liệu

Khi một thay đổi phần mềm gây lỗi, nhóm phát triển thường hoàn tác commit để đưa mã nguồn về phiên bản trước. Với Infrastructure as Code (IaC), thao tác này chỉ đưa **mô tả cấu hình trong repository** về trạng thái cũ. Nó không tự động đưa tài nguyên cloud, state Terraform hoặc dữ liệu ứng dụng trở lại trạng thái trước khi triển khai.

Ví dụ, một commit mới xóa khai báo cơ sở dữ liệu khỏi cấu hình. Sau khi `terraform apply`, Terraform có thể xóa cơ sở dữ liệu trên nền tảng. Nếu nhóm revert commit đó, khai báo cơ sở dữ liệu xuất hiện lại trong mã. Nhưng tài nguyên đã bị xóa không tự xuất hiện lại với dữ liệu cũ. Terraform có thể tạo một cơ sở dữ liệu mới, thường có định danh mới và dữ liệu rỗng, nếu state hiện tại không còn quản lý tài nguyên cũ.

Để xử lý sự cố IaC an toàn, cần phân biệt ba việc: **hoàn tác mã nguồn**, **khôi phục tài nguyên hạ tầng** và **khôi phục dữ liệu**. Mỗi việc có cơ chế, bằng chứng và thứ tự thực hiện riêng.

## Ba trạng thái khác nhau cần được khôi phục

Một hệ thống IaC có ít nhất ba lớp trạng thái liên quan:

| Lớp | Nội dung | Ví dụ | Cơ chế khôi phục chính |
| --- | --- | --- | --- |
| Mã nguồn và cấu hình mong muốn | Khai báo tài nguyên, biến, module, policy và phiên bản phụ thuộc | Commit Git, file `.tf`, module version | Revert commit, sửa mã và tạo plan mới |
| Hạ tầng thực tế và Terraform state | Đối tượng đang tồn tại trên cloud và liên kết địa chỉ resource với ID | VPC, database, instance, state backend | Tạo lại, import, phục hồi snapshot hoặc đối chiếu state |
| Dữ liệu và trạng thái ứng dụng | Bản ghi, file, transaction, cấu hình runtime và nội dung người dùng | Bảng database, object trong bucket, volume | Backup, snapshot, point-in-time recovery, replication hoặc quy trình phục hồi ứng dụng |

Ba lớp có quan hệ với nhau nhưng không thay thế nhau. Git lưu mô tả; Terraform state lưu thông tin quản lý tài nguyên; backup dữ liệu lưu nội dung cần phục hồi. Revert Git không khôi phục state cũ, và khôi phục state cũ cũng không khôi phục nội dung database đã mất.

## Hoàn tác commit thực sự làm gì?

### Revert thay đổi mong muốn, không đảo ngược hành động đã xảy ra

Lệnh `git revert` tạo một commit mới áp dụng phần thay đổi ngược lại với commit được chọn. Nó thay đổi lịch sử nội dung của repository theo cách có thể review và chia sẻ, nhưng không gọi API cloud để đảo ngược các thao tác mà một lần `terraform apply` trước đó đã thực hiện.

Giả sử lịch sử có hai commit:

```text
Commit A: khai báo database và storage
       |
       v
Commit B: bỏ khai báo database
       |
       v
terraform apply: database bị xóa
       |
       v
Commit C: revert B, khai báo database xuất hiện lại
```

Sau commit C, cấu hình mong muốn có database. Nhưng kết quả triển khai tiếp theo phụ thuộc vào state hiện tại, tài nguyên thực tế, provider và dữ liệu còn có thể khôi phục hay không. Revert không tự chạy một quy trình phục hồi dữ liệu.

### Terraform phản ứng với cấu hình hiện tại và state hiện tại

Terraform so sánh cấu hình, state và thông tin đọc từ provider để lập kế hoạch. Nó không xem commit Git trước đó là một bản snapshot của toàn bộ hạ tầng.

Nếu resource đã bị xóa thành công và state đã được cập nhật để không còn quản lý resource đó, việc đưa block resource trở lại thường khiến Terraform đề xuất tạo resource mới. Resource mới có thể có ID, địa chỉ mạng, endpoint hoặc thông tin xác thực khác. Dữ liệu của resource cũ chỉ có thể quay lại nếu dịch vụ còn cơ chế phục hồi phù hợp hoặc có backup được bảo vệ.

Nếu resource chỉ bị thay đổi một thuộc tính, revert cấu hình có thể tạo plan cập nhật thuộc tính đó trở lại. Nhưng nếu thuộc tính là loại thay đổi bắt buộc thay thế (ForceNew/replace), Terraform có thể đề xuất thay thế resource thay vì sửa tại chỗ. Việc thay thế không bảo đảm nội dung bên trong resource cũ được sao chép sang resource mới.

## Ví dụ: xóa database rồi revert commit

Giả sử cấu hình ban đầu có một database:

```hcl
resource "aws_db_instance" "app" {
  identifier        = "catalog-prod"
  engine            = "postgres"
  instance_class    = "db.t3.medium"
  allocated_storage = 100
  username          = var.db_username
  password          = var.db_password
  skip_final_snapshot = false
  final_snapshot_identifier = "catalog-prod-final"
}
```

Một commit sau đó xóa block `aws_db_instance.app`. Khi apply, Terraform có thể đề xuất hủy database. Tùy thuộc cấu hình, dịch vụ và provider, việc xóa có thể yêu cầu snapshot cuối cùng hoặc có thể bị chặn bởi chính sách bảo vệ.

Sau khi database bị xóa, nhóm revert commit và đưa block resource trở lại. Có một số tình huống khác nhau:

1. **Database chưa bị xóa:** thao tác trước đó thất bại hoặc bị chặn. Cần kiểm tra state và trạng thái thực tế; không giả định revert là đủ.
2. **Database đã xóa nhưng có snapshot:** có thể khôi phục snapshot thành một database mới, sau đó cập nhật cấu hình và state để quản lý đúng resource đã phục hồi.
3. **Database đã xóa và dịch vụ còn hỗ trợ point-in-time recovery:** có thể tạo database mới từ một thời điểm phục hồi còn nằm trong cửa sổ lưu giữ.
4. **Database đã xóa và không còn snapshot/PITR:** việc khôi phục dữ liệu có thể không khả thi. Tạo database mới chỉ khôi phục hạ tầng trống, không khôi phục bản ghi đã mất.

Đoạn HCL trên chỉ minh họa các thuộc tính phổ biến; cần kiểm tra schema và hành vi của phiên bản AWS provider đang dùng. Ví dụ cũng không thay thế việc kiểm thử restore thực tế. Snapshot cuối cùng có thể không được tạo nếu thao tác xóa bị cấu hình bỏ qua snapshot hoặc dịch vụ không thể hoàn tất thao tác.

## Thay thế tài nguyên cũng có thể làm mất dữ liệu

Không chỉ thao tác destroy mới có rủi ro. Một thay đổi cấu hình có thể khiến Terraform thay thế resource vì thuộc tính không thể cập nhật tại chỗ, vì địa chỉ resource thay đổi hoặc vì điều kiện thay thế được khai báo.

Plan thường thể hiện hành động thay thế bằng dấu hiệu destroy/create hoặc replace. Trước khi apply, cần xem resource nào bị thay thế và liệu nó có chứa dữ liệu hoặc định danh mà ứng dụng phụ thuộc hay không.

### `create_before_destroy` không phải cơ chế sao chép dữ liệu

Lifecycle meta-argument `create_before_destroy` yêu cầu Terraform cố gắng tạo resource mới trước khi hủy resource cũ trong trường hợp thay thế. Cơ chế này có thể giảm thời gian gián đoạn nếu dịch vụ cho phép hai resource cùng tồn tại.

```hcl
resource "aws_instance" "app" {
  ami           = var.ami_id
  instance_type = var.instance_type

  lifecycle {
    create_before_destroy = true
  }
}
```

Tuy nhiên, `create_before_destroy` không sao chép dữ liệu trên instance, không đồng bộ volume và không bảo đảm ứng dụng chuyển sang resource mới mà không gián đoạn. Nó cũng có thể thất bại nếu tên resource phải duy nhất hoặc giới hạn dịch vụ không cho tạo bản mới song song.

Với tài nguyên stateful như database, volume và bucket, cần một kế hoạch di chuyển dữ liệu riêng: snapshot/restore, replication, export/import, đồng bộ cuối cùng và xác minh tính toàn vẹn.

### Địa chỉ Terraform thay đổi không đồng nghĩa tài nguyên được phục hồi

Refactor mã có thể đổi địa chỉ resource, ví dụ chuyển một resource vào module hoặc đổi khóa `for_each`. `moved` block hoặc `terraform state mv` có thể giúp Terraform tiếp tục nhận diện cùng một đối tượng dưới địa chỉ mới.

Những công cụ này thay đổi liên kết quản lý trong state; chúng không phục hồi resource đã bị xóa và không khôi phục dữ liệu đã mất. Phải phân biệt migration địa chỉ state với restore tài nguyên.

## Terraform state không phải bản sao lưu hạ tầng hoặc dữ liệu

State ghi lại ánh xạ giữa địa chỉ Terraform và đối tượng thực tế, cùng một số thuộc tính cần thiết để quản lý. Nó không chứa toàn bộ nội dung database, object storage, filesystem hoặc dữ liệu ứng dụng.

Ví dụ, state có thể ghi rằng `aws_db_instance.app` tương ứng với một DB instance identifier và endpoint. State không phải bản sao của các bảng PostgreSQL bên trong database.

### Khôi phục state cũ có thể tạo ra sai lệch mới

Giả sử một thao tác apply đã xóa resource và state hiện tại phản ánh resource không còn được quản lý. Nếu ghi đè state bằng bản backup cũ, state có thể lại chứa ID của resource đã bị xóa. Terraform khi đó có thể báo lỗi khi refresh, đề xuất hành động không phù hợp hoặc không thể quản lý đúng đối tượng.

Không khôi phục state cũ chỉ vì muốn “quay lại trước commit”. Trước khi dùng state backup, cần xác định resource trong snapshot đó có còn tồn tại hay không, các thay đổi nào xảy ra sau thời điểm backup và liệu các thao tác cloud có thể được hoàn nguyên độc lập không.

### State backup có vai trò gì?

State backup hữu ích để phục hồi metadata quản lý khi state bị hỏng, ghi nhầm hoặc mất liên kết. Nó cần được lưu an toàn, mã hóa và có kiểm soát quyền đọc vì state có thể chứa giá trị nhạy cảm.

Một bản state backup không thay thế backup dữ liệu. Khi khôi phục, phải đối chiếu state với tài nguyên thực tế và có thể cần import hoặc điều chỉnh state theo quy trình được review.

## Phân biệt rollback, roll-forward và restore

Ba cách xử lý sự cố này có mục tiêu khác nhau:

| Cách xử lý | Thao tác chính | Khi phù hợp | Giới hạn |
| --- | --- | --- | --- |
| Rollback mã | Revert commit hoặc đưa cấu hình về phiên bản trước | Thay đổi mã mới gây lỗi và trạng thái hạ tầng có thể được điều chỉnh an toàn | Không tự phục hồi resource đã xóa hoặc dữ liệu đã mất |
| Roll-forward | Tạo commit mới sửa lỗi trên trạng thái hiện tại | Hạ tầng đã thay đổi, rollback có thể gây thay thế thêm hoặc không tương thích | Cần hiểu và xử lý trạng thái hiện tại, không bỏ qua dữ liệu đã mất |
| Restore | Khôi phục resource hoặc dữ liệu từ snapshot, backup, PITR hay bản sao | Resource/dữ liệu đã bị xóa, hỏng hoặc cần quay về một thời điểm | Có thể mất dữ liệu sau thời điểm backup, cần thời gian và kiểm tra tính nhất quán |

Trong sự cố production, roll-forward đôi khi an toàn hơn việc cố đưa toàn bộ hệ thống về cấu hình cũ. Ví dụ, nếu schema database đã được nâng cấp và ứng dụng đã ghi dữ liệu theo schema mới, triển khai lại ứng dụng cũ có thể không tương thích. Cần dùng migration có khả năng tương thích ngược hoặc một kế hoạch phục hồi dữ liệu được kiểm chứng.

## Thiết kế bảo vệ trước khi áp dụng thay đổi phá hủy

### Review destroy và replace trong plan

Mọi plan IaC cần được xem xét các hành động tạo, cập nhật, thay thế và hủy. Với tài nguyên quan trọng, reviewer cần biết:

- Resource có chứa dữ liệu hoặc định danh được ứng dụng sử dụng không?
- Thay đổi có yêu cầu destroy/replace không?
- Snapshot hoặc backup nào sẽ được tạo và lưu ở đâu?
- Backup có còn trong thời hạn lưu và có thể phục hồi không?
- Phụ thuộc downstream nào sẽ bị ảnh hưởng?
- Thời gian gián đoạn dự kiến và phương án chuyển lưu lượng là gì?
- Ai phê duyệt thao tác và ai xác minh sau triển khai?

Không phê duyệt chỉ dựa vào số lượng tài nguyên thay đổi. Một thay đổi duy nhất vào database có thể rủi ro hơn nhiều thay đổi nhỏ ở tài nguyên stateless.

### Dùng `prevent_destroy` cho tài nguyên quan trọng

Terraform có lifecycle meta-argument `prevent_destroy` để chặn một kế hoạch hủy resource khi khai báo này còn hiện diện trong cấu hình:

```hcl
resource "aws_db_instance" "app" {
  identifier = "catalog-prod"
  # Các thuộc tính database khác

  lifecycle {
    prevent_destroy = true
  }
}
```

Nếu plan yêu cầu hủy resource này, Terraform sẽ báo lỗi thay vì thực hiện. Đây là hàng rào hữu ích cho resource quan trọng, nhưng không phải cơ chế backup. Nó cũng không bảo vệ resource nếu block bị xóa khỏi cấu hình, bởi khi đó lifecycle rule không còn được khai báo. Vì vậy cần kết hợp policy check, quyền IAM, deletion protection ở phía dịch vụ và quy trình phê duyệt.

### Bật deletion protection và retention ở dịch vụ

Nhiều dịch vụ có cơ chế bảo vệ riêng, chẳng hạn deletion protection cho database, retention policy cho object storage, object versioning, soft delete hoặc khóa lưu trữ. Các tính năng này có thể ngăn xóa nhầm hoặc giữ lại phiên bản cũ sau khi xóa.

Phải hiểu chính xác phạm vi và thời hạn của từng cơ chế. Versioning không phải lúc nào cũng bảo vệ khỏi việc xóa vĩnh viễn mọi phiên bản; retention có thể bị cấu hình sai; snapshot có thể nằm cùng tài khoản và chịu ảnh hưởng khi tài khoản bị xâm phạm. Backup quan trọng nên có quyền và miền lỗi độc lập phù hợp.

### Thiết lập backup và kiểm thử restore

Backup chỉ hữu ích khi có thể phục hồi trong thời gian cho phép. Cần xác định:

- **RPO (Recovery Point Objective):** mức mất dữ liệu tối đa chấp nhận được, thường biểu diễn bằng khoảng thời gian dữ liệu có thể bị mất.
- **RTO (Recovery Time Objective):** thời gian mục tiêu để khôi phục dịch vụ.
- Tần suất backup, thời hạn lưu và vùng/tài khoản lưu bản sao.
- Cách mã hóa và quản lý khóa giải mã.
- Người có quyền xóa backup hoặc thay đổi retention.
- Quy trình restore, kiểm tra tính toàn vẹn và chuyển ứng dụng sang dữ liệu đã phục hồi.

Kiểm thử restore định kỳ để xác minh backup thực sự dùng được. Một job báo “backup completed” không chứng minh rằng dữ liệu có thể được khôi phục đúng hoặc đáp ứng RTO/RPO.

## Quy trình xử lý khi một thay đổi IaC gây sự cố

Khi triển khai gây mất tài nguyên hoặc dữ liệu, ưu tiên ngăn thiệt hại lan rộng và giữ lại bằng chứng trước khi thay đổi thêm.

### 1. Dừng các lần apply tiếp theo

Tạm dừng pipeline hoặc khóa quy trình triển khai có thể tác động đến cùng state. Không chạy liên tục `apply`, `destroy` hoặc revert nhiều lần khi chưa biết trạng thái thực tế. Giữ log, plan artifact, commit SHA, run ID và thông tin danh tính đã thực thi.

### 2. Xác định phạm vi sự cố

Xác định commit nào đã chạy, plan nào được apply, state backend/workspace nào bị tác động, tài nguyên nào bị tạo/xóa/thay thế và account/region nào liên quan. Phân biệt lỗi ở mã, state, control plane của cloud và dữ liệu ứng dụng.

### 3. Bảo toàn dữ liệu còn lại

Nếu resource vẫn tồn tại, hạn chế thao tác ghi có thể làm hỏng hoặc ghi đè dữ liệu. Nếu có nguy cơ dữ liệu tiếp tục bị xóa, cô lập truy cập theo quy trình sự cố. Chụp snapshot hoặc tạo bản sao an toàn nếu dịch vụ hỗ trợ và thao tác không làm tình trạng xấu hơn.

### 4. Chọn chiến lược khôi phục

Quyết định nên rollback mã, roll-forward, restore resource, restore dữ liệu hay kết hợp các cách. Dựa trên trạng thái thực tế và khả năng phục hồi, không chỉ dựa vào commit Git trước đó.

### 5. Phục hồi hạ tầng và dữ liệu theo thứ tự

Thông thường cần chuẩn bị mạng, quyền, secret và các dịch vụ nền tảng trước; sau đó phục hồi resource lưu trữ hoặc database; cuối cùng khôi phục workload và chuyển lưu lượng. Thứ tự cụ thể phụ thuộc quan hệ phụ thuộc của hệ thống.

### 6. Đồng bộ Terraform state

Sau khi resource được phục hồi hoặc tạo lại, kiểm tra state. Nếu resource mới có ID khác, cấu hình và state cần quản lý đúng đối tượng mới. Có thể cần import resource đã phục hồi hoặc cập nhật tham chiếu qua quy trình Terraform phù hợp. Không ghi đè state bằng bản cũ một cách mù quáng.

### 7. Xác minh dữ liệu và dịch vụ

Kiểm tra số lượng bản ghi, tính toàn vẹn, quan hệ dữ liệu, thời điểm phục hồi, quyền truy cập, kết nối ứng dụng, health check và log. Nếu restore tới một thời điểm trước sự cố, cần xác định các giao dịch sau thời điểm đó có thể tái phát lại hay đã mất.

### 8. Tạo plan mới và triển khai có kiểm soát

Khi mã, state và hạ tầng đã được đối chiếu, tạo plan đầy đủ từ trạng thái hiện tại. Review các hành động còn lại và apply theo quy trình phê duyệt. Chạy plan lại sau triển khai để xác nhận không còn thay đổi ngoài dự kiến.

## Ví dụ khôi phục database từ snapshot

Giả sử database production bị xóa sau một lần apply. Nhóm có snapshot được tạo trước khi thay đổi. Một quy trình khái quát:

```text
Phát hiện database bị xóa
          |
          v
Dừng pipeline có thể thay đổi database
          |
          v
Xác định snapshot/PITR hợp lệ
          |
          v
Tạo database phục hồi từ snapshot
          |
          v
Kiểm tra dữ liệu, quyền và cấu hình mạng
          |
          v
Đưa database phục hồi vào quản lý IaC
          |
          v
Cập nhật endpoint/secret và cấu hình ứng dụng
          |
          v
Kiểm thử ứng dụng và chuyển lưu lượng
          |
          v
Plan đầy đủ và xác nhận state ổn định
```

Database được tạo từ snapshot thường là một resource mới. Endpoint, identifier hoặc địa chỉ kết nối có thể khác; ứng dụng phải nhận cấu hình mới thông qua secret/configuration store hoặc cơ chế discovery. Nếu có giao dịch phát sinh sau thời điểm snapshot, cần đánh giá khả năng phát lại log hoặc transaction theo tính năng của database.

Đối với Terraform, có thể khai báo resource mới với identifier phù hợp hoặc import resource đã phục hồi vào state. Cách thực hiện phụ thuộc provider và trạng thái state còn lại. Trước khi import, xác nhận resource chưa được một state khác quản lý. Sau import, chạy plan và xử lý mọi khác biệt trước khi apply.

## Cách đọc plan để nhận diện rủi ro mất dữ liệu

Trước khi apply, hãy tìm các dấu hiệu sau:

| Dấu hiệu trong plan | Ý nghĩa | Câu hỏi cần đặt ra |
| --- | --- | --- |
| `-/+` hoặc hành động replace | Resource cũ bị thay thế bằng resource mới | Dữ liệu và định danh có được di chuyển không? |
| `-` hoặc destroy | Resource sẽ bị hủy | Có snapshot, retention hoặc deletion protection không? |
| Thay đổi identifier hoặc tên resource | Có thể tạo resource khác hoặc buộc thay thế | Hệ thống tiêu thụ có phụ thuộc tên/ID cũ không? |
| Thay đổi volume, disk hoặc database storage | Có thể ảnh hưởng nội dung lưu trữ | Snapshot và phương án restore đã được xác minh chưa? |
| Xóa bucket, object hoặc version | Có thể làm mất dữ liệu lưu trữ | Versioning, retention và backup độc lập có tồn tại không? |
| Thay đổi khóa mã hóa hoặc secret | Có thể làm dữ liệu không giải mã được hoặc ứng dụng mất quyền | Khóa cũ có còn dùng được và có quy trình chuyển đổi không? |
| Xóa IAM role hoặc policy | Workload có thể mất quyền truy cập dữ liệu | Có role thay thế và thứ tự chuyển đổi an toàn không? |

Không phải mọi hành động replace đều gây mất dữ liệu; một số dịch vụ giữ dữ liệu hoặc có cơ chế di chuyển riêng. Nhưng mọi replace/destroy trên tài nguyên stateful cần được đánh giá rõ ràng trước khi phê duyệt.

## Những hiểu lầm thường gặp

| Hiểu lầm | Thực tế |
| --- | --- |
| Revert commit sẽ đưa cloud về đúng trạng thái trước đó | Revert chỉ thay đổi mã; cần plan/apply và có thể cần restore riêng |
| Terraform state là bản backup của database | State lưu metadata quản lý, không chứa nội dung dữ liệu ứng dụng |
| `create_before_destroy` giữ nguyên dữ liệu | Nó điều khiển thứ tự tạo/hủy, không tự sao chép dữ liệu |
| `prevent_destroy` bảo vệ resource trong mọi tình huống | Rule chỉ có hiệu lực khi block và lifecycle rule còn trong cấu hình; không thay backup hoặc quyền cloud |
| Resource được tạo lại có cùng ID và dữ liệu | Resource mới có thể có ID, endpoint và nội dung khác |
| Apply thất bại nghĩa là không có thay đổi nào xảy ra | Một phần thao tác có thể đã hoàn tất trước khi lỗi xuất hiện |
| Backup thành công nghĩa là đã có thể phục hồi | Chỉ restore test mới xác minh được quy trình và tính toàn vẹn |
| Rollback luôn an toàn hơn roll-forward | Schema, dữ liệu và phụ thuộc có thể đã tiến lên trạng thái mới; roll-forward đôi khi ít rủi ro hơn |

## Checklist trước khi thay đổi có khả năng phá hủy

Trước khi merge hoặc apply một thay đổi IaC, hãy xác nhận:

- Plan có hành động destroy hoặc replace nào không?
- Resource bị ảnh hưởng có lưu dữ liệu, trạng thái phiên hoặc định danh quan trọng không?
- Thay đổi có thể được thực hiện tại chỗ hay buộc tạo resource mới?
- Có backup/snapshot phù hợp và bản backup nằm ngoài miền lỗi của resource chính không?
- Restore đã được kiểm thử và đáp ứng RPO/RTO chưa?
- Deletion protection, retention hoặc `prevent_destroy` có được cấu hình đúng không?
- Nếu resource mới được tạo, endpoint, DNS, secret và quyền ứng dụng sẽ được chuyển đổi thế nào?
- Có phụ thuộc downstream cần cập nhật theo thứ tự không?
- Người phê duyệt đã xem đúng plan và môi trường đích chưa?
- Có runbook phục hồi, người chịu trách nhiệm và cách xác minh dữ liệu không?

## Checklist khi cần khôi phục sau sự cố

- Đã dừng các pipeline có thể tiếp tục thay đổi cùng tài nguyên/state chưa?
- Đã lưu commit, plan, log, state hiện tại và run ID để điều tra chưa?
- Đã xác định resource thực tế còn tồn tại hay đã bị xóa/thay thế chưa?
- Đã xác định snapshot, backup hoặc PITR phù hợp với thời điểm cần phục hồi chưa?
- Đã chọn rõ rollback mã, roll-forward hay restore dữ liệu chưa?
- Đã phục hồi tài nguyên nền tảng và quyền trước workload chưa?
- Đã cập nhật/import state đúng resource thực tế chưa?
- Đã kiểm tra dữ liệu, endpoint, secret, quyền và ứng dụng chưa?
- Đã tạo full plan mới và review trước khi apply phần còn lại chưa?
- Đã ghi nhận nguyên nhân gốc và cải thiện bảo vệ/backup/kiểm thử chưa?

Hoàn tác commit là một công cụ quản lý mã nguồn, không phải cơ chế khôi phục toàn bộ hạ tầng. Với IaC, mỗi thay đổi cần được đánh giá theo tác động đến resource, state và dữ liệu. Khi kết hợp plan review, bảo vệ xóa, backup độc lập, kiểm thử restore và quy trình đồng bộ state, nhóm mới có thể phục hồi có kiểm soát thay vì kỳ vọng rằng đưa mã về phiên bản cũ sẽ tự đưa hệ thống về trạng thái cũ.
