# Thực hành di chuyển state giữa backend và xác minh sau di chuyển

## Vì sao cần di chuyển state?

Terraform lưu state để liên kết địa chỉ resource trong cấu hình với tài nguyên thực tế mà provider quản lý. Khi dự án chuyển từ local backend sang remote backend, đổi tài khoản lưu trữ, thay đổi cấu trúc backend hoặc hợp nhất quy trình vận hành, state cần được chuyển sang vị trí mới mà vẫn giữ nguyên các binding hiện có.

Di chuyển state là thao tác chuyển dữ liệu quản lý Terraform từ backend nguồn sang backend đích. Mục tiêu là thay đổi nơi lưu state, không tạo lại hoặc xóa tài nguyên trên nền tảng. Nếu cấu hình backend mới được khởi tạo mà không di chuyển state, Terraform có thể nhìn thấy một state trống và đề xuất tạo lại toàn bộ hạ tầng. Đây là rủi ro lớn nhất cần ngăn chặn trong quá trình migration.

Trong module **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM**, việc di chuyển state cần được thực hiện như một thay đổi vận hành có kế hoạch: xác minh nguồn và đích, sao lưu, dừng các thao tác đồng thời, dùng đúng tùy chọn khởi tạo, kiểm tra workspace và resource sau khi chuyển, rồi chạy plan để xác nhận Terraform vẫn nhận diện đúng hạ tầng.

## Phân biệt migrate-state và reconfigure

Khi backend configuration thay đổi, Terraform thường yêu cầu chạy lại `terraform init`. Có hai tùy chọn dễ nhầm nhưng có mục đích khác nhau:

| Tùy chọn | Ý nghĩa | Có sao chép state từ backend cũ sang backend mới? |
|---|---|---|
| `terraform init -migrate-state` | Khởi tạo backend mới và yêu cầu chuyển state hiện có sang backend đích | Có, nếu migration được xác nhận và hoàn tất thành công |
| `terraform init -reconfigure` | Bỏ cấu hình backend đã lưu trong thư mục làm việc và khởi tạo theo cấu hình mới | Không |

`-migrate-state` phù hợp khi muốn chuyển nơi lưu state nhưng tiếp tục quản lý cùng các tài nguyên. Terraform có thể yêu cầu xác nhận trước khi sao chép state và có thể hỏi cách xử lý các workspace. Hãy đọc kỹ từng lời nhắc, đặc biệt khi backend đích đã có state.

`-reconfigure` chỉ thay đổi cách thư mục làm việc kết nối đến backend. Nó không chuyển state cũ. Nếu backend đích chưa có state tương ứng, Terraform có thể xem đây là môi trường mới. Vì vậy, không dùng `-reconfigure` thay cho migration khi mục tiêu là bảo toàn state.

Không thêm `-force-copy` một cách máy móc để bỏ qua lời nhắc xác nhận. Tùy chọn này tự động chấp thuận thao tác sao chép state; chỉ dùng trong quy trình tự động đã xác định rõ nguồn, đích, backup và kiểm soát phê duyệt.

## Chuẩn bị trước khi di chuyển

Trước khi chạy init, cần xác định đầy đủ phạm vi migration và điều kiện của backend đích.

### Xác minh backend và workspace nguồn

Kiểm tra root module đang làm việc, backend đã khởi tạo và workspace hiện tại:

```bash
terraform workspace show
terraform workspace list
terraform state list
```

Ghi nhận số lượng và các địa chỉ resource quan trọng. Nếu state hiện tại đang quản lý nhiều workspace, cần lập danh sách tất cả workspace và xác định cách chúng sẽ được chuyển. Không giả định chỉ workspace đang chọn là state duy nhất của dự án.

### Kiểm tra backend đích

Trước khi migration, bảo đảm backend đích đã sẵn sàng:

- Tài khoản, bucket, container hoặc project đích đúng với môi trường cần chuyển.
- Danh tính Terraform có quyền đọc/ghi state và sử dụng cơ chế khóa của backend.
- Cấu hình mã hóa, versioning, retention và audit đáp ứng yêu cầu vận hành.
- Key, prefix hoặc workspace mapping không trùng với state của một môi trường khác.
- Nếu đích đã có state, xác định chủ sở hữu và nội dung state đó trước khi tiếp tục.

Không ghi đè state đích đang được một hệ thống khác sử dụng. Nếu state đích đã tồn tại, dừng lại để xác định đây là state cũ cần hợp nhất, state của một môi trường khác hay một migration trước đó đã hoàn thành.

### Dừng các thao tác Terraform đồng thời

Trong cửa sổ migration, tạm dừng pipeline và yêu cầu người vận hành không chạy `plan`, `apply`, `destroy` hoặc các lệnh thay đổi state trên backend nguồn và đích. State locking giúp ngăn nhiều tiến trình ghi cùng lúc khi backend hỗ trợ, nhưng việc phối hợp dừng pipeline vẫn cần thiết để tránh migration đụng với một thay đổi đang diễn ra.

Nếu backend có locking, xác nhận không có lock hợp lệ đang được giữ. Không xóa lock file hoặc dùng `force-unlock` chỉ để làm migration chạy tiếp. Trước hết xác minh tiến trình đang giữ khóa đã kết thúc và làm theo quy trình xử lý lock của backend.

## Sao lưu state trước khi chuyển

State có thể chứa mật khẩu, token, connection string và các giá trị nhạy cảm khác. Tạo bản sao lưu trong vùng lưu trữ được bảo vệ, giới hạn quyền truy cập và đặt thời hạn lưu trữ phù hợp.

Có thể xuất state hiện tại bằng lệnh đọc:

```bash
terraform state pull > state-before-migration.json
```

`terraform state pull` lấy state của workspace đang được chọn. Nếu dự án dùng nhiều workspace, cần chọn và sao lưu từng workspace theo kế hoạch migration, không coi một file backup là bản sao của tất cả workspace.

Lưu ý khi tạo và giữ backup:

- Không commit file JSON state vào Git.
- Không gửi state qua email, chat hoặc artifact công khai.
- Bảo vệ file bằng quyền truy cập hạn chế và mã hóa phù hợp.
- Ghi nhận workspace, backend nguồn và thời điểm sao lưu cùng bản backup.
- Giữ backup cho đến khi backend đích đã được xác minh và quy trình khôi phục được hiểu rõ.

Nếu state có nhiều workspace, có thể tạo tên backup riêng cho từng workspace, ví dụ `state-before-migration-production.json` và `state-before-migration-staging.json`. Cần bảo đảm tên file không làm lộ dữ liệu nhạy cảm và vị trí lưu không nằm trong repository.

## Di chuyển từ local backend sang remote backend

Đây là trường hợp phổ biến khi dự án chuyển từ làm việc cá nhân sang quy trình nhóm hoặc CI/CD.

### Cấu hình backend đích

Ví dụ chuyển sang S3 backend với partial configuration:

```hcl
terraform {
  backend "s3" {
    encrypt      = true
    use_lockfile = true
  }
}
```

File `backend/production.s3.tfbackend` chứa thông tin định tuyến state:

```hcl
bucket = "company-terraform-state"
key    = "application/production/terraform.tfstate"
region = "ap-southeast-1"
```

File `.tfbackend` không được Terraform tự nạp; phải truyền rõ ràng khi init. File này không nên chứa access key hoặc secret. Hãy để AWS SDK/provider backend lấy credential từ profile, environment, role hoặc workload identity của runner.

### Chạy migration

Sau khi đã backup state và dừng các pipeline đang thao tác, chạy:

```bash
terraform init -migrate-state \
  -backend-config="backend/production.s3.tfbackend"
```

Terraform nhận biết cấu hình backend đã thay đổi và đề nghị chuyển state từ local backend sang S3. Đọc lời nhắc và xác nhận đúng backend đích trước khi chấp thuận. Nếu dự án có nhiều workspace, xác nhận Terraform sẽ chuyển các workspace cần thiết và backend đích hỗ trợ cách tổ chức đó.

Sau khi init hoàn tất, kiểm tra lại:

```bash
terraform workspace show
terraform workspace list
terraform state list
```

Các địa chỉ resource trong state đích cần tương ứng với state nguồn. Việc chuyển backend không nên tự tạo hoặc hủy tài nguyên trên nền tảng. Tiếp tục kiểm tra chi tiết một số resource quan trọng bằng `terraform state show` và so sánh output đã lưu.

## Di chuyển giữa hai remote backend

Di chuyển từ một remote backend sang backend khác có quy trình tương tự, nhưng cần chú ý cả quyền truy cập và state đã tồn tại ở đích.

Ví dụ thay backend cũ bằng S3:

```hcl
terraform {
  backend "s3" {
    bucket       = "company-terraform-state-v2"
    key          = "platform/production/terraform.tfstate"
    region       = "ap-southeast-1"
    encrypt      = true
    use_lockfile = true
  }
}
```

Sau khi xác minh bucket, key, quyền và trạng thái đích, chạy:

```bash
terraform init -migrate-state
```

Terraform sẽ sử dụng cấu hình backend mới trong root module hoặc partial configuration đã truyền. Khi có lời nhắc về việc di chuyển state, kiểm tra rõ nguồn và đích. Nếu backend đích có state, không chấp thuận ghi đè khi chưa xác minh nguồn gốc và quyết định hợp nhất.

Sau migration, giữ backend nguồn ở trạng thái không được sử dụng để tránh hai bản state tiếp tục bị cập nhật độc lập. Không xóa state nguồn ngay lập tức; giữ lại theo chính sách backup và thời gian rollback đã định, đồng thời ghi rõ backend đích là nơi duy nhất được phép tiếp tục quản lý.

## Di chuyển state có nhiều workspace

Workspace là các state độc lập gắn với cùng root module và backend. Khi backend hỗ trợ nhiều workspace, migration cần bảo toàn từng state, không chỉ state của workspace `default` hoặc workspace đang chọn.

Trước khi chuyển, liệt kê workspace:

```bash
terraform workspace list
```

Ghi nhận state tương ứng với từng workspace. Khi chạy `terraform init -migrate-state`, Terraform có thể hỏi có di chuyển các workspace khác hay không. Xem xét lời nhắc và xác nhận danh sách workspace cần chuyển; không bỏ qua workspace production hoặc workspace có tài nguyên đang được quản lý.

Sau migration, kiểm tra lại danh sách workspace và lần lượt chọn từng workspace cần xác minh:

```bash
terraform workspace select production
terraform state list

terraform workspace select staging
terraform state list
```

Không dùng một kết quả `state list` duy nhất để kết luận tất cả workspace đã được chuyển. Với từng workspace, đối chiếu các địa chỉ, output và thông tin state đã ghi nhận trước migration.

Nếu backend đích không hỗ trợ workspace theo cách backend nguồn đang dùng, cần thiết kế ánh xạ state riêng trước khi di chuyển. Không tự gộp nhiều workspace vào một key state, vì điều đó có thể làm nhiều môi trường cùng một state và phá vỡ ranh giới quản lý.

## Xác minh sau khi di chuyển

Migration chỉ được xem là hoàn tất khi backend đích chứa state đúng và Terraform tiếp tục nhận diện đúng tài nguyên. Có thể xác minh theo nhiều lớp.

### 1. Xác minh backend và workspace

Kiểm tra Terraform đã khởi tạo backend mới và đang chọn đúng workspace:

```bash
terraform workspace show
terraform workspace list
```

Nếu cần kiểm tra metadata backend đã lưu trong thư mục làm việc, xem thông tin `.terraform` theo quy trình nội bộ và không chia sẻ dữ liệu credential. Không xóa thư mục `.terraform` trong lúc đang xác minh vì nó chứa metadata khởi tạo backend.

### 2. Xác minh địa chỉ resource

Liệt kê state đích:

```bash
terraform state list
```

So sánh danh sách địa chỉ với ghi nhận trước migration. Các địa chỉ như `aws_vpc.main`, `module.network.aws_subnet.private["app"]` hoặc `aws_instance.worker[0]` cần tiếp tục được nhận diện trong state mới.

Kiểm tra chi tiết một số resource quan trọng:

```bash
terraform state show 'module.network.aws_vpc.main'
terraform state show 'aws_instance.worker[0]'
```

Đối chiếu ID cloud, ARN, region, thuộc tính quan trọng và các output. Không cần mọi giá trị trong state phải giống từng byte nếu Terraform hoặc provider có chuẩn hóa dữ liệu, nhưng binding và danh tính tài nguyên cần đúng.

### 3. Đối chiếu metadata state

Nếu đã lưu bản sao trước migration, có thể kiểm tra các trường metadata như `lineage` và `serial` trong state JSON được bảo vệ. `lineage` nhận diện chuỗi lịch sử của state; `serial` tăng khi state thay đổi. Trong một migration thuần túy, cần bảo đảm state đích tiếp tục đại diện cho cùng lịch sử quản lý và không vô tình khởi tạo một state hoàn toàn mới.

Không chỉnh tay JSON state để sửa `lineage`, `serial` hoặc resource binding. Nếu phát hiện metadata không như dự kiến, dừng thao tác và điều tra bằng backup cùng log migration trước khi tiếp tục.

### 4. Chạy plan để xác nhận không tạo lại hạ tầng

Sau khi xác nhận backend và state, chạy plan thông thường:

```bash
terraform plan -detailed-exitcode
```

Với `-detailed-exitcode`, mã thoát thường có ý nghĩa:

| Exit code | Ý nghĩa |
|---|---|
| `0` | Plan thành công, không có thay đổi được đề xuất |
| `1` | Lỗi khi lập kế hoạch |
| `2` | Plan thành công, có thay đổi được đề xuất |

Nếu migration chỉ chuyển nơi lưu state và cấu hình, provider, hạ tầng không thay đổi, plan thường không nên đề xuất tạo lại toàn bộ tài nguyên. Nếu xuất hiện nhiều hành động create hoặc destroy bất ngờ, dừng lại. Kiểm tra backend, workspace, key, provider configuration, biến đầu vào và liệu state đích có thực sự là bản state đã chuyển hay không.

Plan có thể đề xuất thay đổi do drift hoặc dữ liệu bên ngoài thay đổi kể từ lần plan trước. Không tự động quy mọi diff là lỗi migration; cần lần theo từng địa chỉ và nguyên nhân. Tuy nhiên, không apply một plan có nhiều create/destroy chưa giải thích được chỉ để làm cho state đích có vẻ đầy đủ.

## Quy trình rollback khi migration không đạt

Nếu init hoặc xác minh sau migration thất bại, hãy dừng pipeline và tránh chạy apply. Trước khi rollback, xác định chính xác state nào đã được ghi ở nguồn và đích, workspace nào đã chuyển và có thao tác nào diễn ra sau migration hay không.

Một quy trình xử lý an toàn:

1. Tạm dừng tất cả thao tác Terraform trên backend nguồn và đích.
2. Xác định backend đang được thư mục làm việc sử dụng và workspace hiện tại.
3. Kiểm tra state nguồn, state đích và backup trước migration; không giả định chúng giống nhau.
4. Nếu migration chưa hoàn tất và state nguồn còn nguyên, khôi phục kết nối tới backend nguồn theo cấu hình đã xác minh.
5. Nếu state đã được chuyển nhưng backend đích không hợp lệ, lập kế hoạch chuyển ngược bằng `terraform init -migrate-state` sau khi xác nhận đích quay về và bảo đảm không có cập nhật mới bị mất.
6. Chỉ dùng backup để khôi phục theo quy trình có phê duyệt; không ghi đè state mới hơn bằng bản backup cũ nếu chưa đánh giá các thay đổi đã phát sinh.
7. Sau khi khôi phục, chạy state list, state show và plan để xác nhận Terraform nhận diện đúng tài nguyên trước khi mở lại pipeline.

`terraform init -reconfigure` có thể được dùng để kết nối lại với backend đã có state đúng mà không copy state. Nó không tự khôi phục dữ liệu đã mất và không nên được dùng để che giấu một migration thất bại. Nếu cần chuyển state ngược, phải dùng quy trình migration có xác nhận và backup phù hợp.

## Bảo vệ state trong suốt quá trình migration

State và backup state có thể chứa dữ liệu nhạy cảm. Các biện pháp cần duy trì trước, trong và sau migration:

- Dùng mã hóa khi truyền và khi lưu nếu backend hỗ trợ.
- Cấp quyền tối thiểu cho danh tính đọc/ghi state và lock file.
- Giữ state backup trong vùng lưu trữ hạn chế quyền truy cập.
- Không commit state, plan file, `.terraform` hoặc credential vào Git.
- Không đưa nội dung state vào log CI/CD hoặc hệ thống ticket công khai.
- Dừng các job cũ và chỉ cho phép một backend được dùng làm nguồn ghi sau khi migration hoàn tất.
- Giữ lịch sử phiên bản hoặc backup backend theo chính sách phục hồi của tổ chức.
- Ghi nhận người thực hiện, thời điểm, backend nguồn/đích, workspace và kết quả xác minh.

State locking bảo vệ các thao tác ghi đồng thời nếu backend hỗ trợ. Trong migration, cần xác nhận không có tiến trình nào tiếp tục ghi state cũ sau khi chuyển. Khi backend đích đã trở thành nguồn chính, cập nhật pipeline và quyền truy cập để mọi lần chạy sau dùng đúng backend đó.

## Lỗi thường gặp và cách xử lý

**Chạy `-reconfigure` và nghĩ state đã được chuyển.** `-reconfigure` chỉ kết nối tới backend mới; nó không sao chép state. Nếu backend đích trống, Terraform có thể đề xuất tạo lại resource. Dùng `-migrate-state` khi mục tiêu là chuyển state.

**Backend đích đã có state.** Không chấp thuận ghi đè ngay. Xác minh state đích thuộc môi trường nào, có resource binding nào và liệu đây là migration cũ hay state đang được sử dụng. Dừng nếu chưa xác định được quyền sở hữu.

**Chỉ chuyển workspace hiện tại.** Một dự án có thể có nhiều workspace. Đối chiếu danh sách trước và sau migration, rồi xác minh từng workspace cần chuyển.

**State list sau migration rỗng.** Kiểm tra backend, bucket/container, key/prefix, workspace và quyền truy cập. Có thể Terraform đang kết nối nhầm state hoặc state đích chưa được migration. Không apply để thử.

**Plan đề xuất tạo lại nhiều tài nguyên.** Dừng và xác minh state đích có cùng binding với nguồn hay không. Kiểm tra module path, provider, biến, workspace và refresh. Không apply một plan chưa giải thích được.

**Credential bị lộ trong file backend hoặc log.** Thu hồi/luân chuyển credential nếu cần, chuyển sang credential chain hoặc workload identity, bảo vệ metadata `.terraform` và artifact plan.

**Lock không được giải phóng.** Xác minh có tiến trình Terraform đang chạy hay không, kiểm tra lock ID và quyền backend. Chỉ force-unlock khi đã chắc chắn lock bị bỏ lại và không còn tiến trình hợp lệ.

## Checklist hoàn tất migration

| Hạng mục | Điều kiện đạt |
|---|---|
| Backend nguồn | Đã xác định đúng loại backend, địa chỉ state và workspace |
| Backend đích | Đã kiểm tra quyền, key/prefix, mã hóa và locking |
| Backup | Đã lưu state của từng workspace trong vùng bảo vệ |
| Tiến trình đồng thời | Pipeline và thao tác ghi state đã tạm dừng |
| Migration | Đã dùng `terraform init -migrate-state` và xác nhận đúng nguồn/đích |
| Workspace | Danh sách và state của các workspace cần chuyển được bảo toàn |
| Resource binding | `state list` và `state show` nhận diện đúng tài nguyên |
| Plan | Không có create/destroy bất ngờ; mọi diff đều được giải thích |
| Backend cũ | Được giữ theo chính sách backup và không còn là nơi ghi hoạt động |
| Pipeline | Đã cập nhật để dùng backend đích và danh tính phù hợp |
| Bảo mật | State, backup, plan và metadata được giới hạn quyền truy cập |

## Kết luận

Di chuyển state giữa backend cần dùng `terraform init -migrate-state` để chuyển các binding đang được Terraform quản lý; `-reconfigure` chỉ thay đổi kết nối backend và không sao chép state. Trước khi chuyển, hãy xác minh nguồn, đích, workspace, quyền, locking và tạo backup được bảo vệ; dừng các tiến trình ghi state đồng thời. Sau migration, kiểm tra workspace, `terraform state list`, `terraform state show`, metadata state và chạy plan để bảo đảm Terraform vẫn nhận diện đúng tài nguyên, không đề xuất tạo hoặc xóa hạ tầng ngoài dự kiến. Chỉ mở lại pipeline khi backend đích đã được xác nhận là nguồn state chính và có quy trình rollback rõ ràng.
