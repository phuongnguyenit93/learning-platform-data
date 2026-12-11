# Giữ tương thích giữa database kiểm thử và database mục tiêu

Database kiểm thử cần phản ánh những đặc tính có ảnh hưởng tới hành vi của database mục tiêu. Nếu ứng dụng chạy trên PostgreSQL ở môi trường triển khai nhưng test chỉ dùng một database khác với SQL dialect, kiểu dữ liệu, collation hoặc transaction semantics khác biệt, nhiều lỗi có thể không xuất hiện trong CI mà chỉ lộ ra khi triển khai.

Giữ tương thích không có nghĩa phải sao chép nguyên trạng database production. Mục tiêu là tạo một môi trường kiểm thử có cùng những đặc tính kỹ thuật và hợp đồng dữ liệu cần thiết để xác minh ứng dụng, đồng thời cô lập dữ liệu, giới hạn quyền và kiểm soát chi phí. Các khác biệt được chấp nhận cần được ghi rõ để người đọc hiểu test đã xác minh điều gì và chưa xác minh điều gì.

Bài viết trình bày cách xác định mức tương thích cần thiết, đồng bộ engine và schema, kiểm tra SQL và transaction behavior, chuẩn bị dữ liệu đại diện, kiểm soát cấu hình kết nối, quyền truy cập và hiệu năng, rồi xác minh khả năng chuyển đổi từ database kiểm thử sang database mục tiêu.

## 1. Tương thích database trong kiểm thử là gì?

Database kiểm thử là database được dùng để chạy test trong local, CI hoặc môi trường QA. Database mục tiêu là database mà ứng dụng sẽ sử dụng trong môi trường cần xác minh, chẳng hạn staging hoặc production.

Hai database tương thích khi các đặc tính có ảnh hưởng đến hành vi mà ứng dụng dựa vào được giữ nhất quán trong phạm vi test cần xác minh. Các đặc tính đó có thể gồm:

- Database engine, phiên bản và edition.
- SQL dialect, kiểu dữ liệu và hàm được hỗ trợ.
- Schema, migration revision, constraint, index, trigger và stored procedure.
- Encoding, collation, timezone và quy tắc so sánh dữ liệu.
- Transaction isolation, locking, constraint timing và sequence behavior.
- Extension, plugin, driver và protocol.
- Role, permission và cách xác thực.
- Connection pool, timeout và các tham số vận hành.
- Quy mô, phân bố và quan hệ của dữ liệu.
- Replication, read/write routing và các đặc tính phân tán nếu ứng dụng sử dụng.

Không phải test nào cũng cần tái tạo tất cả đặc tính trên. Unit test có thể dùng fake repository hoặc database in-memory để kiểm tra logic cục bộ. Integration test cần kiểm tra SQL, migration và transaction nên thường cần database cùng engine hoặc một cấu hình tương thích đã được chứng minh.

### 1.1. Phân biệt tương thích kỹ thuật và tương đương production

- **Tương thích kỹ thuật:** database kiểm thử hỗ trợ các câu lệnh, kiểu dữ liệu, constraint và hành vi mà ứng dụng cần.
- **Tương đương cấu hình:** các tham số quan trọng như collation, timezone, isolation level, extension và role được đặt phù hợp với database mục tiêu.
- **Tương đương dữ liệu:** dữ liệu kiểm thử có hình dạng, quan hệ và phân bố đủ đại diện cho trường hợp cần xác minh.
- **Tương đương vận hành:** môi trường kiểm thử có những đặc tính liên quan như connection pool, replication hoặc giới hạn tài nguyên.
- **Tương đương hiệu năng:** tải và dữ liệu đủ đại diện để kết quả đo có ý nghĩa so sánh.

Một database có cùng engine nhưng dữ liệu chỉ gồm vài chục bản ghi vẫn có thể tương thích về SQL mà không đại diện cho hiệu năng của database mục tiêu. Cần nêu rõ cấp độ tương thích đang được kiểm tra.

### 1.2. Chọn mức tương thích theo mục tiêu test

| Loại test | Mức tương thích thường cần |
|---|---|
| Unit test logic thuần | Có thể dùng object/fake; không cần database thật nếu không kiểm tra persistence. |
| Repository integration test | Cùng engine và các đặc tính SQL/schema liên quan. |
| Migration test | Cùng engine major version, extension và trạng thái schema trước migration. |
| Transaction/concurrency test | Cùng engine và isolation/locking behavior liên quan. |
| Contract/API integration test | Schema, constraint và dữ liệu đại diện; engine tương thích. |
| Performance/load test | Cấu hình, dữ liệu và tài nguyên gần với mục tiêu đo. |
| Release verification | Tổ hợp phiên bản và cấu hình nằm trong compatibility matrix đã được phê duyệt. |

Không dùng kết quả của một loại test để khẳng định những loại khác đã được xác minh. Ví dụ, repository test chạy trên database tương thích không tự chứng minh hiệu năng production đạt yêu cầu.

## 2. Xác định database mục tiêu và hợp đồng cần giữ

Trước khi dựng database kiểm thử, cần biết database mục tiêu thực tế đang dùng gì. Không suy ra engine hoặc version từ tên dịch vụ hay từ cấu hình local cũ.

### 2.1. Thu thập thông tin từ nguồn có thẩm quyền

Nguồn thông tin có thể gồm:

- Infrastructure-as-code và cấu hình triển khai đã được phê duyệt.
- Database service configuration hoặc image reference.
- Migration tool và migration history.
- Tài liệu kiến trúc và compatibility policy.
- Cấu hình driver, connection pool và datasource của ứng dụng.
- Báo cáo inventory hoặc manifest của môi trường triển khai.
- Kết quả truy vấn metadata được phép từ database mục tiêu.

Với database được quản lý bởi cloud provider, engine version có thể khác phiên bản image tự triển khai. Ghi cả product/engine version và các tính năng hoặc extension mà provider hỗ trợ.

Không truy vấn production hoặc thay đổi cấu hình production chỉ để chuẩn bị test. Dùng nguồn cấu hình đã được quản lý hoặc quyền đọc phù hợp.

### 2.2. Lập database compatibility manifest

Một manifest giúp xác định tổ hợp đang được kiểm thử:

~~~yaml
database_compatibility:
  target:
    engine: postgresql
    engine_version: "16.4"
    edition: "community"
    platform: "linux/amd64"

  test:
    engine: postgresql
    engine_version: "16.4"
    image_digest: "sha256:<verified-digest>"

  schema:
    migration_revision: "<migration-revision>"
    schema_revision: "schema-v13"
    extensions:
      - name: "pgcrypto"
        version: "<extension-version>"

  behavior:
    encoding: "UTF8"
    collation: "<target-collation>"
    timezone: "UTC"
    isolation_level: "READ COMMITTED"

  driver:
    name: "PostgreSQL JDBC"
    version: "<pinned-driver-version>"
~~~

Các giá trị trong dấu ngoặc nhọn là placeholder. Manifest thật cần lấy thông tin đã xác minh từ môi trường mục tiêu và cấu hình test.

### 2.3. Ghi cả khác biệt có chủ đích

Nếu database test dùng một cấu hình nhẹ hơn, ví dụ ít RAM hơn hoặc không bật replication, ghi khác biệt và phạm vi ảnh hưởng. Không để người review hiểu nhầm rằng test đã xác minh replication lag hoặc hiệu năng production khi môi trường không có các đặc tính đó.

## 3. Đồng bộ database engine và phiên bản

Engine quyết định cách database phân tích SQL, thực thi transaction, xử lý kiểu dữ liệu và quản lý index. Khác engine có thể dẫn đến khác biệt ngay cả khi schema nhìn giống nhau.

### 3.1. Ưu tiên cùng engine

Nếu ứng dụng triển khai trên PostgreSQL, integration test cho repository và migration nên chạy trên PostgreSQL tương thích. Nếu ứng dụng triển khai trên SQL Server, kiểm thử các đặc tính phụ thuộc SQL Server trên PostgreSQL hoặc SQLite sẽ không xác minh được cùng hành vi.

Một engine khác vẫn có thể hữu ích cho unit test hoặc kiểm tra logic trừu tượng. Nhưng không dùng nó làm bằng chứng duy nhất cho tính tương thích của SQL hoặc transaction trên engine mục tiêu.

### 3.2. Pin phiên bản cụ thể

Không dùng tag trôi nổi như latest cho database test. Chọn phiên bản đã được kiểm chứng và ghi image digest hoặc phiên bản dịch vụ thực tế.

~~~yaml
services:
  database:
    image: postgres:16.4@sha256:REPLACE_WITH_VERIFIED_DIGEST
    environment:
      POSTGRES_DB: app_test
      POSTGRES_USER: app_test_user
      POSTGRES_PASSWORD: <injected-test-secret>
~~~

Digest trong ví dụ là placeholder, cần thay bằng giá trị đã xác minh. Secret nên được inject qua cơ chế bảo mật của runner; không lưu password thật trong file cấu hình hoặc repository.

Nếu database mục tiêu dùng phiên bản managed service có patch riêng, ghi phiên bản engine và các giới hạn tương thích mà nhà cung cấp công bố. Cùng major version chưa chắc đồng nghĩa mọi extension hoặc tính năng đều giống nhau.

### 3.3. Kiểm tra upgrade path

Không chỉ kiểm tra ứng dụng với phiên bản database mới nhất. Nếu nâng cấp engine là một phần của vận hành, cần kiểm tra các bước được hỗ trợ:

1. Database hiện tại và schema revision hiện tại.
2. Phiên bản engine đích.
3. Migration hoặc thao tác nâng cấp được yêu cầu.
4. Ứng dụng cũ và mới trong giai đoạn tương thích.
5. Kiểm tra dữ liệu và index sau nâng cấp.
6. Khả năng rollback hoặc phục hồi theo chính sách.

Engine upgrade và schema migration là hai hoạt động khác nhau. Nâng engine không tự áp dụng migration của ứng dụng.

### 3.4. Kiểm tra extension và tính năng riêng của engine

Ứng dụng có thể phụ thuộc extension, plugin, stored procedure, full-text search, JSON operator hoặc kiểu dữ liệu riêng. Ghi tên và phiên bản extension, kiểm tra khả năng cài đặt trong môi trường test và xác minh behavior quan trọng.

Nếu database mục tiêu dùng extension không có trong image test, cần chọn image phù hợp hoặc kiểm tra phần phụ thuộc đó ở môi trường riêng. Không thay thế bằng hàm giả có behavior khác rồi coi như đã xác minh tích hợp.

## 4. Giữ schema và migration đồng bộ

Schema là hợp đồng cấu trúc giữa ứng dụng và database. Một database test có đúng engine nhưng schema cũ vẫn có thể cho kết quả sai.

### 4.1. Dùng migration làm nguồn sự thật

Dùng migration scripts đã được quản lý trong repository hoặc artifact versioned để tạo schema. Tránh chỉnh schema thủ công trong database test rồi quên cập nhật migration.

Lưu:

- Migration tool và version.
- Revision cuối cùng đã áp dụng.
- Checksum của migration nếu công cụ hỗ trợ.
- Schema revision hoặc metadata tương ứng.
- Kết quả migration.
- Engine version và extension liên quan.

### 4.2. Kiểm tra từ trạng thái schema trước đó

Migration test cần khởi tạo database ở một revision cũ được hỗ trợ, nạp dữ liệu cần thiết rồi chạy migration lên revision đích. Chỉ tạo database rỗng từ đầu sẽ không kiểm tra được các lỗi khi chuyển đổi dữ liệu hiện hữu.

Các trường hợp cần cân nhắc:

- Thêm cột nullable rồi backfill.
- Chuyển đổi kiểu dữ liệu.
- Thêm unique constraint khi dữ liệu cũ có thể trùng.
- Tạo index trên bảng lớn.
- Thay đổi foreign key.
- Đổi tên hoặc loại bỏ cột.
- Chuyển dữ liệu giữa bảng.
- Thay đổi default hoặc generated column.

### 4.3. Kiểm tra schema sau migration

Sau migration, xác minh:

- Table, view, column và data type.
- Nullability, default và generated expression.
- Primary key, unique constraint và foreign key.
- Index, partial index và expression index.
- Trigger, function, procedure và sequence.
- Extension và schema ownership.
- Permission và role cần thiết.

Không chỉ dựa vào migration command trả exit code 0. Có thể thêm schema validation hoặc truy vấn metadata để so sánh với kỳ vọng.

### 4.4. Kiểm tra backward compatibility

Trong rollout, ứng dụng phiên bản cũ và mới có thể cùng truy cập schema trong một khoảng thời gian. Với thay đổi không tương thích ngay lập tức, dùng chiến lược expand-and-contract:

- Expand: thêm cấu trúc mới mà ứng dụng cũ vẫn có thể hoạt động.
- Migrate: chuyển dữ liệu và chuyển dần ứng dụng sang cấu trúc mới.
- Contract: loại bỏ cấu trúc cũ sau khi không còn consumer sử dụng.

Integration test cần kiểm tra những tổ hợp ứng dụng/schema mà quá trình triển khai thực sự hỗ trợ.

## 5. SQL dialect, kiểu dữ liệu và hàm

SQL chuẩn có nhiều phần được các engine triển khai khác nhau. Câu lệnh chạy trên database test không đảm bảo sẽ chạy giống trên database mục tiêu nếu hai engine hoặc version khác nhau.

### 5.1. Khác biệt cú pháp và hàm

Các khác biệt thường gặp:

- Cách giới hạn số dòng: LIMIT, TOP hoặc FETCH FIRST.
- Cách upsert: ON CONFLICT, MERGE hoặc cú pháp riêng.
- Hàm ngày giờ và phép toán interval.
- JSON operators và JSON path.
- Cách escape identifier và reserved keyword.
- Cách trả về ID được tạo.
- Cách xử lý pagination và locking clause.
- Cú pháp index và constraint.

Nếu ứng dụng dùng ORM, không có nghĩa SQL dialect không còn quan trọng. ORM có thể sinh SQL khác nhau theo dialect, và native query vẫn phụ thuộc engine.

### 5.2. Khác biệt kiểu dữ liệu

Kiểm tra những kiểu dữ liệu mà ứng dụng sử dụng:

| Nhóm | Câu hỏi cần xác minh |
|---|---|
| Numeric/decimal | Precision, scale và rounding có giống nhau không? |
| Timestamp | Có timezone hay không? Cách lưu và so sánh ra sao? |
| Boolean | Mapping giữa application type và database type có đúng không? |
| UUID | Cách lưu, index và so sánh có tương thích không? |
| JSON/JSONB | Operator, index và serialization có giống không? |
| Binary/LOB | Giới hạn kích thước và cách streaming có phù hợp không? |
| Text | Encoding, length semantics và collation có giống không? |
| Enum | Giá trị mới/cũ và mapping ứng dụng có đồng bộ không? |

Ví dụ, một trường tiền tệ cần precision/scale phù hợp. Nếu test dùng floating point hoặc decimal khác precision với mục tiêu, rounding error có thể bị bỏ sót.

### 5.3. Kiểm tra native query và ORM mapping

Tạo integration test cho những truy vấn quan trọng:

- Join và aggregate.
- Pagination và sorting.
- Upsert hoặc bulk update.
- JSON query.
- Locking và optimistic version.
- Stored procedure hoặc function.
- Truy vấn có index/partition đặc thù.

Kiểm tra kết quả mapping từ database sang object, bao gồm null, decimal, timezone, enum và binary. Không chỉ kiểm tra câu lệnh có thực thi mà còn kiểm tra giá trị đọc lại đúng.

## 6. Encoding, collation và timezone

Các thiết lập này thường gây lỗi khó thấy vì dữ liệu ASCII đơn giản có thể hoạt động giống nhau trên nhiều môi trường, trong khi dữ liệu thực tế có ký tự Unicode, chữ hoa/thường hoặc thời gian qua múi giờ.

### 6.1. Encoding

Xác minh database, schema và client connection dùng encoding được hỗ trợ, thường là UTF-8 trong ứng dụng hiện đại. Test dữ liệu tiếng Việt có dấu, ký tự Unicode ngoài Basic Multilingual Plane và chuỗi có dấu kết hợp nếu ứng dụng cần xử lý chúng.

Kiểm tra cả đường đi ghi và đọc. Dữ liệu có thể bị chuyển đổi hoặc thay thế ký tự tại client driver, database hoặc export/import.

### 6.2. Collation và case sensitivity

Collation ảnh hưởng đến so sánh, sắp xếp và một số phép tìm kiếm chuỗi. Các database có thể khác nhau về:

- Phân biệt chữ hoa/chữ thường.
- So sánh dấu.
- Quy tắc sắp xếp Unicode.
- So sánh khoảng trắng hoặc ký tự đặc biệt.
- Hành vi unique constraint trên text.

Test các trường hợp có dấu, khác hoa/thường và ký tự gần giống nếu nghiệp vụ dựa vào tìm kiếm hoặc uniqueness. Không mặc định mọi database có cùng quy tắc collation.

### 6.3. Timezone và timestamp

Ghi rõ timezone ở server, session và ứng dụng. Phân biệt timestamp biểu diễn thời điểm tuyệt đối với timestamp không mang timezone.

Test các trường hợp:

- Chuyển đổi UTC sang timezone nghiệp vụ.
- Thời điểm ở gần nửa đêm.
- Ngày chuyển tháng/năm.
- Daylight saving time nếu vùng sử dụng có áp dụng.
- So sánh thời điểm có độ chính xác khác nhau.
- Lưu và đọc lại timestamp qua driver.

Ưu tiên truyền thời điểm có timezone rõ ràng hoặc dùng clock cố định trong test. Không để test phụ thuộc vào timezone mặc định của máy runner.

## 7. Transaction, isolation và locking

Một trong những khác biệt nguy hiểm nhất giữa database test và mục tiêu là cách xử lý transaction. Test chạy đơn lẻ có thể Pass nhưng hệ thống có thể gặp lost update, deadlock hoặc dirty/non-repeatable read khi tải đồng thời.

### 7.1. Isolation level

Các isolation level phổ biến gồm:

- READ UNCOMMITTED.
- READ COMMITTED.
- REPEATABLE READ.
- SERIALIZABLE.

Cách engine triển khai và các anomaly được ngăn chặn có thể khác nhau. Một số engine không hỗ trợ mọi mức theo cùng semantics. Ghi isolation level thực tế của transaction và kiểm tra behavior mà ứng dụng dựa vào.

### 7.2. Kiểm tra transaction boundary

Xác minh:

- Nhiều thao tác có nằm trong cùng transaction không?
- Exception có rollback toàn bộ thay đổi không?
- Có thao tác nào tự commit không?
- Nested transaction được xử lý bằng savepoint hay cơ chế khác?
- Transaction timeout được áp dụng ở đâu?
- Dữ liệu có thể được nhìn thấy trước khi commit không?
- Cleanup của test có rollback đúng session không?

Một test dùng transaction rollback sau mỗi case có thể rất nhanh, nhưng không phù hợp với test cần xác minh commit, visibility giữa connection hoặc transaction bất đồng bộ.

### 7.3. Locking và concurrency

Kiểm tra những đường đi có thể tranh chấp:

- Hai request cập nhật cùng một record.
- Hai worker cùng tạo bản ghi có unique key.
- Một transaction đọc rồi cập nhật dữ liệu thay đổi bởi transaction khác.
- Worker giữ lock trong khi job khác cần cùng resource.
- Deadlock giữa nhiều bảng hoặc nhiều thứ tự cập nhật.

Dùng nhiều connection thực sự để kiểm tra concurrency. Một test chạy hai thread nhưng chia sẻ cùng một transaction/session không nhất thiết mô phỏng hai transaction độc lập.

### 7.4. Kiểm tra rollback và cleanup

Nếu test dùng rollback để cô lập dữ liệu, cần chắc chắn mọi thao tác của test nằm trong transaction được quản lý. DDL, sequence, message publish hoặc thao tác qua connection khác có thể không được rollback theo cách test giả định.

Với integration test, có thể cần namespace/database riêng hoặc cleanup theo ID thay vì dựa hoàn toàn vào rollback.

## 8. Constraint, sequence, index và trigger

Các chi tiết schema ảnh hưởng trực tiếp đến tính toàn vẹn dữ liệu và hành vi của ứng dụng.

### 8.1. Constraint

Xác minh database mục tiêu và database test có cùng các constraint liên quan:

- NOT NULL.
- UNIQUE.
- PRIMARY KEY.
- FOREIGN KEY.
- CHECK.
- Exclusion hoặc constraint riêng của engine.

Nếu test database thiếu constraint, dữ liệu sai có thể được chấp nhận trong test nhưng bị từ chối ở mục tiêu. Ngược lại, constraint test chặt hơn mục tiêu có thể tạo false failure.

Kiểm tra cả thời điểm constraint được áp dụng, ví dụ immediate hay deferred nếu engine hỗ trợ.

### 8.2. Sequence và generated identity

Các engine có cách cấp ID khác nhau. Kiểm tra:

- Thời điểm giá trị generated được cấp và có thể đọc trong transaction.
- Sequence có thể bị nhảy sau rollback không.
- Cách reset sequence trong fixture.
- Giá trị generated có được trả về qua driver/ORM không.
- Bulk insert có giữ đúng thứ tự mapping không.

Không giả định ID luôn liên tục. Nhiều database cho phép sequence tăng dù transaction rollback.

### 8.3. Index và query plan

Index có thể khác về loại, operator class, partial condition và expression. Cần xác minh index quan trọng có tồn tại và optimizer có thể sử dụng nó với dữ liệu đại diện.

Query plan phụ thuộc vào statistics, cardinality và dữ liệu. Một database test rỗng có thể chọn plan khác hoàn toàn so với mục tiêu. Không dùng kết quả trên dataset nhỏ để kết luận truy vấn production sẽ có hiệu năng tương đương.

### 8.4. Trigger và stored procedure

Nếu nghiệp vụ phụ thuộc trigger hoặc stored procedure, cần tạo chúng từ migration và test behavior trên cùng engine. Test cần xác minh side effect, thứ tự thực hiện và transaction semantics.

Nếu môi trường test bỏ qua trigger để tăng tốc, phải đánh dấu rõ phạm vi chưa được xác minh và có integration test khác bao phủ hành vi đó.

## 9. Quyền truy cập và authentication

Test bằng tài khoản admin có thể che giấu lỗi permission. Ứng dụng chạy production thường dùng role có quyền giới hạn, do đó test cần xác minh cùng mô hình quyền.

### 9.1. Tạo role theo chức năng

Có thể tách:

- Migration owner: có quyền thay đổi schema.
- Application role: chỉ có quyền cần cho thao tác ứng dụng.
- Read-only role: chỉ đọc các bảng hoặc view được phép.
- Test setup role: tạo fixture trong namespace riêng.
- Cleanup role: xóa resource thuộc test theo chính sách.

Không dùng migration owner để chạy toàn bộ test nghiệp vụ nếu ứng dụng thực tế dùng application role.

### 9.2. Kiểm tra quyền tối thiểu

Test các thao tác:

- Đọc/ghi bảng cần thiết.
- Gọi function/procedure.
- Dùng sequence.
- Tạo temporary table nếu ứng dụng cần.
- Truy cập schema hoặc view.
- Bị từ chối khi truy cập tài nguyên không được cấp quyền.

Quyền trên schema, table, sequence và function có thể độc lập. Chỉ cấp quyền table không có nghĩa ứng dụng tự động có quyền sử dụng sequence.

### 9.3. Authentication và TLS

Đồng bộ cách xác thực quan trọng như password, certificate, IAM token hoặc integrated authentication. Không nhất thiết dùng cùng credential giữa test và production; nên dùng credential riêng nhưng theo cùng loại cơ chế và policy tương đương.

Nếu mục tiêu bắt buộc TLS hoặc certificate validation, integration test nên kiểm tra cấu hình đó. Không tắt TLS validation trong test rồi coi kết quả là tương đương.

## 10. Driver, ORM và connection pool

Database server không phải thành phần duy nhất quyết định behavior. Driver và thư viện truy cập dữ liệu cũng ảnh hưởng tới mapping, timeout, retry và transaction.

### 10.1. Pin driver và ORM version

Ghi phiên bản JDBC/ODBC/native driver và ORM. Một bản driver mới có thể thay đổi type mapping, authentication, TLS hoặc cách xử lý lỗi.

Kiểm tra compatibility giữa:

- Database engine và driver.
- Driver và runtime.
- ORM và dialect.
- Migration tool và database.
- Connection pool và driver.

Không nâng cấp driver đồng thời với engine và ORM nếu cần khoanh vùng thay đổi. Khi có thể, thay từng lớp rồi chạy integration test.

### 10.2. Connection pool

Cấu hình pool ảnh hưởng số connection, timeout và khả năng phục hồi. Ghi:

- Maximum/minimum pool size.
- Connection acquisition timeout.
- Idle timeout và max lifetime.
- Validation query hoặc connection test.
- Leak detection nếu có.
- Chính sách khi database restart hoặc failover.

Test tình huống pool cạn, connection bị đóng và database tạm thời không sẵn sàng nếu đây là rủi ro vận hành. Không để test chia sẻ một connection/session mutable giữa các thread nếu driver không hỗ trợ.

### 10.3. Retry và transaction

Retry một query đọc có thể an toàn trong một số trường hợp; retry transaction ghi có thể tạo tác dụng phụ nếu lần đầu đã commit nhưng response bị mất. Xác định retry policy theo loại lỗi và idempotency của thao tác.

Integration test nên kiểm tra behavior khi connection bị ngắt ở các ranh giới phù hợp, đồng thời xác minh ứng dụng không tạo duplicate record hoặc báo thành công sai.

## 11. Dữ liệu kiểm thử đại diện cho database mục tiêu

Schema tương thích nhưng dữ liệu quá đơn giản vẫn có thể bỏ sót lỗi. Data shape ảnh hưởng đến constraint, query plan, pagination, locking và memory.

### 11.1. Dữ liệu cần đại diện

Xem xét:

- Bản ghi có đủ quan hệ và foreign key.
- Giá trị null và optional fields.
- Chuỗi dài, Unicode và ký tự đặc biệt.
- Giá trị số ở biên precision/scale.
- Ngày giờ ở biên timezone và ngày tháng.
- Bản ghi trùng theo business key.
- Bản ghi active/inactive/archived.
- Phân bố dữ liệu lệch, skew và hot key.
- Bảng nhỏ và bảng lớn.
- Quan hệ một-nhiều có số lượng khác nhau.

### 11.2. Không cần sao chép dữ liệu production nguyên trạng

Dùng dữ liệu tổng hợp hoặc dữ liệu đã được làm sạch theo chính sách. Không đưa thông tin cá nhân, credential hoặc dữ liệu nghiệp vụ nhạy cảm vào môi trường test nếu không có cơ sở và kiểm soát phù hợp.

Khi cần giữ phân bố thực tế, tạo dữ liệu synthetic có thống kê và quan hệ tương tự. Ghi cách sinh, seed, revision và giới hạn của dataset.

### 11.3. Dữ liệu volume và performance

Để kiểm tra query performance, cần dữ liệu đủ lớn và có phân bố gần với mục tiêu. Ghi record count, cardinality, skew, index state và statistics. Dataset chỉ có vài dòng không thể xác minh hiệu năng của truy vấn trên bảng hàng triệu dòng.

Tách functional integration test với performance test. Functional test thường cần dataset nhỏ, ổn định; performance test cần dữ liệu và tài nguyên được thiết kế riêng.

## 12. Replication, read/write routing và failover

Một số ứng dụng đọc/ghi qua nhiều node hoặc dùng replica. Nếu database mục tiêu có kiến trúc này, kiểm thử chỉ trên một instance primary không bao phủ các behavior liên quan.

### 12.1. Read replica và replication lag

Nếu ứng dụng ghi vào primary rồi đọc từ replica, dữ liệu mới có thể chưa xuất hiện ngay do replication lag. Test cần xác minh chính sách read-after-write mà ứng dụng mong đợi.

Không thêm sleep cố định để che replication lag. Dùng polling có deadline hoặc cơ chế đồng bộ phù hợp, đồng thời ghi lại replica state và lag khi test thất bại.

### 12.2. Failover và reconnect

Nếu mục tiêu hỗ trợ failover, cần kiểm tra:

- Client phát hiện connection bị đóng.
- Pool loại bỏ connection lỗi.
- Ứng dụng kết nối tới primary mới.
- Transaction đang chạy được xử lý đúng.
- Retry không nhân đôi thao tác ghi.
- Health/readiness phản ánh trạng thái mới.

Những test này cần môi trường riêng có khả năng mô phỏng failover; không thực hiện thao tác phá hủy trên database dùng chung hoặc production.

### 12.3. Khi test environment không có replication

Ghi rõ giới hạn này trong manifest và báo cáo. Kết quả test đơn node chỉ chứng minh behavior trên cấu hình đó. Cần một bộ kiểm thử riêng cho replication/failover nếu các đặc tính này nằm trong yêu cầu vận hành.

## 13. Dùng container hoặc database service riêng cho integration test

Môi trường database riêng giúp kiểm soát phiên bản và dữ liệu, giảm xung đột giữa các pipeline.

### 13.1. Database ephemeral

Một database ephemeral được tạo cho mỗi test run hoặc worker, sau đó bị hủy. Cách này giúp:

- Khởi đầu từ trạng thái sạch.
- Tránh test ảnh hưởng nhau.
- Pin image và cấu hình.
- Thu thập log và metadata theo run.
- Cleanup tài nguyên theo ownership.

Chi phí khởi động có thể cao hơn database dùng chung. Có thể chia sẻ một container ở cấp suite nhưng vẫn tạo schema/database riêng theo worker nếu isolation được bảo đảm.

### 13.2. Testcontainers và container orchestration

Thư viện như Testcontainers có thể khởi chạy database image cho integration test và cung cấp endpoint động. Cần pin image, chờ readiness, áp dụng migration/seed và ghi image digest cùng cấu hình đã resolve.

Không chỉ kiểm tra container đang running. Hãy kiểm tra database có nhận kết nối, schema đã sẵn sàng và role có quyền phù hợp.

### 13.3. Database dùng chung

Nếu buộc phải dùng database service dùng chung, cần:

- Namespace/schema riêng theo run hoặc worker.
- Role và quyền giới hạn.
- Không reset toàn bộ database giữa các run.
- Seed chỉ đọc hoặc có revision rõ.
- Cleanup theo resource ID/namespace.
- Lock khi thao tác thực sự dùng chung.
- Theo dõi quota, connection và resource leak.

Database dùng chung không nên được xem là một trạng thái sạch mặc định.

## 14. Quy trình xác minh tương thích trước và sau khi chạy test

Một preflight có cấu trúc giúp phát hiện mismatch trước khi test tạo ra nhiều failure khó hiểu.

### 14.1. Preflight trước test

1. Xác nhận engine và version thực tế.
2. Xác nhận image digest hoặc managed service identifier.
3. Kiểm tra extension và feature cần thiết.
4. Xác minh schema/migration revision.
5. Xác minh collation, encoding và timezone.
6. Kiểm tra isolation level và cấu hình session.
7. Xác minh role, permission và TLS.
8. Nạp và kiểm tra seed dataset.
9. Xác nhận endpoint và driver.
10. Lưu manifest cho run.

Nếu preflight không đạt, đánh dấu environment/setup failure và chặn test phụ thuộc. Không ghi nhận hàng loạt assertion failure của sản phẩm khi database chưa đạt điều kiện.

### 14.2. Trong khi test

- Gắn run ID, test ID và namespace vào dữ liệu.
- Ghi connection metadata không chứa secret.
- Theo dõi transaction, lock wait và deadlock khi phù hợp.
- Thu query plan hoặc statement metrics cho test hiệu năng.
- Ghi migration/seed revision và correlation ID.
- Giữ lại log trước khi cleanup nếu test thất bại.

### 14.3. Sau test

- Xác nhận rollback hoặc cleanup đã hoàn tất.
- Kiểm tra không còn transaction hoặc connection bị rò rỉ.
- Ghi cleanup failure và resource còn tồn tại.
- Lưu test report, database manifest và log liên quan.
- Đối chiếu trạng thái dữ liệu sau test nếu test kiểm tra persistence.
- Dọn namespace theo retention và ownership.

## 15. Ma trận kiểm thử tương thích

Một ma trận giúp chọn các tổ hợp cần kiểm tra và nêu rõ coverage.

Ví dụ:

| Kịch bản | Engine/version | Schema | Config | Mục tiêu |
|---|---|---|---|---|
| Repository integration | Engine mục tiêu, version đã pin | Revision hiện tại | Collation/timezone mục tiêu | SQL và mapping |
| Migration upgrade | Engine mục tiêu | Revision trước → hiện tại | Extension mục tiêu | Chuyển đổi schema/data |
| Transaction concurrency | Engine mục tiêu | Revision hiện tại | Isolation mục tiêu | Lock, deadlock, rollback |
| Permission test | Engine mục tiêu | Revision hiện tại | Application role | Least privilege |
| Upgrade compatibility | Version nguồn và đích được hỗ trợ | Các revision liên quan | Driver/ORM đã pin | Tương thích chuyển đổi |
| Performance test | Cấu hình gần mục tiêu | Dataset đại diện | Pool và tài nguyên phù hợp | Latency/throughput |
| Replication test | Topology tương ứng | Revision hiện tại | Read/write routing | Lag và failover |

Không cần chạy mọi tổ hợp trên mỗi pull request. Có thể phân tầng:

- Pull request: unit test và integration test nhanh trên cấu hình chuẩn.
- Nightly: migration, concurrency và các tổ hợp version bổ sung.
- Release: compatibility matrix và kiểm tra cấu hình gần mục tiêu.
- Performance schedule: dataset và tài nguyên được chuẩn bị riêng.

Chính sách chọn test phải phản ánh rủi ro của thay đổi. Ví dụ, sửa migration cần chạy migration test; thay driver cần chạy integration test về type mapping và connection; thay query cần kiểm tra query plan trên dataset đại diện.

## 16. Troubleshooting và checklist vận hành

### 16.1. Triệu chứng và hướng điều tra

| Triệu chứng | Khả năng nguyên nhân | Bằng chứng cần xem |
|---|---|---|
| Test chạy local nhưng lỗi trên mục tiêu | Engine, SQL dialect hoặc version khác. | Engine version, SQL log, driver version. |
| Migration Pass trên test nhưng Fail khi deploy | Schema nguồn hoặc extension khác. | Migration history, schema metadata, extension list. |
| Search/sort cho kết quả khác | Collation, encoding hoặc case sensitivity. | Database collation, charset, sample Unicode. |
| Giá trị ngày giờ lệch | Timezone hoặc timestamp mapping. | Server/session timezone, driver mapping. |
| Transaction test không tái hiện lỗi | Isolation level hoặc connection topology khác. | Transaction settings, connection IDs, lock trace. |
| Duplicate key chỉ xuất hiện ở CI | Sequence, concurrency hoặc dữ liệu dùng chung. | Sequence state, worker namespace, unique constraint. |
| Query chậm trên production | Dataset/statistics/index khác. | Query plan, cardinality, statistics, resource metrics. |
| Permission error sau triển khai | Test dùng role mạnh hơn application role. | Role grants, schema/table/sequence permissions. |
| Đọc ngay sau ghi không thấy dữ liệu | Replica lag hoặc routing. | Read/write endpoint, replication lag, consistency policy. |
| Connection lỗi sau restart | Pool không loại bỏ connection cũ hoặc retry sai. | Pool metrics, driver log, reconnect trace. |

### 16.2. Checklist trước khi chạy

- [ ] Engine và version test tương thích với database mục tiêu.
- [ ] Image digest hoặc managed service version được ghi lại.
- [ ] Extension và feature cần thiết đã có.
- [ ] Schema được tạo từ migration revision đúng.
- [ ] Constraint, index, trigger và sequence quan trọng được xác minh.
- [ ] Encoding, collation và timezone phù hợp.
- [ ] Isolation level và transaction behavior liên quan đã được kiểm tra.
- [ ] Driver, ORM và migration tool version được pin.
- [ ] Role và permission tương đương với quyền ứng dụng cần có.
- [ ] Seed data có revision và đủ đại diện.
- [ ] Endpoint, TLS và connection pool được cấu hình rõ.
- [ ] Database test được cô lập theo run/worker.

### 16.3. Checklist sau khi chạy

- [ ] Test report gắn với database compatibility manifest.
- [ ] Run/test ID và namespace được lưu.
- [ ] Migration/seed/preflight result được giữ lại.
- [ ] Transaction và connection được đóng hoặc rollback.
- [ ] Cleanup chỉ tác động tài nguyên thuộc test.
- [ ] Log và query evidence đã được redaction.
- [ ] Khác biệt so với database mục tiêu được ghi rõ.
- [ ] Test chưa bao phủ replication/performance được đánh dấu đúng phạm vi.
- [ ] Resource tồn dư được theo dõi và cleanup theo retention.

## Kết luận

Giữ tương thích giữa database kiểm thử và database mục tiêu đòi hỏi kiểm soát đồng thời engine/version, schema/migration, SQL dialect, kiểu dữ liệu, collation, timezone, transaction semantics, quyền truy cập, driver và hình dạng dữ liệu. Cùng một engine là điểm khởi đầu quan trọng cho integration test, nhưng chưa đủ nếu cấu hình hoặc dữ liệu khác biệt ở những nơi ứng dụng phụ thuộc.

Một manifest ghi rõ phiên bản, schema, extension, cấu hình và driver giúp mỗi lần chạy có thể truy vết. Preflight, migration test, transaction/concurrency test và dataset đại diện giúp phát hiện mismatch trước khi triển khai. Khi các khác biệt có chủ đích được ghi rõ và có test bổ sung cho những đặc tính chưa được mô phỏng, nhóm có thể đánh giá chính xác mức độ tin cậy của kết quả và giảm lỗi chỉ xuất hiện khi chuyển sang database mục tiêu.
