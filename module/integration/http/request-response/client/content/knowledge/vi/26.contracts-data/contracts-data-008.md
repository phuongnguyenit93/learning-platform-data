# Client sinh từ OpenAPI và kiểm soát tùy chỉnh mã sinh

Khi tích hợp một dịch vụ HTTP có hàng chục endpoint và nhiều DTO, viết tay từng URL, query parameter, JSON model và phương thức gọi rất dễ tạo sai khác với hợp đồng. Một tài liệu **OpenAPI** có thể làm đầu vào để **sinh HTTP client**: các lớp API, DTO, serialization, cách truyền tham số và một phần xử lý authentication/error. Tuy nhiên, mã được sinh không tự bảo đảm client hoạt động tin cậy trong production.

Điểm quyết định là **quản trị mã sinh**. Nếu sửa trực tiếp file do generator tạo ra, lần sinh lại sẽ làm mất bản sửa. Nếu để các kiểu model generated lan vào nghiệp vụ, mỗi lần đối tác đổi schema có thể kéo theo refactor khắp hệ thống. Nếu generator thay version không được kiểm soát, cùng một OpenAPI có thể tạo API Java và dependencies khác trước.

Bài thuộc chương **Hợp đồng và dữ liệu** trong module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**. Ta sẽ tạo client Java từ OpenAPI, kiểm soát generator version và configuration, cô lập code sinh trong adapter, tùy chỉnh đúng tầng, đồng thời tích hợp timeout, TLS, authentication, retry, xử lý lỗi, quan sát và contract testing.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích quan hệ giữa OpenAPI document, generator, generated API/DTO và HTTP runtime.
2. Chọn Java generator library phù hợp với JDK HttpClient, Spring RestClient hoặc WebClient.
3. Viết OpenAPI contract có schema, operationId, status code và security semantics rõ ràng.
4. Cố định generator, input spec, cấu hình và template để tái sinh có kiểm soát.
5. Cấu hình OpenAPI Generator qua CLI hoặc Gradle và tách mã sinh khỏi source viết tay.
6. Phân biệt cấu hình generator, sửa OpenAPI spec, custom templates, vendor extensions và wrapper/decorator.
7. Ngăn DTO và exception generated rò vào domain/application contract.
8. Gắn HTTP client sinh ra với TLS, proxy, secret, deadline, retry budget và observability.
9. Thiết kế CI kiểm tra generation drift, compile, schema evolution và HTTP behavior.
10. Nhận diện trường hợp không nên sinh client hoặc cần bổ sung adapter riêng.

## 2. OpenAPI và mã sinh giải quyết hai việc khác nhau

**OpenAPI Specification (OAS)** mô tả một giao diện HTTP: path, method, parameter, request/response, schema dữ liệu, status code, security scheme và các metadata khác. **OpenAPI Generator** chuyển mô tả đó thành code theo một ngôn ngữ và template cụ thể.

~~~text
             Partner OpenAPI contract
                partner-api.yaml
                        |
                        v
            Validate / lint / review
                        |
                        v
        Generator version + config + templates
                        |
                        v
              Generated Java client
              +------------------+
              | InventoryApi     |
              | InventoryDto     |
              | ApiClient        |
              | Transport config |
              +------------------+
                        |
                        v
             Handwritten adapter/mapper
                        |
                        v
              Domain / application port
                        |
                        v
                  Business logic
~~~

Generated client **có thể** xử lý:

- Xây dựng request URI và encode path/query parameter.
- Đặt method, Content-Type, Accept, header/cookie parameters.
- Serialize request, deserialize response theo schema được sinh.
- Tạo model class, enum và một phần annotation validation.
- Cung cấp authentication configuration hoặc hook theo library được chọn.
- Biểu diễn một số lỗi HTTP bằng exception/response wrapper của runtime.

Những việc **không được suy ra** từ việc code compile:

- OpenAPI document có mô tả đúng hành vi server thực tế hay không.
- Timeout tổng, pooling, TLS, proxy và cancellation đã được cấu hình chưa.
- Retry có an toàn theo idempotency và remaining deadline không.
- Body response có bị đọc hết vào RAM hoặc có giải phóng connection đúng không.
- Mã generated có mô hình hóa đúng business semantics, nullability, unknown enum không.
- Credential refresh, secret rotation, tracing và rate limit đã hoạt động chưa.

**Nguyên tắc:** generator giảm boilerplate ở **giao diện kỹ thuật**; tầng adapter viết tay chịu trách nhiệm bảo vệ **hợp đồng nghiệp vụ**.

## 3. Bốn tạo tác phải được quản lý như một bộ

Một kết quả sinh code có thể xem là hàm của các đầu vào:

\[
GeneratedCode = G(Spec,\ GeneratorVersion,\ Config,\ Templates,\ Toolchain)
\]

| Tạo tác | Ví dụ | Rủi ro nếu không kiểm soát |
| --- | --- | --- |
| OpenAPI spec | partner-inventory.yaml | Không biết contract nào đã được dùng |
| Generator binary/plugin | OpenAPI Generator 7.x đã pin | Update âm thầm đổi API hoặc thư viện |
| Generator config | library, packages, enum policy, nullable options | Dev/CI sinh output khác nhau |
| Templates và extension | Custom Mustache, vendor extension | Patch khó tái sinh, dễ vỡ khi upgrade |
| Toolchain và build dependencies | JDK, Gradle/Maven, Jackson/Spring | Generated code compile ở máy này nhưng fail ở máy khác |

Đừng coi output generated là “nguồn chân lý” độc lập. **Nguồn chân lý** phải là bản spec đã được xác thực và cấu hình sinh code có version. Có thể chọn commit hoặc không commit mã sinh, nhưng cả hai cách đều cần quy trình tái sinh và kiểm tra drift.

## 4. Ví dụ xuyên suốt: Partner Inventory API

Giả sử ứng dụng cần đọc số lượng tồn kho tham khảo từ đối tác. Contract minh họa sử dụng OAS 3.0.3:

~~~yaml
openapi: 3.0.3
info:
  title: Partner Inventory API
  version: 1.0.0
servers:
  - url: https://inventory.partner.example
paths:
  /v1/inventory/{sku}:
    get:
      tags:
        - Inventory
      operationId: getInventoryBySku
      summary: Read an inventory snapshot
      parameters:
        - name: sku
          in: path
          required: true
          schema:
            type: string
            minLength: 1
            maxLength: 64
      responses:
        '200':
          description: Inventory snapshot
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/InventoryResponse'
        '404':
          description: SKU not found
        '429':
          description: Rate limited
          headers:
            Retry-After:
              description: Retry delay or HTTP date
              schema:
                type: string
        '503':
          description: Upstream temporarily unavailable
      security:
        - partnerBearer: []
components:
  securitySchemes:
    partnerBearer:
      type: http
      scheme: bearer
  schemas:
    InventoryResponse:
      type: object
      required:
        - sku
        - state
        - available_units
        - observed_at
      properties:
        sku:
          type: string
        state:
          type: string
          enum:
            - IN_STOCK
            - OUT_OF_STOCK
            - BACKORDER
        available_units:
          type: integer
          format: int32
          minimum: 0
        observed_at:
          type: string
          format: date-time
~~~

JSON response mẫu:

~~~json
{
  "sku": "SKU-817",
  "state": "IN_STOCK",
  "available_units": 12,
  "observed_at": "2026-12-11T08:00:00Z"
}
~~~

Trong ví dụ này, spec chỉ mô tả một API **đọc dữ liệu**. Nó chưa định nghĩa cơ chế đặt hàng hoặc cam kết tồn kho. Không dùng số lượng trong response để tự động xác nhận một mutation nếu contract nghiệp vụ không cho phép.

### Những thông tin quan trọng trong spec

| Khai báo | Ảnh hưởng |
| --- | --- |
| `operationId: getInventoryBySku` | Thường ảnh hưởng tên method sinh ra |
| `tags: [Inventory]` | Thường ảnh hưởng nhóm API class |
| `required: true` ở path | Parameter bắt buộc khi gọi |
| `required` trong schema | Field bắt buộc của representation |
| `enum` | Sinh enum/model với tập giá trị đã biết |
| `format: date-time` | Gợi ý kiểu thời gian và codec |
| `securitySchemes` | Thông báo kiểu authentication, không cấp token tự động |
| `responses` theo status | Tạo tài liệu/behavior xử lý status theo generator |

Tên method, constructor, kiểu trả về và exception thực tế **phụ thuộc library, generator version và config**. Luôn xem output sinh ra thay vì khẳng định mọi Java client có cùng API.

## 5. Chọn công cụ sinh code và transport trước khi generate

OpenAPI Generator là lựa chọn phổ biến, nhưng không phải lựa chọn duy nhất. Quy trình có thể dùng công cụ khác nếu nó đáp ứng OAS version, loại HTTP transport, kiểu dữ liệu và yêu cầu tái sinh. Dù chọn công cụ nào, vẫn phải pin version và kiểm thử output.

Với generator `java` của OpenAPI Generator, các lựa chọn library thường gặp:

| Library | HTTP runtime chính | Khi phù hợp | Điểm cần kiểm tra |
| --- | --- | --- | --- |
| `restclient` | Spring RestClient | Ứng dụng Spring hiện đại theo phong cách đồng bộ | Spring Framework/Jackson tương thích, request factory, timeout |
| `webclient` | Spring WebClient | Pipeline Reactor và backpressure | Reactive vs blocking methods, connector, DataBuffer release |
| `native` | `java.net.http.HttpClient` | Ứng dụng Java 11+ không muốn thêm framework HTTP | BodyHandlers, TLS context, pooling và cancellation |
| `apache-httpclient` | Apache HttpClient 5 | Cần transport, route/proxy/pooling của Apache | Version Apache, TLS strategy, cleanup |
| `okhttp-gson` | OkHttp và Gson | Dự án đã chuẩn hóa OkHttp | Object model, interceptor, TLS và streaming |
| `feign` / `feign-hc5` | OpenFeign | Dự án chọn Feign cho declarative HTTP | Encoder/decoder, retryer, client engine |

Các tên library trên là **giá trị cấu hình**, không phải các API tương đương nhau. Một client sinh theo `restclient` không thể đổi sang `webclient` chỉ bằng cách thay một bean trong runtime; output cần được generate lại và kiểm thử.

### Một số câu hỏi trước khi lựa chọn

1. Dự án dùng Java 11, 17 hay phiên bản khác? Có Spring Boot 3 hoặc 4 không?
2. Hệ thống đồng bộ hay reactive từ đầu đến cuối?
3. Muốn dùng Jackson, Gson hay JSON-B? Phiên bản nào tương thích?
4. Cần streaming file/multipart, HTTP/2, SSE hoặc pagination bất thường không?
5. Cần mTLS, corporate proxy, token refresh hoặc OAuth client credentials không?
6. Error model có map được chính xác 4xx/5xx theo contract hay không?
7. Generated SDK sẽ chạy trong một ứng dụng hay phát hành cho nhiều consumer?

**Đừng chọn library dựa trên tên “mới nhất”.** Chọn runtime phù hợp với kiến trúc và dependencies thật của ứng dụng, rồi chốt generator version có thể tạo output compile/test thành công.

## 6. Cố định generator version, không dùng latest trôi nổi

Ví dụ tài liệu dưới đây sử dụng **OpenAPI Generator 7.28.0** làm version minh họa. Đây không phải lời khẳng định mọi dự án phải dùng version này; khi triển khai, xác nhận bản được tổ chức phê duyệt và chốt số version cụ thể.

~~~text
Tool version: 7.28.0
Input spec: specs/partner-inventory.yaml
Generation config: config/openapi-partner.yaml
Custom templates: config/openapi-templates/ (nếu có)
Output directory: build/generated/openapi/partner
Java runtime: đúng version được CI và production hỗ trợ
~~~

Một thay đổi generator version có thể đổi:

- Kiểu dữ liệu (OffsetDateTime, LocalDate, JsonNullable…).
- Package import javax/jakarta và phiên bản annotations.
- Constructor, accessor, setter, return type hoặc exception.
- Default behavior đối với nullable, additionalProperties, oneOf/allOf.
- Dependency transitive (Spring, Jackson, validation, JSON library).
- File hỗ trợ và template-generated build scripts.
- Cách enum unknown, date serialization hoặc response handling.

Vì thế, **upgrade generator là một thay đổi code cần review**, không phải một bước tự động “làm mới mọi thứ” trong pipeline.

## 7. Config file: một chỗ ghi nhận quyết định sinh code

Ví dụ `config/openapi-partner.yaml` dành cho Spring RestClient:

~~~yaml
library: restclient
apiPackage: example.integration.partner.generated.api
modelPackage: example.integration.partner.generated.model
invokerPackage: example.integration.partner.generated.invoker
dateLibrary: java8
hideGenerationTimestamp: true
useJakartaEe: true
enumUnknownDefaultCase: true
disallowAdditionalPropertiesIfNotPresent: false
~~~

Giải thích:

| Option | Ý nghĩa |
| --- | --- |
| `library` | Chọn template HTTP client/runtime |
| `apiPackage` | Package nhóm lớp API generated |
| `modelPackage` | Package các DTO/model generated |
| `invokerPackage` | Package HTTP invocation/client infrastructure |
| `dateLibrary: java8` | Chọn nhóm kiểu ngày giờ java.time khi được hỗ trợ |
| `hideGenerationTimestamp` | Bỏ timestamp để giảm diff không có ý nghĩa |
| `useJakartaEe` | Chọn namespace Jakarta cho stack cần Jakarta |
| `enumUnknownDefaultCase` | Có giá trị dự phòng để decode enum mới |
| `disallowAdditionalPropertiesIfNotPresent` | Điều khiển cách generator xử lý additionalProperties |

**Không phải option nào cũng áp dụng cho mọi generator/library/version.** Trước khi dựa vào cấu hình, dùng command hỗ trợ:

~~~bash
openapi-generator-cli config-help -g java
~~~

hoặc tra [tài liệu generator Java](https://openapi-generator.tech/docs/generators/java/). Nếu option không có hoặc semantics thay đổi ở version đã pin, sửa config và test generated code trước khi merge.

### Cần hiểu kỹ hai option dễ nguy hiểm

**Unknown enum:** `enumUnknownDefaultCase=true` giúp client cũ **deserialize** giá trị enum mới. Nó không có nghĩa giá trị lạ được phép trở thành `IN_STOCK`. Adapter phải map trạng thái unknown thành lỗi contract hoặc một trạng thái UNKNOWN được domain cho phép theo nghiệp vụ.

**Additional properties:** `disallowAdditionalPropertiesIfNotPresent=false` giúp đưa hành vi generator gần semantics OAS/JSON Schema hơn khi schema không định nghĩa explicit additionalProperties. Nếu yêu cầu reject field lạ vì an toàn, đặt điều kiện đó trong spec và kiểm thử deserializer. Không dựa vào default vốn có thể thay đổi.

## 8. Cách chạy CLI để sinh Java client

Khi OpenAPI Generator CLI đã được cài đặt và version được pin, có thể thực hiện:

~~~bash
openapi-generator-cli validate \
  -i specs/partner-inventory.yaml

openapi-generator-cli generate \
  -g java \
  -i specs/partner-inventory.yaml \
  -c config/openapi-partner.yaml \
  -o build/generated/openapi/partner
~~~

`validate` kiểm tra cú pháp và một số ràng buộc OpenAPI. Nó **không chứng minh** API server thật trả đúng dữ liệu, mọi example hợp lệ hay client hỗ trợ toàn bộ feature.

Sau sinh code, kiểm tra:

- API class/method theo tags và operationId.
- DTO types, required/nullable, enum và unknown fallback.
- Generated ApiClient, authentication hooks và exception classes.
- HTTP runtime và dependencies mà generator yêu cầu.
- Test/examples/README, file hỗ trợ không muốn commit.
- Kết quả biên dịch với chính JDK/Spring/Jackson đã chọn.

**Lưu ý:** tên executable là `openapi-generator-cli` khi dùng launcher CLI đó. Một số cách cài đặt có binary tên `openapi-generator` hoặc gọi trực tiếp JAR. Trong tài liệu nhóm, ghi rõ command tương ứng **một cách cài đặt đã pin**, không phụ thuộc command global không kiểm soát.

## 9. Tích hợp sinh code với Gradle

Gradle plugin giúp mã sinh trở thành một bước có thể lặp trong build. Ví dụ **Gradle Groovy DSL** minh họa:

~~~groovy
plugins {
    id 'java'
    id 'org.openapi.generator' version '7.28.0'
}

openApiGenerate {
    generatorName.set('java')
    inputSpec.set(file('specs/partner-inventory.yaml').absolutePath)
    outputDir.set(layout.buildDirectory.dir(
            'generated/openapi/partner').get().asFile.absolutePath)

    apiPackage.set('example.integration.partner.generated.api')
    modelPackage.set('example.integration.partner.generated.model')
    invokerPackage.set('example.integration.partner.generated.invoker')

    configOptions.set([
        library: 'restclient',
        dateLibrary: 'java8',
        hideGenerationTimestamp: 'true',
        useJakartaEe: 'true',
        enumUnknownDefaultCase: 'true',
        disallowAdditionalPropertiesIfNotPresent: 'false'
    ])
}

sourceSets {
    main {
        java {
            srcDir(layout.buildDirectory.dir(
                    'generated/openapi/partner/src/main/java'))
        }
    }
}

tasks.named('compileJava') {
    dependsOn(tasks.named('openApiGenerate'))
}
~~~

Đây là ví dụ **thiết kế build**, không phải cấu hình được thực thi trong bài học. Các phần như sourceFolder, Java toolchain, runtime dependencies và OpenAPI plugin DSL phải được kiểm tra với version cụ thể, Gradle version và layout output thực tế. Không bỏ qua bước compile/test trong CI.

### Vì sao không generate thẳng vào src/main/java?

Nếu output nằm chung với code viết tay:

- Khó nhận diện file sở hữu bởi generator.
- Regenerate có thể ghi đè bản sửa thủ công.
- Dev mới dễ “sửa nhanh” mã generated và làm mất thay đổi sau lần sinh tiếp.
- Build cache và cleanup khó xác định.

Mặc định nên tạo dưới `build/generated/...`, hoặc một source tree chuyên biệt chỉ dành cho mã sinh. Nếu chọn commit output, vẫn cần phân vùng rõ và quy định **không sửa trực tiếp**.

## 10. CLI, Gradle và Maven không dùng option giống hệt nhau

OpenAPI Generator phân biệt:

- **Generator config options**: library, dateLibrary, enumUnknownDefaultCase…
- **Global properties**: chọn nhóm APIs/models/supporting files cần sinh.
- **Additional properties**: dữ liệu chuyển cho templates; một số config options cũng được truyền qua đây.
- **Tool-specific options**: inputSpec, outputDir, configFile, skipValidateSpec, templateDir…

Ví dụ CLI có `-c` hoặc `--additional-properties`; Gradle plugin có `configOptions`; Maven plugin có `configOptions` trong XML. **Không chép nguyên cú pháp Gradle sang CLI**.

### Maven plugin — khung tham khảo

~~~xml
<plugin>
  <groupId>org.openapitools</groupId>
  <artifactId>openapi-generator-maven-plugin</artifactId>
  <version>7.28.0</version>
  <executions>
    <execution>
      <id>generate-partner-client</id>
      <phase>generate-sources</phase>
      <goals>
        <goal>generate</goal>
      </goals>
      <configuration>
        <inputSpec>specs/partner-inventory.yaml</inputSpec>
        <generatorName>java</generatorName>
        <output>target/generated-sources/partner</output>
        <apiPackage>example.integration.partner.generated.api</apiPackage>
        <modelPackage>example.integration.partner.generated.model</modelPackage>
        <invokerPackage>example.integration.partner.generated.invoker</invokerPackage>
        <configOptions>
          <library>restclient</library>
          <dateLibrary>java8</dateLibrary>
          <useJakartaEe>true</useJakartaEe>
          <hideGenerationTimestamp>true</hideGenerationTimestamp>
        </configOptions>
      </configuration>
    </execution>
  </executions>
</plugin>
~~~

Maven plugin thường gắn generated source directory vào build, nhưng vẫn cần xác minh output path và thư viện runtime được dự án khai báo đúng. Đây là lựa chọn thay thế Gradle, không yêu cầu dùng đồng thời hai build tool.

## 11. Generated code là vùng chỉ đọc về mặt quy trình

Hãy áp dụng quy tắc:

> **Không chỉnh trực tiếp file generated để sửa logic production.** Thay đổi thuộc contract sửa ở spec; thay đổi toàn cục thuộc generator sửa config/template; behavior riêng ứng dụng đặt trong adapter/decorator.

~~~text
specs/
  partner-inventory.yaml          # Input do nhóm tích hợp kiểm soát
config/
  openapi-partner.yaml           # Các quyết định generator
  openapi-templates/             # Chỉ khi cần override template
src/main/java/
  example/integration/partner/
    InventoryGatewayAdapter.java # Handwritten
    InventoryMapper.java         # Handwritten
src/test/
  ...                            # Contract + integration tests
build/generated/openapi/partner/
  src/main/java/...              # Generated; không edit thủ công
~~~

### Khi generator có bug thì sao?

Ưu tiên theo mức độ:

1. Xác minh spec là hợp lệ và không dùng feature ngoài hỗ trợ.
2. Tìm config/option chính thức thay vì sửa output.
3. Cô lập workaround trong adapter hoặc custom serializer có test.
4. Chỉ override template nhỏ nếu mọi cách trên không đủ.
5. Với lỗi lớn mang tính tổng quát, đóng góp fix upstream hoặc dùng custom generator.

Nếu phải sửa một generated file để điều tra sự cố, xem đó là **thí nghiệm tạm**; chuyển thành sửa input/template/adapter có thể tái sinh trước khi merge.

## 12. Kiểm soát phạm vi mã sinh

Một spec lớn có thể bao gồm nhiều API nhưng ứng dụng chỉ cần một phần. Có thể dùng:

- Tách contract cho từng bounded context hoặc từng SDK.
- Chọn APIs/models qua global properties nếu generator hỗ trợ.
- Tắt sinh docs/tests/supporting files không cần thiết theo cấu hình tương ứng.
- Đặt generated package/module riêng theo đối tác hoặc API version.

Ví dụ CLI chỉ sinh nhóm API:

~~~bash
openapi-generator-cli generate \
  -g java \
  -i specs/partner-inventory.yaml \
  -c config/openapi-partner.yaml \
  -o build/generated/openapi/partner \
  --global-property apis
~~~

**Cảnh báo:** selective generation có thể khiến thiếu DTO, ApiClient hoặc supporting files để compile. Trường hợp chọn API subset nên kiểm tra cả dependent models và supporting code. Không dùng selective generation làm cơ chế bảo mật: một client chỉ sinh ít method không thay thế quyền truy cập thực tế do server kiểm soát.

### File ignore của generator

OpenAPI Generator hỗ trợ `.openapi-generator-ignore` trong output directory. Ví dụ:

~~~gitignore
# Bỏ file hỗ trợ không được quản lý ở output:
README.md
docs/**
pom.xml
build.gradle
~~~

Ignore giúp điều khiển file generator **không ghi hoặc không overwrite**, không biến file generated thành vị trí an toàn để thêm logic viết tay. Tránh ignore một generated API class rồi tự sửa nó; phiên bản sau sẽ dễ bị lệch âm thầm với spec.

## 13. Năm cấp độ tùy chỉnh — ưu tiên giải pháp ít rủi ro

Khi mã sinh chưa đáp ứng nhu cầu, **đừng sửa template ngay lập tức**. Dùng thứ tự ưu tiên sau:

| Cấp | Nơi thay đổi | Ví dụ | Rủi ro |
| --- | --- | --- | --- |
| 1 | **Sửa OpenAPI spec** | operationId, schema required, response code | Thấp nếu phản ánh đúng contract server |
| 2 | **Generator config** | library, packages, dateLibrary, enum policy | Thấp/trung bình; phụ thuộc generator version |
| 3 | **Wrapper, mapper, decorator** | Timeout, rate limit, domain conversion, auth | Thấp nếu chỉ dùng public API generated |
| 4 | **Vendor extension / custom templates** | Sinh annotation, header chuẩn, custom method | Trung bình/cao; ràng buộc vào generator |
| 5 | **Custom generator/fork** | Thay logic type mapping tổng quát | Cao; phải bảo trì khi upstream nâng cấp |

### Ví dụ phân loại yêu cầu

- “Tên method quá dài”: sửa operationId nếu hợp đồng có thể cập nhật, hoặc dùng wrapper đặt tên nội bộ.
- “DTO generated dùng sai kiểu ngày”: kiểm tra schema format và dateLibrary trước.
- “Cần auth token mới trước khi gọi”: cấu hình token provider/interceptor bên ngoài generated code.
- “Cần retry với jitter”: đặt tại transport/decorator theo policy, không sửa mọi generated method.
- “Cần thêm annotation cho mọi generated model”: xem option/annotation generator trước khi viết template.
- “Cần xử lý lỗi response đặc thù của partner”: viết adapter error translator.

**Nguyên tắc chọn tùy chỉnh:** thay đổi càng gần template nội bộ của generator thì càng khó nâng version. Logic nghiệp vụ và các chính sách resilience nên nằm bên ngoài generated code để có thể kiểm thử độc lập.

## 14. Custom template: dùng khi cấu hình chính thức không đủ

OpenAPI Generator sử dụng các template (phổ biến là Mustache) để tạo lớp API, model, supporting files. Công cụ hỗ trợ đặt thư mục override template qua CLI:

~~~bash
openapi-generator-cli generate \
  -g java \
  -i specs/partner-inventory.yaml \
  -c config/openapi-partner.yaml \
  -t config/openapi-templates \
  -o build/generated/openapi/partner
~~~

Tùy cách dùng, Maven plugin có `templateDirectory`, Gradle plugin có `templateDir`. Tên file template và nội dung context khác nhau giữa library và version. **Đừng giả định** một template từ `okhttp-gson` có thể dùng nguyên cho `restclient`.

### Quy trình override template an toàn

1. Pin generator version và xác định chính xác library.
2. Lấy template gốc tương ứng với **đúng version**.
3. Sao chép **chỉ** file cần chỉnh vào templateDir.
4. Viết thay đổi tối thiểu, thêm comment giải thích vì sao override.
5. Sinh mã vào thư mục sạch và review diff.
6. Compile + chạy contract tests, bao gồm 4xx/5xx, encoding, nullable và auth.
7. Khi nâng generator, so sánh template override với template upstream mới.
8. Bỏ override nếu generator đã có option chính thức giải quyết vấn đề.

~~~text
Generator 7.28.0 built-in templates
               |
               +--- api.mustache (built-in)
               |
               +--- model.mustache (built-in)
                           ^
                           |
                 Custom override (nếu cần)
            config/openapi-templates/model.mustache
                           |
                           v
                      Generated code
~~~

Sơ đồ chỉ minh họa cơ chế override. Tên và vị trí template cụ thể do library quyết định; phải tra [tài liệu templating](https://openapi-generator.tech/docs/templating/).

### User-defined template khác override một template có sẵn

OpenAPI Generator còn hỗ trợ bổ sung supporting file hoặc template riêng thông qua external configuration và mục `files`. Cần xác định rõ:

- **Override**: thay cách sinh một file/lớp vốn có.
- **Additional file**: sinh thêm README, metadata hoặc class hỗ trợ.
- **Custom generator**: thay logic generator, template variables hoặc cấu trúc output rộng hơn.

Không nhầm `files` trong config với `.openapi-generator-ignore`: một bên định nghĩa file tạo thêm/override, bên kia giới hạn những file generator được phép ghi.

## 15. Vendor extension, type mapping và tên model

OpenAPI cho phép các field mở rộng bắt đầu bằng `x-`. Một số extension được một generator/library cụ thể hỗ trợ để thay đổi output.

~~~yaml
paths:
  /v1/inventory/{sku}:
    get:
      x-internal-owner: integration-team
      tags:
        - Inventory
      operationId: getInventoryBySku
~~~

Ở ví dụ này, `x-internal-owner` là metadata **do nhóm định nghĩa** và không bảo đảm generator Java sẽ làm gì với nó. Nó chỉ có hiệu lực nếu template/custom tooling xử lý extension đó.

Các cơ chế tùy chỉnh tên/kiểu cần hiểu:

| Cơ chế | Dùng cho | Cần lưu ý |
| --- | --- | --- |
| `typeMappings` | Ánh xạ kiểu schema sang kiểu ngôn ngữ | Có thể cần importMappings và serializer tương ứng |
| `importMappings` | Chỉ rõ import của các kiểu generated | Không tự thay codec JSON |
| `schemaMappings` | Map schema sang external type khi generator hỗ trợ | Cần kiểm tra mọi nơi schema được tham chiếu |
| `modelNameMappings` | Đổi tên model có kiểm soát | Ảnh hưởng generated API và compile |
| `nameMappings` | Đổi tên bất tiện/trùng keyword ở một số loại phần tử | Semantics và hỗ trợ tùy generator/version |
| `x-...` extensions | Metadata bổ sung cho templates | Không portable giữa công cụ khác nhau |

Một mapping “string date-time -> Instant” có thể nghe đơn giản nhưng phá compatibility nếu runtime Jackson không serialize/deserialize Instant theo contract của server. **Thay type phải đi cùng codec test.**

### Không dùng vendor extension để giấu hợp đồng sai

Nếu server thực tế trả string nhưng spec mô tả number, sửa **spec** và liên hệ provider; đừng thêm template workaround để ép parse ngầm không kiểm tra. Vendor extension dùng cho nhu cầu phát sinh mã, không thay thế nguồn dữ liệu contract chính xác.

## 16. Cô lập generated DTO bằng adapter/anti-corruption layer

Generated model nên ở package riêng, chẳng hạn:

~~~text
example.integration.partner.generated.api.InventoryApi
example.integration.partner.generated.model.InventoryResponse
example.integration.partner.generated.invoker.ApiClient
~~~

Các lớp trên **không** nên xuất hiện trong signature của domain service, application port, JPA entity hoặc public API DTO.

~~~text
                  Application use case
                          |
                          v
                 InventoryGateway (port)
                          |
                          v
                  InventoryHttpAdapter
                    /             \
                   /               \
                  v                 v
           Generated InventoryApi  Generated response DTO
                  |                 |
                  v                 v
               HTTP call          Mapper
                                    |
                                    v
                               StockSnapshot
                                (domain)
~~~

### Domain model và port không phụ thuộc generator

~~~java
package example.domain;

import java.time.Instant;
import java.util.Objects;

public record StockSnapshot(
        String sku,
        int availableUnits,
        Instant observedAt) {
    public StockSnapshot {
        Objects.requireNonNull(sku);
        Objects.requireNonNull(observedAt);
        if (sku.isBlank() || availableUnits < 0) {
            throw new IllegalArgumentException("StockSnapshot không hợp lệ");
        }
    }
}
~~~

~~~java
package example.application.port;

import example.domain.StockSnapshot;

public interface InventoryGateway {
    StockSnapshot load(String sku);
}
~~~

### Mapper kiểm tra semantics trước khi trả domain

~~~java
package example.integration.partner;

import example.domain.StockSnapshot;
import example.integration.partner.generated.model.InventoryResponse;
import java.time.OffsetDateTime;

public final class InventoryMapper {

    public StockSnapshot toDomain(
            InventoryResponse dto, String requestedSku) {

        if (dto == null || dto.getSku() == null
                || !requestedSku.equals(dto.getSku())) {
            throw new PartnerContractException(
                    "SKU body không khớp request");
        }
        if (dto.getAvailableUnits() == null
                || dto.getAvailableUnits() < 0) {
            throw new PartnerContractException(
                    "available_units thiếu hoặc âm");
        }

        // Chọn kiểu/truy cập enum từ code được sinh thực tế.
        Object rawState = dto.getState();
        if (rawState == null) {
            throw new PartnerContractException("state thiếu");
        }
        String state = rawState.toString();
        switch (state) {
            case "IN_STOCK", "OUT_OF_STOCK", "BACKORDER" -> {
                // Những trạng thái đã được contract v1 phê duyệt.
            }
            default -> throw new PartnerContractException(
                    "State của đối tác chưa được hỗ trợ");
        }

        OffsetDateTime observedAt = dto.getObservedAt();
        if (observedAt == null) {
            throw new PartnerContractException("observed_at thiếu");
        }
        return new StockSnapshot(
                requestedSku,
                dto.getAvailableUnits(),
                observedAt.toInstant());
    }
}
~~~

Đoạn mã trên minh họa generated model theo cấu hình dateLibrary java8 và thông lệ accessor getter. **Phải xem kiểu thực tế** của `InventoryResponse` sau generate: có version trả Instant hoặc kiểu enum khác. Mapper chỉ chấp nhận ba trạng thái đã biết; mọi giá trị khác, kể cả fallback `unknown_default_open_api`, đều bị từ chối. Nếu domain cần thể hiện trạng thái tồn kho, phải chuyển đổi ba giá trị này thành kiểu enum domain riêng; ví dụ đơn giản chỉ trả snapshot số lượng.

Lỗi `PartnerContractException` là exception nội bộ do adapter định nghĩa:

~~~java
package example.integration.partner;

public final class PartnerContractException extends RuntimeException {
    public PartnerContractException(String message) {
        super(message);
    }
}
~~~

### Adapter chỉ expose domain type

~~~java
package example.integration.partner;

import example.application.port.InventoryGateway;
import example.domain.StockSnapshot;
import example.integration.partner.generated.api.InventoryApi;
import example.integration.partner.generated.model.InventoryResponse;

public final class InventoryHttpAdapter implements InventoryGateway {
    private final InventoryApi generatedApi;
    private final InventoryMapper mapper;

    public InventoryHttpAdapter(
            InventoryApi generatedApi, InventoryMapper mapper) {
        this.generatedApi = generatedApi;
        this.mapper = mapper;
    }

    @Override
    public StockSnapshot load(String sku) {
        // Chữ ký phương thức được xác minh từ generated sources.
        InventoryResponse wire = generatedApi.getInventoryBySku(sku);
        return mapper.toDomain(wire, sku);
    }
}
~~~

Method name `getInventoryBySku` là mục tiêu mong đợi từ operationId của ví dụ, nhưng overload, return type, checked exceptions và ApiClient constructor có thể khác theo library/version/config. Khi triển khai thật, tạo instance `InventoryApi` theo constructor hoặc dependency injection **mà generated output đang cung cấp**; không sửa generated class để ép có constructor mong muốn.

### Vì sao mapping vẫn cần thiết khi generated model đã có validation?

Validation annotation chỉ kiểm tra một phần schema, và không nhất thiết được runtime chạy tự động cho response. Ví dụ:

- Server trả SKU khác SKU được yêu cầu.
- Enum unknown có thể deserialize thành fallback enum.
- Trường available_units nonnegative nhưng timestamp đã quá cũ để dùng.
- Security scope/tenant trong request khác response.
- Domain cần trạng thái AVAILABLE/UNAVAILABLE khác tên enum đối tác.

Đó là các quy tắc có ngữ nghĩa nghiệp vụ. Chúng cần được kiểm tra tại biên trước khi dữ liệu đi vào domain.

## 17. Kiểm soát authentication, TLS và proxy ở runtime

OpenAPI spec có thể mô tả scheme Bearer, OAuth2 hoặc API key. Generator có thể sinh helper để đặt Authorization/header, nhưng **không tự giải quyết vòng đời bí mật**.

Một client production cần:

- Token provider có hạn dùng, refresh và đồng bộ hóa refresh nếu cần.
- Không hard-code token/API key vào generated source hoặc config commit.
- Không ghi Authorization header, client certificate private key vào log.
- Mỗi dependency có base URL allowlist, TLS truststore và mTLS identity phù hợp.
- Proxy HTTP/HTTPS được cấu hình tại transport, không nhét vào OpenAPI spec.
- TLS hostname verification và certificate chain validation phải bật.
- Nếu dùng SSL bundle Spring Boot, wiring bundle vào chính transport của generated client.
- Mỗi environment có secret injection, URL, proxy và CA phù hợp, không sửa file generated.

~~~text
                      Application config
                          |       |
                       Secret   TLS/proxy
                          |       |
                          v       v
                      ApiClient / HTTP transport
                                  |
                                  v
                             Generated API
                                  |
                                  v
                             Remote service
~~~

**Cảnh báo bảo mật:** một số biến thể generator có option tạo **hook tắt certificate verification** (ví dụ các library Jersey/OkHttp cụ thể). Khi được hỗ trợ, có thể bật `generateInsecureTlsHook=false` để bỏ hook đó. Không coi option này áp dụng cho mọi library; với mọi runtime, tuyệt đối không gọi trust-all/disable-hostname-verification chỉ để giải quyết lỗi TLS.

### Base URL và redirect

Đừng cho input người dùng trực tiếp quyết định base URL của generated client. Nếu client follow redirect, kiểm tra chính sách chuyển credentials qua host khác. Một OpenAPI `servers` value là mô tả endpoint, không thay thế chính sách SSRF, egress, DNS/TLS và tenant isolation.

## 18. Timeout, retry và circuit breaker phải nằm trong chính sách ứng dụng

Generated method có thể biết dùng GET hay POST, nhưng không thể tự suy ra mọi operation có an toàn để retry không, hoặc caller còn bao nhiêu thời gian.

Một policy vận hành hợp lý:

1. **Connect timeout:** giới hạn thời gian thiết lập TCP/TLS theo HTTP transport.
2. **Response timeout:** giới hạn chờ headers/body tùy library.
3. **Total deadline:** giới hạn end-to-end operation, bao gồm retry và fallback.
4. **Retry:** chỉ với lỗi và operation được cho phép, có exponential backoff, jitter, attempts cap.
5. **Retry-After:** tôn trọng cho 429/503 theo semantics, không gửi lại trước hạn.
6. **Circuit breaker:** quan sát lỗi upstream gốc, không đếm fallback giả là success.
7. **Connection pool:** quản lý timeout chờ connection, số kết nối và lifecycle.
8. **Cancellation:** dừng công việc còn lại khi caller hủy.

| Operation | Có thể retry? | Điều kiện |
| --- | --- | --- |
| GET inventory | Có thể | Lỗi availability, còn deadline/budget |
| HEAD metadata | Có thể | Lỗi transport/5xx và không có side effect |
| POST tạo đơn | Không mặc định | Chỉ khi có idempotency key hoặc cơ chế đối soát |
| PUT cập nhật resource | Tùy contract | HTTP semantics là idempotent, nhưng vẫn cần kiểm soát side effects/callbacks |
| Upload chunk | Theo upload protocol | Session ID, chunk offset, checksum và status reconciliation |

**Không đặt retry ở hai tầng độc lập** (generated client retry + Spring Retry + gateway proxy retry) mà không tính tổng số attempts. Ví dụ 3 lần ở client nhân 3 lần ở gateway có thể thành 9 request upstream và làm sự cố lan rộng.

### Thứ tự decorator có thể thay đổi nghĩa metric

~~~text
Caller
  |
  v
Overall deadline
  |
  v
Rate limit / bulkhead
  |
  v
Retry policy (budgeted)
  |
  v
Circuit breaker
  |
  v
Generated API -> HTTP transport -> Upstream
  |
  v
Map + domain validation
  |
  v
Optional fallback (business-approved)
~~~

Đây là sơ đồ minh họa, **không phải thứ tự bất biến** cho mọi hệ thống. Ví dụ đặt breaker ngoài hay trong retry thay đổi nó đếm từng attempt hay toàn operation; cần chọn chủ đích, đo metric và kiểm thử. Chức năng fallback phải biết phân biệt lỗi HTTP 401/403, contract violation và cancellation với lỗi availability.

## 19. Xử lý lỗi generated client không được làm mất semantics

HTTP client sinh ra có thể ném exception riêng hoặc trả response wrapper, tùy generator library. Trong domain, không nên expose trực tiếp các class như generated ApiException hoặc RestClientResponseException.

| Nguồn lỗi | Ví dụ | Error nội bộ đề xuất |
| --- | --- | --- |
| DNS, connect, reset | Không tới server | DependencyTransportFailure |
| Timeout | Không nhận response theo hạn | DependencyTimeout |
| HTTP 400/422 | Request contract sai | PartnerRequestRejected |
| HTTP 401/403 | Credential/scope tích hợp sai | PartnerAuthFailure |
| HTTP 404 | SKU không có | InventoryNotFound nếu contract nói vậy |
| HTTP 429 | Rate limited | PartnerRateLimited, kèm Retry-After đã parse |
| HTTP 502/503/504 | Upstream unavailable | PartnerUnavailable |
| JSON decode error | Body sai cấu trúc | PartnerDecodeFailure |
| Schema/domain violation | Quantity âm, missing required | PartnerContractException |
| Cancellation | Caller dừng | Propagate cancellation, không fallback bừa |

Một mã HTTP 200 vẫn có thể là **lỗi integration** nếu body không parse được hoặc vi phạm hợp đồng. Một HTTP 403 từ đối tác thường là vấn đề integration credential/scope, không nhất thiết có nghĩa end-user của ứng dụng bị từ chối.

### Đừng biến mọi lỗi thành “không có dữ liệu”

~~~java
// Sai: mất phân biệt lỗi transport, auth, contract và not-found.
try {
    return generatedApi.getInventoryBySku(sku);
} catch (Exception ignored) {
    return null;
}
~~~

Thay vào đó, error translator ở adapter nên có bảng mapping rõ ràng, dùng status/error code/retry hint phù hợp và giữ cause cho log an toàn. Tuyệt đối không đưa raw token, URL signed, body lỗi chứa PII hoặc stack trace từ partner ra public API.

## 20. Khi server thay contract: generate lại chưa phải đủ

Giả sử partner thêm trạng thái `RESERVED` vào enum:

~~~yaml
state:
  type: string
  enum:
    - IN_STOCK
    - OUT_OF_STOCK
    - BACKORDER
    - RESERVED
~~~

Generated enum có thể được cập nhật sau regeneration. Nhưng domain vẫn cần quyết định RESERVED có cho phép bán hay không. **Sinh code lại không thể tự đưa ra quyết định nghiệp vụ này.**

| Thay đổi contract | Mã sinh có thể đổi | Việc adapter phải xác minh |
| --- | --- | --- |
| Thêm field optional | DTO có thêm property | Không lộ field ra domain hoặc public API |
| Thêm enum value | Enum mới hoặc unknown fallback | Mapping an toàn, fail-closed nếu chưa hiểu |
| Đổi operationId | Tên method API đổi | Wrapper compile/test, cân nhắc tránh đổi tên không cần thiết |
| Đổi required/nullability | Constructor/annotation/type | Missing vs null và default semantics |
| Đổi number thành string | Codec/model type | Convert tường minh, validate range |
| Thay đơn vị tiền/đo | Generated type có thể không đổi | Mapping logic phải đổi theo semantics |
| Bỏ field | Model/method compile khác | Không tự default giá trị giả |
| Thay status 404 thành 200 với empty | Generated error path đổi | Kiểm tra business meaning |
| Thay pagination | Cursor/page model đổi | Không lặp vô hạn, kiểm tra completeness |
| Thay auth scheme | Generated auth helper đổi | Credential provider, scope, TLS config |

### Vấn đề nullability và PATCH

OpenAPI 3.0 dùng khái niệm `nullable` trên schema. Các generator/library có cách biểu diễn optional/nullable khác nhau: null, Optional, JsonNullable hoặc model wrapper. Với PATCH, phải phân biệt:

- Field **absent**: giữ nguyên.
- Field **explicit null**: xóa nếu contract cho phép.
- Field có giá trị: cập nhật.

Không tự tắt `openApiNullable` hay thay JsonNullable bằng String vì muốn code đơn giản hơn trước khi kiểm tra nghĩa của payload. Với OAS 3.1, semantics schema theo JSON Schema có khác biệt; cần kiểm tra mức hỗ trợ **của generator version đã pin**, không chỉ OAS specification.

### oneOf, anyOf, allOf và discriminator

Các schema composition dễ tạo output bất ngờ:

- `oneOf` yêu cầu đúng một schema hợp lệ theo ngữ nghĩa của JSON Schema.
- `anyOf` cho phép một hoặc nhiều schema hợp lệ.
- `allOf` yêu cầu dữ liệu thỏa tất cả schema.
- `discriminator` hướng dẫn chọn subtype nhưng không thay thế mọi ràng buộc validation.

Code sinh có thể xử lý subtype theo nhiều chiến lược, tùy library và config. Cần test các trường hợp ambiguous, unknown discriminator, missing required và nested composition; không bật option bỏ validation chỉ để tăng tốc nếu contract đòi hỏi chính xác.

## 21. DTO generated không thay thế domain model

Một cách tổ chức bền vững:

~~~text
partner OpenAPI
      |
      v
generated InventoryResponse (wire contract)
      |
      v
PartnerInventoryMapper (validation + semantic conversion)
      |
      v
StockSnapshot (domain)
      |
      v
Application service
      |
      v
StockSummaryResponse (public API DTO)
~~~

**Không trả generated DTO trực tiếp từ controller** nếu public API của ứng dụng cần version độc lập. Nếu làm vậy, khi partner thêm field hoặc đổi enum, public API có thể thay đổi không chủ đích. Tương tự, không gắn @Entity/JPA annotation vào generated model để dùng làm persistence state.

Khi một dự án chỉ là thin proxy và cố ý công khai đúng contract đối tác, có thể chọn tái sử dụng generated model làm inbound response với rủi ro coupling được chấp nhận. Quyết định phải có owner và test backward compatibility, không phải mặc định.

## 22. Contract testing theo cả chiều schema và runtime

Validate spec là cần nhưng chưa đủ. Một client generated phải được kiểm thử ở nhiều tầng:

| Tầng kiểm thử | Mục tiêu | Ví dụ |
| --- | --- | --- |
| **Spec lint/validate** | Hợp đồng có cấu trúc chuẩn | operationId duy nhất, schema/ref hợp lệ |
| **Generation test** | Code sinh được từ input đã pin | CLI/Gradle task tạo đúng package |
| **Compile test** | Mã generated hợp với runtime/dependencies | Java + Spring + Jackson |
| **Serialization test** | Request/response codec đúng JSON | snake_case, enum, date-time, null |
| **Mock HTTP server** | URI, headers, method, status, body | 200, 404, 429/Retry-After, 503 |
| **Mapper unit test** | Generated DTO -> domain đúng | Missing field, unknown enum |
| **Provider contract test** | Spec phản ánh server thật | Test environment và contract fixtures |
| **Resilience integration test** | Timeout, retry, breaker, cancellation | Slow body, connection reset, 503 |
| **Security integration test** | Auth/TLS/proxy đúng | 401/403, SAN mismatch, expired cert |
| **Upgrade compatibility test** | Mã generated version mới không phá adapter | Compiler + behavior + diff |

### Mock server: những điều cần xác nhận

~~~text
GET /v1/inventory/SKU-817
Accept: application/json
Authorization: Bearer <redacted>

Response: HTTP 200 + InventoryResponse
Expected:
- Path sku được URI-encode đúng
- Header auth xuất hiện đúng một lần
- JSON decode thành generated DTO
- Mapper tạo StockSnapshot chính xác
~~~

Không log raw Bearer token trong test report. Với error cases, phải kiểm tra **HTTP body được tiêu thụ/đóng đúng**, không rò connection và không retry sau cancellation.

### Ma trận kiểm thử nên có

| Trường hợp | Kỳ vọng |
| --- | --- |
| Response 200 với required fields | Map domain thành công |
| Required field missing/null | Contract error hoặc decode error theo config |
| Field unknown mới | Không làm lệch business semantics |
| Enum unknown | Không mặc định AVAILABLE |
| OffsetDateTime sai định dạng | Decode/contract error |
| HTTP 404 | Not-found theo hợp đồng đã thống nhất |
| HTTP 429 có Retry-After | Rate-limit policy tôn trọng deadline |
| HTTP 503 và GET | Retry có giới hạn hoặc fallback đã phê duyệt |
| HTTP 401/403 | Không retry vô hạn, không leak token |
| Connection reset/slow body | Release body và đóng/hủy đúng |
| mTLS client cert sai | TLS handshake fail, không disable verification |
| Redirect cross-origin | Không chuyển Authorization ra host lạ |
| Pagination lặp cursor | Stop và báo lỗi thay vì lặp vô hạn |
| POST mutation timeout | Không tự retry nếu thiếu idempotency |
| Generator version upgrade | Adapter compile và behavior không regression |

## 23. CI kiểm tra tái sinh và generation drift

Hai chiến lược quản lý output phổ biến:

### A. Không commit generated sources

CI thực hiện:

1. Validate/lint spec.
2. Generate bằng generator version và config đã pin.
3. Compile generated sources.
4. Chạy tests của codec, adapter, HTTP contract và resilience.
5. Package ứng dụng/SDK.

Ưu điểm: repo gọn, không phải review hàng ngàn dòng output. Nhược điểm: build phụ thuộc generator runtime hoặc artifact cache, và việc điều tra diff giữa versions cần tạo lại output trong môi trường chuẩn.

### B. Commit generated sources

CI thực hiện:

1. Sinh lại vào thư mục **sạch** với cùng input/toolchain.
2. So sánh output mới với output được commit.
3. Fail nếu có drift không được review.
4. Compile/test như bình thường.

Ưu điểm: reviewer nhìn thấy các thay đổi output. Nhược điểm: PR có thể rất lớn, merge conflict cao và dễ sửa tay generated code nếu không có rule.

### Một flow CI tham khảo

~~~text
Checkout
  |
  v
Pin JDK + OpenAPI Generator
  |
  v
Validate + lint OpenAPI spec
  |
  v
Clean generated output
  |
  v
Generate from spec + config + template
  |
  v
Compare drift (nếu commit output)
  |
  v
Compile + unit tests + mock HTTP tests
  |
  v
Dependency/security checks
  |
  v
Publish artifact (khi mọi gate PASS)
~~~

### Determinism cần kiểm soát điều gì?

- Generator/plugin **exact version**, không dùng dynamic latest.
- Input spec và mọi file `$ref` được version control hoặc pin bằng digest.
- Custom template cùng version nguồn đã được review.
- Config options cùng môi trường.
- Runtime Java/Gradle/Maven và dependencies không trôi ngoài kiểm soát.
- Dữ liệu có thời gian hoặc địa chỉ build không làm đổi output tùy tiện.
- Sinh trong output directory mới, không phụ thuộc file cũ bị ignore.
- So sánh **nội dung** thay vì chỉ kiểm tra có file tồn tại.

`hideGenerationTimestamp=true` giúp giảm một nguyên nhân diff, **không đủ** để bảo đảm byte-for-byte reproducibility. Nếu có path, ordering, template condition hoặc dependency thay đổi, output vẫn có thể khác.

## 24. Nâng version generator theo một quy trình có kiểm soát

Quy trình:

1. Tạo nhánh cập nhật generator, giữ spec/config đã pin.
2. Đọc release notes và những breaking changes của library Java đã chọn.
3. Sinh **cùng spec** bằng version cũ và version mới ở hai output riêng.
4. Diff generated API class, model, auth helper, imports, dependencies và templates.
5. Kiểm tra changes liên quan Java, Jakarta, Jackson, nullable, enum và oneOf.
6. Rebase hoặc so sánh custom template với template gốc mới.
7. Chạy compile, serialization, mapper, contract, TLS và resilience tests.
8. Xác minh kết quả request thật trên staging/provider sandbox nếu có.
9. Review risk và rollout theo dependency; có phương án rollback generator/artifact.

### Những dấu hiệu phải dừng upgrade

- DTO bất ngờ đổi Integer sang int làm mất thông tin missing/null.
- String enum có unknown fallback nhưng mapper chưa kiểm tra.
- Generated method đổi đồng bộ sang Mono hoặc ngược lại.
- Serialization đổi giữa Gson/Jackson hoặc Jackson major version.
- Jakarta/Javax import không tương thích Spring runtime.
- Tính năng TLS/proxy/custom connector cũ không còn được áp dụng.
- Operation 4xx/5xx giờ trả null thay vì exception theo giả định của adapter.
- Generated upload/download route bắt đầu buffer toàn bộ body.

Nếu những điểm trên chưa được giải quyết, không merge chỉ vì code generate thành công.

## 25. Khi nào không nên generate toàn bộ client?

Code generation hữu ích nhất khi schema đủ rõ và cập nhật thường xuyên. Có những trường hợp nên chọn HTTP client viết tay hoặc generated DTO kết hợp transport riêng:

| Tình huống | Hướng xử lý |
| --- | --- |
| API chỉ có một GET nhỏ, schema ổn định | RestClient/JDK HttpClient viết tay có thể đơn giản hơn |
| OpenAPI spec thiếu hoặc sai nghiêm trọng | Làm rõ contract trước; sinh từ spec sai sẽ nhân bản lỗi |
| Streaming/SSE/multipart phức tạp mà library không hỗ trợ đủ | Viết adapter transport chuyên biệt, giữ schema/DTO nếu hữu ích |
| Protocol có chữ ký HTTP custom per request | Wrapper hoặc transport tùy chỉnh, kiểm tra canonicalization |
| Hợp đồng có nhiều vendor extension riêng | Đánh giá chi phí bảo trì generator/template |
| SDK công bố rộng cho nhiều hệ | Chọn generators/runtime phù hợp từng platform, thêm contract tests |
| Chỉ cần vài schema type | Có thể sinh models chọn lọc nếu vẫn compile và version được quản lý |

**Không ép mọi integration dùng code generation.** Mục tiêu là giảm tổng chi phí và rủi ro thay đổi, không phải tối đa hóa số dòng generated code.

## 26. Bài tập thực hành

**Tình huống:** Partner Inventory API xuất bản phiên bản 1.1:

- Thêm optional `warehouse_zone`.
- Thêm enum `RESERVED` vào `state`.
- Response 429 có Retry-After 30 giây.
- Response 200 đôi khi thiếu `observed_at` do lỗi phía server.
- Công ty dùng Spring Boot 3, Java 17 và phải gọi qua proxy doanh nghiệp.

**Yêu cầu:**

1. Xác định phần nào phải thay trong spec, config, generated output, adapter và application/domain.
2. Đề xuất cấu hình generator Java phù hợp và cách pin version.
3. Thiết kế behavior khi gặp RESERVED và observed_at missing.
4. Đề xuất policy retry cho 429 khi caller chỉ còn deadline 5 giây.
5. Nêu cách gắn proxy/TLS và token provider mà không sửa code generated.
6. Thiết kế test matrix ít nhất tám tình huống.
7. Phác thảo CI gate bảo đảm tái sinh không làm thay đổi output âm thầm.

**Hướng giải:**

- Cập nhật spec nếu nó phản ánh response server thật; giữ operationId để tránh đổi method không cần thiết.
- Pin một version OpenAPI Generator đã kiểm chứng, chọn `java` + `restclient`, package generated riêng, không dùng direct edit.
- warehouse_zone là field optional không nhất thiết thay domain nếu không có nghiệp vụ sử dụng.
- RESERVED phải được domain/mapper hiểu rõ; nếu chưa có quy tắc, từ chối hoặc map UNKNOWN theo policy an toàn, **không map thành IN_STOCK**.
- observed_at missing là contract violation; không tự lấy Instant.now() vì sẽ tạo timestamp giả.
- Retry-After 30 giây lớn hơn deadline còn 5 giây nên không retry request đó; báo rate-limit hoặc fallback **chỉ khi** snapshot đủ mới và được phép.
- Proxy, CA/mTLS và token provider cấu hình ở HTTP transport/ApiClient wiring, phân biệt secret production và sandbox.
- CI dùng spec validate, deterministic generation, compile, contract tests, unknown enum/required-null tests, HTTP 429/503 và TLS/proxy tests.

## 27. Các sai lầm thường gặp

| Sai lầm | Hậu quả | Khuyến nghị |
| --- | --- | --- |
| Sửa trực tiếp generated ApiClient | Mất bản sửa khi sinh lại | Dùng wrapper hoặc config/template có version |
| Không pin generator version | Diff khó giải thích, dependency bất ngờ | Pin exact version |
| Để DTO generated vào domain | Coupling mọi nơi với partner schema | Adapter + mapper |
| Chỉ validate spec, không test server | Spec sai vẫn sinh code hợp lệ | Contract tests với provider |
| Cho unknown enum thành available | Ra quyết định sai | Validate/fail-closed theo nghiệp vụ |
| Tắt validation/TLS để client chạy được | Tạo rủi ro bảo mật | Sửa contract/CA/certificate |
| Dùng ignore file để giữ code sửa tay | Drift bị che và code cũ | Không chỉnh generated, kiểm tra output sạch |
| Custom toàn bộ template tree | Upgrade quá khó | Chỉ override file nhỏ cần thiết |
| Retry mọi generated method | Nhân đôi mutation | Policy idempotency/retry budget |
| Tin mọi client generated giống nhau | Config sai transport | Kiểm tra library/runtime thật |
| Thay provider spec mà không review | Breaking change qua tên field/method | Diff + compile + tests |
| Sinh thẳng vào source code viết tay | Ghi đè, lỗi ownership | Generated directory riêng |
| Expose generated exception ra public API | Rò chi tiết đối tác | Error translator |
| Body file lớn bị buffer toàn bộ | OOM/connection pressure | Stream/size limit + tests |
| Không đóng HTTP response khi lỗi | Rò connection/body | Test cleanup và cancellation |

## 28. Checklist production

- [ ] Bản OpenAPI spec có version/owner, đã validate và đối chiếu với provider.
- [ ] Generator/plugin/CLI pin exact version; config, template và mọi `$ref` đều được quản lý.
- [ ] Đã chọn Java library theo kiến trúc JDK/RestClient/WebClient thực tế.
- [ ] Code generated ở package và source directory riêng, không bị sửa trực tiếp.
- [ ] Domain/application port không import generated API/DTO/exception.
- [ ] Mapper kiểm tra required, null, identifier, enum, date-time, units và business invariants.
- [ ] Nullability, JsonNullable, oneOf/allOf và unknown enum được test theo contract.
- [ ] API auth, token refresh, TLS/mTLS, proxy và base URL được cấu hình bên ngoài generated files.
- [ ] Không có trust-all hook được dùng trong production.
- [ ] Connect/response/overall deadline, retry, jitter, Retry-After và circuit breaker có chính sách rõ.
- [ ] HTTP 4xx/5xx, transport, decode, contract error và cancellation được phân loại.
- [ ] Không retry operation có side effect nếu không có bảo đảm idempotency.
- [ ] Response lớn/upload/stream được kiểm soát memory, body cleanup và resource lifecycle.
- [ ] CI có validate/lint, clean generation, drift check, compile và tests.
- [ ] Khi upgrade generator có diff review, template review, compatibility tests và rollback.
- [ ] Logs/metrics dùng endpoint template và error category, không lộ token hoặc PII.

## 29. Câu hỏi tự kiểm tra

1. OpenAPI document và generated client khác vai trò thế nào?
2. Vì sao cần pin generator version ngoài việc pin spec?
3. `restclient` và `webclient` khác nhau gì về runtime?
4. Khi nào nên sửa spec thay vì viết custom template?
5. Tại sao không chỉnh tay generated ApiClient để thêm timeout?
6. `.openapi-generator-ignore` có phải cơ chế giữ code tùy chỉnh không?
7. Nếu generator thêm một giá trị enum unknown, domain có thể mặc định coi là available không?
8. Tại sao schema `required` không thay thế domain validation?
9. API client sinh ra có tự refresh OAuth token không?
10. Nếu GET 429 Retry-After 60 giây và deadline 2 giây, có nên retry ngay không?
11. Vì sao adapter phải dịch generated exception thành error nội bộ?
12. Vì sao generated DTO không nên làm JPA entity?
13. CI cần làm gì để phát hiện drift nếu commit generated sources?
14. Khi nâng generator từ version A lên B, cần so sánh những nhóm thay đổi nào?
15. Vì sao một endpoint streaming có thể cần transport viết tay dù OpenAPI hợp lệ?
16. Nếu spec có oneOf phức tạp, điều gì cần được kiểm thử thêm?
17. Nên xử lý missing timestamp thế nào khi nghiệp vụ yêu cầu freshness?
18. Có thể dùng selective generation làm cơ chế chặn user gọi endpoint khác không?

**Đáp án gợi ý:** (1) Spec mô tả hợp đồng; generated client hiện thực một phần gọi/codec theo runtime. (2) Version generator thay output/codecs/dependencies. (3) RestClient là đồng bộ còn WebClient phù hợp reactive. (4) Khi spec sai/thiếu semantics thực tế. (5) Sinh lại sẽ ghi đè và khó review. (6) Không; nó chỉ điều khiển file generator ghi. (7) Không. (8) Không kiểm tra quan hệ cross-field/semantics. (9) Không tự bảo đảm; cần provider/hook cấu hình. (10) Không; không đủ deadline. (11) Tránh coupling/leak error đối tác. (12) Entity có persistence lifecycle/schema độc lập. (13) Generate trong môi trường sạch rồi diff/fail nếu thay đổi ngoài review. (14) API signatures, types, nullable, deps, auth, transports/templates. (15) Generator/library có thể buffer toàn body hoặc không hỗ trợ backpressure. (16) Unknown subtype, ambiguous validation/discriminator. (17) Contract violation, không tự lấy now. (18) Không; quyền do server và policy đảm nhiệm.

## Tài liệu tham khảo

- [OpenAPI Specification](https://spec.openapis.org/oas/latest.html): định nghĩa hợp đồng, operation, schema và security scheme.
- [OpenAPI Generator — Java Generator](https://openapi-generator.tech/docs/generators/java/): supported Java libraries và config options.
- [OpenAPI Generator — Configuration](https://openapi-generator.tech/docs/configuration/): phân biệt generator config, additional properties, global properties và tool-specific options.
- [OpenAPI Generator — CLI Usage](https://openapi-generator.tech/docs/usage/): generate, validate, template, type/import mappings và config-help.
- [OpenAPI Generator — Gradle/Maven Plugins](https://openapi-generator.tech/docs/plugins/): cách tích hợp generation trong build.
- [OpenAPI Generator — Templating](https://openapi-generator.tech/docs/templating/): override Mustache template và cấu hình thư mục template.
- [OpenAPI Generator — Customization](https://openapi-generator.tech/docs/customization/): user-defined templates, hỗ trợ file riêng và ignore mechanism.
- [Spring Framework — REST Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html): RestClient/WebClient và HTTP message conversion.
- [Spring Framework — WebClient](https://docs.spring.io/spring-framework/reference/web/webflux-webclient.html): response/codec, non-blocking pipeline và error handling.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): status code, idempotency và Retry-After.

**Ghi nhớ:** Client sinh từ OpenAPI giúp giảm boilerplate và bám schema, nhưng chỉ an toàn khi **spec + generator version + config + templates + build toolchain** được quản lý cùng nhau. Mọi logic nghiệp vụ, authentication lifecycle, TLS/proxy, timeout, retry, mapping và error policy cần có owner rõ ở adapter/transport. **Không sửa tay generated code, không cho generated DTO rò vào domain và không coi generate thành công là đã kiểm chứng hợp đồng thực tế.**

