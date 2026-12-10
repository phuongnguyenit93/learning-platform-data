# Bảo đảm cùng chính sách phân quyền khi use case được gọi từ nhiều adapter

## Mục tiêu

Sau bài học, người học có thể:

- Phân biệt **xác thực** (ai đang gọi) với **ủy quyền** (người đó được làm gì trên tài nguyên nào).
- Đặt kiểm tra quyền tài nguyên ở use case/domain để HTTP, CLI và message adapter dùng cùng chính sách.
- Truyền danh tính đã được xác minh qua kiểu dữ liệu application, không đưa Principal, Authentication hoặc SecurityContext vào lõi.
- Bảo vệ tenant/resource scope, tránh tin actor ID do client tự khai và tránh truy cập thẳng repository bỏ qua policy.
- Kiểm thử quyền cho nhiều actor và nhiều kênh gọi, kể cả trường hợp bị từ chối.

## 1. Xác thực ở adapter, chính sách tài nguyên ở use case

**Authentication** xác minh danh tính: token/chữ ký/session có hợp lệ không? **Authorization** quyết định danh tính đó được phép thực hiện hành động cụ thể nào trên tài nguyên nào.

Một HTTP controller có thể yêu cầu đăng nhập bằng security filter hoặc @PreAuthorize, nhưng các cơ chế đó chỉ bảo vệ **đường vào HTTP**. Cùng use case có thể được gọi từ REST controller, lệnh CLI dành cho nhân viên, message consumer, scheduler hoặc một use case khác.

Nếu quy tắc “chỉ chủ sở hữu hoặc editor của tài liệu trong cùng tenant mới được sửa” chỉ nằm trong controller, CLI và message consumer có thể bỏ qua nó.

| Trách nhiệm | Vị trí phù hợp |
| --- | --- |
| Xác minh token, session, chữ ký message | Inbound adapter / security infrastructure |
| Chuyển principal đã xác minh thành actor ID/tenant ID | Inbound adapter |
| Quyết định actor có quyền sửa tài liệu cụ thể | Domain/use case hoặc policy phía trong |
| Đọc quyền động từ IAM/ACL bên ngoài | Output port; application vẫn quyết định cách áp dụng kết quả |
| Trả 401, 403, 404 hoặc mã lỗi HTTP | HTTP presenter/controller |
| Ghi audit/security event | Application port và adapter theo yêu cầu nghiệp vụ |

**Nguyên tắc:** mọi adapter có thể có cách xác thực riêng, nhưng khi gọi cùng một use case, chúng phải cung cấp danh tính tin cậy và đi qua cùng quyết định phân quyền của application.

## 2. Ví dụ: sửa tài liệu trong tenant

Giả định chính sách:

1. Một actor chỉ truy cập tài liệu trong tenant của mình.
2. Chủ sở hữu hoặc editor được thêm vào tài liệu mới có quyền sửa.
3. Tài liệu đã ARCHIVED không thể sửa.
4. Từ chối quyền không được ghi nội dung.
5. Ghi dùng version để không ghi đè một thay đổi đồng thời.

Đây là quy tắc minh họa; hệ thống thực tế có thể có role quản trị, chia sẻ theo nhóm hoặc policy engine. Hãy diễn đạt các quyền đó bằng chính sách rõ ràng thay vì rải điều kiện ở từng controller.

### Danh tính application không phụ thuộc framework

~~~java
// application/ActorContext.java
package example.application;

public record ActorContext(String actorId, String tenantId) {
    public ActorContext {
        if (actorId == null || actorId.isBlank()
                || tenantId == null || tenantId.isBlank()) {
            throw new IllegalArgumentException("INVALID_ACTOR_CONTEXT");
        }
    }
}
~~~

ActorContext chỉ mang dữ liệu cần cho use case. Nó không phải bằng chứng mật mã rằng người gọi đã được xác thực: **inbound adapter chịu trách nhiệm chỉ tạo context từ identity đã xác minh**. Không lấy actorId/tenantId từ body hoặc query do client tự khai.

### Domain sở hữu quy tắc quyền gắn với tài liệu

~~~java
// domain/Document.java
package example.domain;

import java.util.Set;

public record Document(
        String id,
        String tenantId,
        String ownerId,
        Set<String> editorIds,
        String title,
        Status status
) {
    public enum Status { DRAFT, PUBLISHED, ARCHIVED }

    public Document {
        editorIds = Set.copyOf(editorIds);
        if (id == null || tenantId == null || ownerId == null
                || title == null || status == null) {
            throw new IllegalArgumentException("INVALID_DOCUMENT");
        }
    }

    public boolean canBeEditedBy(String actorId, String actorTenantId) {
        if (!tenantId.equals(actorTenantId)) return false;
        boolean isOwner = ownerId.equals(actorId);
        boolean isEditor = editorIds.contains(actorId);
        return (isOwner || isEditor) && status != Status.ARCHIVED;
    }

    public Document rename(String newTitle) {
        if (status == Status.ARCHIVED) {
            throw new IllegalStateException("DOCUMENT_ARCHIVED");
        }
        if (newTitle == null || newTitle.isBlank()
                || newTitle.length() > 160) {
            throw new IllegalArgumentException("INVALID_TITLE");
        }
        return new Document(
            id, tenantId, ownerId, editorIds,
            newTitle.trim(), status
        );
    }
}
~~~

Domain nhận các giá trị actorId/tenantId thuần, không import application hoặc security framework. Quyền sửa gắn với owner/editor và trạng thái tài liệu nên được giữ cạnh dữ liệu miền mà nó bảo vệ.

## 3. Use case thực thi cùng một chính sách cho mọi adapter

Repository port nên hỗ trợ truy vấn có tenant scope. Không nên tải một tài liệu bất kỳ bằng ID toàn cục rồi để presenter tự quyết định actor có được xem hay không.

~~~java
// application/DocumentRepository.java
package example.application;

import example.domain.Document;
import java.util.Optional;

public interface DocumentRepository {
    Optional<LoadedDocument> find(String tenantId, String documentId);
    // Adapter phải kiểm tra cả tenant và version tại thời điểm ghi.
    boolean saveIfVersionMatches(Document document, long expectedVersion);
}

// application/LoadedDocument.java
package example.application;
import example.domain.Document;
public record LoadedDocument(Document document, long version) {}
~~~

~~~java
// application/EditDocumentResult.java
package example.application;

public enum EditDocumentResult {
    UPDATED, NOT_FOUND, FORBIDDEN, CONFLICT, INVALID_TITLE
}
~~~

~~~java
// application/EditDocument.java
package example.application;

import example.domain.Document;

public final class EditDocument {
    private final DocumentRepository documents;

    public EditDocument(DocumentRepository documents) {
        this.documents = java.util.Objects.requireNonNull(documents);
    }

    public EditDocumentResult execute(
            ActorContext actor, String documentId, String newTitle
    ) {
        java.util.Objects.requireNonNull(actor);
        var loaded = documents.find(actor.tenantId(), documentId);
        if (loaded.isEmpty()) return EditDocumentResult.NOT_FOUND;

        var snapshot = loaded.orElseThrow();
        Document current = snapshot.document();
        if (!current.canBeEditedBy(actor.actorId(), actor.tenantId())) {
            return EditDocumentResult.FORBIDDEN;
        }

        final Document changed;
        try {
            changed = current.rename(newTitle);
        } catch (IllegalArgumentException ex) {
            return EditDocumentResult.INVALID_TITLE;
        }
        boolean saved = documents.saveIfVersionMatches(
            changed, snapshot.version()
        );
        return saved
            ? EditDocumentResult.UPDATED
            : EditDocumentResult.CONFLICT;
    }
}
~~~

Đây là một điểm kiểm tra quyền dùng chung. HTTP, CLI và message adapter không được tự triển khai lại phép kiểm tra owner/editor; chúng gọi EditDocument.execute. Repository cũng nhận tenantId để truy vấn có scope, tạo thêm lớp bảo vệ khi truy cập dữ liệu.

**Lưu ý:** NOT_FOUND và FORBIDDEN được tách để dễ hiểu policy. Nếu không muốn tiết lộ tài liệu có tồn tại trong tenant hay không, use case/API có thể trả cùng một kết quả công khai cho hai trường hợp. Quyết định chống dò tài nguyên phải nhất quán ở mọi adapter.

## 4. Adapter ánh xạ identity, không tự quyết định lại quyền

### HTTP adapter

~~~java
@RestController
public class DocumentController {
    private final EditDocument editDocument;
    private final ActorMapper actorMapper;

    public DocumentController(
            EditDocument editDocument, ActorMapper actorMapper
    ) {
        this.editDocument = editDocument;
        this.actorMapper = actorMapper;
    }

    @PutMapping("/documents/{id}")
    public ResponseEntity<?> edit(
            @PathVariable String id,
            @RequestBody EditDocumentBody body,
            Principal principal
    ) {
        if (principal == null) {
            return ResponseEntity.status(401).build();
        }
        // principal phải đến từ security middleware đã xác minh.
        ActorContext actor = actorMapper.from(principal);
        var result = editDocument.execute(actor, id, body.title());
        return switch (result) {
            case UPDATED -> ResponseEntity.noContent().build();
            case NOT_FOUND -> ResponseEntity.notFound().build();
            case FORBIDDEN -> ResponseEntity.status(403).build();
            case CONFLICT -> ResponseEntity.status(409).build();
            case INVALID_TITLE -> ResponseEntity.badRequest().build();
        };
    }
}
~~~

Đây là fragment; ActorMapper là adapter chuyển identity đã xác minh thành ActorContext. Không lấy tenantId từ body và không coi @PreAuthorize("isAuthenticated()") là kiểm tra quyền sửa tài liệu. Annotation có thể chặn coarse-grained permission, nhưng use case vẫn kiểm tra quyền theo resource.

### CLI adapter

CLI phải xác minh người vận hành bằng cơ chế được phép của môi trường (ví dụ phiên đăng nhập nội bộ hoặc service identity). Sau đó nó gọi cùng use case:

~~~java
ActorContext actor = verifiedOperator.toActorContext();
EditDocumentResult result =
    editDocument.execute(actor, documentId, newTitle);
~~~

CLI không được bỏ qua kiểm tra vì “chỉ nhân viên mới chạy được lệnh”. Quyền truy cập máy/terminal và quyền sửa một tài liệu cụ thể là hai lớp khác nhau.

### Message adapter

Consumer phải xác minh producer/credential hoặc chữ ký message, kiểm tra tenant và actor claims theo hợp đồng tin cậy, rồi gọi use case. Không tin trường actorId trong payload chỉ vì message đến từ broker.

~~~java
// Pseudocode: decoder xác minh nguồn message trước khi tạo actor.
VerifiedCommand command = verifier.verifyAndDecode(payload);
ActorContext actor = new ActorContext(
    command.actorId(), command.tenantId()
);
editDocument.execute(actor, command.documentId(), command.title());
~~~

Nếu đây là tác vụ hệ thống, dùng service identity và policy riêng có tên rõ ràng; không giả làm owner của tài liệu hoặc truyền actor ID cố định để lách quyền.

## 5. Khi cần quyền động từ IAM/ACL bên ngoài

Quy tắc owner/editor có thể nằm trong aggregate. Nếu quyền đến từ hệ thống tổ chức, nhóm hoặc policy engine bên ngoài, application có thể định nghĩa port:

~~~java
// application/ExternalDocumentGrants.java
package example.application;

public interface ExternalDocumentGrants {
    boolean mayEdit(String actorId, String tenantId, String documentId);
}
~~~

Use case vẫn quyết định cách kết hợp quyền:

- Tài liệu phải thuộc tenant của actor.
- Actor phải là owner/editor theo domain hoặc có grant hợp lệ theo policy đã công bố.
- Tài liệu ARCHIVED luôn từ chối nếu đây là invariant không thể override.

Ví dụ phần quyết định trong use case khi có port này:

~~~java
if (!current.tenantId().equals(actor.tenantId())
        || current.status() == Document.Status.ARCHIVED) {
    return EditDocumentResult.FORBIDDEN;
}
boolean allowedByDocument = current.canBeEditedBy(
    actor.actorId(), actor.tenantId()
);
boolean allowedByGrant = grants.mayEdit(
    actor.actorId(), actor.tenantId(), current.id()
);
if (!allowedByDocument && !allowedByGrant) {
    return EditDocumentResult.FORBIDDEN;
}
~~~

Đoạn này là phần mở rộng thay cho bước kiểm tra quyền owner/editor trong use case trước đó; không cộng dồn hai đoạn. Kiểm tra tenant và trạng thái ARCHIVED trước để grant ngoài không vô tình vượt invariant cứng.

Adapter của port có thể gọi IAM/ACL service và chuẩn hóa lỗi. Nếu IAM timeout, **không được mặc định cho phép** (fail open) trừ khi có quyết định rủi ro được phê duyệt rõ ràng; thông thường nên từ chối an toàn và trả lỗi dependency unavailable để có thể retry.

Không tạo port chỉ để chuyển một phép so sánh owner đơn giản ra ngoài. Đặt policy nơi có đủ dữ liệu và quyền sở hữu nghiệp vụ; chỉ đưa ra port khi thật sự cần dữ liệu/dịch vụ bên ngoài.

## 6. Kiểm thử tính nhất quán giữa các adapter

### Unit test: cùng policy cho actor hợp lệ và không hợp lệ

~~~java
import java.util.Set;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class EditDocumentTest {
    static final class FakeDocumentRepository
            implements DocumentRepository {
        private Document stored;
        private long version = 1L;
        private int writes;

        FakeDocumentRepository(Document document) {
            this.stored = document;
        }

        @Override
        public java.util.Optional<LoadedDocument> find(
                String tenantId, String documentId
        ) {
            if (!stored.id().equals(documentId)
                    || !stored.tenantId().equals(tenantId)) {
                return java.util.Optional.empty();
            }
            return java.util.Optional.of(
                new LoadedDocument(stored, version)
            );
        }

        @Override
        public boolean saveIfVersionMatches(
                Document changed, long expectedVersion
        ) {
            writes++;
            if (expectedVersion != version
                    || !stored.id().equals(changed.id())
                    || !stored.tenantId().equals(changed.tenantId())) {
                return false;
            }
            stored = changed;
            version++;
            return true;
        }

        int writeCount() { return writes; }
    }

    private static Document document(
            String id, String tenant, String owner,
            Set<String> editors, Document.Status status
    ) {
        return new Document(
            id, tenant, owner, editors, "Tiêu đề ban đầu", status
        );
    }

    @Test
    void editorCanEditDocumentInSameTenant() {
        var repository = new FakeDocumentRepository(
            document("d-1", "t-1", "owner", Set.of("editor"),
                     Document.Status.DRAFT)
        );
        var useCase = new EditDocument(repository);

        var result = useCase.execute(
            new ActorContext("editor", "t-1"), "d-1", "Tiêu đề mới"
        );

        assertEquals(EditDocumentResult.UPDATED, result);
    }

    @Test
    void otherTenantCannotEditEvenWithSameActorId() {
        var repository = new FakeDocumentRepository(
            document("d-1", "t-1", "owner", Set.of("editor"),
                     Document.Status.DRAFT)
        );
        var result = new EditDocument(repository).execute(
            new ActorContext("editor", "t-2"), "d-1", "Tiêu đề mới"
        );
        assertEquals(EditDocumentResult.NOT_FOUND, result);
        assertEquals(0, repository.writeCount());
    }

    @Test
    void deniedActorNeverWrites() {
        var repository = new FakeDocumentRepository(
            document("d-1", "t-1", "owner", Set.of(),
                     Document.Status.DRAFT)
        );
        var result = new EditDocument(repository).execute(
            new ActorContext("stranger", "t-1"), "d-1", "Sửa trái phép"
        );
        assertEquals(EditDocumentResult.FORBIDDEN, result);
        assertEquals(0, repository.writeCount());
    }
}
~~~

FakeDocumentRepository là fake của port, lưu bản sao và đếm lệnh ghi. Các test chứng minh use case không gọi write khi bị từ chối; chúng không cần Spring Security hoặc database.

### Test adapter phải kiểm tra ánh xạ danh tính

| Adapter | Bằng chứng cần kiểm tra |
| --- | --- |
| HTTP | Principal đã xác minh được map đúng actor/tenant; body không thể ghi đè identity |
| CLI | Operator/service identity được xác minh; lệnh gọi đúng input boundary |
| Message | Producer/chữ ký được xác minh; actor/tenant payload không được tin mù quáng |
| Repository | Query luôn scope theo tenant; update có version và tenant condition |
| Policy port | Grant hợp lệ được áp dụng; timeout/lỗi không biến thành allow |

Nên có một bộ policy contract test dùng chung cho implementation của policy port nếu có nhiều adapter triển khai. Với cùng actor, tenant, document và grants, mọi implementation phải cho kết quả tương đương.

## 7. Lỗi thiết kế thường gặp

| Anti-pattern | Rủi ro | Điều chỉnh |
| --- | --- | --- |
| Chỉ dùng @PreAuthorize trên controller | CLI/message bypass policy | Use case kiểm tra quyền tài nguyên |
| Lấy actorId/tenantId từ request body | Mạo danh hoặc truy cập chéo tenant | Lấy từ identity đã xác minh |
| Controller gọi repository trực tiếp | Bỏ qua use case và policy | Mọi inbound adapter gọi input boundary |
| Message consumer tin actor claim tùy ý | Producer giả mạo danh tính | Xác minh producer và hợp đồng message |
| IAM lỗi thì cho phép truy cập | Fail open | Fail closed hoặc policy fallback được phê duyệt |
| Kiểm tra quyền sau khi ghi | Side effect trái phép | Authorize trước mọi mutation |
| Query theo ID mà không có tenant scope | Rò dữ liệu tenant khác | Scope query và kiểm tra quyền trong core |

## Ghi nhớ

**Xác thực có thể khác nhau theo adapter; chính sách phân quyền tài nguyên phải nhất quán ở use case/domain.** Inbound adapter xác minh danh tính và ánh xạ thành actor context tin cậy. Use case kiểm tra quyền trên tài nguyên, tenant và trạng thái trước khi gọi port ghi dữ liệu.

Kiểm thử phải chứng minh cả hai phía: actor hợp lệ thực hiện được thao tác, actor không hợp lệ không thể gây side effect qua bất kỳ adapter nào. HTTP annotation là lớp bảo vệ bổ sung; nó không thay thế chính sách mà application sở hữu.
