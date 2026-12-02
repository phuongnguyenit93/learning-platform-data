# Đặc tính xác suất và giới hạn tái lập kết quả

Một mô hình ngôn ngữ lớn (LLM) không tra cứu sẵn một câu trả lời cố định cho mỗi câu hỏi. Khi sinh nội dung, mô hình tính phân phối xác suất cho token tiếp theo dựa trên prompt và những token đã sinh, sau đó bộ giải mã chọn token theo chiến lược được cấu hình. Vì vậy, cùng một yêu cầu có thể tạo ra nhiều câu trả lời khác nhau dù chúng đều hợp lý.

Đặc tính này ảnh hưởng trực tiếp đến cách xây dựng ứng dụng Spring Boot dùng Spring AI. Một lời gọi `ChatClient` hoặc `ChatModel` là một lần yêu cầu mô hình sinh kết quả; nó không phải một hàm thuần luôn trả về cùng một giá trị với cùng đầu vào. Muốn kiểm soát chất lượng, ứng dụng cần xác định điều gì phải ổn định, đo lường kết quả qua nhiều lần chạy và kiểm tra các ràng buộc nghiệp vụ sau khi nhận response.

## 1. Vì sao LLM sinh kết quả theo xác suất?

LLM thường sinh văn bản theo từng token. Token có thể là một từ, một phần của từ, dấu câu hoặc đơn vị văn bản khác tùy tokenizer. Ở bước \(t\), mô hình ước lượng xác suất token tiếp theo dựa trên prompt và chuỗi token đã có:

\[
P(x_t \mid x_1, x_2, \ldots, x_{t-1}, prompt)
\]

Mô hình không nhất thiết chọn token có xác suất cao nhất. Bộ giải mã có thể lấy mẫu từ phân phối xác suất để tạo ra sự đa dạng. Sau khi chọn một token, hệ thống đưa token đó vào ngữ cảnh và tính phân phối cho bước tiếp theo. Một lựa chọn ở đầu câu có thể làm thay đổi toàn bộ phần văn bản phía sau.

Ví dụ, với câu hỏi “Hãy gợi ý một tên cho ứng dụng quản lý thư viện”, mô hình có thể đề xuất “Sách Mở”, “Thư Viện Số” hoặc “BookNest”. Các kết quả khác nhau vẫn có thể đáp ứng đúng mục tiêu. Với yêu cầu trích xuất mã đơn hàng hoặc trả về một trường trạng thái theo quy tắc chặt chẽ, sự thay đổi tương tự có thể gây lỗi nghiệp vụ.

Do đó, cần phân biệt hai thuộc tính:

- **Tính xác suất:** mô hình biểu diễn nhiều khả năng tiếp theo và quá trình giải mã có thể chọn các nhánh khác nhau.
- **Tính đúng đắn:** kết quả có đáp ứng dữ kiện, định dạng và quy tắc của tác vụ hay không.

Một kết quả đa dạng không mặc nhiên sai; một kết quả nghe trôi chảy cũng không mặc nhiên đúng. Độ lưu loát của câu trả lời không phải bằng chứng về độ chính xác.

## 2. Những tham số ảnh hưởng đến mức độ biến thiên

Các tham số giải mã điều chỉnh cách chọn token. Tên và phạm vi hỗ trợ cụ thể có thể khác giữa provider hoặc model; cần kiểm tra tài liệu của implementation đang dùng.

### Temperature

Temperature điều chỉnh độ tập trung của phân phối xác suất trước khi lấy mẫu. Có thể hình dung phép biến đổi thường gặp như sau:

\[
P_T(i) = \frac{\exp(z_i/T)}{\sum_j \exp(z_j/T)}
\]

Trong đó \(z_i\) là điểm số (logit) của token \(i\), còn \(T\) là temperature dương. Khi \(T\) giảm, chênh lệch giữa các token có điểm số khác nhau được nhấn mạnh hơn và phân phối tập trung hơn. Khi \(T\) tăng, xác suất được dàn đều hơn, tạo điều kiện cho các lựa chọn ít phổ biến xuất hiện.

Trong thực tế:

- Temperature thấp thường phù hợp hơn với tác vụ cần câu trả lời nhất quán, như phân loại hoặc trích xuất theo mẫu.
- Temperature cao thường hữu ích khi cần nhiều ý tưởng hoặc cách diễn đạt sáng tạo.
- Temperature thấp không chứng minh câu trả lời đúng và cũng không bảo đảm hai lần gọi giống hệt nhau.

Một số API dùng giá trị đặc biệt như `0` để chọn giải mã tham lam hoặc chế độ ít ngẫu nhiên. Cách diễn giải chính xác của giá trị này phụ thuộc provider và model; không nên suy ra rằng mọi nền tảng đều bảo đảm tính tất định khi đặt temperature bằng 0.

### Top-p và top-k

`top-p` (nucleus sampling) giới hạn tập token ứng viên vào nhóm nhỏ nhất có tổng xác suất tích lũy đạt ngưỡng \(p\), rồi lấy mẫu trong nhóm đó. Ngưỡng thấp thường thu hẹp lựa chọn; ngưỡng cao giữ lại nhiều lựa chọn hơn.

`top-k` giới hạn lựa chọn vào \(k\) token có điểm số cao nhất. Khi provider hỗ trợ cả hai, chúng có thể cùng tác động đến tập ứng viên. Không phải API nào cũng hỗ trợ `top-k`, và một số provider khuyến nghị chỉ điều chỉnh một tham số lấy mẫu tại một thời điểm để dễ đánh giá tác động.

### Các tham số khác

Giới hạn token đầu ra, penalty lặp từ, cấu hình dừng và chế độ JSON có thể ảnh hưởng độ dài hoặc hình thức kết quả. Chúng không tự xác minh sự thật. Ví dụ, giới hạn đầu ra thấp có thể khiến câu trả lời bị cắt; yêu cầu JSON có thể giúp tạo cấu trúc dễ phân tích nhưng không bảo đảm các giá trị bên trong hợp lệ với nghiệp vụ.

Trong Spring AI, các tùy chọn được biểu diễn qua abstraction như `ChatOptions` hoặc tùy chọn riêng của provider. Cần xác nhận model đang dùng có hỗ trợ từng tham số và provider có thực sự áp dụng chúng hay không. Giá trị mặc định có thể khác nhau giữa các nhà cung cấp.

## 3. Vì sao cùng cấu hình vẫn có thể cho kết quả khác?

Ngay cả khi prompt và tham số giải mã giống nhau, kết quả vẫn có thể thay đổi vì nhiều lớp nguyên nhân.

| Nguồn biến thiên | Ví dụ | Cách kiểm soát |
| --- | --- | --- |
| Lấy mẫu token | Nhiều token có xác suất đáng kể ở một bước | Chọn chiến lược giải mã và tham số phù hợp với mục tiêu |
| Model hoặc deployment thay đổi | Alias model trỏ sang phiên bản mới hoặc provider cập nhật model | Ghi nhận định danh model/deployment và phiên bản nếu provider cung cấp; quản lý thay đổi có chủ đích |
| Hạ tầng suy luận | Khác biệt phép tính số thực, phần cứng, batching hoặc cấu hình serving | Dùng môi trường và deployment được kiểm soát khi có yêu cầu tái lập cao; vẫn đo lường đầu ra |
| Ngữ cảnh đầu vào thay đổi | Lịch sử hội thoại, dữ liệu truy xuất, thời gian hiện tại hoặc system prompt khác | Lưu phiên bản prompt và dấu vết ngữ cảnh cần thiết; cố định dữ liệu thử nghiệm |
| Công cụ và hệ thống bên ngoài | Kết quả tìm kiếm, API nghiệp vụ hoặc tool call thay đổi | Ghi nhận phiên bản công cụ và dữ liệu trả về phù hợp; dùng fixture trong kiểm thử |
| Điều phối request | Retry, chạy song song, cắt ngắn streaming hoặc thứ tự kết quả khác nhau | Định nghĩa chính sách retry, timeout, hủy luồng và hợp nhất kết quả rõ ràng |

Một điểm thường bị bỏ sót là prompt không chỉ gồm câu hỏi người dùng. Nó có thể gồm system message, lịch sử hội thoại, nội dung được truy xuất, dữ liệu chèn từ template, mô tả công cụ và các metadata liên quan. Nếu một phần trong số đó thay đổi, hai request không còn thực sự giống nhau.

Tên model dạng alias có thể đại diện cho model được cập nhật theo thời gian. Nếu provider không cung cấp snapshot cố định, ứng dụng có thể không tái tạo được chính xác môi trường suy luận cũ. Ngoài ra, các hệ thống phục vụ model phân tán có thể có khác biệt số học nhỏ; trong một quá trình sinh từng token, khác biệt nhỏ ban đầu có thể dẫn đến nhánh token khác.

## 4. Hiểu đúng về tái lập kết quả

“Tái lập” có nhiều mức. Trước khi đặt tiêu chí kiểm thử, hãy nói rõ cần tái lập điều gì:

1. **Tái lập request:** tạo lại cùng nội dung message, prompt template, ngữ cảnh, model và tùy chọn.
2. **Tái lập môi trường:** dùng cùng provider, model hoặc snapshot, API version, cấu hình và công cụ phụ trợ.
3. **Tái lập chính xác đầu ra:** nhận lại chuỗi token hoặc nội dung giống từng ký tự.
4. **Tái lập hành vi:** kết quả có thể diễn đạt khác nhưng vẫn đúng schema, dữ kiện, giới hạn và mục tiêu nghiệp vụ.

Hai mức đầu có thể được cải thiện đáng kể bằng cách quản lý cấu hình và dữ liệu đầu vào. Mức thứ ba thường khó bảo đảm với dịch vụ LLM được quản lý bởi provider. Mức thứ tư thường là tiêu chí thực tế hơn cho ứng dụng: hệ thống cần hoạt động đúng trong một miền chấp nhận được, thay vì đòi mọi câu chữ phải giống nhau.

### Seed có giải quyết được vấn đề không?

Một số API cung cấp `seed` để giúp tạo kết quả ổn định hơn khi các điều kiện khác giữ nguyên. Tuy nhiên:

- Provider hoặc model có thể không hỗ trợ seed.
- Seed thường là gợi ý cho quá trình lấy mẫu, không phải cam kết tái lập tuyệt đối.
- Cập nhật model, serving stack, phần cứng hoặc cấu hình có thể làm thay đổi kết quả.
- Hai request khác prompt, lịch sử, dữ liệu truy xuất hoặc tùy chọn thì không thể được coi là cùng một phép thử chỉ vì seed giống nhau.

Vì vậy, hãy xem seed là một phần metadata giúp điều tra và so sánh, không phải cơ chế bảo đảm kết quả cố định. Nếu provider không hỗ trợ seed, không tự giả định rằng Spring AI có thể tạo ra bảo đảm đó ở tầng abstraction.

## 5. Thiết kế ứng dụng Spring AI quanh đầu ra không tất định

Ứng dụng nên coi response từ model là dữ liệu cần được kiểm tra trước khi dùng. Có thể tổ chức luồng xử lý như sau:

```mermaid
flowchart TD
    A[Nhận yêu cầu nghiệp vụ] --> B[Kiểm tra quyền và dữ liệu đầu vào]
    B --> C[Tạo prompt và ngữ cảnh có phiên bản]
    C --> D[Gọi ChatClient hoặc ChatModel]
    D --> E[Nhận response]
    E --> F[Kiểm tra cấu trúc và ràng buộc]
    F -->|Hợp lệ| G[Áp dụng quy tắc nghiệp vụ]
    F -->|Không hợp lệ| H[Xử lý lỗi hoặc yêu cầu tạo lại có giới hạn]
    G --> I[Trả kết quả và ghi metadata an toàn]
    H --> I
```

Một service có thể gọi `ChatClient` như sau:

```java
String answer = chatClient.prompt()
        .system("Bạn là trợ lý hỗ trợ. Chỉ dùng dữ kiện được cung cấp; nêu rõ khi thiếu thông tin.")
        .user(question)
        .call()
        .content();
```

Lời gọi trên chỉ lấy nội dung văn bản. Nó không xác nhận rằng câu trả lời có căn cứ hoặc phù hợp với chính sách. Sau khi nhận kết quả, tầng ứng dụng cần thực hiện những kiểm tra tương ứng với tác vụ, chẳng hạn:

- Kiểm tra nội dung không rỗng và nằm trong giới hạn độ dài.
- Với structured output, phân tích dữ liệu, kiểm tra schema, kiểu, trường bắt buộc và miền giá trị.
- Với câu trả lời dựa trên tài liệu, kiểm tra nguồn trích dẫn và xác minh các dữ kiện quan trọng.
- Với đề xuất hành động hoặc tool call, kiểm tra quyền của người dùng, tham số, phạm vi tác động và tính idempotent trước khi thực thi.
- Khi không đủ dữ kiện, trả trạng thái cần bổ sung thông tin hoặc chuyển cho người có trách nhiệm thay vì tự suy diễn.

Prompt rõ ràng, template có phiên bản, ví dụ định dạng và ràng buộc đầu ra giúp giảm lỗi. Tuy nhiên, prompt chỉ hướng dẫn model; nó không thay thế xác thực ở tầng ứng dụng.

## 6. Kiểm thử khi không thể so sánh chuỗi một cách cứng nhắc

Một unit test kiểm tra logic nghiệp vụ không nên phụ thuộc vào một lần gọi model thật. Hãy thay `ChatModel` hoặc lớp tích hợp bằng mock/fake để cung cấp response xác định, rồi kiểm tra ứng dụng xử lý response như thế nào. Cách này giúp xác minh các nhánh như nội dung rỗng, JSON sai cấu trúc, trường thiếu, từ chối, timeout hoặc lỗi provider mà không chịu ảnh hưởng của biến thiên sinh nội dung.

Với kiểm thử tích hợp, cần phân biệt một số loại tiêu chí:

| Loại kiểm thử | Điều cần xác minh | Cách đánh giá phù hợp |
| --- | --- | --- |
| Kiểm tra hợp đồng | API được cấu hình đúng, request đến đúng provider/model, response có thể đọc | Kiểm tra trạng thái, kiểu dữ liệu, metadata và khả năng parse |
| Kiểm tra schema | Đầu ra theo định dạng yêu cầu | Parse JSON/DTO và xác thực schema, trường bắt buộc, miền giá trị |
| Kiểm tra ràng buộc | Nội dung không vi phạm điều kiện quan trọng | Kiểm tra quy tắc, giới hạn, nguồn dẫn và điều kiện nghiệp vụ |
| Đánh giá chất lượng | Câu trả lời hữu ích, đúng và phù hợp | Bộ dữ liệu đánh giá, rubric, chấm điểm nhiều lần và rà soát của con người |
| Kiểm thử hồi quy | Chất lượng có suy giảm sau khi đổi prompt/model/provider không | So sánh chỉ số theo tập mẫu và ngưỡng chấp nhận |

### Tránh golden test quá cứng

Golden test lưu một câu trả lời mẫu rồi yêu cầu lần chạy sau phải giống từng ký tự. Cách này phù hợp với hàm tất định hoặc fixture giả, nhưng dễ gây báo lỗi giả với LLM. Thay vào đó, có thể kiểm tra các bất biến:

- Có đủ trường bắt buộc và đúng kiểu dữ liệu.
- Không vượt giới hạn số lượng hoặc độ dài.
- Chỉ chọn một giá trị trong tập nhãn hợp lệ.
- Có trích dẫn cho các nhận định cần dẫn nguồn.
- Không đưa ra hành động vượt quyền hoặc thiếu xác nhận.
- Đạt ngưỡng chất lượng trên một tập ví dụ đại diện.

Nếu vẫn cần so sánh nội dung, dùng tiêu chí ngữ nghĩa hoặc rubric đã hiệu chỉnh, đồng thời cho phép các cách diễn đạt tương đương. Công cụ dùng LLM để chấm một LLM khác cũng có thể thay đổi kết quả và có thiên lệch; cần hiệu chuẩn với đánh giá của con người và theo dõi sai lệch.

### Đánh giá qua nhiều lần chạy

Với tác vụ có tính biến thiên, chạy cùng bộ dữ liệu qua nhiều lần và đo tỷ lệ đạt tiêu chí. Nếu có \(n\) lần chạy và \(s\) lần đạt, tỷ lệ quan sát được là:

\[
\hat{p} = \frac{s}{n}
\]

Ví dụ, nếu 46 trong 50 lần chạy đạt toàn bộ điều kiện, tỷ lệ quan sát là 92%. Con số này mô tả các lần thử đã thực hiện; nó không chứng minh hệ thống luôn đạt 92% trong mọi dữ liệu hoặc môi trường. Cần chọn kích thước mẫu theo rủi ro và chi phí, dùng tập dữ liệu đại diện, theo dõi khoảng tin cậy khi so sánh tỷ lệ và bổ sung đánh giá định tính cho lỗi nghiêm trọng.

## 7. Ghi nhận đủ thông tin để điều tra và tái tạo request

Khi cần hiểu vì sao hai lần gọi khác nhau, chỉ lưu prompt cuối cùng thường chưa đủ. Tùy chính sách dữ liệu, nên ghi nhận metadata có thể giúp tái lập request:

- Provider, định danh model/deployment và API version nếu có.
- Phiên bản prompt template, system instruction và phiên bản ứng dụng.
- Các tham số giải mã: temperature, top-p, top-k, giới hạn token, seed nếu được hỗ trợ và các tùy chọn liên quan.
- Ngữ cảnh hội thoại, phiên bản tập dữ liệu hoặc chỉ mục truy xuất và định danh các công cụ đã gọi.
- Thời điểm, correlation ID, thời gian xử lý, trạng thái, retry count và token usage nếu provider trả về.
- Kết quả kiểm tra schema hoặc rubric, cùng phiên bản bộ đánh giá.

Không nên ghi mặc định toàn bộ prompt, response hoặc dữ liệu truy xuất vào log nếu chúng có thể chứa thông tin cá nhân, bí mật kinh doanh hay thông tin xác thực. Có thể dùng ID, phiên bản, hash hoặc bản ghi đã khử nhạy cảm để liên kết lần chạy. Quy định quyền truy cập, thời hạn lưu và cơ chế xóa dữ liệu theo chính sách của hệ thống.

Trong ứng dụng Spring AI, `ChatResponse` và metadata đi kèm có thể cung cấp một phần thông tin về lần sinh, tùy provider. Phần còn lại như phiên bản template, định danh dữ liệu truy xuất và correlation ID thuộc trách nhiệm của ứng dụng. Không phải provider nào cũng trả về cùng một mức chi tiết.

## 8. Retry, streaming và các tác động vận hành

Retry một request sinh nội dung có thể tạo ra một câu trả lời khác. Cần phân biệt lỗi vận chuyển với kết quả sinh không đạt yêu cầu:

- Với lỗi tạm thời như timeout hoặc giới hạn tốc độ, có thể retry theo backoff, giới hạn số lần và ngân sách thời gian.
- Với kết quả không đạt schema hoặc thiếu dữ kiện, chỉ yêu cầu sinh lại khi có chiến lược sửa prompt rõ ràng và số lần thử bị giới hạn. Ghi nhận lần thử và lý do.
- Với thao tác có tác động như tạo đơn, hoàn tiền hoặc gửi thông báo, không tự thực hiện lại chỉ vì model trả kết quả khác. Cần idempotency key, kiểm tra trạng thái và xác nhận theo quy trình nghiệp vụ.

Streaming cũng có đặc điểm riêng: ứng dụng nhận từng phần nội dung trước khi biết kết quả cuối cùng. Không nên xem một đoạn văn bản đang phát là câu trả lời đã được xác thực. Nếu cần kiểm tra toàn bộ JSON, quyền hoặc chính sách trước khi hiển thị hay thực thi, hãy tích lũy luồng, xác nhận kết thúc thành công, phân tích và kiểm tra trước khi sử dụng. Nếu hiển thị dần cho người dùng, giao diện nên thể hiện trạng thái đang tạo và xử lý rõ trường hợp luồng bị hủy hoặc lỗi giữa chừng.

## 9. Chọn mức ổn định phù hợp với tác vụ

Không phải mọi tác vụ đều cần cùng một mức kiểm soát:

| Tác vụ | Hướng thiết kế |
| --- | --- |
| Brainstorm tên hoặc ý tưởng | Cho phép độ đa dạng cao; đánh giá tính hữu ích và phù hợp |
| Tóm tắt tài liệu | Giữ ngữ cảnh và nguồn ổn định; kiểm tra độ bao phủ, dữ kiện và trích dẫn |
| Phân loại theo tập nhãn cố định | Giới hạn tập giá trị, chọn cấu hình ít biến thiên và xác thực nhãn đầu ra |
| Trích xuất trường dữ liệu | Dùng schema rõ ràng, xác thực kiểu và giá trị; xử lý trường thiếu hoặc không chắc chắn |
| Quyết định ảnh hưởng quyền lợi hoặc tài chính | Dùng quy tắc xác định cho phần quyết định cốt lõi, yêu cầu kiểm chứng và phê duyệt phù hợp |

Nếu một kết quả phải tuyệt đối nhất quán theo quy tắc, hãy thực hiện quyết định đó bằng mã nghiệp vụ, truy vấn dữ liệu hoặc hệ thống quy tắc có thể kiểm chứng. Có thể dùng LLM để diễn giải, tóm tắt hoặc đề xuất; kết quả cuối cùng vẫn phải qua kiểm tra xác định.

## 10. Tự kiểm tra

1. Vì sao một thay đổi ở token đầu tiên có thể làm phần còn lại của câu trả lời khác đi?
2. Temperature thấp có bảo đảm đầu ra đúng và giống hệt giữa các lần gọi không? Giải thích.
3. Phân biệt tái lập request, tái lập môi trường, tái lập chính xác đầu ra và tái lập hành vi.
4. Vì sao seed không phải cam kết tái lập tuyệt đối?
5. Với một service Spring AI trả về JSON, những kiểm tra nào cần thực hiện trước khi dùng JSON đó trong nghiệp vụ?
6. Vì sao unit test nên dùng mock/fake model, còn đánh giá chất lượng cần bộ dữ liệu và nhiều lần chạy?

Khi thiết kế ứng dụng Spring AI, hãy đặt tiêu chí thành công ở mức phù hợp với tác vụ: giữ request và môi trường có thể truy vết, đo chất lượng qua nhiều lần chạy, xác thực đầu ra và bảo vệ các quy tắc nghiệp vụ bằng kiểm tra xác định. Đó là cách làm việc thực tế với một hệ thống sinh nội dung có tính xác suất.
