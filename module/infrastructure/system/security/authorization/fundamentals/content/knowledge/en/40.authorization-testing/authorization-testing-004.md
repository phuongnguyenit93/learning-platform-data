# Role matrix test: kiểm thử ma trận vai trò trong hệ thống phân quyền

Một hệ thống có thể trả đúng HTTP `403 Forbidden` trong vài trường hợp thử thủ công nhưng vẫn có lỗ hổng ở những tổ hợp khác: `viewer` vô tình sửa tài liệu qua endpoint phụ, `editor` của tenant B sửa dữ liệu tenant A, hoặc tài khoản đã bị thu hồi role vẫn dùng được token cũ. **Role matrix test** biến quy tắc phân quyền thành các trường hợp kiểm thử có hệ thống, để xác nhận **ai được thực hiện hành động nào trên tài nguyên nào, trong ngữ cảnh nào**.

Bài thuộc chương **Authorization testing** của module `SECURITY_AUTHORIZATION_FUNDAMENTALS`. Mục tiêu kết nối kiểm thử với nền tảng **subject – action – resource – context**, phân biệt xác thực với phân quyền, mô hình RBAC/ABAC, quyền cấp đối tượng và tenant, thực thi quyết định tại server, quản lý chính sách, kiểm toán và các lỗ hổng truy cập như BOLA/IDOR.

Ví dụ xuyên suốt là API quản lý tài liệu nhiều tenant. Một tài khoản có thể là `editor` tại tenant A nhưng chỉ là `viewer` tại tenant B. Ma trận kiểm thử phải thể hiện được sự khác biệt đó và xác minh rằng một quyết định từ chối **thực sự ngăn việc đọc, sửa, xóa hoặc xuất dữ liệu**, kể cả khi API có nhiều đường thực thi.

## 1. Role matrix test là gì?

**Role matrix** là bảng các quyền kỳ vọng theo vai trò và hành động. **Role matrix test** là quá trình biến bảng đó thành dữ liệu kiểm thử, thiết lập bối cảnh thực tế và đối chiếu kết quả của hệ thống với chính sách đã phê duyệt.

Ví dụ chính sách đơn giản dành cho tài liệu chưa khóa, cùng tenant, không thuộc loại nhạy cảm:

| Vai trò trong tenant | `document:read` | `document:update` tài liệu của mình | `document:update` tài liệu người khác | `document:delete` | `document:export` |
| --- | --- | --- | --- | --- | --- |
| Chưa xác thực | 401 | 401 | 401 | 401 | 401 |
| `viewer` | Cho phép | Từ chối | Từ chối | Từ chối | Từ chối |
| `editor` | Cho phép | Cho phép | Từ chối | Từ chối | Từ chối |
| `tenant_admin` | Cho phép | Cho phép | Cho phép | Cho phép | Chỉ khi đáp ứng xác thực tăng cường |
| Không có membership tại tenant đích | Từ chối hoặc che giấu | Từ chối hoặc che giấu | Từ chối hoặc che giấu | Từ chối hoặc che giấu | Từ chối hoặc che giấu |

**Đây là chính sách ví dụ dùng trong bài**, không phải quy tắc RBAC mặc định cho mọi ứng dụng. Trong hệ thống cụ thể, `editor` có thể sửa tài liệu được chia sẻ và `tenant_admin` có thể bị hạn chế một số hành động khác. Test phải lấy kỳ vọng từ **yêu cầu và chính sách đã được xác nhận**, không suy từ tên role.

Các điều kiện chung của bảng ví dụ:

- Vai trò phải thuộc **tenant đang được kiểm tra**, membership còn hoạt động và được xác minh ở server.
- Mọi quyền đều bị giới hạn bởi tenant của tài nguyên; không một vai trò tenant thông thường nào tự động có quyền xuyên tenant.
- Tài liệu bị khóa không được cập nhật hoặc xóa, kể cả bởi `tenant_admin`. Muốn mở khóa phải có hành động và quyền riêng.
- Tài liệu nhạy cảm có thể cần thêm ABAC hoặc quyền đối tượng; khi đó quyền trong bảng chỉ là **điều kiện cần**, chưa chắc là điều kiện đủ.
- Quyền xuất báo cáo yêu cầu một chính sách riêng, có thể gồm recent MFA, phạm vi dữ liệu và kiểm toán bắt buộc.

Bảng vai trò là điểm bắt đầu. Để kiểm thử quyền chính xác, cần mở rộng nó với **action, resource, tenant và context**.

## 2. Từ bảng role đến ma trận kiểm thử nhiều chiều

Một ca kiểm thử có thể mô tả bằng bộ:

```text
TestCase = {
  subject:  userId, role trong tenant, trạng thái membership, session,
  action:   document:read | document:update | document:delete | ...,
  resource: documentId, ownerId, tenantId, locked, classification,
  context:  activeTenantId, MFA, policyVersion, thời điểm,
  expected: decision, HTTP status, side effects, audit
}
```

Các chiều quan trọng cần đưa vào ma trận:

| Chiều | Giá trị kiểm thử tiêu biểu | Lỗ hổng có thể phát hiện |
| --- | --- | --- |
| Danh tính | Chưa đăng nhập, token hợp lệ, token hết hạn | Nhầm authentication với authorization |
| Role | `viewer`, `editor`, `tenant_admin`, không role | Cấp quyền quá rộng, thiếu default deny |
| Tenant của subject | Tenant A, tenant B; nhiều membership | Lẫn role giữa tenant |
| Tenant của resource | Cùng tenant, khác tenant | Cross-tenant access, BOLA/IDOR |
| Quan hệ với đối tượng | Owner, được chia sẻ, người khác | Thiếu object-level authorization |
| Action | Read, update, delete, export, assign-role | Chỉ kiểm tra một HTTP method/endpoint |
| Trạng thái resource | Unlocked, locked, archived, restricted | Bỏ qua điều kiện ABAC và deny override |
| Session/context | MFA mới/cũ, role đã thu hồi, policy đổi | Sử dụng grant/token đã lỗi thời |
| Kết quả | Allow, deny, not found, error | Sai HTTP status hoặc cho qua khi policy lỗi |
| Tác dụng phụ | DB, file export, event, cache | Response từ chối nhưng thao tác đã diễn ra |

Nếu lấy 4 vai trò × 5 action × 3 kiểu quan hệ tài nguyên × 2 trạng thái khóa × 2 phạm vi tenant × 2 trạng thái MFA, ta có **240 tổ hợp**, chưa kể phiên đăng nhập, trạng thái membership hoặc các loại tài nguyên. Không nhất thiết phải chạy toàn bộ tích Descartes trong mọi pipeline; hãy ưu tiên các ranh giới rủi ro cao, các cặp yếu tố dễ gây xung đột và những tổ hợp thuộc chính sách bắt buộc.

## 3. Xác định oracle: kết quả đúng lấy từ đâu?

**Test oracle** là nguồn xác định kỳ vọng. Với phân quyền, nếu test chỉ gọi chính hàm `canAccess()` để lấy `expected` rồi lại so sánh với `canAccess()`, hai bên có thể cùng mắc một lỗi và test vẫn xanh.

Một cách xây oracle:

1. Xác nhận bảng hành động và role với chủ sở hữu nghiệp vụ/an ninh, chính sách đang có hiệu lực và tài liệu yêu cầu được phê duyệt.
2. Diễn giải các điều kiện bắt buộc: ranh giới tenant, tài nguyên khóa, object grant, trạng thái session, step-up authentication.
3. Ghi từng case bằng **kỳ vọng độc lập**: `allow/deny`, cách ánh xạ lỗi, thay đổi dữ liệu được/không được phép và dấu vết audit.
4. Khi có thay đổi chính sách, xem lại kỳ vọng như một thay đổi nghiệp vụ; không tự sửa expected cho khớp output hiện tại của API.

Ví dụ, nếu `editor` được sửa tài liệu của mình nhưng không được sửa tài liệu của người khác, hai case bắt buộc có cùng role và action, chỉ khác `ownerId`. Nếu chỉ thử `editor + update` mà không phân biệt owner, lỗi object-level authorization có thể bị bỏ sót.

Ma trận cũng phải ghi rõ **chính sách tổng hợp** khi một chủ thể có nhiều role hoặc grant đối tượng. Hệ thống có thể hợp nhất role theo mô hình đã thiết kế, nhưng **Deny bắt buộc** theo tenant, khóa tài liệu hoặc chính sách dữ liệu nhạy cảm không được tự động bị bỏ qua chỉ vì chủ thể có thêm một role.

## 4. Thiết kế fixture bảo đảm test độc lập

Tạo dữ liệu nhất quán để mỗi case chỉ thay đổi những yếu tố đang kiểm tra:

| Fixture | Tenant | Chủ thể và quyền | Tài nguyên |
| --- | --- | --- | --- |
| `user-viewer-a` | A | `viewer`, membership active | `doc-a-1`, tài liệu A |
| `user-editor-a` | A | `editor`, membership active | `doc-a-2` do chính người này sở hữu |
| `user-admin-a` | A | `tenant_admin`, membership active | `doc-a-3` của người khác |
| `user-editor-b` | B | `editor`, membership active | Không có quyền trên tài liệu A |
| `user-multi` | A và B | `viewer` ở A, `editor` ở B | Tài liệu trong cả hai tenant |
| `user-suspended-a` | A | `editor` nhưng membership suspended | Tài liệu A không được sửa |
| `doc-a-locked` | A | Không phải chủ thể | `locked=true`, bất biến cập nhật/xóa |
| `doc-b-foreign` | B | Thuộc tenant B | ID hợp lệ nhưng ngoài tenant A |

Khi seed dữ liệu cần kiểm soát:

- **ID có tính xác định và phân biệt rõ**: dễ biết đang thử tài nguyên nào; tránh phụ thuộc thứ tự tạo record.
- **Dữ liệu nhạy cảm giả**: ví dụ `secret-marker-B` để kiểm tra rằng không có field, file hoặc response của tenant B rò ra tenant A.
- **Session/token độc lập**: mỗi case xác thực người dùng đúng role trong tenant mục tiêu; không tự gán trường `role` từ request body làm bằng chứng.
- **Trạng thái DB có thể khôi phục**: transaction rollback, database riêng cho test hoặc teardown có kiểm soát, không để một case ảnh hưởng case tiếp theo.
- **Thời gian và trạng thái**: dùng đồng hồ test cố định nếu policy phụ thuộc MFA, ngày hết hạn, khoảng thời gian phê duyệt hoặc cache TTL.

Nếu một user có role khác nhau ở hai tenant, không tạo một `roles=["viewer","editor"]` toàn cục trong fixture. Hãy seed membership và grant theo cặp `(userId, tenantId)`; đây chính là ranh giới test phải bảo vệ.

## 5. Ma trận quyết định mẫu cho hành động cập nhật

Trong chính sách ví dụ, API `PATCH /api/documents/:id` cập nhật tên tài liệu. Server phải xác thực session, xác định tenant từ membership, tải tài liệu trong phạm vi tenant, đánh giá role và owner, kiểm tra `locked` rồi mới thay đổi dữ liệu.

| Mã case | Vai trò | Tenant tài nguyên | Owner | Locked | Kỳ vọng |
| --- | --- | --- | --- | --- | --- |
| `RM-01` | Chưa xác thực | A | Bất kỳ | False | 401; không thay đổi |
| `RM-02` | `viewer` tại A | A | Cùng user | False | 403; không thay đổi |
| `RM-03` | `viewer` tại A | A | Người khác | False | 403; không thay đổi |
| `RM-04` | `editor` tại A | A | Cùng user | False | 200; cập nhật đúng một tài liệu |
| `RM-05` | `editor` tại A | A | Người khác | False | 403; không thay đổi |
| `RM-06` | `tenant_admin` tại A | A | Người khác | False | 200; cập nhật đúng một tài liệu |
| `RM-07` | `tenant_admin` tại A | A | Người khác | True | 403; không thay đổi |
| `RM-08` | `editor` tại A | A | Cùng user | True | 403; không thay đổi |
| `RM-09` | `editor` tại A | B | Cùng user | False | 404; không tiết lộ tài nguyên |
| `RM-10` | `tenant_admin` tại A | B | Người khác | False | 404; không tiết lộ tài nguyên |
| `RM-11` | `editor` tại B, `viewer` tại A | A | Cùng user | False | 403; không dùng role B |
| `RM-12` | Membership A bị khóa | A | Cùng user | False | Từ chối; không thay đổi |

Trong ví dụ này, hệ thống chọn **404 cho tài nguyên không thuộc phạm vi tenant** để hạn chế dò ID; với tài nguyên cùng tenant nhưng thiếu role, hệ thống trả 403. Đây là một thiết kế cụ thể, cần thống nhất ở các endpoint. Phân biệt 401 cho yêu cầu chưa xác thực; 403/404 là kết quả kiểm quyền hoặc che giấu tài nguyên.

Mỗi case có hai tập kiểm tra: **response contract** và **state invariant**. Không được coi case thành công chỉ vì HTTP trả đúng `403`, nếu tên tài liệu đã bị đổi hoặc một sự kiện xuất dữ liệu đã phát sinh trước đó.

## 6. Ví dụ kiểm thử HTTP bằng TypeScript và Vitest

Đoạn dưới minh họa cách chuyển ma trận `PATCH` thành **parameterized integration tests** dùng Vitest và Supertest. `createAuthorizationFixture` là hàm của bộ test dự án, được nối với ứng dụng/API và kho dữ liệu thử thật; đây là giao diện minh họa, không phải helper có sẵn trong Vitest.

```ts
import { describe, expect, test } from "vitest";
import request from "supertest";
import type { Express } from "express";

type Role = "viewer" | "editor" | "tenant_admin";
type Tenant = "A" | "B";

type RoleMatrixCase = {
  name: string;
  role: Role;
  actorTenant: Tenant;
  resourceTenant: Tenant;
  actorIsOwner: boolean;
  locked: boolean;
  expectedStatus: 200 | 403 | 404;
};

const cases: RoleMatrixCase[] = [
  {
    name: "viewer A không được sửa tài liệu chính mình",
    role: "viewer", actorTenant: "A", resourceTenant: "A",
    actorIsOwner: true, locked: false, expectedStatus: 403
  },
  {
    name: "editor A được sửa tài liệu chính mình khi chưa khóa",
    role: "editor", actorTenant: "A", resourceTenant: "A",
    actorIsOwner: true, locked: false, expectedStatus: 200
  },
  {
    name: "editor A không được sửa tài liệu người khác",
    role: "editor", actorTenant: "A", resourceTenant: "A",
    actorIsOwner: false, locked: false, expectedStatus: 403
  },
  {
    name: "admin A được sửa tài liệu trong tenant A",
    role: "tenant_admin", actorTenant: "A", resourceTenant: "A",
    actorIsOwner: false, locked: false, expectedStatus: 200
  },
  {
    name: "admin A không được sửa tài liệu đã khóa",
    role: "tenant_admin", actorTenant: "A", resourceTenant: "A",
    actorIsOwner: false, locked: true, expectedStatus: 403
  },
  {
    name: "editor A không được sửa tài liệu B dù là owner",
    role: "editor", actorTenant: "A", resourceTenant: "B",
    actorIsOwner: true, locked: false, expectedStatus: 404
  },
  {
    name: "admin A không được sửa tài liệu B",
    role: "tenant_admin", actorTenant: "A", resourceTenant: "B",
    actorIsOwner: false, locked: false, expectedStatus: 404
  }
];

// Helper dự án cần tạo membership, owner, tài liệu và token hợp lệ
// đúng các thông số đầu vào; hàm readRawDocument phải đọc DB trực tiếp.
declare function createAuthorizationFixture(input: RoleMatrixCase): Promise<{
  app: Express;
  token: string;
  documentId: string;
  readRawDocument(): Promise<{ id: string; title: string; tenantId: string }>;
  cleanup(): Promise<void>;
}>;

describe("Role matrix: PATCH document", () => {
  test.each(cases)("$name", async (testCase) => {
    const fixture = await createAuthorizationFixture(testCase);

    try {
      const before = await fixture.readRawDocument();

      const response = await request(fixture.app)
        .patch("/api/documents/" + fixture.documentId)
        .set("Authorization", "Bearer " + fixture.token)
        .send({ title: "Tên tài liệu mới" });

      expect(response.status).toBe(testCase.expectedStatus);

      const after = await fixture.readRawDocument();

      if (testCase.expectedStatus === 200) {
        expect(after.title).toBe("Tên tài liệu mới");
        expect(after.id).toBe(before.id);
        expect(after.tenantId).toBe(before.tenantId);
      } else {
        expect(after).toEqual(before); // DB không bị thay đổi
        expect(JSON.stringify(response.body))
          .not.toContain("secret-marker-B");
      }
    } finally {
      await fixture.cleanup();
    }
  });
});
```

**Cách triển khai helper cho đáng tin cậy:**

1. Seed một user, role/membership đúng tenant, một tài liệu có chủ sở hữu được thiết lập theo `actorIsOwner` và trạng thái `locked` theo case. Token được cấp qua cơ chế test danh tính; không giả làm admin bằng trường do client gửi.
2. Chạy **API và tầng truy vấn thực** với database test biệt lập. Nếu chỉ stub `authorize()` trả expected thì test không phát hiện route quên gọi check quyền.
3. `readRawDocument` đọc DB nội bộ dành cho test để kiểm tra hậu điều kiện, không đi qua endpoint có thể từ chối đọc. Vẫn phải bảo vệ dữ liệu thử và dọn fixture.
4. Các case từ chối phải kiểm tra không có side effect ngoài DB khi hành động liên quan tới file, queue, email, cache hoặc webhook.
5. Nếu API trả `204 No Content` hoặc dùng định dạng body khác, điều chỉnh expected theo hợp đồng thật. **Không sửa kỳ vọng cho khớp lỗi hiện có nếu trái chính sách.**

Để kiểm tra hành vi quan trọng ở cấp chính sách, có thể bổ sung unit test cho PDP với cùng tập tình huống. Tuy nhiên test qua HTTP và database mới xác minh việc thực thi trên đường đi end-to-end.

## 7. Kiểm tra cùng một quyền qua mọi đường truy cập

Một hành động nghiệp vụ có thể được gọi từ nhiều đường:

| Đường thực thi | Ví dụ | Điều phải kiểm tra |
| --- | --- | --- |
| REST API chi tiết | `PATCH /api/documents/:id` | Update đúng role, tenant và owner |
| REST API hàng loạt | `POST /api/documents/bulk-update` | Kiểm tra **từng tài nguyên**, không kiểm tra một ID đại diện |
| GraphQL mutation | `updateDocument(id, ...)` | Resolver/service gọi PEP phù hợp |
| API tìm kiếm | `GET /api/documents/search` | Kết quả chỉ chứa tài nguyên được xem |
| Endpoint export | `POST /api/reports/export` | Kiểm quyền đối với toàn bộ phạm vi dữ liệu và file kết quả |
| Background job | Worker xử lý cập nhật/di chuyển | Có ngữ cảnh ủy quyền hợp lệ ở thời điểm thực thi |
| Internal service | Service khác gọi document service | Không coi network nội bộ là bằng chứng quyền |
| WebSocket / event handler | `document:rename` qua kênh realtime | Tái kiểm tra quyền khi nhận thao tác |

Ví dụ quan trọng: `viewer` bị 403 ở API `PATCH`, nhưng một endpoint `bulk-update` lại gọi repository trực tiếp. Ma trận theo role vẫn có thể trông xanh nếu chỉ áp dụng cho endpoint đơn. Vì vậy, mỗi **action nghiệp vụ** nên có danh sách tất cả entry point và ít nhất một negative test theo role, tenant và resource ở mỗi đường có khả năng thay đổi dữ liệu.

Không dùng trạng thái ẩn/hiện nút trên giao diện làm bằng chứng. Frontend có thể giấu nút “Xóa” cho `viewer`, nhưng attacker vẫn có thể gửi HTTP request thủ công. Kiểm thử phải đi qua server.

## 8. Kiểm thử đa tenant, BOLA và IDOR

**BOLA** (*Broken Object Level Authorization*) xảy ra khi hệ thống nhận ID hợp lệ nhưng không kiểm tra chủ thể có quyền trên chính đối tượng đó. **IDOR** thường mô tả cách truy cập trái phép thông qua định danh đối tượng trực tiếp.

Trong hệ thống nhiều tenant, thiết kế case theo hai trục độc lập:

- **Membership và role:** user có `editor` tại A và `viewer` tại B, hoặc không thuộc B.
- **Resource tenant:** đối tượng thực sự thuộc A hay B, bất kể ID/path/header do client gửi.

Kịch bản kiểm thử có giá trị:

1. Đăng nhập `user-editor-a`, lấy token hợp lệ.
2. Gọi `GET /api/documents/doc-a-1`, xác nhận được xem nếu chính sách cho phép.
3. Thay duy nhất resource ID thành `doc-b-1` thuộc tenant B, giữ nguyên token.
4. Xác nhận API trả theo chính sách che giấu (ví dụ `404`), body không chứa metadata B và không có cache/file/event rò ra.
5. Lặp lại với `PATCH`, `DELETE`, export, bulk, search và pagination.

Đặc biệt phải thử **user thuộc cả A và B nhưng role khác nhau**: request hoạt động trong tenant A không được sử dụng role `editor` của B. `activeTenantId` phải được xác minh từ membership và gắn riêng cho request, tránh lẫn giữa hai request đồng thời của cùng một phiên.

Nếu hệ thống có quyền xuyên tenant dành cho nhân viên hỗ trợ, hãy xây case riêng với bằng chứng ủy quyền, phạm vi, thời hạn, mục đích và audit; không đưa quyền đó vào mặc định của `tenant_admin`.

## 9. Ma trận từ chối bổ sung: ABAC, object grant và deny override

Role đơn thuần không quyết định mọi tình huống. Ma trận cần có những thay đổi thuộc tính **khi role và action không đổi**:

| Case | Role/action | Điều kiện bổ sung | Kết quả kỳ vọng |
| --- | --- | --- | --- |
| Owner | `editor / update` | Owner, cùng tenant, unlocked | Allow |
| Không owner | `editor / update` | Không có grant cụ thể | Deny |
| Được chia sẻ | `editor / update` | Có object grant hợp lệ nếu policy hỗ trợ | Theo quyền grant được phê duyệt |
| Resource bị khóa | `tenant_admin / delete` | `locked=true` | Deny nếu lock là lệnh cấm bắt buộc |
| Tài liệu classified | `viewer / read` | `classification=restricted` | Deny hoặc yêu cầu điều kiện mạnh hơn theo policy |
| Xuất dữ liệu | `tenant_admin / export` | MFA gần đây và đúng phạm vi | Allow |
| Xuất dữ liệu | `tenant_admin / export` | MFA quá cũ | Từ chối/step-up, không xuất |
| Membership bị đình chỉ | `editor / update` | `membership.status=suspended` | Deny |
| Thuộc tính bắt buộc không có | `editor / update` | Không tải được `locked` | Fail closed; không thực thi |

Nếu có explicit deny và role allow cùng khớp, test cần theo đúng **combining algorithm** đã được công bố. Ví dụ policy `deny-overrides`: `tenant_admin` cũng bị từ chối khi tài liệu khóa. Một bài test chỉ xét “admin luôn được phép” sẽ bỏ qua lệnh cấm nghiệp vụ quan trọng.

Khi policy engine trả `NotApplicable` hoặc `Indeterminate`, PEP không được diễn giải thành allow. Cần phân biệt lỗi không có quyền với lỗi phụ thuộc: cả hai chặn hành động nhưng có thể tạo HTTP/audit khác nhau.

## 10. Những thay đổi quyền trong thời gian phiên còn hiệu lực

Để phát hiện **stale authorization**, thêm các ca theo thứ tự thời gian:

```mermaid
sequenceDiagram
    participant Tester
    participant API
    participant Authz as Membership / PDP
    participant DB
    Tester->>API: Đăng nhập editor A
    API-->>Tester: Session hoặc token hợp lệ
    Tester->>API: PATCH doc-a-own
    API->>Authz: role editor còn hiệu lực?
    Authz-->>API: Allow
    API->>DB: Update
    API-->>Tester: 200
    Note over Tester,Authz: Quản trị viên thu hồi role editor
    Tester->>API: PATCH doc-a-own cùng token còn hạn
    API->>Authz: kiểm tra grant hiện hành
    Authz-->>API: Deny
    API-->>Tester: 403
```

Kiểm tra cụ thể:

- Thu hồi role trong membership nhưng token chưa hết hạn: thao tác phải bị chặn trong **mục tiêu thời gian thu hồi** đã định nghĩa.
- Đổi role của user ở tenant B: không được tự thay đổi quyền trong tenant A trừ khi chính sách quy định.
- Xóa session/khóa tài khoản: request mới không được xác thực thành công chỉ vì JWT vẫn còn `exp` hợp lệ nếu hệ thống yêu cầu thu hồi tức thì.
- Cache PDP chứa allow cũ: kiểm tra TTL, version/grant epoch hoặc cơ chế invalidation để tránh dùng quyền đã bị thu hồi vượt giới hạn cho phép.
- Hai request chạy đồng thời trong các tenant khác nhau: không được chia sẻ authorization context có thể thay đổi giữa request.
- Đổi `ownerId`, `locked` hoặc `classification` giữa check và commit: update phải dùng transaction/conditional write hoặc tái đánh giá ở ranh giới nhất quán.

Bài kiểm thử cần đo thời điểm thu hồi và quan sát khi nào quyết định thực tế chuyển sang deny; không mặc định mọi hệ thống có khả năng thu hồi tức thì nếu đặc tả không yêu cầu.

## 11. Ma trận kiểm thử theo HTTP, response và tác dụng phụ

**Decision** của policy engine, **HTTP response** và **trạng thái hệ thống** là ba thứ cần kiểm tra riêng.

| Tình huống | Decision/kết quả | Response tiêu biểu | Hậu điều kiện bắt buộc |
| --- | --- | --- | --- |
| Không có danh tính hợp lệ | Authentication thất bại | 401 | Không thực thi hành động |
| Role không đủ trong cùng tenant | Deny | 403 | Không sửa/xóa/tạo file |
| ID ngoài tenant | Deny hoặc bị lọc trước PDP | 404 theo chính sách | Không trả metadata tài nguyên khác tenant |
| Không có rule áp dụng | NotApplicable → default deny | 403/404 | Không thực thi |
| Không tải được policy hoặc nguồn role | Indeterminate / lỗi hệ thống | 500/503 đã chuẩn hóa | Không thực thi; có log lỗi |
| Allow và cập nhật thành công | Permit + commit thành công | 200/204 | Chỉ thay đổi tài nguyên được phép |
| Allow nhưng DB rollback | Permit + nghiệp vụ thất bại | 409/5xx tùy lỗi | Không báo thành công; dữ liệu nhất quán |
| Export được xếp lịch | Permit cho yêu cầu tạo job | 202 | Chưa coi file đã xuất xong |
| Export worker thất bại | Nghiệp vụ thất bại | Trạng thái job failed | Không sinh file “completed” giả |

Khi test từ chối, có thể chụp **before/after snapshot** của bảng tài liệu, quyền, đối tượng liên quan và event queue. Với thao tác có nhiều bước, cần assert không tạo bản ghi ngoài ý muốn, không gửi email hoặc webhook, và không sinh file export có thể tải xuống.

Một endpoint có thể trả 403 sau khi đã cập nhật DB nếu kiểm quyền đặt sai thứ tự. Đây vẫn là lỗi bảo mật dù response trông có vẻ hợp lệ.

## 12. Quản lý độ phủ và tránh bùng nổ số ca

Không phải mọi tổ hợp đều có giá trị ngang nhau. Sắp xếp test theo tầng:

1. **Smoke matrix** trong mỗi pull request: một allow và một deny cho mỗi action quan trọng, cộng kiểm tra khác tenant và unauthenticated.
2. **Boundary matrix**: owner/không owner, unlocked/locked, membership active/suspended, step-up có/không, role ở tenant khác.
3. **Negative cross-entry-point suite**: API chi tiết, bulk, export, search, GraphQL và worker (nếu tồn tại).
4. **Policy change suite**: so sánh quyết định `before/after` của revision chính sách, review những chuyển đổi `deny → allow`.
5. **Property-based / pairwise testing**: tạo tổ hợp tự động cho các thuộc tính có nguy cơ tương tác, đồng thời giữ những bất biến bảo mật bắt buộc.

Các **bất biến** nên được kiểm tra rộng hơn cả từng ô role:

- Mọi actor không có quyền xuyên tenant đều không đọc/ghi được tài nguyên tenant khác.
- Nếu chính sách cấm cập nhật resource đã khóa, không có role thường nào vượt được lệnh cấm.
- Không có `Permit` hợp lệ thì không có tác dụng phụ bảo vệ.
- Thêm một permission chỉ mở rộng đúng những action/resource mà policy dự kiến; không tự tạo quyền xuất dữ liệu nhạy cảm.
- User mất membership không thể tiếp tục dùng role cũ ngoài mục tiêu thu hồi.
- Không có đường đi server nào dựa hoàn toàn vào claim role/tenant tự gửi từ client.

Lưu ý: không nên đặt bất biến “admin luôn là superset của mọi role” nếu hệ thống có explicit deny, separation-of-duties hoặc điều kiện ngữ cảnh. Bất biến phải phù hợp chính sách thực, không áp đặt thứ bậc role tưởng tượng.

## 13. Kiểm thử audit và khả năng truy nguyên

Với case deny, bên cạnh response và DB state, kiểm tra sự kiện audit có cấu trúc khi thiết kế yêu cầu:

```json
{
  "eventType": "authorization.decision",
  "requestId": "req-rm-05",
  "subjectId": "user-editor-a",
  "tenantId": "tenant-A",
  "action": "document:update",
  "resourceType": "document",
  "resourceId": "doc-a-other",
  "decision": "deny",
  "reasonCode": "NOT_OWNER",
  "policyRevision": 12
}
```

Audit cần thể hiện **decision, action, resource, actor, tenant và phiên bản chính sách** khi có liên quan. Không đưa access token, cookie, secret, dữ liệu nhạy cảm hoặc biểu thức chính sách nội bộ vào response public. Nếu log nội bộ buộc lưu định danh nhạy cảm, phải có cơ chế phân quyền, retention và truy cập theo tenant phù hợp.

Đừng nhầm `authorization.decision=allow` với `action.completed`. Quyết định cho phép có thể được đưa ra trước khi transaction thất bại; audit nghiệp vụ phải ghi đúng kết quả sau commit. Ma trận kiểm thử có thể assert sự kiện deny và không có sự kiện completed khi một thao tác bị chặn.

## 14. Sai lầm thường gặp khi viết role matrix test

| Sai lầm | Hệ quả | Cách cải thiện |
| --- | --- | --- |
| Chỉ thử admin thành công | Không phát hiện viewer/editor vượt quyền | Có deny case cho từng role/action |
| Chỉ so HTTP status | Có thể đã sửa dữ liệu trước khi trả lỗi | Kiểm tra DB/file/queue before-after |
| Lấy expected từ chính hàm đang test | Bug trong policy trở thành “kỳ vọng” | Dùng bảng quyền đã duyệt làm oracle độc lập |
| Chỉ mock middleware luôn allow/deny | Không phát hiện endpoint quên gọi policy | Thêm kiểm thử integration với API/DB thật |
| Gộp role của nhiều tenant | Quyền B bị áp dụng nhầm cho A | Seed role theo membership từng tenant |
| Không thử ID tài nguyên khác tenant | Bỏ sót BOLA/IDOR | Test hoán đổi object ID cho mọi endpoint |
| Gắn role trong request body khi test | Không kiểm đúng trust boundary | Token/session thật của fixture, role lấy từ server |
| Không thử resource state | Lock/classification bị bỏ qua | Thêm ABAC và explicit deny case |
| Sửa expected để test xanh | Che giấu regression bảo mật | Review thay đổi chính sách trước khi cập nhật matrix |
| Chỉ test endpoint chi tiết | Bulk/worker/export có thể không kiểm quyền | Liệt kê tất cả đường thực thi action |
| Dùng token mới sau khi thu hồi | Không đo stale authorization | Dùng lại token còn hạn và đo hành vi sau revoke |
| Một fixture dùng chung bị chỉnh bởi test trước | Test phụ thuộc thứ tự | Transaction riêng, seed/reset có kiểm soát |

## 15. Bài tập thực hành: ma trận quyền quản lý dự án

Một nền tảng cho phép các vai trò `guest`, `member`, `project_manager` và `tenant_admin`. Tài nguyên `project` thuộc một tenant, có thuộc tính `ownerId`, `archived` và `visibility`. Chính sách nghiệp vụ:

- `guest` chỉ được đọc dự án public trong tenant mà họ có quyền truy cập.
- `member` được đọc dự án trong phạm vi nhìn thấy và sửa dự án do mình sở hữu khi dự án chưa archived.
- `project_manager` được sửa dự án đang hoạt động của nhóm trong cùng tenant.
- `tenant_admin` được quản lý dự án trong tenant, nhưng không được chỉnh sửa dự án đã archived.
- Không ai được truy cập dự án tenant khác khi không có ủy quyền xuyên tenant hợp lệ.
- Hành động `project:export` yêu cầu quyền riêng và xác thực mạnh gần đây.

Hãy thiết kế bảng role × action (`read`, `update`, `archive`, `export`), bổ sung các trục tenant, owner, archived, visibility và recent MFA. Chọn ít nhất **12 case**, trong đó có 401, 403, 404, allow, explicit deny, một tình huống membership bị thu hồi và một tình huống truy cập chéo tenant. Với mỗi case, ghi expected decision, HTTP status và trạng thái dữ liệu/file/event sau request.

Hãy thử thêm một đường `POST /api/projects/bulk-update`. Nếu API chi tiết đã chặn `member` sửa dự án người khác, test nào chứng minh endpoint hàng loạt không bỏ qua kiểm quyền cho từng dự án?

**Gợi ý:** Ưu tiên hai cặp case chỉ khác một thuộc tính: cùng `member + project:update` nhưng owner khác nhau; cùng `tenant_admin + project:update` nhưng `archived` khác nhau. Với bulk, trộn một dự án được phép và một dự án bị từ chối; xác minh policy xử lý toàn bộ hoặc từng phần theo hợp đồng và không có thay đổi trái phép.

## 16. Checklist áp dụng

Trước khi đánh dấu một hệ thống đã được kiểm thử phân quyền theo role:

- Có bảng role/action được phê duyệt, ghi rõ điều kiện resource, tenant và context; kỳ vọng không sao chép từ kết quả runtime.
- Có ca **allow và deny** cho từng action rủi ro cao, kể cả các role ít quyền và trường hợp chưa xác thực.
- Có ít nhất một negative test **BOLA/IDOR, chéo tenant, owner khác và resource bị khóa** với hậu điều kiện dữ liệu.
- Có kiểm thử khác biệt giữa role của cùng user tại hai tenant và giữa membership active/suspended.
- Có kiểm thử mỗi entry point có thể thực hiện action, gồm bulk/export/worker nếu tồn tại.
- Có kiểm thử điều kiện ABAC, session/token hết hạn hoặc bị thu hồi và policy engine lỗi dẫn đến fail closed.
- Có assertion đúng HTTP contract, audit cần thiết và **không có side effect trái phép**, thay vì chỉ kiểm tra một Boolean.
- Có quy trình cập nhật ma trận khi thay đổi chính sách, kiểm tra độ phủ và regression trước khi phát hành.

**Role matrix test** giúp chuyển chính sách RBAC thành bằng chứng kiểm thử có thể lặp lại. Kết hợp quyền theo đối tượng, tenant, điều kiện ABAC và kiểm tra tác dụng phụ ở server, ma trận này phát hiện những đường truy cập trái phép mà phép thử “admin được phép, viewer bị chặn” đơn giản thường bỏ sót.
