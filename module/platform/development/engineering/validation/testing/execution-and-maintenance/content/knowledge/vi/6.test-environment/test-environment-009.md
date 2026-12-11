# Dọn môi trường sau khi chạy thành công, thất bại hoặc bị hủy

Một lần chạy kiểm thử chưa kết thúc khi test runner trả về kết quả. Trong quá trình chạy, pipeline có thể tạo container, namespace, máy ảo, database tạm, dữ liệu fixture, tài khoản, token, network rule và các tài nguyên quan sát. Những tài nguyên này cần được thu hồi đúng cách sau khi hoàn tất để tránh rò rỉ dữ liệu, credential, chi phí và tài nguyên dùng chung.

Dọn môi trường (environment cleanup hoặc teardown) là một phần của vòng đời kiểm thử. Quy trình cần xử lý được cả ba tình huống: chạy thành công, chạy thất bại và bị hủy giữa chừng. Cleanup tốt phải có thể chạy lại an toàn, chỉ tác động đến tài nguyên thuộc lần chạy, giữ lại bằng chứng cần thiết và báo cáo rõ phần nào đã xóa hoặc còn sót.

Trong vận hành kiểm thử, cần phối hợp cleanup với việc thu thập báo cáo, lưu bằng chứng, quản lý defect, retry và điều tra lỗi. Nếu xóa môi trường quá sớm, nhóm có thể mất dữ liệu cần để tái hiện lỗi; nếu giữ mọi thứ vô thời hạn, môi trường sẽ tích tụ và gây xung đột cho các lần chạy sau.

## 1. Mục tiêu và nguyên tắc cleanup

Cleanup nhằm đưa môi trường về trạng thái đã quy định sau một lần chạy, đồng thời giữ lại những thông tin cần cho truy vết. Các mục tiêu chính:

- **Giải phóng tài nguyên:** thu hồi compute, container, volume, namespace, database tạm và tài nguyên mạng không còn cần thiết.
- **Bảo vệ dữ liệu:** xóa hoặc cô lập dữ liệu kiểm thử theo chính sách lưu trữ, tránh để lại dữ liệu nhạy cảm.
- **Thu hồi danh tính:** vô hiệu hóa token, credential, tài khoản và quyền tạm thời.
- **Giữ bằng chứng:** lưu báo cáo, log, trace và artifact cần thiết trước khi xóa môi trường.
- **Khôi phục khả năng sử dụng:** trả lại tài nguyên dùng chung về trạng thái sạch, có thể phục vụ lần chạy kế tiếp.
- **Truy vết:** ghi lại tài nguyên đã tạo, thao tác cleanup, kết quả và phần chưa xử lý được.

Một quy trình cleanup an toàn cần tuân thủ các nguyên tắc:

1. **Có phạm vi rõ:** mọi tài nguyên tạm phải gắn với Environment ID, Run ID hoặc namespace duy nhất.
2. **Có thể lặp lại:** chạy cleanup nhiều lần không gây lỗi ngoài dự kiến hoặc xóa nhầm tài nguyên khác.
3. **Có thứ tự:** thu thập bằng chứng và xử lý phụ thuộc trước khi xóa tài nguyên nền.
4. **Có bảo vệ:** không xóa môi trường dùng chung, dữ liệu lâu dài hoặc tài nguyên ngoài phạm vi được cấp.
5. **Có thời hạn:** tài nguyên được giữ lại để điều tra phải có owner, lý do và expiry.
6. **Có kiểm chứng:** không coi cleanup thành công chỉ vì job đã chạy; cần xác minh tài nguyên thực sự đã được thu hồi.
7. **Có báo cáo:** phân biệt cleanup thành công, một phần, thất bại và bị bỏ qua có chủ đích.

Cleanup là một bước vận hành có kết quả riêng. Trạng thái test PASS không chứng minh môi trường đã được dọn; ngược lại, cleanup thất bại không làm thay đổi kết quả thực thi của test case nhưng phải được ghi nhận như một vấn đề vận hành.

## 2. Phân loại tài nguyên cần dọn

Trước khi thiết kế cleanup, lập danh mục tài nguyên mà test run có thể tạo hoặc thay đổi. Mỗi loại có vòng đời và cách thu hồi khác nhau.

| Nhóm tài nguyên | Ví dụ | Cách xử lý thường dùng |
|---|---|---|
| Compute | VM, pod, container, runner, serverless job | Dừng và xóa instance thuộc run |
| Network | Load balancer, IP tạm, security rule, DNS record | Gỡ cấu hình hoặc thu hồi tài nguyên tạm |
| Storage | Volume, object tạm, cache, workspace | Xóa theo namespace và chính sách lưu trữ |
| Database | Database/schema tạm, bảng fixture, bản ghi test | Drop database/schema riêng hoặc cleanup theo Run ID |
| Dịch vụ phụ thuộc | Queue, topic, bucket, service container | Xóa hoặc reset tài nguyên đã tạo cho run |
| Danh tính | Token, service account tạm, role binding | Thu hồi token, quyền và danh tính tạm |
| Ứng dụng | Deployment, release tạm, feature flag | Gỡ deployment hoặc khôi phục cấu hình đã lưu |
| Dữ liệu kiểm thử | Fixture, file upload, giao dịch giả lập | Xóa, reset hoặc giữ theo chính sách |
| Quan sát | Log stream, dashboard tạm, trace và metric | Lưu bằng chứng cần thiết, sau đó áp dụng retention |
| Công cụ chạy | Browser session, process, port forward, local container | Đóng session và giải phóng tiến trình |

Không phải mọi tài nguyên được test sử dụng đều thuộc quyền sở hữu của test run. Ví dụ, database dùng chung hoặc message broker của đội nền tảng có thể chỉ là dependency. Cleanup chỉ được reset phần dữ liệu hoặc namespace được cấp cho run; không được xóa dịch vụ nền dùng chung.

Nên phân loại tài nguyên thành ba nhóm:

- **Ephemeral:** tạo riêng cho một lần chạy và có thể xóa sau khi kết thúc.
- **Shared but isolated:** dịch vụ dùng chung nhưng có namespace, tenant, schema hoặc prefix riêng cho từng run.
- **Persistent:** tài nguyên được quản lý lâu dài, chẳng hạn môi trường staging hoặc kho artifact. Cleanup chỉ thu hồi phần tạm hoặc khôi phục trạng thái đã thay đổi.

## 3. Gắn định danh và quyền sở hữu cho tài nguyên

Cleanup đáng tin cậy bắt đầu từ lúc provisioning. Nếu tài nguyên không có định danh và owner, sau này rất khó biết tài nguyên nào thuộc lần chạy nào.

Mỗi tài nguyên tạm nên có metadata tối thiểu:

| Thuộc tính | Mục đích |
|---|---|
| Environment ID | Định danh môi trường |
| Run ID | Liên kết với lần chạy kiểm thử |
| Build hoặc commit | Xác định phiên bản đã tạo tài nguyên |
| Owner | Nhóm hoặc hệ thống chịu trách nhiệm |
| Purpose | Pull request, nightly, release hoặc điều tra |
| Created at | Thời điểm tạo |
| Expires at / TTL | Thời hạn tối đa được giữ |
| Cleanup policy | Xóa ngay, giữ bằng chứng hay chờ xử lý |
| Resource type | Namespace, database, VM, bucket, v.v. |

Ví dụ label cho tài nguyên:

~~~yaml
metadata:
  labels:
    managed-by: test-environment-pipeline
    environment-id: env-pr-482
    run-id: run-2026-0412-03
    owner: validation-team
    purpose: pull-request
    expires-at: "2026-04-12T18:00:00Z"
~~~

Các giá trị trong ví dụ chỉ minh họa. Tên label và cách lưu thời hạn phải tuân theo nền tảng triển khai. Nếu hệ thống không hỗ trợ label trên mọi tài nguyên, lưu inventory ánh xạ Environment ID với resource ID ở một nơi có thể truy cập khi cleanup.

Không dựa duy nhất vào tên tài nguyên để xác định quyền xóa. Tên có thể trùng hoặc bị tái sử dụng. Cleanup nên kiểm tra cả loại tài nguyên, owner, Environment ID và phạm vi project/account trước khi thao tác.

## 4. Thiết kế vòng đời môi trường

Một môi trường kiểm thử có thể đi qua các trạng thái:

~~~text
REQUESTED
    |
    v
PROVISIONING
    |
    v
READY
    |
    v
RUNNING
    |
    v
COLLECTING_EVIDENCE
    |
    v
CLEANING
    |
    v
CLEANED
~~~

Nếu có lỗi hoặc hủy, môi trường đi vào nhánh xử lý tương ứng:

~~~text
PROVISIONING / READY / RUNNING
          |             |
        FAILED       CANCELLED
          |             |
          v             v
   PRESERVE OR      COLLECT AVAILABLE
   COLLECT DATA       EVIDENCE
          |             |
          +------v------+
                 |
                 v
              CLEANING
                 |
          +------+------+
          |             |
          v             v
       CLEANED      CLEANUP_FAILED
~~~

Các trạng thái cần có định nghĩa rõ:

- **READY:** môi trường đã vượt qua readiness check.
- **RUNNING:** test đang sử dụng môi trường.
- **COLLECTING_EVIDENCE:** kết quả và artifact đang được lưu.
- **CLEANING:** các bước thu hồi đang được thực hiện.
- **CLEANED:** tất cả tài nguyên thuộc phạm vi cleanup đã được xác minh thu hồi hoặc xử lý.
- **CLEANUP_PARTIAL:** một số tài nguyên đã dọn, một số còn tồn tại.
- **CLEANUP_FAILED:** cleanup không thể hoàn tất và cần xử lý.
- **PRESERVED:** môi trường được giữ lại có chủ đích để điều tra, có owner và thời hạn.

Không chuyển sang CLEANED nếu vẫn còn tài nguyên bắt buộc phải xóa mà chưa được xác minh. Nếu một dependency dùng chung được giữ lại theo thiết kế, nó không phải tài nguyên cleanup còn sót; cần phân biệt rõ trong inventory.

## 5. Thứ tự cleanup

Thứ tự dọn phụ thuộc vào kiến trúc, nhưng thường cần bảo toàn bằng chứng trước khi xóa tài nguyên tạo ra bằng chứng đó.

Một thứ tự tham khảo:

1. Ngừng tạo công việc mới và ngăn test tiếp tục sử dụng môi trường.
2. Chờ các test đang chạy dừng hoặc kết thúc theo chính sách timeout.
3. Thu thập báo cáo, log, trace, screenshot, dữ liệu chẩn đoán và trạng thái cuối.
4. Đóng session, process, port-forward và kết nối tạm.
5. Thu hồi token, credential, role binding và quyền tạm.
6. Dừng hoặc xóa deployment, container và tài nguyên compute.
7. Xóa database/schema, fixture và dữ liệu tạm theo chính sách.
8. Thu hồi volume, bucket, IP, load balancer và tài nguyên mạng tạm.
9. Xác minh không còn tài nguyên thuộc run.
10. Ghi cleanup report và trạng thái cuối.

Một số hệ thống cần thứ tự khác. Ví dụ, database phải còn hoạt động trong lúc test runner xuất báo cáo hoặc thu thập truy vấn chẩn đoán; vì vậy không xóa database trước bước evidence collection. Nếu tài nguyên có quan hệ phụ thuộc, xóa thành phần phụ thuộc trước thành phần nền.

Cleanup nên tách thành các bước nhỏ, mỗi bước có trạng thái và kết quả riêng. Nếu bước xóa container thất bại, pipeline vẫn có thể tiếp tục thu hồi token hoặc tài nguyên độc lập khác, miễn là việc tiếp tục không gây mất dữ liệu cần thiết.

## 6. Dọn sau khi chạy thành công

Khi test hoàn tất và kết quả đã được xác định, cleanup thường có thể tự động thực hiện theo chính sách của môi trường tạm.

Trình tự đề xuất:

- Chốt trạng thái test và số liệu tổng hợp.
- Lưu báo cáo, log và artifact cần giữ.
- Xác minh artifact đã tải lên kho lưu trữ và có thể mở.
- Ghi lại Environment ID, Run ID, commit, dataset version và cấu hình.
- Thu hồi token hoặc credential tạm.
- Xóa tài nguyên ephemeral và dữ liệu thuộc run.
- Xác minh trạng thái tài nguyên sau cleanup.
- Ghi cleanup report và kết thúc pipeline.

Không xóa artifact trước khi xác nhận upload thành công. Nếu kho artifact không truy cập được, cần retry có giới hạn hoặc giữ môi trường theo chính sách để tránh mất bằng chứng. Báo cáo nên tách trạng thái test với trạng thái cleanup, ví dụ:

| Hạng mục | Trạng thái |
|---|---|
| Test execution | PASS |
| Evidence upload | PASS |
| Credential revocation | PASS |
| Ephemeral resource cleanup | PASS |
| Cleanup verification | PASS |

Nếu test PASS nhưng cleanup thất bại, kết quả kiểm thử vẫn là PASS; lần chạy tổng thể có thể được đánh dấu cần xử lý vận hành. Không nên che cleanup failure bằng màu xanh chung của pipeline.

## 7. Dọn sau khi chạy thất bại

Khi test FAIL, cần xác định phần nào phải giữ lại để điều tra và phần nào vẫn có thể dọn an toàn.

Trước khi cleanup:

1. Lưu test report và trạng thái từng test case.
2. Thu thập log ứng dụng, runner, database và dịch vụ phụ thuộc.
3. Lưu trace, correlation ID, request/response đã loại bỏ dữ liệu nhạy cảm và ảnh chụp cần thiết.
4. Ghi build, commit, cấu hình, dataset version và Environment ID.
5. Xác định defect đã tồn tại hay cần tạo mới.
6. Áp dụng chính sách giữ hoặc xóa môi trường.

Có hai lựa chọn phổ biến:

- **Cleanup ngay sau khi lưu bằng chứng:** phù hợp khi artifact đã đủ để tái hiện lỗi và môi trường tạm có chi phí cao.
- **Preserve for investigation:** giữ môi trường trong thời gian ngắn để nhóm có thể đăng nhập, xem trạng thái hoặc chạy lại test. Cần owner, lý do, quyền truy cập, thời điểm hết hạn và bước cleanup sau điều tra.

Không giữ toàn bộ môi trường chỉ vì có một test thất bại. Chỉ giữ tài nguyên cần thiết để tái hiện hoặc điều tra. Nếu giữ database hoặc namespace, vẫn có thể thu hồi token ngắn hạn, đóng runner và xóa tài nguyên không liên quan.

Khi hết thời hạn điều tra, hệ thống phải tiếp tục cleanup. Việc defect còn mở không tự động cho phép giữ môi trường vô thời hạn.

## 8. Dọn khi pipeline hoặc test bị hủy

Hủy có thể xảy ra do người dùng bấm Cancel, pipeline timeout, runner mất kết nối, máy chủ bị dừng hoặc hệ thống CI thu hồi worker. Đây là trường hợp khó vì tiến trình cleanup thông thường có thể không còn cơ hội chạy.

Thiết kế cần tính đến:

- **Graceful cancellation:** gửi tín hiệu dừng để test runner ngừng nhận test mới và hoàn tất thao tác an toàn đang chạy.
- **Cleanup hook:** cấu hình bước cuối được chạy cả khi test fail hoặc job bị hủy, trong giới hạn mà CI hỗ trợ.
- **External cleanup controller:** một job hoặc dịch vụ độc lập có thể tiếp tục dọn khi runner chính đã chết.
- **TTL:** mọi tài nguyên tạm có thời hạn hết hiệu lực ngay từ lúc tạo.
- **Orphan sweeper:** job định kỳ tìm tài nguyên hết hạn hoặc không còn Run ID hoạt động và xử lý theo chính sách.
- **Idempotent teardown:** cleanup có thể chạy lại sau khi bị ngắt giữa chừng.

Một bước cuối trong pipeline thường dùng điều kiện luôn chạy để thu thập artifact và cleanup:

~~~yaml
steps:
  - name: Run tests
    run: ./gradlew test

  - name: Upload test evidence
    if: always()
    run: ./scripts/upload-test-evidence.sh

  - name: Cleanup environment
    if: always()
    run: ./scripts/cleanup-test-environment.sh
~~~

Đây là ví dụ khái niệm theo cú pháp của một số CI workflow. Hành vi thực tế khi người dùng hủy job khác nhau theo nền tảng. Cần kiểm tra cơ chế cancellation và thời gian grace period của CI đang sử dụng; không giả định điều kiện always bảo đảm chạy khi runner bị mất hoặc bị kill ngay lập tức.

Khi nhận tín hiệu hủy, runner nên ngừng khởi chạy test mới, ghi trạng thái CANCELLED, lưu bằng chứng có thể lấy được và chuyển quyền cleanup cho controller nếu không thể hoàn tất trong thời gian cho phép.

## 9. Cleanup phải idempotent và có thể tiếp tục

Một thao tác cleanup idempotent có thể chạy nhiều lần mà không làm thay đổi kết quả ngoài dự kiến. Đây là yêu cầu quan trọng vì pipeline có thể retry cleanup, người vận hành có thể chạy lại thủ công hoặc controller có thể tiếp tục sau sự cố.

Ví dụ:

- Nếu container đã bị xóa, bước xóa container ghi nhận trạng thái absent và tiếp tục.
- Nếu namespace không tồn tại, cleanup coi đó là trạng thái đã đạt.
- Nếu token đã thu hồi, thao tác revoke lần nữa không làm toàn bộ cleanup thất bại.
- Nếu artifact đã được upload, bước upload không ghi đè bằng chứng cũ một cách âm thầm.
- Nếu một volume còn được gắn vào tài nguyên khác, cleanup dừng ở bước đó và báo rõ dependency thay vì cố xóa cưỡng bức.

Thiết kế cleanup theo các nguyên tắc:

1. Mỗi bước có đầu vào xác định và kết quả có thể kiểm tra.
2. Ghi trạng thái sau từng bước đã hoàn tất.
3. Kiểm tra tài nguyên tồn tại và quyền sở hữu trước khi xóa.
4. Xử lý trường hợp tài nguyên đã biến mất như một kết quả có thể chấp nhận.
5. Không bỏ qua lỗi thật như permission denied, dependency conflict hoặc timeout.
6. Cho phép tiếp tục từ bước chưa hoàn tất.
7. Lưu log có Run ID và resource ID để tránh nhầm lẫn giữa các lần chạy.

Không dùng một lệnh xóa tổng quát mà không kiểm tra scope. Idempotent không có nghĩa là thao tác xóa rộng trở nên an toàn; nó chỉ có nghĩa thao tác được thiết kế để chạy lại trong cùng phạm vi đã xác định.

## 10. Bảo vệ tài nguyên dùng chung

Một số môi trường được chia sẻ giữa nhiều test run. Cleanup cần chỉ xóa phần dữ liệu hoặc tài nguyên được cấp cho một run cụ thể.

Các phương án cô lập:

- Namespace riêng cho mỗi Run ID.
- Database hoặc schema riêng.
- Tenant hoặc account test riêng.
- Prefix riêng cho object storage và queue.
- Fixture có ID chứa run hoặc worker.
- Lease hoặc lock cho tài nguyên không thể chia sẻ đồng thời.

Trước khi xóa tài nguyên dùng chung, xác minh không còn run khác đang sử dụng. Nếu tài nguyên được cấp qua lease, cleanup chỉ thu hồi lease của chính run. Không xóa database, namespace hoặc bucket dùng chung chỉ vì tên của nó chứa từ test.

Nếu một run bị hủy mà không thể thu hồi lease, hệ thống cần thời hạn lease và controller thu hồi tự động sau khi xác minh owner và trạng thái sử dụng. Tránh xóa ngay khi mất heartbeat nếu có thể chỉ là sự cố mạng tạm thời.

## 11. Xử lý dữ liệu, artifact và bằng chứng

Cleanup cần phân biệt dữ liệu runtime với bằng chứng cần giữ.

| Thành phần | Hành động sau test | Lưu ý |
|---|---|---|
| Fixture tạm | Xóa hoặc reset | Chỉ tác động dữ liệu thuộc run |
| Database tạm | Drop hoặc giữ có thời hạn | Giữ nếu cần điều tra và được phê duyệt |
| Log và trace | Upload rồi áp dụng retention | Che credential và dữ liệu nhạy cảm |
| Screenshot/video | Lưu theo chính sách bằng chứng | Kiểm tra thông tin cá nhân hoặc secret |
| Test report | Giữ theo thời hạn của dự án | Liên kết Run ID, commit và test list |
| Dump database | Chỉ lưu khi có nhu cầu được duyệt | Mã hóa, giới hạn quyền và thời hạn |
| Artifact build | Theo retention của CI | Không xóa trước khi kết thúc điều tra |
| Secret và token | Thu hồi hoặc để hết hạn theo policy | Xác minh không còn quyền sử dụng |

Bằng chứng nên được upload trước khi xóa nguồn dữ liệu. Khi cần giữ database snapshot để tái hiện lỗi, phải có thời hạn và quyền truy cập hạn chế. Snapshot cũng có thể chứa dữ liệu nhạy cảm, vì vậy áp dụng mã hóa, masking và retention giống dữ liệu kiểm thử.

Nếu upload bằng chứng thất bại, ghi rõ artifact nào chưa được lưu. Có thể retry với giới hạn hoặc chuyển môi trường sang PRESERVED nếu chính sách cho phép. Không đánh dấu cleanup hoàn tất khi dữ liệu cần giữ đã bị xóa mà chưa có bản lưu hợp lệ.

## 12. Thu hồi credential và quyền tạm thời

Môi trường có thể tạo token, client secret, certificate, database user hoặc role binding riêng. Khi cleanup, cần thu hồi những credential này để không còn khả năng truy cập sau khi tài nguyên bị xóa.

Danh sách cần rà soát:

- Access token và refresh token được cấp cho test run.
- Service account hoặc client identity chỉ dùng cho môi trường tạm.
- Database user, password hoặc certificate tạm.
- Role binding, policy attachment và quyền truy cập vào bucket.
- SSH key, session, port-forward hoặc browser session.
- Secret được tạo riêng cho namespace hoặc run.

Thứ tự thu hồi cần tính đến nhu cầu cleanup. Ví dụ, tài khoản database có thể cần để xóa schema; vì vậy thu hồi sau bước cleanup database. Ngược lại, token ứng dụng không còn cần cho điều tra có thể được revoke ngay sau khi evidence collection hoàn tất.

Ghi lại credential alias hoặc ID đã thu hồi, thời điểm và kết quả. Không ghi giá trị secret vào cleanup report. Nếu không thể thu hồi vì identity provider không sẵn sàng, đánh dấu CLEANUP_PARTIAL hoặc CLEANUP_FAILED và tạo tác vụ tiếp tục; không coi việc tài nguyên ứng dụng đã xóa là bằng chứng token cũng đã bị vô hiệu hóa.

## 13. Xử lý lỗi trong quá trình cleanup

Cleanup cũng có thể thất bại. Các nguyên nhân phổ biến:

| Dấu hiệu | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Permission denied | Job cleanup thiếu quyền hoặc role đã bị thu hồi sớm | Dùng danh tính cleanup có scope phù hợp và kiểm tra thứ tự revoke |
| Resource still in use | Còn volume mount, connection, lock hoặc dependency | Xác định dependency, giải phóng rồi thử lại |
| Timeout | API nền tảng chậm hoặc tài nguyên chưa chuyển trạng thái | Retry có giới hạn và kiểm tra trạng thái trước mỗi lần |
| Resource not found | Tài nguyên đã được xóa trước đó | Xác minh scope và ghi nhận absent nếu đúng owner |
| State lock conflict | Một pipeline khác đang thay đổi cùng state | Chờ lock hoặc điều phối theo owner; không xóa lock tùy tiện |
| Evidence upload failed | Kho artifact hoặc network không sẵn sàng | Retry, giữ nguồn bằng chứng theo policy |
| Partial deletion | Một số tài nguyên đã xóa, một số còn lại | Tiếp tục từ inventory và trạng thái từng bước |
| Orphan resource | Pipeline mất trước khi ghi cleanup | Dùng TTL và orphan sweeper để phát hiện |

Không retry vô hạn. Mỗi bước cần số lần thử, backoff và giới hạn thời gian. Sau khi vượt ngưỡng, lưu lỗi và chuyển trạng thái để người phụ trách xử lý.

Cleanup report cần phân biệt:

- **CLEANED:** tất cả tài nguyên trong phạm vi đã được xử lý và xác minh.
- **CLEANUP_PARTIAL:** một số bước thành công, còn tài nguyên hoặc quyền chưa thu hồi.
- **CLEANUP_FAILED:** không thể tiếp tục cleanup an toàn.
- **PRESERVED:** giữ lại theo quyết định có chủ đích.
- **SKIPPED_BY_POLICY:** không thực hiện vì tài nguyên được xác định là shared hoặc persistent và không thuộc scope cleanup.

## 14. Orphan cleanup và TTL sweeper

Orphan resource là tài nguyên tạm còn tồn tại sau khi run đã kết thúc hoặc bị mất mà không có cleanup hoàn chỉnh. Orphan có thể tích tụ khi runner bị kill, pipeline bị hủy, webhook không chạy hoặc thao tác xóa bị timeout.

Một TTL sweeper có thể chạy định kỳ để:

1. Liệt kê tài nguyên có label do test pipeline quản lý.
2. Lọc các tài nguyên đã quá hạn TTL.
3. Kiểm tra Run ID hoặc Environment ID còn hoạt động không.
4. Kiểm tra owner, purpose và loại tài nguyên.
5. Bỏ qua tài nguyên persistent hoặc đã được đánh dấu preserve hợp lệ.
6. Xác minh không còn consumer hoặc lease đang hoạt động.
7. Tạo plan cleanup hoặc thực hiện theo chính sách đã phê duyệt.
8. Ghi kết quả, lỗi và resource ID còn sót.

Không xóa chỉ dựa trên thời gian tạo. Một môi trường có thể đang được giữ để điều tra hoặc chạy release dài. Sweeper phải kiểm tra trạng thái và nhãn preserve, expiry được gia hạn có kiểm soát, cùng thông tin owner.

Với tài nguyên không có label hoặc inventory, không tự động xóa dựa trên suy đoán tên. Đưa vào danh sách cần xác minh thủ công hoặc cải thiện bước provisioning để những lần sau đều có metadata đầy đủ.

## 15. Cleanup trong CI/CD

Pipeline nên có bước cleanup riêng và báo cáo trạng thái độc lập với test execution. Một luồng tổng quát:

~~~text
Provision environment
        |
        v
Run preflight and tests
        |
        v
Collect test results
        |
        v
Upload evidence
        |
        v
Decide preserve or cleanup
        |
        v
Revoke temporary access
        |
        v
Delete run-scoped resources
        |
        v
Verify no owned resources remain
        |
        v
Publish cleanup report
~~~

Một số điểm cần cấu hình:

- Bước cleanup được chạy sau PASS và FAIL.
- Khi CANCELLED, cleanup được tiếp tục bởi hook, controller hoặc sweeper nếu runner không còn hoạt động.
- Evidence upload hoàn tất trước khi xóa nguồn.
- Cleanup có timeout riêng, không dùng timeout của test suite.
- Lỗi cleanup không ghi đè trạng thái test case.
- Tài nguyên được gắn owner, Run ID và TTL ngay khi provisioning.
- Có đường chạy tiếp tục cleanup từ inventory sau khi pipeline retry.
- Job cleanup có danh tính đủ quyền nhưng chỉ giới hạn trong phạm vi tài nguyên được giao.

Trong pipeline nhiều stage, cleanup cần được đặt ở tầng có thể chạy sau khi các stage phụ thuộc kết thúc. Nếu môi trường được tạo ở job này nhưng test chạy ở job khác, thông tin Environment ID và quyền cleanup phải được truyền an toàn qua artifact hoặc metadata của pipeline.

## 16. Ví dụ chính sách cleanup theo kết quả

Giả sử một suite API chạy trên môi trường ephemeral gồm namespace, database schema, service deployment và token tạm. Chính sách có thể là:

| Kết quả test | Evidence | Môi trường | Credential | Hành động cuối |
|---|---|---|---|---|
| PASS | Upload báo cáo và log | Xóa ngay | Thu hồi | Xác minh CLEANED |
| FAIL có bằng chứng đủ | Upload report, log, trace | Xóa theo policy | Thu hồi | Liên kết defect và CLEANED |
| FAIL cần tái hiện | Upload bằng chứng hiện có | Giữ có thời hạn | Thu hồi hoặc cấp lại credential điều tra giới hạn | PRESERVED, có owner và expiry |
| CANCELLED | Upload dữ liệu có thể thu thập | Cleanup theo controller/TTL | Thu hồi | CLEANED hoặc CLEANUP_PARTIAL |
| Provisioning thất bại | Lưu log provisioning | Xóa tài nguyên đã tạo một phần | Thu hồi credential đã cấp | Xác minh không còn orphan |
| Evidence upload thất bại | Retry hoặc lưu nguồn tạm | Giữ đến khi lưu được hoặc hết thời hạn policy | Giữ quyền tối thiểu cần thiết | BLOCKED/PRESERVED có thời hạn |

Bảng này là ví dụ. Chính sách thực tế cần xét mức độ nhạy cảm, chi phí, khả năng tái hiện và thời gian lưu bằng chứng của dự án.

## 17. Mẫu cleanup report

Một báo cáo cleanup nên cho biết run nào được dọn, tài nguyên nào đã xử lý và những gì còn lại.

~~~markdown
# Environment cleanup report

## Run context
- Run ID:
- Environment ID:
- Commit / build:
- Test result: PASS / FAIL / CANCELLED / BLOCKED
- Cleanup started at:
- Cleanup completed at:
- Cleanup owner:

## Evidence
- Test report:
- Log / trace:
- Artifact upload status:
- Evidence retention policy:

## Resource inventory
| Resource ID | Type | Owner / Run ID | Action | Result |
|---|---|---|---|---|

## Credential and access
| Credential alias / identity | Action | Result | Timestamp |
|---|---|---|---|

## Cleanup verification
- Ephemeral compute:
- Namespace / database:
- Storage / network:
- Temporary access:
- Remaining resources:

## Final state
- CLEANED / CLEANUP_PARTIAL / CLEANUP_FAILED / PRESERVED
- Resources retained and reason:
- Owner:
- Expiry:
- Follow-up action:
~~~

Báo cáo không được chứa secret, token hoặc dữ liệu cá nhân không cần thiết. Resource ID và alias có thể được lưu để truy vết, nhưng chỉ người có quyền phù hợp mới được truy cập chi tiết.

## 18. Checklist trước khi đóng một lần chạy

~~~markdown
# Environment cleanup checklist

## Trước khi dọn
- [ ] Test execution đã có trạng thái cuối hoặc CANCELLED
- [ ] Run ID và Environment ID đã được xác nhận
- [ ] Test report và bằng chứng cần giữ đã được thu thập
- [ ] Artifact đã upload và có thể truy cập
- [ ] Chính sách preserve/cleanup đã được áp dụng

## Thu hồi
- [ ] Runner, process và session tạm đã dừng
- [ ] Token, credential và quyền tạm đã được thu hồi
- [ ] Deployment, container và compute thuộc run đã được xử lý
- [ ] Database/schema và fixture thuộc run đã được xử lý
- [ ] Storage, network và dependency tạm đã được xử lý

## Kiểm chứng
- [ ] Mỗi resource ID có kết quả cleanup
- [ ] Không còn tài nguyên thuộc run ngoài danh sách preserve
- [ ] Không còn credential tạm có thể sử dụng ngoài policy
- [ ] Shared/persistent resource được giữ nguyên
- [ ] Orphan hoặc lỗi cleanup đã có owner và follow-up

## Báo cáo
- [ ] Cleanup report liên kết Run ID và Environment ID
- [ ] Trạng thái test tách biệt với trạng thái cleanup
- [ ] Tài nguyên được giữ lại có lý do, owner và expiry
- [ ] Log cleanup không chứa secret
- [ ] Trạng thái cuối được ghi nhận trong pipeline
~~~

Checklist cần được điều chỉnh theo loại môi trường. Ví dụ, môi trường dùng chung không được yêu cầu xóa toàn bộ database; thay vào đó, cần xác minh namespace hoặc dữ liệu thuộc run đã được reset.

## 19. Duy trì chất lượng quy trình cleanup

Cleanup cần được kiểm tra và bảo trì giống các bước provisioning và test execution. Các chỉ số vận hành có thể gồm:

- Tỷ lệ cleanup thành công trên tổng số run kết thúc.
- Số lượng và tuổi của orphan resource.
- Thời gian trung bình từ lúc test kết thúc đến khi tài nguyên được thu hồi.
- Tỷ lệ cleanup partial hoặc failed theo loại tài nguyên.
- Chi phí tài nguyên tồn đọng.
- Số lần phải giữ môi trường để điều tra và thời gian giữ thực tế.
- Tỷ lệ credential tạm được thu hồi đúng hạn.
- Tỷ lệ artifact upload thành công trước khi cleanup.
- Số lỗi do cleanup tác động nhầm đến tài nguyên shared hoặc persistent.

Định kỳ diễn tập các tình huống: test PASS, test FAIL, hủy trong lúc provisioning, hủy khi test đang chạy, runner mất kết nối, upload artifact thất bại và cleanup bị permission denied. Kiểm tra xem controller hoặc TTL sweeper có thể tiếp tục công việc hay không.

Khi thay đổi kiến trúc môi trường, cần cập nhật inventory, thứ tự xóa, quyền cleanup và chính sách lưu giữ. Khi thêm loại tài nguyên mới, bước provisioning phải đăng ký resource ID và metadata để teardown biết cách xử lý. Không để tài nguyên mới xuất hiện mà không có quy tắc vòng đời.

## 20. Nguyên tắc cần giữ

Một lần chạy kiểm thử chỉ được đóng khi nhóm biết kết quả test, bằng chứng đã lưu ở đâu, tài nguyên nào đã được thu hồi và phần nào còn tồn tại theo quyết định có chủ đích. Cleanup cần xử lý được thành công, thất bại và hủy; có thể chạy lại; bảo vệ tài nguyên dùng chung; thu hồi credential; và có cơ chế tiếp tục khi runner bị gián đoạn.

Chuỗi vận hành cần được giữ là: **kết thúc test → thu thập bằng chứng → quyết định giữ hay xóa → thu hồi quyền → dọn tài nguyên theo scope → xác minh → báo cáo và xử lý orphan**. Khi cleanup được thiết kế ngay từ lúc tạo môi trường, nhóm có thể tái sử dụng hạ tầng an toàn, giảm chi phí và giữ được bằng chứng cần thiết để điều tra lỗi.

