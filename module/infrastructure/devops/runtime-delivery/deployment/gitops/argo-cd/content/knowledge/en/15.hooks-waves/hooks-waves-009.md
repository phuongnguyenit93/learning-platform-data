# Đánh giá migration dữ liệu và cơ chế bù trừ khi hook thất bại

## 1. Hook thất bại không cho biết dữ liệu đã quay về đâu

Một PreSync Job có thể cập nhật database thành công rồi lỗi ở bước kiểm tra cuối. Argo CD thấy Job thất bại và chặn rollout, nhưng database có thể đã chứa schema hoặc dữ liệu mới. Nếu chạy lại ngay trên giả định “chưa có gì thay đổi”, tác vụ có thể ghi trùng hoặc làm sai trạng thái đã hoàn thành.

Tương tự, một PostSync smoke test thất bại không làm database tự trở về schema trước. Rollback manifest Kubernetes cũng không đồng nghĩa rollback dữ liệu.

Vì vậy, đánh giá migration phải tách kết quả của Argo CD operation, trạng thái thực thi Job và trạng thái thật của database hoặc dịch vụ bên ngoài. Bài này trình bày cách chọn phase, thiết kế khả năng chạy lại và quyết định sửa tiến hay bù trừ.

Lab dùng một database PostgreSQL riêng chỉ có dữ liệu giả để phân biệt lỗi trước COMMIT với lỗi sau COMMIT. Không thực hiện các ví dụ trên dữ liệu ứng dụng thật và không dùng một hook để tự động xóa dữ liệu khi chưa xác định trạng thái.

## 2. Phân loại thay đổi trước khi gắn vào hook

| Loại migration | Ví dụ | Câu hỏi cần đánh giá |
|---|---|---|
| Mở rộng schema | Thêm cột tùy chọn hoặc bảng mới | Code cũ có tiếp tục chạy khi schema mở rộng không? |
| Backfill dữ liệu | Tính giá trị cho các hàng hiện có | Có chia batch, checkpoint và kiểm tra tính đúng được không? |
| Chuyển cách đọc/ghi | Code mới dùng field mới | Phiên bản cũ/mới cùng chạy có tương thích không? |
| Thu hẹp schema | Xóa cột hoặc bỏ định dạng cũ | Mọi consumer đã thôi dùng chưa, khôi phục thế nào? |
| Thao tác ngoài database | Gọi API, đổi object storage, phát sự kiện | Có transaction chung, idempotency key hoặc bù trừ phù hợp không? |

Không coi mọi migration là một câu lệnh ngắn hoàn thành trong thời gian rollout. Backfill hàng triệu bản ghi có thể cần một tác vụ riêng, quan sát tiến độ và giới hạn tải, thay vì giữ một PreSync Job chờ lâu.

Cũng không đánh giá khả năng quay lui chỉ bằng việc có viết được một file `down.sql`. Nếu bước forward đã gộp, xóa hoặc biến đổi thông tin không thể suy ngược, một script ngược hình thức không khôi phục được dữ liệu gốc.

Phải biết hệ quản trị, phiên bản, loại lệnh và tài nguyên bên ngoài thực sự tham gia. Tính chất transaction của một công cụ không thể suy rộng thành tính chất của toàn bộ quy trình triển khai.

## 3. Transaction có một ranh giới cụ thể

Một transaction database có thể gộp các thay đổi được hỗ trợ thành một đơn vị commit/rollback. Nhưng ranh giới đó chỉ bao phủ những thao tác nằm trong transaction và có ngữ nghĩa được database bảo đảm.

| Tình huống | Điều có thể xảy ra khi Job báo lỗi |
|---|---|
| Lỗi trước COMMIT trong transaction chưa hoàn tất | Thay đổi của transaction có thể bị rollback theo cơ chế database |
| COMMIT đã thành công, sau đó script lỗi | Dữ liệu đã commit vẫn tồn tại |
| Mỗi batch commit riêng | Các batch trước có thể còn, batch sau chưa hoàn tất |
| Gửi request ra dịch vụ ngoài rồi lỗi | Tác động ngoài database có thể đã xảy ra |
| Mất phản hồi lúc COMMIT | Máy khách có thể chưa biết kết quả, cần đối soát trạng thái |

PostgreSQL mô tả tính nguyên tử của transaction trong [Transactions](https://www.postgresql.org/docs/17/tutorial-transactions.html). Không suy ra mọi lệnh DDL đều dùng được trong mọi transaction: chẳng hạn `CREATE INDEX CONCURRENTLY` có ràng buộc riêng và không được chạy trong transaction block theo [CREATE INDEX](https://www.postgresql.org/docs/17/sql-createindex.html).

Một lần rollback ở transaction chưa commit khác với một hành động bù trừ sau khi dữ liệu đã commit. Bù trừ là một tác vụ mới, có điều kiện và có thể thất bại riêng; không phải quay ngược thời gian.

## 4. Chọn phase theo tương thích ứng dụng và dữ liệu

PreSync có thể phù hợp với một bước mở rộng schema tương thích code cũ, cần hoàn thành trước rollout mới. Tuy nhiên, trong lúc PreSync chạy, những Pod cũ vẫn có thể phục vụ người dùng và ghi dữ liệu.

PostSync có thể kiểm chứng release mới đã đọc/ghi đúng theo schema mong muốn. Nó không nên là nơi duy nhất tạo schema bắt buộc mà code mới cần để khởi động, vì lúc đó workload có thể không đạt health để PostSync bắt đầu.

Sync hook và waves có thể điều phối thêm bên trong giai đoạn triển khai, nhưng cần một contract rõ cho thứ tự và điều kiện. Phase/wave không tự tạo transaction chung giữa Kubernetes và database. Cơ chế hooks được mô tả trong [Sync Phases and Waves](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-waves/).

| Thiết kế dự định | Nguy cơ nếu không kiểm tra tương thích |
|---|---|
| PreSync xóa cột mà code cũ đang dùng | Dịch vụ có thể lỗi trước khi rollout bắt đầu |
| PostSync tạo field bắt buộc cho code mới | Workload có thể không khỏe để tới được PostSync |
| SyncFail luôn chạy down migration | Có thể làm hỏng dữ liệu mà code mới hoặc request đã sử dụng |
| Rollback image ngay khi smoke test lỗi | Code cũ có thể không đọc được schema/dữ liệu hiện tại |

Nếu có migration phá tương thích, cần một kế hoạch chuyển trạng thái được đánh giá riêng, có thể gồm dừng ghi, cửa sổ vận hành hoặc thay đổi nhiều release. Không giải quyết chỉ bằng đổi annotation hook.

## 5. Mở rộng rồi chuyển đổi, thu hẹp sau

Một cách tổ chức thường hữu ích là chia thay đổi thành nhiều giai đoạn tương thích:

1. Thêm cấu trúc mới mà vẫn giữ đường cũ hoạt động.
2. Triển khai code có thể làm việc với trạng thái chuyển tiếp theo hợp đồng đã chọn.
3. Backfill dữ liệu có checkpoint và kiểm tra.
4. Chuyển consumer sang cấu trúc mới, quan sát đủ các đường đọc/ghi.
5. Chỉ bỏ cấu trúc cũ khi đã chứng minh không còn consumer cần nó.

Ví dụ, thêm cột mới và giữ cột cũ có thể tạo cơ hội quay lui code mà không phải lập tức xóa dữ liệu mới. Nhưng dual write cũng có rủi ro riêng: hai lần ghi có thể không cùng thành công, cần quy tắc ưu tiên, đối soát và xử lý dữ liệu dở dang.

Không coi thêm cột là luôn không gây ảnh hưởng. DDL, default, constraint và kích thước bảng có thể tạo khóa hoặc tải khác nhau theo hệ quản trị/phiên bản. Thử với dữ liệu và lưu lượng đại diện, kiểm tra lock timeout, thời lượng và đường ghi đồng thời.

Giai đoạn thu hẹp nên có tiêu chí riêng thay vì tự chạy trong cùng hook vừa đưa code mới lên. Việc “rollout vừa Healthy” chưa chứng minh mọi batch worker, báo cáo hoặc ứng dụng khác đã thôi dùng cấu trúc cũ.

## 6. Chạy lại an toàn cần nhiều hơn IF NOT EXISTS

Một migration có thể bị chạy lại bởi người vận hành, Argo CD retry, Job controller hoặc một pipeline khác. Kubernetes cũng không cung cấp bảo đảm chung rằng chương trình Job chỉ được khởi chạy đúng một lần. Xem [Jobs: Handling failures](https://kubernetes.io/docs/concepts/workloads/controllers/job/).

Các thành phần cần thiết thường gồm:

- Một định danh migration ổn định và nội dung/version được kiểm soát.
- Ledger ghi bước nào đã hoàn thành và checksum của artifact tương ứng.
- Kiểm tra precondition/postcondition trên schema và dữ liệu thực tế.
- Khóa hoặc cơ chế điều phối để tránh nhiều runner cùng thực hiện ngoài ý định.
- Cách nhận biết và tiếp tục phần dở dang, hoặc dừng để điều tra khi không thể suy luận an toàn.

`CREATE TABLE IF NOT EXISTS` không chứng minh bảng hiện có có đúng schema. `INSERT ... ON CONFLICT DO NOTHING` không chứng minh bản ghi trùng có đúng nội dung. Một thông báo “already applied” chỉ đáng tin khi đã đối chiếu trạng thái/phiên bản theo contract.

Ledger và thay đổi dữ liệu nên được ghi cùng transaction khi điều kiện cho phép. Nếu ghi ledger thành công trước khi tác vụ chính hoàn thành, lần retry có thể bỏ qua một migration chưa thực sự xong.

Một checksum cố định giúp phát hiện ai đó sửa nội dung migration đã triển khai dưới cùng ID. Nó không tự kiểm chứng mọi dữ liệu nghiệp vụ; postcondition vẫn cần thiết.

## 7. Khóa migration phải nằm ở phạm vi cùng tài nguyên dữ liệu

Một Application có một operation đang chạy không ngăn một Application khác, một cluster khác hoặc một công cụ ngoài Argo CD gọi cùng database. Tên Job không phải distributed lock.

Có thể sử dụng khả năng khóa của hệ quản trị hoặc migration framework phù hợp. Với PostgreSQL, advisory locks có thể mang ý nghĩa do ứng dụng định nghĩa; mọi runner cần tuân theo cùng quy ước thì khóa mới điều phối được chúng. Phân biệt session-level và transaction-level để hiểu lúc nào khóa được giải phóng. Xem [Explicit Locking](https://www.postgresql.org/docs/17/explicit-locking.html).

Cần giới hạn thời gian chờ khóa và thời gian câu lệnh. Khóa không được giữ vô hạn chỉ vì một runner không có deadline. Đồng thời, timeout của Job không được diễn giải như xác nhận mọi request đã bị database hoàn tác.

Khi runner bị ngắt hoặc mất kết nối, điều tra transaction/session thực tế và ledger. Một request đã được database nhận có thể cần thời gian kết thúc; tránh gửi thêm migration đối nghịch trước khi biết trạng thái.

Không cho migration runner quyền superuser chỉ để tránh lỗi. Quyền cần đủ cho schema/tác vụ cụ thể và khác với quyền ứng dụng dùng ở runtime.

## 8. SyncFail bù trừ phải có điều kiện, không mặc định chạy down

Một SyncFail hook có thể thu thập thông tin hoặc thực hiện một hành động bù trừ đã thiết kế. Nhưng nó không tự biết migration nào đã commit, request nào có tác động, dữ liệu nào đang được người dùng mới sử dụng.

Trước một hành động bù trừ, cần xác định:

| Điều kiện | Ví dụ câu hỏi |
|---|---|
| Xác định đúng operation/tài nguyên | Bản ghi này có thực sự do lượt đang xử lý tạo không? |
| Biết trạng thái hiện tại | Tác vụ còn reserved hay đã được consumed? |
| Không xóa thay đổi hợp lệ sau đó | Có version/condition để tránh ghi đè người dùng khác không? |
| Có khả năng chạy lại | Bù trừ lần hai có tạo tác động mới không? |
| Có bằng chứng hoàn tất | Ledger/status nào xác nhận kết quả? |
| Có xử lý khi bù trừ lỗi | Ai tiếp tục, dữ liệu nào còn ở trạng thái trung gian? |

Một ví dụ khái niệm là chỉ giải phóng reservation có cùng operation ID, trạng thái reserved và version mong đợi. Nếu nó đã consumed, không được tự đặt lại chỉ vì hook cũ thất bại.

Điều kiện so sánh và số hàng ảnh hưởng phải được kiểm tra; một UPDATE tác động 0 hàng không luôn đồng nghĩa thành công. Nó có thể là dấu hiệu trạng thái đã thay đổi ngoài contract.

Không gắn một lệnh `DROP COLUMN`, reset bảng hoặc xóa namespace vào SyncFail để giả lập rollback tổng quát. Những hành động đó có thể phá dữ liệu hoặc hệ thống đang phục vụ bởi phần triển khai đã thành công trước đó.

## 9. Bù trừ, sửa tiến và khôi phục backup có mục tiêu khác nhau

| Hướng xử lý | Khi cần cân nhắc | Giới hạn |
|---|---|---|
| Retry cùng bước | Lỗi tạm và bước có thể lặp sau khi kiểm tra | Không tự sửa script sai hoặc dữ liệu không rõ |
| Sửa tiến | Giữ dữ liệu đã hợp lệ và hoàn tất trạng thái mới | Cần tương thích phần đang chạy và kiểm chứng phần còn thiếu |
| Bù trừ | Có hành động nghiệp vụ bù phù hợp cho tác động đã commit | Là tác vụ mới, không tự khôi phục nguyên trạng |
| Rollback code/manifest | Phiên bản cũ tương thích dữ liệu hiện tại | Không tự đảo ngược migration |
| Restore backup/PITR | Cần phục hồi dữ liệu theo một mục tiêu thời điểm | Cần đánh giá dữ liệu ghi sau đó và quy trình khôi phục |

Không mặc định restore toàn database là cách bù trừ cho một migration trong hệ thống dùng chung. Việc đó có thể ảnh hưởng những thay đổi hợp lệ không liên quan. Cần người chịu trách nhiệm dữ liệu, phạm vi và mục tiêu khôi phục rõ ràng.

Giữ thêm cấu trúc tương thích trong giai đoạn chuyển đổi có thể tạo nhiều lựa chọn sửa tiến hoặc quay lui code hơn việc xóa sớm. Tuy nhiên, phải quản lý trạng thái chuyển tiếp và thời điểm loại bỏ phần cũ, không giữ nợ chuyển đổi vô thời hạn.

Nếu SyncFail chính nó lỗi, operation vẫn cần được đánh giá thất bại và có bước xử lý tiếp. Không ghi “đã rollback” chỉ vì Job bù trừ được tạo hoặc đã chạy một phần.

## 10. Lab: phân biệt lỗi trong transaction và lỗi sau COMMIT

### Điều kiện chuẩn bị

Dùng PostgreSQL lab tương thích với cú pháp ví dụ PostgreSQL 17, client `psql`, một database riêng tên `argo_migration_lab` và tài khoản chỉ dành cho lab. Không kết nối tới database ứng dụng thật hoặc bản sao chứa dữ liệu nhạy cảm.

Database đã được chuẩn bị trước theo quy trình của môi trường. Bài không tự tạo cluster database, không cấp quyền superuser và không yêu cầu cấu hình credential trong Git. Dùng cơ chế kết nối lab đã có; các lệnh luôn chỉ rõ `-d argo_migration_lab` và không in mật khẩu.

Schema `argocd_migration_demo` phải chưa tồn tại. Nếu đã có schema không rõ nguồn gốc, chọn một schema lab mới và sửa nhất quán các ví dụ thay vì xóa nó để chạy lại.

Các file SQL dưới đây được chạy riêng bằng psql trong database dữ liệu giả. Chúng mô phỏng những trạng thái mà hook có thể gặp; không phải một bộ migration dùng chung cho hệ thống sản xuất.

### Bước 1: tạo dữ liệu nền

Tạo file `00-baseline.sql`:

```sql
DO $$
BEGIN
  IF current_database() <> 'argo_migration_lab' THEN
    RAISE EXCEPTION 'Unexpected database for this lab';
  END IF;
END
$$;

BEGIN;
CREATE SCHEMA argocd_migration_demo;
CREATE TABLE argocd_migration_demo.items (
  id integer PRIMARY KEY,
  old_value text NOT NULL,
  new_value text
);
CREATE TABLE argocd_migration_demo.applied_steps (
  version text PRIMARY KEY,
  checksum text NOT NULL,
  applied_at timestamptz NOT NULL DEFAULT now()
);
INSERT INTO argocd_migration_demo.items (id, old_value)
VALUES (1, 'alpha'), (2, 'beta');
COMMIT;
```

Chạy từ môi trường client đã kết nối đúng host/user lab:

```sh
psql -X -v ON_ERROR_STOP=1 -d argo_migration_lab -f 00-baseline.sql
```

Không thêm `IF NOT EXISTS` để giấu một schema nền không như dự kiến. Nếu file báo lỗi do object đã tồn tại, kiểm tra trạng thái trước khi tiếp tục.

`-X` bỏ file cấu hình psql cá nhân/hệ thống; `ON_ERROR_STOP` giúp lỗi SQL không bị lướt qua như một kết quả thành công chung của script. Cách dùng và mã thoát được mô tả trong [psql](https://www.postgresql.org/docs/17/app-psql.html).

### Bước 2: cố ý lỗi trước COMMIT

Tạo file `10-fail-before-commit.sql`:

```sql
BEGIN;
SET LOCAL lock_timeout = '3s';
SET LOCAL statement_timeout = '20s';
UPDATE argocd_migration_demo.items
SET new_value = upper(old_value)
WHERE new_value IS NULL;
SELECT 1 / 0;
COMMIT;
```

Chạy:

```sh
psql -X -v ON_ERROR_STOP=1 -d argo_migration_lab -f 10-fail-before-commit.sql
```

Lệnh dự kiến thoát lỗi ở phép chia cho 0. Trong lượt script không tương tác này, transaction chưa commit không được giữ như một migration đã hoàn thành. Đọc bằng kết nối mới:

```sh
psql -X -v ON_ERROR_STOP=1 -d argo_migration_lab -c "SELECT id, old_value, new_value FROM argocd_migration_demo.items ORDER BY id;"
```

Kỳ vọng `new_value` của hai hàng vẫn NULL. Kết luận gắn với transaction và lệnh của ví dụ; không mở rộng thành mọi Job lỗi đều tự rollback mọi tác động.

### Bước 3: cố ý lỗi sau COMMIT

Tạo file `20-fail-after-commit.sql`:

```sql
BEGIN;
SET LOCAL lock_timeout = '3s';
SET LOCAL statement_timeout = '20s';
UPDATE argocd_migration_demo.items
SET new_value = upper(old_value)
WHERE new_value IS NULL;
INSERT INTO argocd_migration_demo.applied_steps (version, checksum)
VALUES ('expand-v1', 'lab-content-v1');
COMMIT;

SELECT 1 / 0;
```

Chạy bằng `-f` như một script riêng:

```sh
psql -X -v ON_ERROR_STOP=1 -d argo_migration_lab -f 20-fail-after-commit.sql
```

Không ghép toàn bộ nội dung thành một chuỗi `-c` và không thêm `--single-transaction` cho lượt này; bài cố ý dùng một COMMIT tường minh trước lỗi sau cùng.

Lệnh vẫn dự kiến thoát lỗi, nhưng kết nối mới cần thấy `ALPHA`, `BETA` trong cột mới và bản ghi `expand-v1` đã tồn tại. Đọc:

```sh
psql -X -v ON_ERROR_STOP=1 -d argo_migration_lab -c "SELECT id, old_value, new_value FROM argocd_migration_demo.items ORDER BY id;"
psql -X -v ON_ERROR_STOP=1 -d argo_migration_lab -c "SELECT version, checksum FROM argocd_migration_demo.applied_steps;"
```

Đây là mô hình “hook lỗi nhưng phần migration đã commit”. Mã thoát của process không đủ để quyết định chạy lại một INSERT hoặc backfill từ đầu.

Không chạy lại nguyên file 20 để sửa lỗi: bản ghi version đã có, và lỗi sau commit vẫn chưa được loại bỏ. Hãy xác định trạng thái rồi dùng bước có contract lặp phù hợp.

## 11. Tiếp tục có kiểm tra thay vì ghi trùng

Tạo file `30-reconcile-step.sql`:

```sql
BEGIN;
SET LOCAL lock_timeout = '3s';
SET LOCAL statement_timeout = '20s';

DO $$
DECLARE
  stored_checksum text;
BEGIN
  IF NOT pg_try_advisory_xact_lock(24001) THEN
    RAISE EXCEPTION 'Another cooperating lab migration runner holds the lock';
  END IF;

  SELECT checksum INTO stored_checksum
  FROM argocd_migration_demo.applied_steps
  WHERE version = 'expand-v1';

  IF FOUND THEN
    IF stored_checksum <> 'lab-content-v1' THEN
      RAISE EXCEPTION 'Migration content marker mismatch';
    END IF;
  ELSE
    UPDATE argocd_migration_demo.items
    SET new_value = upper(old_value)
    WHERE new_value IS NULL;

    INSERT INTO argocd_migration_demo.applied_steps (version, checksum)
    VALUES ('expand-v1', 'lab-content-v1');
  END IF;

  IF EXISTS (
    SELECT 1
    FROM argocd_migration_demo.items
    WHERE new_value IS NULL OR new_value <> upper(old_value)
  ) THEN
    RAISE EXCEPTION 'Lab data postcondition failed';
  END IF;
END
$$;
COMMIT;
```

Chạy hai lần riêng:

```sh
psql -X -v ON_ERROR_STOP=1 -d argo_migration_lab -f 30-reconcile-step.sql
```

Sau mỗi lần, đọc dữ liệu và ledger bằng các lệnh kiểm tra đã có. Kỳ vọng cùng một version vẫn chỉ có một bản ghi và dữ liệu giữ đúng postcondition.

`lab-content-v1` là marker nội dung đơn giản để học cách đối chiếu, không phải checksum mật mã được tính từ file. Một quy trình thật cần artifact bất biến và checksum tương ứng với migration đã review; không dùng một chuỗi đặt tay như chứng cứ nội dung không đổi.

Khóa advisory trong ví dụ chỉ điều phối các runner dùng cùng quy ước trong database. Nó không ngăn một client khác bỏ qua khóa và sửa bảng. Lab có hai hàng giả, không có ghi đồng thời của ứng dụng; môi trường thật cần contract xử lý concurrent writes rõ hơn.

Postcondition cố ý không tự ghi đè một `new_value` khác đã có. Khi dữ liệu lệch, script dừng để điều tra. Đó là lựa chọn khác với việc UPDATE mọi hàng rồi tuyên bố trạng thái đã được sửa.

## 12. Đưa migration runner vào hook có chủ đích

Sau khi script và quy trình đã được thử riêng, một Job hook có thể gọi runner được đóng gói theo phiên bản. Cấu trúc minh họa:

```yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: app-migration-expand-v1
  namespace: migration-lab
  annotations:
    argocd.argoproj.io/hook: PreSync
    argocd.argoproj.io/hook-delete-policy: BeforeHookCreation
spec:
  backoffLimit: 0
  activeDeadlineSeconds: 180
  template:
    spec:
      restartPolicy: Never
      automountServiceAccountToken: false
      containers:
        - name: migrate
          image: registry.example.com/lab/migration-runner:reviewed-v1
          command: ["/app/migrate"]
          args: ["apply", "expand-v1"]
          env:
            - name: DB_CONNECTION
              valueFrom:
                secretKeyRef:
                  name: migration-lab-connection
                  key: connection
          resources:
            requests:
              cpu: 50m
              memory: 64Mi
            limits:
              cpu: 200m
              memory: 128Mi
          securityContext:
            runAsNonRoot: true
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
```

Đây là khung tích hợp, không phải image/runner đã được cung cấp để chạy ngay. `registry.example.com`, `/app/migrate` và contract biến môi trường cần được thay bằng artifact thật đã xây dựng/kiểm chứng. Runner phải hỗ trợ user không root, thư mục tạm nếu cần, timeout kết nối/câu lệnh và mã thoát chính xác.

Namespace và Secret phải tồn tại trước PreSync theo thiết kế. Không đặt Secret bắt buộc chỉ ở phase Sync rồi mong migration dùng được ngay ở lần cài đầu. Credential không xuất hiện trong nguồn, args URL hoặc log; quyền database của runner phải đúng phạm vi migration.

Không sao chép trực tiếp một shell script kiểm chứng lab vào image rồi mặc định nó đủ cho dữ liệu lớn. Chuẩn bị migration framework, ledger, lock, observability và contract tương thích của ứng dụng trước khi đưa vào luồng phát hành.

Với mutation dài, cân nhắc tách nó thành giai đoạn có checkpoint rồi dùng hook xác minh điều kiện trước rollout. Đừng để mỗi lần sync Application vô tình bắt đầu lại toàn bộ backfill.

## 13. Đánh giá một cơ chế bù trừ bằng trạng thái cụ thể

Giả sử một tác vụ tạo reservation tạm rồi lỗi trước khi hoàn tất quy trình. Một ý tưởng bù trừ có thể là chuyển đúng reservation của operation đó từ reserved sang released.

Pseudocode cần thể hiện các điều kiện:

```text
đọc record bằng operation_id đã xác nhận
nếu đã released và ledger phù hợp: xác minh rồi kết thúc lặp an toàn
nếu đang reserved và version đúng: đổi sang released bằng điều kiện so sánh
nếu đã consumed hoặc version khác: dừng để đánh giá trạng thái mới
ghi kết quả bù trừ cùng thông tin cần truy vết
```

Không thay bằng “xóa tất cả reservation mang tiền tố deployment”. Những bản ghi đó có thể thuộc operation khác hoặc đã được nghiệp vụ sử dụng.

Nếu bù trừ liên quan dịch vụ ngoài, cần idempotency key, timeout và cách đối soát khi mất phản hồi. Một request timeout không chứng minh bên ngoài chưa nhận hành động; gửi lại request đối nghịch có thể làm sai thứ tự nghiệp vụ.

Không bắt buộc mọi hành động bù trừ phải tự động. Những trạng thái không thể xác định an toàn nên được giữ với bằng chứng và chuyển cho người có trách nhiệm dữ liệu. Quan trọng là quy trình biết nó đã làm gì và chưa biết gì, thay vì giả một kết quả thành công.

## 14. Khi hook thất bại: thu thập bằng chứng trước thao tác tiếp theo

Với Application thật, bắt đầu bằng thông tin operation và Job của đúng lần chạy:

```sh
argocd app get migration-lab --argocd-context lab-argocd --show-operation
argocd app get migration-lab --argocd-context lab-argocd -o yaml
kubectl --context lab-cluster -n migration-lab get jobs,pods
```

Context và tên là minh họa. Ghi revision, artifact migration, Job/Pod UID, phase lỗi, mã thoát và log đã lọc thông tin nhạy cảm. Sau đó đọc ledger, schema/data postcondition và trạng thái session/lock bằng quyền quan sát phù hợp.

| Bằng chứng | Quyết định nó hỗ trợ |
|---|---|
| Migration chưa bắt đầu do image lỗi | Sửa môi trường runner trước khi đánh giá dữ liệu |
| Transaction đã rollback và không có tác động ngoài | Có thể đánh giá retry sau khi sửa nguyên nhân |
| Ledger/data xác nhận commit thành công | Không chạy lại tác vụ ghi mù; xử lý phần kiểm tra hoặc bước sau |
| Một số batch đã commit | Tiếp tục từ checkpoint hoặc đánh giá bù trừ theo phạm vi |
| Không biết kết quả request ngoài | Đối soát trước khi gửi thêm tác động |
| Code/schema không tương thích | Chọn kế hoạch sửa tiến/quay lui dữ liệu có đánh giá riêng |

Tắt auto-sync không tự hủy operation/retry đang chạy. Retry còn có thể nhận revision mới nếu policy cho phép; kiểm tra strategy thực tế và nguồn quản lý Application. Xem [Automated Sync Policy](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/).

Nếu cần terminate operation đang chạy, thực hiện theo quy trình đã đánh giá rồi xác minh tác vụ/database sau đó. [Lệnh terminate-op](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_terminate-op/) không phải cơ chế rollback dữ liệu.

Selective sync bỏ qua hooks theo cơ chế của Argo CD. Không triển khai riêng workload để vượt một migration lỗi rồi ghi nhận release đã đi qua đủ điều kiện. Xem [Selective Sync](https://argo-cd.readthedocs.io/en/stable/user-guide/selective_sync/).

## 15. Điều kiện hoàn tất và bài học từ lab

Một lần xử lý migration hoàn tất cần nối được trạng thái database, code đang chạy và nguồn khai báo. Các điểm kiểm chứng nên gồm phiên bản schema, ledger/checksum, dữ liệu sau chuyển đổi, tính tương thích code cũ/mới và những tác động ngoài database.

Trong lab, hai lần psql đều báo lỗi nhưng tạo hai kết quả khác nhau:

- Lỗi trước COMMIT không để lại phần UPDATE của transaction chưa hoàn tất.
- Lỗi sau COMMIT để lại dữ liệu và ledger đã được ghi.
- Bước tiếp tục có kiểm tra nhận biết trạng thái đã hoàn thành và xác minh postcondition thay vì tạo thêm bản ghi trùng.

Bài không chứng minh PostgreSQL transaction giải quyết được mọi loại migration hoặc mọi hệ quản trị khác. Nó giúp thấy lý do không được dùng trạng thái Failed của hook làm nguồn sự thật duy nhất về dữ liệu.

Không có bước DROP schema/database trong bài. Nếu dọn lab, dùng quy trình dữ liệu giả đã xác định đúng phạm vi; không sao chép một lệnh xóa để dùng trên database chung.

Biên bản cuối nên nói rõ migration nào đã commit, bước nào thất bại, hành động bù trừ/sửa tiến nào đã chạy và dữ liệu nào đã được kiểm chứng. Câu “hook retry thành công” thiếu thông tin để đánh giá an toàn dữ liệu của release.

## 16. Câu hỏi tự kiểm tra

1. PreSync Job lỗi sau COMMIT có bảo đảm database vẫn ở trạng thái trước migration không?
2. Vì sao đặt down migration vào SyncFail không tạo ra rollback tổng quát?
3. Khi code cũ vẫn phục vụ traffic, cần đánh giá gì trước một migration PreSync?
4. Ledger ghi version đã có nhưng checksum khác phải được xử lý như thế nào?
5. Advisory lock ở database khác gì một Job chỉ có một Pod theo ý định?
6. Nếu một request commit hoặc API ngoài bị mất phản hồi, vì sao không được giả định tác động chưa xảy ra?
7. Khác biệt giữa bù trừ, sửa tiến và restore backup là gì?
8. Vì sao giai đoạn thu hẹp schema cần tiêu chí độc lập với một rollout vừa Healthy?
9. Những bằng chứng nào cần có trước khi chạy lại một migration đã báo lỗi?

Migration có thể được điều phối bởi hooks, nhưng an toàn dữ liệu đến từ contract tương thích, transaction đúng phạm vi, khả năng chạy lại và trạng thái có thể đối soát. Cơ chế bù trừ chỉ đáng tin khi nó biết chính xác tác động cần xử lý và những thay đổi hợp lệ phải được giữ.