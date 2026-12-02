# Giới hạn guest provider vào môi trường phát triển phù hợp

## 1. Guest provider dùng để làm gì?

Guest authentication cho phép mở Backstage nhanh trong môi trường phát triển mà không cần cấu hình một Identity Provider đầy đủ. Người dùng chọn **Guest** trên trang đăng nhập và được đưa vào portal bằng một danh tính dùng chung. Cách này thuận tiện để chạy local, demo nội bộ cô lập hoặc kiểm tra giao diện khi chưa thiết lập GitHub, GitLab, Microsoft Entra ID hay provider khác.

Trong module **DEVOPS_BACKSTAGE**, developer portal kết hợp Software Catalog, metadata sở hữu, Software Templates, TechDocs và các tích hợp DevOps. Khi phát triển các trang này, guest access giúp nhóm frontend/backend kiểm tra nhanh luồng cơ bản mà chưa phải tạo tài khoản cho từng developer.

Tuy nhiên, guest không xác định được ai đang sử dụng portal. Mọi người dùng guest chia sẻ cùng một identity, vì vậy Catalog, audit log và permission policy không thể phân biệt hành động của Alice với Bob. Nếu guest được cấp quyền quá rộng, bất kỳ ai truy cập được portal đều có thể thực hiện những hành động đó.

**Guest provider chỉ nên được bật trong `development`.** Provider hiện hành được Backstage cung cấp có kiểm tra môi trường và mặc định từ chối hoạt động ngoài development để tránh mở quyền truy cập không xác thực vào dữ liệu. Cấu hình production nên loại guest provider hoàn toàn.

## 2. Phân biệt guest provider hiện hành và guest authentication cũ

Trong các phiên bản Backstage có thể gặp hai cách triển khai guest khác nhau:

| Cách triển khai | Đặc điểm | Lưu ý |
| --- | --- | --- |
| Guest authentication cũ | Trạng thái guest được lưu ở frontend, không phát hành token Backstage theo cơ chế auth backend mới | Không đáp ứng đầy đủ mô hình backend được bảo vệ mặc định của new backend system |
| `@backstage/plugin-auth-backend-module-guest-provider` | Auth backend module phát hành Backstage token cho identity guest | Phù hợp để phát triển với permissioned plugins, nhưng chỉ dành cho development |

Tài liệu này tập trung vào **guest provider hiện hành có phát hành token**. Khi làm việc với repository cũ hoặc đang migration, cần xác định chính xác package và luồng auth mà phiên bản đang dùng triển khai. Không cài song song nhiều cơ chế guest theo ví dụ của những phiên bản khác nhau nếu chưa có kế hoạch migration.

Package guest provider hiện hành:

```text
@backstage/plugin-auth-backend-module-guest-provider
```

Provider này là module mở rộng của `@backstage/plugin-auth-backend`. Nó giúp local development hoạt động với backend auth services mới, trong đó các request tới backend plugin thường phải có user hoặc service credentials.

## 3. Cài đặt guest provider cho backend development

Trong repository Backstage sử dụng new backend system, thêm package vào workspace backend:

```bash
yarn --cwd packages/backend add @backstage/plugin-auth-backend-module-guest-provider
```

Sau đó đăng ký module trong `packages/backend/src/index.ts`:

```ts
import { createBackend } from '@backstage/backend-defaults';

const backend = createBackend();

backend.add(import('@backstage/plugin-auth-backend'));
backend.add(import('@backstage/plugin-auth-backend-module-guest-provider'));

backend.start();
```

`plugin-auth-backend` cung cấp auth backend; `plugin-auth-backend-module-guest-provider` bổ sung provider có ID `guest`. Nếu backend đã có auth plugin thì chỉ cần thêm module guest, tránh đăng ký auth plugin trùng lặp.

Package module được cài trong backend không có nghĩa guest đã bật. Provider chỉ được kích hoạt khi cấu hình `auth.providers.guest` được cung cấp cho môi trường đang chạy.

Với dự án dùng legacy backend system, cách đăng ký provider khác. Hãy theo hướng dẫn migration hoặc tài liệu tương ứng với phiên bản Backstage của repository; không ghép `backend.add(...)` của new backend system vào legacy backend.

## 4. Chỉ bật guest trong app-config.local.yaml

Giữ cấu hình guest trong file dành riêng cho local development, thường là `app-config.local.yaml`:

```yaml
# app-config.local.yaml
auth:
  environment: development
  providers:
    guest: {}
```

`guest: {}` bật provider với các giá trị mặc định. Để hoạt động, lệnh khởi chạy local phải nạp file cấu hình này. Hãy kiểm tra script trong `package.json` hoặc lệnh CLI của repository có sử dụng `app-config.local.yaml` hay không.

Ví dụ một lệnh phát triển có chỉ định config rõ ràng:

```bash
yarn backstage-cli backend:dev \
  --config app-config.yaml \
  --config app-config.local.yaml
```

Đây là ví dụ về thứ tự nạp config; lệnh khởi chạy thực tế có thể là script `yarn start` hoặc command khác do repository khai báo. Cấu hình được nạp sau có thể bổ sung/ghi đè giá trị trước theo quy tắc merge của Backstage.

Không đặt `guest: {}` trong file cấu hình dùng chung cho mọi môi trường. Nếu guest xuất hiện trong cấu hình base, rất dễ vô tình đưa nó vào staging hoặc production khi pipeline ghép config không đúng dự kiến.

## 5. Vô hiệu hóa guest trong production configuration

Trong production, khai báo rõ provider guest là `null` để ghi đè cấu hình từ lớp khác nếu có:

```yaml
# app-config.production.yaml
auth:
  environment: production
  providers:
    guest: null
```

Nếu cấu hình base không khai báo guest, việc không thêm guest vào production config cũng có thể đủ. Tuy nhiên, `guest: null` là một biện pháp phòng vệ rõ ràng khi nhiều file config được ghép hoặc khi local config có thể bị đưa nhầm vào deployment.

Luồng cấu hình nên có dạng:

```text
Local development:
  app-config.yaml
  + app-config.local.yaml
      auth.environment = development
      auth.providers.guest = {}

Production:
  app-config.yaml
  + app-config.production.yaml
      auth.environment = production
      auth.providers.guest = null
```

Đảm bảo deployment production chỉ nạp đúng các file production. Không đưa `app-config.local.yaml` vào image/runtime production và không sử dụng lệnh start development ở môi trường triển khai thật.

### Không bật `dangerouslyAllowOutsideDevelopment`

Guest provider có tùy chọn cấu hình:

```yaml
auth:
  providers:
    guest:
      dangerouslyAllowOutsideDevelopment: true
```

Tùy chọn này cho phép guest hoạt động ngoài development, chẳng hạn production. Tên tùy chọn đã thể hiện rõ đây là hành vi nguy hiểm. **Không bật tùy chọn này cho portal production.** Không dùng nó để né lỗi khi provider từ chối hoạt động trong môi trường không phải development.

Nếu staging cần kiểm thử đăng nhập, hãy dùng provider thử nghiệm có danh tính riêng, giới hạn user và permission phù hợp. Staging không nên biến thành guest portal mở chỉ vì nó chưa phải production.

## 6. Guest identity và ownership references

Guest provider phát hành một Backstage user identity dùng chung. Mặc định, entity reference của guest là:

```text
user:development/guest
```

Identity này không đại diện cho người thật. Mọi người đăng nhập bằng guest đều được nhìn nhận như cùng một user trong Backstage, do đó không thể dùng guest để xác minh phân quyền theo từng nhân viên hoặc audit cá nhân.

Provider hỗ trợ một số tùy chọn cấu hình:

```yaml
auth:
  providers:
    guest:
      userEntityRef: user:default/local-developer
      ownershipEntityRefs:
        - user:default/local-developer
```

- `userEntityRef` xác định entity reference được dùng cho guest user.
- `ownershipEntityRefs` xác định tập ownership references gắn với guest user nếu User entity tương ứng không được tìm thấy trong Catalog.
- `dangerouslyAllowOutsideDevelopment` điều khiển việc cho phép provider chạy ngoài development; giữ mặc định `false`.

Chỉ tùy chỉnh identity khi test yêu cầu cụ thể. Nếu gắn guest vào `group:default/platform-team`, permission policy có thể coi guest có quyền của nhóm Platform. Điều này làm sai lệch kết quả kiểm thử và tạo quyền rộng cho bất kỳ ai dùng guest. Không gán guest vào Group có quyền quản trị, publish repository hoặc triển khai production.

## 7. Chỉ hiển thị nút Guest trong SignInPage của development

Ngoài việc khóa provider ở backend, nên ẩn lựa chọn Guest trên trang đăng nhập khi chạy production. Điều này giúp người dùng không nhìn thấy lựa chọn không phù hợp với môi trường.

Với **new frontend system**, có thể dùng `auth.environment` qua `configApiRef` để chọn danh sách provider. Ví dụ dưới đây giữ Guest ở development và chỉ hiển thị GitHub ở các môi trường khác:

```tsx
import {
  configApiRef,
  githubAuthApiRef,
  useApi,
} from '@backstage/core-plugin-api';
import { SignInPage } from '@backstage/core-components';
import { SignInPageBlueprint } from '@backstage/plugin-app-react';
import { createFrontendModule } from '@backstage/frontend-plugin-api';

const signInPage = SignInPageBlueprint.make({
  params: {
    loader: async () => props => {
      const configApi = useApi(configApiRef);
      const isDevelopment =
        configApi.getString('auth.environment') === 'development';

      if (isDevelopment) {
        return (
          <SignInPage
            {...props}
            providers={[
              'guest',
              {
                id: 'github-auth-provider',
                title: 'GitHub',
                message: 'Sign in using GitHub',
                apiRef: githubAuthApiRef,
              },
            ]}
          />
        );
      }

      return (
        <SignInPage
          {...props}
          provider={{
            id: 'github-auth-provider',
            title: 'GitHub',
            message: 'Sign in using GitHub',
            apiRef: githubAuthApiRef,
          }}
        />
      );
    },
  },
});

export const authFrontendModule = createFrontendModule({
  pluginId: 'app',
  extensions: [signInPage],
});
```

Đây là phần minh họa extension cho SignInPage của new frontend system; cần ghép `authFrontendModule` vào `features` của `createApp` hiện có và giữ các feature khác của ứng dụng. Nếu dùng frontend classic, cấu hình `SignInPage` trong `App.tsx` theo API classic tương ứng.

**Ẩn nút Guest ở frontend chỉ cải thiện trải nghiệm và giảm nhầm lẫn.** Nó không phải ranh giới bảo mật: người dùng có thể gọi trực tiếp endpoint backend. Backend vẫn phải vô hiệu hóa guest ngoài development bằng cấu hình và kiểm tra môi trường của provider.

## 8. Guest provider và Permission Framework

Guest provider hiện hành phát hành token để các backend plugin được bảo vệ mặc định có thể nhận diện request trong quá trình phát triển. Đây là lý do nó hữu ích hơn guest state cũ khi thử nghiệm permissioned plugins.

Tuy vậy, permission test chạy bằng guest chỉ chứng minh hành vi với **một identity dùng chung**. Nó không chứng minh rằng Alice thuộc Platform Team còn Bob thuộc Commerce Team sẽ nhận quyết định khác nhau. Để kiểm thử permission theo nhóm/người dùng, cần dùng danh tính test riêng thông qua provider phù hợp và User/Group entity trong Catalog.

Ví dụ tình huống:

| Test | Guest có phù hợp không? | Lý do |
| --- | --- | --- |
| Render trang Catalog local | Có | Chỉ cần identity để mở app và gọi backend trong development |
| Kiểm tra một plugin có yêu cầu Backstage token | Có | Guest provider phát hành token development |
| Kiểm tra policy chỉ cho Platform Team chạy template | Không đủ | Guest không đại diện thành viên Platform thực |
| Kiểm tra owner-based authorization của Component | Không đủ | Guest không thể đại diện nhiều owner khác nhau |
| Kiểm thử thao tác publish lên GitHub production | Không | Cần user/service credential và môi trường sandbox phù hợp |

Không thêm quyền admin cho `user:development/guest` để làm cho demo hoạt động. Hãy tạo dữ liệu thử nghiệm và policy phù hợp, đồng thời kiểm tra bằng danh tính riêng khi cần xác nhận authorization.

## 9. Kiểm tra cấu hình và xác minh môi trường

Sau khi cấu hình, kiểm tra lần lượt:

1. Backend đã cài `@backstage/plugin-auth-backend-module-guest-provider` và đăng ký module chưa?
2. Lệnh local có nạp `app-config.local.yaml` không?
3. `auth.environment` có đúng là `development` trong local không?
4. `auth.providers.guest` có được cấu hình thành object `{}` trong local không?
5. SignInPage có hiển thị Guest ở local không?
6. Guest login có cấp Backstage identity/token và truy cập được backend plugin cần test không?
7. Production config có `auth.environment: production` và `auth.providers.guest: null` không?
8. Production runtime có vô tình nạp `app-config.local.yaml` không?
9. `dangerouslyAllowOutsideDevelopment` có bị bật ở bất kỳ config production nào không?
10. Production SignInPage có chỉ hiển thị provider xác thực thật không?

Có thể kiểm tra config schema bằng Backstage CLI nếu repository có script/phiên bản phù hợp:

```bash
yarn backstage-cli config:check \
  --config app-config.yaml \
  --config app-config.local.yaml
```

Và kiểm tra riêng production:

```bash
yarn backstage-cli config:check \
  --config app-config.yaml \
  --config app-config.production.yaml
```

Tên script và cờ CLI có thể khác theo phiên bản. Config check xác minh cấu trúc và schema của cấu hình được nạp; nó không chứng minh deployment thực tế đã dùng đúng file. Cần kiểm tra command/manifest chạy production và log khởi động backend.

## 10. Lỗi thường gặp và cách khắc phục

| Hiện tượng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| Không thấy nút Guest ở local | SignInPage chưa liệt kê `guest` hoặc frontend đang đọc environment khác | Kiểm tra cấu hình SignInPage và `auth.environment` |
| Guest provider không được cấu hình | Thiếu `auth.providers.guest: {}` hoặc local config chưa được nạp | Kiểm tra danh sách `--config` của lệnh chạy |
| `provider is not configured` | Chưa cài/đăng ký guest backend module hoặc provider không có trong config | Kiểm tra dependency, `backend.add(...)` và cấu hình |
| Guest login không hoạt động với new backend system | Đang dùng guest auth cũ không phát hành token | Cài `@backstage/plugin-auth-backend-module-guest-provider` theo hướng dẫn migration |
| Guest bị từ chối ở production | Provider đã bảo vệ đúng môi trường | Dùng auth provider production; không bật `dangerouslyAllowOutsideDevelopment` |
| Guest vẫn xuất hiện trong SignInPage production | Frontend dùng danh sách provider cố định hoặc sai config environment | Render provider có điều kiện và kiểm tra production config |
| Guest không gọi được backend plugin | Request thiếu token, module chưa đăng ký hoặc cấu hình auth/backend không đồng bộ | Kiểm tra backend log, auth module và network request |
| Permission test cho kết quả quá rộng | Guest có ownership references hoặc policy cho phép guest | Dùng user/group test riêng và thu hẹp permission |
| Guest identity không khớp Catalog | `userEntityRef` tùy chỉnh không tồn tại hoặc sai namespace | Kiểm tra entity reference và cấu hình guest provider |
| Production vô tình bật guest | Local config bị đưa vào deployment hoặc base config chứa guest | Tách config, thêm `guest: null` trong production và sửa deployment command |

Nếu provider từ chối hoạt động ngoài development, đó là cơ chế bảo vệ. Không tìm cách vượt qua bằng cách đổi `auth.environment` production thành development hoặc bật cờ nguy hiểm; hãy sửa cấu hình để production dùng provider xác thực thực.

## 11. Quy trình chuyển từ guest sang xác thực production

Guest chỉ nên là bước đệm trong giai đoạn phát triển. Trước khi đưa portal cho nhiều người dùng, cần chọn Identity Provider phù hợp với tổ chức, chẳng hạn GitHub, GitLab, Microsoft Entra ID, Okta hoặc một OIDC provider.

Quy trình chuyển đổi:

1. Xác định nguồn chuẩn cho User và Group, ví dụ identity directory hoặc catalog repository được quản lý.
2. Cài và cấu hình auth provider production với client ID/secret được lưu trong secret manager.
3. Chọn sign-in resolver ổn định để ánh xạ external identity sang User entity; không chỉ dựa vào email chưa xác minh.
4. Đồng bộ User/Group và membership vào Catalog nếu permission policy cần ownership.
5. Cấu hình SignInPage production chỉ hiển thị provider thật.
6. Đặt `auth.environment: production` và `auth.providers.guest: null` trong production config.
7. Kiểm tra backend không nạp local config và không có `dangerouslyAllowOutsideDevelopment: true`.
8. Kiểm thử sign-in, sign-out, token, permission policy và các tích hợp SCM/CI/CD trong staging.
9. Thu hồi mọi credential test có quyền cao và xóa guest khỏi quy trình vận hành production.

Việc thêm một provider production không tự động thay thế guest nếu SignInPage vẫn hiển thị cả hai. Cần kiểm tra frontend và backend cùng lúc để đảm bảo chỉ provider được phê duyệt còn hoạt động.

## 12. Bài thực hành

Thực hành trên một Backstage app development:

1. Cài guest provider module và đăng ký vào backend new backend system.
2. Thêm `auth.environment: development` và `auth.providers.guest: {}` vào `app-config.local.yaml`.
3. Xác nhận lệnh khởi động local nạp file local config và mở SignInPage.
4. Thêm `guest` vào danh sách provider chỉ khi `auth.environment` là `development`.
5. Đăng nhập bằng Guest và kiểm tra request tới một backend plugin được bảo vệ có Backstage token.
6. Kiểm tra guest identity là `user:development/guest` nếu không tùy chỉnh `userEntityRef`.
7. Thử gắn guest vào một Group test không có quyền nhạy cảm; quan sát ownership/permission và sau đó bỏ cấu hình thử nghiệm.
8. Thêm `auth.providers.guest: null` vào `app-config.production.yaml` và đặt `auth.environment: production`.
9. Chạy config check với production config, kiểm tra SignInPage không còn Guest và xác nhận backend từ chối guest provider ngoài development.
10. Kiểm tra deployment command không nạp `app-config.local.yaml` và không có cờ `dangerouslyAllowOutsideDevelopment: true`.

Bảng ghi nhận kết quả:

| Hạng mục | Kết quả mong đợi | Ghi nhận |
| --- | --- | --- |
| Backend guest module | Được đăng ký trong development backend | ... |
| Local config | Guest enabled, environment là development | ... |
| Local sign-in | Guest login thành công | ... |
| Backstage token | Request backend có identity guest | ... |
| Production config | Guest provider là `null` | ... |
| Production SignInPage | Không hiển thị Guest | ... |
| Production backend | Guest không thể đăng nhập | ... |
| Dangerous override | Không được bật | ... |

## 13. Checklist và tiêu chí hoàn thành

Trước khi chấp nhận cấu hình guest provider, hãy xác nhận:

- [ ] Guest được dùng cho local development hoặc môi trường development cô lập.
- [ ] Đã phân biệt guest provider hiện hành phát hành token với guest auth cũ chỉ lưu frontend state.
- [ ] Backend đã cài và đăng ký `@backstage/plugin-auth-backend-module-guest-provider` nếu dùng new backend system.
- [ ] `auth.providers.guest: {}` chỉ nằm trong config development.
- [ ] `auth.environment` là `development` trong local và `production` trong production.
- [ ] Production config đặt `auth.providers.guest: null` khi cần bảo đảm override.
- [ ] Deployment production không nạp `app-config.local.yaml`.
- [ ] Không bật `dangerouslyAllowOutsideDevelopment`.
- [ ] SignInPage chỉ hiển thị Guest ở development.
- [ ] Không gán guest vào Group có quyền quản trị hoặc quyền triển khai nhạy cảm.
- [ ] Không dùng guest để kiểm thử authorization theo từng người hoặc từng nhóm.
- [ ] Production sử dụng provider xác thực thật và sign-in resolver phù hợp.
- [ ] Đã kiểm thử cả local guest access và việc guest bị vô hiệu hóa trong production.

Người học hoàn thành chủ đề **Xác thực — Giới hạn guest provider vào môi trường phát triển phù hợp** khi có thể cài guest provider hiện hành, cấu hình nó trong local development, vô hiệu hóa rõ ràng trong production, ẩn lựa chọn Guest trên SignInPage production và giải thích vì sao guest identity không phù hợp cho authorization theo từng người dùng. Đây là bước cần thiết để **DEVOPS_BACKSTAGE** phát triển nhanh ở local mà vẫn duy trì ranh giới xác thực an toàn khi triển khai portal cho tổ chức.

## Tài liệu tham khảo

- [Backstage — Guest Authentication Provider](https://backstage.io/docs/auth/guest/provider/)
- [Backstage — Authentication](https://backstage.io/docs/auth/)
- [Backstage — Sign-in Identities and Resolvers](https://backstage.io/docs/auth/identity-resolver/)
- [Backstage — Migrating to New Auth Services](https://backstage.io/docs/tutorials/auth-service-migration/)
- [Backstage — Troubleshooting Auth](https://backstage.io/docs/auth/troubleshooting/)
