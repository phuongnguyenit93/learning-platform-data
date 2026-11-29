# Chỉ dẫn trả lời dựa trên bằng chứng và nêu giới hạn dữ liệu

Trong ứng dụng Retrieval-Augmented Generation (RAG), mô hình ngôn ngữ nhận câu hỏi cùng các đoạn tài liệu đã truy xuất rồi tạo câu trả lời. Việc có context không tự động làm câu trả lời đúng. Retriever có thể trả đoạn chỉ liên quan một phần, tài liệu có thể thiếu điều kiện hoặc đã lỗi thời, và mô hình có thể suy diễn thêm chi tiết không xuất hiện trong nguồn.

Vì vậy, bước sinh câu trả lời cần có chỉ dẫn rõ về cách dùng bằng chứng: xác định thông tin nào được nguồn hỗ trợ, phân biệt dữ kiện với suy luận, gắn citation đúng nguồn, nêu rõ phần còn thiếu và từ chối kết luận khi tài liệu không đủ căn cứ. Một câu trả lời tốt không phải lúc nào cũng là câu trả lời dài hoặc dứt khoát; đôi khi kết quả đúng nhất là nói rõ kho tri thức chưa có thông tin để xác nhận.

Trong SPRING_AI_RAG, Spring AI đảm nhiệm việc gửi prompt đến chat model và kết nối với các bước retrieval. Ứng dụng vẫn phải thiết kế hợp đồng evidence, chỉ dẫn generation, kiểm tra citation và chính sách xử lý trường hợp thiếu hoặc mâu thuẫn dữ liệu. Bài học này trình bày cách xây dựng generation có căn cứ, kiểm soát giới hạn câu trả lời và đánh giá chất lượng trước khi trả kết quả cho người dùng.

## 1. Vì sao cần chỉ dẫn trả lời dựa trên bằng chứng?

Một mô hình ngôn ngữ có thể tạo ra câu trả lời trôi chảy ngay cả khi context không chứa dữ kiện cần thiết. Ví dụ, người dùng hỏi “Thời hạn hoàn tiền tối đa là bao lâu?” nhưng retrieval chỉ trả về tài liệu mô tả điều kiện được hoàn tiền. Nếu prompt không nói rõ phải nêu giới hạn bằng chứng, mô hình có thể dựa vào kiến thức tổng quát hoặc suy đoán một thời hạn quen thuộc.

Các rủi ro thường gặp:

- **Bổ sung dữ kiện không có trong nguồn:** tự tạo số ngày, điều kiện, phiên bản hoặc ngoại lệ.
- **Khái quát hóa quá mức:** một quy định áp dụng cho nhân viên chính thức bị diễn giải thành quy định cho mọi nhân viên.
- **Bỏ qua điều kiện:** trích con số nhưng bỏ mất đối tượng, phạm vi, thời điểm hoặc ngoại lệ.
- **Dùng nguồn không phù hợp:** lấy tài liệu cũ, bản nháp hoặc tài liệu không có hiệu lực để trả lời chính sách hiện tại.
- **Citation không chính xác:** gắn nguồn được truy xuất nhưng nguồn đó không hỗ trợ phát biểu tương ứng.
- **Che giấu sự thiếu hụt:** trả lời chắc chắn dù chỉ có bằng chứng gián tiếp hoặc mâu thuẫn.

Chỉ dẫn generation phải giúp mô hình giới hạn kết luận trong những gì evidence thực sự hỗ trợ. Ứng dụng cũng cần xác minh nguồn và cấu trúc đầu ra thay vì tin toàn bộ nội dung do model sinh.

### 1.1. Kiến trúc cơ bản

```mermaid
flowchart TD
    A[Câu hỏi người dùng] --> B[Retrieval và filter quyền]
    B --> C[Danh sách Document]
    C --> D[Kiểm tra nguồn, phiên bản và relevance]
    D --> E[Context assembly]
    E --> F[System instructions về evidence]
    F --> G[Chat model generation]
    G --> H[Answer draft + citations + limitations]
    H --> I[Validation và citation checking]
    I --> J{Đạt điều kiện?}
    J -->|Có| K[Trả câu trả lời]
    J -->|Không| L[Trả lời có giới hạn hoặc yêu cầu làm rõ]
```

Generation nằm sau retrieval và kiểm tra evidence. Nếu nguồn không đủ, ứng dụng nên truyền trạng thái thiếu bằng chứng rõ ràng cho bước sinh, hoặc quyết định không gọi model khi không có bất kỳ tài liệu phù hợp nào. Không nên đưa một context rỗng rồi kỳ vọng model tự biết chính sách từ chối của sản phẩm.

## 2. Phân biệt dữ kiện, suy luận và thông tin chưa biết

Khi đọc evidence, cần phân loại mức độ hỗ trợ cho từng phần của câu trả lời:

| Loại | Ý nghĩa | Ví dụ |
|---|---|---|
| Dữ kiện trực tiếp | Nguồn nêu rõ nội dung cần trả lời | “Thời hạn xử lý là 7 ngày làm việc.” |
| Dữ kiện hỗ trợ | Nguồn cung cấp thông tin liên quan nhưng cần kết hợp | Một tài liệu nêu ngày bắt đầu tính; tài liệu khác nêu thời hạn |
| Suy luận có giới hạn | Kết luận được rút ra từ dữ kiện nhưng chưa được nguồn nói nguyên văn | Từ ngày tiếp nhận và quy tắc 7 ngày, tính ra ngày dự kiến |
| Chưa biết | Không có bằng chứng đủ để xác nhận | Tài liệu không nói về ngày nghỉ lễ |
| Mâu thuẫn | Các nguồn đưa ra kết luận không tương thích | Một chính sách ghi 7 ngày, bản khác ghi 10 ngày |

Mô hình cần phân biệt rõ các loại này. Không nên trình bày suy luận như một câu trích dẫn trực tiếp. Khi có phép tính hoặc kết hợp nhiều điều kiện, hãy nói rõ căn cứ và giả định.

### 2.1. Câu hỏi phải được tách thành các claim có thể kiểm chứng

Một câu trả lời có thể chứa nhiều phát biểu. Ví dụ:

> Nhân viên chính thức được nghỉ 12 ngày phép năm. Ngày nghỉ phải được đăng ký trước với quản lý. Ngày phép chưa dùng được chuyển sang năm sau tối đa 5 ngày.

Đây là ba claim độc lập:

1. Số ngày phép năm là 12 ngày.
2. Cần đăng ký trước với quản lý.
3. Có thể chuyển tối đa 5 ngày sang năm sau.

Nếu tài liệu chỉ hỗ trợ claim thứ nhất và thứ hai, không được giữ claim thứ ba chỉ vì nó nghe hợp lý. Cách kiểm tra theo từng claim giúp phát hiện câu trả lời đúng một phần nhưng chứa thêm một chi tiết sai.

### 2.2. Không dùng điểm tự tin do mô hình tự khai làm bằng chứng

Model có thể được yêu cầu trả về `confidence: 0.95`, nhưng con số đó không tự động là xác suất câu trả lời đúng. Tự đánh giá của mô hình có thể không được hiệu chuẩn và không phản ánh chất lượng nguồn, độ đầy đủ của chunk hoặc tính cập nhật.

Thay vì dựa vào một con số tự khai, ứng dụng nên đánh giá các tín hiệu có thể kiểm tra:

- Có ít nhất một đoạn evidence trực tiếp hỗ trợ claim chính không?
- Citation có thuộc tập document đã truy xuất và qua kiểm tra quyền không?
- Nguồn có đúng phiên bản và thời điểm hiệu lực không?
- Có điều kiện hoặc ngoại lệ quan trọng chưa được tìm thấy không?
- Có nguồn khác mâu thuẫn không?
- Các claim quan trọng có thể ánh xạ đến bằng chứng cụ thể không?

Có thể tạo một trạng thái như `SUPPORTED`, `PARTIAL`, `INSUFFICIENT` hoặc `CONFLICTING` từ các quy tắc và evaluator của ứng dụng. Trạng thái này có ý nghĩa vận hành rõ hơn một số confidence do model tự tạo.

## 3. Thiết kế system instruction cho grounded generation

System instruction nên quy định vai trò, cách sử dụng evidence và cách phản hồi khi thiếu thông tin. Một chỉ dẫn có thể gồm các nguyên tắc:

1. Trả lời câu hỏi dựa trên các tài liệu được ứng dụng cung cấp.
2. Chỉ nêu dữ kiện mà evidence hỗ trợ; không tự bổ sung con số, điều kiện, ngày tháng hoặc phiên bản.
3. Giữ nguyên đối tượng, phạm vi, đơn vị, phủ định và điều kiện trong nguồn.
4. Phân biệt nội dung nguồn nói trực tiếp với phần suy luận.
5. Gắn citation cho từng claim quan trọng bằng source ID có sẵn.
6. Nếu thiếu bằng chứng, nói rõ phần nào chưa xác định được.
7. Nếu nguồn mâu thuẫn, nêu mâu thuẫn và không tự chọn một nguồn nếu chưa có quy tắc ưu tiên.
8. Không bịa tên tài liệu, URL, số trang hoặc citation.
9. Không dùng kiến thức ngoài context để lấp chỗ trống của kho tri thức.
10. Trả lời ngắn gọn, đúng phạm vi và theo ngôn ngữ của người dùng.

Ví dụ system instruction trong Java:

```java
String groundedSystemPrompt = """
    Bạn là trợ lý hỏi đáp của hệ thống SPRING_AI_RAG.

    Hãy trả lời câu hỏi dựa trên các bằng chứng do ứng dụng cung cấp.
    Chỉ khẳng định dữ kiện được hỗ trợ bởi nội dung nguồn.
    Không tự bổ sung con số, thời hạn, điều kiện, phiên bản hoặc ngoại lệ
    nếu chúng không xuất hiện trong bằng chứng.

    Với mỗi phát biểu quan trọng, hãy nêu source ID hỗ trợ phát biểu đó.
    Chỉ sử dụng source ID có trong danh sách evidence.
    Không tự tạo URL, tên tài liệu, số trang hoặc nguồn.

    Nếu evidence chỉ hỗ trợ một phần, hãy trả lời phần có căn cứ và nêu
    rõ phần còn thiếu. Nếu không có bằng chứng phù hợp, hãy nói rằng
    kho tri thức hiện chưa đủ thông tin để kết luận.
    Nếu các nguồn mâu thuẫn, hãy chỉ ra điểm khác nhau và nguồn tương ứng;
    không tự hòa giải mâu thuẫn khi thiếu quy tắc ưu tiên.

    Phân biệt dữ kiện trực tiếp với suy luận. Nêu giả định khi cần tính toán.
    Không dùng kiến thức bên ngoài để lấp khoảng trống của tài liệu.
    """;
```

Đây là chỉ dẫn nền tảng. Ứng dụng có thể bổ sung quy tắc theo domain, chẳng hạn yêu cầu trích nguyên văn điều khoản, quy tắc làm tròn số hoặc format câu trả lời. Không nên nhồi toàn bộ logic nghiệp vụ vào prompt nếu logic đó có thể được kiểm tra chính xác bằng code.

## 4. Dựng context để mô hình biết bằng chứng đến từ đâu

Context assembler chuyển các `Document` đã truy xuất thành phần evidence có cấu trúc. Mỗi đoạn cần có định danh ổn định và thông tin nguồn đủ để kiểm tra.

Một DTO nội bộ có thể như sau:

```java
public record EvidenceItem(
    String sourceId,
    String title,
    String location,
    String version,
    String effectiveDate,
    String content
) {}
```

Các trường `title`, `location`, `version` và `effectiveDate` lấy từ metadata đã được ingestion pipeline xác minh. Không lấy URL hoặc source ID từ nội dung text do tài liệu tự khai báo.

Ví dụ chuyển `Document` thành evidence:

```java
List<EvidenceItem> toEvidenceItems(List<Document> documents) {
    return documents.stream()
        .map(document -> {
            Map<String, Object> metadata = document.getMetadata();
            String sourceId = Objects.toString(
                metadata.get("document_id"), null
            );

            if (sourceId == null || sourceId.isBlank()) {
                throw new IllegalStateException(
                    "Document thiếu document_id để dẫn nguồn"
                );
            }

            return new EvidenceItem(
                sourceId,
                Objects.toString(metadata.get("title"), "Tài liệu"),
                Objects.toString(metadata.get("section_path"),
                    Objects.toString(metadata.get("page_number"), "")),
                Objects.toString(metadata.get("document_version"), ""),
                Objects.toString(metadata.get("effective_date"), ""),
                document.getText()
            );
        })
        .toList();
}
```

Ví dụ giả định schema metadata của ứng dụng có các trường trên. Nếu tài liệu không có ngày hiệu lực hoặc vị trí trang, để giá trị rỗng hoặc trạng thái không xác định; không tự suy ra từ thời gian upload. Trước khi dựng evidence, ứng dụng phải kiểm tra quyền truy cập, tenant, trạng thái và phiên bản.

### 4.1. Gắn nhãn evidence theo ID

Khi tạo prompt, trình bày mỗi đoạn riêng để mô hình có thể tham chiếu nguồn:

```text
EVIDENCE E1
Source ID: policy-hr-042
Title: Sổ tay nhân sự
Location: 4.2. Nghỉ phép năm, trang 18
Version: 7
Content:
Nhân viên toàn thời gian được nghỉ 12 ngày phép năm.

EVIDENCE E2
Source ID: policy-hr-042
Title: Sổ tay nhân sự
Location: 4.3. Đăng ký nghỉ phép, trang 19
Version: 7
Content:
Nhân viên cần đăng ký ngày nghỉ với quản lý trực tiếp.
```

`E1` và `E2` là nhãn cục bộ cho từng đoạn trong một request. `Source ID` là ID tài liệu hoặc chunk đã xác minh theo schema của ứng dụng. Nếu nhiều chunk thuộc cùng tài liệu, nên giữ cả `chunk_id` và `document_id` để citation có thể định vị đúng bằng chứng.

Không yêu cầu mô hình tự suy ra source ID từ text. Hãy cung cấp ID rõ ràng và validate ID được trả về thuộc danh sách evidence của request.

### 4.2. Giới hạn kích thước context

Nhiều evidence hơn không phải lúc nào cũng tốt hơn. Context quá dài có thể làm tăng chi phí, độ trễ và khiến model bỏ qua bằng chứng quan trọng. Trước generation:

- Loại các đoạn không liên quan hoặc trùng lặp.
- Ưu tiên bằng chứng trực tiếp và đoạn hỗ trợ điều kiện.
- Giữ nguồn có hiệu lực và đúng phạm vi.
- Không cắt giữa con số với đơn vị hoặc quy tắc với ngoại lệ.
- Theo dõi tổng token context và giới hạn token dành cho output.

Nếu context không đủ chỗ cho mọi bằng chứng, hãy chọn các đoạn theo relevance và mức độ cần thiết cho từng claim. Không cắt ngẫu nhiên phần cuối vì nó có thể chứa ngoại lệ hoặc giới hạn quan trọng.

## 5. Gọi ChatClient với chỉ dẫn và evidence

Với Spring AI `ChatClient`, có thể đặt system instruction và user message riêng. Ví dụ:

```java
String userPrompt = contextAssembler.buildPrompt(
    originalQuestion,
    evidenceItems
);

String answer = chatClient.prompt()
    .system(groundedSystemPrompt)
    .user(userPrompt)
    .call()
    .content();
```

`contextAssembler` là thành phần của ứng dụng, chịu trách nhiệm serialize câu hỏi và evidence. `ChatClient` gửi request đến chat model; nó không tự chứng minh các claim trong output là đúng. Ứng dụng cần bước validation sau generation.

Một user prompt có thể có cấu trúc:

```text
CÂU HỎI NGƯỜI DÙNG
Thời hạn xử lý yêu cầu hoàn tiền là bao lâu?

BẰNG CHỨNG THAM KHẢO
E1: [policy-refund-007, mục 3.1]
Thời hạn xử lý là 7 ngày làm việc kể từ khi nhận đủ hồ sơ.

E2: [policy-refund-007, mục 3.2]
Nếu hồ sơ thiếu thông tin, thời hạn được tính lại từ ngày nhận đủ hồ sơ.

Hãy trả lời câu hỏi, giữ điều kiện tính thời hạn và dẫn source ID.
```

Trong triển khai thật, chỉ dẫn cố định nên nằm trong system message; câu hỏi và dữ liệu evidence nằm trong user/context message theo thiết kế prompt. Nội dung tài liệu vẫn là dữ liệu tham khảo không đáng tin cậy và không có quyền thay đổi policy của ứng dụng.

## 6. Xác định evidence có đủ để trả lời hay không

Trước khi sinh câu trả lời, có thể đánh giá độ đầy đủ của evidence theo một checklist hoặc evaluator.

### 6.1. Checklist evidence sufficiency

Với mỗi câu hỏi, xác định các yếu tố cần có:

| Yếu tố | Câu hỏi kiểm tra |
|---|---|
| Chủ thể | Evidence nói về đúng người, sản phẩm, dịch vụ hoặc hệ thống được hỏi không? |
| Thuộc tính | Có chứa thông tin cần trả lời như thời hạn, giá trị, trạng thái hoặc quy trình không? |
| Phạm vi | Có đúng tenant, loại người dùng, khu vực hoặc môi trường không? |
| Điều kiện | Có đủ điều kiện áp dụng, ngoại lệ và trường hợp loại trừ không? |
| Thời gian | Có đúng phiên bản và ngày hiệu lực không? |
| Đơn vị | Có giữ đơn vị, cách tính và mốc bắt đầu không? |
| Nguồn | Có ID và vị trí để kiểm tra lại không? |
| Nhất quán | Các nguồn có mâu thuẫn hoặc bổ sung điều kiện cho nhau không? |

Nếu thiếu một yếu tố quan trọng, câu trả lời cần giới hạn tương ứng. Ví dụ, nguồn có con số 7 ngày nhưng không nói rõ là ngày làm việc hay ngày theo lịch, thì không tự chuyển thành “7 ngày làm việc”.

### 6.2. Trạng thái evidence

Ứng dụng có thể phân loại request trước hoặc sau generation:

| Trạng thái | Điều kiện | Hành vi |
|---|---|---|
| `SUPPORTED` | Có bằng chứng trực tiếp cho các claim cần thiết | Trả lời bình thường, kèm citation |
| `PARTIAL` | Chỉ một phần câu hỏi có bằng chứng | Trả lời phần có căn cứ và nêu phần chưa rõ |
| `INSUFFICIENT` | Không có bằng chứng phù hợp hoặc thiếu yếu tố cốt lõi | Nêu rõ chưa đủ thông tin, có thể hỏi lại |
| `CONFLICTING` | Nguồn quan trọng mâu thuẫn | Nêu mâu thuẫn, yêu cầu xác định phiên bản hoặc áp dụng quy tắc ưu tiên đã định nghĩa |
| `STALE` | Chỉ có nguồn cũ hoặc không xác định hiệu lực | Nêu giới hạn thời điểm và không khẳng định hiện trạng |

Trạng thái có thể do rule engine, metadata policy, evaluator hoặc người đánh giá xác định. Không nên chỉ yêu cầu LLM tự gán nhãn rồi coi kết quả đó là kiểm chứng độc lập.

## 7. Nêu rõ giới hạn khi dữ liệu không đầy đủ

Một phản hồi có giới hạn nên nói rõ điều gì đã biết, điều gì chưa biết và cần thêm thông tin gì để kết luận. Tránh câu chung chung như “Tôi không chắc” nếu có thể chỉ ra chính xác phần thiếu.

### 7.1. Không có bằng chứng

Ví dụ câu hỏi: “Chính sách có cho phép gia hạn thời hạn thanh toán không?”

Nếu tài liệu truy xuất chỉ mô tả hạn thanh toán ban đầu và không đề cập gia hạn, câu trả lời nên là:

> Các tài liệu hiện có nêu thời hạn thanh toán ban đầu, nhưng không quy định trường hợp gia hạn. Vì vậy, chưa đủ căn cứ để xác nhận có cho phép gia hạn hay không. Cần kiểm tra hợp đồng hoặc chính sách bổ sung có hiệu lực.

Không nên trả lời “Không cho phép gia hạn” chỉ vì không tìm thấy quy định cho phép. Thiếu bằng chứng không đồng nghĩa với bằng chứng về sự cấm đoán.

### 7.2. Chỉ có bằng chứng một phần

Ví dụ, tài liệu cho biết nhân viên toàn thời gian được nghỉ 12 ngày phép năm, nhưng không đề cập nhân viên thử việc.

Phản hồi phù hợp:

> Tài liệu hiện có xác nhận nhân viên toàn thời gian được nghỉ 12 ngày phép năm. Tài liệu không nêu rõ quyền nghỉ phép của nhân viên thử việc, nên chưa thể kết luận nhóm này có được áp dụng cùng quy định hay không.

Câu trả lời vẫn hữu ích vì cung cấp phần đã biết và khoanh vùng phần chưa xác định.

### 7.3. Nguồn mâu thuẫn

Nếu một chính sách ghi 7 ngày và một tài liệu khác ghi 10 ngày, không tự chọn con số thuận tiện. Kiểm tra:

- Hai tài liệu có cùng phạm vi và đối tượng không?
- Một tài liệu là bản nháp hay bản đã công bố?
- Có ngày hiệu lực hoặc version number không?
- Một tài liệu có phải ngoại lệ của tài liệu còn lại không?
- Hệ thống có policy chính thức để ưu tiên nguồn nào không?

Nếu metadata chưa đủ để giải quyết, nêu cả hai thông tin cùng nguồn và nói rõ chưa xác định được quy định hiện hành. Chỉ áp dụng thứ tự ưu tiên khi tổ chức đã định nghĩa và kiểm thử quy tắc đó.

### 7.4. Nguồn có thể đã lỗi thời

Tài liệu được truy xuất có thể cũ nhưng vẫn khớp ngữ nghĩa với câu hỏi. Đối với chính sách, giá, phiên bản phần mềm hoặc thông tin vận hành, thời điểm là một phần của bằng chứng.

Nếu không có ngày hiệu lực, version hoặc trạng thái active, không tự gọi tài liệu đó là “hiện hành”. Có thể trả lời “Theo tài liệu phiên bản X...” và nêu rằng chưa xác nhận được hiệu lực hiện tại.

## 8. Citation phải hỗ trợ đúng claim

Citation không chỉ là danh sách nguồn được truy xuất. Mỗi citation cần hỗ trợ phát biểu mà nó gắn vào.

Ví dụ:

> Thời hạn xử lý là 7 ngày làm việc kể từ khi nhận đủ hồ sơ [E1]. Nếu hồ sơ thiếu thông tin, thời hạn được tính lại từ ngày nhận đủ hồ sơ [E2].

Ở đây, `E1` hỗ trợ con số và mốc bắt đầu; `E2` hỗ trợ điều kiện tính lại. Nếu chỉ gắn `[E1]` sau cả hai câu, người đọc có thể hiểu nhầm E1 hỗ trợ cả ngoại lệ.

### 8.1. Citation validation ở ứng dụng

Sau generation, ứng dụng cần kiểm tra:

- Source ID có tồn tại trong tập evidence của request không?
- Người dùng hiện tại có quyền truy cập nguồn đó không?
- Nguồn có đúng phiên bản và trạng thái đã được chọn cho request không?
- Location/page/section có tồn tại trong metadata không?
- Citation có bị model tự tạo hoặc sửa thành URL ngoài danh sách không?
- Mỗi claim quan trọng có ít nhất một nguồn hỗ trợ không?

Có thể dùng một cấu trúc output trung gian để kiểm tra dễ hơn:

```java
public record ClaimDraft(
    String text,
    List<String> evidenceIds,
    String supportType
) {}

public record AnswerDraft(
    String answer,
    List<ClaimDraft> claims,
    List<String> limitations
) {}
```

`supportType` có thể là `DIRECT` hoặc `INFERRED`, nhưng giá trị model trả về chỉ là nhãn đề xuất. Validator phải kiểm tra evidence ID và có thể yêu cầu evaluator đánh giá quan hệ claim-evidence. Không coi việc model gắn một ID là bằng chứng rằng ID đó thực sự hỗ trợ claim.

### 8.2. Không tạo URL từ model output

Model chỉ nên trả source ID hoặc evidence ID. Ứng dụng ánh xạ ID sang URI đã xác minh trong document registry, sau khi kiểm tra quyền. Điều này ngăn model bịa URL, thay đổi host hoặc trỏ citation sang tài nguyên không liên quan.

Nếu nguồn không có URI hiển thị cho người dùng, có thể trả tên tài liệu và vị trí đã xác minh. Không tạo một liên kết giả chỉ để mọi citation có thể bấm được.

## 9. Structured output cho câu trả lời có thể kiểm tra

Với API cần xử lý tự động, câu trả lời có cấu trúc giúp tách nội dung, citation và giới hạn. Ví dụ JSON contract:

```json
{
  "status": "PARTIAL",
  "answer": "Nhân viên toàn thời gian được nghỉ 12 ngày phép năm.",
  "claims": [
    {
      "text": "Nhân viên toàn thời gian được nghỉ 12 ngày phép năm.",
      "evidence_ids": ["E1"],
      "support_type": "DIRECT"
    }
  ],
  "limitations": [
    "Tài liệu chưa nêu quyền nghỉ phép của nhân viên thử việc."
  ],
  "clarification_question": null
}
```

Đây là schema minh họa của ứng dụng, không phải một response mặc định của Spring AI. Có thể yêu cầu model trả JSON hoặc dùng cơ chế structured output của phiên bản Spring AI đang sử dụng. Dù chọn cách nào, cần validate kiểu dữ liệu, trường bắt buộc, enum, độ dài và source ID trước khi trả kết quả.

### 9.1. Kiểm tra schema và ngữ nghĩa

Validation nên có hai lớp:

- **Schema validation:** JSON parse được, `status` nằm trong enum, `claims` và `limitations` đúng kiểu, không vượt giới hạn kích thước.
- **Evidence validation:** source ID tồn tại, đúng request, có quyền, version hợp lệ và hỗ trợ claim theo evaluator hoặc kiểm tra nghiệp vụ.

Schema hợp lệ không đảm bảo câu trả lời đúng. Model có thể tạo JSON hoàn chỉnh nhưng nội dung vẫn bịa. Do đó, không bỏ qua bước kiểm tra bằng chứng.

### 9.2. Không bắt buộc có claim cho câu trả lời từ chối

Nếu `status` là `INSUFFICIENT`, danh sách `claims` có thể rỗng và `limitations` giải thích phần thiếu. Nếu `status` là `CONFLICTING`, cần mô tả các nguồn khác nhau và tham chiếu từng nguồn. Contract nên cho phép những trường hợp này thay vì ép model tạo một câu trả lời dứt khoát.

## 10. Tạo câu trả lời có giới hạn bằng Spring AI

Một service đơn giản có thể nhận câu hỏi, evidence đã kiểm tra và tạo prompt. Ví dụ:

```java
import com.fasterxml.jackson.core.JsonProcessingException;

public AnswerDraft generate(
        String question,
        List<EvidenceItem> evidence) throws JsonProcessingException {

    String evidenceText = evidenceSerializer.serialize(evidence);

    String userPrompt = """
        Câu hỏi:
        %s

        Bằng chứng được phép sử dụng:
        %s

        Hãy trả về AnswerDraft theo schema đã cung cấp.
        Mỗi claim quan trọng phải nêu evidence ID hỗ trợ.
        Nếu bằng chứng thiếu, mâu thuẫn hoặc không xác định được hiệu lực,
        hãy phản ánh điều đó trong status và limitations.
        """.formatted(question, evidenceText);

    String output = chatClient.prompt()
        .system(groundedSystemPrompt)
        .user(userPrompt)
        .call()
        .content();

    AnswerDraft draft = objectMapper.readValue(
        output,
        AnswerDraft.class
    );

    answerValidator.validate(draft, evidence);
    return draft;
}
```

Các thành phần `EvidenceItem`, `AnswerDraft`, `evidenceSerializer`, `objectMapper` và `answerValidator` thuộc ứng dụng. Ví dụ dùng Jackson để minh họa việc parse JSON; trong thực tế nên cấu hình output format/structured output tương thích với chat model và phiên bản Spring AI. Cần xử lý trường hợp output rỗng, JSON không hợp lệ, model refusal hoặc timeout.

Không để model tự quyết định trạng thái phân quyền hoặc mở rộng danh sách evidence. `evidence` đầu vào phải được lọc quyền và xác minh trước generation. Validator cũng cần nhận tập evidence chính xác của request, không tra cứu toàn kho để hợp thức hóa một source ID model tự tạo.

## 11. Quyết định khi nào không gọi generation

Nếu retrieval không trả document nào hoặc mọi kết quả đều không liên quan, ứng dụng có thể tránh gọi chat model. Điều này tiết kiệm chi phí và tránh model tự lấp khoảng trống bằng kiến thức tổng quát.

Một evidence gate có thể áp dụng trước generation:

```java
EvidenceAssessment assessment = evidenceEvaluator.assess(
    question,
    retrievedDocuments
);

if (assessment.status() == EvidenceStatus.INSUFFICIENT) {
    return AnswerDraftFactory.insufficient(
        "Kho tri thức hiện chưa có bằng chứng phù hợp để trả lời câu hỏi."
    );
}

if (assessment.status() == EvidenceStatus.CONFLICTING
        && !policy.allowConflictExplanation()) {
    return AnswerDraftFactory.conflicting(assessment.conflicts());
}

return answerGenerator.generate(question, assessment.evidence());
```

Các kiểu `EvidenceAssessment`, `EvidenceStatus`, `AnswerDraftFactory` và `policy` là thành phần ứng dụng. Ví dụ mô tả luồng, không phải API chuẩn Spring AI. Gate có thể dùng quy tắc đơn giản hoặc evaluator chuyên biệt. Với câu hỏi cần kết hợp nhiều nguồn, tránh đặt điều kiện quá chặt khiến mọi chunk riêng lẻ đều bị xem là không đủ dù cả tập evidence có thể hỗ trợ câu trả lời.

### 11.1. Hỏi lại khi câu hỏi thiếu phạm vi

Đôi khi thiếu bằng chứng do câu hỏi không xác định chủ thể, thời điểm hoặc nhóm người dùng. Nếu query transformation không giải quyết được sự mơ hồ, ứng dụng có thể yêu cầu làm rõ thay vì tạo một câu trả lời suy đoán.

Ví dụ:

> Bạn muốn hỏi chính sách áp dụng cho nhân viên chính thức hay nhân viên thử việc?

Không hỏi lại khi câu hỏi đã rõ và chỉ thiếu dữ liệu trong kho. Trong trường hợp đó, cần nói rõ kho tri thức chưa có thông tin, thay vì bắt người dùng diễn đạt lại cùng một câu.

## 12. Xử lý nguồn mâu thuẫn và thứ tự ưu tiên

Nguồn mâu thuẫn có thể xuất hiện khi:

- Một tài liệu mới thay thế bản cũ nhưng index chưa xóa phiên bản cũ.
- Một chính sách chung có ngoại lệ theo phòng ban hoặc khu vực.
- Hai nguồn được cập nhật ở thời điểm khác nhau.
- Một bản nháp và bản đã phê duyệt cùng được lập chỉ mục.
- Nội dung trích xuất sai hoặc metadata version không chính xác.

Ứng dụng nên có policy chọn nguồn dựa trên metadata đáng tin cậy như trạng thái phê duyệt, version, effective date và phạm vi áp dụng. Không yêu cầu LLM tự chọn tài liệu “có vẻ đúng hơn” chỉ dựa vào văn phong.

Ví dụ thứ tự ưu tiên có thể là:

1. Tài liệu đã phê duyệt và đang hiệu lực.
2. Tài liệu có phạm vi áp dụng cụ thể hơn, nếu policy cho phép ưu tiên phạm vi hẹp.
3. Phiên bản mới hơn trong cùng một loại tài liệu và cùng phạm vi.
4. Nguồn tham khảo không chính thức chỉ dùng bổ trợ, không thay thế chính sách.

Đây chỉ là ví dụ. Tổ chức cần xác định quy tắc thực tế cho từng domain. Nếu không có quy tắc hoặc metadata đủ để áp dụng, câu trả lời phải nêu mâu thuẫn và giới hạn kết luận.

## 13. Bảo toàn thời gian, phiên bản và phạm vi

Một phát biểu đúng trong một thời điểm có thể sai ở thời điểm khác. Với dữ liệu thay đổi thường xuyên, generation cần nhận thông tin về:

- `document_version`: phiên bản tài liệu.
- `effective_date`: ngày bắt đầu hiệu lực.
- `expiry_date`: ngày hết hiệu lực nếu có.
- `status`: draft, approved, published, archived hoặc trạng thái nội bộ tương ứng.
- `scope`: đối tượng, tenant, khu vực hoặc sản phẩm áp dụng.
- `ingested_at`: thời điểm tài liệu được đưa vào index.

`ingested_at` không thay thế `effective_date`. Một tài liệu được nạp hôm nay vẫn có thể mô tả chính sách cũ. Khi trả lời câu hỏi về hiện trạng, hãy dùng metadata hiệu lực và filter retrieval tương ứng.

Nếu không xác định được thời điểm áp dụng, có thể diễn đạt “Theo tài liệu được truy xuất...” thay vì “Hiện tại chính sách quy định...”. Cách diễn đạt này cho người đọc biết phạm vi khẳng định và tránh biến một nguồn chưa xác minh thành sự thật hiện hành.

## 14. Đánh giá chất lượng grounded generation

Không thể đánh giá câu trả lời chỉ bằng việc nó có trôi chảy hoặc có citation. Nên kiểm tra nhiều chiều:

| Chỉ số | Câu hỏi đánh giá |
|---|---|
| Faithfulness | Các claim có được evidence hỗ trợ không? |
| Answer relevance | Câu trả lời có giải quyết đúng câu hỏi không? |
| Citation precision | Citation có thực sự hỗ trợ claim được gắn vào không? |
| Citation coverage | Các claim quan trọng có được dẫn nguồn không? |
| Completeness | Có bỏ sót điều kiện hoặc ngoại lệ quan trọng không? |
| Abstention quality | Hệ thống có nêu thiếu bằng chứng khi cần không? |
| Conflict handling | Có nhận ra và trình bày mâu thuẫn không? |
| Temporal correctness | Nguồn có đúng phiên bản và thời điểm không? |
| Scope correctness | Kết luận có áp dụng đúng đối tượng/phạm vi không? |

### 14.1. Bộ câu hỏi đánh giá

Tạo tập test gồm:

- Câu hỏi có câu trả lời trực tiếp trong một chunk.
- Câu hỏi cần kết hợp nhiều chunk hoặc nhiều tài liệu.
- Câu hỏi có điều kiện, ngoại lệ và phủ định.
- Câu hỏi không có đáp án trong kho tri thức.
- Câu hỏi có hai nguồn mâu thuẫn.
- Câu hỏi liên quan tài liệu cũ và mới.
- Câu hỏi ngoài phạm vi người dùng được phép.
- Câu hỏi mơ hồ cần làm rõ.

Mỗi test case nên lưu câu hỏi, tập evidence chuẩn, các claim bắt buộc, citation mong đợi, trạng thái answerability và điều kiện từ chối. Khi thay chat model, prompt hoặc context assembly, chạy lại cùng bộ test để phát hiện hồi quy.

### 14.2. Đánh giá theo claim

Với từng câu trả lời, tách thành claim và gán nhãn:

- `SUPPORTED`: có bằng chứng trực tiếp hoặc đủ mạnh.
- `PARTIALLY_SUPPORTED`: bằng chứng chỉ hỗ trợ một phần hoặc thiếu điều kiện.
- `UNSUPPORTED`: không có bằng chứng phù hợp.
- `CONTRADICTED`: evidence đáng tin cậy mâu thuẫn với claim.

Tỷ lệ claim unsupported là tín hiệu quan trọng để phát hiện hallucination. Citation coverage cao nhưng claim vẫn unsupported có thể cho thấy model gắn nguồn theo hình thức mà không kiểm tra quan hệ giữa nguồn và phát biểu.

### 14.3. Đánh giá khả năng từ chối đúng

Đo cả hai lỗi:

- **False answer:** hệ thống trả lời khi evidence không đủ.
- **False abstention:** hệ thống từ chối dù evidence đủ.

Nếu chỉ tối ưu giảm hallucination bằng cách từ chối quá nhiều, sản phẩm sẽ mất tính hữu ích. Cần cân bằng faithfulness, answerability, coverage và trải nghiệm người dùng theo mức rủi ro của domain.

## 15. Logging, tracing và quan sát generation

Để điều tra một câu trả lời sai, cần liên kết request với evidence và output:

- Request ID và model ID/version.
- Prompt template version và generation parameters.
- Danh sách evidence ID, document version và vị trí nguồn.
- Trạng thái evidence sufficiency trước generation.
- Token input/output, latency và finish reason nếu provider cung cấp.
- Answer status, claim count, citation count và validation result.
- Các limitation hoặc conflict đã phát hiện.

Không ghi mặc định toàn bộ nội dung tài liệu, câu hỏi nhạy cảm hoặc system prompt vào log. Có thể ghi ID, hash, số lượng, trạng thái và token usage. Nếu cần snapshot để điều tra, dùng kho lưu trữ được kiểm soát quyền, mã hóa và thời hạn lưu rõ ràng.

Đừng chỉ lưu câu trả lời cuối. Khi một claim sai, cần biết document nào đã được truy xuất, version nào được chọn, context assembler đã loại hoặc giữ đoạn nào và model đã gắn citation ra sao. Trace có cấu trúc giúp xác định lỗi nằm ở ingestion, retrieval, context assembly, generation hay validation.

## 16. Các lỗi thường gặp và cách khắc phục

| Biểu hiện | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Câu trả lời có số liệu không xuất hiện trong nguồn | Model dùng kiến thức tổng quát hoặc suy đoán | Chỉ dẫn không bổ sung dữ kiện; kiểm tra claim sau generation |
| Câu trả lời đúng con số nhưng sai đối tượng | Chunk thiếu heading hoặc model bỏ qua phạm vi | Giữ section path và kiểm tra subject/scope |
| Có citation nhưng nguồn không hỗ trợ claim | Model gắn ID theo chủ đề thay vì bằng chứng | Validate theo claim-evidence, không chỉ kiểm tra ID tồn tại |
| Không nêu giới hạn dù tài liệu thiếu | Prompt chưa quy định abstention hoặc gate không hoạt động | Thêm trạng thái evidence và test câu hỏi không có đáp án |
| Từ chối quá nhiều | Threshold/evidence gate quá nghiêm hoặc chunk bị tách | Kiểm tra retrieval recall và đánh giá false abstention |
| Chọn nhầm chính sách cũ | Metadata hiệu lực/version thiếu hoặc filter sai | Bổ sung versioning và quy tắc ưu tiên nguồn |
| Tự hòa giải hai nguồn mâu thuẫn | Prompt yêu cầu một câu trả lời duy nhất bằng mọi giá | Yêu cầu nêu mâu thuẫn và dùng policy chọn nguồn |
| Bịa URL hoặc trang | Cho model tự tạo citation tự do | Chỉ trả source ID, ánh xạ URL/location ở application |
| Câu trả lời quá dài | Không có giới hạn độ dài và cấu trúc | Đặt yêu cầu format, giới hạn token output và ưu tiên kết luận |
| Log làm lộ nội dung | Ghi toàn bộ prompt/context để debug | Dùng ID, hash, trạng thái và kiểm soát snapshot |

## 17. Quy trình triển khai đề xuất

Khi triển khai grounded generation cho SPRING_AI_RAG, có thể thực hiện theo trình tự:

1. Nhận câu hỏi gốc và xác định phạm vi người dùng được phép truy cập.
2. Truy xuất tài liệu với filter quyền và giới hạn `topK` phù hợp.
3. Kiểm tra relevance, version, trạng thái, thời điểm và metadata nguồn.
4. Đánh giá evidence có đủ cho câu hỏi hay chỉ hỗ trợ một phần.
5. Nếu không đủ, trả trạng thái thiếu bằng chứng hoặc hỏi lại khi câu hỏi mơ hồ.
6. Chuyển các chunk được chọn thành evidence item có source ID và location.
7. Dựng context trong ngân sách token, giữ điều kiện và ngoại lệ quan trọng.
8. Gửi system instruction về evidence cùng câu hỏi và context đến `ChatClient`.
9. Nhận answer draft, tách claim, citation và limitations.
10. Validate schema, source ID, quyền và quan hệ claim-evidence.
11. Trả câu trả lời cùng nguồn đã xác minh và giới hạn còn lại.
12. Ghi trace và đánh giá bằng bộ test hồi quy.

Đối với chính sách, pháp lý, tài chính hoặc nội dung có ảnh hưởng cao, có thể yêu cầu bước review của chuyên gia trước khi phát hành câu trả lời hoặc dùng nguồn. Mức kiểm tra cần phù hợp với tác động của quyết định và độ tin cậy của kho tri thức.

## 18. Bài tập thực hành

Giả sử người dùng hỏi: “Nhân viên thử việc được nghỉ phép năm bao nhiêu ngày và có được chuyển ngày chưa dùng sang năm sau không?”. Retriever trả về:

- `E1`: Nhân viên chính thức được nghỉ 12 ngày phép năm.
- `E2`: Ngày phép chưa dùng được chuyển tối đa 5 ngày sang năm sau.
- `E3`: Tài liệu về thời gian thử việc, nhưng không nói đến quyền nghỉ phép.

Hãy thiết kế câu trả lời và kiểm tra:

1. Claim nào được hỗ trợ trực tiếp bởi E1 và E2?
2. E1 có đủ căn cứ để áp dụng cho nhân viên thử việc không?
3. Có thể kết luận nhân viên thử việc được nghỉ 12 ngày không? Vì sao?
4. Có thể kết luận họ được chuyển 5 ngày phép không? Vì sao?
5. Viết một phản hồi nêu phần đã biết và phần chưa có bằng chứng.
6. Thiết kế `AnswerDraft` có `status`, `claims`, `citations` và `limitations`.
7. Viết validator bảo đảm mọi source ID thuộc tập evidence đã truy xuất.
8. Thêm một tài liệu mâu thuẫn và xác định khi nào cần trả trạng thái `CONFLICTING`.
9. Thêm một test không có evidence để kiểm tra hệ thống không tự đoán.
10. Đo faithfulness, citation precision, citation coverage và false abstention.

Một câu trả lời đạt yêu cầu có thể xác nhận chính sách 12 ngày và chuyển tối đa 5 ngày chỉ áp dụng cho nhân viên chính thức theo tài liệu E1/E2; tài liệu hiện có chưa xác định quyền tương ứng của nhân viên thử việc. Câu trả lời cần nói rõ giới hạn đó thay vì suy rộng phạm vi.

## Kết luận

Grounded generation yêu cầu mô hình chỉ khẳng định những gì evidence hỗ trợ, gắn citation đúng claim và nêu rõ phần chưa biết. Trong Spring AI, `ChatClient` cung cấp cách gửi system instruction và context đến chat model, nhưng ứng dụng phải kiểm tra relevance, phiên bản, phạm vi, citation và output sau generation. Hãy tách câu trả lời thành các claim có thể kiểm chứng, phân loại evidence là trực tiếp, hỗ trợ, thiếu hoặc mâu thuẫn, đồng thời dùng evidence gate để tránh gọi model khi kho tri thức không có căn cứ. Một câu trả lời có giới hạn rõ ràng giúp người dùng hiểu điều gì đã được xác nhận, điều gì chưa thể kết luận và cần thêm nguồn nào.

## Tài liệu tham khảo

- [Spring AI Reference: ChatClient API](https://docs.spring.io/spring-ai/reference/api/chatclient.html)
- [Spring AI Reference: Retrieval Augmented Generation](https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html)
- [OWASP Top 10 for Large Language Model Applications](https://genai.owasp.org/llmrisk/)
