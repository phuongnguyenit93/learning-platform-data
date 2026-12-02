# Xử lý kế hoạch lỗi thời, job bị hủy và apply thất bại giữa chừng

Trong pipeline Terraform, một lần apply có thể bị gián đoạn bởi state thay đổi từ pipeline khác, job bị hủy, runner mất kết nối, provider timeout hoặc API cloud chỉ hoàn tất một phần thao tác. Khi đó, saved plan cũ có thể không còn hợp lệ và trạng thái thực tế của hạ tầng có thể khác với điều mà pipeline cuối cùng ghi nhận.

Khôi phục an toàn cần xác minh ba nguồn thông tin: cấu hình Terraform trong commit được triển khai, state hiện tại trong backend và trạng thái resource thực tế trên cloud/API. Không nên tự động chạy lại apply chỉ vì job trước đó thất bại. Trước khi tạo plan mới, phải xác định process cũ đã dừng, state lock được xử lý đúng và các thao tác đã hoàn tất một phần được nhận diện.

## 1. Hiểu vòng đời của một saved plan

Khi chạy `terraform plan -out=tfplan`, Terraform đọc cấu hình, refresh các resource có thể đọc qua provider, so sánh với state và tạo một plan artifact. Saved plan chứa thông tin cần thiết để apply các hành động đã tính toán trong bối cảnh đó.

Khi chạy `terraform apply tfplan`, Terraform lấy lock của state, kiểm tra saved plan còn áp dụng được với state hiện tại hay không rồi thực hiện các hành động đã lưu. Nếu state đã thay đổi kể từ khi plan được tạo, Terraform có thể từ chối apply vì plan stale.

Plan không phải một lệnh triển khai có thể dùng lại vô hạn. Nó là một quyết định thay đổi dựa trên một phiên bản state và một bộ đầu vào cụ thể. Sau khi một thao tác apply khác cập nhật state, saved plan cũ có thể không còn hợp lệ ngay cả khi file plan vẫn tồn tại trong artifact store.

## 2. Phân biệt các loại lỗi

Không phải mọi lỗi pipeline đều có cùng cách khắc phục:

| Loại lỗi | Dấu hiệu | Điều cần xác minh |
|---|---|---|
| Stale plan | Terraform báo saved plan không còn hợp lệ | State đã được cập nhật bởi operation nào |
| Lock conflict | Không lấy được state lock | Process nào đang giữ lock và còn chạy không |
| Job canceled | CI đánh dấu job canceled hoặc runner bị terminate | Terraform process đã dừng hẳn chưa, thao tác cloud đã bắt đầu chưa |
| Provider/API timeout | Request hết thời gian chờ hoặc kết nối bị ngắt | Cloud đã thực hiện thao tác hay chưa |
| Partial apply | Một số resource đã đổi, bước sau thất bại | Resource nào đã hoàn tất và state đã ghi nhận tới đâu |
| State/backend error | Không đọc hoặc ghi được state | Backend có sẵn sàng, version/lock có nhất quán không |
| Configuration error | Validation, provider schema hoặc dependency lỗi | Commit và cấu hình nào cần sửa |

Phân loại đúng giúp tránh dùng một biện pháp nguy hiểm cho sai nguyên nhân. Ví dụ, lock conflict không có nghĩa state bị hỏng; provider timeout cũng không chứng minh thao tác cloud chưa xảy ra.

## 3. Vì sao saved plan trở thành stale?

Các nguyên nhân thường gặp:

- Một pipeline khác apply cùng backend key/workspace và cập nhật state.
- Người vận hành thay đổi resource hoặc chạy Terraform từ máy khác.
- Một lần import, state move, state removal hoặc refresh-only apply làm state thay đổi.
- Một operation trước đó thành công một phần và đã ghi checkpoint vào state.
- Một deployment khác quản lý cùng resource và cập nhật trạng thái.
- Một quy trình khôi phục state đã thay đổi lineage hoặc serial.

Terraform dùng thông tin state để xác định saved plan có còn dựa trên đúng phiên bản state hay không. Khi state đã thay đổi, plan cũ cần được tạo lại trên trạng thái hiện tại. Không sửa file plan để vượt qua kiểm tra stale và không cố dùng lại artifact chỉ vì nó đã được approve trước đó.

## 4. Dấu hiệu nhận biết plan stale

Khi apply một saved plan không còn hợp lệ, Terraform thường báo lỗi cho biết plan file đã stale hoặc state đã thay đổi kể từ khi plan được tạo. Pipeline cần lưu lại:

- Nội dung lỗi đầy đủ và exit code.
- Pipeline run ID, job ID và thời điểm chạy.
- Commit SHA, root module và environment.
- Backend key/workspace và Terraform version.
- Plan artifact ID hoặc checksum.
- Thông tin state version/serial nếu backend cung cấp.
- Các pipeline hoặc thao tác vận hành khác chạy cùng state trong khoảng thời gian đó.

Không cần mở hoặc chỉnh sửa cấu trúc nhị phân của saved plan. Dùng Terraform CLI và metadata pipeline để điều tra; plan artifact cần được giữ theo chính sách bảo mật vì nó có thể chứa dữ liệu nhạy cảm.

## 5. Job bị hủy không đồng nghĩa operation đã hoàn tác

CI platform có thể đánh dấu job là canceled khi người dùng bấm Cancel, pipeline timeout, runner mất heartbeat hoặc một job mới thay thế job cũ. Hành động đó chỉ mô tả trạng thái điều phối của CI; nó không chứng minh cloud đã quay về trạng thái trước khi apply.

Tùy thời điểm hủy:

- Terraform có thể chưa bắt đầu gọi API cloud.
- Provider có thể đang chờ API phản hồi.
- Cloud có thể đã hoàn tất thao tác nhưng runner chưa nhận được response.
- Một số resource có thể đã được tạo/cập nhật và state đã ghi nhận.
- Terraform process có thể đang dọn dẹp hoặc giải phóng state lock.
- Runner có thể bị terminate đột ngột trước khi ghi checkpoint cuối cùng.

Vì vậy, không dùng trạng thái canceled của CI làm căn cứ duy nhất để quyết định chạy lại. Phải xác minh process cũ và trạng thái resource thực tế trước.

## 6. Apply thất bại giữa chừng có thể để lại trạng thái nào?

Terraform thực hiện các resource operation theo dependency graph. Một apply có thể hoàn thành một số thao tác rồi thất bại ở một thao tác sau. State thường được cập nhật theo các checkpoint trong quá trình thực thi, vì vậy state sau lỗi có thể phản ánh một phần thay đổi đã hoàn tất.

Các tình huống cần phân biệt:

1. **Chưa có thao tác cloud nào thành công:** state và remote infrastructure có thể vẫn như trước; plan mới sẽ xác minh điều này.
2. **Một số resource đã hoàn tất:** state có thể đã ghi nhận các resource đó; plan mới sẽ tính phần còn lại.
3. **Cloud đã tạo resource nhưng provider timeout trước khi Terraform ghi nhận:** resource có thể tồn tại trên cloud nhưng chưa có address tương ứng trong state.
4. **Update đã xảy ra nhưng response hoặc checkpoint không rõ ràng:** cần đọc trạng thái thực tế và refresh trước khi lập kế hoạch tiếp.
5. **Destroy đã xảy ra một phần:** resource có thể không còn trên cloud, trong khi state hoặc dependency liên quan cần được đối chiếu.

Không giả định apply có tính transaction toàn phần. Terraform không tự động rollback mọi resource đã thay đổi khi một resource khác thất bại.

## 7. Hành động đầu tiên khi job bị hủy hoặc apply lỗi

Runbook nên bắt đầu bằng các bước an toàn:

1. Dừng các job mới có thể ghi vào cùng state.
2. Ghi lại run ID, commit SHA, environment, backend key/workspace và thời điểm hủy/lỗi.
3. Xác nhận runner và Terraform process cũ đã kết thúc hoàn toàn.
4. Lưu log, plan artifact, provider diagnostics và approval record theo quyền truy cập phù hợp.
5. Kiểm tra state lock và xác định owner/lock ID nếu backend cung cấp.
6. Lấy snapshot/version backup state trước khi có thao tác sửa chữa.
7. Đối chiếu state với remote infrastructure bằng provider/API hoặc công cụ cloud.
8. Chỉ sau khi hiểu trạng thái hiện tại mới tạo plan mới.

Không khởi chạy apply mới trong lúc process cũ còn hoạt động. Hai process có thể tranh state lock, cùng thao tác một resource hoặc khiến kết quả điều tra khó xác định.

## 8. Kiểm tra Terraform process và runner

Trước khi xử lý lock, xác nhận job cũ thực sự đã dừng:

- Kiểm tra trạng thái job và runner trong CI platform.
- Kiểm tra process Terraform còn chạy trên runner hoặc worker node không.
- Xác minh job không còn trong thời gian shutdown/graceful termination.
- Kiểm tra provider child process hoặc script wrapper còn hoạt động không.
- Xác định runner có bị tái sử dụng cho job khác hay đã bị hủy.

Nếu CI chỉ gửi tín hiệu hủy nhưng process vẫn đang graceful shutdown, hãy chờ theo timeout vận hành của hệ thống và theo dõi log. Không force-unlock trong lúc process có thể còn ghi state.

Với runner ephemeral, cần xác minh VM/container thực sự đã dừng. Trạng thái job đã đóng trong giao diện CI không nhất thiết đồng bộ tức thời với trạng thái process ở máy thực thi.

## 9. Xử lý state lock an toàn

Remote backend có locking giúp ngăn nhiều writer cùng cập nhật một state. Khi operation kết thúc bình thường, Terraform giải phóng lock. Nếu runner bị kill hoặc mất kết nối, lock có thể còn tồn tại tùy backend và thời điểm lỗi.

Không dùng `-lock=false` để vượt qua lock conflict. Tùy chọn này bỏ qua cơ chế bảo vệ đồng thời và có thể khiến hai operation cùng ghi state.

Nếu lock còn tồn tại:

1. Đọc lock metadata từ backend hoặc thông báo lỗi.
2. Xác định lock ID, operation, người/job tạo lock và thời điểm.
3. Kiểm tra process giữ lock đã dừng hoàn toàn.
4. Kiểm tra audit log/backend version để xác nhận không có operation đang tiếp tục.
5. Chỉ dùng quy trình force-unlock đã được phê duyệt nếu xác nhận lock thực sự bị bỏ lại.

Ví dụ cú pháp lệnh:

~~~bash
terraform force-unlock LOCK_ID
~~~

`force-unlock` có thể làm mất bảo vệ nếu operation gốc vẫn đang chạy. Chỉ dùng lock ID của đúng state và sau khi xác minh process cũ không còn hoạt động. Không xóa lock record trực tiếp trong storage backend bằng tay.

## 10. Bảo toàn state trước khi điều tra sâu

State là nguồn dữ liệu quan trọng để Terraform liên kết resource trong cấu hình với resource ngoài cloud. Trước khi dùng các lệnh state hoặc thực hiện import/move/remove, hãy bảo toàn một bản snapshot theo quy trình backend.

Với remote backend, ưu tiên versioning/snapshot được backend hỗ trợ và ghi lại version ID. Với local state, sao lưu file state và backup vào vị trí bảo vệ, có quyền truy cập hạn chế.

Không gửi state nguyên vẹn vào ticket hoặc log công khai. State có thể chứa password, token, endpoint và thuộc tính nhạy cảm. Các thao tác đọc state cần thực hiện trong môi trường được phép và bảo vệ đầu ra.

Không sửa JSON state trực tiếp để làm pipeline chạy tiếp. Một chỉnh sửa thủ công sai có thể làm hỏng mapping resource hoặc khiến Terraform quản lý nhầm đối tượng.

## 11. Đối chiếu state với remote infrastructure

Sau khi process cũ dừng và lock được xử lý, so sánh:

- Resource addresses trong state.
- ID và thuộc tính hiện tại do provider/API trả về.
- Resource thực tế có tồn tại hay không.
- Tag/name dùng để nhận diện resource do job tạo.
- Thời điểm tạo/cập nhật trong audit log cloud.
- Operation cuối cùng mà provider báo thành công hoặc thất bại.

Có thể dùng các lệnh đọc state trong working directory đã được xác thực:

~~~bash
terraform state list
terraform state show aws_subnet.private_a
~~~

Các lệnh trên có thể hiển thị dữ liệu nhạy cảm. Chỉ lưu output tối thiểu cần thiết và không đưa nguyên output vào log CI công khai.

Sau khi kiểm tra state, tạo plan mới để Terraform refresh trạng thái có thể đọc và tính toán khác biệt. Nếu mục tiêu là cập nhật state theo remote mà không thay đổi cấu hình, có thể xem xét `terraform plan -refresh-only`, review kết quả rồi mới apply refresh-only plan. Không dùng refresh-only để che một thay đổi cấu hình chưa được giải quyết.

## 12. Trường hợp resource được tạo trên cloud nhưng không có trong state

Một trường hợp khó là API cloud đã tạo resource nhưng response bị timeout hoặc runner bị dừng trước khi Terraform ghi nhận ID. Khi đó:

- Kiểm tra cloud audit log và truy vấn resource theo tag/name/creation time.
- Xác minh resource có thuộc đúng environment và pipeline run không.
- Kiểm tra resource có đang được một state khác quản lý không.
- Không chạy lại lệnh create mù quáng vì có thể tạo resource trùng hoặc phát sinh chi phí.
- Nếu resource cần được Terraform quản lý, dùng import block hoặc `terraform import` theo đúng address và ID sau khi xác minh.
- Tạo plan mới và review các hành động Terraform đề xuất sau import.

Nếu resource là tài nguyên tạm và không cần giữ, việc xóa phải theo quy trình vận hành và có xác minh owner/dependency. Không xóa chỉ dựa trên suy đoán từ tên hoặc tag.

## 13. Trường hợp resource đã được cập nhật nhưng state chưa phản ánh đầy đủ

Nếu provider báo timeout trong khi cloud đã cập nhật thuộc tính, state có thể chưa thể hiện giá trị cuối cùng. Không giả định Terraform đã hoàn tác update.

Quy trình:

1. Đọc thuộc tính thực tế từ cloud API.
2. Kiểm tra audit log để xác định request đã được thực thi.
3. Chạy plan mới để refresh resource và so sánh với cấu hình.
4. Nếu state cần được cập nhật theo remote, review refresh-only plan.
5. Nếu cấu hình cần điều chỉnh để khớp mong muốn, sửa HCL trong commit mới.
6. Review plan mới trước khi apply.

Không thay đổi state bằng tay chỉ để ép một giá trị mong muốn. State cần phản ánh resource thực tế; cấu hình mới là nơi mô tả trạng thái mong muốn.

## 14. Trường hợp destroy hoặc replacement bị gián đoạn

Destroy/replacement cần mức thận trọng cao vì có thể ảnh hưởng dữ liệu hoặc endpoint:

- Xác minh resource cũ còn tồn tại hay đã bị xóa.
- Kiểm tra resource thay thế đã được tạo hay chưa.
- Kiểm tra dependency có còn tham chiếu ID cũ không.
- Kiểm tra snapshot/backup và khả năng phục hồi dữ liệu.
- Xác minh load balancer, DNS, route và ứng dụng đang trỏ tới endpoint nào.
- Tạo plan mới và xem rõ các hành động create/destroy còn lại.

Nếu database hoặc storage đã bị xóa, không tự động apply lại để tạo resource rỗng. Cần đánh giá khả năng restore từ backup/snapshot và xác nhận với owner dữ liệu trước khi triển khai.

## 15. Quy trình tạo lại plan sau stale plan

Khi đã xác nhận không còn process cũ và state/backend hoạt động bình thường:

1. Checkout đúng commit được phép triển khai; nếu source đã thay đổi, tạo change review mới.
2. Khởi tạo đúng Terraform version, provider lock file, backend và workspace.
3. Xác minh provider identity và account/project/subscription.
4. Chạy plan mới với input variables và var-file đã được xác nhận.
5. Đọc summary và kiểm tra các hành động destroy/replacement.
6. Chạy policy checks và review lại toàn bộ thay đổi.
7. Xin approval mới cho plan artifact mới.
8. Apply chính saved plan vừa được chấp thuận.

Approval cũ chỉ áp dụng cho artifact cũ. Khi plan được tạo lại, ngay cả khi summary có vẻ tương tự, phải gắn quyết định phê duyệt với artifact mới theo chính sách.

## 16. Quy trình phục hồi sau partial apply

Với apply thất bại giữa chừng, không bắt đầu bằng retry. Hãy thực hiện theo thứ tự:

1. **Freeze:** tạm dừng pipeline khác trên cùng state.
2. **Confirm stop:** xác minh Terraform process và provider operation cũ đã dừng.
3. **Preserve:** lưu log, plan, approval metadata và snapshot/version state.
4. **Inspect lock:** xác minh lock owner; giải phóng lock bị bỏ lại theo quy trình được phê duyệt.
5. **Reconcile:** đối chiếu resource trong state với cloud API và audit log.
6. **Resolve unknowns:** import resource bị bỏ sót, xử lý resource ngoài ý muốn hoặc cập nhật state theo remote sau review.
7. **Re-plan:** tạo plan mới để nhìn thấy toàn bộ hành động còn lại.
8. **Review:** kiểm tra dependency, destroy/replacement, dữ liệu và chi phí.
9. **Approve:** xin approval mới cho plan mới.
10. **Apply:** chạy saved plan đã duyệt và theo dõi đến khi kết thúc.
11. **Verify:** chạy kiểm tra sau apply và ghi nhận kết quả.

Mọi thao tác import, state move, state removal hoặc refresh-only apply cần được ghi lại trong change record. Đây là thao tác thay đổi trạng thái quản lý, không phải bước dọn dẹp tùy tiện.

## 17. Không tự động retry apply sau khi job thất bại

CI platform thường hỗ trợ retry job. Với Terraform apply, tự động retry có thể nguy hiểm vì thao tác trước có thể đã thành công trên cloud, state có thể đã được ghi một phần, resource có thể tồn tại nhưng chưa được ghi vào state, saved plan có thể stale và API timeout không cho biết request đã được thực hiện hay chưa.

Mặc định nên để apply failure cần người vận hành đánh giá. Có thể tự động retry các bước ít tác động như tải dependency hoặc truy vấn read-only theo chính sách, nhưng apply phải đi qua bước xác minh state và plan mới nếu trạng thái không chắc chắn.

Không retry chỉ dựa trên exit code. Kết hợp error class, operation state, backend lock, provider diagnostics và cloud audit log.

## 18. Thiết kế pipeline chống chạy chồng

Pipeline nên serialize các operation có thể ghi cùng backend key/workspace. Một concurrency group có thể được đặt theo environment và state identity, ví dụ:

~~~text
terraform:production:network-state
terraform:staging:application-state
~~~

Đây là tên minh họa cho khóa concurrency. Cần dùng tính năng tương ứng của CI platform để chỉ một apply job được phép chạy cho cùng state tại một thời điểm.

Khi pipeline mới được kích hoạt, không nên tự động hủy apply job đang chạy nếu job đó có thể đang thay đổi hạ tầng. Nếu tổ chức cần cancel-in-progress, phải có quy trình xác minh trạng thái remote/state và xử lý lock sau khi hủy.

State locking ở backend và concurrency control ở CI bổ sung cho nhau. Backend lock bảo vệ thao tác state; CI concurrency giúp tránh hàng loạt job tạo plan rồi lần lượt trở thành stale.

## 19. Kiểm soát timeout và tín hiệu hủy

Timeout của CI nên dài hơn thời gian vận hành bình thường của provider/resource, đồng thời có khoảng grace period để Terraform kết thúc và giải phóng lock.

Thiết kế runner cần:

- Cho Terraform cơ hội nhận tín hiệu dừng và kết thúc operation.
- Tránh kill process ngay khi job timeout nếu nền tảng hỗ trợ graceful shutdown.
- Ghi log thời điểm gửi cancel và thời điểm process thực sự kết thúc.
- Giữ lại backend lock metadata để điều tra.
- Không tự chạy job apply mới trước khi xác minh process cũ.
- Đặt timeout riêng cho provider/API và cho toàn job.

Không có timeout nào bảo đảm API cloud đã hủy một request đang xử lý. Sau khi runner dừng, vẫn phải kiểm tra trạng thái resource thực tế.

## 20. Giữ plan artifact và approval có thời hạn

Plan artifact không nên được giữ hoặc dùng lại vô thời hạn. Có thể đặt thời hạn ngắn theo quy trình release và hủy approval khi state thay đổi sau lúc tạo plan, source commit hoặc module dependency thay đổi, provider lock file hoặc Terraform version thay đổi, backend/workspace/environment bị đổi, plan vượt quá thời gian review cho phép hoặc job tạo plan/apply bị hủy trong trạng thái không xác định.

Plan binary và JSON plan có thể chứa state, input values và secret. Artifact store cần giới hạn quyền đọc, mã hóa khi lưu/truyền, audit và retention phù hợp. Không đưa artifact nhạy cảm vào log hoặc repository.

## 21. Theo dõi và cảnh báo

| Chỉ số | Ý nghĩa |
|---|---|
| Stale plan rate | Tần suất plan bị lỗi thời trước apply |
| Apply failure rate | Tỷ lệ apply thất bại |
| Canceled apply count | Số job apply bị hủy |
| Lock wait duration | Thời gian chờ state lock |
| Orphan resource count | Resource có trên cloud nhưng không có trong state |
| Recovery duration | Thời gian từ lỗi tới khi state/hạ tầng được xác minh |
| Re-plan count | Số lần cần tạo lại plan trước triển khai |
| Approval age | Thời gian từ plan tới approval/apply |

Nếu stale plan tăng, có thể pipeline tạo plan quá sớm, nhiều run chạy song song hoặc thao tác ngoài pipeline chưa được điều phối. Nếu canceled apply tăng, xem xét timeout, runner stability và chính sách cancel-in-progress.

## 22. Ví dụ tình huống: provider timeout sau khi tạo subnet

Một plan gồm tạo subnet, route table và association. Apply log cho thấy subnet được tạo nhưng provider timeout trước khi ghi nhận kết quả; job bị đánh dấu failed.

Không chạy lại saved plan ngay. Trước tiên xác nhận runner đã dừng, kiểm tra state và truy vấn cloud API theo VPC, CIDR, tag và thời điểm tạo. Nếu subnet tồn tại nhưng chưa có trong state, xác minh nó được tạo bởi đúng run và không bị state khác quản lý. Sau đó import vào đúng resource address nếu cần quản lý tiếp, tạo plan mới để Terraform tính route table và association còn thiếu, review và approve lại.

Nếu subnet không tồn tại, plan mới có thể đề xuất tạo lại. Nếu subnet đã tồn tại và state đã ghi nhận, plan mới có thể chỉ đề xuất các dependency còn lại. Quyết định phải dựa trên state và remote infrastructure đã được xác minh.

## 23. Ví dụ tình huống: job bị hủy trong lúc replacement database

Một apply bắt đầu thay thế database do thay đổi thuộc tính không hỗ trợ update tại chỗ. Người vận hành hủy job vì phát hiện change window sắp kết thúc.

Không giả định database cũ vẫn nguyên vẹn hoặc database mới chưa được tạo. Xác minh process Terraform đã dừng; kiểm tra state, cloud resource, snapshot, replication, endpoint và audit log. Nếu database mới đã được tạo, đánh giá dữ liệu và kết nối ứng dụng trước khi quyết định tiếp tục. Nếu database cũ đã bị xóa, dừng mọi hành động tạo lại tự động và chuyển sang quy trình phục hồi dữ liệu với owner.

Sau khi xác định trạng thái, tạo plan mới, review replacement/destroy còn lại và xin approval theo change window mới. Không dùng approval cũ nếu hành động hoặc điều kiện dữ liệu đã thay đổi.

## 24. Những lỗi phục hồi thường gặp

| Cách xử lý sai | Rủi ro | Cách xử lý đúng |
|---|---|---|
| Retry ngay job apply | Tạo resource trùng hoặc apply plan stale | Xác minh state và cloud, tạo plan mới |
| Dùng `-lock=false` | Hai process ghi cùng state | Xác định lock owner và xử lý đúng quy trình |
| Force-unlock khi process còn chạy | Mất bảo vệ đồng thời | Chỉ unlock sau khi xác nhận process cũ đã dừng |
| Xóa lock record trực tiếp trong backend | Làm hỏng metadata hoặc che giấu operation | Dùng cơ chế Terraform/backend được hỗ trợ |
| Sửa JSON state bằng tay | Sai mapping resource hoặc hỏng state | Dùng lệnh state/import được hỗ trợ và review |
| Xóa resource nghi là orphan ngay | Mất dữ liệu hoặc ảnh hưởng dependency | Xác minh owner, ID và tác động trước |
| Dùng approval cũ cho plan mới | Hành động mới chưa được review | Approval phải gắn với artifact mới |
| Tin rằng canceled nghĩa là rollback | Cloud có thể đã thay đổi | Đối chiếu audit log và remote state |

## 25. Checklist cho người trực vận hành

Khi nhận cảnh báo stale plan, canceled job hoặc partial apply:

- [ ] Xác định đúng module, environment, backend key và workspace.
- [ ] Ghi lại pipeline run ID, commit SHA, job ID và thời điểm lỗi.
- [ ] Xác nhận Terraform/provider process cũ đã dừng hoàn toàn.
- [ ] Không có pipeline khác đang apply cùng state.
- [ ] Lưu log và artifact cần thiết trong vùng được bảo vệ.
- [ ] Kiểm tra lock owner và lock ID.
- [ ] Snapshot/version backup state trước thao tác phục hồi.
- [ ] Đối chiếu resource trong state với cloud API.
- [ ] Xác định resource có thể đã tạo/cập nhật/xóa nhưng chưa được ghi nhận.
- [ ] Xử lý orphan hoặc import theo change record.
- [ ] Tạo plan mới và review các hành động.
- [ ] Có approval mới trước apply.
- [ ] Apply đúng saved plan mới và thực hiện post-apply verification.

## 26. Checklist thiết kế pipeline

Trước khi đưa workflow Terraform vào vận hành:

- [ ] Có concurrency group theo backend key/workspace.
- [ ] Không tự hủy apply đang chạy nếu chưa có quy trình recovery.
- [ ] Timeout và graceful termination được cấu hình phù hợp.
- [ ] Apply job không tự retry mù quáng.
- [ ] Saved plan được gắn với commit, environment và state identity.
- [ ] Approval hết hiệu lực khi plan hoặc state cần được tạo lại.
- [ ] State backend có versioning/backup, locking và audit.
- [ ] Runner có log đủ để xác định process và operation cuối cùng.
- [ ] Có runbook cho stale plan, orphan resource và partial apply.
- [ ] Artifact plan/state được bảo vệ và có retention.
- [ ] Post-apply verification kiểm tra cả Terraform và dịch vụ thực tế.

## 27. Thực hành tốt

Khi plan stale, tạo plan mới sau khi xác minh state. Khi job bị hủy, xác nhận process cũ đã dừng và cloud operation đã được đối chiếu. Khi apply thất bại giữa chừng, bảo toàn state, kiểm tra lock, so sánh resource trong state với remote infrastructure rồi mới quyết định import, refresh-only hoặc triển khai tiếp.

Không tự động retry apply khi kết quả operation chưa rõ. Dùng backend locking, concurrency control, identity riêng cho job, plan artifact có thời hạn và approval gắn với đúng artifact. Mọi thao tác state repair cần được ghi nhận, review và kiểm chứng.

Một quy trình phục hồi đáng tin cậy luôn bắt đầu từ trạng thái đã xác minh. Khi biết chính xác process nào còn chạy, state đang ở phiên bản nào và resource nào thực sự tồn tại trên cloud, nhóm mới có thể tạo plan mới và tiếp tục triển khai mà không làm tăng rủi ro cho hạ tầng.
