# Đã harden parser: checklist production trước khi nhận dữ liệu không tin cậy

## 1. “Đã harden parser” nghĩa là gì?

**Parser hardening** là quá trình cấu hình, giới hạn, cô lập và kiểm thử bộ phân tích dữ liệu để dữ liệu **không đáng tin cậy** không thể tùy tiện được diễn giải thành **lệnh, cú pháp có đặc quyền, truy cập tài nguyên ngoài ý định hoặc khối lượng xử lý không kiểm soát**. Đây là một mục cần kiểm chứng cụ thể trong **Checklist production** của module **Injection Prevention**.

Parser ở đây không chỉ là `JSON.parse`. Trong ứng dụng thực tế, cùng một request có thể đi qua nhiều parser:

```text
HTTP framing → Content-Encoding → UTF-8 → JSON → domain schema
  → search filter compiler → SQL parser → HTML output renderer
```

Nếu bất kỳ bước nào diễn giải dữ liệu từ người dùng như **grammar/authority** ngoài contract, hệ thống vẫn có nguy cơ injection mặc dù một parser trước đó được cấu hình chặt chẽ.

### Tiêu chuẩn xác nhận hoàn thành

Không đánh dấu **ĐÃ HARDEN** chỉ vì “đã bật thư viện parser an toàn” hoặc “test hợp lệ chạy qua”. Ít nhất cần có bằng chứng cho các điều kiện sau:

1. **Inventory đầy đủ:** xác định parser/decoder/renderer thực tế được gọi trong các đường dữ liệu production.
2. **Format và feature policy:** chỉ bật những tính năng cú pháp/phân giải thực sự cần; vô hiệu hóa external references, object constructors hoặc scripting không cần thiết.
3. **Tài nguyên có giới hạn:** kiểm soát bytes trước/sau decode, độ sâu, số nodes/items, thời gian, CPU, RAM, disk và concurrency.
4. **Grammar vs data được tách:** query values được bind, template source do code quản lý, output encoding theo sink, tool actions cần authorization.
5. **Lỗi fail-safe:** dữ liệu sai format/vi phạm quota bị reject và cleanup mà không gây side effect trái phép.
6. **Test ở runtime thật:** có negative test cho parser-specific attacks, positive baseline, kiểm chứng cấu hình trên phiên bản/library đang triển khai.
7. **Evidence có thể audit:** ghi parser version, chính sách, test IDs, deploy digest, owner, exception và trạng thái vận hành.

### Phân biệt ba kết luận

| Kết luận | Ý nghĩa |
| --- | --- |
| **PASS** | Đã xác nhận đúng parser/version/config và tests thuộc phạm vi yêu cầu |
| **FAIL** | Có lỗ hổng cấu hình, test lỗi hoặc đường xử lý cho phép bypass |
| **NOT ASSESSED / INCONCLUSIVE** | Chưa đủ evidence, parse layer bị bỏ sót hoặc không kiểm chứng được side effects |

**Không được biến trạng thái NOT ASSESSED thành PASS.** “Không tìm thấy lỗi” khi chưa kiểm chứng bề mặt parser không phải bảo đảm an toàn.

## 2. Mục tiêu bài học

Sau bài này, bạn có thể:

- Xây **parser inventory và trust-boundary map** cho service, worker, file processor và agent.
- Xác định các cấu hình rủi ro trong **JSON, XML, YAML, HTML/Markdown, template, URL, multipart, archive, media, serialized objects và query DSL**.
- Phân biệt **parser correctness**, **injection prevention**, **authorization** và **resource-exhaustion controls**.
- Thiết kế giới hạn **trước khi parse**, **trong lúc parse**, **sau canonicalization** và **trong downstream execution**.
- Tạo **production acceptance criteria**, test matrix, signed-off evidence và quy trình vận hành khi phát hiện bypass.
- Viết một số ví dụ code an toàn nhưng hiểu rõ **giới hạn và điều kiện áp dụng** của từng framework.
- Rà soát các đường **second-order parsing** từ DB/queue/cache/LLM tool result, không chỉ HTTP request.

## 3. Trust boundaries: mỗi lần diễn giải là một ranh giới mới

```mermaid
flowchart TD
    A["Untrusted input: HTTP / file / queue / web / tool"] --> B["Transport & encoded-byte policy"]
    B --> C["Bounded decoding / decompression / normalization"]
    C --> D["Restricted parser: grammar, depth, nodes, references"]
    D --> E["Typed domain schema and semantic validation"]
    E --> F["Authenticated identity + resource authorization"]
    F --> G{"Downstream interpreter?"}
    G -->|"SQL / NoSQL / LDAP / XPath"| H["Bound values + allowlisted structure"]
    G -->|"HTML / template / Markdown"| I["Trusted template + context-safe output"]
    G -->|"OS / files / tools"| J["Fixed operations + arguments + sandbox"]
    G -->|"LLM agent"| K["Data provenance + authorized tool broker"]
    H --> L["Bounded execution and outputs"]
    I --> L
    J --> L
    K --> L
    D -.-> M["Audit: parser config, denials, coverage"]
    L -.-> M
```

Một file JSON hợp lệ có thể chứa field `sql`, `template` hoặc `path`. JSON parser chỉ xác nhận **cú pháp JSON**, không xác nhận field đó được phép trở thành SQL code, template source hay đường dẫn filesystem.

### Ví dụ xuyên nhiều parser

Một khách hàng upload file CSV để lập báo cáo:

```text
multipart parser
  → file size/part count validation
  → CSV parser and text encoding
  → row/column schema
  → report filter builder
  → parameterized SQL
  → HTML/CSV export
```

Nếu CSV chứa một chuỗi giống công thức spreadsheet, chính sách CSV output phải tránh **formula injection** khi mở file; nếu một cell trở thành raw SQL fragment, phải sửa ở query compiler. **Một parser CSV cấu hình đúng không xử lý thay những nguy cơ downstream đó.**

## 4. Inventory: tìm đúng parser đang chạy, không chỉ package manifest

Một checklist production bắt đầu với **data-flow inventory**. Cần biết không chỉ library nào được cài, mà **API nào thực sự được sử dụng, với tùy chọn gì, trên dữ liệu nào và ở container/job nào**.

| Bề mặt | Parser/decoder cần truy | Ví dụ nguồn | Risk cần xem |
| --- | --- | --- | --- |
| HTTP | Protocol parser, URL/query/header, body, form | Client/API | Malformed framing, request smuggling, oversized metadata |
| JSON | JSON decoder, schema validator, nested objects | API/webhook/queue | Duplicate keys, depth, huge values, unsafe object merge |
| XML/XPath | XML parser, entity resolver, XPath compiler | SAML/feeds/office docs | XXE, entity expansion, XPath injection |
| YAML | Loader, tag constructors, alias resolver | Config/import | Object creation, alias expansion, deep graphs |
| Template | Template compiler, filters, helper registration | Email/report/server rendering | SSTI, raw HTML, arbitrary template source |
| HTML/Markdown | HTML parser, sanitizer, renderer | CMS/comments | XSS, unsafe URL schemes, raw HTML |
| CSV/spreadsheet | Delimiter/quote/formula parser | Bulk import/export | Row/column DoS, formula injection |
| Multipart | Form parser, temporary file writer | Uploads | File-count/disk abuse, unsafe filenames |
| Archive | ZIP/TAR/7z unpacker | Packages/documents | Decompression bomb, path traversal, symlinks |
| Image/PDF/media | Format decoders, OCR, converters | User files | Decompression, huge dimensions, subprocess/network |
| Serialization | Java/.NET/Python/native object loaders | Cache/queue/RPC | Untrusted object construction and gadgets |
| Query DSL | SQL/NoSQL/LDAP/XPath/search/GraphQL | Search/filter operations | Data turned into grammar, query-cost abuse |
| LLM/tool | Context assembler, tool argument parser | RAG, external content | Prompt injection, tool schema/authorization bypass |

### Tài liệu hóa mỗi parser instance

```yaml
# Inventory fixture, không phải cấu hình production thực.
parserId: invoice-import-xml
owner: billing-platform
runtime: import-worker
entrypoint: queue.invoice.imported
library: "approved XML parser / version pinned"
inputTrust: USER_ORIGINATED
contentType: application/xml
allowedFeatures: [elements, attributes, plain_text]
forbiddenFeatures: [external_entities, external_dtd, xinclude]
budgets:
  inputBytes: bounded
  maxDepth: bounded
  maxNodes: bounded
  cpuTime: bounded
  tempDisk: bounded
evidence:
  - parser-config-test-id
  - malformed-document-test-id
  - no-network-access-test-id
status: NOT_ASSESSED
```

**“approved XML parser” không phải bằng chứng.** Bản ghi thật phải có library/version chính xác, config flags, runtime/OS, test results và owner được truy vết.

## 5. Định nghĩa phạm vi: parser nào được phép hiểu grammar gì?

Từng endpoint nên chọn **một format hợp lệ** và chỉ bật tính năng cần thiết:

- JSON API thông thường **không cần** JSON5 comments, trailing commas, executable expressions, polymorphic object classes hoặc arbitrary type tags.
- XML dùng cho dữ liệu nghiệp vụ thường **không cần** DTD, external entity resolution, XInclude hoặc đọc local files.
- YAML import từ user thường **không cần** arbitrary object constructors, Python classes hoặc custom tags.
- HTML comments từ user **không cần** scripts, event handlers, dangerous URLs hoặc iframe privileges.
- Markdown renderer **không cần** arbitrary HTML passthrough nếu sản phẩm chỉ muốn formatting văn bản.
- Template engine dùng cho email **không cần** user được biên dịch template source với helpers truy cập filesystem/process.
- Search box “tìm từ khóa” **không cần** full query language tùy ý.
- JSON body phục vụ MongoDB **không cần** client quyết định operator tree.

### Strict parsing và backward compatibility

Một parser strict có thể từ chối payload mà client cũ từng gửi (duplicate keys, unknown fields, alternate encodings). Đây là lý do cần **contract versioning, telemetry, shadow tests và migration**. Không vì sợ tương thích mà mặc định bật toàn bộ optional syntax.

### Dữ liệu và instruction trong LLM

RAG document có thể chứa text trông như policy; parser Markdown/OCR có thể trích ra chính xác text đó. Nhưng nó vẫn là **source data**, không phải system/developer instruction. Harden parser giúp giới hạn size/format và giữ provenance; **tool authorization** phải thực thi độc lập tại executor.

## 6. Ngân sách theo tầng: không chỉ một `maxBodySize`

Một input nhỏ có thể mở rộng rất lớn khi **giải nén, giải mã, dựng object graph hoặc thực thi query**.

| Stage | Đại lượng bắt buộc xem | Ví dụ bypass khi thiếu |
| --- | --- | --- |
| Transport | Header/request-target/encoded body bytes, read deadline | Slow requests, huge headers, chunked body |
| Decompression | Uncompressed bytes, ratio, CPU/time, nesting | Small gzip/ZIP mở rộng thành dữ liệu lớn |
| Text decode | Charset, raw/normalized bytes, code points | Unicode interpretation mismatch |
| Parser | Nesting depth, total nodes/keys/items, string/token length | Deep JSON/XML/YAML, recursion/allocations |
| Schema | Field count, array lengths, type/range, unknown fields | Huge filters, operator object injection |
| Query/interpreter | Operation/field allowlist, complexity, rows, time | SQL/GraphQL/regex/LLM tool fan-out |
| Output | Bytes, HTML/CSV/URL encoding, object projection | Large response, output injection |
| Runtime | Memory, CPU, temp disk, subprocess, concurrency | DoS bằng nhiều requests nhỏ |

### Chọn đơn vị rõ ràng

**MiB** là 1.048.576 bytes, khác **MB** là 1.000.000 bytes. Unicode `String.length` trong JavaScript/Java thường đếm UTF-16 code units; Python `len(str)` thường đếm Unicode code points; `Buffer.byteLength`/`len(bytes)` đếm bytes.

Giới hạn phải có **đơn vị, tầng enforce và test boundary tại \(L-1\), \(L\), \(L+1\)**. Đừng công bố “tối đa 1 MB” mà code, proxy và docs hiểu khác nhau.

### Một limit vector minh họa

```yaml
operation: user-profile-update
transport:
  maxBodyBytes: 65536
  acceptedContentTypes: [application/json]
  acceptedEncodings: [identity]
parser:
  maxDepth: 12
  maxFields: 40
  maxStringCodePoints: 512
  rejectDuplicateObjectKeys: true
domain:
  rejectUnknownFields: true
  maxTagItems: 20
execution:
  maxDbDurationMs: 2000
  maxResponseBytes: 131072
```

Đây là **policy fixture**, không phải ngưỡng chuẩn cho mọi API. Chọn values bằng đo tải hợp lệ, resource budgets, threat model và test ở runtime cụ thể.

## 7. Kiểm tra trước khi parser tạo object graph

Một anti-pattern:

```python
# ANTI-PATTERN: đọc/parse toàn bộ rồi mới kiểm kích thước.
obj = json.loads(request.get_data())
if len(obj) > 100:
    raise ValueError("TOO_MANY_FIELDS")
```

Lỗi ở đây không chỉ là thiếu check; **memory và CPU đã bị tiêu thụ trước khi validator chạy**. Với upload/media/archives lớn hoặc JSON lồng sâu, điều đó có thể tạo DoS.

### Thứ tự phòng vệ

1. HTTP/proxy áp bytes và time budgets, không chỉ tin `Content-Length`.
2. Application hoặc framework giới hạn **actual streamed bytes** trước khi gom input.
3. Nếu decompression được hỗ trợ, giới hạn output bytes **trong lúc giải nén**, không sau đó.
4. Parser áp depth/token/string/item budgets **khi parse** nếu library có khả năng.
5. Schema validator kiểm allowed fields/types/values sau parse.
6. Interpreter downstream áp permissions, complexity và execution limits.

### Không mọi thư viện đều hỗ trợ mọi quota

Nếu JSON parser chỉ có maximum depth mặc định nhưng không giới hạn node count, không tự ghi “đã harden đầy đủ”. Có thể cần streaming parser, parser configuration khác hoặc cô lập worker và tổng byte cap nhỏ hơn; ghi rõ **coverage gap**.

## 8. Canonicalization: kiểm đúng representation sẽ được dùng

Một request có thể được **percent-decode, JSON-unescape, Base64-decode, HTML-entity decode, Unicode-normalize hoặc decompress**. Nếu validator kiểm tra biểu diễn A nhưng downstream parser nhận biểu diễn B, cả **limit và allowlist** có thể bị bypass.

### Các câu hỏi bắt buộc

- Byte cap kiểm trước hay sau decompression?
- Một field URL đã percent-decode ở gateway chưa? Application có decode lần hai?
- Unicode normalization (`NFC`/`NFKC`) và case folding áp ở đâu, có nhất quán với resource lookup/authorization không?
- Raw data và normalized data có thuộc cùng một format/character set không?
- Base64 payload có **decoded-byte cap** hay chỉ có string-length cap?
- Một field chứa escaped markup có được decode thêm trước khi đưa vào HTML renderer không?

### Kiểm soát thứ tự

```text
raw bytes (byte budget)
  → supported encoding/decoding (per-transform output cap)
  → canonical representation (type/grammar validation)
  → resource authorization
  → downstream use without surprise re-decoding
```

**Không** áp quy tắc “decode cho đến khi không còn escapes” nếu contract chỉ cho phép một lần decode. Số lần, thứ tự và phép chuyển đổi phải xác định. Với identifiers/paths, authorization và filesystem/query consumer phải hiểu **cùng normalized identity**.

## 9. Strict schema: parser hợp lệ không đồng nghĩa business hợp lệ

Một JSON document có cú pháp hợp lệ vẫn có thể:

- Chứa trường `role`, `isAdmin` hoặc `tenantId` mà người dùng không được sửa.
- Dùng object ở vị trí chỉ cho phép string; NoSQL backend có thể hiểu object là **query operator**.
- Có arrays dài, nested structures hoặc numeric literals ngoài range.
- Có duplicate keys làm các lớp parser hiểu khác nhau.
- Có unknown enum/field dẫn đến default behavior trái ý định.

### Cần xác định theo từng API

1. **Required fields** và kiểu dữ liệu của chúng.
2. **Unknown fields** bị reject hay ignore có lý do.
3. **Duplicate object keys** bị reject nếu cần một nghĩa duy nhất.
4. Arrays: max items, type từng item và duplicate semantics.
5. Strings: bytes/code points, supported Unicode, normalization và allowed patterns.
6. Numbers: integer/decimal, upper/lower bounds, overflow, finite values và precision.
7. Objects: max nested depth, allowed relationships và resource authorization.
8. Versioning: schema cũ có được chuyển đổi trước khi validate hay không?

### Schema validation không tự bảo vệ parser-time DoS

Nếu framework đã deserialise một JSON 100 MB thành graph rồi mới chạy validator, code kiểm `maxItems=20` **chưa chặn được cấp phát ban đầu**. Dùng ingress caps, parser-level constraints và quota đồng thời.

## 10. JSON: duplicate keys, số đặc biệt, độ sâu và unknown fields

JSON có thể được parse khác nhau giữa clients, gateways, validators và runtime code khi có **duplicate object member names**. Một số libraries lấy giá trị cuối, một số giữ giá trị đầu, một số có tùy chọn reject. Đây là bề mặt **parser differential**.

### Ví dụ dữ liệu mơ hồ

```json
{
  "status": "OPEN",
  "status": "PAID"
}
```

Một thành phần kiểm `status=OPEN`, thành phần sau dùng `PAID` có thể dẫn đến khác biệt business decision. **Không dựa vào duplicate-key precedence mặc định** khi dữ liệu được dùng cho authorization hoặc business validation.

### Những yêu cầu thiết thực

| Bề mặt JSON | Chính sách |
| --- | --- |
| Unknown keys | Reject hoặc explicit ignore theo contract; không mass assignment |
| Duplicate keys | Reject cho security-sensitive documents |
| Numeric values | Reject non-finite, quá precision/range, ambiguous coercions |
| Depth/size | Hard limits trước/trong parse |
| Null/missing/false/0 | Phân biệt đúng, không dùng falsy fallback lẫn lộn |
| Parser features | Tắt comments/trailing commas nếu không thuộc API contract |
| Error reporting | Không echo raw JSON hoặc full stack |

### Không nhầm JSON parser với NoSQL security

`JSON.parse` chỉ biến text thành object. Nếu sau đó ứng dụng gọi `collection.find(req.body.filter)`, client vẫn có thể kiểm soát query operators. **Harden query builder** cần strict schema + server-owned structure, không chỉ JSON parser.

## 11. Python: JSON parsing có kiểm soát, từ chối duplicate keys

Ví dụ dưới là một **ứng dụng nhỏ nhận JSON**, không phải streaming parser toàn năng. Nó giới hạn raw bytes trước khi `json.loads` và reject duplicate keys, non-finite numbers, unknown fields và sai kiểu.

```python
import json

MAX_BODY_BYTES = 64 * 1024
ALLOWED_FIELDS = frozenset({"email", "pageSize"})

class InvalidInput(ValueError):
    pass

def no_duplicate_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise InvalidInput("DUPLICATE_JSON_KEY")
        result[key] = value
    return result

def reject_nonfinite(value):
    raise InvalidInput("NONFINITE_NUMBER")

def parse_search_request(body: bytes) -> dict:
    if not isinstance(body, bytes) or len(body) > MAX_BODY_BYTES:
        raise InvalidInput("BODY_TOO_LARGE")

    try:
        data = json.loads(
            body,
            object_pairs_hook=no_duplicate_keys,
            parse_constant=reject_nonfinite,
        )
    except (UnicodeDecodeError, json.JSONDecodeError, RecursionError):
        raise InvalidInput("INVALID_JSON") from None

    if not isinstance(data, dict):
        raise InvalidInput("OBJECT_REQUIRED")
    if set(data) - ALLOWED_FIELDS:
        raise InvalidInput("UNKNOWN_FIELD")
    email = data.get("email")
    page = data.get("pageSize")
    if not isinstance(email, str) or not 1 <= len(email) <= 320:
        raise InvalidInput("INVALID_EMAIL")
    if type(page) is not int or not 1 <= page <= 100:
        raise InvalidInput("INVALID_PAGE_SIZE")
    return {"email": email, "pageSize": page}
```

### Những điều code chưa bảo đảm

- Không có **parser-level max depth/node count** tùy chỉnh; `json.loads` có thể cấp phát trước khi schema validation. Body cap nhỏ làm giảm rủi ro nhưng không chứng minh upper bound mọi trường hợp.
- `parse_constant` chặn các literals nonstandard như `NaN`/`Infinity`; các numeric forms khác còn phụ thuộc Python JSON parser và kiểu `float`/`int`.
- Không có Unicode canonicalization, grapheme checks, forbidden controls hoặc normalization policy cho email.
- Không có HTTP header/connection limits, authentication, DB binding hay tenant authorization.
- Khi parse Unicode JSON không hợp lệ theo business contract, phải dùng schema/decoder riêng để loại bỏ; không đồng nhất Unicode parsing với email validation.

### Kết luận cho checklist

Ghi **PASS** cho **đúng những controls đã test**, ví dụ duplicate key rejection và bound body bytes. Depth/node limits còn là **NOT ASSESSED** nếu không có bằng chứng parser-level.

## 12. Jackson: hạn chế streaming constraints trước databinding

Với ứng dụng Java, **Jackson** có streaming API và các tùy chọn cấu hình tùy phiên bản. Ví dụ minh họa sau dành cho **Jackson core/databind phiên bản tương thích hỗ trợ `StreamReadConstraints`**; cần xác minh API và dependency versions khi tích hợp.

```java
import com.fasterxml.jackson.core.JsonFactory;
import com.fasterxml.jackson.core.StreamReadConstraints;
import com.fasterxml.jackson.core.StreamReadFeature;
import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.ObjectMapper;

public final class RestrictedJson {
    public static ObjectMapper mapper() {
        StreamReadConstraints limits = StreamReadConstraints.builder()
            .maxNestingDepth(32)
            .maxStringLength(8192)
            .maxNumberLength(100)
            .build();

        JsonFactory factory = JsonFactory.builder()
            .streamReadConstraints(limits)
            .enable(StreamReadFeature.STRICT_DUPLICATE_DETECTION)
            .build();

        ObjectMapper mapper = new ObjectMapper(factory);
        mapper.configure(
            DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES, true
        );
        return mapper;
    }
}
```

### Điều cần kiểm tra trên phiên bản thật

1. `maxNestingDepth`, `maxStringLength`, `maxNumberLength` đã được runtime factory thực sự dùng chưa?
2. `STRICT_DUPLICATE_DETECTION` hoạt động với request media type và JSON parser path thực tế chưa?
3. Class DTO có strict types, field allowlist và no dangerous default typing/polymorphic loading không?
4. HTTP body bytes bị chặn **trước khi Jackson nhận stream** chưa?
5. Có aggregate array/node count limit ở đâu? Các controls trong snippet **không tự có** giới hạn total nodes.
6. Error mapper có trả thông tin gọn, không echo raw request hoặc private class names không?

**Không bật permissive typing/deserialization features để “tương thích mọi payload”.** Nếu business cần polymorphism, dùng **closed subtype registry** và typed DTO/schema. Không lấy tên Java class từ user để khởi tạo arbitrary classes.

## 13. XML: cấm external entity/DTD và kiểm soát entity expansion

XML parsers có thể hỗ trợ **DTD, general/parameter entities, external resource fetching và XInclude**. Khi không cần, những tính năng này phải **bị tắt ở chính parser**. Nếu không, XML không đáng tin cậy có thể dẫn đến **XXE**, đọc local files, SSRF hoặc resource-exhaustion qua entity expansion.

### Yêu cầu production

- Vô hiệu hóa DTD/DOCTYPE khi không thuộc contract.
- Không resolve external entities, external DTD/schema/network references.
- Tắt XInclude nếu không dùng.
- Không tự tải remote schemas trong quá trình validation.
- Giới hạn raw/expanded bytes, depth, nodes, attributes, CPU/time.
- Test file/network side effects với **fake resources và sandbox**, không đọc tài liệu production.
- Với XML signatures (SAML, tài liệu ký), tránh chọn node bằng XPath thiếu bảo vệ; cần validate **đúng signed content** và binding identities theo protocol.

### XXE và XPath injection là hai ranh giới khác nhau

**XXE:** XML parser resolve entities/resources ngoài dự kiến.

**XPath injection:** application nối user data thành XPath expression source.

Tắt external entities không tự ngăn XPath injection; dùng **XPath variable binding** hoặc expression builder cho values.

## 14. Java JAXP: ví dụ XML parser fail-closed khi thiếu tính năng bảo vệ

```java
import java.io.ByteArrayInputStream;
import javax.xml.XMLConstants;
import javax.xml.parsers.DocumentBuilderFactory;
import org.w3c.dom.Document;

public final class RestrictedXml {
    static Document parse(byte[] xml) throws Exception {
        final int MAX_BYTES = 64 * 1024;
        if (xml.length > MAX_BYTES) {
            throw new IllegalArgumentException("XML_TOO_LARGE");
        }

        DocumentBuilderFactory factory =
            DocumentBuilderFactory.newInstance();
        factory.setNamespaceAware(true);
        factory.setValidating(false);
        factory.setFeature(
            "http://apache.org/xml/features/disallow-doctype-decl", true
        );
        factory.setFeature(XMLConstants.FEATURE_SECURE_PROCESSING, true);
        factory.setFeature(
            "http://xml.org/sax/features/external-general-entities", false
        );
        factory.setFeature(
            "http://xml.org/sax/features/external-parameter-entities", false
        );
        factory.setFeature(
            "http://apache.org/xml/features/nonvalidating/load-external-dtd",
            false
        );
        factory.setXIncludeAware(false);
        factory.setExpandEntityReferences(false);
        factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_DTD, "");
        factory.setAttribute(XMLConstants.ACCESS_EXTERNAL_SCHEMA, "");

        // Không catch-and-ignore UnsupportedOperationException/
        // ParserConfigurationException: fail closed và alert.
        return factory.newDocumentBuilder().parse(
            new ByteArrayInputStream(xml)
        );
    }
}
```

**Các feature URIs trên có phần implementation-specific.** Trên JAXP provider khác, unsupported feature có thể gây exception; **không được nuốt exception rồi tiếp tục parse** với defaults không rõ. Verify trên JDK/parser provider/version đang chạy. Đoạn code chưa đặt max XML depth/attributes/nodes/CPU time và chỉ nhận byte array nhỏ đã được upper layer giới hạn; với tài liệu lớn, cần streaming parser và quotas bổ sung.

### Không tự fetch XSD từ URL của user

Nếu business cần XML schema validation, dùng **preapproved local schema catalog**, offline resolver và có thể kiểm chứng schema identity. Một URL từ XML document không phải permission để parser fetch Internet/internal metadata service.

## 15. Python với `defusedxml`: giảm rủi ro XML entity resolution

Python standard library có các XML APIs; đối với XML không đáng tin, nên cân nhắc thư viện có chính sách an toàn như `defusedxml` theo **phiên bản đang sử dụng**.

```python
from defusedxml.ElementTree import fromstring

MAX_XML_BYTES = 64 * 1024

def parse_invoice_xml(raw: bytes):
    if not isinstance(raw, bytes) or len(raw) > MAX_XML_BYTES:
        raise ValueError("INVALID_XML_BYTES")

    # Bật rõ chính sách không cho DTD/entities/external entities.
    document = fromstring(
        raw,
        forbid_dtd=True,
        forbid_entities=True,
        forbid_external=True,
    )
    if document.tag != "invoice":
        raise ValueError("UNEXPECTED_XML_ROOT")
    return document
```

### Lưu ý scope

- `defusedxml` giúp giảm nhóm rủi ro entity/DTD nhưng **không tự đặt** all-purpose max depth, node/attribute count, CPU/memory limits hoặc schema/domain validation.
- Cần test parser path thực trên production: một thư viện phụ trợ có thể dùng XML parser khác, bỏ qua wrapper này.
- Kiểm tra nested text, số items và tài nguyên sau parse; trường hợp định dạng phức tạp cần process isolation.
- Nguồn lXML/JAXP và XML libraries khác phải cấu hình theo **API riêng**, không giả định “đã import defusedxml ở đâu đó” thì cả chương trình an toàn.

## 16. XPath/XQuery: không nối user text thành expression source

Một ứng dụng XML dùng XPath để tìm node. Nếu nối text từ request vào XPath source, một giá trị có dấu nháy có thể thay đổi cách parser diễn giải expression.

```python
# ANTI-PATTERN: untrusted email đi thẳng vào XPath source.
path = "//user[email='" + email + "']"
users = tree.xpath(path)
```

### Bind XPath values khi library hỗ trợ

```python
# Ví dụ lxml XPath variable binding.
def find_user_nodes(tree, email: str):
    if not isinstance(email, str) or len(email) > 320:
        raise ValueError("INVALID_EMAIL")
    return tree.xpath(
        "//user[email=$targetEmail]",
        targetEmail=email,
    )
```

**Hạn chế:** Đây là ví dụ riêng của lxml XPath API. Nếu user cần chọn tên node/attribute hoặc cả XPath expression, dùng **allowlist/typed expression builder**, không kỳ vọng variable binding cho identifiers. Cần test với document và namespaces thật.

### Checklist riêng

1. XML parser đã không fetch external entities/DTDs.
2. XPath expressions do code sở hữu, values bind qua API.
3. Dynamic paths/names chỉ chọn từ allowlist.
4. Số nodes, document size, evaluation deadline và result scope có limits.
5. Không dùng raw XPath evaluation để “kiểm tra quyền” thay authorization.

## 17. YAML: safe loader chưa đủ nếu aliases hoặc graph quá phức tạp

YAML cho phép cấu trúc **mapping, sequences, anchors/aliases** và có thể hỗ trợ custom tags/types. Một loader tùy tiện khởi tạo objects có thể dẫn đến **unsafe deserialization**; còn alias/depth expansion có thể gây resource exhaustion.

### Hai lỗi khác nhau

**Unsafe constructors:** input quyết định class/object/function được tạo hoặc thực thi.

**Graph complexity abuse:** aliases/anchors, nested mappings hoặc số nodes lớn tiêu tốn CPU/RAM ngay cả với các scalar types “an toàn”.

### Python: parse bằng SafeLoader và kiểm schema

```python
import yaml

MAX_CONFIG_BYTES = 16 * 1024
ALLOWED_KEYS = {"name", "enabled", "maxRetries"}

def parse_user_yaml(raw: bytes) -> dict:
    if not isinstance(raw, bytes) or len(raw) > MAX_CONFIG_BYTES:
        raise ValueError("CONFIG_TOO_LARGE")
    try:
        result = yaml.safe_load(raw)
    except yaml.YAMLError:
        raise ValueError("INVALID_YAML") from None

    if not isinstance(result, dict) or set(result) - ALLOWED_KEYS:
        raise ValueError("INVALID_SCHEMA")
    if not isinstance(result.get("name"), str):
        raise ValueError("INVALID_NAME")
    if type(result.get("enabled")) is not bool:
        raise ValueError("INVALID_ENABLED")
    retries = result.get("maxRetries")
    if type(retries) is not int or not 0 <= retries <= 5:
        raise ValueError("INVALID_RETRIES")
    return result
```

### Vì sao đây chỉ là lớp cơ bản?

- `yaml.safe_load` hạn chế unsafe Python object constructors, nhưng **không cam kết** max aliases, depth, total nodes, repeated references hoặc time/memory quotas theo business policy.
- Schema validation diễn ra **sau parse**; input phức tạp có thể tiêu thụ tài nguyên trước khi code kiểm.
- YAML implicit typing và duplicate mapping keys có thể khác giữa implementations/versions.
- Một YAML dùng để cấu hình **truy cập file, plugin, query** vẫn cần domain authorization và allowlist.

**Production acceptance:** chọn parser có quota/tags/alias controls phù hợp hoặc cô lập parser trong worker có memory/time limits; test **đúng implementation**. Không gắn PASS chỉ vì tên API có chữ `safe`.

## 18. TOML, INI, ENV và custom configuration formats

Các định dạng cấu hình tưởng như đơn giản vẫn có **include/import, interpolation, environment variable expansion, duplicate keys, section overrides, escape sequences hoặc path resolution**.

### Kiểm tra trước khi đưa vào production

- Client hoặc tenant có thể sửa config này không?
- Parser có hỗ trợ `include`, remote references hoặc custom directives không?
- Duplicate keys được ưu tiên thế nào giữa parser, merge layer và application?
- Environment expansion có vô tình đọc secrets/host vars không?
- Path values có được resolve/canonicalize và kiểm quyền trong sandbox không?
- Config có thể bật debug mode, extension/plugin loading hoặc dynamic SQL/command không?
- Có đặt cap bytes, số sections/keys, nesting/interpolation depth và total evaluation time không?

### Không biến config thành command

```text
user settings file
  → config parser
  → validated enum & typed values
  → trusted application switch
```

Tránh kiểu `config["shellCommand"]` được chạy trực tiếp hoặc `config["query"]` thành raw SQL. **Parser chỉ đọc format**; quyền và ý nghĩa của dữ liệu vẫn phải được xác minh.

## 19. CSV/spreadsheet: parse đúng record, không đưa cell vào công thức

CSV có thể chứa **quoted fields, embedded newlines, các dấu phân cách và nhiều dòng/cột**. Parser cần:

1. Chỉ định encoding/charset theo contract.
2. Hạn chế tổng bytes, số rows, columns, cell length và max header length.
3. Dùng CSV parser chuẩn, không `split(",")` khi fields có quoted commas.
4. Chặn/triage malformed rows theo policy; không silently shift columns.
5. Reject duplicate/unknown headers nếu chúng làm schema mơ hồ.
6. Bind cell values khi đưa vào DB, không ghép CSV text vào SQL.
7. Khi export cho spreadsheet, xử lý **formula injection** theo chương trình/consumer thực.

### CSV injection không được giải quyết bằng dấu nháy CSV

CSV quoting để **bảo toàn cấu trúc trường**; nó không bảo đảm spreadsheet sẽ coi nội dung cell là **plain text**. Một cell bắt đầu bằng ký tự có ý nghĩa công thức, tùy chương trình mở file, có thể được diễn giải như formula.

### Thiết kế export

```text
Trusted rows with untrusted cell data
  → column schema and type policy
  → spreadsheet-safe text cell encoding
  → valid CSV serialization
  → bounded output stream
```

Nếu tính năng chỉ xuất **plain-text CSV** mà không biết client nào mở, cần documented policy và tests trên spreadsheet targets được hỗ trợ. Không có một escaping recipe universal cho mọi phiên bản Excel/Sheets, locale và import flow.

## 20. Multipart: giới hạn tổng request, từng file và metadata

Một multipart parser có thể tạo **temporary files, memory buffers, file handles** trước khi business handler chạy. Kiểm mỗi file < 5 MiB chưa đủ nếu form chứa hàng nghìn fields hoặc files nhỏ.

### Budget vector

```yaml
# Ví dụ, không phải cấu hình parser có thật.
maxRequestBytes: 8388608
maxParts: 32
maxFileParts: 4
maxFileBytes: 5242880
maxTextFieldBytes: 4096
maxPartHeaderBytes: 1024
maxFilenameBytes: 255
maxTemporaryDiskBytes: 16777216
maxProcessingSeconds: 30
```

### Những điều kiện cần xác minh

- Giới hạn **trước khi buffer**; actual stream bytes được đếm kể cả khi không có `Content-Length`.
- Có max number of parts/fields/files và per-part metadata cap.
- Temp files được viết vào **job-scoped directory**, quota và cleanup sau reject/cancel.
- Raw filename không quyết định filesystem path/tenant storage key.
- Declared MIME/extension không được tin để chọn parser nguy hiểm hoặc bỏ validation.
- Không publish file trước khi upload complete, scan và authorization.
- Upload session/resumable chunks phải có **cumulative bytes cap** và expiry.

### Lỗi dễ bị bỏ sót

Một file 500 KiB có thể là một archive, PDF hoặc ảnh cần bộ xử lý tốn nhiều tài nguyên. **Multipart size PASS không đồng nghĩa file format parser PASS.**

## 21. URL, HTTP headers, paths và canonicalization

URL parsing thường liên quan **schemes, hostnames, percent-encoding, Unicode domains, redirects và relative URLs**. Một parser library có thể tách URL đúng cú pháp nhưng không tự xác nhận destination được phép.

### URL policy cho outbound fetch

1. Chỉ cho phép schemes/phương thức đã định, thường `https` nếu phù hợp.
2. Parse URL bằng library chuẩn rồi validate **canonical host/port/path**.
3. Không tin raw string prefix kiểu `startsWith("https://trusted.example")` để xác định origin.
4. Nếu fetch user-provided URL, kiểm **DNS resolution/addresses, redirects và egress network policy** theo threat model SSRF.
5. Không cho credentials trong URL hoặc sensitive query params đi vào logs.
6. Với OAuth callbacks/redirect targets, dùng exact allowlist/registration policy và state/callback binding.
7. Limit URL length, redirect hops, response bytes và total fetch time.

### HTTP framing và request smuggling

**Không tự parse mâu thuẫn `Content-Length`/`Transfer-Encoding`** bằng custom regex ở application. Dùng HTTP stacks đã cập nhật và bảo đảm **proxy/gateway/app thống nhất** framing/normalization để tránh desynchronization. Test với staging ingress thực và version chính xác.

### Path parsing

Một path như `foo/../bar` có thể được normalize khác nhau ở gateway, app và filesystem. Phải:

- Decode theo contract, không double-decode.
- Resolve paths **sau khi xác định trusted base directory** và chặn traversal/symlink escapes.
- Không dùng path/user filename để chọn template, command hoặc DB table tùy ý.
- Dùng storage keys do server tạo thay vì raw client paths.

**Size limit không chống path traversal hoặc SSRF.** Nó chỉ giảm tài nguyên bị tiêu thụ.

## 22. HTML: parser, sanitizer và output sink là ba việc khác nhau

HTML không cần malformed để gây XSS nếu application đưa nội dung chưa tin cậy vào **active HTML/DOM**.

### Phân biệt

| Thành phần | Mục tiêu | Không tự làm được |
| --- | --- | --- |
| HTML parser | Tạo DOM/tree từ markup | Không phân quyền scripts/URLs |
| HTML sanitizer | Loại bỏ hoặc biến đổi unsafe constructs theo policy | Không tự encode mọi sink JavaScript/CSS/URL |
| Contextual output encoder | Encode giá trị khi đặt vào HTML text/attribute/JS/CSS/URL | Không biến raw HTML có chủ đích thành an toàn theo policy |
| CSP/browser policies | Giảm một số đường XSS exploitation | Không thay sanitizer và safe DOM sinks |

### Input hợp lệ về HTML vẫn không an toàn cho mọi nơi

Một chuỗi `<b>Tên người dùng</b>` có thể được render như rich text nếu sản phẩm cho phép HTML subset, nhưng không nên đưa nguyên vào:

- `innerHTML` nếu chưa sanitize đúng policy.
- HTML attribute không quote/encode.
- JavaScript source string, CSS styles hoặc URL attributes.
- Email template helper cố tình đánh dấu raw/safe.

### Checklist parser/sanitizer

- Dùng sanitizer được bảo trì, **allowlist tags/attributes/URL schemes**.
- Kiểm browser DOM sau render, không chỉ server-side text.
- Nếu sanitizer chạy rồi nội dung lại được **decode/transform** bởi downstream renderer, cần test output cuối.
- Tách **raw HTML allowed** và **plain text** thành content types/fields có policy rõ.
- Không cho untrusted content cấu hình sanitizer rules hoặc `mark_safe` flags.
- Giới hạn document size/depth, sanitize CPU/time và output size.

## 23. Markdown: renderer có thể mở thêm HTML và URL contexts

Markdown parser có thể hỗ trợ **raw HTML, autolinks, images, nested tables, plugins, custom directives và embedded media**. Một Markdown comment của user có thể được render thành DOM với liên kết ngoài, image fetch hoặc active HTML nếu plugin/config cho phép.

### Những trường cấu hình cần review

1. Raw HTML có được cho phép không? Nếu có, **sanitizer** chạy ở đâu?
2. Link URLs có bị giới hạn scheme và redirect targets không?
3. Image embedding có thể làm browser/server fetch nội dung bên ngoài không?
4. Renderer có hỗ trợ custom directive/include/file access không?
5. Có cap input bytes, nesting/AST nodes, render time và output bytes không?
6. Parser plugin nào do ai sở hữu, có cập nhật advisories không?
7. Nội dung đã render có được rehydrate bằng JavaScript gây DOM XSS không?

### Một hợp đồng an toàn hơn

Nếu sản phẩm chỉ cần **formatting**, đặt policy: “Markdown thành HTML đã sanitize, không raw HTML tùy ý, không unsafe URL schemes, không scripts, không includes.” Sau đó **test bằng browser/DOM** với examples được phép và cases bị chặn.

**Không có nghĩa Markdown phải bị cấm toàn bộ.** Cần đúng feature set và enforce ở output sink.

## 24. Template engines: data khác template source

**Server-Side Template Injection (SSTI)** xuất hiện khi user-controlled text trở thành **template source** thay vì chỉ là data truyền vào template đáng tin cậy.

### Anti-pattern

```python
# ANTI-PATTERN: user text được biên dịch như template source.
template_source = request.json["emailBody"]
return render_template_string(template_source, user=user)
```

### Thiết kế đúng hơn

```python
# Template name/path là trusted constant, data truyền riêng.
return render_template(
    "notifications/email.html",
    message=request.json["message"],
)
```

Ví dụ theo API Jinja/Flask-style; việc dùng static template không thay validation của message và **HTML contextual escaping** tại chỗ render.

### Những nguy cơ còn lại

- Autoescape không chặn SSTI nếu app vẫn compile **user template source**.
- Sandboxed template engine có thể không ngăn mọi CPU/memory DoS; cần limits/quota.
- Custom filters/functions có quyền file/network/DB làm tăng blast radius.
- Dynamic includes/extends/template path có thể gây file access ngoài phạm vi.
- `safe`/`raw` helpers có thể vô hiệu hóa HTML escaping và tạo XSS.

**Production gate:** Xác nhận template source và helper registry đến từ code/config được bảo vệ; user data chỉ là values, và output được encode/sanitize theo context cuối.

## 25. Query language parsers: SQL, NoSQL, LDAP, XPath và search DSL

Parser của database hoặc search engine **có nghĩa vụ diễn giải grammar**. Ứng dụng phải tránh trao quyền chỉnh grammar cho user khi nghiệp vụ chỉ cho phép sửa values.

| Interpreter | Anti-pattern | Control chính |
| --- | --- | --- |
| SQL | Nối email/id vào SQL source | Prepared statements/bound values |
| Dynamic identifiers | Nối `ORDER BY`/table name từ raw input | Trusted enum→identifier mapping |
| NoSQL | Đưa raw JSON object làm query operator tree | Type-checked schema + server-owned operators |
| LDAP | Ghép uid vào filter expression | Correct filter encoding/builder |
| XPath | Ghép email vào XPath literal | Variable binding/allowlisted expression |
| Full-text search | Dùng raw `query_string` cho plain-text search | Plain-text APIs hoặc restricted grammar |
| GraphQL/OData | Cho arbitrary field/depth/filters và resolver fan-out | Field authz + depth/complexity budgets |

### Không chấp nhận “đã validate JSON” thay cho query safety

`{"filter":{"$where":"..."}}` có thể là JSON hợp lệ nhưng **không phù hợp** business query schema. Không dùng `collection.find(req.body.filter)` nếu client được tự tạo operators. Dùng validated typed filters, tenant scope và limit.

### Một chuỗi đã bind vẫn có thể mang query-language syntax

Ví dụ input được bind vào tham số của một full-text search parser nhận operators. SQL binding ngăn **SQL injection**, nhưng full-text parser vẫn diễn giải **ngôn ngữ tìm kiếm**. Chọn parser/grammar phù hợp UX, áp allowlist/complexity limits; không xem một lớp binding là chống mọi loại injection.

## 26. GraphQL, OData và expression languages: ngân sách cho grammar

Một request GraphQL có thể nhỏ về bytes nhưng chứa **aliases, fragments, nested relations hoặc nhiều resolvers** gây hàng nghìn DB calls. OData hoặc custom expression language có thể cho phép operators/field paths ngoài business policy.

### Checklist cần xác minh

- Độ sâu tối đa và số fields/aliases/fragments.
- Complexity score gắn **chi phí thực tế của resolver**, không chỉ query length.
- Pagination và limit tại **mọi nested collection**.
- Schema field authorization và filtering theo principal/tenant.
- Introspection/query operations theo environment và business need.
- Batch limits, per-request resolver concurrency, timeouts và cancellation.
- Query variables được typed/bounded; GraphQL variables không thay DB parameterization trong resolvers.
- Với persisted queries, `variables` vẫn phải được xác thực và tính cost.

### Tránh parser tùy tiện dùng `eval`

Một admin search field nhận syntax `age > 20` có thể cần expression grammar. Nhưng không dùng `eval(userExpression)` trong Python/JavaScript hoặc runtime compilation bất kỳ. Dùng **restricted parser + typed AST + allowlisted operators/fields + bounded interpreter**, không có file/network/process access.

### Proof thực thi

Một query vượt depth phải bị chặn **trước resolver execution**; test assert số DB calls/worker jobs = 0. Một query hợp lệ trong budget phải vẫn trả đúng dữ liệu, tránh giải pháp “block mọi truy vấn phức tạp” phá tính năng.

## 27. Archive parser: ZIP/TAR, symlinks và decompression bombs

Archive không chỉ là “file bytes”. File ZIP 2 MiB có thể chứa **rất nhiều entries** hoặc tổng nội dung sau giải nén lớn, có **symlinks, hardlinks, sparse files, traversal paths** hoặc nested archives.

### Hardening bắt buộc

| Kiểm soát | Lý do |
| --- | --- |
| Uploaded archive byte cap | Chặn network/disk consumption |
| Actual extracted byte cap | Chặn decompression bombs |
| Max single-entry size và total entries | Chặn giant entries/inode exhaustion |
| Max recursion/nested archive depth | Chặn nested unpack recursion |
| Max filename/path length | Chặn metadata/memory/log issues |
| Reject/handle symlink/hardlink/special files | Chặn host path escape và privilege abuse |
| Job-scoped extraction root | Giảm tác động path traversal |
| CPU/time/memory/temp-disk quotas | Chặn expensive decompression |
| Canonical path containment | Ngăn ghi ngoài trusted base |
| Cleanup on failure | Không giữ partial extracted content |

### Không tin metadata uncompressed size

Đếm **bytes thực sự được ghi** khi giải nén. Nếu metadata khai kích thước thấp hơn thực tế, chốt quota vẫn phải ngắt extraction.

### Path traversal và size bomb là hai vấn đề riêng

Việc reject `../`/absolute paths và kiểm symlink giúp **file confinement**; actual output bytes/depth/time limits giúp **resource safety**. Không dùng một check thay cả hai.

### Mẫu xử lý

```text
Untrusted archive (bounded encoded bytes)
  → isolated extractor with no host secrets
  → per-entry name/type policy
  → stream output counting exact written bytes
  → verify final file list + ownership
  → quarantine until downstream file scanners pass
  → publish an opaque artifact ID, not raw extracted path
```

## 28. Image, PDF, Office, audio và video: parser có thể khuếch đại tài nguyên

Một ảnh có compressed bytes thấp có thể giải mã ra **rất nhiều pixels**. PDF có thể chứa nhiều pages/resources/fonts và làm renderer tốn CPU; Office document có thể gồm ZIP entries, embedded media, formulas hoặc macros.

| Format | Ngân sách ngoài raw file size |
| --- | --- |
| Image | Width × height, pixels, frames, decoded byte budget, ICC metadata |
| PDF | Pages, resource objects, rendering DPI, OCR time, embedded items |
| Office | ZIP expansion, worksheet rows/cells, attachments, macro policy |
| Audio | Duration, sample rate, channels, decoded PCM bytes |
| Video | Duration, frame count, resolution, simultaneous decoders |
| OCR output | Text length, pages/tiles, generated files/CPU time |

### Check pixel multiplication trước allocation

Với ảnh RGBA thông thường, raw bytes khoảng:

\[
\text{estimated bytes} \approx \text{width}\times\text{height}\times4.
\]

Đây không phải upper bound tuyệt đối: decoder buffers, multiple frames, color transforms và overhead có thể làm memory cao hơn. Tránh **integer overflow** khi nhân dimensions và đặt max pixel count trước khi allocate.

### Parser sandbox cho định dạng phức tạp

- Chạy PDF/image/video processors trong worker **ít quyền**, không mount secrets hoặc DB credentials không cần.
- Disable external URL/file includes nếu parser cho phép.
- Giới hạn CPU, RSS/memory, time, output bytes, subprocess count và temp disk.
- Process tree phải được dọn khi timeout, không chỉ trả HTTP timeout.
- Không render nội dung active HTML/JavaScript bên trong preview mà không áp sanitizer/origin restrictions.
- Quarantine output; downstream scanner tiếp tục coi nội dung là **untrusted**.

### Thumbnail an toàn không chỉ là resize

Một upload nhỏ có thể yêu cầu tạo nhiều thumbnail hoặc transformations với dimensions cực lớn. Thêm **max number of outputs** và fixed server-owned transformation presets thay vì tin client yêu cầu tùy ý mọi dimensions.

## 29. Deserialization và typed binary formats

**Deserialization** có thể là parse data thành **graph objects**. Những định dạng hỗ trợ arbitrary object constructors, custom read hooks, classes hoặc executable gadget graphs có nguy cơ riêng.

### Tránh untrusted object deserialization

Không dùng tùy tiện:

- Python `pickle.loads` cho bytes từ user/queue không tin cậy.
- Java native object deserialization cho arbitrary classes từ untrusted streams.
- .NET binary object deserialization APIs đã được đánh giá không an toàn.
- YAML arbitrary object tags/constructors.
- Custom plugin payloads có trường `className` được reflect/instantiate trực tiếp.

### Ưu tiên contract dữ liệu

Chọn JSON/Protobuf/MessagePack/CBOR hoặc binary format tương ứng với **strict schema và controlled types**, nhưng phải kiểm implementation:

- Có max message bytes, nested depth, repeated fields/array lengths không?
- Unknown fields được reject, ignore hay giữ lại cho round-trip?
- Duplicate map keys hoặc type coercion có semantics nào?
- Compression/network framing có cap độc lập không?
- Byte arrays/strings có thể cấp phát trước khi kiểm quota không?
- Có unknown type/plugin/message dispatch do input điều khiển không?

**Schema-based binary format không tự bảo đảm resource safety.** Một Protobuf message nhỏ có rất nhiều repeated fields hoặc nested messages vẫn cần parser and business budgets.

### Backward compatibility

Nếu một format cho phép unknown fields để rolling upgrade, phân biệt **schema compatibility** và **security-sensitive business fields**. Không để privileged fields được bỏ qua ở validator nhưng được đọc ở service sau với semantics khác.

## 30. Regular expressions và ReDoS trong parser/validator

Regex thường xuất hiện ở **validators, route matchers, log parsers và search DSL**. Input length cap có ích nhưng không đủ nếu pattern có **catastrophic backtracking**.

### Những kiểm soát cần thiết

1. Với input plain text, ưu tiên string equality/substring APIs hoặc literal regex.
2. Không cho user cung cấp arbitrary regex source khi nghiệp vụ không cần.
3. Review patterns có nested ambiguous quantifiers hoặc pathological branches.
4. Chọn regex engine có time/complexity properties phù hợp khi có thể.
5. Áp max pattern length, max input length, match count và execution deadline.
6. Với engine không hỗ trợ timeout đáng tin, chạy regex trong **isolated worker** có resource/time cap.
7. Test trên input ngắn và dài với **bounded safe fixtures**, không gây CPU spike trên production.

### Một regex pattern ngắn vẫn có thể DoS

Đừng tuyên bố `maxRegexLength=128` là đủ. Có những patterns ngắn rất tốn CPU. Cần kiểm **algorithmic behavior** và business grammar.

### Regex không thay parameterization

Một input vượt qua `^[a-z0-9_]+$` có thể hợp lệ cho username nhưng query SQL vẫn cần bind values. Nếu input được dùng làm identifier, cần **allowlist các identifiers do code sở hữu**, không chỉ regex tên hợp lệ.

## 31. LLM, RAG và tool argument parsers

LLM có thể đọc document, web page, email hoặc kết quả OCR. Parser JSON/Markdown chuyển những nguồn này thành dữ liệu mô hình nhìn thấy, nhưng **không tự kiểm soát model sẽ làm theo chỉ thị giả hay không**.

### Hai ranh giới cần tách

**Content parsing:** giới hạn bytes/tokens, extract text, normalize format, giữ source provenance/trust tier.

**Tool execution:** validate typed tool-call arguments, xác minh principal/tenant/resource/action và destination/approval độc lập với model output.

### Anti-pattern

```python
# ANTI-PATTERN: model output là raw query/command được tin.
# action = json.loads(model_response)
# admin_tool.execute(action["command"])
```

### Mẫu thay thế

```json
{
  "operation": "list_orders",
  "filters": {"status": "PAID"},
  "pageSize": 20
}
```

Backend xác thực theo **closed schema**, chỉ cho allowed operations/fields rồi dùng authorized query builder. Không cho model chọn `principal`, `adminMode` hoặc override policy chỉ bằng JSON fields.

### Ngân sách LLM

- Max bytes/tokens cho user/retrieved/tool messages.
- Max chunks và context window.
- Max model/tool iterations/cost/time.
- Max tool output bytes trước khi đưa trở lại context.
- Max memory writes và TTL/scope.
- Human approval theo action risk tier.

### Không kết luận “parser đã harden” chỉ vì JSON tool schema đúng

Structured tool arguments có thể **đúng shape nhưng trái quyền**. Authorization ở executor là điều kiện riêng, không được giao cho parser hoặc model tự xác nhận.

## 32. Default-deny và xử lý parser failure

Một parser được harden phải có behavior **được định nghĩa** khi gặp malformed input, quota exceeded hoặc unsupported features.

### Khuyến nghị

| Tình huống | Hành vi mong đợi |
| --- | --- |
| Unsupported media type | Reject trước parser không phù hợp |
| Truncated/malformed payload | Reject, không publish partial result |
| Input vượt byte/depth/node budget | Reject trước downstream side effects |
| Parser feature flag không hỗ trợ | Fail startup/config validation cho đường cần bảo vệ |
| External resource reference không cho phép | Không fetch, có bounded error |
| Invalid Unicode/duplicate keys | Theo documented strict policy |
| Scanner/parser timeout | Cancellation/cleanup, không fallback raw/unlimited parser |
| Schema mismatch | Clear error code, không tự mass assign unknown fields |
| Ambiguous parser interpretation | Reject hoặc canonicalize nhất quán trước authz |
| Downstream execution timeout | Reconcile side effects, không chỉ trả generic 500 |

### Không “try strict; catch; parse lenient”

```python
# ANTI-PATTERN
try:
    data = parse_strict(body)
except Exception:
    data = parse_with_permissive_defaults(body)
```

Nếu strict parser từ chối input vì depth, duplicate keys hoặc external references, fallback lenient parser **phá chính sách hardening**. Chỉ cho migration/fallback path khi có contract rõ, được test độc lập và **không giảm quyền kiểm soát**.

## 33. Error response, logging và dữ liệu nhạy cảm

Một parser có thể chặn đúng request nhưng **logger lại dump toàn bộ raw payload**, làm đầy disk/SIEM hoặc tiết lộ PII/secrets.

### Event mẫu

```json
{
  "event": "parser.input.rejected",
  "service": "document-import",
  "parserId": "invoice-xml-v2",
  "parserVersion": "pinned-in-deploy-manifest",
  "sourceTrustTier": "USER_ORIGINATED",
  "reasonCode": "DTD_FORBIDDEN",
  "policyVersion": "parser-policy-v4",
  "traceRef": "trace-fixture-014",
  "decision": "REJECT",
  "sideEffectStatus": "NONE_VERIFIED"
}
```

### Không log raw data

- XML content có external URL, secrets hoặc embedded PII.
- JSON authorization headers, cookies, database connection strings.
- File bytes/PDF/document bodies.
- Unbounded stack traces kèm parser buffers.
- User-provided filenames làm high-cardinality metric labels.
- Mẫu payload tấn công được trích nguyên vào dashboard mà thiếu output escaping.

### Error response gọn

```json
{
  "code": "INVALID_DOCUMENT_FORMAT",
  "message": "Tài liệu không đáp ứng định dạng được hỗ trợ.",
  "requestId": "req-fixture-014"
}
```

Nếu business cần giải thích validation errors, giới hạn **số lỗi trả về, độ dài message và fields được phép hiển thị**; không echo raw file content hoặc đường dẫn hệ thống.

### Cẩn trọng với “không có side effect”

Chỉ dùng `NONE_VERIFIED` khi có evidence từ DB/network/filesystem hoặc test harness. Nếu instrumentation chưa đủ, ghi `UNKNOWN` thay vì giả định parser rejection đồng nghĩa chưa có side effect (ví dụ job đã được enqueue trước bước parse).

## 34. Deadlines, cancellation, memory và isolation

Một đầu vào dưới max bytes vẫn có thể làm parser **tốn CPU, giữ file descriptor, mở network hoặc sinh subprocess**. Vì vậy production hardening cần execution controls:

| Budget | Kiểm chứng |
| --- | --- |
| Header/body read timeout | Slow client không giữ connection vô hạn |
| Parse wall-clock limit | Parser/job bị stop khi quá thời hạn |
| CPU/memory quota | Container/worker không vượt tài nguyên chung |
| Disk/temp quota | Unpack/upload/OCR không làm đầy host |
| FD/process limit | Không mở file/process vô hạn |
| Concurrency | Một tenant không chiếm toàn bộ parser pool |
| Output bytes | Renderer không tạo response quá lớn |
| External fetch | No-network/specific allowlist và timeouts |
| Queue retries | Poison messages không gây infinite retry loop |

### Timeout không tự dừng mọi side effect

Một converter có thể đã viết file hoặc gọi remote service trước khi timeout. Cần cleanup job directory, cancel subprocess/process tree, transactional persistence hoặc reconciliation theo operation. Test **actual resource state** sau failure.

### Không dùng privileged parser workers

Một parser image/PDF/Office nhận untrusted bytes không nên chạy với cloud admin tokens, host mount hoặc database owner credentials. Sandbox và least privilege giảm hậu quả nếu parser library có lỗ hổng.

## 35. Dependency/version và cấu hình runtime: nguồn sự thật là bản đang chạy

Một PR có thể thêm cấu hình an toàn nhưng production vẫn dùng:

- Image digest cũ.
- Parser provider khác với test.
- Một integration client dùng parser mặc định thay shared wrapper.
- Feature flags khác ở một worker/region.
- Một library/plugin nâng version làm đổi default.
- Một serverless function chưa redeploy.

### Evidence cần lưu

```text
service and deployment digest
parser library name/version/build
effective runtime flags/configuration
feature allowlist / disabled features
input size and resource budget policy
scan/SBOM/provenance references
integration and negative test reports
owner, exception and expiry
runtime monitoring/canary release
```

### Code config không đồng nghĩa effective config

**Verify runtime effective behavior.** Ví dụ JAXP provider ở build/test khác production có thể không hỗ trợ cùng feature; Spring MVC và WebFlux dùng code path khác; một reverse proxy có thể tự decompress trước khi app nhận body.

### Khi cập nhật dependency

Xem advisory và release notes của parser, đặc biệt **defaults của entity loading, aliases, regex, canonicalization, duplicate keys và decoding**. Chạy lại test corpus, không chỉ unit tests “happy path”.

## 36. Nguyên tắc kiểm thử: phải có oracle và quan sát được side effects

Một negative test parser không chỉ là “nhận lỗi 400”. Nó phải chứng minh:

1. Request vi phạm policy được **từ chối trước khi tác vụ nhạy cảm thực thi**.
2. Không có **DB write, queue publish, email, file publish, network fetch hoặc tool action** ngoài ý muốn.
3. Parser/service **không vượt quota memory/CPU/time/disk**.
4. Không có raw payload/secret bị lộ trong log hoặc error response.
5. Parser/process cleanup hoàn tất và không làm kẹt worker.
6. Trường hợp hợp lệ vẫn chạy đúng để tránh “giải pháp” tắt toàn bộ tính năng.

### Tách ba lớp kiểm thử

| Lớp | Ví dụ | Không kiểm được |
| --- | --- | --- |
| Unit test parser wrapper | Duplicate-key reject, known schema, size cap | Proxy/framing, actual file/network |
| Integration test | HTTP server + decoder + DB/queue mocks | Full CDN/cluster permissions |
| Staging E2E | Actual ingress/proxy, parser image, broker, sandbox | Tất cả production traffic và future vulnerabilities |

### Có kết quả `INCONCLUSIVE`

Nếu test không thể quan sát external network/DB changes, đừng ghi “không có side effect”. Ghi **INCONCLUSIVE** và bổ sung instrumentation: fake server, DB snapshot, mocked recipient hoặc egress logs trong staging.

### Positive baselines

Kiểm các input hợp lệ thường bị chặn nhầm:

- Tiếng Việt có dấu/Unicode combining marks.
- JSON values chứa dấu nháy, escape sequences hợp lệ.
- XML namespaces/attributes được business dùng.
- CSV với quoted commas/newlines trong cell.
- PDF/ảnh nhiều trang hoặc metadata hợp lệ nằm trong quota.
- Markdown links hợp lệ với allowed schemes.

**Mục tiêu là bảo mật đúng chức năng, không phải làm parser luôn trả lỗi.**

## 37. Python `pytest`: negative tests cho JSON và XML

Sử dụng các functions `parse_search_request` (mục 11) và `parse_invoice_xml` (mục 15). Đây là test suite minh họa; cần cài `pytest`, `defusedxml` theo phiên bản được phê duyệt.

```python
import pytest

def test_valid_json_passes():
    body = b'{"email":"o\\u0027reilly@example.invalid","pageSize":20}'
    parsed = parse_search_request(body)
    assert parsed["email"] == "o'reilly@example.invalid"
    assert parsed["pageSize"] == 20

def test_duplicate_json_key_is_rejected():
    body = b'{"email":"one","email":"two","pageSize":20}'
    with pytest.raises(InvalidInput, match="DUPLICATE_JSON_KEY"):
        parse_search_request(body)

def test_unknown_json_field_is_rejected():
    body = b'{"email":"a","pageSize":20,"isAdmin":true}'
    with pytest.raises(InvalidInput, match="UNKNOWN_FIELD"):
        parse_search_request(body)

def test_nonfinite_number_is_rejected():
    body = b'{"email":"a","pageSize":NaN}'
    with pytest.raises(InvalidInput, match="NONFINITE_NUMBER"):
        parse_search_request(body)

def test_body_over_limit_is_rejected():
    body = b"x" * (MAX_BODY_BYTES + 1)
    with pytest.raises(InvalidInput, match="BODY_TOO_LARGE"):
        parse_search_request(body)

def test_wrong_type_is_rejected():
    body = b'{"email":{"$ne":null},"pageSize":20}'
    with pytest.raises(InvalidInput, match="INVALID_EMAIL"):
        parse_search_request(body)

def test_valid_small_xml_passes():
    doc = parse_invoice_xml(b"<invoice><id>1</id></invoice>")
    assert doc.tag == "invoice"

def test_dtd_is_rejected():
    from defusedxml.common import DTDForbidden
    xml = b'<!DOCTYPE invoice><invoice />'
    with pytest.raises(DTDForbidden):
        parse_invoice_xml(xml)

def test_external_entity_is_never_fetched():
    from defusedxml.common import DTDForbidden
    xml = (
        b'<!DOCTYPE invoice ['
        b'<!ENTITY external SYSTEM "file:///nonexistent/test">'
        b']><invoice>&external;</invoice>'
    )
    with pytest.raises(DTDForbidden):
        parse_invoice_xml(xml)
```

### Những giới hạn của bộ tests

- Chỉ xác minh wrapper, **không phải mọi XML/JSON parser instance** của ứng dụng.
- Không tự kiểm actual DNS/network access; với E2E test, cấu hình fake endpoint/egress audit trong sandbox và assert **0 outbound fetch**.
- Không kiểm parser-time depth/node quotas. Phải có tests riêng ở implementation hỗ trợ hoặc worker sandbox có CPU/memory/time limits.
- Không assert một message lỗi cụ thể khi library có thể thay exception type/message theo version; tập trung vào **class/behavior** và no side effects.

### Test runner không được log raw secret

Sử dụng only fake canary content. Không dùng production passwords/private files để chứng minh external entity đã bị chặn.

## 38. Test parser trên network/storage boundary thật

Một unit test gọi `parse_search_request(body)` không kiểm được:

- Request headers quá lớn bị xử lý trước controller.
- `Content-Length` absent/chunked transfer thực.
- Proxy decompress trước khi application nhận bytes.
- Multipart parser ghi temp files trước handler.
- Header/URL decoding behavior giữa CDN và app.
- Một worker chạy parser implementation khác phiên bản unit test.

### Bộ test staging tối thiểu

```text
Given:
  approved staging endpoint and fake tenant/data
  known parser config + image digest
  proxy/ingress metrics
  fake DB/queue/network/file observability

When:
  valid request at allowed boundary
  malformed request
  one-byte-over-limit request
  streaming request without known length
  unsupported encoding/type
  duplicate/deep JSON or forbidden XML DTD

Then:
  status/reason conforms to policy
  no unauthorized downstream action
  CPU/memory/temp disk remain bounded
  logs contain no raw sensitive content
  normal requests continue to succeed
```

### Tái hiện theo cấu hình triển khai

Ghi:

- Exact container/function digest.
- Parser dependency & runtime versions.
- Effective feature flags tại ingress/app/worker.
- Per-route limits và timeout.
- Test fixture hashes/IDs, không cần full sensitive contents.
- DB/queue/fake network receipts.
- PASS/FAIL/INCONCLUSIVE.

**Nếu unit test PASS nhưng staging ingress FAIL, trạng thái production phải là FAIL/NOT ASSESSED**, không lấy kết quả đơn vị lấn át bằng chứng của đường chạy thật.

## 39. Matrix nghiệm thu theo từng parser và trust boundary

| Loại parser | Negative test | Positive baseline | Evidence cần có |
| --- | --- | --- | --- |
| HTTP framing | Malformed framing/oversized headers | Headers/URI hợp lệ | Ingress policy và không app-side effects |
| HTTP body | \(L+1\), no length, chunked | \(L\) bytes hợp lệ | Actual streamed bytes, 413/contract |
| Compression | Small input, overlarge decoded output | Valid compressed request nếu allowed | Bounded decompressor, CPU/memory |
| Unicode | Invalid charset, unexpected normalization | Vietnamese accents/emoji | Consistent decode/canonical rules |
| JSON | Duplicate keys, unknown fields | Known schema values | Strict parser+schema version |
| JSON | Deep nested/huge arrays | Normal nested object | Parser-level and post-parse limits |
| JSON | Non-finite/overflow values | Valid ints/decimals | Numeric type/range semantics |
| XML | External DTD/entity | Valid XML with namespaces | No external file/network reads |
| XML | Entity expansion/deep tree | Small valid document | Expansion/depth/resource quotas |
| XPath | User quote in value/path | Bound value lookup | XPath variable binding |
| YAML | Unsafe object tags | Plain allowed mappings | Safe constructors/tag policy |
| YAML | Alias/deep graph | Normal anchors if allowed | Alias/nodes/time limit |
| CSV | Too many rows/columns | Quoted comma/newline | Row/column/byte caps |
| CSV export | Formula-like text cells | Literal spreadsheet text | Spreadsheet consumer behavior |
| Multipart | Many files, huge headers | Small file upload | Part/file/temp quotas |
| Archive | Traversal/symlink entry | Valid nested archive in quota | No escaped filesystem writes |
| Archive | Expansion beyond cap | Small archive | Actual extracted bytes, cleanup |
| Media | Extreme dimensions/pages | Supported file in quota | Decoder bounded resources |
| Template | User data as template source | Data into trusted template | No arbitrary template compile |
| HTML/Markdown | Raw script/unsafe URL | Safe rich text | Final DOM sanitizer/URL checks |
| SQL | Quote in bound value | Authorized lookup | Template/values separated |
| NoSQL | Operator object in scalar field | Typed value filter | Server-owned query operators |
| LDAP | Reserved filter chars in uid | Valid user lookup | Correct filter encoding |
| Full-text | Operator text in plain-search box | Literal phrase search | Restricted query language |
| GraphQL | Deep alias/fan-out | Allowed query | Complexity enforcement before resolvers |
| Serialization | Untrusted class/type tag | Typed schema message | No arbitrary object construction |
| Regex | Expensive input/pattern | Normal literal match | Bounded CPU/time |
| LLM/tool parser | Model requests unauthorized operation | Allowed scoped tool call | Broker authorization/receipts |
| Output serializer | Huge response | Normal result | Response bytes and safe encoding |

### Không có “một scanner là đủ”

SAST/DAST/fuzzers có thể tìm một số lỗi parser, nhưng vẫn cần **configuration assertions, runtime checks, safe defaults và actual side-effect tests**. Scanner “0 findings” không chứng minh an toàn nếu không hỗ trợ parser format hay cấu hình đang chạy.

## 40. CI/CD release gate: evidence phải gắn với artifact triển khai

Một quy trình đánh giá trước production có thể mô hình hóa:

```mermaid
flowchart TD
    S["Code + parser dependency/version"] --> B["Trusted build: immutable digest"]
    B --> I["Parser inventory + effective config"]
    B --> T["Unit & integration negative/positive tests"]
    I --> G{"Parser hardening gate"}
    T --> G
    G -->|"FAIL / INCOMPLETE"| Q["Block or approved scoped exception"]
    G -->|"PASS"| A["Attestation/release approval for exact digest"]
    A --> D["Deploy pinned digest"]
    D --> E["Staging/prod runtime conformance"]
    E --> M["Monitoring & triggered regression"]
    E -->|"config drift / bypass"| Q
```

### Gate cần kiểm

1. Artifact digest đang phát hành có đúng phiên bản scanner/test/config được đánh giá?
2. Parser inventory có đầy đủ **HTTP/app/worker/plugin paths** cần bảo vệ?
3. Security flags có bị unsupported/ignored trong runtime?
4. Required negative tests có pass? Positive tests có pass?
5. Limits về bytes/complexity/time/memory có enforce đúng tầng?
6. Có outstanding high-risk findings không?
7. Exceptions có **scope, owner, evidence, expiry và approval**?
8. Admission/deployment có xác minh exact digest, không tự dùng mutable tag?

### Bốn trạng thái cho từng control

```yaml
controlId: XML_EXTERNAL_ENTITY_RESOLUTION
status: PASS  # PASS | FAIL | INCOMPLETE | NOT_APPLICABLE
subjectDigest: "sha256:<verified-artifact>"
parserId: invoice-import-xml
policyVersion: parser-policy-v4
testEvidence:
  - xml-dtd-negative-test
  - no-external-network-test
approvedBy: appsec-reviewer-role
```

**Không cho build script từ PR không tin cậy tự viết file “PASS” rồi deploy production.** Attestation và approval phải có issuer/trust root phù hợp, subject digest đúng và được policy verifier xác nhận.

## 41. Observability: theo dõi parser failures mà không ghi raw dữ liệu

### Metric mẫu

| Metric | Ý nghĩa | Lưu ý |
| --- | --- | --- |
| `parser_requests_total` | Số lần parse theo loại/operation | Đếm đúng workflow |
| `parser_rejections_total` | Reject theo reason code | Không tự gọi mọi reject là attack |
| `parser_limit_exceeded_total` | Size/depth/node/time quotas | Group by limitType |
| `parser_external_reference_denied_total` | XML/URL external fetch blocked | Cần evidence ở parser/network layer |
| `parser_timeout_total` | Parser/decode jobs quá time | Tách business timeout |
| `parser_coverage_gap_total` | Unsupported formats/no instrumentation | Không được coi là clean |
| `parser_temp_cleanup_fail_total` | Temp files còn lại | Disk and security issue |
| `parser_sandbox_violations_total` | Access denied by process sandbox | Runtime evidence |
| `parser_regression_fail_total` | Test corpus fail sau nâng cấp | Release quality gate |
| `parser_policy_drift_total` | Effective config khác approved config | Alert priority theo risk |

### Metrics không đủ để khẳng định exploitation

Một malformed XML có thể do client lỗi hoặc attacker. Một XML external entity attempt bị chặn đúng policy là **control operating**, không phải confirmed compromise. Phải dựa vào **file/network/DB receipts và data exposure evidence** nếu đánh giá impact.

### Logging và sampling

- Không dùng raw user content, filenames, URLs hoặc arbitrary keys làm metric labels.
- Structured event ghi parserId, version, operation, source trust tier, reason code, digest/policy ref.
- Secrets, PII và untrusted markup không được tự động vào APM traces.
- Với security-critical denials và side effects, tránh sampling khiến incident không thể tái dựng.
- Theo dõi observability pipeline health: dropped events, collector errors, schema drift.

### Alerts có owner

Phân nhóm **app/parser team** (schema/grammar), **platform/ingress team** (HTTP/decompression), **file-processing team** (archive/media) và **security/incident response** (confirmed unauthorized effects). Đặt severity theo **impact + evidence confidence**, không chỉ số lần parser reject.

## 42. Incident response khi parser hardening bị bypass

Một incident có thể đến từ malformed input gây OOM, XML external fetch trái policy, template source được user điều khiển, PDF decoder crash, archive traversal hoặc query operator injection. Cần tách **suspected parser attempt** và **confirmed side effect**.

### Tám bước khuyến nghị

1. **Triage:** xác định affected service, parser/version, operation, input source và reported symptoms.
2. **Contain:** tạm chặn format/feature, giảm concurrency, cô lập workers, chặn egress hoặc hạn chế endpoint theo business impact.
3. **Xác minh evidence:** parser config effective, logs đã redact, egress/DB/file receipts, runtime memory/CPU, deployed digest.
4. **Xác định scope:** những services, tenants, queues, cached documents hoặc background jobs dùng cùng parser/library/config.
5. **Bảo vệ dữ liệu:** nếu parser có thể đọc file/token, rotate/revoke theo incident policy và kiểm tra khả năng đã lộ; không đưa secrets vào ticket.
6. **Khắc phục root cause:** thay parser config/library hoặc xử lý đúng data→grammar/authorization; không chỉ blacklist một chuỗi đầu vào.
7. **Regression:** tạo fixture vô hại, deterministic test ở boundary đã lỗi, test positive behavior và no side effects.
8. **Phục hồi:** deploy pinned digest, verify runtime flags/quotas, monitoring canary, review alerts và đóng incident dựa vào evidence.

### Điều tra có căn cứ

| Quan sát | Khả năng cần xác minh |
| --- | --- |
| App OOM trước khi trả 413 | Body buffered/decompressed trước byte cap |
| XML parse có outbound DNS/HTTP | External DTD/entity/schema fetch còn bật |
| YAML safe loader vẫn dùng CPU lâu | Alias/deep graph chưa có quotas |
| PDF/thumbnail worker tạo nhiều child processes | No subprocess/time/resource cap |
| Duplicate JSON keys đổi nghĩa dữ liệu | Parser differential hoặc lenient fallback |
| File xuất hiện ngoài extraction root | Path traversal/symlink containment failure |
| Markdown preview chạy active content | HTML sanitizer/URL policy/sink failure |
| Query response lộ tenant khác | Authorization failure, có thể kèm query injection |
| Model tool JSON hợp lệ nhưng làm action trái quyền | Tool broker authorization failure |
| Telemetry không có event | Monitoring gap, không tự khẳng định không có impact |

### Khi chưa rõ nguyên nhân

Ghi **INCONCLUSIVE** cho các side effects chưa chứng minh, không tuyên bố “không có data leak” chỉ vì HTTP request trả lỗi. Đồng thời không gắn nhãn mọi malformed document là exploit thành công. **Evidence từ hệ thống đích** quan trọng hơn lời giải thích của parser/model.

## 43. Hai mươi sáu tình huống A–Z: quyết định parser có thật sự harden chưa

### A — JSON có duplicate keys trong request nhạy cảm

Gateway lấy giá trị field đầu, service lấy giá trị cuối. **Kết luận:** FAIL vì interpretation khác nhau. **Khắc phục:** reject duplicates ở parser hoặc enforce cùng semantics tại mọi boundary; test actual ingress và service.

### B — `Content-Length` nhỏ nhưng body streaming vượt quota

Middleware chỉ kiểm header rồi buffer body. **Kết luận:** FAIL cho streaming byte budget. **Khắc phục:** đếm actual bytes ngay trong lúc đọc, test chunked/missing-length.

### C — gzip nhỏ bung thành dữ liệu cực lớn

Edge cap compressed body nhưng application decompress không giới hạn. **Kết luận:** FAIL. **Khắc phục:** giới hạn decoded bytes/CPU/time trong decompressor, không chỉ encoded bytes.

### D — Jackson config chỉ áp lên controller mới

Service có shared ObjectMapper strict, nhưng legacy consumer dùng `new ObjectMapper()` với defaults. **Kết luận:** inventory/config coverage incomplete. **Khắc phục:** enforce shared factory, test all entrypoints và runtime version.

### E — Python JSON parser đã reject unknown fields nhưng vẫn parse graph sâu

Schema validator chạy sau `json.loads` và không có parse-depth guard. **Kết luận:** partial hardening; parser-time DoS chưa được chứng minh. **Khắc phục:** streaming/constraints hoặc isolated bounded worker.

### F — XML external DTD vẫn được tải khi bật validation

Một parser dùng local settings nhưng validator tự fetch schema URL bên ngoài. **Kết luận:** FAIL. **Khắc phục:** preapproved local schema catalog, external resolver deny, no-network tests.

### G — `setExpandEntityReferences(false)` là flag duy nhất

Developer nghĩ nó luôn chặn XXE nhưng DTD/external features vẫn bật. **Kết luận:** không có evidence đầy đủ. **Khắc phục:** disable DTD, external entities/DTD, XInclude và external schema access; fail on unsupported flags.

### H — Một XML file hợp lệ có namespaces bị từ chối

Hardening chặn cả namespaces dù nghiệp vụ cần. **Kết luận:** false positive/config contract sai. **Khắc phục:** cấu hình allowed features và positive tests; không tự tắt mọi XML processing.

### I — YAML SafeLoader bị chặn object tags nhưng không có alias quota

File dùng references tạo resource pressure. **Kết luận:** chưa harden toàn diện. **Khắc phục:** parser alias/depth/node limits hoặc sandbox/time quotas, không đánh đồng `safe_load` với bounded parse.

### J — YAML config cho phép user chọn executable helper

YAML syntax/schema hợp lệ nhưng server dùng `toolCommand` để chạy shell. **Kết luận:** semantic authorization failure. **Khắc phục:** fixed tool allowlist + argv validation, không thực thi code từ data.

### K — CSV import dùng `line.split(",")`

Tên công ty chứa quoted comma làm lệch cột và đưa dữ liệu vào sai field. **Kết luận:** parser correctness failure. **Khắc phục:** parser CSV chuẩn và schema mapping; test quoted commas/newlines.

### L — CSV xuất báo cáo chứa cell được spreadsheet coi là formula

CSV serialization đúng nhưng cell user-controlled bị thực thi theo spreadsheet semantics. **Kết luận:** output sink policy chưa đủ. **Khắc phục:** spreadsheet-safe text cell strategy, consumer tests và column typing.

### M — Multipart cho phép hàng nghìn file nhỏ

Per-file size cap pass nhưng temp directory/inodes đầy. **Kết luận:** incomplete limits. **Khắc phục:** part/file count, aggregate bytes, temp quota, cleanup và active session cap.

### N — ZIP entry dùng symlink ra ngoài extraction directory

Extractor kiểm path string nhưng theo symlink tới thư mục khác. **Kết luận:** path confinement FAIL. **Khắc phục:** symlink/hardlink policy, safe open/extract API, sandbox và actual filesystem test.

### O — Image nhỏ với dimensions quá lớn

Decoder tạo memory buffer vượt quota trước resize. **Kết luận:** media budget FAIL. **Khắc phục:** check dimensions/pixels/frames trước allocation và giới hạn worker memory.

### P — PDF converter timeout nhưng child process còn chạy

API trả 504 nhưng OCR process giữ CPU/FD và ghi temp files. **Kết luận:** cancellation/cleanup FAIL. **Khắc phục:** process-tree termination, job quota, output quarantine và cleanup tests.

### Q — Markdown renderer cho raw HTML nhưng không sanitize

User comment trở thành active HTML trong preview. **Kết luận:** XSS boundary FAIL dù Markdown parser hoạt động đúng cú pháp. **Khắc phục:** restrict HTML feature hoặc sanitize final HTML và kiểm safe DOM sinks.

### R — Template engine chỉ bật autoescape nhưng nhận user template source

Người dùng có thể tạo template expressions với helpers được cấp quyền. **Kết luận:** SSTI risk chưa giải quyết. **Khắc phục:** trusted template source, user text chỉ là values, helper restrictions/sandbox/time quotas.

### S — URL parser kiểm hostname bằng raw string prefix

Client cung cấp URL có cấu trúc/redirect không cùng origin dự kiến. **Kết luận:** SSRF/destination policy FAIL. **Khắc phục:** parse canonical URL, validate scheme/host/address/redirects và enforce egress.

### T — GraphQL query nhỏ gây thousands of resolver operations

Bytes cap pass nhưng aliases/nested fan-out quá nhiều. **Kết luận:** query complexity budget FAIL. **Khắc phục:** depth/alias/resolver cost/iteration quotas và pre-execution enforcement.

### U — NoSQL JSON schema cho object ở field email

Backend đưa object đó vào Mongo query operator tree. **Kết luận:** query-structure injection. **Khắc phục:** strict string type và server-owned operators, tenant filter, query budget.

### V — Python pickle được dùng cho queue “nội bộ”

Một producer đưa bytes có nguồn từ user vào queue, consumer deserialise như arbitrary object. **Kết luận:** unsafe deserialization boundary. **Khắc phục:** typed message schema, không arbitrary object loading, producer/consumer validation và broker controls.

### W — Regex validator có pattern ngắn nhưng chạy lâu

App kiểm max input length nhưng regex backtracking vẫn làm CPU tăng. **Kết luận:** parser/validator algorithmic complexity gap. **Khắc phục:** safe pattern/engine, time/CPU budget và bounded regression fixture.

### X — LLM tool-call JSON đúng schema nhưng truy vấn dữ liệu tenant khác

JSON parser pass, model chọn resource B khi user có quyền A. **Kết luận:** authorization fail ở executor, không phải JSON syntax error. **Khắc phục:** principal/resource check ở tool broker, audit actual effects.

### Y — Parser config trong source đã sửa nhưng production vẫn chạy image cũ

CI tests pass trên new code, một async worker vẫn dùng old parser. **Kết luận:** release evidence và runtime inventory FAIL. **Khắc phục:** pin digest, check effective config trên mọi workloads/regions, re-run conformance.

### Z — Một strict parser lỗi thì fallback về parser permissive

Ứng dụng catch broad exception rồi parse lại với defaults để “không mất yêu cầu”. **Kết luận:** hardening bị bypass bởi fallback. **Khắc phục:** reject/incomplete theo policy; không parse lại bằng grammar mở rộng thiếu quyền kiểm soát.

## 44. Checklist production: 100 tiêu chí xác nhận parser đã được harden

Checklist dưới là **bảng kiểm review kỹ thuật**, không phải tập ngưỡng mặc định. Mỗi câu cần người chịu trách nhiệm, evidence và trạng thái **PASS/FAIL/INCOMPLETE/NOT_APPLICABLE**; `NOT_APPLICABLE` phải có lý do và được phê duyệt.

### A. Inventory, scope và provenance

1. Có danh sách **mọi parser/decoder/renderer** nhận nội dung user/webhook/queue/files/tool results không?
2. Có gắn service, owner, entrypoint, source trust tier và parser ID không?
3. Có xác định parser trong HTTP gateway và reverse proxy, không chỉ application code không?
4. Có bao phủ batch jobs, schedulers, workers, serverless functions, sidecars và migrations không?
5. Có ghi effective parser library/provider/version và deployment digest không?
6. Có phân biệt parser trên source với parser thực sự đang chạy ở production không?
7. Có tránh coi dữ liệu đọc từ DB/cache/queue là trusted syntax chỉ vì đã được lưu không?
8. Có xác định output của parser nào sẽ thành **SQL/NoSQL, XPath, command, template, HTML hoặc LLM tool action** không?
9. Có tài liệu hóa allowed features và forbidden features cho từng format không?
10. Có ghi rõ những đường parser chưa được đánh giá là **INCOMPLETE** không?

### B. Transport, encoding và representation

11. Request target/URI, query string, headers và cookies có limits riêng không?
12. Body bytes có được giới hạn **trước khi buffer toàn bộ** không?
13. Có đếm **actual stream bytes** kể cả không có `Content-Length` không?
14. Có test HTTP/1.1 chunked và HTTP/2/3 paths theo stack đang triển khai không?
15. Có phân biệt compressed vs uncompressed size budgets không?
16. Có chặn decoded output **trong quá trình decompression** không?
17. Có giới hạn compression ratio, nesting, CPU/time và memory khi format cần không?
18. Có từ chối unsupported charset/content-encoding trước expensive parse không?
19. Có xác định thứ tự percent-decode, JSON-unescape, Base64-decode và Unicode normalization không?
20. Có tránh double decoding ngoài contract và kiểm quyền trên representation cuối không?
21. Có phân biệt bytes, Unicode code points, UTF-16 code units và grapheme clusters trong validation không?
22. Có resource/identity canonicalization thống nhất giữa gateway, cache, app và filesystem/DB không?

### C. JSON và structured schemas

23. JSON parser có reject malformed/truncated documents rõ ràng không?
24. Security-sensitive JSON documents có reject duplicate object keys theo policy không?
25. Unknown fields có bị reject hoặc kiểm soát qua explicit schema/version không?
26. Numeric values có type/range/finite checks, không silently overflow/coerce không?
27. Null, missing, false, zero và empty string có semantic rules rõ không?
28. Có parser-level depth/string/token/node limits hoặc recorded gap không?
29. Có giới hạn array items, object fields và aggregate size theo business schema không?
30. Có cấm permissive syntax như comments/trailing commas nếu contract không hỗ trợ không?
31. Có tránh JSON objects trở thành unfiltered NoSQL operators/mass assignment không?
32. Có tránh arbitrary polymorphic class/type instantiation từ user values không?
33. Có test parser config có hiệu lực trên **mọi** JSON request/queue code paths không?
34. Có test positive Unicode/quoted text được xử lý đúng và không bị reject nhầm không?

### D. XML, XPath và schema resolution

35. XML DTD/DOCTYPE có bị tắt nếu không cần không?
36. External general/parameter entities có bị vô hiệu hóa không?
37. External DTD/schema fetching có bị tắt hoặc giới hạn bằng trusted local catalog không?
38. XInclude có bị tắt nếu không được phép không?
39. JAXP/lxml/other parser provider có fail-closed khi flags không được hỗ trợ không?
40. Có XML depth/attributes/nodes/expanded bytes/time budgets không?
41. Có no-external-file/no-network tests bằng fake resources không?
42. XPath values có được bind variables hoặc escape đúng grammar không?
43. Dynamic XPath node names/paths có allowlist không?
44. Có bảo vệ XML signature validation khỏi chọn sai signed node/identity nếu dùng protocol ký không?
45. Có test XML namespace/schema hợp lệ không bị reject vì hardening quá mức không?

### E. YAML, config và deserialization

46. YAML loaders có hạn chế custom tags/object constructors không?
47. YAML anchors/aliases/depth/node count có quotas hoặc sandbox không?
48. Duplicate mapping keys/implicit types có semantics được ghi và test không?
49. TOML/INI/env interpolation/include features có giới hạn rõ không?
50. Có không lấy config values do user chỉnh làm executable commands/query fragments không?
51. Có tránh Python pickle/Java native/.NET unsafe object deserialization từ untrusted bytes không?
52. Typed serialization như Protobuf/MessagePack có message size/depth/repeated-field quotas không?
53. Unknown fields và schema evolution có không tạo mismatch quyền giữa services không?
54. Có test malformed binary data và object graph complexity trong môi trường cô lập không?

### F. File, archive và media processing

55. Multipart có total bytes, per-file, file/part count và header metadata limits không?
56. File upload session có per-tenant quota, cumulative bytes và expiry không?
57. Parser có không tin raw filename/extension/declared MIME để quyết định path/quyền không?
58. Archive extractor có đếm actual extracted bytes và max entry count không?
59. Có kiểm nested depth và single-entry size của archives không?
60. Symlink/hardlink/traversal/special files có policy và sandbox confinement không?
61. Có kiểm integer overflow khi tính image width × height/pixel bytes không?
62. PDF/Office/video/audio có page/frame/duration/object/time/memory quotas không?
63. Workers có network/secret/filesystem permissions tối thiểu không?
64. Parser subprocess/process tree có bị dừng và cleanup khi timeout không?
65. Temp disks/files/FDs có giới hạn và cleanup khi reject/cancel không?
66. Output artifacts có quarantine, type/schema/ownership validation trước publish không?

### G. HTML, Markdown, template và query languages

67. HTML sanitizer có allowlist tags/attributes/URL schemes theo UX contract không?
68. Có test final DOM/browser behavior thay vì chỉ raw HTML text không?
69. Markdown raw HTML/links/images/includes/plugins có feature policy rõ không?
70. Server template source có do code/trusted configs quản lý, không từ user text không?
71. Autoescape/contextual output encoding có đúng sink HTML/attr/JS/CSS/URL không?
72. Custom template helpers/functions có least privilege, time/output quotas không?
73. SQL values có bind qua prepared statements/driver APIs, không nối string không?
74. Dynamic SQL table/column/operator/sort có allowlist do code sở hữu không?
75. Mongo/NoSQL filter/update/aggregation operators có typed schema và resource authorization không?
76. LDAP filter values có builder/escaping đúng LDAP grammar, không nhầm DN escaping không?
77. XPath variables/search DSL có ngăn user values thành parser grammar tùy ý không?
78. Full-text search có phân biệt literal search với advanced query operators không?
79. GraphQL/OData có field authorization, max depth/alias/complexity/resolver cost không?
80. Regex có restricted syntax/safe engine và time/CPU budgets khi cần không?
81. Output CSV/spreadsheets có formula-like text policy và consumer tests không?
82. LLM/tool-call parser có policy/authz độc lập, không tin model output làm quyền không?

### H. Error handling, monitoring và runtime budgets

83. Parser invalid input có fail-safe mà không fallback về permissive parser không?
84. Lỗi parser có trả response bounded, không raw stack/data/secrets không?
85. Parser-time memory/CPU/deadline/temp disk quotas có được kiểm trên runtime thật không?
86. Rate/concurrency quotas có tránh nhiều requests nhỏ chiếm parser pool không?
87. Cancellation có cleanup và không tạo side effects trái phép không?
88. Có audit/event taxonomy cho parser rejects, external reference denies, timeouts và coverage gaps không?
89. Có metric labels bounded, không raw payload/filenames/PII không?
90. Có alert cho config drift, scanner/parser failures, unexpectedly permissive behavior không?
91. Monitoring pipeline có self-health: dropped events, errors, coverage không?
92. Có incident runbook và owner cho parser bypass hoặc media/ZIP/XML abuse không?

### I. Tests, release và continuous hardening

93. Có positive fixtures cho dữ liệu hợp lệ của mỗi format và ngôn ngữ không?
94. Có negative tests cho malformed, oversized, deeply nested, duplicate và unsupported features không?
95. Có test tại \(L-1\), \(L\), \(L+1\) của đúng đại lượng được giới hạn không?
96. Có staging E2E qua gateway/worker thực, không chỉ unit-test parser helper không?
97. Có assert **không có unauthorized DB/file/network/queue/tool side effects** khi reject không?
98. Có kiểm actual deployed digest, parser/config version và platform-specific differences không?
99. Có rerun regression corpus sau dependency/parser/provider upgrade không?
100. Có sign-off với **evidence, reviewer, owner, exceptions có expiry** và không tự đổi INCOMPLETE thành PASS không?

### Self-check ngắn cho pull request/release

```text
[ ] Biết parser thật sự chạy ở mọi ingress/worker.
[ ] Cấu hình chỉ bật format/feature cần thiết.
[ ] Kiểm bytes trước parse và decoded size khi giải nén.
[ ] Có depth/nodes/items/time/memory quotas phù hợp.
[ ] DTD/entities/external fetch và object construction được kiểm.
[ ] JSON/YAML duplicate/unknown/alias semantics có evidence.
[ ] Multipart/archive/media có resource + path confinement controls.
[ ] User text không thành SQL/NoSQL/XPath/template/command syntax.
[ ] HTML/Markdown/CSV output có policy đúng sink.
[ ] LLM tool-call có schema và authorization độc lập.
[ ] Parser failure không lenient fallback hoặc side effect.
[ ] Có positive + negative tests, staging E2E, no-secret logs.
[ ] Test results và effective config gắn với deployed artifact digest.
[ ] FAIL/INCOMPLETE/NOT_APPLICABLE được xử lý đúng policy.
```

## 45. Phiếu xác nhận production: bằng chứng tối thiểu và người phê duyệt

Một phiếu ký duyệt có thể lưu cùng release artifacts/attestations hoặc hệ thống thay đổi cấu hình được bảo vệ. Nó **không** nên là một file do untrusted PR job tự đặt `PASS`.

### Mẫu acceptance record

```yaml
# Mẫu minh họa, không phải một bản phê duyệt thật.
reviewId: PARSER-RELEASE-FIXTURE-046
service: document-import
operation: xml-invoice-import
artifactDigest: "sha256:<approved-subject>"
parser:
  id: invoice-import-xml
  libraryVersion: "pinned-runtime-version"
  configPolicy: parser-policy-v4
  sourceTrust: USER_ORIGINATED
controls:
  - id: XML_EXTERNAL_ENTITIES_DISABLED
    status: PASS
    evidence: [xml-no-external-fetch-test]
  - id: XML_DEPTH_AND_NODE_BUDGET
    status: INCOMPLETE
    evidence: [coverage-gap-ticket]
  - id: TEMP_FILE_CLEANUP
    status: PASS
    evidence: [job-cleanup-integration-test]
releaseDecision: BLOCK
ownerTeam: file-processing
securityReviewer: "approved-role"
exceptions: []
reviewedAt: "2026-11-30T00:00:00Z"
```

### Vì sao `releaseDecision: BLOCK`?

Trong fixture này, **XML depth/node budget chưa có evidence**, nên một policy nghiêm ngặt có thể block cho đến khi kiểm soát được rủi ro. Một số hệ thống có thể cho phép **scoped exception** dựa trên risk tier và compensating controls; nếu được phép, exception cần:

- Chủ thể **artifact digest và parser instance** cụ thể.
- Control/finding ID rõ.
- Phạm vi deployment/workflow.
- Bằng chứng, lý do và compensating controls có thể kiểm thử.
- Owner/approver được ủy quyền.
- Ngày hết hạn và trigger để re-evaluate.

Không có cơ chế “waive mọi parser risk mãi mãi” chỉ vì một customer yêu cầu phát hành gấp.

### Khi nào ký duyệt được?

Chỉ khi **required checks PASS** (hoặc exception được policy cho phép) và evidence cho thấy:

1. **Effective runtime configuration** trùng bản được review.
2. **Negative tests** cho các parser features bị cấm đã pass.
3. **Positive tests** cho nghiệp vụ được phép đã pass.
4. **Resource budgets** enforce ở đúng stage.
5. **No unauthorized side effects** được xác minh đủ.
6. **Artifact identity** không đổi từ test qua production deploy.
7. Có monitoring, on-call owner, rollback/containment path.

### Không tự mở rộng phạm vi ký duyệt

Một sign-off cho JSON parser của API A **không bao phủ** XML import worker, Markdown renderer hoặc LLM tool executor. Một parser version mới hoặc bật thêm feature/plugin có thể cần đánh giá lại.

## 46. Tổng kết

**“Đã harden parser”** là một tuyên bố cần **bằng chứng kỹ thuật kiểm chứng được**, chứ không phải một checkbox mang tính hình thức. Trong ứng dụng thực tế, dữ liệu không đáng tin cậy thường qua **nhiều tầng diễn giải**: HTTP framing, decoding, JSON/XML/YAML, multipart, archive/media, template, query DSL, HTML output hoặc LLM tools. Mỗi tầng có grammar, resource costs và quyền truy cập riêng.

Những nguyên tắc quan trọng nhất:

1. **Inventory trước khi bật config:** biết parser nào, phiên bản nào, ở đường dữ liệu nào và thực sự chạy tại deployment nào.
2. **Định nghĩa grammar tối thiểu:** tắt DTD/entities/XInclude, arbitrary constructors, raw HTML/template source và query operators không thuộc business contract.
3. **Limit trước và trong parse:** body/decompressed bytes, depth, nodes, aliases, entries, media dimensions, CPU/time/RAM và concurrency; validation sau parse không tự chặn parse-time DoS.
4. **Canonicalization nhất quán:** validator, authorization và consumer phải cùng hiểu data sau decode/normalize.
5. **Tách data với source code/query grammar:** SQL/NoSQL/LDAP/XPath binding/allowlists, trusted templates, contextual HTML/CSV encoding và safe file/URL handling.
6. **Authorization độc lập với cú pháp:** JSON/tool arguments hợp lệ chưa đủ để thực hiện action trên resource của người khác.
7. **Fail safe và cleanup:** malformed/oversized input phải bị chặn mà không dẫn tới lenient fallback, raw-logging, external fetch hoặc side effect trái phép.
8. **Sandbox những parser phức tạp:** PDF, ảnh, archives, office docs, regex và model tools cần least privilege cùng quota tài nguyên.
9. **Test đúng runtime và boundary:** unit, integration và staging E2E cần cả negative/positive baselines, verified side effects và effective config assertions.
10. **Giữ evidence có thể audit:** parser/version/policy, tests, artifact digest, owner, exception/expiry và monitoring; khi chưa đánh giá, ghi INCOMPLETE thay vì PASS.

**Ghi nhớ:** *Parser hardening hoàn tất khi ta có thể chứng minh dữ liệu không tin cậy **chỉ được diễn giải theo grammar cho phép, trong ngân sách tài nguyên cho phép và với quyền cho phép** — trên đúng phiên bản đang chạy ở production.* Những gì chưa được kiểm chứng phải được ghi rõ là **chưa được kiểm chứng**, không tự đánh dấu đã an toàn.
