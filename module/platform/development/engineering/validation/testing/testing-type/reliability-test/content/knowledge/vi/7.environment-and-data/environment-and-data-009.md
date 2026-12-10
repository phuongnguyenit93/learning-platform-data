# Dọn môi trường khi thử nghiệm hoàn tất, lỗi hoặc bị hủy

## Mục tiêu bài học

Kiểm thử độ tin cậy có thể tạo ra nhiều trạng thái tạm thời: request đang chạy, message trong hàng đợi, dữ liệu thử, fault injection đang bật, replica được điều chỉnh, quota được giữ và tài nguyên hạ tầng được cấp riêng. Khi bài thử kết thúc bình thường, gặp lỗi hoặc bị hủy, nhóm cần đưa môi trường về trạng thái đã xác định, xử lý dữ liệu còn dang dở và giải phóng tài nguyên đúng phạm vi.

Cleanup (dọn môi trường) là một phần của vòng đời kiểm thử. Nếu bỏ qua, lần chạy tiếp theo có thể bị ảnh hưởng bởi backlog cũ, cấu hình fault còn sót, dữ liệu trùng, quota bị chiếm hoặc tài nguyên tạm chưa được giải phóng. Nếu dọn quá sớm, nhóm có thể xóa mất bằng chứng cần thiết để điều tra lỗi hoặc xác minh phục hồi.

Sau bài học, bạn có thể:

- Phân biệt cleanup với phục hồi dịch vụ và khôi phục dữ liệu.
- Lập danh mục tài nguyên, dữ liệu và cấu hình được tạo hoặc thay đổi trong một run.
- Thiết kế trình tự cleanup cho trường hợp hoàn tất, thất bại và bị hủy.
- Viết quy trình cleanup có thể chạy lại an toàn, có kiểm tra quyền sở hữu và phạm vi.
- Xử lý request đang chạy, queue, message lỗi, dữ liệu dở dang và tài nguyên tạm.
- Xác minh môi trường đã trở về trạng thái mong đợi và lưu bằng chứng cleanup.

## 1. Cleanup nằm ở đâu trong vòng đời reliability test?

Một phiên kiểm thử thường có các giai đoạn: chuẩn bị môi trường, xác minh readiness, chạy workload, đưa fault vào, quan sát tác động, gỡ fault, xác minh phục hồi và cuối cùng dọn tài nguyên thử nghiệm. Cleanup chỉ bắt đầu sau khi nhóm đã xác định những bằng chứng nào cần giữ và trạng thái nào cần phục hồi.

### 1.1. Phân biệt phục hồi và cleanup

- **Phục hồi (recovery):** đưa chức năng và dữ liệu về trạng thái hoạt động đúng sau sự cố. Ví dụ, failover sang replica dự phòng, đồng bộ dữ liệu và xác nhận giao dịch đầu-cuối.
- **Cleanup:** loại bỏ hoặc giải phóng các tài nguyên chỉ được tạo cho bài thử, đồng thời hoàn nguyên các thay đổi tạm thời. Ví dụ, xóa namespace thử nghiệm, thu hồi quota, dừng load generator và xóa dữ liệu được gắn với Run ID.
- **Bảo toàn bằng chứng:** giữ lại log, metric, trace, snapshot, fault event và kết quả đối soát cần cho phân tích hoặc kiểm toán.

Ba công việc liên quan nhưng không thay thế nhau. Dịch vụ có thể đã phục hồi nhưng môi trường còn topic thử, policy fault hoặc dữ liệu test. Ngược lại, xóa tài nguyên tạm không chứng minh rằng dữ liệu nghiệp vụ đã được khôi phục đúng.

### 1.2. Vì sao phải có cleanup cho mọi trạng thái kết thúc?

| Trạng thái run | Rủi ro nếu không cleanup | Mục tiêu sau cleanup |
|---|---|---|
| Hoàn tất (`COMPLETED`) | Dữ liệu, queue hoặc tài nguyên tạm làm sai lần chạy sau | Lưu đủ bằng chứng, giải phóng tài nguyên và đưa môi trường về baseline |
| Thất bại (`FAILED`) | Fault có thể còn bật, worker hoặc generator có thể vẫn chạy | Ngăn tác động tiếp diễn, bảo toàn bằng chứng, phục hồi và xử lý trạng thái dở dang |
| Bị hủy (`ABORTED`) | Một phần thao tác đã chạy nhưng chưa hoàn tất; cleanup có thể bị ngắt giữa chừng | Dừng an toàn, xác định phần đã commit, tiếp tục cleanup từ checkpoint |
| Không hợp lệ (`INVALID`) | Cấu hình hoặc điều kiện thực tế sai nhưng vẫn còn tài nguyên được cấp | Ghi rõ lý do, giữ dữ liệu phục vụ điều tra và dọn đúng phạm vi |

Không chỉ chạy cleanup khi test pass. Mỗi trạng thái kết thúc cần có đường xử lý và tiêu chí xác nhận riêng.

## 2. Lập danh mục những gì cần dọn

Trước khi chạy test, tạo danh mục tài nguyên dự kiến phát sinh hoặc thay đổi. Mỗi mục nên có chủ sở hữu, phạm vi, cách nhận diện, cách hoàn nguyên và chính sách giữ lại.

### 2.1. Nhóm tài nguyên thường gặp

| Nhóm | Ví dụ | Hành động cleanup có thể cần |
|---|---|---|
| Workload | Load generator, scheduler, worker thử nghiệm | Dừng phát request, hủy lịch và xác nhận tiến trình đã kết thúc |
| Fault injection | Network rule, latency proxy, packet loss, process kill, CPU/memory limit | Gỡ fault, khôi phục cấu hình ban đầu và xác nhận không còn tác động |
| Compute | Namespace, pod, container, VM, node tạm | Thu hồi tài nguyên do run tạo và xác minh không còn workload chạy |
| Data store | Database/schema/bảng thử, bucket, snapshot, file tạm | Đối soát, lưu bằng chứng cần thiết rồi xóa dữ liệu có phạm vi rõ |
| Messaging | Topic, queue, consumer group, subscription, dead-letter queue | Xử lý message còn lại theo chính sách; chỉ xóa tài nguyên riêng của run |
| Configuration | Feature flag, timeout override, autoscaling override, routing rule | Hoàn nguyên giá trị gốc và ghi lại kết quả xác minh |
| Capacity/quota | Reservation, lease, connection, rate limit hoặc quota tạm | Giải phóng reservation và kiểm tra capacity đã được trả lại |
| Identity/access | Test account, token, credential tạm, role binding | Thu hồi credential và quyền được cấp riêng cho run |
| Observability | Dashboard tạm, alert rule, log filter, trace sampling override | Khôi phục cấu hình chung; giữ lại snapshot và artifact cần thiết |
| Coordination | Lock, test marker, maintenance flag, run lease | Giải phóng đúng owner và xác minh không còn trạng thái khóa |

### 2.2. Gắn nhãn và định danh tài nguyên

Tài nguyên nên được gắn metadata để liên kết với đúng experiment và run. Có thể dùng các trường như:

- `experiment_id`: mã thí nghiệm tổng thể.
- `scenario_id`: mã kịch bản.
- `run_id`: mã lần chạy tạo ra tài nguyên.
- `owner`: nhóm hoặc service chịu trách nhiệm.
- `created_at`: thời điểm tạo.
- `expires_at`: thời điểm hết hạn dự kiến nếu có.
- `purpose`: mục đích sử dụng.

Ví dụ nhãn:

```yaml
metadata:
  experiment_id: REL-EXP-2026-014
  scenario_id: ORDER-FAILOVER-02
  run_id: RUN-20261210-00127
  owner: reliability-test-team
  purpose: isolated-reliability-test
```

Tên và giá trị trên chỉ minh họa. Quy ước thực tế cần tương thích với hệ thống quản lý tài nguyên. Không dựa duy nhất vào tiền tố tên nếu tài nguyên có thể được chia sẻ hoặc tên có thể trùng.

### 2.3. Phân loại trước khi xóa

Chia tài nguyên thành ba nhóm:

1. **Tạm thời và thuộc riêng run:** thường có thể xóa sau khi bằng chứng đã được lưu và xác minh.
2. **Dùng chung hoặc tồn tại trước run:** chỉ hoàn nguyên thay đổi do run tạo ra; không xóa tài nguyên gốc.
3. **Bằng chứng cần giữ:** log, trace, snapshot, báo cáo, dữ liệu đối soát hoặc artifact theo chính sách lưu trữ.

Không đưa tài nguyên dùng chung vào danh sách xóa chỉ vì nó xuất hiện trong sơ đồ test. Với cấu hình có sẵn, phải lưu giá trị ban đầu và chỉ hoàn nguyên đúng phần đã thay đổi.

## 3. Chuẩn bị cleanup ngay từ lúc lập kế hoạch

Cleanup an toàn cần được thiết kế trước khi chạy, không nên để đến cuối mới quyết định cách xóa dữ liệu hoặc giải phóng tài nguyên.

### 3.1. Ghi cleanup plan

Kế hoạch nên xác định:

- Tài nguyên nào sẽ được tạo, thay đổi, giữ lại hoặc xóa.
- Cách xác định quyền sở hữu và phạm vi theo Run ID.
- Trình tự dừng workload, gỡ fault, xử lý thao tác dở dang và xóa tài nguyên.
- Bằng chứng phải lưu trước khi xóa hoặc reset.
- Điều kiện cleanup được phép bắt đầu.
- Điều kiện dừng cleanup nếu phát hiện tài nguyên không thuộc run.
- Cách retry khi một bước cleanup thất bại.
- Người phụ trách và cách xử lý khi cleanup không thể hoàn tất tự động.

### 3.2. Chụp trạng thái ban đầu

Với tài nguyên dùng chung hoặc cấu hình sẽ thay đổi, lưu snapshot trước khi test:

- Giá trị cấu hình ban đầu và version/hash nếu có.
- Replica count, routing, autoscaling và quota.
- Danh sách rule mạng hoặc fault policy liên quan.
- Trạng thái queue, consumer và backlog ban đầu.
- Snapshot/checksum dữ liệu tham chiếu.
- Dashboard, alert và telemetry configuration có thể bị override.

Nếu không biết trạng thái ban đầu, nhóm khó chứng minh đã hoàn nguyên đúng. Không tự đặt một giá trị “mặc định” để thay thế cấu hình gốc.

### 3.3. Định nghĩa thời hạn và chính sách giữ lại

Tài nguyên thử nghiệm có thể được giữ lại một khoảng thời gian để điều tra hoặc được xóa ngay sau khi kiểm tra. Kế hoạch cần phân biệt:

- Thời hạn giữ bằng chứng theo yêu cầu của nhóm.
- Thời hạn giữ snapshot hoặc dữ liệu phục vụ đối soát.
- Thời điểm xóa tài nguyên hạ tầng tạm.
- Thời điểm thu hồi tài khoản, token và quyền thử nghiệm.

Không xóa log, trace hoặc snapshot trước khi báo cáo và kết quả đối soát đã được lưu theo chính sách. Đồng thời, không giữ dữ liệu nhạy cảm lâu hơn mức cần thiết.

## 4. Trình tự cleanup an toàn

Trình tự có thể thay đổi theo kiến trúc, nhưng cần bảo đảm không xóa bằng chứng hoặc dữ liệu cần cho phục hồi. Một luồng tổng quát gồm các bước sau.

### 4.1. Bước 1 — Chặn công việc mới và dừng workload

- Dừng load generator, scheduler và các job tạo tải.
- Ngăn runner khởi chạy thêm request hoặc fault event.
- Ghi timestamp dừng và số request đã gửi, hoàn tất, thất bại hoặc timeout.
- Xác nhận không còn generator/worker thuộc run tiếp tục phát tải.

Nếu generator không dừng được, xử lý tiến trình hoặc credential của chính run theo quy trình vận hành đã định. Không xóa hạ tầng trước khi xác nhận nguồn tạo tải đã dừng.

### 4.2. Bước 2 — Gỡ fault và hoàn nguyên thay đổi tạm

Gỡ network impairment, process pause, CPU/memory limit, fault proxy hoặc rule được tạo cho run. Hoàn nguyên timeout, retry, routing, feature flag và autoscaling override theo snapshot ban đầu.

Ghi riêng thời điểm yêu cầu gỡ và thời điểm xác nhận fault đã hết hiệu lực. Một lệnh trả về thành công chưa đủ nếu rule vẫn còn ở node hoặc đường mạng khác.

Nếu fault đã làm môi trường mất an toàn, ưu tiên hành động khôi phục theo runbook của hệ thống. Có thể cần giữ một phần tài nguyên ở trạng thái cách ly để điều tra; khi đó phải ghi rõ owner và thời hạn giữ.

### 4.3. Bước 3 — Xử lý request và tác vụ đang chạy

Sau khi ngừng tải mới và gỡ fault, kiểm tra các request, transaction, worker và tác vụ nền đang thực thi. Xác định:

- Thao tác đã commit và có kết quả xác định.
- Thao tác chưa commit và có thể hủy an toàn.
- Thao tác caller timeout nhưng server có thể đã commit.
- Message đã nhận nhưng chưa ack.
- Job đã bắt đầu nhưng chưa ghi trạng thái hoàn tất.

Không retry mù các thao tác có kết quả chưa rõ. Dùng operation ID, idempotency key hoặc truy vấn trạng thái để xác định kết quả trước khi gửi lại. Ghi lại công việc còn treo và xử lý theo chính sách nghiệp vụ.

### 4.4. Bước 4 — Bảo toàn bằng chứng và đối soát

Trước khi xóa dữ liệu hoặc queue thử, lưu artifact cần thiết:

- Log, metric, trace và fault event timeline.
- Run manifest, cấu hình hiệu lực và sai khác so với kế hoạch.
- Snapshot/checkpoint hoặc checksum trước/sau nếu cần.
- Danh sách operation ID, transaction ID và message ID liên quan.
- Kết quả đối soát số lượng, bản ghi thiếu/trùng và trạng thái downstream.
- RTO/RPO đo được cùng các mốc timestamp.

Sau đó đối soát dữ liệu để xác định mọi thao tác đã có kết quả cuối cùng hoặc được ghi nhận rõ là chưa xác định. Chỉ xóa dữ liệu thử khi đã giữ đủ bằng chứng và không còn cần nó cho phục hồi hoặc điều tra.

### 4.5. Bước 5 — Xử lý queue, message và backlog

Không mặc định purge toàn bộ queue. Xác định queue/topic có thuộc riêng run hay được dùng chung.

- Với queue riêng của run, lưu số lượng và trạng thái message trước khi xử lý; replay, chuyển dead-letter hoặc xóa theo cleanup plan.
- Với queue dùng chung, chỉ xử lý message được gắn Run ID hoặc có định danh đủ chính xác; không xóa message của workload khác.
- Kiểm tra consumer group, offset, retry và dead-letter sau khi fault được gỡ.
- Xác nhận backlog đã drain hoặc có quyết định giữ lại với owner và thời hạn rõ.

Nếu message đã tạo tác động nghiệp vụ, cần đối soát dữ liệu downstream trước khi xóa message. Purge message không sửa được dữ liệu đã ghi sai.

### 4.6. Bước 6 — Xóa dữ liệu và tài nguyên riêng của run

Chỉ xóa tài nguyên có bằng chứng thuộc quyền sở hữu của run. Ưu tiên dùng allowlist ID được tạo trong manifest hoặc nhãn `run_id`; xác minh môi trường và loại tài nguyên trước mỗi thao tác.

Thứ tự xóa nên tôn trọng dependency. Ví dụ, dừng consumer trước khi xóa queue riêng; xóa workload trước khi xóa network hoặc namespace chứa nó; thu hồi credential sau khi các tiến trình dùng credential đã dừng.

Không dùng lệnh xóa rộng theo wildcard hoặc theo tên gần giống nếu chưa chứng minh phạm vi. Với dữ liệu, ưu tiên xóa theo tập ID thử nghiệm hoặc partition riêng, có kiểm tra số lượng trước và sau.

### 4.7. Bước 7 — Giải phóng quota và trạng thái điều phối

Giải phóng reservation, lease, lock, quota, worker slot, temporary route và test account được cấp riêng. Xác nhận các trạng thái này đã được trả lại và không còn tiến trình giữ tài nguyên.

Nếu lease có TTL, không chỉ chờ TTL hết hạn khi có thể giải phóng chủ động. Ghi lại ID lease và kết quả release để tránh tài nguyên bị giữ đến hết hạn ngoài ý muốn.

### 4.8. Bước 8 — Kiểm tra môi trường sau cleanup

Chạy các kiểm tra cuối:

- Không còn fault rule hoặc override ngoài kế hoạch.
- Không còn generator hoặc workload thuộc run.
- Tài nguyên tạm đã xóa hoặc có lý do giữ lại.
- Cấu hình dùng chung đã trở về snapshot ban đầu.
- Queue, consumer, replica và backlog ở trạng thái mong đợi.
- Dữ liệu nền không bị thay đổi ngoài phạm vi.
- SLI và giao dịch smoke test trở lại trạng thái baseline.
- Artifact cần thiết đã lưu và có thể truy xuất.

Chỉ đánh dấu cleanup hoàn tất khi các điều kiện bắt buộc đã được xác minh hoặc ngoại lệ đã được ghi nhận với owner và kế hoạch xử lý.

## 5. Xử lý theo từng trạng thái kết thúc

### 5.1. Khi thử nghiệm hoàn tất bình thường

Run `COMPLETED` nghĩa là các bước thực thi và đánh giá đã đạt trạng thái kết thúc theo định nghĩa. Cleanup có thể diễn ra theo trình tự chuẩn:

1. Dừng workload theo lịch và ghi số liệu cuối.
2. Xác nhận fault đã được gỡ.
3. Chờ các request/tác vụ còn lại hoàn tất trong giới hạn.
4. Lưu log, metric, trace, báo cáo và artifact manifest.
5. Đối soát dữ liệu, queue và trạng thái downstream.
6. Xóa dữ liệu/tài nguyên riêng của run theo chính sách.
7. Hoàn nguyên cấu hình và giải phóng quota/lease.
8. Chạy smoke test và xác nhận môi trường trở về baseline.

Không xóa ngay dataset hoặc namespace chỉ vì workload đã dừng. Hãy xác nhận bằng chứng và đối soát đã hoàn tất.

### 5.2. Khi thử nghiệm thất bại

Run `FAILED` có thể thất bại do hệ thống, runner, telemetry hoặc một điều kiện của bài test. Trước cleanup, ghi rõ loại thất bại và trạng thái hệ thống.

1. Ngừng phát tải mới để giới hạn tác động.
2. Gỡ fault đang hoạt động hoặc chuyển môi trường sang trạng thái an toàn theo runbook.
3. Bảo toàn log, trace, metric, cấu hình và fault timeline trước khi xóa tài nguyên.
4. Xác định request và transaction có kết quả chưa rõ.
5. Đối soát dữ liệu, xử lý message dở dang và phục hồi dependency.
6. Chỉ dọn tài nguyên tạm sau khi không còn cần chúng để điều tra hoặc khôi phục.
7. Ghi tài nguyên chưa dọn được, lý do, owner và bước xử lý tiếp theo.

Nếu cleanup không thể hoàn tất vì môi trường vẫn không ổn định, chuyển run sang trạng thái cleanup pending hoặc trạng thái tương đương theo quy ước; không ghi `CLEANED` chỉ vì đã gửi lệnh dừng.

### 5.3. Khi thử nghiệm bị hủy

Run `ABORTED` thường kết thúc giữa một giai đoạn. Có thể còn fault event đang bật, một phần dữ liệu đã commit và một phần request chưa rõ kết quả.

- Dừng generator và scheduler trước để ngăn phát sinh thêm công việc.
- Gỡ fault hoặc thực hiện hành động an toàn đã định trước.
- Ghi chính xác giai đoạn bị hủy, trigger hủy và những bước đã hoàn thành.
- Đối soát các operation ID đã phát sinh; không giả định thao tác chưa hoàn tất là chưa commit.
- Tiếp tục cleanup từ checkpoint đã lưu, không chạy lại mù các bước có tác dụng phụ.
- Giữ lại bằng chứng giải thích lý do hủy và trạng thái cuối cùng.

Nếu hủy do điều kiện an toàn, việc bảo vệ hệ thống được ưu tiên. Các tài nguyên còn lại cần được ghi nhận và giao owner xử lý; không cố hoàn tất xóa tài nguyên bằng cách làm tăng rủi ro.

## 6. Thiết kế cleanup có thể chạy lại an toàn

Cleanup thường gặp lỗi một phần: API xóa timeout dù tài nguyên đã bị xóa, runner dừng giữa danh sách tài nguyên hoặc quyền truy cập hết hạn. Vì vậy, quy trình cần idempotent và có checkpoint.

### 6.1. Idempotency

Một thao tác cleanup idempotent có thể chạy lại mà không gây thêm tác động sai. Ví dụ, “đảm bảo namespace thuộc Run ID không còn tồn tại” an toàn hơn một lệnh xóa không kiểm tra target.

Mẫu xử lý:

1. Đọc trạng thái tài nguyên bằng ID chính xác.
2. Xác minh owner/run ID và môi trường.
3. Nếu đã không tồn tại, ghi `ALREADY_ABSENT` và tiếp tục.
4. Nếu tồn tại và đúng quyền sở hữu, thực hiện xóa hoặc hoàn nguyên.
5. Đọc lại trạng thái để xác nhận.
6. Nếu kết quả chưa rõ, truy vấn lại trước khi thử thao tác lần nữa.

Không coi mọi lỗi `not found` là thành công nếu chưa xác minh đúng resource ID và môi trường. Không tự động retry một thao tác không idempotent khi kết quả lần trước chưa rõ.

### 6.2. Checkpoint và cleanup journal

Lưu trạng thái từng bước để có thể tiếp tục sau khi runner bị dừng:

| Trường | Nội dung |
|---|---|
| Run ID | Phiên thử nghiệm cần dọn |
| Cleanup ID | Mã duy nhất của quy trình cleanup |
| Resource ID | Tài nguyên mục tiêu chính xác |
| Owner check | Kết quả xác minh quyền sở hữu |
| Action | Xóa, hoàn nguyên, giải phóng hoặc giữ lại |
| Status | Pending, in progress, completed, skipped hoặc failed |
| Attempt | Số lần thực hiện |
| Timestamp | Thời điểm bắt đầu/kết thúc và xác minh |
| Evidence | Artifact hoặc output chứng minh kết quả |
| Error/owner | Lý do thất bại và người xử lý tiếp |

Journal nên được lưu ở nơi tồn tại độc lập với tài nguyên đang bị xóa. Nếu lưu journal trong namespace sắp xóa, nhóm có thể mất luôn trạng thái cleanup.

### 6.3. Xử lý lỗi từng phần

Không cần chạy lại toàn bộ cleanup nếu chỉ một tài nguyên thất bại. Đọc journal, xác minh trạng thái hiện tại và tiếp tục từ mục còn pending/failed. Trước khi retry, kiểm tra thao tác trước có thể đã thành công dù client không nhận được phản hồi hay không.

Nếu một bước phụ thuộc vào bước trước, không chạy tiếp bước sau khi trạng thái trước chưa rõ. Ví dụ, không thu hồi credential của consumer khi chưa xác nhận consumer đã dừng, nếu việc thu hồi có thể làm mất khả năng hoàn tất hoặc kiểm tra message.

## 7. Dọn dữ liệu và trạng thái nghiệp vụ an toàn

Dữ liệu là phần dễ gây hậu quả nhất nếu cleanup sai phạm vi. Xóa tài nguyên hạ tầng có thể khôi phục; xóa dữ liệu hoặc message dùng chung có thể không thể đảo ngược.

### 7.1. Dữ liệu được gắn với Run ID

Thiết kế dữ liệu thử để có thể nhận diện chính xác:

- Dùng tenant hoặc namespace riêng khi phù hợp.
- Gắn `run_id` hoặc test marker vào record/message nếu schema cho phép.
- Dùng operation ID và idempotency key riêng cho giao dịch thử.
- Tách bảng, schema, bucket hoặc partition khi cần cô lập.
- Lưu snapshot hoặc checksum tham chiếu trước khi test.

Tránh xóa theo điều kiện rộng như “xóa mọi record tạo hôm nay”. Điều kiện thời gian có thể trùng dữ liệu của người dùng hoặc run khác. Ưu tiên tập ID được ghi trong manifest.

### 7.2. Giao dịch có kết quả chưa rõ

Timeout hoặc hủy ở phía client không chứng minh giao dịch chưa commit. Trước khi xóa hoặc retry:

1. Tra cứu operation ID hoặc idempotency key.
2. Kiểm tra trạng thái commit tại nguồn dữ liệu chuẩn.
3. Kiểm tra side effect ở hệ thống downstream.
4. Phân loại giao dịch thành committed, not committed hoặc unknown.
5. Dùng quy trình đối soát/compensation đã định nghĩa cho trạng thái unknown.

Không xóa bản ghi đã commit chỉ để làm số liệu trở về như trước nếu thao tác đó có thể phá vỡ tính toàn vẹn hoặc audit trail. Dùng dữ liệu thử riêng và quy trình cleanup nghiệp vụ đã được thiết kế.

### 7.3. Queue, retry và dead-letter

Message có thể đang chờ, đang xử lý, đã ack hoặc nằm trong dead-letter. Lưu số lượng và định danh trước khi thay đổi. Với message thuộc run, xác định nên replay, xử lý bù hay xóa theo mục tiêu test. Với message dùng chung, không purge cả queue để dọn một run.

Sau xử lý, đối chiếu số message được publish, consume, ack, retry và dead-letter. Kiểm tra consumer offset và đảm bảo message không bị mất do cleanup dừng consumer hoặc xóa subscription quá sớm.

### 7.4. Cache và dữ liệu dẫn xuất

Cache, search index và read model có thể giữ dữ liệu của run sau khi nguồn chuẩn đã được reset. Xác định cách invalidation hoặc rebuild. Sau cleanup, kiểm tra đọc từ cache và đọc từ nguồn chuẩn cho kết quả tương thích theo consistency expectation.

Không xóa cache dùng chung nếu chưa đánh giá tác động lên workload khác. Có thể chỉ xóa key mang test marker hoặc chờ TTL theo kế hoạch khi thao tác đó an toàn.

## 8. Hoàn nguyên cấu hình và tài nguyên dùng chung

Một bài test có thể thay đổi tài nguyên tồn tại trước run. Khi đó cleanup cần hoàn nguyên đúng các thay đổi, không xóa tài nguyên gốc.

### 8.1. Lưu giá trị trước và sau

Với mỗi cấu hình thay đổi, lưu:

- Resource/config ID và môi trường.
- Giá trị ban đầu và version/hash.
- Giá trị áp dụng trong run.
- Thời điểm thay đổi và người/automation thực hiện.
- Giá trị cần khôi phục và kết quả đọc lại sau hoàn nguyên.

Nếu cấu hình đã bị một quy trình khác thay đổi trong lúc test, không ghi đè bằng snapshot cũ một cách mù quáng. So sánh version và phối hợp với owner để tránh hoàn nguyên thay đổi hợp lệ của hệ thống khác.

### 8.2. Autoscaling, routing và quota

Khôi phục min/max replica, scaling policy, traffic weight, maintenance flag, rate limit và quota về giá trị được ghi nhận. Sau đó xác minh trạng thái runtime, không chỉ đọc cấu hình mong muốn. Có thể cần chờ controller hội tụ và kiểm tra số replica thực tế.

### 8.3. Network rule và fault proxy

Kiểm tra rule ở mọi lớp có thể áp dụng: host, container, service mesh, gateway, cloud network và fault proxy. Một rule được gỡ ở một node không chứng minh mọi đường đã hết impairment. Dùng probe hoặc telemetry tại đúng ranh giới để xác nhận.

### 8.4. Credential và quyền tạm

Sau khi tiến trình thử đã dừng và artifact cần thiết đã lưu, thu hồi token, test account, role binding hoặc secret tạm. Kiểm tra credential không còn được sử dụng bởi job nền. Không xóa secret dùng chung hoặc thay đổi quyền của service account ngoài phạm vi run.

## 9. Kiểm tra cleanup hoàn tất

Cleanup cần có tiêu chí xác minh, không chỉ ghi nhận rằng lệnh xóa đã chạy.

### 9.1. Tiêu chí kỹ thuật

- Không còn workload generator, scheduler hoặc worker thuộc run.
- Fault injection rule và temporary override đã được gỡ.
- Tài nguyên riêng của run đã biến mất hoặc được ghi rõ lý do giữ lại.
- Quota, lease, lock và reservation đã được giải phóng.
- Cấu hình dùng chung khớp trạng thái được phép sau run.
- Queue, consumer, replica và backlog ở trạng thái mong đợi.
- Không còn dữ liệu thử ngoài tập được giữ lại có chủ đích.
- Artifact và cleanup journal được lưu, truy xuất được.

### 9.2. Tiêu chí nghiệp vụ và dữ liệu

- Giao dịch smoke test đầu-cuối thành công.
- Dữ liệu nền không bị thay đổi ngoài phạm vi đã định.
- Không có bản ghi thiếu/trùng chưa được giải thích.
- Trạng thái giữa nguồn dữ liệu chuẩn và downstream đã hội tụ hoặc có deviation được chấp nhận.
- SLI liên quan trở lại ngưỡng baseline trong khoảng ổn định đã định.
- Kết quả RTO/RPO và đối soát đã được lưu trước khi xóa dữ liệu thử.

### 9.3. Xác nhận tài nguyên còn giữ lại

Không phải mọi tài nguyên đều cần xóa ngay. Có thể giữ snapshot, namespace hoặc dữ liệu phục vụ điều tra. Mỗi ngoại lệ cần có:

- Resource ID và Run ID sở hữu.
- Lý do giữ lại và bằng chứng liên quan.
- Owner chịu trách nhiệm.
- Thời hạn xem xét/xóa.
- Quyền truy cập và chính sách bảo vệ dữ liệu.

Tài nguyên được giữ lại phải được phân biệt với tài nguyên bị bỏ quên. Ghi rõ trạng thái `RETAINED_FOR_ANALYSIS` hoặc trạng thái tương đương theo quy ước nhóm.

## 10. Ví dụ: cleanup sau bài kiểm thử failover

Giả sử nhóm chạy test failover cho Order Service. Run tạo một namespace thử, dataset đơn hàng, topic riêng, load generator và fault rule làm một replica không nhận traffic.

### 10.1. Khi run hoàn tất

1. Dừng load generator và ghi số request đã gửi/hoàn tất.
2. Gỡ fault rule và xác nhận replica trở lại trạng thái dự kiến.
3. Chờ request đang xử lý hoàn tất trong deadline; tra cứu operation ID cho request timeout.
4. Xác minh failover và routing đã ổn định; lưu trace, metric, log và timestamp.
5. Đối soát đơn hàng, message `OrderCreated`, consumer offset và trạng thái kho.
6. Lưu kết quả RTO/RPO, snapshot tham chiếu và artifact manifest.
7. Dừng consumer thử, xử lý message còn lại theo cleanup plan.
8. Xóa dataset và topic thuộc riêng Run ID sau khi xác nhận không còn cần cho phân tích.
9. Xóa namespace và giải phóng quota.
10. Chạy smoke test, xác minh cấu hình ban đầu và ghi cleanup report.

### 10.2. Khi runner bị lỗi giữa lúc fault đang bật

1. Ghi trạng thái run là thất bại hoặc bị hủy và giữ lại log/telemetry sẵn có.
2. Dừng load generator bằng cơ chế điều khiển độc lập.
3. Gỡ fault rule hoặc chuyển môi trường sang trạng thái an toàn theo runbook.
4. Kiểm tra request/transaction chưa rõ kết quả; không xóa dataset ngay.
5. Đối soát dữ liệu và xử lý backlog hoặc message dở dang.
6. Lưu bằng chứng lỗi runner, fault event và trạng thái hệ thống.
7. Tiếp tục cleanup từ journal; đánh dấu tài nguyên không dọn được cùng owner.
8. Chỉ chốt cleanup khi các điều kiện bắt buộc đạt hoặc ngoại lệ đã được quản lý.

## 11. Mẫu cleanup plan và journal

### 11.1. Cleanup plan

```yaml
cleanup_plan:
  run_id: RUN-20261210-00127
  owner: reliability-test-team
  preserve_artifacts_before_delete: true
  stop_workload_first: true
  release_faults: true
  reconcile_operations: true
  resource_scope:
    - resource_id: test-namespace-order-001
      type: namespace
      ownership: run-scoped
      action: delete
    - resource_id: order-events-test-001
      type: topic
      ownership: run-scoped
      action: reconcile_then_delete
    - resource_id: order-api-timeout-override
      type: configuration
      ownership: shared
      action: restore_snapshot
    - resource_id: run-metrics-export-001
      type: artifact
      ownership: evidence
      action: retain
  verify:
    no_active_faults: true
    no_active_load_generators: true
    data_reconciled: true
    shared_config_restored: true
    end_to_end_smoke_passed: true
```

Các resource ID và giá trị chỉ minh họa. Trong kế hoạch thực tế, dùng ID chính xác đã được ghi khi tạo tài nguyên. Không đánh dấu điều kiện xác minh là `true` trước khi có bằng chứng.

### 11.2. Cleanup journal

```text
Cleanup ID:
Run ID:
Run terminal state: COMPLETED | FAILED | ABORTED | INVALID
Started at:
Owner:

Step ID:
Resource ID:
Ownership verified:
Action:
Status: PENDING | IN_PROGRESS | COMPLETED | SKIPPED | FAILED
Attempt count:
Started at / finished at:
Verification evidence:
Error and next owner:

Artifacts preserved:
Data reconciliation result:
Active fault check:
Active workload check:
Shared configuration check:
Final smoke test:
Retained resources and expiry:
Cleanup decision: CLEANED | PARTIAL | BLOCKED
```

Journal phải phản ánh trạng thái thực tế. Nếu cleanup một phần, ghi `PARTIAL` hoặc `BLOCKED` theo quy ước, kèm tài nguyên còn lại và owner xử lý. Không đánh dấu `CLEANED` chỉ vì các bước chính đã chạy.

## 12. Những sai lầm thường gặp

- **Chỉ cleanup khi test pass:** để lại fault và tài nguyên khi run fail hoặc bị hủy.
- **Xóa dữ liệu trước khi lưu bằng chứng:** mất khả năng đối soát và điều tra.
- **Purge queue dùng chung:** xóa message thuộc workload hoặc run khác.
- **Xóa theo thời gian hoặc wildcard:** phạm vi có thể bao gồm dữ liệu không thuộc run.
- **Coi timeout là chưa commit:** có thể xóa hoặc tạo lại một giao dịch đã hoàn tất.
- **Chỉ dừng generator:** fault rule, scheduler hoặc worker khác vẫn có thể tiếp tục chạy.
- **Hoàn nguyên mù cấu hình dùng chung:** ghi đè thay đổi hợp lệ được thực hiện bởi quy trình khác.
- **Cleanup không idempotent:** chạy lại có thể tạo thêm side effect hoặc xóa nhầm.
- **Không lưu checkpoint:** runner dừng giữa chừng khiến nhóm không biết bước nào đã hoàn tất.
- **Đánh dấu sạch khi tài nguyên còn tồn tại:** không có bước đọc lại hoặc xác minh runtime.
- **Xóa artifact cùng namespace thử:** mất luôn bằng chứng cần cho báo cáo.
- **Nhầm cleanup với recovery:** tài nguyên đã xóa nhưng dữ liệu hoặc chức năng vẫn chưa đúng.

## 13. Checklist hoàn thành

- [ ] Đã có danh mục tài nguyên và dữ liệu gắn với Experiment ID/Run ID.
- [ ] Đã phân loại tài nguyên riêng, tài nguyên dùng chung và artifact cần giữ.
- [ ] Đã lưu snapshot cấu hình và trạng thái ban đầu trước khi chạy.
- [ ] Đã định nghĩa cleanup path cho `COMPLETED`, `FAILED` và `ABORTED`.
- [ ] Đã dừng workload mới và xác nhận generator/worker thuộc run đã dừng.
- [ ] Đã gỡ fault và xác minh không còn impairment ngoài kế hoạch.
- [ ] Đã xử lý request, transaction, message và job có kết quả chưa rõ.
- [ ] Đã lưu log, metric, trace, fault timeline và kết quả đối soát trước khi xóa.
- [ ] Đã cleanup theo ID/owner chính xác và không ảnh hưởng tài nguyên dùng chung.
- [ ] Quy trình cleanup có idempotency, checkpoint và xử lý lỗi từng phần.
- [ ] Đã hoàn nguyên cấu hình, giải phóng quota/lease và thu hồi quyền tạm.
- [ ] Đã xác minh dữ liệu, queue, backlog, smoke test và baseline sau cleanup.
- [ ] Tài nguyên được giữ lại có owner, lý do và thời hạn rõ.
- [ ] Đã lưu cleanup journal/report và trạng thái cuối cùng chính xác.

Cleanup hoàn tất khi workload và fault đã dừng, tài nguyên thuộc run được xử lý đúng phạm vi, cấu hình dùng chung được hoàn nguyên, dữ liệu đã được đối soát và môi trường đạt tiêu chí sau kiểm thử. Giữ lại bằng chứng cần thiết và ghi rõ mọi ngoại lệ giúp lần chạy tiếp theo bắt đầu từ trạng thái có thể giải thích, kiểm soát và tái lập.
