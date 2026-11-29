# Kiểm tra hành vi khi ghi trùng, sai số chiều và bộ lọc không được hỗ trợ

Một vector store có thể xử lý tốt luồng ghi và tìm kiếm thông thường nhưng vẫn gặp lỗi ở những tình huống biên: cùng một ID được ghi nhiều lần, vector có số chiều không khớp index hoặc filter dùng toán tử backend không hỗ trợ. Các lỗi này có thể làm dữ liệu bị nhân bản, ghi đè ngoài dự kiến, ingestion thất bại giữa batch hoặc truy vấn trả dữ liệu vượt phạm vi được phép.

Trong module **SPRING_AI_EMBEDDINGS_VECTOR_STORE**, Spring AI cung cấp abstraction VectorStore cho các thao tác thêm, xóa và tìm kiếm document. Tuy nhiên, các vector database không nhất thiết có cùng semantics cho mọi thao tác. Kiểm thử cần xác định contract của backend đang dùng, kiểm tra dữ liệu trước và sau thao tác, đồng thời bảo đảm filter không bị bỏ qua âm thầm.

## 1. Mục tiêu kiểm thử

| Tình huống | Rủi ro | Điều cần xác nhận |
|---|---|---|
| Ghi trùng ID | Sinh bản ghi trùng, ghi đè nhầm hoặc retry tạo dữ liệu khác | Hành vi của add, semantics replace-by-ID của upsert và tính idempotent |
| Sai số chiều vector | Lỗi ghi từ database, vector không thể so sánh hoặc dữ liệu không nhất quán | Vector có đúng dimension của collection/index trước khi ghi và truy vấn |
| Filter không được hỗ trợ | Backend bỏ qua điều kiện hoặc truy vấn lỗi không rõ nguyên nhân | Unsupported filter phải được từ chối rõ ràng; điều kiện được hỗ trợ phải lọc đúng dữ liệu |

Không chỉ kiểm tra method có ném exception hay không. Sau mỗi thao tác cần kiểm tra trạng thái vector store: ID nào tồn tại, nội dung nào được lưu, metadata nào còn lại, số lượng bản ghi có thay đổi không và kết quả tìm kiếm có tuân thủ filter không.

## 2. Chọn đúng tầng kiểm thử

Nên kết hợp unit test, contract test và integration test:

| Tầng | Thành phần | Mục tiêu |
|---|---|---|
| Unit test | Service điều phối VectorStore, validator dimension và filter policy | Kiểm tra logic ứng dụng, exception mapping và không gọi backend khi input sai |
| Contract test | Một bộ test dùng chung chạy trên từng VectorStore implementation | Xác nhận hành vi add/upsert/delete/search mà ứng dụng dựa vào |
| Integration test | Backend thật qua Testcontainers hoặc môi trường kiểm thử cô lập | Xác nhận SQL/schema, dimension constraint, payload/filter và semantics thực tế |
| End-to-end test | Ingestion đến retrieval | Kiểm tra ID, metadata, filter và kết quả cuối trong một luồng thực tế |

Mock hữu ích để kiểm tra service có gửi đúng ID, filter hoặc số lần gọi hay không. Nhưng mock không chứng minh database thực sự từ chối vector sai dimension hoặc backend thực thi filter như mong đợi. Những hành vi đó cần integration test với đúng vector store.

## 3. Kiểm thử ID trùng: phân biệt add và upsert

Trong Spring AI 2.1, VectorStore.add(List<Document>) thêm document và có thể tạo embedding thông qua EmbeddingModel. Hành vi khi ID đã tồn tại phụ thuộc implementation bên dưới. API cho biết backend có thể kiểm tra duplicate ID và ném exception; không được giả định mọi store đều tự thay thế bản ghi cũ.

VectorStore.upsert(List<EmbeddedDocument>) có semantics khác: caller cung cấp sẵn embedding; nếu ID đã tồn tại thì bản ghi cũ được thay thế, nếu chưa tồn tại thì tạo mới. Upsert là opt-in theo từng implementation; method mặc định ném UnsupportedOperationException. Do đó cần xác minh backend được chọn có hỗ trợ upsert trước khi dựa vào semantics này.

| Thao tác | Hành vi cần kiểm tra |
|---|---|
| add với ID mới | Tạo document và vector |
| add lặp cùng ID | Đúng contract của backend: reject, ignore hoặc replace nếu backend công bố như vậy |
| upsert với ID mới | Tạo một document |
| upsert lặp cùng ID, text thay đổi | Thay nội dung, metadata và vector của ID đó |
| Retry cùng batch upsert | Không tạo thêm bản ghi trùng |
| Hai ID khác nhau nhưng text giống nhau | Hai document vẫn độc lập nếu ID khác nhau |

Không dùng kết quả của add để suy ra semantics của upsert, và không viết một test chung mong mọi backend xử lý duplicate ID theo cùng một cách.

## 4. Test replace-by-ID với EmbeddedDocument

EmbeddedDocument ghép một Document với vector đã tính trước. Đây là đầu vào của upsert, cho phép kiểm tra thao tác ghi mà không phụ thuộc dịch vụ embedding bên ngoài.

Ví dụ kiểm tra một ID được thay thế khi upsert lần thứ hai:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.List;
import java.util.Map;

import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.junit.jupiter.api.Test;
import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.EmbeddedDocument;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;

@SpringBootTest
class VectorStoreUpsertTest {

    private final VectorStore vectorStore;

    @Autowired
    VectorStoreUpsertTest(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    @Test
    void upsertReplacesExistingId() {
        String testRun = "duplicate-id-contract";

        Document first = new Document(
            "policy-001",
            "Chính sách nghỉ phép phiên bản cũ",
            Map.of("testRun", testRun, "version", 1)
        );
        vectorStore.upsert(List.of(
            new EmbeddedDocument(first, new float[] {1.0f, 0.0f, 0.0f})
        ));

        Document replacement = new Document(
            "policy-001",
            "Chính sách nghỉ phép phiên bản mới",
            Map.of("testRun", testRun, "version", 2)
        );
        vectorStore.upsert(List.of(
            new EmbeddedDocument(replacement, new float[] {0.0f, 1.0f, 0.0f})
        ));

        List<Document> stored = vectorStore.similaritySearch(
            SearchRequest.builder()
                .query("chính sách nghỉ phép")
                .topK(20)
                .similarityThresholdAll()
                .filterExpression("testRun == 'duplicate-id-contract'")
                .build()
        );

        assertThat(stored)
            .filteredOn(document -> document.getId().equals("policy-001"))
            .singleElement()
            .satisfies(document -> {
                assertThat(document.getText())
                    .isEqualTo("Chính sách nghỉ phép phiên bản mới");
                assertThat(document.getMetadata().get("version")).isEqualTo(2);
            });
    }
}
```

Đây là contract test cho store đã hỗ trợ upsert. similarityThresholdAll() giúp đọc lại mọi bản ghi trong phạm vi test mà không phụ thuộc thứ hạng vector. Filter testRun cô lập dữ liệu của test; với backend không hỗ trợ filter này, dùng collection/table riêng hoặc dọn dữ liệu sau mỗi test.

## 5. Kiểm tra hành vi add khi trùng ID

Đối với add, test phải khớp contract của implementation. Nếu backend được cấu hình để từ chối duplicate ID, có thể viết:

```java
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import java.util.List;
import java.util.Map;

import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.junit.jupiter.api.Test;
import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.VectorStore;

@SpringBootTest
class VectorStoreAddDuplicateTest {

    private final VectorStore vectorStore;

    @Autowired
    VectorStoreAddDuplicateTest(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    @Test
    void addRejectsDuplicateIdWhenBackendContractRequiresIt() {
        Document first = new Document(
            "doc-duplicate",
            "Nội dung đầu tiên",
            Map.of("testRun", "add-duplicate")
        );
        Document second = new Document(
            "doc-duplicate",
            "Nội dung thứ hai",
            Map.of("testRun", "add-duplicate")
        );

        vectorStore.add(List.of(first));

        assertThatThrownBy(() -> vectorStore.add(List.of(second)))
            .isInstanceOf(IllegalStateException.class);
    }
}
```

IllegalStateException ở trên chỉ là ví dụ nếu adapter/backend đã định nghĩa và chuẩn hóa duplicate thành loại exception đó. Nếu backend ném DuplicateKeyException, lỗi HTTP cụ thể hoặc có semantics ignore/replace được tài liệu hóa, hãy kiểm tra đúng contract thực tế. Không ép mọi vector store phải ném cùng một exception.

Sau thao tác duplicate, cần đọc lại dữ liệu để xác minh nội dung cũ còn nguyên nếu backend reject/ignore, hoặc nội dung mới thay thế nếu backend quy định replace. Chỉ assert exception mà không kiểm tra trạng thái sau lỗi có thể bỏ sót trường hợp batch đã ghi một phần.

## 6. Retry idempotent và batch ghi một phần

Một batch có thể thất bại sau khi backend đã ghi một số point. Khi retry, nếu ID mới được sinh ngẫu nhiên cho mỗi lần chạy, hệ thống có thể tạo bản sao. Nếu dùng ID ổn định và upsert replace-by-ID, chạy lại cùng batch có thể an toàn hơn.

Các ca cần kiểm tra:

1. Upsert một batch một lần rồi upsert lại cùng batch.
2. Upsert cùng ID nhưng payload/text không đổi.
3. Upsert cùng ID với nội dung mới.
4. Giả lập lỗi sau một phần batch, sau đó retry toàn batch.
5. Xác minh số ID duy nhất và nội dung cuối sau retry.

Spring AI 2.1 có AbstractVectorStoreUpsertTests, bộ contract test dùng chung cho implementation hỗ trợ upsert. Bộ này kiểm tra replaceById, ghi qua nhiều batch, retryIdempotent, wrongDimensionRejectedBeforeWrite và round-trip content reference. Với custom vector store, có thể triển khai contract tương tự thay vì chỉ kiểm tra happy path.

## 7. Dimension của vector là một contract của collection

Embedding là một mảng số thực có số phần tử cố định. Nếu collection được tạo với dimensions = 1536, mỗi vector ghi vào và vector truy vấn phải có đúng 1536 phần tử. Vector 1535 hoặc 1537 chiều không thể so sánh trực tiếp trong cùng không gian vector.

Các nguồn dimension cần đối chiếu:

- EmbeddingModel.dimensions() — số chiều model công bố tạo ra.
- Cấu hình dimensions của vector store.
- Dimension trong schema/index/collection hiện có.
- Độ dài thực tế của từng float[] trả về từ embedding call.
- Dimension của vector query nếu ứng dụng tự tính vector truy vấn.

Không chỉ kiểm tra một lần lúc khởi động. Model endpoint có thể được cấu hình khác, dữ liệu batch có thể đến từ pipeline khác hoặc một model mới có dimension khác. Khi dùng embedding do caller cung cấp, phải kiểm tra từng vector trước khi upsert.

## 8. Kiểm tra vector rỗng, sai chiều và giá trị không hữu hạn

| Đầu vào | Kỳ vọng |
|---|---|
| null hoặc vector rỗng | Từ chối trước khi ghi |
| Số chiều nhỏ hơn collection | Từ chối, không tạo bản ghi |
| Số chiều lớn hơn collection | Từ chối, không tạo bản ghi |
| Có NaN | Từ chối |
| Có Infinity hoặc -Infinity | Từ chối |
| Dimension đúng, mọi phần tử hữu hạn | Cho phép tiếp tục |

EmbeddedDocument trong Spring AI 2.1 kiểm tra vector không rỗng và không chứa NaN hoặc vô cực khi được tạo. Store có hỗ trợ upsert và tìm kiếm bằng query embedding còn kiểm tra width của vector theo dimension cấu hình hoặc index hiện có trước khi gửi đến backend. Dù vậy, test integration vẫn cần xác nhận không có dữ liệu được ghi một phần khi dimension sai.

Ví dụ validator ở tầng ứng dụng:

```java
public final class EmbeddingDimensionValidator {

    private final int expectedDimensions;

    public EmbeddingDimensionValidator(int expectedDimensions) {
        if (expectedDimensions <= 0) {
            throw new IllegalArgumentException("expectedDimensions must be positive");
        }
        this.expectedDimensions = expectedDimensions;
    }

    public void validate(float[] vector) {
        if (vector == null || vector.length == 0) {
            throw new IllegalArgumentException("Embedding must not be empty");
        }
        if (vector.length != expectedDimensions) {
            throw new IllegalArgumentException(
                "Expected " + expectedDimensions + " dimensions but got " + vector.length
            );
        }
        for (float value : vector) {
            if (!Float.isFinite(value)) {
                throw new IllegalArgumentException("Embedding contains a non-finite value");
            }
        }
    }
}
```

Validator này không thay thế kiểm tra của vector store. Nó giúp trả lỗi rõ ràng ở boundary của ứng dụng và ngăn dữ liệu sai đi sâu vào pipeline.

## 9. Test dimension trước khi ghi

Có thể viết unit test cho validator:

```java
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.assertj.core.api.Assertions.assertThatCode;

import org.junit.jupiter.api.Test;

class EmbeddingDimensionValidatorTest {

    private final EmbeddingDimensionValidator validator =
        new EmbeddingDimensionValidator(3);

    @Test
    void acceptsExpectedDimension() {
        assertThatCode(() -> validator.validate(new float[] {0.1f, 0.2f, 0.3f}))
            .doesNotThrowAnyException();
    }

    @Test
    void rejectsShortVector() {
        assertThatThrownBy(() -> validator.validate(new float[] {0.1f, 0.2f}))
            .isInstanceOf(IllegalArgumentException.class);
    }

    @Test
    void rejectsLongVector() {
        assertThatThrownBy(() -> validator.validate(new float[] {0.1f, 0.2f, 0.3f, 0.4f}))
            .isInstanceOf(IllegalArgumentException.class);
    }

    @Test
    void rejectsNonFiniteValues() {
        assertThatThrownBy(() -> validator.validate(new float[] {0.1f, Float.NaN, 0.3f}))
            .isInstanceOf(IllegalArgumentException.class);
    }
}
```

Với integration test, gửi một EmbeddedDocument có vector sai chiều vào store đã cấu hình dimension cụ thể, xác nhận thao tác bị từ chối và đọc lại để chứng minh ID đó không tồn tại. Nếu test trên PGvector, cột vector(n) của PostgreSQL cũng là một lớp bảo vệ cuối cùng; tuy nhiên lỗi từ database có thể ít thân thiện hơn kiểm tra sớm ở application/store layer.

## 10. Thay đổi embedding model và dimension

Hai model có cùng số chiều chưa chắc tạo vector trong cùng semantic space. Đổi model có thể khiến vector cũ và vector mới không còn tương thích dù width giống nhau. Ngược lại, đổi dimension chắc chắn cần một index/schema có width tương ứng.

Test migration cần xác nhận:

- Collection/table cũ không nhận vector mới sai dimension.
- Index mới được tạo với dimension mới.
- Không trộn vector của hai model/profile trong cùng không gian nếu chúng không tương thích.
- Query embedding dùng cùng model/profile với dữ liệu được tìm.
- Cutover sang index mới chỉ sau khi backfill và kiểm tra xong.

Không sửa dimension của một collection đang có dữ liệu rồi giả định vector cũ tự chuyển đổi. Quy trình an toàn thường tạo generation/index mới, tạo lại embedding, kiểm tra retrieval rồi mới chuyển traffic.

## 11. Filter expression có tính portable nhưng không bao phủ mọi backend

Spring AI cung cấp FilterExpressionBuilder và filter string để tạo điều kiện metadata độc lập với một phần cú pháp native của vector store. Các toán tử phổ biến gồm:

- So sánh ==, !=, >, >=, <, <=.
- IN, NOT IN.
- Kết hợp AND, OR, NOT.
- Một số biểu thức null check.

Tuy nhiên, không phải vector store nào cũng triển khai đầy đủ mọi toán tử. Tài liệu Spring AI lưu ý IS NULL và IS NOT NULL chưa được hỗ trợ trong tất cả implementation. Các backend cũng có thể có tính năng native riêng như full-text, nested filter, geo filter hoặc toán tử payload đặc thù.

Vì vậy, filter chạy được trên PgVectorStore không chứng minh nó chạy được trên Qdrant, Milvus, Redis hay mọi adapter khác. Cần có capability matrix cho từng backend mà ứng dụng hỗ trợ.

## 12. Kiểm thử filter được hỗ trợ

Tạo fixture với các document khác tenant và khác trạng thái:

| ID | tenantId | status | category |
|---|---|---|---|
| a-1 | acme | PUBLISHED | policy |
| a-2 | acme | DRAFT | policy |
| b-1 | globex | PUBLISHED | policy |
| a-3 | acme | PUBLISHED | guide |

Ví dụ filter được hỗ trợ:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.List;

import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.junit.jupiter.api.Test;
import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.ai.vectorstore.filter.Filter;
import org.springframework.ai.vectorstore.filter.FilterExpressionBuilder;

@SpringBootTest
class VectorStoreFilterIntegrationTest {

    private final VectorStore vectorStore;

    @Autowired
    VectorStoreFilterIntegrationTest(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    @Test
    void combinesTenantAndStatusFilters() {
        FilterExpressionBuilder b = new FilterExpressionBuilder();
        Filter.Expression filter = b.and(
            b.eq("tenantId", "acme"),
            b.eq("status", "PUBLISHED")
        ).build();

        List<Document> results = vectorStore.similaritySearch(
            SearchRequest.builder()
                .query("quy định nhân sự")
                .topK(20)
                .similarityThresholdAll()
                .filterExpression(filter)
                .build()
        );

        assertThat(results)
            .allSatisfy(document -> {
                assertThat(document.getMetadata().get("tenantId")).isEqualTo("acme");
                assertThat(document.getMetadata().get("status")).isEqualTo("PUBLISHED");
            });
    }
}
```

Test trên kiểm tra mọi kết quả đều thỏa filter. Trong bộ test thực tế cần nạp fixture trước khi chạy và xác nhận a-1, a-3 là các ID được phép xuất hiện; a-2 và b-1 tuyệt đối không được trả về. Dùng similarityThresholdAll() để tránh ngưỡng similarity làm thay đổi tập kết quả đang kiểm tra.

## 13. Kiểm thử filter không được hỗ trợ

Ví dụ IS NULL:

```java
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.junit.jupiter.api.Test;
import org.springframework.ai.vectorstore.SearchRequest;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.ai.vectorstore.filter.Filter;
import org.springframework.ai.vectorstore.filter.FilterExpressionBuilder;

@SpringBootTest
class UnsupportedFilterIntegrationTest {

    private final VectorStore vectorStore;

    @Autowired
    UnsupportedFilterIntegrationTest(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    @Test
    void rejectsNullCheckWhenBackendDoesNotSupportIt() {
        Filter.Expression unsupported =
            new FilterExpressionBuilder().isNull("optionalField").build();

        assertThatThrownBy(() -> vectorStore.similaritySearch(
            SearchRequest.builder()
                .query("tài liệu hướng dẫn")
                .filterExpression(unsupported)
                .build()
        )).isInstanceOf(UnsupportedOperationException.class);
    }
}
```

UnsupportedOperationException ở trên chỉ là contract của adapter test minh họa. Backend thực tế có thể ném exception converter hoặc exception riêng. Hãy assert loại lỗi đã chuẩn hóa trong adapter của dự án hoặc loại exception đã xác nhận cho phiên bản backend đang dùng. Điều quan trọng là filter không được âm thầm biến mất và truy vấn không được trả kết quả ngoài điều kiện mong muốn.

Với các filter quan trọng về tenant/ACL, nếu backend không hỗ trợ một biểu thức, ứng dụng phải từ chối truy vấn hoặc chuyển sang một chiến lược được kiểm chứng. Không được tự bỏ điều kiện rồi tiếp tục tìm kiếm.

## 14. Capability matrix cho từng VectorStore

Nên ghi lại khả năng filter theo backend và phiên bản:

| Capability | PgVector | Qdrant | Milvus | Backend khác |
|---|---|---|---|---|
| Equality | Kiểm thử | Kiểm thử | Kiểm thử | Kiểm thử |
| Range | Kiểm thử | Kiểm thử | Kiểm thử | Kiểm thử |
| IN / NOT IN | Kiểm thử | Kiểm thử | Kiểm thử | Kiểm thử |
| AND / OR | Kiểm thử | Kiểm thử | Kiểm thử | Kiểm thử |
| IS NULL | Theo adapter/version | Theo adapter/version | Theo adapter/version | Theo adapter/version |
| Nested/array filter | Native/adapter-specific | Native/adapter-specific | Native/adapter-specific | Native/adapter-specific |
| Full-text/geo filter | Native/adapter-specific | Native/adapter-specific | Native/adapter-specific | Native/adapter-specific |

Bảng này là mẫu quản lý test, không phải tuyên bố mọi backend đã hỗ trợ toàn bộ tính năng. Điền kết quả sau khi chạy contract test với đúng phiên bản thư viện và server.

## 15. Không để filter bị bỏ qua âm thầm

Một lỗi nghiêm trọng là adapter không hiểu toán tử nhưng vẫn gửi query thiếu một phần điều kiện. Ví dụ ứng dụng yêu cầu:

```text
tenantId == 'acme' AND optionalField IS NULL
```

Nếu backend chỉ thực thi tenantId == 'acme' và bỏ IS NULL, kết quả vẫn có vẻ hợp lệ nhưng có thể chứa tài liệu không được phép. Kiểm thử phải phát hiện trường hợp này.

Một số nguyên tắc:

1. Validate filter capability trước khi gọi backend nếu ứng dụng biết backend không hỗ trợ toán tử.
2. Nếu backend trả lỗi chuyển đổi/unsupported, chuyển thành lỗi ứng dụng rõ ràng và không retry như lỗi transient.
3. Không fallback sang truy vấn không filter khi filter thất bại.
4. Với filter bảo mật, kiểm tra cả trường hợp dữ liệu đối chứng thuộc tenant khác.
5. Ghi metric về filter rejection và log operator/backend/version, không log dữ liệu nhạy cảm.

## 16. Dùng Testcontainers để kiểm thử backend thật

Testcontainers giúp chạy PostgreSQL có pgvector trong vòng đời integration test, không cần kết nối tới database dùng chung. Testcontainers hỗ trợ image pgvector/pgvector và JDBC URL dạng jdbc:tc:pgvector:pg16:///databaseName.

Các dependency test điển hình khi dùng Maven và Spring AI 2.1 BOM:

```xml
<dependency>
    <groupId>org.springframework.ai</groupId>
    <artifactId>spring-ai-test</artifactId>
    <scope>test</scope>
</dependency>
<dependency>
    <groupId>org.testcontainers</groupId>
    <artifactId>postgresql</artifactId>
    <scope>test</scope>
</dependency>
<dependency>
    <groupId>org.testcontainers</groupId>
    <artifactId>junit-jupiter</artifactId>
    <scope>test</scope>
</dependency>
```

Ví dụ cấu hình một store dimension 3 trong test:

```java
import org.springframework.ai.test.vectorstore.FixedDimensionEmbeddingModel;
import org.springframework.ai.vectorstore.pgvector.PgVectorStore;
import org.springframework.jdbc.core.JdbcTemplate;

PgVectorStore createTestStore(JdbcTemplate jdbcTemplate) {
    return PgVectorStore.builder(
            jdbcTemplate,
            new FixedDimensionEmbeddingModel(3)
        )
        .dimensions(3)
        .vectorTableName("vector_store_contract_test")
        .initializeSchema(true)
        .build();
}
```

FixedDimensionEmbeddingModel tạo vector xác định và không gọi dịch vụ embedding hosted, giúp test lặp lại và không phát sinh chi phí API. Test dimension phải dùng vector fixture đúng/sai chiều có chủ đích; không dùng model thật rồi phụ thuộc response bên ngoài.

Ví dụ khởi tạo container:

```java
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
class PgVectorContainerSupport {

    @Container
    static final PostgreSQLContainer<?> POSTGRES =
        new PostgreSQLContainer<>("pgvector/pgvector:pg16")
            .withDatabaseName("vector_test")
            .withUsername("test")
            .withPassword("test");
}
```

Khi tự tạo DataSource, dùng JDBC URL, username và password từ container; chạy CREATE EXTENSION IF NOT EXISTS vector nếu setup của image/schema yêu cầu. Dùng table riêng cho test, dọn dữ liệu giữa các ca và không kết nối nhầm vào database development hoặc production.

## 17. Tận dụng contract test của Spring AI

Spring AI 2.1 cung cấp hai abstract test suite hữu ích:

- BaseVectorStoreTests: các test chung cho delete theo ID, delete bằng filter và delete với filter string.
- AbstractVectorStoreUpsertTests: test replace-by-ID, ghi qua nhiều batch, retry idempotent, từ chối dimension sai trước khi ghi và content reference round-trip.

Một implementation có thể kế thừa suite phù hợp, cung cấp một VectorStore đã cấu hình trong executeTest(...) và dimension mà store yêu cầu qua embeddingDimensions(). Nhờ vậy, cùng một bộ contract có thể chạy trên nhiều backend và giúp phát hiện khác biệt khi nâng version.

Ví dụ khung test upsert:

```java
import java.util.function.Consumer;

import org.springframework.ai.test.vectorstore.AbstractVectorStoreUpsertTests;
import org.springframework.ai.vectorstore.VectorStore;

class PgVectorStoreUpsertContractTest extends AbstractVectorStoreUpsertTests {

    @Override
    protected int embeddingDimensions() {
        return 3;
    }

    @Override
    protected void executeTest(Consumer<VectorStore> testFunction) {
        VectorStore store = createIsolatedPgVectorStore();
        testFunction.accept(store);
    }

    private VectorStore createIsolatedPgVectorStore() {
        // Tạo store dùng Testcontainers, table riêng và dimension = 3.
        // Trả về PgVectorStore đã khởi tạo schema.
        throw new UnsupportedOperationException("Provide test fixture");
    }
}
```

Đây là khung tích hợp; createIsolatedPgVectorStore() cần được nối với fixture Testcontainers của dự án. Không dùng chung table với test chạy song song nếu các test có thể xóa hoặc thay đổi cùng ID.

## 18. Cô lập dữ liệu test và tránh flaky test

Vector search có thứ hạng dựa trên vector, vì vậy test không nên phụ thuộc vào một kết quả đứng đầu nếu mục tiêu là kiểm tra persistence hoặc filter. Hãy:

- Dùng ID có namespace riêng cho từng test hoặc test run.
- Dùng metadata testRunId để lọc dữ liệu test nếu backend hỗ trợ.
- Dùng similarityThresholdAll() khi kiểm tra tập dữ liệu tồn tại, không kiểm tra ranking.
- Dùng embedding xác định và vector fixture có chủ đích.
- Chờ thao tác ghi hoàn tất nếu backend thực thi bất đồng bộ.
- Xác minh trạng thái sau khi ghi thay vì chỉ dựa vào response của lệnh write.
- Dọn đúng ID do test tạo; tránh delete filter rộng có thể xóa dữ liệu test khác.
- Tạo collection/table riêng khi chạy song song hoặc kiểm tra schema khác nhau.

Không dùng vector ngẫu nhiên trong test nếu không cố định seed. Không dùng embedding model từ xa trong unit test vì latency, quota, network và model revision có thể làm kết quả thay đổi.

## 19. Ma trận kiểm thử đề xuất

| Nhóm | Ca kiểm thử | Kết quả mong đợi |
|---|---|---|
| Add | ID mới | Có đúng một document |
| Add duplicate | Cùng ID, cùng nội dung | Theo đúng contract backend |
| Add duplicate | Cùng ID, nội dung khác | Không ghi đè ngoài contract |
| Upsert | ID mới | Tạo document |
| Upsert | ID cũ, nội dung mới | Replace-by-ID |
| Retry | Gửi lại cùng batch upsert | Không nhân bản ID |
| Batch | Lỗi sau một phần batch rồi retry | Trạng thái cuối nhất quán |
| Dimension | Vector ngắn hơn index | Bị từ chối trước khi ghi |
| Dimension | Vector dài hơn index | Bị từ chối trước khi ghi |
| Dimension | Có NaN/Infinity | Bị từ chối |
| Query vector | Sai chiều so với collection | Bị từ chối, không truy vấn backend sai |
| Filter | Equality/range được hỗ trợ | Chỉ trả document thỏa điều kiện |
| Filter | Toán tử không được hỗ trợ | Lỗi rõ ràng hoặc reject ở application boundary |
| Filter | Filter tenant | Không trả document tenant khác |
| Filter | Unsupported filter trong truy vấn bảo mật | Không fallback sang truy vấn không filter |
| Version | Nâng Spring AI/backend | Contract suite vẫn pass |

## 20. Phân tích lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xác minh |
|---|---|---|
| Ghi lại cùng ID tạo thêm row | ID không ổn định hoặc backend không upsert | Đọc số ID duy nhất và kiểm tra API write đang gọi |
| add ném duplicate exception | Backend enforce unique ID | Kiểm tra trạng thái sau lỗi và dùng upsert nếu phù hợp |
| upsert báo UnsupportedOperationException | Implementation chưa opt-in | Kiểm tra danh sách backend hỗ trợ và capability của version |
| Ghi vector sai chiều thất bại ở DB | Dimension chưa được validate ở tầng store/app | Test guard trước write và kiểm tra schema |
| Query không có kết quả sau đổi model | Vector cũ và query mới khác semantic space | Xác minh model profile và dimension |
| Filter không được áp dụng | Operator/field chưa được backend hỗ trợ hoặc converter sai | Test với fixture đối chứng nhiều tenant |
| Filter trả kết quả của tenant khác | Điều kiện bị bỏ qua hoặc metadata không được ghi | Kiểm tra payload metadata và fail-closed behavior |
| Test lúc pass lúc fail | Ranking không xác định, dữ liệu dùng chung hoặc embedding không deterministic | Dùng ID cô lập, threshold all và fixed embedding |

## 21. Checklist trước khi phát hành adapter/vector store

- [ ] Đã xác định contract duplicate ID cho add.
- [ ] Đã xác minh backend có hỗ trợ upsert hay không.
- [ ] Upsert cùng ID thay thế đúng content, metadata và embedding.
- [ ] Retry batch không tạo bản ghi trùng.
- [ ] Vector rỗng, sai dimension, NaN và Infinity bị từ chối.
- [ ] Sai dimension không để lại bản ghi một phần.
- [ ] Query embedding có cùng width với collection.
- [ ] Filter operator được kiểm kê theo backend và version.
- [ ] Filter không được hỗ trợ bị reject rõ ràng, không âm thầm bỏ điều kiện.
- [ ] Test tenant/ACL chứng minh không rò rỉ kết quả.
- [ ] Integration test chạy trên backend thật bằng Testcontainers hoặc môi trường cô lập.
- [ ] Contract suite của Spring AI được chạy cho các thao tác backend hỗ trợ.
- [ ] Test data được cô lập và cleanup theo ID/namespace.

## 22. Kết luận

Kiểm thử vector store cần xác nhận contract của từng backend. add không có semantics duplicate thống nhất; upsert trong Spring AI 2.1 có replace-by-ID nhưng chỉ hoạt động trên implementation đã hỗ trợ. Dimension phải khớp với index/collection và cần được kiểm tra trước khi ghi hoặc truy vấn. Filter DSL giúp dùng chung một phần biểu thức metadata, nhưng không phải backend nào cũng hỗ trợ mọi toán tử; filter không hỗ trợ phải bị từ chối rõ ràng, đặc biệt khi dùng cho tenant hoặc ACL. Kết hợp unit test, contract test, Testcontainers và kiểm tra trạng thái sau thao tác giúp phát hiện sớm bản ghi trùng, vector sai chiều và truy vấn mất điều kiện lọc.

## Tài liệu tham khảo chính thức

- [Spring AI VectorStore API — add, upsert, delete](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/vectorstore/VectorStore.html)
- [Spring AI EmbeddedDocument API](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/vectorstore/EmbeddedDocument.html)
- [Spring AI AbstractVectorStoreUpsertTests](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/test/vectorstore/AbstractVectorStoreUpsertTests.html)
- [Spring AI FixedDimensionEmbeddingModel](https://docs.spring.io/spring-ai/docs/2.1.x/api/org/springframework/ai/test/vectorstore/FixedDimensionEmbeddingModel.html)
- [Spring AI Metadata Filters](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/rag/vector-store/filters.html)
- [Spring AI PGvector](https://docs.spring.io/spring-ai/reference/api/vectordbs/pgvector.html)
- [Spring AI 2.1 Upgrade Notes — vector dimensions and upsert](https://docs.spring.io/spring-ai/reference/2.1-SNAPSHOT/upgrading/spring-ai-2-1.html)
- [Testcontainers PostgreSQL and pgvector](https://java.testcontainers.org/modules/databases/postgres/)
