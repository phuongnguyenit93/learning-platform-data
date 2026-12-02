# Quản lý thử lại, chạy lại và trách nhiệm phê duyệt khi có lỗi

Pipeline CI/CD có thể thất bại vì nhiều nguyên nhân: network chập chờn, registry tạm thời không phản hồi, runner mất kết nối, test phát hiện lỗi thật, cấu hình sai hoặc một thao tác triển khai chỉ hoàn tất một phần. Khi gặp lỗi, nhóm cần quyết định nên thử lại một bước, chạy lại job, chạy lại toàn bộ workflow, sửa nguyên nhân rồi tạo execution mới hay dừng để người có trách nhiệm đánh giá.

Thử lại không đơn giản là chạy lệnh thêm một lần. Một bước có thể đã tạo tác động ở hệ thống đích nhưng runner mất kết nối trước khi nhận được kết quả. Nếu chạy lại mà không kiểm tra trạng thái, pipeline có thể tạo tài nguyên trùng, gửi thông báo hai lần, chạy migration lặp hoặc chuyển traffic sai. Với thao tác production, việc tiếp tục còn phụ thuộc phạm vi phê duyệt và trách nhiệm của người quyết định.

**Retry** là tự động hoặc chủ động thử lại một thao tác đã thất bại hoặc chưa xác định được kết quả. **Rerun** là khởi chạy lại một job hoặc workflow, có thể bao gồm nhiều bước đã từng chạy. **Approval** là quyết định cho phép một hành động cụ thể trong một phạm vi và điều kiện xác định. Ba khái niệm cần được quản lý cùng execution record để biết điều gì đã chạy, điều gì được phép chạy tiếp và ai chịu trách nhiệm.

## 1. Phân biệt retry, rerun và execution mới

Các nền tảng CI/CD có thể đặt tên khác nhau cho thao tác chạy lại. Về vận hành, cần xác định chính xác phạm vi mà thao tác sẽ thực hiện:

| Hành động | Phạm vi | Khi phù hợp | Rủi ro cần xem xét |
|---|---|---|---|
| Retry một request/lệnh | Một thao tác nhỏ trong step | Lỗi tạm thời có thể phục hồi và thao tác an toàn khi lặp | Tác động có thể đã xảy ra dù client nhận timeout |
| Retry một step | Chạy lại một bước cụ thể trong job | Step độc lập, đầu vào còn hợp lệ và trạng thái trước đã rõ | Step có thể phụ thuộc output hoặc side effect của bước trước |
| Rerun một job | Chạy lại toàn bộ job, thường gồm nhiều step | Job có thể tái thực hiện từ đầu hoặc đã có bước kiểm tra trạng thái | Các step đã thành công trước đó có thể bị chạy lại |
| Rerun workflow | Khởi chạy lại toàn bộ pipeline hoặc một phần workflow theo nền tảng | Lỗi nằm ở nhiều job hoặc cần tái tạo luồng kiểm tra | Build/deploy/notification có thể lặp và đầu vào có thể đã thay đổi |
| Tạo execution mới | Tạo một lần chạy mới với revision hoặc tham số được xác định | Đã sửa code/cấu hình hoặc cần một hồ sơ thực thi mới | Có thể tạo artifact khác và cần kiểm tra/phê duyệt lại |

Không nên xem retry và rerun là tương đương. Retry thường được giới hạn quanh một thao tác; rerun có thể thực hiện lại nhiều hành động đã thành công. Trước khi bấm rerun, cần biết nền tảng sẽ chạy lại job nào, step nào được bỏ qua, output nào được giữ và điều kiện approval có còn hiệu lực hay không.

## 2. Phân loại nguyên nhân trước khi thử lại

Retry hữu ích nhất với lỗi tạm thời. Nếu nguyên nhân là lỗi logic, cấu hình sai hoặc điều kiện bắt buộc không đạt, thử lại cùng đầu vào thường chỉ lặp lại thất bại và có thể làm tăng tải.

| Nhóm lỗi | Ví dụ | Hướng xử lý |
|---|---|---|
| Lỗi tạm thời (transient) | DNS timeout ngắn, HTTP 503, registry throttling, connection reset | Retry có giới hạn, backoff và jitter nếu thao tác an toàn |
| Lỗi tài nguyên có thể phục hồi | Runner mất kết nối, node tạm thời unavailable, lock contention | Kiểm tra trạng thái hệ thống rồi retry khi điều kiện phục hồi |
| Lỗi đầu vào/cấu hình | Sai image tag, thiếu biến bắt buộc, manifest không hợp lệ | Sửa đầu vào và tạo execution mới; retry cùng cấu hình không giúp ích |
| Lỗi logic hoặc kiểm thử | Unit test fail, migration constraint sai, policy check không đạt | Dừng và sửa nguyên nhân; không retry để làm kết quả xanh |
| Lỗi quyền | Token hết hạn, role thiếu quyền, approval chưa có | Khôi phục danh tính/quyền theo quy trình; không mở rộng quyền tùy tiện |
| Kết quả không xác định | Client timeout sau khi gửi lệnh deploy, runner mất kết nối sau khi tạo resource | Truy vấn trạng thái hệ thống đích trước khi quyết định retry |
| Lỗi một phần | Một số replica đã cập nhật, một số chưa; một phần batch đã commit | Ghi nhận trạng thái, xác định checkpoint và tiếp tục có kiểm soát |

Một HTTP 500 không phải lúc nào cũng transient; có thể là lỗi ứng dụng lặp lại. Một HTTP 429 có thể yêu cầu tuân thủ `Retry-After`. Một timeout không chứng minh server chưa thực hiện thao tác. Cần kết hợp mã lỗi, loại thao tác, log phía server và trạng thái hệ thống đích.

## 3. Xây dựng chính sách retry có giới hạn

Một chính sách retry nên xác định rõ điều kiện bắt đầu, loại lỗi được retry, số lần tối đa và thời gian chờ. Không nên retry vô hạn vì pipeline có thể chiếm runner, tạo tải lên dependency hoặc trì hoãn việc phát hiện sự cố.

Các thành phần thường có:

- **Retryable errors:** danh sách lỗi có thể phục hồi, chẳng hạn một số mã HTTP, lỗi kết nối hoặc lỗi lock tạm thời.
- **Maximum attempts:** số lần thử tối đa, tính rõ lần đầu có nằm trong tổng hay không.
- **Backoff:** khoảng chờ tăng dần giữa các lần thử.
- **Jitter:** độ ngẫu nhiên thêm vào thời gian chờ để nhiều job không retry đồng loạt.
- **Overall deadline:** tổng thời gian tối đa cho thao tác hoặc step.
- **Retry budget:** giới hạn số retry trong một khoảng thời gian hoặc theo tỷ lệ lỗi.
- **Stop condition:** điều kiện phải dừng ngay, ví dụ lỗi validation, quyền hoặc dữ liệu không tương thích.
- **Observability:** ghi attempt, nguyên nhân, thời gian chờ và kết quả của từng lần thử.

Ví dụ cấu hình khái niệm:

```yaml
retryPolicy:
  maxAttempts: 4
  initialDelaySeconds: 2
  backoffMultiplier: 2
  maxDelaySeconds: 20
  jitter: true
  retryOn:
    - connection_reset
    - http_503
    - rate_limited
  stopOn:
    - invalid_configuration
    - permission_denied
    - validation_failed
  overallTimeoutSeconds: 90
```

Đây là ví dụ minh họa, không phải schema chung của mọi CI/CD engine. Cần xác định cách nền tảng đếm attempt, xử lý timeout và phân loại exit code. Tổng thời gian thực tế phải tính cả thời gian chạy mỗi attempt, thời gian chờ và thời gian khởi tạo runner.

## 4. Exponential backoff và jitter

Nếu nhiều job cùng retry ngay lập tức khi một dịch vụ phục hồi, chúng có thể tạo ra đợt tải đột biến mới. Exponential backoff tăng thời gian chờ theo từng attempt; jitter phân tán thời điểm retry giữa các job.

Một công thức đơn giản:

\[
delay_n = min(maxDelay, initialDelay \times multiplier^{n-1}) + jitter
\]

Trong đó `n` là số thứ tự lần thử tiếp theo. Có thể dùng full jitter, tức chọn ngẫu nhiên thời gian trong khoảng từ 0 đến giá trị backoff đã tính, hoặc một biến thể phù hợp với client/library.

Ví dụ với initial delay 2 giây và multiplier 2, các khoảng chờ cơ sở lần lượt là 2, 4, 8 giây trước khi áp dụng giới hạn và jitter. Nếu server trả `Retry-After`, client nên tôn trọng chỉ dẫn đó theo chính sách và deadline đã đặt.

Backoff chỉ giảm áp lực retry; nó không sửa nguyên nhân gốc. Nếu dịch vụ phụ thuộc đã ngừng hoạt động lâu dài, pipeline nên hết retry budget, ghi trạng thái rõ ràng và chuyển sang xử lý sự cố thay vì tiếp tục chờ không giới hạn.

## 5. Idempotency: điều kiện quan trọng khi lặp thao tác

Một thao tác idempotent có thể được thực hiện nhiều lần với cùng đầu vào mà trạng thái cuối không thay đổi thêm sau lần đầu. Ví dụ, đặt cấu hình một resource về trạng thái mong muốn thường có thể idempotent nếu công cụ khai báo trạng thái; tạo một tài nguyên mới bằng lệnh không có khóa định danh ổn định có thể không idempotent.

Các ví dụ:

- **Thường dễ làm idempotent:** áp dụng manifest khai báo trạng thái mong muốn, đồng bộ cấu hình theo revision, cập nhật một trường theo ID cố định.
- **Cần thiết kế thêm:** tạo database, tạo release record, tạo user, tạo bucket, chạy batch import.
- **Thường có side effect khó lặp:** gửi email/SMS, thu tiền, phát webhook, phát hành thông báo, xóa dữ liệu hoặc kích hoạt job bên ngoài.

Các kỹ thuật hỗ trợ idempotency:

- Dùng idempotency key hoặc operation ID duy nhất cho một hành động logic.
- Dùng resource name/ID ổn định và kiểm tra resource đã tồn tại trước khi tạo.
- Dùng upsert hoặc desired-state reconciliation thay cho lệnh tạo mới không kiểm tra.
- Ghi execution state bền vững trước/sau side effect.
- Dùng unique constraint hoặc deduplication key để ngăn xử lý trùng.
- Truy vấn trạng thái hệ thống đích trước khi retry khi kết quả lần trước không rõ.

Idempotency key phải được giữ ổn định qua các lần retry của cùng một hành động logic. Nếu tạo key mới mỗi lần thử, hệ thống nhận request có thể coi đó là các thao tác khác nhau và thực hiện side effect nhiều lần.

## 6. Kết quả không xác định sau timeout

Một trong những trường hợp nguy hiểm nhất là runner gửi lệnh, hệ thống đích đã thực hiện nhưng phản hồi không quay lại. Pipeline nhìn thấy timeout và có thể cho rằng thao tác thất bại, trong khi trạng thái production đã thay đổi.

Ví dụ, job gọi API tạo release. API đã tạo release `rel-1042` nhưng kết nối bị ngắt trước khi trả response. Nếu job retry bằng request tạo mới, có thể tạo release thứ hai.

Quy trình xử lý nên là:

1. Ghi lại operation ID hoặc request ID trước khi gửi lệnh.
2. Khi timeout, đánh dấu kết quả là `unknown` hoặc `pending_reconciliation`, không tự kết luận thất bại.
3. Truy vấn hệ thống đích theo operation ID, resource ID hoặc deployment ID.
4. Nếu thao tác đã hoàn tất, lấy kết quả hiện tại và tiếp tục bước xác minh.
5. Nếu chắc chắn chưa xảy ra, retry với cùng idempotency key.
6. Nếu trạng thái một phần hoặc không thể xác định, dừng tự động và chuyển cho người vận hành xử lý.

Không nên dùng việc runner không nhận được output làm bằng chứng rằng hệ thống đích chưa thay đổi. Với thao tác production, cần có API hoặc cơ chế đọc trạng thái để đối soát trước khi lặp.

## 7. Retry step nào và rerun từ đâu?

Chọn phạm vi chạy lại dựa trên dependency giữa các bước và side effect đã tạo ra.

Một job có thể gồm:

1. Checkout source.
2. Build artifact.
3. Chạy test.
4. Publish artifact.
5. Deploy staging.
6. Verify staging.
7. Chờ approval production.
8. Deploy production.
9. Verify production.

Nếu bước verify staging thất bại do endpoint test tạm thời timeout, có thể chạy lại bước verify sau khi xác nhận staging vẫn ở trạng thái đúng. Nếu bước build thất bại vì lỗi compile, retry cùng source thường không có ích. Nếu bước deploy production timeout, cần truy vấn deployment state trước khi chạy lại. Nếu source đã thay đổi sau lần build, không nên tái sử dụng approval gắn với artifact digest cũ cho artifact mới.

Trước rerun, hãy kiểm tra:

- Step nào đã thành công và output có còn hợp lệ không?
- Những step nào sẽ chạy lại theo cơ chế của nền tảng?
- Có step nào tạo side effect hoặc resource trùng không?
- Artifact/config revision có còn đúng với mục tiêu không?
- Approval, secret và quyền có còn hiệu lực không?
- Có execution khác đang chạy cùng môi trường hoặc cùng release không?

## 8. Retry và rerun migration dữ liệu

Migration thường là bước cần kiểm soát nghiêm ngặt vì có thể thay đổi schema hoặc dữ liệu. Không nên chạy lại một migration chỉ vì job báo timeout.

Trước khi retry migration, xác định:

- Migration có transaction nguyên tử hay có thể hoàn tất một phần?
- Migration tool có lưu version/checksum và trạng thái đã áp dụng không?
- Có checkpoint cho từng batch không?
- Script có idempotent hay đã kiểm tra điều kiện trước khi thay đổi?
- Có lock migration đang được giữ bởi execution khác không?
- Dữ liệu có bị ghi mới trong lúc migration chạy không?
- Có backup hoặc phương án phục hồi đã xác minh không?

Với migration chạy theo batch, cần lưu checkpoint và số bản ghi đã xử lý. Khi chạy lại, job tiếp tục từ checkpoint hoặc bỏ qua phần đã hoàn tất theo quy tắc an toàn. Với migration không thể chạy lại, hãy kiểm tra schema/data thực tế và migration history trước khi quyết định sửa trạng thái hoặc viết migration bù.

Không chỉnh sửa thủ công migration history chỉ để pipeline chuyển sang xanh nếu chưa xác minh database đang ở đúng trạng thái. Điều đó có thể khiến các môi trường khác nhau tin rằng cùng một migration đã chạy dù kết quả thực tế khác nhau.

## 9. Retry trong triển khai và rollout

Triển khai có thể tạo trạng thái một phần: một số replica đã cập nhật, một số còn phiên bản cũ; green đã nhận một phần traffic; migration đã chạy nhưng verification chưa hoàn tất.

Khi deploy thất bại:

1. Xác định desired state và actual state của workload.
2. Ghi artifact/config revision trên từng nhóm instance hoặc vùng.
3. Kiểm tra traffic routing, readiness và số lượng replica.
4. Xác định thao tác nào đã thành công và thao tác nào chưa chạy.
5. Kiểm tra migration, queue, job và side effect liên quan.
6. Chọn tiếp tục rollout, dừng, rollback hoặc roll-forward dựa trên trạng thái hiện tại.

Nếu công cụ triển khai dùng mô hình desired state, việc apply lại cùng manifest có thể hội tụ về trạng thái mong muốn. Tuy nhiên, hook, migration, notification hoặc lệnh shell kèm theo có thể không idempotent. Phải xem toàn bộ workflow chứ không chỉ lệnh deploy chính.

Không tăng số lần retry để ép rollout hoàn tất khi health check liên tục thất bại. Khi tín hiệu cho thấy lỗi thật, cần dừng rollout và giữ capacity còn hoạt động để điều tra.

## 10. Retry test và kiểm soát flaky test

Test có thể thất bại do lỗi sản phẩm hoặc do môi trường kiểm thử không ổn định. Flaky test là test có kết quả thay đổi giữa các lần chạy trong điều kiện đầu vào và code không thay đổi đáng kể.

Retry test có thể giúp phân biệt lỗi tạm thời, nhưng cũng có thể che giấu lỗi thật nếu pipeline đánh dấu pass khi một trong nhiều lần chạy thành công.

Nên áp dụng:

- Ghi tất cả attempt, không chỉ kết quả cuối.
- Giữ test fail ban đầu và log/trace của attempt đó.
- Phân biệt `passed_first_attempt` với `passed_after_retry`.
- Đặt retry budget nhỏ, chỉ cho loại test và lỗi đã được xác định.
- Không cho phép security, policy hoặc test dữ liệu sai được retry để bỏ qua kết quả fail.
- Theo dõi flaky rate và gán owner sửa test không ổn định.
- Với release gate quan trọng, quyết định pass/fail phải theo chính sách đã công bố.

Ví dụ, nếu integration test chỉ pass ở lần thứ ba sau hai lần timeout, pipeline nên ghi nhận sự kiện flaky/retry và có thể yêu cầu kiểm tra bổ sung thay vì báo một trạng thái `green` không có ngữ cảnh.

## 11. Concurrency, lock và chạy lại đồng thời

Hai execution cùng deploy một service hoặc chạy cùng migration có thể tranh chấp tài nguyên. Rerun thủ công trong khi execution cũ vẫn chạy có thể làm trạng thái khó dự đoán.

Các cơ chế kiểm soát gồm:

- **Concurrency group:** chỉ cho phép một execution cùng nhóm mục tiêu chạy tại một thời điểm, hoặc áp dụng chính sách hủy/đợi rõ ràng.
- **Environment lock:** khóa môi trường trong thời gian thao tác cần độc quyền.
- **Database advisory lock/migration lock:** ngăn hai migration cùng thay đổi schema.
- **Lease/leader election:** bảo đảm chỉ một worker thực hiện nhiệm vụ độc quyền.
- **Optimistic concurrency:** phát hiện trạng thái đã đổi kể từ khi execution đọc ban đầu.
- **Cancellation policy:** quy định execution mới có được hủy execution cũ hay phải chờ.

Lock cần có timeout, owner và cơ chế giải phóng khi runner chết. Không nên để lock vô thời hạn hoặc xóa lock thủ công khi chưa xác minh process sở hữu đã dừng. Nếu một execution bị cancel giữa chừng, cần kiểm tra side effect trước khi khởi chạy execution khác.

## 12. Approval là quyết định có phạm vi

Approval cho phép một hành động trong một phạm vi xác định. Nó không phải sự chấp thuận chung cho mọi lần chạy lại sau đó.

Một approval record nên gắn với:

- Service và release/deployment ID.
- Artifact digest hoặc phiên bản chính xác được xem xét.
- Môi trường, region, cluster hoặc phạm vi resource.
- Loại hành động được phép: deploy, migration, traffic switch, rollback hoặc thao tác phá hủy.
- Người/role phê duyệt và thời điểm.
- Điều kiện, giới hạn hoặc ngoại lệ đi kèm.
- Thời hạn hiệu lực hoặc điều kiện khiến approval hết hiệu lực.

Nếu artifact digest, config revision, migration plan hoặc phạm vi môi trường thay đổi đáng kể, cần đánh giá lại approval. Một phê duyệt cho staging không tự động cho phép production. Một phê duyệt cho deploy phiên bản mới cũng không nhất thiết bao gồm migration phá hủy hoặc xóa resource.

## 13. Phân định trách nhiệm khi pipeline có lỗi

Trách nhiệm nên rõ theo vai trò và mức độ tác động. Một nhóm có thể gộp nhiều vai trò trong tổ chức nhỏ, nhưng quyết định và hành động vẫn cần được ghi nhận.

| Vai trò | Trách nhiệm chính |
|---|---|
| Người sở hữu thay đổi | Mô tả thay đổi, đánh giá rủi ro, chuẩn bị test và phương án phục hồi |
| Người duy trì pipeline | Thiết kế retry policy, execution state, log và cơ chế rerun an toàn |
| Người thực hiện release | Theo dõi rollout, xác minh trạng thái và ghi nhận ngoại lệ |
| Người phê duyệt | Đánh giá bằng chứng và cho phép hành động trong phạm vi được giao |
| Service owner | Chịu trách nhiệm về SLO, tác động nghiệp vụ và quyết định vận hành theo quy trình |
| On-call/SRE | Điều tra tín hiệu runtime, phối hợp containment và phục hồi khi có incident |
| Data owner/DBA | Đánh giá migration, tính toàn vẹn dữ liệu, backup/restore và khả năng rollback |

Người phê duyệt không nhất thiết là người chạy lệnh. Người chạy lệnh phải tuân thủ phạm vi đã được duyệt và ghi nhận hành động thực tế. Khi lỗi xảy ra, cần xác định ai có quyền dừng pipeline, ai có quyền rollback và ai quyết định tiếp tục trong điều kiện ngoại lệ.

## 14. Xử lý lỗi cần approval bổ sung

Một execution có thể bắt đầu theo kế hoạch nhưng gặp tình huống nằm ngoài phạm vi phê duyệt ban đầu. Ví dụ, deploy cần thêm quyền, migration preview cho thấy có thao tác xóa dữ liệu ngoài dự kiến hoặc rollback cần chuyển traffic sang vùng khác.

Trong trường hợp này:

1. Dừng trước bước có tác động chưa được phê duyệt.
2. Ghi trạng thái hiện tại và các bước đã thực hiện.
3. Tạo bằng chứng mới: plan, diff, phạm vi tác động, dữ liệu liên quan và phương án phục hồi.
4. Xác định đúng owner/role có quyền quyết định.
5. Xin approval cho hành động và phạm vi mới; liên kết approval với execution đang xử lý hoặc execution tiếp theo.
6. Chỉ tiếp tục khi điều kiện phê duyệt được đáp ứng.
7. Ghi kết quả và mọi sai khác so với kế hoạch ban đầu.

Không nên tái sử dụng một approval cũ sau khi thay đổi artifact, target hoặc thao tác chỉ vì pipeline có cùng tên. Cũng không nên mở rộng quyền của service account để vượt qua lỗi quyền mà không có review.

## 15. Hủy execution và xử lý trạng thái một phần

Cancel không đồng nghĩa với rollback. Hủy workflow thường chỉ yêu cầu runner ngừng thực hiện các bước tiếp theo; thao tác đã gửi tới hệ thống đích có thể vẫn tiếp tục.

Sau khi cancel:

- Xác định step đang chạy và liệu nó có hỗ trợ cancellation an toàn không.
- Truy vấn trạng thái hệ thống đích để biết thao tác đã hoàn tất hay còn tiến trình nền.
- Kiểm tra resource, replica, traffic, migration và message đã thay đổi.
- Thu thập log của attempt trước và lưu execution state.
- Giải phóng lock/lease đúng owner sau khi xác minh.
- Chỉ khởi chạy rerun khi đã xác định điểm tiếp tục và điều kiện idempotency.

Với rollout một phần, có thể cần tiếp tục hoàn tất rollout hoặc chủ động rollback các nhóm đã cập nhật. Không nên để một số instance mới chạy vô thời hạn mà không biết chúng đang nhận traffic hay ghi dữ liệu theo phiên bản nào.

## 16. Ví dụ: deploy timeout sau khi hệ thống đích đã cập nhật

Giả sử pipeline gọi API triển khai `orders-api:2.5.0` lên production. API đã cập nhật 6 trong 10 replica và bắt đầu rollout, nhưng runner timeout trước khi nhận kết quả. Job báo failed.

Một cách xử lý an toàn:

1. Không bấm rerun toàn bộ workflow ngay.
2. Dùng deployment ID hoặc operation ID đã ghi để truy vấn hệ thống đích.
3. Xác nhận trạng thái thực tế: 6 replica mới, 4 replica cũ; traffic đang được xử lý theo routing hiện tại.
4. Kiểm tra readiness, error rate, migration và tính tương thích dữ liệu.
5. Nếu rollout đang tiến triển bình thường, tiếp tục theo dõi hoặc gọi thao tác resume idempotent theo công cụ triển khai.
6. Nếu health check thất bại, dừng rollout và đánh giá rollback theo điều kiện dữ liệu.
7. Ghi execution mới hoặc attempt tiếp theo liên kết với deployment ban đầu, không tạo release không liên quan.
8. Cập nhật evidence với kết quả cuối và nguyên nhân runner timeout.

Trong ví dụ này, trạng thái job là failed nhưng trạng thái deployment không nhất thiết failed. Cần tách kết quả điều khiển pipeline khỏi trạng thái thực tế của hệ thống đích.

## 17. Ví dụ: retry job gửi thông báo có thể tạo side effect trùng

Giả sử pipeline gửi thông báo phát hành tới một hệ thống ticketing. Request đã được hệ thống nhận và tạo ticket, nhưng runner timeout trước khi nhận ticket ID. Nếu retry bằng request tạo mới, có thể xuất hiện hai ticket cho cùng release.

Giải pháp nên là:

- Tạo operation ID ổn định từ release ID và loại thông báo.
- Gửi operation ID như idempotency key nếu API hỗ trợ.
- Khi timeout, truy vấn ticket theo operation ID hoặc external reference.
- Nếu ticket đã tồn tại, lấy ID và ghi nhận thành công thay vì tạo mới.
- Nếu API không hỗ trợ idempotency hoặc truy vấn, chuyển trạng thái sang cần đối soát thủ công trước khi retry.

Ví dụ cho thấy một bước phụ trong pipeline cũng có side effect. Không nên chỉ bảo vệ deploy step mà bỏ qua notification, ticket, cleanup hoặc cập nhật inventory.

## 18. Theo dõi chất lượng retry và hiệu quả vận hành

Retry quá nhiều có thể che giấu vấn đề độ tin cậy. Cần theo dõi không chỉ tỷ lệ pipeline thành công cuối cùng mà cả số lần retry và nguyên nhân.

Các metric hữu ích:

- Retry count theo step, loại lỗi và service.
- Tỷ lệ thành công ở attempt đầu so với sau retry.
- Tỷ lệ rerun thủ công và lý do rerun.
- Số execution có trạng thái `unknown` hoặc cần reconciliation.
- Thời gian từ lỗi đầu tiên tới khi phục hồi.
- Số lần thao tác bị lặp hoặc tạo side effect trùng.
- Số approval bổ sung, approval hết hạn hoặc bị từ chối.
- Số lần rollout một phần và thời gian ở trạng thái một phần.
- Tỷ lệ flaky test và nhóm test có retry thường xuyên.

Dashboard nên cho biết retry đang giúp vượt qua lỗi transient hay chỉ trì hoãn việc phát hiện lỗi hệ thống. Một pipeline có tỷ lệ cuối cùng thành công 99% nhưng thường xuyên cần 5 lần retry có thể đang có vấn đề chất lượng hoặc hạ tầng.

## 19. Checklist trước khi bật retry hoặc cho phép rerun

**Phân loại lỗi và chính sách**

- [ ] Đã phân loại lỗi transient, cấu hình, logic, quyền và trạng thái không xác định.
- [ ] Có danh sách lỗi được retry và lỗi phải dừng ngay.
- [ ] Có max attempts, backoff, jitter, timeout và retry budget.
- [ ] Có cách tôn trọng `Retry-After` hoặc giới hạn từ dependency khi phù hợp.

**An toàn khi lặp**

- [ ] Step có idempotent hoặc có operation ID/idempotency key.
- [ ] Có thể truy vấn trạng thái hệ thống đích sau timeout.
- [ ] Có checkpoint và khả năng tiếp tục cho batch/migration dài.
- [ ] Đã xác định side effect, duplicate risk và cách compensation.
- [ ] Không có execution khác đang giữ lock hoặc thao tác cùng môi trường.

**Rerun và approval**

- [ ] Đã biết chính xác job/step nào sẽ chạy lại.
- [ ] Artifact, config, target và source revision còn đúng mục tiêu.
- [ ] Approval gắn với đúng artifact, môi trường và loại hành động.
- [ ] Thay đổi phạm vi hoặc plan đã được phê duyệt lại khi cần.
- [ ] Người dừng, người rollback và người phê duyệt được xác định.

**Evidence và xác minh**

- [ ] Mỗi attempt có execution/attempt ID và lý do retry.
- [ ] Log ghi trạng thái trước/sau và kết quả hệ thống đích.
- [ ] Partial success, timeout, cancel và unknown state được phân biệt.
- [ ] Có kiểm tra sau rerun để xác nhận trạng thái thực tế.
- [ ] Retry rate và flaky behavior được theo dõi để xử lý nguyên nhân gốc.

## 20. Những sai lầm thường gặp

- **Retry mọi lỗi:** lỗi cấu hình hoặc logic lặp lại chỉ tiêu tốn tài nguyên và làm chậm điều tra.
- **Retry ngay lập tức:** nhiều job có thể tạo retry storm lên dependency đang phục hồi.
- **Không giới hạn số lần thử:** pipeline chờ vô hạn và che giấu sự cố kéo dài.
- **Cho rằng timeout nghĩa là thao tác chưa xảy ra:** hệ thống đích có thể đã hoàn tất nhưng phản hồi bị mất.
- **Rerun toàn bộ workflow để sửa một step:** build, deploy hoặc notification có thể bị lặp.
- **Không thiết kế idempotency:** tạo resource, migration hoặc giao dịch trùng khi retry.
- **Coi cancel là rollback:** các thao tác đã gửi có thể vẫn tiếp tục ở hệ thống đích.
- **Giữ approval sau khi artifact thay đổi:** người phê duyệt đã xem xét một nội dung khác với nội dung sẽ triển khai.
- **Cho phép approval chung chung:** không rõ môi trường, phạm vi resource hoặc loại hành động được phép.
- **Chỉ xem trạng thái pipeline:** bỏ qua trạng thái runtime và dữ liệu đã thay đổi một phần.
- **Retry test để đạt màu xanh:** che giấu flaky test và lỗi sản phẩm.
- **Không ghi nhận người quyết định:** khó truy vết trách nhiệm khi phải dừng, tiếp tục hoặc rollback.

Retry và rerun cần dựa trên loại lỗi, trạng thái thực tế và khả năng lặp an toàn của từng bước. Hãy giới hạn số lần thử, dùng backoff có jitter, xác minh trạng thái sau timeout, gắn approval với đúng artifact và phạm vi, đồng thời lưu evidence cho từng attempt. Khi một bước có thể tạo tác động không thể lặp, pipeline phải đối soát trước khi thử lại; khi lỗi vượt ngoài phạm vi được duyệt, cần dừng và chuyển quyết định tới đúng owner. Cách quản lý này giúp CI/CD phục hồi khỏi lỗi tạm thời mà không biến một lần chạy lại thành sự cố mới.
