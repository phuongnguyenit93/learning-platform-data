# Feature flag thay đổi khi công việc đang xử lý

Feature flag cho phép thay đổi hành vi của ứng dụng bằng cấu hình runtime thay vì phải triển khai lại mã nguồn. Một flag có thể bật một thuật toán mới, chuyển traffic sang dependency khác, thay đổi quy tắc tính toán hoặc tắt một chức năng khi xảy ra sự cố. Cơ chế này hỗ trợ rollout và rollback nhanh, nhưng tạo ra một câu hỏi quan trọng: điều gì xảy ra nếu giá trị flag thay đổi trong lúc một công việc đã bắt đầu nhưng chưa hoàn tất?

Một request có thể bắt đầu khi flag đang bật, gọi nhiều service, ghi dữ liệu, chờ callback rồi mới hoàn tất. Nếu mỗi bước đọc lại flag và nhận các giá trị khác nhau, cùng một công việc có thể chạy nửa theo logic cũ, nửa theo logic mới. Với workflow dài, queue worker, transaction nhiều bước hoặc retry, thay đổi này có thể gây kết quả không nhất quán, side effect trùng hoặc không thể phục hồi.

Kiểm thử độ tin cậy cần xác định thời điểm flag được đánh giá, phạm vi hiệu lực của thay đổi và cách xử lý công việc đang chạy. Bài học này thuộc chương **Thời gian và cấu hình** của module **kiểm thử độ tin cậy**, tập trung vào tình huống **Feature flag thay đổi khi công việc đang xử lý**. Mục tiêu là kiểm tra tính nhất quán theo phiên bản cấu hình, khả năng hoàn tất hoặc hủy an toàn, tác động lên retry và dữ liệu, cũng như bằng chứng phục hồi theo SLI/SLO và RTO/RPO.

## 1. Feature flag và vòng đời của một công việc

Feature flag là một quyết định cấu hình được ứng dụng đánh giá theo ngữ cảnh. Giá trị có thể là bật/tắt, một biến thể, một tỷ lệ rollout hoặc một tham số có nhiều lựa chọn.

Ví dụ:
- Bật thuật toán định giá mới cho một nhóm tenant.
- Chuyển một phần request sang API phiên bản mới.
- Tắt chức năng export khi hệ thống đang quá tải.
- Chọn backend cache theo vùng.
- Bật một bước xác minh bổ sung trong quy trình thanh toán.
- Chuyển worker sang định dạng message mới.

Một công việc thường đi qua nhiều giai đoạn:

1. Request được nhận và xác thực.
2. Ứng dụng xác định tenant, user, region và context.
3. Feature flag được đánh giá.
4. Công việc được đưa vào queue hoặc bắt đầu xử lý.
5. Các bước nội bộ và lời gọi dependency diễn ra.
6. Một hoặc nhiều side effect được commit.
7. Công việc hoàn tất hoặc chờ callback.
8. Kết quả được trả về hoặc checkpoint được lưu.

Flag có thể đổi ở bất kỳ thời điểm nào trong chuỗi này. Nếu ứng dụng không định nghĩa thời điểm lấy quyết định, mỗi thành phần có thể đánh giá flag theo thời điểm riêng và tạo ra hành vi không nhất quán.

### 1.1. Flag value không chỉ là true hoặc false

Một quyết định flag thường phụ thuộc vào:
- Flag key và giá trị hiện tại.
- Environment hoặc deployment ring.
- Tenant, user, region hoặc request attributes.
- Percentage rollout và cách chọn cohort.
- Phiên bản cấu hình hoặc revision.
- Thời điểm cấu hình được publish.
- Cache tại SDK hoặc process.
- Fallback khi control plane không truy cập được.

Do đó, ghi log đơn giản rằng flag đang bật là chưa đủ. Bằng chứng cần có flag key, evaluated value, evaluation context đã được làm sạch, config revision và thời điểm đánh giá. Không ghi access token, secret hoặc dữ liệu cá nhân không cần thiết vào log.

## 2. Điều gì có thể xảy ra khi flag đổi giữa chừng?

Giả sử một workflow đặt hàng bắt đầu khi flag dùng thuật toán tính thuế phiên bản A. Sau khi kiểm tra tồn kho, flag được đổi sang phiên bản B. Bước tiếp theo đọc lại flag và dùng B để tính thuế, trong khi bước trước đã tạo reservation theo giả định của A.

Các rủi ro chính:

- **Mixed behavior:** một logical operation dùng nhiều phiên bản logic.
- **Partial transition:** một số bước đã commit theo logic cũ, các bước sau dùng logic mới.
- **Retry inconsistency:** lần thử đầu dùng A, retry dùng B và tạo kết quả khác.
- **Duplicate side effect:** thao tác được thực hiện lại dưới semantics khác sau timeout.
- **State incompatibility:** state/checkpoint tạo bởi phiên bản cũ không được phiên bản mới hiểu đúng.
- **Cohort drift:** cùng một người dùng hoặc workflow bị chuyển giữa các biến thể trong quá trình xử lý.
- **Rollback ambiguity:** tắt flag không thể đảo ngược side effect đã commit.
- **Observability gap:** log không cho biết mỗi bước đã dùng revision nào.

Không phải mọi thay đổi giữa chừng đều sai. Một kill switch có thể cần tác động ngay để dừng một hành vi nguy hiểm. Điều quan trọng là định nghĩa semantics theo loại flag và giai đoạn công việc.

## 3. Chọn semantics: snapshot, live evaluation hay stage boundary

Có ba chiến lược phổ biến. Không có một chiến lược duy nhất phù hợp cho mọi flag.

### 3.1. Snapshot khi bắt đầu logical operation

Ứng dụng đánh giá flag khi nhận công việc và lưu quyết định vào execution context. Mọi bước của logical operation dùng cùng snapshot, kể cả khi flag toàn cục thay đổi sau đó.

Phù hợp khi:
- Các bước phải dùng cùng một thuật toán hoặc schema.
- Workflow kéo dài qua nhiều service.
- Retry cần tái lập cùng semantics.
- Công việc được đưa vào queue và xử lý sau.
- Cần audit tại sao một giao dịch có kết quả cụ thể.

Ưu điểm là hành vi có thể dự đoán và replay. Nhược điểm là một thay đổi khẩn cấp có thể không tác động đến công việc đang chạy cho đến khi công việc hoàn tất hoặc đến safe checkpoint.

Snapshot cần chứa giá trị đã đánh giá và revision, không chỉ flag key. Nếu chỉ lưu key rồi đọc lại giá trị mới khi retry, công việc không còn thực sự dùng snapshot.

### 3.2. Đánh giá lại tại mỗi bước

Mỗi stage đọc giá trị flag hiện tại. Cách này cho phép thay đổi có hiệu lực nhanh trong công việc đang chạy.

Chỉ nên dùng khi:
- Mỗi stage độc lập về semantics.
- Thay đổi có thể áp dụng an toàn tại ranh giới bước.
- State được version hóa và có migration rõ.
- Side effect trước đó tương thích với bước mới.
- Có thể dừng hoặc bù trừ nếu điều kiện mới không còn phù hợp.

Rủi ro là một workflow có thể trộn logic cũ và mới. Nếu dùng chiến lược này, cần ghi revision cho từng stage và định nghĩa chuyển trạng thái hợp lệ.

### 3.3. Đánh giá tại ranh giới stage

Ứng dụng giữ một snapshot cho mỗi stage hoặc mỗi transaction boundary. Khi bắt đầu stage mới, hệ thống có thể đánh giá lại flag; trong một stage, giá trị được giữ ổn định.

Cách này cân bằng giữa khả năng thay đổi nhanh và tính nhất quán, nhưng yêu cầu state machine rõ. Cần xác định stage nào được phép chuyển sang revision mới và stage nào phải hoàn tất bằng revision cũ.

### 3.4. So sánh ba chiến lược

| Chiến lược | Thời điểm đánh giá | Tính nhất quán trong logical operation | Tác động của thay đổi khẩn cấp |
|---|---|---|---|
| Snapshot | Khi nhận/bắt đầu công việc | Cao nếu snapshot được truyền và lưu đầy đủ | Công việc đang chạy thường giữ quyết định cũ |
| Live evaluation | Mỗi lần cần flag | Thấp hơn; có thể trộn revision | Có hiệu lực nhanh nhưng dễ tạo mixed behavior |
| Stage boundary | Khi bắt đầu mỗi stage | Ổn định trong stage, có thể đổi giữa stage | Có hiệu lực tại ranh giới đã định |

Tài liệu thiết kế cần ghi rõ chiến lược cho từng flag quan trọng. Không để hành vi phụ thuộc ngẫu nhiên vào cách SDK cache hoặc vị trí gọi hàm đánh giá.

## 4. Phân loại flag theo tác động vận hành

### 4.1. Release flag

Release flag bật một chức năng mới theo rollout. Thông thường, một logical operation nên giữ cùng biến thể đã chọn để kết quả không thay đổi giữa các bước.

### 4.2. Experiment flag

Experiment flag chọn cohort hoặc treatment. Assignment nên ổn định ở đơn vị thử nghiệm đã chọn, chẳng hạn user, tenant hoặc session. Nếu một user đổi cohort giữa các request, dữ liệu đo experiment sẽ bị nhiễm chéo.

Với workflow dài, lưu experiment assignment hoặc cohort ID cùng operation context. Nếu experiment kết thúc trong khi workflow còn chạy, cần định nghĩa workflow tiếp tục treatment cũ hay chuyển ở checkpoint an toàn.

### 4.3. Operational flag

Operational flag thay đổi cách vận hành như concurrency limit, backend route hoặc mức xử lý. Một số giá trị có thể cập nhật live nếu được thiết kế để thay đổi động. Tuy nhiên, thay đổi phải có giới hạn và tránh làm các request đang chạy sử dụng cấu hình không tương thích.

### 4.4. Kill switch

Kill switch tắt nhanh một chức năng khi có rủi ro. Đây là trường hợp cần cân nhắc đặc biệt: một số công việc đang chạy phải được phép hoàn tất; một số khác cần dừng ngay tại safe point.

Cần định nghĩa:
- Hành vi mới có bị chặn ngay ở admission không?
- Công việc đang chạy có tiếp tục không?
- Có cancellation signal không?
- Nếu đã commit một phần, có compensation không?
- Có giữ lại khả năng đọc hoặc tra cứu trạng thái không?
- Khi bật lại, workflow cũ có được tiếp tục không?

Không giả định tắt flag sẽ đảo ngược side effect đã xảy ra.

## 5. Snapshot phải gắn với logical operation

Một logical operation có thể tạo nhiều request nội bộ và retry. Nếu mỗi request tự đánh giá flag, các bước có thể nhận quyết định khác nhau.

Nên tạo execution context khi bắt đầu:

~~~json
{
  "operation_id": "order-006",
  "flag_snapshot": {
    "tax_engine_v2": {
      "value": true,
      "revision": 184,
      "variant": "v2"
    },
    "inventory_route": {
      "value": "regional",
      "revision": 52
    }
  },
  "started_at_utc": "2026-12-10T03:00:00Z"
}
~~~

Ví dụ trên chỉ minh họa cấu trúc. Context thực tế nên chứa các quyết định cần thiết để tái lập hành vi, nhưng không nên lưu toàn bộ evaluation context nếu nó chứa dữ liệu nhạy cảm hoặc không cần thiết.

Các nguyên tắc:
- Gắn snapshot với logical operation ID.
- Lưu flag key, evaluated value, variant và revision.
- Truyền context qua service call hoặc message.
- Lưu snapshot cùng durable workflow state nếu công việc sống qua restart.
- Retry cùng logical operation dùng snapshot ban đầu, trừ khi policy cho phép chuyển revision tại checkpoint.
- Log revision theo từng stage để điều tra.

Không chỉ truyền một flag boolean nếu logic còn phụ thuộc variant, parameter hoặc targeting rule.

## 6. Queue worker và công việc bắt đầu sau khi flag đã đổi

Một request có thể được enqueue khi flag đang ở revision 10 nhưng worker chỉ xử lý sau khi flag đã lên revision 11.

Cần quyết định semantics tại thời điểm nào:
- **Admission-time semantics:** dùng flag snapshot khi producer nhận công việc.
- **Execution-time semantics:** worker đánh giá flag khi bắt đầu xử lý.
- **Checkpoint-time semantics:** worker giữ revision hiện tại trong một đoạn công việc rồi đánh giá lại ở checkpoint.

Admission-time phù hợp khi producer đã cam kết một contract cụ thể. Execution-time phù hợp khi queue chỉ chứa ý định chung và worker phải dùng policy hiện hành. Checkpoint-time phù hợp với workflow dài có ranh giới chuyển đổi được định nghĩa.

Message nên có schema version và, nếu cần, flag snapshot/revision. Khi worker mới nhận message cũ, nó phải biết cách diễn giải state cũ. Không tự ý đọc flag mới rồi áp vào payload được tạo theo schema cũ nếu chưa có compatibility rule.

### 6.1. Message redelivery và retry

Message có thể được redeliver sau worker crash. Nếu mỗi lần redelivery đánh giá lại flag, cùng một message có thể được xử lý bằng nhiều semantics.

Để xử lý:
- Dùng message ID và logical operation ID ổn định.
- Lưu snapshot hoặc revision trong durable state.
- Định nghĩa retry giữ snapshot hay được phép nâng revision.
- Dùng idempotency để bảo vệ side effect.
- Ghi attempt ID riêng và kết quả cuối cùng.
- Kiểm tra message cũ sau khi rollout hoàn tất.

Nếu cần chuyển workflow sang revision mới, thực hiện migration rõ ràng, có version và audit. Không coi redelivery là một công việc hoàn toàn mới.

## 7. Thay đổi flag giữa các bước có side effect

Một workflow nhiều bước có thể tạo side effect ở nhiều hệ thống. Ví dụ:
1. Giữ chỗ tồn kho.
2. Authorize payment.
3. Tính phí giao hàng.
4. Tạo shipment.
5. Xác nhận đơn hàng.

Nếu flag đổi giữa bước 2 và bước 3, một số bước có thể dùng thuật toán hoặc provider cũ, bước sau dùng provider mới. Điều này chỉ an toàn nếu contract và dữ liệu tương thích.

Cần mô hình hóa state transition và compensation:
- Bước nào đã commit?
- Bước nào có thể retry?
- Bước nào có thể đảo ngược?
- Bước nào cần giữ semantics cũ?
- Nếu kill switch bật, workflow dừng ở đâu?
- Ai chịu trách nhiệm reconciliation?

Saga hoặc workflow orchestration có thể giúp quản lý các bước và compensation. Tuy nhiên, compensation không phải lúc nào cũng đảo ngược hoàn toàn một side effect bên ngoài; có thể chỉ tạo một giao dịch bù tương đương về nghiệp vụ.

## 8. Atomicity và ranh giới commit

Nếu một flag điều khiển nhiều thao tác cần nhất quán, hãy xác định boundary nơi quyết định flag được chốt.

Ví dụ, tính toán một invoice:
- Chọn pricing version.
- Tính line items.
- Áp dụng discount.
- Tính tax.
- Ghi invoice.

Nếu mỗi bước đọc flag độc lập, invoice có thể chứa line item theo pricing version A nhưng discount theo version B. Nên chốt version cho toàn bộ phép tính invoice và lưu nó cùng invoice record.

Nếu flag thay đổi trước khi commit, có thể:
- Tiếp tục theo snapshot cũ nếu contract cho phép.
- Hủy trước commit và khởi động lại toàn bộ bằng revision mới.
- Chuyển ở một checkpoint có migration được định nghĩa.

Không nên đổi semantics âm thầm sau khi đã có side effect không thể đảo ngược.

## 9. Distributed propagation và cache của SDK

Flag service thường có control plane để publish cấu hình và data plane/SDK để ứng dụng đọc. Thay đổi không nhất thiết đến mọi instance cùng lúc.

Các nguồn lệch:
- Polling interval khác nhau.
- Push event bị trễ hoặc mất.
- SDK cache chưa hết TTL.
- Instance mất kết nối với control plane.
- Region nhận config theo thời điểm khác nhau.
- Process restart nạp snapshot cache cũ.
- Config update được áp dụng theo thứ tự khác nhau.

Vì vậy, trong một thời gian có thể tồn tại nhiều revision đồng thời trên các instance. Điều này có thể được chấp nhận nếu policy cho phép, nhưng cần đo và biết revision đang có hiệu lực ở đâu.

### 9.1. Revision tốt hơn timestamp đơn thuần

Nên dùng revision hoặc version tăng đơn điệu từ config authority để xác định thứ tự thay đổi. Timestamp wall clock hữu ích cho audit, nhưng clock skew giữa host có thể làm thứ tự timestamp gây nhầm.

Một instance nên ghi:
- Revision hiện đang nạp.
- Thời điểm nhận revision.
- Thời điểm áp dụng revision.
- Trạng thái đồng bộ.
- Nguồn cấu hình và fallback mode.

Không suy ra rằng instance đã áp dụng config chỉ vì control plane đã publish.

### 9.2. Stale config và partition

Khi SDK mất kết nối với flag service, nó có thể:
- Tiếp tục dùng last-known-good config.
- Dùng default value.
- Fail closed.
- Fail open.
- Tạm từ chối thao tác cần flag.

Lựa chọn phụ thuộc loại flag. Với release flag không nhạy cảm, last-known-good có thể hợp lý. Với flag kiểm soát quyền hoặc kill switch an toàn, fallback có thể cần nghiêm ngặt hơn. Cần ghi rõ policy và kiểm thử mất control plane.

## 10. Thay đổi flag và retry semantics

Retry là phần dễ tạo inconsistency nhất vì một lần thử có thể bắt đầu trước thay đổi, lần sau sau thay đổi.

Ví dụ:
- Attempt 1 dùng payment route A và timeout sau khi provider đã nhận request.
- Flag đổi sang payment route B.
- Attempt 2 dùng route B.
- Cùng logical payment có thể tồn tại hai trạng thái ở hai provider.

Cần quyết định:
- Retry có giữ nguyên route/provider snapshot không?
- Nếu provider cũ không khả dụng, có cho phép chuyển route không?
- Có thể tra cứu trạng thái attempt cũ trước khi thử provider mới không?
- Idempotency key có được chia sẻ giữa route/provider không?
- Ai reconcile nếu hai provider đều nhận request?

Với thao tác có side effect, mặc định an toàn thường là giữ cùng semantics và idempotency identity cho logical operation cho đến khi xác định được kết quả. Chuyển provider cần một protocol migration/fallback có kiểm soát.

### 10.1. Retry không nên biến thành workflow mới

Mỗi retry cần giữ operation ID gốc và ghi attempt ID mới. Nếu retry tạo operation ID mới, hệ thống có thể mất khả năng deduplicate và đối soát.

Khi flag đổi:
- Ghi revision của attempt.
- Ghi revision đã được chốt cho logical operation.
- Phân biệt policy override có chủ đích với drift ngoài ý muốn.
- Không tự đổi cohort hoặc variant của operation cũ.

## 11. Kill switch và cancellation an toàn

Kill switch có thể dùng để ngăn nhận công việc mới hoặc dừng một chức năng đang chạy. Cần phân biệt:

- **Admission stop:** không nhận logical operation mới.
- **Stage stop:** không bắt đầu stage tiếp theo.
- **Cooperative cancellation:** gửi tín hiệu để công việc dừng tại safe point.
- **Immediate abort:** chấm dứt xử lý ngay, chỉ phù hợp khi cleanup và consistency đã được bảo đảm.
- **Drain:** ngừng nhận việc mới nhưng cho công việc đang chạy hoàn tất.
- **Compensation:** thực hiện hành động bù cho side effect đã commit.

Một kill switch cho chức năng không an toàn có thể yêu cầu admission stop ngay và cooperative cancellation tại checkpoint. Với transaction đang ở giữa commit, việc dừng process đột ngột có thể làm kết quả không rõ. Cần định nghĩa cách truy vấn trạng thái và reconcile.

### 11.1. Drain trước khi tắt

Đối với worker hoặc pipeline, một chiến lược có thể là:
1. Tắt admission cho job mới.
2. Đánh dấu worker đang drain.
3. Cho công việc đang chạy hoàn tất trong deadline.
4. Dừng tại checkpoint nếu vượt thời gian.
5. Lưu state và idempotency record.
6. Xác minh queue và transaction.
7. Tắt chức năng hoặc route cũ.

Nếu cần dừng khẩn cấp ngay, cần có đường xử lý riêng để không mất công việc đã nhận hoặc để lại side effect không rõ.

## 12. Tương thích giữa revision cũ và mới

Trong rollout, nhiều instance có thể chạy code version khác nhau hoặc config revision khác nhau. Một workflow bắt đầu ở code cũ nhưng tiếp tục trên worker mới có thể gặp state incompatibility.

Cần kiểm tra:
- Message schema có tương thích ngược không?
- State được serialize có version không?
- Worker mới có thể đọc checkpoint cũ không?
- Flag revision cũ còn được hỗ trợ trong thời gian tối đa của workflow không?
- Rollback code có đọc được state do version mới tạo không?
- Database schema có hỗ trợ cả hai phiên bản không?

Với workflow dài, không thể xóa ngay logic cũ chỉ vì rollout đã đạt 100%. Công việc cũ có thể còn sống nhiều giờ hoặc nhiều ngày. Cần giữ compatibility window hoặc cung cấp migration rõ ràng.

### 12.1. Version pinning và migration

Version pinning giữ một operation ở revision đã chọn. Migration chuyển state sang revision mới bằng một bước có kiểm tra và audit.

Migration cần:
- Điều kiện bắt đầu rõ.
- Version nguồn và đích.
- Kiểm tra state trước khi chuyển.
- Thao tác idempotent hoặc có thể resume.
- Cách rollback hoặc compensation.
- Bằng chứng rằng không còn worker cũ ghi state sau migration.

Không sửa snapshot đang được dùng bởi worker khác mà không có concurrency control.

## 13. Flag targeting và cohort stability

Flag có thể nhắm theo user, tenant, region hoặc percentage. Nếu evaluation context thay đổi giữa các request, một logical operation có thể đổi cohort.

Ví dụ, percentage rollout dùng hash user ID để chọn 10% user. Nếu một bước dùng session ID và bước khác dùng request ID, cùng người dùng có thể nhận hai biến thể khác nhau.

Cần:
- Chọn một stable assignment key.
- Giữ cohort ID trong logical operation context.
- Ghi targeting rule revision.
- Xác định hành vi khi user/tenant attribute thay đổi giữa workflow.
- Kiểm tra region failover không làm cohort thay đổi ngoài ý muốn.
- Không dùng dữ liệu định danh nhạy cảm không cần thiết làm log key.

Với experiment, cần xác định đơn vị randomization: user, tenant, session hay request. Đơn vị này phải nhất quán với phân tích kết quả.

## 14. Tương tác giữa nhiều feature flag

Một công việc có thể chịu nhiều flag cùng lúc: pricing algorithm, inventory route, payment provider và workflow schema. Thay đổi một flag có thể làm tổ hợp cấu hình không hợp lệ.

Ví dụ:
- Flag A bật schema message v2.
- Flag B bật worker parser v2.
- Nếu A bật trước B, message mới có thể đến worker chưa hiểu schema.
- Nếu B bật trước A, worker mới có thể đọc cả schema cũ và mới.
- Rollback B trong khi A vẫn bật có thể làm hệ thống không tương thích.

Cần xác định dependency giữa flags và thứ tự rollout. Có thể dùng một configuration bundle hoặc compatibility gate để publish tổ hợp hợp lệ như một revision nguyên tử.

Kiểm thử:
- Các tổ hợp flag hợp lệ và không hợp lệ.
- Thứ tự bật/tắt.
- Rollback một flag trong khi flag phụ thuộc vẫn bật.
- Instance nhận bundle khác thời điểm.
- Workflow đang chạy qua lúc bundle đổi.

Không gian tổ hợp tăng nhanh khi có nhiều flag. Ưu tiên kiểm thử các dependency, đường chuyển trạng thái và tổ hợp có rủi ro cao thay vì chỉ thử từng flag độc lập.

## 15. Observability và bằng chứng cần lưu

Mỗi logical operation cần có đủ metadata để trả lời: nó đã chạy bằng quyết định flag nào, ở revision nào, tại stage nào và thay đổi xảy ra khi nào?

Nên ghi:
- Logical operation ID và attempt ID.
- Flag key, evaluated value và variant.
- Config revision và targeting rule revision.
- Evaluation time và stage name.
- Code version, worker version và schema version.
- Config propagation state nếu có liên quan.
- Cancellation/kill-switch event.
- Side effect ID, transaction ID và idempotency key đã giả danh.
- State transition và checkpoint version.
- Kết quả cuối cùng và recovery outcome.

Timestamp sự kiện nên dùng UTC; duration nội bộ đo bằng monotonic clock trong cùng clock domain. Revision là căn cứ chính để xác định thứ tự config; không chỉ dựa vào timestamp giữa nhiều host.

Không log toàn bộ context nếu có token, email, thông tin thanh toán hoặc dữ liệu nhạy cảm. Dùng test IDs, redaction và correlation ID an toàn.

## 16. Thiết kế kịch bản kiểm thử feature flag đổi giữa chừng

Một test tốt cần chọn đúng điểm thay đổi trong vòng đời công việc và xác định hành vi mong đợi.

### 16.1. Xác định giả thuyết

Ví dụ: “Khi flag pricing_v2 đổi từ off sang on sau khi order workflow đã bắt đầu, logical order hiện tại giữ snapshot ban đầu đến khi hoàn tất; order mới dùng revision mới; retry không đổi pricing semantics; mọi side effect được đối soát.”

### 16.2. Ghi baseline

- Flag value và revision hiện tại.
- SDK cache TTL và propagation mechanism.
- Số instance/worker và code version.
- Workload, concurrency và operation mix.
- Workflow duration và checkpoint locations.
- Retry policy, idempotency và side effect map.
- SLI/SLO và data invariants.

### 16.3. Tạo công việc đang chạy

Khởi động logical operation và giữ nó tại một checkpoint đã biết. Ghi snapshot, revision, operation ID và stage.

### 16.4. Đổi flag có kiểm soát

Publish revision mới trong khi operation đang xử lý. Chọn thời điểm:
- Sau admission nhưng trước queue.
- Trong queue trước khi worker nhận.
- Trong một dependency call đang chờ.
- Giữa hai stage có side effect.
- Trong lúc retry.
- Sau process restart trước khi resume.

Mỗi lần chỉ thay đổi một yếu tố để xác định nguyên nhân.

### 16.5. Quan sát và xác minh

- Các stage dùng revision nào?
- Worker khác có nhận revision mới chưa?
- Logical operation cũ có giữ snapshot đúng policy?
- Operation mới có dùng revision mới?
- Retry có giữ semantics và idempotency identity?
- Kill switch có dừng ở safe point?
- Có state incompatibility hoặc side effect trùng?
- SLI/SLO và queue có bị ảnh hưởng?

### 16.6. Phục hồi

- Hoàn tất hoặc hủy công việc theo policy.
- Reconcile side effect và checkpoint.
- Xác minh flag revision trên các instance.
- Drain queue nếu rollout yêu cầu.
- Kiểm tra không còn workflow dùng revision không được hỗ trợ.
- Đo thời gian ổn định sau khi thay đổi.

## 17. Ma trận kịch bản fault injection và thay đổi cấu hình

| Kịch bản | Thời điểm đổi flag | Điều cần xác minh |
|---|---|---|
| Đổi sau admission | Sau khi request đã nhận | Snapshot của operation có được giữ không? |
| Đổi khi đang ở queue | Producer đã enqueue, worker chưa chạy | Dùng admission-time hay execution-time semantics? |
| Đổi giữa hai stage | Một stage đã commit | Stage tiếp theo có chuyển revision an toàn không? |
| Đổi khi dependency call đang chờ | Request chưa biết kết quả | Retry/fallback có giữ cùng provider và idempotency không? |
| Đổi trong retry | Attempt đầu fail, attempt sau chuẩn bị chạy | Logical operation có đổi semantics ngoài policy không? |
| Đổi khi worker restart | Checkpoint được resume trên process mới | Snapshot/revision có được phục hồi từ durable state không? |
| Kill switch trong workflow | Công việc đã có side effect một phần | Admission stop, cancellation, drain hoặc compensation có đúng không? |
| Config propagation chậm | Instance nhận revision ở thời điểm khác nhau | Revision được quan sát và mixed-version window có được quản lý không? |
| Flag service unavailable | SDK mất control-plane | Last-known-good/fail-open/fail-closed đúng policy không? |
| Rollback code/config | Workflow cũ còn đang chạy | State và message có tương thích không? |
| Targeting attribute đổi | User/tenant context thay đổi | Cohort của logical operation có ổn định không? |
| Nhiều flag phụ thuộc | Bundle cập nhật không đồng thời | Có tổ hợp cấu hình không hợp lệ không? |

Không chỉ kiểm tra giá trị cuối cùng sau rollout. Cần ghi nhận tất cả revision và transition trong lúc công việc còn sống.

## 18. Ví dụ: thay đổi flag trong workflow thanh toán

Giả sử workflow thanh toán có các bước:
1. Nhận order.
2. Chọn payment provider.
3. Gửi authorization.
4. Ghi trạng thái authorization.
5. Capture payment.
6. Hoàn tất order.

Flag payment_route đang chọn provider A. Một order bắt đầu và đã gửi authorization đến A. Trong lúc chờ response, vận hành bật flag để chuyển traffic mới sang provider B.

Nếu retry của order cũ tự đọc flag mới, nó có thể gửi cùng logical payment sang B trong khi A đã xử lý request nhưng response bị mất. Hệ thống có nguy cơ hai provider cùng giữ authorization.

Một policy an toàn có thể:
- Gắn provider A và config revision vào operation snapshot khi order bắt đầu.
- Retry/lookup trạng thái ở provider A bằng cùng idempotency key.
- Các order mới sau revision mới dùng provider B.
- Chỉ chuyển order cũ sang B khi có protocol migration rõ ràng và đã xác định trạng thái ở A.
- Ghi audit và reconcile authorization/capture trước khi hoàn tất.

Nếu flag là kill switch để ngăn payment mới, admission stop có thể áp dụng ngay cho order mới; order đang chờ authorization cần xử lý theo policy riêng thay vì đổi provider một cách ngầm định.

## 19. Ví dụ: thay đổi flag trong worker xử lý message

Một producer tạo message theo schema v1 và enqueue. Flag chuyển sang schema v2 trước khi worker lấy message.

Có hai thiết kế hợp lệ tùy contract:
- Message mang schema version và worker hỗ trợ cả v1/v2; worker dùng parser theo version trong message.
- Producer snapshot config và message ghi rõ processing mode; worker xử lý theo mode đã chốt.

Thiết kế rủi ro là worker đọc flag hiện tại rồi giả định mọi message đều theo schema v2. Message cũ có thể bị parse sai hoặc bị drop.

Khi worker crash và message được redeliver, cùng message phải giữ semantics đã chọn hoặc có migration rõ. Không đánh giá lại flag rồi chuyển message sang một cách xử lý khác mà không ghi nhận.

## 20. Tiêu chí đạt và điều kiện dừng

### Tiêu chí đạt

- Mỗi flag quan trọng có semantics rõ: snapshot, live hoặc stage boundary.
- Logical operation giữ đúng revision theo policy đã định.
- Operation mới nhận revision mới sau khi config được áp dụng.
- Queue worker và retry phục hồi snapshot/revision đúng.
- Không có mixed behavior ngoài các stage được cho phép.
- Kill switch chặn công việc mới và xử lý công việc đang chạy theo policy.
- Không có duplicate, missing hoặc side effect không rõ trạng thái.
- State, message và schema tương thích qua rollout/rollback.
- Config propagation delay được đo và nằm trong giới hạn.
- SLI/SLO được duy trì hoặc degraded mode được áp dụng.
- Sau thay đổi, workflow đạt stable window và dữ liệu được đối soát.

### Điều kiện dừng

- Phát hiện side effect trùng hoặc mất.
- Một logical operation dùng revision không tương thích và không có migration.
- State transition vi phạm invariant.
- Kill switch không chặn được hành vi nguy hiểm theo thời hạn đã định.
- Config update lan ngoài environment hoặc tenant thử nghiệm.
- SLI quan trọng vượt safety threshold.
- Không thể xác định revision hoặc audit trail của operation.
- Rollback không thể phục hồi state an toàn.

Stop condition phải được xác định trước khi publish flag change trong bài test.

## 21. Đọc kết quả và phân loại vấn đề

- **Snapshot preserved:** operation cũ giữ revision ban đầu, operation mới dùng revision mới theo đúng policy.
- **Unexpected live drift:** các stage của một operation tự đổi giá trị vì đọc flag độc lập.
- **Propagation lag:** instance áp dụng revision mới chậm hơn giới hạn.
- **Stale SDK cache:** worker tiếp tục dùng revision cũ ngoài cửa sổ cho phép.
- **Queue semantic mismatch:** message được tạo theo contract cũ nhưng worker xử lý theo flag mới không tương thích.
- **Retry drift:** attempt sau đổi provider/algorithm ngoài policy.
- **Unsafe kill switch:** công việc mới vẫn được nhận hoặc công việc đang chạy bị dừng giữa side effect.
- **Rollback incompatibility:** code/config cũ không đọc được state mới.
- **Cohort contamination:** cùng đơn vị thử nghiệm đổi variant giữa workflow.
- **Audit gap:** không thể tái dựng revision và quyết định flag đã áp dụng.

Báo cáo nên phân biệt lỗi ứng dụng với propagation delay của control plane và nêu rõ phạm vi workflow bị ảnh hưởng. Không kết luận rollout thành công chỉ vì phần trăm instance đã nhận revision mới đạt 100%; các workflow cũ có thể vẫn đang chạy.

## 22. Mẫu đặc tả thí nghiệm

~~~yaml
experiment_id: REL-FLAG-INFLIGHT-006
scenario: feature-flag-change-during-workflow
objective: Verify stable flag semantics for in-flight operations

scope:
  environment: reliability-test
  workflow: checkout-payment
  flag_key: payment_route_v2
  logical_operation_id: test-order-006

initial_config:
  revision: 41
  flag_value: provider-a
  evaluation_policy: snapshot-at-operation-start

workload:
  concurrent_operations: 20
  operation_mix: checkout-payment-v3
  include_retry: true
  include_worker_restart: true

injection:
  type: publish-flag-revision
  new_revision: 42
  new_value: provider-b
  timing: after-authorization-request-before-result-persist
  target_environment: reliability-test

expected_behavior:
  - Existing operation retains provider-a snapshot
  - New operations use provider-b after revision 42 is applied
  - Retry of existing operation uses the same idempotency identity
  - Provider status is reconciled before any route migration
  - No duplicate authorization or capture is created

observations:
  - evaluated_flag_value_by_operation
  - config_revision_by_instance
  - config_apply_timestamp
  - sdk_cache_age
  - operation_stage_revision
  - retry_attempt_revision
  - payment_authorization_count
  - duplicate_side_effect_count
  - workflow_resume_count
  - checkout_success_rate
  - p95_latency
  - recovery_duration

acceptance:
  - In-flight operations follow the declared snapshot policy
  - New operations use the new revision after propagation
  - No operation has an unexplained mixed revision
  - No duplicate or missing payment side effect
  - Queue and retry processing remain bounded
  - Critical journey meets the approved SLO

stop_conditions:
  - Duplicate payment side effect detected
  - Operation revision cannot be determined
  - Flag change escapes test environment
  - Critical data invariant is violated
  - Safety SLI exceeds stop threshold

recovery:
  - Stop admission if required by the kill-switch policy
  - Reconcile all in-flight operation IDs
  - Verify provider authorization and capture state
  - Confirm config revision on all test instances
  - Drain or resume queued work according to its snapshot
  - Verify stable SLI window

evidence:
  - Flag audit events and revision history
  - Operation context and stage logs
  - Queue and worker attempt records
  - Provider test audit
  - Transaction reconciliation report
  - UTC timeline and run manifest
~~~

Các giá trị trong manifest là ví dụ. Thay revision, provider, concurrency, timeout và ngưỡng theo môi trường thử. Không dùng provider thật hoặc giao dịch thật để kiểm tra side effect.

## 23. Checklist kiểm thử feature flag đổi giữa chừng

- [ ] Đã phân loại flag là release, experiment, operational hay kill switch.
- [ ] Đã định nghĩa semantics snapshot, live evaluation hoặc stage boundary.
- [ ] Logical operation có ID ổn định và execution context rõ.
- [ ] Snapshot lưu evaluated value, variant và config revision.
- [ ] Queue message và durable workflow state giữ đúng revision cần thiết.
- [ ] Retry dùng đúng semantics và idempotency identity.
- [ ] Side effect, transaction và compensation được xác định.
- [ ] Kill switch có admission stop, cancellation, drain hoặc compensation policy.
- [ ] Config propagation, SDK cache và stale revision được đo.
- [ ] Flag targeting/cohort ổn định theo đơn vị randomization.
- [ ] Nhiều flag phụ thuộc có thứ tự rollout và compatibility rule.
- [ ] Code rollback đọc được state/message đang tồn tại.
- [ ] Audit trail ghi revision theo operation và stage.
- [ ] Đã thử thay đổi flag ở admission, queue, giữa stage, retry và worker restart.
- [ ] Không có duplicate/missing side effect hoặc state transition sai.
- [ ] SLI/SLO, recovery time và stable window được xác minh.
- [ ] Stop conditions và cách đối soát đã được chuẩn bị.

## 24. Ghi nhớ

Feature flag có thể thay đổi trong khi request, workflow hoặc message vẫn đang được xử lý. Nếu các stage tự đọc giá trị hiện tại mà không có semantics rõ, một logical operation có thể trộn nhiều revision, gây sai dữ liệu, retry không nhất quán hoặc side effect trùng.

Hãy chọn rõ snapshot, live evaluation hay stage boundary cho từng loại flag. Gắn quyết định với logical operation ID, lưu revision trong durable state, truyền qua queue và retry, đồng thời định nghĩa kill switch tại safe point. Kiểm thử thay đổi flag ở nhiều thời điểm trong vòng đời công việc, đo propagation và SLI/SLO, rồi đối soát state và side effect trước khi kết luận hệ thống phục hồi an toàn.
