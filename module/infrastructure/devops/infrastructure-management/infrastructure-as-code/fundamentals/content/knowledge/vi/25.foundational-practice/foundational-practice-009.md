# Mô phỏng lỗi giữa chừng và lập phương án chạy lại an toàn

Một lần triển khai Infrastructure as Code (IaC) có thể thất bại sau khi một số thao tác đã hoàn tất. Ví dụ, Terraform tạo được bucket nhưng không thể bật versioning vì quyền API bị từ chối; hoặc cloud đã tạo tài nguyên nhưng phản hồi bị mất trước khi provider cập nhật state. Khi đó, hạ tầng thực tế, Terraform state và cấu hình mong muốn có thể không còn đồng nhất.

Chạy lại ngay lệnh apply cũ hoặc xóa state để bắt đầu lại có thể làm tình hình phức tạp hơn: tạo trùng tài nguyên, thay thế nhầm resource, mất ánh xạ state hoặc ảnh hưởng môi trường khác. Cách phục hồi an toàn là dừng các lần chạy cạnh tranh, xác minh danh tính và phạm vi, đối chiếu log/state/API, sửa nguyên nhân gốc, tạo plan mới rồi mới tiếp tục.

Bài thực hành này mô phỏng lỗi có kiểm soát trong sandbox, phân tích những trạng thái có thể còn lại sau apply thất bại và xây dựng quy trình chạy lại có thể kiểm chứng. Trọng tâm là bảo toàn state, nhận diện thao tác đã hoàn tất, xử lý tài nguyên chưa được ghi vào state và chỉ retry khi điều kiện đã an toàn.

## 1. Mục tiêu thực hành

Sau bài học, người học có thể:

- Phân biệt lỗi xảy ra trước apply, trong apply và sau khi API đã thay đổi tài nguyên.
- Giải thích vì sao một lần apply thất bại vẫn có thể để lại tài nguyên đã tạo hoặc cập nhật.
- Kiểm tra backend, workspace, lock và danh tính trước khi phục hồi.
- Đối chiếu Terraform state với trạng thái thực tế qua API và audit log.
- Nhận diện tài nguyên tồn tại nhưng chưa được quản lý trong state.
- Sửa nguyên nhân gốc trước khi chạy lại.
- Tạo plan mới và xác minh chỉ còn các thao tác cần thiết.
- Dùng retry có giới hạn cho lỗi tạm thời và tránh lặp side effect không idempotent.
- Ghi lại bằng chứng để lần triển khai sau có thể truy vết.

## 2. Mô hình trạng thái khi apply bị gián đoạn

Một apply không phải lúc nào cũng là giao dịch nguyên tử có thể rollback toàn bộ. Terraform điều phối nhiều thao tác qua provider và API; một số thao tác có thể thành công trước khi thao tác khác thất bại.

Sau lỗi, cần phân biệt ít nhất bốn trạng thái:

| Trạng thái | Terraform state | Hạ tầng thực tế | Hành động tiếp theo |
|---|---|---|---|
| Tài nguyên chưa được tạo | Chưa có địa chỉ resource | Không có resource | Sửa nguyên nhân rồi tạo plan mới |
| Tài nguyên đã tạo và được ghi state | Có địa chỉ và ID | Resource tồn tại | Refresh/plan để xem phần còn thiếu |
| Tài nguyên đã tạo nhưng chưa ghi state | Không có địa chỉ tương ứng | Resource tồn tại | Xác minh ID rồi import vào đúng địa chỉ |
| Resource được cập nhật một phần | Có thể có state cũ hoặc mới | Một số thuộc tính đã đổi | Đọc lại API, refresh và đánh giá plan |

Terraform thường lưu state khi các thao tác hoàn tất để lần chạy sau có thể tiếp tục từ trạng thái đã biết. Tuy nhiên, lỗi tiến trình, mất kết nối hoặc lỗi ghi backend có thể khiến kết quả chưa được phản ánh đầy đủ. Không giả định state luôn phản ánh mọi thao tác đã thành công và cũng không giả định apply thất bại có nghĩa là không có thay đổi.

## 3. Các nguyên nhân thường gặp

Lỗi giữa chừng có thể đến từ nhiều lớp:

| Nhóm nguyên nhân | Ví dụ | Cách xử lý ban đầu |
|---|---|---|
| Quyền truy cập | AccessDenied khi gọi API cập nhật | Kiểm tra principal và policy; cấp đúng quyền cần thiết |
| Quota/capacity | Vượt quota vCPU hoặc thiếu capacity ở zone | Kiểm tra quota, giảm nhu cầu hoặc chọn phương án đã phê duyệt |
| Rate limit | API trả throttling | Giảm concurrency, retry có backoff và jitter |
| Mạng/timeout | Mất kết nối sau khi gửi request | Tra API/audit để xác định request đã được thực hiện chưa |
| Lỗi cấu hình | Giá trị không hợp lệ hoặc resource không hỗ trợ thuộc tính | Sửa cấu hình và validate/plan lại |
| Dependency/readiness | Resource phụ thuộc chưa sẵn sàng | Kiểm tra graph, readiness và điều kiện chờ |
| State/backend | Lock, lỗi ghi state hoặc backend không truy cập được | Kiểm tra backend và lock; bảo toàn state trước khi tiếp tục |
| Provider/API | Lỗi provider, API 5xx hoặc lỗi bất đồng bộ | Xác minh trạng thái thật, phiên bản provider và khả năng retry |

Không phải mọi lỗi đều có thể giải quyết bằng retry. AccessDenied, cấu hình sai hoặc quota đã cạn thường tiếp tục thất bại cho đến khi nguyên nhân được sửa.

## 4. Chuẩn bị sandbox cho mô phỏng

Thực hành chỉ được chạy trong account/project thử nghiệm riêng. Chuẩn bị:

- Một sandbox được phê duyệt và một region được phép.
- Một role dành riêng cho bài lab, không có quyền trên production.
- Một backend và state key riêng.
- Terraform CLI, provider version và lock file đã cố định.
- Một tài nguyên thử nghiệm có thể xóa và không chứa dữ liệu thật.
- Log pipeline hoặc terminal output và quyền xem audit event.

Trước khi bắt đầu, xác nhận danh tính:

~~~bash
aws sts get-caller-identity
terraform version
terraform workspace show
~~~

Đối chiếu account ID, role, region, backend và workspace với phạm vi sandbox. Dừng nếu bất kỳ giá trị nào không khớp. Không dựa vào tên workspace làm ranh giới bảo mật duy nhất.

## 5. Kịch bản lỗi có kiểm soát

Kịch bản minh họa sử dụng một S3 bucket và cấu hình versioning. Vai trò thử nghiệm được chuẩn bị trước để có thể tạo bucket nhưng tạm thời không có quyền gọi API bật versioning. Nhờ dependency rõ ràng, Terraform tạo bucket trước rồi gặp lỗi khi cấu hình versioning.

Đây là mô phỏng trong sandbox có policy thử nghiệm được quản trị viên chuẩn bị trước. Không tự ý sửa quyền của role dùng chung hoặc production để tạo lỗi.

Ví dụ cấu hình:

~~~hcl
variable "bucket_name" {
  description = "Tên bucket duy nhất dành cho sandbox"
  type        = string
}

resource "aws_s3_bucket" "lab" {
  bucket = var.bucket_name

  tags = {
    Environment = "sandbox"
    ManagedBy   = "terraform"
    Exercise    = "partial-apply-recovery"
  }
}

resource "aws_s3_bucket_versioning" "lab" {
  bucket = aws_s3_bucket.lab.id

  versioning_configuration {
    status = "Enabled"
  }

  depends_on = [aws_s3_bucket.lab]
}
~~~

Role ban đầu được cấp quyền tạo bucket, gắn tag và đọc trạng thái cần thiết, nhưng thiếu quyền cập nhật versioning. Tên bucket phải duy nhất trên phạm vi S3 và chưa được tài khoản khác sử dụng. Khi apply:

1. Terraform tạo bucket.
2. Provider ghi nhận kết quả tạo bucket vào state nếu thao tác và ghi state hoàn tất.
3. Terraform gọi API bật versioning.
4. API trả AccessDenied.
5. Apply kết thúc với lỗi; bucket có thể vẫn tồn tại.

Sau khi xác nhận lỗi, không chạy apply lặp lại ngay. Trước tiên cần kiểm tra state và bucket thực tế. Sau đó, người quản lý sandbox bổ sung quyền tối thiểu cho thao tác versioning theo quy trình được phê duyệt.

## 6. Ghi nhận bằng chứng ngay khi lỗi xảy ra

Khi apply thất bại:

- Giữ nguyên terminal output và log của pipeline.
- Ghi thời điểm, commit SHA, run ID, lệnh, exit code và danh tính.
- Ghi backend, workspace, account/project, region và resource address.
- Ghi thông báo lỗi đầy đủ nhưng loại bỏ token, secret và dữ liệu nhạy cảm.
- Lưu plan artifact nếu chính sách cho phép; đánh dấu plan cũ không còn dùng để apply.
- Tra audit event theo principal, thời gian và resource để biết API nào đã thành công hoặc thất bại.

Không xóa log hoặc workspace ngay sau lỗi. Các bằng chứng này giúp phân biệt request chưa được gửi, request bị từ chối và request đã thành công nhưng phản hồi bị mất.

## 7. Dừng các lần chạy cạnh tranh và kiểm tra state lock

Trước khi điều tra, bảo đảm không có pipeline hoặc người vận hành khác đang thao tác cùng state:

1. Tạm dừng job retry tự động nếu nó có thể chạy song song.
2. Kiểm tra pipeline run và tiến trình Terraform còn hoạt động.
3. Xác định backend và state key đang được sử dụng.
4. Kiểm tra lock owner, lock ID và thời điểm tạo nếu backend cung cấp.
5. Chỉ tiếp tục khi lần chạy trước đã kết thúc và state không còn bị tiến trình khác cập nhật.

Terraform backend có cơ chế khóa state tùy loại backend. Nếu tiến trình đã dừng nhưng lock còn sót, chỉ dùng thao tác force-unlock khi xác minh chắc chắn lock thuộc lần chạy đã kết thúc và không còn tiến trình nào giữ state.

Không xóa lock trực tiếp trong backend và không dùng tùy chọn tắt khóa chỉ để vượt qua lỗi. Làm vậy có thể cho phép hai tiến trình ghi state đồng thời.

## 8. Xác nhận lại phạm vi và danh tính

Trước mọi lệnh đọc hoặc ghi state, xác nhận lại:

- Account/subscription/project.
- Region và endpoint.
- Role/principal hiện tại.
- Backend và state key.
- Workspace.
- Commit và thư mục làm việc.

Ví dụ:

~~~bash
aws sts get-caller-identity
terraform workspace show
terraform state list
~~~

Nếu account hoặc backend không đúng, dừng ngay. Không chạy state pull, import, plan hoặc apply cho đến khi xác định đúng phạm vi. Ghi nhận các giá trị định danh trong báo cáo, nhưng không lưu credential.

## 9. Đối chiếu state với tài nguyên thực tế

Đọc state trước khi sửa:

~~~bash
terraform state list
terraform state show aws_s3_bucket.lab
~~~

Nếu bucket có trong state, kiểm tra ID và thuộc tính liên quan. Nếu địa chỉ resource chưa có trong state, chưa thể kết luận bucket không tồn tại; phải kiểm tra qua API:

~~~bash
aws s3api head-bucket --bucket "$BUCKET_NAME"
aws s3api get-bucket-versioning --bucket "$BUCKET_NAME"
~~~

Kết hợp audit event để xác định thao tác tạo bucket và cập nhật versioning đã xảy ra chưa. Không chỉ dựa vào output của Terraform hoặc thông báo lỗi cuối cùng.

Trước khi thực hiện thao tác phục hồi state, tạo bản sao lưu state theo chính sách và bảo vệ file vì state có thể chứa secret:

~~~bash
terraform state pull > state-before-recovery.json
~~~

Lưu file ở nơi mã hóa, giới hạn quyền truy cập và không commit vào Git. Nếu backend hỗ trợ versioning hoặc snapshot, ghi lại phiên bản state tương ứng để có thể đối chiếu.

## 10. Phân loại tình trạng sau khi đối chiếu

Sau khi đọc state và API, chọn đúng trường hợp:

### Trường hợp A: Resource tồn tại trong state và trên cloud

Đây là trường hợp bucket đã được tạo và Terraform đã ghi địa chỉ cùng ID. Sửa quyền thiếu, tạo plan mới để refresh trạng thái rồi xác nhận chỉ còn thao tác bật versioning.

### Trường hợp B: Resource tồn tại trên cloud nhưng không có trong state

Đây có thể là tình huống API đã tạo tài nguyên nhưng phản hồi hoặc thao tác ghi state bị gián đoạn. Xác minh chính xác resource ID, account, region và địa chỉ cấu hình. Nếu đúng resource, import vào địa chỉ Terraform tương ứng thay vì cố tạo lại.

Ví dụ:

~~~bash
terraform import aws_s3_bucket.lab "$BUCKET_NAME"
~~~

Import chỉ thêm ánh xạ resource vào state; nó không sửa cấu hình trên cloud. Sau import, chạy plan để kiểm tra cấu hình và thuộc tính thực tế. Không import một resource chỉ vì tên giống nhau; phải xác nhận ID và quyền sở hữu.

### Trường hợp C: Resource có trong state nhưng không còn trên cloud

Có thể tài nguyên đã bị xóa ngoài Terraform hoặc API đã hoàn tất thao tác xóa trước khi tiến trình lỗi. Chạy plan với refresh để xác định Terraform đề xuất tạo lại hay xử lý khác. Kiểm tra lý do resource biến mất trước khi apply.

### Trường hợp D: Resource tồn tại nhưng mới được cấu hình một phần

Một API có thể đã cập nhật một số thuộc tính trước khi thao tác khác thất bại. Đọc toàn bộ thuộc tính liên quan qua API, sau đó chạy plan mới. Không giả định resource chỉ có hai trạng thái hoàn toàn cũ hoặc hoàn toàn mới.

## 11. Sửa nguyên nhân gốc trước khi retry

Chỉ chạy lại sau khi nguyên nhân đã được xử lý và xác minh:

| Lỗi | Điều kiện cần đạt trước khi chạy lại |
|---|---|
| AccessDenied | Role có đúng action/resource cần thiết; xác minh principal và policy |
| QuotaExceeded | Quota được tăng hoặc cấu hình được điều chỉnh để nằm trong giới hạn |
| Throttling | Có backoff, giới hạn concurrency và khoảng nghỉ phù hợp |
| Timeout/connection reset | Tra API/audit để xác định request trước đã hoàn tất chưa |
| InvalidParameter | Sửa cấu hình và chạy validate/plan lại |
| Dependency not ready | Xác minh readiness và timeout có giới hạn |
| Backend/lock error | Backend hoạt động, lock được giải quyết an toàn và state được bảo toàn |
| Provider defect | Đánh giá phiên bản, changelog và phương án nâng cấp/khắc phục đã kiểm thử |

Không biến lỗi quyền hoặc cấu hình thành retry vô hạn. Không tăng quyền rộng hơn mức cần thiết chỉ để làm pipeline xanh.

## 12. Tạo plan mới sau lỗi

Không sử dụng saved plan cũ sau khi apply đã bắt đầu và thất bại. State, tài nguyên thực tế hoặc đầu vào có thể đã thay đổi. Tạo plan mới để provider refresh trạng thái và tính toán phần việc còn lại:

~~~bash
terraform plan -var-file="sandbox.tfvars" -out="recovery.tfplan"
terraform show recovery.tfplan
~~~

Đọc plan theo từng resource:

- Resource nào đã được tạo và không cần tạo lại?
- Thuộc tính nào vẫn cần cập nhật?
- Có thao tác replace hoặc delete không?
- Có resource nào ngoài phạm vi bị tác động?
- Plan có đúng backend, workspace, account và commit không?
- Plan có phản ánh đúng kết quả API sau lần chạy lỗi không?

Nếu plan đề xuất tạo lại bucket đã tồn tại, dừng và xác định vì sao resource chưa được ánh xạ trong state. Nếu plan muốn xóa hoặc thay thế tài nguyên không mong muốn, không apply.

Khi plan đã được review và xác nhận, apply saved plan mới:

~~~bash
terraform apply recovery.tfplan
~~~

Nếu state hoặc tài nguyên thay đổi sau khi tạo recovery plan, tạo lại plan và review lại. Không dùng một plan cũ chỉ vì nó đã được phê duyệt trước lần apply thất bại.

## 13. Retry có giới hạn cho lỗi tạm thời

Retry phù hợp với lỗi tạm thời như throttling, một số lỗi 5xx hoặc kết nối chập chờn sau khi đã xác minh trạng thái request. Cần áp dụng:

- Số lần retry tối đa.
- Exponential backoff để tăng khoảng nghỉ giữa các lần.
- Jitter để nhiều client không retry cùng thời điểm.
- Timeout tổng thể.
- Điều kiện dừng với lỗi không thể phục hồi.
- Log cho từng lần thử và kết quả.

Ví dụ pseudocode:

~~~text
attempt = 0
while attempt < max_attempts:
    result = call_api()
    if result.success:
        stop
    if result is not transient:
        fail_without_retry
    wait(backoff(attempt) + jitter())
    attempt = attempt + 1
fail_after_limit
~~~

Không retry mù quáng một thao tác tạo tài nguyên nếu chưa biết request trước đã thành công chưa. Với API hỗ trợ idempotency token, dùng một token ổn định cho cùng một thao tác logic. Nếu API không hỗ trợ, truy vấn trạng thái trước khi gửi lại.

## 14. Xử lý side effect không idempotent

Terraform quản lý tài nguyên theo trạng thái mong muốn, nhưng một số thao tác ngoài provider có thể tạo side effect không an toàn khi lặp:

- Gửi thông báo hoặc email.
- Tạo ticket hoặc bản ghi thanh toán.
- Chạy migration dữ liệu.
- Gọi script tạo user hoặc cấp quyền ở hệ thống ngoài.
- Thực hiện lệnh provisioner hoặc gọi API bên ngoài.

Nếu lần chạy lỗi sau khi side effect đã xảy ra, lần chạy tiếp theo có thể tạo bản ghi trùng hoặc thực hiện hành động hai lần.

Biện pháp:

- Ưu tiên resource/provider có khả năng đọc lại trạng thái thực tế.
- Dùng idempotency key hoặc operation ID duy nhất khi API hỗ trợ.
- Ghi checkpoint bền vững cho các bước có side effect.
- Trước khi lặp, truy vấn xem thao tác trước đã hoàn tất chưa.
- Tách migration hoặc tác vụ dữ liệu khỏi vòng đời resource khi phù hợp.
- Tránh provisioner nếu có giải pháp khai báo hoặc công cụ cấu hình chuyên dụng.

Nếu dùng creation-time provisioner và provisioner thất bại, Terraform có thể đánh dấu resource cần thay thế trong state/plan. Đọc plan và trạng thái thực tế trước khi chạy lại; không tự động dùng replace hoặc taint như phản xạ mặc định.

## 15. Khi nào nên giảm mức song song?

Terraform thực thi các resource độc lập song song theo dependency graph. Khi lỗi liên quan rate limit, race condition hoặc dịch vụ chưa sẵn sàng, có thể thử giảm mức song song trong sandbox:

~~~bash
terraform plan -parallelism=1 -out="serial-recovery.tfplan"
terraform show serial-recovery.tfplan
~~~

Sau khi review, áp dụng plan tương ứng nếu phù hợp. Giảm parallelism có thể giúp dễ quan sát thứ tự và giảm tải API, nhưng không sửa được dependency sai, quyền thiếu hoặc cấu hình không hợp lệ. Không mặc định dùng parallelism 1 cho mọi lần triển khai vì có thể làm tăng thời gian chạy mà không giải quyết nguyên nhân.

## 16. Xử lý state lock và lỗi backend

Nếu Terraform báo state đang bị khóa:

1. Kiểm tra job hoặc người vận hành nào đang dùng state.
2. Xác nhận tiến trình có còn hoạt động không.
3. Đọc thông tin lock owner, ID và thời điểm nếu backend cung cấp.
4. Chờ tiến trình hợp lệ hoàn tất.
5. Chỉ force-unlock khi chắc chắn lock đã mồ côi và không có thao tác đang chạy.
6. Sau khi mở khóa, đọc state và tạo plan mới.

Force-unlock không sửa nội dung state và không phục hồi thao tác cloud. Nó chỉ giải phóng lock. Nếu dùng sai lúc một apply khác vẫn đang chạy, hai tiến trình có thể ghi state cạnh tranh.

Nếu backend mất kết nối trong lúc ghi state, kiểm tra version hoặc object state mới nhất và đối chiếu tài nguyên qua API. Không ghi đè state từ file backup cũ chỉ để xóa lỗi. Phục hồi state từ backup là thao tác đặc biệt, cần xác định rõ thời điểm, tài nguyên và quy trình được phê duyệt.

## 17. Xác minh sau khi chạy lại

Sau recovery apply, cần xác minh nhiều lớp:

### Trạng thái Terraform

~~~bash
terraform state list
terraform state show aws_s3_bucket.lab
terraform state show aws_s3_bucket_versioning.lab
~~~

### Trạng thái cloud

~~~bash
aws s3api head-bucket --bucket "$BUCKET_NAME"
aws s3api get-bucket-versioning --bucket "$BUCKET_NAME"
~~~

### Tính hội tụ

~~~bash
terraform plan -detailed-exitcode
~~~

Kết quả mong đợi là resource tồn tại, versioning được bật, state có đủ địa chỉ và plan lần sau không đề xuất thay đổi ngoài dự kiến. Mã thoát 0 từ plan cho biết không có thay đổi theo trạng thái provider đọc được; nó không thay thế kiểm tra ứng dụng hoặc kiểm tra vận hành.

Đối chiếu thêm API audit log để xác nhận lần chạy phục hồi chỉ thực hiện các hành động dự kiến. Nếu có thao tác ngoài pipeline, điều tra trước khi kết thúc.

## 18. Mẫu quy trình chạy lại an toàn

~~~mermaid
flowchart TD
    A["Apply thất bại"] --> B["Dừng retry và pipeline cạnh tranh"]
    B --> C["Xác minh identity, backend, workspace và lock"]
    C --> D["Bảo toàn log và backup state"]
    D --> E["Đối chiếu state với API/audit"]
    E --> F{"Resource đã tồn tại?"}
    F -->|"Có, đã trong state"| G["Refresh và phân tích thuộc tính"]
    F -->|"Có, chưa trong state"| H["Xác minh ID rồi import"]
    F -->|"Chưa tồn tại"| I["Sửa nguyên nhân và plan lại"]
    G --> J["Sửa nguyên nhân gốc"]
    H --> J
    I --> J
    J --> K["Tạo recovery plan mới"]
    K --> L{"Plan đúng phạm vi?"}
    L -->|"Không"| M["Dừng và điều tra"]
    L -->|"Có"| N["Review và apply saved plan mới"]
    N --> O["API, state và convergence checks"]
    O --> P["Lưu bằng chứng và đóng sự cố"]
~~~

Trình tự này giúp tránh việc chạy lại trước khi biết trạng thái thật. Import chỉ dùng khi resource tồn tại nhưng chưa có ánh xạ state; nếu resource đã nằm trong state thì không import lần nữa.

## 19. Bài tập mô phỏng

Thực hiện trong sandbox có role và tài nguyên thử nghiệm được chuẩn bị:

1. Khởi tạo backend/state key riêng và xác minh account.
2. Dùng cấu hình bucket và versioning ở mục 5.
3. Tạo plan và xác nhận bucket cùng versioning nằm trong phạm vi.
4. Apply với role chưa có quyền cập nhật versioning để tạo lỗi có kiểm soát.
5. Lưu execution log, lỗi và thời gian.
6. Kiểm tra state xem bucket đã được ghi nhận chưa.
7. Kiểm tra API xem bucket đã tồn tại và versioning đang ở trạng thái nào.
8. Đối chiếu audit event để xác định API create thành công và API versioning bị từ chối.
9. Khôi phục quyền tối thiểu cho role sandbox theo quy trình quản trị.
10. Tạo recovery plan mới và xác nhận plan không tạo lại bucket.
11. Apply recovery plan.
12. Kiểm tra state, API versioning và chạy plan lần hai.
13. Tạo destroy plan, review phạm vi và thu hồi tài nguyên lab.
14. Xác minh bucket đã được xóa và lưu báo cáo.

Nếu không có môi trường để thay đổi quyền, có thể mô phỏng lỗi bằng mock provider hoặc test harness có kiểm soát. Không tạo lỗi bằng cách thu hồi quyền trên role dùng chung.

## 20. Tiêu chí đánh giá kết quả

| Tiêu chí | Đạt khi |
|---|---|
| Phạm vi | Account, region, backend và workspace được xác minh |
| Bằng chứng | Có log, thời gian, run ID, actor và lỗi |
| State | Biết resource nào đã được ghi nhận và backup được bảo vệ |
| Hạ tầng thực tế | Đã kiểm tra qua API, không suy luận từ thông báo apply |
| Nguyên nhân | Đã phân loại lỗi tạm thời hay lỗi cấu hình/quyền/quota |
| Recovery plan | Được tạo mới sau khi trạng thái và đầu vào đã rõ |
| An toàn | Không tạo trùng, xóa nhầm hoặc bypass lock |
| Xác minh | API, state và plan lần hai nhất quán |
| Cleanup | Chỉ thu hồi tài nguyên sandbox và xác nhận đã xóa |
| Truy vết | Lưu được commit, actor, plan, apply và kết quả recovery |

## 21. Những thao tác cần tránh

- Chạy lại apply liên tục mà chưa kiểm tra API và state.
- Dùng saved plan cũ sau một lần apply đã thất bại.
- Xóa state hoặc dùng state rm để làm biến mất resource khó quản lý.
- Import resource khi chưa xác minh đúng ID và quyền sở hữu.
- Force-unlock khi chưa xác nhận tiến trình cũ đã dừng.
- Tắt state locking để vượt qua lỗi.
- Dùng quyền quản trị rộng thay cho việc xác định action còn thiếu.
- Retry vô hạn với AccessDenied, invalid configuration hoặc quota exceeded.
- Lặp lại side effect không idempotent mà không kiểm tra kết quả lần trước.
- Xóa tài nguyên hoặc state backup trước khi có bằng chứng phục hồi.

## 22. Nguyên tắc phục hồi an toàn

- Coi apply thất bại là một trạng thái có thể đã tạo ra thay đổi một phần.
- Dừng các lần chạy cạnh tranh và bảo toàn bằng chứng.
- Xác minh đúng danh tính, backend, workspace và state lock.
- Đối chiếu state với API và audit log trước khi thao tác phục hồi.
- Backup state và bảo vệ nó như dữ liệu nhạy cảm.
- Phân biệt resource đã có trong state, tồn tại ngoài state, đã mất hoặc cập nhật một phần.
- Sửa nguyên nhân gốc trước khi retry.
- Tạo plan mới sau lỗi; chỉ apply khi plan được review và đúng phạm vi.
- Dùng retry có giới hạn cho lỗi tạm thời và kiểm soát side effect không idempotent.
- Xác minh API, state, hội tụ và cleanup sau recovery.

Mô phỏng lỗi giữa chừng giúp người vận hành hiểu rằng một lần apply thất bại không đồng nghĩa hệ thống quay về trạng thái ban đầu. Khi biết cách bảo toàn state, kiểm tra tài nguyên thật và tạo recovery plan mới, nhóm có thể tiếp tục triển khai có kiểm soát mà không tạo trùng hoặc làm mất dấu những thay đổi đã xảy ra.
