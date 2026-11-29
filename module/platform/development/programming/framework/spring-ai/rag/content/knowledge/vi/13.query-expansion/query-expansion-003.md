# Giữ hoặc loại truy vấn gốc theo mục tiêu thử nghiệm

Khi dùng query expansion trong ứng dụng Retrieval-Augmented Generation (RAG), một quyết định nhỏ có thể làm thay đổi cả tập tài liệu được tìm thấy: có đưa câu hỏi ban đầu của người dùng vào danh sách truy vấn hay chỉ dùng các biến thể do mô hình tạo ra? Trong Spring AI, `MultiQueryExpander` hỗ trợ lựa chọn này qua cấu hình `includeOriginal`.

Giữ truy vấn gốc giúp bảo toàn cách diễn đạt, thuật ngữ, mã định danh và điều kiện mà người dùng thực sự cung cấp. Loại truy vấn gốc có thể hữu ích khi các biến thể được tạo ra đã diễn đạt rõ hơn ý định hoặc khi muốn giới hạn số lượt tìm kiếm. Không có lựa chọn nào luôn tốt hơn. Quyết định cần dựa trên loại câu hỏi, cách retriever hoạt động, ngân sách truy xuất và kết quả đo trên bộ dữ liệu đánh giá.

Trong module `SPRING_AI_RAG`, pipeline kết hợp nạp tài liệu, embedding, vector store, truy xuất và bổ sung ngữ cảnh cho mô hình ngôn ngữ. Vì vậy, thử nghiệm `includeOriginal` cần đánh giá tác động từ truy vấn đến chất lượng bằng chứng, citation, câu trả lời, độ trễ và chi phí. Chỉ nhìn câu trả lời của một vài ví dụ chưa đủ để kết luận.

## Truy vấn gốc làm nhiệm vụ gì?

Truy vấn gốc là câu hỏi người dùng gửi đến hệ thống sau những bước tiền xử lý được phép như chuẩn hóa khoảng trắng hoặc loại ký tự điều khiển. Nó chứa ý định và các chi tiết do người dùng lựa chọn: tên sản phẩm, mã lỗi, tên API, con số, mốc thời gian, điều kiện phủ định, phạm vi áp dụng hoặc cách gọi riêng trong tổ chức.

Query expansion tạo thêm cách diễn đạt để tăng khả năng khớp với tài liệu. Ví dụ, câu hỏi:

> Làm sao giảm câu trả lời bịa trong RAG?

có thể được mở rộng thành:

- Làm thế nào để hạn chế hallucination trong hệ thống RAG?
- Làm sao bảo đảm câu trả lời được grounding bằng tài liệu truy xuất?
- Cần kiểm tra mức độ bám sát bằng chứng và citation như thế nào?

Các biến thể này mở rộng vốn từ và góc tiếp cận. Tuy nhiên, chúng có thể không giữ nguyên một chi tiết đặc biệt của câu hỏi gốc. Nếu người dùng hỏi “Lỗi RAG-1042 xuất hiện sau bản phát hành 2.7.1 vì sao?”, một biến thể tổng quát như “Các lỗi truy xuất thường gặp trong RAG là gì?” có thể làm mất mã lỗi và phiên bản cụ thể.

Truy vấn gốc vì vậy là một điểm neo cho ý định và chi tiết. Những biến thể do LLM tạo ra là các cách tiếp cận bổ sung, cần được kiểm tra để không mở rộng hoặc thay đổi câu hỏi ngoài ý muốn.

## includeOriginal trong MultiQueryExpander

Spring AI có `QueryExpander` để chuyển một `Query` thành danh sách truy vấn. `MultiQueryExpander` là một triển khai dùng mô hình chat tạo các biến thể ngữ nghĩa. Builder cho phép chỉ định số truy vấn cần tạo và có đưa truy vấn gốc vào kết quả hay không.

Ví dụ cấu hình tường minh để giữ câu hỏi ban đầu:

~~~java
MultiQueryExpander expanderWithOriginal = MultiQueryExpander.builder()
        .chatClientBuilder(chatClientBuilder)
        .numberOfQueries(3)
        .includeOriginal(true)
        .build();

List<Query> queriesWithOriginal =
        expanderWithOriginal.expand(new Query(question));
~~~

Khi `includeOriginal(true)`, danh sách trả về có truy vấn gốc cùng các biến thể được tạo. Cấu hình loại truy vấn gốc:

~~~java
MultiQueryExpander expanderWithoutOriginal = MultiQueryExpander.builder()
        .chatClientBuilder(chatClientBuilder)
        .numberOfQueries(3)
        .includeOriginal(false)
        .build();

List<Query> queriesWithoutOriginal =
        expanderWithoutOriginal.expand(new Query(question));
~~~

Khi `includeOriginal(false)`, danh sách chỉ chứa các truy vấn mở rộng. Nên đặt giá trị rõ ràng trong cấu hình thay vì phụ thuộc vào mặc định của phiên bản thư viện. `numberOfQueries` xác định số lượng biến thể yêu cầu tạo; khi giữ truy vấn gốc, danh sách có thêm truy vấn đó. Hãy quan sát danh sách thực tế trong phiên bản Spring AI đang sử dụng để xác nhận số phần tử, thứ tự và nội dung.

`QueryExpander` chỉ chuẩn bị các truy vấn. Retriever mới là thành phần dùng chúng để tìm `Document`. Do đó, thay đổi `includeOriginal` không trực tiếp thay đổi embedding model, vector index hay prompt sinh; nó thay đổi những chuỗi truy vấn được gửi vào bước retrieval.

## Khi nào nên giữ truy vấn gốc?

Giữ truy vấn gốc thường là lựa chọn an toàn khi câu hỏi chứa thông tin có giá trị định danh hoặc ràng buộc phạm vi:

- **Mã và tên chính xác:** mã lỗi, mã giao dịch, tên class, method, API, phiên bản, tên dịch vụ hoặc mã cấu hình.
- **Số liệu và mốc thời gian:** ngưỡng, số phiên bản, ngày hiệu lực, khoảng thời gian hoặc số lượng.
- **Điều kiện và phủ định:** “chỉ khi”, “ngoại trừ”, “không được”, “trước khi”, “trong môi trường production”.
- **Thuật ngữ nội bộ:** tên gọi riêng mà mô hình có thể không biết hoặc diễn đạt lại không chính xác.
- **Câu hỏi ngắn, rõ:** truy vấn gốc đã chứa đủ thực thể và ý định, không cần viết lại để hiểu.

Truy vấn gốc cũng có ích khi retriever dùng hybrid search hoặc kết hợp tìm kiếm từ khóa với vector. Các từ chính xác trong câu hỏi có thể giúp lexical search tìm đúng mã hoặc cụm từ mà embedding không ưu tiên. Với tìm kiếm vector thuần túy, truy vấn gốc vẫn có thể mang tín hiệu ngữ nghĩa hữu ích, nhưng mức đóng góp cần được đo.

Ví dụ, với câu hỏi “Spring AI 1.0.0 gọi VectorStore.similaritySearch trả về score theo chiều nào?”, các biến thể có thể làm rõ ngữ cảnh API, nhưng câu gốc chứa phiên bản, method và vấn đề chính xác. Loại câu gốc có thể khiến retriever mất những tín hiệu này nếu các biến thể không giữ lại đầy đủ.

## Khi nào có thể thử loại truy vấn gốc?

Loại truy vấn gốc có thể đáng thử trong các tình huống:

- Câu hỏi được viết dài, lặp ý hoặc có nhiều từ đệm; các biến thể ngắn gọn có thể tìm tốt hơn.
- Người dùng dùng cách diễn đạt không trùng với thuật ngữ trong kho tri thức và mô hình tạo được các cách gọi gần với tài liệu.
- Một câu hỏi có nhiều khía cạnh, các biến thể tách rõ từng khía cạnh để tìm bằng chứng riêng.
- Truy vấn gốc có lỗi chính tả hoặc cách viết không chuẩn, còn các biến thể sửa lại mà vẫn giữ nguyên thực thể và ý định.
- Ngân sách giới hạn số lần gọi retrieval và thử nghiệm cho thấy truy vấn gốc đóng góp rất ít tài liệu hữu ích.

Loại truy vấn gốc không nên được dùng như cách giảm chi phí mặc định. Nếu biến thể không bảo toàn mã, tên riêng, phủ định hoặc điều kiện, hệ thống có thể giảm recall ở những trường hợp quan trọng. Trước khi bỏ truy vấn gốc, hãy xác minh các biến thể vẫn chứa mọi thực thể và ràng buộc cần thiết.

## So sánh hai cấu hình

Giả sử một câu hỏi được mở rộng thành ba biến thể. Hai cấu hình có thể được mô tả như sau:

| Cấu hình | Danh sách truy vấn | Lợi ích có thể có | Rủi ro cần đo |
|---|---|---|---|
| Giữ truy vấn gốc | Câu gốc + 3 biến thể | Bảo toàn tín hiệu chính xác, tăng khả năng tìm thấy tài liệu chỉ khớp cách diễn đạt ban đầu | Thêm một lượt retrieval, tăng ứng viên trùng và chi phí |
| Loại truy vấn gốc | 3 biến thể | Giảm số lượt tìm kiếm, tập trung vào cách diễn đạt đã được mở rộng | Mất mã, thực thể, điều kiện hoặc sắc thái có trong câu gốc |

Không nên so sánh chỉ bằng tổng số kết quả. Một truy vấn có thể trả về nhiều `Document` nhưng phần lớn là trùng hoặc không liên quan. Cần quan sát số tài liệu duy nhất, tài liệu liên quan, thứ hạng, mức độ bao phủ bằng chứng và chất lượng context sau hợp nhất.

### Hai mục tiêu thử nghiệm khác nhau

Có hai cách đặt ngân sách, tùy câu hỏi nghiên cứu:

1. **Đánh giá tác động khi triển khai thực tế:** giữ cùng số biến thể được tạo, sau đó bật/tắt truy vấn gốc. Cấu hình giữ gốc có thêm một lượt retrieval. Kết quả cho biết lợi ích và chi phí thực tế của việc thêm truy vấn.
2. **So sánh trong cùng ngân sách retrieval:** giữ tổng số lượt tìm kiếm bằng nhau giữa hai cấu hình. Có thể giảm số biến thể ở cấu hình giữ gốc hoặc điều chỉnh số biến thể ở cấu hình loại gốc. Kết quả cho biết cách phân bổ cùng một ngân sách truy vấn có hiệu quả hơn.

Hai thử nghiệm trả lời hai câu hỏi khác nhau. Nếu không ghi rõ ngân sách, có thể kết luận nhầm rằng việc giữ truy vấn gốc làm chất lượng tăng chỉ vì cấu hình đó được phép thực hiện nhiều lượt tìm kiếm hơn.

## Thiết kế thử nghiệm có kiểm soát

### 1. Xây dựng tập câu hỏi có nhãn

Chuẩn bị một bộ câu hỏi đại diện cho cách người dùng thực sự tương tác. Mỗi câu hỏi nên có:

- Nội dung truy vấn gốc.
- Các tài liệu hoặc chunk được đánh dấu là liên quan.
- Những thực thể, mã, con số, điều kiện hoặc từ phủ định phải được giữ nguyên.
- Phạm vi quyền hoặc tenant của người hỏi nếu dữ liệu có phân vùng.
- Đáp án kỳ vọng và nguồn hỗ trợ để đánh giá câu trả lời cuối.

Tập đánh giá cần có câu hỏi tự nhiên, câu hỏi chứa mã định danh, câu hỏi có tên phiên bản, câu hỏi nhiều điều kiện, câu hỏi mơ hồ, câu hỏi đa ngôn ngữ và câu hỏi không có bằng chứng trong kho.

### 2. Cố định các yếu tố còn lại

Giữa hai cấu hình, giữ nguyên:

- Bộ tài liệu và phiên bản vector index.
- `EmbeddingModel`, cấu hình query/document và metric tìm kiếm.
- Retriever, filter metadata, ngưỡng similarity và chính sách `topK`.
- Prompt dùng để tạo biến thể, chat model, temperature và các tham số sinh.
- Chính sách deduplication, join, rerank và dựng context.
- Model sinh câu trả lời cùng prompt cuối.

Nếu đồng thời thay embedding model, `topK`, reranker hoặc prompt, không thể xác định khác biệt đến từ `includeOriginal` hay từ thay đổi khác.

### 3. Kiểm soát biến thiên của LLM

Mô hình tạo truy vấn có thể sinh các biến thể khác nhau giữa các lần chạy. Để so sánh công bằng, nên:

- Dùng cùng model, prompt và tham số cho cả hai cấu hình.
- Chọn temperature thấp để giảm biến thiên không cần thiết.
- Lưu các truy vấn đã sinh cùng phiên bản cấu hình.
- Trong thử nghiệm cô lập tác động của truy vấn gốc, sinh biến thể một lần rồi tạo hai tập: một tập thêm câu gốc và một tập bỏ câu gốc.
- Chạy nhiều lượt hoặc nhiều mẫu khi cần đo độ ổn định.

Khi thử nghiệm trực tiếp hai giá trị `includeOriginal`, có thể có biến thiên từ LLM ngoài khác biệt do truy vấn gốc. Vì vậy, việc lưu và tái sử dụng cùng danh sách biến thể giúp phân biệt tác động của danh sách truy vấn với tác động ngẫu nhiên của bước sinh biến thể.

### 4. Ghi nhận dữ liệu trung gian

Với mỗi câu hỏi và cấu hình, ghi nhận:

- Truy vấn gốc và các biến thể thực tế.
- Số lượt retrieval đã thực hiện.
- Số `Document` mỗi truy vấn trả về.
- ID tài liệu duy nhất sau deduplication.
- Tài liệu liên quan có xuất hiện hay không và thứ hạng của chúng.
- Score do retriever cung cấp, nếu có, cùng nguồn và metric.
- Các tài liệu bị loại ở bước join hoặc post-processing.
- Context cuối cùng, token đầu vào và citation được gắn vào câu trả lời.

Không nên ghi toàn bộ nội dung nhạy cảm vào log. Có thể lưu ID chunk, mã băm, số lượng và metadata đã được phép quan sát; chỉ lưu nội dung khi có mục đích, quyền truy cập và thời hạn lưu phù hợp.

## Chỉ số để quyết định

Đánh giá ở nhiều tầng để biết truy vấn gốc đóng góp vào đâu.

| Tầng | Chỉ số | Ý nghĩa |
|---|---|---|
| Query expansion | Tỷ lệ biến thể giữ đúng thực thể và điều kiện | Mô hình có bảo toàn ý định khi viết lại không? |
| Retrieval | Recall@K | Có tìm thấy các tài liệu/chunk liên quan không? |
| Retrieval | Precision@K | Bao nhiêu kết quả trong top K thực sự liên quan? |
| Ranking | MRR, nDCG | Tài liệu quan trọng có được xếp ở vị trí hữu ích không? |
| Deduplication | Số tài liệu duy nhất và tỷ lệ trùng | Thêm truy vấn gốc có chỉ tạo kết quả lặp không? |
| Context | Evidence coverage và token count | Context cuối có giữ đủ bằng chứng trong ngân sách không? |
| Generation | Grounded answer rate, citation accuracy | Câu trả lời có dựa đúng vào nguồn được đưa vào không? |
| Vận hành | Latency p50/p95, số lượt retrieval, chi phí | Lợi ích có xứng với thời gian và chi phí không? |

Recall@K cho biết các tài liệu liên quan có được tìm thấy trong K kết quả; Precision@K cho biết mức nhiễu trong danh sách. MRR và nDCG phản ánh chất lượng thứ hạng. Những chỉ số này cần bộ truy vấn có nhãn và tiêu chí liên quan nhất quán.

Ngoài điểm trung bình, cần phân tích theo nhóm câu hỏi. Một cấu hình có thể cải thiện truy vấn diễn đạt tự nhiên nhưng làm giảm đáng kể recall cho câu hỏi chứa mã lỗi hoặc phiên bản. Trung bình toàn tập có thể che khuất lỗi ở nhóm quan trọng.

## Ví dụ: truy vấn chứa mã lỗi và phiên bản

Giả sử người dùng hỏi:

> Vì sao dịch vụ payment-gateway báo lỗi RAG-1042 sau khi nâng Spring AI lên 1.0.0?

Các biến thể có thể là:

- Nguyên nhân lỗi RAG-1042 trong payment-gateway sau khi nâng cấp Spring AI 1.0.0.
- Cách chẩn đoán lỗi tích hợp RAG trong dịch vụ thanh toán sau nâng cấp framework.
- Các thay đổi tương thích có thể gây lỗi truy xuất sau khi nâng phiên bản Spring AI.

Các biến thể giúp mở rộng ngữ cảnh, nhưng biến thể thứ hai có thể bỏ mã lỗi; biến thể thứ ba có thể chuyển trọng tâm sang tương thích chung. Nếu loại truy vấn gốc, retriever có thể không tìm thấy issue hoặc log chỉ chứa chuỗi RAG-1042.

Trong trường hợp này, giữ câu gốc có khả năng hữu ích cho lexical search hoặc hybrid search. Có thể dùng các biến thể để tìm thêm tài liệu giải thích nguyên nhân và cách khắc phục. Khi đánh giá, cần xác nhận kết quả có chứa đúng mã lỗi và phiên bản, không chỉ có nội dung chung về lỗi RAG.

## Ví dụ: truy vấn dài và lặp ý

Người dùng có thể nhập:

> Tôi đang làm hệ thống RAG, đôi lúc chatbot trả lời những điều không có trong tài liệu, tôi muốn tìm hiểu xem làm cách nào để hạn chế việc chatbot tự nghĩ ra câu trả lời không có căn cứ trong kho tri thức?

Mô hình có thể tạo các biến thể cô đọng:

- Cách giảm hallucination trong hệ thống RAG.
- Các kỹ thuật grounding câu trả lời theo tài liệu truy xuất.
- Cách xử lý khi context không có đủ bằng chứng để trả lời.

Nếu các biến thể giữ đúng ý định, truy vấn gốc dài và lặp có thể đóng góp ít kết quả mới. Loại câu gốc có thể giảm một lượt retrieval mà không ảnh hưởng đáng kể đến recall. Tuy nhiên, kết luận phải dựa trên tập câu hỏi đủ lớn và có nhóm truy vấn dài tương tự.

## Tích hợp cấu hình vào ứng dụng

Có thể đưa lựa chọn giữ hoặc loại truy vấn gốc thành cấu hình để thử nghiệm và triển khai theo từng nhóm người dùng hoặc loại câu hỏi:

~~~java
@Configuration
public class RagQueryExpansionConfiguration {

    @Bean
    MultiQueryExpander multiQueryExpander(
            ChatClient.Builder chatClientBuilder,
            RagProperties properties) {

        return MultiQueryExpander.builder()
                .chatClientBuilder(chatClientBuilder)
                .numberOfQueries(properties.numberOfQueries())
                .includeOriginal(properties.includeOriginal())
                .build();
    }
}
~~~

Ví dụ `RagProperties` là cấu hình do ứng dụng định nghĩa. Có thể khai báo trong properties:

~~~yaml
rag:
  query-expansion:
    number-of-queries: 3
    include-original: true
~~~

Tên property và lớp `RagProperties` phụ thuộc thiết kế ứng dụng; chúng không phải cấu hình tự động có sẵn của Spring AI. Giá trị `true` ở đây là một điểm bắt đầu thận trọng, cần được thay đổi theo kết quả đánh giá của hệ thống.

Không nên đổi cấu hình toàn cục ngay khi thấy một vài câu hỏi có kết quả tốt hơn. Có thể triển khai feature flag hoặc cấu hình theo nhóm truy vấn, sau đó quan sát chất lượng và chi phí trong giai đoạn thử nghiệm. Nếu phân loại truy vấn bằng rule hoặc model, cần tránh để bước phân loại làm mất chi tiết hoặc mở rộng quyền truy cập.

## Bảo toàn ý định và kiểm soát quyền truy cập

Query expansion không phải cơ chế phân quyền. Dù giữ hay loại câu gốc, mọi truy vấn mở rộng phải chạy với cùng danh tính, tenant và ACL đã xác thực của người dùng. Không để nội dung do LLM sinh tự thay đổi metadata filter hoặc phạm vi dữ liệu được phép tìm.

Các biến thể cũng cần bảo toàn phủ định và điều kiện. “Tài khoản không có quyền quản trị có được phép truy cập không?” không tương đương với “Tài khoản có quyền quản trị được truy cập như thế nào?”. Nếu biến thể làm mất từ phủ định hoặc điều kiện, retrieval có thể trả về tài liệu sai chủ đề. Hãy kiểm tra các thực thể và ràng buộc quan trọng trước khi dùng truy vấn được sinh.

Nếu câu hỏi chứa dữ liệu cá nhân, bí mật hoặc mã nội bộ, cần áp dụng chính sách gửi dữ liệu đến chat model dùng để expansion. Log truy vấn cần được bảo vệ và tối thiểu hóa. Cũng cần giới hạn số biến thể, timeout và retry để một câu hỏi không tạo ra số lượng truy xuất không kiểm soát.

## Các lỗi thử nghiệm thường gặp

| Lỗi | Vì sao kết luận sai | Cách khắc phục |
|---|---|---|
| So sánh hai cấu hình với số lượt retrieval khác nhau nhưng không ghi ngân sách | Không tách được lợi ích của truy vấn gốc khỏi lợi ích do có thêm lượt tìm | Chạy cả thử nghiệm vận hành và thử nghiệm cùng ngân sách |
| Mỗi cấu hình sinh biến thể ở một lần gọi LLM khác nhau | Khác biệt có thể đến từ biến thể ngẫu nhiên | Lưu và tái sử dụng cùng tập biến thể khi cô lập tác động |
| Chỉ đánh giá câu trả lời cuối | Không biết truy vấn gốc có cải thiện retrieval hay context không | Ghi lại kết quả trung gian ở từng tầng |
| Chỉ dùng câu hỏi tự nhiên, không có mã hoặc số liệu | Bỏ sót trường hợp cần khớp chính xác | Bổ sung mã lỗi, tên API, phiên bản, ngày và điều kiện |
| Chỉ nhìn score similarity | Score không phải xác suất đúng và có thể khác thang giữa cấu hình | Dùng nhãn liên quan và chỉ số xếp hạng |
| Chỉ xem điểm trung bình | Nhóm truy vấn quan trọng có thể suy giảm | Phân tích theo loại câu hỏi và mức độ quan trọng |
| Loại truy vấn gốc để giảm chi phí mà không đo recall | Có thể bỏ mất tài liệu chỉ khớp câu hỏi ban đầu | Đo đóng góp biên của truy vấn gốc trước khi quyết định |

## Quy trình ra quyết định

1. Xác định nhóm câu hỏi và mục tiêu: tăng recall, tăng độ chính xác, giảm độ trễ hay giới hạn chi phí.
2. Tạo tập đánh giá có nhãn, bao gồm câu hỏi có thực thể, mã, số liệu và điều kiện.
3. Sinh một tập biến thể ổn định để so sánh hai danh sách có và không có câu gốc.
4. Chạy retrieval với cùng index, embedding, filter, metric và chính sách xếp hạng.
5. Đánh giá theo cả ngân sách vận hành thực tế và ngân sách truy vấn cố định.
6. So sánh recall, precision, thứ hạng, context coverage, citation, answer quality, latency và cost.
7. Phân tích kết quả theo từng nhóm câu hỏi; chỉ loại câu gốc khi phần đóng góp của nó thấp và rủi ro mất chi tiết đã được kiểm soát.
8. Triển khai theo cấu hình có thể quan sát và quay lại, rồi tiếp tục theo dõi khi dữ liệu hoặc model thay đổi.

## Checklist triển khai

- Đặt `includeOriginal` tường minh trong cấu hình `MultiQueryExpander`.
- Kiểm tra danh sách truy vấn thực tế thay vì suy luận từ cấu hình.
- Giữ truy vấn gốc khi có mã, tên riêng, phiên bản, số liệu hoặc điều kiện quan trọng cho đến khi thử nghiệm chứng minh có thể bỏ.
- Không loại câu gốc chỉ để giảm số lượt tìm kiếm nếu chưa đo recall và chất lượng bằng chứng.
- Cố định model, prompt, temperature và tập biến thể trong thử nghiệm so sánh.
- Phân biệt đánh giá vận hành thực tế với đánh giá trong cùng ngân sách retrieval.
- Ghi lại tài liệu duy nhất, thứ hạng, context, citation, độ trễ và chi phí.
- Phân tích theo nhóm câu hỏi thay vì chỉ dùng một điểm trung bình.
- Giữ nguyên tenant filter, ACL và chính sách bảo vệ dữ liệu cho mọi truy vấn mở rộng.
- Triển khai thay đổi qua cấu hình hoặc feature flag để có thể theo dõi và quay lại.

Giữ truy vấn gốc bảo toàn tín hiệu do người dùng cung cấp và thường là lựa chọn phù hợp khi câu hỏi chứa chi tiết chính xác. Loại truy vấn gốc có thể tiết kiệm một lượt retrieval khi các biến thể đã đủ tốt. Thử nghiệm có kiểm soát, đo cả chất lượng bằng chứng lẫn chi phí và phân tích theo loại câu hỏi sẽ giúp chọn cấu hình `includeOriginal` phù hợp với ứng dụng Spring AI RAG.
