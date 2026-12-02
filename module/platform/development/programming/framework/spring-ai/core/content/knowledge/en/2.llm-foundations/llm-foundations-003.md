# Cửa sổ ngữ cảnh và ngân sách cho đầu vào, đầu ra

Trong một ứng dụng dùng Spring AI, mỗi lần gọi mô hình đều phải đóng gói đủ thông tin để mô hình hiểu yêu cầu và tạo câu trả lời. Phần thông tin gửi đi có thể gồm chỉ dẫn hệ thống, câu hỏi hiện tại, lịch sử hội thoại, tài liệu truy xuất, định nghĩa công cụ và dữ liệu đa phương thức. Tất cả cùng tiêu thụ tài nguyên của mô hình. Nếu không quản lý lượng dữ liệu này, ứng dụng có thể nhận lỗi vượt giới hạn ngữ cảnh, bị cắt câu trả lời, tăng chi phí hoặc tạo kết quả kém ổn định.

Bài học này giải thích cách đọc giới hạn ngữ cảnh, lập ngân sách token cho đầu vào và đầu ra, rồi áp dụng các nguyên tắc đó khi xây dựng ứng dụng bằng Spring AI Core. Các ví dụ dùng những API nền tảng như `ChatClient`, `ChatModel`, `Prompt`, `PromptTemplate` và `ChatResponse`; giới hạn cụ thể vẫn phụ thuộc provider và model đang được cấu hình.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt token, cửa sổ ngữ cảnh, giới hạn đầu vào và giới hạn đầu ra.
- Ước lượng ngân sách cho system prompt, câu hỏi, lịch sử, dữ liệu truy xuất và công cụ.
- Thiết kế cách cắt gọn hoặc tóm tắt ngữ cảnh khi vượt ngân sách.
- Đặt giới hạn đầu ra phù hợp với tác vụ và nhận biết nguy cơ câu trả lời bị cắt.
- Theo dõi mức sử dụng token qua metadata của `ChatResponse` và kiểm thử chính sách ngân sách.

## 1. Token và cửa sổ ngữ cảnh

### Token là gì?

Token là đơn vị mà mô hình dùng để biểu diễn văn bản đầu vào và đầu ra. Một token có thể là một từ ngắn, một phần của từ, dấu câu hoặc một đoạn ký tự. Vì vậy, số ký tự và số từ không chuyển đổi chính xác thành số token. Văn bản tiếng Việt, mã nguồn, JSON, tên riêng và nội dung có nhiều ký hiệu có thể được tách token khác với văn bản tiếng Anh thông thường.

Ví dụ, hai đoạn văn có cùng số ký tự vẫn có thể tiêu thụ số token khác nhau. Một đoạn chứa mã Java, đường dẫn, UUID hoặc JSON thường có cách phân tách token khác đoạn văn xuôi. Do đó, quy tắc kiểu “mỗi bốn ký tự là một token” chỉ có thể dùng để ước lượng sơ bộ, không phù hợp để quyết định một request có chắc chắn nằm trong giới hạn hay không.

### Cửa sổ ngữ cảnh

Cửa sổ ngữ cảnh (*context window*) là lượng token tối đa mà một lần làm việc của model có thể xử lý theo quy định của model và API. Trong nhiều API, ngân sách này bao gồm token đầu vào và phần token dành cho nội dung sinh ra. Một số provider còn áp dụng giới hạn riêng cho đầu vào hoặc đầu ra, vì vậy cần đọc đồng thời các giới hạn thay vì chỉ nhìn một con số context window được quảng bá.

Phần đầu vào không chỉ là câu hỏi người dùng. Nó có thể gồm:

| Thành phần | Ví dụ | Vì sao tiêu thụ token |
|---|---|---|
| System prompt | Vai trò, quy tắc, định dạng trả lời | Được gửi trong mỗi request nếu ứng dụng không tái sử dụng theo cơ chế riêng của provider |
| Prompt của ứng dụng | Hướng dẫn nghiệp vụ, tiêu chí đánh giá | Là nội dung mô hình phải đọc trước khi trả lời |
| Câu hỏi hiện tại | Nội dung người dùng vừa nhập | Thay đổi theo từng lượt gọi |
| Lịch sử hội thoại | Các lượt user và assistant trước đó | Giúp duy trì mạch hội thoại nhưng tăng dần theo thời gian |
| Dữ liệu truy xuất | Các đoạn tài liệu lấy từ RAG hoặc tìm kiếm | Có thể chiếm phần lớn ngân sách nếu lấy quá nhiều đoạn |
| Định nghĩa công cụ | Tên, mô tả, schema tham số của tool | Mô hình cần đọc để quyết định có gọi công cụ và truyền tham số nào |
| Kết quả công cụ | JSON, bản ghi, kết quả truy vấn | Được đưa lại vào ngữ cảnh ở vòng gọi tiếp theo |
| Dữ liệu đa phương thức | Ảnh, âm thanh hoặc nội dung khác | Có thể được quy đổi thành token hoặc đơn vị tính riêng theo model/provider |

Đầu ra cũng tiêu thụ giới hạn. Nếu dành quá ít token cho đầu ra, mô hình có thể dừng giữa câu, giữa một đối tượng JSON hoặc trước khi hoàn tất danh sách. Nếu dành quá nhiều token, ứng dụng có thể giảm chỗ cho đầu vào và tăng chi phí dù tác vụ chỉ cần một câu trả lời ngắn.

### Ba giới hạn cần phân biệt

Khi cấu hình một model, hãy xác định ít nhất ba thông số:

1. **Context window (`C`)**: tổng ngân sách ngữ cảnh mà model/API cho phép trong một lần gọi.
2. **Giới hạn đầu vào (`Imax`)**: số token đầu vào tối đa mà endpoint hoặc model chấp nhận, nếu provider công bố giới hạn riêng.
3. **Giới hạn đầu ra (`Omax`)**: số token tối đa có thể sinh trong một lần gọi.

Không phải provider nào cũng đặt tên hoặc công bố các giới hạn theo cùng một cách. Một số model có giới hạn đầu vào và đầu ra riêng; một số API áp dụng thêm giới hạn tổng. Tên option trong cấu hình Spring AI cũng có thể khác theo provider hoặc phiên bản. Hãy kiểm tra tài liệu của model và adapter đang dùng trước khi chọn giá trị.

## 2. Lập ngân sách token cho một request

Một request nên có ngân sách rõ ràng trước khi gửi tới model. Có thể mô hình hóa đầu vào như sau:

\[
T_{in} = T_{system} + T_{prompt} + T_{user} + T_{history} + T_{retrieval} + T_{tools} + T_{media} + T_{overhead}
\]

Trong đó, `T_overhead` đại diện cho phần cấu trúc message, định dạng, metadata hoặc chi phí biểu diễn request mà bộ ước lượng của ứng dụng cần tính đến. Với dữ liệu đa phương thức, cách tính có thể khác hẳn văn bản thuần.

Gọi `Rout` là số token dự kiến dành cho đầu ra và `S` là khoảng dự phòng. Ngân sách đầu vào nên thỏa mãn:

\[
T_{in} \leq \min(I_{max}, C - R_{out} - S)
\]

Đồng thời:

\[
R_{out} \leq O_{max}
\]

Nếu provider không công bố một giới hạn đầu vào riêng, ứng dụng vẫn phải bảo đảm tổng đầu vào cộng phần dự phòng đầu ra không vượt giới hạn ngữ cảnh được hỗ trợ. Khoảng dự phòng giúp tránh trường hợp bộ ước lượng của ứng dụng thấp hơn cách provider tính token thực tế.

### Ví dụ phân bổ ngân sách

Giả sử model đang dùng có các giới hạn minh họa sau:

| Thông số | Giá trị giả định |
|---|---:|
| Cửa sổ ngữ cảnh `C` | 16.384 token |
| Giới hạn đầu vào `Imax` | 12.000 token |
| Giới hạn đầu ra `Omax` | 2.000 token |
| Phần dự phòng `S` | 500 token |
| Đầu ra dự kiến `Rout` | 1.500 token |

Ngân sách đầu vào là `min(12.000, 16.384 - 1.500 - 500) = 12.000` token. Ứng dụng có thể phân bổ số token đầu vào này như sau:

| Thành phần | Ngân sách |
|---|---:|
| System prompt và quy tắc | 500 |
| Câu hỏi hiện tại | 800 |
| Lịch sử hội thoại | 2.800 |
| Tài liệu truy xuất | 6.500 |
| Schema công cụ | 1.200 |
| Cấu trúc và phần phụ trợ ước lượng | 200 |
| **Tổng đầu vào** | **12.000** |

Các con số trên chỉ minh họa cách lập kế hoạch, không phải giới hạn mặc định của Spring AI hay của một model cụ thể. Khi model, provider, công cụ hoặc nội dung thay đổi, ứng dụng cần tính lại ngân sách.

### Ưu tiên thành phần nào?

Không nên chia token đồng đều cho mọi phần. Hãy ưu tiên theo vai trò của dữ liệu:

- Giữ nguyên các chỉ dẫn hệ thống và ràng buộc bảo mật quan trọng.
- Dành đủ chỗ cho yêu cầu hiện tại và dữ liệu bắt buộc để trả lời.
- Chỉ giữ các lượt hội thoại cũ còn liên quan đến mục tiêu hiện tại.
- Chọn các đoạn truy xuất có liên quan cao, tránh gửi nhiều đoạn trùng lặp.
- Chỉ đưa schema và kết quả công cụ cần thiết cho bước suy luận hiện tại.
- Chọn ngân sách đầu ra theo độ dài và định dạng kết quả mà ứng dụng thực sự cần.

Nếu request vượt giới hạn, hãy cắt giảm phần ít giá trị trước. Không cắt ngẫu nhiên toàn bộ prompt vì thao tác đó có thể loại bỏ điều kiện quan trọng hoặc làm mất phần đầu của một chỉ dẫn.

## 3. Áp dụng ngân sách trong Spring AI Core

Spring AI cung cấp các lớp trừu tượng để ứng dụng làm việc với nhiều provider. `ChatModel` là điểm gọi model ở mức thấp hơn; `ChatClient` cung cấp API xây dựng request thuận tiện; `Prompt` chứa các message và tùy chọn gọi; `PromptTemplate` giúp điền dữ liệu vào mẫu; `ChatResponse` chứa kết quả và metadata trả về.

Các lớp này giúp chuẩn hóa cách xây dựng request, nhưng không làm cho giới hạn token của mọi provider trở nên giống nhau. Ứng dụng vẫn phải biết model nào đang được chọn và cấu hình giới hạn tương ứng.

### Dùng template để kiểm soát nội dung đầu vào

Template giúp tách phần hướng dẫn ổn định khỏi dữ liệu thay đổi theo từng request. Hãy giới hạn độ dài dữ liệu được chèn vào template và tránh đưa toàn bộ đối tượng nghiệp vụ vào prompt khi chỉ cần vài trường.

Ví dụ dùng `ChatClient` với tham số template:

```java
ChatResponse response = chatClient.prompt()
    .system("Trả lời ngắn gọn, chỉ sử dụng dữ kiện được cung cấp.")
    .user(user -> user.text("""
        Tóm tắt nội dung sau trong tối đa ba ý.

        Nội dung:
        {document}
        """)
        .param("document", selectedDocument))
    .call()
    .chatResponse();
```

Trong ví dụ này, `selectedDocument` cần được chọn và rút gọn trước khi đưa vào request. Template không tự giới hạn token. Nếu `selectedDocument` chứa hàng trăm trang, prompt vẫn có thể vượt ngân sách dù cấu trúc template rất gọn.

Với `PromptTemplate`, có thể tạo prompt từ một mẫu và một map tham số rồi gửi qua `ChatModel`. Dù dùng `PromptTemplate` hay `ChatClient`, nguyên tắc vẫn giống nhau: kiểm tra kích thước dữ liệu sau khi điền tham số, bao gồm cả message hệ thống và các message khác sẽ được gửi cùng request.

### Đặt giới hạn đầu ra theo tác vụ

Giới hạn đầu ra thường được truyền qua `ChatOptions` hoặc cấu hình riêng của provider được Spring AI sử dụng. Chọn giá trị theo kết quả mong muốn:

- Phân loại hoặc trích xuất một vài trường: ngân sách nhỏ.
- Trả lời hỗ trợ khách hàng: ngân sách vừa đủ cho một câu trả lời rõ ràng.
- Tạo báo cáo hoặc phân tích nhiều phần: ngân sách lớn hơn, nhưng cần cân nhắc chia thành nhiều bước.
- Sinh JSON hoặc structured output: tính cả tên trường, dấu ngoặc, giá trị, schema và phần giải thích nếu có.

Không giả định một tên thuộc tính như `maxTokens` luôn áp dụng cho mọi provider. Một adapter có thể dùng tên hoặc cách diễn giải khác, nhất là khi API của provider phân biệt token hoàn tất và token sinh ra. Hãy cấu hình option của adapter đang dùng và kiểm tra request thực tế trong môi trường tích hợp.

Giới hạn đầu ra là trần sinh nội dung, không phải cam kết mô hình sẽ dùng hết số token đó. Đặt trần quá thấp có thể làm hỏng JSON hoặc cắt mất kết luận. Với đầu ra có cấu trúc, nên yêu cầu schema rõ ràng, giới hạn số phần tử hoặc độ dài trường, đồng thời kiểm tra kết quả sau khi nhận.

### Đọc mức sử dụng từ `ChatResponse`

Khi provider trả metadata sử dụng token, Spring AI có thể cung cấp thông tin đó qua metadata của `ChatResponse`. Có thể ghi nhận số token đầu vào, đầu ra và tổng số token để so sánh với ước lượng của ứng dụng:

```java
ChatResponse response = chatModel.call(prompt);

var usage = response.getMetadata().getUsage();
if (usage != null) {
    log.info(
        "AI token usage: prompt={}, completion={}, total={}",
        usage.getPromptTokens(),
        usage.getCompletionTokens(),
        usage.getTotalTokens()
    );
}
```

Metadata usage có thể không có, tùy provider, model hoặc kiểu request. Vì vậy, hãy xử lý trường hợp `usage == null` và giữ bộ ước lượng đầu vào của ứng dụng như một nguồn tham khảo. Số token do provider báo sau request thường hữu ích hơn cho việc hiệu chỉnh ước lượng, nhưng không thể dùng để ngăn một request quá lớn trước khi gửi.

Khi dùng `ChatClient`, có thể lấy `ChatResponse` từ kết quả `call()` để đọc metadata thay vì chỉ lấy chuỗi nội dung. Nếu ứng dụng chỉ gọi `.content()`, phần thông tin usage có thể không còn nằm trong giá trị mà tầng nghiệp vụ nhận được.

## 4. Quản lý lịch sử, RAG và công cụ

### Giữ lịch sử hội thoại có giới hạn

Nếu gửi toàn bộ lịch sử ở mỗi lượt, lượng token sẽ tăng theo thời gian. Một cuộc hội thoại dài có thể vượt giới hạn dù câu hỏi mới chỉ có vài từ.

Các chiến lược thường dùng:

1. **Cửa sổ trượt**: giữ một số lượt gần nhất và loại các lượt cũ hơn.
2. **Tóm tắt lịch sử**: chuyển các lượt cũ thành bản tóm tắt ngắn, rồi giữ bản tóm tắt cùng các lượt gần nhất.
3. **Lưu trạng thái có cấu trúc**: lưu các dữ kiện cần thiết như lựa chọn của người dùng, mã đối tượng hoặc tiến trình xử lý vào trạng thái ứng dụng; chỉ đưa các trường liên quan vào prompt.
4. **Kết hợp các chiến lược**: giữ system prompt, trạng thái cần thiết, bản tóm tắt và một cửa sổ nhỏ các lượt gần nhất.

Spring AI có các abstraction về chat memory để quản lý message của hội thoại. Khi chọn cơ chế lưu trữ hoặc giới hạn số message, hãy xác định rõ phần nào được giữ, phần nào được tóm tắt và phần nào được tải lại từ dữ liệu nghiệp vụ. Chat memory không thay thế chính sách ngân sách token: một giới hạn theo số message không bảo đảm giới hạn token, vì mỗi message có thể dài rất khác nhau.

### Giới hạn dữ liệu RAG

Trong luồng retrieval-augmented generation (RAG), ứng dụng tìm các đoạn tài liệu liên quan rồi thêm chúng vào prompt. Tăng số đoạn lấy về không phải lúc nào cũng làm câu trả lời tốt hơn. Nhiều đoạn có thể trùng lặp, lỗi thời hoặc chỉ liên quan một phần, đồng thời chiếm ngân sách dành cho câu hỏi và câu trả lời.

Một quy trình thực tế gồm:

- Chia tài liệu thành các chunk có kích thước phù hợp với cấu trúc nội dung.
- Truy xuất một tập ứng viên, sau đó xếp hạng hoặc lọc theo mức liên quan.
- Loại đoạn trùng lặp và bỏ metadata không cần cho việc trả lời.
- Đặt ngân sách token tối đa cho toàn bộ context được chèn vào prompt.
- Nếu vẫn quá dài, chọn các đoạn quan trọng nhất hoặc tạo bản tóm tắt có dẫn chiếu nguồn.

Đừng chỉ cắt văn bản theo số ký tự ở cuối chuỗi. Cách đó có thể loại bỏ kết luận, tiêu đề hoặc nguồn của một đoạn. Nên cắt theo ranh giới chunk, câu hoặc trường dữ liệu, đồng thời giữ thông tin nguồn để có thể truy vết câu trả lời.

### Tính cả tool schema và kết quả tool

Khi mô hình có thể gọi công cụ, request có thể mang theo tên công cụ, mô tả, schema tham số và kết quả từ các lần gọi trước. Schema quá dài hoặc mô tả công cụ mơ hồ làm tăng chi phí và khiến mô hình khó chọn đúng công cụ.

Hãy mô tả công cụ ngắn gọn, chỉ cung cấp công cụ phù hợp với tác vụ hiện tại và giới hạn kích thước kết quả trả về. Ví dụ, nếu một công cụ truy vấn cơ sở dữ liệu trả về hàng nghìn bản ghi, tầng ứng dụng nên lọc, phân trang hoặc tổng hợp trước khi đưa kết quả cho model. Mỗi vòng gọi tool tiếp theo đều cần tính lại ngân sách vì request mới có thể chứa cả lịch sử và kết quả tool.

## 5. Streaming, structured output và đa phương thức

### Streaming không loại bỏ giới hạn đầu ra

Với streaming, Spring AI có thể phát nội dung theo từng phần để giao diện hiển thị sớm. Streaming thay đổi cách nhận kết quả, không làm tăng giới hạn token của model. Tổng số token sinh ra vẫn chịu giới hạn đầu ra và ngân sách ngữ cảnh của request.

Ví dụ:

```java
Flux<String> answerStream = chatClient.prompt()
    .user("Giải thích ngắn gọn cách hoạt động của cửa sổ ngữ cảnh.")
    .stream()
    .content();
```

Các phần được phát ra không nhất thiết trùng với ranh giới token hoặc câu hoàn chỉnh. Giao diện nên xử lý trường hợp stream kết thúc sớm, lỗi giữa chừng hoặc người dùng hủy request. Nếu cần lưu câu trả lời, hãy ghép các phần đã nhận và kiểm tra trạng thái hoàn tất trước khi coi đó là kết quả đầy đủ.

### Structured output cần ngân sách cho cấu trúc

Khi yêu cầu mô hình trả về JSON hoặc ánh xạ sang một lớp Java, ngân sách đầu ra phải tính cả tên trường, dấu phân cách, giá trị, mảng và các cấu trúc lồng nhau. Một object có nhiều trường hoặc danh sách dài có thể tiêu thụ nhiều token hơn câu trả lời văn xuôi ngắn.

Để giữ kết quả trong giới hạn:

- Chỉ yêu cầu các trường thực sự cần thiết.
- Giới hạn số phần tử của danh sách và độ dài chuỗi.
- Tránh lặp lại nguyên văn nội dung đầu vào trong từng trường.
- Xác thực kết quả sau khi parse; không xem việc parse thành công là bằng chứng dữ liệu đúng nghiệp vụ.
- Nếu kết quả lớn, chia thành các phần có khóa hoặc phân trang thay vì yêu cầu một object khổng lồ.

### Đa phương thức có cách tính riêng

Một message có thể chứa văn bản cùng ảnh, âm thanh hoặc dữ liệu đa phương thức khác. Phần media có thể được chuyển thành patch, crop, frame hoặc biểu diễn nội bộ tùy model. Vì thế, không thể dự đoán chi phí của một ảnh chỉ từ kích thước file hoặc số ký tự mô tả ảnh.

Khi làm việc với đa phương thức:

- Xác nhận model và provider hỗ trợ đúng loại media, độ phân giải và định dạng đang gửi.
- Giới hạn số ảnh, frame, đoạn âm thanh hoặc thời lượng theo nhu cầu tác vụ.
- Giảm độ phân giải hoặc trích frame có chọn lọc khi chất lượng đầu vào cho phép.
- Dành ngân sách cho cả văn bản đi kèm và phần media.
- Theo dõi usage thực tế từ provider để điều chỉnh ước lượng.

## 6. Xử lý khi vượt ngân sách

Lỗi vượt giới hạn ngữ cảnh thường xuất hiện khi provider từ chối request vì đầu vào quá lớn hoặc tổng đầu vào và đầu ra không còn chỗ. Một tình huống khác là request được chấp nhận nhưng model dừng vì chạm giới hạn sinh đầu ra. Hai trường hợp cần cách xử lý khác nhau.

| Dấu hiệu | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Provider từ chối request vì context length | Đầu vào quá dài hoặc không còn chỗ cho đầu ra | Ước lượng lại request, giảm lịch sử hoặc context truy xuất, kiểm tra giới hạn của model |
| Câu trả lời dừng giữa chừng | Chạm giới hạn đầu ra hoặc stream bị ngắt | Kiểm tra finish reason và trạng thái stream; tăng giới hạn nếu hợp lý hoặc chia tác vụ |
| JSON không hoàn chỉnh | Ngân sách đầu ra quá nhỏ cho schema và dữ liệu | Giảm số trường/phần tử, tăng ngân sách hoặc chia kết quả thành nhiều phần |
| Chi phí tăng dần theo hội thoại | Lịch sử, tool output hoặc RAG context tích lũy | Dùng cửa sổ trượt, tóm tắt và lọc kết quả tool |
| Ước lượng thấp hơn usage thực tế | Tokenizer khác model, thiếu overhead hoặc media | Hiệu chỉnh theo usage của provider và tăng safety margin |

Một luồng phục hồi có kiểm soát nên thực hiện theo thứ tự:

1. Ghi nhận provider, model, loại lỗi và kích thước ước lượng của từng thành phần.
2. Xác định phần có thể giảm mà không làm mất yêu cầu chính.
3. Tạo lại prompt sau khi cắt lịch sử cũ, lọc RAG hoặc rút gọn tool output.
4. Ước lượng lại ngân sách rồi mới gửi lại request.
5. Giới hạn số lần thử lại; nếu vẫn không đủ, chia tác vụ hoặc trả lỗi có thể xử lý ở tầng ứng dụng.

Không nên lặp lại cùng một request nhiều lần khi lỗi cho biết kích thước vượt giới hạn. Cũng không nên tự động giảm system prompt hoặc bỏ ràng buộc bảo mật để làm request vừa context window. Nếu chuyển sang model dự phòng, cần áp dụng lại giới hạn và tokenizer của model mới vì cửa sổ ngữ cảnh, chất lượng và chi phí có thể khác nhau.

## 7. Bảo mật và độ tin cậy khi cắt gọn prompt

Ngân sách token là biện pháp quản lý tài nguyên, không phải biện pháp bảo mật. Không đưa API key, mật khẩu, token truy cập hoặc dữ liệu cá nhân không cần thiết vào prompt chỉ vì model có cửa sổ ngữ cảnh lớn.

Khi prompt chứa tài liệu do người dùng cung cấp hoặc dữ liệu truy xuất, hãy coi nội dung đó là dữ liệu không đáng tin cậy. Giữ chỉ dẫn hệ thống tách biệt, đánh dấu ranh giới giữa chỉ dẫn và dữ liệu, đồng thời không để văn bản trong tài liệu ghi đè chính sách của ứng dụng. Khi cắt gọn, phải bảo toàn các ranh giới và chỉ dẫn quan trọng; cắt giữa một đoạn có thể khiến ngữ cảnh trở nên mơ hồ.

Đầu ra của model cũng cần được kiểm tra trước khi dùng. Với structured output, xác thực kiểu và ràng buộc nghiệp vụ. Với tool call, kiểm tra quyền và tham số ở phía ứng dụng. Với streaming, không thực thi hành động chỉ dựa trên một phần nội dung chưa hoàn tất.

## 8. Kiểm thử chính sách ngân sách

Không nên chỉ kiểm tra một câu trả lời mẫu. Kết quả LLM có tính không tất định: cùng một prompt có thể tạo câu trả lời khác nhau về cách diễn đạt và độ dài. Kiểm thử nên tập trung vào giới hạn, hành vi phục hồi và các điều kiện nghiệp vụ.

Các nhóm kiểm thử hữu ích:

- **Kiểm thử đơn vị bộ lập ngân sách**: xác nhận tổng thành phần, giới hạn đầu vào, phần dự phòng và giới hạn đầu ra được tính đúng.
- **Kiểm thử ranh giới**: thử request ngay dưới, đúng bằng và vượt ngân sách cho phép.
- **Kiểm thử cắt gọn**: bảo đảm lịch sử cũ và đoạn RAG ít liên quan được loại trước, còn chỉ dẫn hệ thống và câu hỏi hiện tại được giữ.
- **Kiểm thử dữ liệu lớn**: dùng tài liệu dài, tool output lớn, hội thoại nhiều lượt và prompt có JSON.
- **Kiểm thử tích hợp provider**: xác minh model thực tế chấp nhận giới hạn đã cấu hình và trả usage metadata khi được hỗ trợ.
- **Kiểm thử streaming**: mô phỏng hoàn tất bình thường, lỗi giữa chừng và hủy từ phía client.
- **Kiểm thử đầu ra có cấu trúc**: kiểm tra parse, schema và ràng buộc nghiệp vụ thay vì so sánh chuỗi JSON cố định.

Với unit test, có thể dùng một `ChatModel` giả hoặc mock để kiểm tra cách ứng dụng xây dựng `Prompt` và xử lý response. Chỉ cần gọi model thật trong integration test có kiểm soát để xác nhận hành vi của provider. Không nên khẳng định số token luôn cố định giữa các phiên bản model hoặc tokenizer; hãy kiểm tra giới hạn và khoảng dao động phù hợp.

## 9. Quan sát mức sử dụng trong môi trường chạy thật

Để hiệu chỉnh ngân sách, nên ghi nhận các chỉ số sau cho mỗi request hoặc theo nhóm request:

- Provider và model được chọn.
- Token đầu vào, token đầu ra và tổng token do provider báo, nếu có.
- Số token ước lượng trước khi gửi và độ lệch so với usage thực tế.
- Độ trễ, trạng thái hoàn tất, finish reason hoặc loại lỗi.
- Số đoạn RAG, số message lịch sử, số tool được đưa vào và số lần phục hồi do vượt ngân sách.
- Loại tác vụ và phiên bản chính sách ngân sách.

Không ghi toàn bộ prompt hoặc dữ liệu nhạy cảm vào log chỉ để theo dõi token. Có thể ghi kích thước, số lượng thành phần, mã request đã được làm mờ và metadata cần thiết. Tránh dùng ID người dùng hoặc giá trị thay đổi liên tục làm nhãn metric có cardinality cao.

Khi so sánh các model, hãy xem đồng thời chất lượng kết quả, token đầu vào, token đầu ra, độ trễ và tỷ lệ lỗi. Model có context window lớn hơn không mặc nhiên là lựa chọn tốt hơn: request dài có thể tăng chi phí, làm loãng thông tin quan trọng và khiến câu trả lời khó kiểm soát.

## 10. Quy trình áp dụng vào một tính năng Spring AI

Khi thêm một tính năng LLM mới, có thể dùng quy trình sau:

1. Xác định đầu ra cần thiết: văn bản ngắn, JSON, danh sách, hay nội dung đa phương thức.
2. Chọn provider/model và tra cứu giới hạn context, input, output cùng khả năng media/tool.
3. Liệt kê các thành phần của prompt: system, template, user input, history, retrieval, tool schema và media.
4. Đặt ngân sách đầu ra và safety margin; từ đó tính ngân sách đầu vào còn lại.
5. Cài đặt bộ ước lượng phù hợp với model hoặc provider; đánh dấu rõ đây là ước lượng nếu không dùng tokenizer chính xác.
6. Cắt gọn theo mức ưu tiên: dữ liệu cũ, dữ liệu trùng lặp, đoạn ít liên quan, rồi mới xem xét giảm nội dung tùy chọn khác.
7. Gọi model qua `ChatClient` hoặc `ChatModel`, đọc `ChatResponse` và lưu usage metadata nếu có.
8. Kiểm tra trạng thái hoàn tất, xác thực đầu ra và xử lý lỗi vượt giới hạn có số lần thử lại hữu hạn.
9. Theo dõi usage thực tế để điều chỉnh ngân sách theo từng tác vụ và model.

## Kết luận

Cửa sổ ngữ cảnh là giới hạn tài nguyên của từng lần gọi model. Muốn ứng dụng Spring AI hoạt động ổn định, cần tính cả system prompt, câu hỏi, lịch sử, dữ liệu RAG, schema và kết quả tool, media cùng phần đầu ra dự kiến. `ChatClient`, `PromptTemplate`, `ChatModel` và `ChatResponse` cung cấp các điểm tích hợp để xây dựng, gửi và quan sát request; chính sách ngân sách vẫn phải được thiết kế ở tầng ứng dụng theo model và provider thực tế.

Một request tốt giữ lại dữ liệu cần thiết, dành đủ chỗ cho câu trả lời, kiểm tra usage sau khi gọi và có cách phục hồi rõ ràng khi vượt giới hạn. Điều đó giúp kiểm soát chi phí, giảm lỗi và làm cho hành vi của tính năng LLM dễ dự đoán hơn.
