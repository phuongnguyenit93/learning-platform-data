# Định nghĩa tham số, schema và quy tắc đặt tên cho dự án mới

## 1. Vì sao template cần hợp đồng đầu vào chặt chẽ?

Trong một **Internal Developer Platform (IDP)**, lập trình viên tự tạo dịch vụ qua developer portal, service catalog hoặc self-service API. Template có thể tạo repository, file ứng dụng, pipeline, metadata catalog và yêu cầu cấp tài nguyên. Một trường nhập sai không chỉ làm hỏng file được sinh: nó có thể tạo tài nguyên trùng, đưa dịch vụ vào sai nhóm sở hữu, cấp sai quyền hoặc gây lỗi ở bước triển khai.

Bởi vậy, mỗi **project template** phải công bố một **hợp đồng tham số** có thể kiểm thử và phiên bản hóa. Hợp đồng cho biết người dùng được nhập gì, giá trị nào bắt buộc, giá trị nào do nền tảng tính ra, giá trị nào bị hạn chế bởi policy và hệ thống phản hồi ra sao khi yêu cầu không hợp lệ.

Ví dụ khi đội Checkout muốn tạo dịch vụ `orders-api`, giao diện có thể chỉ cần hỏi tên dịch vụ, tên hiển thị, đội sở hữu, loại workload và đích triển khai. Nền tảng tự xác định organization của repository, namespace phát triển, quyền CI và một số cấu hình vận hành. Toàn bộ các bước phải dùng cùng một định danh chuẩn để repository, catalog và workload khớp nhau.

Bài học này tập trung vào **định nghĩa tham số, schema, quy tắc đặt tên và validation**. Đây là lớp nền tảng của golden path: làm cho hành động “Create project” dễ hiểu với lập trình viên, đồng thời đủ nhất quán để nền tảng tự động hóa an toàn.

### Kết quả mong đợi

Sau bài học, bạn có thể:

- Phân loại tham số do người dùng cung cấp, giá trị suy ra và giá trị do policy quyết định.
- Thiết kế JSON Schema cho dự án mới, bao gồm enum, giới hạn độ dài, điều kiện phụ thuộc và thông báo lỗi.
- Đặt quy tắc tên riêng cho service, repository, catalog, container, namespace và package.
- Tổ chức validation theo nhiều lớp: schema, dữ liệu tham chiếu, authorization, policy và kiểm tra trùng tên.
- Xử lý tên trùng khi có yêu cầu đồng thời hoặc retry, cũng như phiên bản hóa hợp đồng tham số.

## 2. Phân loại tham số trước khi viết schema

Không nên bắt người dùng điền mọi thuộc tính mà backend cần. Một template tốt phân biệt các nguồn giá trị, vì mỗi loại có cách xác minh và trách nhiệm khác nhau.

| Loại giá trị | Ví dụ | Nguồn chính xác | Cách kiểm tra |
| --- | --- | --- | --- |
| Người dùng nhập | `serviceName`, `displayName`, mô tả ngắn | Người tạo dự án | Kiểu dữ liệu, độ dài, định dạng, tên dành riêng |
| Người dùng chọn | `ownerTeam`, `workloadKind`, `deploymentTarget` | Catalog hoặc danh sách hỗ trợ của nền tảng | Thuộc tập cho phép, tham chiếu tồn tại, quyền sử dụng |
| Nền tảng suy ra | `repositorySlug`, `catalogRef`, `packageName` | Quy tắc ánh xạ đã công bố | Không va chạm, hợp lệ với hệ thống đích |
| Policy quyết định | `repositoryOrganization`, quota, `namespace`, role CI | Identity, policy, cấu hình hạ tầng | Quyền, môi trường, phân loại dữ liệu, hạn mức |
| Đầu ra sau cấp phát | `repositoryUrl`, `pipelineUrl`, `resourceId` | Kết quả API thực tế của nhà cung cấp | Tài nguyên đã tồn tại, ID khớp yêu cầu |
| Bí mật runtime | Token, mật khẩu, khóa | Secret manager hoặc cơ chế workload identity | Không nằm trong schema công khai, file sinh hay log |

**Nguyên tắc:** chỉ hiển thị cho lập trình viên những quyết định họ cần hiểu và có quyền thay đổi. Khi `namespace` được quản lý theo policy của đội, không nên cho người dùng nhập trực tiếp một namespace tùy ý rồi xem đó là thông tin đáng tin cậy.

### Tách định danh máy và tên hiển thị

`serviceName` là **định danh kỹ thuật ổn định**, ví dụ `orders-api`. Nó có thể được dùng làm khóa tra cứu, tên repository và một phần tên tài nguyên. `displayName` là **nhãn dễ đọc**, ví dụ `Orders API – Đơn hàng`; tên hiển thị có thể hỗ trợ tiếng Việt, dấu cách và được chỉnh sửa về sau.

Không dùng `displayName` để tạo tên DNS hoặc Kubernetes bằng cách tự động loại dấu, thay khoảng trắng hay cắt chuỗi: hai tên khác nhau có thể chuyển thành cùng một slug. Nếu portal có nút gợi ý slug từ tên hiển thị, hãy hiển thị giá trị được đề xuất để người dùng xác nhận.

### Hợp đồng tối thiểu cho HTTP service

| Field | Bắt buộc? | Ví dụ | Ghi chú |
| --- | --- | --- | --- |
| `serviceName` | Có | `orders-api` | Định danh kỹ thuật, 3–40 ký tự ASCII, chữ thường và dấu `-` hợp lệ |
| `displayName` | Có | `Orders API` | Tên hiển thị dễ đọc, giới hạn độ dài |
| `description` | Không | `API xử lý đơn hàng` | Thông tin catalog/README, không là cú pháp lệnh |
| `ownerTeam` | Có | `group:default/team-checkout` | Chọn từ catalog, backend xác thực quyền |
| `workloadKind` | Có | `http-service` | Chọn từ loại dự án template hỗ trợ |
| `visibility` | Có | `private` | Có thể bị policy giới hạn theo dữ liệu |
| `dataClassification` | Có | `internal` | Ảnh hưởng bảo vệ dữ liệu và logging |
| `deploymentTarget` | Có | `kubernetes` | `none` hoặc đích được hỗ trợ |
| `region` | Có điều kiện | `ap-southeast-1` | Chỉ cần khi đích triển khai dùng khu vực |

Tên field phải nhất quán trong API, form và tài liệu. Tránh cùng một khái niệm bị gọi là `name`, `repo`, `projectId` ở những bước khác nhau. Nếu một thực thể có nhiều tên cần khác nhau, hãy đặt rõ nghĩa từng tên và quy tắc ánh xạ.

## 3. Thiết kế schema làm nguồn sự thật

Một **schema** là mô tả máy có thể đọc của kiểu dữ liệu, trường bắt buộc, định dạng, giá trị được chấp nhận và quan hệ giữa các field. Schema giúp tạo form, validate tại client, sinh tài liệu API và kiểm thử tự động. Tuy nhiên, schema chỉ là một lớp; nó không tự chứng minh người dùng có quyền tạo dự án trong một đội hay tên dự án còn trống.

Ví dụ sau sử dụng **JSON Schema Draft 2020-12** làm đặc tả minh họa cho phần `parameters`. Cần điều chỉnh theo phiên bản JSON Schema mà framework UI/backend thực sự hỗ trợ. Schema này độc lập với cú pháp riêng của Backstage Scaffolder hoặc một công cụ portal cụ thể.

~~~json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "https://idp.example/schemas/project-request.v1.json",
  "title": "Create HTTP service",
  "type": "object",
  "additionalProperties": false,
  "required": [
    "serviceName",
    "displayName",
    "ownerTeam",
    "workloadKind",
    "visibility",
    "dataClassification",
    "deploymentTarget"
  ],
  "properties": {
    "serviceName": {
      "type": "string",
      "title": "Tên kỹ thuật của dịch vụ",
      "description": "3–40 ký tự, chữ thường ASCII, số và dấu gạch nối; bắt đầu bằng chữ.",
      "minLength": 3,
      "maxLength": 40,
      "pattern": "^[a-z][a-z0-9]*(?:-[a-z0-9]+)*$",
      "examples": ["orders-api"]
    },
    "displayName": {
      "type": "string",
      "title": "Tên hiển thị",
      "minLength": 3,
      "maxLength": 100
    },
    "description": {
      "type": "string",
      "maxLength": 500
    },
    "ownerTeam": {
      "type": "string",
      "minLength": 1,
      "description": "Entity ref được chọn từ service catalog"
    },
    "workloadKind": {
      "type": "string",
      "enum": ["http-service", "background-worker"]
    },
    "visibility": {
      "type": "string",
      "enum": ["private", "internal"],
      "default": "private"
    },
    "dataClassification": {
      "type": "string",
      "enum": ["public", "internal", "confidential"],
      "default": "internal"
    },
    "deploymentTarget": {
      "type": "string",
      "enum": ["none", "kubernetes"],
      "default": "none"
    },
    "region": {
      "type": "string",
      "enum": ["ap-southeast-1", "ap-southeast-2"]
    }
  },
  "if": {
    "properties": {
      "deploymentTarget": { "const": "kubernetes" }
    },
    "required": ["deploymentTarget"]
  },
  "then": {
    "required": ["region"]
  },
  "else": {
    "not": { "required": ["region"] }
  }
}
~~~

Giải thích các quyết định chính:

- `type` ngăn việc một số, mảng hoặc object bị hiểu nhầm là tên dịch vụ.
- `required` yêu cầu các lựa chọn chủ chốt có mặt; `default` là gợi ý cho công cụ, **không bảo đảm validator tự thêm field thiếu**.
- `minLength`, `maxLength` và `pattern` kiểm tra định dạng. Backend phải so khớp **toàn bộ giá trị**, không chấp nhận ký tự thừa ở đầu/cuối.
- `enum` giới hạn lựa chọn công khai. Backend vẫn cần đối chiếu với policy thực tế của đội và môi trường.
- `additionalProperties: false` giúp phát hiện lỗi đánh máy và field không nằm trong hợp đồng, thay vì âm thầm bỏ qua đầu vào.
- `if/then/else` buộc phải nhập `region` khi triển khai Kubernetes và cấm `region` nếu không triển khai.
- `$id` định danh phiên bản hợp đồng để các công cụ và log có thể tham chiếu đúng.

Các giá trị `ap-southeast-1` và `ap-southeast-2` chỉ là ví dụ minh họa. Trong sản phẩm thật, danh sách region hợp lệ phải lấy từ tài nguyên mà tổ chức đang hỗ trợ, kèm quyền sử dụng của đội. Không tự suy luận rằng mọi đội đều có quyền triển khai vào mọi region.

### Schema phải được dùng xuyên suốt

~~~mermaid
flowchart TD
    A[Template và schema có phiên bản] --> B[Portal dựng form]
    A --> C[Self-service API nạp schema]
    B --> D[Người dùng gửi yêu cầu]
    D --> C
    C --> E[Kiểm tra kiểu & định dạng]
    E --> F[Catalog & authorization]
    F --> G[Policy & tên trùng]
    G --> H[Ánh xạ tên tài nguyên]
    H --> I[Tạo repository / catalog / workload]
~~~

Form validation cải thiện trải nghiệm nhưng không phải hàng rào bảo vệ cuối cùng. Mọi lời gọi API trực tiếp, retry từ queue hoặc request cũ đều phải được backend kiểm tra bằng hợp đồng và chính sách đang áp dụng.

## 4. Quy tắc đặt tên: chọn một định danh chuẩn và giữ ranh giới rõ ràng

Mỗi hệ thống đích có quy tắc tên khác nhau. Git host, service catalog, registry container, DNS, Kubernetes, package manager và cơ sở dữ liệu có các giới hạn riêng. Cố gắng đặt một tên “tự do” rồi đưa nguyên vào mọi hệ thống sẽ tạo lỗi và rủi ro va chạm.

Với template HTTP service, có thể chọn `serviceName` là **canonical slug** và dùng một tập con quy tắc đủ chặt cho các đích quan trọng:

1. Chỉ nhận ký tự ASCII `a–z`, `0–9` và dấu gạch nối `-`.
2. Bắt đầu bằng chữ thường; kết thúc bằng chữ hoặc số.
3. Không có khoảng trắng, dấu gạch dưới, dấu chấm, `/`, `\\`, dấu tiếng Việt hoặc ký tự điều khiển.
4. Không có hai dấu gạch nối liên tiếp; độ dài từ 3 đến 40 ký tự.
5. Không dùng những từ dành riêng theo cấu hình tổ chức, ví dụ `admin`, `default`, `platform`, `kube-system`.
6. Xét tính duy nhất trong **phạm vi đã định nghĩa rõ**, ví dụ một tổ chức quản lý repository và catalog namespace.
7. Sau khi tạo, coi định danh là ổn định; đổi tên kỹ thuật cần một workflow migration riêng.

Regex minh họa:

~~~regex
^[a-z][a-z0-9]*(?:-[a-z0-9]+)*$
~~~

Regex này mô tả hình dạng slug. `minLength`/`maxLength` kiểm soát độ dài; kiểm tra danh sách tên dành riêng và uniqueness phải thực hiện bổ sung trên server. Khi dùng thư viện regex có quy tắc neo `$` cho phép đứng trước ký tự xuống dòng cuối cùng, hãy kiểm tra cả độ dài đoạn match bằng chính độ dài input để bảo đảm **so khớp toàn chuỗi**.

| Đầu vào | Kết quả | Lý do |
| --- | --- | --- |
| `orders-api` | Hợp lệ | Dùng đúng tập ký tự và định dạng |
| `api1` | Hợp lệ | Có thể kết thúc bằng số |
| `Orders-API` | Từ chối | Có chữ hoa; có thể gợi ý `orders-api` |
| `orders--api` | Từ chối | Hai dấu `-` liên tiếp |
| `orders-api-` | Từ chối | Kết thúc bằng dấu `-` |
| `đơn-hàng` | Từ chối làm slug | Có Unicode; vẫn hợp lệ nếu là tên hiển thị |
| `orders_api` | Từ chối | Dấu gạch dưới không thuộc bộ ký tự đã chọn |
| `orders-api ` | Từ chối | Có khoảng trắng ở cuối |
| `../orders-api` | Từ chối | Chứa ký tự đường dẫn |
| `platform` | Từ chối theo ví dụ policy | Tên dành riêng, dù hợp lệ về regex |

**Không âm thầm sửa input** bằng `trim`, lower-case, bỏ dấu hoặc thay các ký tự chưa được cho phép rồi tạo tài nguyên. Hãy báo lỗi, hiển thị gợi ý đã chuẩn hóa nếu muốn, cho người dùng xác nhận lại và dùng đúng giá trị được xác nhận.

### Phạm vi tính duy nhất và quy tắc chống va chạm

Tên có thể không trùng trong một đội nhưng trùng ở tổ chức Git, catalog namespace hoặc cluster. Vì vậy cần định nghĩa một **khóa tài nguyên chuẩn** cho mỗi đích, ví dụ:

- Repository: `(gitOrganization, repositorySlug)`.
- Catalog component: `(kind, namespace, metadata.name)`.
- Workload Kubernetes: `(cluster, namespace, kind, metadata.name)`.
- Container image: `(registry, repositoryPath)`.

`orders-api` ở hai catalog namespace có thể hợp lệ, nhưng cả hai không được cùng lấy repository `example-org/orders-api`. Lựa chọn phạm vi phải được ghi trong hợp đồng và kiểm tra theo **đích thực tế**, không chỉ kiểm tra tên ở bộ nhớ của form.

### Dự trù giới hạn độ dài cho hậu tố

Một tên cơ sở dài 40 ký tự có thể trở thành `orders-api-worker`, `orders-api-preview-1234` hoặc `orders-api-redis`. Khi hệ thống đích yêu cầu DNS label tối đa 63 ký tự, bộ sinh tên cần tính cả dấu phân cách, hậu tố và mã chống trùng. Giới hạn đầu vào 40 ký tự là một quyết định thực dụng, không là bảo đảm mọi tài nguyên dẫn xuất đều hợp lệ.

Nếu tên được tạo bằng hậu tố hoặc hash, hãy giữ thuật toán **ổn định và có kiểm tra collision**. Không cắt tên về 63 ký tự một cách tùy tiện vì các slug có thể bị cắt thành cùng một kết quả. Resource name phải được validate lại theo quy tắc chính xác của API đích.

## 5. Ánh xạ tên sang repository, catalog, package và workload

Tên kỹ thuật không đồng nghĩa tất cả tài nguyên phải có cùng chuỗi. Nền tảng nên có một **Name Resolver** thực hiện ánh xạ tất định từ slug, owner, environment và policy, sau đó kiểm tra ràng buộc của từng hệ thống.

| Đối tượng | Giá trị minh họa | Nguồn/nhận xét |
| --- | --- | --- |
| Canonical service name | `orders-api` | Người dùng xác nhận qua schema |
| Git organization | `example-org` | Policy; không nhận tùy ý từ form |
| Repository slug | `orders-api` | Suy ra từ service name, kiểm tra repo tồn tại |
| Repository full name | `example-org/orders-api` | Kết hợp org + slug đã xác minh |
| Catalog ref | `component:default/orders-api` | Kind/namespace do catalog quy định |
| Package name | `@internal/orders-api` | Scope nội bộ lấy từ cấu hình đáng tin cậy |
| Image repository | `registry.example/checkout/orders-api` | Registry và đường dẫn nhóm do policy định nghĩa |
| Kubernetes Deployment | `orders-api` | Kiểm tra Kubernetes naming và phạm vi namespace |
| Kubernetes namespace | `checkout-dev` | Quy tắc tài nguyên đội và môi trường, **không dùng tự do** |
| Tên hiển thị | `Orders API – Đơn hàng` | Chỉ phục vụ giao diện/tài liệu |
| Tên biến môi trường | `ORDERS_API_PORT` | Quy tắc riêng cho biến môi trường, kiểm tra va chạm |

Những địa chỉ `example-org` và `registry.example` là dữ liệu minh họa. URL cuối cùng chỉ nên được sinh từ kết quả tạo tài nguyên thực tế hoặc các định danh đã được đối chiếu với hệ thống đích.

### Ví dụ kết quả resolver

~~~json
{
  "canonicalServiceName": "orders-api",
  "ownerTeamRef": "group:default/team-checkout",
  "repository": {
    "organization": "example-org",
    "slug": "orders-api"
  },
  "catalog": {
    "kind": "Component",
    "namespace": "default",
    "name": "orders-api"
  },
  "deployment": {
    "target": "kubernetes",
    "namespace": "checkout-dev",
    "name": "orders-api",
    "region": "ap-southeast-1"
  }
}
~~~

Kết quả này chỉ là **bản xem trước đã resolve** cho các trường do policy quyết định; các URL và resource ID chỉ có sau bước cấp phát. Nếu hệ thống sinh label, annotation, image tag, tên database hoặc bucket, từng loại phải có hàm tạo tên và kiểm tra phù hợp. Bucket có thể cần tính duy nhất toàn cục; database identifier có thể khác quy tắc DNS; không tái dùng một regex cho mọi đối tượng.

Lưu thông tin gốc và các tên đã thực sự cấp phát trong metadata/audit để truy vết. Không suy ra đường dẫn production từ tên hiển thị hay tự nối URL tùy ý.

## 6. Validation có nhiều lớp: hợp lệ về cú pháp chưa đủ

**Schema validation** trả lời “giá trị có đúng hình dạng không?”. **Semantic validation** trả lời “giá trị có ý nghĩa và đang tồn tại không?”. **Authorization và policy validation** trả lời “người này có quyền thực hiện không?”. **Provisioning validation** trả lời “hệ thống đích có thể tạo tài nguyên không?”.

| Lớp | Ví dụ | Phản hồi phù hợp |
| --- | --- | --- |
| Schema | `serviceName` chứa khoảng trắng; thiếu `ownerTeam` | `422 INVALID_PARAMETERS`, chỉ rõ field |
| Semantic | `ownerTeam` không tìm thấy trong catalog | `422 UNKNOWN_OWNER` hoặc lỗi theo hợp đồng |
| Authorization | Người dùng không có quyền tạo repo cho đội | `403 FORBIDDEN`, không tiết lộ dữ liệu nhạy cảm |
| Policy | Workload confidential không được dùng cấu hình hiện tại | `422 POLICY_VIOLATION` hoặc trạng thái chờ phê duyệt |
| Uniqueness | Repo cùng tên đã thuộc dịch vụ khác | `409 NAME_CONFLICT`, gợi ý tên khả dụng |
| Quota/capacity | Đội đã hết quota hoặc vùng đang hạn chế | `429`/`409`/`503` tùy hợp đồng và nguyên nhân |
| Provider | Git host hoặc hệ thống hạ tầng từ chối tạo tài nguyên | Lỗi có mã truy vết; trạng thái tác vụ chính xác |

HTTP status trong bảng là **thiết kế minh họa**; điều quan trọng là API có mã lỗi ổn định, `field` liên quan, thông điệp xử lý được và request ID. Không trả trực tiếp stack trace, thông tin token hoặc nội dung nhạy cảm trong lỗi gửi về giao diện.

### Thứ tự thực thi được đề xuất

1. **Giới hạn request:** xác thực người gọi, giới hạn kích thước payload và rate limit.
2. **Parse và schema validation:** từ chối field lạ, sai kiểu, sai enum, thiếu trường hoặc quan hệ không hợp lệ.
3. **Validation nghiệp vụ:** kiểm tra tên dành riêng, owner có tồn tại, workload được hỗ trợ, region hợp lệ.
4. **Authorization:** xác minh người gọi có quyền tạo dự án cho owner, trong organization và target tương ứng.
5. **Policy evaluation:** quyền repo, phân loại dữ liệu, quota, môi trường, yêu cầu phê duyệt.
6. **Resolve tên:** tính các tên đích; validate mọi tên dẫn xuất.
7. **Reserve tên nguyên tử:** giữ chỗ định danh trong phạm vi đã thỏa thuận, tránh race condition.
8. **Provision có trạng thái:** tạo repo, cấu hình, catalog và các tài nguyên được phê duyệt; lưu kết quả từng bước.

Thông tin catalog hay danh sách region có thể thay đổi giữa lúc form tải và lúc backend xử lý. Vì vậy luôn xác thực và tính lại trên server. Nếu một policy thay đổi sau khi người dùng đã xem preview, API phải công bố sự thay đổi hoặc yêu cầu xác nhận lại trước hành động nhạy cảm.

## 7. Tổ chức form và thông báo lỗi để lập trình viên tự sửa được

Một developer portal tốt **dẫn dắt lựa chọn** thay vì phơi bày tất cả field backend. Tên trường nên phản ánh ngôn ngữ của lập trình viên và giải thích ngắn tác động của từng lựa chọn.

Ví dụ luồng tạo dự án:

1. Người dùng chọn template `node-http-service`; portal hiển thị phiên bản hỗ trợ và tài liệu.
2. Điền `Orders API`; portal có thể gợi ý slug `orders-api`, cho người dùng sửa và xác nhận.
3. Chọn `team-checkout` từ catalog; portal chỉ hiển thị đội có thể yêu cầu sử dụng.
4. Chọn loại workload và đích triển khai; form chỉ hiển thị region khi cần.
5. Xem trước tên repository, catalog, quyền repo, môi trường dự kiến và trạng thái quota.
6. Bấm tạo dự án; backend kiểm tra lại mọi lớp trước khi cấp phát.

Cách báo lỗi tốt gồm: **field**, **quy tắc bị vi phạm**, **giá trị gợi ý hoặc bước khắc phục**, **không làm mất các trường hợp lệ khác**.

Ví dụ:

| Thông điệp chung chung | Thông điệp hữu ích |
| --- | --- |
| `Invalid name` | `Tên kỹ thuật phải dài 3–40 ký tự, viết thường và chỉ gồm a-z, 0-9, dấu -; hãy dùng orders-api.` |
| `Validation failed` | `Cần chọn region khi triển khai lên Kubernetes.` |
| `Permission denied` | `Bạn không có quyền tạo dịch vụ cho team-payments. Hãy chọn đội được cấp quyền hoặc yêu cầu quyền tại đường dẫn hỗ trợ.` |
| `Something went wrong` | `Tên repository example-org/orders-api đã tồn tại. Hãy chọn tên khác hoặc mở yêu cầu quản lý repo hiện có.` |

Một form có thể dùng JSON Schema để dựng phần cấu trúc, nhưng dữ liệu động như danh sách đội và region cần **provider có xác thực**. Không coi một option bị ẩn khỏi form là bảo đảm backend không bao giờ nhận được giá trị đó.

### Bản xem trước trước khi tạo

~~~text
Template:          node-http-service@2.1.0
Tên kỹ thuật:      orders-api
Tên hiển thị:      Orders API
Owner:             group:default/team-checkout
Repository:        example-org/orders-api
Catalog:           component:default/orders-api
Đích triển khai:   Kubernetes / ap-southeast-1
Namespace dự kiến: checkout-dev
Repo visibility:   private
Trạng thái:        Đã kiểm tra cú pháp; sẽ xác thực lại khi tạo
~~~

Preview không được quảng cáo “tên đã được giữ” nếu backend chưa đặt reservation nguyên tử. Tình trạng tên còn trống tại lúc kiểm tra chỉ là thông tin tạm thời.

## 8. Self-service API và tính nhất quán khi tạo dự án

Giả sử portal gửi yêu cầu tạo dịch vụ. Body nên tách **template có phiên bản** và **tham số do người dùng nhập**; định danh request và danh tính gọi API thuộc lớp giao thức/xác thực.

~~~http
POST /v1/projects
Authorization: Bearer <access-token>
Idempotency-Key: create-orders-api-2026-001
Content-Type: application/json
~~~

~~~json
{
  "templateId": "node-http-service",
  "templateVersion": "2.1.0",
  "parameters": {
    "serviceName": "orders-api",
    "displayName": "Orders API",
    "description": "HTTP API xử lý đơn hàng",
    "ownerTeam": "group:default/team-checkout",
    "workloadKind": "http-service",
    "visibility": "private",
    "dataClassification": "internal",
    "deploymentTarget": "kubernetes",
    "region": "ap-southeast-1"
  }
}
~~~

Giá trị `Authorization` minh họa cấu trúc HTTP; không đưa token thật vào tài liệu, file cấu hình hay nhật ký. `templateId` và `templateVersion` phải nằm trong tập phiên bản đã được nền tảng hỗ trợ; API không tải code template từ một URL tùy ý do caller gửi.

Nếu cấp phát chạy bất đồng bộ, API có thể trả:

~~~http
HTTP/1.1 202 Accepted
Location: /v1/project-operations/op-8127
~~~

~~~json
{
  "operationId": "op-8127",
  "status": "VALIDATING",
  "templateId": "node-http-service",
  "templateVersion": "2.1.0"
}
~~~

Khi hoàn thành, endpoint trạng thái mới trả các URL thực tế đã cấp phát. Phân biệt `VALIDATING`, `RESERVED`, `REPOSITORY_CREATED`, `CATALOG_REGISTERED`, `READY` và `PARTIAL_FAILURE` theo hợp đồng. Không trả `READY` chỉ vì đã tạo được một repository.

### Tại sao cần reservation nguyên tử?

Hai yêu cầu có thể cùng đi qua bước “kiểm tra tên chưa tồn tại” rồi đồng thời tạo `orders-api`. Cả hai đều thấy tên trống nếu chỉ đọc trước và tạo sau. Cách phòng tránh là dùng unique constraint/atomic create trong kho trạng thái điều phối hoặc cơ chế tương đương của nhà cung cấp.

~~~mermaid
sequenceDiagram
    participant A as Developer A
    participant B as Developer B
    participant P as IDP API
    participant R as Name Registry
    A->>P: Create orders-api (key A)
    B->>P: Create orders-api (key B)
    P->>R: Reserve unique(scope, orders-api, key A)
    R-->>P: RESERVED
    P->>R: Reserve unique(scope, orders-api, key B)
    R-->>P: CONFLICT
    P-->>B: 409 NAME_CONFLICT
    P-->>A: 202 operation đang xử lý
~~~

Thứ tự giữa A và B trong thực tế có thể ngược lại. Điều quan trọng là chỉ có **một** yêu cầu giữ được định danh trong một scope. Nếu provider yêu cầu tên unique riêng, vẫn phải xử lý xung đột provider và kết nối về trạng thái tác vụ.

**Idempotency** giúp lần retry với cùng key và cùng payload nhận cùng tác vụ/kết quả, không sinh repo thứ hai. Nếu tái sử dụng key với payload khác, API phải báo xung đột rõ ràng. Reservation cần gắn với vòng đời tác vụ: lỗi một phần không được giải phóng tên rồi cho yêu cầu khác nhận vào khi repo cũ vẫn tồn tại. Thu hồi reservation chỉ sau khi chứng minh tài nguyên tương ứng không còn hoặc đã hoàn tất xử lý bù trừ được phép.

## 9. An toàn đầu vào: schema không thay thế kiểm soát bảo mật

Template có thể render tên vào đường dẫn, workflow YAML, shell command, URL, metadata và manifest. Mỗi đích có nguy cơ khác nhau, nên phải xem dữ liệu người dùng là **untrusted input** kể cả khi đã qua một schema.

- **Path traversal:** từ chối `../`, `\\`, ký tự điều khiển và tên tài nguyên không hợp lệ; generator chỉ ghi dưới thư mục skeleton/workspace đã xác định.
- **Command injection:** không nối `serviceName` hay `description` trực tiếp vào shell command; dùng API/SDK và truyền tham số cấu trúc. Nếu thực sự phải chạy process, sử dụng argument vector, allowlist lệnh và quyền tối thiểu.
- **Template injection:** escape theo ngữ cảnh Markdown, YAML, JSON, shell và đường dẫn; không cấp cho tham số quyền được đánh giá như biểu thức template hay code.
- **Secrets và PII:** không định nghĩa token/password là input công khai, không đưa giá trị nhạy cảm vào generated repo, audit log hoặc error response.
- **Phân quyền:** `ownerTeam` không phải bằng chứng người gọi thuộc đội; luôn kiểm tra identity độc lập với field này.
- **Supply chain:** không cho caller cung cấp repository nguồn template chưa được duyệt hoặc workflow tùy ý; chỉ dùng template version được quản lý.
- **Giới hạn tài nguyên:** giới hạn độ lớn và số lượng field, độ dài mô tả, tần suất tạo project và quota hạ tầng.

Một trường `description` chấp nhận Unicode và ký tự đặc biệt vẫn có thể an toàn nếu được đưa vào dữ liệu Markdown/YAML qua serializer/escape đúng ngữ cảnh. Không phải mọi trường đều phải dùng regex slug: **mỗi loại dữ liệu cần quy tắc riêng**.

Các bản ghi audit nên lưu người yêu cầu, template/version, owner, tên canonical, operation ID, kết quả validation và tài nguyên đã tạo. Che token và dữ liệu nhạy cảm; ghi rõ policy/version nào đã ra quyết định.

## 10. Phiên bản hóa schema và quản lý thay đổi quy tắc tên

Template sẽ phát triển: thêm field, bỏ lựa chọn cũ, đổi cấu trúc catalog hoặc rút ngắn giới hạn tên. Nếu thay schema mà không kiểm soát, request cũ có thể bị từ chối bất ngờ và repository sinh ở các thời điểm khác nhau sẽ có quy tắc không tương thích.

**Những trường hợp cần quyết định tương thích:**

| Thay đổi | Rủi ro | Hướng xử lý |
| --- | --- | --- |
| Thêm trường tùy chọn có default an toàn | Thấp nếu backend xử lý đúng | Cập nhật schema, kiểm thử request cũ |
| Thêm trường bắt buộc | Request trước đây không còn hợp lệ | Phiên bản hợp đồng mới hoặc có cơ chế migration |
| Bỏ enum `deploymentTarget` cũ | Automation cũ thất bại | Deprecation, cảnh báo và thời hạn chuyển đổi |
| Giảm độ dài slug tối đa | Một số project đang tồn tại không còn thỏa quy tắc mới | Chỉ áp dụng cho project mới; giữ tương thích với tên cũ |
| Thay định dạng `catalogRef` | Link và metadata có thể mất kết nối | Ánh xạ/migration tường minh, không đổi ngầm |
| Đổi logic tạo namespace | Có thể làm thay đổi quyền và vị trí workload | Đánh giá tác động, policy approval và kế hoạch di chuyển |

Lưu **template version**, **schema version** và phiên bản **naming policy** dùng khi tạo nếu chúng có vòng đời độc lập. Nếu tất cả luôn phát hành cùng nhau, có thể dùng cùng một version và ghi rõ tính gắn kết này. Không cần tạo nhiều con số phiên bản không có ý nghĩa vận hành.

Quy tắc tên nên tránh thay đổi tùy tiện. Rename repository, catalog ref hoặc workload không chỉ là đổi chữ: có thể ảnh hưởng đường dẫn CI, image, DNS, dashboard, annotation, quyền và các tích hợp khác. Tốt hơn là giữ ID ổn định, cho phép sửa `displayName` và dùng workflow migration có xác nhận khi thật sự cần đổi định danh.

Với API phiên bản cũ, nếu không còn hỗ trợ, hãy trả mã lỗi rõ cùng đường dẫn hướng dẫn nâng cấp. Không tự ép dữ liệu cũ vào schema mới làm mất ý nghĩa.

## 11. Kiểm thử hợp đồng đầu vào và quy tắc đặt tên

Kiểm thử cần bao phủ cả **điều kiện hợp lệ** lẫn **việc từ chối sai đúng cách**. Snapshot file được render chỉ là một phần; phải kiểm tra rằng backend trả đúng tên dẫn xuất, owner, trạng thái và nguyên nhân thất bại.

| Tình huống | Kỳ vọng |
| --- | --- |
| Tên `orders-api`, owner hợp lệ, deployment `none` | Schema và policy qua; không yêu cầu `region` |
| Deployment `kubernetes` nhưng thiếu `region` | Schema từ chối chính xác field `region` |
| Deployment `none` nhưng vẫn gửi `region` | Từ chối theo quan hệ field |
| Tên `Orders-API`, `orders--api`, `orders_api` | Từ chối, có thông báo theo quy tắc |
| Tên dài 2, 3, 40, 41 ký tự | Kiểm tra chính xác các ranh giới độ dài |
| Slug trùng tên dành riêng | Policy từ chối dù regex chấp nhận |
| `ownerTeam` không tồn tại | Semantic validation từ chối |
| `ownerTeam` tồn tại nhưng caller không được ủy quyền | Authorization từ chối |
| Hai yêu cầu khác nhau cùng `serviceName` | Chỉ một reservation thành công |
| Cùng idempotency key và cùng payload retry | Cùng operation ID, không tạo tài nguyên lặp |
| Cùng idempotency key nhưng payload khác | Báo xung đột |
| Repo tạo thành công, đăng ký catalog lỗi | Giữ trạng thái một phần, cho phép retry an toàn |
| Input có newline, Unicode tương tự, ký tự điều khiển, đường dẫn | Từ chối slug không hợp lệ hoặc xử lý an toàn theo loại field |

Với **property-based/fuzz testing**, có thể sinh chuỗi ngẫu nhiên gồm Unicode, dấu gạch nối, ký tự xuống dòng và chuỗi dài để tìm lỗ hổng trong validator. Cần kiểm thử cả hàm **resolve từng tên đích**, vì đầu vào hợp lệ vẫn có thể tạo tên quá dài hoặc va chạm sau khi ghép hậu tố.

### Phác thảo xử lý backend

Đoạn mã sau là **pseudocode TypeScript**, các hàm phụ thuộc hạ tầng là interface minh họa:

~~~typescript
async function createProject(caller: Identity, request: CreateRequest) {
  const template = await templateRegistry.getApprovedVersion(
    request.templateId,
    request.templateVersion
  );

  const input = validateAgainstSchema(
    template.parameterSchema,
    request.parameters
  ); // Trả lỗi theo field; không ép kiểu ngầm

  assertExactSlug(input.serviceName);       // Cả chuỗi và 3–40 ký tự
  assertNotReserved(input.serviceName);

  const owner = await catalog.resolveGroup(input.ownerTeam);
  await authorization.assertCanCreateFor(caller, owner);

  const policy = await policyEngine.evaluate({
    caller,
    owner,
    workloadKind: input.workloadKind,
    dataClassification: input.dataClassification,
    deploymentTarget: input.deploymentTarget
  });
  if (!policy.allowed) throw policy.toPublicError();

  const resolved = nameResolver.resolve(input, owner, policy);
  await validateTargetNames(resolved);

  // Unique constraint theo scope; retry dùng idempotency key.
  const operation = await operationStore.reserveOrGetExisting({
    caller,
    idempotencyKey: request.idempotencyKey,
    requestFingerprint: fingerprint(request),
    resourceKeys: resolved.resourceKeys
  });

  return await provisioner.runOrResume(operation, resolved, template);
}
~~~

Ví dụ này thể hiện **thứ tự trách nhiệm**, không phải thư viện hoàn chỉnh. Trong triển khai thật, `fingerprint` phải tính từ payload đã chuẩn hóa có chủ đích và gắn với danh tính/scope; `reserveOrGetExisting` cần giao dịch hoặc cơ chế tương đương để loại race condition; `runOrResume` phải lưu các bước đã hoàn tất.

## 12. Tình huống thực hành: tạo `orders-api` cho đội Checkout

Giả sử cổng IDP hỗ trợ template `node-http-service@2.1.0`. Người dùng chọn tên hiển thị `Orders API`, canonical slug `orders-api`, owner `group:default/team-checkout`, dữ liệu `internal`, repo `private` và triển khai Kubernetes tại khu vực được phép.

**Bước 1 — Xác thực schema.** Các field bắt buộc có mặt; slug hợp lệ; `deploymentTarget=kubernetes` nên yêu cầu `region`. Form và backend dùng cùng phiên bản hợp đồng.

**Bước 2 — Đối chiếu dữ liệu tham chiếu.** Catalog xác nhận `team-checkout` tồn tại. Identity/authorization xác minh người gọi có quyền tạo ứng dụng cho nhóm. Policy kiểm tra region, phân loại dữ liệu, hạn mức và quyền tạo repository.

**Bước 3 — Resolve tên.** Nền tảng tạo kế hoạch dùng `example-org/orders-api`, `component:default/orders-api` và workload `orders-api` trong namespace `checkout-dev`. Tên dẫn xuất đều phải hợp lệ với đích tương ứng.

**Bước 4 — Reserve và cấp phát.** Một reservation nguyên tử giữ các định danh cần thiết, gắn operation ID và idempotency key. Generator sinh repo theo template version đã phê duyệt, rồi lần lượt cấu hình CI, catalog và các tài nguyên được yêu cầu. Mỗi bước ghi trạng thái và đầu ra thực tế.

**Bước 5 — Bàn giao.** Portal chỉ báo thành công khi những bước bắt buộc hoàn thành. Người dùng nhận URL repo, catalog, pipeline và hướng dẫn khởi chạy. Nếu thất bại ở catalog, trạng thái `PARTIAL_FAILURE` chỉ rõ repo đã có và cung cấp retry cho bước còn lại.

### Checklist nghiệm thu cho một hợp đồng tạo dự án

- [ ] Mọi tham số có tên, mô tả, kiểu, quy tắc bắt buộc, giới hạn và giá trị mặc định rõ ràng.
- [ ] Field do người dùng nhập, field dẫn xuất và field do policy quyết định được tách biệt.
- [ ] Schema phiên bản hóa; client và backend dùng hợp đồng tương thích, backend luôn validate lại.
- [ ] Canonical slug có regex, giới hạn độ dài, danh sách tên dành riêng và kiểm tra toàn chuỗi.
- [ ] Từng tên repository/catalog/workload/namespace được resolve và validate riêng.
- [ ] Owner, region, quyền và quota được đối chiếu từ nguồn đáng tin cậy lúc xử lý yêu cầu.
- [ ] Tên trùng được chặn bằng cơ chế nguyên tử; retry có idempotency và xử lý lỗi một phần.
- [ ] Form cho xem trước các tên dẫn xuất và báo lỗi theo field, có cách khắc phục.
- [ ] Dữ liệu người dùng không thể trở thành shell code, đường dẫn tùy ý hoặc secret trong repo.
- [ ] Bộ kiểm thử bao phủ ranh giới độ dài, collision, Unicode, concurrency, migration và lỗi provider.

Một **hợp đồng tham số tốt** giảm số quyết định không cần thiết cho lập trình viên nhưng giữ định danh và chính sách nhất quán từ portal đến repository, catalog và hạ tầng. Trong một IDP được vận hành như sản phẩm nội bộ, chất lượng schema và quy tắc tên quyết định trực tiếp mức độ tin cậy của trải nghiệm self-service.
