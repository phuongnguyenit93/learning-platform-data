# Quản lý thay đổi cơ sở dữ liệu tương thích với ứng dụng

Bài học thuộc chương **Phát hành và quay lui** của mô-đun `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI`. Mô-đun hướng dẫn thiết kế pipeline GitLab CI/CD bằng `.gitlab-ci.yml`, từ job, stage, rule và runner đến build, kiểm thử, đóng gói và triển khai. Người học cũng thực hành quản lý artifact, cache, secrets, merge request và môi trường phát hành để tự động hóa quy trình giao phần mềm an toàn.

Ứng dụng và cơ sở dữ liệu thường được phát hành ở hai thời điểm khác nhau. Trong một đợt rolling deployment, phiên bản ứng dụng cũ và mới có thể cùng chạy trong lúc các instance được cập nhật. Nếu migration đổi hoặc xóa cấu trúc dữ liệu quá sớm, một instance cũ vẫn đang chạy có thể truy vấn cột đã bị xóa hoặc ghi dữ liệu theo định dạng mới mà nó không hiểu. Khi đó, một bản phát hành ứng dụng tưởng như đơn giản có thể gây lỗi diện rộng và làm cho rollback trở nên khó khăn.

Quản lý thay đổi database tương thích với ứng dụng nghĩa là thiết kế migration và trình tự phát hành để phiên bản ứng dụng đang chạy, phiên bản sắp triển khai và phiên bản có thể phải quay lui đều làm việc được với schema trong giai đoạn chuyển tiếp. Kỹ thuật quan trọng là **expand-contract**: mở rộng schema trước, chuyển đổi ứng dụng và dữ liệu theo từng bước, rồi chỉ thu hẹp/xóa cấu trúc cũ khi không còn phiên bản nào phụ thuộc vào nó.

## 1. Vì sao thay đổi schema cần tương thích ngược và xuôi?

Schema là cấu trúc dữ liệu mà ứng dụng dựa vào, gồm bảng, cột, kiểu dữ liệu, constraint, index, view, procedure và quan hệ giữa các đối tượng. Khi schema thay đổi, nhiều phiên bản ứng dụng có thể cùng truy cập database:

- **Phiên bản cũ:** vẫn đang phục vụ request trong quá trình rollout hoặc có thể được khôi phục nếu release mới gặp lỗi.
- **Phiên bản mới:** bắt đầu đọc/ghi theo schema mới.
- **Worker hoặc consumer nền:** có thể chạy độc lập và được nâng cấp muộn hơn web application.
- **Job định kỳ:** có thể tiếp tục chạy theo lịch với binary hoặc cấu hình cũ.

Một migration an toàn cần xem xét hai chiều tương thích:

- **Backward compatibility:** schema mới vẫn cho phép ứng dụng cũ tiếp tục hoạt động. Ví dụ thêm một cột nullable không làm hỏng câu lệnh cũ vốn không tham chiếu cột đó.
- **Forward compatibility:** ứng dụng mới có thể hoạt động trong giai đoạn schema mới chỉ được mở rộng một phần hoặc dữ liệu cũ chưa được chuyển đổi xong. Ví dụ code mới biết đọc cột mới nếu có giá trị và fallback sang cột cũ trong giai đoạn backfill.

Có thể kiểm tra rõ hơn bằng ma trận phiên bản:

| Ứng dụng | Schema cũ | Schema đã expand | Schema đã contract |
| --- | --- | --- | --- |
| Bản cũ | Hoạt động | Phải tiếp tục hoạt động | Thường không hoạt động nếu cấu trúc cũ đã bị xóa |
| Bản mới tương thích | Chỉ hoạt động nếu code có fallback cho schema cũ | Hoạt động trong giai đoạn chuyển tiếp | Hoạt động sau khi code không còn tham chiếu cấu trúc cũ |

Mục tiêu tối thiểu của expand-contract là giữ cho bản cũ hoạt động trên schema đã expand và bản mới tương thích hoạt động trên schema đã expand. Không triển khai contract cho đến khi bản cũ không còn cần rollback.

Không phải mọi thay đổi đều tự động tương thích. Xóa cột, đổi tên cột, đổi kiểu dữ liệu không tương thích, thêm constraint bắt buộc ngay lập tức hoặc thay đổi ý nghĩa dữ liệu có thể làm phiên bản khác lỗi. Vì vậy, migration phải được xem là một phần của thiết kế release, không chỉ là một câu lệnh SQL chạy trước khi deploy.

## 2. Mô hình expand-contract

Expand-contract chia một thay đổi lớn thành các bước nhỏ để ứng dụng và database có thể chuyển đổi dần. Mô hình này đặc biệt hữu ích khi cần đổi tên cột, tách bảng, thay đổi cấu trúc quan hệ hoặc thay đổi cách biểu diễn dữ liệu.

```mermaid
flowchart TD
    A[Schema cũ và ứng dụng cũ] --> B[Expand: thêm cấu trúc mới]
    B --> C[Deploy code tương thích cả cũ và mới]
    C --> D[Backfill dữ liệu theo từng lô]
    D --> E[Chuyển đọc/ghi sang cấu trúc mới]
    E --> F[Quan sát và giữ cửa sổ rollback]
    F --> G[Contract: xóa cấu trúc cũ trong release sau]
```

Các giai đoạn:

1. **Expand:** thêm cột, bảng, index hoặc cấu trúc mới mà không phá code đang chạy.
2. **Deploy compatibility code:** phát hành ứng dụng có thể làm việc với cả cấu trúc cũ và mới.
3. **Backfill:** chuyển dữ liệu cũ sang cấu trúc mới theo từng batch có thể tiếp tục sau gián đoạn.
4. **Switch:** chuyển luồng đọc/ghi chính sang cấu trúc mới và xác minh dữ liệu.
5. **Contract:** sau khi mọi ứng dụng cũ đã được loại bỏ và hết thời gian cần rollback, xóa cấu trúc cũ trong một migration riêng.

Không gộp expand và contract vào cùng một release nếu các instance cũ có thể còn chạy hoặc nếu cần khả năng quay lui ứng dụng. Giữ cấu trúc cũ trong một khoảng thời gian giúp rollback ứng dụng an toàn hơn.

## 3. Ví dụ đổi tên cột bằng expand-contract

Giả sử bảng `customers` hiện có cột `email_address`. Nhóm muốn đổi tên thành `contact_email`. Cách đổi tên trực tiếp có thể làm ứng dụng cũ lỗi vì code cũ vẫn truy vấn `email_address`.

Một quy trình an toàn gồm các release riêng:

| Giai đoạn | Schema | Ứng dụng |
| --- | --- | --- |
| Ban đầu | Chỉ có `email_address` | Bản cũ đọc/ghi `email_address` |
| Expand | Có cả `email_address` và `contact_email` | Bản cũ vẫn chạy bình thường |
| Compatibility release | Có cả hai cột | Code mới ghi đồng bộ và đọc theo fallback có kiểm soát |
| Backfill | Có cả hai cột, dữ liệu được sao chép dần | Job chuyển dữ liệu cũ sang `contact_email` |
| Switch | Có cả hai cột | Code mới đọc/ghi `contact_email` |
| Contract release | Chỉ còn `contact_email` | Code đã loại bỏ mọi tham chiếu `email_address` |

### Bước expand

Tạo migration chỉ thêm cột mới, cho phép `NULL` trong giai đoạn chuyển tiếp:

```sql
ALTER TABLE customers
ADD COLUMN contact_email VARCHAR(320);
```

Đây là ví dụ SQL cho PostgreSQL. Với bảng lớn, hãy kiểm tra cách database khóa bảng và thời gian thực hiện DDL trên phiên bản đang dùng. Một lệnh `ALTER TABLE` có thể cần lock; hãy thử trên bản sao dữ liệu đại diện và đặt `lock_timeout`/`statement_timeout` phù hợp với chính sách vận hành.

### Bước compatibility release

Code mới có thể đọc cột mới nếu đã có giá trị, nếu chưa thì fallback sang cột cũ. Trong thời gian chuyển tiếp, ứng dụng có thể ghi cả hai cột để dữ liệu mới không bị thiếu ở một phía.

Ví dụ minh họa câu truy vấn đọc:

```sql
SELECT COALESCE(contact_email, email_address) AS email
FROM customers
WHERE id = :customer_id;
```

Ví dụ ghi đồng bộ:

```sql
UPDATE customers
SET email_address = :email,
    contact_email = :email
WHERE id = :customer_id;
```

Dual-write cần được thiết kế cẩn thận. Hai lần ghi phải nằm trong cùng transaction khi cùng database; nếu một phía là hệ thống khác, cần cơ chế đồng bộ đáng tin cậy như transactional outbox hoặc hàng đợi có retry và đối soát. Không để hai cột có thể nhận giá trị khác nhau mà không có quy tắc xử lý xung đột.

Trong rolling deployment, instance cũ vẫn có thể ghi riêng `email_address`; dual-write chỉ được thêm vào code mới không tự đồng bộ các lần ghi từ instance cũ. Trước khi backfill và chuyển luồng đọc, cần bảo đảm mọi writer cũ (kể cả worker và job định kỳ) đã được nâng cấp/dừng, hoặc dùng cơ chế đồng bộ tạm thời như database trigger để phản chiếu thay đổi từ cột cũ sang cột mới. Nếu dùng trigger, phải xác định một chiều đồng bộ có thẩm quyền và kiểm tra tránh ghi đệ quy hoặc ghi đè dữ liệu mới hơn.

### Bước backfill

Các bản ghi cũ vẫn chỉ có `email_address`. Chạy job backfill theo batch để sao chép dữ liệu sang cột mới:

```sql
UPDATE customers
SET contact_email = email_address
WHERE id > :lower_id
  AND id <= :upper_id
  AND contact_email IS NULL;
```

Job lặp qua từng khoảng ID, commit từng batch và ghi nhận checkpoint. Điều kiện `contact_email IS NULL` giúp câu lệnh có thể chạy lại mà không ghi đè giá trị đã được cập nhật bởi ứng dụng mới. Đây là ví dụ cần điều chỉnh theo kiểu khóa, phân bố dữ liệu và quy tắc nghiệp vụ thực tế.

Chỉ chạy backfill theo cách này sau khi đã kiểm soát các writer cũ. Nếu instance cũ tiếp tục cập nhật `email_address` sau khi một batch đã chuyển bản ghi, `contact_email` có thể trở nên lỗi thời dù không còn `NULL`. Hãy dùng trigger/CDC để đồng bộ trong giai đoạn đó hoặc đợi đến khi mọi writer cũ đã được drain rồi mới backfill và đối soát.

Sau backfill, đối soát số lượng bản ghi, giá trị thiếu và các trường hợp dữ liệu bất thường trước khi chuyển toàn bộ luồng đọc sang cột mới.

### Bước switch và contract

Khi dữ liệu đã được chuyển đổi và kiểm chứng, phát hành code chỉ đọc/ghi `contact_email`. Giữ `email_address` trong ít nhất một cửa sổ phát hành để có thể rollback về code cũ nếu cần. Sau khi xác nhận không còn code, worker, job hoặc báo cáo nào tham chiếu cột cũ, xóa nó bằng một migration ở release sau:

```sql
ALTER TABLE customers
DROP COLUMN email_address;
```

Lệnh drop là thay đổi phá hủy. Không chạy bước contract trong cùng đợt rollout với code đầu tiên chuyển sang cột mới nếu vẫn cần rollback về phiên bản đọc cột cũ.

## 4. Phân loại thay đổi database theo mức độ rủi ro

| Thay đổi | Rủi ro tương thích | Cách triển khai thường an toàn hơn |
| --- | --- | --- |
| Thêm cột nullable | Thường thấp, nếu không thay đổi truy vấn cũ | Expand trước, sau đó deploy code sử dụng cột |
| Thêm bảng mới | Thường thấp nếu không ảnh hưởng bảng cũ | Tạo bảng trước, deploy code sau |
| Thêm index | Có thể gây lock hoặc tăng tải khi tạo | Dùng cơ chế online/concurrent phù hợp database và phiên bản |
| Thêm cột `NOT NULL` | Có thể thất bại với dữ liệu cũ hoặc yêu cầu scan/lock | Thêm nullable, backfill, xác minh, sau đó thêm constraint |
| Đổi tên cột | Cao vì code cũ và mới dùng tên khác nhau | Expand cột mới, dual-write/backfill, switch, contract |
| Xóa cột/bảng | Cao và có thể mất dữ liệu | Chỉ contract sau khi không còn consumer cũ và đã có phương án phục hồi |
| Đổi kiểu dữ liệu | Phụ thuộc khả năng cast, kích thước và semantics | Tạo cột mới, chuyển đổi theo batch, xác minh rồi chuyển consumer |
| Đổi ý nghĩa dữ liệu | Cao dù schema không đổi | Version hóa logic, chuyển đổi dữ liệu có kiểm soát và đối soát nghiệp vụ |

Thêm cột hoặc bảng thường ít rủi ro hơn xóa/đổi tên, nhưng vẫn cần kiểm tra lock, dung lượng, replication lag và tác động tới query. Một migration chỉ có vài dòng SQL vẫn có thể gây gián đoạn nếu phải rewrite bảng lớn hoặc giữ lock lâu.

## 5. Quản lý migration có phiên bản

Migration nên được lưu trong repository và đi cùng lịch sử thay đổi ứng dụng. Các công cụ phổ biến gồm Flyway và Liquibase; framework hoặc ORM cũng có thể cung cấp hệ thống migration riêng.

Ví dụ cấu trúc migration của Flyway:

```text
src/main/resources/db/migration/
  V20261201_01__add_contact_email.sql
  V20261201_02__backfill_contact_email.sql
  V20261201_03__add_contact_email_index.sql
```

Ví dụ file migration đầu tiên:

```sql
-- V20261201_01__add_contact_email.sql
ALTER TABLE customers
ADD COLUMN contact_email VARCHAR(320);
```

Migration có version và tên mô tả, được công cụ ghi nhận đã chạy trong bảng lịch sử schema. Khi pipeline chạy lại, công cụ có thể xác định migration nào đã được áp dụng. Không sửa nội dung migration đã chạy trên môi trường dùng chung; hãy tạo migration mới để sửa hoặc bổ sung.

Liquibase sử dụng changeset với ID và author; nguyên tắc tương tự là theo dõi thay đổi đã áp dụng và tránh sửa changeset đã chạy. Cách transaction, lock và rollback cụ thể phụ thuộc công cụ, database và loại câu lệnh.

### Migration phải có thể tiếp tục an toàn

Với backfill hoặc data migration lớn, thiết kế để chạy lại không làm hỏng dữ liệu:

- Dùng điều kiện cập nhật để bỏ qua bản ghi đã chuyển đổi.
- Xử lý theo batch và commit từng phần.
- Ghi checkpoint hoặc xác định lại tiến độ từ dữ liệu đã xử lý.
- Có thể chạy lại sau khi job bị timeout hoặc Runner mất kết nối.
- Đối soát số lượng và giá trị sau khi hoàn tất.
- Không xóa dữ liệu nguồn cho đến khi đã xác nhận consumer mới hoạt động ổn định và cửa sổ rollback kết thúc.

Không phải mọi migration đều idempotent theo mặc định. Ví dụ `ALTER TABLE ADD COLUMN` chạy lần hai có thể lỗi nếu cột đã tồn tại. Hãy dùng cơ chế versioning của công cụ để ngăn migration đã áp dụng chạy lại; với script backfill, thiết kế câu lệnh và checkpoint để có thể tiếp tục có chủ đích.

## 6. Backfill dữ liệu lớn mà không làm quá tải database

Không nên chuyển hàng triệu bản ghi trong một transaction dài nếu việc đó tạo lock lâu, tăng WAL/transaction log, làm replication lag hoặc ảnh hưởng truy vấn của ứng dụng.

Một quy trình backfill an toàn thường gồm:

1. Ước lượng số lượng bản ghi, kích thước dữ liệu và tốc độ xử lý phù hợp.
2. Chọn khóa phân trang ổn định, thường là khóa chính tăng dần hoặc một cursor phù hợp.
3. Chia dữ liệu thành batch nhỏ và commit từng batch.
4. Giới hạn tốc độ, theo dõi CPU, I/O, lock và replication lag.
5. Ghi checkpoint để job có thể tiếp tục từ vị trí gần nhất.
6. Xử lý bản ghi mới được tạo trong lúc backfill bằng dual-write, trigger có kiểm soát hoặc một lượt đối soát bổ sung.
7. Xác minh dữ liệu sau khi hoàn tất.

Kích thước batch cần được đo trong môi trường gần production. Batch quá lớn có thể giữ lock và tạo tải đột biến; batch quá nhỏ làm tăng overhead và kéo dài thời gian. Có thể điều chỉnh batch size hoặc sleep ngắn giữa các batch theo mức tải database.

### Đối soát sau backfill

Không chỉ kiểm tra job đã exit code `0`. Hãy kiểm tra dữ liệu:

```sql
SELECT COUNT(*) AS missing_contact_email
FROM customers
WHERE email_address IS NOT NULL
  AND contact_email IS NULL;
```

Có thể đối chiếu số bản ghi hoặc hash theo lô, đồng thời kiểm tra quy tắc chuẩn hóa như lowercase, trim hoặc xác thực định dạng. Nếu hai cột có thể thay đổi đồng thời, đối soát phải tính đến các update mới phát sinh trong khi backfill.

## 7. Trình tự migration và deploy trong một release

Với thay đổi tương thích, một pipeline thường tổ chức theo trình tự:

1. Validate migration và chạy test trên database tạm.
2. Sao lưu hoặc xác nhận điểm phục hồi theo mức độ rủi ro.
3. Chạy migration expand.
4. Deploy phiên bản ứng dụng có khả năng tương thích với schema cũ và mới.
5. Theo dõi lỗi ứng dụng, query, dữ liệu và hiệu năng.
6. Chạy backfill theo batch nếu cần.
7. Chuyển traffic/feature flag sang luồng mới.
8. Giữ schema cũ trong cửa sổ rollback.
9. Chạy migration contract ở một release sau khi đã xác nhận không còn consumer cũ.

Với rolling deployment, schema phải hỗ trợ cả old app và new app trong thời gian hai phiên bản cùng tồn tại. Nếu migration chỉ tương thích với code mới, hãy đảm bảo mọi instance cũ đã dừng trước khi thực hiện thay đổi phá hủy; tuy nhiên, cách này thường làm giảm khả năng rollback và có thể cần downtime.

## 8. Ví dụ GitLab CI/CD chạy migration trước khi deploy

Ví dụ dưới đây giả định project có script `./scripts/db-migrate.sh` dùng Flyway hoặc công cụ đã được cấu hình để áp dụng migration đã version hóa. Job migration chỉ chạy trên nhánh mặc định; credential database được lưu trong CI/CD variables được bảo vệ.

```yaml
stages:
  - verify
  - migrate
  - deploy

validate_migrations:
  stage: verify
  image: eclipse-temurin:21-jdk
  script:
    - ./mvnw --batch-mode test
    - ./scripts/validate-migrations.sh

migrate_production:
  stage: migrate
  image: eclipse-temurin:21-jdk
  resource_group: production-database-migrations
  interruptible: false
  script:
    - ./scripts/db-migrate.sh
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
  environment:
    name: production-database

deploy_production:
  stage: deploy
  image: alpine:3.20
  resource_group: production
  script:
    - ./scripts/deploy-production.sh "$CI_COMMIT_SHA"
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
```

Luồng trên bảo đảm stage migration hoàn tất trước stage deploy theo thứ tự stage. `resource_group` tuần tự hóa các migration job trong cùng project để tránh hai pipeline của project cùng chạy migration đồng thời. `interruptible: false` giúp tránh hủy job migration giữa chừng khi có pipeline mới hơn; công cụ migration vẫn cần xử lý lock và transaction đúng cách.

Nên chạy migration trong một job điều phối riêng của pipeline thay vì để mọi replica ứng dụng tự chạy DDL khi khởi động. Nếu nhiều instance cùng khởi động và cùng áp dụng migration, chúng có thể tranh chấp lock, làm chậm readiness hoặc yêu cầu quyền database quá rộng cho runtime account. Nếu kiến trúc bắt buộc migration khi khởi động, phải dùng migration lock đáng tin cậy và bảo đảm chỉ một tiến trình thực thi thay đổi tại một thời điểm.

Trong production, có thể yêu cầu phê duyệt bằng protected environment hoặc manual job tùy chính sách phát hành. Cần bảo đảm biến chứa credential database chỉ được cấp cho ref/environment được bảo vệ và pipeline từ fork hoặc nhánh không tin cậy không thể chạy migration production.

Lưu ý: `resource_group` chỉ điều phối các job thuộc phạm vi project GitLab đó. Nếu nhiều project hoặc hệ thống khác cũng có thể chạy migration trên cùng database, cần thêm khóa ở database hoặc một cơ chế điều phối tập trung, chẳng hạn advisory lock hoặc lock table của công cụ migration.

## 9. Kiểm soát khóa và thời gian chạy migration

Migration DDL có thể cần lock trên bảng hoặc metadata. Tác động phụ thuộc database engine, phiên bản, kích thước bảng và loại câu lệnh.

- Đặt lock timeout và statement timeout để migration không chờ vô hạn hoặc giữ lock quá lâu.
- Ưu tiên cách tạo index online/concurrent khi database hỗ trợ.
- Chạy thử migration trên bản sao có kích thước và tải gần production.
- Theo dõi active transaction, lock wait, replication lag và dung lượng log.
- Tránh chạy migration nặng cùng lúc với batch job hoặc giờ cao điểm nếu có thể.
- Tách DDL và backfill dữ liệu lớn thành các bước riêng.

Không giả định mọi DDL đều rollback được bằng transaction. PostgreSQL hỗ trợ transaction cho nhiều loại DDL nhưng có ngoại lệ, ví dụ `CREATE INDEX CONCURRENTLY` không chạy trong transaction block. Một số DDL trên MySQL có thể gây implicit commit hoặc có hành vi atomic khác nhau theo phiên bản. Kiểm tra tài liệu của database và công cụ migration trước khi dựa vào rollback transaction.

## 10. Rollback ứng dụng và rollback database là hai việc khác nhau

Khi release mới gặp lỗi, nhóm có thể muốn quay lại binary ứng dụng trước đó. Điều này không đồng nghĩa phải đảo ngược migration database.

| Hành động | Mục tiêu | Điều kiện an toàn |
| --- | --- | --- |
| Rollback ứng dụng | Chạy lại binary/configuration phiên bản trước | Schema hiện tại vẫn tương thích với phiên bản ứng dụng cũ |
| Rollback migration | Đảo ngược thay đổi schema/data | Có migration ngược được kiểm thử và không làm mất dữ liệu mới cần giữ |
| Roll-forward | Phát hành migration/code mới để sửa trạng thái hiện tại | Xác định được trạng thái dữ liệu và cách sửa an toàn |
| Restore backup/PITR | Khôi phục database về điểm trước sự cố | Có backup hợp lệ, log cần thiết và quy trình restore đã được diễn tập |

Với expand-contract, rollback ứng dụng thường chỉ cần chạy lại code cũ trong khi schema mở rộng vẫn còn. Đây là lý do nên trì hoãn contract. Nếu đã xóa cột cũ hoặc chuyển đổi dữ liệu theo cách không thể đảo ngược, rollback ứng dụng có thể không còn khả thi.

Trong nhiều hệ thống production, **roll-forward** an toàn hơn việc cố chạy migration ngược tự động. Nếu dữ liệu đã được ghi theo schema mới, migration down có thể làm mất thông tin hoặc không thể tái tạo dữ liệu cũ. Hãy quyết định chiến lược phục hồi trước khi chạy migration có tính phá hủy.

## 11. Sao lưu và kế hoạch phục hồi

Trước thay đổi database rủi ro cao, cần xác nhận:

- Backup gần nhất hoàn tất và có thể truy cập.
- Chính sách point-in-time recovery (PITR) đang hoạt động nếu hệ thống hỗ trợ.
- Thời gian phục hồi (RTO) và điểm mất dữ liệu chấp nhận được (RPO) phù hợp.
- Có đủ dung lượng và quyền để restore vào môi trường phục hồi.
- Quy trình restore đã được thử nghiệm, không chỉ kiểm tra rằng file backup tồn tại.
- Có kế hoạch dừng ghi hoặc xử lý dữ liệu phát sinh sau thời điểm backup nếu phải phục hồi.

Backup không thay thế migration tương thích. Nó là một lớp phục hồi khi thay đổi gây mất dữ liệu hoặc database không thể sửa bằng roll-forward. Restore production có thể làm mất giao dịch phát sinh sau thời điểm phục hồi, vì vậy cần đánh giá tác động nghiệp vụ và phối hợp với người chịu trách nhiệm dữ liệu.

## 12. Kiểm thử migration trước production

Migration cần được kiểm tra trên dữ liệu đại diện, không chỉ kiểm tra cú pháp SQL. Một chiến lược kiểm thử có thể gồm:

1. Chạy migration từ schema cũ trên database rỗng và database có dữ liệu.
2. Kiểm tra tương thích khi phiên bản ứng dụng cũ truy cập schema sau expand.
3. Kiểm tra phiên bản mới trước và sau backfill.
4. Thử chạy lại hoặc tiếp tục backfill sau khi dừng giữa chừng.
5. Kiểm tra constraint, index, query plan và thời gian lock.
6. Kiểm tra rollback ứng dụng trong khi schema mở rộng vẫn còn.
7. Thử quy trình phục hồi database trên bản sao nếu thay đổi có rủi ro mất dữ liệu.

Nên kiểm thử cả dữ liệu biên: giá trị null, bản ghi trùng, chuỗi quá dài, dữ liệu sai định dạng, khóa ngoại và bản ghi được cập nhật đồng thời. Migration có thể thành công trên dữ liệu test nhỏ nhưng thất bại hoặc gây downtime khi gặp dữ liệu production lớn.

## 13. Lỗi thường gặp và cách khắc phục

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| App cũ lỗi sau khi migration | Migration đổi tên/xóa cột hoặc thay constraint quá sớm | Dùng expand-contract và giữ schema cũ trong thời gian chuyển tiếp |
| Deploy mới lỗi vì dữ liệu mới còn null | Code giả định backfill đã hoàn tất | Dùng fallback, kiểm tra trạng thái dữ liệu và chỉ switch sau khi đối soát |
| Backfill làm database chậm | Batch quá lớn hoặc transaction kéo dài | Giảm batch size, throttle, theo dõi lock và replication lag |
| Backfill chạy lại tạo dữ liệu sai | Script không idempotent hoặc không có checkpoint | Dùng điều kiện cập nhật, batch checkpoint và đối soát |
| Hai pipeline cùng chạy migration | Không có điều phối hoặc lock chung | Dùng `resource_group` trong project và lock ở database/công cụ migration |
| Migration bị timeout khi tạo index | DDL cần lock hoặc index build kéo dài | Dùng phương án online/concurrent phù hợp và thử trên dữ liệu đại diện |
| Rollback app không chạy được | Contract đã xóa cấu trúc mà code cũ cần | Giữ cấu trúc cũ qua rollback window; ưu tiên roll-forward khi không thể quay lại |
| Migration ngược làm mất dữ liệu | Down migration giả định có thể tái tạo trạng thái cũ | Không tự động đảo ngược data migration; dùng backup/PITR hoặc roll-forward đã kiểm thử |
| Job migration bị hủy giữa chừng | Job interruptible hoặc công cụ không xử lý trạng thái dở dang | Dùng `interruptible: false`, transaction/lock phù hợp và quy trình resume |

## 14. Tình huống tự kiểm tra

**Tình huống 1:** Nhóm muốn đổi `email_address` thành `contact_email`, trong khi phiên bản cũ vẫn đang chạy. Vì sao không nên chỉ chạy `ALTER TABLE ... RENAME COLUMN`?

**Trả lời:** Code cũ vẫn truy vấn `email_address`; đổi tên trực tiếp làm code cũ lỗi trong rolling deployment và khiến rollback ứng dụng khó thực hiện. Nên thêm cột mới, phát hành code tương thích, backfill, chuyển luồng đọc/ghi rồi xóa cột cũ ở release sau.

**Tình huống 2:** Backfill hàng triệu bản ghi trong một transaction duy nhất làm tăng lock và replication lag. Cách cải thiện là gì?

**Trả lời:** Chia dữ liệu thành batch theo khóa ổn định, commit từng batch, ghi checkpoint, giới hạn tốc độ và theo dõi tải database. Job cần có khả năng tiếp tục sau gián đoạn.

**Tình huống 3:** Sau khi deploy code mới, production gặp lỗi và nhóm muốn rollback binary. Điều kiện quan trọng đối với schema là gì?

**Trả lời:** Schema hiện tại phải còn tương thích với binary cũ. Đây là lý do giữ cột/bảng cũ trong rollback window và chỉ contract sau khi không còn consumer cũ.

**Tình huống 4:** Hai project GitLab có thể chạy migration trên cùng một database. Chỉ dùng `resource_group` ở mỗi project đã đủ chưa?

**Trả lời:** Chưa. `resource_group` điều phối job trong phạm vi project; mỗi project có thể có resource group riêng. Cần lock ở database hoặc công cụ migration để tuần tự hóa trên cùng database.

**Tình huống 5:** Một migration đã chuyển dữ liệu sang định dạng mới và không thể tái tạo chính xác định dạng cũ. Nên ưu tiên cách phục hồi nào khi release gặp lỗi?

**Trả lời:** Không tự động chạy migration ngược nếu có nguy cơ mất dữ liệu. Đánh giá khả năng roll-forward bằng migration sửa lỗi; nếu cần phục hồi dữ liệu, dùng backup/PITR đã kiểm thử và xem xét dữ liệu phát sinh sau thời điểm phục hồi.

## Kết luận

Thay đổi database an toàn cần giữ tương thích giữa schema và mọi phiên bản ứng dụng có thể cùng chạy hoặc cần rollback. Expand-contract giúp thêm cấu trúc mới, phát hành code tương thích, backfill theo batch, chuyển luồng đọc/ghi và chỉ xóa cấu trúc cũ ở release sau. Quản lý migration có version, khóa thực thi, kiểm thử trên dữ liệu đại diện và kế hoạch backup/restore giúp giảm rủi ro. Khi ứng dụng gặp sự cố, rollback binary chỉ an toàn nếu schema vẫn tương thích; với data migration không thể đảo ngược, roll-forward hoặc phục hồi có kiểm soát thường phù hợp hơn.
