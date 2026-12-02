# Giữ ranh giới câu, đoạn, tiêu đề, bảng và khối mã

Trong hệ thống RAG, tài liệu thường được chia thành các đoạn nhỏ (chunk) trước khi tạo embedding và lưu vào vector store. Cách chia ảnh hưởng trực tiếp đến việc hệ thống có tìm được đúng bằng chứng hay không. Nếu một câu bị cắt giữa chừng, tiêu đề bị tách khỏi phần nội dung, hàng trong bảng mất tên cột hoặc khối mã bị chia giữa một biểu thức, đoạn được truy xuất có thể mất ý nghĩa dù vector search hoạt động bình thường.

Một chiến lược chunking tốt cần nhận biết cấu trúc của loại tài liệu đang xử lý. Với văn bản thông thường, ranh giới câu và đoạn thường là điểm chia phù hợp. Với tài liệu có tiêu đề, cần giữ quan hệ giữa tiêu đề và các mục con. Với bảng, cần giữ tiêu đề cột và đơn vị đo cùng dữ liệu hàng. Với mã nguồn, cần tôn trọng cấu trúc cú pháp như lớp, phương thức và khối lệnh.

Trong ứng dụng Spring AI RAG, các Document được tạo từ bước đọc và chuẩn hóa tài liệu có thể được chia thành những Document nhỏ hơn trước khi đưa vào VectorStore. Bộ chia theo token giúp kiểm soát kích thước, nhưng để bảo toàn ngữ nghĩa cần có bước nhận diện cấu trúc trước khi áp dụng giới hạn token.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích vì sao ranh giới cấu trúc ảnh hưởng đến chất lượng truy xuất.
- Chia văn bản theo câu và đoạn mà không làm mất ý nghĩa.
- Giữ tiêu đề và đường dẫn phân cấp trong các chunk được tạo.
- Chia bảng nhưng vẫn bảo toàn tiêu đề cột, hàng và đơn vị đo.
- Chia khối mã theo cấu trúc cú pháp thay vì cắt tùy tiện theo số ký tự.
- Kết hợp chiến lược nhận biết cấu trúc với giới hạn token trong pipeline Spring AI.
- Kiểm tra chất lượng chunk trước khi tạo embedding và lập chỉ mục.

## Vì sao phải giữ ranh giới cấu trúc?

Embedding biểu diễn nội dung của một đoạn thành vector. Nếu đoạn đầu vào bị mất ngữ cảnh, vector được tạo ra cũng phản ánh một phần nội dung thiếu ngữ nghĩa. Khi người dùng hỏi, hệ thống có thể tìm được một đoạn có từ ngữ gần với câu hỏi nhưng đoạn đó không còn đủ điều kiện để trả lời.

Ví dụ, tài liệu có câu:

> Yêu cầu hoàn tiền trên 5.000.000 đồng cần trưởng bộ phận phê duyệt trước khi chuyển đến bộ phận tài chính.

Nếu chunker cắt thành hai phần:

- “Yêu cầu hoàn tiền trên 5.000.000 đồng cần trưởng bộ phận”
- “phê duyệt trước khi chuyển đến bộ phận tài chính.”

Đoạn thứ hai không còn chủ thể và điều kiện giá trị. Đoạn thứ nhất cũng chưa nói rõ hành động cần thực hiện. Một truy vấn về người phê duyệt có thể tìm thấy một trong hai đoạn nhưng không cung cấp đủ bằng chứng.

Các cấu trúc khác cũng có vấn đề tương tự:

- Một tiêu đề như “Ngoại lệ” bị tách khỏi đoạn mô tả các trường hợp ngoại lệ.
- Một hàng bảng chứa giá trị “30” nhưng mất cột “Số ngày xử lý” và đơn vị “ngày”.
- Một dòng mã gọi phương thức validate bị tách khỏi khai báo phương thức hoặc điều kiện phía trên.
- Một mục danh sách bắt đầu bằng “Trừ trường hợp sau” bị tách khỏi câu dẫn giải thích quy tắc chung.

Ranh giới cấu trúc giúp mỗi chunk mang đủ thông tin để có thể được tìm kiếm và hiểu tương đối độc lập. Mục tiêu không phải giữ nguyên toàn bộ tài liệu trong từng chunk, mà là bảo toàn những quan hệ cần thiết để diễn giải chính xác.

## Quy trình chunking nhận biết cấu trúc

Thay vì cắt ngay văn bản thành các đoạn có độ dài cố định, hãy tách quá trình thành các bước:

1. **Đọc và nhận diện cấu trúc:** xác định tiêu đề, đoạn văn, câu, danh sách, bảng, khối mã, chú thích và vị trí trong tài liệu.
2. **Tạo đơn vị nội dung:** gom các phần có quan hệ chặt chẽ thành một đơn vị có ý nghĩa, chẳng hạn câu trong cùng đoạn, tiêu đề với phần mở đầu, hoặc hàng dữ liệu cùng tiêu đề bảng.
3. **Bổ sung ngữ cảnh:** gắn đường dẫn tiêu đề, chú thích bảng, tên tệp hoặc thông tin cần thiết để đơn vị có thể hiểu độc lập.
4. **Đóng gói thành chunk:** ghép các đơn vị liền kề cùng chủ đề cho đến khi đạt kích thước mục tiêu.
5. **Xử lý đơn vị quá lớn:** nếu một đơn vị vượt giới hạn token, chia tiếp theo quy tắc riêng của loại nội dung đó.
6. **Gắn metadata và kiểm tra:** lưu nguồn, vị trí, loại cấu trúc và quan hệ với tài liệu gốc; xác minh không có phần nội dung quan trọng bị mất.

~~~mermaid
flowchart TD
    A["Tài liệu nguồn"] --> B["Đọc và phân tích cấu trúc"]
    B --> C["Nhận diện câu, đoạn, tiêu đề, bảng, mã"]
    C --> D["Tạo đơn vị nội dung có nghĩa"]
    D --> E["Bổ sung ngữ cảnh và metadata"]
    E --> F{"Đạt giới hạn token?"}
    F -->|Có| G["Đóng gói thành Document chunk"]
    F -->|Không| H["Chia tiếp theo quy tắc của loại nội dung"]
    H --> E
    G --> I["Kiểm tra ranh giới và nội dung"]
    I --> J["Embedding và VectorStore"]
~~~

Đây là cách tổ chức tổng quát. Một số tài liệu có thể dùng parser chuyên biệt để trích xuất cấu trúc; tài liệu đơn giản có thể dùng bộ tách câu và đoạn. Dù dùng công cụ nào, cần giữ được mối liên hệ giữa chunk và vị trí gốc để phục vụ dẫn nguồn, cập nhật và xóa dữ liệu.

## Giữ ranh giới câu và đoạn

### Ưu tiên kết thúc câu

Với văn xuôi, ranh giới câu thường là điểm chia nhỏ hợp lý. Không nên cắt ngay giữa một câu chỉ vì đã chạm số ký tự mục tiêu. Nếu nhiều câu cùng giải thích một ý, có thể giữ chúng trong một chunk để bảo toàn quan hệ nguyên nhân, điều kiện và kết quả.

Ví dụ nguồn:

~~~text
Khách hàng có thể yêu cầu hoàn tiền trong vòng 30 ngày kể từ ngày giao dịch.
Yêu cầu phải kèm mã đơn hàng và lý do hoàn tiền.
Nếu giá trị yêu cầu vượt ngưỡng quy định, trưởng bộ phận phải phê duyệt.
~~~

Ba câu trên mô tả cùng một quy trình. Có thể giữ chúng trong một chunk nếu kích thước phù hợp. Nếu phải chia, nên chia ở ranh giới câu và lặp lại một phần ngữ cảnh cần thiết, chẳng hạn tên quy trình hoặc tiêu đề mục.

### Nhận diện dấu kết thúc câu đúng

Không phải dấu chấm nào cũng kết thúc câu. Dấu chấm có thể xuất hiện trong:

- Từ viết tắt như “TP.HCM”, “TS.” hoặc “v.v.”.
- Số thập phân như “3.5” hoặc định dạng phiên bản “1.2.0”.
- Địa chỉ web, tên miền, đường dẫn tệp hoặc mã định danh.
- Mã nguồn, chuỗi ký tự và biểu thức.

Vì vậy, bộ tách câu nên phù hợp với ngôn ngữ và loại tài liệu. Với tiếng Việt, cần kiểm tra các từ viết tắt, cách viết ngày tháng, số tiền và thuật ngữ chuyên ngành. Có thể dùng sentence tokenizer theo ngôn ngữ hoặc thư viện NLP đã được kiểm thử trên dữ liệu thực tế. Regex đơn giản chỉ nên dùng khi định dạng đầu vào rất ổn định.

### Giữ các câu có quan hệ chặt chẽ

Một câu có thể phụ thuộc vào câu trước để hiểu chủ thể hoặc điều kiện. Các từ như “tuy nhiên”, “ngoại trừ”, “trong trường hợp này”, “điều đó” và “bước tiếp theo” thường báo hiệu quan hệ giữa các câu.

Khi chia, hãy xem xét:

- Giữ câu điều kiện cùng câu nêu kết quả nếu chúng tạo thành một quy tắc.
- Giữ câu phủ định và ngoại lệ cùng quy định mà chúng điều chỉnh.
- Giữ câu giải thích thuật ngữ gần câu đầu tiên sử dụng thuật ngữ đó.
- Giữ câu dẫn trước danh sách cùng các mục trong danh sách nếu thiếu câu dẫn sẽ làm thay đổi ý nghĩa.
- Không gộp các đoạn chỉ vì chúng nằm cạnh nhau nếu chúng chuyển sang chủ đề khác.

### Đoạn văn là đơn vị ngữ nghĩa hữu ích

Đoạn văn thường gom các câu cùng phát triển một ý. Nếu một đoạn vừa với giới hạn token, giữ nguyên đoạn thường tốt hơn việc chia từng câu riêng lẻ. Nếu đoạn quá dài, có thể chia theo nhóm câu hoặc tiểu chủ đề, nhưng cần kiểm tra các từ tham chiếu và quan hệ giữa các câu.

Ví dụ, một đoạn mô tả điều kiện, sau đó là ngoại lệ và hệ quả. Nếu chia ngoại lệ ra khỏi điều kiện, kết quả truy xuất có thể khiến người đọc hiểu nhầm quy tắc áp dụng cho mọi trường hợp. Khi buộc phải chia, có thể thêm tiêu đề hoặc câu ngữ cảnh ngắn vào mỗi chunk để làm rõ phạm vi.

### Danh sách và bước quy trình

Danh sách thường có câu dẫn và các mục con. Câu dẫn có thể xác định đối tượng hoặc phạm vi áp dụng cho tất cả các mục. Không nên lưu từng gạch đầu dòng như một chunk độc lập nếu mục đó chỉ có nghĩa khi đi cùng câu dẫn.

Với danh sách đánh số mô tả quy trình, có thể giữ một nhóm bước liên tiếp trong cùng chunk. Nếu quy trình dài, chia theo nhóm bước nhưng giữ tên quy trình, điều kiện đầu vào và mối liên hệ giữa bước trước, bước sau. Với danh sách nhiều cấp, cần giữ cấp cha để mục con không bị hiểu sai phạm vi.

## Giữ tiêu đề và cấu trúc phân cấp

Tiêu đề cho biết chủ đề và phạm vi của nội dung phía dưới. Trong tài liệu dài, một đoạn thường chỉ có ý nghĩa khi đặt trong chuỗi tiêu đề từ chương đến mục con.

Ví dụ:

~~~text
3. Quy trình hoàn tiền
  3.1 Điều kiện áp dụng
    3.1.1 Giao dịch hợp lệ
    3.1.2 Trường hợp ngoại lệ
  3.2 Luồng phê duyệt
~~~

Chunk chứa câu “Không áp dụng cho giao dịch đã được hoàn tiền trước đó” cần biết nó thuộc mục “Trường hợp ngoại lệ” của “Điều kiện áp dụng”. Nếu chỉ lưu câu đó, vector có thể thiếu ngữ cảnh và người đọc khó biết ngoại lệ đang điều chỉnh quy tắc nào.

### Gắn đường dẫn tiêu đề vào từng chunk

Một cách phổ biến là duy trì đường dẫn tiêu đề hiện hành khi duyệt tài liệu. Khi tạo chunk, thêm đường dẫn này vào phần đầu nội dung embedding:

~~~text
Tài liệu: Quy trình hoàn tiền
Đường dẫn: 3. Quy trình hoàn tiền > 3.1 Điều kiện áp dụng > 3.1.2 Trường hợp ngoại lệ

Không áp dụng cho giao dịch đã được hoàn tiền trước đó.
~~~

Đường dẫn giúp đoạn có ngữ cảnh khi được tìm thấy độc lập. Có thể lưu cùng thông tin trong metadata để tạo dẫn nguồn hoặc hiển thị breadcrumb cho người dùng.

### Không tạo chunk chỉ chứa tiêu đề

Tiêu đề đơn lẻ như “3.2 Luồng phê duyệt” thường không đủ thông tin để embedding và truy xuất. Hãy ghép tiêu đề với phần nội dung đầu tiên hoặc dùng nó làm ngữ cảnh cho các chunk con. Nếu một mục quá dài, lặp đường dẫn tiêu đề trong từng chunk thay vì tách tiêu đề thành một bản ghi độc lập.

### Giữ phạm vi của tiêu đề cha

Nếu tiêu đề cấp 2 đặt ra phạm vi chung cho nhiều tiêu đề cấp 3, mỗi chunk con nên mang theo đường dẫn đầy đủ hoặc một phần đủ để hiểu phạm vi. Tuy nhiên, không nên lặp toàn bộ nội dung của tiêu đề cha quá dài vào mọi chunk. Chỉ thêm nhãn ngắn, có ý nghĩa tìm kiếm.

Metadata gợi ý cho nội dung có cấu trúc:

| Trường | Ý nghĩa |
| --- | --- |
| source | Tệp hoặc URI nguồn |
| page | Trang hoặc vị trí trong nguồn |
| sectionPath | Đường dẫn tiêu đề phân cấp |
| blockType | Loại nội dung: paragraph, list, table hoặc code |
| chunkIndex | Thứ tự chunk trong tài liệu |
| parentId | Định danh mục hoặc đơn vị nội dung cha |
| documentVersion | Phiên bản tài liệu |

Metadata giúp lọc, định vị và tái dựng quan hệ giữa các chunk. Nếu sectionPath cần góp phần vào tìm kiếm ngữ nghĩa, hãy chủ động đưa đường dẫn đó vào văn bản embedding; không mặc định rằng metadata tự động được vector hóa.

## Giữ cấu trúc bảng

Bảng biểu diễn quan hệ giữa tiêu đề cột và giá trị trong từng hàng. Khi chuyển bảng thành văn bản phẳng hoặc chia theo số ký tự, một chunk có thể chỉ còn các giá trị mà không còn biết chúng thuộc cột nào.

Ví dụ bảng nguồn:

| Mức yêu cầu | Thời gian xử lý | Người phê duyệt |
| --- | --- | --- |
| Dưới 1.000.000 đồng | 2 ngày làm việc | Trưởng nhóm |
| Từ 1.000.000 đến 5.000.000 đồng | 3 ngày làm việc | Trưởng bộ phận |
| Trên 5.000.000 đồng | 5 ngày làm việc | Giám đốc đơn vị |

Nếu chỉ trích xuất các ô thành một chuỗi như “Trên 5.000.000 đồng, 5 ngày làm việc, Giám đốc đơn vị”, hệ thống có thể không biết giá trị nào là thời gian và giá trị nào là người phê duyệt.

### Giữ tiêu đề cột trong mỗi chunk bảng

Khi bảng dài phải chia thành nhiều chunk, mỗi chunk nên lặp lại tiêu đề cột và chú thích cần thiết. Ví dụ:

~~~text
Bảng: Thời gian xử lý yêu cầu hoàn tiền
Cột: Mức yêu cầu | Thời gian xử lý | Người phê duyệt
Đơn vị thời gian: ngày làm việc

Trên 5.000.000 đồng | 5 ngày làm việc | Giám đốc đơn vị
~~~

Nhờ vậy, mỗi chunk vẫn giữ được ý nghĩa của hàng. Có thể lưu tableId, rowStart, rowEnd, page và sectionPath trong metadata.

### Không chia đôi một hàng

Một hàng có thể chứa nhiều ô phụ thuộc nhau. Nếu hàng quá dài, trước tiên hãy thử biểu diễn hàng thành các cặp tên trường và giá trị. Với bảng có ô gộp, nhiều cấp tiêu đề hoặc chú thích, cần chuyển đổi cấu trúc sao cho phạm vi của từng giá trị vẫn rõ.

Nếu một hàng vẫn vượt giới hạn token:

- Chia theo nhóm trường nhưng lặp lại khóa định danh của hàng và tiêu đề bảng.
- Giữ quan hệ giữa các trường bằng nhãn rõ ràng.
- Lưu chỉ mục hàng và vị trí gốc để có thể kiểm tra lại.
- Không bỏ các chú thích, điều kiện hoặc đơn vị áp dụng cho hàng.

### Bảng rộng và bảng nhiều cấp

Với bảng có nhiều cột, không nên cắt cột tùy tiện. Có thể tạo các bản ghi theo từng hàng dưới dạng key-value, hoặc chia theo nhóm cột nhưng phải giữ khóa định danh hàng và tiêu đề nhóm. Với bảng có tiêu đề nhiều cấp, mỗi chunk cần giữ toàn bộ đường dẫn tiêu đề cột có liên quan.

Ví dụ:

~~~text
Bảng: Ma trận quyền truy cập
Hàng: Vai trò = Reviewer
Nhóm cột: Tài liệu
Đọc = Có
Sửa = Không
Phê duyệt = Có điều kiện
Điều kiện: Chỉ áp dụng với hồ sơ thuộc nhóm được phân công.
~~~

### Giữ chú thích và đơn vị

Đơn vị như đồng, phần trăm, ngày làm việc, GB hoặc số lượng có thể quyết định cách diễn giải giá trị. Chú thích “áp dụng từ ngày 01/01” hoặc “không bao gồm ngày nghỉ” cũng có thể thay đổi ý nghĩa của cả bảng. Cần gắn chú thích với chunk chứa dữ liệu mà nó điều chỉnh.

## Giữ cấu trúc khối mã

Mã nguồn có cấu trúc cú pháp rõ ràng. Chia mã theo số ký tự có thể tách khai báo khỏi thân phương thức, cắt giữa biểu thức, bỏ import hoặc tách chú thích khỏi đoạn mã được giải thích.

Ví dụ:

~~~java
public boolean canRefund(Order order) {
    if (order == null || order.isAlreadyRefunded()) {
        return false;
    }

    return order.getTotal().compareTo(refundLimit) <= 0;
}
~~~

Một chunk chỉ chứa câu lệnh return cuối sẽ thiếu điều kiện kiểm tra phía trên và tên phương thức. Khi người dùng hỏi “Khi nào canRefund trả về false?”, đoạn mã đầy đủ hoặc phần thân phương thức cùng chữ ký sẽ là bằng chứng hữu ích hơn.

### Ưu tiên ranh giới cú pháp

Với mã nguồn, thứ tự ưu tiên chia thường là:

1. Tệp hoặc đơn vị mã lớn như class/module.
2. Class, interface, enum hoặc component.
3. Phương thức, hàm hoặc nhóm khai báo liên quan.
4. Khối logic bên trong phương thức nếu phương thức quá dài.
5. Dòng lệnh chỉ khi không còn cách chia cấu trúc phù hợp.

Không phải lúc nào cũng cần giữ nguyên toàn bộ tệp. Mục tiêu là tạo chunk đủ nhỏ để truy xuất nhưng vẫn giữ ngữ cảnh cần để hiểu biểu thức.

### Giữ chữ ký và ngữ cảnh cần thiết

Khi một phương thức được chia thành nhiều chunk, mỗi chunk con có thể cần lặp lại:

- Tên tệp, đường dẫn package hoặc module.
- Tên class và phương thức.
- Chữ ký hàm, kiểu trả về và tham số.
- Các hằng số hoặc biến cấu hình được dùng trong phần mã.
- Chú thích giải thích điều kiện hoặc hành vi.

Không nên lặp toàn bộ import và class vào mọi chunk nếu chúng quá dài. Chọn ngữ cảnh ngắn đủ để nhận diện vị trí và ý nghĩa của mã.

### Không cắt bên trong cấu trúc nhạy cảm

Tránh cắt giữa:

- Chuỗi ký tự, biểu thức nhiều dòng hoặc chú thích.
- Điều kiện if, else, switch và khối lệnh tương ứng.
- Vòng lặp cùng phần thân khi quan hệ giữa chúng cần thiết để hiểu hành vi.
- Khai báo annotation và phần tử được annotation áp dụng.
- Câu lệnh SQL, JSON, YAML hoặc cấu hình lồng nhau.

Với tệp quá lớn, parser theo ngôn ngữ hoặc AST (Abstract Syntax Tree) có thể giúp nhận diện class, method và block. Nếu không có parser, có thể dùng ranh giới dòng và dấu ngoặc như phương án dự phòng, nhưng cần kiểm tra vì cú pháp khác nhau giữa các ngôn ngữ.

### Gắn nhãn ngôn ngữ và vị trí mã

Ví dụ metadata:

~~~text
source       = "src/main/java/com/example/RefundService.java"
language     = "java"
symbol       = "RefundService#canRefund"
blockType    = "code"
lineStart    = 42
lineEnd      = 55
sectionPath  = "RefundService > canRefund"
~~~

Khi embedding, có thể thêm phần mô tả ngắn để làm rõ vai trò:

~~~text
Tệp Java: RefundService.java
Class: RefundService
Phương thức: canRefund(Order order)

public boolean canRefund(Order order) {
    ...
}
~~~

Phần mô tả giúp truy vấn bằng ngôn ngữ tự nhiên tìm được mã liên quan. Metadata dòng và symbol giúp hiển thị nguồn hoặc mở đúng vị trí trong repository.

## Kết hợp ranh giới cấu trúc với giới hạn token

Ranh giới cấu trúc giữ ngữ nghĩa; giới hạn token giữ cho chunk phù hợp với embedding model và ngân sách hệ thống. Hai yêu cầu cần phối hợp.

Một chiến lược thực tế là **structure-first, token-bounded**:

- Nhận diện cấu trúc trước khi chia.
- Tạo các đơn vị nhỏ nhất có ý nghĩa như đoạn văn, nhóm câu, hàng bảng hoặc phương thức.
- Ghép các đơn vị liền kề cùng chủ đề cho đến khi gần kích thước mục tiêu.
- Khi một đơn vị vượt giới hạn, dùng quy tắc chia riêng cho loại nội dung đó.
- Đo token thực tế bằng tokenizer tương ứng với embedding model.
- Giữ một ngưỡng an toàn thay vì tạo chunk sát giới hạn tối đa.

Không nên dùng một kích thước cố định cho tất cả loại nội dung. Văn xuôi có thể đóng gói theo nhóm đoạn; bảng cần giữ header và hàng; mã nguồn cần giữ chữ ký và block. Kích thước mục tiêu phải được đánh giá trên tập truy vấn thực tế.

### Overlap nên áp dụng có chọn lọc

Overlap là phần nội dung được lặp giữa hai chunk liền kề. Với văn xuôi, overlap một câu hoặc một phần đoạn có thể giữ liên kết ở ranh giới. Tuy nhiên, overlap quá lớn tạo nhiều bản ghi gần trùng nhau, tăng chi phí embedding và có thể khiến kết quả truy xuất lặp bằng chứng.

Với từng loại cấu trúc:

- **Văn xuôi:** có thể lặp một câu hoặc đoạn ngắn nếu câu sau phụ thuộc câu trước.
- **Tiêu đề:** lặp đường dẫn tiêu đề trong mỗi chunk; thường hữu ích hơn lặp toàn bộ nội dung.
- **Bảng:** lặp tiêu đề bảng, tiêu đề cột và chú thích áp dụng; tránh lặp hàng dữ liệu không cần thiết.
- **Mã nguồn:** lặp chữ ký, tên class hoặc phần khai báo cần thiết; tránh nhân bản cả khối mã dài.

Overlap không thay thế việc chia đúng cấu trúc. Nếu chunk đã mất một điều kiện quan trọng, thêm vài ký tự lân cận chưa chắc khôi phục được ý nghĩa.

## Áp dụng trong Spring AI

Spring AI cung cấp abstraction Document, DocumentReader, các thành phần biến đổi tài liệu và VectorStore để xây dựng pipeline nạp dữ liệu. TokenTextSplitter là một lựa chọn chia theo token để kiểm soát kích thước. Tuy nhiên, bộ chia theo token không tự hiểu đầy đủ ý nghĩa của tiêu đề, cấu trúc bảng hay cú pháp từng ngôn ngữ lập trình.

Với tài liệu nhiều cấu trúc, ứng dụng nên phân tích và tạo các đơn vị nội dung phù hợp trước, sau đó dùng bộ chia theo token như bước giới hạn kích thước hoặc phương án dự phòng. Các lớp xử lý cấu trúc như nhận diện tiêu đề, chuyển bảng, phân tích AST và đóng gói chunk thường là logic riêng của ứng dụng hoặc thư viện parser chuyên dụng.

### Ví dụ tổ chức pipeline

Đoạn mã sau minh họa cách tách bước xử lý cấu trúc khỏi bước giới hạn token. StructureAwarePreprocessor là thành phần do ứng dụng xây dựng hoặc tích hợp; đây không phải tên một API có sẵn của Spring AI.

~~~java
List<Document> sourceDocuments = documentReader.read();

// Nhận diện heading, paragraph, table và code block;
// tạo các Document trung gian có metadata về vị trí và loại khối.
List<Document> structuralDocuments =
    structureAwarePreprocessor.toDocuments(sourceDocuments);

// Chia/giới hạn kích thước theo token sau khi đã bảo toàn cấu trúc.
List<Document> chunks = tokenTextSplitter.split(structuralDocuments);

vectorStore.add(chunks);
~~~

Trong triển khai thực tế, không nên để một token splitter tiếp tục cắt tùy tiện các đơn vị bảng hoặc mã đã được cấu trúc hóa. Có thể dùng bộ đóng gói riêng để ghép các đơn vị nhỏ, và chỉ gọi bộ chia dự phòng khi một đơn vị vượt ngưỡng. Với bảng hoặc code block, quy tắc fallback phải giữ lại header, định danh hàng, chữ ký hoặc ngữ cảnh cú pháp.

### Tạo Document và giữ metadata

Một chunk có thể được biểu diễn bằng Document cùng metadata về nguồn và cấu trúc:

~~~java
Document chunk = new Document(
    "Quy trình hoàn tiền > Điều kiện áp dụng: " +
    "Yêu cầu trên 5.000.000 đồng cần trưởng bộ phận phê duyệt.",
    Map.of(
        "source", "refund-policy.pdf",
        "sectionPath", "Quy trình hoàn tiền > Điều kiện áp dụng",
        "blockType", "paragraph",
        "chunkIndex", 12,
        "page", 4,
        "documentVersion", "2026-01"
    )
);

vectorStore.add(List.of(chunk));
~~~

Khi tạo chunk từ bảng hoặc mã nguồn, thay blockType và bổ sung metadata phù hợp như tableId, rowStart, rowEnd, language, symbol, lineStart và lineEnd. Chỉ giữ những trường có ích cho lọc, dẫn nguồn, đánh giá hoặc quản lý vòng đời dữ liệu.

### Vai trò của TokenTextSplitter

Ví dụ sau minh họa cách cấu hình một bộ chia theo token trong các phiên bản Spring AI có builder tương ứng:

~~~java
TokenTextSplitter tokenTextSplitter = TokenTextSplitter.builder()
    .withChunkSize(800)
    .withMinChunkSizeChars(350)
    .withMinChunkLengthToEmbed(5)
    .withMaxNumChunks(10_000)
    .withKeepSeparator(true)
    .build();

List<Document> tokenChunks = tokenTextSplitter.split(documents);
~~~

Các tùy chọn builder và package cần đối chiếu với phiên bản Spring AI đang dùng. Điểm quan trọng về kiến trúc là token splitter kiểm soát kích thước văn bản; nó không thay thế parser cấu trúc. Nếu dùng trực tiếp với tài liệu đã chuyển thành chuỗi phẳng, ranh giới bảng, tiêu đề hoặc khối mã có thể đã mất trước khi splitter chạy.

## Ví dụ tổng hợp: chia tài liệu hướng dẫn kỹ thuật

Giả sử một tài liệu hướng dẫn vận hành có:

- Tiêu đề “Khôi phục dịch vụ”.
- Đoạn văn mô tả điều kiện trước khi thao tác.
- Bảng liệt kê mã lỗi và hành động xử lý.
- Khối lệnh shell để kiểm tra trạng thái.
- Ghi chú cảnh báo không chạy lệnh khi cơ sở dữ liệu đang đồng bộ.

Nếu chia toàn bộ tài liệu theo mỗi 1.000 ký tự, một chunk có thể kết thúc ngay sau câu “Không chạy lệnh này khi...”, còn chunk kế tiếp chứa phần còn lại của cảnh báo. Bảng có thể bị cắt giữa hàng, và lệnh shell có thể mất phần chú thích giải thích.

Một cách xử lý nhận biết cấu trúc:

1. Ghi nhận đường dẫn tiêu đề Khôi phục dịch vụ.
2. Giữ đoạn điều kiện trước thao tác cùng tiêu đề mục.
3. Chuyển bảng mã lỗi thành các hàng có tên cột được lặp trong từng chunk.
4. Giữ khối lệnh shell hoàn chỉnh nếu kích thước phù hợp; nếu quá dài, chia theo nhóm lệnh có chức năng và giữ chú thích liên quan.
5. Gắn cảnh báo với bước hoặc lệnh mà cảnh báo điều chỉnh. Nếu cảnh báo áp dụng cho toàn bộ quy trình, lặp một nhãn cảnh báo ngắn trong các chunk liên quan.
6. Gắn nguồn, trang, tiêu đề, loại khối và vị trí lệnh vào metadata.

Khi người vận hành hỏi “Lệnh kiểm tra trạng thái nào an toàn trước khi khôi phục?”, hệ thống có thể tìm được bảng và khối lệnh liên quan. Prompt cần nhận cả lệnh, mô tả mục đích và cảnh báo áp dụng. Chỉ truy xuất đúng lệnh mà bỏ cảnh báo có thể dẫn đến hướng dẫn nguy hiểm dù tìm kiếm đã trả về một đoạn có liên quan.

## Đánh giá chất lượng chunk

Không nên chỉ kiểm tra số lượng chunk hoặc kích thước trung bình. Cần kiểm tra cả tính toàn vẹn cấu trúc và chất lượng truy xuất.

| Nhóm kiểm tra | Câu hỏi | Dấu hiệu lỗi |
| --- | --- | --- |
| Câu và đoạn | Chunk có kết thúc ở ranh giới tự nhiên không? | Câu cụt, thiếu chủ thể, điều kiện bị tách |
| Tiêu đề | Chunk có giữ đường dẫn mục phù hợp không? | Tiêu đề đứng riêng, đoạn không rõ phạm vi |
| Danh sách | Câu dẫn và mục con có còn quan hệ không? | Mục con mất điều kiện chung hoặc thứ tự |
| Bảng | Header, hàng, đơn vị và chú thích có đầy đủ không? | Giá trị không biết thuộc cột nào, mất đơn vị |
| Mã nguồn | Chunk có giữ chữ ký và block logic cần thiết không? | Mã không hiểu được, thiếu khai báo hoặc điều kiện |
| Metadata | Có truy về nguồn và vị trí gốc không? | Không thể dẫn nguồn hoặc đồng bộ bản cập nhật |
| Truy xuất | Câu hỏi đại diện có tìm được chunk chứa bằng chứng không? | Recall@k thấp, kết quả gần nghĩa nhưng sai phạm vi |

Nên tạo bộ câu hỏi kiểm thử riêng cho từng cấu trúc:

- Câu hỏi cần kết hợp hai câu liền nhau.
- Câu hỏi về một ngoại lệ dưới tiêu đề con.
- Câu hỏi cần đối chiếu giá trị trong một hàng bảng với tên cột.
- Câu hỏi về một phương thức, tham số hoặc điều kiện trong mã.
- Câu hỏi có đáp án nằm ở ranh giới giữa hai phần.
- Câu hỏi không có câu trả lời trong tài liệu.

Với mỗi câu hỏi, lưu bằng chứng mong đợi và kiểm tra xem chunk đó có xuất hiện trong top-k hay không. Có thể dùng Recall@k, MRR hoặc nDCG để theo dõi truy xuất; đồng thời đánh giá thủ công một số trường hợp để phát hiện lỗi cấu trúc mà chỉ số tổng hợp không thể giải thích.

## Những lỗi thường gặp và cách khắc phục

| Lỗi | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Cắt theo số ký tự cố định | Cắt giữa câu hoặc biểu thức | Chia theo cấu trúc trước, token sau |
| Tách tiêu đề khỏi nội dung | Chunk thiếu chủ đề và phạm vi | Lặp đường dẫn tiêu đề trong chunk |
| Chia danh sách từng dòng | Mất câu dẫn và điều kiện chung | Gom câu dẫn với nhóm mục liên quan |
| Chuyển bảng thành văn bản phẳng | Mất quan hệ cột và hàng | Giữ header, đơn vị, chú thích và định danh hàng |
| Cắt khối mã theo dòng tùy tiện | Thiếu chữ ký, khai báo hoặc điều kiện | Dùng parser hoặc ranh giới cú pháp |
| Overlap quá lớn | Tăng trùng lặp và chi phí | Overlap có chọn lọc theo loại nội dung |
| Không lưu vị trí gốc | Không thể dẫn nguồn chính xác | Gắn trang, dòng, sectionPath và chunkIndex |
| Dùng một quy tắc cho mọi loại tài liệu | Một số cấu trúc bị phá vỡ | Chọn chiến lược theo blockType |

## Checklist trước khi lập chỉ mục

- [ ] Đã nhận diện câu, đoạn, tiêu đề, danh sách, bảng và khối mã.
- [ ] Không có câu bị cắt giữa chừng hoặc mất điều kiện, ngoại lệ, phủ định.
- [ ] Mỗi chunk giữ đủ đường dẫn tiêu đề để hiểu phạm vi.
- [ ] Bảng có tiêu đề cột, hàng, đơn vị và chú thích cần thiết.
- [ ] Khối mã giữ chữ ký, tên symbol và cấu trúc logic quan trọng.
- [ ] Chunk nằm trong giới hạn token của embedding model.
- [ ] Overlap được áp dụng có chọn lọc, không tạo nhiều bản ghi trùng.
- [ ] Metadata có nguồn, phiên bản và vị trí gốc.
- [ ] Đã kiểm tra các chunk ở ranh giới và chạy câu hỏi truy xuất đại diện.
- [ ] Quyền truy cập và dữ liệu nhạy cảm được xử lý trước khi lập chỉ mục.

## Ghi nhớ

Chunking cần bảo toàn cấu trúc mang ý nghĩa của tài liệu. Với văn xuôi, ưu tiên ranh giới câu và đoạn; với tài liệu phân cấp, giữ đường dẫn tiêu đề; với bảng, giữ tiêu đề cột, hàng, đơn vị và chú thích; với mã nguồn, chia theo class, phương thức và khối cú pháp. Khi đơn vị nội dung quá lớn, hãy chia tiếp theo quy tắc riêng của loại nội dung đó.

Trong Spring AI, Document là đơn vị mang text và metadata đi qua pipeline. Có thể kết hợp bước tiền xử lý nhận biết cấu trúc với TokenTextSplitter để giới hạn kích thước trước khi thêm vào VectorStore. Bộ chia theo token giúp kiểm soát độ dài, còn parser và quy tắc của ứng dụng chịu trách nhiệm giữ ranh giới ngữ nghĩa. Đánh giá bằng cả tính toàn vẹn của chunk và khả năng truy xuất đúng bằng chứng để bảo đảm câu trả lời có đủ ngữ cảnh.
