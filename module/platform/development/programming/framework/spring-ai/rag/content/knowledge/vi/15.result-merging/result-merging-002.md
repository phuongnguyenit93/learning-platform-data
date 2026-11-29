# ConcatenationDocumentJoiner và hành vi giữ kết quả trùng đầu tiên

## Vì sao cần ghép kết quả truy xuất?

Một ứng dụng Retrieval-Augmented Generation (RAG) có thể tìm tài liệu từ nhiều nhánh khác nhau. Ví dụ, hệ thống vừa tìm kiếm ngữ nghĩa bằng vector store, vừa tìm kiếm từ khóa bằng full-text search; hoặc tạo nhiều truy vấn con rồi truy xuất riêng cho từng truy vấn. Mỗi nhánh trả về một danh sách Document. Trước khi đưa bằng chứng vào prompt, ứng dụng cần kết hợp các danh sách đó thành một tập kết quả thống nhất.

Spring AI cung cấp abstraction `DocumentJoiner` cho bước kết hợp kết quả. `ConcatenationDocumentJoiner` thực hiện phép ghép theo thứ tự các danh sách đầu vào và loại bỏ Document trùng ID. Khi gặp nhiều Document có cùng ID, phần tử xuất hiện đầu tiên được giữ lại.

Hành vi này có ý nghĩa quan trọng: joiner không chọn bản có điểm số cao nhất, không hợp nhất nội dung hoặc metadata của các bản trùng và không tự đánh giá bản nào mới hơn. Kết quả phụ thuộc vào thứ tự các danh sách được truyền vào và thứ tự Document trong từng danh sách.

Trong module **SPRING_AI_RAG**, bước ghép kết quả nằm giữa truy xuất và bổ sung ngữ cảnh cho mô hình. Cách ghép ảnh hưởng đến bằng chứng được giữ, nguồn được dẫn, số token trong prompt, độ trễ và chất lượng câu trả lời.

## DocumentJoiner trong pipeline RAG

Một truy vấn có thể được chuyển thành nhiều nhánh retrieval. Ví dụ:

- Nhánh vector search tìm đoạn có ý nghĩa gần với câu hỏi.
- Nhánh keyword search tìm đoạn chứa chính xác tên API, mã lỗi hoặc thuật ngữ.
- Nhánh thứ ba tìm trong một kho tài liệu chuyên biệt.
- Các truy vấn con tìm từng khía cạnh của một câu hỏi phức hợp.

Mỗi nhánh tạo ra một danh sách Document. DocumentJoiner nhận các danh sách đó và tạo một danh sách kết hợp để pipeline tiếp tục xử lý.

~~~mermaid
flowchart TD
    Q[Câu hỏi người dùng] --> T[Chuyển đổi hoặc tách truy vấn]
    T --> V[Vector retrieval]
    T --> K[Keyword retrieval]
    T --> S[Retrieval từ nguồn chuyên biệt]
    V --> RV[Danh sách Document A]
    K --> RK[Danh sách Document B]
    S --> RS[Danh sách Document C]
    RV --> J[ConcatenationDocumentJoiner]
    RK --> J
    RS --> J
    J --> D[Danh sách đã ghép và loại trùng ID]
    D --> P[Hậu xử lý hoặc reranking]
    P --> C[Context cho ChatModel]
~~~

Joiner không thay thế retriever. Retriever tìm tài liệu trong một nguồn hoặc theo một chiến lược; joiner kết hợp những kết quả đã được retriever trả về. Nó cũng không thay thế reranker: ghép danh sách và xếp hạng lại là hai trách nhiệm riêng.

## Cách ConcatenationDocumentJoiner giữ kết quả

Giả sử hai nhánh trả về:

| Thứ tự | Nhánh vector | Nhánh keyword |
|---:|---|---|
| 1 | ID `doc-10`, nội dung A | ID `doc-20`, nội dung C |
| 2 | ID `doc-11`, nội dung B | ID `doc-10`, nội dung A' |
| 3 | ID `doc-12`, nội dung D | ID `doc-21`, nội dung E |

Khi ghép theo thứ tự vector trước, keyword sau, kết quả logic là:

| Vị trí kết quả | Document được giữ | Lý do |
|---:|---|---|
| 1 | `doc-10` từ nhánh vector | Lần đầu xuất hiện |
| 2 | `doc-11` từ nhánh vector | ID chưa xuất hiện |
| 3 | `doc-12` từ nhánh vector | ID chưa xuất hiện |
| 4 | `doc-20` từ nhánh keyword | ID chưa xuất hiện |
| 5 | `doc-21` từ nhánh keyword | ID chưa xuất hiện |
| Bỏ qua | `doc-10` từ nhánh keyword | ID đã xuất hiện; giữ bản đầu tiên |

Kết quả không chứa hai bản `doc-10`. Nội dung và metadata của bản đầu tiên được giữ; bản trùng đến sau không ghi đè hoặc bổ sung vào bản đã có.

Có thể mô tả quy tắc bằng các bước:

1. Duyệt danh sách kết quả theo thứ tự được truyền vào joiner.
2. Với mỗi Document, kiểm tra ID của nó đã xuất hiện trong kết quả chưa.
3. Nếu ID chưa xuất hiện, thêm Document vào kết quả.
4. Nếu ID đã xuất hiện, bỏ qua Document hiện tại.
5. Giữ thứ tự xuất hiện đầu tiên của các ID duy nhất.

Do đó, thứ tự đầu vào chính là một phần của chính sách ưu tiên. Nếu nhánh vector đứng trước nhánh keyword, bản trùng từ vector được giữ. Nếu đổi thứ tự hai danh sách, bản trùng từ keyword có thể trở thành bản được giữ.

## Dùng ConcatenationDocumentJoiner

API của Spring AI cung cấp `ConcatenationDocumentJoiner` để thực hiện việc ghép các danh sách Document. Ví dụ dưới đây giả định hai retriever đã hoàn tất và trả về kết quả:

~~~java
import java.util.List;

import org.springframework.ai.document.Document;
import org.springframework.ai.rag.retrieval.join.ConcatenationDocumentJoiner;
import org.springframework.ai.rag.retrieval.join.DocumentJoiner;

List<Document> vectorResults = vectorRetriever.retrieve(query);
List<Document> keywordResults = keywordRetriever.retrieve(query);

DocumentJoiner joiner = new ConcatenationDocumentJoiner();

List<Document> mergedDocuments = joiner.join(
        List.of(vectorResults, keywordResults));
~~~

`vectorRetriever` và `keywordRetriever` đại diện cho các thành phần truy xuất của ứng dụng. Cách gọi `retrieve` phụ thuộc interface hoặc adapter được sử dụng; điểm chính của ví dụ là truyền danh sách các danh sách Document vào joiner.

Nếu chỉ có một nguồn truy xuất, thường không cần bước ghép. Khi có nhiều nguồn hoặc nhiều truy vấn con, có thể truyền thêm danh sách theo thứ tự ưu tiên mong muốn:

~~~java
List<Document> mergedDocuments = joiner.join(
        List.of(
                vectorResults,
                keywordResults,
                policyResults
        ));
~~~

Trong ví dụ này, vector results được xét trước, sau đó keyword results và cuối cùng policy results. Nếu một ID xuất hiện ở nhiều danh sách, bản đầu tiên theo thứ tự đó được giữ.

Tên package và API có thể thay đổi theo phiên bản Spring AI. Hãy đối chiếu dependency của dự án khi tích hợp, đặc biệt là package của `DocumentJoiner` và chữ ký phương thức `join`.

## ID quyết định thế nào là trùng?

Quy tắc loại trùng của ConcatenationDocumentJoiner dựa trên định danh Document. Hai Document có cùng nội dung văn bản nhưng ID khác nhau vẫn có thể cùng xuất hiện trong kết quả. Ngược lại, hai Document có cùng ID được xem là cùng một định danh và bản xuất hiện đầu tiên được giữ, kể cả khi nội dung hoặc metadata của chúng khác nhau.

| Document A | Document B | Kết quả theo ID |
|---|---|---|
| Cùng ID, cùng nội dung | Cùng ID, cùng nội dung | Giữ A |
| Cùng ID, nội dung khác nhau | Cùng ID, nội dung khác nhau | Giữ A; bỏ B |
| ID khác nhau, cùng nội dung | ID khác nhau, cùng nội dung | Giữ cả hai |
| ID khác nhau, nội dung khác nhau | ID khác nhau, nội dung khác nhau | Giữ cả hai |

Điều này khiến cách tạo ID trong bước ingest trở nên quan trọng. Nếu cùng một chunk được lập chỉ mục vào nhiều nguồn hoặc được tìm thấy qua nhiều nhánh, ứng dụng nên dùng một ID ổn định và nhất quán khi muốn joiner nhận ra đó là cùng Document.

Một ID có thể được xây dựng từ định danh tài liệu nguồn, phiên bản và vị trí chunk, chẳng hạn:

~~~text
<source-id>:<document-version>:<chunk-index>
~~~

Đây là quy ước minh họa, không phải định dạng bắt buộc của Spring AI. Khi nội dung hoặc phiên bản thay đổi, cần quyết định rõ đó là cùng một tài nguyên được cập nhật hay một phiên bản riêng cần được giữ lại. Nếu phiên bản cũ và mới phải cùng tồn tại để phục vụ truy vấn theo thời điểm, định danh nên phân biệt phiên bản.

Không nên tạo ID ngẫu nhiên mới cho cùng một chunk ở mỗi lần ingest nếu mục tiêu là khử trùng lặp xuyên nguồn. Nếu mỗi lần nạp tạo ID khác nhau, joiner không thể nhận ra các bản đó trùng nhau chỉ dựa trên nội dung.

## Bản đầu tiên được giữ: hệ quả với nội dung và metadata

Giả sử vector search và keyword search cùng tìm thấy một chunk, nhưng mỗi adapter gắn metadata khác nhau:

~~~text
Bản từ vector:
  id: policy-2026-03:chunk-04
  text: "Khóa bị lộ phải được thu hồi..."
  metadata.source: "vector-index"

Bản từ keyword:
  id: policy-2026-03:chunk-04
  text: "Khóa bị lộ phải được thu hồi..."
  metadata.source: "policy-search"
  metadata.highlight: "thu hồi"
~~~

Nếu bản vector xuất hiện trước, joiner giữ Document từ vector. Metadata `highlight` chỉ có ở bản keyword sẽ không tự động được nhập vào Document được giữ. Tương tự, nếu nội dung của hai bản khác nhau, joiner không so sánh để chọn bản đầy đủ hơn.

Vì vậy, cần thống nhất cách tạo Document ở các nhánh:

- Dùng ID ổn định cho cùng một chunk nguồn.
- Giữ nội dung và metadata cốt lõi nhất quán giữa các adapter.
- Đặt thông tin provenance theo cấu trúc có thể truy nguyên.
- Nếu cần lưu mọi nguồn đã tìm thấy cùng một nội dung, hãy dùng joiner tùy chỉnh để hợp nhất metadata hoặc lưu danh sách nguồn.
- Nếu cần chọn bản có chất lượng cao nhất, hãy xếp hạng hoặc chọn trước khi khử trùng lặp.

ConcatenationDocumentJoiner phù hợp khi chính sách mong muốn là “giữ bản đầu tiên”. Nếu yêu cầu nghiệp vụ cần hợp nhất nội dung, cộng dồn score hoặc lưu provenance từ tất cả nguồn, cần một chiến lược khác.

## Thứ tự danh sách tạo ra thứ tự ưu tiên

Vì bản đầu tiên được giữ, thứ tự danh sách đầu vào ảnh hưởng đến bản nào thắng khi trùng ID. Thứ tự Document bên trong từng danh sách cũng ảnh hưởng tương tự.

Ví dụ:

~~~java
List<Document> mergedVectorFirst = joiner.join(
        List.of(vectorResults, keywordResults));

List<Document> mergedKeywordFirst = joiner.join(
        List.of(keywordResults, vectorResults));
~~~

Nếu hai nhánh cùng trả về một ID nhưng nội dung hoặc metadata khác nhau, hai kết quả ghép có thể giữ các bản khác nhau. Đây là lý do không nên xem thứ tự danh sách là chi tiết triển khai ngẫu nhiên.

Có thể dùng thứ tự đầu vào để thể hiện ưu tiên nguồn đã được xác định trước, chẳng hạn:

1. Tài liệu chính sách đã phê duyệt.
2. Tài liệu hướng dẫn nội bộ.
3. Kết quả tìm kiếm tổng quát.

Tuy nhiên, thứ tự ưu tiên nguồn không đồng nghĩa với xếp hạng mức độ liên quan. Nếu một tài liệu chính sách được đặt trước, nó có thể thắng một bản trùng ID từ nguồn khác ngay cả khi bản sau có score retrieval cao hơn. Hãy quyết định rõ mục tiêu là ưu tiên nguồn, ưu tiên thứ hạng hay ưu tiên bản đầy đủ nhất.

## ConcatenationDocumentJoiner không làm gì?

Joiner có phạm vi hẹp. Không nên kỳ vọng nó tự thực hiện các công việc sau:

- **Không xếp hạng lại:** thứ tự kết quả dựa trên thứ tự đầu vào, không phải điểm liên quan toàn cục giữa các retriever.
- **Không hợp nhất score:** score của các nhánh không tự được chuẩn hóa hoặc cộng lại.
- **Không gộp metadata:** metadata từ bản trùng xuất hiện sau không được tự động nhập vào bản đầu.
- **Không so sánh nội dung:** hai đoạn giống nhau nhưng ID khác vẫn có thể được giữ cả hai.
- **Không giới hạn topK toàn cục:** joiner không tự đảm bảo danh sách cuối có tối đa K phần tử.
- **Không kiểm tra quyền truy cập:** filter và authorization phải được áp dụng tại từng nguồn truy xuất trước khi Document được trả về.
- **Không bảo đảm chất lượng bằng chứng:** kết quả đã ghép vẫn cần hậu xử lý và đánh giá.

Nếu tổng số Document từ các nhánh lớn, kết quả sau ghép có thể vượt topK của từng retriever. Ví dụ ba nhánh mỗi nhánh trả tối đa năm Document có thể tạo ra tối đa mười lăm ID khác nhau sau khi ghép. Nếu prompt chỉ có ngân sách cho một số chunk nhỏ hơn, cần bước reranking hoặc giới hạn context sau joiner.

## Khi nào cần joiner tùy chỉnh?

ConcatenationDocumentJoiner phù hợp khi:

- Các nhánh trả về cùng kiểu Document.
- ID được chuẩn hóa và có thể dùng để nhận diện bản trùng.
- Ứng dụng muốn giữ thứ tự nguồn và bản đầu tiên.
- Không cần hợp nhất score hoặc metadata giữa các bản trùng.

Cân nhắc joiner tùy chỉnh khi:

- Cần giữ tất cả URI hoặc nguồn dẫn của cùng một chunk.
- Cần hợp nhất metadata, ví dụ danh sách retriever đã tìm thấy Document.
- Cần chọn bản có phiên bản mới nhất hoặc nội dung đầy đủ nhất.
- Cần kết hợp điểm từ nhiều chiến lược retrieval.
- Cần giới hạn số kết quả theo nguồn hoặc theo nhóm tài liệu.
- Cần ưu tiên nguồn có thẩm quyền và mức độ liên quan theo một chính sách phức tạp.

Ví dụ, một joiner tùy chỉnh có thể nhóm Document theo ID, giữ nội dung chuẩn từ kho tài liệu gốc và thêm danh sách `retrieved_from` chứa các nhánh đã tìm thấy tài liệu đó. Cách làm này hữu ích cho observability và citation, nhưng phải xác định rõ nguồn nào được tin cậy và cách xử lý metadata xung đột.

Không nên dùng joiner tùy chỉnh chỉ để thay đổi thứ tự hiển thị nếu một bước sort hoặc rerank phía sau đã giải quyết được. Giữ trách nhiệm ghép, xếp hạng và tạo context riêng biệt giúp pipeline dễ kiểm thử.

## Kiểm thử hành vi giữ bản trùng đầu tiên

Nên có kiểm thử xác nhận ba đặc tính: ID duy nhất chỉ xuất hiện một lần, thứ tự xuất hiện đầu tiên được giữ và nội dung/metadata của bản đầu không bị bản sau ghi đè.

Ví dụ minh họa với JUnit:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.List;
import java.util.Map;

import org.junit.jupiter.api.Test;
import org.springframework.ai.document.Document;
import org.springframework.ai.rag.retrieval.join.ConcatenationDocumentJoiner;

class ConcatenationDocumentJoinerTest {

    @Test
    void keepsFirstDocumentForDuplicateId() {
        Document first = new Document(
                "shared-id",
                "Nội dung từ vector",
                Map.of("source", "vector"));

        Document second = new Document(
                "other-id",
                "Nội dung riêng",
                Map.of("source", "keyword"));

        Document duplicate = new Document(
                "shared-id",
                "Nội dung từ keyword",
                Map.of("source", "keyword"));

        var joiner = new ConcatenationDocumentJoiner();

        List<Document> result = joiner.join(List.of(
                List.of(first, second),
                List.of(duplicate)));

        assertEquals(
                List.of("shared-id", "other-id"),
                result.stream().map(Document::getId).toList());

        assertEquals("Nội dung từ vector", result.get(0).getText());
        assertEquals("vector", result.get(0).getMetadata().get("source"));
    }
}
~~~

Constructor của Document và chữ ký API có thể thay đổi theo phiên bản Spring AI; điều chỉnh phần tạo fixture theo dependency thực tế. Kiểm thử cần giữ hai Document trùng ID nhưng khác nội dung và metadata để chứng minh bản thứ hai không ghi đè bản đầu.

Nên bổ sung các trường hợp:

- Danh sách đầu vào rỗng.
- Một danh sách rỗng xen giữa các danh sách có kết quả.
- Nhiều danh sách cùng chứa một ID.
- Cùng nội dung nhưng ID khác nhau.
- Đổi thứ tự các danh sách để xác minh bản được giữ thay đổi theo thứ tự đầu vào.
- Metadata nguồn khác nhau để xác minh không có hành vi merge ngầm.

## Đánh giá ảnh hưởng đến chất lượng RAG

Việc loại bản trùng giúp giảm context lặp và tiết kiệm token. Tuy nhiên, nếu các nhánh tìm kiếm có kết quả bổ sung cho nhau, thứ tự ưu tiên không phù hợp có thể làm mất metadata hoặc bản nội dung mong muốn.

Nên đo:

- Số Document trước và sau khi ghép.
- Số ID duy nhất và tỷ lệ bản trùng.
- Nhánh nào cung cấp bản đầu tiên cho các ID xuất hiện nhiều lần.
- Số chunk còn lại sau reranking hoặc giới hạn context.
- Recall@K và Precision@K trước/sau khi ghép, nếu có nhãn đánh giá.
- Số token context, độ trễ và tỷ lệ citation hợp lệ.

Không dùng nội dung hoặc ID tài liệu nhạy cảm làm label metric. Có thể ghi loại nguồn, số lượng và trạng thái ghép để theo dõi. Khi cần điều tra một kết quả cụ thể, lưu trace có kiểm soát để biết thứ tự các nhánh và ID nào đã bị loại do trùng.

Citation cần được tạo từ Document thực sự được đưa vào context. Nếu joiner giữ bản đầu tiên, metadata citation của bản đó là metadata còn lại trong danh sách. Nếu muốn hiển thị tất cả nguồn đã tìm thấy cùng nội dung, cần chủ động hợp nhất provenance trước khi tạo citation.

## Những lỗi thường gặp

**Cho rằng joiner giữ bản có score cao nhất.** ConcatenationDocumentJoiner giữ lần xuất hiện đầu tiên theo ID. Hãy sắp xếp nguồn đầu vào theo chính sách ưu tiên hoặc dùng reranker/joiner khác.

**Cho rằng hai đoạn cùng nội dung tự động bị loại trùng.** Việc nhận diện trùng dựa trên ID, không phải so sánh ngữ nghĩa hoặc văn bản. Cần chuẩn hóa ID nếu muốn khử trùng lặp xuyên nguồn.

**Dùng ID ngẫu nhiên cho cùng một chunk ở mỗi nguồn.** Joiner sẽ xem chúng là các Document khác nhau. Hãy tạo ID ổn định theo tài liệu, phiên bản và vị trí chunk.

**Kỳ vọng metadata được hợp nhất.** Bản xuất hiện sau bị bỏ qua, nên metadata riêng của nó không được thêm vào bản đầu. Dùng joiner tùy chỉnh nếu cần provenance tổng hợp.

**Cho rằng topK của mỗi retriever là topK cuối cùng.** Ghép nhiều danh sách có thể tạo nhiều kết quả hơn giới hạn của một nhánh. Thêm bước rerank hoặc giới hạn context sau khi ghép.

**Không kiểm soát thứ tự đầu vào.** Khi cùng ID có nhiều bản khác nhau, kết quả thay đổi theo thứ tự danh sách. Xác định và kiểm thử thứ tự ưu tiên.

**Dùng joiner thay cho kiểm soát quyền.** Việc loại trùng không bảo vệ dữ liệu tenant. Mỗi retriever phải áp dụng authorization và filter trước khi trả Document.

## Ghi nhớ

ConcatenationDocumentJoiner ghép các danh sách Document theo thứ tự đầu vào và giữ lại lần xuất hiện đầu tiên của mỗi ID. Các bản trùng ID đến sau bị bỏ qua; nội dung và metadata của chúng không được tự động hợp nhất. Vì vậy, ứng dụng cần tạo ID ổn định cho cùng một chunk, kiểm soát thứ tự các nhánh retrieval và quyết định rõ có cần giữ provenance từ nhiều nguồn hay không. Joiner chỉ thực hiện ghép và khử trùng lặp theo ID; xếp hạng, kiểm soát quyền, giới hạn context và đánh giá chất lượng vẫn là trách nhiệm của các bước khác trong pipeline RAG.
