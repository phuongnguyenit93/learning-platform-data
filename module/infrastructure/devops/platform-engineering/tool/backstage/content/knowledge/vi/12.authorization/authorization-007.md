# Áp dụng quyền cho đọc Catalog, sửa dữ liệu và đăng ký entity

## 1. Mục tiêu bài học

Trong module **DEVOPS_BACKSTAGE**, Backstage kết hợp **Software Catalog**, metadata sở hữu, **Software Templates** và **TechDocs** thành trải nghiệm tự phục vụ cho lập trình viên. Catalog chứa thông tin về Component, API, Resource, System, Domain, User và Group. Một số người chỉ cần tra cứu; service owner có thể cần cập nhật metadata; nhóm Platform có thể đăng ký nguồn entity; còn Scaffolder có thể tạo repository và đăng ký Component mới.

Nếu mọi người dùng đều có cùng quyền, portal khó đáp ứng nguyên tắc least privilege. Nếu chỉ ẩn nút trên giao diện, người dùng vẫn có thể gọi trực tiếp backend API. Vì vậy cần thiết kế quyền ở đúng lớp:

- **Authentication:** xác minh người gọi là ai.
- **Permission policy:** quyết định người gọi có được phép thực hiện hành động nào.
- **Plugin/backend enforcement:** thực thi quyết định trước khi đọc hoặc thay đổi tài nguyên.
- **Nguồn dữ liệu:** giới hạn quyền ở Git/SCM nếu metadata được quản lý bằng repository.

Sau bài này, người học có thể phân biệt quyền đọc entity, quyền thay đổi dữ liệu nguồn, quyền đăng ký location/entity và quyền chạy Software Template; thiết kế policy theo User/Group/ownership; và kiểm thử cả trường hợp được phép lẫn bị từ chối.

## 2. Authentication khác Authorization

**Authentication (xác thực)** trả lời “request đến từ ai?”. Backstage thường xác thực user hoặc service thông qua auth provider và backend auth framework.

**Authorization (phân quyền)** trả lời “principal này được phép làm gì với tài nguyên nào?”. Permission Framework của Backstage biểu diễn hành động bằng permission, sau đó chuyển yêu cầu tới policy để nhận quyết định.

Ví dụ:

1. Alice đăng nhập thành công và được ánh xạ tới `user:default/alice`.
2. Catalog nhận request đọc `component:commerce/orders-api`.
3. Permission policy kiểm tra Alice có ownership claim phù hợp với entity hay không.
4. Catalog backend thực thi quyết định và chỉ trả entity nếu quyền đọc được chấp nhận.

Đăng nhập thành công không có nghĩa Alice được phép đọc mọi entity hoặc đăng ký mọi repository. Tương tự, User là thành viên của Group không tự động cấp mọi quyền cho Group đó; policy phải quy định rõ cách sử dụng membership/ownership.

## 3. Permission Framework gồm những thành phần nào?

| Thành phần | Vai trò | Ví dụ |
| --- | --- | --- |
| **Permission** | Đại diện một hành động cần kiểm soát | `catalog.entity.read`, `catalog.location.create` |
| **Principal** | User hoặc service thực hiện request | `user:default/alice`, service backend |
| **Permission policy** | Đưa ra quyết định dựa trên permission và principal | Chỉ owner được unregister entity |
| **Resource** | Đối tượng mà permission tác động tới | Catalog entity, Scaffolder task |
| **Rule** | Điều kiện kiểm tra trên một resource | Entity có owner thuộc một trong các claims |
| **Condition** | Rule đã được gắn tham số cụ thể | `isEntityOwner({ claims })` |
| **Decision** | Kết quả policy trả về | `ALLOW`, `DENY`, `CONDITIONAL` |
| **Enforcement** | Plugin/backend áp dụng quyết định | Catalog lọc entity trước khi trả kết quả |

Backstage tách **quyết định** và **thực thi**. Policy trung tâm đưa ra kết quả; plugin sở hữu resource chịu trách nhiệm thực thi điều kiện trên dữ liệu của nó. Nhờ vậy policy không cần tự tải toàn bộ entity của Catalog hoặc biết chi tiết database của plugin.

~~~mermaid
flowchart TD
  Request["HTTP/API request"]
  Auth["Authentication<br/>xác định User/Service"]
  Permission["Permission request<br/>hành động + resource"]
  Policy["Central permission policy"]
  Decision{"ALLOW / DENY / CONDITIONAL"}
  Enforce["Plugin backend enforcement"]
  Result["Trả dữ liệu hoặc thực hiện hành động"]
  Reject["Từ chối request"]
  Request --> Auth --> Permission --> Policy --> Decision
  Decision -->|ALLOW| Enforce
  Decision -->|CONDITIONAL| Enforce
  Enforce --> Result
  Decision -->|DENY| Reject
~~~

### Basic permission và resource permission

- **Basic permission** kiểm soát hành động không gắn với một resource cụ thể đã tồn tại, ví dụ tạo location mới. Policy thường trả quyết định dứt khoát `ALLOW` hoặc `DENY`.
- **Resource permission** áp dụng cho một resource cụ thể, ví dụ đọc một Catalog entity. Policy có thể trả conditional decision để plugin đánh giá rule trên từng resource.

Conditional decision đặc biệt hữu ích cho truy vấn danh sách lớn. Catalog có thể chuyển điều kiện thành truy vấn/filter thay vì policy phải tải mọi entity vào bộ nhớ rồi lọc thủ công.

## 4. Các quyền liên quan tới Software Catalog

Catalog công bố các permission cho những thao tác khác nhau. Tên permission và trạng thái API có thể thay đổi theo phiên bản/plugin; một số export hiện nằm trong đường dẫn `alpha`. Hãy kiểm tra dependency của Backstage đang dùng trước khi import.

| Permission | Ý nghĩa tổng quát | Loại kiểm soát |
| --- | --- | --- |
| `catalog.entity.read` | Đọc entity Catalog | Resource permission |
| `catalog.entity.create` | Tạo entity trực tiếp qua API được hỗ trợ | Basic permission |
| `catalog.entity.delete` | Xóa/unregister entity theo API tương ứng | Resource permission |
| `catalog.entity.refresh` | Yêu cầu refresh entity | Resource permission |
| `catalog.entity.validate` | Kiểm tra/validate entity | Theo permission definition của phiên bản |
| `catalog.location.create` | Đăng ký location mới | Basic permission |
| `catalog.location.read` | Đọc danh sách/location | Theo permission definition |
| `catalog.location.delete` | Gỡ location | Theo permission definition |
| `catalog.location.analyze` | Phân tích location trước khi đăng ký | Basic permission |
| `catalog.ingestion.read` | Đọc thông tin ingestion | Theo permission definition |
| `catalog.ingestion.manage` | Quản lý ingestion | Theo permission definition |

Không gộp các thao tác trên thành một quyền “Catalog admin”. Ví dụ, người dùng cần xem Catalog không nhất thiết được đăng ký location; người có quyền refresh entity không nhất thiết được xóa entity.

### Quyền đăng ký entity thường đi qua location

Luồng import thông thường đăng ký một **location** trỏ tới descriptor. Vì vậy, quyền `catalog.location.create` và `catalog.location.analyze` thường quan trọng khi triển khai chức năng đăng ký entity. Một số API/action có thể sử dụng `catalog.entity.create` hoặc permission khác; hãy xác định endpoint/action thật sự được gọi.

Đăng ký location có thể khiến Catalog đọc và ingest nhiều entity từ nguồn đó. Vì thế cần kiểm tra host, repository, branch, path và các kind được phép trước khi chấp nhận.

## 5. Quyền đọc Catalog theo ownership

Một chính sách phổ biến là:

- Người dùng nội bộ được đọc entity công khai trong Catalog.
- Entity nhạy cảm chỉ hiển thị cho owner hoặc nhóm được chỉ định.
- Service principal chỉ đọc qua các luồng backend đã được cấp quyền.

Có thể dùng ownership claims do `userInfo` cung cấp và rule `catalogConditions.isEntityOwner` để lọc entity theo owner.

Ví dụ policy dưới đây minh họa **chế độ chỉ owner được đọc Catalog entity**. Đây là một chính sách hạn chế để giải thích conditional decision; hệ thống thật có thể bổ sung nhánh cho nhóm Platform, Security hoặc entity public.

~~~ts
import { UserInfoService } from '@backstage/backend-plugin-api';
import {
  AuthorizeResult,
  isPermission,
  PolicyDecision,
} from '@backstage/plugin-permission-common';
import {
  PermissionPolicy,
  PolicyQuery,
  PolicyQueryUser,
} from '@backstage/plugin-permission-node';
import {
  catalogConditions,
  createCatalogConditionalDecision,
} from '@backstage/plugin-catalog-backend/alpha';
import {
  catalogEntityReadPermission,
  catalogLocationCreatePermission,
  catalogEntityDeletePermission,
} from '@backstage/plugin-catalog-common/alpha';

export class CatalogPermissionPolicy implements PermissionPolicy {
  constructor(private readonly userInfo: UserInfoService) {}

  async handle(
    request: PolicyQuery,
    user?: PolicyQueryUser,
  ): Promise<PolicyDecision> {
    if (isPermission(request.permission, catalogEntityReadPermission)) {
      const claims = user
        ? (await this.userInfo.getUserInfo(user.credentials))
            .ownershipEntityRefs
        : [];

      return createCatalogConditionalDecision(
        request.permission,
        catalogConditions.isEntityOwner({ claims }),
      );
    }

    if (isPermission(request.permission, catalogLocationCreatePermission)) {
      // Ví dụ: chỉ user đã xác thực mới được yêu cầu đăng ký location.
      return {
        result: user ? AuthorizeResult.ALLOW : AuthorizeResult.DENY,
      };
    }

    if (isPermission(request.permission, catalogEntityDeletePermission)) {
      // Không cho phép xóa entity trong chính sách mẫu.
      return { result: AuthorizeResult.DENY };
    }

    // Mẫu deny-by-default: cần bổ sung các permission hợp lệ khác
    // trước khi đưa policy vào một ứng dụng có nhiều plugin.
    return { result: AuthorizeResult.DENY };
  }
}
~~~

**Điểm cần hiểu:**

- `userInfo.getUserInfo(user.credentials)` lấy ownership refs từ danh tính đã xác thực.
- `catalogConditions.isEntityOwner` tạo điều kiện kiểm tra owner trên từng entity.
- `createCatalogConditionalDecision` chuyển điều kiện cho Catalog backend thực thi.
- Permission `catalog.location.create` là hành động tạo resource mới, nên ví dụ trả quyết định dứt khoát.
- Policy mẫu từ chối các permission khác; trước khi dùng thật phải bổ sung nhánh cho Scaffolder, TechDocs và plugin cần thiết để tránh vô tình khóa các chức năng hợp lệ.

Không dùng `ownershipEntityRefs` do frontend gửi lên. Backend phải lấy claims từ credentials đã được xác thực.

## 6. Quyền sửa dữ liệu Catalog: xác định nguồn sự thật trước

Catalog thường là **bản chiếu có cấu trúc** của descriptor được quản lý trong Git hoặc nguồn dữ liệu khác. Với cách triển khai phổ biến, nhóm phát triển sửa `catalog-info.yaml` trong repository rồi gửi pull request; Catalog đọc lại nguồn và cập nhật entity.

Điều này có nghĩa:

- Quyền sửa metadata trong repository được kiểm soát bởi SCM (GitHub/GitLab/Bitbucket), branch protection và quy trình review.
- Permission của Catalog kiểm soát các thao tác Catalog như đọc, refresh, validate, đăng ký location hoặc unregister.
- Quyền refresh không phải quyền sửa nội dung descriptor.
- Quyền unregister không đồng nghĩa quyền xóa repository hoặc file nguồn.

| Nhu cầu | Nơi kiểm soát chính | Ghi chú |
| --- | --- | --- |
| Xem entity | `catalog.entity.read` | Có thể dùng conditional policy theo owner/visibility |
| Sửa `catalog-info.yaml` | SCM repository/branch permissions | Thường thực hiện qua pull request |
| Refresh entity | `catalog.entity.refresh` | Yêu cầu Catalog đọc lại nguồn |
| Validate descriptor/location | Permission validate/analyze tương ứng | Không tự cấp quyền ghi repository |
| Unregister entity/location | `catalog.entity.delete` hoặc `catalog.location.delete` tùy luồng | Đánh giá ảnh hưởng tới các entity do nguồn quản lý |
| Đăng ký descriptor mới | `catalog.location.create` hoặc API/action tương ứng | Kiểm tra location và kind được phép |

Nếu ứng dụng có custom plugin cho phép sửa entity trực tiếp, plugin đó phải định nghĩa permission riêng hoặc dùng permission phù hợp và thực thi ở backend. Không giả định Catalog permission tự động bảo vệ API ghi của plugin khác.

### Read-only Catalog mode

Nếu Catalog được thiết kế như bản mirror của nguồn bên ngoài và chỉ provider/location được quản lý mới có quyền đưa dữ liệu vào, có thể cân nhắc:

~~~yaml
catalog:
  readonly: true
~~~

Chế độ này vô hiệu hóa đăng ký và xóa location qua Catalog API. Nó phù hợp với một số mô hình Catalog chỉ đọc từ nguồn authoritative. Tuy nhiên, nó cũng có thể làm hỏng các plugin dựa vào Catalog API để tạo/cập nhật/xóa entity; cần đánh giá trước khi bật. Đây không phải thay thế cho permission policy ở các API khác.

## 7. Quyền đăng ký location và entity

Đăng ký entity từ repository thường là một hành động có rủi ro cao hơn đọc Catalog, vì location có thể khiến backend truy cập một nguồn mới. Hãy chia quy trình:

1. **Analyze:** kiểm tra URL/location, truy cập nguồn và preview các entity được phát hiện.
2. **Authorize:** xác minh người dùng được phép đăng ký nguồn đó.
3. **Validate:** kiểm tra host, kind, repository/namespace và quy ước tổ chức.
4. **Register:** gọi Catalog API/action để tạo location.
5. **Observe:** theo dõi processing status và xử lý lỗi.

Ví dụ cấu hình giới hạn kind được ingest:

~~~yaml
catalog:
  rules:
    - allow: [Component, API, Location, Template]
~~~

Khi khai báo `catalog.rules`, cấu hình này thay thế danh sách kind mặc định. Hãy bổ sung tất cả kind mà hệ thống thực sự cần, chẳng hạn `Group`, `User`, `Domain`, `System` hoặc `Resource`; nếu không, các entity kind đó có thể bị từ chối. Nếu cần ingest Group từ một nguồn tổ chức cụ thể, có thể đặt rule riêng cho location đó. **Catalog rules là quy tắc chấp nhận kind khi ingestion, không phải permission policy của người dùng.** Chúng không thay thế kiểm tra ai được phép đăng ký location hoặc đọc entity.

Để giảm rủi ro:

- Chỉ cho phép các SCM host được tổ chức quản lý.
- Không cho người dùng đăng ký URL tùy ý hoặc file nội bộ không được phép.
- Giới hạn kind được chấp nhận theo nguồn.
- Phân biệt nguồn do provider quản lý với location do người dùng đăng ký.
- Dùng permission và audit để theo dõi người tạo/gỡ location.
- Cân nhắc Catalog readonly mode nếu toàn bộ nguồn phải được quản lý tập trung.

## 8. Phân quyền Software Templates và Scaffolder

Đăng ký entity thường là bước cuối của Software Template sau khi tạo repository. Vì vậy, cần kiểm soát cả:

- Ai được tạo Scaffolder task.
- Ai được xem template parameters và steps.
- Ai được thực thi action cụ thể.
- Ai được xem log/task của người khác hoặc hủy task.
- Template nào được ingest vào Catalog.

Scaffolder cung cấp các permission như `task.create`, `task.read`, `task.cancel`, `action.execute`, `template.parameter.read` và `template.step.read` (tên export và package có thể thay đổi theo phiên bản). Có thể gắn tag vào parameter/step trong template để policy phân quyền có điều kiện.

Ví dụ:

~~~yaml
apiVersion: scaffolder.backstage.io/v1beta3
kind: Template
metadata:
  name: create-service
  title: Create Service
spec:
  type: service
  parameters:
    - title: Service details
      properties:
        name:
          type: string
          title: Service name
        repoUrl:
          type: string
          title: Repository location
    - title: Restricted settings
      properties:
        productionNamespace:
          type: string
          title: Production namespace
      backstage:permissions:
        tags:
          - production
  steps:
    - id: publish
      name: Publish repository
      action: publish:github
      input:
        repoUrl: ${{ parameters.repoUrl }}
      backstage:permissions:
        tags:
          - repository-publish
    - id: register
      name: Register in Catalog
      action: catalog:register
      input:
        repoContentsUrl: ${{ steps.publish.output.repoContentsUrl }}
        catalogInfoPath: /catalog-info.yaml
      backstage:permissions:
        tags:
          - catalog-registration
~~~

Tag chỉ đánh dấu parameter/step cần policy kiểm tra; bản thân tag không tự cấp hay từ chối quyền. Policy phải xử lý các permission đọc parameter/step và action tương ứng. Cần kiểm tra input/output schema của action trong phiên bản Scaffolder đang dùng.

Để hạn chế action, policy có thể kiểm tra `actionExecutePermission` và dùng `scaffolderActionConditions.hasActionId`. Để giới hạn đọc parameter/step, có thể dùng `templateParameterReadPermission`, `templateStepReadPermission` và `scaffolderTemplateConditions.hasTag`. Quyền tạo task, đọc task và hủy task là các permission riêng; không nên gộp chúng.

## 9. Frontend permission UI không thay thế backend enforcement

Frontend có thể dùng Permission API để ẩn hoặc vô hiệu hóa nút khi user không có quyền:

~~~tsx
import { RequirePermission } from '@backstage/plugin-permission-react';
import { catalogEntityDeletePermission } from '@backstage/plugin-catalog-common/alpha';

export function UnregisterButton() {
  return (
    <RequirePermission permission={catalogEntityDeletePermission}>
      <button type="button">Unregister entity</button>
    </RequirePermission>
  );
}
~~~

Ví dụ minh họa component chỉ hiển thị nội dung khi permission được chấp nhận. Trong ứng dụng thật, dùng component/button và API tương thích với UI framework của dự án.

Frontend permission check cải thiện trải nghiệm và tránh hiển thị thao tác không khả dụng. **Backend vẫn phải enforce permission** trên API/action. Người dùng có thể gọi API trực tiếp, bỏ qua giao diện; do đó không được bảo vệ dữ liệu chỉ bằng cách ẩn nút.

## 10. Cấu hình và triển khai Permission Framework

### 10.1. Bật framework

Trong cấu hình ứng dụng:

~~~yaml
permission:
  enabled: true
~~~

Backend cần cài Permission backend plugin và một policy module. Các app mới có thể có module allow-all để khởi đầu hoặc minh họa. Trước production, thay policy mặc định bằng policy phù hợp với mô hình tổ chức; không để allow-all nếu cần kiểm soát truy cập.

Ví dụ phần đăng ký backend ở mức khái niệm:

~~~ts
backend.add(import('@backstage/plugin-permission-backend'));
backend.add(
  import('@internal/plugin-permission-backend-module-policy'),
);
~~~

Tên package module là ví dụ theo cấu trúc workspace; phải thay bằng package policy thực tế được tạo trong dự án. Policy module có thể được scaffold bằng Backstage CLI theo hướng dẫn của phiên bản đang cài.

### 10.2. Quyết định mặc định

Trong policy, cần xác định rõ cách xử lý permission không được liệt kê:

- **Deny-by-default:** từ chối nếu chưa có rule cấp quyền. An toàn hơn nhưng phải khai báo đủ quyền cho mọi plugin đang dùng.
- **Allow-by-default:** cho phép nếu không có rule chặn. Dễ triển khai ban đầu nhưng dễ bỏ sót permission mới khi thêm plugin.

Với hệ thống production, ưu tiên deny-by-default và review permission mới khi nâng cấp plugin. Nếu cần allow một số chức năng công khai, hãy viết nhánh rõ ràng thay vì mặc định cho phép tất cả.

### 10.3. User và Group claims

Permission policy thường dùng `PolicyQueryUser` để lấy User entity reference và credentials. Với policy dựa trên ownership, dùng `UserInfoService` để lấy `ownershipEntityRefs` đã được ánh xạ từ sign-in resolver và Catalog Group membership.

Đảm bảo:

- Identity resolver cung cấp User entity reference đúng.
- User/Group đã được đồng bộ vào Catalog.
- Membership không bị stale.
- Không dùng email/display name làm claims tùy tiện nếu không có quy ước định danh ổn định.
- Service principal được xử lý riêng, không giả lập user.

## 11. Ví dụ ma trận quyền cho DEVOPS_BACKSTAGE

Một mô hình tham khảo:

| Vai trò | Đọc Catalog | Sửa descriptor | Đăng ký location/entity | Refresh | Unregister |
| --- | --- | --- | --- | --- | --- |
| Developer | Entity được phép xem | Qua PR trên repo mình có quyền | Không mặc định; qua template được duyệt | Không mặc định | Không |
| Service Owner | Entity mình sở hữu và entity công khai | PR cho repository dịch vụ | Đăng ký qua quy trình/template được duyệt | Entity được giao quản lý | Entity/location thuộc phạm vi được ủy quyền |
| Platform Engineering | Toàn bộ entity theo chính sách | PR hoặc quy trình quản trị nguồn | Có | Có | Có theo phê duyệt |
| Security/Audit | Theo phạm vi kiểm tra | Không mặc định | Không mặc định | Theo nhu cầu kiểm tra | Không mặc định |
| Automation service | Chỉ dữ liệu cần cho job | Chỉ thao tác được cấp | Chỉ location/kind đã cho phép | Theo nhiệm vụ | Chỉ khi quy trình yêu cầu |

Ma trận là điểm bắt đầu để thảo luận; cần chuyển từng ô thành permission, condition và enforcement cụ thể. “Đọc toàn bộ Catalog” có thể không phù hợp nếu Catalog chứa metadata nhạy cảm. “Platform có tất cả quyền” cũng nên được tách thành vai trò vận hành và vai trò phê duyệt khi tổ chức yêu cầu kiểm soát kép.

## 12. Kiểm thử permission

Kiểm thử phải bao gồm cả trường hợp được phép và bị từ chối:

| Tình huống | Kết quả mong đợi |
| --- | --- |
| Alice là owner của Orders API và đọc entity | Cho phép nếu policy owner-read đang áp dụng |
| Bob không phải owner đọc entity riêng tư | Từ chối hoặc entity không xuất hiện trong kết quả |
| Developer gọi API unregister trực tiếp | Bị từ chối nếu không có delete permission |
| Service Owner đăng ký location trong host allowlist | Cho phép theo policy |
| Developer đăng ký URL host ngoài allowlist | Bị từ chối |
| User cố đăng ký kind không được Catalog rule cho phép | Ingestion từ chối kind |
| Developer chạy template được cấp quyền | Tạo task thành công |
| Developer thực thi action bị cấm | Bị từ chối dù template có step đó |
| User đọc task của người khác | Theo task-read policy; không mặc định cho phép |
| Anonymous request gọi API cần xác thực | Bị từ chối |

Các lớp kiểm thử:

1. **Unit test policy:** xác minh từng permission/principal trả đúng decision.
2. **Backend integration test:** gọi API thật trong test backend và xác minh enforcement.
3. **Frontend test:** xác minh nút/field ẩn hoặc disable theo permission.
4. **Negative test:** gọi trực tiếp endpoint khi không có quyền.
5. **Regression test:** khi thêm plugin hoặc nâng cấp dependency, kiểm tra permission mới và default decision.

Không chỉ test giao diện. Test backend là bắt buộc để chứng minh người dùng không thể bỏ qua UI.

## 13. Lỗi thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Chỉ ẩn nút ở frontend | API vẫn có thể bị gọi trực tiếp | Enforce permission tại backend |
| Dùng Catalog rules như permission | Nhầm kind allowlist với quyền user | Dùng Permission Framework và Catalog rules đúng mục tiêu |
| Cho mọi người `catalog.location.create` | Bất kỳ user nào cũng có thể đăng ký nguồn mới | Giới hạn user/group, host và workflow |
| Dùng ownership để cho phép mọi thao tác | Owner có thể xóa/refresh/ghi ngoài ý định | Tách permission theo hành động |
| Coi quyền refresh là quyền sửa descriptor | Catalog vẫn lấy dữ liệu từ nguồn, không sửa nội dung nguồn | Kiểm soát write tại SCM |
| Policy mặc định ALLOW | Permission mới có thể được mở ngoài ý muốn | Deny-by-default và thêm nhánh rõ ràng |
| Policy mặc định DENY nhưng không khai báo plugin mới | Chức năng hợp lệ bị khóa sau khi cài plugin | Review permission của plugin và cập nhật policy |
| Không phân biệt basic/resource permission | Conditional decision không phù hợp hoặc không compile | Dùng definitive decision cho basic permission; condition cho resource permission |
| Chỉ kiểm tra User, bỏ qua service principal | Job/backend-to-backend bị lỗi hoặc dùng sai identity | Thiết kế rule riêng cho service principal |
| Đồng bộ Group bị stale | Owner claims sai và quyền bị cấp/thu hồi sai | Giám sát identity provider và membership sync |

## 14. Bài tập thực hành

**Tình huống:** DEVOPS_BACKSTAGE có ba nhóm:

- Developers: xem Catalog và chạy template tạo service.
- Service Owners: đọc entity mình sở hữu, cập nhật descriptor qua pull request và refresh entity.
- Platform Engineering: đăng ký location, quản lý ingestion và xử lý entity/location theo quy trình.

**Yêu cầu:**

1. Lập ma trận quyền cho `catalog.entity.read`, `catalog.location.create`, `catalog.location.analyze`, `catalog.entity.refresh` và `catalog.entity.delete`.
2. Viết policy cho phép owner đọc entity bằng `catalogConditions.isEntityOwner`.
3. Viết nhánh basic permission chỉ cho Platform Engineering đăng ký location.
4. Từ chối unregister nếu caller không có quyền rõ ràng.
5. Xác định quyền SCM cần có để Service Owner sửa `catalog-info.yaml` qua pull request.
6. Thiết kế permission cho Scaffolder task và action publish/register.
7. Dùng template permission tags để giới hạn một step production.
8. Viết test cho owner, non-owner, developer, service principal và anonymous.
9. Kiểm tra API trực tiếp khi frontend đã ẩn thao tác.

**Tiêu chí hoàn thành:** Mỗi hành động có permission riêng, policy trả đúng definitive/conditional decision, backend thực thi quyết định, SCM kiểm soát thay đổi source và test chứng minh cả quyền được phép lẫn bị từ chối.

## 15. Checklist trước production

- [ ] Authentication xác định đúng User/Service principal.
- [ ] Permission Framework được bật và policy module được đăng ký.
- [ ] Không để allow-all policy trong môi trường cần kiểm soát.
- [ ] Đã phân biệt basic permission và resource permission.
- [ ] Đọc Catalog được giới hạn theo public/owner/group/role phù hợp.
- [ ] Quyền sửa descriptor được kiểm soát tại SCM.
- [ ] Quyền register/analyze location được giới hạn theo user/group và nguồn.
- [ ] Refresh, validate, delete/unregister là các quyền riêng.
- [ ] Catalog rules chỉ dùng để kiểm soát kind ingestion, không thay authorization.
- [ ] Scaffolder task, parameter, step và action có permission phù hợp.
- [ ] Frontend chỉ hỗ trợ UX; backend vẫn enforce permission.
- [ ] Có unit, integration và negative tests.
- [ ] Có audit log cho đăng ký/gỡ location và các thao tác nhạy cảm.
- [ ] User/Group membership và ownership claims được đồng bộ.
- [ ] Có quy trình review permission khi thêm plugin hoặc nâng cấp Backstage.

## 16. Ghi nhớ

Áp dụng phân quyền cho Backstage cần xác định đúng **hành động, principal và resource**. Permission policy đưa ra quyết định; backend plugin thực thi; resource rules cho phép kiểm tra quyền theo từng entity. Với Catalog, hãy tách quyền đọc entity, sửa descriptor ở SCM, refresh và đăng ký/gỡ location. Với Scaffolder, kiểm soát task, parameter, step và action. Frontend permission chỉ cải thiện trải nghiệm; bảo vệ thật sự phải nằm ở backend. Khi dùng ownership claims, Catalog rules và SCM permissions đúng mục đích, DEVOPS_BACKSTAGE có thể hỗ trợ tự phục vụ mà vẫn giới hạn quyền truy cập và thay đổi dữ liệu.

## Tài liệu tham khảo

- [Backstage — Permission Concepts](https://backstage.io/docs/permissions/concepts/)
- [Backstage — Getting Started with Permissions](https://backstage.io/docs/permissions/getting-started/)
- [Backstage — Writing a Permission Policy](https://backstage.io/docs/permissions/writing-a-policy/)
- [Backstage — Permission Frontend Integration](https://backstage.io/docs/permissions/frontend-integration/)
- [Backstage — Catalog Configuration and Rules](https://backstage.io/docs/features/software-catalog/configuration/)
- [Backstage — Software Catalog API](https://backstage.io/docs/features/software-catalog/software-catalog-api/)
- [Backstage — Authorizing Scaffolder Tasks, Parameters, Steps, and Actions](https://backstage.io/docs/features/software-templates/authorizing-scaffolder-template-details/)
