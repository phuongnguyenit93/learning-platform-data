# Phân biệt yêu cầu hủy với việc dừng được mọi tác dụng phụ

Trong một workflow tự động, người vận hành có thể bấm **Cancel** khi một lần triển khai đang chạy, một migration đang xử lý hoặc một tác vụ nền mất quá nhiều thời gian. Hệ thống nhận được yêu cầu hủy và có thể trả về thông báo rằng yêu cầu đã được tiếp nhận. Tuy nhiên, điều đó chưa chứng minh mọi hoạt động đã dừng, và càng không chứng minh những thay đổi đã xảy ra được hoàn tác.

Một bước triển khai có thể đã gửi lệnh tới cloud provider; một database migration có thể đã commit; một message có thể đã được broker phát đi; một DNS record có thể đã được cập nhật; một payment request có thể đã tới nhà cung cấp nhưng phản hồi chưa quay lại. Ngay cả khi tiến trình workflow dừng ngay sau đó, các hệ thống bên ngoài vẫn có thể tiếp tục xử lý yêu cầu đã nhận.

Cần phân biệt ba kết quả:

- **Yêu cầu hủy (cancellation request):** tín hiệu yêu cầu workflow dừng công việc tiếp theo.
- **Hủy đã được xác nhận (confirmed cancellation):** workflow đã quan sát yêu cầu, dừng theo các điểm an toàn và xác định trạng thái của những thao tác đang thực hiện.
- **Hoàn tác tác dụng phụ (compensation/rollback):** một quy trình riêng nhằm đảo ngược hoặc bù trừ những thay đổi đã xảy ra, nếu có thể và được phép.

Yêu cầu hủy là ý định điều khiển. Nó không tự động dừng được mọi tác dụng phụ và không tự động đưa hệ thống về trạng thái ban đầu. Trong module **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, hiểu rõ khác biệt này giúp pipeline, job runner và công cụ vận hành báo trạng thái trung thực, tránh tuyên bố đã hủy hoàn toàn khi tài nguyên hoặc dữ liệu bên ngoài vẫn đang thay đổi.

## 1. Cancellation là gì?

Cancellation là cơ chế yêu cầu một công việc đang chờ hoặc đang chạy chấm dứt sớm. Công việc có thể là một hàm, request, job nền, pipeline CI/CD, workflow nhiều bước, process con hoặc thao tác được gửi tới một dịch vụ bên ngoài.

Một yêu cầu hủy có thể đến từ:

- Người vận hành chủ động dừng một lần triển khai.
- Người dùng đóng hoặc rời khỏi một phiên xử lý.
- Request vượt deadline và caller không còn chờ kết quả.
- Orchestrator dừng một workflow do điều kiện bảo vệ.
- Một bước trước đó thất bại khiến các bước còn lại không nên tiếp tục.
- Một chính sách tài nguyên yêu cầu dừng công việc dài hoặc vượt quota.
- Một phiên bản mới thay thế job cũ.

Cancellation có thể là cooperative (hủy hợp tác), trong đó công việc định kỳ kiểm tra tín hiệu và tự dừng tại điểm an toàn; hoặc forceful (cưỡng bức), trong đó runtime hoặc hệ điều hành chấm dứt process hay container. Hai cách này có mức bảo đảm khác nhau.

Cooperative cancellation cho phép ứng dụng hoàn tất cleanup, ghi nhận trạng thái và đóng tài nguyên có kiểm soát. Forceful termination có thể hữu ích khi process treo hoặc không phản hồi, nhưng có thể bỏ qua cleanup, để lại lock, file tạm, request bên ngoài đang chạy hoặc trạng thái chưa được ghi nhận.

## 2. Yêu cầu hủy không đồng nghĩa với hủy đã hoàn tất

Khi người dùng bấm Cancel, hệ thống có thể chỉ mới ghi nhận một yêu cầu. Workflow cần thời gian để truyền tín hiệu tới worker, chờ worker tới điểm kiểm tra, dừng bước tiếp theo và xử lý các thao tác đang bay.

Có thể phân biệt các mốc sau:

| Mốc | Ý nghĩa | Điều có thể kết luận |
|---|---|---|
| Cancel requested | Hệ thống đã ghi nhận ý định hủy | Yêu cầu đã được tiếp nhận |
| Cancel accepted | Orchestrator chấp nhận xử lý yêu cầu | Workflow sẽ thực hiện quy trình hủy theo contract |
| Cancellation observed | Worker đã nhận hoặc đọc được tín hiệu | Worker có thể bắt đầu dừng ở điểm an toàn |
| Cancelling | Đang dừng task con, chờ thao tác đang bay hoặc cleanup | Tác dụng phụ vẫn có thể hoàn tất |
| Cancelled | Workflow đã đạt điều kiện kết thúc hủy được định nghĩa | Công việc theo contract đã dừng; không mặc nhiên hoàn tác side effect |
| Reconciliation required | Có thao tác bên ngoài chưa xác định kết quả | Cần đối soát trước khi kết luận trạng thái nghiệp vụ |

Nếu API trả về accepted hoặc queued, điều đó thường chỉ có nghĩa yêu cầu hủy đã được tiếp nhận để xử lý. Caller cần theo dõi operation ID hoặc workflow ID tới trạng thái cuối cùng.

Một hệ thống tốt không hiển thị “Cancelled” ngay khi nhận click. Nó hiển thị “Cancellation requested” hoặc “Cancelling” cho tới khi workflow thực sự đạt điều kiện terminal đã cam kết.

## 3. Xác định contract của thao tác hủy

Không phải workflow nào cũng có cùng khả năng hủy. Trước khi xây dựng nút Cancel hoặc API cancellation, cần mô tả chính xác những gì hệ thống bảo đảm.

Một contract nên trả lời:

1. Yêu cầu hủy có được ghi nhận bền vững không?
2. Hệ thống ngừng xếp lịch bước mới tại thời điểm nào?
3. Worker kiểm tra tín hiệu hủy ở những điểm nào?
4. Tác vụ con và process con có nhận tín hiệu hủy không?
5. Các lời gọi bên ngoài đang chạy được chờ, hủy hay đối soát?
6. Có thể có side effect hoàn tất sau khi yêu cầu hủy được gửi không?
7. Workflow có cleanup tài nguyên tạm không?
8. Khi nào trạng thái được phép chuyển thành Cancelled?
9. Tác dụng phụ nào cần compensation riêng?
10. Nếu không thể dừng an toàn, workflow báo trạng thái gì và ai xử lý tiếp?

Ví dụ contract:

> Khi yêu cầu hủy được ghi nhận, orchestrator không bắt đầu bước mới. Worker dừng tại checkpoint gần nhất, gửi cancellation tới task con và chờ các thao tác đang bay trong thời hạn quy định. Những side effect đã commit được giữ nguyên và liệt kê trong kết quả. Nếu kết quả của thao tác bên ngoài chưa xác định, workflow chuyển sang Reconciliation required. Hủy không tự động rollback database hoặc traffic routing.

Contract này cụ thể hơn câu “Cancel sẽ dừng triển khai” vì nó mô tả cả giới hạn và trạng thái còn lại.

## 4. Các trạng thái của một workflow có cancellation

Một state machine giúp các thành phần cùng hiểu trạng thái và ngăn chuyển trạng thái không hợp lệ.

Các trạng thái tham khảo:

- **Queued:** công việc đang chờ được thực hiện.
- **Running:** workflow đang thực hiện một hoặc nhiều bước.
- **Cancel requested:** yêu cầu hủy đã được ghi nhận.
- **Cancelling:** worker đang dừng bước hiện tại, task con hoặc cleanup.
- **Cancelled:** workflow đã dừng theo contract; kết quả side effect đã được ghi nhận hoặc đã được phân loại.
- **Completed:** workflow hoàn tất bình thường.
- **Failed:** workflow thất bại do lỗi.
- **Partially applied:** một số thay đổi đã có hiệu lực nhưng workflow không hoàn tất.
- **Reconciliation required:** còn thao tác có kết quả chưa xác định hoặc cần đối soát.
- **Compensation running / Compensation failed:** quy trình bù trừ đang chạy hoặc đã thất bại.

Không phải mọi sản phẩm cần tất cả trạng thái trên. Tuy nhiên, không nên gộp “đã nhận yêu cầu hủy”, “đang dừng” và “đã dừng” thành một trạng thái duy nhất.

~~~mermaid
stateDiagram-v2
    [*] --> Queued
    Queued --> Cancelled: Hủy trước khi bắt đầu
    Queued --> Running: Worker nhận job
    Running --> CancelRequested: Nhận yêu cầu hủy
    Running --> Completed: Hoàn tất
    Running --> Failed: Lỗi
    CancelRequested --> Cancelling: Worker quan sát tín hiệu
    Cancelling --> Cancelled: Dừng và xác định trạng thái
    Cancelling --> ReconciliationRequired: Kết quả side effect chưa rõ
    ReconciliationRequired --> Cancelled: Đã đối soát, công việc đã dừng
    ReconciliationRequired --> CompensationRunning: Có yêu cầu bù trừ
    CompensationRunning --> Cancelled: Bù trừ hoàn tất theo policy
    CompensationRunning --> CompensationFailed: Bù trừ thất bại
    CompensationFailed --> [*]
    Completed --> [*]
    Failed --> [*]
    Cancelled --> [*]
~~~

Trạng thái terminal chỉ nên được ghi khi workflow đã đáp ứng điều kiện kết thúc tương ứng. Một workflow có thể đã dừng việc tạo side effect mới nhưng vẫn cần reconciliation; khi đó báo Reconciliation required rõ ràng hơn việc gắn nhãn Cancelled mà che giấu sự không chắc chắn.

## 5. Cancellation hợp tác và điểm dừng an toàn

Trong cooperative cancellation, worker kiểm tra tín hiệu hủy tại các điểm được thiết kế trước. Những điểm này thường nằm giữa các bước, giữa các batch hoặc trước khi bắt đầu một side effect mới.

Ví dụ:

1. Kiểm tra yêu cầu hủy.
2. Xác minh điều kiện và ghi nhận ý định thao tác.
3. Thực hiện một bước có giới hạn thời gian.
4. Ghi kết quả bền vững.
5. Kiểm tra yêu cầu hủy lần nữa.
6. Chỉ bắt đầu side effect tiếp theo nếu vẫn được phép.

Một tác vụ dài nên chia thành đơn vị công việc có thể dừng. Ví dụ, backfill xử lý theo batch 500 bản ghi có thể kiểm tra cancellation giữa hai batch. Nếu hủy tới khi batch hiện tại đang chạy, worker có thể hoàn tất batch hoặc dừng ở một điểm mà transaction đã được rollback an toàn.

Không nên kiểm tra cancellation chỉ một lần ở đầu workflow. Yêu cầu có thể đến sau đó, trong khi worker vẫn tiếp tục hàng chục bước.

### Ví dụ pseudocode

~~~text
for each batch in migration_batches:
    if cancellation_requested():
        record_checkpoint()
        stop_before_next_batch()

    begin_transaction()
    apply_batch(batch)
    commit_transaction()
    record_batch_result(batch)

    if cancellation_requested():
        record_checkpoint()
        stop_before_next_batch()
~~~

Ví dụ trên giả định batch có transaction phù hợp. Nếu thao tác không nằm trong một transaction nguyên tử, cần lưu tiến độ và thiết kế retry/idempotency để tiếp tục hoặc đối soát an toàn.

## 6. Không thể hủy một cách tùy ý ở mọi thời điểm

Một số thao tác có thể dừng gần như ngay lập tức; một số chỉ dừng được sau khi hoàn thành bước hiện tại; một số khác không có cơ chế hủy sau khi request đã được chấp nhận.

Ví dụ:

- Đang chờ trong queue: có thể xóa khỏi queue nếu worker chưa claim job.
- Đang tải artifact: có thể dừng download và xóa file tạm.
- Đang build image: có thể gửi tín hiệu dừng process, nhưng cần dọn tiến trình con và workspace.
- Đang chạy câu lệnh DDL: database có thể cho phép cancel statement, nhưng tác động phụ thuộc engine và loại DDL.
- Đã gửi yêu cầu tạo resource tới cloud API: provider có thể tiếp tục tạo resource sau khi client ngừng chờ.
- Đã gửi email hoặc message: không thể thu hồi bản tin đã được hệ thống nhận hoặc phát tới người nhận.
- Đã capture thanh toán: cần giao dịch hoàn tiền riêng, không thể coi việc dừng worker là hoàn tác thanh toán.

Vì vậy, mỗi bước cần phân loại khả năng hủy và điểm an toàn. Có thể dùng các nhãn như cancellable, cancellable-at-checkpoint, non-cancellable-after-commit hoặc outcome-may-be-unknown.

## 7. Side effect là gì?

Side effect là thay đổi bên ngoài phạm vi tính toán thuần túy của worker. Nó có thể tác động tới dữ liệu, tài nguyên, người dùng hoặc một hệ thống khác.

Trong workflow triển khai, side effect gồm:

- Tạo hoặc xóa cloud resource.
- Thay đổi database schema hoặc dữ liệu.
- Cập nhật DNS record hoặc load balancer.
- Chuyển traffic sang phiên bản mới.
- Tạo deployment, rollout hoặc job trên cluster.
- Phát message tới broker.
- Gửi email hoặc thông báo.
- Thay đổi secret, credential hoặc quyền truy cập.
- Bật feature flag.
- Tạo snapshot hoặc backup.
- Thu hồi certificate hoặc tài nguyên cũ.

Một thao tác đọc thường không tạo side effect nghiệp vụ, nhưng vẫn có thể tiêu thụ tài nguyên, tạo audit log hoặc phát sinh chi phí. Cần xác định phạm vi side effect theo workflow thực tế, không chỉ theo tên hàm.

### Side effect có thể xảy ra trước khi worker nhận được phản hồi

Một tình huống phổ biến:

1. Worker gửi request tạo load balancer.
2. Provider nhận request và bắt đầu tạo resource.
3. Mạng bị ngắt trước khi response quay lại.
4. Worker nhận timeout.
5. Người vận hành gửi yêu cầu hủy.

Worker không biết resource đã được tạo hay chưa. Việc dừng process không thể suy ra kết quả. Nếu retry tạo resource với ID mới, hệ thống có thể tạo hai load balancer. Cần operation ID hoặc idempotency key để truy vấn và đối soát kết quả.

## 8. Side effect đang bay và race condition

Một lời gọi bên ngoài đang bay (in-flight operation) là thao tác đã được gửi nhưng chưa có kết quả cuối cùng tại caller. Cancellation có thể tới đúng lúc đó.

Có ba khả năng:

- **Chưa được hệ thống đích nhận:** request có thể bị bỏ qua khi connection bị đóng, nhưng vẫn cần xác minh theo giao thức.
- **Đã được nhận và đang xử lý:** hệ thống đích có thể tiếp tục hoàn tất dù caller đã hủy.
- **Đã hoàn tất nhưng phản hồi bị mất:** side effect đã xảy ra, nhưng worker không biết.

Một race condition khác xuất hiện khi worker kiểm tra cancellation là false rồi ngay sau đó nhận yêu cầu hủy, nhưng vẫn gửi side effect mới. Nếu cần bảo đảm mạnh, không thể chỉ dựa vào một biến boolean trong bộ nhớ.

Các biện pháp gồm:

- Kiểm tra cancellation ngay trước mỗi side effect.
- Dùng operation ID và trạng thái bền vững.
- Dùng conditional write hoặc compare-and-swap khi cập nhật trạng thái workflow.
- Dùng fencing token hoặc generation number để resource nhận biết worker cũ.
- Kiểm tra quyền sở hữu lease trước khi thực hiện thao tác.
- Để hệ thống đích từ chối thao tác từ worker đã hết quyền hoặc dùng generation cũ nếu API hỗ trợ.

Không phải mọi provider đều hỗ trợ fencing token. Khi không có, cần giới hạn thời gian thao tác, truy vấn trạng thái sau timeout và thiết kế reconciliation.

## 9. Dừng công việc và hoàn tác là hai quy trình khác nhau

**Cancellation** ngăn workflow tiếp tục thực hiện các bước theo kế hoạch. **Rollback hoặc compensation** thực hiện hành động mới để đảo ngược hoặc bù trừ một số tác dụng phụ đã xảy ra.

Ví dụ, nếu pipeline đã tạo một resource nhưng chưa chuyển traffic, cancellation có thể ngăn các bước tiếp theo. Resource đã tạo có thể vẫn tồn tại. Một cleanup workflow riêng có thể xóa resource nếu xác minh nó không được dùng và chính sách cho phép.

Với migration, yêu cầu hủy có thể dừng các batch tiếp theo. Những batch đã commit vẫn tồn tại. Việc xóa cột hoặc khôi phục dữ liệu là một thay đổi schema/data riêng, có thể gây rủi ro lớn hơn việc giữ cấu trúc additive.

Với DNS, dừng pipeline không tự đưa record về giá trị cũ. Muốn khôi phục routing cần một thao tác cập nhật DNS khác, có kiểm tra và theo dõi propagation.

Không nên đặt tên nút hoặc thông báo “Cancel and rollback” nếu hệ thống chỉ gửi cancellation token. Nếu sản phẩm muốn thực hiện cả hai, cần biểu diễn rõ hai giai đoạn và điều kiện thực hiện compensation.

## 10. Compensation và Saga

Trong hệ thống phân tán, không phải lúc nào cũng có một transaction bao trùm mọi dịch vụ. Một workflow có thể thực hiện nhiều bước ở nhiều hệ thống. Nếu bước sau thất bại, hệ thống có thể chạy **compensating action** để bù trừ tác động của bước trước.

Đây là mô hình Saga. Mỗi bước nghiệp vụ có thể có một hành động bù tương ứng.

| Bước đã thực hiện | Hành động bù có thể có | Giới hạn |
|---|---|---|
| Giữ chỗ tài nguyên | Hủy reservation | Chỉ thành công nếu tài nguyên chưa được dùng |
| Tạo cloud resource | Xóa resource | Có thể không xóa được nếu resource đã có dependency |
| Đặt lịch gửi thông báo | Hủy lịch | Không thu hồi được thông báo đã gửi |
| Authorize thanh toán | Void authorization | Tùy trạng thái và nhà cung cấp |
| Capture thanh toán | Refund | Là giao dịch mới, có thể mất thời gian và phí |
| Chuyển DNS | Ghi lại giá trị cũ | Cache DNS khiến hiệu lực không tức thời |
| Tạo schema mới | Giữ schema hoặc chạy migration bù | Xóa schema có thể làm mất dữ liệu |

Compensation không phải lúc nào cũng là nghịch đảo hoàn hảo. Một email đã gửi không thể “gửi ngược”; hoàn tiền không xóa được lịch sử capture; DNS revert không làm mọi resolver lập tức quên giá trị cũ.

Do đó, compensation cần được thiết kế như một bước nghiệp vụ có trạng thái, retry và audit riêng. Nó có thể thất bại và cần can thiệp thủ công.

## 11. Transaction, commit và điểm không thể quay lại

Trong một database transaction nguyên tử, cancellation trước commit thường có thể khiến transaction rollback; sau commit, dữ liệu đã được ghi bền vững. Tuy nhiên, hành vi chính xác phụ thuộc database engine, câu lệnh và driver.

Cần phân biệt:

- Hủy trước khi transaction bắt đầu.
- Hủy khi transaction đang thực hiện.
- Hủy sau khi câu lệnh đã chạy nhưng trước commit.
- Hủy trong lúc commit đang được xử lý.
- Hủy sau khi commit thành công nhưng response bị mất.

Nếu commit đã thành công, việc gửi cancellation không làm transaction tự đảo ngược. Muốn đổi dữ liệu, cần một transaction mới với logic bù trừ hoặc khôi phục phù hợp.

Một số DDL có hành vi transaction khác với DML, tùy hệ quản trị. Có thao tác DDL tự commit hoặc không thể rollback theo cách mong đợi. Trước khi cho phép hủy migration, phải biết database engine hỗ trợ gì và thử trên môi trường tương đương.

### Xác định commit point

Mỗi workflow nên xác định điểm mà sau đó side effect được xem là đã commit. Trước điểm đó, có thể hủy hoặc rollback theo transaction; sau điểm đó, cần compensation hoặc quy trình phục hồi riêng.

Nếu workflow không thể xác định commit point, trạng thái sau cancellation sẽ khó giải thích và khó đối soát.

## 12. Idempotency giúp xử lý retry và hủy không rõ kết quả

Idempotency là thuộc tính mà việc thực hiện lại cùng một thao tác không tạo thêm tác động ngoài kết quả dự kiến một lần. Nó đặc biệt quan trọng khi worker timeout hoặc bị hủy trong lúc không biết thao tác bên ngoài đã thành công hay chưa.

Ví dụ, worker gửi yêu cầu tạo deployment với operation key deploy-2026-12-02-abc. Nếu response bị mất, worker có thể truy vấn hoặc gửi lại cùng operation key. Hệ thống đích có thể trả kết quả của thao tác trước thay vì tạo deployment thứ hai, nếu API hỗ trợ semantics đó.

Đối với API không hỗ trợ idempotency key, cần có cách định danh tài nguyên ổn định, kiểm tra trạng thái trước khi retry và reconciliation để tránh tạo trùng.

Idempotency không có nghĩa mọi lần retry đều vô hại. Cần xác định phạm vi khóa, thời gian lưu idempotency record và cách xử lý cùng key nhưng payload khác nhau.

## 13. Ghi nhận intent và kết quả của từng side effect

Workflow nên lưu trạng thái bền vững trước và sau các thao tác có tác động bên ngoài.

Một bản ghi operation có thể gồm:

- Workflow ID và step ID.
- Operation ID hoặc idempotency key.
- Loại side effect và hệ thống đích.
- Trạng thái trước khi gửi request.
- Thời điểm gửi và timeout.
- Kết quả trả về hoặc lỗi.
- Trạng thái đối soát nếu kết quả chưa rõ.
- Cancellation generation hoặc trạng thái workflow lúc gửi.
- Thông tin compensation nếu có.

Một chuỗi xử lý có thể là:

1. Ghi intent “sắp tạo resource” với operation ID.
2. Kiểm tra cancellation và quyền thực hiện.
3. Gửi request tới provider bằng operation ID ổn định.
4. Ghi response nếu nhận được.
5. Nếu timeout, chuyển operation sang Unknown/Pending reconciliation.
6. Truy vấn provider theo operation ID hoặc resource identity.
7. Chỉ sau khi biết kết quả mới quyết định bước tiếp theo.

Nếu worker bị crash sau khi provider đã tạo resource nhưng trước khi ghi kết quả, intent bền vững giúp một worker phục hồi biết cần đối soát thay vì tạo resource mới.

## 14. Truyền cancellation tới task con và process con

Một workflow có thể khởi chạy nhiều task song song: build, test, scan, deploy hoặc migration. Hủy workflow cha cần có chính sách rõ cho từng task con.

Cần xác định:

- Task con có nhận cancellation token hay signal không?
- Orchestrator có chờ task con dừng không?
- Process con có tạo thêm process cháu không?
- Container hoặc job trên cluster có được dừng không?
- Lời gọi tới dịch vụ ngoài có operation ID để đối soát không?
- Task nào cần được hoàn tất để cleanup an toàn?
- Task nào không thể hủy và phải chờ hoàn thành?

Chỉ dừng process cha không bảo đảm process con dừng. Trên một số hệ thống, process con có thể tiếp tục chạy độc lập sau khi cha thoát. Cần quản lý process group, job object, container hoặc task handle theo nền tảng.

Nếu task con chạy trên một worker khác, tín hiệu hủy phải được lưu bền vững hoặc truyền qua broker/orchestrator. Một message hủy có thể bị trễ hoặc gửi lặp; worker cần xử lý idempotent và kiểm tra trạng thái mới nhất trước khi bắt đầu side effect.

## 15. Deadline, timeout và cancellation

Deadline xác định thời điểm công việc không còn được phép tiếp tục theo yêu cầu của caller hoặc policy. Timeout thường là giới hạn chờ cho một thao tác. Cancellation là tín hiệu yêu cầu dừng công việc.

Ba khái niệm liên quan nhưng không giống nhau:

- **Timeout:** một khoảng chờ đã hết; không nhất thiết chứng minh thao tác bên ngoài thất bại.
- **Deadline:** mốc thời gian cuối cùng mà công việc được phép hoàn thành.
- **Cancellation:** yêu cầu kết thúc sớm; có thể xuất phát từ timeout, người dùng hoặc policy.

Khi một request tới dependency timeout, hệ thống cần xem kết quả có thể đã xảy ra hay chưa. Không nên coi timeout là bằng chứng side effect không xảy ra.

Deadline nên được truyền xuyên suốt workflow để task con không tiếp tục làm việc sau khi caller đã hết thời gian chờ. Tuy nhiên, cleanup và reconciliation có thể cần một ngân sách thời gian riêng sau deadline ban đầu.

Cần có giới hạn cho giai đoạn cancelling. Nếu worker không dừng trong thời hạn, workflow nên chuyển sang trạng thái cần can thiệp hoặc forceful termination theo policy, đồng thời ghi rõ các side effect chưa xác định.

## 16. Thiết kế cleanup mà không tạo thêm rủi ro

Khi cancellation được quan sát, worker có thể cần:

- Ngừng nhận công việc mới.
- Đóng file và socket.
- Hủy timer và task con.
- Dừng process build hoặc test.
- Giải phóng lock và lease.
- Ghi checkpoint.
- Xóa file tạm hoặc workspace tạm.
- Ghi nhận operation còn đang bay.
- Phát sự kiện trạng thái cuối.

Cleanup cũng có thể tạo side effect. Ví dụ, xóa resource tạm có thể vô tình xóa resource đã được chuyển sang sử dụng bởi workflow khác; giải phóng lease sai cách có thể cho phép hai worker cùng thực hiện một thao tác.

Vì vậy, cleanup cần có điều kiện sở hữu và idempotency. Chỉ xóa resource nếu workflow vẫn là chủ sở hữu và resource có đúng operation ID hoặc label. Không dùng tên gần giống hoặc suy đoán để xóa.

Cleanup phải có timeout riêng và ghi nhận lỗi. Nếu cleanup thất bại, workflow không nên giả vờ đã hoàn tất sạch sẽ.

## 17. Cancellation trong pipeline triển khai

Một pipeline triển khai thường gồm nhiều bước có mức độ tác động khác nhau. Cancellation cần dừng việc mở rộng thay đổi và làm rõ các side effect đã xảy ra.

| Giai đoạn | Khi nhận yêu cầu hủy | Tác dụng phụ có thể còn lại |
|---|---|---|
| Chờ trong queue | Hủy job trước khi worker claim | Không có thay đổi triển khai |
| Build/test | Dừng process tại điểm an toàn, dọn workspace | Artifact tạm hoặc log có thể còn |
| Chuẩn bị artifact | Dừng download hoặc publish tiếp theo | Artifact đã publish có thể vẫn tồn tại |
| Migration expand | Dừng trước bước tiếp theo; xử lý statement hiện tại theo engine | Schema additive hoặc batch đã commit có thể còn |
| Rolling update | Ngừng tạo batch mới, quan sát batch đang chạy | Một số instance có thể đã ở phiên bản mới |
| Chuyển traffic | Dừng các thay đổi routing tiếp theo | Traffic đã chuyển một phần vẫn ở đích mới |
| Bật feature flag | Ngừng mở rộng phạm vi | Người dùng đã nhận tính năng hoặc side effect đã phát sinh |
| Cleanup | Chỉ cleanup resource do workflow sở hữu | Cleanup có thể cần chạy tiếp hoặc xử lý thủ công |

Một thao tác cancel deployment nên có nghĩa cụ thể, ví dụ: “ngừng các bước triển khai mới và giữ trạng thái hiện tại để đánh giá”. Nếu mục tiêu là quay về phiên bản trước, đó là rollback workflow và cần được khởi chạy, xác minh riêng.

## 18. Ví dụ: hủy rolling deployment giữa chừng

Giả sử pipeline đang triển khai phiên bản 2.8 lên 10 replica. Ba replica đã cập nhật, hai replica đang terminating, năm replica vẫn ở phiên bản 2.7. Người vận hành gửi yêu cầu hủy vì p95 latency tăng.

Một workflow có cancellation contract phù hợp sẽ:

1. Ghi nhận yêu cầu hủy và người yêu cầu.
2. Không tạo batch rollout mới.
3. Yêu cầu controller dừng tiến trình rollout nếu nền tảng hỗ trợ.
4. Theo dõi hai replica đang terminating và các operation Kubernetes đang chạy.
5. Xác minh trạng thái thực tế của cả 10 replica.
6. Ghi nhận ba replica đã ở phiên bản 2.8 và năm replica vẫn ở 2.7.
7. Xác nhận service vẫn có đủ capacity và readiness.
8. Chuyển workflow sang Cancelled hoặc Partially applied theo contract.
9. Đề xuất hoặc khởi chạy rollback riêng theo quyền và policy đã định.

Yêu cầu hủy không tự biến ba replica mới thành phiên bản cũ. Nếu rollback được thực hiện, đó là một thao tác cập nhật mới, cũng có thể thất bại và cần được theo dõi.

~~~mermaid
sequenceDiagram
    participant Op as Người vận hành
    participant WF as Deployment workflow
    participant K as Cluster controller
    participant Obs as Observability
    Op->>WF: Gửi yêu cầu hủy
    WF->>WF: Ghi Cancel requested
    WF->>K: Dừng tạo batch rollout mới
    K-->>WF: Trạng thái operation đang chạy
    WF->>Obs: Đối chiếu replica và readiness
    Obs-->>WF: 3 replica mới, 7 replica cũ/đang chuyển
    WF->>WF: Ghi nhận side effect và checkpoint
    WF-->>Op: Cancelled with partial rollout
    Op->>WF: Yêu cầu rollback riêng nếu cần
~~~

Tên trạng thái cuối phải theo contract của hệ thống. Điểm quan trọng là báo rõ rollout đã dừng nhưng một phần replica đã thay đổi.

## 19. Ví dụ: hủy workflow trong lúc migration

Một pipeline đã thêm cột mới và bắt đầu backfill dữ liệu theo batch. Người vận hành gửi yêu cầu hủy khi batch thứ 20 đang chạy.

Thiết kế tốt có thể:

- Không bắt đầu batch 21.
- Cho batch 20 hoàn tất transaction hiện tại hoặc rollback nếu chưa commit.
- Ghi checkpoint và số bản ghi đã xử lý.
- Ghi nhận migration version và số bản ghi còn lại.
- Giữ nguyên cột mới vì code cũ vẫn tương thích.
- Không tự động drop cột hoặc xóa dữ liệu đã backfill.
- Cho phép chạy lại backfill bằng thao tác idempotent sau khi nguyên nhân được xử lý.

Nếu driver báo query cancellation, nhóm vẫn cần kiểm tra transaction và database state. Một lỗi client-side không đủ để kết luận database đã dừng hoặc rollback.

## 20. Khi nào cần compensation?

Không phải mọi cancellation đều cần bù trừ. Compensation có thể gây thêm rủi ro, chi phí hoặc downtime. Chỉ thực hiện khi mục tiêu nghiệp vụ yêu cầu đưa một phần trạng thái về trước và hành động bù đã được thiết kế, kiểm tra.

Trước khi compensation, cần xác định:

- Side effect nào thực sự đã xảy ra?
- Resource hoặc dữ liệu đó còn được workflow khác sử dụng không?
- Hành động bù có đảo ngược hoàn toàn hay chỉ bù về mặt nghiệp vụ?
- Có thể thực hiện nhiều lần an toàn không?
- Có cần phê duyệt riêng không?
- Compensation có thể gây downtime hoặc mất dữ liệu không?
- Nếu compensation thất bại giữa chừng, cách tiếp tục là gì?
- Cần đối soát với hệ thống nào trước khi kết thúc?

Ví dụ, nếu pipeline tạo một preview environment chỉ dành riêng cho workflow đó, xóa resource có thể là compensation hợp lý. Nếu pipeline đã tạo database column mới và một phiên bản ứng dụng khác đã sử dụng, xóa column có thể phá hỏng dữ liệu và không nên tự động thực hiện.

## 21. Thiết kế API và giao diện cancellation rõ ràng

API cancellation nên phân biệt việc nhận yêu cầu với kết quả cuối cùng.

Một API minh họa:

~~~http
POST /workflows/{workflow_id}/cancel
Content-Type: application/json

{
  "reason": "Latency vượt ngưỡng trong canary"
}
~~~

Phản hồi có thể chứa:

~~~json
{
  "workflow_id": "wf-123",
  "cancellation": "accepted",
  "state": "cancel_requested",
  "status_url": "/workflows/wf-123"
}
~~~

Đây chỉ là ví dụ hợp đồng API. Trường và mã trạng thái cụ thể tùy sản phẩm. Caller cần dùng status URL hoặc operation ID để theo dõi tiến trình thay vì coi phản hồi đầu tiên là xác nhận đã dừng.

Giao diện có thể thể hiện:

- **Cancel requested:** yêu cầu đã được gửi.
- **Cancelling:** workflow đang dừng tại các điểm an toàn.
- **Cancelled:** công việc đã dừng theo contract.
- **Partially applied:** workflow đã dừng nhưng một số side effect còn hiệu lực.
- **Reconciliation required:** chưa xác định được kết quả của một thao tác bên ngoài.
- **Compensation running:** đang thực hiện hành động bù.
- **Compensation failed:** hành động bù thất bại và cần xử lý.

Thông tin cuối cùng nên liệt kê những bước đã hoàn tất, những bước bị bỏ qua, side effect còn tồn tại và thao tác tiếp theo được khuyến nghị.

## 22. Quyền hạn, audit và chống yêu cầu hủy trùng lặp

Không phải mọi người dùng có quyền đều được hủy mọi workflow. Một thao tác hủy có thể làm gián đoạn release, bỏ dở migration hoặc giữ hệ thống ở trạng thái một phần.

Cần xác định:

- Ai có quyền gửi cancellation.
- Ai có quyền hủy workflow production.
- Ai có quyền yêu cầu compensation hoặc rollback.
- Có cần xác nhận bổ sung cho thao tác rủi ro cao không.
- Làm thế nào để ghi nhận lý do và người quyết định.
- Cách xử lý yêu cầu hủy lặp hoặc tới sau khi workflow đã hoàn tất.

Cancellation request nên idempotent: gửi lặp cùng một yêu cầu không tạo ra nhiều quy trình hủy hoặc nhiều compensation. Nếu workflow đã Completed, hệ thống cần trả trạng thái hiện tại và không giả vờ chuyển nó thành Cancelled.

Audit record nên có workflow ID, requester, thời điểm, lý do, state trước và sau, step đang chạy, operation ID liên quan, kết quả cleanup và compensation. Không ghi secret hoặc token vào audit log.

## 23. Quan sát cancellation và trạng thái side effect

Để vận hành được, nhóm cần nhìn thấy cancellation đã đi tới đâu và còn side effect nào chưa được xác định.

Các metric hữu ích:

- Số cancellation request theo workflow type.
- Tỷ lệ request được chấp nhận.
- Thời gian từ requested tới observed.
- Thời gian từ requested tới terminal state.
- Số workflow ở trạng thái Cancelling quá lâu.
- Số task con chưa dừng.
- Số in-flight operation khi cancellation đến.
- Số workflow partially applied hoặc cần reconciliation.
- Tỷ lệ compensation thành công và thất bại.
- Số side effect được phát hiện sau khi workflow đã báo terminal.

Log và trace nên liên kết workflow ID, step ID, operation ID và correlation ID. Dashboard cần hiển thị checkpoint cuối, side effect đã commit và thao tác chưa xác định. Nhờ đó, người trực có thể phân biệt worker bị treo với provider bên ngoài đang tiếp tục xử lý.

Cần cảnh báo khi cancellation vượt quá thời hạn, task con không phản hồi, operation không thể đối soát hoặc cleanup thất bại.

## 24. Kiểm thử semantics của cancellation

Một bài test chỉ xác nhận nút Cancel đổi màu hoặc API trả success không đủ. Cần kiểm tra hành vi ở nhiều thời điểm và các race condition.

Các tình huống quan trọng:

1. Hủy job khi còn ở queue, trước khi worker claim.
2. Hủy ngay sau khi worker bắt đầu.
3. Hủy giữa hai bước không có side effect.
4. Hủy khi batch transaction đang chạy.
5. Hủy sau commit nhưng trước khi ghi checkpoint.
6. Hủy sau khi gửi request bên ngoài nhưng trước khi nhận response.
7. Provider hoàn tất side effect nhưng response bị mất.
8. Hủy cùng lúc workflow chuyển sang Completed.
9. Gửi nhiều yêu cầu hủy liên tiếp.
10. Hủy workflow cha khi task con đang chạy.
11. Worker crash sau khi nhận cancellation.
12. Cancellation signal bị trễ hoặc không tới một replica.
13. Cleanup thất bại hoặc hết timeout.
14. Compensation thất bại giữa chừng.
15. Provider tiếp tục xử lý sau khi caller đã dừng chờ.

Với mỗi trường hợp, xác minh state transition, operation ledger, side effect thực tế, khả năng retry và thông báo cho người vận hành. Nên kiểm thử bằng fault injection trong môi trường phù hợp để mô phỏng mất mạng, timeout và worker restart.

## 25. Runbook khi yêu cầu hủy không dừng được tác vụ

Nếu workflow vẫn chạy sau khi nhận yêu cầu hủy, người trực nên:

1. Xác nhận workflow ID và trạng thái cancellation hiện tại.
2. Xác định worker, step và task con đang hoạt động.
3. Kiểm tra cancellation signal đã được worker quan sát chưa.
4. Xác định operation bên ngoài nào đang in-flight hoặc chưa rõ kết quả.
5. Dừng việc tạo side effect mới nếu có thể làm an toàn.
6. Truy vấn hệ thống đích bằng operation ID hoặc resource identity.
7. Ghi nhận side effect đã hoàn tất và trạng thái còn lại.
8. Chỉ force terminate process khi đã đánh giá rủi ro và contract cho phép.
9. Thực hiện reconciliation hoặc compensation theo policy.
10. Xác minh trạng thái cuối và thông báo rõ phần nào còn cần xử lý.

Không nên gửi kill signal lặp lại mà không biết worker đang ở bước nào. Việc đó có thể làm mất checkpoint, bỏ qua cleanup hoặc khiến thao tác bên ngoài trở nên khó đối soát hơn.

## 26. Những nhầm lẫn thường gặp

**“API trả accepted nghĩa là workflow đã dừng.”** Accepted chỉ xác nhận yêu cầu đã được tiếp nhận. Cần theo dõi tới trạng thái cuối.

**“Hủy process sẽ hủy request gửi tới cloud provider.”** Provider có thể đã nhận và tiếp tục xử lý request. Cần truy vấn operation hoặc resource để xác định kết quả.

**“Cancelled nghĩa là không có side effect.”** Workflow có thể dừng sau khi một số side effect đã commit. Trạng thái cuối cần liệt kê chúng.

**“Cancel cũng chính là rollback.”** Cancel ngăn các bước tiếp theo; rollback hoặc compensation là hành động mới để đảo ngược một phần tác động.

**“Timeout chứng minh thao tác thất bại.”** Response có thể bị mất sau khi thao tác đã thành công. Cần reconciliation trước khi retry.

**“Có thể force kill mọi worker ngay lập tức.”** Force termination có thể bỏ qua cleanup và để lại trạng thái không nhất quán. Cần cooperative cancellation trước, force kill theo policy khi cần.

**“Cleanup luôn an toàn.”** Cleanup có thể xóa resource đã được chia sẻ hoặc sử dụng bởi workflow khác. Cần kiểm tra ownership và idempotency.

**“Hủy lặp lại sẽ làm dừng nhanh hơn.”** Yêu cầu lặp không giúp tăng tốc và có thể kích hoạt nhiều tác vụ bù trừ nếu hệ thống thiết kế sai. Cancellation cần idempotent.

**“Nếu migration bị hủy thì database tự trở về như cũ.”** Một số batch hoặc DDL có thể đã commit. Cần biết transaction boundary và kiểm tra trạng thái thực tế.

## 27. Checklist thiết kế cancellation an toàn

Trước khi đưa một workflow vào vận hành, nhóm nên xác nhận:

- Contract của cancellation có mô tả rõ điều được bảo đảm không?
- Hệ thống phân biệt Cancel requested, Cancelling và Cancelled không?
- Worker có kiểm tra cancellation tại checkpoint trước side effect không?
- Mỗi bước có phân loại cancellable, checkpoint-only hay non-cancellable không?
- Task con và process con có nhận tín hiệu và được theo dõi không?
- In-flight operation có operation ID hoặc cách truy vấn trạng thái không?
- Timeout có được xem là kết quả chưa xác định khi phù hợp không?
- Side effect đã commit có được ghi vào operation ledger không?
- Retry có idempotent và có tránh tạo resource/giao dịch trùng không?
- Có fencing hoặc kiểm tra quyền sở hữu để ngăn worker cũ tiếp tục không?
- Cleanup có giới hạn thời gian và kiểm tra ownership không?
- Compensation có được định nghĩa như workflow riêng không?
- Cancellation và rollback có quyền hạn, audit và trạng thái riêng không?
- Có trạng thái Partially applied hoặc Reconciliation required không?
- Dashboard có hiển thị checkpoint và side effect còn tồn tại không?
- Đã kiểm thử race giữa cancellation và completion chưa?
- Có runbook khi worker hoặc provider không dừng theo yêu cầu không?

Sau mỗi lần hủy, cần lưu kết quả để người vận hành biết công việc nào đã dừng, thay đổi nào vẫn còn và bước tiếp theo cần thực hiện.

## 28. Kết nối cancellation với vòng đời triển khai

Trong tự động hóa triển khai, cancellation là cơ chế điều khiển luồng thực thi. Nó giúp ngăn các bước tiếp theo khi phát hiện rủi ro, nhưng không thể tự thu hồi mọi thay đổi đã gửi tới database, cluster, DNS, cloud provider hoặc người dùng.

Một thiết kế đáng tin cậy ghi nhận yêu cầu hủy bền vững, truyền tín hiệu tới worker và task con, dừng tại checkpoint, xác định kết quả của các thao tác đang bay và báo rõ side effect còn tồn tại. Những thay đổi cần đảo ngược phải được xử lý bằng compensation hoặc rollback riêng, có kiểm tra và theo dõi.

Khi contract, state machine, operation ID, idempotency, reconciliation và audit được thiết kế cùng nhau, nút Cancel trở thành một khả năng vận hành có thể hiểu và kiểm chứng. Người dùng biết yêu cầu đã được nhận hay công việc thực sự đã dừng; nhóm vận hành biết những thay đổi nào còn hiệu lực và có thể chọn bước phục hồi phù hợp.

