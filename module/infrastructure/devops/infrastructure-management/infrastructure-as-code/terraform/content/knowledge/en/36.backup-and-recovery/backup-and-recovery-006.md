# Xử lý khóa còn sót sau khi tiến trình dừng bất thường

**Chương: Sao lưu và khôi phục**

Trong module **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM**, người học thực hành quản lý hạ tầng bằng Terraform và HCL, từ provider, resource, module đến quy trình plan/apply và đồ thị phụ thuộc. Khi nhiều người hoặc pipeline cùng làm việc trên một Terraform state, backend có thể sử dụng state locking để ngăn các thao tác ghi đồng thời. Cơ chế khóa giúp tránh hai tiến trình cùng cập nhật một state snapshot và làm mất dấu thay đổi của nhau.

Một tiến trình Terraform có thể dừng bất thường do runner bị terminate, máy mất điện, process bị kill, kết nối mạng gián đoạn hoặc job CI/CD bị hủy. Nếu backend không giải phóng khóa sau khi tiến trình kết thúc, lần chạy tiếp theo có thể nhận lỗi không lấy được state lock. Đây là tình huống thường được gọi là stale lock hoặc khóa còn sót.

Không phải mọi lock error đều là stale lock. Một tiến trình khác có thể vẫn đang chạy plan/apply, một run từ xa đang chờ hoặc thực thi, hay một workspace đang được khóa có chủ ý. Force-unlock khi một thao tác còn hoạt động có thể làm hỏng tính nhất quán của state. Bài học này trình bày cách phân biệt active lock và stale lock, xác minh backend và owner, giải phóng khóa đúng cách, kiểm tra state sau một apply bị ngắt và thiết kế CI/CD để giảm khả năng tái diễn.

## 1. State locking giải quyết vấn đề gì?

Terraform state ánh xạ các resource address trong cấu hình với đối tượng hạ tầng thực tế. Khi một thao tác cần cập nhật state, Terraform phải tránh việc nhiều tiến trình cùng đọc một phiên bản rồi ghi đè kết quả của nhau.

Ví dụ hai pipeline cùng làm việc trên một state:

1. Pipeline A đọc state serial 18.
2. Pipeline B cũng đọc state serial 18.
3. A tạo resource mới và ghi state serial 19.
4. B thay đổi một resource khác nhưng ghi từ bản state serial 18.
5. Nếu backend không bảo vệ cập nhật đồng thời, thay đổi của A có thể bị mất khỏi state mới nhất.

State locking yêu cầu một tiến trình lấy khóa trước khi thực hiện thao tác cần bảo vệ. Khi khóa đã được giữ, tiến trình khác thường phải chờ hoặc thất bại cho đến khi khóa được giải phóng.

Khóa bảo vệ state backend trong phạm vi mà backend hỗ trợ. Nó không khóa mọi API của cloud, không ngăn người quản trị sửa resource trực tiếp và không làm cho một lần apply trở thành giao dịch nguyên tử trên toàn bộ hạ tầng.

## 2. Phân biệt state lock với các loại khóa khác

Từ “lock” có thể chỉ nhiều cơ chế khác nhau. Cần xác định đúng loại trước khi xử lý.

| Loại khóa | Phạm vi | Ví dụ |
|---|---|---|
| Terraform state lock | Ngăn nhiều Terraform operation ghi cùng state đồng thời | S3 lock file, backend locking |
| Workspace lock | Ngăn hoặc hạn chế run trên workspace theo chính sách nền tảng | Khóa workspace trong HCP Terraform/Enterprise |
| Cloud resource lock | Bảo vệ một resource khỏi thao tác xóa hoặc thay đổi | Azure resource lock, deletion protection |
| Provider/API operation lock | Dịch vụ đích đang thực hiện một thao tác | Cloud API trả về operation in progress |
| Distributed application lock | Điều phối tiến trình của ứng dụng | Database advisory lock, lease của ứng dụng |

Force-unlock của Terraform chỉ xử lý Terraform state lock theo backend và ngữ cảnh hiện tại. Nó không gỡ Azure resource lock, không kết thúc cloud operation và không thay thế việc mở khóa workspace trên nền tảng cộng tác.

Nếu thông báo lỗi đến từ cloud provider hoặc dịch vụ đích, hãy xử lý theo cơ chế của dịch vụ đó. Không dùng Terraform force-unlock để giải quyết một loại lock khác.

## 3. Active lock và stale lock khác nhau thế nào?

**Active lock** đang được giữ bởi một tiến trình hoặc run có khả năng tiếp tục đọc/ghi state. Ví dụ:

- Một developer đang chạy terraform apply.
- Một CI job vẫn hoạt động ở runner khác.
- Một remote run đang thực thi trên HCP Terraform hoặc Terraform Enterprise.
- Một thao tác đang chờ provider API hoàn tất.

**Stale lock** là khóa còn tồn tại trong backend nhưng tiến trình sở hữu khóa đã dừng và sẽ không còn tiếp tục thao tác. Ví dụ:

- Runner bị terminate khi apply đang chạy.
- Máy bị mất điện sau khi lấy khóa.
- Process bị kill mà không chạy được bước cleanup.
- Mạng đứt đúng lúc client mất kết nối trước khi backend giải phóng khóa.

Một khóa tồn tại lâu không tự động chứng minh đó là stale. Apply có thể mất nhiều thời gian do provider API, resource replacement hoặc dịch vụ cloud chậm. Phải xác minh owner và trạng thái run trước khi giải phóng.

## 4. Vì sao khóa có thể còn sót?

Các nguyên nhân thường gặp:

- CI runner bị hủy hoặc máy ảo runner bị thu hồi.
- Terraform process bị kill cưỡng bức.
- Máy phát sinh lỗi hệ điều hành hoặc khởi động lại.
- Mạng giữa Terraform CLI và backend bị gián đoạn.
- Job timeout trong khi provider vẫn đang xử lý resource.
- Container bị xóa trước khi tiến trình kết thúc bình thường.
- Một wrapper script hoặc orchestration tool thoát mà không xử lý child process.
- Backend hoặc dịch vụ lưu trữ gặp lỗi tạm thời.

Trong nhiều backend, khóa được lưu dưới dạng metadata hoặc object riêng. Nếu client không thực hiện được bước unlock khi kết thúc, metadata đó có thể tồn tại cho đến khi được giải phóng bằng cơ chế được backend hỗ trợ.

Khóa còn sót không nhất thiết có nghĩa state bị hỏng. Nó chỉ cho biết backend hiện không cho phép thao tác tiếp theo lấy khóa. Tình trạng state cần được kiểm tra riêng, đặc biệt nếu tiến trình dừng giữa một lần apply.

## 5. Dấu hiệu nhận biết lock error

Terraform thường trả thông báo tương tự:

~~~text
Error acquiring the state lock

Error message: state is already locked
Lock Info:
  ID:        <lock-id>
  Path:      <state-path>
  Operation: OperationTypeApply
  Who:       runner@example
  Version:   <terraform-version>
  Created:   <timestamp>
~~~

Các trường quan trọng:

| Trường | Ý nghĩa |
|---|---|
| ID | Định danh khóa cần dùng nếu phải force-unlock |
| Path | State path hoặc workspace/state identity |
| Operation | Loại thao tác đã lấy khóa |
| Who | Chủ thể hoặc máy/runner đã lấy khóa |
| Version | Terraform version được ghi trong lock metadata |
| Created | Thời điểm backend ghi nhận khóa |

Định dạng thông báo có thể khác theo backend. Hãy lưu lock ID chính xác từ lỗi hoặc công cụ backend; không tự tạo ID dựa trên tên workspace hay timestamp.

## 6. Nguyên tắc an toàn trước khi xử lý

Trước khi can thiệp:

1. Dừng khởi chạy thêm các plan/apply cho cùng state.
2. Xác nhận đúng module root, backend, workspace và state path.
3. Xác định tiến trình hoặc run đã lấy khóa.
4. Kiểm tra CI job, remote run và process trên runner.
5. Phân biệt lock đang hoạt động với lock còn sót.
6. Bảo toàn state version hoặc backup theo cơ chế backend.
7. Chỉ dùng thao tác unlock sau khi xác nhận không còn writer hoạt động.
8. Sau khi unlock, chạy plan để đối chiếu state với hạ tầng trước khi apply tiếp.

Không xóa file state, sửa JSON state bằng tay hoặc xóa lock object trong storage chỉ để làm mất thông báo lỗi. Các thao tác đó có thể phá hủy bằng chứng và làm mất cơ chế bảo vệ đồng thời.

## 7. Quy trình xác minh khóa đang hoạt động

Hãy dùng lock metadata để tìm owner:

- Tên user hoặc service identity.
- Hostname/runner ID.
- CI job ID hoặc pipeline URL nếu có.
- Workspace và state path.
- Operation type.
- Thời điểm bắt đầu.
- Terraform version.

Sau đó kiểm tra:

| Nơi kiểm tra | Câu hỏi |
|---|---|
| CI/CD platform | Job có còn queued, running, cancelling hoặc retry không? |
| Runner/agent | Terraform process hoặc child process còn tồn tại không? |
| HCP Terraform/Enterprise | Workspace có run đang planning/applying không? |
| Developer workstation | Người sở hữu lock có đang chạy lệnh không? |
| Backend | Lock metadata có còn và có khớp với state path không? |
| Cloud provider | API operation có đang tiếp tục xử lý resource không? |

Nếu owner không rõ, hãy hỏi người vận hành workspace hoặc platform team. Đừng xem thời gian lock đã tồn tại là bằng chứng duy nhất.

## 8. Khi lock vẫn active

Nếu tiến trình còn hoạt động:

- Không force-unlock.
- Không khởi chạy một apply khác trên cùng state.
- Theo dõi tiến trình và log.
- Chờ provider operation hoàn tất nếu đang chạy bình thường.
- Nếu cần dừng, dùng cơ chế cancel/interrupt có kiểm soát.
- Chờ tiến trình kết thúc và backend tự giải phóng lock.

Nếu job CI bị treo, trước hết xác định Terraform process có đang thực hiện API call hay không. Hủy job có thể làm client ngừng chạy nhưng không đảm bảo mọi cloud operation đã dừng tức thì.

Nếu có remote run, dùng cơ chế điều phối của nền tảng để cancel hoặc xử lý run. Không dùng thao tác xóa lock object bên dưới để vượt qua run đang hoạt động.

## 9. Khi nào được coi là stale lock?

Chỉ coi lock là stale khi có đủ bằng chứng:

- Process sở hữu lock đã kết thúc.
- CI job hoặc remote run không còn thực thi.
- Không còn retry/parallel job sẽ tiếp tục ghi cùng state.
- Backend vẫn báo lock tồn tại.
- Workspace và state path đã được xác minh.
- Người vận hành chịu trách nhiệm đã đồng ý với thao tác recovery.

Nếu chưa xác định được một trong các điều kiện này, tiếp tục điều tra hoặc chờ. Khi không thể xác minh owner, hãy escalated cho platform/backend administrator thay vì tự xóa khóa.

## 10. Dùng lock timeout để chờ khóa

Terraform hỗ trợ tùy chọn lock timeout cho các lệnh có tham số tương ứng. Ví dụ:

~~~bash
terraform plan -lock-timeout=5m
terraform apply -lock-timeout=5m
~~~

Lock timeout yêu cầu Terraform chờ trong khoảng thời gian đã chỉ định để lấy được khóa. Nó hữu ích khi một operation khác đang chạy hợp lệ và dự kiến sớm hoàn tất.

Lock timeout không:

- Xóa khóa cũ.
- Tự xác định khóa có stale hay không.
- Kết thúc tiến trình đang giữ khóa.
- Sửa state bị hỏng.
- Bảo đảm thao tác sẽ thành công sau khi hết thời gian chờ.

Nếu hết timeout, hãy quay lại bước xác minh owner. Không tăng timeout vô hạn để che một lock bị kẹt hoặc để pipeline tự chờ mà không có cảnh báo.

## 11. Không dùng lock=false để vượt qua khóa

Terraform có tùy chọn -lock=false để tắt việc lấy state lock trong những lệnh hỗ trợ tùy chọn này.

~~~bash
terraform plan -lock=false
~~~

Trong môi trường state dùng chung, đây không phải cách xử lý stale lock. Tắt locking cho phép tiến trình tiếp tục mà không có bảo vệ đồng thời. Nếu một writer khác vẫn hoạt động, hai tiến trình có thể đọc/ghi state cạnh tranh và làm mất thay đổi.

Chỉ sử dụng tùy chọn này trong tình huống cô lập, có hiểu biết rõ về backend và không có writer khác; không đưa nó thành workaround mặc định trong CI/CD.

## 12. Force-unlock khi đã xác nhận khóa còn sót

Khi xác minh được lock thực sự stale, Terraform cung cấp lệnh force-unlock:

~~~bash
terraform force-unlock <LOCK_ID>
~~~

Lệnh yêu cầu lock ID chính xác. Terraform thường hỏi xác nhận trước khi giải phóng khóa. Tùy chọn -force bỏ qua bước xác nhận tương tác; chỉ dùng trong automation đã có bước xác minh và approval độc lập.

Force-unlock:

- Giải phóng Terraform state lock được chỉ định trong ngữ cảnh backend hiện tại.
- Không sửa resource trên cloud.
- Không rollback một lần apply đã chạy dở.
- Không phục hồi state version cũ.
- Không bảo đảm hạ tầng và state đang đồng bộ.

Sau force-unlock, thao tác tiếp theo có thể lấy khóa và tiếp tục làm việc. Vì vậy, phải chắc chắn writer cũ đã dừng hoàn toàn trước khi thực hiện.

## 13. Ví dụ xử lý lock error có kiểm soát

Giả sử pipeline apply dừng bất thường và lần chạy tiếp theo nhận lock ID là một giá trị được hiển thị trong thông báo lỗi.

Quy trình:

1. Dừng pipeline retry tự động cho workspace đó.
2. Xác định CI job ID từ metadata Who hoặc log.
3. Kiểm tra job đã kết thúc và runner không còn Terraform process.
4. Kiểm tra remote run/backend không còn operation đang chạy.
5. Xác nhận lock path đúng state của môi trường dự kiến.
6. Lưu state version hiện tại hoặc backup theo backend.
7. Nhờ người có thẩm quyền review quyết định unlock nếu quy trình yêu cầu.
8. Chạy force-unlock với lock ID từ thông báo lỗi.
9. Chạy terraform plan và review toàn bộ diff.
10. Chỉ apply khi đã xác minh trạng thái resource và state.

Ví dụ lệnh:

~~~bash
terraform force-unlock "LOCK-ID-FROM-ERROR"
~~~

Chuỗi LOCK-ID-FROM-ERROR là placeholder. Không sao chép nguyên văn vào môi trường thật; thay bằng ID thực của lock đã được xác minh.

## 14. S3 backend và lock file

Với Terraform S3 backend, state được lưu trong object storage. Các phiên bản Terraform hỗ trợ cơ chế native S3 lock file có thể cấu hình use_lockfile để lưu metadata khóa riêng cho state.

Ví dụ:

~~~hcl
terraform {
  backend "s3" {
    bucket       = "company-terraform-state"
    key          = "production/network/terraform.tfstate"
    region       = "ap-southeast-1"
    encrypt      = true
    use_lockfile = true
  }
}
~~~

Ví dụ chỉ minh họa cấu hình; bucket, key, region, IAM permissions và Terraform CLI version phải phù hợp với môi trường thực tế. Hãy xác nhận phiên bản Terraform hỗ trợ tùy chọn backend đang dùng.

Với backend S3, cần kiểm tra:

- Object state đúng bucket/key.
- Lock file tương ứng với state key.
- IAM permissions cần cho đọc/ghi state và tạo/xóa lock object.
- Versioning và encryption của bucket.
- Lifecycle rule không xóa state/lock object ngoài ý muốn.
- CloudTrail hoặc audit log nếu cần truy vết.

Không xóa thủ công lock object trong S3 khi chưa xác minh owner và chưa dùng quy trình backend được hỗ trợ. Xóa nhầm lock object khi tiến trình cũ còn chạy có thể cho phép writer thứ hai bắt đầu.

## 15. DynamoDB locking trong cấu hình S3 cũ

Một số hệ thống S3 backend hiện hữu dùng DynamoDB table để phối hợp state locking. Cần hiểu rõ backend đang dùng cơ chế nào trước khi thay đổi cấu hình.

Khi điều tra:

- Xác định state key và lock item tương ứng.
- Kiểm tra lock metadata và owner.
- Kiểm tra CloudTrail/CloudWatch hoặc audit của DynamoDB nếu có.
- Không xóa item chỉ dựa trên thời gian tạo.
- Dùng quy trình Terraform/backend hỗ trợ để giải phóng lock.

Không thay đổi từ DynamoDB locking sang lock file trong lúc đang có run. Hãy lên kế hoạch migration riêng, pin Terraform version, kiểm tra quyền S3 và kiểm thử ở workspace không quan trọng trước.

## 16. Backend không hỗ trợ locking

Không phải backend nào cũng hỗ trợ state locking. Nếu backend không có locking, Terraform không thể cung cấp cùng mức bảo vệ chống concurrent writers.

Trong trường hợp đó, cần:

- Dùng một state writer duy nhất.
- Thiết lập concurrency group hoặc mutex trong CI/CD.
- Không cho phép nhiều developer apply đồng thời.
- Tách state theo ownership và vòng đời.
- Dùng backend có locking nếu workload cần phối hợp nhiều writer.
- Kiểm tra state versioning và backup.

External mutex trong pipeline chỉ bảo vệ những tiến trình tuân theo pipeline đó. Nó không ngăn một người chạy Terraform local trực tiếp nếu quyền truy cập backend vẫn cho phép.

## 17. HCP Terraform và Terraform Enterprise

Với HCP Terraform hoặc Terraform Enterprise, cần phân biệt:

- State lock trong lúc một run đang thực hiện.
- Run queue của workspace.
- Workspace lock do người vận hành đặt để ngăn run mới.

Một run đang planning/applying có thể giữ quyền thao tác với state. Hãy kiểm tra run status, run ID, actor và workspace trong giao diện/API của nền tảng.

Nếu run còn active, dùng cơ chế cancel phù hợp và chờ nền tảng hoàn tất việc giải phóng lock. Nếu workspace bị khóa có chủ ý, người có quyền cần unlock workspace theo quy trình quản trị. Không cố xóa state lock file hoặc thay đổi backend storage bên dưới một HCP Terraform/Terraform Enterprise workspace.

Nếu run đã kết thúc nhưng workspace vẫn không cho phép operation, xác định đó là workspace lock, run state hay backend issue trước khi xử lý. Quy trình cụ thể phụ thuộc phiên bản và cấu hình nền tảng.

## 18. Local backend và lock file cục bộ

Local backend cũng có cơ chế bảo vệ state trong phạm vi máy và filesystem. Nếu process dừng bất thường, người vận hành có thể thấy file metadata liên quan đến lock hoặc thông báo state đang được khóa.

Trước khi can thiệp:

- Kiểm tra không còn Terraform process trong terminal khác.
- Kiểm tra IDE task, terminal session và script wrapper.
- Xác nhận working directory và workspace đúng.
- Kiểm tra file lock thuộc state nào.
- Sao lưu state theo cách an toàn trước thao tác recovery nếu cần.

Không xóa lock file chỉ vì file còn tồn tại. Nếu backend/CLI cung cấp lệnh force-unlock phù hợp, ưu tiên cơ chế đó thay cho sửa file trực tiếp.

## 19. State lock không phải backup

Lock chỉ điều phối quyền thao tác. Nó không lưu bản sao phục hồi và không đảm bảo state luôn đúng sau khi process bị dừng.

Phân biệt:

| Cơ chế | Mục đích |
|---|---|
| State locking | Ngăn concurrent state operations |
| State versioning | Giữ các phiên bản state theo backend |
| State backup | Lưu bản sao có thể dùng cho recovery |
| Plan artifact | Lưu kế hoạch thay đổi đã tạo |
| Resource backup/snapshot | Bảo vệ dữ liệu thực tế của workload |

Một state version tốt không thay thế snapshot database. Một snapshot database cũng không phục hồi Terraform state. Cần bảo vệ cả hai lớp theo mục tiêu RPO/RTO.

## 20. Rủi ro khi apply bị ngắt giữa chừng

Terraform apply có thể thực hiện nhiều thao tác provider API theo dependency graph. Nếu process dừng giữa chừng:

- Một số resource có thể đã được tạo hoặc cập nhật.
- Một số thao tác khác có thể chưa bắt đầu.
- Cloud API có thể vẫn đang xử lý request đã nhận.
- State có thể đã được ghi một phần theo tiến trình cập nhật.
- State có thể chưa phản ánh đầy đủ một thay đổi đã xảy ra ngoài cloud.
- Một resource có thể tồn tại nhưng chưa được ghi vào state.

Không giả định apply bị ngắt đồng nghĩa toàn bộ thay đổi đã rollback. Cũng không giả định state bị hỏng chỉ vì lock còn tồn tại.

Sau khi xử lý lock, cần đối chiếu state với hạ tầng thực tế bằng plan và data sources phù hợp. Nếu resource tồn tại nhưng chưa được quản lý, cân nhắc import theo quy trình. Nếu state chứa mapping sai, cần state recovery có backup và review.

## 21. Backup state trước recovery

Trước khi thực hiện thao tác recovery có thể ảnh hưởng state:

1. Xác định đúng backend, workspace và state key.
2. Kiểm tra backend versioning hoặc state history.
3. Lưu bản sao state hiện tại bằng cơ chế được hỗ trợ.
4. Bảo vệ file backup vì state có thể chứa secret.
5. Ghi nhận serial, lineage và thời điểm snapshot nếu có.
6. Không sửa trực tiếp JSON state khi chưa có quy trình chuyên biệt.

Ví dụ lấy state qua CLI:

~~~bash
terraform state pull > state-before-recovery.json
~~~

Lệnh này xuất state ra file. Chỉ dùng trong môi trường bảo mật, hạn chế quyền file và xóa/lưu trữ theo chính sách. Không đính kèm state vào ticket hoặc log công khai.

Nếu backend có state version history, ghi nhận version hiện tại trước khi unlock hoặc tiếp tục apply. Không restore version cũ chỉ vì lock error; restore state là quyết định khác, chỉ dùng khi có bằng chứng state snapshot cần phục hồi.

## 22. Quy trình recovery sau force-unlock

Sau khi đã giải phóng stale lock:

1. Xác minh Terraform có thể lấy lock mới.
2. Chạy plan trong đúng workspace/backend.
3. Đọc toàn bộ create/update/replace/destroy.
4. Đối chiếu resource đáng chú ý với cloud console/API.
5. Kiểm tra resource đã được tạo trước khi process dừng.
6. Kiểm tra resource bị replace hoặc thao tác provider chưa hoàn tất.
7. Xác định resource nào cần import, reconcile hoặc retry.
8. Chỉ apply sau khi plan phản ánh đúng trạng thái mong muốn.
9. Theo dõi log và xác nhận state mới đã được lưu.
10. Đóng incident và lưu lock metadata, run ID cùng recovery evidence.

Không chạy apply ngay sau force-unlock mà không review plan. Một lần apply mới có thể tiếp tục tạo hoặc thay thế resource dựa trên state đã tồn tại; cần hiểu diff trước.

## 23. Phân biệt force-unlock với state recovery

Hai thao tác có mục tiêu khác nhau:

- Force-unlock giải phóng quyền khóa để operation tiếp theo có thể tiếp tục.
- State recovery khôi phục hoặc điều chỉnh state snapshot khi có bằng chứng state bị thiếu, sai hoặc hỏng.

Không dùng state push, state rm, state mv hoặc import để xử lý một lock đơn thuần. Các lệnh này thay đổi state mapping và có thể tạo rủi ro lớn hơn lock ban đầu.

Nếu Terraform báo state lineage/serial conflict hoặc backend state không hợp lệ, hãy dừng và chuyển sang quy trình state recovery có backup, xác định nguồn authoritative và review độc lập. Không kết hợp force-unlock với restore state trong một bước không kiểm soát.

## 24. Những việc không nên làm

| Hành động | Vì sao nguy hiểm | Cách làm phù hợp |
|---|---|---|
| Force-unlock khi chưa tìm owner | Có thể mở khóa khi writer cũ còn chạy | Kiểm tra CI, process và remote run |
| Xóa lock object trực tiếp | Bỏ qua kiểm soát backend và metadata | Dùng backend/CLI supported unlock |
| Xóa file state | Mất mapping giữa resource và state | Backup và recovery có quy trình |
| Chạy apply với lock=false | Có thể tạo concurrent writers | Chờ hoặc xử lý stale lock đúng cách |
| Xóa DynamoDB lock item theo timestamp | Không chứng minh owner đã dừng | Xác minh lock metadata và run |
| Restore state cũ ngay sau lock error | Có thể làm state lùi so với hạ tầng | Plan và reconcile trước |
| Retry apply vô hạn | Tạo tải và che giấu incident | Dừng retry, điều tra lock owner |
| Thay backend trong lúc run | Làm mất ngữ cảnh state/locking | Lập kế hoạch migration riêng |
| Xóa workspace lock nhầm state lock | Không giải quyết đúng loại khóa | Phân biệt run lock và workspace lock |

## 25. Phòng ngừa khóa còn sót trong CI/CD

Pipeline nên:

- Dùng concurrency group theo backend state key hoặc workspace.
- Chỉ cho một apply writer hoạt động trên cùng state.
- Có timeout hợp lý nhưng không kill process giữa thao tác mà không xử lý.
- Khi cancel, chờ runner và child processes kết thúc.
- Gửi thông báo nếu job kết thúc bất thường sau khi bắt đầu apply.
- Không tự động retry apply khi lock error chưa được phân loại.
- Lưu run ID, workspace, state key và actor trong log.
- Dùng backend có locking khi cần nhiều người/pipeline phối hợp.
- Bảo vệ backend credentials và state artifacts.
- Có runbook stale lock và người chịu trách nhiệm escalation.

Concurrency group phải dùng cùng một định danh cho mọi pipeline quản lý cùng state. Nếu hai repository cùng ghi một state nhưng dùng hai concurrency key khác nhau, khóa pipeline không ngăn được cạnh tranh giữa chúng.

## 26. Thiết kế timeout và cancellation

Timeout cần cân bằng giữa thời gian provider API thực tế và khả năng phát hiện job treo.

Nên xác định:

- Thời gian chờ lấy state lock.
- Timeout của CI job.
- Timeout của provider/resource operation.
- Thời gian grace period khi cancel.
- Quy trình kiểm tra process sau khi runner báo canceled.
- Cách báo động khi lock còn tồn tại sau khi job đã kết thúc.

Không đặt job timeout ngắn hơn thời gian operation hợp lệ mà không có xử lý cancellation. Một pipeline bị kill quá sớm có thể làm tăng số lần stale lock.

## 27. Quan sát và cảnh báo lock

Các tín hiệu nên theo dõi:

- Lock age vượt ngưỡng vận hành.
- Run có trạng thái planning/applying quá lâu.
- CI job kết thúc bất thường sau khi lấy lock.
- Nhiều lần lock acquisition failure liên tiếp.
- Lock owner không còn tồn tại trong runner inventory.
- Backend permission error khi unlock.
- State version không thay đổi sau một apply được báo thành công.

Lock age chỉ là tín hiệu điều tra, không phải điều kiện tự động force-unlock. Alert nên kèm workspace, state path, lock ID, owner, operation và run URL nếu có.

## 28. Runbook xử lý stale lock

~~~text
Khi nhận state lock error:
  1. Dừng retry và khóa thêm pipeline cùng state.
  2. Xác minh workspace, backend và state path.
  3. Thu thập lock ID và lock metadata.
  4. Tìm CI job, remote run hoặc process sở hữu lock.
  5. Nếu process còn hoạt động:
       chờ hoặc cancel có kiểm soát; không force-unlock.
  6. Nếu process đã dừng và lock vẫn tồn tại:
       lưu state version/backup;
       review quyền và xác nhận stale lock;
       force-unlock bằng đúng lock ID qua cơ chế được hỗ trợ.
  7. Chạy plan và đối chiếu hạ tầng.
  8. Reconcile resource/state nếu apply bị ngắt.
  9. Apply chỉ sau khi plan được review.
 10. Ghi incident, nguyên nhân và biện pháp phòng ngừa.
~~~

Runbook này là trình tự vận hành tổng quát. Backend hoặc nền tảng cụ thể có thể yêu cầu thao tác khác; luôn dùng quy trình tương ứng với loại lock đã xác định.

## 29. Ví dụ quyết định theo tình huống

| Tình huống | Nhận định ban đầu | Hành động |
|---|---|---|
| Lock mới tạo, CI job đang running | Có khả năng active | Theo dõi job; không unlock |
| Lock lâu, runner vẫn có process Terraform | Active hoặc chưa xác định | Kiểm tra log và provider operation |
| CI job canceled nhưng remote run còn applying | Vẫn active | Xử lý run trên nền tảng; chờ hoàn tất |
| Runner đã bị xóa, không còn run, backend còn lock | Có thể stale | Lưu state version, xác minh owner rồi force-unlock |
| Lock error đến từ Azure resource lock | Không phải Terraform state lock | Xử lý Azure resource lock theo policy |
| Workspace được admin khóa để bảo trì | Workspace lock có chủ ý | Liên hệ workspace owner/admin |
| Backend không hỗ trợ locking | Không có state lock đáng tin cậy | Dùng một writer và external concurrency control |
| Apply bị ngắt sau khi tạo một số resource | Hạ tầng có thể ở trạng thái một phần | Unlock sau xác minh, plan/reconcile trước apply tiếp |

## 30. Checklist trước khi force-unlock

- [ ] Đúng module root, backend, workspace và state key.
- [ ] Lock ID được lấy từ thông báo hoặc backend metadata đáng tin cậy.
- [ ] Lock owner và operation đã được xác định.
- [ ] CI job, remote run và Terraform process đã kết thúc.
- [ ] Không còn retry hoặc writer khác sẽ tiếp tục thao tác.
- [ ] Cloud API operation đang chạy đã được kiểm tra.
- [ ] State version/backup hiện tại đã được bảo toàn theo quy trình.
- [ ] Người có thẩm quyền đã review nếu policy yêu cầu.
- [ ] Đã chọn đúng cơ chế unlock cho backend.
- [ ] Có kế hoạch chạy plan và reconcile sau unlock.

## 31. Checklist sau khi giải phóng khóa

- [ ] Terraform có thể lấy lock mới.
- [ ] Plan chạy trong đúng workspace và backend.
- [ ] Mọi resource create/update/replace/destroy đã được review.
- [ ] Hạ tầng thực tế được đối chiếu với state.
- [ ] Resource được tạo dở đã được nhận diện.
- [ ] Không có state push/import/state rm tùy tiện.
- [ ] Apply tiếp theo được phê duyệt.
- [ ] State version mới và log run đã được lưu.
- [ ] Incident record có nguyên nhân và thời gian khôi phục.
- [ ] Pipeline concurrency/timeout được điều chỉnh nếu cần.

## 32. Kết luận

State locking giúp Terraform tránh nhiều tiến trình cùng ghi một state. Khi một tiến trình dừng bất thường, khóa có thể còn tồn tại, nhưng lock error không tự chứng minh khóa đã stale. Cần xác định đúng backend, workspace, state path, lock ID và owner; kiểm tra CI job, remote run, process và cloud operation trước khi quyết định.

Nếu writer còn hoạt động, hãy chờ hoặc cancel có kiểm soát. Nếu đã xác minh stale lock, lưu state version/backup và dùng cơ chế unlock được backend hỗ trợ, thường là terraform force-unlock với đúng lock ID. Không xóa lock object, sửa state thủ công hoặc tắt locking để vượt qua lỗi.

Sau unlock, state và hạ tầng vẫn cần được đối chiếu vì apply có thể đã thực hiện một phần thay đổi trước khi process dừng. Chạy plan, review diff, reconcile resource và chỉ apply tiếp khi trạng thái đã rõ. Kết hợp backend locking, CI concurrency, cancellation có kiểm soát, timeout hợp lý, audit và runbook giúp giảm sự cố khóa còn sót và bảo vệ tính nhất quán của Terraform state.
