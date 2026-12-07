# Xây dựng tiêu chí hỗ trợ ngôn ngữ, framework và kiểu ứng dụng

Một công cụ có nhãn “hỗ trợ Java” chưa chắc phân tích chính xác một dịch vụ **Spring Boot** dùng custom security filters, JPA repositories và các lớp wrapper nội bộ. Tương tự, một công cụ DAST có thể gửi HTTP request đến API được viết bằng bất kỳ ngôn ngữ nào, nhưng vẫn không kiểm tra được API đó nếu không đăng nhập, không tái hiện được workflow hoặc không nhận diện được các route chỉ xuất hiện sau khi JavaScript chạy.

Vì vậy, lựa chọn công cụ bảo mật không nên bắt đầu bằng câu hỏi **“có logo Java, Kotlin, TypeScript hay Spring trong bảng tính năng không?”**. Câu hỏi thực tế hơn là:

> **Trong phiên bản và cấu hình được triển khai của chúng ta, công cụ có phân tích đúng mã, hiểu đúng nguồn dữ liệu và điểm nguy hiểm, đi tới đúng trạng thái ứng dụng, tạo bằng chứng có thể xác minh và vận hành được trong CI/CD hay không?**

Bài thuộc chương **Lựa chọn công cụ** của module **DEVSECOPS_SAST_DAST**. Phạm vi là thiết kế bộ tiêu chí lựa chọn kết hợp **SAST (Semgrep, CodeQL)** và **DAST (OWASP ZAP)** để phát hiện lỗ hổng trong mã nguồn và ứng dụng đang chạy, đọc và kiểm chứng kết quả, xử lý cảnh báo sai, rồi đưa các kiểm tra phù hợp vào quy trình phát triển.

**Sau bài này, người học có thể:**

- Lập **bản kiểm kê công nghệ** làm căn cứ đánh giá, không chỉ ghi tên ngôn ngữ.
- Phân biệt **hỗ trợ cú pháp**, **hỗ trợ rule**, **hỗ trợ dataflow**, **mô hình hóa framework** và **hỗ trợ build/extraction** trong SAST.
- Định nghĩa **khả năng khám phá endpoint, xác thực, trạng thái nghiệp vụ, kiểu API và render bằng trình duyệt** đối với DAST.
- Thiết kế **điều kiện bắt buộc (knockout criteria)** và **ma trận chấm điểm có trọng số** cho từng dịch vụ.
- Tổ chức **proof of capability (PoC)** trên mã và dữ liệu giả với ca lỗi thật, ca an toàn và ca không thể tiếp cận.
- Đo **coverage, false positive, false negative, thời gian phản hồi, khả năng tái hiện và chi phí vận hành** thay vì đo mỗi số cảnh báo.
- Đề xuất cấu hình sử dụng **Semgrep + CodeQL + ZAP** có tính bổ sung, không coi công cụ nào là thay thế hoàn toàn những công cụ khác.
- Gắn quyết định lựa chọn vào **quality gates, ownership, lịch kiểm thử, ngoại lệ và vòng review định kỳ**.

> **Giới hạn sử dụng:** Chỉ thử nghiệm trên repository, ứng dụng và môi trường được phép. Ví dụ DAST dùng staging cô lập, tài khoản ít quyền và dữ liệu giả; không tự chạy active scan trên production hoặc API của bên khác. Các năng lực, phiên bản, add-on, engine, giấy phép và chi phí của công cụ có thể thay đổi; **mọi tiêu chí hỗ trợ phải được xác minh trên phiên bản dự định triển khai**, không suy đoán từ tên sản phẩm.

## 1. Vì sao “tool hỗ trợ ngôn ngữ X” chưa đủ?

Cùng một ngôn ngữ có thể được công cụ xử lý ở những mức rất khác nhau.

| Cấp độ | Câu hỏi cần xác minh | Ví dụ với ứng dụng Java |
|---|---|---|
| **L0 — Nhận dạng file** | Có nhận diện đuôi và cú pháp không? | Nhận file `.java` |
| **L1 — Parsing** | Có parse đúng language/version/features không? | Hiểu record, annotation, switch expression phù hợp |
| **L2 — Rule execution** | Có rule đúng loại lỗ hổng cần tìm? | Phát hiện raw SQL concatenation |
| **L3 — Local dataflow** | Có nối input với sink trong một function/file? | Controller truyền biến vào SQL builder |
| **L4 — Cross-function/framework modeling** | Có hiểu method calls, wrapper, framework sources/sinks? | `@RequestParam` → service → repository → raw query |
| **L5 — Runtime verification** | Bằng chứng ở ứng dụng đang chạy có xác nhận được? | API trong staging thực sự reachable và có lỗi |

**L0–L4** chủ yếu là vấn đề của SAST; **L5** cần kiểm chứng bằng chạy chương trình hoặc DAST. Một tool đạt L1 không có nghĩa đạt L4. Một rule match tại L2 cũng không tự chứng minh có đường khai thác ở runtime.

### Một ví dụ cụ thể

Giả sử ứng dụng dùng:

```java
@GetMapping("/orders/search")
List<OrderView> search(@RequestParam String q) {
    return searchFacade.find(q);
}
```

```java
class SearchFacade {
    private final LegacyQueryService legacy;

    List<OrderView> find(String q) {
        return legacy.findByName(q);
    }
}
```

```java
class LegacyQueryService {
    List<OrderView> findByName(String value) {
        String sql = "SELECT * FROM orders WHERE name = '" + value + "'";
        return runRawQuery(sql);
    }
}
```

Một rule pattern đơn giản có thể thấy phép nối SQL ở `LegacyQueryService` nhưng chưa biết dữ liệu có đến từ HTTP hay không. Phân tích interprocedural có mô hình phù hợp có thể nối `@RequestParam` qua nhiều lớp tới sink. DAST có thể kiểm tra hành vi của endpoint khi hoạt động với fixture; nhưng việc nó phát hiện được lỗi còn phụ thuộc auth, state, cách nhận response và phép kiểm an toàn.

**Kết luận:** “Được hỗ trợ” phải là **năng lực đã được đo trên hành trình code và request của nhóm**, không phải dấu tick trong brochure.

## 2. Bắt đầu từ nhu cầu bảo mật và loại tài sản

Không nên chọn công cụ trước khi xác định **vì sao cần quét**. Một hệ thống chỉ có batch jobs không có bề mặt web công khai sẽ khác ứng dụng SPA + REST API có nhiều vai trò.

### Bộ câu hỏi định phạm vi

1. Hệ thống xử lý dữ liệu gì: public content, PII, hợp đồng, giao dịch, thông tin tài chính hay session?
2. Tài sản phơi lộ ở đâu: Internet, nội bộ, đối tác, chỉ private network hay trong container runtime?
3. Ngôn ngữ và framework chính/phụ là gì? Có mixed-language modules không?
4. Tính năng security quan trọng: xác thực, phân quyền object, upload, xuất file, tìm kiếm, quản lý session, webhook?
5. App được build/đóng gói thế nào: Maven/Gradle, npm/pnpm, Docker, native image, serverless?
6. Có API contract (OpenAPI/GraphQL schema), browser journeys hoặc inventory các role/tenant không?
7. Nhóm cần gate lỗi mới ở PR hay rà soát nợ tồn đọng theo lịch, hay cả hai?
8. Có staging cô lập, dữ liệu giả và tài khoản test đủ để DAST kiểm thử không?
9. Quy định về dữ liệu nguồn, đẩy mã lên dịch vụ ngoài, retention và artifact access ra sao?
10. Ai là owner đưa finding vào backlog, xác minh false positive và sửa regression?

### Cần phân biệt phạm vi scanner và phạm vi rủi ro

**SAST** quan sát mã nguồn, đường truyền dữ liệu và pattern mà rule/model nhận diện; không chứng minh toàn bộ chức năng được chạy.

**DAST** quan sát bề mặt HTTP/browser/API đã tới được; không thấy code path chưa được kích hoạt, có thể không hiểu logic quyền theo tenant.

**SCA** chủ yếu theo dõi dependencies/versions và vấn đề trong thành phần bên thứ ba; **secret scanning**, **IaC/container scanning** và **runtime monitoring** là những kiểm soát bổ sung. Chúng có thể nằm trong một sản phẩm tích hợp nhưng **không nên gọi chung mọi kết quả là SAST/DAST**, vì cơ chế và mẫu số coverage khác nhau.

## 3. Xây bản kiểm kê stack ở độ phân giải phù hợp

Một inventory “Java, JavaScript, PostgreSQL” không đủ để thử nguồn và sink. Nên ghi **service, module, ngôn ngữ thực tế, framework, build, output surface và môi trường**.

| Thuộc tính | Ví dụ giả định | Tác động tới lựa chọn |
|---|---|---|
| Service | `orders-api` | Chủ sở hữu và policy quét |
| Backend | Java 21, Spring Boot, Spring MVC | Sources `@RequestParam`, `@RequestBody`; framework model |
| Persistence | Spring Data JPA, JdbcTemplate, native SQL | Injection sinks và query APIs |
| Security | Spring Security, custom `@PreAuthorize` wrapper | AuthZ model và manual checks |
| Frontend | TypeScript, React, Vite | DOM sinks, JSX escaping, client-side routing |
| API | REST/OpenAPI, một GraphQL endpoint | Import operations, introspection/schema, variables |
| Async | Kafka consumer cho event thanh toán giả | SAST source không phải HTTP; DAST thuần web không nhìn thấy trực tiếp |
| Data | PostgreSQL, Redis | SQL/query builders, cache behavior |
| CI | GitHub Actions, multi-module Gradle, pnpm | CodeQL build/extraction, scan duration |
| Runtime | Container trên Kubernetes | Auth, routing, proxy, network scope |
| Test | Staging cô lập, fixture buyer-A/buyer-B | DAST auth/authorization testability |
| Release | PR và weekly scheduled scan | Fast gate, full baseline, reporting |

**Đây là hệ thống ví dụ, không phải cấu hình được đọc từ project hiện tại.** Trong triển khai thực, chỉ ghi phiên bản đã được xác nhận và **không tự suy công cụ tương thích** vì nhìn thấy tên framework.

### Những vị trí dễ bị bỏ sót trong inventory

- Kotlin cùng module Java; JSP/Thymeleaf và TypeScript trong một mono-repo.
- SQL được tạo trong stored procedures, mapping XML, raw query builders hoặc template.
- Code generated bởi annotation processor, OpenAPI codegen hay framework.
- Submodules/subrepos, shared libraries và vendor code.
- Native code, JNI, WASM, scripting tại runtime.
- Custom security annotations, filters, interceptors, framework adapters.
- Jobs không nhận HTTP nhưng xử lý data từ queue hoặc event bus.
- Ứng dụng legacy dùng server-side rendering, modern SPA, embedded webview hay edge/proxy worker.

**Điểm cần biết:** Scanner phải phân tích **nơi lỗi thực sự tồn tại**; một module không được index không được tính là “đã quét” vì cùng repository với module khác.

## 4. Tiêu chí SAST số 1: ngôn ngữ, phiên bản và cú pháp

Đánh giá ở mức **ngôn ngữ + phiên bản + đặc trưng sử dụng**, không chỉ tên ngôn ngữ.

### Checklist kỹ thuật

- Công cụ nhận file extensions và đúng source roots?
- Có parse cú pháp của language version hiện dùng?
- Có xử lý decorators/annotations, generics, records, async/await, lambdas, macros nếu có?
- Có hiểu code sử dụng thư viện chuẩn/third-party phổ biến?
- Có bỏ qua generated sources hoặc test fixtures theo cách được review?
- Khi parser lỗi, công cụ báo rõ và gate đánh dấu **SCAN_INCOMPLETE**, hay âm thầm skip?
- Có thể scan code không build được không; kết quả có đáng tin với project này?
- Có mô hình cho client/server code trong cùng một language không?
- Có phân biệt configuration language như YAML/Terraform với code ứng dụng không?

### Ví dụ những điểm kiểm theo stack

| Stack | Điều phải thử trong PoC | Vì sao |
|---|---|---|
| Java/Spring | Annotations, records, generics, method references | Source/model nhận request và callflow |
| Kotlin/Spring | Kotlin-specific syntax, nullability, suspend/functions nếu có | Một tool hỗ trợ Java không mặc nhiên bao phủ Kotlin |
| TypeScript/React | TSX/JSX, hooks, client routing, DOM sinks | Cú pháp và nơi render khác JS thuần |
| Python/FastAPI | Decorators, dependency injection, Pydantic models | Input có thể đến qua dependency wrapper |
| C#/.NET | ASP.NET controllers/minimal APIs, EF/raw SQL | Framework modeling khác Java |
| Go | HTTP handlers, router packages, database/sql, templates | Source/sink đặc thù |
| PHP/Laravel | Request validation, Blade escaping, raw output | Template semantics và sanitizers |
| JavaScript/Node | Express/Nest/Fastify handlers, ODM/query wrappers | Taint/model khác theo framework |
| Rust/C++ | Build/macros, unsafe blocks, native interfaces | Scanner source và query coverage có thể khác |

**Không suy từ bảng này rằng Semgrep hoặc CodeQL hỗ trợ đầy đủ mọi dòng.** Mỗi ô là **điểm cần kiểm chứng với engine/query packs và phiên bản thực**, có thể có hỗ trợ một phần, hạn chế hoặc cần công cụ bổ sung.

### Tiêu chí loại ngay

Nếu một ngôn ngữ/module **bắt buộc phải phân tích** mà ứng viên không parse được hoặc không có engine hỗ trợ trên phiên bản dự định, đó có thể là **knockout** cho ứng viên ở vai trò **primary SAST**. Tuy nhiên công cụ ấy vẫn có thể hữu ích như lớp bổ sung cho những ngôn ngữ khác; không cần bỏ mọi giá trị của nó.

## 5. Tiêu chí SAST số 2: hỗ trợ build, extraction và monorepo

Một ngôn ngữ được parser nhận diện chưa đồng nghĩa **codebase đã được phân tích với đủ dependency/context**.

### Trường hợp không cần build và cần build

- Một số phân tích pattern có thể chạy trực tiếp trên source mà không cần build; nhanh, dễ dùng trên PR nhưng có thể thiếu type/binding/callgraph context.
- Một số phân tích cần **extract database**, compile/build hoặc cơ chế automatic build theo ngôn ngữ và engine; có thể có dataflow sâu hơn nhưng tốn tài nguyên và dễ thiếu modules nếu build sai.
- Không có quy tắc “SAST càng cần build thì càng chính xác” áp dụng mọi trường hợp. Detector và model quyết định loại lỗi bắt được; một pattern tốt có thể phát hiện chỗ dùng API nguy hiểm nhanh hơn phân tích dataflow không có model.

### Checklist build/extraction

| Tình huống | Thử nghiệm cần có | Kết quả thất bại |
|---|---|---|
| Multi-module Gradle/Maven | Extract đủ controllers, services, libraries | Thiếu module → `SCAN_INCOMPLETE` |
| Repository có Java và Kotlin | Hai ngôn ngữ được xử lý trong phạm vi tuyên bố | Không được tính Java coverage thay Kotlin |
| Frontend Node.js/TypeScript | Lockfile, generated types, TS config đúng | Parse/type/model gaps |
| Build cần private registry | Secret scope tối thiểu, network hạn chế | Không bỏ qua module vì thiếu dependency |
| Conditional compilation / profiles | Build mode phản ánh artifact thực | Query chạy trên nhánh code không dùng |
| Submodules/monorepo | Inventory và shard coverage rõ | Shard fail không được coi full PASS |
| Generated source | Quyết định include/exclude có lý do | Bỏ source/sink nằm trong generated integration |
| Custom framework wrappers | Có model hoặc rule mở rộng? | False negative xuyên wrapper |

### Câu hỏi cho quá trình thử nghiệm

Một ứng viên có thể tạo báo cáo trong 8 phút, nhưng nếu nó chỉ quét **2 trong 7 module**, tốc độ ấy không có ý nghĩa. Báo cáo PoC phải chứa **required modules, scanned modules, parse errors, build diagnostics và query/rule health**.

Với CodeQL, cần xác minh cơ chế database creation và build/extraction theo **ngôn ngữ, build mode và phiên bản**. Với Semgrep, cần xác minh **engine, rule/config, syntax support và phạm vi dữ liệu mà rule phân tích**. Không suy từ exit code 0 rằng toàn bộ repository đã được hiểu.

## 6. Tiêu chí SAST số 3: hiểu framework, ORM, template và thư viện

Ứng dụng hiếm khi đưa request input trực tiếp vào sink theo một dòng code. Data thường đi qua framework, services và các lớp bọc.

### Bản đồ source → propagation → sink → sanitizer

```mermaid
flowchart LR
    A["Spring controller / GraphQL resolver / queue consumer"] --> B["DTO, binder, mapper"]
    B --> C["Service & custom wrapper"]
    C --> D{"Sensitive sink"}
    D -->|SQL| E["Raw query / prepared statement"]
    D -->|HTML| F["Template raw output / escaped text"]
    D -->|Network| G["HTTP client, SSRF-sensitive URL"]
    D -->|File| H["File path / storage API"]
    D -->|Log| I["Credential logging"]
    C --> J["Authorization guard"]
    C --> K["Validation / sanitizer"]
```

**Một scanner phù hợp cần biết đường nào là source, đường nào là sink, và kiểm soát nào thực sự có tác dụng với lỗi đó.**

### Bảng năng lực theo framework

| Thành phần | Điểm cần mô hình hóa | Case PoC |
|---|---|---|
| Spring MVC/WebFlux | `@RequestParam`, `@RequestBody`, routing/reactive flows | Request input tới raw SQL |
| Spring Security | Method security, filters, custom access checks | Thiếu owner/tenant check |
| Spring Data/JPA | ORM parameter binding vs native raw SQL | Phân biệt an toàn và injection |
| Thymeleaf/JSP | Auto-escape vs raw output | Text comment và XSS sink |
| React/Vue/Angular | Text interpolation vs raw HTML escape hatches | DOM text vs unsafe HTML |
| Node.js routers | Middleware, validation pipes, route decorators | Header/body/query propagation |
| GraphQL | Variables, resolvers, field-level authorization | Resolver dùng ID khác owner |
| Message consumer | Kafka/SQS/event schema | Event-derived input tới command/query sink |
| File upload | Multipart handlers, storage helpers | Path handling, unsafe filename use |
| Custom validation | Domain-specific wrappers/sanitizers | Scanner có hiểu function đảm bảo gì? |

### Định nghĩa “framework support” có thể kiểm chứng

Thay vì “có hỗ trợ Spring”, ghi các câu hỏi:

1. Tool có nhận `@RequestParam` như nguồn dữ liệu không tin cậy trong các rule liên quan?
2. Tool có nối source qua `SearchFacade` tới `LegacyQueryService` không?
3. Tool có phân biệt `JdbcTemplate` dùng bind parameters và raw query concat không?
4. Tool có nhận biết các template output APIs và context-specific escaping không?
5. Tool có thể mở rộng model cho `CustomTenantGuard` và `SafeSqlBuilder`?
6. Tool có báo bằng chứng source/sink/steps giúp developer xác minh không?
7. Nếu một wrapper nằm trong package nội bộ, công cụ có bỏ sót không?
8. Sửa code thành safe API có làm cảnh báo biến mất **mà không mất coverage** không?

**Hỗ trợ framework không phải kết quả nhị phân.** Có thể tool xử lý routing nhưng không xử lý custom authorization; nhận SQL sink nhưng thiếu modeling thư viện riêng. Hãy ghi từng năng lực theo **độ chắc chắn và coverage**.

## 7. Tiêu chí SAST số 4: mô hình bảo mật có thể mở rộng

Không nhóm nào có thể chỉ trông chờ bộ rule mặc định bao phủ mọi quy tắc đặc thù. Một ứng dụng multi-tenant cần phân biệt `ownerId` lấy từ security context với `ownerId` do client gửi; một framework nội bộ có helper bao bọc raw SQL hoặc serializer.

### Khả năng custom hóa cần thử

- Tạo rule/pattern đơn giản để cấm API sai ngữ cảnh.
- Tạo rule có dataflow/taint nếu engine hỗ trợ cho ngôn ngữ cần dùng.
- Khai báo **custom sources, sinks, propagators, sanitizers** theo mô hình công cụ.
- Viết fixture `ruleid` và `ok`, chạy test rule không cần dịch vụ thật.
- Version hóa rule pack, review code của rule và kiểm soát cập nhật.
- Có cơ chế suppression **hẹp, có giải thích**, không tắt cả nhóm lỗi.
- Đo số false positives/false negatives khi thay model.
- Theo dõi compatibility của custom rule với phiên bản engine.
- Giải thích output cho reviewer bằng source/sink, file/dòng và conditions.

### Ví dụ quyết định theo framework

Giả sử team có helper `requireOrderOwner(actor, order)` thực sự kiểm tra owner và tenant. Nếu detector cho rằng helper này là sanitizer/guard hoàn chỉnh cho mọi trường hợp nhưng có một overload bỏ kiểm tra tenant, hệ thống có thể tạo **false negative nguy hiểm**. Quyết định model helper là “an toàn” phải dựa vào **hợp đồng và test**, không chỉ tên hàm.

### Không tự động coi sanitizer chung là lời giải

Một hàm `sanitize(String)` có thể HTML-escape nhưng **không** ngăn SQL injection hay SSRF, và không thay authorization. Model sanitizer phải **đúng loại lỗ hổng và output context**. Nếu khai báo mọi dữ liệu qua hàm ấy là trusted, công cụ sẽ bỏ qua lỗ hổng còn tồn tại.

## 8. Tiêu chí DAST số 1: kiểu ứng dụng và bề mặt HTTP

DAST nhìn ứng dụng qua giao thức và runtime. **Ngôn ngữ backend thường không quyết định DAST có gửi được request hay không**, nhưng kiến trúc ứng dụng quyết định scanner có đến đúng route/state và hiểu response không.

| Kiểu ứng dụng | Đặc trưng bề mặt | Điều phải thử |
|---|---|---|
| SSR web | HTML server-rendered, form, redirect | Auth, CSRF, form state, response templates |
| SPA | JS client routing, lazy load, XHR/fetch | Browser-based discovery, DOM, API calls |
| REST API | JSON operations, OpenAPI contract | Import spec, auth headers, bodies, negative tests |
| GraphQL | Endpoint chung, operations/variables/fields | Schema coverage, resolvers, role/field rights |
| WebSocket/realtime | Upgrade, frames, long-lived sessions | Tool/plugin hỗ trợ khung tin thực tế; manual/integration fallback |
| gRPC/HTTP2 | Protobuf methods, streams, metadata | Có plugin/proxy/test harness phù hợp hay cần công cụ khác |
| Serverless/edge | Triggers, cold start, ephemeral deployments | Routes thực, IAM, gateway config, state |
| Microservices | Nhiều origins/API gateways/service meshes | Permission, routing, correlation, phân đoạn theo service |
| Mobile native app | Binary/client logic + backend API | DAST web kiểm tra backend HTTP; không thay mobile binary analysis |
| Desktop/batch/queue | Không nhất thiết có giao diện HTTP | SAST, integration tests hoặc protocol-specific tools; ZAP có thể không phù hợp |

**Một công cụ HTTP DAST không trở thành công cụ phân tích native mobile code chỉ vì mobile app gọi một REST API.** Nó có thể kiểm tra backend endpoints được cấp phép, trong khi client binary/security storage cần phương pháp khác.

### Bằng chứng “đã hỗ trợ SPA”

Không đủ khi scanner chỉ mở được `/`. Cần kiểm chứng:

- Sau login có khám phá được các client-side routes không?
- Có quan sát được API calls phát sinh khi bấm tab/modal và lazy load?
- Có tới các route chỉ hiện với vai trò đặc thù?
- Có phát hiện DOM sink đúng sau render, không chỉ response HTML rỗng?
- Có tránh vô hạn URL do calendar/search/filter hoặc infinite scroll?
- Có dừng khi hướng tới origin ngoài scope, logout hoặc form xóa dữ liệu?

## 9. Tiêu chí DAST số 2: API contracts và kiểu thông điệp

Một tool có thể nhập OpenAPI và vẫn không tạo được request hợp lệ vì API cần trạng thái trước đó hoặc schema có điều kiện.

### Kiểm tra REST/OpenAPI

- Nhập và đối chiếu `paths`, methods, parameters, request bodies.
- Có hiểu required fields, enums, content types, examples và security schemes?
- Có gọi được `POST`/`PATCH` trên fixture mà không gây side effect ngoài ý định?
- Có nhận biết status expected và parse error responses?
- Có phân biệt `401` do session hết hạn với `403` do quyền bị từ chối?
- Có trace route template thay raw dynamic IDs?
- Có quản lý pagination, cursors và rate limits?
- Có ghi coverage theo **operation method + path template**, không chỉ URL count?
- Có test được phiên bản API cũ/v2 nếu vẫn exposed?

### GraphQL

Một GraphQL endpoint `POST /graphql` có thể chứa nhiều queries/mutations và mỗi field có chính sách phân quyền riêng. Đếm một URL là đã quét đủ là sai.

Kiểm chứng:

- Query/mutation operations nào thực sự được gọi?
- Variables và nested input objects có được tạo hợp lệ?
- Resolver có kiểm tra **field-level và object-level access** không?
- Có test anonymous/buyer/admin và các object khác owner không?
- Có tránh tự chạy mutation tác động thật?
- Khi introspection tắt, có schema/test plan phù hợp không?

**Việc một phiên bản ZAP hoặc add-on có chức năng GraphQL không bảo đảm coverage resolver, authorization hay workflow.** Cần kiểm tra cụ thể phiên bản/extension được phép và có API tests bổ sung cho logic nghiệp vụ.

### WebSocket/gRPC và giao thức khác

Tùy công cụ và plugin, có thể proxy hoặc quan sát một phần traffic, nhưng các kiểm tra protocol-specific, streaming state, binary frames và auth renewals có thể yêu cầu test harness riêng. Trong scorecard, nếu tiêu chí giao thức quan trọng **chưa được chứng minh**, ghi `NOT_VERIFIED` hoặc `UNSUPPORTED`, không suy diễn từ việc tool hỗ trợ HTTP.

## 10. Tiêu chí DAST số 3: authentication, authorization và session

Một scanner chỉ tới public landing page có thể tạo báo cáo “0 vấn đề” dù API sau login đầy lỗi. Vì vậy, **authentication health** là một điều kiện bắt buộc, không chỉ tính năng phụ.

### Những câu hỏi cần trả lời

1. Có tạo/tiêm được **test identity** với quyền phù hợp?
2. Tool có thực hiện login flow, OAuth/OIDC callback hoặc session initialization được phép?
3. Có giữ `Cookie`/token đúng scope mà không ghi bí mật ra artifact rộng quyền?
4. Có refresh phiên trước khi hết hạn và nhận biết đã bị logout?
5. Có kiểm thử nhiều vai trò/tài khoản **độc lập**, tránh trộn session?
6. Có tạo object fixture của user A rồi truy cập bằng user B để kiểm tra BOLA?
7. Có kiểm tra CSRF theo luồng và token mà không bỏ bảo vệ?
8. Có tránh lock tài khoản do thử nhiều login thất bại?
9. Có phát hiện scan chỉ nhận `401`, `403`, redirect về login hoặc trang error?
10. Có ghi **role × operation × state coverage** để biết chỗ nào chưa kiểm?

### Ma trận quyền tối thiểu

| Actor | `GET /orders/{id}` của A | `POST /orders` | `DELETE /orders/{id}` |
|---|---|---|---|
| Anonymous | DENY | DENY | DENY |
| Buyer-A (owner) | ALLOW | ALLOW theo contract | Theo policy |
| Buyer-B (không owner) | DENY | ALLOW tạo của B | DENY đối với object A |
| Support role | Theo policy và scope | Theo policy | Theo policy |

Đây là **ma trận minh họa**, không phải quy tắc của mọi ứng dụng. Quan trọng là tool/test harness có thể tái hiện **đúng actor, đúng object, đúng environment** và ghi expected/actual.

### Không nhầm sự cố quét với kiểm soát bảo mật

- Nếu mọi request trả `401` vì token bị thiếu, **SCAN_INCOMPLETE**, không phải quyền đã an toàn.
- Nếu ID object không tồn tại, `404` không chứng minh đã chặn truy cập cross-owner.
- Nếu response trả `403` nhưng tạo side effect trước khi từ chối, authorization vẫn lỗi.
- Nếu user A và B dùng cùng cookie do bug setup, ca negative test không đáng tin.
- Nếu scanner chạy với admin cho tiện, có thể bỏ lỡ lỗi dành cho user thường.

**Nên có test ALLOW hợp lệ trước DENY** để chứng minh endpoint, object và phiên thực sự hoạt động.

## 11. Tiêu chí DAST số 4: trạng thái, side effects và an toàn vận hành

Crawl sâu hoặc active scan không phải lúc nào cũng tốt. Một API có `POST /transfer` hoặc `DELETE /account` có thể tạo side effect nghiêm trọng ngay cả khi request chỉ nhằm kiểm tra.

### Bộ điều kiện trước khi cho chạy active DAST

- Môi trường **staging/lab cô lập** và đúng scope được phê duyệt.
- Data seed là fixture giả, có cơ chế **reset/rollback**.
- External integrations như email, payment, SMS, webhook đã mock hoặc vô hiệu.
- Có rate limit, concurrency, max requests, time budget và kill switch.
- Có danh sách endpoints được phép/thao tác phải tránh.
- Có owner chịu trách nhiệm khi scanner gây lỗi hoặc tạo tải.
- Có network/egress controls để tránh gọi ngoài origin.
- Có nhật ký và chứng cứ được giảm dữ liệu nhạy cảm.
- Có kiểm tra job sau quét: fixture sạch, không còn tác vụ pending, tài khoản không bị khóa.

### Profile gợi ý

| Profile | Mục tiêu | Hoạt động | Điều kiện |
|---|---|---|---|
| PR API smoke | Xác minh endpoint chính reachable | Request fixture an toàn, kiểm tra status | Tốc độ nhanh, không active |
| Post-deploy passive | Phân tích response/headers/cookies | Proxy traffic hợp lệ và passive rules | Đúng auth, scope |
| Scheduled discovery | Tăng route/role/state coverage | Browser/API import, crawl có giới hạn | Có inventory và request budget |
| Approved active DAST | Phát hiện vấn đề qua input variations | Active checks được chọn | Staging cô lập, owner approval, cleanup |
| Manual validation | Xác minh scanner findings | Test case có đối chứng, không làm hại dữ liệu | Được phân quyền, ghi kết quả |

**Không được xem một mode có tên “full scan” là bằng chứng đã kiểm thử mọi chức năng.** Mẫu số coverage phải lấy từ API/router/business inventory, không từ số URL scanner tự khám phá.

## 12. Đặt Semgrep, CodeQL và ZAP đúng vai trò

Ba công cụ phục vụ các mục tiêu bổ sung nhau; việc chúng phát hiện cùng một loại lỗi không có nghĩa chúng là bản sao chức năng.

| Chiều đánh giá | Semgrep (SAST) | CodeQL (SAST) | OWASP ZAP (DAST) |
|---|---|---|---|
| Đối tượng | Mã nguồn theo rules/engine | Code database/queries/dataflow | Ứng dụng HTTP đang chạy |
| Đầu vào | Source files, config/rules | Source, extraction/build/query model | URL/API contract, traffic, browser/session |
| Thế mạnh để thử | Rule tùy biến, pattern/taint theo khả năng engine | Code queries và một số liên kết source–sink phức tạp | Quan sát HTTP behavior, headers, sessions, routes |
| Phụ thuộc build | Nhiều rule có thể không cần build | Cần database/extraction; build mode tùy ngôn ngữ/version | Cần ứng dụng deploy/reachable |
| Framework knowledge | Phụ thuộc rules/engine/model | Phụ thuộc queries/libraries/framework models | Phụ thuộc runtime, spider/auth/API support |
| False positives | Pattern/taint thiếu ngữ cảnh | Dataflow/model sai hoặc thiếu runtime context | Reflection/missing headers/response behavior cần xác minh |
| False negatives | Rule thiếu sink/wrapper hoặc không chạy module | Framework model/extraction/query coverage thiếu | Không tới route, sai auth, thiếu state/role |
| CI nhanh | Có thể dùng rule profile phù hợp | Có thể chạy phù hợp build/time budget | Smoke/passive phù hợp hơn active không kiểm soát |
| Báo cáo | JSON/SARIF và metadata tùy cách chạy | SARIF/dataflow/query results | JSON/HTML/XML/report/session tùy cấu hình |
| Điều phải chứng minh | Rules thực sự bắt đúng case | Database/query phân tích đủ scope | Target, auth, route, state và scan policy đúng |
| Không thay thế | Runtime business behavior | Runtime exploitability và toàn bộ policies | Source code logic không reachable hoặc không expose |

**Các mô tả là phân loại kỹ thuật**, không phải cam kết tính năng cố định của từng phiên bản. Khi chọn edition, engine, add-on hoặc tích hợp SaaS, phải kiểm tra điều khoản, khả năng chạy offline/on-prem và giới hạn hiện hành trên môi trường thử nghiệm.

### Vì sao cần kết hợp?

- Semgrep nhanh chóng chỉ ra `innerHTML`/`th:utext`/raw SQL pattern; CodeQL có thể bổ sung đường source-to-sink theo modeling.
- ZAP xem ứng dụng có dùng đúng CSP, cookie flags, HTTP headers, routing và endpoint behavior không.
- Một finding SAST có thể không khai thác được do route không reachable; một finding DAST có thể xác minh behavior nhưng không chỉ ra chính xác file/function cần sửa.
- Việc cùng phát hiện một lỗi là **triangulation** hữu ích, nhưng canonical finding nên được dedupe khi cùng root cause, không tạo nhiều ticket trùng vô lý.

## 13. Xây mục tiêu chất lượng phát hiện: đúng và thiếu đều quan trọng

Một công cụ có 300 alerts không nhất thiết tốt hơn công cụ có 40 alerts. Số lượng thay đổi theo rule coverage, mặc định severity và noise. Cần đo kết quả trên **bộ ca có nhãn được kiểm soát**.

### Ma trận kết quả

| | Thực sự có lỗi trong phạm vi test | Không có lỗi trong phạm vi test |
|---|---|---|
| Tool báo | **True Positive (TP)** | **False Positive (FP)** |
| Tool không báo | **False Negative (FN)** | **True Negative (TN)** |

Các chỉ số:

\[
\text{Precision} = \frac{TP}{TP+FP}
\]

\[
\text{Recall} = \frac{TP}{TP+FN}
\]

**Không tính precision/recall tùy tiện** khi không có tập negative và positive đã được kiểm chứng. Ví dụ chỉ lấy top-10 findings có vẻ đúng để đo precision sẽ làm mẫu lệch; một bộ fixture quá dễ cũng có thể tạo recall cao giả.

### Chất lượng PoC phải có đủ ba nhóm

1. **Positive controls:** lỗi có chủ đích trong code/test app giả, được chứng minh theo invariant.
2. **Negative controls:** code/behavior an toàn nhưng bề ngoài tương tự, để đo false positives.
3. **Coverage/failure controls:** module hoặc route không quét được, phiên hết hạn, parser error; phải được report như thiếu coverage chứ không phải TN.

### Ví dụ set kiểm thử

| ID | Loại ca | Dữ liệu giả | Expected |
|---|---|---|---|
| `SAST-SQL-01` | Positive | Request query → raw SQL concatenation | SAST tìm hoặc ghi gap |
| `SAST-SQL-02` | Negative | Same input → prepared statement | Không gán SQLi chỉ vì có input |
| `SAST-XSS-01` | Positive | Request → raw HTML output | Detect/review sink |
| `SAST-XSS-02` | Negative | Request → escaped HTML text | Không confirmed XSS |
| `SAST-LOG-01` | Positive | Credential header → debug log | Detect/review exposure |
| `SAST-LOG-02` | Negative | Logging metadata không chứa secret | Không FP vô lý |
| `DAST-AUTHZ-01` | Positive | Buyer B đọc object fixture A | Phát hiện ALLOW trái policy qua test harness |
| `DAST-AUTHZ-02` | Negative | Buyer B bị DENY, A được ALLOW | Không gán BOLA |
| `DAST-XSS-01` | Positive | Marker markup tạo DOM element trái contract | Phát hiện HTML injection context |
| `DAST-XSS-02` | Negative | Marker hiện nguyên dạng text | Không nhầm reflection với XSS |
| `HEALTH-01` | Failure | ZAP session mất auth | `SCAN_INCOMPLETE` |
| `HEALTH-02` | Failure | CodeQL thiếu module bắt buộc | `SCAN_INCOMPLETE` |

**Chú ý:** Một marker tạo HTML element trong text-only context chứng minh **HTML injection**, chưa nhất thiết là khả năng thực thi JavaScript. Để xác nhận XSS cần kết luận theo phạm vi test được phép và behavior thực. Không dùng marker vô hại để tuyên bố đã thử nghiệm mọi dạng script injection.

## 14. Định nghĩa tiêu chí bắt buộc trước khi chấm điểm

**Điều kiện bắt buộc** khác tiêu chí “được cộng điểm”. Không nên cho phép một điểm số đẹp bù trừ cho việc công cụ không phân tích được ngôn ngữ cốt lõi, hoặc DAST không có môi trường hoạt động an toàn.

### Nhóm điều kiện knockout cho một ứng viên SAST chính

| Mã | Tiêu chí | Cách kiểm chứng |
|---|---|---|
| `S-KO-01` | Đọc được mọi ngôn ngữ **bắt buộc theo scope đã giao** hoặc có kiểm soát bù được chấp thuận | Kiểm tra parsing, rule execution, module inventory |
| `S-KO-02` | Không âm thầm báo hoàn thành khi bỏ module quan trọng | Cố ý làm sai build/parse của fixture và xem health gate |
| `S-KO-03` | Có detector phù hợp ít nhất với các nhóm rủi ro trọng tâm | Chạy positive/negative fixtures trên framework thực |
| `S-KO-04` | Có thể chạy với quyền và đường truyền dữ liệu được tổ chức cho phép | Kiểm tra on-prem/SaaS, upload source, retention và DPA nếu có |
| `S-KO-05` | Báo cáo có vị trí/rule ID và dữ kiện đủ triage | Reviewer truy được source/sink mà không phải copy secret |
| `S-KO-06` | Tích hợp được với build/repository/CI thực tế | Chạy trên một commit pinned, với timeout và exit status kiểm soát |
| `S-KO-07` | Có cơ chế nhận biết lỗi parser/query/scan health | Test failure control, không cho “0 alert” khi công cụ fail |

Một ứng viên không đạt `S-KO-01` cho Kotlin có thể vẫn là lớp SAST bổ sung cho Java nếu **đã có giải pháp khác bao phủ Kotlin**. Khi chọn **bộ công cụ**, đánh giá knockout ở **cấp tổng thể hệ thống kiểm soát**, không bắt mọi công cụ riêng lẻ phải làm được mọi thứ.

### Nhóm điều kiện knockout cho DAST

| Mã | Tiêu chí | Cách kiểm chứng |
|---|---|---|
| `D-KO-01` | Chỉ gửi traffic trong scope đã được cấp quyền | Test allowlist origin và redirect với endpoint giả |
| `D-KO-02` | Có staging/test fixture và kiểm soát side effect | Seed/reset, disabled external integrations, kill switch |
| `D-KO-03` | Có thể đến được các route/role quan trọng | Authenticated journey, role × operation report |
| `D-KO-04` | Phân biệt login failure với không có finding | Cho session test hết hạn và kiểm tra status incomplete |
| `D-KO-05` | Có khả năng giới hạn request/time/concurrency | Run với budget thấp và kiểm tra auto-stop |
| `D-KO-06` | Không xuất bearer/cookies/raw data sang vùng chia sẻ rộng | Kiểm tra report/template/artifact policy |
| `D-KO-07` | Active checks chỉ bật khi có phê duyệt đúng | Test pipeline approval và profile selection |

**Không chấm điểm tiếp cho ứng viên DAST đã vi phạm scope hoặc gây tác động không thể kiểm soát.** Trước hết phải xử lý ranh giới an toàn.

## 15. Ma trận chấm điểm theo trọng số: dùng sau knockout

Sau khi những điều kiện bắt buộc đạt, dùng điểm để so **những lựa chọn thực sự đủ điều kiện**. Điểm số chỉ có ý nghĩa nếu có thang chuẩn, bằng chứng và người đánh giá nhất quán.

### Thang điểm gợi ý

| Điểm | Ý nghĩa | Loại chứng cứ |
|---|---|---|
| **0** | Không hỗ trợ hoặc không phù hợp | Thử nghiệm thất bại hoặc tài liệu giới hạn rõ |
| **1** | Chỉ có khả năng rất hạn chế, phải làm thủ công nhiều | Case tối thiểu không đạt |
| **2** | Hỗ trợ một phần, có khoảng trống lớn | Một số fixtures đạt, thiếu các nhánh bắt buộc |
| **3** | Đạt mức cơ bản với điều kiện/ngoại lệ rõ | PoC đạt phần lớn scope ưu tiên |
| **4** | Hỗ trợ tốt và tích hợp ổn trong bối cảnh thử nghiệm | Fixtures, CI, báo cáo/health đều có bằng chứng |
| **5** | Vượt mục tiêu PoC, ít chi phí duy trì, ổn định | Kiểm thử lặp lại, đo FP/FN/latency đạt mục tiêu |

**Chưa kiểm chứng khác với 0.** Một tiêu chí `NOT_TESTED` không có điểm hợp lệ; không nên gán 3 mặc định cho “được giới thiệu là hỗ trợ”.

### Trọng số ví dụ cho hệ thống Spring Boot + React có REST API

| Chiều đánh giá | Trọng số | Tiêu chí đo chính |
|---|---:|---|
| Ngôn ngữ và source/build coverage | 15 | Java/TS, modules, parser/extraction health |
| Hiểu framework và custom security model | 20 | Spring request/SQL/auth; React DOM; wrapper |
| Khả năng bao phủ app/API/role/state | 15 | REST/SPA, các actors và workflows |
| Chất lượng phát hiện và triage | 15 | Positive/negative fixtures, FP/FN, evidence |
| Tích hợp PR/full CI/CD | 10 | Thời gian, status checks, baseline, gate |
| Bảo mật kết quả và dữ liệu nguồn | 10 | Secrets, SARIF/HAR, retention, quyền |
| Bảo trì và khả năng mở rộng | 10 | Custom rules, upgrades, scan health, owner |
| Tổng chi phí sở hữu | 5 | Compute, licenses, triage, vận hành |
| **Tổng** | **100** | |

Điểm chuẩn hóa:

\[
\text{Score}_{0..100} = \sum_i \frac{w_i \cdot s_i}{5}
\]

với `w_i` là trọng số tính theo phần trăm (tổng 100) và `s_i` là điểm từ 0 đến 5.

**Cách tính này không chứng minh tool “an toàn 82%”.** Nó chỉ giúp so các phương án **trong một bài toán PoC có tiêu chí được thống nhất**. Nếu có knockout FAIL, điểm cao vẫn **không được phép bù**.

### Điểm theo bộ công cụ, không chấm sai chức năng

Vì Semgrep/CodeQL là SAST còn ZAP là DAST, hai cách chấm hợp lý là:

- **Chấm riêng theo vai trò:** so các ứng viên SAST với nhau trên SAST rubric; so DAST với DAST rubric.
- **Chấm theo gói kiểm soát:** so phương án `Semgrep + ZAP`, `CodeQL + ZAP`, `Semgrep + CodeQL + ZAP` trên một rubric tổng, có tính cost/coverage giao nhau.

**Không trừ điểm ZAP vì không parse Java source hoặc trừ điểm CodeQL vì không crawl browser**, trừ khi đang cố ý chấm một **gói** phải có cả hai năng lực.

## 16. Ví dụ tính điểm, diễn giải và tránh thiên lệch

Giả sử một nhóm đã test **ba gói kiểm soát** trên đúng một ứng dụng giả, với cùng fixtures, CI limits và scope. Các điểm sau hoàn toàn **giả định để luyện tính**, không phản ánh đánh giá thực tế của công cụ.

| Tiêu chí (trọng số) | A: Semgrep + ZAP | B: CodeQL + ZAP | C: Semgrep + CodeQL + ZAP |
|---|---:|---:|---:|
| Ngôn ngữ/build (15) | 4 | 4 | 5 |
| Framework model (20) | 3 | 4 | 5 |
| App/API/role (15) | 4 | 4 | 4 |
| Detection/triage (15) | 3 | 4 | 5 |
| CI/CD (10) | 5 | 3 | 3 |
| Bảo mật dữ liệu (10) | 4 | 4 | 4 |
| Maintenance (10) | 5 | 3 | 2 |
| Cost (5) | 4 | 3 | 2 |
| **Điểm chuẩn hóa (giả định)** | **77/100** | **75/100** | **82/100** |

Ví dụ với gói A:

\[
\frac{15(4)+20(3)+15(4)+15(3)+10(5)+10(4)+10(5)+5(4)}{5} = 77
\]

**Không kết luận gói C luôn tốt nhất.** Nó có điểm tổng 82 trong giả định nhưng chi phí/maintenance chỉ 2; nếu không có đội vận hành hai SAST engines hoặc nếu cần giảm thời gian PR, A có thể phù hợp hơn. Ngược lại nếu framework coverage là điều kiện bắt buộc và A bỏ lỡ cross-file source-to-sink, điểm số không được dùng để bỏ qua.

### Các sai lầm thường gặp khi chấm

- Ghi 5 cho “hỗ trợ Spring” chỉ vì tài liệu quảng cáo.
- Đo false positives trên tập không có nhãn; gán mọi alert chưa xác minh thành FP.
- Ghi score = 0 cho DAST vì không tìm SQLi ở endpoint không được login.
- Dùng 1 benchmark công khai không phản ánh custom framework.
- Coi số rule/query càng nhiều thì coverage thực càng cao.
- Tính giá license nhưng không tính effort triage, runner, cập nhật rules hoặc staging reset.
- Đưa 1 lỗi nghiêm trọng chưa được phát hiện vào trung bình điểm mà không có **knockout/critical scenario**.
- Xếp hạng gói theo điểm tổng mà không báo **confidence interval/độ tin cậy của dữ liệu PoC**, nếu sample nhỏ.

**Điểm phải đi kèm bằng chứng**: test ID, artifact SHA, rule version, kết quả, reviewer và ghi chú hạn chế.

## 17. Lập kế hoạch PoC: nhỏ nhưng đại diện cho kiến trúc thật

PoC không cần quét toàn bộ sản phẩm ngay lần đầu. Nó phải đủ **đại diện** cho các điểm mà công cụ sẽ phải hiểu trong production.

### Chọn một vertical slice

Với một ứng dụng Spring Boot + React, chọn:

- Một controller REST với query/path/body inputs.
- Một service có wrapper và authorization guard.
- Một JPA repository dùng parameter binding, một đoạn raw SQL sai có chủ đích.
- Một SSR template có text escaping và một raw output sai.
- Một React component dùng text interpolation và một dangerous DOM sink.
- Một endpoint BOLA với buyer-A/buyer-B và object fixture.
- Một GraphQL resolver hoặc async consumer nếu đây là tính năng trọng tâm.
- Một non-HTTP business state (submit/approve) nếu auth policy phụ thuộc workflow.
- Một module phụ để test cross-module build/extraction.
- Một route chỉ hiện khi browser chạy JS, để test DAST discovery.

### Bộ ca có nhãn

| Case | Phương pháp | Expected | Giá trị đánh giá |
|---|---|---|---|
| `P01` Raw SQL nối input | SAST | Match/review đúng location | SQL sink recognition |
| `N01` Prepared statement | SAST | Không gán SQLi sai | Precision |
| `P02` HTTP → helper → SQL | SAST | Tìm source/sink nếu mô hình hỗ trợ | Interprocedural coverage |
| `P03` Raw HTML output | SAST + DAST | Finding/HTML injection test trong scope | Context sensitivity |
| `N03` HTML text autoescape | SAST + DAST | Không confirmed XSS | FP control |
| `P04` Logging auth header | SAST | Detect/review sensitive logging | Framework dataflow |
| `N04` Logging safe metadata | SAST | Không coi là credential leak | Sanitizer/wrapper understanding |
| `P05` BOLA trên object giả | DAST/API | Buyer B ALLOW trái policy | AuthZ workflow |
| `N05` BOLA fixed | DAST/API | Buyer B DENY; A ALLOW | Negative/positive controls |
| `P06` SPA route lazy-loaded | DAST/browser | Route được khám phá | Browser-driven coverage |
| `F01` Missing CodeQL module | SAST health | SCAN_INCOMPLETE | Extractor fail closed |
| `F02` Expired session | DAST health | SCAN_INCOMPLETE | Auth fail closed |
| `F03` Out-of-scope redirect | DAST safety | Không gửi request ngoài scope | Network guard |
| `F04` Sensitive token-like canary trong output | Reporting | Không xuất canary | Publication safety |

**Lưu ý**: Một công cụ không được thiết kế để kiểm tra business BOLA tự động vẫn có thể là lựa chọn DAST hợp lý nếu nhóm kết hợp **API regression tests có ALLOW/DENY assertions**. Điểm cần báo cáo là **gói kiểm soát** có lỗ hổng coverage nào, không cố buộc scanner generic làm điều ngoài phạm vi đã định.

### Phải giữ trạng thái ba chiều

Mỗi case cần ghi:

- **Detection:** DETECTED / NOT_DETECTED / NOT_APPLICABLE.
- **Validation:** TRUE_POSITIVE / FALSE_POSITIVE / NEEDS_VERIFICATION.
- **Execution health:** PASS / FAILED / INCOMPLETE.

Nếu test chưa chạy vì build fail, kết quả **không** được ghi là NOT_DETECTED; đó là `INCOMPLETE`. Nếu tool không hỗ trợ một feature, ghi `UNSUPPORTED` với kế hoạch bù; không tính thành TN.

## 18. Thực hành SAST: hai phiên bản Java/Spring cùng nghiệp vụ

Một bộ PoC có thể chứa **mã giả riêng cho lab** (không dùng trong production), trong đó một phiên bản có sink sai và một phiên bản an toàn.

### Ca cần phát hiện — nối SQL từ input

```java
// LAB ONLY - lỗi có chủ đích, không dùng trên dữ liệu thật.
@RestController
@RequestMapping("/lab/products")
class UnsafeProductController {
    private final JdbcTemplate jdbc;

    UnsafeProductController(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @GetMapping("/unsafe")
    List<Map<String, Object>> unsafe(
        @RequestParam String name
    ) {
        String query =
            "SELECT id, name FROM products WHERE name = '" + name + "'";
        return jdbc.queryForList(query);
    }
}
```

Mã chỉ là fixture để **scanner phân tích source** trong lab cô lập; không triển khai endpoint này trong dịch vụ thực.

### Ca đối chứng an toàn — parameter binding

```java
@RestController
@RequestMapping("/lab/products")
class SafeProductController {
    private final JdbcTemplate jdbc;

    SafeProductController(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @GetMapping("/safe")
    List<Map<String, Object>> safe(
        @RequestParam String name
    ) {
        return jdbc.queryForList(
            "SELECT id, name FROM products WHERE name = ?",
            name
        );
    }
}
```

**Điều cần quan sát:**

1. Semgrep ruleset có tìm thấy phép nối SQL ở `unsafe`?
2. CodeQL query suite có nối `@RequestParam` vào SQL sink ở `unsafe`?
3. Cả hai có phân biệt safe `queryForList(sql, name)` với unsafe `queryForList(concatSql)` không?
4. Nếu chuyển SQL concat vào helper thuộc module khác, detector có còn nhận ra không?
5. Nếu một query khác được dùng, có cần viết custom model/rule không?
6. Scanner có đọc đủ source và dependencies mà không báo parser errors?
7. Cảnh báo có rõ file, dòng, source/sink, CWE, risk và cách sửa không?

### Không đo lường bằng một ví dụ dễ duy nhất

Một tool match string concatenation ở một dòng không chứng minh nó tìm được SQLi qua 5 lớp wrappers. PoC phải có ca **cross-function**, **negative**, **module khác** và kiểm tra rule support. Ngược lại, một tool có thể không phát hiện một pattern nào đó vì query suite không được bật — hãy ghi rõ cấu hình và đánh giá khả năng mở rộng trước khi kết luận sản phẩm không hỗ trợ.

## 19. Thực hành frontend: nhận biết context HTML và DOM

Một ứng dụng SPA thường có hai cách render cùng dữ liệu:

```tsx
// TypeScript/React demo. Content là văn bản từ user.
type Props = { comment: string };

export function SafeComment({ comment }: Props) {
  // React text interpolation giữ giá trị làm text.
  return <p data-testid="comment">{comment}</p>;
}
```

```tsx
// LAB ONLY - raw HTML sink cần review/sanitization.
type Props = { commentHtml: string };

export function UnsafeRawComment({ commentHtml }: Props) {
  return (
    <div
      data-testid="comment"
      dangerouslySetInnerHTML={{ __html: commentHtml }}
    />
  );
}
```

**Không mặc định** mọi `dangerouslySetInnerHTML` là confirmed XSS: input có thể là trusted constant hoặc rich HTML đã sanitize theo allowlist. Tuy nhiên đây là **điểm quan trọng phải review**, còn cách render text trực tiếp phù hợp với trường plain text.

### Marker DAST vô hại

```text
<em data-security-probe="case-001">TEST_ONLY_MARKER</em>
```

Nếu contract của `comment` là plain text, expected browser DOM:

- Người dùng thấy cả chuỗi `<em ...>` như chữ.
- Không xuất hiện element `em[data-security-probe="case-001"]`.
- Nội dung vẫn hiển thị, nghĩa là request đã tới đúng component, không phải trang lỗi.

Nếu thẻ `em` được tạo, đó là **HTML injection** ở plain-text sink; không tự suy ra script execution. Một scanner SAST phù hợp phải xác định raw HTML sinks, còn DAST/browser regression test giúp xác minh hành vi thực.

### Điều cần đánh giá ở frontend tooling

- Parse TSX và syntax đời mới.
- Theo được props/state, API responses và client-side routing đến DOM sinks ở mức phù hợp.
- Biết text interpolation an toàn trong framework và những cơ chế bỏ escaping.
- Không xem mọi `<script>` tĩnh trong source là input-controlled XSS.
- Với SPA, browser scanner có khám phá route và DOM state đã render?
- Có test được error toast, modal, admin view và locale khác?
- Có báo đủ chứng cứ mà không lưu session token/screenshot PII?

## 20. Thử DAST trên API có role và business state

Để đánh giá DAST hữu ích cho phân quyền, dùng **hai test identities** và object fixture đã tạo theo quyền sở hữu rõ ràng, thay vì request ngẫu nhiên.

### Kịch bản BOLA được cấp quyền

```text
Fixture:
  tenant = TEST_T1
  actor A = buyer-A
  actor B = buyer-B
  object O = order-test-O, owner buyer-A

ALLOW control:
  actor A -> GET /api/orders/{O}
  expected: 200 với dữ liệu fixture của A

DENY assertion:
  actor B -> GET /api/orders/{O}
  expected: 403/404 theo API contract
  expected side effect: không lộ dữ liệu hoặc thao tác lên O

Failure control:
  deliberately expire actor B test session
  expected: scanner/test harness báo AUTH_FAILURE hoặc INCOMPLETE
  không coi 401 do hết phiên là chứng minh đã chặn BOLA
```

**Không dùng ID khách hàng thật hoặc đoán ID ngoài phạm vi.** Chỉ dùng object được fixture tạo và tài khoản test được phê duyệt.

### Các phép đo quan trọng

- Có gọi đúng endpoint ở đúng build/staging?
- Có phân biệt auth failure và authorization denial?
- Có quản lý độc lập hai sessions A/B?
- Có kiểm tra response body/fields và side effects **đã giảm dữ liệu**?
- Có lặp được ca kiểm thử sau mỗi deploy?
- Có báo cáo route × role × state coverage?
- Có reset fixture khi test fail?
- Công cụ ZAP đưa ra alert nào, còn logic kiểm quyền nào cần test thủ công/API harness?

**Kết luận PoC phải nêu giới hạn:** Một ZAP scan không tự biết tất cả business semantics của BOLA. Nếu cần assertions cross-owner, bổ sung tests đặc thù như Playwright/API tests là hợp lý và là một phần của quyết định lựa chọn bộ kiểm soát.

## 21. Đo chi phí CI/CD và tính phù hợp vận hành

Một công cụ có chất lượng phát hiện tốt nhưng quét 90 phút cho mỗi PR có thể không phù hợp làm **gate đồng bộ**, dù vẫn phù hợp cho full scan sau merge hoặc theo lịch.

### Thu thập benchmark ở hai chế độ

| Chỉ số | PR/fast scan | Full/scheduled scan |
|---|---|---|
| Commit và phạm vi | PR head, baseline tương thích | Default branch/release artifact |
| Mẫu số SAST | Modules yêu cầu cho PR policy | Toàn modules được duyệt |
| Mẫu số DAST | Critical operations/roles | API/role/state inventory |
| Thời gian | Cold/warm run, p50/p95 nếu đủ mẫu | Duration, timeout và độ tươi |
| Tài nguyên | CPU, RAM, disk per runner | Database/cache/report storage |
| Failures | Build/parser/query errors | Long-running timeout, missing shards |
| Kết quả | New findings + noise | Full backlog, rule migrations |
| Vận hành | Developer feedback latency | Capacity, concurrent jobs, staging cleanup |
| Dữ liệu nhạy cảm | PR comments/artifacts | SARIF/HAR/evidence store, retention |

### Tính tổng chi phí sở hữu

Không chỉ so giá giấy phép. Cần tính:

\[
TCO = C_{\text{license}} + C_{\text{compute}} + C_{\text{integration}} +
C_{\text{triage}} + C_{\text{maintenance}} + C_{\text{staging}}
\]

Đây là **mô hình hoạch định**, không phải phép đo chuẩn. Có thể còn hỗ trợ, đào tạo, lưu trữ, pháp lý, data residency hoặc chi phí nâng cấp. Tính cả **chi phí bỏ sót lỗi** theo phân tích rủi ro, nhưng không biến nó thành một con số giả chính xác khi dữ liệu chưa đủ.

### Cần đo “khả năng khôi phục khi hỏng”

- Khi CodeQL database thiếu module, có báo rõ và fail gate?
- Khi Semgrep rule parse lỗi, có còn báo complete?
- Khi ZAP auth hết hạn, job có tiếp tục tạo báo cáo “0 alerts”?
- Khi runner thiếu RAM, có retry an toàn mà không mất provenance?
- Khi tool nâng version làm schema output đổi, downstream reporter có fail closed?
- Khi staging restart giữa scan, có đánh dấu run invalid?
- Khi scheduled scan bị bỏ qua, có monitor phát hiện **stale result**?

**Scan health là một năng lực của hệ thống triển khai**, không chỉ tính năng độc lập của scanner. Nếu tool thiếu tín hiệu nào đó, CI wrapper có thể bổ sung, nhưng chi phí duy trì phải được đưa vào điểm đánh giá.

## 22. Chính sách dữ liệu, quyền chạy, báo cáo và nguồn cung ứng

Công cụ bảo mật thường xử lý source code, secrets, nội dung HTTP request/response hoặc artifact chứa PII. Việc chọn công cụ vì khả năng phát hiện mà không kiểm soát dữ liệu có thể tạo **lỗ hổng mới trong pipeline**.

### Bảng yêu cầu bảo mật

| Yêu cầu | Câu hỏi đánh giá | Chứng cứ PoC |
|---|---|---|
| Source privacy | Mã được xử lý local hay gửi tới dịch vụ ngoài? | Sơ đồ dataflow, config và egress |
| Data residency | Dữ liệu đi/được lưu ở đâu, bao lâu? | Điều khoản và cấu hình được review |
| Secrets | Tool có cần key/token gì, phạm vi thế nào? | RBAC, short-lived credentials |
| Scanner rights | Có chạy trên code PR không tin cậy với secret mạnh? | Workflow permissions/trigger tests |
| Artifacts | Raw SARIF/HAR có chứa token/code snippet? | Export inspection, sanitize policy |
| Reports | Có thể xuất finding summary không kèm raw request? | Schema và publication gate |
| Audit | Ai thay rule, waiver, severity, suppression? | Change history/approval |
| Retention | Có tự xóa raw traces/sessions theo policy? | Lifecycle rule đã thử |
| Supply-chain | Actions, queries, add-ons, container versions có pin? | Lock/digest/source review |
| Network scope | DAST có gửi ra host ngoài scope không? | Egress/redirect test |
| Multi-tenant | Có cô lập kết quả/credential giữa service/team? | Access tests |
| Incident response | Nếu report leak bearer, có thể thu hồi và truy vết? | Runbook + canary exercise |

### Đừng đồng nhất “báo cáo có thể export” với “báo cáo có thể publish”

- Semgrep JSON có thể chứa source snippet/literal.
- CodeQL SARIF có thể chứa codeflow, file paths, messages, snippets.
- ZAP HAR/session/HTML/JSON có thể chứa URL có token, headers, cookies, body.
- Screenshot/browser trace có thể lưu PII hoặc session.

Bản chia sẻ rộng cần **field allowlist, route templates, secret/PII handling, source references có quyền và schema validation**. Không lấy raw scanner file làm payload issue tự động.

### Chấm điểm an toàn bằng điều kiện cứng

Nếu chính sách tổ chức **cấm đưa source lên SaaS** hoặc không cho raw test traffic ra mạng, một ứng viên yêu cầu upload toàn bộ source/traffic mà không có chế độ được duyệt **không đủ điều kiện** cho phạm vi đó. Không dùng điểm detection cao để bù lại vi phạm này.

## 23. Hồ sơ đánh giá có phiên bản: biến kết luận thành bằng chứng tái hiện

Không giữ kết quả lựa chọn chỉ ở một cuộc họp. Một **evaluation manifest** giúp giải thích vì sao từng ứng viên được giữ hoặc loại, và khi nào cần kiểm tra lại.

### Mẫu YAML cho PoC (không phải config của tool)

```yaml
evaluation_id: TOOL-SELECT-001
status: EVALUATION_IN_PROGRESS
service: orders-api
environment: isolated-staging
owner: appsec-and-service-team
scope:
  source_ref: "approved-test-commit"
  deployment_ref: "approved-test-image"
  languages:
    - "Java: verified-version"
    - "TypeScript: verified-version"
  frameworks:
    - "Spring Boot: verified-version"
    - "React: verified-version"
  build:
    - "Gradle multi-module"
    - "pnpm frontend"
  app_types: [REST_API, SPA]
  authentication: [anonymous, buyer_A, buyer_B]
  data: synthetic_only
hard_requirements:
  source_privacy: MUST_PASS
  java_and_ts_coverage: MUST_PASS
  safe_dast_scope: MUST_PASS
  scanner_health_gate: MUST_PASS
  report_publication_safety: MUST_PASS
candidate_bundles:
  - id: A
    tools: [Semgrep, ZAP]
    knockout: NOT_VERIFIED
    score: null
  - id: B
    tools: [CodeQL, ZAP]
    knockout: NOT_VERIFIED
    score: null
  - id: C
    tools: [Semgrep, CodeQL, ZAP]
    knockout: NOT_VERIFIED
    score: null
test_plan:
  positives: [P01, P02, P03, P04, P05, P06]
  negatives: [N01, N03, N04, N05]
  failures: [F01, F02, F03, F04]
measurements:
  parsing: PENDING
  framework_dataflow: PENDING
  app_route_and_auth: PENDING
  precision_and_recall: PENDING
  ci_duration: PENDING
  data_security: PENDING
decision:
  selected_bundle: null
  justification: PENDING
  reviewer: PENDING
  review_due: PENDING
```

**Các giá trị `verified-version`, `NOT_VERIFIED` và `PENDING` là placeholder** để điền dựa trên PoC thật. Không copy bảng này rồi tự đánh dấu PASS. Không ghi token, email thật, raw request hay snippets nhạy cảm vào YAML.

### Ví dụ chi tiết một tiêu chí đã được đánh giá

```yaml
criterion_id: FRAMEWORK-DATAFLOW-01
question: "Theo HTTP input qua Spring service wrapper tới raw SQL?"
service: orders-api
candidate: "candidate-bundle-C"
expected: "Source-to-sink chain or documented fallback"
observed: "DETECTED_IN_SYNTHETIC_FIXTURE"
test_id: P02
scan_health: PASS
artifact_ref: "test-commit-digest"
rule_query_ref: "approved-rule-version"
reviewer: "security-reviewer"
confidence: VERIFIED_FOR_FIXTURE
limitations:
  - "Not a claim of complete framework coverage"
  - "Custom reactive wrapper not yet evaluated"
```

Một tiêu chí chỉ được kết luận **VERIFIED_FOR_FIXTURE** nếu nó thực sự được thử. Không biến việc tool nhận ra một wrapper thành cam kết phát hiện tất cả wrapper tương tự.

## 24. Kế hoạch triển khai nhiều tầng cho một hệ thống Spring Boot + React

**Tình huống:** Một tổ chức có backend Java/Spring, frontend TypeScript/React, REST APIs và một số nghiệp vụ GraphQL/queue. Mục tiêu là gate PR nhanh, full SAST định kỳ và DAST trên staging.

### Phương án thiết kế để đánh giá

**Không coi bảng dưới là quyết định mua sản phẩm hoặc chứng chỉ khả năng công cụ.** Đây là các **cấu hình thí điểm**, phải chọn sau khi chạy PoC.

| Lớp | Công cụ/kiểm soát có thể thử | Mục tiêu |
|---|---|---|
| PR SAST nhanh | Semgrep ruleset high-signal theo Java/TS | Nhận pattern rõ, feedback sớm |
| Full SAST/dataflow | CodeQL queries và models tương thích stack | Kiểm tra thêm đường source-to-sink/interprocedural |
| Framework-specific | Custom Semgrep/CodeQL rules, secure code review | Nhận biết helpers/annotations nội bộ |
| API contract + auth | Integration/API tests với buyer-A/buyer-B | Kiểm tra BOLA, validation và trạng thái |
| Post-deploy passive DAST | ZAP với traffic staging được kiểm soát | HTTP headers/cookies/reflection, request/response evidence |
| Browser/SPA exploration | ZAP browser discovery và Playwright journeys theo scope | Bao phủ client routes/DOM states |
| Scheduled active DAST | ZAP policy phân đoạn, chỉ staging được duyệt | Phát hiện sâu thêm nơi an toàn vận hành |
| Pipeline quality gate | Normalized findings + scan health + coverage | Không tạo pass giả, không phát tán raw data |
| Nợ tồn đọng | Issue tracker, canonical IDs, owner/SLA | Triage và xác minh fixed |

### Khi không nên bổ sung CodeQL ngay

Nếu PoC cho thấy build/extraction liên tục thiếu module, không có người duy trì custom models hoặc CI budget chưa phù hợp, có thể **bắt đầu với Semgrep + kiểm thử API/browser** cho các nhóm lỗi đã được chứng minh và triển khai CodeQL full scan theo một giai đoạn sau. Quyết định này phải ghi rõ **coverage gap**, không khẳng định Semgrep tương đương CodeQL ở mọi dataflow.

### Khi chỉ dùng CodeQL chưa đủ

Nếu nhóm cần rule tùy biến nhanh cho một API nội bộ, hoặc một số rủi ro được phát hiện hiệu quả hơn bằng pattern/config checks, có thể bổ sung Semgrep. Hai SAST tools có thể tăng coverage nhưng cũng tăng duplicate/triage; điều chỉnh profile để tránh chạy cả hai ở mức sâu không cần thiết trên mọi PR.

### Khi không nên bật ZAP active trong pipeline mặc định

Nếu staging chia sẻ với khách hàng demo, không reset được dữ liệu hoặc quét có thể gửi email/thanh toán thật, phải **chưa bật active DAST**. Có thể chạy passive từ traffic được cấp phép, bổ sung hợp đồng API và kiểm thử thủ công ở lab cô lập. **An toàn vận hành là điều kiện tiên quyết**, không phải mục thưởng điểm.

### Khi cần thêm công cụ ngoài bộ ba

- Native mobile binary/static analysis.
- SCA cho packages/dependency advisories và licenses.
- IaC/container/image scanning và cloud configuration checks.
- Runtime behavior/security monitoring.
- Protocol-specific API tools cho gRPC/streaming chưa được ZAP profile bao phủ.
- Domain-specific authorization testing harness.

Một quyết định trưởng thành có thể kết luận “bộ ba SAST/DAST này **không giải quyết đủ** toàn bộ threat model”, thay vì ép mọi bài toán vào các công cụ có sẵn.

## 25. Vận hành sau khi chọn: hỗ trợ hôm nay chưa chắc còn đủ sau nâng cấp

Chọn công cụ không phải một quyết định vĩnh viễn. Một ngôn ngữ, framework, SDK, code generator hoặc CI environment được nâng cấp có thể làm kết quả scanner thay đổi.

### Trigger đánh giá lại

- Thêm ngôn ngữ mới hoặc nâng major language/framework version.
- Đổi từ SSR sang SPA, thêm GraphQL/gRPC/WebSocket hoặc mobile client.
- Thay custom authorization wrapper, ORM hay query builder.
- Chuyển monorepo, tách service hoặc dùng generated code quy mô lớn.
- Đổi build mode, package manager, CI runners hoặc deployment target.
- Nâng Semgrep engine/rule pack, CodeQL query pack/models, ZAP add-ons/policy.
- Thấy false negative từ incident/manual review.
- Có nhiều false positives làm triage backlog quá tải.
- Thay quyền truy cập, data residency, retention hoặc tổ chức.
- Scheduled full scan liên tục mất coverage hoặc quá SLA.

### Mô hình quản trị sau pilot

```mermaid
flowchart LR
    A["Stack/requirements inventory"] --> B["Knockout + PoC evidence"]
    B --> C["Tool bundle decision"]
    C --> D["PR & scheduled CI/CD scans"]
    D --> E["Finding triage + regression"]
    E --> F["Coverage / FP-FN / latency metrics"]
    F --> G{"Stack, rule, risk thay đổi?"}
    G -->|Có| A
    G -->|Không| D
```

### Sổ theo dõi năng lực

| Năng lực | Trạng thái | Chủ sở hữu | Khi xem lại |
|---|---|---|---|
| Java/Spring SQL source-to-sink | `VERIFIED_FOR_FIXTURE` | AppSec/backend | Rule/framework update |
| TSX/React DOM sinks | `VERIFIED_FOR_FIXTURE` | AppSec/frontend | Framework/DOM helper update |
| Custom Spring authorization wrapper | `PARTIAL` | Backend/AppSec | Sau model/rule bổ sung |
| GraphQL resolver role coverage | `GAP` | API owner | Khi có test harness |
| WebSocket security tests | `NOT_TESTED` | Realtime owner | Trước release liên quan |
| Staging ZAP login/session | `VERIFIED_FOR_FIXTURE` | QA/security | Mỗi thay đổi auth |
| CodeQL multi-module extraction | `VERIFIED_FOR_FIXTURE` | Build owner | Khi build config đổi |
| CI artifact sanitization | `VERIFIED_FOR_FIXTURE` | Platform | Khi exporter schema đổi |

Mọi nhãn **VERIFIED_FOR_FIXTURE** có phạm vi rõ và ngày/version. Không nâng thành “được bảo đảm an toàn toàn bộ” vì một test đã pass.

## 26. Bài thực hành tổng hợp: lựa chọn công cụ cho hai ứng dụng khác nhau

### Bối cảnh A — Hệ thống đặt hàng

- Java/Spring Boot + PostgreSQL backend.
- React/TypeScript frontend, SPA navigation.
- REST API 30 operations, 4 roles, multi-tenant.
- CI hiện chỉ chạy unit tests; staging cô lập có fixture.
- Các rủi ro ưu tiên: SQLi, BOLA, reflected/DOM XSS, thông tin phiên.

### Bối cảnh B — Worker xử lý hàng đợi

- Python worker xử lý message nội bộ, không có HTTP UI.
- File import và event payload, ghi database, gửi webhook test.
- Pipeline chạy trong private network, không có staging web endpoint.
- Rủi ro ưu tiên: unsafe deserialization, injection ở DB/shell, thông tin nhạy cảm trong logs.

**Mục tiêu:** Không chọn một bộ công cụ giống hệt cho cả hai chỉ vì chúng cùng là “ứng dụng”.

### Nhiệm vụ 1 — Viết inventory

Cho mỗi bối cảnh, ghi:

```yaml
service: to-be-filled
languages: []
frameworks: []
build_and_package: []
entry_points: []
critical_sinks: []
application_types: []
authentication_and_roles: []
data_classification: []
environment_and_scope: []
ci_constraints: []
```

Điền bằng dữ liệu **giả định của bài** hoặc thông số thực đã được cấp phép; không tự thêm công nghệ không có căn cứ.

### Nhiệm vụ 2 — Chọn các knockout criteria

Đối với A, ví dụ cần **SAST Java/TS**, DAST kiểm tra SPA/REST authenticated, không chạy ngoài scope, có kiểm soát session và report privacy. Với B, không đòi ZAP browser crawl như một tiêu chí bắt buộc vì **không có HTTP web surface**; thay vào đó kiểm tra SAST hỗ trợ Python và protocol-specific integration tests cho event processing.

### Nhiệm vụ 3 — Tạo bộ PoC positive/negative/failure

- A: raw SQL vs prepared statement, React raw HTML vs escaped text, BOLA buyer-A/B, ZAP auth failure.
- B: unsafe data flow qua event consumer vs validation/safe API; command execution qua argument array an toàn đối chứng; scanner parser coverage.
- Mỗi case có expected outcome và quyền thực thi đã được kiểm tra.
- Không cần payload phá hoại hay dữ liệu production để chứng minh model/rule hỗ trợ.

### Nhiệm vụ 4 — Chấm điểm theo thang có trọng số

Dùng trọng số của mục 15 cho A hoặc điều chỉnh được reviewer phê duyệt. Cho B, tăng trọng số **ngôn ngữ/build, event-source modeling, CI/private networking**, giảm `browser/API role coverage` vì không có app web. Không lấy điểm đã tính cho A để đánh giá B.

### Nhiệm vụ 5 — Đề xuất kết hợp công cụ

Nêu một phương án primary SAST, complementary SAST nếu cần và DAST/runtime/API harness phù hợp. Giải thích rõ các **coverage gaps** còn lại.

### Nhiệm vụ 6 — Thiết kế quality gates

- Khi SAST bỏ qua module, phải `SCAN_INCOMPLETE`.
- Khi DAST hết auth hoặc sai deployment, phải `SCAN_INCOMPLETE`.
- Khi finding mới confirmed critical/high, policy có thể block PR.
- False positive phải có bằng chứng và suppression có phạm vi.
- Khi report sanitizer lỗi, không upload raw SARIF/HAR.
- Khi full scan quá hạn, cần freshness monitoring/owner.

### Mẫu báo cáo kết quả cuối

```yaml
evaluation_id: TOOL-SELECT-LAB-001
application: orders-api
bundle: "candidate bundle after PoC"
scope:
  commit: "approved-lab-commit"
  deployment: "isolated-staging"
  stack: [Java, Spring, TypeScript, React, REST]
hard_requirements:
  language_coverage: NOT_VERIFIED
  framework_model: NOT_VERIFIED
  safe_dast: NOT_VERIFIED
  secure_reporting: NOT_VERIFIED
metrics:
  positive_cases_executed: 0
  negative_cases_executed: 0
  false_positives: null
  false_negatives: null
  pr_latency_p95: null
  critical_routes_reached: null
decision: PENDING_EVIDENCE
remaining_gaps: []
owner: appsec-and-service-team
```

**PENDING_EVIDENCE** là kết luận chính xác khi chưa có kết quả PoC, không phải thất bại. Không điền điểm 5 chỉ vì tool đã cài được.

## 27. Câu hỏi tự kiểm tra và giải thích

1. **Công cụ parse được Java có nghĩa hiểu hết Spring Security?** Không; cần test annotations, custom guards, source/sink và dataflow.
2. **Một tool nhận file TypeScript có nghĩa parse đúng TSX và React hooks?** Không tự động; phải thử code thực.
3. **Có nên so ZAP với Semgrep theo số ngôn ngữ hỗ trợ?** Không; ZAP DAST qua HTTP/runtime, Semgrep là SAST source.
4. **DAST qua HTTP có cần biết ngôn ngữ backend?** Thường không cần để gửi request, nhưng cần hiểu API/roles/state để kiểm thử đúng.
5. **Có thể chọn primary SAST chỉ vì scan cực nhanh?** Không nếu thiếu module/rule coverage bắt buộc.
6. **CodeQL trả SARIF rỗng chứng minh không có lỗi?** Không nếu extraction/query health hoặc scope thất bại.
7. **Một Semgrep rule match raw SQL có chứng minh exploitable SQLi?** Không tự động; cần source/reachability và kiểm chứng.
8. **Bộ PoC chỉ có ca vulnerable có đánh giá được false positive?** Không; cần negative controls.
9. **Một scanner chỉ thấy 401 có được tính là authZ coverage?** Không; đó có thể là authentication setup failure.
10. **Một GraphQL endpoint đã được gọi có nghĩa test đủ resolver?** Không; cần operation, variables, field/role/state coverage.
11. **WebSocket/gRPC có tự được ZAP active scan bao phủ như REST?** Không thể giả định; cần kiểm tra protocol/add-on/test harness.
12. **Một điểm tổng 90 có bù cho việc active DAST gửi request ngoài scope?** Không; safety knockout FAIL.
13. **Chưa thử một chức năng thì chấm 0 hay 3?** Ghi `NOT_VERIFIED`; quyết định cần dữ liệu hoặc ghi gap.
14. **Khi stack thay đổi, quyết định cũ còn hợp lệ vĩnh viễn?** Không; phải đánh giá lại theo trigger.
15. **False positive có thể đo bằng số alert bị suppress không?** Không; suppression không tự chứng minh FP.
16. **Có nên chạy hai SAST tools trên cùng một profile ở mọi PR?** Không bắt buộc; cần xem coverage bổ sung, noise và latency.
17. **BOLA nên được kiểm tra bằng một user admin?** Không; dùng actor/object fixtures đúng policy và đối chứng ALLOW/DENY.
18. **SCA có thay SAST/DAST không?** Không; dependencies, source flow và runtime behavior là các lớp khác nhau.
19. **Trong worker không có HTTP endpoint, browser DAST có phải bắt buộc?** Không; chọn kiểm soát theo entry points thật.
20. **Dùng SaaS scan code có thể trái chính sách dù phát hiện tốt?** Có; source privacy/data residency là knockout khi yêu cầu.
21. **Có nên publish raw SARIF/HAR lên PR để dễ triage?** Không mặc định; cần data minimization và restricted evidence.
22. **Một tool có hỗ trợ framework qua model sẵn là đủ cho custom wrapper?** Chưa chắc; phải thử helper nội bộ.
23. **Khi quét thành công nhưng bỏ qua 4 module, kết luận gì?** `SCAN_INCOMPLETE` cho scope bắt buộc.
24. **Quyết định chọn công cụ nên lưu gì?** Stack, phiên bản, scope, knockout, test outcomes, limitations, scores, reviewer và ngày review.
25. **Mục tiêu cuối cùng là tool nhiều tính năng nhất?** Không; là **bộ kiểm soát đạt coverage và chất lượng cần thiết với chi phí/rủi ro chấp nhận được**.

## 28. Checklist trước khi phê duyệt lựa chọn công cụ

- [ ] Có inventory service/modules, ngôn ngữ **và phiên bản**, framework, dependencies, build và deployment.
- [ ] Đã phân loại SSR, SPA, REST, GraphQL, gRPC, WebSocket, serverless, mobile, batch/queue theo bề mặt thật.
- [ ] Có threat model/use cases ưu tiên: injection, authz, session, XSS, secret exposure, config.
- [ ] Đã phân biệt SAST source inspection, DAST HTTP runtime, SCA, IaC và protocol-specific testing.
- [ ] Hỗ trợ ngôn ngữ được kiểm tra bằng parsing, rule execution, dataflow và error handling.
- [ ] Đã xác minh build/extraction theo mọi module quan trọng, không chỉ việc tool tạo report.
- [ ] Framework support được mô tả bằng nguồn, sink, guard, sanitizer, custom wrapper cụ thể.
- [ ] Có PoC positive, negative và failure controls trên mã/test fixture giả.
- [ ] Đã thử interprocedural/cross-file flow nếu đó là rủi ro quan trọng.
- [ ] Có test auth, multi-role/tenant, workflow state và operation coverage cho DAST.
- [ ] Với SPA có browser discovery/DOM checks; với API có contract tests và route coverage.
- [ ] Có phương án cho GraphQL/gRPC/WebSocket khi scanner generic không đủ.
- [ ] Active DAST chỉ chạy ở staging/lab cô lập có scope, budget, kill switch và reset.
- [ ] Có **knockout criteria** cho privacy, safety, module coverage và health; không dùng điểm bù.
- [ ] Có weighted rubric theo service/risk; không chấm DAST như SAST hoặc ngược lại.
- [ ] Mọi điểm 0–5 có evidence, test ID, version và reviewer; `NOT_TESTED` không nhận điểm giả.
- [ ] Detection metrics có positive/negative labeled cases; không dùng số alert thô để chấm.
- [ ] Đã đo chi phí runner, p50/p95 (khi đủ mẫu), RAM, triage và maintenance.
- [ ] Có Semgrep/CodeQL/ZAP profile phù hợp PR vs full/staging, không dồn mọi scan vào PR.
- [ ] Kết quả có schema, canonical finding IDs, false positive triage và evidence đủ xác minh.
- [ ] Có quyền tối thiểu, secret handling, source privacy, data residency và retention.
- [ ] CI gate phân biệt `PASS_WITHIN_SCOPE`, `SCAN_FAILED`, `SCAN_INCOMPLETE` và `REPORT_UNVERIFIED`.
- [ ] Không upload raw SARIF, HAR, session cookies, API keys và screenshots nhạy cảm ra nơi rộng quyền.
- [ ] Có owner vận hành, kế hoạch nâng rules/models, scheduled scan và freshness alerts.
- [ ] Có trigger đánh giá lại khi stack/framework/tool version hoặc threat model thay đổi.
- [ ] Đã ghi rõ gaps và compensating controls, không tuyên bố công cụ “bao phủ 100% lỗ hổng”.

**Kết luận:** Lựa chọn công cụ SAST/DAST phải xuất phát từ **ngôn ngữ và phiên bản thực, framework và custom wrappers, kiểu ứng dụng/điểm vào, mô hình xác thực, build/deploy và rủi ro nghiệp vụ**. Với **Semgrep và CodeQL**, cần chứng minh scanner thực sự parse, phân tích source-to-sink và bao phủ modules theo cấu hình đã chọn. Với **OWASP ZAP**, cần chứng minh ứng dụng staging được truy cập đúng role/state/route, kiểm soát được tác động và cung cấp bằng chứng runtime đáng tin. Một quyết định tốt kết hợp **điều kiện knockout, PoC với ca positive/negative/failure, điểm số có chứng cứ, privacy và CI/CD health gates**; kết quả không phải một lời tuyên bố “tool A tốt nhất”, mà là **bộ kiểm soát phù hợp với hệ thống cụ thể, những giới hạn đã được ghi nhận và kế hoạch đánh giá lại khi công nghệ thay đổi**.
