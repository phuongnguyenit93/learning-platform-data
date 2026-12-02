# Vai trò của permission framework trong kiểm soát hành động và dữ liệu

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích permission framework của Backstage kiểm soát hành động và dữ liệu như thế nào.
- Phân biệt authentication, authorization, permission, policy, resource, rule và enforcement.
- Mô tả luồng từ plugin gửi yêu cầu phân quyền tới policy trung tâm và plugin thực thi quyết định.
- Phân biệt permission cơ bản với permission gắn tài nguyên; hiểu các kết quả ALLOW, DENY và CONDITIONAL.
- Thiết kế policy dựa trên nhóm, ownership và thuộc tính tài nguyên.
- Tích hợp permission check vào backend route và frontend UI; lọc dữ liệu có điều kiện để tránh rò rỉ.
- Áp dụng các nguyên tắc này cho Software Catalog, Software Templates, TechDocs và plugin DevOps.

## 1. Vì sao Backstage cần permission framework?

Một developer portal thường chứa dữ liệu và thao tác có mức độ nhạy cảm khác nhau. Kỹ sư có thể cần xem Component và tài liệu vận hành; owner của dịch vụ có thể được cập nhật metadata; nhóm nền tảng có thể được phép tạo template hoặc thay đổi cấu hình triển khai; một số thao tác như xóa entity hay kích hoạt production deployment cần được giới hạn chặt hơn.

Nếu mỗi plugin tự viết điều kiện phân quyền theo cách riêng, tổ chức sẽ khó duy trì chính sách nhất quán. Một plugin có thể kiểm tra tên nhóm trong route handler, plugin khác so sánh email, plugin thứ ba chỉ ẩn nút trên giao diện. Những cách làm rời rạc này dễ tạo lỗ hổng, khó kiểm thử và khó thay đổi khi cơ cấu nhóm hoặc quy tắc ownership thay đổi.

**Permission framework** cung cấp một cơ chế chung để:

1. Plugin công bố những hành động cần bảo vệ.
2. Một policy trung tâm quyết định người dùng có được thực hiện hành động đó hay không.
3. Plugin nhận quyết định và thực thi nó tại API hoặc nơi xử lý dữ liệu.
4. Với dữ liệu theo từng tài nguyên, policy có thể trả về điều kiện để plugin lọc dữ liệu đúng cách.

Framework giúp các plugin dùng chung mô hình phân quyền, trong khi tổ chức vẫn tự chọn cách diễn đạt policy như RBAC, ABAC hoặc logic riêng.

## 2. Authentication và authorization là hai việc khác nhau

Trước khi phân quyền, Backstage cần biết ai đang gửi yêu cầu. Đây là nhiệm vụ của **authentication**:

- Xác thực người dùng qua một identity provider.
- Tạo danh tính trong Backstage, thường gắn với User entity.
- Xác định các thông tin liên quan như nhóm mà người dùng là thành viên.

**Authorization** trả lời câu hỏi tiếp theo: danh tính đó có được phép thực hiện hành động cụ thể trên dữ liệu hoặc tài nguyên cụ thể hay không?

| Khái niệm | Câu hỏi | Ví dụ |
| --- | --- | --- |
| Authentication | Người gửi yêu cầu là ai? | Người dùng được ánh xạ thành `user:default/alex` |
| Authorization | Người đó được làm gì? | Alex được phép đọc entity do nhóm của mình sở hữu |
| Permission | Hành động nào đang được yêu cầu? | Đọc entity, tạo template task, kích hoạt deployment |
| Policy | Quy tắc nào quyết định quyền? | Chỉ owner hoặc thành viên nhóm Platform được xóa entity |
| Enforcement | Quyết định được áp dụng ở đâu? | Backend từ chối API hoặc lọc các bản ghi trả về |

Đăng nhập thành công không đồng nghĩa người dùng được quyền truy cập mọi API. Tương tự, có User entity trong Catalog không tự động cấp quyền sở hữu; policy phải sử dụng identity và thông tin ownership để đưa ra quyết định.

## 3. Kiến trúc permission framework

~~~mermaid
flowchart TD
    U[Người dùng / client] -->|Request API hoặc thao tác UI| P[Backstage plugin]
    P -->|Permission + credentials| PB[Permission backend]
    PB --> POL[Central Permission Policy]
    POL -->|ALLOW / DENY / CONDITIONAL| PB
    PB --> P
    P -->|Enforce decision| DATA[(Business data / resource)]
    P --> UI[Response / UI state]
    IDP[Auth provider + identity resolver] --> ID[Backstage identity và group claims]
    ID --> POL
~~~

Các thành phần chính:

| Thành phần | Trách nhiệm |
| --- | --- |
| **Plugin** | Định nghĩa permission cho hành động; gửi yêu cầu kiểm tra; thực thi quyết định ở backend |
| **Permission backend** | Nhận yêu cầu authorization và chuyển tới policy đang được cấu hình |
| **Permission policy** | Đọc permission và identity; trả về quyết định theo quy tắc tổ chức |
| **Permission definitions** | Định danh hành động bằng tên duy nhất, thuộc tính và có thể kèm resource type |
| **Resource và rule** | Mô tả đối tượng cần bảo vệ và điều kiện có thể áp dụng lên đối tượng đó |
| **Frontend integration** | Ẩn, hiện, khóa hoặc điều hướng UI theo quyền để cải thiện trải nghiệm |
| **Auth/Identity** | Cung cấp danh tính và ownership claims cho policy |

Một nguyên tắc cốt lõi: **policy quyết định, plugin thực thi**. Permission backend không tự động bảo vệ mọi route của mọi plugin. Plugin phải tích hợp permission framework và áp dụng quyết định vào luồng xử lý dữ liệu của nó.

## 4. Permission là hợp đồng mô tả một hành động

Trong Backstage, một hành động người dùng có thể thực hiện được biểu diễn bằng một permission có tên duy nhất. Ví dụ:

- Đọc entity trong Catalog.
- Tạo entity hoặc unregister entity.
- Xem template, thực thi template.
- Đọc tài liệu hoặc dữ liệu triển khai.
- Kích hoạt một deployment hoặc cập nhật cấu hình plugin.

Permission có thể có các thuộc tính mô tả hành động như `read`, `create`, `update` hoặc `delete`. Tên và thuộc tính do plugin công bố; policy có thể dùng chúng để nhận diện yêu cầu.

Ví dụ khai báo permission cơ bản cho plugin triển khai:

~~~ts
import { createPermission } from '@backstage/plugin-permission-common';

export const deploymentRunPermission = createPermission({
  name: 'deployment.run',
  attributes: { action: 'execute' },
});

export const deploymentPermissions = [deploymentRunPermission];
~~~

Permission này không gắn với một deployment cụ thể. Policy có thể quyết định theo nhóm người dùng, môi trường hoặc một điều kiện toàn cục.

Permission gắn tài nguyên có thêm `resourceType`:

~~~ts
export const deploymentReadPermission = createPermission({
  name: 'deployment.read',
  attributes: { action: 'read' },
  resourceType: 'deployment',
});
~~~

Giờ policy có thể phân biệt quyền đọc deployment nói chung với quyền đọc một deployment cụ thể. Plugin cần đăng ký permission và resource type/rules tương ứng để framework biết cách đánh giá quyết định có điều kiện.

Permission definitions nên được đặt trong package dùng chung của plugin (ví dụ `*-common`) để backend, frontend và policy module cùng tham chiếu. Cách này tránh việc policy phải phụ thuộc trực tiếp vào implementation nội bộ của backend plugin.

## 5. Policy là nơi diễn đạt mô hình phân quyền

Backstage không bắt buộc tổ chức phải dùng một mô hình authorization duy nhất. Policy có thể được viết theo nhiều cách:

| Mô hình | Cách suy nghĩ | Ví dụ |
| --- | --- | --- |
| RBAC — Role-Based Access Control | Quyền gắn với role/nhóm; người dùng nhận quyền thông qua membership | Thành viên nhóm `group:default/platform-operators` được chạy deployment |
| ABAC — Attribute-Based Access Control | Quyền phụ thuộc thuộc tính của user, resource hoặc môi trường | Chỉ owner của entity được sửa metadata |
| Relationship/ownership-based | Quyền dựa trên quan hệ giữa người dùng và tài nguyên | Thành viên nhóm owner được unregister Component |
| Policy kết hợp | Kết hợp role, ownership, môi trường và trạng thái | Owner được deploy staging; production cần thêm nhóm release managers |

Permission framework tách policy khỏi plugin. Plugin hỏi “hành động này có được phép không?”, còn policy quyết định bằng quy tắc của tổ chức. Khi tổ chức thay đổi từ RBAC đơn giản sang kết hợp RBAC/ABAC, có thể thay đổi policy mà không cần viết lại toàn bộ route của plugin đã tích hợp đúng framework.

### 5.1. Policy nhận thông tin gì?

Policy nhận yêu cầu gồm permission đang được hỏi và thông tin người dùng nếu có. Trong API hiện hành, policy thường triển khai `PermissionPolicy.handle(request, user?)`.

Thông tin user có thể không tồn tại, ví dụ yêu cầu không có user identity hoặc principal không phải người dùng. Vì vậy, policy cần xử lý trường hợp `user` là `undefined` một cách an toàn.

Với các policy dựa trên nhóm, Backstage cần có identity resolver cung cấp group membership khi đăng nhập. `UserInfoService` có thể trả về `userEntityRef` và `ownershipEntityRefs` để policy kiểm tra quyền của User và các Group liên quan.

Ví dụ: nếu entity Catalog có `spec.owner: group:default/team-checkout`, policy owner-based chỉ hoạt động đúng khi identity của Alex có ownership claim tương ứng với `group:default/team-checkout`. Việc ghi `spec.owner` vào YAML tự nó không xác thực Alex là thành viên nhóm đó.

### 5.2. Không nên mặc định cho phép mọi permission

Trong policy module được scaffold, ví dụ khởi đầu có thể trả về `ALLOW` cho mọi yêu cầu để xác nhận framework đã được nối đúng. Đây chỉ là cấu hình thử nghiệm. Trong production, policy cần có quy tắc rõ ràng và nên xử lý các permission chưa được nhận diện theo hướng từ chối hoặc yêu cầu cấu hình tường minh.

Nếu policy chỉ kiểm tra một vài permission rồi mặc định `ALLOW`, mọi permission còn lại mà plugin có tích hợp sẽ được phép. Điều này có thể vô tình mở quyền xóa, sửa hoặc chạy tác vụ nhạy cảm.

## 6. Ba loại quyết định: ALLOW, DENY và CONDITIONAL

Permission policy có thể trả về ba dạng kết quả:

| Quyết định | Ý nghĩa | Cách plugin xử lý |
| --- | --- | --- |
| `ALLOW` | Hành động được phép | Tiếp tục xử lý |
| `DENY` | Hành động bị từ chối | Dừng thao tác, trả lỗi authorization phù hợp |
| `CONDITIONAL` | Policy chưa thể quyết định nếu chưa xét tài nguyên cụ thể; chỉ cho phép khi điều kiện đúng | Plugin/resource owner áp dụng điều kiện lên tài nguyên hoặc truy vấn dữ liệu |

### 6.1. Permission cơ bản

Permission cơ bản không gắn với một resource cụ thể. Ví dụ `deployment.run` có thể được quyết định theo membership:

- Thành viên `platform-operators` được chạy deployment.
- Thành viên `release-managers` được chạy deployment production.
- Người dùng khác bị từ chối.

Với permission cơ bản, policy thường trả về `ALLOW` hoặc `DENY`.

### 6.2. Resource permission

Resource permission gắn với một loại tài nguyên như Catalog entity, deployment, secret record hoặc một bản ghi của plugin. Quyền có thể phụ thuộc vào thuộc tính tài nguyên:

- Người dùng có phải owner không?
- Tài nguyên thuộc System nào?
- Tài nguyên có nhãn `environment: staging` không?
- Tài nguyên có nằm trong phạm vi nhóm mà người dùng quản lý không?

Policy có thể không trực tiếp tải tài nguyên để kiểm tra. Thay vào đó, nó trả về điều kiện có kiểu mà plugin sở hữu resource sẽ thực thi.

### 6.3. Conditional decision giúp tách policy khỏi cấu trúc dữ liệu

Ví dụ policy muốn chỉ cho phép owner xóa Catalog entity:

~~~ts
import { AuthorizeResult, isPermission } from '@backstage/plugin-permission-common';
import { UserInfoService } from '@backstage/backend-plugin-api';
import {
  PermissionPolicy,
  PolicyDecision,
  PolicyQuery,
  PolicyQueryUser,
} from '@backstage/plugin-permission-node';
import {
  catalogConditions,
  createCatalogConditionalDecision,
} from '@backstage/plugin-catalog-backend/alpha';
import { catalogEntityDeletePermission } from '@backstage/plugin-catalog-common/alpha';

export class CustomPolicy implements PermissionPolicy {
  constructor(private readonly userInfo: UserInfoService) {}

  async handle(
    request: PolicyQuery,
    user?: PolicyQueryUser,
  ): Promise<PolicyDecision> {
    if (isPermission(request.permission, catalogEntityDeletePermission)) {
      const ownershipRefs = user
        ? (await this.userInfo.getUserInfo(user.credentials)).ownershipEntityRefs
        : [];

      return createCatalogConditionalDecision(
        request.permission,
        catalogConditions.isEntityOwner({ claims: ownershipRefs }),
      );
    }

    // Ví dụ minh họa theo nguyên tắc deny-by-default.
    return { result: AuthorizeResult.DENY };
  }
}
~~~

Đoạn code minh họa dùng các export Catalog nằm trong đường dẫn `/alpha` ở API hiện hành; cần đối chiếu phiên bản Backstage của dự án trước khi dùng. `ownershipRefs` được lấy từ identity đã xác thực; nếu không có user, danh sách rỗng khiến điều kiện owner không cấp quyền.

Policy không phải tự tải từng entity để so sánh owner. Nó trả về điều kiện `isEntityOwner`; Catalog plugin hiểu rule của mình và đánh giá điều kiện trên entity. Nhờ vậy, policy không phải biết chi tiết lưu trữ hay schema nội bộ của Catalog.

## 7. Rule, condition và resource type

Ba khái niệm này thường đi cùng conditional decision:

- **Resource type:** loại đối tượng mà permission bảo vệ, ví dụ `catalog-entity` hoặc `deployment`.
- **Rule:** hàm kiểm tra một resource có đáp ứng tiêu chí không, ví dụ entity có annotation cụ thể hay deployment thuộc môi trường staging.
- **Condition:** một rule đã được gắn tham số, ví dụ `isEntityOwner({ claims: [...] })`.

Với plugin Catalog, các rule như `isEntityOwner` hoặc `hasAnnotation` được plugin cung cấp. Plugin tự hiểu cách áp dụng rule lên entity của nó.

Với plugin tự phát triển, tác giả plugin cần:

1. Định nghĩa resource type và permission tương ứng.
2. Định nghĩa rule có kiểu cho resource.
3. Cung cấp hàm `apply` để kiểm tra một resource trong bộ nhớ.
4. Cung cấp `toQuery` để chuyển condition thành bộ lọc có thể chạy ở data source.
5. Đăng ký permission, resource type và rule qua `PermissionsRegistryService` khi plugin hỗ trợ API registry này.
6. Xuất các condition helper để policy module có thể dùng mà không phụ thuộc vào cấu trúc dữ liệu nội bộ.

Ví dụ rule cho deployment:

~~~ts
// Minh họa cấu trúc; resourceRef và kiểu query phải khớp data layer của plugin.
const isInEnvironmentRule = createPermissionRule({
  name: 'IS_IN_ENVIRONMENT',
  description: 'Kiểm tra deployment có thuộc môi trường được chỉ định',
  resourceRef: deploymentPermissionResourceRef,
  paramsSchema: z.object({
    environment: z.string(),
  }),
  apply: (deployment, { environment }) =>
    deployment.environment === environment,
  toQuery: ({ environment }) => ({
    property: 'environment',
    values: [environment],
  }),
});
~~~

`apply` mô tả logic cho một resource; `toQuery` cho phép data layer chuyển cùng điều kiện thành truy vấn. Cách triển khai cụ thể phụ thuộc cấu trúc database và API lọc của plugin.

## 8. Plugin phải thực thi quyết định ở backend

Khi backend route nhận request, nó cần:

1. Lấy credentials của principal gửi request.
2. Gửi permission cần kiểm tra tới `PermissionsService`.
3. Nhận decision.
4. Nếu bị từ chối, dừng xử lý.
5. Chỉ gọi business logic sau khi quyết định đã được áp dụng.

Ví dụ permission cơ bản trong backend plugin theo New Backend System:

~~~ts
const credentials = await httpAuth.credentials(request, { allow: ['user'] });
const [decision] = await permissions.authorize(
  [{ permission: deploymentRunPermission }],
  { credentials },
);

if (decision.result !== AuthorizeResult.ALLOW) {
  throw new NotAllowedError('Bạn không được phép chạy deployment này');
}

await deploymentService.run(request.body);
~~~

Trong plugin, `permissions` thường được lấy qua `coreServices.permissions`; `httpAuth` giúp trích xuất credentials từ request. Với API cho service principal hoặc tác vụ nền, cần định nghĩa rõ principal nào được chấp nhận thay vì mặc định mọi request đều là user.

### 8.1. Không chỉ kiểm tra quyền ở frontend

Frontend có thể ẩn nút, khóa form hoặc không hiển thị route khi người dùng không có quyền. Nhưng người dùng vẫn có thể gọi trực tiếp API bằng HTTP client hoặc sửa request trong trình duyệt.

Vì vậy:

- Backend phải kiểm tra quyền trước khi đọc/ghi hoặc thực hiện side effect.
- Frontend check chỉ cải thiện trải nghiệm và giúp tránh thao tác không cần thiết.
- Một route không có permission enforcement không tự được bảo vệ chỉ vì policy đã được cấu hình.
- Không trả dữ liệu nhạy cảm trước rồi mới kiểm tra xem người dùng có quyền xem hay không.

## 9. Lọc dữ liệu bằng conditional permissions

Một trường hợp quan trọng là API trả về danh sách tài nguyên. Giả sử endpoint `GET /deployments` chỉ được trả về deployment mà người dùng có quyền xem.

Nếu plugin tải tất cả bản ghi rồi kiểm tra từng bản ghi trong bộ nhớ, cách này có thể:

- Tốn bộ nhớ và CPU khi dữ liệu lớn.
- Làm phân trang khó chính xác.
- Vô tình làm lộ số lượng hoặc metadata của bản ghi bị lọc.
- Tạo logic authorization khác nhau giữa các endpoint.

Conditional permission cho phép policy trả về điều kiện và plugin chuyển nó thành filter tại data layer.

~~~ts
const [decision] = await permissions.authorizeConditional(
  [{ permission: deploymentReadPermission }],
  { credentials },
);

if (decision.result === AuthorizeResult.DENY) {
  throw new NotAllowedError();
}

const filter =
  decision.result === AuthorizeResult.CONDITIONAL
    ? transformConditions(decision.conditions)
    : undefined;

const deployments = await deploymentStore.list({ filter });
~~~

Đoạn code là khung minh họa: `transformConditions` được tạo từ ruleset của resource type bằng `createConditionTransformer`; `deploymentStore.list` cần thực sự áp dụng filter ở data source. Nếu decision là `ALLOW`, plugin có thể trả toàn bộ tập mà endpoint vốn cho phép; nếu `CONDITIONAL`, chỉ trả tài nguyên thỏa điều kiện.

Đối với Catalog, plugin đã cung cấp resource rules và cơ chế lọc entity. Với plugin tự phát triển, tác giả phải triển khai `apply` và `toQuery` nhất quán; không được bỏ qua condition khi truy vấn dữ liệu.

### 9.1. Phân trang phải giữ nguyên điều kiện

Khi API hỗ trợ pagination, filter authorization cần được áp dụng trước khi tính tổng số bản ghi, cursor hoặc page size. Nếu lấy page trước rồi lọc trong bộ nhớ, kết quả có thể thiếu bản ghi, sai tổng số hoặc để lộ thông tin về dữ liệu không được phép xem.

Nên kết hợp điều kiện authorization với filter tìm kiếm bằng toán tử logic phù hợp như AND, OR và NOT ở data source. Điều kiện từ policy phải được giữ xuyên suốt mọi trang kết quả.

## 10. Frontend integration: phản ánh quyền trên giao diện

Backstage cung cấp các tiện ích frontend như `RequirePermission` để bảo vệ route hoặc component theo permission.

Ví dụ ẩn trang Catalog Import với người không có quyền tạo entity:

~~~tsx
import { RequirePermission } from '@backstage/plugin-permission-react';
import { catalogEntityCreatePermission } from '@backstage/plugin-catalog-common/alpha';

const routes = (
  <FlatRoutes>
    <Route
      path="/catalog-import"
      element={
        <RequirePermission permission={catalogEntityCreatePermission}>
          <CatalogImportPage />
        </RequirePermission>
      }
    />
  </FlatRoutes>
);
~~~

Frontend cũng có thể dùng permission API/hook để ẩn hoặc vô hiệu hóa nút hành động. Tuy nhiên, kết quả ở UI có thể có độ trễ hoặc thay đổi theo session; backend vẫn phải kiểm tra lại khi request thực sự tới.

Không nên dùng frontend permission check làm nguồn dữ liệu duy nhất để quyết định một API có được phép thực hiện hay không.

## 11. Áp dụng vào các thành phần của DEVOPS_BACKSTAGE

Permission framework giúp thiết lập quy tắc xuyên suốt cho các hành trình tự phục vụ. Cần kiểm tra từng plugin có công bố và thực thi permission tương ứng hay chưa; không giả định mọi plugin đều được bảo vệ tự động.

| Thành phần | Hành động cần kiểm soát | Ví dụ policy |
| --- | --- | --- |
| Software Catalog | Đọc entity, cập nhật metadata, unregister entity | Người dùng được đọc entity trong phạm vi; chỉ owner hoặc Catalog admin được sửa/xóa |
| Metadata ownership | Xem owner, thay đổi owner hoặc chuyển giao trách nhiệm | Chỉ owner hiện tại hoặc nhóm quản trị được thay đổi `spec.owner` |
| Software Templates | Xem template, thực thi template, xem task output | Nhóm được phép dùng template; template production cần nhóm release |
| TechDocs | Đọc tài liệu nội bộ hoặc tài liệu nhạy cảm | Chỉ nhóm có quyền với tài liệu/tài nguyên liên quan được đọc |
| Plugin CI/CD | Xem deployment, trigger pipeline, rollback | Người đọc có thể xem trạng thái; chỉ operator được chạy; production cần approval role |
| Plugin quản trị portal | Thay đổi cấu hình hoặc tích hợp | Chỉ nhóm platform administrators được thực hiện |

### 11.1. Catalog và ownership metadata

Catalog entity có thể khai báo owner là User hoặc Group. Policy có thể dùng rule `isEntityOwner` với ownership claims của người dùng để quyết định ai được thao tác trên entity.

Ví dụ:

- Thành viên `team-checkout` được sửa metadata của `component:default/checkout-api`.
- Nhóm Platform có thể xem toàn bộ entity nhưng chỉ một số người được unregister.
- Một số entity thuộc System nhạy cảm có thể cần thêm điều kiện role hoặc môi trường.

Ownership metadata cần được quản trị đúng nguồn. Nếu `spec.owner` sai hoặc identity resolver không đưa group membership vào ownership claims, policy owner-based có thể từ chối sai người hoặc cấp quyền sai phạm vi.

### 11.2. Software Templates và side effects

Chạy một template có thể thực hiện nhiều thao tác: đọc template, truy cập secret, tạo repository, đẩy mã nguồn, tạo pull request và gọi hệ thống triển khai. Không nên xem quyền “run template” là quyền mặc định cho tất cả side effects.

Hãy phân tách:

- Ai được xem template?
- Ai được thực thi template?
- Ai được tạo repository trong organization cụ thể?
- Ai được ghi workflow hoặc thay đổi branch protection?
- Ai được chạy bước deploy production?

Các action tích hợp bên ngoài vẫn cần credential và quyền của SCM/CI/CD tương ứng. Backstage permission policy không thay thế permission của GitHub, GitLab hay hệ thống CI/CD.

### 11.3. TechDocs và tài liệu nội bộ

Nếu tài liệu có thông tin nội bộ nhạy cảm, cần xác định điểm thực thi quyền ở cả trang frontend lẫn backend phục vụ nội dung. Ẩn liên kết TechDocs trong UI không đủ nếu URL hoặc storage endpoint vẫn có thể truy cập trực tiếp.

Kiểm tra plugin và publisher/storage đang dùng có hỗ trợ authorization tương ứng không. Nếu không, cần thiết kế lớp bảo vệ phù hợp ở API, reverse proxy hoặc storage policy.

## 12. Bật và cấu hình permission framework

Permission framework cần được tích hợp vào backend và bật trong cấu hình ứng dụng. Ví dụ:

~~~yaml
permission:
  enabled: true
~~~

Với New Backend System, backend thường đăng ký permission backend plugin và một policy module:

~~~ts
const backend = createBackend();

backend.add(import('@backstage/plugin-permission-backend'));
backend.add(
  import('@internal/backstage-plugin-permission-backend-module-custom'),
);

backend.start();
~~~

Trong ví dụ trên, custom module cung cấp policy của tổ chức. Khi chuyển từ module allow-all có sẵn sang custom policy, hãy bỏ module allow-all khỏi backend:

~~~ts
// Không giữ đồng thời policy allow-all trong production:
backend.add(
  import('@backstage/plugin-permission-backend-module-allow-all-policy'),
);
~~~

Backstage có module allow-all policy để khởi động hoặc kiểm tra framework. Nếu module này vẫn được dùng, các permission request được policy chấp nhận sẽ được cho phép; việc chỉ bật `permission.enabled` không tạo ra một bộ quy tắc hạn chế an toàn.

Trước khi bật enforcement ở production:

1. Xác nhận auth provider và identity resolver hoạt động.
2. Đảm bảo group membership/ownership claims được nạp đúng.
3. Viết policy có quy tắc rõ ràng cho permission nhạy cảm.
4. Kiểm tra plugin nào đã định nghĩa và thực thi permission.
5. Thay allow-all policy bằng policy đã review.
6. Kiểm thử API trực tiếp, không chỉ kiểm tra nút trên UI.

Tên package và cách đăng ký module có thể khác giữa các phiên bản/kiểu backend; đối chiếu hướng dẫn cho phiên bản đang dùng.

## 13. Quy trình thiết kế permission policy

### Bước 1 — Liệt kê tài nguyên và hành động

Lập danh sách dữ liệu nhạy cảm và thao tác có side effect: đọc entity, sửa owner, chạy template, publish repository, trigger deployment, đọc TechDocs private, thay đổi cấu hình.

### Bước 2 — Định nghĩa permission

Mỗi permission cần tên duy nhất, ý nghĩa rõ ràng và resource type nếu quyết định phụ thuộc tài nguyên. Tránh tạo một permission chung chung như `admin` bao phủ mọi thao tác.

### Bước 3 — Chọn thuộc tính policy

Xác định policy dựa trên:

- User/Group membership.
- Ownership của Catalog entity.
- Thuộc tính tài nguyên như environment, domain, system hoặc classification.
- Context của hành động như staging/production hoặc trạng thái approval.

### Bước 4 — Thiết kế decision

Chọn `ALLOW`/`DENY` cho hành động toàn cục; chọn `CONDITIONAL` khi quyết định cần được đánh giá trên từng resource. Với danh sách dữ liệu, dùng condition để lọc ở data layer.

### Bước 5 — Tích hợp enforcement ở backend

Đặt permission check trước business logic và side effect. Nếu API trả danh sách, áp dụng filter trước khi phân trang/trả kết quả. Đảm bảo mọi đường gọi trực tiếp đều đi qua enforcement.

### Bước 6 — Bổ sung frontend integration

Ẩn hoặc khóa nút, route và form không phù hợp với quyền của người dùng. Cung cấp thông báo dễ hiểu và hướng dẫn liên hệ owner khi bị từ chối.

### Bước 7 — Kiểm thử và quan sát

Kiểm tra cả trường hợp được phép, bị từ chối, anonymous, service principal, user thuộc nhiều nhóm và tài nguyên thay đổi owner. Ghi log decision ở mức đủ để điều tra nhưng không ghi token hoặc dữ liệu nhạy cảm.

## 14. Kiểm thử permission và các lỗi thường gặp

| Tình huống | Rủi ro | Cách kiểm tra |
| --- | --- | --- |
| Policy mặc định `ALLOW` | Permission chưa được xử lý vẫn được mở | Kiểm tra nhánh mặc định và module allow-all |
| Chỉ ẩn nút frontend | Người dùng gọi API trực tiếp vẫn thực hiện được | Gửi HTTP request ngoài UI |
| Backend chỉ kiểm tra permission nhưng không lọc danh sách | Dữ liệu của người khác vẫn xuất hiện | Kiểm tra conditional filter ở data layer |
| Không có group membership trong identity | Owner hợp lệ bị từ chối | Kiểm tra resolver và `ownershipEntityRefs` |
| Plugin chưa tích hợp permission framework | Policy không bảo vệ route đó | Kiểm tra permission definitions và backend enforcement của plugin |
| Policy dùng nhầm `resourceType` | Conditional decision không tương thích plugin | Kiểm tra resource reference và rule registry |
| Không xử lý `CONDITIONAL` | Plugin có thể từ chối sai hoặc trả quá nhiều dữ liệu | Kiểm tra `authorizeConditional` và filter |
| Filter áp dụng sau pagination | Sai page count hoặc rò rỉ metadata | Kiểm tra query/filter trước pagination |
| Không phân biệt user và service principal | Tác vụ nền có thể bị áp policy sai | Xác định principal và credential type |
| Permission không được đăng ký | Policy hoặc plugin không nhận diện đúng permission | Kiểm tra permission registry và package definitions |

### 14.1. Bộ kiểm thử tối thiểu

Với mỗi permission quan trọng, nên có các tình huống:

- Owner thực hiện hành động trên tài nguyên của mình.
- Người không phải owner thực hiện cùng hành động.
- Thành viên nhóm được cấp role thực hiện hành động.
- Người dùng không đăng nhập hoặc không có identity.
- Người dùng thuộc nhiều Group với quyền khác nhau.
- Tài nguyên đổi owner sau khi người dùng đã đăng nhập.
- Request được gọi trực tiếp qua API thay vì UI.
- API danh sách có pagination và filter theo condition.
- Permission bị từ chối không gây side effect ở SCM/CI/CD.

## 15. Bài tập thực hành

### Bài tập A — Phân biệt authentication và authorization

Một kỹ sư đăng nhập thành công bằng GitHub và được ánh xạ thành `user:default/linh`. Tuy nhiên, người này không thể unregister Component `component:default/payments-api`.

Yêu cầu:

1. Giải thích vì sao đăng nhập thành công chưa chứng minh người dùng có quyền xóa entity.
2. Xác định thông tin identity/group membership policy cần có.
3. Nêu cách dùng owner-based conditional permission để cho phép owner xóa entity.
4. Đề xuất nơi kiểm tra nếu người đúng owner vẫn bị từ chối.

### Bài tập B — Thiết kế quyền cho Software Templates

Portal có hai template: tạo service staging và tạo service production. Cả hai đều tạo repository; template production còn kích hoạt pipeline triển khai.

Yêu cầu:

1. Liệt kê các permission nên tách riêng.
2. Xác định nhóm nào được xem, chạy và phê duyệt template production.
3. Phân biệt quyền chạy template với quyền tạo repository và quyền deploy của hệ thống ngoài.
4. Mô tả cách backend enforcement bảo đảm người dùng không thể gọi thẳng API để bỏ qua UI.

### Bài tập C — Conditional permission cho dữ liệu deployment

Plugin DevOps có hàng nghìn deployment thuộc nhiều môi trường. Người dùng chỉ được xem deployment của System mà họ sở hữu; nhóm Release Managers được xem tất cả.

Yêu cầu:

1. Định nghĩa `deployment.read` và resource type.
2. Chọn thuộc tính cần dùng để xác định owner/System.
3. Mô tả rule `apply` và `toQuery`.
4. Giải thích vì sao cần lọc ở data layer trước pagination.
5. Đưa ra các test case cho owner, Release Manager và người dùng không thuộc nhóm nào.

### Bài tập D — Phân tích một lỗi phân quyền

Người dùng không có quyền xem TechDocs private nhưng vẫn truy cập được nội dung bằng cách dán URL trực tiếp vào trình duyệt.

Yêu cầu:

1. Xác định phần nào có thể chỉ đang được bảo vệ ở frontend.
2. Kiểm tra endpoint/backend/storage nào đang phục vụ nội dung.
3. Đề xuất enforcement ở nơi dữ liệu thực sự được trả về.
4. Nêu cách kiểm thử URL trực tiếp và quyền truy cập sau khi logout.

## 16. Ghi nhớ

Permission framework của Backstage tạo ra **một hợp đồng phân quyền chung** giữa plugin và chính sách của tổ chức. Plugin định nghĩa hành động và tài nguyên; policy quyết định `ALLOW`, `DENY` hoặc `CONDITIONAL`; plugin thực thi quyết định ở backend và có thể phản ánh kết quả trên frontend.

Framework không tự động bảo vệ mọi endpoint, không thay thế authentication và không bắt buộc tổ chức dùng riêng RBAC hay ABAC. Với dữ liệu theo tài nguyên, conditional permissions giúp policy diễn đạt điều kiện trong khi plugin chịu trách nhiệm áp dụng điều kiện lên resource hoặc truy vấn dữ liệu. Đây là nền tảng để kiểm soát nhất quán Catalog, Templates, TechDocs và các plugin DevOps trong developer portal.

## Tài liệu chính thức để đối chiếu

- [Permission Framework Overview](https://backstage.io/docs/permissions/overview/)
- [Permission Concepts](https://backstage.io/docs/permissions/concepts/)
- [Getting Started with Permissions](https://backstage.io/docs/permissions/getting-started/)
- [Writing a Permission Policy](https://backstage.io/docs/permissions/writing-a-policy/)
- [Frontend Integration](https://backstage.io/docs/permissions/frontend-integration/)
- [Defining Custom Permission Rules](https://backstage.io/docs/permissions/custom-rules/)
- [Permissions Service](https://backstage.io/docs/backend-system/core-services/permissions/)
- [Resource Permission Checks](https://backstage.io/docs/permissions/plugin-authors/03-adding-a-resource-permission-check/)
- [Authorizing Paginated Data](https://backstage.io/docs/permissions/plugin-authors/04-authorizing-access-to-paginated-data/)
