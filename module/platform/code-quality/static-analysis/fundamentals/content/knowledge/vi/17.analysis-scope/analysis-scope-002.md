# Phân biệt mã ứng dụng, mã test, mã sinh và thư viện ngoài

Một báo cáo phân tích tĩnh Java ghi **“0 lỗi nghiêm trọng”** chưa đủ để kết luận ứng dụng không có lỗi. Trước tiên phải hỏi: **“Những phần mã nào đã được phân tích?”** Trong một dự án thực tế, code không chỉ là các lớp lập trình viên viết dưới `src/main/java`. Còn có lớp kiểm thử ở `src/test/java`, mã được tạo bởi annotation processor hoặc bộ sinh client, thư viện đóng gói trong `.jar`, API của JDK, plugin, và đôi khi cả thành phần được nạp ở runtime.

Các nhóm này có vai trò khác nhau. Có nhóm là **đối tượng cần quét** để phát hiện vi phạm; có nhóm chỉ được dùng làm **ngữ cảnh** để phân giải kiểu, lời gọi và lan truyền dữ liệu; có nhóm xuất hiện trong gói phát hành nhưng không có trong source tree; cũng có nhóm chỉ phục vụ kiểm thử và không được triển khai. Nhầm những vai trò ấy dễ dẫn tới **false positive**, **false negative**, quality gate sai phạm vi hoặc tuyên bố quá rộng về độ an toàn.

Bài học nằm trong chương **Phạm vi phân tích** của module `CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS`. Trọng tâm là cách phân biệt **mã ứng dụng**, **mã test**, **mã sinh** và **thư viện ngoài**, rồi sử dụng sự phân biệt đó khi đọc cảnh báo, thiết kế luồng kiểm tra Java bằng source/bytecode và đưa static analysis vào IDE, build, CI.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Nhận diện bốn nhóm mã theo **nguồn gốc, mục đích, vòng đời và đường đi vào sản phẩm**.
2. Phân biệt một thành phần **được phân tích trực tiếp**, **được nạp làm dependency/context**, **được mô hình hóa bằng summary**, **bị loại khỏi lượt quét** hay **chưa thể phân giải**.
3. Hiểu khác biệt giữa **source root**, **source set**, **classpath**, **entry point**, **scope của rule** và **scope của quality gate**.
4. Giải thích vì sao bỏ qua test hoặc generated code đôi khi hợp lý, nhưng không tự động đồng nghĩa bỏ qua được mọi rủi ro từ chúng.
5. Đọc đường dữ liệu qua các ranh giới `application → generated → library` và nhận biết điểm đứt luồng gây bỏ sót cảnh báo.
6. Kiểm kê phạm vi của một lượt quét Java dùng Maven/Gradle mà không nhầm lệnh build với việc đã bật tất cả các luật.
7. Lập báo cáo `coverage/scope` trung thực, thiết kế profile phân tích phù hợp cho IDE, build, CI và giải thích kết quả `PASS` theo đúng giới hạn.

## 2. Bốn nhóm mã: nhận diện và ý nghĩa

### 2.1. Mã ứng dụng (*application code*)

Đây là phần code triển khai hành vi nghiệp vụ hoặc hạ tầng do nhóm phát triển trực tiếp bảo trì: controller, service, repository, domain model, adapter, cấu hình Java và các phần tương tự.

Trong dự án Java quy ước:

```text
src/main/java/com/example/app/
    OrderController.java
    OrderService.java
    OrderRepository.java
```

Mã ứng dụng thường là **đối tượng chính của các rule** như nullability, resource leak, dataflow, concurrency và taint analysis. Nhưng không phải cứ nằm trong `src/main/java` thì chắc chắn được đóng gói: bộ build vẫn có thể include/exclude tùy cấu hình. Ngược lại, mã ứng dụng còn có thể nằm ở source root khác.

### 2.2. Mã test (*test code*)

Mã test dùng để kiểm chứng hoặc hỗ trợ kiểm chứng hành vi:

```text
src/test/java/com/example/app/
    OrderServiceTest.java
    FakeOrderRepository.java
    OrderControllerIntegrationTest.java
```

Nó có thể chứa JUnit tests, mocks, fakes, test fixtures hoặc các công cụ tạo dữ liệu. Trong cấu hình Java/Maven/Gradle thông thường, source của test được biên dịch riêng và **không phải toàn bộ nội dung triển khai sản phẩm**. Tuy nhiên, test có thể chạy trong CI, tương tác với hệ thống thật và truy cập secret/test database; do đó không nên nói test code “vô hại” hoặc “không cần kiểm tra”.

### 2.3. Mã sinh (*generated code*)

Mã sinh là source hoặc bytecode do công cụ tạo từ schema, annotation, template, IDL, giao thức hay đặc tả khác. Ví dụ:

- Một annotation processor sinh lớp mapper/adapter triển khai interface.
- Bộ sinh client tạo mã gọi API từ OpenAPI/IDL.
- Bộ sinh nguồn tạo parser từ grammar hoặc tạo lớp từ schema.
- Công cụ build tạo source bổ sung, hoặc compiler tạo class phụ trợ/lambda artifacts ở bytecode.

Ví dụ vị trí thường gặp, **không phải quy định cứng**:

```text
build/generated/sources/annotationProcessor/java/main/...
target/generated-sources/annotations/...
src/generated/java/...    # nếu dự án cấu hình riêng
```

Điểm nhận diện quan trọng là **cách tạo và ai sở hữu logic gốc**, không chỉ tên folder. Nếu một developer viết tay vào `generated`, đó không tự biến thành mã được sinh. Nếu một lớp được generator tạo rồi commit vào `src/main/java`, nó vẫn có nguồn gốc generated.

### 2.4. Thư viện ngoài (*external/third-party library code*)

Thư viện ngoài là mã được mang vào từ dependency hoặc hệ thống khác, thường dưới dạng `.jar`, module, bytecode hay dịch vụ runtime. Ví dụ:

```text
Maven/Gradle dependency:
    group:artifact:version

Classpath:
    a-library.jar
    framework.jar

Java platform:
    java.base, java.sql, ...
```

Các API của JDK thường được xem là **mã nền tảng đáng mô hình hóa**, không đồng nghĩa với thư viện bên thứ ba về quản trị phiên bản hoặc supply chain. Cả hai có thể xuất hiện trong call graph và cần summary phù hợp.

**Lưu ý:** Một thư viện được dùng trong code không có nghĩa toàn bộ các class của nó được quét như source ứng dụng. Nhiều analyzer chỉ dùng thư viện để phân giải lời gọi, kiểu, annotation hoặc summary; mức độ phân tích thân thư viện phụ thuộc công cụ/cấu hình.

### 2.5. Bảng so sánh

| Nhóm | Nguồn gốc thường gặp | Vai trò runtime | Quyền sửa và trách nhiệm | Phân tích thường cần quan tâm |
| --- | --- | --- | --- | --- |
| **Ứng dụng** | Developer bảo trì; source của sản phẩm | Xử lý request, nghiệp vụ, giao tiếp hệ thống | Nhóm dự án chịu trách nhiệm chính | Quét trực tiếp và sửa lỗi tại nguồn |
| **Test** | Test, fixture, mock, helper | Thường chạy trong test/CI; không tự động deploy | Nhóm dự án sửa được | Chất lượng test, an toàn dữ liệu, test-specific rules |
| **Mã sinh** | Annotation processor, code generator, compiler | Có thể **thực sự chạy trong production** nếu được đóng gói | Thường sửa template/schema/generator hơn là sửa output | Lỗi trong mã được tạo; ranh giới dataflow; provenance |
| **Thư viện ngoài** | JAR/dependency, JDK, framework | Có thể là phần cốt lõi của runtime | Chọn/nâng phiên bản, cấu hình, báo upstream, dùng wrapper | Call graph/summary, API contract, dependency risk |

**Không nên phân loại chỉ theo vị trí file.** Một module test utility có thể được dependency runtime tham chiếu ngoài ý định. Một package có tên `com.example` có thể chứa source generated. Một JAR nội bộ vẫn có thể là **dependency ngoài module đang quét**, dù cùng công ty phát triển.

## 3. Hai câu hỏi khác nhau: “mã được quét?” và “mã được dùng làm ngữ cảnh?”

Một khái niệm quan trọng hơn tên folder là **vai trò của một đoạn mã trong lượt phân tích**.

| Trạng thái của một thành phần | Nghĩa thực tế | Kết luận có thể rút ra |
| --- | --- | --- |
| **Analysis target** | Analyzer trực tiếp kiểm tra các điểm mã của nó để tạo finding | Có thể có cảnh báo gắn vào chính thành phần ấy |
| **Resolved dependency/context** | Analyzer đọc kiểu, chữ ký, annotation, bytecode hoặc thông tin để hiểu lời gọi từ target | Có ngữ cảnh, nhưng không chắc rule được chạy trên toàn bộ thân dependency |
| **Modeled by summary** | Hành vi được biểu diễn bằng tiền/hậu điều kiện, effect, taint propagator, sink/source | Có thể phân tích qua lời gọi mà không quét toàn bộ thân thư viện |
| **Excluded by policy** | Cố ý loại khỏi analysis targets theo cấu hình | `0 findings` không có nghĩa thành phần ấy an toàn |
| **Unavailable/unresolved** | Thiếu mã, classpath, metadata hoặc khả năng mô hình | Kết quả có thể kém chính xác, phải xét fallback/unknown |
| **Out of runtime package** | Không được đưa vào artifact/sản phẩm cuối theo cấu hình đang xét | Không trực tiếp chạy như code sản phẩm trong phạm vi triển khai đó; vẫn có thể chạy trong test/build |

Một thành phần có thể đồng thời là **target** và **context** cho thành phần khác. Một framework JAR có thể được dùng để xây call graph nhưng không được áp rule style; một source generated có thể có mặt trong production artifact nhưng bị exclude khỏi phần báo cáo lỗi nhằm giảm nhiễu.

### 3.1. Vì sao “classpath có mặt” không bằng “đã quét”?

Classpath cho compiler và analyzer biết cách tìm class và API. Nhưng một scanner có thể:

```text
Targets:
    com.example.app.**

Analysis context:
    framework.jar
    payment-client.jar
    java.sql.*

Rules applied for findings:
    only to Targets
```

Khi đó có thể phân giải kiểu `Client` và lời gọi `client.send(...)` nhờ `payment-client.jar`, song **không phát cảnh báo style hay bug cho mọi phương thức của JAR ấy**. Nếu công cụ có phân tích liên phương thức, nó vẫn có thể đi qua một số lời gọi trong JAR tùy chính sách.

### 3.2. Vì sao “file được build” không bằng “file được phân tích”?

Compiler có nhiệm vụ tạo bytecode từ source hợp lệ theo kiểm tra của ngôn ngữ. Một phép biên dịch thành công không chứng minh không có NPE, SQL injection hay resource leak.

Tương tự, `mvn test` hoặc `gradlew test` có thể biên dịch và chạy test nhưng **không tự bật mọi analyzer**, còn `mvn verify`/`gradlew check` chỉ chạy các plugin/task đã gắn vào lifecycle hoặc task graph.

### 3.3. Các chiều phạm vi độc lập

```text
Phạm vi = {
    code roots / artifacts,
    languages & bytecode versions,
    rule sets / rule applicability,
    entry points & reachable call graph,
    classpath & library models,
    exception / heap / concurrency model,
    exclusions / suppressions / analysis budget,
    build revision & deployment assumptions
}
```

“Quét 100% source files” không có nghĩa “kiểm tra 100% đường đi” hoặc “bao phủ toàn bộ thuộc tính an toàn”. Phạm vi code, phạm vi rule và phạm vi ngữ nghĩa là những trục khác nhau.

## 4. Ví dụ cấu trúc dự án Java

Một dự án có thể có hình dạng như sau:

```text
project/
├── src/
│   ├── main/
│   │   ├── java/
│   │   │   └── com/example/app/
│   │   │       ├── CustomerController.java       [application]
│   │   │       ├── CustomerService.java          [application]
│   │   │       └── CustomerMapper.java           [interface]
│   │   └── resources/
│   └── test/
│       └── java/
│           └── com/example/app/
│               ├── CustomerServiceTest.java      [test]
│               └── FakeCustomerClient.java      [test support]
├── build/
│   └── generated/
│       └── sources/
│           └── annotationProcessor/
│               └── java/main/.../
│                   └── CustomerMapperImpl.java   [generated]
└── dependencies:
    ├── mapping-framework.jar                     [third party]
    ├── jdbc-driver.jar                           [third party]
    └── Java platform modules                     [JDK]
```

Đây là **sơ đồ minh họa**, sử dụng thư mục kiểu Gradle. Một dự án Maven có thể dùng `target/generated-sources/annotations`; dự án nhiều module hoặc nguồn được generator tạo trước khi build có thể có sơ đồ khác hoàn toàn.

### 4.1. Sơ đồ đường thực thi và nơi phân tích có thể đi qua

```mermaid
flowchart LR
    U["HTTP request"] --> A["Application:<br/>CustomerController"]
    A --> B["Application:<br/>CustomerService"]
    B --> G["Generated:<br/>CustomerMapperImpl"]
    G --> L["Library:<br/>client/driver/API"]
    T["Test code:<br/>CustomerServiceTest"] -. "gọi để kiểm thử" .-> B
    M["Library model / summary"] -. "giải thích effect, return" .-> L
```

Sơ đồ cho thấy **test code** thường là nhánh gọi phục vụ kiểm thử, còn **generated code** và **library** có thể nằm **trực tiếp trên đường xử lý production**. Nếu chỉ kiểm tra lớp `CustomerService` nhưng không hiểu hành vi của mapper và library, ta có thể mất dấu dữ liệu hoặc trạng thái tại các biên lời gọi.

## 5. Mã ứng dụng: phạm vi thường là trọng tâm, nhưng cần xác định đúng

### 5.1. Ví dụ bug ở code ứng dụng

```java
final class CustomerService {
    int displayNameLength(Customer customer) {
        return customer.getDisplayName().length();
    }
}
```

Giả sử `Customer` có thể được tạo với `displayName == null`. Một luật nullability cần:

1. Phân giải `Customer.getDisplayName()` trả kiểu `String`.
2. Biết hợp đồng/hành vi của getter: có thể trả `null` hay không.
3. Phân tích lời gọi `length()` và điều kiện trước đó.
4. Nếu có đường thật trả null rồi dereference, phát cảnh báo tại code ứng dụng.

Nếu getter được tạo bởi generator hoặc thư viện, **điểm báo** có thể nằm trong `CustomerService`, nhưng **bằng chứng** phụ thuộc mã ngoài phần application target.

### 5.2. Scope theo package không bảo đảm đúng ranh giới

```text
include com.example.app.*
exclude com.example.generated.*
```

Đây chỉ là **quy ước minh họa**, không phải cú pháp cấu hình công cụ nào. Package có thể che giấu vị trí source thực: generated class đôi khi cũng nằm trong `com.example.app` để triển khai interface nội bộ; còn mã ứng dụng tự viết có thể nằm trong package `com.vendor.adapters`.

Để kiểm toán phạm vi, ưu tiên **dữ liệu thực từ build/source set/artifact và cấu hình analyzer**, không chỉ suy từ tên package.

### 5.3. Mã chạy ở production nhưng không thuộc source repo

Một hệ thống Java có thể nạp implementation từ:

- Dependency JAR bên ngoài;
- Plugin qua `ServiceLoader` hoặc cấu hình framework;
- Reflection hoặc dynamic proxies;
- Code generator chạy lúc build hay runtime;
- JNI/native code hoặc thành phần bên ngoài JVM.

Nếu analyzer không phân giải được những đích gọi này, kết quả cho code ứng dụng có thể thiếu hành vi quan trọng. **Bằng chứng “không có lỗi trong source ứng dụng” chưa đủ cho code mà sản phẩm thực tế chạy.**

## 6. Mã test: không đóng gói production nhưng vẫn đáng kiểm tra

### 6.1. Ví dụ lỗi chỉ nằm trong test

```java
import org.junit.jupiter.api.Test;

final class CustomerServiceTest {
    @Test
    void nullFixtureShouldBeFixed() {
        String fixture = null;
        int size = fixture.length(); // NPE của test code.
    }
}
```

Nếu một lượt quét chỉ cấu hình `src/main/java`, nó có thể **không báo** lỗi này. Điều đó không có nghĩa test sạch lỗi; chỉ có nghĩa test **ngoài scope**. Việc chạy test cũng có thể làm test thất bại, nhưng **test failure** và **static analysis finding** là hai kết quả khác nhau.

### 6.2. Có những luật nên áp riêng cho test

Mã test có nhu cầu khác production:

| Mục tiêu | Đối với mã ứng dụng | Đối với test |
| --- | --- | --- |
| Null/resource/concurrency lỗi thật | Rất quan trọng | Vẫn quan trọng, nhất là resource gây flakiness |
| Hard-coded data | Có thể là risk nếu secret thật | Fixture giả được chấp nhận; secret thật vẫn nguy hiểm |
| Long method / nhiều assertion | Cân nhắc bảo trì | Có thể dùng tiêu chí khác cho readability |
| Reflection/mocking | Có thể bất thường trong business logic | Thường là kỹ thuật thử nghiệm |
| Không có assertion | Ít liên quan ở production | Có thể là test smell cần kiểm tra |
| I/O hoặc network từ test | Phụ thuộc mục tiêu chức năng | Cần kiểm soát cô lập, side effects và tốc độ CI |

Nếu dùng **cùng chính sách tuyệt đối** cho production và tests, có thể sinh nhiều false positive theo quy ước test. Nhưng loại bỏ **mọi** security/resource rule ở test cũng có thể che lỗi thật: test có thể đọc secret môi trường hoặc kết nối database thật.

### 6.3. Test dependency và runtime dependency

Trong cách tổ chức phổ biến của Java build:

```text
Production sources + production dependencies
    -> production classes/artifact

Test sources + production classes + test dependencies
    -> test classes/run tests
```

Dependency chỉ dùng cho test thường không nằm trong gói production do cấu hình chuẩn, nhưng không nên suy từ tên `testImplementation`/`test` mà bỏ kiểm tra artifact thực tế. Một custom task, shading, packaging hoặc cấu hình module sai có thể làm nội dung gói khác kỳ vọng.

### 6.4. Có nên bật taint analysis cho tests?

Có thể bật, nhưng cần xác định **source/sink nào hữu ích**. Ví dụ test integration gửi HTTP payload tùy biến vào test server; source đó có thể được chủ động tạo để thử các tình huống xấu. Một luật “test gửi chuỗi nguy hiểm tới server” không tự chứng minh test code có lỗ hổng.

Ngược lại, nếu test đọc credential thật và ghi lên log CI, đó vẫn là rủi ro cần phát hiện. **Mục đích dùng dữ liệu** quyết định ý nghĩa của finding.

## 7. Mã sinh: không viết tay nhưng có thể chạy thật

### 7.1. Ví dụ interface và implementation do generator tạo

Giả sử source ứng dụng khai báo:

```java
interface CustomerMapper {
    CustomerView toView(CustomerRecord record);
}
```

Một annotation processor hoặc công cụ mapping (giả định) có thể sinh implementation:

```java
// Minh họa kết quả generator tạo ra.
final class CustomerMapperImpl implements CustomerMapper {
    @Override
    public CustomerView toView(CustomerRecord record) {
        if (record == null) {
            return null;
        }
        CustomerView view = new CustomerView();
        view.setDisplayName(record.getDisplayName());
        return view;
    }
}
```

Nếu `record.getDisplayName()` có thể null, phép copy trong generated mapper có thể truyền null sang `view`. Caller:

```java
CustomerView view = mapper.toView(record);
return view.getDisplayName().length();
```

có nguy cơ dereference null dù **điểm gán gây ra liên hệ** nằm trong generated code. Nếu analyzer không xem thân mapper, nó phải dùng **summary/mô hình** đủ chính xác; nếu không, có thể báo dư hoặc bỏ sót.

### 7.2. Exclude generated code: được gì, mất gì?

Một nhóm có thể chủ động **không báo lỗi style/maintainability** trên output của generator vì:

- File sẽ bị ghi đè khi build lại.
- Người viết source không trực tiếp sửa file đó.
- Lỗi lặp lại hàng nghìn lần có thể làm báo cáo nhiễu.
- Nhiều lỗi nên được sửa ở **template/schema/generator**.

Tuy vậy, cần phân biệt **không hiển thị finding trong generated code** với **không dùng generated code khi phân tích luồng**.

| Chính sách | Ý nghĩa | Rủi ro nếu hiểu sai |
| --- | --- | --- |
| Exclude generated khỏi rule style | Giảm nhiễu trên code không sửa tay | Thường chấp nhận được nếu các rule quan trọng vẫn được xem xét |
| Không phát finding tại source generated nhưng vẫn dùng nó làm context | Có thể theo dõi đường dữ liệu xuyên biên | Cần kiểm tra thực tế công cụ hỗ trợ |
| Không phân tích/mô hình generated body | Lời gọi qua mapper thành opaque/unknown | Mất luồng null/taint/heap hoặc tạo cảnh báo giả |
| Không include generated trong build | Có thể làm build fail hoặc dùng bản cũ | Lượt quét không phản ánh artifact sẽ deploy |

### 7.3. Sửa lỗi ở nguồn sinh

Nếu phát hiện lỗi trong generated output:

1. Xác định **generator** và version, đầu vào schema/annotation/template.
2. Xem đây là **lỗi trong logic sinh** hay do hợp đồng của source ứng dụng không đúng.
3. Sửa **nguồn sự thật**: template, cấu hình mapper, schema, annotation hoặc generator.
4. Chạy sinh mã và build lại; không chỉ chỉnh `*Impl.java` có thể bị ghi đè.
5. Thêm test khẳng định bản generated mới không tái tạo lỗi.

Ngoại lệ là dự án cố ý version-control generated output và cho phép patch thủ công; khi đó phải có quy trình bảo đảm regeneration không làm mất fix.

### 7.4. Generated code và compilation order

Một analyzer đọc **source** có thể chạy trước khi mã sinh tồn tại; một analyzer đọc **bytecode** có thể thấy implementation sau bước compile/annotation processing. Không có bảo đảm chung rằng “analyzer chạy sau compile sẽ phát finding trên mọi generated class”: vẫn còn target filters, classpath, mapping dòng nguồn, rule support và exclusions.

Vì vậy, nên kiểm tra **thời điểm generation** và **artifact thực sự được scanner đọc**.

## 8. Thư viện ngoài: ngữ cảnh gọi khác với quét nội dung thư viện

### 8.1. Chỉ biết chữ ký chưa đủ

```java
// API giả định trong một JAR bên ngoài.
interface ExternalFormatter {
    String format(String input);
}

static int use(ExternalFormatter formatter, String raw) {
    String result = formatter.format(raw);
    return result.length();
}
```

Chỉ từ chữ ký `String format(String)`, ta **không biết**:

- `result` có luôn khác null không;
- Hàm có thể ném ngoại lệ gì;
- `format` có phụ thuộc/giữ taint từ `raw` không;
- Có đọc/ghi trạng thái receiver, cache hoặc heap khác không;
- Runtime có nhiều triển khai interface hay không.

Nếu code/JAR/model không sẵn có, analyzer không nên tự kết luận “formatter luôn trả chuỗi không null và không có effect”. Nó có thể giữ kết quả chưa biết theo mô hình bảo thủ, hoặc báo không đủ bằng chứng.

### 8.2. Ba cách xử lý dependency

| Cách | Công cụ nhìn thấy gì? | Đánh đổi |
| --- | --- | --- |
| **Phân tích bytecode của thư viện** | Thân phương thức JVM, lời gọi, thao tác heap | Có thể chính xác hơn nhưng tốn chi phí; native/reflection vẫn khó |
| **Dùng API contract/summary** | Tiền điều kiện, return, effect, taint source/sink/propagation | Hiệu quả nếu summary đúng, dễ sai nếu thư viện đổi version |
| **Unknown-call modeling** | Kiểu, chữ ký và effect/return chưa biết theo chính sách | Bảo thủ nhưng nhiều false positive; mô hình quá lạc quan gây false negative |

Không nên giả định chỉ có source Java mới phân tích được: bytecode `.class` trong JAR có thể được nhiều analyzer khai thác. Ngược lại, có JAR không đầy đủ, được tối ưu, obfuscate hoặc chứa native wrappers làm suy luận khó.

### 8.3. Phụ thuộc trực tiếp và chuyển tiếp

Một ứng dụng có thể khai báo `library-A`; `library-A` lại phụ thuộc `library-B`. Ngay cả khi developer không import `library-B`, runtime vẫn có thể thực thi code của nó. Đó là **transitive dependency**.

Vì vậy, khi hỏi “đã quét đủ thư viện ngoài chưa?”, cần biết:

- Dependency graph/version thực được chọn;
- Classpath compile, test và runtime;
- Class loader, plugin, optional dependency và shading;
- Thư viện được đóng gói/được nạp khi chạy;
- Các bản có xung đột version hoặc được thay thế khi deploy.

**Classpath đúng để phân tích một lượt không tự chứng minh runtime classpath cuối cùng giống hệt.** Phải đối chiếu build artifact/deployment.

### 8.4. SAST và kiểm tra dependency vulnerability là hai việc khác nhau

**SAST** thường nhắm vào thuộc tính của code/luồng dữ liệu; **Software Composition Analysis (SCA)** thường kiểm kê thành phần và đối chiếu với thông tin lỗ hổng/giấy phép/chính sách dependency.

Ví dụ:

```text
SAST result:
    Không có SQL text injection finding trong các đường đã phân tích.

SCA result:
    Một dependency có cảnh báo lỗ hổng được biết đến trong phiên bản sử dụng.
```

Hai kết quả **không mâu thuẫn**. Cũng không thể dùng `0 SCA alerts` để chứng minh code ứng dụng không có lỗi logic. Việc đánh giá một lỗ hổng dependency có thực sự khai thác được hay không còn cần phiên bản, đường sử dụng, môi trường, điều kiện khai thác và bằng chứng khác.

## 9. Ví dụ xuyên ranh giới: ứng dụng → mã sinh → thư viện

Giả sử một ứng dụng xử lý tên hiển thị từ request rồi chuyển qua mapper do generator tạo và renderer từ JAR ngoài:

```java
// (1) Application code
static void showProfile(
        String requestName, CustomerMapper mapper, ExternalRenderer renderer) {
    CustomerRecord record = new CustomerRecord(requestName);
    CustomerView view = mapper.toView(record);
    renderer.render(view.getDisplayName());
}
```

Giả định mô hình:

- `requestName` được HTTP controller đưa vào và có nhãn `UNTRUSTED`.
- `CustomerMapper.toView` có implementation generated **copy trường `displayName`**.
- `ExternalRenderer.render` nằm trong thư viện và, **nếu** dùng tên này làm raw HTML text mà không encode theo ngữ cảnh, có thể là sink XSS.

Không được kết luận mọi renderer đều nguy hiểm chỉ từ tên API; **ngữ nghĩa thật** quyết định nó có phải sink.

### 9.1. Truy vết luồng thông tin

```mermaid
flowchart TD
    S["HTTP input<br/>UNTRUSTED"] --> A["Application:<br/>CustomerRecord.displayName"]
    A --> G["Generated Mapper:<br/>copy displayName"]
    G --> B["Application:<br/>CustomerView.displayName"]
    B --> L["ExternalRenderer.render"]
    L --> C["HTML output<br/>sink nếu render raw"]
```

Để báo một đường có căn cứ, analyzer cần:

1. Nhận diện **source** trong application/controller.
2. Theo dõi field và phép tạo đối tượng qua heap/alias.
3. Phân giải `mapper.toView` tới implementation được sinh, hoặc dùng summary `return.displayName ← argument.displayName`.
4. Biết ngữ nghĩa `renderer.render` của bản thư viện đang dùng.
5. Xác nhận sink diễn giải chuỗi theo ngữ cảnh có thể gây XSS; các bước encode/sanitize có hay không.

Nếu **generated code bị loại khỏi mọi phần phân tích** và không có summary, nguồn taint có thể mất tại bước `G`. Nếu **thư viện renderer thiếu model**, công cụ có thể bỏ qua sink và không tạo cảnh báo, dù luồng runtime tồn tại.

### 9.2. Ranh giới reporting không nhất thiết là ranh giới dataflow

Một chính sách hợp lý có thể là:

```text
Findings report locations:
    application source only

Dataflow analysis context:
    application + generated implementation
    + selected library bytecode/summaries

Security policy:
    alert on relevant source-to-sink paths
```

Đây là **mục tiêu cấu hình**, không phải file cấu hình có thể áp nguyên cho bất kỳ tool nào. Mỗi analyzer có khả năng và thuật ngữ khác nhau. Điều quan trọng là đừng đồng nhất “không muốn xem style warning trong generated file” với “muốn biến generated code thành hộp đen hoàn toàn”.

## 10. Maven/Gradle: phân biệt source set và task thực thi

### 10.1. Quy ước nguồn cơ bản

| Thành phần | Maven thường gặp | Gradle Java plugin thường gặp |
| --- | --- | --- |
| Production Java source | `src/main/java` | `src/main/java` |
| Test Java source | `src/test/java` | `src/test/java` |
| Production resources | `src/main/resources` | `src/main/resources` |
| Test resources | `src/test/resources` | `src/test/resources` |
| Generated Java từ annotation processing | `target/generated-sources/annotations` | `build/generated/sources/annotationProcessor/java/main` |
| Production classes | `target/classes` | `build/classes/java/main` |
| Test classes | `target/test-classes` | `build/classes/java/test` |

Các đường dẫn trên là **quy ước phổ biến**, không phải bảo đảm với mọi dự án. Multi-module builds, custom source sets, Kotlin/Groovy, protobuf, OpenAPI, Gradle plugins và Maven plugins có thể thay đổi chúng.

### 10.2. Build có thể dùng nhiều classpath khác nhau

Các khái niệm thường có:

```text
compileClasspath:
    dependencies cần để compile production source

runtimeClasspath:
    dependencies được dùng khi chạy production

testCompileClasspath:
    production classes + dependencies cần compile test

testRuntimeClasspath:
    dependencies để chạy test
```

Tên chính xác và cơ chế phân giải phụ thuộc build system; ví dụ `compileClasspath` và `testRuntimeClasspath` là các cấu hình quen thuộc trong Gradle Java plugin. Một analyzer chạy ở **test classpath** có thể thấy những thư viện không thuộc production runtime.

### 10.3. Minh họa cấu hình source set (Gradle Groovy DSL)

```groovy
plugins {
    id 'java'
}

sourceSets {
    main {
        java {
            srcDirs = ['src/main/java', 'src/extra/java']
        }
    }
    test {
        java {
            srcDirs = ['src/test/java']
        }
    }
}
```

Đoạn cấu hình này **chỉ minh họa khai báo nguồn Java**. Nếu cần tích hợp generated sources, cần kiểm tra plugin sinh mã thực tế và task dependency của nó; không tự thêm một thư mục generated đang chưa được tạo mà bỏ qua thứ tự chạy.

Việc đặt `src/extra/java` vào `main` nghĩa là không thể dựa riêng vào thư mục `src/main/java` để kết luận tất cả application source đã được phân tích.

### 10.4. Maven và lifecycle

```text
mvn test
mvn verify
```

Lệnh Maven kích hoạt các phase của lifecycle và những plugin được bind tương ứng; **không tự chạy mọi SAST/SCA tool**. `mvn test` chạy đến phase `test` theo lifecycle chính (nếu không bị skip hay override), nhưng việc scanner quét cả tests hay dependencies là **thiết lập riêng của scanner**.

`gradlew check` cũng chỉ thực thi task graph hiện được cấu hình. Muốn biết analyzer có chạy hay không, cần kiểm tra build configuration và log/task output, không suy từ chữ `check`.

### 10.5. Phân biệt compile-time annotation processor và runtime library

Annotation processor có thể chạy **trong build** để sinh source; các lớp processor không nhất thiết có mặt **trong runtime artifact**. Ngược lại, lớp mapper được sinh có thể được compile vào production artifact và chạy thật.

Như vậy:

```text
Generator/annotation processor [build-time tool]
    -> Generated Java source [production target nếu compiled]
    -> Generated .class [production runtime nếu packaged]
```

Không thể gộp cả ba vào một nhãn “mã generated” rồi bỏ qua trách nhiệm phân tích tương ứng.

## 11. Scope của rule: cùng mã nhưng chính sách có thể khác

Một analyzer có thể áp những luật khác nhau cho từng nhóm:

| Loại rule | Application | Test | Generated | External library |
| --- | --- | --- | --- | --- |
| NPE/dataflow correctness | Ưu tiên | Nên cân nhắc | Có giá trị nếu ảnh hưởng runtime | Thường qua summary/selected bytecode |
| Resource leak | Ưu tiên | Có giá trị cho test reliability | Cần chú ý nếu mở tài nguyên production | API contracts và đường gọi |
| Security taint | Ưu tiên | Có chọn lọc theo threat model | Cần giữ luồng qua generated | Cần source/sink/propagator model |
| Style/naming | Phù hợp | Có thể profile riêng | Thường ít ích nếu output tự sinh | Không phải phạm vi quản trị của dự án |
| Test smells/assertions | Không phù hợp chung | Hữu ích | Thường không áp | Không áp |
| Dependency vulnerabilities/licenses | Bổ trợ bằng SCA | Cân nhắc cả test dependencies | Phụ thuộc generator/runtime | Mục tiêu của SCA/dependency review |

Đây là **khuyến nghị thiết kế chính sách**, không phải công bố về việc một công cụ cụ thể mặc định quét những nhóm nào.

### 11.1. Không phải cứ ignore là an toàn

Giả sử report:

```text
Application targets:        120 classes
Generated targets:          excluded
Test targets:               excluded
External library findings:  disabled
Result:                     PASS
```

Kết luận phù hợp là **lượt quét đã đáp ứng chính sách trên 120 lớp ứng dụng**. Nó không chứng minh generated code hay test không có lỗi, thư viện không có lỗ hổng, hoặc mọi đường interprocedural được giữ qua các biên.

### 11.2. Khác biệt giữa exclusion và suppression

| Cơ chế | Ý nghĩa |
| --- | --- |
| **Exclude target** | Không áp rule hoặc không quét trực tiếp một nhóm mã |
| **Suppress finding** | Có finding/rule nhưng quyết định ẩn hoặc chấp nhận ở phạm vi cụ thể |
| **Disable rule** | Không chạy/không báo một loại kiểm tra trong profile |
| **Skip analysis due to error/timeout** | Công cụ chưa hoàn tất, không phải quyết định rủi ro đã chấp nhận |
| **Library model** | Cho analyzer biết hành vi dù không phát finding bên trong thư viện |

Nếu chuyển toàn bộ generated source thành `excluded`, cần biết analyzer còn giữ nó làm context không. Nếu áp suppression theo package cho tất cả security findings, có thể che mất lỗi ở generated code chạy production.

## 12. False positive và false negative do xác định sai phạm vi

### 12.1. False positive vì thiếu library summary

```java
static int safeLength(String value) {
    return java.util.Objects.requireNonNullElse(value, "").length();
}
```

Theo hợp đồng của `Objects.requireNonNullElse`, với đối số fallback khác null, kết quả khác null. Một analyzer không biết ngữ nghĩa API có thể cho rằng return từ lời gọi “unknown” có thể null và báo dư tại `length()`. Đó có thể là **false positive vì thiếu mô hình thư viện**, không phải bằng chứng có đường NPE thật từ receiver null.

Lưu ý: code yêu cầu Java có API `requireNonNullElse` (Java 9+). Có thể sửa bằng summary đúng thay vì vô hiệu toàn bộ nullability rule.

### 12.2. False negative vì giả định thư viện không có effect

```java
static int afterExternalCall(Box box, ExternalUpdater updater) {
    java.util.Objects.requireNonNull(box);
    updater.update(box); // Có thể sửa box.label.
    return box.label.length();
}
```

Giả sử `Box.label` ban đầu không null. Nếu implementation của `updater.update` có thể gán `box.label = null`, lời gọi `length()` có thể NPE. Một analyzer coi external call như **no-op** vì không có thân JAR có thể bỏ sót đường lỗi.

Cần giữ hiệu ứng có thể xảy ra trên heap, phân tích bytecode, hoặc dùng hợp đồng/summary đáng tin. **Không biết body không có nghĩa không có side effect.**

### 12.3. False positive vì quét test với rule không phù hợp

```java
@Test
void shouldRejectInvalidValue() {
    IllegalArgumentException ex =
            org.junit.jupiter.api.Assertions.assertThrows(
                    IllegalArgumentException.class,
                    () -> parsePositive("-1"));
    org.junit.jupiter.api.Assertions.assertNotNull(ex);
}
```

Một rule quá thô chỉ phát hiện rằng code test **gọi API với chuỗi âm** có thể gắn nhãn “truyền dữ liệu không hợp lệ” dù đây là **test cố ý** xác minh behavior khi nhận input xấu. Đừng xóa test; cần hiểu rule và phạm vi áp dụng.

### 12.4. False negative vì chỉ quét application source

Nếu generated mapper trong production vô tình bỏ qua kiểm tra field, nhưng scanner chỉ áp security rule cho code viết tay và **không đi qua mapper**, đường lỗi có thể bị cắt giữa caller và callee. Một báo cáo xanh không đồng nghĩa đường thực thi đã được bảo vệ.

Đây là khác biệt giữa **“không báo finding ở generated source”** và **“không mô hình hóa generated source”**.

### 12.5. Không phải mọi lỗi do scope đều được giải quyết bằng “quét thêm”

Quét toàn bộ dependency source có thể làm chi phí tăng mạnh và báo hàng nghìn issue không do nhóm ứng dụng sở hữu. Một chiến lược tốt hơn có thể là:

- Giữ application + generated runtime làm **analysis targets** cho rule bảo mật/correctness chọn lọc.
- Dùng **library summaries** cho các JAR có API ổn định.
- Áp **SCA** cho dependency inventory và các advisory liên quan.
- Tách test-only policy khỏi runtime policy.
- Dành quét sâu cho những luồng source/sink quan trọng.

Mục tiêu là **đủ phạm vi cho thuộc tính cần chứng minh**, không phải “đọc càng nhiều file càng chứng minh được nhiều điều”.

## 13. Một sơ đồ tổng hợp: nguồn, mục tiêu và ngữ cảnh phân tích

```mermaid
flowchart TD
    A["Build inputs"] --> B["Production application source"]
    A --> C["Test source"]
    A --> D["Generator / annotations / schema"]
    D --> E["Generated source / bytecode"]
    A --> F["External JARs + JDK"]
    B --> G["Production artifact"]
    E --> G
    F --> H["Runtime classpath / platform"]
    G --> I["Running Java application"]
    H --> I
    B --> J["Analyzer targets"]
    C -. "test profile" .-> J
    E -. "target hoặc context tùy rule" .-> J
    F -. "bytecode / summary / models" .-> J
    J --> K["Findings + coverage + assumptions"]
```

Đường từ source tới artifact, từ test tới bài chạy kiểm thử và từ dependency tới runtime **phụ thuộc cấu hình thực tế**. Sơ đồ không khẳng định mọi JAR trên compile classpath đều được đóng gói hoặc mọi class generated đều có trong runtime.

## 14. Cách kiểm toán phạm vi của một lượt static analysis

Một quy trình kiểm tra có thể thực hiện mà **không cần** can thiệp trực tiếp vào implementation của analyzer:

1. **Chốt bản mã**: commit/revision, branch, module, artifact sẽ release.
2. **Xác định nguồn**: source roots, source sets, generated roots, test fixtures và output compiler.
3. **Xác định dependencies**: compile/test/runtime classpath, direct/transitive dependencies, JDK target và library models.
4. **Xác định scanner inputs**: thực tế công cụ nhận source files, class dirs, JARs hay cả hai?
5. **Xác định rule profiles**: luật nào áp cho production/test/generated? Rule nào bị tắt, threshold nào?
6. **Xác định loại exclusion**: code bị bỏ khỏi findings, analysis hay cả hai? Có suppression không?
7. **Kiểm tra call graph/entry points**: framework callbacks, reflection, plugin, test entry points và unknown calls được xử lý thế nào?
8. **Kiểm tra kết quả thực thi**: job/task có chạy thành công? Có partial scan, timeout, parse error hoặc class resolution warning?
9. **Đối chiếu build artifact**: class/mapper generated và dependency runtime quan trọng có khớp với những gì phân tích đã giả định?
10. **Ghi kết luận**: chỉ kết luận đúng rule set, phạm vi và giả định đã kiểm tra.

### 14.1. Mẫu scope manifest dễ kiểm toán

Ví dụ **YAML mô tả**, không phải cú pháp của một sản phẩm:

```yaml
analysis:
  revision: "<commit-hash>"
  javaTarget: "17"
  analyzer: "<tool-and-version>"
  ruleProfile: "<profile-and-version>"
  directTargets:
    - "production Java source and classes"
    - "generated production classes for security dataflow"
  separateTestProfile:
    - "test Java source/classes"
  context:
    - "resolved third-party JARs"
    - "JDK APIs and models"
  exclusions:
    - "generated naming/style warnings"
  requiredEvidence:
    - "scan logs and class resolution results"
    - "timeouts, skips and suppressed findings"
    - "resolved runtime dependency inventory"
  result: "NOT_A_GLOBAL_SECURITY_PROOF"
```

Những trường trên giúp người khác hiểu **đã đọc cái gì** và **đã chủ động không kiểm tra cái gì**. Không dùng `<commit-hash>` giả làm kết quả của một lần chạy thật.

### 14.2. Bốn câu hỏi cần có trong báo cáo

| Câu hỏi | Ví dụ câu trả lời tốt |
| --- | --- |
| **Quét trực tiếp ở đâu?** | “Module `core` và `api`, production classes của commit `X`.” |
| **Dùng gì làm ngữ cảnh?** | “Resolved dependency JARs, selected API summaries, generated mapper bytecode.” |
| **Loại gì và vì sao?** | “Test style checks theo profile riêng; generated naming warnings excluded.” |
| **Còn thiếu gì?** | “Dynamic plugins chưa phân giải; 2 method timeout; runtime config chưa xác minh.” |

Một báo cáo `0 critical issues` mà không trả lời được các câu hỏi ấy rất dễ bị sử dụng sai trong quyết định release.

## 15. Thiết kế phạm vi cho IDE, build và CI

### 15.1. IDE

Trong IDE, nên ưu tiên phản hồi nhanh cho file/phương thức đang chỉnh và các dependency cần thiết để hiểu kiểu, flow, contracts. Mã generated có thể chỉ xuất hiện sau compile; IDE có thể hiển thị lỗi thiếu symbol khi generation chưa chạy.

Không được suy ra “IDE không báo” nghĩa là analyzer toàn dự án sẽ không báo. IDE có thể dùng profile ít luật hơn, cache cũ hoặc phân tích chỉ một phần.

### 15.2. Build

Trong build, cấu hình có thể gồm:

```text
compile production sources
generate required sources
run production static analysis
compile/run tests
run test-specific static analysis
package and verify artifacts
```

Đây là **thứ tự minh họa**; thực tế task phụ thuộc tool, và một số analyzer chạy song song hoặc trên source trước khi compile. Đặc biệt, test-only dependency không nên được lẫn với runtime dependency khi đánh giá sản phẩm phát hành.

### 15.3. CI/pull request

Một chiến lược cân bằng:

| Profile | Targets | Context | Mục tiêu |
| --- | --- | --- | --- |
| **Nhanh trên PR** | Application code thay đổi; target liên quan | Generated + library contracts cần thiết | Báo lỗi mới có thể hành động nhanh |
| **Production sâu** | Application + runtime-generated code phù hợp | Resolved runtime dependencies/selected bytecode | NPE, dataflow, taint, resource, interprocedural |
| **Test quality** | Tests, fixtures, mocks | Test dependencies + production classes | Flakiness, test smells, resource leaks, secrets |
| **Dependency inventory** | Resolved dependency graph và artifacts | Advisory/policy data khi có | SCA, license, known-vulnerability triage |

Không phải tool nào cũng hỗ trợ mọi profile hay selective analysis. Khi một code change tác động tới callee dùng chung, chỉ nhìn các **dòng thay đổi** mà không phân tích callers liên quan có thể bỏ sót ảnh hưởng liên phương thức.

### 15.4. CI gate cần đúng chính sách

```text
GATE = PASS
when: no NEW blocker findings in configured production analysis
      AND scanner task completed successfully
      AND required targets were available
      AND timeout/skip policy was satisfied
```

Đây là **mẫu điều kiện policy**, không phải cú pháp của một CI system. Nếu rule chỉ áp code ứng dụng, gate không bảo đảm test/generated/libs không có vấn đề. Nếu generated code được đưa vào artifact nhưng không quét trực tiếp, phải xem nó có được dùng làm **ngữ cảnh đủ tin cậy** cho các luồng bảo mật hay không.

## 16. Cách diễn giải kết quả theo từng phạm vi

| Phát biểu | Có căn cứ? | Vì sao |
| --- | --- | --- |
| “Không phát hiện NPE ở production targets đã được quét.” | **Có thể** | Nếu đúng rule, logs, kết quả và phạm vi đã ghi |
| “Không phát hiện NPE nên tests sẽ không fail.” | **Không** | Tests có thể ngoài scope và fail vì lý do khác |
| “Không quét generated code vì nó chắc chắn đúng.” | **Không** | Generated output có thể chứa lỗi runtime |
| “Một JAR có trong classpath nên toàn bộ JAR đã được kiểm tra.” | **Không** | Classpath là ngữ cảnh phân giải, không tự là analysis target |
| “Đã chạy SCA nên không thể có SQL injection.” | **Không** | SCA và SAST kiểm tra các tính chất khác nhau |
| “Không hiện finding ở generated file nhưng vẫn theo dõi luồng taint qua nó.” | **Có thể** | Nếu công cụ hỗ trợ reporting filters và model/analysis body tương ứng |
| “Một source set test đã compile thì scanner chắc chắn đã quét nó.” | **Không** | Compiler và analyzer có scopes/tasks khác nhau |
| “No findings on app source = entire deployed system is secure.” | **Không** | Rule scope, runtime libs, config, generated, concurrency, external systems còn thiếu |

**Nguyên tắc:** Mỗi kết luận cần gắn với **bản mã, source/artifact targets, dependency models, rule set, kết quả chạy và giới hạn**. Khi một trong các thành phần đó chưa được biết, phải giữ mức chắc chắn tương ứng.

## 17. Bài tập thực hành có đáp án

### Bài 1. Phân loại bốn nhóm

Cho các đối tượng:

1. `src/main/java/.../PaymentService.java` do developer viết.
2. `src/test/java/.../PaymentServiceTest.java` dùng JUnit.
3. `build/generated/sources/.../PaymentMapperImpl.java` do annotation processor sinh.
4. `payment-sdk-2.x.jar` khai báo dưới runtime dependency.

**Câu hỏi:** Xếp nhóm và cho biết có thể có mặt trong runtime không.

**Đáp án:** (1) mã ứng dụng, thường được biên dịch vào production; (2) test, thường chạy trong test/CI chứ không deploy; (3) mã sinh, có thể biên dịch vào production và chạy thật; (4) thư viện ngoài, có thể là runtime dependency. **Kết luận cuối cùng cần đối chiếu cấu hình packaging/runtime**; đường dẫn hoặc tên dependency một mình chưa phải bằng chứng tuyệt đối.

### Bài 2. Có classpath nhưng không có finding

Một analyzer nạp `external-client.jar` để phân giải kiểu; report chỉ liệt kê issue của `com.example.app`.

**Câu hỏi:** Có thể nói toàn bộ thư viện đã được quét không?

**Đáp án:** Không. JAR có thể chỉ là **resolved dependency/context**, không phải direct target cho mọi rule. Cần xem logs/cấu hình analyzer và liệu nó có dùng bytecode/summary để theo dõi hành vi qua lời gọi hay không.

### Bài 3. Test có NPE nhưng production scan xanh

`CustomerServiceTest` có phép gọi `nullValue.length()`; production scanner exclude `src/test/java`.

**Câu hỏi:** Có mâu thuẫn khi production report `PASS` nhưng test thất bại không?

**Đáp án:** Không. Hai quy trình/đối tượng kiểm tra khác nhau. Production `PASS` chỉ phản ánh rule set và phạm vi production. Test có thể fail khi chạy; có thể bật test-specific analysis nếu cần.

### Bài 4. Mã được sinh có thể bị bỏ qua hoàn toàn?

Generated mapper copy một trường nullable; service dùng output và gọi `length()` không có guard. Nhóm exclude mọi source generated khỏi direct findings.

**Câu hỏi:** Khi nào việc exclude tương đối an toàn, và khi nào nguy hiểm?

**Đáp án:** Không báo style/naming trong generated output có thể hợp lý. Nhưng nếu analyzer không đọc thân/summary mapper, nó có thể mất quan hệ nullability và bỏ sót NPE ở service. Cần giữ analysis context hoặc hợp đồng đầy đủ; sửa lỗi tại schema/template/generator nếu output sai.

### Bài 5. Một thư viện không rõ behavior

`ExternalFormatter.format` trả về `String` nhưng không có source/bytecode/model trong analyzer.

**Câu hỏi:** Có thể giả định return luôn non-null không?

**Đáp án:** Không. Chữ ký `String` không có bảo đảm runtime non-null trong Java thông thường. Cần summary đáng tin hoặc mô hình bảo thủ/unknown, tránh kết luận sai ở caller.

### Bài 6. Phân loại scope khác nhau

Một rule test quality báo “test không có assertion”; một rule SQL injection phát hiện raw SQL từ HTTP. Nhóm muốn chạy một profile chung trên cả production và tests.

**Câu hỏi:** Vấn đề gì và hướng tổ chức nào phù hợp?

**Đáp án:** Rule assertions không phù hợp với nhiều production methods; test cố ý đưa dữ liệu nguy hiểm có thể tạo cảnh báo bảo mật thiếu ngữ cảnh. Có thể tách **test-specific** và **production/security** profiles, song vẫn giữ những rule an toàn hữu ích trong tests (secret leaks, resource leaks) với mức/điều kiện hợp lý.

### Bài 7. Dependency vulnerability và SAST

SAST không phát cảnh báo injection, nhưng SCA báo một library version có security advisory.

**Câu hỏi:** Hai kết quả có mâu thuẫn không?

**Đáp án:** Không. SAST xem thuộc tính mã/luồng đã mô hình hóa; SCA kiểm kê dependencies và đối chiếu advisory. Cần xử lý lỗ hổng dependency theo version, tính khả thi, đường dùng và chính sách. Không thể dùng kết quả này để loại kết quả kia.

### Bài 8. Build tool có tự bật scanner?

Dự án chạy `gradlew check` thành công; không thấy log từ plugin phân tích tĩnh và không biết task graph.

**Câu hỏi:** Có thể nói static analysis đã chạy không?

**Đáp án:** Không đủ bằng chứng. `check` thực thi những task được nối vào build; phải kiểm tra plugin, task graph/log, target set, rule config và exit status của scanner. `BUILD SUCCESSFUL` không tự là bảo đảm SAST.

### Bài 9. Thư viện ngoài ghi heap

`updater.update(box)` có thể gán `box.label = null`; analyzer thiếu thư viện và coi lời gọi là no-op.

**Câu hỏi:** Rủi ro nào xuất hiện nếu sau đó code gọi `box.label.length()`?

**Đáp án:** Có nguy cơ **false negative** NPE nếu analyzer giữ giả định `label` không đổi. Cần phân tích library bytecode, summary có hiệu ứng ghi hoặc unknown-call effect bảo thủ. Có classpath chữ ký không đồng nghĩa hiểu side effects.

### Bài 10. Viết kết luận trung thực

Một lượt quét chỉ áp nullability rule cho production source; bỏ generated/test khỏi findings; dependencies chỉ được dùng để phân giải kiểu. Kết quả có `0 issues`.

**Câu hỏi:** Viết một câu kết luận không nói quá.

**Đáp án:** “Không ghi nhận finding nullability trong production source targets theo rule set và cấu hình đã chạy. Generated/test source không là direct finding targets; dependencies được sử dụng chủ yếu làm ngữ cảnh phân giải. Kết quả chưa chứng minh toàn bộ runtime hay những thành phần bị loại không có lỗi.” Nếu không chắc analyzer đã theo dõi hiệu ứng qua các lời gọi, phải bổ sung “chưa xác minh model/coverage liên phương thức”.

### Bài 11. Source root tùy chỉnh

Gradle khai báo `sourceSets.main.java.srcDirs = ['src/main/java', 'src/extra/java']` nhưng scanner được cấu hình quét duy nhất `src/main/java`.

**Câu hỏi:** Vấn đề phạm vi nào xảy ra?

**Đáp án:** `src/extra/java` thuộc production main source set nhưng có thể bị bỏ khỏi scan trực tiếp. Compilation success không bù được khoảng trống này. Cần cấu hình scanner lấy targets từ source set/build output đúng hoặc bao gồm source root bổ sung.

### Bài 12. Mã sinh trước compile

Annotation processor sinh `CustomerMapperImpl` khi biên dịch, nhưng scanner source chạy trước generation và không có summary của mapper.

**Câu hỏi:** Làm sao cải thiện chất lượng luồng phân tích?

**Đáp án:** Kiểm tra thứ tự task và khả năng scanner chạy sau generation/compile hoặc phân tích bytecode đã sinh; nếu không, cung cấp summary/hợp đồng đáng tin cho mapper. Xem logs/class resolution để bảo đảm scanner thật sự nhận diện implementation. Không nhất thiết phải quét toàn bộ output cho style rules.

## 18. Checklist rà soát phạm vi trước khi chấp nhận báo cáo

1. **Code ownership:** phần nào do developer viết, phần nào test, generator sinh, phần nào từ library?
2. **Runtime presence:** class/artifact nào có mặt trong bản triển khai thực sự?
3. **Direct targets:** analyzer thực tế quét file/class/module nào và phát finding ở đâu?
4. **Context/model:** dependency JAR, JDK, generated implementation có được dùng để suy luận lời gọi/heap/taint không?
5. **Test scope:** test code có profile riêng, bị exclude hay được phân tích chung?
6. **Generated scope:** bỏ qua chỉ style reporting hay bỏ luôn các cạnh dataflow?
7. **Dependencies:** classpath, transitive dependencies, version JDK, summary và SCA có phù hợp không?
8. **Rule applicability:** cùng luật trên app/test/generated có ý nghĩa giống nhau không?
9. **Reachability:** framework callback, reflection, plugin và dynamic dispatch có bị thiếu?
10. **Completion:** parse error, timeout, skipped methods và unknown có được ghi rõ?
11. **Provenance:** commit, build artifact, tool version, profile/exclusions có thể tái hiện không?
12. **Assurance:** phát biểu `PASS` có giới hạn đúng những gì đã kiểm tra không?

## 19. Tổng kết

1. **Mã ứng dụng** là nơi nhóm thường trực tiếp sửa lỗi; **mã test** phục vụ xác minh và có thể cần rule/profile riêng.
2. **Mã sinh** dù không do người viết tay vẫn có thể chạy trong production. Việc không muốn hiển thị style findings trong generated files **không đồng nghĩa** được phép cắt mọi luồng phân tích đi qua chúng.
3. **Thư viện ngoài và JDK** có thể cung cấp ngữ cảnh kiểu, bytecode, summary, taint source/sink, side effects; không thể mặc định mọi dependency có trong classpath đều được quét trực tiếp.
4. Cần phân biệt **analysis target**, **analysis context**, **modeled code**, **excluded code**, **unresolved code** và **runtime package**.
5. Source roots, build classpaths, entry points, rules, exclusions, timeout và dependency versions đều ảnh hưởng **phạm vi bằng chứng**.
6. Quét quá hẹp có thể gây **false negative**; thiếu library summary hoặc áp sai rule cho test/generated có thể gây **false positive**.
7. **SAST** và **SCA** bổ trợ nhau; mỗi công cụ kiểm tra mục tiêu khác nhau. `mvn verify`/`gradlew check` chỉ chạy những kiểm tra đã được cấu hình.
8. Một báo cáo đáng tin phải chỉ rõ **mã được quét, mã chỉ làm ngữ cảnh, phần bị bỏ qua và những giới hạn còn lại**, thay vì tuyên bố ứng dụng an toàn chỉ vì số findings bằng 0.

**Kết luận:** Phân biệt mã ứng dụng, mã test, mã sinh và thư viện ngoài là bước thiết yếu để hiểu phạm vi của phân tích tĩnh Java. **Nguồn gốc của mã, vai trò trong runtime và vai trò trong analyzer là ba câu hỏi khác nhau.** Khi xác định đúng các ranh giới này, nhóm phát triển có thể giữ được dataflow xuyên phương thức và thư viện, giảm cảnh báo sai, tránh bỏ sót hành vi thật và xây quality gate có thể kiểm toán trong IDE, build và CI.
