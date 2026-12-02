# EmbeddingRequest, EmbeddingResponse và thứ tự các kết quả Embedding

Trong Spring AI, `EmbeddingModel` nhận văn bản cần mã hóa và trả về các vector embedding. Khi làm việc với một hoặc nhiều văn bản, hai kiểu dữ liệu quan trọng là `EmbeddingRequest` và `EmbeddingResponse`. Request mô tả đầu vào cùng tùy chọn của model; response chứa các kết quả embedding và metadata do model hoặc provider trả về.

Mỗi kết quả `Embedding` gắn với một vector và thông tin chỉ mục của đầu vào tương ứng. Việc hiểu đúng chỉ mục và thứ tự kết quả rất quan trọng khi tạo embedding theo lô: nếu ghép vector của văn bản A với metadata của văn bản B, hệ thống có thể lưu sai nội dung vào `VectorStore`, khiến các truy vấn sau trả về tài liệu không liên quan dù vector được tính hợp lệ.

Bài này trình bày cấu trúc request/response, cách ánh xạ từng embedding về văn bản gốc, cách xử lý batch và các kiểm tra cần có trong pipeline Spring AI.

## 1. Vị trí của EmbeddingRequest và EmbeddingResponse trong luồng xử lý

`EmbeddingModel` là abstraction của Spring AI để chuyển văn bản thành vector. Ứng dụng có thể gọi model với một `EmbeddingRequest`, nhận `EmbeddingResponse`, rồi dùng kết quả để lập chỉ mục hoặc thực hiện bước tiếp theo.

```mermaid
flowchart LR
    A[Danh sách văn bản] --> B[EmbeddingRequest]
    B --> C[EmbeddingModel]
    C --> D[Provider embedding API]
    D --> E[EmbeddingResponse]
    E --> F[Danh sách Embedding]
    F --> G[Ánh xạ theo index]
    G --> H[Ghép với Document và metadata]
    H --> I[VectorStore]
```

Vai trò của từng thành phần:

| Thành phần | Trách nhiệm |
|---|---|
| `EmbeddingModel` | Cung cấp giao diện gọi model embedding, che giấu chi tiết kết nối provider cụ thể |
| `EmbeddingRequest` | Mang danh sách văn bản đầu vào và các `EmbeddingOptions` áp dụng cho lần gọi |
| `EmbeddingOptions` | Mang các tùy chọn model được hỗ trợ, ví dụ tên model hoặc cấu hình số chiều nếu provider hỗ trợ |
| `EmbeddingResponse` | Đóng gói danh sách kết quả `Embedding` và metadata của phản hồi |
| `Embedding` | Đại diện cho một vector đầu ra cùng chỉ mục liên kết với phần tử đầu vào |
| `VectorStore` | Lưu vector cùng nội dung/metadata và hỗ trợ truy xuất tương đồng |

Request/response là ranh giới giữa ứng dụng và model embedding. `VectorStore` đảm nhiệm bước lưu trữ và tìm kiếm; nó không thay thế việc ghép đúng vector với văn bản nguồn.

## 2. EmbeddingRequest chứa những gì?

`EmbeddingRequest` biểu diễn một lần yêu cầu tạo embedding. Đầu vào thường là danh sách chuỗi văn bản, còn options mô tả cấu hình dành cho model hoặc provider.

Ở mức khái niệm, request có hai phần:

- **Instructions / input texts:** các văn bản cần tạo embedding. Một phần tử trong danh sách tương ứng với một đơn vị đầu vào, ví dụ một câu, một tài liệu ngắn hoặc một chunk đã được chuẩn bị.
- **EmbeddingOptions:** các tùy chọn cho lần gọi, chẳng hạn model cụ thể và những tham số mà provider hỗ trợ.

Ví dụ, một request có ba văn bản:

```text
index 0: "Spring AI cung cấp EmbeddingModel."
index 1: "VectorStore lưu trữ vector và metadata."
index 2: "PGvector hỗ trợ tìm kiếm vector trong PostgreSQL."
```

Chỉ mục đầu vào bắt đầu từ 0 trong danh sách của lần gọi này. Nếu ứng dụng chia danh sách thành nhiều request nhỏ, mỗi request có phạm vi chỉ mục riêng; phần ánh xạ về danh sách tổng phải do ứng dụng giữ lại.

### 2.1. Tạo request trong Spring AI

Ví dụ dưới đây minh họa cách tạo request và gọi `EmbeddingModel`. Tên model chỉ là ví dụ; cấu hình thực tế cần phù hợp với provider đang dùng và phiên bản Spring AI của dự án.

```java
import java.util.List;

import org.springframework.ai.embedding.EmbeddingModel;
import org.springframework.ai.embedding.EmbeddingOptions;
import org.springframework.ai.embedding.EmbeddingOptionsBuilder;
import org.springframework.ai.embedding.EmbeddingRequest;
import org.springframework.ai.embedding.EmbeddingResponse;

public class EmbeddingRequestExample {

    private final EmbeddingModel embeddingModel;

    public EmbeddingRequestExample(EmbeddingModel embeddingModel) {
        this.embeddingModel = embeddingModel;
    }

    public EmbeddingResponse createEmbeddings() {
        List<String> texts = List.of(
                "Spring AI cung cấp EmbeddingModel.",
                "VectorStore lưu trữ vector và metadata.",
                "PGvector hỗ trợ tìm kiếm vector trong PostgreSQL."
        );

        EmbeddingOptions options = EmbeddingOptionsBuilder.builder()
                .withModel("text-embedding-3-small")
                .build();

        EmbeddingRequest request = new EmbeddingRequest(texts, options);
        return embeddingModel.call(request);
    }
}
```

Một số provider có builder options riêng hoặc hỗ trợ tập tham số khác nhau. Chỉ cấu hình những thuộc tính mà model và adapter hiện tại thực sự hỗ trợ. Nếu ứng dụng dùng cấu hình mặc định của bean `EmbeddingModel`, có thể để việc chọn model ở cấu hình provider và xây request với options tương ứng theo API của phiên bản đang sử dụng.

### 2.2. Chọn đơn vị đầu vào

Mỗi phần tử đầu vào nên tương ứng với đơn vị mà ứng dụng muốn lưu và truy xuất. Trong pipeline RAG, đơn vị đó thường là một chunk, không nhất thiết là toàn bộ tài liệu gốc.

Trước khi tạo request, ứng dụng nên:

1. Chuẩn hóa văn bản theo quy tắc không làm mất nội dung có ý nghĩa.
2. Loại bỏ phần tử rỗng hoặc xử lý chúng theo quy tắc nghiệp vụ.
3. Giữ ID tài liệu, ID chunk và metadata bên ngoài danh sách văn bản.
4. Kiểm tra giới hạn kích thước đầu vào và giới hạn token của provider.
5. Lưu lại thứ tự đầu vào hoặc một khóa ánh xạ ổn định.

Không nên chỉ giữ một `List<String>` rồi bỏ mất liên kết với `Document` gốc. Khi response về, ứng dụng cần biết vector nào thuộc chunk nào để ghi đúng dữ liệu vào `VectorStore`.

## 3. EmbeddingResponse và danh sách Embedding

`EmbeddingResponse` đóng gói các kết quả được model trả về. Phần chính mà ứng dụng thường đọc là danh sách `Embedding` thông qua `getResults()`. Response cũng có thể mang metadata về lần gọi, tùy provider và adapter.

Một `Embedding` chứa vector đầu ra và chỉ mục của phần tử đầu vào mà nó đại diện. Với API Spring AI phổ biến, có thể đọc các thuộc tính bằng `getOutput()` và `getIndex()`.

```java
EmbeddingResponse response = embeddingModel.call(request);

List<Embedding> results = response.getResults();
for (Embedding embedding : results) {
    Integer inputIndex = embedding.getIndex();
    float[] vector = embedding.getOutput();

    // Dùng inputIndex để tìm văn bản nguồn tương ứng.
}
```

`getOutput()` là vector số được model tạo ra. Độ dài vector là số chiều embedding. Các vector cần tương thích về model, số chiều và cách tạo với cấu hình index trong vector store. Không nên giả định mọi provider đều dùng cùng số chiều hoặc cùng không gian vector.

Metadata của response có thể cung cấp thông tin bổ sung như dữ liệu sử dụng hoặc thông tin model nếu provider hỗ trợ. Cấu trúc và mức độ đầy đủ của metadata phụ thuộc adapter. Không nên dựa vào một trường metadata tùy chọn như thể nó luôn tồn tại ở mọi provider.

## 4. Thứ tự kết quả và ý nghĩa của index

Đây là điểm cần chú ý nhất khi gửi nhiều văn bản trong một request. Giả sử ứng dụng gửi danh sách:

| Vị trí đầu vào | Văn bản | ID chunk |
|---:|---|---|
| 0 | Spring AI cung cấp EmbeddingModel. | `chunk-a` |
| 1 | VectorStore lưu vector và metadata. | `chunk-b` |
| 2 | PGvector hỗ trợ tìm kiếm vector. | `chunk-c` |

Mỗi kết quả embedding cần được ghép về đúng vị trí đầu vào. Thuộc tính `index` của `Embedding` dùng để biểu diễn vị trí đầu vào tương ứng trong request. Ví dụ, kết quả có `index = 2` thuộc văn bản thứ ba, dù nó đang đứng ở vị trí nào trong danh sách `getResults()`.

Minh họa:

```text
Request inputs:
  [0] chunk-a
  [1] chunk-b
  [2] chunk-c

Response results (minh họa thứ tự trả về):
  result(index=2) -> vector của chunk-c
  result(index=0) -> vector của chunk-a
  result(index=1) -> vector của chunk-b

Ghép theo index:
  chunk-a <-> result(index=0)
  chunk-b <-> result(index=1)
  chunk-c <-> result(index=2)
```

Ví dụ thứ tự trên dùng để minh họa cách ánh xạ, không khẳng định mọi provider đều trả kết quả sai thứ tự. Adapter có thể giữ nguyên thứ tự provider trả về. Khi response có index, dùng index như khóa liên kết rõ ràng thay vì phụ thuộc vào vị trí hiện tại của phần tử trong `results`.

### 4.1. Không ghép theo vị trí một cách mù quáng

Đoạn code sau có thể gây lỗi nếu danh sách response không cùng thứ tự với danh sách đầu vào:

```java
for (int i = 0; i < texts.size(); i++) {
    String text = texts.get(i);
    float[] vector = response.getResults().get(i).getOutput();

    // Có thể ghép nhầm vector với text nếu thứ tự không khớp.
}
```

Nếu ứng dụng dựa trên hợp đồng của một adapter cụ thể bảo đảm thứ tự, cần ghi nhận giả định đó và kiểm thử khi nâng phiên bản. Khi có `index`, ánh xạ theo index giúp thể hiện ý định rõ ràng và phát hiện các trường hợp thiếu, trùng hoặc vượt phạm vi.

### 4.2. Kiểm tra index trước khi lưu

Một response hợp lệ cho batch có N phần tử cần có đủ kết quả cho các đầu vào mong đợi. Khi provider cung cấp index, ứng dụng có thể kiểm tra:

- Số lượng kết quả có bằng số đầu vào cần xử lý không?
- Index có nằm trong khoảng từ 0 đến N - 1 không?
- Có index nào xuất hiện nhiều lần không?
- Có index nào bị thiếu không?
- Vector đầu ra có rỗng hoặc sai số chiều không?

Ví dụ kiểm tra và ánh xạ:

```java
import java.util.HashMap;
import java.util.List;
import java.util.Map;

import org.springframework.ai.embedding.Embedding;
import org.springframework.ai.embedding.EmbeddingResponse;

public class EmbeddingResultMapper {

    public Map<Integer, Embedding> mapByInputIndex(
            int inputCount,
            EmbeddingResponse response) {

        List<Embedding> results = response.getResults();
        if (results.size() != inputCount) {
            throw new IllegalStateException(
                    "Embedding result count does not match input count");
        }

        Map<Integer, Embedding> byIndex = new HashMap<>();
        for (Embedding embedding : results) {
            Integer index = embedding.getIndex();
            if (index == null || index < 0 || index >= inputCount) {
                throw new IllegalStateException("Invalid embedding input index");
            }
            if (byIndex.putIfAbsent(index, embedding) != null) {
                throw new IllegalStateException("Duplicate embedding input index");
            }

            float[] output = embedding.getOutput();
            if (output == null || output.length == 0) {
                throw new IllegalStateException("Empty embedding vector");
            }
        }

        if (byIndex.size() != inputCount) {
            throw new IllegalStateException("Missing embedding result index");
        }

        return byIndex;
    }
}
```

Đây là ví dụ kiểm tra ở tầng ứng dụng. Nếu một adapter không cung cấp index, cần dựa trên hợp đồng thứ tự được tài liệu hóa của adapter đó hoặc tạo request nhỏ hơn để giữ ánh xạ đơn giản. Không tự tạo index dựa trên thứ tự hoàn thành của các tác vụ bất đồng bộ.

## 5. Ghép kết quả embedding với Document gốc

Trong ứng dụng thực tế, văn bản thường đi cùng ID và metadata. Có thể giữ một danh sách `Document` hoặc một cấu trúc riêng trước khi gửi phần nội dung sang `EmbeddingModel`.

Ví dụ ánh xạ về danh sách nguồn theo index:

```java
List<Document> chunks = List.of(
        new Document("Spring AI cung cấp EmbeddingModel.",
                Map.of("chunkId", "chunk-a")),
        new Document("VectorStore lưu vector và metadata.",
                Map.of("chunkId", "chunk-b")),
        new Document("PGvector hỗ trợ tìm kiếm vector.",
                Map.of("chunkId", "chunk-c"))
);

List<String> texts = chunks.stream()
        .map(Document::getText)
        .toList();

EmbeddingResponse response = embeddingModel.call(
        new EmbeddingRequest(texts, embeddingOptions));

Map<Integer, Embedding> embeddingsByIndex =
        resultMapper.mapByInputIndex(texts.size(), response);

for (int i = 0; i < chunks.size(); i++) {
    Document source = chunks.get(i);
    Embedding embedding = embeddingsByIndex.get(i);

    String chunkId = (String) source.getMetadata().get("chunkId");
    float[] vector = embedding.getOutput();

    // Lưu vector cùng chunkId, nội dung và metadata tương ứng.
}
```

Đoạn mã tập trung minh họa quan hệ giữa danh sách nguồn và kết quả. Phần ghi vào `VectorStore` có thể dùng API lưu `Document` của phiên bản Spring AI đang triển khai; abstraction `VectorStore` thường tự gọi embedding model được cấu hình khi thêm document. Nếu ứng dụng tự gọi `EmbeddingModel` như ví dụ, cần dùng API backend phù hợp để lưu vector đã tạo và tránh tạo embedding lần thứ hai ngoài ý muốn.

Một lựa chọn đơn giản hơn là để `VectorStore` quản lý bước embedding khi thêm `Document`. Khi đó ứng dụng chỉ cần bảo đảm nội dung và metadata của từng document đúng. Việc gọi `EmbeddingModel` trực tiếp phù hợp khi cần kiểm soát pipeline, xử lý batch, kiểm tra vector hoặc tích hợp với một backend riêng.

## 6. Thứ tự khi chia batch và chạy song song

Một tài liệu lớn có thể được chia thành nhiều chunk, và số chunk có thể vượt giới hạn mỗi request của provider. Ứng dụng thường chia danh sách thành các batch nhỏ hơn.

Ví dụ danh sách tổng có 7 chunk, batch size bằng 3:

| Batch | Vị trí toàn cục | Index cục bộ trong request |
|---|---|---|
| 1 | 0, 1, 2 | 0, 1, 2 |
| 2 | 3, 4, 5 | 0, 1, 2 |
| 3 | 6 | 0 |

Index trong mỗi request batch thường bắt đầu lại từ 0. Vì vậy, không thể lấy `Embedding.getIndex()` của batch thứ hai rồi dùng trực tiếp như index toàn cục. Cần giữ offset hoặc bảng ánh xạ từ index cục bộ về ID chunk/vị trí toàn cục.

```text
Global chunk index:  0  1  2 | 3  4  5 | 6
Batch number:        1  1  1 | 2  2  2 | 3
Local input index:   0  1  2 | 0  1  2 | 0
Global offset:       0        3        6
```

Khi xử lý song song, batch hoàn thành không theo thứ tự gửi. Ví dụ batch 3 có thể trả về trước batch 1. Không nên append kết quả theo thứ tự hoàn thành rồi ghép với danh sách chunk ban đầu. Hãy gắn mỗi batch với ID/offset riêng, sau đó ánh xạ từng kết quả trong batch về đúng chunk.

Các quy tắc cần giữ:

- Mỗi batch có ID hoặc offset toàn cục ổn định.
- Index cục bộ chỉ có ý nghĩa trong request tương ứng.
- Lưu kết quả theo khóa chunk hoặc vị trí toàn cục, không theo thứ tự tác vụ hoàn tất.
- Khi retry một batch, không ghi đè nhầm vector của batch khác.
- Chỉ đánh dấu batch hoàn tất sau khi đã kiểm tra đủ kết quả và ghi dữ liệu thành công.

## 7. Kích thước batch, giới hạn provider và lỗi một phần

Gửi nhiều văn bản trong một request có thể giảm overhead mạng và tăng thông lượng. Tuy nhiên, batch quá lớn có thể vượt giới hạn số input, token trên mỗi input hoặc tổng token của provider. Giới hạn cụ thể khác nhau theo model và dịch vụ.

Khi chọn batch size, cần cân nhắc:

- Số lượng văn bản trong một request.
- Số token của từng văn bản và tổng token của batch.
- Kích thước vector đầu ra và bộ nhớ tạm.
- Giới hạn request, rate limit và quota của provider.
- Thời gian phản hồi và mức độ song song cho phép.
- Khả năng retry mà không tạo bản ghi trùng hoặc ghép nhầm dữ liệu.

Không có một batch size tối ưu cho mọi model. Nên đo trên dữ liệu đại diện và điều chỉnh theo giới hạn được công bố của provider. Nếu một batch lỗi, có thể chia nhỏ để xác định văn bản gây lỗi hoặc giảm tải, nhưng phải giữ nguyên ánh xạ chunk ban đầu.

### 7.1. Retry có kiểm soát

Lỗi timeout hoặc rate limit có thể xảy ra khi tạo embedding. Retry nên có giới hạn, backoff và xử lý lỗi theo batch. Cần phân biệt lỗi tạm thời với lỗi dữ liệu đầu vào như văn bản vượt giới hạn hoặc không hợp lệ.

Khi retry:

1. Giữ nguyên ID batch và danh sách chunk gốc.
2. Chỉ retry những phần chưa có kết quả hợp lệ.
3. Không nối thêm vector trùng nếu lần gọi trước đã ghi thành công nhưng client chưa nhận được xác nhận.
4. Kiểm tra tính đầy đủ của index trước khi đánh dấu batch hoàn tất.
5. Ghi log provider, model, số lượng input, thời gian, lỗi và số lần retry; tránh ghi nội dung nhạy cảm không cần thiết.

Nếu cần khả năng phục hồi sau khi tiến trình dừng, lưu trạng thái batch và khóa idempotency ở tầng điều phối. Không dựa vào thứ tự response để đoán batch nào đã ghi thành công.

## 8. Kiểm tra chất lượng vector trước khi lưu

Sau khi ánh xạ đúng văn bản, ứng dụng vẫn cần kiểm tra vector và tính tương thích với vector store.

### 8.1. Kiểm tra số chiều

Các vector trong cùng một index phải có số chiều tương thích với cột vector và cấu hình index. Ví dụ, nếu schema PGvector được tạo cho vector 1536 chiều thì vector có 768 hoặc 3072 chiều không thể được lưu như cùng một kiểu dữ liệu đó.

Khi thay model hoặc cấu hình dimensions, cần xác định cách tạo lại embedding và index. Không ghép vector từ hai model khác nhau chỉ vì chúng có cùng số chiều; cùng số chiều không có nghĩa là cùng không gian ngữ nghĩa.

### 8.2. Kiểm tra giá trị

Tùy yêu cầu hệ thống, có thể kiểm tra:

- Vector không null và không rỗng.
- Mọi phần tử là số hữu hạn, không phải `NaN` hoặc vô cực.
- Số chiều đúng với cấu hình.
- Vector được ghép với đúng model, phiên bản và nội dung nguồn.
- Không ghi trùng chunk do retry hoặc chạy lại ingestion.

Không tự chuẩn hóa hoặc cắt vector nếu chưa hiểu yêu cầu của model và metric. Biến đổi vector không đúng có thể làm thay đổi thứ tự tìm kiếm.

### 8.3. Lưu thông tin tái tạo

Nên lưu các thông tin cần thiết để biết vector được tạo từ đâu:

| Thuộc tính | Mục đích |
|---|---|
| `documentId`, `chunkId` | Liên kết vector với nội dung nguồn |
| `model` và phiên bản model | Biết model đã tạo vector |
| `dimensions` | Kiểm tra tương thích schema |
| `contentHash` hoặc phiên bản nội dung | Phát hiện nội dung đã thay đổi |
| `createdAt` | Theo dõi thời điểm tạo embedding |
| Metadata nghiệp vụ | Lọc đúng phạm vi và nguồn |

Thông tin cụ thể phụ thuộc schema của ứng dụng. Không phải mọi metadata đều cần đưa vào vector store; các trường nhạy cảm cần tuân thủ chính sách dữ liệu và quyền truy cập.

## 9. Các lỗi thường gặp khi xử lý request/response

| Lỗi | Nguyên nhân | Cách phòng tránh |
|---|---|---|
| Vector gắn với sai document | Ghép `results.get(i)` với `inputs.get(i)` khi thứ tự không được bảo đảm | Dùng `Embedding.getIndex()` hoặc hợp đồng thứ tự đã xác minh |
| Thiếu một số chunk | Response thiếu kết quả hoặc batch lỗi một phần | Kiểm tra số lượng và tập index trước khi lưu |
| Ghi trùng vector | Retry sau timeout nhưng lần trước đã ghi thành công | Dùng khóa idempotency và upsert theo chunk ID/version |
| Index vượt phạm vi | Nhầm index cục bộ với index toàn cục | Lưu offset hoặc mapping cho từng batch |
| Sai số chiều | Model hoặc cấu hình dimensions thay đổi | Kiểm tra chiều và kế hoạch tái embedding/index |
| Vector rỗng hoặc không hợp lệ | Provider lỗi, dữ liệu đầu vào bất thường hoặc adapter có vấn đề | Kiểm tra null, length và giá trị hữu hạn |
| Kết quả giữa các model bị trộn | Ghi vector khác model vào cùng index | Gắn model/version và tách index khi cần |
| Chi phí tăng bất thường | Gửi lại văn bản không đổi hoặc batch quá nhỏ | Dùng content hash, batch hợp lý và theo dõi usage |

Một lỗi ghép vector với sai văn bản có thể khó phát hiện vì vector vẫn có đủ số chiều và được lưu thành công. Vì vậy, kiểm tra mapping theo ID và index là bước cần thiết, không chỉ là kiểm tra kỹ thuật phụ.

## 10. Ví dụ quy trình hoàn chỉnh ở mức ứng dụng

Giả sử ứng dụng nhận một danh sách chunk đã chuẩn bị. Mỗi chunk có `chunkId`, nội dung và metadata. Quy trình nên giữ mapping trước khi gọi model:

```java
record ChunkInput(String chunkId, String text, Map<String, Object> metadata) {}

List<ChunkInput> chunks = loadPreparedChunks();
List<String> texts = chunks.stream()
        .map(ChunkInput::text)
        .toList();

EmbeddingRequest request = new EmbeddingRequest(texts, embeddingOptions);
EmbeddingResponse response = embeddingModel.call(request);

Map<Integer, Embedding> byIndex = resultMapper.mapByInputIndex(
        chunks.size(), response);

for (int inputIndex = 0; inputIndex < chunks.size(); inputIndex++) {
    ChunkInput source = chunks.get(inputIndex);
    Embedding result = byIndex.get(inputIndex);

    vectorRepository.upsert(
            source.chunkId(),
            source.text(),
            result.getOutput(),
            source.metadata());
}
```

`loadPreparedChunks()` và `vectorRepository.upsert()` là các thành phần do ứng dụng định nghĩa, dùng để minh họa quy trình. Khi triển khai, cần bổ sung transaction hoặc cơ chế batch commit phù hợp với backend. Nếu lưu theo lô, hãy bảo đảm một chunk chỉ được đánh dấu hoàn tất sau khi vector và metadata của chính chunk đó được ghi thành công.

Quy trình này giữ một quan hệ rõ ràng:

\[
\text{chunkId}_i \longleftrightarrow \text{text}_i
\longleftrightarrow \text{Embedding}_{index=i}
\longleftrightarrow \text{vector}_i
\]

Nếu không duy trì được quan hệ đó, mọi bước tìm kiếm sau này đều có thể trả về nội dung không khớp với vector đã lập chỉ mục.

## 11. Checklist vận hành

Trước khi đưa pipeline embedding vào môi trường thật, hãy xác nhận:

- [ ] Request chứa đúng danh sách văn bản và đúng options của model.
- [ ] Mỗi văn bản có ID nguồn hoặc mapping ổn định.
- [ ] Số lượng kết quả khớp với số lượng đầu vào cần xử lý.
- [ ] Index của mỗi kết quả hợp lệ, không trùng và không thiếu nếu adapter cung cấp index.
- [ ] Nếu adapter không cung cấp index, thứ tự kết quả được tài liệu hóa và đã kiểm thử.
- [ ] Batch song song được ghép bằng ID/offset, không theo thứ tự hoàn thành.
- [ ] Vector có số chiều và giá trị hợp lệ.
- [ ] Model/version của vector tương thích với index đích.
- [ ] Retry không tạo bản ghi trùng hoặc ghi đè nhầm chunk.
- [ ] Metadata, quyền truy cập và nguồn nội dung được lưu cùng đúng chunk.
- [ ] Usage, latency, lỗi và số lần retry được theo dõi để tối ưu chi phí.

## 12. Ghi nhớ

- `EmbeddingRequest` mang danh sách văn bản và options cho một lần tạo embedding.
- `EmbeddingResponse` chứa danh sách `Embedding` cùng metadata phản hồi nếu adapter cung cấp.
- Mỗi `Embedding` biểu diễn vector đầu ra và index liên kết với đầu vào tương ứng.
- Khi xử lý nhiều văn bản, dùng index hoặc hợp đồng thứ tự đã xác minh để ghép kết quả với đúng document/chunk.
- Index trong batch thường là cục bộ; khi chia batch hoặc chạy song song, cần lưu offset và ID ổn định.
- Kiểm tra số lượng, index, số chiều, giá trị vector và model/version trước khi ghi vào `VectorStore`.
- Nếu `VectorStore` tự quản lý embedding khi thêm document, tránh gọi model lần nữa nếu không có nhu cầu rõ ràng.

Nắm vững request, response và quan hệ thứ tự giúp pipeline `EmbeddingModel` tạo vector đúng với nội dung nguồn, đồng thời giảm lỗi âm thầm khi batch, retry, lưu trữ và cập nhật dữ liệu trong hệ thống Spring AI.
