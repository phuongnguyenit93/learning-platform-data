# Quyền không chịu quyết định hoàn toàn tự động

> **Chương:** Quyền của chủ thể dữ liệu  
> **Module:** SECURITY_DATA_PROTECTION_PRIVACY — bảo vệ quyền riêng tư trên toàn bộ vòng đời dữ liệu cá nhân: xác định mục đích, giảm thu thập, thông báo minh bạch, thực hiện quyền của cá nhân, kiểm soát chia sẻ, lưu giữ, xóa và đánh giá tác động quyền riêng tư.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích khái niệm **quyết định dựa hoàn toàn vào xử lý tự động**, sự khác biệt giữa quyết định tự động, hoạt động lập hồ sơ (profiling) và hệ thống **có sự tham gia thực chất của con người**.
2. Nhận diện những quyết định có thể tạo **hệ quả pháp lý hoặc tác động đáng kể tương tự đối với cá nhân**, thay vì mặc định mọi gợi ý tự động đều thuộc cùng một quyền.
3. Hiểu khung tham chiếu về **quyền không chịu một số quyết định hoàn toàn tự động**, các điều kiện và ngoại lệ có thể áp dụng; tránh biến một quy định thuộc một hệ thống pháp luật thành lời khẳng định chung cho mọi quốc gia.
4. Thiết kế **cơ chế can thiệp của con người, trình bày quan điểm, phản đối/đề nghị xem xét lại** khi quyền và biện pháp bảo vệ liên quan được áp dụng.
5. Kết nối quy trình thực hiện quyền với nguồn dữ liệu, mô hình, điểm quyết định, thông báo, quyền truy cập, lưu giữ/xóa và nhà cung cấp.
6. Kiểm thử xem một quy trình “có người duyệt” có thật sự độc lập, có năng lực và khả năng thay đổi kết quả, hay chỉ là **duyệt tự động mang tính hình thức**.

## 1. Tình huống mở đầu: máy tính từ chối cơ hội học tập

Một nền tảng đào tạo có số lượng lớn học viên. Hệ thống muốn hỗ trợ xử lý đăng ký học bổng, nên sử dụng mô hình dự đoán khả năng hoàn thành khóa học. Mô hình trả điểm từ 0 đến 100 dựa trên kết quả luyện tập, tiến độ, thời điểm truy cập và một số dữ liệu hành vi.

Quy trình ban đầu:

1. Học viên nộp hồ sơ và hoàn thành một bài đánh giá trực tuyến.
2. Phần mềm tính điểm mô hình.
3. Học viên có điểm dưới ngưỡng được tự động nhận email **“Không đủ điều kiện học bổng”**.
4. Tài khoản chuyển sang trạng thái không thể tiếp tục đăng ký đợt đó.
5. Nhân viên phụ trách chỉ xem danh sách kết quả sau khi email được gửi; không có quyền sửa hoặc xem lại từng trường hợp.

Người học phản hồi rằng dữ liệu tiến độ bị sai vì họ học ngoại tuyến. Bộ phận hỗ trợ trả lời: “Máy đã quyết định, không ai can thiệp được.”

Đây là tình huống đặt ra câu hỏi lớn về **quyền của chủ thể dữ liệu, minh bạch và trách nhiệm của quyết định tự động**. Quyền cụ thể phụ thuộc khung pháp luật áp dụng, nhưng xét về thiết kế, quy trình đã tạo rủi ro: một tín hiệu dự đoán chưa chắc chắn trực tiếp làm mất một cơ hội quan trọng mà cá nhân không có cơ chế được xem xét lại.

Không phải cứ sử dụng mô hình học máy là sai. Vấn đề nằm ở **mục đích, điều kiện xử lý, hệ quả, mức độ tự động hóa, các biện pháp bảo vệ và khả năng giải trình**.

## 2. Ba khái niệm cần phân biệt

### 2.1. Xử lý tự động

**Xử lý tự động (automated processing)** là việc dữ liệu được phần mềm xử lý theo quy tắc, thuật toán hoặc mô hình, có thể không cần người thao tác ở từng bước. Ví dụ:

- Tự lưu bài đã hoàn thành để hiển thị tiến độ.
- Tự lọc thư rác hoặc phát hiện bất thường để tạo cảnh báo.
- Tự sắp xếp bài học đề xuất.
- Tự tính điểm theo đáp án trắc nghiệm.

Việc xử lý tự động **không tự động đồng nghĩa** với một quyết định thuộc phạm vi quyền không chịu quyết định hoàn toàn tự động. Cần xét **đầu ra được dùng làm gì, ai quyết định cuối cùng và hệ quả đối với cá nhân**.

### 2.2. Lập hồ sơ (profiling)

**Profiling** là cách xử lý dữ liệu tự động để đánh giá hoặc dự đoán một số khía cạnh liên quan đến cá nhân, chẳng hạn sở thích, hiệu suất, hành vi, độ tin cậy hoặc nhu cầu hỗ trợ.

Ví dụ, mô hình suy ra **“người học có nguy cơ bỏ dở khóa”** từ lịch sử hoạt động. Kết quả này có thể là dữ liệu cá nhân khi gắn với tài khoản, và có thể sai hoặc thiếu ngữ cảnh.

Không phải hoạt động profiling nào cũng trực tiếp tạo ra một quyết định đáng kể. Nhưng hoạt động profiling vẫn phải được quản trị theo mục đích, cơ sở xử lý, tính cần thiết, quyền riêng tư và những nghĩa vụ khác có liên quan.

### 2.3. Quyết định dựa hoàn toàn vào xử lý tự động

Trong một quy trình **hoàn toàn tự động (solely automated)**, quyết định có hệ quả đối với cá nhân được đưa ra từ việc xử lý tự động **mà không có sự tham gia quyết định thực chất của con người**.

Ví dụ:

- Hệ thống tự động từ chối hồ sơ và gửi kết quả có hiệu lực ngay.
- Bộ quy tắc tự động ngăn người dùng tiếp cận một dịch vụ quan trọng.
- Một điểm mô hình tự động thay đổi mức phí hoặc một quyền lợi có tác động đáng kể.

Nếu nhân viên chỉ đóng dấu “Đã duyệt” mà **không có khả năng đánh giá độc lập, xem ngữ cảnh hoặc sửa kết quả**, sự hiện diện của con người không nhất thiết làm quy trình trở thành quyết định có sự can thiệp thực chất.

### 2.4. Bảng so sánh

| Tình huống | Xử lý tự động? | Có profiling? | Quyết định hoàn toàn tự động có tác động đáng kể? |
| --- | --- | --- | --- |
| Hệ thống lưu bài vừa hoàn thành | Có | Thường không | Thường không |
| Trang học gợi ý một bài ôn nhưng người học tùy chọn bỏ qua | Có | Có thể có | Thường không, nhưng xem bối cảnh |
| Mô hình dự đoán nhu cầu hỗ trợ, chỉ hiện cho cố vấn để cân nhắc | Có | Có | Phụ thuộc việc cố vấn có đánh giá thực chất và tác động cuối |
| Hệ thống tự từ chối học bổng dựa trên điểm mô hình, không có người xem lại | Có | Có thể có | Có khả năng thuộc nhóm cần đánh giá rất kỹ |
| Hệ thống tự tính phí dịch vụ khác nhau theo hồ sơ cá nhân | Có | Có thể có | Tùy mức hệ quả và phạm vi pháp luật |
| Thuật toán cảnh báo gian lận, người có thẩm quyền điều tra trước khi quyết định | Có | Có thể có | Phải kiểm tra chất lượng đánh giá của con người, không chỉ sơ đồ |

Bảng này là **công cụ phân loại rủi ro để thảo luận**, không phải phán quyết pháp lý cho từng tình huống. Mức tác động và cách áp dụng quyền cần được đối chiếu với luật và sự kiện cụ thể.

## 3. Quyền được hiểu thế nào trong một khung pháp lý điển hình?

Một khung tham chiếu được biết đến rộng rãi là **Điều 22 Quy định chung về bảo vệ dữ liệu của Liên minh châu Âu (GDPR)**. Trong phạm vi GDPR áp dụng, điều khoản này đề cập quyền không phải chịu **quyết định chỉ dựa trên xử lý tự động, bao gồm profiling, tạo ra hệ quả pháp lý hoặc ảnh hưởng đáng kể tương tự đến cá nhân**, cùng những ngoại lệ và biện pháp bảo vệ cụ thể.

Ba điều kiện cần được phân tích **cùng nhau**:

1. Có **một quyết định** về cá nhân, chứ không chỉ một phép tính nội bộ không được sử dụng.
2. Quyết định **chỉ dựa trên xử lý tự động**, xét theo thực chất của toàn bộ quy trình.
3. Quyết định tạo **hệ quả pháp lý hoặc ảnh hưởng đáng kể tương tự** tới cá nhân.

**Không được suy rộng:** “Ở mọi quốc gia, cá nhân luôn có quyền từ chối mọi thuật toán” hoặc “một chatbot đưa ra gợi ý là hành vi bị cấm”. Những kết luận đó không phản ánh đúng các ngưỡng và điều kiện của khung tham chiếu.

### 3.1. Hệ quả pháp lý là gì?

Hệ quả pháp lý có thể liên quan đến việc làm phát sinh, thay đổi hoặc ảnh hưởng đến vị thế pháp lý hay quyền/nghĩa vụ của cá nhân trong hoàn cảnh cụ thể.

Một ví dụ đào tạo là quyết định tự động làm người học mất quyền tham gia một chương trình theo điều kiện có hiệu lực pháp lý phù hợp. Không nên tự gọi mọi thay đổi trên giao diện là hệ quả pháp lý.

### 3.2. Ảnh hưởng đáng kể tương tự là gì?

Ngay cả khi không phải hệ quả pháp lý theo nghĩa hẹp, quyết định vẫn có thể ảnh hưởng mạnh đến hoàn cảnh, hành vi, lựa chọn hoặc cơ hội của một người. Ví dụ cần đánh giá:

- Bị từ chối hoặc mất cơ hội tiếp cận việc làm, giáo dục, tài chính hoặc dịch vụ quan trọng.
- Mức phí hoặc điều kiện tiếp cận thay đổi đáng kể.
- Quyết định có thể gây tác động sâu sắc hoặc lâu dài tới một cá nhân.
- Trường hợp người dễ bị tổn thương có thể chịu hậu quả mạnh hơn từ cùng một hình thức xử lý.

**Mức “đáng kể” không thể suy ra chỉ từ loại công nghệ.** Một đề xuất bài ôn thường có tác động khác với tự động loại ứng viên khỏi chương trình học bổng; nhưng ngay cả bộ gợi ý cũng có thể trở nên đáng kể nếu dùng để hạn chế cơ hội mà người dùng không thể bỏ qua.

### 3.3. Xét toàn bộ chuỗi quyết định

Một mô hình có thể chỉ trả score, trong khi hệ thống khác dùng score đó để quyết định. Phải đánh giá **ai tạo score, ai dựa vào score, có mức phụ thuộc quyết định tới đâu và ai có cơ hội kiểm tra thật**.

Đặt tên “chỉ là công cụ tư vấn” không đủ nếu kết quả thực tế của score được dùng làm điều kiện quyết định cuối cùng. Tương tự, việc thuê nhà cung cấp tính điểm không tự loại bỏ trách nhiệm xem xét quy trình và quyền của cá nhân.

## 4. Ngoại lệ và bảo vệ: đừng tuyên bố quyền là tuyệt đối

Trong **phạm vi GDPR Điều 22** áp dụng, có những trường hợp mà quyết định thuộc phạm vi Điều 22(1) có thể được cho phép theo Điều 22(2), như trường hợp:

1. Cần thiết để giao kết hoặc thực hiện hợp đồng giữa cá nhân và bên kiểm soát dữ liệu.
2. Được pháp luật Liên minh hoặc quốc gia thành viên có áp dụng cho bên kiểm soát dữ liệu cho phép, kèm các biện pháp thích hợp bảo vệ quyền, tự do và lợi ích hợp pháp.
3. Dựa trên **sự đồng ý rõ ràng (explicit consent)** của cá nhân theo điều kiện tương ứng.

**Đây không phải ba lời miễn trừ tự động.** Điều kiện “cần thiết” phải được chứng minh theo bối cảnh; một điều khoản hợp đồng tự đặt ra không tự làm cho việc tự động hóa trở nên cần thiết. Một ô checkbox cũng không tự bảo đảm sự đồng ý rõ ràng hợp lệ. Ngoại lệ dựa vào pháp luật phải kiểm tra quy phạm cụ thể cùng các biện pháp bảo vệ.

Theo cấu trúc Điều 22(3) GDPR, trong những trường hợp tại khoản 2 điểm (a) và (c), bên kiểm soát phải thực hiện biện pháp thích hợp, ít nhất gồm **quyền có sự can thiệp của con người, trình bày quan điểm và phản đối/tranh luận về quyết định**. Đối với các trường hợp dựa trên pháp luật tại khoản 2 điểm (b), biện pháp bảo vệ được xác định theo các yêu cầu tương ứng của luật cho phép.

Đối với **những nhóm dữ liệu đặc biệt** trong phạm vi Điều 22(4) và các điều kiện liên quan của GDPR, có hạn chế và yêu cầu bổ sung. Không thể tự kết luận rằng sự đồng ý thông thường hoặc một cơ sở xử lý chung luôn đủ.

### 4.1. Đọc ngoại lệ đúng cách

| Câu hỏi | Vì sao quan trọng? |
| --- | --- |
| Luật nào áp dụng cho bên xử lý và cá nhân? | Tránh mang quy định một nơi áp cho mọi hệ thống |
| Quyết định có thuộc ngưỡng “chỉ tự động + hệ quả đáng kể” không? | Tránh nhầm mọi thuật toán với một quyết định bị hạn chế |
| Nếu thuộc ngưỡng, trường hợp được phép nào thực sự phù hợp? | Không dùng “chúng tôi kinh doanh hợp pháp” thay cho điều kiện cụ thể |
| Có nhóm dữ liệu đặc biệt hay hoàn cảnh cần bảo vệ tăng cường không? | Điều kiện có thể nghiêm ngặt hơn |
| Biện pháp bảo vệ nào phải được thực hiện? | Một cơ sở được phép không có nghĩa được bỏ quyền và biện pháp liên quan |
| Có dữ liệu, mục đích hoặc bên nhận mới không? | Thay đổi thực tế có thể đòi hỏi đánh giá lại |

**Lưu ý pháp lý:** đây là phần giải thích khung tham chiếu, không phải ý kiến pháp lý. Quy định về quyền, ngoại lệ, thời hạn và thủ tục có thể khác theo hệ thống pháp luật và hoàn cảnh. Với Việt Nam hoặc các nơi khác, cần thẩm định quy định hiện hành, văn bản hướng dẫn và lĩnh vực liên quan trước khi tạo cam kết.

## 5. Khi nào “có người trong quy trình” là can thiệp thực chất?

Một con người xuất hiện trên sơ đồ không tự biến quyết định thành quyết định có đánh giá của con người. Cần xác minh **thực chất quyền hạn, thông tin và cách hoạt động**.

### 5.1. Năm dấu hiệu của việc xem xét có ý nghĩa

1. **Được tham gia trước khi quyết định có hiệu lực**, khi cần để quyết định không còn hoàn toàn tự động, hoặc có quy trình can thiệp phù hợp với quyền và biện pháp bảo vệ áp dụng.
2. **Có khả năng hiểu** dữ liệu đầu vào, ý nghĩa điểm dự đoán, giới hạn mô hình và hoàn cảnh cá nhân.
3. **Được tiếp cận bằng chứng phù hợp** và có thời gian đánh giá, không bị ép duyệt hàng loạt.
4. **Có thẩm quyền thực tế** để giữ nguyên, sửa, hủy hoặc chuyển xử lý một quyết định.
5. **Thực hiện xét đoán độc lập**, giải thích được lý do và không mặc nhiên làm theo đề xuất của máy.

Hai quy trình cần phân biệt:

- **Con người quyết định thực chất trước khi có quyết định cuối:** có thể làm thay đổi việc đánh giá quy trình “chỉ tự động”, tùy thực tế.
- **Quyết định đã tự động có hiệu lực rồi người dùng mới được yêu cầu xem xét:** cơ chế này có thể là biện pháp bảo vệ hoặc quyền liên quan, nhưng **không tự chứng minh** quyết định ban đầu không hoàn toàn tự động.

### 5.2. “Rubber-stamping” — phê duyệt hình thức

Ví dụ một dashboard hiển thị hàng nghìn hồ sơ, chỉ có nút **Duyệt tất cả**, người phụ trách không thấy dữ liệu nguồn, không được bác bỏ mô hình và bị đánh giá hiệu suất theo số lượng duyệt. Người đó hiện diện nhưng không thực hiện **đánh giá độc lập**.

Các tín hiệu cần kiểm tra:

| Dấu hiệu | Rủi ro |
| --- | --- |
| Tỷ lệ chấp thuận đề xuất gần như tuyệt đối | Có thể cần xem xét có đang tự động làm theo model không; không tự kết luận từ metric |
| Người duyệt không xem được căn cứ | Khó kiểm tra tính chính xác và ngữ cảnh |
| Không có nút điều chỉnh kết quả | Không có khả năng can thiệp thực tế |
| Không có thời gian hoặc hướng dẫn đánh giá | Dễ duyệt theo thói quen |
| Hệ thống gửi email từ chối trước khi người duyệt xem | Quyết định đã phát sinh ở bước tự động |
| Không ghi nhận lý do sửa/bác bỏ | Khó giải trình và cải tiến |

Không nên đặt chỉ tiêu cứng rằng “cứ sửa ít nhất 5% quyết định là có human review”. Một quy trình có ý nghĩa được chứng minh qua **khả năng và thực tế đánh giá từng trường hợp**, không phải tỷ lệ sửa máy móc.

### 5.3. Minh bạch cho người được giao duyệt

Nhân viên xét duyệt cần hiểu:

- Mục đích cho phép của mô hình và **các cách dùng bị cấm**.
- Đầu vào nào có thể sai, trễ hoặc thiếu.
- Ý nghĩa của score, ngưỡng, false positive/negative và độ tin cậy.
- Cách xác minh bằng chứng khác và tiếp nhận bối cảnh người học.
- Phạm vi quyền xem dữ liệu, biện pháp bảo vệ quyền riêng tư.
- Cách ghi nhận kết luận độc lập và trường hợp cần chuyển tuyến.

Chỉ đào tạo “nếu model trả RED thì từ chối” không phải hướng dẫn kiểm tra độc lập.

## 6. Quy trình thực hiện quyền và xem xét lại quyết định

Khi một cá nhân cho rằng mình chịu ảnh hưởng bởi quyết định tự động, tổ chức cần có cách **tiếp nhận, phân loại, xác minh, giải quyết và phản hồi** theo phạm vi quyền áp dụng.

### 6.1. Sơ đồ quy trình

~~~~mermaid
flowchart TD
    A[Cá nhân yêu cầu giải thích / xem xét] --> B[Tiếp nhận qua kênh phù hợp]
    B --> C[Xác minh người yêu cầu ở mức cần thiết]
    C --> D[Nhận diện quyết định, phiên bản, tác động]
    D --> E{Có thuộc phạm vi quyền / yêu cầu không?}
    E -->|Chưa rõ| F[Đánh giá phạm vi pháp lý và thực tế]
    F --> E
    E -->|Không thuộc| G[Giải thích phạm vi và quyền khác liên quan]
    E -->|Thuộc / cần thực hiện biện pháp| H[Tạm bảo vệ trạng thái khi phù hợp]
    H --> I[Đánh giá độc lập bởi người có thẩm quyền]
    I --> J[Tiếp nhận quan điểm và chứng cứ bổ sung]
    J --> K[Giữ / sửa / hủy / chuyển quyết định]
    K --> L[Đồng bộ kết quả tới hệ thống liên quan]
    L --> M[Phản hồi và ghi nhận ở mức cần thiết]
~~~~

Không phải mọi yêu cầu đều phải đi đúng sơ đồ này; thời hạn, trình tự, ngoại lệ và nghĩa vụ phản hồi tùy khung pháp lý. Đây là **quy trình thiết kế tham khảo**, không phải một chuẩn thời gian pháp lý cố định.

### 6.2. Phân loại đúng yêu cầu

Một thông điệp **“Hệ thống đánh dấu tôi không đủ điều kiện”** có thể liên quan đến nhiều quyền hoặc tác vụ:

| Nội dung yêu cầu | Luồng cần xem xét |
| --- | --- |
| “Tôi muốn biết quyết định dùng dữ liệu gì.” | Minh bạch, tiếp cận thông tin, giải thích phù hợp |
| “Trạng thái bài học của tôi bị ghi sai.” | Kiểm tra độ chính xác, sửa dữ liệu và tính lại kết quả khi cần |
| “Tôi muốn người có thẩm quyền xem xét.” | Phân loại quyền/biện pháp bảo vệ liên quan đến quyết định tự động |
| “Tôi phản đối cách dùng dữ liệu này.” | Xem xét quyền phản đối hoặc hạn chế theo cơ sở và luật áp dụng |
| “Tôi đã rút đồng ý cho mục đích X.” | Kiểm tra hoạt động dựa vào đồng ý và tác động của rút lại |
| “Tôi muốn xóa thông tin liên quan.” | Xác định điều kiện, phạm vi, ngoại lệ và nơi dữ liệu tồn tại |

Các yêu cầu có thể được **xử lý phối hợp**, không nên buộc cá nhân phải biết trước tên điều luật hoặc chọn đúng thuật ngữ mới được hỗ trợ.

### 6.3. Xác minh danh tính nhưng không thu quá mức

Tổ chức cần tránh tiết lộ kết quả hoặc hồ sơ của người khác cho người yêu cầu không có quyền. Tuy nhiên, cũng không nên yêu cầu giấy tờ nhạy cảm mặc định cho mọi câu hỏi đơn giản.

Phương pháp xác minh cần **tương xứng với rủi ro và thông tin đã có**, dùng kênh tài khoản an toàn khi phù hợp, quản trị dữ liệu xác minh và tránh tạo bản sao không cần thiết.

### 6.4. Phản hồi có giá trị thực tế

Một phản hồi chỉ nói “hệ thống đã xử lý đúng thuật toán” là không đủ để người học biết điều gì đã xảy ra. Tùy quyền và hoàn cảnh, câu trả lời có thể cần:

- Xác định quyết định và tác động.
- Mô tả loại dữ liệu và yếu tố liên quan ở mức có ý nghĩa.
- Cho biết liệu dữ liệu nguồn nào đã được sửa hoặc bổ sung.
- Nêu kết quả xem xét thực chất và những thay đổi đã thực hiện.
- Giải thích các giới hạn, ngoại lệ hoặc bước tiếp theo theo quy trình liên quan.

Không mặc định phải cung cấp toàn bộ mã nguồn, bí mật thương mại hoặc dữ liệu của cá nhân khác. Việc hạn chế thông tin phải đánh giá theo nghĩa vụ và quyền áp dụng, không lấy lý do “mô hình bí mật” để tránh mọi giải thích cần thiết.

## 7. Privacy by Design: giảm nguy cơ trước khi quyết định được tạo

Thực hiện quyền không nên chỉ là xử lý khiếu nại sau khi đã gây hậu quả. Thiết kế từ đầu có thể giảm số quyết định đáng kể không cần thiết dựa hoàn toàn vào máy.

### 7.1. Đặt câu hỏi trước khi tự động hóa

1. **Mục đích:** tại sao phải ra quyết định và mục đích nào được phép?
2. **Tính cần thiết:** có thể sử dụng mô hình để gợi ý hỗ trợ mà không tự từ chối quyền lợi?
3. **Dữ liệu:** nguồn, trường, độ chính xác, tính nhạy cảm và dữ liệu suy luận?
4. **Hệ quả:** mất cơ hội, bị hạn chế dịch vụ, tác động dài hạn hoặc đến nhóm dễ bị tổn thương?
5. **Cơ sở và điều kiện:** hoạt động xử lý và quyết định có được phép theo luật áp dụng không?
6. **Tham gia của con người:** có cần và có thể thiết kế đánh giá độc lập trước quyết định?
7. **Minh bạch:** cá nhân biết mô hình tham gia ở mức nào và kết quả ảnh hưởng thế nào?
8. **Cơ chế phản hồi:** cách kiểm tra dữ liệu sai, trình bày quan điểm và yêu cầu xem xét?
9. **Lưu giữ:** input, score, log, queue, bản xuất và model artifact được quản trị ra sao?
10. **Giám sát:** ai đo tác động, sai lệch và trường hợp sử dụng sai?

### 7.2. Thay đổi kiến trúc để giảm rủi ro

**Thiết kế ban đầu:**

~~~~mermaid
flowchart LR
    A[Hồ sơ học viên] --> B[Mô hình tính score]
    B --> C{Dưới ngưỡng?}
    C -->|Có| D[Tự từ chối học bổng]
    C -->|Không| E[Tự chấp nhận]
    D --> F[Email / đổi trạng thái tài khoản]
    E --> F
~~~~

**Thiết kế có điểm kiểm soát trước quyết định cuối:**

~~~~mermaid
flowchart TD
    A[Hồ sơ học viên] --> B[Kiểm tra dữ liệu và mục đích]
    B --> C[Mô hình đề xuất / cảnh báo]
    C --> D[Hồ sơ xem xét có bằng chứng phù hợp]
    D --> E[Người có thẩm quyền đánh giá độc lập]
    E --> F{Quyết định có căn cứ}
    F -->|Chấp nhận| G[Thông báo kết quả]
    F -->|Yêu cầu bổ sung| H[Thu thập thông tin cần thiết theo quy trình]
    H --> E
    F -->|Từ chối| I[Thông báo lý do và kênh xem xét]
    G --> J[Ghi nhận / kiểm soát vòng đời]
    I --> J
~~~~

Sơ đồ thứ hai **chưa tự chứng minh tuân thủ**. Cần xác minh quyền hạn, thời gian đánh giá, chất lượng dữ liệu, điều kiện pháp lý và tác động thực tế; một người duyệt không có khả năng làm khác mô hình vẫn chỉ mang tính hình thức.

### 7.3. Giới hạn dữ liệu và quyền truy cập

Để ra quyết định về học bổng, hệ thống không nên mặc định đọc toàn bộ log, vị trí, nội dung tin nhắn và dữ liệu đời sống riêng tư chỉ vì chúng có thể tương quan với kết quả học. Hãy xác định **trường cần thiết và tương xứng**, giới hạn quyền theo mục đích và cân nhắc tác động của đặc trưng gián tiếp (proxy).

Việc nhân viên được xem hồ sơ để xét duyệt **không mặc nhiên cấp quyền** tải toàn bộ dữ liệu của nhiều học viên hoặc dùng score cho tiếp thị.

## 8. Kiến trúc kỹ thuật: tách dự đoán khỏi quyết định có hiệu lực

Một lựa chọn kỹ thuật quan trọng là tách **prediction** (tín hiệu mô hình) khỏi **decision** (hành động cuối có tác động). Việc tách này giúp quản lý mục đích, trách nhiệm, quyền truy cập và cơ chế xem xét.

### 8.1. Các thành phần tham khảo

| Thành phần | Trách nhiệm | Kiểm soát nên có |
| --- | --- | --- |
| **Nguồn dữ liệu** | Lưu tiến độ/hồ sơ đáng tin cậy | Kiểm tra chất lượng, quyền sửa và lịch sử thay đổi |
| **Feature pipeline** | Tạo đặc trưng phục vụ mục đích | Giảm dữ liệu, nguồn gốc, phiên bản và độ trễ |
| **Model service** | Tạo tín hiệu dự đoán | Giới hạn người gọi, giải thích giới hạn, model version |
| **Decision service** | Xác định việc nào được thực thi | Chính sách riêng về mục đích, ngưỡng, điều kiện và human review |
| **Human review workspace** | Trình bày dữ liệu phù hợp cho người xét | Quyền độc lập, bằng chứng, khả năng sửa/hủy và audit |
| **Rights request service** | Tiếp nhận yêu cầu liên quan | Xác minh tương xứng, phân loại, theo dõi, thời hạn theo luật |
| **Notification service** | Thông tin kết quả và kênh thực hiện quyền | Không gửi quyết định khi chưa qua điểm phê duyệt cần thiết |
| **Audit/evidence store** | Lưu bằng chứng cần thiết về hoạt động | Giới hạn PII, quyền truy cập và retention |

### 8.2. Mẫu chính sách minh họa

~~~~yaml
decision_policy:
  id: scholarship_eligibility
  version: draft-v1
  purpose: assess_scholarship_application
  model_role: advisory_signal_only
  prohibited_uses:
    - publish_risk_score
    - target_unrelated_marketing
    - auto_reject_without_required_review
  final_action:
    requires_independent_reviewer: true
    reviewer_must_have_override_authority: true
    applicant_feedback_channel: required
  data_constraints:
    minimize_features: true
    source_correction_workflow: required
  checks:
    legal_basis_and_automated_decision_assessment: pending
    rights_safeguards_review: pending
    impact_assessment: pending
    retention_review: pending
    runtime_verification: pending
  publication_status: draft_not_approved
~~~~

Đây là **mẫu quản trị**, không phải cấu hình của một phần mềm có sẵn, cũng không phải bằng chứng rằng một hệ thống đã đáp ứng pháp luật. Các mục **pending** cần được xác minh trước khi phát hành.

### 8.3. Pseudocode không để model trực tiếp thực thi từ chối

~~~~python
def assess_application(application_ref, actor_context):
    application = trusted_application_store.load(application_ref)
    features = approved_feature_service.get_for_purpose(
        application=application,
        purpose="assess_scholarship_application",
    )

    prediction = model_service.predict(features)

    # Score được ghi nhận là tín hiệu, không tự làm mất quyền lợi.
    case = review_queue.create(
        application_ref=application_ref,
        model_version=prediction.model_version,
        suggested_signal=prediction.signal,
        evidence_refs=features.source_refs,
    )

    # Chưa gửi email từ chối, chưa thay đổi trạng thái cuối.
    return {"status": "awaiting_meaningful_review",
            "review_case_ref": case.reference}


def finalize_after_review(review_case_ref, reviewer, decision):
    case = review_queue.load(review_case_ref)
    assert_authorized_independent_reviewer(reviewer, case)
    assert_recorded_reasoning_and_evidence(decision)

    final = decision_service.commit_after_review(case, decision)
    notification_service.send_result_with_relevant_information(final)
    return final
~~~~

Đây là **mã giả minh họa ý tưởng**, không dùng trực tiếp trong sản xuất. Một hệ thống thật còn cần đánh giá pháp lý, bảo vệ dữ liệu, xử lý đồng thời, quyền truy cập, kiểm soát lỗi, xác minh vai trò, audit, chống gian lận và cơ chế sửa quyết định.

## 9. Minh bạch và khả năng giải thích đối với cá nhân

Nếu hệ thống có một quy trình tự động hóa ảnh hưởng đến người dùng, thông tin dễ hiểu nên được cung cấp phù hợp với nghĩa vụ và bối cảnh:

- Hoạt động xử lý nào có tự động hóa, và **quyết định hoặc tác động** là gì?
- Các loại dữ liệu hoặc tín hiệu có liên quan đến quyết định?
- Quy trình có người đánh giá ở đâu, trước hay sau quyết định?
- Những yếu tố chính của logic và giới hạn mô hình có thể giải thích ở mức có ý nghĩa?
- Người dùng có thể liên hệ, bổ sung thông tin, sửa dữ liệu hoặc yêu cầu xem xét thế nào?
- Thông tin được chia sẻ cho ai, giữ trong thời gian/tiêu chí nào?

Trong phạm vi GDPR, một số nghĩa vụ thông tin và quyền tiếp cận về hoạt động ra quyết định tự động thuộc các điều khoản liên quan như Điều 13, 14, 15; cần đọc cùng phạm vi, điều kiện và cách diễn giải hiện hành, **không tự suy rằng luôn phải cung cấp mã nguồn thuật toán**.

### 9.1. Ví dụ câu chưa đủ minh bạch

> “Hồ sơ của bạn bị từ chối do điểm AI thấp. Kết quả là cuối cùng.”

Câu này không nêu mục đích sử dụng, loại dữ liệu, phạm vi tác động hay kênh phản hồi. Tuyên bố “cuối cùng” có thể mâu thuẫn với quyền hoặc biện pháp bảo vệ khi chúng được áp dụng.

### 9.2. Ví dụ cách thông tin để tiếp tục thẩm định

> “Hồ sơ của bạn đã được đánh giá trong quy trình xét học bổng. Hệ thống có dùng một tín hiệu dự đoán từ dữ liệu học tập để hỗ trợ việc xem xét; tín hiệu này có thể không phản ánh đầy đủ hoàn cảnh của bạn. Bạn có thể tìm hiểu cách gửi thông tin bổ sung hoặc đề nghị người có thẩm quyền xem xét kết quả qua kênh được công bố.”

Đoạn này **chỉ phù hợp nếu đúng quy trình thật**. Nếu máy tự từ chối mà không có người đánh giá, không thể viết “hỗ trợ việc xem xét” để che tính tự động. Nếu có nghĩa vụ thông báo cụ thể khác, phải cung cấp đầy đủ theo phạm vi áp dụng.

### 9.3. Giải thích không phải hợp lý hóa sau kết quả

Một mô hình học máy có thể dùng hàng chục biến, một số biến tương quan và một ngưỡng phân loại. Câu “bạn bị từ chối vì thiếu nỗ lực” có thể chỉ là suy đoán của người viết, không phải giải thích trung thực.

Phải phân biệt:

- **Dữ liệu quan sát:** một số bài chưa có trạng thái hoàn thành.
- **Suy luận:** mô hình dự đoán khả năng cần hỗ trợ.
- **Quyết định:** hồ sơ được chấp nhận, từ chối hay yêu cầu bổ sung.
- **Lý do con người:** đánh giá độc lập dựa trên tiêu chí được phép.

Tương quan giữa việc đăng nhập muộn và kết quả không chứng minh hành vi đăng nhập muộn **gây ra** việc học kém. Không dùng thông báo để quy kết phẩm chất hoặc động cơ cho cá nhân.

## 10. Quản lý dữ liệu và bản sao khi xem xét lại

Quyết định cuối thường không chỉ nằm trong bảng hồ sơ gốc. Một số bản tồn tại ở:

- Bảng tiến độ, kết quả bài luyện và dữ liệu nhập.
- Feature store, tập dữ liệu huấn luyện hoặc dữ liệu phân tích.
- Model output, decision log, bảng trạng thái eligibility.
- Cache gợi ý, search index hoặc report cho giảng viên.
- Message queue, retry, dead-letter queue và event history.
- Email thông báo, bản xuất CSV, BI và kho của nhà cung cấp.
- Bản sao lưu và snapshot phục hồi.

Khi người học cung cấp dữ liệu sửa sai, phải xem xét **bản nào cần tính lại, hủy hiệu lực, thu hồi hoặc hạn chế dùng**, không chỉ cập nhật một trường trong hồ sơ.

### 10.1. Tránh tái tạo quyết định cũ (decision resurrection)

Giả sử người học đã được người xét duyệt khôi phục quyền tham gia, nhưng một consumer replay sự kiện **“model score thấp”** và tự đặt lại trạng thái **REJECTED**.

Biện pháp thiết kế có thể bao gồm:

1. Tách event **ModelScoreComputed** khỏi event **FinalDecisionCommitted**.
2. Chỉ dịch vụ ra quyết định có quyền thay đổi trạng thái có hiệu lực theo chính sách.
3. Lưu version và tính hợp lệ của quyết định, chặn event cũ ghi đè bản mới.
4. Xác định cách đồng bộ cache, báo cáo và bên nhận khi kết quả bị đảo ngược.
5. Thử replay, retry, phục hồi backup và race condition bằng dữ liệu kiểm thử.

Không cần lưu vĩnh viễn toàn bộ hồ sơ để chống tái tạo. Dữ liệu trạng thái tối thiểu phục vụ tính toàn vẹn cũng phải có mục đích, quyền truy cập và thời hạn phù hợp.

### 10.2. Audit có ích nhưng không được tạo thêm rủi ro

Một bản ghi audit có thể gồm: mã hồ sơ, mã quyết định, actor tham gia, model/policy version, trạng thái, thời điểm và lý do ở mức cần thiết. Tránh mặc định ghi mọi nội dung tự do, dữ liệu nhạy cảm hoặc toàn bộ feature vào log.

~~~~json
{
  "event": "decision_review_completed",
  "case_ref": "case-example-014",
  "decision_ref": "decision-example-07",
  "reviewer_ref": "reviewer-example-2",
  "policy_version": "review-policy-v2",
  "model_version": "model-v4",
  "outcome": "amended",
  "reason_category": "source_data_corrected",
  "recorded_at": "2026-11-30T09:00:00+07:00"
}
~~~~

Các mã tham chiếu vẫn có thể liên kết với cá nhân, nên đây **không phải dữ liệu ẩn danh**. Nhật ký phải được bảo vệ, chỉ giữ mức đủ chứng minh và xử lý theo nghĩa vụ áp dụng.

## 11. Đánh giá sai lệch và tác động của quy trình

Hậu quả không chỉ phát sinh khi mô hình bị xâm nhập. Quyết định tự động có thể gây hại vì **dữ liệu thiếu chính xác, nhãn sai, biến thay thế cho đặc điểm nhạy cảm, ngưỡng tùy tiện hoặc dùng sai mục đích**.

### 11.1. Ví dụ accuracy gây hiểu nhầm

Giả sử trong 1.000 người học có 50 người cần hỗ trợ theo nhãn đánh giá. Một mô hình luôn dự đoán **không ai cần hỗ trợ** đạt accuracy 95% nhưng bỏ sót cả 50 trường hợp.

Vì thế, việc đánh giá nên cân nhắc:

| Thước đo/kiểm tra | Câu hỏi |
| --- | --- |
| **Precision** | Trong số bị đánh dấu, bao nhiêu trường hợp phù hợp với nhãn kiểm chứng? |
| **Recall** | Trong số thực sự thuộc nhóm cần phát hiện, bao nhiêu người được phát hiện? |
| **False positive** | Ai có thể bị từ chối hoặc gắn nhãn sai? |
| **False negative** | Ai có thể bị bỏ sót cơ hội hỗ trợ? |
| **Calibration** | Điểm xác suất đã được hiệu chỉnh và phản ánh đúng tần suất thực tế chưa? |
| **Hiệu năng theo nhóm** | Kết quả có khác biệt đáng kể trong những nhóm hoặc điều kiện sử dụng không? |
| **Data drift** | Dữ liệu hiện tại có khác dữ liệu huấn luyện khiến kết quả kém đi không? |
| **Nhãn chuẩn** | Định nghĩa “thành công”, “rủi ro” có hợp lý và không tự tạo sai lệch không? |

Một score **80/100** không tự có nghĩa “80% chắc chắn người học sẽ thất bại”. Ý nghĩa phụ thuộc định nghĩa điểm, cách hiệu chỉnh, dữ liệu và mục đích.

### 11.2. Người bị ảnh hưởng cần được xem xét theo bối cảnh

Một người học không thường xuyên đăng nhập có thể học ngoại tuyến, làm việc theo ca hoặc gặp vấn đề kết nối. Sử dụng khung giờ truy cập, loại thiết bị hoặc khu vực địa lý có thể tạo proxy cho hoàn cảnh cá nhân.

Những yếu tố đó cần được đánh giá **tính cần thiết, công bằng và độ chính xác** trước khi ảnh hưởng đến quyền lợi. “Không thu trường nhạy cảm” không tự chứng minh mô hình không gây bất lợi cho nhóm người được bảo vệ.

## 12. Bài toán pháp lý và đánh giá tác động

Trong một hệ thống có quyết định tự động đáng kể, việc đánh giá tác động quyền riêng tư (PIA/DPIA khi phù hợp) nên xem cả **vòng đời dữ liệu lẫn quyền được xem xét**.

| Khía cạnh | Câu hỏi | Tài liệu/bằng chứng có thể cần |
| --- | --- | --- |
| Mục đích | Quyết định phục vụ mục đích gì, có bị sử dụng tiếp không? | Danh mục mục đích, chính sách truy cập |
| Phạm vi pháp lý | Luật và điều kiện nào áp dụng cho hoạt động và quyết định? | Đánh giá pháp lý được thẩm định |
| Mức tự động | Con người có can thiệp trước quyết định không, có thực chất không? | Quy trình workflow, quyền reviewer, kiểm thử |
| Mức tác động | Ảnh hưởng pháp lý/đáng kể đến cơ hội, quyền lợi hay hoàn cảnh không? | Phân tích hệ quả theo đối tượng |
| Dữ liệu | Nguồn, độ nhạy cảm, các đặc trưng proxy và quyền sửa? | Data map, data card, schema |
| Mô hình | Nhãn, metric, sai số, hiệu năng theo nhóm và giới hạn? | Model card, báo cáo đánh giá |
| Minh bạch | Người dùng biết điều gì, khi nào, có thể hỏi ai? | Notice và thử nghiệm khả năng hiểu |
| Biện pháp bảo vệ | Cách can thiệp, trình bày quan điểm, tranh luận và khôi phục quyền lợi? | Kịch bản kiểm thử, hồ sơ xử lý yêu cầu |
| Bên nhận | Ai thấy score và quyết định, có nhà cung cấp không? | Phân quyền, hợp đồng, dataflow |
| Lưu giữ/xóa | Log, input, output và bản sao được giữ/xóa thế nào? | Retention, kiểm tra cache/replay/backup |
| Rủi ro còn lại | Ai chịu trách nhiệm và khi nào cần đánh giá lại? | Phê duyệt, giám sát, lịch review |

### 12.1. Không dùng DPIA như tem chứng nhận

Có một báo cáo PIA/DPIA chưa tự chứng minh mọi quyết định được phép. Phải kiểm tra **các khuyến nghị đã được triển khai và kiểm thử**, rủi ro còn lại được xử lý theo trách nhiệm, và đánh giá được cập nhật khi mục đích hoặc hệ thống thay đổi.

### 12.2. Các thay đổi cần kích hoạt rà soát

- Đổi mục đích từ đề xuất nội dung sang quyết định về học bổng hoặc khóa tài khoản.
- Đổi ngưỡng quyết định tự động.
- Thêm dữ liệu nhạy cảm, feature hoặc nguồn từ bên ngoài.
- Đổi nhà cung cấp AI hoặc người nhận score.
- Bỏ bước phê duyệt của con người để tăng tốc xử lý.
- Thay quyền, quy trình khiếu nại hoặc thời gian lưu.
- Đổi luật, hướng dẫn hoặc phạm vi nhóm đối tượng được áp dụng.

## 13. Case study xuyên suốt: xét học bổng tại nền tảng học trực tuyến

### 13.1. Hệ thống ban đầu

Một chương trình học bổng nhận 3.000 hồ sơ. Nhóm dữ liệu xây mô hình từ các năm trước, sử dụng số bài hoàn thành, kết quả luyện tập, ngày không hoạt động và loại thiết bị để dự đoán khả năng hoàn thành khóa.

Luồng hệ thống:

| Bước | Hiện trạng | Vấn đề |
| --- | --- | --- |
| Nhận hồ sơ | Thu thông tin đăng ký, bài kiểm tra và telemetry | Phải làm rõ dữ liệu nào cần cho học bổng |
| Tính score | Mô hình trả số 0–100 | Chưa kiểm tra độ tin cậy, nguồn và proxy |
| Ra quyết định | Score dưới 60 tự chuyển hồ sơ thành REJECTED | Có khả năng quyết định hoàn toàn tự động có tác động đáng kể |
| Thông báo | Email nói “không đạt chuẩn AI” | Không giải thích ý nghĩa điểm, quyền và lối phản hồi |
| Người xét duyệt | Chỉ xem tổng số hồ sơ cuối ngày | Không có can thiệp thực chất |
| Lưu giữ | Score xuất sang BI và sự kiện trong queue | Nguy cơ phiên bản cũ còn ảnh hưởng quyết định sau sửa |

### 13.2. Đánh giá câu hỏi cần giải quyết trước phát hành

**Câu hỏi pháp lý và nghiệp vụ:**

- Quyền học bổng có hệ quả nào đối với cá nhân, tại phạm vi pháp luật nào?
- Quyết định thuộc ngưỡng quyền không chịu quyết định hoàn toàn tự động hay có nghĩa vụ tương tự khác không?
- Cơ sở hoặc điều kiện xử lý, mục đích và các biện pháp bảo vệ tương ứng là gì?
- Có dữ liệu nhạy cảm hoặc proxy không?
- Việc sử dụng lịch sử tương tác để xét học bổng có phải mục đích đã được xác định và thông tin đúng không?

**Câu hỏi kỹ thuật:**

- Score có phải xác suất được hiệu chỉnh hay chỉ là điểm xếp hạng?
- Hồ sơ trễ đồng bộ có bị đánh dấu thiếu tiến độ không?
- Người học có thể sửa thông tin hoặc đưa bằng chứng học ngoại tuyến không?
- Consumer, cache và bảng báo cáo có tái áp dụng ngưỡng cũ sau khi reviewer sửa kết quả không?
- Nhà cung cấp có giữ input, output hoặc dùng lại dữ liệu để huấn luyện mô hình không?

### 13.3. Thiết kế cải tiến

**Bước 1 — Giảm phạm vi dữ liệu:** rà soát những đặc trưng cần thiết; không đưa loại thiết bị vào chỉ vì có trong telemetry. Xác định tính chính xác của tiến độ.

**Bước 2 — Thay mục đích mô hình:** dùng score làm **tín hiệu hỗ trợ xét** thay vì tự động từ chối, khi nghiệp vụ và đánh giá pháp lý lựa chọn phương án này. Mục đích và hậu quả phải được thông báo đúng.

**Bước 3 — Human review thực chất:** người xét thấy bằng chứng phù hợp, có thẩm quyền, thời gian và hướng dẫn đánh giá độc lập; được sửa/hủy khuyến nghị.

**Bước 4 — Quy trình phản hồi:** người học tìm được nơi cung cấp bằng chứng bổ sung, xem xét quyết định và thực hiện quyền theo điều kiện áp dụng.

**Bước 5 — Tách mô hình và quyết định:** chỉ event quyết định cuối do dịch vụ có quyền tạo mới đổi trạng thái hồ sơ.

**Bước 6 — Quản trị vòng đời:** đồng bộ kết quả sau sửa, giới hạn bên nhận, kiểm soát log, queue, cache, data warehouse và lưu giữ phù hợp.

**Bước 7 — Theo dõi và đánh giá lại:** đo sai lệch, độ tin cậy, quyết định bị đảo, khiếu nại, thay đổi feature và tác động cho các nhóm người học.

### 13.4. Phân biệt ba kết quả có thể xảy ra

| Kết quả xử lý | Có thể làm gì tiếp theo? | Rủi ro cần kiểm tra |
| --- | --- | --- |
| Model cảnh báo, reviewer chưa ra quyết định | Chuyển hồ sơ cho người xét và thu thập thông tin liên quan | Không được coi cảnh báo là từ chối có hiệu lực |
| Reviewer có đủ căn cứ chấp nhận | Cập nhật trạng thái cuối bằng quyền hợp lệ | Chặn event score cũ ghi đè |
| Reviewer từ chối sau đánh giá độc lập | Thông tin kết quả và kênh phản hồi theo quy trình | Giải thích có căn cứ, bảo đảm quyền liên quan |

Thiết kế **có người duyệt** vẫn phải kiểm tra thực chất, không chỉ dựa vào tên chức năng.

### 13.5. Tiêu chí nghiệm thu

1. Model không thể trực tiếp thực hiện hành động cuối khi chính sách yêu cầu xem xét độc lập.
2. Người duyệt thực sự được truy cập bằng chứng cần thiết, có quyền sửa quyết định và có quy trình giải trình.
3. Hệ thống có thể tiếp nhận yêu cầu về dữ liệu sai, xem xét, phản hồi và cập nhật kết quả theo quyền áp dụng.
4. Thông báo phân biệt **tín hiệu dự đoán** với **quyết định có hiệu lực**, không nói score là kết luận về phẩm chất.
5. Dữ liệu dùng cho xét học bổng không mặc nhiên chuyển sang mục đích tiếp thị.
6. Tất cả các thành phần nhận kết quả được kiểm kê, phân quyền và có retention phù hợp.
7. Replay, retry, cache và bản khôi phục không làm đảo kết quả đã được đánh giá lại ngoài quy trình cho phép.
8. Có đánh giá rủi ro và nghĩa vụ pháp lý được xác minh trước phát hành.

## 14. Kiểm thử quyền và quy trình xem xét

Kiểm thử không chỉ xác nhận giao diện có nút “Yêu cầu xem xét”. Phải kiểm tra **người xử lý, quyền hạn, tác động thật và các bản sao**.

| Tình huống | Kết quả mong đợi | Điều chứng minh |
| --- | --- | --- |
| Model score thấp nhưng chưa có reviewer | Chưa chuyển sang trạng thái từ chối cuối khi chính sách yêu cầu human review | Tín hiệu không tự biến thành quyết định |
| Reviewer không có quyền xem căn cứ | Hệ thống không coi bước duyệt là hoàn thành hợp lệ | Đánh giá cần thông tin phù hợp |
| Reviewer có đủ bằng chứng bác khuyến nghị | Có thể ghi quyết định khác và phát sinh hành động tương ứng | Quyền can thiệp thực chất |
| Hồ sơ học viên bị ghi sai tiến độ | Cho phép xử lý sửa dữ liệu và xem xét tính lại khi cần | Khả năng sửa sai đầu vào |
| Người học gửi yêu cầu xem xét | Yêu cầu được nhận, phân loại và xử lý theo quyền/điều kiện áp dụng | Quy trình quyền hoạt động |
| Khách hàng khác thử xem hồ sơ phản hồi | Từ chối truy cập | Bảo vệ dữ liệu trong quy trình thực hiện quyền |
| Consumer replay score cũ sau khi đổi quyết định | Không ghi đè quyết định cuối hợp lệ | Chống decision resurrection |
| Một tài khoản marketing thử xuất danh sách score | Từ chối nếu ngoài mục đích/quyền | Giới hạn sử dụng tiếp |
| Model thay phiên bản nhưng notice vẫn mô tả dữ liệu cũ | Kích hoạt rà soát trước khi phát hành thay đổi liên quan | Đồng bộ minh bạch và thực tế |
| Có người bấm duyệt hàng loạt không xem hồ sơ | Bị nhận diện là rủi ro; quy trình được kiểm tra, không chỉ tính có user ID | Chống rubber-stamping |

### 14.1. Những câu hỏi sau khi thử

- Quyết định **có hiệu lực ở thời điểm nào**, trước hay sau bước đánh giá của người có quyền?
- Người học có được thông tin phù hợp và có **kênh gửi quan điểm, bằng chứng** không?
- Quy trình có làm thay đổi kết quả thật khi reviewer quyết định khác mô hình không?
- Tỷ lệ sửa quyết định, các trường hợp sai và khiếu nại có được phân tích mà không thu thập dữ liệu quá mức không?
- Các quyết định đã đảo ngược có còn xuất hiện trong cache/BI/báo cáo khiến người khác dùng nhầm không?
- Có người sở hữu việc rà soát khi thay model, policy, ngưỡng hoặc nhà cung cấp không?

## 15. Những hiểu lầm thường gặp

**“Mọi gợi ý do AI tạo đều vi phạm quyền không chịu quyết định hoàn toàn tự động.”**  
Không đúng. Phải xem có quyết định, mức độ chỉ tự động và hệ quả theo khung áp dụng. Hoạt động ít tác động vẫn có những nghĩa vụ quyền riêng tư khác.

**“Chỉ cần một người bấm Duyệt là không còn hoàn toàn tự động.”**  
Không chắc. Phải xét người đó có thông tin, năng lực, quyền sửa và xét đoán độc lập hay chỉ làm theo máy.

**“Có nhân viên xem danh sách cuối ngày nghĩa là có can thiệp trước quyết định.”**  
Không. Nếu quyết định đã gửi và có hiệu lực, việc xem hậu kiểm là một bước khác và không đổi bản chất của bước ra quyết định ban đầu.

**“Score của nhà cung cấp không phải quyết định của chúng tôi.”**  
Phải xem score được dùng thế nào trong chuỗi quyết định. Thuê ngoài tính score không tự bỏ nghĩa vụ của những bên có trách nhiệm.

**“Người dùng tạo tài khoản là đã đồng ý rõ ràng với mọi quyết định tự động.”**  
Không. Điều kiện của sự đồng ý và ngoại lệ nếu áp dụng phải được đánh giá riêng; không tự suy từ việc sử dụng dịch vụ.

**“Không dùng dữ liệu nhạy cảm thì mô hình không thể phân biệt đối xử.”**  
Biến gián tiếp, nhãn sai, nguồn dữ liệu mất cân bằng hoặc cách dùng kết quả vẫn có thể gây tác động bất lợi.

**“Độ chính xác 95% đủ để tự động từ chối mọi trường hợp.”**  
Không. Metric tổng thể không phản ánh đầy đủ lỗi nghiêm trọng, tính cần thiết, cơ sở xử lý hoặc quyền của cá nhân.

**“Người học được gửi khiếu nại thì hệ thống được phép tự động hóa bất kỳ quyết định nào.”**  
Không. Kênh khiếu nại hoặc xem xét không tự thay thế căn cứ được phép và các biện pháp bảo vệ bắt buộc.

**“Xóa score khỏi bảng cuối là đã xóa mọi dấu vết.”**  
Score có thể còn trong feature store, queue, cache, báo cáo, log, bản xuất và các bản sao lưu có vòng đời riêng.

**“Giải thích quyết định nghĩa là phải công bố toàn bộ mã nguồn.”**  
Nghĩa vụ cung cấp thông tin phải được xác định theo phạm vi luật và quyền; giải thích hữu ích không đồng nghĩa mặc nhiên phải tiết lộ mọi chi tiết kỹ thuật hay dữ liệu người khác.

## 16. Bài tập thực hành

Một ứng dụng tuyển sinh trực tuyến có các thành phần:

1. Form đăng ký và bảng điểm do người học gửi.
2. Log hoạt động, dữ liệu thiết bị và thời điểm đăng nhập do hệ thống ghi.
3. Mô hình dự đoán **“khả năng hoàn thành chương trình”**.
4. Một API tự đặt hồ sơ thành **REJECTED** nếu điểm dưới ngưỡng.
5. Người quản lý xem dashboard sau khi kết quả đã gửi; không có quyền thay đổi.
6. Bên cung cấp dịch vụ AI được gửi một số trường đầu vào để xử lý.
7. Bảng tổng hợp score được xuất cho đội tiếp thị để quảng cáo chương trình khác.
8. Người học có thể gửi email khiếu nại nhưng thường được trả lời “không thể can thiệp”.

### Nhiệm vụ

1. Xác định ranh giới giữa **xử lý tự động, profiling, score và quyết định cuối**.
2. Nêu vì sao việc có người xem dashboard **sau khi quyết định** không tự làm cho quyết định có can thiệp thực chất.
3. Phân tích yếu tố nào khiến quyết định từ chối có thể tạo hệ quả pháp lý hoặc ảnh hưởng đáng kể, và tại sao cần xác minh luật áp dụng.
4. Liệt kê **các câu hỏi pháp lý** cần trả lời trước khi viện dẫn một ngoại lệ cho phép quyết định thuộc phạm vi Điều 22 GDPR (nếu có áp dụng).
5. Đề xuất một quy trình có thể tiếp nhận quan điểm và bằng chứng bổ sung, cho phép người có thẩm quyền xem lại, thay đổi kết quả khi phù hợp.
6. Chỉ ra những loại dữ liệu có thể là **proxy** và những nơi chứa bản sao cần kiểm kê khi sửa dữ liệu hoặc đảo quyết định.
7. Đề xuất năm bài kiểm thử chức năng/quyền riêng tư để chứng minh người dùng được bảo vệ thực chất.
8. Viết lại thông báo **“AI đã đánh giá chính xác nên bạn không có quyền phản hồi”** thành câu dễ hiểu nhưng không tự hứa quyền hoặc thời hạn chưa được xác minh.

<details>
<summary>Gợi ý đối chiếu</summary>

- Mô hình xử lý dữ liệu để tạo score; việc API chuyển thành REJECTED là hành động làm phát sinh quyết định. Nếu không có đánh giá độc lập trước thời điểm này, cần xem xét khả năng quyết định chỉ tự động.
- Người quản lý xem dashboard sau kết quả không phải can thiệp trước khi quyết định. Nếu chỉ được xem và không sửa, người đó không có quyền xét đoán cuối.
- Từ chối có thể làm mất cơ hội học tập và ảnh hưởng đáng kể; điều kiện quyền/ngoại lệ phụ thuộc phạm vi pháp luật, tính chất chương trình và hậu quả thực tế.
- Cần xác định khung pháp lý, ngưỡng Điều 22, cơ sở xử lý, trường hợp được phép nếu có, dữ liệu đặc biệt, biện pháp bảo vệ, minh bạch và quyền liên quan. Không tự khẳng định một checkbox đủ điều kiện explicit consent.
- Có thể tách model service và decision service; giữ hồ sơ ở trạng thái chờ xét, cấp reviewer quyền xem bằng chứng cần thiết, nghe người học, sửa hoặc hủy đề xuất, ghi nhận quyết định và cập nhật các hệ thống liên quan.
- Loại thiết bị, giờ đăng nhập và vị trí có thể là proxy cho hoàn cảnh người học. Phải kiểm tra database, feature store, model log, event queue, cache, BI, tệp export, email thông báo, nhà cung cấp và backup.
- Kiểm thử có thể gồm chặn auto reject, reviewer thực sự sửa được kết quả, tiếp nhận yêu cầu, từ chối truy cập trái quyền, ngăn replay score cũ ghi đè và kiểm tra đổi model/notice.
- Một dự thảo thận trọng: “Hồ sơ được đánh giá qua quy trình có sử dụng công cụ phân tích dữ liệu. Chúng tôi cung cấp thông tin về cách kết quả được sử dụng và kênh gửi yêu cầu liên quan; khả năng xem xét lại và các quyền cụ thể phụ thuộc vào quy định và điều kiện áp dụng.” Chỉ công bố khi mô tả đúng hệ thống đang chạy.

</details>

## 17. Checklist cho đội sản phẩm, kỹ thuật và quyền riêng tư

Trước khi phát hành quy trình ra quyết định có sử dụng dữ liệu cá nhân:

- [ ] **Mục đích** ra quyết định được xác định cụ thể và tách khỏi những mục đích sử dụng tiếp không liên quan.
- [ ] Đã phân biệt **tính score, profiling, gợi ý và quyết định có hiệu lực**.
- [ ] Đã đánh giá liệu quyết định có **chỉ dựa trên xử lý tự động** hay có con người tham gia thực chất.
- [ ] Đã xác định **hệ quả pháp lý hoặc tác động đáng kể** trong hoàn cảnh cụ thể.
- [ ] Đã thẩm định **khung pháp luật áp dụng**, điều kiện quyền, ngoại lệ và biện pháp bảo vệ tương ứng, không suy rộng cho mọi nơi.
- [ ] Đã xem xét dữ liệu nhạy cảm và **feature proxy**, chất lượng dữ liệu, sai lệch và tính cần thiết.
- [ ] Nếu quy trình cần người can thiệp, người đó có **thông tin, thời gian, năng lực và quyền thay đổi quyết định**.
- [ ] Không gửi **quyết định cuối** trước khi hoàn tất bước duyệt bắt buộc trong thiết kế.
- [ ] Người có dữ liệu được thông tin **đúng về mức tự động hóa và tác động**, không chỉ câu “có AI”.
- [ ] Có kênh tiếp nhận và xử lý **quan điểm, dữ liệu sai, phản hồi hoặc yêu cầu xem xét** theo quyền/điều kiện áp dụng.
- [ ] Kênh thực hiện quyền **có thật**, không chỉ là địa chỉ hoặc nút được ghi trong tài liệu.
- [ ] Quy trình xác minh người yêu cầu **tương xứng**, không làm lộ hồ sơ người khác hay thu thêm giấy tờ không cần.
- [ ] Có chính sách tách **model output** và **final decision**, kiểm soát dịch vụ có quyền thay trạng thái.
- [ ] Model/decision version, dữ liệu nguồn và lý do kết luận được quản trị **đủ để kiểm tra**, với log tối thiểu.
- [ ] Cache, queue, retry/DLQ, data warehouse, báo cáo, export, backup và bên nhận nằm trong sơ đồ dữ liệu.
- [ ] Đã thử **sửa dữ liệu, đảo quyết định, đồng bộ và replay**, tránh quyết định cũ tái áp dụng.
- [ ] Đã đánh giá **precision, recall, lỗi từng nhóm, calibration và drift** theo hệ quả, không chỉ accuracy.
- [ ] Đã thực hiện đánh giá tác động quyền riêng tư và nghĩa vụ PIA/DPIA khi phù hợp; hồ sơ có owner và rủi ro còn lại.
- [ ] Người sử dụng score được đào tạo về **giới hạn mô hình, ngưỡng và mục đích được phép**.
- [ ] Có điểm kích hoạt rà soát khi đổi **mục đích, ngưỡng, dữ liệu, model, vendor, người nhận, quyền hoặc luật**.

## 18. Thuật ngữ cần nhớ

| Thuật ngữ | Ý nghĩa ngắn |
| --- | --- |
| **Automated processing** | Xử lý dữ liệu bằng phần mềm, quy tắc hoặc mô hình tự động |
| **Profiling** | Đánh giá hoặc dự đoán khía cạnh liên quan đến cá nhân qua xử lý tự động |
| **Solely automated decision-making** | Ra quyết định chỉ dựa vào xử lý tự động, không có can thiệp quyết định thực chất của con người |
| **Legal effect / similarly significant effect** | Hệ quả pháp lý hoặc tác động đáng kể tương tự cần đánh giá theo phạm vi và hoàn cảnh |
| **Meaningful human involvement** | Sự tham gia có năng lực, thông tin, thẩm quyền và xét đoán độc lập |
| **Rubber-stamping** | Duyệt hình thức, con người mặc nhiên chấp nhận đầu ra máy |
| **Explicit consent** | Sự đồng ý rõ ràng theo điều kiện pháp lý có liên quan; không đồng nghĩa checkbox bất kỳ |
| **Safeguards** | Biện pháp bảo vệ quyền, tự do và lợi ích của cá nhân theo yêu cầu áp dụng |
| **Right to contest / human intervention** | Các khả năng tranh luận về kết quả và yêu cầu can thiệp của con người khi được pháp luật/điều kiện tương ứng bảo đảm |
| **Prediction / decision** | Tín hiệu mô hình / hành động quyết định có hiệu lực |
| **Model card / data card** | Hồ sơ mục đích, nguồn, giới hạn, đánh giá và trách nhiệm mô hình/dữ liệu |
| **Decision lineage** | Khả năng lần theo dữ liệu, mô hình, chính sách, người duyệt và hành động cuối |
| **Decision resurrection** | Quyết định cũ bị tái áp dụng từ event, cache hoặc bản sao sau khi đã sửa/hủy |
| **PIA / DPIA** | Đánh giá tác động và rủi ro quyền riêng tư/bảo vệ dữ liệu trong hoàn cảnh áp dụng |
| **Privacy by Design** | Đưa kiểm soát quyền, minh bạch và bảo vệ cá nhân vào thiết kế từ đầu |

**Ghi nhớ:** quyền không chịu một số **quyết định hoàn toàn tự động** không đồng nghĩa cấm mọi thuật toán. Cần xét **quyết định có tác động gì, con người có tham gia thực chất hay không, quy định nào áp dụng và những biện pháp bảo vệ nào phải thực hiện**. Một hệ thống tôn trọng quyền cá nhân phải có khả năng giải thích ở mức phù hợp, tiếp nhận quan điểm, xử lý dữ liệu sai và thay đổi quyết định khi cần — không chỉ gắn nhãn “có người kiểm tra” vào một quy trình thực tế không thể can thiệp.

### Tài liệu tham khảo định hướng

- [GDPR — Regulation (EU) 2016/679](https://eur-lex.europa.eu/eli/reg/2016/679/oj) — đặc biệt Điều 22, và các điều khoản có liên quan về minh bạch, tiếp cận thông tin và điều kiện xử lý. Chỉ áp dụng khi đáp ứng phạm vi liên quan.
- [European Data Protection Board (EDPB)](https://www.edpb.europa.eu/) — các tài liệu hướng dẫn và diễn giải trong lĩnh vực bảo vệ dữ liệu, bao gồm profiling và quyết định tự động; kiểm tra phiên bản và hiệu lực trước khi sử dụng.
- [NIST AI Risk Management Framework](https://www.nist.gov/itl/ai-risk-management-framework) — đánh giá rủi ro, hiệu năng, tác động và trách nhiệm với hệ thống AI.
- [NIST Privacy Framework](https://www.nist.gov/privacy-framework) — phương pháp quản trị rủi ro quyền riêng tư từ thiết kế đến vận hành.
- [OECD AI Principles](https://oecd.ai/en/ai-principles) — nguyên tắc AI đáng tin cậy, minh bạch, khả năng giải thích và trách nhiệm.

> **Lưu ý áp dụng:** bài viết là tài liệu kiến thức kỹ thuật và quản trị quyền riêng tư, không phải tư vấn pháp lý cho một trường hợp cụ thể. Khái niệm, ngưỡng, ngoại lệ, quyền can thiệp và thủ tục có thể khác theo luật, thời điểm, lĩnh vực và tác động thực tế. Không đưa ra lời hứa về quyền, thời hạn, cơ sở xử lý hoặc tính hợp lệ của quyết định nếu chưa thẩm định quy định và kiểm tra luồng hệ thống tương ứng.
