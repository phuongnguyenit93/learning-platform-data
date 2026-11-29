# Kiểu dữ liệu metadata và giới hạn lưu trữ giữa các kho vector

Trong Spring AI, một Document thường gồm nội dung văn bản, metadata và định danh. Metadata bổ sung thông tin để lọc, phân quyền, phân loại và truy vết tài liệu trong quá trình tìm kiếm ngữ nghĩa. Dù Document của Spring AI cho phép metadata dưới dạng Map<String, Object>, mỗi VectorStore backend có thể hỗ trợ tập kiểu dữ liệu, toán tử lọc, giới hạn kích thước và cách lập chỉ mục khác nhau.

Vì vậy, một metadata map hợp lệ trong Java chưa chắc có thể được lưu hoặc lọc giống nhau trên mọi kho vector. Khi thiết kế ứng dụng có khả năng đổi backend, cần xác định một tập kiểu dữ liệu dùng chung, quy tắc chuyển đổi rõ ràng và các giới hạn cần kiểm tra trước khi ghi. Điều này giúp tránh mất metadata, lỗi truy vấn hoặc kết quả lọc khác nhau giữa môi trường phát triển và production.

Sau bài học, bạn có thể:

- Giải thích vai trò của metadata trong Document và VectorStore của Spring AI.
- Phân biệt kiểu dữ liệu trong Java với kiểu dữ liệu được backend lưu trữ và hỗ trợ filter.
- Thiết kế schema metadata có thể di chuyển giữa nhiều VectorStore.
- Nhận diện giới hạn về kích thước payload, kiểu giá trị, số trường, index và toán tử lọc.
- Ánh xạ metadata vào PostgreSQL/pgvector và các họ vector database khác.
- Kiểm tra dữ liệu trước khi ghi, bảo đảm filter và quyền truy cập hoạt động nhất quán.

## 1. Metadata trong Document và VectorStore

Document của Spring AI biểu diễn một đơn vị nội dung có thể được xử lý, embedding và lưu vào VectorStore. Metadata là tập thuộc tính mô tả đơn vị nội dung đó, ví dụ nguồn, loại tài liệu, thời điểm cập nhật, tenant hoặc quyền truy cập.

Một bản ghi logic có thể gồm:

| Thành phần | Ví dụ | Vai trò |
|---|---|---|
| ID | doc-2026-001-chunk-03 | Nhận diện một Document hoặc chunk |
| Text | Nội dung của đoạn tài liệu | Nội dung được embedding và trả về |
| Metadata | source, tenant_id, created_at | Lọc, phân quyền và truy vết |
| Embedding | Vector số | Tìm kiếm theo tương đồng ngữ nghĩa |

Metadata không phải là embedding. Embedding biểu diễn nội dung trong không gian vector; metadata giữ những thuộc tính có cấu trúc để truy vấn theo điều kiện. Một truy vấn thực tế thường kết hợp cả hai: tìm vector gần câu hỏi rồi chỉ xét các bản ghi thỏa bộ lọc tenant, loại tài liệu hoặc trạng thái.

Trong Spring AI, metadata của Document được biểu diễn bằng Map<String, Object>. Cách biểu diễn này linh hoạt ở tầng Java, nhưng không có nghĩa mọi kiểu Java đều có thể serialize, lưu trữ và truy vấn như nhau trên mọi backend.

Ví dụ một metadata map:

~~~java
Map<String, Object> metadata = new HashMap<>();
metadata.put("source", "handbook/security/access-control.md");
metadata.put("tenant_id", "tenant-42");
metadata.put("document_type", "handbook");
metadata.put("page_number", 12);
metadata.put("is_active", true);
metadata.put("created_at", "2026-11-28T09:30:00Z");
~~~

Ví dụ dùng các giá trị đơn giản để dễ chuyển đổi giữa backend. Kiểu thời gian được biểu diễn thành chuỗi ISO-8601 có múi giờ để tránh phụ thuộc vào cách một driver serialize Java time object.

## 2. Các nhóm kiểu dữ liệu metadata

Khi thiết kế schema, hãy phân biệt kiểu dữ liệu gốc, kiểu dữ liệu có cấu trúc và kiểu dữ liệu đặc thù.

### 2.1. Chuỗi

Chuỗi phù hợp cho các thuộc tính như:

- source hoặc source_uri.
- tenant_id, owner_id và document_id.
- document_type, category, language và status.
- version, checksum hoặc content_hash.
- access_level nếu tập giá trị được kiểm soát.

Chuỗi là kiểu dễ di chuyển nhất giữa các hệ thống, nhưng cần quy ước về độ dài, encoding, chuẩn hóa và phân biệt chữ hoa/chữ thường. Với ID dùng để filter, nên chuẩn hóa định dạng ngay từ ingestion để tránh tenant-42 và Tenant-42 trở thành hai giá trị khác nhau ngoài ý muốn.

Không nên chuyển mọi kiểu dữ liệu thành chuỗi. Ví dụ page_number hoặc is_active cần giữ kiểu số hoặc boolean nếu backend hỗ trợ, vì khi đó phép so sánh số và logic đúng/sai rõ ràng hơn.

### 2.2. Số nguyên và số thực

Số thường dùng cho:

- page_number, chunk_index, revision_number.
- priority, rank hoặc score nghiệp vụ.
- timestamp dạng epoch nếu hệ thống quy định rõ đơn vị.
- kích thước tài liệu hoặc số lượng trang.

Cần thống nhất miền giá trị và độ chính xác. Java có nhiều kiểu số như Integer, Long, Float, Double và BigDecimal; backend có thể chuyển chúng về một hoặc vài kiểu số riêng. Số nguyên lớn có thể mất độ chính xác nếu bị chuyển thành số thực có độ chính xác hữu hạn.

Không dùng một field khi lúc ghi là số nhưng lúc khác lại là chuỗi, chẳng hạn page_number = 10 ở một bản ghi và page_number = "10" ở bản ghi khác. Kiểu dữ liệu không nhất quán làm filter, sort hoặc aggregation trở nên khó đoán.

### 2.3. Boolean

Boolean thích hợp cho các cờ như is_active, is_public, is_deleted hoặc requires_review. Hãy lưu true/false thực sự thay vì chuỗi "true" và "false".

Nếu một thuộc tính có nhiều trạng thái như draft, published, archived, hãy dùng chuỗi hoặc enum được chuyển thành chuỗi. Boolean chỉ phù hợp khi thuộc tính có đúng hai trạng thái có ý nghĩa.

### 2.4. Ngày giờ

Metadata thời gian thường dùng để lọc tài liệu theo ngày tạo, ngày hiệu lực hoặc ngày cập nhật. Có hai cách phổ biến:

- Chuỗi ISO-8601 có múi giờ, ví dụ 2026-11-28T09:30:00Z.
- Số nguyên epoch theo một đơn vị đã quy định, ví dụ epoch milliseconds.

Chọn một quy ước và áp dụng thống nhất. Nếu dùng epoch, tên field nên thể hiện đơn vị như created_at_epoch_ms. Nếu dùng chuỗi, luôn ghi múi giờ hoặc chuẩn hóa về UTC. Không trộn LocalDateTime không có múi giờ với Instant có múi giờ trong cùng field.

Một số backend hỗ trợ kiểu datetime riêng hoặc tự chuyển kiểu thời gian khi serialize; cần kiểm tra driver và filter API của implementation. Nếu backend chỉ hỗ trợ chuỗi và số, ứng dụng phải tự chuyển đổi nhất quán.

### 2.5. Mảng và danh sách

Danh sách có thể dùng cho tags, allowed_groups hoặc labels. Tuy nhiên, hỗ trợ array khác nhau đáng kể:

- Có backend hỗ trợ danh sách chuỗi và toán tử chứa phần tử.
- Có backend lưu array như một giá trị JSON nhưng filter chỉ hỗ trợ một số toán tử.
- Có backend yêu cầu khai báo schema hoặc index riêng cho từng trường scalar.
- Có backend không cho dùng một số kiểu collection trong filter metadata.

Nếu khả năng di chuyển quan trọng, ưu tiên các field scalar cho những điều kiện lọc cốt lõi. Chỉ dùng array khi backend mục tiêu hỗ trợ rõ ràng và ứng dụng cần truy vấn theo phần tử.

### 2.6. Object lồng nhau và JSON

Metadata có thể chứa object lồng nhau như thông tin tác giả hoặc thuộc tính nguồn. JSON linh hoạt nhưng không phải backend nào cũng hỗ trợ truy vấn sâu, index từng đường dẫn hoặc so sánh object.

Ví dụ:

~~~json
{
  "source": {
    "system": "wiki",
    "path": "security/access-control"
  }
}
~~~

Nếu chỉ cần hiển thị hoặc truy vết, object lồng nhau có thể phù hợp. Nếu cần filter thường xuyên theo source.system, hãy cân nhắc đưa thành field phẳng source_system để dễ lập chỉ mục và di chuyển.

### 2.7. Null và field vắng mặt

Null và field không tồn tại không phải lúc nào cũng có cùng ý nghĩa. Một backend có thể loại bỏ field null, backend khác lưu null như giá trị JSON; filter cho null cũng có thể khác nhau.

Với metadata dùng để filter, nên bỏ field khi không có giá trị hoặc dùng một trạng thái rõ ràng như unknown nếu nghiệp vụ cần phân biệt. Tránh lưu chuỗi rỗng hoặc "null" để thay thế null vì các cách biểu diễn này tạo ra giá trị thực và có thể khớp filter ngoài ý muốn.

## 3. Tập kiểu dữ liệu portable

Khi ứng dụng có thể chuyển giữa nhiều VectorStore, nên định nghĩa một tập kiểu portable nhỏ và có chủ đích.

| Kiểu logic | Biểu diễn Java khuyến nghị | Quy ước lưu trữ portable | Ví dụ |
|---|---|---|---|
| Text/ID | String | Chuỗi UTF-8 | tenant_id |
| Integer | Integer hoặc Long | Số nguyên trong miền được thống nhất | page_number |
| Decimal | Double hoặc BigDecimal đã kiểm tra | Số thực với độ chính xác được chấp nhận | confidence |
| Boolean | Boolean | true/false | is_active |
| Date/time | Instant hoặc String ISO-8601 | UTC ISO-8601 hoặc epoch với đơn vị rõ ràng | created_at |
| String list | List<String> | Chỉ dùng nếu backend filter hỗ trợ | tags |
| Object | Map<String, Object> | JSON có schema và giới hạn rõ | source_details |

Đối với các field dùng để filter, ưu tiên string, integer, decimal và boolean. Dùng ngày giờ theo một quy ước thống nhất. Mảng và object lồng nhau cần được kiểm tra khả năng serialize, index và filter trên từng backend.

Một schema portable không nhất thiết phải bỏ hết khả năng riêng của backend. Có thể duy trì một nhóm field chung cho logic nghiệp vụ và một vùng metadata mở rộng dành cho tính năng riêng, nhưng cần đặt tên và ranh giới rõ ràng để không vô tình phụ thuộc vào extension đó.

## 4. Giới hạn lưu trữ cần kiểm tra

Không có một giới hạn metadata duy nhất áp dụng cho mọi vector database. Giới hạn có thể đến từ model API, Spring AI integration, driver, giao thức truyền dữ liệu, schema backend, index hoặc chính sách của tài khoản.

Những nhóm giới hạn thường gặp:

| Nhóm | Câu hỏi cần kiểm tra | Hậu quả khi vượt giới hạn |
|---|---|---|
| Tổng payload | Một bản ghi được phép có bao nhiêu byte metadata và nội dung? | Request bị từ chối hoặc bản ghi không được ghi |
| Số field | Có giới hạn số key trong metadata không? | Không lưu được bản ghi hoặc field bị bỏ |
| Độ dài key | Tên field tối đa bao nhiêu ký tự/byte? | Lỗi schema hoặc lỗi validation |
| Độ dài value | Chuỗi có giới hạn độ dài không? | Từ chối, cắt hoặc tăng payload quá mức |
| Kiểu dữ liệu | Backend chấp nhận scalar, array, object, null nào? | Serialization error hoặc filter không hỗ trợ |
| Độ sâu JSON | Object lồng nhau sâu đến mức nào? | Lỗi parse, giới hạn payload hoặc không index được |
| Số chiều vector | Cột/index yêu cầu dimensions nào? | Vector không phù hợp schema |
| Index/filter | Field nào được index và toán tử nào được hỗ trợ? | Filter lỗi hoặc truy vấn chậm |
| Tốc độ ghi | Có giới hạn batch, request rate hoặc kích thước batch không? | Throttling, timeout hoặc partial failure |

Kích thước metadata có thể ảnh hưởng cả chi phí lưu trữ lẫn độ trễ truy vấn. Một object JSON rất lớn hoặc hàng trăm field không cần thiết làm tăng payload, index và công việc serialize. Chỉ lưu thông tin phục vụ filter, truy vết hoặc hiển thị kết quả.

Không nên hard-code một con số giới hạn chung vào lớp domain. Hãy lưu giới hạn theo backend và phiên bản đang triển khai trong cấu hình vận hành, sau đó xác minh với tài liệu chính thức và thử nghiệm có kiểm soát.

## 5. Khác biệt giữa các họ VectorStore

Các backend vector có mô hình metadata khác nhau. Bảng sau mô tả định hướng thiết kế; chi tiết về giới hạn, kiểu dữ liệu và filter cần xác nhận theo phiên bản server, SDK và integration thực tế.

| Backend | Mô hình metadata thường gặp | Điểm cần chú ý khi thiết kế |
|---|---|---|
| PostgreSQL + pgvector | Cột JSONB hoặc cấu trúc quan hệ bên cạnh cột vector | Kiểu JSON được lưu linh hoạt; filter có thể dùng biểu thức JSONB hoặc filter abstraction của Spring AI; index cần được thiết kế riêng |
| Pinecone | Metadata object với các scalar và một số dạng danh sách được hỗ trợ | Có giới hạn kích thước metadata theo record và quy tắc kiểu/array riêng; kiểm tra filter operators và field được index |
| Qdrant | Payload JSON gắn với point | Payload linh hoạt, hỗ trợ filter theo key và kiểu; cần tạo payload index cho field được lọc thường xuyên |
| Milvus | Scalar fields, schema collection và khả năng lưu JSON/dynamic field tùy cấu hình | Field schema, kiểu scalar, dynamic field và JSON path có hành vi riêng; cần thiết kế schema/index theo phiên bản |
| Chroma | Metadata theo record với tập kiểu scalar và điều kiện lọc riêng | Xác minh kiểu giá trị và toán tử where; không mặc định array/object lồng nhau hoạt động như JSONB |
| Redis vector search | Hash hoặc JSON document cùng vector field | Kiểu và đường dẫn filter phụ thuộc HASH/JSON; cần khai báo schema/index cho field truy vấn |
| Elasticsearch/OpenSearch vector | Document JSON với dense vector và field mapping | Mapping quyết định kiểu, analyzer và khả năng filter; field động có thể gây mapping explosion |

### 5.1. PostgreSQL và pgvector

Trong cách tích hợp phổ biến, vector được lưu ở cột vector, còn metadata có thể được lưu trong JSONB. Ví dụ cấu trúc SQL minh họa:

~~~sql
CREATE TABLE knowledge_chunks (
    id BIGSERIAL PRIMARY KEY,
    content TEXT NOT NULL,
    embedding VECTOR(1536) NOT NULL,
    metadata JSONB NOT NULL DEFAULT '{}'::jsonb
);
~~~

Ở đây vector(1536) quy định số chiều embedding, còn JSONB chứa metadata. Hai phần có schema và mục đích khác nhau: số chiều vector phải khớp model profile; metadata cần tuân thủ quy ước kiểu dữ liệu của ứng dụng.

Ví dụ ghi metadata:

~~~sql
INSERT INTO knowledge_chunks (content, embedding, metadata)
VALUES (
    'Quy trình cấp quyền truy cập',
    '[0.12, 0.34, 0.56]'::vector,
    '{
      "tenant_id": "tenant-42",
      "document_type": "policy",
      "page_number": 12,
      "is_active": true
    }'::jsonb
);
~~~

Vector trong ví dụ chỉ có ba thành phần để minh họa cú pháp; không thể chèn vào cột vector(1536) ở trên. Khi triển khai, vector phải có đúng số chiều đã khai báo.

JSONB hỗ trợ nhiều kiểu JSON, nhưng không có nghĩa mọi đường dẫn đều tự động có index. Có thể tạo GIN index cho một số kiểu truy vấn JSONB hoặc expression index cho field được lọc thường xuyên. Cú pháp filter của Spring AI cũng phụ thuộc VectorStore implementation và phiên bản; cần kiểm tra biểu thức được chuyển thành SQL như thế nào.

### 5.2. Pinecone, Qdrant và các backend payload

Một số backend lưu metadata như object đi kèm vector record. Dù object có thể linh hoạt, vẫn có giới hạn về tổng kích thước, kiểu giá trị, độ dài chuỗi và các toán tử filter.

Với Qdrant, payload index cho các field được lọc nhiều giúp tối ưu truy vấn. Với Pinecone, cần tuân thủ tập kiểu metadata và giới hạn kích thước record được công bố cho loại index/plan đang dùng. Không nên giả định một object JSON hợp lệ với PostgreSQL cũng sẽ hợp lệ nguyên trạng trên các backend này.

### 5.3. Milvus, Chroma và backend có schema riêng

Một số backend yêu cầu khai báo field trong collection schema hoặc chỉ hỗ trợ filter hiệu quả trên scalar field. Dynamic field hoặc JSON field có thể giúp linh hoạt hơn nhưng vẫn có quy tắc riêng về index và biểu thức filter.

Khi chuyển backend, cần kiểm tra:

- Field có phải khai báo trước không?
- Giá trị có thể là string, integer, float, boolean, array hay JSON object?
- Filter có hỗ trợ nested path hoặc membership không?
- Có cần tạo index riêng cho từng field không?
- Backend xử lý field vắng mặt, null và kiểu không khớp như thế nào?

## 6. Thiết kế metadata cho Spring AI

Vì Document dùng Map<String, Object>, ứng dụng nên tạo metadata qua một factory hoặc mapper thay vì để mỗi lớp tự thêm key tùy ý. Điều này giúp kiểm soát tên field, kiểu dữ liệu và quy tắc chuyển đổi.

Ví dụ một factory đơn giản:

~~~java
import java.time.Instant;
import java.util.HashMap;
import java.util.Map;

public final class DocumentMetadataFactory {

    private DocumentMetadataFactory() {
    }

    public static Map<String, Object> create(
            String tenantId,
            String source,
            String documentType,
            long pageNumber,
            boolean active,
            Instant createdAt) {

        Map<String, Object> metadata = new HashMap<>();
        metadata.put("tenant_id", requireText(tenantId, "tenantId"));
        metadata.put("source", requireText(source, "source"));
        metadata.put("document_type", requireText(documentType, "documentType"));
        metadata.put("page_number", pageNumber);
        metadata.put("is_active", active);
        metadata.put("created_at", createdAt.toString());
        return metadata;
    }

    private static String requireText(String value, String field) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException(field + " must not be blank");
        }
        return value;
    }
}
~~~

Factory giúp mọi Document có cùng tên field và cùng kiểu. Trong hệ thống thực tế, có thể bổ sung validation độ dài, tập giá trị hợp lệ, chuẩn hóa Unicode và quy tắc chuyển đổi thời gian.

Khi tạo Document, truyền metadata đã được chuẩn hóa theo API của phiên bản Spring AI đang dùng. Một số phiên bản hỗ trợ constructor nhận text và metadata; phiên bản khác có thể cung cấp builder hoặc phương thức tạo Document. Hãy dùng đúng API trong dự án.

### Quy ước đặt tên

- Dùng tên field ổn định, dễ đọc, ví dụ tenant_id, document_type, created_at.
- Tránh đổi kiểu của cùng field giữa các bản ghi.
- Tránh tên trùng với field nội bộ hoặc field đặc biệt của backend.
- Dùng namespace hoặc tiền tố cho metadata riêng của ứng dụng nếu cần.
- Định nghĩa field bắt buộc và field tùy chọn.
- Ghi rõ field nào dùng để filter, field nào chỉ phục vụ hiển thị/truy vết.

## 7. Metadata filter và index

Metadata chỉ hữu ích cho tìm kiếm có điều kiện khi VectorStore và backend hỗ trợ filter trên field đó. Ví dụ ứng dụng muốn tìm tài liệu thuộc tenant-42, đang active và là policy:

~~~text
tenant_id = "tenant-42"
AND is_active = true
AND document_type = "policy"
~~~

Đây là biểu thức logic minh họa. Cú pháp cụ thể của Spring AI filter expression và toán tử được hỗ trợ phụ thuộc VectorStore implementation.

Các kiểu dữ liệu ảnh hưởng trực tiếp đến filter:

| Kiểu | Điều kiện thường gặp | Lưu ý |
|---|---|---|
| String | bằng, khác, prefix hoặc membership tùy backend | Chuẩn hóa chữ hoa/thường và encoding |
| Number | bằng, lớn hơn, nhỏ hơn, khoảng | Tránh trộn integer và string |
| Boolean | true/false | Dùng boolean thực |
| Date/time | trước, sau, khoảng thời gian | Chọn ISO-8601 hoặc epoch nhất quán |
| Array | chứa phần tử hoặc giao tập hợp nếu hỗ trợ | Cú pháp và index khác nhau |
| Object | lọc theo đường dẫn nếu hỗ trợ | Có thể cần JSON path hoặc field phẳng |

Field được lọc thường xuyên nên có index phù hợp nếu backend hỗ trợ. Không cần index mọi metadata field: index làm tăng chi phí ghi, dung lượng và công việc cập nhật. Hãy dựa trên query pattern thực tế để chọn field cần index.

### Filter không thay thế kiểm soát truy cập

Nếu ứng dụng dùng tenant_id hoặc access_group để phân quyền, filter phải được xây dựng từ danh tính đã xác thực ở server. Không lấy trực tiếp tenant_id hoặc quyền truy cập từ nội dung query do người dùng gửi rồi tin rằng filter đó là đủ.

Thiết kế cần bảo đảm:

- Backend chỉ trả về bản ghi thuộc phạm vi người dùng được phép.
- Filter quyền truy cập được áp dụng ở mọi đường truy vấn, kể cả truy vấn nội bộ.
- Không cho người dùng tự sửa metadata phân quyền thông qua API ghi tài liệu.
- Kiểm thử trường hợp tenant A không thể truy xuất dữ liệu tenant B.
- Không ghi thông tin bí mật hoặc dữ liệu cá nhân không cần thiết vào metadata.

## 8. Kiểm tra metadata trước khi lưu

Một lớp validation nên chạy trước khi gửi Document tới VectorStore. Những kiểm tra cơ bản:

1. Key không rỗng và tuân theo quy ước tên.
2. Giá trị thuộc tập kiểu dữ liệu cho phép.
3. Chuỗi không vượt giới hạn ứng dụng đặt ra.
4. Số nằm trong miền và độ chính xác được chấp nhận.
5. Array có số phần tử và kiểu phần tử hợp lệ.
6. Object lồng nhau có độ sâu và tổng kích thước giới hạn.
7. Field bắt buộc như tenant_id và document_type luôn có giá trị.
8. Không chứa dữ liệu nhạy cảm không cần thiết.

Nên đặt giới hạn nội bộ thấp hơn giới hạn cứng của backend để có khoảng dự phòng cho serialization, encoding và metadata bổ sung. Nếu backend thay đổi giới hạn hoặc SDK thêm field hệ thống, ứng dụng vẫn có thể hoạt động trong vùng an toàn.

### Ví dụ kiểm tra tập kiểu portable

~~~java
import java.util.Map;
import java.util.Set;

public final class MetadataValidator {

    private static final Set<String> ALLOWED_KEYS = Set.of(
        "tenant_id",
        "source",
        "document_type",
        "page_number",
        "is_active",
        "created_at"
    );

    private MetadataValidator() {
    }

    public static void validate(Map<String, Object> metadata) {
        if (metadata == null) {
            throw new IllegalArgumentException("Metadata must not be null");
        }

        for (Map.Entry<String, Object> entry : metadata.entrySet()) {
            String key = entry.getKey();
            Object value = entry.getValue();

            if (key == null || !ALLOWED_KEYS.contains(key)) {
                throw new IllegalArgumentException("Unsupported metadata key: " + key);
            }

            boolean supported =
                value instanceof String
                || value instanceof Integer
                || value instanceof Long
                || value instanceof Double
                || value instanceof Boolean;

            if (!supported) {
                throw new IllegalArgumentException(
                    "Unsupported metadata type for key: " + key
                );
            }
        }
    }
}
~~~

Đây là ví dụ allowlist nhỏ cho schema portable. Trong code production, nên kiểm tra kiểu theo từng key, giới hạn độ dài chuỗi, kiểm tra giá trị hữu hạn của số thực và kiểm tra field bắt buộc. Không nên chỉ kiểm tra một danh sách kiểu chung vì page_number cần là số nguyên, còn tenant_id cần là chuỗi.

## 9. Di chuyển metadata giữa các VectorStore

Chuyển từ backend này sang backend khác cần một bước mapping, không nên serialize Map<String, Object> rồi gửi nguyên trạng mà không kiểm tra.

Một quy trình di chuyển:

1. Xuất schema metadata hiện tại: key, kiểu, độ dài, nullability và tần suất sử dụng.
2. Liệt kê các filter expression đang được ứng dụng sử dụng.
3. Đối chiếu kiểu dữ liệu và operator với backend đích.
4. Chuyển đổi kiểu ngày giờ, số, array và object theo schema portable.
5. Tạo collection/table/index mới theo giới hạn và filter capabilities của backend đích.
6. Nạp thử một tập dữ liệu đại diện, bao gồm giá trị biên và field vắng mặt.
7. Chạy lại các truy vấn filter và kiểm thử phân quyền.
8. So sánh số bản ghi, metadata sau đọc lại và chất lượng retrieval.
9. Chuyển traffic sau khi xác nhận kết quả; giữ khả năng quay lại backend cũ trong thời gian theo dõi.

Ví dụ, một backend có thể lưu created_at dưới dạng timestamp, còn backend khác chỉ nhận string. Mapper cần chuyển cả dữ liệu cũ và filter truy vấn sang cùng quy ước; nếu chỉ chuyển dữ liệu mà không chuyển filter, truy vấn theo thời gian có thể không trả kết quả.

Một backend có thể hỗ trợ array membership, trong khi backend khác không hỗ trợ. Khi đó, cần quyết định đưa array thành nhiều scalar field, dùng field phẳng riêng hoặc thực hiện một phần lọc ở ứng dụng. Cần đánh giá chi phí và tính đúng đắn trước khi chọn cách thay thế.

## 10. Các lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Lưu mọi metadata thành chuỗi | So sánh số và boolean không còn đúng kiểu | Giữ kiểu scalar phù hợp |
| Cùng key nhưng khác kiểu giữa các Document | Filter hoặc serialization lỗi, kết quả không nhất quán | Dùng schema và metadata factory |
| Đưa object lớn vào metadata | Payload và index tăng, filter khó tối ưu | Chỉ lưu field cần thiết; chuyển dữ liệu lớn sang kho nội dung |
| Dùng array mà không kiểm tra backend | Không lưu được hoặc không filter được | Xác minh array support và operator |
| Dùng null, chuỗi rỗng và field vắng mặt lẫn lộn | Điều kiện lọc khó dự đoán | Định nghĩa rõ nullability |
| Index mọi field | Tăng dung lượng và chi phí ghi | Chỉ index field theo query pattern |
| Dùng metadata filter làm cơ chế phân quyền duy nhất | Người dùng có thể truy vấn sai tenant nếu filter bị bỏ qua | Xây filter phía server và kiểm thử cách ly dữ liệu |
| Di chuyển dữ liệu nhưng không chuyển filter | Kết quả tìm kiếm khác sau migration | Version hóa và kiểm thử cả schema lẫn truy vấn |
| Không giới hạn key/value | Payload quá lớn hoặc bị backend từ chối | Validate theo schema portable và giới hạn nội bộ |

## Ghi nhớ

- Document của Spring AI có nội dung, ID và metadata; metadata được biểu diễn bằng Map<String, Object>.
- Kiểu Java hợp lệ chưa chắc được mọi VectorStore lưu hoặc filter giống nhau.
- String, integer, decimal và boolean thường là nền tảng tốt cho schema metadata portable.
- Ngày giờ cần quy ước UTC ISO-8601 hoặc epoch với đơn vị rõ ràng.
- Array, object lồng nhau, null và filter operator phải được kiểm tra theo backend.
- Giới hạn lưu trữ có thể liên quan payload, số field, độ dài key/value, kiểu dữ liệu, index và quota.
- PostgreSQL/pgvector thường kết hợp cột vector với JSONB; các backend khác có schema và payload model riêng.
- Chỉ index field có nhu cầu truy vấn thực tế; validate metadata trước khi ghi.
- Metadata filter cần được xây dựng phía server và kết hợp với kiểm soát truy cập.
- Khi đổi VectorStore, phải mapping dữ liệu và chuyển cả filter, index cùng kiểm thử phân quyền.
