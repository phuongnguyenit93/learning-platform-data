# Phân biệt dẫn nguồn đúng với khẳng định được nguồn hỗ trợ

Một câu trả lời RAG có thể gắn đường dẫn đúng nhưng vẫn đưa ra kết luận sai. Citation có thể trỏ đến đúng tài liệu, đúng trang và đúng đoạn, trong khi đoạn đó không hề chứng minh điều mà câu trả lời đang khẳng định. Vì vậy, **dẫn nguồn hợp lệ** và **khẳng định được nguồn hỗ trợ** là hai điều kiện khác nhau, cần được kiểm tra riêng.

Trong ứng dụng Retrieval-Augmented Generation (RAG) với Spring AI, vector store tìm các đoạn có khả năng liên quan, còn mô hình sinh tổng hợp chúng thành câu trả lời. Retrieval thành công không tự chứng minh câu trả lời đúng. Một hệ thống đáng tin cậy phải xác minh ít nhất ba việc: nguồn có tồn tại và truy nguyên được không, citation có trỏ đúng bằng chứng không, và bằng chứng đó có thực sự hỗ trợ từng khẳng định với đúng phạm vi và thời điểm không.

Điểm khác biệt này đặc biệt quan trọng với nội dung chính sách, bảo mật, tài chính, vận hành và hướng dẫn kỹ thuật. Một câu khẳng định rộng hơn phạm vi nguồn, bỏ mất ngoại lệ hoặc dùng tài liệu hết hiệu lực có thể gây quyết định sai dù citation nhìn rất thuyết phục.

## Citation đúng chưa chắc là bằng chứng đúng

Hãy phân biệt bốn lớp kiểm tra:

| Lớp | Câu hỏi cần trả lời | Ví dụ đạt |
|---|---|---|
| Tồn tại | Nguồn có thật và có thể truy cập hoặc tra cứu không? | ID tài liệu tồn tại trong kho |
| Định danh | Citation có trỏ đúng tài liệu, phiên bản, trang hoặc đoạn không? | Liên kết mở đúng trang 12 của phiên bản 3 |
| Ghi công | Tên nguồn, tác giả, nhà phát hành và attribution có chính xác không? | Hiển thị đúng tên chính sách và đơn vị ban hành |
| Hỗ trợ nội dung | Đoạn được dẫn có chứng minh đúng khẳng định đang viết không? | Đoạn nguồn nêu rõ đối tượng, điều kiện và thời hạn tương ứng |

Ba lớp đầu giúp citation hợp lệ và có thể kiểm chứng. Lớp cuối kiểm tra quan hệ bằng chứng giữa nguồn và khẳng định. Một URL hợp lệ chỉ chứng minh rằng URL tồn tại; nó không chứng minh mọi câu đặt cạnh URL đều đúng.

### Ví dụ: citation trỏ đúng nhưng không hỗ trợ

Giả sử tài liệu chính sách ghi:

> Tài khoản quản trị phải bật xác thực đa yếu tố (MFA).

Hệ thống trả lời:

> Tất cả nhân viên phải bật MFA. [Chính sách truy cập, mục 4.2]

Citation có thể trỏ chính xác đến mục 4.2. Tuy nhiên, nguồn chỉ nói về tài khoản quản trị, còn câu trả lời mở rộng phạm vi thành tất cả nhân viên. Citation đúng về vị trí nhưng không hỗ trợ khẳng định về phạm vi. Đây là lỗi **overclaim** (khẳng định vượt quá bằng chứng).

Một ví dụ khác: nguồn ghi “dịch vụ hỗ trợ tối đa 100 yêu cầu mỗi phút trong gói Standard”, nhưng câu trả lời nói “mọi gói đều hỗ trợ 100 yêu cầu mỗi phút”. Citation vẫn trỏ đúng tài liệu, nhưng câu trả lời bỏ mất điều kiện về gói dịch vụ.

## Đơn vị cần kiểm tra là khẳng định, không chỉ là câu trả lời

Một câu có thể chứa nhiều khẳng định với mức hỗ trợ khác nhau. Ví dụ:

> Chính sách có hiệu lực từ ngày 1/7, yêu cầu mọi tài khoản bật MFA và cho phép tài khoản dịch vụ được miễn trừ.

Đây thực chất là ít nhất ba khẳng định:

1. Ngày hiệu lực là 1/7.
2. Mọi tài khoản phải bật MFA.
3. Tài khoản dịch vụ được miễn trừ.

Một đoạn nguồn có thể hỗ trợ khẳng định thứ nhất và thứ ba nhưng chỉ yêu cầu MFA đối với tài khoản quản trị. Nếu chỉ đánh giá cả câu là “có citation”, lỗi ở khẳng định thứ hai dễ bị bỏ qua.

Nên phân rã câu trả lời thành các claim có thể kiểm chứng. Mỗi claim cần giữ:

- Nội dung khẳng định ở dạng độc lập, không mất chủ thể hoặc điều kiện.
- Một hoặc nhiều ID bằng chứng được dùng để hỗ trợ.
- Vị trí cụ thể trong nguồn nếu có thể xác định.
- Trạng thái hỗ trợ: trực tiếp, hỗ trợ một phần, suy luận, mâu thuẫn hoặc chưa có bằng chứng.

Một claim có thể cần nhiều nguồn. Ví dụ, kết luận rằng một thay đổi có hiệu lực từ một ngày cụ thể có thể cần tài liệu công bố ngày ban hành và tài liệu quy định ngày áp dụng. Khi đó, citation cần thể hiện đủ các nguồn cần thiết.

## Các mức độ quan hệ giữa claim và evidence

Không phải mọi quan hệ giữa một đoạn nguồn và khẳng định đều giống nhau. Có thể phân loại:

| Trạng thái | Ý nghĩa | Cách xử lý |
|---|---|---|
| Direct support | Nguồn nói rõ cùng nội dung và phạm vi | Có thể dùng làm bằng chứng trực tiếp |
| Paraphrase support | Nguồn diễn đạt khác nhưng cùng ý nghĩa | Có thể dẫn nếu không làm đổi điều kiện |
| Partial support | Nguồn chỉ hỗ trợ một phần claim | Thu hẹp claim hoặc bổ sung nguồn |
| Inference | Claim được suy ra từ một hay nhiều dữ kiện | Nêu rõ đây là suy luận và giữ các tiền đề |
| Contradiction | Nguồn nói ngược lại hoặc có điều kiện loại trừ | Không trình bày claim như sự thật đã xác nhận |
| No evidence | Không tìm thấy bằng chứng đủ liên quan | Bỏ claim hoặc nói rõ chưa đủ thông tin |

Ví dụ, nguồn nói “máy chủ đã ghi nhận 12 lần timeout trong khoảng 10:00–11:00”. Câu “đã xảy ra timeout trong khoảng thời gian đó” được hỗ trợ trực tiếp. Câu “nguyên nhân là thiếu kết nối mạng” là suy luận nếu nguồn không nêu nguyên nhân. Câu “dịch vụ không có lỗi trong buổi sáng” mâu thuẫn với bằng chứng.

Không nên gắn citation cho một claim chỉ vì nguồn có chung từ khóa. Hai đoạn cùng nhắc đến MFA không có nghĩa đoạn này chứng minh điều kiện miễn trừ được nêu ở đoạn kia.

## Đánh giá phạm vi hỗ trợ

Khi kiểm tra một claim, cần đối chiếu ít nhất các thuộc tính sau:

- **Chủ thể:** nguồn nói về đúng người, hệ thống, dịch vụ hoặc loại tài khoản nào?
- **Hành động/trạng thái:** nguồn mô tả yêu cầu, khả năng, khuyến nghị hay sự kiện đã xảy ra?
- **Phạm vi:** claim có mở rộng từ một nhóm sang tất cả đối tượng không?
- **Điều kiện:** có bỏ mất điều kiện, ngoại lệ, giới hạn hoặc tiền đề không?
- **Số liệu:** con số, đơn vị, mẫu số và khoảng đo có khớp không?
- **Thời gian:** nguồn còn hiệu lực tại thời điểm câu trả lời đề cập không?
- **Mức độ chắc chắn:** nguồn nói “có thể”, “thường”, “phải” hay “đã xác nhận”?

Các từ chỉ mức độ chắc chắn rất quan trọng. Không được biến một khuyến nghị thành yêu cầu bắt buộc, một khả năng thành sự thật, hay một tương quan thành quan hệ nhân quả. Citation chỉ hỗ trợ claim nếu các sắc thái này được giữ nguyên.

### Nguồn mới nhất không phải lúc nào cũng có thẩm quyền cao nhất

Khi nhiều tài liệu khác nhau, cần xác định nguồn nào có thẩm quyền cho loại khẳng định đang kiểm tra. Một bài viết mới trên diễn đàn không nhất thiết thay thế chính sách đã được phê duyệt. Một trang tài liệu API hiện hành có thể có thẩm quyền hơn một bài blog cũ khi khẳng định về chữ ký method. Một báo cáo sự cố đã xác nhận có thể phù hợp hơn một suy đoán trong ticket.

Nên xác định quy tắc ưu tiên nguồn theo miền nghiệp vụ, ví dụ:

1. Tài liệu chính thức đã phê duyệt hoặc nguồn dữ liệu gốc có thẩm quyền.
2. Tài liệu vận hành hoặc kỹ thuật được duy trì chính thức.
3. Báo cáo, biên bản hoặc kết quả kiểm thử có thể truy nguyên.
4. Nguồn thứ cấp được phép sử dụng và có attribution.
5. Nội dung cộng đồng hoặc nguồn chưa xác minh, chỉ dùng khi chính sách cho phép và phải nêu rõ giới hạn.

Đây là thứ tự gợi ý; tổ chức cần xác định nguồn có thẩm quyền theo từng loại dữ liệu. Không nên để mô hình tự quyết định độ tin cậy chỉ dựa trên văn phong hoặc similarity score.

## Thiết kế dữ liệu để kiểm tra claim và citation

Trong Spring AI, `Document` cung cấp văn bản, ID và metadata. Khi nạp tài liệu, cần giữ provenance như `sourceId`, `sourceUri`, `sourceTitle`, `sourceVersion`, `publishedAt`, `effectiveFrom`, `page` hoặc `section`. Khi chia chunk, metadata nguồn phải được sao chép sang từng chunk để có thể truy nguyên bằng chứng sau retrieval.

Ở bước trả lời, nên có một danh sách nguồn được phép trích dẫn. Danh sách này được tạo từ các `Document` thực sự được truy xuất và đưa vào context. Mô hình chỉ được tham chiếu các ID nguồn trong danh sách đó; không để model tự tạo URL, tên tài liệu, trang hoặc tác giả.

Có thể dùng cấu trúc trung gian như sau:

~~~java
import java.util.List;

public record EvidenceReference(
        String sourceId,
        String chunkId,
        String sourceTitle,
        String sourceUri,
        String location,
        String sourceVersion
) {}

public record AnswerClaim(
        String claimId,
        String text,
        List<EvidenceReference> evidence,
        String supportStatus
) {}

public record GroundedAnswer(
        String answer,
        List<AnswerClaim> claims
) {}
~~~

Đây là DTO do ứng dụng định nghĩa, không phải kiểu bắt buộc của Spring AI. Có thể yêu cầu mô hình trả kết quả có cấu trúc theo schema tương ứng, sau đó kiểm tra và ánh xạ ID về metadata nguồn đáng tin cậy. Trường `supportStatus` do model đề xuất chỉ là tín hiệu ban đầu; ứng dụng cần tự kiểm tra, không tin trạng thái do model tự khai báo.

### Tạo allowlist citation từ Document được truy xuất

Ví dụ sau minh họa cách xây dựng tập ID nguồn được phép:

~~~java
import java.util.Map;
import java.util.function.Function;
import java.util.stream.Collectors;

import org.springframework.ai.document.Document;

Map<String, Document> retrievedById = retrievedDocuments.stream()
        .collect(Collectors.toMap(
                Document::getId,
                Function.identity(),
                (first, duplicate) -> first));
~~~

Khi nhận claim từ model, kiểm tra mọi `chunkId` có nằm trong tập bằng chứng thực sự được đưa vào context:

~~~java
for (AnswerClaim claim : generatedAnswer.claims()) {
    for (EvidenceReference reference : claim.evidence()) {
        if (!retrievedById.containsKey(reference.chunkId())) {
            throw new IllegalArgumentException(
                    "Citation references a chunk outside the retrieved context");
        }
    }
}
~~~

Trong triển khai thực tế, cần xử lý trường hợp nhiều chunk có cùng ID, kiểm tra `sourceId` khớp metadata của chunk, xác nhận quyền truy cập và lấy title/URI/location trực tiếp từ `Document`. Không dùng title hoặc URL do model trả về làm nguồn dữ liệu hiển thị. Đoạn kiểm tra này chỉ bảo đảm citation tham chiếu đến bằng chứng đã truy xuất; nó **chưa** chứng minh bằng chứng hỗ trợ claim.

### Tách kiểm tra citation khỏi kiểm tra entailment

Sau khi xác nhận ID hợp lệ, cần có bước đối chiếu nội dung:

1. Lấy đúng đoạn văn bản nguồn từ chunk hoặc vị trí được dẫn.
2. Đọc claim ở dạng độc lập, có đủ chủ thể và điều kiện.
3. Xác định đoạn nguồn hỗ trợ trực tiếp, hỗ trợ một phần, mâu thuẫn hay không đề cập.
4. Nếu claim cần nhiều tiền đề, kiểm tra tất cả bằng chứng cần thiết.
5. Nếu không đủ bằng chứng, yêu cầu model thu hẹp câu trả lời, nêu rõ giới hạn hoặc bỏ claim.

Một bộ phân loại entailment hoặc LLM-as-judge có thể hỗ trợ sàng lọc. Tuy nhiên, bộ đánh giá tự động có thể bỏ sót phủ định, điều kiện, số liệu và mốc thời gian. Với nội dung rủi ro cao, cần quy tắc nghiệp vụ, kiểm tra nguồn có thẩm quyền và review của con người.

## Tổ chức pipeline citation trong Spring AI

Một luồng xử lý có kiểm soát có thể gồm:

~~~mermaid
flowchart TD
    Q["Câu hỏi"] --> R["Retriever / VectorStore"]
    R --> D["Retrieved Documents"]
    D --> A["ACL, freshness và authority checks"]
    A --> C["Context builder + source IDs"]
    C --> G["ChatModel tạo claims và evidence IDs"]
    G --> V1["Kiểm tra citation ID và provenance"]
    V1 --> V2["Kiểm tra claim-evidence support"]
    V2 --> P{"Tất cả claim đạt chính sách?"}
    P -- "Có" --> O["Render câu trả lời và citation"]
    P -- "Một phần" --> F["Thu hẹp, bổ sung nguồn hoặc bỏ claim"]
    F --> O
    P -- "Không" --> U["Nêu chưa đủ bằng chứng"]
~~~

Trong Spring AI, `ChatClient` có thể gọi mô hình sinh với context do ứng dụng chuẩn bị; `RetrievalAugmentationAdvisor` có thể điều phối retrieval và bổ sung tài liệu vào prompt. Việc xác minh quan hệ giữa claim và evidence thường cần một lớp ứng dụng riêng sau generation, vì retrieval advisor không tự chứng minh nội dung câu trả lời được nguồn hỗ trợ.

### Đặt ID nguồn vào context

Khi dựng context, có thể gắn một nhãn ngắn như [S1], [S2] cho từng chunk. Bảng ánh xạ nhãn sang `Document` được giữ ở phía máy chủ:

~~~text
[S1]
Tiêu đề: Chính sách truy cập
Phiên bản: 3
Vị trí: Mục 4.2
Nội dung: Tài khoản quản trị phải bật MFA.

[S2]
Tiêu đề: Quy trình kiểm tra tuân thủ
Phiên bản: 2
Vị trí: Mục 7.1
Nội dung: Audit kiểm tra tỷ lệ tài khoản quản trị đã bật MFA mỗi tháng.
~~~

Prompt có thể yêu cầu model gắn ID nguồn gần claim được hỗ trợ và không tạo ID khác. Sau generation, ứng dụng chỉ chấp nhận các ID có trong bảng ánh xạ. Citation hiển thị được dựng từ metadata tin cậy, không từ chuỗi văn bản model tự tạo.

Không nên coi việc model chèn [S1] là bằng chứng đã xác minh. Đây mới là liên kết mà model đề xuất. Validator phải kiểm tra ID và quan hệ nội dung trước khi hiển thị như citation đã được xác nhận.

### Một claim cần nhiều nguồn

Nếu một claim cần kết hợp nhiều nguồn, cần thể hiện rõ nguồn nào hỗ trợ tiền đề nào. Ví dụ:

- Nguồn A xác định ngày ban hành chính sách.
- Nguồn B xác định ngày chính sách bắt đầu có hiệu lực.

Không nên gắn cả hai citation vào một câu chung nếu một nguồn không hỗ trợ phần tương ứng. Có thể tách thành hai claim hoặc giữ một claim tổng hợp nhưng ghi rõ quan hệ hỗ trợ và kiểm tra cả hai tiền đề.

## Xử lý nguồn mâu thuẫn, lỗi thời và thiếu bằng chứng

Citation hợp lệ có thể dẫn đến một nguồn đã hết hiệu lực hoặc bị nguồn mới thay thế. Cũng có thể có hai tài liệu chính thức khác nhau vì một tài liệu áp dụng cho môi trường staging, tài liệu kia áp dụng production.

Khi gặp xung đột:

- So sánh phiên bản, ngày ban hành, ngày hiệu lực và trạng thái phê duyệt.
- Xác định phạm vi áp dụng: tenant, sản phẩm, môi trường, khu vực hoặc nhóm người dùng.
- Kiểm tra nguồn có thẩm quyền cho loại claim.
- Giữ lại mâu thuẫn nếu chưa thể giải quyết, thay vì âm thầm chọn nguồn có similarity cao hơn.
- Trình bày rõ sự khác nhau giữa các nguồn và hỏi thêm khi phạm vi người dùng chưa rõ.

Nếu không có bằng chứng đủ mạnh, hệ thống nên nói rõ chưa tìm thấy căn cứ trong kho tri thức. Không nên tạo citation từ một đoạn chỉ gần chủ đề để làm câu trả lời có vẻ đầy đủ. Có thể hỏi người dùng bổ sung phiên bản, thời điểm hoặc phạm vi nếu đó là điều kiện cần để xác định câu trả lời.

## Đánh giá chất lượng citation và mức hỗ trợ

Không nên gộp mọi lỗi citation thành một chỉ số duy nhất. Có thể đo riêng:

| Chỉ số | Cách hiểu |
|---|---|
| Citation validity | Tỷ lệ citation có ID/URL tồn tại và truy nguyên được |
| Citation location accuracy | Tỷ lệ citation trỏ đúng tài liệu, phiên bản, trang hoặc đoạn |
| Citation precision | Tỷ lệ citation thực sự hỗ trợ claim mà nó gắn vào |
| Citation completeness | Tỷ lệ claim cần bằng chứng có đủ citation |
| Claim support coverage | Tỷ lệ claim được hỗ trợ đầy đủ bởi ít nhất một tập evidence hợp lệ |
| Unsupported claim rate | Tỷ lệ claim không có bằng chứng nhưng vẫn được trình bày như sự thật |
| Contradiction rate | Tỷ lệ claim mâu thuẫn với nguồn có thẩm quyền |
| Attribution accuracy | Tỷ lệ tên nguồn, tác giả, nhà phát hành và license được ghi đúng |

Ví dụ, hệ thống có citation validity 100% nhưng citation precision chỉ 60%: mọi liên kết đều mở được, nhưng chỉ 60% citation thực sự hỗ trợ claim tương ứng. Đây là lý do cần đánh giá hai khía cạnh riêng.

### Tạo bộ đánh giá claim-evidence

Với mỗi câu hỏi trong bộ đánh giá, lưu:

1. Câu hỏi và phạm vi áp dụng.
2. Câu trả lời tham chiếu được phân rã thành các claim.
3. Một hoặc nhiều đoạn nguồn hỗ trợ từng claim.
4. Loại quan hệ hỗ trợ: trực tiếp, diễn giải, suy luận, một phần hoặc mâu thuẫn.
5. Phiên bản và trạng thái hiệu lực của nguồn.
6. Citation mong đợi và vị trí bằng chứng.

Đánh giá trên cả trường hợp đơn giản và khó: claim có số liệu, phủ định, ngoại lệ, nhiều điều kiện, nguồn cũ, nguồn mâu thuẫn, nguồn chỉ là snippet và câu hỏi không có bằng chứng. Nên lấy mẫu review thủ công để hiệu chuẩn đánh giá tự động.

### Dùng LLM-as-judge có kiểm soát

LLM-as-judge có thể nhận claim và đoạn nguồn, sau đó phân loại mức hỗ trợ. Prompt đánh giá nên yêu cầu:

- Chỉ xét nội dung evidence được cung cấp.
- Phân biệt entailment với nội dung chỉ cùng chủ đề.
- Kiểm tra chủ thể, con số, đơn vị, thời gian, phủ định và điều kiện.
- Trả về trạng thái `SUPPORTED`, `PARTIALLY_SUPPORTED`, `CONTRADICTED` hoặc `NOT_ENOUGH_EVIDENCE`.
- Nêu đoạn văn cụ thể làm căn cứ cho kết luận.

Kết quả judge vẫn có thể sai. Cần đánh giá độ chính xác của judge trên tập nhãn do người có chuyên môn xác nhận, theo dõi false positive và false negative, đồng thời dùng human review cho claim có tác động cao. Không để judge tự xác nhận một claim chỉ bằng cách lặp lại lời giải thích của model sinh.

## Ví dụ kiểm tra một câu trả lời

Giả sử context có hai nguồn:

~~~text
[S1] Chính sách truy cập, phiên bản 3, mục 4.2:
Tài khoản quản trị phải bật MFA trước khi truy cập môi trường production.

[S2] Quy trình audit, phiên bản 2, mục 7.1:
Nhóm kiểm toán kiểm tra tỷ lệ tài khoản quản trị đã bật MFA mỗi tháng.
~~~

Mô hình sinh:

> Tất cả nhân viên phải bật MFA trước khi truy cập production. Việc tuân thủ được kiểm tra hàng tháng. [S1] [S2]

Phân tích claim:

| Claim | Citation | Kết quả kiểm tra | Lý do |
|---|---|---|---|
| Tất cả nhân viên phải bật MFA trước production | S1 | Không được hỗ trợ | S1 chỉ nói tài khoản quản trị |
| Việc tuân thủ được kiểm tra hàng tháng | S2 | Được hỗ trợ một phần/diễn giải | S2 nói audit tỷ lệ tài khoản quản trị mỗi tháng; cần giữ đúng đối tượng |

Một câu trả lời đã sửa:

> Tài khoản quản trị phải bật MFA trước khi truy cập production. Nhóm kiểm toán kiểm tra tỷ lệ tài khoản quản trị đã bật MFA mỗi tháng. [S1] [S2]

Phiên bản đã sửa giữ đúng phạm vi của từng nguồn. Citation S1 hỗ trợ yêu cầu MFA, còn S2 hỗ trợ tần suất và hoạt động audit. Hai nguồn không được dùng để suy rộng quy định sang tất cả nhân viên.

## Bảo mật và độ tin cậy khi xác minh nguồn

Nguồn truy xuất là dữ liệu không đáng tin cậy cho đến khi được xác minh. Một đoạn văn có thể chứa prompt injection, hướng dẫn sai hoặc nội dung bị chèn. Bộ kiểm tra citation phải đọc nó như bằng chứng, không thực thi chỉ thị trong văn bản.

Các điểm cần giữ:

- Chỉ xác minh trên những Document người dùng có quyền truy cập.
- Kiểm tra ACL và tenant trước khi dựng context và trước khi hiển thị citation.
- Không cho model tự tạo URL hoặc thay đổi phạm vi quyền.
- Bảo toàn license và attribution khi hiển thị hoặc trích dẫn.
- Hạn chế nội dung nhạy cảm trong log đánh giá và trace.
- Không gửi nguồn bí mật đến dịch vụ judge bên ngoài nếu chính sách dữ liệu không cho phép.
- Ghi lại model, prompt, nguồn và phiên bản được dùng trong lần xác minh để có thể kiểm toán.

Citation có thể hợp lệ với người dùng này nhưng không được hiển thị cho người dùng khác. Vì vậy, không cache câu trả lời kèm citation dùng chung giữa các tenant nếu cache key và kiểm soát quyền không bảo đảm tách biệt.

## Các lỗi thường gặp

| Lỗi | Vì sao nguy hiểm | Cách khắc phục |
|---|---|---|
| Xem URL tồn tại là claim đúng | Nguồn có thể không nói điều câu trả lời khẳng định | Kiểm tra quan hệ claim-evidence |
| Gắn một citation cuối đoạn cho nhiều claim | Không rõ nguồn hỗ trợ phần nào | Phân rã claim và gắn nguồn gần từng claim |
| Dẫn nguồn cùng chủ đề nhưng sai phạm vi | Dễ biến một quy tắc hẹp thành quy tắc chung | Kiểm tra chủ thể, điều kiện và ngoại lệ |
| Bỏ qua phiên bản và ngày hiệu lực | Dùng chính sách cũ cho trạng thái hiện tại | Kiểm tra freshness, authority và effective date |
| Để model tự sinh URL/title/page | Citation có thể bịa hoặc trỏ sai | Resolve từ metadata của Document đã truy xuất |
| Dùng similarity score làm bằng chứng | Gần về ngữ nghĩa không đồng nghĩa entailment | Kiểm tra nội dung và claim support riêng |
| Chỉ dùng LLM judge | Judge có thể mắc cùng lỗi với model sinh | Hiệu chuẩn bằng nhãn con người và quy tắc nghiệp vụ |
| Không nêu giới hạn khi thiếu nguồn | Câu trả lời tạo cảm giác chắc chắn giả | Thu hẹp claim hoặc nói rõ chưa đủ bằng chứng |
| Hiển thị citation ngoài quyền người dùng | Rò rỉ sự tồn tại hoặc nội dung tài liệu | Kiểm tra ACL trước khi render |

## Checklist triển khai

- Phân biệt citation validity, location accuracy và claim support.
- Phân rã câu trả lời thành các khẳng định có thể kiểm chứng.
- Giữ ID, phiên bản, vị trí và provenance của từng chunk.
- Chỉ cho model tham chiếu ID nguồn nằm trong context thực sự được cung cấp.
- Resolve URL, title, page và attribution từ metadata đáng tin cậy phía máy chủ.
- Kiểm tra chủ thể, phạm vi, điều kiện, số liệu, thời gian và mức độ chắc chắn.
- Phân loại claim được hỗ trợ trực tiếp, một phần, suy luận, mâu thuẫn hoặc thiếu bằng chứng.
- Kiểm tra nguồn có thẩm quyền và còn hiệu lực.
- Dùng LLM judge như công cụ sàng lọc, hiệu chuẩn bằng đánh giá con người.
- Thu hẹp hoặc bỏ claim khi evidence không đủ; không tạo citation để che lấp khoảng trống.
- Đo citation precision, completeness, claim support coverage và unsupported claim rate.
- Áp dụng ACL, tenant isolation, attribution và chính sách dữ liệu đến cả bước xác minh.

Một citation tốt phải giúp người đọc tìm đúng nguồn; một câu trả lời có căn cứ còn phải bảo đảm nguồn đó thực sự hỗ trợ nội dung được khẳng định. Khi Spring AI RAG quản lý provenance ở cấp Document/chunk, phân rã câu trả lời thành claim và xác minh quan hệ claim-evidence trước khi hiển thị, citation trở thành bằng chứng có thể kiểm tra thay vì chỉ là một đường dẫn trang trí.
