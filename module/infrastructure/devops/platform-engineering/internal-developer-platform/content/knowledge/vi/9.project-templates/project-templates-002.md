# Định nghĩa tham số, schema và quy tắc đặt tên cho dự án mới

Trong module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, Internal Developer Platform (IDP) giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua những lộ trình chuẩn. Project template là điểm bắt đầu của một lộ trình như vậy. Để template có thể dùng lại an toàn và nhất quán, nhóm nền tảng cần định nghĩa rõ tham số đầu vào, schema kiểm tra dữ liệu và quy tắc đặt tên cho dự án mới.

Một template tốt giúp người dùng chỉ cung cấp những thông tin thực sự cần thiết. Schema xác định kiểu dữ liệu, trường bắt buộc, giá trị hợp lệ và quan hệ giữa các tham số. Quy tắc đặt tên bảo đảm dự án có định danh dễ đọc, duy nhất trong phạm vi phù hợp và tương thích với hệ thống phía sau. Ba phần này tạo thành một hợp đồng giữa template, giao diện self-service, API và workflow tạo dự án.

Nếu hợp đồng mơ hồ, portal có thể hiển thị một biểu mẫu nhưng backend hiểu dữ liệu theo cách khác; người dùng có thể nhập tên hợp lệ ở giao diện nhưng không tạo được repository hoặc namespace; template có thể nhận giá trị mặc định không an toàn hoặc tạo ra những dự án trùng tên. Vì vậy, định nghĩa tham số cần được xem như một phần của thiết kế sản phẩm nền tảng, có tài liệu, phiên bản và kiểm thử.

## 1. Xác định hợp đồng đầu vào của template

Trước khi viết schema, hãy xác định công việc template cần thực hiện và dữ liệu nào thực sự cần từ người dùng. Ví dụ, template tạo một API service có thể cần tên service, team owner, mô tả ngắn, runtime và môi trường khởi tạo. Những thông tin như repository URL, namespace, pipeline ID hoặc resource ID thường do workflow sinh ra; không nên yêu cầu người dùng tự nhập nếu nền tảng có thể tạo và quản lý chúng.

Một tham số nên được đưa vào hợp đồng khi nó:

- Ảnh hưởng đến cấu trúc hoặc hành vi của dự án được tạo.
- Không thể suy ra đáng tin cậy từ danh tính, catalog hoặc môi trường.
- Cần người dùng lựa chọn giữa các phương án được hỗ trợ.
- Cần được công khai để người dùng hiểu và kiểm soát kết quả.

Không nên yêu cầu người dùng nhập lại dữ liệu đã có trong identity provider hoặc service catalog nếu dữ liệu đó có nguồn có thẩm quyền. Việc nhập lại tạo nguy cơ sai lệch, chẳng hạn người dùng tự gõ một team owner không thuộc team của họ. Thay vào đó, giao diện có thể lấy danh sách team mà principal được phép sử dụng và backend vẫn xác minh quyền khi tiếp nhận yêu cầu.

### Phân loại tham số

| Loại tham số | Ví dụ | Cách xử lý |
|---|---|---|
| Định danh dự án | `projectName`, `serviceSlug` | Kiểm tra quy tắc tên và tính duy nhất |
| Ownership | `ownerTeam`, `costCenter` | Chọn từ nguồn dữ liệu có thẩm quyền và xác minh quyền |
| Mô tả | `description`, `purpose` | Giới hạn độ dài, hỗ trợ ký tự phù hợp |
| Lựa chọn kỹ thuật | `runtime`, `framework`, `database` | Chỉ cho phép giá trị đã được template hỗ trợ |
| Môi trường | `environment`, `region` | Ràng buộc theo policy và quyền của team |
| Cấu hình tài nguyên | `cpuProfile`, `memoryProfile`, `storageClass` | Dùng enum/profile đã kiểm soát thay vì số tùy ý khi phù hợp |
| Tích hợp | `repositoryVisibility`, `observabilityProfile` | Định nghĩa giá trị mặc định và phạm vi hỗ trợ |
| Tham chiếu bí mật | `secretRef` | Nhận định danh tham chiếu, không nhận secret thô |

### Phân biệt đầu vào, mặc định và dữ liệu do hệ thống sinh

Mỗi trường nên được phân vào một trong ba nhóm:

- **User input:** người dùng cần chọn hoặc cung cấp, ví dụ tên dự án.
- **Default hoặc derived value:** nền tảng tự điền từ template, team, môi trường hoặc policy, ví dụ repository visibility mặc định là private.
- **System-generated value:** workflow sinh trong quá trình thực thi, ví dụ repository ID, job ID và namespace resource ID.

Phân loại này giúp biểu mẫu gọn hơn và tránh để người dùng điều khiển các định danh hoặc thuộc tính nội bộ không nên sửa. Các giá trị do hệ thống sinh vẫn cần được trả lại và lưu trong catalog hoặc trạng thái job để người dùng tra cứu.

## 2. Thiết kế tham số rõ nghĩa và dễ sử dụng

Tên tham số là một phần của API template. Nó cần nhất quán, dễ hiểu và ổn định qua các phiên bản. Nên dùng một quy ước như `camelCase` hoặc `snake_case` cho toàn bộ schema; không trộn nhiều phong cách trong cùng một hợp đồng.

Một định nghĩa tham số nên mô tả:

- Tên máy đọc được, không mơ hồ.
- Nhãn và phần giải thích dành cho người dùng.
- Kiểu dữ liệu.
- Bắt buộc hay tùy chọn.
- Giá trị mặc định nếu có.
- Giá trị hoặc miền giá trị được phép.
- Quy tắc xác thực và thông báo lỗi.
- Nguồn dữ liệu hoặc cách lấy giá trị nếu không nhập trực tiếp.
- Mức độ nhạy cảm và cách xử lý nếu trường chứa dữ liệu nhạy cảm.

Ví dụ, `environment` nên được giải thích là môi trường mà workflow sẽ tạo tài nguyên ban đầu. Nếu template chỉ hỗ trợ `development` và `staging`, schema phải thể hiện rõ hai lựa chọn này. Không nên đặt tên chung chung như `type`, `mode` hoặc `option` khi tên cụ thể có thể diễn tả mục đích.

### Tránh tham số quá rộng

Một trường `customConfig` nhận chuỗi JSON tùy ý có thể làm template linh hoạt nhưng cũng khiến khó xác thực, khó tài liệu hóa và khó hỗ trợ. Khi nhu cầu phổ biến đã rõ, nên biểu diễn thành các trường có kiểu và ràng buộc riêng. Nếu cần mở rộng, dùng object có schema rõ ràng và giới hạn thuộc tính được phép.

### Tránh tham số trùng lặp

Không nên yêu cầu người dùng nhập cả `ownerTeam` và `teamName` nếu hai trường luôn chỉ cùng một khái niệm. Nếu một trường là ID ổn định và trường kia là nhãn hiển thị được lấy từ directory, hãy xác định rõ trường nào là đầu vào và trường nào được hệ thống suy ra.

## 3. Schema: hợp đồng máy có thể kiểm tra

Schema mô tả cấu trúc dữ liệu hợp lệ. Nó cho phép portal tạo biểu mẫu, API kiểm tra request, CLI xác thực trước khi gửi và pipeline kiểm thử template bằng cùng một quy tắc.

Một schema có thể mô tả:

- `type`: kiểu dữ liệu như string, integer, boolean, array hoặc object.
- `required`: các thuộc tính bắt buộc.
- `enum` hoặc `const`: tập giá trị được chấp nhận.
- `minLength`, `maxLength`, `minimum`, `maximum`: giới hạn kích thước hoặc số học.
- `pattern`: biểu thức chính quy cho chuỗi.
- `format`: định dạng như email, URI hoặc date-time khi validator hỗ trợ.
- `properties` và `additionalProperties`: cấu trúc object và việc có cho phép trường ngoài schema hay không.
- `oneOf`, `anyOf`, `allOf`, `if/then/else`: biểu diễn lựa chọn hoặc điều kiện giữa các trường.
- `description`, `title`, `examples` và thông tin UI: hỗ trợ tạo biểu mẫu và tài liệu.

JSON Schema là một lựa chọn phổ biến để mô tả dữ liệu JSON. Cần chọn và công bố dialect/version cụ thể, vì một số keyword hoặc cách xử lý format khác nhau giữa validator. Không nên giả định mọi công cụ đều diễn giải schema giống hệt nhau.

### Ví dụ JSON Schema cho template API service

Ví dụ sau sử dụng JSON Schema Draft 2020-12 để minh họa hợp đồng đầu vào:

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "https://platform.example/schemas/api-service-input-1.0.0.json",
  "title": "API Service Project Input",
  "type": "object",
  "additionalProperties": false,
  "required": ["projectName", "ownerTeam", "environment", "runtime"],
  "properties": {
    "projectName": {
      "type": "string",
      "title": "Tên dự án",
      "description": "Tên định danh của service mới.",
      "minLength": 3,
      "maxLength": 63,
      "pattern": "^[a-z0-9]([-a-z0-9]*[a-z0-9])?$"
    },
    "ownerTeam": {
      "type": "string",
      "title": "Nhóm sở hữu",
      "description": "Team ID được chọn từ danh sách team có quyền.",
      "minLength": 2,
      "maxLength": 80
    },
    "description": {
      "type": "string",
      "title": "Mô tả",
      "maxLength": 240,
      "default": ""
    },
    "environment": {
      "type": "string",
      "enum": ["development", "staging"],
      "default": "development"
    },
    "runtime": {
      "type": "string",
      "enum": ["nodejs", "python", "java"]
    },
    "database": {
      "type": "string",
      "enum": ["none", "postgres"],
      "default": "none"
    },
    "replicas": {
      "type": "integer",
      "minimum": 1,
      "maximum": 4,
      "default": 1
    }
  }
}
```

Schema này giới hạn đầu vào ở các trường đã công bố. `additionalProperties: false` giúp phát hiện tham số viết sai hoặc không được hỗ trợ thay vì âm thầm bỏ qua. `ownerTeam` có kiểu string nhưng chỉ kiểm tra độ dài; backend vẫn cần xác minh team ID tồn tại và principal có quyền tạo dự án cho team đó. Schema kiểm tra cấu trúc không thay thế authorization hoặc policy.

### Schema không phải toàn bộ quy tắc nghiệp vụ

Một số điều kiện cần dữ liệu bên ngoài hoặc ngữ cảnh thực thi:

- Team owner có tồn tại và còn hoạt động không?
- Người gọi có thuộc team hoặc được ủy quyền không?
- Tên dự án đã được sử dụng trong namespace đó chưa?
- Team còn quota để tạo database hoặc namespace không?
- Region có được phép cho loại dữ liệu của service không?
- Runtime được chọn có tương thích với template version không?

Những điều kiện này cần được kiểm tra trong API hoặc workflow. Nên phân biệt lỗi schema, lỗi quyền, lỗi policy và lỗi tài nguyên để giao diện trả thông báo phù hợp.

## 4. Quy tắc đặt tên cho dự án mới

Tên dự án thường được dùng trong repository, package, namespace, resource, URL và service catalog. Một quy tắc tốt giúp tên dễ đọc, tránh xung đột và tương thích với các hệ thống tích hợp.

### Chọn chuẩn tên theo hệ thống đích

Trước tiên, xác định những hệ thống nào sẽ sử dụng tên. Ví dụ, nếu tên được dùng làm Kubernetes namespace hoặc DNS label, quy tắc cần tương thích với giới hạn của hệ thống đó. Nếu tên chỉ là display name trong catalog, có thể cho phép Unicode và dấu cách; nhưng cần có slug riêng để tạo resource.

Một quy tắc phổ biến cho slug tài nguyên dạng DNS label là:

- Chỉ dùng chữ cái thường `a-z`, chữ số `0-9` và dấu gạch ngang `-`.
- Bắt đầu và kết thúc bằng chữ cái hoặc chữ số.
- Không chứa dấu cách, dấu gạch dưới hoặc ký tự đặc biệt.
- Giới hạn độ dài theo hệ thống đích; ví dụ DNS label thường tối đa 63 ký tự.
- Dùng tên ngắn, có ý nghĩa và không chứa thông tin bí mật hoặc dữ liệu cá nhân.

Ví dụ hợp lệ: `orders-api`, `team-commerce`, `billing-v2`.

Ví dụ không hợp lệ theo quy tắc trên: `Orders_API`, `-orders`, `orders-`, `orders api`.

### Tách display name và resource slug

Người dùng có thể muốn hiển thị tên “Order Management API” trong catalog, trong khi hệ thống cần slug `orders-api`. Hai giá trị nên được tách rõ:

| Trường | Ví dụ | Mục đích |
|---|---|---|
| `displayName` | `Order Management API` | Hiển thị cho người dùng |
| `projectName` | `orders-api` | Định danh logic của dự án |
| `resourceSlug` | `team-commerce-orders-api` | Tên resource trong phạm vi cần duy nhất |
| `entityId` | `svc-7f21c9` | ID ổn định do hệ thống sinh |

Không nên dùng slug làm ID ổn định duy nhất nếu tên có thể đổi. Có thể giữ ID nội bộ không đổi và cập nhật slug hoặc alias theo quy trình rename. Các liên kết cũ cần được xử lý để không làm đứt tích hợp.

### Phạm vi duy nhất (uniqueness scope)

Tên có thể cần duy nhất trong phạm vi khác nhau:

- Toàn bộ tổ chức.
- Một team hoặc namespace.
- Một repository provider hoặc cloud account.
- Một môi trường cụ thể.
- Một loại tài nguyên.

Quy tắc cần nói rõ phạm vi duy nhất. Ví dụ, hai team có thể cùng tạo service tên `orders-api` nếu catalog định danh bằng cặp `(ownerTeam, projectName)`, nhưng resource slug trong một cluster có thể cần thêm team prefix để tránh trùng.

### Quy tắc tiền tố và hậu tố

Tiền tố có thể biểu thị team, hệ thống hoặc loại tài nguyên; hậu tố có thể biểu thị môi trường hoặc vùng. Tuy nhiên, tên không nên trở nên quá dài hoặc lặp lại thông tin đã có trong metadata. Một quy ước ví dụ:

```text
<team-slug>-<service-slug>-<environment>

team-commerce-orders-api-dev
team-commerce-orders-api-stg
```

Nếu hệ thống đích giới hạn độ dài, cần xác định cách rút gọn có tính ổn định và tránh collision. Không nên cắt chuỗi tùy tiện vì hai tên khác nhau có thể trở thành cùng một slug sau khi cắt.

## 5. Chuẩn hóa, xác thực và kiểm tra tính duy nhất

Validation nên diễn ra ở nhiều lớp nhưng có một quy tắc backend có thẩm quyền. Giao diện kiểm tra sớm để cải thiện trải nghiệm; API kiểm tra lại để bảo vệ hợp đồng; workflow kiểm tra lại những điều kiện có thể thay đổi trước khi cấp tài nguyên.

### Chuẩn hóa trước khi xác thực

Một số phép chuẩn hóa có thể được áp dụng có kiểm soát:

- Loại bỏ khoảng trắng đầu/cuối với trường không cho phép khoảng trắng.
- Chuẩn hóa chữ thường cho slug nếu quy tắc tên không phân biệt hoa thường.
- Chuẩn hóa Unicode hoặc dấu phân cách cho display name theo quy tắc công bố.
- Chuẩn hóa đơn vị tài nguyên trước khi so sánh, ví dụ `1Gi` và `1024Mi` nếu hệ thống hỗ trợ cùng cách diễn giải.

Không nên tự động sửa dữ liệu theo cách làm thay đổi ý nghĩa. Nếu người dùng nhập `Orders_API`, giao diện có thể đề xuất `orders-api` nhưng nên cho họ thấy giá trị chuẩn hóa trước khi gửi. Nếu việc chuẩn hóa làm thay đổi tên resource, cần đảm bảo người dùng hiểu định danh nào sẽ được tạo.

### Kiểm tra tính duy nhất có xử lý đồng thời

Kiểm tra “tên chưa tồn tại” ở giao diện không đủ để đảm bảo không trùng. Hai người có thể cùng kiểm tra một tên, cùng nhận kết quả khả dụng rồi gửi request gần như đồng thời. Backend cần bảo vệ tính duy nhất bằng constraint hoặc cơ chế cấp phát tên có tính nguyên tử.

Luồng có thể gồm:

1. Chuẩn hóa tên theo quy tắc đã công bố.
2. Tính uniqueness key theo phạm vi, ví dụ `ownerTeam + projectName`.
3. Kiểm tra entity hiện có và alias đang giữ chỗ.
4. Tạo reservation hoặc ghi entity trong transaction có unique constraint.
5. Nếu xung đột, trả lỗi `NAME_ALREADY_EXISTS` cùng phạm vi trùng và gợi ý tên khác.
6. Giải phóng reservation nếu workflow thất bại theo quy tắc timeout và cleanup.

Idempotency key cũng cần được hỗ trợ cho request tạo dự án. Nếu client timeout và gửi lại cùng một request, backend nên trả lại job hoặc kết quả đã có thay vì tạo một dự án thứ hai.

### Thông báo lỗi có thể hành động

| Lỗi | Thông báo nên có |
|---|---|
| Sai định dạng tên | Quy tắc ký tự, độ dài và ví dụ hợp lệ |
| Tên đã tồn tại | Phạm vi xung đột và liên kết tới entity nếu người dùng có quyền xem |
| Owner không hợp lệ | Team không tồn tại, đã ngừng hoạt động hoặc người gọi không có quyền |
| Giá trị enum không hỗ trợ | Danh sách giá trị được template version hiện tại hỗ trợ |
| Vượt quota | Mức yêu cầu, quota hiện tại và đường dẫn xin tăng quota |
| Tham số không tương thích | Tên trường và điều kiện tương thích cần điều chỉnh |

Không nên trả lỗi chung chung `Invalid input` khi có thể chỉ rõ trường và cách sửa. Tuy nhiên, thông báo cũng không được tiết lộ tên tài nguyên hoặc thông tin nội bộ mà người gọi không có quyền xem.

## 6. Tham số có điều kiện và quan hệ giữa các trường

Một số tham số chỉ hợp lệ khi người dùng chọn một giá trị khác. Ví dụ, nếu `database` là `postgres`, template cần thêm profile database; nếu `database` là `none`, các trường cấu hình database không nên xuất hiện hoặc không được gửi.

Có thể mô tả điều kiện bằng `if/then/else` trong JSON Schema hoặc kiểm tra nghiệp vụ ở backend. Ví dụ đơn giản:

```json
{
  "if": {
    "properties": {
      "database": { "const": "postgres" }
    },
    "required": ["database"]
  },
  "then": {
    "required": ["databaseProfile"],
    "properties": {
      "databaseProfile": {
        "type": "string",
        "enum": ["small", "standard"]
      }
    }
  },
  "else": {
    "not": {
      "required": ["databaseProfile"]
    }
  }
}
```

Điều kiện nên được thiết kế dễ hiểu và tránh tạo biểu mẫu có quá nhiều nhánh. Nếu có nhiều biến thể khác nhau về cấu trúc, có thể tách thành template riêng hoặc dùng `oneOf` với tên profile rõ ràng.

Ngoài schema, backend cần kiểm tra tương thích giữa tham số. Ví dụ, runtime `java` có thể chỉ hỗ trợ một số phiên bản framework; một region có thể không cung cấp loại database được chọn; môi trường production có thể yêu cầu backup profile bắt buộc. Đây là validation nghiệp vụ phụ thuộc vào dữ liệu và policy.

## 7. Defaults và cách xử lý tham số nhạy cảm

Giá trị mặc định cần được lựa chọn có chủ đích. Default tốt giúp người dùng nhanh chóng tạo dự án theo đường đi chuẩn và tuân thủ guardrail. Tuy nhiên, default không nên che giấu một lựa chọn có ảnh hưởng lớn đến chi phí hoặc bảo mật.

Ví dụ:

| Tham số | Default có thể dùng | Điều kiện cần công bố |
|---|---|---|
| `environment` | `development` | Không tự chọn production |
| `repositoryVisibility` | `private` | Quyền team được quản lý qua source control |
| `replicas` | `1` | Có thể thay đổi theo môi trường và yêu cầu độ tin cậy |
| `database` | `none` | Nếu chọn database thì hiển thị chi phí và profile |
| `observabilityProfile` | `standard` | Nêu rõ thành phần telemetry được bật |
| `backupProfile` | Profile theo loại dữ liệu | Không áp dụng một default chung cho mọi mức criticality |

### Không đưa secret thô vào tham số template

Template không nên yêu cầu người dùng nhập password, API token hoặc private key trực tiếp vào form tạo dự án. Secret có thể bị lưu trong request history, audit log, browser state hoặc hệ thống tạo repository.

Thay vào đó:

- Nhận `secretRef` hoặc tên secret đã được tạo trong secret manager.
- Dùng workload identity để workflow lấy secret khi cần.
- Kiểm tra người yêu cầu có quyền sử dụng secret reference đó.
- Không render giá trị secret vào file template hoặc log.
- Tạo secret mới qua workflow riêng có policy, audit và rotation.

Nếu template cần một cấu hình nhạy cảm, schema nên mô tả kiểu tham chiếu và backend kiểm tra quyền. Trường có tên `password` hoặc `token` không trở nên an toàn chỉ vì được đánh dấu `writeOnly` trong schema; cần thiết kế toàn bộ đường đi dữ liệu để tránh lưu hoặc log giá trị.

## 8. Phiên bản hóa schema và tương thích template

Schema là hợp đồng mà portal, CLI, API và automation phụ thuộc. Khi đổi tên trường, thay kiểu dữ liệu, thu hẹp enum hoặc thay default, người dùng hiện tại có thể bị ảnh hưởng. Vì vậy, template và schema cần được version hóa cùng nhau hoặc có quy tắc tương thích rõ ràng.

### Phân loại thay đổi

| Thay đổi | Tác động tương thích thường gặp | Cách xử lý |
|---|---|---|
| Thêm trường tùy chọn có default | Thường ít ảnh hưởng nếu client bỏ qua trường mới | Công bố release note và kiểm thử client cũ |
| Thêm trường bắt buộc | Breaking change với request cũ | Tạo major version hoặc migration |
| Xóa hoặc đổi tên trường | Breaking change | Giữ alias/deprecation trong giai đoạn chuyển tiếp |
| Thu hẹp enum hoặc pattern | Có thể làm request cũ không hợp lệ | Kiểm tra dữ liệu đang dùng và công bố thời hạn |
| Đổi default | Có thể thay đổi kết quả tạo dự án | Áp dụng cho version mới hoặc migration có kiểm soát |
| Đổi uniqueness scope | Có thể gây xung đột tên đã tồn tại | Chạy kiểm tra trước và có kế hoạch xử lý collision |

Template cần có ID và version bất biến. Một dự án đã tạo từ `api-service@1.4.0` nên giữ lại thông tin version đó trong catalog hoặc metadata để điều tra và tái tạo. Phát hành `api-service@2.0.0` không nên âm thầm thay đổi template cũ.

### Deprecation và migration

Khi một tham số hoặc template sắp ngừng hỗ trợ, cần:

1. Đánh dấu trạng thái deprecation và công bố thời điểm dự kiến kết thúc hỗ trợ.
2. Giải thích lý do và phiên bản thay thế.
3. Cung cấp hướng dẫn chuyển đổi, gồm cách đổi tên hoặc ánh xạ trường.
4. Kiểm thử migration với các cấu hình hiện có.
5. Theo dõi mức sử dụng của version cũ và liên hệ owner khi cần.
6. Chỉ ngừng hỗ trợ sau khi hoàn tất thời gian chuyển tiếp đã công bố.

## 9. Quy trình xử lý request tạo dự án

Một luồng tạo dự án có thể phối hợp schema, naming rule và policy như sau:

```mermaid
flowchart TD
    USER["Người dùng chọn template"] --> FORM["Nhập tham số"]
    FORM --> SCHEMA["Validate schema"]
    SCHEMA -->|Sai cấu trúc| ERROR1["Trả lỗi theo trường"]
    SCHEMA -->|Hợp lệ| NORMALIZE["Chuẩn hóa và tính tên chuẩn"]
    NORMALIZE --> IDENTITY["Xác thực principal và owner"]
    IDENTITY --> POLICY["Kiểm tra quyền, quota và policy"]
    POLICY -->|Không đạt| ERROR2["Từ chối hoặc yêu cầu approval"]
    POLICY -->|Đạt| UNIQUE["Reserve uniqueness key"]
    UNIQUE -->|Xung đột| ERROR3["NAME_ALREADY_EXISTS"]
    UNIQUE -->|Đã giữ chỗ| JOB["Tạo job có idempotency key"]
    JOB --> RENDER["Render template theo version"]
    RENDER --> PROVISION["Tạo repository và tài nguyên"]
    PROVISION --> CATALOG["Đăng ký service catalog"]
    CATALOG --> RESULT["Trả kết quả và liên kết"]
```

Schema validation và naming validation có thể chạy ở client để báo lỗi sớm, nhưng backend vẫn là nơi quyết định cuối cùng. Quyền, quota, uniqueness và trạng thái provider cần được kiểm tra ở thời điểm phù hợp. Reservation hoặc unique constraint giúp tránh hai request đồng thời tạo cùng một tên.

## 10. Kiểm thử tham số và schema

Một schema không nên chỉ được kiểm tra bằng một ví dụ hợp lệ. Cần có bộ test bao phủ giá trị biên, trường thiếu, kiểu sai, enum không hợp lệ, tên trùng và các quan hệ giữa tham số.

| Nhóm kiểm thử | Ví dụ | Kết quả mong đợi |
|---|---|---|
| Happy path | Tên hợp lệ, owner hợp lệ, runtime được hỗ trợ | Chấp nhận |
| Required field | Thiếu `ownerTeam` | Từ chối và chỉ rõ trường thiếu |
| Type mismatch | `replicas` là chuỗi thay vì integer | Từ chối schema |
| Boundary | Tên dài hơn giới hạn hoặc replicas bằng 0 | Từ chối ràng buộc |
| Enum | Runtime không nằm trong danh sách | Từ chối và hiển thị lựa chọn hợp lệ |
| Conditional | Chọn PostgreSQL nhưng thiếu profile | Từ chối điều kiện liên trường |
| Unknown field | Gửi thuộc tính ngoài schema | Từ chối nếu `additionalProperties: false` |
| Naming collision | Hai request cùng tên trong cùng scope | Chỉ một request giữ được uniqueness key |
| Authorization | Người gọi chọn owner team không được phép | Từ chối backend |
| Idempotency | Gửi lại cùng request sau timeout | Trả lại job/kết quả hiện có |

Test nên được chạy khi thay đổi schema, template hoặc naming rule. Với template tạo tài nguyên thật, sử dụng môi trường cô lập và có cleanup. Cần lưu lại phiên bản schema và kết quả test để truy vết khi template được phát hành.

## 11. Tài liệu hóa tham số cho người dùng

Schema dành cho máy cần đi cùng tài liệu dễ hiểu cho người dùng. Mỗi tham số nên có:

- Tên và mục đích.
- Có bắt buộc hay không.
- Giá trị mặc định và lý do chọn default.
- Giá trị hợp lệ hoặc ví dụ.
- Ảnh hưởng đến tài nguyên, quyền, chi phí hoặc hành vi triển khai.
- Nguồn dữ liệu nếu trường được lấy từ directory hoặc catalog.
- Cách sửa khi validation thất bại.

Ví dụ bảng tài liệu:

| Tham số | Bắt buộc | Mặc định | Giải thích |
|---|---:|---|---|
| `projectName` | Có | Không | Slug dùng để tạo định danh dự án; 3–63 ký tự theo quy tắc công bố |
| `ownerTeam` | Có | Không | Team sở hữu được chọn từ danh sách team người dùng có quyền |
| `environment` | Không | `development` | Môi trường khởi tạo; production cần quy trình riêng |
| `runtime` | Có | Không | Runtime được template version hiện tại hỗ trợ |
| `database` | Không | `none` | Chọn loại database; có thể làm phát sinh chi phí và tài nguyên phụ trợ |
| `replicas` | Không | `1` | Số replica ban đầu trong giới hạn policy |

Nếu schema được dùng để sinh form tự động, các mô tả, title, enum và default cần được cập nhật cùng code. Không nên để tài liệu Markdown và schema có hai danh sách giá trị hợp lệ khác nhau.

## 12. Những lỗi thiết kế thường gặp

| Lỗi | Hệ quả | Cách cải thiện |
|---|---|---|
| Yêu cầu người dùng nhập dữ liệu đã có trong directory | Dữ liệu sai lệch và trải nghiệm rườm rà | Lấy từ nguồn có thẩm quyền và xác minh quyền |
| Dùng một trường cấu hình tự do cho mọi lựa chọn | Khó validate, khó tài liệu hóa và khó hỗ trợ | Tách thành trường có kiểu hoặc object schema rõ ràng |
| Chỉ validate ở portal | Client khác có thể gửi dữ liệu không hợp lệ | Validate lại ở API và workflow |
| Dùng display name làm resource ID | Đổi tên có thể làm đứt liên kết | Tách display name, slug và stable entity ID |
| Kiểm tra tên trùng ở client rồi tin kết quả | Race condition tạo hai dự án cùng tên | Unique constraint hoặc atomic reservation ở backend |
| Tự động sửa tên mà không cho người dùng biết | Tên thực tế khác tên người dùng đã xác nhận | Hiển thị giá trị chuẩn hóa và yêu cầu xác nhận khi cần |
| Đưa secret thô vào tham số | Secret có thể rò rỉ qua request, log hoặc generated files | Dùng secret reference và workload identity |
| Đổi default trong template cũ | Tạo dự án mới có hành vi khác ngoài dự kiến | Version hóa template và migration |
| Không kiểm thử trường hợp biên | Lỗi chỉ xuất hiện khi người dùng nhập dữ liệu thực tế | Test required, type, boundary, enum và concurrency |

## Câu hỏi tự kiểm tra

1. Tham số nào người dùng thực sự cần cung cấp và tham số nào có thể lấy từ catalog hoặc identity provider?
2. Schema cần kiểm tra những điều kiện nào và điều kiện nào phải được xử lý bằng authorization hoặc policy ở backend?
3. Vì sao cần tách display name, project slug và entity ID ổn định?
4. Quy tắc đặt tên tương thích với hệ thống đích nào và uniqueness scope được xác định ra sao?
5. Làm thế nào để ngăn hai request đồng thời tạo cùng một tên dự án?
6. Khi tham số này phụ thuộc tham số khác, schema hoặc backend biểu diễn điều kiện đó như thế nào?
7. Secret được tham chiếu và lấy trong workflow ra sao để không xuất hiện trong template hoặc log?
8. Thay đổi schema hoặc default nào được xem là breaking change và cần migration?
9. Bộ kiểm thử nào chứng minh schema, naming rule và template hoạt động đúng ở cả trường hợp hợp lệ lẫn không hợp lệ?

Một hợp đồng tham số tốt giúp người dùng cung cấp đúng thông tin với ít thao tác, schema giúp mọi client và backend hiểu cùng một cấu trúc, còn naming rule bảo đảm dự án được định danh nhất quán trong hệ sinh thái. Khi ba phần được version hóa, kiểm thử và tài liệu hóa, project template có thể trở thành nền tảng đáng tin cậy cho hoạt động self-service của IDP.
