# Quyền hạn chế xử lý

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích **quyền yêu cầu hạn chế xử lý dữ liệu cá nhân** và sự khác biệt giữa **tạm giới hạn những cách sử dụng dữ liệu** với **xóa dữ liệu**, **phản đối xử lý** hoặc **rút lại sự đồng ý**.
2. Nhận diện các tình huống có thể phát sinh yêu cầu hạn chế xử lý và hiểu rằng **điều kiện, phạm vi quyền, ngoại lệ và thời hạn** phải căn cứ vào pháp luật áp dụng.
3. Thiết kế quy trình tiếp nhận, xác minh, xác định phạm vi, áp dụng biện pháp, phối hợp các hệ thống và thông báo kết quả cho cá nhân.
4. Đưa trạng thái hạn chế xử lý vào **cổng kiểm tra quyền, pipeline dữ liệu, báo cáo, mô hình AI, cache, queue và hệ thống đối tác**, thay vì chỉ hiện nhãn trên giao diện.
5. Quản lý việc **gỡ hạn chế có điều kiện**, giữ bằng chứng kiểm toán tối thiểu, tránh khôi phục nhầm các hoạt động đã bị dừng và xem xét các quyền dữ liệu khác.
6. Áp dụng **Privacy by Design**, tối thiểu hóa dữ liệu, quản lý chia sẻ, lưu giữ, xóa dữ liệu và đánh giá tác động quyền riêng tư trong suốt quá trình thực hiện quyền.

> **Ý chính:** Hạn chế xử lý thường không có nghĩa là phải xóa ngay dữ liệu, và cũng không phải “khóa mọi hoạt động kỹ thuật” trong mọi trường hợp. Mục tiêu là **ngăn những hoạt động xử lý không còn được phép trong một hoàn cảnh xác định**, đồng thời quản lý dữ liệu, ngoại lệ, thời điểm xem xét lại và quyền của chủ thể dữ liệu một cách có thể chứng minh.

**Lưu ý pháp lý:** Quyền hạn chế xử lý không có nội dung và điều kiện hoàn toàn giống nhau ở mọi quốc gia. Một số ví dụ trong bài dựa trên cấu trúc của **Điều 18 GDPR** để minh họa logic quản trị; không được coi đó là danh sách điều kiện hoặc nghĩa vụ tự động áp dụng tại Việt Nam hay ở một hệ thống pháp luật khác. Tổ chức phải xác định văn bản hiện hành, phạm vi áp dụng, vai trò các bên, loại dữ liệu và những điều kiện cụ thể trước khi ban hành quy trình.

## 2. Quyền hạn chế xử lý là gì?

### 2.1. Ý nghĩa thực tiễn

**Hạn chế xử lý (restriction of processing)** là việc đặt ra giới hạn có hiệu lực đối với hoạt động xử lý dữ liệu cá nhân thuộc một phạm vi nhất định. Ví dụ, tổ chức có thể cần **tạm ngừng sử dụng một dữ liệu đang bị tranh chấp về độ chính xác** cho việc đưa ra quyết định, trong khi vẫn giữ dữ liệu ở trạng thái kiểm soát phù hợp để kiểm tra thông tin.

Một hệ thống có thể vẫn lưu một bản ghi nhưng phải ngăn một số hoạt động:

- Không sử dụng dữ liệu để tính điểm, phân loại hoặc ra quyết định mới trong thời gian hạn chế.
- Không đưa dữ liệu vào chiến dịch tiếp thị hoặc xử lý thứ cấp không được phép.
- Không gửi dữ liệu đến một số bên nhận hoặc pipeline phân tích đang nằm trong phạm vi bị hạn chế.
- Không tự động tái kích hoạt xử lý khi có một job chạy lại hoặc khi bản backup được phục hồi.
- Vẫn thực hiện những hoạt động được phép hoặc cần thiết theo điều kiện pháp luật thực tế, với quyền truy cập và phạm vi tối thiểu.

**Điểm then chốt:** “Dữ liệu vẫn nằm trong database” không đủ để kết luận yêu cầu đã được xử lý; phải xem **hệ thống còn làm gì với dữ liệu ấy**.

### 2.2. Một cách hiểu an toàn

Thay vì nghĩ “mỗi người có một cờ `is_restricted` và cờ này chặn tất cả”, hãy đặt câu hỏi:

**Đối tượng dữ liệu nào → mục đích/thao tác nào bị hạn chế → căn cứ và thời điểm nào → hệ thống/bên nhận nào phải áp dụng → ngoại lệ nào thực sự được phép → khi nào và bằng cách nào có thể gỡ hạn chế?**

Không nên tạo một trạng thái “tắt tài khoản” để thay cho hạn chế xử lý nếu việc đó làm cá nhân mất quyền sử dụng một chức năng không liên quan, hoặc không chặn được những pipeline phía sau.

### 2.3. Ví dụ mở đầu

Một nền tảng học tập lưu điểm bài kiểm tra cho học viên. Học viên báo rằng điểm đã được ghi sai do lỗi đồng bộ và yêu cầu không sử dụng kết quả ấy để phân loại xét thưởng trong lúc kiểm tra. Nếu tình huống thuộc quyền/điều kiện hạn chế xử lý theo chế độ áp dụng, hệ thống cần:

1. Tiếp nhận và xác minh yêu cầu.
2. Khoanh đúng **bản ghi điểm đang bị tranh chấp**.
3. Ngăn hoặc điều chỉnh các hoạt động **đang dựa trên điểm chưa được xác minh**, trong phạm vi cần thiết.
4. Kiểm tra bản ghi gốc, lịch sử cập nhật và kết quả từ hệ thống nộp bài.
5. Thực hiện việc cập nhật/ra quyết định và thông báo theo yêu cầu áp dụng.
6. Xem xét điều kiện và cách thức gỡ hạn chế, thay vì tự động bỏ cờ khi một tác vụ nền hoàn tất.

## 3. Vì sao cần quyền hạn chế xử lý?

### 3.1. Tránh hậu quả trong thời gian kiểm tra tranh chấp

Nếu một người nghi ngờ hồ sơ chứa sai sót, việc hệ thống vẫn dùng giá trị đó để tự động từ chối quyền lợi có thể gây hại trước khi tranh chấp được giải quyết. Hạn chế xử lý phù hợp có thể giúp **tránh tạo thêm hậu quả từ dữ liệu đang được xem xét**.

### 3.2. Không buộc phải chọn giữa “giữ và dùng” với “xóa”

Có trường hợp chủ thể dữ liệu **không muốn xóa ngay** vì cần bản ghi để chứng minh quyền lợi hoặc giải quyết tranh chấp, nhưng cũng không muốn tổ chức tiếp tục dùng dữ liệu cho các mục đích không phù hợp. Quyền hạn chế tạo một trạng thái khác với xóa hoàn toàn, trong phạm vi mà luật cho phép.

### 3.3. Thúc đẩy xử lý dữ liệu có trách nhiệm

Một quy trình hạn chế xử lý buộc tổ chức biết dữ liệu cá nhân đang ở đâu, ai dùng, pipeline nào sinh dữ liệu dẫn xuất, các đối tác nào nhận và còn những quyết định nào dựa trên dữ liệu đó. Nhờ vậy nó gắn với **khám phá dữ liệu, giới hạn mục đích, chính xác dữ liệu, kiểm soát chia sẻ và trách nhiệm giải trình**.

### 3.4. Giảm nguy cơ từ quyết định tự động

Trong hệ thống sử dụng quy tắc hoặc mô hình AI, một giá trị bị tranh chấp có thể lan thành **điểm số, nhãn dự đoán, phân nhóm hoặc quyết định**. Chỉ sửa bản ghi nguồn nhưng không xử lý những kết quả còn liên quan có thể không giải quyết được tác động. Cần xác định **quan hệ phụ thuộc** để ngăn các bước xử lý thuộc phạm vi bị hạn chế.

## 4. Hạn chế xử lý khác những quyền hoặc hành động nào?

| Khái niệm | Trọng tâm | Ví dụ minh họa | Điểm dễ nhầm |
| --- | --- | --- | --- |
| **Hạn chế xử lý** | Giới hạn cách xử lý dữ liệu trong điều kiện, phạm vi cụ thể | Tạm không dùng điểm đang tranh chấp để xếp hạng | Không nhất thiết xóa dữ liệu hoặc khóa toàn bộ tài khoản |
| **Xóa dữ liệu** | Loại bỏ dữ liệu trong phạm vi quyền/nghĩa vụ áp dụng | Xử lý dữ liệu đã hết căn cứ và thuộc yêu cầu xóa | Xóa trên UI chưa chắc xóa khỏi bản sao; không phải lúc nào cũng được xóa ngay |
| **Chỉnh sửa dữ liệu** | Sửa thông tin không đúng/không đầy đủ theo điều kiện phù hợp | Sửa ngày nộp bài bị ghi sai | Việc sửa có thể cần thời gian; trong lúc đó có thể phát sinh nhu cầu hạn chế |
| **Phản đối xử lý** | Không chấp nhận một hoạt động xử lý theo quyền/điều kiện cụ thể | Phản đối xử lý vì một mục đích nhất định | Một số khuôn khổ cho phép hạn chế trong lúc xác minh phản đối |
| **Rút lại đồng ý** | Chấm dứt sự đồng ý làm căn cứ cho hoạt động liên quan | Tắt mục đích tiếp thị đang dựa vào consent | Không đồng nghĩa mọi xử lý phải dừng hoặc mọi dữ liệu phải xóa |
| **Giới hạn mục đích** | Không xử lý dữ liệu vượt mục đích xác định | Không dùng email đăng nhập để bán danh sách quảng cáo | Là nguyên tắc xuyên suốt, không chỉ được áp dụng sau yêu cầu cá nhân |
| **Đình chỉ dịch vụ/tài khoản** | Ngừng chức năng theo quy trình vận hành | Tạm khóa đăng nhập vì nghi ngờ chiếm quyền | Không tự động tương đương với thực thi quyền hạn chế xử lý |
| **Ẩn khỏi màn hình** | Không còn hiển thị ở một giao diện | Ẩn bài đăng hoặc kết quả tìm kiếm | Dữ liệu có thể vẫn được xử lý ở phía sau |

**Không suy luận pháp lý từ việc nút “Tắt” xuất hiện:** Cần phân biệt thay đổi cài đặt sản phẩm với việc thực hiện một quyền theo pháp luật. Quy trình có thể phối hợp nhiều cơ chế nhưng phải nói rõ cái nào đã được thực hiện.

## 5. Những trường hợp tham khảo theo Điều 18 GDPR

Để hình dung một khuôn khổ cụ thể, **Điều 18(1) GDPR** đưa ra các tình huống có thể làm phát sinh quyền yêu cầu hạn chế xử lý đối với bộ điều kiện của quy định này:

| Tình huống theo GDPR | Ý nghĩa tóm lược | Ví dụ |
| --- | --- | --- |
| **Cá nhân tranh chấp độ chính xác** | Hạn chế trong khoảng cần để bên kiểm soát xác minh tính chính xác | Điểm thi hoặc thông tin tài khoản bị cho là sai |
| **Hoạt động xử lý không hợp pháp nhưng cá nhân phản đối xóa và yêu cầu hạn chế thay thế** | Không mặc định tiếp tục xử lý chỉ vì dữ liệu còn tồn tại | Cá nhân muốn giữ dữ liệu làm bằng chứng nhưng không muốn tổ chức tiếp tục dùng |
| **Bên kiểm soát không còn cần dữ liệu cho mục đích xử lý nhưng cá nhân cần dữ liệu cho việc thiết lập, thực hiện hoặc bảo vệ yêu cầu pháp lý** | Có thể giữ có giới hạn thay vì xóa theo vòng đời thông thường | Hồ sơ liên quan tranh chấp cần lưu làm bằng chứng |
| **Cá nhân phản đối theo Điều 21(1), chờ kiểm tra xem căn cứ chính đáng của bên kiểm soát có vượt trội hay không** | Hạn chế trong thời gian xác minh theo điều kiện tương ứng | Phản đối một hoạt động xử lý, việc cân nhắc chưa hoàn tất |

**Các điểm phải hiểu đúng trong chính phạm vi GDPR:**

- Không phải mọi yêu cầu “xin tạm dừng” đều tự động thỏa một trong bốn trường hợp nêu trên; cần xác minh và đánh giá yêu cầu.
- Khi dữ liệu bị hạn chế, **việc lưu trữ** có vị trí pháp lý riêng; những thao tác xử lý khác chỉ được thực hiện theo các điều kiện/ngoại lệ mà Điều 18(2) cho phép, chẳng hạn với sự đồng ý, yêu cầu pháp lý, bảo vệ quyền của người khác hoặc lý do lợi ích công quan trọng theo quy định cụ thể. Không diễn giải rộng thành một giấy phép tiếp tục xử lý bình thường.
- Theo Điều 18(3), có nghĩa vụ **thông tin trước khi gỡ hạn chế** trong phạm vi quy định đó.
- Việc thông báo cho các bên nhận dữ liệu về hạn chế theo Điều 19 có điều kiện và ngoại lệ riêng, không phải lúc nào cũng có thể gửi vô hạn đến mọi nơi.
- Những yêu cầu về xác minh, thời gian phản hồi, ngoại lệ và quyền khác phải được xem trong **toàn bộ khuôn khổ áp dụng**, không chỉ một điều khoản tách rời.

**Không chuyển nguyên bốn trường hợp này thành danh mục bắt buộc trong pháp luật Việt Nam** nếu chưa có đối chiếu độc lập với văn bản hiện hành và hoạt động xử lý thực tế. Các hệ thống pháp luật khác có thể dùng thuật ngữ, điều kiện và thủ tục không giống GDPR.

## 6. Khi nào một tổ chức cần sàng lọc yêu cầu hạn chế?

### 6.1. Không đợi người dùng nêu đúng thuật ngữ

Một người có thể viết:

- “Thông tin trong hồ sơ của tôi bị sai, đừng dùng nó để chấm điểm trong lúc kiểm tra.”
- “Tôi không muốn dữ liệu này tiếp tục được đưa vào mô hình cho đến khi giải quyết khiếu nại.”
- “Xin giữ lại hồ sơ làm bằng chứng nhưng ngừng khai thác cho mục đích khác.”
- “Tôi phản đối việc sử dụng thông tin của mình, hãy tạm ngưng cho tới khi có quyết định.”

Một quy trình thân thiện nên **phân loại theo nội dung và mục đích yêu cầu**, không từ chối chỉ vì cá nhân không viết nguyên cụm “quyền hạn chế xử lý”.

### 6.2. Sàng lọc trước khi kết luận

Cần trả lời:

1. Người yêu cầu thuộc chủ thể dữ liệu nào? Tư cách đại diện có liên quan không?
2. Dữ liệu cụ thể và hoạt động nào đang được đề cập?
3. Quy định nào áp dụng cho tổ chức, dữ liệu và hoạt động?
4. Yêu cầu có thuộc căn cứ hạn chế theo quy định đó không?
5. Cần áp dụng biện pháp tức thời nào để ngăn hậu quả trong lúc đánh giá mà không vượt quyền hoặc gây hại?
6. Có xử lý nào được phép/được yêu cầu tiếp tục trong giai đoạn hạn chế không?
7. Những hệ thống, bên nhận và dữ liệu phát sinh nào nằm trong phạm vi?
8. Kết quả sẽ được kiểm chứng và phản hồi thế nào?

Khi chưa xác định rõ phạm vi, không nên **xóa bừa dữ liệu làm bằng chứng**, cũng không nên tiếp tục tất cả các hoạt động mặc định mà không cân nhắc rủi ro.

### 6.3. Đừng biến mọi tranh chấp thành “hạn chế toàn bộ”

Trường hợp tranh chấp một giá trị trong hồ sơ không nhất thiết cho phép tắt toàn bộ hoạt động cần cho tài khoản, điều tra an toàn hoặc bảo vệ quyền người khác. Cần phân định phạm vi theo luật và mục đích thực tế.

Tuy nhiên, cũng không được thu hẹp phạm vi quá mức: nếu điểm sai đã được sao chép sang dữ liệu dẫn xuất và danh sách phân loại, việc chỉ chặn truy vấn tại một bảng có thể không đạt mục tiêu.

## 7. Quy trình tiếp nhận và thực hiện yêu cầu

### 7.1. Quy trình tổng quát

```mermaid
flowchart TD
    A["Nhận yêu cầu / phát hiện tranh chấp"] --> B["Xác minh người yêu cầu phù hợp"]
    B --> C["Xác định luật, quyền, dữ liệu và hoạt động liên quan"]
    C --> D{"Yêu cầu thuộc phạm vi được xử lý?"}
    D -- "Chưa rõ" --> E["Đánh giá với privacy/pháp chế; cân nhắc biện pháp tạm bảo vệ"]
    D -- "Có" --> F["Lập phạm vi hạn chế và ngoại lệ có căn cứ"]
    D -- "Không" --> G["Giải thích kết quả và quyền liên quan theo quy định"]
    E --> F
    F --> H["Áp dụng cổng chặn ở nguồn và pipeline liên quan"]
    H --> I["Đồng bộ downstream, bên nhận, cache, queue"]
    I --> J["Kiểm chứng, ghi nhận và phản hồi"]
    J --> K["Giám sát căn cứ/tình trạng tranh chấp"]
    K --> L{"Có điều kiện gỡ hạn chế hợp lệ?"}
    L -- "Chưa" --> K
    L -- "Có" --> M["Đánh giá, thông tin trước khi gỡ nếu áp dụng"]
    M --> N["Gỡ đúng phạm vi, đối soát và ghi dấu vết"]
```

Sơ đồ chỉ thể hiện **trình tự quản trị tham khảo**. Một yêu cầu có thể cần xử lý khác tùy điều kiện luật định, tính khẩn cấp, ngoại lệ và thời hạn. Nhánh “chưa rõ” không có nghĩa tự động quyết định quyền đã được chấp nhận; việc áp dụng biện pháp tạm thời cần có căn cứ và quản trị thích hợp.

### 7.2. Bước 1 – Tiếp nhận qua nhiều kênh

Yêu cầu có thể đến từ cổng tài khoản, biểu mẫu hỗ trợ, email, điện thoại hoặc người đại diện hợp lệ. Nhân viên cần biết cách phân loại mà không buộc cá nhân sử dụng thuật ngữ pháp lý.

Nên ghi **mã yêu cầu, thời điểm, kênh, người tiếp nhận, nội dung phạm vi cần thiết** và cách liên hệ an toàn; không chép toàn bộ thông tin nhạy cảm vào nhiều hệ thống quản lý vé nếu một tham chiếu là đủ.

### 7.3. Bước 2 – Xác minh người yêu cầu tương xứng

Cần tránh kẻ khác lợi dụng tính năng hạn chế để phá hoạt động tài khoản hoặc tiết lộ thông tin. Tuy nhiên, **không mặc định yêu cầu ảnh giấy tờ đầy đủ** nếu có thể xác minh qua phiên đăng nhập, phương thức xác thực phù hợp hoặc bước xác minh giới hạn.

Đối với trẻ em hoặc người có đại diện, cần đánh giá tư cách và phạm vi đại diện theo quy định áp dụng, đồng thời cân nhắc lợi ích/quyền riêng tư của chính người có dữ liệu.

### 7.4. Bước 3 – Xác định tính hợp lệ và giới hạn

Bộ phận phụ trách đánh giá điều kiện của quyền, trường dữ liệu, mục đích và thao tác liên quan. Nếu một yêu cầu được nêu quá rộng hoặc không rõ, có thể cần trao đổi để hiểu **chủ thể muốn ngừng xử lý gì** mà không gây trì hoãn không phù hợp.

Một số tình huống có thể đòi bảo toàn dữ liệu, một số đòi ngừng xử lý thứ cấp; không áp dụng một mẫu mặc định “xóa và khóa tài khoản”.

### 7.5. Bước 4 – Áp dụng trạng thái có hiệu lực

Ghi nhận trạng thái hạn chế trong hệ thống đáng tin, đưa điều kiện vào cổng truy cập/xử lý, xử lý những job đã xếp hàng và truyền trạng thái đến các hệ thống phụ thuộc. Đặt người chịu trách nhiệm đối soát và xử lý lỗi.

**Đánh dấu trạng thái trong CRM không đủ** nếu kho phân tích và dịch vụ gửi thông báo vẫn tiếp tục xử lý dữ liệu nằm trong phạm vi bị hạn chế.

### 7.6. Bước 5 – Kiểm chứng và phản hồi

Ghi lại hoạt động nào đã bị hạn chế, hệ thống/bên nhận nào đã xác nhận, ngoại lệ được áp dụng, việc nào đang chờ, các mốc rà soát và cách cá nhân có thể liên hệ. Không thông báo “đã dừng mọi xử lý” khi thực tế chỉ một phần pipeline đã cập nhật.

### 7.7. Bước 6 – Theo dõi và kết thúc

Hạn chế có thể tồn tại đến khi một điều kiện cụ thể được giải quyết. Khi định gỡ hạn chế, cần xác định căn cứ đã thay đổi, kiểm tra các quyền hoặc ràng buộc còn hiệu lực, thông báo trước nếu quy định yêu cầu và đối soát sau khi khôi phục hoạt động được phép.

## 8. Tìm đúng dữ liệu và phạm vi hạn chế

### 8.1. Cần dữ liệu inventory và lineage

Khi một cá nhân yêu cầu không dùng dữ liệu X, phải xác định:

- **Kho chuẩn** chứa dữ liệu X.
- Những bản sao đồng bộ, cache, search index và bảng báo cáo giữ X.
- Pipeline ETL/ELT, stream, queue đang chuyển X.
- Nhãn, điểm số và dự đoán **dẫn xuất** từ X.
- Nhân viên, bộ phận và hệ thống nào có quyền truy cập.
- Bên thứ ba hoặc nhà thầu phụ nào đã nhận X theo phạm vi có liên quan.
- Những bản ghi hỗn hợp liên quan nhiều người hoặc nhiều mục đích.

Nếu thiếu bản đồ, tổ chức có thể đánh dấu hồ sơ nguồn nhưng vẫn để dữ liệu cũ được sử dụng bởi một mô hình hoặc chiến dịch bên ngoài.

### 8.2. Phân loại phạm vi theo nhiều chiều

| Chiều | Ví dụ phạm vi | Nguy cơ khi bỏ qua |
| --- | --- | --- |
| **Chủ thể dữ liệu** | Học viên A | Chặn nhầm hồ sơ người khác |
| **Trường hoặc tập dữ liệu** | Điểm bài số 5 đang tranh chấp | Để dữ liệu dẫn xuất từ điểm cũ tiếp tục chạy |
| **Mục đích** | Xếp hạng cấp học bổng | Tắt cả chức năng học tập không liên quan |
| **Thao tác** | Ra quyết định, chia sẻ, lập hồ sơ | Chỉ ẩn UI nhưng pipeline vẫn dự đoán |
| **Kho/luồng** | Database, warehouse, model feature store | Bỏ sót bản sao downstream |
| **Bên nhận** | Nhà cung cấp phân tích | Không phối hợp với bên đã được chuyển dữ liệu |
| **Thời gian** | Trong thời gian xác minh tranh chấp | Gỡ quá sớm hoặc để trạng thái vô hạn không rà soát |
| **Ngoại lệ được phép** | Lưu giữ có kiểm soát hoặc xử lý theo điều kiện cụ thể | Chặn cả thao tác phải tiếp tục hoặc để ngoại lệ quá rộng |

**Không nên coi “toàn bộ tài khoản bị hạn chế” là kết luận mặc định**. Tổ chức cần xác định chính xác phạm vi pháp lý và hệ thống có thể thực thi nó đến đâu. Nếu giới hạn kỹ thuật chưa đủ tinh, phải đánh giá biện pháp an toàn tạm thời và kế hoạch khắc phục.

### 8.3. Dữ liệu kết hợp nhiều người

Một hồ sơ hợp đồng có thể chứa tên hai bên, một ảnh lớp chứa nhiều học viên hoặc một yêu cầu hỗ trợ có thông tin của người thứ ba. Cần cân nhắc quyền của các chủ thể khác và điều kiện xử lý theo từng bản ghi; không tự ý hạn chế/xóa toàn bộ tài liệu bất chấp tác động tới người liên quan.

## 9. Những thao tác nào cần kiểm soát khi dữ liệu đang bị hạn chế?

| Loại thao tác | Cách đánh giá trong giai đoạn hạn chế | Ví dụ kỹ thuật |
| --- | --- | --- |
| **Lưu dữ liệu** | Xem điều kiện được tiếp tục lưu, bảo mật và mục đích | Giữ bản ghi đang tranh chấp ở kho kiểm soát |
| **Hiển thị/truy cập** | Kiểm tra ai được phép xem trong phạm vi nào | Chỉ người có thẩm quyền xử lý yêu cầu được mở hồ sơ |
| **Cập nhật và xác minh** | Có được phép để kiểm tra/cải chính không, theo điều kiện nào | Đối chiếu bản gốc và điều chỉnh khi phù hợp |
| **Phân tích/thống kê** | Có dùng dữ liệu cá nhân bị hạn chế cho mục đích không được phép không? | Chặn job xây đặc trưng hoặc báo cáo cá nhân |
| **Lập hồ sơ/AI** | Có tạo điểm/nhãn hoặc quyết định mới từ dữ liệu bị hạn chế không? | Không tính điểm mới cho quyết định thuộc phạm vi chặn |
| **Ra quyết định tự động** | Có thể gây hậu quả trong lúc tranh chấp không? | Không dùng điểm chưa xác minh để từ chối |
| **Tiếp thị/gửi thông báo** | Mục đích nào bị ảnh hưởng; còn hoạt động nào được phép? | Ngừng chiến dịch liên quan nhưng vẫn xét thông báo cần thiết riêng |
| **Chia sẻ/ xuất dữ liệu** | Bên nhận và mục đích có thuộc ngoại lệ hoặc phạm vi được phép không? | Chặn API export trong lúc hạn chế |
| **Sao lưu/khôi phục** | Giữ theo chính sách backup phù hợp, không tái kích hoạt xử lý bị chặn | Restore không làm mất trạng thái hạn chế |
| **Xóa dữ liệu** | Xác định có được/ phải xóa theo quyền/nghĩa vụ hay cần giữ phục vụ tranh chấp | Không xóa chứng cứ mà cá nhân cần giữ trong trường hợp phù hợp |

Không thể lập bảng “luôn được phép” hoặc “luôn cấm” cho tất cả hoạt động nếu chưa xét luật áp dụng và hoàn cảnh. Đặc biệt, **giữ dữ liệu vì một ngoại lệ** không có nghĩa được sử dụng dữ liệu ấy cho các mục đích không liên quan.

## 10. Phân biệt trạng thái hạn chế với cờ đồng ý

Giả sử một ứng dụng lưu hai loại trạng thái:

- `consent_marketing = false`: thể hiện người dùng không cho phép mục đích tiếp thị đang dựa trên consent.
- `processing_restriction = active`: thể hiện một yêu cầu/điều kiện hạn chế xử lý cụ thể được xác định theo quy định áp dụng.

Hai trạng thái này có thể cùng tồn tại nhưng **không thay thế nhau**:

1. Rút lại đồng ý cho một mục đích có thể làm ngừng hoạt động dựa trên consent ấy mà không phải mọi khi đều phát sinh quyền hạn chế theo một điều khoản riêng.
2. Hạn chế xử lý do tranh chấp độ chính xác có thể liên quan đến một dữ liệu đang được dùng theo điều kiện xử lý khác, không phụ thuộc consent.
3. Không được coi `consent = true` như cách vượt qua một hạn chế còn hiệu lực.
4. Không nên tự ý đổi căn cứ xử lý chỉ để tiếp tục hoạt động mà người dùng đang có quyền yêu cầu hạn chế, khi điều kiện pháp lý không cho phép.

**Kiểm tra hoạt động thực tế cần nhiều điều kiện:** mục đích hợp lệ, căn cứ xử lý, trạng thái quyền/chọn lựa, phạm vi hạn chế, vai trò truy cập, dữ liệu cần và chính sách lưu giữ.

## 11. Mô hình trạng thái cho yêu cầu hạn chế

Một hệ thống xử lý nhiều yêu cầu cần phân biệt **trạng thái vụ việc** với **trạng thái đang được thực thi trên dữ liệu**.

### 11.1. Trạng thái vụ việc (request workflow)

| Trạng thái | Ý nghĩa | Lưu ý |
| --- | --- | --- |
| `received` | Đã tiếp nhận yêu cầu | Chưa khẳng định điều kiện quyền đã thỏa |
| `identity_verification` | Đang xác minh người yêu cầu | Không nên thu thêm dữ liệu quá mức |
| `scope_assessment` | Đang đánh giá phạm vi và luật áp dụng | Có thể cần biện pháp tạm thời tùy bối cảnh |
| `approved` | Yêu cầu được xác định thuộc phạm vi xử lý | Cần hành động thực thi, không chỉ đổi trạng thái vé |
| `enforcing` | Đang áp dụng ở các hệ thống | Có thể có đích chưa hoàn thành |
| `active_and_verified` | Trạng thái hạn chế đã được kiểm chứng theo phạm vi | Không có nghĩa tất cả hoạt động dữ liệu đều dừng |
| `reviewing_release` | Đang xét điều kiện gỡ hạn chế | Phải kiểm tra quyền và thủ tục thông báo |
| `released` | Đã gỡ theo phạm vi phù hợp | Không tự động bật lại mọi mục đích khác |
| `closed_with_explanation` | Yêu cầu không thuộc phạm vi hoặc xử lý theo hướng khác | Phản hồi minh bạch, lưu hồ sơ phù hợp |

### 11.2. Trạng thái thực thi (enforcement state)

Có thể sử dụng các khái niệm độc lập:

- `unrestricted`: không có hạn chế được ghi nhận cho phạm vi đang xét; **không** đồng nghĩa mọi hoạt động được phép.
- `pending_restriction`: trạng thái cần xử lý và cân nhắc chặn tạm theo chính sách/điều kiện thích hợp.
- `restricted`: hạn chế có hiệu lực với các thao tác/mục đích cụ thể.
- `release_pending`: dự kiến gỡ nhưng chưa được phép cho hệ thống tự tiếp tục.
- `restricted_with_exception`: chỉ những thao tác được phê duyệt theo điều kiện ngoại lệ phù hợp mới được xử lý.

Không nên lưu một cờ `active = false` và cho rằng nó giải thích được lý do, phạm vi, người phê duyệt, ngoại lệ và mốc hiệu lực.

### 11.3. Trạng thái có thể chồng lấn

Một học viên có hai yêu cầu: tranh chấp điểm của bài A và phản đối một xử lý khác. Nếu yêu cầu thứ nhất được giải quyết, hệ thống không được **gỡ toàn bộ trạng thái chặn** trong khi yêu cầu thứ hai vẫn còn hiệu lực. Cần quản lý theo **ID hạn chế, phạm vi và điều kiện**, rồi tính trạng thái áp dụng từ tất cả các yêu cầu có liên quan.

## 12. Kiến trúc thực thi hạn chế xử lý

### 12.1. Cổng quyết định ở nơi sử dụng dữ liệu

Một thiết kế có thể có **restriction registry** lưu trạng thái có hiệu lực theo chủ thể, dữ liệu, mục đích và thao tác. Các dịch vụ muốn xử lý dữ liệu thuộc diện kiểm soát phải kiểm tra trạng thái đáng tin cậy ở thời điểm phù hợp.

```mermaid
flowchart LR
    A["Tiếp nhận và đánh giá yêu cầu"] --> B["Restriction registry và audit trail"]
    B --> C["Policy decision service"]
    D["Ứng dụng nghiệp vụ"] --> C
    E["Pipeline phân tích / ML"] --> C
    F["Dịch vụ xuất dữ liệu"] --> C
    C --> G["Chỉ cho phép xử lý phù hợp"]
    C --> H["Chặn hoặc chuyển xem xét"]
    B --> I["Outbox thay đổi trạng thái"]
    I --> J["Cache, search, queue và bên nhận"]
    J --> K["Ack, retry và đối soát"]
    K --> B
```

Với hệ thống phân tán, không nhất thiết mọi thao tác đều gọi một dịch vụ mạng trung tâm. Có thể dùng trạng thái đã phân phối, cache ngắn hoặc bộ lọc tại nguồn, **miễn là có thiết kế nhất quán, kiểm soát độ trễ, xử lý lỗi và mức rủi ro tương xứng**.

### 12.2. Hai nguyên tắc quan trọng

**Chặn đúng chỗ:** Nếu API chính đã chặn nhưng job batch lấy dữ liệu từ bản sao lưu hoặc warehouse vẫn chạy, hạn chế chưa được thực thi đúng phạm vi.

**Không dùng trạng thái không chắc chắn như sự cho phép mặc định:** Với xử lý có rủi ro và thuộc phạm vi chặn, khi không lấy được trạng thái đáng tin, hệ thống cần hành vi dự phòng được đánh giá theo yêu cầu và rủi ro (ví dụ chặn tạm, đưa vào hàng chờ xem xét). Không nên tự động cho phép tất cả chỉ vì dịch vụ policy lỗi.

### 12.3. Đường xử lý ngoại lệ

Một số quy định cho phép thao tác nhất định khi dữ liệu bị hạn chế. Không nên triển khai một cờ `admin_override=true` dùng cho mọi trường hợp. Nếu một ngoại lệ thực sự được phép, cần quản lý **loại thao tác, căn cứ, người phê duyệt, hạn hiệu lực, dữ liệu áp dụng và bằng chứng kiểm soát**.

## 13. Ví dụ metadata và sự kiện hạn chế

### 13.1. Mẫu bản ghi quy tắc hạn chế

```yaml
restriction_id: RES-20261130-1042
subject_ref: LEARNER-1042
request_ref: CASE-20261130-0018
data_scope:
  - learning_score:lesson-05
purpose_scope:
  - scholarship_eligibility
blocked_operations:
  - profiling
  - automated_decision
  - downstream_export
state: restricted
effective_at: "2026-11-30T03:20:00Z"
review_trigger: accuracy_dispute_resolved
owner: privacy_request_team
legal_assessment_ref: approved-case-assessment
```

Đây là **mẫu metadata giả lập**, không chứa dữ liệu thật và không chứng minh quyền đã được đánh giá hợp lệ. Trường `legal_assessment_ref` phải tham chiếu đến hồ sơ thực tế; phạm vi thao tác cần được kiểm tra theo luật áp dụng.

### 13.2. Sự kiện thay đổi

```json
{
  "event_id": "evt-restriction-0108",
  "restriction_id": "RES-20261130-1042",
  "event_type": "restriction_applied",
  "subject_ref": "LEARNER-1042",
  "scope_version": 2,
  "effective_at": "2026-11-30T03:20:00Z",
  "recorded_at": "2026-11-30T03:20:01Z",
  "source": "privacy_request_service",
  "correlation_id": "case-0018"
}
```

Sự kiện chỉ ghi phần metadata đủ để truy vết. Không cần chép tên học viên, nội dung tranh chấp hoặc toàn bộ điểm thi vào mọi event.

### 13.3. Phân biệt thời điểm và bằng chứng

- `effective_at`: mốc trạng thái có hiệu lực theo chính sách và điều kiện đã xác lập.
- `recorded_at`: mốc hệ thống ghi event.
- `propagated_at`/ack từ đích: thời điểm trạng thái được phân phối/xác nhận áp dụng, khi có thiết kế như vậy.
- `reviewed_at`: thời điểm người chịu trách nhiệm rà soát.
- `released_at`: mốc gỡ hạn chế sau khi thực hiện điều kiện phù hợp.

Không nên coi “đã phát sự kiện” là “mọi đích đã hoàn thành”, cũng không nên dùng đồng hồ client không đáng tin để quyết định hiệu lực.

## 14. Ví dụ cổng kiểm tra trên máy chủ

Đoạn JavaScript dưới đây mô phỏng một **bộ lọc thao tác**. Nó không tự xác định quyền pháp lý và không phải thiết kế sản xuất đầy đủ.

```javascript
const activeRestrictions = [
  {
    id: "RES-01",
    subjectRef: "LEARNER-1042",
    dataTags: ["learning_score:lesson-05"],
    purposes: ["scholarship_eligibility"],
    blockedOperations: ["profiling", "automated_decision"],
    active: true
  }
];

function canExecute({ subjectRef, dataTags, purpose, operation }) {
  const relevant = activeRestrictions.filter((restriction) => {
    if (!restriction.active) return false;
    if (restriction.subjectRef !== subjectRef) return false;
    if (!restriction.purposes.includes(purpose)) return false;

    const touchesRestrictedData = dataTags.some((tag) =>
      restriction.dataTags.includes(tag)
    );
    return touchesRestrictedData;
  });

  const blocked = relevant.some((restriction) =>
    restriction.blockedOperations.includes(operation)
  );

  return !blocked;
}

const decision = canExecute({
  subjectRef: "LEARNER-1042",
  dataTags: ["learning_score:lesson-05"],
  purpose: "scholarship_eligibility",
  operation: "automated_decision"
});
// false: quyết định nằm trong phạm vi đã đánh dấu hạn chế.
```

**Giới hạn quan trọng:**

1. Kết quả `true` chỉ có nghĩa **không bị quy tắc hạn chế minh họa chặn**; nó **không** chứng minh hoạt động có căn cứ xử lý, đủ quyền truy cập, phù hợp mục đích hoặc đáp ứng yêu cầu pháp lý khác.
2. Chính sách thực tế không nên dựa vào `purpose` hay `dataTags` do client tự khai báo. Chúng phải được xác lập/kiểm tra bởi phía máy chủ, từ danh mục và luồng dữ liệu đáng tin.
3. Ví dụ không có cơ chế phạm vi nhiều hệ thống, ngoại lệ theo luật, phiên bản, lưu trạng thái hay xử lý khi không truy cập được registry. Trong sản phẩm, cần cách **từ chối hoặc chuyển xem xét an toàn** khi trạng thái chưa xác định, tương xứng rủi ro.
4. Phải kiểm tra các hạn chế chồng lấn: một yêu cầu được gỡ không nên làm hoạt động tiếp tục nếu yêu cầu khác vẫn chặn.
5. Chỉ viết điều kiện trên API chưa bảo đảm các pipeline batch, export, ML hoặc bên nhận đã tuân thủ.

## 15. Hạn chế xử lý ở hệ thống phân tán

### 15.1. Đồng bộ và độ trễ

Một trạng thái hạn chế thường phải đi đến nhiều nơi:

- Database nghiệp vụ và read replica.
- Cache ứng dụng hoặc edge cache.
- Search index.
- ETL/ELT, warehouse và bảng báo cáo.
- Event stream, queue, dead-letter queue.
- Feature store và hệ thống tạo nhãn/dự đoán.
- Dịch vụ gửi thông báo hoặc tiếp thị.
- Đối tác được chia sẻ dữ liệu theo phạm vi liên quan.

**Không thể giả định cập nhật một hàng dữ liệu sẽ tự lan đúng đến mọi hệ thống.** Một số bản sao có độ trễ; một số bảng dẫn xuất không chứa cột trạng thái hạn chế; một số đối tác có vòng đời riêng.

### 15.2. Chặn xử lý trước khi trạng thái đến đích

Ví dụ một queue đã chứa lệnh gửi báo cáo có dữ liệu đang bị hạn chế. Nếu consumer chỉ đọc trạng thái tại lúc tạo message, lệnh vẫn có thể chạy sau khi hạn chế có hiệu lực. Những phương án cần xem xét:

- **Kiểm tra lại tại điểm thực thi** trước thao tác thuộc phạm vi chặn.
- Gắn `policy_version` hoặc `restriction_version` để phát hiện trạng thái cũ.
- Hủy, trì hoãn, đánh dấu hoặc chuyển xem xét các công việc đang chờ theo phạm vi.
- Đối soát những job đã chạy trong khoảng có độ trễ, theo yêu cầu và rủi ro.
- Dùng cơ chế retry có idempotency để tránh tạo lệnh trái chiều hoặc gửi lặp.

### 15.3. Đừng mặc định tái xử lý tất cả sau khi gỡ

Khi một hạn chế được gỡ hợp lệ, không có nghĩa phải **chạy lại mọi chiến dịch, gửi bù mọi thông báo hoặc tính lại mọi quyết định trong thời gian tạm dừng**. Cần đánh giá mục đích, trạng thái lựa chọn, thời hạn, tính cập nhật và hậu quả của việc chạy bù.

Một job tiếp thị bị chặn vào tuần trước không nên tự phát lại chỉ vì hôm nay một trường dữ liệu được xác minh xong.

### 15.4. Chia sẻ sang bên nhận ngoài

Cần biết bên nhận có khả năng nhận và thực thi thông tin hạn chế hay không. Ví dụ một đối tác phân tích đã giữ bản sao có thể phải ngừng xử lý một phần dữ liệu trong phạm vi luật/hợp đồng áp dụng. Nên thiết kế trao đổi trạng thái có xác nhận, trách nhiệm xử lý, hạn lưu, đối soát và kênh sự cố.

Nếu bên nhận không thể thực thi hạn chế phù hợp, đó là vấn đề kiến trúc và quản trị **phải được phát hiện khi lựa chọn đối tác**, không chỉ khi có khiếu nại.

## 16. Backup, snapshot và phục hồi

### 16.1. Sao lưu không giống xử lý nghiệp vụ thông thường

Bản sao lưu phục vụ khả năng phục hồi có thể có chính sách và đặc tính kỹ thuật khác database hoạt động. Trong những chế độ pháp lý có giới hạn thao tác khi dữ liệu bị hạn chế, cần đánh giá **việc tiếp tục lưu bản backup, quyền truy cập và cách sử dụng lại** theo điều kiện cụ thể.

Một backup không nên trở thành nguồn truy vấn cho mục đích phân tích hoặc marketing chỉ vì chứa bản ghi vẫn còn lưu.

### 16.2. Ngăn dữ liệu bị hạn chế tái hoạt động sau restore

Nếu hệ thống khôi phục từ bản backup cũ, trạng thái hạn chế có thể bị mất hoặc bị ghi đè. Có thể cần:

1. Giữ registry/trạng thái quyền ở khu vực được kiểm soát và có kế hoạch khôi phục riêng phù hợp.
2. Ghi nhận mốc hiệu lực và phiên bản để đồng bộ lại sau restore.
3. Chặn các pipeline có rủi ro cho đến khi trạng thái quyền được xác nhận.
4. Tái áp dụng quy tắc hạn chế còn hiệu lực trước khi phục vụ dữ liệu vào mục đích bị chặn.
5. Kiểm thử kịch bản phục hồi trong môi trường an toàn, sử dụng dữ liệu giả khi có thể.

### 16.3. Vòng đời hữu hạn của backup

Một lý do như “dữ liệu đang bị hạn chế nên phải giữ mọi backup vĩnh viễn” là kết luận không có cơ sở chung. Thời hạn backup, nghĩa vụ lưu giữ và cách xóa phải dựa trên mục đích, luật, khả năng phục hồi và biện pháp bảo vệ phù hợp.

## 17. Khi nào cần thông báo cho bên nhận và cá nhân?

### 17.1. Phối hợp với bên nhận

Trong **khuôn khổ GDPR**, Điều 19 quy định việc thông báo cho bên nhận về một số hành động, bao gồm hạn chế xử lý theo Điều 18, với ngoại lệ khi không thể thực hiện hoặc đòi hỏi nỗ lực không tương xứng; có cả quy định về thông tin bên nhận khi chủ thể yêu cầu trong phạm vi điều khoản.

Trong bối cảnh khác, điều kiện và nghĩa vụ có thể khác. Về mặt thiết kế, tổ chức nên biết **dữ liệu đã chuyển cho ai, mục đích gì, trách nhiệm của bên đó và cơ chế thông báo/đối soát** khi luật hoặc cam kết áp dụng yêu cầu.

### 17.2. Thông báo trong quá trình xử lý yêu cầu

Một thông báo rõ ràng có thể giải thích:

- Đã nhận yêu cầu, mã theo dõi và kênh liên hệ.
- Có cần xác minh thêm thông tin nào theo mức cần thiết không.
- Dữ liệu và mục đích nào đang được xem xét.
- Trạng thái thực hiện hoặc kết quả, kèm phạm vi được phép công bố.
- Có những hoạt động nào vẫn được tiếp tục theo căn cứ/ngoại lệ phù hợp.
- Cách cá nhân bổ sung thông tin hoặc thực hiện quyền khác.
- Mốc phản hồi theo **quy định và chính sách áp dụng**, không đưa ra hứa hẹn chung không được kiểm chứng.

Không nên viết “tất cả dữ liệu của bạn đã bị đóng băng” khi hệ thống chỉ hạn chế một trường hoặc mục đích.

### 17.3. Thông tin trước khi gỡ hạn chế

Trong phạm vi **Điều 18(3) GDPR**, bên kiểm soát phải thông tin cho chủ thể dữ liệu **trước khi việc hạn chế xử lý được gỡ**. Điều này cần được chuyển thành một bước vận hành có khả năng chứng minh, không chỉ là lời nhắc trong tài liệu quy trình.

Ở hệ thống pháp luật khác, phải xác định nghĩa vụ cụ thể. Ngay khi không có yêu cầu pháp lý hoàn toàn giống, việc minh bạch về thay đổi trạng thái vẫn có thể là thực hành quản trị phù hợp.

## 18. Gỡ hạn chế xử lý: điều kiện và kiểm soát

### 18.1. Không gỡ chỉ vì đã hết một khoảng thời gian cấu hình tùy ý

Một yêu cầu bị hạn chế do tranh chấp độ chính xác cần được xem xét khi **việc xác minh đã hoàn thành theo điều kiện áp dụng**; việc tự đặt một TTL 24 giờ để bật lại xử lý có thể không phản ánh nội dung quyền.

Tương tự, khi hạn chế phát sinh trong lúc đánh giá phản đối xử lý, phải có kết quả đánh giá tương ứng. Không nên dùng lịch chạy batch làm “thời điểm hết quyền”.

### 18.2. Kiểm tra trước khi gỡ

- Điều kiện/căn cứ áp dụng đã thay đổi thật chưa?
- Ai có thẩm quyền quyết định và bằng chứng nào hỗ trợ?
- Dữ liệu nguồn đã được sửa/đánh dấu tranh chấp hoặc còn phải giữ nguyên?
- Có yêu cầu hạn chế khác, rút đồng ý, phản đối hoặc nghĩa vụ lưu giữ nào vẫn còn không?
- Người có dữ liệu đã được thông tin **trước khi gỡ**, nếu quy định yêu cầu?
- Các hệ thống và đối tác có nhận đúng phiên bản gỡ không?
- Những dữ liệu dẫn xuất, mô hình, job đang chờ có cần tái tính hay kiểm tra trước khi dùng lại không?
- Có thể chứng minh mốc gỡ và hệ quả thực tế của thay đổi không?

### 18.3. Gỡ đúng phạm vi

Một người có hai hạn chế đang hoạt động: dữ liệu X bị tranh chấp và dữ liệu Y được giữ cho một yêu cầu pháp lý. Khi X đã được giải quyết, chỉ hạn chế liên quan đến X có thể được gỡ theo điều kiện phù hợp; **không xóa mọi yêu cầu hạn chế theo chủ thể**.

### 18.4. Không chuyển trạng thái “unrestricted” thành quyền dùng vô hạn

Sau khi gỡ một hạn chế, vẫn phải kiểm tra căn cứ xử lý, giới hạn mục đích, tính cần thiết, thông báo, lựa chọn hợp lệ, dữ liệu đã hết hạn và các quyền khác. `unrestricted` chỉ có nghĩa **không còn hạn chế cụ thể ấy**, không có nghĩa “được phép mọi xử lý”.

## 19. Trường hợp dữ liệu cần cho tranh chấp hoặc yêu cầu pháp lý

Trong một số tình huống, cá nhân cần giữ hồ sơ làm bằng chứng nhưng không muốn tổ chức tiếp tục khai thác. Điều này làm nổi bật sự khác nhau giữa **lưu giữ được phép** và **sử dụng tiếp cho mục đích khác**.

Ví dụ một người lao động yêu cầu kiểm tra dữ liệu đánh giá hiệu suất mà họ cho là sai. Hồ sơ có thể cần được giữ để giải quyết tranh chấp theo điều kiện áp dụng, nhưng việc sử dụng dữ liệu đang tranh chấp để tự động phân loại hoặc quảng bá hồ sơ cho một mục đích mới cần được đánh giá riêng.

**Không tự cho rằng có tranh chấp là được phép giữ tất cả dữ liệu vĩnh viễn.** Cần xác định yêu cầu pháp lý, dữ liệu liên quan, thời hạn, quyền truy cập, việc xử lý ngoại lệ và cách kết thúc.

### 19.1. Phân tách kho hoặc quyền khi cần

Tùy kiến trúc, có thể sử dụng:

- Đánh dấu dữ liệu không được dùng cho pipeline thông thường.
- Tách dữ liệu sang khu vực có quyền truy cập giới hạn.
- Vô hiệu hóa bản sao dùng cho quảng cáo hoặc phân tích.
- Chỉ cho nhóm xử lý tranh chấp truy cập trong phạm vi cần thiết.
- Ghi nhận các ngoại lệ có phê duyệt thay vì mở rộng quyền cho toàn bộ nhân viên.

Không nhất thiết mọi trường hợp đều phải “di chuyển vật lý dữ liệu”. Mục tiêu là **kiểm soát hiệu quả hoạt động xử lý**, tránh tạo thêm bản sao không cần hoặc làm sai lệch nguồn bằng chứng.

## 20. Tác động đến AI, hồ sơ suy luận và quyết định tự động

### 20.1. Vì sao chỉ chặn dữ liệu gốc có thể chưa đủ?

Một hệ thống lấy điểm bài học để tạo:

1. Số lần hoàn thành bài.
2. Nhãn “đang gặp khó khăn”.
3. Điểm dự đoán “nguy cơ bỏ học”.
4. Danh sách ưu tiên xét hỗ trợ.

Nếu điểm nguồn đang tranh chấp, việc tiếp tục sử dụng **nhãn hoặc điểm dẫn xuất** có thể làm cho hạn chế xử lý bị vô hiệu hóa về mặt thực tiễn. Cần biết dữ liệu dẫn xuất liên hệ nguồn nào, được tính lúc nào và đang dùng cho quyết định gì.

### 20.2. Giới hạn mô hình phụ thuộc nguồn

Những biện pháp có thể cân nhắc:

- Không lấy bản ghi đang bị hạn chế làm đầu vào cho suy luận mới trong phạm vi xử lý bị chặn.
- Tạm loại đầu ra dẫn xuất còn phụ thuộc dữ liệu chưa được kiểm chứng khỏi quy trình quyết định tương ứng.
- Đánh dấu bản ghi mô hình cần kiểm tra lại hoặc tái tính sau khi nguồn được cập nhật.
- Theo dõi model feature store, batch scoring, cache dự đoán và hệ thống downstream.
- Rà soát việc sử dụng dữ liệu cho **huấn luyện** theo mục đích, thời điểm và điều kiện áp dụng; không tự động kết luận mọi mô hình đã huấn luyện phải xóa hoặc giữ nguyên trong mọi trường hợp.

### 20.3. Quyền phản hồi và xem xét bởi con người

Nếu người dùng bị ảnh hưởng bởi một quyết định tự động dựa trên dữ liệu đang bị tranh chấp, có thể cần quy trình đối soát và người có thẩm quyền xem xét theo điều kiện áp dụng. Một mô hình đưa ra nhãn hay điểm số **không chứng minh thông tin đúng hoặc quyết định công bằng**.

Không được gắn nhãn chắc chắn như “học viên thiếu năng lực” chỉ từ tín hiệu hoạt động chưa được xác minh. Lời giải thích nên nêu dữ liệu nào bị tranh chấp, trạng thái xem xét và hành động tiếp theo ở mức được phép, tránh tiết lộ dữ liệu nhạy cảm không cần thiết.

### 20.4. Hạn chế không luôn đồng nghĩa xóa mô hình

Khi quyền hạn chế được thực hiện, cần phân biệt **dữ liệu đầu vào**, **đầu ra cá nhân**, **mô hình đã học** và **các thao tác xử lý còn tiếp tục**. Tác động và biện pháp kỹ thuật khác nhau đáng kể; phải đánh giá pháp luật, quan hệ dữ liệu, khả năng nhận diện, mục đích và tính khả thi thay vì đưa ra cam kết xóa mô hình phổ quát.

## 21. Tình huống thực hành 1: Tranh chấp điểm học tập

### 21.1. Bối cảnh

Học viên A đã nộp bài cuối nhưng hệ thống ghi “chưa nộp”. Điểm tổng bị giảm. Một quy trình tự động dự kiến dùng điểm đó để xét cấp chứng chỉ và phân bổ suất học nâng cao. Học viên yêu cầu kiểm tra dữ liệu và hạn chế việc dùng điểm đang sai trong lúc xem xét.

### 21.2. Sơ đồ luồng dữ liệu

```mermaid
flowchart TD
    A["Hệ thống nộp bài"] --> B["Kho kết quả học tập"]
    B --> C["Cache tiến độ"]
    B --> D["Bảng tổng hợp điểm"]
    D --> E["Điểm/nhãn xét hỗ trợ"]
    E --> F["Quyết định cấp quyền lợi"]
    B --> G["Bản xuất cho giáo viên"]
    H["Yêu cầu hạn chế phù hợp"] --> I["Restriction registry"]
    I --> D
    I --> E
    I --> F
    I --> G
```

Các mũi tên từ registry biểu thị **kiểm soát hoặc phối hợp**, không phải truyền nguyên dữ liệu cá nhân sang mọi hệ thống.

### 21.3. Phân tích và hành động

| Hạng mục | Rủi ro | Cách xử lý cần cân nhắc |
| --- | --- | --- |
| Bản ghi nộp bài | Sự kiện gửi bị mất hoặc trễ | Kiểm chứng từ nguồn, bản ghi kỹ thuật và các xác nhận |
| Điểm tổng | Dùng điểm cũ khi chưa giải quyết | Đánh dấu tranh chấp; ngăn dùng trong các quyết định thuộc phạm vi hạn chế |
| Cache và bảng báo cáo | Trạng thái cũ tiếp tục xuất hiện | Vô hiệu hóa hoặc đánh dấu dữ liệu, kiểm tra downstream |
| Điểm dự đoán | Nhãn dựa trên dữ liệu không chắc đúng | Hạn chế dùng cho quyết định liên quan; xác định cách tái tính khi phù hợp |
| Xét chứng chỉ | Có thể gây hậu quả cho học viên | Xem xét quy trình xử lý khi dữ liệu chưa xác minh |
| Giáo viên/đối tác | Có bản xuất hoặc nhận thông tin trước | Phối hợp cập nhật/hạn chế trong phạm vi nghĩa vụ |
| Phản hồi học viên | Không biết tiến độ và bước tiếp | Nêu phạm vi đã hạn chế, việc đang kiểm tra, kênh phản hồi |

### 21.4. Kết thúc tình huống

Khi điểm được kiểm tra và xử lý, tổ chức đánh giá điều kiện gỡ hạn chế, thông báo khi áp dụng và tính lại các quyết định/đầu ra cần điều chỉnh. Không tự động gửi lại mọi thông báo hoặc chạy lại toàn bộ chiến dịch đã tạm ngưng. Nếu học viên tiếp tục tranh chấp hoặc có hạn chế khác, cần xử lý riêng.

**Bài học:** Quyền hạn chế xử lý phải có tác dụng ở **điểm phát sinh hậu quả**, không chỉ ở nơi lưu dữ liệu nguồn.

## 22. Tình huống thực hành 2: Dữ liệu khách hàng đang tranh chấp

### 22.1. Bối cảnh

Khách hàng B phát hiện hệ thống chấm điểm rủi ro sử dụng thông tin địa chỉ cũ và một khoản giao dịch không thuộc họ. Họ yêu cầu đối soát dữ liệu và tạm không sử dụng các giá trị bị tranh chấp để ra quyết định mới, nếu thuộc điều kiện quyền hạn chế xử lý áp dụng.

Hệ thống có database giao dịch, cache đánh giá rủi ro, bảng đặc trưng, mô hình điểm và một đối tác xác minh.

### 22.2. Phân tích

Trước hết phải xác minh người yêu cầu, phạm vi dữ liệu và điều kiện luật áp dụng. Nếu biện pháp hạn chế được xác lập, cần kiểm soát cả dữ liệu nguồn và điểm rủi ro có liên quan. Đồng thời, có thể tồn tại hoạt động bảo mật, phát hiện gian lận hoặc nghĩa vụ pháp lý khác cần xem xét **theo điều kiện ngoại lệ cụ thể**, không kết luận tất cả đều bị dừng hoặc được tiếp tục.

### 22.3. Những điểm cần tránh

- Không dùng lý do “hệ thống tự động” để từ chối kiểm tra dữ liệu nguồn.
- Không công khai toàn bộ tín hiệu phòng chống gian lận nếu làm tăng nguy cơ lạm dụng hoặc tiết lộ người khác; vẫn cần thông tin và kênh phản hồi theo quy định.
- Không xóa thông tin đang cần cho một tranh chấp có căn cứ giữ phù hợp chỉ để “giải quyết nhanh”.
- Không cho mô hình chấm lại từ bản cache cũ khi hạn chế còn hiệu lực.
- Không đánh đồng xác minh địa chỉ mới với quyền tự động gỡ mọi hạn chế đã được mở.

### 22.4. Bài học

Một trạng thái hạn chế xử lý đáng tin cần **chính sách theo mục đích/thao tác và nguồn dữ liệu**, cùng cơ chế con người xử lý tranh chấp khi tác động tới cá nhân đáng kể.

## 23. Tình huống thực hành 3: Hồ sơ cần giữ để giải quyết tranh chấp

### 23.1. Bối cảnh

Một người từng dùng dịch vụ nhận thấy dữ liệu hội thoại hỗ trợ vẫn được dùng trong dự án phân tích hành vi. Người đó muốn yêu cầu tổ chức **không tiếp tục phân tích** những bản ghi liên quan trong thời gian giải quyết khiếu nại, nhưng cần giữ một số trao đổi làm bằng chứng.

### 23.2. Câu hỏi cần đánh giá

1. Pháp luật áp dụng tạo ra quyền hạn chế trong trường hợp nào và phạm vi tới đâu?
2. Dữ liệu nào cần giữ phục vụ yêu cầu pháp lý, dữ liệu nào không còn nhu cầu?
3. Pipeline phân tích, kho dữ liệu dẫn xuất, đối tác và file xuất đang dùng các bản ghi nào?
4. Có thể cô lập nội dung hội thoại và hạn chế nhóm được quyền truy cập không?
5. Trước khi gỡ, tổ chức cần thực hiện thông báo và điều kiện gì?
6. Khi vụ việc kết thúc, chính sách lưu/xóa cho từng tập dữ liệu là gì?

### 23.3. Phương án kỹ thuật

Nếu việc hạn chế và giữ dữ liệu thuộc điều kiện áp dụng, có thể lưu phần trao đổi cần thiết dưới quyền truy cập hạn chế phục vụ giải quyết tranh chấp, đồng thời ngăn các job phân tích hoặc việc chia sẻ không được phép tiếp tục xử lý phần dữ liệu bị hạn chế. Cần ghi phạm vi, người phê duyệt, thời hạn rà soát và tình trạng các bản sao.

**Bài học:** “Được giữ” và “được dùng tiếp” là hai quyết định khác nhau. Quyền hạn chế có thể làm rõ sự khác nhau đó, nhưng điều kiện cụ thể phải dựa trên luật và tình huống.

## 24. Bằng chứng và audit trail của việc hạn chế

### 24.1. Vì sao cần dấu vết kiểm toán?

Khi cá nhân hỏi “Từ lúc tôi gửi yêu cầu, hệ thống còn dùng dữ liệu của tôi không?”, tổ chức cần đối chiếu:

- Thời điểm nhận và xác minh yêu cầu.
- Căn cứ và phạm vi hạn chế đã được xác lập.
- Mốc trạng thái có hiệu lực.
- Những hệ thống/bên nhận đã được cập nhật.
- Những job bị chặn hoặc xử lý theo ngoại lệ hợp lệ.
- Các lỗi đồng bộ và biện pháp khắc phục.
- Những thay đổi/gỡ hạn chế, người quyết định và thông báo khi cần.
- Kết quả đối soát thực tế, không chỉ cờ hiện hành.

### 24.2. Phân biệt bằng chứng quyền và log nghiệp vụ

**Audit trail quyền:** Ghi quyết định, trạng thái và mốc thực hiện hạn chế.

**Log nghiệp vụ:** Ghi một xử lý cụ thể có thực sự chạy hay không, có bị chặn hoặc được phép ngoại lệ trong phạm vi phù hợp.

Hai tập thông tin có thể được đối chiếu nhưng không nên sao chép toàn bộ dữ liệu cá nhân vào hệ thống log quyền.

### 24.3. Mẫu sự kiện kiểm toán

```json
{
  "event_id": "evt-restriction-release-0002",
  "restriction_id": "RES-20261130-1042",
  "event_type": "release_approved",
  "scope_version": 3,
  "approved_by_role": "authorized_privacy_reviewer",
  "legal_assessment_ref": "review-20261208-09",
  "decision_at": "2026-12-08T06:00:00Z",
  "notification_status": "required_notice_pending",
  "enforcement_status": "still_restricted"
}
```

Ví dụ minh họa **phê duyệt gỡ** nhưng **chưa thực thi gỡ** do còn bước thông báo khi áp dụng. Phải tách kết quả phê duyệt khỏi trạng thái thực tế. Không tự động coi event `release_approved` là quyền bật lại pipeline.

### 24.4. Tránh thu thập quá mức

Không cần lưu toàn bộ nội dung tranh chấp, ảnh giấy tờ, IP/định vị chính xác và payload cá nhân trong mọi event. Dùng mã tham chiếu có kiểm soát, phân quyền và thời hạn lưu theo nhu cầu chứng minh phù hợp.

## 25. Bảo mật và Privacy by Design

### 25.1. Hạn chế xử lý cần bảo mật nhưng không chỉ là bảo mật

Một hệ thống có thể mã hóa toàn bộ dữ liệu, dùng MFA và phân quyền nghiêm ngặt nhưng vẫn xử lý dữ liệu đang bị hạn chế cho một quyết định không được phép. **Security** giúp ngăn truy cập trái phép; **privacy** còn yêu cầu giới hạn mục đích, thao tác và quyền sử dụng thực tế.

### 25.2. Các biện pháp cần thiết kế từ đầu

| Rủi ro | Biện pháp có thể xem xét |
| --- | --- |
| Một service bỏ qua trạng thái hạn chế | Cổng kiểm tra theo mục đích/thao tác, kiểm thử enforcement |
| Job batch chạy với trạng thái cũ | Kiểm tra lại trước thực thi, version và đối soát |
| Bên nhận không được thông báo | Danh mục bên nhận, quy trình đồng bộ và xác nhận |
| Admin dùng ngoại lệ không căn cứ | Phê duyệt theo loại ngoại lệ, phân quyền và audit |
| Dữ liệu dẫn xuất tiếp tục ra quyết định | Lineage tới điểm số/nhãn, kiểm soát dữ liệu nguồn và output |
| Đã gỡ một yêu cầu nhưng còn yêu cầu khác | Quản lý nhiều restriction IDs và tính hợp trạng thái |
| Restore làm mất trạng thái hạn chế | Kế hoạch phục hồi registry và bước đối soát trước mở dịch vụ |
| Lộ nội dung tranh chấp | Giảm dữ liệu ở vé hỗ trợ và audit log, quyền riêng biệt |
| Hạn chế tồn tại không được rà soát | Chủ sở hữu, điều kiện kích hoạt rà soát, giám sát vụ việc |
| Thông báo sai cho cá nhân | Kiểm chứng thực tế, nêu phạm vi và các tác vụ chưa hoàn tất |

### 25.3. Thực thi ở điểm cần quyết định

Đừng chỉ dựa vào việc một trường trong bảng có tên `restricted`. Khi tạo API mới, pipeline AI, data export hoặc tích hợp đối tác, cần kiểm tra rằng **hoạt động xử lý của chính thành phần đó** đã dùng trạng thái hạn chế theo chính sách được duyệt.

### 25.4. Thử nghiệm bằng dữ liệu giả

Có thể dựng tình huống một hồ sơ bị hạn chế trong lúc queue chứa lệnh gửi và data warehouse đang đồng bộ. Bài thử nghiệm cần kiểm tra:

- Quy tắc chặn hoạt động đúng phạm vi.
- Không chặn nhầm hoạt động ngoài phạm vi có căn cứ tiếp tục.
- Hàng đợi xử lý trạng thái mới.
- Không hồi sinh hoạt động sau restore.
- Hai yêu cầu hạn chế chồng lấn hoạt động đúng.
- Quy trình gỡ không kích hoạt lại chiến dịch ngoài ý muốn.

Ưu tiên dữ liệu giả hoặc bộ kiểm thử giảm định danh phù hợp; không sao chép hồ sơ nhạy cảm thật vào môi trường thử nghiệm chỉ để kiểm chứng cổng quyền.

## 26. Đánh giá tác động quyền riêng tư và trường hợp cần thẩm định sâu

Một thay đổi tưởng như chỉ là “thêm cờ hạn chế” có thể ảnh hưởng đến **quyết định, chia sẻ và lưu giữ** trên nhiều hệ thống. Cần cân nhắc PIA/DPIA hoặc quy trình tương ứng theo điều kiện áp dụng khi:

- Có quyết định tự động hoặc lập hồ sơ ảnh hưởng đáng kể.
- Xử lý dữ liệu trẻ em, sức khỏe, sinh trắc hoặc thông tin đặc biệt riêng tư.
- Nhiều đơn vị/đối tác dùng chung một bộ dữ liệu.
- Tổ chức không biết đầy đủ dữ liệu đã được chuyển đi đâu.
- Trạng thái hạn chế không thể được thực thi đủ nhanh hoặc đủ chính xác.
- Một ngoại lệ cho phép tiếp tục xử lý có thể ảnh hưởng lớn tới cá nhân.
- Việc hạn chế có thể ngừng những hoạt động ảnh hưởng đến an toàn, chăm sóc hoặc nghĩa vụ pháp lý và cần phân định rõ.
- Quy trình khôi phục từ backup có thể tái kích hoạt việc dùng dữ liệu bị hạn chế.

### 26.1. Những câu hỏi PIA hữu ích

1. Quyền của ai đang được hỗ trợ, và điều kiện pháp lý áp dụng là gì?
2. Có thể hạn chế đúng bản ghi/thao tác mà không gây tác động không cần thiết tới cá nhân khác không?
3. Quyết định nào có thể tiếp tục sử dụng dữ liệu đã bị tranh chấp?
4. Nếu quyền bị thực thi chậm, hậu quả có thể xảy ra là gì?
5. Có ngoại lệ hợp lệ nào và cách chứng minh phạm vi ra sao?
6. Những nơi lưu, đối tác và mô hình phụ thuộc đã được lập bản đồ đầy đủ chưa?
7. Cơ chế phản hồi có minh bạch và thực chất không?
8. Cần lưu những bằng chứng nào, đến khi nào và ai được xem?
9. Có thể kiểm thử lỗi đồng bộ, trạng thái chồng lấn và phục hồi không?
10. Ai có trách nhiệm quyết định và kiểm tra việc gỡ hạn chế?

PIA/DPIA **không tự tạo ra căn cứ pháp lý** để hạn chế hoặc tiếp tục xử lý. Đây là công cụ bổ trợ cho đánh giá quyền, mục đích, căn cứ, sự cần thiết, rủi ro và biện pháp bảo vệ.

## 27. Phân công trách nhiệm

| Vai trò | Trách nhiệm minh họa |
| --- | --- |
| **Privacy/pháp chế/tuân thủ** | Xác định luật áp dụng, điều kiện quyền, ngoại lệ, thông báo và kết luận gỡ hạn chế |
| **Bộ phận tiếp nhận/hỗ trợ** | Nhận yêu cầu, xác minh phù hợp, giải thích trạng thái, bảo vệ nội dung tranh chấp |
| **Chủ sở hữu dữ liệu/nghiệp vụ** | Xác định dữ liệu, mục đích, quyết định và tác động cần kiểm soát |
| **Backend/kiến trúc sư** | Thiết kế registry, policy gate, scope và trạng thái đa yêu cầu |
| **Data engineering/analytics/ML** | Kiểm soát dữ liệu nguồn, bản sao, dẫn xuất, batch scoring và pipeline phân tích |
| **Security** | Xác thực, phân quyền, bảo vệ log, kiểm soát ngoại lệ và điều tra truy cập |
| **SRE/hạ tầng** | Đồng bộ trạng thái, queue, cache, backup, restore và giám sát lỗi |
| **Nhà cung cấp/đối tác** | Thực thi phạm vi hạn chế theo trách nhiệm/điều kiện áp dụng và phối hợp đối soát |
| **Người quyết định nghiệp vụ** | Đảm bảo quyết định tự động hoặc thủ công không tiếp tục dùng dữ liệu bị hạn chế ngoài phạm vi cho phép |

Cần một **đầu mối chịu trách nhiệm kết quả toàn chuỗi**. Nếu mỗi đội chỉ xác nhận “đã cập nhật hệ thống tôi” mà không ai đối soát downstream, người dùng có thể vẫn bị ảnh hưởng bởi dữ liệu cũ.

## 28. Checklist thực thi quyền hạn chế xử lý

- [ ] Đã xác định **hệ thống pháp luật và phạm vi quyền** áp dụng, không sao chép máy móc điều kiện của quốc gia khác.
- [ ] Tiếp nhận yêu cầu theo nội dung thực tế, không bắt buộc người dùng nêu đúng thuật ngữ pháp lý.
- [ ] Đã xác minh người yêu cầu/đại diện bằng phương thức tương xứng, không thu tài liệu quá mức.
- [ ] Đã đánh giá căn cứ của yêu cầu, dữ liệu liên quan và các ngoại lệ phù hợp.
- [ ] Đã phân biệt hạn chế xử lý với xóa, chỉnh sửa, phản đối, rút đồng ý và khóa tài khoản.
- [ ] Có phạm vi theo **chủ thể, dữ liệu, mục đích, thao tác, hệ thống, bên nhận và mốc hiệu lực**.
- [ ] Đã xác định chủ sở hữu nghiệp vụ và người phê duyệt hạn chế/gỡ hạn chế.
- [ ] Trạng thái thực thi được lưu ở nguồn đáng tin và được kiểm tra tại điểm xử lý liên quan.
- [ ] Không cho một cờ consent hoặc vai trò kỹ thuật tự động vượt qua hạn chế.
- [ ] Đã kiểm tra cache, search index, queue, batch, warehouse, feature store, dữ liệu dẫn xuất và các quyết định tự động.
- [ ] Có kế hoạch phối hợp bên nhận và kiểm chứng kết quả khi nghĩa vụ áp dụng yêu cầu.
- [ ] Phân biệt sự kiện đã gửi với trạng thái downstream đã được áp dụng.
- [ ] Có cơ chế retry/idempotency, xử lý thứ tự sự kiện và ứng phó trạng thái không xác định.
- [ ] Backup/restore không làm mất hạn chế hoặc khôi phục việc xử lý không được phép.
- [ ] Ngoại lệ, nếu có, được giới hạn theo điều kiện pháp lý, mục đích và người có thẩm quyền.
- [ ] Đã thông tin cho cá nhân về phạm vi và kết quả xử lý đúng thực tế.
- [ ] Có mốc/điều kiện rà soát lại thay vì một TTL tùy ý cho quyền đang có hiệu lực.
- [ ] Trước khi gỡ, đã kiểm tra các yêu cầu khác, căn cứ còn hiệu lực và nghĩa vụ thông báo nếu áp dụng.
- [ ] Sau khi gỡ, không tự động bật lại mọi mục đích, chiến dịch hoặc job cũ.
- [ ] Có audit trail đủ chứng minh hiệu lực, đối soát và thay đổi nhưng không lưu thừa nội dung cá nhân.
- [ ] Có đánh giá tác động quyền riêng tư khi mức rủi ro, quy mô hoặc khả năng lan truyền dữ liệu lớn.
- [ ] Đã kiểm thử các kịch bản tranh chấp dữ liệu, hạn chế chồng lấn, lỗi đồng bộ, khôi phục và khiếu nại.

## 29. Những hiểu nhầm thường gặp

**“Quyền hạn chế xử lý là yêu cầu xóa dữ liệu.”** Không đúng như một quy tắc chung. Trong nhiều tình huống, mục tiêu là hạn chế một số cách dùng trong khi vẫn giữ có kiểm soát theo điều kiện phù hợp.

**“Chỉ cần khóa tài khoản là đã hạn chế xử lý.”** Không đúng. Hệ thống phân tích, đối tác hoặc quyết định tự động vẫn có thể dùng dữ liệu dù người dùng không đăng nhập được.

**“Đã có một cờ `restricted=true` ở nguồn thì mọi thứ đã hoàn tất.”** Không chắc. Phải kiểm tra pipeline, bản sao, dữ liệu dẫn xuất, queue và bên nhận.

**“Cá nhân yêu cầu hạn chế là mọi xử lý đều phải dừng ngay, không có ngoại lệ.”** Không có quy tắc chung như vậy. Phạm vi, điều kiện và ngoại lệ khác nhau theo chế độ pháp lý; không suy ra một sự cho phép hoặc cấm tuyệt đối.

**“Vì còn căn cứ lưu giữ nên được tiếp tục dùng để quảng cáo.”** Sai về logic quản trị mục đích. Việc giữ được phép không mặc nhiên cho phép mọi hoạt động sử dụng tiếp.

**“Hạn chế xử lý chỉ liên quan bảng gốc, không liên quan điểm AI.”** Không đúng. Điểm, nhãn và quyết định còn liên hệ dữ liệu nguồn có thể là các thao tác/đầu ra cần xét theo phạm vi.

**“Một lời phản đối luôn tương đương một yêu cầu hạn chế.”** Không thể mặc định. Phải phân loại quyền và điều kiện áp dụng, dù một số chế độ có liên hệ giữa hai cơ chế.

**“Rút đồng ý ở giao diện sẽ giải quyết mọi yêu cầu hạn chế.”** Không đúng. Consent và hạn chế có phạm vi, căn cứ và trạng thái khác nhau.

**“Có event đồng bộ nghĩa là đối tác đã dừng xử lý.”** Không đúng. Event đã gửi có thể chưa được nhận hoặc áp dụng; cần cơ chế kiểm chứng phù hợp.

**“Khi qua ngày hết hạn tự đặt thì được bật lại mọi xử lý.”** Không đúng. Phải xác định điều kiện gỡ và nghĩa vụ thông báo tương ứng, cùng các ràng buộc còn hiệu lực.

**“Gỡ một hạn chế cho người dùng đồng nghĩa xóa tất cả hạn chế.”** Không đúng nếu còn yêu cầu khác hoặc phạm vi khác đang được áp dụng.

**“Backup không cần quan tâm vì chỉ dùng khi có sự cố.”** Không đúng. Phục hồi sai có thể tái tạo trạng thái cũ và cho pipeline xử lý ngoài phạm vi.

**“Dùng một mã `request_closed` nghĩa là yêu cầu đã được thực thi.”** Không đúng. Đóng hồ sơ hỗ trợ khác với xác minh các hệ thống đã chặn hay gỡ xử lý chính xác.

**“Giữ mọi log vô thời hạn để có bằng chứng quyền.”** Không đúng như một quy tắc chung. Audit trail cũng là hoạt động xử lý dữ liệu cá nhân cần mục đích, bảo vệ và thời hạn phù hợp.

## 30. Câu hỏi tự kiểm tra

1. Vì sao quyền hạn chế xử lý không đồng nghĩa xóa dữ liệu ngay?
2. Một người tranh chấp điểm thi. Hệ thống cần kiểm tra những khâu nào ngoài bảng điểm gốc?
3. Theo cấu trúc Điều 18 GDPR, nêu bốn nhóm tình huống minh họa có thể làm phát sinh quyền hạn chế và vì sao không được áp dụng nguyên văn cho mọi quốc gia.
4. Trạng thái yêu cầu `approved` khác trạng thái thực thi `active_and_verified` như thế nào?
5. Phân biệt việc lưu dữ liệu bị hạn chế với việc tiếp tục phân tích dữ liệu ấy.
6. Vì sao một bảng chỉ có `consent=true` không đủ để quyết định việc dùng dữ liệu đang bị hạn chế?
7. Một hệ thống gửi event hạn chế đến đối tác nhưng không có ACK. Tổ chức có thể khẳng định đối tác đã áp dụng chưa?
8. Cách nào ngăn một job đã được xếp hàng trước khi hạn chế vẫn chạy sau thời điểm hạn chế có hiệu lực?
9. Khi backup cũ được phục hồi, cần biện pháp nào để tránh làm mất trạng thái hạn chế?
10. Nếu hai hạn chế còn hiệu lực trên cùng một người, gỡ hạn chế thứ nhất có làm tự động gỡ hạn chế thứ hai không?
11. Trong điều kiện Điều 18(3) GDPR áp dụng, việc gì phải được cân nhắc trước khi gỡ hạn chế?
12. Tại sao việc tạm ngừng dùng dữ liệu nguồn có thể chưa đủ nếu điểm dự đoán đã được tạo từ dữ liệu đó?
13. Có thể dùng cờ “đã đóng yêu cầu” làm bằng chứng rằng mọi pipeline đã thực thi đúng không?
14. Một người muốn giữ hội thoại làm bằng chứng tranh chấp nhưng ngừng phân tích cho tiếp thị. Bạn sẽ phân loại những mục đích và thao tác nào?
15. Vì sao một ngoại lệ xử lý dữ liệu bị hạn chế cần giới hạn phạm vi và thẩm quyền, thay vì một quyền admin mở tất cả?
16. Khi cá nhân yêu cầu hạn chế, hệ thống có thể cần xác minh danh tính, nhưng vì sao không nên luôn đòi ảnh giấy tờ?
17. Tại sao thao tác `unrestricted` không phải bằng chứng hoạt động mới có đủ căn cứ xử lý?
18. Hãy kể các thành phần cần có trong audit trail để có thể trả lời “từ lúc tôi yêu cầu, dữ liệu của tôi còn được dùng không?”.

**Gợi ý trả lời:**

1. Quyền có thể nhằm giới hạn cách dùng trong khi vẫn cần giữ dữ liệu để xác minh hoặc theo điều kiện hợp lệ.
2. Cache, bảng tổng hợp, queue, feature store, điểm/nhãn dẫn xuất, quyết định, bên nhận và lịch sử đồng bộ.
3. Tranh chấp độ chính xác; xử lý không hợp pháp nhưng cá nhân phản đối xóa và muốn hạn chế; tổ chức không còn cần dữ liệu nhưng cá nhân cần cho yêu cầu pháp lý; phản đối theo Điều 21(1) trong khi kiểm tra căn cứ vượt trội. Đây là cấu trúc GDPR, không phải luật chung toàn cầu.
4. `approved` là kết luận quản trị; `active_and_verified` thể hiện các cơ chế thực thi có liên quan đã được xác minh.
5. Lưu có thể có điều kiện hợp lệ, còn phân tích là thao tác riêng phải được đánh giá trong phạm vi hạn chế.
6. Đồng ý và hạn chế là các điều kiện khác nhau; có consent không loại bỏ yêu cầu hạn chế còn hiệu lực.
7. Chưa. Cần phân biệt đã gửi, đã nhận và đã áp dụng.
8. Kiểm tra trạng thái tại điểm thực thi, dùng phiên bản chính sách, hủy/trì hoãn job và đối soát lỗi.
9. Khôi phục và đối soát trạng thái quyền trước khi phục vụ các luồng thuộc phạm vi chặn.
10. Không; mỗi hạn chế có ID, phạm vi và điều kiện riêng.
11. Nghĩa vụ thông tin cho chủ thể dữ liệu trước khi gỡ, trong phạm vi quy định áp dụng.
12. Đầu ra dẫn xuất có thể tiếp tục được dùng để quyết định mặc dù dữ liệu gốc đã bị chặn.
13. Không; cần bằng chứng thực thi và đối soát theo luồng/bên nhận.
14. Giữ làm bằng chứng và phân tích cho tiếp thị là hai mục đích/thao tác; đánh giá phạm vi quyền, căn cứ giữ và những xử lý cần chặn.
15. Ngoại lệ cần căn cứ, mục đích, loại thao tác, người phê duyệt, thời hạn và audit.
16. Vì phải xác minh tương xứng và tránh thu thêm dữ liệu nhạy cảm không cần hoặc tạo rủi ro mới.
17. Vì vẫn phải kiểm tra mục đích, cơ sở xử lý, lựa chọn/đồng ý, quyền, thời hạn và bảo mật.
18. Mốc nhận, phạm vi, căn cứ, trạng thái áp dụng, xác nhận đích, log tác vụ chặn/ngoại lệ, lỗi, kết quả rà soát và mốc gỡ.

## 31. Ghi nhớ

- **Quyền hạn chế xử lý** giúp kiểm soát cách dữ liệu cá nhân được dùng trong những điều kiện cụ thể; **không đồng nghĩa** với xóa dữ liệu hoặc tắt toàn bộ tài khoản.
- **Điều kiện, phạm vi, ngoại lệ và nghĩa vụ thông báo phụ thuộc luật áp dụng.** Các ví dụ theo Điều 18 GDPR chỉ dùng để minh họa khuôn khổ này.
- Thực thi phải chạm tới **nguồn, bản sao, pipeline, dữ liệu dẫn xuất, quyết định tự động và bên nhận**, không dừng ở một cờ giao diện.
- **Trạng thái vụ việc, trạng thái thực thi và bằng chứng đối soát** là những khái niệm khác nhau. Gửi event không chứng minh tất cả các đích đã áp dụng.
- **Gỡ hạn chế là một quyết định được quản trị**, có điều kiện, kiểm tra các quyền còn hiệu lực và thông báo trước khi gỡ khi quy định yêu cầu.
- **Privacy by Design** giúp chuẩn bị trước quy trình và cấu trúc dữ liệu, giảm thu thập, giới hạn chia sẻ, bảo vệ audit trail và không để backup/restore làm mất quyền.
- Câu hỏi tổng kết: **“Nếu cá nhân yêu cầu hạn chế xử lý một dữ liệu đang tranh chấp, chúng ta có thể chỉ ra dữ liệu ở đâu, hoạt động nào đã dừng, hoạt động nào được phép tiếp tục, ai xác minh và khi nào được gỡ hay không?”**
