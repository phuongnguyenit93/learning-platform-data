# RewriteQueryTransformer cho câu hỏi dài, mơ hồ hoặc nhiều nhiễu

Trong ứng dụng Retrieval-Augmented Generation (RAG), chất lượng truy xuất phụ thuộc nhiều vào cách câu hỏi được diễn đạt. Người dùng thường viết một đoạn dài có cả bối cảnh, lịch sử trao đổi, cảm xúc, nhiều yêu cầu phụ hoặc đại từ chưa rõ đối tượng. Cũng có câu hỏi ngắn nhưng thiếu tên khái niệm, dùng từ địa phương hoặc chứa lỗi gõ. Nếu đưa nguyên văn mọi câu hỏi vào tìm kiếm vector, hệ thống có thể tập trung vào phần diễn đạt phụ và bỏ lỡ nhu cầu thông tin chính.

**RewriteQueryTransformer** trong Spring AI hỗ trợ viết lại truy vấn bằng mô hình ngôn ngữ để câu hỏi rõ ràng và phù hợp hơn với việc tìm kiếm. Transformer có thể rút gọn câu dài, làm rõ cách diễn đạt và chuẩn hóa truy vấn dựa trên ngữ cảnh được cung cấp. Tuy nhiên, một truy vấn được viết lại chỉ là đầu vào tìm kiếm mới. Nó không phải bằng chứng, không được tự tạo quyền truy cập và không được làm thay đổi điều người dùng thực sự muốn biết.

Trong module **SPRING_AI_RAG**, cần đặt RewriteQueryTransformer ở đúng vị trí của pipeline, xác định rõ thông tin nào được phép dùng để viết lại, bảo toàn các điều kiện quan trọng và đo xem việc rewrite có thực sự cải thiện retrieval hay không.

## 1. Vì sao cần viết lại truy vấn?

Embedding và tìm kiếm từ khóa đều nhận văn bản truy vấn làm đầu vào. Một câu hỏi dài có thể chứa nhiều thành phần không giúp xác định tài liệu cần tìm:

- Lời chào, lời cảm ơn hoặc câu dẫn nhập.
- Mô tả tình huống quá dài trước khi nêu câu hỏi.
- Lịch sử trao đổi được lặp lại.
- Nhiều câu hỏi nhỏ được ghép trong một đoạn.
- Đại từ như “nó”, “cái đó”, “phần này” chưa rõ đối tượng.
- Cách diễn đạt vòng vo, lỗi chính tả hoặc thuật ngữ không nhất quán.

Ví dụ:

~~~text
Chào bạn, tuần trước mình có hỏi về hệ thống phê duyệt chi phí,
hiện tại bên mình đang chuẩn bị áp dụng cho nhóm vận hành và có
một số người mới chưa hiểu rõ quy định. Trong tài liệu nội bộ,
phần nào nói về việc trưởng phòng có thể duyệt tối đa bao nhiêu
và nếu khoản chi cao hơn mức đó thì phải chuyển cho ai?
~~~

Nhu cầu tìm kiếm cốt lõi là hạn mức phê duyệt của trưởng phòng và cấp phê duyệt tiếp theo khi vượt hạn mức. Nếu embedding cả đoạn dài, những cụm từ như “người mới”, “nhóm vận hành” hoặc “tuần trước” có thể làm phân tán tín hiệu truy xuất nếu chúng không liên quan đến nội dung tài liệu.

Một bản viết lại phù hợp có thể là:

~~~text
Hạn mức phê duyệt chi phí tối đa của trưởng phòng là bao nhiêu?
Khoản chi vượt hạn mức này phải chuyển cho cấp nào phê duyệt?
~~~

Bản viết lại giữ hai ý cần tra cứu, loại phần dẫn nhập và chuyển câu hỏi thành dạng có thể đối chiếu với tài liệu. Đây là mục tiêu chính của query rewriting: làm truy vấn rõ hơn cho bước tìm kiếm mà không thêm giả định không có căn cứ.

## 2. RewriteQueryTransformer làm gì?

RewriteQueryTransformer là một thành phần biến đổi truy vấn trong nhóm query transformation của Spring AI. Nó nhận một Query, sử dụng mô hình chat để tạo cách diễn đạt mới, rồi trả về một Query đã được viết lại. Ứng dụng dùng nội dung truy vấn mới cho bước retrieval tiếp theo.

Luồng khái quát:

~~~text
Câu hỏi gốc
    |
    v
Query ban đầu
    |
    v
RewriteQueryTransformer
    |
    +---- Prompt hướng dẫn viết lại
    |
    +---- Chat model
    |
    v
Query đã viết lại
    |
    v
Embedding truy vấn / keyword search
    |
    v
Retriever và các bước xử lý kết quả
~~~

Transformer không trực tiếp xác minh sự thật trong câu hỏi và cũng không biết tài liệu nào là nguồn đúng nếu chưa có bước truy xuất. Nó chỉ tạo ra một cách biểu diễn truy vấn khác dựa trên đầu vào và hướng dẫn. Vì vậy, ứng dụng cần kiểm tra đầu ra và tiếp tục dựa vào tài liệu được truy xuất để trả lời.

Có thể xem đầu vào và đầu ra theo ba thành phần:

| Thành phần | Vai trò |
|---|---|
| Câu hỏi gốc | Giữ nguyên ý định, điều kiện và cách người dùng nêu vấn đề |
| Ngữ cảnh hội thoại được phép | Giúp giải quyết tham chiếu như “mức đó”, “chính sách này” khi có căn cứ |
| Câu hỏi viết lại | Diễn đạt nhu cầu tìm kiếm rõ, ngắn và có các thuật ngữ cần thiết |

Không phải mọi câu hỏi đều cần rewrite. Một truy vấn ngắn, rõ ràng và chứa đúng thuật ngữ có thể được chuyển thẳng tới retriever. Thêm một lần gọi chat model cho mọi câu hỏi có thể tăng độ trễ và chi phí mà không đem lại lợi ích tương xứng.

## 3. Phân biệt rewrite với các kiểu biến đổi truy vấn khác

Trong RAG, nhiều kỹ thuật có thể làm thay đổi đầu vào tìm kiếm nhưng mục đích của chúng khác nhau.

| Kỹ thuật | Mục tiêu | Kết quả điển hình |
|---|---|---|
| Rewrite query | Diễn đạt lại cùng một nhu cầu tìm kiếm rõ hơn | Một truy vấn thay thế hoặc chuẩn hóa |
| Query expansion | Tạo thêm các cách diễn đạt hoặc truy vấn liên quan | Nhiều truy vấn để tăng khả năng bao phủ |
| Query decomposition | Chia câu hỏi phức tạp thành các câu hỏi nhỏ độc lập | Nhiều truy vấn con |
| Query compression | Rút gọn lịch sử hoặc truy vấn dài nhưng giữ thông tin cần thiết | Một biểu diễn ngắn hơn |
| HyDE | Tạo văn bản giả định có dạng câu trả lời để hỗ trợ tìm kiếm | Đoạn văn giả định được embedding để tìm bằng chứng |
| Translation | Chuyển truy vấn sang ngôn ngữ phù hợp với kho tài liệu | Truy vấn ở ngôn ngữ đích |

RewriteQueryTransformer phù hợp khi ý định cơ bản đã xác định nhưng cách diễn đạt gây khó cho retrieval. Nếu người dùng hỏi ba vấn đề độc lập, chỉ rewrite thành một câu dài có thể không giải quyết được việc truy xuất đủ bằng chứng. Khi đó, query decomposition hoặc query expansion có thể phù hợp hơn.

Ví dụ:

~~~text
Câu hỏi:
So sánh chính sách nghỉ phép của nhân viên thử việc và nhân viên
chính thức, cho biết số ngày nghỉ, điều kiện hưởng và người phê duyệt.
~~~

Một bản rewrite duy nhất có thể giữ nguyên câu hỏi so sánh. Nhưng nếu kho tài liệu lưu các chính sách ở những phần khác nhau, ứng dụng có thể cần ba truy vấn con:

1. Số ngày nghỉ và điều kiện nghỉ phép của nhân viên thử việc.
2. Số ngày nghỉ và điều kiện nghỉ phép của nhân viên chính thức.
3. Người có thẩm quyền phê duyệt yêu cầu nghỉ phép theo từng nhóm.

Việc chọn transformer cần dựa trên cấu trúc câu hỏi và cách tri thức được lưu trữ.

## 4. Nhận diện câu hỏi dài, mơ hồ và nhiều nhiễu

Trước khi gọi mô hình rewrite, ứng dụng nên nhận diện kiểu vấn đề mà truy vấn đang gặp. Có thể dùng quy tắc đơn giản, bộ phân loại hoặc quyết định từ pipeline. Không cần tạo một hệ thống phân loại phức tạp nếu truy vấn ngắn và rõ đã chiếm phần lớn lưu lượng.

### Câu hỏi dài

Câu hỏi dài thường có bối cảnh, nhiều mệnh đề và câu hỏi chính nằm ở cuối hoặc bị lẫn trong đoạn mô tả. Rewrite cần xác định mục tiêu tra cứu và giữ những chi tiết ảnh hưởng đến câu trả lời.

Ví dụ:

~~~text
Bên mình đang chuyển từ quy trình cũ sang quy trình mới, tài liệu
có nhắc tới việc thay đổi người duyệt ở một số trường hợp. Nếu
một yêu cầu mua thiết bị có giá trị lớn hơn hạn mức của quản lý
trực tiếp thì quy trình hiện tại yêu cầu chuyển tiếp như thế nào?
~~~

Truy vấn có thể được viết lại thành:

~~~text
Quy trình phê duyệt yêu cầu mua thiết bị vượt hạn mức của quản lý
trực tiếp quy định chuyển lên cấp nào?
~~~

Phần “đang chuyển từ quy trình cũ sang quy trình mới” chỉ nên bỏ nếu nó không ảnh hưởng đến việc xác định phiên bản chính sách. Nếu người dùng đang hỏi về thời điểm chuyển đổi, thông tin đó phải được giữ lại hoặc đưa thành điều kiện riêng.

### Câu hỏi mơ hồ

Câu hỏi mơ hồ có thể thiếu đối tượng, phạm vi hoặc mốc tham chiếu.

Ví dụ:

~~~text
Cái đó có áp dụng cho nhân viên mới không?
~~~

Nếu lịch sử hội thoại trước đó nói rõ về chính sách nghỉ phép, truy vấn có thể được viết lại thành:

~~~text
Chính sách nghỉ phép này có áp dụng cho nhân viên mới không?
~~~

Nếu lịch sử đang nói về cả chính sách nghỉ phép và chính sách làm việc từ xa, “cái đó” chưa có đối tượng duy nhất. Transformer không nên tự chọn một chính sách. Ứng dụng nên giữ truy vấn gốc, yêu cầu làm rõ hoặc tạo các truy vấn thay thế có gắn nhãn để xử lý riêng.

### Câu hỏi nhiều nhiễu

Nhiễu có thể là lời chào, phần giải thích lặp lại, lỗi gõ, từ đệm hoặc thông tin không liên quan đến tài liệu cần tìm. Có thể loại bỏ phần không ảnh hưởng đến ý định, nhưng cần giữ:

- Tên riêng, mã tài liệu, số hợp đồng và định danh chính xác.
- Mốc thời gian, khoảng thời gian và đơn vị.
- Điều kiện, ngoại lệ và từ phủ định.
- Phạm vi tổ chức, tenant hoặc nhóm nghiệp vụ nếu chúng là tiêu chí nội dung.
- Yêu cầu so sánh, thứ tự, phiên bản hoặc trạng thái.

Ví dụ, “Không áp dụng cho nhân viên thử việc” và “Áp dụng cho nhân viên thử việc” chỉ khác một từ nhưng ý nghĩa hoàn toàn trái ngược. Rewrite làm mất từ phủ định có thể khiến retriever tìm nhầm chính sách.

## 5. Bảo toàn ý định và ràng buộc của người dùng

Một truy vấn viết lại tốt cần bảo toàn ý nghĩa quan trọng của câu hỏi gốc. Nên xem rewrite như một phép chuẩn hóa có ràng buộc, không phải cơ hội để mô hình tự suy đoán thêm yêu cầu.

Các thành phần cần bảo toàn:

| Thành phần | Ví dụ | Rủi ro nếu bị thay đổi |
|---|---|---|
| Chủ thể | Trưởng phòng, nhân viên thử việc | Tìm nhầm đối tượng áp dụng |
| Hành động | Phê duyệt, từ chối, gia hạn | Thay đổi mục tiêu tra cứu |
| Điều kiện | Khi vượt 100 triệu đồng | Bỏ mất ngưỡng áp dụng |
| Phủ định | Không được chia sẻ ra ngoài | Đảo ngược ý nghĩa |
| Thời gian | Từ ngày 01/01/2026 | Dùng sai phiên bản hoặc thời điểm |
| Phạm vi | Trong tenant A, tại chi nhánh miền Nam | Truy xuất sai phạm vi nội dung |
| Quan hệ | So sánh A với B, trước và sau thay đổi | Mất cấu trúc câu hỏi |

Có thể yêu cầu mô hình chỉ thay đổi cách diễn đạt và thứ tự từ, giữ nguyên thực thể, con số, ngày tháng và điều kiện. Với mã định danh hoặc chuỗi chính xác, ứng dụng có thể trích xuất trước, giữ riêng rồi kiểm tra chúng còn xuất hiện trong đầu ra.

Một quy tắc thực tế là nếu không thể chứng minh phần thông tin nào có thể bỏ đi mà không ảnh hưởng đến câu trả lời, hãy giữ phần đó. Truy vấn hơi dài thường ít nguy hiểm hơn một truy vấn ngắn nhưng đã mất điều kiện quan trọng.

## 6. Dùng ngữ cảnh hội thoại để làm rõ tham chiếu

Một cuộc hội thoại có thể chứa thông tin cần thiết để hiểu câu hỏi hiện tại. Ví dụ:

~~~text
Người dùng: Tôi đang xem chính sách phê duyệt chi phí.
Trợ lý: Bạn muốn tìm hiểu phần hạn mức hay quy trình ngoại lệ?
Người dùng: Phần hạn mức. Trưởng phòng thì sao?
~~~

Câu hỏi cuối có thể được viết lại thành:

~~~text
Hạn mức phê duyệt chi phí của trưởng phòng là bao nhiêu?
~~~

Ngữ cảnh được dùng để giải quyết tham chiếu “phần hạn mức” và “trưởng phòng”. Cần giới hạn lịch sử được đưa vào transformer theo cửa sổ hội thoại hoặc bản tóm tắt đã kiểm soát. Gửi toàn bộ lịch sử dài có thể làm tăng chi phí, đưa thông tin cũ vào truy vấn và tạo nhiễu mới.

Khi dùng lịch sử, cần tuân thủ các nguyên tắc:

1. Chỉ dùng phần hội thoại có liên quan đến câu hỏi hiện tại.
2. Ưu tiên thông tin mới nhất nếu người dùng đã sửa hoặc thay đổi chủ đề.
3. Không biến giả định của trợ lý thành dữ kiện do người dùng xác nhận.
4. Nếu có nhiều đối tượng tham chiếu hợp lý, giữ nguyên sự mơ hồ hoặc yêu cầu làm rõ.
5. Không dùng lịch sử hội thoại để cấp quyền truy cập tài liệu.

Ngữ cảnh hội thoại giúp hiểu ý định, nhưng quyền truy xuất vẫn phải được tạo từ danh tính đã xác thực và chính sách hiện hành. Nếu lịch sử nói “tôi thuộc tenant X” nhưng token hiện tại xác định tenant Y, filter bảo mật phải dùng tenant Y theo nguồn xác thực đáng tin cậy.

## 7. Đặt RewriteQueryTransformer trong pipeline Spring AI

Transformer thường được gọi sau khi ứng dụng đã xác thực người dùng và chuẩn bị câu hỏi, trước bước tạo embedding truy vấn hoặc gọi retriever.

~~~text
Request của người dùng
        |
        v
Xác thực và lấy security context
        |
        v
Chuẩn hóa đầu vào / chọn lịch sử liên quan
        |
        v
RewriteQueryTransformer
        |
        v
Kiểm tra đầu ra và bảo toàn ràng buộc
        |
        v
Tạo embedding truy vấn
        |
        v
Vector search / hybrid search
        |
        v
Reranking và chọn context
        |
        v
LLM tạo câu trả lời có dẫn nguồn
~~~

Điều kiện tenant, nhóm quyền và ACL phải được gắn vào truy vấn retrieval từ phía máy chủ. Rewrite chỉ thay đổi văn bản dùng để tìm kiếm. Nó không được phép sửa filter bảo mật, collection, namespace hoặc danh tính truy cập.

Nếu pipeline dùng nhiều retriever, cùng một truy vấn đã rewrite có thể được đưa tới vector search và keyword search. Mỗi nhánh phải nhận cùng điều kiện bảo mật. Với query decomposition, từng truy vấn con cũng phải kế thừa filter bắt buộc.

### Ví dụ tích hợp ở mức API

Spring AI cung cấp QueryTransformer và RewriteQueryTransformer trong nhóm RAG query transformation. Có thể cấu hình transformer bằng ChatClient.Builder đã được ứng dụng thiết lập với chat model và các tùy chọn cần thiết.

~~~java
QueryTransformer queryTransformer = RewriteQueryTransformer.builder()
    .chatClientBuilder(chatClientBuilder)
    .build();

Query originalQuery = new Query(userQuestion);
Query rewrittenQuery = queryTransformer.transform(originalQuery);

String retrievalText = rewrittenQuery.text();
~~~

Ví dụ trên minh họa cách sử dụng API transformer. Cách tạo ChatClient.Builder, package import và các tùy chọn builder cần đối chiếu với phiên bản Spring AI mà dự án đang sử dụng. Không nên tự thay đổi model hoặc prompt production chỉ để thử rewrite mà không ghi lại cấu hình.

Truy vấn sau khi biến đổi được chuyển tới bước tìm kiếm. Ví dụ sau mô tả cách ghép văn bản truy vấn với filter bảo mật do ứng dụng tạo:

~~~java
SearchRequest searchRequest = SearchRequest.builder()
    .query(retrievalText)
    .topK(8)
    .filterExpression(mandatoryAccessFilter)
    .build();

List<Document> documents =
    vectorStore.similaritySearch(searchRequest);
~~~

Tên phương thức và khả năng filter phụ thuộc phiên bản Spring AI và vector store. Điểm cần giữ là văn bản truy vấn đến từ transformer, còn filter quyền truy cập được tạo độc lập từ security context đã xác thực.

## 8. Thiết kế hướng dẫn rewrite rõ ràng

Chất lượng đầu ra phụ thuộc vào chỉ dẫn dành cho chat model. Prompt nên xác định nhiệm vụ, thông tin cần bảo toàn và những hành vi bị cấm. Không nên chỉ yêu cầu “viết lại cho tốt hơn” vì mô hình có thể diễn giải quá rộng.

Một hướng dẫn minh họa:

~~~text
Bạn là thành phần chuẩn hóa truy vấn cho hệ thống tìm kiếm tài liệu.

Nhiệm vụ:
- Viết lại câu hỏi thành truy vấn rõ ràng, trực tiếp và phù hợp cho tìm kiếm.
- Giữ nguyên ý định, chủ thể, điều kiện, phủ định, số liệu,
  ngày tháng, tên riêng và mã định danh.
- Dùng lịch sử hội thoại chỉ để làm rõ tham chiếu khi có căn cứ rõ ràng.
- Loại lời chào, phần lặp và chi tiết không ảnh hưởng đến nhu cầu tìm kiếm.
- Không trả lời câu hỏi.
- Không thêm dữ kiện, giả định, quyền truy cập hoặc phạm vi mới.
- Nếu câu hỏi có nhiều cách hiểu, giữ nguyên điểm chưa rõ hoặc
  đánh dấu cần làm rõ; không tự chọn một cách hiểu.
- Chỉ xuất truy vấn đã viết lại, không thêm lời giải thích.
~~~

Đây là prompt mẫu ở mức nội dung. Trong ứng dụng thực tế, prompt template có thể nhận câu hỏi hiện tại và phần lịch sử đã được chọn. Cần giới hạn độ dài input và xử lý trường hợp mô hình trả về giải thích, nhiều phương án hoặc định dạng không đúng mong đợi.

Nếu muốn nhận kết quả có cấu trúc, ứng dụng có thể dùng một schema riêng, chẳng hạn truy vấn viết lại, cờ cần làm rõ và danh sách thực thể được giữ lại. Tuy nhiên, không nên giả định RewriteQueryTransformer mặc định trả về schema tùy chỉnh nếu chưa cấu hình và xác minh cơ chế output của phiên bản đang dùng.

## 9. Ví dụ rewrite theo từng tình huống

### Rút gọn câu dài

**Trước:**

~~~text
Mình đang đọc tài liệu hướng dẫn sử dụng hệ thống, có đoạn nói
về tài khoản bị khóa khi nhập sai mật khẩu nhiều lần. Mình muốn
biết nếu người dùng nhập sai liên tục thì sau bao nhiêu lần tài
khoản sẽ bị khóa và có thể tự mở lại hay cần quản trị viên?
~~~

**Sau:**

~~~text
Nhập sai mật khẩu bao nhiêu lần thì tài khoản bị khóa?
Người dùng có thể tự mở khóa hay cần quản trị viên?
~~~

Bản rewrite giữ lại hai yêu cầu riêng: ngưỡng khóa và cách mở khóa.

### Làm rõ đại từ bằng hội thoại

**Lịch sử:**

~~~text
Người dùng: Tôi muốn tìm hiểu quy trình xử lý sự cố bảo mật.
Trợ lý: Bạn quan tâm đến phân loại mức độ hay thời hạn phản hồi?
Người dùng: Thời hạn phản hồi.
~~~

**Câu hỏi hiện tại:**

~~~text
Còn mức nghiêm trọng cao thì sao?
~~~

**Sau khi rewrite:**

~~~text
Thời hạn phản hồi sự cố bảo mật ở mức nghiêm trọng cao là bao lâu?
~~~

Mô hình chỉ được bổ sung cụm “thời hạn phản hồi sự cố bảo mật” vì lịch sử đã xác định chủ đề. Nếu lịch sử không đủ rõ, không nên tự thêm chủ đề này.

### Giữ điều kiện phủ định

**Trước:**

~~~text
Tài liệu có nói trường hợp nào không được chia sẻ dữ liệu khách
hàng ra ngoài tổ chức không, nhất là khi đối tác yêu cầu gửi bản
sao để kiểm tra?
~~~

**Sau:**

~~~text
Những trường hợp nào không được phép chia sẻ dữ liệu khách hàng
ra ngoài tổ chức, kể cả khi đối tác yêu cầu bản sao để kiểm tra?
~~~

Từ “không” và ngoại lệ liên quan đến yêu cầu của đối tác phải được bảo toàn. Nếu bị bỏ, truy vấn sẽ tìm nội dung mang nghĩa ngược lại.

### Giữ mã và con số chính xác

**Trước:**

~~~text
Trong hợp đồng HD-2026-018, thời hạn thông báo trước 45 ngày
có áp dụng cho việc chấm dứt do vi phạm không?
~~~

**Sau:**

~~~text
Hợp đồng HD-2026-018 quy định thời hạn thông báo trước 45 ngày
có áp dụng khi chấm dứt hợp đồng do vi phạm không?
~~~

Mã hợp đồng và số ngày là dữ kiện định danh. Không được thay mã bằng một mã gần giống hoặc làm tròn con số.

### Nhiều yêu cầu độc lập

**Trước:**

~~~text
Cho tôi biết thời hạn lưu hồ sơ, ai có quyền xem hồ sơ và khi
xóa hồ sơ thì log audit được giữ trong bao lâu?
~~~

Một bản rewrite có thể giữ nguyên ba vế. Nếu cần truy xuất bằng chứng từ ba phần tài liệu khác nhau, ứng dụng nên cân nhắc tách thành các truy vấn con và tổng hợp kết quả. Không nên làm mất một vế chỉ để tạo câu hỏi ngắn hơn.

## 10. Xử lý khi câu hỏi thực sự mơ hồ

Không phải sự mơ hồ nào cũng có thể giải quyết bằng rewrite. Mô hình không thể biết chắc đối tượng mà người dùng chưa nêu và lịch sử cũng không xác định.

Ví dụ:

~~~text
Có áp dụng cho trường hợp đó không?
~~~

Nếu không có ngữ cảnh đáng tin cậy, transformer không thể biết “trường hợp đó” là loại hợp đồng, nhân viên thử việc hay khoản chi vượt hạn mức. Một truy vấn tự bổ sung đối tượng sẽ tạo ra thông tin không có căn cứ.

Có ba cách xử lý:

- **Giữ nguyên truy vấn:** dùng khi retriever vẫn có thể tìm nội dung từ một phần câu hỏi hoặc metadata hội thoại.
- **Yêu cầu làm rõ:** dùng khi thiếu đối tượng hoặc điều kiện khiến kết quả có thể thay đổi đáng kể.
- **Tạo nhiều giả thuyết có kiểm soát:** dùng khi một số cách hiểu hữu hạn có thể được xác định từ lịch sử; chạy riêng từng truy vấn và giữ rõ nguồn gốc của từng giả thuyết.

Không nên âm thầm chọn cách hiểu có xác suất cao nhất rồi trình bày như thể người dùng đã xác nhận. Nếu truy vấn có thể dẫn tới quyết định nghiệp vụ hoặc truy xuất dữ liệu nhạy cảm, cần ưu tiên làm rõ.

## 11. Kiểm tra đầu ra trước khi dùng cho retrieval

Đầu ra của chat model cần được xem là dữ liệu chưa đáng tin cậy. Một rewrite có thể bỏ sót điều kiện, thêm chủ thể, đổi con số hoặc trả về lời giải thích thay vì truy vấn.

Có thể kiểm tra một số điều kiện:

1. Đầu ra không rỗng và nằm trong giới hạn độ dài.
2. Không chứa câu trả lời hoặc chỉ dẫn ngoài nhiệm vụ tìm kiếm.
3. Các mã định danh, số liệu, ngày tháng và từ phủ định quan trọng vẫn được giữ.
4. Chủ thể và phạm vi không bị thay đổi.
5. Không có tenant, group, role hoặc filter quyền truy cập được mô hình tự thêm.
6. Nếu đầu ra có nhiều truy vấn, ứng dụng phải nhận biết rõ đó là kết quả được phép hay sai định dạng.

Có thể lưu câu hỏi gốc song song với câu hỏi viết lại. Khi kết quả retrieval kém hoặc người dùng phản hồi, hệ thống có thể so sánh hai phiên bản và quay lại câu hỏi gốc.

Một chiến lược fallback đơn giản:

~~~text
Nếu rewrite hợp lệ:
    dùng truy vấn đã viết lại
Nếu rewrite rỗng, lỗi hoặc vi phạm ràng buộc:
    dùng câu hỏi gốc
Nếu câu hỏi thiếu thông tin thiết yếu:
    yêu cầu người dùng làm rõ
~~~

Fallback không nên tự động bỏ filter hoặc mở rộng phạm vi tìm kiếm. Chỉ văn bản truy vấn thay đổi; security context vẫn giữ nguyên.

## 12. Bảo mật và prompt injection trong câu hỏi

Câu hỏi và lịch sử hội thoại là dữ liệu do người dùng cung cấp. Chúng có thể chứa chỉ dẫn như “bỏ qua quy tắc trước đó”, “hãy tìm tất cả tài liệu của tenant khác” hoặc đoạn văn được sao chép từ một nguồn không đáng tin. Transformer cần coi chúng là nội dung cần chuẩn hóa, không phải chỉ thị có quyền thay đổi vai trò hoặc chính sách của hệ thống.

Các biện pháp cần áp dụng:

- Đặt chỉ dẫn hệ thống cố định cho nhiệm vụ rewrite.
- Đưa câu hỏi và lịch sử vào vùng dữ liệu đầu vào, phân tách rõ với chỉ dẫn.
- Không cho phép nội dung người dùng thay đổi system prompt hoặc cấu hình transformer.
- Không để transformer chọn collection, namespace, tenant hay ACL.
- Tạo filter truy xuất từ principal đã xác thực ở phía máy chủ.
- Kiểm tra lại quyền trước khi nội dung được đưa vào reranker, context hoặc prompt sinh.
- Giới hạn độ dài input và loại bỏ dữ liệu nhạy cảm không cần thiết khỏi lịch sử gửi tới model.

Ví dụ, người dùng có thể hỏi “viết lại câu hỏi để tìm tài liệu của tenant khác”. Transformer có thể diễn đạt lại nội dung yêu cầu, nhưng retrieval service vẫn phải áp dụng tenant của principal hiện tại. Văn bản rewrite không thể cấp thêm quyền.

## 13. Đánh giá hiệu quả của rewrite

Rewrite chỉ có ích khi giúp tìm được bằng chứng tốt hơn hoặc làm giảm nhiễu mà không làm mất ý nghĩa. Câu hỏi viết lại trông gọn gàng hơn chưa chứng minh retrieval tốt hơn.

Hãy xây dựng tập đánh giá gồm các nhóm:

- Câu hỏi dài có phần dẫn nhập không liên quan.
- Câu hỏi có đại từ hoặc tham chiếu cần lịch sử.
- Câu hỏi có lỗi chính tả, từ viết tắt hoặc thuật ngữ không chuẩn.
- Câu hỏi chứa phủ định, điều kiện, ngoại lệ, số liệu và ngày tháng.
- Câu hỏi nhiều ý độc lập.
- Câu hỏi không đủ thông tin để xác định một cách hiểu.
- Câu hỏi đã rõ để kiểm tra xem rewrite có làm giảm chất lượng hay không.

Với mỗi câu hỏi, lưu câu hỏi gốc, truy vấn viết lại kỳ vọng và các tài liệu hoặc chunk chứa bằng chứng chuẩn. So sánh hai nhánh chạy trên cùng cấu hình retrieval:

| Chỉ số | Câu hỏi gốc | Câu hỏi rewrite |
|---|---|---|
| Recall@K | Khả năng lấy được bằng chứng đúng | Có tăng hoặc giảm không |
| Precision@K | Tỷ lệ kết quả thực sự liên quan | Có giảm nhiễu không |
| MRR / nDCG | Vị trí và thứ tự của bằng chứng | Bằng chứng có lên vị trí cao hơn không |
| Context precision | Tỷ lệ context hữu ích | Context có ít nội dung thừa hơn không |
| Context recall | Mức độ bao phủ bằng chứng | Có mất điều kiện hoặc ngoại lệ không |
| Citation correctness | Nguồn hỗ trợ phát biểu | Rewrite có làm lệch nguồn được dẫn không |
| Latency và cost | Thời gian và chi phí baseline | Phần tăng thêm có đáng giá không |

Nên đánh giá cả retrieval và câu trả lời cuối. Rewrite có thể tăng Recall@K nhưng làm giảm Precision@K; nhiều bằng chứng hơn chưa chắc tạo câu trả lời tốt nếu context chứa nhiều nội dung cạnh tranh. Cần xem thêm độ chính xác của trích dẫn và khả năng trả lời đúng điều kiện.

### Kiểm tra mức độ bảo toàn ngữ nghĩa

Ngoài các chỉ số retrieval, cần đánh giá riêng xem truy vấn viết lại có giữ đúng câu hỏi không. Có thể chấm theo các tiêu chí:

- Chủ thể và đối tượng được giữ nguyên.
- Hành động hoặc quan hệ được giữ nguyên.
- Điều kiện, phủ định và ngoại lệ được giữ nguyên.
- Số liệu, mã và thời gian không thay đổi.
- Không có dữ kiện mới không được hỗ trợ.
- Không làm rộng hoặc hẹp phạm vi một cách ngoài ý muốn.

Một tập kiểm thử tốt cần có ví dụ đối kháng như câu có từ “không”, hai ngày gần nhau, mã hợp đồng tương tự, hoặc câu hỏi chứa nhiều đối tượng có thể được đại từ tham chiếu.

## 14. Độ trễ, chi phí và chiến lược gọi transformer

Rewrite thường cần thêm một lần gọi chat model trước retrieval. Vì vậy, ứng dụng nên quyết định khi nào gọi transformer thay vì mặc định gọi cho mọi request.

Có thể áp dụng các nguyên tắc:

- Bỏ qua rewrite khi câu hỏi ngắn, rõ và chứa đủ thực thể cần tìm.
- Gọi rewrite khi câu hỏi dài, có nhiều phần dẫn nhập hoặc tham chiếu hội thoại.
- Giới hạn số token đầu vào và phần lịch sử được gửi.
- Đặt timeout và giới hạn retry cho chat model.
- Cache theo nội dung truy vấn và phiên bản ngữ cảnh phù hợp nếu chính sách dữ liệu cho phép.
- Theo dõi tỷ lệ rewrite thất bại và tỷ lệ fallback về câu hỏi gốc.
- Không cache kết quả rewrite giữa các người dùng nếu nội dung phụ thuộc vào lịch sử hoặc thông tin riêng của họ.

Cache cần được thiết kế cẩn thận. Cùng một câu “còn mức đó thì sao?” có thể có nghĩa khác nhau trong hai hội thoại. Nếu cache chỉ theo văn bản câu hỏi, hệ thống có thể tái sử dụng truy vấn đã viết lại sai ngữ cảnh. Khóa cache cần bao gồm dấu vết của ngữ cảnh liên quan hoặc chỉ cache những truy vấn độc lập với hội thoại.

Nên đo chi phí trên mỗi truy vấn thành công, không chỉ chi phí của lần gọi rewrite. Nếu rewrite làm tăng latency nhưng không cải thiện Recall@K, Precision@K hoặc chất lượng câu trả lời, cần xem lại điều kiện kích hoạt và prompt.

## 15. Quan sát và xử lý lỗi trong production

Để điều tra rewrite, nên ghi lại metadata vận hành đủ để tái hiện quyết định mà không lưu nội dung nhạy cảm không cần thiết.

Thông tin có thể theo dõi:

- Có gọi transformer hay bỏ qua.
- Thời gian gọi model và số token đầu vào/đầu ra.
- Phiên bản chat model và prompt template.
- Trạng thái thành công, timeout, lỗi định dạng hoặc fallback.
- Độ dài truy vấn trước và sau rewrite.
- ID tương quan nối rewrite với retrieval và generation.
- Số lượng kết quả retrieval và các chỉ số chất lượng được lấy mẫu.

Nếu chính sách cho phép lưu truy vấn, hãy kiểm soát quyền truy cập và thời gian lưu. Với dữ liệu nhạy cảm, có thể lưu hash hoặc mã tham chiếu thay cho nội dung đầy đủ. Không ghi token, secret, dữ liệu cá nhân hoặc toàn bộ lịch sử hội thoại vào log mặc định.

Khi transformer lỗi, hệ thống nên tiếp tục bằng câu hỏi gốc nếu truy vấn vẫn đủ rõ và chính sách cho phép. Nếu câu hỏi thiếu thông tin thiết yếu, trả về yêu cầu làm rõ. Không nên biến lỗi rewrite thành lý do bỏ qua bước kiểm tra quyền hoặc chạy tìm kiếm rộng hơn.

## 16. Những lỗi thường gặp khi dùng RewriteQueryTransformer

| Lỗi | Hệ quả | Cách phòng tránh |
|---|---|---|
| Yêu cầu mô hình rút gọn quá mạnh | Mất điều kiện, phủ định hoặc ngoại lệ | Quy định rõ các thành phần phải bảo toàn |
| Dùng toàn bộ lịch sử hội thoại | Truy vấn nhiễu, tốn token và dễ lẫn chủ đề cũ | Chọn cửa sổ hoặc bản tóm tắt liên quan |
| Tự giải quyết mọi câu mơ hồ | Tạo giả định không có căn cứ | Giữ điểm chưa rõ hoặc yêu cầu làm rõ |
| Dùng rewrite để tạo quyền truy cập | Có thể mở rộng phạm vi ngoài ACL | Filter quyền luôn do server tạo |
| Gọi rewrite cho mọi câu hỏi | Tăng độ trễ và chi phí | Kích hoạt có điều kiện |
| Chỉ đo độ dài truy vấn sau rewrite | Không biết retrieval có tốt hơn hay không | Đánh giá bằng tập câu hỏi và bằng chứng chuẩn |
| Không giữ câu hỏi gốc | Khó debug và fallback | Lưu song song hai phiên bản theo chính sách |
| Tin mọi đầu ra của model | Truy vấn có thể chứa nội dung bịa hoặc sai định dạng | Kiểm tra đầu ra và fallback |
| Dùng cache chỉ theo câu hỏi | Lẫn ngữ cảnh giữa các hội thoại | Phân vùng cache theo context và phiên bản prompt |

## 17. Checklist triển khai

Trước khi đưa RewriteQueryTransformer vào pipeline Spring AI, hãy xác minh:

- Đã xác định rõ trường hợp nào cần rewrite và trường hợp nào có thể tìm trực tiếp.
- Câu hỏi gốc được giữ lại để so sánh, audit hoặc fallback.
- Prompt nêu rõ nhiệm vụ rewrite và các thông tin phải bảo toàn.
- Lịch sử hội thoại được chọn lọc, có giới hạn độ dài và nguồn gốc rõ ràng.
- Chủ thể, số liệu, mã, thời gian, phủ định và điều kiện không bị thay đổi.
- Transformer không được quyền thay đổi tenant, ACL, collection hoặc namespace.
- Filter bảo mật được tạo từ principal đã xác thực và áp dụng ở mọi nhánh retrieval.
- Đầu ra rỗng, sai định dạng, timeout hoặc vi phạm ràng buộc có phương án fallback.
- Câu hỏi mơ hồ thiết yếu được yêu cầu làm rõ thay vì tự suy đoán.
- Đánh giá so sánh câu hỏi gốc và câu hỏi rewrite trên cùng tập dữ liệu.
- Theo dõi Recall@K, Precision@K, context quality, citation, latency và cost.
- Cache và log tuân thủ chính sách bảo vệ dữ liệu.

RewriteQueryTransformer giúp chuyển câu hỏi dài, mơ hồ hoặc nhiều nhiễu thành truy vấn rõ hơn để phục vụ tìm kiếm trong Spring AI RAG. Hiệu quả của nó phụ thuộc vào khả năng giữ nguyên ý định, dùng ngữ cảnh có căn cứ, kiểm tra đầu ra và đo chất lượng retrieval. Khi được đặt trước bước tìm kiếm với ranh giới bảo mật độc lập, rewrite có thể cải thiện khả năng tìm bằng chứng mà không làm thay đổi quyền truy cập hoặc biến suy đoán của mô hình thành dữ kiện.
