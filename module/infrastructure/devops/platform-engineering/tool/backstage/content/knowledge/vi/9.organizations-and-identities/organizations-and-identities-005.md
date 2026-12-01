# Ánh xạ danh tính đăng nhập tới entity reference chuẩn trong Backstage

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích vì sao xác thực thành công với một Identity Provider chưa đủ để xác định người dùng trong Backstage.
2. Phân biệt **danh tính bên ngoài**, **User entity**, **userEntityRef** và **ownershipEntityRefs**.
3. Mô tả cách sign-in resolver ánh xạ hồ sơ đăng nhập sang một entity reference chuẩn có dạng `user:namespace/name`.
4. Thiết kế metadata User và Group trong Software Catalog để liên kết tài khoản, hồ sơ và membership.
5. Chọn resolver dựa trên định danh ổn định, xử lý trường hợp thiếu hoặc trùng dữ liệu và tránh ánh xạ nhầm tài khoản.
6. Hiểu cách identity và ownership claims được dùng trong permission policies, plugin, Software Templates và trải nghiệm portal.

> **Ngữ cảnh DEVOPS_BACKSTAGE:** Portal kết hợp Software Catalog, metadata sở hữu, Software Templates và TechDocs thành trải nghiệm tự phục vụ; đồng thời tích hợp công cụ DevOps, quản lý danh tính và triển khai an toàn. Ánh xạ danh tính chính xác giúp Backstage nhận biết ai đang đăng nhập, thuộc nhóm nào và có thể được xét quyền trên tài nguyên nào.

## 1. Vì sao cần ánh xạ danh tính?

Một người có thể đăng nhập qua GitHub, Microsoft Entra ID, Google, Okta hoặc một hệ thống SSO nội bộ. Mỗi nhà cung cấp có cách biểu diễn người dùng riêng:

- GitHub có user ID và username.
- OIDC provider thường trả về issuer và subject (`iss`, `sub`), cùng các claim như email, name hoặc groups.
- SAML/SSO có thể trả về NameID, employee ID, email và các thuộc tính tổ chức.
- Identity proxy nội bộ có thể cung cấp username hoặc một mã nhân viên.

Backstage cần một danh tính thống nhất để liên kết người dùng với User entity trong Software Catalog, nhóm sở hữu service và chính sách quyền của portal. Vì vậy, sau khi nhà cung cấp xác thực người dùng, Backstage cần **ánh xạ identity bên ngoài sang một entity reference nội bộ**.

Luồng tổng quát:

```mermaid
flowchart TD
    U[Người dùng] --> IDP[Identity Provider / SSO]
    IDP --> PROFILE[Hồ sơ và định danh bên ngoài]
    PROFILE --> RESOLVER[Backstage sign-in resolver]
    RESOLVER --> MATCH[Tra cứu User entity trong Catalog]
    MATCH --> USERREF[userEntityRef chuẩn]
    MATCH --> GROUPS[Membership và ownership refs]
    USERREF --> TOKEN[Backstage user identity]
    GROUPS --> TOKEN
    TOKEN --> PORTAL[Frontend và backend plugins]
    TOKEN --> POLICY[Permission policies]
```

Ví dụ, GitHub có thể xác thực tài khoản có username `jane-doe`, trong khi Catalog dùng User entity `user:default/jane.doe`. Resolver thực hiện phép nối giữa hai hệ thống và trả về identity của Backstage. Username bên ngoài không cần giống tên entity trong Catalog; điều quan trọng là quy tắc nối phải ổn định, duy nhất và được tổ chức kiểm soát.

**Xác thực (authentication)** trả lời “người này chứng minh danh tính với nhà cung cấp thành công chưa?”. **Ánh xạ danh tính (identity resolution)** trả lời “người đó tương ứng với User entity nào trong Backstage?”. **Ủy quyền (authorization)** trả lời “identity này có được phép thực hiện hành động cụ thể không?”. Đây là ba bước liên quan nhưng có trách nhiệm khác nhau.

## 2. Các thành phần của Backstage identity

Backstage user identity được hình thành từ hai phần quan trọng:

| Thành phần | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| `userEntityRef` | Entity reference duy nhất của người đang đăng nhập | `user:default/jane.doe` |
| `ownershipEntityRefs` | Tập entity reference đại diện cho người dùng và các nhóm/quyền sở hữu được xác nhận | `user:default/jane.doe`, `group:default/platform-engineering` |

### 2.1. userEntityRef

`userEntityRef` xác định một User duy nhất trong không gian tên của Catalog. Entity reference đầy đủ có dạng:

```text
<kind>:<namespace>/<name>
```

Ví dụ:

- `user:default/jane.doe`
- `user:engineering/alex.nguyen`
- `group:default/platform-engineering`

Với danh tính đăng nhập, `kind` thường là `user`. Namespace mặc định thường là `default`, nhưng tổ chức có thể dùng namespace khác nếu mô hình Catalog được thiết kế như vậy.

Luôn sử dụng **entity reference đầy đủ**. Các dạng rút gọn như `jane`, `user:jane` hoặc chỉ `platform-engineering` không thể hiện đầy đủ kind và namespace; chúng dễ gây mơ hồ khi có nhiều nhóm hoặc nhiều namespace.

User entity tương ứng được khuyến khích có mặt trong Catalog để lưu hồ sơ, quan hệ thành viên và thông tin phục vụ plugin. Tuy nhiên, một số resolver hoặc cách triển khai có thể cho phép phát hành identity ngay cả khi chưa có User entity; cách này cần kiểm soát bảo mật riêng và không nên xem là lựa chọn mặc định.

### 2.2. ownershipEntityRefs

`ownershipEntityRefs` là tập entity reference mà Backstage gắn với người dùng để biểu diễn ownership. Tập này thường chứa:

- Chính User entity của người đăng nhập.
- Các Group mà User là thành viên trực tiếp trong Catalog.
- Các entity bổ sung nếu tổ chức chủ động triển khai quy tắc ownership riêng.

Ví dụ:

```text
userEntityRef:
  user:default/jane.doe

ownershipEntityRefs:
  - user:default/jane.doe
  - group:default/platform-engineering
  - group:default/on-call
```

Nếu một Component có `spec.owner: group:default/platform-engineering`, identity của Jane có thể được xem là có ownership đối với Component đó thông qua group claim, tùy permission rule đang được áp dụng.

Ownership claim không nhất thiết chỉ dùng cho quan hệ `ownedBy`; một tổ chức có thể dùng claim tương tự cho các quy tắc như maintainer hoặc operator. Ý nghĩa cụ thể do permission policy và plugin xác định.

### 2.3. Identity token và khác biệt backend

Backstage token là JWT dùng để nhận diện người dùng trong hệ sinh thái Backstage.

- User entity reference được đặt trong claim `sub`.
- Ở hệ backend cũ, ownership references được đặt trong claim tùy chỉnh `ent`.
- Ở backend system mới, ownership information được cung cấp qua User Info API của auth backend và được truy cập bằng `UserInfoService`.

Vì vậy, không nên viết plugin mới giả định rằng mọi backend đều đọc trực tiếp `ent` từ JWT. Hãy sử dụng API/service phù hợp với backend system và phiên bản Backstage mà dự án đang triển khai.

Khi resolver gọi `ctx.issueToken`, Backstage chuẩn hóa entity reference trong `sub` và `ent` về dạng canonical; các giá trị trùng trong `ent` được loại bỏ. Nếu không truyền `ent`, mặc định ownership claim chứa chính `sub`.

## 3. User và Group entity trong Software Catalog

Identity resolver chỉ có thể ánh xạ đáng tin cậy khi tổ chức có mô hình User và Group rõ ràng, hoặc có một nguồn dữ liệu thay thế đã được kiểm chứng.

### 3.1. User entity

Ví dụ một User entity:

```yaml
apiVersion: backstage.io/v1alpha1
kind: User
metadata:
  name: jane.doe
  annotations:
    github.com/user-id: "12345678"
spec:
  profile:
    displayName: Jane Doe
    email: jane.doe@example.com
  memberOf:
    - group:default/platform-engineering
    - group:default/on-call
```

Các trường quan trọng:

- `metadata.name`: tên entity trong Catalog, dùng để hình thành `userEntityRef`.
- `metadata.annotations`: nơi lưu khóa ánh xạ tới hệ thống bên ngoài, ví dụ GitHub user ID hoặc mã định danh từ IdP.
- `spec.profile`: thông tin hiển thị như display name, email và ảnh đại diện.
- `spec.memberOf`: các Group mà User trực tiếp là thành viên.

`spec.memberOf` là danh sách membership trực tiếp; trường này phải tồn tại và có thể là danh sách rỗng. Không nên nhầm email hiển thị trong `spec.profile` với một khóa định danh bất biến. Email có thể thay đổi, có thể có alias hoặc có thể được tái sử dụng theo chính sách của hệ thống nguồn.

### 3.2. Group entity

Ví dụ Group:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Group
metadata:
  name: platform-engineering
spec:
  type: team
  profile:
    displayName: Platform Engineering
    email: platform@example.com
  children: []
```

Group có thể đại diện cho team, business unit hoặc một nhóm chức năng. `spec.children` mô tả các nhóm con trực tiếp và phải có mặt; `spec.members` có thể được dùng để khai báo User trực tiếp thuộc Group.

Tổ chức cần thống nhất cách quản lý membership. Ví dụ, nếu IdP là source of truth thì provider đồng bộ membership sang Catalog; không để người dùng tự khai báo nhóm trong hồ sơ đăng nhập mà không có bước xác minh.

### 3.3. Quan hệ membership

Backstage tạo các relation tương ứng từ descriptor:

| Khai báo | Relation được hình thành |
| --- | --- |
| User `spec.memberOf: group:default/platform-engineering` | User `memberOf` Group |
| Group `spec.members: [user:default/jane.doe]` | Group `hasMember` User |
| Group `spec.parent` / `spec.children` | Quan hệ phân cấp `childOf` / `parentOf` |

Thông thường, nên chọn một source of truth cho membership và cấu hình provider/descriptor nhất quán. Tránh để User và Group được đồng bộ từ hai nguồn khác nhau với dữ liệu thành viên xung đột.

## 4. Sign-in resolver: cầu nối giữa IdP và Catalog

### 4.1. Resolver làm gì?

Sign-in resolver là hàm được cấu hình cho một auth provider. Sau khi provider xác thực người dùng, resolver nhận kết quả đăng nhập cùng context chứa các hàm tra cứu User và phát hành token.

Resolver chịu trách nhiệm:

1. Đọc thông tin định danh đáng tin cậy từ kết quả đăng nhập.
2. Kiểm tra điều kiện để tài khoản được phép dùng portal.
3. Tìm đúng User entity trong Catalog hoặc hệ thống danh tính đã được phê duyệt.
4. Tạo `userEntityRef` chuẩn.
5. Tính `ownershipEntityRefs` từ User và membership.
6. Phát hành Backstage identity token.

Backstage không tự chọn một resolver mặc định phù hợp cho mọi tổ chức. Từ các phiên bản auth backend hiện hành, resolver sign-in phải được cấu hình tường minh. Điều này giúp tổ chức quyết định chính xác cách một tài khoản bên ngoài được gắn với User entity nội bộ.

### 4.2. Resolver khác profile transform

Hai extension point này thường bị nhầm:

| Thành phần | Trách nhiệm |
| --- | --- |
| Profile transform | Kiểm tra và chuyển đổi hồ sơ trả về từ IdP, ví dụ display name, email, ảnh đại diện |
| Sign-in resolver | Quyết định User entity nào tương ứng với tài khoản và phát hành Backstage identity |
| Permission policy | Quyết định identity có được phép thực hiện hành động cụ thể hay không |

Profile transform có thể chuẩn hóa profile để hiển thị và thực hiện validation. Tuy nhiên, việc đổi display name hoặc email trong profile không tự quyết định `userEntityRef`; công việc đó thuộc sign-in resolver.

### 4.3. Cấu hình provider và resolver

Ví dụ cấu hình GitHub provider:

```yaml
auth:
  environment: production
  providers:
    github:
      production:
        clientId: YOUR_GITHUB_CLIENT_ID
        clientSecret: YOUR_GITHUB_CLIENT_SECRET
        signIn:
          resolvers:
            - resolver: userIdMatchingUserEntityAnnotation
```

Cấu hình trên giả định backend đã cài GitHub auth provider module và frontend có sign-in page dùng GitHub provider. Secret thật phải được cấp từ secret manager hoặc environment variables theo quy trình triển khai.

Resolver `userIdMatchingUserEntityAnnotation` tìm User entity có annotation `github.com/user-id` trùng với GitHub user ID đã xác thực. Đây là cách ánh xạ tốt hơn việc dựa vào username, bởi GitHub username có thể thay đổi và sau đó có thể được người khác sử dụng.

### 4.4. Những resolver dựng sẵn thường gặp

Tùy auth provider, các resolver có sẵn có thể khác nhau:

| Resolver | Quy tắc nối | Khi nào phù hợp | Rủi ro cần xem xét |
| --- | --- | --- | --- |
| `userIdMatchingUserEntityAnnotation` | ID bất biến từ GitHub với annotation `github.com/user-id` | GitHub/GitHub Enterprise | Cần đồng bộ annotation chính xác |
| `emailMatchingUserEntityProfileEmail` | Email từ provider với `User.spec.profile.email` | Email được IdP xác minh và tổ chức kiểm soát | Email có thể thay đổi hoặc alias |
| `emailLocalPartMatchingUserEntityName` | Phần trước `@` của email với `metadata.name` | Quy ước username/email thống nhất | Có thể trùng giữa domain; nên giới hạn domain |
| `usernameMatchingUserEntityName` | Username bên ngoài với tên User entity | Chỉ khi username được bảo đảm ổn định | Username có thể đổi hoặc tái sử dụng; một số provider đã deprecated resolver này |

Nếu dùng email resolver, hãy bảo đảm provider chỉ cho phép đúng nhóm người dùng và email được xác minh hoặc cấp từ nguồn tổ chức đáng tin cậy. Việc Catalog có một User mang email giống email đăng nhập không chứng minh người đăng nhập sở hữu email đó.

Với resolver dựa trên local part, nên cấu hình `allowedDomains` để giới hạn domain được phép đăng nhập. Ví dụ:

```yaml
signIn:
  resolvers:
    - resolver: emailLocalPartMatchingUserEntityName
      allowedDomains:
        - example.com
```

Không dùng local part như `alex` làm khóa duy nhất nếu tổ chức có nhiều domain, contractor hoặc tài khoản có thể trùng tên.

## 5. Chọn khóa ánh xạ ổn định

### 5.1. Thứ tự ưu tiên khi chọn khóa

Khi thiết kế identity mapping, hãy ưu tiên:

1. **Subject/ID bất biến do IdP cấp:** ví dụ OIDC subject ổn định trong phạm vi issuer hoặc GitHub numeric user ID.
2. **Mã nhân viên/định danh tổ chức được quản lý:** chỉ dùng nếu hệ thống bảo đảm duy nhất, không tái sử dụng và có kiểm soát vòng đời.
3. **Email đã xác minh và được quản trị:** dùng khi provider đảm bảo email thuộc người đăng nhập và tổ chức có quy trình cập nhật alias/đổi địa chỉ.
4. **Username:** chỉ dùng nếu không thể có khóa tốt hơn và tổ chức bảo đảm không đổi, không tái sử dụng.

Một định danh bên ngoài có thể chỉ duy nhất trong phạm vi một issuer hoặc tenant. Với OIDC, nên xem cặp issuer và subject (`iss`, `sub`) như khóa trong phạm vi provider, thay vì giả định `sub` giống nhau giữa mọi nhà cung cấp.

### 5.2. Lưu khóa ngoài trong annotation

Ví dụ một User được ánh xạ từ hệ thống SSO nội bộ:

```yaml
apiVersion: backstage.io/v1alpha1
kind: User
metadata:
  name: alex.nguyen
  annotations:
    sso.example.com/subject-id: "00u8abc123xyz"
spec:
  profile:
    displayName: Alex Nguyen
    email: alex.nguyen@example.com
  memberOf:
    - group:default/platform-engineering
```

Annotation cần tuân theo quy ước tên của tổ chức, có namespace thuộc domain mà tổ chức kiểm soát và có tài liệu giải thích nguồn của giá trị. Không lưu access token, refresh token, password hoặc private key vào annotation.

### 5.3. Không ánh xạ theo tên hiển thị

Các giá trị sau không phù hợp làm khóa identity duy nhất:

- Display name như `Jane Doe`.
- Tên đầy đủ có dấu hoặc cách viết khác nhau giữa hệ thống.
- Email chưa xác minh.
- Username có thể đổi hoặc được tái sử dụng.
- Tên nhóm hiển thị như `Platform Team`.

Tên hiển thị có thể dùng để trình bày trong portal. Khóa ánh xạ cần dựa vào định danh có tính duy nhất và nguồn cấp có thẩm quyền.

## 6. Tùy chỉnh resolver khi quy tắc dựng sẵn không đủ

Nếu IdP trả về một khóa riêng và cần nối với annotation nội bộ, có thể viết custom sign-in resolver. Ví dụ dưới đây minh họa **phần logic callback**, không phải toàn bộ cấu hình provider/module.

```ts
import { stringifyEntityRef } from '@backstage/catalog-model';

// Pseudocode trong signInResolver của auth provider:
async function signInResolver(info, ctx) {
  // Lấy ID bất biến từ kết quả đã được provider xác thực.
  // Tên field cụ thể phụ thuộc provider và authenticator.
  const providerUserId = info.result.fullProfile.id;

  if (!providerUserId) {
    throw new Error('Identity provider did not return a stable user ID');
  }

  // Tìm đúng User trong Catalog bằng annotation đã được đồng bộ.
  const { entity } = await ctx.findCatalogUser({
    annotations: {
      'sso.example.com/subject-id': String(providerUserId),
    },
  });

  // Lấy ownership refs theo membership được Catalog xác nhận.
  const { ownershipEntityRefs } =
    await ctx.resolveOwnershipEntityRefs(entity);

  // Phát hành identity với entity reference chuẩn.
  return ctx.issueToken({
    claims: {
      sub: stringifyEntityRef(entity),
      ent: ownershipEntityRefs,
    },
  });
}
```

Các điểm cần hiểu:

- `info.result.fullProfile.id` chỉ là tên field minh họa; phải dùng field thực tế mà provider/authenticator trả về.
- `ctx.findCatalogUser` tra cứu User entity theo entity reference, annotation hoặc filter phù hợp.
- `ctx.resolveOwnershipEntityRefs` mặc định lấy chính User và các Group được nối qua quan hệ `memberOf` trực tiếp.
- `stringifyEntityRef` tạo entity reference đúng định dạng canonical.
- `ctx.issueToken` phát hành identity token cho Backstage.
- Nếu không tìm được User hoặc ID không hợp lệ, resolver nên từ chối đăng nhập và ghi nhận lỗi có thể điều tra; không tự tạo một identity đặc quyền từ chuỗi đầu vào tùy ý.

Khi cần toàn quyền kiểm soát ownership, có thể tính membership từ một nguồn đáng tin khác hoặc lọc các Group trước khi phát hành token. Khi đó cần bảo đảm các entity reference được tạo ra vẫn đầy đủ, hợp lệ và có quy tắc kiểm toán.

### 6.1. Membership trực tiếp và membership bắc cầu

Mặc định `ctx.resolveOwnershipEntityRefs` dựa trên User entity cùng các Group mà User có quan hệ `memberOf` trực tiếp. Nếu tổ chức có cấu trúc nhóm lồng nhau, ví dụ:

```text
user:default/jane.doe
  memberOf -> group:default/platform-engineering
  group:default/platform-engineering
    childOf -> group:default/engineering
```

Không nên mặc định rằng resolver sẽ tự thêm mọi nhóm cha vào ownership claims. Nếu policy cần membership bắc cầu, hãy thiết kế cách tính rõ ràng, có kiểm tra vòng lặp, giới hạn phạm vi và đối chiếu với source of truth. Có thể duy trì các membership hiệu lực đã được xác minh trong User entity hoặc triển khai logic resolver phù hợp.

## 7. Nhiều auth provider phải hội tụ về cùng một identity

Một Backstage instance có thể hỗ trợ nhiều phương thức đăng nhập, chẳng hạn GitHub và Microsoft Entra ID. Nếu một người có thể dùng cả hai phương thức, cả hai resolver cần trả về **cùng một `userEntityRef`**.

Ví dụ:

| Provider | Định danh ngoài | Annotation/User match | Kết quả |
| --- | --- | --- | --- |
| GitHub | ID `12345678` | `github.com/user-id: "12345678"` | `user:default/jane.doe` |
| Entra ID | Object ID `a1b2...` | `graph.microsoft.com/user-id: "a1b2..."` | `user:default/jane.doe` |
| OIDC SSO | Subject trong issuer công ty | `sso.example.com/subject-id` | `user:default/jane.doe` |

Các resolver cần được cấu hình có chủ đích. Nhiều resolver hoặc nhiều provider không được dùng như một chuỗi thử ngẫu nhiên nếu không có quy tắc rõ ràng. Nếu cho phép một người đăng nhập qua nhiều provider, hãy kiểm chứng rằng chúng không tạo ra hai User identity khác nhau và không thể bị lợi dụng để chiếm quyền tài khoản.

Một provider có thể khai báo nhiều resolver theo thứ tự; các resolver tiếp theo chỉ được thử khi resolver trước ném `NotFoundError`. Không nên dùng lỗi xác thực hoặc lỗi hệ thống làm tín hiệu fallback sang một identity khác.

## 8. Ownership claims không thay thế authorization

Đây là ranh giới quan trọng trong DEVOPS_BACKSTAGE.

`ownershipEntityRefs` giúp Backstage xác định người dùng có quan hệ với User/Group nào. Nhưng **có ownership claim không đồng nghĩa được tự động phép làm mọi việc**.

Ví dụ:

- Một User là thành viên `group:default/platform-engineering`.
- Component `payment-api` có `spec.owner: group:default/platform-engineering`.
- Portal có thể hiển thị rằng Jane thuộc nhóm sở hữu Component.
- Permission policy vẫn phải quyết định Jane có được unregister entity, chạy template, đọc dữ liệu nhạy cảm hoặc thực hiện hành động cụ thể hay không.
- Hệ thống CI/CD, Git và cloud vẫn cần áp dụng quyền riêng của chúng.

Trong backend system mới, permission policy có thể dùng `UserInfoService` để lấy `ownershipEntityRefs` từ credentials, rồi kết hợp với Catalog conditional rules như `isEntityOwner`.

Sơ đồ phân chia trách nhiệm:

```mermaid
flowchart LR
    IDP[IdP xác thực tài khoản] --> RES[Sign-in resolver]
    RES --> ID[Backstage identity]
    ID --> OWN[Ownership references]
    ID --> API[Backend request credentials]
    OWN --> POLICY[Permission policy]
    API --> POLICY
    POLICY -->|Allow / Deny / Conditional| ACTION[Plugin action]
    ACTION --> EXT[Git / CI / Cloud API]
    EXT --> EXTACL[Quyền riêng của hệ thống đích]
```

Không dùng `spec.owner` như cơ chế cấp quyền trực tiếp cho hệ thống runtime. Catalog ownership là metadata về trách nhiệm; authorization phải được thực thi ở permission framework và hệ thống đích.

## 9. Trường hợp không có User entity trong Catalog

Backstage có thể được cấu hình để sign in mà không yêu cầu User entity tồn tại trong Catalog, nhưng đây là quyết định có rủi ro.

Khi bỏ qua Catalog lookup:

- Resolver phải tự xác minh người đăng nhập thuộc phạm vi được phép.
- Cần có cách tạo `userEntityRef` ổn định.
- Cần xác định ownership claims từ một nguồn đáng tin; ít nhất thường bao gồm chính User.
- Các plugin cần User entity trong Catalog có thể không hoạt động như mong đợi.
- Permission policies có thể không nhận được ngữ cảnh Group như khi dùng User/Group entity.

Tùy chọn `dangerouslyAllowSignInWithoutUserInCatalog` có thể bỏ qua kiểm tra User tồn tại trong Catalog đối với một số resolver dựng sẵn. Tài liệu Backstage cảnh báo rằng bật tùy chọn này trong production có thể cho phép người dùng chưa được onboard đăng nhập và khiến permission behavior không như mong đợi. Không bật chỉ để che lỗi thiếu User/Group; hãy sửa nguồn danh tính hoặc triển khai resolver có kiểm soát.

Provider Guest là công cụ thuận tiện cho phát triển local, nơi mọi người có thể dùng chung một identity guest. Nó không phù hợp để làm cơ chế định danh người dùng production.

## 10. Vòng đời identity và đồng bộ tổ chức

Ánh xạ đúng lúc đăng nhập mới chỉ là một phần. Dữ liệu User và Group phải theo kịp thay đổi tổ chức:

| Sự kiện | Cập nhật cần thực hiện | Ảnh hưởng nếu bỏ sót |
| --- | --- | --- |
| Nhân viên mới | Tạo User entity, đồng bộ ID và membership trước khi cấp quyền | Resolver không tìm thấy User |
| Nhân viên đổi tên/email | Cập nhật profile, giữ khóa định danh ổn định | Email-based resolver có thể không còn match |
| Nhân viên chuyển nhóm | Cập nhật `spec.memberOf` từ source of truth | Ownership claims cũ có thể tiếp tục xuất hiện sau khi token được cấp lại |
| Nhân viên rời công ty | Thu hồi tài khoản ở IdP, bỏ membership, xử lý session và User entity theo chính sách | Tài khoản cũ có thể còn khả năng truy cập |
| Nhóm đổi tên | Giữ hoặc migrate entity reference theo kế hoạch | Component owner và membership có thể bị đứt |
| Provider đồng bộ lỗi | Cảnh báo và khôi phục pipeline | User/Group dữ liệu cũ kéo dài |

Backstage auth backend có thể kiểm tra sự tồn tại của User entity khi refresh token. Khi User bị xóa khỏi Catalog, refresh có thể bị từ chối và session bị thu hồi theo cấu hình mặc định. Tuy nhiên, token đã phát hành trước đó vẫn có thể còn hiệu lực cho tới khi hết hạn; thời gian sống token và cơ chế revoke cần được cân nhắc trong thiết kế vòng đời.

Đối với nhân sự rời tổ chức, nên thu hồi quyền ở IdP, vô hiệu hóa session theo cơ chế auth, cập nhật membership và kiểm tra các service credential/offline access liên quan. Xóa User khỏi Catalog không thay thế toàn bộ quy trình deprovisioning.

## 11. Chẩn đoán lỗi identity mapping

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Provider đăng nhập thành công nhưng báo không resolve được user | Không có resolver hoặc resolver không tìm thấy User | Kiểm tra `auth.providers.*.signIn.resolvers` và User entity |
| Báo provider chưa cấu hình sign-in | Provider chỉ bật access delegation hoặc thiếu resolver | Kiểm tra cấu hình sign-in của provider |
| Resolver email không tìm thấy User | Email trong IdP khác `spec.profile.email`, alias hoặc chưa đồng bộ | So sánh email đã xác minh với User entity |
| Hai người đăng nhập vào cùng User | Mapping theo local part/display name bị trùng | Kiểm tra khóa duy nhất và annotation |
| Một người có hai User identity | Các provider dùng resolver khác nhau | Đảm bảo các provider cùng ánh xạ tới một User entity |
| Username đổi làm đăng nhập thất bại | Resolver dùng username có thể thay đổi | Chuyển sang ID bất biến và đồng bộ annotation |
| User đăng nhập được nhưng không thấy service của team | Group membership không có hoặc chưa được đồng bộ | Kiểm tra `spec.memberOf`, Group entity và ownership claims |
| Permission không phản ánh membership | Token/session chưa được refresh hoặc policy không dùng ownership refs | Kiểm tra `UserInfoService`, policy và vòng đời token |
| User bị từ chối dù đã có Catalog entity | Annotation sai, namespace sai hoặc provider ID khác | Kiểm tra full entity ref và annotation match |
| Resolver fallback sang tài khoản khác ngoài ý muốn | Nhiều resolver/provider không được thiết kế rõ | Kiểm tra thứ tự resolver và điều kiện `NotFoundError` |

Khi xử lý lỗi, lần theo thứ tự:

1. Provider đã xác thực được tài khoản chưa?
2. Kết quả provider có định danh ổn định nào?
3. Resolver đang được cấu hình và chạy là resolver nào?
4. Catalog có đúng User entity và annotation không?
5. Resolver phát hành `sub` nào?
6. Ownership refs chứa User/Group nào?
7. Permission policy có dùng các claims đó đúng cách không?

## 12. Bài thực hành: ánh xạ SSO và GitHub về một User entity

**Bối cảnh:** Công ty có hai cách đăng nhập vào developer portal: GitHub cho nhóm phát triển và SSO nội bộ cho nhân viên. Một số người có thể dùng cả hai. Catalog đã đồng bộ User và Group từ directory nội bộ.

**Nhiệm vụ:**

1. Chọn một User entity chuẩn cho Jane Doe và xác định `userEntityRef`.
2. Viết User descriptor có `spec.profile`, `spec.memberOf` và annotation cho ID GitHub bất biến cùng subject ID SSO.
3. Viết Group descriptor cho `platform-engineering` và thể hiện membership trực tiếp.
4. Chọn resolver phù hợp cho GitHub và SSO; giải thích vì sao không dùng display name hoặc email chưa xác minh.
5. Mô tả kết quả `userEntityRef` và `ownershipEntityRefs` sau khi Jane đăng nhập qua từng provider.
6. Nếu Jane chuyển sang nhóm `developer-experience`, xác định dữ liệu nào phải được cập nhật và khi nào identity mới phản ánh membership mới.
7. Thiết kế một permission policy chỉ cho phép owner của Component thực hiện thao tác unregister; giải thích vai trò `UserInfoService`.
8. Giả lập các tình huống: annotation thiếu, hai User trùng email, provider trả email chưa verified, Group chưa được đồng bộ và User bị xóa khỏi Catalog.
9. Đề xuất quy trình deprovisioning khi Jane rời công ty.

Mẫu ghi chép:

```markdown
# Identity mapping design

Canonical User:
- Entity ref: ...
- Catalog source of truth: ...
- Stable external identifiers: ...

| Provider | External key | Resolver | Matched User entity |
| --- | --- | --- | --- |
| GitHub | ... | ... | ... |
| SSO / OIDC | ... | ... | ... |

Catalog membership:
- Direct groups: ...
- Ownership refs: ...
- Group sync source: ...

Authorization:
- Permission: ...
- Ownership rule: ...
- UserInfoService: ...
- Target system permissions: ...

Lifecycle:
- New user onboarding: ...
- Group change: ...
- Provider/account deprovisioning: ...
- Session/token revocation: ...
```

### Tiêu chí tự đánh giá

- Mọi provider của cùng một người trả về cùng một User entity reference.
- Entity reference có đủ kind, namespace và name.
- Khóa nối dựa trên định danh ổn định hoặc email được xác minh.
- User và Group metadata có nguồn cập nhật rõ ràng.
- Membership trực tiếp và bắc cầu được phân biệt.
- Ownership claims không bị nhầm với quyền truy cập thực tế.
- Có xử lý rõ ràng khi User không tồn tại, dữ liệu trùng hoặc nhân viên rời tổ chức.

## 13. Kết nối với các năng lực DEVOPS_BACKSTAGE

Identity mapping là nền tảng cho các trải nghiệm tự phục vụ:

- **Software Catalog:** xác định User, Group và các nhóm sở hữu Component.
- **Software Templates:** biết ai đang khởi tạo service, lấy thông tin người dùng và giới hạn nhóm được phép chạy template.
- **TechDocs:** áp dụng quyền xem tài liệu hoặc tài nguyên liên quan nếu hệ thống triển khai có chính sách tương ứng.
- **Plugin DevOps:** xác định người dùng đang yêu cầu thao tác, truyền danh tính phù hợp tới backend và áp dụng quyền.
- **Permission framework:** dùng ownership references để đánh giá điều kiện trên entity.
- **Vận hành an toàn:** thu hồi tài khoản, cập nhật membership và kiểm soát session khi nhân sự thay đổi.

Khi thiết kế identity, hãy coi User entity reference là định danh nội bộ ổn định của người dùng trong Backstage; coi external ID là khóa nối tới IdP; coi ownership references là tập quan hệ đã được xác minh; và coi permission policy là nơi quyết định hành động được phép.

## Tài liệu tham khảo

Tài liệu chính thức của Backstage:

- [Sign-in Identities and Resolvers](https://backstage.io/docs/auth/identity-resolver/): mô hình identity, resolver dựng sẵn, custom resolver và ownership resolution.
- [Authentication in Backstage](https://backstage.io/docs/auth/): cấu hình auth provider, sign-in page và access delegation.
- [GitHub Authentication Provider](https://backstage.io/docs/auth/github/provider/): GitHub provider và resolver dựa trên immutable user ID.
- [Descriptor Format of Catalog Entities](https://backstage.io/docs/features/software-catalog/descriptor-format/): User, Group, profile và membership fields.
- [Writing a Permission Policy](https://backstage.io/docs/permissions/writing-a-policy/): dùng `UserInfoService` và ownership claims trong permission policy.
- [Troubleshooting Auth](https://backstage.io/docs/auth/troubleshooting/): các lỗi provider và sign-in resolver thường gặp.
