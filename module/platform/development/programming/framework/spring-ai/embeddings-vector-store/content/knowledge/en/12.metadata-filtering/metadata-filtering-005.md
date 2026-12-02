# Xử lý kiểu dữ liệu, giá trị thiếu và ký tự đặc biệt trong bộ lọc

Metadata filter giúp giới hạn phạm vi tìm kiếm vector theo tenant, loại tài liệu, trạng thái, thời gian hoặc thuộc tính nghiệp vụ. Bộ lọc chỉ hoạt động ổn định khi dữ liệu được lưu với kiểu nhất quán và ứng dụng xử lý rõ sự khác nhau giữa trường không tồn tại, giá trị null và chuỗi rỗng. Ký tự đặc biệt trong giá trị cũng cần được truyền an toàn để không làm hỏng biểu thức filter hoặc mở ra lỗ hổng injection.

Trong Spring AI, `SearchRequest` có thể mang filter expression để `VectorStore` chuyển xuống adapter. Cú pháp và tập kiểu dữ liệu được hỗ trợ có thể khác giữa PGvector và các vector store khác. Vì vậy, ứng dụng cần có schema metadata thống nhất, cách tạo filter an toàn và kiểm thử trên backend thực tế.

## 1. Metadata là dữ liệu có kiểu

Metadata của `Document` thường được biểu diễn bằng `Map<String, Object>`. Giá trị có thể là chuỗi, số, boolean hoặc cấu trúc khác tùy adapter. Không nên coi mọi giá trị metadata là chuỗi vì phép so sánh số, ngày tháng và trạng thái có thể cho kết quả sai nếu kiểu dữ liệu không nhất quán.

Ví dụ một `Document` có metadata:

```java
import java.util.Map;

import org.springframework.ai.document.Document;

Document document = new Document(
    "Quy trình luân chuyển khóa API nội bộ.",
    Map.of(
        "tenantId", "tenant-a",
        "documentType", "security-policy",
        "revision", 12,
        "active", true,
        "publishedAtEpoch", 1795824000L
    )
);
```

Trong ví dụ, `tenantId` và `documentType` là chuỗi, `revision` và `publishedAtEpoch` là số, còn `active` là boolean. Khi lưu và lọc, hãy giữ cùng kiểu dữ liệu ở mọi chunk của tài liệu.

| Trường | Kiểu nên dùng | Ví dụ |
|---|---|---|
| `tenantId` | String | `tenant-a` |
| `documentType` | String | `security-policy` |
| `revision` | Integer/Long | `12` |
| `active` | Boolean | `true` |
| `publishedAtEpoch` | Long | `1795824000` |
| `sourceId` | String | `policy-2026-01` |

Không lưu `revision` khi thì là số `12`, khi thì là chuỗi `"12"`. Tương tự, không lưu boolean `true` ở một số tài liệu rồi dùng chuỗi `"true"` ở tài liệu khác. Các backend có thể áp dụng quy tắc so sánh khác nhau hoặc từ chối filter khi kiểu của toán hạng không khớp.

## 2. Chuẩn hóa metadata ngay tại bước ingestion

Đừng đợi đến lúc truy vấn mới sửa kiểu dữ liệu. Hãy chuẩn hóa metadata khi đọc tài liệu, trước khi chia chunk và lưu vào `VectorStore`. Tất cả chunk sinh ra từ cùng một nguồn cần kế thừa cùng giá trị tenant, loại tài liệu, trạng thái và phiên bản.

Một mapper đơn giản có thể xây dựng metadata theo schema đã định:

```java
import java.time.Instant;
import java.util.HashMap;
import java.util.Map;

public Map<String, Object> buildMetadata(
        String tenantId,
        String documentType,
        Integer revision,
        Boolean active,
        Instant publishedAt) {

    Map<String, Object> metadata = new HashMap<>();
    metadata.put("tenantId", normalizeRequiredText(tenantId));
    metadata.put("documentType", normalizeRequiredText(documentType));

    if (revision != null) {
        metadata.put("revision", revision);
    }
    if (active != null) {
        metadata.put("active", active);
    }
    if (publishedAt != null) {
        metadata.put("publishedAtEpoch", publishedAt.getEpochSecond());
    }

    return metadata;
}

private String normalizeRequiredText(String value) {
    if (value == null || value.isBlank()) {
        throw new IllegalArgumentException("Required metadata is missing");
    }
    return value.trim();
}
```

Đây là ví dụ về quy tắc chuẩn hóa, không phải schema bắt buộc của Spring AI. Trong ứng dụng thật, xác định trường nào bắt buộc, trường nào tùy chọn và miền giá trị hợp lệ. Không tự động trim hoặc đổi chữ hoa/thường nếu các ký tự đó có ý nghĩa với ID hoặc mã nghiệp vụ.

Nếu dùng `Map.of(...)`, lưu ý hàm này không chấp nhận giá trị `null`. Với metadata tùy chọn, hãy dùng map có thể thay đổi và chỉ thêm khóa khi có giá trị hợp lệ, hoặc áp dụng một quy ước null rõ ràng được adapter hỗ trợ.

## 3. Phân biệt missing, null và empty

Ba trạng thái sau không giống nhau:

| Trạng thái | Ví dụ JSON | Ý nghĩa |
|---|---|---|
| Missing | `{}` | Metadata không có khóa đó |
| Null | `{"department": null}` | Khóa tồn tại nhưng không có giá trị |
| Empty string | `{"department": ""}` | Có chuỗi, nhưng chuỗi không chứa ký tự |

Trong PostgreSQL JSONB, có thể phân biệt khóa không tồn tại với khóa có giá trị JSON `null`. Một số vector store hoặc adapter khác có thể bỏ qua null, từ chối null hoặc chuyển đổi theo cách riêng. Vì vậy, không giả định rằng mọi backend đều xử lý ba trạng thái như nhau.

Với trường bắt buộc như `tenantId`, `documentType` hoặc `sourceId`, nên từ chối hoặc cách ly tài liệu nếu thiếu hoặc rỗng. Với trường tùy chọn như `department`, có thể bỏ khóa khi không có dữ liệu. Nếu nghiệp vụ cần phân biệt “chưa xác định” với “không áp dụng”, hãy dùng một giá trị enum tường minh, ví dụ `departmentStatus = "UNKNOWN"` hoặc `departmentStatus = "NOT_APPLICABLE"`, thay vì dựa vào null.

Không dùng chuỗi `"null"` để thay cho giá trị null. Đó là một chuỗi bình thường và filter `department == 'null'` sẽ tìm chuỗi này, không tìm các bản ghi thiếu giá trị.

## 4. Xử lý trường thiếu trong filter

Không phải adapter nào cũng có cú pháp hoặc semantics giống nhau cho việc kiểm tra khóa không tồn tại. Một số backend cho phép truy vấn existence hoặc null; một số chỉ hỗ trợ so sánh các giá trị đã lưu; một số adapter có thể từ chối biểu thức không hỗ trợ.

Với PGvector, metadata thường được lưu trong JSONB. SQL có thể kiểm tra khóa tồn tại bằng toán tử `?`, hoặc lấy giá trị bằng `->>`:

```sql
-- Tài liệu có khóa department
SELECT id, content
FROM vector_store
WHERE metadata ? 'department';

-- Tài liệu có chuỗi department không rỗng
SELECT id, content
FROM vector_store
WHERE NULLIF(metadata ->> 'department', '') IS NOT NULL;
```

Đây là SQL PostgreSQL minh họa, không phải filter expression portable của `VectorStore`. Tên bảng và cột cần khớp schema thực tế. Khi cần filter existence qua abstraction chung, hãy kiểm tra phiên bản Spring AI và khả năng adapter; nếu không được hỗ trợ, chuẩn hóa bằng một trường trạng thái tường minh hoặc dùng repository native được kiểm soát.

Không nên dựa vào `department != 'sales'` để bao gồm cả bản ghi thiếu `department`. Trong SQL, so sánh với `NULL` không cho kết quả true; hành vi của filter adapter khác cũng có thể không giống điều mong đợi. Nếu cần lấy các bản ghi có giá trị khác sales hoặc chưa xác định, hãy biểu diễn hai trường hợp rõ ràng và kết hợp điều kiện được backend hỗ trợ.

## 5. Số và chuỗi số

Số `12` và chuỗi `"12"` là hai kiểu khác nhau. Với số, phép so sánh `revision >= 10` có thể mang nghĩa số học. Với chuỗi, backend có thể so sánh theo thứ tự từ điển, khiến `"100"` có thể đứng trước `"20"`.

Ví dụ metadata số:

```java
Map<String, Object> metadata = new HashMap<>();
metadata.put("revision", 12);          // Integer
metadata.put("downloadCount", 250L);   // Long
metadata.put("score", 0.92);           // Double
```

Ví dụ filter số:

```java
SearchRequest request = SearchRequest.builder()
    .query("quy định bảo mật")
    .topK(10)
    .filterExpression("revision >= 10 && score > 0.8")
    .build();
```

Chỉ dùng filter trên khi adapter hỗ trợ toán tử và kiểu số tương ứng. Nếu metadata đã lưu dưới dạng chuỗi, hãy sửa dữ liệu ingestion hoặc migrate metadata; không nên chuyển đổi kiểu ngầm ở mỗi truy vấn.

Với số nguyên lớn, dùng `Long` thay vì `Integer` nếu có nguy cơ vượt giới hạn 32-bit. Với số thập phân, chọn `Double` hoặc `BigDecimal` theo độ chính xác nghiệp vụ và khả năng serialize của adapter. Không dùng số thực để biểu diễn mã định danh có số 0 ở đầu như mã bưu chính hoặc mã sản phẩm; các giá trị đó là chuỗi.

## 6. Boolean và các trạng thái nghiệp vụ

Boolean chỉ nên lưu dưới dạng `true` hoặc `false`, không lưu lẫn chuỗi `"true"`, `"yes"`, `"1"`. Nếu trường có nhiều trạng thái, dùng chuỗi enum thay vì cố ép vào boolean.

```java
metadata.put("active", Boolean.TRUE);
metadata.put("approvalStatus", "APPROVED");
```

Ví dụ filter:

```java
SearchRequest request = SearchRequest.builder()
    .query("chính sách đang có hiệu lực")
    .topK(10)
    .filterExpression("active == true && approvalStatus == 'APPROVED'")
    .build();
```

`active == false` chỉ chọn các bản ghi có giá trị boolean false nếu adapter thực hiện so sánh đúng kiểu. Nó không mặc nhiên bao gồm bản ghi thiếu `active`. Nếu muốn trạng thái mặc định là false, hãy gán false khi ingestion dựa trên quy tắc nghiệp vụ; không suy diễn từ missing ở thời điểm truy vấn.

## 7. Ngày giờ và múi giờ

Ngày giờ dễ gây lỗi vì cùng một thời điểm có thể được biểu diễn bằng nhiều chuỗi và múi giờ. Nếu cần lọc theo khoảng thời gian, hãy chuẩn hóa thời điểm về UTC và lưu một kiểu có thể so sánh nhất quán.

Một lựa chọn đơn giản là lưu epoch seconds hoặc epoch milliseconds dưới dạng số:

```java
import java.time.Instant;

Instant publishedAt = Instant.parse("2026-11-28T08:30:00Z");
metadata.put("publishedAtEpoch", publishedAt.getEpochSecond());
```

Khi truy vấn, chuyển `Instant` thành cùng đơn vị:

```java
import java.time.Instant;

import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.filter.Filter;
import org.springframework.ai.vectorstore.filter.FilterExpressionBuilder;

long from = Instant.parse("2026-01-01T00:00:00Z").getEpochSecond();
long to = Instant.parse("2026-12-31T23:59:59Z").getEpochSecond();

Filter.Expression filter = new FilterExpressionBuilder()
    .gte("publishedAtEpoch", from)
    .and()
    .lte("publishedAtEpoch", to)
    .build();

SearchRequest request = SearchRequest.builder()
    .query("quy trình được công bố trong năm 2026")
    .topK(20)
    .filterExpression(filter)
    .build();
```

Ví dụ dùng builder để truyền số nguyên đã được chuyển đổi từ `Instant`; không ghép chuỗi thời gian tùy ý do người dùng nhập. Nếu dùng epoch milliseconds, phải dùng milliseconds ở cả lúc ghi lẫn lúc lọc.

Chuỗi ISO-8601 UTC cũng có thể hữu ích khi backend chỉ hỗ trợ string, nhưng so sánh từ điển chỉ an toàn nếu mọi giá trị được chuẩn hóa cùng định dạng, cùng độ chính xác và cùng timezone UTC. Không trộn `2026-01-01T00:00:00Z` với chuỗi có offset khác hoặc định dạng ngày tùy ý.

## 8. Ký tự đặc biệt trong giá trị chuỗi

Giá trị metadata có thể chứa dấu nháy đơn, dấu nháy kép, dấu gạch chéo ngược, khoảng trắng, dấu phẩy, ngoặc, ký tự Unicode hoặc ký tự giống toán tử filter. Ví dụ:

- `O'Brien Security`
- `R&D (Asia)`
- `team\platform`
- `phòng "Kiểm soát truy cập"`

Khi viết filter expression dạng chuỗi, parser cần phân biệt dấu nháy bao quanh literal với dấu nháy nằm trong dữ liệu. Nếu nối trực tiếp giá trị người dùng vào expression, một dấu nháy có thể làm hỏng cú pháp hoặc thay đổi cấu trúc điều kiện.

Không làm như sau:

```java
String filter = "department == '" + userInput + "'";
```

Thay vào đó, dùng `FilterExpressionBuilder` để tạo expression từ khóa và giá trị riêng biệt:

```java
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.filter.Filter;
import org.springframework.ai.vectorstore.filter.FilterExpressionBuilder;

Filter.Expression filter = new FilterExpressionBuilder()
    .eq("department", userInput)
    .and()
    .eq("tenantId", authenticatedTenantId)
    .build();

SearchRequest request = SearchRequest.builder()
    .query(query)
    .topK(10)
    .filterExpression(filter)
    .build();
```

Builder giúp biểu diễn toán tử, khóa và giá trị thành các thành phần của expression thay vì tự nối chuỗi. Hãy xác nhận API builder và overload `filterExpression(...)` theo phiên bản Spring AI đang dùng. Adapter vẫn cần hỗ trợ kiểu dữ liệu và phép so sánh tương ứng.

Nếu buộc phải tạo filter DSL dạng chuỗi, chỉ dùng serializer/escaping được xác định bởi grammar của phiên bản parser đó và kiểm thử các trường hợp có dấu nháy, backslash, Unicode và ký tự điều khiển. Không tự viết hàm escape theo quy tắc SQL rồi áp dụng cho filter DSL; hai ngôn ngữ có grammar khác nhau.

Với chuỗi Unicode, có thể thống nhất dạng chuẩn hóa NFC ở ranh giới ingestion và query để những chuỗi có cùng ký tự nhưng cách mã hóa tổ hợp khác nhau được xử lý nhất quán:

```java
import java.text.Normalizer;

String normalized = Normalizer.normalize(value, Normalizer.Form.NFC);
```

Chỉ áp dụng quy tắc này cho field mà nghiệp vụ cho phép chuẩn hóa. Giữ nguyên giá trị gốc nếu dạng ký tự có ý nghĩa đối với mã định danh hoặc nội dung cần bảo toàn; có thể lưu bản chuẩn hóa riêng cho mục đích filter.

## 9. Bảo vệ tên field và toán tử

Builder giúp truyền giá trị an toàn hơn nhưng không làm cho mọi tên field hoặc toán tử do client gửi trở nên hợp lệ. Tên metadata là identifier trong filter; hãy chọn từ allowlist do ứng dụng định nghĩa.

Ví dụ ánh xạ lựa chọn của API sang field được phép:

```java
private static final Map<String, String> FILTER_FIELDS = Map.of(
    "type", "documentType",
    "department", "department",
    "revision", "revision",
    "active", "active"
);

String metadataField = FILTER_FIELDS.get(requestedField);
if (metadataField == null) {
    throw new IllegalArgumentException("Unsupported filter field");
}
```

Không cho client gửi trực tiếp đoạn DSL như `tenantId == ... || ...`, tên field tùy ý hoặc toán tử tùy ý. Hãy xác định field nào được phép lọc, kiểu dữ liệu của field và các toán tử được phép cho từng kiểu.

Đặc biệt, `tenantId` phải lấy từ principal hoặc security context phía server. Không để client chọn tenant bằng query parameter rồi dùng giá trị đó để lọc dữ liệu. Nếu cần hỗ trợ tìm kiếm nhiều tenant, phải có quy tắc phân quyền rõ ràng và được kiểm tra trước khi tạo expression.

## 10. Dùng FilterExpressionBuilder cho biểu thức nhiều kiểu

Ví dụ sau kết hợp string, boolean và numeric range:

```java
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.filter.Filter;
import org.springframework.ai.vectorstore.filter.FilterExpressionBuilder;

Filter.Expression filter = new FilterExpressionBuilder()
    .eq("tenantId", authenticatedTenantId)
    .and()
    .eq("active", true)
    .and()
    .gte("revision", 5)
    .and()
    .lt("publishedAtEpoch", endEpoch)
    .build();

SearchRequest request = SearchRequest.builder()
    .query("hướng dẫn vận hành bảo mật")
    .topK(10)
    .filterExpression(filter)
    .build();
```

Đây là biểu thức mẫu; kiểm tra các toán tử như `eq`, `gte`, `lt`, `and` và kiểu dữ liệu được adapter hỗ trợ. Nếu backend không hỗ trợ một toán tử, cần điều chỉnh truy vấn hoặc triển khai repository native. Không chuyển tất cả giá trị thành chuỗi chỉ để tránh lỗi kiểu vì điều đó làm mất ngữ nghĩa so sánh.

Khi có điều kiện `OR`, hãy dùng nhóm biểu thức rõ ràng và kiểm tra precedence. Ví dụ logic “tenant đúng và (documentType là policy hoặc guide)” cần được nhóm như:

`tenantId == 'tenant-a' && (documentType == 'policy' || documentType == 'guide')`

Không dựa vào thứ tự ưu tiên toán tử nếu chưa xác nhận grammar; nhóm ngoặc làm ý định rõ ràng hơn.

## 11. Mảng và metadata lồng nhau

Một số nguồn muốn lưu metadata dạng danh sách như `tags = ["security", "platform"]` hoặc object lồng nhau. Khả năng lọc mảng và JSON lồng nhau không đồng nhất giữa vector store. Một adapter có thể lưu JSON đầy đủ nhưng chỉ hỗ trợ filter trên trường scalar; adapter khác có thể có toán tử contains hoặc array membership riêng.

Nếu cần lọc thường xuyên, cân nhắc chuẩn hóa thành các trường scalar hoặc một mô hình quan hệ riêng. Ví dụ, thay vì phụ thuộc vào filter mảng tags, có thể lưu các thuộc tính phân loại quan trọng thành `documentType`, `domain` hoặc `securityLevel` có miền giá trị rõ ràng. Với nhiều tags tùy ý, dùng bảng quan hệ hoặc native query được kiểm soát nếu cần tìm theo membership.

Không giả định `tags contains 'security'` là cú pháp portable. Hãy kiểm tra adapter và phiên bản Spring AI. Nếu cần tính năng riêng, bọc nó trong repository thay vì làm cho toàn bộ ứng dụng phụ thuộc vào một chuỗi filter đặc thù.

## 12. Schema metadata và migration

Khi thay đổi kiểu dữ liệu của metadata, dữ liệu cũ không tự chuyển đổi. Ví dụ, nếu `revision` trước đây được lưu dưới dạng chuỗi nhưng phiên bản mới lưu số, filter mới có thể chỉ khớp một phần dữ liệu.

Một quy trình migration an toàn:

1. Xác định schema chuẩn: tên field, kiểu, miền giá trị, required/optional và quy ước missing.
2. Cập nhật ingestion mapper để ghi theo schema mới.
3. Đọc lại hoặc migrate metadata cũ theo batch, kiểm tra trường hợp không chuyển đổi được.
4. Nếu cần, tạo lại index/vector records để bảo đảm dữ liệu và metadata cùng phiên bản.
5. Chạy truy vấn kiểm thử trên cả bản ghi cũ và mới.
6. Chuyển filter ứng dụng sang schema mới sau khi dữ liệu đã được chuẩn hóa.

Không nên đổi kiểu field trực tiếp mà không thống kê bản ghi cũ. Với dữ liệu lớn, có thể dùng trường version như `metadataSchemaVersion` để biết bản ghi được tạo theo quy tắc nào và theo dõi tiến độ migration.

## 13. Khác biệt giữa filter abstraction và backend

`FilterExpressionBuilder` tạo biểu thức ở mức Spring AI; adapter sẽ chuyển biểu thức đó sang cú pháp của backend. Mức hỗ trợ phụ thuộc phiên bản Spring AI, vector store và driver.

| Vấn đề | Điều cần xác nhận trên adapter |
|---|---|
| String equality | Unicode, dấu nháy và so sánh phân biệt hoa/thường |
| Numeric comparison | Integer, long, decimal và ép kiểu |
| Boolean | Boolean thật hay chuỗi được lưu |
| Missing/null | Khóa không tồn tại và JSON null được diễn giải thế nào |
| Array membership | Có hỗ trợ hay cần native query |
| Nested metadata | Có truy cập được field lồng nhau không |
| AND/OR/NOT | Precedence và nhóm ngoặc |
| Filter kết hợp similarity | Filter được áp dụng trước hay sau candidate selection, tùy backend |
| Index | Metadata field có index phù hợp hay phải scan |

Với PGvector, metadata JSONB có thể được truy vấn bằng các toán tử PostgreSQL và có thể tạo GIN hoặc expression index tùy kiểu truy vấn. Adapter Spring AI có thể chỉ hỗ trợ một tập con các phép lọc. SQL native linh hoạt hơn nhưng làm tăng phụ thuộc vào schema và PostgreSQL; giữ phần đó trong repository riêng.

## 14. Kiểm thử filter theo kiểu dữ liệu và ký tự

Nên có tập test dữ liệu đại diện, bao gồm giá trị bình thường, giá trị biên và ký tự đặc biệt:

| Nhóm | Dữ liệu kiểm thử | Điều cần xác nhận |
|---|---|---|
| String | `policy`, `O'Brien`, `R&D`, tiếng Việt có dấu | So sánh đúng và không lỗi parser |
| Numeric | `2`, `10`, `100`, số âm, số lớn | So sánh số học, không so sánh từ điển |
| Boolean | `true`, `false`, missing | Phân biệt false với missing |
| Optional field | missing, null nếu backend hỗ trợ, empty string | Semantics đúng theo quy ước |
| Timestamp | UTC, offset khác nhau, đầu/cuối ngày | Cùng thời điểm được so sánh nhất quán |
| Special characters | dấu nháy, backslash, ngoặc, dấu phẩy | Builder/serializer không làm hỏng expression |
| Unicode | tiếng Việt, ký tự tổ hợp, emoji nếu cho phép | Lưu và truy vấn đúng encoding |
| Field name | tên được allowlist và tên không hợp lệ | Client không thể chọn field tùy ý |

Kiểm thử tích hợp cần chạy trên vector store thực tế. Mock `VectorStore` chỉ xác nhận ứng dụng gọi đúng method; nó không chứng minh backend diễn giải filter đúng. Với PGvector, nên có test kiểm tra SQL/JSONB behavior cho missing, null, empty và kiểu số.

## 15. Lỗi thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Filter số không khớp | Giá trị được lưu dưới dạng chuỗi | Chuẩn hóa metadata thành numeric và migrate bản ghi cũ |
| `false` không trả kết quả mong đợi | Boolean được lưu thành chuỗi hoặc field bị thiếu | Kiểm tra kiểu metadata và phân biệt false với missing |
| Filter với dấu nháy bị lỗi | Ghép trực tiếp giá trị vào DSL | Dùng `FilterExpressionBuilder` hoặc serializer đúng grammar |
| Filter với tiếng Việt không khớp | Chuẩn hóa Unicode hoặc encoding không nhất quán | Chuẩn hóa ở ingestion và kiểm tra dữ liệu lưu thực tế |
| Bản ghi thiếu field vẫn xuất hiện/biến mất ngoài dự kiến | Giả định `!=` bao gồm missing hoặc adapter có null semantics khác | Dùng existence check được hỗ trợ hoặc trạng thái tường minh |
| Ngày giờ lọc sai | Trộn epoch seconds/milliseconds hoặc timezone | Chuẩn hóa UTC và một đơn vị thời gian |
| Filter mảng không hoạt động | Adapter không hỗ trợ membership cho array | Dùng scalar metadata, repository native hoặc schema khác |
| Người dùng thay filter để xem tenant khác | Tin giá trị tenant/filter từ client | Lấy tenant từ security context và áp dụng ở server |
| Truy vấn chậm sau khi thêm filter | Metadata field không có index phù hợp | Đo query plan và tạo index phù hợp với backend |

## 16. Ghi nhớ

- Metadata là dữ liệu có kiểu; giữ nhất quán string, number, boolean và timestamp từ ingestion đến query.
- Missing, null và empty string là ba trạng thái khác nhau; quy định rõ cách biểu diễn trường tùy chọn.
- Dùng `FilterExpressionBuilder` để xây dựng filter từ khóa và giá trị riêng biệt; tránh nối input vào DSL.
- Tên field và toán tử phải được allowlist theo schema ứng dụng.
- Chuẩn hóa thời gian về UTC và một đơn vị; không trộn epoch seconds với milliseconds.
- Kiểm tra khả năng filter array, nested field, existence và null trên adapter thực tế.
- Metadata filter là một lớp giới hạn kết quả; quyền tenant/ACL vẫn phải được xác thực ở server.
- Khi đổi schema metadata, cần migration và kiểm thử dữ liệu cũ lẫn mới.

Khi kiểu dữ liệu, giá trị thiếu và ký tự đặc biệt được xử lý nhất quán, metadata filter trong Spring AI sẽ dễ dự đoán hơn, an toàn hơn và ít phụ thuộc vào những khác biệt ngầm giữa các vector store.
