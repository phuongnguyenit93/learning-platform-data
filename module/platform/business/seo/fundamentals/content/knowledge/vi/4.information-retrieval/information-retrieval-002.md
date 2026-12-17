# So sánh kết quả khớp từ vựng và khớp ngữ nghĩa với cùng một truy vấn

Khi người dùng nhập một truy vấn, hệ thống tìm kiếm cần tìm những tài liệu có khả năng đáp ứng nhu cầu đó. Có hai cách tiếp cận quan trọng trong truy xuất thông tin: **khớp từ vựng (lexical matching)** và **khớp ngữ nghĩa (semantic matching)**.

Khớp từ vựng tập trung vào những từ hoặc cụm từ xuất hiện trong truy vấn và tài liệu. Khớp ngữ nghĩa tập trung vào mức độ tương đồng về ý nghĩa, ngay cả khi truy vấn và tài liệu sử dụng cách diễn đạt khác nhau. Hai cách có thể đưa ra thứ tự kết quả khác nhau cho cùng một truy vấn vì chúng đo mức độ phù hợp theo những tín hiệu khác nhau.

Trong SEO, hiểu sự khác biệt này giúp phân tích vì sao một trang có chứa từ khóa vẫn chưa đáp ứng đúng nhu cầu, hoặc vì sao một trang dùng từ đồng nghĩa và cách diễn đạt tự nhiên vẫn có thể liên quan đến truy vấn. Nội dung tốt cần diễn đạt rõ chủ đề, thuộc tính và ý định tìm kiếm bằng ngôn ngữ người dùng có thể hiểu; việc lặp lại nguyên văn từ khóa không tự động làm trang phù hợp hơn.

## 1. Hai cách hiểu về mức độ phù hợp

Giả sử người dùng tìm kiếm:

**“cách chọn giày chạy trail chống trượt cho người mới”**

Truy vấn thể hiện một số thành phần:

- **Đối tượng sản phẩm:** giày chạy trail, tức giày chạy địa hình.
- **Thuộc tính quan tâm:** khả năng bám đường, chống trượt.
- **Nhu cầu:** muốn biết cách lựa chọn.
- **Đối tượng sử dụng:** người mới bắt đầu.

Một hệ thống chỉ dựa nhiều vào từ vựng có thể ưu tiên trang chứa đúng các cụm “giày chạy trail”, “chống trượt” và “người mới”. Một hệ thống truy xuất ngữ nghĩa có thể nhận ra rằng “giày chạy địa hình có độ bám tốt cho người mới chạy đường mòn” diễn đạt gần như cùng nhu cầu, dù không lặp lại toàn bộ từ trong truy vấn.

### Khớp từ vựng là gì?

Khớp từ vựng đo sự trùng khớp giữa các đơn vị ngôn ngữ trong truy vấn và tài liệu. Tùy bộ phân tích và cách triển khai, hệ thống có thể xử lý chữ hoa, dấu câu, từ gốc, biến thể hình thái, cụm từ, từ đồng nghĩa hoặc trọng số của từng trường.

Những tín hiệu thường gặp:

- Từ trong truy vấn có xuất hiện trong tiêu đề, nội dung, mô tả hoặc trường dữ liệu của tài liệu không?
- Từ nào xuất hiện thường xuyên và từ nào có khả năng phân biệt tài liệu tốt hơn?
- Cụm từ quan trọng có xuất hiện gần nhau hoặc theo đúng thứ tự hay không?
- Từ xuất hiện trong tiêu đề có được coi trọng hơn từ xuất hiện ở phần nội dung ít quan trọng hay không?

Ví dụ, tài liệu có tiêu đề “Cách chọn giày chạy trail chống trượt cho người mới” khớp trực tiếp với nhiều từ của truy vấn. Tài liệu “Hướng dẫn chọn giày địa hình có độ bám tốt khi mới chạy đường mòn” có thể nói đúng chủ đề nhưng sử dụng từ khác.

Khớp từ vựng không nhất thiết chỉ là so sánh chuỗi ký tự nguyên văn. Bộ phân tích có thể chuẩn hóa từ, nhận diện cụm từ hoặc mở rộng truy vấn bằng từ đồng nghĩa. Tuy nhiên, trọng tâm của phương pháp vẫn là những đơn vị từ ngữ được lập chỉ mục và tín hiệu xuất hiện trong tài liệu.

### Khớp ngữ nghĩa là gì?

Khớp ngữ nghĩa đánh giá mức độ gần nhau về ý nghĩa giữa truy vấn và tài liệu. Một phương pháp phổ biến là dùng mô hình ngôn ngữ tạo biểu diễn vector (embedding) cho truy vấn và tài liệu, sau đó so sánh những vector này trong không gian nhiều chiều.

Ví dụ:

- “giày chạy trail chống trượt”
- “giày địa hình có độ bám tốt khi chạy đường mòn”

Hai cụm trên không trùng khớp hoàn toàn về từ ngữ nhưng có thể gần nhau về ý nghĩa. Mô hình ngữ nghĩa có khả năng nhận ra mối quan hệ này nếu đã học được cách dùng từ và ngữ cảnh phù hợp.

Khớp ngữ nghĩa có thể hỗ trợ:

- Nhận diện từ đồng nghĩa và cách diễn đạt tương đương.
- Hiểu quan hệ giữa chủ đề, thuộc tính và mục đích của truy vấn.
- Tìm tài liệu trả lời cùng một câu hỏi dù dùng từ khác.
- Xử lý truy vấn dài hoặc cách diễn đạt tự nhiên gần với ngôn ngữ hội thoại.

Tuy vậy, độ tương đồng ngữ nghĩa không đồng nghĩa với tính đúng đắn. Hai tài liệu có thể nói về chủ đề gần nhau nhưng chỉ một tài liệu mới trả lời đúng yêu cầu cụ thể.

### Bảng phân biệt

| Tiêu chí | Khớp từ vựng | Khớp ngữ nghĩa |
|---|---|---|
| Tín hiệu chính | Từ, cụm từ và trường dữ liệu xuất hiện trong tài liệu | Mức độ tương đồng về ý nghĩa và ngữ cảnh |
| Trường hợp mạnh | Tên riêng, mã sản phẩm, cụm từ chính xác, thuật ngữ cụ thể | Từ đồng nghĩa, diễn đạt khác nhau, câu hỏi tự nhiên |
| Trường hợp dễ bỏ sót | Tài liệu đúng chủ đề nhưng dùng từ khác | Chi tiết chính xác nếu mô hình không nhận diện tốt mã, số hoặc thuật ngữ |
| Rủi ro | Quá chú trọng từ trùng khớp dù ý định khác | Tìm được nội dung gần chủ đề nhưng không trả lời đúng yêu cầu |
| Cách đánh giá | Mức khớp thuật ngữ, cụm từ, trọng số trường | Mức phù hợp về ý nghĩa, ngữ cảnh và ý định |

## 2. Cách khớp từ vựng truy xuất tài liệu

Một hệ thống tìm kiếm văn bản thường xây dựng chỉ mục để không phải đọc tuần tự toàn bộ tài liệu mỗi khi có truy vấn. Cấu trúc phổ biến là **chỉ mục đảo (inverted index)**.

Chỉ mục đảo ánh xạ một từ hoặc token tới danh sách tài liệu có chứa token đó. Ví dụ:

| Token | Tài liệu có chứa token |
|---|---|
| giày | A, B, C |
| trail | A |
| địa hình | B |
| chống trượt | A |
| độ bám | B |
| người mới | A, C |

Khi nhận truy vấn, hệ thống phân tích truy vấn thành các token, tra chỉ mục và tạo tập tài liệu ứng viên. Sau đó, hệ thống tính điểm để xếp thứ tự những tài liệu này.

### Chuẩn hóa và phân tích từ

Trước khi lập chỉ mục hoặc xử lý truy vấn, hệ thống có thể:

- Chuẩn hóa chữ hoa, chữ thường và dấu câu.
- Tách từ hoặc token theo đặc điểm của ngôn ngữ.
- Chuẩn hóa các biến thể từ nếu bộ phân tích hỗ trợ.
- Nhận diện cụm từ hoặc thuật ngữ nhiều thành phần.
- Loại bỏ hoặc giảm trọng số một số từ quá phổ biến trong những cấu hình phù hợp.

Với tiếng Việt, tách từ cần chú ý vì một từ có thể gồm nhiều âm tiết cách nhau bằng dấu cách. Chẳng hạn “đường mòn” là một cụm mang ý nghĩa cụ thể; nếu xử lý từng âm tiết thiếu ngữ cảnh, hệ thống có thể đánh giá sai mức độ phù hợp. Chất lượng bộ phân tích ngôn ngữ vì thế ảnh hưởng đến kết quả khớp từ vựng.

### Tính trọng số bằng BM25

Một thuật toán xếp hạng từ vựng phổ biến là BM25. Thuật toán này đánh giá mức liên quan dựa trên tần suất từ trong tài liệu, độ hiếm của từ trong toàn bộ tập tài liệu và độ dài tài liệu.

Công thức khái quát:

\[
\operatorname{BM25}(q,d)=
\sum_{t\in q}
\operatorname{IDF}(t)
\cdot
\frac{f(t,d)(k_1+1)}
{f(t,d)+k_1\left(1-b+b\frac{|d|}{\operatorname{avgdl}}\right)}
\]

Trong đó:

- \(q\): truy vấn.
- \(d\): tài liệu đang được đánh giá.
- \(t\): một từ hoặc token trong truy vấn.
- \(f(t,d)\): số lần token xuất hiện trong tài liệu.
- \(\operatorname{IDF}(t)\): trọng số thể hiện mức độ hiếm của token trong tập tài liệu.
- \(|d|\): độ dài tài liệu.
- \(\operatorname{avgdl}\): độ dài trung bình của tài liệu trong tập.
- \(k_1\) và \(b\): tham số điều chỉnh ảnh hưởng của tần suất và độ dài.

Một từ xuất hiện ở nhiều tài liệu thường có khả năng phân biệt thấp hơn một thuật ngữ chuyên biệt. BM25 cũng điều chỉnh lợi ích của việc lặp từ và độ dài tài liệu để tài liệu dài không mặc nhiên được điểm cao chỉ vì chứa nhiều từ.

Ví dụ, với truy vấn “giày chạy trail chống trượt cho người mới”, token “trail” hoặc “chống trượt” có thể giúp phân biệt tài liệu chuyên về giày địa hình. Tài liệu lặp cụm “giày chạy” nhiều lần nhưng chủ yếu nói về giày chạy đường nhựa không nhất thiết đáp ứng đúng nhu cầu.

BM25 là ví dụ về xếp hạng từ vựng, không phải quy tắc duy nhất. Hệ thống có thể kết hợp trọng số tiêu đề, cụm từ chính xác, trường dữ liệu, tín hiệu chất lượng và những phương pháp khác.

## 3. Cách khớp ngữ nghĩa tìm tài liệu

Với truy xuất ngữ nghĩa bằng embedding, mô hình mã hóa truy vấn và tài liệu thành vector. Những biểu diễn có ý nghĩa gần nhau được kỳ vọng nằm gần nhau trong không gian vector.

Một quy trình đơn giản:

~~~mermaid
flowchart TD
    A["Truy vấn của người dùng"] --> B["Mô hình mã hóa truy vấn"]
    B --> C["Vector truy vấn"]
    D["Tài liệu trong kho nội dung"] --> E["Mô hình mã hóa tài liệu"]
    E --> F["Vector tài liệu"]
    C --> G["So sánh vector"]
    F --> G
    G --> H["Chọn tài liệu gần về ngữ nghĩa"]
    H --> I["Xếp hạng và kiểm tra mức phù hợp"]
~~~

### So sánh vector

Một cách đo độ tương đồng thường dùng là cosine similarity:

\[
\operatorname{cosine}(q,d)=
\frac{q\cdot d}{\|q\|\,\|d\|}
\]

Trong đó \(q\) là vector truy vấn, \(d\) là vector tài liệu, còn \(q\cdot d\) là tích vô hướng. Giá trị cosine phản ánh mức độ gần nhau về hướng của hai vector.

Ví dụ, mô hình có thể biểu diễn:

- “cách chọn giày chạy trail chống trượt cho người mới”
- “hướng dẫn chọn giày địa hình có độ bám tốt khi mới chạy đường mòn”

thành hai vector gần nhau vì chúng có các khái niệm tương đồng: lựa chọn giày, chạy địa hình, độ bám và người mới bắt đầu.

Hệ thống có thể tìm vector gần nhất bằng cách so sánh với toàn bộ kho vector hoặc dùng cấu trúc chỉ mục vector để tìm kiếm gần đúng hiệu quả hơn khi dữ liệu lớn. Phần truy xuất thường tạo một tập ứng viên; một bước xếp hạng tiếp theo có thể đánh giá chi tiết hơn truy vấn và tài liệu.

### Vì sao ngữ nghĩa có thể tìm được tài liệu không trùng từ?

Ngôn ngữ có nhiều cách diễn đạt cùng một ý. Một người có thể nói “chống trượt”, người khác nói “đế bám tốt”, còn người viết nội dung dùng “tăng độ bám trên địa hình ẩm”. Nếu mô hình hiểu đúng quan hệ giữa các cách diễn đạt, hệ thống vẫn có thể tìm thấy tài liệu phù hợp.

Điều này đặc biệt hữu ích với:

- Truy vấn dạng câu hỏi, chẳng hạn “người mới chạy đường mòn nên chọn loại giày nào?”.
- Từ đồng nghĩa hoặc cách gọi khác nhau giữa vùng miền.
- Truy vấn không biết chính xác tên chuyên môn của sản phẩm.
- Nội dung diễn giải dài, có nhiều ngữ cảnh thay vì lặp một cụm từ ngắn.

Tuy nhiên, embedding phụ thuộc vào mô hình, dữ liệu huấn luyện, ngôn ngữ và cách chia đoạn tài liệu. Mô hình hiểu tiếng Anh tốt chưa chắc xử lý tốt mọi thuật ngữ tiếng Việt, từ địa phương hoặc tên sản phẩm chuyên biệt.

## 4. So sánh hai phương pháp với cùng một truy vấn

Để thấy rõ khác biệt, dùng cùng truy vấn:

**“cách chọn giày chạy trail chống trượt cho người mới”**

Giả sử kho tìm kiếm có năm tài liệu sau:

| Mã | Tiêu đề tài liệu | Nội dung chính |
|---|---|---|
| A | Cách chọn giày chạy trail chống trượt cho người mới | Hướng dẫn chọn giày chạy địa hình, độ bám, đế và kích cỡ |
| B | Hướng dẫn chọn giày địa hình có độ bám tốt khi mới chạy đường mòn | Tư vấn chọn giày cho người bắt đầu chạy trail, phân tích đế và địa hình |
| C | Giày chạy bộ cho người mới bắt đầu | Hướng dẫn chọn giày chạy đường nhựa, độ êm và kích cỡ |
| D | Cách đi bộ đường mòn an toàn khi trời mưa | Hướng dẫn di chuyển trên đường mòn, giày dép và an toàn |
| E | Công nghệ vật liệu cao su làm đế giày | Giải thích hợp chất cao su và cấu trúc đế, ít nội dung tư vấn chọn giày |

### Kết quả khớp từ vựng

Tài liệu A có nhiều cụm từ trùng trực tiếp với truy vấn. Tài liệu C có “giày chạy” và “người mới” nhưng thiếu chủ đề trail và chống trượt. Tài liệu B dùng “giày địa hình”, “độ bám” và “đường mòn”, do đó có thể bị đánh giá thấp nếu bộ phân tích không nhận ra những cách diễn đạt tương đương.

Một thứ tự minh họa có thể là:

1. A — trùng khớp nhiều thuật ngữ quan trọng.
2. C — trùng một phần từ khóa nhưng khác loại địa hình.
3. B — liên quan về chủ đề nhưng ít từ trùng trực tiếp.
4. D — có từ “đường mòn” nhưng ý định là đi bộ an toàn.
5. E — liên quan đến đế giày nhưng không trả lời trực tiếp nhu cầu lựa chọn.

Đây chỉ là thứ tự minh họa theo một cấu hình thiên về từ vựng. Kết quả thực tế còn phụ thuộc bộ phân tích, trọng số trường, truy vấn mở rộng và thuật toán xếp hạng.

### Kết quả khớp ngữ nghĩa

Tài liệu B diễn đạt gần như cùng nhu cầu với truy vấn dù dùng từ khác. Tài liệu A cũng phù hợp vì chứa cả chủ đề và ý định. Tài liệu E có liên quan đến độ bám nhưng chỉ giải thích vật liệu, chưa đáp ứng trọn vẹn yêu cầu “cách chọn”. Tài liệu D cùng đề cập đường mòn và giày nhưng thiên về an toàn khi đi bộ.

Một thứ tự minh họa có thể là:

1. B — diễn đạt tương đương và đáp ứng đúng nhu cầu chọn giày cho người mới.
2. A — nội dung trực tiếp phù hợp.
3. E — có thông tin liên quan đến đặc tính đế giày nhưng thiếu hướng dẫn lựa chọn.
4. D — gần ngữ cảnh đường mòn nhưng khác hoạt động và mục đích.
5. C — nói về giày chạy cho người mới nhưng tập trung vào đường nhựa.

Thứ tự trên không phải kết quả đo từ một mô hình cụ thể. Nó minh họa cách một hệ thống có khả năng nhận diện ý nghĩa có thể đưa tài liệu B lên cao dù mức trùng từ thấp hơn.

### Đối chiếu kết quả

| Tài liệu | Mức khớp từ vựng minh họa | Mức khớp ngữ nghĩa minh họa | Nhận xét về ý định |
|---|---|---|---|
| A | Cao | Cao | Đúng chủ đề và đúng nhu cầu |
| B | Trung bình | Cao | Cách diễn đạt khác nhưng cùng ý định |
| C | Trung bình | Thấp đến trung bình | Có từ trùng nhưng khác loại địa hình |
| D | Thấp đến trung bình | Trung bình | Cùng ngữ cảnh đường mòn nhưng khác hoạt động |
| E | Thấp | Trung bình | Có thuộc tính liên quan nhưng thiếu hướng dẫn lựa chọn |

Điểm quan trọng là **mức trùng từ và mức phù hợp với nhu cầu không phải cùng một đại lượng**. Tài liệu có nhiều từ giống truy vấn có thể vẫn sai ý định. Ngược lại, tài liệu ít từ trùng có thể trả lời chính xác nếu cách diễn đạt tương đương.

## 5. Điểm mạnh và giới hạn của từng phương pháp

### Khớp từ vựng

**Điểm mạnh**

- Dễ giải thích vì có thể lần theo token, cụm từ và trường dữ liệu đã khớp.
- Hiệu quả với tên thương hiệu, tên riêng, mã sản phẩm, mã lỗi, số hiệu và thuật ngữ chính xác.
- Phù hợp với truy vấn có yêu cầu cụ thể như “ABC-123”, “iPhone 16 Pro 256GB” hoặc một mã tài liệu.
- Có thể tìm những trang chứa chính xác một cụm từ hiếm mà mô hình ngữ nghĩa không phân biệt tốt.
- Dễ xây dựng chỉ mục và có nhiều kỹ thuật tối ưu đã được sử dụng rộng rãi.

**Giới hạn**

- Có thể bỏ sót tài liệu dùng từ đồng nghĩa hoặc cách diễn đạt khác.
- Khó hiểu ý định nếu chỉ dựa vào sự xuất hiện của token.
- Có thể ưu tiên tài liệu lặp nhiều từ khóa nhưng nội dung nghèo nàn.
- Cách tách từ và chuẩn hóa không phù hợp với ngôn ngữ có thể làm giảm chất lượng truy xuất.
- Một từ xuất hiện trong ngữ cảnh phủ định hoặc so sánh chưa chắc mang nghĩa mà người tìm kiếm cần.

### Khớp ngữ nghĩa

**Điểm mạnh**

- Tìm được tài liệu có cách diễn đạt khác nhưng cùng chủ đề hoặc nhu cầu.
- Hỗ trợ truy vấn tự nhiên, câu hỏi dài và những trường hợp người dùng không biết thuật ngữ chính xác.
- Có thể kết nối khái niệm liên quan và ngữ cảnh rộng hơn.
- Giảm phụ thuộc vào việc tài liệu phải lặp lại chính xác từng từ trong truy vấn.

**Giới hạn**

- Có thể nhầm những khái niệm gần nhau nhưng khác yêu cầu cụ thể.
- Có thể xử lý kém mã sản phẩm, tên riêng, con số, phiên bản hoặc chuỗi ký tự chính xác.
- Phụ thuộc chất lượng embedding, dữ liệu và khả năng hiểu ngôn ngữ.
- Khó giải thích hơn nếu chỉ có một điểm tương đồng vector.
- Có thể trả về tài liệu gần chủ đề nhưng thiếu thuộc tính, điều kiện hoặc câu trả lời người dùng cần.

### Những truy vấn cần độ chính xác cao

Với truy vấn “máy in model X200 báo lỗi E17”, hệ thống cần phân biệt chính xác model và mã lỗi. Một tài liệu về lỗi E18 hoặc model X210 có thể rất gần về ngữ nghĩa nhưng không phải câu trả lời đúng.

Với truy vấn “giày chạy trail cho người mới”, người dùng có thể dùng nhiều cách diễn đạt khác nhau. Truy xuất ngữ nghĩa có thể giúp tìm tài liệu liên quan ngay cả khi tài liệu dùng cụm “giày chạy địa hình cho người bắt đầu”.

Do đó, lựa chọn phương pháp cần dựa trên kiểu truy vấn và hậu quả của việc trả sai kết quả.

## 6. Kết hợp khớp từ vựng và khớp ngữ nghĩa

Trong nhiều hệ thống, hai phương pháp có thể bổ sung cho nhau. Khớp từ vựng giúp tìm chính xác các thuật ngữ, mã và tên riêng; khớp ngữ nghĩa giúp mở rộng khả năng tìm những cách diễn đạt tương đương.

Một quy trình kết hợp phổ biến:

~~~mermaid
flowchart TD
    A["Một truy vấn"] --> B["Truy xuất từ vựng"]
    A --> C["Truy xuất ngữ nghĩa"]
    B --> D["Tập ứng viên từ vựng"]
    C --> E["Tập ứng viên ngữ nghĩa"]
    D --> F["Hợp nhất và loại trùng"]
    E --> F
    F --> G["Xếp hạng lại theo truy vấn và tài liệu"]
    G --> H["Kết quả cuối cùng"]
~~~

### Hợp nhất điểm hoặc thứ hạng

Một cách đơn giản là kết hợp điểm sau khi chuẩn hóa:

\[
S_{hybrid}(q,d)=
\alpha S_{lexical}(q,d)
+(1-\alpha)S_{semantic}(q,d)
\]

Trong đó:

- \(S_{lexical}\): điểm khớp từ vựng.
- \(S_{semantic}\): điểm tương đồng ngữ nghĩa.
- \(\alpha\): trọng số điều chỉnh ảnh hưởng của hai nguồn điểm.

Điểm từ BM25 và cosine similarity có thang đo khác nhau, vì vậy không nên cộng trực tiếp hai điểm thô mà không xem xét chuẩn hóa hoặc hiệu chỉnh.

Một phương pháp khác là **Reciprocal Rank Fusion (RRF)**, hợp nhất theo vị trí của tài liệu trong từng danh sách kết quả thay vì yêu cầu hai nguồn điểm có cùng thang đo. Công thức khái quát:

\[
\operatorname{RRF}(d)=
\sum_{r\in R}
\frac{1}{k+\operatorname{rank}_r(d)}
\]

Trong đó \(R\) là các danh sách kết quả, \(\operatorname{rank}_r(d)\) là thứ hạng của tài liệu trong danh sách tương ứng, còn \(k\) là hằng số điều chỉnh.

Sau khi hợp nhất, hệ thống có thể dùng mô hình xếp hạng lại (reranker) để đánh giá trực tiếp mức liên quan giữa toàn bộ truy vấn và từng tài liệu ứng viên. Reranker thường xem xét quan hệ chi tiết hơn giữa câu hỏi và nội dung, nhưng cần thêm tài nguyên tính toán.

### Ví dụ với truy vấn giày chạy trail

- Nhánh từ vựng tìm tài liệu có cụm “giày chạy trail”, “chống trượt” hoặc mã dòng sản phẩm cụ thể.
- Nhánh ngữ nghĩa tìm tài liệu dùng “giày địa hình”, “đế bám tốt”, “đường mòn” và “người bắt đầu”.
- Hệ thống hợp nhất ứng viên, loại URL trùng lặp và xếp hạng lại theo ý định “cách chọn”.
- Kết quả cuối cùng có thể bao gồm cả tài liệu A và B, dù B không lặp nguyên văn truy vấn.

Cách kết hợp phù hợp còn tùy loại dữ liệu, ngân sách xử lý, độ trễ cho phép và yêu cầu chính xác. Không có một tỷ lệ trọng số cố định đúng cho mọi hệ thống.

## 7. Cách đánh giá chất lượng kết quả truy xuất

Muốn biết phương pháp nào hoạt động tốt hơn, cần có tập truy vấn và đánh giá mức liên quan của tài liệu. Không thể kết luận chỉ từ một ví dụ hoặc từ cảm giác rằng kết quả “có vẻ thông minh hơn”.

### Xây dựng tập đánh giá

Với mỗi truy vấn:

1. Ghi lại nguyên văn truy vấn người dùng.
2. Tập hợp các tài liệu ứng viên từ cả hai phương pháp.
3. Nhờ người đánh giá xác định tài liệu nào không liên quan, liên quan một phần hoặc rất phù hợp.
4. Ghi nhận lý do, chẳng hạn sai loại sản phẩm, sai mã, khác ý định hoặc chỉ nhắc đến chủ đề.
5. Dùng cùng tập dữ liệu và cùng tiêu chí để so sánh kết quả.

Nên có cả truy vấn ngắn, truy vấn dài, tên riêng, mã sản phẩm, câu hỏi tự nhiên, từ đồng nghĩa và truy vấn theo từng thị trường hoặc ngôn ngữ.

### Những chỉ số thường dùng

| Chỉ số | Ý nghĩa | Câu hỏi được trả lời |
|---|---|---|
| Precision@k | Tỷ lệ tài liệu phù hợp trong k kết quả đầu | Trong các kết quả người dùng nhìn thấy, có bao nhiêu kết quả đúng? |
| Recall@k | Tỷ lệ tài liệu phù hợp được tìm thấy trong k kết quả đầu | Hệ thống có bỏ sót nhiều tài liệu liên quan không? |
| MRR | Đánh giá vị trí của kết quả phù hợp đầu tiên | Người dùng phải đi qua bao nhiêu kết quả mới thấy câu trả lời phù hợp đầu tiên? |
| nDCG@k | Đánh giá thứ tự với mức độ liên quan có nhiều cấp | Những tài liệu phù hợp nhất có được xếp lên trước không? |

Ví dụ, nếu có 10 tài liệu được đánh giá là liên quan và hệ thống tìm thấy 6 tài liệu trong 10 kết quả đầu, Recall@10 là 0,6. Nếu trong 10 kết quả đó chỉ có 4 tài liệu liên quan, Precision@10 là 0,4.

Các chỉ số này đánh giá chất lượng truy xuất trong tập kiểm thử. Chúng không trực tiếp cho biết một trang web sẽ có thứ hạng Google hoặc lưu lượng SEO cụ thể.

### Phân tích lỗi thay vì chỉ nhìn điểm tổng

Sau khi tính chỉ số, hãy xem những trường hợp hệ thống làm sai:

- Tài liệu đúng bị bỏ sót vì dùng từ đồng nghĩa.
- Tài liệu sai được đưa lên cao vì trùng từ nhưng khác ý định.
- Mã sản phẩm hoặc con số bị nhầm với một phiên bản gần giống.
- Tài liệu trả lời một phần câu hỏi nhưng không đáp ứng điều kiện quan trọng.
- Nội dung ở thị trường hoặc ngôn ngữ khác được xếp lên trước phiên bản phù hợp.

Phân loại lỗi giúp xác định có nên cải thiện bộ phân tích từ, mở rộng từ đồng nghĩa, thay đổi embedding, điều chỉnh trọng số hay cải thiện nội dung nguồn.

## 8. Ứng dụng vào SEO và tối ưu nội dung

SEO không phải là việc lựa chọn một thuật toán truy xuất rồi cố viết nội dung theo đúng thuật toán đó. Người làm SEO cần giúp công cụ tìm kiếm hiểu rõ chủ đề, thực thể, thuộc tính và mục đích của trang; đồng thời tạo nội dung hữu ích cho người đọc.

### Bao phủ từ vựng người dùng thực sự sử dụng

Nghiên cứu truy vấn và cách gọi trong thị trường mục tiêu. Với chủ đề giày trail, người tìm kiếm có thể dùng:

- Giày chạy trail.
- Giày chạy địa hình.
- Giày chạy đường mòn.
- Giày chống trượt.
- Giày có độ bám tốt.
- Giày cho người mới chạy trail.

Có thể dùng các cách diễn đạt phù hợp trong tiêu đề, tiêu đề phụ, mô tả, nội dung và thuộc tính sản phẩm. Không cần nhồi mọi biến thể vào cùng một đoạn hoặc lặp từ khóa một cách máy móc.

### Giải thích rõ các khái niệm và thuộc tính

Nội dung nên giúp người đọc hiểu:

- Giày trail khác giày chạy đường nhựa ở điểm nào.
- Độ bám của đế có ý nghĩa gì trên các loại địa hình.
- Độ sâu và hình dạng gai đế ảnh hưởng thế nào đến bề mặt tiếp xúc.
- Người mới cần cân nhắc độ vừa chân, độ ổn định và điều kiện sử dụng ra sao.
- Những giới hạn của từng loại giày trong môi trường bùn, đá hoặc mặt đường ẩm.

Việc giải thích quan hệ giữa các thuộc tính giúp nội dung đáp ứng được cả truy vấn dùng thuật ngữ chính xác lẫn truy vấn diễn đạt tự nhiên.

### Tổ chức cấu trúc nội dung

Một trang tư vấn có thể có cấu trúc:

- H1: Cách chọn giày chạy trail cho người mới.
- H2: Giày chạy trail khác giày chạy đường nhựa thế nào?
- H2: Chọn độ bám đế theo địa hình.
- H2: Chọn kích cỡ và độ vừa chân.
- H2: Những sai lầm khi mua giày trail lần đầu.
- H2: Cách bảo quản và kiểm tra độ mòn của đế.

Cấu trúc rõ ràng giúp người đọc tìm câu trả lời và giúp hệ thống nhận diện các phần nội dung. Tiêu đề cần mô tả đúng nội dung của phần tương ứng, không nên tạo heading chỉ để chứa biến thể từ khóa.

### Dùng liên kết nội bộ có ngữ cảnh

Liên kết từ bài hướng dẫn đến danh mục giày trail, trang sản phẩm và bài giải thích về độ bám đế giúp người dùng tiếp tục tìm hiểu. Anchor text nên mô tả đích đến tự nhiên, ví dụ “xem các mẫu giày chạy địa hình” hoặc “tìm hiểu cách chọn độ bám đế”.

Liên kết nội bộ cũng giúp crawler khám phá các URL và hiểu mối quan hệ giữa những trang trong website. Không nên dùng cùng một anchor text một cách máy móc cho mọi liên kết nếu đích đến khác nhau.

### Không đồng nhất tối ưu ngữ nghĩa với viết thật nhiều từ đồng nghĩa

Một bài viết dài chứa nhiều cụm gần nghĩa nhưng không giải quyết câu hỏi vẫn có thể kém hữu ích. Hãy ưu tiên độ chính xác, ví dụ thực tế, dữ liệu sản phẩm và câu trả lời rõ ràng. Nếu hai cụm từ chỉ cùng một khái niệm, giải thích quan hệ giữa chúng một cách tự nhiên; nếu chúng khác nhau, nêu rõ điểm khác biệt.

## 9. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu chính xác |
|---|---|
| Khớp từ vựng chỉ tìm chuỗi ký tự giống hệt | Bộ phân tích có thể chuẩn hóa từ, nhận diện cụm từ hoặc mở rộng truy vấn |
| Khớp ngữ nghĩa luôn hiểu đúng ý định | Mô hình có thể tìm nội dung gần chủ đề nhưng sai thuộc tính hoặc sai yêu cầu |
| Tài liệu có nhiều từ khóa nhất sẽ đứng đầu | Điểm từ vựng còn phụ thuộc độ hiếm của từ, độ dài, trường dữ liệu và các tín hiệu khác |
| Hai từ đồng nghĩa luôn được coi như nhau | Mức tương đương phụ thuộc ngôn ngữ, ngữ cảnh và cách mô hình được huấn luyện |
| Embedding thay thế hoàn toàn chỉ mục từ vựng | Truy vấn mã, tên riêng và cụm chính xác vẫn có thể cần tín hiệu từ vựng |
| Điểm cosine cao nghĩa là tài liệu đúng | Điểm chỉ biểu thị mức gần trong không gian vector, không phải xác nhận tính đúng đắn |
| SEO ngữ nghĩa là lặp càng nhiều biến thể từ khóa càng tốt | Nội dung cần giải thích chủ đề và đáp ứng nhu cầu thực, không nhồi từ đồng nghĩa |
| Thứ tự kết quả minh họa phản ánh thuật toán Google | Ví dụ chỉ giải thích nguyên lý; không thể suy ra hệ thống nội bộ của công cụ tìm kiếm từ ví dụ này |

## 10. Quy trình thực hành so sánh hai phương pháp

Có thể áp dụng quy trình sau khi đánh giá công cụ tìm kiếm nội bộ hoặc phân tích một chủ đề SEO:

**Bước 1: Chọn một truy vấn đại diện**

Chọn truy vấn có ý định rõ ràng, ví dụ “cách chọn giày chạy trail chống trượt cho người mới”. Giữ nguyên truy vấn khi chạy cả hai phương pháp.

**Bước 2: Chuẩn bị cùng một tập tài liệu**

Dùng một tập URL hoặc tài liệu giống nhau cho cả hai nhánh. Bảo đảm dữ liệu được lập chỉ mục đầy đủ và không có khác biệt về quyền truy cập hoặc thời điểm cập nhật.

**Bước 3: Lấy danh sách kết quả riêng**

Chạy truy xuất từ vựng và truy xuất ngữ nghĩa với cùng truy vấn. Lưu URL, tiêu đề, thứ hạng và điểm của từng phương pháp nếu có.

**Bước 4: Đánh giá mức liên quan**

Đọc nội dung thực tế của các kết quả đầu. Gắn nhãn mức phù hợp theo ý định, chủ đề, thuộc tính và đối tượng sử dụng. Không chỉ dựa vào tiêu đề hoặc điểm tự động.

**Bước 5: Tìm tài liệu bị bỏ sót và kết quả sai**

Kiểm tra tài liệu phù hợp bị bỏ sót vì cách diễn đạt khác, hoặc tài liệu được xếp cao chỉ vì trùng từ. Xác định lỗi đến từ nội dung nguồn, bộ phân tích, embedding hay cách xếp hạng.

**Bước 6: Thử kết hợp và đo lại**

Hợp nhất ứng viên từ hai nhánh, xếp hạng lại và tính các chỉ số trên cùng tập đánh giá. So sánh chất lượng kết quả đầu, độ bao phủ và chi phí xử lý.

**Bước 7: Chuyển phát hiện thành hành động SEO**

Nếu người tìm kiếm dùng một cách gọi mà nội dung chưa giải thích, bổ sung phần giải nghĩa hoặc thuộc tính tương ứng. Nếu nhiều trang cùng trả lời một ý định, xem lại cấu trúc chủ đề, liên kết nội bộ và khả năng trùng lặp nội dung. Sau đó theo dõi hiệu suất theo truy vấn và trang.

## Kết luận

Khớp từ vựng tìm tài liệu dựa trên sự xuất hiện và trọng số của các từ, cụm từ hoặc trường dữ liệu. Khớp ngữ nghĩa tìm tài liệu dựa trên mức độ tương đồng về ý nghĩa và ngữ cảnh. Với cùng một truy vấn, hai phương pháp có thể trả về những tài liệu và thứ tự khác nhau: phương pháp từ vựng có lợi thế khi truy vấn chứa thuật ngữ chính xác, còn phương pháp ngữ nghĩa có thể tìm được tài liệu dùng cách diễn đạt tương đương.

Hai phương pháp có những giới hạn riêng và thường có thể bổ sung cho nhau. Khi đánh giá chất lượng truy xuất, cần dùng cùng tập truy vấn, cùng kho tài liệu và tiêu chí liên quan rõ ràng; khi làm SEO, cần kết hợp ngôn ngữ người dùng thực sự tìm kiếm với nội dung giải thích đúng chủ đề, thuộc tính và ý định. Mục tiêu là giúp người tìm kiếm tìm thấy câu trả lời phù hợp, dù họ dùng thuật ngữ chính xác hay diễn đạt nhu cầu bằng ngôn ngữ tự nhiên.
