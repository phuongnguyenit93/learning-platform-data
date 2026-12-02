# Trạng thái cục bộ, trạng thái từ xa và mô hình lưu trữ được quản lý

State là dữ liệu mà công cụ Infrastructure as Code (IaC) dùng để liên kết các địa chỉ tài nguyên trong mã với những đối tượng hạ tầng thực tế. State giúp công cụ biết tài nguyên nào đang được quản lý, lưu các thuộc tính đã quan sát và tính toán kế hoạch thay đổi ở những lần chạy tiếp theo. Vì state có vai trò quan trọng trong vòng đời hạ tầng, cách lưu trữ và kiểm soát truy cập state ảnh hưởng trực tiếp đến khả năng cộng tác, độ an toàn và khả năng phục hồi của hệ thống IaC.

Một người có thể bắt đầu với state cục bộ trên máy làm việc. Khi nhiều kỹ sư hoặc pipeline cùng quản lý một hệ thống, state thường cần được lưu ở backend từ xa có kiểm soát truy cập và khóa thao tác. Một số tổ chức chọn dịch vụ lưu trữ được quản lý để có thêm chức năng về phân quyền, lịch sử, phê duyệt, sao lưu và thực thi từ xa.

Trong module `DEVOPS_IAC_FUNDAMENTALS`, việc chọn mô hình state cần hỗ trợ tái tạo hạ tầng nhất quán, quản lý phụ thuộc, phát hiện sai lệch và triển khai an toàn qua CI/CD. Bài viết dùng Terraform làm ví dụ; khái niệm backend, locking và managed state có thể được triển khai khác nhau ở các công cụ IaC khác.

## 1. State lưu những thông tin gì?

Khi công cụ IaC quản lý tài nguyên, nó cần một cách nhận biết rằng khai báo logic nào trong mã tương ứng với đối tượng nào trên nền tảng. State giữ mối liên hệ đó cùng thông tin cần thiết cho các lần lập kế hoạch sau.

State thường chứa:

- **Địa chỉ tài nguyên trong cấu hình:** ví dụ `example_network.main` hoặc `example_server.app["api"]`.
- **Định danh từ provider:** ID hoặc mã nhận diện đối tượng thực tế trên cloud hay nền tảng đích.
- **Thuộc tính đã quan sát:** giá trị cấu hình và giá trị do provider trả về như địa chỉ IP, endpoint, trạng thái hoặc metadata.
- **Thông tin quản lý:** dữ liệu phiên bản định dạng state, lineage, serial hoặc metadata nội bộ tùy công cụ.
- **Thông tin nhạy cảm:** một số giá trị bí mật hoặc dữ liệu dẫn xuất từ bí mật có thể được lưu trong state.

Ví dụ, cấu hình có thể khai báo một mạng với CIDR mong muốn. Sau khi tạo, provider trả về ID mạng. State lưu liên kết giữa địa chỉ `example_network.main` và ID thực tế để lần sau công cụ có thể đọc, cập nhật hoặc hủy đúng đối tượng.

### State không thay thế mã cấu hình

Mã IaC mô tả trạng thái mong muốn; state ghi nhận những tài nguyên mà công cụ đang quản lý và các thuộc tính đã biết. State không phải bản thay thế cho repository, cũng không phải tài liệu duy nhất mô tả ý định thiết kế.

Nếu state bị mất, tài nguyên trên cloud không tự động biến mất, nhưng công cụ có thể không còn biết những đối tượng nào thuộc quyền quản lý của cấu hình. Nếu mã bị mất nhưng state còn, state cũng không tự mô tả đầy đủ cấu hình mong muốn để tiếp tục bảo trì an toàn.

Vì vậy, cần quản lý mã và state như hai thành phần liên quan nhưng có vòng đời, quyền truy cập và cách sao lưu riêng.

## 2. State cục bộ (Local State)

Với backend mặc định của Terraform, state thường được lưu trong file `terraform.tfstate` tại thư mục làm việc. File này được tạo hoặc cập nhật sau các thao tác cần ghi state. Terraform có thể tạo bản sao lưu cục bộ trước một số lần thay đổi state; cách thức và tên file phụ thuộc phiên bản và thao tác.

Mô hình local state phù hợp cho:

- học tập và thử nghiệm trên máy cá nhân;
- ví dụ nhỏ, chỉ có một người vận hành;
- kiểm tra cấu hình trên sandbox có thể tạo lại;
- phát triển module trước khi đưa vào backend dùng chung.

### Ưu điểm

- Bắt đầu nhanh, không cần chuẩn bị dịch vụ backend riêng.
- Dễ quan sát file và hiểu mối liên hệ giữa cấu hình với state.
- Không phụ thuộc kết nối đến dịch vụ state từ xa trong lúc thao tác cục bộ.
- Phù hợp với bài thực hành ngắn và môi trường tạm thời.

### Hạn chế

- Khó chia sẻ một trạng thái chuẩn giữa nhiều kỹ sư và pipeline.
- State có thể chỉ tồn tại trên một máy; mất máy hoặc xóa nhầm file có thể làm mất liên kết quản lý.
- Không tự cung cấp cơ chế khóa dùng chung để ngăn nhiều người cùng cập nhật một state.
- Khó áp dụng tập trung quyền truy cập, kiểm toán và sao lưu.
- Dễ bị commit nhầm vào Git nếu repository không có quy tắc loại trừ phù hợp.

Local state không nên được xem là lựa chọn mặc định cho hệ thống production do nhiều người hoặc pipeline cùng quản lý. Nếu cần cộng tác, hãy chuyển sang backend từ xa có cơ chế kiểm soát phù hợp.

### Bảo vệ file state cục bộ

Nếu vẫn dùng local state:

- Không commit `terraform.tfstate`, các file backup state hoặc dữ liệu state vào repository.
- Thêm quy tắc ignore phù hợp, nhưng nhớ rằng `.gitignore` không tự loại bỏ file đã được commit trước đó.
- Giới hạn quyền đọc trên máy và thư mục làm việc.
- Dùng mã hóa ổ đĩa và thiết bị được quản lý theo chính sách tổ chức.
- Sao lưu state theo cách an toàn nếu tài nguyên cần được duy trì.
- Không gửi state qua chat, email hoặc kho lưu trữ công khai.

Một file state có thể chứa giá trị nhạy cảm ngay cả khi biến hoặc output đã được đánh dấu `sensitive`.

## 3. State từ xa (Remote State)

Remote state lưu state ở một backend hoặc dịch vụ bên ngoài thư mục làm việc của kỹ sư. Các ví dụ phổ biến gồm object storage của cloud, dịch vụ quản lý state chuyên dụng hoặc nền tảng IaC có workspace.

Một backend từ xa thường cần giải quyết các vấn đề:

- **Lưu trữ bền vững:** state không phụ thuộc vào máy cá nhân hoặc runner cụ thể.
- **Chia sẻ có kiểm soát:** nhiều người và pipeline được cấp quyền phù hợp có thể dùng chung trạng thái.
- **Khóa thao tác:** hạn chế các lượt ghi state đồng thời gây xung đột.
- **Bảo mật:** mã hóa khi truyền và khi lưu, phân quyền đọc/ghi, kiểm soát danh tính.
- **Khả năng phục hồi:** phiên bản hóa hoặc sao lưu để khôi phục khi state bị thay đổi sai.
- **Kiểm toán:** ghi nhận ai hoặc pipeline nào truy cập, thay đổi state và vào thời điểm nào nếu backend hỗ trợ.

### Ví dụ cấu hình backend từ xa

Trong Terraform, backend được khai báo trong khối `terraform`. Ví dụ sau minh họa backend S3; tên bucket, key và region chỉ là giá trị mẫu:

```hcl
terraform {
  backend "s3" {
    bucket = "company-iac-state"
    key    = "payments/production/terraform.tfstate"
    region = "ap-southeast-1"
  }
}
```

Backend S3 có các tùy chọn về mã hóa, khóa state và các cơ chế kiểm soát khác tùy phiên bản Terraform và cấu hình bucket. Ví dụ tối giản trên không đại diện cho một cấu hình production hoàn chỉnh. Cần cấu hình mã hóa, quyền bucket, versioning và cơ chế locking phù hợp với phiên bản đang dùng.

Thông tin xác thực không nên được viết trực tiếp vào block backend hoặc commit vào repository. Ưu tiên role/workload identity hoặc credential ngắn hạn; nếu cần secret, lấy từ cơ chế quản lý bí mật của môi trường thực thi.

### Các lựa chọn backend thường gặp

| Loại backend | Ví dụ | Điểm cần đánh giá |
|---|---|---|
| Object storage | Amazon S3, Azure Blob Storage, Google Cloud Storage | Quyền bucket/container, mã hóa, versioning, locking và khả năng khôi phục |
| Dịch vụ state chuyên dụng | Consul hoặc dịch vụ state của nền tảng IaC | Khả năng sẵn sàng, cơ chế khóa, phân quyền và vận hành dịch vụ |
| Nền tảng IaC được quản lý | HCP Terraform | Workspace, state, run history, policy, quyền thành viên và khả năng thực thi từ xa |
| Backend cục bộ | Local filesystem | Đơn giản nhưng khó cộng tác và cần tự bảo vệ file |

Không phải backend nào cũng cung cấp cùng một bộ tính năng. Đặc biệt, cơ chế locking, versioning và audit phụ thuộc loại backend, phiên bản công cụ và cách cấu hình. Cần xác minh tài liệu backend đang sử dụng thay vì giả định rằng mọi remote backend đều tự động có đủ các tính năng này.

## 4. Phân biệt remote state storage và remote execution

Hai khái niệm này thường xuất hiện cùng nhau nhưng giải quyết hai vấn đề khác nhau.

- **Remote state storage** nói về nơi lưu state và cách nhiều lượt chạy truy cập trạng thái đó.
- **Remote execution** nói về nơi lệnh IaC thực sự được chạy: trên máy người dùng, runner CI/CD hay worker/dịch vụ từ xa.

Một nhóm có thể chạy Terraform CLI trên máy cá nhân nhưng dùng remote backend để lưu state. Trong trường hợp đó, state ở xa nhưng lệnh vẫn chạy cục bộ.

Một dịch vụ như HCP Terraform có thể quản lý state và đồng thời thực thi plan/apply từ xa trong workspace. Khi đó, mã, biến, quyền và môi trường chạy được điều phối bởi dịch vụ theo cấu hình của tổ chức.

| Mô hình | Nơi chạy lệnh | Nơi lưu state |
|---|---|---|
| Local state + local execution | Máy người dùng | File cục bộ |
| Remote state + local execution | Máy người dùng | Backend từ xa |
| Remote state + CI execution | CI runner | Backend từ xa |
| Managed state + remote execution | Dịch vụ hoặc worker được quản lý | Dịch vụ quản lý state |

Việc chọn nơi lưu state không tự quyết định nơi chạy lệnh. Khi thiết kế kiến trúc, cần đánh giá riêng vị trí thực thi, kết nối mạng, danh tính, nơi lưu state và nơi lưu log/artifact.

## 5. Khóa state và xử lý thao tác đồng thời

Nếu hai lượt chạy cùng đọc và ghi một state trong khoảng thời gian gần nhau, chúng có thể ghi đè hoặc làm mất cập nhật của nhau. **State locking** là cơ chế khóa để chỉ cho phép một thao tác cần ghi state được thực hiện tại một thời điểm trên cùng phạm vi state.

Ví dụ, hai pipeline cùng chạy apply trên workspace `production`:

1. Pipeline A lấy khóa và bắt đầu thay đổi tài nguyên.
2. Pipeline B yêu cầu khóa nhưng phải chờ hoặc bị từ chối tùy backend.
3. Khi A hoàn tất và giải phóng khóa, B mới có thể tiếp tục.

Locking giúp tránh một số xung đột cập nhật state, nhưng không thay thế việc điều phối pipeline. Nhóm vẫn cần giới hạn concurrency, tránh hai thay đổi logic xung đột và bảo đảm plan được tạo từ trạng thái phù hợp.

### Không phải backend nào cũng hỗ trợ locking giống nhau

Khả năng khóa phụ thuộc backend. Một số backend hỗ trợ khóa tích hợp; một số yêu cầu cấu hình thêm hoặc cơ chế bên ngoài. Nếu backend không có locking, cần thiết kế cơ chế tuần tự hóa lượt apply khác và hiểu rõ rủi ro khi nhiều tác vụ cùng ghi.

Với Terraform, tùy chọn `-lock-timeout` cho phép chờ khóa trong một khoảng thời gian thay vì thất bại ngay:

```shell
terraform apply -lock-timeout=5m
```

Giá trị này chỉ điều chỉnh thời gian chờ khóa khi backend hỗ trợ locking. Nó không tạo ra locking cho backend vốn không hỗ trợ.

### Xử lý khóa bị treo

Một lượt chạy bị ngắt có thể để lại thông tin khóa tùy backend và nguyên nhân gián đoạn. Không xóa khóa hoặc dùng `force-unlock` theo phản xạ.

Trước khi gỡ khóa:

1. Xác định đúng workspace/backend và ID khóa.
2. Kiểm tra không còn lượt apply đang chạy hoặc tiến trình đang thao tác state.
3. Xác định nguyên nhân job bị dừng và trạng thái tài nguyên thực tế.
4. Chỉ gỡ khóa khi chắc chắn khóa thuộc lượt chạy đã kết thúc và quy trình cho phép.
5. Tạo plan mới để đối chiếu state với hạ tầng trước khi apply tiếp.

Gỡ nhầm khóa có thể cho phép hai lượt chạy cùng ghi state và gây hỏng trạng thái quản lý.

## 6. Bảo mật state

State thường được xem là dữ liệu nhạy cảm. Thuộc tính `sensitive` có thể che một số giá trị trong đầu ra hiển thị, nhưng không có nghĩa giá trị đó bị loại khỏi state. Vì vậy, quyền truy cập state cần được bảo vệ tương tự hoặc nghiêm ngặt hơn quyền truy cập mã nguồn.

### Các lớp bảo vệ cần có

- **Mã hóa khi truyền:** dùng TLS cho kết nối giữa CLI/runner và backend.
- **Mã hóa khi lưu:** bật encryption của backend hoặc lớp lưu trữ, quản lý khóa mã hóa theo chính sách.
- **Phân quyền:** tách quyền đọc state, ghi state, quản trị backend và quản trị tài nguyên cloud khi có thể.
- **Danh tính:** dùng service identity riêng cho từng pipeline/môi trường, ưu tiên credential ngắn hạn.
- **Giới hạn tải xuống:** chỉ người và job cần thiết mới được đọc state; tránh chia sẻ state qua file artifact không kiểm soát.
- **Kiểm toán:** lưu lại hoạt động truy cập và thay đổi state khi backend hỗ trợ.
- **Quản lý vòng đời:** đặt chính sách lưu trữ, versioning, backup và xóa an toàn.

### Cẩn trọng với `terraform_remote_state`

Terraform có data source `terraform_remote_state` để đọc output từ state của một cấu hình khác. Giao diện HCL chỉ hiển thị các output được công bố, nhưng quyền truy cập backend thường cho phép đọc toàn bộ snapshot state ở tầng lưu trữ.

Do đó, không nên coi `terraform_remote_state` là ranh giới bảo mật để chia sẻ riêng một vài output. Nếu người tiêu thụ chỉ cần một số giá trị, hãy cân nhắc công bố chúng qua hệ thống tham số, secret manager hoặc kho cấu hình có quyền truy cập được giới hạn đúng phạm vi.

## 7. Backup, versioning và khôi phục state

State là dữ liệu quan trọng cho hoạt động quản lý hạ tầng. Mất hoặc hỏng state có thể làm công cụ mất khả năng nhận diện tài nguyên đã quản lý. Backup và versioning giúp phục hồi sau thao tác sai, lỗi backend hoặc sự cố vận hành.

### Backup và versioning

Với remote object storage, có thể dùng versioning hoặc snapshot theo khả năng của backend. Cần xác định:

- tần suất tạo bản sao lưu;
- thời gian lưu giữ và cách xóa bản cũ;
- quyền đọc/khôi phục backup;
- cách mã hóa và quản lý khóa;
- cách kiểm tra khả năng phục hồi định kỳ;
- người chịu trách nhiệm và quy trình phê duyệt khi khôi phục.

Backup phải được bảo vệ tương đương state đang hoạt động. Nếu bản backup chứa bí mật, việc sao chép sang một bucket hoặc tài khoản ít được kiểm soát hơn vẫn có thể làm lộ dữ liệu.

### Khôi phục state

Khôi phục state là thao tác nhạy cảm vì snapshot cũ có thể không phản ánh tài nguyên thực tế hiện tại. Trước khi khôi phục:

1. Dừng hoặc tuần tự hóa các lượt chạy đang dùng state.
2. Xác định backend, workspace và phiên bản state cần phục hồi.
3. Lưu lại snapshot hiện tại để có thể điều tra hoặc quay lại nếu cần.
4. Đối chiếu thời điểm snapshot với các thay đổi hạ tầng đã xảy ra.
5. Khôi phục theo hướng dẫn của backend/công cụ và kiểm tra quyền, locking.
6. Chạy plan để xem công cụ dự kiến làm gì; không apply ngay nếu chưa hiểu các thay đổi.

Nếu state được phục hồi cũ hơn hạ tầng thật, plan có thể đề xuất tạo lại, cập nhật hoặc xóa tài nguyên ngoài dự kiến. Có thể cần import hoặc điều chỉnh state theo quy trình được kiểm soát trước khi tiếp tục.

## 8. Di chuyển từ local state sang remote backend

Khi nhóm chuyển từ làm việc cá nhân sang cộng tác, cần di chuyển state hiện tại sang backend từ xa để giữ liên kết giữa địa chỉ resource và tài nguyên thật.

Với Terraform, quy trình thường gồm:

1. Chọn backend và tạo bucket/container/workspace cần thiết.
2. Cấu hình quyền, mã hóa, locking, versioning và danh tính truy cập.
3. Thêm cấu hình backend vào root module.
4. Sao lưu state hiện tại theo cách an toàn.
5. Chạy `terraform init` và xác nhận lựa chọn migrate state khi công cụ yêu cầu.
6. Kiểm tra backend mới, workspace và state đã được chuyển.
7. Chạy plan để xác nhận công cụ vẫn nhận diện đúng các tài nguyên.
8. Chỉ xóa bản local cũ theo quy trình lưu giữ và bảo mật sau khi đã xác minh backend mới.

Ví dụ lệnh khởi tạo lại sau khi thay đổi backend:

```shell
terraform init -migrate-state
```

Lệnh này yêu cầu Terraform chuyển state hiện có sang backend mới khi phù hợp. Cần đọc kỹ prompt và bảo đảm đã có backup. Nếu chỉ muốn cấu hình lại backend mà không chuyển state, Terraform có tùy chọn `-reconfigure`; không dùng hai chế độ thay thế nhau theo thói quen mà không hiểu mục tiêu.

Không chỉnh sửa thủ công file state hoặc copy state đang được ghi đồng thời. Thực hiện migration trong cửa sổ có kiểm soát, bảo đảm không có pipeline khác apply cùng state trong lúc chuyển.

## 9. Workspace, backend và ranh giới môi trường

Workspace là một cách để một cấu hình có nhiều state độc lập. Với Terraform CLI, workspace thường hữu ích khi cùng một root configuration quản lý nhiều bản triển khai có cấu trúc tương tự.

Tuy nhiên, workspace không tự động tạo ranh giới bảo mật hoàn chỉnh. Các workspace có thể vẫn dùng chung:

- cùng repository và cấu trúc mã;
- cùng cấu hình provider hoặc quyền truy cập;
- cùng backend và cơ chế quản trị;
- cùng pipeline có thể chọn nhầm workspace nếu biến môi trường hoặc lệnh không rõ ràng.

Với production, nếu cần ranh giới quyền, mạng, lịch triển khai hoặc chính sách khác biệt đáng kể, hãy cân nhắc root configuration và backend riêng, hoặc workspace được quản lý bởi dịch vụ có phân quyền rõ ràng. Không nên dựa duy nhất vào tên workspace để bảo vệ tài nguyên quan trọng.

| Cách tổ chức | Khi phù hợp | Điểm cần chú ý |
|---|---|---|
| Một local state | Học tập hoặc thử nghiệm cá nhân | Khó chia sẻ và không có kiểm soát đồng thời tập trung |
| Một remote backend, nhiều key/state | Nhiều root configuration hoặc môi trường cần state riêng | Phân quyền, naming và locking theo phạm vi state |
| Nhiều workspace trong cùng backend | Cấu trúc triển khai tương tự, quyền và chính sách gần nhau | Tránh nhầm workspace và không coi tên workspace là ranh giới bảo mật |
| Managed workspace/service | Cần tập trung state, run history, policy và phân quyền | Đánh giá quyền truy cập, vị trí lưu trữ, chi phí và khả năng phục hồi |

## 10. Các lệnh state thường gặp và mức độ rủi ro

Terraform cung cấp nhóm lệnh `terraform state` để quan sát hoặc thay đổi dữ liệu state. Các lệnh này cần được sử dụng cẩn trọng và đúng backend/workspace.

| Lệnh | Mục đích | Lưu ý |
|---|---|---|
| `terraform state list` | Liệt kê địa chỉ tài nguyên trong state | Hữu ích để kiểm tra tài nguyên đang được quản lý |
| `terraform state show <address>` | Hiển thị thuộc tính của một đối tượng trong state | Đầu ra có thể chứa dữ liệu nhạy cảm |
| `terraform state mv <source> <destination>` | Di chuyển địa chỉ một đối tượng trong state | Dùng khi refactor địa chỉ; cần phối hợp với thay đổi mã và review plan |
| `terraform state rm <address>` | Xóa liên kết quản lý khỏi state | Không xóa tài nguyên thật; công cụ sẽ không còn quản lý đối tượng qua địa chỉ đó |
| `terraform state pull` | Đọc state hiện tại từ backend ra stdout | Có thể xuất dữ liệu nhạy cảm; không redirect vào file không bảo vệ |
| `terraform state push` | Đẩy state cục bộ lên backend | Rủi ro cao; cần hiểu lineage/serial và chỉ dùng trong quy trình phục hồi hoặc thao tác đặc biệt |

Không dùng `state rm` như cách xóa tài nguyên; nó chỉ bỏ liên kết trong state. Không dùng `state push` để ghi đè state đang hoạt động nếu chưa xác minh nguồn, phiên bản và quy trình khóa. Với thao tác đổi địa chỉ, ưu tiên cơ chế migration được công cụ hỗ trợ như `moved` block khi phù hợp.

## 11. Xung đột, mất state và quy trình xử lý

Một số tình huống có thể xảy ra:

| Tình huống | Tác động | Hướng xử lý ban đầu |
|---|---|---|
| Hai lượt apply cùng lúc | Tranh chấp state hoặc thay đổi tài nguyên xung đột | Dùng locking, giới hạn concurrency và xác minh lượt đang chạy |
| Mất file local state | Mất liên kết quản lý ở máy đó | Tìm backup an toàn; nếu không có, đánh giá import và khôi phục có kiểm soát |
| Xóa nhầm remote state | Công cụ không còn biết tài nguyên đang quản lý | Khôi phục version/snapshot; dừng apply và đối chiếu tài nguyên thực tế |
| State cũ hơn hạ tầng | Plan có thể đề xuất thay đổi sai hoặc không mong muốn | Refresh/plan và điều tra khác biệt trước khi áp dụng |
| Lock bị treo | Các lượt chạy sau không thể ghi state | Xác minh tiến trình, backend và lock ID trước khi gỡ |
| Lộ state hoặc backup | Bí mật và metadata có thể bị lộ | Thu hồi/rotate secret liên quan, giới hạn truy cập và xử lý bản sao theo quy trình sự cố |

Khi có sự cố state, tạm dừng các lượt apply liên quan. Không tạo state mới rồi apply ngay trên tài nguyên cũ vì công cụ có thể tạo trùng hoặc cố thay thế tài nguyên. Hãy xác định backend và snapshot đúng, kiểm kê tài nguyên thực tế, sau đó mới chọn cách phục hồi hoặc import.

## 12. Tiêu chí lựa chọn mô hình lưu trữ

Khi chọn local, remote backend hoặc managed state service, hãy đánh giá:

1. **Số người và pipeline cùng thao tác:** càng nhiều tác nhân cùng quản lý, nhu cầu remote state và locking càng rõ.
2. **Mức độ quan trọng của hạ tầng:** production thường cần backup, versioning, audit và phân quyền mạnh hơn sandbox.
3. **Bảo mật và tuân thủ:** nơi lưu state, vị trí dữ liệu, mã hóa, quyền truy cập và thời gian lưu có đáp ứng chính sách không?
4. **Khả năng locking:** backend có hỗ trợ khóa phù hợp và hành vi khi job bị ngắt như thế nào?
5. **Khả năng phục hồi:** có versioning, snapshot, backup và quy trình restore đã thử nghiệm không?
6. **Tích hợp CI/CD:** runner có thể truy cập backend bằng danh tính riêng và credential ngắn hạn không?
7. **Vận hành:** ai quản lý backend, cập nhật, giám sát, chi phí và xử lý sự cố?
8. **Khả năng di chuyển:** có thể xuất, nhập hoặc chuyển state khi đổi công cụ hay nền tảng không?

Local state thích hợp cho thử nghiệm cá nhân. Remote backend phù hợp khi cần chia sẻ state với cơ chế bảo vệ do nhóm quản lý. Managed state service hữu ích khi cần tập trung workspace, quyền, lịch sử và quy trình thực thi, nhưng cần đánh giá sự phụ thuộc dịch vụ và yêu cầu quản trị dữ liệu.

## 13. Quy trình vận hành state an toàn

Một quy trình quản lý state có thể gồm:

1. Xác định ranh giới state theo root module, môi trường hoặc vòng đời tài nguyên.
2. Chọn backend và cấu hình mã hóa, quyền truy cập, locking và versioning.
3. Dùng danh tính riêng cho local, CI và production; tránh chia sẻ khóa dài hạn.
4. Không commit state, backup, plan hoặc file chứa secret vào repository.
5. Tuần tự hóa các lượt apply cùng state và kiểm tra lock khi job bị gián đoạn.
6. Backup/version state theo chính sách và kiểm tra phục hồi định kỳ.
7. Thực hiện migration, import, mv, rm hoặc push qua quy trình có review và lưu bằng chứng.
8. Sau thao tác state quan trọng, chạy plan và xác minh công cụ nhận diện đúng tài nguyên trước khi apply.

## 14. Tự kiểm tra

Với một nhóm có nhiều kỹ sư và pipeline cùng quản lý hạ tầng production, hãy trả lời:

- State đang lưu ở đâu? Có chứa thuộc tính hoặc bí mật nhạy cảm nào?
- Local state có còn phù hợp khi nhiều người cùng làm việc không?
- Remote backend cung cấp những tính năng nào về locking, mã hóa, versioning và audit?
- Ai có quyền đọc state, ai có quyền ghi và ai quản trị backend?
- Remote state storage có đồng nghĩa với remote execution không?
- Khi cần di chuyển backend, backup và kiểm tra nào phải thực hiện trước?
- Nếu state bị xóa, cũ hoặc khóa bị treo, nhóm sẽ xác minh và phục hồi theo thứ tự nào?
- Workspace có đủ để cô lập production hay cần ranh giới backend, identity và account riêng?

Khi chọn đúng mô hình lưu trữ và quản trị state, nhóm có thể cộng tác trên cùng một nguồn trạng thái đáng tin cậy, giảm xung đột khi triển khai, bảo vệ dữ liệu nhạy cảm và phục hồi có kiểm soát khi xảy ra sự cố.
