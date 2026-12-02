# Phân biệt rollback mã nguồn, migration ngược và khôi phục từ bản sao lưu

## 1. Vì sao cần phân biệt ba cách phục hồi?

Trong module **DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY**, người học so sánh Recreate, Rolling Update, Blue-Green và Canary theo downtime, tài nguyên và mức rủi ro; đồng thời thực hành chuyển lưu lượng, kiểm tra sức khỏe, quan sát bản phát hành, bảo đảm tương thích dữ liệu và rollback trên Kubernetes hoặc cloud. Khi một release có thay đổi database, đưa ứng dụng về phiên bản cũ không tự động đưa dữ liệu về trạng thái cũ.

Ba hành động thường bị gọi chung là “rollback” nhưng có mục tiêu và hậu quả khác nhau:

1. **Rollback mã nguồn (application rollback):** triển khai lại artifact ứng dụng trước đó.
2. **Migration ngược (down migration):** chạy một thay đổi database được thiết kế để đảo ngược migration trước.
3. **Khôi phục từ bản sao lưu (backup restore):** phục hồi database từ snapshot, backup hoặc một thời điểm được lưu giữ.

Chúng không thay thế lẫn nhau. Một binary cũ có thể chạy được với schema mới; down migration có thể làm mất dữ liệu mới; restore có thể đưa database về trước thời điểm release và làm mất giao dịch hợp lệ phát sinh sau đó.

Ví dụ: release V2 thêm cột `preferred_currency`, ứng dụng bắt đầu ghi dữ liệu vào cột mới. Sau đó phát hiện lỗi tính phí. Có thể rollback binary về V1 nếu V1 vẫn hoạt động với schema đã thêm cột. Chạy down migration xóa cột có thể làm mất dữ liệu currency đã ghi. Restore backup trước release có thể xóa cả đơn hàng và thanh toán hợp lệ phát sinh sau backup. Mỗi lựa chọn cần một đánh giá riêng.

Sau bài học, người học có thể:

1. Giải thích sự khác nhau giữa rollback ứng dụng, down migration và backup restore.
2. Xác định điều kiện để binary cũ tiếp tục chạy trên schema mới.
3. Đánh giá một down migration có đảo ngược an toàn hay làm mất dữ liệu.
4. Chọn giữa rollback, roll forward và restore theo loại sự cố.
5. Thiết kế migration tương thích bằng expand–migrate–contract.
6. Hiểu RPO, RTO và tác động của việc restore tới dữ liệu phát sinh sau điểm phục hồi.
7. Kiểm tra tính nhất quán, độ đầy đủ và khả năng khôi phục của backup.
8. Lập runbook phục hồi có kiểm soát cho ứng dụng và database trên Kubernetes hoặc cloud.

## 2. Ba khái niệm, ba phạm vi tác động

### 2.1. Rollback mã nguồn

Rollback mã nguồn đưa ứng dụng về artifact đã phát hành trước đó, thường bằng cách triển khai lại image digest hoặc package đã lưu. Nó thay đổi code đang chạy, cấu hình ứng dụng hoặc traffic routing.

Rollback ứng dụng có thể phù hợp khi:

- Bản mới gây lỗi logic hoặc hiệu năng.
- Lỗi nằm trong code và phiên bản cũ vẫn tương thích với database hiện tại.
- Schema chỉ được mở rộng theo cách cũ có thể bỏ qua.
- Dữ liệu được ghi bởi bản mới vẫn có thể được bản cũ đọc và xử lý đúng.
- Dependency và message contract vẫn tương thích.

Rollback binary không tự hoàn tác:

- Cột, bảng, index, constraint hoặc dữ liệu đã migration.
- Event/message đã phát ra broker.
- Side effect đã xảy ra ở hệ thống ngoài.
- Cache hoặc session đã ghi theo định dạng mới.
- Dữ liệu đã bị xóa hoặc chuyển đổi không thể đảo ngược.

### 2.2. Migration ngược

Down migration là script hoặc thao tác database nhằm đảo ngược một migration trước đó. Ví dụ:

- Thêm cột thì down migration có thể xóa cột.
- Tạo index thì down migration có thể drop index.
- Thêm bảng thì down migration có thể drop bảng.
- Chuyển dữ liệu từ cột cũ sang cột mới thì down migration có thể chuyển dữ liệu trở lại nếu thông tin vẫn đầy đủ.

Down migration chỉ an toàn khi có thể khôi phục cấu trúc và dữ liệu theo yêu cầu. Nhiều migration không có phép đảo ngược chính xác. Nếu đã gộp nhiều trường vào một field, xóa dữ liệu nguồn hoặc chuẩn hóa làm mất thông tin, không thể suy ra trạng thái ban đầu chỉ bằng một câu lệnh SQL.

### 2.3. Backup restore

Backup restore phục hồi database từ một bản backup hoặc từ backup kết hợp log giao dịch tới một thời điểm. Nó thay thế hoặc tạo lại trạng thái database theo điểm phục hồi đã chọn.

Restore phù hợp khi:

- Database bị mất hoặc hỏng dữ liệu.
- Có thao tác xóa/sửa nhầm trên diện rộng.
- Migration gây hỏng dữ liệu và không thể sửa an toàn bằng roll forward.
- Cần phục hồi một database hoặc môi trường sau sự cố nghiêm trọng.

Restore thường có phạm vi ảnh hưởng rộng. Nếu phục hồi đè lên database hiện tại, các ghi nhận hợp lệ sau điểm backup có thể biến mất. Trong nhiều hệ thống, an toàn hơn là restore sang một database/instance mới, kiểm tra rồi mới chuyển traffic hoặc connection string.

### 2.4. Bảng so sánh

| Tiêu chí | Rollback mã nguồn | Migration ngược | Backup restore |
|---|---|---|---|
| Thay đổi chính | Artifact/code đang chạy | Schema và/hoặc dữ liệu | Toàn bộ trạng thái DB theo điểm phục hồi |
| Có tự hoàn tác dữ liệu? | Không | Có thể, tùy script và tính đảo ngược | Phục hồi trạng thái cũ; dữ liệu sau điểm phục hồi có thể mất |
| Tốc độ | Thường nhanh nếu artifact sẵn có | Phụ thuộc migration, lock và dung lượng dữ liệu | Phụ thuộc dung lượng, hạ tầng và log cần replay |
| Downtime | Có thể thấp với rolling/blue-green | Có thể cần lock hoặc thời gian xử lý | Có thể dài nếu phải restore và cutover |
| Rủi ro chính | Binary cũ không tương thích schema/data mới | Mất dữ liệu, lock, đảo ngược không đầy đủ | Mất giao dịch sau điểm phục hồi, sai lệch hệ thống liên quan |
| Dùng khi | Lỗi nằm ở code và schema vẫn tương thích | Cần đảo ngược một thay đổi DB có thể đảo ngược | Database hỏng/mất dữ liệu cần phục hồi tới điểm tin cậy |
| Bằng chứng cần có | Artifact cũ, compatibility test, health | Down script đã thử và dữ liệu có thể đảo | Backup hợp lệ, restore test, RPO/RTO và kế hoạch cutover |

Một incident có thể cần nhiều hành động phối hợp, nhưng phải xác định rõ thứ tự và phạm vi. Ví dụ, restore database rồi mới chạy binary cũ có thể hợp lý trong một số tình huống, nhưng chỉ khi binary và schema tại điểm restore tương thích.

## 3. Tại sao rollback code thường không đủ?

### 3.1. Schema đã tiến về phía trước

Giả sử schema V1 có bảng orders với cột amount. Migration V2 thêm currency và cột amount_minor. Ứng dụng V2 ghi cả hai cột. Nếu binary V1 chỉ đọc amount, có thể rollback code về V1 mà không cần down migration, miễn là:

- Cột amount vẫn tồn tại và được cập nhật chính xác.
- Constraint mới không khiến thao tác của V1 thất bại.
- Trigger hoặc default không thay đổi semantics.
- V2 không xóa hoặc ngừng đồng bộ dữ liệu mà V1 cần.
- Index/lock/permission mới không ảnh hưởng tới truy vấn cũ.

Nếu V2 đã ngừng ghi amount và chỉ ghi amount_minor, binary V1 có thể đọc giá trị cũ đã lỗi thời hoặc null. Rollback binary sẽ đưa code cũ về nhưng không tái tạo dữ liệu mà code cũ cần.

### 3.2. Dữ liệu mới có thể không biểu diễn được bằng mô hình cũ

Giả sử V2 hỗ trợ nhiều loại trạng thái đơn hàng hơn. V1 chỉ hiểu CREATED, PAID và CANCELLED. Nếu V2 ghi trạng thái DISPUTED, binary V1 có thể lỗi hoặc diễn giải sai.

Tương tự, V2 có thể lưu một loại dữ liệu mới mà schema cũ không có chỗ chứa. Down migration có thể buộc phải loại bỏ giá trị đó, nhưng điều này làm mất thông tin nghiệp vụ.

Trước khi rollback binary, cần kiểm tra dữ liệu đã được tạo bởi candidate, không chỉ kiểm tra cấu trúc schema.

### 3.3. Side effect ngoài database

Một phiên bản mới có thể:

- Gửi email hoặc SMS.
- Phát event lên broker.
- Gửi yêu cầu tới payment provider.
- Tạo file trên object storage.
- Kích hoạt job hoặc workflow bên ngoài.

Rollback binary không thu hồi được những side effect đã hoàn tất. Nếu V2 phát event sai rồi rollback, consumer vẫn có thể xử lý event đó sau này. Cần một hành động bù trừ (compensation), deduplication hoặc forward fix tùy nghiệp vụ.

### 3.4. Binary cũ và mới cùng tồn tại

Trong Rolling Update, Blue-Green hoặc Canary, nhiều phiên bản có thể cùng chạy. Một Pod V1 có thể đọc dữ liệu do Pod V2 ghi. Vì vậy, compatibility cần được thiết kế cho cả giai đoạn mixed-version, không chỉ cho thời điểm sau deploy.

Một nguyên tắc thực tế là mở rộng schema trước, triển khai code tương thích, chuyển dữ liệu dần, rồi chỉ xóa cấu trúc cũ khi hết cửa sổ rollback.

## 4. Expand–migrate–contract giúp giảm nhu cầu down migration

Expand–migrate–contract là chiến lược thay đổi schema theo nhiều giai đoạn để phiên bản cũ và mới cùng hoạt động trong thời gian chuyển tiếp.

### 4.1. Expand: mở rộng schema

Thêm cấu trúc mới mà không làm code cũ lỗi:

- Thêm cột nullable hoặc có default phù hợp.
- Tạo bảng mới.
- Thêm index theo cách ít ảnh hưởng tới workload.
- Giữ lại cột và constraint cũ trong thời gian chuyển tiếp.

Không thêm constraint bắt buộc ngay nếu dữ liệu cũ chưa được backfill. Không đổi tên hoặc drop cột đang được code cũ sử dụng.

### 4.2. Migrate: chuyển code và dữ liệu

Triển khai code có thể đọc/ghi cả dạng cũ và mới. Backfill dữ liệu theo batch, có checkpoint, giới hạn tốc độ và khả năng resume.

Ví dụ chuyển từ `amount` sang `amount_minor`:

1. Thêm `amount_minor` nullable.
2. Deploy code đọc `amount_minor` nếu có, nếu không thì đọc `amount`.
3. Trong giai đoạn chuyển tiếp, ghi đồng thời cả hai field hoặc dùng một nguồn sự thật có đồng bộ rõ ràng.
4. Backfill các record cũ theo batch.
5. Đối chiếu số lượng record và tổng giá trị.
6. Chuyển code đọc field mới làm nguồn chính.
7. Theo dõi để xác nhận không còn truy vấn phụ thuộc field cũ.

Dual-write có thể tạo sai lệch nếu một lần ghi thành công ở cột này nhưng thất bại ở cột kia. Cần transaction, outbox, cơ chế đồng bộ hoặc reconciliation phù hợp; không coi dual-write là an toàn mặc định.

### 4.3. Contract: loại bỏ cấu trúc cũ

Chỉ sau khi mọi ứng dụng, worker, báo cáo và job đã chuyển mới:

- Ngừng ghi field cũ.
- Xác nhận không còn consumer đọc field cũ.
- Chờ hết cửa sổ rollback và thời gian lưu trữ cần thiết.
- Drop cột/bảng cũ trong một migration riêng.

Contract thường là bước khó đảo ngược nhất. Nên tách nó khỏi release chuyển đổi chính để có thời gian xác minh.

~~~mermaid
flowchart TD
    A["Schema V1: chỉ có amount"] --> B["Expand: thêm amount_minor"]
    B --> C["Deploy code tương thích V1/V2"]
    C --> D["Backfill và đối chiếu dữ liệu"]
    D --> E["Chuyển đọc/ghi sang amount_minor"]
    E --> F["Theo dõi hết cửa sổ rollback"]
    F --> G["Contract: bỏ amount cũ"]
~~~

### 4.4. Lợi ích và giới hạn

Chiến lược này thường cho phép rollback code mà không phải chạy down migration. Tuy nhiên, nó cần thời gian duy trì schema kép, code tương thích và telemetry tốt. Nếu dữ liệu mới không thể biểu diễn trong schema cũ, rollback vẫn có thể cần forward fix hoặc chuyển đổi dữ liệu.

## 5. Khi nào nên rollback code?

Rollback code là lựa chọn đầu tiên khi lỗi thuộc về ứng dụng và database vẫn ở trạng thái hợp lệ, tương thích với artifact trước.

Trước khi thực hiện, xác nhận:

- Artifact cũ có sẵn và xác định bằng digest bất biến.
- Schema hiện tại vẫn hỗ trợ binary cũ.
- Dữ liệu được ghi bởi phiên bản mới không làm binary cũ đọc sai.
- Migration không tạo constraint hoặc trigger phá code cũ.
- Consumer/producer và message schema vẫn tương thích.
- Các side effect đã xảy ra được nhận diện và xử lý.
- Phiên bản cũ còn đủ capacity và dependency hoạt động.

### 5.1. Quy trình rollback ứng dụng

1. Pause việc mở rộng rollout và ngừng phát hành thêm traffic tới candidate.
2. Xác định release ID, image digest và thời điểm bắt đầu lỗi.
3. Kiểm tra schema version hiện tại và migration đã chạy.
4. Xác nhận binary cũ tương thích với schema/data hiện tại.
5. Chuyển traffic về phiên bản ổn định hoặc deploy lại artifact cũ.
6. Drain request/connection đang chạy trên phiên bản lỗi.
7. Kiểm tra health, error rate, latency và nghiệp vụ.
8. Theo dõi queue, background worker, event và side effect.
9. Lưu log, trace và thông tin incident trước khi dọn candidate.
10. Ghi quyết định và nguyên nhân.

Ví dụ Kubernetes dùng image digest cũ:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
spec:
  template:
    spec:
      containers:
        - name: app
          image: registry.example.com/orders-api@sha256:PREVIOUS_APPROVED_DIGEST
~~~

Đây là ví dụ rút gọn. Khi rollback, phải dùng manifest hoặc release artifact đã được kiểm thử, không thay digest bằng tag mutable như latest. Với GitOps, cập nhật desired state về release trước theo quy trình của hệ thống và xác minh controller hội tụ.

### 5.2. Rollback code không có nghĩa migration chưa chạy

Migration có thể đã chạy thành công trước khi Pod mới khởi động. Khi binary bị rollback, migration ledger vẫn ghi nhận migration đã áp dụng. Không chạy lại migration hoặc sửa ledger bằng tay để “đưa về trước” nếu chưa có kế hoạch.

Cần giữ trạng thái migration có thể kiểm toán: version, checksum, thời điểm, execution ID và kết quả. Nếu cần sửa migration, tạo migration mới hoặc forward fix theo quy trình; không sửa nội dung migration đã chạy ở production.

## 6. Khi nào nên chạy down migration?

Down migration chỉ phù hợp khi thay đổi database có thể đảo ngược, đã được kiểm thử trên dữ liệu tương đương và không làm mất thông tin cần giữ.

Ví dụ tương đối dễ đảo ngược:

- Tạo index rồi drop index.
- Thêm một bảng mới chưa có dữ liệu quan trọng rồi drop bảng.
- Thêm cột nullable chưa được ghi dữ liệu rồi drop cột.
- Thêm một view có thể xóa và tạo lại.

Ví dụ khó hoặc không thể đảo ngược chính xác:

- Drop cột chứa dữ liệu.
- Gộp nhiều cột thành một giá trị đã chuẩn hóa.
- Làm tròn số tiền hoặc giảm độ chính xác.
- Xóa record theo điều kiện.
- Thay đổi semantics khiến không thể suy ra giá trị cũ.
- Gửi side effect ra ngoài database.
- Backfill dùng nguồn dữ liệu không còn lưu giữ.

### 6.1. Down migration có thể gây mất dữ liệu

Giả sử migration thêm cột `discount_reason` và ứng dụng mới bắt đầu ghi lý do giảm giá. Down migration xóa cột này. Cấu trúc schema có thể quay về V1, nhưng mọi lý do giảm giá phát sinh sau migration đều mất.

Trước khi chạy down migration, phải trả lời:

- Có dữ liệu mới được ghi vào field/table mới không?
- Có thể chuyển dữ liệu đó sang nơi khác trước khi xóa không?
- Có consumer hoặc báo cáo đang dùng dữ liệu không?
- Có cần giữ dữ liệu phục vụ audit/compliance không?
- Down migration có chạy trong transaction được không?
- Có thể bị lock bảng hoặc timeout không?
- Nếu down migration thất bại giữa chừng, cách khôi phục là gì?

### 6.2. Migration ngược không nhất thiết là inverse hoàn hảo

Một hàm chuyển đổi có thể mất thông tin. Ví dụ chuyển timestamp có timezone sang timestamp không timezone rồi muốn khôi phục offset ban đầu; thông tin offset đã mất thì không thể dựng lại chính xác.

Tương tự, chuyển dữ liệu từ nhiều cột sang một JSON object có thể làm mất kiểu hoặc constraint; khi chuyển ngược, không thể chắc chắn tái tạo mọi giá trị ban đầu.

Đừng gọi một script là reversible chỉ vì nó có một file down. Phải xác định điều kiện dữ liệu khiến phép đảo ngược đúng.

### 6.3. Quy trình chạy down migration

1. Dừng hoặc pause writer có thể tạo thêm dữ liệu mới.
2. Xác định migration version, checksum và phụ thuộc.
3. Đánh giá lượng dữ liệu bị ảnh hưởng và tính mất mát.
4. Chụp backup hoặc snapshot phù hợp trước thao tác nếu rủi ro yêu cầu.
5. Thử down migration trên bản sao dữ liệu gần production.
6. Đo lock, thời gian chạy, WAL/log và tác động tải.
7. Xác nhận ứng dụng đang chạy tương thích với schema sau down.
8. Thực hiện trong cửa sổ được phê duyệt, có người theo dõi.
9. Kiểm tra schema, row count, constraint và nghiệp vụ sau thao tác.
10. Ghi migration ledger và kết quả.

Nếu down migration không an toàn, chọn roll forward hoặc phục hồi có kiểm soát thay vì cố đảo ngược.

## 7. Khi nào cần khôi phục từ backup?

Backup restore là phương án phục hồi dữ liệu khi trạng thái hiện tại không còn đáng tin cậy. Nó có thể phục hồi toàn database hoặc một phần tùy công nghệ, nhưng thường không phải thao tác đầu tiên khi một release chỉ có lỗi code.

### 7.1. Các loại backup

| Loại | Mô tả | Điểm cần lưu ý |
|---|---|---|
| Logical backup | Export schema và dữ liệu thành dump/SQL hoặc định dạng logic | Linh hoạt nhưng restore lớn có thể chậm |
| Physical backup | Sao lưu file dữ liệu hoặc cấu trúc vật lý của DB | Thường phù hợp restore lớn; phụ thuộc engine/version |
| Snapshot | Ảnh chụp volume/storage hoặc managed database | Cần hiểu tính nhất quán và cơ chế snapshot |
| Incremental/differential | Chỉ lưu phần thay đổi kể từ một mốc | Restore cần chuỗi backup đúng |
| Point-in-time recovery (PITR) | Phục hồi base backup rồi replay transaction log tới thời điểm chọn | Cần log liên tục và chọn đúng target time |

Tên gọi và khả năng cụ thể phụ thuộc database engine và cloud provider. Không giả định snapshot volume bất kỳ luôn là backup database nhất quán; cần dùng cơ chế quiesce/checkpoint hoặc công cụ database-aware khi cần.

### 7.2. RPO và RTO

Hai chỉ số giúp xác định mục tiêu phục hồi:

- **RPO (Recovery Point Objective):** lượng dữ liệu tối đa có thể chấp nhận mất, thường diễn đạt bằng khoảng thời gian. Ví dụ RPO 5 phút nghĩa là mục tiêu phục hồi không mất quá 5 phút dữ liệu theo định nghĩa hệ thống.
- **RTO (Recovery Time Objective):** thời gian tối đa mục tiêu để khôi phục dịch vụ hoạt động trở lại.

RPO thấp thường cần backup/log liên tục hoặc replication phù hợp. RTO thấp đòi hỏi restore nhanh, automation, capacity dự phòng và quy trình đã diễn tập. Backup có tồn tại không đồng nghĩa đạt RPO/RTO.

### 7.3. Point-in-time recovery

PITR thường kết hợp base backup với transaction log (WAL, binlog hoặc cơ chế tương đương) để dựng database tới một thời điểm. Điều này hữu ích khi cần phục hồi tới ngay trước thao tác xóa nhầm hoặc migration gây hỏng dữ liệu.

Cần xác định chính xác:

- Mốc thời gian và timezone.
- Thời điểm sự cố thực sự bắt đầu.
- Độ trễ của log replication/archiving.
- Transaction nào đã commit trước/sau mốc.
- Các dịch vụ khác có trạng thái liên quan cần phục hồi đồng bộ không.

Nếu chọn thời điểm quá sớm, sẽ mất thêm giao dịch hợp lệ. Nếu chọn quá muộn, dữ liệu hỏng có thể đã nằm trong database phục hồi.

### 7.4. Restore có thể làm mất dữ liệu sau backup

Giả sử backup hoàn tất lúc 10:00. Từ 10:00 đến 10:30, hệ thống nhận 2.000 đơn hàng hợp lệ. Một thao tác xóa nhầm lúc 10:31 làm hỏng dữ liệu. Nếu restore về backup 10:00, 2.000 đơn hàng có thể biến mất trừ khi có thể replay log hoặc tái tạo từ nguồn khác.

PITR có thể giảm lượng dữ liệu mất bằng cách phục hồi tới 10:30:59, ngay trước thao tác lỗi, nhưng vẫn cần xác minh các transaction và side effect sau thời điểm đó.

Không được restore production chỉ vì một migration thất bại nếu chưa đánh giá các giao dịch hợp lệ đã phát sinh sau backup.

## 8. Restore database an toàn và nhất quán

### 8.1. Restore sang môi trường mới trước

Khi có thể, hãy phục hồi sang instance/database mới:

1. Chọn backup và target time.
2. Restore sang instance tách biệt.
3. Kiểm tra database engine/version, extensions, roles và permissions.
4. Chạy integrity checks và đối chiếu dữ liệu.
5. Kiểm tra schema migration ledger.
6. Chạy smoke test và các truy vấn nghiệp vụ.
7. Đánh giá transaction phát sinh sau target time.
8. Lập kế hoạch cutover và giữ database hiện tại để điều tra.
9. Chuyển ứng dụng sang endpoint mới theo kế hoạch.
10. Theo dõi và chỉ dọn instance cũ sau khi xác nhận.

Restore sang môi trường mới giảm nguy cơ phá hủy trạng thái hiện tại và cho phép so sánh dữ liệu trước khi chuyển traffic.

### 8.2. Nhất quán giữa database và hệ thống ngoài

Database có thể lưu một đơn hàng nhưng payment provider đã thu tiền; restore database về trước giao dịch có thể khiến trạng thái local không còn khớp với hệ thống thanh toán. Tương tự, event đã phát ra broker vẫn tồn tại dù database được phục hồi về trước khi phát event.

Cần đối chiếu:

- Database chính và read replica.
- Event broker, queue và consumer offsets.
- Object storage/file uploads.
- Payment, email, notification hoặc dịch vụ bên ngoài.
- Cache, search index và read model.
- Workflow/job scheduler.
- Audit log và hệ thống đối soát.

Không thể giả định restore database tự phục hồi toàn bộ hệ thống phân tán. Có thể cần replay event, rebuild read model, reconciliation hoặc compensation.

### 8.3. Kiểm tra backup trước khi cần

Một backup chỉ có giá trị khi có thể restore. Hãy định kỳ:

- Xác minh job backup thành công và file/manifest tồn tại.
- Kiểm tra checksum hoặc tính toàn vẹn.
- Xác nhận encryption key và quyền truy cập còn hiệu lực.
- Thực hiện restore test vào môi trường cô lập.
- Đo thời gian restore và so với RTO.
- Kiểm tra dữ liệu phục hồi so với kỳ vọng.
- Xác minh PITR log chain không bị đứt.
- Lưu bằng chứng và người chịu trách nhiệm.

Không đưa backup chưa được restore test vào kế hoạch phục hồi quan trọng.

## 9. Ma trận chọn hành động phục hồi

| Tình huống | Hành động ưu tiên để đánh giá | Điều kiện |
|---|---|---|
| Code mới trả lỗi nhưng schema vẫn tương thích | Rollback mã nguồn | Binary cũ đọc/ghi được schema và dữ liệu hiện tại |
| Query mới chậm hoặc logic sai, dữ liệu chưa hỏng | Rollback code hoặc forward fix | Xác định được code path; không cần đảo schema |
| Migration thêm cột nullable, chưa có dữ liệu | Có thể down migration hoặc giữ schema và rollback code | Không có dependency và đã kiểm tra lock |
| Migration đã ghi dữ liệu mới vào cột mới | Thường rollback code và giữ schema, hoặc forward fix | Binary cũ vẫn tương thích; không xóa dữ liệu mới |
| Migration xóa/biến đổi dữ liệu sai | Đánh giá PITR/restore hoặc phục hồi dữ liệu chọn lọc | Có backup/log hợp lệ và kế hoạch xử lý giao dịch sau mốc |
| Database bị corruption hoặc mất dữ liệu diện rộng | Restore/PITR | Đã chọn target time và đánh giá hệ thống ngoài |
| Schema mới không tương thích binary cũ | Roll forward hoặc adapter | Không thể rollback binary an toàn |
| Down migration có thể mất thông tin | Tránh down; forward fix hoặc restore có kiểm soát | Có kế hoạch bảo toàn dữ liệu |
| Side effect ngoài DB đã xảy ra | Compensation/reconciliation | Binary rollback không thu hồi side effect |

Đây là ma trận định hướng, không thay thế incident command. Trong sự cố thật, ưu tiên ngăn hư hại tiếp diễn, giữ bằng chứng và đánh giá phạm vi trước khi thực hiện thao tác phá hủy.

## 10. Forward fix: sửa tiếp trên trạng thái hiện tại

Forward fix là triển khai một bản code hoặc migration mới để sửa vấn đề trong khi giữ dữ liệu và schema hiện tại. Đây thường là lựa chọn an toàn hơn down migration khi thay đổi trước đã tạo ra dữ liệu hợp lệ hoặc không thể đảo ngược.

Ví dụ:

- Migration thêm cột mới thành công nhưng code ghi sai giá trị; sửa code và backfill lại.
- Index mới làm query planner chọn đường chậm; điều chỉnh index hoặc query.
- Candidate ghi dữ liệu theo schema mới; deploy consumer tương thích thay vì đưa binary cũ không hiểu dữ liệu.
- Một migration backfill bị dừng giữa chừng; tiếp tục từ checkpoint sau khi kiểm tra tính idempotent.

Forward fix cần:

- Migration mới có version riêng.
- Có checkpoint và khả năng resume.
- Kiểm tra dữ liệu trước/sau.
- Không sửa lịch sử migration đã áp dụng.
- Có phương án dừng nếu phát hiện sai lệch.
- Được thử trên bản sao dữ liệu tương đương.

Forward fix không phải lúc nào cũng nhanh hơn rollback, nhưng thường tránh việc đảo ngược dữ liệu một cách thiếu thông tin.

## 11. Quản lý migration trong pipeline và Kubernetes

### 11.1. Không chạy migration đồng thời từ mọi Pod

Nếu mỗi replica chạy migration khi khởi động, nhiều Pod có thể cùng cố áp dụng một migration. Điều này có thể gây race, lock contention hoặc thực thi lặp.

Một mô hình phổ biến là chạy migration như một bước riêng trong release pipeline hoặc Kubernetes Job:

1. Build và kiểm thử artifact.
2. Kiểm tra migration plan và compatibility.
3. Chạy backup/snapshot nếu policy yêu cầu.
4. Chạy một migration Job có quyền cần thiết.
5. Xác minh migration ledger và schema.
6. Deploy ứng dụng.
7. Chạy health check và theo dõi.

Job cần có concurrency control, timeout, retry policy phù hợp và log. Migration nên idempotent hoặc có migration ledger đáng tin cậy để không áp dụng hai lần.

### 11.2. Ví dụ Kubernetes Job

~~~yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: orders-db-migrate-2026-11-30-02
spec:
  backoffLimit: 1
  activeDeadlineSeconds: 900
  template:
    spec:
      restartPolicy: Never
      containers:
        - name: migrate
          image: registry.example.com/orders-api@sha256:APPROVED_DIGEST
          command:
            - /app/migrate
            - up
          env:
            - name: DATABASE_URL
              valueFrom:
                secretKeyRef:
                  name: orders-db
                  key: url
~~~

Ví dụ minh họa một Job chạy migration một lần. Trong production, cần kiểm soát quyền Secret, RBAC, network policy, log, audit và concurrency. Không nên đưa mật khẩu database trực tiếp vào manifest hoặc command line.

### 11.3. Migration ledger

Một migration ledger thường lưu:

- Migration ID/version.
- Checksum nội dung migration.
- Thời điểm bắt đầu và kết thúc.
- Trạng thái thành công/thất bại.
- Execution ID hoặc release ID.
- Người hoặc pipeline thực hiện.
- Thời lượng và thông tin lỗi.

Nếu migration đã chạy, không sửa file cũ rồi chạy lại với cùng version. Checksum mismatch cần được xử lý như một vấn đề kiểm soát thay đổi, không xóa ledger để ép pipeline chạy tiếp.

### 11.4. Transactional và non-transactional DDL

Một số database hỗ trợ chạy nhiều DDL trong transaction; một số thao tác hoặc engine không hỗ trợ đầy đủ. Có migration cần lock hoặc chạy ngoài transaction, chẳng hạn tạo index online/concurrently theo cú pháp riêng của engine.

Trước khi phát hành, cần xác định:

- DDL có transactional không?
- Nếu thất bại giữa chừng, trạng thái còn lại là gì?
- Có lock bảng và ảnh hưởng request production không?
- Có thể chạy online hoặc theo batch không?
- Cần timeout và retry thế nào?
- Cách xác minh object đã tạo đầy đủ?

Không giả định rollback transaction sẽ đảo mọi DDL trên mọi database engine.

## 12. Bài thực hành: chọn đúng cách phục hồi sau migration

### Mục tiêu

Mô phỏng một release thay đổi schema cho dịch vụ orders. Người học phải xử lý ba tình huống: lỗi code có schema tương thích, migration có dữ liệu mới và dữ liệu bị hỏng cần phục hồi. Mục tiêu là chọn đúng hành động và chứng minh dữ liệu không bị mất ngoài dự kiến.

### Chuẩn bị

- Database thử nghiệm có schema V1 và dữ liệu mẫu.
- Artifact ứng dụng V1 và V2 được xác định bằng digest.
- Migration V2 có thêm cột mới.
- Migration ledger.
- Backup/snapshot có thể restore vào instance mới.
- Bộ dữ liệu giao dịch giả lập phát sinh sau backup.
- Dashboard hoặc log theo dõi request, migration và database.
- Runbook rollback code, down migration và restore.

### Kịch bản A — Lỗi code, schema vẫn tương thích

1. Tạo backup trước release.
2. Chạy migration expand thêm cột nullable.
3. Deploy ứng dụng V2 ghi cả cột cũ và mới.
4. Tạo một số record mẫu.
5. Mô phỏng lỗi code V2 nhưng dữ liệu vẫn hợp lệ.
6. Kiểm tra binary V1 có đọc được schema và record hiện tại không.
7. Rollback binary về V1, giữ schema mới.
8. Xác minh request và dữ liệu hoạt động đúng.

Câu hỏi: Vì sao không cần chạy down migration trong kịch bản này?

### Kịch bản B — Down migration có nguy cơ mất dữ liệu

1. Tiếp tục ghi dữ liệu vào cột mới.
2. Đánh giá down migration sẽ drop cột mới.
3. Tính số record và giá trị dữ liệu sẽ mất.
4. Thử migration ngược trên bản sao database.
5. So sánh dữ liệu trước/sau và ghi nhận phần không thể khôi phục.
6. Chọn giữ schema và forward fix nếu down migration làm mất thông tin.
7. Ghi lại quyết định cùng bằng chứng.

Câu hỏi: Down migration có làm database trở về trạng thái nghiệp vụ ban đầu không?

### Kịch bản C — Phải phục hồi từ backup/PITR

1. Tạo một backup hoặc điểm phục hồi đã biết.
2. Phát sinh giao dịch giả lập sau thời điểm backup.
3. Mô phỏng một thao tác xóa nhầm hoặc sửa dữ liệu diện rộng.
4. Chọn target time trước thao tác gây lỗi.
5. Restore sang instance mới.
6. Đối chiếu record trước và sau target time.
7. Xác định giao dịch hợp lệ phát sinh sau target time cần replay/reconcile.
8. Kiểm tra consumer, queue, object storage và side effect liên quan.
9. Chạy smoke test trên instance phục hồi.
10. Thực hiện cutover giả lập và đo RTO.

Câu hỏi: Restore từ backup lúc 10:00 có thể làm mất giao dịch nào phát sinh sau 10:00? PITR giảm phần mất dữ liệu ra sao?

### Bảng ghi kết quả

| Tình huống | Hành động chọn | Schema hiện tại | Dữ liệu mới | Rủi ro chính | Bằng chứng xác minh |
|---|---|---|---|---|---|
| A: code lỗi |  |  |  |  |  |
| B: down migration |  |  |  |  |  |
| C: dữ liệu hỏng |  |  |  |  |  |

### Tiêu chí hoàn thành

- Phân biệt đúng ba hành động và phạm vi tác động.
- Chứng minh binary cũ có hoặc không tương thích schema/data mới.
- Đánh giá được down migration có làm mất dữ liệu hay không.
- Restore được backup vào môi trường riêng và kiểm tra dữ liệu.
- Xác định được giao dịch sau điểm phục hồi cần replay/reconcile.
- Đo RPO/RTO trong bài lab và ghi lại kết quả.
- Có runbook rollback code, down migration và restore riêng biệt.

## 13. Checklist trước khi release có migration

- [ ] Migration có version, checksum, owner và mục tiêu rõ ràng.
- [ ] Đã phân loại thay đổi additive hay destructive.
- [ ] Binary cũ và mới tương thích trong giai đoạn mixed-version.
- [ ] Expand–migrate–contract được chia thành các release phù hợp.
- [ ] Backfill có batch, checkpoint, throttle và khả năng resume.
- [ ] Dual-write có transaction/reconciliation phù hợp.
- [ ] Migration lock và thời gian chạy đã được thử trên dữ liệu tương đương.
- [ ] DDL transactional/non-transactional đã được xác định.
- [ ] Migration Job có concurrency control và audit log.
- [ ] Có kế hoạch rollback binary riêng với down migration.
- [ ] Down migration đã được thử và xác định phần dữ liệu có thể mất.
- [ ] Backup/PITR có thể đáp ứng RPO/RTO yêu cầu.
- [ ] Backup đã được restore test gần đây.
- [ ] Có kế hoạch xử lý giao dịch sau target time nếu restore.
- [ ] Queue, event, cache, object storage và side effect đã được xem xét.
- [ ] Có owner, runbook và điều kiện dừng cho từng phương án phục hồi.
- [ ] Không sửa migration đã áp dụng hoặc xóa migration ledger để ép chạy lại.

## 14. Tự đánh giá

Người học hoàn thành bài khi có thể nhìn vào một sự cố sau migration và xác định chính xác phần nào cần phục hồi: code, schema hay dữ liệu. Người học phải giải thích được vì sao rollback binary có thể giữ nguyên schema mới, vì sao down migration có thể làm mất dữ liệu và vì sao restore backup có thể làm mất các giao dịch hợp lệ phát sinh sau điểm phục hồi.

**Sai lầm cần tránh:** gọi mọi thao tác phục hồi là rollback; đưa binary cũ lên mà chưa kiểm tra dữ liệu mới; chạy down migration chỉ để schema giống phiên bản cũ; restore production mà không đánh giá giao dịch sau backup; coi backup thành công là bằng chứng restore được; và sửa migration đã chạy thay vì tạo migration mới.

Kết quả cuối cùng là một quyết định phục hồi có căn cứ, với phạm vi tác động, điều kiện tương thích, rủi ro mất dữ liệu, RPO/RTO và bước xác minh sau thao tác. Nhóm có thể lựa chọn rollback code, down migration, forward fix hoặc backup restore theo đúng trạng thái thực tế của ứng dụng và database.

