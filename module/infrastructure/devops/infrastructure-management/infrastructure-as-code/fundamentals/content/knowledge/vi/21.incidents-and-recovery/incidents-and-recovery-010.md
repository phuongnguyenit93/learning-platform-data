# Diễn tập khôi phục với mục tiêu thời gian và mức mất dữ liệu cho phép

Infrastructure as Code (IaC) giúp tái tạo hạ tầng từ mã nguồn, nhưng khả năng chạy lại Terraform không tự bảo đảm dịch vụ có thể phục hồi sau sự cố. Hệ thống còn phụ thuộc vào dữ liệu ứng dụng, state backend, danh tính, secrets, image, DNS, chứng chỉ, quota và các dịch vụ bên ngoài. Một kế hoạch phục hồi chỉ đáng tin cậy khi nhóm đã thực hành khôi phục trong điều kiện gần với tình huống thật và đo được thời gian cùng mức mất dữ liệu.

Diễn tập khôi phục cần dựa trên hai mục tiêu quan trọng: **RTO (Recovery Time Objective)** là thời gian tối đa chấp nhận để khôi phục dịch vụ; **RPO (Recovery Point Objective)** là mức mất dữ liệu tối đa chấp nhận, thường biểu diễn bằng khoảng thời gian dữ liệu. Nhóm cần chuyển hai mục tiêu này thành kịch bản, quy trình, người chịu trách nhiệm và tiêu chí kiểm chứng cụ thể.

## 1. RTO và RPO mô tả hai giới hạn khác nhau

RTO và RPO thường được xác định từ yêu cầu nghiệp vụ, phân loại dữ liệu và tác động khi dịch vụ ngừng hoạt động.

- **RTO:** khoảng thời gian tối đa từ khi dịch vụ bị gián đoạn đến khi dịch vụ được khôi phục ở mức chấp nhận được. RTO không chỉ là thời gian tạo xong máy chủ; nó cần tính đến phát hiện sự cố, quyết định phục hồi, cấp hạ tầng, khôi phục dữ liệu, kiểm tra và mở lại traffic.
- **RPO:** khoảng thời gian dữ liệu tối đa mà tổ chức chấp nhận mất khi phục hồi về một điểm trước sự cố. RPO 15 phút nghĩa là điểm phục hồi có thể khiến mất tối đa khoảng 15 phút dữ liệu gần nhất, theo cách đo và điều kiện đã thống nhất.

Ví dụ, một hệ thống đặt RTO 2 giờ và RPO 15 phút cần chứng minh rằng trong kịch bản được chọn, dịch vụ có thể trở lại mức hoạt động chấp nhận được trong 2 giờ và dữ liệu phục hồi không lùi xa hơn 15 phút so với thời điểm sự cố theo tiêu chí đo.

| Mục tiêu | Câu hỏi | Đơn vị đo | Ví dụ |
|---|---|---|---|
| RTO | Có thể ngừng dịch vụ tối đa bao lâu? | Thời gian | 2 giờ |
| RPO | Có thể mất dữ liệu của khoảng thời gian bao lâu? | Thời gian | 15 phút |

Hai mục tiêu độc lập. Có thể khôi phục máy chủ nhanh nhưng mất nhiều dữ liệu nếu bản backup cũ; cũng có thể giữ dữ liệu gần thời điểm sự cố nhưng cần nhiều giờ để dựng lại hạ tầng. Diễn tập phải đo cả hai.

## 2. Chuyển mục tiêu nghiệp vụ thành tiêu chí kỹ thuật

Không nên chọn RTO/RPO chỉ dựa trên khả năng kỹ thuật hiện có. Chủ dịch vụ, chủ dữ liệu và đội vận hành cần thống nhất mức gián đoạn và mất dữ liệu chấp nhận được.

Một bảng mục tiêu có thể gồm:

| Thành phần | RTO mục tiêu | RPO mục tiêu | Tiêu chí phục hồi |
|---|---:|---:|---|
| API đặt hàng | 2 giờ | 15 phút | Request đọc/ghi thử thành công, lỗi và độ trễ trong ngưỡng |
| Database giao dịch | 1 giờ | 5 phút | Khôi phục đến điểm dữ liệu hợp lệ, kiểm tra tính nhất quán |
| Hệ thống báo cáo | 12 giờ | 24 giờ | Pipeline dữ liệu chạy lại và báo cáo được tái tạo |
| Hệ thống quan sát | 4 giờ | 1 giờ | Thu nhận metric/log mới; lịch sử có thể được khôi phục theo chính sách riêng |

Các con số chỉ là ví dụ. Mỗi dịch vụ cần mục tiêu được phê duyệt theo tác động nghiệp vụ, chi phí và khả năng của nền tảng. Cũng cần xác định “dịch vụ phục hồi” nghĩa là gì: chỉ endpoint trả lời, hay toàn bộ chức năng ghi dữ liệu, xử lý nền, tích hợp và báo cáo đều hoạt động.

Nên xác định rõ:

- Thời điểm bắt đầu tính RTO: khi sự cố được phát hiện, khi incident được khai báo hay khi dịch vụ ngừng hoạt động.
- Thời điểm kết thúc RTO: khi hạ tầng sẵn sàng, khi smoke test đạt hay khi chủ dịch vụ xác nhận hoạt động ổn định.
- Điểm tham chiếu của RPO: thời điểm sự cố, thời điểm giao dịch cuối được xác nhận hay thời điểm dữ liệu cuối cùng đã được sao lưu/replicate.
- Loại dữ liệu nằm trong phạm vi RPO: database chính, object storage, queue, file, cấu hình và dữ liệu bên ngoài.
- Các điều kiện loại trừ và mức dịch vụ tối thiểu trong chế độ degraded operation.

## 3. Phân biệt phục hồi hạ tầng, state và dữ liệu ứng dụng

Một hệ thống IaC thường có ít nhất ba lớp cần phục hồi riêng:

1. **Hạ tầng:** network, compute, database instance, storage, load balancer, IAM, DNS và các dịch vụ nền tảng.
2. **IaC state và mã:** repository, module version, provider lock file, backend state, state version/backup, cấu hình backend và lịch sử thay đổi.
3. **Dữ liệu và trạng thái ứng dụng:** database records, object files, queue, transaction log, cấu hình runtime và dữ liệu do người dùng tạo.

Khôi phục một lớp không tự động khôi phục hai lớp còn lại. Có thể dựng lại cluster bằng Terraform nhưng không có database backup. Có thể restore database nhưng thiếu network, role hoặc secret để ứng dụng kết nối. Có thể có state backup nhưng backend credential và encryption key đã mất.

| Lớp | Nguồn phục hồi | Câu hỏi cần kiểm tra |
|---|---|---|
| Hạ tầng | Repository IaC, module/provider, image và cloud API | Có thể tạo lại đúng account, region, network và quyền không? |
| State | Remote backend, versioning, backup và lock mechanism | Có state hợp lệ, đúng lineage/serial và đúng resource mapping không? |
| Dữ liệu | Database backup, transaction log, replication, object versioning | Có thể đạt RPO và xác minh tính nhất quán không? |
| Bí mật/danh tính | Secret manager, KMS/key service, identity provider | Có thể cấp credential và giải mã backup một cách an toàn không? |
| Dịch vụ | Application artifact, config, DNS, certificate và runbook | Có thể khởi động, kiểm tra và mở traffic trong RTO không? |

## 4. Chọn chiến lược phục hồi phù hợp

Kiến trúc DR (*Disaster Recovery*) có thể được tổ chức theo nhiều mức độ sẵn sàng và chi phí:

| Chiến lược | Cách hoạt động | Đặc điểm |
|---|---|---|
| Backup and restore | Dựng hạ tầng và phục hồi dữ liệu sau khi sự cố xảy ra | Chi phí duy trì thấp hơn, RTO thường dài hơn |
| Pilot light | Một số thành phần nền tảng quan trọng luôn sẵn sàng; phần còn lại được mở rộng khi có sự cố | Cân bằng chi phí và thời gian phục hồi |
| Warm standby | Môi trường dự phòng luôn chạy ở quy mô nhỏ hoặc giảm tải | Có thể chuyển dịch vụ nhanh hơn, cần duy trì đồng bộ và kiểm tra thường xuyên |
| Active-active | Nhiều vùng/site cùng phục vụ traffic | RTO thấp nếu thiết kế đúng, nhưng phức tạp và cần giải quyết consistency/conflict |

Không có chiến lược tốt nhất cho mọi hệ thống. Cần chọn dựa trên RTO/RPO, chi phí, yêu cầu nhất quán dữ liệu, giới hạn dịch vụ cloud và năng lực vận hành. IaC có thể mô tả cả môi trường chính và dự phòng, nhưng phải tránh việc hai nơi cùng ghi dữ liệu theo cách gây xung đột nếu ứng dụng không hỗ trợ.

## 5. Vai trò của IaC trong quy trình khôi phục

IaC giúp dựng lại các thành phần hạ tầng có thể mô tả bằng mã. Để dùng IaC trong DR, cần chuẩn bị trước:

- Repository và module version có thể truy cập ngay cả khi hệ thống chính gặp sự cố.
- Phiên bản Terraform/OpenTofu, provider và dependency đã được pin.
- Backend state và hướng dẫn phục hồi state; hoặc quy trình import khi state không thể khôi phục.
- Cấu hình theo vùng/site dự phòng, bao gồm account, region, network và quota.
- Danh tính phục hồi có quyền tối thiểu nhưng đủ để thực hiện kịch bản DR.
- Secret reference, quyền KMS và cơ chế cấp credential có thể sử dụng độc lập với môi trường bị sự cố.
- Image và artifact ứng dụng đã được lưu ở registry có khả năng truy cập từ vùng dự phòng.
- DNS, certificate, endpoint, routing và quy trình chuyển traffic.

Không nên giả định chỉ cần chạy `terraform apply` là có thể khôi phục mọi thứ. Trước khi chạy, phải xác định đúng backend, state, workspace, account và region. Nếu state bị mất, cần đánh giá khả năng phục hồi state từ backup hoặc import tài nguyên hiện có theo quy trình được kiểm soát. Không tự tạo state mới rồi apply lên các tài nguyên đang tồn tại vì có thể tạo trùng hoặc thay thế tài nguyên ngoài ý muốn.

Ví dụ lệnh trong một quy trình phục hồi có kiểm soát:

```bash
# Chọn đúng root module và khởi tạo backend đã được xác minh
terraform init -input=false

# Kiểm tra cấu hình trước khi lập kế hoạch
terraform validate

# Tạo plan cho môi trường phục hồi và lưu để review
terraform plan \
  -var-file="environments/dr/terraform.tfvars" \
  -out="dr-recovery.tfplan"

# Chỉ apply sau khi đã review đúng backend, account, region và hành động
terraform apply "dr-recovery.tfplan"
```

Các lệnh chỉ minh họa. Cần bảo vệ saved plan và state như dữ liệu nhạy cảm, dùng danh tính DR được phê duyệt và kiểm tra provider/module version. Trong sự cố thực tế, phải làm theo runbook và quyền điều phối incident của tổ chức.

## 6. Chuẩn bị backup và xác định điểm phục hồi

Backup chỉ có giá trị khi có thể đọc, giải mã và phục hồi trong thời gian cần thiết. Việc job backup báo thành công chưa chứng minh dữ liệu có thể khôi phục.

Một chính sách backup cần xác định:

- Tần suất full/incremental backup và transaction log shipping.
- Thời gian lưu giữ và số phiên bản cần giữ.
- Vùng hoặc account lưu bản sao, mức độ độc lập với môi trường chính.
- Mã hóa, khóa KMS và cách phục hồi quyền truy cập khóa.
- Tính bất biến hoặc cơ chế chống xóa/sửa bản backup.
- Thời gian cần để tìm, tải, giải mã và restore dữ liệu.
- Cách xác minh backup không bị hỏng và dữ liệu sau restore nhất quán.

Để đạt RPO 15 phút, một hệ thống chỉ tạo snapshot mỗi 24 giờ sẽ không đủ nếu không có cơ chế khác như point-in-time recovery hoặc transaction log backup. Ngược lại, tần suất backup dày không tự bảo đảm RPO nếu bản sao bị trễ, không nhất quán hoặc không thể truy cập.

Nên ghi lại điểm phục hồi được chọn trong diễn tập: timestamp, transaction ID/LSN hoặc định danh tương đương của database, phiên bản object và dữ liệu cuối cùng được xác nhận. Với nhiều nguồn dữ liệu, cần xác định cách đồng bộ điểm phục hồi giữa chúng để tránh trạng thái không nhất quán.

## 7. Thiết kế kịch bản diễn tập có thể đo lường

Mỗi diễn tập nên bắt đầu bằng một kịch bản cụ thể, phạm vi và tiêu chí thành công. Một kịch bản tốt mô tả:

- Sự cố giả định và tài nguyên bị ảnh hưởng.
- Phạm vi môi trường, vùng, account và dữ liệu.
- Mục tiêu RTO/RPO đã phê duyệt.
- Điều kiện bắt đầu, người điều phối và người có quyền quyết định failover.
- Bản backup/replica hoặc state version sẽ dùng.
- Trình tự khôi phục hạ tầng, dữ liệu, ứng dụng và traffic.
- Cách kiểm tra tính toàn vẹn, chức năng và bảo mật.
- Điều kiện kết thúc, rollback hoặc chuyển sang phương án dự phòng.

Các kịch bản có thể bao gồm:

1. Xóa nhầm một resource hoặc nhóm resource trong môi trường thử nghiệm.
2. Mất quyền truy cập state backend hoặc state bị hỏng.
3. Mất một availability zone hoặc region.
4. Database bị xóa, hỏng dữ liệu hoặc cần phục hồi về một thời điểm trước đó.
5. Secret hoặc encryption key không truy cập được.
6. Credential triển khai bị thu hồi hoặc identity provider gặp sự cố.
7. Registry/image chính không truy cập được từ vùng dự phòng.
8. DNS hoặc routing cần chuyển traffic sang site dự phòng.

Không nên bắt đầu bằng một bài diễn tập phá hủy production nếu chưa có quy trình, giới hạn phạm vi và phê duyệt phù hợp. Có thể dùng môi trường sandbox hoặc bản sao dữ liệu đã được xử lý để kiểm tra phần lớn luồng phục hồi.

## 8. Các cấp độ diễn tập

Diễn tập có thể tăng dần về mức độ thực tế:

| Cấp độ | Hoạt động | Điều được xác minh |
|---|---|---|
| Tabletop exercise | Các vai trò cùng đi qua kịch bản và quyết định trên giấy | Runbook, liên lạc, quyền quyết định và khoảng trống trách nhiệm |
| Backup validation | Kiểm tra bản backup, checksum, encryption và khả năng đọc | Backup có thể truy cập và không bị hỏng |
| Restore test | Restore dữ liệu vào môi trường cô lập | Thời gian restore, điểm dữ liệu và tính nhất quán |
| Infrastructure rebuild | Dựng lại hạ tầng bằng IaC trong môi trường thử nghiệm | Mã, module, state/backend và dependency có thể tái tạo |
| Service recovery drill | Khôi phục hạ tầng, dữ liệu, ứng dụng và kiểm tra end-to-end | RTO/RPO thực tế và hành vi dịch vụ |
| Failover/failback exercise | Chuyển sang site dự phòng rồi quay lại site chính theo kế hoạch | Quy trình chuyển traffic, đồng bộ dữ liệu và quyền sở hữu |

Tabletop có chi phí thấp nhưng không thay thế restore test. Một bài diễn tập end-to-end cần xác minh các thao tác kỹ thuật thật, song nên giới hạn tác động bằng môi trường và dữ liệu phù hợp.

## 9. Quy trình diễn tập khôi phục từng bước

Một quy trình thực hành có thể chia thành các giai đoạn:

### Giai đoạn A: Chuẩn bị

1. Chọn dịch vụ và kịch bản; xác nhận RTO/RPO cùng chủ sở hữu nghiệp vụ.
2. Chọn môi trường diễn tập, dữ liệu thử và phạm vi tài nguyên.
3. Xác minh quyền truy cập repository, registry, backend, backup, secret manager và cloud account dự phòng.
4. Kiểm tra quota, IP range, DNS, certificate và dependency ngoài vùng chính.
5. Ghi lại trạng thái ban đầu, timestamp và các điểm đo.
6. Thông báo cho người tham gia, người quan sát và nhóm có thể bị ảnh hưởng.

### Giai đoạn B: Kích hoạt và phục hồi

1. Người điều phối tuyên bố bắt đầu diễn tập và ghi thời điểm T0.
2. Thực hiện bước cô lập hoặc mô phỏng sự cố theo kịch bản.
3. Chọn điểm phục hồi dữ liệu và xác minh backup/transaction log.
4. Khôi phục hoặc xác minh IaC state; kiểm tra đúng backend và resource mapping.
5. Dựng hạ tầng còn thiếu bằng phiên bản IaC đã pin.
6. Khôi phục database, object, queue và dữ liệu phụ thuộc theo thứ tự nhất quán.
7. Cấp identity, secrets và certificate; khởi động workload.
8. Chuyển DNS/route/traffic nếu kịch bản yêu cầu.

### Giai đoạn C: Xác minh

1. Kiểm tra resource status và output của IaC.
2. Kiểm tra DNS, TLS, network path, IAM và secret access.
3. Chạy integrity check, smoke test và luồng nghiệp vụ đại diện.
4. Đối chiếu điểm dữ liệu cuối cùng với RPO.
5. Đo thời điểm dịch vụ đạt mức hoạt động chấp nhận được để tính RTO.
6. Theo dõi metric, log, alert và lỗi phát sinh trong giai đoạn ổn định.

### Giai đoạn D: Kết thúc và cải tiến

1. Ghi nhận kết quả, thời gian từng bước và người thực hiện.
2. So sánh RTO/RPO thực tế với mục tiêu.
3. Thu thập các điểm nghẽn, bước thủ công và quyền còn thiếu.
4. Khôi phục môi trường diễn tập về trạng thái an toàn hoặc dọn tài nguyên tạm.
5. Cập nhật runbook, IaC, policy, backup schedule và danh sách liên hệ.
6. Tạo action item có owner và deadline; kiểm tra lại trong diễn tập tiếp theo.

## 10. Đo RTO và RPO trong diễn tập

Để đo nhất quán, cần thống nhất các mốc thời gian:

| Mốc | Ý nghĩa |
|---|---|
| T0 | Sự cố bắt đầu hoặc thời điểm được khai báo theo định nghĩa đã chọn |
| T1 | Sự cố được phát hiện và xác nhận |
| T2 | Quyết định kích hoạt DR được đưa ra |
| T3 | Hạ tầng phục hồi sẵn sàng |
| T4 | Dữ liệu được restore đến điểm đã chọn và xác minh sơ bộ |
| T5 | Ứng dụng vượt qua smoke/readiness test |
| T6 | Chủ dịch vụ xác nhận mức hoạt động chấp nhận được và cho phép mở traffic |

Nếu định nghĩa RTO kết thúc tại T6, thời gian RTO đo được là `T6 - T0`. Cần dùng cùng định nghĩa ở mọi lần diễn tập; nếu một lần đo từ lúc phát hiện và lần khác đo từ lúc tuyên bố DR, kết quả sẽ không thể so sánh.

RPO được đo bằng khoảng cách giữa thời điểm dữ liệu cuối cùng có thể phục hồi và mốc sự cố hoặc mốc tham chiếu đã thống nhất. Ví dụ, sự cố xảy ra lúc 10:00 và điểm dữ liệu nhất quán cuối cùng phục hồi được là 09:52 thì mức mất dữ liệu theo thời gian là 8 phút. Nếu mục tiêu RPO là 15 phút, lần diễn tập này đạt mục tiêu về RPO.

Không chỉ ghi lại thời gian backup gần nhất. Cần xác minh dữ liệu thực tế đã có trong bản phục hồi, vì snapshot có thể bắt đầu trước mốc hiển thị nhưng hoàn tất sau đó, hoặc log replication có độ trễ. Với hệ thống phân tán, cần đối chiếu transaction và tính nhất quán giữa các datastore.

## 11. Ví dụ một bài diễn tập restore database và dựng lại ứng dụng

Giả sử dịch vụ đơn hàng có mục tiêu RTO 2 giờ, RPO 15 phút. Kịch bản giả định region chính không thể truy cập, nhóm cần phục hồi ứng dụng tại region dự phòng.

Trình tự có thể là:

1. Xác nhận sự cố và kích hoạt runbook DR.
2. Chọn database backup và transaction log có thể phục hồi đến điểm gần nhất trước sự cố.
3. Dùng IaC đã pin version để tạo network, security group, IAM, database target, compute và load balancer tại region DR.
4. Khôi phục database, chạy integrity check và xác nhận transaction cuối cùng.
5. Cấp secret thông qua secret manager tại region dự phòng; không sao chép password qua log hoặc ticket.
6. Triển khai image đã được kiểm tra và cấu hình ứng dụng.
7. Kiểm tra ứng dụng đọc/ghi dữ liệu thử, queue và dependency.
8. Chuyển traffic thử nghiệm qua endpoint DR; xác minh DNS và TLS.
9. Chủ dịch vụ xác nhận tiêu chí chấp nhận, sau đó mới mở traffic theo kế hoạch.
10. Ghi thời gian phục hồi và điểm dữ liệu; so sánh với RTO/RPO.

Ví dụ kết quả:

| Chỉ số | Mục tiêu | Kết quả diễn tập | Đánh giá |
|---|---:|---:|---|
| RTO | 120 phút | 104 phút | Đạt |
| RPO | 15 phút | 8 phút | Đạt |
| Integrity check | Không có lỗi | Không có lỗi | Đạt |
| Smoke test | Luồng đặt hàng cơ bản thành công | Thành công | Đạt |

Các kết quả chỉ minh họa cách báo cáo. Trong diễn tập thật, cần ghi bằng chứng cho từng mốc, gồm log, transaction ID, pipeline run, resource ID và người xác nhận.

## 12. Phục hồi Terraform state và backend

State là một thành phần quan trọng của quy trình phục hồi IaC. Nếu backend bị mất, hỏng hoặc không thể truy cập, nhóm có thể không biết chính xác tài nguyên nào đang được quản lý và quan hệ giữa địa chỉ resource với ID thực tế.

Runbook cần xác định:

- Backend endpoint, bucket/container, key, workspace và cơ chế xác thực.
- Ai có quyền truy cập và cách lấy credential trong sự cố.
- Cách khôi phục state version/backup và kiểm tra checksum.
- Cách xác minh encryption key/KMS còn khả dụng.
- Cách xử lý lock còn sót hoặc thao tác đang chạy dở.
- Khi nào dùng import để tái lập mapping với tài nguyên hiện có.
- Cách tạo plan kiểm tra sau phục hồi trước khi cho phép apply.

Không nên tự chỉnh sửa JSON state bằng tay để khắc phục nhanh. Các thao tác như `terraform state push`, `state rm`, `import` hoặc chỉnh mapping có thể gây mất liên kết hoặc quản lý trùng tài nguyên. Chỉ sử dụng theo runbook đã kiểm thử, có backup và người phê duyệt.

State backup có thể chứa secret. Cần mã hóa, giới hạn quyền đọc, audit và có quy trình xoay vòng bí mật nếu bản backup bị lộ. Backup state cũng không thay thế backup dữ liệu ứng dụng.

## 13. Kiểm soát failover và failback

Failover chuyển dịch vụ sang vùng/site dự phòng. Failback đưa dịch vụ trở lại môi trường chính sau khi đã phục hồi. Failback thường khó hơn vì dữ liệu có thể đã thay đổi ở site dự phòng.

Trước failover, cần xác định:

- Site nào là nguồn ghi dữ liệu chính sau khi chuyển.
- Cách ngăn hai site cùng ghi gây split-brain hoặc xung đột.
- Cách chuyển traffic và xác minh DNS cache/TTL.
- Cách đồng bộ transaction mới trong thời gian diễn tập hoặc sự cố.
- Điều kiện chấp nhận để tuyên bố site dự phòng hoạt động chính thức.

Trước failback, cần:

1. Xác minh môi trường chính đã an toàn và đủ năng lực.
2. Đồng bộ dữ liệu mới từ site đang phục vụ về site chính.
3. Xác nhận replication lag và consistency đạt yêu cầu.
4. Chọn cửa sổ chuyển traffic và chuẩn bị phương án quay lại.
5. Chuyển quyền ghi theo một trình tự rõ ràng, tránh hai primary đồng thời.
6. Chạy smoke test, kiểm tra metric và xác nhận với chủ dịch vụ.
7. Duy trì giám sát tăng cường sau khi chuyển.

Không nên coi failback là một thao tác đổi DNS đơn giản. Nếu dữ liệu được ghi trong thời gian chạy ở site dự phòng, cần xử lý đồng bộ dữ liệu và quyền ghi trước khi quay về.

## 14. Những lỗi thường gặp trong diễn tập khôi phục

| Lỗi | Hệ quả | Cách cải thiện |
|---|---|---|
| Chỉ kiểm tra job backup thành công | Không biết backup có restore được không | Thực hiện restore test định kỳ |
| Đo RTO từ thời điểm bắt đầu restore | Bỏ qua thời gian phát hiện và quyết định | Thống nhất mốc T0 và mốc kết thúc dịch vụ |
| Đo RPO bằng timestamp backup mà không kiểm tra dữ liệu | Đánh giá sai mức mất dữ liệu | Kiểm tra transaction/record thực tế sau restore |
| Chỉ dựng hạ tầng, không phục hồi dữ liệu | Có máy chủ nhưng không có dịch vụ hữu ích | Diễn tập end-to-end gồm state, data và application |
| Dùng chung credential production trong diễn tập | Tăng nguy cơ tác động ngoài phạm vi | Dùng danh tính DR có giới hạn và dữ liệu thử |
| Không kiểm tra KMS/secret access | Backup có nhưng không giải mã hoặc khởi động được | Kiểm thử quyền khóa và secret manager |
| Không thử DNS, TLS và traffic routing | Dịch vụ nội bộ chạy nhưng người dùng không truy cập được | Xác minh đường truy cập thực tế |
| Không diễn tập failback | Site chính phục hồi nhưng không thể chuyển dữ liệu an toàn | Kiểm thử cả chiều đi và chiều về |
| Không ghi action item | Cùng lỗi lặp lại ở lần diễn tập sau | Gắn owner, deadline và kiểm tra hoàn tất |

## 15. Danh sách kiểm tra trước và sau diễn tập

**Trước diễn tập**

- [ ] RTO/RPO đã được chủ dịch vụ và chủ dữ liệu phê duyệt.
- [ ] Kịch bản, phạm vi, người điều phối và điều kiện dừng đã rõ.
- [ ] Backup, transaction log, state backup và artifact IaC có thể truy cập.
- [ ] Repository, module, provider, image và dependency được pin phiên bản.
- [ ] Identity, secret manager, KMS và quyền DR đã được kiểm tra.
- [ ] Quota, network, DNS, certificate và vùng dự phòng sẵn sàng.
- [ ] Môi trường diễn tập được cô lập và có kế hoạch dọn dẹp.
- [ ] Các mốc đo thời gian và điểm tham chiếu dữ liệu được xác định.

**Sau diễn tập**

- [ ] Đã đo RTO từ mốc bắt đầu đến mức dịch vụ được chấp nhận.
- [ ] Đã đo RPO bằng dữ liệu thực tế phục hồi được.
- [ ] Integrity check, smoke test và các kiểm tra bảo mật đạt.
- [ ] State/backend và hạ tầng được khôi phục đúng môi trường.
- [ ] Failover/failback không tạo split-brain hoặc mất dữ liệu ngoài mục tiêu.
- [ ] Bằng chứng, log, thời gian và người xác nhận đã được lưu.
- [ ] Sai lệch so với RTO/RPO có nguyên nhân và hành động khắc phục.
- [ ] Runbook, IaC, backup policy và quyền truy cập đã được cập nhật khi cần.
- [ ] Môi trường diễn tập được dọn dẹp hoặc trả về trạng thái an toàn.

Diễn tập khôi phục biến RTO và RPO từ những con số trên tài liệu thành năng lực đã được kiểm chứng. Khi IaC, state, backup dữ liệu, secrets, danh tính và quy trình chuyển traffic được thử cùng nhau, nhóm sẽ biết hệ thống có thể phục hồi đến đâu, mất bao nhiêu thời gian và cần cải thiện bước nào để đáp ứng mục tiêu đã cam kết.
