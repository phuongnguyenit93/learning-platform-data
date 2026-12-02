# Vượt cửa sổ ngữ cảnh hoặc mất bằng chứng khi cắt token

Một ứng dụng RAG có thể truy xuất được tài liệu đúng nhưng vẫn trả lời thiếu, sai hoặc không có citation vì prompt cuối vượt giới hạn context window. Khi đó, ứng dụng, framework hoặc provider có thể từ chối request, tự cắt một phần đầu vào, hoặc dành quá ít token cho câu trả lời. Một lỗi khó nhận ra hơn là prompt vẫn được chấp nhận nhưng phần bằng chứng quan trọng đã bị loại trong bước chọn context hoặc nằm ở vị trí mô hình khó sử dụng.

Trong module **SPRING_AI_RAG**, việc xử lý context window cần được xem là một vấn đề về ngân sách và bảo toàn bằng chứng. Ứng dụng phải tính token cho toàn bộ request, dành chỗ cho output, chọn context theo mức độ hỗ trợ câu hỏi, giữ quan hệ giữa claim và nguồn, rồi kiểm tra lại prompt cuối trước khi gọi model. Khi phát hiện thiếu bằng chứng, hệ thống cần xác định đó là lỗi truy xuất, lỗi cắt context hay giới hạn của model để chọn cách khắc phục phù hợp.

Bài học này trình bày dấu hiệu và nguyên nhân của context overflow, cách chẩn đoán token truncation, thiết kế context budget, lựa chọn evidence-aware, tích hợp với Spring AI, theo dõi token usage và kiểm thử các tình huống biên.

## 1. Cửa sổ ngữ cảnh giới hạn điều gì?

Context window là lượng token tối đa mà một lần gọi model có thể xử lý theo giới hạn của model và cách triển khai provider. Trong nhiều API, tổng input và output cùng tiêu thụ ngân sách của cửa sổ này. Một số provider có cách tính riêng cho message, tool schema, hình ảnh hoặc nội dung đa phương thức; cần kiểm tra contract của model đang dùng.

Một request RAG thường gồm nhiều phần:

- System instruction và policy.
- Câu hỏi hiện tại.
- Lịch sử hội thoại hoặc summary.
- Các truy vấn đã contextualize nếu được đưa vào prompt.
- Tài liệu truy xuất và metadata nguồn.
- Hướng dẫn citation hoặc định dạng JSON.
- Tool definitions hoặc schema đầu ra có cấu trúc.
- Token dự phòng để model sinh câu trả lời.

Do đó, giới hạn context không đồng nghĩa với số token tối đa dành cho tài liệu. Nếu model có giới hạn 16.000 token, ứng dụng không thể mặc định đưa 16.000 token tài liệu vào prompt rồi yêu cầu model viết câu trả lời dài.

Có thể mô hình hóa ngân sách:

\[
T_{request} = T_{input} + T_{reserved\_output}
\]

Trong đó:

\[
T_{input} =
T_{system} + T_{question} + T_{history} +
T_{context} + T_{format} + T_{tools} + T_{overhead}
\]

Để an toàn:

\[
T_{request} \leq T_{model\_limit} - T_{safety\_margin}
\]

Các thành phần không phải lúc nào cũng được provider tính giống nhau. Vì vậy, đây là mô hình ngân sách ở cấp ứng dụng; con số cuối cùng cần được đối chiếu với tokenizer và usage metadata của provider.

## 2. Phân biệt context overflow, truncation và mất bằng chứng

Ba hiện tượng này có liên quan nhưng cần chẩn đoán riêng.

| Hiện tượng | Dấu hiệu | Ý nghĩa |
|---|---|---|
| Context overflow | Request bị từ chối vì vượt giới hạn | Payload vượt giới hạn cứng hoặc giới hạn được cấu hình |
| Input truncation | Request được chấp nhận nhưng một phần prompt không đến model | Một lớp trung gian hoặc ứng dụng đã cắt input |
| Evidence loss | Prompt không chứa đủ đoạn hỗ trợ câu trả lời | Selector, chunking, ranking hoặc truncation đã loại bằng chứng |
| Output truncation | Câu trả lời dừng giữa câu hoặc JSON không hoàn chỉnh | Output reservation hoặc max output quá thấp |
| Context dilution | Bằng chứng có trong prompt nhưng bị chìm trong nhiều nội dung ít liên quan | Context quá rộng hoặc sắp xếp kém |
| Position-related loss | Model bỏ qua thông tin nằm giữa một context dài | Khả năng sử dụng context phụ thuộc vị trí và nội dung |

Một request không báo lỗi vẫn có thể mất bằng chứng. Ví dụ, ứng dụng chủ động cắt chuỗi để vừa giới hạn token nhưng cắt mất đoạn chứa ngoại lệ. Đây là lỗi logic của context assembly, không phải lỗi kết nối model.

Cũng cần phân biệt model không sử dụng bằng chứng với bằng chứng không được đưa vào prompt. Muốn biết trường hợp nào xảy ra, phải lưu lại danh sách evidence được chọn và thống kê token trước khi gọi model.

## 3. Dấu hiệu nhận biết trong câu trả lời và log

Các dấu hiệu thường gặp:

- Câu trả lời đúng chủ đề nhưng bỏ qua một điều kiện hoặc ngoại lệ.
- Mô hình trích dẫn một nguồn nhưng không nhắc đến đoạn có giới hạn áp dụng.
- Câu trả lời chỉ dùng các tài liệu ở đầu danh sách.
- Citation ID được tạo ở retrieval nhưng không xuất hiện trong prompt cuối.
- JSON hoặc câu trả lời dài bị dừng giữa chừng.
- Provider trả lỗi context length, maximum input tokens hoặc invalid request.
- Token usage thấp bất thường so với lượng context dự kiến.
- Số Document truy xuất cao nhưng số Document được đưa vào prompt rất thấp.
- Context selector trả kết quả rỗng sau khi áp dụng budget.
- Cùng một câu hỏi cho kết quả khác nhau khi thay đổi thứ tự các đoạn.

Không kết luận context overflow chỉ từ câu trả lời ngắn. Câu trả lời có thể ngắn vì model đã trả lời đủ, vì prompt yêu cầu ngắn hoặc vì retrieval chỉ tìm được một nguồn. Cần kết hợp provider error, token estimate, request metadata, context manifest và output finish reason nếu provider cung cấp.

## 4. Chẩn đoán theo từng lớp pipeline

Hãy lần theo dữ liệu từ retrieval tới lời gọi model:

~~~text
Câu hỏi
   |
   v
Retriever trả candidate Documents
   |
   v
Filter / dedup / rerank
   |
   v
Context selector theo token budget
   |
   v
Prompt composer ghép system + history + context
   |
   v
Ước lượng token prompt cuối
   |
   v
ChatClient / provider
   |
   v
Generation response + usage metadata
~~~

Ở mỗi bước cần lưu số lượng và định danh:

| Điểm kiểm tra | Dữ liệu cần quan sát |
|---|---|
| Sau retrieval | Candidate count, document/chunk ID, score |
| Sau ACL filter | Số item còn lại, lý do loại ở dạng mã |
| Sau dedup/rerank | Số item duy nhất, thứ hạng và nguồn |
| Sau context selection | Evidence ID được giữ và token estimate |
| Sau prompt composition | Token của từng message và tổng input estimate |
| Sau provider call | Input/output usage, finish reason, lỗi |
| Sau generation | Claim coverage và citation validation |

Nếu candidate set có bằng chứng nhưng context selection loại bỏ nó, vấn đề nằm ở budget hoặc selection. Nếu candidate set chưa có bằng chứng, cần xử lý retrieval. Nếu prompt có bằng chứng nhưng model vẫn bỏ qua, cần kiểm tra cấu trúc prompt, thứ tự, độ dài, độ rõ ràng và khả năng suy luận của model.

## 5. Nguyên nhân thường gặp

Context overflow và evidence loss thường xuất phát từ một hoặc nhiều nguyên nhân:

- Lấy top K cố định mà không ước lượng độ dài token.
- Chỉ tính token của tài liệu, bỏ qua system prompt, history và tool schema.
- Dùng tokenizer hoặc hệ số ước lượng không phù hợp model.
- Lịch sử hội thoại tăng không giới hạn.
- Chunk quá lớn hoặc overlap quá cao.
- Nhiều chunk trùng nội dung cùng được đưa vào context.
- Query expansion tạo nhiều nhánh retrieval nhưng không có giới hạn tổng.
- Reranker xếp hạng toàn cục khiến một yêu cầu bằng chứng bị bỏ trống.
- Truncation theo ký tự hoặc cắt phần cuối danh sách.
- Prompt template thêm nội dung lặp qua nhiều advisor.
- Dùng max output quá lớn, làm giảm ngân sách input.
- Đưa cả metadata, debug trace hoặc source text không cần thiết vào prompt.
- Thay model nhưng giữ nguyên budget của model cũ.

Cần xác định nguyên nhân gốc trước khi tăng context window hoặc giảm top K. Tăng giới hạn có thể làm request đắt hơn và chậm hơn nhưng không khắc phục được việc chọn sai bằng chứng.

## 6. Tính token cho toàn bộ prompt

Ngân sách phải được tính sau khi đã biết tất cả thành phần sẽ gửi tới model. Cách làm thực tế là chia ngân sách thành phần cố định và phần có thể co giãn.

\[
T_{context\_budget} =
T_{model\_limit} - T_{output} -
T_{fixed\_input} - T_{margin}
\]

Trong đó fixed input gồm system instruction, câu hỏi, history được giữ, định dạng đầu ra và tool schema. Context budget là phần còn lại dành cho tài liệu.

Ví dụ minh họa:

| Thành phần | Token dự kiến |
|---|---:|
| Giới hạn model | 16.000 |
| Dự phòng output | 2.000 |
| System và policy | 900 |
| Câu hỏi hiện tại | 150 |
| History | 1.400 |
| Format và tool schema | 350 |
| Safety margin | 500 |
| Ngân sách context còn lại | 10.700 |

Các giá trị chỉ nhằm minh họa cách tính. Không dùng một con số cố định cho mọi model hoặc mọi request. Prompt có thể thay đổi theo ngôn ngữ, lịch sử, số tool và cấu trúc đầu ra.

Nếu ngân sách context âm hoặc bằng zero, không nên cố chọn một đoạn tài liệu bằng cách ép budget về một giá trị âm. Hãy rút gọn history theo policy, chọn prompt template gọn hơn hoặc trả trạng thái budget exceeded.

## 7. Chọn tokenizer và ước lượng có sai số

Tokenization phụ thuộc model và provider. Đếm ký tự, số từ hoặc dùng tỷ lệ cố định như “4 ký tự bằng 1 token” chỉ là ước lượng thô và dễ sai với tiếng Việt, mã nguồn, JSON, URL, bảng và nội dung đa phương thức.

Nên phân biệt:

- **Token estimate:** số token ước lượng trước request để lập ngân sách.
- **Provider usage:** số token input/output provider báo sau request.
- **Model limit:** giới hạn thực tế của model/API.
- **Application limit:** giới hạn thấp hơn do ứng dụng đặt để kiểm soát chi phí và latency.

Ưu tiên tokenizer tương ứng model nếu có thể dùng. Nếu provider không cung cấp tokenizer phù hợp, tạo abstraction riêng và hiệu chỉnh bằng dữ liệu usage thực tế. Safety margin phải đủ để hấp thụ sai số ước lượng và overhead.

Không nên dùng usage của một model để hiệu chỉnh trực tiếp cho model khác chỉ vì chúng có cùng context window danh nghĩa. Cách tokenize và cách tính overhead có thể khác.

## 8. Đo token theo message thay vì chỉ nối chuỗi

Chat request thường có cấu trúc message với role, content và metadata. Một số provider tính thêm overhead cho mỗi message, tool definition hoặc structured output. Vì vậy, đếm token trên một chuỗi đã nối có thể thấp hơn payload thực tế.

Một abstraction ứng dụng có thể là:

~~~java
public interface PromptTokenEstimator {
    int estimate(List<Message> messages, PromptOptions options);
}

public record PromptOptions(
    String modelId,
    int reservedOutputTokens,
    int safetyMarginTokens
) {}
~~~

PromptTokenEstimator và PromptOptions là contract do ứng dụng định nghĩa. Implementation cần biết model/provider và cách biểu diễn message tương ứng. Không giả định số token của nội dung text bằng tổng token của request wire format.

Khi dùng tool calling hoặc output schema, cần đưa các định nghĩa đó vào phép ước lượng nếu provider tính chúng vào context. Nếu estimator không hỗ trợ một loại payload, hãy dành margin bổ sung hoặc từ chối request có cấu trúc chưa được kiểm soát.

## 9. Đặt ngân sách trước khi chọn context

Không nên truy xuất top K lớn rồi cắt chuỗi sau cùng. Nên tính ngân sách trước khi chọn context để selector có thể tối ưu tập evidence ngay từ đầu.

Quy trình:

1. Xây dựng phần prompt cố định.
2. Ước lượng token của system, câu hỏi, history và format.
3. Trừ output reservation và safety margin.
4. Nhận context budget.
5. Chọn các evidence item trong budget.
6. Ghép prompt cuối và ước lượng lại.
7. Nếu vượt, điều chỉnh selection theo policy và thử lại có giới hạn.

Việc ước lượng lại ở bước 6 rất quan trọng vì citation label, separator, tiêu đề nguồn và format có thể làm tăng token. Không được coi tổng token của các chunk là tổng token chính xác của prompt cuối.

## 10. Dùng evidence-aware selection thay cho cắt tùy tiện

Selector nên tối ưu khả năng trả lời câu hỏi trong ngân sách, thay vì chỉ giữ các đoạn có điểm similarity cao nhất.

Mỗi câu hỏi có thể được phân rã thành các yêu cầu bằng chứng (evidence requirements). Ví dụ:

| Requirement | Nội dung cần hỗ trợ |
|---|---|
| R1 | Điều kiện áp dụng |
| R2 | Ngoại lệ |
| R3 | Người hoặc vai trò phê duyệt |
| R4 | Thời hạn xử lý |

Một candidate Document có thể hỗ trợ một hoặc nhiều requirement. Selector cần giữ tối thiểu bằng chứng cho từng phần quan trọng khi có thể, sau đó dùng ngân sách còn lại cho các đoạn bổ sung.

Có thể chấm candidate theo nhiều yếu tố:

- Relevance với câu hỏi và requirement.
- Authority và effective date của nguồn.
- Coverage mà đoạn đó đóng góp.
- Độ mới so với các đoạn đã chọn.
- Token cost.
- Citation completeness.
- Quan hệ phụ thuộc với chunk lân cận.

Điểm similarity không chứng minh đoạn đó có thẩm quyền hoặc đủ hỗ trợ claim. Với tài liệu chính sách, cần xét version và phạm vi áp dụng.

## 11. Ví dụ chọn bằng chứng trong ngân sách

Giả sử câu hỏi cần ba nội dung: điều kiện hoàn tiền, vai trò phê duyệt và SLA. Retrieval trả về:

| Chunk | Nội dung | Token | Requirement |
|---|---|---:|---|
| C1 | Quy trình gửi yêu cầu | 500 | R1 một phần |
| C2 | Ngoại lệ sản phẩm lỗi | 350 | R1 |
| C3 | Vai trò phê duyệt ngoại lệ | 280 | R2 |
| C4 | SLA xử lý | 300 | R3 |
| C5 | FAQ chung lặp lại quy trình | 450 | Không thêm coverage |
| C6 | Ví dụ cũ hết hiệu lực | 250 | Không dùng |

Nếu context budget là 1.200 token, chọn C2, C3, C4 và có thể C1 nếu cần làm rõ quy trình. Chọn C1, C5 và C6 chỉ vì chúng có similarity cao sẽ làm mất bằng chứng cho R2 hoặc R3.

Selector nên ghi lại lý do giữ hoặc loại từng candidate. Điều này giúp điều tra vì sao một claim không được hỗ trợ sau generation.

## 12. Giữ nguyên ranh giới chunk và citation

Khi cắt context, không nên cắt tùy ý giữa câu, bảng hoặc điều khoản. Một đoạn có thể chứa mệnh đề chính ở đầu và điều kiện ngoại lệ ở cuối. Cắt mất phần cuối có thể đảo nghĩa.

Ví dụ:

~~~text
Yêu cầu truy cập được phê duyệt trong vòng 2 ngày làm việc,
trừ trường hợp quyền truy cập production cần phê duyệt bổ sung
của Security Owner.
~~~

Nếu chỉ giữ câu đầu, câu trả lời có thể bỏ sót điều kiện production. Vì vậy:

- Ưu tiên chọn chunk đã được tạo theo ranh giới nội dung.
- Giữ chunk lân cận khi cần để hiểu điều kiện hoặc tham chiếu.
- Không tách bảng khỏi tiêu đề và đơn vị.
- Giữ citation label cùng source version.
- Nếu phải rút gọn, đánh dấu đó là excerpt và giữ locator tới nguồn.
- Không tạo citation cho phần nội dung đã bị loại khỏi prompt.

Citation metadata có thể tiêu tốn token nhưng không nên bỏ nếu ứng dụng yêu cầu dẫn nguồn. Hãy rút gọn format citation, không loại bỏ định danh nguồn cần thiết.

## 13. Tránh mất bằng chứng do vị trí trong context

Một prompt dài có thể chứa bằng chứng nhưng model không sử dụng tốt mọi vị trí. Hiệu quả có thể thay đổi theo độ dài, cấu trúc và vị trí của đoạn liên quan.

Một số cách giảm rủi ro:

- Nhóm evidence theo requirement hoặc chủ đề.
- Đặt hướng dẫn trả lời và câu hỏi rõ ràng.
- Tránh chèn quá nhiều nội dung không liên quan giữa các đoạn hỗ trợ.
- Giữ nguồn có thẩm quyền và điều kiện quan trọng dễ nhận biết.
- Dùng tiêu đề ngắn cho từng nguồn.
- Không lặp nguyên văn cùng một chunk nhiều lần.
- Kiểm thử thứ tự evidence trên tập query chuẩn.

Không có một quy tắc thứ tự duy nhất đúng cho mọi model. Có thể thử đặt evidence quan trọng ở đầu hoặc nhóm theo câu hỏi con, nhưng phải đo trên model thực tế. Đừng coi việc đưa đoạn quan trọng xuống cuối luôn là tốt hơn hoặc xấu hơn.

## 14. Rút gọn history trước khi hy sinh evidence

Trong conversational RAG, lịch sử có thể chiếm phần lớn ngân sách. Trước khi loại tài liệu hỗ trợ câu trả lời hiện tại, hãy xem history nào thực sự cần thiết.

Một thứ tự xử lý có thể là:

1. Giữ câu hỏi hiện tại nguyên vẹn.
2. Giữ các lượt gần nhất có liên quan trực tiếp.
3. Giữ thực thể, điều kiện và tham chiếu cần để hiểu câu hỏi.
4. Rút gọn các lượt cũ thành summary có cấu trúc nếu đã kiểm chứng.
5. Loại các lượt không liên quan.
6. Sau đó mới điều chỉnh context tài liệu theo budget.

Không nên tóm tắt history bằng cách bỏ phủ định, con số, đơn vị, mốc thời gian hoặc điều kiện đang có hiệu lực. Nếu summary không đủ để giải quyết tham chiếu như “trường hợp thứ hai”, nên hỏi người dùng làm rõ.

Summary là dữ liệu dẫn xuất và có thể sai. Cần giữ conversation ID, thời điểm và nguồn lượt hội thoại; không trộn history giữa các người dùng hoặc tenant.

## 15. Khi nào nên chia nhỏ tài liệu hoặc thay đổi chunking?

Nếu chunk quá lớn, một đoạn chứa nhiều nội dung không liên quan và tốn nhiều token. Nếu chunk quá nhỏ, điều kiện, định nghĩa hoặc ngoại lệ có thể bị tách rời.

Dấu hiệu chunking chưa phù hợp:

- Context bị chiếm bởi nhiều câu không hỗ trợ câu hỏi.
- Các đoạn chứa đại từ hoặc tham chiếu nhưng thiếu phần giải thích.
- Một claim quan trọng luôn bị tách khỏi điều kiện đi kèm.
- Nhiều chunk gần giống nhau do overlap quá lớn.
- Citation không xác định được trang hoặc section.
- Selector phải cắt nhiều chunk thêm lần nữa mới vừa budget.

Có thể thử thay đổi chunk size, overlap, separator hoặc semantic chunking, nhưng phải đánh giá lại recall, precision, evidence coverage và token cost. Không chọn chunk size chỉ theo một con số token cố định mà bỏ qua cấu trúc tài liệu.

Trong Spring AI, **TokenTextSplitter** có thể hỗ trợ chia tài liệu theo kích thước token và các tùy chọn liên quan. Tuy nhiên, chia tài liệu khi ingestion không thay thế việc tính ngân sách prompt cuối: system prompt, history, citation và output reservation vẫn cần được tính riêng.

## 16. Giới hạn top K và fan-out retrieval

Top K quá lớn làm tăng candidate pool và chi phí rerank; top K quá nhỏ có thể bỏ lỡ bằng chứng. Cần chọn K theo loại câu hỏi và ngân sách.

Với query expansion hoặc multi-query retrieval, số ứng viên có thể tăng theo số truy vấn:

\[
N_{candidates} \approx K \times N_{queries}
\]

Đây chỉ là ước lượng trước dedup. Nếu mỗi câu hỏi sinh nhiều truy vấn, cần có giới hạn tổng candidate, tổng token và concurrency.

Có thể:

- Dùng K nhỏ cho vòng đầu.
- Chạy truy vấn con độc lập song song trong giới hạn.
- Dedup theo document/chunk ID trước rerank.
- Dùng reranker để xếp hạng tập đã giới hạn.
- Chỉ mở rộng retrieval khi có requirement chưa được hỗ trợ.
- Dừng khi vòng mới không tăng evidence coverage.

Không nên giảm K toàn cục để xử lý một loại query dài. Có thể dùng policy budget theo use case, miễn là có giới hạn trên và được kiểm thử.

## 17. Tích hợp với Spring AI

Spring AI cung cấp **ChatClient**, **PromptTemplate**, **Document**, các document transformer và abstraction **VectorStore**. Ứng dụng có thể dùng các thành phần này để tạo prompt và truy xuất, đồng thời xây dựng lớp điều phối ngân sách riêng ở cấp use case.

Nên phân tách:

- **PromptComposer:** ghép system, user, history, context và citation.
- **TokenEstimator:** ước lượng token theo model/provider.
- **ContextBudgeter:** tính phần token dành cho tài liệu.
- **EvidenceSelector:** chọn Document/chunk theo coverage và token cost.
- **ContextManifest:** lưu ID các đoạn đã chọn và lý do.
- **ChatModelGateway:** gửi request và thu thập usage/error metadata.

Các interface này là contract do ứng dụng định nghĩa, không phải API chuẩn bắt buộc của Spring AI. Chúng giúp kiểm thử từng phần mà không phải gọi model thật trong mọi unit test.

Nếu dùng **RetrievalAugmentationAdvisor**, cần xác định context nào thực sự được advisor đưa vào generation. Nếu ứng dụng thêm selector hoặc prompt composer riêng, hãy lưu context cuối ở orchestration state để dùng cho logging, citation validation và evaluation.

## 18. Ví dụ thiết kế budget và selector

Một cấu trúc ứng dụng có thể biểu diễn ngân sách:

~~~java
public record ContextBudget(
    int modelLimit,
    int reservedOutput,
    int fixedInput,
    int safetyMargin
) {
    public int availableForContext() {
        return Math.max(
            0,
            modelLimit - reservedOutput - fixedInput - safetyMargin
        );
    }
}

public record EvidenceCandidate(
    Document document,
    Set<String> supportedRequirements,
    int estimatedTokens,
    double relevance
) {}

public record SelectedContext(
    List<Document> documents,
    Set<String> coveredRequirements,
    int estimatedTokens
) {}
~~~

Selector có thể chọn candidate theo requirement coverage trước, rồi dùng relevance và authority để giải quyết các lựa chọn còn lại. Cần tránh greedy selection đơn giản nếu một đoạn có thể hỗ trợ nhiều requirement và có giá trị cao hơn tổng các đoạn riêng lẻ.

Pseudo-code:

~~~java
SelectedContext select(
        List<EvidenceCandidate> candidates,
        Set<String> required,
        int budget) {

    List<EvidenceCandidate> selected = new ArrayList<>();
    Set<String> covered = new HashSet<>();
    int used = 0;

    for (EvidenceCandidate candidate : rankByCoverageAndAuthority(candidates)) {
        int cost = candidate.estimatedTokens();

        if (used + cost > budget) {
            continue;
        }

        selected.add(candidate);
        covered.addAll(candidate.supportedRequirements());
        used += cost;

        if (covered.containsAll(required)) {
            break;
        }
    }

    return new SelectedContext(
        selected.stream().map(EvidenceCandidate::document).toList(),
        covered,
        used
    );
}
~~~

Đây là mã minh họa logic, không phải implementation tối ưu hoặc API Spring AI. Trong production, cần kiểm tra lại tổng token sau khi thêm citation và separator, đồng thời đánh giá authority, version, ACL và mối liên hệ giữa các chunk. Nếu không đủ coverage, trả trạng thái thiếu evidence thay vì giả định đã đủ vì selector đã hết candidate.

## 19. Ước lượng lại prompt cuối trước khi gọi model

Sau khi selector trả context, PromptComposer vẫn có thể thêm token qua tiêu đề, source locator, history, schema hoặc hướng dẫn bổ sung.

Một service có thể thực hiện:

~~~java
PromptMessages messages = promptComposer.compose(
    question,
    selectedContext.documents(),
    history,
    outputSchema
);

int estimatedInput = tokenEstimator.estimate(
    messages,
    modelConfiguration
);

if (estimatedInput + reservedOutput + safetyMargin > modelLimit) {
    throw new PromptBudgetExceededException(
        "Final prompt exceeds the configured model budget"
    );
}

ChatResponse response = chatClient.prompt()
    .messages(messages.toMessages())
    .call()
    .chatResponse();
~~~

PromptMessages, tokenEstimator, modelConfiguration và PromptBudgetExceededException là các abstraction minh họa của ứng dụng. Cách chuyển message sang ChatClient cần điều chỉnh theo phiên bản Spring AI đang dùng.

Nếu prompt vượt budget, không nên cắt chuỗi cuối cùng trong adapter mà không cập nhật context manifest. Hãy quay lại selector, giảm thành phần có thể co giãn theo policy, dựng lại prompt và ước lượng lại. Đặt số lần điều chỉnh tối đa để tránh vòng lặp không kết thúc.

## 20. Phân biệt input overflow với output bị cắt

Không phải mọi lỗi “response bị thiếu” đều do context đầu vào quá dài.

| Dấu hiệu | Nguyên nhân có thể | Kiểm tra |
|---|---|---|
| Provider từ chối trước generation | Input vượt giới hạn | Error code và estimated input |
| Response dừng giữa câu | Output token limit hoặc finish reason | Max output và provider usage |
| JSON thiếu dấu đóng | Output reservation thấp hoặc schema quá dài | Completion token và structured output |
| Câu trả lời bỏ đoạn giữa context | Context dilution hoặc position effect | Prompt manifest và evidence order |
| Citation được nhắc nhưng không có source ID | Citation metadata bị cắt hoặc prompt không đưa vào | Context manifest |
| Model trả lời chung chung | Evidence không có trong prompt hoặc instruction yếu | Candidate vs selected context |

Nếu provider trả finish reason như length/max tokens, xử lý output budget. Nếu provider báo input length exceeded, xử lý input budget. Không giảm context khi thực tế vấn đề là output reservation quá thấp; điều đó có thể làm mất bằng chứng mà không giải quyết đúng nguyên nhân.

## 21. Khi nào nên tóm tắt, khi nào nên loại bỏ?

Tóm tắt có thể giảm token nhưng tạo ra một lớp dữ liệu dẫn xuất có nguy cơ bỏ mất chi tiết.

Có thể tóm tắt:

- History dài nhưng có cấu trúc và cần giữ ý định hội thoại.
- Tài liệu nền chỉ cung cấp bối cảnh chung.
- Các đoạn lặp có thể hợp nhất mà không mất điều kiện.
- Kết quả phân tích trung gian đã được kiểm chứng và có provenance.

Nên giữ nguyên hoặc truy xuất lại:

- Con số, đơn vị, ngưỡng và ngày hiệu lực.
- Điều kiện, ngoại lệ và phủ định.
- Quy tắc có thẩm quyền hoặc ràng buộc pháp lý.
- Bằng chứng cần trích dẫn nguyên văn.
- Nội dung có thể thay đổi nghĩa khi diễn đạt lại.
- Các claim quan trọng mà summary chưa được kiểm chứng.

Một summary nên lưu source references và version. Nếu summary được dùng làm context, cần đánh giá nó như một evidence artifact riêng; không coi bản tóm tắt là nguồn gốc có thẩm quyền cao hơn tài liệu gốc.

## 22. Xử lý khi không thể giữ đủ bằng chứng

Có những câu hỏi yêu cầu nhiều bằng chứng hơn khả năng context hiện tại. Không nên ép tất cả vào prompt hoặc âm thầm bỏ các phần còn thiếu.

Các lựa chọn:

- Trả lời từng phần đã được hỗ trợ và nêu rõ phần thiếu.
- Chia câu hỏi thành các bước generation có kiểm soát, giữ kết quả trung gian kèm citation.
- Dùng iterative retrieval để tìm nguồn chính xác hơn và loại nội dung nhiễu.
- Hỏi người dùng thu hẹp phạm vi.
- Dùng model có context window lớn hơn nếu policy và chi phí cho phép.
- Abstain khi thiếu bằng chứng bắt buộc.

Với câu hỏi nhiều phần, có thể tạo câu trả lời theo từng requirement rồi hợp nhất. Tuy nhiên, phải giữ nguồn cho từng claim và tránh để bước hợp nhất tạo ra kết luận mới không có bằng chứng.

## 23. Bảo vệ ACL khi chọn và cắt context

Token selector không được làm suy yếu kiểm soát truy cập. Candidate set phải được lọc ACL trước khi đi vào prompt composer hoặc model evaluator.

Cần bảo đảm:

- Tenant và principal lấy từ security context đã xác thực.
- ACL filter được áp dụng ở retriever hoặc tầng kiểm soát server.
- Selector chỉ nhận các candidate đã được phép sử dụng.
- Cache key có security scope và policy version.
- Context manifest không tiết lộ metadata ngoài quyền.
- Khi ACL thay đổi, request đang chạy được kiểm tra lại theo policy.
- Citation chỉ trỏ tới nguồn người dùng có quyền xem.

Không dùng việc “cắt context cho vừa” để thay cho ACL. Nếu context budget khiến một đoạn bị loại, đó là quyết định lựa chọn bằng chứng; nếu ACL loại đoạn, đó là quyết định quyền truy cập. Cần giữ hai lý do riêng trong trace để tránh chẩn đoán sai.

## 24. Quan sát token và context trong production

Các metric nên được ghi theo request và model version:

- Model ID và context limit cấu hình.
- Estimated input token và reserved output.
- Provider-reported input/output usage.
- Safety margin và budget còn lại.
- Candidate count và selected count.
- Token estimate theo system, history, context, format và tool.
- Số chunk bị loại theo từng lý do.
- Evidence requirement coverage trước và sau selection.
- Context truncation count và loại truncation.
- Provider error/finish reason.
- Output completeness và citation validation.
- Latency, retry và cost.

Không cần log toàn bộ prompt hoặc tài liệu nhạy cảm. Có thể ghi document/chunk ID được bảo vệ, hash, số token, source version và selection reason. Nếu cần payload phục vụ điều tra, phải tuân theo quyền truy cập, retention và redaction policy.

Một trace hữu ích cần cho phép trả lời: retrieval đã tìm thấy gì, selector đã bỏ gì, prompt cuối chứa những gì, provider nhận bao nhiêu token và vì sao một evidence requirement không được hỗ trợ.

## 25. Phân biệt lỗi token estimator với lỗi provider

Nếu estimator báo prompt nằm trong giới hạn nhưng provider từ chối, có thể do:

- Tokenizer không khớp model.
- Provider tính thêm message/tool overhead.
- Request chứa hình ảnh hoặc payload đa phương thức.
- Tool schema hoặc response format chưa được tính.
- Model alias trỏ tới revision có giới hạn khác.
- Provider có giới hạn riêng thấp hơn model context window.
- Một advisor thêm message sau bước estimate.

Khi gặp trường hợp này:

1. Ghi model/provider và cấu hình thực tế.
2. Thu thập usage hoặc error details được phép lưu.
3. So sánh prompt estimate với provider-reported usage.
4. Kiểm tra mọi advisor và middleware sau bước estimate.
5. Tăng safety margin tạm thời nếu cần để phục hồi dịch vụ.
6. Cập nhật estimator bằng dữ liệu đo và regression test.

Không tăng margin vô hạn để che lỗi. Cần tìm thành phần chưa được tính hoặc khác biệt tokenizer để sửa đúng.

## 26. Kiểm thử các trường hợp biên

Bộ test nên bao phủ:

| Trường hợp | Kết quả mong đợi |
|---|---|
| Prompt nhỏ hơn budget | Được gửi |
| Prompt đúng ngưỡng | Xử lý theo quy tắc inclusive/exclusive đã định |
| Vượt một token | Selector điều chỉnh hoặc từ chối rõ ràng |
| Fixed input đã vượt limit | Không thêm context |
| History quá dài | Rút gọn theo policy và giữ câu hỏi hiện tại |
| Chunk quá dài | Bỏ/chia lại theo ranh giới, giữ source locator |
| Evidence quan trọng ở cuối | Không bị cắt mù quáng |
| Nhiều chunk trùng | Dedup trước khi tính context |
| Một requirement không có evidence | Đánh dấu thiếu, không giả vờ đủ |
| Tool schema lớn | Được tính vào estimate |
| Estimator không hỗ trợ payload | Fail closed hoặc dùng margin đã kiểm chứng |
| Provider trả input-too-long | Ghi nhận đúng lỗi và không lặp retry vô ích |
| Provider trả output-length | Điều chỉnh output budget |
| ACL loại hết candidate | Không gọi model với dữ liệu bị từ chối |

Các test xác định nên dùng tokenizer giả lập hoặc estimator fixture để kiểm tra logic ngân sách. Integration test dùng provider thật cần giới hạn số lượng và theo dõi chi phí.

## 27. Kiểm thử bảo toàn bằng chứng

Ngoài kiểm thử token count, cần kiểm tra các bất biến về evidence:

- Mọi claim quan trọng có requirement ID.
- Mỗi requirement được hỗ trợ có ít nhất một evidence ID trong context cuối.
- Evidence ID giữ document version và citation locator.
- Không có evidence ngoài ACL.
- Không có chunk đã bị xóa hoặc revoke.
- Nội dung điều kiện/ngoại lệ không bị cắt khỏi đoạn được chọn.
- Context manifest phản ánh đúng message đã gửi.
- Nếu selector không thể giữ đủ coverage, response state thể hiện rõ incomplete.

Có thể tạo test fixture với các đoạn hỗ trợ từng requirement rồi cố tình đặt budget thấp. Test cần xác minh selector giữ bằng chứng có coverage cao và trả INSUFFICIENT_EVIDENCE nếu không thể giữ mọi requirement bắt buộc.

Không nên chỉ kiểm tra tổng token nhỏ hơn giới hạn. Một prompt có thể vừa budget nhưng vẫn không chứa bằng chứng cần thiết.

## 28. Quy trình khắc phục sự cố

Khi nhận báo cáo “RAG trả lời thiếu sau khi tăng tài liệu”, thực hiện theo thứ tự:

1. Ghi lại request ID, model ID, prompt version và provider.
2. Kiểm tra provider error hoặc finish reason.
3. So sánh token estimate với provider usage.
4. Kiểm tra candidate documents và ACL filter.
5. Kiểm tra context selector giữ/bỏ các chunk nào.
6. Đối chiếu selected evidence với từng requirement của câu hỏi.
7. Kiểm tra prompt cuối có chứa đầy đủ nội dung và citation không.
8. Kiểm tra history, tool schema và output reservation.
9. Chạy lại bằng fixture nhỏ có cùng evidence.
10. Thử thay đổi một yếu tố mỗi lần: budget, chunking, selector hoặc prompt order.
11. Đánh giá lại coverage và answer quality.
12. Triển khai thay đổi có metric và rollback.

Không thay đồng thời top K, chunk size, prompt và model vì sẽ khó xác định thay đổi nào khắc phục vấn đề hoặc làm chất lượng suy giảm.

## 29. Những lỗi thiết kế thường gặp

| Lỗi | Hệ quả | Cách khắc phục |
|---|---|---|
| Chỉ đếm token context | Prompt cuối vẫn vượt giới hạn | Đếm mọi message và schema |
| Cắt theo ký tự | Mất điều kiện hoặc citation | Chọn theo token và ranh giới chunk |
| Giữ top K cố định | Request dài ngắn không được kiểm soát | Chọn theo token budget |
| Chỉ xếp hạng theo similarity | Bỏ sót requirement ít từ khóa | Evidence-aware selection |
| Bỏ metadata nguồn để tiết kiệm | Citation không thể xác minh | Rút gọn format nhưng giữ locator |
| Dùng tokenizer chung cho mọi model | Estimate sai | Tokenizer theo model/provider |
| Không dành output reservation | Response bị cắt | Tách input và output budget |
| Cắt history tùy tiện | Mất tham chiếu và phủ định | Tóm tắt có cấu trúc, giữ lượt liên quan |
| Gộp context rỗng với overflow | Chẩn đoán sai | Phân biệt retrieval, selection và provider error |
| Retry request quá dài | Tăng chi phí nhưng không thành công | Điều chỉnh budget trước retry |
| Đưa candidate ngoài ACL vào selector | Rò rỉ dữ liệu | Filter quyền trước prompt assembly |
| Không lưu context manifest | Không tái hiện được lỗi | Ghi ID, version, token và lý do selection |

## 30. Quy trình triển khai

Có thể triển khai theo trình tự:

1. Xác định model/provider và context limit thực tế.
2. Tách prompt assembly khỏi lời gọi model.
3. Tạo token estimator theo model và đo sai số với usage thực.
4. Xây dựng budget gồm fixed input, context, output reservation và safety margin.
5. Giới hạn history, tool schema và output format.
6. Tạo evidence requirements cho câu hỏi nhiều phần.
7. Xây dựng selector theo coverage, authority, relevance và token cost.
8. Giữ chunk boundary, citation và provenance.
9. Ước lượng lại prompt cuối sau khi ghép.
10. Từ chối hoặc điều chỉnh request vượt budget theo policy.
11. Thu thập provider usage, finish reason và context manifest.
12. Kiểm thử token boundary, evidence coverage, ACL và output truncation.
13. Chạy regression trên tập query đại diện.
14. Triển khai có metric, cảnh báo và khả năng rollback.

Nên bắt đầu với một tập query có ground truth evidence. Đo token usage và coverage trước khi tối ưu chunking hoặc tăng giới hạn model. Điều này giúp phân biệt việc giảm token thực sự cải thiện hiệu quả với việc chỉ làm prompt ngắn hơn.

## 31. Checklist trước khi phát hành

- Context limit được xác định theo model/provider thực tế.
- Token estimate bao gồm system, question, history, context, tools và format.
- Output reservation và safety margin được dành trước.
- Tokenizer phù hợp model hoặc có sai số được đo.
- Budget được tính trước khi chọn context.
- Prompt cuối được estimate lại sau khi ghép.
- Candidate được lọc ACL trước selector.
- Evidence selection giữ coverage theo requirement.
- Chunk boundary, điều kiện và ngoại lệ không bị cắt tùy tiện.
- Citation và provenance vẫn gắn với mọi đoạn được chọn.
- History được rút gọn theo cấu trúc và giữ câu hỏi hiện tại.
- Có giới hạn top K, fan-out, context tokens và số lần điều chỉnh.
- Phân biệt input overflow với output truncation.
- Provider usage và finish reason được thu thập.
- Context manifest cho phép tái hiện quyết định selection.
- Có test cho đúng ngưỡng, vượt ngưỡng và estimator sai lệch.
- Có test cho evidence loss và requirement coverage.
- Có test cho ACL, document revoke và context rỗng.
- Không retry vô ích request vượt giới hạn cứng.
- Metric theo dõi token, latency, cost và citation completeness.
- Log không làm lộ nội dung nhạy cảm.
- Có runbook chẩn đoán và rollback.

Vượt context window và mất bằng chứng khi cắt token là hai vấn đề cần được xử lý cùng nhau. Spring AI cung cấp các thành phần để tạo prompt, chia tài liệu và truy xuất; ứng dụng cần thêm một lớp quản lý ngân sách để tính toàn bộ request, chọn evidence theo mức độ hỗ trợ câu hỏi và xác minh prompt cuối. Khi selector giữ ranh giới chunk, citation và ACL, còn telemetry ghi lại token usage cùng context manifest, nhóm vận hành có thể xác định chính xác bằng chứng bị mất ở đâu và khôi phục chất lượng mà không phải cắt tài liệu một cách tùy tiện.

## Tài liệu tham khảo

- [Spring AI — Chat Client API](https://docs.spring.io/spring-ai/reference/api/chatclient.html)
- [Spring AI — Prompt Templates](https://docs.spring.io/spring-ai/reference/api/prompt.html)
- [Spring AI — ETL Pipeline and Document Transformers](https://docs.spring.io/spring-ai/reference/api/etl-pipeline.html)
- [Spring AI — TokenTextSplitter](https://docs.spring.io/spring-ai/reference/api/etl-pipeline.html#_token_text_splitter)
- [Spring AI — Retrieval Augmented Generation](https://docs.spring.io/spring-ai/reference/api/retrieval-augmented-generation.html)
