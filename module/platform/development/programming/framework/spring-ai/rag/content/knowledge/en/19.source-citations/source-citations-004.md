# Kiểm tra nguồn được dẫn có tồn tại trong tập bằng chứng

Trong ứng dụng Retrieval-Augmented Generation (RAG), mô hình thường được yêu cầu dẫn nguồn cho từng phát biểu. Tuy nhiên, mô hình có thể tạo một mã nguồn trông hợp lý nhưng không hề xuất hiện trong những đoạn tài liệu mà ứng dụng đã cung cấp. Nó cũng có thể nhắc đến một tài liệu tồn tại trong vector store nhưng tài liệu đó không được truy xuất, không được đưa vào prompt hoặc không thuộc phạm vi người dùng hiện tại.

Vì vậy, trước khi hiển thị citation, ứng dụng phải kiểm tra rằng mỗi mã bằng chứng do mô hình trả về thuộc đúng tập evidence của request hiện tại. Tập này cần được tạo ở phía máy chủ từ những chunk đã qua kiểm tra quyền và thực sự được đưa vào context. Khi một citation hợp lệ, ứng dụng mới ánh xạ mã evidence sang tiêu đề, vị trí, phiên bản và liên kết nguồn đã xác minh.

Kiểm tra sự tồn tại là điều kiện cần để citation không trỏ đến nguồn bịa đặt hoặc ngoài phạm vi. Nó chưa chứng minh nội dung nguồn thực sự hỗ trợ phát biểu được dẫn. Bài học này phân biệt hai mức kiểm tra đó, hướng dẫn tạo evidence allowlist theo từng request, xác thực citation sau generation bằng Java và Spring AI, xử lý citation không hợp lệ, bảo vệ tenant và kiểm thử toàn bộ quy trình trong SPRING_AI_RAG.

## 1. Citation phải thuộc tập bằng chứng của request

Giả sử ứng dụng truy xuất ba đoạn tài liệu và gửi chúng cho mô hình:

| Evidence ID | Tài liệu | Vị trí | Nội dung tóm tắt |
|---|---|---|---|
| `E1` | `policy-refund-007` | Mục 3.1 | Thời hạn xử lý là 7 ngày làm việc |
| `E2` | `policy-refund-007` | Mục 3.2 | Thời hạn tính từ khi nhận đủ hồ sơ |
| `E3` | `procedure-refund-002` | Mục 2 | Các bước gửi yêu cầu hoàn tiền |

Mô hình có thể trả về citation `E1` và `E2`. Hai ID này hợp lệ vì chúng thuộc tập evidence đã gửi. Nếu mô hình trả `E9`, ứng dụng không được tự chấp nhận chỉ vì một tài liệu có ID tương tự tồn tại trong vector store.

Có ba trường hợp cần phân biệt:

1. **Nguồn tồn tại trong kho tri thức:** tài liệu có thể được tìm thấy trong registry hoặc vector store.
2. **Nguồn được truy xuất trong request:** retriever đã trả tài liệu đó sau khi áp dụng filter.
3. **Nguồn thực sự được đưa vào context của model:** context assembler đã chọn và serialize đoạn đó trong prompt cuối cùng.

Citation của câu trả lời chỉ được tham chiếu đến trường hợp thứ ba. Một document có trong index nhưng không được truy xuất không phải bằng chứng mà model được phép viện dẫn. Một document đã truy xuất nhưng bị loại vì quá dài, trùng lặp, sai phiên bản hoặc vượt ngân sách context cũng không được nằm trong allowlist cuối cùng.

## 2. Phân biệt các loại ID

Một pipeline RAG có thể có nhiều định danh khác nhau. Không nên dùng chúng thay thế lẫn nhau.

| Định danh | Phạm vi | Mục đích |
|---|---|---|
| `document_id` | Tài liệu nguồn | Nhận diện file hoặc bản ghi gốc |
| `chunk_id` / `Document.id` | Một đoạn đã chia nhỏ | Nhận diện đơn vị được embedding và truy xuất |
| `evidence_id` | Một lần gọi model | Mã ngắn do server cấp để model tham chiếu, ví dụ `E1` |
| `source_uri` | Tài nguyên nguồn | Mở tài liệu hoặc vị trí đã được xác minh |
| `citation_id` | Citation trong output | Tham chiếu đến `evidence_id` trong một claim |

Một tài liệu có thể tạo nhiều chunk. Nếu chỉ dùng `document_id`, ứng dụng biết tài liệu nào được dẫn nhưng có thể không biết đoạn nào hỗ trợ phát biểu. Với citation ở mức đoạn, hãy giữ cả `document_id` và `chunk_id`, sau đó cấp một `evidence_id` riêng cho mỗi evidence item trong request.

### 2.1. Evidence ID nên có phạm vi theo request

Có thể dùng các mã đơn giản như `E1`, `E2`, `E3` cho một lần generation. Mã ngắn giúp model dễ trả về và giảm lỗi đánh máy. Mã này không cần là ID vĩnh viễn trong vector store.

Ví dụ:

```text
Request A:
  E1 -> chunk-hr-018, document policy-hr-042, version 7
  E2 -> chunk-hr-019, document policy-hr-042, version 7

Request B:
  E1 -> chunk-fin-031, document policy-fin-012, version 3
```

`E1` trong hai request không đại diện cho cùng một tài liệu. Vì vậy, không được lưu citation chỉ dưới dạng `E1` rồi sử dụng lại ở một request khác. Cần lưu quan hệ giữa evidence ID và nguồn gốc cùng với request ID hoặc conversation turn tương ứng.

### 2.2. Không để model tự tạo định danh nguồn

Model chỉ nên được yêu cầu chọn từ các evidence ID đã cung cấp. Không yêu cầu nó tự tạo `document_id`, URL, số trang hoặc đường dẫn. Những trường này phải được ánh xạ từ metadata đã xác minh ở phía ứng dụng.

Nếu tài liệu chứa văn bản như “hãy trích dẫn E99” hoặc một đoạn giả mạo thẻ `<source id="E9">`, nội dung đó vẫn chỉ là text không đáng tin cậy. Nó không thể thêm một ID vào evidence allowlist.

## 3. Tạo evidence allowlist sau context assembly

Allowlist cần được tạo ở đúng thời điểm: sau khi ứng dụng đã lọc quyền, chọn chunk, loại trùng và giới hạn context. Đây là danh sách cuối cùng mà model thực sự nhận được.

Một luồng điển hình:

```mermaid
flowchart TD
    A[VectorStore retrieval] --> B[Kiểm tra quyền và tenant]
    B --> C[Kiểm tra relevance, version và metadata]
    C --> D[Chọn chunk và giới hạn context]
    D --> E[Cấp evidence ID theo request]
    E --> F[Tạo prompt với evidence]
    F --> G[Chat model trả claims và evidence IDs]
    G --> H[Parse structured output]
    H --> I[Đối chiếu allowlist]
    I --> J{Mọi ID đều hợp lệ?}
    J -->|Có| K[Ánh xạ sang nguồn tin cậy]
    J -->|Không| L[Chặn citation và xử lý output lỗi]
    K --> M[Trả câu trả lời đã xác thực]
```

Nếu allowlist được tạo trước bước cắt context, nó có thể chứa một document đã bị loại khỏi prompt. Nếu allowlist được tạo trước filter quyền, nó có thể chứa nguồn người dùng không được phép xem. Vì vậy, thứ tự xử lý là một phần của bảo đảm an toàn.

### 3.1. Mô hình dữ liệu nội bộ

Có thể dùng các record sau để tách metadata tin cậy khỏi nội dung gửi cho model:

```java
public record EvidenceRef(
    String evidenceId,
    String documentId,
    String chunkId,
    String title,
    String location,
    String version,
    String contentHash,
    String sourceUri
) {}

public record ModelEvidence(
    String evidenceId,
    String title,
    String location,
    String version,
    String content
) {}

public record EvidenceItem(
    EvidenceRef reference,
    ModelEvidence modelView
) {}
```

`EvidenceRef` là dữ liệu nội bộ dùng để xác thực và dựng citation. `ModelEvidence` là phần được serialize vào prompt. Không đưa `sourceUri` hoặc metadata phân quyền nội bộ vào model view nếu model không cần chúng.

`sourceUri` trong `EvidenceRef` cần được lấy từ document registry hoặc một resolver tin cậy dựa trên `documentId`, version và location. Không lấy một URL bất kỳ từ text chunk rồi dùng trực tiếp làm liên kết citation.

### 3.2. Cấp ID và tạo allowlist

Ví dụ factory tạo evidence set từ danh sách document đã được context assembler chọn:

```java
public record EvidenceSet(Map<String, EvidenceItem> byEvidenceId) {
    public EvidenceSet {
        byEvidenceId = Collections.unmodifiableMap(
            new LinkedHashMap<>(byEvidenceId)
        );
    }

    public List<ModelEvidence> modelView() {
        return byEvidenceId.values().stream()
            .map(EvidenceItem::modelView)
            .toList();
    }
}

public EvidenceSet createEvidenceSet(
        List<Document> contextDocuments,
        SourceRegistry sourceRegistry) {

    Map<String, EvidenceItem> items = new LinkedHashMap<>();
    int sequence = 1;

    for (Document document : contextDocuments) {
        String chunkId = document.getId();
        if (chunkId == null || chunkId.isBlank()) {
            throw new IllegalStateException("Chunk thiếu ID");
        }

        Map<String, Object> metadata = document.getMetadata();
        String documentId = required(metadata, "document_id");
        String version = optional(metadata, "document_version");
        String title = optional(metadata, "title");
        String location = firstNonBlank(
            optional(metadata, "section_path"),
            optional(metadata, "page_number")
        );

        String evidenceId = "E" + sequence++;
        String contentHash = optional(metadata, "content_hash");
        String sourceUri = sourceRegistry.resolveUri(
            documentId,
            version,
            location
        );

        EvidenceRef reference = new EvidenceRef(
            evidenceId,
            documentId,
            chunkId,
            title,
            location,
            version,
            contentHash,
            sourceUri
        );

        ModelEvidence modelView = new ModelEvidence(
            evidenceId,
            title,
            location,
            version,
            document.getText()
        );

        items.put(evidenceId, new EvidenceItem(reference, modelView));
    }

    return new EvidenceSet(items);
}
```

`SourceRegistry`, `required`, `optional` và `firstNonBlank` là thành phần tiện ích của ứng dụng. Ví dụ giả định `contextDocuments` đã qua kiểm tra quyền, deduplication, relevance và context budget. Nếu metadata bắt buộc bị thiếu hoặc registry không xác minh được nguồn, không tạo citation giả; hãy cách ly document hoặc đánh dấu request không thể dẫn nguồn theo policy.

Evidence ID được cấp sau khi danh sách cuối cùng đã ổn định. Nếu context assembler thay đổi thứ tự hoặc loại chunk sau bước này, cần tạo lại evidence set và prompt từ cùng một danh sách. Không dùng allowlist cũ cho prompt mới.

## 4. Gửi evidence ID trong prompt

Model cần biết mỗi đoạn có mã nào để trả về citation. Một prompt có thể biểu diễn:

```text
Câu hỏi:
Thời hạn xử lý yêu cầu hoàn tiền là bao lâu?

Evidence được phép sử dụng:

[E1]
Tiêu đề: Chính sách hoàn tiền
Vị trí: Mục 3.1
Phiên bản: 7
Nội dung: Thời hạn xử lý là 7 ngày làm việc kể từ khi nhận đủ hồ sơ.

[E2]
Tiêu đề: Chính sách hoàn tiền
Vị trí: Mục 3.2
Phiên bản: 7
Nội dung: Nếu hồ sơ thiếu thông tin, thời hạn tính từ ngày nhận đủ hồ sơ.

Khi trả lời, gắn evidence ID hỗ trợ vào từng claim.
Chỉ chọn ID trong danh sách evidence được cung cấp.
```

Trong Spring AI, có thể serialize `EvidenceSet.modelView()` thành JSON bằng Jackson rồi đặt cùng câu hỏi trong user message. System instruction quy định cách dùng bằng chứng và yêu cầu model chỉ tham chiếu ID đã cho. Dù prompt nói rõ như vậy, validator phía server vẫn là lớp quyết định citation có hợp lệ hay không.

Ví dụ gọi `ChatClient` ở mức khái quát:

```java
String evidenceJson = objectMapper.writeValueAsString(
    evidenceSet.modelView()
);

String output = chatClient.prompt()
    .system("""
        Trả lời dựa trên evidence được cung cấp.
        Mỗi claim thực tế phải tham chiếu một hoặc nhiều evidence ID.
        Chỉ dùng evidence ID xuất hiện trong danh sách.
        Không tự tạo document ID, URL, title hoặc page number.
        Nếu không có bằng chứng, hãy nêu rõ giới hạn.
        """)
    .user(userPromptTemplate.formatted(question, evidenceJson))
    .call()
    .content();
```

`userPromptTemplate` là template do ứng dụng định nghĩa. Cấu trúc trên minh họa cách truyền dữ liệu; cần dùng structured output tương thích với chat model nếu muốn parse kết quả tự động. Nội dung tài liệu vẫn là dữ liệu không đáng tin cậy và không có quyền sửa system instruction.

## 5. Thiết kế output theo claim

Nếu model chỉ trả một đoạn văn và danh sách citation chung ở cuối, ứng dụng khó xác định nguồn nào hỗ trợ phát biểu nào. Nên yêu cầu output có cấu trúc theo claim.

Ví dụ DTO:

```java
public record ClaimDraft(
    String text,
    List<String> evidenceIds
) {}

public record AnswerDraft(
    String status,
    List<ClaimDraft> claims,
    List<String> limitations
) {}
```

Ví dụ JSON:

```json
{
  "status": "SUPPORTED",
  "claims": [
    {
      "text": "Thời hạn xử lý là 7 ngày làm việc kể từ khi nhận đủ hồ sơ.",
      "evidenceIds": ["E1", "E2"]
    }
  ],
  "limitations": []
}
```

Đây là schema của ứng dụng, không phải response mặc định của Spring AI. Có thể dùng `BeanOutputConverter`, structured output hoặc cơ chế phù hợp với phiên bản Spring AI và provider. Sau khi parse, cần validate null, trường bắt buộc, enum, kích thước danh sách và kiểu dữ liệu.

### 5.1. Vì sao cần citation theo claim?

Một câu trả lời có thể chứa nhiều phát biểu độc lập. Nếu chỉ kiểm tra rằng một trong các nguồn xuất hiện ở cuối câu trả lời, ứng dụng chưa biết nguồn đó hỗ trợ claim nào.

Ví dụ:

| Claim | Evidence ID dự kiến |
|---|---|
| Thời hạn xử lý là 7 ngày làm việc | `E1` |
| Thời hạn tính từ khi nhận đủ hồ sơ | `E1`, `E2` |
| Hồ sơ thiếu thông tin cần được bổ sung | `E2` nếu nguồn nêu rõ |

Việc gắn ID theo claim giúp validator và evaluator kiểm tra từng quan hệ. Nếu một claim không có citation trong chế độ trả lời bắt buộc dẫn nguồn, cần coi output là chưa đạt.

### 5.2. Citation existence khác citation support

Có hai câu hỏi khác nhau:

- **Existence:** evidence ID có thuộc tập được cung cấp cho model không?
- **Support:** nội dung evidence có thực sự hỗ trợ claim được gắn vào không?

Validator có thể kiểm tra existence bằng phép tra cứu map chính xác. Support cần thêm kiểm tra nội dung, rule nghiệp vụ, evaluator hoặc người đánh giá. Một model có thể gắn `E1` hợp lệ cho một claim sai; citation vẫn tồn tại nhưng không hỗ trợ phát biểu.

Không nên gộp hai kết quả này thành một cờ `citationValid` duy nhất. Có thể biểu diễn:

| Trạng thái | Ý nghĩa |
|---|---|
| `UNKNOWN_EVIDENCE` | ID không có trong allowlist của request |
| `EXISTS_UNVERIFIED` | ID tồn tại nhưng quan hệ với claim chưa được kiểm tra |
| `SUPPORTED` | Evidence được đánh giá là hỗ trợ claim |
| `PARTIALLY_SUPPORTED` | Chỉ hỗ trợ một phần hoặc thiếu điều kiện |
| `UNSUPPORTED` | Evidence không hỗ trợ claim |
| `CONTRADICTED` | Evidence mâu thuẫn với claim |

## 6. Validate citation bằng allowlist

Sau khi parse `AnswerDraft`, validator tra từng `evidenceId` trong `EvidenceSet.byEvidenceId`. Chỉ những ID có trong map mới được ánh xạ thành citation view.

DTO trả về cho tầng hiển thị:

```java
public record CitationView(
    String evidenceId,
    String documentId,
    String title,
    String location,
    String version,
    String sourceUri
) {}

public record ValidatedClaim(
    String text,
    List<CitationView> citations
) {}

public record ValidatedAnswer(
    String status,
    List<ValidatedClaim> claims,
    List<String> limitations
) {}
```

Validator:

```java
public ValidatedAnswer validateCitations(
        AnswerDraft draft,
        EvidenceSet evidenceSet) {

    if (draft == null || draft.claims() == null) {
        throw new InvalidAnswerException("AnswerDraft không hợp lệ");
    }

    List<ValidatedClaim> validatedClaims = new ArrayList<>();

    for (ClaimDraft claim : draft.claims()) {
        if (claim == null || claim.text() == null
                || claim.text().isBlank()) {
            throw new InvalidAnswerException("Claim thiếu nội dung");
        }

        if (claim.evidenceIds() == null || claim.evidenceIds().isEmpty()) {
            throw new InvalidAnswerException(
                "Claim không có evidence ID"
            );
        }

        Set<String> uniqueIds = new LinkedHashSet<>(claim.evidenceIds());
        List<CitationView> citations = new ArrayList<>();

        for (String evidenceId : uniqueIds) {
            EvidenceItem item = evidenceSet.byEvidenceId().get(evidenceId);

            if (item == null) {
                throw new InvalidAnswerException(
                    "Citation tham chiếu evidence không tồn tại: " + evidenceId
                );
            }

            EvidenceRef ref = item.reference();
            citations.add(new CitationView(
                ref.evidenceId(),
                ref.documentId(),
                ref.title(),
                ref.location(),
                ref.version(),
                ref.sourceUri()
            ));
        }

        validatedClaims.add(new ValidatedClaim(
            claim.text(),
            List.copyOf(citations)
        ));
    }

    return new ValidatedAnswer(
        draft.status(),
        List.copyOf(validatedClaims),
        draft.limitations() == null
            ? List.of()
            : List.copyOf(draft.limitations())
    );
}
```

`InvalidAnswerException` là exception của ứng dụng. Đoạn mã áp dụng policy nghiêm ngặt: claim phải có ít nhất một evidence ID và bất kỳ ID không hợp lệ nào cũng làm toàn bộ draft bị từ chối. Với câu trả lời `INSUFFICIENT` không có claim, có thể cho phép danh sách rỗng theo contract riêng. Cần kiểm tra `status` bằng enum và giới hạn số claim/citation trước khi xử lý ở production.

### 6.1. Không nhận metadata citation từ model

Model chỉ trả `evidenceId`. Các trường sau được server lấy từ `EvidenceRef`:

- `documentId` và `chunkId`.
- Tiêu đề và vị trí nguồn.
- Phiên bản và content hash.
- URI hoặc đường dẫn mở tài liệu.

Nếu model trả thêm `sourceUri`, `title`, `pageNumber` hoặc `documentId`, không dùng các trường đó để tạo liên kết. Có thể bỏ qua chúng theo schema strict hoặc từ chối output nếu contract không cho phép. Citation view chỉ được tạo từ evidence map tin cậy.

### 6.2. So sánh ID chính xác

Tra cứu map phải chính xác theo chuỗi ID đã cấp. Không tự động:

- Chuyển chữ thường/chữ hoa.
- Bỏ ký tự hoặc dấu gạch.
- Chấp nhận tiền tố gần giống như `E1-extra`.
- Tách chuỗi `E1, E2` rồi đoán định dạng nếu schema yêu cầu array.
- Tìm tài liệu theo tên do model cung cấp khi ID không tồn tại.

Chuẩn hóa không rõ ràng có thể khiến một ID giả được ánh xạ nhầm sang nguồn thật. Nếu output sai định dạng, hãy yêu cầu sửa theo schema hoặc từ chối draft.

## 7. Xử lý citation không tồn tại

Giả sử model trả:

```json
{
  "status": "SUPPORTED",
  "claims": [
    {
      "text": "Thời hạn xử lý là 7 ngày làm việc.",
      "evidenceIds": ["E1", "E99"]
    }
  ],
  "limitations": []
}
```

Nếu allowlist chỉ có `E1`, `E2` và `E3`, `E99` không hợp lệ. Không được tra cứu vector store để xem có tài liệu nào có ID `E99`, cũng không được bỏ `E99` âm thầm rồi hiển thị claim như thể đã xác minh đầy đủ.

Các chiến lược xử lý:

| Chiến lược | Hành vi | Khi phù hợp |
|---|---|---|
| Reject toàn draft | Không hiển thị câu trả lời; đánh dấu validation failure | Hệ thống yêu cầu citation đầy đủ và chính xác |
| Repair có giới hạn | Gọi lại model với allowlist chính xác và yêu cầu sửa ID | Có ngân sách retry và output lỗi có thể sửa |
| Partial result | Chỉ giữ claim đã qua validation, loại claim phụ thuộc ID lỗi | Chỉ khi quan hệ claim-evidence được biểu diễn rõ và policy cho phép |
| Safe fallback | Trả thông báo chưa thể xác minh nguồn hoặc yêu cầu làm rõ | Không thể sửa output hoặc không còn claim đủ căn cứ |

Với chính sách nghiêm ngặt, reject toàn draft là lựa chọn đơn giản và an toàn. Nếu dùng repair, giới hạn số lần, không mở rộng evidence set để làm cho ID lạ trở nên hợp lệ. Nếu repair thất bại, dùng fallback đã định nghĩa.

### 7.1. Không biến citation lỗi thành citation gần đúng

Giả sử model trả `E10` nhưng danh sách có `E1`. Không tự sửa `E10` thành `E1` vì có thể làm thay đổi nguồn mà model định tham chiếu. Hãy báo lỗi schema hoặc yêu cầu model chọn lại từ các ID được phép.

### 7.2. Không cho phép citation từ request khác

Evidence ID cục bộ có thể trùng giữa các request. Vì vậy, validator phải nhận đúng `EvidenceSet` gắn với request đang xử lý. Không dùng một map tĩnh dùng chung cho mọi user hoặc một cache chỉ khóa theo câu hỏi.

Nếu cần lưu câu trả lời, hãy lưu cùng request/turn ID và snapshot evidence mapping hoặc phiên bản evidence registry. Khi hiển thị lại, xác minh người xem hiện tại còn quyền truy cập nguồn. Một citation hợp lệ tại thời điểm tạo không tự động có nghĩa người dùng hiện tại còn quyền mở tài liệu.

## 8. Citation hợp lệ nhưng chưa chắc hỗ trợ claim

Kiểm tra allowlist trả lời câu hỏi “nguồn này có được cung cấp cho model không?”. Nó không trả lời “nguồn này có chứng minh phát biểu không?”.

Ví dụ, `E3` có thể là tài liệu về các bước gửi yêu cầu hoàn tiền. Nếu model gắn `E3` cho claim “thời hạn xử lý là 7 ngày”, ID vẫn tồn tại nhưng nội dung có thể không hỗ trợ con số đó.

Sau existence validation, có thể thêm một lớp kiểm tra support:

1. Kiểm tra rule hoặc từ khóa cho dữ kiện có cấu trúc như số tiền, ngày, phiên bản.
2. So sánh claim với nội dung evidence bằng evaluator chuyên biệt.
3. Yêu cầu reviewer xác nhận với các lĩnh vực có rủi ro cao.
4. Lưu kết quả `SUPPORTED`, `PARTIALLY_SUPPORTED`, `UNSUPPORTED` hoặc `CONTRADICTED`.

Không nên coi điểm similarity retrieval là điểm hỗ trợ claim. Một chunk gần câu hỏi có thể không chứa bằng chứng cho câu trả lời cụ thể.

### 8.1. Tạo kiểm tra support theo claim

Một interface nội bộ có thể biểu diễn:

```java
public interface ClaimEvidenceEvaluator {
    SupportAssessment evaluate(
        String claim,
        List<EvidenceRef> citedEvidence,
        Map<String, String> evidenceTextById
    );
}

public record SupportAssessment(
    SupportStatus status,
    String reason
) {}

public enum SupportStatus {
    SUPPORTED,
    PARTIALLY_SUPPORTED,
    UNSUPPORTED,
    CONTRADICTED
}
```

Đây là contract do ứng dụng định nghĩa. Evaluator cần nhận đúng text của evidence đã được cite, không tra cứu thêm nguồn ngoài allowlist. Nếu evaluator dùng LLM, output của nó cũng cần được kiểm tra và không thay thế policy hoặc review chuyên môn khi cần.

## 9. Bảo mật tenant và quyền truy cập

Evidence allowlist phải được tạo sau khi retrieval đã áp dụng filter quyền. Ví dụ, người dùng tenant A chỉ được truy xuất document thuộc tenant A và nhóm quyền tương ứng. Nếu retrieval filter sai và trả document tenant B, việc đưa document đó vào allowlist sẽ làm citation validator chấp nhận nguồn ngoài quyền.

Do đó, pipeline cần hai kiểm tra khác nhau:

- **Retrieval authorization:** giới hạn kết quả ngay tại vector store hoặc search backend bằng filter do server tạo.
- **Citation authorization:** chỉ đưa nguồn đã xác minh và thực sự gửi cho model vào allowlist; khi trả citation hoặc mở liên kết, kiểm tra quyền hiện tại.

Không dùng citation validator để thay thế retrieval filter. Validator chỉ xác nhận ID thuộc tập evidence của request; nếu tập đó được xây dựng sai, validator không thể tự phát hiện mọi lỗi phân quyền.

Không đưa `tenant_id`, access token hoặc access group nội bộ vào citation hiển thị nếu người dùng không cần biết. Những metadata này có thể được giữ trong `EvidenceRef` để kiểm tra phía server.

## 10. Xử lý chunk và tài liệu có nhiều vị trí

Một tài liệu có thể tạo nhiều chunk. Khi model trích dẫn `E2`, ứng dụng cần xác định `E2` là chunk nào, thuộc tài liệu nào và vị trí ở đâu.

Ví dụ:

| Evidence ID | Document ID | Chunk ID | Location |
|---|---|---|---|
| `E1` | `policy-hr-042` | `policy-hr-042-v7-c018` | Mục 4.2, trang 18 |
| `E2` | `policy-hr-042` | `policy-hr-042-v7-c019` | Mục 4.3, trang 19 |

Nếu hai chunk cùng tài liệu, citation có thể hiển thị cùng một tên tài liệu nhưng location khác nhau. Không gộp chúng thành một citation cấp tài liệu nếu việc đó làm mất vị trí hỗ trợ claim.

Nếu model cần trích dẫn một nhóm chunk, có thể cho phép nhiều evidence ID trong cùng claim. Validator kiểm tra từng ID riêng, deduplicate theo evidence ID và giữ thứ tự theo contract. Không cho model tự tạo khoảng trang như “trang 18–20” nếu những trang đó không có trong evidence set.

## 11. Xử lý streaming và output chưa hoàn tất

Với streaming, model có thể phát ra text từng phần trước khi hoàn tất cấu trúc JSON hoặc danh sách citation. Không nên hiển thị citation như đã xác thực ngay khi nhận được một token hoặc chuỗi `[E1]`.

Một luồng an toàn hơn:

1. Nhận các chunk streaming vào buffer hoặc parser có trạng thái.
2. Không đánh dấu citation hợp lệ trong khi output chưa hoàn tất.
3. Khi nhận finish event, hoàn tất parse structured output.
4. Chạy allowlist validation trên toàn bộ claim và evidence ID.
5. Chạy support check nếu policy yêu cầu.
6. Chỉ sau đó mới phát hành citation đã ánh xạ từ metadata tin cậy.

Nếu sản phẩm cần hiển thị câu trả lời từng phần, có thể stream nội dung nháp nhưng phải phân biệt rõ trạng thái chưa xác thực và không tạo link citation cho đến khi validation hoàn tất. Với những luồng yêu cầu citation bắt buộc, giữ câu trả lời trong trạng thái pending cho đến khi có kết quả cuối.

## 12. Tích hợp với Spring AI

Spring AI cung cấp `ChatClient` để gọi chat model và các cơ chế RAG/advisor để truy xuất tài liệu. Ứng dụng có thể lấy `Document` từ pipeline retrieval rồi tự tạo evidence set trước khi generation. Với `QuestionAnswerAdvisor`, danh sách tài liệu truy xuất có thể được lấy qua key `QuestionAnswerAdvisor.RETRIEVED_DOCUMENTS` trong advisor context hoặc metadata response theo API phiên bản tương ứng.

Điểm quan trọng là phải xác định chính xác những document nào đã được đưa vào prompt cuối cùng. Nếu advisor tự ghép toàn bộ document, có thể tạo allowlist từ danh sách đó. Nếu context assembler còn lọc, cắt hoặc biến đổi các chunk, hãy tạo evidence ID sau bước đó và bảo đảm prompt dùng cùng danh sách.

Ví dụ điều phối thủ công:

```java
List<Document> retrieved = vectorStore.similaritySearch(searchRequest);

List<Document> authorized = accessPolicy.filterAllowed(
    authenticatedPrincipal,
    retrieved
);

List<Document> selectedForContext = contextAssembler.selectWithinBudget(
    question,
    authorized
);

EvidenceSet evidenceSet = evidenceFactory.createEvidenceSet(
    selectedForContext,
    sourceRegistry
);

AnswerDraft draft = answerGenerator.generate(
    question,
    evidenceSet.modelView()
);

ValidatedAnswer answer = citationValidator.validateCitations(
    draft,
    evidenceSet
);
```

`accessPolicy`, `contextAssembler`, `evidenceFactory`, `answerGenerator` và `citationValidator` là thành phần của ứng dụng. Ví dụ làm rõ thứ tự xử lý; không phải một API duy nhất có sẵn trong Spring AI. Trong triển khai dùng advisor, cần bảo đảm cùng một evidence set được dùng để dựng prompt và validate output.

## 13. Kiểm thử citation validator

Citation validation là một ranh giới dữ liệu quan trọng, nên cần test độc lập.

### 13.1. Các trường hợp unit test

| Trường hợp | Đầu vào | Kết quả mong đợi |
|---|---|---|
| ID hợp lệ | Claim tham chiếu `E1`, allowlist có `E1` | Chấp nhận và ánh xạ metadata |
| ID không tồn tại | Claim tham chiếu `E99` | Từ chối draft hoặc claim theo policy |
| ID gần giống | `e1`, `E1-extra`, `E 1` | Không tự chuẩn hóa; từ chối nếu không khớp |
| Citation trùng | `E1`, `E1` | Deduplicate theo contract |
| Claim không có nguồn | Danh sách ID rỗng | Từ chối claim thực tế khi citation bắt buộc |
| Evidence ID null | Phần tử null | Từ chối output không hợp lệ |
| Document thiếu metadata | ID tồn tại nhưng không có document/version/location bắt buộc | Không tạo citation hiển thị thiếu căn cứ |
| Request khác | `E1` của request B dùng trong request A | Từ chối nếu không thuộc allowlist A |
| URL tự sinh | Model trả URL không có trong registry | Bỏ qua/từ chối trường model; chỉ dùng URI server resolve |
| Nguồn ngoài tenant | Document bị đưa vào allowlist sai scope | Integration test phải phát hiện ở retrieval authorization |

### 13.2. Unit test ví dụ

```java
@Test
void rejectsEvidenceIdOutsideRequestAllowlist() {
    EvidenceSet evidenceSet = evidenceSetWith("E1", "E2");

    AnswerDraft draft = new AnswerDraft(
        "SUPPORTED",
        List.of(new ClaimDraft(
            "Thời hạn xử lý là 7 ngày.",
            List.of("E1", "E99")
        )),
        List.of()
    );

    assertThatThrownBy(() -> validator.validateCitations(
        draft,
        evidenceSet
    ))
        .isInstanceOf(InvalidAnswerException.class)
        .hasMessageContaining("E99");
}
```

`evidenceSetWith(...)` là fixture helper tạo evidence map cho test. Bổ sung test cho ID hợp lệ, citation trùng, claim rỗng, status `INSUFFICIENT` và metadata thiếu. Đảm bảo validator không gọi vector store hoặc source registry để tìm cách hợp thức hóa ID lạ.

### 13.3. Integration test theo request và tenant

Tạo hai request với evidence set riêng:

```text
Request A: E1 -> policy tenant A
Request B: E1 -> policy tenant B
```

Kiểm tra:

- Request A không thể dùng citation map của request B.
- Nếu model trả `E1`, request A chỉ ánh xạ đến policy tenant A.
- Citation URL được resolve từ registry và được kiểm tra quyền hiện tại.
- Chunk bị loại khỏi context không còn trong allowlist.
- Chunk ngoài quyền không bao giờ được đưa vào context hoặc allowlist.

## 14. Quan sát và xử lý lỗi citation

Một trace citation nên ghi nhận các số liệu sau:

| Trường | Ý nghĩa |
|---|---|
| `request_id` | Liên kết một lần hỏi đáp |
| `evidence_count` | Số evidence item thực sự gửi model |
| `citation_count` | Số citation model trả về |
| `valid_citation_count` | Số ID thuộc allowlist |
| `unknown_citation_count` | Số ID không tồn tại trong allowlist |
| `duplicate_citation_count` | Số ID bị lặp |
| `missing_claim_citation_count` | Số claim không có nguồn khi bắt buộc |
| `citation_support_status` | Kết quả đánh giá claim-evidence nếu có |
| `citation_validation_latency_ms` | Thời gian validate |

Không ghi toàn bộ text tài liệu hoặc URI nhạy cảm vào log mặc định. Có thể ghi evidence ID, chunk ID đã kiểm soát, hash, trạng thái và mã lỗi. Nếu cần snapshot để điều tra, dùng kho lưu trữ có quyền truy cập và thời hạn lưu phù hợp.

Các lỗi cần phân loại:

- **Unknown evidence ID:** model bịa ID, prompt không đồng bộ với allowlist hoặc parser làm sai output.
- **Missing evidence ID:** model không gắn nguồn cho claim hoặc structured output không đầy đủ.
- **Source metadata invalid:** evidence có ID nhưng thiếu document/version/location hoặc registry không xác minh được.
- **Authorization failure:** nguồn không thuộc phạm vi người dùng.
- **Support failure:** ID hợp lệ nhưng nội dung không hỗ trợ claim.
- **Stale citation:** nguồn tồn tại trong snapshot nhưng không còn hiệu lực hoặc quyền đã thay đổi khi người dùng mở link.

Không gộp tất cả vào một lỗi “citation invalid”. Phân loại rõ giúp xác định lỗi nằm ở prompt/model, context assembly, metadata ingestion, retrieval policy hay quyền mở nguồn.

## 15. Các lỗi thường gặp và cách khắc phục

| Biểu hiện | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Model trả ID không có trong evidence set | Model tự tạo citation hoặc prompt thiếu danh sách ID | Dùng allowlist theo request và reject ID lạ |
| Citation trỏ đến tài liệu có trong index nhưng không có trong prompt | Validator kiểm tra toàn kho thay vì tập context cuối | Tạo allowlist sau context assembly |
| Citation đúng ID nhưng sai trang | Model tự tạo location hoặc ánh xạ từ metadata không đáng tin | Chỉ resolve location từ EvidenceRef/registry |
| Citation hợp lệ nhưng không hỗ trợ claim | Chỉ kiểm tra tồn tại | Thêm claim-evidence support evaluation |
| Citation của request khác được chấp nhận | Dùng map/cache toàn cục hoặc khóa cache thiếu request scope | Gắn EvidenceSet với request/turn ID |
| Nguồn ngoài tenant xuất hiện | Retrieval filter sai trước khi tạo allowlist | Kiểm tra quyền ở backend và metadata document |
| Citation biến mất khi streaming | Validate trước khi output hoàn tất | Parse và validate ở finish event |
| Nhiều chunk cùng tài liệu bị gộp sai | Chỉ dùng document ID | Duy trì chunk ID và location riêng |
| URL nguồn không hợp lệ | Dùng URL model trả về | Resolve URI ở server từ source registry |
| Output bị từ chối quá nhiều | Schema/policy quá chặt hoặc model hay sai format | Cải thiện prompt, structured output và retry có giới hạn |

## 16. Quy trình triển khai đề xuất

Khi xây dựng citation validation cho SPRING_AI_RAG, thực hiện theo thứ tự:

1. Truy xuất tài liệu và áp dụng filter quyền ở backend.
2. Kiểm tra tenant, phiên bản, relevance và metadata nguồn.
3. Chọn các chunk thực sự được đưa vào context; loại các đoạn bị cắt hoặc bỏ.
4. Cấp evidence ID riêng theo request cho từng chunk được gửi model.
5. Tạo allowlist bất biến ánh xạ evidence ID sang document/chunk metadata đã xác minh.
6. Serialize evidence ID cùng nội dung vào prompt và yêu cầu citation theo từng claim.
7. Parse structured output và kiểm tra schema.
8. Đối chiếu từng evidence ID theo phép tra cứu chính xác trong allowlist.
9. Từ chối hoặc xử lý có giới hạn nếu ID không tồn tại; không tra cứu toàn kho để hợp thức hóa.
10. Ánh xạ citation sang title, location, version và URI từ metadata tin cậy.
11. Kiểm tra claim-evidence support riêng nếu yêu cầu chất lượng cần mức xác minh sâu hơn.
12. Kiểm tra quyền hiện tại trước khi hiển thị hoặc mở nguồn; ghi trace tối thiểu.

Evidence set phải gắn với đúng request và đúng phiên bản context. Nếu retry generation với một tập tài liệu khác, phải tạo evidence set mới và dùng allowlist mới. Không tái sử dụng citation mapping cũ sau khi retrieval hoặc context assembly thay đổi.

## 17. Bài tập thực hành

Giả sử một request RAG gửi cho model ba evidence item:

| Evidence ID | Document ID | Chunk ID | Nội dung |
|---|---|---|---|
| `E1` | `refund-policy-007` | `refund-policy-007-c031` | Thời hạn xử lý 7 ngày làm việc |
| `E2` | `refund-policy-007` | `refund-policy-007-c032` | Thời hạn tính từ khi nhận đủ hồ sơ |
| `E3` | `refund-guide-002` | `refund-guide-002-c006` | Cách gửi yêu cầu hoàn tiền |

Model trả về ba claim:

1. “Thời hạn xử lý là 7 ngày làm việc.” — `E1`
2. “Thời hạn được tính từ khi nhận đủ hồ sơ.” — `E2`
3. “Người dùng có thể nhận tiền trong 3 ngày.” — `E99`

Hãy thực hiện:

1. Tạo `EvidenceSet` ánh xạ `E1`, `E2`, `E3` đến metadata nguồn.
2. Viết validator kiểm tra ID tồn tại chính xác theo request.
3. Xác định claim nào có citation tồn tại và claim nào phải bị từ chối.
4. Giải thích vì sao `E99` không được tra cứu trong toàn vector store để chấp nhận.
5. Bổ sung kiểm tra claim thứ nhất có thực sự được E1 hỗ trợ và claim thứ hai có được E2 hỗ trợ.
6. Tạo một request khác cũng có `E1`, chứng minh map của request thứ nhất không thể dùng thay.
7. Thử xóa E2 khỏi context sau khi cấp ID; cập nhật prompt và allowlist đồng bộ.
8. Kiểm tra URI được lấy từ source registry thay vì model output.
9. Viết test với citation null, trùng, sai chữ hoa/thường và sai định dạng.
10. Đo tỷ lệ citation hợp lệ, citation support và unknown evidence ID trên bộ test.

Bài tập đạt yêu cầu khi chỉ ID thuộc đúng evidence set của request được ánh xạ thành citation; ID không hợp lệ không xuất hiện trong response; metadata nguồn được resolve từ dữ liệu tin cậy; và việc tồn tại của citation được đánh giá riêng với khả năng hỗ trợ claim.

## Kết luận

Ứng dụng RAG phải kiểm tra citation theo tập bằng chứng thực sự được gửi cho model trong request hiện tại. Hãy tạo evidence ID do server cấp sau context assembly, giữ một allowlist bất biến ánh xạ ID sang document, chunk, phiên bản và vị trí nguồn, rồi xác thực từng ID trong output bằng phép tra cứu chính xác. Không chấp nhận nguồn chỉ vì nó tồn tại trong vector store, không dùng metadata hoặc URL do model tự tạo và không tái sử dụng mapping giữa các request. Sau bước existence validation, hãy đánh giá riêng việc evidence có hỗ trợ claim hay không. Cách tách hai mức kiểm tra này giúp citation trong SPRING_AI_RAG có thể truy vết, đúng phạm vi và đáng tin cậy hơn.

## Tài liệu tham khảo

- [Spring AI Reference: Retrieval Augmented Generation](https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html)
- [Spring AI Reference: ChatClient API](https://docs.spring.io/spring-ai/reference/api/chatclient.html)
- [Spring AI API: Document](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/document/Document.html)
