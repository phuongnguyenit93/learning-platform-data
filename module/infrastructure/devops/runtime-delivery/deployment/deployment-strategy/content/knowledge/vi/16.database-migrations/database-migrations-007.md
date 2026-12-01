# Đặt thứ tự migration so với chuyển lưu lượng ứng dụng

> **Phạm vi bài học:** Di chuyển cơ sở dữ liệu (Database Migrations) trong module **DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY**. Bài học hướng dẫn phối hợp thời điểm thay đổi schema, chuyển đổi dữ liệu và chuyển traffic ứng dụng trong các chiến lược Rolling Update, Canary và Blue-Green. Trọng tâm là giữ phiên bản cũ và mới cùng hoạt động an toàn trong giai đoạn chuyển tiếp, xác minh dữ liệu trước khi đổi luồng đọc/ghi và chỉ loại bỏ schema cũ sau khi hết điều kiện rollback.

## 1. Vì sao thứ tự migration và chuyển traffic quan trọng?

Một release thường thay đổi cả ứng dụng và cấu trúc dữ liệu. Ứng dụng mới có thể cần cột, bảng, index hoặc event format chưa tồn tại; trong khi ứng dụng cũ vẫn đang nhận request và tiếp tục đọc/ghi theo schema trước đó.

Nếu chuyển traffic sang ứng dụng mới trước khi schema sẵn sàng, request có thể lỗi do thiếu cột hoặc constraint. Nếu chạy migration phá hủy quá sớm, phiên bản cũ có thể ngừng hoạt động và không còn khả năng rollback. Nếu backfill dữ liệu chưa hoàn tất nhưng ứng dụng mới đã đọc trường mới, người dùng có thể nhận giá trị null hoặc dữ liệu chưa đồng bộ.

Ví dụ checkout đổi cách lưu giá trị giá sản phẩm từ cột \`price\` sang cặp \`amount\` và \`currency\`:

~~~text
Trước release:
  App v1 ──read/write──> orders.price

Giai đoạn mở rộng:
  App v1 ──read/write──> orders.price
  Schema: price + amount + currency

Giai đoạn tương thích:
  App v1 và v2 cùng hoạt động
  App v2 đọc fallback price, ghi theo quy tắc chuyển tiếp
  Backfill price -> amount/currency

Giai đoạn chuyển đổi:
  Traffic dần sang App v2
  App v2 đọc amount/currency
  Dữ liệu đã được kiểm chứng

Giai đoạn contract:
  Không còn App v1 hoặc consumer cũ
  Hết rollback window
  Mới cân nhắc xóa orders.price
~~~

Migration phải được đặt đúng vị trí trong trình tự release. Nguyên tắc chung là:

- **Mở rộng schema trước khi đưa traffic đến code cần schema mới.**
- Giữ schema cũ trong khi phiên bản cũ còn có thể chạy hoặc rollback.
- Backfill và xác minh dữ liệu trước khi chuyển nguồn đọc chính.
- Chuyển traffic theo từng bước với health check và business guardrail.
- Chỉ contract/drop cấu trúc cũ khi không còn consumer phụ thuộc và đã qua thời hạn rollback.

Đây là cách triển khai theo mô hình **Expand – Migrate – Contract**. Migration và traffic shift là hai tiến trình liên quan nhưng có gate riêng; không nên coi lệnh deploy thành công là bằng chứng dữ liệu đã sẵn sàng.

## 2. Phân biệt các loại thay đổi database

Trước khi chọn thứ tự, phân loại migration theo tác động của nó.

| Loại thay đổi | Ví dụ | Rủi ro với phiên bản cũ |
| --- | --- | --- |
| Additive | Thêm cột nullable, bảng mới, index mới | Thường thấp nếu không làm thay đổi query cũ |
| Backfill | Điền dữ liệu vào cột mới từ cột cũ | Có thể tăng tải DB hoặc tạo dữ liệu chưa nhất quán |
| Constraint | Thêm unique, foreign key, NOT NULL | Có thể làm write cũ thất bại nếu dữ liệu/logic chưa đáp ứng |
| Read/write switch | Chuyển ứng dụng sang cột hoặc bảng mới | Có thể gây lỗi nếu backfill chưa xong |
| Rename/drop | Đổi tên hoặc xóa cột/bảng cũ | Cao; code cũ có thể không chạy |
| Type/semantic change | Đổi đơn vị, encoding, trạng thái hoặc ý nghĩa field | Có thể parse được nhưng xử lý nghiệp vụ sai |
| Index/partition change | Thêm index, đổi partition hoặc phân vùng | Có thể gây lock, tải I/O hoặc thay đổi hiệu năng |
| Data transformation | Chuyển format, chuẩn hóa hoặc gộp record | Có thể khó đảo ngược nếu không giữ dữ liệu gốc |

Không phải migration additive nào cũng an toàn tuyệt đối. Một cột mới với default gây rewrite bảng trên một số hệ quản trị hoặc phiên bản; index build có thể làm tăng I/O; DDL có thể chờ lock và ảnh hưởng traffic. Cần kiểm tra engine, version, kích thước bảng và phương thức thực thi cụ thể.

## 3. Mô hình Expand – Migrate – Contract

### 3.1. Expand — mở rộng trước

Thêm cấu trúc mới theo cách code cũ vẫn hoạt động. Trong giai đoạn này:

- Giữ nguyên cột/bảng/endpoint cũ.
- Thêm cột mới nullable hoặc có default an toàn.
- Thêm index theo phương thức ít ảnh hưởng phù hợp với database engine.
- Không đổi ý nghĩa field cũ.
- Chưa bật code phụ thuộc dữ liệu mới.
- Xác nhận migration hoàn tất ở tất cả database/region liên quan.

Mục tiêu là đưa schema đến trạng thái mà cả app v1 và app v2 đều có thể chạy.

### 3.2. Migrate — chuyển dữ liệu và hành vi

Sau khi schema mới tồn tại:

- Deploy ứng dụng tương thích với cả schema cũ và mới.
- Backfill dữ liệu cũ theo batch.
- Nếu cần, dual-write có transaction hoặc reconciliation.
- Kiểm tra số lượng, null, duplicate, constraint và business invariant.
- Chuyển read path sang trường mới sau khi đủ điều kiện.
- Chuyển write path theo một nguồn dữ liệu chuẩn và có khả năng đối soát.
- Dùng traffic shift/feature flag để mở rộng hành vi mới dần dần.

Không chuyển read path chỉ vì migration job đã kết thúc. Phải kiểm tra dữ liệu thực sự đã được backfill, không còn lag hoặc lỗi và các consumer đều hiểu format mới.

### 3.3. Contract — loại bỏ cấu trúc cũ sau cùng

Chỉ thực hiện khi:

- Mọi region, service, worker, report, ETL và admin tool đã ngừng sử dụng schema cũ.
- Traffic đã chuyển hoàn toàn sang code tương thích.
- Không còn job hoặc message cũ cần truy cập trường cũ.
- Rollback window đã kết thúc hoặc rollback plan không còn phụ thuộc schema cũ.
- Dữ liệu đã được đối soát và backup/restore plan được xác nhận.
- Owner ứng dụng và dữ liệu phê duyệt.

Contract có thể gồm drop cột, drop bảng, xóa decoder, bỏ dual-write hoặc xóa compatibility code. Đây thường là bước có rủi ro cao nhất và nên được phát hành riêng sau khi chuyển traffic ổn định.

## 4. Thứ tự migration so với chuyển traffic

Một thứ tự tham khảo cho thay đổi schema:

~~~text
1. Inventory
   Liệt kê mọi app, worker, query, report và consumer dùng schema

2. Expand
   Thêm schema mới, giữ cấu trúc cũ

3. Verify schema
   Kiểm tra migration state, lock, replication và capacity

4. Deploy compatible code
   Code mới hiểu schema cũ và mới; feature mới vẫn OFF

5. Backfill / dual-write
   Chuyển dữ liệu có checkpoint, idempotency và reconciliation

6. Validate data
   Đối soát số lượng, null, duplicate và business invariant

7. Shift traffic
   Canary / Rolling / Blue-Green theo từng bước

8. Observe
   Theo dõi SLI, DB, dữ liệu, queue và business outcome

9. End rollback window
   Xác nhận không còn đường rollback cần schema cũ

10. Contract
    Drop cấu trúc cũ sau approval
~~~

### 4.1. Khi nào migration phải chạy trước deploy?

Migration cần chạy trước khi code mới được phép sử dụng cấu trúc đó. Ví dụ v2 query \`orders.currency\`; cột phải tồn tại trước khi bất kỳ request nào được route đến v2.

Nếu migration chỉ thêm một cột chưa được code nào dùng, có thể chạy trước một khoảng thời gian để quan sát lock, replication và hiệu năng. Điều này giúp tách rủi ro DDL khỏi rủi ro traffic shift.

### 4.2. Khi nào có thể deploy code trước khi backfill xong?

Có thể deploy code tương thích trước khi backfill hoàn tất nếu:

- Code đọc được cả dữ liệu cũ và mới.
- Có fallback rõ ràng khi cột mới chưa có giá trị.
- Code không ghi dữ liệu khiến v1 không hiểu.
- Feature flag giữ nhánh mới chưa bật hoặc giới hạn cohort.
- Có metric đo số record chưa migrate.
- Read path mới chưa được bật cho đến khi backfill gate đạt.

Đây là cách tách “deploy binary” khỏi “enable behavior”. Artifact v2 có thể chạy trong production nhưng chưa sử dụng logic/schema mới.

### 4.3. Khi nào không được chuyển traffic?

Không chuyển traffic đến phiên bản mới nếu:

- Migration expand chưa hoàn tất ở database mà instance mới sẽ dùng.
- Schema replication tới read replica/region chưa đạt watermark cần thiết.
- Backfill chưa đạt điều kiện mà code mới yêu cầu.
- Consumer hoặc worker chưa hiểu format mới.
- Dual-write đang có mismatch vượt ngưỡng.
- Constraint mới có thể reject write hợp lệ từ code cũ.
- Không có phương án rollback tương thích với state hiện tại.

Nếu chỉ một region đã có schema mới nhưng traffic có thể failover sang region khác chưa migrate, release chưa sẵn sàng cho failover đa vùng.

## 5. Lập compatibility window cho phiên bản cũ và mới

Trong Rolling Update, Canary hoặc Blue-Green, hai phiên bản có thể cùng chạy. Schema cần hỗ trợ toàn bộ các phiên bản có thể nhận request hoặc xử lý background job trong thời gian này.

Ví dụ:

| Thành phần | Trạng thái | Schema yêu cầu |
| --- | --- | --- |
| App v1 đang phục vụ | Còn traffic | Đọc/ghi schema cũ |
| App v2 Canary | Nhận một phần request | Đọc schema cũ và mới |
| Worker v1 | Đang xử lý queue cũ | Đọc format cũ |
| Worker v2 | Có thể nhận event mới | Đọc cả event cũ và mới |
| Report/ETL | Chạy theo lịch | Không bị ảnh hưởng bởi cột mới |
| Rollback v1 | Có thể cần khởi động lại | Schema vẫn giữ cấu trúc v1 cần |

Compatibility window không chỉ tính thời gian hai Deployment cùng tồn tại. Nó còn bao gồm:

- Request đang xử lý và kết nối dài.
- Queue backlog, retry và dead-letter.
- Batch job, cron và báo cáo định kỳ.
- Event retention/replay.
- Read replica lag.
- Session/cache/token còn hiệu lực.
- Thời gian cần để dựng lại phiên bản cũ khi rollback.

Đặt ngày hết hạn cho compatibility window và gán owner. Nếu không, schema cũ và dual-write có thể tồn tại vô thời hạn.

## 6. Điều chỉnh thứ tự theo từng chiến lược triển khai

### 6.1. Rolling Update

Rolling Update thay Pod dần, nên v1 và v2 thường cùng truy cập một database trong thời gian rollout.

Thứ tự phù hợp:

1. Chạy migration expand.
2. Xác nhận schema đã sẵn sàng.
3. Deploy v2 có khả năng tương thích với schema cũ/mới.
4. Giữ read/write behavior mới ở chế độ an toàn nếu cần.
5. Chuyển Pod dần, kiểm tra readiness và business metric.
6. Backfill/validate theo kế hoạch.
7. Bật read path/write path mới.
8. Đợi mọi Pod v1, worker cũ và job cũ được drain.
9. Hết rollback window rồi mới contract.

Điểm quan trọng: trong Rolling Update, không thể giả định tất cả request lập tức đi đến v2 sau khi apply Deployment. Có thể có Pod v1 và v2 cùng phục vụ. Schema phải tương thích với cả hai.

Nếu migration phá vỡ v1, Rolling Update có thể gây lỗi ngay khi Pod đầu tiên nhận traffic. Không dùng maxSurge/maxUnavailable để giải quyết lỗi tương thích schema.

### 6.2. Canary

Canary chỉ chuyển một tỷ lệ request sang v2 nhưng v1 vẫn tiếp tục xử lý phần còn lại. Vì vậy:

- Schema expand phải hoàn tất trước khi v2 Canary dùng trường mới.
- v1 phải tiếp tục chạy trên schema đã mở rộng.
- Backfill cần đủ dữ liệu cho cohort Canary.
- Metric phải phân tách theo version/cohort và database operation.
- Nếu rollback Canary về v1, schema mới nên được giữ lại.
- Không contract khi vẫn còn bất kỳ traffic hoặc consumer nào dùng schema cũ.

Canary traffic nhỏ không đồng nghĩa data risk nhỏ. Một request có thể tạo dữ liệu mà tất cả region/service khác phải đọc. Cần kiểm tra khả năng tương thích của dữ liệu v2 ghi ra với toàn bộ consumer v1.

### 6.3. Blue-Green

Blue và Green thường cùng tồn tại, có thể cùng kết nối database dùng chung. Thứ tự:

1. Expand schema trong khi Blue vẫn phục vụ.
2. Kiểm tra Blue vẫn hoạt động với schema mới.
3. Deploy Green với code tương thích.
4. Kiểm tra Green qua preview/internal route.
5. Backfill và validate dữ liệu cần cho Green.
6. Chuyển traffic sang Green.
7. Giữ Blue trong rollback retention window.
8. Chỉ contract sau khi Blue không còn là đường rollback và không có consumer cũ.

Nếu Green ghi format mà Blue không đọc được, chuyển route về Blue có thể thất bại dù Blue vẫn Ready. Không được bật write format mới trước khi rollback compatibility được xác nhận hoặc owner đã chấp nhận forward-fix-only.

### 6.4. Recreate

Recreate dừng phiên bản cũ trước khi tạo phiên bản mới, nhưng điều đó không làm migration phá hủy trở nên an toàn. Nếu migration thất bại sau khi v1 đã dừng, dịch vụ có thể downtime mà vẫn không thể chạy v2.

Trình tự:

- Backup/restore checkpoint và kiểm tra migration.
- Expand schema trước khi dừng v1 nếu có thể.
- Xác minh code v2 chạy trên schema mới.
- Nếu cần downtime cho migration, thông báo maintenance và có thời hạn.
- Chỉ chạy contract/drop khi đã có quyết định không cần rollback về v1.

Recreate làm giảm thời gian hai app version cùng phục vụ nhưng không loại bỏ nhu cầu tương thích dữ liệu và rollback.

## 7. Ví dụ Expand–Migrate–Contract với PostgreSQL

Giả sử bảng \`orders\` đang lưu tổng tiền trong cột \`total_amount\` (đơn vị đồng). Phiên bản mới cần tách thành \`amount_minor\` và \`currency\`.

### 7.1. Expand schema

~~~sql
ALTER TABLE orders
  ADD COLUMN amount_minor BIGINT,
  ADD COLUMN currency CHAR(3);
~~~

Giữ \`total_amount\` để ứng dụng v1 vẫn đọc/ghi. Cột mới ban đầu cho phép NULL để không buộc code cũ phải cung cấp giá trị ngay.

Với bảng lớn, đánh giá lock và thời gian thực thi DDL theo phiên bản PostgreSQL cụ thể. Thêm cột có thể cần lock metadata; không chạy migration nặng mà chưa kiểm tra lock timeout, transaction duration và tác động đến replication.

### 7.2. Thêm index theo phương thức phù hợp

Ví dụ PostgreSQL hỗ trợ tạo index concurrent:

~~~sql
CREATE INDEX CONCURRENTLY idx_orders_currency
  ON orders (currency);
~~~

\`CREATE INDEX CONCURRENTLY\` có các ràng buộc riêng và không chạy bên trong transaction block thông thường. Migration tool cần hỗ trợ cách thực thi phù hợp. Index concurrent vẫn tiêu tốn I/O và có thể để lại index invalid nếu thất bại; cần kiểm tra trạng thái trước khi retry.

Không thêm index chỉ vì cột mới vừa xuất hiện. Kiểm tra query plan và nhu cầu thực tế.

### 7.3. Deploy code tương thích

Ứng dụng v2 có thể đọc:

- \`amount_minor\` và \`currency\` khi hai trường đã được điền hợp lệ.
- Fallback sang \`total_amount\` trong giai đoạn chuyển tiếp.

Khi ghi, cần chọn một nguồn dữ liệu chuẩn. Nếu tạm dual-write cả cột cũ và mới, nên thực hiện trong cùng transaction database và có metric phát hiện mismatch.

Ví dụ logic minh họa:

~~~text
read:
  if amount_minor and currency are valid:
      use new representation
  else:
      convert total_amount using explicit currency rule

write:
  validate amount/currency
  persist canonical value
  maintain legacy field only while old readers exist
~~~

Không suy đoán currency từ giá trị số nếu dữ liệu cũ không lưu đủ thông tin. Cần xác định mapping theo nguồn dữ liệu hoặc business rule đã được owner xác nhận.

### 7.4. Backfill theo batch

Ví dụ pseudo-SQL cho batch theo khóa:

~~~sql
UPDATE orders
SET amount_minor = total_amount,
    currency = 'VND'
WHERE id > :last_id
  AND id <= :batch_end
  AND amount_minor IS NULL;
~~~

Đây là ví dụ chỉ phù hợp khi \`total_amount\` đã là đơn vị nhỏ nhất tương ứng và tất cả record trong phạm vi đều dùng VND. Nếu không, cần conversion rule theo currency, decimal scale và lịch sử dữ liệu.

Backfill nên:

- Chạy batch nhỏ, có checkpoint.
- Có giới hạn tốc độ để tránh tăng latency production.
- Có thể retry an toàn.
- Không ghi đè dữ liệu mới đã được app cập nhật.
- Ghi số record thành công/thất bại.
- Đối soát count, null và tổng giá trị theo nhóm.
- Theo dõi replication lag và lock.

### 7.5. Validate trước khi đổi read path

Kiểm tra:

- Số record cần migrate và số đã migrate.
- Record còn NULL trong cột mới.
- Currency hợp lệ và conversion đúng.
- Tổng giá trị theo ngày/tenant/region.
- Record được cập nhật đồng thời trong lúc backfill.
- Query đọc mới có hiệu năng chấp nhận được.
- Replica đã nhận dữ liệu mới.
- Không có consumer/report nào bị ảnh hưởng.

Không chỉ dựa vào tỷ lệ backfill 100%; cần kiểm tra tính đúng đắn theo business invariant.

### 7.6. Chuyển read/write path

Sau khi validate đạt:

1. Bật read path mới cho Canary hoặc cohort nhỏ.
2. So sánh kết quả với read path cũ trong thời gian giới hạn nếu an toàn.
3. Mở rộng traffic.
4. Chuyển toàn bộ writer sang format mới theo kế hoạch.
5. Tiếp tục theo dõi mismatch và fallback rate.
6. Chỉ dừng dual-write khi mọi consumer cũ đã ngừng đọc cột cũ.

### 7.7. Contract

Sau khi hết rollback window và không còn code/consumer phụ thuộc \`total_amount\`, có thể lập migration riêng để drop cột cũ. Đây là một release khác, cần review và phê duyệt.

~~~sql
ALTER TABLE orders
  DROP COLUMN total_amount;
~~~

Không chạy câu lệnh này trong cùng release với lần đầu bật read path mới. Nếu phát hiện lỗi sau khi drop, việc quay về app v1 có thể không còn khả thi nếu không có restore hoặc forward migration.

## 8. Quản lý migration job và thứ tự thực thi

### 8.1. Migration là một bước release có owner

Mỗi migration cần có:

- Migration ID/version duy nhất.
- Owner và mục đích.
- Database/cluster/region đích.
- Precondition và postcondition.
- Lock strategy và timeout.
- Ước lượng thời gian/tài nguyên.
- Kế hoạch retry và xử lý migration dở dang.
- Backup/restore hoặc forward recovery plan.
- Bằng chứng kiểm tra sau khi chạy.

Không để mọi replica ứng dụng tự chạy migration khi khởi động nếu chưa có cơ chế serialize/lock đáng tin cậy. Nhiều Pod cùng khởi chạy có thể cùng tranh lock hoặc thực thi migration đồng thời.

### 8.2. Migration job riêng

Với Kubernetes, có thể chạy migration bằng Job hoặc pipeline task trước khi rollout ứng dụng cần schema mới:

~~~yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: checkout-schema-expand
  namespace: production
spec:
  backoffLimit: 1
  activeDeadlineSeconds: 900
  template:
    spec:
      restartPolicy: Never
      containers:
        - name: migrate
          image: registry.example.com/checkout-migrations:2026.11
          command:
            - /app/migrate
            - up
            - --target
            - expand-2026-11
          env:
            - name: DATABASE_URL
              valueFrom:
                secretKeyRef:
                  name: checkout-db
                  key: url
~~~

Ví dụ minh họa. Secret, image, command và deadline cần thay theo môi trường thực tế. Không đưa credential thật vào manifest. Migration tool phải có migration ledger/locking và xử lý được khi Job bị restart sau khi DDL đã commit một phần.

### 8.3. Kiểm tra Job trước khi chuyển traffic

~~~bash
kubectl -n production get job checkout-schema-expand
kubectl -n production wait \
  --for=condition=complete job/checkout-schema-expand \
  --timeout=900s
kubectl -n production logs job/checkout-schema-expand
kubectl -n production get pods -l job-name=checkout-schema-expand
~~~

Nếu Job timeout hoặc Failed, không tiếp tục rollout ứng dụng phụ thuộc schema mới. Kiểm tra migration ledger, database state và log để biết migration chưa chạy, chạy một phần hay đã hoàn tất nhưng client không nhận được kết quả.

Sau khi migration expand được xác nhận hoàn tất, mới triển khai artifact tương thích:

~~~bash
kubectl -n production apply -f checkout-v2-compatible.yaml
kubectl -n production rollout status deployment/checkout --timeout=300s
kubectl -n production get pods -l app=checkout -L version
~~~

Với Rolling Update, Deployment sẽ thay Pod theo chiến lược đã cấu hình khi Pod mới đạt điều kiện. Với Canary hoặc Blue-Green, lệnh apply chỉ tạo/cập nhật candidate; traffic shift vẫn phải được điều khiển bởi Gateway, service mesh hoặc Service selector theo runbook riêng. Chỉ chuyển traffic sau khi candidate Ready và các gate schema/data đạt.

Không xóa Job/Pod lỗi trước khi lưu bằng chứng cần thiết. Retry chỉ sau khi xác nhận migration idempotent hoặc có recovery procedure.

### 8.4. Tránh chạy migration phá hủy trong startup hook

Nếu mỗi Pod v2 tự chạy \`DROP COLUMN\` khi khởi động, Rolling Update có thể tạo nhiều lần chạy migration đồng thời và làm Pod khác đang chạy v1 lỗi. DDL phá hủy cần là bước release độc lập, có gate xác nhận không còn consumer cũ.

## 9. Backfill và dual-write trong lúc traffic vẫn chạy

### 9.1. Backfill có thể tranh chấp với request mới

Trong khi batch migration cập nhật record cũ, người dùng vẫn có thể thay đổi record đó. Ví dụ backfill đọc \`total_amount=100\`, sau đó request mới cập nhật giá thành 120, rồi backfill ghi đè \`amount_minor=100\`. Kết quả là hai cột lệch nhau.

Các biện pháp:

- Dùng điều kiện cập nhật chỉ khi trường đích còn NULL.
- Dùng version/updated_at để phát hiện record thay đổi.
- Chia batch theo primary key hoặc watermark.
- Tạm khóa ghi cho phạm vi nhỏ nếu nghiệp vụ cho phép.
- Dùng change data capture/outbox để áp dụng thay đổi phát sinh trong lúc backfill.
- Chạy reconciliation sau backfill.

### 9.2. Dual-write cần một nguồn sự thật

Dual-write thường được dùng trong giai đoạn chuyển tiếp nhưng dễ tạo inconsistency nếu không có transaction hoặc recovery.

Một số nguyên tắc:

- Nếu hai field cùng một database transaction, ghi trong cùng transaction.
- Nếu ghi qua hai hệ thống, dùng outbox/CDC hoặc workflow có retry và reconciliation.
- Định nghĩa field nào là canonical trong từng giai đoạn.
- Ghi metric khi hai biểu diễn khác nhau.
- Không để hai phiên bản cùng ghi hai nguồn dữ liệu độc lập mà không có conflict rule.
- Xác định khi nào dừng dual-write và ai phê duyệt.

### 9.3. Read shadow để so sánh

Có thể đọc cả cũ và mới trong chế độ chỉ so sánh, nhưng chỉ trả kết quả từ nguồn chính. Cần bảo đảm:

- Hai truy vấn không gây tải quá mức.
- Cùng một snapshot hoặc biết rõ data drift.
- Không để kết quả Shadow tạo side effect.
- Diff theo business semantics, không chỉ byte-for-byte.
- Có ngưỡng mismatch và quy trình dừng.

Read shadow là công cụ xác minh, không thay thế data validation.

## 10. Đồng bộ schema và dữ liệu trong nhiều region

Với database mỗi region hoặc replicated database, migration order phải gắn với replication topology.

### 10.1. Schema propagation

Trước khi chuyển traffic đến region B:

- Schema expand đã được áp dụng tại database mà B truy cập.
- Replication/DDL propagation đã hoàn tất theo cơ chế nền tảng.
- Read replica B đã nhận cột/index và dữ liệu cần thiết.
- App B không chạy code yêu cầu schema chưa có.
- Migration version được ghi nhận theo cluster/database.

Không giả định apply migration tại Region A sẽ tự động thay đổi schema ở mọi region. Điều này phụ thuộc database topology và cách nền tảng replicate DDL.

### 10.2. Data replication lag

Backfill ở primary có thể tạo replication lag. Nếu Canary đọc từ replica, có thể thấy dữ liệu chưa migrate dù primary đã hoàn tất. Cần:

- Theo dõi replication lag/watermark.
- Xác định read path có thể dùng primary tạm thời không.
- Không chuyển traffic sang region chưa đạt data watermark.
- Đặt timeout cho việc chờ replica bắt kịp.
- Có fallback/hold khi lag vượt ngưỡng.

### 10.3. Migration ownership

Với shared database, thường cần một migration owner hoặc pipeline duy nhất để tránh nhiều region cùng chạy DDL. Với database độc lập từng region, mỗi migration cần trạng thái riêng theo region và một trình tự rollout rõ.

Ghi nhận migration version ở tất cả database đích. Không dựa vào trạng thái của một cluster để kết luận toàn hệ thống đã sẵn sàng.

## 11. Rollback ứng dụng sau khi schema đã mở rộng

Một lợi ích chính của Expand–Migrate–Contract là có thể rollback application mà không cần rollback schema ngay.

Ví dụ:

- Schema S2 đã thêm cột mới.
- App v2 đang đọc/ghi S2.
- Canary phát hiện lỗi.
- Traffic quay về app v1.
- Schema S2 vẫn tồn tại và app v1 tiếp tục dùng các cột cũ.

Đây thường là đường rollback ít rủi ro hơn so với cố gắng đảo ngược DDL ngay lập tức.

### 11.1. Điều kiện rollback app

Trước khi chuyển về v1, xác minh:

- v1 đọc được schema hiện tại.
- v2 không ghi dữ liệu mà v1 không hiểu.
- Event/message mới có consumer v1 tương thích.
- Cache/session/token không dùng format phá vỡ v1.
- Không có migration phá hủy đã chạy.
- Traffic route và connection draining có thể thực hiện.

### 11.2. Khi rollback app không đủ

Nếu v2 đã ghi dữ liệu sai hoặc phát side effect:

- Tắt feature/producer gây lỗi để ngăn phát sinh thêm.
- Giữ schema mở rộng.
- Rollback app nếu code cũ tương thích.
- Đối soát record/event/transaction bị ảnh hưởng.
- Chạy data repair hoặc compensation đã được review.
- Không tự động chạy down migration.

### 11.3. Vì sao không nên rollback migration theo phản xạ?

Down migration có thể:

- Drop dữ liệu mới chưa được sao lưu.
- Không thể khôi phục thông tin đã gộp hoặc chuyển đổi mất mát.
- Phá code đang chạy ở region khác.
- Làm consumer không đọc được event hoặc record đã phát sinh.
- Giữ lock lâu và làm sự cố nghiêm trọng hơn.

Ưu tiên giữ schema mở rộng, rollback app hoặc forward fix. Chỉ chạy reverse migration nếu nó được thiết kế, kiểm thử và phù hợp với trạng thái dữ liệu hiện tại.

## 12. Điều kiện trước khi chuyển traffic và trước khi contract

### 12.1. Gate trước traffic shift

| Gate | Bằng chứng PASS | Nếu chưa đạt |
| --- | --- | --- |
| Schema expand | Migration version đúng ở database đích | Không deploy code phụ thuộc |
| Lock/DDL | Không còn migration đang chạy hoặc lock bất thường | HOLD và điều tra |
| App compatibility | v1 và v2 chạy được trên schema hiện tại | Không mở traffic |
| Backfill | Đạt tỷ lệ và invariant yêu cầu | Giữ read path cũ |
| Replication | Replica/region đạt watermark | Không route tới region đó |
| Consumer | Worker/report/ETL hiểu format mới | Chưa phát dữ liệu mới |
| Feature flag | Nhánh mới đang ở trạng thái kiểm soát | Không enable |
| Observability | Metric DB/app/data theo version sẵn sàng | Khôi phục telemetry |
| Rollback | v1 đọc được state hoặc có forward recovery được duyệt | Không tăng traffic |
| Approval | Owner release và data owner chấp thuận | Giữ trạng thái hiện tại |

### 12.2. Gate trước contract

- Không còn request tới phiên bản cũ.
- Không còn Pod, worker, cron, report hoặc ETL dùng schema cũ.
- Queue backlog/replay window không còn dữ liệu cần decoder/cột cũ.
- Backfill và reconciliation hoàn tất.
- Không còn fallback hoặc dual-write phụ thuộc trường cũ.
- Rollback window đã kết thúc.
- Backup/restore và retention được xác nhận.
- Migration contract có owner và approval riêng.

Contract không phải việc cleanup tự động chạy ngay sau khi traffic đạt 100%. Đây là một thay đổi riêng có thể ảnh hưởng nhiều consumer.

## 13. Runbook phối hợp migration và traffic shift

### Trước release

1. Inventory tất cả app, worker, report, ETL và region dùng schema.
2. Phân loại migration: expand, backfill, constraint, read/write switch hay contract.
3. Tạo compatibility matrix cho version cũ/mới.
4. Xác định migration owner, lock, timeout, retry và recovery.
5. Chạy thử DDL trên dữ liệu/kích thước tương đương.
6. Xác định backup, RPO/RTO và data validation.
7. Chuẩn bị dashboard cho migration progress, DB load, lag và app version.

### Trong release

1. Chạy migration expand bằng pipeline/Job có kiểm soát.
2. Xác minh migration ledger và schema ở tất cả database đích.
3. Deploy compatible code, giữ hành vi mới OFF.
4. Chạy backfill theo batch và theo dõi tải.
5. Đối soát dữ liệu, replica và consumer.
6. Chuyển traffic Canary/Rolling/Blue-Green theo từng bước.
7. Theo dõi SLI, DB error, mismatch, queue và business metric.
8. Chỉ mở rộng khi gate đạt.

### Khi phát hiện lỗi

- Dừng traffic shift và không chạy contract.
- Tắt feature flag hoặc producer mới nếu có thể.
- Giữ schema mở rộng để bảo vệ code cũ.
- Xác định migration đã chạy đến bước nào.
- Kiểm tra lock, transaction, migration ledger và dữ liệu đã ghi.
- Rollback application nếu tương thích.
- Dùng forward fix hoặc data repair khi state đã thay đổi.
- Chỉ rollback schema nếu có kế hoạch được kiểm chứng.

### Sau release

- Xác nhận mọi traffic/worker dùng phiên bản mục tiêu.
- Theo dõi fallback, dual-write mismatch và legacy query.
- Giữ schema cũ trong rollback window.
- Lưu migration record, data validation, image digest và decision.
- Chỉ contract sau khi mọi consumer cũ đã hết và owner phê duyệt.

## 14. Sai lầm thường gặp

| Sai lầm | Hệ quả | Cách phòng tránh |
| --- | --- | --- |
| Chuyển traffic trước khi expand schema | App mới query cột/bảng chưa tồn tại | Expand và verify trước traffic shift |
| Drop cột ngay sau khi v2 lên 100% | Rollback v1 và worker cũ bị phá vỡ | Giữ compatibility window và contract riêng |
| Chạy migration phá hủy cùng lúc deploy | Khó phân biệt lỗi DDL và lỗi app, rollback phức tạp | Tách migration expand/contract thành release step |
| Chỉ kiểm tra schema ở primary | Region/replica đích chưa nhận schema hoặc dữ liệu | Kiểm tra từng database/region và watermark |
| Backfill không có checkpoint | Job retry gây tải lớn hoặc ghi đè dữ liệu mới | Batch, checkpoint, idempotency và reconciliation |
| Dual-write không có nguồn chuẩn | Hai cột/bảng lệch nhau | Transaction/outbox và mismatch metric |
| Để app tự chạy DDL khi startup | Nhiều Pod tranh lock hoặc chạy migration đồng thời | Migration Job/pipeline có serialization |
| Coi migration Job Complete là dữ liệu đúng | Schema đã đổi nhưng backfill/logic có thể sai | Validation theo business invariant |
| Rollback cả schema theo phản xạ | Mất dữ liệu hoặc phá region khác | Giữ expand schema, rollback app trước |
| Không giữ consumer cũ tương thích | Queue/replay hoặc report lỗi sau traffic shift | Inventory worker, ETL và retention |
| Canary traffic nhỏ nên bỏ qua data risk | Một request có thể ghi dữ liệu dùng chung toàn hệ thống | Kiểm tra side effect và data compatibility |
| Không có owner cho contract | Cột/flag cũ tồn tại vô thời hạn hoặc bị xóa sớm | Gán owner, deadline và approval |

## 15. Bài thực hành: migration trước, traffic sau

### Mục tiêu

- Tạo schema mới trong khi app v1 vẫn phục vụ.
- Deploy app v2 tương thích trước khi chuyển traffic.
- Backfill và kiểm tra dữ liệu.
- Thực hiện Canary hoặc Blue-Green trên schema expanded.
- Mô phỏng rollback app nhưng giữ schema.
- Chỉ contract khi đã qua rollback window trong lab.

### Điều kiện lab

- Kubernetes cluster thử nghiệm hoặc namespace riêng.
- PostgreSQL sandbox.
- Ứng dụng checkout v1/v2.
- Migration tool có migration ledger.
- Deployment v1 và v2, readiness probe và Service/Gateway.
- Dashboard theo dõi DB connections, lock, replication lag, app version và business metric.
- Không chạy migration phá hủy trên production.

### Thực hành A — Expand trước khi deploy

1. Deploy checkout v1 và tạo dữ liệu mẫu.
2. Ghi lại baseline query, latency và số record.
3. Chạy migration expand thêm cột mới nhưng giữ cột cũ.
4. Xác minh migration ledger, schema và app v1 vẫn hoạt động.
5. Kiểm tra database lock và replication.
6. Deploy checkout v2 với flag đọc format mới đang OFF.
7. Xác nhận v2 vẫn phục vụ request bằng logic tương thích cũ.

### Thực hành B — Backfill và validate

1. Chạy backfill theo batch nhỏ.
2. Ghi checkpoint sau mỗi batch.
3. Tạo cập nhật đồng thời trong lúc backfill.
4. Xác minh điều kiện update không ghi đè giá trị mới.
5. Đối soát null, count, duplicate và business invariant.
6. Kiểm tra read replica đã nhận dữ liệu.
7. Chỉ đánh dấu data gate PASS khi mọi kiểm tra đạt.

### Thực hành C — Traffic shift

1. Chuyển 5% traffic sang v2.
2. Theo dõi error rate, latency, DB query và data mismatch theo version.
3. Nếu đạt, tăng lên 20%, 50% rồi 100% theo gate.
4. Mô phỏng lỗi ở v2 và dừng tăng traffic.
5. Route về v1; xác nhận v1 chạy trên schema expanded.
6. Kiểm tra dữ liệu v2 đã ghi vẫn đọc được bởi v1.
7. Ghi lại thời gian rollback và các record cần đối soát.

### Thực hành D — Contract riêng

1. Xác nhận không còn app/worker/report nào dùng cột cũ.
2. Xác nhận queue/replay và rollback window đã hết theo lab policy.
3. Lưu backup và migration record.
4. Review migration drop column.
5. Chạy contract trong lab.
6. Xác minh app v2, query plan và business data.
7. Ghi rõ sau contract, rollback về v1 cần phương án restore/forward recovery.

### Nhật ký lab

| Mốc | Schema | App traffic | Backfill | Gate | Quyết định |
| --- | --- | --- | --- | --- | --- |
| Baseline | S1 | v1 100% | Chưa chạy | Baseline pass | GO |
| Expand | S2 (cũ + mới) | v1 100% | Chưa chạy | v1 tương thích | GO |
| Compatible deploy | S2 | v1 + v2 flag OFF | Đang chạy | App compatibility | HOLD/GO |
| Validate | S2 | v1 + v2 flag OFF | Đạt | Data/replica pass | GO |
| Canary | S2 | v1 95%, v2 5% | Hoàn tất | SLI/business pass | Promote |
| Full traffic | S2 | v2 100% | Đã đối soát | Rollback window | Observe |
| Contract | S3 | v2 100% | Hoàn tất | Owner approval | Complete |

Các tỷ lệ và trạng thái trong bảng là ví dụ. Khi thực hành, ghi release ID, migration ID, image digest, timestamp và bằng chứng từng gate.

## 16. Tự kiểm tra kiến thức

1. Vì sao migration expand thường phải chạy trước khi chuyển traffic sang code mới?
2. Có thể deploy binary v2 trước khi backfill xong trong trường hợp nào?
3. Trong Rolling Update, vì sao schema phải hỗ trợ cả v1 và v2?
4. Vì sao Canary 5% vẫn có thể tạo data risk cho toàn hệ thống?
5. Khi nào nên chuyển read path sang cột mới?
6. Vì sao backfill cần checkpoint và idempotency?
7. Dual-write có thể tạo inconsistency nào và cần kiểm soát ra sao?
8. Vì sao không nên chạy drop column cùng release đầu tiên bật read path mới?
9. Khi rollback app về v1, có nhất thiết phải rollback schema không?
10. Những điều kiện nào cần đạt trước khi chạy contract migration?

**Gợi ý đối chiếu:** (1) code mới cần schema tồn tại trước khi request tới; (2) khi v2 hiểu cả dữ liệu cũ/mới, có fallback và chưa bật read path yêu cầu backfill hoàn tất; (3) hai phiên bản có thể cùng nhận traffic và worker cũ vẫn hoạt động; (4) record mới có thể được service/region khác đọc; (5) sau khi backfill, validation, replication và business invariant đạt; (6) để retry an toàn, không bỏ sót hoặc ghi đè cập nhật mới; (7) một write thành công còn write kia thất bại, cần transaction/outbox và reconciliation; (8) vì rollback v1 hoặc consumer cũ có thể còn cần cột; (9) không, thường giữ schema expanded nếu v1 tương thích; (10) không còn consumer cũ, hết rollback window, dữ liệu/queue đã đối soát, backup và owner approval.

---

**Nguyên tắc vận hành:** mở rộng schema trước khi chuyển traffic đến code mới; giữ phiên bản cũ hoạt động trong suốt compatibility window; backfill và xác minh dữ liệu trước khi chuyển read/write path; và chỉ contract khi không còn consumer cũ, không còn nhu cầu rollback về schema cũ và owner đã phê duyệt.
