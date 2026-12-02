# Chọn kích thước đoạn theo cấu trúc nội dung và nhu cầu truy xuất

Trong ứng dụng Retrieval-Augmented Generation (RAG), kích thước chunk ảnh hưởng trực tiếp đến việc hệ thống tìm được bằng chứng nào và mô hình ngôn ngữ nhận được bao nhiêu thông tin để trả lời. Chunk quá lớn thường chứa nhiều nội dung không liên quan; chunk quá nhỏ có thể làm mất định nghĩa, điều kiện hoặc mối liên hệ giữa các ý. Vì vậy, không nên chọn kích thước chỉ dựa trên một con số cố định.

Trong module **SPRING_AI_RAG**, việc chia nhỏ tài liệu cần được thiết kế cùng với cấu trúc nguồn dữ liệu, mô hình embedding, cách truy xuất và ngân sách context. Mục tiêu là tạo ra những đơn vị đủ độc lập để tìm kiếm, đồng thời giữ nguyên ý nghĩa cần thiết để mô hình có thể sử dụng bằng chứng một cách chính xác.

## 1. Kích thước chunk quyết định điều gì?

Chunk là đơn vị nội dung được đưa vào bước embedding và lập chỉ mục. Khi người dùng đặt câu hỏi, retriever tìm các chunk có liên quan rồi chuyển nội dung của chúng vào context. Kích thước chunk tác động đến cả hai giai đoạn.

- **Khả năng tìm kiếm:** chunk càng tập trung vào một chủ đề thì embedding càng có cơ hội biểu diễn đúng chủ đề đó. Chunk chứa nhiều chủ đề có thể tạo ra vector kém đặc trưng cho câu hỏi cụ thể.
- **Mức độ đầy đủ của bằng chứng:** một chunk cần giữ đủ câu giải thích, điều kiện, ngoại lệ và tham chiếu để người đọc hiểu nội dung.
- **Số lượng kết quả:** với cùng một tài liệu, chunk nhỏ tạo ra nhiều đơn vị tìm kiếm hơn; chunk lớn tạo ra ít đơn vị hơn.
- **Độ dài context:** mỗi chunk được đưa vào prompt chiếm một phần ngân sách token. Kích thước và số lượng kết quả cùng quyết định lượng thông tin mô hình phải xử lý.
- **Chi phí và độ trễ:** nhiều chunk làm tăng số embedding cần tạo, số vector cần lưu và khối lượng tìm kiếm; chunk lớn có thể làm tăng token đưa vào mô hình sinh.

Có thể hình dung sự đánh đổi:

~~~text
CHUNK NHỎ
+ Nội dung tập trung, truy xuất chi tiết
+ Dễ bỏ qua phần không liên quan
- Dễ tách rời định nghĩa, điều kiện hoặc ngoại lệ
- Tăng số chunk, vector và metadata

CHUNK LỚN
+ Giữ được nhiều ngữ cảnh liền mạch
+ Giảm số đơn vị cần lập chỉ mục
- Dễ chứa nhiều chủ đề không liên quan
- Tốn token context và có thể làm mờ bằng chứng
~~~

Không có kích thước tối ưu cho mọi tài liệu. Một hướng dẫn thao tác, một hợp đồng, một bảng giá và một kho mã nguồn có cấu trúc khác nhau. Cùng một kích thước có thể phù hợp với hướng dẫn dạng đoạn văn nhưng làm hỏng quan hệ giữa các dòng trong bảng hoặc giữa một hàm và phần khai báo của nó.

## 2. Chọn đơn vị theo cấu trúc trước khi chọn số token

Điểm bắt đầu tốt là xác định đơn vị thông tin tự nhiên của tài liệu. Cấu trúc này thường thể hiện qua tiêu đề, mục, đoạn văn, bước quy trình, điều khoản, hàng bảng hoặc khối mã.

| Loại nội dung | Đơn vị nên ưu tiên | Điều cần giữ cùng nhau |
|---|---|---|
| Hướng dẫn và bài viết | Tiêu đề, mục và các đoạn văn liên quan | Chủ đề, giải thích, ví dụ và lưu ý |
| Quy trình thao tác | Một bước hoặc một nhóm bước phụ thuộc nhau | Điều kiện bắt đầu, hành động và kết quả |
| Chính sách và hợp đồng | Một điều khoản hoặc nhóm điều khoản có quan hệ | Định nghĩa, điều kiện, ngoại lệ và dẫn chiếu |
| Hỏi đáp | Một câu hỏi cùng câu trả lời đầy đủ | Câu hỏi, câu trả lời và điều kiện áp dụng |
| Bảng dữ liệu | Một hàng hoặc nhóm hàng có chung tiêu đề cột | Tên cột, đơn vị, giá trị và chú thích |
| Mã nguồn | Một lớp, phương thức hoặc khối logic có thể hiểu độc lập | Tên lớp, chữ ký, phần thân, kiểu dữ liệu và chú thích liên quan |
| Tài liệu kỹ thuật API | Một endpoint hoặc một thao tác API | HTTP method, đường dẫn, tham số, schema và phản hồi |

Ví dụ, tài liệu có cấu trúc:

~~~text
3. Quy trình phê duyệt chi phí
   3.1. Điều kiện
        Chỉ yêu cầu hợp lệ mới được gửi phê duyệt.
   3.2. Các bước
        Bước 1: Nhân viên tạo yêu cầu.
        Bước 2: Quản lý kiểm tra.
        Bước 3: Bộ phận tài chính xác nhận.
   3.3. Ngoại lệ
        Khoản chi vượt hạn mức cần cấp có thẩm quyền phê duyệt.
~~~

Nếu cắt đúng theo giới hạn ký tự mà không quan tâm cấu trúc, hệ thống có thể tạo một chunk chỉ chứa câu “Khoản chi vượt hạn mức cần cấp có thẩm quyền phê duyệt” mà không biết hạn mức hoặc quy trình nào đang được nói đến. Chia theo mục giúp giữ tiêu đề và nội dung liên quan cùng nhau.

### Cấu trúc là ranh giới ưu tiên, kích thước là giới hạn kiểm soát

Nên tách theo ranh giới ngữ nghĩa trước, sau đó mới dùng giới hạn token để tránh chunk quá dài. Nếu một mục nhỏ hơn giới hạn, có thể giữ nguyên mục. Nếu mục quá dài, tiếp tục chia theo đoạn văn, danh sách hoặc câu. Nếu một đoạn vẫn quá dài, mới dùng cơ chế chia theo token hoặc ký tự có kiểm soát.

Một chiến lược phân cấp thường hiệu quả:

1. Tách tài liệu theo chương hoặc tiêu đề cấp cao.
2. Trong mỗi mục, tách theo đoạn văn, danh sách hoặc đơn vị nghiệp vụ.
3. Nếu một đơn vị vượt giới hạn, chia tiếp theo câu hoặc token.
4. Giữ tiêu đề, đường dẫn mục và metadata nguồn cho từng chunk.
5. Kiểm tra các chunk ở ranh giới để chắc chắn không mất điều kiện hoặc ý nghĩa.

Không nên tách tiêu đề thành một chunk rời nếu tiêu đề là thông tin cần để hiểu các chunk con. Có thể lặp lại tiêu đề hoặc đường dẫn mục trong nội dung chunk, hoặc lưu nó trong metadata để khi truy xuất có thể dựng lại ngữ cảnh.

## 3. Đo kích thước bằng token và hiểu các giới hạn

Token là đơn vị mà mô hình xử lý văn bản. Số token không tương đương cố định với số từ hoặc số ký tự. Văn bản tiếng Việt, mã nguồn, URL, bảng và chuỗi định danh có thể được tách token khác nhau.

Vì vậy, khi cấu hình chunk size, cần phân biệt:

- **Số ký tự:** dễ tính và có thể dùng trong một số bộ chia, nhưng chỉ là ước lượng thô về độ dài đầu vào của mô hình.
- **Số token:** phản ánh gần hơn lượng văn bản mà mô hình embedding hoặc mô hình sinh phải xử lý.
- **Độ dài ngữ nghĩa:** lượng thông tin cần thiết để hiểu trọn một ý. Đây là yếu tố cấu trúc, không thể thay thế hoàn toàn bằng một con số token.

Hai giới hạn token cũng cần được phân biệt. Mô hình embedding có giới hạn đầu vào riêng; mô hình sinh có giới hạn context riêng. Một chunk hợp lệ với mô hình embedding vẫn có thể chiếm quá nhiều context khi retriever lấy nhiều chunk cùng lúc.

Ngân sách prompt có thể được xem xét theo công thức khái niệm:

~~~text
Token context khả dụng
  = Giới hạn đầu vào của mô hình sinh
  - Token chỉ dẫn hệ thống
  - Token câu hỏi và lịch sử hội thoại
  - Token dành cho câu trả lời
  - Phần dự phòng cho định dạng và nội dung phát sinh
~~~

### Ví dụ tính ngân sách

Giả sử giới hạn đầu vào của mô hình sinh là 16.000 token. Prompt hệ thống và lịch sử hội thoại chiếm 2.000 token, câu hỏi chiếm 300 token, dự phòng cho câu trả lời là 2.000 token và dành 700 token cho định dạng cùng phần đệm. Khi đó, ngân sách còn lại cho nội dung truy xuất là:

\[
16.000 - 2.000 - 300 - 2.000 - 700 = 11.000 \text{ token}
\]

Nếu retriever lấy 5 chunk có độ dài trung bình 1.500 token, tổng nội dung truy xuất khoảng 7.500 token và nằm trong ngân sách giả định. Nếu lấy 10 chunk cùng độ dài, tổng là 15.000 token và vượt ngân sách. Đây chỉ là ví dụ minh họa; khi triển khai cần đo token thực tế bằng tokenizer tương ứng với mô hình đang dùng.

## 4. Kích thước, overlap và tính liên tục của ý nghĩa

**Overlap** là phần nội dung được lặp lại giữa hai chunk liền kề. Mục đích là giảm nguy cơ một thông tin quan trọng bị chia đúng tại ranh giới, khiến cả hai chunk đều thiếu phần cần thiết.

Ví dụ, một đoạn có ba câu:

~~~text
Chunk A:
Nhân viên tạo yêu cầu trên cổng nội bộ.
Quản lý trực tiếp kiểm tra thông tin và ngân sách.

Chunk B:
Quản lý trực tiếp kiểm tra thông tin và ngân sách.
Bộ phận tài chính xác nhận với các khoản vượt hạn mức.
~~~

Câu thứ hai được lặp lại để giữ liên hệ giữa bước kiểm tra và bước xác nhận. Tuy nhiên, overlap quá lớn làm tăng số token lặp lại, số vector, dung lượng lưu trữ và khả năng retriever trả về nhiều đoạn gần như giống nhau.

Nên xác định overlap dựa trên cách tài liệu bị chia:

- Với văn bản có ranh giới đoạn rõ, ưu tiên giữ nguyên đoạn hoặc mục; overlap có thể thấp hoặc không cần nếu các đơn vị đã độc lập.
- Với nội dung dài bị chia giữa các câu, có thể lặp một số câu hoặc một phần token để giữ mạch diễn giải.
- Với bảng và mã nguồn, cần giữ tiêu đề cột, chữ ký hàm hoặc phần khai báo liên quan; overlap theo số token đơn thuần có thể không đủ.
- Với các chunk theo điều khoản, nên ưu tiên sao chép tiêu đề và định nghĩa cần thiết thay vì lặp một đoạn văn tùy ý.

Overlap không sửa được một chiến lược chia sai cấu trúc. Nếu một ngoại lệ phải áp dụng cho nhiều điều khoản, việc lặp vài token ở ranh giới không đủ; cần giữ quan hệ tham chiếu hoặc đưa phần định nghĩa liên quan vào chunk.

## 5. Điều chỉnh kích thước theo kiểu câu hỏi và nhu cầu truy xuất

Câu hỏi của người dùng quyết định hệ thống cần tìm đơn vị thông tin nào. Nên xem xét các kiểu truy vấn thực tế thay vì chỉ dùng ví dụ tổng quát.

| Kiểu câu hỏi | Nhu cầu truy xuất | Hướng chọn chunk |
|---|---|---|
| Hỏi một dữ kiện cụ thể | Tìm câu hoặc đoạn chứa dữ kiện | Chunk tương đối nhỏ, có tiêu đề và nguồn |
| Hỏi giải thích một khái niệm | Cần định nghĩa cùng phần giải thích | Giữ trọn mục hoặc nhóm đoạn liên quan |
| Hỏi quy trình nhiều bước | Cần thứ tự và quan hệ giữa các bước | Giữ cả quy trình hoặc một nhóm bước phụ thuộc |
| Hỏi so sánh | Cần các đối tượng cùng tiêu chí | Giữ các mục so sánh và tiêu đề tiêu chí |
| Hỏi điều kiện và ngoại lệ | Cần quy tắc cùng phần giới hạn áp dụng | Giữ điều khoản, định nghĩa và ngoại lệ liên quan |
| Hỏi tổng hợp nhiều nguồn | Cần nhiều bằng chứng ở các vị trí khác nhau | Chunk có thể nhỏ hơn, kết hợp truy xuất nhiều lần và tổng hợp |

Ví dụ, câu hỏi “Hạn mức phê duyệt của trưởng phòng là bao nhiêu?” có thể cần một đoạn ngắn chứa đúng mức tiền và vai trò. Câu hỏi “Hãy mô tả toàn bộ quy trình phê duyệt chi phí và các trường hợp ngoại lệ” cần nhiều đoạn liên kết. Nếu mọi chunk đều rất nhỏ, retriever có thể lấy được một con số nhưng bỏ mất điều kiện áp dụng. Nếu mọi chunk đều rất lớn, kết quả tìm kiếm có thể chứa nhiều phần không cần thiết.

Với truy vấn tổng hợp, không nhất thiết tăng kích thước chunk để nhồi toàn bộ chủ đề vào một đơn vị. Có thể truy xuất nhiều chunk nhỏ có liên hệ, sau đó sắp xếp và ghép context. Điều quan trọng là giữ metadata để nhận biết các chunk thuộc cùng tài liệu, mục hoặc phiên bản.

## 6. Chọn kích thước theo từng loại tài liệu

### Hướng dẫn và bài viết

Ưu tiên chia theo tiêu đề và đoạn văn. Một chunk thường nên chứa một ý chính cùng phần giải thích hoặc ví dụ cần thiết. Nếu một mục có nhiều chủ đề độc lập, tách theo tiểu mục. Nếu mục ngắn nhưng phụ thuộc vào định nghĩa ở phần trước, có thể thêm đường dẫn tiêu đề hoặc phần định nghĩa vào nội dung chunk.

### Chính sách, quy định và hợp đồng

Ưu tiên điều khoản và tiểu khoản. Giữ số điều, tiêu đề, định nghĩa và các ngoại lệ đi cùng nhau. Khi điều khoản dẫn chiếu đến phần khác, giữ metadata tham chiếu hoặc bổ sung đoạn liên quan khi xây dựng context. Không chia tách một câu có điều kiện và ngoại lệ thành hai chunk khiến kết quả chỉ còn một nửa quy tắc.

### Bảng và dữ liệu có cấu trúc

Một hàng bảng không có tiêu đề cột thường khó hiểu khi đứng riêng. Khi chia bảng, hãy lặp lại tiêu đề cột và giữ đơn vị đo, bộ lọc hoặc chú thích áp dụng cho các hàng. Nếu một hàng chứa nhiều cột mô tả quan hệ, không tách tùy tiện từng ô thành các chunk độc lập.

Ví dụ:

~~~text
Bảng: Hạn mức phê duyệt theo vai trò
Đơn vị: triệu đồng

| Vai trò | Hạn mức tối đa | Cấp phê duyệt tiếp theo |
| Trưởng nhóm | 20 | Trưởng phòng |
| Trưởng phòng | 100 | Giám đốc |
~~~

Chunk chứa hàng “Trưởng phòng | 100 | Giám đốc” cần giữ tên bảng và đơn vị triệu đồng. Nếu thiếu hai thông tin đó, con số 100 có thể bị diễn giải sai.

### Mã nguồn và tài liệu API

Ưu tiên chia theo lớp, phương thức hoặc endpoint. Giữ phần khai báo cùng phần thân cần thiết, tên package hoặc lớp cha nếu chúng giúp hiểu ý nghĩa. Với API, một đơn vị nên chứa method, path, tham số, schema và phản hồi liên quan. Không chia một phương thức ở giữa chữ ký và phần thân nếu có thể tránh.

### Câu hỏi và câu trả lời

Giữ câu hỏi cùng câu trả lời, điều kiện áp dụng và nguồn. Nếu một câu trả lời quá dài, chia theo các phần của câu trả lời nhưng lặp lại câu hỏi hoặc tiêu đề để mỗi chunk vẫn có thể được hiểu độc lập.

## 7. Kết hợp cấu trúc và giới hạn token trong pipeline Spring AI

Spring AI cung cấp các thành phần xử lý Document và splitter để chuẩn bị dữ liệu trước khi lưu vào VectorStore. Tùy phiên bản và loại splitter, cách cấu hình có thể khác nhau. Một bộ chia theo token có thể giúp giới hạn độ dài, trong khi bộ tiền xử lý theo cấu trúc tài liệu giúp giữ tiêu đề, đoạn văn hoặc điều khoản.

Nên xem pipeline chia nhỏ là một chuỗi bước có trách nhiệm riêng:

~~~text
Nguồn tài liệu
     |
     v
Đọc và chuẩn hóa nội dung
     |
     v
Nhận diện cấu trúc
(tiêu đề, đoạn, bảng, điều khoản, mã)
     |
     v
Chia theo đơn vị ngữ nghĩa
     |
     v
Kiểm tra giới hạn token
     |
     +---- Nếu quá dài: chia tiếp có kiểm soát
     |
     v
Gắn tiêu đề và metadata nguồn
     |
     v
Kiểm tra chất lượng chunk
     |
     v
Embedding và lưu VectorStore
~~~

Ví dụ cấu hình dưới đây chỉ minh họa các quyết định mà ứng dụng cần quản lý. Đây không phải tên thuộc tính hay API cấu hình chuẩn của Spring AI:

~~~yaml
chunking:
  strategy: structure_then_token_limit
  target_tokens: 700
  max_tokens: 900
  overlap_tokens: 80
  preserve_headings: true
  repeat_table_headers: true
  preserve_code_blocks: true
  attach_source_metadata: true
~~~

Các con số trong ví dụ không phải giá trị mặc định hay khuyến nghị chung. Cần điều chỉnh chúng theo tokenizer, mô hình embedding, tài liệu nguồn, kiểu truy vấn và kết quả đánh giá. Với tài liệu có đơn vị ngữ nghĩa ngắn, bộ chia có thể tạo chunk ngắn hơn target. Với mục quá dài, nó cần chia tiếp để không vượt giới hạn tối đa.

Một quy trình xử lý có thể biểu diễn bằng mã giả Java:

~~~java
// Mã giả mô tả thứ tự xử lý, không phải API Spring AI cụ thể.
List<Document> documents = documentReader.read();

List<Document> normalized = normalizeAndPreserveSource(documents);

List<ContentUnit> units = structureParser.extractUnits(normalized);

List<Document> chunks = new ArrayList<>();
for (ContentUnit unit : units) {
    List<String> parts = tokenAwareSplitter.split(
        unit.text(),
        targetTokens,
        maxTokens,
        overlapTokens
    );

    for (String part : parts) {
        chunks.add(createChunk(
            part,
            unit.headingPath(),
            unit.sourceMetadata()
        ));
    }
}

validateChunks(chunks);
vectorStore.add(chunks);
~~~

Trong triển khai thực tế, cần kiểm tra cách splitter giữ metadata, cách xử lý nội dung rỗng, bảng, ký tự đặc biệt và tài liệu vượt giới hạn. Nếu splitter trả về Document mới, hãy xác minh các trường nguồn và quyền truy cập vẫn được giữ. Việc kiểm tra này đặc biệt quan trọng khi metadata dùng để giới hạn truy xuất theo tenant hoặc nhóm quyền.

## 8. Đánh giá kích thước bằng dữ liệu truy vấn thực tế

Không nên quyết định chunk size chỉ bằng cảm nhận khi đọc vài ví dụ. Hãy chuẩn bị một tập câu hỏi đại diện cho cách người dùng thực sự tìm kiếm, kèm các đoạn nguồn được xem là bằng chứng đúng. Tập đánh giá nên có câu hỏi tìm dữ kiện, giải thích, quy trình, điều kiện, ngoại lệ, so sánh và câu hỏi không có câu trả lời trong kho tri thức.

Có thể so sánh nhiều cấu hình trên cùng một tập dữ liệu:

| Cấu hình thử nghiệm | Kích thước mục tiêu | Overlap | Mục đích |
|---|---:|---:|---|
| A | 350 token | 0 | Kiểm tra truy xuất chi tiết |
| B | 700 token | 70 token | Kiểm tra cân bằng giữa chi tiết và ngữ cảnh |
| C | 1.000 token | 100 token | Kiểm tra khả năng giữ nội dung dài |
| D | Theo cấu trúc, giới hạn tối đa 900 token | Theo ranh giới | Đánh giá chiến lược ưu tiên ngữ nghĩa |

Đây là các cấu hình thử nghiệm minh họa, không phải kết luận rằng một cấu hình sẽ tốt hơn cấu hình khác. Cần giữ nguyên mô hình embedding, vector store, tham số truy xuất, mô hình sinh và tập câu hỏi trong mỗi lượt so sánh để kết quả phản ánh thay đổi của chiến lược chia nhỏ.

### Các chỉ số cần theo dõi

- **Recall@K:** trong K kết quả đầu tiên, hệ thống có tìm được các chunk chứa bằng chứng cần thiết hay không.
- **Precision@K:** tỷ lệ kết quả đầu tiên thực sự liên quan đến câu hỏi.
- **MRR hoặc nDCG:** đánh giá vị trí của kết quả phù hợp trong danh sách được xếp hạng.
- **Context precision:** tỷ lệ nội dung trong context có ích cho câu hỏi.
- **Context recall:** mức độ context bao phủ các bằng chứng cần thiết để trả lời.
- **Faithfulness:** câu trả lời có bám vào bằng chứng được cung cấp hay đưa ra thông tin không có căn cứ.
- **Citation correctness:** trích dẫn có trỏ đến đúng nguồn và đúng đoạn hỗ trợ phát biểu hay không.
- **Latency và cost:** thời gian truy xuất, số token prompt, token đầu ra và chi phí embedding hoặc sinh.

Không nên chỉ tối ưu một chỉ số. Chunk nhỏ có thể cải thiện khả năng tìm một câu cụ thể nhưng làm giảm tính đầy đủ của context. Chunk lớn có thể tăng context recall nhưng kéo theo nhiều nội dung thừa. Cần xem xét đồng thời chất lượng truy xuất, chất lượng câu trả lời và chi phí.

### Đọc kết quả để điều chỉnh

| Dấu hiệu | Nguyên nhân có thể | Hướng điều chỉnh |
|---|---|---|
| Tìm thấy đúng chủ đề nhưng thiếu điều kiện | Chunk bị cắt quá sát câu hoặc mục | Tăng đơn vị ngữ nghĩa, giữ điều kiện và ngoại lệ |
| Kết quả chứa nhiều phần không liên quan | Chunk chứa nhiều chủ đề | Chia theo tiêu đề hoặc đoạn nhỏ hơn |
| Chỉ tìm thấy một phần của quy trình | Quy trình bị chia thành các bước rời | Giữ nhóm bước phụ thuộc hoặc truy xuất nhiều chunk cùng mục |
| Bảng trả về con số nhưng mất đơn vị | Chunk thiếu tiêu đề hoặc chú thích | Lặp tiêu đề cột, tên bảng và đơn vị |
| Kết quả trùng lặp nhiều | Overlap lớn hoặc các chunk gần giống nhau | Giảm overlap, loại trùng hoặc gom kết quả theo nguồn |
| Context vượt ngân sách | Chunk dài hoặc lấy quá nhiều kết quả | Giới hạn tổng token, giảm K hoặc rerank và chọn lọc |
| Câu trả lời thiếu nguồn | Metadata nguồn bị mất khi chia nhỏ | Giữ ID tài liệu, trang, mục và đường dẫn nguồn |

## 9. Tối ưu chi phí và hiệu năng

Số lượng chunk ảnh hưởng tới chi phí lập chỉ mục. Với một tài liệu cố định, giảm kích thước chunk thường làm tăng số chunk, số lần tạo embedding và số vector lưu trữ. Overlap cũng làm tăng lượng nội dung lặp. Tuy nhiên, chunk quá lớn có thể làm tăng token context ở mỗi truy vấn và làm giảm chất lượng câu trả lời, dẫn đến phải truy vấn lại hoặc gọi mô hình nhiều lần.

Các yếu tố chính gồm:

- **Chi phí embedding:** số lượng chunk mới và số lần phải tạo lại embedding khi tài liệu thay đổi.
- **Dung lượng vector store:** số vector, kích thước vector, metadata và nội dung được lưu.
- **Chi phí truy xuất:** số lượng ứng viên, số bộ lọc, thao tác hợp nhất và reranking.
- **Chi phí mô hình sinh:** tổng token context và token đầu ra.
- **Độ trễ:** thời gian đọc, chia, embedding, truy xuất, reranking và sinh câu trả lời.

Nên tối ưu theo vòng đời tài liệu. Khi một mục nhỏ thay đổi, hệ thống có thể chỉ cập nhật các chunk thuộc mục đó nếu có định danh và cơ chế đồng bộ phù hợp. Nếu mỗi lần thay đổi đều chia lại và embedding toàn bộ kho, chi phí có thể tăng đáng kể. Ngược lại, cập nhật một chunk mà không loại bỏ vector cũ có thể tạo kết quả trùng hoặc dùng phiên bản lỗi thời.

Có thể giảm chi phí bằng cách:

1. Chỉ lập chỉ mục nội dung có giá trị truy xuất, loại bỏ header/footer lặp và phần rỗng.
2. Chia theo cấu trúc để tránh tạo nhiều chunk nhỏ vô nghĩa.
3. Chọn overlap vừa đủ cho kiểu tài liệu.
4. Dùng hash hoặc phiên bản để phát hiện nội dung không thay đổi và tránh embedding lại không cần thiết.
5. Giới hạn tổng token context thay vì chỉ giới hạn số chunk.
6. Dùng reranking trên tập ứng viên vừa phải, sau khi đã áp dụng bộ lọc quyền.
7. Theo dõi chi phí trên mỗi câu hỏi thành công, không chỉ chi phí trên mỗi lần gọi mô hình.

Không nên giảm kích thước hoặc số lượng chunk chỉ để giảm chi phí nếu điều đó khiến bằng chứng cần thiết bị bỏ sót. Một câu trả lời sai trong nghiệp vụ có thể gây chi phí xử lý lớn hơn phần tiết kiệm token.

## 10. Các lỗi chia nhỏ thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Dùng một kích thước cho mọi loại tài liệu | Bảng, hợp đồng và mã nguồn bị cắt sai cấu trúc | Chọn chiến lược theo loại nội dung |
| Chia theo ký tự mà không kiểm tra token | Chunk có thể vượt giới hạn mô hình hoặc quá ngắn | Đo bằng tokenizer tương ứng khi có thể |
| Cắt giữa điều kiện và ngoại lệ | Mô hình nhận bằng chứng không đầy đủ | Giữ điều khoản và ngoại lệ trong cùng đơn vị |
| Bỏ tiêu đề khi chia mục | Chunk mất chủ đề và khó truy xuất | Lặp tiêu đề hoặc lưu đường dẫn tiêu đề |
| Overlap quá lớn | Tăng vector, token và kết quả trùng | Đánh giá overlap bằng tập truy vấn |
| Không giữ metadata nguồn | Không thể dẫn nguồn hoặc cập nhật đúng chunk | Kế thừa ID tài liệu, phiên bản, trang và mục |
| Không giữ metadata quyền | Có nguy cơ truy xuất dữ liệu ngoài phạm vi | Kiểm tra tenant và ACL trên từng chunk |
| Chỉ đánh giá câu trả lời cuối | Không xác định được lỗi nằm ở chunk hay retriever | Lưu và đánh giá riêng các chunk được truy xuất |

Một chunk tốt cần đủ ngữ cảnh để hiểu, đủ tập trung để tìm kiếm và đủ thông tin nguồn để kiểm chứng. Kích thước chỉ là một phần của chất lượng; cách chia, metadata, mô hình embedding và chiến lược truy xuất cũng quyết định kết quả.

## 11. Quy trình chọn chunk size cho một nguồn dữ liệu mới

Khi đưa một loại tài liệu mới vào RAG, có thể thực hiện theo trình tự sau:

1. **Khảo sát nguồn:** xác định định dạng, ngôn ngữ, cấu trúc, độ dài, bảng, hình ảnh và các phần lặp.
2. **Xác định đơn vị ngữ nghĩa:** chọn tiêu đề, đoạn, điều khoản, hàng bảng, phương thức hoặc endpoint làm ranh giới ban đầu.
3. **Xác định giới hạn mô hình:** kiểm tra giới hạn đầu vào của mô hình embedding và ngân sách context của mô hình sinh.
4. **Tạo một số cấu hình thử:** thay đổi kích thước mục tiêu, giới hạn tối đa và overlap có kiểm soát.
5. **Kiểm tra chunk thủ công:** xem các chunk ngắn nhất, dài nhất, chunk ở ranh giới và chunk chứa điều kiện hoặc bảng.
6. **Đánh giá truy xuất:** chạy bộ câu hỏi mẫu, kiểm tra bằng chứng trong top K và các chỉ số liên quan.
7. **Đánh giá câu trả lời và chi phí:** kiểm tra độ bám nguồn, citation, latency, token và chi phí.
8. **Chọn cấu hình theo từng loại nguồn:** ghi lại cấu hình, phiên bản splitter và mô hình embedding để có thể tái tạo.
9. **Theo dõi sau triển khai:** quan sát truy vấn thất bại, thay đổi dữ liệu và phản hồi người dùng để điều chỉnh.

Nên lưu các thông tin như **chunk_id**, **document_id**, **document_version**, **chunk_index**, đường dẫn tiêu đề, số token ước tính, phiên bản splitter và mô hình embedding. Các trường này giúp so sánh kết quả giữa những lần thay đổi cấu hình và truy nguyên một câu trả lời về đúng phần tài liệu nguồn.

## 12. Ví dụ lựa chọn cho bộ quy định phê duyệt chi phí

Giả sử doanh nghiệp có bộ quy định phê duyệt chi phí gồm các phần: định nghĩa, hạn mức theo vai trò, quy trình xử lý, ngoại lệ và biểu mẫu. Người dùng thường hỏi ba nhóm câu hỏi: mức hạn mức cụ thể, cách thực hiện quy trình và trường hợp ngoại lệ.

Có thể lựa chọn như sau:

| Phần tài liệu | Cách chia | Lý do |
|---|---|---|
| Định nghĩa | Một định nghĩa hoặc nhóm định nghĩa liên quan | Giữ thuật ngữ đủ rõ để diễn giải |
| Hạn mức theo vai trò | Một hàng cùng tiêu đề bảng và đơn vị | Truy xuất đúng vai trò và con số |
| Quy trình | Một nhóm bước có quan hệ, chia tiếp nếu quá dài | Giữ thứ tự và trách nhiệm |
| Ngoại lệ | Một điều kiện cùng hậu quả và cấp phê duyệt | Tránh tách ngoại lệ khỏi quy tắc |
| Biểu mẫu | Một nhóm trường cùng mô tả và quy tắc bắt buộc | Giữ quan hệ giữa trường dữ liệu |

Sau khi lập chỉ mục, thử câu hỏi “Trưởng phòng được phê duyệt khoản chi tối đa bao nhiêu?” và kiểm tra chunk trả về có tên bảng, vai trò, số tiền và đơn vị. Tiếp theo, thử câu hỏi “Khoản chi vượt hạn mức xử lý thế nào?” và kiểm tra context có cả điều kiện vượt hạn mức lẫn cấp phê duyệt tiếp theo. Cuối cùng, thử câu hỏi tổng hợp về toàn bộ quy trình và xác minh retriever có thể lấy đủ các bước cần thiết mà không đưa quá nhiều nội dung không liên quan.

Nếu câu hỏi về hạn mức thường xuyên trả về một đoạn dài gồm nhiều quy định, hãy chia bảng thành các đơn vị nhỏ hơn nhưng giữ tiêu đề và đơn vị. Nếu câu hỏi về ngoại lệ thiếu điều kiện áp dụng, hãy mở rộng đơn vị chunk để giữ điều kiện cùng hậu quả. Nếu câu hỏi tổng hợp cần nhiều chunk, điều chỉnh chiến lược truy xuất và ngân sách context thay vì tăng kích thước tất cả chunk.

Việc chọn chunk size là một quyết định dựa trên cấu trúc nguồn và bằng chứng cần tìm. Khi ưu tiên đơn vị ngữ nghĩa, kiểm soát giới hạn token và đánh giá bằng câu hỏi thực tế, pipeline Spring AI RAG có thể tạo ra các chunk dễ truy xuất, giữ đủ ngữ cảnh và sử dụng ngân sách embedding cũng như context hiệu quả hơn.
