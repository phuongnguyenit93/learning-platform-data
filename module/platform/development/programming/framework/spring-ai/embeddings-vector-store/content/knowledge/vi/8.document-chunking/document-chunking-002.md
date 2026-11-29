# Phân biệt token, ký tự, câu và đơn vị ngữ nghĩa

Khi chia tài liệu để tạo embedding, bạn cần chọn một đơn vị đo kích thước và một ranh giới nội dung phù hợp. Token, ký tự, câu và đơn vị ngữ nghĩa giải quyết các vấn đề khác nhau. Ký tự cho biết độ dài văn bản theo một cách biểu diễn; token phản ánh cách tokenizer của model biến văn bản thành đầu vào; câu là đơn vị ngôn ngữ; còn đơn vị ngữ nghĩa là phần nội dung hoàn chỉnh về ý nghĩa như một đoạn giải thích, mục tài liệu, bảng hoặc cặp hỏi đáp.

Với module `SPRING_AI_EMBEDDINGS_VECTOR_STORE`, việc phân biệt các đơn vị này giúp bạn tạo chunk vừa nằm trong giới hạn của `EmbeddingModel`, vừa giữ đủ ngữ cảnh để vector đại diện đúng nội dung. Chia theo một số ký tự cố định có thể cắt giữa câu hoặc giữa một ý. Chia theo token giúp kiểm soát giới hạn model nhưng vẫn có thể cắt sai ngữ cảnh. Chia theo cấu trúc ngữ nghĩa giữ nội dung tự nhiên, nhưng cần kiểm tra số token để tránh chunk quá dài.

## 1. Bốn khái niệm và vai trò của chúng

| Đơn vị | Là gì? | Dùng để làm gì? | Giới hạn chính |
|---|---|---|---|
| **Ký tự (character)** | Thành phần văn bản theo một quy ước đếm: byte, đơn vị mã UTF-16, code point hoặc grapheme cluster. | Đo độ dài, kiểm tra đầu vào, chia thô khi chưa có tokenizer. | Số ký tự không dự đoán chính xác số token của một model. |
| **Token** | Đơn vị mà tokenizer cụ thể tạo ra để model xử lý; có thể là từ, phần của từ, dấu câu hoặc thành phần khác. | Kiểm soát giới hạn đầu vào, batch và chi phí theo token của model. | Phụ thuộc tokenizer và model; không có một số token chung cho mọi hệ thống. |
| **Câu (sentence)** | Đơn vị ngôn ngữ thường kết thúc bằng dấu câu hoặc ranh giới câu được bộ phân tích xác định. | Giữ một phát biểu tương đối hoàn chỉnh khi chia đoạn. | Một câu có thể quá dài hoặc phụ thuộc vào câu trước/sau để đủ nghĩa. |
| **Đơn vị ngữ nghĩa (semantic unit)** | Phần nội dung thể hiện một ý hoặc một chức năng thông tin tương đối trọn vẹn. | Giữ quan hệ giữa tiêu đề, giải thích, ví dụ, danh sách, bảng hoặc câu hỏi và câu trả lời. | Kích thước không đồng đều; cần ghép hoặc chia tiếp theo ngân sách token. |

Có thể hình dung các đơn vị này như những lớp bổ sung: ký tự và token đo kích thước theo quy ước khác nhau; câu và đơn vị ngữ nghĩa mô tả cấu trúc nội dung. Một chunk tốt thường được tạo từ một hoặc nhiều đơn vị ngữ nghĩa, sau đó được kiểm tra bằng tokenizer để bảo đảm giới hạn.

## 2. Ký tự: dễ đếm nhưng không đại diện cho chi phí model

Ký tự là đơn vị trực quan khi làm việc với văn bản. Ví dụ, một giới hạn 1.000 ký tự dễ kiểm tra và không cần biết model đang dùng tokenizer nào. Tuy nhiên, cách đếm ký tự trong phần mềm không phải lúc nào cũng giống cách con người nhìn thấy trên màn hình.

### 2.1. Byte, code point và ký tự hiển thị

Trong Unicode, cần phân biệt một số khái niệm:

- **Byte:** đơn vị lưu trữ trong UTF-8 hoặc một encoding khác. Một code point Unicode có thể cần nhiều byte.
- **UTF-16 code unit:** đơn vị mã mà Java `String` sử dụng để biểu diễn nội dung. `String.length()` trả số code unit, không phải số ký tự mà người dùng nhìn thấy.
- **Unicode code point:** một giá trị mã Unicode. Một code point có thể được biểu diễn bằng một hoặc hai code unit UTF-16.
- **Grapheme cluster:** một chuỗi code point được hiển thị như một ký tự mà người dùng cảm nhận, ví dụ chữ cái đi cùng dấu kết hợp.

Ví dụ, emoji nằm ngoài Basic Multilingual Plane thường dùng một cặp surrogate trong UTF-16. Một chữ có dấu có thể được biểu diễn bằng một code point dựng sẵn hoặc một chữ cái cộng với dấu kết hợp. Hai chuỗi nhìn giống nhau có thể có số code point hoặc số code unit khác nhau.

Trong Java:

```java
String text = "A😀e\u0301";

int utf16Units = text.length();
int codePoints = text.codePointCount(0, text.length());

System.out.println("UTF-16 code units: " + utf16Units);
System.out.println("Unicode code points: " + codePoints);
```

Ví dụ trên minh họa rằng `length()` và `codePointCount()` có thể trả số khác nhau. Nếu cần cắt chuỗi theo vị trí, hãy tránh chia tùy tiện giữa hai surrogate hoặc giữa một ký tự cơ sở và dấu kết hợp. Với nội dung tiếng Việt, việc chuẩn hóa Unicode có thể giúp các dạng biểu diễn tương đương nhất quán hơn, nhưng cần áp dụng cùng quy tắc cho lúc lập chỉ mục và lúc xử lý truy vấn.

### 2.2. Khi nào đo bằng ký tự hữu ích?

Đếm ký tự hữu ích để:

- Từ chối đầu vào quá lớn trước khi xử lý sâu.
- Ước lượng sơ bộ độ dài khi chưa tải tokenizer.
- Hiển thị thống kê nội dung hoặc giới hạn ở giao diện nhập liệu.
- Chia thô văn bản khi dữ liệu nguồn không có cấu trúc và chưa có công cụ phân tích phù hợp.

Không nên dùng giới hạn ký tự làm bảo đảm cuối cùng cho giới hạn token của `EmbeddingModel`. Hai đoạn có cùng số ký tự có thể tạo số token rất khác nhau do từ hiếm, mã nguồn, URL, số, dấu câu, ngôn ngữ và cách tokenizer hoạt động.

## 3. Token: đơn vị mà model thực sự xử lý

Tokenizer chuyển văn bản thành chuỗi token hoặc token ID theo vocabulary và thuật toán của nó. Một token không nhất thiết tương ứng với một từ hoàn chỉnh. Tùy tokenizer, một từ có thể thành một token hoặc nhiều token; dấu câu, khoảng trắng, tiền tố và phần của từ cũng có thể được mã hóa thành token riêng.

Ví dụ minh họa về cách một câu có thể được chia thành token:

```text
Văn bản:
  "VectorStore lưu các embedding trong PostgreSQL."

Tokenizer A:
  ["Vector", "Store", " lưu", " các", " embed", "ding",
   " trong", " Post", "gre", "SQL", "."]

Tokenizer B:
  ["VectorStore", " lưu", " các", " embedding", " trong",
   " PostgreSQL", "."]
```

Các token trong ví dụ chỉ để minh họa; kết quả thực tế phụ thuộc tokenizer được chọn. Vì vậy, không thể lấy một phép tách theo dấu cách rồi coi số từ là số token.

### 3.1. Token count phụ thuộc model

Một văn bản có thể tạo ra số token khác nhau khi đưa qua hai tokenizer. Do đó:

- Dùng tokenizer tương ứng với model embedding để kiểm tra giới hạn đầu vào của model đó.
- Nếu hệ thống dùng một LLM ở bước sau, kiểm tra thêm ngân sách context bằng tokenizer của LLM đó.
- Khi thay model hoặc revision tokenizer, đo lại token count và đánh giá lại cấu hình chunking.
- Không sao chép quy tắc “một token bằng bốn ký tự” như một công thức cố định. Đây chỉ có thể là ước lượng thô trong một số ngữ cảnh và ngôn ngữ.

Với tiếng Việt, khoảng trắng thường phân tách âm tiết trong cách viết, nhưng ranh giới âm tiết không luôn trùng với ranh giới từ theo nghĩa. Tokenizer có thể ghép hoặc chia các phần tiếng Việt theo vocabulary đã học. Tên riêng, thuật ngữ kỹ thuật, đường dẫn, mã định danh và đoạn mã cũng có thể làm token count tăng khác dự đoán. Vì thế, hãy đo trên dữ liệu thực tế của ứng dụng.

### 3.2. Token budget và giới hạn đầu vào

Model embedding thường có giới hạn số token cho mỗi input. Nếu chunk vượt giới hạn, provider hoặc tokenizer có thể báo lỗi, từ chối request hoặc cắt bớt phần vượt giới hạn tùy cấu hình. Truncation làm mất nội dung cuối đoạn và có thể khiến vector không còn đại diện cho phần bị bỏ đi.

Hãy đặt mục tiêu chunk nhỏ hơn giới hạn tối đa để còn khoảng dự phòng cho token đặc biệt hoặc khác biệt trong cách tokenization. Ví dụ, nếu model cho phép tối đa 512 token, ứng dụng có thể thử ngân sách chunk 350–450 token rồi đo lại trên dữ liệu thật. Đây là khoảng thử nghiệm, không phải cấu hình đúng cho mọi model.

Đừng nhầm ba giới hạn sau:

1. **Giới hạn của embedding model:** số token tối đa mà một input embedding chấp nhận.
2. **Giới hạn của vector store hoặc provider:** số input, tổng token hoặc kích thước request trong một batch.
3. **Giới hạn context của LLM:** tổng token dành cho system prompt, câu hỏi, các chunk truy xuất và phần trả lời nếu dùng RAG.

Một chunk có thể hợp lệ với embedding model nhưng quá dài khi ghép nhiều chunk vào context của LLM. Cần quản lý ngân sách riêng cho từng bước.

## 4. Câu: ranh giới ngôn ngữ hữu ích

Câu thường diễn đạt một phát biểu tương đối hoàn chỉnh. Chia văn bản theo câu giúp tránh cắt giữa một mệnh đề hoặc tách chủ ngữ khỏi vị ngữ. Với tài liệu dạng văn xuôi, câu là ranh giới tốt để chia một đoạn dài thành các phần nhỏ hơn.

Tuy nhiên, câu không phải lúc nào cũng là đơn vị đủ nghĩa. Một câu như “Điều kiện này chỉ áp dụng trong trường hợp trên.” phụ thuộc vào ngữ cảnh trước đó. Một định nghĩa có thể nằm ở câu đầu và điều kiện/ngoại lệ ở câu kế tiếp. Nếu tách riêng, cả hai chunk đều có thể mất ý.

### 4.1. Nhận diện câu không chỉ là tìm dấu chấm

Quy tắc đơn giản dựa trên dấu `.`, `?`, `!` có thể sai trong nhiều trường hợp:

- Viết tắt: `TP.HCM`, `TS.`, `v.v.`.
- Số thập phân hoặc phiên bản: `3.14`, `Spring AI 2.1.0`.
- URL, email và đường dẫn tệp có dấu chấm.
- Danh sách đánh số: `1.`, `2.`.
- Mã nguồn, biểu thức hoặc log có nhiều dấu chấm.
- Trích dẫn và dấu ngoặc đóng ở cuối câu.

Với tài liệu tiếng Việt, cần chú ý tên cơ quan, chức danh viết tắt, thuật ngữ kỹ thuật và dấu câu trong bảng. Bộ tách câu theo ngôn ngữ hoặc parser có thể cho kết quả tốt hơn regex đơn giản, nhưng vẫn cần kiểm tra mẫu dữ liệu thực tế.

### 4.2. Ghép câu để giữ ngữ cảnh

Khi một câu ngắn chỉ có nghĩa nhờ câu trước, nên giữ hai câu trong cùng chunk. Ví dụ:

```text
Đoạn nguồn:
  "Ứng dụng lưu vector bằng PGvector. Extension này bổ sung kiểu dữ liệu
   vector và các toán tử khoảng cách cho PostgreSQL."

Tách theo câu:
  Chunk 1: "Ứng dụng lưu vector bằng PGvector."
  Chunk 2: "Extension này bổ sung kiểu dữ liệu vector..."

Giữ cụm câu:
  Chunk: "Ứng dụng lưu vector bằng PGvector. Extension này bổ sung
          kiểu dữ liệu vector và các toán tử khoảng cách cho PostgreSQL."
```

Chunk cuối giữ được mối liên hệ giữa “extension này” và PGvector. Khi chia theo câu, hãy ghép các câu liền kề thuộc cùng một ý cho đến khi gần đạt token budget.

## 5. Đơn vị ngữ nghĩa: ranh giới ưu tiên của chunk

Đơn vị ngữ nghĩa là phần nội dung có thể hiểu tương đối độc lập và phục vụ một mục đích thông tin. Nó có thể gồm một câu, nhiều câu, tiêu đề với đoạn giải thích, một mục danh sách, một bảng cùng phần giới thiệu, hoặc một cặp câu hỏi và câu trả lời.

Trong tài liệu kỹ thuật, các cấu trúc sau thường là đơn vị ngữ nghĩa tốt:

| Cấu trúc nguồn | Cách giữ ngữ cảnh |
|---|---|
| Tiêu đề và đoạn mô tả | Gắn tiêu đề hoặc breadcrumb của mục vào chunk chứa phần mô tả. |
| Định nghĩa và giải thích | Giữ định nghĩa cùng câu giải thích hoặc ví dụ trực tiếp. |
| Điều kiện và hệ quả | Không tách điều kiện khỏi hành động hoặc kết quả mà nó chi phối. |
| Danh sách có câu dẫn | Giữ câu dẫn cùng các mục danh sách; nếu phải chia, lặp lại tiêu đề/câu dẫn ngắn ở chunk sau. |
| Bảng | Giữ tiêu đề bảng, header cột và các hàng liên quan; không tạo chunk chỉ gồm một hàng thiếu header. |
| Code block | Giữ code cùng phần mô tả mục đích, điều kiện và kết quả. Không cắt tùy tiện giữa cú pháp phụ thuộc nhau. |
| Câu hỏi và câu trả lời | Giữ câu hỏi cùng câu trả lời để chunk không chứa đáp án mất chủ đề. |
| Quy trình nhiều bước | Giữ tiêu đề quy trình và thứ tự bước; chia theo nhóm bước có mục tiêu rõ nếu quá dài. |

Ranh giới ngữ nghĩa không phải lúc nào cũng có sẵn trong dữ liệu. Với HTML hoặc Markdown, có thể dựa vào heading, paragraph, list, table và code fence. Với PDF hoặc văn bản trích xuất, cần khôi phục cấu trúc từ tiêu đề, số trang, khoảng trắng, kiểu chữ hoặc metadata của bộ trích xuất. Nếu dữ liệu là văn bản thuần, có thể dùng câu và đoạn văn làm tín hiệu gần đúng.

## 6. Vì sao không nên chỉ chọn một đơn vị?

Mỗi cách chia có điểm mạnh và điểm yếu:

| Chiến lược | Điểm mạnh | Rủi ro |
|---|---|---|
| Chia theo số ký tự | Đơn giản, tốc độ cao, dễ đặt giới hạn thô. | Không biết token count; có thể cắt giữa từ, câu hoặc cấu trúc. |
| Chia theo token | Kiểm soát trực tiếp giới hạn model. | Có thể cắt giữa câu, bảng, đoạn mã hoặc ý đang diễn giải. |
| Chia theo câu | Giữ phát biểu tự nhiên và dễ ghép câu. | Câu dài vượt giới hạn; câu ngắn có thể phụ thuộc ngữ cảnh. |
| Chia theo đơn vị ngữ nghĩa | Bảo toàn cấu trúc và ý nghĩa tốt hơn. | Kích thước không đồng đều; cần bước đo token và chia tiếp. |
| Kết hợp ngữ nghĩa + token | Cân bằng ngữ cảnh và giới hạn model. | Cần parser/tokenizer và quy tắc xử lý trường hợp đặc biệt. |

Với phần lớn pipeline tài liệu, nên ưu tiên cấu trúc ngữ nghĩa để tìm ranh giới, sau đó dùng tokenizer để đo và điều chỉnh kích thước. Ký tự có thể được dùng làm bộ lọc sơ bộ hoặc giới hạn bảo vệ, còn câu là ranh giới chia nhỏ khi một đơn vị ngữ nghĩa quá lớn.

## 7. Quy trình kết hợp để tạo chunk

Một quy trình có thể áp dụng cho tài liệu kỹ thuật:

1. **Giữ cấu trúc nguồn:** nhận diện tài liệu, trang, heading, đoạn văn, bảng, danh sách và code block.
2. **Tạo đơn vị ngữ nghĩa:** nhóm tiêu đề với nội dung liên quan; giữ định nghĩa, điều kiện, ví dụ và kết luận gần nhau.
3. **Đo token:** dùng tokenizer của embedding model để đếm token của từng đơn vị.
4. **Ghép đơn vị nhỏ:** ghép các đơn vị liền kề cùng chủ đề nếu tổng token vẫn nằm trong mục tiêu.
5. **Chia đơn vị lớn:** thử chia theo đoạn, câu hoặc mệnh đề; chỉ dùng ranh giới token thô khi không có ranh giới nội dung phù hợp.
6. **Thêm overlap có chọn lọc:** giữ một phần ngữ cảnh ở ranh giới khi cần, tránh lặp quá nhiều nội dung.
7. **Gắn metadata:** lưu nguồn, vị trí, heading, số thứ tự, revision và phiên bản chiến lược chunking.
8. **Kiểm tra đầu ra:** đo phân bố token, phát hiện chunk rỗng/quá ngắn/quá dài và đọc thử các chunk sát ranh giới.

```mermaid
flowchart TD
    A["Tài liệu nguồn"] --> B["Khôi phục cấu trúc"]
    B --> C["Nhóm đơn vị ngữ nghĩa"]
    C --> D["Đếm token bằng tokenizer model"]
    D --> E{"Trong ngân sách?"}
    E -->|"Quá ngắn"| F["Ghép đơn vị cùng chủ đề"]
    E -->|"Vừa đủ"| G["Tạo chunk"]
    E -->|"Quá dài"| H["Chia theo đoạn/câu/mệnh đề"]
    F --> D
    H --> D
    G --> I["Overlap có chọn lọc"]
    I --> J["Gắn metadata và kiểm tra"]
    J --> K["EmbeddingModel / VectorStore"]
```

### 7.1. Ví dụ một tài liệu kỹ thuật

Giả sử tài liệu có cấu trúc:

````markdown
## Cấu hình PGvector

PGvector là extension cho PostgreSQL để lưu và tìm kiếm vector.

### Tạo extension

Chạy câu lệnh sau trong database:

```sql
CREATE EXTENSION IF NOT EXISTS vector;
```

### Tạo cột embedding

Khai báo cột vector có số chiều phù hợp với embedding model.
````

Một cách chia theo ngữ nghĩa có thể tạo:

- Chunk 1: tiêu đề `Cấu hình PGvector` cùng đoạn giới thiệu.
- Chunk 2: tiêu đề `Tạo extension`, câu dẫn và câu lệnh SQL.
- Chunk 3: tiêu đề `Tạo cột embedding` cùng giải thích về dimension.

Nếu chunk 2 quá dài vì có thêm giải thích và nhiều lệnh SQL, chia thành các nhóm lệnh hoàn chỉnh. Giữ câu dẫn hoặc heading trong mỗi chunk để người đọc và model biết đoạn mã đang thực hiện mục đích gì.

### 7.2. Ví dụ đơn vị quá lớn

Một mục “Cơ chế xác thực” có thể dài 2.000 token và gồm định nghĩa, luồng xử lý, cấu hình, ví dụ code và lỗi thường gặp. Nếu embedding model chỉ nhận tối đa 512 token, không thể gửi nguyên mục đó. Hãy chia theo các tiểu mục hoặc nhóm ý:

- Khái niệm và mục tiêu.
- Luồng xác thực.
- Cấu hình và ví dụ.
- Xử lý lỗi.

Mỗi chunk vẫn giữ heading cha hoặc breadcrumb như `Bảo mật > Cơ chế xác thực` trong metadata hoặc phần ngữ cảnh văn bản phù hợp. Không cần lặp toàn bộ mục dài trong mọi chunk.

## 8. Overlap và ranh giới chunk

Overlap là phần nội dung được lặp lại giữa hai chunk liền kề. Nó có thể giữ ngữ cảnh khi một ý kéo dài qua ranh giới chia. Ví dụ, chunk sau lặp lại một câu dẫn ngắn hoặc một vài câu cuối của chunk trước.

```text
Chunk 1: [A] [B] [C] [D]
Chunk 2:             [C] [D] [E] [F]
Chunk 3:                         [E] [F] [G] [H]
```

Overlap có lợi khi:

- Định nghĩa và điều kiện giải thích nằm sát ranh giới.
- Một quy trình có bước phụ thuộc trực tiếp vào bước ngay trước.
- Câu tham chiếu như “điều kiện này” cần phần trước để xác định đối tượng.

Overlap quá lớn làm tăng số chunk, số embedding, dung lượng index và khả năng kết quả tìm kiếm trả về nhiều đoạn trùng lặp. Không cần áp dụng một tỷ lệ overlap cố định cho mọi loại tài liệu. Với cấu trúc heading rõ ràng, có thể lặp heading/breadcrumb thay vì lặp nhiều token nội dung. Với văn bản liên tục, có thể thử overlap nhỏ theo token rồi đo recall và mức trùng lặp.

## 9. Gắn metadata để bảo toàn nguồn và cấu trúc

Sau khi chia chunk, metadata giúp xác định chunk đến từ đâu và thuộc phần nào của tài liệu. Một bộ metadata hữu ích có thể gồm:

| Field | Mục đích |
|---|---|
| `sourceId` | Định danh tài liệu nguồn. |
| `sourceRevision` | Phiên bản nội dung nguồn tại thời điểm lập chỉ mục. |
| `page` hoặc `pageStart` / `pageEnd` | Vị trí trang nếu nguồn có phân trang. |
| `headingPath` | Đường dẫn heading, ví dụ `Bảo mật > Xác thực > Token`. |
| `chunkIndex` | Thứ tự chunk trong tài liệu hoặc revision. |
| `tokenCount` | Số token theo tokenizer đã dùng để tạo chunk. |
| `tokenizerId` | Tên model/tokenizer và revision dùng để đo. |
| `chunkerVersion` | Phiên bản quy tắc chia đoạn. |
| `contentHash` | Phát hiện nội dung không đổi và hỗ trợ indexing idempotent. |

Ví dụ tạo `Document`:

```java
import java.util.Map;

import org.springframework.ai.document.Document;

Document chunk = new Document(
    "PGvector là extension cho PostgreSQL để lưu và tìm kiếm vector.",
    Map.of(
        "sourceId", "database-guide",
        "sourceRevision", 4,
        "headingPath", "Database > PGvector > Overview",
        "chunkIndex", 2,
        "tokenCount", 38,
        "chunkerVersion", "semantic-token-v2"
    )
);
```

`tokenCount` và `tokenizerId` chỉ có ý nghĩa khi biết chúng được đo bằng tokenizer nào. Nếu đổi model hoặc tokenizer, cần đo lại và không so sánh trực tiếp số token của hai tokenizer như thể cùng thang đo.

## 10. Áp dụng với Spring AI và EmbeddingModel

Spring AI cung cấp `Document` để biểu diễn nội dung và metadata, `EmbeddingModel` để tạo vector và `VectorStore` để lưu/truy xuất. Việc chia tài liệu thành chunk thường được thực hiện ở bước tiền xử lý trước khi gọi model hoặc nạp tài liệu vào vector store.

Luồng khái quát:

```java
List<Document> chunks = documentChunker.split(sourceDocument);

// Khi tự tạo embedding để kiểm tra hoặc quản lý riêng:
List<String> texts = chunks.stream()
    .map(Document::getText)
    .toList();

List<float[]> vectors = embeddingModel.embed(texts);

// Hoặc giao việc tạo embedding và lưu trữ cho VectorStore:
vectorStore.add(chunks);
```

`documentChunker` trong ví dụ là thành phần ứng dụng tự xây dựng hoặc cấu hình bằng splitter phù hợp. Khi dùng `VectorStore.add(chunks)`, vector store thường gọi embedding model đã cấu hình để tạo vector và lưu document. Không cần tạo embedding thủ công trước nếu ứng dụng không sử dụng danh sách vector riêng; làm cả hai bước có thể gây gọi model hai lần.

Spring AI có các splitter như `TokenTextSplitter` để hỗ trợ chia văn bản theo token. Hãy kiểm tra API và tham số của phiên bản Spring AI mà dự án đang dùng. Dù dùng splitter có sẵn, vẫn cần đánh giá kết quả trên tài liệu thật: cách chia theo token không tự hiểu cấu trúc nghiệp vụ hoặc ý nghĩa của heading, bảng và code block.

## 11. Chọn chiến lược theo loại dữ liệu

| Loại dữ liệu | Ranh giới nên ưu tiên | Bước kiểm tra bổ sung |
|---|---|---|
| Tài liệu hướng dẫn, bài viết | Heading, đoạn văn và nhóm câu. | Giữ heading với phần giải thích và ví dụ. |
| PDF có trang và tiêu đề | Tiêu đề, đoạn, trang và mục. | Kiểm tra lỗi xuống dòng, header/footer lặp và thứ tự cột. |
| Bảng dữ liệu | Bảng hoặc nhóm hàng có header. | Lặp header khi chia bảng thành nhiều chunk. |
| Code và tài liệu API | Class, method, block code, endpoint và phần mô tả. | Giữ chữ ký, tham số, ví dụ và điều kiện liên quan. |
| FAQ | Một câu hỏi cùng câu trả lời. | Không tách câu hỏi khỏi đáp án. |
| Email hoặc hội thoại | Một lượt trao đổi hoặc nhóm lượt cùng chủ đề. | Giữ vai trò người nói và mốc thời gian cần thiết. |
| Log hoặc sự kiện | Nhóm theo request, trace, thời gian hoặc correlation ID. | Không gộp các tenant/request không liên quan. |
| Văn bản thuần ít cấu trúc | Đoạn và câu, sau đó kiểm tra token. | Dùng overlap có chọn lọc khi ranh giới khó xác định. |

## 12. Đánh giá chất lượng chunking

Đừng đánh giá chiến lược chỉ bằng việc mọi chunk đều dưới giới hạn token. Chunk có thể đúng kích thước nhưng mất ý, lặp quá nhiều hoặc không thể truy ngược nguồn.

Các chỉ số và kiểm tra nên có:

| Chỉ số/kiểm tra | Điều cần quan sát |
|---|---|
| Token count p50/p95/max | Phân bố kích thước chunk theo tokenizer của model. |
| Chunk quá ngắn | Có quá nhiều đoạn chỉ chứa heading, một cụm từ hoặc câu phụ thuộc ngữ cảnh không? |
| Chunk vượt giới hạn | Có đoạn nào bị truncate hoặc bị provider từ chối không? |
| Boundary integrity | Định nghĩa, điều kiện, ví dụ, header bảng và code block có bị tách sai không? |
| Overlap duplication | Có quá nhiều nội dung lặp giữa các chunk liên tiếp không? |
| Source traceability | Có truy ngược được chunk về tài liệu, revision, trang và heading không? |
| Retrieval quality | Recall@K, Precision@K hoặc nDCG có cải thiện trên bộ truy vấn có nhãn không? |
| Cost and latency | Số chunk, số token embedding, thời gian indexing và truy vấn thay đổi ra sao? |

Nên tạo một bộ tài liệu đại diện gồm văn xuôi, bảng, danh sách, code, tiếng Việt, thuật ngữ chuyên ngành và nội dung dài. Đọc thủ công các chunk ở đầu, giữa, cuối và quanh các ranh giới. Sau đó chạy bộ truy vấn đánh giá để so sánh các cấu hình chunk size, overlap và cách phân đoạn.

## 13. Những lỗi thường gặp

- **Đồng nhất ký tự với token:** hai đoạn cùng số ký tự có thể có token count khác nhau. Đo bằng tokenizer của model đích.
- **Dùng số từ theo khoảng trắng làm token count:** tokenizer có thể chia từ thành nhiều token hoặc ghép các phần. Không dùng word count thay thế token count.
- **Cắt theo ký tự cố định:** ranh giới có thể rơi giữa từ, câu, code hoặc bảng. Ưu tiên cấu trúc và dùng token budget để kiểm tra.
- **Tách mọi câu độc lập:** câu tham chiếu hoặc điều kiện có thể mất ngữ cảnh. Ghép các câu cùng ý hoặc giữ heading/breadcrumb.
- **Chỉ chia theo token:** chunk nằm trong giới hạn nhưng có thể bắt đầu giữa một ví dụ hoặc kết thúc trước phần điều kiện. Dùng semantic boundary trước khi áp token budget.
- **Tin regex dấu chấm:** viết tắt, số thập phân, URL và phiên bản có thể tạo ranh giới câu giả. Dùng parser phù hợp và kiểm tra mẫu.
- **Truncation mà không quan sát:** phần cuối tài liệu bị cắt nhưng pipeline vẫn lưu vector. Chunk trước để giữ nội dung, rồi kiểm tra token count.
- **Overlap quá lớn:** tăng chi phí và tạo kết quả trùng lặp. Chỉ lặp phần ngữ cảnh cần thiết và đo lại retrieval.
- **Mất metadata cấu trúc:** chunk không có source, page hoặc heading. Lưu metadata ngay khi phân đoạn để có thể truy vết.
- **Dùng một tokenizer cho mọi model:** token count không tương đương giữa tokenizer. Đo lại khi đổi embedding model hoặc LLM.

## 14. Checklist thiết kế chunk

- [ ] Phân biệt được byte, UTF-16 code unit, Unicode code point và grapheme cluster.
- [ ] Hiểu token là đơn vị phụ thuộc tokenizer của model.
- [ ] Không dùng ký tự hoặc số từ để thay thế giới hạn token chính thức.
- [ ] Phân biệt giới hạn input embedding, giới hạn batch provider và context window của LLM.
- [ ] Nhận diện được heading, đoạn, câu, bảng, danh sách và code block trong tài liệu.
- [ ] Giữ định nghĩa, điều kiện, ví dụ và câu tham chiếu trong cùng đơn vị ngữ nghĩa khi cần.
- [ ] Dùng tokenizer của embedding model để đo token count cho mỗi chunk.
- [ ] Ghép đơn vị nhỏ và chia đơn vị lớn theo ranh giới nội dung trước khi dùng ranh giới token thô.
- [ ] Chọn overlap theo dữ liệu và đo mức lặp, chi phí cùng retrieval quality.
- [ ] Gắn source ID, revision, heading/page, chunk index và phiên bản chunker.
- [ ] Kiểm tra chunk quá ngắn, quá dài và các ranh giới dễ làm mất ngữ cảnh.
- [ ] Đánh giá Recall@K/Precision@K và chi phí trên tập truy vấn đại diện.

Một chiến lược chunking hiệu quả cần đồng thời giữ được ý nghĩa của tài liệu, tuân thủ giới hạn tokenizer và hỗ trợ truy ngược nguồn. Hãy bắt đầu từ cấu trúc nội dung, đo token bằng đúng model sẽ sử dụng, rồi điều chỉnh bằng kết quả retrieval thay vì chỉ dựa vào độ dài ký tự.
