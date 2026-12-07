# Ảnh hưởng của framework, reflection và mã sinh đến kết quả phân tích

**SAST (Static Application Security Testing)** tìm điểm yếu bằng cách phân tích mã hoặc biểu diễn trung gian **mà không cần gửi request đến ứng dụng đang chạy**. Tuy nhiên, kết quả SAST phụ thuộc rất lớn vào việc công cụ hiểu ngôn ngữ, thư viện, framework và cách chương trình thực sự được lắp ghép khi chạy. Một đoạn mã nhìn có vẻ an toàn vì không trực tiếp gọi hàm nguy hiểm vẫn có thể xử lý dữ liệu không tin cậy thông qua framework; ngược lại, một lời gọi trông đáng ngờ có thể đã được bảo vệ bởi cơ chế framework mà công cụ chưa nhận ra.

Bài thuộc chương **Cơ chế SAST** của module **DEVSECOPS_SAST_DAST**. Sau bài học, người học có thể giải thích vì sao **framework**, **reflection** và **mã sinh (generated code)** làm thay đổi phạm vi nhìn thấy của Semgrep, CodeQL và các bộ phân tích tĩnh; xác minh các cảnh báo chưa rõ; giảm false positive/false negative; và phối hợp DAST bằng OWASP ZAP hoặc API test trên môi trường được phép để đối chiếu hành vi thực tế.

## 1. Vì sao cùng một mã có thể cho kết quả SAST khác nhau?

Một số bộ phân tích dựa chủ yếu trên **mẫu cú pháp**; một số còn mô hình hóa **luồng điều khiển (control flow)** và **luồng dữ liệu (dataflow/taint)** liên hàm. Độ chính xác không chỉ do thuật toán mà còn do **mô hình framework và thư viện** mà công cụ biết.

| Khái niệm | Công cụ tìm hiểu điều gì? | Ví dụ ảnh hưởng |
|---|---|---|
| **AST (Abstract Syntax Tree)** | Cấu trúc câu lệnh, biểu thức, annotation, lời gọi hàm | Nhìn thấy phép nối chuỗi vào SQL nhưng chưa chắc biết chuỗi đến từ request |
| **CFG (Control-Flow Graph)** | Các nhánh, vòng lặp, điều kiện và đường đi thực thi có thể xảy ra | Một câu lệnh nguy hiểm nằm sau điều kiện kiểm tra quyền hoặc chỉ ở nhánh không thể đến |
| **Call graph** | Hàm/method nào có thể gọi hàm/method khác | Framework tự gọi handler hoặc reflection khiến cạnh gọi hàm không xuất hiện tường minh |
| **Dataflow / taint analysis** | Giá trị từ *source* đi qua các phép biến đổi đến *sink* nào | Tham số HTTP đi tới truy vấn SQL qua service và repository |
| **Framework/library model** | Ý nghĩa đặc biệt của annotation, callback, API, sanitizer và lời gọi gián tiếp | `@RequestParam` là nguồn dữ liệu HTTP; API query tham số hóa không giống nối chuỗi |
| **Build/extraction context** | Mã và thông tin kiểu đã có lúc phân tích | Lombok, Java annotation processor, generated source hoặc dependency chưa có làm kết quả thay đổi |

Phân tích tĩnh thường đưa ra **xấp xỉ** hành vi có thể xảy ra. Xấp xỉ rộng có thể tạo cảnh báo sai; xấp xỉ hẹp có thể bỏ sót đường đi. **Không có cảnh báo** không đồng nghĩa **không có lỗ hổng**, nhất là khi quá trình trích xuất mã hoặc mô hình framework chưa đầy đủ.

### 1.1. Mô hình source → propagation → sanitizer → sink

Một kết quả phân tích taint điển hình:

```mermaid
flowchart LR
    A["Source\nHTTP input"] --> B["Propagation\nController → Service"]
    B --> C{"Sanitizer / guard\ncó được công cụ hiểu?"}
    C -->|"Không hoặc chưa biết"| D["Sink\nSQL / command / template"]
    C -->|"Có kiểm soát phù hợp"| E["Đường đi được đánh giá an toàn"]
    D --> F["SAST alert\ncần xác minh"]
```

- **Source:** nơi dữ liệu không tin cậy đi vào chương trình: path variable, query parameter, request body, header, message, file upload.
- **Propagation:** gán biến, gọi hàm, truyền đối tượng, serialization, wrapper, stream, mapper.
- **Sink:** thao tác nhạy cảm: SQL động, câu lệnh hệ điều hành, render HTML không escape, truy cập file, tạo đường dẫn, gọi API nhạy cảm.
- **Sanitizer hoặc guard:** cơ chế phù hợp với loại rủi ro, như query tham số hóa, encoding đúng ngữ cảnh, kiểm tra quyền dựa trên resource. **Validation kiểu dữ liệu không tự động là sanitizer cho mọi sink.**

SAST cần hiểu đúng cả **giá trị** và **ngữ nghĩa** của lời gọi. Chẳng hạn, cùng chứa chuỗi SQL nhưng `jdbcTemplate.queryForList(sql)` với chuỗi đã ghép trực tiếp từ request khác đáng kể với truy vấn dùng placeholder và tham số. Công cụ nào không hiểu overload/API này có thể gắn cờ sai hoặc bỏ sót.

## 2. Framework ảnh hưởng thế nào đến kết quả phân tích?

Framework hiện đại thường dựa trên **inversion of control (IoC)**: ứng dụng khai báo controller, service, repository và annotation; framework quyết định khi nào gọi code và gắn dependency như thế nào. Nhiều luồng thực thi **không xuất hiện bằng một lời gọi hàm trực tiếp** trong mã của ứng dụng.

### 2.1. Routing và binding đầu vào

Xem một controller Spring Boot (ví dụ học tập):

```java
@RestController
@RequestMapping("/accounts")
class AccountController {
    private final AccountService service;

    AccountController(AccountService service) {
        this.service = service;
    }

    @GetMapping("/search")
    List<Map<String, Object>> search(@RequestParam String username) {
        return service.searchByUsername(username);
    }
}
```

Không có lời gọi tường minh nào như `main() → search()`. **Spring MVC** đăng ký handler dựa vào `@RestController`, `@GetMapping` và gán `@RequestParam` từ HTTP query vào `username` khi xử lý request.

Công cụ phân tích hiểu framework có thể mô hình hóa tham số đó là **source HTTP**. Công cụ chỉ tìm `request.getParameter(...)` sẽ **bỏ sót** dữ liệu không tin cậy vì ở đây không tồn tại lời gọi như vậy trong source của ứng dụng.

Tương tự:

- Trong Spring, `@PathVariable`, `@RequestBody`, `@RequestHeader` hoặc DTO binding có thể mang dữ liệu do client cung cấp.
- Trong Express, giá trị thường đi qua `req.params`, `req.query`, `req.body` và middleware.
- Trong Django, Flask hay FastAPI, giá trị có thể đến qua route decorator, dependency injection và tham số handler.
- Trong GraphQL, nguồn dữ liệu có thể là arguments/variables đi qua resolver thay vì URL theo kiểu REST.

**Tác động:** nếu mô hình source không biết cách binding của framework, kết quả dễ xuất hiện **false negative**; nếu đánh dấu mọi parameter là không tin cậy mà không xét nguồn thực tế, có thể tăng cảnh báo sai.

### 2.2. Luồng qua service, interface và dependency injection

Giả sử service gọi repository theo interface:

```java
interface AccountRepository {
    List<Map<String, Object>> findByUsername(String username);
}

@Service
class AccountService {
    private final AccountRepository repository;

    AccountService(AccountRepository repository) {
        this.repository = repository;
    }

    List<Map<String, Object>> searchByUsername(String username) {
        return repository.findByUsername(username);
    }
}
```

Ở runtime, Spring có thể chọn implementation theo cấu hình bean, profile và điều kiện. Một call graph chỉ nhìn code tĩnh có thể biết lời gọi tới **interface**, nhưng chưa chắc kết nối được tới implementation cụ thể. Nếu đường dữ liệu từ controller đến sink ở implementation không được nối, SAST có thể bỏ sót.

Một cách xử lý là cung cấp **đầy đủ mã trong phạm vi**, dependency cần thiết và mô hình dispatch phù hợp; trong các tình huống khó, viết test tích hợp hoặc kiểm tra động để xác minh việc implementation nào thực sự được sử dụng.

### 2.3. Khung bảo mật đặt kiểm soát bên ngoài controller

Hãy xét:

```java
@GetMapping("/reports/{id}")
Report getReport(@PathVariable String id) {
    return reportService.load(id);
}
```

Đoạn mã không hiển thị kiểm tra quyền. Điều này **chưa đủ** để kết luận có Broken Access Control, vì kiểm soát có thể nằm trong:

- Spring Security filter chain hoặc method security `@PreAuthorize`.
- Service/domain authorization, policy engine hoặc gateway.
- Ràng buộc sở hữu trong repository hoặc Row-Level Security (RLS) của database.

Nhưng cũng **không được tự mặc định** những cơ chế ấy đã được bật và bao phủ mọi đường đi. Ví dụ, một annotation bảo vệ method có thể không hoạt động như dự kiến nếu cấu hình method security sai, nếu invocation đi qua đường không được proxy chặn hoặc nếu endpoint khác bỏ qua kiểm tra.

Để xác minh, cần truy vết từ **route thực tế → kiểm soát quyền → service → truy vấn dữ liệu**, rồi thử bằng các danh tính có quyền khác nhau trên staging. SAST hỗ trợ khoanh vùng; DAST/API test cho bằng chứng về hành vi khi chạy.

### 2.4. Framework tự escape hoặc tự tham số hóa

Hãy phân biệt **API an toàn theo ngữ nghĩa** với **chuỗi trông an toàn**.

Ví dụ dễ gặp SQL injection:

```java
// Không an toàn: dữ liệu request thay đổi nội dung câu SQL.
List<Map<String, Object>> searchUnsafe(String username) {
    String sql = "SELECT * FROM accounts WHERE username = '" + username + "'";
    return jdbcTemplate.queryForList(sql);
}
```

Ví dụ dùng truy vấn tham số hóa:

```java
// Với Spring JdbcTemplate, dữ liệu được truyền thành bind parameter.
List<Map<String, Object>> searchSafer(String username) {
    return jdbcTemplate.queryForList(
        "SELECT * FROM accounts WHERE username = ?",
        username
    );
}
```

Cần kiểm tra **cách API thực thi query**: có dùng bind parameter thật không, placeholder có đúng loại driver không, có nối chuỗi ở lớp khác trước khi gọi không? Với ORM, các truy vấn được sinh qua API an toàn thường tham số hóa giá trị; tuy vậy, **raw query**, dynamic HQL/JPQL hoặc biểu thức được nối chuỗi không an toàn vẫn có thể tạo injection.

Một ví dụ khác là template engine:

| Ngữ cảnh | Hành vi điển hình | Điều cần xem |
|---|---|---|
| Thymeleaf `th:text` | Nội dung thường được escape như văn bản | Đúng template context, không bị đổi sang raw output |
| Thymeleaf `th:utext` | Xuất HTML không escape | Dữ liệu đầu vào có được xử lý/sanitize phù hợp không |
| ORM query builder | Thường ràng buộc giá trị qua tham số | Có dùng raw SQL/fragment động hoặc tên cột từ client không |
| Jackson/DTO binding | Tạo object từ request JSON | Có mass assignment vào field nhạy cảm hoặc thiếu validation/authorization không |

**Sanitize theo ngữ cảnh:** HTML encoding không phải cách khử SQL injection; query tham số hóa không giải quyết XSS; lọc chữ số trong một trường không thay thế kiểm tra quyền truy cập đối tượng.

### 2.5. Middleware, interceptor và các nhánh có điều kiện

Framework có thể bổ sung middleware kiểm tra token, giới hạn request, chuẩn hóa dữ liệu hoặc chuyển đổi response. Điều này ảnh hưởng cả hai hướng:

- **False positive:** SAST thấy đường dữ liệu trực tiếp tới thao tác nhạy cảm nhưng không hiểu một guard phù hợp đang bảo vệ toàn bộ đường đi.
- **False negative:** công cụ giả định middleware luôn chạy; thực tế có route ngoại lệ, profile khác, cấu hình tắt, đường gọi nội bộ hoặc API không đi qua interceptor đó.

Đừng đóng cảnh báo chỉ bằng câu “đã có middleware”. Cần xác minh middleware có **thực sự được gắn lên đúng route trong cấu hình runtime** và cơ chế bảo vệ có tương ứng với điểm yếu được báo hay không.

## 3. Reflection và lời gọi động làm SAST khó xác định đường thực thi

**Reflection** cho phép chương trình tra cứu loại, method hoặc thuộc tính rồi gọi chúng tại runtime. Trong Java có `Class.forName`, `Method.invoke` hoặc proxy động; trong JavaScript/Python, hành vi tương tự có thể phát sinh từ property lookup động, `getattr`, dynamic import và plugin registry.

### 3.1. Lời gọi trực tiếp và lời gọi reflection

So sánh:

```java
// Đích gọi được thể hiện trực tiếp trong source.
processor.process(input);
```

với:

```java
// Đích gọi phụ thuộc tên class được quyết định ở runtime.
Class<?> type = Class.forName(className);
Object instance = type.getDeclaredConstructor().newInstance();
Method method = type.getMethod("process", String.class);
method.invoke(instance, input);
```

Ở ví dụ thứ hai, công cụ cần biết **giá trị có thể có của `className`** và lớp được nạp để tạo cạnh vào call graph. Nếu `className` đến từ cấu hình, container hoặc input bên ngoài, số đích gọi khả dĩ có thể rất lớn hoặc không xác định được.

Từ góc nhìn bảo mật, nếu tên class/method lấy trực tiếp từ request mà không có allowlist, đây còn là **điểm cần đánh giá rủi ro thiết kế riêng**. Không kết luận mọi reflection đều nguy hiểm: reflection là cơ chế được framework và nhiều thư viện dùng hợp pháp.

### 3.2. Reflection gây ra hai loại sai lệch

**Bỏ sót (false negative):** đường dữ liệu từ HTTP đến sink nằm trong một method chỉ được gọi qua reflection, nhưng call graph không thêm cạnh gọi đó. Bộ phân tích có thể không phát hiện đường source → sink.

**Cảnh báo sai (false positive):** công cụ xấp xỉ rằng một lời gọi reflection có thể tới rất nhiều method, trong đó có method nguy hiểm, dù cấu hình và allowlist runtime thực tế chỉ cho phép vài implementation an toàn.

Vì vậy, đọc alert reflection cần phân biệt **đích gọi thực tế đã biết** với **đích gọi chỉ là khả năng do xấp xỉ phân tích**.

### 3.3. Giới hạn reflection bằng registry tường minh

Một cách tăng tính dễ kiểm soát:

```java
interface ReportHandler {
    Report run(String reportId);
}

// Registry được ứng dụng cấu hình; chỉ chứa handler đã duyệt.
Map<String, ReportHandler> handlers = Map.of(
    "summary", summaryHandler,
    "detail", detailHandler
);

ReportHandler chosen = handlers.get(requestedType);
if (chosen == null) {
    throw new IllegalArgumentException("Unsupported report type");
}

Report report = chosen.run(reportId);
```

Ví dụ trên mô tả **allowlist handler**, loại bỏ việc tạo class tùy ý từ giá trị client. Kiểm soát quyền và phân loại dữ liệu vẫn cần được thực hiện ở handler/service tương ứng. Việc có registry giúp người review theo dõi đích gọi và thường giúp công cụ phân tích dễ hiểu hơn, nhưng **không bảo đảm** mọi phiên bản công cụ sẽ suy ra đủ luồng khi làm việc qua interface.

### 3.4. Dynamic dispatch không chỉ là reflection

| Cơ chế | Ví dụ | Rủi ro đối với độ bao phủ SAST |
|---|---|---|
| Reflection / proxy | `Method.invoke`, `Proxy.newProxyInstance` | Khó xác định method thật tại runtime |
| Plugin / service loader | `ServiceLoader` hoặc nạp plugin từ cấu hình | Implementation phụ thuộc artifact và environment |
| Dependency injection | Bean theo profile/condition | Phân tích source có thể không biết bean nào được chọn |
| Event/callback | Message handler, event subscriber | Luồng gọi gián tiếp qua framework |
| Dynamic import | Import module theo cấu hình/runtime | Mã được tải có thể nằm ngoài tập source ban đầu |
| Template/route generation | Route khai báo bằng DSL/config | Entry point không hiện thành hàm được gọi trực tiếp |

Một chương trình dùng Spring AOP, interface proxy hay event bus vẫn có thể được SAST phân tích tốt nếu công cụ cung cấp mô hình phù hợp. **Không nên kết luận “có reflection thì SAST vô dụng”.** Kết luận đúng hơn là phải kiểm tra khả năng mô hình hóa và độ phủ cụ thể.

## 4. Mã sinh (generated code) làm thay đổi phạm vi quét

**Generated code** là mã được tạo ra từ annotation, schema, DSL, template hoặc bước build thay vì do người phát triển viết trực tiếp. Ví dụ:

- **Lombok:** sinh getter/setter, constructor, builder và một số method vào quá trình biên dịch Java.
- **MapStruct:** sinh implementation mapper theo annotation.
- **OpenAPI Generator:** sinh DTO, client SDK hoặc server stub.
- **Protocol Buffers/gRPC:** sinh class, serializer và client/server binding.
- **JPA/ORM, QueryDSL, jOOQ:** sinh hoặc xây dựng lớp truy vấn/ánh xạ theo schema hay metadata.
- **Framework route/code generation:** tạo file route, loader, API binding từ convention hoặc định nghĩa khai báo.

Mã sinh có thể **không tồn tại trong repository tại thời điểm scanner chạy**, chỉ xuất hiện trong `target/generated-sources` hoặc `build/generated` sau một bước build.

### 4.1. Scan trước và sau bước sinh mã

```mermaid
flowchart LR
    A["Source người viết\nannotations, templates, schema"] --> B["Code generation\nannotation processor / generator"]
    B --> C["Generated sources\nvà class/IR"]
    C --> D["Compile/build"]
    A --> E["SAST source scan trước build"]
    C --> F["SAST scan phạm vi source sau generation"]
    D --> G["Phân tích qua build/IR nếu công cụ hỗ trợ"]
    E --> H["Kết quả phụ thuộc phạm vi mã"]
    F --> H
    G --> H
```

Không có một thứ tự chung cho mọi công cụ:

- Scanner dựa trên file source có thể bỏ sót file **chưa sinh** nếu chạy trước build.
- Scanner chạy sau generation có thể đọc cả mã tự sinh, nhưng tạo thêm **nhiễu**, kết quả lặp lại hoặc cảnh báo ở nơi không nên sửa tay.
- Một quy trình CodeQL cho ngôn ngữ biên dịch có thể cần xây dựng database qua extractor/build để mô hình hóa chương trình. Khả năng quan sát annotation processor, lớp sinh ra và mã thư viện **phụ thuộc ngôn ngữ, cách build, extractor và cấu hình thực tế**; không nên mặc định công cụ luôn thấy mọi mã sinh.
- Một phần hành vi có thể chỉ được dựng khi chạy (runtime proxy, bytecode enhancement); chỉ quét file sau build cũng chưa chắc nắm đủ.

### 4.2. Ví dụ Lombok: source nhìn khác mã biên dịch

```java
import lombok.Data;

@Data
class UserProfile {
    private String displayName;
    private boolean admin;
}
```

Ở source, người đọc không thấy getter/setter; khi biên dịch với Lombok, các accessor có thể được sinh. Nếu một framework tự bind request body vào DTO và service dùng `profile.isAdmin()`, người review phải đánh giá **field nào có thể nhận dữ liệu từ client** và liệu việc cấp quyền có vô tình lấy từ object do client điều khiển không.

Điều cần nhớ: **mã sinh không tự gây ra mass assignment**. Rủi ro phát sinh khi ứng dụng cho phép client gán field đặc quyền mà không có lớp DTO riêng, allowlist field hoặc kiểm soát phía server. SAST hiểu Lombok/framework khác nhau sẽ có mức độ bao phủ khác nhau.

### 4.3. OpenAPI/GraphQL/gRPC: đường vào có thể nằm trong schema

Ví dụ một API được định nghĩa trong OpenAPI, sau đó generator tạo server stub. Handler thật do nhóm viết riêng hoặc override:

```text
openapi.yaml
    ↓ generator
generated interface/controller stub
    ↓ implementation / delegate
order-service.java
    ↓ repository
database
```

Nếu chỉ quét thư mục implementation mà bỏ qua mapping giữa **route** và **generated interface**, công cụ có thể khó xác định đâu là source nhận dữ liệu HTTP. Nếu chỉ quét generated controller mà thiếu implementation, có thể tìm được route nhưng không thấy sink. Cần xác định **cả định nghĩa API, file sinh và code thực thi nghiệp vụ** liên kết ra sao.

Tương tự, gRPC message nhận từ client là dữ liệu không tin cậy dù object được tạo bằng generated class; chỉ vì schema có kiểu dữ liệu chặt không có nghĩa đã đáp ứng authorization hoặc loại bỏ mọi rủi ro injection.

### 4.4. Có nên loại trừ mã sinh khỏi scan?

Không có một câu trả lời áp dụng cho mọi dự án.

| Quyết định | Lợi ích | Rủi ro |
|---|---|---|
| Quét cả generated code | Có cơ hội thấy đường thực thi và lỗi nằm trong artifact sinh | Cảnh báo trùng, độ nhiễu lớn, vị trí sửa không rõ, thời gian scan tăng |
| Loại trừ generated code khỏi rule pattern đơn giản | Bớt alert lặp và tập trung vào code người viết | Có thể bỏ sót sink/source chỉ xuất hiện trong file sinh |
| Quét implementation và schema, mô hình hóa generated API | Tập trung vào nơi người phát triển kiểm soát và vẫn hiểu route | Cần thiết lập model và kiểm tra rằng coverage không bị mất |
| Scan sau codegen/build theo chế độ phù hợp | Bao phủ mã phát sinh đã tồn tại | Tốn tài nguyên; một số generated runtime vẫn không hiện trong source |

**Đề xuất thực hành:** phân loại generated code bằng đường dẫn và nguồn tạo, phân biệt **không scan**, **không báo lỗi theo rule**, **được dùng làm ngữ cảnh phân tích**. Một cấu hình ignore file có thể khiến công cụ không thể dùng file đó làm ngữ cảnh source/sink, tùy cơ chế scanner. Trước khi loại trừ, đánh giá bằng một ca kiểm thử đã biết (*canary*) xem đường dữ liệu qua generated code còn được phát hiện không.

### 4.5. Điểm sửa thuộc về schema, template hay implementation?

Giả sử cảnh báo SAST chỉ vào file `target/generated-sources/.../OrderMapperImpl.java`. Không nên sửa file đó trực tiếp nếu lần build sau sẽ ghi đè. Cần xác định:

1. File sinh từ **template/schema/annotation nào**?
2. Dòng gây rủi ro xuất phát từ **input cấu hình** hay **logic implementation** của người phát triển?
3. Có thể sửa ở generator/template hoặc cấu hình mapping không?
4. Có cần nâng phiên bản generator/library hay thay API?
5. Sau sửa, **build lại mã sinh**, scan lại và xác minh runtime.

Lưu dấu vết tới **nguồn gốc sinh mã** trong ticket giúp người sửa không phải xử lý một file sẽ bị tái tạo ở lần build tiếp theo.

## 5. Các dạng sai lệch thường gặp khi kết hợp ba yếu tố

| Tình huống | Điều công cụ có thể báo | Sai lệch có thể xảy ra | Cách thu thập bằng chứng |
|---|---|---|---|
| `@RequestParam` qua service rồi tới SQL | Không thấy source hoặc sink | **False negative** do framework binding/dataflow thiếu model | Lần theo route, input, method/service và query |
| Spring Security filter bảo vệ endpoint | Cảnh báo thiếu authorization ở controller | **False positive** nếu filter thực sự bao phủ đúng route/policy | Kiểm tra security config và thử role trên staging |
| JPA/raw query dùng ghép chuỗi | Không báo do giả định ORM luôn an toàn | **False negative** | Xem API truy vấn cụ thể và cách bind tham số |
| Reflection chọn class theo config runtime | Một số path không được nối hoặc quá nhiều path | **False negative/false positive** | Xem registry, config, classpath và log/trace được phép |
| Lombok/MapStruct sinh method sau build | Không thấy setter/mapper hoặc alert trong generated file | **Coverage gap** hoặc nhiễu | Kiểm tra build, generated outputs và mapping source |
| OpenAPI generator sinh route/controller | Scan implementation không thấy HTTP entrypoint | **False negative** | Đối chiếu schema, generated stub và handler |
| Annotation guard có nhưng feature bị tắt | Công cụ giả định quyền được áp dụng | **False negative** | Xem runtime configuration và test authorization |
| Generated code thuộc dependency của bên thứ ba | Alert ở mã không sửa trực tiếp | Vị trí sửa và owner không rõ | Xác định package/version, nâng dependency hoặc xử lý tại integration |

**False positive** nghĩa là công cụ báo nghi ngờ nhưng sau xác minh không có vi phạm ở ngữ cảnh đang xét. **False negative** nghĩa là có vấn đề thực tế nhưng công cụ không phát hiện. Hai khái niệm này khác với **coverage gap** (chưa quét/không phân tích được thành phần), dù coverage gap có thể dẫn tới false negative.

## 6. Đọc một phát hiện SAST theo ngữ cảnh framework và mã sinh

Giả sử Semgrep hoặc CodeQL báo:

```text
Finding: Possible SQL injection
Source: AccountController.search(@RequestParam username)
Flow: AccountController → AccountService → AccountRepository
Sink: JdbcTemplate.queryForList(sql)
File: src/main/java/.../JdbcAccountRepository.java
Severity: High (theo rule)
Confidence: chưa được xác minh
```

Đây là **output minh họa**, không phải báo cáo nguyên dạng của một công cụ. Cách xử lý:

1. **Xác định scope:** scanner chạy trên commit nào, theo rule/query pack phiên bản nào, có build/codegen thành công không?
2. **Xem source:** `username` có thực sự được bind từ request không? Có dùng parameter trong route được framework tự điền không?
3. **Theo dõi propagation:** từ controller qua service/interface đến implementation nào? Có dynamic dispatch/reflection hoặc mapper làm mất đoạn flow không?
4. **Kiểm tra sink:** SQL có được xây bằng phép nối chuỗi hay dùng bind parameter của API đúng cách?
5. **Kiểm tra bảo vệ:** validation, sanitizer và query builder có phù hợp **SQL injection** không? Có kiểm soát khác tại database?
6. **Đánh giá reachability:** endpoint thực sự được mở ở build/môi trường nào; route có guard và quyền truy cập gì?
7. **Xác minh được phép:** trên staging có dữ liệu giả, dùng test hợp lệ và input bất thường được phép để quan sát hành vi. Không dựa riêng vào HTTP 500 để kết luận injection thành công.
8. **Kết luận và xử lý:** `TRUE_POSITIVE`, `FALSE_POSITIVE` hoặc `INCONCLUSIVE`; thêm bằng chứng, owner và phép kiểm hồi quy.

Nếu kết quả không có một bước nào trong flow vì công cụ không hiểu mapping của framework, nên ghi **giới hạn của mô hình phân tích** thay vì tự điền bằng chứng không có. Khi xác minh thành công một lỗi, sửa ở nguồn gốc rồi scan lại và chạy test tương ứng để bảo đảm cả mã lẫn runtime đã thay đổi.

### 6.1. Ví dụ phân biệt false positive với false negative

**Tình huống false positive có thể có:** rule đơn giản tìm `"SELECT" + requestParam` bên trong hàm helper, nhưng dữ liệu thực tế không bao giờ được đưa vào câu SQL thực thi mà chỉ được dùng trong thông báo log ở môi trường test. Alert vẫn cần xem toàn luồng, vì tên biến hoặc API tương tự không đủ.

**Tình huống false negative có thể có:** route lấy dữ liệu HTTP theo annotation, gọi service qua interface rồi reflection chọn implementation tạo raw SQL; SAST chỉ biết direct calls không nối được source tới sink. Việc không có alert **không chứng minh** code an toàn. Test hồi quy có chủ đích và cải thiện model giúp phát hiện về sau.

## 7. Dùng Semgrep, CodeQL và DAST để bù khoảng trống

Không có công cụ duy nhất bao phủ mọi framework, ngôn ngữ và runtime. Hãy chọn phương pháp theo loại bằng chứng:

| Nhu cầu | Semgrep (SAST) | CodeQL (SAST) | DAST/API test/ZAP |
|---|---|---|---|
| Rule cục bộ theo annotation hoặc API nguy hiểm | Phù hợp với pattern rule, có thể viết taint rule theo cấu hình/phiên bản | Có thể tạo query/library model để kiểm tra cấu trúc và luồng | Kiểm tra hành vi sau deploy |
| Luồng dữ liệu xuyên qua nhiều hàm | Có khả năng taint/dataflow tùy engine, rule, ngôn ngữ và phạm vi | Query dataflow/taint với model library phù hợp, phụ thuộc database/extractor | Không trực tiếp biết file/dòng gây lỗi |
| Reflection, dynamic dispatch | Có thể phát hiện pattern rủi ro; không tự biết mọi đích runtime | Tùy call graph và khả năng model đích động | Quan sát path thực sự có thể kích hoạt |
| Generated source | Phụ thuộc đường dẫn được scan và thời điểm generation | Phụ thuộc build/extractor/database và cấu hình ngôn ngữ | Kiểm tra endpoint/ứng dụng đã chạy, không cần biết code được sinh từ đâu |
| Framework security filter | Có thể kiểm tra cấu hình/annotation theo rule | Có thể xây query chuyên biệt theo framework | Xác minh với nhiều vai trò và tài nguyên |
| Chứng minh không có lỗ hổng | Không thể chỉ từ `0 findings` | Không thể chỉ từ `0 findings` | Không thể chỉ từ `0 findings` |

### 7.1. Cải thiện khả năng hiểu framework

Các lựa chọn thường hữu ích:

- **Bổ sung source model:** đánh dấu HTTP parameters, event messages, request DTO bindings mà rule mặc định chưa nhận diện.
- **Bổ sung sink model:** nhận diện wrapper như `databaseClient.executeUnsafe(...)` hoặc API query tùy biến.
- **Bổ sung sanitizer/guard model:** chỉ công nhận bảo vệ thực sự phù hợp với loại rủi ro, không xem mọi hàm `validate*` là sanitizer.
- **Giữ mã liên quan trong phạm vi:** controller, service, repository, interface, framework config, schema và generated interface cần thiết.
- **Kiểm tra việc trích xuất/build:** dependency, compiler, annotation processor, generated source và đúng profile khi cần.
- **Tạo test fixture cho rule/query:** một đoạn dễ bị tổn thương và một đoạn đã sửa để kiểm tra rule có báo đúng, tránh sửa model rồi tạo false negative mới.

**Cảnh báo:** một rule “bỏ qua mọi dữ liệu đi qua validation” có thể biến kết quả false positive thành false negative. Với SQL injection, biện pháp chuẩn vẫn là dùng bind parameter/query API an toàn, không phải tin vào một hàm kiểm tra chuỗi tên chung.

### 7.2. Khi nào cần DAST?

SAST xem mã **có thể làm gì**; DAST xem một ứng dụng triển khai cụ thể **thực sự phản hồi thế nào**. DAST đặc biệt hữu ích khi:

- Route được sinh động và công cụ không xác định được entrypoint.
- Security filter/annotation hoạt động phụ thuộc cấu hình runtime.
- Có nhiều implementation theo profile/tenant/feature flag.
- Trình bày HTML cần kiểm tra cách framework render và escape trong trình duyệt.
- Cần xác minh phân quyền theo vai trò, sở hữu đối tượng hoặc tenant.
- Một sink phụ thuộc proxy, header hoặc cấu hình ứng dụng khi chạy.

Tuy nhiên, **DAST không tự chứng minh vắng mặt lỗi trên path không được crawl**, và một scanner như OWASP ZAP baseline chủ yếu tập trung kiểm tra thụ động. Với lỗi logic hoặc BOLA/IDOR, bổ sung API/integration test sử dụng nhiều danh tính và dữ liệu giả.

## 8. Thiết kế thử nghiệm có kiểm soát cho một cảnh báo khó

Xét ứng dụng Spring có ba điều kiện:

1. Controller nhận `@RequestParam username`.
2. Service gọi `AccountRepository` qua interface, runtime cấu hình implementation bằng Spring profile.
3. Repository sử dụng `JdbcTemplate`; staging và production có thể chọn implementation khác.

### 8.1. Kế hoạch xác minh

| Bước | Câu hỏi cần trả lời | Bằng chứng nên giữ |
|---|---|---|
| 1. Chốt build | Đang phân tích commit và profile nào? | Commit, build ID, profile, công cụ và rule version |
| 2. Tìm route | Annotation và framework bind input ra sao? | Controller, mapping, URL thực tế |
| 3. Tìm implementation | Bean nào được DI chọn ở môi trường đang xét? | Config profile, bean wiring/trace được phép |
| 4. Kiểm tra query | Query có nối input hay dùng placeholder? | Đoạn source và API signature |
| 5. Chạy SAST | Công cụ có nối được source → sink không? | SARIF/JSON có trace, vị trí file/dòng |
| 6. Chạy kiểm tra động | Endpoint có biểu hiện lỗi trên staging có ủy quyền không? | Request/response đã redact, dữ liệu giả, log an toàn |
| 7. Sửa và xác minh | Sửa tại implementation thật và kiểm tra lại | Diff, kết quả scan và test sau sửa |

### 8.2. Điều kiện kết luận

- **Có bằng chứng rủi ro thực tế:** query dùng phép nối chuỗi từ input không tin cậy và đường đi có thể tới được → cần sửa, ưu tiên parameterization và kiểm chứng hành vi.
- **Bằng chứng chưa đủ:** call graph không xác định bean hoặc chỉ nhìn được generated stub → đánh dấu `INCONCLUSIVE`, bổ sung nguồn và kiểm tra runtime.
- **Không có vấn đề ở ngữ cảnh xét:** implementation dùng bind parameter chính xác, không có đường nguy hiểm mà rule báo → đánh dấu `FALSE_POSITIVE` với bằng chứng rõ.
- **Không phát hiện do thiếu model:** test cho thấy nguy cơ nhưng SAST không báo → ghi `FALSE_NEGATIVE`/coverage gap, cải thiện model hoặc thêm rule cùng test rule.

Không bao giờ tự đánh dấu PASS chỉ vì công cụ trả exit code 0 nếu build thiếu generated source, mất dependency, hoặc scanner không vào được ứng dụng.

## 9. Tích hợp vào CI/CD và quản lý kết quả

Nên đặt kiểm tra ở những thời điểm thích hợp với cách ứng dụng sinh và nạp code:

```mermaid
flowchart TD
    A["Pull request\nsource + schema + config"] --> B["SAST nhanh\npattern + taint phù hợp"]
    A --> C["Build/code generation\nannotation processors, API stubs"]
    C --> D["SAST chuyên sâu / CodeQL\nđúng phạm vi build"]
    B --> E["Triage + hợp nhất phát hiện"]
    D --> E
    C --> F["Deploy staging\nruntime profile đã ghi nhận"]
    F --> G["DAST/API test\nZAP + kịch bản có xác thực"]
    G --> E
    E --> H["Evidence + coverage + policy gate"]
    H --> I["Sửa, scan lại, regression test"]
```

### 9.1. Các bước CI/CD gợi ý

| Điểm chạy | Việc thực hiện | Điều kiện cần kiểm tra |
|---|---|---|
| Khi tạo PR | Semgrep/rule SAST nhanh trên source người viết và cấu hình | Rule đúng ngôn ngữ, đường dẫn scan, mã thay đổi |
| Khi build | Annotation processor, code generation, compile, xây database phân tích khi cần | Build không bỏ qua bước sinh mã, lỗi generator không bị nuốt |
| Sau build/analysis | Truy vấn CodeQL hoặc scan đầy đủ có ngữ cảnh | Các file/codepath quan trọng có mặt; alert không bị mất vì ignore |
| Sau deploy staging | ZAP baseline, API test có quyền, kiểm tra framework route | Đúng build/profile, scanner đăng nhập được, endpoint được bao phủ |
| Trước release / theo lịch | Kiểm thử chuyên sâu và rà soát false negative/false positive | Danh sách ca chưa kiểm tra, ngoại lệ có lý do và thời hạn |

**Ngưỡng gate** có thể ưu tiên phát hiện mới có mức nghiêm trọng cao đã xác minh và những ca hồi quy không đạt. Cần báo riêng **scan completed**, **coverage** và **security outcome**: công cụ hoàn tất không đồng nghĩa kiểm thử toàn bộ ứng dụng thành công.

### 9.2. Quản lý generated files mà không che rủi ro

Khi cấu hình đường bỏ qua:

1. Ghi rõ thư mục generated nào bị loại khỏi việc **phát alert** và vì sao.
2. Xác minh công cụ vẫn có đủ thông tin về route và luồng dữ liệu cần thiết.
3. Dùng một canary case đi qua generated interface/mapper để bảo đảm còn phát hiện.
4. Phân biệt lỗi có thể sửa ở source với lỗi từ dependency/generator.
5. Xem lại cấu hình khi nâng version framework, generator, Semgrep, CodeQL hoặc thay build system.

Để giảm nhiễu, có thể gộp các alert trùng về cùng **root cause** trong template/annotation/implementation thay vì sửa từng dòng generated file.

### 9.3. Mẫu báo cáo scan có ngữ cảnh

```yaml
lessonExample: true
findingId: SAST-2026-045
service: account-api
commit: abc1234
framework: Spring Boot
entrypoint: "GET /accounts/search"
generatedCodePresent: true
dynamicDispatch: "AccountRepository selected by Spring profile"
analysisScope:
  sourceIncluded: true
  generatedIncluded: "the necessary interfaces; verify implementation"
  buildExtraction: "successful in tested profile"
tool: "SAST engine; rule/query ID recorded separately"
source: "AccountController.search(username)"
sink: "JdbcTemplate.queryForList(sql)"
status: INCONCLUSIVE
missingEvidence: "which repository bean handles this route at runtime"
nextAction: "verify active bean and bound SQL arguments on staging"
```

Đây là dữ liệu minh họa, không phải kết quả scan thực tế. Trong báo cáo thật, lưu bằng chứng không chứa token, cookie, private key, dữ liệu cá nhân hay chi tiết nhạy cảm của môi trường ngoài phạm vi.

## 10. Bài tập và đáp án định hướng

### Bài 1 — Framework ẩn nguồn dữ liệu

Một rule chỉ coi `request.getParameter(...)` là source, trong khi controller nhận `@RequestBody CreateOrderRequest request` và gọi repository.

**Câu hỏi:** Scanner có thể bỏ sót điều gì? Cần bổ sung thông tin nào?

**Gợi ý:** HTTP body được Spring deserialize thành DTO rồi chuyển qua service, dù source không có lời gọi `getParameter`. Cần khai báo/mô hình hóa binding `@RequestBody` và các field thích hợp, theo dõi propagation tới sink, kiểm thử với fixture dương/âm.

### Bài 2 — Reflection và reachability

Ứng dụng có `Class.forName(handlerName)` rồi gọi `run()`; `handlerName` chỉ được chọn từ một registry theo cấu hình staging. SAST báo mọi class có `run()` đều có thể được gọi.

**Câu hỏi:** Có thể đóng tất cả alert không?

**Gợi ý:** Không. Kiểm tra nguồn `handlerName`, allowlist, cấu hình runtime và phạm vi class có thể nạp; xác minh đích thực tế rồi đánh giá từng sink. Một số alert có thể do xấp xỉ quá rộng, nhưng registry không tự bảo đảm handler an toàn.

### Bài 3 — Generated code không nằm trong scope

Một API được định nghĩa trong OpenAPI; controller stub được sinh ở bước build. Semgrep chạy **trước** code generation và không thấy endpoint nguy hiểm.

**Câu hỏi:** Kết quả `0 alert` có nghĩa gì? Cách cải thiện?

**Gợi ý:** Nó chỉ có nghĩa scanner không thấy phát hiện trong phạm vi file/rule đã quét. Rà soát OpenAPI schema và implementation; cân nhắc scan sau generation hoặc thêm model entrypoint. Kiểm tra bằng một ca canary để phát hiện coverage gap.

### Bài 4 — Phân biệt báo sai từ framework

Controller không có `@PreAuthorize` nhưng security filter chain có rule bảo vệ URL, còn staging dùng một profile riêng.

**Câu hỏi:** Đóng cảnh báo “missing authorization” ngay được không?

**Gợi ý:** Cần xem rule của filter có bao phủ đúng URL/method trên **profile được triển khai** không; thực hiện API test với user được phép và không được phép. Chỉ khi có bằng chứng chính sách được áp dụng đúng mới đánh giá false positive.

### Bài 5 — Chọn công cụ và bằng chứng

Một cảnh báo CodeQL chỉ ra SQL query trong method được gọi qua interface; ZAP baseline không báo SQL injection.

**Câu hỏi:** Có mâu thuẫn không?

**Gợi ý:** Không. ZAP baseline chủ yếu dùng các phép kiểm thụ động; cũng có thể chưa tới endpoint và phương thức auth phù hợp. Cần triage source/sink theo build và kiểm thử có chủ đích, được phép trên staging. Kết quả không mâu thuẫn khi hai công cụ quan sát hai phạm vi khác nhau.

## 11. Checklist khi đánh giá chất lượng SAST trong dự án có framework

- [ ] Đã xác định ngôn ngữ, phiên bản framework và thư viện bảo mật đang sử dụng.
- [ ] Đã liệt kê cách khai báo entrypoint: annotation, decorator, route DSL, message handler, GraphQL/gRPC.
- [ ] Công cụ có model source từ request/query/body/headers/DTO binding phù hợp không?
- [ ] Đã xem luồng qua service, interface, DI, callback, mapper và repository chưa?
- [ ] Đã nhận diện reflection, dynamic dispatch và các profile/config ảnh hưởng implementation?
- [ ] Đã phân biệt API query tham số hóa với SQL/command/query động ghép chuỗi?
- [ ] Đã kiểm tra framework security guard được bật, có hiệu lực và bao phủ đúng route?
- [ ] Đã xác định generated code xuất hiện ở bước nào, có được scan hoặc làm ngữ cảnh không?
- [ ] Nếu ignore generated files, đã kiểm tra bằng canary rằng không mất source/sink quan trọng?
- [ ] Đã lưu commit, phiên bản rule/query, build/extractor, scope và bằng chứng scan?
- [ ] Alert được triage theo source–flow–sink–sanitizer–reachability, tránh loại trừ toàn bộ rule vì một cảnh báo?
- [ ] Đã dùng DAST/API test trên staging có quyền để xác minh hành vi còn chưa rõ?
- [ ] Đã phân biệt false positive, false negative, inconclusive và coverage gap?
- [ ] Đã scan và chạy hồi quy lại sau khi sửa ở source/template/generator hoặc cấu hình?

**Kết luận:** Framework làm luồng vào/ra và kiểm soát bảo mật trở nên gián tiếp; reflection khiến đích gọi hàm phụ thuộc runtime; mã sinh khiến tập code nhìn thấy **thay đổi theo thời điểm build**. Những yếu tố này quyết định SAST có nối đúng source–sink, hiểu được guard/sanitizer và đưa ra cảnh báo hữu ích hay không. Để kết luận có cơ sở, hãy đọc **đường thực thi cùng cấu hình framework và build**, cải thiện model, xác minh trên môi trường chạy bằng DAST/API test phù hợp, rồi đưa bằng chứng và giới hạn bao phủ vào CI/CD.

## Tài liệu tham khảo

- [Semgrep Documentation](https://semgrep.dev/docs/) – rule, taint analysis, pattern matching và cách cấu hình phạm vi scan.
- [CodeQL Documentation](https://codeql.github.com/docs/) – code analysis, data flow, query và database/extractor theo ngôn ngữ.
- [OWASP Code Review Guide](https://owasp.org/www-project-code-review-guide/) – đọc code để xác minh điểm yếu và nguyên nhân.
- [OWASP Web Security Testing Guide](https://owasp.org/www-project-web-security-testing-guide/) – kiểm thử runtime/API và diễn giải bằng chứng.
- [Spring Framework Reference](https://docs.spring.io/spring-framework/reference/) – MVC, binding và dependency injection.
- [Spring Security Reference](https://docs.spring.io/spring-security/reference/) – filter chain, authorization và method security.
- [Project Lombok](https://projectlombok.org/features/) và [MapStruct Documentation](https://mapstruct.org/documentation/stable/reference/html/) – ví dụ về mã được sinh trong Java.

