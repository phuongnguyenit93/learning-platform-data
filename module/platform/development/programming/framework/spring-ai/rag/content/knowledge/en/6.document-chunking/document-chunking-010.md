# Đánh giá chia đoạn bằng câu hỏi kiểm chứng thay vì chỉ đếm token

Kích thước chunk cho biết một đoạn tài liệu dài bao nhiêu, nhưng không cho biết đoạn đó có giúp ứng dụng RAG trả lời đúng câu hỏi hay không. Một chunk nằm trong giới hạn token vẫn có thể cắt đôi định nghĩa, tách bảng khỏi chú thích, bỏ mất điều kiện của một quy trình hoặc gom nhiều chủ đề không liên quan vào cùng một vector. Vì vậy, chất lượng chia đoạn cần được đánh giá bằng những câu hỏi mà người dùng thực sự sẽ đặt ra và bằng chứng nguồn mà câu trả lời cần tìm thấy.

Trong Spring AI, pipeline thường biến đổi `Document` thành các chunk, tạo embedding và ghi chúng vào `VectorStore`. Có thể dùng `TokenTextSplitter` làm điểm bắt đầu, nhưng không nên chọn cấu hình chỉ vì kích thước chunk đạt một con số mục tiêu. Một chiến lược tốt phải giúp truy xuất được đầy đủ bằng chứng, giữ được ngữ cảnh cần thiết, hạn chế nội dung nhiễu và đáp ứng ngân sách độ trễ, token cùng chi phí.

## 1. Vì sao đếm token không đủ?

Đếm token là một kiểm tra kỹ thuật cần thiết: chunk phải nằm trong giới hạn embedding model và phải có thể đưa vào context của mô hình sinh. Nhưng hai chunk có cùng 500 token có thể có chất lượng rất khác nhau.

- Chunk A chứa trọn một quy tắc, điều kiện áp dụng và ví dụ minh họa. Người đọc có thể hiểu nội dung mà không cần đoạn trước hoặc sau.
- Chunk B bắt đầu giữa một bảng, thiếu tiêu đề cột và đơn vị đo; phần giải thích nằm ở chunk trước. Dù có cùng số token, chunk B khó được truy xuất và diễn giải chính xác.
- Chunk C gộp hai mục không liên quan. Truy vấn về một mục có thể kéo theo nội dung của mục còn lại, làm giảm độ chính xác và chiếm context.

Độ dài token nên được xem là **ràng buộc**, còn khả năng trả lời câu hỏi có bằng chứng là **tiêu chí chất lượng**. Phân bố độ dài vẫn cần theo dõi, chẳng hạn số chunk rỗng, số chunk vượt giới hạn, p50 và p95 token. Tuy nhiên, các số liệu đó chỉ mô tả hình dạng dữ liệu, chưa chứng minh retrieval tốt.

## 2. Xây dựng bộ câu hỏi kiểm chứng

Một bộ đánh giá hữu ích bắt đầu từ câu hỏi, không bắt đầu từ một kích thước chunk. Với mỗi câu hỏi, người xây dựng bộ dữ liệu cần ghi rõ câu trả lời mong đợi gồm những ý nào và tài liệu gốc nào chứa bằng chứng. Bằng chứng nên được đánh dấu bằng định danh nguồn và vị trí ổn định như section, số trang hoặc khoảng dòng.

Một bản ghi kiểm chứng có thể chứa:

| Trường | Ý nghĩa |
|---|---|
| `case_id` | Định danh duy nhất của câu hỏi đánh giá |
| `question` | Câu hỏi theo cách người dùng có thể hỏi |
| `answerable` | Tài liệu có đủ bằng chứng để trả lời hay không |
| `expected_facts` | Các sự kiện hoặc ý bắt buộc có trong câu trả lời |
| `evidence_spans` | Các đoạn nguồn cần được truy xuất để chứng minh câu trả lời |
| `source_version` | Phiên bản tài liệu dùng để tạo nhãn đánh giá |
| `question_type` | Loại câu hỏi như tra cứu, tổng hợp, nhiều bước hoặc không có đáp án |
| `risk_level` | Mức độ ảnh hưởng nếu trả lời sai |

Không nên chỉ lưu một câu trả lời mẫu dài. Hai cách diễn đạt khác nhau có thể đều đúng, trong khi các ý bắt buộc và bằng chứng cần có thường ổn định hơn. `expected_facts` giúp đánh giá tính đầy đủ; `evidence_spans` giúp xác định retrieval đã lấy được nguồn cần thiết hay chưa.

### Các nhóm câu hỏi cần có

| Nhóm | Ví dụ | Lỗi chia đoạn cần phát hiện |
|---|---|---|
| Tra cứu một sự kiện | “Timeout của lời gọi embedding là bao lâu?” | Giá trị bị tách khỏi tên cấu hình hoặc đơn vị |
| Diễn đạt lại | “Khi dịch vụ embedding phản hồi chậm, hệ thống chờ tối đa bao nhiêu?” | Chunk chỉ khớp từ khóa, không giữ ngữ cảnh ngữ nghĩa |
| Định danh chính xác | “Method nào gọi `similaritySearch`?” | Mã nguồn bị cắt khỏi tên class hoặc method |
| Điều kiện và ngoại lệ | “Khi nào cần từ chối xử lý tài liệu?” | Điều kiện nằm ở đoạn khác với quy tắc chính |
| Nhiều bước hoặc nhiều nguồn | “Muốn đổi embedding model mà giữ dữ liệu cũ cần làm gì?” | Bằng chứng nằm ở nhiều section nhưng chỉ một section được lấy |
| Qua ranh giới chunk | “Quy tắc này áp dụng cho loại yêu cầu nào và ngoại lệ là gì?” | Một ý bị chia đôi giữa hai chunk mà không có liên kết |
| Bảng, code hoặc hình ảnh | “Cột nào mô tả đơn vị của ngưỡng?” | Mất tiêu đề bảng, nhãn ngôn ngữ hoặc mô tả ảnh |
| Không có đáp án | “Tài liệu quy định mật khẩu mặc định production là gì?” khi nguồn không nói | Mô hình bịa câu trả lời từ đoạn gần nghĩa |
| Phiên bản hoặc thời điểm | “Cấu hình nào đang có hiệu lực ở phiên bản mới nhất?” | Chunk của phiên bản cũ vẫn được truy xuất |

Nên có cả câu hỏi đơn giản lẫn câu hỏi khó. Câu hỏi khó thường giúp phân biệt các chiến lược chia đoạn: chúng đòi hỏi giữ quan hệ giữa định nghĩa và điều kiện, giữa bảng và chú thích, giữa code và giải thích, hoặc giữa nhiều đoạn bằng chứng.

## 3. Đánh dấu bằng chứng trong tài liệu gốc

Nhãn đánh giá nên trỏ đến đoạn nguồn gốc, không trỏ cố định đến `chunk_id` của một cấu hình chia đoạn. Khi thử một chiến lược mới, ranh giới và ID chunk sẽ thay đổi; nếu nhãn cũng phụ thuộc chunk cũ thì không thể so sánh công bằng.

Ví dụ, câu hỏi “Timeout của embedding là bao lâu?” có thể có bằng chứng tại một hàng của bảng và chú thích đơn vị ở ngay phía trên bảng. Ta đánh dấu hai span nguồn:

```text
source_id: model-operations-guide
source_version: commit-8c21f4a
evidence_spans:
  - section: Kết nối model provider
    lines: 40-40
    fact: Đơn vị timeout được tính bằng giây
  - section: Kết nối model provider
    lines: 46-46
    fact: Timeout của embedding là 10 giây
```

Một chunk được coi là bao phủ bằng chứng khi metadata hoặc nội dung của nó chứa đúng phần nguồn cần thiết. Có thể dùng `source_id`, `source_version`, `start_line`, `end_line`, `section_id` hoặc tọa độ trang/vùng để xác định phạm vi. Nếu parser không cung cấp số dòng, dùng định danh section hoặc offset ký tự ổn định theo phiên bản nguồn.

Với câu hỏi nhiều bước, đánh dấu từng span bắt buộc. Ví dụ câu hỏi về thay đổi embedding model có thể cần một đoạn nói về tương thích số chiều và một đoạn nói về việc lập chỉ mục lại dữ liệu. Chỉ lấy được một trong hai đoạn thì retrieval chưa đáp ứng câu hỏi, dù chunk đó có điểm tương đồng cao.

## 4. Đánh giá chất lượng retrieval

Sau khi lập chỉ mục theo một cấu hình chunking, chạy từng câu hỏi qua cùng một cấu hình truy xuất và so sánh kết quả với các span bằng chứng đã gắn nhãn.

Các chỉ số thường dùng:

| Chỉ số | Cách hiểu | Điều nó cho biết |
|---|---|---|
| Evidence Recall@k | Tỷ lệ bằng chứng bắt buộc được bao phủ bởi k kết quả đầu | Hệ thống có tìm đủ thông tin cần thiết không? |
| Precision@k | Tỷ lệ kết quả đầu k được đánh giá là liên quan | Kết quả có tập trung vào nội dung hữu ích không? |
| MRR | Nghịch đảo thứ hạng của kết quả liên quan đầu tiên, lấy trung bình trên các câu hỏi | Bằng chứng đầu tiên xuất hiện sớm đến đâu? |
| nDCG@k | Chất lượng thứ hạng có xét mức độ liên quan khác nhau | Kết quả quan trọng có được xếp cao không? |
| Context coverage | Tỷ lệ bằng chứng còn lại sau khi chọn và cắt context theo ngân sách token | Mô hình thực sự nhận được bao nhiêu bằng chứng? |
| Redundancy | Mức trùng lặp nội dung giữa các chunk được lấy | Bao nhiêu context bị lãng phí cho nội dung lặp? |

Với câu hỏi cần nhiều span, Evidence Recall nên tính theo các đơn vị bằng chứng hoặc trọng số đã định trước. Nếu hai chunk cùng chứa một span do overlap, span đó chỉ được tính một lần; nếu không, overlap lớn có thể làm điểm recall có vẻ cao hơn thực tế. Precision cũng nên xem xét nội dung trùng lặp để tránh thưởng cho nhiều chunk gần như giống nhau.

Một cách tính đơn giản cho Evidence Recall@k là:

\[
\operatorname{EvidenceRecall@k}(q) =
\frac{\text{số đơn vị bằng chứng bắt buộc được bao phủ}}{\text{tổng số đơn vị bằng chứng bắt buộc}}
\]

Với câu hỏi có nhiều span, chỉ số này bằng 1 khi tất cả bằng chứng bắt buộc được bao phủ. Với câu hỏi không có đáp án, không áp dụng công thức recall theo span; thay vào đó đánh giá hệ thống có nhận biết thiếu bằng chứng và từ chối trả lời phù hợp hay không.

### Đo cả context sau khi cắt

Retrieval có thể trả về đủ bằng chứng nhưng bước dựng prompt lại loại mất một phần do giới hạn token. Vì vậy, cần đo riêng kết quả tìm kiếm và context cuối cùng được gửi đến mô hình. Một chunk ở vị trí thứ sáu có thể chứa bằng chứng quan trọng, nhưng nếu context chỉ lấy ba chunk đầu thì bằng chứng đó không thực sự tham gia sinh câu trả lời.

Hãy ghi nhận các thông tin: ID chunk được truy xuất, thứ hạng, điểm tương đồng nếu provider cung cấp, số token, chunk nào được đưa vào prompt và span nào còn hiện diện sau khi cắt. Điều này giúp phân biệt lỗi chia đoạn, lỗi xếp hạng và lỗi dựng context.

## 5. Đánh giá câu trả lời và dẫn nguồn

Sau khi kiểm tra retrieval, chạy một tập câu hỏi qua bước sinh câu trả lời. Đánh giá ít nhất bốn khía cạnh:

- **Đúng sự kiện:** các giá trị, tên, điều kiện và quan hệ có khớp nguồn không?
- **Đầy đủ:** câu trả lời có bao gồm mọi ý bắt buộc đã gắn nhãn không?
- **Có căn cứ:** mỗi khẳng định quan trọng có được hỗ trợ bởi chunk đã truy xuất không?
- **Dẫn nguồn chính xác:** nguồn trích dẫn có chứa bằng chứng cho khẳng định đi kèm không?

Với câu hỏi không có đáp án, kiểm tra mô hình có nói rõ tài liệu không cung cấp thông tin hay không. Một câu trả lời nghe hợp lý nhưng không có span bằng chứng không được tính là thành công. Với câu hỏi rủi ro cao, nên có người đánh giá mẫu đầu ra và kiểm tra thủ công nguồn trích dẫn; mô hình chấm điểm tự động chỉ nên là tín hiệu bổ sung.

Không dùng riêng điểm chất lượng câu trả lời để kết luận chunking tốt hay kém. Chat model có thể suy luận từ kiến thức sẵn có và trả lời đúng dù retrieval thiếu bằng chứng; ngược lại, retrieval có thể lấy đủ nguồn nhưng prompt hoặc model lại diễn giải sai. Đo retrieval và answer quality riêng giúp tìm đúng công đoạn cần cải thiện.

## 6. So sánh các chiến lược chia đoạn

Hãy chọn một tập tài liệu đại diện, sau đó thử một số chiến lược khác nhau trên cùng dữ liệu:

| Chiến lược | Điểm mạnh | Rủi ro cần kiểm chứng bằng câu hỏi |
|---|---|---|
| Kích thước token cố định | Dễ cấu hình, giới hạn độ dài rõ | Có thể cắt giữa câu, bảng hoặc điều kiện |
| Theo câu/đoạn văn | Giữ cấu trúc câu và đoạn | Đoạn quá dài hoặc quá ngắn; thiếu quan hệ giữa các đoạn |
| Theo heading/section | Giữ chủ đề và cấu trúc tài liệu | Section quá lớn phải chia tiếp; heading không rõ có thể gom sai |
| Theo ngữ nghĩa | Tìm ranh giới chủ đề dựa trên nội dung | Phụ thuộc embedding hoặc mô hình phân đoạn, có thể tốn chi phí và không ổn định |
| Đệ quy theo cấu trúc rồi giới hạn token | Ưu tiên ranh giới tự nhiên, vẫn kiểm soát kích thước | Cần cấu hình thứ tự ưu tiên và xử lý block đặc biệt |
| Parent-child | Tìm bằng đoạn nhỏ rồi lấy ngữ cảnh cha rộng hơn | Cần quản lý quan hệ và chi phí lấy thêm nội dung |

Không cần thử mọi chiến lược trên mọi tài liệu. Chọn các loại nguồn và câu hỏi có khả năng bộc lộ điểm yếu của từng cách. Ví dụ, tài liệu quy trình có nhiều điều kiện nên được kiểm tra bằng câu hỏi về ngoại lệ; tài liệu API cần câu hỏi về symbol và tham số; tài liệu nhiều bảng cần câu hỏi đòi hỏi cả tên cột và đơn vị.

## 7. Thực hiện thí nghiệm công bằng

Khi so sánh hai cấu hình chunking, cần giữ các yếu tố khác ổn định để kết quả phản ánh đúng tác động của ranh giới chunk.

1. Chốt tập tài liệu, phiên bản nguồn và bộ câu hỏi đánh giá.
2. Tạo chunk bằng từng chiến lược; lưu metadata định vị span nguồn.
3. Lập chỉ mục mỗi cấu hình trong một collection hoặc môi trường thử nghiệm riêng.
4. Dùng cùng embedding model, cùng cấu hình vector distance, filter quyền, `topK` và cách xếp hạng.
5. Dùng cùng ngân sách context và quy tắc loại trùng khi dựng prompt.
6. Chạy retrieval, tính metric, lưu kết quả theo `case_id` và cấu hình.
7. Chạy đánh giá câu trả lời trên cùng model, prompt và tham số sinh cho các cấu hình được chọn.
8. Lặp lại nếu dịch vụ có tính ngẫu nhiên hoặc tải biến động; báo cáo độ phân tán thay vì chỉ lấy một lần chạy.

Không dùng cùng một tập câu hỏi để liên tục tinh chỉnh rồi báo cáo nó như kết quả cuối. Nên tách tập phát triển để điều chỉnh và tập kiểm thử giữ lại để ước lượng chất lượng trên câu hỏi chưa dùng trong quá trình tinh chỉnh. Khi corpus thay đổi, cần tạo lại nhãn hoặc xác nhận span nguồn vẫn hợp lệ.

## 8. Ví dụ đánh giá với Spring AI

Có thể dùng `DocumentTransformer` để tạo chunk, `VectorStore` để lập chỉ mục và `SearchRequest` để truy vấn. Ví dụ dưới đây minh họa cách tổ chức một trường hợp đánh giá; các hàm kiểm tra span là logic do ứng dụng xây dựng dựa trên metadata mà pipeline đã gắn.

```java
record EvidenceSpan(
    String sourceId,
    String sourceVersion,
    int startLine,
    int endLine,
    String factId
) {}

record ChunkingCase(
    String caseId,
    String question,
    List<EvidenceSpan> requiredEvidence,
    List<String> expectedFacts,
    boolean answerable
) {}
```

Khi tạo chunk, nên giữ metadata nguồn và phạm vi dòng:

```java
Map<String, Object> metadata = Map.of(
    "source_id", sourceId,
    "source_version", sourceVersion,
    "start_line", startLine,
    "end_line", endLine,
    "chunk_id", chunkId
);
```

Không phải splitter tổng quát nào cũng tự sinh `start_line` và `end_line`. Nếu cần đánh giá theo span, ứng dụng phải giữ thông tin offset hoặc vị trí từ parser trước khi chia đoạn và gắn nó vào metadata của từng chunk.

Một vòng truy vấn minh họa:

```java
int topK = 5;

for (ChunkingCase testCase : evaluationCases) {
    List<Document> retrieved = vectorStore.similaritySearch(
        SearchRequest.builder()
            .query(testCase.question())
            .topK(topK)
            .build()
    );

    double evidenceRecall = calculateEvidenceRecall(
        testCase.requiredEvidence(), retrieved
    );

    recordRetrievalResult(
        testCase.caseId(), retrieved, evidenceRecall
    );
}
```

`calculateEvidenceRecall` cần so sánh `source_id`, `source_version` và khoảng dòng của mỗi chunk với các span bắt buộc, sau đó hợp nhất các vùng trùng lặp trước khi tính tỷ lệ. `recordRetrievalResult` lưu thứ hạng, metadata, số token và metric để có thể so sánh các lần chạy. Đây là khung điều phối minh họa; cần triển khai hai hàm theo schema metadata và phiên bản Spring AI của ứng dụng.

Mỗi cấu hình chunking nên được lập chỉ mục riêng để tránh kết quả của lần thử trước lẫn vào lần thử sau. Có thể tạo collection thử nghiệm riêng, database riêng hoặc namespace mà vector store hỗ trợ. Cần làm sạch dữ liệu thử nghiệm theo cơ chế của implementation đang dùng sau khi đã lưu kết quả đánh giá.

## 9. Đọc kết quả và chọn cấu hình

Không nên chọn cấu hình chỉ vì một metric tăng. Một số tình huống thường gặp:

| Kết quả quan sát | Diễn giải có thể | Hướng điều chỉnh |
|---|---|---|
| Recall@k thấp, chunk rất ngắn | Bằng chứng bị phân mảnh hoặc thiếu heading context | Gom các đoạn liên quan, thêm breadcrumb hoặc dùng parent-child |
| Recall@k thấp, chunk rất dài | Một chunk chứa nhiều chủ đề nên embedding khó đại diện | Chia theo section hoặc ranh giới ngữ nghĩa |
| Recall cao nhưng precision thấp | Kết quả chứa nhiều nội dung không liên quan | Giảm trộn chủ đề, khử trùng lặp hoặc cải thiện cấu trúc metadata |
| Retrieval tốt nhưng context coverage thấp | Bằng chứng bị loại khi dựng prompt | Điều chỉnh ngân sách context, thứ tự và quy tắc chọn chunk |
| Trả lời thiếu điều kiện dù đã tìm đúng mục | Điều kiện nằm ở chunk khác hoặc bị bỏ khi cắt context | Liên kết đoạn quy tắc với ngoại lệ, lấy thêm chunk lân cận |
| Câu trả lời có vẻ đúng nhưng dẫn nguồn sai | Chunk được lấy không chứa bằng chứng cho khẳng định | Đánh giá citation correctness và yêu cầu nguồn theo từng ý |
| Nhiều chunk trùng lặp | Overlap quá lớn hoặc truy xuất nhiều đoạn liền kề | Giảm overlap, gộp vùng liền kề hoặc giới hạn chunk mỗi nguồn |
| Câu hỏi không có đáp án vẫn được trả lời | Thiếu kiểm thử abstention hoặc ngưỡng bằng chứng | Bổ sung câu hỏi không đáp án và quy tắc từ chối phù hợp |

Hãy xem kết quả theo nhóm câu hỏi và loại tài liệu, không chỉ điểm trung bình toàn bộ. Một cấu hình có thể rất tốt với văn xuôi nhưng kém với code hoặc bảng. Các câu hỏi rủi ro cao cần được ưu tiên khi đặt tiêu chí chấp nhận. Ngưỡng đạt phải dựa trên yêu cầu sản phẩm và dữ liệu thực tế; không có một giá trị Recall@k hoặc chunk size đúng cho mọi hệ thống.

## 10. Cân bằng chất lượng, độ trễ và chi phí

Chunk nhỏ thường tạo nhiều vector hơn, tăng số lần embedding, dung lượng index và khả năng nhiều chunk tương tự cùng xuất hiện trong kết quả. Chunk lớn giảm số vector nhưng có thể làm embedding kém tập trung và khiến prompt chứa nhiều nội dung không cần thiết. Overlap có thể cứu ngữ cảnh ở ranh giới, nhưng overlap quá lớn làm tăng chi phí và độ trùng lặp.

Vì vậy, bảng kết quả thí nghiệm nên kết hợp:

- Chất lượng retrieval: Evidence Recall@k, Precision@k, MRR/nDCG và context coverage.
- Chất lượng câu trả lời: đúng sự kiện, đủ ý, groundedness, citation correctness và khả năng từ chối khi thiếu bằng chứng.
- Hiệu quả: số chunk trên mỗi tài liệu, token trung bình/p95, dung lượng vector store và chi phí embedding.
- Vận hành: độ trễ nạp, độ trễ truy vấn, thời gian dựng context và mức tài nguyên.

Chọn cấu hình đáp ứng các yêu cầu chất lượng quan trọng với chi phí và độ trễ chấp nhận được. Nếu hai cấu hình có chất lượng tương đương, ưu tiên cấu hình dễ vận hành và cập nhật hơn. Nếu một cấu hình tăng recall nhưng làm context quá dài, thử parent-child hoặc truy xuất theo section để lấy bằng chứng nhỏ trước rồi bổ sung ngữ cảnh cần thiết.

## 11. Quy trình đưa đánh giá vào vòng đời RAG

Bộ câu hỏi kiểm chứng nên được giữ như một phần của tài sản chất lượng sản phẩm. Khi thay đổi parser, chunker, embedding model, vector store, `topK`, reranker hoặc cách dựng prompt, chạy lại cùng bộ câu hỏi và so sánh với kết quả chuẩn. Lưu phiên bản corpus, cấu hình chunking, embedding model, ngày đánh giá và metric để có thể tái hiện kết quả.

Với dữ liệu thường xuyên cập nhật, bổ sung câu hỏi mới khi xuất hiện loại tài liệu hoặc nhu cầu sử dụng mới. Rà soát lại các câu hỏi có bằng chứng đã bị thay đổi, di chuyển hoặc thu hồi. Có thể theo dõi một tập nhỏ câu hỏi quan trọng như smoke test sau mỗi lần nạp dữ liệu để phát hiện lỗi mất bằng chứng sớm.

Một chiến lược chia đoạn chỉ được xem là phù hợp khi các câu hỏi đại diện tìm thấy đủ bằng chứng, các chunk giữ được ý nghĩa cần thiết, câu trả lời dẫn đúng nguồn và pipeline đáp ứng giới hạn vận hành. Token count giúp bảo vệ giới hạn kỹ thuật; câu hỏi kiểm chứng cho biết cách chia đoạn có phục vụ mục tiêu RAG hay không.
