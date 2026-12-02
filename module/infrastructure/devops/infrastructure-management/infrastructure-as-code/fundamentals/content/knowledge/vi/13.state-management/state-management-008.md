# Mã hóa, phân quyền, lưu phiên bản và sao lưu trạng thái

State là dữ liệu vận hành quan trọng của một hệ thống Infrastructure as Code (IaC). Với Terraform, state liên kết địa chỉ resource trong cấu hình với đối tượng thực tế trên nền tảng, đồng thời lưu các thuộc tính mà công cụ cần để lập kế hoạch cho lần chạy tiếp theo. Nếu state bị lộ, sửa sai, mất hoặc bị ghi đè bởi một phiên chạy đồng thời, nhóm có thể mất thông tin quản lý tài nguyên, tạo ra thay đổi ngoài dự kiến hoặc làm gián đoạn vận hành.

State có thể chứa định danh, cấu hình và dữ liệu nhạy cảm được provider trả về. Vì vậy, cần bảo vệ state như một kho dữ liệu nhạy cảm: mã hóa khi truyền và khi lưu, giới hạn quyền truy cập, lưu phiên bản, sao lưu có thể khôi phục và kiểm soát mọi thao tác ghi. Những cơ chế này giải quyết các rủi ro khác nhau và cần được phối hợp.

## 1. State lưu những gì và vì sao cần bảo vệ?

Trong Terraform, state giúp ánh xạ một resource trong cấu hình, chẳng hạn `aws_instance.app`, với định danh của máy ảo thực tế trên nền tảng. State cũng có thể chứa:

- ID và các thuộc tính do provider trả về.
- Giá trị đầu vào và thuộc tính đã được tính toán trong quá trình tạo tài nguyên.
- Quan hệ giữa các resource và thông tin cần để theo dõi vòng đời.
- Output của root module, bao gồm cả output được đánh dấu nhạy cảm.
- Một số giá trị bí mật hoặc thông tin kết nối mà provider lưu vào state.

Đánh dấu biến hoặc output bằng `sensitive = true` chủ yếu kiểm soát cách Terraform hiển thị giá trị trong một số thông báo và giao diện. Nó không bảo đảm giá trị bị loại khỏi state hoặc tệp kế hoạch. Do đó, không được xem state là dữ liệu vô hại chỉ vì cấu hình đã che password trong terminal.

Nếu người không được phép đọc state, họ có thể thu thập thông tin về mạng, tài nguyên, định danh và đôi khi cả bí mật. Nếu người không được phép ghi state, họ có thể làm sai lệch ánh xạ tài nguyên, khiến lần chạy tiếp theo lập kế hoạch sai hoặc bỏ sót đối tượng cần quản lý. Việc xóa state cũng có thể làm mất khả năng theo dõi tài nguyên dù các tài nguyên trên cloud vẫn còn tồn tại.

## 2. Lưu state ở backend phù hợp

Khi làm việc cá nhân, Terraform có thể lưu state cục bộ trong tệp `terraform.tfstate`. Cách này thuận tiện cho thử nghiệm, nhưng khó đáp ứng yêu cầu cộng tác, kiểm soát quyền, khóa đồng thời và phục hồi của nhóm. Tệp local cũng có thể bị sao chép, đồng bộ lên dịch vụ lưu trữ cá nhân hoặc commit nhầm vào Git.

Với môi trường dùng chung, nên sử dụng remote backend được quản lý và bảo vệ. Backend có thể là object storage hoặc dịch vụ state chuyên dụng, tùy công cụ và nền tảng. Khi chọn backend, cần đánh giá:

- Mã hóa dữ liệu khi truyền và khi lưu.
- Xác thực, phân quyền chi tiết và nhật ký truy cập.
- Khóa state hoặc cơ chế ngăn ghi đồng thời.
- Versioning hoặc lịch sử phiên bản của đối tượng state.
- Sao lưu, khôi phục và thời hạn lưu các phiên bản cũ.
- Khả năng tách state theo môi trường, nhóm hoặc ranh giới sở hữu.
- Tính sẵn sàng và khả năng phục hồi của chính dịch vụ backend.

Backend nên nằm trong phạm vi quản trị có kiểm soát riêng. Không nên để state production trong một bucket hoặc container mà mọi runner, người dùng hay dự án đều có quyền đọc và ghi.

## 3. Mã hóa state khi truyền và khi lưu

Mã hóa giúp giảm nguy cơ lộ nội dung state nếu dữ liệu bị chặn trên đường truyền hoặc bị truy cập trái phép ở nơi lưu trữ. Cần xem xét hai lớp chính.

### Mã hóa khi truyền

Kết nối giữa máy chạy Terraform, provider và backend nên sử dụng TLS/HTTPS theo yêu cầu của dịch vụ. Không tắt xác minh chứng chỉ để vượt qua lỗi kết nối. Nếu dùng proxy hoặc chứng chỉ nội bộ, cần cấu hình trust chain phù hợp.

Mã hóa khi truyền bảo vệ dữ liệu trên đường đi, nhưng không thay thế quyền truy cập. Một danh tính được cấp quyền đọc state vẫn có thể lấy dữ liệu sau khi kết nối TLS đã được thiết lập.

### Mã hóa khi lưu

Backend cần mã hóa dữ liệu ở trạng thái lưu trữ. Tùy nền tảng, có thể dùng khóa do nhà cung cấp quản lý hoặc khóa do tổ chức quản lý (customer-managed key). Khóa do tổ chức quản lý cho phép kiểm soát chính sách sử dụng, quyền giải mã và quy trình xoay vòng, nhưng cũng tạo thêm trách nhiệm vận hành.

Ví dụ cấu hình Terraform S3 backend:

```hcl
terraform {
  backend "s3" {
    bucket       = "org-iac-state"
    key          = "production/application/terraform.tfstate"
    region       = "ap-southeast-1"
    encrypt      = true
    kms_key_id   = "arn:aws:kms:ap-southeast-1:111122223333:key/example-key-id"
    use_lockfile = true
  }
}
```

Đây là ví dụ minh họa; bucket, khóa KMS, quyền truy cập và cấu hình backend cần được tạo, kiểm tra riêng. `kms_key_id` chỉ nên trỏ đến khóa được quản trị phù hợp. `use_lockfile` cần phiên bản Terraform hỗ trợ cơ chế khóa S3 này. Backend khác có cú pháp và cơ chế mã hóa/khóa khác nhau.

Nếu dùng khóa do tổ chức quản lý, cần bảo đảm:

- Chỉ backend và danh tính được ủy quyền mới có quyền sử dụng khóa.
- Chính sách khóa không cho phép người dùng không cần thiết giải mã state.
- Có quy trình xoay vòng và duy trì khả năng giải mã các bản backup cũ.
- Việc vô hiệu hóa hoặc xóa khóa được kiểm soát chặt vì có thể khiến state và bản sao không thể khôi phục.
- Hoạt động sử dụng khóa được ghi log và theo dõi.

Mã hóa local disk hoặc mã hóa ổ đĩa của máy runner là lớp bảo vệ bổ sung. Tuy nhiên, không nên giả định Terraform tự mã hóa tệp state local theo cùng cơ chế của remote backend. Tệp local cần quyền hệ thống tệp phù hợp và không được lưu trong thư mục chia sẻ không kiểm soát.

## 4. Phân quyền truy cập state

Nguyên tắc quan trọng là chỉ cấp quyền cần thiết cho người và tiến trình thực sự phải thao tác state. Quyền đọc state cũng nhạy cảm vì state có thể chứa bí mật; quyền ghi state có tác động lớn hơn vì có thể thay đổi cách Terraform quản lý tài nguyên.

Có thể chia quyền theo vai trò:

| Vai trò | Quyền phù hợp | Lưu ý |
|---|---|---|
| Developer | Đọc mã và tạo plan trong phạm vi được phép | Không mặc định cấp quyền ghi state production |
| CI plan job | Đọc state và truy vấn API cần thiết để lập kế hoạch | Dùng danh tính riêng, giới hạn theo môi trường |
| CI apply job | Đọc/ghi state và thay đổi tài nguyên đã được phê duyệt | Chỉ chạy sau điều kiện review và phê duyệt |
| State administrator | Quản trị backend, policy, versioning và phục hồi | Quyền quản trị tách khỏi quyền triển khai thường ngày |
| Auditor | Đọc log và bằng chứng được phép | Không cần quyền sửa state hoặc tài nguyên |

Không phải tổ chức nào cũng tách hoàn toàn plan và apply thành hai danh tính, nhưng cần hiểu rằng plan có thể cần đọc state và truy vấn tài nguyên, còn apply cần quyền ghi state và thực hiện thay đổi. Tách quyền giúp giảm tác động nếu một job hoặc credential bị lạm dụng.

Các biện pháp nên áp dụng:

- Dùng role hoặc workload identity riêng cho từng pipeline và môi trường.
- Ưu tiên credential ngắn hạn; tránh lưu access key dài hạn trong repository.
- Giới hạn quyền theo bucket/container, object key, workspace hoặc phạm vi state.
- Tách quyền quản trị khóa mã hóa khỏi quyền đọc dữ liệu nếu phù hợp.
- Bật audit log cho thao tác đọc, ghi, xóa, đổi quyền và sử dụng khóa.
- Rà soát quyền định kỳ, thu hồi quyền khi người hoặc job không còn cần.

Không nên dùng một tài khoản quản trị toàn quyền cho mọi môi trường chỉ để đơn giản hóa cấu hình pipeline. Nếu runner dev bị xâm nhập, credential của nó không nên cho phép đọc hoặc ghi state production.

## 5. State locking và kiểm soát ghi đồng thời

State locking ngăn nhiều tiến trình cùng lúc thực hiện các thao tác có thể ghi đè trạng thái của nhau. Khi một lệnh Terraform cần khóa backend, tiến trình giữ khóa trong thời gian thao tác và giải phóng sau khi hoàn tất.

Khóa state giải quyết vấn đề đồng thời; nó không mã hóa state, không sao lưu state và không ngăn người có quyền hợp lệ sửa dữ liệu ngoài quy trình. Đây là các kiểm soát riêng.

Khi gặp lỗi state đang bị khóa:

1. Xác định job hoặc người dùng nào đang giữ khóa.
2. Kiểm tra tiến trình đó còn chạy hay đã kết thúc bất thường.
3. Chỉ giải phóng khóa sau khi xác nhận không còn thao tác đang thực hiện.
4. Nếu phải dùng `terraform force-unlock`, xác minh đúng lock ID và hiểu rõ rủi ro trước khi thao tác.

Không nên tự động force-unlock mỗi khi pipeline báo lỗi. Nếu một tiến trình khác vẫn đang apply, việc bỏ khóa có thể khiến hai tiến trình cùng ghi state và tạo ra kết quả không nhất quán.

## 6. Lưu phiên bản state

Versioning giúp giữ lại các phiên bản trước của đối tượng state khi backend hỗ trợ. Nếu state mới bị ghi sai hoặc bị xóa nhầm, người vận hành có thể xác định một phiên bản cũ để điều tra hoặc phục hồi.

Với object storage, versioning thường giữ các phiên bản cũ của cùng một object key. Một lần ghi mới tạo phiên bản mới; thao tác xóa có thể tạo delete marker hoặc trạng thái xóa tùy dịch vụ. Cần hiểu hành vi cụ thể của backend và bật versioning trước khi phụ thuộc vào nó.

Chính sách versioning nên quy định:

- Phiên bản cũ được giữ trong bao lâu.
- Có cần giữ nhiều phiên bản hơn cho production không.
- Ai được phép liệt kê, tải, xóa hoặc khôi phục phiên bản.
- Cách bảo vệ phiên bản trước thao tác xóa hàng loạt.
- Cách quản lý chi phí lưu trữ và thời hạn retention.
- Cách bảo đảm khóa mã hóa cũ vẫn có thể giải mã các phiên bản được giữ.

Versioning không thay thế backup độc lập. Nếu tài khoản quản trị bị chiếm quyền và kẻ tấn công xóa cả object lẫn lịch sử phiên bản, versioning trong cùng phạm vi quyền có thể không đủ bảo vệ. Với yêu cầu cao, có thể dùng bản sao ở tài khoản hoặc vùng quản trị khác, retention lock hoặc cơ chế bất biến phù hợp.

## 7. Sao lưu state

Backup tạo một bản sao có thể sử dụng khi backend gặp sự cố, dữ liệu bị hỏng hoặc phiên bản cần thiết không còn khả dụng. Một chiến lược backup cần xác định rõ:

- **Tần suất:** theo mỗi lần thay đổi, theo lịch hoặc kết hợp cả hai.
- **Phạm vi:** state production, state quan trọng, cấu hình backend và metadata cần thiết.
- **Vị trí:** nơi lưu tách biệt khỏi nguồn chính và có quyền truy cập riêng.
- **Mã hóa:** bảo vệ bản backup và khóa dùng để giải mã.
- **Retention:** thời gian giữ bản sao theo yêu cầu vận hành và kiểm toán.
- **Tính toàn vẹn:** cách kiểm tra bản sao có đầy đủ và đọc được.
- **Khả năng phục hồi:** người chịu trách nhiệm, quy trình và thời gian khôi phục mục tiêu.

Backup state và backup dữ liệu ứng dụng là hai việc khác nhau. State chỉ lưu thông tin quản lý tài nguyên; nó không thay thế snapshot database, backup object storage, bản sao volume hoặc kế hoạch phục hồi dữ liệu của ứng dụng. Một chiến lược bảo vệ hạ tầng cần có cả hai loại backup theo nhu cầu.

Nếu backend có versioning và bản sao độc lập, hãy xem xét cả hai lớp. Versioning hỗ trợ phục hồi nhanh một phiên bản object; bản backup độc lập giúp giảm rủi ro khi tài khoản hoặc backend chính bị xâm phạm hay mất khả năng truy cập.

## 8. Khôi phục state khi có sự cố

Khôi phục state cần thận trọng vì state mô tả mối liên hệ giữa cấu hình và tài nguyên thực tế. Khôi phục một phiên bản cũ không làm hạ tầng cloud quay ngược thời gian. Nó chỉ khôi phục dữ liệu quản lý. Nếu hạ tầng đã thay đổi sau thời điểm backup, state cũ có thể không còn phản ánh đúng tài nguyên.

Một quy trình phục hồi có kiểm soát gồm:

1. **Dừng các tiến trình ghi.** Tạm dừng pipeline và yêu cầu thay đổi để không có apply mới trong lúc phục hồi.
2. **Xác định phạm vi sự cố.** Xác định state key, môi trường, thời điểm bắt đầu và thao tác có thể gây hỏng hoặc mất state.
3. **Kiểm tra lịch sử.** Xem audit log, phiên bản object, backup và lịch sử lần chạy để chọn bản phù hợp.
4. **Tạo bản sao phục hồi riêng.** Tải hoặc sao chép phiên bản được chọn vào khu vực hạn chế quyền; xác minh tệp đọc được và có thể giải mã.
5. **Đối chiếu với hạ tầng thực tế.** Xác định tài nguyên nào đã được tạo, cập nhật hoặc xóa kể từ thời điểm của bản state được chọn.
6. **Phê duyệt phục hồi.** Người có trách nhiệm xác nhận phiên bản, phạm vi và kế hoạch cập nhật state.
7. **Khôi phục bằng cơ chế backend được hỗ trợ.** Giữ quyền ghi độc quyền trong quá trình thay thế state và lưu lại bản hiện tại để điều tra.
8. **Lập kế hoạch đối chiếu.** Chạy plan phù hợp, xem các tài nguyên bị đề xuất tạo, cập nhật, thay thế hoặc xóa; dùng refresh-only plan khi cần đánh giá state so với hạ tầng.
9. **Xử lý chênh lệch.** Nếu tài nguyên không còn được theo dõi hoặc định danh không khớp, đánh giá import, state move hoặc cập nhật cấu hình theo quy trình được hỗ trợ.
10. **Mở lại triển khai.** Chỉ tiếp tục pipeline sau khi state, hạ tầng và kế hoạch đã được kiểm tra và chấp thuận.

Không nên ghi đè state production bằng một tệp backup cũ chỉ vì tệp đó đọc được. State cũ có thể khiến Terraform nghĩ tài nguyên mới chưa tồn tại hoặc tiếp tục theo dõi tài nguyên đã bị xóa. Kế hoạch sau phục hồi có thể đề xuất tạo trùng, xóa nhầm hoặc thay thế tài nguyên đang phục vụ người dùng.

Các lệnh như `terraform state push` có thể thay thế state và cần được dùng rất thận trọng. Không chỉnh sửa JSON state bằng tay như một cách sửa chữa thông thường. Hãy dùng quy trình và lệnh được công cụ hỗ trợ, lưu bản sao trước thao tác và review kế hoạch sau đó.

## 9. Kiểm thử khả năng phục hồi

Một bản backup chưa từng được phục hồi thử không chứng minh rằng tổ chức có thể khôi phục khi xảy ra sự cố. Cần diễn tập theo lịch và ghi lại kết quả.

Một bài kiểm thử có thể thực hiện trong môi trường phục hồi riêng:

- Chọn một phiên bản state đã backup.
- Xác minh quyền truy cập và khóa mã hóa vẫn hoạt động.
- Khôi phục vào backend hoặc khu vực thử nghiệm tách biệt.
- Kiểm tra cấu trúc state và metadata cần thiết.
- Đối chiếu với hạ tầng thử nghiệm hoặc bản mô phỏng phù hợp.
- Tạo plan để xác nhận công cụ có thể đọc và đánh giá state.
- Đo thời gian phục hồi, ghi lại lỗi và cập nhật hướng dẫn.

Không thử khôi phục đè lên state production đang hoạt động trong một bài diễn tập thông thường. Dùng môi trường tách biệt để kiểm tra quy trình trước, sau đó diễn tập phục hồi production theo kế hoạch đã được phê duyệt.

Các chỉ số cần theo dõi có thể gồm Recovery Time Objective (RTO) cho thời gian khôi phục, Recovery Point Objective (RPO) cho lượng thay đổi tối đa có thể mất, tỷ lệ backup thành công và tỷ lệ diễn tập restore thành công. Mục tiêu cụ thể cần phù hợp với mức độ quan trọng của hạ tầng.

## 10. Phân tách state theo môi trường và quyền sở hữu

Tách state giúp giới hạn phạm vi tác động và phân quyền. Ví dụ, dev, staging và production có thể dùng các state key hoặc workspace khác nhau. Các nhóm nền tảng cũng có thể sở hữu state riêng cho mạng, database và ứng dụng nếu vòng đời tài nguyên độc lập.

Việc tách cần dựa trên ranh giới quản lý thực tế:

- Ai chịu trách nhiệm cho tài nguyên?
- Những tài nguyên nào cần được tạo hoặc thay đổi cùng nhau?
- Pipeline nào có quyền đọc và ghi state?
- Có tài nguyên dùng chung nào nằm ngoài phạm vi state không?
- Backup và phục hồi có yêu cầu khác nhau theo môi trường không?

Không nên tách quá nhỏ đến mức các phụ thuộc giữa state trở nên khó điều phối. Ngược lại, một state duy nhất cho toàn bộ tổ chức có thể tạo phạm vi quyền quá rộng, khóa đồng thời kéo dài và blast radius lớn khi thao tác nhầm.

Khi một tài nguyên chuyển từ state này sang state khác, cần dùng quy trình bàn giao rõ ràng để tránh hai state cùng quản lý một đối tượng hoặc không state nào quản lý nó. Phải phối hợp thời điểm ngừng ghi, backup, di chuyển ánh xạ và kiểm tra plan sau bàn giao.

## 11. Quan sát và kiểm toán hoạt động state

Để điều tra sự cố, nhóm cần biết ai đã truy cập hoặc thay đổi state, lúc nào, từ pipeline nào và trong ngữ cảnh môi trường nào. Nên bật audit log của backend và nền tảng quản lý khóa, sau đó liên kết với log CI/CD.

Các sự kiện đáng theo dõi:

- Đọc, ghi, xóa hoặc khôi phục object state.
- Tạo, giải phóng hoặc force-unlock state.
- Thay đổi policy truy cập backend hoặc khóa mã hóa.
- Tải xuống state hoặc plan artifact.
- Thay đổi versioning, retention hoặc backup policy.
- Thay đổi danh tính, role hoặc credential của pipeline.

Log cần được bảo vệ khỏi sửa đổi trái phép và giới hạn người đọc. Không sao chép nội dung state đầy đủ vào log để phục vụ debug. Nên ghi định danh object, thời điểm, actor, request ID và kết quả thao tác mà không làm lộ giá trị nhạy cảm.

## 12. Ví dụ thiết kế bảo vệ state cho production

Một nhóm dùng Terraform để quản lý hạ tầng production trên AWS. Nhóm lưu state trong S3 bucket chuyên dụng, bật versioning và mã hóa bằng KMS key do tổ chức quản lý. Backend sử dụng lockfile nếu phiên bản Terraform được triển khai hỗ trợ. Bucket có policy chỉ cho phép role của pipeline production và nhóm state administrator truy cập theo phạm vi cần thiết.

Pipeline nhận credential ngắn hạn qua role. Job plan có quyền đọc state và truy vấn tài nguyên; job apply có quyền ghi state và thay đổi resource sau khi pull request được duyệt. Audit log của object storage và KMS được gửi đến hệ thống log tập trung.

Một quy trình backup định kỳ sao chép phiên bản state quan trọng sang khu vực lưu trữ tách biệt, được mã hóa và có retention riêng. Nhóm diễn tập khôi phục trong môi trường thử nghiệm, kiểm tra khả năng giải mã, đọc state và tạo plan. Backup database và dữ liệu ứng dụng được quản lý bằng chính sách riêng, vì state không chứa bản sao dữ liệu ứng dụng.

Khi một lần chạy ghi state lỗi, nhóm tạm dừng pipeline, kiểm tra audit log và lịch sử version, xác định bản state phù hợp rồi phục hồi theo quy trình. Sau đó nhóm đối chiếu state với hạ tầng thực tế và review plan trước khi cho phép apply tiếp. Cách làm này hạn chế nguy cơ khôi phục state cũ khiến Terraform tác động sai lên tài nguyên đang chạy.

## 13. Những điểm cần ghi nhớ

- State có thể chứa dữ liệu nhạy cảm; bảo vệ state như một kho bí mật và dữ liệu vận hành quan trọng.
- Dùng remote backend cho nhóm, mã hóa khi truyền và khi lưu, giới hạn quyền đọc/ghi theo vai trò.
- Tách quyền plan, apply và quản trị backend khi mức rủi ro yêu cầu.
- State locking ngăn ghi đồng thời; nó không thay thế mã hóa, phân quyền, versioning hoặc backup.
- Bật versioning và retention để giữ lịch sử state; bảo vệ cả quyền xóa phiên bản và khóa giải mã.
- Sao lưu state ở vị trí tách biệt và kiểm thử restore định kỳ.
- Backup state không thay thế backup dữ liệu database, volume hoặc object storage.
- Khôi phục state không khôi phục hạ tầng cloud; luôn đối chiếu bản state được chọn với tài nguyên thực tế.
- Không ghi đè state production bằng bản cũ khi chưa dừng tiến trình ghi và đánh giá tác động.
- Theo dõi audit log của backend, khóa mã hóa và pipeline để truy vết mọi thao tác quan trọng.

State là một phần cốt lõi của vòng đời IaC. Khi mã hóa, phân quyền, khóa đồng thời, versioning và backup được thiết kế đồng bộ, nhóm có thể bảo vệ thông tin quản lý hạ tầng và phục hồi có kiểm soát khi xảy ra sự cố. Giá trị của backup chỉ được chứng minh khi tổ chức có thể khôi phục, đối chiếu với hạ tầng thật và tiếp tục quản lý mà không tạo ra thay đổi ngoài dự kiến.
