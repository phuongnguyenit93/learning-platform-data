# Xác định quyền đọc, ghi và xóa theo người dùng ứng dụng

Một ứng dụng lưu dữ liệu bằng tệp có thể phục vụ nhiều người dùng, nhóm hoặc tenant. Không phải ai đăng nhập thành công cũng được đọc mọi record, sửa mọi file hay xóa dữ liệu của người khác. Ứng dụng cần xác định **chủ thể nào được thực hiện hành động nào trên tài nguyên nào**, sau đó kiểm tra quyền trước khi mở, đọc, ghi, thay thế hoặc xóa dữ liệu.

Quyền của người dùng ứng dụng khác với quyền của tài khoản hệ điều hành đang chạy JVM. Ví dụ, một dịch vụ Java có thể chạy dưới một tài khoản hệ điều hành duy nhất nhưng phục vụ hàng nghìn tài khoản ứng dụng. Với filesystem, mọi thao tác của JVM thường được hệ điều hành nhìn thấy dưới cùng danh tính tiến trình. Vì vậy, chỉ dựa vào quyền đọc/ghi của thư mục không thể phân biệt Alice được đọc hồ sơ của Alice còn Bob chỉ được đọc hồ sơ của Bob.

Bài học thuộc phạm vi **DATA_PERSISTENCE_FILE_PERSISTENCE**: thiết kế lưu trữ dữ liệu bền vững bằng tệp trong Java qua Path, Files, định dạng bản ghi và tổ chức thư mục. Khi thiết kế bảo mật lưu trữ, cần mô hình hóa principal, resource và action; định nghĩa policy đọc/ghi/xóa; kiểm tra quyền ở ranh giới dịch vụ; bảo vệ đường dẫn và thao tác filesystem; đồng thời lưu audit trail để giải thích quyết định truy cập.

Các ví dụ dùng Java NIO.2; ví dụ có record cần Java 16 trở lên và switch expression cần Java 14 trở lên. Với Java 11, thay record bằng lớp bất biến và switch expression bằng switch statement thông thường.

## 1. Phân biệt quyền ứng dụng và quyền filesystem

Có hai lớp kiểm soát khác nhau:

**Quyền ứng dụng (application authorization)** quyết định người dùng đã xác thực có được thực hiện một hành động nghiệp vụ trên một record, object hoặc tenant hay không. Ví dụ:

- Alice được đọc hồ sơ có ownerId là Alice.
- Người quản lý nhóm được đọc hồ sơ của thành viên trong nhóm.
- Nhân viên hỗ trợ được đọc metadata nhưng không được xem nội dung nhạy cảm.
- Chỉ chủ sở hữu hoặc quản trị viên được xóa tài liệu.

**Quyền filesystem** do hệ điều hành áp dụng cho process identity trên file hoặc thư mục. Ví dụ:

- Tài khoản service được đọc/ghi thư mục data.
- Người dùng hệ điều hành khác không được đọc file dữ liệu.
- Thư mục backup chỉ dành cho tài khoản backup.
- File secret chỉ được đọc bởi service account có quyền.

| Câu hỏi | Lớp ứng dụng | Lớp filesystem |
|---|---|---|
| Alice có đọc record 42 không? | Có | Không biết Alice là ai nếu JVM dùng chung service account |
| Tiến trình Java có mở file không? | Có thể yêu cầu mở | Hệ điều hành quyết định theo process identity |
| Bob có xóa tài liệu của Alice không? | Policy ứng dụng quyết định | Filesystem thường chỉ thấy JVM đang yêu cầu xóa |
| Người dùng OS khác có đọc thư mục dữ liệu không? | Không đủ để kiểm soát | POSIX mode hoặc Windows ACL quyết định |

Cần dùng cả hai lớp. Lớp ứng dụng bảo vệ quyền nghiệp vụ; filesystem bảo vệ kho dữ liệu khỏi các tài khoản và tiến trình không được phép.

## 2. Mô hình principal, resource và action

Một quyết định authorization tối thiểu cần ba thành phần:

- **Principal:** ai đang yêu cầu thao tác. Có thể là user, service account, tenant hoặc workload identity.
- **Resource:** dữ liệu hoặc đối tượng bị truy cập. Ví dụ record, hồ sơ, file, thư mục, snapshot hoặc partition.
- **Action:** hành động được yêu cầu. Ví dụ READ, CREATE, UPDATE, DELETE, LIST, EXPORT hoặc RESTORE.

Ví dụ:

~~~text
Principal:
  userId = alice
  tenantId = team-blue
  roles = [MEMBER]

Resource:
  type = DOCUMENT
  documentId = doc-104
  ownerId = alice
  tenantId = team-blue
  classification = INTERNAL

Action:
  READ
~~~

Policy đánh giá các thuộc tính đó và trả về quyết định ALLOW hoặc DENY. Không nên truyền một boolean như isAdmin xuyên suốt hệ thống rồi để mỗi nơi tự diễn giải. Hãy tạo một authorization service hoặc policy component có giao diện thống nhất.

Với CREATE, resource chưa tồn tại nên policy cần đánh giá principal, action và **collection/parent scope** cùng các thuộc tính dự kiến của resource mới. Ví dụ, user có thể tạo tài liệu trong project mà họ là thành viên, nhưng không được tự chọn tenantId khác trong payload để ghi sang tenant khác.

### 2.1. Resource không nhất thiết là file vật lý

Một record có thể nằm trong một file segment dùng chung với nhiều record khác. Nếu ứng dụng chỉ kiểm tra quyền trên file, quyền truy cập sẽ quá rộng: người có quyền đọc một record có thể đọc toàn bộ segment.

Khi file chứa nhiều tenant hoặc nhiều owner, authorization phải diễn ra ở cấp record sau khi parse metadata định danh. Cần kiểm tra quyền trước khi trả payload cho caller.

Nếu có thể, tổ chức dữ liệu để giới hạn phạm vi vật lý theo tenant hoặc partition. Tuy nhiên, phân vùng file không thay thế authorization: một đường dẫn đoán được hoặc một API khác vẫn có thể mở nhầm partition nếu không kiểm tra quyền.

## 3. Xác thực trước, phân quyền sau

Authentication và authorization là hai bước khác nhau:

1. **Authentication:** xác minh danh tính principal.
2. **Authorization:** quyết định principal có được thực hiện action trên resource cụ thể hay không.

Không lấy userId từ tham số request rồi tin rằng đó là người đang đăng nhập. Principal phải đến từ context xác thực đã được server kiểm chứng, chẳng hạn security context hoặc token đã xác minh chữ ký, issuer, audience và thời hạn.

Ví dụ nguy hiểm:

~~~java
// Không dùng userId do caller tùy ý truyền làm danh tính đã xác thực.
String userId = request.getParameter("userId");
Path file = root.resolve(userId + ".dat");
~~~

Caller có thể thay userId để thử đọc dữ liệu người khác. Thay vào đó, lấy principal từ authentication context do server quản lý và kiểm tra quyền trên resource đã được resolve.

## 4. Deny by default và least privilege

Một policy an toàn nên tuân theo:

- **Deny by default:** không có rule ALLOW phù hợp thì từ chối.
- **Least privilege:** mỗi principal chỉ có quyền cần cho nhiệm vụ.
- **Explicit action:** quyền đọc không tự bao gồm quyền ghi hoặc xóa.
- **Scope limitation:** quyền bị giới hạn theo owner, tenant, group hoặc resource.
- **Separation of duties:** người phê duyệt, người thực hiện và service vận hành có thể là các vai trò khác nhau.
- **Fail closed:** nếu policy engine, metadata quyền hoặc membership không đọc được thì từ chối thao tác nhạy cảm.

Không dùng điều kiện kiểu “nếu không phải admin thì cho qua khi chưa có rule”. Khi thiếu dữ liệu policy, kết quả phải là DENY hoặc ERROR được xử lý như DENY.

## 5. RBAC: phân quyền theo vai trò

Role-Based Access Control (RBAC) gán role cho principal và quyền cho role.

Ví dụ:

| Role | READ | CREATE | UPDATE | DELETE | EXPORT |
|---|---:|---:|---:|---:|---:|
| VIEWER | Có | Không | Không | Không | Không |
| EDITOR | Có | Có | Có | Không | Không |
| RESOURCE_OWNER | Có | Có | Có | Có | Không |
| AUDITOR | Có giới hạn | Không | Không | Không | Có giới hạn |
| TENANT_ADMIN | Theo phạm vi tenant | Có | Có | Có | Theo policy |

RBAC dễ quản lý khi quyền gắn với chức năng công việc. Nhưng role đơn thuần thường chưa đủ. Hai người cùng role EDITOR không nhất thiết được sửa cùng một record.

Cần kết hợp role với scope hoặc thuộc tính resource, ví dụ editor chỉ được cập nhật tài liệu thuộc project mà họ là thành viên.

### 5.1. Quyền không nên được mã hóa thành role quá chi tiết

Tránh tạo role như EDITOR_DOCUMENT_42, EDITOR_DOCUMENT_43 cho từng resource. Số role sẽ tăng rất nhanh và khó audit. Dùng role cho loại công việc, sau đó dùng ownership, tenant và relationship để giới hạn tài nguyên.

## 6. ABAC: phân quyền theo thuộc tính

Attribute-Based Access Control (ABAC) quyết định dựa trên thuộc tính của principal, resource, action và môi trường.

Ví dụ policy:

~~~text
ALLOW READ nếu:
  principal.active == true
  AND principal.tenantId == resource.tenantId
  AND (
      principal.userId == resource.ownerId
      OR principal.roles contains "TENANT_ADMIN"
      OR principal.groups intersects resource.readGroups
  )
~~~

Với UPDATE có thể thêm điều kiện:

~~~text
ALLOW UPDATE nếu:
  principal.active == true
  AND principal.tenantId == resource.tenantId
  AND (
      principal.userId == resource.ownerId
      OR principal.roles contains "EDITOR"
  )
  AND resource.state != "ARCHIVED"
~~~

ABAC linh hoạt khi quyền phụ thuộc tenant, owner, classification, trạng thái record hoặc thời gian. Tuy nhiên, policy phức tạp cần được version hóa, kiểm thử và log rõ lý do quyết định.

## 7. Kết hợp RBAC và ABAC

Một thiết kế thực tế thường dùng role để xác định capability và thuộc tính để giới hạn scope.

Ví dụ:

- VIEWER có capability READ.
- EDITOR có capability READ và UPDATE.
- OWNER có capability READ, UPDATE và DELETE.
- Sau khi xác định capability, policy kiểm tra tenantId, ownerId, project membership và trạng thái resource.

Pseudo-code:

~~~java
import java.util.Set;

enum Action {
    READ, CREATE, UPDATE, DELETE, EXPORT
}

record Principal(
    String userId,
    String tenantId,
    Set<String> roles,
    boolean active
) {}

record ResourceDescriptor(
    String resourceId,
    String tenantId,
    String ownerId,
    String state
) {}

record Decision(
    boolean allowed,
    String reasonCode
) {}
~~~

Trong Java 16 trở lên có thể dùng record. Với Java 11, thay bằng lớp bất biến có constructor và accessor.

Một policy đơn giản:

~~~java
static Decision authorize(
        Principal principal,
        ResourceDescriptor resource,
        Action action) {

    if (principal == null || !principal.active()) {
        return new Decision(false, "PRINCIPAL_INACTIVE");
    }

    if (!principal.tenantId().equals(resource.tenantId())) {
        return new Decision(false, "TENANT_MISMATCH");
    }

    boolean owner = principal.userId().equals(resource.ownerId());
    Set<String> roles = principal.roles();

    boolean allowed = switch (action) {
        case READ -> owner
            || roles.contains("VIEWER")
            || roles.contains("EDITOR")
            || roles.contains("TENANT_ADMIN");
        case CREATE -> roles.contains("EDITOR")
            || roles.contains("TENANT_ADMIN");
        case UPDATE -> owner
            || roles.contains("EDITOR")
            || roles.contains("TENANT_ADMIN");
        case DELETE -> owner
            || roles.contains("TENANT_ADMIN");
        case EXPORT -> roles.contains("TENANT_ADMIN")
            || roles.contains("AUDITOR");
    };

    return new Decision(
        allowed,
        allowed ? "POLICY_ALLOW" : "NO_MATCHING_ALLOW_RULE"
    );
}
~~~

Đây là ví dụ minh họa. Policy thực tế phải kiểm tra trạng thái resource, membership, quyền đặc biệt và quy tắc deny override. Cũng cần tránh NullPointerException bằng cách xác thực các thuộc tính bắt buộc khi tạo Principal và ResourceDescriptor.

Không dùng switch policy rải rác trong controller, repository và helper filesystem. Đưa quyết định vào một component có thể kiểm thử độc lập và được gọi tại mọi entry point.

## 8. Phân biệt READ, LIST, EXPORT và DELETE

Các action có mức độ rủi ro khác nhau:

- **READ:** đọc một resource đã biết.
- **LIST:** liệt kê resource trong một phạm vi. Có thể làm lộ ID, tên file hoặc sự tồn tại của dữ liệu.
- **EXPORT:** đọc nhiều resource và tạo bản sao bên ngoài; thường cần quyền riêng.
- **UPDATE:** thay đổi nội dung hoặc metadata.
- **DELETE:** xóa hoặc đánh dấu xóa.
- **RESTORE:** đưa dữ liệu đã xóa trở lại.
- **ADMINISTER:** thay đổi policy, owner hoặc membership.

Không giả định quyền READ bao gồm LIST hoặc EXPORT. Ví dụ, user có thể đọc một tài liệu được chia sẻ khi biết ID nhưng không được liệt kê toàn bộ tài liệu trong project.

DELETE cũng cần phân biệt soft delete và physical delete. Soft delete thay đổi trạng thái record; physical delete xóa byte hoặc file. Hai hành động có tác động và khả năng phục hồi khác nhau, nên có thể cần hai capability riêng.

## 9. Kiểm tra quyền ở mọi đường vào dữ liệu

Authorization phải được kiểm tra tại service/repository boundary, nơi ứng dụng biết principal, resource và action.

Các đường vào cần xem xét:

- API HTTP hoặc RPC.
- Background job.
- Scheduled task.
- CLI hoặc công cụ quản trị.
- Import/export.
- Recovery và restore.
- Migration.
- Plugin hoặc integration.
- Internal service call.

Không chỉ kiểm tra quyền ở giao diện hoặc controller. Một endpoint khác, job nền hoặc helper có thể gọi trực tiếp repository và bỏ qua kiểm tra.

Một pattern:

~~~java
import java.nio.file.AccessDeniedException;

Document readDocument(
        Principal principal, String documentId) throws IOException {

    ResourceDescriptor descriptor =
        metadataRepository.findDescriptor(documentId);

    Decision decision = policy.authorize(
        principal, descriptor, Action.READ
    );

    audit.record(principal, descriptor, Action.READ, decision);

    if (!decision.allowed()) {
        throw new AccessDeniedException("Không có quyền đọc tài liệu");
    }

    return fileRepository.read(descriptor);
}
~~~

Ví dụ này giả định metadata lookup không tiết lộ nội dung nhạy cảm. Nếu resource ID có thể được đoán, response có thể dùng cùng một lỗi cho NOT_FOUND và DENIED để hạn chế dò tìm sự tồn tại, tùy yêu cầu sản phẩm.

## 10. Không để repository tự tin caller đã có quyền

Repository có thể cung cấp API chỉ nhận một authorization context hoặc một object capability đã được policy component tạo sau khi cho phép.

Ví dụ ý tưởng:

~~~java
final class AuthorizedResource {
    private final String resourceId;
    private final Action action;
    private final String principalId;

    // Constructor chỉ package policy/service được phép gọi.
}
~~~

Sau khi authorize, service tạo một object mô tả quyền truy cập đã được xác nhận và truyền xuống repository. Đây là cách giảm nguy cơ một helper được gọi mà không có principal.

Tuy vậy, object capability trong cùng JVM không phải ranh giới bảo mật trước mã độc đã có quyền chạy trong process. Nó là cơ chế thiết kế để ngăn bỏ sót authorization trong codebase.

## 11. Xác định đường dẫn từ resource ID an toàn

Không để caller truyền đường dẫn filesystem tùy ý. API nên nhận resource ID, rồi repository tự ánh xạ sang đường dẫn dưới root đã cấu hình.

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;

static Path resolveResource(Path root, String resourceId)
        throws IOException {
    if (resourceId == null
            || !resourceId.matches("[A-Za-z0-9_-]{1,80}")) {
        throw new IOException("Resource ID không hợp lệ");
    }

    Path normalizedRoot = root.toAbsolutePath().normalize();
    if (Files.isSymbolicLink(normalizedRoot)
            || !Files.isDirectory(normalizedRoot, LinkOption.NOFOLLOW_LINKS)) {
        throw new IOException("Store root không phải thư mục hợp lệ");
    }
    Path target = normalizedRoot.resolve(resourceId + ".dat").normalize();

    if (!target.startsWith(normalizedRoot)) {
        throw new IOException("Đường dẫn thoát khỏi thư mục dữ liệu");
    }

    Path current = normalizedRoot;
    for (Path component : normalizedRoot.relativize(target)) {
        current = current.resolve(component);
        if (Files.isSymbolicLink(current)) {
            throw new IOException("Không chấp nhận symbolic link trong đường dẫn");
        }
    }

    return target;
}
~~~

Ví dụ dùng ID có alphabet giới hạn để giảm nguy cơ path traversal. Nếu ID hợp lệ có Unicode hoặc ký tự khác, hãy dùng một bộ mã hóa an toàn sang tên file thay vì nối chuỗi trực tiếp.

Kiểm tra startsWith trên Path đã normalize giúp chặn thành phần .. thoát khỏi root về mặt cú pháp. Nó không tự giải quyết junction, mount point hoặc thay đổi thư mục đồng thời. Không coi đoạn mã này là cơ chế chống mọi race condition.

## 12. Symbolic link, junction và path traversal

Một attacker có thể cố tạo đường dẫn trỏ tới nơi khác:

~~~text
store/
  documents/
    doc-100.dat
    private -> D:/secrets
~~~

Nếu ứng dụng theo symbolic link, đường dẫn nhìn như nằm trong store nhưng thực tế trỏ ra ngoài. Cần:

- Không theo symbolic link khi duyệt kho nếu không có lý do rõ.
- Kiểm tra từng thành phần đường dẫn theo chính sách.
- Không cho manifest hoặc request cung cấp absolute path.
- Không cho phép .. thoát khỏi root.
- Kiểm soát quyền ghi của thư mục cha.
- Dùng SecureDirectoryStream nếu provider hỗ trợ và cần mở tương đối an toàn.
- Trên Windows, xem xét junction/reparse point và ACL; Files.isSymbolicLink không đại diện cho mọi loại reparse point.

Một lần kiểm tra đường dẫn rồi mở file sau đó vẫn có thể gặp TOCTOU nếu attacker có thể thay đổi thư mục giữa hai bước. Biện pháp chính là bảo vệ quyền ghi thư mục, khóa theo giao thức và dùng API thao tác tương đối an toàn khi có.

## 13. TOCTOU: kiểm tra quyền rồi mới thao tác

TOCTOU (time-of-check to time-of-use) xảy ra khi điều kiện được kiểm tra thay đổi trước lúc sử dụng.

Ví dụ:
1. Ứng dụng kiểm tra resource nằm trong root.
2. Một tiến trình khác thay thế thư mục bằng symbolic link.
3. Ứng dụng mở path.
4. Thao tác có thể chạm vào file ngoài root.

Tương tự, ownership hoặc membership có thể bị thu hồi sau khi policy check nhưng trước khi write. Cần xác định thời điểm authorization có hiệu lực.

Các cách giảm rủi ro:
- Giữ thư mục store chỉ cho service account ghi.
- Dùng lock phù hợp trong khi resolve và thao tác.
- Mở handle an toàn rồi làm việc qua handle nếu API/provider hỗ trợ.
- Kiểm tra lại version/owner trước commit.
- Dùng immutable artifact và manifest để giảm việc sửa file đang đọc.
- Với thao tác dài, xác định policy snapshot hoặc re-check trước điểm commit.

Đối với thao tác nhạy cảm, quyết định cuối nên gắn với transaction/version. Nếu resource đã đổi owner hoặc trạng thái sau khi kiểm tra, từ chối commit và yêu cầu caller thử lại.

## 14. Quyền filesystem cho thư mục dữ liệu

JVM thường chạy dưới một service account chuyên dụng. Thư mục dữ liệu nên được tạo với quyền tối thiểu:

- Service account có quyền đọc/ghi cần thiết.
- User hệ điều hành không liên quan không có quyền truy cập.
- Thư mục chứa secret và key có quyền hẹp hơn.
- Backup account chỉ có quyền cần cho backup.
- Log audit không cho ứng dụng thường sửa hoặc xóa.
- Thư mục staging không cho người dùng khác tạo symlink hoặc thay thế file.

Trên POSIX, có thể dùng owner/group/mode và ACL. Trên Windows, dùng NTFS ACL theo SID và inheritance. Cách áp dụng khác nhau theo filesystem/provider; không giả định một bộ permission portable hoạt động giống nhau ở mọi hệ điều hành.

Không chạy service dưới tài khoản administrator/root nếu không cần. Nếu process có quyền quá rộng, một lỗi path traversal có thể gây hậu quả lớn hơn.

## 15. Java NIO: kiểm tra và đặt POSIX permission

POSIX permission có thể được thiết lập khi tạo file nếu filesystem hỗ trợ:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.attribute.PosixFilePermissions;
import java.nio.file.attribute.FileAttribute;

static Path createPrivateFile(Path path) throws IOException {
    FileAttribute<?> permissions =
        PosixFilePermissions.asFileAttribute(
            PosixFilePermissions.fromString("rw-------")
        );

    return Files.createFile(path, permissions);
}
~~~

Đoạn mã có thể ném UnsupportedOperationException trên filesystem không hỗ trợ POSIX attributes. Không bắt exception rồi âm thầm tạo file công khai. Hãy có policy rõ cho từng platform và xác minh permission sau khi tạo.

Nếu cần tạo thư mục riêng:

~~~java
static Path createPrivateDirectory(Path path) throws IOException {
    FileAttribute<?> permissions =
        PosixFilePermissions.asFileAttribute(
            PosixFilePermissions.fromString("rwx------")
        );

    return Files.createDirectory(path, permissions);
}
~~~

Permission của file mới thường chịu ảnh hưởng của umask hoặc default ACL nếu không chỉ định rõ. Kiểm tra cấu hình thực tế và quyền kế thừa trên thư mục cha.

## 16. Windows ACL và giới hạn tính portable

Windows sử dụng ACL dựa trên security identifier (SID), inheritance và access control entries. Java NIO có các view như AclFileAttributeView khi provider hỗ trợ.

Không nên giả định POSIX mode như rw------- có thể chuyển nguyên nghĩa sang NTFS. Cần kiểm tra:
- Service account SID.
- ACL của thư mục gốc.
- Quyền kế thừa từ thư mục cha.
- Quyền delete trên file và quyền delete-child trên thư mục.
- Quyền thay đổi ACL.
- Quyền backup/restore đặc biệt.

Có thể kiểm tra AclFileAttributeView:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.attribute.AclFileAttributeView;

static boolean supportsAcl(Path path) throws IOException {
    return Files.getFileAttributeView(
        path, AclFileAttributeView.class
    ) != null;
}
~~~

Việc view tồn tại không chứng minh ACL hiện tại đúng. Cần đọc ACL, so với policy triển khai và kiểm thử bằng account thực tế. Nếu provider không hỗ trợ view, dùng quy trình provisioning của hệ điều hành hoặc công cụ triển khai được kiểm soát.

## 17. Quyền của file tạm và atomic replace

Ghi an toàn thường dùng file tạm rồi move để thay thế file đích. File tạm cũng chứa dữ liệu nhạy cảm, nên phải có quyền đúng ngay từ lúc tạo.

Một lỗi thường gặp:
1. Tạo temp file với quyền mặc định rộng.
2. Ghi dữ liệu nhạy cảm.
3. Sau đó mới chmod thành private.
4. Một process khác đã có thể đọc trong khoảng thời gian đó.

Tạo file tạm trong thư mục riêng có quyền hạn chế và đặt permission ngay khi tạo nếu provider hỗ trợ. Không đặt temp file trong thư mục dùng chung có quyền ghi của người dùng không tin cậy.

Khi atomic move thay file cũ, metadata/ACL của file mới có thể thay thế metadata của file cũ tùy filesystem. Không giả định quyền cũ tự được giữ lại. Cần đặt ACL/permission trên temp trước publish và xác minh sau move.

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;
import java.nio.file.attribute.FileAttribute;
import java.nio.file.attribute.PosixFilePermissions;

static void writePrivateReplacement(
        Path directory, Path target, byte[] content) throws IOException {

    Path safeDirectory = directory.toAbsolutePath().normalize();
    Path safeTarget = target.toAbsolutePath().normalize();
    if (!safeDirectory.equals(safeTarget.getParent())) {
        throw new IOException("Target phải nằm trực tiếp trong thư mục được cấp");
    }

    FileAttribute<?> privateMode =
        PosixFilePermissions.asFileAttribute(
            PosixFilePermissions.fromString("rw-------")
        );
    Path temp = Files.createTempFile(
        safeDirectory, ".pending-", ".tmp", privateMode
    );

    boolean published = false;
    try {
        try (FileChannel channel = FileChannel.open(
                temp,
                StandardOpenOption.WRITE,
                StandardOpenOption.TRUNCATE_EXISTING)) {
            ByteBuffer buffer = ByteBuffer.wrap(content);
            while (buffer.hasRemaining()) {
                int count = channel.write(buffer);
                if (count <= 0) {
                    throw new IOException("Ghi temp không tiến triển");
                }
            }
            channel.force(true);
        }

        // Xác minh ACL/permission trên temp trước bước publish.
        Files.move(
            temp,
            safeTarget,
            StandardCopyOption.ATOMIC_MOVE,
            StandardCopyOption.REPLACE_EXISTING
        );
        published = true;
    } finally {
        if (!published) {
            Files.deleteIfExists(temp);
        }
    }
}
~~~

Đây là ví dụ POSIX-specific vì dùng PosixFilePermissions để đặt mode ngay khi tạo temp. Trên Windows, cần dùng NTFS ACL phù hợp; thư mục cha phải được bảo vệ để không có process không tin cậy đọc hoặc thay thế temp trước khi ACL được xác minh. Hàm thực tế cũng phải kiểm tra target thuộc đúng directory. ATOMIC_MOVE có thể không được hỗ trợ; ngoài ra, khi target đã tồn tại, hành vi thay thế trong một atomic move phụ thuộc provider theo hợp đồng của Java. Hãy kiểm thử trên filesystem triển khai và không giả định REPLACE_EXISTING luôn có cùng semantics với mọi provider. Nếu cần chịu mất điện, cần force file và xử lý metadata thư mục theo khả năng nền tảng.

## 18. Quyền DELETE khác quyền WRITE

Trên filesystem, xóa một file thường phụ thuộc quyền của thư mục chứa file và ACL; không đơn giản là quyền write trên chính file. Trên Windows, ACL có thể phân biệt DELETE trên file và DELETE_CHILD trên thư mục. Trên POSIX, quyền write và execute trên thư mục ảnh hưởng việc xóa entry.

Ở lớp ứng dụng, DELETE cũng nên là action riêng. Một user có thể UPDATE nội dung nhưng không được xóa tài liệu. Một user có thể xóa tài liệu do mình sở hữu nhưng không được xóa file audit hoặc manifest.

Không cho phép caller chọn path rồi gọi Files.delete trực tiếp. Hãy resolve resource ID, đọc metadata, authorize DELETE, lấy lock/transaction cần thiết, rồi mới thực hiện soft delete hoặc physical delete.

## 19. Thực hiện xóa an toàn

Quy trình xóa một resource có thể là:

1. Xác thực principal.
2. Resolve resource metadata từ ID.
3. Kiểm tra tenant, owner và trạng thái.
4. Authorize action DELETE.
5. Ghi audit event trước hoặc trong transaction theo policy.
6. Lấy khóa phù hợp.
7. Kiểm tra resource version chưa thay đổi.
8. Ghi tombstone hoặc commit record nếu dùng journal.
9. Force theo durability contract.
10. Chỉ physical delete khi retention và reference policy cho phép.
11. Ghi kết quả audit sau thao tác.

Với file được manifest tham chiếu, không xóa trực tiếp chỉ vì user yêu cầu delete. Có thể cần tạo generation mới bỏ reference, commit generation mới rồi cleanup artifact cũ sau thời gian retention.

## 20. Quyền đọc và chống rò rỉ qua metadata

Ngay cả khi không trả payload, các thao tác sau cũng có thể làm lộ thông tin:

- Liệt kê tên file.
- Trả số lượng record.
- Trả kích thước file.
- Tiết lộ resource có tồn tại hay không.
- Trả lỗi khác nhau cho DENIED và NOT_FOUND.
- Xuất checksum hoặc timestamp có thể dùng để suy ra thay đổi.
- Trả đường dẫn tuyệt đối trong exception.

Policy cần định nghĩa quyền LIST, STAT, EXPORT và READ_METADATA nếu metadata nhạy cảm. Không log token, secret, nội dung file hoặc đường dẫn chứa dữ liệu cá nhân ngoài mức cần thiết.

Với resource ID khó đoán, vẫn phải authorize; ID ngẫu nhiên không thay thế quyền truy cập.

## 21. Audit trail cho quyết định truy cập

Audit log nên ghi lại cả quyết định cho phép và từ chối, nhất là action nhạy cảm:

- Thời điểm.
- Principal ID hoặc service identity.
- Tenant/scope.
- Resource ID hoặc định danh đã giảm nhạy cảm.
- Action.
- Decision ALLOW/DENY.
- Reason code.
- Policy version.
- Request/correlation ID.
- Kết quả thao tác thực tế.

Không ghi payload, password, token hoặc secret. Cần bảo vệ audit log khỏi sửa/xóa bởi user ứng dụng thông thường. Nếu audit log nằm trong cùng process, attacker chiếm quyền process có thể sửa log; hệ thống nhạy cảm có thể cần gửi log tới nơi lưu độc lập.

Phân biệt:
- Authorization decision: policy cho phép hay từ chối.
- Operation result: thao tác filesystem có thành công hay không.

Một quyết định ALLOW không có nghĩa write đã hoàn tất. Một lỗi I/O sau ALLOW cần được ghi riêng.

## 22. Cache quyền và thu hồi quyền

Cache authorization giúp giảm truy vấn metadata nhưng có thể khiến quyền cũ tồn tại sau khi bị thu hồi.

Cần xác định:
- TTL tối đa.
- Policy version hoặc membership version.
- Cách invalidate khi owner/group/role thay đổi.
- Có re-check trước commit cho write/delete không.
- Cách xử lý khi cache hoặc policy service không khả dụng.

Với READ không nhạy cảm, TTL ngắn có thể chấp nhận theo yêu cầu. Với DELETE hoặc EXPORT, nên kiểm tra quyền gần thời điểm thao tác hơn và gắn với resource version/transaction.

Không dùng cache vô thời hạn cho quyền admin hoặc membership. Khi không thể xác minh quyền cho action nhạy cảm, fail closed.

## 23. Service account và tiến trình chạy nền

Background job không có user session tương tác, nhưng vẫn cần principal. Dùng service identity riêng như BACKUP_SERVICE, COMPACTION_SERVICE hoặc RECOVERY_SERVICE.

Không mặc định mọi job nội bộ đều là admin. Ví dụ:

- BACKUP_SERVICE có quyền đọc snapshot đã commit và ghi backup destination.
- COMPACTION_SERVICE đọc segment cũ, ghi segment mới, không được đọc secret.
- RECOVERY_SERVICE có quyền sửa metadata recovery theo phạm vi được cấp.
- AUDIT_EXPORT_SERVICE chỉ đọc audit records và không xóa chúng.

Ghi service principal trong audit log. Nếu job được khởi chạy thay mặt user, ghi cả initiating user và service identity để truy vết.

## 24. Kiểm thử authorization

Kiểm thử phải bao phủ cả quyền được phép và quyền bị từ chối.

| Tình huống | Kết quả mong đợi |
|---|---|
| Owner đọc resource của mình | ALLOW |
| User khác tenant đọc resource | DENY |
| VIEWER cập nhật record | DENY |
| EDITOR cập nhật record trong scope | ALLOW |
| EDITOR xóa resource không sở hữu | DENY theo policy |
| OWNER xóa resource của mình | ALLOW nếu trạng thái cho phép |
| READ nhưng không LIST | Đọc ID đã biết được phép, liệt kê bị từ chối |
| READ nhưng không EXPORT | Đọc đơn lẻ được phép, export bị từ chối |
| Principal inactive | DENY |
| Membership không tải được | DENY/ERROR fail closed |
| Owner đổi giữa check và commit | Re-check/version conflict |
| Path chứa ../ | Từ chối trước khi mở |
| Symlink trỏ ra ngoài root | Từ chối và audit security event |
| Temp file permission sai | Không publish |
| Atomic replace làm đổi ACL | Kiểm tra sau move và từ chối nếu không đạt |
| User cố xóa audit log | DENY |
| Background service không đủ scope | DENY |
| Cache quyền cũ sau revoke | Invalidate hoặc từ chối theo TTL/policy version |

Nên có unit test cho policy matrix và integration test chạy dưới tài khoản hệ điều hành thực tế. Test trên một user admin duy nhất không chứng minh ACL triển khai đúng.

## 25. Quy trình xử lý một thao tác đọc/ghi/xóa

Một service method có thể theo luồng:

~~~text
Request
  |
  v
Authentication context
  |
  v
Resolve resource metadata
  |
  v
Load policy attributes
  |
  v
Authorize principal + action + resource
  |
  +---- DENY ----> Audit + reject
  |
  v
Acquire lock / verify resource version
  |
  v
Perform filesystem operation
  |
  v
Force / commit if required
  |
  v
Audit operation result
  |
  v
Return response
~~~

Với thao tác READ, có thể mở file sau authorization và kiểm tra file identity/path theo chính sách. Với UPDATE/DELETE, cần gắn quyết định với version hoặc lock để tránh resource thay đổi giữa check và commit.

## 26. Những nguyên tắc cần giữ trong mã nguồn

- Principal phải đến từ authentication context đáng tin cậy, không lấy userId tùy ý từ request.
- Phân biệt application authorization với filesystem permission.
- Mô hình hóa rõ principal, resource và action.
- Deny by default và fail closed khi thiếu dữ liệu policy.
- Tách READ, LIST, EXPORT, UPDATE, DELETE và RESTORE.
- Kết hợp RBAC với owner, tenant, group và trạng thái resource.
- Kiểm tra quyền tại service/repository boundary cho mọi đường vào.
- Không nhận absolute path từ caller; ánh xạ resource ID dưới root đã cấu hình.
- Chặn path traversal và kiểm soát symlink/junction/reparse point.
- Bảo vệ thư mục store khỏi tiến trình không tin cậy để giảm TOCTOU.
- Tạo temp file với permission đúng trước khi ghi dữ liệu nhạy cảm.
- Xác minh ACL/permission sau atomic replace vì metadata file mới có thể khác file cũ.
- Dùng service identity riêng cho backup, recovery và compaction.
- Audit cả ALLOW, DENY và kết quả I/O; không ghi secret hoặc payload.
- Kiểm soát TTL và invalidate authorization cache khi quyền bị thu hồi.
- Kiểm thử policy matrix và filesystem ACL trên từng nền tảng triển khai.

Xác định quyền đọc, ghi và xóa theo người dùng ứng dụng là trách nhiệm của lớp authorization trong ứng dụng. Filesystem bảo vệ thư mục và file theo danh tính tiến trình; policy ứng dụng giới hạn từng principal theo resource và action. Khi kết hợp deny-by-default, least privilege, kiểm tra ở mọi đường vào, xử lý đường dẫn an toàn, quyền đúng cho file tạm và audit trail, kho dữ liệu có thể bảo vệ được cả nội dung lẫn các thao tác thay đổi hoặc xóa dữ liệu.

