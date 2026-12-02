# Kiểm tra dữ liệu đầu vào và ràng buộc giữa các trường

## 1. Mục tiêu bài học

Software Templates của Backstage thu thập thông tin từ lập trình viên trước khi chạy các action tạo repository, sinh mã nguồn, đăng ký Component vào Software Catalog hoặc triển khai hạ tầng. Chất lượng dữ liệu đầu vào ảnh hưởng trực tiếp đến kết quả: tên service không hợp lệ có thể làm hỏng tên repository; owner sai khiến Catalog không tìm được nhóm chịu trách nhiệm; chọn cloud provider nhưng thiếu cấu hình tương ứng có thể làm action thất bại.

Scaffolder mô tả biểu mẫu bằng JSON Schema trong `spec.parameters`. Schema xác định kiểu dữ liệu, trường bắt buộc, miền giá trị và các điều kiện giữa những trường. Các thuộc tính giao diện như `ui:field`, `ui:widget` và `ui:options` giúp chọn control phù hợp hoặc bổ sung picker có khả năng tra cứu Catalog. Khi quy tắc phức tạp hơn, có thể dùng `dependencies`, `if/then/else`, `when` cho từng bước biểu mẫu hoặc custom field extension có hàm validation.

Bài học thuộc chương **Software Templates** của module **DEVOPS_BACKSTAGE**. Module kết hợp Software Catalog, metadata sở hữu, Software Templates và TechDocs thành trải nghiệm tự phục vụ; do đó biểu mẫu cần thu thập dữ liệu nhất quán ngay từ đầu. Sau bài này, bạn có thể:

- Giải thích vai trò của `spec.parameters` và mối liên hệ giữa JSON Schema với giao diện form.
- Xác thực trường bằng `type`, `required`, `enum`, `pattern` và giới hạn độ dài, số lượng, giá trị.
- Thiết kế điều kiện giữa các trường bằng `dependencies` và `if/then/else`.
- Hiển thị các bước nhập liệu theo lựa chọn trước đó bằng `when`.
- Dùng `OwnerPicker` và `RepoUrlPicker` để chọn dữ liệu từ Catalog hoặc SCM.
- Viết custom field extension và validation đồng bộ/bất đồng bộ khi cần kiểm tra nghiệp vụ.
- Phân biệt validation form, kiểm tra tại backend action và kiểm soát quyền.
- Kiểm thử các trường hợp hợp lệ, không hợp lệ và các nhánh điều kiện trước khi phát hành template.

## 2. Biểu mẫu đầu vào trong Software Templates

### 2.1. `spec.parameters` là hợp đồng dữ liệu của form

Một template thường có cấu trúc:

```yaml
apiVersion: scaffolder.backstage.io/v1beta3
kind: Template
metadata:
  name: create-service
  title: Tạo service mới
  description: Khởi tạo repository và đăng ký service vào Catalog
spec:
  owner: group:default/platform
  type: service
  parameters:
    - title: Thông tin service
      required:
        - name
      properties:
        name:
          title: Tên service
          type: string
  steps:
    - id: log
      name: Kiểm tra thông tin
      action: debug:log
      input:
        message: Tạo service ${{ parameters.name }}
```

`spec.parameters` có thể là một FormStep hoặc một mảng FormStep. Mỗi step mô tả một schema cho nhóm trường và được hiển thị theo trình tự trong wizard của Scaffolder. Scaffolder dựa trên JSON Schema để xác định dữ liệu hợp lệ; các thuộc tính `ui:*` bổ sung cách trình bày và control.

Một số thuộc tính thường gặp:

- `type` xác định kiểu dữ liệu.
- `required` liệt kê các thuộc tính bắt buộc trong object của step.
- `properties` khai báo từng trường.
- `default` cung cấp giá trị ban đầu.
- `description` giải thích yêu cầu nhập.
- `ui:field` thay input mặc định bằng custom field extension.
- `ui:widget` chọn kiểu widget như textarea, radio hoặc checkboxes.

Dữ liệu người dùng nhập được truy cập trong template qua biểu thức `${{ parameters.name }}`. Biểu thức đơn lẻ giữ nguyên kiểu kết quả: boolean vẫn là boolean, array vẫn là array. Nếu ghép biểu thức với văn bản khác, kết quả thường trở thành chuỗi. Hãy giữ đúng kiểu dữ liệu khi truyền input cho action.

### 2.2. Tách các bước theo nhóm thông tin

Không nên đưa tất cả trường vào một form dài nếu chúng thuộc các giai đoạn khác nhau. Một template tạo service có thể chia thành:

1. Thông tin service: tên, mô tả, owner và loại service.
2. Nền tảng chạy: cloud provider, region và môi trường.
3. Repository: host, organization, repository name và branch.
4. Tùy chọn: database, CI, monitoring và tài liệu.

Việc chia step giúp người dùng hiểu dữ liệu cần nhập ở từng giai đoạn. Những lựa chọn ở step trước có thể điều khiển step sau bằng `when`; các điều kiện hợp lệ của dữ liệu vẫn cần được khai báo trong schema.

### 2.3. JSON Schema và UI Schema

JSON Schema định nghĩa **dữ liệu nào hợp lệ**; UI Schema định nghĩa **người dùng nhập dữ liệu đó bằng cách nào**.

| Nhóm thuộc tính | Ví dụ | Tác dụng |
| --- | --- | --- |
| Schema | `type`, `required`, `enum` | Kiểm tra kiểu, tính bắt buộc và giá trị cho phép |
| Schema | `minLength`, `maxLength`, `pattern` | Giới hạn chuỗi |
| Schema | `minimum`, `maximum`, `multipleOf` | Giới hạn số |
| Schema | `minItems`, `maxItems`, `uniqueItems` | Kiểm tra array |
| Schema | `dependencies`, `if`, `then`, `else` | Ràng buộc giữa các trường |
| UI Schema | `ui:widget`, `ui:field` | Chọn control hoặc custom field |
| UI Schema | `ui:options`, `ui:help`, `ui:placeholder` | Tùy chỉnh cách sử dụng và hướng dẫn |
| UI Schema | `ui:order`, `ui:autofocus` | Sắp xếp và cải thiện trải nghiệm nhập |

Thuộc tính giao diện không thay thế quy tắc schema. Ví dụ, hiển thị radio button cho trường boolean không làm cho trường đó bắt buộc; cần khai báo `required` nếu người dùng phải cung cấp giá trị.

## 3. Kiểm tra từng trường bằng JSON Schema

### 3.1. Trường bắt buộc và kiểu dữ liệu

Ví dụ khai báo thông tin service:

```yaml
parameters:
  - title: Thông tin service
    required:
      - name
      - description
      - owner
    properties:
      name:
        title: Tên service
        type: string
      description:
        title: Mô tả
        type: string
      owner:
        title: Nhóm sở hữu
        type: string
```

`required` đặt ở cấp object của step và liệt kê tên các thuộc tính bắt buộc. Nếu một trường không có trong danh sách này, người dùng có thể bỏ trống trừ khi một quy tắc khác yêu cầu nó.

Kiểu dữ liệu cần khớp với action sẽ nhận:

| JSON Schema type | Giá trị ví dụ | Sử dụng |
| --- | --- | --- |
| `string` | `payments-api` | Tên, mô tả, URL, entity reference |
| `number` | `3.5` | CPU, dung lượng hoặc tỷ lệ |
| `integer` | `3` | Số replica, số worker |
| `boolean` | `true` | Bật/tắt tính năng |
| `array` | `[staging, production]` | Danh sách môi trường hoặc feature |
| `object` | `{region: ap-southeast-1}` | Nhóm cấu hình có cấu trúc |

Không khai báo mọi dữ liệu là string chỉ để form dễ nhập. Nếu action mong đợi boolean hoặc number mà template truyền chuỗi, việc so sánh điều kiện hoặc xử lý input có thể sai.

### 3.2. Giới hạn độ dài và định dạng chuỗi

Các ràng buộc thường dùng:

- `minLength`: số ký tự tối thiểu.
- `maxLength`: số ký tự tối đa.
- `pattern`: biểu thức chính quy mà chuỗi phải khớp.
- `format`: định dạng chuẩn như URI hoặc email nếu validator và cấu hình hỗ trợ.

Ví dụ tên service chỉ dùng chữ thường, số và dấu gạch nối; bắt đầu bằng chữ cái:

```yaml
name:
  title: Tên service
  type: string
  minLength: 3
  maxLength: 40
  pattern: '^[a-z][a-z0-9]*(-[a-z0-9]+)*$'
  description: Chữ thường, số và dấu gạch nối; bắt đầu bằng chữ cái
```

| Giá trị | Kết quả | Lý do |
| --- | --- | --- |
| `payments-api` | Hợp lệ | Chữ thường và dấu gạch nối đúng vị trí |
| `orders2` | Hợp lệ | Kết thúc bằng chữ số |
| `Payments-API` | Không hợp lệ | Có chữ hoa |
| `-payments` | Không hợp lệ | Bắt đầu bằng dấu gạch nối |
| `payments_api` | Không hợp lệ | Có dấu gạch dưới |
| `ab` | Không hợp lệ | Ngắn hơn `minLength` |

Biểu thức chính quy cần được kiểm tra với các tên thực tế của tổ chức. Nếu tên repository, package hoặc Kubernetes resource có quy tắc khác nhau, hãy dùng các trường riêng với pattern tương ứng thay vì dùng một regex chung cho mọi loại tên.

### 3.3. Enum và giá trị số

`enum` giới hạn lựa chọn trong một danh sách cố định. Với số, có thể dùng `minimum`, `maximum` và `multipleOf`.

```yaml
environment:
  title: Môi trường
  type: string
  enum:
    - development
    - staging
    - production
  default: development

replicas:
  title: Số replica
  type: integer
  minimum: 1
  maximum: 12
  default: 2
```

Danh sách enum đảm bảo người dùng không nhập tùy ý tên môi trường. Giá trị default giúp form có lựa chọn khởi đầu nhưng không thay thế việc xác định trường có bắt buộc hay không.

### 3.4. Kiểm tra array và object

Khi người dùng chọn nhiều môi trường hoặc nhập nhiều endpoint, cần giới hạn số lượng và kiểm tra từng phần tử.

```yaml
environments:
  title: Môi trường cần tạo
  type: array
  minItems: 1
  maxItems: 3
  uniqueItems: true
  items:
    type: string
    enum:
      - development
      - staging
      - production
  ui:widget: checkboxes

ports:
  title: Cổng ứng dụng
  type: array
  minItems: 1
  uniqueItems: true
  items:
    type: integer
    minimum: 1
    maximum: 65535
```

`uniqueItems` ngăn người dùng chọn trùng một giá trị. Với array object, khai báo `items.type: object` và `items.properties` để kiểm tra từng bản ghi, ví dụ danh sách database có tên, engine và version.

### 3.5. Hiển thị thông báo lỗi dễ hiểu

Khi validation thất bại, người dùng cần biết trường nào sai và cách sửa. Có thể dùng `description`, `ui:help` và thông báo lỗi tùy chỉnh được hỗ trợ bởi AJV errors.

```yaml
name:
  title: Tên service
  type: string
  maxLength: 30
  pattern: '^[a-z][a-z0-9-]*$'
  ui:help: Ví dụ hợp lệ: orders-api
errorMessage:
  properties:
    name: Tên service tối đa 30 ký tự, chỉ dùng chữ thường, số và dấu gạch nối
```

Thông báo cần chỉ ra quy tắc cụ thể. Tránh những câu chung chung như “Dữ liệu không hợp lệ” vì người dùng không biết cần sửa điều gì.

## 4. Ràng buộc giữa các trường bằng dependencies

### 4.1. Khi một lựa chọn làm phát sinh trường khác

Ví dụ, người dùng chọn có database hay không. Nếu bật database, form cần thêm trường database name và database engine; nếu tắt thì không yêu cầu các trường này.

JSON Schema có thể sử dụng `dependencies` kết hợp `if/then`:

```yaml
parameters:
  - title: Cấu hình database
    properties:
      enableDatabase:
        title: Tạo database?
        type: boolean
        default: false
    dependencies:
      enableDatabase:
        allOf:
          - if:
              properties:
                enableDatabase:
                  const: true
            then:
              properties:
                databaseName:
                  title: Tên database
                  type: string
                  pattern: '^[a-z][a-z0-9_]*$'
                databaseEngine:
                  title: Database engine
                  type: string
                  enum:
                    - PostgreSQL
                    - MySQL
              required:
                - databaseName
                - databaseEngine
```

Khi `enableDatabase` là true, schema bổ sung hai trường và yêu cầu người dùng nhập cả hai. Nếu false, các trường phụ thuộc không bắt buộc theo nhánh điều kiện này.

### 4.2. Kết hợp nhiều điều kiện

Một form có thể có nhiều lựa chọn độc lập, ví dụ bật database và bật cache. Mỗi điều kiện có thể bổ sung các trường riêng:

```yaml
parameters:
  - title: Tùy chọn hạ tầng
    ui:order:
      - enableDatabase
      - databaseName
      - enableCache
      - cacheSize
    properties:
      enableDatabase:
        type: boolean
        title: Tạo database?
        default: false
      enableCache:
        type: boolean
        title: Tạo cache?
        default: false
    dependencies:
      enableDatabase:
        allOf:
          - if:
              properties:
                enableDatabase:
                  const: true
            then:
              properties:
                databaseName:
                  type: string
                  title: Tên database
              required:
                - databaseName
      enableCache:
        allOf:
          - if:
              properties:
                enableCache:
                  const: true
            then:
              properties:
                cacheSize:
                  type: integer
                  title: Dung lượng cache (MB)
                  minimum: 64
                  maximum: 8192
              required:
                - cacheSize
```

`ui:order` kiểm soát thứ tự hiển thị trường. Nó không thay đổi điều kiện validation hoặc dữ liệu được gửi.

### 4.3. Dùng if, then, else để ràng buộc giá trị

Nếu trường phụ thuộc đã được khai báo trong schema và chỉ cần thay đổi điều kiện bắt buộc hoặc giới hạn, `if/then/else` có thể diễn tả trực tiếp quy tắc.

Ví dụ production yêu cầu số replica tối thiểu là 2; môi trường khác cho phép 1:

```yaml
parameters:
  - title: Cấu hình triển khai
    required:
      - environment
      - replicas
    properties:
      environment:
        type: string
        enum:
          - development
          - staging
          - production
      replicas:
        type: integer
        minimum: 1
        maximum: 12
    allOf:
      - if:
          properties:
            environment:
              const: production
        then:
          properties:
            replicas:
              minimum: 2
```

Quy tắc này kiểm tra mối quan hệ giữa môi trường và số replica. Khi chọn production và nhập 1, schema không hợp lệ; khi nhập từ 2 trở lên, trường đạt ràng buộc.

### 4.4. Phân biệt ràng buộc dữ liệu với hiển thị giao diện

`dependencies` và `if/then/else` là quy tắc JSON Schema. Chúng ảnh hưởng việc trường có xuất hiện trong schema và dữ liệu nào hợp lệ. Các thuộc tính `ui:*` chủ yếu điều khiển cách trình bày.

Không dùng việc ẩn một trường làm bằng chứng rằng dữ liệu đó đã được kiểm tra. Nếu action yêu cầu một trường khi bật tính năng, schema cần yêu cầu trường đó theo điều kiện tương ứng.

## 5. Hiển thị step theo lựa chọn bằng when

### 5.1. Khi cần wizard nhiều bước

Nếu `spec.parameters` là một mảng nhiều FormStep, có thể dùng `when` để hiển thị một step dựa trên giá trị của step trước. Ví dụ người dùng chọn cloud provider, sau đó chỉ nhập cấu hình dành cho provider đó.

```yaml
parameters:
  - title: Chọn cloud provider
    required:
      - cloudProvider
    properties:
      cloudProvider:
        title: Cloud provider
        type: string
        enum:
          - AWS
          - GCP
          - Azure

  - title: Cấu hình AWS
    when: ${{ parameters.cloudProvider === 'AWS' }}
    required:
      - awsRegion
    properties:
      awsRegion:
        title: AWS region
        type: string
        enum:
          - ap-southeast-1
          - ap-southeast-2

  - title: Cấu hình GCP
    when: ${{ parameters.cloudProvider === 'GCP' }}
    required:
      - gcpProjectId
    properties:
      gcpProjectId:
        title: GCP project ID
        type: string
        minLength: 6

  - title: Cấu hình Azure
    when: ${{ parameters.cloudProvider === 'Azure' }}
    required:
      - azureSubscriptionId
    properties:
      azureSubscriptionId:
        title: Azure subscription ID
        type: string
```

`when` dùng biểu thức template `${{ }}`. Trong ví dụ, chỉ step phù hợp với lựa chọn cloud provider được hiển thị trong wizard; các trường thuộc step bị ẩn được loại khỏi parameter data gửi tới các bước thực thi.

### 5.2. Những biểu thức có thể dùng

`when` hỗ trợ các biểu thức so sánh và logic thường gặp:

| Biểu thức | Ý nghĩa |
| --- | --- |
| `${{ parameters.provider === 'AWS' }}` | Bằng giá trị AWS |
| `${{ parameters.provider !== 'AWS' }}` | Khác AWS |
| `${{ parameters.enableDatabase }}` | Kiểm tra giá trị truthy |
| `${{ not parameters.enableDatabase }}` | Phủ định boolean |
| `${{ parameters.enabled and parameters.count > 1 }}` | Kết hợp nhiều điều kiện |
| `${{ parameters.provider \| lower in ["aws", "gcp"] }}` | Kiểm tra thành viên sau khi chuyển chữ thường |

Các điều kiện `when` sử dụng cú pháp Nunjitsu tương thích một phần với Nunjucks. Custom filter và global tùy chỉnh không có sẵn trong điều kiện step này. Khi biểu thức không hợp lệ, step vẫn hiển thị và validation của nó vẫn được áp dụng.

### 5.3. Lưu ý khi ẩn step

Khi người dùng chuyển lựa chọn làm một step bị ẩn:

- Giá trị đã nhập ở step đó được giữ lại trong trạng thái wizard.
- Các giá trị của step ẩn bị loại khỏi parameter cuối cùng gửi vào `spec.steps`.
- Nếu người dùng quay lại và chọn lại provider cũ, giá trị đã nhập có thể được khôi phục.
- Những field được chia sẻ với step đang hiển thị vẫn được giữ lại theo quy tắc lọc của Scaffolder.

Một điểm quan trọng: **field được tham chiếu trong `when` nên được xác thực ở một step không điều kiện trước đó**. Vì `when` cũng ảnh hưởng đến những step được backend validation, nếu field điều khiển điều kiện không được kiểm tra ở step vô điều kiện, người dùng có thể thay đổi input để bỏ qua step cần thiết.

### 5.4. when khác if trên action step

| Thuộc tính | Vị trí | Mục đích |
| --- | --- | --- |
| `when` | `spec.parameters[]` | Hiển thị/ẩn toàn bộ bước nhập liệu |
| `if` | `spec.steps[]` | Quyết định action step có được thực thi hay không |
| `if/then/else` | JSON Schema của parameter step | Kiểm tra dữ liệu theo điều kiện |

Ví dụ `if` của action step:

```yaml
steps:
  - id: deployProduction
    name: Triển khai production
    if: ${{ parameters.environment === 'production' }}
    action: deploy:service
    input:
      serviceName: ${{ parameters.name }}
```

Điều kiện action không thay thế validation. Nếu môi trường production yêu cầu owner, approval hoặc cấu hình riêng, hãy khai báo schema và kiểm tra ở backend/action theo chính sách.

## 6. Dùng picker để kiểm tra dữ liệu tham chiếu

### 6.1. OwnerPicker cho metadata sở hữu

Owner là entity reference tới User hoặc Group trong Software Catalog. Cho phép người dùng tự nhập chuỗi tùy ý dễ tạo reference sai. `OwnerPicker` hiển thị danh sách có thể tìm kiếm từ Catalog.

```yaml
owner:
  title: Nhóm sở hữu
  type: string
  description: Nhóm chịu trách nhiệm service
  ui:field: OwnerPicker
  ui:options:
    catalogFilter:
      kind:
        - Group
```

Có thể lọc thêm theo namespace hoặc annotation của entity. Ví dụ chỉ cho phép Group thuộc namespace default:

```yaml
ui:options:
  catalogFilter:
    - kind:
        - Group
      metadata.namespace: default
```

Picker giúp người dùng chọn entity đã có trong Catalog. Tuy nhiên, action vẫn nên kiểm tra reference khi thực thi nếu nghiệp vụ phụ thuộc sự tồn tại hoặc trạng thái mới nhất của entity.

### 6.2. RepoUrlPicker cho vị trí repository

`RepoUrlPicker` cho phép chọn host, owner và repository thay vì nhập URL tự do. Có thể giới hạn nơi template được phép publish:

```yaml
repoUrl:
  title: Vị trí repository
  type: string
  ui:field: RepoUrlPicker
  ui:options:
    allowedHosts:
      - github.com
    allowedOwners:
      - acme
      - platform-team
    allowedRepos:
      - service-template
```

`allowedHosts` cần tương ứng với host đã cấu hình trong SCM integration. `allowedOwners` và `allowedRepos` thu hẹp phạm vi repository được chọn. Đây là cách giảm lỗi nhập và giới hạn lựa chọn ở giao diện; credential và quyền ghi thực tế vẫn được kiểm tra bởi integration và hệ thống Git đích.

### 6.3. Picker không thay thế kiểm tra trạng thái nghiệp vụ

Một entity có thể tồn tại khi người dùng mở form nhưng bị đổi tên hoặc xóa trước lúc task chạy. Repository có thể tồn tại nhưng người dùng không có quyền ghi. Do đó, picker là công cụ chọn và kiểm tra thuận tiện; action cần xác minh điều kiện quan trọng ngay trước side effect.

## 7. Custom field và validation nghiệp vụ

### 7.1. Khi JSON Schema chưa đủ

JSON Schema phù hợp với các quy tắc tĩnh như kiểu, độ dài, enum và điều kiện giữa các trường. Một số nghiệp vụ cần logic khác:

- Kiểm tra tên service đã được sử dụng trong Catalog chưa.
- Xác minh owner reference có trỏ tới entity hợp lệ.
- Kiểm tra repository có tồn tại và người dùng có quyền truy cập.
- Đối chiếu cấu hình với một hệ thống bên ngoài.
- Hiển thị picker có dữ liệu động hoặc trải nghiệm nhập chuyên biệt.

Khi đó, có thể viết custom field extension gồm React component và hàm validation.

### 7.2. Validation cho tên service theo kebab-case

Ví dụ hàm validation kiểm tra chuỗi:

```ts
import type { FieldValidation } from '@rjsf/utils';

export const validateServiceName = (
  value: string,
  validation: FieldValidation,
) => {
  const valid = /^[a-z][a-z0-9]*(?:-[a-z0-9]+)*$/.test(value);

  if (!valid) {
    validation.addError(
      'Tên service phải dùng chữ thường, số và dấu gạch nối',
    );
  }
};
```

Hàm này có thể được đăng ký cùng field extension để Scaffolder gọi trong quá trình validation. Custom field extension cũng cung cấp React component nhận `formData`, `onChange`, `rawErrors`, `required` và các thuộc tính giao diện khác.

### 7.3. Validation bất đồng bộ bằng Catalog API

Nếu cần xác minh entity reference có tồn tại, validator có thể dùng API Catalog:

```ts
import type { FieldValidation } from '@rjsf/utils';
import type { ApiHolder } from '@backstage/core-plugin-api';
import { catalogApiRef } from '@backstage/plugin-catalog-react';

export const validateOwnerExists = async (
  value: string,
  validation: FieldValidation,
  context: { apiHolder: ApiHolder },
) => {
  const catalogApi = context.apiHolder.get(catalogApiRef);
  const entity = await catalogApi?.getEntityByRef(value);

  if (!entity) {
    validation.addError('Không tìm thấy owner trong Software Catalog');
  }
};
```

Validation bất đồng bộ hữu ích cho dữ liệu cần tra cứu. Hãy xử lý lỗi mạng và trường hợp Catalog API không khả dụng một cách rõ ràng; đừng biến lỗi kết nối thành kết luận rằng entity chắc chắn không tồn tại.

### 7.4. Đăng ký custom field extension

Trong frontend system mới, custom field extension có thể được tạo bằng `FormFieldBlueprint` và `createFormField` từ package `@backstage/plugin-scaffolder-react/alpha`. Ví dụ khái quát:

```ts
import {
  FormFieldBlueprint,
  createFormField,
} from '@backstage/plugin-scaffolder-react/alpha';

import {
  ValidateServiceName,
  validateServiceName,
} from './ValidateServiceName';

export const ValidateServiceNameField = FormFieldBlueprint.make({
  name: 'validate-service-name',
  params: {
    field: async () =>
      createFormField({
        name: 'ValidateServiceName',
        component: ValidateServiceName,
        validation: validateServiceName,
      }),
  },
});
```

Sau khi đăng ký extension vào Scaffolder frontend module, template sử dụng field theo tên extension:

```yaml
serviceName:
  title: Tên service
  type: string
  ui:field: ValidateServiceName
```

API extension có thể thay đổi giữa các phiên bản và frontend system. Với app vẫn dùng frontend system cũ, cách đăng ký extension khác; hãy đối chiếu đúng phiên bản package của dự án.

### 7.5. Không phụ thuộc quá mức vào field khác

Custom field có thể đọc các trường khác qua form context, nhưng cách này làm tăng coupling giữa field. Ưu tiên JSON Schema dependencies hoặc nhiều FormStep có `when` khi quy tắc có thể diễn tả bằng schema. Chỉ dùng custom field đọc form context khi trải nghiệm hoặc validation thực sự cần logic liên trường mà schema không thể mô tả rõ.

## 8. Kiểm tra secret và dữ liệu gửi từ API

### 8.1. Dùng field Secret cho credential

Không nhập token hoặc mật khẩu vào trường string thông thường. Scaffolder cung cấp field `Secret` để đánh dấu giá trị nhạy cảm:

```yaml
parameters:
  - title: Credential
    required:
      - registryToken
    properties:
      registryToken:
        title: Registry token
        type: string
        ui:field: Secret
```

Giá trị secret không được truy cập qua `${{ parameters.registryToken }}`; template dùng `${{ secrets.registryToken }}`. Giá trị được che trong bước review. Không đưa secret vào log, output, metadata Catalog hoặc file sinh ra.

### 8.2. Khai báo schema cho secrets

Có thể khai báo schema riêng trong `spec.secrets.schema` để kiểm tra secret khi task được tạo qua API, ví dụ từ CI/CD thay vì form UI:

```yaml
spec:
  secrets:
    schema:
      required:
        - REGISTRY_TOKEN
      properties:
        REGISTRY_TOKEN:
          type: string
          description: Token để publish package
```

Nếu task được tạo mà thiếu secret bắt buộc, API trả lỗi 400 với thông báo mô tả trường còn thiếu. Schema này giúp bảo đảm secret đầu vào có cấu trúc tối thiểu trước khi task bắt đầu.

### 8.3. Dữ liệu từ form vẫn cần kiểm tra ở action

Form validation cải thiện trải nghiệm và loại bỏ nhiều lỗi trước khi chạy. Nhưng action vẫn phải kiểm tra dữ liệu mà nó sử dụng:

- Xác thực input schema của action.
- Kiểm tra giá trị nằm trong allowlist của tổ chức.
- Kiểm tra quyền truy cập vào repository, project, cluster hoặc cloud account.
- Kiểm tra trạng thái hiện tại của tài nguyên trước khi tạo/cập nhật.
- Xử lý lỗi từ API ngoài và tránh để lại tài nguyên một phần.
- Không tin dữ liệu do người dùng gửi chỉ vì nó từng xuất hiện trong form.

JSON Schema không thể thay thế IAM, permission policy, kiểm tra nghiệp vụ hoặc xác thực của hệ thống đích.

## 9. Truyền giá trị đã xác thực vào action

### 9.1. Dùng đúng namespace của template expression

Các giá trị form nằm trong `parameters`. Secret nằm trong `secrets`. Giá trị truyền vào skeleton của `fetch:template` được đặt trong `values` và sau đó truy cập bằng `values` trong file skeleton.

```yaml
steps:
  - id: fetchBase
    name: Sinh source code
    action: fetch:template
    input:
      url: ./skeleton
      values:
        name: ${{ parameters.name }}
        owner: ${{ parameters.owner }}
        enableDatabase: ${{ parameters.enableDatabase }}
        databaseName: ${{ parameters.databaseName }}

  - id: publish
    name: Tạo repository
    action: publish:github
    input:
      repoUrl: ${{ parameters.repoUrl }}
      description: ${{ parameters.description }}
```

Không đặt biểu thức tham số vào chuỗi YAML nếu action cần boolean hoặc number. Biểu thức đơn lẻ `${{ parameters.enableDatabase }}` giữ kiểu boolean; còn văn bản ghép như `enabled-${{ parameters.enableDatabase }}` là chuỗi.

### 9.2. Đảm bảo điều kiện schema khớp điều kiện action

Nếu form cho phép bật database thì action tạo database cũng cần dùng cùng một điều kiện:

```yaml
steps:
  - id: createDatabase
    name: Tạo database
    if: ${{ parameters.enableDatabase }}
    action: database:create
    input:
      name: ${{ parameters.databaseName }}
      engine: ${{ parameters.databaseEngine }}
```

Khi `enableDatabase` là false, step không chạy. Khi true, schema phải yêu cầu `databaseName` và `databaseEngine`. Nếu điều kiện schema và điều kiện action khác nhau, có thể xuất hiện trường hợp form chấp nhận dữ liệu mà action không có đủ input hoặc action chạy trong nhánh không mong muốn.

### 9.3. Tách điều kiện thực thi khỏi quyền

`if` của action step chỉ điều khiển việc action có được chạy theo biểu thức hay không. Nó không phải cơ chế phân quyền. Nếu action triển khai production cần giới hạn người dùng, hãy dùng Permission Framework và kiểm tra quyền ở backend/action theo chính sách.

## 10. Quy trình thiết kế và kiểm thử validation

### 10.1. Quy trình thiết kế

1. Liệt kê dữ liệu mà template và từng action thực sự cần.
2. Phân loại kiểu dữ liệu: string, number, integer, boolean, array hoặc object.
3. Xác định trường bắt buộc và trường tùy chọn.
4. Đặt giới hạn độ dài, pattern, enum, min/max và uniqueItems.
5. Xác định quan hệ giữa trường: bật/tắt tính năng, lựa chọn provider, cấu hình theo môi trường.
6. Dùng dependencies/if-then-else cho ràng buộc trong một schema.
7. Dùng when khi cần hiển thị các FormStep khác nhau.
8. Dùng picker hoặc custom field khi cần tra cứu dữ liệu động.
9. Kiểm tra secret và dữ liệu có thể được gửi trực tiếp qua API.
10. Xác minh action kiểm tra lại input trước side effect.

### 10.2. Ma trận kiểm thử

Ví dụ cho template tạo service:

| Trường hợp | Input | Kết quả mong đợi |
| --- | --- | --- |
| Thiếu tên service | Không nhập name | Form báo lỗi required |
| Tên có chữ hoa | `Payments-API` | Pattern không hợp lệ |
| Tên quá dài | Trên 40 ký tự | Vi phạm maxLength |
| Owner không có trong Catalog | Entity reference sai | Picker không chọn được; custom validator báo lỗi nếu được cấu hình |
| Bật database nhưng thiếu tên | enableDatabase=true, thiếu databaseName | Schema yêu cầu databaseName |
| Tắt database | enableDatabase=false | Không yêu cầu cấu hình database |
| Chọn AWS | cloudProvider=AWS | Chỉ hiển thị step cấu hình AWS |
| Chọn GCP | cloudProvider=GCP | Chỉ hiển thị step cấu hình GCP |
| Chọn môi trường production | environment=production, replicas=1 | Vi phạm minimum có điều kiện |
| Chọn môi trường production hợp lệ | environment=production, replicas=2 | Validation đạt |
| Chọn array trùng giá trị | environments có staging hai lần | Vi phạm uniqueItems |
| Tạo task qua API thiếu secret | Không gửi REGISTRY_TOKEN | API trả lỗi validation |
| Gọi action với input sai | Bỏ qua UI, gửi input trực tiếp | Action/backend từ chối trước side effect |

### 10.3. Dùng Template Editor

Backstage có Template Editor ở route mặc định `/create/edit`. Có thể dùng editor để:

- Nạp template và kiểm tra YAML.
- Xem form được render theo schema.
- Thử các giá trị hợp lệ và không hợp lệ.
- Kiểm tra custom field extension qua Custom Field Explorer.
- Chạy dry run để quan sát kết quả action trong môi trường kiểm thử.

Dry run hữu ích để kiểm tra luồng template nhưng không thay thế test action với các tình huống lỗi của API ngoài, quyền truy cập và tài nguyên thật. Hãy dùng môi trường thử nghiệm và dữ liệu giả khi kiểm tra các bước có side effect.

### 10.4. Kiểm thử nhánh ẩn/hiện và giá trị cũ

Với `when` và `dependencies`, cần kiểm tra cả khi bật và tắt lựa chọn:

- Bật database, nhập database name, sau đó tắt database.
- Chọn AWS, nhập region, rồi chuyển sang GCP.
- Quay lại lựa chọn trước và kiểm tra giá trị cũ được khôi phục như thế nào.
- Xác nhận các trường của nhánh ẩn không đi vào parameter cuối cùng.
- Xác nhận trường điều khiển `when` được xác thực ở step vô điều kiện.
- Gửi thử input không qua UI để kiểm tra backend/action.

Đừng chỉ kiểm tra happy path. Nhiều lỗi ràng buộc giữa các trường chỉ xuất hiện khi người dùng thay đổi lựa chọn sau khi đã nhập dữ liệu.

## 11. Bài thực hành: tạo form service có cấu hình tùy chọn

### Bối cảnh

Nhóm platform cung cấp template tạo service cho DEVOPS_BACKSTAGE. Người dùng phải nhập tên service, mô tả, owner và repository. Họ có thể chọn cloud provider, tạo database hoặc bật cache.

### Các bước thực hiện

1. Tạo template `create-platform-service` với `apiVersion: scaffolder.backstage.io/v1beta3`.
2. Khai báo step đầu tiên có các trường `name`, `description`, `owner`; dùng pattern và length để kiểm tra tên.
3. Dùng `OwnerPicker` để chọn Group từ Catalog, lọc namespace phù hợp.
4. Dùng `RepoUrlPicker` để giới hạn host và repository owner được phép.
5. Khai báo `cloudProvider` bằng enum AWS, GCP hoặc Azure.
6. Thêm các FormStep cấu hình riêng cho từng cloud provider và điều khiển bằng `when`.
7. Thêm boolean `enableDatabase`; dùng `dependencies` hoặc `if/then` để yêu cầu database name và engine khi bật.
8. Thêm `enableCache`; khi bật, yêu cầu cache size trong khoảng cho phép.
9. Dùng `Secret` cho credential cần thiết và khai báo `spec.secrets.schema` nếu task có thể được gọi qua API.
10. Truyền các parameter đúng kiểu vào `fetch:template` và action tạo repository/resource.
11. Thêm điều kiện action step để chỉ chạy bước tạo database/cache khi người dùng đã bật tính năng.
12. Kiểm tra lại input ở custom action trước khi gọi cloud provider.
13. Mở Template Editor, thử các nhánh AWS/GCP/Azure, bật/tắt database/cache và nhập dữ liệu sai.
14. Ghi lại lỗi validation, kết quả mong đợi và kết quả thực tế; sửa schema trước khi đưa template vào Catalog.

### Tiêu chí hoàn thành

- Các trường bắt buộc và kiểu dữ liệu được khai báo chính xác.
- Tên service bị từ chối nếu không khớp pattern hoặc giới hạn độ dài.
- Owner và repository được chọn từ picker với phạm vi cho phép.
- Step cloud provider chỉ hiển thị theo lựa chọn.
- Database/cache chỉ yêu cầu cấu hình khi tính năng được bật.
- Action chỉ chạy khi điều kiện phù hợp và kiểm tra lại input ở backend.
- Secret được bảo vệ và truyền qua namespace `secrets`.
- Template vượt qua ma trận kiểm thử hợp lệ/không hợp lệ và các nhánh điều kiện.

### Câu hỏi tự kiểm tra

1. `required` và `minLength` giải quyết hai loại ràng buộc nào?
2. Vì sao `ui:widget` không thay thế JSON Schema validation?
3. `dependencies` kết hợp `if/then` có thể dùng để làm gì?
4. `when` khác `if` trong `spec.steps` như thế nào?
5. Vì sao field điều khiển `when` nên được xác thực ở step vô điều kiện?
6. `OwnerPicker` giúp giảm loại lỗi nào?
7. Khi nào nên viết custom field extension với validation bất đồng bộ?
8. Vì sao action vẫn cần kiểm tra input dù form đã validate?
9. Secret field được tham chiếu bằng `parameters` hay `secrets`?
10. Vì sao dry run không thay thế kiểm thử action trong môi trường phù hợp?

## 12. Nguyên tắc kiểm tra dữ liệu đầu vào

- Xem `spec.parameters` là hợp đồng dữ liệu giữa người dùng và template.
- Khai báo đúng type, required, enum, pattern và giới hạn cho từng trường.
- Dùng dependencies/if-then-else để diễn tả ràng buộc giữa các trường trong cùng schema.
- Dùng when để điều khiển step nhập liệu dựa trên lựa chọn trước đó.
- Xác thực field điều khiển when ở một step vô điều kiện.
- Dùng OwnerPicker/RepoUrlPicker để chọn entity và repository theo phạm vi cho phép.
- Dùng custom field extension cho validation nghiệp vụ hoặc tra cứu bất đồng bộ.
- Tách secret khỏi parameter thông thường và dùng secrets schema khi cần.
- Kiểm tra input tại backend/action trước khi tạo hoặc thay đổi tài nguyên.
- Kiểm thử cả dữ liệu hợp lệ, dữ liệu sai và thao tác bật/tắt nhánh trước khi phát hành template.

## Tài liệu tham khảo

- [Backstage — Writing Templates](https://backstage.io/docs/features/software-templates/writing-templates/): cấu trúc `spec.parameters`, JSON Schema, UI Schema, OwnerPicker và Template Editor.
- [Backstage — Input Examples](https://backstage.io/docs/features/software-templates/input-examples/): pattern, array, enum, dependencies và conditional fields.
- [Backstage — Writing Custom Field Extensions](https://backstage.io/docs/features/software-templates/writing-custom-field-extensions/): custom validation và validation bất đồng bộ.
- [Backstage — Software Template Configuration](https://backstage.io/docs/features/software-templates/configuration/): cấu hình trang Software Templates.
- [Backstage — Authorizing Scaffolder Tasks, Parameters, Steps, and Actions](https://backstage.io/docs/features/software-templates/authorizing-scaffolder-template-details/): phân quyền cho các phần của template.
