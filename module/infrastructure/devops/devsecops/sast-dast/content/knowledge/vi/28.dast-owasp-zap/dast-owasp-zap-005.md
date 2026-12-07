# Nhập OpenAPI và chuẩn bị dữ liệu gọi API hợp lệ

## Mục tiêu bài học

Một lần kiểm thử **DAST** bằng OWASP ZAP có thể hoàn tất với rất ít cảnh báo nhưng vẫn **chưa kiểm tra được API quan trọng nào**. Nguyên nhân thường không nằm ở việc thiếu rule tấn công, mà ở bước chuẩn bị: người kiểm thử nhập sai OpenAPI, base URL trỏ về môi trường không được phép, path parameter dùng ID không tồn tại, token hết hạn, request body thiếu trường bắt buộc hoặc scanner chỉ nhận được HTTP 400/401/403. Nếu những request ban đầu **không đi qua được luồng nghiệp vụ hợp lệ**, scanner không tiếp cận được code path cần đánh giá.

Bài này thuộc chương **DAST với ZAP** của module **DEVSECOPS_SAST_DAST**, có mục tiêu phân biệt SAST và DAST, thực hành phân tích mã nguồn và ứng dụng chạy bằng Semgrep, CodeQL, ZAP, rồi đưa các bước kiểm thử vào CI/CD. Trọng tâm là **nhập định nghĩa OpenAPI và chuẩn bị bộ yêu cầu API hợp lệ, có phạm vi, có xác thực và có dữ liệu thử nghiệm an toàn** trước khi đánh giá bảo mật.

Sau bài học, bạn có thể:

- Giải thích vì sao **OpenAPI là bản mô tả API, không phải bằng chứng endpoint đã được kiểm thử**.
- Đọc các trường OpenAPI quan trọng: **servers, paths, methods, parameters, requestBody, content, schemas, examples, securitySchemes, security** và **$ref**.
- Chuẩn bị định nghĩa OpenAPI với **base URL staging chính xác**, không vô tình gửi requests đến production hoặc dịch vụ bên thứ ba.
- Nhập OpenAPI bằng **ZAP Desktop**, **Automation Framework** hoặc **ZAP API Scan** trong phạm vi đã được phê duyệt.
- Chuẩn bị **path IDs, query values, headers, JSON bodies, token và tài khoản thử nghiệm** để đi qua luồng hợp lệ.
- Phân biệt **authentication**, **authorization**, **request validity** và **coverage**; không xem HTTP 2xx đơn lẻ là kiểm thử đã đạt.
- Xây ma trận **operation × method × role × fixture**, ghi nhận coverage gaps, xử lý lỗi 400/401/403/404/429/5xx.
- Thiết lập preflight, allowlist, giới hạn tốc độ, read-only phase, an toàn dữ liệu và CI/CD gate.
- Kết hợp SAST với DAST để xác minh findings và quản lý false positives/false negatives có bằng chứng.

## 1. Vì sao phải có request hợp lệ trước khi DAST có giá trị?

**SAST** quan sát mã nguồn mà không cần gửi HTTP requests; **DAST** đánh giá hành vi của ứng dụng đang chạy. ZAP không thể kiểm tra logic phía sau một operation nếu request luôn bị loại ngay ở tầng schema, xác thực hoặc định tuyến.

Ví dụ một API báo giá:

~~~http
POST /api/v1/quotes HTTP/1.1
Host: staging.example.test
Content-Type: application/json
Authorization: Bearer <TEST_TOKEN>

{"itemId":"item-0001","quantity":2}
~~~

Giả sử trong môi trường **staging cô lập, được phép kiểm thử**, item-0001 là sản phẩm tổng hợp hợp lệ, token thuộc tài khoản USER thử nghiệm và endpoint POST này được chủ hệ thống xác nhận **không tạo đơn hàng hoặc side effect bền vững**. Khi đó một response 200 có JSON báo giá có thể cho thấy request đã tới logic cần quan sát.

Ngược lại:

~~~http
POST /api/v1/quotes HTTP/1.1
Host: staging.example.test
Content-Type: application/json

{"itemId":"does-not-exist","quantity":"abc"}
~~~

Nếu request này luôn nhận 400 hoặc 401, nó có thể chỉ kiểm tra **validation/authentication**, chưa đi qua chức năng báo giá chính. Chưa đủ căn cứ khẳng định ZAP đã kiểm tra logic phía sau.

### Hai mục tiêu khác nhau

| Giai đoạn | Câu hỏi | Ví dụ dấu hiệu đạt |
| --- | --- | --- |
| **Chuẩn bị request hợp lệ** | Scanner có thực sự chạm tới code path hợp lệ không? | Đúng host, đúng principal, ID tồn tại, body hợp schema, response đúng contract |
| **Kiểm thử bảo mật** | Khi thay đầu vào/trạng thái hợp lệ, ứng dụng có lỗi security không? | DAST observation + kiểm tra tác động và triage |

Đây là thứ tự **định hướng**, không có nghĩa mọi kiểm thử bảo mật đều phải xuất phát từ 200: **401/403, 400 và 404** cũng có thể là kết quả **đúng kỳ vọng** của các **negative security tests**. Điều quan trọng là **mỗi request được gắn với expected outcome**.

### Quy trình tổng thể

~~~mermaid
flowchart TD
    A["OpenAPI được rà soát"] --> B["Xác nhận scope và staging target"]
    B --> C["Import định nghĩa vào ZAP"]
    C --> D["Inventory operation/method và tham số"]
    D --> E["Chuẩn bị synthetic fixtures, path ID, body, auth"]
    E --> F["Preflight: đúng deploy, principal, response, side effect"]
    F --> G{"Request nền hợp lệ và an toàn?"}
    G -->|Không| H["Sửa spec/fixture/auth; ghi coverage gap"]
    H --> F
    G -->|Có| I["Passive observations / active checks được duyệt"]
    I --> J["Triage findings và đối chiếu API coverage"]
    J --> K["CI/CD report + retest trên đúng revision"]
~~~

**Đừng chạy active scan ngay sau khi import một file OpenAPI bất kỳ.** Import có thể phát sinh HTTP requests; active scan còn có thể gửi nhiều request biến đổi đầu vào, bao gồm method tạo side effects.

## 2. OpenAPI chứa gì và không chứa gì?

OpenAPI mô tả **hợp đồng giao diện API**: URL tương đối, HTTP method, parameters, body schema, responses, hình thức xác thực và ví dụ dữ liệu. ZAP OpenAPI add-on có thể dùng các thông tin này để **khám phá/nhập các API requests**.

| Thành phần | Nội dung | Tác dụng khi chuẩn bị DAST |
| --- | --- | --- |
| **openapi / info** | Phiên bản đặc tả, tên và version API | Biết nguồn spec và tính tương thích |
| **servers** | Base URL, scheme, authority, base path | Xác định target; kiểm tra tránh production |
| **paths** | Danh sách đường dẫn | Tạo inventory, phát hiện thiếu API |
| **get/post/put/patch/delete...** | Operations theo HTTP method | Lập policy method an toàn |
| **parameters** | path, query, header, cookie | Tạo request với giá trị hợp lệ |
| **requestBody** | Content type và schema body | Chuẩn bị JSON/multipart/form theo yêu cầu |
| **responses** | Mã phản hồi, body schema và content type | Kiểm tra expected–observed |
| **components.schemas** | Định nghĩa kiểu dữ liệu và ràng buộc | Tạo fixture đúng kiểu/required/enum |
| **components.securitySchemes** | Bearer, API key, OAuth2... | Biết cơ chế auth cần cấu hình |
| **security** | Operation nào yêu cầu cơ chế nào | Thiết kế users/roles trong ZAP và API tests |
| **$ref** | Tham chiếu schema/parameter/... | Cần resolve an toàn để có định nghĩa đầy đủ |
| **examples / example** | Dữ liệu mẫu | Khởi đầu cho fixture, nhưng phải rà soát |

**OpenAPI không tự mô tả đầy đủ chính sách nghiệp vụ**, ví dụ USER A không được đọc object của USER B hoặc thao tác DELETE phải gửi approval. Nó cũng không tự chứa mật khẩu/token hợp lệ, cách refresh session, ID fixture thật và quy tắc không gây side effect. Những thông tin này phải được chuẩn bị thêm.

### Phiên bản OpenAPI

ZAP OpenAPI add-on hỗ trợ nhiều bản Swagger/OpenAPI, bao gồm **2.0, 3.0 và 3.1** theo tài liệu add-on, nhưng chức năng chi tiết và độ tương thích thực tế còn phụ thuộc phiên bản ZAP, add-on, parser, schema cụ thể và loại nội dung. Hãy pin version và kiểm tra import warnings; không chỉ nhìn số paths được tạo.

Tham khảo: [Tài liệu OpenAPI Support của ZAP](https://www.zaproxy.org/docs/desktop/addons/openapi-support/).

## 3. OpenAPI 3.0.3 tối giản cho môi trường thử nghiệm

Đây là **định nghĩa giả định dành cho phòng lab**, dùng hostname thuộc miền ví dụ **staging.example.test**, không đại diện một hệ thống thực. Nó mô tả ba operation: xem danh mục, xem một sản phẩm và tạo **bản tính giá thử**. Không bao gồm API xóa dữ liệu.

~~~yaml
openapi: 3.0.3
info:
  title: Synthetic Catalog & Quote API
  version: "1.0.0"
  description: "Chỉ dùng trong staging cô lập cho kiểm thử được phê duyệt"

servers:
  - url: https://staging.example.test/api/v1
    description: "Authorized staging target only"

paths:
  /items:
    get:
      operationId: listItems
      summary: "Danh sách mặt hàng thử"
      security: []
      parameters:
        - name: limit
          in: query
          required: false
          schema:
            type: integer
            minimum: 1
            maximum: 50
          example: 5
      responses:
        "200":
          description: "Danh sách mẫu"
          content:
            application/json:
              schema:
                type: array
                items:
                  $ref: "#/components/schemas/Item"

  /items/{itemId}:
    get:
      operationId: getItem
      summary: "Chi tiết mặt hàng thử"
      security: []
      parameters:
        - name: itemId
          in: path
          required: true
          schema:
            type: string
            pattern: "^item-[a-z0-9]{4}$"
          example: item-0001
      responses:
        "200":
          description: "Thông tin item"
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/Item"
        "404":
          description: "Không tìm thấy item"

  /quotes:
    post:
      operationId: calculateQuote
      summary: "Tính báo giá thử, không ghi đơn hàng"
      security:
        - TestBearer: []
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: "#/components/schemas/QuoteRequest"
            examples:
              validQuote:
                summary: "Báo giá dùng fixture tổng hợp"
                value:
                  itemId: item-0001
                  quantity: 2
      responses:
        "200":
          description: "Báo giá thử"
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/QuoteResponse"
        "400":
          description: "Input không hợp lệ"
        "401":
          description: "Chưa được xác thực"

components:
  securitySchemes:
    TestBearer:
      type: http
      scheme: bearer
      bearerFormat: JWT

  schemas:
    Item:
      type: object
      required: [id, label]
      properties:
        id:
          type: string
          example: item-0001
        label:
          type: string
          example: Synthetic item

    QuoteRequest:
      type: object
      required: [itemId, quantity]
      additionalProperties: false
      properties:
        itemId:
          type: string
          example: item-0001
        quantity:
          type: integer
          minimum: 1
          maximum: 5
          example: 2

    QuoteResponse:
      type: object
      required: [itemId, quantity, total]
      properties:
        itemId:
          type: string
        quantity:
          type: integer
        total:
          type: number
          format: double
~~~

### Đọc đặc tả này đúng cách

- **servers.url** chỉ tới staging giả định; nếu nhập file thật, phải kiểm tra URL đã được duyệt.
- **paths** nối sau base path **/api/v1**. Vì vậy GET /items trở thành **GET /api/v1/items** trên server đó.
- **{itemId}** là placeholder, không phải string cần gửi nguyên văn. Nó cần một ID fixture **đã tồn tại**.
- **example** giúp tạo mẫu nhưng **không bảo đảm dữ liệu đang tồn tại** trên staging.
- **security: []** trong hai GET là ví dụ **công khai theo hợp đồng giả định**; không nên gỡ authentication ở API thật chỉ để kiểm thử dễ hơn.
- **TestBearer** mô tả dạng bearer; nó **không cấp token** cho ZAP.
- **QuoteRequest.quantity** yêu cầu số nguyên từ 1–5; giá trị "2" kiểu string có thể bị ứng dụng từ chối.
- **POST /quotes** được *giả định* không ghi dữ liệu bền vững. Phải kiểm chứng implementation và đồng ý của owner trước khi cho công cụ gọi tự động.

### Một sửa đổi nhỏ có thể khiến scan sai target

Nếu file spec tải từ production có:

~~~yaml
servers:
  - url: https://api.production.example.test/v1
~~~

**Không import và dùng ngay.** Hãy dùng bản spec/target override được review cho staging, kiểm tra host/port/base path và chặn egress ngoài allowlist. URL production ở ví dụ vẫn là **hostname hư cấu**, chỉ minh họa nguy cơ.

## 4. Phân biệt import thành công và API request hợp lệ

Đây là hai bước khác nhau:

| Bước | Đầu ra | Chưa bảo đảm |
| --- | --- | --- |
| **Parse/import OpenAPI** | ZAP nhận paths, methods và có thể tạo request messages/data-driven nodes | Host có sẵn, ID tồn tại, token hợp lệ, request đến logic chính |
| **Gửi request theo hợp đồng** | HTTP response theo schema/role/fixture kỳ vọng | Không có lỗ hổng bảo mật |
| **Kiểm tra bảo mật** | Observation trong điều kiện test cụ thể, có triage | Toàn hệ thống không có lỗ hổng |

Ví dụ có **30 operations imported** nhưng **0 operations nhận được response hợp lệ theo contract**. Không thể báo “DAST coverage 30/30”. Cần tách:

1. **Imported operations**: tool đã hiểu định nghĩa.
2. **Attempted operations**: đã gửi request.
3. **Valid-baseline operations**: đi qua request/response hợp lệ.
4. **Security-tested operations**: có kiểm thử phù hợp và kết quả đáng tin.

Một operation chỉ được tính vào mục 4 khi có bằng chứng rõ nó đã được kiểm tra, không chỉ vì xuất hiện trong Sites Tree.

## 5. Kiểm tra nguồn OpenAPI trước khi nhập

Không dùng một OpenAPI URL bất kỳ làm đầu vào đáng tin cậy. Đặc tả có thể bao gồm **server URL ngoài scope, nhiều redirect, $ref bên ngoài, endpoint admin hoặc request bodies sinh side effect**.

### Preflight cho tài liệu

1. Xác định **owner API**, version spec, ngày xuất bản, commit/deploy tương ứng.
2. Kiểm tra **schema validation** và độ đầy đủ của paths/methods.
3. Rà **servers** ở mức root/path/operation; xác nhận tất cả môi trường được phép.
4. Rà **$ref**, xem có tham chiếu HTTP hoặc file bên ngoài không; chỉ resolve theo allowlist đã duyệt.
5. Rà **security/securitySchemes**, đặc biệt operations công khai, khác role hoặc cần session.
6. Phân loại **safe read / state-changing / administrative / destructive** theo implementation, không chỉ tên HTTP method.
7. Rà các **examples**: không được chứa token, credentials, PII, ID production hoặc dữ liệu khách hàng.
8. Xác định **base path, TLS, proxy, DNS và network egress** từ runner/container.
9. So với **route inventory thực tế** và đánh dấu các endpoints không có trong spec.
10. Ghi version/sha của file spec để tái hiện kết quả.

### Chọn spec từ file hay URL?

| Nguồn | Ưu điểm | Rủi ro cần giảm |
| --- | --- | --- |
| **Local file được pin trong artifact** | Version ổn định, dễ review/diff | Có thể cũ; đường $ref, server cần kiểm tra |
| **URL OpenAPI của staging** | Có thể đồng bộ deploy | DNS/TLS/auth/redirect, nội dung đổi giữa runs |
| **Generated spec từ build** | Liên kết tốt với source revision | Build chưa phản ánh runtime gateway/routing |
| **Spec của production** | Mô tả API đang phục vụ | Không được tự dùng production làm target scan |

Nếu cần sửa **servers.url** theo staging, ưu tiên một bản **derived spec đã được review**, hoặc dùng trường **Target URL override** của ZAP khi có. Không thay đổi lén nội dung spec làm mất provenance.

## 6. Nhập OpenAPI bằng ZAP Desktop

Theo tài liệu add-on **OpenAPI Support**, ZAP Desktop có mục **Import → Import an OpenAPI definition**. Tên menu có thể thay đổi theo giao diện/version; cần bảo đảm add-on đã được cài đặt.

### Các bước thao tác

1. Mở ZAP trong **môi trường lab/staging được phép**, sử dụng session dành riêng.
2. Kiểm tra **ZAP version và OpenAPI add-on**; xác minh mạng từ ZAP tới đúng staging.
3. Cấu hình **Context**, include/exclude regex theo host/base path và operation được phép.
4. Trong mục **Import**, chọn nhập OpenAPI **từ file** hoặc **URL** đã rà soát.
5. Điền **Target URL** để override đúng staging nếu server trong spec không phù hợp.
6. Chọn **Context** và **User** nếu phù hợp và đã cấu hình authentication.
7. Chọn **Max Messages** theo request budget; không dùng giá trị này như cơ chế duy nhất giới hạn tải.
8. Thực hiện import, xem **progress, warnings, request history và Sites Tree**.
9. Kiểm tra host/method/paths/path variables có thực sự đúng inventory không.
10. **Dừng lại để xác minh dữ liệu và authorization** trước khi chạy active scan.

### Cảnh báo quan trọng về import

Tài liệu OpenAPI Support nêu việc import tạo messages và có thể **theo redirects**. Trường **Max Messages** là **soft limit**; số messages thực tế có thể vượt giá trị do redirect. Nếu Context được chọn, những endpoints phù hợp context sẽ được thêm; endpoints nằm ngoài exclusions có thể không được nhập, và path parameters có thể tạo **data-driven nodes**.

Vì vậy **import không phải thao tác offline thuần túy**. Luôn bảo vệ bằng allowlist/egress/permissions và không chỉ dựa vào con số Max Messages.

Tham khảo: [ZAP OpenAPI Support — UI, Context và Max Messages](https://www.zaproxy.org/docs/desktop/addons/openapi-support/).

## 7. Nhập OpenAPI bằng Automation Framework

ZAP Automation Framework hỗ trợ job **openapi** với các tham số như **apiFile, apiUrl, context, user, targetUrl, maxMessages**. Đây là cơ chế thích hợp để tạo quy trình lặp lại trong CI/CD.

### 7.1. Khung job import

~~~yaml
# ĐÂY CHỈ LÀ FRAGMENT của phần jobs trong Automation Framework plan.
# Context "staging-catalog" và user "qa-user" phải được định nghĩa
# và kiểm thử riêng trong phần environment/context.
jobs:
  - type: openapi
    parameters:
      apiFile: "/zap/wrk/openapi-staging.yaml"
      context: "staging-catalog"
      user: "qa-user"
      targetUrl: "https://staging.example.test/api/v1"
      maxMessages: 30
~~~

Đoạn YAML này là **fragment minh họa cho job openapi theo tài liệu add-on**, **không phải một Automation Framework plan hoàn chỉnh**: còn cần env/context/users, file path, mạng, config/secret policy và kiểm tra phiên bản. Không được cho rằng **maxMessages: 30** là hard limit hoặc đảm bảo mọi request đều an toàn.

### 7.2. Thứ tự công việc trong automation

~~~mermaid
flowchart TD
    A["Environment + Context + Users"] --> B["OpenAPI import job"]
    B --> C["Check imported operation inventory"]
    C --> D["Baseline requests + authentication verification"]
    D --> E{"Coverage và safety đạt?"}
    E -->|Không| F["Stop, report incomplete, fix fixtures"]
    E -->|Có| G["Passive checks / approved active policy"]
    G --> H["Reports + gate + cleanup"]
~~~

Automation Framework **chạy jobs theo thứ tự được cấu hình**. Với authenticated scan, **cấu hình User/Context trong plan không có nghĩa login sẽ thành công**; cần một preflight hoặc job test/health/verification phù hợp. Một bản import có 0 warnings cũng chưa xác minh độ phủ API.

Tham khảo: [ZAP OpenAPI Automation Framework](https://www.zaproxy.org/docs/desktop/addons/openapi-support/automation/) và [ZAP Automation Framework](https://www.zaproxy.org/docs/desktop/addons/automation-framework/).

## 8. ZAP API Scan Docker: hiểu mặc định trước khi chạy

ZAP có **API Scan packaged script**: **zap-api-scan.py** có thể nhận định nghĩa OpenAPI từ URL hoặc file. Theo tài liệu chính thức, **chế độ mặc định sẽ import API definition rồi chạy Active Scan** trên những URL được phát hiện. Đây **không phải lệnh chỉ đọc spec** và cũng **không phải một health check vô hại**.

### 8.1. Lệnh chỉ dùng sau khi đã cấp quyền thử nghiệm

~~~bash
# Ví dụ cho Linux CI shell, chỉ áp dụng với lab/staging đã được duyệt.
# File openapi-staging.yaml được chuẩn bị trước trong thư mục dast-artifacts.
# -S: safe mode, bỏ qua Active Scan và thực hiện baseline-style scan.
docker run --rm \
  -v "$(pwd)/dast-artifacts:/zap/wrk:rw" \
  ghcr.io/zaproxy/zaproxy:stable \
  zap-api-scan.py \
    -t /zap/wrk/openapi-staging.yaml \
    -f openapi \
    -S \
    -r zap-api-report.html \
    -J zap-api-report.json
~~~

**Lưu ý:** lệnh này chỉ là **ví dụ đào tạo**, chưa được chạy trong bài. Với Windows/PowerShell hoặc runner container khác, cú pháp mount path có thể cần chỉnh. Version image **stable** là tag trôi; CI production nên **pin image digest đã review**. Mặc dù **-S bỏ qua Active Scan**, giai đoạn import/discovery và một số request xử lý vẫn có thể tương tác với target, vì vậy phải giới hạn host/method và fixtures trước khi chạy.

### 8.2. Ý nghĩa các tùy chọn chính

| Tùy chọn | Ý nghĩa |
| --- | --- |
| **-t** | URL hoặc file định nghĩa OpenAPI được nhập |
| **-f openapi** | Chọn định dạng API definition |
| **-S** | Safe mode của packaged script: bỏ qua active scan, thực hiện baseline-style scan |
| **-r** | Tên báo cáo HTML |
| **-J** | Tên báo cáo JSON |
| **-n** | Context file nếu dùng authenticated scan |
| **-U** | User đã định nghĩa trong context khi script/phiên bản hỗ trợ |
| **-T** | Giới hạn thời gian chờ ZAP khởi động và passive scan theo script |

Tài liệu API Scan mô tả các exit codes **0 = success, 1 = có FAIL, 2 = có WARN nhưng không FAIL, 3 = lỗi khác** trong bối cảnh script đó. **Không nhầm exit 2 với lỗi kết nối scanner**, cũng không nhầm exit 0 với “API bảo mật tuyệt đối”: phải đọc **alerts, scan completeness, operation coverage và phạm vi rule**. Các tùy chọn/exit codes phụ thuộc version script; đối chiếu tài liệu CLI đã pin.

Tham khảo: [ZAP API Scan — usage, safe mode và exit codes](https://www.zaproxy.org/docs/docker/api-scan/).

### 8.3. Tại sao không dùng mặc định Active Scan ngay?

Một spec thật có thể chứa:

- **POST /orders**, **POST /payments**, **POST /invitations** tạo side effect.
- **PUT/PATCH** thay đổi cấu hình hoặc quyền.
- **DELETE** xóa record.
- **GET** có side effect do API thiết kế sai, ví dụ đường kích hoạt báo cáo.
- Endpoint gọi dịch vụ bên ngoài, gửi email/SMS hoặc hàng đợi.

Active Scan có thể thay đổi input và gửi nhiều requests. Hãy chỉ cho phép sau khi có **scope cụ thể, giới hạn tốc độ/concurrency, phương án reset fixture, chủ dịch vụ phê duyệt, kill switch và bằng chứng an toàn**. Không bao giờ coi một cờ tên *safe* là giấy phép quét production.

## 9. Nhập qua ZAP CLI và phân biệt ba cách chạy

Ngoài Desktop/Automation Framework/API packaged script, OpenAPI add-on cũng có các **startup options** như **-openapifile**, **-openapiurl** và **-openapitargeturl** theo tài liệu. Mỗi đường chạy có mục đích khác nhau.

| Cách | Phù hợp khi | Điều cần hiểu |
| --- | --- | --- |
| **Desktop import** | Lần đầu khám phá, xem Sites/History và debug auth | Reviewer chủ động xác minh target và messages |
| **OpenAPI add-on CLI import** | Nạp spec vào phiên ZAP theo automation riêng | Import không mặc nhiên chờ tất cả kiểm thử bảo mật |
| **Automation Framework openapi job** | Quy trình có context/users, requestor, tests và reports | Cần cấu hình plan, thứ tự jobs, scope và status checks |
| **Docker zap-api-scan.py** | Cần packaged API scan với report/exit code | **Mặc định active**; dùng -S khi chưa được phép active |

Ví dụ minh họa tùy chọn import khi khởi động ZAP (không phải packaged API Scan):

~~~bash
# Cú pháp minh họa; chạy từ nơi đã cài ZAP.
# Chỉ nhập vào target đã xác thực quyền và đã kiểm soát egress.
./zap.sh -cmd \
  -openapifile /approved/fixtures/openapi-staging.yaml \
  -openapitargeturl https://staging.example.test/api/v1
~~~

Việc các tùy chọn import hoạt động như mong muốn và tạo được session/report có thể yêu cầu tham số chạy ZAP bổ sung. **Không coi minh họa này là pipeline đầy đủ**. Với CI có nhiều bước, Automation Framework thường giúp thể hiện jobs, context, tests và reports rõ hơn.

## 10. Từ schema thành request hợp lệ: xác định đủ mọi đầu vào

Một request hợp lệ thường phụ thuộc nhiều hơn **URL + method**:

\[
\text{Valid baseline} =
\text{Target đúng}
\land \text{Method/Path đúng}
\land \text{Parameters hợp lệ}
\land \text{Body hợp lệ}
\land \text{Principal hợp lệ}
\land \text{Fixture/state hợp lệ}
\]

Đây là **công thức logic để ghi nhớ**, không phải điều kiện đủ cho **security correctness**. Ví dụ API có thể trả 200 nhưng dữ liệu thuộc tenant khác, điều này là vấn đề authorization dù request đúng schema.

### Các loại tham số

| Loại | Ví dụ | Sai lầm phổ biến | Cách chuẩn bị |
| --- | --- | --- | --- |
| **Path** | /items/{itemId} | Gửi nguyên "{itemId}" hoặc ID không tồn tại | Tạo record tổng hợp, dùng ID thực được trả |
| **Query** | ?limit=5 | Sai kiểu/range, encoding sai | Lấy từ schema + test boundary |
| **Header** | Authorization, X-Request-Id | Header thiếu hoặc dán token thật vào spec | Inject credential từ secret store, log redacted |
| **Cookie** | session cookie | Session hết hạn hoặc domain/path sai | ZAP Context/Session Management được kiểm thử |
| **Request body** | JSON itemId/quantity | Thiếu required, kiểu không đúng, sai content type | Dùng fixture JSON theo schema |
| **Multipart** | file, form fields | Body giả không đúng encoding/part name | Fixture file tổng hợp và parser hỗ trợ |

### Không nhầm schema-valid với business-valid

OpenAPI có thể nói **itemId là string**, nhưng backend có thể yêu cầu item thực sự tồn tại và đang được phép bán. Schema có thể nói **quantity ≥ 1**, nhưng quote của một item cụ thể còn đòi quota, role, stock state hoặc tenant. Do vậy cần **fixtures đã được seed** và xác minh response thực, không chỉ chạy JSON schema validation.

## 11. Path parameter: tạo tài nguyên trước, sau đó mới truy cập

Với path **/items/{itemId}**, ZAP có thể hiểu đây là đường dẫn **data driven**, đặc biệt khi import vào một Context được chọn. Nhưng nếu ZAP dùng giá trị mặc định, việc tạo URL **không chứng minh item hợp lệ**.

### Hợp đồng fixture

~~~yaml
fixture_record:
  environment: "isolated-staging"
  dataset_version: "synthetic-catalog-v3"
  item:
    key: "catalog-item-main"
    id: "item-0001"
    label: "Synthetic item"
    active: true
  expected:
    method: "GET"
    path: "/api/v1/items/item-0001"
    status: 200
    response_fields: ["id", "label"]
    side_effect: "none"
~~~

Đây là **mô hình fixture nội bộ**, không phải cấu hình native ZAP. Nó cần đi kèm **quy trình seed/reset và bằng chứng ID hiện có trong database staging**.

### Luồng chuẩn bị

1. Seed item test trong môi trường được duyệt, hoặc lấy ID từ API đọc chỉ dành cho fixture.
2. Đảm bảo ID thuộc **tenant/principal** dự kiến.
3. Kiểm tra GET /items/item-0001 bằng request ít tác động.
4. Xác nhận **200 + đúng id + đúng schema**, không chỉ 200 từ trang đăng nhập HTML.
5. Ghi lại ID trong **fixture manifest** của run, không hard-code ID production.
6. Nếu cần thay URL trong ZAP, dùng **data-driven nodes/Form Handler/requestor hoặc một HTTP test harness** phù hợp với phiên bản.

### Sai lầm thường gặp

~~~http
GET /api/v1/items/{itemId} HTTP/1.1
Host: staging.example.test
~~~

Đây không phải request hợp lệ nếu API yêu cầu ID cụ thể. Một response **404** có thể chỉ nghĩa là placeholder không được thay; một công cụ scan lặp lại 404 không giúp đánh giá business logic phía sau.

## 12. Query parameter và giá trị biên

OpenAPI cho **limit** là số nguyên từ 1 đến 50. Có thể tạo ba nhóm dữ liệu:

| Nhóm | Ví dụ | Mục tiêu |
| --- | --- | --- |
| **Valid baseline** | limit=5 | Xác nhận API chạy đường thành công |
| **Valid boundaries** | limit=1, limit=50 | Kiểm tra đúng behavior ở ranh giới |
| **Invalid negatives** | limit=0, limit=51, limit=abc | Kiểm tra validation, expected 400 hoặc response contract tương ứng |

Lưu ý: đây là **request correctness testing**, không tự động là thử SQLi, SSRF hoặc các lỗ hổng khác. Với DAST active, giá trị có thể bị biến đổi để thử cơ chế bảo mật, nhưng chỉ khi đã kiểm soát **scope, side effects và test budget**.

### Encoding

Chuỗi query có khoảng trắng, dấu **&**, dấu **?** hoặc Unicode cần URL encoding phù hợp. Nếu một request sai do encoding, người kiểm thử phải sửa **request assembly** thay vì kết luận ứng dụng đã chống injection.

Ví dụ URL có query:

~~~http
GET /api/v1/items?limit=5 HTTP/1.1
Host: staging.example.test
Accept: application/json
~~~

Khi giá trị query phức tạp, sử dụng HTTP client có **parameter encoding** đúng, tránh nối thủ công nhiều đoạn chưa escape.

## 13. JSON body: đúng kiểu, đầy đủ required và đúng content type

Với **POST /quotes**, body hợp lệ mẫu:

~~~json
{
  "itemId": "item-0001",
  "quantity": 2
}
~~~

Cần gửi:

~~~http
POST /api/v1/quotes HTTP/1.1
Host: staging.example.test
Authorization: Bearer <TEST_TOKEN>
Content-Type: application/json
Accept: application/json

{"itemId":"item-0001","quantity":2}
~~~

### Các trường hợp sai thường gặp

| Request | Vấn đề | Kỳ vọng trong một test validation |
| --- | --- | --- |
| {"itemId":"item-0001"} | Thiếu quantity | 400 hoặc lỗi schema tương ứng |
| {"itemId":"item-0001","quantity":"2"} | quantity là string | Có thể bị từ chối; phụ thuộc coercion policy |
| {"itemId":"item-0001","quantity":0} | Dưới minimum | Phải theo hợp đồng validation |
| {"itemId":"missing","quantity":2} | Schema đúng nhưng ID không tồn tại | 404/422/400 theo API contract |
| Body hợp lệ, Content-Type: text/plain | Sai content negotiation | Có thể 415 hoặc lỗi contract |
| Body hợp lệ, token không hợp lệ | Authentication thất bại | 401/403 tùy thiết kế |

**Không tự suy status code duy nhất** cho mọi framework. OpenAPI responses chỉ là contract đã công bố; cần đối chiếu runtime implementation. Nếu API **coerce string sang integer** có chủ đích, bộ kiểm thử phải mô tả behavior đó và cân nhắc security implications; không tự giả định mọi app sẽ trả 400.

### Request body với multipart hoặc XML

Nếu API dùng file upload hoặc XML, cần fixture và parser tương ứng. Không chuyển một file upload sang **application/json** chỉ để ZAP dễ nhập. Tài liệu OpenAPI add-on của ZAP có nêu giới hạn về **tạo nội dung XML** ở một số chức năng; hãy kiểm tra capabilities của version/add-on và bù bằng test harness/requests đã được ghi nhận nếu cần.

## 14. $ref, schema composition và dữ liệu ví dụ

Một spec thật thường tham chiếu nhiều schema qua **$ref**, có thể dùng **allOf/oneOf/anyOf**, enum, nested objects và arrays. Nếu dữ liệu sinh từ schema thiếu một nhánh, API có thể reject request.

### Ví dụ nested JSON

~~~yaml
components:
  schemas:
    QuoteRequest:
      type: object
      required: [itemId, quantity, delivery]
      properties:
        itemId:
          type: string
        quantity:
          type: integer
          minimum: 1
        delivery:
          $ref: "#/components/schemas/Delivery"

    Delivery:
      type: object
      required: [method]
      properties:
        method:
          type: string
          enum: [pickup, courier]
        note:
          type: string
          maxLength: 100
~~~

Request hợp lệ theo **schema này**:

~~~json
{
  "itemId": "item-0001",
  "quantity": 2,
  "delivery": {
    "method": "pickup",
    "note": "Synthetic QA fixture"
  }
}
~~~

**Nhắc lại:** đây là biến thể minh họa, không phải dữ liệu dùng trực tiếp cho bản OpenAPI ở mục 3 nếu chưa cập nhật schema tương ứng. Với **oneOf**, việc tạo một object chứa tất cả nhánh có thể không hợp lệ; phải chọn đúng nhánh và discriminator/required fields. Với **$ref ngoài**, cần kiểm soát nguồn tải để không fetch dữ liệu ngoài scope hoặc secrets.

### Đừng tin mọi example trong spec

Examples có thể chứa:

- ID đã hết hiệu lực.
- Token mẫu không còn hợp lệ.
- Email/tên thật từng bị copy từ production.
- URL external storage hoặc webhook.
- Payload phá dữ liệu nếu gửi lại.

Nên có bước **lint/scrub examples**, thay bằng dữ liệu tổng hợp và ghi **fixture owner/version**. Example giúp bắt đầu test, không tự tạo hoặc cấp quyền cho backend resource.

## 15. Form Handler và các giá trị ZAP tự sinh

Theo tài liệu **OpenAPI Support**, ZAP có thể dùng **giá trị mặc định** khi import definition; **Form Handler add-on** cho phép cấu hình giá trị do người kiểm thử cung cấp, gồm cả giá trị dạng object/JSON ở trường hợp phù hợp.

Tuy nhiên:

- Form Handler giúp điền tham số **không thay thế authentication**.
- Một giá trị đã chỉ định có thể không phù hợp **tất cả users/tenants/operations**.
- Dữ liệu dạng cấu trúc phải được kiểm tra với **content type, schema và backend contract**.
- Cần xác minh request thực trong **History**, không chỉ tin ZAP đã dùng đúng giá trị.
- Những operation cần **tạo ID ở bước trước** thường đòi **test sequence hoặc test harness**, không đơn thuần một giá trị tĩnh.

### Chọn đúng cơ chế cấp dữ liệu

| Tình huống | Cách chuẩn bị gợi ý |
| --- | --- |
| Query value cố định, ít tác động | Form Handler hoặc request template đã review |
| Path ID phải tồn tại trong staging | Seed fixture và map ID theo run |
| JSON body nhiều tầng | OpenAPI example đã scrub hoặc requestor/test harness |
| POST tạo resource rồi GET resource đó | Integration test sequence, lấy ID động và cleanup |
| Role/token khác nhau | Context/User/Session Management và từng test principal |
| Authorization theo tenant/object | Fixture ownership matrix, assertion expected/observed |

**Một scanner tự sinh body đúng schema vẫn có thể sai nghiệp vụ.** Độ phủ phải đo bằng **response và kiểm tra trạng thái**, không chỉ bằng khả năng tạo request.

## 16. Authentication: securitySchemes không làm ZAP tự đăng nhập

OpenAPI có thể khai báo:

~~~yaml
components:
  securitySchemes:
    TestBearer:
      type: http
      scheme: bearer
      bearerFormat: JWT

paths:
  /quotes:
    post:
      security:
        - TestBearer: []
~~~

Điều này **chỉ mô tả cơ chế yêu cầu bearer token**; nó không đưa cho ZAP một token còn hiệu lực, không chỉ định cách refresh, không nói token có role/scope gì.

### Các khái niệm cần phân biệt

| Khái niệm | Ví dụ | Cần xác minh |
| --- | --- | --- |
| **Authentication** | Token xác định principal USER thử nghiệm | Token hợp lệ, chưa hết hạn, đúng môi trường |
| **Authorization** | USER được tạo quote nhưng không quản trị item | Permission, tenant/resource scope đúng |
| **Session management** | Token refresh/cookie rotation | ZAP không dùng session đã hết hạn |
| **Authentication verification** | GET /api/v1/me trả principal mong đợi | Scanner thực sự đang authenticated |
| **Test identity isolation** | USER và ADMIN có credentials khác | Không dùng nhầm tài khoản đặc quyền |

Nếu mọi request vào API private đều bị **401**, DAST **chưa kiểm thử authenticated surface**. Nếu dùng ADMIN token cho tất cả routes, scanner có thể bỏ qua lỗi phân quyền của USER và cũng làm tăng tác động của request sai.

### Cách triển khai trong ZAP

ZAP hỗ trợ **Contexts, Authentication Method, Session Management và Users**. Tùy ứng dụng có thể dùng form/JSON/script/browser authentication hoặc cơ chế header phù hợp. Cấu hình xong phải kiểm tra **authentication verification response**, không chỉ thấy chức năng import phát hiện được đường dẫn.

Với các workflow ZAP, tài liệu chính thức khuyến nghị xác minh authentication bằng **Desktop** trước khi tự động hóa, kiểm tra requests từ user được chọn và authentication statistics nếu phù hợp.

Tham khảo: [ZAP Automation Framework Authentication](https://www.zaproxy.org/docs/desktop/addons/automation-framework/authentication/) và [ZAP Users](https://www.zaproxy.org/docs/desktop/start/features/users/).

## 17. Bearer token, API key và cookie: chọn cách cấp credential có kiểm soát

API có thể dùng **Authorization: Bearer**, **X-Api-Key**, cookie session, OAuth2 hoặc một cơ chế tùy chỉnh. Kỹ thuật cấp credentials phải phù hợp với **ứng dụng, ZAP version và phạm vi**.

### 17.1. Bearer token cho test user

Request thử:

~~~http
GET /api/v1/me HTTP/1.1
Host: staging.example.test
Authorization: Bearer <USER_TEST_TOKEN>
Accept: application/json
~~~

**/api/v1/me là endpoint kiểm tra principal giả định**, không có sẵn trong OpenAPI mẫu ở mục 3. Nếu ứng dụng không cung cấp endpoint tương đương, dùng một operation an toàn với **identity evidence** đã được chủ hệ thống duyệt. Không thêm endpoint vào production chỉ để scanner chạy thuận tiện.

Điều cần xác minh:

- Token do **staging identity provider** cấp, không phải production token.
- Audience, issuer, scope, expiry và tenant phù hợp.
- Trả đúng principal/role được mong đợi.
- Khi hết hạn, quy trình không silently chuyển sang anonymous.
- ZAP History chỉ lưu bằng chứng được che token, hoặc bản thô trong kho hạn chế truy cập.

### 17.2. Header authentication của ZAP

Tùy phiên bản, ZAP hỗ trợ các biến môi trường dành cho **Authentication Header**, ví dụ **ZAP_AUTH_HEADER_VALUE**, **ZAP_AUTH_HEADER** và **ZAP_AUTH_HEADER_SITE**. Tài liệu Automation Framework nhấn mạnh biến header kiểu này phải được cấu hình ở **system environment** của process chạy ZAP, không phải tự động hiểu khi đặt trong **env section** của plan.

Nếu dùng cơ chế này:

1. Cấp giá trị từ **CI secret store** theo job, không viết token vào OpenAPI, script, manifest hoặc log.
2. Định phạm vi **host/site** chặt để không tự thêm header vào đích ngoài scope.
3. Không chia sẻ token ADMIN với job chạy trên PR chưa tin cậy.
4. Kiểm tra token thực sự được gắn đúng requests bằng **bằng chứng đã redacted**.
5. Xác minh principal/role và session expiry; header có mặt không đồng nghĩa auth đã thành công.

Đối với nhiều roles hoặc token cần refresh, **Context/Users/Authentication Method** hoặc một test harness riêng có thể phù hợp hơn header chung áp lên mọi request.

### 17.3. API key và cookie

| Cơ chế | Điều cần chuẩn bị | Lỗi điển hình |
| --- | --- | --- |
| Bearer | Token test đúng issuer/audience/role | 401 vì token hết hạn |
| X-Api-Key | Key riêng của staging, đúng header name | 403 do key thiếu scope |
| Cookie session | Login, session management, CSRF khi cần | Cookie sai domain/path, 302 về login |
| OAuth2 | Client/user flow, token/refresh, scopes | ZAP có token nhưng thiếu quyền API |
| Custom HMAC | Signing key test, timestamp/nonce | Request bị từ chối vì signature sai |

**Không vô hiệu hóa auth, CSRF, HMAC hoặc TLS validation trên ứng dụng để “cho ZAP qua được”.** Điều đó làm môi trường kiểm thử mất tính đại diện và có thể mở rủi ro mới. Hãy cấu hình test identity và request signing đúng.

## 18. Xác minh đăng nhập bằng expected–observed, không chỉ HTTP 200

Một API có thể trả:

~~~http
HTTP/1.1 200 OK
Content-Type: text/html

<html><title>Login</title>...</html>
~~~

Nếu scanner kỳ vọng **application/json** cho endpoint private nhưng lại nhận **trang đăng nhập**, thì **200 không có nghĩa authorized request đã thành công**. Tương tự, 302 đến login, 401 và 403 trong các luồng dự kiến thành công là tín hiệu cần triage.

### Preflight cho từng principal

| Tài khoản | Operation chứng minh identity | Expected result | Bằng chứng |
| --- | --- | --- | --- |
| Anonymous | GET public /items | 200 + JSON items | Public route đúng |
| USER-A | GET identity endpoint được phê duyệt | 200 + principal USER-A | User test đã authenticated |
| USER-B | GET identity endpoint | 200 + principal USER-B | Khác principal USER-A |
| ADMIN-QA | GET identity endpoint | 200 + role/scope đã phê duyệt | Không dùng nhầm USER token |
| Token hết hạn | GET private identity | 401 hoặc contract lỗi auth | Scanner biết phiên không hợp lệ |

Với mỗi user, cần ghi **trạng thái xác thực, response type, principal, token expiry và role/scope kỳ vọng**. Nếu không có endpoint identity, reviewer có thể dùng hoạt động khác nhưng phải có cách phân biệt principal đáng tin cậy.

### Kiểm thử reauthentication

Nếu ZAP chạy lâu hơn thời hạn token:

1. Dùng test credentials hỗ trợ refresh hoặc cấu hình authentication method đúng.
2. Thiết lập **logged-in/logged-out indicators** hoặc verification strategy được hỗ trợ.
3. Chạy một phần nhỏ requests, đợi/giả lập token expiry trong lab.
4. Xác minh ZAP tái xác thực đúng user, không chuyển sang session khác.
5. Ghi lỗi **INCOMPLETE_AUTH** nếu private operations không được xử lý.

**Không cố chữa 401 bằng cách dùng tài khoản có quyền cao hơn không cần thiết**. Một scan USER phải thật sự chạy dưới USER.

## 19. Chuẩn bị bộ dữ liệu tổng hợp và vòng đời fixture

**Schema-valid request** có thể vẫn thất bại nếu tài nguyên không có. Cần một bộ fixture được tạo, dùng và dọn đúng cách.

### 19.1. Bộ fixture được phê duyệt

~~~yaml
# Thiết kế fixture manifest nội bộ, không phải cấu hình ZAP native.
fixtures:
  dataset_version: "api-dast-synthetic-v4"
  environment: "isolated-staging"
  owner: "catalog-qa"
  tenant_a:
    id: "tenant-qa-a"
    user: "qa-user-a"
    item_id: "item-0001"
    quote_input:
      itemId: "item-0001"
      quantity: 2
  tenant_b:
    id: "tenant-qa-b"
    user: "qa-user-b"
    item_id: "item-0002"
  admin:
    user: "qa-admin"
    scope: "approved-admin-test-only"
  cleanup:
    reset_required: true
    owner: "staging-service-owner"
  secrets:
    storage: "CI secret manager"
    record_in_report: false
~~~

ID trong manifest là **dữ liệu minh họa tổng hợp**, không phải tài khoản hoặc khóa thật. Khi triển khai cần bảo đảm các fixture **được tạo thật**, quyền của mỗi tài khoản đúng và trạng thái không bị thay đổi giữa các job chạy song song.

### 19.2. Vòng đời fixture

~~~mermaid
flowchart TD
    A["Tạo namespace/dataset riêng cho run"] --> B["Seed records và test principals"]
    B --> C["Xác minh owner/tenant/scope và state"]
    C --> D["Gửi valid baseline requests"]
    D --> E["DAST/negative tests được duyệt"]
    E --> F["So side effects với expected state"]
    F --> G["Cleanup hoặc reset dataset"]
    G --> H["Lưu report đã redact + provenance"]
~~~

### 19.3. Khi nào không dùng fixture cố định?

- Resource ID do server tạo và thay đổi theo mỗi run.
- Một thao tác dùng **idempotency key** hoặc token một lần.
- Hệ thống có quy tắc trạng thái, ví dụ quote chỉ được tạo sau khi item available.
- Dữ liệu không được dùng lại giữa USER-A và USER-B vì sẽ che lỗi quyền.
- Một request gửi email hoặc webhook tới destination khác.

Trong các trường hợp đó, nên có **setup/test/teardown sequence** bằng API integration tests hoặc một test harness được owner phê duyệt. ZAP có thể proxy/quan sát traffic của sequence để bổ sung coverage, thay vì cố ép một ID hard-code cho tất cả requests.

## 20. Ma trận operation × role × dữ liệu thử nghiệm

Một OpenAPI spec có thể chứa nhiều operations với cùng path nhưng method khác nhau. Độ phủ chỉ có ý nghĩa khi biết **principal, fixture và expected result**.

### Ví dụ ma trận cho API giả định

| Operation | Principal | Fixture | Expected baseline | Phạm vi |
| --- | --- | --- | --- | --- |
| GET /items | Anonymous | limit=5 | 200, JSON list | Cho phép import và passive |
| GET /items/{itemId} | Anonymous | item-0001 tồn tại | 200, đúng item ID | Cho phép import và passive |
| GET /items/{itemId} | Anonymous | item-missing | 404 theo contract | Negative validation |
| POST /quotes | USER-A | item-0001, qty=2 | 200 JSON quote | Chỉ sau xác minh không side effect |
| POST /quotes | Anonymous | body hợp lệ | 401 theo contract | Negative auth |
| POST /quotes | USER-B | item không thuộc scope B, nếu nghiệp vụ yêu cầu | 403/404 theo policy | Authorization test riêng |
| DELETE /items/{itemId} | ADMIN-QA | Item đã seed | Không chạy mặc định | Cần phê duyệt/reset riêng |

**Hàng DELETE là một operation giả định bổ sung để minh họa chính sách; không có trong OpenAPI ví dụ ở mục 3.** Tương tự, ví dụ USER-B không được dùng item của tenant khác **chỉ đúng khi business policy thực sự có yêu cầu ownership**. Không lấy 403 làm expected tự động cho mọi API catalog công khai.

### Nhóm các requests

1. **Valid positive baseline:** giúp bảo đảm request chạm logic nghiệp vụ.
2. **Invalid input:** giúp kiểm chứng validation, không lẫn vào độ phủ valid-baseline.
3. **Unauthenticated negative:** xác minh từ chối khi không có token.
4. **Unauthorized negative:** principal có auth nhưng thiếu permission/object scope.
5. **State-changing approved:** chỉ thực hiện khi có fixture, giới hạn và cleanup.

**Đừng gộp những nhóm này thành một chỉ số “số requests trả 200”.** Một negative auth test **đúng** có thể là 401/403, trong khi một positive baseline **thất bại** cũng có thể trả 401/403.

## 21. Phân quyền theo object: OpenAPI không tự biết ownership

Ví dụ một API riêng:

~~~http
GET /api/v1/orders/order-qa-a HTTP/1.1
Host: staging.example.test
Authorization: Bearer <USER_A_TOKEN>
~~~

Giả sử **order-qa-a** thuộc USER-A. Để kiểm tra BOLA/IDOR theo quyền được phê duyệt, cần đối chiếu cùng object với USER-B:

~~~http
GET /api/v1/orders/order-qa-a HTTP/1.1
Host: staging.example.test
Authorization: Bearer <USER_B_TOKEN>
~~~

Nếu policy ghi USER-B không được xem đơn của USER-A, expected là **không nhận được dữ liệu của USER-A**, có thể bằng 403/404 hoặc quy ước từ chối phù hợp. Reviewer cũng cần xem **body, response size, logs và side effects** để loại nguy cơ lộ dữ liệu dù status bị từ chối.

**Đây là tình huống minh họa cho một API khác**, không có trong OpenAPI catalog ở mục 3; phải có hợp đồng phân quyền và fixture ownership tương ứng trước khi chạy.

### Vì sao ZAP import chưa giải quyết authorization?

Một spec có thể chỉ nói:

~~~yaml
paths:
  /orders/{orderId}:
    get:
      security:
        - TestBearer: []
~~~

Nó không định nghĩa **orderId nào thuộc USER-A**, **USER-B có được xem không**, hoặc việc truy cập có ghi audit vào hệ thống nào. DAST cần **role/tenant matrix và expected business assertions**, không chỉ path parameter đúng kiểu.

## 22. Phân biệt operation an toàn với operation gây side effect

Không thể dựa vào HTTP method duy nhất để quyết định an toàn:

| Loại thao tác | Rủi ro khi ZAP gửi nhiều requests | Quy định |
| --- | --- | --- |
| GET đọc public catalog | Tải/rate limit/cache, vẫn có khả năng bug side effect | Cho phép theo ngân sách |
| GET tải file lớn/export | Tốn CPU/băng thông, có thể chứa dữ liệu nhạy cảm | Xác nhận scope/quota |
| POST tính toán thuần túy | Có thể tốn tài nguyên hoặc ghi audit | Chỉ thử sau khi xác minh implementation |
| POST tạo đơn/gửi email | Tạo record, email/SMS, queue jobs | Mặc định loại khỏi active scan |
| PUT/PATCH cấu hình | Thay đổi state hoặc quyền | Test fixtures/rollback và owner phê duyệt |
| DELETE tài nguyên | Xóa dữ liệu | Không quét mặc định |
| POST thanh toán/hoàn tiền | Side effect tài chính, giao dịch ngoài | Loại khỏi automated DAST trừ lab chuyên biệt |

### Khi bắt buộc thử state-changing operation

- Phải có **môi trường tách biệt**, mock downstream services khi phù hợp.
- Có **synthetic records** và quyền thực hiện theo scope.
- Tạo **idempotency keys** nếu API hỗ trợ và hiểu semantics của key.
- Giới hạn **RPS, concurrency, số requests, thời gian chạy**.
- Thiết kế **rollback/cleanup** và cơ chế xác nhận side effects.
- Dừng khi target 5xx/latency tăng bất thường hoặc phát hiện request ngoài allowlist.
- Không retry tự động một POST đã gửi nhưng mất response nếu chưa xác minh nó đã thực hiện hay chưa.

**Không gửi active payloads tới hệ thống thật, dịch vụ ngoài hoặc dữ liệu người dùng khi chưa được phép.** Có thể thực hành nhập OpenAPI và kiểm tra tính đúng của request hoàn toàn bằng staging/mocks.

## 23. Response hợp lệ cần kiểm tra nhiều hơn status code

Một baseline tốt phải đối chiếu cả:

- **HTTP status** theo kịch bản.
- **Content-Type**, JSON schema và required fields.
- **Principal/tenant/object identity** khi dữ liệu có quyền truy cập.
- **Business content**: ID, quantity, total, status của fixture.
- **Redirect chain**: không tự chuyển tới login hoặc host ngoài scope.
- **Side effects**: không phát sinh record/job/email ngoài expected.
- **Deployment identity**: header/version/build digest hoặc evidence do owner cung cấp.
- **Errors/latency**: request không làm ứng dụng mất ổn định.

### Những response dễ bị hiểu sai

~~~text
Request: POST /api/v1/quotes, expected 200 application/json

Case A: HTTP 200 + HTML login page
  -> INCOMPLETE_AUTH, không tính valid baseline

Case B: HTTP 200 + JSON của item khác principal
  -> Có thể là authorization/data-integrity issue

Case C: HTTP 400 + schema error vì quantity là string
  -> INVALID_INPUT cho valid-baseline, không phải vulnerability

Case D: HTTP 401 + token hết hạn
  -> SESSION/AUTH_FAILURE, cần cấu hình lại

Case E: HTTP 200 + đúng quote, không side effect ngoài policy
  -> Valid baseline trong scope, chưa phải chứng nhận security
~~~

**Một response đúng contract không có nghĩa hệ thống không có lỗ hổng.** Nó chỉ cho thấy request ban đầu hợp lệ; các kiểm tra bảo mật tiếp theo vẫn cần thiết.

## 24. Đo độ phủ thực tế sau khi import

Đề xuất phân biệt ít nhất bốn cấp:

| Cấp | Metric | Ý nghĩa |
| --- | --- | --- |
| **Spec inventory** | Số operations bắt buộc theo OpenAPI đã review | Mẫu số kỳ vọng |
| **Imported** | Operations được ZAP ghi nhận từ spec | Parser/discovery coverage |
| **Attempted** | Operations có request thực sự được gửi | Request execution coverage |
| **Valid baseline** | Operations có request đúng schema/principal/business state | Reachable functional coverage |
| **Security tested** | Operations có kiểm thử bảo mật phù hợp, có result/evidence | Security test coverage |

### Ví dụ tính coverage

Giả sử có **8 operations bắt buộc** trong scope đã duyệt:

~~~text
Required API operations    : 8
Imported into ZAP          : 8
Requests attempted         : 8
Valid baseline achieved    : 6
Security tests completed   : 4
Remaining issues:
  - 1 operation returns 401 with expected USER credential
  - 1 operation returns 404 because fixture ID missing
  - 2 valid operations not covered by approved security tests yet
~~~

\[
\text{Valid baseline coverage} = \frac{6}{8} = 75\%
\]

\[
\text{Security-tested coverage} = \frac{4}{8} = 50\%
\]

Cả hai là **chỉ số nội bộ theo ma trận đã định nghĩa**, không phải metric native của ZAP. Dù imported **8/8**, thực tế chưa đủ để gọi **full DAST coverage**. Nếu operations cần nhiều role, một đơn vị có thể là **operation × principal × fixture** thay vì chỉ operation.

### Xử lý endpoint ngoài OpenAPI

ZAP có thể nhận traffic từ browser, proxy API regression tests hoặc quá trình khám phá khác, trong khi spec thiếu route mới. Hãy lập danh sách:

- **Documented and tested**.
- **Documented but not tested**.
- **Observed but undocumented**.
- **Out of scope by reviewed policy**.

Không tự thêm mọi observed endpoint vào active scan; phải kiểm tra scope và owner. Một **documented operation bị loại khỏi test** cũng phải có lý do, không biến nó thành 0 findings.

## 25. Chẩn đoán lỗi khi import và gọi API

Các lỗi từ **OpenAPI parser**, **network**, **authentication**, **request assembly**, **business state** và **scan policy** phải được tách riêng. Retry một lỗi schema không thể làm body hợp lệ; tăng RPS để vượt HTTP 429 có thể gây quá tải.

| Dấu hiệu | Nguyên nhân có thể | Bước xác minh đầu tiên | Trạng thái gợi ý |
| --- | --- | --- | --- |
| Không import được OpenAPI | File YAML/JSON lỗi, spec version/feature không hỗ trợ | Validate spec, xem add-on/import warnings | FAILED_IMPORT |
| Import thiếu một số paths | Context excludes, unresolved $ref, operation không hợp lệ | Diff spec inventory với ZAP Sites/History | INCOMPLETE_IMPORT |
| URL bị nối trùng /api/v1 | servers + target override/base path sai | So URL cuối trong History | WRONG_TARGET_PATH |
| Request tới hostname ngoài staging | servers/redirect/$ref sai, override không hiệu lực | Dừng và kiểm tra egress/proxy | STOPPED_FOR_SCOPE |
| DNS/TLS/connection refused | Runner không tới host, certificate/proxy sai | Health/DNS/TLS preflight | UNREACHABLE |
| HTTP 400 | Body/schema/query sai hoặc validation mong đợi | So request thực với OpenAPI/contract | INVALID_BASELINE hoặc expected negative |
| HTTP 401 | Thiếu/hết hạn token, sai audience/issuer | Identity preflight, auth logs đã redact | INCOMPLETE_AUTH |
| HTTP 403 | Thiếu scope/role/CSRF hoặc expected authorization denial | So principal và operation matrix | AUTHZ_CHECK hoặc INCOMPLETE_AUTHZ_SCOPE |
| HTTP 404 | Sai base path, ID không tồn tại, resource bị ẩn theo quyền | Đối chiếu route, ID seed, role | MISSING_FIXTURE/WRONG_PATH hoặc expected negative |
| HTTP 405 | Nhầm method | So paths + operation method | INVALID_REQUEST |
| HTTP 415 | Content-Type không đúng | Đối chiếu requestBody.content | INVALID_CONTENT_TYPE |
| HTTP 429 | Bị rate limit | Dừng/giảm tải, hỏi owner | STOP_FOR_RATE_LIMIT |
| HTTP 5xx | App/staging lỗi, đôi khi do request bất thường | Correlation ID, staging logs, load/health | TARGET_ERROR, cần triage |
| Response HTML login thay JSON | Redirect/auth session thất bại | Kiểm tra final URL, content type, principal | INCOMPLETE_AUTH |
| ZAP báo 0 alerts, History chỉ có 401 | Không kiểm tra authenticated routes | Đếm valid baseline, kiểm tra user | INCOMPLETE_COVERAGE |

**HTTP status không tự mang một verdict cố định.** Với negative test không có token, 401 có thể là **PASS của authorization expectation**; với positive baseline dùng token hợp lệ, cùng 401 lại là **failure**. Cần giữ expected–observed cho từng request.

### Khi nhận HTTP 5xx

Một lỗi server không tự chứng minh SQL injection, RCE hay tình trạng bảo mật cụ thể. Có thể do staging chưa ready, fixture không hợp lệ, dependent service down, bug input handling hoặc tải từ scanner. Giảm/dừng tải theo ngưỡng, lấy **request ID**, đối chiếu logs đã redacted và xác minh root cause trước khi gắn severity.

### Khi nhận HTTP 429

Không điều chỉnh scanner để **vượt qua rate limit**. Dừng/giảm concurrency, theo Retry-After nếu phù hợp policy, đánh giá request budget với service owner. Nếu không đủ ngân sách để đạt scope, ghi **PARTIAL_RESULTS** hoặc **INCOMPLETE_COVERAGE**, không ghi DAST clean.

## 26. Runbook chuẩn: từ OpenAPI tới bằng chứng scan hợp lệ

### P0 — Phê duyệt phạm vi

- Có văn bản hoặc ticket **owner chấp thuận** host, environment, base path, HTTP methods, roles và thời gian.
- Có **target allowlist, network egress**, giới hạn tốc độ, timeout, concurrency và điểm dừng.
- Có danh sách **excluded/destructive operations**, đặc biệt payment/delete/email/webhook.
- Có staging/mocks/dataset tổng hợp tách production và cách cleanup.

### P1 — Validate spec

- Xác minh **OpenAPI version**, JSON/YAML syntax và $ref.
- So **servers/base path** với deployment đã cấp phép.
- So spec operations với route inventory của dịch vụ.
- Rà **securitySchemes**, examples, headers và mọi $ref bên ngoài.
- Pin spec hash/version tương ứng với release candidate.

### P2 — Import trong ZAP

- Chọn Desktop, API add-on, Automation Framework hoặc packaged scan đúng mục tiêu.
- Thiết lập Context/Users/Target URL override và giới hạn scope trước import.
- **Không mặc định Active Scan**, với packaged script cân nhắc **-S** trong giai đoạn import/baseline.
- Đọc import warnings, Sites Tree và History; so URLs/methods được tạo.
- Dừng nếu có redirect/target ngoài allowlist hoặc unexpected state change.

### P3 — Chuẩn bị dữ liệu và authentication

- Seed **synthetic fixtures** với IDs thật trong staging.
- Thiết lập TEST USER/ADMIN riêng; tuyệt đối không sử dụng secrets production.
- Xác minh auth qua identity/permission probe đáng tin cậy.
- Điền path/query/header/body đúng schema và business state.
- Nếu có nhiều tenants/roles, lập ma trận ownership rõ.

### P4 — Valid baseline

- Gửi **một tập nhỏ** requests đã phê duyệt và quan sát.
- So HTTP status, Content-Type, JSON/body và resource ID/tenant.
- So state trước/sau đối với operation có tác động.
- Đếm **valid-baseline coverage**, ghi rõ failures/untested.
- Chỉ tiếp tục nếu target, auth, safety và data quality đạt.

### P5 — Kiểm thử bảo mật được phê duyệt

- Passive checks có thể phân tích messages đã thu thập.
- Active checks chỉ bật trên **operations an toàn và được phép**, với scope/limits riêng.
- Kết hợp negative auth/authz tests có expected outcome.
- Thu bằng chứng nhưng **redact Authorization/Cookie/PII** trước chia sẻ.
- Ngừng khi vượt tải, token nhầm principal, ngoài scope hoặc side effect bất thường.

### P6 — Review, retest và báo cáo

- Phân biệt **ZAP alert**, **request validity**, **coverage** và **runtime impact**.
- Giữ findings từ phần đã kiểm thử ngay cả khi các phần khác lỗi.
- Liên kết source revision, image/deploy digest, OpenAPI version, ZAP version, fixture dataset, principal và artifacts.
- Triage true positive / false positive / needs information; accepted risk có quy trình riêng.
- Retest đúng operation/role/object trên bản sửa; cleanup và đóng run với evidence.

## 27. CI/CD: chất lượng của DAST không chỉ do alert count

Một gate có thể gồm **bốn điều kiện**:

1. **Import status**: OpenAPI được parse/nhập đúng bản cần kiểm tra.
2. **Valid baseline**: các operations bắt buộc có requests hợp lệ theo ma trận.
3. **Scan completeness**: các security checks được phê duyệt hoàn tất trong phạm vi.
4. **Finding policy**: các vấn đề đã được review theo ngưỡng/exception chính thức.

### Ví dụ chính sách nội bộ

~~~yaml
# Schema mô tả ý tưởng do đội triển khai; không phải ZAP native config.
dast_policy:
  version: "example-policy-v2"
  events:
    pull_request:
      required:
        - "OpenAPI schema validation"
        - "Synthetic API contract tests"
      optional:
        - "ZAP deep active scan"

    release_candidate:
      required:
        - "OpenAPI spec-to-deployment verification"
        - "Approved operation baseline"
        - "Authenticated DAST security checks"
        - "Evidence and coverage report"

    scheduled_deep:
      required:
        - "Approved ZAP scope and users"
        - "Full reviewed API inventory"
      on_incomplete: "alert-and-remediation-ticket"

  on_required_incomplete: "block-or-authorized-review"
  prohibit:
    - "Production scan without explicit authorization"
    - "Sending active requests outside approved scope"
    - "Unreviewed destructive operations"
~~~

Các field ở đây **không phải thuộc tính Automation Framework**; phải có evaluator/scripts tương ứng để thực thi. Nếu bộ kiểm thử active không nằm trong policy của PR, nó có thể là **NOT_SCHEDULED_BY_POLICY**, nhưng không được hiển thị như đã quét và PASS.

### Workflow CI minh họa

~~~yaml
name: api-dast-preflight-and-report

on:
  workflow_dispatch:
  schedule:
    - cron: "23 2 * * 6"

permissions:
  contents: read

jobs:
  dast-staging:
    runs-on: ubuntu-latest
    timeout-minutes: 50
    steps:
      - uses: actions/checkout@v4
      - name: Validate approved OpenAPI and target scope
        run: ./ci/security/check-api-spec-and-scope.sh
      - name: Seed synthetic fixtures and verify test users
        run: ./ci/security/prepare-api-fixtures.sh
      - name: Run approved ZAP import and passive checks
        run: ./ci/security/run-zap-approved-profile.sh
      - name: Check operation coverage, report and cleanup
        if: always()
        run: ./ci/security/evaluate-and-cleanup-dast.sh
~~~

**Đây là cấu trúc workflow tham khảo**, chưa chạy được nếu dự án chưa có scripts, containers, secrets, context, allowlists và fixtures. **if: always() không bảo đảm cleanup/report sẽ chạy khi runner chết hoặc job bị timeout/cancel**; tổ chức phải có reset job/TTL và giám sát missing reports. Pin actions/scanner images theo approved SHA/digest khi triển khai production và tránh chạy PR chưa tin cậy với credentials đặc quyền.

### Tại sao không chỉ dùng exit status của packaged script?

Theo tài liệu API Scan, exit code có thể phản ánh **WARN/FAIL classification** của alerts hoặc lỗi kỹ thuật. Nó không tự trả lời **từng API operation có đúng dữ liệu và role hay không**, bao nhiêu requests đã tới business path hay side effects có xảy ra. Vì vậy gate nên đọc:

- **Packaged script exit reason**, log/import errors.
- **Report JSON/alerts** và scanner phase status.
- **Expected vs observed operations/fixtures/roles**.
- **Target/deployment/spec version**.
- **Time/rate/safety budget compliance**.

Một job không có report hoặc chỉ có 401 không thể tự chuyển thành **0 findings, PASS**.

## 28. Manifest bằng chứng cần có trong một lần ZAP API test

Một manifest thống nhất giúp đối chiếu **đúng bản API, bộ fixture, principal và độ phủ**, không chỉ ghi số alerts. Ví dụ schema báo cáo **nội bộ do đội tự thiết kế**, không phải output native của ZAP:

~~~yaml
dast_run:
  schema_version: "example-v1"
  run_id: "staging-zap-demo-083"
  event: "release-candidate"
  tool: "OWASP ZAP"
  tool_version: "approved-pinned-version"
  openapi_version: "3.0.3"
  spec_artifact: "restricted://api-defs/catalog-v1"
  spec_revision: "example-commit-083"
  deployment_digest: "example-image-digest-083"
  target: "https://staging.example.test/api/v1"

  scope:
    required_operations: 8
    imported_operations: 8
    attempted_operations: 8
    valid_baseline_operations: 6
    security_tested_operations: 4
    excluded_operations: ["DELETE /items/{itemId}"]

  authentication:
    expected_principals: ["qa-user-a", "qa-user-b"]
    verified_principals: ["qa-user-a"]
    status: "partial"

  execution:
    import_status: "completed"
    request_validation_status: "partial"
    passive_scan_status: "completed"
    active_scan_status: "not-scheduled-by-policy"
    safety_stop_triggered: false

  findings:
    observed_alert_count: 2
    reviewed_count: 0
    incomplete_scope: true

  artifacts:
    report_json: "restricted://zap-demo-083/report"
    redacted_http_evidence: "restricted://zap-demo-083/http"

  gate:
    decision: "BLOCK"
    reason: "Required USER-B authentication/operation coverage incomplete"
    owner: "appsec-dast"
    next_action: "Repair USER-B test identity and rerun on same deployment"
~~~

**Mọi số liệu/ID trên là giả định.** Dù observed alerts có thể được ghi cho phần đã thử, **incomplete_scope=true** phải ngăn gate tuyên bố full pass nếu kiểm tra còn thiếu là bắt buộc. Phải xác thực **manifest gắn với run ID và deployment thực**, không dùng report cũ của cùng hostname.

### Tại sao tách danh sách findings khỏi request failures?

Một scanner có thể tìm thấy **một header issue ở public endpoint**, đồng thời **không đăng nhập được private API**. Không nên xóa finding vì run incomplete, cũng không được gọi phần private đã sạch. Report phải lưu đồng thời:

- Alerts trên những requests đã quan sát.
- Coverage gaps do thiếu authentication, fixture, schema hoặc network.
- Cách triage/ưu tiên và owner cho từng nhóm.

## 29. Ghép bằng chứng ZAP với SAST mà không suy diễn quá mức

Semgrep/CodeQL có thể phân tích code để tìm **nguồn dữ liệu và sink nhạy cảm**. ZAP quan sát **HTTP message và hành vi runtime**. Hai phía cần **cùng revision/route/operation/principal** trước khi tương quan.

| Nguồn | Observation | Không tự chứng minh |
| --- | --- | --- |
| **Semgrep** | Một lời gọi HTML parsing/shell/SQL API đáng review | Endpoint runtime đã reachable |
| **CodeQL** | Một dataflow path source → sink theo model | Request thực đã kích hoạt sink |
| **ZAP** | Một response hoặc alert trên đúng URL/method | Dòng source code chính xác gây ra |
| **API integration test** | Expected/observed với test principal và fixture | Mọi trường hợp bảo mật ngoài ma trận |

### Ví dụ kiểm tra một finding SQL injection

1. SAST chỉ ra SQL text có thể chịu ảnh hưởng HTTP input.
2. Xem implementation, parameter binding và những validation/guard liên quan.
3. Xác định endpoint/method và đối tượng dữ liệu được phép kiểm tra.
4. Seed fixture và xác minh **valid baseline** với role phù hợp.
5. DAST chỉ chạy trong staging được duyệt, giữ payload/test ít tác động.
6. So bằng chứng và kiểm tra cơ chế, không suy “HTTP 500 = SQLi” hoặc “ZAP 0 alert = SAST FP”.
7. Sau khi sửa, retest cả **source code condition** và **runtime behavior** trên bản tương ứng.

Đây là cách phối hợp SAST và DAST có giá trị hơn việc cộng tổng alerts của ba công cụ.

## 30. Bài thực hành 1 — Đọc OpenAPI và tạo request nền hợp lệ

Dùng spec mẫu trong mục 3 trên một **mock/staging giả định**. Không cần truy cập dịch vụ thật.

### Đề bài

1. Liệt kê mọi **operationId**, HTTP method và URL tương ứng khi ghép servers.url với paths.
2. Operation nào theo spec có thể được gọi **không cần token**?
3. Với GET /items/{itemId}, có thể dùng nguyên chuỗi **{itemId}** không?
4. Với POST /quotes, viết JSON body hợp lệ và chỉ ra Content-Type.
5. Nếu ZAP nhập được 3 operations nhưng POST /quotes luôn trả 401, được tính bao nhiêu valid baselines?
6. Nếu một reviewer phát hiện POST /quotes có gọi dịch vụ email thật, được bật active scan ngay không?

### Đáp án

**1.** Có ba operations:

| OperationId | HTTP method | URL giả định |
| --- | --- | --- |
| listItems | GET | https://staging.example.test/api/v1/items |
| getItem | GET | https://staging.example.test/api/v1/items/{itemId} sau khi thay ID |
| calculateQuote | POST | https://staging.example.test/api/v1/quotes |

**2.** Theo hợp đồng **minh họa**, hai GET có **security: []**, nên không cần bearer. Điều này không nói gì về chính sách của API thực.

**3.** Không. Phải thay bằng ID thực trong fixture, ví dụ **item-0001**, xác nhận record đã được seed và thuộc scope.

**4.** Body hợp lệ:

~~~http
POST /api/v1/quotes HTTP/1.1
Host: staging.example.test
Content-Type: application/json
Authorization: Bearer <QA_USER_TEST_TOKEN>

{"itemId":"item-0001","quantity":2}
~~~

**5.** Nếu hai GET có baseline hợp lệ và POST trả 401 **trái expectation**, có **2/3 valid-baseline operations**, không phải 3/3, dù cả ba đã imported/attempted.

**6.** Không. Phải xác minh side effect, mock downstream, bổ sung scope/cleanup hoặc loại operation khỏi active scan. **Không suy POST chỉ tính toán là an toàn từ tên operationId**.

## 31. Bài thực hành 2 — Chẩn đoán ba response khác nhau

Nhóm đã nhập OpenAPI và chuẩn bị USER-A nhưng quan sát:

~~~text
Operation 1:
  Request  : GET /api/v1/items/item-0001
  Expected : 200 + JSON item
  Observed : 404

Operation 2:
  Request  : POST /api/v1/quotes với USER-A
  Expected : 200 + JSON quote
  Observed : 200 + HTML login page

Operation 3:
  Request  : GET /api/v1/items?limit=5
  Expected : 200 + JSON list
  Observed : 200 + JSON list đúng schema
~~~

### Câu hỏi

1. Vì sao cả ba operations **không thể** được đánh dấu valid baseline?
2. Tìm ba nguyên nhân có thể cho 404 của operation 1.
3. Vì sao response 200 của operation 2 vẫn là authentication failure?
4. Nêu hai hành động **không nên** làm để chữa lỗi.
5. Operation nào hiện có thể dùng để phân tích passive HTTP observations trong phạm vi đã cấp phép?

### Đáp án

**1.** Operation 1 không chứng minh fixture/route hoạt động; operation 2 trả **HTML login page thay JSON quote**; chỉ operation 3 đạt baseline kỳ vọng.

**2.** ID item-0001 chưa được seed; base path bị nối sai; item không thuộc scope/principal hoặc API dùng 404 để che resource. Cần đối chiếu spec, deploy, dữ liệu và role.

**3.** HTTP 200 chỉ mô tả status của **trang login**, không xác nhận JSON quote đã được tạo. Cần xem **final URL, Content-Type, body identity và ZAP authentication context**.

**4.** Không tắt TLS validation; không dùng production admin token hoặc tăng quyền để ép request qua gate. Cũng không nên bỏ 401/404 khỏi báo cáo để ghi 0 findings.

**5.** Operation 3 có baseline hợp lệ, có thể kiểm tra passive observations **trên traffic đã được phép**; không suy điều này đồng nghĩa đã hoàn tất mọi security checks.

## 32. Bài thực hành 3 — Thiết kế ma trận role và dữ liệu tổng hợp

Giả sử có API riêng **GET /orders/{orderId}** và chính sách:

- USER-A chỉ được xem order thuộc tenant-A.
- USER-B chỉ được xem order thuộc tenant-B.
- ADMIN-QA có quyền xem order của hai tenant trong staging, nhưng không được thực hiện thanh toán/xóa.

Fixture:

~~~text
Tenant-A → order-qa-a → owner USER-A
Tenant-B → order-qa-b → owner USER-B
Principals: USER-A, USER-B, ADMIN-QA
Environment: isolated staging
~~~

### Yêu cầu

Viết ma trận **operation × role × orderId × expected result** để kiểm tra cả **allowed** và **denied** access.

### Đáp án mẫu

| Principal | Resource | Expected | Điều cần xác minh |
| --- | --- | --- | --- |
| USER-A | order-qa-a | Cho phép | Đúng order/tenant-A |
| USER-A | order-qa-b | Từ chối | Không có body/side effect lộ tenant-B |
| USER-B | order-qa-b | Cho phép | Đúng order/tenant-B |
| USER-B | order-qa-a | Từ chối | Không lộ tenant-A |
| ADMIN-QA | order-qa-a | Cho phép theo scope | Đúng principal và audit |
| ADMIN-QA | order-qa-b | Cho phép theo scope | Không có quyền thao tác ngoài policy |
| Anonymous | cả hai | Từ chối theo chính sách | Không lộ dữ liệu khi thiếu token |

**Expected status** có thể là 200/403/404/401 theo API contract, nhưng verdict phải dựa thêm **dữ liệu nhận được và side effects**. ZAP nhập path **/orders/{orderId}** không tự có ma trận này. Cần test harness, Users/Contexts đúng và fixture owner mapping được xác minh.

## 33. Bài thực hành 4 — Báo cáo độ phủ và quyết định gate

Một run giả định trả kết quả:

~~~text
Required operations          : 12
OpenAPI imported             : 12
Requests sent                : 11
Valid baseline operations    : 8
Security-tested operations   : 6
Failures:
  - 2 authenticated operations trả 401
  - 1 path parameter chưa thay fixture ID
  - 1 operation chưa được gửi vì ngoài request budget
Observed alerts              : 0
CI script exit               : 0
~~~

### Câu hỏi

1. Có được ghi **“12/12 endpoints secure”** không?
2. Tính **valid baseline coverage** và **security-tested coverage** trên 12 required operations.
3. Chỉ số **0 alerts** chứng minh điều gì?
4. Nếu đây là release candidate bắt buộc quét đủ 12 operations, gate nên là gì?
5. Với PR không bắt buộc deep DAST theo policy, cần ghi status thế nào?

### Đáp án

**1.** Không. Import chỉ chứng minh parser nhận mô tả; bốn operations chưa có baseline/coverage đầy đủ theo bảng.

**2.** Valid baseline = **8/12 ≈ 66,7%**; security tested = **6/12 = 50%**.

**3.** Không tìm thấy alerts **trong phần scanner đã quan sát và các rules đã chạy**. Không chứng minh bốn operations còn thiếu an toàn.

**4.** **BLOCK hoặc MANUAL_REVIEW có thẩm quyền theo policy**, gắn **INCOMPLETE_DAST_COVERAGE** và owner. Không PASS chỉ vì script exit 0.

**5.** Ghi **NOT_SCHEDULED_BY_POLICY** cho deep DAST nếu policy PR thực sự không yêu cầu; PR vẫn phải đạt những checks mà policy PR quy định. Không giả vờ deep DAST đã hoàn tất.

## 34. Các lỗi hiểu sai thường gặp

| Hiểu sai | Hậu quả | Cách làm đúng |
| --- | --- | --- |
| “Import OpenAPI = quét bảo mật xong” | Không có valid requests | Tách imported, attempted, valid và security-tested |
| “OpenAPI có BearerAuth nên ZAP tự có token” | Nhận 401, mất private coverage | Cấu hình Context/Users/auth và verify |
| “GET luôn vô hại” | Gây tải hoặc side effect ngoài dự kiến | Rà implementation và scope |
| “POST /quotes chắc chắn không ghi dữ liệu” | Tạo record/job bất ngờ | Xác minh với service owner |
| “-S bảo đảm không gửi request” | Nhầm safe mode với offline mode | Import/discovery vẫn cần safety controls |
| “Max Messages là hard limit” | Request vượt budget do redirects | Egress/rate limits và giám sát thực |
| “Cứ để servers trỏ production rồi override sau” | Có thể gửi nhầm requests | Rà server/target trước import |
| “Context regex khỏi cần test” | Include/exclude sai, mất coverage | Kiểm tra Sites/History và URL thực |
| “Swagger example chắc hợp lệ” | ID cũ, token lộ, data không có | Scrub và seed fixture riêng |
| “Schema đúng là nghiệp vụ đúng” | Request vẫn 404/403/422 | Business-state/ownership fixtures |
| “Thấy 200 là request thành công” | Có thể là login HTML hoặc object sai | Kiểm tra content type, principal, body |
| “401/403 đều chứng minh authz an toàn” | Positive flow thất bại hoặc state leak | Expected–observed theo từng role/operation |
| “404 nghĩa endpoint không tồn tại” | Có thể ID sai hoặc auth masking | So route, seed state và principal |
| “HTTP 500 chắc là vulnerability” | Nhầm app lỗi với cơ chế security | Triage root cause và evidence |
| “Retry 429 bằng concurrency cao hơn” | Gây tải và vượt giới hạn | Dừng/giảm tốc, theo owner |
| “Gửi lại POST khi mất response cho chắc” | Tạo side effect trùng | Kiểm tra trạng thái trước retry |
| “Có 0 findings nghĩa API sạch” | Giấu incomplete auth/coverage | Report scan completion và gaps |
| “ZAP không báo nên CodeQL FP” | DAST có thể chưa tới đúng sink | Đối chiếu source/deploy/route/role |
| “Chỉ dùng một ADMIN token cho tất cả” | Không phát hiện lỗi quyền USER | Test nhiều principal theo role matrix |
| “Bật active scan trên mọi method” | Có thể xóa/sửa dữ liệu | Approved allowlist + cleanup |
| “In Authorization vào logs cho dễ debug” | Lộ token và dữ liệu nhạy cảm | Redact + RBAC/retention |
| “Hết giờ thì cho PASS vì chưa thấy alert” | False assurance | TIMED_OUT/PARTIAL và rerun |
| “Chỉ kiểm tra ZAP exit status” | Không biết valid baseline | Gate xét scope/requests/auth/evidence |

## 35. Checklist nhập OpenAPI và chuẩn bị dữ liệu hợp lệ

**Phạm vi và an toàn**

- [ ] Đã có quyền kiểm thử đúng **host/environment/base path/methods/roles**.
- [ ] Có allowlist/egress restrictions và cơ chế kiểm soát redirect.
- [ ] Có request budget, timeout, RPS/concurrency và điểm dừng.
- [ ] Đã xác định operations gây side effect, tách khỏi passive/import hoặc active policy.
- [ ] Có fixture synthetic, reset/cleanup và owner.
- [ ] Không sử dụng production credentials, PII hoặc dữ liệu khách hàng.

**OpenAPI và import**

- [ ] Spec version, source revision, servers, $ref và paths đã được rà soát.
- [ ] Target URL override đã được xác minh trước khi gửi requests.
- [ ] Schema, required fields, enum, Content-Type và examples đã kiểm tra.
- [ ] Đã cài đúng ZAP OpenAPI add-on/version hỗ trợ định dạng.
- [ ] Context include/exclude đúng; không bị mất operations bắt buộc.
- [ ] Đã kiểm tra imported URLs/methods bằng Sites/History.
- [ ] Đã xác minh không có requests ngoài scope hoặc redirects bất thường.

**Dữ liệu và xác thực**

- [ ] Path IDs tồn tại, thuộc tenant/principal dự kiến và được seed theo run.
- [ ] Query values đúng kiểu/range và encoding.
- [ ] JSON/multipart/form bodies đúng contract và business state.
- [ ] Headers/token/cookies được tạo từ secret store và che trong logs.
- [ ] Có principal verification và session refresh/expiry tests.
- [ ] Có USER-A/USER-B/ADMIN matrix nếu scope yêu cầu authorization.
- [ ] Negative requests có expected 400/401/403/404 riêng.
- [ ] Positive baselines kiểm tra **body/Content-Type/identity/state**, không chỉ status code.

**Báo cáo và CI/CD**

- [ ] Tách **required/imported/attempted/valid/security-tested** operation counts.
- [ ] Có bằng chứng version của spec, ZAP, API deployment và test dataset.
- [ ] Cảnh báo của ZAP được triage, không tự coi alert là confirmed exploit.
- [ ] Scanner lỗi, timeout, mất auth hoặc thiếu report không được tự PASS.
- [ ] ZAP API Scan mặc định active đã được hiểu; safe mode và scan policy phù hợp.
- [ ] DAST active chỉ chạy khi có phê duyệt và giới hạn an toàn rõ.
- [ ] Artifacts/HTTP traces có redaction, access control và retention.
- [ ] Có owner, next action và retest plan cho mọi coverage gap.
- [ ] CI kiểm tra **đúng run/revision/deployment**, không dùng kết quả cũ.

## Ghi nhớ

**Nhập OpenAPI chỉ là bước tạo bản đồ API cho ZAP, không chứng minh các API đã được kiểm thử.** Muốn DAST có giá trị, phải xác minh đúng **staging target và OpenAPI version**, thay **path placeholders** bằng tài nguyên tổng hợp có thật, chuẩn bị **query/header/body theo schema và nghiệp vụ**, cấu hình **Users/Contexts/Authentication** để requests đi dưới đúng principal và kiểm tra **response/side effects** theo expected outcome. ZAP API Scan có thể **chạy Active Scan theo mặc định**; các bước import cũng có thể tạo traffic, nên luôn cần allowlist, phê duyệt, rate limits và fixture cleanup. Hãy tách rõ **imported, attempted, valid baseline và security-tested coverage**, không coi **0 alerts** hay một exit code xanh là bằng chứng hệ thống an toàn. Kết hợp **Semgrep/CodeQL** để tìm code paths và **ZAP/API tests** để quan sát runtime trong phạm vi cho phép, rồi dùng báo cáo có provenance và CI/CD gate để xử lý những phần chưa kiểm tra.

## Tài liệu tham khảo để đối chiếu phiên bản

- [OWASP ZAP — OpenAPI Support](https://www.zaproxy.org/docs/desktop/addons/openapi-support/): nhập spec, Context, Target URL, Max Messages và dữ liệu.
- [OWASP ZAP — OpenAPI Automation Framework](https://www.zaproxy.org/docs/desktop/addons/openapi-support/automation/): job openapi và các tham số thực tế.
- [OWASP ZAP — API Scan](https://www.zaproxy.org/docs/docker/api-scan/): -f openapi, -S, báo cáo và exit codes.
- [OWASP ZAP — Automation Framework](https://www.zaproxy.org/docs/desktop/addons/automation-framework/): thứ tự jobs, import, scan và báo cáo.
- [OWASP ZAP — Authentication](https://www.zaproxy.org/docs/desktop/addons/automation-framework/authentication/): Context, Users, header auth và validation.

Khi đào tạo hoặc triển khai, hãy so các lệnh và tùy chọn với **ZAP, OpenAPI add-on, Automation Framework và packaged scan script version được ghim trong dự án**. Các domain, IDs, fixtures, accounts và report số liệu ở bài này đều là **ví dụ tổng hợp**, không phải yêu cầu chạy trên hệ thống thật.
