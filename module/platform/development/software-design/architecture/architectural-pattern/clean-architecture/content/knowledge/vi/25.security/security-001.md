# Phân biệt xác thực tại biên với phân quyền theo chính sách nghiệp vụ

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt xác thực danh tính (authentication) với phân quyền (authorization).
- Đặt việc kiểm tra credential và token ở adapter đầu vào, đồng thời giữ quyết định truy cập trong application/domain.
- Truyền danh tính đã xác minh vào use case mà không tin user ID hoặc role do client tự khai báo.
- Thiết kế policy kiểm soát quyền theo actor, tenant, tài nguyên và trạng thái nghiệp vụ.
- Kiểm thử cả đường đi hợp lệ, bị từ chối và các trường hợp truy cập chéo tenant.

Trong Clean Architecture, bảo mật là một phần của ranh giới và chính sách ứng dụng. Framework có thể xác minh token, nhưng không nên trở thành nơi duy nhất quyết định ai được xem, sửa, duyệt hoặc xóa một tài nguyên nghiệp vụ.

## 1. Xác thực và phân quyền giải quyết hai câu hỏi khác nhau

**Xác thực (authentication)** trả lời: “Yêu cầu này đến từ danh tính nào?”. Hệ thống kiểm tra credential, chữ ký token hoặc danh tính của dịch vụ gọi. Kết quả là một principal đáng tin cậy, chẳng hạn người dùng có ID, tenant đang hoạt động hoặc service account.

**Phân quyền (authorization)** trả lời: “Danh tính này được phép thực hiện hành động nào trên tài nguyên nào, trong điều kiện nào?”. Quyết định có thể phụ thuộc vai trò, quyền được cấp, chủ sở hữu tài nguyên, tenant, trạng thái đơn hàng, quan hệ chia sẻ hoặc quy tắc phê duyệt.

| Khía cạnh | Xác thực | Phân quyền |
|---|---|---|
| Câu hỏi | Ai đang gọi? | Có được làm việc này không? |
| Đầu vào | Password, session, API key, token, chứng thư dịch vụ | Actor đã xác thực, hành động, tài nguyên và ngữ cảnh |
| Kết quả | Principal/identity đã xác minh hoặc từ chối | Cho phép hoặc từ chối hành động |
| Vị trí thường gặp | Security adapter, gateway, middleware | Application use case và domain policy |
| Ví dụ | Xác minh chữ ký JWT và thời hạn | Chỉ chủ sở hữu hoặc người được chia sẻ mới xem tài liệu |

Một người dùng đăng nhập thành công vẫn có thể không được xem tài liệu của người khác. Ngược lại, việc ẩn nút “Xóa” trên giao diện không chứng minh rằng request xóa đã được phân quyền đúng.

Luồng điển hình:

~~~text
HTTP request + credential
          |
          v
Authentication adapter
  - xác minh token/session
  - kiểm tra issuer, audience, expiry
          |
          v
Verified principal
          |
          v
Inbound adapter
  - ánh xạ principal thành ActorContext
  - tạo command từ request
          |
          v
Application use case
  - tải tài nguyên
  - gọi authorization policy
          |
          v
Domain policy
  - kiểm tra owner, tenant, grant, trạng thái
          |
     allow / deny
          |
          v
Use case result -> HTTP/UI response
~~~

Mũi tên biểu thị luồng xử lý. Adapter xử lý giao thức và xác minh danh tính; use case phối hợp việc truy cập; domain bảo vệ chính sách nghiệp vụ có ý nghĩa cốt lõi.

## 2. Xác thực tại biên: tạo danh tính đáng tin cậy

### 2.1. Kiểm tra credential và token

Với ứng dụng web dùng OpenID Connect/OAuth 2.0, identity provider phát hành token sau quá trình xác thực. Resource server phải xác minh token trước khi tạo principal:

- Chữ ký hợp lệ theo khóa và thuật toán được cho phép.
- Issuer đúng với identity provider được tin cậy.
- Audience chứa API đích.
- Thời hạn hợp lệ; kiểm tra các claim thời gian như exp và nbf.
- Token có đúng loại và mục đích sử dụng; không dùng ID token như access token nếu hợp đồng không cho phép.
- Các claim bắt buộc như subject hoặc tenant được kiểm tra trước khi ánh xạ.

Chỉ giải mã JWT để đọc payload không phải là xác thực. Payload có thể bị sửa nếu chữ ký không được xác minh. Không chấp nhận token hết hạn, token sai issuer/audience hoặc thuật toán không được phép.

API key, session cookie và chứng thư mTLS có cách xác minh khác nhau, nhưng nguyên tắc vẫn giống nhau: adapter phải kiểm tra bằng cơ chế tin cậy trước khi gắn một danh tính vào request.

### 2.2. Ánh xạ principal sang kiểu dữ liệu của application

Application không nên phụ thuộc vào kiểu Jwt, Authentication, HttpServletRequest hoặc API của Spring Security. Adapter chuyển principal đã xác minh thành một kiểu dữ liệu độc lập:

~~~java
package com.acme.docs.application.security;

import com.acme.docs.domain.TenantId;
import com.acme.docs.domain.UserId;
import java.util.Objects;

public record ActorContext(UserId userId, TenantId tenantId) {
    public ActorContext {
        Objects.requireNonNull(userId);
        Objects.requireNonNull(tenantId);
    }
}
~~~

Các ID thuộc domain:

~~~java
package com.acme.docs.domain;

public record UserId(String value) {
    public UserId {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("User ID is required");
        }
    }
}
~~~

~~~java
package com.acme.docs.domain;

public record TenantId(String value) {
    public TenantId {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Tenant ID is required");
        }
    }
}
~~~

Adapter dùng principal đã được framework xác minh để tạo ActorContext:

~~~java
package com.acme.docs.adapter.in.web;

import com.acme.docs.application.security.ActorContext;
import com.acme.docs.domain.TenantId;
import com.acme.docs.domain.UserId;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.stereotype.Component;

@Component
final class JwtActorMapper {
    ActorContext toActor(Jwt verifiedJwt) {
        var subject = verifiedJwt.getSubject();
        var tenant = verifiedJwt.getClaimAsString("tenant_id");

        if (subject == null || subject.isBlank()
                || tenant == null || tenant.isBlank()) {
            throw new InvalidPrincipalException();
        }

        return new ActorContext(
            new UserId(subject),
            new TenantId(tenant)
        );
    }
}
~~~

Lỗi principal thiếu claim bắt buộc thuộc adapter xác thực và được ánh xạ thành phản hồi từ chối phù hợp:

~~~java
package com.acme.docs.adapter.in.web;

import org.springframework.security.core.AuthenticationException;

final class InvalidPrincipalException extends AuthenticationException {
    InvalidPrincipalException() {
        super("Required identity claims are missing");
    }
}
~~~

Ở đây, Jwt phải là principal do resource server đã xác minh chữ ký, issuer, audience và thời hạn. JwtActorMapper chỉ ánh xạ claim đã được tin cậy; nó không tự xác thực token bằng cách đọc payload.

Không nhận userId, tenantId hoặc role từ JSON body rồi coi đó là danh tính của người gọi. Nếu người dùng được phép chọn tenant đang hoạt động, adapter hoặc application phải kiểm tra họ thực sự là thành viên của tenant đó trước khi tạo context cho use case. Không mặc định claim do client tự gửi là đáng tin.

### 2.3. Mỗi adapter đầu vào phải thiết lập actor

REST controller, GraphQL resolver, web form handler, CLI và message consumer có thể dùng cơ chế xác thực khác nhau. Tất cả đều phải tạo ActorContext từ nguồn danh tính đã xác minh trước khi gọi use case.

Với tác vụ nền, actor có thể là service account hoặc system actor. Không giả lập một người dùng thật để tiện gọi use case. Nếu message cần giữ danh tính người khởi tạo ban đầu, phải xác minh nguồn phát, tính toàn vẹn và quy tắc truyền tiếp danh tính đó; message không được tự khai báo một user ID tùy ý rồi trở thành bằng chứng xác thực.

## 3. Phân quyền theo chính sách nghiệp vụ

### 3.1. Không đồng nhất role với quyền truy cập tài nguyên

Role như ADMIN, SUPPORT hoặc CUSTOMER hữu ích để biểu diễn nhóm quyền rộng. Nhưng chỉ kiểm tra role thường chưa đủ cho quyết định truy cập cụ thể.

Ví dụ, hai người đều có role CUSTOMER nhưng chỉ chủ sở hữu hoặc người được chia sẻ mới được đọc một tài liệu. Một nhân viên SUPPORT có thể xem tài liệu trong tenant được giao nhưng không được truy cập tenant khác. Một người có quyền sửa tài liệu vẫn không được sửa nếu tài liệu đã bị khóa theo quy trình nghiệp vụ.

Các yếu tố thường tham gia policy:

- Actor: người dùng, dịch vụ, role hoặc quyền đã được xác minh.
- Action: read, update, approve, cancel, export.
- Resource: tài liệu, đơn hàng, tài khoản hoặc aggregate cụ thể.
- Context: tenant, quan hệ sở hữu, grant, thời gian hoặc trạng thái nghiệp vụ.

RBAC (Role-Based Access Control) hỗ trợ quyền theo role. ABAC (Attribute-Based Access Control) đánh giá thuộc tính của actor, resource và context. Hệ thống thực tế thường kết hợp hai cách: role cung cấp quyền nền, policy tài nguyên kiểm tra owner, tenant, trạng thái và grant cụ thể.

### 3.2. Đặt quy tắc truy cập cốt lõi trong domain policy

Giả sử tài liệu chỉ được đọc bởi chủ sở hữu hoặc người được chia sẻ, và mọi truy cập phải thuộc cùng tenant.

Các ID tài liệu:

~~~java
package com.acme.docs.domain;

public record DocumentId(String value) {
    public DocumentId {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Document ID is required");
        }
    }
}
~~~

Domain model giữ dữ liệu cần thiết:

~~~java
package com.acme.docs.domain;

import java.util.Objects;
import java.util.Set;

public final class Document {
    private final DocumentId id;
    private final TenantId tenantId;
    private final UserId ownerId;
    private final Set<UserId> readers;
    private final String title;

    public Document(
        DocumentId id,
        TenantId tenantId,
        UserId ownerId,
        Set<UserId> readers,
        String title
    ) {
        this.id = Objects.requireNonNull(id);
        this.tenantId = Objects.requireNonNull(tenantId);
        this.ownerId = Objects.requireNonNull(ownerId);
        this.readers = Set.copyOf(readers);
        this.title = Objects.requireNonNull(title);
    }

    public DocumentId id() { return id; }
    public TenantId tenantId() { return tenantId; }
    public UserId ownerId() { return ownerId; }
    public String title() { return title; }

    public boolean isSharedWith(UserId userId) {
        return readers.contains(userId);
    }
}
~~~

Policy là logic thuần domain, không biết JWT, HTTP hay framework:

~~~java
package com.acme.docs.domain;

public final class DocumentAccessPolicy {
    public boolean canRead(
        Document document,
        UserId actorId,
        TenantId actorTenant
    ) {
        boolean sameTenant =
            document.tenantId().equals(actorTenant);

        boolean owner =
            document.ownerId().equals(actorId);

        return sameTenant
            && (owner || document.isSharedWith(actorId));
    }
}
~~~

Policy này thể hiện một quy tắc nghiệp vụ cụ thể. Khi hệ thống thay cách đăng nhập hoặc chuyển từ REST sang GraphQL, quy tắc owner/share/tenant vẫn giữ nguyên. Nếu nghiệp vụ bổ sung quyền quản trị, thời hạn chia sẻ hoặc trạng thái khóa, hãy mở rộng policy và kiểm thử các trường hợp mới tại domain.

### 3.3. Use case thực thi kiểm tra trên tài nguyên thật

Application tải tài nguyên qua output port, sau đó gọi policy. Không quyết định quyền chỉ từ document ID hoặc role được gửi trong request.

Hợp đồng application:

~~~java
package com.acme.docs.application;

import com.acme.docs.domain.DocumentId;

public record GetDocumentCommand(DocumentId documentId) {}
~~~

~~~java
package com.acme.docs.application;

import com.acme.docs.domain.DocumentId;

public record GetDocumentResult(DocumentId id, String title) {}
~~~

~~~java
package com.acme.docs.application.port.out;

import com.acme.docs.domain.Document;
import com.acme.docs.domain.DocumentId;
import java.util.Optional;

public interface DocumentRepository {
    Optional<Document> findById(DocumentId id);
}
~~~

~~~java
package com.acme.docs.application.port.in;

import com.acme.docs.application.GetDocumentCommand;
import com.acme.docs.application.GetDocumentResult;
import com.acme.docs.application.security.ActorContext;

public interface GetDocumentUseCase {
    GetDocumentResult execute(
        GetDocumentCommand command,
        ActorContext actor
    );
}
~~~

Các lỗi của use case cũng thuộc application:

~~~java
package com.acme.docs.application;

public final class DocumentNotFoundException extends RuntimeException {}
~~~

~~~java
package com.acme.docs.application;

public final class AccessDeniedException extends RuntimeException {}
~~~

Use case phối hợp repository và domain policy:

~~~java
package com.acme.docs.application.service;

import com.acme.docs.application.AccessDeniedException;
import com.acme.docs.application.DocumentNotFoundException;
import com.acme.docs.application.GetDocumentCommand;
import com.acme.docs.application.GetDocumentResult;
import com.acme.docs.application.port.in.GetDocumentUseCase;
import com.acme.docs.application.port.out.DocumentRepository;
import com.acme.docs.application.security.ActorContext;
import com.acme.docs.domain.DocumentAccessPolicy;

public final class GetDocumentService implements GetDocumentUseCase {
    private final DocumentRepository documents;
    private final DocumentAccessPolicy accessPolicy;

    public GetDocumentService(
        DocumentRepository documents,
        DocumentAccessPolicy accessPolicy
    ) {
        this.documents = documents;
        this.accessPolicy = accessPolicy;
    }

    @Override
    public GetDocumentResult execute(
        GetDocumentCommand command,
        ActorContext actor
    ) {
        var document = documents.findById(command.documentId())
            .orElseThrow(DocumentNotFoundException::new);

        boolean allowed = accessPolicy.canRead(
            document,
            actor.userId(),
            actor.tenantId()
        );

        if (!allowed) {
            throw new AccessDeniedException();
        }

        return new GetDocumentResult(
            document.id(),
            document.title()
        );
    }
}
~~~

Use case không trả domain entity trực tiếp. Nó tạo GetDocumentResult thuộc application sau khi policy cho phép. Controller có thể ánh xạ AccessDeniedException thành 403; trong hệ thống cần che giấu sự tồn tại của tài nguyên, adapter có thể trả cùng phản hồi 404 cho cả tài nguyên không tồn tại và tài nguyên người gọi không được phép xem.

Nếu policy cần thông tin động như membership hiện tại, trạng thái hợp đồng hoặc quyền được thu hồi, application tải dữ kiện đó qua output port rồi đưa vào policy. Không dựa hoàn toàn vào role claim cũ trong token khi nghiệp vụ yêu cầu quyền có hiệu lực thu hồi ngay.

## 4. Gọi use case từ REST mà không làm rò rỉ security framework

Controller lấy principal đã xác thực, ánh xạ actor, tạo command và gọi input port:

~~~java
package com.acme.docs.adapter.in.web;

import com.acme.docs.application.GetDocumentCommand;
import com.acme.docs.application.GetDocumentResult;
import com.acme.docs.application.port.in.GetDocumentUseCase;
import com.acme.docs.application.security.ActorContext;
import com.acme.docs.domain.DocumentId;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.web.bind.annotation.*;

record DocumentResponse(String id, String title) {}

@RestController
@RequestMapping("/documents")
final class DocumentController {
    private final GetDocumentUseCase getDocument;
    private final JwtActorMapper actorMapper;

    DocumentController(
        GetDocumentUseCase getDocument,
        JwtActorMapper actorMapper
    ) {
        this.getDocument = getDocument;
        this.actorMapper = actorMapper;
    }

    @GetMapping("/{id}")
    DocumentResponse get(
        @PathVariable String id,
        @AuthenticationPrincipal Jwt verifiedJwt
    ) {
        ActorContext actor = actorMapper.toActor(verifiedJwt);
        GetDocumentResult result = getDocument.execute(
            new GetDocumentCommand(new DocumentId(id)),
            actor
        );

        return new DocumentResponse(
            result.id().value(),
            result.title()
        );
    }
}
~~~

Jwt chỉ được đưa vào controller vì đó là kiểu của adapter. Application nhận ActorContext thuần Java. Web UI adapter hoặc message adapter có thể gọi cùng use case với actor được xác minh bằng cơ chế tương ứng.

Cấu hình Spring Security Resource Server phải bật xác minh chữ ký và kiểm tra issuer/audience theo môi trường. Ví dụ, chỉ cấu hình decoder để đọc token mà không có validator phù hợp sẽ để lại lỗ hổng tin cậy. Không tự viết bộ xác minh JWT sơ sài nếu framework hoặc thư viện chuẩn đã cung cấp cơ chế đã được kiểm chứng.

## 5. Những quyết định phân quyền cần đặt đúng chỗ

| Quyết định | Vị trí phù hợp | Lý do |
|---|---|---|
| Token có chữ ký hợp lệ và chưa hết hạn? | Authentication adapter | Đây là kiểm tra credential/protocol |
| Principal có subject và tenant hợp lệ? | Adapter ánh xạ, application kiểm tra context | Không để claim thiếu hoặc sai lọt vào use case |
| Actor có thuộc tenant của tài nguyên? | Domain policy hoặc application policy theo mô hình nghiệp vụ | Ngăn truy cập chéo tenant |
| Actor có phải owner hoặc được chia sẻ? | Domain policy | Đây là quy tắc truy cập tài nguyên |
| Actor có quyền phê duyệt theo nhiệm vụ hiện tại? | Application phối hợp permission/membership port và domain state | Cần dữ kiện hiện tại và luồng use case |
| Tài liệu đã khóa nên không thể sửa? | Domain | Quy tắc trạng thái thuộc tài nguyên |
| Nút xóa có nên hiển thị? | UI | Hỗ trợ trải nghiệm; không thay kiểm tra server |
| Endpoint có cần bắt buộc đăng nhập? | Adapter/security configuration | Bảo vệ bề mặt giao thức |

Có thể dùng method security ở adapter để chặn thô các endpoint chỉ dành cho role cụ thể. Đây là lớp bảo vệ bổ sung. Quyền truy cập tài nguyên và quy tắc nghiệp vụ vẫn phải được xác minh trong use case/domain, vì cùng một use case có thể được gọi từ adapter khác.

### Quyền động và thu hồi quyền

Token thường tồn tại một khoảng thời gian. Nếu role hoặc membership bị thay đổi sau khi token được phát hành, claim trong token có thể cũ cho đến khi token hết hạn. Với quyền có yêu cầu thu hồi nhanh, application cần truy vấn permission/membership hiện tại qua output port hoặc dùng cơ chế cache có thời hạn và invalidation rõ ràng.

Đừng đặt toàn bộ quyết định nhạy cảm vào một claim isAdmin không có ngữ cảnh. Hãy xác định admin của tenant nào, có quyền trên loại tài nguyên nào, được phép làm hành động gì và quyền đó có còn hiệu lực hay không.

## 6. Bảo vệ các ranh giới thường bị bỏ sót

### Truy cập trực tiếp bằng ID (IDOR)

Không thể suy ra quyền từ việc người dùng biết document ID. ID khó đoán không phải cơ chế phân quyền. Mỗi use case đọc, sửa, xóa hoặc xuất tài nguyên đều phải kiểm tra actor với tài nguyên thực tế.

### Multi-tenant

Mọi truy vấn và policy cần bảo vệ tenant boundary. Có thể lọc truy vấn theo tenant để giảm nguy cơ đọc nhầm dữ liệu, nhưng vẫn nên kiểm tra policy ở use case/domain. Database row-level security có thể là lớp phòng thủ bổ sung; nó không thay thế mô hình authorization có thể kiểm thử trong application.

### Tác vụ nền và message consumer

Message consumer cũng là inbound adapter. Xác thực nguồn message và dùng service identity phù hợp. Nếu message chứa actor gốc, xác minh tính toàn vẹn và nguồn phát trước khi dùng actor đó cho policy. Không coi header hoặc trường JSON chứa user ID là bằng chứng danh tính.

### Bí mật và log

Không ghi access token, refresh token, API key, password hoặc secret vào log. Không đưa secret vào command, result, exception message hay view model. Log các sự kiện bảo mật cần thiết như actor, action, resource ID, kết quả cho phép/từ chối và correlation ID; giới hạn quyền truy cập log và tránh ghi dữ liệu nhạy cảm không cần thiết.

## 7. Xử lý từ chối và lỗi xác thực

| Tình huống | Ý nghĩa | Phản hồi thường dùng |
|---|---|---|
| Không có credential hoặc token không hợp lệ/hết hạn | Chưa xác thực được danh tính | HTTP 401 |
| Đã xác thực nhưng không được phép thực hiện hành động | Authorization từ chối | HTTP 403 |
| Tài nguyên không tồn tại | Không tìm thấy tài nguyên | HTTP 404 |
| Tài nguyên tồn tại nhưng cần che giấu sự tồn tại | Không tiết lộ tài nguyên cho actor | Có thể ánh xạ thành HTTP 404 |
| Dữ liệu request sai cấu trúc | Không đáp ứng contract | HTTP 400 hoặc 422 theo API contract |

Không biến mọi lỗi thành 401. 401 thường khiến client nghĩ rằng cần đăng nhập lại; lỗi 403 biểu thị danh tính đã được xác minh nhưng thiếu quyền. Với API, hãy công bố cách ánh xạ ổn định trong contract. Với UI, hiển thị thông báo phù hợp mà không tiết lộ chi tiết về tài nguyên của người khác.

## 8. Kiểm thử bảo mật theo từng boundary

### Authentication adapter

- Token sai chữ ký, issuer hoặc audience bị từ chối.
- Token hết hạn hoặc chưa đến thời điểm hiệu lực bị từ chối.
- Thiếu subject hoặc claim tenant bắt buộc không tạo được ActorContext.
- Request không có credential không đi vào use case được bảo vệ.

### Application và domain policy

Dùng bảng tình huống để kiểm tra policy:

| Actor | Tài nguyên | Kết quả mong đợi |
|---|---|---|
| Chủ sở hữu, cùng tenant | Tài liệu của mình | Cho phép |
| Người được chia sẻ, cùng tenant | Tài liệu đã cấp quyền đọc | Cho phép |
| Người lạ, cùng tenant | Tài liệu không chia sẻ | Từ chối |
| Chủ sở hữu giả định, tenant khác | Tài liệu ở tenant khác | Từ chối |
| Service account không có quyền | Tài liệu người dùng | Từ chối |

Unit test domain policy không cần Spring Security hoặc HTTP. Unit test use case xác minh policy được gọi sau khi tải tài nguyên và kết quả bị từ chối không tạo side effect không mong muốn.

Ví dụ kiểm tra tenant boundary trong domain:

~~~java
package com.acme.docs.domain;

import java.util.Set;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

final class DocumentAccessPolicyTest {
    @Test
    void ownerCannotReadDocumentThroughAnotherTenant() {
        var document = new Document(
            new DocumentId("doc-1"),
            new TenantId("tenant-a"),
            new UserId("user-1"),
            Set.of(),
            "Roadmap"
        );
        var policy = new DocumentAccessPolicy();

        assertTrue(policy.canRead(
            document, new UserId("user-1"), new TenantId("tenant-a")
        ));
        assertFalse(policy.canRead(
            document, new UserId("user-1"), new TenantId("tenant-b")
        ));
    }
}
~~~

### Adapter và integration

- Controller lấy actor từ principal đã xác thực, không lấy từ body.
- Thay userId hoặc tenantId trong request không làm thay đổi danh tính thực của principal.
- Mọi adapter đầu vào đều tạo context theo cùng hợp đồng tin cậy.
- Architecture test ngăn domain/application import Spring Security, servlet hoặc kiểu HTTP.
- Integration test kiểm tra tenant filtering và các ràng buộc lưu trữ bổ sung.

Không chỉ kiểm thử rằng nút hoặc route bị ẩn. Gửi trực tiếp request tới endpoint vẫn phải bị từ chối nếu actor không có quyền.

## 9. Các lỗi thiết kế thường gặp

| Lỗi | Rủi ro | Cách xử lý |
|---|---|---|
| Tin userId/role trong request body | Client có thể giả danh người khác | Lấy actor từ principal đã xác minh |
| Chỉ xác thực token mà không kiểm tra quyền tài nguyên | Người dùng đã đăng nhập có thể đọc/sửa dữ liệu người khác | Gọi policy trong use case/domain |
| Chỉ ẩn nút theo role ở UI | Có thể gọi trực tiếp API | Kiểm tra quyền ở server |
| Chỉ dùng role chung như ADMIN | Không xét tenant, owner, trạng thái hoặc phạm vi | Kết hợp RBAC với policy theo resource/context |
| Dùng ID khó đoán để thay authorization | ID vẫn có thể bị lộ hoặc dò được | Kiểm tra quyền cho từng resource |
| Application phụ thuộc Jwt hoặc SecurityContext | Framework rò vào chính sách ứng dụng | Ánh xạ thành ActorContext |
| Tin role claim cũ khi quyền cần thu hồi ngay | Người bị thu hồi vẫn có thể thao tác đến khi token hết hạn | Đọc permission/membership hiện tại qua port |
| Chỉ bảo vệ REST, bỏ quên message/CLI | Đường vào khác có thể vượt kiểm tra | Xác thực và tạo actor cho mọi inbound adapter |

## 10. Lộ trình triển khai trong hệ thống hiện hữu

1. Liệt kê tất cả inbound adapter: REST, web UI, GraphQL, message, CLI và tác vụ nền.
2. Xác định nguồn xác thực và quy tắc kiểm tra credential cho từng adapter.
3. Chuẩn hóa ActorContext ở application, chỉ chứa danh tính và ngữ cảnh đã xác minh cần cho use case.
4. Loại bỏ actor ID và role tự khai báo từ payload; ánh xạ từ principal hoặc service identity đáng tin cậy.
5. Viết domain policy cho các quy tắc như owner, tenant, grant và trạng thái tài nguyên.
6. Đưa kiểm tra quyền vào từng use case trước khi trả dữ liệu hoặc tạo side effect.
7. Bổ sung output port cho dữ kiện quyền động như membership, grant hoặc trạng thái thu hồi.
8. Kiểm thử allow/deny, truy cập chéo tenant, IDOR và các đường vào khác nhau.
9. Ghi log sự kiện bảo mật có kiểm soát và rà soát các lỗi rò rỉ dữ liệu nhạy cảm.

Không chuyển toàn bộ logic phân quyền vào một lớp middleware chung nếu lớp đó không biết trạng thái nghiệp vụ của tài nguyên. Middleware có thể xác minh token và chặn endpoint thô; quyết định theo owner, tenant, trạng thái hoặc quy trình phải được thực thi ở nơi có đủ ngữ cảnh nghiệp vụ.

## 11. Checklist review

- [ ] Credential/token được xác minh tại adapter bằng cơ chế tin cậy.
- [ ] Issuer, audience, chữ ký và thời hạn token được kiểm tra.
- [ ] ActorContext được tạo từ principal đã xác minh, không từ dữ liệu client tự khai báo.
- [ ] Mọi inbound adapter đều thiết lập actor hoặc service identity rõ ràng.
- [ ] Use case kiểm tra quyền trước khi trả dữ liệu hoặc thực hiện side effect.
- [ ] Domain policy bảo vệ các quy tắc owner, tenant, grant và trạng thái nghiệp vụ.
- [ ] Quyền động được lấy từ nguồn hiện tại khi cần thu hồi nhanh.
- [ ] Lỗi 401, 403 và 404 được phân biệt và ánh xạ theo API contract.
- [ ] Log không chứa token, secret hoặc dữ liệu nhạy cảm không cần thiết.
- [ ] Test bao phủ người được phép, người bị từ chối, cross-tenant và gọi trực tiếp API.

## 12. Bài tập vận dụng

Một hệ thống quản lý tài liệu dùng JWT để xác thực người dùng. API hiện chỉ kiểm tra token hợp lệ rồi cho phép mọi người dùng đã đăng nhập gọi GET /documents/{id}. Web UI ẩn tài liệu của tenant khác, nhưng API chưa kiểm tra owner hoặc tenant.

Hãy đề xuất cách sửa theo Clean Architecture.

Trong bài làm:

1. Nêu các bước xác minh JWT cần có trước khi tạo principal.
2. Thiết kế ActorContext và chỉ ra adapter lấy user ID, tenant ID từ đâu.
3. Đề xuất domain policy kiểm tra owner, người được chia sẻ và tenant.
4. Mô tả use case tải tài liệu và từ chối truy cập trước khi trả kết quả.
5. Giải thích cách xử lý khi quyền thành viên tenant bị thu hồi nhưng token vẫn còn hạn.
6. Đề xuất test cho token sai, owner, shared user, người lạ, cross-tenant và request giả mạo user ID.

Một thiết kế đạt yêu cầu phải chứng minh được rằng xác thực chỉ thiết lập danh tính đáng tin cậy, còn mọi quyết định truy cập tài nguyên được kiểm tra theo chính sách nghiệp vụ ở phía trong kiến trúc.
