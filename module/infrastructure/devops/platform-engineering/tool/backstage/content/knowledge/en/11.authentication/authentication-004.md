# Chọn sign-in resolver và kiểm tra ánh xạ User entity

## Mục tiêu học tập

Sau bài học thuộc chương **Xác thực** của **DEVOPS_BACKSTAGE**, bạn có thể:

1. Giải thích vì sao Backstage cần sign-in resolver dù người dùng đã đăng nhập thành công với GitHub, Microsoft, Google hoặc OIDC.
2. Phân biệt xác thực ở Identity Provider, ánh xạ danh tính sang User entity và quyền sở hữu (ownership references) trong Backstage.
3. Chọn resolver theo dữ liệu định danh đáng tin cậy: immutable provider ID, email đã xác minh hoặc quy tắc riêng của tổ chức.
4. Cấu hình resolver trong đúng provider/environment và kiểm tra User entity tương ứng trong Software Catalog.
5. Viết custom resolver khi resolver dựng sẵn không đáp ứng yêu cầu, đồng thời tạo subject và ownership claims đúng chuẩn.
6. Kiểm thử trường hợp đăng nhập hợp lệ, User không tồn tại, email thiếu/không tin cậy, nhiều provider và membership sai.
7. Nhận diện những cấu hình có thể mở nhầm quyền truy cập, đặc biệt là guest sign-in, email matching thiếu kiểm soát và bỏ qua Catalog User.

## 1. Vì sao cần sign-in resolver?

Một người có thể đăng nhập thành công với GitHub hoặc Microsoft nhưng Backstage vẫn chưa biết nên nhận diện người đó là User nào trong hệ thống của mình.

Ví dụ, GitHub xác thực tài khoản có ID 12345678 và username mai-nguyen. Trong Software Catalog, tổ chức lại quản lý người đó bằng entity:

~~~text
user:default/mai
~~~

Backstage cần một quy tắc ánh xạ từ danh tính do GitHub trả về sang entity reference này. Quy tắc đó là **sign-in resolver**.

Luồng cơ bản:

~~~mermaid
flowchart TD
    U["Người dùng"] --> IDP["Identity Provider<br/>GitHub / Microsoft / OIDC"]
    IDP --> AUTH["Backstage Auth Provider<br/>Xác minh đăng nhập"]
    AUTH --> RES["Sign-in Resolver<br/>Ánh xạ danh tính"]
    RES --> CAT["Software Catalog<br/>Tìm User entity"]
    CAT --> TOKEN["Backstage Identity<br/>User ref + ownership refs"]
    TOKEN --> APP["Backstage App và plugins"]
~~~

Có ba việc khác nhau:

- **Authentication:** Identity Provider xác minh người dùng kiểm soát tài khoản hoặc phiên đăng nhập.
- **Identity mapping:** sign-in resolver quyết định người vừa xác thực tương ứng với User nào trong Backstage.
- **Authorization:** permission framework và backend/API quyết định người đó được phép thực hiện hành động nào.

Một resolver đúng giúp Backstage nhận diện người dùng nhất quán. Nó không tự cấp quyền quản trị, quyền deploy hoặc quyền truy cập Git repository.

### 1.1. Auth provider chưa đồng nghĩa với sign-in provider

Auth provider có thể được dùng để **access delegation**: Backstage lấy quyền truy cập dịch vụ bên ngoài thay mặt người dùng, ví dụ lấy token để truy cập GitHub hoặc kích hoạt CI. Mục đích này khác với việc cho người dùng đăng nhập vào Backstage.

Để dùng provider cho sign-in, cần bật luồng sign-in và cấu hình resolver. Backstage không tự chọn resolver mặc định cho mọi provider. Đây là quyết định có ảnh hưởng đến danh tính và quyền truy cập, nên phải được cấu hình rõ ràng.

### 1.2. Vai trò của Software Catalog

Catalog có thể lưu hồ sơ User, ví dụ:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: User
metadata:
  namespace: default
  name: mai
  annotations:
    github.com/user-id: '12345678'
spec:
  profile:
    displayName: Mai Nguyen
    email: mai@example.com
  memberOf:
    - group:default/payments
~~~

Resolver GitHub có thể tìm User theo annotation github.com/user-id. Khi tìm thấy, Backstage có thể dùng User entity và membership để tạo ownership references.

Vì vậy, nếu tổ chức đã đồng bộ User/Group từ GitHub Organization, Microsoft Entra ID, LDAP hoặc một nguồn HR, hãy xác định khóa định danh chung giữa nguồn đó và Auth Provider trước khi bật sign-in.

## 2. Backstage identity gồm những gì?

Một Backstage identity có hai phần chính:

1. **User entity reference:** định danh người dùng trong Backstage, ví dụ user:default/mai.
2. **Ownership references:** danh sách entity references mà người dùng được xem là có quan hệ sở hữu, ví dụ user:default/mai và group:default/payments.

Ví dụ:

~~~text
User reference:
  user:default/mai

Ownership references:
  user:default/mai
  group:default/payments
  group:default/oncall
~~~

Một Component có owner là group:default/payments có thể được Backstage nhận diện là thuộc phạm vi ownership của Mai nếu token của Mai chứa ownership reference đó.

### 2.1. Subject và ownership claims

Trong Backstage token:

- User entity reference nằm trong claim sub.
- Ở backend system cũ, ownership references được biểu diễn bằng claim ent trong JWT.
- Ở backend system mới, ownership information được cung cấp qua user info API của auth backend.

Các reference nên dùng dạng đầy đủ gồm kind, namespace và name. Ví dụ user:default/mai và group:default/payments. Tránh chỉ truyền mai hoặc user:mai vì cách viết rút gọn có thể gây nhầm namespace hoặc kind.

Backstage chuẩn hóa entity reference khi phát token và loại bỏ các ownership reference trùng lặp. Nếu custom resolver không cung cấp ent, mặc định ownership chỉ gồm subject.

### 2.2. User entity có bắt buộc phải tồn tại trong Catalog không?

Không phải mọi resolver đều bắt buộc User entity phải tồn tại. Tuy nhiên, Backstage khuyến khích có entity tương ứng trong Catalog vì:

- Có thể lưu profile và metadata tổ chức.
- Có thể liên kết User với Group.
- Có thể dùng ownership references dựa trên membership.
- Một số plugin cần User entity để hiển thị thông tin hoặc thực hiện chức năng.

Các resolver dựng sẵn thường tìm User entity trong Catalog. Nếu không có kết quả, đăng nhập có thể thất bại với lỗi User not found hoặc unable to resolve user identity.

Một custom resolver có thể phát token mà không tra Catalog, nhưng khi đó tổ chức phải tự kiểm tra người được phép đăng nhập và xác định ownership claims. Đây không nên là cách bỏ qua onboarding mà không có chính sách thay thế.

## 3. Các resolver dựng sẵn và cách chọn

Resolver phù hợp phụ thuộc dữ liệu mà Auth Provider cung cấp và cách tổ chức định danh User trong Catalog.

### 3.1. So sánh các chiến lược ánh xạ

| Chiến lược | Dữ liệu so khớp | Ưu điểm | Rủi ro/giới hạn |
| --- | --- | --- | --- |
| Provider immutable ID | ID ổn định của tài khoản bên ngoài với annotation trên User | Tránh đổi username/email làm đổi danh tính | Phải đồng bộ ID vào Catalog |
| Email đầy đủ | Email từ provider với spec.profile.email | Dễ hiểu, dễ triển khai | Email phải authoritative, đã xác minh hoặc được cấp từ nguồn tin cậy |
| Email local-part | Phần trước @ với metadata.name | Tiện khi quy ước username trùng email | Dễ trùng tên giữa domain và có nguy cơ chiếm danh tính |
| Custom mapping | External subject, employee ID hoặc khóa tổ chức riêng | Linh hoạt theo mô hình doanh nghiệp | Phải tự kiểm tra tính duy nhất, tin cậy và vòng đời |

**Ưu tiên một định danh bất biến khi provider hỗ trợ.** Username có thể đổi hoặc được tái sử dụng; email có thể đổi do kết hôn, đổi tên hoặc thay domain. Nếu định danh bên ngoài không ổn định, resolver phải có quy trình cập nhật mapping và xử lý xung đột.

### 3.2. GitHub: ưu tiên user ID bất biến

GitHub cung cấp resolver:

- userIdMatchingUserEntityAnnotation: so sánh GitHub user ID với annotation github.com/user-id trên User entity.
- emailMatchingUserEntityProfileEmail: so sánh email với spec.profile.email.
- emailLocalPartMatchingUserEntityName: so sánh phần trước @ với metadata.name.
- usernameMatchingUserEntityName: resolver cũ theo username, hiện đã deprecated.

GitHub username có thể đổi và có thể được người khác sử dụng lại. Tài liệu Backstage khuyến nghị dùng userIdMatchingUserEntityAnnotation vì GitHub user ID ổn định hơn username.

Ví dụ User entity:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: User
metadata:
  name: mai
  annotations:
    github.com/user-id: '12345678'
spec:
  profile:
    displayName: Mai Nguyen
    email: mai@example.com
  memberOf:
    - group:default/payments
~~~

Cấu hình GitHub sign-in:

~~~yaml
auth:
  environment: production
  providers:
    github:
      production:
        clientId: ${AUTH_GITHUB_CLIENT_ID}
        clientSecret: ${AUTH_GITHUB_CLIENT_SECRET}
        signIn:
          resolvers:
            - resolver: userIdMatchingUserEntityAnnotation
~~~

Resolver tìm User có annotation trùng GitHub ID. Nếu không tìm thấy, resolver trả lỗi NotFoundError và sign-in bị từ chối.

### 3.3. Microsoft: dùng Microsoft Graph user ID

Microsoft provider có thể dùng:

- userIdMatchingUserEntityAnnotation: so sánh ID hồ sơ Microsoft với annotation graph.microsoft.com/user-id.
- emailMatchingUserEntityProfileEmail: so sánh email với spec.profile.email.
- emailMatchingUserEntityAnnotation: so sánh email với annotation microsoft.com/email.
- emailLocalPartMatchingUserEntityName: so sánh phần local của email với User name.

Ví dụ User entity:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: User
metadata:
  name: mai
  annotations:
    graph.microsoft.com/user-id: '4b1c0000-0000-0000-0000-123456789abc'
spec:
  profile:
    displayName: Mai Nguyen
    email: mai@example.com
  memberOf:
    - group:default/payments
~~~

Cấu hình:

~~~yaml
auth:
  environment: production
  providers:
    microsoft:
      production:
        clientId: ${AZURE_CLIENT_ID}
        clientSecret: ${AZURE_CLIENT_SECRET}
        tenantId: ${AZURE_TENANT_ID}
        signIn:
          resolvers:
            - resolver: userIdMatchingUserEntityAnnotation
~~~

Nếu profile Microsoft không có email, resolver theo Graph user ID có thể phù hợp hơn. Tenant ID và app registration vẫn phải được cấu hình đúng; resolver chỉ xử lý bước ánh xạ sau khi provider đã xác thực người dùng.

### 3.4. Email đầy đủ: chỉ dùng khi nguồn email đáng tin cậy

Resolver emailMatchingUserEntityProfileEmail so sánh email từ Auth Provider với spec.profile.email trong User entity.

Ví dụ:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: User
metadata:
  name: mai
spec:
  profile:
    displayName: Mai Nguyen
    email: mai@example.com
  memberOf:
    - group:default/payments
~~~

Cấu hình:

~~~yaml
auth:
  providers:
    oidc:
      production:
        clientId: ${OIDC_CLIENT_ID}
        clientSecret: ${OIDC_CLIENT_SECRET}
        metadataUrl: https://identity.example.com/.well-known/openid-configuration
        signIn:
          resolvers:
            - resolver: emailMatchingUserEntityProfileEmail
~~~

Cách này dễ triển khai nếu email được IdP xác minh và Catalog được đồng bộ từ directory đáng tin cậy.

**Không giả định email trong profile luôn đáng tin.** Một email khớp với User entity không tự chứng minh người đăng nhập kiểm soát địa chỉ đó. Phải bảo đảm Auth Provider chỉ cho phép người dùng thuộc phạm vi dự kiến và email là địa chỉ đã xác minh hoặc bất biến từ nguồn tổ chức có thẩm quyền.

### 3.5. Email local-part: cần giới hạn domain

Resolver emailLocalPartMatchingUserEntityName lấy phần trước dấu @ làm metadata.name.

Ví dụ:

~~~text
mai@example.com
  local-part = mai
  domain = example.com
  User entity = user:default/mai
~~~

Cấu hình:

~~~yaml
auth:
  providers:
    github:
      production:
        clientId: ${AUTH_GITHUB_CLIENT_ID}
        clientSecret: ${AUTH_GITHUB_CLIENT_SECRET}
        signIn:
          resolvers:
            - resolver: emailLocalPartMatchingUserEntityName
              allowedDomains:
                - example.com
~~~

Chỉ dùng chiến lược này khi quy tắc username thực sự khớp local-part và domain được giới hạn. Nếu cho phép nhiều domain có cùng local-part, hai người khác nhau có thể cùng ánh xạ tới một User. Email alias hoặc thay đổi username cũng có thể tạo mapping ngoài dự kiến.

### 3.6. Bảng quyết định nhanh

| Tình huống | Lựa chọn ưu tiên |
| --- | --- |
| GitHub là IdP, User Catalog có GitHub numeric ID | userIdMatchingUserEntityAnnotation |
| Microsoft Entra là IdP, User Catalog có Graph object ID | userIdMatchingUserEntityAnnotation |
| OIDC có subject ổn định, Catalog có annotation chứa subject | Custom resolver hoặc resolver theo annotation nếu provider hỗ trợ |
| Email công ty đã xác minh, User entity lưu email chuẩn | emailMatchingUserEntityProfileEmail |
| Username Catalog trùng local-part của email và chỉ có một domain tin cậy | emailLocalPartMatchingUserEntityName + allowedDomains |
| Nhiều nguồn identity, mapping phức tạp hoặc có quy tắc nhân sự | Custom resolver |

Tên resolver và dữ liệu đầu vào khác nhau theo provider. Luôn kiểm tra danh sách resolver của đúng Auth Provider thay vì sao chép tên từ GitHub sang Microsoft hoặc OIDC.

## 4. Cấu hình resolver trong Backstage

Cấu hình sign-in gồm cả backend và frontend. Backend xác minh provider, chạy resolver và phát identity; frontend hiển thị trang đăng nhập và nhận kết quả sign-in.

### 4.1. Backend: provider và resolver

Ví dụ cấu hình backend GitHub:

~~~yaml
auth:
  environment: production
  providers:
    github:
      production:
        clientId: ${AUTH_GITHUB_CLIENT_ID}
        clientSecret: ${AUTH_GITHUB_CLIENT_SECRET}
        signIn:
          resolvers:
            - resolver: userIdMatchingUserEntityAnnotation
~~~

Provider phải được cài đặt và đăng ký trong backend. Với backend system hiện đại, ví dụ GitHub:

~~~bash
yarn --cwd packages/backend add @backstage/plugin-auth-backend-module-github-provider
~~~

~~~ts
import { createBackend } from '@backstage/backend-defaults';

const backend = createBackend();

backend.add(import('@backstage/plugin-auth-backend'));
backend.add(import('@backstage/plugin-auth-backend-module-github-provider'));

backend.start();
~~~

Ví dụ trên chỉ thể hiện phần auth provider. Backend thực tế còn cần các plugin/module và cấu hình khác của ứng dụng.

### 4.2. Frontend: hiển thị SignInPage

Cấu hình resolver ở backend chưa đủ để hiện nút đăng nhập. Frontend phải cấu hình SignInPage hoặc provider tương ứng trong app.

Ví dụ ghép SignInPage trong ứng dụng frontend legacy:

~~~tsx
import { createApp } from '@backstage/app-defaults';
import { SignInPage } from '@backstage/core-components';
import { githubAuthApiRef } from '@backstage/core-plugin-api';

const app = createApp({
  components: {
    SignInPage: props => (
      <SignInPage
        {...props}
        auto
        provider={{
          id: 'github-auth-provider',
          title: 'GitHub',
          message: 'Sign in with your organization account',
          apiRef: githubAuthApiRef,
        }}
      />
    ),
  },
});
~~~

Đoạn mã minh họa cách ghép provider vào SignInPage của frontend legacy; trong ứng dụng thực tế cần giữ các cấu hình app hiện có. Với frontend system mới, Sign-in page được đăng ký thành extension bằng SignInPageBlueprint từ package @backstage/plugin-app-react. Cách khai báo extension khác với tùy chọn components.SignInPage của app legacy, vì vậy hãy dùng hướng dẫn migration và tài liệu frontend đúng phiên bản.

### 4.3. Environment phải khớp

Trong ví dụ trên, cấu hình resolver nằm dưới:

~~~yaml
auth:
  environment: production
  providers:
    github:
      production:
        ...
~~~

Nếu backend đang chạy với environment development nhưng resolver chỉ khai báo dưới production, provider có thể không được cấu hình cho luồng đang chạy.

Kiểm tra:

- auth.environment đang chọn giá trị nào.
- Khóa provider có đúng tên không, ví dụ github hoặc microsoft.
- Client ID, client secret và tenant/enterprise URL có được nạp không.
- Resolver nằm đúng dưới provider/environment tương ứng.
- Frontend và backend cùng dùng provider ID và environment dự kiến.

### 4.4. Chỉ cấu hình resolver cho đúng nhu cầu

Backstage khuyến nghị chỉ cấu hình một sign-in resolver cho mỗi Auth Provider. Có thể khai báo nhiều resolver trong một số trường hợp fallback; chúng được thử theo thứ tự và chỉ chuyển sang resolver tiếp theo khi resolver trước ném NotFoundError. Tuy vậy, nhiều cách ánh xạ làm tăng nguy cơ hai tài khoản hoặc hai đường đăng nhập dẫn đến cùng một identity ngoài dự kiến.

Với nhiều Auth Provider, cần bảo đảm người dùng có thể đăng nhập qua nhiều provider luôn được ánh xạ về cùng User entity nếu họ là cùng một người. Nếu không có nhu cầu rõ ràng, nên cung cấp một phương thức sign-in chính.

## 5. Khi nào cần custom resolver?

Resolver dựng sẵn phù hợp khi tổ chức có thể so khớp bằng provider ID hoặc email đáng tin cậy. Custom resolver cần thiết khi:

- IdP dùng một claim riêng, ví dụ employeeNumber hoặc immutable subject.
- User Catalog được đồng bộ bằng annotation riêng của tổ chức.
- Một người có nhiều email hoặc nhiều external identity cần ánh xạ về cùng User.
- Cần kiểm tra trạng thái nhân sự hoặc membership từ hệ thống có thẩm quyền trước khi sign-in.
- Cần loại bỏ một số Group khỏi ownership references.
- Cần tạo ownership claims theo chính sách riêng.

Custom resolver chạy sau khi Auth Provider xác thực thành công. Nó nhận thông tin profile/result từ provider và context chứa các hàm tra cứu User, tính ownership references và phát token.

### 5.1. Chuẩn bị khóa ánh xạ trong Catalog

Ví dụ tổ chức dùng email công việc đã xác minh và một annotation riêng để ánh xạ User:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: User
metadata:
  name: mai
  annotations:
    acme.org/verified-work-email: mai@example.com
spec:
  profile:
    displayName: Mai Nguyen
    email: mai@example.com
  memberOf:
    - group:default/payments
~~~

Annotation phải được cấp từ nguồn tổ chức tin cậy, chẳng hạn Entra hoặc HR sync. Không để người dùng tự sửa annotation này qua một repository mà họ có thể tạo danh tính cho người khác.

### 5.2. Phần thân custom resolver

Ví dụ minh họa phần xử lý trong signInResolver:

~~~ts
import { stringifyEntityRef } from '@backstage/catalog-model';

async function signInResolver(info, ctx) {
  const email = info.profile.email?.trim().toLowerCase();

  if (!email || !email.endsWith('@example.com')) {
    throw new Error('Login is restricted to verified example.com accounts');
  }

  // Chỉ dùng email sau khi Auth Provider đã xác minh
  // hoặc nguồn identity đã được tổ chức xác nhận là authoritative.
  const { entity } = await ctx.findCatalogUser({
    annotations: {
      'acme.org/verified-work-email': email,
    },
  });

  const { ownershipEntityRefs } =
    await ctx.resolveOwnershipEntityRefs(entity);

  return ctx.issueToken({
    claims: {
      sub: stringifyEntityRef(entity),
      ent: ownershipEntityRefs,
    },
  });
}
~~~

Đây là phần thân resolver để minh họa, không phải module backend hoàn chỉnh. Nó giả định:

- Auth Provider đã xác minh email và chỉ cho phép tài khoản thuộc domain dự kiến.
- User entity chứa annotation acme.org/verified-work-email duy nhất.
- Catalog đã ingest User và các Group membership cần thiết.
- Backend provider được đăng ký bằng custom provider factory thay cho resolver dựng sẵn tương ứng.

Nếu chỉ kiểm tra hậu tố email mà không xác minh email từ IdP, người dùng có thể giả mạo giá trị profile trong một provider được cấu hình sai. Domain allowlist là một điều kiện bổ sung, không thay thế xác thực nguồn email.

### 5.3. Dùng helper mặc định nếu không cần tùy biến ownership

Nếu chỉ cần tìm User và phát token theo membership chuẩn, custom resolver có thể đơn giản hơn:

~~~ts
async function signInResolver(info, ctx) {
  const email = info.profile.email;

  if (!email) {
    throw new Error('User profile did not contain an email');
  }

  return ctx.signInWithCatalogUser({
    annotations: {
      'acme.org/verified-work-email': email,
    },
  });
}
~~~

Helper signInWithCatalogUser tìm User trong Catalog và áp dụng logic ownership mặc định. Nếu User không tồn tại hoặc không tìm thấy đúng một entity phù hợp, resolver từ chối đăng nhập.

### 5.4. Tự tính ownership references

Khi cần kiểm soát Group nào được đưa vào identity, có thể dùng các helper cấp thấp hơn:

1. Dùng ctx.findCatalogUser để tìm User.
2. Dùng ctx.resolveOwnershipEntityRefs(entity) để lấy ownership references.
3. Lọc hoặc bổ sung reference theo chính sách có thẩm quyền.
4. Dùng ctx.issueToken để phát subject và claims.

Mặc định, resolveOwnershipEntityRefs lấy User entity và các Group có quan hệ memberOf trực tiếp với User. Nó không tự thêm toàn bộ nhóm cha theo bắc cầu. Nếu cần membership kế thừa, phải xác định nguồn dữ liệu và quy tắc tính toán riêng.

### 5.5. Custom provider module và cấu hình resolver

Khi tự đăng ký custom resolver trong backend system mới, tổ chức tạo backend module nhắm vào plugin auth, đăng ký provider qua authProvidersExtensionPoint và tạo OAuth/proxy provider factory phù hợp. Module đó phải dùng đúng providerId mà app-config khai báo.

Trong trường hợp custom resolver được cài trong provider factory, không cấu hình một danh sách signIn.resolvers khác trong app-config cho cùng provider vì cấu hình resolver có thể ưu tiên và khiến code custom không được dùng như dự kiến.

Hãy dùng ví dụ chính thức của Auth Provider đang tích hợp để tạo module hoàn chỉnh; OAuth provider và proxy-based provider dùng factory khác nhau.

## 6. Resolver không phải permission policy

Resolver xác định **người dùng là ai** và **những entity nào họ claim ownership**. Permission framework quyết định **người đó được phép làm gì**.

Ví dụ:

- Mai đăng nhập thành công và được ánh xạ thành user:default/mai.
- Ownership references gồm user:default/mai và group:default/payments.
- Component payment-api có spec.owner là group:default/payments.
- Trang Catalog có thể hiển thị Mai là người thuộc nhóm sở hữu payment-api.
- Nhưng Mai chỉ được deploy production nếu policy của Backstage và hệ thống CD cho phép hành động đó.

Không dùng resolver để tự cấp role admin chỉ vì người dùng có email thuộc domain công ty. Không suy luận mọi Group membership đều tương ứng với quyền deploy, quyền đọc secrets hoặc quyền quản trị.

Nếu cần quyền theo nhóm, hãy triển khai permission policy có kiểm tra ownership phù hợp và thực thi ở backend. Hệ thống ngoài như GitHub, Kubernetes, cloud IAM và CI/CD vẫn cần authorization riêng.

## 7. Những lỗi ánh xạ thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Provider không được cấu hình để sign-in | Thiếu signIn.resolvers hoặc sai environment/config syntax | Kiểm tra provider config và config:check --strict |
| Unable to resolve user identity | Không có User entity khớp resolver | Kiểm tra Catalog User, annotation/email và namespace |
| User đăng nhập thành người khác | Email/local-part trùng, username bị tái sử dụng hoặc annotation sai | Dùng immutable external ID và kiểm tra tính duy nhất |
| Resolver theo ID luôn báo NotFound | Annotation không được đồng bộ hoặc dùng nhầm ID loại khác | Đối chiếu provider ID với giá trị annotation |
| Login thành công nhưng ownership thiếu Group | User.memberOf thiếu, Group chưa ingest hoặc resolver tùy biến lọc bỏ Group | Kiểm tra relations memberOf và ownership claims |
| Ownership có quá nhiều Group | Resolver tự thêm membership bắc cầu hoặc nguồn provider mở rộng membership | Kiểm tra logic resolver và semantics của Org provider |
| Một người có hai User ref | Nhiều Auth Provider ánh xạ khác nhau | Chuẩn hóa external identity và mapping giữa providers |
| Email resolver hoạt động với tài khoản ngoài tổ chức | Email chưa xác minh hoặc thiếu allowedDomains | Giới hạn domain và kiểm tra authoritative email |
| Auth provider misconfigured | Thiếu client ID/secret, tenant ID hoặc environment variables | Kiểm tra cấu hình đã nạp và backend logs |
| Origin không được phép | app.baseUrl không khớp URL frontend đang truy cập | Đối chiếu origin trên browser với app.baseUrl |

### 7.1. Provider chưa bật sign-in

Lỗi thường gặp:

~~~text
The "github" provider is not configured to support sign-in
~~~

Nguyên nhân thường là provider mới chỉ được cấu hình cho access delegation, chưa khai báo signIn.resolvers. Cũng có thể YAML sai indent hoặc resolver nằm nhầm environment.

Chạy:

~~~bash
yarn backstage-cli config:check --strict
~~~

Kiểm tra backend log để biết provider đã được khởi tạo và cấu hình hay chưa.

### 7.2. Không tìm thấy User

Lỗi:

~~~text
Failed to sign-in, unable to resolve user identity
~~~

Nguyên nhân phổ biến:

- User chưa được ingest vào Catalog.
- Resolver dùng email nhưng spec.profile.email khác giá trị IdP trả về.
- Resolver dùng GitHub ID nhưng User entity thiếu github.com/user-id.
- Resolver tìm User trong namespace khác.
- Provider Org chưa chạy hoặc processing gặp lỗi.
- External identity đã thay đổi nhưng annotation chưa cập nhật.

Cách xử lý: truy vấn User entity theo ref, đọc annotation/profile, xác nhận provider ID và thử resolver bằng một tài khoản đã biết.

### 7.3. Origin không được phép

Nếu login báo NotAllowedError với origin, kiểm tra app.baseUrl trong auth backend có khớp origin mà người dùng truy cập hay không. Ví dụ người dùng mở https://portal.example.com nhưng app.baseUrl là http://localhost:3000 thì auth popup có thể bị từ chối.

Nếu tổ chức cần nhiều frontend origin, có cấu hình experimental auth.experimentalExtraAllowedOrigins, nhưng không dùng nó để che giấu hostname canonical bị khai sai. Ưu tiên một origin thống nhất.

### 7.4. Kiểm tra session refresh

Nếu đăng nhập thành công nhưng reload trang lại bị đăng xuất, kiểm tra request /api/auth/<provider>/refresh trong DevTools Network. Xác minh cookie, backend URL, session duration và phản hồi refresh của provider. Không nhầm lỗi session refresh với lỗi resolver: resolver chạy ở bước sign-in, còn refresh xử lý phiên đã được thiết lập.

## 8. Quy trình kiểm chứng mapping trước production

Một resolver phải được kiểm tra cả với dữ liệu đúng và dữ liệu sai. Không chỉ thử một tài khoản có thể đăng nhập.

### Bước 1 — Chọn nguồn định danh

Ghi rõ nguồn có thẩm quyền cho:

- External immutable ID hoặc email.
- User entity reference trong Catalog.
- Membership Group.
- Trạng thái tài khoản được phép đăng nhập.

Ví dụ GitHub ID được lấy từ GitHub; User entity được đồng bộ vào Catalog; membership lấy từ GitHub Org provider.

### Bước 2 — Kiểm tra User entity

Tìm entity theo đầy đủ reference:

~~~text
user:default/mai
~~~

Kiểm tra:

- metadata.name và metadata.namespace.
- Annotation ID có đúng với provider không.
- Email có được đồng bộ từ nguồn tin cậy không.
- spec.memberOf có các Group trực tiếp dự kiến không.
- Các Group đích có tồn tại và đúng namespace không.

### Bước 3 — Kiểm tra resolver và provider config

- Resolver có nằm dưới đúng auth.providers.<provider>.<environment>.signIn.resolvers không?
- Resolver có được provider hiện tại hỗ trợ không?
- Nếu dùng local-part, allowedDomains đã giới hạn chưa?
- Nếu dùng immutable ID, annotation có được đồng bộ không?
- Nếu dùng custom resolver, có còn resolver config cũ ghi đè không?

### Bước 4 — Kiểm tra frontend sign-in

Xác nhận SignInPage cung cấp đúng Auth API/provider và người dùng được chuyển tới đúng backend callback URL. Kiểm tra hostname, scheme và callback URL trong cấu hình OAuth/OIDC của IdP.

### Bước 5 — Thử nhiều loại tài khoản

| Tài khoản thử | Kết quả mong đợi |
| --- | --- |
| Nhân viên hợp lệ, có User entity | Sign-in thành công và ánh xạ đúng User ref |
| Nhân viên hợp lệ nhưng thiếu Group | Có thể đăng nhập nếu resolver chỉ cần User; ownership chỉ có các ref thực tế |
| Email không thuộc domain cho phép | Bị từ chối |
| External ID không có trong Catalog | Bị từ chối với resolver yêu cầu User |
| User entity trùng mapping | Phải phát hiện lỗi dữ liệu/ambiguity, không chọn tùy tiện |
| Tài khoản đã nghỉ việc/disabled | IdP hoặc policy phải từ chối sign-in |
| Người dùng đăng nhập bằng provider thứ hai | Nếu cùng người, phải nhận đúng cùng User ref |

### Bước 6 — Kiểm tra identity và ownership

Sau sign-in, kiểm tra User reference và ownership references qua cơ chế phù hợp với phiên bản Backstage:

- Backend system cũ: xem subject và ownership claim trong JWT.
- Backend system mới: dùng user info API của auth backend để đọc ownership references.
- Không đưa token production, cookie hoặc secret vào ticket/log công khai.

So sánh kết quả với User entity và Group membership đã được Catalog xử lý. Kiểm tra rằng một User chỉ nhận những Group mà chính sách tổ chức cho phép.

### Bước 7 — Kiểm tra quyền thực tế

Dùng tài khoản có và không có quyền để gọi một API được bảo vệ. Xác minh permission policy/backend từ chối đúng trường hợp không được phép. Đừng dùng việc UI ẩn nút hoặc resolver trả ownership claim làm bằng chứng duy nhất rằng hệ thống đã bảo vệ hành động.

## 9. Khi nào cho phép sign-in mà không có User trong Catalog?

Có thể phát hành identity mà không tra User entity. Ví dụ tổ chức chưa sẵn sàng đồng bộ danh bạ vào Catalog nhưng vẫn cần SSO. Custom resolver có thể tạo subject từ external identity đã xác minh và dùng chính User ref làm ownership reference duy nhất.

Tuy nhiên, khi bỏ Catalog lookup, Backstage mất một lớp allowlist tự nhiên. Tổ chức phải tự kiểm tra người dùng thuộc domain, tenant, group hoặc danh sách được phép. Nếu không, tài khoản ngoài dự kiến có thể được cấp identity.

### 9.1. Tránh dùng tùy chọn bypass như giải pháp onboarding

Một số resolver có tùy chọn dangerouslyAllowSignInWithoutUserInCatalog. Tùy chọn này bỏ qua kiểm tra User entity tồn tại trong Catalog. Tài liệu Backstage cảnh báo không bật trong production nếu chưa đánh giá đầy đủ rủi ro: người chưa được onboard có thể đăng nhập và quyền có thể áp dụng không như mong đợi.

Nếu thực sự cần user không có trong Catalog:

- Dùng custom resolver với điều kiện allowlist rõ ràng.
- Kiểm tra email/subject/tenant/group từ nguồn authoritative.
- Phát ownership claims tối thiểu.
- Xác định cách offboarding và thu hồi phiên.
- Kiểm tra permission policy cho nhóm người dùng này.
- Ghi audit và theo dõi tài khoản ngoài Catalog.

## 10. Profile transform và sign-in resolver khác nhau thế nào?

Hai cơ chế thường được dùng cùng auth provider nhưng phục vụ mục đích khác nhau:

| Cơ chế | Nhiệm vụ | Kết quả |
| --- | --- | --- |
| Profile transform | Chuẩn hóa dữ liệu profile từ provider như display name, email, avatar; có thể kiểm tra điều kiện profile | Profile trình bày cho người dùng |
| Sign-in resolver | Ánh xạ external identity sang Backstage User ref và ownership claims | Backstage identity token |

Ví dụ, profile transform có thể chuẩn hóa displayName và picture. Resolver lại xác định external account đó tương ứng với user:default/mai và nhóm nào nằm trong ownership claims.

Không dùng profile transform thay cho identity mapping. Cũng không đưa logic cấp quyền runtime vào một bước chỉ nhằm hiển thị profile.

## 11. Checklist chọn resolver

- [ ] Xác định Auth Provider nào được phép đăng nhập vào portal.
- [ ] Phân biệt access delegation với sign-in.
- [ ] Xác định external immutable ID hoặc email authoritative.
- [ ] Xác định User entity ref tương ứng trong Catalog.
- [ ] Kiểm tra resolver được provider hỗ trợ.
- [ ] Ưu tiên immutable provider ID khi có sẵn.
- [ ] Nếu dùng email, xác minh nguồn email và giới hạn domain khi cần.
- [ ] Chỉ cấu hình một resolver/provider nếu không có nhu cầu fallback rõ ràng.
- [ ] Nhiều Auth Provider cho cùng một người phải ánh xạ cùng User ref.
- [ ] Ownership references được đối chiếu với User membership.
- [ ] Membership trực tiếp và kế thừa được phân biệt.
- [ ] Không dùng ownership claims thay RBAC/permission policy.
- [ ] Không dùng guest hoặc bypass Catalog User như giải pháp production mặc định.
- [ ] Kiểm tra frontend SignInPage, backend provider, environment và callback URL.
- [ ] Kiểm thử tài khoản hợp lệ, không hợp lệ, thiếu User, trùng mapping và offboarding.
- [ ] Chạy config:check --strict và kiểm tra backend logs.
- [ ] Có kế hoạch đồng bộ User/Group và thu hồi session khi nhân sự rời tổ chức.

## 12. Bài tập thực hành

Một công ty dùng GitHub Enterprise để đăng nhập Backstage. User entity được đồng bộ từ GitHub Organization provider. Mỗi User có annotation github.com/user-id và membership trực tiếp trong các Group. Team platform muốn bảo đảm người đăng nhập luôn được ánh xạ về đúng User, kể cả khi username thay đổi.

Hãy thực hiện:

1. Chọn resolver phù hợp và giải thích vì sao không dùng username.
2. Viết User descriptor có github.com/user-id, profile và memberOf.
3. Viết cấu hình auth.providers.github cho environment production.
4. Xác định các package/backend module và frontend SignInPage cần có.
5. Kiểm tra identity subject và ownership references sau sign-in.
6. Kiểm tra hành vi khi User không tồn tại trong Catalog.
7. Kiểm tra tài khoản bị disable ở GitHub hoặc bị loại khỏi Organization.
8. Giải thích vì sao ownership của Group payments không tự động cấp quyền deploy production.

**Gợi ý đối chiếu:**

- Dùng userIdMatchingUserEntityAnnotation.
- User entity lưu GitHub numeric user ID trong github.com/user-id.
- Sign-in resolver tìm User entity và tạo subject user:default/<name>.
- Ownership references thường gồm User và Group membership trực tiếp.
- Nếu User không được tìm thấy, resolver chuẩn từ chối sign-in.
- Việc thu hồi tài khoản phải được xử lý ở GitHub/IdP và phiên Backstage; Catalog provider cần đồng bộ dữ liệu tổ chức.
- Permission policy và hệ thống CD mới quyết định quyền deploy.

## 13. Ghi nhớ

- Auth Provider xác thực danh tính bên ngoài; sign-in resolver ánh xạ danh tính đó sang Backstage User.
- Backstage identity có subject là User entity reference và ownership references.
- Resolver không được chọn mặc định; cần khai báo rõ trong provider/environment.
- Ưu tiên external immutable ID; email phải authoritative và được xác minh; local-part cần allowedDomains.
- GitHub user ID và Microsoft Graph user ID là lựa chọn ổn định hơn username hoặc email khi có thể đồng bộ vào annotation.
- ctx.signInWithCatalogUser dùng Catalog User và logic ownership chuẩn; custom resolver có thể điều chỉnh lookup và claims.
- Ownership references mặc định dựa trên User cùng Group membership trực tiếp, không tự suy ra mọi nhóm cha.
- Một người đăng nhập qua nhiều provider phải được ánh xạ về cùng User entity nếu là cùng danh tính.
- Sign-in resolver không thay thế permission framework, IAM hoặc RBAC ở hệ thống thực thi.

## Tài liệu tham khảo

1. [Backstage — Sign-in Identities and Resolvers](https://backstage.io/docs/auth/identity-resolver/) — identity model, built-in resolver, custom resolver, ownership claims và sign-in không có Catalog User.
2. [Backstage — Authentication in Backstage](https://backstage.io/docs/auth/) — cấu hình Auth Provider và frontend SignInPage.
3. [Backstage — GitHub Authentication Provider](https://backstage.io/docs/auth/github/provider/) — GitHub resolver, user ID annotation và cảnh báo username có thể thay đổi.
4. [Backstage — Microsoft Authentication Provider](https://backstage.io/docs/auth/microsoft/provider/) — Microsoft resolver, Graph user ID annotation và cấu hình provider.
5. [Backstage — Troubleshooting Auth](https://backstage.io/docs/auth/troubleshooting/) — lỗi provider chưa bật sign-in, User not found, origin và session refresh.
6. [Backstage — Authentication Threat Model](https://backstage.io/docs/overview/threat-model/) — vai trò và rủi ro của authentication/sign-in resolver.
7. [Backstage — Catalog Descriptor Format](https://backstage.io/docs/features/software-catalog/descriptor-format/) — User entity, profile và membership trong Catalog.
8. [Backstage — Migrating Apps to the Frontend System](https://backstage.io/docs/frontend-system/building-apps/migrating/) — chuyển cấu hình SignInPage legacy sang SignInPageBlueprint.
9. [Backstage — OIDC Provider](https://backstage.io/docs/auth/oidc/) — cấu hình OIDC và lựa chọn resolver theo claim của IdP.
