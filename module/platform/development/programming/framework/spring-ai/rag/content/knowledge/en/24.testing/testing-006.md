# Kiểm thử chuỗi transformer, expander, joiner và post-processor

## Vì sao cần kiểm thử cả chuỗi retrieval?

Trong Retrieval-Augmented Generation (RAG), câu hỏi có thể đi qua nhiều bước trước khi tài liệu được đưa vào prompt. Transformer chuẩn hóa hoặc viết lại câu hỏi; expander tạo thêm truy vấn; retriever tìm ứng viên; joiner hợp nhất kết quả; post-processor lọc hoặc xếp hạng lại Document. Mỗi thành phần có thể hoạt động đúng khi kiểm thử riêng nhưng cả chuỗi vẫn sai do truyền nhầm query, sai thứ tự, mất metadata hoặc bỏ qua bước xử lý.

Ví dụ, transformer chuyển câu hỏi “Còn khi khóa bị lộ thì sao?” thành truy vấn độc lập về quy trình xử lý API key. Expander tạo thêm truy vấn về thu hồi khóa và cập nhật dịch vụ. Hai truy vấn tìm được các Document bổ sung cho nhau. Joiner hợp nhất danh sách, rồi post-processor chọn các đoạn hỗ trợ tốt nhất. Nếu post-processor nhận câu hỏi gốc thay vì câu đã chuẩn hóa, hoặc joiner không nhận đủ kết quả, context cuối có thể thiếu bằng chứng.

Spring AI cung cấp các abstraction để xây dựng chuỗi retrieval augmentation. Kiểm thử cần xác minh hợp đồng từng bước và luồng phối hợp giữa chúng:

- **QueryTransformer:** biến đổi câu hỏi trước retrieval.
- **QueryExpander:** tạo nhiều truy vấn từ một câu hỏi.
- **DocumentJoiner:** ghép các danh sách Document từ nhiều truy vấn hoặc nguồn.
- **DocumentPostProcessor:** xử lý tập Document sau retrieval, chẳng hạn lọc, rerank hoặc giới hạn số kết quả.

Trong module **SPRING_AI_RAG**, các bước này ảnh hưởng đến bằng chứng được đưa vào context, citation, độ trễ và chi phí. Bộ kiểm thử cần phát hiện lỗi chức năng, lỗi thứ tự và lỗi làm mất ranh giới bảo mật trước khi pipeline được đưa vào production.

## Phân biệt kiểm thử thành phần và kiểm thử chuỗi

Có hai lớp kiểm thử bổ sung cho nhau.

**Kiểm thử thành phần (unit/component test)** kiểm tra một transformer, expander, joiner hoặc post-processor với đầu vào xác định. Test tập trung vào hợp đồng, quy tắc biến đổi, thứ tự, deduplication, giới hạn và cách xử lý dữ liệu thiếu.

**Kiểm thử tích hợp (integration test)** xác minh các thành phần được nối đúng trong pipeline thực tế, ví dụ thông qua RetrievalAugmentationAdvisor. Test xác nhận query đã biến đổi đi đến đúng bước, các truy vấn được truy xuất, kết quả được ghép và post-processor chạy trước khi context đến ChatModel.

Một component test có thể chứng minh joiner giữ Document đầu tiên khi ID trùng. Nó không chứng minh advisor thực sự gọi joiner đó trong request. Ngược lại, integration test có thể xác minh pipeline hoạt động, nhưng nếu chỉ kiểm tra câu trả lời cuối thì khó xác định component nào gây lỗi.

| Lớp kiểm thử | Phạm vi | Câu hỏi cần trả lời |
|---|---|---|
| Unit test | Một component | Input có tạo output đúng hợp đồng không? |
| Contract test | Interface và adapter | Component có tuân thủ semantics đã thống nhất không? |
| Pipeline test | Chuỗi component | Dữ liệu đi qua đúng thứ tự và không bị mất không? |
| Integration test | Advisor, retriever và model | Wiring Spring AI thực tế có đúng không? |
| Evaluation test | Chất lượng retrieval/context | Bằng chứng cuối có đáp ứng câu hỏi không? |

Không nên dùng một test end-to-end duy nhất để thay tất cả lớp kiểm thử. Khi test thất bại, test nhỏ giúp khoanh vùng nguyên nhân; test tích hợp xác nhận các thành phần hoạt động đúng khi kết hợp.

## Xác định hợp đồng và dữ liệu vào/ra

Trước khi viết test, xác định dữ liệu mà mỗi thành phần nhận và trả về. Các abstraction trong Spring AI RAG thường làm việc với Query và Document.

| Thành phần | Đầu vào | Đầu ra | Điều cần kiểm tra |
|---|---|---|---|
| QueryTransformer | Một Query | Query đã biến đổi | Ý định và identifier được giữ, truy vấn không rỗng |
| QueryExpander | Một Query | Danh sách Query | Số lượng hợp lệ, không trùng không cần thiết, không drift |
| DocumentRetriever | Một Query | Danh sách Document | Query, filter và giới hạn được áp dụng |
| DocumentJoiner | Nhiều danh sách Document | Một danh sách Document | Thứ tự, ID trùng, provenance |
| DocumentPostProcessor | Query và danh sách Document | Danh sách đã xử lý | Lọc/rerank/topK và metadata |
| Context formatter | Danh sách Document cuối | Context gửi model | Citation, ranh giới và token budget |

Trong pipeline có expander, retriever thường được gọi cho từng Query do expander tạo. Các danh sách kết quả sau đó được chuyển đến joiner. Post-processor nhận tập đã ghép cùng query phù hợp để xử lý trước khi tạo context.

~~~mermaid
flowchart TD
    Q[Query gốc] --> T[QueryTransformer]
    T --> E[QueryExpander]
    E --> Q1[Query 1]
    E --> Q2[Query 2]
    E --> QN[Query N]
    Q1 --> R1[Retriever]
    Q2 --> R2[Retriever]
    QN --> RN[Retriever]
    R1 --> J[DocumentJoiner]
    R2 --> J
    RN --> J
    J --> P[DocumentPostProcessor]
    P --> C[Context cuối]
    C --> G[ChatModel]
~~~

Sơ đồ thể hiện luồng logic. Thứ tự và cách cấu hình cụ thể phụ thuộc phiên bản Spring AI và advisor đang dùng. Test phải dựa trên contract của phiên bản trong dự án, không giả định mọi builder hoặc thứ tự thực thi đều giống nhau.

## Chuẩn bị fixture kiểm thử

Fixture nên nhỏ, có ID ổn định và metadata đủ để quan sát việc dữ liệu đi qua pipeline. Tránh dùng tài liệu thật hoặc dữ liệu nhạy cảm trong unit test.

~~~java
import java.util.Map;

import org.springframework.ai.document.Document;
import org.springframework.ai.rag.Query;

Query originalQuery = new Query(
        "Còn khi khóa API bị lộ thì sao?"
);

Document policyChunk = new Document(
        "policy-v3-chunk-12",
        "Khóa API bị lộ phải được thu hồi theo quy trình ứng phó.",
        Map.of(
                "source_id", "api-key-policy",
                "section_path", "4.2 Thu hồi khóa",
                "tenant_id", "tenant-test"
        )
);

Document runbookChunk = new Document(
        "runbook-v2-chunk-08",
        "Sau khi thu hồi, cấp credential thay thế và cập nhật dịch vụ phụ thuộc.",
        Map.of(
                "source_id", "incident-runbook",
                "section_path", "7.1 Thay credential",
                "tenant_id", "tenant-test"
        )
);
~~~

Tạo fixture riêng cho các trường hợp: hai Document khác ID; hai Document cùng ID nhưng metadata khác nhau; metadata tùy chọn bị thiếu; Document thuộc tenant khác; danh sách rỗng; query có identifier chính xác; query có điều kiện phủ định hoặc mốc thời gian. Không dùng cùng một Document instance rồi thay đổi metadata trong nhiều test vì dễ tạo phụ thuộc thứ tự chạy.

## Kiểm thử QueryTransformer

Transformer tạo Query phù hợp hơn cho retrieval. Test cần xác minh nội dung mới rõ nghĩa nhưng vẫn bảo toàn ý định và ràng buộc của câu hỏi gốc.

Các trường hợp cần kiểm tra:

1. Câu hỏi phụ thuộc lịch sử được bổ sung chủ thể đúng.
2. Câu hỏi vốn đã độc lập không bị thay đổi không cần thiết.
3. Identifier như refreshToken, AUTH-401 hoặc tên class được giữ nguyên.
4. Điều kiện mới như “chỉ trong production” hoặc “trước ngày hiệu lực” không bị mất.
5. Đầu ra rỗng hoặc lỗi model có fallback được định nghĩa.
6. Query context cần thiết được giữ theo contract của transformer.

Ví dụ test một transformer tùy chỉnh:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.ai.rag.Query;

class ContextualQueryTransformerTest {

    @Test
    void addsMissingSubjectWithoutChangingIntent() {
        var transformer = new ContextualQueryTransformer(
                history -> "Quy trình xoay vòng API key của dịch vụ thanh toán",
                rewriteClient
        );

        Query result = transformer.transform(
                new Query("Nếu khóa cũ bị lộ thì sao?")
        );

        assertThat(result.text())
                .contains("API key")
                .contains("bị lộ");
    }
}
~~~

ContextualQueryTransformer là component minh họa do ứng dụng định nghĩa; rewriteClient được thay bằng stub hoặc mock trong test. Tên getter của Query có thể là text() hoặc API tương ứng tùy phiên bản. Test nên kiểm tra ý nghĩa và ràng buộc, không khóa cứng một câu rewrite duy nhất nếu nhiều cách diễn đạt đều hợp lệ.

Không nên chỉ assert output khác input. Một transformer có thể thay đổi câu hỏi nhưng làm mất ý định. Với tác vụ quan trọng, kiểm tra chủ thể, điều kiện, identifier và phủ định; có thể thêm bộ test mẫu do người chuyên môn gán nhãn.

## Kiểm thử QueryExpander

Expander tạo nhiều truy vấn để tăng khả năng bao phủ các cách diễn đạt hoặc khía cạnh của câu hỏi. Test cần xác minh danh sách truy vấn có giới hạn và có giá trị riêng biệt.

Các điều kiện hữu ích:

- Danh sách không null và không vượt quá giới hạn cấu hình.
- Không có query rỗng hoặc chỉ chứa khoảng trắng.
- Không tạo quá nhiều query trùng hoặc gần trùng.
- Mỗi query con vẫn liên quan đến ý định gốc.
- Identifier và ràng buộc quan trọng được giữ trong truy vấn thích hợp.
- Chính sách có bao gồm query gốc hay không được kiểm tra rõ.
- Khi expander lỗi, pipeline dùng fallback hay trả lỗi theo thiết kế.

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.ai.rag.Query;

class MultiQueryExpanderTest {

    @Test
    void expandsQuestionIntoDistinctSearchQueries() {
        Query input = new Query(
                "Xử lý API key bị lộ như thế nào?"
        );

        List<Query> expanded = expander.expand(input);

        assertThat(expanded)
                .isNotEmpty()
                .hasSizeLessThanOrEqualTo(4);

        assertThat(expanded)
                .allSatisfy(query ->
                        assertThat(query.text()).isNotBlank());

        assertThat(expanded.stream()
                .map(Query::text)
                .distinct()
                .count())
                .isEqualTo(expanded.size());
    }
}
~~~

expander là implementation được inject vào test. Giới hạn bốn truy vấn chỉ là policy minh họa. Nếu implementation được thiết kế để giữ query gốc, hãy assert điều đó; không mặc định mọi expander đều phải đưa query gốc vào danh sách.

Kiểm tra thêm question drift bằng tập mẫu: truy vấn về thu hồi khóa không được biến thành truy vấn tạo tài khoản mới; điều kiện “không xóa audit log” không được biến thành yêu cầu xóa log. Có thể dùng assertion theo keyword bắt buộc, nhưng với ngôn ngữ tự nhiên cần đánh giá ngữ nghĩa trên tập query có nhãn.

## Kiểm thử DocumentJoiner

Joiner nhận nhiều danh sách kết quả và tạo danh sách thống nhất. Với ConcatenationDocumentJoiner, test cần xác minh thứ tự và hành vi khử trùng lặp theo Document ID.

Các trường hợp cơ bản:

- Danh sách đầu vào rỗng.
- Một nguồn có kết quả, nguồn còn lại rỗng.
- Các danh sách có ID khác nhau.
- Cùng ID xuất hiện ở nhiều danh sách.
- Cùng nội dung nhưng ID khác nhau.
- Thứ tự danh sách thay đổi.
- Metadata nguồn khác nhau giữa hai bản trùng.

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.List;
import java.util.Map;

import org.junit.jupiter.api.Test;
import org.springframework.ai.document.Document;
import org.springframework.ai.rag.retrieval.join.ConcatenationDocumentJoiner;

class DocumentJoinerTest {

    @Test
    void keepsFirstDocumentWhenIdsAreDuplicated() {
        Document first = new Document(
                "shared-id",
                "Nội dung từ vector search",
                Map.of("source", "vector"));

        Document second = new Document(
                "shared-id",
                "Nội dung từ keyword search",
                Map.of("source", "keyword"));

        Document other = new Document(
                "other-id",
                "Nội dung bổ sung",
                Map.of("source", "keyword"));

        var joiner = new ConcatenationDocumentJoiner();

        List<Document> result = joiner.join(List.of(
                List.of(first),
                List.of(second, other)
        ));

        assertThat(result)
                .extracting(Document::getId)
                .containsExactly("shared-id", "other-id");

        assertThat(result.get(0).getText())
                .isEqualTo("Nội dung từ vector search");
        assertThat(result.get(0).getMetadata().get("source"))
                .isEqualTo("vector");
    }
}
~~~

Constructor Document và cách truy cập text có thể khác giữa các phiên bản Spring AI; điều chỉnh fixture theo dependency thực tế. Test cố ý cho hai bản trùng ID có metadata khác nhau để chứng minh bản xuất hiện đầu tiên được giữ và metadata không tự hợp nhất.

Với joiner tùy chỉnh, test thêm quy tắc merge provenance, score hoặc giới hạn theo nguồn. Không dùng test của ConcatenationDocumentJoiner để suy ra semantics của mọi DocumentJoiner.

## Kiểm thử DocumentPostProcessor

Post-processor xử lý danh sách Document sau retrieval/joining. Nó có thể lọc tài liệu, rerank, loại đoạn không phù hợp hoặc giới hạn số kết quả. Test nên kiểm tra cả nội dung được giữ lẫn thứ tự.

Các tình huống quan trọng:

- Document phù hợp được giữ, Document không phù hợp bị loại.
- Thứ tự sau rerank phản ánh điểm hoặc policy mong đợi.
- TopK cuối không vượt giới hạn.
- Document trùng không được đưa lại vào context nếu policy yêu cầu deduplicate.
- Metadata citation và provenance được bảo toàn.
- Danh sách rỗng được xử lý an toàn.
- Lỗi model reranker hoặc timeout theo đúng fallback policy.
- Post-processor không sửa state dùng chung giữa request.

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.ai.document.Document;
import org.springframework.ai.rag.Query;

class TopKDocumentPostProcessorTest {

    @Test
    void keepsHighestRankedDocumentsWithinLimit() {
        Query query = new Query("quy trình thu hồi API key");

        List<Document> input = List.of(
                document("d1", 0.61),
                document("d2", 0.93),
                document("d3", 0.78)
        );

        List<Document> result =
                new TopKDocumentPostProcessor(2).process(query, input);

        assertThat(result)
                .extracting(Document::getId)
                .containsExactly("d2", "d3");
    }
}
~~~

TopKDocumentPostProcessor và hàm document(...) là ví dụ component do ứng dụng định nghĩa. Nếu dùng reranker thật, mock scorer để trả điểm xác định trong unit test; không gọi provider bên ngoài cho mỗi test đơn vị. Integration test riêng mới xác minh adapter và model reranker thật.

Ngoài thứ hạng, hãy kiểm tra metadata nguồn không bị mất sau khi tạo bản Document mới. Nếu post-processor tạo Document chỉ từ text mà quên metadata, citation có thể hỏng dù nội dung vẫn đúng.

## Kiểm thử thứ tự và dữ liệu xuyên suốt chuỗi

Test chuỗi cần xác minh đầu ra của bước trước được truyền đúng sang bước sau. Có thể dùng Mockito InOrder hoặc fake component ghi lại input để kiểm tra thứ tự.

Một bộ kiểm thử contract cho chuỗi cần xác minh:

1. Transformer nhận query gốc đúng một lần.
2. Expander nhận query đã biến đổi, không phải query cũ.
3. Retriever được gọi cho từng query đã expand.
4. Joiner nhận đủ các danh sách kết quả từ retriever.
5. Post-processor nhận query phù hợp và danh sách đã join.
6. Context formatter nhận danh sách sau post-processing.
7. Citation mapping chỉ chứa Document cuối cùng được đưa vào context.

~~~java
import static org.mockito.Mockito.inOrder;

import org.junit.jupiter.api.Test;
import org.mockito.InOrder;

class RetrievalChainOrderTest {

    @Test
    void invokesComponentsInExpectedOrder() {
        chain.retrieve(originalQuery);

        InOrder order = inOrder(
                transformer,
                expander,
                retriever,
                joiner,
                postProcessor
        );

        order.verify(transformer).transform(originalQuery);
        order.verify(expander).expand(transformedQuery);
        order.verify(retriever).retrieve(firstExpandedQuery);
        order.verify(retriever).retrieve(secondExpandedQuery);
        order.verify(joiner).join(expectedCandidateLists);
        order.verify(postProcessor).process(
                transformedQuery,
                expectedJoinedDocuments
        );
    }
}
~~~

Ví dụ giả định chain là orchestrator của ứng dụng và các component đã được mock. Chữ ký của retriever và kiểu đối số joiner/post-processor cần khớp phiên bản Spring AI đang dùng. Nếu implementation xử lý retrieval song song, thứ tự gọi theo thời gian có thể không xác định; khi đó kiểm tra số lần gọi, tập query và tập kết quả, không assert thứ tự thread.

Không nên kiểm tra thứ tự gọi nội bộ không được đảm bảo bởi contract. Hãy kiểm tra quan hệ dữ liệu: joiner chỉ nhận đủ danh sách sau khi retrieval hoàn tất; post-processor nhận kết quả đã join; formatter nhận danh sách đã xử lý.

## Kiểm thử wiring của RetrievalAugmentationAdvisor

Unit test cho từng component không chứng minh builder của advisor đã nối đúng các component. Cần có integration test dùng cấu hình advisor thực tế, retriever giả hoặc vector store test và ChatModel giả.

Một test advisor có thể:

- Tạo query test xác định.
- Cấu hình transformer và expander đã kiểm soát đầu ra.
- Dùng retriever fake trả Document theo từng query.
- Dùng joiner hoặc post-processor có thể quan sát.
- Gọi ChatClient với advisor.
- Kiểm tra context cuối được đưa đến model có Document mong đợi và không chứa Document đã bị loại.

Ví dụ khung cấu hình (tên builder method và package phải đối chiếu phiên bản Spring AI của dự án):

~~~java
var advisor = RetrievalAugmentationAdvisor.builder()
        .queryTransformers(queryTransformer)
        .queryExpander(queryExpander)
        .documentRetriever(documentRetriever)
        .documentJoiner(documentJoiner)
        .documentPostProcessors(documentPostProcessor)
        .build();

String answer = ChatClient.builder(chatModel)
        .defaultAdvisors(advisor)
        .build()
        .prompt()
        .user("Câu hỏi kiểm thử")
        .call()
        .content();
~~~

Đoạn mã minh họa các điểm cấu hình trong pipeline; không bảo đảm mọi phiên bản đều có đúng các overload trên. Nếu phiên bản đang dùng không cung cấp một builder method hoặc không hỗ trợ expander tại vị trí đó, dùng API được phiên bản hỗ trợ hoặc orchestrator riêng. Test cần xác nhận hành vi runtime chứ không chỉ compile được cấu hình.

Có thể dùng ChatModel giả để ghi lại prompt/context mà không gọi provider. Với advisor tích hợp thật, kiểm tra metadata context nếu API cung cấp; nếu không, kiểm tra nội dung prompt nhận được ở model stub. Không dựa vào câu trả lời tự nhiên do model thật sinh để suy ra chắc chắn component nào đã chạy.

## Kiểm thử lỗi và fallback

Mỗi bước có thể gặp lỗi khác nhau. Cần xác định lỗi nào có thể fallback và lỗi nào phải dừng.

| Bước | Tình huống | Hành vi cần kiểm tra |
|---|---|---|
| Transformer | Model rewrite timeout | Dùng query gốc hoặc trả lỗi theo policy |
| Expander | Trả danh sách rỗng | Fallback về query đã biến đổi nếu được quy định |
| Retriever | Một nguồn timeout | Phân biệt nguồn lỗi với nguồn trả rỗng |
| Joiner | Nhận null hoặc cấu trúc sai | Fail rõ ràng, không tạo context sai |
| Post-processor | Reranker timeout | Fallback theo policy hoặc báo unavailable |
| Context formatter | Metadata thiếu | Vẫn tạo context an toàn, không tạo citation giả |

Không nên tự động bỏ qua mọi lỗi. Nếu tenant filter không tạo được, không fallback sang truy xuất không filter. Nếu post-processor là bước bắt buộc để loại dữ liệu không an toàn, lỗi của nó có thể yêu cầu fail-closed. Nếu reranker chỉ tối ưu thứ hạng, fallback về thứ tự retrieval ban đầu có thể được chấp nhận nếu policy cho phép và được ghi nhận.

Test nên xác minh loại exception, trạng thái fallback, số lần retry và không có lời gọi ngoài dự kiến. Timeout không được ghi nhận thành kết quả retrieval rỗng; hai trạng thái này có ý nghĩa vận hành khác nhau.

## Kiểm thử bảo toàn quyền và provenance

Một chuỗi retrieval có thể ghép kết quả từ nhiều nguồn. Test cần chứng minh quyền được áp dụng trước khi nội dung đi vào joiner và context. Việc post-processor loại một Document không thể thay thế authorization.

Các test bảo mật nên bao gồm:

- Mọi retriever nhận retrieval scope đã xác thực hoặc scope phù hợp theo nguồn.
- Không có Document ngoài tenant xuất hiện trong danh sách joiner nhận.
- Transformer và expander không thể sửa tenant filter hoặc quyền.
- Joiner không làm mất source ID, version và chunk ID cần cho citation.
- Post-processor không thay Document bằng bản mất metadata nguồn.
- Citation reference được gán từ tập Document cuối, không từ candidate set ban đầu.
- Hai request đồng thời không dùng chung query, scope hoặc mapping citation mutable.

Có thể tạo Document thuộc tenant A và tenant B trong fixture, sau đó xác minh adapter chỉ trả tài liệu tenant A khi scope là A. Không chỉ kiểm tra kết quả cuối cùng: kiểm tra cả dữ liệu đi vào joiner để phát hiện nội dung ngoài quyền đã vượt qua một bước trung gian.

## Kiểm thử hiệu năng và giới hạn tài nguyên

Expander có thể tăng số truy vấn; multi-source retrieval tạo nhiều call; reranker xử lý nhiều candidate. Unit test không đo đủ chi phí thực tế, nhưng có thể kiểm tra giới hạn cấu hình và số lần gọi.

Các phép đo hữu ích:

- Số query do expander tạo.
- Số lần gọi retriever và số nguồn được truy cập.
- Tổng số Document trước/sau joiner và post-processor.
- Số Document trùng bị loại.
- Số Document cuối cùng được đưa vào context.
- Số lần gọi reranker, batch size và timeout.
- Thời gian từng bước và tổng thời gian pipeline.
- Số token context và chi phí ước tính.

Đặt guardrail trong test: số query không vượt giới hạn, số nguồn fan-out không vượt policy, topK cuối không vượt ngân sách và timeout được truyền đúng. Benchmark cần chạy trên môi trường gần production với corpus và backend đại diện; không dùng unit test làm bằng chứng hiệu năng.

## Dùng test double phù hợp

Các component bên ngoài như ChatModel, embedding model, vector store hoặc API nguồn nên được thay bằng test double trong unit test. Chọn loại double theo mục tiêu:

| Test double | Khi dùng |
|---|---|
| Stub | Trả đầu ra cố định để kiểm tra luồng |
| Mock | Xác minh lời gọi và đối số |
| Fake | Cung cấp implementation đơn giản có hành vi gần thật |
| Spy | Quan sát lời gọi nhưng giữ một phần hành vi thật |

Ví dụ, transformer dùng stub để trả một Query đã biết; expander dùng stub trả hai Query; retriever fake trả Document theo map query-to-results; joiner thật được dùng để kiểm tra semantics ID; post-processor mock để xác minh nó nhận đúng danh sách. Sau đó có integration test riêng dùng implementation thực cần xác minh.

Không mock mọi thứ trong một integration test rồi gọi nó là test tích hợp. Một test có giá trị cần giữ ít nhất một phần wiring hoặc adapter thật mà nó muốn kiểm tra.

## Checklist trước khi thay đổi pipeline

Trước khi thay transformer, expander, joiner hoặc post-processor, hãy kiểm tra:

- Test transformer xác minh ý định, identifier và điều kiện được bảo toàn.
- Test expander xác minh số query, tính khác biệt và không drift.
- Test joiner xác minh thứ tự, ID trùng và provenance.
- Test post-processor xác minh thứ hạng, topK và metadata.
- Test chuỗi xác minh đầu vào của từng bước đến từ output bước trước.
- Test advisor xác minh cấu hình thực tế gọi đúng component.
- Test lỗi xác minh fallback và fail-closed theo policy.
- Test quyền xác minh không có Document ngoài scope lọt vào context.
- Test citation xác minh mapping dựa trên Document cuối.
- Test tài nguyên xác minh số query, số nguồn, token và timeout trong giới hạn.

Khi thay đổi phiên bản Spring AI, chạy lại contract test và integration test cho các abstraction đang dùng. Builder, package hoặc semantics có thể thay đổi giữa các phiên bản; test compile/runtime giúp phát hiện sớm việc wiring không còn tương thích.

## Những lỗi thường gặp

**Chỉ kiểm thử từng component.** Từng bước có thể đúng riêng nhưng dữ liệu truyền giữa chúng sai. Bổ sung pipeline test kiểm tra thứ tự và đối số.

**Chỉ kiểm thử câu trả lời cuối.** Khó xác định transformer, expander hay post-processor gây lỗi. Kiểm tra output trung gian và context cuối.

**Mock toàn bộ advisor rồi gọi là integration test.** Không xác minh wiring Spring AI thực tế. Giữ advisor và phần cần kiểm tra là implementation thật.

**Assert chính xác một câu rewrite.** Test dễ gãy khi cách diễn đạt thay đổi dù ý nghĩa vẫn đúng. Kiểm tra ý định, thực thể và ràng buộc quan trọng.

**Không kiểm tra query drift của expander.** Số truy vấn tăng nhưng có thể rời khỏi câu hỏi gốc. Dùng tập mẫu có nhãn và kiểm tra khía cạnh được bao phủ.

**Giả định joiner hợp nhất metadata.** Một joiner có thể giữ bản đầu tiên và bỏ bản trùng sau. Kiểm tra semantics ID và provenance cụ thể.

**Chỉ kiểm tra topK mà quên metadata.** Post-processor có thể giữ đúng số Document nhưng làm mất source URI hoặc chunk ID. Assert cả nội dung lẫn metadata.

**Coi timeout là danh sách rỗng.** Điều này che giấu lỗi dependency và có thể tạo câu trả lời thiếu căn cứ. Phân biệt no results với retrieval failure.

**Không kiểm tra quyền ở đầu chuỗi.** Document ngoài tenant có thể đã vào joiner hoặc prompt. Xác minh filter tại adapter và kiểm tra danh sách trung gian.

## Ghi nhớ

Kiểm thử chuỗi transformer, expander, joiner và post-processor cần kết hợp unit test, contract test và integration test. Transformer phải giữ ý định; expander phải tạo truy vấn có giới hạn và không drift; joiner phải có thứ tự và semantics ID rõ ràng; post-processor phải giữ đúng Document, thứ hạng và provenance. Pipeline test cần xác minh output mỗi bước được truyền đúng sang bước kế tiếp, còn advisor integration test xác nhận wiring thực tế. Hãy kiểm tra cả lỗi, fallback, quyền truy cập, citation và giới hạn tài nguyên để bảo đảm context cuối chỉ chứa bằng chứng hợp lệ đã được xử lý theo đúng policy.
