# Xác nhận điều kiện đóng, phát hiện tái xuất hiện và tác động ngoài dự kiến

Trong một quy trình DevSecOps, **sửa một dòng mã không đồng nghĩa lỗ hổng đã được khắc phục hoàn toàn**, và việc một scanner không còn hiển thị cảnh báo cũng **không tự chứng minh có thể đóng finding**. Bản vá có thể chưa được triển khai; quy tắc quét có thể bị tắt; đường khai thác khác vẫn còn; hoặc bản sửa làm hỏng một chức năng hợp lệ, làm lộ dữ liệu qua luồng phụ hay khiến hệ thống mất tính sẵn sàng.

Bài học **“Xác nhận điều kiện đóng, phát hiện tái xuất hiện và tác động ngoài dự kiến”** thuộc chương **Khắc phục và xác minh** của module **DEVSECOPS_SAST_DAST**. Module hướng tới việc phân biệt **SAST** (phân tích mã nguồn/luồng dữ liệu), **DAST** (quan sát ứng dụng đang chạy), lựa chọn kỹ thuật phù hợp, xử lý false positive và đưa phép kiểm vào **CI/CD** với **Semgrep, CodeQL, OWASP ZAP**. Ở giai đoạn này, nhiệm vụ của người kiểm thử là **chứng minh rủi ro đã được xử lý đúng phạm vi**, không chỉ tạo một ticket ở trạng thái Done.

Bài tập sử dụng dữ liệu giả, môi trường được cấp phép, các request nhỏ và kiểm thử hồi quy. Không yêu cầu khai thác phá hoại, quét ngoài phạm vi hay dùng thông tin xác thực của người thật.

> **Nguyên tắc cốt lõi:** Một finding chỉ nên chuyển sang **Verified Closed** khi biết **đã sửa nguyên nhân**, **bản sửa có trong artifact thực sự triển khai**, **kiểm thử chứng minh đường lỗi cũ bị chặn**, **chức năng hợp lệ và bất biến quan trọng không bị phá**, và **bằng chứng đủ để kiểm lại về sau**.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt `Fix Implemented`, `Deployed`, `Mitigated`, `Verified Closed`, `False Positive`, `Not Applicable`, `Risk Accepted` và `Reopened`.
2. Thiết lập **điều kiện đóng** cho từng loại finding, gồm bằng chứng nguyên nhân gốc, phủ đủ entrypoint, test âm/dương và artifact provenance.
3. Xây **test oracle** để xác minh một lỗ hổng đã hết mà không nhầm HTTP status hay alert count với kết quả an toàn.
4. Phối hợp **Semgrep, CodeQL, ZAP, integration tests và manual review** để xác minh thay đổi ở source và runtime.
5. Phát hiện **lỗi tái xuất hiện** do merge/backport, rule suppression, cấu hình môi trường, dependency update, tính năng mới hoặc route bypass.
6. Sử dụng **fingerprint, baseline, regression suites và release gates** mà không làm “mất” finding vì đổi số dòng hoặc đổi rule.
7. Kiểm **tác động ngoài dự kiến** của bản vá đối với phân quyền, giao diện, API contract, dữ liệu, hiệu năng, queue, session và khả năng phục hồi.
8. Thiết lập **rollback, canary, monitoring, trách nhiệm owner và tiêu chí mở lại finding**.
9. Triage những trường hợp scan lỗi, kết quả rỗng, false positive và chưa đủ bằng chứng một cách trung thực.
10. Viết hồ sơ đóng finding đủ rõ để một kỹ sư khác tái hiện phép xác minh trên đúng phiên bản triển khai.

## 1. “Đã sửa” và “đã đóng” khác nhau ở đâu?

Hãy xét một lỗi **BOLA/IDOR**: buyer A có thể gọi `GET /api/orders/B2` và đọc đơn của buyer B. Developer thay `findById(id)` thành một repository method có điều kiện owner. Thao tác sửa mã là cần thiết, nhưng còn nhiều câu hỏi:

- Đường `/api/orders/{id}` đang gọi method mới hay method cũ?
- `GET /api/orders/export` hoặc GraphQL `order(id:)` còn đường đọc không kiểm owner không?
- Bản sửa đã có trong **image** đang chạy hay chỉ ở branch?
- Test với A/B đã dùng session đúng và dữ liệu đúng chưa?
- Trả `403` là do authorization, hay vì thiếu CSRF/token và **chưa tới service**?
- User A vẫn xem được A1 của mình chứ?
- Dữ liệu B2 có xuất hiện qua cache, log, error hoặc response phụ không?
- Cấu hình tenant/role ở staging có giống luồng production cần bảo vệ không?

Một việc chỉ nên được gọi là **đã xác minh khắc phục** khi có bằng chứng trả lời các câu hỏi trọng yếu.

### 1.1. Chuỗi trạng thái khắc phục

```mermaid
flowchart TD
    A["Finding được phát hiện"] --> B["Triage: confirmed / FP / NA / inconclusive"]
    B --> C["Root cause + phạm vi bị ảnh hưởng"]
    C --> D["Fix implemented"]
    D --> E["Review + regression SAST / integration"]
    E --> F["Build và deploy đúng artifact"]
    F --> G["DAST / runtime retest + side-effect checks"]
    G --> H{"Tất cả closure gates đạt?"}
    H -- "Chưa" --> I["OPEN / INCOMPLETE / MITIGATED"]
    H -- "Đạt" --> J["VERIFIED_CLOSED + evidence"]
    J --> K["Theo dõi tái xuất hiện"]
    K -- "Có bằng chứng regression" --> L["REOPENED + incident/risk triage"]
    L --> C
```

Đây là luồng tham khảo. Với lỗ hổng đang bị khai thác, **containment** và incident response có thể xảy ra song song trước khi quy trình review hoàn tất.

### 1.2. Các trạng thái không được gộp

| Trạng thái | Ý nghĩa | Có nghĩa finding đã hết? |
| --- | --- | --- |
| **OPEN** | Vấn đề đã được ghi nhận, chưa xử lý xong | Không |
| **FIX_IN_PROGRESS** | Có người sửa, chưa đủ bằng chứng | Không |
| **FIX_IMPLEMENTED** | Code/config thay đổi ở một revision | Chưa; có thể chưa deploy |
| **DEPLOYED_PENDING_VERIFY** | Artifact chứa bản sửa đã triển khai | Chưa; cần retest |
| **MITIGATED** | Đã giảm đường khai thác bằng control tạm | Không nhất thiết |
| **VERIFIED_CLOSED** | Đã đạt closure criteria theo phạm vi đã phê duyệt | Có bằng chứng cho phạm vi đó |
| **FALSE_POSITIVE** | Phát hiện/diễn giải của scanner sai theo bằng chứng | Không có lỗi như mô tả trong bối cảnh được review |
| **NOT_APPLICABLE** | Điều kiện áp dụng không đúng với asset/artifact này | Không cần vá finding đó ở asset này, nếu đã chứng minh |
| **RISK_ACCEPTED** | Người có thẩm quyền chấp nhận rủi ro còn lại có thời hạn | **Không**, điểm yếu có thể vẫn tồn tại |
| **INCONCLUSIVE** | Thiếu bằng chứng để khẳng định hoặc phủ định | Không |
| **REOPENED** | Đường lỗi quay lại hoặc phát hiện bản sửa chưa đầy đủ | Không |

Một số hệ thống ticket có ít trạng thái hơn. Có thể ánh xạ tương đương, nhưng báo cáo phải **giữ được khác biệt giữa “đã giảm thiểu” và “đã vá/kiểm chứng”**.

## 2. Sáu cổng (gates) trước khi đóng một finding

Một mô hình thực dụng dùng sáu cổng độc lập:

| Gate | Câu hỏi | Bằng chứng tối thiểu |
| --- | --- | --- |
| **G1 — Identity** | Đúng finding, root cause và asset nào? | ID, CWE/CVE nếu có, service, route/file, owner |
| **G2 — Scope** | Đã liệt kê các entrypoint và biến thể liên quan? | Inventory endpoint, resolver, caller, environment |
| **G3 — Remediation** | Bản sửa loại bỏ nguyên nhân hay chỉ che dấu hiệu? | Diff, review, test trên sink/policy boundary |
| **G4 — Deployment** | Bản sửa có trong artifact runtime đúng môi trường? | Commit, image digest, deployment ID, config revision |
| **G5 — Verification** | Đường lỗi cũ không còn khai thác trong phạm vi được phép? | Test dương/âm, SAST/DAST phù hợp, không có lỗi scanner |
| **G6 — Non-regression** | Chức năng hợp lệ và bất biến khác vẫn được giữ? | Tests về quyền, dữ liệu, API contract, hiệu năng, side effects |

**Không được bỏ G4**: code sạch trên PR nhưng production chạy image cũ là **chưa xác minh**. **Không được bỏ G6**: nếu vá BOLA bằng cách chặn mọi request, lỗi lộ dữ liệu có thể không còn nhưng sản phẩm mất chức năng hợp lệ.

### 2.1. “Đã kiểm đủ” phụ thuộc phạm vi công bố

Nếu test chỉ xác minh `GET /api/orders/{id}` cho role buyer trên staging:
- Có thể ghi **Verified for GET buyer object-read on staging image X**.
- Không được tuyên bố **toàn bộ authorization subsystem đã an toàn** nếu chưa kiểm export, update, admin hoặc GraphQL.
- Nếu closure criteria ban đầu yêu cầu mọi entrypoint chung service, cần tiếp tục kiểm các đường đó trước khi đóng.

Một kết luận tốt ghi rõ **phạm vi, điều kiện, phiên bản và giới hạn**.

### 2.2. Unknown không tự là pass

Nếu chưa biết:
- Route nào dùng cùng service?
- Feature flag nào đang bật?
- Data migration đã chạy chưa?
- Scanner có dùng đúng rule không?
- Staging có cùng gateway policy không?

Hãy đánh dấu **unknown/gap** và xác định owner, thay vì để trống và coi như đạt.

## 3. Phân loại nguyên nhân gốc trước khi chọn cách sửa

Sửa đúng **triệu chứng** có thể làm scanner hết báo nhưng lỗ hổng vẫn tồn tại.

| Nhóm lỗi | Triệu chứng phát hiện | Sửa triệu chứng chưa đủ | Hướng sửa bền vững |
| --- | --- | --- | --- |
| **SQL injection** | Nối chuỗi input vào query | Chặn một ký tự đầu vào | Parameterized query và giới hạn identifier/sort theo allowlist |
| **XSS** | Đưa text không tin cậy vào HTML sink | Escape một endpoint duy nhất | Contextual encoding/safe DOM APIs và kiểm sink tương tự |
| **BOLA/IDOR** | `findById` trả object không thuộc user | Chặn một ID cụ thể | Repository/service query scoping theo principal/tenant |
| **BFLA** | Endpoint admin chỉ cần đăng nhập | Ẩn nút admin ở frontend | Permission enforcement tại service/method/endpoint |
| **SSRF** | Server fetch URL do client gửi | Blacklist một hostname | URL policy, egress controls, redirect/DNS validation và timeout |
| **Secret exposure** | Token hardcoded trong repo | Xóa một chuỗi ở file hiện tại | Rotate/revoke secret, loại khỏi history/artifacts theo policy, dùng secret manager |
| **Cookie config** | Session cookie thiếu `Secure`/`HttpOnly` | Sửa config local | Xác minh `Set-Cookie` sau TLS proxy ở đúng runtime |
| **Resource abuse** | API không giới hạn query | Trả 429 sau khi tạo job | Validate/quota trước costly work, deadline và cleanup |
| **Vulnerable dependency** | CVE trên package đã dùng | Chỉ sửa manifest | Cập nhật lock/build/image thực và xác minh affected version |

### 3.1. “Đổi thông báo lỗi” không phải remediation

Ví dụ một API bị SQL injection và trả SQL error. Đổi exception handler thành `HTTP 500: Internal Error` có thể làm DAST **không thấy dấu hiệu cũ**, nhưng backend vẫn nhận dữ liệu không an toàn. **Đường source→sink và tác động thật** phải được kiểm, không chỉ UI/response.

### 3.2. “Tắt rule” không phải remediation

Tương tự, Semgrep/CodeQL không còn finding sau khi:
- Rule bị disable.
- Source bị exclude.
- CodeQL database build thiếu module.
- Baseline suppress finding.
- Report adapter bị lỗi.

Đây là vấn đề **scan integrity**, không chứng minh lỗ hổng được sửa.

## 4. Viết điều kiện đóng (closure criteria) ngay khi triage

Một finding cần **oracle xác minh** trước khi bắt đầu sửa. Oracle là **quy tắc phân biệt hành vi đúng và sai**, thay vì chỉ “scanner xanh”.

### 4.1. Ví dụ: BOLA trong API đơn hàng

**Finding:** user A đọc được đơn B2 của user B.

**Closure criteria cụ thể:**

1. `buyer-a` đọc `order-a` thành công theo policy.
2. `buyer-b` đọc `order-b` thành công.
3. `buyer-a` không đọc được `order-b`, response không chứa dữ liệu B.
4. User unauthenticated bị từ chối theo auth contract.
5. Danh sách/export/GraphQL/update/delete dùng cùng object đều kiểm quyền nếu nằm trong scope finding.
6. Request bị từ chối không ghi log/queue/cache chứa dữ liệu B một cách trái phép.
7. Một request hợp lệ sau test âm vẫn hoạt động.
8. Test chạy trên artifact chứa fix, không có auth/CSRF/session failure làm nhiễu.
9. Có regression test trong CI và bằng chứng runtime retest.
10. Findings tương ứng được liên kết, không bị ẩn bởi suppression cũ.

**HTTP 403 đơn lẻ chưa đạt cả mười điều**. Có thể 403 xảy ra vì token hết hạn, không tới bước authorization.

### 4.2. Ví dụ: reflected XSS

Closure criteria có thể gồm:
- Payload kiểm thử **vô hại** xuất hiện như text đã được encode hoặc không được xuất.
- Không còn đường đi tới execution context trong browser được hỗ trợ.
- Đã review những sink tương tự: HTML, attribute, URL, JavaScript, DOM.
- Chức năng nhập và hiển thị nội dung hợp lệ vẫn hoạt động.
- Regression test cho input đặc biệt và nhiều template/render paths.
- CSP/Trusted Types nếu dùng là lớp bổ sung, không thay việc xử lý output đúng ngữ cảnh.
- DAST không chỉ xem “alert biến mất” mà kiểm browser behavior theo test plan.

### 4.3. Ví dụ: dependency có CVE

Closure criteria:
- Inventory xác nhận affected component ở đúng artifact.
- Có bản fixed version hoặc giải pháp được vendor khuyến nghị.
- Dependency tree/lockfile/build thực không còn affected version trên deployment cần sửa.
- Tests chứng minh compatibility với hành vi hợp lệ.
- Không còn copy thứ hai/shaded jar/runtime image cũ chứa phiên bản lỗi.
- Có bản deploy mới đúng digest.
- SCA/SAST và runtime inventory xác nhận theo đúng phạm vi.
- Nếu đang dùng mitigation thay vì patch: ghi **Mitigated**, không tự ghi **Patched**.

## 5. Xây “oracle” có đối chứng dương và âm

Một bài test có giá trị phải cho thấy **bản sửa chặn đúng hành vi nguy hiểm** mà vẫn cho phép **hành vi hợp lệ**.

| Loại đối chứng | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Positive control** | Người dùng hợp lệ còn làm việc được không? | Buyer A xem order A1 |
| **Negative security control** | Đường khai thác cũ bị chặn không? | Buyer A không xem order B2 |
| **Boundary control** | Điều kiện ở ranh giới được áp đúng? | `pageSize=20` cho phép, `pageSize=21` bị xử lý theo policy |
| **State/side-effect control** | Request bị từ chối có để lại tác động không? | Không có DB update, queue job, email, cache write |
| **Recovery control** | Sau từ chối, hệ thống còn hoạt động không? | Request hợp lệ tiếp theo vẫn thành công |
| **Cross-entrypoint control** | Đường khác gọi cùng logic có được bảo vệ? | REST và GraphQL dùng cùng permission guard |
| **Deployment control** | Test có đúng bản vá không? | Image digest và config revision khớp |

### 5.1. Không biến “mọi request 403” thành pass

Giả sử bản sửa đặt `denyAll()` cho toàn `/api/orders/**`. Test âm buyer A→B2 chắc chắn bị chặn, nhưng buyer A→A1 cũng bị chặn. **Đây có thể là functional regression**, không phải trạng thái đã khắc phục đủ điều kiện.

### 5.2. Không cho test thiếu CSRF phủ định BOLA

Một POST bị `403` vì thiếu CSRF token có thể **chưa tới được** service permission check. Cần có:
- Positive control POST với CSRF token hợp lệ.
- Negative authorization test với principal thiếu quyền nhưng CSRF/session hợp lệ.
- CSRF negative test riêng cho token thiếu/sai.

Các mục tiêu kiểm khác nhau phải có **oracle độc lập**.

## 6. Bằng chứng đóng finding: tối thiểu nhưng có thể kiểm lại

Một hồ sơ đóng nên có:

| Thành phần | Điều cần lưu |
| --- | --- |
| **Finding identity** | ID, title, CWE/CVE nếu có, severity/priority ban đầu |
| **Root cause** | Đường source→sink, policy thiếu, route/operation bị ảnh hưởng |
| **Fix evidence** | PR/commit, diff, review và mô tả remediation |
| **Affected versions** | Release trước và sau, image digest, config revision |
| **Test oracle** | Hành vi mong đợi của positive/negative cases |
| **Test execution** | CI run, scanner versions, test suite, môi trường và account aliases |
| **SAST evidence** | Rule/query coverage, paths/modules analyzed, errors |
| **DAST evidence** | Host/route/method/principal, sanitized request/response |
| **Functional regression** | Các chức năng hợp lệ còn hoạt động |
| **Side-effect verification** | DB/queue/email/cache/job/latency theo scope |
| **Limitations** | Những entrypoint, role hoặc môi trường chưa test |
| **Decision** | Closed/Mitigated/Accepted/Incomplete, owner, reviewer, thời điểm |
| **Reopen criteria** | Tín hiệu nào làm mở lại finding |
| **Retention** | Nơi giữ evidence an toàn và thời hạn lưu |

**Không cần** lưu bearer token thật, session cookie, mật khẩu, PII hoặc raw HAR chưa che. Dùng aliases/fixture và report được redaction.

### 6.1. Sự khác nhau giữa evidence và assertion

- `“Đã sửa quyền”` là **assertion**.
- `“OrderService.findByIdAndTenantId(...), PR #..., MockMvc test A→B2 trả kết quả từ chối, DB query count bounded, staging image sha256:... đã retest”` là **evidence có thể kiểm tra**.

Không bắt buộc mọi finding phải có hình ảnh chụp màn hình; test output có provenance và source review có thể đáng tin hơn ảnh chụp thiếu context.

## 7. Provenance: đúng commit chưa đủ, phải đúng artifact đang chạy

Một hệ thống có thể có:
- Fix ở branch `main` nhưng release đang chạy branch hotfix cũ.
- CI SAST quét commit B, CodeQL database vẫn chứa commit A.
- ZAP thử staging image A trong khi bản vá ở image B.
- Config gateway sản xuất được sửa riêng, source không thay.
- Feature flag bật khác nhau giữa staging và production.
- Multi-region deployments chưa đồng bộ.
- Blue/green có hai image cùng nhận traffic.

### 7.1. Chuỗi xác nhận

```mermaid
flowchart LR
    C["Fix commit"] --> B["Build artifact + SBOM"]
    B --> D["Image digest / deploy manifest"]
    D --> S["Staging revision đang chạy"]
    D --> P["Production / region revision"]
    S --> T["Runtime retest"]
    P --> M["Runtime verification / monitoring theo scope"]
```

Mỗi đoạn cần có bằng chứng liên kết. **Tag image mutable như `latest` không đủ** để khẳng định bản deploy mang bản sửa; dùng image digest/deployment metadata khi có.

### 7.2. Kết luận theo môi trường

Nếu chỉ retest ở staging:
- Ghi **Verified in staging**.
- Chỉ ghi verified production khi có điều kiện kiểm runtime phù hợp hoặc bằng chứng triển khai và kiểm soát theo policy.
- Nếu production active testing bị cấm, dùng **deployment attestation + monitoring + kiểm thấp tác động được phê duyệt**, và ghi giới hạn.

Không tuyên bố production đã được DAST retest nếu chỉ test source hoặc staging.

## 8. Kiểm phạm vi: cùng root cause có thể có nhiều đường vào

Một permission bug ở service có thể được gọi từ:
- REST controller.
- GraphQL resolver.
- Internal admin interface.
- Background job chạy dưới service account.
- Batch export.
- WebSocket endpoint hoặc event consumer.

Sửa **một controller** có thể hết finding ZAP trên URL cũ nhưng không loại bỏ đường dùng service khác.

### 8.1. Checklist entrypoint

- Có những method HTTP nào: GET, POST, PATCH, PUT, DELETE, HEAD?
- Route nằm ở public API, admin API hoặc partner gateway?
- Có nhiều security filter chains hoặc method security?
- Có GraphQL query/mutation/field resolver?
- Có export/bulk operations nhận danh sách object IDs?
- Có async worker/event consumer gọi service tương tự?
- Có read replicas/cache/materialized views tạo đường đọc khác?
- Có các tenant hoặc subdomain với config khác?
- Có phiên bản API `v1` và `v2` chạy song song?
- Có endpoint legacy hoặc feature flag hiếm dùng?

Một kết quả đạt chỉ áp vào **những đường được kiểm theo closure criteria**. Phần còn lại cần được đưa vào inventory và risk review.

## 9. Ví dụ Spring Boot: sửa kiểm quyền ở service và repository

Giả sử lỗi cũ xuất phát từ việc controller nhận `id` rồi service gọi repository `findById(id)` mà không kiểm chủ sở hữu.

### 9.1. Mẫu cần review

```java
// Chỉ để minh họa điểm yếu: đừng dùng trong production.
@GetMapping("/api/orders/{id}")
public OrderDto getOrder(@PathVariable UUID id) {
    return orderService.getOrderById(id);
}

// Service ở ví dụ cũ chỉ tải theo ID:
public OrderDto getOrderById(UUID id) {
    return repository.findById(id)
        .map(mapper::toDto)
        .orElseThrow(NotFoundException::new);
}
```

Nếu ai đăng nhập cũng có thể yêu cầu `id` của user khác, đây có thể là **BOLA**. Việc ID là UUID khó đoán **không thay authorization**.

### 9.2. Mẫu khắc phục có scope theo principal/tenant

```java
public interface OrderRepository extends JpaRepository<Order, UUID> {
    Optional<Order> findByIdAndTenantIdAndOwnerId(
        UUID id,
        UUID tenantId,
        UUID ownerId
    );
}

@Service
@RequiredArgsConstructor
public class OrderQueryService {
    private final OrderRepository orders;
    private final OrderMapper mapper;

    @Transactional(readOnly = true)
    public OrderDto getOrder(UUID orderId, SessionPrincipal principal) {
        // principal phải xuất phát từ authentication context tin cậy,
        // không lấy owner/tenant tùy ý từ request body.
        return orders.findByIdAndTenantIdAndOwnerId(
                orderId,
                principal.tenantId(),
                principal.userId()
            )
            .map(mapper::toDto)
            .orElseThrow(NotFoundException::new);
    }
}
```

Đây là ví dụ theo kiểu Spring Data JPA minh họa. `SessionPrincipal`, `OrderMapper`, `NotFoundException` và authentication mapping là thành phần tùy ứng dụng. Trong sản phẩm thực:
- Kiểm principal có membership hợp lệ trong tenant.
- Kiểm quyền chức năng tại endpoint/service.
- Kiểm role admin/support có nhánh được phép riêng, không vô tình xóa quyền hợp lệ.
- Với update/delete/bulk, **kiểm quyền trước side effect**.
- Đảm bảo mọi route gọi service mới, không giữ đường `findById` thiếu scope.
- Không xem `@Transactional` hay `@PreAuthorize` tự đủ chống BOLA nếu chỉ kiểm đăng nhập.

### 9.3. Tại sao “repository đã có owner filter” cũng chưa đủ?

Nếu controller khác gọi repository `findById()` trực tiếp, bypass vẫn có thể tồn tại. Cần:
1. Tìm callers bằng code review/SAST.
2. Có test cho mỗi entrypoint nằm trong scope.
3. Giảm khả năng gọi unsafe path qua service architecture.
4. Dùng database row-level policy nếu phù hợp như lớp bổ sung, không mặc nhiên thay business authorization.
5. Kiểm cache và export/report paths.

## 10. Test Spring MockMvc: positive, negative và không side effect

Một bộ test kiểm quyền cần **fixture A/B thật trong test database** và một authentication context tương ứng. Ví dụ sau dùng pseudocode gần với Spring Security Test, cần điều chỉnh theo schema và test setup dự án.

```java
@SpringBootTest
@AutoConfigureMockMvc
class OrderAuthorizationRegressionTest {
    @Autowired MockMvc mvc;
    @Autowired OrderRepository orders;

    // Fixture giả phải được tạo trong @BeforeEach hoặc test data builder.
    // orderA thuộc buyerA ở tenantA; orderB thuộc buyerB/tenantB.
    UUID orderA;
    UUID orderB;

    @Test
    @WithMockUser(username = "buyerA", roles = "BUYER")
    void buyerCanReadOwnOrder() throws Exception {
        // Test authentication principal adapter phải map buyerA
        // thành đúng userId/tenantId của fixture.
        mvc.perform(get("/api/orders/{id}", orderA))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.id").value(orderA.toString()));
    }

    @Test
    @WithMockUser(username = "buyerA", roles = "BUYER")
    void buyerCannotReadOtherTenantsOrder() throws Exception {
        mvc.perform(get("/api/orders/{id}", orderB))
            // 403 hoặc 404 theo API contract, không phải cả hai
            // trong một môi trường; chọn assertion cụ thể khi triển khai.
            .andExpect(status().isNotFound());

        // Bản ghi test không bị thay đổi.
        assertThat(orders.findById(orderB)).isPresent();
    }
}
```

**Không coi snippet là test chạy sẵn**: để thực thi cần imports, fixture setup, authentication principal adapter đúng, test transaction và DTO contract. `@WithMockUser` chỉ mô phỏng authentication với username/authorities; nếu hệ thống đọc JWT claims hoặc custom principal, cần fixture phù hợp. **Test 404 không chứng minh authorization** nếu `orderB` không tồn tại; phải có positive control với buyerB hoặc repository check độc lập.

### 10.1. Thêm test update khi endpoint có side effect

Với `PATCH /api/orders/{id}`:
- Buyer A có quyền sửa trường được phép của A1.
- Buyer A không sửa được B2.
- CSRF/JWT được thiết lập đúng theo app contract để không gây nhiễu.
- Sau request bị từ chối, database B2 **không đổi**.
- Queue/audit event/email **không có side effect trái quyền**.
- Trường nhạy cảm không bị mass assignment.
- Dùng DTO/validation và verify business state, không chỉ status.

### 10.2. Mục tiêu retest và mức bao phủ

| Tình huống | Principal | Object | Kỳ vọng |
| --- | --- | --- | --- |
| R1 | Buyer A | Order A1 | Cho phép |
| R2 | Buyer B | Order B2 | Cho phép |
| R3 | Buyer A | Order B2 | Từ chối, không lộ B2 |
| R4 | Buyer B | Order A1 | Từ chối, không lộ A1 |
| R5 | Anonymous | Order A1 | Chặn auth theo contract |
| R6 | Support có quyền hợp lệ | Order được phân công | Cho phép theo policy |
| R7 | Support không có scope | Order ngoài scope | Từ chối |
| R8 | Buyer A | List/export | Không lộ B2 |
| R9 | Buyer A | PATCH/DELETE B2 | Không có side effect |
| R10 | Buyer A | Request hợp lệ sau lỗi | Hệ thống vẫn hoạt động |

Không cần tạo hàng loạt object hay dùng dữ liệu người thật. Một fixture nhỏ, có quan hệ rõ, thường đủ cho authorization regression.

## 11. Xác minh SQL injection: không chỉ mất dấu lỗi SQL

Giả sử CodeQL/Semgrep phát hiện nối input vào SQL. Sửa đúng có thể dùng parameterized query:

```java
// Điểm yếu minh họa:
String sql = "SELECT * FROM orders WHERE customer_id = '" + customerId + "'";

// Mẫu tốt hơn dùng bind parameter:
String sql = "SELECT * FROM orders WHERE customer_id = ?";
jdbcTemplate.query(sql, rowMapper, customerId);
```

Cần kiểm thêm:
- `customerId` đúng kiểu và scope theo principal.
- Các phần không cho bind trực tiếp như `ORDER BY` identifier dùng **allowlist**.
- Những phương thức khác dùng cùng query builder đã đổi chưa?
- Query không còn được tạo qua concatenation ở đường khác.
- Truy vấn dữ liệu thường và các ký tự đặc biệt hợp lệ vẫn hoạt động.
- Không phát sinh query plan/latency regression đáng kể theo scope.
- SAST rule/query có chạy đúng source và không báo đường cũ; DAST chỉ dùng request **không phá hoại** nếu cần.
- Không dùng “response không hiện database error” thay cho xác minh source/sink.

**Một test injection đơn không chứng minh mọi đầu vào SQL đều an toàn**; chỉ kết luận theo đường đã kiểm và thêm coverage khi cần.

## 12. Xác minh XSS: sửa sink và giữ chức năng hiển thị

Một mẫu frontend nguy hiểm:

```javascript
// Chỉ minh họa nguy cơ: không dùng với dữ liệu không tin cậy.
output.innerHTML = userProvidedText;
```

Nếu nghiệp vụ chỉ cần hiển thị text, một hướng an toàn hơn:

```javascript
output.textContent = userProvidedText;
```

Nhưng không phải mọi nội dung đều chỉ là text; rich text editor cần sanitization theo policy và xử lý từng context.

### 12.1. Closure criteria XSS

- Đường dữ liệu từ untrusted source tới sink đã được sửa đúng ngữ cảnh.
- Không còn DOM sink tương đương trong những component dùng chung.
- Browser test xác nhận input kiểm thử **vô hại** không chạy thành script.
- Nội dung thông thường và ký tự Unicode/HTML đặc biệt hiển thị đúng.
- CSP không bị tắt để “sửa tương thích”.
- Các browser/route nằm trong phạm vi đều được xem.
- Không ghi mã độc thử nghiệm vào dữ liệu thật hoặc dùng payload công khai nguy hiểm.
- Nguồn lỗi và test regression được lưu để tránh tái xuất hiện.

### 12.2. Một false positive dễ gặp

ZAP báo reflected input nhưng response chỉ là JSON với `Content-Type: application/json` và client không đưa dữ liệu vào HTML sink. Cần kiểm bối cảnh tiêu thụ dữ liệu trước khi kết luận; **không mặc định mọi JSON reflection là safe**, vì script phía client vẫn có thể render không an toàn.

## 13. Kiểm sửa secret exposure: xóa chuỗi chưa đủ

Một token đã commit có thể vẫn tồn tại trong:
- Git history.
- Build artifacts.
- Image layers.
- Log/tracing.
- CI cache.
- Deployment config cũ.
- Máy developer hoặc hệ thống thu thập log.

Closure criteria tối thiểu cho secret exposure:
1. Xác định secret có thật, phạm vi quyền và nơi được dùng.
2. **Revoke/rotate** credential theo runbook.
3. Di chuyển tới cơ chế cấp phát an toàn (secret manager/workload identity) khi phù hợp.
4. Loại giá trị khỏi source hiện tại và ngăn commit tương tự.
5. Review history/artifacts/logs theo retention/redaction policy; cân nhắc rewrite history theo phối hợp để không phá quy trình người khác.
6. Kiểm secret cũ không còn dùng được bằng **cơ chế quản trị/telemetry được cấp phép**, không thực hiện khai thác.
7. Triển khai secret mới và xác minh chức năng hợp lệ.
8. SAST/secret scanning được bật, chạy đủ scope; log không lộ credential mới.
9. Monitoring cho thấy không có sử dụng bất thường tiếp diễn theo phạm vi kiểm.

**Một dòng đã xóa trong PR không đóng được incident rò credential** nếu credential cũ vẫn còn hiệu lực.

## 14. Kiểm sửa session/cookie/authentication

Các lỗi liên quan cookie cần test **runtime header và browser behavior**. Ví dụ:

```http
Set-Cookie: __Host-session=<redacted>; Path=/; Secure; HttpOnly; SameSite=Lax
```

Nếu finding là session cookie thiếu `HttpOnly`:
- Đọc `Set-Cookie` thực của login/renewal.
- Phân biệt session cookie với theme/CSRF preference cookie.
- Kiểm browser đã chấp nhận cookie.
- Test `document.cookie` của trang không đọc được session cookie.
- Đảm bảo login, logout và SSO callback vẫn hoạt động.
- Kiểm proxy/TLS termination và environment profile.
- Không tự kết luận XSS được giải quyết vì HttpOnly có mặt.
- Không xuất session ID thật vào report.

Nếu finding là CSRF:
- Chứng minh request thay đổi trạng thái thiếu/sai CSRF token bị chặn.
- Chứng minh request hợp lệ với CSRF token đúng vẫn hoạt động.
- Kiểm same-site/cross-site ở browser nếu liên quan.
- Không xem `SameSite=Lax` thay thế CSRF policy một cách mặc định.

## 15. DAST/ZAP: kiểm lại runtime nhưng phải biết scanner đã kiểm gì

**OWASP ZAP** có thể giúp quan sát response/headers, passive findings và thực hiện các request được kiểm soát; tùy setup có active rules. Nhưng một **ZAP report 0 alerts** không đủ nếu:
- Scanner chỉ crawl trang public.
- Chưa đăng nhập hoặc mất session.
- Route bị redirect về login.
- Rule cần thiết chưa được bật.
- Passive scan queue chưa hoàn tất.
- Chưa thử operation có vai trò/object đúng.
- Target staging vẫn chạy image cũ.
- Report chỉ hiển thị alert mới, ẩn baseline/accepted alerts.
- Scan kết thúc lỗi hoặc pipeline parse report sai.

### 15.1. Quy trình retest qua ZAP trong staging được phép

1. Chốt finding ID, route/method, expected behavior và approved scope.
2. Xác nhận **image digest/commit** của staging chứa fix.
3. Xác minh test principal đúng role/tenant bằng healthcheck như `/api/me`.
4. Thu một request **positive control** tới đúng handler.
5. Gửi request âm nhỏ theo kịch bản đã phê duyệt; không dùng payload phá hoại.
6. Kiểm cả `HTTP status, response body, redirect, auth state`.
7. Nếu có state change, so dữ liệu trước/sau hoặc dùng instrumentation/fake dependency.
8. Ghi scanner policy và completion state; không so alerts một cách trừu tượng.
9. Dọn test session/fixture và che token/cookie trong artifacts.
10. Kết luận **trong phạm vi đã thực hiện**, không nói toàn bộ service không còn lỗi.

### 15.2. Ví dụ baseline an toàn không thay targeted retest

```bash
# Minh họa: chỉ áp dụng với staging được phép và scan plan hợp lệ.
zap-baseline.py \
  -t https://staging.example.test \
  -J zap-remediation-baseline.json
```

Một baseline/passive-oriented scan có thể hữu ích cho cookie/header regression nhưng **không tự xác minh BOLA, business logic hay database side effects**. Khi phát hiện liên quan authorization, cần **API regression/manual test** với test accounts và object ownership oracle.

### 15.3. Tránh side effect của retest

Nếu route liên quan payment, bulk delete, export, email hoặc outbound requests, ưu tiên:
- Test ở local/integration với mock.
- Staging riêng, fake queue và sandbox dependencies.
- Request count thấp, concurrency = 1, không retry tự động.
- Có owner, stop conditions và cleanup.
- Không active-scan route gây tác động không được phép.

**Đóng finding bảo mật không đáng đổi bằng sự cố availability hay mất dữ liệu.**

## 16. Semgrep: kiểm rule còn được chạy sau khi sửa

Giả sử Semgrep báo một nơi cấp cookie với `secure: false` hoặc một đường mã xử lý input không an toàn. Sau bản sửa:
- Không còn match trên path cũ.
- Nhưng cần xác nhận **rule config và source root** vẫn đúng.
- Rule không bị disable/ignore.
- File không bị chuyển khỏi scan scope.
- Parser không bỏ qua file vì cú pháp mới.
- CI đọc đúng kết quả run hiện tại.
- Có fixture dương để chứng minh rule hoạt động nếu rule do đội tự quản lý.

### 16.1. Ví dụ rule Semgrep heuristic cho JavaScript

```yaml
rules:
  - id: training.node.review-http-only-disabled
    languages: [javascript, typescript]
    severity: WARNING
    message: >-
      Cookie có httpOnly:false. Kiểm cookie này có mang credential
      hoặc dữ liệu nhạy cảm và có đi tới runtime hay không.
    metadata:
      category: security
      cwe: ["CWE-1004"]
    pattern: res.cookie($NAME, $VALUE, {httpOnly: false, ...})
```

Đây chỉ là rule **heuristic**:
- Có thể bỏ sót wrapper, alias hoặc cấu hình xây động.
- Có thể flag cookie theme/CSRF mà JS cần đọc hợp lệ.
- Không xác định route có chạy trong production không.
- Không thay runtime `Set-Cookie` verification.
- Cần test cú pháp/semantics trên version Semgrep thật và fixture dương/âm.

### 16.2. Lệnh tham khảo

```bash
semgrep scan \
  --config security/cookie-review.yml \
  --json --output semgrep-retest.json .
```

Một **0 finding có giá trị** cần biết:
- Có những file JS/TS cần kiểm được scan?
- Rule ID có được nạp?
- Không có parse/config errors?
- Rule có thấy fixture dương?
- Không có suppression hoặc baseline làm mất kết quả?
- Lượt scan gắn đúng commit?

“Đã sửa rồi vì Semgrep xanh” là kết luận không đủ nếu những thông tin trên bị thiếu.

## 17. CodeQL: kiểm đường source→sink và database đúng version

CodeQL có thể hỗ trợ kiểm **dataflow, taint tracking, authorization patterns** tùy query packs và thư viện; nhưng không tự biết toàn bộ business logic hoặc runtime feature flags.

### 17.1. Quy trình retest CodeQL

1. Checkout đúng fix revision.
2. Tạo database mới hoặc cập nhật theo workflow hợp lệ; xác minh build/extraction.
3. Kiểm module quan trọng có trong database.
4. Chạy query suite thực sự liên quan finding, không chỉ generic quality rules.
5. Đọc SARIF findings, code flows và query failures.
6. So findings với root cause; rule không match không thay code review.
7. So với positive control của query nếu phù hợp.
8. Ghi database/query pack/commit và hạn chế mô hình.
9. Kết hợp integration/DAST nếu cần xác minh runtime.

Ví dụ CLI cho dự án Java/Kotlin có build tương ứng:

```bash
codeql database create ./codeql-retest-db \
  --language=java-kotlin \
  --source-root=. \
  --command="./mvnw -B -DskipTests compile"

codeql database analyze ./codeql-retest-db codeql/java-queries \
  --format=sarif-latest \
  --output=codeql-retest.sarif
```

**Lệnh chỉ là tham khảo**, không được chạy trong bước biên soạn này. Một query pack cụ thể có thể không hỗ trợ loại lỗi đang xác minh; chỉ có **report rỗng** không chứng minh lỗi đã được sửa.

### 17.2. Kiểm SARIF thay vì chỉ xem `results: []`

Một run SARIF có thể có:

```json
{
  "version": "2.1.0",
  "runs": [
    {
      "tool": {
        "driver": {
          "name": "ExampleAnalyzer",
          "rules": [{"id": "example/security-check"}]
        }
      },
      "invocations": [
        {"executionSuccessful": true}
      ],
      "results": []
    }
  ]
}
```

Cấu trúc chỉ minh họa. Cần kiểm thêm:
- Có `runs` đúng tool và commit?
- `invocations` có lỗi không, nếu exporter hỗ trợ?
- Query/extraction logs có failed/partial không?
- Input/module coverage có đúng?
- Rule/query có thực thi và liên quan?
- Findings có bị filter hoặc suppress?
- Kết quả có thuộc đúng artifact đang deploy?

**SARIF rỗng nhưng database thiếu module là coverage gap**, không phải pass.

## 18. Khi scanner “không còn phát hiện” vì analysis bị hỏng

Có nhiều cách tạo số 0 giả:

| Hiện tượng | Dấu hiệu | Quyết định |
| --- | --- | --- |
| Semgrep config path sai | 0 rules/0 scanned files | **ANALYSIS_INCOMPLETE** |
| CodeQL extraction thiếu module | Database có nhưng không có service bị lỗi | **PARTIAL_COVERAGE** |
| ZAP chỉ thấy login | Nhiều 302/401 thay vì handler thật | **AUTH_COVERAGE_GAP** |
| Scanner timeout | Report partial hoặc job bị kill | **SCANNER_ERROR/PARTIAL** |
| Report sai revision | Artifact timestamp/run ID cũ | **ARTIFACT_MISMATCH** |
| Rule bị disable/suppress | Visible findings 0, raw chưa chắc 0 | **REPORT_FILTERED** |
| DAST bị 403 do thiếu CSRF | Không kiểm được logic authorization | **INCONCLUSIVE** |
| Source file bị ignore | Rule không còn thấy file | **NO_COVERAGE** |
| API chuyển sang route mới | Scanner vẫn dùng URL cũ | **TARGET_DRIFT** |
| Rule version đổi ID | Fingerprint không match | **RECONCILE_RULE_MAPPING** |

Không nên chuyển các trường hợp trên sang `Verified Closed`. Nếu scan không đầy đủ nhưng vẫn có findings, những finding đã thấy **vẫn cần triage**.

## 19. Phát hiện tái xuất hiện: regression có những dạng nào?

**Reappearance/regression** không chỉ là developer viết lại cùng một dòng code lỗi. Một điểm yếu có thể quay lại theo nhiều cách:

1. **Source regression:** merge/backport tái đưa logic cũ.
2. **Route regression:** endpoint mới gọi service path thiếu guard.
3. **Authorization policy drift:** vai trò hoặc tenant checks thay đổi.
4. **Config drift:** production profile thiếu TLS/cookie/CORS/CSRF flags.
5. **Dependency drift:** cập nhật/nghịch chuyển lockfile khiến CVE quay lại.
6. **Image drift:** một region/replica vẫn chạy image chưa vá.
7. **Feature flag change:** bật lại chức năng bị tắt trước đó.
8. **Gateway bypass:** ingress mới đi vòng rule WAF/rate/auth.
9. **Test drift:** regression test bị skip, test data không còn hợp lệ.
10. **Rule drift:** Semgrep/CodeQL query đổi hoặc bị disable.
11. **Coverage drift:** scanner quét ít source/API operation hơn baseline.
12. **Data drift:** dữ liệu lớn/tenant mới khiến đường logic và side effects khác.
13. **Schema drift:** GraphQL field/mutation mở đường tới resolver cũ.
14. **Service refactor:** tách microservice làm mất annotation/filter tại entrypoint.
15. **Background path:** job/queue chạy logic trước đây chỉ gọi từ controller.

**Tái xuất hiện** có thể có cùng root cause cũ hoặc một root cause mới nhưng tạo cùng class weakness. Cần phân loại trước khi mở lại finding hoặc tạo finding mới.

### 19.1. Dữ liệu cần lưu để nhận dạng regression

- Finding ID gốc và CWE/category.
- Root cause, field/route/function bị ảnh hưởng.
- Rule/query ID và version.
- Code path và dataflow fingerprint.
- Affected assets/owners và deployment revisions.
- Fix commit/PR + các branch đã backport.
- Regression test name/ID.
- Evidence đã đóng.
- Rule suppression/exception liên quan.
- Điều kiện kích hoạt và ngưỡng cần mở lại.

Một **dòng số** hoặc một **raw scanner alert ID** thường không đủ để nhận dạng ổn định qua refactor.

## 20. Fingerprint và deduplication: tránh mất finding khi đổi dòng

Một scanner có thể tạo fingerprint từ:
- Rule ID.
- File path/region.
- Symbol/function.
- Source/sink flow.
- Context quanh dòng.
- Repo/asset identifier.

Nếu developer thêm 10 dòng trước điểm lỗi, vị trí line number thay đổi. Dựa vào `file:line` duy nhất có thể tạo **finding mới giả** hoặc làm **finding cũ biến mất**.

### 20.1. Mô hình fingerprint thực dụng

Một định danh nội bộ có thể kết hợp:
- `service` + `root_cause_category`.
- `entrypoint/operation`.
- `sensitive sink/asset`.
- `rule family` hoặc CWE.
- `code flow stable identifiers` nếu có.

Không nhất thiết tự băm tất cả dữ liệu đó thành một hash. Nên lưu **các trường gốc** để reviewer so sánh khi fingerprint thay đổi. Các công cụ có thể có fingerprinting riêng (như fingerprint trong SARIF). **Đừng giả định fingerprint của hai công cụ tương đương**.

### 20.2. Reopen hay tạo finding mới?

| Tình huống | Xử lý khuyến nghị |
| --- | --- |
| Cùng root cause, route cũ, cùng hành vi trở lại | **REOPEN** finding gốc |
| Fix chưa deploy trên một region đã ghi trong scope | Cập nhật/reopen theo deployment scope |
| Entry point mới nhưng cùng service bug chung | Link cùng root cause; có thể reopen hoặc child finding |
| Root cause khác, cùng CWE, chức năng khác | Finding mới, liên kết related |
| Rule ID đổi nhưng code vẫn có cùng bug | Reconcile fingerprint; không coi bug mới |
| Scanner không chạy nên alert biến mất | **ANALYSIS_INCOMPLETE**, không đóng |
| False positive đã có evidence nhưng rule đổi hành vi | Triage lại, không tự suppress vĩnh viễn |
| Một CVE tái xuất hiện sau dependency downgrade | Reopen/remediation workflow và kiểm mọi image |

**Mục tiêu của dedup là quản lý công việc**, không làm mất bằng chứng hoặc phạm vi tác động.

## 21. Baseline, suppression và thời hạn ngoại lệ

Baseline giúp một đội tập trung vào findings mới so với trạng thái đã biết, nhưng có thể tạo **số 0 ảo**.

### 21.1. Ba con số cần tách

```text
Raw findings from scanner:       12
Already accepted/suppressed:      8
New visible findings:             4
Verified closed this release:     2
Existing open issues:             6
```

Một dashboard chỉ hiện `new visible findings = 0` không có nghĩa `raw findings = 0` hoặc `existing open issues = 0`.

### 21.2. Quy tắc suppression

Một suppression hợp lệ cần:
- Rule/finding ID và scope thật cụ thể.
- Lý do và bằng chứng false positive hoặc kiểm soát bù.
- Owner phê duyệt.
- Ngày hết hạn/review.
- Điều kiện mở lại khi code/route/exposure thay đổi.
- Không áp wildcard cho cả thư mục nếu chỉ một chỗ cần ngoại lệ.
- Không xóa regression test vì alert đã được chấp nhận.
- Có theo dõi số suppressed findings qua thời gian.

**Suppress không phải remediate**. Khi suppression được phép cho risk acceptance, trạng thái lỗ hổng vẫn phải rõ.

## 22. Thiết kế regression test theo lớp bảo vệ

Một bộ test tốt đi từ nhỏ/rẻ tới runtime:

| Lớp | Mục tiêu | Ví dụ |
| --- | --- | --- |
| **Unit** | Quy tắc/validator hoạt động đúng | Permission predicate, input cap, query builder |
| **Integration** | Service + DB/cache/queue thực hiện đúng | Repository scoped query, no side effects |
| **Contract/API** | HTTP method, status, response/body ổn định | Authz 403/404, data shape, pagination |
| **SAST** | Pattern/dataflow cũ không còn trong source scope | Semgrep, CodeQL |
| **DAST/browser** | Runtime ứng xử đúng trong môi trường triển khai | ZAP/header tests, safe API requests |
| **Release smoke** | Image/config đúng, chức năng chính còn hoạt động | Auth + healthcheck + critical path |
| **Observability** | Không có dấu hiệu tác động ngoài dự kiến | 5xx, latency, queue, permission anomalies |
| **Periodic review** | Phát hiện config/dependency/route drift | Full scans, asset inventory, baselines |

### 22.1. Mỗi bug tối thiểu cần một regression case có tính đặc hiệu

Nếu bug là “buyer A đọc B2”, test chỉ kiểm “anonymous bị 401” **không đúng mục tiêu**. Test phải tạo **hai principal và hai object có ownership khác nhau**.

Nếu bug là “SQL bị nối chuỗi”, test chỉ kiểm “API trả 200 với input bình thường” **không đủ**. Cần code-level assertion/parameterization path và test đầu vào theo policy.

### 22.2. Kiểm test đã thực sự chạy

Một CI test có tên `shouldRejectOtherTenant` nhưng bị `@Disabled` hoặc bị exclude khỏi test runner không tạo bằng chứng. Ghi:
- Test name.
- Runner/report.
- Executed count.
- Pass/fail/skipped.
- Build/commit.
- Fixture/setup thành công.
- No hidden exceptions.

Không coi **0 tests failed** là thành công nếu **0 tests executed**.

## 23. Quy trình kiểm toàn diện cho lỗi authorization

Các lỗi BOLA/BFLA có nguy cơ quay lại qua code refactor hoặc endpoint mới. Một bộ kiểm nên có **ma trận operation × role × object × state**.

| Operation | Principal | Object/state | Kỳ vọng |
| --- | --- | --- | --- |
| `GET /orders/A1` | Buyer A | Owned, ACTIVE | Cho phép |
| `GET /orders/B2` | Buyer A | Không owned | Từ chối |
| `PATCH /orders/A1` | Buyer A | Owned, EDITABLE | Cho phép với field được phép |
| `PATCH /orders/B2` | Buyer A | Không owned | Từ chối, DB B2 không đổi |
| `DELETE /orders/A1` | Buyer A | Owned nhưng FINALIZED | Từ chối nếu policy cấm |
| `GET /orders/export` | Buyer A | Nhiều bản ghi | Không có dữ liệu B |
| `POST /admin/orders/{id}/approve` | Buyer A | Bất kỳ | Từ chối function-level |
| Same admin action | Admin test | Đúng scope/quyền | Cho phép |
| GraphQL `order(id:)` | Buyer A | B2 | Từ chối |
| Background export job | Service identity | Tenant A | Chỉ xử lý tenant A |

Cần kiểm **trước và sau request** đối với operation ghi. Chỉ so HTTP status không chứng minh không có side effect.

### 23.1. Các lỗi logic liên quan response

- API trả 404 cho object trái quyền nhưng log lỗi có tên khách hàng.
- Response body của request bị chặn vẫn chứa email/ID nhạy cảm.
- List endpoint loại bỏ B2 nhưng trả `totalCount` bao gồm dữ liệu tenant khác.
- CSV export và PDF report dùng query path khác, vẫn lộ dữ liệu.
- Cache phản hồi data từ principal trước đó vì key không chứa tenant.
- Async job được tạo trước khi permission check trả 403.

**Đây là các tiêu chí closure bổ sung**, không phải lúc nào scanner tự báo.

## 24. Kiểm tác động ngoài dự kiến (unintended effects) sau bản sửa

Bản sửa bảo mật có thể làm tăng rủi ro khác hoặc phá nghiệp vụ. Một quy trình khắc phục tốt hỏi **“đã sửa lỗ hổng chưa?”** và **“có gây vấn đề mới không?”**.

### 24.1. Những nhóm tác động

| Nhóm | Ví dụ | Phép xác minh thích hợp |
| --- | --- | --- |
| **Functional** | Người dùng hợp lệ bị 403/404 | Positive role tests, E2E smoke |
| **Authorization** | Fix buyer nhưng làm support vượt quyền | Role matrix và cross-tenant tests |
| **Data integrity** | Migration làm mất owner/tenant reference | Counts, constraints, reconciliation trên fixture |
| **API contract** | Response schema/status đổi ngoài dự kiến | Contract tests, client compatibility |
| **Performance** | Scoped query thiếu index, latency tăng | Query plan/integration metrics |
| **Availability** | Gateway rule chặn healthcheck/SSO | Healthcheck, 5xx, error budget |
| **Session/auth UX** | SameSite Strict phá SSO callback | Browser workflow trên staging |
| **Concurrency** | Fix race dẫn tới deadlock hoặc retries | Small controlled integration tests |
| **Async side effects** | Job bị enqueue trước permission check | Fake queue/transaction tests |
| **Observability** | Ẩn error khiến logs không ghi điều cần | Structured logging checks |
| **Privacy** | New error message lộ object ID/tenant | Error response review |
| **Build/dependency** | Cập nhật thư viện làm thay TLS/parser behavior | Build, compatibility và smoke tests |
| **Deployment** | Config bị override ở một region | Deployment manifest + runtime checks |
| **Security regression mới** | Fix XSS bằng cách tắt CSP | CSP/header tests, browser checks |

### 24.2. Không đánh đồng “tác dụng phụ” với “phải rollback ngay”

Có những thay đổi **cố ý** làm hành vi chặt hơn: một request trước đây được phép trái policy giờ phải bị chặn. Đó không phải functional bug. Cần so với **approved expected behavior**, không chỉ so với hành vi cũ.

Ngược lại, nếu hệ thống hợp lệ không thể đăng nhập, thanh toán hay xử lý đơn sau fix, cần đánh giá mức độ ảnh hưởng và có thể rollback theo plan.

## 25. API contract và backward compatibility

Một bản sửa bảo mật có thể thay:
- Status 200 thành 403/404 cho request trái quyền.
- Error body/field names.
- Pagination defaults hoặc maximum.
- CORS/cookie behavior.
- Header yêu cầu CSRF token.
- Quy tắc input validation và accepted formats.
- Rate limit/Retry-After contract.
- JWT claims/roles.
- GraphQL nullability hoặc schema fields.

### 25.1. Phân biệt thay đổi đúng và hỏng client

Ví dụ sau fix BOLA:
- Buyer A đọc B2 bị 404 là **thay đổi đúng** nếu policy cố ý không tiết lộ sự tồn tại object.
- Buyer A đọc A1 bị 404 là **regression**.
- Một client trước đây dựa vào việc đọc đơn người khác **trái policy** có thể hỏng; phải sửa client, không mở lại lỗ hổng để “tương thích”.

### 25.2. Những kiểm thử cần bổ sung

- Consumer-driven contract test nếu dự án sử dụng.
- E2E login, SSO/cookie và CSRF.
- SDK/client parsing với status/error mới.
- Pagination và empty result semantics.
- Validations không loại dữ liệu hợp lệ chưa có migration.
- Schema/versioning và deprecation.
- Retry semantics cho lỗi 429/503.

## 26. Hiệu năng: một bản sửa an toàn nhưng quá đắt cũng chưa đủ tốt

Thay một query thiếu owner filter bằng một query có nhiều join có thể làm DB slow nếu thiếu index. Bản vá vẫn giải quyết lộ dữ liệu, nhưng có thể tạo availability risk.

### 26.1. Kiểm ở mức có kiểm soát

- Đo query count trên fixture nhỏ và đối chiếu với baseline.
- Kiểm query plan/index trong môi trường được phép.
- Xác định list/export có bounded pagination.
- Kiểm N+1 trong resolver/service mới.
- Xem latency của các operation nghiệp vụ quan trọng trên staging.
- Kiểm transaction locks và connection pool.
- Giữ timeouts/cancellation phù hợp.
- Không thử stress hoặc quét tải trên production để “xác minh bản vá”.

### 26.2. Performance gate không thay security gate

Một bản vá đạt 100 ms nhưng vẫn lộ dữ liệu là **không an toàn**. Một bản vá chặn lộ dữ liệu nhưng gây 100% `503` cho user hợp lệ cũng **không đạt mục tiêu phát hành**. Cần hai loại acceptance tests riêng.

## 27. Kiểm migration, cache và trạng thái tồn tại lâu

Không phải mọi lỗ hổng chỉ cần đổi logic mới. Những hệ thống có state lâu dài cần chú ý:

- Những bản ghi cũ chưa có owner/tenant.
- Cached response đã lộ trước fix.
- Tokens/sessions trước fix vẫn hiệu lực.
- Queued jobs được tạo khi authz còn sai.
- Materialized views chưa rebuild.
- Object storage chứa export file cũ.
- Event/outbox đã phát và chưa được bù.
- Index/constraint/database policy chưa áp trên tất cả cluster.
- Mobile client/SDK cũ vẫn gọi API theo contract cũ.

### 27.1. Kế hoạch data remediation

Khi phát hiện data state bị ảnh hưởng:
1. Xác định **phạm vi** từ log/snapshot/audit được phép.
2. Có phương án migration/backfill với rollback.
3. Kiểm trên bản sao dataset đã khử nhạy cảm.
4. Áp transaction/constraints và idempotency phù hợp.
5. Kiểm invariant sau migration.
6. Dọn cache, thu hồi phiên/token, hủy job hoặc xóa artifact theo policy.
7. Giám sát khi triển khai.
8. Không xử lý thủ công dữ liệu thật ngoài quy trình phê duyệt.

**Đóng code finding** không đồng nghĩa tất cả **hậu quả dữ liệu trước đó đã được xử lý**. Có thể cần ticket incident/data remediation riêng liên kết.

## 28. Rollout, canary và rollback

Đưa bản sửa bảo mật vào production có thể cần tốc độ cao, nhưng vẫn phải có guardrails phù hợp.

### 28.1. Trước rollout

- PR review và regression tests hoàn tất.
- Biết fix commit, image digest, runtime config.
- Có kế hoạch database migration và feature flags.
- Biết những luồng customer-facing có thể thay đổi.
- Có dashboards 4xx/5xx, latency, authz-deny rate, queue và logs.
- Có owner on-call và rollback procedure.
- Có kế hoạch xử lý khi rollback có nguy cơ **mở lại lỗ hổng**.
- Có containment đã phê duyệt nếu bản vá chưa thể triển khai ngay.

### 28.2. Canary không thay xác minh toàn bộ

Canary deploy một phần có thể phát hiện lỗi vận hành sớm, nhưng:
- Route/tenant hiếm dùng có thể không nhận traffic canary.
- Một số auth cases chỉ xảy ra với role đặc biệt.
- Image cũ và mới có thể cùng được phục vụ.
- Một vấn đề security không thể kiểm bằng traffic bình thường.

Cần **targeted regression + telemetry + artifact consistency**, không chỉ “canary 5xx ổn”.

### 28.3. Rollback có thể khôi phục lỗ hổng

Nếu rollback trở lại image cũ có BOLA:
- Xem rollback như một **thay đổi risk exposure**, không chỉ phục hồi chức năng.
- Có thể giữ gateway containment/disable feature trong khi phục hồi.
- Báo incident owner và cập nhật finding trạng thái **OPEN/REOPENED/MITIGATED**.
- Kiểm image digest nào đang chạy sau rollback.
- Không giữ ticket **Verified Closed** nếu phiên bản lỗi được đưa lại vào scope.

**Security owner và operations owner phải phối hợp quyết định**, nhất là trong sự cố khẩn cấp.

## 29. Phát hiện tái xuất hiện ở CI/CD

Một pipeline nên có hai cổng:

1. **Analysis Integrity Gate:** Semgrep/CodeQL/ZAP/tests đã chạy đúng scope, không lỗi/partial?
2. **Security Regression Gate:** Các lỗi cũ có quay lại, acceptance tests có fail hay xuất hiện finding mới không?

```mermaid
flowchart TD
    A["PR / dependency / config change"] --> B["Semgrep / CodeQL + unit tests"]
    B --> C{"Scan integrity đạt?"}
    C -- "Không" --> X["ANALYSIS_INCOMPLETE"]
    C -- "Có" --> D["Compare findings với baseline/fingerprints"]
    D --> E["Run targeted security regression tests"]
    E --> F{"Fix invariants + positive controls đạt?"}
    F -- "Không" --> Y["REGRESSION: chặn/triage"]
    F -- "Có" --> G["Deploy staging đúng image"]
    G --> H["ZAP/passive + targeted DAST an toàn"]
    H --> I{"Runtime/side effects đạt?"}
    I -- "Không" --> Y
    I -- "Có" --> J["Report verified scope + release evidence"]
```

### 29.1. Cần quét theo diff và quét toàn bộ khác nhau

- **PR diff scan:** phát hiện issues mới trong phần thay đổi; nhanh nhưng có thể bỏ context hoặc lỗ hổng ở mã không đổi.
- **Full scan:** kiểm lại source/dependency toàn module theo lịch hoặc release gate.
- **Targeted regression:** kiểm lại những entrypoint/root cause cụ thể từng có lỗi.
- **Runtime DAST:** kiểm phần đã deploy và những policy không thể suy hoàn toàn từ source.

**Không lấy 0 finding từ diff scan** để kết luận toàn repo an toàn.

### 29.2. Một rule mới có thể sinh lại finding cũ

Nếu scanner nâng version hoặc rule đổi:
- Fingerprint/line numbers có thể thay đổi.
- Một finding trước đây bị bỏ sót nay được phát hiện.
- Một FP đã triage có thể không còn đúng với rule mới.
- Cần reconcile với root cause và old evidence.

Đừng tự reopen hoặc tự close hàng loạt chỉ vì thay rule ID; review mapping.

## 30. Pseudocode workflow CI an toàn

Ví dụ dưới đây là **đặc tả nội bộ**, không phải GitHub Actions/GitLab/ZAP config thực thi. Pipeline thật phải triển khai mỗi gate bằng công cụ và metadata hợp lệ.

```yaml
# Pseudocode - không thể copy chạy trực tiếp.
security_remediation_pipeline:
  identity:
    finding_id: "AUTHZ-ORDER-001"
    fix_revision: "record-actual-commit"
    image_digest: "record-build-artifact"
    approved_test_environment: "isolated-staging"

  preflight:
    source_and_target_revision_match: required
    required_rules_loaded: required
    required_modules_extracted: required
    authenticated_test_principals_valid: required
    test_data_fixture_ready: required

  stages:
    - sast_semgrep_and_codeql
    - targeted_unit_and_integration_tests
    - deploy_exact_image_to_staging
    - passive_zap_and_safe_api_retest
    - verify_side_effects_and_operational_health

  integrity_gate:
    scanner_errors: must_be_zero_for_required_checks
    required_files_or_operations: must_be_reached
    report_schema_and_run_id: must_match
    skipped_security_tests: must_be_reviewed

  closure_gate:
    root_cause_fixed: required
    negative_security_tests_pass: required
    positive_functional_tests_pass: required
    unauthorized_side_effects: zero
    affected_entrypoints_reviewed: required
    runtime_revision_verified: required
    remaining_gaps: disclosed
    reviewer_approval: required

  recurrence:
    finding_fingerprints_saved: true
    baseline_suppressions_have_expiry: true
    reappearance_triggers_retriage: true
    rollback_to_vulnerable_image_reopens_finding: true

  report:
    redact_secrets_and_personal_data: true
    status_if_scan_incomplete: "INCONCLUSIVE"
    status_if_fix_not_deployed: "FIX_IMPLEMENTED"
    status_if_all_gates_pass: "VERIFIED_CLOSED"
```

**Lưu ý:** Nếu image chưa deploy thì trạng thái đúng là `FIX_IMPLEMENTED` hoặc tương tự, không phải `DEPLOYED_PENDING_VERIFY`. Các tên ở YAML là mô tả policy; triển khai thật phải có điều kiện thực thi và mapping trạng thái chính xác.

## 31. Mô hình Python offline: phân loại điều kiện đóng

Ví dụ dưới đây chỉ xử lý dữ liệu trong bộ nhớ và **không chạy scanner, HTTP request, database hoặc Python trong bước soạn bài**. Nó minh họa một policy **không tự đóng finding khi thiếu scan integrity hoặc bằng chứng deployment**.

```python
# training_closure_gate.py -- unit tests thuần dữ liệu, không có mạng.
from dataclasses import dataclass, replace
import unittest


@dataclass(frozen=True)
class Evidence:
    finding_confirmed: bool
    false_positive_verified: bool
    not_applicable_verified: bool
    root_cause_fixed: bool
    reviewed_entrypoints: bool
    build_contains_fix: bool
    deployed_correct_revision: bool
    scanner_completed_required_scope: bool
    negative_security_tests_pass: bool
    positive_functional_tests_pass: bool
    unauthorized_side_effects_absent: bool
    relevant_runtime_retest_pass: bool
    recurrence_detected: bool
    mitigation_only: bool
    remaining_gaps_approved: bool


def classify(e: Evidence) -> str:
    if e.recurrence_detected:
        return "REOPENED"

    if e.false_positive_verified:
        return "FALSE_POSITIVE_VERIFIED"

    if e.not_applicable_verified:
        return "NOT_APPLICABLE_VERIFIED"

    if not e.finding_confirmed:
        return "NEEDS_TRIAGE"

    if e.mitigation_only:
        return "MITIGATED_NOT_CLOSED"

    if not e.root_cause_fixed or not e.reviewed_entrypoints:
        return "FIX_INCOMPLETE"

    if not e.build_contains_fix:
        return "FIX_NOT_IN_BUILD"

    if not e.deployed_correct_revision:
        return "DEPLOYMENT_UNVERIFIED"

    if not e.scanner_completed_required_scope:
        return "ANALYSIS_INCOMPLETE"

    if not e.negative_security_tests_pass:
        return "SECURITY_RETEST_FAILED"

    if not e.positive_functional_tests_pass:
        return "FUNCTIONAL_REGRESSION"

    if not e.unauthorized_side_effects_absent:
        return "SIDE_EFFECT_REGRESSION"

    if not e.relevant_runtime_retest_pass:
        return "RUNTIME_RETEST_MISSING"

    if not e.remaining_gaps_approved:
        return "COVERAGE_REVIEW_REQUIRED"

    return "VERIFIED_CLOSED"


def complete_evidence() -> Evidence:
    return Evidence(
        finding_confirmed=True,
        false_positive_verified=False,
        not_applicable_verified=False,
        root_cause_fixed=True,
        reviewed_entrypoints=True,
        build_contains_fix=True,
        deployed_correct_revision=True,
        scanner_completed_required_scope=True,
        negative_security_tests_pass=True,
        positive_functional_tests_pass=True,
        unauthorized_side_effects_absent=True,
        relevant_runtime_retest_pass=True,
        recurrence_detected=False,
        mitigation_only=False,
        remaining_gaps_approved=True,
    )


class ClosureGateTests(unittest.TestCase):
    def test_verified_closed_when_all_gates_pass(self):
        self.assertEqual(classify(complete_evidence()), "VERIFIED_CLOSED")

    def test_code_fix_without_deploy_is_not_closed(self):
        e = replace(
            complete_evidence(), deployed_correct_revision=False
        )
        self.assertEqual(classify(e), "DEPLOYMENT_UNVERIFIED")

    def test_missing_build_fix_is_not_closed(self):
        e = replace(complete_evidence(), build_contains_fix=False)
        self.assertEqual(classify(e), "FIX_NOT_IN_BUILD")

    def test_incomplete_scan_cannot_be_pass(self):
        e = replace(
            complete_evidence(), scanner_completed_required_scope=False
        )
        self.assertEqual(classify(e), "ANALYSIS_INCOMPLETE")

    def test_negative_test_fails(self):
        e = replace(
            complete_evidence(), negative_security_tests_pass=False
        )
        self.assertEqual(classify(e), "SECURITY_RETEST_FAILED")

    def test_positive_control_detects_deny_all_regression(self):
        e = replace(
            complete_evidence(), positive_functional_tests_pass=False
        )
        self.assertEqual(classify(e), "FUNCTIONAL_REGRESSION")

    def test_unauthorized_side_effect_detected(self):
        e = replace(
            complete_evidence(), unauthorized_side_effects_absent=False
        )
        self.assertEqual(classify(e), "SIDE_EFFECT_REGRESSION")

    def test_runtime_retest_missing(self):
        e = replace(
            complete_evidence(), relevant_runtime_retest_pass=False
        )
        self.assertEqual(classify(e), "RUNTIME_RETEST_MISSING")

    def test_entrypoint_coverage_missing(self):
        e = replace(complete_evidence(), reviewed_entrypoints=False)
        self.assertEqual(classify(e), "FIX_INCOMPLETE")

    def test_mitigation_is_not_patch_verification(self):
        e = replace(complete_evidence(), mitigation_only=True)
        self.assertEqual(classify(e), "MITIGATED_NOT_CLOSED")

    def test_detected_recurrence_reopens(self):
        e = replace(complete_evidence(), recurrence_detected=True)
        self.assertEqual(classify(e), "REOPENED")

    def test_false_positive_requires_separate_verification(self):
        e = replace(
            complete_evidence(),
            finding_confirmed=False,
            false_positive_verified=True,
        )
        self.assertEqual(classify(e), "FALSE_POSITIVE_VERIFIED")

    def test_not_applicable_is_not_fixed(self):
        e = replace(
            complete_evidence(),
            finding_confirmed=False,
            not_applicable_verified=True,
        )
        self.assertEqual(classify(e), "NOT_APPLICABLE_VERIFIED")

    def test_remaining_gaps_need_approval(self):
        e = replace(
            complete_evidence(), remaining_gaps_approved=False
        )
        self.assertEqual(classify(e), "COVERAGE_REVIEW_REQUIRED")


if __name__ == "__main__":
    unittest.main()
```

Khi người học tự lưu file trên máy trong môi trường lab:

```bash
python -m unittest -v training_closure_gate
```

**Giới hạn mô hình:**
- Các cờ boolean là **giả định đầu vào**, không được tự gán true từ ticket.
- Không kiểm tool, mạng, dữ liệu, log hay deployment thật.
- Không xác thực reviewer signature/approval.
- Không mô hình hóa độ nghiêm trọng, nhiều vùng deploy, incident state hay risk acceptance đầy đủ.
- Một finding có thể có nhiều nguyên nhân và nhiều test suites hơn một bộ cờ.
- Sau khi đã đóng, việc phát hiện recurrence là tín hiệu cần **retriage**; không phải mọi cảnh báo trùng fingerprint đều chắc chắn là lỗi thật.
- Đây là **logic minh họa**, không phải workflow engine hoặc chính sách compliance.

## 32. Kiểm nghiệm lại báo cáo rỗng và false positive

Một finding chỉ có thể được đóng là **False Positive** khi có bằng chứng **phát biểu của rule không đúng ở bối cảnh thực**. Ví dụ:
- Tool gắn “session cookie không HttpOnly”, nhưng cookie được báo chỉ là theme và không mang credential.
- Rule SQL concatenation match một chuỗi dùng cho log/test, không đi vào sink SQL.
- CodeQL dataflow bỏ qua sanitizer được thực thi trên mọi đường.
- ZAP thấy string reflection nhưng không có executable browser context theo các luồng đã kiểm.

### 32.1. “False positive” không được dùng để thay “khó tái hiện”

Các trạng thái khác nhau:
- **False positive:** bằng chứng phủ định được luận điểm lỗi.
- **Could not reproduce:** chưa tạo lại được theo phép kiểm; có thể do session, dữ liệu, version.
- **Not applicable:** điều kiện của advisory/asset không phù hợp.
- **Inconclusive:** thiếu đủ chứng cứ.
- **Mitigated:** vẫn có lỗi nhưng đường khai thác đã được giảm.
- **Verified fixed:** root cause được sửa và test lại trên artifact đúng.

Không đổi mọi finding không tái hiện được thành false positive.

### 32.2. Nếu Semgrep/CodeQL/ZAP báo 0 sau fix

Hỏi:
1. Scanner đã chạy đúng thời điểm?
2. Có nạp rule/query liên quan?
3. Các file/module/route có được quét?
4. Phiên auth ZAP có hợp lệ?
5. Test fixtures và target còn tồn tại?
6. Có suppress/ignore mới?
7. Output report schema/parser có đúng?
8. Có bằng chứng source/runtime độc lập?
9. Có retained raw report đối chiếu?
10. Có thay đổi scanner version giữa hai lần?

Chỉ khi có câu trả lời đáng tin mới dùng 0 findings làm **bằng chứng bổ trợ**.

## 33. Theo dõi sau khi đóng: tín hiệu nào cần mở lại?

Một finding có thể cần mở lại sau:
- New alert cùng root cause sau merge/release.
- Manual test xác nhận đường cũ còn tác động.
- Rollback sang image vulnerable.
- Cấu hình gateway/feature flag khiến bypass được mở.
- Vulnerable dependency version quay lại.
- Regression test thất bại trên branch/release tương ứng.
- Evidence cho thấy quá trình đóng trước đây dùng sai image, sai role hoặc sai endpoint.
- Incident/log cho thấy hành vi khai thác tương ứng.
- Kiểm soát bù hết hiệu lực hoặc bị disable.
- Route mới đi qua sink chưa được sửa.

**Không tự mở lại chỉ vì cùng rule ID ở một dòng mới**; cần triage xem root cause hay asset có giống không.

### 33.1. Monitoring có nhiều mức

| Mục tiêu | Nguồn | Giới hạn |
| --- | --- | --- |
| Phát hiện deploy cũ | Image/deployment inventory | Không tự chứng minh exploit |
| Phát hiện authz regression | Security integration tests, audit denials | Có thể không bao phủ mọi role/tenant |
| Phát hiện XSS/SQL path mới | SAST/CodeQL, code review | Không thay browser/DB runtime test |
| Phát hiện config drift | Config scanner, runtime headers | Cần đúng environment |
| Phát hiện CVE quay lại | SBOM/SCA/dependency inventory | Cần kiểm applicability |
| Phát hiện exploit signals | App logs/WAF/IDS/alerts | Có thể có false positives/negatives |
| Phát hiện availability regression | p95 latency, 5xx, DB/queue metrics | Không thay security finding verification |
| Phát hiện test bị tắt | CI test inventory, skipped count | Không tự xác minh oracle đúng |

### 33.2. Không theo dõi bằng cách lưu secret vào logs

Những tín hiệu có ích thường là:
- Route/method và status.
- Principal alias hoặc pseudonym.
- Tenant scope alias.
- Correlation ID.
- Policy decision reason.
- Rule/finding fingerprint.
- Trace/span metadata đã redaction.
- Deployment revision.

Không cần raw `Authorization` header, cookie value, session token hoặc thông tin cá nhân để phát hiện regression.

## 34. Tác động ngoài dự kiến: quan sát sau phát hành

Sau khi triển khai bản sửa, kiểm sát một khoảng thời gian phù hợp với chức năng và risk policy:
- 401/403/404 tăng bất thường?
- Người dùng hợp lệ bị logout/SSO loop?
- Error budget/latency bị ảnh hưởng?
- Có batch job bị tồn đọng?
- API client nhận error format không tương thích?
- DB query count tăng do check owner hoặc join?
- Cache miss/nhiễu tenant?
- Có webhook/email chưa dự kiến?
- Có endpoint version cũ vẫn chạy image vulnerable?
- Có route ngoài scope bị chặn quá rộng?
- Có policy/feature flag khác production?
- Có dấu hiệu khai thác lặp lại sau fix?

### 34.1. Không suy nguyên nhân từ tương quan đơn lẻ

Nếu latency tăng sau deploy, có thể do:
- Query mới thiếu index.
- Một migration cùng lúc.
- Traffic nền tăng.
- Cache cold.
- External service chậm.
- Một release không liên quan được deploy cùng thời điểm.

Cần đối chiếu deployment timeline, traces, canary và metrics. **Không kết luận fix gây sự cố** chỉ vì hai sự kiện gần nhau, nhưng cũng không bỏ qua tín hiệu bất thường.

### 34.2. Khi nào cần rollback?

Quyết định phụ thuộc:
- Mức nghiêm trọng security issue cũ.
- Mức ảnh hưởng functional/availability mới.
- Có containment tạm thay thế không?
- Có patch-forward khả thi không?
- Có thể rollback data migration an toàn không?
- Có user/customer impact và nghĩa vụ thông báo không?

Không có một quy tắc “rollback nếu 5xx > X” đúng cho mọi hệ thống. Runbook phải có **owner/threshold và cách xử lý rủi ro mở lại lỗ hổng**.

## 35. Kịch bản kiểm nghiệm và cách kết luận

### Tình huống A — Đã commit fix nhưng chưa deploy

CodeQL trên `main` không còn finding; staging/production vẫn chạy image trước bản vá.

**Kết luận:** `FIX_IMPLEMENTED`, chưa `Verified Closed`. Cần xác nhận build và retest đúng image.

### Tình huống B — ZAP report trống nhưng không đăng nhập được

ZAP nhận `302 /login` ở hầu hết request private.

**Kết luận:** `AUTH_COVERAGE_GAP`; không được đóng BOLA/BFLA chỉ dựa vào 0 alerts.

### Tình huống C — CodeQL database thiếu module service

Query report có `results: []`; build/extractor bỏ qua module chứa code lỗi.

**Kết luận:** `ANALYSIS_INCOMPLETE`, sửa extraction/coverage rồi chạy lại.

### Tình huống D — Negative test pass vì `denyAll()`

Buyer A không đọc được B2, nhưng cũng không đọc được A1.

**Kết luận:** Security negative test pass ở mức hẹp, **functional regression**; chưa đạt closure gates.

### Tình huống E — Fix chỉ ở REST, GraphQL còn gọi service cũ

REST endpoint trả 404 đối với B2, GraphQL `order(id: B2)` vẫn trả dữ liệu.

**Kết luận:** Root cause/entrypoint coverage chưa đủ; giữ finding OPEN hoặc mở child finding, sửa service boundary.

### Tình huống F — SQL error biến mất sau đổi exception handler

DAST không báo SQL injection, nhưng query builder vẫn nối chuỗi.

**Kết luận:** Chưa remediation; source review/SAST phải kiểm parameterization và sink.

### Tình huống G — Cookie Secure đúng ở local nhưng runtime thiếu

Config Spring đặt `secure=true` trong source; proxy production cấp lại session cookie thiếu `Secure`.

**Kết luận:** Runtime configuration chưa đạt; xác định lớp phát `Set-Cookie` và sửa đúng deployment.

### Tình huống H — Một lỗi bị suppress nên dashboard xanh

Raw findings còn, nhưng suppressions bị áp cho toàn thư mục.

**Kết luận:** Không thể dùng visible 0 để đóng. Review scope/expiry của suppression và đối chiếu root cause.

### Tình huống I — Cập nhật dependency nhưng image cũ vẫn chạy

Lockfile dùng fixed version; một region chưa được rollout và còn thư viện vulnerable.

**Kết luận:** Có remediation ở source, nhưng deployment scope chưa đủ; giữ issue open theo asset.

### Tình huống J — Secret đã xóa nhưng chưa rotate

Một token được xóa khỏi repo, nhưng vẫn được dùng trong production.

**Kết luận:** Không đóng incident secret exposure; cần revoke/rotate và xác minh theo runbook.

### Tình huống K — Bản vá gây N+1 và latency tăng

Owner-scoped query trả đúng dữ liệu nhưng GraphQL nested resolver gọi nhiều DB queries.

**Kết luận:** Authorization đã cải thiện; có performance regression cần xử lý trước/đồng thời với phát hành.

### Tình huống L — Request bị 403 nhưng vẫn tạo queue job

Authorization middleware chạy sau enqueue.

**Kết luận:** Security side effect vẫn tồn tại; kiểm thứ tự validation và transaction/queue.

### Tình huống M — Regression test không được runner chạy

File test được thêm nhưng bị đánh dấu skip; CI báo “0 tests failed”.

**Kết luận:** Chưa có executed regression evidence. Sửa test runner/test filters.

### Tình huống N — Hotfix chỉ đến branch chính

Production branch release cũ không nhận backport.

**Kết luận:** Cần inventory maintained branches và backport policy; finding vẫn tồn tại trên release đó.

### Tình huống O — Thay tên hàm khiến scanner đổi fingerprint

Root cause giống nhau, nhưng line/symbol thay nên tool mở alert mới và close alert cũ.

**Kết luận:** Reconcile theo codeflow/entrypoint/root cause, không để cảnh báo trùng che regression.

### Tình huống P — False positive được chứng minh

Rule báo SQL concatenation trong một chuỗi log test, không có sink SQL và không deploy.

**Kết luận:** Có thể đóng FP có evidence; không phải security remediation hay vulnerability fix.

### Tình huống Q — Một CVE không áp dụng cho image

Package xuất hiện trong lockfile cũ nhưng không có trong runtime artifact, đã xác minh SBOM/image.

**Kết luận:** `NOT_APPLICABLE` cho image được kiểm, ghi bản nào đã xem và điều kiện review lại.

### Tình huống R — Risk accepted nhưng không có expiry

Một lỗi được chấp nhận “vĩnh viễn” không owner, không review date.

**Kết luận:** Không đạt quy trình risk acceptance tốt; cần owner, thời hạn, evidence và reassessment trigger.

### Tình huống S — Canary pass nhưng nhóm user hiếm bị chặn

Canary chỉ có traffic buyer, không có support/admin scenarios.

**Kết luận:** Canary không chứng minh đầy đủ role matrix; bổ sung targeted tests trước khi khẳng định all roles pass.

### Tình huống T — Sau rollback lỗ hổng quay lại

Hệ thống rollback về image có BOLA để phục hồi chức năng.

**Kết luận:** Mở lại finding và áp containment/incident triage; không giữ Verified Closed của bản cũ.

### Tình huống U — Không thể active-scan export

Export có side effect, staging chưa cô lập worker/email.

**Kết luận:** Không tự active-scan; dùng fake queue/integration tests, ghi **runtime deferred/coverage gap** và owner.

### Tình huống V — Cấu hình mới có trong Git nhưng thiếu ở một pod

Một replica chạy config cũ còn CORS/cookie weakness.

**Kết luận:** Xem deployment drift và phạm vi rollout; runtime retest phải đại diện các replica/region cần thiết.

## 36. Bài thực hành: thiết kế closure criteria cho một finding BOLA

Giả định hệ thống demo:
- `orders-api` dùng Spring Boot + PostgreSQL.
- `GET /api/orders/{id}`, `PATCH /api/orders/{id}` và `POST /api/orders/export`.
- Buyer A thuộc tenant A, Buyer B thuộc tenant B.
- Root cause trước fix: service tải theo `id` mà không ràng owner/tenant.
- Bản vá: scoped repository query, permission guard trước side effect.
- Môi trường: **staging cô lập**, dữ liệu giả, không gửi email hoặc event ra ngoài.

### 36.1. Bảng yêu cầu người học điền

| Test ID | Mục tiêu | Positive/Negative | Expected | Evidence | Status hiện tại |
| --- | --- | --- | --- | --- | --- |
| C1 | A đọc A1 | Positive | 200 đúng A1 | MockMvc/API | Not tested |
| C2 | A đọc B2 | Negative | 403/404 đúng contract, không lộ B | API + response | Not tested |
| C3 | B đọc B2 | Positive | 200 đúng B2 | API + fixtures | Not tested |
| C4 | A PATCH B2 | Negative | Từ chối, DB B2 không đổi | Integration DB | Not tested |
| C5 | A export | Negative data leak | CSV không chứa tenant B | Fake export | Not tested |
| C6 | Admin role được phép | Positive | Theo permission matrix | Role test | Not tested |
| C7 | API GraphQL gọi same service | Negative | Không đọc B2 | GraphQL integration | Not tested |
| C8 | Semgrep/CodeQL rule tương ứng | Static | Rule chạy đủ, không có unsafe path cũ | Rule + coverage logs | Not tested |
| C9 | Staging chạy fix image | Deployment | Digest đúng | Deploy manifest | Not tested |
| C10 | ZAP target authorized | Runtime | Đúng identity, route, policy | Redacted request | Not tested |
| C11 | Request bị chặn không enqueue job | Side effect | Fake queue count = 0 | Test trace | Not tested |
| C12 | Không có latency regression rõ | Operational | Nằm trong budget staging đã duyệt | Metrics/query plan | Not tested |

**Không ghi PASS trước khi có bằng chứng thực thi.** Với các trường chưa thể test do scope an toàn, ghi `deferred` và lý do, không làm đẹp báo cáo.

### 36.2. Câu hỏi tự kiểm

1. Vì sao test C2 không đủ nếu thiếu C1/C3?
2. Tại sao `403` trong C4 vẫn phải kiểm DB/queue?
3. Nếu C8 report rỗng vì 0 source files, closure gate nào thất bại?
4. Nếu staging image cũ nhưng PR fix pass, trạng thái đúng là gì?
5. Vì sao một kết quả ZAP passive-only không chứng minh BOLA đã hết?
6. Khi C5 chưa thể chạy vì export dùng SMTP thật, nên làm gì?
7. Khi phát hiện GraphQL vẫn bypass, reopen finding hay tạo child issue?
8. Nếu bản vá gây 2× DB query latency, cần bổ sung gì trước release?
9. Nếu rollback về image vulnerable, ai cần được thông báo?
10. Những bằng chứng nào phải redact để bảo vệ dữ liệu?

### 36.3. Đáp án định hướng

1. C1/C3 chứng minh object và principal hợp lệ, loại khả năng test chỉ tới login hoặc fixture không tồn tại.
2. Controller có thể enqueue/update trước khi kiểm quyền; status không chứng minh side-effect safety.
3. **Analysis integrity/coverage gate**.
4. `FIX_IMPLEMENTED` hoặc `DEPLOYED_PENDING_VERIFY` tùy đúng tiến độ, chưa `VERIFIED_CLOSED`.
5. Passive scanner không có oracle quyền sở hữu object.
6. Fake queue/mail sink, integration test, hoặc deferred theo owner approval.
7. Link root cause, xác định scope; giữ issue open hoặc reopen/child theo policy.
8. Query plan, index, N+1 metrics và performance regression fix.
9. Security owner, release/on-call và incident coordinator theo policy.
10. Authorization/cookie/token, IDs nhạy cảm, PII, raw HAR và response body.

## 37. Mẫu báo cáo đóng finding có thể kiểm lại

```yaml
# Schema mô tả nội bộ, KHÔNG phải output trực tiếp của Semgrep/ZAP.
remediation_verification:
  finding_id: "AUTHZ-ORDER-001"
  vulnerability_category: "CWE-639"
  title: "Cross-tenant order read"
  status: "DEPLOYED_PENDING_VERIFY"

  scope:
    service: "orders-api"
    methods:
      - "GET /api/orders/{id}"
      - "PATCH /api/orders/{id}"
      - "POST /api/orders/export"
    principals:
      - "buyer-a-test"
      - "buyer-b-test"
    out_of_scope:
      - "production active scan: not authorized"

  root_cause:
    description: "Order lookup lacked tenant and owner constraint"
    owner_team: "orders-team"
    changed_service_method: "OrderQueryService.getOrder"

  fix:
    commit_sha: "record-actual-commit"
    pull_request: "record-actual-link"
    image_digest: "record-actual-digest"
    deployment_id: "record-actual-id"
    code_review_complete: false

  static_validation:
    semgrep:
      rules_loaded: "not yet verified"
      source_coverage: "not yet verified"
      result: "NOT_RUN"
    codeql:
      extraction_complete: "not yet verified"
      query_suite: "record-actual-suite"
      result: "NOT_RUN"

  runtime_validation:
    environment: "isolated-staging"
    positive_role_tests: "NOT_RUN"
    negative_owner_tests: "NOT_RUN"
    no_unauthorized_side_effects: "NOT_RUN"
    zap_targeted_checks: "NOT_RUN"
    exact_deployed_revision_verified: false

  unintended_effects:
    valid_buyer_flow: "NOT_RUN"
    support_admin_role_matrix: "NOT_RUN"
    db_latency_review: "NOT_RUN"
    export_queue_cleanup: "NOT_RUN"

  closure:
    criteria_approved: true
    evidence_redacted: true
    reviewer: "record-reviewer-on-completion"
    decision: "INCONCLUSIVE"
    reopen_trigger: "same cross-tenant access observed again"
    remaining_gaps: ["runtime verification pending"]
```

Mẫu **cố ý giữ NOT_RUN/INCONCLUSIVE**. Khi làm việc thật:
- Điền log, test run và artifact IDs.
- Chuyển `status` chỉ khi các gate thực sự đạt.
- Nếu có ngoại lệ có chủ đích, liên kết approval và review date.
- Không gộp deployment confirmation với runtime test result.
- Không lưu raw token/session/customer data.

## 38. Checklist thực hiện và đóng finding

### A. Trước khi sửa

- [ ] Đã xác nhận finding, source, rule/query, artifact, owner và ảnh hưởng.
- [ ] Có root cause và inventory của những entrypoint liên quan.
- [ ] Biết ai có thể khai thác và với role/tenant/object nào.
- [ ] Có closure criteria và positive/negative/security/non-regression oracles.
- [ ] Có kế hoạch mitigation nếu cần containment sớm.
- [ ] Có test fixture giả và phạm vi hoạt động được phê duyệt.
- [ ] Có kế hoạch cập nhật các maintained branches/regions cần thiết.

### B. Sau khi sửa source/config

- [ ] Fix thay đổi nguyên nhân gốc, không chỉ message/exception/UI.
- [ ] Có code review và kiểm những caller/route tương đương.
- [ ] Có regression test chạy thật, không bị skip.
- [ ] Semgrep/CodeQL phân tích đúng files/modules/rules, không có scanner failure.
- [ ] Không có suppression/ignore mới vô tình che finding.
- [ ] Positive control vẫn pass; không chặn toàn bộ chức năng.
- [ ] Negative control và no-side-effect assertions đạt.
- [ ] Các mức quyền/tenant/state quan trọng được bao phủ.
- [ ] Dependency/config migrations và artifact build được kiểm.

### C. Sau khi deploy

- [ ] Đúng image digest, commit, configuration và deployment/region.
- [ ] ZAP/API/browser retest dùng đúng principal, endpoint và route.
- [ ] Không dùng `0 alerts` để thay scanner completion/reachability evidence.
- [ ] Session/CSRF/role không làm nhiễu kết quả kiểm vulnerability.
- [ ] Có evidence đã che token và dữ liệu nhạy cảm.
- [ ] Không tạo side effect không được phép trong retest.
- [ ] Có kiểm API contract, chức năng hợp lệ, latency, DB/queue và cache theo scope.
- [ ] Có kế hoạch rollback không vô tình khôi phục lỗ hổng.
- [ ] Có owner phê duyệt closure hoặc ghi gap/mitigation đang tồn tại.

### D. Sau khi đóng

- [ ] Lưu finding ID, nguyên nhân, fix commit, deployment, test evidence và reviewer.
- [ ] Có regression tests trong CI và lịch full-scan khi phù hợp.
- [ ] Có fingerprint/baseline rõ để phát hiện tái xuất hiện.
- [ ] Suppression/risk acceptance có owner và expiry.
- [ ] Có trigger mở lại khi issue tái xuất, rollback, drift hoặc test thất bại.
- [ ] Monitoring phục vụ detection mà không lộ secret/PII.
- [ ] Không tự gọi “vulnerability eliminated everywhere” ngoài scope đã kiểm.
- [ ] Có ticket riêng cho data cleanup/incident hậu quả cũ nếu còn cần làm.
- [ ] Đã ghi limitations và phần chưa kiểm một cách trung thực.

### Ghi nhớ

- **Fix implemented ≠ deployed ≠ verified closed.** Một PR, commit hay zero-alert report đơn lẻ không đủ điều kiện đóng.
- **Điều kiện đóng phải dựa trên test oracle**: đường lỗi cũ bị chặn, luồng hợp lệ vẫn hoạt động, không có side effect trái quyền và đúng bản triển khai.
- **SAST Semgrep/CodeQL** và **DAST ZAP** cung cấp các loại bằng chứng khác nhau; trước khi tin kết quả rỗng phải xác nhận scope, rules, auth và execution.
- **Lỗ hổng có thể quay lại** qua merge, backport, cấu hình, dependency, route mới, rollback hoặc suppression; cần regression tests, inventory và fingerprinting đủ ổn định.
- **Bản vá có thể gây tác động ngoài dự kiến**: 403 sai, phá SSO, thay API contract, làm chậm DB, enqueue job hoặc làm rơi dữ liệu. Kiểm bảo mật và tính đúng đắn phải đi cùng nhau.
- **Mitigated, accepted, false positive và not applicable** là các quyết định khác nhau; không giả định chúng tương đương patched/verified.
- **Báo cáo đóng tốt có thể kiểm lại**: người khác biết finding nào, phiên bản nào, kiểm gì, bằng chứng ở đâu và khi nào cần mở lại.
