# Di chuyển nơi lưu trạng thái và kiểm tra tính nhất quán

State là dữ liệu quan trọng để công cụ IaC liên kết khai báo trong mã với tài nguyên thực tế. Khi dự án phát triển, nhóm có thể cần chuyển state từ máy cá nhân sang backend dùng chung, đổi object storage, chuyển sang dịch vụ quản lý tập trung hoặc tổ chức lại phạm vi lưu trữ theo môi trường.

Di chuyển state là thao tác vận hành nhạy cảm. Nếu chuyển sai backend, sai key hoặc sai workspace, công cụ có thể đọc một state trống và hiểu nhầm rằng tài nguyên chưa tồn tại. Plan khi đó có thể đề xuất tạo lại hoặc thay thế tài nguyên đang chạy. Nếu hai pipeline cùng ghi state trong lúc di chuyển, dữ liệu có thể bị phân nhánh hoặc không còn phản ánh cùng một trạng thái hạ tầng.

Bài viết sử dụng Terraform để minh họa. Mục tiêu của quy trình là chuyển nơi lưu state mà vẫn giữ đúng ánh xạ tài nguyên, xác minh backend đích và chỉ tiếp tục triển khai khi đã chứng minh state nhất quán.

## 1. State và backend khác nhau như thế nào?

State lưu thông tin ánh xạ giữa địa chỉ resource trong cấu hình và định danh resource trên nền tảng. Nó cũng có thể chứa thuộc tính do provider trả về, metadata và dữ liệu nhạy cảm.

Backend xác định nơi Terraform lưu state và cách truy cập nó. Tùy backend, nó có thể cung cấp thêm cơ chế khóa, versioning hoặc tích hợp với dịch vụ quản lý.

Ví dụ:

- Local backend lưu state trong file trên máy chạy Terraform.
- S3 backend lưu state trong object storage và có thể dùng cơ chế khóa được backend hỗ trợ.
- HCP Terraform lưu state trong workspace do dịch vụ quản lý.
- Backend khác có thể lưu state trong dịch vụ hoặc hệ thống lưu trữ tương ứng.

Luồng quản lý cơ bản:

~~~mermaid
flowchart TD
    CONFIG["Mã Terraform"] --> ENGINE["Terraform CLI"]
    BACKEND["Backend lưu state"] <--> ENGINE
    PROVIDER["Provider / API nền tảng"] <--> ENGINE
    ENGINE --> PLAN["Đối chiếu và lập plan"]
    PLAN --> APPLY["Apply thay đổi"]
    APPLY --> PROVIDER
    APPLY --> BACKEND
~~~

Di chuyển backend thay đổi nơi state được lưu và cách Terraform kết nối đến state. Nó không có nghĩa là chuyển tài nguyên cloud sang nơi khác. Ví dụ, chuyển state từ local sang S3 không di chuyển máy chủ AWS, mạng hoặc database; nó chỉ chuyển dữ liệu quản lý để Terraform tiếp tục nhận diện các tài nguyên đó.

## 2. Phân biệt di chuyển backend với các thao tác state khác

Các thao tác liên quan đến state có mục đích khác nhau. Cần xác định đúng loại công việc trước khi chạy lệnh.

| Thao tác | Mục đích | Tác động chính |
|---|---|---|
| Backend migration | Chuyển nơi lưu state | Di chuyển dữ liệu state sang backend đích |
| Backend reconfiguration | Khởi tạo lại kết nối với backend đã chọn | Không tự chuyển state cũ sang backend mới |
| Resource address move | Đổi địa chỉ resource trong cấu hình | Cập nhật ánh xạ địa chỉ trong state |
| Import resource | Nhận quản lý một resource đã tồn tại | Thêm ánh xạ resource vào state |
| Remove binding | Bỏ ánh xạ resource khỏi state | Terraform ngừng quản lý resource qua state đó; resource thực tế không tự bị xóa |
| Resource destroy | Hủy resource theo cấu hình | Tác động trực tiếp đến hạ tầng |

Với Terraform, khi thay đổi backend và muốn chuyển state hiện có, thường dùng:

~~~bash
terraform init -migrate-state
~~~

Nếu chỉ dùng:

~~~bash
terraform init -reconfigure
~~~

Terraform khởi tạo lại backend theo cấu hình mới mà không thực hiện quy trình di chuyển state từ backend cũ. State nguồn vẫn nằm ở nơi cũ. Nếu backend mới chưa có state, lần plan sau có thể nhìn thấy một state rỗng và đề xuất tạo resource mới. Vì vậy, không dùng tùy chọn reconfigure thay cho migration khi mục tiêu là chuyển state hiện có.

Nếu mục tiêu là đổi địa chỉ resource trong cùng state, hãy xem xét moved block hoặc lệnh terraform state mv. Nếu resource đã tồn tại nhưng chưa có binding trong state, cần quy trình import. Những thao tác này không thay thế backend migration.

## 3. Khi nào cần chuyển nơi lưu state?

Một số tình huống thường gặp:

**Chuyển từ local sang backend dùng chung.** Nhiều thành viên hoặc pipeline cần sử dụng cùng state, có khóa và lịch sử phiên bản.

**Thay đổi backend do yêu cầu vận hành.** Tổ chức chuyển sang object storage, dịch vụ quản lý tập trung hoặc backend chuẩn hóa mới.

**Tách state theo môi trường hoặc nhóm sở hữu.** Development, staging và production cần quyền, vòng đời hoặc quy trình phục hồi riêng.

**Di chuyển repository hoặc root configuration.** Mã được chuyển sang vị trí mới nhưng state cần tiếp tục quản lý cùng các tài nguyên.

**Thay đổi chính sách lưu trữ.** Backend hiện tại không đáp ứng yêu cầu về mã hóa, versioning, audit hoặc phân quyền.

Trước khi chọn cách làm, hãy xác định mục tiêu chính xác: chỉ chuyển vị trí lưu trữ, đổi địa chỉ resource, chia một state thành nhiều state hay hợp nhất nhiều state. Mỗi trường hợp có quy trình khác nhau. Backend migration không tự chia hoặc hợp nhất các state độc lập.

## 4. Chuẩn bị trước khi di chuyển

Không nên bắt đầu migration khi chưa biết rõ nguồn và đích.

### Xác định phạm vi nguồn

Ghi nhận:

- Root configuration đang được sử dụng.
- Backend hiện tại và vị trí state.
- Workspace đang chọn và danh sách workspace có liên quan.
- Account, project, subscription và region mà provider đang truy cập.
- Số lượng và địa chỉ resource trong state.
- Phiên bản Terraform, provider và module.
- Pipeline hoặc người dùng có quyền chạy plan/apply.

Các lệnh hỗ trợ kiểm tra:

~~~bash
terraform workspace show
terraform workspace list
terraform state list
terraform version
~~~

Lệnh terraform state list cho biết những địa chỉ resource đang được state quản lý. Không cần in toàn bộ state ra terminal hoặc ticket nếu không có nhu cầu, vì state có thể chứa dữ liệu nhạy cảm.

### Xác định backend đích

Backend đích cần được tạo và kiểm tra trước:

- Tài khoản hoặc project lưu trữ đúng.
- Bucket, container, workspace hoặc key đã được xác định.
- Quyền đọc, ghi và khóa state phù hợp.
- Mã hóa khi lưu và khi truyền.
- Versioning hoặc cơ chế snapshot/backup.
- Chính sách lưu giữ và audit.
- Cơ chế ngăn nhiều tiến trình ghi đồng thời.

Nếu backend đích đã chứa state, cần xác định state đó thuộc root configuration nào. Không ghi đè một state không rõ nguồn gốc và không giả định hai state có thể được hợp nhất bằng migration thông thường.

### Tạm dừng các tiến trình ghi

Trong thời gian chuyển, cần dừng hoặc khóa các pipeline có thể chạy apply, các job tự động và thao tác thủ công trên cùng state. Chỉ một bên nên có quyền thực hiện ghi trong giai đoạn migration.

Khóa backend bảo vệ các thao tác ghi theo cơ chế của backend, nhưng không thay thế việc điều phối pipeline. Một job có thể bắt đầu sau khi migration hoàn tất nhưng vẫn dùng cấu hình backend cũ hoặc file plan đã tạo trước đó. Cần vô hiệu hóa các plan cũ và xác nhận mọi job sẽ khởi tạo lại đúng backend.

## 5. Sao lưu state và bảo vệ bản sao

Trước khi di chuyển, tạo bản sao state từ nguồn theo quy trình được công cụ hỗ trợ. Với Terraform, có thể xuất state hiện tại bằng:

~~~bash
terraform state pull
~~~

Có thể chuyển output vào một file backup được bảo vệ trong môi trường vận hành. File backup phải được xem như dữ liệu nhạy cảm:

- Lưu ở vị trí có quyền truy cập giới hạn.
- Mã hóa khi lưu trữ và truyền.
- Không commit vào Git.
- Không đính kèm vào log hoặc ticket công khai.
- Ghi lại thời điểm, backend nguồn, workspace và người thực hiện.
- Giữ lại theo thời hạn được tổ chức quy định.

Nếu backend có versioning hoặc snapshot, xác nhận đã có phiên bản phục hồi được và biết cách khôi phục. Bản sao lưu chỉ có giá trị khi nhóm biết cách đọc và phục hồi nó.

Không chỉnh sửa JSON state bằng tay để “sửa cho khớp”. Nếu state có vấn đề, dùng các lệnh state management được hỗ trợ hoặc quy trình phục hồi đã kiểm thử.

## 6. Cấu hình backend đích

Ví dụ dưới đây dùng Terraform S3 backend. Trong root configuration, khai báo loại backend:

~~~hcl
terraform {
  backend "s3" {}
}
~~~

Một file cấu hình backend riêng có thể chứa thông tin định vị state:

~~~hcl
bucket       = "org-iac-state"
key          = "prod/network/terraform.tfstate"
region       = "ap-southeast-1"
encrypt      = true
use_lockfile = true
~~~

Tùy chọn use_lockfile cần phiên bản Terraform và backend hỗ trợ. Hãy kiểm tra yêu cầu phiên bản và cơ chế locking của backend đang sử dụng. Backend khác có thể dùng cấu hình và cách khóa khác.

Khởi tạo backend với file cấu hình:

~~~bash
terraform init -backend-config="backend-prod.hcl"
~~~

Nếu đang chuyển state hiện có, sử dụng tùy chọn migration ở bước tiếp theo. File backend không nên chứa access key hoặc secret. Nên dùng role, profile, workload identity hoặc credential ngắn hạn từ môi trường chạy.

Cấu hình backend được lưu trong metadata khởi tạo cục bộ và có thể được đóng gói trong một số artifact như plan. Vì vậy, không truyền bí mật trực tiếp qua backend config hoặc tham số dòng lệnh nếu có thể tránh được.

## 7. Quy trình chuyển state sang backend mới

Một quy trình tham khảo khi chuyển từ local backend sang backend từ xa:

~~~mermaid
flowchart TD
    A["Dừng pipeline và thao tác ghi"] --> B["Kiểm tra nguồn, workspace và resource"]
    B --> C["Sao lưu state nguồn"]
    C --> D["Chuẩn bị backend đích và quyền"]
    D --> E["Cập nhật backend configuration"]
    E --> F["terraform init -migrate-state"]
    F --> G["Kiểm tra workspace và state đích"]
    G --> H["Chạy refresh-only plan"]
    H --> I["Chạy normal plan"]
    I --> J{"State và plan nhất quán?"}
    J -- "Không" --> K["Dừng, điều tra và phục hồi"]
    J -- "Có" --> L["Mở lại pipeline với backend mới"]
    L --> M["Theo dõi lần chạy kế tiếp"]
~~~

Các bước thực hiện:

1. **Đóng băng thao tác ghi.** Tạm dừng pipeline apply và thông báo cho người đang làm việc trên root configuration.
2. **Kiểm tra nguồn.** Xác nhận root module, backend, workspace và danh sách resource.
3. **Sao lưu.** Lưu bản state nguồn vào vị trí an toàn và kiểm tra file backup không rỗng.
4. **Chuẩn bị đích.** Tạo bucket hoặc workspace, cấu hình mã hóa, versioning, quyền và locking.
5. **Cập nhật backend configuration.** Chỉ thay đổi thông tin backend cần thiết, giữ nguyên cấu hình resource.
6. **Khởi tạo migration.** Chạy terraform init -migrate-state cùng cấu hình backend đích. Đọc kỹ thông báo và xác nhận đúng nguồn, đúng đích trước khi đồng ý.
7. **Kiểm tra state đích.** Xác nhận workspace, danh sách resource và các thuộc tính đại diện.
8. **Đối chiếu với hạ tầng.** Chạy refresh-only plan và xem các khác biệt mà provider phát hiện.
9. **Tạo plan thông thường.** Kiểm tra xem có thao tác create, replace hoặc destroy ngoài dự kiến không.
10. **Mở lại pipeline.** Chỉ cho phép apply sau khi backend, state và plan đã được xác minh.

Lệnh migration thường có dạng:

~~~bash
terraform init -migrate-state -backend-config="backend-prod.hcl"
~~~

Terraform có thể yêu cầu xác nhận khi phát hiện state hiện có và đề nghị sao chép sang backend mới. Nếu backend đích đã có state hoặc nội dung nguồn/đích không đúng như dự kiến, dừng lại để điều tra. Không ép ghi đè chỉ để hoàn tất lệnh.

Với remote-to-remote migration, nguyên tắc tương tự: dừng ghi, sao lưu nguồn, xác định state đích, thay đổi backend và dùng quy trình migration được Terraform hỗ trợ. Hãy kiểm tra hướng dẫn cụ thể của backend và phiên bản công cụ đang chạy.

## 8. Xử lý nhiều workspace

Terraform workspace cho phép một root configuration có nhiều state instance. Khi di chuyển backend, cần xác định tất cả workspace cần được chuyển và kiểm tra workspace mặc định cùng các workspace có tên.

Trước migration:

~~~bash
terraform workspace list
terraform workspace show
~~~

Sau migration, chạy lại các lệnh trên và xác nhận workspace cần thiết vẫn có mặt. Chọn từng workspace có liên quan và kiểm tra danh sách resource:

~~~bash
terraform workspace select prod
terraform state list
~~~

Không giả định rằng kiểm tra workspace hiện tại là đủ nếu backend nguồn có nhiều workspace. Nếu một số workspace không được chuyển, cần ghi rõ phạm vi và xử lý riêng trước khi cho phép pipeline của workspace đó chạy lại.

Không dùng cùng một backend key cho các root configuration độc lập. Hai root module khác nhau ghi vào cùng một state có thể gây xung đột quyền sở hữu và làm sai ánh xạ resource.

## 9. Kiểm tra tính nhất quán sau migration

Migration thành công về mặt lệnh chưa đủ để kết luận state đã sẵn sàng. Cần kiểm tra cả nơi lưu, nội dung state và quan hệ với hạ tầng thực tế.

### Kiểm tra backend và workspace

Xác nhận:

- Terraform đang dùng đúng loại backend.
- Bucket, container, workspace hoặc key đúng môi trường.
- Danh tính chạy có quyền đọc/ghi đúng backend.
- Workspace hiện tại và danh sách workspace khớp với phạm vi cần chuyển.
- Cơ chế khóa có hoạt động.
- State nguồn không còn được pipeline sử dụng.

Có thể xem metadata backend qua trạng thái khởi tạo và kiểm tra quyền bằng thao tác đọc phù hợp. Không dựa duy nhất vào tên file cấu hình; cần xác minh account và tài nguyên lưu trữ thực tế.

### Kiểm tra ánh xạ resource

Dùng:

~~~bash
terraform state list
~~~

So sánh danh sách địa chỉ resource trước và sau migration. Chọn một số resource đại diện để xem chi tiết:

~~~bash
terraform state show aws_instance.application
terraform state show aws_vpc.main
~~~

Đối chiếu định danh resource với nền tảng đích. Ví dụ instance ID, VPC ID hoặc database identifier phải thuộc đúng account và region. Không cần đưa toàn bộ thuộc tính nhạy cảm vào báo cáo kiểm tra.

Nếu danh sách resource khác nhau, không vội import hoặc xóa binding. Trước tiên xác định workspace, state key và phạm vi root configuration có đúng không.

### Kiểm tra metadata state

State của Terraform có metadata như lineage và serial. Lineage giúp nhận diện lịch sử của một state; serial biểu thị phiên bản tuần tự của state trong quá trình cập nhật.

Khi điều tra, có thể dùng terraform state pull để xem bản state được xuất ra và kiểm tra metadata cần thiết trong môi trường an toàn. Không chỉnh sửa lineage hoặc serial thủ công. Một state có vẻ hợp lệ về JSON nhưng sai lineage hoặc không thuộc đúng root configuration vẫn có thể gây nhầm lẫn trong vận hành.

Không nên dùng một giá trị serial giống nhau làm bằng chứng duy nhất rằng migration đúng. Cần kiểm tra cả nguồn, đích, workspace, resource mapping, backend identity và plan.

## 10. Dùng refresh-only plan để kiểm tra drift

Sau migration, Terraform cần đối chiếu state với tài nguyên thực tế qua provider. Lệnh:

~~~bash
terraform plan -refresh-only
~~~

tạo một plan chỉ tập trung vào cập nhật state theo thông tin provider đọc được. Nó giúp nhận diện khác biệt giữa state và hạ tầng hiện tại mà không lập kế hoạch thay đổi cấu hình mong muốn theo cách thông thường.

Nếu refresh-only plan có thay đổi, hãy xem từng thuộc tính:

- Có phải thay đổi hợp lệ do nền tảng tự cập nhật?
- Có thao tác thủ công ngoài IaC tạo ra drift không?
- Provider đang đọc đúng account và region không?
- Có tài nguyên nào bị thay đổi hoặc xóa trong lúc migration không?
- State có đang trỏ đến đúng resource ID không?

Không áp dụng refresh-only plan một cách tự động khi chưa hiểu khác biệt. Nếu thay đổi là hợp lệ và cần cập nhật state, review rồi mới áp dụng. Nếu khác biệt xuất phát từ cấu hình sai hoặc sai backend, cần sửa nguyên nhân trước.

Sau khi kiểm tra refresh-only, chạy plan thông thường:

~~~bash
terraform plan -detailed-exitcode
~~~

Mã thoát thường được diễn giải như sau:

- **0:** plan thành công và không có thay đổi cần thực hiện.
- **1:** có lỗi khi tạo plan.
- **2:** plan thành công và có thay đổi được đề xuất.

Mã 2 không tự động có nghĩa migration thất bại. Có thể đã có drift hoặc thay đổi cấu hình đang chờ. Cần đọc chi tiết plan và xác định mọi thao tác create, update, replace hoặc destroy có phù hợp hay không.

## 11. Nhận diện các dấu hiệu state không nhất quán

| Dấu hiệu | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Plan đề xuất tạo lại toàn bộ resource | Backend hoặc key trỏ đến state trống | Xác minh backend, key và workspace |
| Resource biến mất khỏi state list | Chọn nhầm workspace hoặc state nguồn chưa được chuyển | Kiểm tra workspace và backup nguồn |
| Resource ID thuộc account khác | Provider identity hoặc alias sai | Xác minh account, role và region |
| Backend báo state lock | Có tiến trình khác đang ghi hoặc lock còn sót | Kiểm tra pipeline và lock owner trước khi xử lý |
| State đích đã có dữ liệu | Đích không rỗng hoặc thuộc root configuration khác | Dừng migration và xác định quyền sở hữu |
| Refresh-only plan báo nhiều khác biệt | Drift, provider sai hoặc state lỗi thời | Đối chiếu API và lịch sử thay đổi |
| Hai pipeline có kết quả plan khác nhau | Dùng backend, biến hoặc commit khác nhau | So sánh cấu hình và metadata lần chạy |
| Terraform báo lineage không khớp | Đang dùng state khác hoặc thao tác phục hồi sai | Xác định state nguồn chính thức, không sửa metadata bằng tay |

Nếu plan đề xuất destroy hoặc replace nhiều tài nguyên ngay sau migration, hãy dừng. Không apply chỉ để “đồng bộ” trước khi tìm được nguyên nhân.

## 12. Locking và ghi đồng thời

State backend cần cơ chế ngăn hai tiến trình cùng ghi vào một state. Khi một tiến trình đang apply, tiến trình khác phải chờ hoặc bị từ chối tùy backend.

Locking giúp tránh ghi đè state trong các thao tác đồng thời. Tuy nhiên, khóa không bảo vệ khỏi mọi lỗi:

- Người vận hành có thể chọn nhầm backend key.
- Pipeline có thể dùng một workspace khác.
- Một file plan cũ có thể được áp dụng sau khi state thay đổi.
- Hai root configuration khác nhau có thể cùng khai báo một tài nguyên.
- Người có quyền quản trị có thể can thiệp backend ngoài quy trình.

Vì vậy, cần kết hợp locking với điều phối pipeline, kiểm tra backend identity, phân quyền và quy trình review.

Không xóa lock thủ công khi chưa xác định tiến trình sở hữu. Chỉ dùng lệnh force-unlock khi đã xác nhận lock thuộc một lần chạy đã chết hoặc không còn hoạt động và đã hiểu rủi ro. Nếu tiến trình cũ vẫn đang chạy, force-unlock có thể cho phép hai lần apply ghi đồng thời.

## 13. Phục hồi khi migration thất bại

Nếu migration thất bại hoặc kết quả kiểm tra không đạt, ưu tiên giữ nguyên nguồn state đáng tin cậy và ngăn các tiến trình ghi mới.

Quy trình xử lý:

1. Dừng pipeline apply và thông báo cho người vận hành liên quan.
2. Ghi nhận lỗi, backend nguồn, backend đích và workspace.
3. Kiểm tra state nguồn còn nguyên và backup có thể đọc được.
4. Kiểm tra state đích đã được tạo một phần hay chưa.
5. Xác định backend nào là nguồn chính thức tại thời điểm cuối cùng.
6. Không cho phép hai backend tiếp tục nhận ghi độc lập.
7. Nếu cần, quay lại backend nguồn theo quy trình reconfiguration có kiểm soát hoặc phục hồi từ backup.
8. Xác minh state và tạo plan mới trước khi tiếp tục.

Nếu backend đích có state mới hơn do đã có thao tác ghi, không tự động chép đè state nguồn lên đích hoặc ngược lại. Cần xác định tài nguyên nào đã thay đổi, state nào phản ánh những thay đổi đó và có thao tác nào đã hoàn tất trên nền tảng.

Lệnh terraform state push là thao tác rủi ro cao vì có thể ghi state vào backend đang dùng. Chỉ dùng trong quy trình phục hồi được đánh giá kỹ, với bản backup đúng, kiểm tra lineage/serial và sự phê duyệt cần thiết. Không dùng lệnh này như cách thông thường để giải quyết mọi lỗi migration.

## 14. Phân biệt migration backend với import và move resource

Trong quá trình tổ chức lại repository, nhóm có thể vừa chuyển backend vừa chuyển resource giữa module hoặc root configuration. Hãy tách các công việc này thành các bước có thể kiểm tra riêng.

**Backend migration** chuyển nơi lưu state và giữ ánh xạ resource trong phạm vi state được chuyển.

**Moved block hoặc state mv** thay đổi địa chỉ resource trong state khi resource được chuyển vị trí trong mã. Ví dụ:

~~~hcl
moved {
  from = aws_instance.application
  to   = module.web.aws_instance.application
}
~~~

**Import** nhận quản lý một resource đã tồn tại nhưng chưa có binding trong state. Import không tự bảo đảm cấu hình khai báo đã khớp mọi thuộc tính thực tế; cần plan và điều chỉnh cấu hình sau đó.

**State rm** xóa binding khỏi state nhưng không xóa resource trên nền tảng. Dùng nhầm lệnh này có thể khiến Terraform không còn nhận diện tài nguyên, rồi đề xuất tạo resource mới ở lần chạy tiếp theo.

Nếu cần cả chuyển backend và đổi địa chỉ resource, nên thực hiện từng thay đổi một: migration backend trước, xác minh state; sau đó mới refactor địa chỉ resource và kiểm tra plan.

## 15. Bảo mật và quản trị state sau khi chuyển

Sau migration, trách nhiệm vận hành backend đích cần được ghi nhận rõ.

- Cấp quyền tối thiểu cho người dùng và pipeline.
- Tách quyền đọc state và quyền ghi state khi backend hỗ trợ.
- Dùng mã hóa khi lưu và truyền.
- Bật versioning hoặc snapshot.
- Bật audit log và theo dõi truy cập.
- Bảo vệ file plan, state pull và backup.
- Không để credential trong backend configuration, command history hoặc log.
- Dùng danh tính workload hoặc credential ngắn hạn.
- Xác định thời hạn lưu backup và quy trình xóa an toàn.
- Kiểm thử khôi phục theo lịch.

State có thể chứa password, token, private key hoặc thuộc tính nhạy cảm dù biến hoặc output được đánh dấu sensitive. Quyền đọc state cần được xem như quyền truy cập dữ liệu nhạy cảm.

## 16. Ví dụ checklist cho một lần chuyển backend production

Trước khi bắt đầu:

- Xác nhận root configuration và workspace production.
- Xác nhận backend nguồn và backend đích.
- Kiểm tra quyền truy cập, mã hóa, versioning và locking ở backend đích.
- Tạm dừng mọi pipeline apply.
- Sao lưu state nguồn ở vị trí được bảo vệ.
- Ghi nhận số lượng và địa chỉ resource.

Trong lúc di chuyển:

- Chỉ thay đổi backend configuration cần thiết.
- Dùng terraform init -migrate-state.
- Đọc kỹ xác nhận migration và dừng nếu state đích đã có dữ liệu không rõ nguồn.
- Không chạy apply hoặc thao tác ghi khác trong lúc migration.

Sau khi di chuyển:

- Xác nhận backend, key và workspace đúng.
- So sánh terraform state list với bản ghi trước migration.
- Kiểm tra một số resource đại diện bằng terraform state show.
- Chạy terraform plan -refresh-only và review khác biệt.
- Chạy plan thông thường và kiểm tra mọi thao tác create/update/replace/destroy.
- Xác nhận locking và quyền truy cập.
- Mở lại pipeline với cấu hình backend mới.
- Giữ backup nguồn theo thời hạn đã định và ghi nhận kết quả.

## Các lỗi thường gặp

| Lỗi | Hệ quả | Cách phòng tránh |
|---|---|---|
| Dùng -reconfigure khi cần chuyển state | Backend mới có thể được khởi tạo mà không có state cũ | Dùng -migrate-state khi mục tiêu là migration |
| Không sao lưu trước khi chuyển | Khó phục hồi khi state đích sai hoặc migration dở dang | Tạo và bảo vệ backup trước thao tác |
| Không dừng pipeline apply | Nhiều state có thể được ghi trong lúc chuyển | Đóng băng thao tác ghi và điều phối rõ |
| Ghi vào backend key đã có state | Có thể ghi đè hoặc trộn lẫn phạm vi quản lý | Xác minh đích rỗng hoặc thuộc đúng root configuration |
| Chỉ kiểm tra lệnh init thành công | Không phát hiện sai workspace hoặc resource mapping | Kiểm tra backend, workspace, state list và plan |
| Chạy apply khi plan có nhiều destroy/replace | Có thể gây gián đoạn hoặc mất tài nguyên | Dừng và điều tra nguyên nhân trước |
| Chỉnh JSON state thủ công | Làm hỏng metadata và ánh xạ | Dùng lệnh state management được hỗ trợ |
| Force-unlock khi chưa kiểm tra | Cho phép ghi đồng thời | Xác định lock owner và trạng thái tiến trình trước |
| Chuyển backend cùng lúc refactor resource | Khó phân biệt lỗi lưu state và lỗi địa chỉ resource | Tách migration và refactor thành các bước |
| Không bảo vệ backup và state pull | Lộ dữ liệu nhạy cảm | Mã hóa, phân quyền và giới hạn thời gian lưu |

## Danh sách kiểm tra tính nhất quán sau migration

- [ ] Backend nguồn và đích được xác định chính xác.
- [ ] Đã dừng các pipeline và thao tác có thể ghi state.
- [ ] State nguồn đã được sao lưu và bảo vệ.
- [ ] Backend đích có quyền truy cập, mã hóa, versioning và locking phù hợp.
- [ ] Đã dùng quy trình migration được hỗ trợ cho backend.
- [ ] Không ghi đè state đích chưa rõ nguồn gốc.
- [ ] Workspace cần thiết có mặt và được chọn đúng.
- [ ] Danh sách địa chỉ resource khớp với phạm vi trước migration.
- [ ] Resource ID đại diện thuộc đúng account, project và region.
- [ ] Refresh-only plan đã được xem xét.
- [ ] Plan thông thường không có thao tác create/replace/destroy ngoài dự kiến.
- [ ] Không còn pipeline dùng backend hoặc plan cũ.
- [ ] Quyền đọc/ghi, audit và backup của backend mới đã được xác minh.
- [ ] Có kế hoạch phục hồi và thời hạn giữ backup nguồn.

Di chuyển state thành công khi công cụ tiếp tục nhận diện đúng những tài nguyên đã được quản lý, backend đích trở thành nơi lưu chính thức và các lần plan sau đó phản ánh đúng hạ tầng thực tế. Sao lưu, locking, kiểm tra workspace, đối chiếu resource mapping và review plan là các bước cần thiết để tránh biến một thay đổi nơi lưu trữ thành một lần triển khai ngoài ý muốn.

