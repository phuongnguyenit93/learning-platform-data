# Chuẩn bị schema, migration và dữ liệu trước khi chạy test

Kiểm thử có sử dụng database chỉ đáng tin cậy khi cấu trúc bảng, phiên bản schema và dữ liệu ban đầu được chuẩn bị đúng với mục tiêu của lần chạy. Nếu test dùng schema cũ, thiếu index, sai collation hoặc dữ liệu còn sót từ lần chạy trước, kết quả có thể thất bại không ổn định hoặc bỏ sót defect. Vì vậy, chuẩn bị database là một phần của quy trình thực thi test: tạo môi trường có thể tái lập, áp dụng migration theo đúng thứ tự, nạp dữ liệu có kiểm soát, xác minh trạng thái sẵn sàng và lưu thông tin đủ để truy vết.

Quy trình cần trả lời được bốn câu hỏi: **test đang chạy trên schema phiên bản nào, schema được tạo/cập nhật bằng migration nào, dữ liệu nào đã được nạp và trạng thái ban đầu có đúng như test yêu cầu không?** Các câu trả lời phải được ghi nhận theo run ID để có thể tái hiện khi test fail trong local, CI, integration hoặc staging.

## 1. Các thành phần cần chuẩn bị

Một database test environment thường bao gồm nhiều thành phần, không chỉ một database trống.

| Thành phần | Nội dung | Vì sao cần kiểm soát |
| --- | --- | --- |
| Database engine | Loại database, phiên bản, extension và cấu hình | Khác biệt engine/version có thể làm thay đổi SQL, constraint và hành vi transaction |
| Schema | Table, column, type, constraint, index, view, trigger và sequence | Xác định cấu trúc mà ứng dụng và test sử dụng |
| Migration | Các thay đổi schema/dữ liệu theo phiên bản | Bảo đảm database được tạo hoặc nâng cấp đúng thứ tự |
| Seed/reference data | Dữ liệu nền như trạng thái, loại tiền tệ, quyền và cấu hình | Giúp test có các giá trị chuẩn cần thiết |
| Test fixtures | Bản ghi phục vụ từng test hoặc nhóm test | Tạo trạng thái đầu vào có thể tái lập |
| Connection/configuration | URL, schema, user, quyền, pool, timezone và encoding | Tránh kết nối nhầm database hoặc chạy với cấu hình khác dự kiến |
| Lifecycle | Provision, reset, cleanup và retention | Ngăn dữ liệu tồn dư ảnh hưởng lần chạy sau |
| Evidence | Migration version, seed version, run ID và kết quả preflight | Hỗ trợ điều tra và tái lập |

Trước khi chạy test, xác định thành phần nào được dùng chung và thành phần nào phải riêng cho từng run, worker hoặc test. Database engine/container có thể được chia sẻ trong một job, nhưng schema hoặc dữ liệu mutable thường cần được cô lập.

## 2. Chọn cách cấp phát database cho test

Môi trường database có thể được tạo theo nhiều cách. Chọn cách phù hợp với tốc độ, mức cô lập, khả năng tái lập và loại hành vi cần kiểm tra.

| Cách cấp phát | Đặc điểm | Phù hợp khi |
| --- | --- | --- |
| Database riêng cho mỗi test | Tạo và hủy database liên tục | Test cần cô lập cao, số lượng test vừa phải |
| Database riêng cho mỗi test class hoặc suite | Chia sẻ schema, dữ liệu nền; mỗi test có fixture riêng | Giảm thời gian provisioning mà vẫn kiểm soát trạng thái |
| Schema riêng cho mỗi worker | Cùng một database engine nhưng namespace tách biệt | CI chạy song song nhiều worker |
| Container database cho mỗi job | Engine và dữ liệu tồn tại trong vòng đời job | Integration test cần engine thật và phiên bản cố định |
| Database dùng chung có reset | Nhiều lần chạy dùng một môi trường được làm sạch | Môi trường lab hạn chế tài nguyên, có quy trình khóa và reset rõ |

Ưu tiên môi trường tạm thời hoặc namespace riêng khi có thể. Nếu buộc phải dùng database chung, cần có cơ chế phân vùng dữ liệu, khóa quyền reset, namespace theo run ID và quy tắc tránh hai pipeline xóa hoặc sửa dữ liệu của nhau.

Không nên dùng cùng database production cho test. Dữ liệu, quyền và side effect của test có thể ảnh hưởng người dùng thật. Nếu cần kiểm tra production, phải dùng cơ chế xác minh vận hành được phê duyệt, dữ liệu thử có nhận diện và giới hạn tác động riêng.

## 3. Chuẩn hóa phiên bản và cấu hình database engine

Kết quả test phụ thuộc vào engine và cấu hình database. Ví dụ, một truy vấn có thể hoạt động trên phiên bản PostgreSQL mới nhưng không tương thích với phiên bản cũ; so sánh chuỗi có thể khác do collation; xử lý ngày giờ có thể khác khi timezone session thay đổi.

Thông tin cần khóa hoặc ghi nhận:

- Database engine và phiên bản chính xác.
- Container image tag và digest nếu dùng container.
- Character set, encoding và collation.
- Timezone của server và session.
- Extension hoặc module cần cài.
- Isolation level mặc định và cấu hình transaction liên quan.
- Kích thước giới hạn, connection pool và timeout.
- User/role và quyền trên schema, sequence, function hoặc table.
- Các setting có ảnh hưởng tới test như case sensitivity, locale và date format.

Không giả định cấu hình local giống CI hoặc staging. Lưu một manifest không chứa secret để ghi nhận các giá trị ảnh hưởng tới hành vi. Credential nên lấy từ secret store; report chỉ lưu tên profile hoặc reference cần thiết, không ghi mật khẩu.

## 4. Schema là gì và cần kiểm tra những gì?

Schema mô tả cấu trúc và các quy tắc dữ liệu mà database áp dụng. Một schema đầy đủ có thể gồm:

- Table, column, data type, độ dài và khả năng nhận `NULL`.
- Primary key, foreign key, unique constraint và check constraint.
- Index thường, unique index và index có điều kiện.
- Sequence/identity và giá trị mặc định.
- View, materialized view, function, procedure và trigger.
- Enum/type, extension và object phụ thuộc.
- Quyền truy cập, role, ownership và row-level security nếu có.

Test không nên chỉ xác minh rằng table tồn tại. Cần kiểm tra những đặc điểm ảnh hưởng tới hành vi được kiểm thử. Ví dụ, test email duy nhất cần xác nhận unique constraint đúng phạm vi; test truy vấn cần index hoặc collation phù hợp; test quyền cần role và policy đúng.

### Dùng schema từ một nguồn chuẩn

Schema cần được quản lý trong repository hoặc hệ thống migration được kiểm soát phiên bản. Tránh tạo schema thủ công trên local rồi chỉ dựa vào database đã có sẵn. Một máy có thể giữ object cũ mà migration hiện tại không còn tạo ra, khiến test pass sai.

Nguồn chuẩn thường là:

- Bộ migration được version hóa.
- Schema baseline được quản lý và kiểm tra checksum.
- Migration được sinh từ công cụ ORM, nếu quy trình dự án có kiểm soát output.
- DDL được quản lý bằng code và áp dụng tự động.

Dù dùng cách nào, cần có một quy trình tạo database mới từ trạng thái rỗng để xác minh schema có thể được dựng lại hoàn toàn.

## 5. Migration và thứ tự áp dụng

Migration là thay đổi có phiên bản đối với schema hoặc dữ liệu database. Migration có thể tạo table, thêm column, đổi kiểu, tạo index, thêm constraint, chuyển đổi dữ liệu hoặc xóa object cũ.

Một chuỗi migration thường được áp dụng theo thứ tự version. Công cụ quản lý migration lưu lịch sử đã chạy để biết database đang ở phiên bản nào. Các công cụ như Flyway hoặc Liquibase có cơ chế theo dõi migration; cấu hình và tên file cụ thể tùy dự án.

Quy trình cơ bản:

1. Cấp phát database hoặc schema mới.
2. Kết nối bằng migration user có quyền phù hợp.
3. Kiểm tra trạng thái lịch sử migration.
4. Áp dụng các migration còn thiếu theo thứ tự.
5. Xác minh version/checksum và kết quả thực thi.
6. Chuyển sang runtime user với quyền phù hợp để chạy test.
7. Kiểm tra schema và seed data trước khi bắt đầu suite.

Không nên bỏ qua migration thất bại hoặc sửa lịch sử migration thủ công để làm pipeline tiếp tục. Cần xác định database đang ở trạng thái nào, migration có chạy một phần không và cách khôi phục an toàn theo công cụ đang dùng.

### Migration phải có thể kiểm tra từ database trống

Một bài kiểm tra quan trọng là tạo database mới hoàn toàn và áp dụng toàn bộ migration từ đầu. Việc này phát hiện migration bị thiếu, phụ thuộc vào thao tác thủ công hoặc tham chiếu object chỉ tồn tại trên một số môi trường.

Ngoài ra, cần test đường nâng cấp từ phiên bản trước. Database đã có dữ liệu thường có ràng buộc và trạng thái khác database trống. Migration thêm cột `NOT NULL`, đổi kiểu hoặc tạo unique index có thể thất bại nếu dữ liệu cũ không đáp ứng điều kiện.

### Migration cần an toàn với dữ liệu hiện có

Với thay đổi lớn, cân nhắc chiến lược expand-and-contract:

1. Thêm cấu trúc mới mà phiên bản ứng dụng cũ vẫn tương thích.
2. Triển khai code có thể đọc/ghi theo giai đoạn chuyển đổi.
3. Backfill hoặc chuyển đổi dữ liệu theo batch có kiểm soát.
4. Xác minh dữ liệu mới và hành vi ứng dụng.
5. Chỉ xóa cấu trúc cũ khi không còn phiên bản nào phụ thuộc.

Test migration cần xác minh cả dữ liệu sau chuyển đổi và khả năng tương thích trong giai đoạn triển khai hỗn hợp nếu hệ thống hỗ trợ rolling deployment.

## 6. Kiểm tra migration trước khi chạy test nghiệp vụ

Trước khi chạy suite, kiểm tra migration đã hoàn thành và database ở đúng version. Một preflight có thể xác minh:

- Lịch sử migration không có trạng thái pending hoặc failed ngoài dự kiến.
- Version hiện tại đúng với artifact ứng dụng.
- Checksum migration khớp với source đã duyệt.
- Table, column, index và constraint cần thiết đã tồn tại.
- View, function, trigger và extension đã được tạo.
- Không có migration chạy trùng hoặc thiếu thứ tự.
- User chạy test có quyền cần thiết nhưng không có quyền DDL không cần thiết.

Không nên cho test suite chạy song song với migration đang thay đổi schema, trừ khi chính test đó được thiết kế để kiểm tra migration. Nếu schema thay đổi giữa lúc test đang chạy, một số test có thể dùng cấu trúc cũ và một số dùng cấu trúc mới, tạo kết quả khó diễn giải.

### Test migration như một loại test riêng

Migration test nên có suite riêng, bao gồm:

- Tạo database rỗng và chạy toàn bộ migration.
- Nâng cấp database từ version được hỗ trợ.
- Xác minh dữ liệu sau backfill hoặc chuyển đổi.
- Kiểm tra constraint/index mới.
- Kiểm tra migration chạy lại hoặc trạng thái đã áp dụng theo hành vi của công cụ.
- Xác minh rollback hoặc forward-fix strategy nếu dự án có quy trình tương ứng.

Không phải migration nào cũng có thể rollback an toàn. Với migration phá hủy dữ liệu, thường cần backup, forward fix hoặc quy trình khôi phục riêng. Test cần phản ánh chiến lược thật của dự án thay vì mặc định mọi migration đều reversible.

## 7. Chuẩn bị seed data và reference data

Seed data là dữ liệu nền được nạp để ứng dụng hoặc test có thể hoạt động. Ví dụ:

- Danh sách trạng thái đơn hàng.
- Loại tiền tệ và đơn vị đo.
- Role, permission và cấu hình mặc định.
- Danh mục sản phẩm hoặc mã vùng phục vụ test.
- Cấu hình workflow hoặc feature flag ở môi trường test.

Seed data nên có version hoặc nguồn quản lý rõ ràng. Nếu dữ liệu nền thay đổi theo release, cần biết test đang dùng seed version nào. Không nên phụ thuộc vào một số bản ghi được tạo thủ công trong database dùng chung.

### Phân biệt seed data và test fixture

| Loại dữ liệu | Mục đích | Vòng đời thường gặp |
| --- | --- | --- |
| Reference/seed data | Cung cấp dữ liệu nền mà nhiều test cần | Được nạp một lần cho database hoặc suite |
| Fixture dùng chung | Tạo trạng thái ổn định cho một nhóm test | Được chuẩn bị trước nhóm test và reset theo policy |
| Fixture theo test | Tạo dữ liệu riêng cho một test case | Tạo trước test, cleanup sau test |
| Generated data | Sinh dữ liệu theo kịch bản hoặc số lượng | Gắn với run/worker ID và có thể tái tạo |

Seed data nên nhỏ, ổn định và có thể nạp lặp an toàn theo thiết kế. Fixture test nên độc lập, dễ đọc và chỉ chứa dữ liệu cần thiết cho kịch bản.

## 8. Thiết kế test data có thể tái lập

Test data cần được tạo theo cách có thể giải thích và tái tạo. Khi test fail, người khác cần biết bản ghi nào đã được tạo, giá trị đầu vào là gì và trạng thái ban đầu ra sao.

Các nguyên tắc:

- Dùng factory/builder thay cho các câu SQL rải rác trong nhiều test.
- Ghi rõ seed, fixture version hoặc test data profile.
- Tạo ID/email/mã riêng theo run ID và worker ID khi chạy song song.
- Dùng dữ liệu tổng hợp hoặc đã được xử lý theo chính sách; không sao chép dữ liệu nhạy cảm thật tùy tiện.
- Thiết lập quan hệ foreign key và trạng thái nghiệp vụ hợp lệ.
- Không dựa vào thứ tự bản ghi trả về nếu query không có `ORDER BY`.
- Đặt timezone, locale và giá trị ngày giờ rõ ràng.
- Tránh giá trị ngẫu nhiên không lưu seed hoặc không ghi lại giá trị được sinh.

Ví dụ một factory có thể tạo customer và order liên kết:

```java
TestCustomer customer = customerFactory.create(
    "run-8421-worker-02",
    CustomerStatus.ACTIVE
);

TestOrder order = orderFactory.create(
    customer.id(),
    OrderStatus.PENDING,
    Money.of("VND", 250_000)
);
```

Factory nên trả lại ID và lưu metadata cần thiết để test dùng đúng bản ghi. Nếu nhiều worker cùng chạy, namespace phải bảo đảm không tạo trùng dữ liệu.

## 9. Dùng transaction để cô lập fixture

Một cách phổ biến để dọn dữ liệu test là chạy mỗi test trong transaction và rollback sau khi hoàn tất. Cách này nhanh và hữu ích khi mọi thao tác database diễn ra trong cùng transaction/connection mà test kiểm soát.

Ví dụ khái quát:

```java
@Transactional
@Test
void createsOrder() {
    repository.save(newOrder());

    assertTrue(repository.findById(expectedId).isPresent());
}
```

Trong nhiều framework, transaction test được rollback sau test. Tuy nhiên, không nên giả định annotation `@Transactional` luôn bảo đảm mọi side effect được rollback. Cần kiểm tra transaction manager, propagation và cách ứng dụng thực thi.

### Khi rollback không đủ

Rollback có thể không dọn được dữ liệu nếu:

- Ứng dụng mở một connection khác và commit transaction riêng.
- Test gọi service chạy bất đồng bộ hoặc worker xử lý ở transaction khác.
- Code dùng `REQUIRES_NEW` hoặc propagation tạo transaction độc lập.
- Stored procedure hoặc thao tác đặc thù thực hiện commit ngoài phạm vi test.
- Test gọi hệ thống ngoài như message broker, email hoặc payment simulator.
- Database DDL có hành vi transaction khác nhau giữa engine.

Trong các trường hợp này, cần cleanup rõ ràng, namespace dữ liệu, database riêng hoặc reset schema. Test phải xác minh dữ liệu không còn sau khi cleanup nếu việc tồn dư có thể ảnh hưởng lần chạy sau.

## 10. Chọn chiến lược reset và cleanup dữ liệu

Không có một chiến lược reset phù hợp cho mọi suite. Cần cân bằng tốc độ, độ cô lập và tính đại diện.

| Chiến lược | Cách hoạt động | Ưu điểm | Giới hạn |
| --- | --- | --- | --- |
| Transaction rollback | Mỗi test mở transaction rồi rollback | Nhanh, dọn dữ liệu tự động trong cùng transaction | Không bao phủ side effect/connection khác |
| Delete fixture theo ID | Xóa bản ghi do test tạo | Rõ phạm vi và có thể áp dụng với dữ liệu commit | Cần xóa theo quan hệ và bảo đảm cleanup chạy |
| Truncate/reset schema | Xóa dữ liệu trong phạm vi schema rồi nạp lại | Trạng thái sạch và đơn giản cho suite | Tốn thời gian, không an toàn khi chạy song song |
| Database mới cho mỗi job | Provision DB, migrate, seed, rồi hủy | Cô lập tốt, phù hợp CI | Tốn tài nguyên và thời gian khởi tạo |
| Snapshot/restore | Khôi phục từ snapshot baseline | Nhanh với dataset lớn nếu hỗ trợ | Snapshot phải đồng bộ schema và có quản lý version |

Nếu dùng truncate, cần kiểm soát foreign key, sequence và quyền. Không truncate database chung khi worker khác đang sử dụng. Nếu dùng snapshot, ghi lại snapshot ID và schema version để có thể biết chính xác baseline.

## 11. Cô lập database khi chạy song song

CI có thể chạy nhiều module, shard hoặc worker cùng lúc. Nếu tất cả cùng dùng một bảng và cùng ID cố định, test có thể đọc/ghi dữ liệu của nhau.

Các cách cô lập:

- Database riêng cho từng job.
- Schema riêng cho từng worker.
- Tenant hoặc namespace riêng theo run ID.
- Prefix ID theo run, worker và test case.
- Transaction/connection riêng nếu kiến trúc cho phép.
- Chỉ reset tài nguyên thuộc quyền sở hữu của worker hiện tại.

Ví dụ namespace:

```text
run_id = ci-8421
worker_id = shard-03
schema = test_ci8421_shard03
```

Tên schema phải được tạo và quote an toàn theo database engine. Không ghép trực tiếp dữ liệu người dùng vào câu SQL. Dùng API/identifier quoting phù hợp và kiểm soát quyền tạo schema.

### Migration trong môi trường chạy song song

Không để nhiều worker đồng thời áp dụng cùng migration lên một schema dùng chung nếu công cụ và database không bảo đảm điều phối. Tốt nhất migration chạy một lần trước khi chia worker, hoặc mỗi worker có database/schema riêng. Nếu migration tool có lock, xác minh lock scope và hành vi khi worker bị kill giữa chừng.

## 12. Quyền database theo từng giai đoạn

Migration và test runtime có nhu cầu quyền khác nhau. Tách role giúp hạn chế việc test vô tình thay đổi schema.

| Role | Quyền thường cần | Mục đích |
| --- | --- | --- |
| Provision/migration user | Tạo/đổi schema, table, index, function theo migration | Chuẩn bị cấu trúc database |
| Test runtime user | CRUD trên object cần kiểm thử và quyền sequence/function phù hợp | Chạy test nghiệp vụ |
| Read-only observer | Đọc metadata hoặc dữ liệu được phép | Preflight và xác minh kết quả |
| Cleanup user | Xóa/reset đúng namespace do test sở hữu | Dọn dữ liệu và tài nguyên |

Không dùng superuser cho mọi test chỉ để tránh lỗi permission. Quyền quá rộng có thể che giấu defect phân quyền và khiến test tạo hoặc xóa object ngoài phạm vi. Một số test authorization cần chạy với role giới hạn để xác minh đúng quyền thực tế.

## 13. Kiểm tra dữ liệu và invariant sau khi seed

Sau khi nạp seed và fixture, cần xác minh database ở trạng thái test mong muốn. Chỉ kiểm tra số dòng tổng thể thường không đủ.

Các kiểm tra có thể gồm:

- Số lượng bản ghi theo data profile.
- Quan hệ foreign key và bản ghi cha/con.
- Unique key không bị trùng trong phạm vi yêu cầu.
- Trạng thái nghiệp vụ hợp lệ.
- Tổng tiền, số lượng hoặc giá trị liên kết đáp ứng invariant.
- Sequence/identity nằm ở vị trí phù hợp để tạo bản ghi mới.
- Timezone và timestamp đúng với dữ liệu mong đợi.
- Role test có thể đọc/ghi đúng object cần thiết.

Ví dụ, test thanh toán cần order ở trạng thái `PENDING`, customer đang hoạt động, currency hợp lệ và chưa có payment record thành công. Nếu seed chỉ tạo order nhưng thiếu customer hoặc currency, test có thể fail ở bước setup thay vì kiểm tra hành vi thanh toán.

## 14. Preflight trước khi chạy suite

Preflight là bước xác nhận database sẵn sàng trước khi bắt đầu test. Nó giúp phân biệt lỗi môi trường với defect sản phẩm.

Checklist preflight nên kiểm tra:

1. Database endpoint đúng môi trường và đúng database/schema.
2. Engine version và cấu hình quan trọng khớp manifest.
3. Database sẵn sàng nhận kết nối; không chỉ container đang chạy.
4. Migration đã áp dụng đầy đủ và đúng version.
5. Không có migration failed hoặc trạng thái dirty ngoài dự kiến.
6. Seed/reference data đã nạp đúng version.
7. Test fixture đã tạo hoặc có thể tạo bằng factory.
8. Runtime role có quyền cần thiết.
9. Connection pool, timeout và resource đủ cho tải dự kiến.
10. Namespace hoặc schema được cô lập khỏi worker khác.
11. Cleanup/reset plan đã được xác định.

Chờ database readiness bằng health check hoặc truy vấn thực tế, không dùng một khoảng `sleep` cố định làm bằng chứng database đã sẵn sàng. Container có thể đã khởi động nhưng database còn đang recovery hoặc chạy initialization script.

## 15. Ghi nhận schema và dữ liệu trong test report

Để tái lập kết quả, report nên lưu metadata của database nhưng không chứa secret.

| Nhóm | Trường gợi ý |
| --- | --- |
| Run | Run ID, job ID, shard/worker ID, thời gian chạy |
| Artifact | Commit, build ID, image digest |
| Database | Engine, version, database/schema namespace |
| Migration | Tool/version, current schema version, migration checksum/baseline |
| Seed | Seed version, fixture profile, snapshot ID nếu có |
| Configuration | Timezone, collation, encoding, isolation level và config revision |
| Identity | Runtime role hoặc role profile; không ghi password/token |
| Cleanup | Chiến lược cleanup, trạng thái hoàn tất và resource còn sót |
| Outcome | Test ID, kết quả, log, query/trace ID được phép lưu |

Nếu test fail do constraint hoặc migration, thông tin version và schema namespace giúp xác định có phải lần chạy dùng database sai baseline hay không. Nếu test pass trên local nhưng fail trong CI, so sánh engine version, collation, timezone, migration và seed trước khi kết luận code có khác biệt.

## 16. Ví dụ quy trình: chuẩn bị database cho test Order service

Giả sử Order service cần các bảng `customers`, `orders`, `order_items` và `payments`. Test cần xác minh tạo đơn, tính tổng và chuyển trạng thái sau thanh toán.

Quy trình chuẩn bị:

1. Cấp phát database tạm với đúng engine/version đã khóa.
2. Tạo schema hoặc namespace riêng cho run/worker.
3. Áp dụng toàn bộ migration từ baseline đã xác định.
4. Kiểm tra table, foreign key, unique constraint, index và migration history.
5. Nạp reference data như currency, order status và payment method.
6. Factory tạo customer hoạt động, sản phẩm có giá và tồn kho phù hợp.
7. Tạo order ở trạng thái ban đầu theo từng test, không dùng một order mutable cho toàn suite.
8. Chạy preflight query xác minh quan hệ, trạng thái và quyền.
9. Chạy test; mỗi test dùng transaction rollback hoặc cleanup theo ID/namespace.
10. Lưu report gồm DB version, schema version, seed version và run ID.
11. Sau suite, xác minh cleanup rồi hủy database/schema tạm.

Một test có thể kiểm tra migration nâng cấp từ schema trước đó bằng cách nạp snapshot/fixture phiên bản cũ, chạy migration mới rồi xác minh dữ liệu và constraint sau chuyển đổi. Suite nghiệp vụ thông thường nên dùng schema mới nhất đã migrate để tránh mỗi test tự chịu trách nhiệm cập nhật cấu trúc.

## 17. Xử lý các lỗi chuẩn bị database thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách điều tra |
| --- | --- | --- |
| Không kết nối được database | Endpoint sai, DB chưa ready, firewall hoặc credential | Kiểm tra endpoint, health check, DNS và quyền |
| Table hoặc column không tồn tại | Migration chưa chạy hoặc chạy sai schema | Xem migration history và schema namespace |
| Duplicate key khi seed | Seed chạy lặp hoặc dữ liệu cũ chưa reset | Kiểm tra idempotency của seed và cleanup |
| Foreign key violation | Thiếu bản ghi cha hoặc thứ tự seed sai | Nạp dữ liệu theo dependency graph |
| Migration checksum mismatch | File migration đã thay đổi sau khi áp dụng | Dừng pipeline và xử lý theo migration policy, không sửa history tùy tiện |
| Test pass local nhưng fail CI | Khác engine/version, collation, timezone hoặc seed | So sánh manifest và cấu hình hai môi trường |
| Test chạy song song ghi đè dữ liệu | Dùng chung ID/schema/tenant | Tạo namespace theo worker hoặc database riêng |
| Rollback nhưng dữ liệu vẫn còn | Side effect chạy ở connection/transaction khác | Xác định transaction boundary và dùng cleanup riêng |
| Migration treo hoặc chờ lock | Worker khác đang migration hoặc transaction giữ lock | Kiểm tra migration lock, session và thứ tự job |
| Test fail do quyền | Runtime role thiếu grant hoặc dùng sai role | Xác minh role theo đúng mục đích test |

Khi migration thất bại, không nên chạy lại một cách mù quáng trên database có thể đã thay đổi một phần. Trước hết kiểm tra trạng thái migration, transaction behavior của engine và công cụ, log DDL và khả năng khôi phục. Với database tạm, hủy và tạo lại có thể là cách an toàn nếu không cần giữ dữ liệu điều tra; với môi trường dùng chung, phải theo quy trình recovery được phê duyệt.

## 18. Checklist trước khi bắt đầu test

Trước khi chạy một suite có database, hãy xác nhận:

- [ ] Database được cấp phát đúng môi trường và có namespace riêng phù hợp.
- [ ] Engine/version, image digest và cấu hình quan trọng được ghi nhận.
- [ ] Schema được tạo từ nguồn chuẩn, không phụ thuộc thao tác thủ công.
- [ ] Migration đã chạy đúng thứ tự và version/checksum hợp lệ.
- [ ] Có kiểm tra tạo mới từ database trống và nâng cấp từ baseline khi cần.
- [ ] Constraint, index, trigger, view, sequence và extension cần thiết đã tồn tại.
- [ ] Seed/reference data đúng version và có thể nạp lại.
- [ ] Fixture có ID ổn định hoặc namespace riêng, quan hệ dữ liệu hợp lệ.
- [ ] Dữ liệu nhạy cảm không bị sao chép hoặc lưu ngoài chính sách.
- [ ] Runtime role có quyền vừa đủ; migration role tách biệt khi phù hợp.
- [ ] Transaction rollback, cleanup hoặc reset strategy đã được xác định.
- [ ] Chạy song song không dùng chung mutable data hoặc reset lẫn nhau.
- [ ] Preflight xác nhận DB thật sự sẵn sàng trước khi test bắt đầu.
- [ ] Report lưu run ID, schema version, migration và seed version.
- [ ] Cleanup được xác minh và tài nguyên tạm được thu hồi sau khi chạy.

Chuẩn bị schema, migration và dữ liệu theo một quy trình có phiên bản giúp test bắt đầu từ trạng thái xác định. Khi database được tạo bằng cùng nguồn migration, seed và fixture có thể tái lập, dữ liệu được cô lập, preflight được thực hiện và metadata được lưu cùng report, nhóm có thể phân biệt lỗi môi trường với defect ứng dụng, chạy test song song an toàn hơn và tái hiện kết quả trong CI/CD.
