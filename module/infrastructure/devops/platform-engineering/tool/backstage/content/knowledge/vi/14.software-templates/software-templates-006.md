# Sử dụng uiSchema, field extension và bộ chọn entity hoặc repository

> **Học phần:** DEVOPS_BACKSTAGE  
> **Chương:** Software Templates  
> **Mục tiêu:** Thiết kế biểu mẫu Software Templates dễ dùng và có dữ liệu đầu vào đáng tin cậy bằng JSON Schema, uiSchema, field extensions và các picker tích hợp. Bài học áp dụng vào quy trình tạo component, chọn owner/system trong Software Catalog và chọn repository đích trên GitHub, GitLab hoặc Bitbucket.

## 1. Vai trò của biểu mẫu trong Software Templates

Software Template thu thập thông tin trước khi tạo mã nguồn, cấu hình pipeline, publish repository và đăng ký entity vào Software Catalog. Dữ liệu thường gồm tên component, owner, System, repository host, organization/project, branch và tùy chọn triển khai.

Nếu biểu mẫu chỉ dùng các ô nhập văn bản tự do, người dùng có thể nhập sai entity reference, chọn owner không tồn tại, gõ sai SCM host hoặc đưa repository vào organization ngoài phạm vi cho phép. Những lỗi này thường chỉ lộ ra khi action backend chạy.

Scaffolder dùng JSON Schema để mô tả dữ liệu đầu vào và các thuộc tính giao diện `ui:*` để chọn cách hiển thị trường. Backstage cung cấp field extension như `EntityPicker`, `OwnerPicker` và `RepoUrlPicker`. Khi các field có sẵn chưa đáp ứng nghiệp vụ, có thể xây dựng custom field extension bằng React và validation riêng.

## 2. Phân biệt JSON Schema và uiSchema

Trong `spec.parameters`, mỗi bước biểu mẫu được mô tả bằng JSON Schema kết hợp các thuộc tính giao diện:

| Thành phần | Trách nhiệm | Ví dụ |
| --- | --- | --- |
| JSON Schema | Định nghĩa cấu trúc, kiểu dữ liệu và ràng buộc | `type`, `properties`, `required`, `enum`, `pattern`, `minLength` |
| uiSchema | Điều khiển cách trường được hiển thị và tương tác | `ui:field`, `ui:widget`, `ui:options`, `ui:placeholder` |

Ví dụ JSON Schema cho tên component và môi trường:

~~~yaml
parameters:
  - title: Thông tin component
    required:
      - name
      - environment
    properties:
      name:
        title: Tên component
        type: string
        minLength: 3
        maxLength: 40
        pattern: '^[a-z0-9]+(-[a-z0-9]+)*$'
      environment:
        title: Môi trường
        type: string
        enum:
          - development
          - staging
          - production
~~~

JSON Schema giới hạn độ dài, định dạng tên và giá trị môi trường. Các quy tắc này có ý nghĩa với dữ liệu, không phụ thuộc người dùng nhập qua textbox hay picker.

### 2.1. Tùy chỉnh giao diện bằng uiSchema

Có thể bổ sung thuộc tính `ui:*` trực tiếp vào property của template:

~~~yaml
parameters:
  - title: Thông tin component
    required:
      - name
      - description
    properties:
      name:
        title: Tên component
        type: string
        pattern: '^[a-z0-9]+(-[a-z0-9]+)*$'
        ui:autofocus: true
        ui:placeholder: payments-api
        ui:help: Dùng chữ thường, số và dấu gạch ngang
      description:
        title: Mô tả
        type: string
        ui:widget: textarea
        ui:options:
          rows: 4
~~~

- `ui:autofocus` đưa focus tới trường khi biểu mẫu mở.
- `ui:placeholder` hiển thị gợi ý trong ô nhập.
- `ui:help` cung cấp hướng dẫn ngắn.
- `ui:widget: textarea` chọn widget textarea.
- `ui:options.rows` cấu hình số dòng hiển thị.

Thuộc tính giao diện không thay thế `required`, `pattern` hoặc validation. Backend vẫn cần xác thực dữ liệu khi thực thi.

### 2.2. Chọn đúng ui:widget và ui:field

| Thuộc tính | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| `ui:widget` | Chọn widget hiển thị chuẩn cho kiểu dữ liệu | `textarea`, `select`, `radio` |
| `ui:field` | Chọn field extension hoàn chỉnh | `EntityPicker`, `OwnerPicker`, `RepoUrlPicker`, custom field |
| `ui:options` | Truyền cấu hình cho widget hoặc field extension | `rows`, `catalogFilter`, `allowedHosts` |

Ví dụ widget chọn một giá trị từ enum:

~~~yaml
environment:
  title: Môi trường
  type: string
  enum:
    - development
    - staging
    - production
  ui:widget: radio
~~~

Ví dụ dùng field extension để chọn entity:

~~~yaml
owner:
  title: Owner
  type: string
  ui:field: OwnerPicker
~~~

Widget chuẩn chỉ thay đổi cách nhập giá trị. Field extension có thể truy vấn Catalog hoặc SCM, quản lý trạng thái và validation chuyên biệt.

## 3. Chọn entity bằng EntityPicker và MultiEntityPicker

`EntityPicker` hiển thị danh sách entity lấy từ Software Catalog thay cho việc nhập entity reference bằng tay.

### 3.1. EntityPicker

Ví dụ chọn một System:

~~~yaml
system:
  title: System
  type: string
  description: System mà component mới sẽ thuộc về
  ui:field: EntityPicker
  ui:options:
    catalogFilter:
      - kind: System
    defaultKind: System
    defaultNamespace: default
    allowArbitraryValues: false
~~~

Các option quan trọng:

- `catalogFilter`: lọc entity theo Catalog API, có thể dùng `kind`, `metadata.namespace`, `spec.type` hoặc annotation.
- `defaultKind`: kind mặc định khi chọn entity.
- `defaultNamespace`: namespace mặc định; thường là `default`.
- `allowArbitraryValues`: có cho phép nhập giá trị không được chọn từ Catalog hay không. Đặt `false` khi cần entity hợp lệ.
- `autoSelect`: điều khiển việc tự chọn mục đang highlight khi field mất focus.

`allowedKinds` đã deprecated trong tài liệu hiện hành; dùng `catalogFilter` cho cấu hình mới.

### 3.2. Lọc Catalog theo nhiều thuộc tính

Ví dụ chỉ hiển thị Group có `spec.type: team`:

~~~yaml
owner:
  title: Owner
  type: string
  ui:field: EntityPicker
  ui:options:
    catalogFilter:
      - kind: Group
        spec.type: team
    allowArbitraryValues: false
~~~

`catalogFilter` có thể nhận nhiều filter. Ví dụ dưới đây cho phép chọn User trong namespace `default` hoặc Group có annotation team slug:

~~~yaml
approver:
  title: Người phê duyệt
  type: string
  ui:field: EntityPicker
  ui:options:
    catalogFilter:
      - kind: User
        metadata.namespace: default
      - kind: Group
        metadata.annotations.github.com/team-slug:
          exists: true
    allowArbitraryValues: false
~~~

Nếu Catalog chưa đồng bộ User/Group hoặc entity thiếu metadata cần lọc, danh sách picker có thể trống.

### 3.3. MultiEntityPicker

Khi người dùng cần chọn nhiều entity, dùng `MultiEntityPicker` với schema kiểu array:

~~~yaml
dependencies:
  title: Các component phụ thuộc
  type: array
  items:
    type: string
  ui:field: MultiEntityPicker
  ui:options:
    catalogFilter:
      - kind: Component
        spec.type: service
    allowArbitraryValues: false
~~~

Giá trị trả về là danh sách entity reference. Template có thể dùng danh sách này để ghi `spec.dependsOn` vào `catalog-info.yaml` hoặc truyền cho action tiếp theo. Không khai báo `type: string` cho field nhiều lựa chọn; schema phải khớp kiểu dữ liệu picker trả về.

## 4. Chọn owner bằng OwnerPicker

`OwnerPicker` là picker chuyên biệt cho trường ownership. Nó hiển thị User hoặc Group có trong Catalog và hỗ trợ lọc danh sách.

Ví dụ chọn Group làm owner:

~~~yaml
owner:
  title: Owner
  type: string
  description: Đội chịu trách nhiệm cho component
  ui:field: OwnerPicker
  ui:options:
    catalogFilter:
      - kind: Group
        spec.type: team
    defaultNamespace: default
    allowArbitraryValues: false
~~~

Nếu tổ chức cho phép cá nhân sở hữu component, có thể mở rộng filter:

~~~yaml
owner:
  title: Owner
  type: string
  ui:field: OwnerPicker
  ui:options:
    catalogFilter:
      - kind: Group
      - kind: User
    allowArbitraryValues: false
~~~

Một số điểm cần nhớ:

- `OwnerPicker` trả giá trị owner để template dùng trong descriptor, thường là entity reference.
- `catalogFilter` nên giới hạn loại owner hợp lệ.
- `defaultNamespace` mặc định là `default`; khai báo rõ nếu tổ chức dùng namespace khác.
- `allowArbitraryValues: false` hữu ích khi chỉ chấp nhận owner có trong Catalog.
- Owner biểu diễn trách nhiệm; nó không tự cấp quyền cho người dùng.

Nếu owner picker không hiển thị nhóm mong muốn, kiểm tra entity Group đã được ingest chưa, namespace và `spec.type` có khớp filter không.

## 5. Chọn repository bằng RepoUrlPicker

`RepoUrlPicker` tích hợp với các SCM provider được cấu hình trong Backstage. Nó giúp người dùng chọn host, owner/organization/project và repository thay cho nhập URL tự do.

Ví dụ chỉ cho publish tới GitHub:

~~~yaml
repoUrl:
  title: Repository Location
  type: string
  ui:field: RepoUrlPicker
  ui:options:
    allowedHosts:
      - github.com
~~~

`allowedHosts` phải là host có trong cấu hình SCM integration của Backstage, ví dụ `integrations.github`, `integrations.gitlab` hoặc `integrations.bitbucketCloud`. Picker không thể cung cấp lựa chọn hợp lệ nếu host chưa được cấu hình.

### 5.1. Giới hạn tổ chức và repository đích

Có thể giới hạn host, owner và repository:

~~~yaml
repoUrl:
  title: Repository Location
  type: string
  ui:field: RepoUrlPicker
  ui:options:
    allowedHosts:
      - github.com
    allowedOwners:
      - platform-engineering
      - product-teams
    allowedRepos:
      - service-template
      - payments-api
~~~

Các option thường dùng:

| Option | Tác dụng |
| --- | --- |
| `allowedHosts` | Chỉ cho phép SCM host đã chọn |
| `allowedOrganizations` | Giới hạn organization |
| `allowedProjects` | Giới hạn project trên provider hỗ trợ |
| `allowedOwners` | Giới hạn user/group/namespace sở hữu repository |
| `allowedRepos` | Giới hạn tên repository |
| `ownerLabel`, `ownerDescription` | Tùy chỉnh nhãn và hướng dẫn cho owner/namespace |
| `repoLabel`, `repoDescription` | Tùy chỉnh nhãn và hướng dẫn cho repository |
| `disableRepoAutocomplete` | Tắt gợi ý repository và hiển thị ô nhập tên |

Chỉ khai báo option phù hợp với SCM provider mà template hỗ trợ. Ý nghĩa owner/project có thể khác giữa GitHub, GitLab và Bitbucket.

### 5.2. Dùng credential người dùng cho SCM

Khi cần publish repository thay mặt người đang đăng nhập, có thể yêu cầu user OAuth credential qua `requestUserCredentials`:

~~~yaml
repoUrl:
  title: Repository Location
  type: string
  ui:field: RepoUrlPicker
  ui:options:
    allowedHosts:
      - github.com
    requestUserCredentials:
      secretsKey: USER_OAUTH_TOKEN
      additionalScopes:
        github:
          - workflow
~~~

`secretsKey` xác định tên khóa trong template secrets context. `additionalScopes` yêu cầu thêm scope theo provider khi thao tác cần quyền bổ sung. Chỉ yêu cầu scope thật sự cần thiết.

Action publish có thể dùng credential:

~~~yaml
steps:
  - id: publish
    name: Publish repository
    action: publish:github
    input:
      repoUrl: ${{ parameters.repoUrl }}
      token: ${{ secrets.USER_OAUTH_TOKEN }}
~~~

Token được truy cập qua `secrets`, không phải `parameters`. Không hiển thị token trong form review, log hoặc output của task.

Để luồng này hoạt động, ứng dụng phải cấu hình authentication provider và `ScmAuthApi` tương ứng.

### 5.3. RepoOwnerPicker và RepoBranchPicker

Hai picker bổ sung khi biểu mẫu cần autocomplete owner hoặc branch:

~~~yaml
repoOwner:
  title: Repository Owner
  type: string
  ui:field: RepoOwnerPicker
  ui:options:
    host: github.com
    excludedOwners:
      - backstage
    requestUserCredentials:
      secretsKey: USER_OAUTH_TOKEN

repoBranch:
  title: Repository Branch
  type: string
  ui:field: RepoBranchPicker
  ui:options:
    requestUserCredentials:
      secretsKey: USER_OAUTH_TOKEN
~~~

`RepoOwnerPicker` cần `host` và `requestUserCredentials` để autocomplete. `RepoBranchPicker` cũng cần user credential để lấy danh sách branch. Có thể dùng cùng `secretsKey` phù hợp với RepoUrlPicker để chia sẻ credential trong template secrets context.

## 6. Tạo custom field extension khi picker có sẵn chưa đủ

Các picker tích hợp đáp ứng nhiều nhu cầu phổ biến. Custom field extension phù hợp khi cần:

- Bộ chọn service tier hoặc cloud region theo quy tắc nội bộ.
- Trường nhập có gợi ý từ API nội bộ.
- Validation phức tạp như kiểm tra tên chưa được sử dụng.
- Trường hiển thị dữ liệu tổng hợp nhưng chỉ lưu một giá trị chuẩn hóa.
- Bộ chọn nhiều giá trị với trải nghiệm riêng.

Field extension kết hợp ba phần:

1. **Tên field:** giá trị mà template gọi bằng `ui:field`.
2. **React component:** hiển thị input và cập nhật `formData` qua `onChange`.
3. **Validation function:** kiểm tra dữ liệu và thêm lỗi bằng `FieldValidation`.

Custom field extension chạy ở frontend để hỗ trợ nhập liệu. Backend action vẫn phải kiểm tra và xác thực dữ liệu trước khi thực hiện side effect.

### 6.1. Tạo component và validation

Ví dụ field yêu cầu tên component theo dạng kebab-case:

~~~typescript
import { FieldExtensionComponentProps } from '@backstage/plugin-scaffolder-react';
import type { FieldValidation } from '@rjsf/utils';
import TextField from '@material-ui/core/TextField';

export const KebabCaseField = ({
  onChange,
  rawErrors,
  required,
  formData,
}: FieldExtensionComponentProps<string>) => (
  <TextField
    label="Tên component"
    value={formData ?? ''}
    required={required}
    error={Boolean(rawErrors?.length)}
    helperText={rawErrors?.[0] ?? 'Ví dụ: payments-api'}
    onChange={event => onChange(event.target.value)}
  />
);

export const validateKebabCase = (
  value: string,
  validation: FieldValidation,
) => {
  const pattern = /^[a-z0-9]+(?:-[a-z0-9]+)*$/;

  if (value && !pattern.test(value)) {
    validation.addError(
      'Chỉ dùng chữ thường, số và dấu gạch ngang giữa các từ.',
    );
  }
};
~~~

Component nhận giá trị hiện tại qua `formData`, gọi `onChange` khi người dùng nhập và hiển thị lỗi qua `rawErrors`. Validation function kiểm tra định dạng và gọi `validation.addError` khi dữ liệu không hợp lệ.

Trong template, tham chiếu field extension bằng tên đã đăng ký:

~~~yaml
name:
  title: Tên component
  type: string
  ui:field: KebabCase
  ui:placeholder: payments-api
~~~

Nếu đã dùng JSON Schema `pattern` cho cùng quy tắc, hãy giữ hai quy tắc thống nhất.

### 6.2. Validation bất đồng bộ với Catalog API

Validation có thể cần tra cứu dữ liệu, ví dụ xác nhận entity reference đã tồn tại. Field extension có thể dùng API thông qua `ApiHolder` trong validation context:

~~~typescript
import type { FieldValidation } from '@rjsf/utils';
import type { ApiHolder } from '@backstage/core-plugin-api';
import { catalogApiRef } from '@backstage/plugin-catalog-react';

export const validateCatalogEntity = async (
  value: string,
  validation: FieldValidation,
  context: { apiHolder: ApiHolder },
) => {
  if (!value) {
    return;
  }

  const catalogApi = context.apiHolder.get(catalogApiRef);
  const entity = await catalogApi?.getEntityByRef(value);

  if (!entity) {
    validation.addError('Entity không tồn tại trong Software Catalog.');
  }
};
~~~

Validation bất đồng bộ phù hợp với kiểm tra phụ thuộc vào Catalog hoặc API nội bộ. Cần xử lý trường hợp API không sẵn sàng, lỗi mạng và quyền truy cập. Không dùng frontend validation làm bảo đảm duy nhất vì dữ liệu có thể thay đổi sau khi form được kiểm tra; backend action cần kiểm tra lại khi thực thi.

## 7. Đăng ký custom field extension trong Backstage

Cách đăng ký phụ thuộc frontend system mà ứng dụng đang sử dụng. Backstage có hướng dẫn riêng cho new frontend system và old frontend system.

### 7.1. New frontend system

Trong frontend system mới, tài liệu hiện hành dùng `FormFieldBlueprint` và `createFormField` từ alpha entry point của package Scaffolder React:

~~~typescript
import {
  FormFieldBlueprint,
  createFormField,
} from '@backstage/plugin-scaffolder-react/alpha';

import {
  KebabCaseField,
  validateKebabCase,
} from './KebabCaseField';

export const KebabCaseFieldExtension = FormFieldBlueprint.make({
  name: 'kebab-case-field',
  params: {
    field: async () =>
      createFormField({
        name: 'KebabCase',
        component: KebabCaseField,
        validation: validateKebabCase,
      }),
  },
});
~~~

Tạo frontend module cho plugin Scaffolder:

~~~typescript
import { createFrontendModule } from '@backstage/frontend-plugin-api';
import { KebabCaseFieldExtension } from './KebabCaseFieldExtension';

export const scaffolderCustomizations = createFrontendModule({
  pluginId: 'scaffolder',
  extensions: [KebabCaseFieldExtension],
});
~~~

Đưa module vào `createApp`:

~~~typescript
import { createApp } from '@backstage/frontend-defaults';
import { scaffolderCustomizations } from './scaffolder/scaffolderModule';

const app = createApp({
  features: [scaffolderCustomizations],
});

export default app.createRoot();
~~~

Sau khi module được nạp, template có thể dùng `ui:field: KebabCase`.

### 7.2. Old frontend system

Ứng dụng cũ thường đăng ký field extension qua plugin Scaffolder:

~~~typescript
const customFieldExtension = scaffolderPlugin.provide(
  createScaffolderFieldExtension({
    name: 'KebabCase',
    component: KebabCaseField,
    validation: validateKebabCase,
  }),
);
~~~

Đây là hướng dẫn cho old frontend system. Import path và API có thể đã được di chuyển hoặc đánh dấu deprecated trong phiên bản mới. Không trộn cách đăng ký của hai frontend system; xác định kiến trúc app hiện tại và dùng đúng tài liệu tương ứng.

## 8. Dùng ui:options cho custom field

Custom field có thể nhận cấu hình riêng từ `ui:options`. Ví dụ một field cho phép tổ chức cấu hình tiền tố tên service:

~~~yaml
serviceName:
  title: Tên service
  type: string
  ui:field: ServiceNamePicker
  ui:options:
    prefix: team-
    maxLength: 40
~~~

Trong component, đọc các option từ `uiSchema['ui:options']`. Nên định nghĩa schema cho option để kiểm tra kiểu và tạo tài liệu rõ ràng cho người viết template.

Với new frontend system, `createFormField` hỗ trợ khai báo schema của extension. Tài liệu Backstage hiện hành minh họa `makeFieldSchemaFromZod` để sinh schema và type từ cùng một định nghĩa Zod:

~~~typescript
import { z } from 'zod/v3';
import { makeFieldSchemaFromZod } from '@backstage/plugin-scaffolder';

const serviceNameSchema = makeFieldSchemaFromZod(
  z.string(),
  z.object({
    prefix: z.string().optional(),
    maxLength: z.number().int().positive().optional(),
  }),
);

export const ServiceNamePickerSchema = serviceNameSchema.schema;
export type ServiceNamePickerProps = typeof serviceNameSchema.type;
~~~

Các option cần có default hợp lý và validation. Không để `ui:options` chứa credential hoặc dữ liệu bí mật; đây là cấu hình của biểu mẫu và có thể được đọc từ template definition.

## 9. Kết hợp picker trong một Software Template hoàn chỉnh

Ví dụ sau tạo component mới, yêu cầu owner và system hợp lệ, chọn repository GitHub trong organization được cho phép và đăng ký entity sau khi publish.

~~~yaml
apiVersion: scaffolder.backstage.io/v1beta3
kind: Template
metadata:
  name: create-service
  title: Tạo service mới
  description: Tạo repository và đăng ký component vào Catalog
spec:
  owner: group:default/platform
  type: service
  parameters:
    - title: Thông tin component
      required:
        - name
        - owner
        - system
      properties:
        name:
          title: Tên component
          type: string
          pattern: '^[a-z0-9]+(-[a-z0-9]+)*$'
          ui:field: KebabCase
          ui:placeholder: payments-api
        owner:
          title: Owner
          type: string
          ui:field: OwnerPicker
          ui:options:
            catalogFilter:
              - kind: Group
                spec.type: team
            allowArbitraryValues: false
        system:
          title: System
          type: string
          ui:field: EntityPicker
          ui:options:
            catalogFilter:
              - kind: System
            defaultKind: System
            allowArbitraryValues: false

    - title: Repository
      required:
        - repoUrl
      properties:
        repoUrl:
          title: Repository Location
          type: string
          ui:field: RepoUrlPicker
          ui:options:
            allowedHosts:
              - github.com
            allowedOrganizations:
              - platform-engineering
            requestUserCredentials:
              secretsKey: USER_OAUTH_TOKEN

  steps:
    - id: fetch
      name: Tạo nội dung từ skeleton
      action: fetch:template
      input:
        url: ./skeleton
        values:
          name: ${{ parameters.name }}
          owner: ${{ parameters.owner }}
          system: ${{ parameters.system }}

    - id: publish
      name: Publish repository
      action: publish:github
      input:
        repoUrl: ${{ parameters.repoUrl }}
        token: ${{ secrets.USER_OAUTH_TOKEN }}
        description: Service ${{ parameters.name }}

    - id: register
      name: Đăng ký Catalog
      action: catalog:register
      input:
        repoContentsUrl: ${{ steps.publish.output.repoContentsUrl }}
        catalogInfoPath: /catalog-info.yaml

  output:
    links:
      - title: Repository
        url: ${{ steps.publish.output.remoteUrl }}
      - title: Mở trong Catalog
        entityRef: ${{ steps.register.output.entityRef }}
~~~

Ví dụ giả định ứng dụng đã đăng ký các action tương ứng, GitHub integration và OAuth provider cần thiết. `KebabCase` là custom field đã được đăng ký ở frontend. Skeleton phải sử dụng các giá trị `name`, `owner`, `system` để tạo descriptor đúng schema Catalog.

## 10. Dùng field Secret đúng cách

Một số biểu mẫu cần nhận mật khẩu, token hoặc credential. Không nên dùng một textbox thông thường rồi nghĩ rằng `ui:widget: password` đủ bảo vệ dữ liệu.

Scaffolder có field tích hợp `Secret` để đưa giá trị vào template secrets context:

~~~yaml
parameters:
  - title: Thông tin xác thực
    properties:
      deployToken:
        title: Deployment token
        type: string
        ui:field: Secret
~~~

Trong action, truy cập bằng:

~~~yaml
steps:
  - id: deploy
    name: Deploy
    action: company:deploy
    input:
      token: ${{ secrets.deployToken }}
~~~

Giá trị secret được xử lý riêng và được che trong review step; không truy cập nó qua `parameters.deployToken`. Tránh ghi secret vào task output, log hoặc generated repository. Các action backend vẫn cần bảo vệ và không ghi token ra log.

## 11. Phụ thuộc giữa các trường và nhiều bước biểu mẫu

Một template có thể chia `spec.parameters` thành nhiều bước để người dùng hoàn thành lần lượt:

1. Thông tin component.
2. Owner và System.
3. Repository.
4. Tùy chọn triển khai.

Mỗi bước có JSON Schema riêng. Custom field có thể đọc dữ liệu từ field khác qua form context, nhưng cách này tạo coupling giữa các phần của biểu mẫu và nên hạn chế khi có thể.

Nếu cần điều khiển hiển thị bước theo câu trả lời, dùng cơ chế điều kiện `when` của form step theo tài liệu phiên bản đang dùng. Phân biệt điều kiện hiển thị form ở frontend với điều kiện thực thi step trong backend; chúng có vai trò khác nhau.

Nguyên tắc thiết kế:

- Gom các trường có cùng ngữ cảnh vào một bước.
- Đặt required field và validation ở đúng bước.
- Dùng `catalogFilter` để lọc entity thay vì đọc mọi entity rồi lọc thủ công ở component.
- Tránh custom field phụ thuộc nhiều trường khác nếu có thể chuẩn hóa input thành một field độc lập.
- Không dùng điều kiện ẩn field làm cơ chế authorization.
- Backend phải kiểm tra lại các tham số quyết định tài nguyên hoặc hành động được thực thi.

## 12. Kiểm tra, preview và xử lý lỗi

### 12.1. Preview template

Trước khi đưa template vào Catalog, kiểm tra:

- Template YAML hợp lệ và `apiVersion` đúng.
- Mỗi property có type đúng với field extension.
- Tên trong `ui:field` trùng tên extension đã đăng ký.
- `ui:options` đúng schema của picker/extension.
- Required field và JSON Schema validation hoạt động.
- Giá trị form được truyền đúng vào `fetch:template`, publish action và Catalog register.

Có thể dùng giao diện Scaffolder và chức năng preview/dry-run phù hợp với phiên bản để xem biểu mẫu, kiểm tra giá trị và mô phỏng action.

### 12.2. Custom Field Explorer

Backstage cung cấp Custom Field Explorer tại route mặc định `/create/edit` trong cấu hình được tài liệu hướng dẫn. Công cụ này giúp xem field extension, thử nhập dữ liệu và kiểm tra validation trước khi nhúng vào template hoàn chỉnh.

Để custom field có thể được khám phá cùng option, khai báo schema cho giá trị trả về và `ui:options` của extension. Với new frontend system, làm theo hướng dẫn `FormFieldBlueprint` và schema tương ứng.

### 12.3. Các lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Field hiện textbox thường | `ui:field` sai tên hoặc extension chưa được đăng ký | Kiểm tra extension registration và tên field |
| Picker không có lựa chọn | Catalog rỗng, filter sai hoặc thiếu quyền đọc | Kiểm tra Catalog entity, namespace, kind và filter |
| Owner không xuất hiện | Group/User không tồn tại hoặc `spec.type` không khớp | Kiểm tra provider và `catalogFilter` |
| EntityPicker nhận giá trị lạ | `allowArbitraryValues` đang bật | Đặt `false` nếu chỉ nhận entity đã tồn tại |
| RepoUrlPicker không có host | Host chưa có trong `integrations` hoặc `allowedHosts` sai | Kiểm tra SCM integration và host |
| RepoOwnerPicker không autocomplete | Thiếu `host` hoặc user credential | Cấu hình `host`, `requestUserCredentials` và ScmAuthApi |
| RepoBranchPicker không có branch | Thiếu credential hoặc repository chưa xác định đúng | Kiểm tra user OAuth, host và repository |
| Publish action bị 401/403 | Token hết hạn hoặc thiếu permission | Kiểm tra OAuth scope, SCM permission và credential mode |
| Template báo field không hợp lệ | JSON Schema type không khớp dữ liệu picker | Sửa `type`, `items`, `required` |
| Custom validation không chạy | Extension chưa đăng ký hoặc validation signature sai | Kiểm tra module, component và validator |
| Validation Catalog API luôn lỗi | API holder không có catalogApiRef hoặc API lỗi | Kiểm tra API registration, quyền và network |
| Secret xuất hiện trong output | Đọc từ parameters hoặc ghi vào log | Dùng `ui:field: Secret`, `secrets` context và redaction |

## 13. Bài thực hành: tạo form chọn owner, system và repository

### Mục tiêu

Tạo template `create-service` để người dùng nhập tên component đúng quy ước, chọn Group owner từ Catalog, chọn System, chọn GitHub organization và repository đích, sau đó publish skeleton và đăng ký entity mới.

### Các bước

1. Khai báo `spec.parameters` với JSON Schema cho name, owner, system và repoUrl.
2. Dùng `pattern` để kiểm tra tên component.
3. Dùng `OwnerPicker` với `catalogFilter` chỉ hiển thị Group có `spec.type: team`.
4. Dùng `EntityPicker` với filter `kind: System`.
5. Dùng `RepoUrlPicker` giới hạn `allowedHosts` là `github.com` và organization lab.
6. Cấu hình `requestUserCredentials` nếu publish action dùng token người dùng.
7. Đăng ký custom field `KebabCase` nếu muốn validation trực tiếp trong form.
8. Viết bước `fetch:template`, `publish:github` và `catalog:register`.
9. Chạy preview, kiểm tra form và thử các giá trị hợp lệ/không hợp lệ.
10. Chạy template trong repository lab và xác minh entity xuất hiện trong Catalog.

### Ma trận kiểm thử

| Trường hợp | Kết quả mong đợi |
| --- | --- |
| Tên `payments-api` | Hợp lệ |
| Tên `Payments API` | Bị validation từ chối |
| Owner là Group tồn tại | Được chọn |
| Owner tự nhập không có trong Catalog | Bị từ chối khi `allowArbitraryValues: false` |
| System tồn tại | Được chọn |
| Repository ở host không cho phép | Không được chọn hoặc bị từ chối |
| User không cấp SCM OAuth credential | Publish yêu cầu xác thực thất bại rõ ràng |
| Token thiếu quyền tạo repository | Publish action trả lỗi; không đăng ký entity giả |
| Template chạy thành công | Repository được tạo và entity được đăng ký |

### Tiêu chí hoàn thành

- Form hiển thị đúng widget/picker.
- Owner và System trả về entity reference hợp lệ.
- Repository URL tuân theo allowlist.
- Custom field đã đăng ký và validation hoạt động.
- Dữ liệu form được truyền đúng tới action.
- Credential đi qua secrets context, không nằm trong parameters hoặc log.
- Backend action kiểm tra quyền và dữ liệu trước khi tạo repository.

## 14. Những sai lầm cần tránh

- **Nhầm JSON Schema với uiSchema:** UI đẹp không thay thế validation dữ liệu.
- **Dùng `ui:widget` thay cho `ui:field`:** widget chuẩn không cung cấp logic truy vấn Catalog/SCM như field extension.
- **Dùng `allowedKinds`:** option đã deprecated; dùng `catalogFilter`.
- **Cho phép arbitrary values không cần thiết:** entity reference có thể trỏ tới đối tượng không tồn tại.
- **Quên SCM integration:** `RepoUrlPicker` cần host được khai báo trong integration.
- **Thiếu user OAuth flow:** autocomplete/publish theo user cần authentication provider và ScmAuthApi.
- **Nhầm token trong parameters với secrets:** secret phải được lấy từ `secrets` context.
- **Chỉ validation ở frontend:** API và action backend vẫn cần kiểm tra dữ liệu.
- **Đăng ký field extension sai frontend system:** old và new frontend system có cách wiring khác nhau.
- **Custom field phụ thuộc quá nhiều trường khác:** biểu mẫu trở nên khó bảo trì.
- **Coi picker là cơ chế phân quyền:** filter giao diện không thay thế authorization ở backend.

## 15. Checklist trước khi phát hành Software Template

- [ ] JSON Schema khai báo type, required và constraint cho mọi field.
- [ ] uiSchema chỉ điều khiển trình bày và widget.
- [ ] `ui:widget` và `ui:field` được dùng đúng mục đích.
- [ ] `ui:options` phù hợp với field extension tương ứng.
- [ ] EntityPicker/MultiEntityPicker dùng catalogFilter đúng.
- [ ] OwnerPicker chỉ hiển thị owner hợp lệ.
- [ ] allowArbitraryValues được tắt nếu cần entity có thật.
- [ ] RepoUrlPicker chỉ cho phép host, organization và owner được phê duyệt.
- [ ] SCM integrations và auth provider được cấu hình.
- [ ] requestUserCredentials chỉ yêu cầu scope cần thiết.
- [ ] Token được truyền qua secrets context, không qua parameters.
- [ ] Custom field có component, validation và schema option khi cần.
- [ ] Field extension được đăng ký đúng frontend system.
- [ ] Validation bất đồng bộ xử lý lỗi API và timeout.
- [ ] Backend action kiểm tra lại dữ liệu và quyền trước side effect.
- [ ] Đã preview và test cả input hợp lệ lẫn không hợp lệ.
- [ ] Task log và output không làm lộ credential.

## Tài liệu tham khảo

- [Backstage — Writing Templates](https://backstage.io/docs/features/software-templates/writing-templates/): JSON Schema, uiSchema, form steps, RepoUrlPicker, OwnerPicker và user OAuth token.
- [Backstage — ui:options Examples](https://backstage.io/docs/features/software-templates/ui-options-examples/): cấu hình EntityPicker, MultiEntityPicker, OwnerPicker và các repository picker.
- [Backstage — Writing Custom Field Extensions](https://backstage.io/docs/features/software-templates/writing-custom-field-extensions/): component, validation, async validation và đăng ký field extension trong new frontend system.
- [Backstage — Writing Custom Field Extensions (Old Frontend System)](https://backstage.io/docs/features/software-templates/writing-custom-field-extensions--old/): cách đăng ký trong ứng dụng dùng old frontend system.
- [Backstage — Software Templates](https://backstage.io/docs/features/software-templates/): tổng quan Scaffolder và vòng đời tạo component.
- [React JSON Schema Form](https://rjsf-team.github.io/react-jsonschema-form/): JSON Schema, uiSchema và widget được dùng trong form.

> **Lưu ý phiên bản:** Software Templates dùng `scaffolder.backstage.io/v1beta3` trong các ví dụ. Field extension API và cách đăng ký phụ thuộc frontend system; tài liệu new frontend system hiện dùng `FormFieldBlueprint`/`createFormField`, trong khi old frontend system dùng cơ chế `scaffolderPlugin.provide`. Kiểm tra package và phiên bản mà ứng dụng Backstage đang khóa trước khi áp dụng.
