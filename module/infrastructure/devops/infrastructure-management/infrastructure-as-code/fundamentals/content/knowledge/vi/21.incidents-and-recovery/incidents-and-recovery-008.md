# Kế hoạch dự phòng cho thay thế, di chuyển và xóa tài nguyên

Trong Infrastructure as Code (IaC), thay đổi cấu hình có thể khiến một tài nguyên được cập nhật tại chỗ, thay thế bằng tài nguyên mới, chuyển sang một địa chỉ quản lý khác hoặc bị xóa. Những thao tác này có thể ảnh hưởng đến dữ liệu, định danh, kết nối, quyền truy cập và tính sẵn sàng của dịch vụ. Một plan hợp lệ về mặt cú pháp chưa đủ để chứng minh thay đổi an toàn.

Trước khi thay thế, di chuyển hoặc xóa tài nguyên, nhóm cần có kế hoạch dự phòng: xác định tác động, bảo vệ dữ liệu, chuẩn bị tài nguyên đích, chuyển traffic hoặc quyền sở hữu, xác minh kết quả và chỉ dọn tài nguyên cũ khi đã đạt tiêu chí chấp nhận. Kế hoạch này cần gắn với người chịu trách nhiệm, cửa sổ thay đổi, phương án quay lui và bằng chứng sau triển khai.

## 1. Phân biệt cập nhật, thay thế, di chuyển và xóa

Các loại thay đổi có rủi ro khác nhau:

- **Cập nhật tại chỗ (in-place update):** thay đổi thuộc tính của tài nguyên hiện tại mà provider có thể cập nhật mà không tạo resource mới. Dù không thay thế, thay đổi vẫn có thể gây gián đoạn hoặc thay đổi hành vi.
- **Thay thế (replacement):** tạo một resource mới và loại bỏ resource cũ, hoặc thực hiện theo thứ tự destroy/create tùy kế hoạch và lifecycle. Resource mới có thể có ID, IP, endpoint hoặc trạng thái dữ liệu khác.
- **Di chuyển (migration):** chuyển workload, dữ liệu, traffic hoặc quyền quản lý từ resource/hệ thống cũ sang đích mới. Di chuyển có thể bao gồm nhiều bước và nhiều lần triển khai.
- **Xóa (deletion):** loại bỏ resource khỏi nền tảng. Một số loại dữ liệu hoặc dịch vụ có thể không khôi phục được sau khi xóa.

| Thao tác | Câu hỏi trọng tâm | Rủi ro chính |
|---|---|---|
| Update in-place | API/provider có thể đổi thuộc tính mà không gián đoạn không? | Downtime, cấu hình tạm thời không tương thích |
| Replace | Resource mới có thể tồn tại song song và nhận traffic an toàn không? | Mất dữ liệu, đổi định danh, downtime |
| Migrate | Dữ liệu và traffic được chuyển theo thứ tự nào? | Mất dữ liệu, ghi kép, thiếu đồng bộ |
| Delete | Có còn consumer hoặc dữ liệu cần giữ không? | Xóa nhầm, mất dữ liệu, phá vỡ phụ thuộc |

Trong Terraform, plan có thể hiển thị hành động create (`+`), update (`~`), destroy (`-`) hoặc replace (`-/+`, `+/-`). Cần đọc từng resource và thuộc tính gây replacement, không chỉ xem dòng tổng kết số lượng thay đổi.

## 2. Đánh giá tác động trước khi lập kế hoạch

Trước khi chọn cách thay đổi, cần xác định tài nguyên nào bị ảnh hưởng và những thành phần nào phụ thuộc vào chúng.

Các câu hỏi nên được trả lời:

1. Resource nào sẽ được tạo, cập nhật, thay thế hoặc xóa?
2. Resource có chứa dữ liệu, định danh, IP tĩnh, DNS name, khóa mã hóa hoặc cấu hình được hệ thống khác tham chiếu không?
3. Consumer nào sử dụng resource: ứng dụng, người dùng, pipeline, dịch vụ bên ngoài hay một state khác?
4. Có thể tạo resource mới song song với resource cũ không? Có đủ quota, tên, IP và capacity không?
5. Thay đổi có cần maintenance window, freeze ghi dữ liệu hoặc chuyển traffic không?
6. Điều kiện nào xác nhận migration thành công và khi nào được phép xóa resource cũ?
7. Nếu thất bại ở giữa, có thể quay lại trạng thái trước hay cần forward fix?

Ví dụ, thay một database production không chỉ là thay resource trong Terraform. Cần xem xét backup, transaction log, schema compatibility, endpoint, secret, security group, replication, consumer connection pool và cách chuyển quyền ghi. Nếu chỉ thay `instance_class` nhưng provider buộc replacement, thao tác có thể gây ảnh hưởng lớn hơn dự kiến.

## 3. Đọc plan và xác định nguyên nhân replacement

Terraform thường đánh dấu thuộc tính khiến resource phải thay thế bằng chú thích tương ứng, chẳng hạn `forces replacement` hoặc thông tin replacement trong phần plan. Hãy xác định chính xác thuộc tính nào gây ra hành động này.

Các nguyên nhân thường gặp:

- Thuộc tính định danh hoặc bất biến thay đổi.
- Đổi subnet, availability zone, image hoặc cấu hình khởi tạo mà API không cho cập nhật tại chỗ.
- Thay đổi tham số của resource buộc provider tạo resource mới.
- Một dependency bị thay thế khiến resource phụ thuộc cần được tạo lại.
- Refactor địa chỉ resource làm Terraform hiểu nhầm tài nguyên cũ đã biến mất và tài nguyên mới xuất hiện.
- Nâng cấp provider thay đổi schema hoặc cách tính toán thuộc tính.

Quy trình review plan:

1. Tạo plan từ đúng commit, root module, backend, workspace và bộ tham số.
2. Tìm mọi hành động destroy/replace, đặc biệt database, storage, key, IAM, network và resource có IP/endpoint ổn định.
3. Đọc thuộc tính cũ/mới và lý do provider yêu cầu replacement.
4. Kiểm tra đồ thị dependency để thấy tác động lan truyền.
5. Đối chiếu với tài liệu provider và giới hạn API.
6. Xác nhận kế hoạch backup, migration, cutover và cleanup trước khi phê duyệt.

Không nên dùng `-target` hoặc tắt refresh chỉ để làm plan trông nhỏ hơn. Những cách này có thể che khuất dependency hoặc drift. Nếu cần chia thay đổi thành nhiều giai đoạn, hãy xác định ranh giới rõ ràng và tạo plan đầy đủ cho từng giai đoạn.

## 4. Bảo vệ dữ liệu trước khi thay thế hoặc xóa

Trước thao tác có nguy cơ mất dữ liệu, cần xác định nguồn dữ liệu chuẩn và điểm có thể phục hồi.

Các biện pháp thường dùng:

- Tạo backup hoặc snapshot trước thay đổi; kiểm tra backup hoàn tất và có thể restore.
- Với database, xác định transaction log/PITR và điểm phục hồi cần giữ.
- Với object storage, kiểm tra versioning, retention, replication và lifecycle policy.
- Với disk/volume, xác nhận snapshot, encryption key và cách gắn lại vào resource mới.
- Với queue/stream, xác định consumer offset, retention và cách xử lý message đang chờ.
- Với khóa mã hóa, giữ khả năng truy cập khóa trong suốt thời gian migration và backup retention.
- Ghi lại thời điểm, ID snapshot, backup version và người xác nhận.

Không coi việc resource có thuộc tính `backup_enabled = true` là bằng chứng đủ. Cần kiểm tra lịch backup, trạng thái bản sao, quyền truy cập, khóa mã hóa và một lần restore thử nghiệm phù hợp.

### Ví dụ checklist backup trước khi thay database

| Hạng mục | Điều kiện trước cutover |
|---|---|
| Backup gần nhất | Thành công và nằm trong khoảng thời gian cho phép |
| Point-in-time recovery | Transaction log có thể phục hồi đến điểm đã chọn |
| Encryption key | Có quyền giải mã tại vùng đích và trong tài khoản DR |
| Schema/version | Phiên bản schema tương thích với ứng dụng đích |
| Restore test | Đã kiểm tra trong môi trường cô lập hoặc có bằng chứng gần đây |
| Kế hoạch quay lui | Có điểm dừng, owner và phương án nếu cutover thất bại |

## 5. Thay thế an toàn với create-before-destroy

Khi có thể tạo resource mới trước khi xóa resource cũ, Terraform hỗ trợ lifecycle `create_before_destroy`. Cơ chế này có thể giảm thời gian gián đoạn bằng cách tạo bản thay thế trước, sau đó mới xóa resource cũ.

```hcl
resource "aws_instance" "app" {
  ami           = var.ami_id
  instance_type = var.instance_type
  subnet_id     = var.subnet_id

  lifecycle {
    create_before_destroy = true
  }
}
```

Đây chỉ là ví dụ. `create_before_destroy` không bảo đảm thay thế không downtime. Cần kiểm tra:

- Resource mới có thể tồn tại cùng lúc với resource cũ không?
- Tên, IP, volume, DNS record hoặc định danh có bị ràng buộc duy nhất không?
- Quota có đủ để chạy hai resource trong thời gian chuyển đổi không?
- Load balancer hoặc consumer có thể kiểm tra resource mới trước khi chuyển traffic không?
- Resource cũ có thể được giữ lại đủ lâu để rollback không?

Lifecycle này có thể lan truyền sang dependency trong đồ thị Terraform. Cần xem plan để hiểu thứ tự create/destroy thực tế. Nếu resource không cho phép tồn tại song song, có thể cần quy trình nhiều giai đoạn: tạo resource thay thế với tên/định danh mới, chuyển consumer, rồi xóa resource cũ sau khi xác minh.

## 6. Di chuyển dữ liệu và workload theo từng giai đoạn

Di chuyển thường an toàn hơn khi tách thành các bước nhỏ có thể kiểm tra:

1. **Chuẩn bị đích:** tạo network, IAM, storage, database hoặc compute mới bằng IaC; chưa chuyển traffic chính.
2. **Thiết lập đồng bộ:** cấu hình replication, data copy hoặc pipeline đồng bộ từ nguồn sang đích.
3. **Kiểm tra dữ liệu:** so sánh số bản ghi, checksum, schema, transaction và các chỉ số toàn vẹn.
4. **Thử nghiệm consumer:** cho một nhóm traffic nhỏ hoặc một workload thử kết nối đích.
5. **Chốt điểm chuyển:** nếu cần, tạm dừng ghi, đồng bộ phần dữ liệu cuối và xác nhận replication lag bằng 0 hoặc trong giới hạn được duyệt.
6. **Chuyển traffic/quyền ghi:** đổi endpoint, DNS, route hoặc connection string theo runbook.
7. **Theo dõi:** kiểm tra error rate, latency, queue lag, database connection và dữ liệu mới.
8. **Giữ nguồn cũ:** duy trì resource cũ trong thời hạn rollback đã định, nếu chi phí và rủi ro cho phép.
9. **Kết thúc:** chỉ xóa nguồn cũ sau khi chủ dịch vụ xác nhận và thời hạn rollback đã qua.

Với database, cần tránh hai hệ thống cùng nhận ghi nếu ứng dụng và cơ chế replication không hỗ trợ multi-writer. Nếu dùng dual-write, phải có cơ chế xử lý thứ tự, idempotency, xung đột và đối soát dữ liệu. Một lựa chọn khác là dừng ghi trong cửa sổ cutover, đồng bộ phần cuối rồi chuyển writer duy nhất.

## 7. Chuyển DNS, endpoint và traffic

Resource mới có thể có endpoint, IP hoặc certificate khác. Chuyển traffic cần được xem là một phần của migration, không phải bước phụ sau khi apply.

Trước cutover:

- Xác nhận endpoint đích sẵn sàng và đúng TLS certificate.
- Kiểm tra health/readiness, kết nối database và quyền truy cập secret.
- Giảm DNS TTL trước migration nếu có thể và phù hợp chính sách.
- Xác định thời gian cache DNS có thể còn giữ record cũ.
- Chuẩn bị thay đổi route, listener, target group hoặc service discovery.
- Có cách chuyển traffic từng phần hoặc quay lại endpoint cũ.

Sau cutover:

- Xác minh request đến đúng đích từ nhiều vị trí phù hợp.
- Theo dõi tỷ lệ lỗi, độ trễ, kết nối và metric nghiệp vụ.
- Kiểm tra consumer nền, webhook, job định kỳ và tích hợp bên ngoài.
- Giữ endpoint cũ trong thời hạn cần thiết nếu có thể rollback.

Đổi DNS không có hiệu lực tức thời trên mọi resolver. TTL, cache và hành vi client có thể khiến một phần traffic tiếp tục đến endpoint cũ trong một khoảng thời gian. Kế hoạch cần tính đến giai đoạn hai đích cùng tồn tại.

## 8. Di chuyển địa chỉ quản lý Terraform mà không tạo lại tài nguyên

Không phải mọi thay đổi tên resource/module đều là migration hạ tầng. Khi chỉ đổi địa chỉ resource trong cấu hình nhưng muốn tiếp tục quản lý cùng một tài nguyên thực tế, cần giúp Terraform hiểu đó là di chuyển địa chỉ trong state.

Với Terraform hỗ trợ `moved` block, có thể khai báo:

```hcl
moved {
  from = aws_instance.web
  to   = module.compute.aws_instance.web
}
```

Plan sau đó cần cho thấy địa chỉ được chuyển mà không có hành động destroy/create ngoài dự kiến. `moved` block phù hợp với refactor địa chỉ trong cấu hình; nó không di chuyển dữ liệu hoặc tài nguyên giữa account/region.

Với thao tác state CLI như `terraform state mv`, cần thực hiện trong điều kiện state được khóa, có backup và phối hợp với nhóm để tránh một lần chạy khác cùng thay đổi state. Nếu tài nguyên đã tồn tại nhưng chưa được quản lý trong state hiện tại, có thể cần `terraform import` hoặc import block theo phiên bản Terraform. Sau import, phải viết cấu hình khớp với resource thực tế và review plan để bảo đảm Terraform không định thay thế hoặc sửa thuộc tính ngoài ý muốn.

`terraform state rm` chỉ bỏ mapping khỏi state, không xóa tài nguyên từ cloud. Nếu resource vẫn còn, nó trở thành tài nguyên không được state đó quản lý. Chỉ dùng khi có kế hoạch bàn giao hoặc quản lý khác và đã xác định ai chịu trách nhiệm tiếp theo.

## 9. Bảo vệ thao tác xóa

Xóa tài nguyên cần được xem xét theo loại dữ liệu, khả năng khôi phục và phụ thuộc. Các cơ chế bảo vệ có thể gồm:

- Terraform `lifecycle.prevent_destroy` cho resource cần bảo vệ khỏi thao tác destroy trong khi resource block còn cấu hình lifecycle đó.
- Provider-level deletion protection cho database hoặc dịch vụ hỗ trợ.
- Retention policy, object lock hoặc soft delete cho dữ liệu.
- Backup và restore test trước khi xóa.
- Policy-as-code chặn destroy các resource production nhạy cảm nếu không có phê duyệt đặc biệt.
- Quyền destroy riêng, protected environment và xác nhận hai người cho thao tác quan trọng.

Ví dụ:

```hcl
resource "aws_db_instance" "primary" {
  identifier              = "orders-primary"
  deletion_protection     = true
  skip_final_snapshot     = false
  final_snapshot_identifier = "orders-final-before-delete"

  lifecycle {
    prevent_destroy = true
  }
}
```

Ví dụ cần điều chỉnh theo provider và thuộc tính hợp lệ của resource. `prevent_destroy` chặn plan có hành động destroy khi lifecycle rule còn được khai báo trong cấu hình. Nếu xóa hẳn resource block, rule cũng không còn để bảo vệ resource đó; vì vậy không được xem đây là cơ chế chống xóa tuyệt đối. Deletion protection của provider, quyền IAM, policy và quy trình phê duyệt cần bổ sung cho các tài nguyên quan trọng.

Trước khi xóa, hãy kiểm tra consumer, dependency, backup, final snapshot, retention, legal hold, DNS và tài nguyên dùng chung. Không xóa network, IAM role hoặc key chỉ vì module hiện tại không còn tham chiếu; hệ thống khác có thể vẫn sử dụng chúng.

## 10. Chuẩn bị rollback và điểm dừng

Rollback cần được thiết kế trước khi migration bắt đầu. Không phải thay đổi nào cũng có thể đảo ngược bằng cách chạy lại commit cũ.

Một kế hoạch rollback nên xác định:

- Điều kiện kích hoạt rollback, ví dụ lỗi vượt ngưỡng, dữ liệu không nhất quán hoặc health check thất bại.
- Người có quyền quyết định và người thực hiện.
- Resource cũ còn được giữ trong bao lâu và trạng thái có còn dùng được không.
- Cách chuyển traffic/quyền ghi trở lại.
- Cách xử lý dữ liệu phát sinh sau cutover để không mất hoặc ghi đè dữ liệu mới.
- Những thay đổi không thể đảo ngược và phương án forward fix.
- Thời điểm dừng rollback và chuyển sang phương án phục hồi khác.

Ví dụ, nếu ứng dụng đã ghi dữ liệu mới vào database đích, quay lại database cũ mà không đồng bộ dữ liệu có thể làm mất giao dịch. Trong trường hợp đó, cần replication ngược, export/import phần dữ liệu mới hoặc forward fix. Không nên mặc định “đổi DNS về endpoint cũ” là đủ.

## 11. Ví dụ kế hoạch thay database có kiểm soát

Giả sử một database cũ cần được thay bằng loại dịch vụ mới. Một kế hoạch tham khảo:

| Giai đoạn | Công việc | Điều kiện chuyển bước |
|---|---|---|
| 1. Đánh giá | Xác định lý do replacement, dependency, downtime và dữ liệu | Plan được review; chủ dữ liệu chấp nhận mục tiêu |
| 2. Bảo vệ | Tạo backup/PITR, kiểm tra restore và encryption key | Có điểm phục hồi đã xác minh |
| 3. Tạo đích | Dùng IaC tạo database mới, subnet, IAM, security group và monitoring | Database mới available và policy đạt |
| 4. Đồng bộ | Replicate/copy dữ liệu và schema | Checksum/row count/transaction đạt tiêu chí |
| 5. Kiểm thử | Kết nối ứng dụng thử, kiểm tra query và quyền | Smoke/integration test đạt |
| 6. Cutover | Chốt ghi, đồng bộ cuối, đổi connection/endpoint | Dữ liệu nhất quán và ứng dụng sẵn sàng |
| 7. Theo dõi | Theo dõi lỗi, latency, replication và nghiệp vụ | Ổn định trong thời gian quan sát |
| 8. Cleanup | Snapshot cuối, thu hồi endpoint cũ và xóa resource cũ | Hết thời hạn rollback và có phê duyệt |

Kế hoạch có thể cần nhiều pull request hoặc nhiều root module apply riêng. Mỗi giai đoạn cần plan, approval và bằng chứng riêng; không nên gom tạo đích, cutover và xóa nguồn cũ vào một plan khó dừng giữa chừng.

## 12. Tổ chức runbook cho thay thế, di chuyển và xóa

Runbook nên đủ chi tiết để người trực vận hành có thể thực hiện mà không phải suy đoán:

- Mục tiêu thay đổi và tài nguyên nằm trong phạm vi.
- Người điều phối, người phê duyệt, owner dữ liệu và nhóm phụ thuộc.
- Commit/module version, backend, state key, workspace, account và region.
- Backup ID, điểm phục hồi, encryption key và cách xác minh dữ liệu.
- Các bước IaC theo thứ tự, plan cần review và quyền dùng cho từng job.
- Các bước đồng bộ dữ liệu, cutover, kiểm tra health và giám sát.
- Điều kiện dừng, rollback/forward-fix và cách liên lạc khi thất bại.
- Điều kiện cho phép xóa resource cũ và bằng chứng phê duyệt.
- Cách cập nhật inventory, DNS, secrets, monitoring và tài liệu sau thay đổi.

Nên lưu runbook cùng repository hoặc hệ thống quản lý vận hành có versioning. Không nhúng password, private key hoặc state vào runbook; chỉ ghi secret reference và cách lấy quyền được phê duyệt.

## 13. Những lỗi thường gặp

| Lỗi | Hệ quả | Cách cải thiện |
|---|---|---|
| Chỉ xem tổng kết plan | Bỏ sót destroy/replace của resource quan trọng | Review từng resource và thuộc tính gây replacement |
| Cho rằng create-before-destroy luôn không downtime | Không tính đến quota, endpoint hoặc định danh duy nhất | Kiểm tra khả năng chạy song song và cutover |
| Xóa resource ngay sau khi tạo resource mới | Không còn đường rollback khi lỗi xuất hiện muộn | Giữ resource cũ qua thời hạn quan sát đã định |
| Chỉ backup mà không thử restore | Backup có thể không đọc hoặc không nhất quán | Restore test và xác minh dữ liệu |
| Dùng state mới khi state cũ mất mà không import | Terraform có thể tạo trùng hoặc thay thế resource | Phục hồi state hoặc import có kiểm soát |
| Dùng `state rm` như lệnh xóa cloud resource | Resource còn tồn tại nhưng mất mapping quản lý | Phân biệt bỏ quản lý và xóa tài nguyên |
| Dựa duy nhất vào `prevent_destroy` | Resource có thể mất bảo vệ khi block bị xóa | Kết hợp provider protection, IAM và policy gate |
| Đổi DNS mà không tính cache/TTL | Traffic tiếp tục đến endpoint cũ | Chuẩn bị TTL, quan sát và giai đoạn hai đích |
| Rollback database bằng đổi connection string | Dữ liệu mới có thể bị mất | Đồng bộ dữ liệu ngược hoặc chọn forward fix |
| Không có owner cho bước cleanup | Resource cũ tồn tại lâu hoặc bị xóa quá sớm | Gắn owner, deadline và phê duyệt cleanup |

## 14. Danh sách kiểm tra trước khi phê duyệt

- [ ] Đã xác định update, replace, migrate và delete nào sẽ xảy ra.
- [ ] Đã tìm nguyên nhân replacement và kiểm tra dependency graph.
- [ ] Đã xác định resource chứa dữ liệu, định danh hoặc endpoint quan trọng.
- [ ] Backup, snapshot, PITR và encryption key đã được kiểm tra.
- [ ] Có tài nguyên đích và quota cần thiết nếu phải tạo song song.
- [ ] Có trình tự đồng bộ dữ liệu, cutover và xác minh consumer.
- [ ] DNS, certificate, routing và cache/TTL đã được tính đến.
- [ ] State mapping được bảo vệ; refactor/import có plan riêng.
- [ ] Deletion protection, `prevent_destroy`, policy và quyền destroy được xem xét.
- [ ] Có điều kiện dừng, rollback hoặc forward-fix và người quyết định.
- [ ] Resource cũ chỉ được xóa sau khi hết thời hạn rollback và có phê duyệt.
- [ ] Runbook, bằng chứng, owner và thời hạn cleanup đã được xác định.

Thay thế, di chuyển và xóa tài nguyên là những thay đổi có thể ảnh hưởng lâu dài đến dữ liệu và khả năng phục vụ. Khi nhóm phân tích plan, bảo vệ dữ liệu, tạo đích theo giai đoạn, chuyển traffic có kiểm soát và giữ đường rollback đủ lâu, IaC giúp thay đổi có thể tái tạo mà vẫn giới hạn được rủi ro. Chỉ kết thúc migration khi trạng thái mới đã được xác minh và việc dọn tài nguyên cũ được phê duyệt rõ ràng.
