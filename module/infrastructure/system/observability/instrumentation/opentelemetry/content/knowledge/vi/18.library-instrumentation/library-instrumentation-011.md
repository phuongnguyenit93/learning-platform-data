# Giảm phụ thuộc vào hằng số ngữ nghĩa chưa ổn định

## Mục tiêu học tập

Sau bài này, người học có thể:

- Giải thích Semantic Conventions và vai trò của chúng trong việc chuẩn hóa spans, metrics, logs, Resource và attributes.
- Phân biệt convention đã ổn định với convention đang phát triển, thử nghiệm hoặc đã deprecated.
- Nhận diện rủi ro khi thư viện dùng trực tiếp hằng số hoặc kiểu dữ liệu của semantic convention chưa ổn định.
- Tách phần phụ thuộc vào convention khỏi API nghiệp vụ bằng adapter hoặc lớp tương thích có phạm vi nhỏ.
- Ưu tiên constants và schema đã ổn định, đồng thời cô lập convention chưa ổn định ở một điểm tích hợp.
- Quản lý phiên bản semantic conventions, instrumentation và schema URL trong Java/Spring Boot.
- Lập kế hoạch chuyển đổi convention, kiểm soát dual emission và cập nhật dashboard/alert.
- Viết contract tests để phát hiện thay đổi tên, kiểu dữ liệu, unit, cardinality và semantics.

## Bối cảnh

Bài học thuộc module `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY`. Module hướng dẫn tích hợp OpenTelemetry vào ứng dụng Java/Spring Boot để thu thập traces, metrics và logs có ngữ cảnh thống nhất. Khi nhiều service và thư viện cùng phát telemetry, Semantic Conventions giúp các hệ thống dùng chung tên attribute, metric, event và cấu trúc dữ liệu để truy vấn, so sánh và liên kết dữ liệu.

Tuy nhiên, không phải convention nào cũng đã ổn định. Một số convention đang được phát triển hoặc thử nghiệm có thể đổi tên attribute, kiểu dữ liệu, giá trị enum, metric instrument, unit hay cấu trúc span khi cộng đồng hoàn thiện đặc tả. Nếu thư viện công khai các hằng số chưa ổn định trong API của mình, người dùng sẽ bị kéo theo thay đổi của convention dù logic nghiệp vụ không đổi.

Mục tiêu của bài là thiết kế ranh giới phụ thuộc hợp lý: dùng convention ổn định làm hợp đồng chung; cô lập phần chưa ổn định trong adapter có thể thay thế; và kiểm thử để việc nâng cấp không làm thay đổi dữ liệu observability ngoài dự kiến.

## 1. Semantic Conventions là gì?

Semantic Conventions (semconv) là các quy ước chuẩn hóa cách đặt tên và diễn giải dữ liệu observability. Chúng định nghĩa những điều như:

- Attribute keys và value types, ví dụ `http.request.method`, `http.response.status_code` hoặc `service.name`.
- Giá trị được phép hoặc cách biểu diễn một loại thông tin, ví dụ protocol, operation hay error type.
- Span names, SpanKind và attributes cho HTTP, RPC, database, messaging và runtime.
- Metric names, instrument type, unit và ý nghĩa của aggregation.
- Log attributes, event names và mối liên hệ với trace context.
- Resource attributes mô tả service, process, host, container và deployment.

Semconv giúp backend hiểu dữ liệu mà không cần mỗi ứng dụng tự định nghĩa một schema riêng. Ví dụ, nếu nhiều HTTP server cùng phát `http.request.method` và `http.response.status_code` theo cùng semantics, dashboard có thể nhóm dữ liệu từ nhiều service theo một cách nhất quán.

### 1.1. API/SDK và Semantic Conventions là hai lớp khác nhau

OpenTelemetry API/SDK cung cấp cơ chế tạo span, record measurement, emit LogRecord, quản lý Context và export telemetry. Semantic Conventions định nghĩa ý nghĩa của tên, kiểu và cấu trúc được gắn lên các signal đó.

Ứng dụng có thể tạo span hợp lệ bằng OpenTelemetry API nhưng vẫn dùng attribute name riêng, không theo semconv. Ngược lại, dùng đúng constant semconv không bảo đảm SDK/exporter được cấu hình đúng. Cần kiểm tra riêng API lifecycle, convention contract và pipeline export.

### 1.2. Constants chỉ là cách biểu diễn trong mã nguồn

Thư viện Java semconv thường cung cấp generated constants hoặc `AttributeKey` để giảm lỗi gõ sai tên và kiểu. Constant giúp code dễ đọc và đồng bộ với catalog, nhưng mức ổn định của constant phụ thuộc convention mà nó đại diện và phiên bản artifact.

Không nên suy ra rằng một hằng số đã ổn định chỉ vì nó nằm trong một JAR hoặc có tên class dễ dùng. Hãy kiểm tra stability metadata, tài liệu của convention và trạng thái phát hành của artifact.

## 2. Mức độ ổn định của Semantic Conventions

Semconv được phát triển theo mức độ trưởng thành. Tên trạng thái và metadata cụ thể có thể phụ thuộc convention family và phiên bản, nhưng khi đánh giá một convention cần phân biệt ít nhất các nhóm sau:

| Trạng thái | Ý nghĩa | Cách sử dụng |
|---|---|---|
| Development | Nội dung còn đang được thiết kế; cấu trúc và semantics có thể thay đổi đáng kể. | Không dùng làm hợp đồng công khai cho thư viện dùng chung. |
| Experimental | Đã có đề xuất/triển khai để thử nghiệm nhưng chưa có cam kết ổn định đầy đủ. | Chỉ dùng có kiểm soát, cô lập và ghi rõ version. |
| Stable | Đã đạt mức ổn định theo chính sách semconv; thay đổi tương thích được quản lý chặt hơn. | Ưu tiên cho instrumentation dùng rộng và schema dài hạn. |
| Deprecated | Convention cũ được khuyến nghị thay thế hoặc không nên dùng cho triển khai mới. | Lập kế hoạch migration; không mở rộng phụ thuộc mới. |

Deprecated không nhất thiết có nghĩa convention bị xóa ngay. Nó báo hiệu người dùng cần chuyển sang convention thay thế theo lộ trình được công bố. Cần đọc ghi chú migration để biết thời gian duy trì, chế độ tương thích và cách chuyển đổi.

### 2.1. Stable không có nghĩa mọi chi tiết bất biến vĩnh viễn

Stable convention có cam kết tương thích theo chính sách của dự án, nhưng một convention vẫn có thể được thay thế trong tương lai bằng convention mới, với quá trình deprecation và migration được công bố. Vì vậy, ứng dụng vẫn cần quản lý phiên bản, schema và thay đổi theo release.

### 2.2. Phân loại theo từng thuộc tính, không theo toàn bộ package

Một package hoặc artifact có thể chứa các convention thuộc nhiều mức trưởng thành. Không gắn nhãn toàn bộ dependency là “stable” chỉ vì một số constants trong đó đã ổn định.

Trước khi dùng một constant, hãy xác định:

- Convention family nào sở hữu key đó?
- Attribute/metric/event cụ thể có trạng thái nào?
- Tài liệu có ghi migration hoặc deprecation không?
- Java constant được sinh từ phiên bản semconv nào?
- Instrumentation agent/library có phát cùng key theo phiên bản đó không?

## 3. Rủi ro khi phụ thuộc trực tiếp vào constants chưa ổn định

Giả sử một thư viện Java tự instrument HTTP client và sử dụng một constant thuộc convention đang thử nghiệm. Khi convention đổi tên key hoặc chuyển kiểu dữ liệu, thư viện có thể gặp nhiều vấn đề:

- **Compile-time coupling:** nâng phiên bản semconv làm constant đổi tên, chuyển package hoặc bị xóa; mã nguồn không biên dịch.
- **Runtime schema drift:** code vẫn biên dịch nhưng phát key/value khác với dashboard, query hoặc backend đang chờ.
- **Type mismatch:** attribute chuyển từ string sang integer hoặc enum value thay đổi; backend có thể nhận schema không nhất quán.
- **Semantic mismatch:** cùng tên nhưng ý nghĩa thay đổi, ví dụ giá trị đại diện cho route template thay vì URL đầy đủ.
- **Metric contract change:** metric name, instrument type, unit hoặc aggregation thay đổi, làm dashboard/alert tính sai.
- **Public API leakage:** người dùng thư viện phải import package incubating hoặc đồng bộ phiên bản semconv chỉ vì một chi tiết nội bộ.
- **Upgrade pressure:** một thay đổi nhỏ trong convention buộc nhiều service phải nâng cấp đồng thời.

Rủi ro không chỉ nằm ở compile error. Một hệ thống có thể vẫn chạy bình thường nhưng dữ liệu observability bị phân mảnh thành hai schema, khiến so sánh qua thời gian không còn chính xác.

## 4. Nguyên tắc giảm coupling

### 4.1. Ưu tiên convention đã ổn định

Khi có convention stable cho đại lượng cần đo, dùng convention đó thay cho key tự đặt hoặc key experimental. Dùng generated constants từ artifact stable nếu phiên bản thư viện cung cấp và dependency phù hợp.

Không tạo tên riêng như `my.http.method` nếu đã có convention chuẩn tương ứng. Tên riêng chỉ nên dành cho thông tin đặc thù của ứng dụng chưa có convention chuẩn, và cần có namespace rõ ràng như `app.*` hoặc domain prefix của tổ chức.

### 4.2. Không để constants experimental lan ra API công khai

Nếu cần thử một convention chưa ổn định:

- Giữ constant và mapping trong một package nội bộ.
- Không yêu cầu người dùng thư viện truyền `AttributeKey` experimental vào constructor công khai.
- Không expose kiểu dữ liệu sinh từ package incubating trong public method signature.
- Đặt adapter/facade nhỏ để thay implementation khi convention đổi.
- Ghi rõ version và lý do dùng convention đó.

### 4.3. Tách domain model khỏi telemetry schema

Logic nghiệp vụ không nên phụ thuộc tên attribute của OpenTelemetry. Ví dụ, service biết request có `method`, `route` và `status`; lớp instrumentation chịu trách nhiệm ánh xạ chúng sang semconv. Nếu key thay đổi, chỉ lớp mapping cần cập nhật.

### 4.4. Không copy toàn bộ catalog vào code riêng

Tự định nghĩa lại hàng trăm constants tạo một bản sao catalog khó đồng bộ. Hãy dùng generated stable constants khi phù hợp; chỉ tạo adapter cho phần chưa ổn định hoặc cần hỗ trợ nhiều schema song song.

## 5. Tổ chức dependency trong Java

Java semconv được phát hành dưới dạng artifact riêng với các phần ổn định và phần đang phát triển/incubating tùy release. Tên artifact, package và class có thể thay đổi theo phiên bản. Hãy dùng đúng release được tài liệu OpenTelemetry Java semconv công bố, thay vì giả định package từ một ví dụ cũ vẫn tồn tại.

Ví dụ Maven minh họa việc khai báo dependency stable semconv:

```xml
<properties>
  <otel.semconv.version>YOUR_VERIFIED_SEMCONV_VERSION</otel.semconv.version>
</properties>

<dependencies>
  <dependency>
    <groupId>io.opentelemetry</groupId>
    <artifactId>opentelemetry-semconv</artifactId>
    <version>${otel.semconv.version}</version>
  </dependency>
</dependencies>
```

Thay `YOUR_VERIFIED_SEMCONV_VERSION` bằng phiên bản đã kiểm tra trên repository/tài liệu chính thức. Không sao chép một version cố định từ bài viết vào mọi project. BOM của OpenTelemetry có thể quản lý API/SDK/exporter theo phạm vi của nó; kiểm tra dependency management thực tế và pin semconv artifact nếu BOM không quản lý phiên bản đó.

Nếu bắt buộc dùng convention chưa ổn định, chỉ thêm artifact incubating tương ứng vào module instrumentation cần nó. Tránh đưa dependency đó vào module domain hoặc API chung của thư viện.

### 5.1. Phân biệt API/SDK version và semconv version

OpenTelemetry API/SDK và Semantic Conventions có vòng đời phát hành liên quan nhưng không phải cùng một khái niệm phiên bản. API version cho biết contract của API/SDK; semconv version cho biết catalog conventions được đóng gói. Khi nâng cấp, kiểm tra compatibility của cả hai thay vì suy luận rằng cùng một số version luôn có nghĩa cùng schema.

### 5.2. Tránh shading hoặc copy constant từ dependency

Không copy class generated từ semconv artifact vào thư viện của mình chỉ để né dependency. Việc này tạo bản sao khó theo dõi, có thể giữ lại convention deprecated và làm mất thông tin nguồn gốc/version. Nếu cần lớp tương thích, chỉ định nghĩa các key nội bộ thật sự cần thiết và ghi rõ mapping.

## 6. Dùng adapter để cô lập convention chưa ổn định

Một adapter chuyển dữ liệu domain sang telemetry attributes. Code nghiệp vụ gọi adapter theo ý nghĩa, không phụ thuộc constant cụ thể.

### 6.1. Ví dụ lớp mapping ổn định

```java
import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.api.trace.Span;

public final class HttpTelemetryAttributes {
    static final AttributeKey<String> REQUEST_METHOD =
        AttributeKey.stringKey("http.request.method");
    static final AttributeKey<String> ROUTE =
        AttributeKey.stringKey("http.route");
    static final AttributeKey<Long> RESPONSE_STATUS_CODE =
        AttributeKey.longKey("http.response.status_code");

    private HttpTelemetryAttributes() {}

    public static void record(
        Span span, String method, String route, int statusCode) {
        span.setAttribute(REQUEST_METHOD, method);
        span.setAttribute(ROUTE, route);
        span.setAttribute(RESPONSE_STATUS_CODE, (long) statusCode);
    }
}
```

Ví dụ minh họa adapter với các key HTTP stable. Trong project thực tế, ưu tiên generated constants từ semconv stable artifact khi phiên bản đang dùng cung cấp đúng key và type. Adapter giúp caller không phải import semconv constants; contract tests sẽ bảo vệ tên/type của key.

### 6.2. Cô lập key đang thử nghiệm

Nếu một convention experimental cần được thử, đặt mapping trong một implementation riêng:

```java
import io.opentelemetry.api.common.Attributes;

interface HttpAttributeMapper {
    Attributes map(HttpRequestData request);
}

final class StableHttpAttributeMapper implements HttpAttributeMapper {
    @Override
    public Attributes map(HttpRequestData request) {
        return Attributes.builder()
            .put(HttpTelemetryAttributes.REQUEST_METHOD, request.method())
            .put(HttpTelemetryAttributes.ROUTE, request.routeTemplate())
            .build();
    }
}

final class ExperimentalHttpAttributeMapper implements HttpAttributeMapper {
    // Experimental keys and value conversion stay inside this class.
}
```

Đây là cấu trúc minh họa; trong mã thật, quyết định public/private và visibility của constants cần phù hợp module. Không để experimental mapper trở thành default chỉ vì nó được phát hành mới hơn.

### 6.3. Adapter không phải nơi che giấu semantics sai

Adapter chỉ giảm phạm vi thay đổi. Nó không làm cho một key experimental trở nên stable, cũng không tự chuyển đổi dữ liệu cũ trong backend. Cần ghi lại schema version, mapping và lộ trình loại bỏ adapter khi convention chính thức ổn định.

## 7. Khi nào nên dùng custom attributes?

Nếu không có semconv phù hợp, ứng dụng có thể phát custom attribute theo namespace riêng. Hãy bảo đảm:

- Tên mô tả đúng ý nghĩa và không xung đột key chuẩn.
- Kiểu dữ liệu nhất quán giữa các service.
- Giá trị không chứa dữ liệu nhạy cảm.
- Cardinality được giới hạn.
- Description và unit được ghi trong tài liệu instrumentation.
- Có chủ sở hữu và kế hoạch thay thế nếu sau này xuất hiện semconv stable tương ứng.

Không dùng custom key để né convention chuẩn đã có. Điều đó làm mất khả năng tương tác giữa dashboard, backend và instrumentation của các thư viện khác.

### 7.1. Tránh đưa dữ liệu động vào attributes

Không dùng user ID, email, request ID, session ID hoặc URL đầy đủ có query/path ID làm attribute dimension nếu không có lý do rõ ràng. Cardinality cao làm tăng chi phí lưu trữ và có thể lộ dữ liệu cá nhân.

Ưu tiên route template như `/orders/{orderId}` thay cho `/orders/84729`. Attribute ổn định vừa dễ truy vấn vừa giảm số time series.

## 8. Semantic Convention migration

Convention có thể thay đổi theo hướng stable, thay thế convention cũ hoặc chuẩn hóa lại tên/type. Migration cần xem xét toàn bộ producer và consumer của telemetry.

### 8.1. Ví dụ đổi tên HTTP attributes

Trong quá trình chuẩn hóa HTTP conventions, một số key cũ như `http.method`, `http.status_code` hoặc `http.url` có thể được thay bằng key mới như `http.request.method`, `http.response.status_code` và các URL attributes chi tiết hơn. Đây là ví dụ về kiểu migration; phải đối chiếu đúng bảng migration của phiên bản semconv/instrumentation đang dùng trước khi thay đổi.

Không chỉ đổi chuỗi constant. Hãy kiểm tra:

- Type của attribute có thay đổi không?
- Giá trị có được chuẩn hóa khác trước không?
- Route có phải route template thay vì URL đầy đủ không?
- Span name và SpanKind có thay đổi không?
- Metric name, instrument type hoặc unit có thay đổi không?
- Dashboard, alert và truy vấn backend có đang dùng key cũ không?

### 8.2. Dùng opt-in migration khi instrumentation hỗ trợ

Một số instrumentation/Java agent cung cấp cấu hình opt-in để chọn semantic convention family hoặc chế độ tương thích. Ví dụ có thể gặp biến `OTEL_SEMCONV_STABILITY_OPT_IN` với lựa chọn phát convention mới hoặc chế độ phát cả convention cũ và mới trong giai đoạn chuyển đổi.

Với một số phiên bản HTTP instrumentation, giá trị như `http` chọn convention HTTP mới, còn `http/dup` yêu cầu phát cả convention cũ và mới trong giai đoạn chuyển tiếp. Đây chỉ là ví dụ theo family/version có hỗ trợ; không áp dụng mặc định cho mọi signal hoặc mọi bản Java agent.

Không coi biến này là cờ toàn cục áp dụng giống nhau cho mọi thư viện. Giá trị hợp lệ, signal/family được hỗ trợ và hành vi mặc định phụ thuộc phiên bản instrumentation. Đọc tài liệu migration của đúng agent/library release và kiểm tra output thực tế.

### 8.3. Dual emission chỉ là cầu nối tạm thời

Chế độ phát cả key cũ và mới có thể giúp dashboard chuyển dần, nhưng có rủi ro:

- Log/span có nhiều attributes gần nghĩa nhau.
- Metric có thể tạo hai series, tăng cardinality và chi phí.
- Dashboard có thể cộng cả hai series và đếm đôi.
- Backend query có thể chọn nhầm key cũ hoặc mới.

Nếu dùng dual emission, xác định ngày bắt đầu/kết thúc, nơi nào đọc key mới, cách tránh đếm đôi và tiêu chí xóa key cũ. Không duy trì hai schema vô thời hạn.

## 9. Schema URL và phiên bản dữ liệu

OpenTelemetry hỗ trợ schema URL để mô tả schema conventions gắn với Resource hoặc instrumentation scope trong những trường hợp phù hợp. Schema URL giúp downstream biết dữ liệu tuân theo phiên bản schema nào và có thể hỗ trợ chuyển đổi khi pipeline có component tương thích.

Schema URL không tự sửa attribute, không tự nâng cấp dữ liệu và không bảo đảm mọi backend tự chuyển đổi. Nếu producer phát key theo schema mới nhưng schema URL thiếu hoặc sai, downstream có thể diễn giải không chính xác.

Khi nâng semconv:

1. Xác định schema URL/semconv version tương ứng nếu instrumentation hỗ trợ.
2. Kiểm tra Collector processor/translator có hỗ trợ schema transition đó không.
3. Xác minh backend giữ được Resource, scope và attribute mapping.
4. Không tự gán schema URL mới nếu dữ liệu thực tế vẫn theo schema cũ.
5. Kiểm tra trace/metric/log sau khi qua từng pipeline boundary.

## 10. Tránh coupling với Java Agent và auto instrumentation

Java agent có thể tự tạo spans và attributes theo semconv mà agent hỗ trợ. Khi ứng dụng đồng thời tạo span thủ công, cần tránh ghi lại cùng một attribute hoặc tự tạo server/client span trùng.

Nguyên tắc:

- Để agent sở hữu instrumentation framework mà agent đã hỗ trợ tốt.
- Thêm manual attributes cho ngữ cảnh nghiệp vụ chưa có sẵn.
- Dùng semconv stable khi bổ sung span/metric thủ công.
- Nếu cần experimental convention, cô lập trong adapter và pin phiên bản.
- Kiểm tra agent release notes trước khi nâng cấp vì convention output có thể thay đổi theo release.

Không ghi đè giá trị agent đã tạo bằng một giá trị khác semantics. Nếu cần bổ sung thông tin, dùng custom attribute có namespace riêng hoặc theo đúng convention extension đã được định nghĩa.

## 11. Contract tests cho semantic conventions

Contract test bảo vệ những điều consumer dựa vào: tên key, type, unit, span kind, metric instrument và semantics.

### 11.1. Kiểm tra attribute key và type

Với adapter của ứng dụng, viết test xác nhận key phát ra đúng và type đúng:

```java
@Test
void recordsStableHttpAttributes() {
    Span span = spanExporterTestHelper.startSpan();

    HttpTelemetryAttributes.record(
        span, "GET", "/orders/{orderId}", 200);
    span.end();

    SpanData data = spanExporterTestHelper.finishedSpan();
    Attributes attributes = data.getAttributes();

    assertThat(attributes.get(AttributeKey.stringKey("http.request.method")))
        .isEqualTo("GET");
    assertThat(attributes.get(AttributeKey.stringKey("http.route")))
        .isEqualTo("/orders/{orderId}");
    assertThat(attributes.get(AttributeKey.longKey("http.response.status_code")))
        .isEqualTo(200L);
}
```

Đây là ví dụ kiểm tra contract của adapter; `spanExporterTestHelper` đại diện cho helper dựa trên `SdkTracerProvider` và in-memory span exporter trong test. Trong code thực tế, có thể đọc `SpanData` trực tiếp từ exporter. Test nên kiểm tra cả type và giá trị, không chỉ kiểm tra key tồn tại.

### 11.2. Kiểm tra metric semantics

Với metric conventions, kiểm tra:

- Tên metric và unit.
- Instrument type: Counter, UpDownCounter, Histogram hoặc Gauge.
- Temporality/aggregation theo reader và exporter.
- Attribute dimensions và cardinality.
- Ý nghĩa của measurement, không chỉ giá trị số.

Đổi một metric từ Counter sang Gauge nhưng giữ nguyên tên có thể làm dashboard và alert diễn giải sai dù code vẫn biên dịch.

### 11.3. Compatibility tests qua nhiều phiên bản

Khi nâng semconv artifact hoặc Java agent:

- Chạy contract tests của adapter.
- So sánh output trước/sau bằng fixture hoặc OTLP receiver.
- Kiểm tra dashboard/alert queries dùng schema mới.
- Kiểm tra Resource và instrumentation scope.
- Xác nhận không có duplicate do dual emission hoặc auto/manual instrumentation.

Không khóa test vào implementation detail như tên class generated nếu mục tiêu là bảo vệ contract telemetry. Test tên/type/value phát ra sẽ bền hơn test class nội bộ của dependency.

## 12. Quản lý version và release

Một thư viện instrumentation nên công bố rõ:

- Phiên bản OpenTelemetry API/SDK mà nó tương thích.
- Phiên bản semconv artifact đã được kiểm thử.
- Convention families nào được dùng và trạng thái của chúng.
- Những convention experimental nào đang bật và lý do.
- Schema URL/migration path nếu có.
- Cách người dùng nâng cấp mà không làm hỏng dashboard hoặc query.

### 12.1. Pin version có chủ đích

Không dùng dynamic version như `LATEST` hoặc range rộng cho semconv trong build phát hành. Pin phiên bản cụ thể để cùng một commit tạo cùng schema. Dùng dependency lock/dependency management của project và kiểm tra dependency convergence.

### 12.2. Nâng cấp có kiểm soát

Khi nâng semconv version, xem release notes, migration guide và generated API changes. Chạy compile, contract tests và integration tests. Nếu output schema thay đổi, phát hành thay đổi có ghi chú rõ thay vì âm thầm thay đổi trong patch release của thư viện.

### 12.3. Không để version semconv thành public API nếu không cần

Nếu thư viện chỉ cần phát một tập nhỏ attributes stable, không yêu cầu người dùng import hoặc cấu hình semconv artifact cùng version. Giữ mapping trong implementation và chỉ công khai các method nghiệp vụ như `recordHttpRequest(...)` hoặc `recordDatabaseCall(...)`.

## 13. Những lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Nâng semconv làm compile fail | Code import constant/package experimental đã đổi. | Cô lập dependency qua adapter; dùng stable constants nếu có. |
| Dashboard mất dữ liệu sau nâng agent | Attribute key hoặc value schema đã đổi. | Đối chiếu migration guide, cập nhật query và kiểm tra output. |
| Có hai cột attribute cho cùng ý nghĩa | Dual emission hoặc custom key tồn tại song song với semconv mới. | Chọn một schema đích, đặt thời hạn xóa key cũ. |
| Metric tăng gấp đôi | Dashboard cộng cả metric cũ và mới trong dual emission. | Chỉnh query và xác minh instrument/series identity. |
| Backend không hiểu schema URL | Schema URL thiếu, sai hoặc translator không hỗ trợ. | Kiểm tra Resource/scope schema metadata và pipeline compatibility. |
| Library yêu cầu người dùng nâng semconv liên tục | Constant experimental bị lộ trong public API. | Ẩn constant trong module implementation và phát hành facade ổn định. |
| Attribute cùng tên nhưng sai type | Mapping không theo convention version hoặc test chỉ kiểm tra tên. | Contract test cả key, type, value và semantics. |
| Custom attributes có cardinality cao | Dùng ID hoặc giá trị động làm dimension. | Dùng route template và tập giá trị hữu hạn. |
| Agent và manual span phát duplicate | Hai instrumentation owner cùng đo một boundary. | Chọn một owner và chỉ bổ sung ngữ cảnh còn thiếu. |

## 14. Quy trình áp dụng trong thư viện Java/Spring Boot

1. **Kiểm kê telemetry hiện tại.** Liệt kê Resource, span attributes, metric names, units, log fields và nguồn tạo chúng.
2. **Phân loại stability.** Đối chiếu từng convention với tài liệu và semconv version đang dùng.
3. **Ưu tiên stable schema.** Thay key tự đặt hoặc experimental bằng convention stable khi có mapping tương đương.
4. **Tạo adapter boundary.** Đưa constants chưa ổn định vào một package implementation nhỏ.
5. **Giữ public API ở mức domain.** Không expose generated experimental types/constants cho consumer.
6. **Pin dependency versions.** Quản lý API/SDK, instrumentation và semconv version rõ ràng.
7. **Viết contract tests.** Kiểm tra tên, type, value, unit, instrument semantics và cardinality.
8. **Lập kế hoạch migration.** Nếu cần dual emission, xác định consumer, thời hạn và cách tránh đếm đôi.
9. **Cập nhật schema metadata.** Chỉ gắn schema URL đúng với dữ liệu được phát.
10. **Kiểm thử end-to-end.** Xác nhận Collector/backend nhận đúng schema và dashboard hoạt động.
11. **Công bố migration notes.** Nêu convention thay đổi, version tương thích và hành động người dùng cần làm.

## 15. Những nhầm lẫn thường gặp

- **Constant nằm trong artifact nghĩa là stable.** Cần kiểm tra stability của convention cụ thể.
- **Stable convention sẽ không bao giờ được thay thế.** Stable có chính sách tương thích; convention vẫn có thể được deprecate với lộ trình migration.
- **Chỉ cần sửa import là migration hoàn tất.** Cần kiểm tra type, value, metric semantics, dashboard và backend.
- **Adapter làm convention experimental trở thành stable.** Adapter chỉ giới hạn coupling; trạng thái convention không thay đổi.
- **Dual emission luôn an toàn.** Nó có thể tạo duplicate attributes/series và làm query đếm đôi.
- **Schema URL tự chuyển đổi dữ liệu.** Nó mô tả schema; chuyển đổi cần component hỗ trợ.
- **Dùng custom attribute luôn an toàn hơn semconv.** Custom key làm giảm interoperability nếu đã có convention chuẩn.
- **BOM luôn quản lý semconv version.** Cần kiểm tra dependency management; semconv artifact có thể cần pin riêng.
- **Java agent và manual instrumentation có thể cùng tạo span cho một boundary.** Cần chọn instrumentation owner để tránh duplicate.

## 16. Checklist tự đánh giá

- [ ] Tôi giải thích được vai trò của Semantic Conventions.
- [ ] Tôi phân biệt API/SDK với convention schema.
- [ ] Tôi kiểm tra stability theo từng convention, không chỉ theo artifact.
- [ ] Tôi ưu tiên generated constants từ stable semconv artifact.
- [ ] Tôi cô lập convention experimental/deprecated trong adapter nội bộ.
- [ ] Tôi không expose incubating constants trong public API của thư viện.
- [ ] Tôi pin semconv version và kiểm tra compatibility với API/SDK/instrumentation.
- [ ] Tôi kiểm tra schema URL và migration guide khi nâng version.
- [ ] Tôi kiểm soát dual emission và tránh metric/attribute duplicate.
- [ ] Tôi viết contract tests cho key, type, value, unit và semantics.
- [ ] Tôi kiểm tra cardinality, Resource và dữ liệu nhạy cảm.
- [ ] Tôi cập nhật dashboard, alert và release notes khi schema thay đổi.

## Kết luận

Semantic Conventions tạo hợp đồng chung để spans, metrics, logs và Resource có thể được hiểu nhất quán giữa nhiều service. Hằng số được sinh từ semconv giúp giảm lỗi đặt tên, nhưng không tự bảo đảm convention đã ổn định. Thư viện nên ưu tiên stable conventions, kiểm tra stability theo từng key/metric, và cô lập phần experimental trong adapter nội bộ thay vì để nó lan ra public API. Khi nâng phiên bản, cần kiểm tra schema, timestamps/attributes, metric type/unit, schema URL và các consumer ở Collector/backend. Contract tests cùng migration plan có thời hạn giúp thư viện giữ API nghiệp vụ ổn định trong khi vẫn cập nhật được Semantic Conventions theo tiến trình của OpenTelemetry.
