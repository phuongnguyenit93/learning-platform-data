# Nhập bộ tài liệu Markdown và PDF có nguồn dẫn, số trang và phiên bản

Trong module **SPRING_AI_EMBEDDINGS_VECTOR_STORE**, Spring AI sử dụng **EmbeddingModel** để chuyển nội dung thành vector và **VectorStore** để lưu trữ, lọc và tìm kiếm theo mức tương đồng ngữ nghĩa. Bài thực hành này xây dựng một pipeline nhập hai loại tài liệu phổ biến là Markdown và PDF. Mỗi chunk được lưu cùng thông tin nguồn, vị trí trong tài liệu và phiên bản để kết quả truy xuất có thể dẫn lại chính xác đến tệp gốc.

Một hệ thống RAG chỉ trả lời đúng nội dung là chưa đủ. Người đọc cần biết câu trả lời đến từ tài liệu nào, phiên bản nào và ở đâu trong tài liệu. Với PDF, vị trí thường là số trang. Với Markdown, tài liệu không có khái niệm trang ổn định nên cần lưu đường dẫn heading và khoảng dòng hoặc anchor. Nếu không giữ các thông tin này từ lúc trích xuất, ứng dụng rất khó khôi phục chúng chính xác sau khi nội dung đã bị chia nhỏ và đưa vào VectorStore.

## 1. Kết quả cần đạt

Sau bài thực hành, pipeline có thể:

1. Nhận một thư mục tài liệu Markdown và PDF.
2. Tạo một định danh ổn định cho mỗi nguồn và một phiên bản bất biến cho mỗi lần thay đổi nội dung.
3. Trích xuất PDF theo từng trang; trích xuất Markdown theo heading và vị trí dòng.
4. Chia nội dung thành chunk nhưng giữ lại locator của đoạn nguồn.
5. Gắn metadata vào từng Document trước khi gọi VectorStore.
6. Tạo embedding và lưu vector cùng nội dung, metadata và định danh chunk.
7. Truy xuất các chunk phù hợp và hiển thị citation có tên tài liệu, phiên bản, trang hoặc heading/dòng.
8. Nhập phiên bản mới mà không trộn lẫn kết quả cũ và mới hoặc làm mất khả năng truy vết.

Một cấu trúc thư mục minh họa:

~~~text
knowledge/
  operations/
    deployment-guide.md
    incident-response.pdf
  product/
    vector-search.md
    architecture.pdf
~~~

Markdown và PDF trong ví dụ là tài liệu nguồn. Ứng dụng không nên phụ thuộc vào tên tệp để xác định quyền truy cập hoặc phiên bản. Hãy quản lý các thuộc tính đó trong một source catalog hoặc manifest có kiểm soát.

## 2. Thiết kế metadata và quy tắc định vị nguồn

Metadata là phần quan trọng nhất để tạo citation đáng tin cậy. Hãy xác định một hợp đồng metadata trước khi xây parser và chunker.

| Trường metadata | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| source_id | Định danh ổn định của tài liệu qua các phiên bản | doc-ops-1042 |
| source_title | Tên hiển thị của tài liệu | Incident Response Guide |
| source_type | Loại nguồn | pdf hoặc markdown |
| source_uri | Tham chiếu nội bộ đến nguồn | source://operations/incident-response |
| source_version | Phiên bản bất biến của nội dung | v3 hoặc mã revision |
| content_sha256 | Hash nội dung nguồn đã chuẩn hóa | SHA-256 dạng hex |
| tenant_id | Phạm vi dữ liệu | tenant-a |
| page_number | Số trang vật lý trong PDF, bắt đầu từ 1 | 12 |
| printed_page_label | Nhãn trang in trong tài liệu nếu xác định được | 10 |
| heading_path | Đường dẫn heading trong Markdown | Vận hành > Khôi phục |
| line_start / line_end | Khoảng dòng trong Markdown | 80 / 112 |
| chunk_index | Vị trí chunk trong locator hiện tại | 2 |
| chunk_id | Định danh ổn định của chunk | SHA-256 hoặc UUID xác định |
| parser_version | Phiên bản bộ trích xuất | pdf-parser-2 |
| chunker_version | Phiên bản quy tắc chia chunk | token-chunker-3 |
| embedding_model | Model đã tạo vector | Tên model và revision |
| embedding_dimensions | Số chiều vector | 1536 |
| ingest_batch_id | Đợt nhập dữ liệu | batch-2026-11-01-01 |

Không phải mọi trường đều phải được trả ra cho người dùng. Một số trường như tenant ID, URI nội bộ, đường dẫn lưu trữ và hash chỉ phục vụ vận hành. Khi hiển thị citation, ứng dụng nên lấy tên nguồn và liên kết an toàn từ source catalog sau khi kiểm tra quyền truy cập.

### Quy tắc locator cho PDF

PDF được trích xuất theo từng trang. Mỗi đoạn văn bản sau bước trích xuất phải giữ số trang vật lý trong tệp, tính từ 1. Không dùng số trang in ở chân trang làm khóa định vị duy nhất vì tài liệu có thể có trang bìa, trang đánh số La Mã hoặc số trang in bắt đầu từ một vị trí khác.

Ví dụ metadata:

~~~yaml
source_type: pdf
source_id: doc-ops-1042
source_version: v3
page_number: 12
printed_page_label: "10"
~~~

Nếu một trang PDF được chia thành nhiều chunk, mọi chunk đều giữ cùng page_number và có chunk_index riêng. Đối với chunk đi qua ranh giới trang, citation phải thể hiện page_start và page_end; trong bài thực hành này ta chọn chia độc lập theo từng trang để locator luôn đơn giản và chính xác.

PDF scan có thể không chứa lớp văn bản. Khi đó cần OCR trước khi chunking. Ghi nhận parser/OCR version và trạng thái OCR trong manifest để có thể giải thích vì sao nội dung trích xuất khác giữa các lần nhập. Không tự suy ra số trang từ số đoạn OCR.

### Quy tắc locator cho Markdown

Markdown không có số trang ổn định. Citation nên dùng heading path và khoảng dòng của nội dung gốc. Nếu tài liệu được quản lý bằng Git, có thể kèm commit hoặc revision để người đọc mở đúng phiên bản.

~~~yaml
source_type: markdown
source_id: doc-product-203
source_version: "git:8a4c21d"
heading_path: "Vector Search > Metadata Filter"
line_start: 80
line_end: 112
~~~

Parser nên đọc cấu trúc Markdown để nhận biết heading và source span. Nếu chunker chia nhỏ một section, cần tính line_start và line_end riêng cho từng chunk dựa trên source span của đoạn văn. Chỉ lưu heading của cả section mà không lưu vị trí chunk sẽ làm citation quá rộng. Nếu parser không cung cấp vị trí dòng đáng tin cậy, hãy dùng heading path và anchor ổn định, đồng thời ghi rõ rằng citation không có số dòng.

## 3. Quản lý định danh và phiên bản tài liệu

Tách định danh tài liệu khỏi phiên bản:

- **source_id** giữ nguyên khi cùng một tài liệu được cập nhật.
- **source_version** thay đổi khi nội dung hoặc cách biểu diễn nguồn được phát hành thành phiên bản mới.
- **content_sha256** xác nhận nội dung đầu vào của phiên bản.
- **chunk_id** xác định một chunk trong một phiên bản và locator cụ thể.

Nếu nguồn đến từ Git, commit hash có thể là source_version. Nếu nguồn đến từ hệ thống quản lý tài liệu, dùng revision ID do hệ thống đó cấp. Với tệp không có revision, có thể dùng SHA-256 của nội dung byte hoặc nội dung chuẩn hóa theo một quy tắc được ghi lại. Không dùng thời điểm ingest làm phiên bản nội dung vì cùng một tệp có thể bị nhập lại nhiều lần mà không thay đổi.

Một chunk ID có thể được tạo từ tổ hợp tenant, source_id, source_version, locator, chunk_index và hash của nội dung chunk. Cách này giúp retry cùng một phiên bản tạo ra cùng ID, đồng thời tránh ghi đè nhầm chunk của phiên bản khác. Hàm hash phải dùng biểu diễn đầu vào canonical, có dấu phân tách rõ ràng và không nhập nhằng thứ tự trường.

Nên quản lý trạng thái phiên bản trong manifest:

| Trạng thái | Ý nghĩa |
| --- | --- |
| STAGING | Đã tạo phiên bản và đang trích xuất/chia chunk |
| INDEXING | Đang tạo embedding và ghi VectorStore |
| VALIDATED | Đã kiểm tra số trang, chunk, metadata và khả năng truy xuất |
| ACTIVE | Phiên bản được phép dùng cho truy vấn hiện hành |
| RETIRED | Phiên bản cũ đã ngừng phục vụ nhưng còn được giữ theo chính sách |
| FAILED | Đợt nhập thất bại và cần được làm sạch hoặc tiếp tục phục hồi |

Không đánh dấu ACTIVE ngay khi bắt đầu ghi vector. Chỉ chuyển trạng thái sau khi toàn bộ tài liệu đã được xử lý, số lượng chunk được đối chiếu và các kiểm tra bắt buộc đều đạt. Source catalog là nơi xác định phiên bản đang hoạt động; metadata trong VectorStore giúp lọc và truy vết nhưng không nên là nguồn duy nhất quyết định quyền truy cập.

## 4. Chuẩn bị parser cho Markdown và PDF

Pipeline nên có một giao diện chung trả về các đoạn văn bản cùng locator. Mỗi định dạng có parser riêng:

- Markdown parser đọc heading, paragraph, code block và source span; giữ heading path và line range.
- PDF parser đọc từng trang độc lập, giữ page number; nếu cần OCR, xử lý theo từng trang và lưu trạng thái OCR.
- Cả hai parser đều chuẩn hóa encoding, loại bỏ nội dung rỗng và giữ tên nguồn cùng phiên bản ở lớp metadata chung.

Có thể dùng các reader phù hợp trong hệ sinh thái Spring AI hoặc adapter dựa trên thư viện Markdown/PDF. Điểm bắt buộc là adapter phải trả được locator gốc. Nếu reader chỉ trả văn bản phẳng, hãy bổ sung parser có source span trước khi đưa dữ liệu vào bước chia chunk.

Một mô hình dữ liệu tối thiểu:

~~~java
import java.util.Map;

public record ExtractedSegment(
        String text,
        Map<String, Object> locator) {
}

public record ChunkPart(
        String text,
        int index,
        int startOffset,
        int endOffset,
        Map<String, Object> locator) {
}

public record SourceDescriptor(
        String sourceId,
        String title,
        String type,
        String uri,
        String version,
        String contentSha256,
        String tenantId) {
}
~~~

Ví dụ một parser PDF trả về một ExtractedSegment cho mỗi trang:

~~~java
List<ExtractedSegment> extractPdfPages(Path pdfFile) {
    List<ExtractedSegment> pages = new ArrayList<>();
    // Dùng PDF reader hoặc PDFBox để trích xuất từng trang.
    // pageNumber phải là chỉ số vật lý 1-based trong file.
    for (int pageNumber = 1; pageNumber <= pageCount(pdfFile); pageNumber++) {
        String text = extractPageText(pdfFile, pageNumber);
        if (text != null && !text.isBlank()) {
            Map<String, Object> locator = new HashMap<>();
            locator.put("page_number", pageNumber);
            pages.add(new ExtractedSegment(text, Map.copyOf(locator)));
        }
    }
    return pages;
}
~~~

Các hàm pageCount và extractPageText đại diện cho adapter của thư viện PDF được chọn. Khi dùng PDF reader trả sẵn Document theo trang, vẫn cần kiểm tra metadata page number của reader và chuẩn hóa về quy ước 1-based của ứng dụng. Không giả định mọi thư viện đều dùng cùng tên trường hoặc cùng cách đánh số trang.

Với Markdown, parser nên trả một ExtractedSegment cho mỗi section hoặc đoạn có source span. Ví dụ locator của một section có thể chứa heading_path, line_start và line_end. Nếu một section quá dài, chunker sẽ chia nhỏ và tính locator cụ thể cho từng phần. Giữ nguyên thứ tự heading để tránh mất ngữ cảnh của tiêu đề cha.

## 5. Chia chunk nhưng giữ locator

Chia chunk sau khi đã xác định ranh giới trang PDF hoặc source span Markdown. Với PDF, không ghép văn bản của trang 12 và trang 13 vào cùng một chunk nếu ứng dụng cần citation một trang chính xác. Với Markdown, có thể chia trong một section, nhưng mỗi chunk phải giữ line range hoặc anchor của phần văn bản đó.

Các thông số cần quản lý:

- chunk size tính theo token phù hợp với tokenizer của model;
- overlap đủ để giữ ngữ cảnh nhưng không làm tăng chi phí không cần thiết;
- chunker version để tái tạo kết quả khi quy tắc thay đổi;
- giới hạn kích thước tối thiểu để tránh tạo embedding cho đoạn quá ngắn hoặc chỉ chứa ký tự nhiễu;
- giới hạn tối đa số chunk trên mỗi tài liệu để phát hiện tệp bất thường.

Mã tạo Document minh họa cách hợp nhất metadata nguồn, locator và chunk:

~~~java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.VectorStore;

public final class SourceIngestionService {

    private final VectorStore vectorStore;
    private final Chunker chunker;

    public SourceIngestionService(VectorStore vectorStore, Chunker chunker) {
        this.vectorStore = vectorStore;
        this.chunker = chunker;
    }

    public void index(
            SourceDescriptor source,
            List<ExtractedSegment> segments,
            String parserVersion,
            String chunkerVersion,
            String embeddingModel,
            int embeddingDimensions,
            String ingestBatchId) {

        List<Document> documents = new ArrayList<>();

        for (ExtractedSegment segment : segments) {
            if (segment.text() == null || segment.text().isBlank()) {
                continue;
            }

            List<ChunkPart> parts = chunker.split(segment);
            for (ChunkPart part : parts) {
                if (part.text() == null || part.text().isBlank()) {
                    continue;
                }

                Map<String, Object> metadata = new HashMap<>(part.locator());
                metadata.put("source_id", source.sourceId());
                metadata.put("source_title", source.title());
                metadata.put("source_type", source.type());
                metadata.put("source_uri", source.uri());
                metadata.put("source_version", source.version());
                metadata.put("content_sha256", source.contentSha256());
                metadata.put("tenant_id", source.tenantId());
                metadata.put("parser_version", parserVersion);
                metadata.put("chunker_version", chunkerVersion);
                metadata.put("embedding_model", embeddingModel);
                metadata.put("embedding_dimensions", embeddingDimensions);
                metadata.put("ingest_batch_id", ingestBatchId);
                metadata.put("chunk_index", part.index());
                metadata.put("chunk_id", stableChunkId(source, part));

                String documentId = (String) metadata.get("chunk_id");
                documents.add(new Document(documentId, part.text(), metadata));
            }
        }

        if (!documents.isEmpty()) {
            // VectorStore gọi EmbeddingModel để tạo vector rồi lưu Document.
            vectorStore.add(documents);
        }
    }

    private String stableChunkId(SourceDescriptor source, ChunkPart part) {
        // Tạo SHA-256 từ tenant, source, version, locator, index và hash nội dung.
        // Hàm canonicalize/hash được triển khai theo quy tắc của ứng dụng.
        return sha256Hex(canonicalize(source, part));
    }

    private String canonicalize(SourceDescriptor source, ChunkPart part) {
        StringBuilder value = new StringBuilder();
        appendField(value, source.tenantId());
        appendField(value, source.sourceId());
        appendField(value, source.version());
        appendField(value, Integer.toString(part.index()));
        new TreeMap<>(part.locator()).forEach((key, item) -> {
            appendField(value, key);
            appendField(value, String.valueOf(item));
        });
        appendField(value, sha256Hex(part.text()));
        return value.toString();
    }

    private void appendField(StringBuilder target, String value) {
        target.append(value.length()).append(':').append(value);
    }

    private String sha256Hex(String value) {
        try {
            byte[] digest = MessageDigest.getInstance("SHA-256")
                    .digest(value.getBytes(StandardCharsets.UTF_8));
            return HexFormat.of().formatHex(digest);
        }
        catch (NoSuchAlgorithmException ex) {
            throw new IllegalStateException("SHA-256 is unavailable", ex);
        }
    }

    public interface Chunker {
        List<ChunkPart> split(ExtractedSegment segment);
    }
}
~~~

Đây là khung tích hợp: ứng dụng cần triển khai Chunker, parser và hàm SHA-256 theo tokenizer, thư viện và quy tắc locator đã chọn. Trong triển khai thật, hãy xác thực metadata locator trước khi ghi; các trường như tenant_id, source_id và source_version phải do server/source catalog cấp, không nhận tùy ý từ nội dung tệp hoặc request của người dùng.

Khi dùng Document constructor có ID tường minh, cần kiểm tra API của phiên bản Spring AI đang dùng. Nếu VectorStore backend tự sinh ID hoặc không hỗ trợ ID do ứng dụng chỉ định, lưu chunk_id trong metadata và duy trì bảng manifest ánh xạ chunk_id với ID thực tế của VectorStore. Không giả định mọi backend có cùng semantics upsert.

## 6. Ghi VectorStore theo batch và kiểm soát tính toàn vẹn

Một tài liệu lớn có thể tạo hàng trăm hoặc hàng nghìn chunk. Không nên giữ toàn bộ nội dung và vector trong bộ nhớ nếu corpus lớn. Có thể xử lý theo batch giới hạn, ví dụ vài chục đến vài trăm Document tùy giới hạn request, token và năng lực provider. Kích thước batch cần được đo bằng throughput, tỷ lệ lỗi, bộ nhớ và giới hạn model.

Quy trình ingest nên có manifest ghi nhận:

- source_id, source_version và content_sha256;
- parser_version, chunker_version, embedding_model và dimension;
- số trang hoặc section đã trích xuất;
- số chunk dự kiến, số chunk đã ghi và số chunk lỗi;
- ingest_batch_id, thời điểm bắt đầu/kết thúc và trạng thái.

Mỗi batch nên được ghi nhận thành công sau khi VectorStore xác nhận thao tác. Nếu timeout khiến kết quả ghi không rõ ràng, hãy đối chiếu chunk_id hoặc ID đã ghi trước khi retry. ID xác định giúp retry có thể nhận diện cùng một chunk; tuy nhiên, việc ghi lặp có tạo bản sao hay ghi đè còn tùy backend. Phải kiểm tra semantics của VectorStore cụ thể và không coi add luôn là upsert.

Không chuyển phiên bản sang ACTIVE khi chỉ một phần batch đã ghi thành công. Nếu ingest thất bại giữa chừng, giữ trạng thái FAILED hoặc INDEXING để có thể tiếp tục theo manifest, hoặc xóa các chunk thuộc ingest_batch_id rồi chạy lại theo quy trình idempotent. Không xóa dữ liệu của phiên bản đang hoạt động khi phiên bản mới chưa được xác thực.

## 7. Truy xuất và dựng citation

Khi truy vấn, VectorStore trả về các Document phù hợp cùng metadata. Ứng dụng cần chuyển metadata thành một đối tượng citation có cấu trúc trước khi tạo câu trả lời.

Quy tắc hiển thị:

- PDF: tên tài liệu, phiên bản và số trang vật lý; có thể hiển thị thêm nhãn trang in.
- Markdown: tên tài liệu, phiên bản hoặc commit, heading path và line range nếu có.
- Không có locator đáng tin cậy: chỉ hiển thị nguồn ở mức tài liệu và đánh dấu rằng không có vị trí cụ thể.
- Không có metadata nguồn: đưa kết quả vào hàng chờ kiểm tra hoặc loại khỏi luồng tạo câu trả lời có citation.

Ví dụ kết quả citation:

~~~text
[C1] Incident Response Guide.pdf, phiên bản v3, trang PDF 12
[C2] vector-search.md, revision git:8a4c21d,
     mục "Vector Search > Metadata Filter", dòng 80-112
~~~

Một luồng xử lý đơn giản:

~~~java
List<Document> matches = vectorStore.similaritySearch(userQuery);

List<RetrievedEvidence> evidence = new ArrayList<>();
for (int i = 0; i < matches.size(); i++) {
    Document document = matches.get(i);
    Map<String, Object> metadata = document.getMetadata();

    // Kiểm tra tenant, quyền truy cập và phiên bản ACTIVE trước khi sử dụng.
    authorizationService.assertReadable(metadata, authenticatedPrincipal);

    String citationId = "C" + (i + 1);
    Citation citation = citationFactory.fromMetadata(citationId, metadata);
    evidence.add(new RetrievedEvidence(citation, document.getText()));
}

String context = evidence.stream()
        .map(item -> "[" + item.citation().id() + "] "
                + item.citation().locator() + "\n" + item.text())
        .collect(Collectors.joining("\n\n"));
~~~

Các kiểu RetrievedEvidence, Citation, citationFactory và authorizationService là thành phần của ứng dụng. Ví dụ minh họa thứ tự xử lý: truy xuất, kiểm tra quyền và phiên bản, tạo citation ID, sau đó mới xây context gửi cho chat model. Nếu cần filter theo tenant hoặc source_version ngay trong truy vấn, hãy tạo filter từ principal và source catalog phía server; không dùng filter do client tự khai báo làm bằng chứng phân quyền.

Chat model có thể được yêu cầu trả về các citation ID như C1 hoặc C2. Sau khi nhận câu trả lời, backend phải kiểm tra mọi ID được trích dẫn có nằm trong tập evidence đã gửi hay không. Backend tự dựng danh sách nguồn cuối cùng từ metadata đã xác thực. Không để model tự tạo URL, tên tệp, số trang hoặc phiên bản vì các giá trị đó có thể bị bịa.

Với tài liệu nhạy cảm, citation không nên làm lộ đường dẫn filesystem hoặc URL lưu trữ có token. Dùng endpoint tham chiếu do ứng dụng kiểm soát; endpoint đó kiểm tra lại quyền khi người dùng mở nguồn.

## 8. Nhập phiên bản mới mà không làm mất khả năng truy vết

Giả sử tài liệu incident-response.pdf được cập nhật từ v3 lên v4. Không ghi đè metadata version của các chunk cũ vì khi cần kiểm tra câu trả lời trước đây, ứng dụng phải biết nội dung nào đã được sử dụng.

Quy trình thay phiên bản:

1. Tạo manifest mới với cùng source_id, source_version mới và content_sha256 mới; trạng thái STAGING.
2. Trích xuất PDF theo trang hoặc Markdown theo heading/dòng; ghi parser_version.
3. Chunk nội dung, tạo chunk_id theo version mới và ghi số lượng dự kiến.
4. Ghi vector theo batch; cập nhật số lượng thành công và lỗi vào manifest.
5. Kiểm tra số trang/section, locator, metadata bắt buộc, số chunk và khả năng tìm kiếm.
6. Chuyển phiên bản mới sang ACTIVE và cập nhật source catalog trong một thao tác có kiểm soát.
7. Chuyển phiên bản cũ sang RETIRED; giữ lại theo thời hạn lưu trữ và chỉ xóa sau khi không còn yêu cầu truy vết.

Nếu backend không hỗ trợ giao dịch bao trùm cả manifest và VectorStore, hãy dùng trạng thái chuyển tiếp và cơ chế phục hồi. Ví dụ, source catalog chỉ trỏ đến version mới sau khi mọi batch đã xác nhận. Truy vấn trong thời gian chuyển đổi chỉ đọc version ACTIVE đã công bố. Cần xác định cách xử lý request đang chạy khi active version thay đổi.

Khi parser hoặc chunker thay đổi nhưng nội dung nguồn không đổi, cân nhắc tạo pipeline revision mới. Metadata parser_version và chunker_version giúp giải thích vì sao số chunk, ranh giới và citation khác nhau. Nếu embedding model hoặc dimension thay đổi, tạo generation tách biệt để không trộn vector thuộc các không gian embedding khác nhau.

## 9. Kiểm tra dữ liệu trong PGvector

Nếu dùng schema PGvector có cột metadata dạng JSON/JSONB, có thể kiểm tra phân bố chunk theo nguồn và phiên bản. Thay tên bảng/cột theo cấu hình thực tế:

~~~sql
SELECT
    metadata ->> 'source_id' AS source_id,
    metadata ->> 'source_version' AS source_version,
    metadata ->> 'source_type' AS source_type,
    COUNT(*) AS chunk_count
FROM vector_store
GROUP BY
    metadata ->> 'source_id',
    metadata ->> 'source_version',
    metadata ->> 'source_type'
ORDER BY source_id, source_version;
~~~

Tìm PDF chunk thiếu page number:

~~~sql
SELECT COUNT(*) AS missing_pdf_page
FROM vector_store
WHERE metadata ->> 'source_type' = 'pdf'
  AND metadata ->> 'page_number' IS NULL;
~~~

Tìm Markdown chunk thiếu locator:

~~~sql
SELECT COUNT(*) AS missing_markdown_locator
FROM vector_store
WHERE metadata ->> 'source_type' = 'markdown'
  AND metadata ->> 'heading_path' IS NULL
  AND metadata ->> 'line_start' IS NULL;
~~~

Các truy vấn này là kiểm tra cấu trúc metadata, không thay thế kiểm tra nội dung. Một page_number tồn tại vẫn có thể sai nếu parser đánh số từ 0 hoặc dùng số trang in. Cần đối chiếu một số chunk với tệp nguồn thực tế. Với bảng lớn, cân nhắc index cho các trường metadata thường lọc và kiểm tra query plan trước khi chạy truy vấn thống kê toàn bảng trong giờ cao điểm.

## 10. Kiểm thử thực hành

Chuẩn bị tối thiểu một file Markdown có nhiều heading và một PDF có ít nhất ba trang. Tạo các chuỗi canary giả lập riêng biệt trong từng nguồn, chẳng hạn MARKDOWN-CANARY-82A1 và PDF-CANARY-91B4. Không dùng dữ liệu khách hàng hoặc bí mật thật làm dữ liệu kiểm thử.

| Kịch bản | Thao tác | Kết quả mong đợi |
| --- | --- | --- |
| Markdown nhiều section | Nhập tệp có heading cấp 1, 2 và nhiều đoạn văn | Mỗi chunk giữ heading path và line range tương ứng |
| PDF nhiều trang | Nhập PDF có nội dung khác nhau ở trang 1, 2 và 3 | Chunk giữ page_number vật lý 1-based |
| Trang PDF scan | Nhập PDF không có text layer | OCR được chạy hoặc tài liệu bị đánh dấu không trích xuất được; không tạo chunk rỗng |
| Chunk overlap | Chia section/trang dài với overlap | Chunk liền kề có ngữ cảnh chồng lặp nhưng locator vẫn thuộc đúng section/trang |
| Citation | Hỏi nội dung chỉ có trong một trang PDF hoặc một heading Markdown | Citation trỏ đến đúng tài liệu, version và locator |
| Cùng nội dung, hai tenant | Nhập hai bản sao ở tenant khác nhau | Truy vấn của mỗi tenant chỉ nhận tài liệu được phép |
| Nhập lại cùng version | Chạy lại cùng một ingest batch | Không tạo bản sao ngoài ý muốn; manifest phản ánh cùng tập chunk |
| Cập nhật tài liệu | Đổi nội dung, tăng source_version và nhập lại | Version mới được xác thực trước khi active; version cũ còn truy vết được |
| Parser thay đổi | Chạy lại cùng nguồn với parser_version mới | Manifest cho biết pipeline revision và số chunk mới |
| Thiếu metadata | Cố ý bỏ page_number hoặc heading_path trong fixture | Validation từ chối publish version hoặc đưa chunk vào hàng chờ sửa |

Sau khi nhập, kiểm tra trực tiếp một vài chunk từ mỗi trang PDF và mỗi section Markdown. Mở nguồn đúng version, xác nhận văn bản chunk thực sự nằm trong locator được ghi. Sau đó chạy truy vấn, kiểm tra citation ID và xác nhận backend chỉ dựng citation từ metadata của các Document đã được kiểm tra quyền.

## 11. Tiêu chí hoàn thành bài thực hành

- [ ] Nhập được ít nhất một file Markdown và một file PDF.
- [ ] Mỗi nguồn có source_id, source_version và content_sha256.
- [ ] PDF được trích xuất theo trang và page_number được chuẩn hóa 1-based.
- [ ] Markdown giữ heading path và line range hoặc anchor ổn định.
- [ ] Chunk không mất locator của nguồn gốc.
- [ ] Mỗi Document lưu source metadata, parser/chunker version và embedding model.
- [ ] chunk_id ổn định trong cùng một version và phân biệt được các version.
- [ ] VectorStore nhận Document và tạo embedding thành công.
- [ ] Truy vấn trả về citation có tên nguồn, version và locator hợp lệ.
- [ ] Backend kiểm tra quyền và phiên bản trước khi đưa nội dung vào prompt hoặc trả citation.
- [ ] Nhập phiên bản mới không làm mất khả năng truy vết phiên bản cũ.
- [ ] Có manifest để đối chiếu số trang, số chunk, batch thành công và lỗi.

## Kết luận

Muốn có citation đáng tin cậy, phải giữ nguồn và locator từ lúc trích xuất chứ không thể khôi phục chính xác sau khi chỉ còn văn bản chunk. PDF cần page number vật lý; Markdown cần heading path cùng line range hoặc anchor. source_id và source_version giúp quản lý vòng đời tài liệu, còn chunk_id và manifest giúp ingest có thể đối chiếu và phục hồi. Khi các metadata này đi cùng Document vào Spring AI VectorStore, ứng dụng có thể truy xuất ngữ nghĩa và tạo câu trả lời có nguồn dẫn kiểm chứng được.
