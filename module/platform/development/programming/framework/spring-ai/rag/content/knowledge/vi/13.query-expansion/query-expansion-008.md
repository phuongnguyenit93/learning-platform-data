# Đánh đổi tăng độ bao phủ với chi phí và nhiễu kết quả

Trong Retrieval-Augmented Generation (RAG), mở rộng truy vấn (query expansion) tạo thêm những cách diễn đạt hoặc truy vấn liên quan từ câu hỏi ban đầu để tăng cơ hội tìm thấy tài liệu phù hợp. Kỹ thuật này hữu ích khi người dùng dùng từ đồng nghĩa, tên gọi khác, từ viết tắt hoặc cách diễn đạt khác với tài liệu. Tuy nhiên, mỗi truy vấn bổ sung có thể kéo theo thêm lượt tìm kiếm, thêm ứng viên trùng lặp và thêm nội dung không liên quan.

Trong module **SPRING_AI_RAG**, cần đánh giá query expansion như một quyết định cân bằng giữa độ bao phủ, độ chính xác, độ trễ và chi phí. Tăng số truy vấn không tự động làm hệ thống tốt hơn. Một pipeline tốt chỉ mở rộng khi có lý do, kiểm soát số lượng ứng viên, hợp nhất kết quả có chủ đích và đo tác động trên tập câu hỏi đại diện.

## 1. Query expansion giải quyết vấn đề gì?

Người dùng và tài liệu có thể diễn đạt cùng một khái niệm theo nhiều cách. Ví dụ, người dùng hỏi “làm sao hoàn tiền cho đơn hàng?” trong khi tài liệu dùng các thuật ngữ “hoàn trả giao dịch”, “refund” hoặc “quy trình hoàn tiền”. Tìm kiếm chỉ dựa trên một cách diễn đạt có thể bỏ sót đoạn phù hợp nếu mô hình embedding hoặc chỉ mục từ khóa không nhận ra quan hệ đó.

Query expansion tạo thêm các biến thể để tìm kiếm theo nhiều cách diễn đạt:

~~~text
Truy vấn gốc:
Làm sao hoàn tiền cho đơn hàng?

Truy vấn mở rộng:
1. Quy trình hoàn tiền cho đơn hàng được thực hiện thế nào?
2. Cách refund một đơn hàng đã thanh toán.
3. Điều kiện và các bước hoàn trả giao dịch mua hàng.
~~~

Các truy vấn có thể được chạy riêng hoặc theo một cơ chế tìm kiếm nhiều truy vấn. Kết quả sau đó được hợp nhất, loại trùng và xếp hạng để tạo một tập bằng chứng cuối cùng.

Query expansion đặc biệt có ích khi:

- Tài liệu và người dùng dùng thuật ngữ khác nhau.
- Có từ viết tắt, tên đầy đủ, tên thương mại hoặc bí danh.
- Một khái niệm nghiệp vụ có nhiều cách gọi theo phòng ban.
- Câu hỏi ngắn và có thể được diễn đạt theo một số hướng tìm kiếm tương đương.
- Kho tri thức gồm nhiều nguồn hoặc nhiều nhóm tài liệu có quy ước thuật ngữ khác nhau.

Expansion không giải quyết được mọi vấn đề truy xuất. Nếu tài liệu chưa được nạp, chunk bị cắt sai hoặc metadata filter loại nhầm nguồn, tạo thêm truy vấn sẽ không khôi phục được bằng chứng đã thiếu hoặc không thể truy cập.

## 2. Độ bao phủ và nhiễu kết quả

Hai khái niệm quan trọng khi đánh giá query expansion là **recall** và **precision**.

- **Recall (độ bao phủ):** trong tất cả bằng chứng liên quan cần tìm, hệ thống lấy được bao nhiêu.
- **Precision (độ chính xác):** trong số kết quả đã lấy, có bao nhiêu kết quả thực sự liên quan.

Mở rộng truy vấn thường nhắm đến việc tăng recall: mỗi biến thể có thể tìm được những tài liệu mà truy vấn gốc bỏ lỡ. Nhưng truy vấn rộng hoặc diễn đạt lệch cũng có thể thu về nhiều kết quả không liên quan, làm precision giảm.

Ví dụ, câu hỏi “Chính sách khóa tài khoản khi đăng nhập sai” có thể được mở rộng thành:

- Số lần nhập sai mật khẩu trước khi khóa tài khoản.
- Quy trình khóa tài khoản do đăng nhập thất bại.
- Cách mở khóa tài khoản người dùng.
- Chính sách bảo vệ tài khoản khỏi tấn công dò mật khẩu.

Ba truy vấn đầu có thể hỗ trợ các khía cạnh của câu hỏi. Truy vấn cuối có thể dẫn tới tài liệu về bảo mật đăng nhập nói chung, dù người dùng chỉ cần biết ngưỡng khóa và quy trình mở khóa. Nếu đưa tất cả kết quả vào context, mô hình có thể bị phân tán hoặc trả lời rộng hơn yêu cầu.

Có thể mô tả mục tiêu bằng hai câu hỏi:

1. Các truy vấn bổ sung có tìm được bằng chứng mới mà truy vấn gốc bỏ lỡ không?
2. Phần bằng chứng mới có đủ liên quan để bù cho chi phí và lượng nhiễu được thêm vào không?

Tăng recall chỉ có giá trị khi bằng chứng mới giúp trả lời đúng hơn. Nếu recall tăng nhưng context chứa quá nhiều nội dung thừa, chất lượng câu trả lời có thể không cải thiện.

## 3. Vì sao số lượng truy vấn làm tăng chi phí?

Giả sử một câu hỏi được mở rộng thành \(m\) truy vấn. Nếu mỗi truy vấn lấy tối đa \(K\) kết quả, số ứng viên thô có thể lên đến \(m \times K\), chưa tính các nguồn tìm kiếm khác như keyword search.

Ví dụ với 4 truy vấn và top K bằng 8:

\[
4 \times 8 = 32 \text{ ứng viên thô}
\]

Tuy nhiên, số kết quả duy nhất có thể ít hơn do nhiều truy vấn cùng tìm thấy một chunk. Nếu không loại trùng, cùng một đoạn có thể chiếm nhiều vị trí trong context. Nếu giữ tất cả, ứng dụng phải xử lý nhiều nội dung hơn và có thể vượt ngân sách token.

Chi phí tổng thể có thể hình dung như sau:

~~~text
Tổng chi phí expansion
  = Chi phí tạo truy vấn mở rộng
  + Chi phí tìm kiếm cho các truy vấn
  + Chi phí hợp nhất và loại trùng
  + Chi phí reranking (nếu có)
  + Chi phí token context và generation
~~~

Các thành phần này phụ thuộc vào kiến trúc:

- Nếu dùng chat model để sinh biến thể, có thêm một lượt gọi model và token đầu vào/đầu ra.
- Nếu chạy tìm kiếm riêng cho từng biến thể, số request tới vector store hoặc search service tăng.
- Nếu chạy song song, thời gian có thể gần với truy vấn chậm nhất nhưng mức đồng thời và áp lực lên backend tăng.
- Nếu hợp nhất nhiều ứng viên, chi phí xử lý, sắp xếp và reranking tăng.
- Nếu context dài hơn, mô hình sinh tiêu thụ nhiều token và có thể có độ trễ cao hơn.

Không nên chỉ đo chi phí của bước expansion. Cần đo tổng chi phí trên mỗi câu hỏi và chất lượng câu trả lời cuối cùng.

## 4. Những cách mở rộng truy vấn thường gặp

Có nhiều chiến lược với mức chi phí và khả năng kiểm soát khác nhau.

| Chiến lược | Cách hoạt động | Ưu điểm | Hạn chế |
|---|---|---|---|
| Từ điển đồng nghĩa | Thêm thuật ngữ đã được quản lý trước | Nhanh, ổn định, dễ kiểm soát | Cần duy trì từ điển; khó bao phủ mọi cách diễn đạt |
| Mở rộng theo taxonomy | Thêm tên cha/con hoặc nhóm khái niệm trong danh mục | Hữu ích với thuật ngữ nghiệp vụ có cấu trúc | Có thể mở rộng quá rộng nếu quan hệ taxonomy không chính xác |
| Mô hình ngôn ngữ sinh nhiều truy vấn | Dùng LLM tạo các cách hỏi tương đương | Linh hoạt với ngôn ngữ tự nhiên | Có chi phí model và nguy cơ query drift |
| Mở rộng theo entity/alias | Thay hoặc bổ sung tên đầy đủ, mã và bí danh | Hữu ích với sản phẩm, hệ thống, thuật ngữ nội bộ | Cần nguồn alias đáng tin cậy |
| Mở rộng thủ công theo mẫu | Dùng template cho một số loại câu hỏi | Dễ dự đoán và kiểm thử | Ít linh hoạt với câu hỏi mới |

Ví dụ, từ điển thuật ngữ nội bộ có thể ánh xạ “đơn nghỉ” với “yêu cầu nghỉ phép”, “leave request” và “đề nghị nghỉ”. Nếu nguồn tài liệu dùng nhất quán một thuật ngữ chuẩn, mở rộng bằng alias có thể tăng recall mà không cần gọi LLM.

Với câu hỏi tự nhiên phức tạp, mô hình ngôn ngữ có thể tạo nhiều cách diễn đạt khác nhau. Tuy nhiên, cần giới hạn số biến thể và yêu cầu chúng giữ cùng ý định, chủ thể, điều kiện và phạm vi của câu hỏi gốc.

## 5. Mở rộng quá mức gây query drift

**Query drift** xảy ra khi các truy vấn mở rộng dần rời khỏi nhu cầu ban đầu. Mỗi biến thể có thể nghe hợp lý nhưng nhấn mạnh một chủ đề phụ hoặc thêm một giả định chưa được người dùng nêu.

Ví dụ:

~~~text
Câu hỏi gốc:
Nhân viên thử việc có được nghỉ phép năm không?

Các biến thể:
1. Chính sách nghỉ phép năm của nhân viên thử việc.
2. Điều kiện hưởng phép năm trong thời gian thử việc.
3. Quyền lợi nghỉ phép và chế độ phúc lợi của nhân viên mới.
4. Quy định về thời gian làm việc, hợp đồng và bảo hiểm của nhân viên mới.
~~~

Hai biến thể đầu bám sát câu hỏi. Biến thể thứ ba mở rộng sang phúc lợi nói chung; biến thể thứ tư đi xa hơn nữa. Kết quả của hai biến thể sau có thể chứa nhiều tài liệu không trả lời câu hỏi về phép năm.

Để hạn chế drift:

- Yêu cầu biến thể giữ nguyên ý định tìm kiếm.
- Giữ nguyên chủ thể, điều kiện, phủ định, mốc thời gian và định danh.
- Chỉ thay đổi cách diễn đạt hoặc thuật ngữ tương đương.
- Không thêm câu hỏi phụ chỉ vì chúng có liên quan đến chủ đề rộng.
- Giới hạn số biến thể và loại các biến thể gần như trùng với truy vấn gốc.
- So sánh mỗi biến thể với câu hỏi gốc trước khi gửi tới retriever.

Nếu người dùng thực sự đặt nhiều câu hỏi độc lập, query decomposition là kỹ thuật phù hợp hơn việc tạo các biến thể diễn đạt. Expansion nên giữ một mục tiêu tìm kiếm và thay đổi cách biểu đạt mục tiêu đó.

## 6. Chọn số lượng truy vấn mở rộng

Số lượng biến thể là một tham số quan trọng. Ít truy vấn có thể chưa bao phủ các cách diễn đạt cần thiết; quá nhiều truy vấn làm tăng chi phí, trùng lặp và nhiễu.

Không có con số phù hợp cho mọi hệ thống. Có thể bắt đầu bằng một số lượng nhỏ, chẳng hạn 2 hoặc 3 biến thể bổ sung, rồi đánh giá trên tập truy vấn thực tế. Đây là điểm khởi đầu cho thử nghiệm, không phải mặc định của Spring AI hay khuyến nghị cố định.

Nên quyết định số lượng dựa trên:

- Mức độ mơ hồ về thuật ngữ.
- Số lượng alias hoặc cách diễn đạt thường gặp.
- Độ đa dạng của nguồn tài liệu.
- Mức cải thiện recall khi thêm từng biến thể.
- Tỷ lệ kết quả trùng lặp giữa các truy vấn.
- Chi phí model, search và reranking.
- Giới hạn latency của API.

Có thể dùng chiến lược tăng dần:

1. Chạy truy vấn gốc.
2. Nếu truy vấn rõ và kết quả đủ tốt, dừng.
3. Nếu có dấu hiệu thiếu bằng chứng hoặc thuật ngữ chưa khớp, tạo một số biến thể.
4. Tìm kiếm và hợp nhất ứng viên.
5. Chỉ mở rộng thêm nếu kết quả mới có khả năng bổ sung bằng chứng cần thiết và ngân sách còn cho phép.

Cách này giúp tránh mở rộng vô điều kiện cho mọi request.

## 7. Điều chỉnh top K theo số truy vấn

Nếu mỗi biến thể đều lấy top K lớn, tập ứng viên sẽ phình nhanh. Một cách kiểm soát là điều chỉnh K theo số truy vấn hoặc đặt ngân sách ứng viên tổng.

Ví dụ:

| Số truy vấn | Top K mỗi truy vấn | Ứng viên thô tối đa |
|---:|---:|---:|
| 1 (chỉ truy vấn gốc) | 10 | 10 |
| 2 | 6 | 12 |
| 3 | 5 | 15 |
| 4 | 4 | 16 |

Bảng chỉ minh họa cách giữ tổng số ứng viên ở mức gần nhau. Top K thực tế phải được hiệu chỉnh theo chất lượng retrieval, số lượng tài liệu và khả năng tìm kiếm của backend. Giảm K quá mạnh có thể làm mất bằng chứng phù hợp ở một biến thể; giữ K quá lớn có thể đưa nhiều nhiễu vào bước hợp nhất.

Một cách khác là đặt giới hạn số ứng viên duy nhất sau dedup, rồi rerank tập đó. Dù chọn cách nào, cần theo dõi recall trước và sau khi áp dụng giới hạn để biết bằng chứng có bị loại quá sớm hay không.

## 8. Hợp nhất kết quả, loại trùng và giữ nguồn gốc

Sau khi chạy nhiều truy vấn, hệ thống cần hợp nhất các danh sách kết quả. Không nên nối tuần tự mọi danh sách rồi đưa thẳng vào context, vì một chunk có thể xuất hiện nhiều lần và thứ tự giữa các danh sách không nhất quán.

Một quy trình thường dùng:

1. Thu thập kết quả từ truy vấn gốc và các biến thể.
2. Chuẩn hóa định danh chunk hoặc document.
3. Loại bản ghi trùng theo ID ổn định hoặc khóa nội dung phù hợp.
4. Ghi nhận truy vấn nào tìm thấy từng chunk và thứ hạng tương ứng.
5. Hợp nhất điểm hoặc thứ hạng.
6. Rerank tập ứng viên duy nhất nếu cần.
7. Chọn các chunk cuối cùng theo ngân sách token và chính sách truy xuất.

**Reciprocal Rank Fusion (RRF)** là một phương pháp hợp nhất dựa trên thứ hạng. Với một tài liệu xuất hiện ở nhiều danh sách, điểm tổng hợp có thể tính theo dạng:

\[
RRF(d) = \sum_{q \in Q} \frac{1}{k + rank_q(d)}
\]

Trong đó:

- \(d\) là tài liệu hoặc chunk.
- \(Q\) là tập truy vấn.
- \(rank_q(d)\) là vị trí của tài liệu trong danh sách kết quả cho truy vấn \(q\).
- \(k\) là hằng số làm giảm ảnh hưởng của các vị trí đầu.

RRF giúp kết hợp các danh sách mà không cần so sánh trực tiếp điểm similarity có thang đo khác nhau. Nhưng một chunk được tìm thấy bởi nhiều truy vấn gần như trùng nhau không nhất thiết có nhiều bằng chứng độc lập; vì vậy cần kiểm soát chất lượng và tính đa dạng của biến thể.

Khi loại trùng, nên giữ metadata về nguồn và các truy vấn đã tìm thấy chunk. Điều này hỗ trợ quan sát, debug và đánh giá xem biến thể nào đóng góp kết quả mới.

## 9. Tích hợp query expansion trong Spring AI

Spring AI có abstraction cho query expansion trong pipeline RAG. Một bộ mở rộng có thể tạo nhiều truy vấn từ một Query để chuyển cho bước retrieval. Trong các phiên bản có **QueryExpander** và **MultiQueryExpander**, ứng dụng có thể cấu hình việc sinh nhiều truy vấn bằng chat model và chọn có giữ truy vấn gốc trong danh sách hay không.

Tên package, builder và cách nối với advisor hoặc retriever có thể thay đổi theo phiên bản Spring AI. Cần đối chiếu API của phiên bản dự án đang sử dụng. Ví dụ khái niệm:

~~~java
// Minh họa ý tưởng cấu hình, cần đối chiếu API theo phiên bản Spring AI.
QueryExpander queryExpander = MultiQueryExpander.builder()
    .chatClientBuilder(chatClientBuilder)
    .numberOfQueries(3)
    .includeOriginal(true)
    .build();

List<Query> expandedQueries = queryExpander.expand(originalQuery);
~~~

Trong một triển khai, **numberOfQueries** có thể được hiểu là số truy vấn được sinh hoặc giới hạn số biến thể tùy API cụ thể. Hãy kiểm tra contract của phiên bản đang dùng để tránh nhầm số biến thể với tổng số truy vấn bao gồm câu hỏi gốc.

Sau bước expansion, ứng dụng cần thực hiện retrieval cho từng truy vấn, áp dụng cùng filter bảo mật và hợp nhất kết quả. Ví dụ mã giả:

~~~java
// Mã giả: retrieval fan-out và merge là logic điều phối của ứng dụng.
List<Query> queries = queryExpander.expand(originalQuery);

List<SearchResult> resultLists = new ArrayList<>();

for (Query query : queries) {
    SearchRequest request = SearchRequest.builder()
        .query(query.text())
        .topK(perQueryTopK)
        .filterExpression(mandatoryAccessFilter)
        .build();

    resultLists.add(retrievalService.search(request));
}

List<Document> candidates =
    resultMerger.deduplicateAndFuse(resultLists);

List<Document> selected =
    contextSelector.selectWithinTokenBudget(candidates);
~~~

Đoạn mã thể hiện trách nhiệm của ứng dụng, không khẳng định mọi lớp **SearchResult**, **resultMerger** hay **contextSelector** là API chuẩn của Spring AI. VectorStore và retriever cụ thể có thể cung cấp cách điều phối khác nhau. Điều cần bảo đảm là filter bắt buộc được áp dụng cho mọi truy vấn con và kết quả được hợp nhất trước khi dựng context.

## 10. Giữ chính sách truy cập nhất quán trên mọi truy vấn

Query expansion có thể tạo nhiều biến thể nhưng không được làm thay đổi phạm vi quyền. Mỗi truy vấn con phải kế thừa security context của request ban đầu.

Ví dụ, một người dùng thuộc tenant **tenant-42** yêu cầu tìm quy định hoàn tiền. Dù mô hình tạo thêm các truy vấn “refund”, “hoàn trả giao dịch” và “chính sách trả lại tiền”, tất cả truy vấn vẫn phải giới hạn trong tenant và nhóm tài liệu mà người dùng được phép xem.

Các nguyên tắc cần giữ:

- Lấy tenant, principal, nhóm và vai trò từ nguồn xác thực đáng tin cậy.
- Tạo filter bắt buộc ở phía máy chủ trước khi fan-out truy vấn.
- Áp dụng filter cho vector search, keyword search và mọi retriever khác.
- Không để mô hình tự chọn collection, namespace hoặc tenant.
- Không dùng metadata hoặc cụm từ do người dùng yêu cầu làm bằng chứng cấp quyền.
- Loại bỏ kết quả không được phép trước reranking, logging, caching và context building.
- Phân vùng cache theo phạm vi quyền và ngữ cảnh truy vấn.

Nếu backend không thể áp dụng một điều kiện ACL bắt buộc, cần dùng chiến lược cô lập hoặc tầng kiểm tra quyền được kiểm soát trước khi nội dung rời khỏi ranh giới dữ liệu. Không được chạy truy vấn rộng rồi chỉ lọc ở bước cuối nếu các kết quả ngoài quyền đã có thể xuất hiện trong thành phần trung gian.

## 11. Ví dụ: mở rộng truy vấn cho thuật ngữ nghiệp vụ

Giả sử người dùng hỏi:

~~~text
Nhân viên có thể xin WFH tối đa bao nhiêu ngày mỗi tháng?
~~~

Kho tài liệu có thể dùng cụm “làm việc từ xa” hoặc “remote work” thay cho “WFH”. Nếu chỉ dùng câu hỏi gốc, hệ thống có thể bỏ lỡ tài liệu được viết theo thuật ngữ chính thức.

Các truy vấn có thể là:

1. Nhân viên được làm việc từ xa tối đa bao nhiêu ngày mỗi tháng?
2. Giới hạn số ngày remote work hàng tháng cho nhân viên là bao nhiêu?
3. Chính sách WFH quy định số ngày làm việc tại nhà tối đa như thế nào?

Mỗi truy vấn tìm kiếm một cách diễn đạt gần nghĩa. Giả sử kết quả:

| Truy vấn | Kết quả chính | Nhận xét |
|---|---|---|
| Câu hỏi gốc | Tài liệu FAQ có từ WFH | Tìm được một phần nội dung |
| Biến thể 1 | Chính sách nhân sự có cụm làm việc từ xa | Bổ sung nguồn chính thức |
| Biến thể 2 | Bài hướng dẫn remote work | Có thể trùng nội dung với biến thể 1 |
| Biến thể 3 | Thông báo nội bộ về WFH | Có thể là phiên bản cũ |

Sau hợp nhất, hệ thống cần loại chunk trùng, kiểm tra metadata phiên bản và ưu tiên tài liệu hiện hành. Nếu biến thể thứ ba chỉ tìm được thông báo cũ, không nên đưa nó vào context chỉ vì nó là một kết quả mới. Số lượng nguồn tăng không đồng nghĩa chất lượng bằng chứng tăng.

## 12. Đo phần đóng góp biên của mỗi biến thể

Thay vì chỉ so sánh truy vấn gốc với toàn bộ tập mở rộng, có thể đo đóng góp của từng biến thể. Điều này cho biết biến thể nào thực sự tìm được bằng chứng mới.

Với mỗi biến thể, ghi nhận:

- Số chunk duy nhất mới được tìm thấy.
- Số chunk liên quan theo nhãn đánh giá.
- Tỷ lệ trùng với kết quả đã có.
- Số token ứng viên được thêm vào.
- Mức cải thiện Recall@K hoặc metric retrieval sau hợp nhất.
- Chi phí và độ trễ phát sinh.

Ví dụ:

| Bước | Số chunk duy nhất mới | Bằng chứng liên quan mới | Tỷ lệ trùng |
|---|---:|---:|---:|
| Truy vấn gốc | 8 | 5 | — |
| Thêm biến thể A | 4 | 2 | 50% |
| Thêm biến thể B | 2 | 0 | 75% |
| Thêm biến thể C | 1 | 0 | 90% |

Trong ví dụ, biến thể A bổ sung hai bằng chứng liên quan. B và C chủ yếu tạo kết quả trùng hoặc không liên quan. Hệ thống có thể dừng sau A nếu mục tiêu chất lượng đã đạt và ngân sách còn lại nên dành cho reranking hoặc generation.

Đây là cách nhìn theo **marginal gain** (mức đóng góp biên): lợi ích của một truy vấn mới cần được so sánh với chi phí tăng thêm của chính truy vấn đó.

## 13. Chiến lược dừng mở rộng và ngân sách truy xuất

Một pipeline có thể đặt các giới hạn rõ ràng:

- Số biến thể tối đa.
- Tổng số lần gọi search.
- Tổng số ứng viên duy nhất.
- Tổng token tối đa dành cho context.
- Ngân sách thời gian cho expansion và retrieval.
- Giới hạn concurrency và retry.

Có thể dừng mở rộng khi:

- Đã có đủ bằng chứng liên quan theo tiêu chí đánh giá.
- Biến thể mới không bổ sung chunk liên quan.
- Tỷ lệ trùng lặp tăng cao.
- Ngân sách token, thời gian hoặc request đã gần hết.
- Truy vấn mới bắt đầu lệch khỏi ý định gốc.

Một cơ chế dừng thích ứng có thể hoạt động theo vòng lặp:

~~~text
Truy vấn gốc
    |
    v
Tìm kiếm và đánh giá kết quả
    |
    v
Đã đủ bằng chứng?
   / \
 Có   Không
 |      |
 Dừng   Tạo biến thể tiếp theo
        |
        v
   Tìm kiếm, dedup và đánh giá
        |
        v
   Còn ngân sách và có lợi ích biên?
       / \
     Có   Không
     |      |
   Lặp     Dừng
~~~

Việc đánh giá “đủ bằng chứng” có thể dựa trên metric đã hiệu chỉnh, tín hiệu của reranker hoặc tiêu chí nghiệp vụ. Không nên dùng một ngưỡng similarity chung cho mọi mô hình và mọi vector store nếu chưa đánh giá.

## 14. Đánh giá expansion trên tập truy vấn chuẩn

Để biết query expansion có hiệu quả, cần chuẩn bị tập câu hỏi có bằng chứng chuẩn (relevance judgments). Mỗi câu hỏi nên có danh sách tài liệu hoặc chunk liên quan và có thể gắn mức độ liên quan.

Tập đánh giá nên bao gồm:

- Câu hỏi dùng từ đồng nghĩa hoặc alias khác với tài liệu.
- Câu hỏi chứa từ viết tắt và tên đầy đủ.
- Câu hỏi bằng ngôn ngữ khác với ngôn ngữ của tài liệu.
- Câu hỏi có thuật ngữ nghiệp vụ riêng.
- Câu hỏi vốn đã rõ để đo xem expansion có làm giảm precision không.
- Câu hỏi không có bằng chứng trong kho.
- Câu hỏi có điều kiện, phủ định, mã và số liệu cần giữ chính xác.

So sánh ít nhất các cấu hình:

| Cấu hình | Cách chạy | Mục đích |
|---|---|---|
| A | Chỉ truy vấn gốc | Baseline |
| B | Truy vấn gốc + 1 biến thể | Đo lợi ích mở rộng nhỏ |
| C | Truy vấn gốc + 2 hoặc 3 biến thể | Đo lợi ích và chi phí tăng thêm |
| D | Expansion + dedup + rank fusion | Đo tác động của hợp nhất |
| E | Expansion có điều kiện và giới hạn ngân sách | Đo hiệu quả vận hành |

Giữ cố định chunking, embedding model, vector store, filter, top K tổng, reranker và model sinh khi so sánh các cấu hình. Nếu thay nhiều thành phần cùng lúc, không thể xác định expansion có phải nguyên nhân làm kết quả thay đổi hay không.

Các chỉ số cần theo dõi:

- Recall@K và Precision@K.
- MRR hoặc nDCG để đánh giá thứ hạng.
- Context precision và context recall.
- Tỷ lệ chunk trùng lặp.
- Số ứng viên duy nhất trên mỗi truy vấn.
- Tỷ lệ biến thể tạo ra bằng chứng liên quan mới.
- Faithfulness và citation correctness của câu trả lời.
- Latency, token, số request và chi phí trên mỗi câu hỏi thành công.

Cần xem xét cả chất lượng retrieval và câu trả lời cuối. Expansion có thể cải thiện recall nhưng làm context rộng hơn; mô hình sinh có thể bị phân tán hoặc chọn nhầm phiên bản tài liệu nếu bước reranking và lọc nguồn không tốt.

## 15. Tối ưu độ trễ và chi phí

Mở rộng truy vấn có thể làm tăng độ trễ tuần tự nếu từng truy vấn được chạy lần lượt. Chạy song song có thể giảm thời gian chờ tổng nhưng làm tăng số request đồng thời và nguy cơ vượt quota.

Một số cách tối ưu:

1. Chỉ kích hoạt expansion cho nhóm truy vấn có nguy cơ bỏ sót do khác thuật ngữ.
2. Ưu tiên từ điển alias và taxonomy có sẵn trước khi gọi LLM.
3. Giới hạn số biến thể và tổng số ứng viên.
4. Chạy song song trong giới hạn concurrency của provider.
5. Dùng timeout và hủy các truy vấn còn lại khi ngân sách đã hết hoặc kết quả đủ tốt.
6. Loại trùng trước reranking để tránh trả chi phí xếp hạng cho cùng một chunk nhiều lần.
7. Giới hạn tổng token context và ưu tiên bằng chứng có nguồn đáng tin cậy.
8. Cache biến thể cho truy vấn ổn định, nhưng phân vùng theo ngữ cảnh và chính sách dữ liệu.
9. Theo dõi chi phí trên mỗi câu trả lời có bằng chứng, không chỉ số request.

Nếu một câu hỏi thường xuyên lặp lại và có các alias ổn định, cache hoặc từ điển có thể giảm số lần gọi LLM. Với câu hỏi phụ thuộc lịch sử hội thoại, không được cache chỉ theo văn bản ngắn vì cùng một câu có thể mang ý nghĩa khác nhau trong các cuộc hội thoại khác nhau.

## 16. Quan sát pipeline và điều tra kết quả kém

Để hiểu expansion đang giúp hay gây nhiễu, cần theo dõi từng bước thay vì chỉ quan sát câu trả lời cuối.

Các thông tin hữu ích:

- Câu hỏi gốc đã được chuẩn hóa hay chưa.
- Số biến thể được sinh và số biến thể bị loại.
- Phiên bản prompt và model expansion.
- Thời gian và token cho bước sinh biến thể.
- Số request retrieval, thời gian từng request và mã lỗi.
- Số ứng viên thô, số ứng viên duy nhất và tỷ lệ trùng.
- Kết quả hợp nhất, thứ hạng và kết quả reranking.
- Số token context cuối cùng.
- Filter tenant/ACL đã được áp dụng ở mọi nhánh.
- Latency, cost và kết quả đánh giá được lấy mẫu.

Không ghi toàn bộ nội dung nhạy cảm hoặc lịch sử hội thoại vào log mặc định. Có thể ghi ID truy vấn, ID chunk, số lượng, mã biến thể, trạng thái và mã lỗi; nếu cần lưu nội dung truy vấn để debug thì phải có chính sách truy cập và thời gian lưu phù hợp.

Khi expansion làm kết quả kém đi, kiểm tra theo thứ tự:

1. Biến thể có còn giữ ý định và điều kiện gốc không?
2. Có biến thể nào bị drift sang chủ đề khác không?
3. Tập kết quả tăng lên chủ yếu do chunk mới hay bản ghi trùng?
4. Bộ hợp nhất có làm mất thứ hạng tốt của truy vấn gốc không?
5. Reranker có ưu tiên đúng bằng chứng và phiên bản không?
6. Context có vượt ngân sách hoặc chứa quá nhiều nguồn không liên quan?
7. Filter bảo mật có được áp dụng nhất quán trên tất cả nhánh không?

Giữ lại truy vấn gốc và nguồn gốc từng kết quả giúp tái hiện lỗi, so sánh với baseline và tắt một biến thể gây hại mà không phải bỏ toàn bộ expansion.

## 17. Những lỗi thiết kế thường gặp

| Lỗi | Hệ quả | Cách khắc phục |
|---|---|---|
| Sinh quá nhiều biến thể | Tăng request, latency và chi phí | Đặt giới hạn số truy vấn và ngân sách |
| Biến thể đi xa câu hỏi gốc | Thu về nhiều tài liệu không liên quan | Kiểm tra semantic drift và giữ điều kiện |
| Không giữ truy vấn gốc | Có thể mất kết quả tốt nhất của baseline | Bao gồm truy vấn gốc trong quá trình hợp nhất |
| Nối kết quả mà không dedup | Chunk lặp chiếm context | Khử trùng lặp theo ID ổn định |
| Dùng điểm similarity từ nhiều truy vấn như cùng thang đo | Xếp hạng không nhất quán | Dùng rank fusion hoặc chuẩn hóa có đánh giá |
| Top K lớn cho mọi biến thể | Candidate pool phình nhanh | Chia ngân sách K hoặc giới hạn ứng viên tổng |
| Chỉ đo recall | Context có thể chứa nhiều nhiễu | Đo precision, context quality và answer quality |
| Mở rộng không áp dụng ACL đồng nhất | Có thể lộ dữ liệu qua một nhánh tìm kiếm | Áp dụng filter bắt buộc cho mọi truy vấn |
| Cache không xét ngữ cảnh | Dùng sai biến thể cho câu hỏi khác | Phân vùng cache theo context và phiên bản |
| Không đo lợi ích biên | Tiếp tục truy vấn dù không có bằng chứng mới | Theo dõi marginal gain và dừng thích ứng |

## 18. Checklist triển khai query expansion

Trước khi đưa expansion vào pipeline Spring AI RAG, hãy xác minh:

- Đã xác định rõ vấn đề retrieval mà expansion cần giải quyết.
- Có baseline chỉ dùng câu hỏi gốc để so sánh.
- Chiến lược mở rộng phù hợp với nguồn thuật ngữ và kiểu truy vấn.
- Số lượng biến thể có giới hạn và giữ cùng ý định tìm kiếm.
- Chủ thể, phủ định, điều kiện, thời gian, mã và con số được bảo toàn.
- Truy vấn gốc được giữ trong tập kết quả.
- Mọi nhánh retrieval áp dụng cùng tenant, ACL và filter bắt buộc.
- Kết quả được dedup và hợp nhất trước khi tạo context.
- Có giới hạn top K, số ứng viên, concurrency, latency và token context.
- Có tiêu chí dừng khi lợi ích biên thấp hoặc ngân sách cạn.
- Đánh giá cả Recall@K, Precision@K, thứ hạng, context và câu trả lời.
- Theo dõi số truy vấn, tỷ lệ trùng, latency và cost trong production.
- Cache và log tuân thủ chính sách bảo vệ dữ liệu.

Query expansion giúp RAG tìm được nhiều cách diễn đạt của cùng một nhu cầu và có thể tăng độ bao phủ bằng chứng. Lợi ích đó chỉ bền vững khi số biến thể được kiểm soát, kết quả trùng được loại bỏ, thứ hạng được hợp nhất hợp lý và mọi truy vấn giữ nguyên phạm vi bảo mật. Trong Spring AI, hãy xem expansion là một bước retrieval có ngân sách: chỉ mở rộng khi dữ liệu đánh giá cho thấy bằng chứng mới đáng giá hơn chi phí và nhiễu mà nó tạo ra.
