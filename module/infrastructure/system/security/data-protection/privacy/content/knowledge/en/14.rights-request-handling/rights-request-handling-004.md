# Phân loại yêu cầu theo quyền

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. **Nhận diện loại quyền hoặc lựa chọn** mà một cá nhân đang muốn thực hiện, kể cả khi họ không dùng đúng thuật ngữ pháp lý.
2. Phân biệt các nhóm thường gặp: **được thông tin, truy cập, chỉnh sửa, xóa, hạn chế xử lý, phản đối, rút lại đồng ý, nhận/chuyển dữ liệu, và yêu cầu xem xét quyết định tự động** theo điều kiện pháp luật áp dụng.
3. Xử lý yêu cầu **đa ý định**: một thông điệp có thể chứa nhiều quyền, nhiều dữ liệu, nhiều mục đích và nhiều thời hạn xử lý khác nhau.
4. Thiết kế quy trình **tiếp nhận → phân loại sơ bộ → xác minh → đánh giá điều kiện → định tuyến → thực thi → đối soát → phản hồi**, không đánh đồng việc “đã phân loại” với việc đã chấp thuận quyền.
5. Lập mô hình trạng thái, danh mục mã loại yêu cầu và dấu vết kiểm toán để phối hợp sản phẩm, hỗ trợ, kỹ thuật, privacy/pháp chế và đối tác.
6. Áp dụng **Privacy by Design** khi phân loại: xác minh tương xứng, tránh thu thừa tài liệu, kiểm soát quyền truy cập, không bỏ sót bản sao/dữ liệu dẫn xuất và bảo vệ người có dữ liệu.

> **Thông điệp chính:** Người dùng nói “đừng dùng dữ liệu của tôi nữa” chưa chắc đang chỉ yêu cầu xóa. Họ có thể muốn **rút lại đồng ý cho một mục đích**, **phản đối một cách sử dụng**, **hạn chế xử lý trong khi tranh chấp**, **đóng tài khoản** hoặc đồng thời thực hiện nhiều quyền. Phân loại đúng theo **ý định, dữ liệu, mục đích và luật áp dụng** là bước đầu để tổ chức phản hồi đúng và không gây tác động ngoài mong muốn.

**Phạm vi pháp lý:** Các quyền của chủ thể dữ liệu, điều kiện thực hiện, ngoại lệ, thời hạn phản hồi, phí nếu được phép, cơ chế kháng nghị/khiếu nại và vai trò bên xử lý **không giống nhau ở mọi quốc gia**. Bài học dùng những thuật ngữ quen thuộc trong quản trị privacy và một số ví dụ liên quan GDPR để minh họa. Khi triển khai tại Việt Nam hoặc khu vực khác, phải xác định **văn bản hiện hành, phạm vi lãnh thổ, vai trò tổ chức, loại dữ liệu và quy định chuyên ngành thực sự áp dụng**. Đây là phương pháp xây quy trình, không phải kết luận pháp lý cho một tình huống cụ thể.

## 2. “Phân loại yêu cầu theo quyền” là làm gì?

**Phân loại yêu cầu (rights request triage/classification)** là quá trình hiểu nội dung cá nhân gửi đến, xác định những yêu cầu có thể thuộc quyền dữ liệu hoặc lựa chọn khác, rồi **gắn nhãn xử lý phù hợp để đánh giá và định tuyến**.

Một yêu cầu có thể đến từ:

- Cổng quyền riêng tư trong tài khoản.
- Email tới bộ phận hỗ trợ, chăm sóc khách hàng hoặc privacy.
- Cuộc gọi, tin nhắn hoặc biểu mẫu giấy.
- Đại diện hợp lệ hoặc người giám hộ trong điều kiện thích hợp.
- Yêu cầu chuyển tiếp từ một tổ chức hoặc nhà cung cấp xử lý dữ liệu.
- Khiếu nại về quyết định tự động, quảng cáo, dữ liệu sai, tài khoản đã đóng hoặc dữ liệu bị chia sẻ.

Người gửi **không có nghĩa vụ tự hiểu thuật ngữ kỹ thuật của tổ chức** để mô tả nhu cầu thực tế. Ví dụ:

> “Tại sao ứng dụng biết lịch sử vị trí của tôi và đã gửi cho ai?”

Có thể là một yêu cầu **được thông tin** về xử lý và **truy cập** thông tin dữ liệu/bên nhận, có thể liên quan tới khiếu nại về mục đích hoặc căn cứ thu thập. Không nên chỉ trả lời “xem chính sách quyền riêng tư” mà bỏ qua các câu hỏi cụ thể đang cần được phân loại.

### 2.1. Phân loại không phải phán quyết

Cần tách ba lớp quyết định:

1. **Ý định:** Người dùng đang muốn điều gì?
2. **Quyền và điều kiện:** Nội dung đó có thuộc quyền theo pháp luật áp dụng hay chỉ là yêu cầu dịch vụ/cài đặt? Có giới hạn hoặc ngoại lệ không?
3. **Biện pháp thực hiện:** Hệ thống nào cần hành động, dữ liệu nào, bước xác minh và phản hồi nào?

Một hệ thống tự động có thể **gợi ý nhãn** để hỗ trợ nhân viên. Nó không nên âm thầm kết luận rằng quyền không tồn tại, từ chối yêu cầu hoặc tự tiết lộ dữ liệu nhạy cảm khi chưa xác minh điều kiện.

### 2.2. “Case” và “sub-request”

Một tin nhắn có thể tạo **một hồ sơ tiếp nhận (case)** nhưng chứa **nhiều yêu cầu thành phần (sub-requests)**. Ví dụ:

> “Cho tôi biết công ty lưu những gì, sửa số điện thoại và ngừng gửi quảng cáo.”

Nên ghi nhận tối thiểu ba nhánh: **truy cập/được thông tin**, **chỉnh sửa** và **ngừng tiếp thị** (cần phân loại tiếp là rút đồng ý, phản đối hoặc lựa chọn sản phẩm theo điều kiện xử lý). Mỗi nhánh có thể có hệ thống, điều kiện và kết quả riêng. Không nên đóng cả case chỉ vì đã sửa số điện thoại.

## 3. Danh mục các nhóm quyền thường gặp

Bảng sau là **taxonomy dùng để sàng lọc**, không phải danh mục quyền có hiệu lực đồng nhất ở mọi nơi.

| Nhóm yêu cầu | Ý định điển hình | Ví dụ câu nói của cá nhân | Điểm cần kiểm tra |
| --- | --- | --- | --- |
| **Được thông tin / minh bạch** | Muốn biết tổ chức xử lý dữ liệu thế nào | “Vì sao bạn thu vị trí?” | Mục đích, dữ liệu, bên nhận, thời hạn, nguồn và thông tin phải cung cấp |
| **Truy cập / bản sao** | Muốn biết dữ liệu đang có hoặc nhận bản sao phù hợp | “Gửi tôi dữ liệu trong hồ sơ” | Phạm vi, xác minh danh tính, dữ liệu người khác, định dạng/kênh an toàn |
| **Chỉnh sửa / bổ sung** | Muốn sửa dữ liệu không chính xác hoặc chưa đầy đủ | “Ngày sinh tôi bị ghi sai” | Nguồn đúng, bằng chứng cần thiết, bản sao và dữ liệu dẫn xuất |
| **Xóa** | Muốn dữ liệu được loại bỏ theo điều kiện quyền | “Xóa hồ sơ của tôi” | Mục đích/căn cứ giữ, ngoại lệ, bản sao, bên nhận, xác nhận phạm vi |
| **Hạn chế xử lý** | Muốn tạm giới hạn thao tác trên dữ liệu khi thỏa điều kiện | “Đừng dùng điểm này trong lúc kiểm tra” | Căn cứ, mục đích, thao tác bị hạn chế, thời điểm và điều kiện gỡ |
| **Phản đối xử lý** | Không chấp nhận một hoạt động xử lý thuộc phạm vi quyền | “Tôi phản đối lập hồ sơ tiếp thị” | Căn cứ xử lý hiện tại, mục đích, nghĩa vụ dừng/xem xét theo luật |
| **Rút lại sự đồng ý** | Không còn chấp thuận hoạt động đang dựa trên đồng ý | “Tôi rút đồng ý dùng dữ liệu để phân tích” | Phạm vi consent, mốc hiệu lực, dừng downstream, dữ liệu đã thu |
| **Nhận/chuyển dữ liệu (portability)** | Muốn nhận hoặc chuyển dữ liệu ở dạng phù hợp khi có quyền | “Tôi muốn chuyển lịch sử sang dịch vụ khác” | Điều kiện áp dụng, phạm vi dữ liệu, định dạng, xác thực nơi nhận |
| **Quyết định tự động / xem xét** | Muốn hiểu, phản hồi hoặc yêu cầu xem xét kết quả tự động | “AI từ chối tôi dựa vào đâu?” | Loại quyết định, mức tác động, điều kiện quyền, con người xem xét |
| **Khiếu nại / yêu cầu khắc phục** | Phản ánh sai phạm hoặc đề nghị kiểm tra | “Dữ liệu tôi bị chia sẻ không đúng” | Có quyền thành phần nào đi kèm, quy trình điều tra và kênh giải quyết |
| **Lựa chọn hoặc thay đổi cài đặt** | Muốn bật/tắt tính năng, kênh liên hệ | “Tắt thông báo trong ứng dụng” | Có phải quyền dữ liệu pháp lý hay chỉ cài đặt? Có mục đích nào bị ảnh hưởng? |
| **Không rõ / cần làm rõ** | Ý định chưa đủ để xử lý chính xác | “Làm gì đó với dữ liệu tôi” | Hỏi một cách đơn giản, không gây cản trở hoặc làm quá hạn xử lý |

Danh mục nên được dùng cùng **bảng ánh xạ điều kiện pháp luật (legal rights mapping)**. Mã loại yêu cầu là metadata quản trị; không tự tạo hoặc loại trừ một quyền.

## 4. Những từ ngữ dễ gây nhầm lẫn

### 4.1. “Tôi muốn xóa tài khoản”

Có ít nhất ba khả năng:

1. Người dùng chỉ muốn **ngừng đăng nhập và không sử dụng dịch vụ**.
2. Người dùng muốn **xóa dữ liệu cá nhân** trong phạm vi có quyền.
3. Người dùng muốn **ngừng mọi hoạt động tiếp thị/phân tích**, và nghĩ đóng tài khoản sẽ tự thực hiện điều đó.

Một nút “Đóng tài khoản” có thể dẫn tới quy trình xóa một số dữ liệu, nhưng **không nên tự hứa xóa toàn bộ mọi bản ghi** nếu còn các điều kiện lưu giữ hợp lệ. Ngược lại, không nên chỉ vô hiệu hóa đăng nhập rồi tiếp tục dùng dữ liệu cho mục đích cũ mà không xem xét.

### 4.2. “Đừng liên hệ với tôi nữa”

Có thể là:

- Không muốn nhận **email tiếp thị**.
- Rút lại **đồng ý gửi SMS** cho một mục đích.
- Phản đối **xử lý dữ liệu để tiếp thị trực tiếp** trong chế độ có quyền phản đối như vậy.
- Muốn thay **kênh thông báo giao dịch**.
- Không muốn nhân viên hỗ trợ tiếp tục liên hệ về một vụ việc.

Không thể chọn nhãn chỉ bằng từ “liên hệ”. Cần xem mục đích, kênh, căn cứ xử lý và thông điệp người dùng đang nói tới.

### 4.3. “Đừng dùng dữ liệu này”

Câu nói có thể là:

- **Hạn chế** dùng một trường đang tranh chấp.
- **Rút đồng ý** cho một hoạt động cụ thể.
- **Phản đối** một mục đích.
- **Yêu cầu xóa** dữ liệu.
- **Khiếu nại** về việc sử dụng vượt mục đích.

Nhân viên nên hỏi theo cách dễ hiểu: “Bạn muốn chúng tôi ngừng sử dụng thông tin cho hoạt động nào, hay muốn yêu cầu xóa thông tin đó?” Khi đã có đủ ngữ cảnh thì không nên hỏi lại những điều người dùng đã giải thích.

### 4.4. “Cho tôi dữ liệu của tôi để chuyển đi”

Yêu cầu **truy cập dữ liệu** và **chuyển dữ liệu (portability)** có thể giao nhau, nhưng không phải mọi tài liệu được truy cập đều thuộc phạm vi phải cung cấp dưới dạng có thể chuyển, và cũng không phải mọi dữ liệu suy luận đều thuộc cùng phạm vi. Cần phân loại cả hai khả năng rồi đánh giá điều kiện cụ thể.

## 5. Phân biệt được thông tin và truy cập

### 5.1. Được thông tin

Một người hỏi:

> “Dữ liệu vị trí của tôi được dùng để làm gì? Các công ty nào có thể nhận?”

Trọng tâm là **mục đích, cách xử lý, nguồn dữ liệu, bên nhận, thời gian và quyền liên quan**. Một phần có thể đã nằm trong thông báo minh bạch, nhưng cần bảo đảm thông tin phản hồi phản ánh **hệ thống đang làm thật**, không chỉ mẫu chính sách tổng quát.

### 5.2. Truy cập

Một người hỏi:

> “Hãy gửi tôi lịch sử vị trí đang lưu trong tài khoản.”

Trọng tâm là **dữ liệu liên quan đến cá nhân** và các thông tin kèm theo theo quy định áp dụng. Cần xác minh người nhận, giới hạn dữ liệu của người khác, xác định nguồn và bản sao cần cung cấp trong phạm vi quyền.

### 5.3. Trường hợp hỗn hợp

Câu “Hãy gửi tôi toàn bộ dữ liệu và nói ai đã nhận chúng” nên được ghi thành các nhánh:

- Truy cập/bản sao dữ liệu.
- Được thông tin hoặc nội dung thông tin liên quan **bên nhận/chia sẻ**, theo điều kiện áp dụng.

Đừng trả lời nhánh thứ hai bằng một tệp dữ liệu không giải thích nơi nhận, hoặc chỉ gửi đường dẫn chính sách chung mà không xử lý nhánh bản sao.

## 6. Phân biệt chỉnh sửa, hạn chế và xóa

### 6.1. Chỉnh sửa dữ liệu sai

Khi một người nói “điểm bài học không đúng, xin sửa”, đó là **yêu cầu chỉnh sửa/kiểm tra độ chính xác**. Nếu họ còn nói “trong khi kiểm tra, đừng dùng điểm để xét học bổng”, có thêm một nhánh **hạn chế xử lý** cần được đánh giá theo luật áp dụng.

### 6.2. Xóa dữ liệu

Khi một người nói “không cần lưu bản ghi cũ của tôi nữa”, cần xem liệu họ đang yêu cầu **xóa** hay đơn giản muốn một chức năng không còn hiển thị. Nếu là yêu cầu xóa, việc còn bản sao trong log, warehouse, bên nhận hoặc backup phải được xem xét theo phạm vi nghĩa vụ/ngoại lệ.

### 6.3. Giữ làm bằng chứng nhưng không dùng tiếp

Có trường hợp người dùng cần dữ liệu để giải quyết tranh chấp, không muốn xóa mà muốn tổ chức **ngừng sử dụng cho một số mục đích**. Phải xem đây là trường hợp có thể phát sinh quyền **hạn chế xử lý** hoặc biện pháp phù hợp khác theo quy định, không tự động chuyển thành ticket xóa.

### 6.4. Chỉnh sửa không giải quyết mọi hệ quả

Một giá trị được sửa ở database nguồn có thể đã được dùng để tạo **điểm dự đoán, báo cáo hoặc quyết định**. Phải đánh giá liệu các đầu ra phụ thuộc cũng cần cập nhật, ngừng sử dụng hoặc xử lý theo quyền tương ứng. Phân loại đúng giúp xác định công việc ở **dữ liệu nguồn và dữ liệu dẫn xuất**, không chỉ form nhập liệu.

## 7. Phân biệt phản đối và rút lại đồng ý

### 7.1. Rút lại đồng ý

Đối với hoạt động thực sự **dựa trên đồng ý**, người dùng có thể muốn rút lại lựa chọn đã cấp. Cần xác định mục đích nào đã được đồng ý, nội dung và phiên bản thông báo, thời điểm hiệu lực, hoạt động nào phải ngừng và cách phối hợp downstream theo quy định.

Không nên coi việc rút đồng ý cho phân tích tùy chọn là yêu cầu tắt mọi chức năng cần để duy trì tài khoản khi những hoạt động còn lại có điều kiện xử lý riêng phù hợp.

### 7.2. Phản đối xử lý

Quyền **phản đối** có phạm vi và điều kiện khác tùy chế độ pháp lý, thường liên quan tới một số cơ sở hoặc mục đích xử lý nhất định. Ví dụ trong GDPR, phản đối tiếp thị trực tiếp được xử lý theo cơ chế riêng của Điều 21; không vì thế suy ra mọi yêu cầu “không thích hoạt động X” tại mọi nơi đều tự động có cùng kết quả.

### 7.3. Một câu nói có thể dẫn tới cả hai luồng sàng lọc

> “Tôi không muốn quảng cáo cá nhân hóa nữa và rút lại mọi đồng ý trước đây về quảng cáo.”

Với hoạt động đang dựa vào consent, cần ghi nhận **rút lại đồng ý**. Đồng thời, nếu pháp luật áp dụng có quyền **phản đối tiếp thị**, có thể phải đánh giá thêm nhánh phản đối. Dù nhiều nhánh cùng dẫn tới ngừng một pipeline, phải **phân loại và ghi kết quả đúng** vì cơ sở, bằng chứng và cách phản hồi có thể khác.

### 7.4. Không “đổi căn cứ” để bỏ qua quyền

Không nên tự chuyển nhãn xử lý sang một căn cứ khác chỉ vì người dùng phản đối hoặc rút lại đồng ý, trong khi hoạt động và điều kiện thực tế không thay đổi. Nếu có cơ sở pháp lý thực sự cần được xem xét, phải do người có trách nhiệm thẩm định và ghi lại quyết định phù hợp.

## 8. Yêu cầu chuyển dữ liệu và bản sao

**Data portability** thường đòi câu hỏi khác với “xuất toàn bộ database”. Cần xác định:

- Cá nhân yêu cầu **nhận dữ liệu để tự sử dụng** hay **chuyển đến tổ chức khác**?
- Dữ liệu nào nằm trong phạm vi quyền theo luật áp dụng?
- Có yêu cầu định dạng có cấu trúc, phổ biến hoặc máy đọc được không?
- Việc chuyển trực tiếp giữa hai tổ chức có điều kiện nào?
- Có thông tin của người khác, dữ liệu suy luận hoặc bí mật kinh doanh cần xem xét không?
- Địa chỉ nhận hoặc tài khoản của tổ chức đích được xác minh thế nào?
- Kênh truyền có an toàn và có thể kiểm chứng không?

**Ví dụ minh họa theo GDPR:** Quyền tại Điều 20 có các điều kiện riêng về loại dữ liệu, căn cứ xử lý và phương thức xử lý; không thể lấy nó để đòi mọi bản ghi dẫn xuất hoặc mọi tài liệu nội bộ trong mọi trường hợp. Khi áp dụng nơi khác, phải xác định quyền tương đương theo đúng pháp luật hiện hành, không mặc định tính năng xuất dữ liệu là nghĩa vụ giống GDPR.

## 9. Khiếu nại về quyết định tự động

Một người nói:

> “AI đánh giá tôi không đủ điều kiện tham gia chương trình. Cho biết vì sao, sửa thông tin bị sai và cho người có trách nhiệm xem lại.”

Ít nhất có ba nhánh sơ bộ:

1. **Minh bạch/giải thích về quyết định và cách dữ liệu được dùng**.
2. **Chỉnh sửa dữ liệu** nếu có thông tin sai.
3. **Yêu cầu phản hồi, khiếu nại hoặc xem xét bởi con người** theo cơ chế và quyền áp dụng.

Nếu người dùng yêu cầu không dùng dữ liệu đang tranh chấp trong lúc giải quyết, còn có thể phát sinh nhánh **hạn chế xử lý**.

Không nên coi mọi mô hình AI đều đưa ra quyết định tự động hoàn toàn, hoặc mọi kết quả AI đều thuộc cùng một quyền giải thích. Phải xác định **quyết định cuối cùng là gì, con người tham gia thực chất ra sao, tác động tới cá nhân và điều kiện pháp lý cụ thể**.

## 10. Bảng phân loại theo câu nói đời thường

| Nội dung người dùng | Nhãn sơ bộ có thể gắn | Cần xác nhận gì? |
| --- | --- | --- |
| “Công ty thu thông tin gì về tôi?” | ACCESS, INFORMATION | Muốn dữ liệu cụ thể, mô tả xử lý hay cả hai? |
| “Ai đã được gửi số điện thoại của tôi?” | INFORMATION, ACCESS | Phạm vi và điều kiện thông tin về bên nhận |
| “Ngày sinh của tôi sai, sửa giúp.” | RECTIFICATION | Giá trị đúng, cách xác minh tương xứng, bản sao phụ thuộc |
| “Đừng dùng điểm bị sai để xét học bổng.” | RECTIFICATION, RESTRICTION | Có tranh chấp dữ liệu và điều kiện hạn chế theo luật không? |
| “Xóa tài khoản và mọi thứ về tôi.” | ERASURE, ACCOUNT_CLOSURE | Phạm vi dữ liệu, nhu cầu giữ hợp lệ, mục đích không còn |
| “Tôi rút đồng ý nhận quảng cáo.” | CONSENT_WITHDRAWAL | Mục đích và kênh nào, sự đồng ý được lưu ở đâu? |
| “Tôi phản đối dùng lịch sử học để nhắm quảng cáo.” | OBJECTION, POSSIBLE_WITHDRAWAL | Căn cứ xử lý, đối tượng nhận, điều kiện quyền |
| “Xuất lịch sử học tập cho tôi.” | ACCESS, POSSIBLE_PORTABILITY | Loại dữ liệu và định dạng, nơi nhận |
| “Chuyển dữ liệu của tôi cho nền tảng B.” | PORTABILITY, ACCESS | Quyền áp dụng và xác thực nơi nhận |
| “Điểm AI của tôi có nghĩa gì?” | AUTOMATED_DECISION_REVIEW, INFORMATION | Mô hình có tạo quyết định? Hậu quả và phạm vi thông tin |
| “Tôi muốn giữ hồ sơ làm bằng chứng nhưng không dùng nó nữa.” | RESTRICTION, RETENTION_REVIEW | Có tranh chấp hoặc điều kiện giữ/hạn chế liên quan không? |
| “Đừng gửi SMS nhắc lịch nữa.” | PREFERENCE_CHANGE, POSSIBLE_WITHDRAWAL | Nhắc lịch dịch vụ hay SMS phụ trợ dựa vào đồng ý? |
| “Tôi nghi dữ liệu bị lộ.” | COMPLAINT, INCIDENT_TRIAGE, POSSIBLE_ACCESS | Có nghi ngờ sự cố cần chuyển luồng an toàn thông tin không? |
| “Đừng lưu gì của con tôi.” | ERASURE, CHILD_REPRESENTATIVE_REVIEW | Tư cách người yêu cầu, dữ liệu của ai và điều kiện pháp lý |
| “Tôi muốn kiện/đề nghị giải trình việc từ chối hồ sơ.” | COMPLAINT, AUTOMATED_DECISION_REVIEW | Quy trình quyết định, dữ liệu sai và quyền xem xét liên quan |

**Một hàng có nhiều nhãn không phải lỗi.** Phân loại có thể kết thúc bằng **nhiều công việc có chủ sở hữu khác nhau**, nhưng cần một đầu mối tổng hợp phản hồi để người dùng không bị chuyển vòng quanh.

## 11. Quy trình phân loại gồm tám bước

### Bước 1 – Tiếp nhận và tạo case

Ghi yêu cầu ở kênh phù hợp. Cấp **mã case**, thời gian nhận, kênh và thông tin liên lạc tối thiểu. Giữ nguyên nội dung gốc ở khu vực có bảo vệ; tránh sao chép toàn văn sang nhiều hệ thống hoặc công cụ phân loại bên ngoài nếu chưa được đánh giá.

### Bước 2 – Phân tích ý định theo ngôn ngữ người dùng

Tách những hành động người dùng yêu cầu, **đối tượng dữ liệu**, mục đích và kết quả mong muốn. Ví dụ câu “xóa điểm cũ, sửa ngày sinh và đừng gửi quảng cáo nữa” chứa ít nhất ba ý định.

Không quyết định chỉ bằng từ khóa. Một câu “xóa thông báo” có thể chỉ là thao tác dọn hộp thư, khác hẳn yêu cầu xóa dữ liệu cá nhân.

### Bước 3 – Gắn nhãn sơ bộ và độ rõ

Gắn một hoặc nhiều mã quyền, đánh dấu **mức độ chắc chắn và các câu hỏi cần làm rõ** nếu có. Nếu chưa rõ, nên sử dụng nhãn `NEEDS_CLARIFICATION` thay vì đoán rồi xử lý không thể đảo ngược.

### Bước 4 – Sàng lọc khẩn cấp hoặc rủi ro đặc biệt

Cân nhắc chuyển nhánh phù hợp nếu yêu cầu liên quan **nguy cơ lộ dữ liệu, người chưa thành niên, quyết định ảnh hưởng đáng kể, đe dọa an toàn, dữ liệu sức khỏe, rủi ro gian lận hoặc hoạt động đang gây hậu quả**. Đây là bước ưu tiên xử lý, không tự thay đổi phạm vi quyền.

### Bước 5 – Xác minh người yêu cầu

Xác thực ở mức **phù hợp với dữ liệu sẽ tiết lộ hoặc thao tác sẽ thực hiện**. Người yêu cầu nhận bản sao hồ sơ nhạy cảm có thể cần mức xác minh khác với người chỉ hỏi chính sách công khai.

### Bước 6 – Đối chiếu pháp luật và phạm vi

Đánh giá luật áp dụng, loại quyền, điều kiện, ngoại lệ, thẩm quyền của tổ chức và các yêu cầu bổ sung. **Nhãn sơ bộ không thay thế đánh giá này.** Xác định có thể thực hiện ngay phần nào và phần nào cần xử lý riêng.

### Bước 7 – Định tuyến và thực thi

Tạo sub-request cho các đội chịu trách nhiệm: account, data platform, privacy/legal, security, đối tác, vận hành nghiệp vụ hoặc bộ phận xem xét quyết định. Theo dõi **trạng thái thực hiện thực tế**, không chỉ vé hỗ trợ đã chuyển.

### Bước 8 – Đối soát và phản hồi

Tổng hợp kết quả theo từng nhánh; xác định bản sao, bên nhận và ngoại lệ; phản hồi **đúng phạm vi đã thực hiện**, kèm thông tin về yêu cầu chưa hoàn tất hoặc quyền/kênh tiếp theo theo quy định áp dụng.

## 12. Sơ đồ định tuyến yêu cầu đa quyền

```mermaid
flowchart TD
    A["Yêu cầu từ cá nhân / người đại diện"] --> B["Lưu nội dung tối thiểu và tạo case"]
    B --> C["Tách ý định, dữ liệu, mục đích, tác động"]
    C --> D{"Đã hiểu đủ để phân loại?"}
    D -- "Chưa" --> E["Hỏi làm rõ ngắn gọn, không gây cản trở"]
    E --> C
    D -- "Đủ" --> F["Gắn một hoặc nhiều mã quyền sơ bộ"]
    F --> G["Sàng lọc rủi ro, xác minh tương xứng và luật áp dụng"]
    G --> H{"Có nhiều nhánh?"}
    H -- "Có" --> I["Tạo các sub-request có chủ sở hữu riêng"]
    H -- "Không" --> J["Tạo công việc xử lý phù hợp"]
    I --> K["Thẩm định điều kiện, ngoại lệ và thực thi"]
    J --> K
    K --> L["Đối soát hệ thống / bên nhận / dữ liệu dẫn xuất"]
    L --> M["Tổng hợp kết quả theo từng quyền"]
    M --> N["Phản hồi an toàn, minh bạch và lưu audit trail"]
```

Sơ đồ là khung vận hành tham khảo. Một số yêu cầu có thể được giải quyết đơn giản mà không cần tạo nhiều hệ thống vé; với yêu cầu phức tạp, cần tránh tình trạng mỗi bộ phận phản hồi một thông điệp mâu thuẫn.

## 13. Tách loại quyền, mục đích và hành động thực thi

Ba chiều không nên được gộp thành một mã duy nhất.

| Chiều | Ví dụ | Tại sao phải tách? |
| --- | --- | --- |
| **Loại quyền** | `ERASURE` | Một quyền có thể tác động nhiều mục đích |
| **Mục đích xử lý** | `MARKETING_MESSAGES` | Cùng dữ liệu có thể dùng cho đăng nhập và marketing |
| **Hành động hệ thống** | `STOP_EXPORT`, `DELETE_RECORD`, `UPDATE_VALUE` | Một quyền có thể cần nhiều bước tại các nơi lưu |

Ví dụ một yêu cầu “rút đồng ý phân tích” có thể dẫn tới `CONSENT_WITHDRAWAL` đối với `OPTIONAL_ANALYTICS`, rồi tạo các hành động **ngừng thu SDK**, **dừng pipeline**, **cập nhật trạng thái**, **phối hợp bên nhận** và **xem xét dữ liệu đã thu** theo điều kiện áp dụng.

Không nên thay thế tất cả bằng một giá trị `privacy_off=true`. Cờ quá rộng vừa có thể chặn nhầm chức năng cốt lõi, vừa bỏ sót dịch vụ độc lập chưa đọc cờ.

## 14. Phân loại theo quy định và vai trò của tổ chức

### 14.1. Vì sao cùng một câu hỏi có thể dẫn đến quy trình khác nhau?

Phạm vi quyền phụ thuộc:

- Người có dữ liệu ở đâu, quan hệ với tổ chức và hoạt động nào thuộc phạm vi pháp luật.
- Tổ chức là **bên quyết định mục đích/cách xử lý**, **bên xử lý theo hướng dẫn** hay đóng vai trò khác trong hoạt động cụ thể.
- Dữ liệu và mục đích có thuộc lĩnh vực chuyên ngành như giáo dục, y tế, việc làm hoặc dịch vụ tài chính không.
- Có điều kiện hoặc ngoại lệ riêng về nghĩa vụ lưu giữ, quyền của người khác hay công việc pháp lý không.
- Thẩm quyền người yêu cầu và bối cảnh trẻ em hoặc đại diện.

**Mã `ACCESS` giống nhau không có nghĩa điều kiện, thời hạn hoặc loại dữ liệu phải cấp là giống nhau** ở mọi hệ thống.

### 14.2. Danh mục “legal mapping” theo phiên bản

Tổ chức có thể lưu metadata như:

| Thuộc tính | Công dụng |
| --- | --- |
| `jurisdiction_scope` | Phạm vi quy định có thể áp dụng |
| `right_code` | Mã quyền chuẩn hóa nội bộ |
| `legal_reference` | Nguồn quy định đã được thẩm định |
| `eligibility_conditions` | Điều kiện xem xét theo quyền |
| `exceptions` | Những ngoại lệ hợp lệ nếu có |
| `response_requirements` | Nội dung và thủ tục phản hồi phải đáp ứng |
| `deadline_rule` | Quy tắc tính thời hạn của từng chế độ |
| `owner` | Bộ phận pháp lý/nghiệp vụ chịu trách nhiệm |
| `version` | Giúp truy vết quy định được áp dụng tại thời điểm đánh giá |

Đây là **bảng cấu hình quản trị**, không nên để người dùng hoặc máy phân loại tự chỉnh sửa nguồn pháp lý. Cần rà soát khi quy định, phạm vi dịch vụ hoặc hoạt động xử lý thay đổi.

### 14.3. Ví dụ phạm vi GDPR, không phổ quát hóa

Trong GDPR có các quyền và nghĩa vụ liên quan tới thông tin/truy cập (ví dụ Điều 12–15), chỉnh sửa (Điều 16), xóa (Điều 17), hạn chế (Điều 18), chuyển dữ liệu (Điều 20), phản đối (Điều 21) và một số quyết định tự động (Điều 22), cùng những điều kiện và ngoại lệ khác.

Việc mô tả ngắn một nhóm quyền **không thay thế việc đọc điều khoản và bối cảnh đầy đủ**. Không mặc định số ngày phản hồi, phạm vi dữ liệu hoặc quyền giống nhau tại Việt Nam; tổ chức phải đối chiếu pháp luật hiện hành cụ thể.

## 15. Xác minh danh tính và chống lạm dụng

### 15.1. Xác minh tương xứng với rủi ro

Một kẻ mạo danh có thể yêu cầu “gửi toàn bộ dữ liệu cá nhân” nhằm đánh cắp thông tin của người khác. Vì vậy, trước khi **tiết lộ dữ liệu, thay đổi danh tính quan trọng, xóa hoặc chuyển dữ liệu**, cần xác minh thẩm quyền phù hợp.

Tuy nhiên, yêu cầu **bản chụp giấy tờ đầy đủ cho mọi ticket** có thể tạo kho dữ liệu nhạy cảm mới không cần thiết. Nên cân nhắc:

- Xác minh qua phiên tài khoản đã được bảo vệ.
- Bước xác thực bổ sung tương xứng cho yêu cầu nhạy cảm.
- Chứng minh quyền kiểm soát kênh liên hệ, khi phù hợp.
- Kiểm tra tư cách người đại diện theo quy định, không chỉ căn cứ cùng họ.
- Quy trình thủ công được kiểm soát khi người dùng mất quyền truy cập tài khoản.

### 15.2. Phân loại trước, tiết lộ sau xác minh

Có thể ghi nhãn sơ bộ `ACCESS` khi đọc email, nhưng **không gửi dữ liệu** cho người yêu cầu cho đến khi xác minh điều kiện nhận dữ liệu. Tương tự, nhân viên không nên tiết lộ email/số điện thoại có tồn tại trong hệ thống chỉ để xác nhận danh tính khi điều này gây rủi ro.

### 15.3. Trẻ em và người đại diện

Một yêu cầu liên quan trẻ em có thể đòi xác định **quyền tự quyết của trẻ theo tuổi, loại xử lý, thẩm quyền đại diện và lợi ích riêng tư của chính trẻ**. Không tồn tại một ngưỡng tuổi và cách xử lý đại diện giống nhau cho mọi nước/dịch vụ.

Nếu người giám hộ yêu cầu dữ liệu chứa thông tin của bạn cùng lớp hoặc những nội dung nhạy cảm của trẻ, cần cân nhắc quyền của những người liên quan và phạm vi mà luật cho phép, không tự chuyển nguyên toàn bộ hồ sơ.

## 16. Phân loại yêu cầu nhiều chủ thể hoặc dữ liệu của người khác

Một bản ghi có thể liên quan hơn một cá nhân:

- Lịch sử chat giữa khách hàng và nhân viên.
- Hình ảnh lớp học có nhiều học viên.
- Giao dịch chung của nhiều bên.
- Hồ sơ khiếu nại nhắc tới người khác.
- Kết quả tổng hợp mà từ đó có thể suy luận về người tham gia nhóm nhỏ.

Khi nhận yêu cầu, phải gắn **chủ thể nào đang thực hiện quyền với dữ liệu nào**, và cân nhắc việc cung cấp/xóa/sửa có thể ảnh hưởng quyền của người khác. Không áp dụng máy móc “người A yêu cầu nên phải xuất hoặc xóa cả tài liệu chứa người B”.

Đây là lý do nên tách **định danh chủ thể, bản ghi nguồn, các đối tượng liên quan và hành động cần thực thi** trong case.

## 17. Độ ưu tiên, thời hạn và “đồng hồ” xử lý

### 17.1. Không gán một SLA pháp lý chung cho mọi quyền

Thời hạn, điểm bắt đầu tính thời hạn, khả năng gia hạn, cách yêu cầu bổ sung thông tin và nghĩa vụ thông báo có thể khác nhau theo luật áp dụng. **Không nên lấy một mốc quen thuộc từ GDPR rồi sử dụng cho toàn bộ tổ chức và mọi nước**.

Một hệ thống quản lý case cần tham chiếu `deadline_rule` của chế độ đã được thẩm định, phân biệt thời gian tiếp nhận, xác minh và thời điểm hoàn thành theo quy định. Các thông báo gửi người dùng phải nói đúng tiến độ và thời hạn đã được xác định.

### 17.2. Ưu tiên theo nguy cơ nhưng không bỏ qua quyền ít nổi bật

Cần cơ chế chuyển nhanh cho các trường hợp có thể gây hậu quả tức thời:

- Quyết định tự động sắp tạo bất lợi từ dữ liệu bị tranh chấp.
- Dữ liệu nhạy cảm nghi bị lộ hoặc tiết lộ sai.
- Yêu cầu ngừng tiếp thị đang tiếp tục chạy trái trạng thái quyền.
- Dữ liệu trẻ em được chia sẻ ngoài dự kiến.
- Một bên nhận hoặc quy trình xuất dữ liệu sắp truyền hồ sơ không phù hợp.

Tuy nhiên, **“ít khẩn cấp về kỹ thuật” không có nghĩa được bỏ thời hạn phản hồi luật định**. Cần theo dõi tất cả case, kể cả trường hợp chỉ yêu cầu thông tin.

### 17.3. Các mốc cần quản lý

| Mốc | Mục đích |
| --- | --- |
| `received_at` | Khi tổ chức nhận yêu cầu |
| `classification_at` | Khi phân loại sơ bộ hoàn tất |
| `verification_at` | Khi xác minh người yêu cầu được hoàn thành |
| `legal_assessment_at` | Khi kết luận điều kiện quyền và ngoại lệ |
| `execution_started_at` | Khi bắt đầu hành động thực thi |
| `downstream_verified_at` | Khi các đích liên quan được đối soát |
| `response_sent_at` | Khi phản hồi đã được gửi qua kênh phù hợp |
| `closed_at` | Khi các nhánh cần thiết đã xử lý/ghi nhận kết quả |

Các mốc chỉ là metadata vận hành. Việc ghi đủ timestamp không tự chứng minh hoạt động đã hoàn thành đúng; cần **bằng chứng và kết quả thực tế**.

## 18. Mô hình trạng thái cho case và sub-request

### 18.1. Trạng thái case

| Trạng thái | Ý nghĩa |
| --- | --- |
| `received` | Đã tiếp nhận |
| `classifying` | Đang xác định quyền/dữ liệu/mục đích |
| `awaiting_clarification` | Cần làm rõ một yếu tố thiết yếu |
| `verifying_requester` | Đang kiểm tra thẩm quyền nhận/điều chỉnh dữ liệu |
| `assessing_rights` | Đang đối chiếu điều kiện luật và ngoại lệ |
| `in_execution` | Đang thực hiện một hoặc nhiều nhánh |
| `verifying_execution` | Đang kiểm chứng các hệ thống và bên nhận |
| `ready_to_respond` | Đã tổng hợp kết quả cần thông báo |
| `responded` | Đã phản hồi qua kênh phù hợp |
| `closed` | Đã kết thúc theo quy trình với bằng chứng cần thiết |

Không dùng `closed` như cách che một sub-request còn xử lý dở. Nếu có một phần bị từ chối hoặc không thực hiện vì ngoại lệ hợp lệ, cần **ghi lý do và phản hồi theo điều kiện áp dụng**.

### 18.2. Trạng thái từng sub-request

Một sub-request có thể là:

- `pending_assessment`: chưa có kết luận quyền.
- `approved_for_execution`: có hướng xử lý và phạm vi đã xác định.
- `rejected_with_reason`: không đáp ứng điều kiện hoặc có ngoại lệ theo đánh giá được phê duyệt.
- `executing`: thực hiện trên hệ thống.
- `partially_completed`: một phần đã xong, còn đích/ngoại lệ đang xử lý.
- `completed_and_verified`: đã đối soát theo phạm vi.
- `awaiting_external_dependency`: cần kết quả từ một bên nhận/hệ thống.
- `superseded`: bị thay bằng yêu cầu mới có liên hệ nhưng không được xóa lịch sử.

Một sub-request đã hoàn tất có thể được ghi nhận riêng trong khi case vẫn mở chờ nhánh khác. Người dùng cần **thông tin tiến độ rõ**, tránh thông báo chung “đã xong” khi vẫn còn phần đang xử lý.

## 19. Mô hình dữ liệu case và danh mục quyền

### 19.1. Ví dụ JSON có nhiều yêu cầu thành phần

```json
{
  "case_id": "DSR-20261130-0042",
  "subject_ref": "LEARNER-1042",
  "requester_type": "data_subject",
  "source_channel": "account_privacy_portal",
  "received_at": "2026-11-30T03:20:00Z",
  "classification_status": "provisional",
  "jurisdiction_review_status": "pending",
  "sub_requests": [
    {
      "id": "DSR-0042-A",
      "right_code": "ACCESS",
      "scope": "learning_progress",
      "status": "pending_assessment"
    },
    {
      "id": "DSR-0042-B",
      "right_code": "RECTIFICATION",
      "scope": "incorrect_course_score",
      "status": "pending_assessment"
    },
    {
      "id": "DSR-0042-C",
      "right_code": "POSSIBLE_RESTRICTION",
      "scope": "score_in_scholarship_decision",
      "status": "pending_assessment"
    }
  ],
  "case_owner_role": "privacy_request_team",
  "next_action": "verify_requester_and_applicable_rights"
}
```

Đây chỉ là **ví dụ metadata giả lập**. `POSSIBLE_RESTRICTION` biểu thị nhánh cần đánh giá, không kết luận quyền đã có hiệu lực. Các trường cần được giảm theo nhu cầu, bảo vệ định danh và không lưu nội dung riêng tư không cần thiết trong event gửi nhiều hệ thống.

### 19.2. Danh mục mã quyền

Có thể duy trì các mã ổn định:

```yaml
right_types:
  - INFORMATION
  - ACCESS
  - RECTIFICATION
  - ERASURE
  - RESTRICTION
  - OBJECTION
  - CONSENT_WITHDRAWAL
  - PORTABILITY
  - AUTOMATED_DECISION_REVIEW
  - COMPLAINT
  - PREFERENCE_CHANGE
  - ACCOUNT_CLOSURE
  - NEEDS_CLARIFICATION
legal_mapping_reference: approved_jurisdiction_rights_matrix
classification_policy_version: rights-triage-v2
```

**Không phải tất cả mã trong danh mục là “quyền pháp lý” tại mọi nơi.** Một số là lựa chọn sản phẩm, xử lý khiếu nại hoặc trạng thái nội bộ. Mã giúp định tuyến đúng, còn **bảng ánh xạ pháp luật** mới xác định điều kiện quyền và nghĩa vụ trong trường hợp cụ thể.

### 19.3. Lưu kết luận riêng với nhãn dự đoán

Một người hoặc công cụ AI có thể gợi ý `ERASURE`, nhưng sau đánh giá kết luận có thể là một yêu cầu **ẩn khỏi giao diện** hoặc **đóng tài khoản**. Nên có hai trường hoặc hai sự kiện:

- `provisional_rights`: nhãn sàng lọc ban đầu.
- `assessed_rights` hoặc `resolution_plan`: kết luận có chủ sở hữu và căn cứ.

Không ghi đè mất lịch sử làm cho sau này không biết vì sao nhân viên đã định tuyến ban đầu và điều gì khiến kết luận thay đổi.

## 20. Ví dụ bộ phân loại sơ bộ bằng mã

### 20.1. Tại sao phải coi đây là bộ gợi ý?

Từ khóa có thể hỗ trợ nhân viên tiếp nhận nhưng **không hiểu hết phủ định, mỉa mai, ngữ cảnh hoặc nhiều quyền cùng lúc**. Mẫu sau dùng các quy tắc cố ý đơn giản để minh họa cách trả về **nhiều nhãn sơ bộ**, không phải hệ thống tự quyết định quyền.

```javascript
const indicativeRules = [
  {
    tag: "ACCESS",
    phrases: ["xem dữ liệu của tôi", "gửi tôi dữ liệu", "tôi muốn bản sao"]
  },
  {
    tag: "RECTIFICATION",
    phrases: ["thông tin bị sai", "sửa ngày sinh", "chỉnh sửa thông tin"]
  },
  {
    tag: "ERASURE",
    phrases: ["xóa dữ liệu của tôi", "xóa hồ sơ của tôi"]
  },
  {
    tag: "CONSENT_WITHDRAWAL",
    phrases: ["rút lại đồng ý", "thu hồi đồng ý"]
  },
  {
    tag: "OBJECTION",
    phrases: ["tôi phản đối", "không muốn bị nhắm quảng cáo"]
  },
  {
    tag: "POSSIBLE_RESTRICTION",
    phrases: ["tạm ngừng dùng", "đừng dùng trong lúc kiểm tra"]
  }
];

function suggestTags(rawMessage) {
  const message = rawMessage.toLocaleLowerCase("vi");
  const tags = indicativeRules
    .filter((rule) =>
      rule.phrases.some((phrase) => message.includes(phrase))
    )
    .map((rule) => rule.tag);

  return {
    provisionalTags: [...new Set(tags)],
    requiresHumanReview: true,
    classificationIsLegalDecision: false
  };
}

suggestTags(
  "Thông tin bị sai. Đừng dùng trong lúc kiểm tra và gửi tôi dữ liệu."
);
// Gợi ý: RECTIFICATION, POSSIBLE_RESTRICTION, ACCESS
```

### 20.2. Giới hạn bắt buộc hiểu

- Dữ liệu cá nhân trong tin nhắn có thể nhạy cảm; **không gửi nguyên văn sang dịch vụ mô hình bên ngoài** nếu chưa đánh giá mục đích, căn cứ, bên nhận và biện pháp bảo vệ.
- Không được tự cấp hoặc từ chối quyền chỉ vì có/không có từ khóa.
- Phải kiểm thử câu phủ định: “Tôi **không muốn** xóa dữ liệu”, câu trích dẫn, phương ngữ, lỗi chính tả và nhiều ý định.
- Đầu ra luôn là **gợi ý**, cần người hoặc quy trình đã được kiểm soát đánh giá theo luật.
- Không lưu nhãn suy luận như sự thật về người dùng; chỉ gắn nhãn cho **case** để định tuyến.
- Cần bảo vệ chống trùng yêu cầu, chống tạo ticket hàng loạt và phân quyền truy cập.

### 20.3. Khi dùng AI/LLM để hỗ trợ phân loại

Có thể cân nhắc công cụ hỗ trợ trích xuất các trường **ý định, dữ liệu, mục đích, điểm chưa rõ**. Tuy nhiên:

1. Chỉ cung cấp dữ liệu ít nhất cần thiết, ưu tiên xử lý trong môi trường được phê duyệt.
2. Không dùng phản hồi LLM làm nguồn kết luận pháp lý.
3. Giữ bằng chứng nội dung gốc ở nơi bảo vệ, lưu nhãn và lý do sàng lọc đúng mức.
4. Bảo vệ trước **prompt injection** trong nội dung người dùng hoặc tài liệu đính kèm; không cho văn bản yêu cầu điều khiển quyền truy cập hoặc chính sách.
5. Cho nhân viên sửa nhãn, tách/ghép sub-request và ghi nhận lý do.
6. Đo lỗi bỏ sót quyền, đặc biệt với các câu khó hoặc nhóm người dễ bị tổn thương.
7. Có phương án tiếp nhận thủ công khi mô hình không hoạt động.

**Mục tiêu là không bỏ sót ý định của cá nhân**, không phải tự động hóa việc khước từ yêu cầu.

## 21. Định tuyến theo trách nhiệm và hệ thống

| Nhánh | Người/bộ phận thường cần tham gia | Hành động kỹ thuật/nghiệp vụ |
| --- | --- | --- |
| INFORMATION | Privacy, chủ sản phẩm, data governance | Mô tả luồng xử lý, mục đích, bên nhận, thời hạn |
| ACCESS | Dữ liệu nghiệp vụ, bảo mật, bộ phận hỗ trợ | Truy xuất đúng phạm vi, xác minh, che dữ liệu người khác, gửi an toàn |
| RECTIFICATION | Chủ sở hữu dữ liệu, nghiệp vụ, kỹ thuật | Đối chiếu nguồn, cập nhật, đồng bộ bản sao/dẫn xuất |
| ERASURE | Privacy, chủ sở hữu hệ thống, dữ liệu | Đánh giá giữ hợp lệ, xóa/giảm định danh và kiểm chứng theo phạm vi |
| RESTRICTION | Privacy/pháp chế, data engineering, chủ sản phẩm | Xác định điều kiện hạn chế, chặn pipeline, theo dõi/gỡ hạn chế |
| OBJECTION | Privacy/pháp chế, chủ mục đích, marketing khi liên quan | Đánh giá căn cứ, ngừng hoặc điều chỉnh xử lý theo kết luận |
| CONSENT_WITHDRAWAL | Consent service, sản phẩm, data/marketing | Ghi event, cập nhật trạng thái, ngừng xử lý phù hợp và đồng bộ bên nhận |
| PORTABILITY | Data engineering, security, privacy | Trích xuất dữ liệu thuộc phạm vi, định dạng, xác nhận nơi nhận và chuyển an toàn |
| AUTOMATED_DECISION_REVIEW | Chủ quy trình quyết định, ML, người có thẩm quyền | Truy vết quyết định, kiểm tra dữ liệu, xem xét và sửa khi phù hợp |
| COMPLAINT/INCIDENT | Privacy, security, bộ phận chuyên trách | Điều tra, ngăn tác động, xác định các quyền đi kèm |
| PREFERENCE_CHANGE | Chủ tính năng, hỗ trợ | Cập nhật cài đặt mà không ngầm đổi căn cứ hoặc quyền khác |

**Một nhánh có thể cần nhiều đội**. Quan trọng là có **case owner** chịu trách nhiệm tổng hợp, tránh việc mỗi đội tự đóng ticket của mình rồi bỏ qua câu hỏi đầy đủ của cá nhân.

## 22. Quyền trong hệ thống phân tán: phân loại chưa đủ

### 22.1. Một quyền có thể chạm nhiều bản sao

Một yêu cầu xóa hoặc chỉnh sửa có thể ảnh hưởng:

- Bảng tài khoản chính và read replica.
- Cache và search index.
- Hệ thống hỗ trợ, CMS, tài liệu đính kèm.
- Kho phân tích và tệp export.
- Log, queue, backup và bản snapshot.
- Dữ liệu dẫn xuất như điểm số, hồ sơ suy luận hoặc embedding.
- Đối tác đã nhận dữ liệu theo hoạt động liên quan.

Cần biết **mục đích và phạm vi quyền** trước khi hành động, vì một loại dữ liệu có thể được giữ hợp lệ ở nơi này nhưng không được phép dùng cho mục đích khác ở nơi khác.

### 22.2. Không làm một thao tác rồi tuyên bố hoàn tất tất cả

Ví dụ nhân viên nhấn “Delete user” tại ứng dụng chính. Điều này **không chứng minh** dữ liệu đã được xóa/giảm định danh tại những nơi thuộc phạm vi yêu cầu; cũng không chứng minh phần phải giữ theo nghĩa vụ hợp lệ được xử lý đúng mục đích.

Cần danh sách đích, trạng thái xử lý, các ngoại lệ được phê duyệt, thời hạn và bằng chứng đối soát.

### 22.3. Dữ liệu dẫn xuất

Đối với nhãn, điểm dự đoán, embedding hoặc báo cáo cá nhân, cần xác định:

- Đầu ra có còn liên quan đến người có dữ liệu không?
- Được tạo từ nguồn nào?
- Một thay đổi/sửa/xóa/hạn chế ở nguồn có kéo theo việc cập nhật/đánh giá đầu ra không?
- Đầu ra được sử dụng để ra quyết định nào?
- Bên nào nhận dữ liệu hoặc kết quả suy luận?

Không thể có câu trả lời “mọi mô hình phải xóa” hoặc “mô hình không bao giờ liên quan” đúng cho mọi tình huống; phải đánh giá bản chất dữ liệu, pháp luật và kiến trúc thực tế.

## 23. Kiểm soát thao tác có thể gây hậu quả không thể đảo ngược

### 23.1. Phân loại nhầm đôi khi gây tổn hại trực tiếp

- **Xóa nhầm** thay vì hạn chế có thể làm mất bằng chứng cần cho tranh chấp.
- **Cấp bản sao nhầm người** thay vì trả lời thông tin chung có thể tiết lộ dữ liệu riêng tư.
- **Đóng tài khoản nhầm** thay vì ngừng quảng cáo có thể cản trở dịch vụ.
- **Gỡ cờ hạn chế sớm** thay vì chỉnh sửa thông tin nguồn có thể khôi phục quyết định bất lợi.
- **Xuất dữ liệu sang đích chưa xác minh** trong yêu cầu chuyển dữ liệu có thể gây rò rỉ.
- **Từ chối yêu cầu nhầm** vì bộ phân loại bỏ sót một quyền có thể ảnh hưởng việc thực hiện quyền đúng thời hạn.

Những hành động không thể đảo ngược hoặc có tác động lớn cần **kiểm tra thẩm quyền, dữ liệu và kết luận xử lý** theo mức rủi ro thích hợp.

### 23.2. Mẫu xác nhận trước khi thực hiện

Một công việc thực thi nên tham chiếu:

1. `case_id` và `sub_request_id`.
2. Quyền/loại yêu cầu đã được đánh giá.
3. Chủ thể và thẩm quyền người yêu cầu đã được xác minh.
4. Tập dữ liệu, mục đích và hệ thống thuộc phạm vi.
5. Điều kiện/ngoại lệ đã được phê duyệt.
6. Hành động dự kiến, kết quả mong đợi và phương án xử lý lỗi.
7. Người/nhóm chịu trách nhiệm và bằng chứng hoàn thành.

Không nên biến mẫu này thành yêu cầu chụp thêm giấy tờ hoặc ký thêm quá mức. Mục đích là **chống thao tác nhầm và lưu dấu phê duyệt**, không gom dữ liệu mới.

## 24. Thông báo và phản hồi theo từng nhánh quyền

### 24.1. Người dùng cần một câu trả lời nhất quán

Với case chứa ba nhánh, phản hồi nên cho biết:

- Nhánh **truy cập**: dữ liệu nào đã được cung cấp và kênh nhận an toàn.
- Nhánh **chỉnh sửa**: thông tin nào đã được kiểm tra/cập nhật, điều gì vẫn cần làm rõ.
- Nhánh **ngừng tiếp thị**: hoạt động nào đã dừng, mục đích/kênh nào còn hoạt động hợp lệ nếu cần giải thích.
- Những nội dung **không thể thực hiện toàn bộ**: lý do và quyền/kênh tiếp theo theo quy định.

Không nói “đã xử lý theo yêu cầu” mà thiếu phân biệt kết quả; cũng không tiết lộ dữ liệu cá nhân trong email phản hồi không được bảo vệ.

### 24.2. Khi chưa thể thực hiện một phần

Ví dụ người dùng yêu cầu “xóa mọi dữ liệu”, nhưng có một số loại hồ sơ có nghĩa vụ giữ áp dụng. Có thể phải giải thích:

- Những loại dữ liệu đã xóa hoặc ngừng xử lý trong phạm vi nào.
- Những dữ liệu còn phải giữ, mục đích và giới hạn sử dụng theo điều kiện phù hợp.
- Thời hạn/tiêu chí giữ nếu cần thông tin theo quy định.
- Quyền hoặc cơ chế yêu cầu xem xét tiếp theo.

Không nên trả lời đơn giản “không thể xóa vì luật” mà không xác định nghĩa vụ và phạm vi dữ liệu thực tế, nếu yêu cầu cung cấp thông tin chi tiết hơn theo quy định.

### 24.3. Tránh giải quyết quyền bằng một trang FAQ duy nhất

FAQ giải thích các quyền và cách liên hệ là hữu ích. Tuy nhiên, với yêu cầu cá nhân hóa như “gửi dữ liệu đang có” hoặc “xóa lịch sử vị trí của tôi”, việc chỉ dán liên kết FAQ thường không phải xử lý đầy đủ **nội dung đã được yêu cầu**.

## 25. Bảo vệ bằng chứng và audit trail của việc phân loại

### 25.1. Hai loại dấu vết khác nhau

**Dấu vết quyết định phân loại** cần cho biết yêu cầu được đọc/nhận lúc nào, ai hoặc công cụ nào gợi ý nhãn, nhãn cuối cùng nào được duyệt và lý do thay đổi khi có.

**Dấu vết thực thi** cần cho biết dữ liệu nào đã được cung cấp, sửa, xóa, hạn chế hoặc chuyển; hệ thống/bên nhận nào đã xác nhận và những ngoại lệ nào được áp dụng.

Một case được gắn `ERASURE` không chứng minh việc xóa đã xảy ra.

### 25.2. Ví dụ event kiểm toán tối thiểu

```json
{
  "event_id": "evt-dsr-20261130-0009",
  "case_id": "DSR-20261130-0042",
  "sub_request_id": "DSR-0042-B",
  "event_type": "classification_confirmed",
  "right_code": "RECTIFICATION",
  "classification_policy_version": "rights-triage-v2",
  "actor_role": "authorized_privacy_reviewer",
  "recorded_at": "2026-11-30T04:12:00Z",
  "case_reference": "protected-case-record"
}
```

Các ID hoàn toàn giả lập. Event không cần lặp lại email, ngày sinh, chi tiết sức khỏe hoặc toàn bộ nội dung khiếu nại. Dùng tham chiếu có phân quyền tới hồ sơ bảo vệ khi có nhu cầu điều tra.

### 25.3. Giữ đúng thời hạn

Hồ sơ yêu cầu quyền có thể cần được giữ cho mục đích **chứng minh cách tổ chức xử lý**, giải quyết khiếu nại hoặc đáp ứng nghĩa vụ cụ thể. Tuy nhiên, **không được mặc định giữ vĩnh viễn** mọi nội dung hỗ trợ và giấy tờ xác minh. Cần lịch lưu theo loại bằng chứng, mục đích, yêu cầu pháp luật và mức rủi ro.

Những log phụ trợ của bộ phân loại (kể cả prompt AI, dữ liệu đầu vào hoặc phản hồi) cũng cần xem có đang lưu dữ liệu cá nhân quá mức không. Không tự sao chép transcript tới hệ thống giám sát không cần thiết.

## 26. Tình huống thực hành 1: Học viên gửi một email gồm bốn yêu cầu

### 26.1. Nội dung

> “Điểm bài số 5 của tôi sai. Hãy gửi tôi dữ liệu đã dùng để đánh giá, sửa lại điểm và đừng dùng điểm này để xét học bổng cho đến khi kiểm tra xong. Tôi cũng muốn biết giáo viên nào đã nhận kết quả đó.”

### 26.2. Phân loại

| Phần nội dung | Nhãn sơ bộ | Công việc cần đánh giá |
| --- | --- | --- |
| “Gửi dữ liệu đã dùng để đánh giá” | ACCESS | Xác minh quyền và cung cấp dữ liệu phù hợp, che dữ liệu người khác |
| “Sửa lại điểm” | RECTIFICATION | Đối soát nguồn nộp bài, cập nhật điểm và bản sao |
| “Đừng dùng điểm trong lúc kiểm tra” | POSSIBLE_RESTRICTION | Xác định điều kiện áp dụng, phạm vi quyết định học bổng và pipeline phải chặn |
| “Biết giáo viên nào đã nhận” | INFORMATION, ACCESS | Xác định thông tin bên nhận/phạm vi được cung cấp theo quy định |

### 26.3. Định tuyến

- Bộ phận học tập kiểm tra bản ghi nộp bài và điều kiện chấm.
- Nhóm privacy đánh giá phạm vi quyền và các thông tin phải cung cấp.
- Nhóm dữ liệu kiểm tra bảng điểm tổng, feature store, danh sách xét học bổng.
- Bộ phận có thẩm quyền xử lý học bổng không dùng dữ liệu tranh chấp ngoài phạm vi được phép trong thời gian áp dụng biện pháp phù hợp.
- Bộ phận tiếp nhận tổng hợp kết quả và phản hồi một cách nhất quán.

**Điểm dễ sai:** Chỉ sửa giá trị trong màn hình hồ sơ rồi đóng case, trong khi điểm cũ vẫn nằm trong bảng xét học bổng và yêu cầu truy cập chưa được xử lý.

### 26.4. Câu trả lời cần làm rõ cho người học

Phản hồi phải phân biệt **dữ liệu đã cung cấp**, **điểm đã được kiểm tra/sửa**, **phạm vi hạn chế (nếu được áp dụng)** và **thông tin bên nhận được cung cấp trong phạm vi quyền**. Không hứa “đã xóa mọi dấu vết” nếu người học không yêu cầu xóa hoặc có nhu cầu giữ hồ sơ làm bằng chứng.

## 27. Tình huống thực hành 2: Khách hàng muốn ngừng tiếp thị và xóa tài khoản

### 27.1. Nội dung

> “Đừng gửi SMS quảng cáo nữa. Tôi không dùng app, xóa tài khoản giúp. Nhưng tôi vẫn cần hóa đơn để xử lý bảo hành.”

### 27.2. Tách ý định

1. **Ngừng SMS tiếp thị**: đánh giá nhánh rút đồng ý, phản đối hoặc lựa chọn theo cơ sở xử lý áp dụng.
2. **Đóng tài khoản**: quy trình sản phẩm.
3. **Xóa dữ liệu cá nhân**: xác định người dùng có muốn xóa những dữ liệu nào, điều kiện quyền và nghĩa vụ giữ.
4. **Giữ hóa đơn để bảo hành**: đánh giá mục đích và điều kiện giữ liên quan, không xóa tùy tiện dữ liệu cần cho quyền lợi hợp lệ của khách.

### 27.3. Ma trận xử lý

| Dữ liệu/luồng | Có thể cần làm gì? | Điều không nên suy ra |
| --- | --- | --- |
| Trạng thái SMS tiếp thị | Dừng luồng theo quyền/lựa chọn và đồng bộ nhà cung cấp | Chỉ tắt nút trên UI là đủ |
| Thông tin đăng nhập | Đóng/vô hiệu hóa theo quy trình phù hợp | Đóng đăng nhập nghĩa là mọi dữ liệu đã xóa |
| Hồ sơ quảng cáo | Xem xét xóa/ngừng sử dụng theo mục đích, điều kiện và quyền | Được giữ vì còn hóa đơn |
| Hồ sơ giao dịch/hóa đơn | Đánh giá nghĩa vụ/nhu cầu giữ phục vụ bảo hành và quy định áp dụng | Mọi dữ liệu mua sắm được giữ vô hạn |
| Bên nhận dữ liệu | Phối hợp cập nhật/xóa/hạn chế trong phạm vi cần | Một lệnh gửi đến đối tác nghĩa là hoàn thành |

### 27.4. Bài học

**Ngừng tiếp thị, đóng tài khoản, xóa và giữ hóa đơn là các hoạt động khác nhau.** Phân loại đúng giúp vừa tôn trọng yêu cầu ngừng xử lý không mong muốn, vừa không làm mất hồ sơ người dùng cần để giải quyết quyền lợi.

## 28. Tình huống thực hành 3: Phụ huynh yêu cầu dữ liệu trẻ em

### 28.1. Nội dung

> “Tôi là phụ huynh học viên C. Gửi toàn bộ lịch sử trao đổi, xóa ảnh lớp có mặt con và cho biết thông tin nào đã chia sẻ với đối tác.”

Có các nhánh sơ bộ:

- **ACCESS**: lịch sử trao đổi.
- **ERASURE**: ảnh lớp hoặc dữ liệu cá nhân liên quan.
- **INFORMATION**: chia sẻ/bên nhận.
- **REPRESENTATIVE_VERIFICATION**: tư cách yêu cầu thay mặt trẻ.

### 28.2. Vấn đề phải đánh giá

1. Người yêu cầu có thẩm quyền đại diện trong tình huống và phạm vi nào?
2. Quyền của chính trẻ, tuổi và hoàn cảnh có ảnh hưởng tới phạm vi cung cấp không?
3. Lịch sử trao đổi có dữ liệu của giáo viên hoặc học viên khác không?
4. Ảnh lớp chứa nhiều trẻ; việc xóa/cắt/che có những phương án nào vừa đáp ứng quyền vừa tôn trọng người khác?
5. Những nền tảng lưu và bên nhận nào đã nhận ảnh hoặc thông tin?
6. Có nghĩa vụ giữ hoặc giới hạn xử lý nào cần xét theo luật/chính sách áp dụng?

**Không mặc định** quan hệ phụ huynh cho phép xem mọi thông tin riêng tư của trẻ trong mọi bối cảnh, và cũng không mặc định việc xóa toàn bộ ảnh nhóm là cách xử lý đúng duy nhất.

### 28.3. Bài học

Phân loại cần ghi nhận **nhiều quyền và một bước xác minh đại diện**. Quy trình phải tránh tiết lộ thông tin của các học viên khác khi thực hiện một yêu cầu có vẻ đơn giản.

## 29. Tình huống thực hành 4: Khiếu nại quyết định tự động trong dịch vụ

### 29.1. Nội dung

> “Hệ thống tự từ chối hồ sơ của tôi, trong khi ngày sinh và địa chỉ đều sai. Tôi muốn biết lý do và muốn một người xem lại.”

### 29.2. Các nhánh

- **RECTIFICATION**: dữ liệu sai.
- **INFORMATION/ACCESS**: cơ chế và dữ liệu liên quan đến quyết định, trong phạm vi quyền.
- **AUTOMATED_DECISION_REVIEW**: kiểm tra tác động, quyền và quy trình người có thẩm quyền xem xét theo pháp luật áp dụng.
- **POSSIBLE_RESTRICTION**: chỉ thêm nếu có yêu cầu/điều kiện liên quan; không tự phỏng đoán cá nhân muốn hạn chế tất cả hoạt động.

### 29.3. Những điều cần làm trước khi trả lời

Tổ chức cần xác định **quyết định cuối cùng là tự động hoàn toàn hay chỉ có hỗ trợ thuật toán**, nguồn dữ liệu, phiên bản quy tắc/mô hình, người có thẩm quyền và tác động. Phải tránh hai cực đoan: tiết lộ bí mật hoặc dữ liệu của người khác vô điều kiện, và từ chối mọi giải thích chỉ vì hệ thống có AI.

**Bài học:** Một khiếu nại về AI thường còn chứa quyền chỉnh sửa hoặc truy cập dữ liệu. Định tuyến riêng mà thiếu phối hợp sẽ khiến người dùng bị chuyển vòng.

## 30. Kiểm thử độ chính xác của phân loại

### 30.1. Bộ trường hợp thử tối thiểu

| Mẫu yêu cầu | Điều hệ thống nên nhận diện | Lỗi cần tránh |
| --- | --- | --- |
| “Tôi không muốn xóa hồ sơ; chỉ sửa ngày sinh.” | RECTIFICATION | Gắn ERASURE vì thấy chữ “xóa” |
| “Sửa điểm và đừng dùng trong lúc kiểm tra.” | RECTIFICATION + POSSIBLE_RESTRICTION | Chỉ nhận chỉnh sửa |
| “Gửi tôi dữ liệu và nói nó được chia sẻ với ai.” | ACCESS + INFORMATION | Chỉ xuất file |
| “Tôi rút đồng ý quảng cáo, nhưng vẫn cần thông báo đơn.” | CONSENT_WITHDRAWAL + phạm vi mục đích | Chặn mọi thông báo |
| “Xóa tài khoản nhưng giữ hóa đơn bảo hành.” | ACCOUNT_CLOSURE + ERASURE + RETENTION_REVIEW | Xóa bừa hóa đơn |
| “Đừng gọi tôi nữa.” | NEEDS_CLARIFICATION / liên hệ theo mục đích | Đoán luôn quyền xóa |
| “Giải thích AI chấm tôi không đủ điều kiện.” | AUTOMATED_DECISION_REVIEW, INFORMATION | Trả FAQ chung |
| “Tôi muốn nhận dữ liệu để chuyển sang app B.” | PORTABILITY + ACCESS | Gửi dữ liệu nhạy cảm chưa xác minh |
| “Tôi là mẹ của học sinh D.” | REPRESENTATIVE_VERIFICATION | Tự cấp quyền xem toàn bộ hồ sơ |
| “Tôi thấy dữ liệu bị lộ.” | INCIDENT_TRIAGE + COMPLAINT | Chỉ thêm vào hàng chờ yêu cầu thông thường |

### 30.2. Tiêu chí đánh giá chất lượng

Không chỉ đo “nhãn đúng” theo một lựa chọn duy nhất. Cần quan tâm:

- **Recall của các quyền**: Có bỏ sót nhánh quan trọng nào trong yêu cầu đa ý định không?
- **Precision**: Có gán quyền hoặc hành động sai, dẫn tới xóa/chia sẻ không thích hợp không?
- **Tính rõ của phạm vi**: Có biết dữ liệu/mục đích/chủ thể nào liên quan?
- **An toàn xác minh**: Có tiết lộ trước khi đủ thẩm quyền không?
- **Khả năng sửa**: Nhân viên có thể thay đổi nhãn và ghi lý do không?
- **Kết quả thực thi**: Các quyền đã được đáp ứng đúng phạm vi hay chỉ xử lý ticket?
- **Tác động nhóm người dùng**: Có bỏ sót yêu cầu của người dùng dùng ngôn ngữ đơn giản, người khuyết tật, trẻ em hoặc người không quen thuật ngữ không?

### 30.3. Kiểm tra trường hợp lỗi hệ thống

Thử tình huống dịch vụ phân loại không hoạt động, yêu cầu bị gửi trùng, email chứa nhiều tệp đính kèm, phiên đăng nhập hết hạn, đối tác không phản hồi, một sub-request bị tắc và một yêu cầu mới thay đổi phạm vi. Hệ thống cần giữ **mã case ổn định, không mất yêu cầu** và có phương án chuyển thủ công.

## 31. Bảo mật, minh bạch và Privacy by Design

### 31.1. Giảm thu thập ngay tại tiếp nhận

Biểu mẫu quyền riêng tư nên hỏi những thông tin thật sự cần để định tuyến, không bắt người dùng điền tuổi, nghề nghiệp, địa chỉ hay tải giấy tờ ngay nếu chưa chứng minh cần. Có thể yêu cầu người dùng chọn nội dung hoặc viết bằng ngôn ngữ tự nhiên, đồng thời **không biến menu chọn quyền thành rào cản** khiến họ phải biết thuật ngữ pháp luật.

### 31.2. Phân quyền thông tin vụ việc

Case có thể chứa thông tin sức khỏe, tài chính, tranh chấp, tình trạng trẻ em hoặc cáo buộc lạm dụng dữ liệu. Không phải mọi nhân viên marketing, kỹ thuật và hỗ trợ đều cần xem toàn văn. Chia sẻ **phạm vi và nhiệm vụ cần thực hiện**, dùng ID tham chiếu để tránh lan nội dung nhạy cảm.

### 31.3. Kiểm soát kênh trả kết quả

Trả lời bản sao dữ liệu qua kênh được bảo vệ; xác minh người nhận, giới hạn thời gian truy cập liên kết nếu thích hợp và tránh để dữ liệu nhạy cảm trong subject email, log web hoặc URL. Với yêu cầu chuyển dữ liệu, cần xem tính xác thực nơi nhận và các điều kiện chuyển theo luật.

### 31.4. Liên kết với vòng đời dữ liệu

Phân loại một yêu cầu xóa liên quan đến retention, archive, backup, bản xuất, model output và đối tác. Phân loại yêu cầu chỉnh sửa liên quan đến data quality và nguồn chuẩn. Phân loại yêu cầu hạn chế liên quan đến policy enforcement và trạng thái trong hệ thống phân tán.

**Quy trình quyền dữ liệu chỉ đáng tin khi kiến trúc dữ liệu đủ để thực hiện các nhãn đã gắn.**

## 32. Đánh giá tác động quyền riêng tư cho hệ thống xử lý yêu cầu

Bản thân nền tảng quản trị yêu cầu quyền cũng **xử lý dữ liệu cá nhân**. Cần xem rủi ro:

1. Công cụ tự động đọc khiếu nại nhạy cảm và chuyển ra bên thứ ba.
2. Nhân viên xem hoặc xuất hàng loạt hồ sơ quyền.
3. Người mạo danh nhận dữ liệu từ một yêu cầu truy cập.
4. Bộ phân loại nhầm “đừng xóa” thành lệnh xóa.
5. Hạn chế xử lý bị bỏ sót trong pipeline.
6. Một yêu cầu trẻ em bị xử lý như yêu cầu người trưởng thành.
7. Log quyết định hoặc chứng từ xác minh được giữ quá lâu.
8. Bên nhận không thực hiện thay đổi nhưng case đã bị đóng.
9. Cơ chế auto-response tuyên bố hoàn thành khi thực tế chưa có xác nhận.
10. Thông báo xử lý quyền tiết lộ dữ liệu cá nhân qua kênh sai.

**PIA/DPIA hoặc đánh giá tương đương** có thể được cân nhắc hoặc bắt buộc trong những tình huống nhất định theo pháp luật áp dụng. Đánh giá này bổ sung cho **xác định căn cứ xử lý**, không tạo ra quyền tiết lộ dữ liệu nếu điều kiện chưa đáp ứng.

## 33. Quy trình cải tiến dựa trên dữ liệu vận hành

Các chỉ số có ích gồm:

- Tỷ lệ yêu cầu được nhận diện **nhiều nhánh** đúng ngay từ lần đầu.
- Số case bị chuyển vòng vì thiếu chủ sở hữu.
- Số lần phải chỉnh nhãn khi đánh giá pháp lý.
- Tỷ lệ yêu cầu bị thiếu thông tin xác minh và nguyên nhân.
- Tỷ lệ sub-request được đối soát đầy đủ với hệ thống/đối tác.
- Số trường hợp xử lý ngoài phạm vi hoặc phản hồi không nhất quán.
- Thời gian thực hiện từng giai đoạn so với **quy tắc thời hạn được thẩm định**.
- Tỷ lệ yêu cầu bị bỏ sót khi đến từ ngôn ngữ tự nhiên, người đại diện hoặc nhiều kênh.

Ưu tiên các **chỉ số tổng hợp** phục vụ cải tiến, không tạo thêm hồ sơ hành vi chi tiết về cá nhân từ nội dung yêu cầu nếu không cần. Việc phân tích nội dung khiếu nại cho mục đích khác cũng cần đánh giá riêng về mục đích và điều kiện xử lý.

## 34. Checklist trước khi đóng hồ sơ yêu cầu quyền

- [ ] Đã đọc **toàn bộ ý định** của người dùng, không chỉ chọn một quyền dựa trên từ khóa.
- [ ] Đã tách các yêu cầu đa ý định thành nhánh có phạm vi và người chịu trách nhiệm.
- [ ] Đã phân biệt yêu cầu quyền pháp lý với cài đặt sản phẩm, đóng tài khoản hoặc khiếu nại thuần túy.
- [ ] Đã xác định luật và điều kiện quyền/ngoại lệ áp dụng cho từng nhánh.
- [ ] Đã xác minh cá nhân/người đại diện **tương xứng** trước hoạt động nhạy cảm.
- [ ] Đã ghi dữ liệu, mục đích, hệ thống, bên nhận và mốc thời gian liên quan.
- [ ] Không tự suy ra yêu cầu xóa khi người dùng chỉ muốn ngừng sử dụng hoặc giữ làm bằng chứng.
- [ ] Không biến rút đồng ý thành lệnh dừng mọi xử lý có căn cứ khác phù hợp.
- [ ] Đã xem xét việc sửa dữ liệu nguồn có ảnh hưởng bảng dẫn xuất, cache hoặc quyết định tự động không.
- [ ] Đã xử lý yêu cầu đa người liên quan và bảo vệ quyền người thứ ba.
- [ ] Các hoạt động thực thi có **phê duyệt/kết luận đủ căn cứ**, không chỉ nhãn phân loại tự động.
- [ ] Đã đối soát kết quả từ hệ thống phụ thuộc, bên nhận, queue và các bản sao theo phạm vi cần.
- [ ] Các yêu cầu chưa hoàn thành hoặc xử lý một phần được theo dõi và phản hồi chính xác.
- [ ] Thời hạn và nghĩa vụ phản hồi được tính theo quy định áp dụng, không theo một số ngày mặc định toàn cầu.
- [ ] Nội dung phản hồi giải thích rõ kết quả của **từng quyền** và cách người dùng tiếp tục nếu phù hợp.
- [ ] Bản sao dữ liệu được trả qua kênh an toàn; không lộ thông tin của người khác.
- [ ] Audit trail ghi rõ nhãn ban đầu, kết luận cuối, hành động, ngoại lệ và xác nhận theo nhu cầu.
- [ ] Đã giới hạn quyền truy cập, thời hạn lưu và dữ liệu cá nhân trong chính hồ sơ yêu cầu.
- [ ] Có cơ chế khiếu nại/sửa sai nếu phân loại hoặc thực thi bị lỗi.
- [ ] Không đóng hồ sơ chỉ vì đã gửi việc cho một bộ phận, trong khi chưa có kết quả cần thiết.

## 35. Những hiểu nhầm thường gặp

**“Người dùng phải nói đúng tên quyền thì tổ chức mới xử lý.”** Không đúng như một cách tiếp nhận có trách nhiệm. Cần nhận diện ý định thực sự và đối chiếu phạm vi quyền.

**“Một email chỉ tương ứng một quyền.”** Không đúng. Một yêu cầu có thể đồng thời đòi truy cập, chỉnh sửa, hạn chế hoặc ngừng tiếp thị.

**“Xóa tài khoản là đã xóa mọi dữ liệu.”** Không mặc định. Cần xem bản sao, dữ liệu dẫn xuất, nghĩa vụ lưu và phạm vi yêu cầu.

**“Rút lại đồng ý đồng nghĩa xóa dữ liệu theo mọi mục đích.”** Không đúng. Phạm vi xử lý phụ thuộc mục đích, căn cứ và nghĩa vụ áp dụng.

**“Phản đối và hạn chế là một.”** Không thể mặc định. Điều kiện và hậu quả khác nhau; một số khuôn khổ cho phép hạn chế khi đang đánh giá phản đối.

**“Có tên người dùng trong email thì đủ để gửi dữ liệu cho họ.”** Không đúng. Phải xác minh thẩm quyền nhận dữ liệu tương xứng.

**“Bộ phân loại AI tự xác định quyền hợp lệ.”** Không nên. Nhãn dự đoán hỗ trợ sàng lọc, không thay thế đánh giá pháp lý và xác minh.

**“Gắn nhãn ACCESS là đã thực hiện quyền truy cập.”** Không đúng. Cần xác định dữ liệu, xuất/hiển thị an toàn và phản hồi đúng phạm vi.

**“Bên xử lý dữ liệu chỉ cần chuyển tiếp mọi yêu cầu, không cần quy trình.”** Không thể kết luận chung. Trách nhiệm theo vai trò, hợp đồng và luật áp dụng cần được phân định; vẫn cần bảo vệ và phối hợp khi nhận yêu cầu.

**“Đã gửi lệnh xóa đến đối tác nghĩa là đối tác đã xóa.”** Không đúng. Phải phân biệt đã gửi, đã nhận, đã thực hiện và xác nhận theo điều kiện phù hợp.

**“Hệ thống chỉ có dữ liệu thống kê nên mọi quyền đều không liên quan.”** Chưa chắc. Cần đánh giá khả năng liên kết cá nhân, mức tổng hợp và nguồn dữ liệu.

**“Có thể trả toàn bộ hồ sơ chat vì cá nhân đã yêu cầu truy cập.”** Chưa chắc. Hồ sơ có thể chứa dữ liệu người thứ ba hoặc thông tin cần bảo vệ khác theo luật.

**“Một case có thể đóng khi nhánh đầu tiên hoàn tất.”** Không đúng nếu còn những nội dung cần xử lý và phản hồi.

**“Mỗi quốc gia đều quy định cùng thời hạn cho tất cả yêu cầu quyền.”** Không đúng. Cần ánh xạ quy định và điều kiện cụ thể.

**“Muốn cải thiện triage thì cứ lưu toàn văn mọi yêu cầu vô thời hạn để huấn luyện AI.”** Không đúng. Bản thân dữ liệu yêu cầu có thể rất nhạy cảm; mục đích mới, thời hạn và biện pháp bảo vệ phải được đánh giá riêng.

## 36. Câu hỏi tự kiểm tra

1. Vì sao câu “đừng dùng dữ liệu của tôi nữa” không đủ để tự tạo một ticket xóa?
2. Một email yêu cầu “gửi dữ liệu, sửa địa chỉ, dừng quảng cáo”. Cần những nhánh nào?
3. Phân biệt **được thông tin** với **truy cập dữ liệu** bằng ví dụ về lịch sử vị trí.
4. Vì sao một yêu cầu sửa điểm có thể kèm nhánh hạn chế xử lý trong lúc xác minh?
5. Rút đồng ý và phản đối xử lý giống và khác nhau ở điểm nào?
6. Vì sao đóng tài khoản và xóa dữ liệu không nên được coi như một thao tác?
7. Một người muốn chuyển dữ liệu cho dịch vụ mới. Cần kiểm tra gì ngoài định dạng file?
8. Một chatbot phân loại “tôi không muốn xóa” thành ERASURE. Đây là lỗi gì và nên ngăn thế nào?
9. Trong trường hợp trẻ em, vì sao cần xác minh tư cách đại diện và quyền của trẻ?
10. Một yêu cầu truy cập chứa thông tin người thứ ba. Tổ chức cần xem xét yếu tố nào?
11. Vì sao một nhãn `classification_status=completed` không chứng minh quyền đã được thực hiện?
12. Bộ phận nào cần tham gia khi người dùng yêu cầu xóa dữ liệu đã đưa sang warehouse và đối tác?
13. Vì sao phải phân biệt thời điểm **nhận yêu cầu** và thời điểm **xác minh người yêu cầu**?
14. Khi một case có bốn sub-request, cách nào để không đóng nhầm case sau khi một nhánh xong?
15. Có thể lấy thời hạn GDPR áp dụng cho mọi nước hay không? Vì sao?
16. Vì sao bộ phân loại LLM không nên tự gửi nội dung khiếu nại nguyên văn ra dịch vụ ngoài khi chưa đánh giá?
17. Nếu người dùng yêu cầu sửa dữ liệu đã dùng tạo điểm AI, cần đánh giá đầu ra nào?
18. Một người nghi bị lộ dữ liệu nhưng đồng thời muốn bản sao hồ sơ. Nên phân loại thế nào?
19. Những nội dung tối thiểu nào cần có trong audit trail để giải trình về việc phân loại và thực thi?
20. Phản hồi một yêu cầu đa quyền cần cho biết những gì để người dùng hiểu kết quả?

**Gợi ý trả lời:**

1. Có thể là phản đối, rút đồng ý, hạn chế, xóa hoặc cài đặt; cần xem dữ liệu, mục đích và ý định.
2. ACCESS/INFORMATION nếu cần, RECTIFICATION, và OBJECTION hoặc CONSENT_WITHDRAWAL/PREFERENCE_CHANGE tùy căn cứ tiếp thị.
3. Được thông tin là hỏi xử lý và bên nhận; truy cập là muốn dữ liệu vị trí cụ thể gắn với mình.
4. Điểm sai có thể tiếp tục gây hậu quả trong thời gian kiểm tra; quyền hạn chế phải được đánh giá theo luật.
5. Cả hai có thể làm ngừng một hoạt động, nhưng điều kiện pháp lý và phạm vi khác nhau.
6. Đóng đăng nhập không giải quyết bản sao, lưu giữ, xóa hoặc mục đích phụ trợ.
7. Quyền áp dụng, loại dữ liệu, xác minh người yêu cầu/đích, an toàn chuyển và dữ liệu người khác.
8. Nhầm phủ định; cần kiểm thử, nhãn sơ bộ, người kiểm tra và cơ chế sửa trước hành động không thể đảo ngược.
9. Tuổi, thẩm quyền đại diện, phạm vi quyền và lợi ích riêng tư của trẻ khác nhau theo luật/bối cảnh.
10. Quyền riêng tư, tính bảo mật và phạm vi thông tin của người thứ ba theo điều kiện áp dụng.
11. Phân loại chỉ là triage; phải đánh giá, thực thi và đối soát.
12. Data engineering, chủ hệ thống, privacy/legal, security khi phù hợp và bên nhận.
13. Các mốc có ý nghĩa vận hành và nghĩa vụ khác nhau tùy pháp luật; không được tự thay đổi cách tính thời hạn.
14. Theo dõi trạng thái từng sub-request và điều kiện đóng case tổng.
15. Không; phải đối chiếu luật, phạm vi, loại quyền và ngoại lệ cụ thể.
16. Nội dung yêu cầu có thể chứa dữ liệu nhạy cảm; đây là hoạt động chia sẻ/xử lý mới cần điều kiện phù hợp.
17. Bảng dẫn xuất, nhãn, điểm dự đoán, quyết định và nơi nhận liên quan.
18. COMPLAINT/INCIDENT_TRIAGE cùng ACCESS; chuyển đúng bộ phận và xác minh trước khi cấp dữ liệu.
19. Case/sub-request, nhãn sơ bộ và kết luận, chủ thể, thời gian, người đánh giá, phạm vi, hành động, ngoại lệ và kết quả kiểm chứng.
20. Kết quả riêng từng quyền, dữ liệu/hệ thống thuộc phạm vi, những phần chưa hoàn tất hoặc không thực hiện, lý do và kênh tiếp theo phù hợp.

## 37. Ghi nhớ

- **Phân loại theo quyền** bắt đầu từ ý định và bối cảnh của cá nhân, **không** chỉ tìm từ khóa như “xóa” hoặc “đồng ý”.
- **Một yêu cầu có thể chứa nhiều quyền và lựa chọn**; nên tách thành sub-request có chủ sở hữu nhưng tổng hợp phản hồi nhất quán.
- **Phân loại sơ bộ không phải kết luận pháp lý**. Phải đối chiếu luật áp dụng, xác minh người yêu cầu và xem điều kiện/ngoại lệ trước khi thực hiện.
- **Đóng tài khoản, xóa, hạn chế, phản đối, rút đồng ý và thay đổi cài đặt** là những việc có thể liên quan nhưng không đồng nhất.
- **Privacy by Design** yêu cầu an toàn ngay tại tiếp nhận, phân quyền hồ sơ, giới hạn dữ liệu, kênh phản hồi an toàn và đối soát bản sao/bên nhận/dữ liệu dẫn xuất.
- **Quyền chỉ được xử lý có thể chứng minh khi công việc thực tế đã được thực hiện và phản hồi đúng phạm vi**, không phải khi ticket được gắn nhãn hoặc chuyển bộ phận.
- Câu hỏi cuối cùng: **“Từ một câu yêu cầu bằng ngôn ngữ đời thường, chúng ta có thể xác định đầy đủ các quyền liên quan, người chịu trách nhiệm, dữ liệu phải xử lý và kết quả có thể giải trình cho cá nhân hay không?”**
