# Phân biệt dữ liệu văn bản với khả năng đa phương thức theo phiên bản và tích hợp

Một kho tri thức có thể chứa PDF, Word, trang web, ảnh chụp, bản ghi âm và video. Tuy nhiên, việc hệ thống đọc được một loại file không có nghĩa mô hình embedding có thể trực tiếp tạo vector từ mọi nội dung bên trong file đó. Cần phân biệt **định dạng file**, **nội dung đã trích xuất** và **phương thức dữ liệu (modality) mà mô hình embedding thực sự hỗ trợ**.

Trong Spring AI, `Document` thường biểu diễn nội dung văn bản cùng metadata; `EmbeddingModel` tạo vector từ văn bản và `VectorStore` lưu/truy xuất các tài liệu đã được embedding. Với PDF có lớp text, ảnh scan, âm thanh hoặc video, ứng dụng phải chọn bước xử lý phù hợp trước khi tạo embedding. Nếu muốn tạo vector trực tiếp từ ảnh hoặc âm thanh, cần xác nhận provider, model và phiên bản tích hợp có API embedding đa phương thức tương ứng.

Bài này giúp thiết kế pipeline cho cả dữ liệu văn bản và dữ liệu đa phương thức, tránh nhầm lẫn giữa OCR/caption/transcript với embedding đa phương thức thực sự, đồng thời giữ cho vector tài liệu và vector truy vấn nằm trong cùng không gian biểu diễn.

## 1. Ba khái niệm cần phân biệt

**Định dạng file (file format)** mô tả cách dữ liệu được đóng gói, chẳng hạn PDF, DOCX, HTML, PNG, JPEG, WAV hoặc MP4. Một định dạng có thể chứa nhiều loại nội dung. PDF có thể chứa chữ được mã hóa thành text, ảnh scan, bảng, hình minh họa hoặc kết hợp các thành phần này.

**Phương thức dữ liệu (modality)** mô tả bản chất nội dung mà mô hình tiếp nhận, chẳng hạn văn bản, hình ảnh, âm thanh hoặc video. Một file ảnh là định dạng chứa nội dung hình ảnh; một file PDF có thể chứa cả văn bản lẫn hình ảnh. Việc đổi đuôi file hoặc chuyển file sang một container khác không tự làm thay đổi modality mà mô hình embedding hỗ trợ.

**Embedding** là vector số được tạo từ đầu vào theo cách mô hình đã học. Một mô hình text embedding tạo vector từ văn bản. Một mô hình multimodal embedding có thể nhận nhiều loại đầu vào, hoặc có các encoder riêng cho từng modality nhưng được huấn luyện để vector của chúng có thể so sánh trong một không gian chung. Khả năng này phụ thuộc model và API cụ thể.

| Khái niệm | Ví dụ | Câu hỏi cần trả lời |
|---|---|---|
| Định dạng file | PDF, DOCX, JPEG, WAV, MP4 | Ứng dụng đọc hoặc giải mã file bằng công cụ nào? |
| Modality | Văn bản, ảnh, âm thanh, video | Nội dung thuộc loại dữ liệu nào? |
| Embedding capability | Text embedding, image-text embedding, audio embedding | Model/API có nhận modality này và tạo vector tương thích với truy vấn không? |

Ví dụ, một file PDF scan vẫn là PDF về định dạng, nhưng từng trang có thể chỉ chứa ảnh. Nếu dùng OCR để nhận dạng chữ rồi đưa phần chữ vào `EmbeddingModel`, hệ thống đang tạo **text embedding từ kết quả OCR**. Điều đó khác với việc gửi ảnh trang PDF tới một mô hình image embedding để tạo vector từ nội dung hình ảnh.

## 2. Luồng văn bản tiêu chuẩn trong Spring AI

Với tài liệu có thể chuyển thành văn bản, luồng xử lý phổ biến là:

1. Nhận file và xác định định dạng, nguồn, quyền truy cập cùng phiên bản tài liệu.
2. Trích xuất nội dung text bằng reader hoặc thư viện phù hợp.
3. Làm sạch văn bản, giữ cấu trúc hữu ích như tiêu đề, mục, bảng và thông tin trang.
4. Chia nội dung thành các chunk có kích thước phù hợp.
5. Gắn metadata cho từng chunk, ví dụ URI nguồn, trang, loại tài liệu, tenant, ngày hiệu lực và mã phiên bản.
6. Gửi các chunk vào `VectorStore`; store sử dụng `EmbeddingModel` đã cấu hình để tạo vector và lưu cùng nội dung/metadata.

```mermaid
flowchart TD
    A["PDF / DOCX / HTML / TXT"] --> B["Reader / Parser"]
    B --> C["Text extraction"]
    C --> D["Clean và chuẩn hóa"]
    D --> E["Chunking"]
    E --> F["Document: text + metadata"]
    F --> G["EmbeddingModel"]
    G --> H["VectorStore"]
    H --> I[("Vector database")]
```

Spring AI có các abstraction để làm việc với `Document`, document reader, text splitter, `EmbeddingModel` và `VectorStore`. Tên reader, dependency, package và cách cấu hình cụ thể phụ thuộc định dạng và phiên bản Spring AI. Ví dụ, một reader có thể trích xuất text từ PDF/DOCX; với PDF scan, pipeline phải có OCR trước khi chuyển kết quả thành `Document`.

### Ví dụ tạo Document từ nội dung đã trích xuất

Giả sử parser bên ngoài đã trích xuất text của trang 4 trong một tài liệu hướng dẫn. Ứng dụng có thể tạo `Document` kèm metadata rồi đưa vào vector store:

```java
import java.util.List;
import java.util.Map;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.stereotype.Service;

@Service
class TextDocumentIndexer {

    private final VectorStore vectorStore;

    TextDocumentIndexer(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    void indexExtractedPage(String text, String sourceUri, int pageNumber) {
        Document document = new Document(
                text,
                Map.of(
                        "source", sourceUri,
                        "page", pageNumber,
                        "modality", "text",
                        "extractor", "pdf-parser"));

        vectorStore.add(List.of(document));
    }
}
```

Ví dụ tập trung vào ranh giới giữa bước trích xuất và bước embedding. Trong pipeline đầy đủ, nên chia trang thành chunk trước khi gọi `add`, bổ sung mã tài liệu và phiên bản, đồng thời kiểm tra nội dung trích xuất không rỗng. Metadata `page` giúp ứng dụng dẫn người dùng về vị trí nguồn khi hiển thị kết quả.

## 3. Những file trông giống văn bản nhưng cần xử lý riêng

Không nên suy ra khả năng embedding chỉ từ phần mở rộng file. Hãy kiểm tra nội dung bên trong và quyết định bước chuyển đổi.

| Định dạng hoặc nguồn | Nội dung có thể có | Xử lý trước text embedding |
|---|---|---|
| TXT, Markdown | Văn bản thuần, heading, code block | Đọc text, chuẩn hóa encoding, giữ heading và cấu trúc |
| HTML | Văn bản, navigation, script, bảng | Loại bỏ phần không cần thiết, giữ tiêu đề và liên kết nguồn |
| DOCX | Đoạn văn, heading, bảng, ảnh, chú thích | Trích xuất từng thành phần; xử lý ảnh riêng nếu cần |
| PDF có text layer | Văn bản, bảng, hình ảnh | Trích xuất text và cấu trúc trang; lưu số trang |
| PDF scan | Ảnh trang, có thể không có text layer | OCR hoặc image embedding nếu model/provider hỗ trợ |
| CSV, XLSX | Bảng và giá trị ô | Chuyển hàng/cột thành biểu diễn có ngữ cảnh, giữ tên cột và đơn vị |
| Email | Header, body, thread, attachment | Tách phần cần tìm, lưu người gửi/thời gian/nguồn theo chính sách |
| Log, JSON, XML | Trường có cấu trúc, mã và timestamp | Parse cấu trúc, giữ tên field, chuẩn hóa nhưng không phá mã định danh |

Ví dụ, nếu chỉ nối toàn bộ ô trong một hàng CSV thành một chuỗi mà không giữ tên cột, embedding có thể mất ý nghĩa của từng giá trị. Một cách chuyển đổi tốt hơn là tạo văn bản có nhãn như `Mã sản phẩm: A-104; Tên: Bộ chuyển đổi; Điện áp: 12 V`. Cần giữ dữ liệu có cấu trúc trong metadata hoặc hệ thống nguồn để kiểm tra và lọc chính xác.

Với bảng lớn, việc biến toàn bộ sheet thành một đoạn văn có thể làm lẫn nhiều bản ghi. Nên xác định đơn vị truy xuất theo hàng, nhóm hàng hoặc thực thể nghiệp vụ, rồi tạo `Document` cho từng đơn vị phù hợp.

## 4. OCR, caption và transcript không phải multimodal embedding

Có thể dùng một mô hình khác để chuyển nội dung phi văn bản thành text rồi đưa text đó vào `EmbeddingModel` thông thường. Đây là chiến lược hữu ích khi provider embedding chỉ hỗ trợ văn bản.

- **OCR:** nhận dạng chữ trong ảnh hoặc trang PDF scan. Kết quả OCR là văn bản được nhận dạng; lỗi nhận dạng, bố cục và thứ tự đọc có thể ảnh hưởng đến truy xuất.
- **Captioning:** dùng mô hình thị giác tạo mô tả ảnh. Text caption có thể được embedding như văn bản, nhưng các chi tiết không được mô tả sẽ không có trong vector text.
- **Speech-to-text:** chuyển lời nói thành transcript. Transcript có thể được chia theo câu hoặc đoạn thời gian rồi đưa vào text embedding.
- **Video summarization:** lấy keyframe hoặc phân đoạn video, mô tả hình ảnh và kết hợp transcript để tạo văn bản có mốc thời gian.

Các cách này tạo ra **biểu diễn văn bản của nội dung phi văn bản**. Chúng có thể hỗ trợ tìm kiếm theo ý nghĩa, nhưng không giữ đầy đủ đặc trưng hình ảnh, âm thanh, chuyển động hoặc bố cục ban đầu.

Ví dụ, caption “một kỹ thuật viên thay bộ lọc trong phòng máy” có thể giúp tìm ảnh theo chủ đề. Tuy nhiên, caption có thể không chứa màu sắc của linh kiện, mã in trên nhãn hoặc một chi tiết nhỏ ở góc ảnh. Nếu người dùng cần tìm theo các chi tiết thị giác đó, cần OCR, mô hình thị giác phù hợp hoặc image embedding thực sự.

## 5. Multimodal embedding thực sự là gì?

Multimodal embedding là cách tạo vector từ nhiều loại nội dung như text và image, hoặc audio và video, theo khả năng mà model/provider cung cấp. Có hai thiết kế thường gặp:

1. **Encoder chung hoặc không gian chung:** model có thể mã hóa các modality khác nhau thành vector trong một không gian được huấn luyện để so sánh chéo. Ví dụ, vector từ mô tả văn bản có thể được so sánh với vector từ ảnh để tìm ảnh phù hợp với câu hỏi.
2. **Encoder riêng theo modality:** model có encoder cho text, image hoặc audio. Chỉ có thể so sánh trực tiếp vector giữa các modality nếu nhà cung cấp xác nhận chúng được huấn luyện trong cùng không gian và dùng đúng cách tiền xử lý.

Một API nhận ảnh không mặc nhiên là embedding API. Mô hình chat/vision có thể nhận ảnh để trả lời câu hỏi hoặc mô tả nội dung; điều đó không có nghĩa nó cung cấp vector embedding tương thích với text embedding. Tương tự, API speech-to-text trả transcript chứ không nhất thiết trả audio embedding.

Khi đánh giá một giải pháp multimodal, cần xác minh:

- API embedding có nhận trực tiếp modality cần dùng hay không.
- Model ID và phiên bản nào hỗ trợ từng loại đầu vào.
- Định dạng media, MIME type, kích thước file, độ phân giải, thời lượng và giới hạn request.
- Text và media vector có nằm trong cùng không gian embedding hay phải truy vấn riêng.
- Số chiều, độ đo khoảng cách và quy tắc chuẩn hóa vector.
- Cách xử lý batch, lỗi đầu vào, timeout và giới hạn tốc độ.
- Spring AI có abstraction/provider integration tương ứng hay cần dùng SDK riêng và adapter do ứng dụng quản lý.

Không nên giả định mọi phiên bản Spring AI đều cung cấp một API đa phương thức thống nhất cho mọi provider. Khả năng thực tế phụ thuộc vào release Spring AI, module tích hợp, SDK của provider và model ID đang chạy.

## 6. Phân biệt khả năng theo phiên bản và tích hợp

Một ứng dụng có thể dùng nhiều lớp công nghệ: Spring AI abstraction, provider SDK, model endpoint và vector database. Mỗi lớp có chu kỳ phiên bản riêng. Vì vậy, cần kiểm tra khả năng theo đúng tổ hợp đang triển khai thay vì dựa vào tên sản phẩm hoặc một ví dụ từ phiên bản khác.

| Lớp | Cần xác minh | Dấu hiệu không đủ để kết luận |
|---|---|---|
| Spring AI release | Có abstraction và module/provider integration cho kiểu embedding cần dùng không? | Có `EmbeddingModel` không có nghĩa interface đó nhận mọi loại media |
| Provider integration | Adapter ánh xạ được request/response của modality cần dùng không? | Có starter của provider không có nghĩa mọi endpoint của provider đã được tích hợp |
| Provider API | Endpoint/model ID có hỗ trợ embedding cho image/audio/video hay chỉ text? | Provider có vision chat API không có nghĩa có multimodal embedding API |
| Model version | Model tag, revision và cấu hình có giữ nguyên kích thước/không gian vector không? | Hai model cùng số chiều không có nghĩa vector có thể so sánh trực tiếp |
| VectorStore | Cách ghi và tìm kiếm vector có phù hợp với số chiều, modality và metadata không? | Lưu được vector không có nghĩa store tự hiểu định dạng ảnh, âm thanh hoặc video |

Trước khi nâng cấp, hãy lập một bảng tương thích của hệ thống:

| Thành phần | Giá trị cần ghi nhận |
|---|---|
| Spring AI | BOM/release và module starter đang dùng |
| Provider | Tên provider, SDK version, endpoint/API version |
| Embedding model | Model ID, revision/tag, modality đầu vào, số chiều |
| Tiền xử lý | Parser/OCR/transcription version, quy tắc resize/normalization/chunking |
| Vector store | Engine/version, bảng hoặc collection, dimension, distance metric, index |
| Dữ liệu | Schema metadata, tenant, source ID, content hash và index generation |

Khi nâng Spring AI hoặc provider SDK, hãy chạy lại integration test cho từng modality. Một thay đổi API có thể ảnh hưởng cách gửi media, tên trường request, response format, số chiều hoặc xử lý lỗi. Không đưa thay đổi model vào production chỉ vì ứng dụng biên dịch thành công.

## 7. Tích hợp text embedding theo cách chuẩn của Spring AI

Với dữ liệu đã được chuyển thành text, `EmbeddingModel` và `VectorStore` là lựa chọn tích hợp đơn giản. Ví dụ dưới đây dùng nội dung trích xuất từ một ảnh scan sau khi OCR:

```java
import java.util.List;
import java.util.Map;

import org.springframework.ai.document.Document;
import org.springframework.ai.vectorstore.VectorStore;
import org.springframework.stereotype.Service;

@Service
class OcrTextIndexer {

    private final VectorStore vectorStore;

    OcrTextIndexer(VectorStore vectorStore) {
        this.vectorStore = vectorStore;
    }

    void indexOcrResult(String recognizedText, String imageUri) {
        Document document = new Document(
                recognizedText,
                Map.of(
                        "source", imageUri,
                        "modality", "text",
                        "derivedFrom", "image",
                        "extractor", "ocr"));

        vectorStore.add(List.of(document));
    }
}
```

Metadata ghi rõ đây là text được sinh ra từ ảnh. Khi người dùng mở kết quả, ứng dụng có thể tải ảnh nguồn và hiển thị đúng bản gốc. Nếu OCR tạo nhiều vùng text, hãy giữ tọa độ bounding box hoặc số trang trong metadata để có thể định vị phần nội dung trên ảnh.

Với ảnh được mô tả bằng caption, có thể lưu caption như một `Document` riêng, thêm metadata `derivedFrom=image` và liên kết tới URI ảnh. Nên lưu cả nguồn và phiên bản caption để có thể tạo lại embedding khi đổi mô hình captioning.

## 8. Tích hợp multimodal embedding qua adapter riêng

Nếu provider có API tạo embedding trực tiếp từ ảnh hoặc modality khác nhưng phiên bản Spring AI đang dùng không có adapter tương ứng, ứng dụng có thể tạo một cổng tích hợp riêng. Ví dụ dưới đây là **interface do ứng dụng định nghĩa**, không phải API built-in của Spring AI:

```java
public interface MultimodalEmbeddingGateway {

    float[] embedText(String text);

    float[] embedImage(byte[] imageBytes, String mimeType);
}
```

Implementation gọi SDK hoặc HTTP API chính thức của provider. Nó cần kiểm tra loại media, kích thước, model ID, xác thực, timeout và chuyển response thành vector. Không nên tự xây request theo suy đoán; cần dùng đúng schema của API và model đang triển khai.

Với cách này, luồng truy xuất có thể là:

```java
float[] imageVector = gateway.embedImage(imageBytes, "image/jpeg");
mediaVectorRepository.save(
        sourceId,
        imageVector,
        Map.of("modality", "image", "source", sourceUri));

float[] queryVector = gateway.embedText("Ảnh nào có sơ đồ kết nối mạng?");
List<MediaMatch> matches = mediaVectorRepository.search(queryVector, filters);
```

`mediaVectorRepository` và `MediaMatch` trong ví dụ là abstraction do ứng dụng xây dựng. `VectorStore` chuẩn của Spring AI thường nhận `Document` văn bản và tự gọi `EmbeddingModel`; không nên truyền byte ảnh vào trường text hoặc giả định mọi implementation cho phép ghi một vector có sẵn. Nếu cần lưu vector multimodal trực tiếp, hãy dùng API của vector database, repository riêng hoặc triển khai adapter phù hợp với hợp đồng mà phiên bản đang dùng cung cấp.

Nếu có thể biểu diễn ảnh thành text bằng OCR hoặc caption và chất lượng đó đáp ứng nghiệp vụ, dùng `Document` + `VectorStore` thường đơn giản hơn. Chỉ triển khai đường multimodal trực tiếp khi khả năng tìm kiếm theo nội dung media mang lại giá trị rõ ràng và provider có model/API phù hợp.

## 9. Lưu vector và metadata cho nhiều modality

Thiết kế lưu trữ phải phản ánh cách vector được tạo. Một bản ghi vector nên có thông tin giúp xác định vector thuộc model nào, modality nào và nguồn dữ liệu nào.

Metadata nên cân nhắc các trường:

- `sourceId` hoặc URI định danh tài liệu gốc.
- `modality`: `text`, `image`, `audio`, `video` hoặc modality cụ thể hơn.
- `modelId`, `modelRevision` và `embeddingVersion`.
- `dimensions` và `distanceMetric`.
- `contentHash` để phát hiện nội dung thay đổi.
- `page`, `timestamp`, `frameIndex` hoặc vùng tọa độ nếu nội dung có vị trí.
- `tenantId`, `visibility`, `documentVersion` và thông tin quyền truy cập.
- `extractorVersion` hoặc `preprocessorVersion` nếu vector được tạo từ nội dung đã chuyển đổi.

Có thể dùng chung một bảng/collection khi tất cả vector được so sánh trong cùng không gian embedding và có cùng số chiều, metric, quy tắc tiền xử lý. Nếu mỗi modality dùng một model hoặc không gian vector khác nhau, nên tách collection/bảng hoặc ít nhất tách index và truy vấn theo model-space. Chỉ lọc theo `modality` không thể làm cho vector thuộc hai không gian khác nhau trở nên tương thích.

Với PGvector, mỗi cột `vector(n)` có số chiều cố định. Ví dụ schema minh họa cho một không gian embedding:

```sql
CREATE TABLE image_embeddings (
    id uuid PRIMARY KEY,
    source_uri text NOT NULL,
    model_id text NOT NULL,
    model_revision text NOT NULL,
    modality text NOT NULL,
    embedding vector(768) NOT NULL,
    metadata jsonb NOT NULL DEFAULT '{}'::jsonb
);
```

Số chiều `768` chỉ là ví dụ. Phải thay bằng số chiều do model thực tế trả về. Nếu text và image dùng hai không gian khác nhau, không nên đặt chúng vào cùng cột vector chỉ vì cùng có 768 chiều. Hãy tách bảng hoặc collection để tránh truy vấn nhầm không gian.

## 10. Xử lý ảnh, âm thanh và video theo chiến lược phù hợp

**Ảnh:** nếu cần tìm nội dung chữ trong ảnh, dùng OCR; nếu cần tìm theo mô tả tổng quát, có thể dùng captioning; nếu cần tìm ảnh theo tương đồng thị giác hoặc truy vấn text-to-image, cân nhắc model image-text embedding có không gian chung. Lưu URI gốc, kích thước, trang hoặc vùng ảnh và phiên bản tiền xử lý.

**Âm thanh:** nếu nghiệp vụ tìm lời nói, transcript thường là lựa chọn thực tế. Chia transcript theo đoạn thời gian và lưu `startTime`, `endTime`, ngôn ngữ, speaker ID nếu chính sách cho phép. Nếu cần tìm theo âm thanh phi lời nói như tiếng còi hoặc tiếng máy, cần model audio embedding hỗ trợ loại tín hiệu đó; transcript sẽ không biểu diễn đầy đủ âm thanh môi trường.

**Video:** video thường được phân tích thành các đoạn thời gian, keyframe, audio track và transcript. Một pipeline có thể tạo embedding cho caption của keyframe và transcript theo từng đoạn, hoặc dùng model video embedding nếu provider hỗ trợ. Mỗi kết quả phải giữ timestamp và nguồn video để ứng dụng có thể mở đúng thời điểm.

Không nên tạo một vector duy nhất từ toàn bộ video dài nếu người dùng cần tìm một cảnh ngắn cụ thể. Chia theo cảnh hoặc khoảng thời gian giúp giữ độ chính xác và cho phép trả về đoạn video phù hợp.

## 11. Lựa chọn kiến trúc truy xuất

Tùy mục tiêu tìm kiếm, có thể chọn một trong các kiến trúc sau:

| Kiến trúc | Cách làm | Khi phù hợp | Hạn chế chính |
|---|---|---|---|
| Text-only | Trích xuất/OCR/transcript/caption rồi dùng text embedding | Muốn tận dụng `EmbeddingModel` và `VectorStore` chuẩn; dữ liệu có thể mô tả tốt bằng text | Mất thông tin media không được chuyển thành text |
| Native multimodal | Dùng model embedding hỗ trợ trực tiếp media và query tương ứng | Cần tìm theo nội dung hình ảnh/âm thanh thực tế | Phụ thuộc model/API, SDK và tích hợp provider |
| Multi-index | Mỗi modality hoặc model-space có index riêng; ứng dụng định tuyến truy vấn | Hệ thống có nhiều loại nội dung hoặc provider khác nhau | Cần hợp nhất kết quả và quản lý nhiều index |
| Hybrid | Kết hợp keyword, text embedding, multimodal embedding và metadata filter | Truy vấn có cả mã chính xác, ngữ nghĩa và nội dung media | Tăng độ phức tạp, chi phí và yêu cầu đánh giá |

Một truy vấn như “tìm trang tài liệu có sơ đồ kiến trúc thể hiện kết nối tới PostgreSQL” có thể cần nhiều bước: tìm text trong tiêu đề/chú thích, tìm caption hoặc OCR của sơ đồ, rồi tìm ảnh bằng image-text embedding nếu có model hỗ trợ. Kết quả nên được hợp nhất theo source ID và giữ lại trang hoặc vùng ảnh để người dùng kiểm chứng.

## 12. Đánh giá chất lượng và kiểm soát thay đổi

Mỗi modality cần tập đánh giá riêng. Với text, có thể đo Precision@k, Recall@k, MRR hoặc nDCG trên tập truy vấn có nhãn liên quan. Với image-text retrieval, cần có cặp truy vấn văn bản và ảnh đúng; với audio/video, cần đánh giá theo đoạn thời gian và tiêu chí nghiệp vụ.

Nên kiểm tra ít nhất:

- Truy vấn text tìm tài liệu text và nội dung media đã được mô tả.
- Truy vấn text tìm ảnh/audio/video nếu model được công bố hỗ trợ cross-modal retrieval.
- Truy vấn bằng ảnh tìm ảnh hoặc text nếu API/model hỗ trợ chiều truy vấn đó.
- Trường hợp ảnh mờ, OCR lỗi, audio nhiễu, video dài và nội dung không có kết quả.
- Bộ lọc tenant, quyền truy cập, thời gian hiệu lực và trạng thái tài liệu.
- Độ trễ tiền xử lý, thời gian tạo embedding, dung lượng lưu trữ và chi phí provider/hạ tầng.

Khi thay model, revision, kích thước vector, OCR engine, caption model hoặc quy tắc chunking, hãy tạo một index generation mới hoặc đánh dấu rõ phiên bản embedding. Tạo lại vector theo lô, chạy đánh giá trên tập chuẩn, so sánh kết quả và chỉ chuyển truy vấn sang index mới sau khi đạt tiêu chí. Giữ khả năng quay lại index cũ trong thời gian chuyển đổi nếu hệ thống yêu cầu tính liên tục.

Không trộn vector mới và cũ trong cùng không gian nếu chưa xác minh tính tương thích. Cùng kích thước vector không chứng minh hai model có cùng hệ tọa độ ngữ nghĩa. Khi xóa hoặc cập nhật tài liệu nguồn, phải đồng bộ các chunk, caption, transcript, keyframe và vector liên quan để kết quả không trỏ tới nội dung đã lỗi thời.

## 13. Lỗi thiết kế thường gặp

- **Coi PDF là một modality:** PDF chỉ là container; trang có thể là text, ảnh hoặc cả hai.
- **Cho rằng vision chat đồng nghĩa image embedding:** khả năng hiểu ảnh và khả năng trả vector để tìm kiếm là hai hợp đồng API khác nhau.
- **Gửi byte ảnh vào `Document` text:** `Document` text cần nội dung văn bản; media phải được xử lý bằng reader, media API hoặc adapter phù hợp.
- **Dùng caption thay cho ảnh mà không lưu nguồn:** kết quả chỉ phản ánh phần mô hình mô tả và người dùng không thể kiểm chứng ảnh gốc.
- **So sánh vector từ model khác nhau:** cùng số chiều không đồng nghĩa cùng embedding space.
- **Bỏ qua giới hạn media:** kích thước, MIME type, độ phân giải, thời lượng và batch limit có thể khác nhau theo provider.
- **Mất vị trí nguồn:** không lưu page, timestamp hoặc frame index khiến kết quả khó mở đúng nội dung.
- **Không version hóa pipeline:** thay OCR, caption, model hoặc preprocessing mà không tái lập chỉ mục có thể tạo dữ liệu không nhất quán.
- **Không áp dụng metadata filter và quyền truy cập:** truy xuất ngữ nghĩa không tự bảo đảm người dùng được phép xem nguồn dữ liệu.

## 14. Quy trình ra quyết định và triển khai

1. Kiểm kê file format và modality thực tế của kho dữ liệu.
2. Xác định người dùng cần tìm chữ, chủ đề, đặc trưng media hay kết hợp nhiều tín hiệu.
3. Với dữ liệu có thể chuyển thành text, chọn reader/OCR/transcription/caption và lưu nguồn gốc của nội dung dẫn xuất.
4. Chọn embedding model theo modality, ngôn ngữ, model ID, revision, số chiều và chất lượng trên tập đánh giá.
5. Kiểm tra release Spring AI, provider integration, API endpoint và model card để xác nhận modality được hỗ trợ.
6. Dùng `Document` + `EmbeddingModel` + `VectorStore` cho text; xây adapter/repository chuyên biệt khi cần ghi vector multimodal trực tiếp mà abstraction hiện tại không hỗ trợ.
7. Lưu metadata về nguồn, modality, model, phiên bản, vị trí và quyền truy cập.
8. Đánh giá từng modality và luồng truy vấn kết hợp; theo dõi chi phí, độ trễ và mức độ liên quan.
9. Khi đổi model hoặc pipeline tiền xử lý, tạo lại index có kiểm soát và chuyển đổi sau khi kiểm thử.

Với Spring AI, xử lý văn bản là đường tích hợp trực tiếp qua `EmbeddingModel` và `VectorStore`. Dữ liệu ảnh, âm thanh và video có thể được chuyển thành văn bản bằng OCR, caption hoặc transcript, hoặc được embedding trực tiếp nếu provider/model hỗ trợ. Cần xác minh khả năng theo đúng phiên bản, giữ nhất quán embedding space, lưu metadata nguồn và đánh giá riêng từng modality để xây dựng hệ thống truy xuất đáng tin cậy.
