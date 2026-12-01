# Kết nối đăng nhập tổ chức và kiểm thử hai vai trò truy cập

## 1. Mục tiêu và kết quả cần đạt

Trong Backstage, đăng nhập bằng tài khoản tổ chức giúp nhân viên dùng một danh tính thống nhất để truy cập Developer Portal. Tuy nhiên, đăng nhập thành công chưa có nghĩa người dùng được phép thực hiện mọi thao tác. Portal còn cần ánh xạ danh tính bên ngoài thành User trong Software Catalog, xác định nhóm mà người dùng thuộc về và áp dụng chính sách cho từng hành động.

Bài thực hành này sử dụng **Microsoft Entra ID** làm nhà cung cấp đăng nhập minh họa. Bạn sẽ kết nối Backstage với Entra ID, ánh xạ tài khoản Entra ID vào User entity, khai báo hai nhóm **developers** và **platform-admins**, rồi dùng Permission Framework để kiểm thử hai vai trò.

Sau khi hoàn thành, bạn có thể:

- Đăng ký ứng dụng Backstage trong Microsoft Entra ID và cấu hình callback.
- Bật Microsoft authentication provider ở backend và sign-in page ở frontend.
- Ánh xạ danh tính Entra ID sang User entity bằng định danh ổn định.
- Đưa membership của tổ chức vào Group/User trong Software Catalog.
- Viết permission policy phân biệt Developer và Platform Admin.
- Kiểm thử quyền đọc, tạo và xóa Catalog entity bằng hai tài khoản khác nhau.
- Phân biệt lỗi xác thực, lỗi ánh xạ danh tính và lỗi phân quyền.

### Mô hình thực hành

| Vai trò | Quyền trong bài lab |
|---|---|
| Developer | Đăng nhập, xem Software Catalog và đăng ký entity thử nghiệm |
| Platform Admin | Có toàn bộ quyền của Developer và được phép xóa entity thử nghiệm |
| Người không thuộc tổ chức/không có User entity | Không được cấp danh tính Backstage qua resolver của bài lab |

Hai vai trò được biểu diễn bằng Group trong Catalog. Tên vai trò trong bài là quy ước của tổ chức; Backstage không tự biến Group thành RBAC chỉ bằng cách tạo entity. Permission policy phải đọc membership và quyết định ALLOW hoặc DENY.

## 2. Hiểu luồng xác thực và phân quyền

Có ba lớp cần nối đúng:

1. **Identity Provider (IdP):** Microsoft Entra ID xác minh tài khoản, mật khẩu, MFA và chính sách đăng nhập của tổ chức.
2. **Backstage identity:** Auth backend ánh xạ tài khoản Entra ID thành một User entity trong Software Catalog, rồi cấp Backstage token cho frontend và các plugin.
3. **Authorization:** Permission Framework nhận yêu cầu thực hiện một hành động, đọc danh tính và membership, sau đó trả quyết định cho plugin backend.

~~~mermaid
flowchart TD
    U[Nhân viên] -->|Sign in| E[Microsoft Entra ID]
    E -->|OAuth identity| A[Backstage Auth Backend]
    A -->|Resolver: Entra Object ID| C[Software Catalog]
    C -->|User + Group membership| I[Backstage identity]
    I --> P[Permission Framework]
    P -->|ALLOW / DENY| B[Catalog / plugin backend]
    B --> R[API response và giao diện]
~~~

Luồng này giúp tách ba câu hỏi:

- **Authentication:** Người đăng nhập là ai?
- **Identity resolution:** Tài khoản bên ngoài tương ứng với User nào trong Backstage?
- **Authorization:** User đó được phép thực hiện hành động nào?

Ví dụ, Entra ID xác minh thành công tài khoản **dev.alex@company.example**. Resolver tìm User entity có Entra Object ID tương ứng. Catalog cho biết User thuộc **group:default/developers**. Permission policy cho phép đọc và tạo entity nhưng từ chối xóa entity.

Nếu chỉ cấu hình OAuth mà không có sign-in resolver, Backstage chưa biết phải gắn phiên đăng nhập với User nào. Nếu resolver hoạt động nhưng không có Group membership, policy không thể phân biệt hai vai trò. Nếu frontend ẩn nút nhưng backend không kiểm tra permission, người dùng vẫn có thể thử gọi API trực tiếp.

## 3. Chuẩn bị hai tài khoản và nhóm thử nghiệm

Chuẩn bị hai tài khoản test trong tenant Entra ID:

- **dev.alex@company.example:** thành viên nhóm Backstage Developers.
- **admin.sam@company.example:** thành viên nhóm Backstage Platform Admins.

Tạo hai nhóm tương ứng trong Entra ID hoặc trong nguồn dữ liệu tổ chức đang đồng bộ vào Catalog:

| Nhóm trong Entra ID | Entity reference dùng trong policy | Thành viên |
|---|---|---|
| Backstage Developers | group:default/developers | dev.alex |
| Backstage Platform Admins | group:default/platform-admins | admin.sam |

Dùng hai tài khoản thử nghiệm riêng, không dùng tài khoản quản trị tenant hoặc tài khoản production có quyền rộng. Ghi lại Object ID của từng người dùng trong Entra ID. Resolver sẽ dùng Object ID để ánh xạ danh tính.

Trong bài lab, các Group và User entity có thể được khai báo trong file YAML của Catalog để kiểm tra luồng trước. Khi triển khai thực tế, nên đồng bộ chúng từ nguồn dữ liệu tổ chức như Microsoft Graph hoặc một Org Entity Provider phù hợp.

## 4. Đăng ký ứng dụng Backstage trong Microsoft Entra ID

Mở Azure Portal và vào **Microsoft Entra ID → App registrations**. Chọn một App Registration đã được cấp cho Backstage hoặc tạo ứng dụng mới theo quy trình của tổ chức.

Trong phần Authentication:

1. Thêm platform loại **Web**.
2. Đặt Redirect URI cho môi trường local:

   http://localhost:7007/api/auth/microsoft/handler/frame

3. Khi triển khai production, thêm callback URI chính xác của backend production, ví dụ:

   https://backstage.company.example/api/auth/microsoft/handler/frame

4. Không bật Implicit grant hoặc Hybrid flow cho cấu hình này.
5. Lưu lại Application (client) ID và Directory (tenant) ID.

Trong **API permissions**, thêm các delegated permissions của Microsoft Graph mà Microsoft provider cần:

- email
- offline_access
- openid
- profile
- User.Read

Nếu tenant yêu cầu admin consent, nhờ quản trị viên cấp consent theo quy trình của tổ chức. Tạo client secret trong **Certificates & secrets** và lưu secret trong secret manager hoặc biến môi trường của môi trường chạy Backstage. Không commit client secret vào Git.

Backend cần truy cập được các endpoint Microsoft sử dụng trong luồng xác thực và lấy hồ sơ người dùng, thường gồm **login.microsoftonline.com** và **graph.microsoft.com**. Nếu mạng outbound bị giới hạn, hãy kiểm tra firewall/proxy trước khi thử đăng nhập.

## 5. Cài và cấu hình Microsoft Auth Provider ở backend

Tại thư mục gốc Backstage, cài provider module:

~~~bash
yarn --cwd packages/backend add @backstage/plugin-auth-backend-module-microsoft-provider
~~~

Trong **packages/backend/src/index.ts**, đăng ký Auth backend và Microsoft provider:

~~~ts
backend.add(import('@backstage/plugin-auth-backend'));
backend.add(import('@backstage/plugin-auth-backend-module-microsoft-provider'));
~~~

Nếu Auth backend đã được đăng ký, giữ một đăng ký duy nhất và chỉ thêm module Microsoft provider.

Thêm cấu hình sau vào **app-config.yaml**:

~~~yaml
auth:
  environment: development
  providers:
    microsoft:
      development:
        clientId: ${AZURE_CLIENT_ID}
        clientSecret: ${AZURE_CLIENT_SECRET}
        tenantId: ${AZURE_TENANT_ID}
        signIn:
          resolvers:
            - resolver: userIdMatchingUserEntityAnnotation
~~~

Ba biến môi trường phải lấy từ App Registration:

- **AZURE_CLIENT_ID:** Application (client) ID.
- **AZURE_CLIENT_SECRET:** client secret.
- **AZURE_TENANT_ID:** Directory (tenant) ID.

**userIdMatchingUserEntityAnnotation** tìm User entity dựa trên annotation **graph.microsoft.com/user-id**. Cách ánh xạ bằng Object ID ổn định hơn việc dựa trên tên hiển thị hoặc email có thể thay đổi. User entity phải được nạp vào Catalog trước khi tài khoản đăng nhập lần đầu.

Trong production, đổi **auth.environment** sang tên môi trường tương ứng và cấu hình block provider cùng tên. Đặt secret bằng secret manager hoặc environment injection của nền tảng triển khai. Không bật guest sign-in trong production nếu mục tiêu là chỉ cho nhân viên tổ chức truy cập.

## 6. Thêm Microsoft sign-in vào frontend

Với ứng dụng dùng New Frontend System, mở **packages/app/src/App.tsx** và thêm các import:

~~~tsx
import { createApp } from '@backstage/frontend-defaults';
import { microsoftAuthApiRef } from '@backstage/core-plugin-api';
import { SignInPage } from '@backstage/core-components';
import { SignInPageBlueprint } from '@backstage/plugin-app-react';
import { createFrontendModule } from '@backstage/frontend-plugin-api';
~~~

Tạo SignInPage extension:

~~~tsx
const signInPage = SignInPageBlueprint.make({
  params: {
    loader: async () => props => (
      <SignInPage
        {...props}
        provider={{
          id: 'microsoft-auth-provider',
          title: 'Microsoft Entra ID',
          message: 'Đăng nhập bằng tài khoản tổ chức',
          apiRef: microsoftAuthApiRef,
        }}
      />
    ),
  },
});
~~~

Đăng ký extension trong **createApp**, giữ lại các feature hiện có của ứng dụng:

~~~tsx
export default createApp({
  features: [
    catalogPlugin,
    navModule,
    createFrontendModule({
      pluginId: 'app',
      extensions: [signInPage],
    }),
  ],
});
~~~

**catalogPlugin** và **navModule** ở đây là các feature hiện có của ứng dụng; không thay thế hoặc xóa các feature khác chỉ để thêm sign-in page. Nếu dự án vẫn dùng frontend system cũ, cách khai báo SignInPage sẽ khác; hãy dùng hướng dẫn tương ứng với cấu trúc ứng dụng đang chạy.

Sau khi cấu hình, trang đăng nhập phải hiển thị lựa chọn **Microsoft Entra ID**. Khi người dùng chọn, trình duyệt chuyển sang Entra ID, hoàn tất xác thực và quay về callback của Backstage.

## 7. Tạo User và Group entity trong Software Catalog

### 7.1. Khai báo Group

Trong ví dụ local, tạo file **examples/org.yaml**:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Group
metadata:
  name: developers
  description: Kỹ sư phát triển phần mềm
spec:
  type: team
  children: []
---
apiVersion: backstage.io/v1alpha1
kind: Group
metadata:
  name: platform-admins
  description: Quản trị viên nền tảng Backstage
spec:
  type: team
  children: []
~~~

### 7.2. Khai báo hai User

Thêm hai User entity vào cùng file. Thay các giá trị Object ID bằng ID thật của tài khoản test trong tenant:

~~~yaml
---
apiVersion: backstage.io/v1alpha1
kind: User
metadata:
  name: dev-alex
  annotations:
    graph.microsoft.com/user-id: "<ENTRA_OBJECT_ID_DEV_ALEX>"
spec:
  profile:
    displayName: Alex Developer
    email: dev.alex@company.example
  memberOf:
    - developers
---
apiVersion: backstage.io/v1alpha1
kind: User
metadata:
  name: admin-sam
  annotations:
    graph.microsoft.com/user-id: "<ENTRA_OBJECT_ID_ADMIN_SAM>"
spec:
  profile:
    displayName: Sam Platform Admin
    email: admin.sam@company.example
  memberOf:
    - platform-admins
~~~

**spec.memberOf** khai báo các Group mà User trực tiếp thuộc về. Khi resolver tìm được User, Backstage có thể dùng quan hệ membership để tạo ownership references cho danh tính đã đăng nhập. Policy ở phần tiếp theo sẽ kiểm tra các entity reference đầy đủ như **group:default/developers**.

Trong bài lab, hãy gán thành viên trực tiếp vào hai nhóm. Resolver mặc định lấy các Group mà User có quan hệ **memberOf** trực tiếp; nếu tổ chức dùng nhóm lồng nhau, cần cấu hình nguồn đồng bộ hoặc custom resolver để đưa membership bắc cầu vào identity claims.

Không đưa người dùng vào nhóm quyền cao bằng cách sửa file tùy ý trong production. Membership phải đến từ nguồn tổ chức được quản trị và có audit.

### 7.3. Nạp file tổ chức vào Catalog

Nếu dùng file local để thực hành, khai báo location trong **app-config.yaml**:

~~~yaml
catalog:
  rules:
    - allow: [Component, API, Location, User, Group]
  locations:
    - type: file
      target: ../../examples/org.yaml
~~~

Khi khai báo **catalog.rules**, danh sách mới thay thế danh sách mặc định. Vì vậy cần giữ các kind mặc định mà ứng dụng vẫn sử dụng, rồi bổ sung **User** và **Group**. Đường dẫn **target** phải được điều chỉnh theo vị trí thực tế của **app-config.yaml** trong repository.

Khởi động Backstage và kiểm tra Catalog có hai Group và hai User. Mở từng User để xác nhận quan hệ **memberOf** trỏ đúng Group. Nếu User chưa có membership, việc đăng nhập có thể thành công nhưng policy sẽ không nhận ra vai trò.

### 7.4. Đồng bộ từ Microsoft Graph trong môi trường tổ chức

Thay vì duy trì file YAML thủ công, có thể cài Org Entity Provider:

~~~bash
yarn --cwd packages/backend add @backstage/plugin-catalog-backend-module-msgraph
~~~

Đăng ký module:

~~~ts
backend.add(import('@backstage/plugin-catalog-backend'));
backend.add(import('@backstage/plugin-catalog-backend-module-msgraph'));
~~~

Cấu hình ví dụ để nhập hai nhóm thử nghiệm và thành viên của chúng:

~~~yaml
catalog:
  providers:
    microsoftGraphOrg:
      default:
        tenantId: ${AZURE_TENANT_ID}
        group:
          filter: >
            displayName eq 'Backstage Developers'
            or displayName eq 'Backstage Platform Admins'
        userGroupMember:
          filter: >
            displayName eq 'Backstage Developers'
            or displayName eq 'Backstage Platform Admins'
        schedule:
          frequency: PT1H
          timeout: PT50M
~~~

Org Entity Provider cần quyền Microsoft Graph phù hợp. Với App Registration dùng để đồng bộ, các quyền Application thường cần gồm **GroupMember.Read.All** và **User.Read.All**, cùng admin consent nếu tenant yêu cầu. Có thể dùng Managed Identity ở nền tảng hỗ trợ để tránh lưu client secret.

Sau lần đồng bộ đầu tiên, mở Catalog và xác minh:

- Hai Group được nhập với entity reference đúng.
- Hai User test đã được nhập.
- Mỗi User có quan hệ membership tới đúng Group.
- Annotation **graph.microsoft.com/user-id** của User khớp Object ID từ Entra ID.

Tên Group được provider chuyển thành entity name theo transformer của phiên bản đang dùng. Nếu tên được sinh khác **developers** hoặc **platform-admins**, hãy điều chỉnh policy theo entity reference thực tế hoặc chuẩn hóa tên bằng transformer. Không đoán tên group từ display name.

Với tenant lớn, cân nhắc incremental ingestion để tránh nạp toàn bộ danh bạ vào bộ nhớ mỗi lần đồng bộ. Hãy lọc phạm vi người dùng và nhóm cần thiết thay vì nhập mọi đối tượng nếu portal chỉ phục vụ một bộ phận.

## 8. Bật Permission Framework và tạo policy cho hai vai trò

### 8.1. Bật permission backend

Trong **app-config.yaml**, bật permission framework:

~~~yaml
permission:
  enabled: true
~~~

Đảm bảo backend đã đăng ký **@backstage/plugin-permission-backend**. Tạo custom permission policy module bằng lệnh:

~~~bash
yarn new --select permission-policy-module
~~~

Nếu Permission backend chưa được đăng ký, thêm vào **packages/backend/src/index.ts**:

~~~ts
backend.add(import('@backstage/plugin-permission-backend'));
~~~

Chọn module ID **custom** khi CLI hỏi. Đăng ký module policy do CLI tạo trong backend bằng đúng import path/package name được scaffold sinh ra; không tự đoán tên package. Dùng policy class do scaffold tạo ra và thay phần **handle** bằng logic của bài thực hành.

Nếu backend đang đăng ký **@backstage/plugin-permission-backend-module-allow-all-policy**, hãy gỡ module allow-all khi chuyển sang custom policy. Không để policy allow-all tiếp tục xử lý request thay cho policy mới.

### 8.2. Policy đọc Group membership

Trong file policy của module vừa tạo, dùng ví dụ sau. Các permission của Catalog được import từ alpha entrypoint; kiểm tra chúng có trong phiên bản Backstage của dự án trước khi build:

~~~ts
import { UserInfoService } from '@backstage/backend-plugin-api';
import {
  AuthorizeResult,
  isPermission,
} from '@backstage/plugin-permission-common';
import type { PolicyDecision } from '@backstage/plugin-permission-common';
import type {
  PermissionPolicy,
  PolicyQuery,
  PolicyQueryUser,
} from '@backstage/plugin-permission-node';
import {
  catalogEntityCreatePermission,
  catalogEntityDeletePermission,
  catalogEntityReadPermission,
} from '@backstage/plugin-catalog-common/alpha';

export class CustomPolicy implements PermissionPolicy {
  constructor(private readonly userInfo: UserInfoService) {}

  async handle(
    request: PolicyQuery,
    user?: PolicyQueryUser,
  ): Promise<PolicyDecision> {
    const ownershipEntityRefs = user
      ? (await this.userInfo.getUserInfo(user.credentials))
          .ownershipEntityRefs
      : [];

    const isDeveloper =
      ownershipEntityRefs.includes('group:default/developers');
    const isPlatformAdmin =
      ownershipEntityRefs.includes('group:default/platform-admins');

    if (isPermission(request.permission, catalogEntityReadPermission)) {
      return {
        result:
          isDeveloper || isPlatformAdmin
            ? AuthorizeResult.ALLOW
            : AuthorizeResult.DENY,
      };
    }

    if (isPermission(request.permission, catalogEntityCreatePermission)) {
      return {
        result:
          isDeveloper || isPlatformAdmin
            ? AuthorizeResult.ALLOW
            : AuthorizeResult.DENY,
      };
    }

    if (isPermission(request.permission, catalogEntityDeletePermission)) {
      return {
        result: isPlatformAdmin
          ? AuthorizeResult.ALLOW
          : AuthorizeResult.DENY,
      };
    }

    return { result: AuthorizeResult.DENY };
  }
}
~~~

Scaffold của permission policy module cung cấp **UserInfoService** cho policy class. **getUserInfo** trả về danh tính Backstage cùng **ownershipEntityRefs**, trong đó có User entity và các Group membership trực tiếp đã được resolver xác định.

Policy trên áp dụng ba quyết định:

- **catalogEntityReadPermission:** cả hai vai trò được đọc Catalog.
- **catalogEntityCreatePermission:** Developer và Platform Admin được tạo/đăng ký entity.
- **catalogEntityDeletePermission:** chỉ Platform Admin được xóa entity.

Các permission khác bị từ chối trong ví dụ để tránh vô tình mở quyền ngoài phạm vi bài lab. Khi triển khai thực tế, phải rà soát toàn bộ permission mà các plugin đang sử dụng, rồi bổ sung quyết định rõ ràng cho từng hành động cần thiết. Không sao chép một policy mẫu vào production mà chưa kiểm tra các plugin, API và workflow đang được bật.

### 8.3. Đảm bảo backend thực sự thực thi policy

Permission policy là nơi đưa ra quyết định; plugin backend phải tích hợp permission check để thực thi quyết định đó. Các plugin Backstage hỗ trợ Permission Framework sẽ ẩn hoặc vô hiệu hóa hành động tương ứng trên frontend và kiểm tra quyền ở backend.

Không tự viết logic chỉ ẩn nút trong React. Người dùng có thể gọi API trực tiếp. Kiểm thử phải xác nhận request bị từ chối ở backend khi tài khoản không có quyền.

## 9. Chạy bài lab và kiểm thử hai tài khoản

### 9.1. Kiểm tra cấu hình trước khi chạy

Chạy kiểm tra cấu hình từ thư mục gốc:

~~~bash
yarn backstage-cli config:check --strict
~~~

Xác nhận các biến môi trường đã có trong terminal hoặc môi trường chạy:

- **AZURE_CLIENT_ID**
- **AZURE_CLIENT_SECRET**
- **AZURE_TENANT_ID**

Khởi động Backstage:

~~~bash
yarn start
~~~

Nếu thay đổi auth provider config, khởi động lại backend vì cấu hình provider không được hot reload. Mở **http://localhost:3000** và kiểm tra trang đăng nhập.

### 9.2. Kiểm thử Developer

1. Đăng xuất khỏi Backstage.
2. Đăng nhập bằng **dev.alex@company.example** qua Microsoft Entra ID.
3. Xác nhận trang đăng nhập quay về Backstage và Catalog nhận đúng User **user:default/dev-alex**.
4. Kiểm tra membership có **group:default/developers**.
5. Mở Software Catalog và xác nhận có thể xem entity.
6. Thử đăng ký một entity thử nghiệm nếu workflow Catalog Import được bật.
7. Thử xóa một entity thử nghiệm được phép dùng để kiểm tra.
8. Xác nhận thao tác xóa bị từ chối.

### 9.3. Kiểm thử Platform Admin

1. Đăng xuất hoàn toàn khỏi tài khoản Developer.
2. Đăng nhập bằng **admin.sam@company.example**.
3. Xác nhận Backstage nhận đúng User **user:default/admin-sam**.
4. Kiểm tra membership có **group:default/platform-admins**.
5. Xác nhận có thể xem và tạo/đăng ký entity.
6. Thực hiện xóa một entity thử nghiệm được phép xóa.
7. Xác nhận thao tác xóa thành công.

Dùng entity thử nghiệm có thể phục hồi và không ảnh hưởng tài nguyên production. Nếu entity được quản lý bởi một Location hoặc provider tự động, xóa trực tiếp có thể khiến entity xuất hiện trở lại ở lần đồng bộ sau. Chọn một entity test phù hợp với cách Catalog đang ingest dữ liệu.

### 9.4. Ma trận kết quả mong đợi

| Hành động | Developer | Platform Admin |
|---|---|---|
| Đăng nhập bằng Entra ID | Cho phép | Cho phép |
| Xem Software Catalog | Cho phép | Cho phép |
| Tạo/đăng ký entity | Cho phép | Cho phép |
| Xóa entity thử nghiệm | Từ chối | Cho phép |
| Gọi trực tiếp API xóa entity | Từ chối | Cho phép nếu entity đủ điều kiện |

### 9.5. Kiểm tra tài khoản ngoài nhóm

Dùng một tài khoản test khác trong tenant nhưng chưa có User entity được ánh xạ vào Catalog. Với resolver **userIdMatchingUserEntityAnnotation**, Backstage không tìm được User entity tương ứng và phải từ chối tạo Backstage identity. Kiểm tra log backend và thông báo đăng nhập để xác nhận lỗi nằm ở bước resolve identity, không phải lỗi mật khẩu hoặc kết nối Entra ID.

## 10. Kiểm tra bằng chứng ở frontend và backend

Không chỉ dựa vào việc nút thao tác có xuất hiện hay không. Với mỗi tài khoản, ghi lại:

- Email hoặc danh tính test đã đăng nhập.
- Entity reference của User trong Catalog.
- Group membership trực tiếp của User.
- Permission được yêu cầu.
- Kết quả ALLOW hoặc DENY.
- HTTP status hoặc thông báo mà giao diện nhận được.

Với Developer, thử thao tác xóa từ giao diện và gọi API backend bằng phiên đăng nhập của chính tài khoản đó. Kết quả mong đợi là backend từ chối thao tác. Với Platform Admin, dùng cùng entity thử nghiệm và xác nhận backend cho phép hành động.

Nếu policy đã trả DENY nhưng giao diện vẫn hiển thị nút, kiểm tra plugin frontend có dùng Permission Framework cho hành động đó hay không. Nếu giao diện ẩn nút nhưng API vẫn thực hiện được, plugin backend có thể chưa kiểm tra permission hoặc endpoint đang dùng không được bảo vệ. Cần sửa phần enforcement ở backend.

## 11. Xử lý lỗi thường gặp

| Hiện tượng | Nguyên nhân thường gặp | Cách kiểm tra |
|---|---|---|
| provider is not configured to support sign-in | Thiếu signIn.resolvers, sai tên provider hoặc sai cấu trúc YAML | Kiểm tra auth.providers.microsoft.development.signIn.resolvers và chạy config check |
| Entra ID báo redirect URI không khớp | Callback trong App Registration khác URL backend thực tế | So sánh URI đầy đủ, scheme, host, port và path /api/auth/microsoft/handler/frame |
| Failed to sign-in, unable to resolve user identity | Không có User entity khớp Object ID hoặc annotation sai | Kiểm tra graph.microsoft.com/user-id và Catalog entity |
| User đăng nhập được nhưng không có quyền Admin | Group chưa được đồng bộ hoặc memberOf không chứa đúng Group | Kiểm tra entity relations và ownershipEntityRefs |
| Mọi người đều bị từ chối | Group reference trong policy khác tên entity thực tế hoặc policy chưa được đăng ký | Kiểm tra entity ref dạng group:default/<name> và backend startup |
| Developer vẫn xóa được entity | Permission policy chưa được gắn vào backend hoặc plugin không enforce permission | Kiểm tra permission backend, allow-all policy và request trực tiếp tới API |
| Microsoft Graph không nhập dữ liệu | Thiếu Application permission, admin consent, outbound access hoặc filter sai | Kiểm tra GroupMember.Read.All, User.Read.All, Graph logs và OData filter |
| Thay đổi nhóm chưa có hiệu lực | Catalog chưa đồng bộ hoặc phiên đăng nhập đang giữ identity cũ | Chờ lịch sync, kiểm tra membership rồi đăng xuất/đăng nhập lại |

Nếu email của người dùng thay đổi, resolver dựa trên Object ID vẫn có thể ánh xạ tới cùng User entity miễn annotation giữ nguyên. Nếu tổ chức đổi Object ID do xóa và tạo lại tài khoản, cần cập nhật nguồn Catalog theo quy trình onboarding/offboarding.

## 12. Bảo vệ cấu hình khi đưa vào production

- Chỉ cho phép tenant và tài khoản được tổ chức phê duyệt đăng nhập.
- Dùng một resolver rõ ràng cho provider sign-in; tránh các resolver chồng lấn có thể ánh xạ nhiều tài khoản ngoài ý muốn.
- Ưu tiên định danh bất biến như Entra Object ID thay vì email hoặc display name có thể đổi.
- Đồng bộ User và Group từ nguồn tổ chức có thẩm quyền; không cho người dùng tự cấp membership của chính họ.
- Lưu client secret trong secret manager, giới hạn quyền và có kế hoạch xoay vòng.
- Dùng Managed Identity hoặc certificate cho Microsoft Graph sync khi nền tảng hỗ trợ.
- Tách App Registration/identity dùng cho đăng nhập người dùng (delegated permissions) khỏi identity dùng để đồng bộ danh bạ (Application permissions) nếu quy trình vận hành cho phép.
- Chỉ cấp quyền Graph cần thiết và lọc đúng nhóm/người dùng portal cần.
- Bật Permission Framework và bảo đảm plugin backend thực thi permission.
- Rà soát các plugin khác như Software Templates, TechDocs, Kubernetes và plugin nội bộ; chúng có thể có permission riêng.
- Không dùng guest sign-in hoặc allow-all policy trong production nếu portal yêu cầu xác thực và phân quyền theo tổ chức.
- Theo dõi đăng nhập thất bại, thay đổi membership, policy denial và thao tác quản trị nhạy cảm.

**Authentication không thay thế Authorization.** Entra ID xác nhận người dùng sở hữu tài khoản tổ chức; Catalog xác định User và Group; Permission Framework quyết định người đó được phép làm gì trong từng plugin. Ba phần phải được kiểm thử cùng nhau trước khi mở portal cho toàn bộ nhân viên.

## 13. Tiêu chí hoàn thành

Bài thực hành đạt khi:

- Microsoft Entra ID chuyển hướng tới Backstage và callback hoạt động.
- Backstage ánh xạ đúng hai tài khoản test vào hai User entity riêng biệt.
- User entity có membership tới đúng Group.
- Permission policy nhận đúng ownership references từ danh tính đăng nhập.
- Developer đọc/tạo được nhưng không xóa được entity thử nghiệm.
- Platform Admin đọc/tạo/xóa được entity thử nghiệm.
- Tài khoản không có User mapping không được cấp danh tính Backstage.
- Request bị từ chối ở backend khi người dùng không đủ quyền, kể cả khi gọi API trực tiếp.
- Không có secret hoặc thông tin định danh nhạy cảm bị commit vào repository.

Khi hoàn tất, lưu lại ảnh chụp hoặc release record của hai phiên kiểm thử, entity reference, Group membership và kết quả ALLOW/DENY. Đây là bằng chứng cho thấy đăng nhập tổ chức, ánh xạ danh tính và phân quyền hai vai trò đang hoạt động như thiết kế.

## 14. Tài liệu tham khảo

- [Microsoft Azure Authentication Provider](https://backstage.io/docs/auth/microsoft/provider/)
- [Sign-in Identities and Resolvers](https://backstage.io/docs/auth/identity-resolver/)
- [Microsoft Entra Tenant Data](https://backstage.io/docs/integrations/azure/org/)
- [Permission Framework: Getting Started](https://backstage.io/docs/permissions/getting-started/)
- [Writing a Permission Policy](https://backstage.io/docs/permissions/writing-a-policy/)
