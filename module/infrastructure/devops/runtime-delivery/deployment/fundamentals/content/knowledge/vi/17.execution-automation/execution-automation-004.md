# Tính lũy đẳng và điều kiện chạy lại từng bước

Pipeline triển khai thường gồm nhiều bước: tải artifact, kiểm tra cấu hình, chuẩn bị hạ tầng, chạy migration, cập nhật workload, chuyển traffic và xác minh sau phát hành. Một bước có thể thất bại vì timeout hoặc mất kết nối dù thao tác ở hệ thống đích đã hoàn tất. Nếu pipeline chạy lại toàn bộ mà không biết bước nào đã tạo tác động, nó có thể tạo tài nguyên trùng, gửi thông báo hai lần, ghi dữ liệu lặp hoặc thực hiện một thao tác không thể đảo ngược.

**Tính lũy đẳng (idempotency)** giúp một thao tác có thể được thực hiện lại mà trạng thái cuối vẫn tương đương với việc thực hiện một lần. Kết hợp với checkpoint, trạng thái bước và điều kiện chạy lại rõ ràng, tính lũy đẳng làm cho tự động hóa triển khai có khả năng phục hồi khi job bị gián đoạn. Đây là nền tảng quan trọng của **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, đặc biệt với CI/CD, migration, IaC và quy trình rollout nhiều bước.

## 1. Tại sao pipeline cần chạy lại an toàn?

Trong hệ thống phân tán, một pipeline không phải lúc nào cũng biết chắc thao tác ở hệ thống đích đã xảy ra hay chưa. Ví dụ, job gửi yêu cầu tạo release đến deployment API. Máy chủ đã tạo release nhưng phản hồi bị mất trên đường truyền. Pipeline nhận timeout và đánh dấu bước thất bại, dù release thực tế đã tồn tại.

Nếu chạy lại lệnh tạo release mà không kiểm tra trạng thái, hệ thống có thể tạo một release thứ hai hoặc thực hiện tác động lặp. Tình huống tương tự xảy ra khi:

- Runner bị dừng sau khi cloud provider đã tạo tài nguyên.
- Job bị timeout sau khi database đã commit transaction.
- Pipeline mất kết nối sau khi gửi message nhưng trước khi ghi nhận kết quả.
- Agent bị khởi động lại giữa lúc cập nhật file cấu hình.
- Một lần rollout đã thay một phần replica rồi bị gián đoạn.
- Người vận hành bấm chạy lại job vì giao diện chưa hiển thị kết quả.

Vì vậy, trạng thái “job thất bại” không nhất thiết có nghĩa là “không có tác động”. Trước khi chạy lại, cần xác định thao tác có thể lặp an toàn không và trạng thái thực tế ở hệ thống đích là gì.

## 2. Định nghĩa tính lũy đẳng

Một thao tác \(f\) là lũy đẳng nếu áp dụng nó một lần hay nhiều lần đều dẫn đến cùng trạng thái cuối:

\[
f(f(x)) = f(x)
\]

Trong đó \(x\) là trạng thái ban đầu. Ví dụ, đặt cấu hình số replica mong muốn thành 4 là thao tác lũy đẳng nếu mỗi lần chạy đều đưa số replica mong muốn về 4. Chạy lệnh này nhiều lần không làm số replica tăng thêm.

Ngược lại, thao tác “tăng replica thêm 1” không lũy đẳng. Nếu chạy ba lần, số replica tăng ba đơn vị. Thao tác “cộng 100 vào số dư” cũng không lũy đẳng; lặp lại có thể làm sai dữ liệu.

| Thao tác | Lũy đẳng? | Lý do |
|---|---|---|
| Đặt desired replica thành 4 | Có | Lần sau vẫn đặt trạng thái mong muốn là 4 |
| Tăng replica thêm 1 | Không | Mỗi lần chạy làm trạng thái thay đổi thêm |
| Đảm bảo thư mục tồn tại | Có | Thư mục đã tồn tại thì lần sau không tạo thêm |
| Tạo một tài khoản mới không kiểm tra trùng | Không | Có thể tạo nhiều tài khoản |
| Ghi giá trị cấu hình thành INFO | Có | Các lần chạy đặt cùng một giá trị |
| Gửi một email mới mỗi lần chạy | Không | Mỗi lần chạy tạo thêm một tác động bên ngoài |

Tính lũy đẳng nói về trạng thái cuối của thao tác, không có nghĩa lần chạy nào cũng không tiêu thụ tài nguyên. Một thao tác đặt trạng thái mong muốn có thể vẫn tạo request API hoặc log mỗi lần được gọi.

## 3. Idempotency khác với chạy lại thành công

Một bước chạy lại thành công không chứng minh nó lũy đẳng. Ví dụ, gửi lại một message có thể trả HTTP 200 hai lần nhưng tạo hai bản ghi ở consumer. Tương tự, một lệnh deploy có thể trả thành công ở cả hai lần nhưng mỗi lần tạo một resource mới với tên ngẫu nhiên.

Cần phân biệt:

- **Idempotent:** thực hiện lặp lại không làm trạng thái nghiệp vụ thay đổi thêm sau lần đầu.
- **Retryable:** có thể thử lại khi lỗi xảy ra, theo điều kiện và giới hạn cụ thể.
- **Repeatable:** có thể thực hiện lại trong một ngữ cảnh nhất định, nhưng kết quả có thể khác hoặc tạo thêm tác động.
- **Resumable:** có thể tiếp tục từ điểm đã hoàn thành thay vì bắt đầu lại từ đầu.
- **Transactional:** các thay đổi trong phạm vi transaction được commit cùng nhau hoặc rollback theo cơ chế của hệ thống.

Một thao tác có thể retryable mà không lũy đẳng nếu dùng khóa chống trùng; cũng có thể lũy đẳng nhưng không nên retry liên tục vì dependency đang quá tải. Thiết kế cần chỉ rõ từng đặc tính thay vì dùng từ “retry an toàn” một cách chung chung.

## 4. Tác động nghiệp vụ quan trọng hơn mã thoát của lệnh

Pipeline thường nhận exit code hoặc HTTP status để biết một bước đã hoàn tất. Nhưng trạng thái thực tế có thể khác với phản hồi:

- Request timeout nhưng tài nguyên đã được tạo.
- Client nhận lỗi nhưng server đã commit.
- Job bị hủy sau khi bước ghi dữ liệu hoàn tất.
- Một phần tài nguyên được cập nhật trước khi bước tiếp theo thất bại.
- Hệ thống đích đã hoàn thành thao tác nhưng callback hoặc webhook bị mất.

Do đó, khi kết quả không rõ ràng (ambiguous outcome), bước tiếp theo nên là **reconcile**: đọc trạng thái từ hệ thống đích và so sánh với trạng thái mong muốn. Chỉ sau khi biết thao tác chưa xảy ra, đã xảy ra hoặc mới xảy ra một phần, pipeline mới quyết định chạy tiếp, chạy lại hay phục hồi.

Không nên mặc định rằng timeout đồng nghĩa thất bại hoàn toàn. Cũng không nên coi phản hồi thành công là bằng chứng duy nhất; cần readback hoặc xác minh hậu điều kiện với các thao tác quan trọng.

## 5. Idempotency key cho thao tác tạo mới

Một số thao tác tự nhiên không lũy đẳng, chẳng hạn tạo payment, tạo release record hoặc gửi một yêu cầu đặt hàng. Có thể bảo vệ chúng bằng **idempotency key**: một định danh ổn định cho một ý định nghiệp vụ cụ thể.

Ví dụ, pipeline tạo một release có key:

~~~text
release:order-api:2026-12-02:build-1842
~~~

Khi gửi yêu cầu lần đầu, hệ thống lưu key cùng kết quả. Nếu client gửi lại cùng key, server trả lại kết quả đã lưu thay vì tạo một release mới. Một key mới chỉ được tạo khi đó là một ý định phát hành mới.

Một idempotency record thường cần:

- Key duy nhất trong phạm vi nghiệp vụ hoặc tenant.
- Loại thao tác và đối tượng đích.
- Hash của payload để phát hiện cùng key nhưng nội dung khác.
- Trạng thái xử lý: in-progress, completed hoặc failed theo quy ước.
- Kết quả hoặc reference đến tài nguyên đã tạo.
- Thời điểm tạo và thời hạn lưu key.

Nếu cùng một key được dùng với payload khác, server nên từ chối thay vì âm thầm trả kết quả cũ cho một yêu cầu có ý nghĩa khác. Phạm vi duy nhất của key cần được xác định rõ; key toàn cục, theo tenant hay theo loại thao tác có thể dẫn đến hành vi khác nhau.

## 6. Lưu idempotency record một cách nguyên tử

Idempotency key chỉ có tác dụng nếu việc ghi nhận key và tạo tác động được phối hợp an toàn. Nếu server tạo tài nguyên trước rồi mới lưu key, tiến trình có thể bị dừng giữa hai thao tác; lần chạy sau không tìm thấy key và tạo tài nguyên trùng.

Với thao tác nằm trong cùng database, có thể dùng unique constraint và transaction để bảo đảm một key chỉ được xử lý một lần:

~~~sql
CREATE TABLE operation_dedup (
    idempotency_key text PRIMARY KEY,
    request_hash text NOT NULL,
    result_id text,
    status text NOT NULL
);
~~~

Đây là cấu trúc minh họa. Quy trình xử lý cần cố gắng tạo record key trong transaction; chỉ một request thắng được unique constraint mới thực hiện tác động nghiệp vụ. Request trùng đọc trạng thái hoặc kết quả đã lưu. Cần xử lý riêng trạng thái đang xử lý nếu thao tác kéo dài hoặc có thể bị gián đoạn.

Với tác động bên ngoài database, chẳng hạn gọi payment provider hoặc cloud API, transaction cục bộ không thể tự bảo đảm nguyên tử với hệ thống từ xa. Khi đó cần dùng idempotency key mà provider hỗ trợ, một workflow có trạng thái, hoặc cơ chế đối soát để xử lý trường hợp phản hồi bị mất.

## 7. Thiết kế thao tác theo trạng thái mong muốn

Một cách tạo tính lũy đẳng là mô tả trạng thái đích thay vì yêu cầu một thay đổi tương đối.

~~~text
Không nên: tăng số replica thêm 1
Nên:       đặt số replica mong muốn thành 5

Không nên: thêm một rule firewall mới mỗi lần chạy
Nên:       bảo đảm rule có định danh X tồn tại với nội dung Y

Không nên: tạo user mới ở mỗi lần chạy
Nên:       bảo đảm user có định danh ổn định tồn tại và thuộc nhóm quyền mong muốn
~~~

Đây là tư duy declarative: khai báo trạng thái mong muốn, đọc trạng thái hiện tại và chỉ áp dụng phần khác biệt cần thiết. IaC và các controller kiểu Kubernetes sử dụng mô hình này.

Tuy nhiên, “ensure state” cũng cần xác định quyền sở hữu. Nếu một resource được nhiều pipeline quản lý, hai tác vụ có thể liên tục ghi đè cấu hình của nhau. Mỗi tài nguyên nên có owner hoặc phạm vi quản lý rõ ràng; khi phát hiện drift ngoài phạm vi, pipeline cần báo hoặc reconcile theo policy đã được phê duyệt.

## 8. So sánh thao tác đặt giá trị và thao tác cộng dồn

Một số thao tác có thể chuyển thành dạng lũy đẳng bằng cách ghi giá trị cuối:

| Mục tiêu | Thao tác không lũy đẳng | Thiết kế lũy đẳng hơn |
|---|---|---|
| Số replica | Tăng số replica thêm 1 | Đặt số replica thành 5 |
| Cấu hình | Nối thêm một dòng vào file | Render toàn bộ file từ nguồn chuẩn |
| Thành viên nhóm | Thêm thành viên không kiểm tra | Ensure membership theo cặp user/group |
| Nhãn resource | Append label vào danh sách | Đặt tập label mong muốn theo key |
| Schema | Chạy lệnh tạo bảng không kiểm tra | Kiểm tra version/schema rồi chỉ áp dụng migration còn thiếu |
| Artifact | Build và publish tag mới ngẫu nhiên mỗi lần retry | Dùng build identity ổn định và kiểm tra digest đã publish |

Một số hành động vẫn có side effect dù trạng thái cuối không đổi. Ví dụ render file giống hệt có thể cập nhật timestamp; cập nhật resource có thể kích hoạt audit event hoặc rollout nếu controller coi metadata thay đổi là thay đổi Pod template. Cần xác định điều gì được coi là trạng thái tương đương trong hệ thống.

## 9. Điều kiện chạy lại một bước trong pipeline

Không nên có một quy tắc duy nhất kiểu “bước nào lỗi thì chạy lại”. Mỗi bước cần định nghĩa:

1. **Precondition:** điều kiện cần đúng trước khi thực hiện.
2. **Action:** tác động mà bước sẽ tạo.
3. **Postcondition:** trạng thái cần đạt sau khi thực hiện.
4. **Idempotency:** lặp lại có an toàn không và dựa trên cơ chế nào.
5. **Retry policy:** loại lỗi nào được thử lại, bao nhiêu lần và trong bao lâu.
6. **Reconciliation:** cách đọc trạng thái thực tế khi kết quả không rõ.
7. **Compensation:** cách giảm hoặc đảo tác động nếu không thể tiếp tục.
8. **Ownership:** hệ thống hoặc pipeline nào chịu trách nhiệm cho tài nguyên đó.

Một bước chỉ nên chạy lại khi precondition còn đúng, hành động được bảo vệ chống trùng hoặc đã xác minh chưa xảy ra, và hậu điều kiện chưa đạt. Nếu kết quả trước đó chưa rõ, reconcile trước khi retry.

## 10. Phân loại lỗi trước khi retry

Không phải lỗi nào cũng nên thử lại. Có thể phân loại:

| Loại lỗi | Ví dụ | Hành động |
|---|---|---|
| Lỗi tạm thời | Network timeout, HTTP 503, throttling | Retry có backoff, jitter và deadline |
| Lỗi tài nguyên tạm thời | Capacity chưa đủ, lock đang bận | Chờ theo điều kiện, kiểm tra lại trạng thái |
| Lỗi cấu hình | Sai hostname, thiếu tham số bắt buộc | Dừng và sửa cấu hình |
| Lỗi quyền | Credential hết hạn hoặc thiếu quyền | Dừng, sửa danh tính/quyền; không retry vô hạn |
| Lỗi dữ liệu | Constraint violation, payload sai | Dừng và xử lý dữ liệu hoặc logic |
| Kết quả không xác định | Timeout sau khi gửi lệnh tạo resource | Reconcile bằng operation ID hoặc idempotency key |
| Lỗi không thể phục hồi | Artifact không hợp lệ, schema không tương thích | Dừng pipeline và chuyển sang quy trình sửa lỗi |

Retry nên có exponential backoff, jitter, số lần thử hoặc ngân sách thời gian tối đa. Một lỗi cấu hình sẽ không tự hết khi thử lại; lặp request chỉ tạo thêm log, tải và độ trễ.

## 11. Không retry mù quáng các thao tác có side effect

Một thao tác có side effect làm thay đổi trạng thái bên ngoài hoặc gây tác động không thể tự mất đi. Ví dụ:

- Thu tiền hoặc hoàn tiền.
- Gửi email, SMS hoặc webhook.
- Tạo ticket hoặc thông báo cho người dùng.
- Tăng số dư, trừ tồn kho hoặc ghi nhận đơn hàng.
- Tạo resource cloud có chi phí.
- Chạy migration có thể xóa hoặc biến đổi dữ liệu.
- Chuyển traffic hoặc kích hoạt một release.

Nếu client không biết thao tác đã hoàn tất chưa, không được gửi lại một yêu cầu mới với định danh mới. Cần truy vấn trạng thái bằng operation ID, dùng idempotency key hoặc đối soát với hệ thống nhận tác động.

Ví dụ với thanh toán: sau timeout, hệ thống cần truy vấn payment provider bằng cùng idempotency key hoặc transaction reference để xác định payment đã được tạo hay chưa. Tạo một key mới trong lần retry có thể khiến khách hàng bị thu tiền hai lần.

## 12. Retry, deduplication và exactly-once

Trong hệ thống phân tán, message hoặc request có thể được gửi nhiều lần do retry, redelivery hoặc mất acknowledgement. Nhiều broker và workflow engine cung cấp cơ chế at-least-once: message sẽ được giao ít nhất một lần, nhưng consumer có thể nhận bản trùng.

**Deduplication** là việc nhận diện và bỏ qua sự kiện đã xử lý. Consumer có thể lưu message ID hoặc business operation ID trong một bảng inbox với unique constraint. Khi nhận lại cùng ID, consumer không lặp tác động nghiệp vụ.

Không nên mặc định rằng hệ thống có “exactly-once delivery” trên toàn bộ chuỗi từ producer, broker, consumer đến database và dịch vụ bên ngoài. Một nền tảng có thể cung cấp exactly-once trong một phạm vi kỹ thuật cụ thể, nhưng side effect bên ngoài phạm vi đó vẫn cần idempotency và đối soát.

Một thiết kế thực tế thường kết hợp:

- At-least-once delivery để tránh mất message.
- Idempotent consumer để xử lý message trùng.
- Unique key hoặc inbox record để deduplicate.
- Outbox để ghi sự kiện cùng transaction nghiệp vụ.
- Retry có giới hạn và dead-letter để xử lý lỗi kéo dài.

## 13. Transactional outbox và inbox

Một lỗi phổ biến là ứng dụng ghi database rồi gửi message như hai thao tác tách rời. Nếu database commit thành công nhưng gửi message thất bại, dữ liệu và sự kiện không đồng bộ. Nếu gửi message thành công nhưng transaction database rollback, consumer nhận một sự kiện không có bản ghi tương ứng.

**Transactional outbox** giải quyết phần ghi bằng cách lưu sự kiện vào bảng outbox trong cùng transaction với dữ liệu nghiệp vụ. Một publisher riêng đọc outbox và gửi message. Publisher có thể gửi trùng nếu bị dừng sau khi gửi nhưng trước khi đánh dấu đã gửi; vì vậy consumer vẫn cần deduplication.

**Inbox** là nơi consumer ghi nhận message ID đã xử lý. Việc ghi inbox record và thay đổi dữ liệu nghiệp vụ nên nằm trong cùng transaction nếu cùng database, để message được xử lý một lần ở cấp tác động nghiệp vụ.

Mô hình này không làm mọi thành phần thành một transaction phân tán duy nhất. Nó làm rõ ranh giới, cho phép retry và kiểm soát trùng lặp.

## 14. Checkpoint để tiếp tục từ bước đã hoàn tất

Một pipeline dài nên lưu trạng thái của từng bước thay vì chỉ có một trạng thái tổng thể success hoặc failed.

Ví dụ:

| Bước | Trạng thái | Bằng chứng |
|---|---|---|
| Build artifact | Completed | Artifact digest |
| Publish artifact | Completed | Registry reference và digest |
| Preflight target | Completed | Account, cluster và release ID |
| Expand schema | Completed | Migration version |
| Deploy workload | In progress | Deployment revision và replica status |
| Smoke test | Pending | Test run ID |
| Release feature | Pending | Flag change ID |

Checkpoint cần được ghi bền vững, có định danh run và step, timestamp, trạng thái, input version và output reference. Không nên lưu secret hoặc toàn bộ payload nhạy cảm vào checkpoint.

Khi pipeline chạy lại, nó đọc checkpoint và xác minh postcondition ở hệ thống đích. Nếu một bước đã hoàn tất nhưng checkpoint chưa được ghi, reconcile giúp nhận diện kết quả thực tế. Nếu trạng thái checkpoint nói completed nhưng resource đã bị xóa hoặc thay đổi, pipeline cần kiểm tra lại thay vì tin tuyệt đối vào dữ liệu cũ.

Checkpoint là bằng chứng hữu ích, nhưng trạng thái hệ thống đích vẫn là nguồn sự thật cuối cùng cho các thao tác tạo hoặc cập nhật tài nguyên.

## 15. Điều kiện chạy lại theo từng loại bước triển khai

Mỗi loại bước có một cách bảo vệ riêng:

| Bước | Điều kiện trước khi chạy lại | Cách làm an toàn |
|---|---|---|
| Build | Cần biết commit và build inputs có giống lần trước không | Dùng build identity rõ ràng; tái sử dụng artifact đã xác minh nếu phù hợp |
| Publish artifact | Kiểm tra digest đã có trong registry chưa | Publish theo digest/tag bất biến hoặc kiểm tra nội dung trước khi ghi |
| Provision infrastructure | Đọc trạng thái resource và state hiện tại | Declarative apply, stable resource identity, lock state |
| Database migration | Kiểm tra migration version và schema thực tế | Migration có version, serialization, precondition và hậu kiểm |
| Backfill | Đọc checkpoint và điều kiện dòng chưa xử lý | Batch idempotent, checkpoint bền vững, cập nhật có điều kiện |
| Deploy workload | Đọc revision, image digest và trạng thái replica | Đặt desired state, chờ rollout và reconcile |
| Shift traffic | Kiểm tra route hiện tại và release ID | Đặt tỷ lệ/target mong muốn, không cộng dồn mù quáng |
| Smoke test | Xác định test data đã được tạo chưa | Dùng test run ID và cleanup idempotent |
| Notify | Kiểm tra notification ID đã gửi chưa | Deduplication key và lưu trạng thái gửi |
| Enable feature | Đọc flag và cohort hiện tại | Set giá trị mong muốn, audit và xác minh propagation |

Một bước có thể được retry an toàn nhưng vẫn cần kiểm tra quota, rate limit hoặc tác động chi phí. Ví dụ, đọc trạng thái cloud nhiều lần thường ít rủi ro hơn tạo resource nhiều lần; nhưng polling quá dày vẫn có thể bị throttling.

## 16. Idempotency trong Infrastructure as Code

IaC thường mô tả trạng thái mong muốn và so sánh với trạng thái thực tế. Chạy lại plan hoặc apply có thể không tạo thêm tài nguyên nếu cấu hình và state đã đồng bộ. Đây là lợi ích của mô hình declarative.

Tuy nhiên, vẫn có những điểm cần chú ý:

- Resource identity phải ổn định; tên hoặc key ngẫu nhiên mỗi lần chạy có thể tạo tài nguyên mới.
- State backend cần locking để tránh hai lần apply đồng thời ghi đè nhau.
- Provider có thể có API side effect hoặc giới hạn retry riêng.
- Provisioner hoặc script chạy ngoài vòng quản lý resource có thể không lũy đẳng.
- Data source và refresh có thể trả trạng thái thay đổi theo thời gian.
- Drift do thao tác thủ công cần được review trước khi reconcile.

Không nên chạy hai pipeline apply đồng thời trên cùng state. Cần dùng lock của backend và một cơ chế điều phối để chỉ một lần thay đổi state có quyền thực thi tại một thời điểm.

## 17. Idempotency trong database migration

Migration cần có định danh và trạng thái rõ ràng. Một migration version đã áp dụng không nên chạy lại như thể chưa từng tồn tại.

Các nguyên tắc:

- Dùng migration version hoặc checksum để nhận diện nội dung đã áp dụng.
- Serialize migration job để không có hai runner cùng thay đổi schema.
- Kiểm tra schema thực tế và migration history trước khi chạy.
- Thiết kế thao tác có thể tiếp tục nếu được chia batch.
- Dùng precondition để xác nhận đối tượng ở trạng thái dự kiến.
- Hậu kiểm cột, index, constraint, dữ liệu và trạng thái migration.
- Xác định rõ DDL có transaction hay không trên engine cụ thể.

Không nên thêm IF NOT EXISTS vào mọi DDL rồi xem migration là lũy đẳng. Nếu đối tượng đã tồn tại nhưng có kiểu dữ liệu, index definition hoặc constraint khác với mong muốn, lệnh có thể bỏ qua sai lệch và để hệ thống ở trạng thái không đúng. Cần so sánh định nghĩa thực tế với định nghĩa mong muốn.

## 18. Idempotency trong rollout và chuyển traffic

Các thao tác điều khiển rollout nên đặt trạng thái đích thay vì thực hiện thay đổi tương đối. Ví dụ, “đặt canary weight thành 10%” dễ kiểm soát hơn “tăng canary weight thêm 10%”.

Trước khi chạy lại:

1. Đọc release ID và artifact digest hiện tại.
2. Đọc số replica, trạng thái readiness và rollout revision.
3. Đọc route hoặc traffic weight đang áp dụng.
4. So sánh với trạng thái mong muốn của pipeline.
5. Chỉ cập nhật phần khác biệt.
6. Chờ controller và routing hội tụ.
7. Xác minh bằng readback và metrics theo phiên bản.

Nếu một lần chuyển traffic đã hoàn tất nhưng pipeline timeout trước khi ghi checkpoint, lần chạy sau nên phát hiện tỷ lệ hiện tại đã đúng và tiếp tục bước xác minh. Không nên tăng tỷ lệ thêm lần nữa chỉ vì job trước có trạng thái failed.

## 19. Điều kiện chạy lại và điều kiện bù trừ không giống nhau

Có thao tác không thể lũy đẳng hoặc không thể đảo ngược trực tiếp. Khi workflow đã tạo side effect nhưng không thể tiếp tục, có thể cần **compensation** (hành động bù trừ) thay vì chạy lại hoặc rollback kỹ thuật.

Ví dụ:

- Đã gửi thông báo cho khách hàng: không thể “unsend”; có thể gửi thông báo đính chính theo quy trình.
- Đã thu tiền: cần tạo thao tác hoàn tiền riêng, không xóa lịch sử giao dịch.
- Đã ghi message vào hệ thống ngoài: có thể phát event bù hoặc yêu cầu đối soát.
- Đã tạo tài nguyên cloud: có thể xóa tài nguyên nếu xác minh nó thuộc run hiện tại và chưa được sử dụng.
- Đã chạy migration phá hủy dữ liệu: có thể cần restore backup hoặc forward fix, không nhất thiết có rollback tự động.

Compensation là một thao tác nghiệp vụ mới, bản thân nó cũng cần idempotency key và điều kiện chạy lại riêng. Không nên giả định rằng chuỗi nhiều bước có thể được đảo ngược chính xác theo thứ tự ngược.

## 20. Lease, lock và fencing khi nhiều runner cùng thực thi

Ngay cả khi từng bước lũy đẳng, hai runner chạy đồng thời vẫn có thể tranh chấp. Ví dụ, cả hai cùng đọc trạng thái “migration chưa chạy” rồi cùng bắt đầu thay đổi schema.

Các cơ chế điều phối có thể gồm:

- **Distributed lock:** bảo đảm chỉ một runner có quyền thực hiện một nhóm thao tác tại một thời điểm.
- **Lease:** quyền sở hữu lock có thời hạn và phải được gia hạn.
- **Fencing token:** số thứ tự tăng dần để hệ thống đích từ chối thao tác từ runner cũ đã mất lease.
- **Optimistic concurrency:** cập nhật có điều kiện theo version hoặc ETag để phát hiện trạng thái đã bị thay đổi.
- **Unique constraint:** ngăn tạo trùng đối tượng hoặc operation record.

Lock hết hạn không nhất thiết có nghĩa runner cũ đã dừng. Nếu runner cũ vẫn tiếp tục sau khi mất lease, runner mới có thể bắt đầu và hai tiến trình cùng ghi. Fencing token hoặc compare-and-swap giúp hệ thống đích phân biệt thao tác mới với thao tác cũ.

Không nên dựa hoàn toàn vào một lock trong pipeline nếu hệ thống đích không kiểm tra quyền sở hữu khi ghi. Với các thao tác quan trọng, cần bảo vệ ở cả lớp điều phối lẫn lớp dữ liệu.

## 21. Ví dụ: pipeline triển khai bị timeout sau khi tạo workload

Một pipeline triển khai order API dùng Kubernetes. Job gửi yêu cầu cập nhật Deployment sang image digest mới. Kubernetes chấp nhận manifest và controller bắt đầu tạo Pod, nhưng runner bị mất kết nối trước khi nhận kết quả. Job kết thúc với trạng thái timeout.

Khi chạy lại, pipeline không gửi một thay đổi tương đối hoặc tạo Deployment mới với tên ngẫu nhiên. Nó thực hiện:

1. Đọc Deployment hiện tại trong đúng cluster và namespace đã xác minh.
2. Kiểm tra image digest đang được khai báo trong Pod template.
3. Nếu digest đã khớp, đọc rollout status và chờ replica đạt Available.
4. Nếu digest chưa khớp, cập nhật desired state bằng cùng release manifest.
5. Nếu rollout đang tiến triển, tiếp tục theo dõi thay vì khởi động một rollout cạnh tranh.
6. Sau khi Available, chạy smoke test với test run ID ổn định.
7. Ghi checkpoint và tiếp tục bước chuyển traffic hoặc release flag theo policy.

Nếu Pod mới đã chạy nhưng smoke test thất bại, pipeline giữ trạng thái triển khai để điều tra và áp dụng điều kiện dừng đã định. Việc retry bước smoke test có thể an toàn nếu test được thiết kế không tạo side effect trùng; nếu test tạo đơn thử nghiệm, nó cần idempotency key hoặc cơ chế cleanup.

## 22. Ghi log và đo lường để điều tra lần chạy lại

Mỗi lần chạy cần có run ID và mỗi bước cần có step ID ổn định trong phạm vi workflow. Log nên ghi:

- Workflow ID, run ID, step ID và attempt number.
- Release ID, artifact digest và target environment.
- Precondition và postcondition đã kiểm tra.
- Operation ID hoặc idempotency key (không ghi secret).
- Kết quả reconcile và nguồn trạng thái đích.
- Loại lỗi, retry delay và deadline còn lại.
- Checkpoint được ghi hoặc trạng thái cần người vận hành xử lý.

Metrics có thể theo dõi số lần retry, tỷ lệ bước hoàn tất sau retry, số kết quả không xác định, thời gian reconcile, duplicate request bị loại và số workflow phải compensation.

Log không nên chứa mật khẩu, token, connection string hoặc payload nhạy cảm. Nếu key có thể chứa thông tin nghiệp vụ, cần dùng định danh opaque hoặc hash theo chính sách thay vì ghi trực tiếp.

## 23. Checklist thiết kế bước tự động hóa có thể chạy lại

Trước khi đưa một workflow vào CI/CD, nhóm có thể rà soát:

- [ ] Mỗi bước có precondition, action, postcondition và owner rõ ràng.
- [ ] Đã xác định bước nào lũy đẳng, bước nào cần idempotency key hoặc deduplication.
- [ ] Key ổn định theo một ý định nghiệp vụ và không đổi giữa các lần retry.
- [ ] Cùng key nhưng payload khác được phát hiện và từ chối.
- [ ] Kết quả không xác định được reconcile từ hệ thống đích trước khi retry.
- [ ] Lỗi tạm thời được phân biệt với lỗi cấu hình, quyền và dữ liệu.
- [ ] Retry có backoff, jitter, attempt limit và overall deadline.
- [ ] Side effect như payment, notification, migration và resource creation có cơ chế chống trùng hoặc đối soát.
- [ ] Checkpoint được lưu bền vững và có thể xác minh lại.
- [ ] Migration, IaC apply và thay đổi rollout được serialize khi cần.
- [ ] Có lock, lease, fencing hoặc optimistic concurrency khi nhiều runner có thể cùng ghi.
- [ ] Compensation có định danh và điều kiện chạy lại riêng.
- [ ] Logs và metrics cho phép truy vết run, step, attempt và release mà không làm lộ bí mật.
- [ ] Đã thử nghiệm timeout sau khi hệ thống đích hoàn tất nhưng trước khi pipeline nhận phản hồi.
- [ ] Đã thử nghiệm runner bị dừng giữa bước và workflow được tiếp tục từ checkpoint.

Tự động hóa đáng tin cậy cần giả định rằng một bước có thể được gửi nhiều lần và phản hồi có thể bị mất. Thiết kế thao tác theo trạng thái mong muốn, dùng idempotency key cho tác động tạo mới, lưu checkpoint và reconcile trước khi retry giúp pipeline phục hồi mà không nhân đôi tác động. Với các bước không thể lũy đẳng hoặc không thể đảo ngược, cần có deduplication, đối soát hoặc compensation rõ ràng để lần chạy lại luôn dựa trên trạng thái thực tế.
