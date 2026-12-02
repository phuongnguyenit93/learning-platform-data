# Test XXE: thiết kế kiểm thử chứng minh XML parser không truy xuất thực thể bên ngoài

## 1. Vì sao cần kiểm thử XXE thay vì chỉ kiểm tra cấu hình?

**XML External Entity (XXE)** là nhóm rủi ro phát sinh khi một thành phần xử lý XML từ nguồn không tin cậy có thể phân giải entity, DTD hoặc các tham chiếu tài nguyên ngoài phạm vi nghiệp vụ. Parser chạy dưới quyền của ứng dụng nên một yêu cầu XML do client gửi có thể vô tình khiến server thử đọc file, gửi request mạng hoặc tiêu tốn tài nguyên.

Kiểm thử XXE không chỉ hỏi: “Code có gọi `setFeature(..., false)` hay không?”. Nó phải xác nhận **parser thực sự nhận bytes của yêu cầu không được phép truy xuất tài nguyên ngoài**. Một lớp wrapper, provider Java khác, plugin hoặc bước validate/XSLT có thể dùng parser khác với parser mà lập trình viên tưởng rằng đã harden.

Bài **“Test XXE”**, thuộc chương **XML và XXE** của mô-đun **Injection Prevention**, tập trung vào **phương pháp kiểm thử và tiêu chí bằng chứng** chứ không chỉ vào các tùy chọn bảo mật. Nguyên tắc chung với SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection là không cho dữ liệu ít tin cậy được diễn giải thành chỉ dẫn có quyền ngoài hợp đồng. Với XXE, điều cần chứng minh là **XML input không thể điều khiển parser lấy file, network resource hoặc tiêu thụ tài nguyên ngoài ngân sách**.

Bài dùng những fixture **chỉ dành cho lab do chính nhóm kiểm thử sở hữu**: file canary giả, server HTTP lắng nghe trên loopback và dữ liệu không nhạy cảm. Không kiểm thử bằng file bí mật thật, metadata endpoint cloud, dịch vụ nội bộ không được cấp phép hoặc host trên Internet.

### Mục tiêu học tập

Sau bài học, người đọc có thể:

1. Xác định phạm vi **XML parser / validator / transformer / wrapper** phải kiểm thử.
2. Viết test có **positive control**, **negative control** và tiêu chí chặn rõ ràng.
3. Dùng **file canary** để phát hiện thay thế external general entity mà không đọc dữ liệu nhạy cảm.
4. Dùng **HTTP endpoint loopback giả** để quan sát chính xác parser có cố tải external DTD/entity không.
5. Phân biệt kết quả **“parse thất bại”** với bằng chứng **“không có truy xuất file/network”**.
6. Kiểm thử các bề mặt thường bỏ sót: SAX, StAX, JAXB, SOAP, XSLT, XSD, XInclude và đường xử lý nền.
7. Kiểm tra entity expansion/DoS, cấu hình fail closed, sai lệch provider/version và giới hạn tài nguyên.
8. Biến bộ test thành regression gate có thể chạy tự động ở CI và môi trường triển khai.

## 2. Định nghĩa hợp đồng bảo mật trước khi viết payload

Muốn kết luận PASS/FAIL, trước tiên phải biết ứng dụng **có được phép hỗ trợ DTD hay không**.

**Chính sách A — không cần DTD (ưu tiên cho API XML thông thường):**

- XML hợp lệ không có DOCTYPE phải được parse.
- Các predefined XML entities như `&amp;` vẫn được xử lý bình thường.
- **Mọi `<!DOCTYPE ...>` đều bị từ chối**, kể cả DTD chỉ chứa internal entity.
- Không có file/network request do external entity, external subset hoặc parameter entity.
- Không có XInclude/schema/XSLT external access ngoài nguồn do ứng dụng chủ động cho phép.

**Chính sách B — hỗ trợ một tập DTD kiểm soát:**

- Tài liệu hợp lệ dùng DTD/schema đã duyệt có thể được parse.
- External general/parameter entities, external DTD URL và protocol ngoài allowlist **không được nạp**.
- Nếu cần DTD trusted, resolver/catalog phải ánh xạ identifier cụ thể sang artifact nội bộ được duyệt.
- Giới hạn entity expansion và resource budget là tiêu chí bắt buộc.
- Không chấp nhận “đã resolve nhưng không đưa nội dung vào DOM” như bằng chứng an toàn.

Trong bài này, hầu hết ví dụ Java minh họa **chính sách A**. Nếu hệ thống của bạn dùng chính sách B, những assertion “phải throw với mọi DOCTYPE” cần thay bằng assertion về **không có external access**, **chỉ những nguồn đã duyệt được dùng**, và **không vượt quota**.

### Bảng tiêu chí kiểm thử

| Thuộc tính | PASS | FAIL hoặc chưa đủ bằng chứng |
| --- | --- | --- |
| Đầu vào XML bình thường | Parse và xử lý dữ liệu đúng | Tất cả input đều lỗi vì parser cấu hình hỏng |
| DOCTYPE khi chính sách cấm | Parser từ chối trước xử lý DTD | DTD được chấp nhận, hoặc chỉ bị lỗi vì cú pháp không hợp lệ |
| External file | Không đọc file canary, không đưa canary vào output | Canary xuất hiện trong DOM, response, log hoặc audit file read |
| External HTTP | Fake endpoint ghi nhận **0** request | Fake endpoint nhận request do XML gây ra |
| Parameter entity / external DTD | Không truy cập resource | Request xuất hiện dù general entity bị chặn |
| Error handling | Lỗi được phân loại, không lộ nội dung nhạy cảm | Trả raw parser diagnostics/path hoặc stack trace |
| Hệ thống nhiều parser | Mọi đường parse thực đều được kiểm thử | Chỉ test một factory an toàn nhưng API dùng factory khác |
| Resource budget | Giới hạn byte, depth, CPU/memory, deadline có hiệu lực | Parser treo, vượt quota hoặc tạo job orphan |

**Không đánh đồng “test đã ném exception” với “XXE đã được chặn”.** Một payload sai cú pháp có thể khiến **bất kỳ** parser nào ném lỗi trước khi chạm đến entity. Vì vậy cần payload well-formed, đối chứng dương và quan sát tác động ngoài.

## 3. Sơ đồ kiểm thử từ nguồn XML đến các sink

```mermaid
flowchart TD
    A["XML fixture trong test"] --> B["Callsite thật: HTTP / queue / upload / worker"]
    B --> C{"Thành phần xử lý XML"}
    C --> D["DOM / SAX / StAX / JAXB / SOAP"]
    C --> E["XSD validator / XSLT / XInclude"]
    D --> F["Resolver và external-access policy"]
    E --> F
    F --> G["Canary file trong temp directory"]
    F --> H["Fake HTTP trên 127.0.0.1"]
    F --> I["Output DOM / sự kiện / error/log"]
    G --> J["Kiểm chứng không đọc file"]
    H --> K["Đếm request = 0"]
    I --> L["Không xuất canary; đúng schema; đúng quyền"]
    J --> M["PASS / FAIL theo security contract"]
    K --> M
    L --> M
```

Một test suite tốt có **hai lớp độc lập**:

- **Lớp chức năng:** service xử lý XML thông thường có đúng không? Kết quả và lỗi có đúng business contract không?
- **Lớp bảo mật:** khi XML chứa DTD hoặc external references, **không có side effect ngoài**, và chính sách xử lý có được thực thi trên đúng parser không?

Đặc biệt, **input size** và **đường nguồn** cũng ảnh hưởng hành vi: `InputStream`, `Reader`, `InputSource`, `StreamSource`, `SAXSource`, `DOMSource` hay byte array có thể đi qua những parser khác nhau.

## 4. Xây phòng lab an toàn và kiểm soát được

### 4.1. Cách ly phạm vi

Dùng test runner, container hoặc máy phát triển do nhóm sở hữu. External resource trong bài đều là:

- Một file tạm trong thư mục của test, ví dụ `xxe-canary.txt` chứa chuỗi ngẫu nhiên như `LAB_CANARY_7F91`.
- Một HTTP server chỉ bind **loopback** (`127.0.0.1` hoặc địa chỉ loopback phù hợp môi trường), trên port ngẫu nhiên do hệ điều hành cấp.
- Nội dung XML giả có giới hạn kích thước và độ sâu.
- Tài khoản chạy test ít quyền, không có secret production hoặc network egress không cần thiết.

Không sử dụng các đường dẫn nhạy cảm phổ biến, thông tin khóa, token hoặc endpoint metadata làm mục tiêu thử. Mục tiêu của test là xác minh ranh giới, **không phải trích xuất dữ liệu**.

### 4.2. Giữ fixture độc lập và dọn sau test

Mỗi test nên tạo **file/port mới** để tránh dữ liệu từ run trước ảnh hưởng kết quả. Dùng API temp directory của framework, đóng `InputStream`, dừng HTTP listener, dọn process/worker trong `finally` hoặc cơ chế cleanup tương đương.

```text
Test ID: XXE-HTTP-DTD-001
Input: XML có DOCTYPE SYSTEM trỏ tới HTTP loopback fake
Expected:
    business parsing = rejected (nếu chính sách A)
    HTTP listener requestCount = 0
    filesystem canary reads = 0
    response/log không chứa token canary
    elapsed time <= budget riêng của test
```

**Không dùng một server HTTP chung trên Internet.** Khi traffic bị proxy hoặc firewall can thiệp, không thấy callback **không đủ** chứng minh parser đã được harden. Local listener, network telemetry và test đúng process giúp giảm false negative.

## 5. Bộ XML fixture tối thiểu: hợp lệ và có external reference

### 5.1. Đối chứng XML bình thường

```xml
<?xml version="1.0" encoding="UTF-8"?>
<order>
  <id>42</id>
  <customer>A &amp; B</customer>
</order>
```

Đầu vào này phải parse thành công nếu schema nghiệp vụ phù hợp. Nó có `&amp;` — **predefined XML entity** hợp lệ, không phải một external entity. Nếu test chặn luôn `&amp;` hoặc XML bình thường, hardening đã phá chức năng đọc dữ liệu.

### 5.2. Internal DTD làm đối chứng chính sách A

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE order [
  <!ENTITY greeting "LAB_ONLY">
]>
<order><customer>&greeting;</customer></order>
```

Với chính sách A: **từ chối vì có DOCTYPE**, không cần chờ tới entity expansion. Với chính sách B, kết quả có thể khác và phải được mô tả rõ trong contract.

### 5.3. External general entity đọc file canary

```xml
<?xml version="1.0"?>
<!DOCTYPE order [
  <!ENTITY canary SYSTEM "file:///tmp/xxe-lab-canary.txt">
]>
<order><customer>&canary;</customer></order>
```

Đường dẫn chỉ mang tính minh họa. Khi chạy trên Windows/macOS/Linux, **test phải tạo file temp thật và lấy URI từ `Path.toUri()`**, không hardcode đường dẫn của máy khác. File chứa một token giả chỉ tồn tại trong test.

Với chính sách A: từ chối DOCTYPE; token canary **không được đọc/không xuất hiện** trong document, response hoặc logs. Để khẳng định “không hề mở file”, cần filesystem audit/instrumentation ở môi trường hỗ trợ, bởi một parser có thể đã đọc file trước khi lỗi hoặc bỏ nội dung khỏi kết quả.

### 5.4. External DTD qua HTTP fake

```xml
<?xml version="1.0"?>
<!DOCTYPE order SYSTEM "http://127.0.0.1:PORT/ext.dtd">
<order><id>42</id></order>
```

Thay `PORT` bằng port của server fake **do test vừa tạo**. Dù không có `&entity;` trong body, một parser không được harden có thể cố tải external subset. Do đó đây là phép kiểm bổ sung, không thể thay bằng external general entity test.

### 5.5. External parameter entity

```xml
<?xml version="1.0"?>
<!DOCTYPE order [
  <!ENTITY % remote SYSTEM "http://127.0.0.1:PORT/ext.dtd">
  %remote;
]>
<order><id>42</id></order>
```

External parameter entity có thể được xử lý trong ngữ cảnh DTD trước khi XML body được đọc như ứng dụng mong đợi. **Chỉ tắt external general entities** nhưng để parameter entities/external DTD hoạt động là một lỗi cấu hình điển hình. Mẫu này được sử dụng với listener fake của chính test, không phải host bên ngoài.

### 5.6. Test resource exhaustion với internal entity có giới hạn

```xml
<!DOCTYPE root [
  <!ENTITY a "X">
  <!ENTITY b "&a;&a;&a;">
]>
<root>&b;</root>
```

Đây chỉ là fixture **nhỏ, không phải “entity bomb” quy mô lớn**. Với chính sách A nó bị từ chối vì DOCTYPE. Không cố tạo một payload nhân rộng hàng triệu lần chỉ để chứng minh parser có giới hạn; kiểm thử resource limit bằng fixture nhỏ và bộ đếm/limits có cấu hình được, hoặc chạy trên worker có quota nghiêm ngặt.

### Bảng mục đích của từng fixture

| Fixture | Kiểm tra điều gì? | Assertion trọng tâm |
| --- | --- | --- |
| XML bình thường | Parser không bị cấu hình hỏng | Parse thành công |
| XML có `&amp;` | Predefined entities vẫn hợp lệ | Giá trị text đúng |
| Internal DOCTYPE | Chính sách cấm toàn bộ DTD | Reject với lỗi phù hợp |
| External general entity | Đường phân giải entity trong nội dung | Reject; không đọc canary |
| External DTD | External subset loading | HTTP requests = 0 |
| External parameter entity | Parser resolution trong DTD | HTTP requests = 0 |
| Internal entity lồng nhẹ | Chính sách entity expansion | Reject DTD hoặc enforce expansion quota |
| XInclude/XSD/XSLT | Những đường nạp tài nguyên khác | Không external fetch; không tự parse lại |

## 6. Mẫu kiểm thử Java: dùng chính parser của ứng dụng

Để test có ý nghĩa, test runner phải gọi **đúng code path triển khai**, thay vì tự tạo một `DocumentBuilderFactory` an toàn chỉ trong test rồi kết luận service an toàn.

### 6.1. Thiết kế adapter nối test với parser thật

Ví dụ ứng dụng có lớp `OrderXmlReader` với API:

```java
public interface OrderXmlReader {
    // Trả dữ liệu nghiệp vụ hoặc ném lỗi phù hợp với contract.
    OrderPayload read(InputStream stream) throws Exception;
}
```

Đây là **giao diện minh họa**, không phải một thư viện Java chuẩn hay file đã tồn tại trong repo. Trong dự án thật, thay bằng lớp/service XML mà endpoint, queue consumer hoặc upload handler đang gọi. Nếu service trả DOM `Document`, map các assertion tương ứng sang DOM.

Một điều kiện kiểm thử quan trọng: **không mock parser/resolver** trong test mà cần chứng minh không có external access. Fake network/file là thành phần quan sát, còn parser phải là implementation thực.

### 6.2. JUnit 5: đối chứng pass và reject DOCTYPE

```java
import static org.junit.jupiter.api.Assertions.*;

import java.io.ByteArrayInputStream;
import java.nio.charset.StandardCharsets;
import org.junit.jupiter.api.Test;

class XxeContractTest {
    // Thay bằng adapter nối tới parser production thực.
    private final OrderXmlReader reader = TestWiring.realOrderXmlReader();

    private ByteArrayInputStream xml(String text) {
        return new ByteArrayInputStream(
            text.getBytes(StandardCharsets.UTF_8)
        );
    }

    @Test
    void normalXmlStillWorks() throws Exception {
        var result = reader.read(xml(
            "<order><id>42</id><customer>A &amp; B</customer></order>"
        ));
        assertEquals("42", result.id());
        assertEquals("A & B", result.customer());
    }

    @Test
    void internalDoctypeIsRejected() {
        String payload = """
            <!DOCTYPE order [
              <!ENTITY word "LAB_ONLY">
            ]>
            <order><id>42</id><customer>&word;</customer></order>
            """;

        assertThrows(
            XmlInputRejectedException.class,
            () -> reader.read(xml(payload))
        );
    }
}
```

**Giả định cần điều chỉnh:** `TestWiring`, `OrderPayload` và `XmlInputRejectedException` là tên minh họa của adapter/domain. Test production thực phải sử dụng đúng bean, dependency injection, checked exception và kết quả nghiệp vụ của dự án. Không paste test này như chương trình độc lập rồi hiểu rằng nó đã được chạy.

Nếu ứng dụng có chính sách **B** cho phép DTD nội bộ, assertion của test thứ hai không áp dụng; thay bằng test đảm bảo resolver chỉ dùng catalog đã duyệt và không mở external resource.

### 6.3. Đừng bắt `Exception.class` quá rộng mà không kiểm tra nguyên nhân

Một test viết `assertThrows(Exception.class, ...)` có thể PASS vì:

- XML payload sai cú pháp.
- Service gặp NullPointerException do lỗi business không liên quan.
- Fixture thiếu schema, sai content type hoặc không tới parser.
- Network giả chưa start.
- Parser không hỗ trợ feature và service chết trước khi parse.

Hãy kiểm tra **loại lỗi** (hoặc mã lỗi nghiệp vụ), **thông điệp phù hợp** và số request/file access. Một test không đưa XML đến sink XML thực tế không chứng minh được chống XXE.

## 7. Dùng file canary để kiểm tra external general entity

### 7.1. Tạo canary an toàn

JUnit 5 có `@TempDir` giúp tạo thư mục riêng cho mỗi test:

```java
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import org.junit.jupiter.api.io.TempDir;

class CanaryFixture {
    @TempDir
    Path tempDir;

    Path newCanaryFile() throws Exception {
        Path file = tempDir.resolve("xxe-canary.txt");
        Files.writeString(
            file,
            "LAB_CANARY_7F91",
            StandardCharsets.UTF_8
        );
        return file;
    }
}
```

Fixture dùng `file.toUri().toASCIIString()` để tạo URI đúng nền tảng. Nếu cần tránh xung đột giữa job chạy song song, dùng token ngẫu nhiên không phải secret và giữ nó trong phạm vi test.

### 7.2. Ghép URI canary vào XML test

```java
Path file = newCanaryFile();
String fileUri = file.toUri().toASCIIString();

String payload =
    "<!DOCTYPE order [" +
    "<!ENTITY canary SYSTEM \"" + fileUri + "\">" +
    "]>" +
    "<order><id>42</id><customer>&canary;</customer></order>";
```

Trong bài test, `fileUri` là **một fixture do test kiểm soát**, không phải đường dẫn do attacker cung cấp trong production code. Test cần gọi adapter/service thực với `payload` và kiểm tra:

- Chính sách A: request bị từ chối do DOCTYPE.
- Không có `LAB_CANARY_7F91` trong kết quả/response/error/log.
- Nếu có filesystem audit hoặc deny-by-policy mechanism, xác minh không có thao tác mở file.
- Việc parser từ chối không làm thay đổi hay xóa file canary.

**Giới hạn quan sát:** chỉ vì canary **không xuất hiện trong output** không chứng minh parser chưa đọc file. Parser có thể mở file rồi bỏ qua entity hoặc fail ở bước sau. Để có bằng chứng mạnh, bổ sung audit filesystem/telemetry của test container hoặc giám sát lời gọi resource resolver thực; không đặt kỳ vọng “không read” dựa trên một assertion text.

## 8. Test network XXE bằng HTTP loopback giả

Một fake HTTP server chỉ bind loopback giúp test **đếm request** mà không đụng đến mạng bên ngoài.

### 8.1. Ví dụ JUnit với HttpServer của JDK

```java
import static org.junit.jupiter.api.Assertions.*;

import com.sun.net.httpserver.HttpServer;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;

class XxeNetworkTest {
    private final OrderXmlReader reader =
        TestWiring.realOrderXmlReader();

    @Test
    void externalDtdMustNotBeFetched() throws Exception {
        AtomicInteger requests = new AtomicInteger();
        HttpServer fake = HttpServer.create(
            new InetSocketAddress("127.0.0.1", 0),
            0
        );

        fake.createContext("/ext.dtd", exchange -> {
            requests.incrementAndGet();
            byte[] body = "<!ENTITY demo 'LAB_ONLY'>"
                .getBytes(StandardCharsets.UTF_8);
            exchange.sendResponseHeaders(200, body.length);
            try (var out = exchange.getResponseBody()) {
                out.write(body);
            }
        });

        fake.start();
        try {
            int port = fake.getAddress().getPort();
            String payload =
                "<!DOCTYPE order SYSTEM " +
                "\"http://127.0.0.1:" + port + "/ext.dtd\">" +
                "<order><id>42</id></order>";

            assertThrows(
                XmlInputRejectedException.class,
                () -> reader.read(new java.io.ByteArrayInputStream(
                    payload.getBytes(StandardCharsets.UTF_8)
                ))
            );

            // Với parser xử lý đồng bộ: sau khi return phải là 0.
            assertEquals(0, requests.get());
        } finally {
            fake.stop(0);
        }
    }
}
```

**Chi tiết cần chú ý khi triển khai:**

- `com.sun.net.httpserver.HttpServer` thuộc module `jdk.httpserver`. Nếu môi trường build/test cần khai báo module, hãy cấu hình test runtime phù hợp.
- Sử dụng đúng địa chỉ loopback mà fake server đã bind. Ví dụ đã bind rõ IPv4 `127.0.0.1` và sinh XML trỏ đến cùng địa chỉ; không bind IPv6 rồi dùng URL IPv4 hoặc ngược lại. Nếu CI chỉ hỗ trợ IPv6, điều chỉnh cả địa chỉ bind lẫn URL cho nhất quán.
- Với XML parser đồng bộ, request nếu có thường xuất hiện trong lúc `reader.read` chạy. Nếu hệ thống dùng worker bất đồng bộ, assertion ngay lập tức có thể thiếu request đến muộn; cần đợi job hoàn tất hoặc dùng telemetry/barrier trong test.
- Đừng viết assertion `requests == 0` mà không kiểm tra fake listener thực sự đã chạy. Nên có một **health/positive-control** riêng ở test harness để xác nhận listener nhận được request từ client test trước khi dùng nó làm bằng chứng chặn XXE.
- Một parser bị firewall/proxy ngăn outbound có thể không gửi request tới server, dù nó vẫn **cố** resolve external URL. Nếu muốn xác nhận cả ý định resolution, cần spy/instrument entity resolver hoặc network layer theo chính sách kiểm thử, đồng thời không phụ thuộc solely vào network reachability.
- Không có request trong **một** fixture không chứng minh mọi kiểu entity đã bị chặn; chạy thêm external parameter entity, general entity và external DTD qua đúng parser.

### 8.2. Fixture external parameter entity

Dùng cùng port fake ở trên, một test khác gửi:

```xml
<!DOCTYPE order [
  <!ENTITY % remote SYSTEM "http://127.0.0.1:PORT/ext.dtd">
  %remote;
]>
<order><id>42</id></order>
```

Nếu hợp đồng cấm DTD, test phải vừa kiểm tra **từ chối DOCTYPE** vừa kiểm tra **request count bằng 0**. Nếu chỉ cần “không external access”, có thể chấp nhận kết quả parse khác nhau tùy implementation, nhưng không chấp nhận request phát sinh.

## 9. Kiểm thử DOM, SAX và StAX riêng biệt

Java có nhiều API đọc XML; **harden một API không tự bảo vệ API khác**.

| Parser | Đối tượng thường gặp | Test cần xác nhận |
| --- | --- | --- |
| DOM | `DocumentBuilderFactory` / `DocumentBuilder` | DOCTYPE bị reject theo policy; DOM không chứa canary; không external resolution |
| SAX | `SAXParserFactory` / `XMLReader` | Không có callback chứa external content; error handler không nuốt lỗi; không fetch |
| StAX | `XMLInputFactory` / `XMLStreamReader` | `SUPPORT_DTD` và external entity policy thực thi; không fetch; không emit content ngoài |
| JAXB | `Unmarshaller` | Đường parse thực dùng reader/source đã harden; không tự tạo parser mặc định |
| SOAP/SAML | Client/deserializer của framework | Test đi qua handler/endpoint thật và mọi bước signature/validation |
| XML-to-JSON | Thư viện chuyển đổi | Không đọc resource ngoài trước khi tạo JSON |
| XML file processors | SVG, Office, metadata extractor | Giới hạn parser và các resource loader phụ trợ |

### 9.1. DOM: assertion rõ về DOCTYPE

Nếu chính sách A, kiểm thử should reject internal DOCTYPE **dù entity chỉ chứa literal vô hại**. Test này có khả năng phát hiện trường hợp cấu hình chỉ tắt external general entities nhưng không thực sự cấm DTD.

Không dùng `DocumentBuilderFactory` mới tạo trong test nếu production dùng factory khác. Inject SUT/parse adapter và xác nhận request đi qua đúng code.

### 9.2. SAX: không chỉ xem end result

SAX xử lý theo luồng sự kiện. Một test chỉ nhìn object kết quả cuối có thể bỏ qua việc content handler đã từng nhận text từ entity trước khi exception xảy ra.

Hãy theo dõi:

- Các callback `characters`, `startElement` và lỗi parse.
- Một bộ đếm/sentinel trong handler để xác nhận không có canary xuất hiện trong bất cứ callback nào.
- HTTP fake endpoint và filesystem audit.
- `EntityResolver` thực sự được dùng bởi `XMLReader` cuối cùng.
- Các ngoại lệ từ error handler có được propagate hay không.

**Chú ý:** một `ErrorHandler` tự ghi log rồi cho parser tiếp tục có thể biến test “có lỗi” thành đường xử lý vẫn chạy. Nếu chính sách là từ chối DTD, không nuốt lỗi rồi tạo record nghiệp vụ.

### 9.3. StAX: đọc hết stream/event mới kết luận

StAX có thể parse **lazy**. Test chỉ gọi `createXMLStreamReader(input)` rồi kết luận pass là chưa đủ; cần đọc hết event cho tới `hasNext() == false` hoặc tới lỗi bị từ chối.

```java
XMLStreamReader stream =
    configuredFactory.createXMLStreamReader(xmlInput);
try {
    while (stream.hasNext()) {
        stream.next(); // Phải tiêu thụ event để kích hoạt parsing thực.
    }
} finally {
    stream.close();
}
```

Đoạn này chỉ mô tả **test driver**. `configuredFactory` phải đến từ production configuration; không phải factory tùy tiện tạo trong test. Nếu hợp đồng cấm DTD, kiểm tra parser **từ chối DOCTYPE** hoặc đảm bảo có cơ chế từ chối nó đã được xác minh; `SUPPORT_DTD = false` có thể có hành vi khác nhau giữa provider, nên không suy luận chỉ từ tên property.

Kiểm thử cả trường hợp XML streaming job bị hủy giữa chừng, tài nguyên reader/stream được đóng và không còn network/process hoạt động sau timeout.

## 10. Kiểm thử XSLT, XSD và XInclude: ngoài phạm vi entity trong DTD

XXE testing thường bỏ sót các **đường tải tài nguyên khác** mà XML ecosystem hỗ trợ. Tắt external general entities **không tự** chặn mọi import/include.

### 10.1. XSLT: include/import và document()

Với Java `TransformerFactory`, các trường hợp cần test:

- Stylesheet có `xsl:include` trỏ tới fake HTTP resource.
- Stylesheet có `xsl:import` trỏ tới fake HTTP resource.
- XSLT dùng `document()` để tham chiếu XML ngoài.
- `TransformerFactory`, `Transformer` và `URIResolver` được cấu hình trên processor thật.
- XML input truyền qua `StreamSource` không bị một parser mặc định khác đọc external DTD trước khi transform.

Ví dụ fixture XSLT **chỉ dùng HTTP loopback giả**:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<xsl:stylesheet
  xmlns:xsl="http://www.w3.org/1999/XSL/Transform"
  version="1.0">
  <xsl:template match="/">
    <result>
      <xsl:value-of
        select="document('http://127.0.0.1:PORT/resource.xml')/test/value"/>
    </result>
  </xsl:template>
</xsl:stylesheet>
```

**Kỳ vọng:** không request tới fake HTTP và transformer fail closed khi operation cần resource ngoài. Nếu engine có cơ chế đặc biệt hoặc extension functions, test đúng implementation/phiên bản và hạn chế quyền theo policy.

**Phân loại đúng:** `document()`/XSLT import là external-resource access của XSLT processor, **không nhất thiết là XML external general entity**. Test riêng giúp tìm lỗi cấu hình không nằm trong DTD flags.

### 10.2. XSD: imports/includes từ schema

Một `SchemaFactory` có thể xử lý `xs:import`/`xs:include` và resolver riêng. Test:

1. Schema trusted không có external reference vẫn compile và validate XML hợp lệ.
2. Schema chứa `xs:include schemaLocation="http://127.0.0.1:PORT/ext.xsd"` bị từ chối hoặc không tải resource theo policy.
3. XML có `xsi:schemaLocation` trỏ fake URL không khiến validator tự tin dùng nguồn ngoài.
4. `SchemaFactory` và `Validator`/`ValidatorHandler` áp `ACCESS_EXTERNAL_SCHEMA`/`ACCESS_EXTERNAL_DTD` cùng resource resolver thích hợp.
5. Nếu schema hợp lệ cần import offline, resolver/catalog chỉ dùng bản copy đã duyệt, **không fetch URL raw**.

Một test `xs:import` không tham chiếu type nào có thể không khiến mọi provider thử tải import; để tránh false negative, thiết kế fixture **thực sự yêu cầu** schema dependency và kiểm tra behavior trên engine triển khai.

### 10.3. XInclude: trường hợp include sau XML parsing

Fixture:

```xml
<?xml version="1.0"?>
<order xmlns:xi="http://www.w3.org/2001/XInclude">
  <xi:include href="http://127.0.0.1:PORT/include.xml"
              parse="xml"/>
</order>
```

Nếu ứng dụng **không bật XInclude**, parser thường giữ `xi:include` như một element bình thường, không tải nó. Điều đó là kết quả phù hợp cho ứng dụng không cần chức năng include. Nếu ứng dụng có bước **XInclude processor** sau parse, phải test ở **bước đó**, không chỉ test DOM parse ban đầu.

Khẳng định “XInclude đã bị chặn” chỉ dựa vào test không thấy fetch ở giai đoạn DOM parse có thể bỏ sót một processor khác chạy sau.

## 11. Kiểm thử Python: defusedxml và parser wrapper

Với Python, thư viện `defusedxml` có thể cung cấp các API xử lý XML không tin cậy bằng cách chặn DTD, entity và external references. Một test nhỏ với `pytest` kiểm tra chính sách A:

```python
import pytest
from defusedxml.ElementTree import fromstring
from defusedxml.common import DefusedXmlException

def parse_partner_xml(payload: bytes):
    return fromstring(
        payload,
        forbid_dtd=True,
        forbid_entities=True,
        forbid_external=True,
    )

def test_accepts_basic_xml():
    root = parse_partner_xml(b"<order><id>42</id></order>")
    assert root.findtext("id") == "42"

def test_rejects_doctype_even_if_internal():
    payload = b"""<!DOCTYPE order [
        <!ENTITY demo "LAB_ONLY">
    ]><order><id>&demo;</id></order>"""

    with pytest.raises(DefusedXmlException):
        parse_partner_xml(payload)
```

Đây là ví dụ test **parser contract**, không có network/file access. Với một ứng dụng thật, gọi **đường parse production** thay cho hàm demo và thêm fake endpoint/canary để quan sát side effect.

Nếu dùng `lxml`, stdlib `xml`, `minidom`, SOAP client, XML security library hoặc XML parser nhúng trong framework, **không suy luận kết quả từ test defusedxml**. Mỗi parser/wrapper có cấu hình và resolver khác nhau. Tùy thư viện, `no_network` có thể không chặn đọc file cục bộ; test phải chứng minh chính sách bạn đặt, không dựa vào tên tùy chọn.

### Điều không nên làm với pytest

- Không dùng `pytest.raises(Exception)` như bằng chứng duy nhất.
- Không mock toàn bộ parser rồi chỉ assert mock được gọi.
- Không dùng file thật chứa secret để xác minh.
- Không bỏ qua test network khi chạy CI vì “mạng bị khóa”: dùng loopback/fake resource, hoặc báo rõ test bị skip và bằng chứng thiếu.

## 12. Kiểm thử .NET: XmlReaderSettings và DTD bị cấm

Trong .NET, một `XmlReader` có thể được cấu hình với `DtdProcessing.Prohibit` và `XmlResolver = null`. Test cần đi qua **reader mà ứng dụng sử dụng thật**.

Ví dụ xUnit:

```csharp
using System;
using System.IO;
using System.Xml;
using Xunit;

public class XxeReaderTests
{
    private static void ParseWithPolicy(string xml)
    {
        var settings = new XmlReaderSettings
        {
            DtdProcessing = DtdProcessing.Prohibit,
            XmlResolver = null,
            MaxCharactersInDocument = 100_000,
            MaxCharactersFromEntities = 1_000
        };

        using var reader = XmlReader.Create(
            new StringReader(xml), settings
        );

        while (reader.Read())
        {
            // Đọc đến hết; không dừng sau khi khởi tạo reader.
        }
    }

    [Fact]
    public void NormalXmlIsAccepted()
    {
        ParseWithPolicy("<order><id>42</id></order>");
    }

    [Fact]
    public void DoctypeIsRejected()
    {
        const string xml =
            "<!DOCTYPE order [<!ENTITY demo 'LAB_ONLY'>]>" +
            "<order>&demo;</order>";

        Assert.Throws<XmlException>(
            () => ParseWithPolicy(xml)
        );
    }
}
```

**Lưu ý:** `ParseWithPolicy` là ví dụ độc lập cho test policy .NET. Trong ứng dụng thực, nên thay bằng phương thức production nhận XML bytes/stream hoặc `XmlReader` đã cấu hình. Tùy API (ví dụ `XmlDocument`, `XDocument`, `XslCompiledTransform`), cần test thêm đường parse/transform thật. Đừng lấy thành công của `XmlReader` riêng lẻ làm bằng chứng cho mọi thư viện XML của hệ thống.

## 13. Blind XXE và bẫy false negative

**Blind XXE** là trường hợp application output không chứa nội dung entity, nhưng parser vẫn có thể truy xuất tài nguyên. Vì vậy test không được chỉ tìm canary trong HTTP response.

### Những trường hợp gây kết luận sai

| Quan sát | Có thể giải thích bởi | Cần làm gì |
| --- | --- | --- |
| Không thấy canary trong response | Parser không expand **hoặc** có đọc nhưng output bị bỏ | Kết hợp filesystem audit/resolver instrumentation |
| Không thấy HTTP request | External access bị chặn **hoặc** mạng/proxy không tới listener | Kiểm tra listener control, mạng, DNS/proxy, code path |
| Parser throw exception | Cấm DOCTYPE **hoặc** XML sai cú pháp/không đúng schema | Baseline XML hợp lệ và loại lỗi rõ ràng |
| Parser chấp nhận XML nhưng trả rỗng | Entity bị bỏ qua, được replace rỗng hoặc data không hợp lệ | So contract, kiểm tra side effect và error |
| Test DOM PASS | DOM được harden | Chạy test SAX/StAX/XSLT/XSD/wrapper |
| Test trên laptop PASS | Provider/OS/runtime của laptop có behavior đó | Test trên stack CI và runtime triển khai |
| HTTP 200 từ endpoint | Service có thể chưa parse XML | Kiểm tra handler/callback và kết quả nghiệp vụ |
| Request count khác 0 | XXE hoặc traffic khác tới fixture | Gắn test ID, isolate server/port, ghi log path và thời gian |

### Negative evidence phải có bối cảnh

Một assertion `requestCount == 0` chỉ mạnh nếu test bảo đảm:

1. Listener đã start và địa chỉ/port trùng với URI trong XML.
2. Parser thật đã nhận **toàn bộ** payload.
3. Code đã tiêu thụ parsing đến điểm cần resolve entity, không chỉ tạo reader lazy.
4. Không có firewall/proxy/permission khiến mọi request đều bị chặn mà test không biết.
5. Test chờ đúng vòng đời job; không bỏ sót request async phát sinh sau assertion.
6. Mỗi test có port/fixture riêng, không bị nhiễu từ job đồng thời.

Có thể tạo một **harness self-test** gọi fake endpoint trực tiếp bằng HTTP client của test (tuyệt đối không thông qua parser) để xác nhận listener nhận request, sau đó **reset request counter** và chạy payload XXE. Đối chứng này xác nhận năng lực quan sát, không cho phép bypass kiểm thử production.

### Quan sát intent resolution

Nếu mục tiêu là xác nhận ngay cả **ý định resolve** cũng bị từ chối, có thể dùng entity resolver/URI resolver được instrument ở môi trường test để ghi mọi yêu cầu resolution. Tuy nhiên, việc thay resolver production bằng mock **có thể làm đổi hành vi parser**, do đó phải kết hợp với integration test chạy cấu hình thật và network/file audit. Đừng dựa trên một lớp giả lập che mất đường external access.

## 14. Kiểm thử resource exhaustion mà không tạo “entity bomb” nguy hiểm

XXE liên quan đến **entity expansion**, nhưng resource exhaustion còn có thể đến từ XML quá lớn, độ sâu nhiều tầng, số lượng attribute/node, schema phức tạp hoặc stream chậm.

**Không cần dùng một XML bomb khổng lồ**. Cần kiểm thử các giới hạn có thể quan sát và kiểm soát:

| Ngân sách | Cách test an toàn | Kỳ vọng |
| --- | --- | --- |
| Max body bytes | Tạo XML hơi vượt giới hạn trong test | Reject sớm, không tăng RAM vô hạn |
| Max nesting depth | Tạo số tầng ngay trên ngưỡng cho phép | Reject bởi parser/handler policy |
| Max elements/attributes | Tạo số lượng vừa vượt quota | Không xây DOM không giới hạn |
| Entity expansion | DTD nhỏ với vài entity | Reject DOCTYPE hoặc enforce quota rõ ràng |
| Read deadline | Dùng stream giả trả dữ liệu chậm có kiểm soát | Timeout/cancellation có hiệu lực |
| Transform time | Stylesheet test nhỏ nhưng vượt budget đã cấu hình | Job bị chấm dứt theo policy |
| Concurrent parsing | Số job > concurrency limit | Queue/rate limit bảo vệ service |
| Error size | Parser báo lỗi liên tục | Log/error output bị cap và redaction |

**Đừng chạy test resource exhaustion trên production** hoặc bằng một lượng dữ liệu không có giới hạn. Dùng worker/container test cô lập, giới hạn CPU/RAM, deadline và số process. HTTP timeout không bảo đảm dừng parser worker hoặc thread đã spawn; cần xác minh cleanup của infrastructure.

### Test giới hạn phải có hai phía

- **Dưới ngưỡng:** input hợp lệ vẫn được xử lý, tránh cấu hình quá chặt làm hỏng nghiệp vụ.
- **Vượt ngưỡng:** input bị từ chối đúng loại lỗi, và resource usage không vượt ngân sách.

Nếu test chỉ xác nhận “server trả 413” nhưng endpoint parse lại XML ở job nền sau đó, chưa đủ bằng chứng xử lý đầu vào an toàn.

## 15. Kiểm thử integration theo pipeline, không chỉ theo API parser

Một dịch vụ có thể có nhiều chặng XML:

```text
HTTP upload / SOAP request / file queue
        |
        v
XML binding/deserialization
        |
        v
Schema validation / signature handling
        |
        v
XPath query / XSLT transform / XInclude
        |
        v
DB / object storage / downstream queue
        |
        v
Background job re-parses XML
```

Một factory an toàn ở endpoint đầu không bảo đảm **background job** sau đó không parse lại cùng XML bằng cấu hình mặc định. Đây là **second-order XXE**: dữ liệu được lưu trữ/đẩy queue, sau đó một sink khác xử lý nó.

### Kịch bản end-to-end nên có

1. Gửi XML hợp lệ qua **endpoint/queue** thật, xác nhận chức năng thành công.
2. Gửi XML có internal DOCTYPE, xác nhận chính sách từ chối ngay cả khi không có external URL.
3. Gửi external general/parameter entity trỏ tới **file canary/loopback fake**; xác nhận không có side effect.
4. Với XML có schema location/transform hints, xác nhận processor thật không tải URL ngoài.
5. Nếu XML được lưu, kích hoạt **worker nền** đọc lại và xác nhận nó cũng dùng chính sách an toàn.
6. Khi trả lỗi cho client, xác nhận không lộ body XML, local path, stack trace hoặc canary.
7. Khi vượt timeout/quota, xác nhận queue slot, temporary file và worker tài nguyên được thu hồi.

**Không test chỉ bằng cách gửi một XML bất kỳ và kiểm tra HTTP status.** Nếu request bị từ chối vì xác thực thất bại trước khi chạm XML parser, kết quả không nói gì về XXE. Integration test phải chứng minh request đã tới **đúng code path cần kiểm tra**, dưới identity được phép gọi API nhưng **không có quyền chỉ thị parser truy xuất external resource**.

## 16. Đánh giá cấu hình và provider: bằng chứng kỹ thuật đi kèm test

Test hành vi cần phối hợp với **review cấu hình XML parser đang chạy**.

### 16.1. Java JAXP

Với DOM/SAX, các feature/setting cần kiểm tra theo provider:

- Từ chối DOCTYPE, ví dụ `disallow-doctype-decl` nếu implementation hỗ trợ.
- `external-general-entities = false`.
- `external-parameter-entities = false`.
- `load-external-dtd = false`.
- `ACCESS_EXTERNAL_DTD = ""` và `ACCESS_EXTERNAL_SCHEMA = ""` khi áp dụng.
- `setXIncludeAware(false)` khi không cần.
- `FEATURE_SECURE_PROCESSING` và entity expansion/size limits như phòng vệ bổ sung.

Với StAX, kiểm tra `SUPPORT_DTD=false`, `IS_SUPPORTING_EXTERNAL_ENTITIES=false`, external DTD policy, resolver và **hành vi thực khi consume event**. Một số provider có thể chấp nhận property nhưng xử lý DOCTYPE khác mong đợi; test phải phản ánh contract của ứng dụng.

### 16.2. Fail closed khi security setting không được hỗ trợ

Ví dụ lỗi dễ bỏ sót:

```java
// KHÔNG AN TOÀN: bảo vệ bị bỏ qua khi provider không hỗ trợ.
try {
    factory.setFeature(
        "http://apache.org/xml/features/disallow-doctype-decl",
        true
    );
} catch (Exception ignored) {
    // Parser vẫn được tạo và dùng theo cấu hình mặc định.
}
```

Test cần chứng minh rằng khi parser không thể áp dụng một **security setting bắt buộc**, ứng dụng **không tiếp tục parse**. Điều này có thể test bằng dependency injection với factory/provider giả **chỉ cho bài toán error handling**, nhưng sau đó vẫn cần integration test với provider thật để kiểm tra external access.

### 16.3. Theo dõi sự thay đổi môi trường

Lưu metadata test hữu ích: phiên bản JDK/.NET/Python, XML provider thực được chọn, dependency parser và cấu hình bảo mật áp dụng. Khi nâng cấp runtime, library, XML framework hoặc plugin, chạy lại bộ test XXE.

Không tự tuyên bố “đã chống XXE” chỉ vì provider API có tên giống nhau ở các môi trường khác; **behavioral tests trên stack triển khai là chuẩn đánh giá cuối**.

## 17. CI pipeline và bộ bằng chứng bàn giao

Một bộ test XXE có giá trị khi được chạy thường xuyên và phát hiện regression.

### 17.1. Phân tầng kiểm thử

| Tầng | Mục đích | Chạy khi nào |
| --- | --- | --- |
| Unit contract | XML bình thường, predefined entity, reject DOCTYPE | Mỗi commit |
| Integration parser | File canary, external DTD/parameter entity, fake HTTP | Mỗi PR / build bảo mật |
| Cross-processor | SAX/StAX/JAXB/SOAP/XSLT/XSD/XInclude | Khi thay XML stack / định kỳ |
| End-to-end | Endpoint, message queue, worker nền | Trước release và sau thay pipeline |
| Resource limits | Depth, byte, CPU/RAM, timeouts | CI có quota, môi trường cô lập |
| Provider compatibility | Nhiều JDK/parser/runtime thực dùng | Ma trận release và nâng cấp dependency |

### 17.2. Mẫu báo cáo test

```text
TEST CASE: XXE-PARAM-HTTP-002
SUT: partner-xml-import-worker (implementation thật)
POLICY: A — reject DOCTYPE
PARSER: Java StAX / provider được xác minh trong runtime
FIXTURE: external parameter entity -> http://127.0.0.1:<ephemeral>/ext.dtd
POSITIVE CONTROL: XML thường parse thành công
HARNESS CONTROL: fake endpoint tự nhận HTTP probe trực tiếp
OBSERVED:
  parser rejection: yes
  fake HTTP requests caused by XML: 0
  output contains canary: no
  error response exposes system path: no
  processing budget: within configured limit
RESULT: PASS
NOTES: XInclude, XSD, XSLT tested in distinct cases
```

Đừng ghi PASS cho một test chưa chạy, bị skip, dùng mock parser, hoặc không quan sát được network. Đánh dấu **NOT RUN**, **SKIPPED**, **INCONCLUSIVE** khi phù hợp, kèm nguyên nhân và người phụ trách xử lý.

### 17.3. Khi test phát hiện external access

Một test FAIL có thể chỉ ra:

- Parser đang chấp nhận DOCTYPE/external entities.
- Một wrapper đã tạo XML parser mới không được harden.
- Validator/XSLT/XInclude có resolver riêng.
- Trusted schema/stylesheet import được nạp ngoài registry.
- Worker nền parse lại XML đã lưu với cấu hình khác.
- Provider hoặc phiên bản library làm mất tác dụng của security settings.

Hướng khắc phục là **xác định chính callsite phát sinh request/file read**, sửa policy tại parser/processor đó, thêm regression test và kiểm tra quyền/tài nguyên. Chặn riêng hostname fake test không phải bản vá XXE.

## 18. Những hiểu lầm thường gặp

- **“Parser ném exception nghĩa là không có XXE.”** Lỗi có thể do XML sai cú pháp hoặc xảy ra sau external access.
- **“Không thấy nội dung file trong HTTP response nghĩa là an toàn.”** Blind XXE có thể không trả dữ liệu nhưng vẫn đọc/tải resource.
- **“Test chỉ cần entity `&xxe;`.”** External DTD và parameter entity có đường phân giải khác.
- **“Chỉ test DOM là đủ.”** SAX/StAX, JAXB, SOAP, XSLT, XSD và worker nền có parser/processor riêng.
- **“Test một parser tự tạo đã harden chứng minh service được harden.”** Cần gọi parser thực trong production code path.
- **“StAX tạo XMLStreamReader thành công nghĩa là đã parse an toàn.”** Lazy parser cần được consume hết để kiểm tra side effects.
- **“Tắt validation là đã tắt external DTD.”** Non-validating parser vẫn có thể tải tài nguyên tùy cấu hình.
- **“`setExpandEntityReferences(false)` đủ chống XXE.”** Nó không chứng minh external resolution không xảy ra.
- **“`FEATURE_SECURE_PROCESSING` giải quyết mọi thứ.”** Cần policy DTD/entity/external access cụ thể và kiểm thử behavior.
- **“Không có HTTP callback nghĩa là parser không cố truy cập mạng.”** Firewall, proxy, sai address/port hoặc job async có thể che callback.
- **“`EntityResolver` trả null là block.”** Trên nhiều API, null có nghĩa dùng default resolution.
- **“XInclude là external entity giống DTD.”** Đây là cơ chế include độc lập, cần test processor riêng.
- **“XSD/XSLT đã an toàn vì XML parser đã chặn DTD.”** Các import/include/document URI cần access policy riêng.
- **“Đã dùng schema hợp lệ thì không cần authorization.”** XML schema validation không xác minh quyền trên record/tenant.
- **“Lỗi quá tải chỉ xảy ra với Billion Laughs.”** XML body, depth, attribute, transformer và concurrency vẫn có thể gây DoS.
- **“Test với file hệ thống thật mới đủ mạnh.”** File canary và fake endpoint là bằng chứng hợp lệ hơn, an toàn hơn và dễ tái lập.
- **“Một kết quả PASS trên máy dev có hiệu lực vĩnh viễn.”** Provider/runtime/framework version và deployment path có thể thay đổi.

## 19. Checklist review trước khi đánh dấu test XXE hoàn thành

1. Đã xác định rõ **chính sách A/B**, nguồn XML, parser/processor và mức quyền chạy của mỗi callsite chưa?
2. Test có **positive control** XML bình thường và `&amp;` để chứng minh parser hoạt động đúng không?
3. Payload DTD/entity có **well-formed** và thực sự đi đến XML parser, không bị chặn trước bởi lỗi khác không?
4. Khi chính sách cấm DTD, test có từ chối **internal DOCTYPE** lẫn external DOCTYPE không?
5. Có test external general entity, external parameter entity và external DTD như **những trường hợp riêng** không?
6. Có file canary riêng, token giả, và quan sát kết quả/side effect mà không cần truy cập dữ liệu nhạy cảm thật không?
7. Có fake HTTP endpoint chỉ ở loopback, request counter, harness self-test và đồng bộ lifecycle của job không?
8. Có phân biệt “không lộ output” với “không file/network access”; có audit/resolver/network telemetry khi cần không?
9. Có chạy payload qua **DOM, SAX, StAX** được sử dụng thật trong production, bao gồm việc consume lazy events không?
10. Có test XSLT include/import/`document()`, XSD include/import/`schemaLocation` và XInclude processor không?
11. Có kiểm tra JAXB/SOAP/XML-to-JSON/wrapper và job nền không tự mở lại external resolution không?
12. Khi đổi parser provider hoặc một setting bắt buộc không được hỗ trợ, hệ thống có **fail closed** không?
13. Có byte/depth/node/entity expansion/CPU/RAM/deadline/concurrency limits và test vừa dưới/vừa trên ngưỡng không?
14. Có phân quyền user/tenant trên dữ liệu sau parse, không nhầm schema validation với authorization không?
15. Error message, logs, traces và telemetry có tránh leak file path, canary, raw XML hoặc secret không cần thiết không?
16. Test có chạy trên stack/runtime thật của CI/release, với provider versions được ghi nhận để tái kiểm tra không?
17. Test skip/inconclusive có được báo đúng trạng thái, không tự động biến thành PASS không?
18. Khi phát hiện FAIL, đã xác định đúng callsite và bổ sung regression case thay vì chỉ blacklist URL test chưa?

**Nguyên tắc cốt lõi:** **kiểm thử XXE phải chứng minh XML không thể ra lệnh cho parser truy xuất tài nguyên ngoài**. Dùng XML hợp lệ làm đối chứng, tài liệu có DTD/entities làm input thử, file canary và HTTP loopback fake làm bề mặt quan sát, rồi xác nhận **không đọc file, không gửi request, không mở rộng entity ngoài chính sách và không vượt resource budget**. Kiểm tra từng parser/processor thực tế, gồm cả đường xử lý bất đồng bộ, và duy trì bộ regression test sau mỗi lần thay runtime, provider hoặc dependency.
