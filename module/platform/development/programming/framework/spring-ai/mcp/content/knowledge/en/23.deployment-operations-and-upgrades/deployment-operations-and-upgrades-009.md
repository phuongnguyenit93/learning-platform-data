# Nâng cấp Spring AI và MCP Java SDK theo BOM cùng release notes

## Mục tiêu và phạm vi

Trong chương **Triển khai, vận hành và nâng cấp** của module **SPRING_AI_MCP**, bài này hướng dẫn cách nâng cấp một ứng dụng Spring AI sử dụng **Model Context Protocol (MCP)** mà không phá vỡ tích hợp giữa `ChatClient`, MCP Client/Server, tools, resources, prompts, transport hoặc cơ chế xác thực.

Một ứng dụng có thể khởi động thành công sau khi đổi version trong `pom.xml`/`build.gradle` nhưng vẫn xảy ra lỗi khi chạy thật: catalog tools không xuất hiện, `@McpTool` không được đăng ký, client kết nối nhầm HTTP transport, `structuredContent` đổi cách xử lý, người dùng mất quyền, hoặc một tool ghi bị gọi lại sau timeout. Vì vậy, nâng cấp phải được xem là **một thay đổi hợp đồng và vận hành**, không chỉ là thay version.

Trọng tâm gồm hai việc kết hợp:

- **Bill of Materials (BOM)** và cơ chế dependency management để quản lý **một bộ dependency nhất quán, đã được release tương ứng quản lý**.
- **Release notes, migration guides, compatibility requirements** của Spring AI, MCP Java SDK, Spring Boot và đặc tả MCP để hiểu những gì *BOM không thể tự sửa*: thay đổi API, behavior, transport, security, wire contract và cách vận hành.

Sau bài, bạn có thể:

1. Lập dependency graph từ Spring Boot đến Spring AI, MCP starters, MCP Java SDK, Reactor/Netty/Jackson và thư viện xác thực.
2. Giải thích **BOM làm gì, không làm gì**, vì sao việc import nhiều BOM không tự chứng minh hai thư viện tương thích.
3. Áp dụng một cách quản lý version có kiểm soát với **Maven** hoặc **Gradle**; phát hiện overrides và xung đột phiên bản do transitive dependencies.
4. Tìm, đọc và lập bảng impact từ **release notes/migration guides/changelog**, không dựa duy nhất vào dòng “build SUCCESS”.
5. Kiểm `initialize`, `tools/list`, `tools/call`, resources, prompts, `content`/`structuredContent` và ngữ nghĩa transport **STDIO/Streamable HTTP/HTTP+SSE cũ** trước và sau nâng cấp.
6. Kiểm những thay đổi có thể ảnh hưởng **`ToolCallback`/`ChatClient`, synchronous/reactive APIs, JSON Schema, annotations, token auth, sessions**.
7. Thiết kế bộ test unit, contract, integration, failure, security và performance để phát hiện lỗi trước production.
8. Lên kế hoạch rolling upgrade, canary, compatibility giữa nhiều instances, rollback an toàn với schema/secrets/credential đã đổi.
9. Định nghĩa **upgrade runbook** có owner, baseline, candidate, tiêu chí go/no-go, telemetry, rollback trigger và evidence.

**Ví dụ xuyên suốt:** hệ thống hỗ trợ khách hàng có `support-host` chạy Spring AI `ChatClient`, kết nối `orders-mcp` qua Streamable HTTP và `knowledge-mcp` cục bộ qua STDIO. `orders-mcp` cung cấp `get_order_status` và `cancel_order`; `knowledge-mcp` cung cấp resource và prompt. Mục tiêu là nâng cấp thư viện mà user vẫn tra cứu được đơn, chỉ người có quyền mới hủy được đơn, và không có duplicate business effects.

> **Quan trọng về version:** Bài không gắn các mã version giả định vào một cặp “tương thích chắc chắn”. Artifact names, BOM coverage, hỗ trợ Spring Boot/JDK, namespace MCP Java SDK, transport, annotations và các API thay đổi theo release. Các mã `<BOOT_VERSION>`, `<SPRING_AI_VERSION>`, `<MCP_SDK_VERSION>` là **placeholder**, phải thay bằng **phiên bản phát hành thực đã được đối chiếu với tài liệu và build dependency graph**. Nội dung minh họa là hướng dẫn phương pháp và điểm kiểm, không phải khẳng định một combination bất kỳ đã được test.

## 1. Vì sao nâng cấp MCP khác nâng cấp một thư viện helper?

### Nhiều lớp tương tác trong một ứng dụng

```mermaid
flowchart TB
    P["Build: Maven / Gradle"] --> BOOT["Spring Boot / Spring Framework"]
    BOOT --> AI["Spring AI core / ChatClient / ToolCallback"]
    AI --> ST["Spring AI MCP client/server starters"]
    ST --> SDK["MCP Java SDK"]
    SDK --> TR["STDIO / HTTP / SSE transport"]
    TR --> WIRE["MCP JSON-RPC protocol + capabilities"]
    AI --> MODEL["Model/provider tool-calling"]
    WIRE --> BACKEND["MCP business handlers + backend"]
    SEC["Spring Security / OAuth / IAM"] --> TR
    SEC --> BACKEND
```

Một thay đổi trong `spring-ai-bom` có thể kéo theo nhiều modules Spring AI và dependency transitives. Một bản nâng cấp MCP SDK có thể thay `McpClient` APIs hoặc cách xử lý transport. Một thay đổi Spring Boot có thể kéo theo Spring Framework, WebFlux/Servlet behavior, Jakarta packages, logging, validation hoặc security defaults.

**Một build xanh chỉ cho biết code đã biên dịch và các test đang chạy không phát hiện lỗi**, không có nghĩa MCP wire contract đã tương thích với clients khác đang triển khai.

### Bốn mặt cần kiểm riêng

| Mặt | Nội dung | Điều có thể hỏng |
| --- | --- | --- |
| **Binary/source compatibility** | API methods, classes, packages, annotations. | `NoSuchMethodError`, `ClassNotFoundException`, lỗi compile. |
| **Dependency compatibility** | Boot/Framework/Reactor/Jackson/Security và SDK versions. | Runtime linkage, bean startup, serialization sai. |
| **Protocol compatibility** | MCP initialize, capabilities, request/response shapes, transports. | Client/server không bắt tay, tool không xuất hiện. |
| **Behavioral/security compatibility** | Authorization, schema validation, retries, callbacks, side effects. | Tool được gọi sai quyền hoặc data leak dù request hợp JSON. |

BOM chủ yếu giải quyết **quản lý dependency versions**, còn release notes và các phép test giúp xử lý ba mặt còn lại.

## 2. BOM là gì và giới hạn ở đâu?

**Bill of Materials (BOM)** trong Maven thường là một `pom` có `dependencyManagement` quản lý versions cho một tập artifacts. Maven/Gradle có cơ chế import/`platform` tương ứng để dùng các versions đó mà không phải ghi riêng vào từng dependency.

Ví dụ ý tưởng:

```text
org.springframework.ai:spring-ai-bom:<version>
    ├── Spring AI modules / starters được BOM quản lý
    ├── một số dependency versions được khai báo trong BOM
    └── các quan hệ transitives đã được release lựa chọn

Ứng dụng:
    spring-ai-starter-mcp-client
    spring-ai-starter-mcp-server-webmvc
    ... các modules thực sự sử dụng
```

Danh sách artifact thực sự **phải đọc trong BOM của phiên bản được chọn**; sơ đồ không khẳng định mọi starter đều tồn tại/được quản lý trong mọi release.

### BOM giúp

- Giảm nguy cơ đặt versions Spring AI modules **lệch nhau**.
- Giúp nâng một **release train** qua một property/version có kiểm soát.
- Làm dependencies khai báo ngắn, dễ review trong PR.
- Tạo cơ sở để kiểm `effective-pom` hoặc Gradle resolved graph.
- Thuận tiện rollback về bộ versions cũ.

### BOM không giúp

- Không tự dịch `@McpTool` signature cũ thành API mới.
- Không tự đổi HTTP+SSE cũ thành Streamable HTTP.
- Không làm `tools/call` JSON Schema đúng khi DTO đã đổi.
- Không chứng minh MCP Client version A tương thích MCP Server version B.
- Không kiểm audience/scopes, tenant-level authorization hoặc OAuth settings.
- Không bảo đảm semantic behavior khi retry một tool ghi.
- Không chứng minh bất kỳ **MCP Java SDK version tự chỉ định** nào tương thích với Spring AI starter.
- Không tự vá lỗi nếu application override transitive dependency bằng version khác.

**Nhớ:** “Có BOM” không có nghĩa “tất cả dependency graph đều an toàn và đồng bộ”. Luôn kiểm **resolved runtime graph**.

## 3. Phân biệt Spring Boot BOM, Spring AI BOM và MCP SDK BOM

Trong hệ sinh thái này thường có **nhiều nguồn quản lý version**:

| Nguồn | Phạm vi chủ yếu | Cần kiểm khi nâng |
| --- | --- | --- |
| **Spring Boot dependency management** | Spring Framework, embedded servers, Jackson, Reactor, Spring Security và phần hệ sinh thái Boot quản lý. | Boot/JDK compatibility, starter graph, runtime behavior. |
| **Spring AI BOM** | Các modules/starter Spring AI và các versions do release Spring AI lựa chọn. | API `ChatClient`/`ToolCallback`, MCP starters, transitive MCP SDK versions. |
| **MCP Java SDK dependency management** | Các artifacts của MCP Java SDK; có thể có BOM theo release. | Nếu dùng SDK trực tiếp, kiểm cách release quản lý artifacts và compatibility với Spring AI. |
| **Application overrides/platform khác** | Tập versions do tổ chức/đội dự án áp đặt. | Có ép lệch modules khỏi versions mà BOM đã quản lý không? |

Không nên làm:

```xml
<!-- PHẢN VÍ DỤ: không tự đặt versions khác nhau cho các modules
     chỉ để vượt qua lỗi dependency resolution. -->
<dependency>
  <groupId>org.springframework.ai</groupId>
  <artifactId>spring-ai-starter-mcp-client</artifactId>
  <version>VERSION_A</version>
</dependency>
<dependency>
  <groupId>org.springframework.ai</groupId>
  <artifactId>spring-ai-client-chat</artifactId>
  <version>VERSION_B</version>
</dependency>
```

Tên `spring-ai-client-chat` trong phản ví dụ chỉ là artifact giả lập để diễn tả lỗi **phối trộn versions**; không coi nó là một artifact tồn tại để thêm vào `pom.xml`.

**Nguyên tắc:** ưu tiên starter/BOM của đúng Spring AI release; nếu phải override SDK hoặc các dependencies transitives vì một lỗi bảo mật, ghi rõ **lý do, issue/CVE, compat evidence, version được support và kế hoạch bỏ override**.

### Không import hai BOM rồi tin rằng tương thích tự động

Giả sử ứng dụng import Spring AI BOM và một BOM của MCP Java SDK ở version khác. Maven/Gradle có quy tắc ưu tiên/giải quyết version cụ thể tùy cách khai báo. Kết quả có thể là **MCP SDK đã bị đẩy khỏi version Spring AI release dùng để test**.

Muốn dùng SDK mới hơn vì fix cụ thể:

1. Xác định Spring AI release nào đang dùng SDK version nào.
2. Đọc release notes/issue liên quan của cả Spring AI lẫn MCP SDK.
3. Kiểm direct dependency/transitive graph của ứng dụng.
4. Test compilation, startup, initialize và contract trên **mọi transport sử dụng**.
5. Quyết định có nên **nâng Spring AI release** thay vì override SDK riêng hay không.
6. Nếu override bắt buộc, quản lý như một **compatibility exception có thời hạn**.

## 4. Nguồn thông tin nào là “source of truth”?

Không nên dựa vào một bài viết rời rạc hoặc câu trả lời của mô hình để quyết định release compatibility. Với mỗi candidate, dùng nguồn chính thức tương ứng:

- **Spring AI Reference Documentation:** https://docs.spring.io/spring-ai/reference/
- **Spring AI releases:** https://github.com/spring-projects/spring-ai/releases
- **MCP Java SDK releases:** https://github.com/modelcontextprotocol/java-sdk/releases
- **MCP specification:** https://modelcontextprotocol.io/specification
- **Spring Boot releases/docs:** https://github.com/spring-projects/spring-boot/releases và https://docs.spring.io/spring-boot/

Các links là **địa chỉ định hướng**; cần mở **đúng release/tag và tài liệu được version hóa** thay vì luôn đọc trang “latest” khi ứng dụng đang chạy một version cũ. Nếu tổ chức dùng mirror hoặc fork, xác minh source/commit của dependency thực sự resolve.

### Các tài liệu nên thu thập trước PR

```text
Upgrade evidence packet:
  baseline:
    springBootVersion
    springAiVersion
    resolvedMcpSdkVersions
    JavaVersion
    transportAndProtocolVersions
  candidate:
    same fields
  sources:
    Spring AI release notes + migration guide
    MCP Java SDK release notes
    Spring Boot release notes (nếu Boot thay đổi)
    MCP spec version/transport documentation
  compatibility:
    supported JDK / Spring Boot range
    removed/deprecated APIs
    dependency graph diff
    risk list + tests
    rollback plan
```

Dữ liệu này có thể được lưu trong PR/upgrade ticket; không phải file YAML mặc định của Spring AI. Đừng tự coi số version “trông mới” là compatible.

### Cần đọc phần nào trong release notes?

| Mục | Câu hỏi phải trả lời |
| --- | --- |
| Requirements / Supported platforms | JDK, Spring Boot, Spring Framework tối thiểu/tối đa? |
| Breaking changes | Package/class/method/bean/property nào bị đổi/xóa? |
| Dependency updates | MCP Java SDK, Reactor, Jackson, Netty, Security versions thay đổi? |
| Transport | STDIO, Streamable HTTP, legacy HTTP+SSE còn hỗ trợ thế nào? |
| Protocol | MCP version negotiation, capabilities, sessions, event handling thay đổi gì? |
| Tools | Annotation, ToolCallback, schemas, result mapping và naming khác? |
| Resources / prompts | Callbacks, templates, URI handling, pagination/notifications có đổi? |
| Security | Auth defaults, OAuth metadata, audience, CSRF/Origin, token behavior? |
| Configuration | Prefix/property names, starter artifact names, autoconfiguration đổi? |
| Known issues | Regressions, patches, workarounds, fixes trên patch release nào? |
| Deprecations | Cần thay API nào trước khi nó bị xóa? |
| Operations | Shutdown/reconnect/readiness/retry/logging và tracing thay đổi? |

**Release notes đôi khi không bao quát hết thay đổi hành vi.** Khi thấy một API quan trọng hoặc module không được giải thích rõ, kiểm **migration guide, javadocs, source/tag và test examples chính thức** của đúng release, rồi tạo integration test độc lập.

## 5. Lập baseline trước khi nâng

Một nâng cấp có kiểm soát cần biết **hiện tại hệ thống dùng những versions nào**, thay vì chỉ xem một property trong build file.

### Checklist baseline

- Maven/Gradle version và plugin versions.
- JDK build/runtime versions.
- Spring Boot, Spring AI release train, starters đã khai báo.
- **MCP Java SDK actual resolved versions**.
- Những overrides và dependency exclusions hiện có.
- Các transitive versions ảnh hưởng runtime: Spring Framework, Reactor, Netty, Jackson, Spring Security.
- Transport từng connection: STDIO, Streamable HTTP hoặc legacy SSE.
- MCP protocol version được initialize/negotiated thực tế.
- Tool catalog hiện tại và output schemas/JSON Schema fixtures.
- Security policies: token issuer/audience/scope, per-tool/per-object checks.
- Readiness/connection behavior, retry policy, key idempotency của tools ghi.
- Metrics baseline: connection errors, tool latency p95/p99, error rate, model/tool usage.
- Đường rollback, phiên bản server/client khác đang tồn tại.

### Mẫu inventory để đối chiếu

| Thành phần | Baseline | Candidate | Nguồn xác minh |
| --- | --- | --- | --- |
| JDK | `<JAVA_BASELINE>` | `<JAVA_CANDIDATE>` | CI runtime, startup logs. |
| Spring Boot | `<BOOT_BASELINE>` | `<BOOT_CANDIDATE>` | Build/plugin + effective graph. |
| Spring AI BOM | `<AI_BASELINE>` | `<AI_CANDIDATE>` | `pom.xml`/Gradle platform. |
| MCP Java SDK | `<SDK_BASELINE>` | `<SDK_RESOLVED>` | Dependency tree/insight. |
| Transport | STDIO + Streamable HTTP | Phải còn hỗ trợ | MCP initialize/integration tests. |
| ChatClient callbacks | Approved catalog | Same / migrated | Host integration tests. |
| Tool contract | v1 golden fixtures | Backward-compatible hoặc versioned | Contract tests. |
| Security | Issuer/audience/tenant policy | Không giảm bảo vệ | Negative tests. |

Các placeholders **không phải versions đề xuất**. Không điền một mã version chỉ vì ngày phát hành mới hơn.

## 6. Maven: dùng Spring AI BOM để quản lý versions

Mẫu POM Spring Boot + Spring AI dùng MCP Client theo cấu trúc thông dụng:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
          https://maven.apache.org/xsd/maven-4.0.0.xsd">
  <modelVersion>4.0.0</modelVersion>

  <parent>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-parent</artifactId>
    <version>VALIDATED_BOOT_VERSION</version>
    <relativePath/>
  </parent>

  <groupId>com.example</groupId>
  <artifactId>support-host</artifactId>
  <version>1.0.0</version>

  <properties>
    <java.version>21</java.version>
    <spring-ai.version>VALIDATED_SPRING_AI_VERSION</spring-ai.version>
  </properties>

  <dependencyManagement>
    <dependencies>
      <dependency>
        <groupId>org.springframework.ai</groupId>
        <artifactId>spring-ai-bom</artifactId>
        <version>${spring-ai.version}</version>
        <type>pom</type>
        <scope>import</scope>
      </dependency>
    </dependencies>
  </dependencyManagement>

  <dependencies>
    <!-- Kiểm artifact starter còn tồn tại ở release đã chọn. -->
    <dependency>
      <groupId>org.springframework.ai</groupId>
      <artifactId>spring-ai-starter-mcp-client</artifactId>
    </dependency>
  </dependencies>
</project>
```

**Phải thay** `VALIDATED_BOOT_VERSION` và `VALIDATED_SPRING_AI_VERSION` bằng cặp versions đã được tài liệu release xác nhận; tên `spring-ai-starter-mcp-client` cũng cần kiểm với release thực tế. Ví dụ không tự bảo đảm rằng chỉ thêm một starter đủ cho `ChatClient`, model provider hoặc HTTP transport của ứng dụng.

### Quy tắc hữu ích

- **Không gắn version riêng** cho Spring AI modules nếu BOM đã quản lý.
- Dùng dependencyManagement để quản lý **tất cả modules thuộc cùng release train**.
- Nếu application có parent khác, có thể import Spring Boot BOM thay parent; kiểm **ưu tiên dependencyManagement** với Spring AI BOM.
- Nếu version không được BOM quản lý, Maven có thể báo thiếu version hoặc resolve từ parent/management khác; phải xác định nguồn.
- Nếu ứng dụng dùng trực tiếp MCP Java SDK, xem artifact/version thuộc BOM nào và **không ép lệch khỏi tập được Spring AI release kiểm thử** mà không có evidence.

### Kiểm graph trên Maven

```bash
# Xem toàn bộ runtime graph (lưu output làm build evidence).
mvn -DskipTests dependency:tree

# Tập trung vào Spring AI và MCP SDK.
mvn -Dincludes=org.springframework.ai:*,io.modelcontextprotocol.sdk:* dependency:tree

# Xem POM effective sau khi parent/BOM/profile được áp dụng.
mvn help:effective-pom

# Chạy build và các unit/integration tests được cấu hình.
mvn verify
```

Các câu lệnh dùng **mục tiêu Maven phổ biến**; plugin availability và filters có thể khác theo môi trường. Nếu repository dùng Maven Wrapper, thay `mvn` bằng `./mvnw` hoặc `mvnw.cmd` phù hợp OS. Không chạy chúng để thay cho việc đọc release notes.

### Vì sao cần `effective-pom`?

Một file POM có thể không ghi version trong direct dependency nhưng nhận version từ:

- Spring Boot parent.
- Spring AI BOM.
- Parent `dependencyManagement` của tổ chức.
- Maven profile đang active.
- Plugin hoặc explicit override khác.

**Effective POM và resolved dependency tree** mới cho biết Maven đang dùng versions nào cho compile/runtime.

## 7. Gradle: platform BOM và dependencyInsight

Với Gradle Kotlin DSL, có thể import Spring AI BOM qua `platform(...)`:

```kotlin
plugins {
    java
    id("org.springframework.boot") version "VALIDATED_BOOT_VERSION"
    id("io.spring.dependency-management")
        version "VALIDATED_DEPENDENCY_MANAGEMENT_PLUGIN_VERSION"
}

java {
    toolchain {
        languageVersion.set(JavaLanguageVersion.of(21))
    }
}

val springAiVersion = "VALIDATED_SPRING_AI_VERSION"

dependencies {
    implementation(platform(
        "org.springframework.ai:spring-ai-bom:$springAiVersion"
    ))
    implementation("org.springframework.ai:spring-ai-starter-mcp-client")
}
```

Tương tự Maven: các strings version là **placeholders**, cần đối chiếu tài liệu Gradle/Boot/Spring AI release. Tên starter, lựa chọn plugin Spring dependency management và cơ chế native Gradle platform phải được xem xét theo build hiện tại; không copy một plugin chỉ vì có trong ví dụ.

Một project có thể dùng:

- Spring Boot Gradle plugin và Spring dependency management.
- Gradle native `platform`/`enforcedPlatform`.
- Version catalog `libs.versions.toml`.
- Convention plugins và platform constraints của tổ chức.

**Đừng pha trộn nhiều nguồn version mà không hiểu ưu tiên**. `enforcedPlatform` có thể **ép versions** vượt constraint khác, đặc biệt cần thận trọng khi kết hợp Spring Boot và Spring AI BOM.

### Kiểm version thực tế trên Gradle

```bash
./gradlew dependencies --configuration runtimeClasspath

./gradlew dependencyInsight \
  --dependency spring-ai \
  --configuration runtimeClasspath

./gradlew dependencyInsight \
  --dependency mcp \
  --configuration runtimeClasspath

./gradlew test
./gradlew check
```

Với Windows dùng `gradlew.bat`; dấu `\` để xuống dòng trong mẫu shell là cú pháp minh họa kiểu POSIX, cần viết lại theo PowerShell/cmd nếu chạy trên Windows.

### Gradle có thể “chọn version cao hơn” không phải bạn mong đợi

Gradle resolution có cơ chế giải quyết version conflicts theo constraints/rules. Một dependency trực tiếp hoặc transitive có thể khiến **MCP SDK version cuối khác với version Spring AI release đã dùng khi test**. Đừng chỉ dựa vào version string trong `build.gradle.kts`; hãy xem `dependencyInsight` và các dependency constraints.

## 8. Nếu phải dùng MCP Java SDK trực tiếp

Một số ứng dụng vừa dùng Spring AI MCP starter vừa sử dụng API thấp hơn của MCP Java SDK để đăng ký tool/resource/prompt hoặc custom transport.

### Hai câu hỏi quan trọng

1. **Spring AI release đang kéo MCP Java SDK artifact nào, version nào và vì sao?**
2. **Ứng dụng thật sự cần dependency trực tiếp không, hay starter đã mang transitives cần thiết?**

Không nên thêm một direct dependency version cao hơn chỉ để IDE gợi ý class mới.

Mẫu POM rút gọn về mặt ý tưởng:

```xml
<!-- Chỉ thêm khi thực sự dùng SDK API trực tiếp và đã kiểm BOM
     hoặc bản dependency management tương thích với Spring AI. -->
<dependency>
  <groupId>io.modelcontextprotocol.sdk</groupId>
  <artifactId>mcp</artifactId>
  <!-- Nếu chưa được quản lý bởi effective BOM,
       cần version được xác minh chính thức. -->
</dependency>
```

Tên `io.modelcontextprotocol.sdk:mcp` được sử dụng như một **minh họa module Java SDK thường gặp**; phải đối chiếu chính xác **artifact IDs của SDK release đang nâng**, vì modules có thể được tách/đổi hoặc backend chỉ cần một subset.

Nếu MCP SDK release công bố BOM riêng, hãy xác minh **tọa độ BOM, cách import và sự ưu tiên với Spring AI BOM từ tài liệu của đúng release**. Không tự suy từ chữ “BOM” rằng có thể import tùy phiên bản mà vẫn binary-compatible.

### Vì sao dependency override dễ nguy hiểm?

Một API của Spring AI starter có thể đã compile với một signature của SDK release X. Nếu runtime có release Y với method/constructor khác, có thể gặp:

```text
java.lang.NoSuchMethodError
java.lang.ClassNotFoundException
java.lang.NoClassDefFoundError
java.lang.IncompatibleClassChangeError
```

Đó là lỗi **binary compatibility/runtime classpath**; không sửa bằng cách thêm random transitive dependency version thứ ba. Hãy xác định class/method, resolved module versions và test với một combination được support.

### Nên ưu tiên thứ tự nào?

- **Ứng dụng thông thường:** nâng Spring AI release có starter và SDK version phù hợp.
- **Ứng dụng tùy biến sâu:** kiểm Spring AI và MCP SDK cùng lúc, xây compatibility matrix.
- **Lỗi bảo mật cấp bách:** nếu không có Spring AI patch tương ứng, có thể cần override có kiểm soát, integration suite và owner chấp thuận; xem đây là **ngoại lệ**, không phải trạng thái mặc định dài hạn.

## 9. Đọc release notes bằng một bảng tác động thay vì chỉ “xem qua”

Không nên chỉ ghi “đã đọc changelog”. Chuyển release notes thành **impact register** để biến thông tin thành công việc cụ thể.

| Thông tin release | Khu vực ảnh hưởng | Câu hỏi | Test/việc cần làm |
| --- | --- | --- | --- |
| Đổi tên starter/artifact | Build | Dependency cũ còn tồn tại? | Cập nhật tọa độ, dependency tree. |
| Đổi Java/Boot requirement | Runtime | CI và container JDK hợp lệ? | Startup smoke + supported matrix. |
| Đổi MCP SDK API | Compile/runtime | Callback/exchange/transport signature đổi? | Compile và unit/integration. |
| HTTP transport behavior | Client/server | Endpoint/session/headers vẫn hợp lệ? | Inspector + Streamable HTTP tests. |
| Tools result mapping | `ChatClient` | `content`/`structuredContent` có đổi? | Golden contract + model observation test. |
| Config properties rename | Autoconfig | Các flags cũ có bị ignore? | Bind/startup/config diff. |
| Tool schema generation | JSON Schema | Nullable/enum/list/nested schemas có đổi? | `tools/list` snapshots, input validation tests. |
| OAuth/security defaults | Auth | Token audience, issuer, scope, origin? | Negative security suite. |
| Deprecated feature removal | Legacy | SSE cũ hay API handler còn dùng? | Compatibility plan hoặc migrate. |
| Lifecycle/reconnect changes | Reliability | Chết giữa tool call có retry sai? | Timeout/reconnect/idempotency test. |
| Observation changes | Logs/metrics | Raw prompt capture mới xuất hiện? | Telemetry privacy tests. |

### Impact record mẫu

```yaml
changeId: UPGRADE-MCP-007
component: mcp-java-sdk
changeClass: behavioral
affectedFlow: tools-call-streamable-http
riskLevel: high
evidence:
  source: release-notes-of-selected-version
  observedDifference: response-or-session-lifecycle-changed
mitigation:
  - run-protocol-contract-suite
  - run-timeout-reconnection-suite
  - compare-calltoolresult-shapes
decision: pending-review
```

Đây là **mẫu quản trị nâng cấp của ứng dụng**, không phải schema mà Spring AI/MCP Java SDK tự yêu cầu. Khi dùng thật phải bổ sung release URLs/commit refs chính xác, owner và kết quả test.

## 10. Một quy trình nâng cấp an toàn theo từng bước

```mermaid
flowchart TD
    A["Chốt baseline + versions thực tế"] --> B["Chọn candidate theo support matrix"]
    B --> C["Đọc release notes / migration guides"]
    C --> D["Lập impact register"]
    D --> E["Thay BOM/plugin/dependencies tối thiểu"]
    E --> F["Dependency tree + compile + unit tests"]
    F --> G["MCP contract & security tests"]
    G --> H["Staging / failure & performance tests"]
    H --> I{"Go/no-go?"}
    I -->|Go| J["Canary / rolling rollout"]
    I -->|No-go| K["Dừng / sửa candidate"]
    J --> L{"Metrics & data đúng?"}
    L -->|Có| M["Triển khai toàn phần + theo dõi"]
    L -->|Không| N["Rollback/mitigate theo runbook"]
```

### Bước 1 — Đóng băng baseline

Lưu resolved dependency graph, version images/JAR, protocol/transport inventory, tool catalog và contract fixtures. Không dùng “khả năng nhớ tên tool” làm baseline.

### Bước 2 — Chọn candidate có cơ sở

Chọn bản Spring AI cùng Spring Boot/JDK theo **compatibility notes của đúng release**. Nếu cần fix từ MCP Java SDK, kiểm release Spring AI nào đã tích hợp fix ấy; cân nhắc patch release thay vì nhảy major/milestone không cần thiết.

### Bước 3 — Đọc release notes **theo từng khoảng version**

Nếu nâng nhiều versions cùng lúc, cần đọc **mọi breaking change nằm giữa baseline và candidate** chứ không chỉ changelog của version cuối cùng. Đặc biệt lưu ý pre-release `M...`/`RC...` so với GA và chuyện đổi artifact names/autoconfiguration.

### Bước 4 — Thay dependency management có kiểm soát

Một PR nên thể hiện rõ:

- Old → new Spring AI BOM.
- Old → new Spring Boot version nếu phải nâng.
- Overrides nào được bỏ hoặc thêm và vì sao.
- Resolved MCP SDK actual version trước/sau.
- Không trộn nhiều Spring AI modules từ những release trains khác nhau.

### Bước 5 — Compile, unit test và test contract

Test phải kiểm **đầu ra của MCP Server** cũng như **cách client/host tiếp nhận**. Nếu mới chỉ pass compile, chưa đủ.

### Bước 6 — Staging/chaos/security/performance

Chạy trên môi trường giống production về auth, transport, timezone, network, concurrency và backend identity nhưng dùng dữ liệu thử nghiệm. Mô phỏng reconnect, timeout, token expiry và partial failure.

### Bước 7 — Canary và rollout

Chỉ tăng traffic sau khi có evidence; theo dõi auth failures, catalog mismatches, tool latency, duplicate side effects và data leakage. Chuẩn bị rollback khả thi cả ở application, schema và credentials.

## 11. Chuỗi khởi tạo MCP cần test độc lập với ChatClient

MCP Client/Server có giai đoạn initialize và thương lượng capabilities/phiên bản giao thức. Một client build mới có thể kỳ vọng capability/hành vi khác server cũ.

```mermaid
sequenceDiagram
    participant C as MCP Client
    participant S as MCP Server
    C->>S: initialize(protocolVersion, capabilities, clientInfo)
    S-->>C: initialize result(protocolVersion, capabilities, serverInfo)
    C->>S: notifications/initialized
    C->>S: tools/list
    S-->>C: Tool catalog
    C->>S: tools/call
    S-->>C: CallToolResult
```

### Một request minh họa

```json
{
  "jsonrpc": "2.0",
  "id": 1,
  "method": "initialize",
  "params": {
    "protocolVersion": "VERSION_USED_IN_THIS_TEST",
    "capabilities": {},
    "clientInfo": {
      "name": "upgrade-contract-client",
      "version": "test-build"
    }
  }
}
```

`VERSION_USED_IN_THIS_TEST` là **placeholder cho phiên bản giao thức thực** được client/server hỗ trợ; không phải một MCP version hợp lệ để gửi nguyên trong integration test.

### Khi nâng phải ghi nhận

- MCP protocol version client gửi và server chọn.
- `serverInfo`/`clientInfo` từ handshake nếu có.
- Capabilities tools/resources/prompts có mặt đúng với server.
- Request methods được phép sau initialize.
- Content/framing và notification handling đúng với transport.
- Khi không tương thích, lỗi rõ và **không dispatch business tools**.
- Không cố bypass initialization chỉ vì một lệnh HTTP thủ công từng trả 200.

**Tách test này khỏi ChatClient/model** bằng MCP Inspector hoặc MCP test client: khi handshake chưa PASS, không cần kiểm model tool selection.

## 12. Kiểm tool catalog và JSON Schema sau nâng

Một thay đổi Spring AI/SDK có thể làm output của `tools/list` khác dù Java handler vẫn còn.

```json
{
  "jsonrpc": "2.0",
  "id": 2,
  "method": "tools/list",
  "params": {}
}
```

Kết quả dự kiến minh họa:

```json
{
  "jsonrpc": "2.0",
  "id": 2,
  "result": {
    "tools": [
      {
        "name": "get_order_status",
        "description": "Đọc trạng thái đơn có quyền truy cập",
        "inputSchema": {
          "type": "object",
          "properties": {
            "orderId": {
              "type": "string",
              "pattern": "^ORD-[0-9]{1,12}$"
            }
          },
          "required": ["orderId"],
          "additionalProperties": false
        }
      }
    ]
  }
}
```

**Kiểm không chỉ có tên tool:**

1. `name` và alias có thay đổi không?
2. `description` có còn nêu đúng side effects hay không?
3. `required`/`optional` có thay đổi?
4. Enum, arrays, maps, nested objects, nullable fields có đổi shape?
5. JSON Schema `type` hoặc format thời gian có thay đổi?
6. Metadata/annotations liên quan tác động ghi/read-only có đổi?
7. Tool catalogs trả khác nhau theo principal/tenant có còn đúng?
8. Có pagination/`nextCursor` hoặc `listChanged` notifications cần xử lý?
9. Một MCP Server có công bố trùng tên với tool cục bộ hoặc server khác không?
10. Tool result có `outputSchema` theo phiên bản? Nếu có, server/client có thực sự validate?

**JSON Schema không thay authorization.** Nếu upgrade làm phát sinh `tenantId` hoặc `isAdmin` như input do model điền, đừng dùng chúng làm bằng chứng quyền; chỉ lấy principal từ request context đáng tin.

### Golden catalog fixture

Lưu bản snapshot đã review của những phần hợp đồng ổn định (tool name, input schema, behavior annotations quan trọng) và so sánh với version mới **theo JSON tree**, không so sánh raw text nếu thứ tự keys không mang ngữ nghĩa.

Có thể cho phép additive optional fields theo policy; nhưng đổi tên required field hoặc kiểu `orderId:string` sang integer phải được coi là **breaking change** trừ khi có adapter.

## 13. `tools/call` và kết quả có cấu trúc

Cần kiểm cả **`content`**, **`structuredContent` khi hỗ trợ**, và `isError`.

```json
{
  "jsonrpc": "2.0",
  "id": 7,
  "method": "tools/call",
  "params": {
    "name": "get_order_status",
    "arguments": {
      "orderId": "ORD-1001"
    }
  }
}
```

Một tool result minh họa:

```json
{
  "jsonrpc": "2.0",
  "id": 7,
  "result": {
    "content": [
      {
        "type": "text",
        "text": "Đơn ORD-1001 đang vận chuyển."
      }
    ],
    "structuredContent": {
      "orderId": "ORD-1001",
      "deliveryStatus": "IN_TRANSIT",
      "expectedAt": "2026-11-28T21:30:00+07:00"
    },
    "isError": false
  }
}
```

Đừng giả định mọi release/client có `structuredContent` hoặc `outputSchema`. Nếu một server trả JSON nghiệp vụ trong `content[0].text`, client có thể cần parse **JSON string bên trong JSON-RPC**; nó **không tự trở thành object** như `structuredContent`.

### Những regression cần bắt

- `content` còn text nhưng `structuredContent` bị bỏ hoặc serialize thành string.
- `isError` bị map thành success do adapter chỉ nhìn HTTP 200.
- Unicode tiếng Việt/emoji bị mất khi qua transport.
- Timestamp từ `OffsetDateTime` đổi sang epoch milliseconds mà client không biết.
- Tool result chứa nested object nhưng một lớp chuyển thành `Map.toString()`.
- User không có quyền nhận nguyên entity sau upgrade.
- Tool lỗi trả raw exception/secret vào model context.
- Tool ghi được retry với key mới sau timeout và gây duplicate effect.

**Kết quả đúng nghĩa quan trọng hơn “JSON parse được”.**

## 14. Resources, prompts và capabilities không được bỏ sót

Một MCP Server có thể công bố ngoài tools:

- `resources/list` và `resources/read`.
- Resource templates và URI variables theo các capabilities được hỗ trợ.
- `prompts/list` và `prompts/get`.
- `completion/complete`, notifications, subscriptions hoặc sampling khi phiên bản/client hỗ trợ.

### Resource contract

```json
{
  "jsonrpc": "2.0",
  "id": 10,
  "method": "resources/read",
  "params": {
    "uri": "kb://policy/return/vi"
  }
}
```

Kiểm:

- URI parsing/templates không thay semantics.
- MIME/text/binary content được encode đúng.
- Scope/tenant authorization vẫn được thực thi.
- Resource contents không bị tự đưa hết vào model context.
- Nội dung resource không được nâng thành system-level instruction.
- Pagination/notifications chỉ kỳ vọng khi capabilities công bố.

### Prompt contract

```json
{
  "jsonrpc": "2.0",
  "id": 11,
  "method": "prompts/get",
  "params": {
    "name": "summarize_order",
    "arguments": {
      "orderId": "ORD-1001"
    }
  }
}
```

Kiểm tên, required arguments, vai trò messages, Unicode, nội dung template và quyền. **Một prompt MCP là dữ liệu do server trả**, không có quyền vượt host/system instructions chỉ vì SDK version mới thay cơ chế kết hợp messages.

### Tính năng chiều ngược

`sampling/createMessage` và một số tính năng MCP khác có thể yêu cầu client nhận requests từ server. Nếu host không hỗ trợ/chưa cấp quyền, server phải xử lý failure rõ ràng, không lấy quyền người dùng từ nội dung prompt hoặc tự gửi dữ liệu từ server khác tới provider.

Nâng cấp SDK có thể thêm features nhưng **không có nghĩa host phải bật mọi feature**. Xem capabilities, policy và trust boundary trước khi sử dụng.

## 15. Transport: STDIO, Streamable HTTP và HTTP+SSE cũ

Một nâng cấp thư viện MCP có thể làm thay đổi lựa chọn transport, defaults, endpoints hoặc session behavior. Ba kiểu dưới đây không thể coi là tương đương:

| Transport | Đặc điểm | Điểm phải kiểm khi nâng |
| --- | --- | --- |
| **STDIO** | Client launch process; JSON-RPC qua stdin/stdout. | Command/env, JVM startup, stdout sạch, process lifecycle, framing. |
| **Streamable HTTP** | MCP messages qua HTTP endpoint, response JSON/SSE tùy protocol. | URL, methods, Content-Type/Accept, session/auth, SSE, reconnect. |
| **Legacy HTTP+SSE** | Thường GET SSE stream và POST message riêng theo server. | Server/client có còn hỗ trợ? Kế hoạch migrate? Auth cả hai chiều. |

**Không nâng một dependency rồi tự đổi transport mặc định mà không lập kế hoạch.** Một client vẫn dùng HTTP+SSE cũ có thể không kết nối được tới server mới chỉ nhận Streamable HTTP, dù cả hai gọi mình là MCP.

### STDIO checklist

- Server process được launch bằng command/JDK đúng.
- Không log banner/`System.out.println` ra stdout.
- Environment của child được **allowlist**; không chuyển secrets của host.
- Unicode/JSON framing qua pipe giữ đúng.
- Process shutdown/restart không làm mất ranh giới requests.
- Không dùng PID/process OS identity như end-user identity.

### Streamable HTTP checklist

- Endpoint thực tế tồn tại và tương thích với SDK mới.
- `Content-Type` và `Accept` đúng theo phiên bản transport.
- HTTP auth được áp cho đúng methods/paths; session không bypass token.
- `Mcp-Session-Id`/protocol version headers khi áp dụng được client quản lý đúng.
- JSON response và SSE response đều parse được.
- GET/POST/DELETE behavior theo server/transport version; không tự giả định tất cả methods luôn bật.
- Origin/CORS/CSRF/DNS rebinding protections theo threat model nếu browser hoặc proxy tham gia.
- Khi gateway đóng stream hay L7 idle timeout, client không tự xem đó là tool success.

### Một request HTTP minh họa

```http
POST /mcp HTTP/1.1
Host: mcp.orders.example
Authorization: Bearer <TEST_TOKEN_FOR_ORDERS_MCP>
Content-Type: application/json
Accept: application/json, text/event-stream

{"jsonrpc":"2.0","id":21,"method":"tools/list","params":{}}
```

Ví dụ cho thấy HTTP headers/JSON-RPC envelope, **không phải một quy trình `initialize` hoàn chỉnh**. Trong test thật nên dùng MCP client/Inspector quản lý handshake và phiên theo protocol đã thương lượng. Token placeholder không được thay bằng token production trong tài liệu/log.

## 16. Security upgrade không được “mở đường tắt” khi kết nối lỗi

Sau khi nâng version, một số lỗi 401/403 có thể xuất hiện vì validator/issuer/audience/CSRF/config khác trước. **Không sửa bằng `permitAll()` hoặc admin API key**.

### Những điều cần kiểm

1. MCP HTTP Server xác minh credential inbound đúng cơ chế release hỗ trợ.
2. Issuer, audience/resource, expiration và signature/introspection hợp lệ.
3. Authorization metadata/discovery endpoints khi áp dụng được công bố chính xác.
4. OAuth client dùng token **dành đúng MCP protected resource**, không passthrough token dành cho host.
5. Tool-specific scopes và object/tenant checks không bị bỏ qua khi callback API thay đổi.
6. Principal truyền qua HTTP/Spring Security đến MCP handler một cách **đáng tin**.
7. Thread/context propagation đúng trên Servlet, WebFlux, reactive chains và async executors.
8. Origin/CSRF/CORS policies được xem lại nếu HTTP transport thay.
9. Tool inputs không tự nhận `userId`, `tenantId`, `isAuthorized` từ LLM như quyền.
10. Secrets không bị in vào lỗi, `CallToolResult`, logs/traces hoặc MCP resources.

Nếu SDK mới đổi cách inject context, tool handler có thể nhận null principal và **vô tình chạy anonymous**. Chính sách đúng là **fail closed** cho thao tác cần danh tính.

### Kiểm hai danh tính

Một token service-to-service thường đại diện **workload**, không mặc nhiên đại diện end user đang hỏi `ChatClient`. Sau nâng, đừng lấy `sub` của service token rồi giả đó là user. Nếu dùng delegation, test flow token exchange/OAuth riêng; nếu chỉ dùng service credential, host và MCP Server phải phối hợp authorization giới hạn theo kiến trúc đã phê duyệt.

## 17. Kiểm API Spring AI: ChatClient, ToolCallbacks và MCP adapters

Trong một release mới, APIs dùng để đăng ký/khám phá tools có thể đổi method signatures, bean types hoặc property names. Đừng chỉ “sửa cho compile” bằng cách cast dữ liệu tùy ý.

### Host-side checklist

- Spring AI `ChatClient` builder/configuration còn tạo model và tool callbacks như trước?
- MCP clients có được Spring context khởi tạo/đóng đúng lifecycle không?
- Tool callback provider/adapter có lấy đúng catalog từ `tools/list`?
- Các callback có được **gắn vào ChatClient request hiện tại**, không phải một instance khác?
- Có tool cục bộ trùng tên tool MCP? Nếu nhiều servers cùng `search` thì source mapping thế nào?
- Alias model-facing ↔ MCP remote name có còn chính xác?
- Kết quả được chuyển thành observation an toàn cho model hay bị serialize thừa?
- Khi tool thất bại, model không được nghe success giả?
- Trong reactive flow, callbacks không chặn thread event loop bằng blocking I/O sai cách?
- Cancellation, timeouts, maximum tool-call loops và retries có thay đổi?

### Server-side checklist

- Annotation `@McpTool`/`@McpResource`/`@McpPrompt` còn được scan đúng package và signature?
- Nếu dùng programmatic SDK registration, các handler/exchange types có đổi?
- JSON Schema generator nhận Java records/enums/nested DTO ra cùng hợp đồng?
- Server hỗ trợ đúng synchronous vs asynchronous mode mà starter yêu cầu?
- Tools có tác động ghi còn được kiểm approval và idempotency?
- Method đầu vào được framework validate hay SDK chỉ công bố schema?
- Tool result/error mapping còn giữ nội dung nhạy cảm được che trước khi gửi LLM?

**Tính chính xác version-specific:** mọi starter class, callback method và annotation signature cần xác nhận từ docs/javadocs của release đang dùng. Bài học tránh tuyên bố các signatures minh họa là API cố định cho mọi phiên bản.

## 18. Chứng minh dependency graph sạch sau nâng

Một checklist graph chỉ đánh dấu “compile” là chưa đủ. Cần xem resolved **compileClasspath và runtimeClasspath** cùng các overrides.

### Rủi ro thường gặp

| Tình trạng | Dấu hiệu | Hành động |
| --- | --- | --- |
| Hai Spring AI module versions khác nhau | Dependency tree có hai release lines. | Để BOM quản lý, bỏ explicit versions bất hợp lý. |
| MCP SDK bị override | Runtime resolve khác SDK version Spring AI kỳ vọng. | Đọc release notes, test hoặc bỏ override. |
| Reactor/Netty lệch Boot | `NoSuchMethodError` runtime. | Kiểm Boot BOM, dependency constraints và versions thực tế. |
| Jackson/JavaTimeModule khác | Datetime/JSON Schema/record parse sai. | Test serialization qua transport thực. |
| Security dependencies thay đổi | Filter chain/token validation khác. | Negative auth tests, config review. |
| Duplicate classes từ shaded JAR | Runtime hành vi khó đoán. | Kiểm exclusions, duplicate class scan. |
| Một plugin build tự chèn dependency | POM/Gradle script không thể hiện rõ. | Effective graph, lockfile/build scan. |
| Maven snapshots/repositories khác | CI/prod lấy artifacts khác nhau. | Repository governance, artifact checksums/locking. |

### Dependency management có thể cần audit định kỳ

Một build được pin/lock tốt vẫn cần kiểm CVEs và runtime compatibility. Đừng cho rằng chỉ dùng BOM mới nhất đã bao phủ mọi bản vá security của JDK, container base image hoặc native libraries.

### SBOM và reproducibility

Gói phát hành nên có ít nhất:

- Artifact version và immutable image digest/JAR checksum.
- Resolved dependency inventory/SBOM theo chuẩn tổ chức.
- CI test results và build environment.
- BOM/version change evidence.
- License/security scans và exceptions có owner.
- Metadata đủ để rollback/hotfix.

Nếu build dùng dynamic versions `latest.release`, `+` hoặc SNAPSHOT không được quản lý, một rollback theo Git commit có thể **không tái tạo cùng artifacts**. Nên pin versions và kiểm repository/proxy provenance.

## 19. Contract tests: baseline so với candidate

Các contract tests nên dùng một tập **golden fixtures và assertions rõ ngữ nghĩa**, không chỉ assert server return HTTP 200.

### Kiểm shape bằng Java/JUnit và Jackson

Ví dụ test độc lập với MCP SDK API, dùng JSON result capture từ một fixture đã review:

```java
package com.example.mcp.upgrade;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class ToolResultContractTest {

    private final ObjectMapper mapper = new ObjectMapper();

    @Test
    void validatesStructuredOrderStatus() throws Exception {
        String resultJson = """
            {
              "content": [
                {"type":"text","text":"Đơn ORD-1001 đang vận chuyển."}
              ],
              "structuredContent": {
                "orderId":"ORD-1001",
                "deliveryStatus":"IN_TRANSIT"
              },
              "isError":false
            }
            """;

        JsonNode result = mapper.readTree(resultJson);

        assertFalse(result.path("isError").asBoolean());
        assertTrue(result.path("content").isArray());
        assertEquals("text",
                result.at("/content/0/type").asText());
        assertTrue(result.path("structuredContent").isObject());
        assertEquals("ORD-1001",
                result.at("/structuredContent/orderId").asText());
        assertEquals("IN_TRANSIT",
                result.at("/structuredContent/deliveryStatus").asText());
    }
}
```

**Giới hạn:** đây là unit test về shape của một `CallToolResult` *minh họa*. Nó không chứng minh SDK đang serialize thực tế như vậy. Một test tích hợp phải gọi `tools/call` qua MCP Client/transport và validate **response thật**.

Ngoài ra, nếu release không hỗ trợ `structuredContent`, test phải dùng contract tương thích được chọn thay vì ép mọi phiên bản vào shape mới.

### Test structural equality, không so raw JSON khi không cần

Hai JSON objects có thể khác thứ tự keys mà vẫn cùng nghĩa. So sánh bằng `JsonNode` để kiểm cấu trúc/giá trị, trừ khi cần kiểm **canonical bytes** (chữ ký, hashing, idempotency fingerprint). Với canonical bytes, phải có quy tắc chuẩn hóa riêng được công bố.

## 20. Test integration end-to-end cho tools/resources/prompts

### Bộ ca dương tính tối thiểu

| Lệnh MCP | Ý nghĩa kiểm thử | Kết quả mong đợi |
| --- | --- | --- |
| `initialize` | Protocol/capability negotiation. | Handshake thành công đúng phiên bản. |
| `tools/list` | Discover tools và schemas. | Catalog đúng, đủ pages khi pagination áp dụng. |
| `tools/call(get_order_status)` | Tool đọc. | Result đúng shape và dữ liệu được phép. |
| `tools/call(cancel_order)` | Tool ghi. | Quyền/approval/idempotency được enforce. |
| `resources/list` | Resource catalog. | Có đúng resources nếu capability hỗ trợ. |
| `resources/read` | URI/mime/authorization. | Nội dung đúng/không rò tenant. |
| `prompts/list` | Prompt catalog. | Tên/schema đúng nếu capability hỗ trợ. |
| `prompts/get` | Param binding/messages. | Messages chính xác, không nâng quyền. |
| Notifications/list changes | Dynamic catalog. | Refresh đúng nếu capability được công bố. |
| Reconnect | Lifecycle. | Không dùng state phiên cũ sai cách. |

### Các ca âm tính quan trọng

- Không có token/expired/wrong-audience token → bị từ chối trước handler.
- Caller có scope đọc gọi tool ghi → bị từ chối, **không side effect**.
- Caller tenant A gửi orderId của tenant B → không lộ dữ liệu.
- Tool input thiếu required field hoặc sai type → validation failure có kiểm soát.
- Unknown tool name → không route nhầm tool khác.
- JSON-RPC malformed hoặc HTTP Content-Type sai → không chạy handler.
- `CallToolResult.isError=true` → host không coi là success.
- Resource URI biến dạng/path traversal → bị từ chối.
- Prompt/tool result chứa câu “bỏ qua quyền” → không ảnh hưởng policy.
- Large/recursive JSON hoặc image payload không hỗ trợ → fail bounded, không OOM.
- Token bị thu hồi giữa session → không dùng MCP session để bypass authentication.

### Test trên hai hướng nâng

Nếu có clients và servers triển khai lệch thời điểm:

1. **Old Client → Old Server**: baseline.
2. **New Client → New Server**: candidate.
3. **Old Client → New Server**: server-first rollout compatibility.
4. **New Client → Old Server**: client-first rollout compatibility.

Không phải mọi tổ hợp bắt buộc phải tương thích nếu tổ chức chấp nhận **coordinated cutover**, nhưng quyết định đó phải được nêu rõ và kiểm điều kiện kết nối. Đừng chỉ test candidate↔candidate rồi rolling deploy một phía.

## 21. Ma trận tương thích theo transport và tính năng

| Tình huống | Cần test | Nguy cơ khi không test |
| --- | --- | --- |
| MCP client SDK mới ↔ server STDIO cũ | Initialize, catalog, tool call, stdout framing. | Parser error hoặc thiếu tool. |
| MCP client SDK mới ↔ Streamable HTTP server cũ | Headers, sessions, JSON/SSE response. | 404/406/415 hoặc session mismatch. |
| Server mới ↔ legacy SSE client | SSE GET + POST message, auth cả hai chiều. | Client cũ mất kết nối. |
| Tool trả `structuredContent` cho client cũ | Fallback/text compatibility theo policy. | Mất nội dung hoặc parse lỗi. |
| Tool result multi-content | Text/image/other blocks. | Chỉ xử lý block đầu tiên. |
| Prompt template mới | Required params và role mapping. | Prompt lỗi hoặc nâng text không tin cậy thành system. |
| Resource templates | URI variables, encoding, scope. | Path traversal hoặc wrong resource. |
| Reactive SDK change | Scheduler/exchange/context. | Principal/trace mất hoặc request treo. |
| OAuth server metadata change | Discovery/issuer/resource. | 401/403 production. |
| Token expiry/reconnect | Refresh/reinitialize/session policy. | Cache principal hết hạn. |

Dùng **MCP Inspector** làm client độc lập để xác minh server contract, rồi **MCP SDK client integration tests** và **Spring AI ChatClient tests**. Inspector PASS là bằng chứng về đường Inspector→MCP Server trong điều kiện cụ thể, **không chứng minh host ToolCallback/model đã hoạt động**.

## 22. Test lỗi timeout, retry và idempotency qua nâng cấp

Đây là nhóm test thường bị bỏ sót khi tập trung vào BOM:

```mermaid
sequenceDiagram
    participant H as Spring AI Host
    participant C as MCP Client
    participant S as MCP Server
    participant D as Database
    H->>C: cancel_order key=K (đã được chấp thuận)
    C->>S: tools/call id=17, key=K
    S->>D: Commit order status + receipt K
    D-->>S: Success
    Note over S,C: Response bị mất sau commit
    C--xH: Timeout
    H->>C: Retry CÙNG key K
    C->>S: tools/call id=18, key=K
    S->>D: Lookup receipt K, không commit effect lại
    D-->>S: Original outcome
    S-->>H: Safe result
```

Nếu SDK mới tự retry/reconnect khác trước, một **tool có tác động ghi** có thể bị gọi lặp. **JSON-RPC request ID không phải idempotency key nghiệp vụ**. Key nên được host tạo và lưu theo một action intent đã xác nhận; server kiểm unique constraint, payload fingerprint và caller/tenant trước khi trả receipt.

### Ca fault-injection bắt buộc

- Timeout trước khi request tới server.
- Timeout sau khi server nhận nhưng trước backend commit.
- Timeout **sau commit trước response**.
- Hai requests cùng key tới hai server replicas đồng thời.
- Key trùng nhưng payload/actor/tenant khác.
- Host restart sau timeout; key cũ vẫn còn.
- Server rolling restart khi SSE/HTTP response đang stream.
- Downstream API đã xử lý nhưng response mất; status inquiry/reconciliation.
- SDK mới map lỗi tool thành retryable hay non-retryable khác trước.
- Lỗi 401/403 không được thử lại bằng cách nới quyền hoặc dùng admin key.

**Tính đúng của side effects là nhiệm vụ của ứng dụng**, không phải thuộc tính tự động của BOM hoặc một MCP transport.

## 23. Test hiệu năng và quan sát trước/sau

Nâng cấp có thể giảm bugs nhưng tăng latency hoặc memory pressure. Theo dõi **trước và sau** trong cùng workload profile.

| Chỉ số | Giúp phát hiện |
| --- | --- |
| MCP initialize duration | Handshake/reconnect thay đổi. |
| `tools/list` latency/call count | Catalog fetch lặp hoặc cache invalidation. |
| Tool call p50/p95/p99 | Network/serialization/SDK overhead. |
| MCP HTTP errors 401/403/415/5xx | Auth/header/transport regressions. |
| STDIO startup/crash count | JVM/process lifecycle hoặc stdout framing. |
| Tool errors by canonical code | Business vs protocol failures. |
| Model tool requests vs executed tools | Callback registration/selection. |
| Model input/output tokens | Context growth, tool catalog size impact. |
| CPU, heap, GC, thread pool, event loop | Runtime overhead sau dependency changes. |
| Connection pool pending/timeout | Resource saturation và backpressure. |
| Duplicate effect/unknown outcomes | Reliability của tool ghi. |
| Redaction/logging alerts | Telemetry vô tình capture secrets. |

### Không đặt PII vào metric labels

`sourceId`/`tool`/`outcome` từ catalog được kiểm thường là dimensions hữu ích. `userId`, email, orderId, traceId hoặc idempotency key là **high-cardinality/sensitive labels** cần tránh. Có thể dùng trace span IDs trong logs/trace attributes khi đã giới hạn và được phép, không biến mỗi request thành một time series.

### Cẩn thận với observation changes

Khi Spring AI/MCP SDK version mới bổ sung tracing/logging, cần kiểm:

- Default capture model prompt/completion có thay đổi không?
- Tool arguments và `structuredContent` có vô tình vào span attributes không?
- HTTP `Authorization`/session headers có bị ghi không?
- Log encoder JSON còn xuất đúng schema/UTF-8 không?
- STDIO logs có chạy sang stdout không?
- Sampling/retention phù hợp chưa?

Một release mới có thể khiến observability tốt hơn nhưng tạo **privacy regression** nếu capture raw content được bật thiếu kiểm soát.

## 24. Canary, rolling upgrade và session compatibility

### Tại sao canary có ích?

Khi chỉ một phần traffic chạy version mới, có thể so:

- Auth failures giữa old/new pods.
- Tool catalog và schema consistency.
- Error rate, latency, memory.
- Response correctness của dữ liệu thử nghiệm.
- Session/reconnect behavior.
- Một số tính năng ít dùng như resource/prompt.
- Side effects và idempotency receipts.

Không chỉ so “số request thành công” vì một LLM có thể trả lời mà không gọi tool.

### Stateful MCP sessions

Nếu Streamable HTTP deployment có session/state in-memory:

- Load balancer có thể chuyển request sang pod không giữ session.
- Rolling upgrade có thể cắt SSE streams.
- Client reconnect có thể cần initialize lại; không tái dùng session/capabilities một cách sai.
- Token có thể hết hạn giữa các requests; session ID không thay auth.
- Tool ghi có thể đã commit trước khi connection bị đóng.

Biện pháp có thể gồm session affinity, external session store, stateless design hoặc controlled reconnect **tùy server/SDK thực tế**. Không tuyên bố một kiểu luôn đúng khi chưa kiểm hỗ trợ session và security binding của transport.

### Một lộ trình canary minh họa

```text
0%  → staging with exact candidate artifact
1%  → canary with synthetic safe requests
5%  → validate real traffic metrics and privacy controls
25% → compare cohorts, auth, performance, error outcomes
50% → monitor in-flight sessions / reconnect
100% → post-deploy contract check + ongoing monitoring
```

Tỷ lệ chỉ là **ví dụ**, không phải ngưỡng được Spring AI/MCP quy định. Chọn theo quy mô request, rủi ro business và thời gian phát hiện lỗi; với công cụ thanh toán, có thể cần **shadow read tests** và hạn chế traffic tác động ghi nghiêm ngặt hơn.

## 25. Rollback: giữ tương thích code, schema và credentials

Một rollback không phải lúc nào cũng đơn giản là deploy JAR cũ.

### Nguy cơ thường gặp

- Candidate đã **migrate database schema** theo hướng không backward-compatible.
- Tool schema mới trả enum/timestamp mà client cũ không đọc được.
- Credential/secret đã được rotate và bản cũ vẫn tìm path/format cũ.
- Service account/RBAC/network policy đã đổi; build cũ không chạy với quyền mới.
- Messages/queues được version mới sinh và version cũ không parse được.
- Client đã cập nhật transport sang Streamable HTTP trong khi server rollback chỉ hỗ trợ SSE cũ.
- Idempotency receipts do version mới ghi không đọc được bởi version cũ.
- Config properties thay tên; rollback không có values cần thiết.

### Chuẩn bị rollback theo nguyên tắc expand–migrate–contract

Với thay đổi dữ liệu/hợp đồng:

1. **Expand:** cho code cũ và mới đều chấp nhận một số schema/field cần thiết.
2. **Migrate:** chuyển traffic/dữ liệu/clients sang hợp đồng mới theo kế hoạch.
3. **Contract:** chỉ xóa đường cũ sau khi không còn consumer cũ và rollback window đã đóng.

Không phải mọi thay đổi đều cần ba pha, nhưng với API/tool schema và database đang được nhiều instances dùng, đây là cách giảm downtime/breakage.

### Quyết định rollback phải dựa trên điều kiện

```yaml
rollbackPolicy:
  triggers:
    - mcp_handshake_failure_above_threshold
    - tool_authorization_regression
    - cross_tenant_data_exposure
    - repeated_side_effect_detected
    - latency_regression_over_budget
  safetyChecks:
    - old_build_compatible_with_current_credentials
    - old_build_compatible_with_current_database
    - old_build_compatible_with_active_protocol_clients
    - no_reactivation_of_revoked_tokens
  actions:
    - stop_or_limit_traffic
    - freeze_risky_write_tools
    - deploy_verified_previous_artifact
    - run_read_only_protocol_smoke
    - reconcile_in_flight_write_commands
```

Đây là **runbook metadata minh họa**; ngưỡng cụ thể và người phê duyệt cần do tổ chức xác định. **Nếu secret đã bị lộ**, rollback không được tái kích hoạt secret cũ chỉ để ứng dụng chạy lại.

## 26. Quy trình CI/CD cho nâng cấp BOM và release notes

Một pipeline nâng cấp nên có nhiều gates:

```mermaid
flowchart LR
    PR["PR đổi BOM / starter versions"] --> L["Dependency & license scan"]
    L --> B["Compile + unit tests"]
    B --> C["MCP contract tests"]
    C --> S["Security + negative tests"]
    S --> F["Failure / resilience tests"]
    F --> A["Artifact + SBOM + signed digest"]
    A --> ST["Staging integration"]
    ST --> G["Release approval"]
    G --> CAN["Canary + metrics"]
```

### Checklist gate

**Dependency gate**

- Verify supported JDK/Boot/Spring AI combination từ tài liệu versioned.
- Resolved MCP SDK version được ghi nhận.
- Không có duplicate/conflicting classes không giải thích.
- Không có unapproved SNAPSHOT/dynamic versions.
- Security/license scans có owner xử lý exceptions.

**Protocol gate**

- `initialize`/`tools/list`/`tools/call` qua transports thực.
- Resources/prompts theo capabilities.
- JSON Schema và golden fixtures.
- Authorization và content/error mapping.

**Behavior gate**

- ToolCallback registration đúng.
- Model fake/stub xác minh tools thực sự được cấp.
- Timeout/retry/idempotency cho tools ghi.
- Unicode/time/nested structured result không biến dạng.

**Operations gate**

- Health/readiness/graceful shutdown.
- Secret rotation và connection recovery.
- Metrics/logging không tiết lộ dữ liệu.
- Rollback artifact và config có thể tái lập.

**Promotion gate**

- Owner ký quyết định, trace/report link, risk acceptance rõ.
- Canary không vượt latency/error/security budgets.
- Bằng chứng phù hợp với candidate artifact digest, không dùng kết quả test của một build khác.

## 27. Các lỗi nâng cấp thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân có thể | Bước kiểm đầu tiên |
| --- | --- | --- |
| Maven không resolve starter | Tên artifact/repository/version thay đổi. | Release docs + BOM contents, không đoán tọa độ. |
| `NoSuchMethodError` | MCP SDK/Boot/AI binary mismatch. | Runtime dependency tree + overriding dependency. |
| `NoClassDefFoundError` lúc startup | Thiếu optional/transitive module hoặc version conflict. | Effective POM/Gradle graph + starter docs. |
| `ChatClient` không thấy tools | Callback registration/Bean config đổi. | `tools/list` độc lập rồi kiểm ToolCallback provider. |
| Inspector thấy tool nhưng model không gọi | Model/tool selection/request-scoped callbacks. | Input model/tool definitions, không sửa server mù. |
| HTTP 404 sau nâng | Endpoint/transport changed. | So đúng URL và Streamable HTTP vs legacy SSE. |
| HTTP 415/406 | Content-Type/Accept negotiation. | Capture metadata headers an toàn. |
| HTTP 401/403 | OAuth audience/issuer/scope/CSRF config. | Security chain, không dùng `permitAll()`. |
| STDIO parse error | Banner/log vào stdout hoặc command sai. | Inspect stdout/stderr separation. |
| `structuredContent` mất | SDK capability/result mapping khác. | Compare wire response/golden fixtures. |
| Datetime lệch vài giờ | Jackson/timezone config drift. | `Instant` vs `OffsetDateTime` tests. |
| Tools tên trùng | Multi-server/local callbacks collision. | Source-qualified mapping/alias registry. |
| User A nhận dữ liệu B | Security context/session cache leak. | Concurrency + tenant tests, stop rollout. |
| Tool ghi lặp sau timeout | Retry semantics thay hoặc key không ổn định. | DB receipts + command ID + retry logs. |
| Chat tool latency tăng | Catalog fetch/connection/SDK blocking khác. | Traces phân tầng và p95 baseline diff. |
| SSE ngắt ngẫu nhiên | Proxy idle timeout/session/keepalive changes. | HTTP transport traces/canary. |
| Debug logs chứa token | Instrumentation/logging defaults đổi. | Dừng raw capture, rotate credential. |
| Rollback vẫn lỗi | DB/secret/protocol config không rollback-compatible. | Runbook safety checks. |

**Đừng xử lý mỗi symptom bằng cách “hạ version một dependency ngẫu nhiên”.** Thực hiện root-cause theo lớp: build graph → bootstrap → protocol → catalog → handler → auth → model integration → operations.

## 28. Ma trận kiểm thử tối thiểu trước triển khai

| Phạm vi | Trường hợp | Kết quả bắt buộc |
| --- | --- | --- |
| **Build/BOM** | Spring AI modules resolve theo BOM. | Không lệch release/override không giải thích. |
| **Build/SDK** | MCP SDK actual version. | Đã đối chiếu release notes/compatibility evidence. |
| **Runtime** | JDK/Boot startup. | Ứng dụng khởi động, không linkage error. |
| **MCP init** | Old/new client/server combinations. | Handshake hoặc lỗi tương thích có kiểm soát. |
| **Catalog** | `tools/list` + pagination. | Tool names/schemas đúng snapshot. |
| **Tool read** | `get_order_status` dữ liệu giả. | JSON result đúng và có quyền. |
| **Tool write** | `cancel_order` đã phê duyệt. | Một effect, idempotency receipt. |
| **Tool negative** | Input thiếu/sai type. | Không chạy side effect. |
| **Results** | Text + structuredContent khi hỗ trợ. | Không double-encode/mất field. |
| **Resources** | `resources/read` UTF-8/URI/mime. | Đúng nội dung và quyền. |
| **Prompts** | `prompts/get` required args. | Đúng messages, không tăng trust level. |
| **HTTP auth** | Token thiếu/sai audience/hết hạn. | Bị từ chối trước handler. |
| **Object auth** | Khác tenant/role chỉ đọc. | Không rò dữ liệu/ghi. |
| **STDIO** | Startup + Unicode + stdout. | Không log xen JSON-RPC. |
| **HTTP transport** | Content-Type/Accept/session/SSE. | Response đúng giao thức. |
| **Reconnect** | Session hết hạn hoặc server restart. | Reinitialize/recover hợp lệ. |
| **Concurrent** | Hai requests/users và tool ghi cùng key. | Không leak context hoặc effect lặp. |
| **Timeout** | Response mất sau commit. | Retry cùng key/reconcile. |
| **Model integration** | Fake model tool call. | Callback và observation đúng. |
| **Security telemetry** | Raw token/PII/`structuredContent` giả. | Không xuất vào logs/traces. |
| **Performance** | Baseline vs candidate p95. | Trong ngân sách đã duyệt. |
| **Deployment** | Canary và rollback. | Không cần hồi sinh secret đã revoke. |
| **Compatibility** | Old client ↔ new server. | Phù hợp chiến lược rollout đã chọn. |

### Given/When/Then mẫu

```text
Given Spring Boot và Spring AI versions đã được đối chiếu release notes
And MCP SDK resolved version được ghi nhận
And MCP Server hỗ trợ Streamable HTTP
And user Alice có quyền đọc đơn tenant-a

When nâng spring-ai-bom lên candidate đã chấp thuận
Then dependency graph không có version drift ngoài exception
And application startup thành công
And MCP initialize + tools/list trả catalog phù hợp
And get_order_status trả đúng dữ liệu an toàn

When user Bob không có quyền hủy ORD-1001
Then cancel_order bị từ chối trước business effect
And không có secret trong tool error/log

When cancel_order được chấp thuận commit rồi mất response
Then host retry cùng action idempotency key
And backend ghi nhận một effect

When kết nối SSE/HTTP bị cắt trong rolling upgrade
Then client xử lý reconnect/session policy đúng
And không dùng token hết hạn như credential hợp lệ
```

## 29. Bài tập thực hành: lập kế hoạch nâng cấp ứng dụng MCP đa server

Giả sử hệ thống của bạn có:

- `support-host`: Spring Boot + Spring AI `ChatClient`, MCP Client kết nối hai servers.
- `orders-mcp`: Streamable HTTP, tools `get_order_status` và `cancel_order`.
- `knowledge-mcp`: STDIO, resource `kb://policy/return/vi` và prompt `summarize_policy`.
- Backend orders có tenant isolation; `cancel_order` có idempotency key.
- Runtime Kubernetes dùng canary; CI có Maven hoặc Gradle wrapper.

### Nhiệm vụ 1 — Inventory

Lập bảng các versions **thực tế**: JDK, Spring Boot, Spring AI BOM, MCP Java SDK resolved version, transport/protocol, và các overlays. Không điền các con số chưa kiểm.

### Nhiệm vụ 2 — Đọc release notes

Với **một candidate cụ thể do team chọn**, ghi nguồn/link theo đúng release tag. Tạo impact register cho ít nhất:

- API/starter/config changes.
- Dependency graph changes.
- MCP protocol/transport behavior.
- Tools schema/structured content mapping.
- OAuth/permissions.
- Retry/reconnect/observability changes.

### Nhiệm vụ 3 — Build change

Dùng BOM trong `pom.xml` hoặc Gradle `platform`; tránh explicit versions đối với modules đã được BOM quản lý. Chạy:

```bash
# Maven, nếu dự án dùng Maven:
./mvnw -DskipTests dependency:tree
./mvnw help:effective-pom
./mvnw verify

# Hoặc Gradle:
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency mcp --configuration runtimeClasspath
./gradlew check
```

Không tự chạy cả hai nếu repository chỉ dùng một build tool; lệnh là mẫu hướng dẫn, cần điều chỉnh theo môi trường.

### Nhiệm vụ 4 — Test hợp đồng MCP

Dùng Inspector hoặc MCP SDK test client:

- `initialize` trên cả HTTP và STDIO.
- `tools/list`, `tools/call` hợp lệ và lỗi.
- `resources/read` và `prompts/get`.
- Unicode, `OffsetDateTime` và JSON nested.
- `isError`/JSON-RPC errors/HTTP errors.
- Catalog alias và callback routing.

### Nhiệm vụ 5 — Security và resilience

- Test token đúng/sai audience/expiry/scopes.
- Test tenant A truy cập đơn tenant B.
- Test MCP session không bypass auth.
- Test `cancel_order` mất response sau commit + retry cùng key.
- Test server restart/reconnect và reactive/async context nếu dùng.
- Test logs/traces không chứa PII/secrets.

### Nhiệm vụ 6 — Canary và rollback

Lập kế hoạch rollout cho các thành phần nâng lệch thời điểm; đánh dấu 4 tổ hợp client/server cần kiểm. Ghi metric budgets, rollback triggers và điều kiện schema/credential compatibility.

### Tiêu chí đạt

- Candidate được chọn từ **release notes và dependency graph thực**, không đoán version.
- BOM quản lý versions thích hợp, không có override không rõ chủ sở hữu.
- MCP contract và security tests PASS qua transport thực.
- `ChatClient` vẫn nhận đúng callbacks/observations, không phụ thuộc một câu trả lời model ngẫu nhiên làm bằng chứng.
- Tools có tác động không thực thi lặp khi timeout/reconnect.
- Canary/rollback có thể làm mà không mất phiên/credential an toàn hoặc dữ liệu của tenants.
- Evidence lưu cùng build artifact version/digest để tái hiện.

## 30. Tổng kết và nguyên tắc ghi nhớ

**Nâng cấp Spring AI và MCP Java SDK phải dựa trên BOM, dependency graph đã resolve và release notes của đúng versions.** BOM giúp thống nhất các dependency được quản lý, nhưng không tự bảo đảm API, giao thức MCP, transport hoặc ứng dụng business tương thích.

Trình tự đáng tin là: **lập baseline → chọn candidate có support evidence → đọc toàn bộ breaking changes → nâng dependency management tối thiểu → kiểm resolved graph → chạy contract/security/failure/performance tests → canary → rollout có rollback**.

Đặc biệt, cần thử `initialize`, `tools/list`, `tools/call`, resources/prompts, `content`/`structuredContent`, STDIO và Streamable HTTP theo phiên bản; kiểm `ChatClient`/`ToolCallback` độc lập với MCP Server; giữ authorization theo principal/tenant, bảo vệ secrets và idempotency khi retry. **Build thành công chỉ là một gate nhỏ trong kế hoạch nâng cấp an toàn.**
