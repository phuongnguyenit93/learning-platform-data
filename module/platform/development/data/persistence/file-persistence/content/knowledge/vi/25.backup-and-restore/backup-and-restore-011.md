# Quản lý thời hạn lưu và quyền truy cập bản sao lưu

Bản sao lưu là một phần của hệ thống lưu trữ bền vững, không phải chỉ là một file được chép sang thư mục khác. Backup có thể chứa toàn bộ dữ liệu nghiệp vụ, thông tin cá nhân, khóa định danh hoặc dữ liệu đã xóa khỏi hệ thống chính. Nếu giữ backup quá lâu, tổ chức có thể vi phạm chính sách lưu trữ và tăng phạm vi rò rỉ dữ liệu. Nếu xóa quá sớm, thiếu một thế hệ hoặc xóa nhầm bản nền của chuỗi incremental, khả năng phục hồi sẽ suy giảm. Nếu cấp quyền quá rộng, kẻ tấn công có thể đọc, sửa hoặc xóa mọi bản sao cùng lúc.

Vì vậy, quản lý backup cần kết hợp hai trục:

- **Retention:** bản sao nào phải được giữ, giữ đến khi nào, khi nào được phép hết hạn và xóa như thế nào.
- **Access control:** ai hoặc service nào được tạo, liệt kê, đọc, xác minh, phục hồi, khóa giữ lại và xóa bản sao.

Trong module DATA_PERSISTENCE_FILE_PERSISTENCE, các quyết định này cần được triển khai nhất quán với Path, Files, cấu trúc thư mục, manifest, checksum, atomic publish và quy trình khôi phục. Một backup chỉ có giá trị khi vừa được giữ đúng thời hạn, vừa được bảo vệ khỏi truy cập trái phép, vừa có thể đọc và restore khi cần.

## 1. Mục tiêu và mô hình đe dọa

Backup thường chứa tập dữ liệu lớn, có lịch sử và có thể giữ những thông tin không còn xuất hiện trong hệ thống live. Hãy coi backup, manifest, catalog, snapshot và file staging là tài sản nhạy cảm.

Các rủi ro chính:

- **Lộ dữ liệu:** người dùng ứng dụng, tài khoản vận hành hoặc process khác đọc được file backup ngoài phạm vi nhiệm vụ.
- **Sửa dữ liệu:** attacker thay nội dung backup, manifest, checksum hoặc thời gian hết hạn.
- **Xóa sớm:** lỗi retention job hoặc quyền xóa quá rộng khiến mất recovery point cần thiết.
- **Giữ quá lâu:** backup hết hạn vẫn tồn tại trong thư mục, replica, media offline hoặc catalog.
- **Xóa sai thứ tự:** xóa full backup khi incremental backup còn phụ thuộc vào nó.
- **Ransomware:** cùng một tài khoản có quyền ghi dữ liệu live và xóa backup.
- **Lạm dụng restore:** restore một backup vào live store mà không xác minh nguồn, integrity, quyền phê duyệt hoặc đích ghi.
- **Mất khóa:** backup còn nguyên nhưng key mã hóa đã bị xóa hoặc không còn quyền truy cập.
- **Sai lệch metadata:** đồng hồ, timezone hoặc manifest sai làm retention tính sai.
- **Rò rỉ qua bản tạm:** file giải mã, file tải xuống và staging không được dọn hoặc bảo vệ như backup chính.

Mục tiêu không chỉ là giữ đủ số bản sao. Một thiết kế tốt cần bảo đảm:

1. Mỗi backup có danh tính, thời điểm tạo, phạm vi dữ liệu, trạng thái integrity và chính sách retention rõ ràng.
2. Retention được tính bằng thời gian chuẩn, có xét dependency, legal hold và yêu cầu phục hồi.
3. Chỉ identity được cấp quyền mới thực hiện từng hành động cụ thể.
4. Tài khoản có quyền tạo backup không mặc nhiên có quyền xóa backup.
5. Dữ liệu, manifest và audit log không thể bị sửa cùng lúc bởi một identity thông thường.
6. Hết hạn không đồng nghĩa xóa ngay nếu bản sao còn là dependency hoặc đang bị hold.
7. Mọi quyết định giữ, khóa, restore và xóa đều có thể kiểm toán và phục hồi sau crash.

## 2. Phân biệt retention, lifecycle và access control

Ba khái niệm thường bị trộn lẫn nhưng giải quyết vấn đề khác nhau.

| Khái niệm | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| Retention policy | Dữ liệu phải được giữ bao lâu? | Giữ backup hàng ngày 35 ngày |
| Lifecycle | Backup đang ở giai đoạn nào và được chuyển trạng thái ra sao? | Tạo → xác minh → active → expired → pending deletion → deleted |
| Access control | Ai được làm gì với backup? | Backup writer được tạo, restore operator được đọc và restore, retention service được xóa |

Retention không phải là quyền truy cập. Một backup còn trong thời hạn lưu vẫn có thể bị cấm đọc bởi người dùng không có nhiệm vụ. Ngược lại, người có quyền đọc backup không được phép tự ý gia hạn hoặc xóa backup.

Lifecycle cũng không phải chỉ là đổi tên file. Trạng thái phải được ghi trong manifest/catalog bền vững và cập nhật bằng protocol có thể phục hồi. Nếu process crash giữa lúc đánh dấu hết hạn và xóa file, lần chạy sau phải biết thao tác đang dở và tiếp tục an toàn.

### Các mốc thời gian cần phân biệt

- createdAt: thời điểm backup được tạo và hoàn tất.
- verifiedAt: thời điểm integrity check gần nhất thành công.
- expiresAt: thời điểm backup đủ điều kiện được xem xét hết hạn.
- holdUntil hoặc legal hold: mốc/nguyên nhân tạm ngăn xóa.
- deletedAt: thời điểm hệ thống xác nhận đã xóa logical object và các thành phần do mình quản lý.
- lastRestoredAt: thời điểm backup được dùng để restore gần nhất.

Không dùng lastAccessedAt để tự động kéo dài retention nếu policy không quy định. Một thao tác liệt kê hoặc đọc backup không nên âm thầm gia hạn thời hạn lưu. Nếu cần “sliding retention”, phải đặt tên và quy định rõ vì nó có thể khiến dữ liệu tồn tại vô thời hạn.

## 3. Thiết kế retention policy

Retention policy phải xuất phát từ yêu cầu nghiệp vụ, pháp lý, bảo mật và khôi phục. Không chọn thời hạn chỉ vì thuận tiện cho cron job hoặc dung lượng hiện có.

### 3.1. Xác định phạm vi và mục tiêu phục hồi

Với mỗi loại dữ liệu hoặc nhóm tenant, xác định:

- Dữ liệu nào được backup: toàn bộ store, namespace, tenant, object hay metadata.
- Tần suất tạo backup: liên tục, hàng giờ, hàng ngày, hàng tuần.
- Recovery Point Objective (RPO): mức mất dữ liệu tối đa chấp nhận được.
- Recovery Time Objective (RTO): thời gian mục tiêu để hoàn tất restore.
- Số bản sao tối thiểu và thời gian lưu tối thiểu.
- Vị trí lưu: cùng host, volume riêng, host khác, vùng khác hoặc offline.
- Mức phân loại dữ liệu và yêu cầu mã hóa.
- Quy tắc legal hold, điều tra sự cố hoặc yêu cầu xóa dữ liệu.
- Người sở hữu policy và người phê duyệt ngoại lệ.

RPO/RTO ảnh hưởng đến lịch backup và cấu trúc full/incremental; retention ảnh hưởng đến thời gian có thể quay lại một recovery point. Không nhầm “giữ 30 ngày” với “có thể restore mọi thời điểm trong 30 ngày”: nếu chỉ tạo backup mỗi tuần thì không có recovery point hàng ngày.

### 3.2. Ví dụ chính sách theo lớp

Bảng sau chỉ minh họa cách mô hình hóa. Thời hạn thực tế phải được tổ chức phê duyệt theo loại dữ liệu và quy định áp dụng.

| Lớp backup | Lịch tạo | Retention minh họa | Mục đích |
|---|---|---:|---|
| Hourly incremental | Mỗi giờ | 48 giờ | Khôi phục thay đổi gần đây |
| Daily backup | Mỗi ngày | 35 ngày | Phục hồi vận hành thường ngày |
| Weekly full | Mỗi tuần | 12 tuần | Phục hồi theo tuần |
| Monthly archive | Mỗi tháng | 12 tháng | Kiểm tra và phục hồi dài hạn |
| Incident snapshot | Khi có sự cố | Theo incident/legal hold | Điều tra và bằng chứng |

Có thể áp dụng mô hình GFS (Grandfather-Father-Son): giữ một số bản theo giờ/ngày, một số bản theo tuần và một số bản theo tháng. Điều quan trọng là mỗi lớp có policy và owner rõ, không chỉ dựa vào tên thư mục daily, weekly, monthly.

### 3.3. Retention phải xét dependency

Backup incremental thường chỉ lưu phần thay đổi kể từ backup khác. Nếu incremental I3 cần full backup F1 và incremental I1, I2, không thể xóa F1 chỉ vì tuổi của nó đã vượt retention riêng.

Có hai cách thiết kế:

1. **Backup set tự chứa:** mỗi generation có đủ dữ liệu để restore độc lập. Retention và xóa đơn giản hơn, nhưng tốn dung lượng.
2. **Backup chain có dependency:** manifest ghi rõ base generation và các parent. Retention phải tính toàn bộ dependency closure trước khi xóa.

Ví dụ:

~~~text
F1 (full)
 |
 +--> I1
       |
       +--> I2
             |
             +--> I3

F2 (full) ---> I4 ---> I5
~~~

Nếu cần giữ I3, phải giữ mọi ancestor cần thiết để dựng lại trạng thái đó. Khi một generation hết hạn, chỉ được xóa khi không còn generation hợp lệ nào phụ thuộc vào nó, hoặc sau khi đã tạo và xác minh một backup set thay thế độc lập.

Không suy dependency từ tên file hay thứ tự timestamp. Ghi parent ID, generation ID, backup set ID và format version trong manifest.

### 3.4. Retention có thể khác nhau theo dữ liệu

Một file store có thể chứa nhiều loại dữ liệu với yêu cầu khác nhau. Ví dụ:

- Object nghiệp vụ: retention theo hợp đồng hoặc policy dữ liệu.
- Audit log: retention riêng, có thể dài hơn object gốc.
- Cache/index có thể tái tạo: thời hạn ngắn hơn.
- Key metadata: phải tồn tại ít nhất trong thời gian backup được giữ.
- Backup staging: giữ ngắn và cleanup sau khi operation kết thúc.
- Incident snapshot: không xóa cho đến khi người có thẩm quyền giải phóng hold.

Không gộp tất cả vào một biến retentionDays. Hãy xác định policy theo backupType, data classification, tenant và jurisdiction nếu nghiệp vụ cần.

## 4. Tính thời hạn lưu chính xác

### 4.1. Dùng Instant và Clock, không dùng chuỗi ngày giờ tùy ý

Trong Java, dùng Instant để lưu mốc thời gian tuyệt đối và Clock để kiểm thử logic phụ thuộc thời gian. Không dùng LocalDateTime cho expiresAt vì giá trị đó không có timezone/offset và có thể mơ hồ khi chuyển giờ mùa hè.

Ví dụ:

~~~java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;

static Instant calculateExpiry(
        Instant completedAt,
        Duration retention,
        Clock clock) {

    if (completedAt == null
            || retention == null
            || retention.isNegative()
            || retention.isZero()) {
        throw new IllegalArgumentException("Retention không hợp lệ");
    }

    Instant now = clock.instant();
    if (completedAt.isAfter(now)) {
        throw new IllegalArgumentException(
            "Thời điểm hoàn tất nằm trong tương lai"
        );
    }

    return completedAt.plus(retention);
}
~~~

Trong ứng dụng thật, createdAt nên được ghi khi backup generation đã hoàn tất và được xác minh, không phải lúc job vừa bắt đầu. Nếu backup mất nhiều giờ để tạo, lấy thời điểm bắt đầu có thể làm bản sao vừa hoàn thành đã gần hết hạn.

Nếu policy quy định thời hạn theo ngày lịch, cần xác định timezone chính thức của tổ chức và quy tắc chuyển ngày. Nếu policy theo khoảng thời gian chính xác, dùng Duration và Instant. Không trộn “30 ngày” với “đến cuối tháng” nếu chưa định nghĩa rõ.

### 4.2. Giới hạn tối thiểu và số lượng recovery point

Retention theo tuổi cần kết hợp với số lượng tối thiểu. Ví dụ policy có thể yêu cầu giữ ít nhất 7 daily backups và tối thiểu 35 ngày. Khi lịch backup bị gián đoạn, điều kiện số lượng có thể giữ bản cũ lâu hơn.

Không xóa bản sao mới nhất hoặc bản sao duy nhất đã được xác minh chỉ vì timestamp của một file khác mới hơn. Hãy đánh giá trên tập backup hợp lệ, đã verify, đúng tenant/store và có thể restore.

### 4.3. Legal hold và ngoại lệ

Legal hold, incident hold hoặc preservation request phải được biểu diễn thành record riêng, có:

- hold ID duy nhất.
- đối tượng hoặc phạm vi backup được giữ.
- người/role đã áp dụng hold.
- lý do và ticket/case tham chiếu.
- createdAt và người phê duyệt.
- releasedAt, người giải phóng và lý do.
- chữ ký hoặc audit event chống sửa nếu hệ thống yêu cầu.

Hold đang hiệu lực luôn thắng điều kiện hết hạn thông thường. Không cho retention job tự giải phóng hold vì backup đã quá cũ. Việc release cần một quyền riêng và phải được audit.

### 4.4. Quy tắc quyết định retention

Một backup chỉ đủ điều kiện xóa khi tất cả điều kiện đều đúng:

1. Đã qua expiresAt theo policy đang áp dụng.
2. Không có legal hold hoặc incident hold còn hiệu lực.
3. Không phải bản sao duy nhất đáp ứng minCopies/minRecoveryPoints.
4. Không phải ancestor của backup chain còn được giữ.
5. Đã có replacement nếu policy yêu cầu chuyển đổi full/incremental.
6. Không đang được restore, verify hoặc export.
7. Manifest, catalog và trạng thái deletion đều nhất quán.
8. Delete operation đã được retention service có thẩm quyền claim.

Nếu bất kỳ điều kiện nào không rõ, giữ lại và tạo cảnh báo để người có thẩm quyền xem xét. Retention engine nên fail closed: thiếu metadata hoặc lỗi đọc catalog không phải lý do để xóa.

## 5. Mô hình metadata và lifecycle của backup

Mỗi generation cần manifest có schema version và danh tính ổn định. Không dùng filename làm nguồn sự thật duy nhất.

Ví dụ manifest:

~~~java
import java.time.Instant;
import java.util.List;
import java.util.Set;

enum BackupType {
    FULL,
    INCREMENTAL,
    SNAPSHOT,
    ARCHIVE
}

enum BackupState {
    CREATING,
    VERIFYING,
    ACTIVE,
    EXPIRED,
    DELETE_PENDING,
    DELETED,
    QUARANTINED
}

record BackupManifest(
    int schemaVersion,
    String generationId,
    String backupSetId,
    String storeId,
    String tenantId,
    BackupType backupType,
    List<String> parentGenerationIds,
    Instant createdAt,
    Instant expiresAt,
    String retentionPolicyId,
    int retentionPolicyVersion,
    BackupState state,
    String contentDigest,
    String encryptionKeyId,
    String encryptionAlgorithm,
    Set<String> holdIds
) {
    BackupManifest {
        if (schemaVersion <= 0
                || generationId == null || generationId.isBlank()
                || backupSetId == null || backupSetId.isBlank()
                || storeId == null || storeId.isBlank()
                || tenantId == null || tenantId.isBlank()
                || backupType == null
                || createdAt == null
                || expiresAt == null
                || !expiresAt.isAfter(createdAt)
                || retentionPolicyId == null
                || retentionPolicyId.isBlank()
                || retentionPolicyVersion <= 0
                || state == null
                || contentDigest == null || contentDigest.isBlank()
                || parentGenerationIds == null
                || holdIds == null
                || (encryptionKeyId != null && encryptionKeyId.isBlank())
                || (encryptionAlgorithm != null && encryptionAlgorithm.isBlank())
                || ((encryptionKeyId == null) != (encryptionAlgorithm == null))) {
            throw new IllegalArgumentException("Backup manifest không hợp lệ");
        }

        if (parentGenerationIds.stream().anyMatch(id -> id == null || id.isBlank())
                || holdIds.stream().anyMatch(id -> id == null || id.isBlank())
                || new java.util.HashSet<>(parentGenerationIds).size()
                    != parentGenerationIds.size()
                || parentGenerationIds.contains(generationId)) {
            throw new IllegalArgumentException(
                "Backup manifest chứa reference không hợp lệ"
            );
        }
        parentGenerationIds = List.copyOf(parentGenerationIds);
        holdIds = Set.copyOf(holdIds);

        if (backupType == BackupType.FULL
                && !parentGenerationIds.isEmpty()) {
            throw new IllegalArgumentException(
                "Full backup không được có parent"
            );
        }
        if (backupType == BackupType.INCREMENTAL
                && parentGenerationIds.isEmpty()) {
            throw new IllegalArgumentException(
                "Incremental backup phải khai báo parent"
            );
        }
    }
}
~~~

Đây là ví dụ schema ở tầng ứng dụng; parser thực tế vẫn phải giới hạn kích thước manifest, số parent, số hold ID và độ dài từng chuỗi trước khi tạo object. Không deserialize một file không tin cậy thành object graph lớn chỉ vì JSON/YAML có vẻ hợp lệ.

Manifest nên được lưu cùng checksum hoặc chữ ký xác thực. Nếu attacker có thể sửa cả file manifest và checksum bên cạnh nó, checksum đơn thuần không bảo vệ được metadata. Dùng MAC/chữ ký với key được giữ tách biệt hoặc catalog có integrity protection. Không lưu secret key trong chính backup mà key đó cần giải mã.

### 5.1. Lifecycle state machine

~~~mermaid
stateDiagram-v2
    [*] --> CREATING
    CREATING --> VERIFYING: dữ liệu đã ghi xong
    VERIFYING --> ACTIVE: checksum và manifest hợp lệ
    VERIFYING --> QUARANTINED: verify thất bại
    ACTIVE --> EXPIRED: qua expiresAt
    EXPIRED --> ACTIVE: policy gia hạn được phê duyệt
    EXPIRED --> DELETE_PENDING: đủ điều kiện xóa
    DELETE_PENDING --> DELETED: xóa và xác nhận
    DELETE_PENDING --> EXPIRED: hold/dependency mới xuất hiện trước tombstone
    QUARANTINED --> ACTIVE: kiểm tra và phê duyệt
~~~

Một transition cần kiểm tra trạng thái hiện tại và điều kiện hợp lệ. Không cho phép tùy ý đổi DELETED về ACTIVE; nếu cần giữ lại sau khi đã xóa, phải tạo generation mới từ nguồn hợp lệ. Không đổi QUARANTINED sang ACTIVE chỉ vì checksum file manifest hợp lệ; cần xác minh nội dung và nguồn.

### 5.2. Retention decision là quyết định, không phải thao tác xóa

Tách hàm đánh giá khỏi hàm xóa để có thể chạy dry-run, kiểm thử và phê duyệt:

~~~java
import java.time.Instant;
import java.util.List;

record RetentionDecision(
    boolean eligibleForDeletion,
    Instant evaluatedAt,
    List<String> reasons
) {}

static RetentionDecision evaluateRetention(
        BackupManifest backup,
        Instant now,
        Instant eligibleAt,
        boolean activeHold,
        boolean requiredByRetainedBackup,
        boolean restoreInProgress,
        boolean minimumRecoveryPointsSatisfied) {

    if (now == null || eligibleAt == null) {
        throw new IllegalArgumentException("Thiếu thời điểm đánh giá retention");
    }

    var reasons = new java.util.ArrayList<String>();

    if (backup.state() != BackupState.ACTIVE
            && backup.state() != BackupState.EXPIRED) {
        reasons.add("Trạng thái không cho phép xét xóa");
    }
    if (now.isBefore(eligibleAt)) {
        reasons.add("Chưa qua expiresAt và deletion grace period");
    }
    if (activeHold) {
        reasons.add("Đang có legal/incident hold");
    }
    if (requiredByRetainedBackup) {
        reasons.add("Là dependency của backup còn được giữ");
    }
    if (restoreInProgress) {
        reasons.add("Đang được sử dụng cho restore");
    }
    if (!minimumRecoveryPointsSatisfied) {
        reasons.add("Chưa đáp ứng số recovery point tối thiểu");
    }

    boolean eligible = reasons.isEmpty();
    return new RetentionDecision(
        eligible,
        now,
        List.copyOf(reasons)
    );
}
~~~

Trong ví dụ, backup hết hạn nhưng state vẫn ACTIVE có thể được xét. Hàm không tự sửa manifest và không xóa file. Caller phải đọc catalog đáng tin cậy, xác minh trạng thái mới nhất và ghi decision/audit event. Khi decision được lưu lâu trước lúc xóa, cần đánh giá lại vì hold, dependency hoặc restore có thể phát sinh trong khoảng thời gian đó.

## 6. Tổ chức thư mục backup và ranh giới tin cậy

Một cấu trúc có thể tách theo store, tenant và generation:

~~~text
backup-root/
  tenant-<opaque-id>/
    store-<opaque-id>/
      generations/
        <generation-id>/
          manifest.json
          data/
          checksums/
      catalog/
        current-index
      staging/
        <operation-id>/
      quarantine/
      audit/
~~~

Nguyên tắc:

- ID thư mục nên là ID do ứng dụng sinh, không dùng tên tenant do người dùng nhập.
- Manifest ghi backupSetId, generationId, parent IDs, policy version và digest.
- Staging không được expose qua API đọc backup.
- Quarantine tách khỏi generation hợp lệ và chỉ role có thẩm quyền được đọc.
- Audit log đặt ở vùng mà backup writer và retention worker không thể tùy tiện sửa.
- Catalog có thể được rebuild từ manifest đã xác minh nhưng không được tin filename để xác định danh tính.
- Không đặt backup, staging và live data dưới cùng một quyền ghi rộng nếu có thể tách filesystem identity.

Không giả định việc đặt file trong thư mục con đã tạo ra ranh giới bảo mật. Quyền truy cập được quyết định bởi owner, group, ACL, process identity, mount options và quyền của parent directories.

### 6.1. Staging và publish

Backup phải được tạo trong staging riêng, xác minh xong mới chuyển sang generation active:

~~~text
source snapshot
      |
      v
private staging generation
      |
      +--> write data + manifest
      |
      +--> compute digest / verify
      |
      +--> force data and metadata
      |
      v
publish immutable generation
      |
      +--> update catalog
      |
      v
ACTIVE
~~~

Dùng tên generation duy nhất và không tái sử dụng. Khi có thể, staging và destination nằm trên cùng filesystem để atomic move khả dụng; nếu không, phải thiết kế copy-and-verify protocol. Sau publish, không sửa nội dung generation tại chỗ; thay đổi retention hoặc hold nên là metadata/catalog event riêng có audit.

## 7. Thiết kế quyền truy cập theo least privilege

Không nên có một tài khoản backup-admin làm mọi việc. Chia quyền theo nhiệm vụ, cấp quyền tối thiểu và tách các thao tác nguy hiểm.

### 7.1. Ma trận vai trò

| Identity/role | Được phép | Không mặc nhiên được phép |
|---|---|---|
| Backup writer | Đọc snapshot nguồn; tạo staging; ghi generation mới | Xóa generation active; đọc backup của tenant khác |
| Backup verifier | Đọc generation; kiểm tra digest/manifest; ghi verification result | Sửa nội dung backup; xóa backup |
| Restore operator | Chọn backup đã xác minh; đọc/decrypt; ghi restore staging | Thay đổi retention; xóa backup; đọc tenant ngoài phạm vi |
| Retention service | Đọc policy/catalog; đánh dấu hết hạn; xóa bản đủ điều kiện | Decrypt nội dung; tự release legal hold |
| Key service / KMS identity | Thực hiện encrypt/decrypt theo key policy | Liệt kê hoặc tải toàn bộ backup nếu không cần |
| Audit reviewer | Đọc audit event và báo cáo | Sửa log, thay đổi backup hoặc policy |
| Storage administrator | Quản trị volume, ACL, quota, replica | Mặc nhiên giải mã nội dung backup |
| Break-glass operator | Quyền khẩn cấp có thời hạn và được phê duyệt | Quyền thường trực không giới hạn |

Role chỉ là cách nhóm quyền. Khi thực thi, vẫn phải kiểm tra scope: tenant, store, backup generation, loại hành động và trạng thái hiện tại. Một restore operator của tenant A không được dùng cùng role để đọc tenant B.

### 7.2. Tách quyền tạo, đọc, xóa và quản lý khóa

Bốn hành động này có rủi ro khác nhau:

- **Create:** cho phép ghi bản mới nhưng không cần xóa bản cũ.
- **Read:** cho phép lấy nội dung backup; cần kiểm soát chặt vì đây là dữ liệu lịch sử.
- **Delete:** có thể phá hủy khả năng phục hồi; nên thuộc identity riêng và cần policy decision.
- **Decrypt:** có thể biến ciphertext thành dữ liệu nhạy cảm; tách khỏi quyền liệt kê hoặc quản trị storage.

Nếu backup writer có thể ghi nhưng không xóa, ransomware chiếm writer sẽ khó phá các generation đã được publish. Nếu retention worker có thể xóa nhưng không decrypt, blast radius khi credential bị lộ được giảm. KMS key policy cũng cần tách quyền dùng key khỏi quyền quản trị/xóa key.

### 7.3. Phê duyệt kép và break-glass

Các thao tác nên cân nhắc approval riêng:

- Xóa hàng loạt hoặc xóa generation chưa đến hạn.
- Release legal hold.
- Giảm retention hoặc thay đổi policy áp dụng cho nhiều tenant.
- Export backup ra ngoài môi trường được quản lý.
- Restore vào production hoặc ghi đè dữ liệu hiện tại.
- Xóa encryption key hoặc thay đổi key policy.
- Cấp quyền break-glass.

Dùng separation of duties: người yêu cầu không phải người phê duyệt cuối cùng. Break-glass cần lý do, ticket/incident ID, MFA, thời hạn ngắn, giới hạn scope và audit event không thể bị chính tài khoản khẩn cấp xóa. Khi hết thời hạn, quyền phải tự thu hồi.

## 8. Bảo vệ bằng quyền filesystem trong Java

Filesystem ACL/permission là lớp bảo vệ quan trọng, nhưng không thay thế authorization của ứng dụng. Nếu mọi request chạy dưới cùng một service account, OS nhìn thấy cùng một identity; ứng dụng vẫn phải xác thực người gọi và kiểm tra tenant/action trước khi mở file.

### 8.1. Tạo thư mục riêng tư với POSIX permissions

Trên filesystem hỗ trợ POSIX, có thể tạo directory với quyền chỉ owner được truy cập:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.attribute.PosixFilePermissions;

static Path createPrivateDirectory(Path parent, String name)
        throws IOException {

    Path directory = parent.resolve(name);

    return Files.createDirectory(
        directory,
        PosixFilePermissions.asFileAttribute(
            PosixFilePermissions.fromString("rwx------")
        )
    );
}
~~~

Đây là ví dụ cho một directory mới, tên đã được ứng dụng sinh và parent đã được bảo vệ. Không tạo thư mục với quyền rộng rồi mới thu hẹp sau đó, vì trong khoảng thời gian giữa hai bước process khác có thể truy cập. Nếu provider không hỗ trợ POSIX attributes, không giả định lời gọi trên sẽ hoạt động; dùng ACL hoặc cấu hình quyền ở tầng hệ điều hành.

Đối với file mới, áp dụng quyền owner-only ngay lúc tạo nếu provider hỗ trợ. Ví dụ:

~~~java
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.attribute.PosixFilePermissions;

static Path createPrivateFile(Path directory, String fileName)
        throws IOException {

    Path target = directory.resolve(fileName);

    return Files.createFile(
        target,
        PosixFilePermissions.asFileAttribute(
            PosixFilePermissions.fromString("rw-------")
        )
    );
}
~~~

Tên file cần là ID do ứng dụng tạo, không lấy trực tiếp từ user. Dùng CREATE_NEW hoặc createFile để không ghi đè object đã tồn tại.

### 8.2. Đọc và đặt POSIX permissions

Có thể kiểm tra permission hiện tại bằng PosixFileAttributeView, nhưng việc kiểm tra trước không thay thế việc mở file an toàn:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.nio.file.attribute.PosixFileAttributeView;
import java.nio.file.attribute.PosixFilePermissions;
import java.nio.file.attribute.BasicFileAttributes;

static void requireOwnerOnly(Path path) throws IOException {
    var view = Files.getFileAttributeView(
        path,
        PosixFileAttributeView.class,
        LinkOption.NOFOLLOW_LINKS
    );

    if (view == null) {
        throw new IOException("Filesystem không hỗ trợ POSIX attributes");
    }

    var attrs = view.readAttributes();
    var permissions = attrs.permissions();
    BasicFileAttributes basic = Files.readAttributes(
        path,
        BasicFileAttributes.class,
        LinkOption.NOFOLLOW_LINKS
    );
    var expected = basic.isDirectory()
        ? PosixFilePermissions.fromString("rwx------")
        : PosixFilePermissions.fromString("rw-------");

    if (!basic.isDirectory() && !basic.isRegularFile()) {
        throw new IOException("Backup path không phải file hoặc directory thường");
    }
    if (!permissions.equals(expected)) {
        throw new IOException("Backup path có quyền quá rộng");
    }
}
~~~

Hàm trên minh họa kiểm tra; production cần phân biệt file với directory để dùng permission set phù hợp, xác minh owner/group, và xử lý quyền của tất cả parent directories. Kiểm tra permission rồi mở path vẫn có thể gặp TOCTOU nếu attacker có quyền thay path. Hãy giữ backup root và parent directory dưới quyền của service account đáng tin cậy, không cho user không tin cậy ghi vào đó.

### 8.3. ACL trên Windows hoặc filesystem hỗ trợ ACL

Java NIO cung cấp AclFileAttributeView để đọc và đặt ACL trên provider hỗ trợ. Có thể tạo một policy chỉ cho service identity được phép đọc/ghi backup, và không kế thừa quyền không mong muốn từ parent directory.

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.nio.file.attribute.AclFileAttributeView;

static void requireAclSupport(Path path) throws IOException {
    AclFileAttributeView view = Files.getFileAttributeView(
        path,
        AclFileAttributeView.class,
        LinkOption.NOFOLLOW_LINKS
    );

    if (view == null) {
        throw new IOException("Filesystem không hỗ trợ ACL view");
    }

    // Đọc ACL và so sánh với allowlist principal/permission của deployment.
    var acl = view.getAcl();
    if (acl.isEmpty()) {
        throw new IOException("ACL rỗng hoặc chưa được cấu hình");
    }
}
~~~

Đoạn code không tự đặt một ACL hoàn chỉnh vì principal, quyền directory/file và inheritance phụ thuộc deployment. Trước khi bật production, cấu hình ACL trên backup root, xác minh quyền kế thừa, rồi kiểm thử bằng các identity thực tế. Không dùng một ACL mẫu có quyền ghi rộng cho Everyone hoặc Authenticated Users.

### 8.4. Quyền của parent directory quan trọng như quyền file

Một file có mode owner-only vẫn có thể bị xóa hoặc thay thế nếu attacker có quyền ghi vào parent directory. Bảo vệ cả cây:

- Backup root: chỉ storage service/admin được thay đổi ACL.
- Generation directory đã publish: writer không có quyền sửa nội dung.
- Staging: chỉ operation owner/service được truy cập.
- Catalog: retention service có thể cập nhật theo protocol; backup writer không sửa tùy ý.
- Audit: append-only hoặc chuyển đến hệ thống log tách biệt.
- Quarantine: chỉ verifier/security role có quyền đọc và xử lý.

Không dùng Files.isReadable, Files.isWritable hoặc Files.isExecutable làm quyết định authorization cuối cùng. Các hàm này phản ánh khả năng truy cập của process hiện tại và có thể thay đổi giữa check và use. Hãy thực hiện authorization trong ứng dụng, sau đó mở file với path/handle được kiểm soát và xử lý lỗi access denied.

## 9. Mã hóa backup và quản lý vòng đời khóa

Quyền filesystem ngăn người không được phép mở file, nhưng không đủ nếu volume bị tháo ra, snapshot bị sao chép hoặc tài khoản storage bị chiếm. Backup nhạy cảm nên được mã hóa ở trạng thái lưu trữ và trong quá trình truyền.

### 9.1. Envelope encryption

Một mô hình phổ biến:

1. Sinh data encryption key (DEK) ngẫu nhiên cho backup generation hoặc backup set.
2. Dùng DEK mã hóa nội dung bằng AEAD đã được phê duyệt.
3. Dùng key encryption key (KEK) trong KMS/HSM để wrap DEK.
4. Lưu ciphertext, nonce, authentication tag, key ID, wrapped DEK và format version trong manifest/envelope.
5. Khi restore, identity được phép yêu cầu KMS unwrap DEK rồi giải mã dữ liệu trong staging.

Không lưu plaintext DEK hoặc KEK trong cùng thư mục backup. Không đưa password, key bytes hay token KMS vào log. Mã hóa không thay thế authorization: người có ciphertext vẫn không được tự ý gọi KMS decrypt.

### 9.2. Tách quyền sử dụng key và quyền quản trị key

KMS policy nên giới hạn:

- Identity nào được encrypt hoặc wrap DEK.
- Identity nào được decrypt hoặc unwrap DEK.
- Key nào được dùng cho tenant/store/generation nào.
- Context/AAD bắt buộc, chẳng hạn backupSetId, tenantId và format version.
- Ai được rotate, disable, schedule deletion hoặc hủy key.
- Điều kiện MFA/approval cho thao tác nhạy cảm.

Không cấp quyền decrypt rộng cho retention worker chỉ để xóa file. Không cho backup writer quyền schedule deletion key. Tách role key administrator khỏi restore operator; một restore request hợp lệ có thể cần cả authorization ứng dụng và authorization KMS.

### 9.3. Key retention phải bao phủ backup retention

Backup còn hạn nhưng key đã bị xóa thì backup không còn khả năng phục hồi. Tính toán key retention theo toàn bộ generation và dependency sử dụng key đó.

- Giữ key ít nhất đến khi tất cả backup được mã hóa bằng key đã hết hạn, không còn hold và không còn dependency.
- Nếu một key dùng chung cho nhiều generation, không xóa key chỉ vì một generation đã hết hạn.
- Khi rotate key, lưu key ID/version cũ trong manifest và duy trì khả năng unwrap theo policy.
- Kiểm thử restore bằng key đã rotate, key bị disable và KMS outage.
- Có quy trình recovery cho KMS/HSM, quyền khẩn cấp và bản sao metadata key theo thiết kế của nhà cung cấp.

Nếu cần crypto-erasure, dùng key scope riêng cho generation hoặc nhóm dữ liệu có thể xóa độc lập. Hủy một key dùng chung có thể làm mất toàn bộ backup liên quan.

### 9.4. Xác thực nội dung và manifest

AEAD bảo vệ tính toàn vẹn ciphertext và AAD. Ngoài ra, manifest nên ràng buộc:

- generation ID, backup set ID, tenant/store ID.
- schema version, cipher suite và KDF/key ID.
- parent generation IDs.
- digest của từng file hoặc chunk và digest tổng.
- createdAt, expiresAt và retention policy version.

Digest không khóa bí mật giúp phát hiện hỏng dữ liệu nhưng không ngăn attacker thay cả data và digest. Với threat model có attacker ghi được catalog, cần MAC/chữ ký hoặc metadata được bảo vệ bởi hệ thống độc lập.

## 10. Immutable, offline và bản sao tách biệt

Một bản backup chỉ ở cùng host hoặc cùng credential domain với dữ liệu live có thể bị xóa cùng lúc khi xảy ra ransomware, lỗi quản trị hoặc sự cố hạ tầng.

### 10.1. Mô hình 3-2-1 và failure domain

Một nguyên tắc tham khảo là có nhiều bản sao, dùng hơn một loại media và có ít nhất một bản ở failure domain khác. Cần kiểm tra độc lập:

- Host và volume có cùng nguồn điện/controller không?
- Backup replica có dùng cùng tài khoản quản trị không?
- Credential của ứng dụng live có thể xóa replica không?
- Snapshot có bị xóa khi xóa volume nguồn không?
- Khu vực/region khác có cùng disaster domain không?
- Bản offline có được kiểm tra đọc và restore định kỳ không?

Số lượng bản sao không có ý nghĩa nếu mọi bản đều chịu cùng một credential hoặc cùng một sự cố.

### 10.2. Immutable/WORM retention

Immutable storage hoặc WORM (Write Once, Read Many) có thể ngăn generation đã publish bị sửa hoặc xóa trước thời điểm lock hết hạn. Tùy hệ thống, lock có thể ở chế độ governance hoặc compliance; khả năng override và quyền bypass phải được đánh giá kỹ.

Khi dùng object lock hoặc immutable filesystem:

- Đặt retention lock khi generation được publish, không đợi đến khi backup cũ.
- Không cho backup writer quyền bypass lock.
- Tách quyền đặt lock, gia hạn lock và xóa sau lock.
- Không giảm retention lock nếu chưa có approval hợp lệ.
- Ghi lại lock mode, lockedUntil và policy version.
- Kiểm tra rằng replica hoặc bản export cũng giữ được thuộc tính immutability nếu yêu cầu.
- Thử nghiệm restore từ bản immutable và thử xác minh hành vi khi credential writer bị chiếm.

Immutable không thay thế backup verification. Một file hỏng được khóa bất biến vẫn là file hỏng; phải xác minh trước khi publish/lock.

### 10.3. Offline và air-gapped copies

Bản offline có thể giảm nguy cơ bị ransomware xóa đồng thời, nhưng tạo thêm vấn đề về catalog, media handling, key availability và kiểm kê. Lưu thông tin media ID, vị trí, ngày tạo, checksum, retention và người nhận bàn giao trong catalog tách biệt. Kiểm soát quy trình đưa media ra/vào vùng lưu, niêm phong, vận chuyển và tiêu hủy.

Không coi “đã ghi ra tape” là hoàn tất cho đến khi có verification phù hợp và có thể đọc lại. Định kỳ lấy mẫu hoặc restore test theo lịch.

## 11. Xóa backup an toàn và có thể phục hồi

Hết hạn là một điều kiện chính sách; xóa là một thao tác phá hủy dữ liệu. Tách hai bước để tránh cron job xóa ngay khi nhìn thấy một timestamp cũ.

### 11.1. Phân biệt logical deletion và physical erasure

- **Logical deletion:** generation bị đánh dấu deleted/tombstoned, không còn xuất hiện trong danh sách backup có thể restore.
- **Physical erasure:** dữ liệu bị loại khỏi storage, replica, cache, media và các bản sao do hệ thống quản lý theo khả năng của nền tảng.
- **Crypto-erasure:** hủy key cần thiết để giải mã, khi key scope cho phép xóa riêng và policy cho phép.

Files.deleteIfExists chỉ xóa directory entry theo semantics của filesystem. Nó không bảo đảm block đã bị ghi đè hoặc mọi snapshot/replica đã mất. Trên SSD, copy-on-write filesystem, snapshot volume và object storage versioning, “xóa file” không đồng nghĩa dữ liệu vật lý đã biến mất.

Hãy mô tả rõ mức bảo đảm deletion mà hệ thống cung cấp. Nếu cần physical erasure, dựa vào tính năng secure erase/crypto erase và quy trình của storage provider, không tự tuyên bố rằng Java Files.delete đã xóa sạch mọi bản sao.

### 11.2. Quy trình xóa hai pha

~~~text
ACTIVE
  |
  v
EXPIRED
  |
  +--> evaluate retention, hold, dependency, restore usage
  |
  v
DELETE_PENDING + operationId + lease
  |
  +--> re-check hold/dependency and authorization
  |
  +--> tombstone catalog / block new restore
  |
  +--> delete data and replicas according to policy
  |
  +--> verify absence / record provider result
  |
  v
DELETED + audit event
~~~

Trước khi xóa:

1. Chạy retention evaluator và lưu lý do đủ điều kiện.
2. Claim generation bằng lease hoặc compare-and-set để chỉ một worker xử lý.
3. Re-check hold, dependency, restore/export lease và minimum recovery points.
4. Kiểm tra approval và identity đang thực thi.
5. Đánh dấu DELETE_PENDING, ngăn restore mới bắt đầu.
6. Xóa dữ liệu theo thứ tự an toàn; giữ manifest/tombstone/audit theo policy.
7. Xác minh trạng thái trên storage và replica.
8. Ghi deletedAt, kết quả, lỗi còn tồn tại và audit event.
9. Reconcile nếu process crash giữa các bước.

Nếu có hold mới hoặc restore lease xuất hiện trước khi tombstone được commit, hủy deletion và trở về trạng thái phù hợp. Nếu tombstone đã commit, API restore phải từ chối generation đó; quy trình hold khẩn cấp cần được xử lý bằng approval và trạng thái recovery riêng, không tự động đảo ngược thao tác xóa đã bắt đầu.

### 11.3. Xóa idempotent và xử lý lỗi từng phần

Retention worker phải chạy lại được. Nếu file đã mất, deleteIfExists có thể giúp thao tác lặp không gây lỗi; nhưng không được coi việc mất file là bằng chứng mọi replica đã bị xóa.

Ghi operation ID và từng bước hoàn tất vào catalog/audit. Khi một replica lỗi:

- Đánh dấu deletion incomplete.
- Giữ retry state và backoff.
- Không báo DELETED nếu vẫn còn copy thuộc scope.
- Cảnh báo storage owner nếu vượt thời hạn xử lý.
- Không xóa key nếu ciphertext còn ở một nơi cần giữ hoặc cần xác minh.
- Khi provider xác nhận đã xóa, ghi receipt/reference và thời điểm.

### 11.4. Xóa cây thư mục mà không follow symbolic link

Khi generation được lưu thành directory tree, không follow symbolic link trong lúc xóa. Files.walkFileTree mặc định không đi theo symbolic link nếu không bật FOLLOW_LINKS. Ví dụ:

~~~java
import java.io.IOException;
import java.nio.file.FileVisitResult;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.SimpleFileVisitor;
import java.nio.file.attribute.BasicFileAttributes;
import java.util.EnumSet;

static void deleteGenerationTree(
        Path trustedBackupRoot,
        Path generationDirectory,
        int maxDepth) throws IOException {

    Path root = trustedBackupRoot.toRealPath();
    Path target = generationDirectory.toAbsolutePath().normalize();

    if (!target.startsWith(root) || target.equals(root)) {
        throw new IOException("Generation path nằm ngoài backup root");
    }

    Files.walkFileTree(
        target,
        EnumSet.noneOf(java.nio.file.FileVisitOption.class),
        maxDepth,
        new SimpleFileVisitor<>() {
            @Override
            public FileVisitResult visitFile(
                    Path file,
                    BasicFileAttributes attrs) throws IOException {
                Files.deleteIfExists(file);
                return FileVisitResult.CONTINUE;
            }

            @Override
            public FileVisitResult postVisitDirectory(
                    Path directory,
                    IOException error) throws IOException {
                if (error != null) {
                    throw error;
                }
                Files.deleteIfExists(directory);
                return FileVisitResult.CONTINUE;
            }
        }
    );
}
~~~

Đây là ví dụ cơ bản. Trước khi gọi, generation phải ở trạng thái DELETE_PENDING và không có writer/reader lease. Root phải do service quản lý, không có attacker ghi vào parent. Nếu target là symbolic link, không đi theo link; policy cần từ chối hoặc xóa link object riêng. Giới hạn maxDepth không thay thế giới hạn số entry; với generation rất lớn, chia deletion thành batch có checkpoint/operation ID để giới hạn thời gian và khả năng retry.

## 12. Audit, giám sát và bằng chứng tuân thủ

Các thao tác backup nhạy cảm phải để lại audit event. Audit không chỉ phục vụ điều tra; nó giúp chứng minh retention policy đã được áp dụng, ai đã đọc/restore, ai đặt hold và ai đã xóa.

### 12.1. Những sự kiện cần ghi

| Event | Trường thông tin tối thiểu |
|---|---|
| Backup created | generation ID, tenant/store scope, backup type, actor, createdAt |
| Backup verified | digest result, verifier identity, verifiedAt |
| Retention evaluated | policy ID/version, expiresAt, decision, reason codes |
| Hold applied/released | hold ID, scope, actor, approver, reason, timestamp |
| Backup read/exported | generation ID, requester, scope, purpose/ticket, result |
| Restore started/completed | source generation, target scope, approver, result |
| Delete claimed/completed | operation ID, actor, decision, replicas, result |
| Key operation | key ID/version, operation type, principal, result |
| Access denied | principal, action, resource scope, denial reason |

Ghi timestamp theo UTC/Instant, correlation ID và operation ID để nối các bước trong một workflow. Không log nội dung backup, plaintext, password, DEK, KEK hoặc token. Nếu tên object có thể chứa thông tin cá nhân, log opaque ID thay vì tên gốc.

### 12.2. Bảo vệ audit log

Audit log không nên nằm trong cùng quyền ghi với backup writer hoặc retention worker. Gửi event đến hệ thống log tập trung hoặc append-only store; giới hạn quyền sửa/xóa và giữ retention của audit riêng.

Có thể dùng hash chaining hoặc chữ ký để phát hiện sửa/xóa event, nhưng cần lưu checkpoint/key ngoài vùng mà actor bị audit có thể thay đổi. Hash chain không ngăn người có quyền xóa toàn bộ file log nếu không có bản sao độc lập.

Không ghi log chỉ sau khi toàn bộ operation thành công. Ghi event bắt đầu, quyết định và kết quả; nếu process crash, event chưa có completion cho biết cần reconciliation. Với audit critical, dùng outbox/journal bền vững để tránh thao tác nhạy cảm thành công mà không có event.

### 12.3. Metric và cảnh báo

Theo dõi tối thiểu:

- Số backup active, expired, delete-pending và quarantined.
- Dung lượng theo tenant, store, backup type và storage tier.
- Số backup chưa verify hoặc verification thất bại.
- Số lần access denied, export và restore.
- Số legal hold đang hiệu lực và hold sắp đến hạn xem xét.
- Số deletion pending, deletion lỗi và replica chưa xác nhận.
- Số generation không còn key khả dụng.
- Thời gian từ expiresAt đến khi deletion hoàn tất.
- Tỷ lệ restore test thành công và tuổi của lần restore test gần nhất.

Cảnh báo khi backup bị xóa ngoài lịch, retention policy thay đổi bất thường, quyền ACL bị mở rộng, key sắp bị disable, audit log không ghi được hoặc số bản sao hợp lệ thấp hơn yêu cầu.

## 13. Bảo vệ quy trình restore

Restore là hành động đưa dữ liệu lịch sử trở lại một môi trường đang hoạt động. Một backup hợp lệ về checksum vẫn có thể chứa dữ liệu cũ, dữ liệu độc hại hoặc manifest có scope không phù hợp. Restore cần authorization độc lập với quyền đọc file.

### 13.1. Quy trình restore có kiểm soát

1. Xác thực requester và kiểm tra quyền trên tenant/store/target.
2. Yêu cầu approval nếu restore production, cross-tenant hoặc ghi đè dữ liệu.
3. Chọn generation ACTIVE, đã verify và không bị quarantine/deleted.
4. Đọc manifest, xác minh chữ ký/MAC, schema version, digest và dependency chain.
5. Xác minh generation chưa ở DELETE_PENDING/DELETED và không có deletion đang chạy; áp dụng mọi yêu cầu hold/incident nếu policy giới hạn restore hoặc export.
6. Yêu cầu KMS decrypt bằng identity và context phù hợp.
7. Giải mã vào private staging; kiểm tra authentication tag trước khi publish.
8. Kiểm tra path, số file, byte, schema và checksum theo restore budget.
9. Chạy validation nghiệp vụ hoặc compatibility migration trong staging.
10. Publish bằng generation/atomic pointer protocol, không ghi đè từng file live theo kiểu nửa hoàn tất.
11. Ghi audit event, release lease và cleanup staging.

Restore không nên tự động “khôi phục” quyền ACL cũ từ backup nếu quyền đó có thể cấp access không mong muốn trong môi trường mới. Có thể restore data và metadata cần thiết, sau đó áp lại ACL theo policy hiện tại của destination.

### 13.2. Không restore trực tiếp từ path do người dùng nhập

Caller chỉ nên cung cấp backup ID hoặc generation ID. Ứng dụng resolve ID qua catalog đáng tin cậy, xác minh tenant/store scope rồi mới tìm path dưới backup root.

Không nối chuỗi path từ request, không cho phép path traversal, absolute path hoặc symlink. Dùng tên generation do server sinh. Nếu catalog không tìm thấy object hoặc manifest không khớp ID trong path, từ chối restore và đưa object vào quarantine khi phù hợp.

### 13.3. Restore staging là vùng nhạy cảm

Plaintext được giải mã trong staging có thể nhạy cảm như dữ liệu live. Cần:

- Quyền owner-only hoặc ACL riêng ngay khi tạo.
- Không cho người dùng tải xuống staging qua static file server.
- Quota và cleanup riêng.
- Audit ai được đọc staging.
- Không dùng chung staging giữa tenant.
- Xóa staging khi restore thất bại hoặc sau publish.
- Không cho cleanup job xóa staging đang có restore lease.

Khi restore có thể chạy lâu, ghi lease với expiry và heartbeat; retention/deletion job phải kiểm tra lease trước khi xóa generation nguồn. Nếu process crash, lease hết hạn và recovery job mới được phép dọn staging hoặc tiếp tục restore.

## 14. Cập nhật retention policy an toàn

Retention policy là dữ liệu điều khiển có thể làm mất hoặc giữ dữ liệu. Không cho mọi operator sửa trực tiếp file cấu hình hoặc manifest để thay đổi thời hạn.

Policy nên có:

- policy ID ổn định và version tăng đơn điệu.
- scope áp dụng: tenant, store, backup type, data classification.
- retention duration hoặc lịch ngày rõ ràng.
- minCopies/minRecoveryPoints.
- dependency rule cho full/incremental chain.
- legal/incident hold precedence.
- deletion grace period và approval requirement.
- owner, approver, createdAt, effectiveAt và reason.
- lịch sử phiên bản bất biến hoặc audit trail.

Khi policy thay đổi, quyết định rõ áp dụng cho backup mới hay cả backup hiện hữu. Không tự ý rút ngắn expiresAt của generation đã tồn tại. Nếu policy mới cần rút ngắn, chạy impact analysis, báo số backup sẽ bị ảnh hưởng, kiểm tra hold/dependency và yêu cầu approval.

### Dry-run trước khi áp dụng

Retention job nên có chế độ dry-run tạo báo cáo:

- số generation được đánh giá.
- số đã hết hạn.
- số đủ điều kiện xóa.
- số bị giữ bởi legal hold.
- số đang là dependency.
- số đang restore/export.
- dung lượng có thể giải phóng.
- lỗi metadata hoặc integrity.
- policy version dùng để đánh giá.

Dry-run không sửa manifest, không đặt tombstone và không xóa file. Người phê duyệt có thể xem lại báo cáo trước khi bật deletion.

### Grace period và lịch thực thi

Có thể đặt grace period sau expiresAt trước khi xóa thật để phát hiện lỗi lịch, yêu cầu hold hoặc backup mới chưa hoàn tất. Grace period không thay thế legal hold và không nên được dùng làm thời hạn lưu chính thức nếu quy định yêu cầu khác.

Retention job cần chạy có giới hạn: batch size, concurrency, thời gian tối đa và số retry. Nếu catalog lỗi hoặc audit sink không khả dụng, thao tác destructive nên dừng thay vì tiếp tục xóa mà không ghi nhận được.

## 15. Triển khai retention job trong ứng dụng Java

Retention job nên là một service riêng, không phải đoạn code tùy tiện chạy trong backup writer. Nó đọc policy đã được phê duyệt, lấy candidate từ catalog, đánh giá, claim lease và thực hiện deletion theo state machine.

### 15.1. Mô hình policy bất biến

~~~java
import java.time.Duration;
import java.time.Instant;

record BackupRetentionPolicy(
    String policyId,
    int version,
    Duration keepFor,
    Duration deletionGracePeriod,
    int minRecoveryPoints
) {
    BackupRetentionPolicy {
        if (policyId == null || policyId.isBlank()
                || version <= 0
                || keepFor == null || keepFor.isNegative() || keepFor.isZero()
                || deletionGracePeriod == null
                || deletionGracePeriod.isNegative()
                || minRecoveryPoints < 1) {
            throw new IllegalArgumentException("Retention policy không hợp lệ");
        }
    }

    Instant expiresAt(Instant verifiedAt) {
        return verifiedAt.plus(keepFor);
    }

    Instant eligibleAt(Instant verifiedAt) {
        return expiresAt(verifiedAt).plus(deletionGracePeriod);
    }
}
~~~

Ví dụ dùng verifiedAt làm mốc bắt đầu giữ bản sao sau khi đã xác minh. Nếu policy tổ chức quy định tính từ thời điểm hoàn tất backup, hãy dùng completedAt nhất quán và ghi rõ trong policy. Không trộn các mốc này giữa các phiên bản.

### 15.2. Thuật toán retention job

Một lần chạy nên thực hiện theo các bước:

1. Load policy version đã được phê duyệt; không nhận policy từ request của người dùng.
2. Đọc candidate theo trang từ catalog; không load toàn bộ backup list vào RAM.
3. Với từng candidate, kiểm tra tenant/store scope, manifest signature/MAC và schema.
4. Đánh giá expiresAt, grace period, min recovery points, dependency closure và hold.
5. Ghi dry-run decision hoặc yêu cầu approval nếu policy bắt buộc.
6. Claim generation bằng lease có owner, operation ID và expiry.
7. Reload metadata mới nhất và đánh giá lại toàn bộ điều kiện.
8. Chuyển state sang DELETE_PENDING bằng compare-and-set hoặc transaction.
9. Ngăn restore/export mới và đợi các lease đang chạy kết thúc hoặc hết hạn.
10. Xóa generation/replica theo protocol; cập nhật checkpoint sau từng bước.
11. Ghi kết quả deletion và audit; chỉ chuyển DELETED khi mọi copy thuộc scope đã có kết quả xác nhận.
12. Release lease và tiếp tục batch kế tiếp.

Không dùng danh sách path được cache từ lần scan trước để xóa sau nhiều giờ. Candidate có thể đã được hold, restore hoặc re-parent sau khi scan. Luôn kiểm tra lại ngay trước khi commit trạng thái destructive.

### 15.3. Tránh race giữa restore và delete

Restore và deletion phải cùng tham gia một protocol lease/lock. Ví dụ:

- Restore lấy read lease trước khi mở generation.
- Retention worker chỉ claim delete khi không có read lease.
- Khi state DELETE_PENDING đã commit, không cấp read lease mới.
- Lease có expiry và heartbeat; worker crash không khóa generation mãi mãi.
- Trước khi xóa từng replica, xác minh deletion claim vẫn còn hiệu lực.

Nếu chỉ kiểm tra “không có restore đang chạy” rồi xóa, một restore mới có thể bắt đầu ngay sau lần kiểm tra. Việc đổi state và ngăn cấp lease mới cần được đồng bộ trong catalog hoặc lock service.

### 15.4. Không xóa khi audit hoặc catalog không sẵn sàng

Nếu không thể ghi decision, không claim lease hoặc không ghi được audit event bắt buộc, dừng thao tác destructive. Việc giữ lại một backup quá hạn thêm một thời gian thường ít rủi ro hơn việc xóa mà không thể giải thích hoặc phục hồi trạng thái.

## 16. Kiểm thử retention, quyền truy cập và deletion

Kiểm thử không chỉ xác minh file đã biến mất. Phải chứng minh backup được giữ khi cần, bị từ chối với identity không hợp lệ và chỉ bị xóa khi mọi điều kiện đúng.

### 16.1. Ma trận kiểm thử retention

| Kịch bản | Kết quả mong đợi |
|---|---|
| now trước expiresAt | Không đủ điều kiện xóa |
| now đúng bằng expiresAt | Đạt điều kiện thời gian; vẫn phải xét các điều kiện khác |
| now trước eligibleAt do grace period | Chưa xóa |
| now đúng eligibleAt | Có thể xét xóa sau khi kiểm tra hold/dependency |
| Legal hold đang active | Giữ backup dù đã hết hạn |
| Hold được release bởi role không đủ quyền | Từ chối và audit access denied |
| Backup là parent của incremental còn giữ | Không xóa parent |
| Số recovery point còn lại thấp hơn minimum | Không xóa |
| Restore lease đang active | Không claim deletion |
| Hold xuất hiện sau dry-run | Re-check phải ngăn deletion |
| Policy version thay đổi giữa scan và claim | Đánh giá lại theo policy được phép |
| Catalog hoặc audit sink lỗi | Fail closed, không xóa |
| Process crash ở DELETE_PENDING | Job chạy lại tiếp tục idempotent |
| Một replica chưa xác nhận xóa | Không đánh dấu DELETED |
| Key còn được backup khác sử dụng | Không hủy key |

### 16.2. Kiểm thử thời gian với Clock.fixed

Dùng Clock.fixed để kiểm thử chính xác ranh giới thời gian, không chờ thật:

~~~java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;

static Clock testClock(String isoInstant) {
    return Clock.fixed(
        Instant.parse(isoInstant),
        ZoneOffset.UTC
    );
}
~~~

Test các thời điểm ngay trước, đúng bằng và ngay sau expiresAt/eligibleAt. Với policy theo ngày lịch, test thêm timezone, ngày cuối tháng và thời điểm chuyển DST nếu timezone đó có áp dụng.

### 16.3. Ma trận quyền truy cập

| Identity | List | Read | Create | Restore | Hold release | Delete |
|---|---:|---:|---:|---:|---:|---:|
| Backup writer | Có scope | Không mặc định | Có | Không | Không | Không |
| Verifier | Có scope | Có | Không | Không | Không | Không |
| Restore operator | Có scope | Có scope | Không | Có approval khi cần | Không | Không |
| Retention service | Metadata | Không cần decrypt | Không | Không | Không | Chỉ theo policy |
| Audit reviewer | Audit | Không đọc nội dung | Không | Không | Không | Không |
| Key administrator | Không mặc định | Không mặc định | Không | Không mặc định | Không | Không xóa backup |

Test cả positive và negative authorization: identity hợp lệ trên tenant A phải bị từ chối khi truy cập tenant B. Không chỉ test bằng admin account.

### 16.4. Kiểm thử filesystem và deletion

- Backup root không cho user thường list hoặc mở.
- Generation file có quyền đúng; parent directory không mở quyền ghi ngoài ý muốn.
- Symlink trong generation không dẫn deletion ra ngoài root.
- Path traversal và absolute path bị từ chối.
- CREATE_NEW từ chối ghi đè generation đã có.
- File manifest bị sửa phải fail integrity verification.
- Một backup có key ID không còn quyền decrypt phải fail restore có kiểm soát, không xóa backup.
- Deletion job chạy lại sau crash không xóa nhầm generation khác.
- Deletion lỗi một replica phải giữ trạng thái incomplete và retry.
- Restore và deletion đồng thời không được cùng claim generation.

### 16.5. Restore drill

Định kỳ chọn backup theo từng lớp retention, khôi phục vào môi trường cô lập và đo:

- Thời gian tìm catalog và dependency chain.
- Thời gian lấy key và giải mã.
- Thời gian kiểm tra digest/schema.
- Thời gian publish.
- Tỷ lệ object/record phục hồi đúng.
- Khả năng áp dụng ACL và policy mới cho destination.
- Kết quả audit và cleanup staging.

Một backup chưa từng được restore thử chỉ là giả định về khả năng phục hồi. Đưa kết quả drill vào báo cáo RTO/RPO và điều chỉnh lịch, dung lượng, key availability hoặc runbook khi cần.

## 17. Kịch bản vận hành từ backup đến hết hạn

Giả sử service tạo một full backup hằng tuần và incremental mỗi ngày. Một quy trình vận hành an toàn có thể đi theo trình tự sau.

### Giai đoạn A — Tạo và publish

1. Backup scheduler lấy policy version hiện hành và snapshot nhất quán của store.
2. Backup writer tạo generation ID mới, tạo staging directory riêng và reserve dung lượng.
3. Writer ghi data, checksum, manifest, parent IDs, key ID và expiresAt.
4. Verifier kiểm tra manifest, digest, schema và dependency chain.
5. Nội dung được force theo durability protocol rồi publish generation bất biến.
6. Catalog ghi state ACTIVE, retention metadata và audit event.
7. Replica/offline copy được tạo theo lịch; mỗi bản sao có verification result riêng.

Không publish generation chỉ vì file đã tồn tại. Phải xác minh rằng dữ liệu và metadata hoàn chỉnh, key reference hợp lệ và manifest khớp với nội dung.

### Giai đoạn B — Giữ và giám sát

1. Retention service đọc catalog theo trang và tính eligibleAt.
2. Backup đang active, còn dependency hoặc có hold được giữ lại.
3. Verifier chạy integrity check theo lịch và sau khi copy sang storage tier khác.
4. Audit ghi ai đã đọc, export, restore hoặc thay đổi policy.
5. Alert phát hiện key sắp bị disable, replica lỗi hoặc số recovery point giảm dưới ngưỡng.

Backup có thể được chuyển sang storage tier chi phí thấp hơn nếu policy cho phép. Việc chuyển tier không được làm mất manifest, key reference, lock hoặc khả năng restore; phải verify sau khi chuyển.

### Giai đoạn C — Hết hạn và xóa

1. Backup vượt expiresAt và grace period.
2. Retention evaluator kiểm tra hold, dependency, minimum recovery points và restore lease.
3. Dry-run tạo báo cáo cho owner/approver.
4. Deletion worker claim lease và re-check metadata mới nhất.
5. Catalog chuyển DELETE_PENDING; API không cấp restore lease mới.
6. Worker xóa các replica theo thứ tự, ghi checkpoint và retry lỗi.
7. Khi mọi copy thuộc scope có kết quả xác nhận, catalog ghi DELETED.
8. Audit ghi operation ID, actor, policy version, deletedAt và receipt/reference.
9. Key chỉ được disable/destroy khi không còn generation nào cần key đó và quy trình key lifecycle đã được phê duyệt.

### Giai đoạn D — Restore khi có sự cố

1. Incident commander xác định recovery point và target.
2. Restore operator có scope phù hợp chọn generation đã verify.
3. Approval được ghi nhận nếu restore production hoặc cross-tenant.
4. KMS unwrap key theo context; nội dung được giải mã trong staging riêng.
5. Dependency chain được dựng theo manifest; checksum/schema được kiểm tra.
6. Destination nhận generation mới qua publish protocol.
7. ACL được áp theo policy hiện tại, không tự động khôi phục quyền cũ.
8. Audit, RPO/RTO và kết quả restore được lưu; staging được cleanup.

Nếu restore thất bại, giữ nguyên live generation hiện tại, chuyển dữ liệu nghi vấn sang quarantine và điều tra. Không xóa backup nguồn chỉ vì một lần restore thất bại.

## 18. Nguyên tắc cần nhớ

- Backup là dữ liệu nhạy cảm; áp dụng retention và access control như hai chính sách độc lập.
- Xác định RPO/RTO, loại dữ liệu, backup frequency, minimum recovery points và owner trước khi chọn thời hạn lưu.
- Dùng Instant/UTC cho mốc thời gian tuyệt đối; dùng Clock để kiểm thử.
- Tính retention từ mốc đã định nghĩa rõ, thường là lúc backup hoàn tất và được xác minh.
- Legal hold và incident hold phải thắng điều kiện hết hạn thông thường.
- Không xóa full backup khi incremental còn phụ thuộc vào nó.
- Manifest phải có generation ID, parent IDs, policy version, digest, key ID và thời gian.
- Không dùng filename hoặc thư mục làm nguồn sự thật duy nhất.
- Tách backup writer, verifier, restore operator, retention service, key administrator và audit reviewer.
- Cấp quyền theo least privilege, tenant scope và action; quyền tạo không mặc nhiên có quyền xóa.
- Bảo vệ cả parent directory, ACL, staging, catalog, audit và quarantine.
- POSIX permissions/ACL của OS không thay thế authorization trong ứng dụng.
- Không dùng Files.isReadable/isWritable làm quyết định authorization cuối cùng.
- Mã hóa backup và giữ key khả dụng ít nhất bằng thời gian giữ backup.
- Tách quyền decrypt khỏi quyền quản trị storage; không để retention worker cần đọc plaintext.
- Immutable/WORM và offline copies giúp giảm blast radius nhưng vẫn cần verify và restore drill.
- Hết hạn không đồng nghĩa xóa ngay; cần hold, dependency, minimum count, lease và approval.
- Logical deletion không chứng minh physical erasure; phải hiểu semantics của filesystem, snapshot, replica và object versioning.
- Deletion phải hai pha, idempotent, có operation ID, checkpoint, audit và reconciliation.
- Restore phải xác minh manifest, dependency, key, digest, path và quyền target trước khi publish.
- Policy change cần version, impact analysis, dry-run và approval khi rút ngắn thời hạn.
- Theo dõi backup chưa verify, deletion backlog, access denied, key availability và restore success.
- Kiểm thử ranh giới expiresAt, legal hold, dependency, race restore/delete, ACL và crash recovery.
- Thực hiện restore drill định kỳ; backup chưa từng restore thử chưa chứng minh được khả năng phục hồi.

## Bài tập tự kiểm tra

1. Vì sao retention policy và access control phải là hai cơ chế độc lập?
2. RPO, RTO và retention giải quyết ba câu hỏi nào khác nhau?
3. Vì sao createdAt nên được xác định sau khi backup hoàn tất hoặc verify?
4. Khi nào có thể xóa một full backup mà incremental vẫn còn?
5. Legal hold cần lưu những metadata và audit event nào?
6. Vì sao không nên dùng LocalDateTime cho expiresAt?
7. Vì sao manifest cần generation ID và parent generation IDs?
8. Checksum có đủ bảo vệ manifest nếu attacker sửa được cả data và checksum không?
9. Backup writer có nên được quyền xóa generation đã publish không? Vì sao?
10. Vì sao quyền của parent directory quan trọng ngang quyền file?
11. Files.isReadable có thể được dùng làm authorization gate không?
12. Vì sao key retention phải bao phủ backup retention?
13. Immutable storage giúp chống tình huống nào và không giải quyết được vấn đề nào?
14. Logical deletion khác physical erasure ra sao?
15. Vì sao cần re-check hold và dependency ngay trước khi xóa?
16. Lease giải quyết race giữa restore và deletion như thế nào?
17. Vì sao deletion phải có operation ID và checkpoint?
18. Khi nào được đánh dấu DELETED nếu có nhiều replica?
19. Vì sao restore phải áp ACL theo policy destination thay vì luôn khôi phục ACL cũ?
20. Những sự kiện nào phải được ghi vào audit log?
21. Dry-run retention job cần báo cáo những gì?
22. Làm thế nào kiểm thử đúng ranh giới expiresAt bằng Clock.fixed?
23. Vì sao phải thử restore định kỳ thay vì chỉ kiểm tra checksum?
24. Khi KMS key bị disable hoặc mất quyền decrypt, hệ thống cần phát hiện điều gì?

Quản lý backup an toàn không chỉ là giữ đủ bản sao. Hệ thống phải biết bản sao nào còn cần thiết, ai có quyền sử dụng, khóa nào còn bảo vệ dữ liệu, và thao tác xóa đã hoàn tất đến đâu. Khi retention được quyết định bằng policy có version, quyền được tách theo nhiệm vụ, deletion có thể phục hồi và restore được kiểm thử thường xuyên, file store mới có thể bảo vệ dữ liệu trong toàn bộ vòng đời của nó.
