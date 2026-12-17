# Phân biệt truy xuất ứng viên, xếp hạng lại và lựa chọn kết quả hiển thị

Trong chương **Truy xuất thông tin**, bài học này giải thích cách một công cụ tìm kiếm chuyển từ truy vấn của người dùng đến trang kết quả. Ba hoạt động cần phân biệt là **truy xuất ứng viên**, **xếp hạng lại** và **lựa chọn kết quả hiển thị**. Chúng có liên hệ với nhau nhưng giải quyết những câu hỏi khác nhau: trang nào có thể liên quan đến truy vấn, trang nào phù hợp hơn khi đánh giá sâu và nội dung nào nên xuất hiện trên giao diện kết quả.

SEO_FUNDAMENTALS tập trung xây dựng chiến lược dựa trên nhu cầu tìm kiếm, chất lượng nội dung và liên kết; kiểm tra khả năng thu thập dữ liệu và lập chỉ mục; tối ưu theo thị trường; đo hiệu quả và chẩn đoán nguyên nhân sụt giảm lưu lượng tìm kiếm. Hiểu các giai đoạn truy xuất giúp người làm SEO xác định một trang đang gặp vấn đề về khả năng được phát hiện, mức độ phù hợp với truy vấn, khả năng cạnh tranh hay cách kết quả được trình bày.

Sau bài học, bạn có thể:

- Giải thích vì sao công cụ tìm kiếm thường thu hẹp tập tài liệu qua nhiều giai đoạn.
- Phân biệt truy xuất ứng viên với việc một URL được lập chỉ mục.
- Mô tả vai trò của xếp hạng ban đầu và xếp hạng lại trong việc sắp xếp kết quả.
- Giải thích vì sao thứ tự xếp hạng không phải yếu tố duy nhất quyết định kết quả hiển thị.
- Nhận biết tác động của khử trùng lặp, đa dạng kết quả, loại kết quả và bố cục trang tìm kiếm.
- Áp dụng mô hình này để phân tích dữ liệu SEO và cải thiện nội dung theo nhu cầu tìm kiếm.

## 1. Từ truy vấn đến trang kết quả

Khi người dùng nhập một truy vấn, công cụ tìm kiếm phải tìm trong một tập tài liệu rất lớn và phản hồi trong thời gian ngắn. Nếu hệ thống đánh giá mọi tài liệu bằng những mô hình phức tạp nhất trước khi trả lời, chi phí tính toán và độ trễ sẽ rất cao. Vì vậy, nhiều hệ thống tìm kiếm sử dụng kiến trúc nhiều giai đoạn: bước đầu nhanh chóng lấy ra một tập tài liệu có khả năng liên quan, các bước sau đánh giá sâu hơn và cuối cùng tổ chức kết quả phù hợp để hiển thị.

Mô hình khái quát:

```mermaid
flowchart TD
    A[Truy vấn của người dùng] --> B[Phân tích truy vấn và ngữ cảnh]
    B --> C[Truy xuất từ các chỉ mục và nguồn ứng viên]
    C --> D[Tập tài liệu ứng viên]
    D --> E[Xếp hạng ban đầu]
    E --> F[Tập ứng viên ưu tiên]
    F --> G[Xếp hạng lại và đánh giá sâu]
    G --> H[Kiểm tra điều kiện, khử trùng lặp, đa dạng]
    H --> I[Lựa chọn loại kết quả và thành phần hiển thị]
    I --> J[Trang kết quả tìm kiếm]
```

Đây là mô hình học tập để phân biệt chức năng, không phải sơ đồ chính xác của mọi công cụ tìm kiếm. Trong hệ thống thực tế, một số bước có thể chạy song song, lặp lại hoặc được kết hợp. Tên gọi và cách triển khai cũng khác nhau giữa các nền tảng.

| Giai đoạn | Câu hỏi chính | Kết quả tạo ra |
|---|---|---|
| Truy xuất ứng viên | Tài liệu nào có khả năng đáp ứng truy vấn? | Một tập URL/tài liệu ứng viên đủ rộng |
| Xếp hạng ban đầu | Trong tập ứng viên, tài liệu nào có tín hiệu phù hợp rõ ràng? | Danh sách được sắp xếp nhanh để ưu tiên xử lý |
| Xếp hạng lại | Khi đánh giá sâu hơn, tài liệu nào thực sự phù hợp và hữu ích hơn? | Thứ tự được điều chỉnh theo đánh giá chi tiết |
| Lựa chọn kết quả hiển thị | Kết quả nào, thuộc loại nào và ở định dạng nào nên xuất hiện? | Tập kết quả cuối cùng và cách trình bày trên trang tìm kiếm |

Không nên gộp cả bốn hoạt động thành một khái niệm “Google xếp hạng trang”. Khi phân tích SEO, mỗi giai đoạn gợi ý một nhóm nguyên nhân và cách kiểm tra khác nhau.

## 2. Truy xuất ứng viên: tìm những tài liệu có khả năng liên quan

### 2.1. Truy xuất ứng viên là gì?

Truy xuất ứng viên (candidate retrieval hoặc candidate generation) là bước tìm một tập tài liệu tiềm năng từ kho dữ liệu hoặc chỉ mục để xử lý tiếp. Tập ứng viên có thể gồm trang web, đoạn nội dung, hình ảnh, video, sản phẩm, địa điểm hoặc các loại thực thể khác, tùy truy vấn và hệ thống.

Mục tiêu quan trọng của bước này là không bỏ sót quá nhiều tài liệu có khả năng hữu ích. Trong truy xuất thông tin, điều này thường gắn với **độ bao phủ (recall)**: tỷ lệ tài liệu liên quan được lấy vào tập ứng viên so với toàn bộ tài liệu liên quan có thể có.

Ví dụ đơn giản:

- Có 100 tài liệu được xem là liên quan đến một truy vấn trong phạm vi đánh giá.
- Hệ thống truy xuất được 80 tài liệu trong số đó.
- Recall trong ví dụ là 80/100 = 80%.

Con số này chỉ minh họa khái niệm. Trong tìm kiếm web thực tế, hệ thống không biết trước toàn bộ tập “tài liệu liên quan” hoàn hảo để tính recall trực tiếp cho từng truy vấn. Định nghĩa liên quan còn phụ thuộc nhu cầu và cách đánh giá.

### 2.2. Chỉ mục giúp tìm ứng viên như thế nào?

Trước khi truy xuất, công cụ tìm kiếm đã thu thập và xử lý nội dung từ nhiều nguồn. Một dạng cấu trúc phổ biến là **chỉ mục đảo (inverted index)**. Thay vì chỉ lưu từng tài liệu và phải đọc tất cả tài liệu cho mỗi truy vấn, chỉ mục đảo ánh xạ một thuật ngữ sang danh sách tài liệu có chứa thuật ngữ đó.

Ví dụ rút gọn:

| Thuật ngữ | Danh sách tài liệu có thuật ngữ |
|---|---|
| máy lọc không khí | Trang A, Trang B, Trang D |
| phòng ngủ | Trang A, Trang C, Trang D |
| diện tích 20m2 | Trang B, Trang D |
| thay màng lọc | Trang C, Trang E |

Với truy vấn “máy lọc không khí cho phòng 20m2”, hệ thống có thể dùng các danh sách liên quan để tìm những tài liệu chứa các thuật ngữ hoặc biến thể phù hợp. Chỉ mục thực tế phức tạp hơn nhiều: nó có thể lưu vị trí từ, trường nội dung, dữ liệu ngôn ngữ, tín hiệu liên quan và nhiều cấu trúc tối ưu cho truy vấn.

Chỉ mục đảo là một kỹ thuật nền tảng của truy xuất văn bản, nhưng không phải phương thức duy nhất. Hệ thống hiện đại có thể kết hợp nhiều nguồn ứng viên và cách biểu diễn nội dung.

### 2.3. Các phương thức truy xuất thường gặp

**Truy xuất từ vựng (lexical retrieval)** tìm tài liệu dựa trên sự xuất hiện và quan hệ giữa các từ trong truy vấn với nội dung được lập chỉ mục. Các phương pháp như TF-IDF hoặc BM25 là ví dụ trong lĩnh vực truy xuất thông tin. Chúng có thể cân nhắc tần suất thuật ngữ, mức độ hiếm của thuật ngữ trong tập tài liệu và độ dài tài liệu.

**Truy xuất ngữ nghĩa (semantic retrieval)** tìm tài liệu dựa trên ý nghĩa hoặc biểu diễn ngữ nghĩa của truy vấn và tài liệu. Một cách triển khai có thể biến văn bản thành vector rồi tìm những vector gần nhau trong không gian biểu diễn. Phương thức này có thể tìm được nội dung diễn đạt khác từ ngữ nhưng có ý nghĩa gần với truy vấn.

**Truy xuất theo thực thể hoặc lĩnh vực (entity/vertical retrieval)** có thể tìm ứng viên từ các kho dữ liệu chuyên biệt như sản phẩm, địa điểm, hình ảnh, video hoặc tin tức. Một truy vấn về nhà hàng có thể kích hoạt nguồn dữ liệu địa điểm; truy vấn về một mẫu sản phẩm có thể liên quan đến dữ liệu sản phẩm.

**Kết hợp nhiều nguồn** cho phép hệ thống hợp nhất ứng viên từ truy xuất từ vựng, ngữ nghĩa và các chỉ mục chuyên biệt. Cách kết hợp giúp tăng khả năng tìm được nội dung phù hợp với những cách diễn đạt và loại nhu cầu khác nhau.

Không nên giả định một công cụ tìm kiếm cụ thể sử dụng chính xác một thuật toán hoặc trọng số nào đó nếu không có tài liệu công khai đáng tin cậy. Các phương thức trên là những kỹ thuật phổ biến trong ngành, dùng để giải thích nguyên lý.

### 2.4. Phân tích truy vấn trước hoặc trong lúc truy xuất

Truy vấn thường được phân tích để hệ thống hiểu người dùng đang tìm gì. Các thao tác có thể bao gồm:

- Chuẩn hóa chữ hoa, chữ thường, dấu câu hoặc khoảng trắng.
- Nhận diện ngôn ngữ và các biến thể chính tả.
- Xử lý lỗi đánh máy hoặc từ viết tắt.
- Nhận diện tên riêng, thương hiệu, địa điểm, sản phẩm và các thực thể.
- Hiểu cụm từ, quan hệ giữa các từ và ý định tìm kiếm.
- Xem xét vị trí, ngôn ngữ, thiết bị hoặc thời điểm khi những yếu tố này có liên quan và được phép sử dụng.
- Mở rộng hoặc diễn giải truy vấn bằng từ đồng nghĩa, biến thể hoặc biểu đạt gần nghĩa.

Ví dụ, “điện thoại pin trâu dưới 10 triệu” không chỉ là một chuỗi từ. Hệ thống có thể diễn giải nhu cầu là tìm điện thoại có thời lượng pin tốt trong khoảng ngân sách nhất định. Những trang dùng cụm “thời lượng sử dụng dài” hoặc “pin dung lượng lớn” vẫn có thể là ứng viên dù không lặp chính xác cụm “pin trâu”.

Việc hiểu truy vấn không có nghĩa công cụ tìm kiếm luôn hiểu đúng mọi sắc thái. Truy vấn ngắn, mơ hồ hoặc phụ thuộc ngữ cảnh có thể được diễn giải theo nhiều cách. Kết quả tìm kiếm có thể thay đổi khi người dùng bổ sung từ khóa hoặc làm rõ nhu cầu.

### 2.5. Truy xuất ứng viên không đồng nghĩa với lập chỉ mục

Lập chỉ mục là quá trình xử lý và lưu thông tin về URL hoặc nội dung để hệ thống có thể sử dụng sau này. Truy xuất ứng viên là thao tác diễn ra khi xử lý một truy vấn cụ thể: hệ thống chọn tài liệu từ các nguồn dữ liệu đã có.

Một URL đã được lập chỉ mục vẫn có thể không được lấy làm ứng viên cho một truy vấn nếu nội dung không phù hợp, không có tín hiệu khớp hoặc hệ thống không chọn nguồn đó. Ngược lại, một URL mới vừa được phát hiện nhưng chưa có trong chỉ mục tìm kiếm thông thường sẽ không mặc nhiên xuất hiện trong tập ứng viên của truy vấn web thông thường.

Vì vậy, cần phân biệt:

- **Được thu thập dữ liệu:** trình thu thập dữ liệu đã truy cập URL.
- **Được lập chỉ mục:** nội dung hoặc URL được xử lý và lưu trong chỉ mục.
- **Được truy xuất cho truy vấn:** tài liệu được lấy vào tập ứng viên khi hệ thống xử lý truy vấn cụ thể.
- **Được hiển thị:** kết quả được lựa chọn và trình bày trên trang kết quả.

Một trang có thể đạt trạng thái lập chỉ mục nhưng không nhận lượt hiển thị cho nhóm truy vấn mục tiêu. Đây có thể là vấn đề về mức độ phù hợp, phạm vi nội dung, nhu cầu tìm kiếm hoặc cạnh tranh, chứ không nhất thiết là lỗi lập chỉ mục.

## 3. Xếp hạng ban đầu: ưu tiên ứng viên với chi phí thấp

Sau khi tạo tập ứng viên, hệ thống cần ước lượng nhanh tài liệu nào có vẻ phù hợp hơn. **Xếp hạng ban đầu (first-stage ranking)** thường dùng những tín hiệu và phép tính có chi phí thấp hơn để sắp xếp hoặc thu hẹp tập ứng viên.

Các tín hiệu có thể được xem xét trong một hệ thống tìm kiếm nói chung gồm:

- Mức độ khớp giữa từ ngữ trong truy vấn và nội dung tài liệu.
- Sự xuất hiện của thuật ngữ trong các trường như tiêu đề, nội dung hoặc văn bản liên kết.
- Mức độ bao phủ các khái niệm chính trong truy vấn.
- Ngôn ngữ, loại tài liệu và một số thông tin ngữ cảnh.
- Những tín hiệu chất lượng hoặc uy tín có thể tính toán hiệu quả ở giai đoạn này.

Các hệ thống không nhất thiết dùng cùng tín hiệu, cùng công thức hoặc cùng thứ tự. Những yếu tố xếp hạng cụ thể và trọng số thường không được công khai đầy đủ.

### 3.1. Vì sao cần xếp hạng nhiều giai đoạn?

Giả sử truy vấn có hàng nghìn hoặc hàng triệu tài liệu ứng viên. Hệ thống có thể sử dụng bộ chấm điểm nhanh để chọn một tập nhỏ hơn, sau đó mới dùng mô hình tốn nhiều tài nguyên hơn để đánh giá sâu.

Ví dụ minh họa:

| Giai đoạn | Số lượng tài liệu giả định | Mục đích |
|---|---:|---|
| Nguồn tài liệu đã lập chỉ mục | 10.000.000 | Kho nội dung có thể được tìm kiếm |
| Truy xuất ứng viên | 20.000 | Lấy tập tài liệu có khả năng liên quan |
| Xếp hạng ban đầu | 1.000 | Ưu tiên nhanh những tài liệu có tín hiệu phù hợp |
| Xếp hạng lại | 100 | Đánh giá sâu một tập nhỏ hơn |
| Lựa chọn và trình bày | Một tập kết quả phù hợp với trang tìm kiếm | Tổ chức kết quả cho người dùng |

Các con số chỉ nhằm minh họa quy mô và không mô tả cấu hình của bất kỳ công cụ tìm kiếm cụ thể nào. Trên thực tế, số lượng và trình tự có thể rất khác nhau.

### 3.2. Độ bao phủ và độ chính xác

Trong truy xuất thông tin, hai khái niệm thường được dùng để mô tả chất lượng tập ứng viên:

- **Recall (độ bao phủ):** trong số tài liệu liên quan, hệ thống đã tìm được bao nhiêu?
- **Precision (độ chính xác):** trong số tài liệu đã tìm được, có bao nhiêu tài liệu thực sự liên quan?

Ví dụ có 100 tài liệu liên quan trong một tập đánh giá. Hệ thống lấy được 80 tài liệu liên quan và thêm 20 tài liệu không liên quan. Khi đó:

- Recall = 80 / 100 = 80%.
- Precision = 80 / (80 + 20) = 80%.

Truy xuất ứng viên thường cần ưu tiên độ bao phủ đủ tốt để không bỏ lỡ tài liệu tiềm năng. Các giai đoạn sau có thể tăng độ chính xác bằng cách sắp xếp lại và loại bỏ những ứng viên kém phù hợp. Đây là cách giải thích chung; mục tiêu tối ưu cụ thể phụ thuộc hệ thống và loại truy vấn.

## 4. Xếp hạng lại: đánh giá sâu hơn mức độ phù hợp

### 4.1. Xếp hạng lại là gì?

Xếp hạng lại (re-ranking hoặc reranking) là bước đánh giá lại một tập ứng viên đã được truy xuất hoặc sắp xếp sơ bộ. Hệ thống có thể dùng mô hình hoặc tín hiệu giàu ngữ cảnh hơn để thay đổi thứ tự, tăng ưu tiên cho kết quả phù hợp và giảm ưu tiên cho kết quả kém hữu ích.

Điểm khác biệt chính:

- Truy xuất ứng viên tập trung tìm đủ tài liệu có khả năng liên quan.
- Xếp hạng ban đầu nhanh chóng ưu tiên tài liệu để xử lý tiếp.
- Xếp hạng lại đánh giá sâu hơn quan hệ giữa truy vấn, tài liệu và ngữ cảnh.

Xếp hạng lại không nhất thiết chỉ diễn ra một lần hoặc chỉ sau một bộ xếp hạng ban đầu. Một kiến trúc có thể có nhiều tầng chấm điểm và nhiều bước điều chỉnh.

### 4.2. Những khía cạnh có thể được đánh giá sâu

Một hệ thống tìm kiếm có thể xem xét những khía cạnh như:

**Mức độ đáp ứng ý định:** Trang có giải quyết đúng việc người dùng muốn làm không? Truy vấn tìm cách sửa lỗi cần hướng dẫn thực hiện; truy vấn có ý định mua hàng có thể cần trang sản phẩm, so sánh hoặc danh mục.

**Độ bao phủ chủ đề:** Nội dung có trả lời những phần quan trọng của câu hỏi không? Trang có thể nhắc đúng từ khóa nhưng thiếu thông tin cần thiết để giải quyết vấn đề.

**Ngữ cảnh và quan hệ ngữ nghĩa:** Các khái niệm trong truy vấn có được dùng đúng quan hệ không? Ví dụ, trang nói về “pin điện thoại” có thể khác trang nói về “pin xe điện”, dù một số từ xuất hiện giống nhau.

**Chất lượng và độ tin cậy:** Nội dung có hữu ích, rõ nguồn gốc và phù hợp với mức độ rủi ro của chủ đề không? Một số truy vấn về sức khỏe, tài chính hoặc an toàn có thể cần cách đánh giá chất lượng và độ tin cậy đặc biệt thận trọng.

**Tính cập nhật:** Truy vấn có cần thông tin mới hay không? Với sự kiện đang diễn ra, thời điểm xuất bản có thể quan trọng hơn một truy vấn về khái niệm nền tảng ít thay đổi.

**Ngôn ngữ và địa phương:** Nội dung có phù hợp với ngôn ngữ, cách gọi và khu vực người dùng quan tâm không?

**Mức độ trùng lặp:** Trang có cung cấp thông tin khác biệt so với những kết quả gần giống đã có không? Một tập kết quả có quá nhiều trang gần như giống nhau sẽ ít hữu ích.

**Tính phù hợp của đoạn nội dung:** Một trang dài có thể chứa một đoạn rất phù hợp với truy vấn. Hệ thống có thể đánh giá đoạn hoặc phần nội dung cụ thể thay vì chỉ dựa vào chủ đề tổng thể của toàn trang.

Đây là các khía cạnh có thể được xem xét trong những hệ thống tìm kiếm hiện đại; không phải danh sách trọng số chính thức hoặc cam kết rằng mọi hệ thống đều sử dụng từng yếu tố.

### 4.3. Ví dụ thay đổi thứ tự sau xếp hạng lại

Người dùng tìm “cách vệ sinh máy lọc không khí”. Tập ứng viên ban đầu có thể gồm:

| Tài liệu | Nội dung chính | Đánh giá sơ bộ |
|---|---|---|
| Trang A | Trang bán máy lọc không khí | Có khớp chủ đề sản phẩm |
| Trang B | Hướng dẫn vệ sinh màng lọc theo từng bước | Khớp trực tiếp nhu cầu hướng dẫn |
| Trang C | Bài giới thiệu thương hiệu máy lọc không khí | Có thuật ngữ liên quan |
| Trang D | Video hướng dẫn vệ sinh thiết bị | Có thể phù hợp với nhu cầu thao tác trực quan |
| Trang E | Bài so sánh máy lọc không khí | Cùng chủ đề nhưng khác ý định |

Ở bước xếp hạng ban đầu, một số trang có nhiều từ khóa trùng với truy vấn có thể được ưu tiên. Khi đánh giá sâu, trang B và video D có thể phù hợp hơn vì chúng hướng dẫn trực tiếp cách vệ sinh. Trang bán hàng A hoặc bài so sánh E có thể vẫn hữu ích nhưng không nhất thiết là câu trả lời tốt nhất cho truy vấn này.

Ví dụ cho thấy mức độ khớp từ ngữ là một phần của truy xuất, còn việc đáp ứng đúng mục đích là yếu tố quan trọng khi đánh giá kết quả.

### 4.4. Không đồng nhất xếp hạng lại với việc Google “đọc lại toàn bộ trang”

Xếp hạng lại là khái niệm kiến trúc của hệ thống truy xuất thông tin. Nó không có nghĩa công cụ tìm kiếm phải tải lại trang từ website mỗi lần người dùng tìm kiếm. Hệ thống thường làm việc với dữ liệu đã thu thập, xử lý và lưu trong các chỉ mục hoặc hệ thống nội bộ. Nội dung có thể được cập nhật khi công cụ tìm kiếm thu thập và xử lý lại URL, sau đó dữ liệu mới mới có thể được dùng trong các truy vấn tiếp theo.

Vì vậy, nếu trang vừa cập nhật nhưng kết quả tìm kiếm chưa phản ánh thay đổi, cần xem xét thời điểm crawl, xử lý và cập nhật chỉ mục. Không nên giả định xếp hạng lại tức thời sẽ tự động đọc phiên bản mới nhất của trang trực tiếp từ máy chủ.

## 5. Lựa chọn kết quả hiển thị: từ thứ tự tài liệu đến trang tìm kiếm

### 5.1. Vì sao lựa chọn hiển thị là một bước riêng?

Ngay cả khi hệ thống đã có danh sách tài liệu được xếp hạng, trang kết quả cuối cùng vẫn cần quyết định những gì người dùng sẽ nhìn thấy. Một trang tìm kiếm hiện đại có thể bao gồm nhiều loại thành phần, không chỉ danh sách liên kết văn bản theo thứ tự.

Các quyết định có thể bao gồm:

- Chọn những kết quả phù hợp để hiển thị trong phần nội dung chính.
- Loại bỏ hoặc gom nhóm những trang trùng lặp hay gần trùng lặp.
- Điều chỉnh mức độ đa dạng về website, loại nội dung hoặc góc nhìn.
- Xác định có nên hiển thị hình ảnh, video, tin tức, bản đồ, sản phẩm hoặc thông tin thực thể.
- Chọn tiêu đề, đường dẫn hiển thị và đoạn trích phù hợp.
- Tổ chức thứ tự và bố cục các khối trên trang.
- Áp dụng điều kiện về chính sách, an toàn, quyền riêng tư hoặc tính đủ điều kiện của từng loại kết quả.

Do đó, thứ tự xếp hạng tài liệu và vị trí của một thành phần trên trang kết quả không phải lúc nào cũng là cùng một đại lượng.

### 5.2. Khử trùng lặp và đa dạng kết quả

Giả sử có 10 trang gần giống nhau từ cùng một website cùng trả lời một câu hỏi. Nếu tất cả đều xuất hiện liên tiếp, người dùng có thể không nhận được nhiều lựa chọn hữu ích. Hệ thống có thể nhận diện nội dung trùng lặp hoặc gần trùng lặp và chỉ hiển thị một số đại diện.

Đa dạng kết quả có thể được xem xét theo:

- **Nguồn website:** tránh để một nguồn chiếm quá nhiều vị trí khi có những nguồn khác cũng hữu ích.
- **Định dạng:** kết hợp bài viết, video, hình ảnh hoặc sản phẩm khi phù hợp.
- **Góc nhìn:** cung cấp các dạng giải đáp khác nhau cho truy vấn có nhiều nhu cầu.
- **Loại nội dung:** cân bằng giữa trang hướng dẫn, danh mục, trang sản phẩm và tài liệu tham khảo khi ý định tìm kiếm hỗn hợp.

Đây là mục tiêu về trải nghiệm và có thể được triển khai theo cách khác nhau giữa các công cụ. Không có quy tắc đơn giản rằng mọi truy vấn luôn chỉ hiển thị một kết quả trên mỗi website hoặc mọi loại trang đều có cơ hội như nhau.

### 5.3. Các loại thành phần trên trang kết quả

Tùy truy vấn, thị trường và thiết bị, trang kết quả có thể có một số thành phần sau:

| Thành phần | Mục đích thường gặp | Ví dụ nhu cầu |
|---|---|---|
| Kết quả web tự nhiên | Dẫn đến trang web phù hợp | Tìm hướng dẫn, bài giải thích hoặc trang dịch vụ |
| Kết quả địa phương/bản đồ | Giúp tìm địa điểm hoặc dịch vụ theo khu vực | Tìm nhà hàng, cửa hàng hoặc phòng khám gần một khu vực |
| Hình ảnh | Trả lời nhu cầu cần xem hình trực quan | Tìm mẫu thiết kế hoặc hình ảnh sản phẩm |
| Video | Cung cấp nội dung chuyển động hoặc hướng dẫn trực quan | Tìm cách lắp đặt, sửa chữa hoặc học một thao tác |
| Tin tức | Hiển thị thông tin có tính thời sự | Theo dõi sự kiện đang diễn ra |
| Sản phẩm/mua sắm | Giúp so sánh và khám phá mặt hàng | Tìm mẫu điện thoại hoặc máy lọc không khí |
| Đoạn trích nổi bật hoặc câu trả lời trực tiếp | Đưa một phần nội dung trả lời nhanh lên trang | Tìm định nghĩa, bước thực hiện hoặc câu trả lời ngắn |
| Bảng tri thức hoặc thông tin thực thể | Tóm tắt thông tin về người, tổ chức, địa điểm hoặc sự vật | Tìm thông tin về một thương hiệu hoặc địa danh |

Các thành phần này có thể thay đổi tên, cách hiển thị và điều kiện xuất hiện. Một số thành phần có thể được đặt phía trên hoặc xen giữa danh sách kết quả web tự nhiên, làm thay đổi vị trí mà người dùng nhìn thấy.

Quảng cáo tìm kiếm là nội dung quảng cáo và thường có nhãn nhận diện riêng. Khi phân tích SEO, cần tách kết quả tự nhiên khỏi quảng cáo và không gộp lượt hiển thị, vị trí hoặc chi phí của hai loại này.

### 5.4. Tiêu đề, URL và đoạn trích hiển thị

Kết quả web tự nhiên thường có tiêu đề, URL hoặc đường dẫn hiển thị và đoạn mô tả. Công cụ tìm kiếm có thể tạo tiêu đề hoặc đoạn trích từ nhiều nguồn, bao gồm thẻ tiêu đề, nội dung trang, văn bản liên kết và các phần liên quan đến truy vấn.

Điều này có nghĩa:

- Thẻ `<title>` rõ ràng và đúng nội dung giúp cung cấp một nguồn tiêu đề hữu ích.
- Tiêu đề trên trang nên phản ánh chủ đề chính và không gây hiểu lầm.
- Đoạn mô tả meta có thể được dùng làm nguồn tham khảo, nhưng công cụ tìm kiếm có thể chọn đoạn khác phù hợp hơn với truy vấn.
- Nội dung quan trọng nên dễ tìm, có cấu trúc rõ và trả lời trực tiếp nhu cầu của người dùng.
- URL dễ đọc giúp người dùng hiểu trang đích, nhưng không nên kỳ vọng URL chứa từ khóa sẽ tự tạo ra thứ hạng.

Đoạn trích được chọn theo ngữ cảnh truy vấn có thể khác nhau giữa hai truy vấn dẫn đến cùng một URL. Vì vậy, cùng một trang có thể xuất hiện với những đoạn mô tả khác nhau trên trang kết quả.

### 5.5. Dữ liệu có cấu trúc và tính đủ điều kiện hiển thị nâng cao

Dữ liệu có cấu trúc (structured data) giúp mô tả nội dung bằng một định dạng có thể được máy hiểu, thường theo từ vựng Schema.org. Trong một số trường hợp, dữ liệu này có thể giúp trang đủ điều kiện cho một dạng kết quả nâng cao (rich result) nếu đáp ứng chính sách và yêu cầu của công cụ tìm kiếm.

Tuy nhiên:

- Đánh dấu hợp lệ không bảo đảm kết quả nâng cao sẽ xuất hiện.
- Dữ liệu phải phản ánh nội dung thực tế mà người dùng nhìn thấy.
- Không nên thêm đánh dấu cho thông tin không có trên trang hoặc gây hiểu lầm.
- Mỗi loại kết quả nâng cao có điều kiện và chính sách riêng; cần kiểm tra tài liệu chính thức hiện hành.
- Dữ liệu có cấu trúc không phải cách thay thế nội dung hữu ích hoặc bảo đảm thứ hạng cao.

Hãy xem structured data là cách làm rõ thông tin và hỗ trợ khả năng đủ điều kiện hiển thị, không phải một nút bật kết quả đặc biệt.

## 6. Ví dụ xuyên suốt: cùng chủ đề nhưng truy vấn khác nhau

Giả sử website kinh doanh máy lọc không khí có các trang:

| Mã | Trang | Nội dung chính |
|---|---|---|
| A | Danh mục máy lọc không khí | Các mẫu sản phẩm và bộ lọc |
| B | Trang sản phẩm mẫu X | Giá, thông số, tính năng và tình trạng hàng |
| C | Hướng dẫn chọn máy cho phòng 20m2 | Công suất, diện tích, tiêu chí lựa chọn |
| D | Hướng dẫn vệ sinh màng lọc | Các bước vệ sinh và lưu ý bảo trì |
| E | Video hướng dẫn thay màng lọc | Minh họa thao tác thay bộ lọc |
| F | Bài so sánh bộ lọc HEPA và than hoạt tính | Khác biệt và trường hợp sử dụng |

### Truy vấn 1: “máy lọc không khí cho phòng 20m2”

**Truy xuất ứng viên:** A, B, C và F có thể được lấy vào tập ứng viên vì cùng chủ đề máy lọc không khí, diện tích phòng hoặc lựa chọn bộ lọc.

**Xếp hạng ban đầu:** Các trang có cụm từ gần với truy vấn hoặc tiêu đề chứa “phòng 20m2” có thể được ưu tiên. Trang C có mức khớp chủ đề rõ.

**Xếp hạng lại:** Hệ thống có thể đánh giá trang C có giải thích cách chọn theo diện tích hay chỉ nhắc con số 20m2. Trang A và B có thể phù hợp với ý định mua hàng nếu truy vấn mang tính thương mại.

**Lựa chọn hiển thị:** Trang kết quả có thể kết hợp kết quả web tự nhiên và thành phần sản phẩm/mua sắm nếu phù hợp với truy vấn và thị trường. Người dùng có thể nhìn thấy cả hướng dẫn lựa chọn lẫn lựa chọn sản phẩm.

### Truy vấn 2: “cách vệ sinh màng lọc máy lọc không khí”

**Truy xuất ứng viên:** D, E, F và một số trang hỗ trợ có thể được tìm thấy.

**Xếp hạng ban đầu:** Trang D và video E có tín hiệu từ ngữ và chủ đề gần với thao tác vệ sinh.

**Xếp hạng lại:** Trang D có thể phù hợp nếu cung cấp các bước cụ thể, còn video E có thể hữu ích với người cần xem thao tác. Trang F chỉ nói về loại bộ lọc nên ít trực tiếp hơn.

**Lựa chọn hiển thị:** Trang kết quả có thể hiển thị kết quả web và video. Nếu người dùng muốn hướng dẫn trực quan, video có thể là một định dạng phù hợp.

### Truy vấn 3: “mua máy lọc không khí mẫu X”

**Truy xuất ứng viên:** B và A có thể là ứng viên chính; C và F có thể được lấy thêm để hỗ trợ so sánh.

**Xếp hạng lại:** Trang B có thể đáp ứng trực tiếp ý định giao dịch nếu thông tin sản phẩm, giá và tình trạng hàng rõ ràng. Trang C chỉ hỗ trợ quyết định, không thay thế trang sản phẩm.

**Lựa chọn hiển thị:** Kết quả có thể ưu tiên trang sản phẩm hoặc thành phần mua sắm khi đủ điều kiện và phù hợp. Nếu trang sản phẩm thiếu thông tin hoặc đã hết hàng, trang danh mục hoặc nguồn khác có thể hữu ích hơn.

Ba ví dụ cho thấy một URL có thể là ứng viên tốt cho truy vấn này nhưng không phù hợp với truy vấn khác. Không nên tạo một trang duy nhất rồi kỳ vọng trang đó đáp ứng mọi ý định tìm kiếm chỉ bằng cách thêm nhiều từ khóa.

## 7. Ý nghĩa của mô hình nhiều giai đoạn đối với SEO

Người làm SEO không thể điều khiển trực tiếp toàn bộ hệ thống truy xuất hoặc biết chính xác mọi trọng số xếp hạng. Tuy nhiên, có thể cải thiện khả năng nội dung được khám phá, hiểu đúng và đáp ứng nhu cầu.

### 7.1. Giúp trang đủ điều kiện tham gia truy xuất

Trước hết, URL quan trọng cần:

- Có thể được thu thập dữ liệu theo cấu hình mong muốn.
- Có nội dung chính được hiển thị và xử lý phù hợp.
- Có chỉ thị lập chỉ mục nhất quán với mục tiêu.
- Có canonical phù hợp khi tồn tại URL trùng lặp hoặc biến thể.
- Có liên kết nội bộ và đường dẫn khám phá hợp lý.

Nếu trang không được lập chỉ mục hoặc công cụ tìm kiếm không biết URL, tối ưu tiêu đề hay đoạn mô tả sẽ không giải quyết được nguyên nhân gốc. Hãy kiểm tra trạng thái crawl/index trước khi phân tích sâu về thứ hạng.

### 7.2. Làm rõ chủ đề và nhu cầu mà trang đáp ứng

Nội dung nên thể hiện rõ:

- Trang nói về chủ đề hoặc thực thể nào.
- Người đọc mục tiêu là ai.
- Câu hỏi hoặc công việc cụ thể mà trang giải quyết.
- Những thông tin, bằng chứng, ví dụ và giới hạn cần thiết.
- Mối liên hệ với các nội dung hỗ trợ khác trên website.

Tiêu đề, heading, đoạn mở đầu, nội dung chính và anchor text nên nhất quán. Việc lặp từ khóa máy móc không thay thế được sự phù hợp về chủ đề và ý định.

### 7.3. Đáp ứng ý định thay vì chỉ tối ưu một cụm từ

Một truy vấn có thể biểu đạt nhu cầu thông tin, điều hướng, nghiên cứu thương mại hoặc giao dịch. Hãy kiểm tra loại kết quả đang xuất hiện, dạng nội dung người dùng cần và những câu hỏi phụ thường đi kèm.

Ví dụ, truy vấn “cách chọn máy lọc không khí” thường cần tiêu chí và hướng dẫn. Trang chỉ liệt kê sản phẩm có thể không đáp ứng đủ nhu cầu. Ngược lại, truy vấn tên mẫu sản phẩm kèm “giá” có thể phù hợp hơn với trang sản phẩm có thông tin giá và mua hàng.

### 7.4. Tạo nội dung có giá trị và khác biệt

Khi nhiều trang cùng nhắm đến một chủ đề, nội dung cần cung cấp lý do rõ ràng để người dùng lựa chọn. Có thể bổ sung:

- Dữ liệu thử nghiệm hoặc trải nghiệm sử dụng có phương pháp.
- Hình ảnh, video hoặc hướng dẫn do đội ngũ tự tạo.
- Bảng so sánh với tiêu chí minh bạch.
- Câu trả lời cho tình huống cụ thể và các giới hạn cần biết.
- Thông tin cập nhật về sản phẩm, chính sách hoặc thị trường.
- Nguồn tham khảo và thông tin về người chịu trách nhiệm khi phù hợp.

Không nên tạo nhiều trang gần như giống nhau chỉ để nhắm những biến thể từ khóa nhỏ. Các trang đó có thể cạnh tranh lẫn nhau và không tăng giá trị cho người tìm kiếm.

### 7.5. Xây dựng cấu trúc liên kết và uy tín

Liên kết nội bộ giúp công cụ tìm kiếm hiểu mối quan hệ giữa trang chủ đề, bài hướng dẫn, danh mục và sản phẩm. Liên kết từ website khác có thể giúp người dùng và công cụ tìm kiếm khám phá tài nguyên. Hãy tập trung tạo nội dung đáng tham khảo và tổ chức liên kết tự nhiên, tránh mua bán hoặc thao túng liên kết.

### 7.6. Tối ưu theo thị trường và ngôn ngữ

Một trang tiếng Việt không tự động đáp ứng truy vấn của người dùng ở thị trường khác. Cần nghiên cứu cách diễn đạt, đơn vị đo, giá, quy định, nhu cầu địa phương và cấu trúc phiên bản ngôn ngữ. Dùng cấu hình URL và `hreflang` phù hợp khi website có các phiên bản ngôn ngữ/khu vực, đồng thời bảo đảm mỗi phiên bản có nội dung thực sự hữu ích.

### 7.7. Tối ưu khả năng trình bày kết quả

Tiêu đề và mô tả rõ ràng giúp người dùng hiểu trang đích. Dữ liệu có cấu trúc hợp lệ có thể hỗ trợ tính đủ điều kiện cho một số dạng kết quả nâng cao. Hình ảnh, video và dữ liệu sản phẩm nên được cung cấp với thông tin chính xác và có thể truy cập.

Không có bảo đảm rằng công cụ tìm kiếm sẽ dùng đúng tiêu đề, đoạn mô tả hoặc dạng kết quả mà website mong muốn. Hãy xem đây là việc cải thiện chất lượng thông tin và trải nghiệm khi kết quả được hiển thị.

## 8. Đọc dữ liệu SEO theo từng giai đoạn

Khi một trang không có hiệu quả tìm kiếm như mong đợi, hãy xác định giai đoạn có khả năng là điểm nghẽn. Một cách phân loại thực hành:

| Dấu hiệu quan sát | Giai đoạn cần kiểm tra trước | Hướng điều tra |
|---|---|---|
| URL không được phát hiện hoặc không được crawl | Khám phá và thu thập dữ liệu | Liên kết nội bộ, sitemap, robots.txt, phản hồi máy chủ và khả năng truy cập |
| URL được crawl nhưng chưa được lập chỉ mục | Xử lý và lập chỉ mục | Canonical, `noindex`, nội dung trùng lặp, chất lượng và trạng thái xử lý |
| URL đã index nhưng không có lượt hiển thị cho truy vấn mục tiêu | Truy xuất ứng viên và mức độ phù hợp | Ý định tìm kiếm, chủ đề, nội dung, ngôn ngữ, truy vấn và URL cạnh tranh nội bộ |
| Có lượt hiển thị nhưng vị trí trung bình thấp | Xếp hạng và cạnh tranh | Mức độ đáp ứng, chất lượng, liên kết, độ tin cậy, bối cảnh thị trường và đối thủ |
| Vị trí tương đối ổn nhưng CTR giảm | Lựa chọn/trình bày kết quả và hành vi người dùng | Tiêu đề, đoạn trích, thành phần SERP, quảng cáo, thiết bị và thay đổi nhu cầu |
| Lượt nhấp giảm dù vị trí ít thay đổi | Nhu cầu và bố cục trang kết quả | Mùa vụ, truy vấn, thay đổi SERP, tỷ lệ hiển thị của các thành phần khác |

Đây là bản đồ chẩn đoán, không phải quy tắc xác định nguyên nhân tự động. Một vấn đề có thể ảnh hưởng nhiều giai đoạn cùng lúc.

### 8.1. Kết hợp các nguồn dữ liệu

**Google Search Console** có thể cho biết truy vấn, trang, lượt hiển thị, lượt nhấp, CTR và vị trí trung bình theo các bộ lọc. Báo cáo lập chỉ mục và công cụ kiểm tra URL hỗ trợ xác minh trạng thái của URL.

**Công cụ phân tích truy cập** giúp hiểu người dùng đến từ tìm kiếm tự nhiên đã thực hiện hành động gì trên website. Cần phân biệt phiên truy cập, lượt nhấp tìm kiếm và chuyển đổi vì chúng được đo ở các hệ thống khác nhau.

**Kiểm tra trang kết quả trực tiếp** giúp quan sát loại kết quả, định dạng nội dung và mức độ phù hợp với truy vấn. Kết quả có thể thay đổi theo vị trí, ngôn ngữ, thiết bị, thời điểm và trạng thái cá nhân hóa; một lần kiểm tra không đại diện cho mọi người dùng.

**Nhật ký máy chủ và công cụ crawl website** giúp tìm lỗi truy cập, liên kết hỏng, trang mồ côi và những thay đổi kỹ thuật có thể ảnh hưởng đến khám phá URL.

### 8.2. Hiểu đúng CTR và vị trí trung bình

CTR là tỷ lệ giữa lượt nhấp và lượt hiển thị trong một tập dữ liệu. CTR có thể thay đổi do tiêu đề, đoạn trích, ý định tìm kiếm, thương hiệu, thiết bị hoặc thành phần khác trên trang kết quả. Một kết quả có vị trí trung bình tương tự vẫn có thể nhận ít lượt nhấp hơn nếu trang kết quả có thêm khối hình ảnh, video, bản đồ hoặc thành phần khác phía trên.

Vị trí trung bình trong Search Console là chỉ số tổng hợp theo dữ liệu được ghi nhận; nó không phải một thứ hạng cố định mà mọi người dùng đều nhìn thấy. Truy vấn, thiết bị, quốc gia và thời điểm có thể tạo ra các vị trí khác nhau. Hãy phân đoạn dữ liệu trước khi kết luận.

## 9. Tình huống chẩn đoán: trang có index nhưng không có lượt hiển thị

Một bài hướng dẫn “cách chọn máy lọc không khí cho phòng nhỏ” đã được lập chỉ mục nhưng sau vài tuần vẫn không có lượt hiển thị đáng kể. Đội SEO có thể làm theo quy trình sau:

1. **Xác nhận trạng thái kỹ thuật:** kiểm tra URL Inspection, canonical, `noindex`, mã phản hồi và khả năng truy cập. Nếu URL chưa thực sự được lập chỉ mục, xử lý vấn đề đó trước.
2. **Kiểm tra dữ liệu truy vấn:** xem trang có nhận hiển thị cho truy vấn dài hoặc biến thể từ khóa nào không. Mở rộng khoảng thời gian và kiểm tra bộ lọc.
3. **Kiểm tra ý định:** quan sát kết quả cho các truy vấn liên quan. Người tìm kiếm cần hướng dẫn, bảng so sánh hay danh sách sản phẩm?
4. **Đánh giá nội dung:** bài có nêu tiêu chí diện tích, lưu lượng gió, độ ồn, chi phí bộ lọc và điều kiện sử dụng không? Các con số có nguồn và bối cảnh không?
5. **Kiểm tra cấu trúc và liên kết:** bài có liên kết từ trang chủ đề, danh mục hoặc bài liên quan không? Anchor text có mô tả đúng nội dung không?
6. **Kiểm tra cạnh tranh nội bộ:** website có nhiều trang cùng trả lời một câu hỏi không? Các trang có nội dung chồng lấn hoặc canonical không nhất quán không?
7. **Đánh giá cơ hội hiển thị:** truy vấn có thiên về mua hàng, video hoặc kết quả địa phương không? Trang hướng dẫn có đúng loại nội dung người dùng cần không?
8. **Chọn thay đổi có thể kiểm tra:** cập nhật nội dung, điều chỉnh cấu trúc liên kết hoặc hợp nhất trang khi có bằng chứng. Ghi lại ngày và nhóm truy vấn cần theo dõi.

Không nên ngay lập tức thêm từ khóa hoặc tạo nhiều trang mới. Nếu nhu cầu tìm kiếm thực tế thiên về so sánh sản phẩm, một bài hướng dẫn chung có thể cần được bổ sung bảng so sánh hoặc liên kết đến danh mục phù hợp. Nếu website đã có trang khác đáp ứng tốt hơn, cần xử lý sự chồng lấn thay vì nhân đôi nội dung.

## 10. Những hiểu lầm thường gặp

**“Trang đã được lập chỉ mục thì chắc chắn phải xuất hiện với từ khóa mục tiêu.”**

Lập chỉ mục chỉ cho biết công cụ tìm kiếm đã xử lý và lưu URL hoặc nội dung. Việc URL có được truy xuất cho truy vấn cụ thể còn phụ thuộc mức độ liên quan và hệ thống lựa chọn ứng viên.

**“Truy xuất ứng viên và xếp hạng là cùng một bước.”**

Truy xuất tạo tập tài liệu có khả năng liên quan. Xếp hạng sắp xếp hoặc đánh giá các tài liệu trong tập đó. Hai bước có mục tiêu và chi phí tính toán khác nhau.

**“Xếp hạng cao nghĩa là chắc chắn xuất hiện ở đầu trang.”**

Thứ tự tài liệu web tự nhiên có thể bị ảnh hưởng về vị trí hiển thị bởi bố cục SERP, khối kết quả khác, khử trùng lặp và lựa chọn định dạng. Cần phân biệt vị trí kết quả tự nhiên với vị trí của thành phần trên toàn trang.

**“Chỉ cần thêm dữ liệu có cấu trúc là có rich result.”**

Dữ liệu có cấu trúc giúp mô tả nội dung và có thể tạo điều kiện đủ chuẩn cho một số dạng kết quả. Công cụ tìm kiếm vẫn quyết định có hiển thị hay không theo điều kiện và chính sách của họ.

**“Càng nhiều trang cùng chủ đề thì càng có nhiều cơ hội xếp hạng.”**

Nhiều trang gần trùng lặp có thể làm nội dung chồng lấn, cạnh tranh nội bộ và gây khó khăn cho người dùng. Mỗi trang nên có mục đích và giá trị riêng.

**“CTR giảm chắc chắn là do tiêu đề kém.”**

CTR có thể giảm do thay đổi thành phần SERP, mùa vụ, truy vấn, thiết bị, vị trí hoặc đối thủ. Cần phân tích theo nhóm truy vấn và quan sát kết quả tìm kiếm trước khi sửa tiêu đề.

## 11. Checklist phân tích một trang không đạt hiệu quả tìm kiếm

- [ ] URL có thể được thu thập dữ liệu và trạng thái lập chỉ mục đã được xác minh.
- [ ] Canonical, robots.txt và `noindex` nhất quán với mục tiêu của trang.
- [ ] Trang có khả năng được truy xuất cho nhóm truy vấn mục tiêu theo nội dung và chủ đề.
- [ ] Tiêu đề, heading và nội dung thể hiện rõ chủ đề chính.
- [ ] Trang giải quyết đúng ý định tìm kiếm và cung cấp thông tin đủ sâu.
- [ ] Có liên kết nội bộ từ các trang liên quan và anchor text mô tả rõ.
- [ ] Không có nhiều trang nội bộ chồng lấn cùng nhắm một nhu cầu mà không có lý do rõ.
- [ ] Dữ liệu có cấu trúc hợp lệ và phản ánh đúng nội dung hiển thị nếu được sử dụng.
- [ ] Đã quan sát loại kết quả trên SERP theo thị trường, ngôn ngữ và thiết bị phù hợp.
- [ ] Đã tách CTR, vị trí trung bình, lượt hiển thị và lượt nhấp khi phân tích.
- [ ] Thay đổi được ghi lại cùng giả thuyết, ngày triển khai và chỉ số theo dõi.

## 12. Tự kiểm tra kiến thức

**Câu 1.** Một URL đã được lập chỉ mục. Vì sao URL đó vẫn có thể không xuất hiện cho truy vấn mục tiêu?

**Gợi ý trả lời:** Vì lập chỉ mục và truy xuất ứng viên là hai việc khác nhau. Nội dung có thể không đủ liên quan đến truy vấn, không đáp ứng ý định hoặc không được chọn vào tập ứng viên cho truy vấn đó.

**Câu 2.** Truy xuất ứng viên thường ưu tiên điều gì và vì sao?

**Gợi ý trả lời:** Truy xuất ứng viên cần tìm được tập tài liệu có khả năng liên quan đủ rộng để hạn chế bỏ sót. Các bước sau sẽ đánh giá và sắp xếp sâu hơn.

**Câu 3.** Xếp hạng lại khác xếp hạng ban đầu ở điểm nào?

**Gợi ý trả lời:** Xếp hạng ban đầu thường ưu tiên tốc độ và tín hiệu có thể tính toán nhanh. Xếp hạng lại đánh giá sâu hơn quan hệ giữa truy vấn, nội dung và ngữ cảnh để điều chỉnh thứ tự.

**Câu 4.** Vì sao vị trí của một kết quả trên toàn trang tìm kiếm có thể khác với thứ tự trong danh sách kết quả web tự nhiên?

**Gợi ý trả lời:** Trang kết quả có thể chứa quảng cáo và nhiều thành phần như hình ảnh, video, bản đồ, sản phẩm hoặc câu trả lời nổi bật. Việc lựa chọn và bố trí các thành phần ảnh hưởng vị trí người dùng nhìn thấy.

**Câu 5.** Một trang có lượt hiển thị ổn định nhưng CTR giảm. Bạn cần kiểm tra gì trước khi thay tiêu đề?

**Gợi ý trả lời:** Phân đoạn truy vấn, thiết bị, quốc gia và thời gian; quan sát bố cục SERP, thành phần mới, đối thủ, mùa vụ và mức độ phù hợp của đoạn trích. Sau đó mới xác định tiêu đề có phải nguyên nhân đáng thử nghiệm không.

## 13. Nguồn tham khảo

- **Google Search Central – How Search works:** https://www.google.com/search/howsearchworks/ — giới thiệu cách Google tổ chức, sắp xếp và trình bày thông tin tìm kiếm ở mức khái quát.
- **Google Search Central – Creating helpful, reliable, people-first content:** https://developers.google.com/search/docs/fundamentals/creating-helpful-content — hướng dẫn tạo nội dung hữu ích và đáng tin cậy.
- **Google Search Central – Understand how structured data works:** https://developers.google.com/search/docs/appearance/structured-data/intro-structured-data — vai trò và giới hạn của dữ liệu có cấu trúc.
- **Google Search Central – Control your snippets in search results:** https://developers.google.com/search/docs/appearance/snippet — cách kiểm soát một số nguồn và giới hạn của đoạn trích tìm kiếm.
- **Google Search Console Help:** https://support.google.com/webmasters/ — hướng dẫn báo cáo hiệu suất, kiểm tra URL và trạng thái lập chỉ mục.
- **Introduction to Information Retrieval:** https://nlp.stanford.edu/IR-book/ — tài liệu nền tảng về truy xuất thông tin, chỉ mục đảo, đánh giá và xếp hạng.
- **BM25 and Beyond:** https://doi.org/10.1561/1500000019 — tài liệu tổng quan học thuật về mô hình truy xuất BM25 và các biến thể.

Các nguồn trên có mục đích khác nhau: tài liệu của công cụ tìm kiếm mô tả hướng dẫn và tính năng được công bố; giáo trình truy xuất thông tin giải thích kỹ thuật nền tảng. Không nên suy ra công thức xếp hạng nội bộ hoặc trọng số cụ thể của một công cụ từ mô hình học thuật tổng quát.

## Kết luận

Truy xuất ứng viên tìm những tài liệu có khả năng liên quan từ các chỉ mục và nguồn dữ liệu. Xếp hạng ban đầu nhanh chóng ưu tiên tập ứng viên; xếp hạng lại đánh giá sâu hơn mức độ phù hợp, chất lượng và ngữ cảnh. Lựa chọn kết quả hiển thị quyết định những tài liệu và loại thành phần nào được trình bày, đồng thời xử lý trùng lặp, đa dạng và bố cục trang tìm kiếm. Với SEO, cần kiểm tra lần lượt khả năng crawl/index, mức độ phù hợp với truy vấn, chất lượng nội dung và cách kết quả xuất hiện. Phân biệt đúng các giai đoạn giúp chọn biện pháp cải thiện dựa trên dữ liệu thay vì chỉ điều chỉnh từ khóa hoặc suy luận từ một chỉ số đơn lẻ.
