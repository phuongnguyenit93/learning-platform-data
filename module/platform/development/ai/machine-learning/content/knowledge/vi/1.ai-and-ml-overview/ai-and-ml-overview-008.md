# Nhận diện giới hạn dữ liệu, giả định mô hình và điều kiện áp dụng

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt **giới hạn của dữ liệu**, **giả định của phương pháp** và **điều kiện để áp dụng kết quả** vào thực tế.
- Chỉ ra những rủi ro thường gặp khi chuẩn bị dữ liệu cho học máy (machine learning, ML): thiếu đại diện, sai nhãn, rò rỉ thông tin, mất cân bằng lớp và thay đổi phân phối.
- Kiểm tra những giả định chính của một số mô hình học máy cổ điển; chọn cách chia dữ liệu và thước đo đánh giá phù hợp với bài toán.
- Đề xuất phạm vi sử dụng, điều kiện dừng và phương án giám sát trước khi đưa một mô hình vào quy trình ra quyết định.

Trong mạch **Tổng quan AI và ML**, một hệ thống trí tuệ nhân tạo (AI) có thể sử dụng tìm kiếm, suy luận theo quy tắc hoặc học máy để giải quyết vấn đề. Học máy có ích khi cần rút ra mẫu từ dữ liệu, nhưng kết quả chỉ đáng tin trong phạm vi mà dữ liệu, giả định mô hình và quy trình vận hành thực sự hỗ trợ. **Mô hình cho ra dự đoán không có nghĩa là dự đoán đó đã đủ điều kiện để sử dụng.**

## 1. Ba câu hỏi cần tách bạch

Hãy tưởng tượng một nhóm hỗ trợ khách hàng muốn dự báo, ngay khi tiếp nhận yêu cầu, liệu yêu cầu đó có bị xử lý quá hạn 48 giờ hay không. Nhóm dự định sử dụng các yêu cầu đã xử lý trước đây để huấn luyện mô hình phân loại.

| Lớp vấn đề | Câu hỏi cốt lõi | Ví dụ trong dự báo quá hạn |
| --- | --- | --- |
| **Giới hạn dữ liệu** | Dữ liệu có phản ánh đúng đối tượng, thời điểm và hiện tượng cần dự báo không? | Nhật ký chỉ lưu các yêu cầu hoàn tất; các yêu cầu đang tồn đọng có thể bị bỏ sót. |
| **Giả định mô hình** | Phương pháp học nào dựa trên những mối quan hệ hoặc điều kiện nào? Các điều kiện đó có hợp lý không? | Quan hệ giữa số lần liên hệ và nguy cơ quá hạn có thể không tuyến tính; các yêu cầu của cùng một khách hàng có thể phụ thuộc nhau. |
| **Điều kiện áp dụng** | Dự đoán sẽ được dùng ở đâu, khi nào, với mức rủi ro và cơ chế kiểm soát nào? | Cần dự báo trong thời gian ngắn, bằng các trường thông tin có ngay lúc tạo yêu cầu; nhân viên vẫn phải xử lý ngoại lệ. |

Ba lớp này liên quan nhưng không thay thế nhau. Tăng độ phức tạp mô hình không tự sửa được nhãn sai. Một mô hình có điểm kiểm thử cao vẫn có thể không phù hợp nếu cần dữ liệu chỉ xuất hiện **sau** thời điểm phải đưa ra quyết định. Ngược lại, một quy tắc đơn giản có thể hiệu quả hơn ML nếu tiêu chí quyết định đã rõ và ít thay đổi.

### Xác định hợp đồng dự báo trước khi xem thuật toán

Với bất kỳ bài toán ML nào, hãy viết rõ:

1. **Đơn vị dự báo:** một yêu cầu hỗ trợ, một thiết bị, một khách hàng hay một giao dịch?
2. **Đối tượng áp dụng:** tất cả yêu cầu hay chỉ yêu cầu của một loại dịch vụ, khu vực hoặc nhóm khách hàng?
3. **Thời điểm dự báo (`t0`):** lúc nào hệ thống bắt buộc phải có kết quả?
4. **Đầu ra (`y`):** điều gì được xem là đúng/sai hoặc giá trị cần ước lượng?
5. **Cửa sổ kết quả:** quan sát bao lâu sau `t0` mới xác định được nhãn?
6. **Hành động sau dự báo:** gắn cờ, phân bổ nguồn lực, yêu cầu kiểm tra thủ công hay tự động ra quyết định?
7. **Giá của sai lầm:** bỏ sót trường hợp cần xử lý (âm tính giả) và cảnh báo nhầm (dương tính giả) gây thiệt hại gì?

Trong ví dụ xuyên suốt:

- Một hàng dữ liệu tương ứng với **một yêu cầu**.
- `t0` là **thời điểm yêu cầu được tạo**.
- `y = 1` nếu yêu cầu **chưa hoàn thành trong vòng 48 giờ** kể từ `t0`; `y = 0` nếu đã hoàn thành đúng hạn.
- Chỉ được sử dụng thông tin có thể biết tại `t0` như kênh tiếp nhận, nhóm chủ đề và mức ưu tiên ban đầu. Không dùng thời điểm hoàn tất, tổng số lần chuyển bộ phận sau `t0` hoặc thời gian xử lý thực tế làm đầu vào.
- Những yêu cầu mới phát sinh chưa đủ 48 giờ và chưa hoàn thành cần được xử lý đúng theo trạng thái quan sát; không được tùy tiện gán nhãn 0.

Cách mô tả này giúp nhận ra sai lầm ngay từ khâu thiết kế dữ liệu, trước cả khi huấn luyện.

## 2. Nhận diện giới hạn của dữ liệu

Dữ liệu được lưu lại vì mục đích vận hành, kế toán hoặc ghi nhật ký; nó không mặc nhiên là mẫu đại diện cho điều cần học. Cần đánh giá ít nhất các khía cạnh sau.

### 2.1. Phạm vi bao phủ và tính đại diện

**Bao phủ** là việc dữ liệu có xuất hiện đủ nhóm đối tượng, thời kỳ và tình huống hay không. **Tính đại diện** là mức độ phân bố trong dữ liệu phản ánh đúng nhóm đối tượng mà mô hình sẽ phục vụ.

Ví dụ: dữ liệu chỉ gồm yêu cầu trên ứng dụng di động, trong khi hệ thống sau này dự báo cả yêu cầu qua điện thoại. Tập huấn luyện có thể bỏ qua những khó khăn đặc thù của người gọi điện. Hoặc nhật ký chỉ chứa yêu cầu đã đóng: các trường hợp tồn đọng lâu sẽ ít có cơ hội xuất hiện, làm tỷ lệ quá hạn ước lượng bị lệch.

Câu hỏi kiểm tra:

- Dữ liệu đến từ hệ thống, kênh, nhóm người dùng và giai đoạn nào?
- Có nhóm nào bị thiếu hẳn hoặc rất ít mẫu?
- Việc một bản ghi có mặt trong tập dữ liệu có phụ thuộc vào chính kết quả cần dự đoán không?
- Phân bố của tập huấn luyện có giống dữ liệu dự kiến xuất hiện khi vận hành không?

Một tập có nhiều bản ghi vẫn có thể thiếu đại diện; **số lượng lớn không tự bảo đảm chất lượng**.

### 2.2. Độ chính xác đo lường, nhãn và nguồn gốc dữ liệu

Một cột dữ liệu cần có định nghĩa thống nhất: đơn vị, múi giờ, giá trị hợp lệ, cách xử lý giá trị chưa biết và nguồn ghi nhận. Nhãn (label) cũng phải phản ánh đúng sự kiện mà bài toán muốn học.

Trong ví dụ, trường `closed_at` có thể ghi thời điểm nhân viên bấm nút đóng, khác thời điểm khách hàng thực sự nhận được phản hồi. Nếu đội ngũ thay đổi quy trình đóng yêu cầu, cùng một nhãn «quá hạn» có thể mang ý nghĩa khác trước.

Kiểm tra chất lượng nhãn bằng cách lấy mẫu đối chiếu với nhật ký gốc, đọc quy tắc gán nhãn và xác định những trường hợp chưa có kết quả cuối cùng. Với bài toán gán nhãn thủ công, cần xem mức độ nhất quán giữa những người gán nhãn và rà soát các trường hợp bất đồng.

**Nhãn quan sát được không luôn là sự thật tuyệt đối.** Nếu chỉ ghi «khách không phản hồi» thay vì «khách đã hài lòng», mô hình có thể học từ một đại diện không hoàn hảo cho mục tiêu thực tế.

### 2.3. Thiếu dữ liệu và cách thiếu

Giá trị trống không phải lúc nào cũng xuất hiện ngẫu nhiên. Chẳng hạn trường «mức độ khẩn cấp» thường bị bỏ trống ở kênh điện thoại, hoặc một trường chỉ được điền khi yêu cầu đã được chuyển tuyến xử lý cao hơn.

Ba tình huống cần phân biệt ở mức trực giác:

- **Thiếu hoàn toàn ngẫu nhiên:** việc thiếu không liên quan đến những biến đang xét hoặc giá trị bị thiếu.
- **Thiếu có thể giải thích bằng biến đã quan sát:** ví dụ một hệ thống cũ không ghi trường mới, nhưng có thể nhận diện bằng phiên bản hệ thống.
- **Thiếu phụ thuộc vào giá trị khó quan sát:** ví dụ khách hàng có vấn đề nghiêm trọng thường không khai báo đầy đủ mức độ ảnh hưởng.

Điền trung bình, giá trị phổ biến hoặc một nhãn «không rõ» có thể là giải pháp kỹ thuật, nhưng **không chứng minh** rằng dữ liệu sau xử lý hết sai lệch. Tỷ lệ thiếu phải được phân tích theo thời gian và nhóm đối tượng; cách điền giá trị phải được học trên tập huấn luyện rồi áp dụng nhất quán cho tập kiểm thử.

### 2.4. Mất cân bằng lớp và số mẫu hữu ích

Nếu chỉ 2% yêu cầu quá hạn, mô hình đoán «không quá hạn» cho tất cả trường hợp sẽ có độ chính xác (accuracy) 98% nhưng bỏ sót toàn bộ yêu cầu cần cảnh báo.

Khi kiểm tra tính đủ của dữ liệu, hãy xem **số mẫu của từng trường hợp quan trọng**, không chỉ tổng số hàng. Ví dụ, 50.000 bản ghi nhưng chỉ có 20 yêu cầu quá hạn thuộc một nhóm dịch vụ mới sẽ khó hỗ trợ một kết luận đáng tin về nhóm đó.

Các biện pháp như trọng số lớp, lấy mẫu lại hoặc điều chỉnh ngưỡng có thể giúp cải thiện mục tiêu đánh giá. Tuy nhiên, chúng không tự tạo thêm thông tin về một nhóm gần như không xuất hiện.

### 2.5. Rò rỉ thông tin (data leakage)

Rò rỉ xảy ra khi quá trình huấn luyện hoặc đánh giá sử dụng thông tin mà mô hình **sẽ không được biết tại thời điểm dự báo**, hoặc vô tình cho phép dữ liệu từ tập đánh giá ảnh hưởng đến bước xây dựng mô hình.

Ví dụ về rò rỉ:

- Dự báo quá hạn lúc tạo yêu cầu nhưng dùng **thời gian xử lý cuối cùng** làm đặc trưng.
- Chuẩn hóa, điền dữ liệu thiếu hoặc chọn đặc trưng trên **toàn bộ tập dữ liệu**, sau đó mới chia huấn luyện và kiểm thử.
- Các bản ghi gần trùng, hoặc nhiều yêu cầu của cùng một sự cố, nằm đồng thời trong tập huấn luyện và tập kiểm thử, khiến điểm số lạc quan hơn khả năng tổng quát hóa thật.
- Tinh chỉnh mô hình hết lần này đến lần khác trên tập kiểm thử cuối cùng, làm tập đó không còn đóng vai trò kiểm tra độc lập.

Quy tắc quan trọng là: **mỗi đặc trưng phải có thời điểm sẵn có (`available_at`) không muộn hơn `t0`**. Với dữ liệu theo nhóm hoặc theo thời gian, cần chia tập theo đúng cách mô hình sẽ gặp tình huống mới.

### 2.6. Dữ liệu thay đổi theo thời gian (data drift)

Có ít nhất ba kiểu thay đổi cần phân biệt:

| Hiện tượng | Điều gì thay đổi? | Ví dụ |
| --- | --- | --- |
| **Thay đổi phân bố đầu vào** (covariate drift) | Tỷ lệ các loại `X` khác trước | Sau một đợt quảng bá, yêu cầu từ khách hàng mới tăng mạnh. |
| **Thay đổi tỷ lệ nhãn** (label/prior shift) | Tỷ lệ các kết quả `Y` thay đổi | Nhóm hỗ trợ tuyển thêm người, tỷ lệ quá hạn giảm. |
| **Thay đổi quan hệ `X → Y`** (concept drift) | Cùng đầu vào nhưng kết quả không còn như trước | Quy trình xử lý tự động mới khiến một loại yêu cầu được giải quyết nhanh hơn nhiều. |

Không phải mọi thay đổi đều làm mô hình hỏng, nhưng cần kiểm tra ảnh hưởng bằng dữ liệu có nhãn mới khi nhãn đã sẵn có. Chỉ giám sát phân bố đầu vào không đủ để khẳng định chất lượng dự báo còn tốt.

### 2.7. Quyền sử dụng dữ liệu và tác động đến con người

Ngay cả dữ liệu chính xác vẫn có thể không phù hợp để sử dụng. Cần xác định việc thu thập và sử dụng dữ liệu có đáp ứng mục đích, quyền truy cập, thời hạn lưu giữ và các yêu cầu bảo vệ thông tin liên quan hay không. Tránh đưa định danh cá nhân hoặc thông tin nhạy cảm vào mô hình khi không cần thiết; kiểm soát cả dữ liệu huấn luyện, nhật ký dự báo và bản sao dữ liệu.

Nếu kết quả ảnh hưởng đáng kể đến con người, phải xem mô hình có sai lệch có hệ thống giữa các nhóm hay không. Chẳng hạn một kênh liên hệ có nhiều dữ liệu trống hơn có thể nhận nhiều cảnh báo sai hơn. Không kết luận «công bằng» chỉ từ điểm trung bình toàn tập.

### Bảng kiểm tra nhanh dữ liệu

| Tín hiệu cần rà soát | Cách kiểm tra ban đầu | Rủi ro nếu bỏ qua |
| --- | --- | --- |
| Bản ghi trùng lặp hoặc sai khóa | Đếm khóa duy nhất, kiểm tra trùng theo sự kiện | Đếm quá mức một nhóm hoặc làm rò rỉ giữa các tập |
| Thiếu dữ liệu | Tỷ lệ thiếu theo cột, kênh, thời gian | Học từ quy trình ghi nhận thay vì hiện tượng cần dự báo |
| Nhãn chưa đủ thời gian quan sát | So sánh `t0`, hạn 48 giờ và thời điểm trích dữ liệu | Gán sai trường hợp chưa ngã ngũ |
| Phân bố nhóm không đồng đều | Đếm mẫu và nhãn theo nhóm, tháng | Không khái quát được cho nhóm ít dữ liệu |
| Đặc trưng có sau quyết định | Đối chiếu `available_at` với `t0` | Điểm kiểm thử đẹp nhưng không dùng được |
| Dữ liệu thay đổi | So sánh phân bố và chất lượng theo giai đoạn | Hiệu năng giảm khi đưa vào vận hành |
| Khác định nghĩa giữa nguồn | Kiểm tra từ điển dữ liệu, múi giờ, quy tắc tính | Mô hình học những đại lượng không đồng nhất |

Không có một ngưỡng «tỷ lệ thiếu dưới N%» áp dụng cho mọi bài toán. Mức chấp nhận được phụ thuộc vào lý do thiếu, biến quan trọng nào bị ảnh hưởng và thiệt hại khi dự đoán sai.

## 3. Hiểu đúng giả định của mô hình

Một **giả định mô hình** là điều kiện về dữ liệu, cấu trúc quan hệ hoặc cách học mà phương pháp dựa vào để đưa ra kết quả hữu ích. Không phải mọi giả định đều phải đúng tuyệt đối; vấn đề là khi chúng bị vi phạm, kết luận có còn đáng tin trong mục tiêu sử dụng hay không.

### 3.1. Các giả định thường gặp ở nhiều mô hình

**Quan sát và đánh giá tương thích:** dữ liệu dùng để đánh giá cần mô phỏng đủ tốt các trường hợp mô hình sẽ gặp. Chia ngẫu nhiên mọi hàng thường ngầm giả định các hàng có thể hoán đổi cho nhau. Giả định này dễ không phù hợp với dữ liệu theo thời gian, theo người dùng hoặc theo thiết bị.

**Mẫu đủ thông tin:** dữ liệu huấn luyện phải chứa đủ tín hiệu liên quan và số mẫu cho những trường hợp sẽ dự đoán. Nếu không quan sát được nguyên nhân quyết định kết quả, mô hình không thể khôi phục nguyên nhân đó chỉ bằng thay đổi thuật toán.

**Định nghĩa ổn định:** cách tính đặc trưng, nhãn và thời điểm dự báo cần nhất quán giữa huấn luyện và vận hành. Thay đổi quy trình nghiệp vụ có thể làm mô hình dự báo một mục tiêu đã khác.

**Khả năng tổng quát hóa:** mô hình cần học được xu hướng lặp lại, thay vì ghi nhớ trường hợp riêng trong tập huấn luyện. Chênh lệch lớn giữa điểm huấn luyện và điểm trên dữ liệu độc lập là một dấu hiệu cần xem xét, nhưng không phải dấu hiệu duy nhất.

### 3.2. Một số giả định theo phương pháp ML cổ điển

| Phương pháp | Giả định hoặc thiên hướng cần hiểu | Cách kiểm tra/ứng xử |
| --- | --- | --- |
| **Hồi quy tuyến tính** | Kỳ vọng của biến đích được xấp xỉ bằng tổ hợp tuyến tính của đặc trưng; với suy luận thống kê còn cần chú ý các giả định về sai số. | Xem đồ thị phần dư, quan hệ phi tuyến, ngoại lệ; so với mô hình đơn giản khác. |
| **Hồi quy logistic** | Log-odds của xác suất lớp dương có quan hệ tuyến tính với các đặc trưng trong dạng mô hình đã chọn. | Kiểm tra hiệu chỉnh xác suất, quan hệ phi tuyến và tương tác giữa biến; đánh giá trên tập độc lập. |
| **Naive Bayes** | Các đặc trưng được xem là độc lập có điều kiện khi đã biết lớp, theo dạng xác suất của mô hình. | Xem các đặc trưng tương quan mạnh; đối chiếu thực nghiệm với baseline khác. |
| **k-nearest neighbors (k-NN)** | Các điểm «gần» theo thước đo khoảng cách mang thông tin tương tự; thang đo đặc trưng có ý nghĩa. | Chuẩn hóa phù hợp, lựa chọn khoảng cách, xem tác động của chiều dữ liệu và mật độ mẫu. |
| **Cây quyết định / random forest** | Mối quan hệ có thể được học qua các phép chia đặc trưng; cây sâu dễ học cả nhiễu và đặc điểm riêng của dữ liệu. | Khống chế độ phức tạp, đối chiếu train/validation, kiểm tra chất lượng theo nhóm và theo thời gian. |
| **K-means** | Có thể mô tả nhóm bằng các tâm cụm với khoảng cách đã chọn; phù hợp hơn với những nhóm tương đối gọn theo không gian đặc trưng. | Thử cách chuẩn hóa, số cụm, độ ổn định và ý nghĩa nghiệp vụ của cụm. |

Đây là những điểm cần kiểm tra, **không phải bảng xếp hạng mô hình**. Ví dụ cây quyết định không yêu cầu quan hệ tuyến tính, nhưng cũng không giải quyết được dữ liệu thiếu đại diện hay rò rỉ. Random forest có thể chịu nhiễu tốt hơn một cây đơn lẻ trong nhiều trường hợp, song vẫn cần thử trên dữ liệu đại diện.

### 3.3. Dự báo khác giải thích nguyên nhân

Giả sử dữ liệu cho thấy những yêu cầu được chuyển sang đội chuyên gia có nguy cơ quá hạn cao. Có hai cách diễn giải rất khác nhau:

- **Dự báo:** số lần chuyển đội có thể liên quan đến tình trạng khó xử lý.
- **Nhân quả:** chuyển đội làm yêu cầu chậm hơn.

Dữ liệu quan sát chỉ có thể cho thấy mối liên hệ, chưa đủ kết luận câu thứ hai. Có thể chính độ phức tạp của yêu cầu khiến nó vừa bị chuyển đội, vừa giải quyết chậm. Hơn nữa, «số lần chuyển đội» chỉ biết sau `t0` nên còn là đặc trưng rò rỉ nếu dự báo ngay khi tiếp nhận.

Khi mục tiêu là quyết định **can thiệp gì để giảm quá hạn**, phải đánh giá thêm giả định nhân quả hoặc thiết kế thử nghiệm phù hợp. Không dùng độ quan trọng của đặc trưng trong mô hình dự báo như bằng chứng rằng thay đổi đặc trưng đó sẽ thay đổi kết quả.

### 3.4. Khi thiếu cơ sở để dùng ML

Không phải bài toán nào có dữ liệu cũng cần học máy:

- Nếu kết quả được xác định đầy đủ bằng một quy định rõ ràng, hãy cân nhắc **suy luận hoặc quy tắc kiểm tra**.
- Nếu cần tìm tài liệu, hồ sơ, đáp án có sẵn, hãy cân nhắc **tìm kiếm/truy xuất thông tin**.
- Nếu cần dự đoán một kết quả chưa biết từ những mẫu trong quá khứ và có dữ liệu kiểm chứng phù hợp, **ML** có thể là ứng viên.
- Nếu thiếu nhãn đáng tin, ít mẫu ở tình huống quan trọng hoặc chi phí sai lớn, có thể cần thu thập thêm dữ liệu, giới hạn phạm vi hoặc đưa con người vào vòng xử lý trước khi tự động hóa.

Lựa chọn giữa tìm kiếm, suy luận và học máy là một phần của việc chuyển bài toán thực tế thành bài toán kỹ thuật đúng bản chất.

## 4. Đánh giá mô hình theo điều kiện sử dụng

### 4.1. Chia dữ liệu theo cách mô hình sẽ gặp tương lai

Tập dữ liệu thường được tách thành:

- **Train:** ước lượng tham số và học các bước tiền xử lý.
- **Validation:** lựa chọn đặc trưng, siêu tham số và ngưỡng ra quyết định.
- **Test:** kiểm tra độc lập sau khi đã chốt phương pháp.

Với dự báo yêu cầu hỗ trợ trong tương lai, một cách kiểm tra sát vận hành là huấn luyện trên các tháng trước, hiệu chỉnh trên tháng kế tiếp và đánh giá cuối cùng trên tháng sau đó. Ví dụ cùng một năm: train tháng 1–8, validation tháng 9, test tháng 10. Với mục tiêu cần quan sát 48 giờ, chỉ đưa bản ghi vào đánh giá khi đã xác định được kết quả theo đúng cửa sổ nhãn; kiểm soát bản ghi nằm sát ranh giới nếu chúng có thể chia sẻ thông tin hoặc sự kiện.

Nếu nhiều hàng thuộc cùng một khách hàng, dự án, thiết bị hoặc sự cố, cần cân nhắc tách **theo nhóm** để tránh kiểm thử bằng các trường hợp gần giống những gì đã học. Chia theo thời gian và chia theo nhóm giải quyết các rủi ro khác nhau; có thể cần phối hợp tùy tình huống vận hành.

Mọi bước học từ dữ liệu như điền thiếu, chuẩn hóa, chọn biến và cân bằng lớp phải được *fit* trên tập train trong từng vòng đánh giá. Dùng đúng quy trình đó để *transform* validation và test. Không chọn mô hình bằng kết quả của tập test cuối cùng.

### 4.2. Chọn thước đo dựa trên loại sai lầm

Giả sử tập test có **1.000 yêu cầu**, trong đó **200 yêu cầu thực tế quá hạn**. Tại một ngưỡng cảnh báo đã chọn, mô hình tạo ra bảng sau:

| | Thực tế quá hạn | Thực tế đúng hạn |
| --- | ---: | ---: |
| **Dự báo quá hạn** | 140 (TP) | 120 (FP) |
| **Dự báo đúng hạn** | 60 (FN) | 680 (TN) |

Từ bảng này:

- **Accuracy** = (140 + 680) / 1.000 = **82%**.
- **Precision** của cảnh báo quá hạn = 140 / (140 + 120) ≈ **53,8%**. Trong những cảnh báo, gần một nửa là cảnh báo nhầm.
- **Recall** của nhóm quá hạn = 140 / (140 + 60) = **70%**. Mô hình bỏ sót 60/200 yêu cầu quá hạn.
- **Specificity** = 680 / (680 + 120) = **85%**.

Một bộ dự báo đơn giản luôn trả «đúng hạn» cũng đạt **80% accuracy** trên tập này, nhưng có recall bằng 0 cho lớp quá hạn. Vì vậy, chỉ nhìn accuracy 82% sẽ bỏ qua câu hỏi quan trọng: **nhóm hỗ trợ có đủ khả năng xử lý 260 cảnh báo để phát hiện 140 trường hợp quá hạn hay không?**

Nếu bỏ sót gây hậu quả nghiêm trọng, có thể tăng recall bằng cách giảm ngưỡng cảnh báo; đổi lại thường xuất hiện nhiều cảnh báo nhầm. Nếu năng lực xử lý cảnh báo có hạn, cần chú ý precision, số lượng cảnh báo mỗi ngày và lợi ích thực tế của từng hành động.

Với **hồi quy**, xem lỗi theo đơn vị có ý nghĩa nghiệp vụ (như MAE tính bằng giờ hoặc tiền) và phân bố sai số; với **phân cụm**, xem sự ổn định, tính phân biệt và giá trị sử dụng của các nhóm. Không áp dụng cùng một điểm số cho mọi loại bài toán.

### 4.3. Kiểm tra chất lượng theo nhóm, thời gian và ngưỡng

Điểm trung bình toàn tập có thể che giấu thất bại ở một nhóm nhỏ. Cần xem thêm:

- Kết quả theo kênh, loại yêu cầu, vùng hoạt động, thiết bị hoặc nhóm người dùng liên quan.
- Kết quả theo từng tháng hoặc theo thay đổi quy trình.
- Số lượng mẫu và khoảng không chắc chắn: kết quả của nhóm có 12 mẫu kém ổn định hơn nhiều so với nhóm có 1.200 mẫu.
- Mức độ **hiệu chỉnh xác suất** (calibration): trong những trường hợp dự báo gần 70%, tỷ lệ xảy ra thực tế có xấp xỉ 70% không?
- Các trường hợp đầu vào mới, thiếu thông tin hoặc khác xa dữ liệu train (**ngoài phân phối**, out-of-distribution). Cần cơ chế từ chối dự báo tự động hoặc chuyển kiểm tra thủ công khi thiếu căn cứ.

Các chỉ số đo trên tập test hữu hạn là **ước lượng**, không phải bảo đảm tương lai. Với sự kiện hiếm, các chỉ số có thể dao động lớn; nên báo cáo số mẫu, phân tích sai số và khi cần, khoảng tin cậy bằng phương pháp phù hợp.

### 4.4. Đối chiếu với cách làm hiện tại

Mỗi mô hình cần một **baseline** đủ rõ: luôn dự đoán lớp phổ biến, áp dụng quy tắc nghiệp vụ hiện có, hoặc dùng mô hình đơn giản. So sánh trên cùng tập đánh giá và cùng định nghĩa mục tiêu.

Một mô hình phức tạp chỉ xứng đáng triển khai nếu cải thiện có ý nghĩa so với baseline trong điều kiện thực tế, xét cả chi phí vận hành, khả năng giải thích, thời gian phản hồi và rủi ro sai lầm.

## 5. Điều kiện áp dụng: khi nào có thể dùng kết quả?

Để đi từ bản thử nghiệm sang sử dụng, có thể đặt một «hợp đồng áp dụng» gồm bốn nhóm điều kiện.

| Nhóm điều kiện | Cần xác nhận | Cách ứng xử nếu không đạt |
| --- | --- | --- |
| **Dữ liệu** | Có quyền sử dụng; có đủ thông tin tại `t0`; định nghĩa và phạm vi bao phủ phù hợp; nhãn đủ tin cậy. | Bổ sung thu thập, sửa quy tắc nhãn hoặc thu hẹp phạm vi. |
| **Chất lượng mô hình** | Vượt baseline trên dữ liệu độc lập; sai số phù hợp năng lực và mức chịu rủi ro; nhóm quan trọng không suy giảm không chấp nhận được. | Giữ quy tắc cũ, thử mô hình khác hoặc đổi cách dùng kết quả. |
| **Vận hành** | Có đường cấp dữ liệu, thời gian phản hồi, quản lý phiên bản, giám sát, người chịu trách nhiệm và cơ chế xử lý lỗi. | Chạy quan sát thử (shadow mode), hoàn thiện hệ thống trước khi dùng để quyết định. |
| **Giới hạn sử dụng** | Xác định rõ đối tượng, giai đoạn, ngoại lệ, người giám sát và hành động được phép. | Chuyển trường hợp không đủ điều kiện sang xử lý thủ công. |

Ví dụ, một nhóm chỉ nên dùng cảnh báo quá hạn để **ưu tiên xem xét** nếu đã xác nhận nhân viên có thể xử lý số lượng cảnh báo, biết cách sửa kết quả sai và không bỏ qua các yêu cầu bị mô hình đánh giá thấp. Tự động từ chối phục vụ dựa trên cùng một dự báo sẽ là hành động khác, cần mức chứng cứ và kiểm soát cao hơn nhiều.

### Giám sát sau khi áp dụng

Mô hình cần được kiểm tra trong bối cảnh dữ liệu thật:

1. **Chất lượng đầu vào:** tỷ lệ thiếu, lỗi schema, giá trị bất thường, tỷ lệ dữ liệu ngoài phạm vi hỗ trợ.
2. **Thay đổi phân bố:** theo dõi nguồn, nhóm đối tượng và tần suất của các đặc trưng quan trọng.
3. **Hiệu năng khi nhãn đến:** so sánh dự báo với kết quả thực tế, theo thời gian và phân nhóm.
4. **Tác động vận hành:** số cảnh báo, thời gian xử lý, cảnh báo nhầm, trường hợp bị bỏ sót, phản hồi người sử dụng.
5. **Cơ chế ứng phó:** xác định người theo dõi, điều kiện quay về baseline, lúc nào phải rà soát dữ liệu/huấn luyện lại và cách lưu vết phiên bản.

**Phát hiện drift chưa đủ để tự động kết luận cần huấn luyện lại.** Cần điều tra thay đổi từ dữ liệu, quy trình và mục tiêu nghiệp vụ. Huấn luyện lại với nhãn sai hoặc quy trình mới chưa được hiểu có thể khiến vấn đề nghiêm trọng hơn.

## 6. Quy trình thực hành: từ câu hỏi đến quyết định

Sơ đồ sau thể hiện thứ tự kiểm tra hợp lý trước khi lựa chọn mô hình hoặc triển khai:

```mermaid
flowchart TD
    A["Xác định quyết định và thời điểm t0"] --> B{"Có quy tắc hay kết quả sẵn có?"}
    B -- "Có" --> C["Đánh giá suy luận / tìm kiếm / baseline"]
    B -- "Chưa đủ" --> D["Định nghĩa đối tượng, nhãn, đặc trưng"]
    C --> E["So sánh giải pháp theo hiệu quả thực tế"]
    D --> F{"Dữ liệu có đại diện, hợp lệ và không rò rỉ?"}
    F -- "Không" --> G["Thu thập, sửa dữ liệu hoặc thu hẹp phạm vi"]
    F -- "Có" --> H["Chọn mô hình phù hợp và giả định cần kiểm tra"]
    H --> I["Chia dữ liệu theo thời gian / nhóm, đánh giá độc lập"]
    I --> E
    E --> J{"Đạt mức rủi ro và điều kiện vận hành?"}
    J -- "Chưa" --> K["Tiếp tục thử nghiệm hoặc giữ baseline"]
    J -- "Có" --> L["Áp dụng giới hạn, giám sát, có đường quay lui"]
```

Trong thực hành, các bước có thể lặp lại khi phát hiện một giả định sai. Điều quan trọng là ghi lại vì sao chọn cách giải quyết, dữ liệu nào chứng minh được điều gì và những tình huống nào vẫn chưa có bằng chứng đủ mạnh.

### Minh họa quyết định có điều kiện

Tiếp tục ví dụ cảnh báo yêu cầu quá hạn. Giả sử nhóm thử nghiệm đạt các kết quả trong bảng confusion matrix ở phần 4 và xác định cần xử lý 260 cảnh báo để phát hiện 140 trường hợp quá hạn trong 1.000 yêu cầu kiểm thử. Đây **chưa phải kết luận nên triển khai**.

Nhóm cần trả lời thêm:

- 260 cảnh báo trên 1.000 yêu cầu có tương ứng với năng lực xử lý theo ngày không?
- Với 60 yêu cầu quá hạn bị bỏ sót, phương án ứng cứu khác là gì?
- Mô hình có còn đạt kết quả tương tự với yêu cầu qua điện thoại, dịp cao điểm và nhóm ít mẫu?
- Khi một đặc trưng không đến kịp `t0`, hệ thống sẽ xử lý thế nào?
- Quy trình chuyển cảnh báo cho nhân viên có thực sự giảm thời gian quá hạn so với cách hiện tại không?

Nếu chưa trả lời được, lựa chọn hợp lý là **dùng thử để quan sát, thu thập thêm bằng chứng hoặc giới hạn phạm vi**. Các giá trị mục tiêu về precision, recall, số cảnh báo và thời gian phản hồi phải được chốt từ nhu cầu vận hành; không có ngưỡng chuẩn dùng chung cho mọi tổ chức.

## 7. Mẫu ghi nhận giới hạn và giả định cho một dự án ML

Khi đề xuất một mô hình, nhóm thực hiện có thể dùng mẫu ngắn sau để lưu thông tin phục vụ phản biện:

| Mục cần ghi | Nội dung minh họa |
| --- | --- |
| **Quyết định cần hỗ trợ** | Ưu tiên xem xét yêu cầu có nguy cơ quá hạn trong 48 giờ. |
| **Đối tượng và thời điểm** | Mỗi yêu cầu hỗ trợ tại lúc vừa được tạo (`t0`). |
| **Nhãn và quy tắc xác định** | `y = 1` nếu chưa hoàn thành sau 48 giờ; chờ đủ cửa sổ để gán nhãn. |
| **Nguồn và thời kỳ dữ liệu** | Nhật ký tiếp nhận và xử lý; ghi rõ phiên bản, thời gian trích xuất. |
| **Giới hạn dữ liệu đã biết** | Thiếu một phần kênh điện thoại, nhóm dịch vụ mới ít trường hợp quá hạn. |
| **Giả định cần thử** | Quy trình tương lai tương tự giai đoạn kiểm chứng; tín hiệu tại `t0` đủ hữu ích. |
| **Thiết kế đánh giá** | Chia theo thời gian, kiểm soát nhóm trùng, giữ test độc lập, đối chiếu baseline. |
| **Thước đo và chi phí sai** | Recall nhóm quá hạn, precision cảnh báo, số cảnh báo/ngày, chi phí bỏ sót. |
| **Phạm vi và ngoại lệ** | Chỉ áp dụng cho kênh đã kiểm chứng; thiếu đặc trưng quan trọng thì chuyển thủ công. |
| **Theo dõi và trách nhiệm** | Chủ quy trình giám sát chất lượng sau khi nhãn có; có ngưỡng xem xét và quay lui. |

Những nội dung minh họa phải được thay bằng dữ liệu kiểm chứng thực tế trước khi ra quyết định.

## 8. Tự kiểm tra cách hiểu

**Tình huống A:** Một mô hình có accuracy 99% vì 99% giao dịch là bình thường. Có thể kết luận mô hình phát hiện bất thường tốt không?

**Gợi ý đối chiếu:** Không. Cần xem số bất thường được phát hiện (recall), tỷ lệ cảnh báo đúng (precision), số cảnh báo nhầm, chi phí bỏ sót và phân bố mẫu bất thường. Baseline luôn dự báo «bình thường» đã có accuracy 99%.

**Tình huống B:** Mô hình dự báo thời gian giao hàng dùng trường «thời điểm giao thành công» và đạt điểm kiểm thử gần như hoàn hảo. Đây là dấu hiệu gì?

**Gợi ý đối chiếu:** Nhiều khả năng là rò rỉ thông tin: thời điểm giao thành công chỉ có sau khi đơn hàng đã được giao. Phải xác định thời điểm dự báo, loại đặc trưng không sẵn có và đánh giá lại trên dữ liệu độc lập.

**Tình huống C:** Một mô hình hoạt động tốt với khách hàng hiện tại nhưng được đề xuất dùng ngay cho thị trường mới. Giới hạn nào quan trọng nhất?

**Gợi ý đối chiếu:** Tập dữ liệu có thể không đại diện cho thị trường mới; phân bố đặc trưng, nhãn và quan hệ giữa chúng có thể thay đổi. Cần xác định nhóm nào nằm ngoài phạm vi đã kiểm chứng, thu thập dữ liệu phù hợp, đánh giá riêng và cân nhắc áp dụng có kiểm soát.

**Tình huống D:** Mô hình dự báo rằng khách hàng được gọi điện chăm sóc thường ít hủy dịch vụ hơn. Có thể lập tức kết luận gọi điện sẽ làm giảm hủy dịch vụ không?

**Gợi ý đối chiếu:** Chưa thể. Người được gọi có thể được chọn theo tiêu chí khác, tạo ra sai lệch lựa chọn hoặc yếu tố gây nhiễu. Cần thiết kế đánh giá tác động phù hợp để bàn về quan hệ nhân quả.

## Ghi nhớ

Một kết quả ML đáng sử dụng cần trả lời đồng thời ba câu hỏi: **dữ liệu có mô tả đúng thế giới cần dự báo không; giả định của mô hình có hợp lý không; và điều kiện thực tế có cho phép dùng kết quả với rủi ro chấp nhận được không?**

Hãy bắt đầu từ quyết định nghiệp vụ và thời điểm có thể biết thông tin, nhận diện rò rỉ và thiếu đại diện, thử những giả định quan trọng, đánh giá bằng dữ liệu độc lập và thước đo phản ánh chi phí sai. Sau đó mới xác định phạm vi, trách nhiệm giám sát và cơ chế xử lý ngoại lệ. Đây là nền tảng để so sánh và ứng dụng các mô hình học máy cổ điển một cách có căn cứ.

