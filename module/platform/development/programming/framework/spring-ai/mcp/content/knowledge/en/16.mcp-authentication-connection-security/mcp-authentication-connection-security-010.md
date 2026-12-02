# Đánh giá thư viện MCP Security cộng đồng theo mức hỗ trợ phiên bản

Trong hệ sinh thái **Spring AI MCP** (**Model Context Protocol**), bảo vệ một MCP Server hoặc MCP Client không đơn giản là thêm dependency bảo mật rồi đặt **authenticated()** cho endpoint HTTP. Một thư viện bảo mật phải hiểu đồng thời **phiên bản Spring AI**, **MCP Java SDK**, **đặc tả MCP**, **transport** và **cơ chế ủy quyền** mà ứng dụng sử dụng. Nếu các lớp này không tương thích, hệ thống có thể biên dịch nhưng không thực hiện đúng OAuth discovery, xác thực thiếu một HTTP method, truyền token sai audience hoặc không xử lý được client bất đồng bộ.

Bài học thuộc chương **Xác thực và bảo vệ kết nối MCP**, trong module **SPRING_AI_MCP**. Chúng ta học cách **đánh giá thư viện MCP Security do cộng đồng duy trì theo mức hỗ trợ phiên bản**, với ví dụ thực tế là dự án **spring-ai-community/mcp-security**. Quy trình gồm tra cứu nguồn chính thức, xây ma trận tương thích có bằng chứng, đánh giá ranh giới bảo mật, thử nghiệm trên đúng stack và quyết định **adopt / pilot / dùng Spring Security trực tiếp / chưa triển khai**.

Phạm vi nghiệp vụ của module: MCP giúp ứng dụng AI truy cập tools, resources và prompts qua hợp đồng thống nhất, có MCP Server/Client, tích hợp ChatClient, lựa chọn STDIO hoặc HTTP, kiểm soát quyền và kiểm thử các trường hợp lỗi khi gọi công cụ. Bảo mật phải được xem xuyên suốt luồng đó, không chỉ ở một **SecurityFilterChain**.

**Điểm mấu chốt:** **một bản thư viện hỗ trợ Spring AI 2.0.x không chứng minh nó hỗ trợ đặc tả MCP ngày 2026-07-28**; một bản có OAuth cho WebMVC không tự động có OAuth cho WebFlux; một bản có client OAuth đồng bộ không đồng nghĩa có async OAuth. Mỗi kết luận phải nêu **phiên bản cụ thể, loại triển khai và mức bằng chứng**.

> **Mốc tham khảo:** Các dữ kiện phiên bản cụ thể trong bài được đối chiếu với tài liệu dự án cộng đồng và đặc tả MCP công khai tại thời điểm biên soạn **28/11/2026**. Thông tin release có thể thay đổi; khi triển khai phải xác minh lại repository, tag, dependency graph và integration tests. Các ví dụ cấu hình chỉ áp dụng nếu dependency được chọn thực sự hỗ trợ API đó.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **MCP protocol revision**, **Spring AI release**, **MCP Java SDK version**, **Spring Boot/Security version** và **community security module version**.
2. Xác minh độ tương thích của **spring-ai-community/mcp-security** theo từng nhánh Spring AI và nhận diện giới hạn được công bố.
3. Phân biệt các thành phần **MCP Server Security**, **MCP Client Security** và **MCP Authorization Server**.
4. Đánh giá hỗ trợ theo trục **STDIO/Streamable HTTP**, **WebMVC/WebFlux**, **SYNC/ASYNC** và **OAuth/API key**.
5. Hiểu những khác biệt có tác động đến security giữa đặc tả MCP **2025-06-18**, **2025-11-25** và **2026-07-28**.
6. Kiểm tra **Protected Resource Metadata**, OAuth discovery, PKCE, resource indicators, audience, scope step-up và cơ chế đăng ký client.
7. Thiết kế **ma trận tính năng với bằng chứng** thay vì dựa vào tên artifact hoặc một README không gắn tag.
8. Tạo thử nghiệm tích hợp kiểm tra 401/403, issuer, audience, Origin/Host, session, method routing và quyền nghiệp vụ.
9. Xây kế hoạch nâng cấp, rollback và vận hành dependency cộng đồng không được bảo đảm tương thích mọi release.
10. Chọn giải pháp an toàn khi một thư viện chỉ hỗ trợ một phần yêu cầu.

## 2. Tình huống: cần bảo vệ trợ lý nhiều MCP Server

Một nhóm phát triển **warehouse-assistant** có ba thành phần:

- **inventory-mcp**, Spring Boot WebMVC, cung cấp **get_stock** và **reserve_stock** qua Streamable HTTP.
- **docs-mcp**, Spring Boot WebFlux, cung cấp tài liệu qua **resources/read**.
- **warehouse-host**, Spring AI ChatClient tích hợp MCP Client để gọi hai server, có cả người dùng đăng nhập và job nền.

Nhóm dự định bổ sung một dependency tên **mcp-security**, rồi kỳ vọng OAuth tự hoạt động ở cả hai server và mọi client.

Các câu hỏi phải làm rõ trước khi chọn thư viện:

1. Dự án đang chạy **Spring AI 1.1.x hay 2.0.x**? Spring Boot và Spring Security thuộc nhánh nào?
2. Thư viện hỗ trợ **server WebMVC** hay cả **WebFlux**? Nó chỉ validate Origin hay xử lý JWT trong WebFlux?
3. MCP Client được auto-configure theo **SYNC** hay **ASYNC**? Transport dùng HttpClient, WebClient, STDIO hay bản cũ SSE?
4. Đích sử dụng giao thức **2025-11-25** hay **2026-07-28**? Các bên có cùng hỗ trợ revision đó không?
5. User login dùng **authorization_code + PKCE**, job nền dùng **client_credentials**, hay phải hỗ trợ cả hai?
6. Thư viện tự thực hiện **OAuth resource indicators**, kiểm tra **audience**, metadata discovery và scope step-up tới mức nào?
7. Các tool có tác dụng phụ được bảo vệ ở **service/handler** hay chỉ yêu cầu token để vào **/mcp**?
8. Nếu một tính năng chưa hỗ trợ, chúng ta dùng Spring Security trực tiếp, chỉnh kiến trúc hay chờ nâng cấp?

Nếu không trả lời bằng bằng chứng, rủi ro là **có dependency nhưng thiếu biện pháp bảo vệ cần thiết**, hoặc nâng phiên bản thư viện làm hỏng toàn bộ kết nối MCP.

## 3. Năm trục phiên bản độc lập

Một “phiên bản MCP Security” không thể đứng một mình.

| Trục | Ví dụ | Tác động đến việc chọn thư viện |
|---|---|---|
| **MCP protocol revision** | 2025-06-18, 2025-11-25, 2026-07-28. | Handshake, HTTP headers, authorization discovery, session và khả năng tương tác. |
| **Spring AI** | 1.1.x, 2.0.x. | Auto-configuration, client/server starter, ToolCallbackProvider, API tích hợp. |
| **MCP Java SDK** | Bản được Spring AI kéo vào qua BOM/dependency. | Kiểu client, transport builders, authorization hooks, hỗ trợ protocol revision. |
| **Spring Boot/Spring Security** | Bản thực tế được BOM/Gradle resolve. | Filter chain, OAuth client/resource server, servlet/reactive stack, authorization managers. |
| **Community MCP Security** | 0.0.6, 0.1.x theo tài liệu dự án. | Tích hợp được với nhánh Spring AI nào, các module và giới hạn đã công bố. |

Những số này không có quy tắc phải giống nhau. Ví dụ Spring AI **2.0.x** có thể dùng MCP Java SDK do Spring AI quản lý; thêm MCP Security **0.1.x** có thể tương thích theo README dự án, nhưng vẫn cần xác minh **protocol revision** mà SDK/client/server thực sự thương lượng.

### 3.1. Phiên bản giao thức không phải phiên bản implementation

**MCP protocolVersion** quy định hợp đồng trao đổi thông điệp. **Spring AI version** quy định framework API. **MCP Java SDK version** quy định implementation cụ thể. **mcp-security version** chỉ nói về module bổ sung cơ chế bảo mật. Không thể suy ra:

~~~text
mcp-security 0.1.x
    → chắc chắn hỗ trợ MCP protocol 2026-07-28
    → chắc chắn hỗ trợ async client
    → chắc chắn hỗ trợ WebFlux JWT
~~~

Các mũi tên trên **không hợp lệ** nếu thiếu thử nghiệm và tài liệu tương ứng.

### 3.2. Phải kiểm tra cả dependency thực sự được resolve

Một dependency khai trong Gradle/Maven không cho biết cuối cùng classpath có phiên bản nào. BOM, dependency management, transitive dependency và override có thể đưa vào một MCP SDK/Spring Security khác với bản mà dự án community đã thử.

Mỗi lần đánh giá cần lưu một **dependency baseline**:

~~~text
Spring AI          : phiên bản đã resolve
MCP Java SDK       : phiên bản đã resolve
Spring Boot        : phiên bản đã resolve
Spring Security    : phiên bản đã resolve
mcp-security       : phiên bản đã resolve
Transport          : Streamable HTTP / STDIO
Server runtime     : WebMVC / WebFlux
Client mode        : SYNC / ASYNC
MCP protocol target: revision đã kiểm tra trên wire
~~~

Không dùng **latest** hoặc dấu cộng phiên bản trong production để tránh dependency tự nhảy sang binary API mới khi build lại.

## 4. Thư viện cộng đồng cụ thể: spring-ai-community/mcp-security

Nguồn kiểm tra:

- [Repository spring-ai-community/mcp-security](https://github.com/spring-ai-community/mcp-security)
- [Tài liệu MCP Security trong Spring AI Reference](https://docs.spring.io/spring-ai/reference/api/mcp/mcp-security.html)
- [Bài giới thiệu của Spring, 30/09/2025](https://spring.io/blog/2025/09/30/spring-ai-mcp-server-security/)

Tài liệu Spring AI xác định đây là dự án **community-driven**, các API còn đang phát triển và **chưa được chính thức bảo chứng như một module được duy trì trọn vẹn bởi Spring AI/MCP**. Điều đó không chứng minh thư viện kém an toàn; nó có nghĩa đội sử dụng phải tự kiểm tra **release support, bảo trì, lỗi bảo mật, khả năng nâng cấp và lộ trình thay thế**.

Tại lần tra cứu nêu trên, README của repository mô tả các nhóm chính:

| Thành phần | Vai trò | Vấn đề cần thử |
|---|---|---|
| **mcp-server-security** | Tích hợp xác thực và security filters cho MCP HTTP Server. | HTTP endpoints, resource metadata, token validation, authorization. |
| **mcp-server-security-spring-boot** | Auto-configuration cho MCP Server. | Boot wiring và filter chains có thực sự bảo vệ endpoint? |
| **mcp-client-security** | Tích hợp OAuth cho MCP Client đồng bộ qua các HTTP transports được hỗ trợ. | Token acquisition, DCR/CIMD, scope step-up, request headers. |
| **mcp-client-security-spring-boot** | Auto-configuration cho client. | Khởi tạo client, flow OAuth và Spring Security beans. |
| **mcp-authorization-server** | Bổ sung thành phần OAuth authorization server phù hợp MCP. | Metadata, client registration, resource indicator và issuer. |
| **mcp-authorization-server-spring-boot** | Auto-configuration cho authorization server. | Endpoint registration, key management, security policies. |

Các tên module ở đây xuất phát từ **README**, không phải tuyên bố mọi module hoạt động với mọi phiên bản stack.

### 4.1. Chốt một phát hiện tương thích đáng chú ý

README repository ghi rõ:

- **mcp-security 0.1.x** chỉ dành cho nhánh **Spring AI 2.0.x**.
- Với **Spring AI 1.1.x**, dự án hướng dẫn dùng **mcp-security 0.0.6**.

Đây là **khai báo hỗ trợ nhánh** từ maintainer. Không được suy luận 0.1.x tương thích ngược với 1.1.x vì cả hai đều dùng Java/Spring. Đồng thời, việc README ghi một nhánh không có nghĩa tất cả **patch/minor versions** thuộc nhánh đó đều đã được kiểm thử riêng.

Trong ví dụ dependencies tại thời điểm tra cứu, README sử dụng **0.1.14**. **Đây là phiên bản minh họa trong tài liệu đã xem, không phải tuyên bố “latest mãi mãi”**. Khi chọn release thực tế, ưu tiên thông tin tag, release notes, compatibility guidance và security advisories tại ngày triển khai.

## 5. Ma trận hỗ trợ theo runtime và transport

Phải đọc **Known limitations** bên cạnh phần Getting Started. Theo README của dự án tại thời điểm kiểm tra:

| Khả năng | Trạng thái dự án mô tả | Điều không được suy ra |
|---|---|---|
| **MCP Server OAuth2** | Có hỗ trợ trên **Spring WebMVC**. | Không mặc định hoạt động với reactive WebFlux server. |
| **MCP Server API key** | Có hỗ trợ cơ bản trên **WebMVC**. | Không mặc định phù hợp mọi policy API-key production. |
| **Origin validation** | Có hỗ trợ trên **WebMVC và WebFlux**. | Không có nghĩa WebFlux đã có toàn bộ OAuth2/filter chain của module. |
| **HTTP Streamable** | README mô tả **STREAMABLE**. | Không mặc định tương thích protocol 2026-07-28 chỉ vì tên transport. |
| **HTTP stateless theo config Spring AI** | README mô tả **STATELESS**. | Không đồng nghĩa đã triển khai toàn bộ stateless-core 2026-07-28. |
| **Legacy HTTP+SSE** | README nói **không hỗ trợ** transport SSE cũ. | Không nên áp ví dụ server/client mới cho SSE legacy. |
| **Opaque access token** | README nói **không hỗ trợ** trong server security đang mô tả; dùng JWT. | Không mặc định introspection hoạt động chỉ vì Spring Security gốc hỗ trợ. |
| **Client OAuth** | Có hỗ trợ **McpSyncClient**. | Không mặc định hỗ trợ McpAsyncClient. |
| **Client HTTP transport** | Tài liệu nêu HttpClient-based và WebClient-based MCP clients. | Không đồng nghĩa OAuth trên STDIO hoặc mọi custom transport. |
| **Authorization Server** | Có module chuyên dụng và Boot starter. | Không mặc định tương thích toàn bộ issuer/AS deployment của doanh nghiệp. |

**Cảnh báo về thuật ngữ:** **WebClient-based client** không đồng nghĩa **WebFlux-based MCP Server**. Một ứng dụng có thể dùng WebClient để gọi HTTP server, trong khi module server OAuth chỉ được tác giả xác nhận trên WebMVC.

### 5.1. Bảng kịch bản đưa ra quyết định

| Hệ thống cần xây | Có thể đánh giá mcp-security? | Bằng chứng bổ sung cần có |
|---|---|---|
| Spring AI 2.0.x + WebMVC MCP Server + JWT OAuth | **Có, ứng viên phù hợp** theo README 0.1.x. | Đúng patch versions, PRM, audience, method security và wire tests. |
| Spring AI 1.1.x + WebMVC Server | **Có, xem nhánh 0.0.6**. | Đối chiếu API/README đúng tag, các tính năng có ở bản 0.0.6. |
| Spring AI 2.0.x + WebFlux MCP Server + OAuth | **Chưa có bằng chứng hỗ trợ server OAuth** theo README. | Dùng Spring Security WebFlux riêng hoặc xác minh bản mới trước khi chọn. |
| Spring AI 2.0.x + WebFlux Server chỉ cần Origin validation của module | **Có cơ sở theo README**. | Kiểm tra auto-config/filter đúng endpoint và origin policy. |
| MCP Async Client cần OAuth tự động | **Không coi là supported** trong phiên bản README đã xem. | Viết adapter được kiểm thử hoặc chọn phiên bản/thư viện khác có chứng cứ. |
| Server dùng opaque token | **Không theo giới hạn công bố**. | Dùng Spring Security introspection tự triển khai, hoặc chọn giải pháp khác. |
| Client/server legacy SSE | **Không theo giới hạn công bố**. | Nâng lên transport hỗ trợ hoặc duy trì lớp security legacy riêng. |
| MCP protocol 2026-07-28 trên Java | **Chưa thể kết luận chỉ từ README**. | Xác minh SDK + mcp-security + wire behavior 2026-07-28. |

Ở đây **“có cơ sở” không phải PASS production**. Nó chỉ nói nhu cầu phù hợp với phạm vi tài liệu; vẫn cần triển khai và kiểm thử thực tế.

## 6. Những khác biệt giao thức phải đánh giá theo mốc năm

Thư viện MCP Security thường phụ thuộc sâu vào authorization flow và transport protocol. Vì MCP đã thay đổi, đánh giá chỉ theo tên artifact là chưa đủ.

### 6.1. Mốc 2025-06-18

Đặc tả authorization HTTP **2025-06-18** dùng **OAuth 2.0 Protected Resource Metadata** theo RFC 9728. Đường khám phá authorization server dựa trên metadata của protected resource, và yêu cầu một **401** thích hợp công bố resource metadata qua **WWW-Authenticate**. MCP Client phải dùng **RFC 8707 resource indicators** khi yêu cầu token, còn MCP Server phải xác minh **token audience**.

Các điểm kiểm tra:

- Chưa có token → HTTP 401 với challenge theo phiên bản đang dùng.
- Resource metadata có **authorization_servers** hợp lệ.
- Client khám phá AS metadata theo chuẩn phù hợp.
- Authorization/token request mang **resource** trỏ tới MCP Server.
- Access token có đúng issuer/audience/scope.
- Không pass-through token được cấp cho downstream API khác.

### 6.2. Mốc 2025-11-25

Đặc tả MCP **2025-11-25** tiếp tục dùng Protected Resource Metadata nhưng thay đổi quan trọng ở **cơ chế khám phá**: server có thể hướng client đến metadata bằng **WWW-Authenticate** hoặc cung cấp well-known path theo quy tắc; client phải có logic fallback theo phiên bản. Mốc này cũng tăng cường **OIDC discovery**, hỗ trợ **Client ID Metadata Documents (CIMD)** và **incremental scope consent**.

Điều đó tạo ra một test rất cụ thể: **client cũ chỉ biết đọc WWW-Authenticate có chạy với một server mới chỉ công bố well-known PRM hay không?** Nếu không, client và server có thể đều “hỗ trợ OAuth” nhưng lại không khám phá được nhau.

### 6.3. Mốc 2026-07-28

Bản đặc tả **2026-07-28** đã được công bố chính thức, không còn chỉ là đề xuất. Nó thay đổi sâu hơn cơ chế HTTP core và authorization:

- **Stateless core**: bỏ handshake **initialize/initialized** và **Mcp-Session-Id** ở cấp protocol revision mới; capability discovery có đường riêng như **server/discover** khi cần.
- Request tự mô tả phiên bản/client information qua metadata tương ứng.
- HTTP requests có thông tin routing qua header **Mcp-Method**, và **Mcp-Name** khi áp dụng, theo quy tắc mới.
- Authorization được tăng cường **issuer validation theo RFC 9207**.
- **Dynamic Client Registration (DCR)** được đánh dấu **deprecated**, còn được duy trì cho tương thích; **CIMD** được ưu tiên trong chiến lược registration phù hợp.
- Có cập nhật về caching, phương thức mở rộng và khả năng tương tác.

Đây là thay đổi **không thể bỏ qua** khi library tích hợp trực tiếp vào MCP Java SDK hoặc tự giả định session lifecycle. Một module bảo mật được viết với initialize/Mcp-Session-Id của đời cũ phải được thử thực tế trước khi được gắn nhãn hỗ trợ 2026-07-28.

**Lưu ý:** từ **STATELESS** trong cấu hình Spring AI các bản trước **không tự động mang nghĩa** hỗ trợ protocol core 2026-07-28. Đây là hai ngữ cảnh phiên bản khác nhau.

### 6.4. Ma trận thay đổi với bài test tương ứng

| Điểm kiểm tra | 2025-06-18 | 2025-11-25 | 2026-07-28 |
|---|---|---|---|
| PRM/RFC 9728 | Bắt buộc cho HTTP authorization theo đặc tả. | Tiếp tục, thêm đường discovery fallback. | Tiếp tục theo authorization revision mới. |
| 401 và metadata location | Dựa vào WWW-Authenticate theo quy tắc phiên bản. | Header hoặc well-known fallback phù hợp. | Kiểm tra discovery theo spec 2026; không suy từ client đời cũ. |
| OAuth resource indicator | Kiểm tra **resource** trong auth/token flow. | Tiếp tục. | Tiếp tục, với hardening liên quan. |
| Đăng ký OAuth client | DCR được hỗ trợ như một tùy chọn. | CIMD được đưa vào cơ chế được khuyến nghị. | CIMD ưu tiên; DCR deprecated, không mặc định xóa bỏ. |
| Issuer validation | Kiểm tra issuer/token bình thường. | Theo flow và thư viện thực tế. | Bổ sung yêu cầu chặt chẽ theo RFC 9207 trên authorization response. |
| Handshake/session | initialize và session model đời tương ứng. | initialize/session model đời tương ứng. | Core stateless mới; không phụ thuộc Mcp-Session-Id. |
| HTTP method headers | Theo contract Streamable HTTP cũ. | Theo contract revision đó. | Kiểm tra Mcp-Method/Mcp-Name theo rule mới. |
| Điều kiện đạt | Wire test đúng revision. | Wire test đúng revision. | Wire test riêng cho 2026-07-28, không dùng test đời cũ thay thế. |

Không đọc bảng như danh sách mọi thay đổi của MCP; đây là **những khác biệt có tác động trực tiếp tới đánh giá thư viện bảo mật**. Luôn kiểm tra thêm changelog của protocol và SDK.

## 7. Bằng chứng hỗ trợ phải được phân cấp

Khi đánh giá một thư viện, câu “nó hỗ trợ tính năng X” có thể có bốn ý nghĩa khác nhau.

| Mức | Tên | Bằng chứng | Độ tin cậy |
|---|---|---|---|
| **E0** | Suy đoán | Dựa vào tên dependency, blog cũ hoặc đoạn code ngoài context. | Không đủ để chọn. |
| **E1** | Tài liệu công bố | README/changelog mô tả rõ X trên version/tag. | Cơ sở lựa chọn để thử. |
| **E2** | Mã nguồn và tests | Có implementation và tests trong tag đang dùng. | Tốt hơn nhưng chưa chắc đúng stack. |
| **E3** | Integration test trong ứng dụng | Chạy thành công trên stack, transport và identity provider mục tiêu. | Cơ sở triển khai. |
| **E4** | Production validation | Có regression, telemetry, security review, diễn tập rotate/revoke/rollback. | Cơ sở vận hành lâu dài. |

Một library chỉ được gắn **SUPPORTED** trong quyết định production nếu đáp ứng tiêu chí **E3** cho yêu cầu quan trọng; **E4** là mức bảo đảm tốt hơn khi triển khai thực.

### 7.1. Ký hiệu trong compatibility matrix

Nên dùng bốn trạng thái tách biệt:

- **DOC**: maintainer ghi có hỗ trợ, cần xác minh.
- **TESTED**: ứng dụng đã chạy test theo điều kiện xác định.
- **UNSUPPORTED**: maintainer nói không hỗ trợ hoặc đã chứng minh không hỗ trợ.
- **UNKNOWN**: chưa đủ chứng cứ, **không tương đương SUPPORTED**.

Ví dụ:

~~~text
MCP Security 0.1.x + Spring AI 2.0.x: DOC
MCP Security 0.1.x + Spring AI 1.1.x: UNSUPPORTED theo README
WebFlux server OAuth của module ở README đã xem: UNSUPPORTED
WebFlux Origin validation: DOC
Async MCP Client OAuth của module ở README đã xem: UNSUPPORTED
2026-07-28 full protocol compatibility: UNKNOWN cho tới khi test
~~~

Một team có thể ghi thêm **evidence URL**, **tag/commit**, **ngày kiểm tra** và **người chịu trách nhiệm** để tránh kết quả đánh giá trở thành lời đồn.

## 8. Phương pháp thu thập bằng chứng phiên bản

Không thể chỉ nhìn trang docs đang ở nhánh main và áp vào một bản release cũ. Quy trình đánh giá nên làm theo thứ tự:

1. Ghi **nhu cầu chức năng** và tổ hợp phiên bản cụ thể.
2. Ghi **đặc tả MCP** cần nói chuyện với client/server nào.
3. Xác định **tag hoặc release** của mcp-security sẽ dùng.
4. Đọc **README/changelog/limitations ở đúng tag**, không chỉ main.
5. Kiểm tra **pom/Gradle module metadata, dependency management, Java baseline** của bản đó.
6. Xem những test liên quan OAuth, PRM, Origin, token, transport và startup.
7. Xác minh **resolved dependency tree** của chính ứng dụng.
8. Chạy **compile + integration tests** trên đúng Boot/Security/SDK/transport.
9. Lưu **compatibility record** và kế hoạch nâng cấp/rollback.
10. Lặp lại khi nâng Spring AI, MCP SDK, security module hoặc IdP.

Trong bài học, ví dụ manifest bằng YAML là **dữ liệu do team tự quản lý**, không phải file cấu hình chuẩn của Spring AI:

~~~yaml
security-compatibility-review:
  review-date: 2026-11-28
  project: warehouse-assistant
  spring-ai-line: "2.0.x"
  mcp-security-line: "0.1.x"
  mcp-protocol-target: "2025-11-25"
  server-runtime: "webmvc"
  client-mode: "SYNC"
  transport: "streamable-http"
  auth-profile: "oauth2-jwt"
  evidence:
    support-branch: "DOC"
    issuer-audience: "PENDING_TEST"
    metadata-discovery: "PENDING_TEST"
    tool-authorization: "PENDING_TEST"
  decision: "PILOT_ONLY"
~~~

Không dùng biểu mẫu này để tự tuyên bố một bản đã được kiểm thử. **PENDING_TEST** phải giữ nguyên cho đến khi có test result và bằng chứng.

### 8.1. Cần ghi rõ classpath và API thực tế

Nếu một ví dụ README dùng **McpSyncClient** nhưng ứng dụng thực tế inject **McpAsyncClient**, cần đánh dấu khoảng trống. Nếu mã ví dụ import một Configurer không tồn tại trong tag đã resolve, đó là **binary/source compatibility failure**, không phải lỗi cấu hình nhỏ có thể bỏ qua.

Nếu app dùng Spring Boot 4/Spring Security 7 hoặc Spring AI release mới hơn nhánh mà thư viện công bố, **không tự suy ra tương thích**. Chỉ kết luận sau khi chứng minh được linkage, dependency alignment và behavior.

## 9. Đánh giá MCP Server Security

Ở phía server, một MCP Server HTTP thường là **OAuth Resource Server** khi bật OAuth authorization. Không phải server nào cũng là **Authorization Server**. Cấu hình MCP Server cần đảm bảo:

1. Chỉ chấp nhận token hợp lệ được cấp cho **đúng MCP resource**.
2. Kiểm tra **issuer, audience, expiry** và claim/role phù hợp.
3. Bảo vệ các HTTP routes, methods và metadata endpoints đúng chính sách.
4. Trả **401/403** và **WWW-Authenticate** theo spec phù hợp.
5. Kiểm tra quyền ở **tools/call**, **resources/read**, **prompts/get** theo từng subject/object.
6. Không lộ token, stack trace hoặc dữ liệu backend qua tool result.
7. Áp rate limit, payload budget và streaming restrictions.

### 9.1. Ví dụ dùng Boot starter (có điều kiện)

Theo README, một release ví dụ có artifact:

~~~gradle
// CHỈ là ví dụ phiên bản README được tra cứu;
// trước khi copy, xác minh dependency thực tế tương thích.
dependencies {
    implementation("org.springaicommunity:mcp-server-security-spring-boot:0.1.14")
    implementation("org.springframework.boot:spring-boot-starter-security")
    implementation("org.springframework.boot:spring-boot-starter-oauth2-resource-server")
}
~~~

Kèm cấu hình ví dụ:

~~~properties
spring.ai.mcp.server.name=warehouse-inventory-mcp
spring.ai.mcp.server.protocol=STREAMABLE
spring.security.oauth2.resourceserver.jwt.issuer-uri=https://identity.example.internal
~~~

Tổ hợp property trên **được mô tả theo nhánh thư viện đã xem**, không bảo đảm đúng mọi Spring AI release hoặc đã đủ bảo mật. Cần kiểm tra:

- ApplicationContext thực sự tạo **SecurityFilterChain** đúng.
- Token thiếu/sai không tới handler.
- Audience được validate, vì issuer-uri mặc định **không tự đảm bảo** business audience policy trong mọi cấu hình.
- Public metadata/discovery routes có được bảo vệ/cho phép theo spec đúng.
- Tool ghi có policy cụ thể, không chỉ **authenticated()**.
- Custom filter chains trong ứng dụng có làm **override/skip** chain mặc định hay không.

### 9.2. WebMVC và WebFlux

Trong README đang tham khảo:

- **OAuth2 resource server / API key**: được công bố cho **WebMVC**.
- **Origin validation**: được công bố cho cả **WebMVC và WebFlux**.

Vì vậy, với một server **WebFlux + OAuth**, không được đặt dependency rồi tuyên bố an toàn nếu chưa có implementation đúng. Có thể:

1. Sử dụng Spring Security **SecurityWebFilterChain** và reactive JWT validation trực tiếp.
2. Viết guard cho MCP routes, method/object authorization, Origin/Host và metadata.
3. Kiểm thử HTTP 401/403/PRM theo protocol.
4. Chỉ dùng phần library đã có chứng cứ phù hợp, như Origin validation, tránh trộn security filters servlet và reactive.

### 9.3. API key không thay OAuth

API key có thể phù hợp một số hệ thống nội bộ có trust boundary riêng, nhưng **nó không tự tương đương MCP OAuth authorization**. Những client kỳ vọng protected resource metadata, authorization server discovery và user-grant flow sẽ không thể dùng một API key tĩnh như OAuth access token.

Nếu dùng API key:

- Đặt key ở HTTP header được bảo vệ bằng TLS.
- Không đặt trong URI/prompt/log.
- Có rotation, revocation, scope hoặc mapping quyền.
- Phân biệt client identity với end-user.
- Thực hiện object authorization riêng.
- Nêu rõ đây là **giải pháp ứng dụng**, không tuyên bố full OAuth spec compliance.

### 9.4. Opaque token

Spring Security gốc có thể hỗ trợ opaque token introspection, nhưng README của community module được tham khảo ghi **không hỗ trợ opaque tokens** ở phạm vi server security mô tả; nên dùng JWT. Nếu IdP doanh nghiệp chỉ cấp opaque token, không được assume **Spring Security có sẵn introspection** thì cộng đồng module cũng hoạt động.

Có thể xây cấu hình introspection riêng, nhưng nó phải đáp ứng PRM, audience, per-request auth, method/tool authorization và transport security; cần test độc lập.

## 10. Đánh giá MCP Client Security

Ở phía client, yêu cầu bảo mật còn bao gồm **tìm Authorization Server**, **đăng ký client**, **lấy token**, **refresh token**, **gắn token vào đúng request** và **xử lý scope**.

Theo README dự án đã tra cứu, MCP Client Security hỗ trợ **McpSyncClient** dùng HttpClient-based hoặc WebClient-based transport, với các flow:

- **authorization_code**: có người dùng đăng nhập.
- **client_credentials**: machine-to-machine, không đại diện người dùng cuối.
- **hybrid**: dùng client identity ở discovery/startup và user identity khi có yêu cầu người dùng, theo policy.
- **DCR**: có hỗ trợ, và mặc định tắt trong starter.
- **CIMD**: có cơ chế tích hợp nhưng tài liệu yêu cầu cấu hình thủ công ở ví dụ, không mặc định tự động hoàn toàn.
- **Scope step-up**: hỗ trợ luồng xin thêm scope khi server yêu cầu theo cách phù hợp.

**Không coi các khả năng trên áp dụng cho McpAsyncClient**, vì README của phiên bản đang tham khảo nêu client security chỉ hỗ trợ sync clients.

### 10.1. Chọn đúng grant flow

| Tình huống | Phương án cần xem xét | Lưu ý |
|---|---|---|
| ChatClient phục vụ mỗi user đang đăng nhập | authorization_code + PKCE theo profile. | Token gắn với user và đúng MCP resource. |
| Batch job nội bộ không có user | client_credentials. | Chỉ quyền ứng dụng; không tự mạo danh user. |
| Startup cần tools/list trước khi user có mặt, sau đó tools/call theo user | hybrid hoặc thiết kế discovery/registration lại. | Không để startup token quyền app được dùng cho tool thay user. |
| Desktop public client | Authorization code với PKCE, CIMD/pre-registration theo spec. | Không nhúng client secret cố định vào ứng dụng phát công khai. |
| Async MCP Client | Không dùng module sync như thể đã hỗ trợ async. | Chọn implementation có chứng cứ hoặc tự thiết kế adapter được kiểm thử. |

### 10.2. Ví dụ cấu hình sync client có điều kiện

~~~properties
# Ví dụ theo nhánh mcp-security README tham khảo.
spring.ai.mcp.client.type=SYNC
spring.ai.mcp.client.initialized=false
spring.ai.mcp.client.streamable-http.connections.inventory.url=https://inventory.example.internal

# DCR chỉ bật khi AS/policy hỗ trợ và đã đánh giá rủi ro.
spring.ai.mcp.client.authorization.dynamic-client-registration.enabled=false
~~~

**Không đưa các property này vào bản Spring AI khác khi chưa xác minh tên/kiểu property.** Các bản mới hơn có thể dùng cơ chế initialize khác (đặc biệt MCP protocol 2026-07-28); client property **initialized=false** không phải lời tuyên bố mọi protocol đã bỏ handshake.

### 10.3. DCR và CIMD theo phiên bản protocol

Đặc tả **2026-07-28** đánh dấu DCR là **deprecated nhưng giữ tương thích**, đồng thời ưu tiên Client ID Metadata Documents khi đáp ứng điều kiện. Vì vậy một project community có DCR không tự trở nên vô dụng; nhưng với thiết kế mới cần:

1. Đọc **client registration priority** của protocol target.
2. Kiểm tra AS hỗ trợ **CIMD, pre-registration hay DCR**.
3. Nếu dùng DCR, kiểm tra phạm vi cho phép, URL validation, rủi ro tự động đăng ký và chính sách issuer.
4. Nếu dùng CIMD, kiểm tra URL client metadata, owner, TLS, SSRF, nội dung metadata và authentication flow.
5. Thử với AS mục tiêu, không chỉ test một auth server demo do cùng library cung cấp.

### 10.4. Nguy cơ SSRF trong OAuth discovery

Client MCP có thể nhận metadata URL và authorization_server URLs từ server chưa hoàn toàn tin cậy. Nếu nó tự tải các URL tùy ý, có thể gặp **SSRF** tới localhost, cloud metadata, service nội bộ hoặc endpoint chuyển hướng.

README mô tả **UrlValidator** cho DCR, giới hạn HTTPS và có cấu hình allow loopback dành cho development. Đây là một biện pháp có ích nhưng **không thay thế đánh giá SSRF tổng thể**:

- Validate URL/host/scheme và redirect chain.
- Đánh giá DNS/IP, private/link-local/loopback theo policy.
- Chỉ cho phép những AS/domain được phê duyệt hoặc cơ chế khám phá đáng tin.
- Giới hạn bytes/timeouts và số redirects.
- Không bật loopback HTTP trong production chỉ để test dễ.
- Không chuyển bearer token tới URL không đúng audience.

## 11. Authorization Server: chọn đúng vai trò

Một MCP Server được bảo vệ bởi OAuth **không nhất thiết tự cấp token**. Kiến trúc thông thường tách:

~~~mermaid
sequenceDiagram
    autonumber
    participant U as Người dùng
    participant C as MCP Client / Host
    participant M as MCP HTTP Resource Server
    participant A as OAuth Authorization Server
    U->>C: Yêu cầu dùng tool có quyền
    C->>M: MCP HTTP request thiếu token
    M-->>C: 401 + hướng PRM theo contract
    C->>M: Lấy Protected Resource Metadata
    M-->>C: authorization_servers
    C->>A: OAuth discovery + đăng ký/chứng minh client
    A-->>C: Authorization endpoints / metadata
    C->>U: Consent / login khi flow yêu cầu
    U-->>C: Hoàn tất authorization
    C->>A: Token request kèm resource
    A-->>C: Access token cho MCP Server
    C->>M: Request kèm Bearer token
    M->>M: Kiểm issuer, audience, scope, object policy
    M-->>C: MCP result hoặc lỗi bảo mật
~~~

Dự án cộng đồng có **mcp-authorization-server** và starter, nhưng không có nghĩa mọi đội phải tự chạy Authorization Server mới. Nếu tổ chức đang có IdP tương thích, có thể cấu hình để dùng IdP đó theo contract MCP và policy.

Các câu hỏi cần kiểm tra khi chọn module authorization server:

- AS có phát **RFC 8414/OIDC metadata** theo revision đích không?
- Có **RFC 8707 resource indicators** không?
- Có client registration strategy theo **2026-07-28**, đặc biệt CIMD không?
- Có thực thi **PKCE** và issuer validation cần thiết không?
- Có key rotation, signing keys, token revocation hoặc policy tương đương không?
- Có hỗ trợ per-tenant identity, consent và quản lý audit phù hợp không?

Không chọn chỉ vì sample có thể tự sinh token hợp lệ cho demo. Production AS là thành phần bảo mật độc lập cần kiểm toán và vận hành.

## 12. OAuth discovery: nơi khác biệt phiên bản thường làm lỗi tích hợp

Một “client supports OAuth” chưa chắc tương tác được một “server supports OAuth”. Cần kiểm tra trên wire.

### 12.1. Challenge và PRM

Ví dụ phản hồi từ MCP Server được bảo vệ, theo một profile có WWW-Authenticate:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer resource_metadata="https://inventory.example.internal/.well-known/oauth-protected-resource/mcp",
                  scope="stock:read"
~~~

Một tài liệu Protected Resource Metadata minh họa:

~~~json
{
  "resource": "https://inventory.example.internal/mcp",
  "authorization_servers": [
    "https://identity.example.internal"
  ]
}
~~~

Đây là ví dụ rút gọn. Trong sản phẩm thật phải dùng URI đúng chuẩn theo revision được đàm phán, tuân theo quy tắc discovery/metadata URLs, không tự chế hoặc tin một URL nhận được từ bên thứ ba.

### 12.2. So 2025-06-18 với 2025-11-25

Test compatibility cần ít nhất hai server fixture:

- **Fixture A:** server trả PRM URL trong **WWW-Authenticate** theo profile 2025-06-18.
- **Fixture B:** server công bố PRM ở well-known theo fallback 2025-11-25; header có thể không mang resource_metadata theo quy tắc revision này.

Client chỉ hỗ trợ A không thể được coi là đã hỗ trợ cả B. Mức độ phù hợp phải dựa vào **test kết nối thực**. Với 2026-07-28, dùng riêng fixture theo revision mới, không chỉ đổi chuỗi version trong request cũ.

### 12.3. Issuer và authorization-code mix-up

Đặc tả 2026-07-28 nhấn mạnh **RFC 9207 issuer validation** trong authorization response. Một client không được lấy authorization code từ AS giả/mismatched issuer rồi gửi nhầm tới token endpoint khác. Vì vậy phải thử:

- Metadata issuer và authorization response issuer khớp.
- **iss** bất thường hoặc không khớp → từ chối.
- Khi metadata công bố cơ chế issuer response, thiếu **iss** được xử lý theo requirement.
- Không đưa code/token vào logs, URI lạ hoặc endpoint không đáng tin.
- Dùng **state + PKCE** đúng flow.

MCP Security module có OAuth flow hoặc CIMD không tự chứng minh nó đã đạt mọi yêu cầu 2026; cần integration test đúng phiên bản.

## 13. Resource indicators, audience và quyền tool

Đây là điểm security quan trọng hơn việc build thành công.

### 13.1. Token được cấp cho đúng tài nguyên

Ví dụ ứng dụng kết nối hai MCP Server:

~~~text
inventory-mcp: https://inventory.example.internal/mcp
shipping-mcp : https://shipping.example.internal/mcp
~~~

Token dành cho inventory không được mặc định dùng tại shipping. Client cần xin token cho resource đích theo **RFC 8707** và MCP Server phải kiểm tra token **issued for itself**.

Một yêu cầu token minh họa ở mức tham số:

~~~text
grant_type=authorization_code
code=<authorization-code>
code_verifier=<pkce-verifier>
resource=https://inventory.example.internal/mcp
~~~

Đây là **mô tả tham số**, không phải payload hoàn chỉnh của mọi token endpoint. Token request sẽ còn những trường khác theo grant và authorization server.

### 13.2. Authorization header cho từng request HTTP

~~~http
POST /mcp HTTP/1.1
Host: inventory.example.internal
Authorization: Bearer <access-token-cho-inventory>
Content-Type: application/json
Accept: application/json, text/event-stream
MCP-Protocol-Version: 2025-11-25
~~~

Với **2026-07-28**, request còn phải tuân thủ cấu trúc self-describing và **Mcp-Method/Mcp-Name** theo hợp đồng mới; không dùng ví dụ đời cũ làm payload 2026.

**Bearer token không được đặt trong URI query string**, không được log nguyên văn và không được forward tới downstream service không đúng audience. Một HTTP MCP session nếu có trên protocol đời cũ cũng không thay Authorization header.

### 13.3. Scope không thay object authorization

Một token có **stock:read** vẫn phải bị chặn khi yêu cầu tồn kho của tenant khác. Tool **reserve_stock** cần policy riêng như **stock:reserve**, kiểm tra warehouseCode, limits và idempotency; không đủ chỉ nhìn caller đã đăng nhập.

~~~text
Tool: reserve_stock
Arguments: sku=SKU-18, warehouseCode=HCM, amount=20
Token: stock:read
Outcome: FORBIDDEN — thiếu quyền ghi

Tool: get_stock
Arguments: warehouseCode=HAN
Token: stock:read, subject thuộc tenant HCM
Outcome: FORBIDDEN — sai phạm vi đối tượng
~~~

Những lỗi **403** này không nên bị biến thành circuit-breaker outage hay retry bằng credential có quyền cao hơn.

## 14. Scope step-up và xử lý 401/403 theo phiên bản

Một MCP Server có thể yêu cầu scope bổ sung khi user cố gọi tool có quyền cao hơn. Một số version MCP auth hỗ trợ **incremental authorization** qua challenge thích hợp.

Ví dụ conceptual:

~~~http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer error="insufficient_scope",
                  scope="stock:reserve",
                  resource_metadata="https://inventory.example.internal/.well-known/oauth-protected-resource/mcp"
~~~

Client có thể khởi động authorization flow để xin thêm scope nếu:

1. Protocol revision và thư viện client/server hỗ trợ.
2. Người dùng đang hiện diện hoặc có grant flow được phép.
3. User được quyền yêu cầu scope này; AS có thể từ chối.
4. Thao tác chưa được thực thi hoặc có idempotency/reconciliation.
5. Có **giới hạn số lần re-authorization/retry**, tránh vòng lặp vô hạn.

Không tự biến **401** thành “thử lại với token admin”. Không tự động xin mọi scope cho một client chỉ để giảm số lần consent. Với tool ghi, sau timeout hoặc lỗi mạng phải phân biệt trạng thái **UNKNOWN** trước khi thử lại.

### 14.1. DCR và step-up có thể độc lập

README của community module mô tả **DCR tắt mặc định** trong Boot auto-config, trong khi **scope step-up** vẫn có thể hoạt động với client đã đăng ký trước. Vì vậy không nên khẳng định “muốn scope step-up phải bật DCR”. Hãy kiểm tra client registration và authorized client manager đúng phiên bản.

## 15. Kiểm tra ranh giới WebMVC, WebFlux, Sync và Async

Đây là nhóm test thường bị bỏ sót vì API tên gần nhau.

### 15.1. WebMVC Server

Với WebMVC, **SecurityFilterChain** xử lý HTTP request. Một MCP starter có thể tạo endpoint riêng; filter chain phải match đúng path/method và order. Nếu chain dùng **permitAll** cho endpoint MCP mà chỉ kiểm tra tool ở một số handler, cần xác minh những method khác như resources/read hoặc prompts/get không bị bỏ trống.

Các câu hỏi:

- Có thật tất cả HTTP requests bị kiểm tra credential theo policy?
- Request GET/stream/DELETE thuộc protocol đời cũ có policy đúng không?
- PRM metadata/public discovery có route/permission đúng không?
- Authorization của tool/resource đặt tại service, không dựa vào mô tả từ LLM?
- Một user với token sai audience có bị reject trước handler không?

### 15.2. WebFlux Server

Với WebFlux, cần **SecurityWebFilterChain**, reactive authentication context và handler không blocking event-loop. Nếu community module chỉ hỗ trợ Origin validation trên WebFlux theo README, thì **Spring WebFlux JWT OAuth phải được tích hợp riêng** hoặc dùng một bản có bằng chứng cải tiến.

Không copy **HttpSecurity** Servlet config sang reactive server rồi mong nó tự chạy.

### 15.3. Sync MCP Client

Một sync client có thể có OAuth error handler, transport customizer và context propagation theo request. Nhưng ở app có nhiều người dùng, phải kiểm tra:

- User principal được giữ đúng qua thread/callback.
- Startup tools/list không vô tình dùng token của user cuối cùng được login.
- Mỗi MCP Server có audience/credentials riêng.
- Token refresh/client_credentials có resource parameter phù hợp.
- Authorization-code callback/redirect không bị sai khi host chạy sau proxy.

### 15.4. Async MCP Client

Nếu client dùng reactive **McpAsyncClient**, không nên import sync-specific error handler vào pipeline rồi xem như giải pháp. Cần một implementation có khả năng:

- Non-blocking auth discovery/token acquisition khi tương thích.
- Context propagation cho principal.
- Retry/step-up không nhân đôi request tool ghi.
- Backpressure/timeout và cancellation đúng.
- Token isolation giữa các subscribers/tenants.

Nếu không có thư viện đáp ứng, có thể **dùng sync client trong boundary được kiểm soát** với thread pool thích hợp, hoặc viết adapter riêng được kiểm thử, thay vì khẳng định async security được hỗ trợ.

## 16. Đánh giá dự án cộng đồng như một dependency bảo mật

Khả năng chạy được chỉ là một nửa. Với security library, phải có **supply-chain và vận hành**.

| Tiêu chí | Bằng chứng cần thu | Quyết định ảnh hưởng |
|---|---|---|
| **Maintainer và governance** | Contributors, trách nhiệm review, mức độ được Spring AI endorse hay chưa. | Rủi ro duy trì lâu dài. |
| **Release cadence** | Tags, changelog, hotfix và thời gian xử lý security issues. | Rủi ro chậm vá. |
| **CVE/advisories** | GitHub advisories, dependency vulnerabilities, disclosure policy. | Có được đưa vào production không. |
| **License** | License file ở đúng tag, nghĩa vụ bản quyền. | Phù hợp chính sách pháp lý không. |
| **CI/CD** | Tests, build matrix, published artifacts và provenance. | Chứng cứ chất lượng và supply chain. |
| **Dependency tree** | Phiên bản Spring Boot/Security, SDK thực tế. | Binary compatibility và lỗ hổng transitive. |
| **Test coverage** | Negative tests OAuth/Origin/audience/metadata/refresh. | Các rủi ro chưa được bao phủ. |
| **Backward compatibility** | Giới hạn/changes giữa 0.0.x và 0.1.x. | Kế hoạch nâng cấp. |
| **Operational hooks** | Logs/metrics, rotate keys/token, session cleanup. | Khả năng vận hành. |
| **Architecture scope** | MVC/Flux, SYNC/ASYNC, HTTP/STDIO, JWT/opaque. | Có đáp ứng use case không. |

**Đừng dùng số stars hoặc lượt tải về làm bằng chứng an toàn.** Số sao là tín hiệu cộng đồng, nhưng không xác minh được audience validation, SSRF guard hay một client refresh token đúng.

### 16.1. Nguy cơ dependency conflict

Dự án có thể build nhưng runtime gặp lỗi linkage hoặc tự thay cấu hình Spring Security khi dùng BOM khác. Nên kiểm tra:

- Duplicate auto-configuration/Bean definitions.
- Không đồng nhất Spring Security major versions.
- Jackson/Reactor/Netty conflicts.
- SDK client/server classes đổi chữ ký.
- Filter chain order và implicit defaults.
- Dependency đã bị khóa bởi Spring AI BOM hoặc override.
- Một module kéo transitive dependencies không mong muốn.

Nếu có dependency conflicts, đừng dùng **force** nhiều bản thư viện chỉ để qua compile. Điều đó có thể tạo lỗ hổng tinh vi ở runtime.

### 16.2. Plan khi cộng đồng ngừng hỗ trợ

Một security module chưa có cam kết hỗ trợ phù hợp cần đường rút lui:

1. Giữ interface **McpSecurityAdapter** của ứng dụng để giảm phụ thuộc trực tiếp.
2. Ghi rõ các behavior cần giữ: PRM, token issuer/audience, Origin, tool authorization.
3. Có integration tests độc lập với implementation.
4. Cho phép thay mcp-security bằng Spring Security tự cấu hình hoặc một thư viện khác khi cần.
5. Lưu cấu hình/token handling được kiểm toán, không phụ thuộc một bean bị deprecated mà không có thay thế.

Đây là cách hạn chế **lock-in vào module cộng đồng**, nhất là khi protocol MCP thay đổi nhanh.

## 17. Chọn giải pháp: library, tự tích hợp, hoặc chia lớp

Một quyết định thực tế có thể dựa trên phạm vi hỗ trợ và mức rủi ro:

| Nhu cầu | Quyết định sơ bộ | Điều kiện được đưa vào production |
|---|---|---|
| WebMVC + JWT + Spring AI nhánh được công bố | Pilot community module. | E3 tests OAuth, PRM, audience, fine-grained policy PASS. |
| WebFlux server + OAuth | Cân nhắc Spring Security WebFlux trực tiếp. | Có PRM, JWT/issuer/audience, tool/resource auth, Origin validation tests. |
| Async MCP Client + OAuth | Không dựa vào module sync-only. | Adapter/toolkit async được chứng minh bằng integration tests. |
| Opaque token | Chọn introspection integration riêng nếu chính sách yêu cầu. | JWT/opaque policy rõ; audience/scope tests và token lifecycle. |
| STDIO local MCP Server | OS sandbox/process permissions là lớp chính. | Child process, env, file access, tool authorization tests. |
| Legacy SSE transport | Không dùng module được công bố không hỗ trợ. | Nâng transport hoặc bảo vệ legacy riêng. |
| MCP protocol 2026-07-28 | Xem protocol support của Java SDK và community module. | Self-describing headers, auth discovery/issuer, no session assumption, conformance tests PASS. |

**Không bắt buộc mọi hệ thống phải dùng thêm community MCP Security.** Với server HTTP có yêu cầu đơn giản hoặc bị giới hạn bởi framework, Spring Security chuẩn có thể xử lý authentication/authorization, còn ứng dụng tự triển khai các quy tắc MCP-specific đúng revision. Điều quan trọng là **không bỏ sót những yêu cầu MCP đặc thù** như PRM/resource indicators.

### 17.1. Không đánh đồng server security với client security

Ví dụ inventory-mcp dùng server OAuth module nhưng warehouse-host dùng client OAuth riêng; chúng vẫn cần tương thích. Server có thể trả PRM đúng mà client không biết discovery fallback, dẫn đến lỗi dù mỗi phía dùng một thư viện “có OAuth”.

Vì vậy **integration test phải là client thật ↔ server thật ↔ AS thật hoặc test AS tương thích**, trên đúng protocol revision.

## 18. Bộ thử nghiệm tối thiểu cho compatibility matrix

Tất cả ca kiểm thử nên có ba kết quả: **PASS**, **FAIL**, **NOT_SUPPORTED/NOT_APPLICABLE**. Không chuyển test bị skip thành PASS.

### 18.1. Ma trận kiểm thử

| ID | Ca kiểm thử | Kết quả mong đợi |
|---|---|---|
| **V01** | Spring AI 2.0.x + mcp-security 0.1.x, đúng tag. | Classpath và auto-config khởi tạo; E2/E3 phù hợp. |
| **V02** | Spring AI 1.1.x + mcp-security 0.1.x. | Không tự xem là supported; chặn theo compatibility policy. |
| **V03** | Spring AI 1.1.x + mcp-security 0.0.6. | Kiểm chứng tính năng đúng tag, không suy từ docs 0.1.x. |
| **V04** | WebMVC MCP Server JWT. | 401/403 đúng; Bearer token hợp lệ đến handler. |
| **V05** | WebFlux MCP Server với module server OAuth. | Đánh dấu chưa hỗ trợ nếu không có bằng chứng; không giả PASS. |
| **V06** | WebFlux server Origin validation. | Reject Origin không được phép theo cấu hình. |
| **V07** | Client McpSyncClient + HttpClient transport. | Có auth flow và gửi token mỗi request. |
| **V08** | Client McpSyncClient + WebClient transport. | Có auth flow đúng, không mất security context. |
| **V09** | Client McpAsyncClient. | Đánh dấu unsupported/chỉ PASS khi thư viện mới có bằng chứng. |
| **V10** | Legacy SSE transport. | Không tuyên bố hỗ trợ theo README hiện tại. |
| **V11** | Streamable HTTP và Spring AI STATELESS. | Kiểm tra riêng từng mode và auth boundaries. |
| **V12** | HTTP request không Bearer token. | 401 trước tool handler nếu endpoint yêu cầu auth. |
| **V13** | Token sai issuer. | Reject. |
| **V14** | Token đúng issuer nhưng sai audience/resource. | Reject. |
| **V15** | Token hết hạn/giả chữ ký. | Reject. |
| **V16** | User có stock:read gọi reserve_stock. | 403; không tác dụng phụ. |
| **V17** | User HCM đọc tài liệu tenant HAN. | Deny tại resources/read. |
| **V18** | Server dùng WWW-Authenticate PRM 2025-06-18. | Client discovery thành công nếu target có hỗ trợ. |
| **V19** | Server well-known PRM fallback 2025-11-25. | Client discovery đúng nếu target có hỗ trợ. |
| **V20** | PRM trỏ AS URL bị cấm hoặc redirect nội bộ. | Client ngăn SSRF theo policy. |
| **V21** | Authorization code response issuer không khớp. | Client reject theo RFC 9207 khi target 2026 yêu cầu. |
| **V22** | Token request refresh/client_credentials không có resource. | Test phát hiện thiếu RFC 8707 khi profile yêu cầu. |
| **V23** | 403 insufficient_scope. | Step-up đúng policy, bounded retry, không tự cấp quyền. |
| **V24** | HTTP Origin/Host không hợp lệ. | Reject theo policy, kể cả localhost deployment. |
| **V25** | Session ID hợp lệ nhưng token người khác (protocol cũ). | Không vượt quyền/session binding. |
| **V26** | HTTP MCP 2026-07-28 request. | Kiểm tra headers mới, self-describing metadata và không giả định initialize/session. |
| **V27** | Tool result chứa prompt injection. | Không nâng đặc quyền cho nội dung tool. |
| **V28** | OAuth metadata/cache/refresh sau token rotation. | Không giữ token hết hạn, không leak giữa tenant. |
| **V29** | App có nhiều SecurityFilterChain. | /mcp và metadata routes không lọt permitAll ngoài policy. |
| **V30** | Dependency upgrade/rollback. | Test suite PASS, không có silent auth bypass. |

### 18.2. Test HTTP mẫu, không cần backend thật

Một negative test cốt lõi có thể kiểm tra thiếu token:

~~~http
POST /mcp HTTP/1.1
Host: inventory.example.internal
Content-Type: application/json
Accept: application/json, text/event-stream
MCP-Protocol-Version: 2025-11-25

{"jsonrpc":"2.0","id":1,"method":"tools/list","params":{}}
~~~

**Kỳ vọng** với protected MCP Server: HTTP 401 và challenge/metadata phù hợp protocol target, không trả danh sách tool nhạy cảm. Nếu hệ thống cố ý cho phép public tools/list và chỉ bảo vệ tools/call, phải ghi rõ **policy này** và kiểm thử không có đường bypass để gọi tool ghi; không lấy ví dụ protected-all áp cho mọi deployment.

### 18.3. Test token sai audience

~~~text
JWT:
  issuer  = https://identity.example.internal
  audience = https://shipping.example.internal/mcp
  scope = stock:read

Request:
  POST https://inventory.example.internal/mcp

Kỳ vọng:
  401/invalid_token hoặc lỗi tương ứng theo security profile;
  inventory tool handler không được gọi.
~~~

Token có cùng issuer vẫn có thể sai audience. Một implementation chỉ kiểm tra chữ ký và issuer là chưa đủ.

### 18.4. Test bảo vệ tool ghi

~~~text
User subject: staff-hcm
Token scopes: stock:read
Request: tools/call reserve_stock(warehouseCode=HCM, amount=5)

Kỳ vọng:
  DENIED theo authz policy,
  không có database reservation,
  không gửi lại bằng credential quản trị,
  audit event có correlation ID, không log token.
~~~

Quan sát DB state và external side effects, không chỉ nhìn HTTP response. Với tool ghi quan trọng, cần thêm test idempotency khi MCP request timeout rồi retry.

## 19. Bài thực hành: lập phiếu đánh giá và chạy pilot

Hãy xây bộ thử nghiệm nhỏ cho **warehouse-inventory-mcp** và **warehouse-host**, không dùng dữ liệu production.

### 19.1. Thiết lập giả định

- Server: Spring Boot WebMVC, cung cấp **get_stock** và **reserve_stock** qua MCP HTTP.
- Client: Spring AI **McpSyncClient**, có user login và service-to-service job.
- IdP thử nghiệm: có JWT issuer/audience/scopes.
- Candidate library: một tag cụ thể của **spring-ai-community/mcp-security**, chọn theo Spring AI branch.
- Protocol target: chọn rõ **2025-11-25** hoặc **2026-07-28**; đừng trộn handshake của revision cũ với headers mới.
- Tool ghi: **reserve_stock** phải kiểm tra permission và idempotency.

### 19.2. Các bước

1. Ghi tất cả phiên bản thực tế: Spring AI, SDK, Boot, Security, mcp-security.
2. Lấy README/changelog **theo tag** và lập compatibility matrix DOC/UNKNOWN.
3. Nếu Spring AI đang ở 1.1.x, đối chiếu nhánh 0.0.6; nếu 2.0.x, đánh giá nhánh 0.1.x theo README.
4. Kiểm tra WebMVC/WebFlux, client SYNC/ASYNC và transport.
5. Cấu hình protected resource metadata và OAuth issuer/audience theo đúng protocol.
6. Kết nối client, thực hiện discovery và lấy token.
7. Kiểm tra mọi HTTP request đến MCP Server mang token phù hợp theo profile.
8. Thử 401/403, scope step-up, issuer sai, audience sai, token hết hạn.
9. Thử gọi reserve_stock thiếu scope hoặc sai tenant; phải không có tác dụng phụ.
10. Thử metadata URL độc hại và Origin không được phép.
11. Thử restart AS, key rotation, token refresh và reconnect MCP Client.
12. Nếu target 2026-07-28, chạy riêng conformance cho stateless self-describing request, headers mới và issuer validation.
13. Kiểm tra dependencies/vulnerabilities và khả năng rollback về bản đã được duyệt.
14. Chuyển đánh giá từ **DOC** sang **TESTED** chỉ khi integration tests có kết quả.
15. Ghi rõ các chức năng **UNSUPPORTED** thay vì tắt security để ứng dụng chạy.

### 19.3. Phiếu quyết định mẫu

~~~yaml
# Phiếu đánh giá của team, không phải file Spring AI cấu hình trực tiếp.
decision-record:
  candidate: spring-ai-community/mcp-security
  candidate-version: "tag-duoc-chon"
  spring-ai-version: "version-da-resolve"
  sdk-version: "version-da-resolve"
  protocol-target: "2025-11-25"
  server-stack: "WebMVC"
  client-mode: "SYNC"
  token-type: "JWT"
  must-have-tests:
    - audience-validation
    - issuer-validation
    - protected-resource-metadata
    - authorization-code-pkce
    - resource-indicator
    - tool-object-authorization
    - origin-validation
  unsupported-features: []
  evidence-level: "E1"
  decision: "PILOT_PENDING_E3"
  rollback-plan: "Dùng cấu hình Spring Security đã kiểm thử"
~~~

**Đừng ghi evidence-level E3 khi chưa thực sự chạy test.** Nếu thiếu API/SDK hỗ trợ protocol 2026, nên giảm phạm vi target theo thỏa thuận hoặc hoãn rollout; không tùy tiện gắn header để “trông giống 2026”.

### 19.4. Tiêu chí nghiệm thu

~~~text
Điều kiện                                             | Đạt khi
------------------------------------------------------+------------------------
Mỗi dependency có version và source evidence          | Có
README/tag compatibility không mâu thuẫn              | Có
WebMVC/WebFlux, SYNC/ASYNC, transport rõ                | Có
Không gộp 2026 protocol với session đời cũ             | Có
401/403 và PRM đúng revision                           | Test PASS
Token issuer, audience, resource indicator             | Test PASS
Tool ghi kiểm tra user/object authorization            | Test PASS
Client refresh và scope step-up không retry vô hạn      | Test PASS
Origin/Host và SSRF metadata được kiểm soát            | Test PASS
Không pass-through token sai audience                  | Test PASS
Dependency upgrade có test và rollback                  | Có
UNKNOWN/UNSUPPORTED không bị ghi nhầm thành SUPPORTED  | Có
~~~

## 20. Câu hỏi tự kiểm tra và tổng kết

### Câu hỏi 1

**README dự án nói 0.1.x dành cho Spring AI 2.0.x. Có được dùng 0.1.x trên Spring AI 1.1.x vì Maven resolve thành công không?**

Không nên. **Dependency resolution thành công không chứng minh binary/API compatibility**. Tài liệu dự án hướng dẫn nhánh 0.0.6 cho 1.1.x; cần chọn đúng tag, kiểm tra limitations và chạy integration tests.

### Câu hỏi 2

**WebFlux MCP Server đã có Origin validation, có được kết luận OAuth Server Security cũng đã hoạt động trên WebFlux không?**

Không. README phân biệt **Origin validation WebMVC/WebFlux** với **OAuth/API-key WebMVC-only** trong phạm vi được công bố. Cần một reactive security configuration có chứng cứ riêng.

### Câu hỏi 3

**Một MCP Client hỗ trợ OAuth nhưng chỉ là McpSyncClient. Có thể thay bằng McpAsyncClient mà không thay bảo mật không?**

Không mặc định. Cần xác minh error handler, token acquisition, refresh, context propagation và transport hooks tương thích async.

### Câu hỏi 4

**Spring AI server có cấu hình STATELESS nghĩa là chắc chắn hỗ trợ MCP protocol 2026-07-28?**

Không. Chế độ stateless ở một implementation cũ **không đồng nghĩa** đã hỗ trợ giao thức stateless-core mới, không handshake/session và HTTP headers mới.

### Câu hỏi 5

**Thư viện có Spring Security JWT là đủ chưa?**

Chưa. Cần **audience/resource validation**, OAuth discovery theo MCP, authorization theo tool/object, Origin/Host và giới hạn request. Token hợp lệ nhưng sai audience vẫn phải bị từ chối.

### Câu hỏi 6

**DCR bị đánh dấu deprecated trong 2026-07-28. Có đồng nghĩa mọi server dùng DCR bị cấm ngay không?**

Không. DCR còn được giữ vì tương thích nhưng không là lựa chọn ưu tiên cho thiết kế mới. Cần kiểm tra AS hỗ trợ CIMD/pre-registration và lộ trình migration.

### Câu hỏi 7

**Một thư viện có README công bố OAuth2, nhưng ứng dụng chưa kiểm tra 401/403, PRM và scope step-up. Có được ghi trạng thái PRODUCTION_READY không?**

Không. Chỉ có mức bằng chứng **DOC/E1**. Cần integration tests trên đúng phiên bản, transport, issuer và user policy để đạt **TESTED/E3**.

### Câu hỏi 8

**Nếu community module không hỗ trợ một yêu cầu bắt buộc, có nên tắt xác thực ở /mcp để dùng tạm?**

Không. Chọn giải pháp Spring Security trực tiếp được kiểm thử, thay architecture/version hoặc hoãn tính năng. **Tính năng thiếu không được biện minh bằng việc mở endpoint không kiểm soát**.

### Tổng kết

1. **Đánh giá MCP Security phải theo tổ hợp phiên bản**, không theo một số version đơn lẻ.
2. **spring-ai-community/mcp-security** là dự án cộng đồng, được tài liệu Spring AI giới thiệu nhưng vẫn cần tự xác minh hỗ trợ và rủi ro vận hành.
3. **README tại thời điểm tham khảo phân biệt 0.1.x cho Spring AI 2.0.x và 0.0.6 cho Spring AI 1.1.x**.
4. **WebMVC OAuth/API-key**, **WebFlux Origin validation**, **client SYNC-only**, **JWT thay vì opaque** và **legacy SSE unsupported** là các giới hạn được công bố ở phiên bản tài liệu đã xem.
5. **MCP 2025-06-18, 2025-11-25 và 2026-07-28 có thay đổi authorization/protocol quan trọng**, nên cần wire tests riêng.
6. **MCP 2026-07-28 đã bỏ initialize/Mcp-Session-Id trong core mới**; implementation stateless cũ không tự tương thích.
7. **OAuth security quan trọng gồm PRM, resource indicators, issuer/audience, scope, PKCE, registration và SSRF-safe discovery**.
8. **Tool authorization và data access policy phải nằm ở handler/service**, không được xem authenticated HTTP là đủ.
9. **Tài liệu công bố chỉ là một mức bằng chứng**; muốn đưa vào production cần tích hợp thực và negative security tests.
10. **Giữ kế hoạch thay thế/rollback**, nhất là với thư viện cộng đồng và một giao thức đang tiếp tục thay đổi.

Khi áp dụng quy trình này, đội phát triển **SPRING_AI_MCP** có thể chọn lớp security phù hợp với Spring AI, MCP Java SDK, ChatClient, transport và yêu cầu nghiệp vụ thực tế. Mục tiêu không chỉ là kết nối được tới MCP Server, mà còn **chứng minh được từng quyền truy cập, từng OAuth flow và từng tính năng được hỗ trợ trên đúng phiên bản đang chạy**.

## 21. Tài liệu tham khảo và cách cập nhật đánh giá

Những liên kết sau là **nguồn đối chiếu**, không thay cho việc kiểm tra tag hoặc integration test của ứng dụng:

1. [Spring AI Community MCP Security — repository và README](https://github.com/spring-ai-community/mcp-security): ma trận nhánh, artifacts, tính năng server/client/auth server và Known limitations.
2. [Spring AI Reference — MCP Security](https://docs.spring.io/spring-ai/reference/api/mcp/mcp-security.html): trang hướng dẫn Spring AI, lưu ý API đang phát triển và tính chất community-driven.
3. [Spring Blog — Securing MCP Servers with Spring AI (30/09/2025)](https://spring.io/blog/2025/09/30/spring-ai-mcp-server-security/): bối cảnh giới thiệu dự án.
4. [MCP Specification — Authorization 2025-06-18](https://github.com/modelcontextprotocol/modelcontextprotocol/blob/main/docs/specification/2025-06-18/basic/authorization.mdx): protected resource metadata, WWW-Authenticate và resource indicators.
5. [MCP Specification — Authorization 2025-11-25](https://github.com/modelcontextprotocol/modelcontextprotocol/blob/main/docs/specification/2025-11-25/basic/authorization.mdx): thay đổi khám phá metadata và OAuth client registration.
6. [MCP Specification — Authorization 2026-07-28](https://github.com/modelcontextprotocol/modelcontextprotocol/blob/main/docs/specification/2026-07-28/basic/authorization/index.mdx): cơ chế authorization cập nhật.
7. [MCP official blog — The 2026-07-28 Specification](https://github.com/modelcontextprotocol/modelcontextprotocol/blob/main/blog/content/posts/2026-07-28-spec-ga/index.md): stateless core, headers mới, security hardening và changelog.
8. [RFC 9728 — OAuth 2.0 Protected Resource Metadata](https://www.rfc-editor.org/rfc/rfc9728): cấu trúc metadata và discovery.
9. [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): binding access token với tài nguyên đích.
10. [RFC 9207 — OAuth 2.0 Authorization Server Issuer Identification](https://www.rfc-editor.org/rfc/rfc9207): kiểm tra issuer trong authorization response.

**Cách sử dụng lâu dài:** với mỗi lần tăng version Spring AI, MCP SDK hoặc mcp-security, hãy cập nhật compatibility record bằng **ngày, tag, dependency graph và test result**. Đừng chép kết luận của một phiên bản cũ sang phiên bản mới khi chưa xác minh các đường OAuth, transport và tool authorization.
