# Giới hạn khả năng thực thi mã tùy ý từ biểu mẫu và tham số người dùng

Trong module `DEVOPS_INTERNAL_DEVELOPER_PLATFORM`, Internal Developer Platform (IDP) giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua những lộ trình chuẩn. Người dùng thường nhập tên service, repository, môi trường, cấu hình tài nguyên, phiên bản artifact, biến build hoặc tham số triển khai vào biểu mẫu. Những giá trị này có thể đi qua API, workflow engine, template generator, CLI, shell script, pipeline và provider adapter trước khi tạo ra tài nguyên.

Nếu một tham số được nối trực tiếp vào câu lệnh, script hoặc biểu thức template, dữ liệu do người dùng kiểm soát có thể bị diễn giải thành mã hoặc cú pháp điều khiển. Khi đó, một trường vốn chỉ được dùng làm tên repository hoặc tham số build có thể thay đổi lệnh được thực thi, đọc file ngoài phạm vi, gọi mạng tới địa chỉ không mong muốn hoặc chạy mã với quyền của worker. Đây là rủi ro nghiêm trọng trong IDP vì worker thường có quyền tạo tài nguyên, truy cập registry, đọc secret hoặc triển khai vào môi trường dùng chung.

Nền tảng cần giữ ranh giới rõ giữa mã được tổ chức tin cậy và dữ liệu do người dùng cung cấp. Biểu mẫu chỉ nên cho phép chọn những hành động đã định nghĩa; API xác thực kiểu và phạm vi của tham số; template và workflow xử lý dữ liệu bằng cơ chế cấu trúc; worker thực thi chương trình cố định với đối số tách biệt; môi trường chạy bị giới hạn quyền và tài nguyên. Mục tiêu là để người dùng cấu hình kết quả mong muốn mà không thể biến tham số thành lệnh hoặc mã tùy ý.

## 1. Hiểu rủi ro thực thi mã tùy ý trong IDP

Thực thi mã tùy ý xảy ra khi dữ liệu không đáng tin cậy được diễn giải như một phần của chương trình, câu lệnh hoặc cấu trúc điều khiển. Rủi ro có thể xuất hiện ở nhiều tầng:

- **Command injection:** giá trị nhập được ghép vào shell command và làm thay đổi lệnh.
- **Script injection:** dữ liệu được chèn vào script Bash, PowerShell, Python hoặc JavaScript rồi được thực thi.
- **Template injection:** biểu mẫu được đưa vào template engine và có thể đánh giá biểu thức hoặc truy cập object ngoài dự kiến.
- **Pipeline expression injection:** tham số được ghép vào cú pháp expression của hệ thống CI/CD.
- **Configuration injection:** dữ liệu làm thay đổi cấu trúc YAML, JSON, manifest hoặc IaC thay vì chỉ tạo một giá trị.
- **SQL injection:** tham số được nối vào câu SQL thay vì bind như dữ liệu.
- **Path manipulation:** giá trị tên hoặc đường dẫn làm công cụ đọc/ghi/xóa file ngoài thư mục được phép.
- **Argument injection:** giá trị được truyền như một đối số nhưng bị chương trình đích hiểu là option hoặc subcommand ngoài dự kiến.

Các rủi ro này có thể dẫn tới:

- Đọc hoặc sửa file trong workspace và filesystem của worker.
- Đọc secret, token hoặc credential mà worker có quyền truy cập.
- Thay đổi pipeline, artifact hoặc cấu hình triển khai.
- Truy cập cloud account, cluster hoặc namespace ngoài scope.
- Tải và thực thi mã từ nguồn không được phê duyệt.
- Gửi dữ liệu ra ngoài qua network egress.
- Tạo tài nguyên hoặc phát sinh chi phí trái phép.
- Làm hỏng repository, cache hoặc trạng thái IaC của nhóm khác.

Không phải mọi đầu vào bất thường đều là code injection. Tuy nhiên, mọi dữ liệu người dùng đi vào interpreter, shell, template engine, query builder hoặc parser có khả năng tạo cấu trúc đều cần được xử lý theo đúng ngữ cảnh.

## 2. Thiết lập ranh giới giữa code và data

Nguyên tắc cốt lõi là dữ liệu người dùng phải tiếp tục là dữ liệu trong suốt đường đi của request. Người dùng có thể chọn service, version, region hoặc profile được hỗ trợ; họ không được cung cấp một đoạn script để worker thực thi thay cho thao tác đã định nghĩa.

Ví dụ, biểu mẫu có thể cho phép chọn:

- Template ID từ catalog.
- Service name theo quy tắc đặt tên.
- Environment trong danh sách được phép.
- Resource profile như small, medium hoặc large.
- Artifact version hoặc digest thuộc registry được tin cậy.
- Feature flag đã đăng ký.
- Một tập biến cấu hình có schema rõ ràng.

Biểu mẫu không nên có trường chung chung như `command`, `shellScript`, `postInstallScript` hoặc `rawExpression` nếu sản phẩm không có một use case thực sự cần thực thi mã do người dùng cung cấp và một mô hình bảo vệ riêng.

Cần phân biệt ba loại nội dung:

| Loại | Ví dụ | Cách xử lý |
|---|---|---|
| Dữ liệu | Tên service, số replica, region | Validate theo schema và truyền như dữ liệu |
| Lựa chọn hành động | Template ID, operation type, resource profile | Ánh xạ qua allowlist tới hành động đã định nghĩa |
| Mã thực thi | Script, shell expression, template expression | Không nhận như tham số cấu hình thông thường; nếu được hỗ trợ phải có quy trình code execution riêng |

Một chuỗi ký tự không trở thành an toàn chỉ vì nó đến từ một biểu mẫu nội bộ. Người dùng có thể sửa request ngoài UI, gọi API trực tiếp hoặc gửi payload qua automation. Mọi ranh giới server-side phải coi đầu vào từ client là không đáng tin cậy.

## 3. Xác định nguồn đầu vào và luồng dữ liệu

Để ngăn injection, cần biết dữ liệu bắt đầu ở đâu và được sử dụng ở đâu. Trong một IDP, đầu vào có thể đến từ:

- Portal form và self-service API.
- CLI hoặc plugin tích hợp.
- Webhook từ repository hoặc hệ thống ngoài.
- Pipeline parameter và build variable.
- Metadata trong repository hoặc manifest.
- Message trong queue.
- File cấu hình được tải lên.
- Template parameter và custom property.
- Dữ liệu trả về từ provider hoặc công cụ bên ngoài.

Dữ liệu có thể đi qua nhiều bước: API validation, lưu request, serialize message, workflow evaluation, template rendering, command execution và provider API. Nếu chỉ validate ở giao diện, những đường vào khác vẫn có thể bỏ qua kiểm tra.

Một luồng dữ liệu cần được mô tả bằng các câu hỏi:

1. Ai có thể kiểm soát giá trị?
2. Giá trị được lưu ở đâu và có thể bị sửa sau submit không?
3. Thành phần nào đọc giá trị?
4. Giá trị có đi vào shell, interpreter, template hoặc query không?
5. Có bước decode, normalize hoặc concatenate nào làm thay đổi ý nghĩa không?
6. Quyền của thành phần xử lý dữ liệu là gì?
7. Có log hoặc error output nào phản chiếu giá trị không?
8. Có thể xác minh và giới hạn side effect trước khi thực thi không?

Đặc biệt, message trong queue không tự động đáng tin cậy chỉ vì nó được tạo sau khi API đã nhận request. Worker cần xác minh message, schema, nguồn phát và operation record trước khi sử dụng.

## 4. Thiết kế biểu mẫu theo schema và kiểu dữ liệu

Biểu mẫu nên mô tả rõ các trường được phép, kiểu dữ liệu, giá trị hợp lệ, phạm vi và default. Server phải áp dụng cùng schema hoặc schema tương đương; không được chỉ dựa vào validation của browser.

Ví dụ schema khái niệm:

~~~yaml
fields:
  serviceName:
    type: string
    required: true
    pattern: "^[a-z][a-z0-9-]{2,47}$"
  environment:
    type: enum
    values:
      - development
      - staging
  resourceProfile:
    type: enum
    values:
      - small
      - medium
      - large
  replicas:
    type: integer
    minimum: 1
    maximum: 10
  region:
    type: enum
    values:
      - region-a
      - region-b
~~~

Pattern trong ví dụ chỉ minh họa ý tưởng; schema thực tế cần dùng biểu thức hợp lệ theo validator được chọn và giới hạn chiều dài rõ ràng.

Nên ưu tiên:

- Enum cho lựa chọn cố định.
- Integer/number có min, max và đơn vị rõ.
- Boolean cho cờ bật/tắt.
- Object có schema lồng nhau cho cấu hình có cấu trúc.
- Array có giới hạn số phần tử và kiểu phần tử.
- String có giới hạn độ dài, charset hoặc format theo mục đích.
- URL được parse và kiểm tra scheme, host, port theo allowlist khi có truy cập mạng.
- Resource ID được tra cứu từ catalog/provider thay vì chấp nhận chuỗi tùy ý.

Không nên nhận toàn bộ cấu hình dưới dạng một chuỗi tự do rồi đưa qua shell hoặc template để phân tích. Dữ liệu có cấu trúc dễ validate, kiểm tra policy và serialize an toàn hơn.

## 5. Dùng allowlist cho lựa chọn hành động

Khi người dùng cần chọn một operation, template hoặc build profile, API nên nhận một định danh đã đăng ký và ánh xạ nó tới implementation cố định.

Ví dụ:

~~~json
{
  "operation": "create-environment",
  "templateId": "web-service",
  "environment": "development",
  "resourceProfile": "medium"
}
~~~

Server tra cứu `templateId` và `operation` trong catalog hoặc registry được quản lý. Client không được gửi tên executable, đường dẫn script hoặc command line để worker chạy trực tiếp.

Allowlist cần áp dụng cả với:

- Template ID và template version.
- Build tool hoặc runtime profile.
- Provider adapter.
- Region, cluster và namespace.
- Deployment strategy.
- Plugin hoặc action được phép.
- Artifact repository và image registry.
- Operation type và workflow name.

Không nên dùng denylist các ký tự như dấu chấm phẩy hoặc dấu pipe làm cơ chế bảo vệ chính. Shell và interpreter có nhiều cú pháp khác nhau; danh sách cấm thường bỏ sót cách biểu diễn hoặc encoding khác. Hãy giới hạn giá trị vào tập hợp và kiểu được phép theo mục đích sử dụng.

## 6. Tránh ghép chuỗi để tạo shell command

Lỗi command injection phổ biến nhất là nối đầu vào vào một chuỗi command rồi thực thi qua shell.

Ví dụ không an toàn:

~~~python
# Không an toàn: dữ liệu người dùng được ghép vào shell command.
command = "kubectl create namespace " + namespace_name
subprocess.run(command, shell=True, check=True)
~~~

Nếu `namespace_name` chứa cú pháp shell, shell có thể diễn giải thêm command hoặc thay đổi cách lệnh được thực hiện. Việc loại bỏ một vài ký tự đặc biệt không giải quyết triệt để vì quoting phụ thuộc shell và ngữ cảnh.

Cách tốt hơn là gọi chương trình bằng API process với executable cố định và danh sách đối số riêng:

~~~python
# An toàn hơn: không gọi shell để diễn giải chuỗi command.
subprocess.run(
    ["kubectl", "create", "namespace", namespace_name],
    shell=False,
    check=True,
    timeout=20
)
~~~

Cách này ngăn shell metacharacter trong giá trị trở thành cú pháp shell. Tuy nhiên, vẫn phải validate `namespace_name` theo quy tắc Kubernetes và kiểm soát option injection. Một đối số bắt đầu bằng dấu gạch ngang có thể bị chương trình đích hiểu là option nếu đặt sai vị trí. Khi công cụ hỗ trợ, dùng dấu phân cách `--` trước đối số positional; đồng thời dùng tên resource đã validate và không cho người dùng tự chọn flag tùy ý.

### Tách executable, arguments và environment

Một command invocation an toàn cần xác định riêng:

- Executable cố định từ đường dẫn hoặc image tin cậy.
- Danh sách argument có cấu trúc.
- Working directory được giới hạn.
- Environment variables được chọn lọc.
- Timeout và giới hạn tài nguyên.
- Quyền filesystem và network.
- Cách xử lý exit code và output.

Không nhận một trường `commandLine` rồi tách bằng dấu cách. Việc tự parse command line rất dễ tạo khác biệt giữa quoting, escaping và shell semantics trên từng hệ điều hành.

## 7. Không dùng shell khi có API hoặc thư viện chuyên dụng

Nếu mục tiêu là tạo namespace, repository, cloud resource, secret hoặc deployment, nên dùng API/SDK của nền tảng hoặc provider thay vì dựng lệnh shell.

Ví dụ:

- Dùng Kubernetes client để tạo Namespace và Deployment.
- Dùng cloud SDK để tạo resource qua API.
- Dùng Git provider API để tạo repository.
- Dùng secret manager API để tạo version.
- Dùng database driver với parameterized query.
- Dùng Terraform provider và plan/apply workflow được kiểm soát thay vì lệnh shell chứa tham số tùy ý.

API có schema, kiểu dữ liệu và response rõ ràng hơn. Nó cũng giúp authorization, audit và retry được thực hiện theo resource ID. Shell vẫn có thể cần cho build tool hoặc một số thao tác hệ thống, nhưng nên được giữ trong wrapper cố định do nền tảng quản lý.

### Khi bắt buộc phải gọi CLI

Nếu không có API phù hợp:

1. Dùng executable và phiên bản được pin trong worker image.
2. Truyền arguments dưới dạng array, không qua shell.
3. Validate từng argument theo schema của lệnh.
4. Không cho người dùng cung cấp flag hoặc subcommand tùy ý.
5. Dùng `--` nếu CLI hỗ trợ để kết thúc phần option.
6. Giới hạn working directory, environment và filesystem.
7. Đặt timeout, output limit và resource limit.
8. Kiểm tra exit code và xác minh trạng thái tài nguyên sau lệnh.
9. Không ghi secret hoặc command chứa credential vào log.

## 8. Xử lý Bash, PowerShell và script runner

Đôi khi workflow cần chạy script do đội nền tảng duy trì. Khi đó, script phải là artifact tin cậy, được version control, review và phát hành theo quy trình. Tham số người dùng chỉ được truyền qua interface dữ liệu đã định nghĩa.

Không nên tạo script động bằng cách thay chuỗi trực tiếp:

~~~bash
# Không an toàn: biến người dùng được chèn vào nội dung script.
script="deploy.sh --service $SERVICE_NAME --env $ENVIRONMENT"
bash -c "$script"
~~~

Thay vào đó, gọi script cố định với arguments riêng:

~~~bash
/usr/local/platform/bin/deploy-service   --service "$SERVICE_NAME"   --environment "$ENVIRONMENT"
~~~

Trong trường hợp này, shell expansion vẫn có thể xảy ra trong script wrapper; do đó wrapper cần quote biến đúng, không dùng `eval`, không ghép tiếp thành command string và validate các giá trị trước khi sử dụng. Nếu có thể, gọi trực tiếp process API từ worker thay vì tạo một shell trung gian.

Với PowerShell, tránh `Invoke-Expression` đối với dữ liệu người dùng. Dùng invocation operator với executable cố định và argument array, đồng thời validate đối số theo contract của command. Với Python, tránh `eval` và `exec`; với JavaScript, tránh `eval`, `Function` hoặc dynamic import dựa trên chuỗi người dùng.

### Không dùng dữ liệu làm tên hàm hoặc module động

Một tham số như `action` nên được ánh xạ qua bảng handler đã định nghĩa:

~~~python
handlers = {
    "create": create_environment,
    "delete": request_environment_deletion,
    "inspect": inspect_environment
}

handler = handlers.get(requested_action)
if handler is None:
    raise ValueError("Unsupported action")

handler(validated_request)
~~~

Không dùng `getattr(module, user_value)`, dynamic import hoặc tên function do client cung cấp nếu điều đó cho phép truy cập handler nội bộ ngoài allowlist.

## 9. Render template an toàn

Project template thường tạo YAML, JSON, Dockerfile, pipeline, manifest hoặc source code. Template engine có thể hỗ trợ biểu thức, include, filter và gọi helper. Nếu dữ liệu người dùng được diễn giải như cú pháp template, có thể xảy ra template injection.

Ví dụ, một template engine có biểu thức:

~~~text
service_name: {{ service_name }}
~~~

Cách render an toàn phụ thuộc vào engine và output format. Không nên giả định autoescape cho HTML sẽ bảo vệ YAML, shell, SQL hoặc pipeline. Escape phải đúng ngữ cảnh; một chuỗi được escape cho HTML không tự động an toàn khi đưa vào shell.

Các nguyên tắc:

- Template và helper logic do nền tảng sở hữu, review và version.
- User input chỉ đi vào placeholder dữ liệu đã định nghĩa.
- Tắt hoặc giới hạn dynamic evaluation, arbitrary include và helper nguy hiểm.
- Không cho phép người dùng thay đường dẫn template tùy ý.
- Không render một giá trị người dùng như template lần thứ hai.
- Không dùng template engine để thực thi code nếu chỉ cần serialize cấu hình.
- Giới hạn quyền truy cập file và object mà template có thể đọc.
- Kiểm tra output sau render theo schema của định dạng đích.

### Serialize cấu trúc thay vì nội suy chuỗi

Khi tạo YAML hoặc JSON, nên tạo object có kiểu rồi dùng serializer chuẩn. Ví dụ:

~~~python
import yaml

document = {
    "metadata": {
        "name": validated_name
    },
    "spec": {
        "replicas": validated_replicas
    }
}

rendered = yaml.safe_dump(document, sort_keys=False)
~~~

Cách này giữ giá trị đầu vào ở dạng scalar thay vì cho phép nó chèn thêm key, block hoặc cấu trúc YAML. Dùng parser/serializer an toàn và không bật khả năng deserialize object tùy ý từ dữ liệu không tin cậy.

## 10. Bảo vệ pipeline và workflow expression

Pipeline có thể dùng biểu thức để truy cập parameter, branch, commit message hoặc metadata. Nếu giá trị người dùng được nối vào script block hay expression, nó có thể làm thay đổi lệnh hoặc luồng điều khiển.

Cần phân biệt:

- Tham số truyền như environment variable hoặc input có kiểu.
- Biểu thức được hệ thống CI/CD đánh giá.
- Script source được runner thực thi.
- Tên job, step, action và executable.
- Artifact reference và nguồn mã được checkout.

Các nguyên tắc:

- Workflow source phải được quản lý và review như code.
- Người dùng chỉ chọn workflow đã đăng ký.
- Parameter được truyền qua input/environment có cấu trúc.
- Không chèn trực tiếp giá trị vào script source hoặc expression syntax.
- Không cho parameter điều khiển tên action hoặc executable ngoài allowlist.
- Pin action/plugin theo version hoặc digest được phê duyệt.
- Hạn chế quyền token của job theo từng bước.
- Chạy build từ pull request không tin cậy trong runner cô lập, không cấp secret production.
- Không dùng branch name, commit message hoặc tag như một command fragment.

Environment variable giảm rủi ro shell interpolation ở bước tạo workflow, nhưng script vẫn phải sử dụng biến an toàn. Ví dụ, nếu shell script ghép biến vào `eval`, command string hoặc dynamic code, rủi ro vẫn còn.

### Pull request từ nguồn không tin cậy

Mã nguồn trong pull request có thể sửa build script, package lifecycle hook hoặc test. Nếu pipeline chạy mã đó với credential có quyền ghi vào registry hoặc deploy production, contributor có thể chiếm quyền của runner.

Nên tách pipeline kiểm tra mã không tin cậy khỏi pipeline phát hành tin cậy:

- Runner tạm thời, không tái sử dụng workspace có secret.
- Không cấp credential production cho job chạy từ fork hoặc contributor không tin cậy.
- Hạn chế network egress và quyền truy cập metadata service.
- Tách quyền build/test khỏi quyền sign/publish/deploy.
- Chỉ cấp signing hoặc publishing capability sau khi có policy gate.
- Làm sạch workspace và cache giữa các job theo trust boundary.

## 11. Không để tham số làm thay đổi cấu trúc YAML, JSON và IaC

Cấu hình hạ tầng thường được sinh từ form. Nếu dùng string concatenation để tạo YAML, giá trị có thể chèn newline hoặc cấu trúc mới. Một trường tưởng là tên có thể tạo thêm field hoặc thay đổi resource.

Không nên:

~~~python
# Không an toàn: chuỗi nhập được nối trực tiếp vào YAML.
manifest = "metadata:\n  name: " + user_value
~~~

Nên tạo cấu trúc có kiểu, validate rồi serialize. Sau khi serialize, parse lại và kiểm tra schema hoặc policy trước khi gửi tới provider.

Với Terraform hoặc công cụ IaC:

- Dùng variable có type, validation và default rõ.
- Không tạo HCL source bằng cách nối chuỗi tùy ý.
- Không dùng provisioner để chạy shell với tham số không kiểm soát.
- Pin module source và version.
- Kiểm tra plan trước apply.
- Giới hạn provider credentials và workspace scope.
- Kiểm tra resource address và policy trước khi thực hiện destroy/update.

Không nên cho người dùng gửi một đoạn HCL hoặc YAML tùy ý vào form thông thường rồi thực thi với quyền của platform worker. Nếu sản phẩm hỗ trợ custom IaC, cần coi đó là một loại code execution riêng với review, isolation và quyền hạn tương ứng.

## 12. Parameterized query cho database và search

Nếu workflow lưu request hoặc truy vấn catalog, không được ghép chuỗi đầu vào vào SQL. Dùng prepared statement hoặc parameterized query để database phân biệt câu lệnh và dữ liệu.

Ví dụ không an toàn:

~~~python
query = "SELECT * FROM services WHERE name = '" + service_name + "'"
cursor.execute(query)
~~~

Ví dụ dùng tham số:

~~~python
cursor.execute(
    "SELECT id, name FROM services WHERE name = %s",
    (service_name,)
)
~~~

Placeholder syntax tùy driver. Parameterized query bảo vệ giá trị dữ liệu, nhưng không thể thay thế validation cho tên cột, bảng hoặc sort direction vì các thành phần cấu trúc đó thường không thể bind như giá trị. Nếu cần chọn sort field, hãy ánh xạ qua allowlist.

Cùng nguyên tắc áp dụng cho search query, filter DSL và expression builder: dùng API có cấu trúc, validate operator và field được phép, không đánh giá biểu thức tùy ý.

## 13. Bảo vệ đường dẫn file và workspace

Tham số người dùng có thể được dùng làm tên repository, thư mục, file cấu hình hoặc archive extraction path. Nếu ghép trực tiếp, người dùng có thể tạo path traversal để đọc/ghi/xóa file ngoài workspace.

Các nguyên tắc:

- Dùng root directory cố định do worker cấu hình.
- Chấp nhận identifier thay vì absolute path tùy ý.
- Chuẩn hóa đường dẫn và xác minh kết quả vẫn nằm trong root.
- Xử lý symlink và junction theo policy.
- Không cho user input quyết định executable path.
- Giới hạn file extension, kích thước và số lượng file tải lên.
- Kiểm tra archive entry để ngăn path traversal khi giải nén.
- Dùng thư mục tạm riêng theo operation và xóa sau khi hoàn tất.
- Không ghi đè file ngoài phạm vi operation.

Ví dụ, user có thể nhập repository name; server tự tạo workspace path từ operation ID và slug đã validate. Không nên nhận trực tiếp một trường `outputPath` rồi dùng để ghi file trên worker.

Với archive hoặc project bundle, cần kiểm tra từng entry path sau khi normalize. Không tin tên file bên trong archive chỉ vì file được upload qua portal.

## 14. Kiểm soát URL và tham số gọi dịch vụ ngoài

Một form có thể yêu cầu URL của webhook, Git repository hoặc package registry. Nếu worker truy cập URL do người dùng tùy ý cung cấp, rủi ro có thể gồm SSRF, truy cập endpoint nội bộ hoặc tải artifact không đáng tin.

Cần:

- Parse URL bằng thư viện chuẩn.
- Chỉ cho phép scheme cần thiết, thường là HTTPS cho endpoint ngoài.
- Kiểm tra hostname theo allowlist hoặc policy domain.
- Chặn loopback, link-local, private network và metadata endpoints khi không có use case được phê duyệt.
- Xác minh DNS và địa chỉ đích ở thời điểm kết nối để giảm DNS rebinding.
- Kiểm soát redirect và kiểm tra lại đích sau mỗi redirect.
- Giới hạn port, timeout, response size và content type.
- Không chuyển credential nội bộ tới host do người dùng kiểm soát.
- Không tin archive hoặc script được tải chỉ vì URL hợp lệ.

URL validation và code execution là hai vấn đề liên quan nhưng khác nhau. Một URL không gây command injection vẫn có thể khiến worker truy cập dịch vụ nội bộ. Do đó, cần cả validation đầu vào và network egress policy.

## 15. Xử lý secret và credential trong quá trình thực thi

Worker của IDP có thể cần credential để gọi cloud API, registry hoặc secret manager. Nếu dữ liệu người dùng có thể điều khiển command, template hoặc script, họ có thể tìm cách đọc các credential này.

Các biện pháp:

- Không đưa secret vào command line hoặc tham số dễ xuất hiện trong process listing.
- Không ghi secret vào stdout, stderr, exception hoặc debug log.
- Dùng workload identity và credential ngắn hạn.
- Chỉ cấp secret cần thiết cho operation và scope cụ thể.
- Tách worker theo mức độ tin cậy và loại tác vụ.
- Không cấp secret production cho build job xử lý mã không tin cậy.
- Mask output như lớp bảo vệ bổ sung, không coi masking là kiểm soát duy nhất.
- Thu hồi credential khi operation kết thúc hoặc bị hủy.
- Kiểm tra file artifact và workspace trước khi lưu cache hoặc upload.

Không nên truyền plaintext secret qua message queue hoặc lưu trong workflow history. Message nên mang secret reference và worker lấy giá trị từ secret manager theo workload identity khi thực sự cần.

## 16. Cô lập worker và giới hạn quyền thực thi

Validation không thể bảo đảm mọi lỗi đều được phát hiện. Nếu một bước vẫn cần xử lý mã hoặc script từ nguồn không tin cậy, phải giới hạn hậu quả bằng isolation và least privilege.

Một worker execution environment nên có:

- Container hoặc VM tạm thời cho từng job hoặc trust domain.
- Filesystem chỉ ghi trong workspace riêng.
- Không mount Docker socket hoặc host credential nếu không cần.
- Không chạy privileged container.
- User không phải root và capability tối thiểu.
- CPU, memory, process count và disk quota.
- Timeout cho toàn job và từng command.
- Network egress allowlist hoặc proxy kiểm soát.
- Không truy cập metadata endpoint hoặc control plane ngoài scope.
- Secret chỉ được cấp khi cần và theo job identity.
- Workspace, process và credential được dọn sau khi kết thúc.

Sandbox giảm blast radius nhưng không thay thế kiểm tra quyền. Nếu worker có quyền cloud admin, một container cô lập vẫn có thể thực hiện hành động rộng qua API được cấp. Quyền của workload identity cần được giới hạn độc lập với isolation runtime.

### Tách build, sign, publish và deploy

Không nên để một job chạy mã người dùng vừa có quyền build, vừa có quyền ký artifact, publish vào registry production và deploy. Có thể tách:

1. Build/test trong sandbox không có secret phát hành.
2. Kiểm tra artifact, provenance và policy.
3. Signing service nhận artifact đã được xác minh và ký bằng workload identity riêng.
4. Publish service chỉ đẩy artifact được phép.
5. Deployment worker chỉ triển khai digest đã được phê duyệt.

Sự phân tách này ngăn mã build không tin cậy trực tiếp sử dụng signing key hoặc credential production.

## 17. Kiểm soát output và dữ liệu trả về

Output của công cụ cũng có thể chứa dữ liệu không tin cậy. Ví dụ, compiler error, test output, package script hoặc command output có thể chứa chuỗi giống HTML/terminal control sequence hoặc thông tin nhạy cảm.

Cần:

- Escape output theo ngữ cảnh khi hiển thị trên portal.
- Không render HTML do tool hoặc user cung cấp như trusted markup.
- Giới hạn độ dài stdout/stderr và số dòng lưu.
- Mask secret và credential đã biết.
- Loại bỏ terminal escape sequence nguy hiểm khi hiển thị.
- Không đưa raw output vào template hoặc command tiếp theo.
- Phân loại output thành dữ liệu và không tự động thực thi.
- Lưu artifact/log với quyền truy cập theo operation và owner.

Nếu output được sử dụng làm input cho bước tiếp theo, cần parse theo schema và validate lại. Không nên lấy một chuỗi từ command output rồi nối vào shell command tiếp theo.

## 18. Kiến trúc xử lý tham số an toàn trong IDP

Một luồng an toàn có thể tách rõ các điểm kiểm soát:

~~~mermaid
flowchart TD
    A[User form or API request] --> B[Authenticate and authorize]
    B --> C[Validate typed schema and allowlists]
    C --> D[Create immutable operation record]
    D --> E[Resolve trusted template and action]
    E --> F[Build structured arguments/config]
    F --> G[Worker revalidates scope and policy]
    G --> H[Execute fixed tool/API in isolated environment]
    H --> I[Validate result and resource postconditions]
    I --> J[Record audit and publish status]
    C -->|Invalid| X[Reject request]
    G -->|Denied or stale| Y[Block operation]
~~~

Các ranh giới quan trọng:

- API xác thực người gửi và quyền trên resource.
- Schema validator loại bỏ trường không được hỗ trợ.
- Template resolver chỉ chọn template đã đăng ký.
- Workflow lưu request revision và tham số đã xác thực.
- Worker xác minh operation, policy và scope trước side effect.
- Process runner chỉ chạy executable cố định với argument array.
- Sandbox giới hạn filesystem, network và resource.
- Result validator xác minh postcondition.
- Audit ghi lại hành động và định danh, không ghi secret.

Không nên cho worker nhận một blob JSON rồi tự quyết định lệnh dựa trên trường `command` hoặc `script`. Workflow phải ánh xạ operation type sang handler code đã được review.

## 19. Ví dụ: tạo project từ biểu mẫu an toàn

Một lập trình viên tạo service mới qua IDP. Biểu mẫu yêu cầu:

- Service name.
- Team owner.
- Template ID.
- Runtime profile.
- Environment khởi tạo.
- Resource profile.

Server xác thực người gửi và kiểm tra họ có quyền tạo service trong team. Sau đó server validate service name, tra template ID trong catalog, xác nhận runtime/environment/profile thuộc allowlist và tạo operation record bất biến.

Worker nhận operation ID, tải dữ liệu đã validate từ kho request, xác minh policy và gọi template generator. Template generator nhận object có kiểu, tạo file qua serializer và không thực thi giá trị nhập. Khi cần tạo repository, worker gọi Git provider API bằng service identity có quyền tạo repository trong organization được phép.

Ví dụ request:

~~~json
{
  "serviceName": "orders-api",
  "ownerTeamId": "team-commerce",
  "templateId": "web-service",
  "runtimeProfile": "node-lts",
  "initialEnvironment": "development",
  "resourceProfile": "small"
}
~~~

Người dùng không được gửi `gitCommand`, `postCreateScript`, `shell` hoặc `templateExpression`. Nếu template cần post-generation action, đó phải là action cố định được định nghĩa và review trong template release, không phải script tùy ý lấy từ form.

## 20. Ví dụ: chạy công cụ build với tham số do người dùng chọn

Giả sử IDP cho phép chọn package build profile. Cách không an toàn là ghép package name hoặc build option vào một command string và gọi shell.

Cách an toàn hơn:

~~~python
ALLOWED_PROFILES = {
    "release": ["--configuration", "Release"],
    "debug": ["--configuration", "Debug"]
}

def build_project(profile, project_path):
    if profile not in ALLOWED_PROFILES:
        raise ValueError("Unsupported build profile")

    validated_path = resolve_workspace_project(project_path)

    args = [
        "/usr/bin/dotnet",
        "build",
        validated_path,
        *ALLOWED_PROFILES[profile]
    ]

    return subprocess.run(
        args,
        shell=False,
        cwd=validated_path,
        env=build_environment_allowlist(),
        check=True,
        timeout=600,
        capture_output=True,
        text=True
    )
~~~

Ví dụ này vẫn cần bảo vệ executable image, workspace resolution, environment, package restore sources và quyền network. Việc dùng `shell=False` ngăn shell parsing nhưng không làm cho mọi argument an toàn. Profile được ánh xạ qua allowlist; đường dẫn được tạo từ workspace đã kiểm tra; executable và option do nền tảng quản lý.

## 21. Kiểm thử khả năng chống injection

Kiểm thử cần bao gồm cả validation, serialization, command execution và quyền worker. Không chỉ kiểm tra dữ liệu hợp lệ có hoạt động.

Các nhóm kiểm thử:

- **Schema validation:** thiếu trường, sai kiểu, chuỗi quá dài, số ngoài range, enum không tồn tại.
- **Shell metacharacters:** dấu chấm phẩy, pipe, ampersand, command substitution và newline.
- **Argument injection:** giá trị bắt đầu bằng option, flag lạ hoặc subcommand.
- **Template injection:** biểu thức template, include path và dynamic helper.
- **YAML/JSON structure injection:** newline, colon, anchor, tag hoặc cấu trúc lồng bất thường.
- **Pipeline expression injection:** chuỗi chứa cú pháp expression hoặc script delimiter.
- **Path traversal:** đường dẫn tương đối lên thư mục cha, absolute path, symlink và archive entry.
- **URL/SSRF:** loopback, private address, metadata endpoint, redirect và DNS rebinding.
- **SQL injection:** quote, comment delimiter và payload trong filter/sort.
- **Queue tampering/replay:** message thiếu nguồn tin cậy, operation ID sai hoặc revision cũ.
- **Privilege boundary:** thử đọc secret, ghi file hoặc gọi provider ngoài scope.
- **Output handling:** command output chứa HTML, terminal control hoặc secret marker.

Các payload kiểm thử cần được dùng trong môi trường cô lập và xác nhận rằng chúng chỉ được xử lý như dữ liệu hoặc bị từ chối. Không nên chạy thử payload phá hoại trên production.

### Kiểm thử regression cho wrapper

Mỗi process wrapper cần test rằng:

- Executable đúng và không thể bị thay bởi input.
- Arguments được truyền tách biệt.
- Shell không được bật ngoài trường hợp đã review.
- Working directory nằm trong workspace cho phép.
- Environment không chứa secret ngoài scope.
- Timeout và output limit hoạt động.
- Exit code được xử lý đúng.
- Tài nguyên được tạo chỉ nằm trong target scope.
- Retry không lặp side effect ngoài ý muốn.

## 22. Audit và provenance của hành động thực thi

Khi một thao tác được khởi chạy, cần có bằng chứng về code nào đã chạy, với tham số nào và bằng quyền nào. Không cần lưu plaintext secret hoặc toàn bộ payload nhạy cảm để đạt khả năng truy vết.

Audit record có thể gồm:

- Request ID và operation ID.
- Actor, issuer và workload identity.
- Operation type và target resource scope.
- Template ID/version hoặc tool image digest.
- Phiên bản workflow và handler.
- Schema version và request revision.
- Các tham số không nhạy cảm hoặc hash của cấu hình đã chuẩn hóa.
- Policy decision và approval reference.
- Executable identity và exit code.
- Thời gian bắt đầu/kết thúc, timeout và retry.
- Resource ID được tạo/thay đổi.
- Kết quả postcondition và trạng thái cuối.

Với artifact được tạo, có thể lưu provenance liên kết source revision, template version, builder image, dependency metadata và artifact digest. Nhờ đó, đội nền tảng biết artifact được tạo từ workflow nào và có thể xác định nguồn gốc khi điều tra.

Không lưu raw command chứa secret, token hoặc nội dung nhạy cảm. Nếu cần lưu tham số để tái lập, phải loại bỏ secret và kiểm soát quyền truy cập.

## 23. Quản lý ngoại lệ và trường hợp cần custom code

Một số đội có thể cần build step hoặc automation riêng. Việc hỗ trợ custom code không nên được mở bằng một trường script tùy ý trong form chung.

Nếu sản phẩm thực sự cần custom execution, phải định nghĩa riêng:

- Ai được phép đăng ký và review code.
- Code được lưu trong repository nào và được pin bằng revision/digest nào.
- Quy trình review, scan và phê duyệt.
- Runtime/sandbox và network egress.
- Workload identity và secret scope.
- CPU, memory, disk, process và timeout.
- Artifact output và provenance.
- Cách hủy, retry, cleanup và audit.
- Điều kiện cho phép truy cập production hoặc shared resource.

Custom code nên được xem như một artifact phần mềm có lifecycle, owner và release process. Worker không nên tải script từ URL người dùng cung cấp rồi thực thi trực tiếp. Nếu script được phê duyệt, nên tham chiếu bằng immutable commit hoặc artifact digest và kiểm tra provenance trước khi chạy.

Ngoại lệ phải có owner, lý do, scope, thời hạn và người phê duyệt. Không nên biến ngoại lệ thành cơ chế bỏ qua validation hoặc quyền tối thiểu.

## 24. Đo lường hiệu quả kiểm soát thực thi

Đội nền tảng cần đo khả năng ngăn input nguy hiểm và mức độ an toàn của worker mà không tạo quá nhiều ma sát cho luồng hợp lệ.

| Nhóm đo lường | Chỉ số gợi ý | Ý nghĩa |
|---|---|---|
| Input quality | Tỷ lệ request bị từ chối theo schema/rule | Biểu mẫu có rõ và phù hợp không? |
| Execution safety | Tỷ lệ operation dùng process API/SDK thay shell string | Đường thực thi có giữ code/data separation không? |
| Template safety | Số template cho phép dynamic evaluation hoặc custom include | Bề mặt template injection lớn đến đâu? |
| Worker isolation | Tỷ lệ job chạy với identity và sandbox theo policy | Worker có được giới hạn đúng không? |
| Secret exposure | Số lần phát hiện secret trong log/output/artifact | Credential có bị rò rỉ không? |
| Security testing | Số lỗi injection và bypass phát hiện qua CI/red-team | Kiểm soát có được kiểm tra không? |
| Policy enforcement | Số operation bị chặn do scope hoặc action không hợp lệ | Authorization có chặn side effect không? |
| Reliability | Timeout, retry, worker crash và cleanup failure | Kiểm soát có ảnh hưởng workflow không? |
| Developer experience | Tỷ lệ request hợp lệ thành công và thời gian hoàn tất | Bảo vệ có giữ được self-service thuận tiện không? |
| Provenance | Tỷ lệ operation có tool/template digest và audit đầy đủ | Có thể truy vết code đã chạy không? |

Không nên xem số request bị từ chối càng cao là càng an toàn. Tỷ lệ cao có thể phản ánh schema khó dùng hoặc lỗi cấu hình. Cần phân tích reason code, false positive, lỗi bị phát hiện và mức độ rủi ro được ngăn chặn.

## 25. Những sai lầm cần tránh

- **Chỉ validate ở UI:** API hoặc queue vẫn có thể nhận dữ liệu khác.
- **Dùng denylist ký tự:** dễ bỏ sót cú pháp và encoding khác.
- **Nối input vào shell command:** dữ liệu có thể trở thành lệnh.
- **Dùng `eval`, `exec` hoặc `Invoke-Expression`:** biến chuỗi thành code.
- **Tự parse command line:** quoting và escaping không nhất quán.
- **Cho người dùng chọn executable hoặc script path:** mở rộng quyền điều khiển worker.
- **Ghép chuỗi để sinh YAML/JSON/IaC:** input có thể thay đổi cấu trúc.
- **Dùng HTML autoescape cho mọi output:** escaping không thể dùng chung mọi ngữ cảnh.
- **Cho phép template include hoặc helper tùy ý:** có thể đọc file hoặc gọi chức năng ngoài dự kiến.
- **Đưa parameter trực tiếp vào pipeline expression:** có thể thay đổi script hoặc control flow.
- **Coi `shell=False` là đủ:** argument injection, path, quyền và semantics của chương trình vẫn cần kiểm soát.
- **Chạy mã PR không tin cậy với secret phát hành:** runner có thể bị chiếm quyền.
- **Dùng worker có quyền quá rộng:** một lỗi có thể ảnh hưởng nhiều service.
- **Không giới hạn network egress:** mã chạy trong sandbox vẫn có thể gọi dịch vụ nội bộ.
- **Ghi raw command/output:** có thể lộ secret hoặc dữ liệu nhạy cảm.
- **Không kiểm thử negative path:** chỉ kiểm tra happy path không phát hiện bypass.

## 26. Tiêu chí của một IDP hạn chế thực thi mã tùy ý hiệu quả

Một nền tảng an toàn thường đáp ứng các tiêu chí sau:

- Biểu mẫu nhận dữ liệu có kiểu và hành động từ allowlist.
- API validate lại schema, authorization và resource scope.
- Code/template/workflow được quản lý như artifact tin cậy có version và review.
- User input không được diễn giải thành shell, script hoặc expression.
- Ưu tiên API/SDK; khi gọi process, executable cố định và arguments tách biệt.
- CLI options, working directory và environment được kiểm soát.
- Template serialize cấu trúc bằng thư viện phù hợp, không nối chuỗi tùy ý.
- Pipeline parameter không được chèn trực tiếp vào script source.
- SQL dùng parameterized query; path và URL được kiểm tra theo scope.
- Worker chạy với least privilege, isolation, timeout và network policy.
- Build từ mã không tin cậy không có quyền signing, publish hoặc deploy production.
- Secret không đi vào command line, queue payload hoặc log.
- Output được xử lý như dữ liệu không tin cậy và giới hạn kích thước.
- Custom code có quy trình đăng ký, review, pin và sandbox riêng.
- CI kiểm thử injection, argument manipulation, path traversal và privilege boundary.
- Audit liên kết actor, operation, tool/template version, artifact digest và kết quả.

Khi ranh giới giữa code và data được giữ rõ, người dùng có thể cấu hình dịch vụ qua biểu mẫu mà không điều khiển trực tiếp chương trình chạy trên worker. IDP chỉ thực thi các hành động đã định nghĩa, xử lý tham số theo schema, giới hạn quyền của môi trường chạy và xác minh kết quả trước khi công bố. Nhờ đó, self-service có thể mở rộng cho nhiều nhóm mà không biến workflow nền tảng thành một kênh thực thi mã tùy ý với quyền rộng.

