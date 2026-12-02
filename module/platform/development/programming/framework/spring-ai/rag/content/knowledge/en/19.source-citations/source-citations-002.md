# Thiết kế mã trích dẫn ổn định trong từng phản hồi

Trong ứng dụng Spring AI RAG, một câu trả lời có thể dựa trên nhiều `Document` được truy xuất. Người đọc cần biết mỗi kết luận đến từ tài liệu nào, phiên bản nào và vị trí nào trong nguồn. Nếu để mô hình tự đặt tên tài liệu hoặc tự tạo URL, citation có thể không tồn tại, trỏ nhầm phiên bản hoặc dẫn đến nguồn mà người dùng không được phép xem.

Một thiết kế đáng tin cậy tạo mã trích dẫn ở phía ứng dụng từ metadata của các tài liệu thực sự được chọn làm context. Mã này được đưa vào prompt để mô hình tham chiếu, sau đó được kiểm tra và ánh xạ lại ở máy chủ trước khi trả phản hồi. Cần phân biệt định danh nguồn ổn định với nhãn ngắn như `[S1]`: định danh nguồn gắn với tài liệu và phiên bản, còn nhãn `[S1]` thường chỉ ổn định trong phạm vi một phản hồi.

## 1. Citation cần giải quyết vấn đề gì?

Một câu trả lời RAG có thể đúng về nội dung nhưng vẫn khó kiểm chứng nếu không cho biết bằng chứng nằm ở đâu. Citation giúp người dùng kiểm tra tài liệu gốc, xác nhận phiên bản và hiểu giới hạn của kết luận.

Một citation hữu ích cần đáp ứng các điều kiện:

- Trỏ đến một nguồn thực sự được truy xuất và sử dụng trong context.
- Xác định đúng phiên bản tài liệu đã cung cấp bằng chứng.
- Có vị trí đủ cụ thể như section, trang, dòng hoặc đoạn.
- Không bị đổi đích khi tài liệu nguồn được cập nhật.
- Có thể được xác minh và phân quyền ở phía máy chủ.
- Có thể tái hiện ánh xạ citation của một phản hồi sau khi request kết thúc, nếu sản phẩm cần lưu lịch sử.

Ví dụ, câu “Readiness probe phải thành công trước khi ứng dụng nhận traffic” nên dẫn đến tài liệu triển khai, phiên bản `v4`, mục `Readiness checks`. Một đường dẫn chỉ mở trang tài liệu mới nhất có thể dẫn người đọc đến nội dung khác với nội dung mô hình đã dùng. Vì vậy, citation cần gắn với phiên bản cụ thể.

## 2. Phân biệt source identity và citation label

Không nên dùng một ID duy nhất cho cả danh tính nguồn lâu dài và nhãn hiển thị trong câu trả lời.

| Khái niệm | Phạm vi ổn định | Ví dụ | Mục đích |
|---|---|---|---|
| `source_id` | Tài liệu logic trong hệ thống nguồn | `deployment-guide` | Nhận diện tài liệu qua các lần nạp |
| `source_version` | Một phiên bản nội dung bất biến | `v4` hoặc revision ID | Xác định nội dung đã được dùng |
| `evidence_location` | Vị trí trong phiên bản nguồn | `readiness-checks`, trang 12 | Cho biết bằng chứng nằm ở đâu |
| `source_key` | Khóa nội bộ từ tenant + source + version | Tuple định danh hoặc hash | Khử trùng lặp và tra cứu ổn định |
| `citation_id` | Nhãn ngắn trong một phản hồi | `S1`, `S2` | Giúp mô hình và người đọc tham chiếu nguồn |
| `response_id` | Một lần tạo câu trả lời | `resp-...` | Lưu ánh xạ citation của phản hồi |

`source_key` có thể được tính từ bộ ba `tenant_id`, `source_id` và `source_version`. Khi một tài liệu có nhiều chunk, các chunk cùng tài liệu và cùng phiên bản dùng chung một `source_key`. Nếu hai tenant có tài liệu trùng `source_id`, chúng vẫn phải có khóa khác nhau.

`citation_id` thường được cấp theo thứ tự context cuối cùng, ví dụ `[S1]`, `[S2]`. Nếu cùng một tài liệu được dùng ở nhiều đoạn trong cùng phản hồi, registry phải trả về cùng một nhãn. Nhãn này không nhất thiết giống ở phản hồi tiếp theo vì tập nguồn hoặc thứ tự retrieval có thể thay đổi. Nếu cần ID ổn định xuyên nhiều phản hồi, dùng `source_key` hoặc mã nguồn công khai được quản lý riêng, không dựa vào số thứ tự `[S1]`.

## 3. Chọn mức hạt của citation

Trước khi cấp ID, cần quyết định một citation đại diện cho tài liệu, phiên bản tài liệu hay một đoạn bằng chứng cụ thể.

| Mức hạt | Khóa nhận diện | Khi phù hợp | Hạn chế |
|---|---|---|---|
| Tài liệu logic | `source_id` | Nguồn không có version hoặc chỉ cần mở trang tổng quan | Không cho biết nội dung nào đã được dùng |
| Tài liệu + phiên bản | `source_id + source_version` | Tài liệu có lịch sử cập nhật và cần tái hiện câu trả lời | Người đọc có thể phải tự tìm section |
| Phiên bản + vị trí | `source_id + source_version + location` | Cần dẫn đến trang, section, dòng hoặc đoạn cụ thể | Một phản hồi có thể có nhiều citation cho cùng tài liệu |

Với RAG kỹ thuật, thường nên cấp một nhãn cho mỗi tài liệu và phiên bản, rồi đính kèm một hoặc nhiều vị trí bằng chứng. Cách này tránh tạo nhiều nhãn chỉ vì retriever trả về nhiều chunk liền kề của cùng tài liệu. Nếu sản phẩm cần dẫn chính xác từng đoạn, có thể dùng mức hạt phiên bản + vị trí.

Không dùng `chunk_id` ngẫu nhiên làm citation hiển thị. Chunk là đơn vị lưu trữ và truy xuất; ranh giới chunk có thể thay đổi khi đổi parser hoặc chiến lược chia đoạn. Citation nên trỏ về nguồn logic và vị trí có ý nghĩa với người đọc.

## 4. Metadata cần có từ bước ingestion

Citation chỉ chính xác khi metadata nguồn được giữ xuyên suốt ingestion, indexing, retrieval và context building. Một `Document` có thể mang các trường:

| Metadata | Ví dụ | Dùng để |
|---|---|---|
| `tenant_id` | `tenant-a` | Phân biệt phạm vi sở hữu |
| `source_id` | `deployment-guide` | Định danh tài liệu logic |
| `source_version` | `v4` | Gắn citation với phiên bản đã truy xuất |
| `source_title` | `Deployment Guide` | Tên hiển thị cho người đọc |
| `source_uri` | URI nội bộ của tài liệu | Máy chủ tạo liên kết khi người dùng được phép mở |
| `section_id` | `readiness-checks` | Vị trí section ổn định |
| `page_number` | `12` | Vị trí trong PDF hoặc tài liệu phân trang |
| `start_line`, `end_line` | `80`, `96` | Khoảng dòng trong tài liệu dạng text/code |
| `chunk_id` | `chunk-018` | Truy nguyên đơn vị retrieval |
| `published_at`, `status` | Thời điểm phát hành, `published` | Xác định trạng thái tài liệu |

Không phải nguồn nào cũng có số trang hoặc số dòng. Chỉ lưu vị trí mà parser có thể xác định. Nếu thiếu `source_id` hoặc `source_version` trong một hệ thống yêu cầu citation theo phiên bản, tài liệu đó chưa đủ provenance để trở thành bằng chứng có thể trích dẫn.

Ví dụ tạo `Document` với metadata:

```java
Document chunk = new Document(
    "chunk-018",
    "Readiness probe phải thành công trước khi ứng dụng nhận traffic.",
    Map.of(
        "tenant_id", "tenant-a",
        "source_id", "deployment-guide",
        "source_version", "v4",
        "source_title", "Deployment Guide",
        "source_uri", "kb://runbooks/deployment-guide",
        "section_id", "readiness-checks",
        "page_number", 12,
        "chunk_id", "chunk-018"
    )
);
```

Ví dụ giả định mọi giá trị trong `Map.of` đều không null. Nếu metadata có thể thiếu, hãy tạo map có điều kiện và kiểm tra trường bắt buộc trước khi đưa tài liệu vào context. Không tự suy ra version từ thời gian sửa file hoặc tự tạo page number để làm citation có vẻ đầy đủ.

## 5. Xây dựng registry citation theo từng phản hồi

Registry là bảng ánh xạ giữa `citation_id` và danh tính nguồn đã được xác minh. Nó được tạo sau khi retrieval, filter quyền, reranking, deduplication và chọn context hoàn tất. Tại thời điểm này, danh sách tài liệu đã sẵn sàng để đưa vào prompt.

Một registry có thể lưu:

```java
record SourceIdentity(
    String tenantId,
    String sourceId,
    String sourceVersion
) {}

record EvidenceLocation(
    String sectionId,
    Integer pageNumber,
    Integer startLine,
    Integer endLine
) {}

record CitationEntry(
    String citationId,
    String sourceId,
    String sourceVersion,
    String title,
    List<EvidenceLocation> locations
) {}
```

`SourceIdentity` là khóa nội bộ để gom các chunk cùng một tài liệu và phiên bản. `CitationEntry` là dữ liệu hiển thị có thể trả cho client sau khi đã kiểm tra quyền; URI nội bộ và thông tin tenant không nhất thiết phải xuất hiện trong payload công khai.

Ví dụ skeleton registry dùng `LinkedHashMap` để giữ thứ tự cấp nhãn:

```java
public final class CitationRegistry {

    private final Map<SourceIdentity, MutableCitation> entries =
        new LinkedHashMap<>();

    public String register(Document document) {
        Map<String, Object> metadata = document.getMetadata();

        String tenantId = required(metadata, "tenant_id");
        String sourceId = required(metadata, "source_id");
        String version = required(metadata, "source_version");
        SourceIdentity identity = new SourceIdentity(
            tenantId, sourceId, version
        );

        MutableCitation entry = entries.computeIfAbsent(
            identity,
            key -> new MutableCitation("S" + (entries.size() + 1), metadata)
        );

        entry.addLocation(locationFrom(metadata));
        return entry.citationId();
    }

    public List<CitationEntry> snapshot() {
        return entries.values().stream()
            .map(MutableCitation::toImmutableEntry)
            .toList();
    }

    private static String required(
            Map<String, Object> metadata,
            String key) {
        Object value = metadata.get(key);
        if (value == null || value.toString().isBlank()) {
            throw new IllegalArgumentException(
                "Missing citation metadata: " + key
            );
        }
        return value.toString();
    }

    // MutableCitation và locationFrom(...) là logic ứng dụng.
}
```

Đây là skeleton minh họa; `MutableCitation` cần giữ nhãn, title và một tập `EvidenceLocation` không trùng lặp. `locationFrom` chỉ tạo vị trí từ metadata thực có. Khi một tài liệu có nhiều chunk, `register` trả lại cùng `citation_id` và bổ sung location mới vào entry hiện tại.

Trước khi gọi `register`, danh sách tài liệu nên có thứ tự xác định. Có thể dùng thứ hạng cuối của retrieval, sau đó tie-break bằng `source_id`, `source_version` và `chunk_id`. Nếu thứ tự đầu vào không ổn định, cùng một câu hỏi có thể đổi `[S1]` và `[S2]` giữa hai lần chạy dù nguồn không đổi.

## 6. Cấp nhãn sau khi context đã được chốt

Không cấp citation ID ngay khi một nguồn trả candidate đầu tiên. Sau retrieval, hệ thống có thể loại tài liệu sai quyền, bỏ chunk trùng, rerank hoặc cắt context theo ngân sách token. Nếu đã cấp nhãn trước các bước này, registry có thể chứa nguồn không thực sự được gửi cho mô hình hoặc thứ tự nhãn có thể thay đổi.

Thứ tự đề xuất:

1. Truy xuất ứng viên từ các nguồn.
2. Áp dụng filter tenant, ACL, trạng thái và phiên bản.
3. Hợp nhất, khử trùng lặp và rerank.
4. Chọn các tài liệu thực sự nằm trong context cuối cùng.
5. Sắp xếp ổn định theo thứ hạng và tie-break đã định nghĩa.
6. Tạo registry và cấp `S1`, `S2`, ...
7. Đóng băng registry cho request hiện tại rồi mới render context.

Nếu sau đó context bị thay đổi, cần xây lại registry và render prompt mới trước khi gọi model. Không tái sử dụng nhãn đã cấp cho một tập nguồn khác.

## 7. Đưa citation marker vào context cho mô hình

Sau khi registry được tạo, formatter thêm nhãn vào mỗi đoạn tài liệu. Các chunk cùng nguồn và version phải dùng chung nhãn.

Ví dụ context:

```text
[Nguồn S1]
Tiêu đề: Deployment Guide
Phiên bản: v4
Vị trí: Readiness checks, trang 12
Nội dung:
Readiness probe phải thành công trước khi ứng dụng nhận traffic.

[Nguồn S2]
Tiêu đề: Platform Operations Policy
Phiên bản: 2026-04
Vị trí: Release approval
Nội dung:
Thay đổi cấu hình production phải được người phụ trách phê duyệt.
```

Trong prompt, yêu cầu mô hình đặt marker ngay sau khẳng định được hỗ trợ:

```text
Hãy trả lời dựa trên tài liệu trong context.

- Đặt mã nguồn như [S1] ngay sau câu hoặc ý được nguồn hỗ trợ.
- Chỉ sử dụng mã xuất hiện trong context.
- Không tự tạo mã, tên tài liệu, phiên bản hoặc URL.
- Nếu không có nguồn hỗ trợ một khẳng định, không gắn citation cho khẳng định đó.
- Nếu các nguồn mâu thuẫn, dẫn các nguồn liên quan và mô tả khác biệt.
- Nếu context không đủ bằng chứng, hãy nói rõ chưa đủ thông tin.
```

Marker là ký hiệu tham chiếu trong prompt, không phải quyền truy cập. Mô hình chỉ nhìn thấy nhãn và phần nội dung đã được chọn; máy chủ giữ registry thật để xác minh và tạo link.

## 8. Gắn nhãn vào Document bằng formatter

Trong Spring AI, có thể dùng `documentFormatter` của `ContextualQueryAugmenter` hoặc một context builder riêng để render nhãn nguồn. Formatter cần nhận registry đã tạo cho đúng request.

Ví dụ hàm định dạng ở mức ứng dụng:

```java
String formatDocument(
        Document document,
        CitationRegistry registry) {

    String citationId = registry.register(document);
    Map<String, Object> metadata = document.getMetadata();

    String title = Objects.toString(
        metadata.get("source_title"), "Tài liệu không có tiêu đề"
    );
    String version = Objects.toString(
        metadata.get("source_version"), "unknown"
    );
    String section = Objects.toString(
        metadata.get("section_id"), ""
    );

    return """
        [Nguồn %s]
        Tiêu đề: %s
        Phiên bản: %s
        Vị trí: %s
        Nội dung:
        %s
        """.formatted(
            citationId,
            title,
            version,
            section,
            document.getText()
        );
}
```

Khi dùng `ContextualQueryAugmenter.documentFormatter`, có thể tạo formatter theo request để nó dùng registry tương ứng. Không đặt registry trong singleton mutable dùng chung cho nhiều request; nếu làm vậy, hai người dùng đồng thời có thể ghi đè nhãn hoặc trộn nguồn của nhau. Hãy dùng object theo request, truyền tường minh qua pipeline hoặc lưu trong context có vòng đời được kiểm soát.

Ví dụ nối hàm định dạng với danh sách `Document`:

```java
Function<List<Document>, String> documentFormatter = documents ->
    documents.stream()
        .map(document -> formatDocument(document, registry))
        .collect(Collectors.joining("\n\n"));
```

`registry` trong ví dụ là instance riêng của request hiện tại. Khi tích hợp với advisor được cấu hình lâu dài, hãy dùng một context builder/augmenter có thể nhận registry theo request hoặc một bước orchestration riêng; không capture một registry mutable dùng chung trong bean singleton.

Nếu dùng `QuestionAnswerAdvisor`, template và formatter của advisor đó có hợp đồng riêng. Dù dùng advisor nào, nguyên tắc vẫn là marker được tạo từ `Document` thật và registry phải tồn tại ở phía máy chủ cho đến khi kiểm tra câu trả lời xong.

## 9. Xác thực citation sau khi mô hình trả lời

Không tin mọi marker mà mô hình sinh ra. Mô hình có thể tạo `[S9]` dù context chỉ có `[S1]` và `[S2]`, lặp nhãn hoặc gắn nhãn đúng cú pháp vào một khẳng định không được nguồn hỗ trợ.

Một bước kiểm tra cơ bản:

1. Trích xuất các marker theo cú pháp đã định nghĩa.
2. So sánh từng marker với tập ID trong registry của chính response.
3. Từ chối, loại bỏ hoặc đánh dấu marker không tồn tại.
4. Xác nhận citation còn trỏ đến source version và location đã được ghi nhận.
5. Kiểm tra người dùng vẫn có quyền xem nguồn tại thời điểm mở citation.
6. Tạo response payload từ registry phía máy chủ, không dùng title hoặc URL do mô hình viết.

Ví dụ validator đơn giản:

```java
record CitationValidation(
    Set<String> validIds,
    Set<String> unknownIds
) {}

CitationValidation validateMarkers(
        String answer,
        Set<String> registryIds) {

    Set<String> found = extractCitationMarkers(answer);
    Set<String> valid = new LinkedHashSet<>(found);
    valid.retainAll(registryIds);

    Set<String> unknown = new LinkedHashSet<>(found);
    unknown.removeAll(registryIds);

    return new CitationValidation(valid, unknown);
}
```

`extractCitationMarkers` cần được viết theo định dạng đầu ra đã chọn và tránh nhầm marker trong code block hoặc nội dung trích dẫn nguyên văn. Validator này chỉ xác nhận marker có tồn tại trong registry; nó chưa chứng minh nguồn thực sự hỗ trợ khẳng định đi kèm.

Nếu phát hiện marker lạ, có thể chạy một bước sửa citation có giới hạn, yêu cầu mô hình chỉ dùng ID hợp lệ, hoặc trả câu trả lời ở trạng thái cần kiểm tra. Không tự thay `[S9]` bằng `[S1]` theo suy đoán vì có thể gắn sai bằng chứng.

## 10. Kiểm tra claim có được nguồn hỗ trợ hay không

Citation hợp lệ về mặt định danh chưa chắc đúng về mặt nội dung. Ví dụ, `[S1]` tồn tại nhưng chỉ nói về readiness probe, trong khi câu được dẫn lại nói về timeout của embedding. Đây là citation có ID hợp lệ nhưng bằng chứng không hỗ trợ claim.

Nên phân biệt ba mức kiểm tra:

| Mức | Câu hỏi kiểm tra | Cách thực hiện |
|---|---|---|
| Marker validity | ID có tồn tại trong registry không? | Đối chiếu tập ID |
| Source validity | Nguồn, version và location có tồn tại và người dùng được phép xem không? | Tra registry và kiểm tra ACL |
| Claim support | Nội dung nguồn có hỗ trợ khẳng định được dẫn không? | Đối chiếu evidence span, evaluator hoặc người đánh giá |

Với claim quan trọng, có thể yêu cầu model trả cấu trúc gồm từng claim và danh sách citation ID, sau đó kiểm tra các ID và đối chiếu claim với đoạn bằng chứng. Nếu dùng structured output, schema chỉ giúp định dạng; ứng dụng vẫn phải kiểm tra mọi ID và nội dung. Một mô hình chấm điểm tự động có thể hỗ trợ sàng lọc, nhưng không nên là căn cứ duy nhất cho quyết định rủi ro cao.

Một response envelope ở phía ứng dụng có thể là:

```java
record AnswerResponse(
    String responseId,
    String answer,
    List<CitationEntry> citations,
    String citationValidationStatus
) {}
```

`citations` được tạo từ registry đã xác minh, không phải danh sách nguồn mô hình tự viết. `citationValidationStatus` có thể phân biệt `VALIDATED`, `PARTIAL` hoặc `REVIEW_REQUIRED` tùy chính sách sản phẩm.

## 11. Tạo liên kết citation an toàn

Không dùng URL do mô hình sinh. Khi client yêu cầu mở `[S1]`, máy chủ tra ánh xạ của `response_id` và `citation_id`, sau đó kiểm tra quyền của người dùng hiện tại rồi mới tạo URL hoặc trả nội dung nguồn.

Một endpoint có thể có dạng:

```text
GET /responses/{responseId}/citations/{citationId}
```

Máy chủ thực hiện các bước:

1. Xác minh response thuộc đúng tenant và người dùng được phép truy cập.
2. Tìm citation trong registry đã lưu cho response đó.
3. Kiểm tra source version và vị trí đã ghi nhận.
4. Kiểm tra ACL hiện tại, trạng thái thu hồi và chính sách lưu trữ.
5. Tạo liên kết nội bộ hoặc mở đúng phiên bản nguồn.

Không trả thẳng `source_uri` nội bộ nếu nó tiết lộ bucket, đường dẫn mạng riêng hoặc token truy cập. Có thể dùng route trung gian để kiểm tra quyền và tạo URL có thời hạn. Citation ID không phải secret, bearer token hoặc capability; biết `[S1]` không đồng nghĩa có quyền mở nguồn.

Nếu tài liệu đã bị thu hồi, hệ thống có thể hiển thị “Nguồn không còn khả dụng” hoặc thông báo theo chính sách. Không âm thầm chuyển citation sang phiên bản mới nhất vì nội dung mới có thể khác bằng chứng đã dùng khi sinh câu trả lời.

## 12. Duy trì ánh xạ qua nhiều lượt hội thoại

Nhãn `[S1]` chỉ có ý nghĩa trong một phản hồi. Ở lượt tiếp theo, `[S1]` có thể chỉ một nguồn khác. Vì vậy, client không nên lưu riêng chuỗi `[S1]` rồi dùng nó để mở tài liệu ở một response khác.

Nếu cần citation tồn tại sau khi request kết thúc, lưu một snapshot ánh xạ:

| Trường lưu | Mục đích |
|---|---|
| `response_id` | Xác định phản hồi chứa citation |
| `citation_id` | Nhãn như `S1` trong phản hồi đó |
| `tenant_id` | Phạm vi sở hữu và kiểm tra quyền |
| `source_id` | Tài liệu logic |
| `source_version` | Phiên bản đã được dùng |
| `locations` | Section, trang hoặc khoảng dòng |
| `created_at` | Thời điểm tạo ánh xạ |
| `registry_version` | Phiên bản schema/logic citation nếu cần migration |

Không nhất thiết lưu toàn bộ nội dung chunk trong registry. Có thể lưu định danh và vị trí, sau đó lấy lại phiên bản bất biến khi người dùng mở citation. Nếu nguồn không còn lưu phiên bản cũ, hãy lưu snapshot evidence theo chính sách retention hoặc thông báo rõ giới hạn tái hiện.

Khi người dùng hỏi tiếp “nguồn S1 nói gì?”, ứng dụng phải tra registry của response trước đó trong cùng conversation, xác minh quyền rồi mới giải quyết tham chiếu. Không lấy `S1` làm source ID toàn cục.

## 13. Xử lý nhiều chunk, nhiều vị trí và tài liệu trùng

Retriever có thể trả nhiều chunk từ cùng một tài liệu. Nếu mỗi chunk nhận một citation riêng, câu trả lời sẽ có quá nhiều nhãn và người đọc khó nhận ra chúng thuộc cùng nguồn.

Một số quy tắc hữu ích:

- Gộp chunk cùng `tenant_id + source_id + source_version` thành một citation ở mức tài liệu.
- Lưu nhiều `EvidenceLocation` trong cùng entry.
- Hợp nhất các khoảng dòng hoặc trang liền kề khi điều đó không làm mất độ chính xác.
- Nếu cùng nội dung xuất hiện ở hai phiên bản, giữ hai citation khác nhau.
- Nếu cùng source ID xuất hiện ở hai tenant, không gộp chúng.
- Nếu hai nguồn độc lập có nội dung giống nhau, giữ provenance riêng trừ khi hệ thống có quy tắc canonicalization đã được xác minh.

Ví dụ, ba chunk từ `deployment-guide@v4` ở các mục `readiness`, `rollback` và `health-check` có thể cùng được tham chiếu bằng `[S1]`; registry lưu cả ba location. Một chunk từ `deployment-guide@v5` phải có nhãn khác vì nội dung nguồn đã đổi.

## 14. Đánh giá chất lượng citation

Đừng chỉ đếm số marker trong câu trả lời. Cần đo tính hợp lệ, độ bao phủ và mức độ hỗ trợ của nguồn.

| Chỉ số | Cách hiểu |
|---|---|
| Citation validity rate | Tỷ lệ marker trỏ đến ID có trong registry |
| Source resolution rate | Tỷ lệ citation mở được đúng source version và location |
| Citation coverage | Tỷ lệ claim cần dẫn nguồn có ít nhất một citation hợp lệ |
| Citation precision | Tỷ lệ cặp claim-citation mà nguồn thực sự hỗ trợ claim |
| Evidence completeness | Tỷ lệ các ý bắt buộc có bằng chứng được truy xuất và dẫn nguồn |
| Unsupported claim rate | Tỷ lệ claim quan trọng không có bằng chứng hỗ trợ |
| Version correctness | Tỷ lệ citation trỏ đúng phiên bản đã được dùng |

Tập đánh giá nên có câu hỏi một nguồn, nhiều nguồn, nhiều phiên bản, câu hỏi không có đáp án, nguồn mâu thuẫn và tài liệu có nhiều chunk. Với mỗi câu hỏi, lưu expected facts và evidence spans. Đánh giá cả câu trả lời lẫn ánh xạ citation sau khi model sinh.

Một câu trả lời có nhiều citation chưa chắc tốt. Nếu citation không hỗ trợ claim hoặc trỏ nhầm phiên bản, số lượng lớn có thể làm người đọc tin sai. Với thông tin pháp lý, tài chính, bảo mật hoặc vận hành quan trọng, nên có bước review của con người cho các claim có ảnh hưởng lớn.

## 15. Bảo mật và quyền riêng tư của citation registry

Registry chứa thông tin có thể tiết lộ tài liệu nào đã được truy xuất, version nào đang được dùng và người dùng nào đã hỏi về chủ đề gì. Dù không lưu nội dung chunk, source ID hoặc location vẫn có thể là dữ liệu nhạy cảm.

- Tạo registry theo request/response, không dùng mutable singleton chia sẻ giữa người dùng.
- Đưa tenant vào khóa nội bộ và kiểm tra quyền trước khi cấp citation.
- Không cho client tự gửi `source_id`, `tenant_id` hoặc URL để thay thế registry.
- Không dùng citation ID như token xác thực.
- Chỉ lưu snapshot registry trong thời gian cần thiết theo chính sách retention.
- Giới hạn quyền đọc response mapping và audit việc mở nguồn nếu cần.
- Không ghi source URI, tên khách hàng hoặc location nhạy cảm vào metric label.
- Khi quyền bị thu hồi, kiểm tra lại ACL lúc người dùng mở citation.

Đặc biệt, lọc quyền phải diễn ra trước khi tài liệu được đưa vào context. Kiểm tra ACL khi mở link là lớp bảo vệ bổ sung, không thay thế filter tại retriever. Không để mô hình nhìn thấy tài liệu ngoài quyền rồi chỉ ẩn citation ở giao diện.

## 16. Lỗi thường gặp

| Biểu hiện | Nguyên nhân | Cách xử lý |
|---|---|---|
| Cùng nguồn có nhiều nhãn trong một câu trả lời | Registry khóa theo chunk ID | Gộp theo tenant, source ID và version |
| `[S1]` ở lượt sau mở nhầm tài liệu | Dùng nhãn response-local như ID toàn cục | Tra theo cặp `response_id + citation_id` |
| Citation mở phiên bản mới nhất | URL trỏ đến alias mutable | Lưu và mở source version bất biến |
| Model tạo `[S9]` không tồn tại | Không xác thực marker sau generation | Đối chiếu registry và xử lý marker lạ |
| Citation đúng ID nhưng sai nội dung | Chỉ kiểm tra marker validity | Kiểm tra claim-support bằng evidence span |
| Link nội bộ bị lộ | Đưa raw URI vào prompt hoặc response | Dùng resolver phía máy chủ và kiểm tra ACL |
| Citation đổi số sau khi rerank | Cấp nhãn trước khi context cuối được chốt | Chỉ tạo registry sau dedup, rerank và context selection |
| Hai tenant bị gộp cùng nguồn | Khóa không chứa tenant | Đưa tenant vào `SourceIdentity` |
| Không mở được nguồn sau khi thu hồi | Không xác định chính sách source lifecycle | Trả trạng thái unavailable; không tự chuyển version |
| Citation thiếu vị trí | Ingestion không giữ section/page/line metadata | Bổ sung provenance từ parser và kiểm tra trước indexing |

## 17. Quy trình triển khai trong Spring AI RAG

Một quy trình có thể áp dụng như sau:

1. **Ingestion:** gắn `source_id`, `source_version`, title, URI và vị trí nguồn vào metadata của mỗi `Document`.
2. **Retrieval:** áp dụng filter tenant, ACL, trạng thái và phiên bản trước khi trả tài liệu.
3. **Context selection:** rerank, deduplicate và giới hạn token để chốt danh sách tài liệu cuối.
4. **Registry:** tạo `SourceIdentity` từ tenant, source ID và version; cấp nhãn response-local theo thứ tự ổn định.
5. **Formatting:** đưa marker cùng title, version, location và nội dung vào context.
6. **Generation:** yêu cầu mô hình đặt marker sau claim và không tự tạo nguồn.
7. **Validation:** trích marker, kiểm tra registry, version và claim-support theo mức rủi ro.
8. **Response:** trả câu trả lời cùng citation entries do máy chủ tạo.
9. **Resolution:** khi người dùng mở citation, tra snapshot theo response ID và kiểm tra ACL hiện tại.
10. **Evaluation:** đo citation validity, coverage, precision, version correctness và source resolution.

Trong Spring AI, `Document` cung cấp nội dung và metadata để xây provenance; `ContextualQueryAugmenter.documentFormatter(...)` có thể định dạng tài liệu thành chuỗi context. Registry và bước xác thực citation thường là logic ứng dụng vì chúng cần gắn với response ID, danh tính người dùng và hệ thống nguồn cụ thể.

Một mã citation ổn định không phải là một số được tạo ngẫu nhiên hay một nhãn do mô hình tự nghĩ ra. Nó là kết quả của một quy tắc định danh rõ ràng, được tạo từ nguồn đã xác minh, gắn với phiên bản và vị trí, giữ trong registry của phản hồi và được kiểm tra trước khi hiển thị. Khi thiết kế theo cách này, người dùng có thể lần từ một khẳng định trong câu trả lời đến đúng bằng chứng mà Spring AI RAG đã sử dụng.

## Tài liệu tham khảo

- [Spring AI Reference — Retrieval Augmented Generation](https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html)
- [Spring AI API — Document](https://docs.spring.io/spring-ai/docs/current/api/org/springframework/ai/document/Document.html)
- [Spring AI Reference — ChatClient](https://docs.spring.io/spring-ai/reference/api/chatclient.html)
