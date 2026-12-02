# Điều phối để bước chuyển đổi không bị nhiều bản sao thực thi đồng thời

Trong một lần triển khai, hệ thống có thể khởi động nhiều replica của cùng một ứng dụng. Nếu mỗi replica đều chạy migration trong startup, nhiều tiến trình có thể cùng kiểm tra một phiên bản schema rồi đồng thời thêm cột, tạo index hoặc backfill dữ liệu. Một pipeline phát hành khác cũng có thể chạy migration cùng lúc với pipeline hiện tại. Kết quả có thể là xung đột DDL, khóa database kéo dài, dữ liệu được cập nhật nhiều lần hoặc trạng thái migration không rõ ràng.

Để tránh tình trạng này, cần điều phối bước chuyển đổi dữ liệu sao cho chỉ một tác nhân có quyền thực thi một migration trong phạm vi đã xác định tại một thời điểm. Cơ chế điều phối phải hoạt động xuyên process, host, replica và pipeline; việc dùng một biến trong bộ nhớ hoặc kiểm tra trước khi chạy không đủ để loại bỏ race condition.

Bài học này tập trung vào cách tổ chức một migration runner duy nhất, khóa phân tán hoặc khóa ở database, sổ ghi phiên bản migration, xử lý chạy đồng thời, phục hồi khi runner bị dừng và xác minh rằng ứng dụng có thể tiếp tục hoạt động an toàn.

## 1. Vì sao nhiều replica có thể chạy cùng một migration?

Khi một deployment tăng từ một lên nhiều replica, mỗi replica đều thực hiện startup sequence. Nếu migration được gọi trực tiếp trong quá trình khởi động, các replica có thể cùng chạy đoạn logic như sau:

~~~text
Nếu migration version 42 chưa được ghi nhận:
    chạy migration 42
    ghi nhận version 42
~~~ 

Hai replica có thể cùng đọc thấy version 42 chưa tồn tại trước khi một replica kịp ghi nhận. Cả hai đều kết luận mình cần chạy migration. Đây là race condition: kết quả phụ thuộc vào thứ tự thực thi của các thao tác đồng thời.

Các tình huống thường gặp:

- Orchestrator tạo nhiều Pod hoặc container cùng lúc; mỗi instance chạy migration khi start.
- Deployment rolling khởi động replica mới trong khi replica cũ vẫn hoạt động.
- Hai pipeline phát hành được kích hoạt gần nhau cho cùng database.
- Một lần triển khai bị timeout ở pipeline nhưng migration process vẫn tiếp tục chạy.
- Job migration được tạo lại sau khi node mất kết nối, trong khi job cũ chưa thực sự dừng.
- Nhiều region cùng khởi động ứng dụng và cùng kết nối đến một database dùng chung.
- Một migration được kích hoạt bởi cả script triển khai lẫn startup hook của ứng dụng.

Không nên giả định orchestrator chỉ tạo một instance tại một thời điểm. Rolling update, autoscaling, rescheduling và retry đều có thể làm số tiến trình thay đổi. Cũng không nên cho rằng một bước trong pipeline chỉ được chạy một lần: pipeline có thể retry, chạy song song hoặc được người vận hành khởi động lại.

## 2. Tách migration khỏi startup của từng replica

Cách tổ chức thường dễ kiểm soát là tách migration thành một bước triển khai riêng:

1. Build artifact và xác định migration version.
2. Chạy một migration job có quyền thực hiện schema/data change.
3. Chờ job hoàn tất và xác minh trạng thái database.
4. Chỉ sau đó mới triển khai hoặc mở traffic cho phiên bản ứng dụng cần schema mới.
5. Các replica ứng dụng khi startup chỉ kiểm tra schema compatibility và khởi tạo kết nối; không tự chạy toàn bộ migration.

Luồng tổng quát:

~~~mermaid
flowchart TD
    A["Build artifact và migration bundle"] --> B["Tạo migration job"]
    B --> C["Giành quyền thực thi migration"]
    C --> D["Kiểm tra version và checksum"]
    D --> E["Chạy migration theo thứ tự"]
    E --> F["Ghi nhận kết quả và nhả khóa"]
    F --> G{"Schema đạt yêu cầu?"}
    G -- "Không" --> H["Chặn rollout và điều tra"]
    G -- "Có" --> I["Triển khai application replicas"]
    I --> J["Readiness và smoke test"]
~~~

Migration job có thể là một pipeline stage, Kubernetes Job, task của nền tảng triển khai hoặc một tiến trình quản trị riêng. Điều quan trọng là job có một cơ chế bảo đảm quyền thực thi độc quyền. Chỉ đặt `parallelism: 1` trong một Job không ngăn được hai Job khác nhau cùng chạy nếu hai lần phát hành được tạo đồng thời.

Việc tách bước cũng làm rõ quyền hạn. Application runtime thường chỉ cần quyền đọc/ghi dữ liệu nghiệp vụ; migration runner có thể cần quyền DDL hoặc quyền thay đổi schema cao hơn. Cấp quyền riêng giúp giảm khả năng một lỗi trong mỗi replica làm thay đổi schema ngoài kế hoạch.

Có hệ thống vẫn chạy migration từ startup vì lý do kiến trúc hoặc vận hành. Khi đó, bắt buộc phải có khóa dùng chung và cơ chế kiểm tra phiên bản an toàn ở database hoặc một dịch vụ điều phối đáng tin cậy. Kiểm tra file migration trước khi chạy mà không có khóa nguyên tử không ngăn được hai replica cùng chạy.

## 3. Các cách bảo đảm chỉ một migration runner hoạt động

Có nhiều lớp điều phối; có thể dùng một hoặc kết hợp nhiều lớp tùy kiến trúc.

### Một migration stage trong pipeline

Pipeline chỉ tạo một bước migration cho một database/schema, rồi chờ bước đó hoàn tất trước khi deploy các replica. Cần bảo vệ stage khỏi hai pipeline chạy đồng thời bằng concurrency group, environment lock hoặc cơ chế serialize release.

Cách này đơn giản khi mọi thay đổi đi qua một pipeline phát hành chuẩn. Tuy nhiên, nó không bảo vệ được nếu có người chạy migration thủ công, một pipeline khác hoặc ứng dụng startup vẫn tự thực hiện migration.

### Một job chuyên biệt trong orchestrator

Một job riêng thực hiện migration trước khi rollout application. Cần cấu hình số lần chạy song song phù hợp và theo dõi trạng thái job. Với Kubernetes, một Job có thể chạy một Pod theo cấu hình, nhưng hai Job riêng vẫn có thể chạy đồng thời. Vì vậy, job vẫn cần database lock hoặc một khóa phân tán dùng chung nếu có khả năng tạo nhiều execution.

Không nên đặt migration vào init container của mọi application Pod nếu init container đó chạy cùng một migration script mà không có khóa toàn cục. Init container chỉ bảo đảm thứ tự trong cùng Pod; nó không tự điều phối giữa các Pod.

### Khóa ở database

Database thường là điểm điều phối phù hợp vì tất cả migration runner phải truy cập cùng một nguồn dữ liệu. Một cơ chế khóa nguyên tử tại database có thể bảo đảm chỉ một runner nắm quyền trên một schema hoặc migration stream.

Tùy hệ quản trị, có thể dùng advisory lock, named lock, bảng lock với thao tác transaction nguyên tử hoặc cơ chế khóa do migration framework cung cấp. Cần đọc đúng semantics của database: khóa theo session hay transaction, phạm vi connection, thời gian sống và hành vi khi connection mất.

### Distributed lock hoặc leader election

Một dịch vụ điều phối có thể cấp lease cho một runner. Runner phải gia hạn lease trong lúc thực thi và mất quyền nếu không thể gia hạn. Cơ chế này phù hợp khi nhiều hệ thống cần cùng điều phối, nhưng cần xử lý network partition, thời gian lease và stale owner cẩn thận.

Nếu database là tài nguyên được bảo vệ, khóa ở database thường giúp giảm phụ thuộc vào một control plane khác. Dù dùng distributed lock, vẫn nên bảo vệ thao tác ghi tại database bằng ownership token hoặc fencing nếu kiến trúc có thể tạo ra owner cũ và owner mới cùng hoạt động.

## 4. Khóa phải được giành quyền một cách nguyên tử

Một mẫu không an toàn:

~~~text
if lock does not exist:
    create lock
    run migration
~~~

Hai tiến trình có thể cùng kiểm tra thấy lock chưa tồn tại trước khi một tiến trình tạo lock. Đây vẫn là race condition.

Cơ chế khóa cần cung cấp một thao tác atomic acquire: chỉ một runner nhận được kết quả thành công; các runner còn lại phải chờ, bỏ qua hoặc thoát theo policy. Có thể triển khai bằng unique constraint, conditional insert, advisory lock hoặc primitive tương đương do hệ thống hỗ trợ.

Một bảng điều phối minh họa:

~~~sql
CREATE TABLE migration_lock (
    lock_name       VARCHAR(200) PRIMARY KEY,
    owner_id        VARCHAR(200) NOT NULL,
    acquired_at     TIMESTAMP NOT NULL,
    lease_until     TIMESTAMP,
    fencing_token   BIGINT NOT NULL
);
~~~

Đây chỉ là cấu trúc khái niệm, không phải SQL triển khai trực tiếp cho mọi database. Thao tác acquire phải được thiết kế nguyên tử trong transaction hoặc dùng primitive khóa phù hợp. Không thực hiện theo kiểu đọc hàng trước rồi insert mà thiếu unique constraint hoặc cơ chế đồng bộ.

Phạm vi khóa cần được xác định rõ. Có thể khóa theo database, schema, tenant, migration stream hoặc ứng dụng. Khóa quá rộng làm các migration độc lập phải chờ nhau; khóa quá hẹp có thể cho phép hai migration xung đột chạy đồng thời trên cùng bảng hoặc cùng dữ liệu.

Nên dùng tên khóa ổn định, ví dụ `schema:orders-db:public`, và thống nhất giữa pipeline, công cụ migration và quy trình vận hành thủ công.

## 5. Owner, lease, heartbeat và fencing token

Khóa có thể được giữ theo session database hoặc theo lease có thời hạn. Với lease, runner cần gia hạn định kỳ khi còn thực thi. Nếu runner chết hoặc mất kết nối, lease hết hạn để một runner khác có thể tiếp quản.

Các khái niệm cần phân biệt:

- **Owner ID:** định danh duy nhất cho lần chạy migration, ví dụ pipeline run ID cộng execution ID.
- **Lease:** khoảng thời gian runner được quyền giữ khóa nếu tiếp tục gia hạn.
- **Heartbeat:** tín hiệu hoặc thao tác gia hạn cho biết runner còn hoạt động.
- **Fencing token:** số thứ tự tăng đơn điệu cấp cho mỗi lần giành quyền mới, dùng để từ chối thao tác từ owner cũ.
- **Lock release:** thao tác giải phóng khóa sau khi hoàn tất hoặc thất bại có kiểm soát.

Lease một mình chưa đủ trong mọi tình huống. Giả sử runner A bị network partition và không thể gia hạn. Lease của A hết hạn; runner B giành khóa mới. Nếu A vẫn còn chạy và kết nối database phục hồi, A có thể tiếp tục ghi dù đã mất quyền. Fencing token giúp tài nguyên đích nhận biết A là owner cũ và từ chối thao tác có token thấp hơn token hiện tại.

Nếu database lock là session lock, việc session mất thường giải phóng khóa theo semantics của database. Nhưng nếu ứng dụng dùng một distributed lock service bên ngoài, cần kiểm tra stale owner và bảo đảm thao tác migration không tiếp tục sau khi lease đã mất. Runner nên kiểm tra ownership trước các bước có ranh giới an toàn và dừng ngay khi không còn quyền.

Không nên chỉ dựa vào đồng hồ của từng máy để xác định owner còn hợp lệ. Clock skew có thể làm sai thời điểm hết lease. Dùng thời gian do hệ thống cấp lease hoặc primitive đồng bộ có semantics rõ ràng.

## 6. Kết hợp khóa với migration version ledger

Khóa trả lời câu hỏi “ai được phép thực thi ngay lúc này?”. Migration version ledger trả lời câu hỏi “những bước nào đã được áp dụng?”. Hai cơ chế bổ sung nhau.

Một ledger thường lưu:

- Migration version hoặc ID.
- Tên migration.
- Checksum của nội dung migration.
- Thời điểm bắt đầu và hoàn tất.
- Runner hoặc release ID.
- Trạng thái theo framework hỗ trợ.
- Thời gian thực thi và thông tin lỗi cần thiết.

Ví dụ bảng lịch sử đơn giản:

~~~sql
CREATE TABLE schema_migrations (
    version         VARCHAR(100) PRIMARY KEY,
    description     VARCHAR(300) NOT NULL,
    checksum        VARCHAR(128) NOT NULL,
    applied_at      TIMESTAMP NOT NULL,
    execution_id    VARCHAR(200) NOT NULL
);
~~~

Cấu trúc thực tế phụ thuộc công cụ. Nhiều framework như Flyway hoặc Liquibase đã quản lý bảng lịch sử và khóa của riêng chúng. Không nên tạo thêm một cơ chế ghi nhận thứ hai nếu chưa hiểu framework đang dùng.

Khi runner giành được khóa, nó đọc ledger, xác định migration chưa áp dụng, kiểm tra checksum rồi thực thi theo thứ tự. Sau khi một migration hoàn tất, ledger được cập nhật theo semantics của công cụ và database.

Checksum giúp phát hiện file migration đã bị sửa sau khi áp dụng. Không sửa nội dung migration đã chạy trên môi trường dùng chung; hãy tạo migration mới để sửa trạng thái. Nếu checksum không khớp, dừng và điều tra thay vì tự động bỏ qua.

Ledger không tự ngăn hai runner cùng thực thi. Nếu hai runner cùng đọc thấy một version chưa tồn tại, cả hai vẫn có thể chạy DDL trước khi tranh chấp unique key ở bước ghi ledger. Vì vậy, cần khóa trước khi kiểm tra và chạy migration; unique constraint trên version là lớp bảo vệ bổ sung.

## 7. Transaction và giới hạn của bảo đảm chạy một lần

Có thể kết hợp acquire lock, chạy migration và ghi ledger trong một transaction nếu database hỗ trợ đầy đủ các thao tác đó. Khi transaction rollback, cả thay đổi và ledger có thể được rollback cùng nhau. Nhưng không phải mọi loại DDL đều transactional trên mọi hệ quản trị.

Một số lệnh DDL có thể tự commit, không cho chạy trong transaction hoặc giữ khóa bảng lâu. Migration tạo index lớn, thay đổi kiểu dữ liệu hoặc thao tác trên bảng lớn có thể có semantics riêng.

Cần phân loại migration:

- **Transactional migration:** thay đổi và ledger có thể được commit/rollback nguyên tử theo khả năng database.
- **Non-transactional migration:** một phần thao tác có thể đã hoàn tất dù bước sau thất bại.
- **Long-running migration:** chạy lâu, có thể cần checkpoint, theo dõi tiến độ và giới hạn lock.
- **External side effect:** migration gọi API, gửi message hoặc thao tác ngoài database; transaction database không thể bảo đảm nguyên tử cho các hành động đó.

Không nên tuyên bố một migration được thực thi “exactly once” chỉ vì có lock và ledger. Process có thể chết sau khi DDL đã hoàn tất nhưng trước khi ledger được ghi; hoặc ledger đã ghi nhưng một side effect ngoài database chưa hoàn tất. Mục tiêu thực tế là điều phối độc quyền, thiết kế migration có thể nhận biết trạng thái đã áp dụng, có khả năng tiếp tục hoặc phục hồi và tránh tạo tác dụng phụ trùng.

Với migration không transactional, hãy chia thành các bước nhỏ có thể kiểm tra, ghi checkpoint sau từng bước và thiết kế lệnh theo hướng idempotent khi có thể. Nếu không thể chạy lại an toàn, cần bước xác minh thủ công hoặc script phục hồi rõ ràng.

## 8. Điều phối backfill dữ liệu lớn

Backfill thường khác migration schema. Nó có thể xử lý hàng triệu bản ghi trong thời gian dài và được chia thành nhiều batch. Không nhất thiết phải cấm mọi hình thức song song: điều cần ngăn là nhiều runner cùng thực hiện cùng một phần công việc hoặc xung đột với nhau.

Có hai mô hình:

- **Single worker:** một runner xử lý lần lượt các batch. Dễ theo dõi và giảm xung đột, phù hợp khi tải hoặc logic cập nhật nhạy cảm.
- **Partitioned workers:** nhiều worker xử lý các partition không giao nhau, có checkpoint và cơ chế claim công việc nguyên tử. Phù hợp khi cần tăng tốc và dữ liệu được phân vùng an toàn.

Với partitioned workers, cần bảo đảm mỗi bản ghi hoặc partition chỉ có một owner tại một thời điểm. Có thể dùng range partition, shard key, row claim hoặc queue công việc. Mỗi batch nên có điều kiện cập nhật để tránh ghi đè thay đổi mới hơn của ứng dụng.

Ví dụ logic backfill theo checkpoint:

~~~text
while còn partition chưa hoàn tất:
    claim một partition bằng thao tác atomic
    đọc một batch có giới hạn
    chuyển đổi dữ liệu theo quy tắc xác định
    ghi kết quả theo cách idempotent
    commit batch
    ghi checkpoint
    nhả hoặc gia hạn partition lease
~~~

Nếu worker chết sau khi commit batch nhưng trước khi ghi checkpoint, batch có thể được chạy lại. Vì vậy, cập nhật cần idempotent hoặc có điều kiện nhận biết bản ghi đã chuyển đổi. Nếu checkpoint được ghi trước khi dữ liệu commit, worker mới có thể bỏ qua dữ liệu chưa được chuyển đổi. Thứ tự commit dữ liệu và checkpoint cần được thiết kế cùng transaction nếu có thể.

Cần giới hạn batch size, tốc độ ghi, lock duration và mức tải database. Backfill nên có pause/resume và theo dõi tiến độ; không để một migration job chạy vô hạn mà không có cách dừng an toàn.

## 9. Điều gì xảy ra khi runner bị dừng giữa migration?

Migration runner có thể bị crash, bị SIGKILL, mất node hoặc mất kết nối database. Cách phục hồi phụ thuộc migration đã đi đến bước nào.

Các tình huống:

| Thời điểm lỗi | Trạng thái có thể còn lại | Cách xử lý |
|---|---|---|
| Trước khi giành khóa | Chưa có thay đổi | Runner khác có thể thử lại |
| Sau khi giành khóa, trước khi chạy | Khóa có thể còn hoặc session đã mất | Xác minh owner/lease và giải phóng theo cơ chế an toàn |
| Trong transaction chưa commit | Database có thể rollback transaction | Kiểm tra transaction và ledger trước khi chạy lại |
| Sau DDL non-transactional, trước ledger | Schema có thể đã thay đổi một phần hoặc hoàn tất | Đối chiếu schema thực tế; không chạy lại mù quáng |
| Sau commit, trước khi job báo thành công | Migration có thể đã hoàn tất | Đọc ledger và xác minh checksum/trạng thái |
| Trong backfill giữa các batch | Một số batch đã commit | Tiếp tục từ checkpoint hoặc chạy lại batch idempotent |
| Runner cũ mất lease nhưng vẫn sống | Có thể còn thao tác từ stale owner | Dùng fencing/ownership validation và dừng runner cũ |

Không xóa lock record chỉ vì pipeline báo thất bại. Trước tiên cần xác minh runner cũ đã dừng, connection/session còn tồn tại hay không, lease đã hết hạn chưa và có migration nào đang thực thi. Xóa lock khi owner cũ vẫn chạy có thể cho phép hai runner cùng thay đổi schema.

Nếu trạng thái migration không rõ, giữ rollout ứng dụng ở trạng thái chặn và điều tra database. Không khởi động lại mọi replica với hy vọng một trong số đó sẽ hoàn tất migration.

## 10. Tích hợp điều phối vào quy trình triển khai

Một quy trình phát hành có thể chia thành các gate:

**Gate 1 — Chuẩn bị**

- Artifact và migration bundle có version cố định.
- Checksum migration được ghi nhận.
- Kiểm tra backup, capacity, lock duration và compatibility.
- Xác định database/schema scope và owner của migration.

**Gate 2 — Giành quyền thực thi**

- Pipeline hoặc job lấy khóa nguyên tử.
- Ghi execution ID và fencing token nếu dùng lease.
- Nếu khóa đang được giữ, chờ trong giới hạn hoặc dừng job theo policy.
- Không cho application replicas tự khởi chạy migration song song.

**Gate 3 — Kiểm tra trạng thái**

- Đọc migration ledger.
- So sánh version và checksum.
- Kiểm tra prerequisite và trạng thái schema.
- Dừng nếu phát hiện migration đang chạy, checksum sai hoặc trạng thái không rõ.

**Gate 4 — Thực thi**

- Chạy migration theo thứ tự.
- Theo dõi tiến độ, lock, thời gian và tải database.
- Gia hạn lease hoặc xác minh session lock còn hợp lệ.
- Ghi checkpoint và trạng thái hoàn tất theo semantics phù hợp.

**Gate 5 — Xác minh và nhả khóa**

- Đọc lại schema và ledger.
- Chạy truy vấn kiểm tra dữ liệu.
- Xác nhận application version mục tiêu tương thích.
- Nhả khóa trong finally/cleanup path hoặc để database tự giải phóng session lock khi connection đóng.

**Gate 6 — Triển khai ứng dụng**

- Chỉ mở rollout sau khi migration gate đạt.
- Replica kiểm tra schema compatibility trước khi Ready.
- Theo dõi health và nghiệp vụ sau triển khai.

Một lần chạy migration thất bại phải làm pipeline fail hoặc chuyển sang trạng thái cần điều tra. Không cho bước deploy ứng dụng tiếp tục chỉ vì job đã kết thúc; cần kiểm tra exit status và bằng chứng schema thực tế.

## 11. Điều phối nhiều pipeline, môi trường và region

Database lock cần được dùng chung bởi mọi tác nhân có thể thay đổi cùng schema. Nếu pipeline A dùng khóa nhưng script thủ công hoặc pipeline B bỏ qua khóa, cơ chế điều phối không còn bảo vệ đầy đủ.

Cần thống nhất:

- Một nguồn định nghĩa migration được tin cậy.
- Một công cụ hoặc protocol khóa chung.
- Một namespace khóa theo database/schema.
- Một quy tắc xử lý khi có nhiều release cùng chờ.
- Quyền chạy migration thủ công và cách ghi audit.
- Cơ chế tránh một pipeline cũ ghi đè migration mới hơn.
- Quy trình phối hợp giữa các region khi dùng chung database.

Nếu nhiều region dùng cùng database, migration nên được điều phối ở cấp database dùng chung, không phải một runner riêng cho mỗi region. Nếu mỗi region có database độc lập, có thể chạy song song giữa các database nhưng vẫn cần khóa riêng trong từng database và theo dõi trạng thái từng vùng.

Một pipeline cũ có thể khởi động trễ sau khi release mới đã hoàn tất. Trước khi chạy, runner phải xác minh migration version và artifact release đang được phép áp dụng. Không chỉ dựa vào thứ tự bắt đầu pipeline; cần chống stale deployment bằng version policy hoặc release sequencing.

## 12. Tương thích schema trong lúc migration và rollout

Migration thành công không có nghĩa mọi phiên bản ứng dụng đều có thể chạy với schema mới. Trong rolling deployment, replica cũ có thể vẫn hoạt động trong khi schema đã được mở rộng.

Nên áp dụng expand-and-contract:

1. Thêm cấu trúc mới theo cách không phá phiên bản hiện tại.
2. Deploy code có thể đọc/ghi cả cấu trúc cũ và mới.
3. Backfill dữ liệu theo batch và xác minh.
4. Chuyển ứng dụng sang cấu trúc mới.
5. Xác nhận mọi replica, job và consumer đã chuyển.
6. Chỉ sau đó mới loại bỏ cấu trúc cũ trong một migration riêng.

Migration cần được phân loại theo mức tương thích: additive, thay đổi dữ liệu, thay đổi constraint, đổi kiểu, xóa hoặc rename. Những thao tác phá vỡ thường cần nhiều release thay vì một lần deploy.

Cũng cần xem xét các ứng dụng khác dùng chung database, báo cáo, data warehouse, script vận hành và job định kỳ. Chỉ kiểm tra phiên bản API chính không đủ để kết luận không còn consumer của schema cũ.

## 13. Quan sát trạng thái migration

Một hệ thống điều phối tốt phải cho người vận hành biết ai đang giữ khóa, migration nào đang chạy và database đang ở trạng thái nào.

Thông tin nên theo dõi:

- Database/schema và tên lock.
- Owner ID, execution ID và pipeline run.
- Fencing token hoặc lease expiry nếu có.
- Migration version hiện tại và version mục tiêu.
- Checksum, trạng thái và thời gian từng migration.
- Thời điểm acquire, heartbeat, release và thời gian chờ khóa.
- Số batch backfill đã hoàn tất và checkpoint.
- Lock wait, DDL duration, query latency và replication lag.
- Exit code, lỗi và hành động phục hồi.

Các metric hữu ích gồm:

| Metric | Mục đích |
|---|---|
| Migration lock wait duration | Phát hiện nhiều runner tranh quyền hoặc khóa bị giữ lâu |
| Active migration count | Xác minh không có nhiều runner cùng scope |
| Migration execution duration | Phát hiện bước chuyển đổi chậm bất thường |
| Migration failure count | Theo dõi lỗi theo version và môi trường |
| Backfill progress | Đo số bản ghi/partition đã xử lý |
| Lease renewal failures | Phát hiện runner có nguy cơ mất quyền |
| Database lock wait / replication lag | Đánh giá tác động lên workload đang chạy |

Không ghi connection string, credential hoặc dữ liệu nhạy cảm vào log. Log nên có correlation ID và execution ID để nối sự kiện pipeline, database và orchestrator.

## 14. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| Hai replica cùng chạy DDL | Migration được gọi trong startup mà không có khóa dùng chung | Kiểm tra startup hook và lock scope |
| Hai pipeline chạy migration cùng lúc | Pipeline concurrency không được serialize hoặc khóa không dùng chung | Kiểm tra environment lock và database lock |
| Unique constraint lỗi ở migration ledger | Hai runner cùng vượt qua bước kiểm tra version | Dừng runner, xác minh DDL và ledger, bổ sung atomic lock |
| Job chờ khóa quá lâu | Runner khác còn hoạt động hoặc stale lock chưa được xử lý | Kiểm tra owner, session, lease và heartbeat |
| Migration bị chạy lại sau crash | DDL đã hoàn tất nhưng ledger chưa ghi | Đối chiếu schema thực tế trước khi retry |
| Pipeline báo lỗi nhưng schema đã đổi | Job chết sau commit hoặc DDL non-transactional | Kiểm tra version, checksum và trạng thái từng bước |
| Backfill ghi trùng hoặc bỏ sót | Checkpoint và dữ liệu không commit nhất quán | Đối soát batch, thiết kế idempotency và checkpoint |
| Replica mới Ready trước migration | Readiness chỉ kiểm tra process, không kiểm tra schema compatibility | Thêm migration gate và schema check |
| Runner cũ tiếp tục ghi sau khi mất lease | Thiếu fencing hoặc kiểm tra ownership | Chặn stale owner và xác minh token |
| Migration gây tải lớn | Batch quá lớn, DDL lock hoặc thiếu throttling | Giảm batch, giới hạn tốc độ và chọn cửa sổ phù hợp |

Khi gặp lỗi, hãy giữ log và trạng thái lock. Không xóa bảng lịch sử, sửa checksum hoặc đánh dấu migration thành công thủ công nếu chưa có bằng chứng database đã đạt trạng thái mong muốn. Nếu cần can thiệp thủ công, ghi rõ người thực hiện, câu lệnh, phạm vi và kết quả xác minh.

## 15. Ví dụ: chỉ một runner thay đổi schema Orders

Giả sử Orders API có 8 replica và cần thêm cột `delivery_zone` vào bảng `orders`. Nếu mỗi replica chạy migration trong startup, có thể có 8 tiến trình cùng thử thêm cột.

Quy trình điều phối:

1. Build artifact và migration `V042__add_delivery_zone` với checksum cố định.
2. Pipeline tạo một migration job riêng, mang execution ID duy nhất.
3. Job lấy khóa `schema:orders-db:public` bằng thao tác atomic.
4. Job đọc ledger; nếu V042 đã hoàn tất và checksum khớp thì không chạy lại.
5. Nếu chưa áp dụng, job xác minh cột chưa tồn tại và prerequisite đạt.
6. Job thực hiện DDL theo semantics của database, ghi ledger sau khi xác minh.
7. Job đọc lại schema, xác nhận cột và trạng thái migration.
8. Job nhả khóa và báo thành công.
9. Pipeline triển khai 8 replica mới. Mỗi replica chỉ kiểm tra schema tối thiểu cần thiết rồi mới Ready.
10. Smoke test tạo đơn thử và xác minh dữ liệu.

Nếu hai pipeline cùng khởi chạy, chỉ một job lấy được khóa. Job còn lại chờ trong giới hạn đã định hoặc thoát với trạng thái “migration đang được thực thi”. Nếu runner đầu tiên mất kết nối giữa DDL và ghi ledger, pipeline không tự chạy lại mù quáng; bước phục hồi phải đối chiếu schema thực tế và lịch sử trước khi tiếp tục.

Nếu đây là backfill hàng triệu đơn hàng, nên tách thành một job riêng có batch, checkpoint, throttling và khả năng resume. Không giữ một DDL lock hoặc transaction khổng lồ trong suốt thời gian backfill nếu database không cần và kiến trúc có thể chia nhỏ an toàn.

## 16. Checklist điều phối migration

Trước khi triển khai thay đổi dữ liệu, hãy xác nhận:

- [ ] Migration được tách khỏi startup của từng replica hoặc có khóa toàn cục dùng chung.
- [ ] Pipeline, job và thao tác thủ công đều tuân theo cùng protocol điều phối.
- [ ] Phạm vi khóa khớp database/schema hoặc migration stream cần bảo vệ.
- [ ] Acquire lock là thao tác nguyên tử, có owner ID và timeout chờ.
- [ ] Lease/heartbeat/fencing được xử lý nếu dùng khóa có thời hạn.
- [ ] Migration ledger lưu version, checksum và execution metadata.
- [ ] Runner kiểm tra ledger sau khi giành khóa, trước khi thực thi.
- [ ] Transactional và non-transactional migration có kế hoạch phục hồi riêng.
- [ ] Backfill có batch, checkpoint, idempotency hoặc partition claim rõ ràng.
- [ ] Crash recovery xác minh schema thực tế trước khi retry.
- [ ] Replica ứng dụng chỉ nhận traffic khi schema tương thích.
- [ ] Nhiều pipeline hoặc region không thể cùng thay đổi một schema ngoài kiểm soát.
- [ ] Log, metric và audit cho biết owner, migration state và tiến độ.
- [ ] Có runbook xử lý stale lock, migration dở dang và can thiệp thủ công.
- [ ] Sau migration đã đối soát schema, dữ liệu và hành vi ứng dụng.

Điều phối migration không chỉ là giới hạn số Pod hoặc đặt một cờ trong pipeline. Cần một cơ chế giành quyền nguyên tử dùng chung cho mọi runner, một ledger xác định trạng thái đã áp dụng và một quy trình phục hồi khi tiến trình dừng ở giữa bước chuyển đổi. Khi migration được chạy như một tác vụ có owner, checkpoint và bằng chứng rõ ràng, các replica ứng dụng có thể khởi động độc lập mà không tranh nhau thay đổi schema, còn đội vận hành có thể xử lý lỗi mà không vô tình chạy lại một thay đổi dữ liệu chưa được xác minh.

