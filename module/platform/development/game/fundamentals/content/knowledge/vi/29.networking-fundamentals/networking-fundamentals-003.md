# Khái niệm kết nối, gói tin, độ trễ, jitter và mất gói

> **Trọng tâm:** Phân biệt kết nối, đơn vị dữ liệu, độ trễ, biến thiên độ trễ và dữ liệu chưa quan sát thấy qua một nguyên mẫu luống cây ảo chạy hoàn toàn trong bộ nhớ. **Nguyên lý cốt lõi:** Chỉ kết luận theo đúng điểm đo, đồng hồ, cửa sổ theo dõi và mẫu số đã công bố; việc một ảnh chụp đã tới khác với việc gameplay nên áp dụng nó. Khi thiếu bằng chứng ghi nhận hoặc quan hệ đồng hồ, báo chưa biết thay vì dựng một con số chắc chắn.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt phiên chơi, kết nối vận chuyển và thông điệp ứng dụng mà không đồng nhất chúng với một địa chỉ hoặc một người chơi.
- Giải thích vì sao một lần gọi gửi không tương ứng chắc chắn với một lần nhận hoặc một lần cập nhật luật chơi.
- Tính độ trễ một chiều khi có đồng hồ tham chiếu thích hợp; tính thời gian khứ hồi trên cùng một đồng hồ và nêu được điều chưa biết.
- Mô tả biến thiên độ trễ bằng một công thức, đơn vị và quy tắc chọn cặp cụ thể thay vì chỉ ghi một nhãn “jitter”.
- Tách tới đúng hạn, tới muộn trong cửa sổ, chưa quan sát thấy trong cửa sổ, và dữ liệu chưa đủ thời gian theo dõi.
- Đọc nhật ký có đảo thứ tự mà không làm lùi một ảnh chụp trạng thái; giữ số liệu truyền nhận độc lập với quyết định áp dụng ảnh chụp.

## 1. Bối cảnh và kiến thức chuẩn bị

Một thanh nước trong trò chơi nhảy lùi không nhất thiết có nghĩa là máy chủ đã trừ nước sai. Có thể hai bản cập nhật đi qua đường truyền với thời gian khác nhau, bản mới tới trước rồi bản cũ tới sau. Ngược lại, thanh nước đứng yên cũng chưa chứng minh đường truyền đã làm mất gói: tác vụ gửi có thể chưa chạy, bộ nhận chưa đọc hàng đợi, hoặc công cụ ghi nhận đã bỏ sót dữ liệu.

Bài học xây dựng cách phân biệt những tình huống đó trước khi lựa chọn kỹ thuật đồng bộ. Ví dụ xuyên suốt là hai máy trao đổi **ảnh chụp đầy đủ mức nước của một luống cây ảo**. Toàn bộ chương trình thực hành chạy trong bộ nhớ, trên một đồng hồ mô phỏng chung, không kết nối tới máy thật.

Điểm cần giữ xuyên suốt là phân biệt ba câu hỏi:

1. Dữ liệu đã đi tới điểm quan sát nào?
2. Nó có tới trong khoảng thời gian đã công bố không?
3. Trạng thái trò chơi có nên áp dụng dữ liệu đó nữa không?

Ba câu trả lời có thể khác nhau mà không mâu thuẫn.

Cần biết biến, mảng, hàm, bảng tra cứu, phép sắp xếp và cập nhật trạng thái. Chương trình dùng JavaScript với Node.js, không cần thư viện ngoài. Chưa cần viết socket, tự xây giao thức tin cậy, nội suy, dự đoán hay bù trễ.

Các giá trị 50, 100, 150 và 400 ms dưới đây là **tham số của bài thực hành**, không phải tiêu chuẩn chất lượng cho mọi trò chơi hoặc mọi đường truyền.

## 2. “Đang kết nối” thực sự nói điều gì?

### 2.1. Ba lớp trạng thái nên đặt tên riêng

| Lớp | Câu hỏi mà lớp đó trả lời | Ví dụ trong nhà kính |
|---|---|---|
| Vận chuyển | Hai đầu còn trao đổi dữ liệu theo cơ chế đã chọn không? | Kênh đã mở, đang đóng, hoặc chưa có dữ liệu mới |
| Phiên ứng dụng | Dữ liệu đang thuộc lần tham gia nào? | Phiên garden-A, lần vào màn hiện tại |
| Gameplay | Luật nào đã được xác nhận và đang có hiệu lực? | Luống cây đang có 80 đơn vị nước |

Một kênh vận chuyển vẫn mở không đảm bảo màn chơi đã tải xong. Một lần tham gia được chấp nhận không đảm bảo mọi tác vụ mà người chơi vừa yêu cầu đều hợp lệ. Một thao tác đã được xử lý không đảm bảo hình ảnh phản hồi đã được dựng lên màn hình.

Đây là cách chia trách nhiệm của nguyên mẫu, không phải yêu cầu rằng mọi engine phải có đúng ba đối tượng với những tên này. Khi đọc tài liệu engine, hãy ánh xạ từng callback vào lớp tương ứng.

### 2.2. Kết nối không phải một sợi dây riêng không có hàng đợi

Có thể hình dung đường đi như một chuỗi nơi dữ liệu chờ và được chuyển tiếp:

- Trò chơi tạo thông điệp.
- Mã ứng dụng xếp việc gửi.
- Lớp vận chuyển và hệ điều hành xử lý.
- Những thiết bị trung gian chuyển dữ liệu.
- Hệ điều hành phía nhận nhận và xếp hàng.
- Mã trò chơi lấy dữ liệu ra, kiểm tra rồi cập nhật mô phỏng.
- Lớp trình bày dùng trạng thái đó trong một khung hình sau.

Một đèn báo “Connected” thường chỉ thể hiện trạng thái do thư viện hoặc ứng dụng định nghĩa. Nó không phải phép đo trực tiếp độ trễ của tất cả các bước trên. Khi đứng trước một lỗi, câu hỏi có ích hơn là: **“Connected ở lớp nào, được xác nhận lần cuối bởi sự kiện nào?”**

Đối với TCP, tài liệu mô tả dịch vụ luồng byte tin cậy, đúng thứ tự, có trạng thái kết nối; bản thân trạng thái kết nối không phải một phép kiểm tra tức thời rằng ứng dụng bên kia còn đáp ứng. Đối với UDP, cơ chế tối thiểu không tự bảo đảm giao tới và loại trùng. Cần đọc hợp đồng của lớp mà engine thực sự cung cấp, vì thư viện có thể bổ sung cơ chế phía trên UDP. [TCP, RFC 9293, mục 2.2](https://www.rfc-editor.org/rfc/rfc9293.html#section-2.2), [UDP, RFC 768](https://www.rfc-editor.org/rfc/rfc768.html).

### 2.3. Phiên cũ phải được nhận diện, không “sống lại” bởi callback trễ

Giả sử người chơi rời màn rồi vào lại. Cả hai lần đều bắt đầu số thứ tự từ 1. Nếu chỉ giữ seq = 7, ứng dụng không biết đó là gói thứ 7 của lần nào.

Trong ví dụ:

- epoch là tên một lần chạy của mô hình.
- seq tăng trong lần chạy ấy.
- Cặp (epoch, seq) xác định một bản phát ra của mô hình.
- Số thứ tự được giới hạn; mô hình không cài đặt phép so sánh số thứ tự vòng qua giá trị cực đại.

Trình đo từ chối gộp hai epoch. Đây là kiểm tra ngữ cảnh dữ liệu, **không phải xác thực danh tính hay bảo vệ giao thức**. Khi tích hợp thật, thư viện còn có trách nhiệm định danh peer, xác thực khi cần và bảo vệ thông điệp theo thiết kế sản phẩm. Không thể biến một chuỗi do bên gửi tự khai thành bằng chứng người gửi là ai.

## 3. Thông điệp, gói và lần đọc dữ liệu không phải một thứ

### 3.1. Đặt ranh giới trước khi đếm

Một **thông điệp ứng dụng** có ý nghĩa với trò chơi, chẳng hạn “đây là mức nước đầy đủ ở revision 8”, “yêu cầu dùng bình tưới” hoặc “đã xác nhận hoàn tất việc chăm cây”.

Một **đơn vị vận chuyển hoặc đơn vị trên đường truyền** thuộc lớp thấp hơn. Ở những lớp khác nhau có thể gặp datagram, segment, packet hoặc frame. Không nên dùng chúng như các từ có cùng ranh giới tuyệt đối.

Ví dụ, ứng dụng gọi gửi hai đoạn byte. Bên nhận luồng có thể đọc được một phần thông điệp đầu, cả hai thông điệp cùng lúc, hoặc nhiều phần nhỏ. Vì vậy ứng dụng trên luồng phải có cách xác định biên thông điệp phù hợp. Còn nếu API cung cấp thông điệp/datagram thì cần biết giới hạn kích thước và hành vi khi không thể nhận trọn một đơn vị.

Không cần học cấu trúc header để hiểu nguyên tắc: **đếm cùng một loại đơn vị ở cả tử số và mẫu số**. “Đã gửi 8 cập nhật” không thể đem chia cho “nhận 11 callback” rồi gọi đó là tỷ lệ nhận gói.

### 3.2. Ảnh chụp đầy đủ khác với một lệnh có hiệu lực một lần

Bản cập nhật trong bài có trường water là **giá trị đầy đủ**. Nếu nhận water = 80, phía nhận không cộng 80 vào số hiện có.

Điều đó cho phép chính sách đơn giản:

- Cùng epoch, seq mới hơn: thay ảnh chụp.
- seq cũ hơn hoặc bằng: không làm lùi ảnh chụp.
- Vẫn ghi nhận rằng bản cũ đã tới để tính số liệu giao nhận.

Chính sách này không dùng nguyên xi cho lệnh “thêm một vật phẩm”, “tiêu một phần tài nguyên” hoặc “xác nhận hoàn thành nhiệm vụ”. Lệnh và sự kiện có hiệu lực một lần cần hợp đồng riêng về quyền quyết định, định danh, lặp lại và kết quả. Bỏ lệnh cũ chỉ vì đã thấy một lệnh có số lớn hơn có thể làm mất một việc hợp lệ.

Một quy tắc áp dụng ảnh chụp không thay thế độ tin cậy của vận chuyển, cũng không tự giải quyết mọi bài toán đồng bộ.

### 3.3. Mất một đơn vị khác với mất ý nghĩa cuối cùng

Một bản mức nước cũ không tới, nhưng bản mức nước đầy đủ mới hơn vẫn tới: hình ảnh hiện tại có thể tiếp tục cập nhật. Ngược lại, chỉ cần một sự kiện quan trọng không có cơ chế xác nhận thích hợp, trạng thái có thể không hoàn tất dù phần lớn dữ liệu khác tới bình thường.

Bởi vậy tỷ lệ gói không tới là bằng chứng kỹ thuật, không phải thước đo trực tiếp “bao nhiêu phần trăm hành động người chơi bị mất”. Muốn trả lời câu hỏi thứ hai phải đo ở biên gameplay đã xác định.

## 4. Độ trễ: đo từ đâu tới đâu?

### 4.1. Độ trễ một chiều

Với một đồng hồ tham chiếu chung trong mô hình:

**Dᵢ = thời điểm tới của gói i − thời điểm phát của gói i.**

Đơn vị ở bài này là ms. Nếu một bản phát ở 200 ms và tới ở 320 ms thì độ trễ mô hình bằng 120 ms.

Trong hệ thống thật, hai timestamp từ hai máy không tự nhiên ở cùng một trục thời gian. Cần biết quan hệ giữa các đồng hồ và sai số của điểm đặt timestamp. Định nghĩa IPPM cho độ trễ một chiều phân biệt những vấn đề đo này; tên chỉ số không đủ để bỏ qua chúng. [One-way delay, RFC 7679](https://datatracker.ietf.org/doc/html/rfc7679).

Một phép tính trả về giá trị âm không có nghĩa dữ liệu đã đi ngược thời gian. Trong phép đo thực, đó có thể là lỗi đồng hồ, đổi đơn vị, ghép nhầm bản phát/nhận hoặc sai điểm quan sát. Cách sửa không phải tự động ép mọi giá trị âm về 0: làm vậy che mất bằng chứng lỗi đo.

### 4.2. Độ trễ khứ hồi và phép đo “ping” của ứng dụng

Đặt c0 là lúc máy A ghi nhận bắt đầu yêu cầu, c3 là lúc A ghi nhận phản hồi tương ứng. Cả hai lấy từ cùng đồng hồ đơn điệu của A. Thời gian vòng theo hợp đồng ấy là c3 − c0. Nếu bắt đầu tại 100 ms và nhận lại tại 170 ms thì thời gian vòng ứng dụng là 70 ms.

Nó có thể bao gồm thời gian bên B chờ và xử lý trước khi trả lời. Nếu biết khoảng xử lý bên B là 20 ms, cùng tốc độ đơn vị đồng hồ đủ tin cậy, phần dư là 50 ms. **Phần dư vẫn là tổng hai chiều**, không chứng minh mỗi chiều 25 ms. Một chiều 10 ms và chiều kia 40 ms cũng tạo phần dư đó.

Phải công bố đây là timestamp ứng dụng hay điểm đo sát vận chuyển. Con số phản hồi ở mức ứng dụng không nên được gắn nhãn như phép đo wire-time khi chưa có bằng chứng. [Round-trip delay, RFC 2681](https://datatracker.ietf.org/doc/html/rfc2681).

### 4.3. Băng thông không phải độ trễ

Băng thông hoặc tốc độ truyền tối đa có đơn vị bit/s; thời gian có đơn vị s hoặc ms. Câu “mạng 100 ms/s” không xác định một trong hai khái niệm.

Trong phép tính lý tưởng chỉ có khâu đưa bit lên một liên kết:

- 1.200 byte tương đương 9.600 bit.
- Ở tốc độ 1.000.000 bit/s, riêng thời gian đưa số bit đó lên liên kết là 9,6 ms.

Đây là phép tính đơn vị, chưa gồm header, hàng đợi, lan truyền, xử lý, mã hóa hoặc các liên kết khác. Không thể suy từ đó rằng gói thực tế có độ trễ đầu-cuối 9,6 ms.

Ngược lại, đường truyền có khả năng chuyển nhiều dữ liệu mỗi giây vẫn có thể phản hồi chậm. Tăng kích thước dữ liệu hoặc lượng gửi khi hàng đợi đã tích lại không phải cách tổng quát để làm phản hồi nhanh hơn.

### 4.4. Độ trễ cảm nhận còn có những khoảng chờ khác

Giả sử một ca mô hình có lấy input 10 ms, chờ mô phỏng 20 ms, giao dữ liệu 40 ms, rồi chờ trình bày 16 ms. Tổng bốn giá trị cụ thể là 86 ms.

Không nên cộng trực tiếp p95 của từng khâu rồi gọi đó là p95 của toàn đường đi: phân phối của tổng phụ thuộc cách các mẫu khớp nhau và mối liên hệ giữa các khâu.

Muốn đo end-to-end, hãy ghi cùng dấu vết nhân quả từ yêu cầu tới phản hồi đã xác nhận, với điểm bắt đầu/kết thúc rõ. Bài này chỉ mô phỏng khâu phát–tới và áp dụng ảnh chụp, không đo thời gian từ ngón tay tới photon.

## 5. Jitter: biến thiên nào, theo những cặp nào?

### 5.1. Cùng độ trễ trung bình, nhịp nhận vẫn khác

Hai chuỗi độ trễ mô hình:

- A: 30, 30, 30, 30 ms.
- B: 10, 50, 10, 50 ms.

Cả hai có trung bình 30 ms. Nhưng nếu nguồn phát đều thì lịch tới của B biến động hơn. Hình ảnh dùng dữ liệu ngay có thể cập nhật theo nhịp không đều, dù “độ trễ trung bình” không đổi.

Từ “jitter” có nhiều cách dùng. RFC 3393 tham số hóa phép chọn cặp để đo chênh lệch độ trễ; RFC 5481 thảo luận phạm vi áp dụng của các thước đo biến thiên. Vì thế biểu đồ nên mang tên công thức cụ thể, không chỉ nhãn “jitter”. [RFC 3393](https://www.rfc-editor.org/rfc/rfc3393.html), [RFC 5481](https://datatracker.ietf.org/doc/html/rfc5481).

### 5.2. Chỉ số học tập sử dụng trong mã

Bài chọn một quy tắc dễ kiểm tra bằng tay:

1. Chỉ lấy gói thuộc cohort đã đủ thời gian theo dõi.
2. Chỉ lấy gói được quan sát trong cửa sổ của chính nó.
3. Ghép hai gói có **số thứ tự nguồn liên tiếp** i và i+1.
4. Nếu thiếu một gói thì không “bắc cầu” qua khoảng trống.
5. Tính chênh lệch có dấu Dᵢ₊₁ − Dᵢ.
6. Lấy trung bình trị tuyệt đối của các chênh lệch hợp lệ.

Tên trường là meanAbsAdjacentChangeMs. Đây là chỉ số học tập theo chính sách trên, **không được gọi là bản cài đầy đủ RFC 3393 hoặc chỉ số jitter của engine/RTP**.

Với 10, 50, 10, 50, các chênh lệch là +40, −40, +40; trung bình trị tuyệt đối là 40 ms. Trung bình có dấu lại bằng khoảng 13,333 ms và trả lời câu hỏi khác. Không dùng dấu âm để kết luận phép đo hỏng: chênh lệch âm chỉ nói gói sau có độ trễ nhỏ hơn gói trước.

### 5.3. Khoảng tới không đồng nghĩa biến thiên đường truyền

Đặt thời điểm phát là Sᵢ, thời điểm tới là Rᵢ, độ trễ là Dᵢ. Khi timestamp có quan hệ đồng hồ thích hợp:

**Rᵢ₊₁ − Rᵢ = (Sᵢ₊₁ − Sᵢ) + (Dᵢ₊₁ − Dᵢ).**

Nếu nguồn ngừng 100 ms rồi gửi tiếp, khoảng trống nhận có thể đến từ chính nguồn. Không thể quy mọi khoảng tới lớn cho đường truyền. Cần lưu lịch phát hoặc nhịp phát thực tế, không chỉ cấu hình “dự kiến 20 lần/s”.

Sai lệch đồng hồ cố định có thể triệt tiêu trong một số phép lấy hiệu; sai lệch tốc độ, bước nhảy đồng hồ và khoảng cách thời gian giữa các cặp vẫn cần xem xét. Chương trình không giải bài toán đó: nó dùng một trục thời gian mô phỏng đã biết.

### 5.4. Không sao chép số jitter giữa hai công cụ mà chưa đọc định nghĩa

Một thư viện có thể xuất độ lệch chuẩn, khoảng giữa hai percentile, biến thiên so với giá trị nhỏ nhất, một bộ ước lượng làm mượt hoặc khoảng tới của snapshot thay vì IP packet.

RTP có bộ ước lượng interarrival jitter riêng ở mục 6.4.1; đó không phải trung bình trị tuyệt đối mà bài này tính. Muốn so sánh phải kiểm tra công thức, đơn vị, thứ tự cập nhật và cửa sổ. [RTP, RFC 3550, mục 6.4.1](https://www.rfc-editor.org/rfc/rfc3550.html#section-6.4.1).

Không có một giá trị jitter tổng quát mà chỉ nhìn vào là chứng nhận trò chơi mượt. Tính đều của mô phỏng, chính sách trình bày và lượng dữ liệu có ích đều có thể thay đổi kết quả.

## 6. Mất gói, tới muộn và chưa biết: giữ đúng mẫu số

### 6.1. Khoảng chờ phải có điểm kết thúc

Không thể chờ vô hạn rồi mới báo cáo. Phép đo mất gói cần quy tắc chờ và điểm quan sát; RFC 7680 đưa ngưỡng chờ vào tham số của metric. Bản không xuất hiện trong ngưỡng không đồng nghĩa chứng minh nó biến mất vĩnh viễn. [One-way loss, RFC 7680](https://www.rfc-editor.org/rfc/rfc7680.html).

Trong mô hình bài học, công bố hai khoảng khác nhau:

| Tham số | Giá trị | Vai trò |
|---|---:|---|
| budgetMs, ký hiệu B | 100 ms | Ngân sách tới đúng hạn của ca học tập |
| windowMs, ký hiệu W | 150 ms | Thời gian theo dõi cho mỗi bản phát |
| freezeAt, ký hiệu F | 400 ms | Mốc đóng dữ liệu toàn báo cáo |

Yêu cầu 0 ≤ B ≤ W. Mô hình dùng biên **bao gồm điểm cuối**:

- Độ trễ ≤ B: tới đúng hạn.
- Độ trễ > B và ≤ W: tới muộn nhưng còn trong cửa sổ.
- Không có lần tới ≤ W: chưa quan sát thấy trong cửa sổ.
- Tới sau W, nếu sau này biết: ghi thêm bằng chứng đó, không âm thầm viết lại kết quả cửa sổ đã định nghĩa.

B không phải timeout kết nối, W không phải thời gian mất mạng của thiết bị, F không phải timestamp của từng người chơi.

### 6.2. Chỉ chấm những bản đã “trưởng thành”

Gói phát tại S chỉ thuộc cohort đánh giá khi:

**S + W ≤ F.**

Nếu phát ở 350 ms và đóng dữ liệu ở 400 ms, mới theo dõi được 50 ms. Không gọi gói ấy là mất trong cửa sổ 150 ms.

Để tránh thiên lệch khác, bài cũng **không đưa riêng các gói trẻ đã tới** vào cohort chính. Nếu đưa gói nhanh vừa tới nhưng bỏ gói chậm chưa đủ tuổi thì mẫu số và phân phối bị chọn theo kết quả. Có thể hiển thị một vùng chẩn đoán trực tiếp cho gói trẻ, nhưng phải tách khỏi cohort chính.

### 6.3. Cần sổ phát độc lập với danh sách nhận

Nếu chỉ ghi nhật ký những lần nhận thành công thì gói chưa tới không có hàng để đếm. Tỷ lệ tính từ nhật ký ấy có thể luôn là 0% mất, bất kể chất lượng thực.

Báo cáo sử dụng danh sách định danh những bản thực sự đã phát tại biên mô hình, danh sách những lần tới được quan sát, quan hệ thời gian/ngữ cảnh chung, và xác nhận chất lượng ghi nhận phù hợp với câu hỏi.

Cờ captureComplete trong mã là tiền điều kiện người gọi phải chứng minh bằng nguồn thu thật khi tích hợp. Nó không tự kiểm chứng mọi lần ghi bị mất. Hệ thống tự đặt cờ true trong khi bỏ sót cả sổ phát lẫn sổ nhận vẫn có thể đưa ra con số đẹp nhưng sai.

### 6.4. Bốn tỷ lệ không nên nhập làm một

Với cohort có N gói:

- Tỷ lệ chưa thấy trong W dùng mẫu số N.
- Tỷ lệ tới đúng B dùng mẫu số N.
- Phân phối độ trễ dùng những gói có lần tới trong W, đồng thời công bố số mẫu.
- Tỷ lệ ảnh chụp được áp dụng thuộc lớp receiver/gameplay, không thay thế ba chỉ số trên.

Không gán độ trễ 0 cho gói chưa tới. Không gán W như thể đã đo được thời gian thực của nó. Hai cách đều làm biến dạng phân phối. Nếu tập mẫu rỗng, chương trình trả null cho thống kê, không trả “p95 = 0 ms”.

Khi có lỗ hổng ghi nhận hoặc quan hệ đồng hồ không biết, mã trả UNKNOWN. Đó là kết luận có ích: cần sửa điều kiện đo trước khi điều chỉnh gameplay theo kết quả.

## 7. Ví dụ hoàn chỉnh: mức nước nhảy lùi dù phần lớn dữ liệu đã tới

**Sản phẩm cuối ca:** Chương trình JavaScript tự chứa ở mục 8 nhận tám bản mô tả lịch gửi trong bảng dưới đây, dựng hai nhật ký quan sát rồi in riêng trạng thái receiver và báo cáo đo tại B = 100 ms, W = 150 ms, F = 400 ms. Người học có thể đối chiếu bằng tay từng trường của JSON, thay một tham số và chạy lại toàn bộ assertion mà không cần máy chủ hay lưu lượng mạng.

**Điều kiện nghiệm thu:** Trạng thái cuối là water = 80, nhưng cohort chỉ có sáu bản đủ tuổi với phân nhóm 4 đúng hạn, 1 muộn trong cửa sổ và 1 chưa thấy trong cửa sổ. Ca biên đổi F, bản tới đúng B hoặc W, bản tới sau W, nhật ký lặp và thiếu bằng chứng phải được xử lý theo hợp đồng đã công bố, không sửa mẫu số để khớp mong muốn.

### 7.1. Đầu vào tự chứa

Nguồn phát tám **ảnh chụp đầy đủ** của một luống ảo trong epoch garden-A. Mỗi ảnh có water từ 10 đến 80. Chúng không phải tám lần cộng nước.

| Seq | Phát S, ms | Độ trễ được bộ mô phỏng đặt, ms | Tới R, ms | Water đầy đủ |
|---:|---:|---:|---:|---:|
| 1 | 0 | 40 | 40 | 10 |
| 2 | 50 | 90 | 140 | 20 |
| 3 | 100 | 20 | 120 | 30 |
| 4 | 150 | Không lên lịch tới | Không có | 40 |
| 5 | 200 | 120 | 320 | 50 |
| 6 | 250 | 40 | 290 | 60 |
| 7 | 300 | 70 | 370 | 70 |
| 8 | 350 | 50 | 400 | 80 |

Bộ mô phỏng biết cột “độ trễ được đặt”. Bộ phân tích **không được nhận cột ấy**; nó chỉ nhận sổ phát và nhật ký tới. Như vậy phép đo không lén dùng sự thật hậu trường để gọi một gói là mất vĩnh viễn.

Đóng dữ liệu tại F = 400 ms, B = 100 ms, W = 150 ms. Cho phép xử lý sự kiện đúng tại F; nếu hai sự kiện cùng thời điểm, thứ tự phụ chỉ nhằm tái lập bài kiểm thử, không mô tả thứ tự callback của hệ điều hành.

### 7.2. Hai kết quả song song

Thứ tự tới là **1 → 3 → 2 → 6 → 5 → 7 → 8**.

Nếu cứ ghi đè bằng mọi bản vừa tới thì mức nước sẽ có lúc chuyển 30 → 20 và 60 → 50. Receiver chỉ áp dụng seq mới hơn nên:

- Áp dụng: 1, 3, 6, 7, 8.
- Không làm lùi trạng thái bởi: 2, 5.
- Kết thúc tại seq = 8, water = 80.

Nhưng bản 2 và 5 **đã tới**. Cả hai phải còn trong số liệu giao nhận thích hợp; không xóa chúng khỏi thống kê để làm đường truyền trông tốt hơn.

Đối với cohort, điều kiện S + 150 ≤ 400 chọn seq 1 đến 6:

- Tới đúng hạn: 1, 2, 3, 6, tức 4 gói.
- Tới muộn trong cửa sổ: 5, tức 1 gói.
- Chưa thấy trong cửa sổ: 4, tức 1 gói.
- Seq 7 và 8 chưa đủ tuổi, dù cả hai đã xuất hiện trong nhật ký tới.

Tỷ lệ chưa thấy là 1/6 ≈ 16,7% theo chính sách cửa sổ đã khai báo. Không dùng 1/8 cho báo cáo tại mốc này, cũng không dùng 1/5.

### 7.3. Thống kê có thể kiểm tra bằng tay

Năm độ trễ trong cohort, sắp theo giá trị: **20, 40, 40, 90, 120 ms**.

- Trung bình: (20 + 40 + 40 + 90 + 120) / 5 = 62 ms.
- p50 theo nearest-rank: phần tử thứ ceil(0,5 × 5) = 3, bằng 40 ms.
- p95 theo nearest-rank: phần tử thứ ceil(0,95 × 5) = 5, bằng 120 ms.
- Số mẫu là 5; mẫu số cohort là 6. Hai con số có chức năng khác nhau.

Năm mẫu là bài tính, không đủ để suy chất lượng một quần thể đường truyền. Với mẫu nhỏ, p95 có thể trùng giá trị lớn nhất chỉ do định nghĩa cách chọn hạng.

Các cặp nguồn liên tiếp đủ dữ liệu là (1,2), (2,3), (5,6). Chênh lệch có dấu là 50, −70, −80 ms. Trung bình trị tuyệt đối bằng (50 + 70 + 80) / 3 ≈ 66,667 ms. Không ghép cặp (3,5) qua gói 4 chưa thấy.

### 7.4. Vì sao thiết kế ca như vậy?

- **Dùng giá trị đầy đủ** để minh họa đảo thứ tự, không trộn với giao dịch một lần.
- **Giữ sổ phát** để gói chưa tới vẫn có mẫu số.
- **Đặt B nhỏ hơn W** để thấy lỡ ngân sách khác với chưa thấy trong W.
- **Chọn F khi vẫn có gói trẻ đã tới** để bắt lỗi cohort chọn theo kết quả.
- **Có bản cũ tới sau bản mới** để tách thống kê đường truyền với chính sách cập nhật UI.
- **Không đưa delay ẩn vào analyzer** để không nhầm khả năng nhìn toàn cảnh của bộ mô phỏng với khả năng đo của ứng dụng thật.

### 7.5. Luồng xử lý và các nhánh không được che giấu

```mermaid
flowchart TD
  A["Khóa epoch, đơn vị và mốc F"] --> B["Xác thực sổ phát cùng nhật ký tới"]
  B --> C{"Đủ bằng chứng ghi nhận và đồng hồ?"}
  C -->|"Không"| U["UNKNOWN: chưa báo tỷ lệ"]
  C -->|"Có"| D["Chọn S + W ≤ F"]
  D --> E{"Đã quan sát tới trong W?"}
  E -->|"Không"| M["Chưa thấy trong W; ghi riêng bằng chứng tới sau"]
  E -->|"Có"| G{"Độ trễ ≤ B?"}
  G -->|"Có"| H["Đúng hạn"]
  G -->|"Không"| I["Muộn trong cửa sổ"]
  H --> J["Phân phối có điều kiện và cặp nguồn liên tiếp"]
  I --> J
  B --> K["Receiver kiểm tra seq trong epoch"]
  K --> L["Chỉ ảnh chụp mới hơn được ghi đè"]
  M --> N["Báo counts, mẫu số, cửa sổ và giới hạn"]
  J --> N

```

## 8. Chương trình JavaScript tự chứa

### 8.1. Hợp đồng thực thi

Chạy toàn bộ khối mã sau bằng Node.js có hỗ trợ cú pháp JavaScript hiện đại, chẳng hạn Node.js 18 trở lên. Không cần cài gói ngoài. Có thể lưu riêng bản sao vào tệp học tập rồi chạy bằng Node.js; mã trong bài **không tự tạo tệp, mở socket, phát gói tin, hẹn giờ, truy cập Internet hoặc gọi engine**.

Một đơn vị thời gian trong dữ liệu bằng một mili giây trên **cùng đồng hồ tham chiếu mô phỏng**. Không sử dụng thời gian thực của máy chạy. Một lần gọi simulate tạo một ảnh cắt tại F từ lịch cố định, không phải tiếp tục một kết nối ngoài đời.

Đầu vào specs là sự thật do người viết ca kiểm thử đặt. Đầu vào measure chỉ có hai nhật ký đã quan sát. Không truyền receiver hoặc delayMs ẩn cho bộ đo. Mọi ví dụ dùng cùng epoch, một nguồn, một luống; mã không phải giao thức xác thực hay thư viện mạng dùng trong sản phẩm.

### 8.2. Mã hoàn chỉnh

```js
"use strict";

// Run with Node.js. No sockets, timers, files, or external packages.
let checks = 0;
function ok(value, label) {
  checks++;
  if (!value) throw new Error(label);
}
function same(a, b, label) {
  ok(JSON.stringify(a) === JSON.stringify(b), label);
}
function rejects(fn, label) {
  let failed = false;
  try { fn(); } catch { failed = true; }
  ok(failed, label);
}
function integer(x, name, lo = 0, hi = 1_000_000_000) {
  if (!Number.isSafeInteger(x) || x < lo || x > hi)
    throw new Error("invalid " + name);
  return x;
}
function exactKeys(x, names, name) {
  if (x === null || typeof x !== "object" || Array.isArray(x))
    throw new Error("invalid " + name);
  const a = Object.keys(x).sort();
  const b = [...names].sort();
  if (JSON.stringify(a) !== JSON.stringify(b))
    throw new Error("unexpected fields in " + name);
}
function copy(x) { return JSON.parse(JSON.stringify(x)); }
function rounded(x) { return x === null ? null : Math.round(x * 1000) / 1000; }
function nearestRank(values, p) {
  if (!(p > 0 && p <= 1)) throw new Error("invalid percentile");
  if (!values.length) return null;
  const a = [...values].sort((x, y) => x - y);
  return a[Math.ceil(p * a.length) - 1];
}
function stats(a) {
  return {
    n: a.length,
    meanMs: a.length ? rounded(a.reduce((s, x) => s + x, 0) / a.length) : null,
    p50Ms: nearestRank(a, 0.5),
    p95Ms: nearestRank(a, 0.95),
    maxMs: a.length ? Math.max(...a) : null
  };
}
function validateSpecs(specs) {
  if (!Array.isArray(specs) || specs.length > 1000)
    throw new Error("invalid specs");
  let previousSend = -1;
  specs.forEach((p, index) => {
    exactKeys(p, ["seq", "sentAt", "delayMs", "water"], "spec");
    integer(p.seq, "seq", 1, 1000);
    if (p.seq !== index + 1) throw new Error("source seq must be contiguous");
    integer(p.sentAt, "sentAt");
    if (p.sentAt < previousSend) throw new Error("source time regressed");
    previousSend = p.sentAt;
    integer(p.water, "water", 0, 100);
    if (p.delayMs !== null) {
      integer(p.delayMs, "delayMs");
      integer(p.sentAt + p.delayMs, "arrival");
    }
  });
}

// Transport simulation uses one known reference clock in integer milliseconds.
// delayMs:null means the simulator never schedules that packet's arrival.
// That hidden field is NOT passed to measure().
function simulate(specs, freezeAt, epoch = "garden-A") {
  validateSpecs(specs);
  integer(freezeAt, "freezeAt");
  if (typeof epoch !== "string" || !epoch.length || epoch.length > 40)
    throw new Error("invalid epoch");
  const emitted = [];
  const arrivals = [];
  const events = [];
  for (const p of specs) {
    if (p.sentAt <= freezeAt) {
      emitted.push({ epoch, seq: p.seq, sentAt: p.sentAt });
      events.push({ at: p.sentAt, kind: 0, seq: p.seq, water: p.water });
    }
    if (p.delayMs !== null && p.sentAt + p.delayMs <= freezeAt) {
      const at = p.sentAt + p.delayMs;
      arrivals.push({ epoch, seq: p.seq, arrivedAt: at });
      events.push({ at, kind: 1, seq: p.seq, water: p.water });
    }
  }
  // Sending at t precedes receiving a zero-delay packet at t.
  // Source seq is the deterministic tie-break, not a model of OS callbacks.
  events.sort((a, b) => a.at - b.at || a.kind - b.kind || a.seq - b.seq);
  let latest = 0;
  let water = null;
  const accepted = [];
  const stale = [];
  const deliveryOrder = [];
  for (const e of events) {
    if (e.kind === 0) continue;
    deliveryOrder.push(e.seq);
    if (e.seq > latest) {
      latest = e.seq;
      water = e.water;        // Full snapshot, not "+water" transaction.
      accepted.push(e.seq);
    } else {
      stale.push(e.seq);
    }
  }
  return {
    emitted, arrivals,
    receiver: { latest, water, accepted, stale, deliveryOrder }
  };
}

function measure(input, cfg) {
  exactKeys(cfg, ["freezeAt", "windowMs", "budgetMs",
                  "captureComplete", "referenceClockKnown"], "cfg");
  const { freezeAt, windowMs, budgetMs } = cfg;
  integer(freezeAt, "freezeAt");
  integer(windowMs, "windowMs", 1);
  integer(budgetMs, "budgetMs");
  if (budgetMs > windowMs) throw new Error("budget exceeds observation window");
  if (typeof cfg.captureComplete !== "boolean" ||
      typeof cfg.referenceClockKnown !== "boolean")
    throw new Error("invalid evidence flags");
  exactKeys(input, ["emitted", "arrivals"], "input");
  if (!Array.isArray(input.emitted) || !Array.isArray(input.arrivals) ||
      input.emitted.length > 1000 || input.arrivals.length > 4000)
    throw new Error("invalid log bounds");
  const key = (p) => JSON.stringify([p.epoch, p.seq]);
  const registry = new Map();
  let epoch = null;
  for (const e of input.emitted) {
    exactKeys(e, ["epoch", "seq", "sentAt"], "emission");
    if (typeof e.epoch !== "string" || !e.epoch.length || e.epoch.length > 40)
      throw new Error("invalid emission epoch");
    integer(e.seq, "emission seq", 1, 1000);
    integer(e.sentAt, "emission time");
    if (e.sentAt > freezeAt) throw new Error("future emission in frozen log");
    if (epoch !== null && epoch !== e.epoch) throw new Error("mixed epochs");
    epoch = e.epoch;
    if (registry.has(key(e))) throw new Error("duplicate emission ID");
    registry.set(key(e), { ...e, first: null });
  }
  for (const a of input.arrivals) {
    exactKeys(a, ["epoch", "seq", "arrivedAt"], "arrival");
    integer(a.seq, "arrival seq", 1, 1000);
    integer(a.arrivedAt, "arrival time");
    if (a.arrivedAt > freezeAt) throw new Error("future arrival in frozen log");
    const e = registry.get(key(a));
    if (!e) throw new Error("arrival has no matching emission");
    if (a.arrivedAt < e.sentAt) throw new Error("negative model delay");
    if (e.first === null || a.arrivedAt < e.first) e.first = a.arrivedAt;
  }
  if (!cfg.captureComplete || !cfg.referenceClockKnown) {
    return {
      status: "UNKNOWN",
      reason: !cfg.captureComplete ? "incomplete capture" : "unknown clock relation"
    };
  }
  const cohort = [...registry.values()]
    .filter(e => e.sentAt + windowMs <= freezeAt)
    .sort((a, b) => a.seq - b.seq);
  let onTime = 0;
  let lateWithinWindow = 0;
  let notObservedWithinWindow = 0;
  let receivedAfterWindowByCutoff = 0;
  const delays = [];
  const bySeq = new Map();
  for (const e of cohort) {
    const delay = e.first === null ? null : e.first - e.sentAt;
    if (delay !== null && delay <= windowMs) {
      delays.push(delay);
      bySeq.set(e.seq, delay);
      if (delay <= budgetMs) onTime++;
      else lateWithinWindow++;
    } else {
      notObservedWithinWindow++;
      if (delay !== null) receivedAfterWindowByCutoff++;
    }
  }
  // An explicitly named learning metric, not RTP jitter.
  // Only contiguous source sequence pairs WITHIN the mature cohort.
  const signedAdjacentChangesMs = [];
  for (const e of cohort) {
    if (bySeq.has(e.seq) && bySeq.has(e.seq + 1))
      signedAdjacentChangesMs.push(bySeq.get(e.seq + 1) - bySeq.get(e.seq));
  }
  const meanAbsAdjacentChangeMs = signedAdjacentChangesMs.length
    ? rounded(signedAdjacentChangesMs.reduce((s, x) => s + Math.abs(x), 0)
              / signedAdjacentChangesMs.length)
    : null;
  return {
    status: "COMPLETE_FOR_DECLARED_WINDOW",
    sentCount: registry.size,
    matureCount: cohort.length,
    excludedImmatureCount: registry.size - cohort.length,
    onTime, lateWithinWindow, notObservedWithinWindow,
    receivedAfterWindowByCutoff,
    notObservedFraction: cohort.length
      ? rounded(notObservedWithinWindow / cohort.length) : null,
    conditionalDelay: stats(delays),
    signedAdjacentChangesMs,
    meanAbsAdjacentChangeMs
  };
}

const cfg = {
  freezeAt: 400, windowMs: 150, budgetMs: 100,
  captureComplete: true, referenceClockKnown: true
};
const specs = [
  { seq: 1, sentAt:   0, delayMs:  40, water: 10 },
  { seq: 2, sentAt:  50, delayMs:  90, water: 20 },
  { seq: 3, sentAt: 100, delayMs:  20, water: 30 },
  { seq: 4, sentAt: 150, delayMs: null, water: 40 },
  { seq: 5, sentAt: 200, delayMs: 120, water: 50 },
  { seq: 6, sentAt: 250, delayMs:  40, water: 60 },
  { seq: 7, sentAt: 300, delayMs:  70, water: 70 },
  { seq: 8, sentAt: 350, delayMs:  50, water: 80 }
];
const log = simulate(specs, cfg.freezeAt);
const input = { emitted: log.emitted, arrivals: log.arrivals };
const report = measure(input, cfg);
same(log.receiver.deliveryOrder, [1, 3, 2, 6, 5, 7, 8], "arrival order");
same(log.receiver.accepted, [1, 3, 6, 7, 8], "snapshot order");
same(log.receiver.stale, [2, 5], "arrived but old");
same([log.receiver.latest, log.receiver.water], [8, 80], "latest complete state");
same([report.matureCount, report.onTime, report.lateWithinWindow,
      report.notObservedWithinWindow], [6, 4, 1, 1], "mature outcomes");
same(report.conditionalDelay, {n: 5, meanMs: 62, p50Ms: 40, p95Ms: 120, maxMs: 120},
     "conditional sample");
same(report.signedAdjacentChangesMs, [50, -70, -80], "pair policy");
same(report.meanAbsAdjacentChangeMs, 66.667, "absolute variation");
same(measure({emitted: input.emitted, arrivals: [...input.arrivals].reverse()}, cfg),
     report, "log iteration order is irrelevant");
const duplicate = copy(input);
duplicate.arrivals.push(copy(duplicate.arrivals[0]));
same(measure(duplicate, cfg), report, "duplicate callback not a second sample");
same(measure(input, {...cfg, captureComplete: false}).status, "UNKNOWN", "capture gap");
same(measure(input, {...cfg, referenceClockKnown: false}).status, "UNKNOWN", "clock gap");

const at500 = simulate(specs, 500);
const all = measure({emitted: at500.emitted, arrivals: at500.arrivals},
                    {...cfg, freezeAt: 500});
same([all.matureCount, all.onTime, all.lateWithinWindow,
      all.notObservedWithinWindow], [8, 6, 1, 1], "whole cohort");
same(all.conditionalDelay, {n: 7, meanMs: 61.429, p50Ms: 50, p95Ms: 120, maxMs: 120},
     "later cohort has a different sample");
same(all.meanAbsAdjacentChangeMs, 50, "five eligible pairs");

const lateInstead = copy(specs);
lateInstead[3].delayMs = 300; // Arrival 450, after its observation end at 300.
const late400 = simulate(lateInstead, 400);
same(measure({emitted: late400.emitted, arrivals: late400.arrivals}, cfg),
     report, "unseen late packet is indistinguishable at cutoff");
const late500 = simulate(lateInstead, 500);
const after = measure({emitted: late500.emitted, arrivals: late500.arrivals},
                      {...cfg, freezeAt: 500});
same(after.notObservedWithinWindow, 1, "window result is not retroactively rewritten");
same(after.receivedAfterWindowByCutoff, 1, "later evidence is reported separately");
same(after.conditionalDelay, all.conditionalDelay, "outside-window delay excluded");

const boundary = [
  {seq: 1, sentAt: 0, delayMs: 100, water: 10},
  {seq: 2, sentAt: 0, delayMs: 150, water: 20},
  {seq: 3, sentAt: 0, delayMs: 151, water: 30}
];
const b = simulate(boundary, 200);
const br = measure({emitted:b.emitted, arrivals:b.arrivals}, {...cfg, freezeAt:200});
same([br.onTime, br.lateWithinWindow, br.notObservedWithinWindow,
      br.receivedAfterWindowByCutoff], [1, 1, 1, 1], "inclusive boundaries");
const empty = measure({emitted:[],arrivals:[]}, cfg);
same(empty.conditionalDelay.n, 0, "empty sample");
same(empty.conditionalDelay.p95Ms, null, "no invented zero percentile");
same(empty.notObservedFraction, null, "no zero-denominator rate");
const beforeMaturity = simulate(specs, 100);
const immature = measure({emitted:beforeMaturity.emitted,
                          arrivals:beforeMaturity.arrivals}, {...cfg,freezeAt:100});
same(immature.matureCount, 0, "young packets not called lost");
same(immature.excludedImmatureCount, 3, "all sent packets still in registry");

rejects(() => measure(input, {...cfg, windowMs: 99}), "invalid windows");
rejects(() => simulate([{...specs[0],delayMs:-1}],400), "negative delay");
rejects(() => simulate([{...specs[0],seq:2}],400), "non-contiguous source seq");
const bad = copy(input);
bad.emitted.push(copy(bad.emitted[0]));
rejects(() => measure(bad,cfg), "duplicate source ID");
const orphan = copy(input);
orphan.arrivals.push({epoch:"old-scene",seq:1,arrivedAt:40});
rejects(() => measure(orphan,cfg), "different session not merged");
const negative = copy(input);
negative.arrivals[1].arrivedAt = 0;
rejects(() => measure(negative,cfg), "negative delay is evidence error");
same(stats([40,40,40,40]), {n:4,meanMs:40,p50Ms:40,p95Ms:40,maxMs:40},
     "constant delay distribution");
same(nearestRank([1,2,3,4,100],.95),100,"small sample percentile");
same(170 - 100, 70, "same-clock RTT");
same((170 - 100) - 20, 50, "adjusted RTT still not directional");

// Deterministic fixture enumeration. It is a test generator, not a network model.
let seed = 7;
function next() {
  seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0;
  return seed;
}
for (let trial = 0; trial < 512; trial++) {
  const source = Array.from({length:8}, (_,i) => {
    const r = next();
    return {seq:i+1, sentAt:i*50, delayMs:r%7===0?null:(r%201), water:(i+1)*10};
  });
  const run = simulate(source, 500);
  const data = {emitted:run.emitted,arrivals:run.arrivals};
  const m = measure(data,{...cfg,freezeAt:500});
  const expected = [
    source.filter(p => p.delayMs !== null && p.delayMs <= 100).length,
    source.filter(p => p.delayMs !== null && p.delayMs > 100 && p.delayMs <= 150).length,
    source.filter(p => p.delayMs === null || p.delayMs > 150).length
  ];
  same([m.onTime,m.lateWithinWindow,m.notObservedWithinWindow],expected,"oracle counts");
  same(m.onTime+m.lateWithinWindow+m.notObservedWithinWindow,8,"partition");
  same(measure({emitted:data.emitted,arrivals:[...data.arrivals].reverse()},
               {...cfg,freezeAt:500}),m,"permuted observed log");
  const maxSeq = run.arrivals.reduce((v,a)=>Math.max(v,a.seq),0);
  same(run.receiver.latest,maxSeq,"no snapshot regression");
  ok(run.receiver.accepted.every((x,i,a)=>i===0||x>a[i-1]),"monotone accepted seq");
  ok(m.conditionalDelay.n===m.onTime+m.lateWithinWindow,"conditional denominator");
}
console.log(JSON.stringify({receiver:log.receiver, report, checks},null,2));

```

### 8.3. Đọc kết quả thay vì chỉ tìm chữ “không lỗi”

Chương trình dừng bằng ngoại lệ nếu một điều kiện kiểm tra sai. Khi hoàn tất, nó in một đối tượng JSON gồm receiver, report và checks. Những giá trị chính của ca gốc:

| Trường | Giá trị mong đợi |
|---|---|
| receiver.deliveryOrder | [1, 3, 2, 6, 5, 7, 8] |
| receiver.accepted | [1, 3, 6, 7, 8] |
| receiver.stale | [2, 5] |
| receiver.water | 80 |
| report.status | COMPLETE_FOR_DECLARED_WINDOW |
| report.sentCount / matureCount / excludedImmatureCount | 8 / 6 / 2 |
| report.onTime / lateWithinWindow / notObservedWithinWindow | 4 / 1 / 1 |
| report.receivedAfterWindowByCutoff | 0 |
| report.notObservedFraction | 0.167 |
| report.conditionalDelay | n = 5; meanMs = 62; p50Ms = 40; p95Ms = 120; maxMs = 120 |
| report.signedAdjacentChangesMs | [50, -70, -80] |
| report.meanAbsAdjacentChangeMs | 66.667 |
| checks | 3107 |

notObservedFraction là **phân số**, không phải số phần trăm: 0.167 đã làm tròn tương ứng khoảng 16,7%. Khi trình bày ở UI, không viết 0,167% và không nhân 100 hai lần.

Bộ kiểm thử kiểm tra ca gốc, đổi mốc F, tới sau cửa sổ, biên bao gồm, mẫu rỗng, dữ liệu trẻ, log sai, cờ thiếu bằng chứng, bản ghi tới lặp và thứ tự lưu log. Nó còn tạo 512 lịch nhỏ với hạt giống 7 rồi so kết quả với phép đếm độc lập trực tiếp từ lịch. Hạt giống cố định làm lỗi tái lập được; nó **không** làm tập lịch đại diện cho Internet.

Số 3107 là số lần gọi điều kiện kiểm tra trong chương trình này, không phải 3107 cuộc chơi, người tham gia, gói mạng thật hoặc phép đo hiệu năng. Mermaid ở trên mô tả luồng ý tưởng; chạy Node.js không đồng thời xác nhận hình Mermaid đã được render.

### 8.4. Đọc mã theo ba lớp trách nhiệm

1. **simulate** sở hữu lịch đã biết, tạo sổ phát, nhật ký tới và một receiver đồ chơi. Sự kiện phát cùng thời điểm được xếp trước sự kiện tới, sau đó dùng seq để phá hòa. Đây là quy ước xác định của bài.
2. **measure** kiểm tra hình dạng và quan hệ bản ghi, ghép lần tới sớm nhất theo định danh, kiểm tra điều kiện bằng chứng, rồi chọn cohort. Nó không xem lịch mất gói ẩn.
3. **Các assertion** so kết quả với đáp án độc lập. Chẳng hạn, bất biến số lượng phải là: đúng hạn + muộn trong cửa sổ + chưa thấy trong cửa sổ = số gói trưởng thành.

Không cần thay cả ba lớp cùng lúc khi học. Đầu tiên đổi một delayMs rồi tính trước kết quả; sau đó sửa một tiêu chí báo cáo cùng bài kiểm thử. Nếu chỉ sửa đáp án cho khớp mã mà không giải thích quy tắc, phép kiểm tra mất tác dụng.

### 8.5. Giới hạn có chủ đích

| Thành phần được mô hình hóa | Thành phần không được mô hình hóa |
|---|---|
| Một nguồn, một epoch, seq tăng không quay vòng | Nhiều người gửi, reconnect thật, wraparound, chuyển quyền sở hữu |
| Thời điểm nguyên ms, chung đồng hồ đã biết | Đồng bộ đồng hồ, drift, scheduler hệ điều hành |
| Lịch tới cố định hoặc không lên lịch tới | Hàng đợi thật, thay đổi tuyến, băng thông chia sẻ, congestion control |
| Bản ghi tới lặp được gộp cho metric | Truyền lại, ACK, giao dịch đảm bảo đúng một lần |
| Ảnh chụp đầy đủ với water | Nén delta, input prediction, rollback, vật lý đồng bộ |
| Đo đủ cửa sổ cùng cờ bằng chứng | Tự phát hiện mọi mất log, xác minh độ đầy đủ của hệ thống quan sát |

Receiver hiện chỉ loại ảnh có seq không mới hơn; nó **không có chính sách tuổi tối đa**. Vì vậy một ảnh mới theo seq nhưng quá muộn theo W vẫn có thể cập nhật water. W là quy tắc đo, không tự trở thành luật bỏ dữ liệu của trò chơi. Muốn thêm luật bỏ vì quá tuổi phải xác định ngữ nghĩa, bằng chứng đồng hồ và ca kiểm thử riêng.

Mã kiểm tra ràng buộc đầu vào vì timestamp âm, epoch lẫn hoặc định danh trùng có thể làm kết luận vô nghĩa. Giới hạn 1000 emission, 4000 arrival, 1 000 000 000 ms chỉ để bài chạy hữu hạn, không phải kích thước gói hay năng lực máy chủ. Biến seed tạo lịch kiểm thử, không phải bộ sinh ngẫu nhiên dùng cho bảo mật.

## 9. Từ con số đến quyết định trong game

### 9.1. Theo dõi đường dữ liệu có điểm đầu và cuối rõ ràng

Với thao tác tưới luống ảo, hãy viết rõ “bắt đầu khi input được lấy mẫu, kết thúc khi thay đổi được trình bày” hoặc chọn một đoạn hẹp hơn. Không đổi tên thời gian từ gửi ứng dụng đến nhận ứng dụng thành độ trễ dây dẫn.

Một bản ghi hữu ích cho ca phân tích thường cần:

- Định danh phiên/epoch và định danh nguồn.
- Seq hoặc ID của **đơn vị dữ liệu được đo**.
- Mốc phát và mốc nhận tại hai điểm đã công bố.
- Đơn vị, loại đồng hồ và căn cứ so sánh timestamp.
- Thời hạn, cửa sổ, mốc đóng dữ liệu, bộ lọc và số lượng bị loại.
- Tình trạng sổ phát, ghi nhận phía nhận và bằng chứng về khoảng mất log.

Không mặc định ghi payload riêng tư chỉ để tính độ trễ. Ví dụ này chỉ cần định danh và thời điểm cho measure; water dành cho mô phỏng ứng dụng. Khi chuyển sang sản phẩm, tối thiểu hóa dữ liệu thu, giới hạn truy cập và thời gian lưu theo yêu cầu của dự án.

### 9.2. Hai lỗi cùng hình ảnh nhưng khác nguyên nhân

**Ca A: mức nước nhảy lùi khi bản cũ tới.** Dữ liệu giao nhận vẫn có thể đầy đủ. Kiểm tra định danh phiên, thứ tự nguồn và ngữ nghĩa ảnh chụp trước khi kết luận mất kết nối. Với ảnh đầy đủ trong cùng epoch, không áp dụng bản cũ là lựa chọn minh họa phù hợp.

**Ca B: nước đứng yên một lúc rồi nhảy lên.** Có thể nguồn không tạo ảnh mới, ứng dụng chưa lấy callback, dữ liệu tới không đều, hoặc bước trình bày chưa chạy. Chỉ nhìn UI không phân biệt được. Ghép các mốc thuộc từng đoạn rồi kiểm tra đoạn nào có khoảng trống.

Hai ca không tự chứng minh cần đổi TCP sang UDP, tăng tần suất gửi hoặc thêm buffer. Quyết định giao thức còn phụ thuộc độ tin cậy, thứ tự, kích thước đơn vị dữ liệu, yêu cầu nhất quán và khả năng triển khai của hệ thống.

### 9.3. Chọn đánh đổi sau khi đã biết đang đo gì

Nếu phân phối độ trễ thay đổi mạnh nhưng cohort giao nhận vẫn đầy đủ, một bộ đệm trình bày có thể đổi thêm độ trễ lấy nhịp đều hơn. Điều đó không làm gói tới sớm hơn, không chứng minh giảm mất gói và chưa phải triển khai nội suy.

Nếu dữ liệu lỡ ngân sách dù tới trong W, hãy phân biệt ngân sách tương tác với ngưỡng kết luận chưa quan sát thấy. Nới W có thể đổi phân loại, nhưng không làm thao tác đã xảy ra phản hồi nhanh hơn.

Nếu nghi tần suất phát góp phần gây tải, thay một biến trong mô hình kiểm soát trước. Không suy “mất gói thì gửi dồn nhiều hơn”. Ứng dụng dùng UDP vẫn cần xử lý trách nhiệm sử dụng mạng, bao gồm kiểm soát tắc nghẽn theo bối cảnh; bài không triển khai phần đó. [UDP Usage Guidelines, RFC 8085](https://www.rfc-editor.org/rfc/rfc8085.html).

### 9.4. Một kế hoạch thử nghiệm an toàn, có thể kiểm tra

Trong simulator này, có thể thực hiện bốn thí nghiệm không tạo lưu lượng:

1. Giữ nguyên lịch phát, tăng một độ trễ; dự đoán gói đổi nhóm nào, receiver có đổi không.
2. Giữ nguyên độ trễ, đổi F; giải thích cohort mới thay vì tuyên bố đường truyền cải thiện.
3. Giữ nguyên log, đổi B từ 100 thành 130 trong khi W vẫn 150; phân phối độ trễ không đổi, phân loại đúng hạn có thể đổi.
4. Giữ nguyên ca gốc, báo captureComplete = false; xác nhận kết luận UNKNOWN thay vì xuất tỷ lệ có vẻ chính xác.

Với thí nghiệm thứ ba tại F = 400, cả năm lần tới trong W đều đúng hạn theo B mới: 5 / 0 / 1, cohort vẫn 6, conditionalDelay vẫn n = 5, mean = 62 ms. Không so trực tiếp tỷ lệ đúng hạn theo hai B mà quên ghi định nghĩa đã đổi.

Các kết quả trên chỉ là oracle của dữ liệu được đặt trong bộ nhớ. Muốn có kết luận trải nghiệm cần một thiết kế đánh giá riêng, có môi trường được phép, thiết bị, nhiệm vụ người chơi và thước đo phù hợp. Bài này chưa thực hiện đánh giá ấy.

## Lỗi thường gặp và cách sửa

| Triệu chứng hoặc phát biểu | Vì sao sai hoặc thiếu | Cách sửa cụ thể |
|---|---|---|
| “Socket báo connected nên người kia đã vào phòng” | Trộn trạng thái transport với phiên ứng dụng | Ghi riêng kết nối, bắt tay ứng dụng và xác nhận vào phòng |
| “Một lần send bằng một packet trên dây” | Đơn vị API không nhất thiết là đơn vị transport | Công bố đơn vị đo; nếu TCP, tự định nghĩa khung thông điệp ứng dụng |
| “Hai callback TCP là hai message hoàn chỉnh” | Byte stream không giữ biên thông điệp ứng dụng | Dùng parser đóng khung phù hợp; chưa đủ byte thì chờ |
| “Bản 2 bị loại khỏi water nên bị mất trên mạng” | Loại ở receiver khác không tới điểm quan sát | Giữ arrival trong metric, ghi riêng số ảnh cũ bị bỏ |
| “water 30 rồi 20 nghĩa là server tính sai” | Có thể áp dụng ảnh tới đảo thứ tự | So seq trong cùng epoch, kiểm tra ngữ nghĩa ảnh đầy đủ |
| “OWD = giờ nhận máy B trừ giờ gửi máy A” | Có thể khác gốc, tốc độ hoặc bước nhảy đồng hồ | Chỉ tính khi có quan hệ đồng hồ thích hợp, nếu không ghi UNKNOWN |
| “RTT 70 nên mỗi chiều 35” | Hai chiều và thời gian xử lý có thể khác | Báo RTT tại điểm đo; chỉ tách phần được đo độc lập |
| “Trung bình 30 nên hai ca đều như nhau” | Bỏ qua phân phối và biến thiên | Báo số mẫu, percentile, metric biến thiên đã định nghĩa |
| “Không thấy bản vừa gửi nên tính mất ngay” | Chưa đủ thời gian theo dõi W | Chọn S + W ≤ F; ghi riêng số còn trẻ |
| “Gói trẻ đã tới thì tính, chưa tới thì bỏ” | Cohort phụ thuộc kết quả, thiên về gói nhanh | Loại toàn bộ gói chưa trưởng thành khỏi cohort chính |
| “Không nhận thì điền delay = 0” | Tạo số đo giả và làm đẹp phân phối | Giữ trạng thái chưa thấy; phân phối có điều kiện với n riêng |
| “Tỷ lệ 0% từ log chỉ có bản nhận” | Thiếu sổ phát nên không biết mẫu số | Đối chiếu registry phát độc lập; chưa đủ bằng chứng thì UNKNOWN |
| “Tăng W chứng tỏ game nhanh hơn” | Chỉ đổi tiêu chí đo, không đổi đường dữ liệu | Giữ định nghĩa khi so sánh; công bố thay đổi và đo phản hồi riêng |
| “Seq reset sau reconnect vẫn dùng latest cũ” | Trộn hai đời dữ liệu | Tách epoch đã xác lập ở lớp ứng dụng; bài không cài reconnect |
| “p95 của từng bước cộng lại là p95 toàn đường” | Các percentile không cộng như từng mẫu cùng giao dịch | Đo tổng theo ID tương ứng, không cộng các số tổng hợp |
| “3107 assertions chứng minh chơi mạng mượt” | Kiểm tra logic mô phỏng không phải đo người chơi hay mạng thật | Ghi đúng phạm vi đã kiểm tra và phần chưa kiểm tra |

## Bài thực hành

Làm từng bài bằng dữ liệu ngay trong đề, không cần bài học hoặc repository khác. Trước khi mở đáp án, hãy ghi kết quả, mẫu số, điều kiện bằng chứng và giới hạn kết luận. Khi dùng mã, đặt phần gọi thử dưới các khai báo sẵn có hoặc thay một bản sao fixture; không phát lưu lượng thật.

### Bài 1. Dời mốc đóng dữ liệu nhưng không đổi lịch

Dùng tám dòng của bảng mục 7.1; B = 100 ms, W = 150 ms, captureComplete = true và referenceClockKnown = true. Đổi F từ 400 thành 500 ms, không đổi delayMs.

Yêu cầu: liệt kê cohort, ba số lượng kết quả, số mẫu độ trễ, mean/p50/p95 theo nearest-rank, trung bình trị tuyệt đối biến thiên các cặp nguồn liên tiếp và water cuối. Giải thích vì sao không thể nói chất lượng mạng “đã tăng” chỉ vì tỷ lệ chưa thấy giảm.

<details>
<summary>Đáp án và lập luận bài 1</summary>

Tại F = 500, cả seq 1 đến 8 đều thỏa S + 150 ≤ 500. Đúng hạn là 1, 2, 3, 6, 7, 8: 6. Muộn trong W là 5: 1. Chưa thấy trong W là 4: 1. Tỷ lệ chưa thấy bằng 1/8 = 12,5%.

Bảy độ trễ có điều kiện là 40, 90, 20, 120, 40, 70, 50. Tổng 430 ms, trung bình 430/7 ≈ 61,429 ms. Sắp xếp: 20, 40, 40, 50, 70, 90, 120; p50 = 50, p95 = 120.

Các cặp hợp lệ (1,2), (2,3), (5,6), (6,7), (7,8) cho chênh lệch 50, −70, −80, 30, −20 ms. Trung bình trị tuyệt đối = 250/5 = 50 ms. Receiver vẫn kết thúc water = 80.

Lịch không đổi. Cohort tăng từ 6 lên 8 vì hai gói đã đủ tuổi. Tỷ lệ 1/6 và 1/8 mô tả hai tập khác nhau, không chứng minh một điều kiện đường truyền mới tốt hơn.

</details>

### Bài 2. Hai đồng hồ không cùng gốc

Máy A ghi gửi yêu cầu lúc 100 ms và nhận phản hồi lúc 170 ms trên đồng hồ A. Máy B ghi nhận yêu cầu lúc 915 ms và gửi phản hồi lúc 935 ms trên đồng hồ B. Giả sử cả hai đồng hồ đều chạy đều cùng tốc độ trong khoảng này, nhưng chưa biết chênh lệch gốc.

Yêu cầu: tính RTT ứng dụng, phần xử lý B đo được, tổng hai chiều sau khi trừ xử lý. Có xác định được riêng độ trễ A → B không? Đưa hai cách phân chia độ trễ vẫn phù hợp với dữ liệu; nêu vì sao 915 − 100 không phải đáp án.

<details>
<summary>Đáp án và lập luận bài 2</summary>

RTT ứng dụng = 170 − 100 = 70 ms. Xử lý tại B = 935 − 915 = 20 ms theo giả thiết cùng tốc độ. Phần còn lại = 50 ms cho tổng hai chiều trong mô hình điểm đo này.

Hai khả năng: chiều đi 10 ms, chiều về 40 ms, đồng hồ B trước A 805 ms; hoặc chiều đi 35 ms, chiều về 15 ms, B trước A 780 ms. Cả hai tạo đúng bốn timestamp đã cho.

Không xác định được chiều đi từ dữ liệu này. 915 − 100 = 815 trộn chênh lệch gốc với thời gian truyền. Cũng không được tự chia 50/2 rồi coi 25 ms là số đo từng chiều. Nếu bỏ giả thiết tốc độ đồng hồ, việc quy đổi khoảng xử lý B còn cần căn cứ thêm.

</details>

### Bài 3. Cùng trung bình, khác biến thiên

Nguồn phát bốn ảnh đầy đủ tại 0, 100, 200, 300 ms. Ca A có các độ trễ theo seq là [30, 30, 30, 30] ms; ca B là [10, 50, 10, 50] ms. B = 100 ms, W = 150 ms, F = 500 ms; log đầy đủ, chung đồng hồ, không có bản tới lặp.

Yêu cầu: tính mean, p50, p95, meanAbsAdjacentChangeMs và ba số lượng kết quả cho mỗi ca. Có thể kết luận người chơi thích A hơn từ đúng số liệu này không?

<details>
<summary>Đáp án và lập luận bài 3</summary>

Cả hai có cohort 4, onTime = 4, lateWithinWindow = 0, notObservedWithinWindow = 0. Mean đều 30 ms.

A: p50 = 30, p95 = 30, các chênh lệch 0, 0, 0 nên meanAbsAdjacentChangeMs = 0.

B: sắp xếp 10, 10, 50, 50; nearest-rank p50 là phần tử thứ 2 bằng 10, p95 là phần tử thứ 4 bằng 50. Các chênh lệch 40, −40, 40; trung bình trị tuyệt đối = 40 ms.

B biến thiên hơn theo đúng metric đã chọn. Không có dữ liệu trải nghiệm, rendering, nhiệm vụ hoặc người tham gia để kết luận sở thích người chơi. Không thay “đều hơn theo metric” bằng “đã chứng minh chơi tốt hơn”.

</details>

### Bài 4. “Mất” hay rất muộn?

Giữ bảng mục 7.1 nhưng đặt seq 4 có delayMs = 300, tức tới tại 450 ms. B = 100, W = 150. So sánh báo cáo F = 400 với F = 500 và với ca gốc không lên lịch tới cho seq 4.

Yêu cầu: chỉ ra thời điểm hai ca bắt đầu phân biệt được; tính nhóm của seq 4, receivedAfterWindowByCutoff, ba số lượng tại F = 500 và water cuối. Có đưa 300 vào conditionalDelay không?

<details>
<summary>Đáp án và lập luận bài 4</summary>

Tại F = 400, seq 4 chưa tới trong cả hai ca; hai tập dữ liệu quan sát giống nhau. Không thể phân biệt chỉ từ log ấy. Khi xử lý arrival tại 450 ms thì có bằng chứng ca sửa là tới rất muộn.

Cửa sổ riêng của seq 4 kết thúc tại 150 + 150 = 300 ms. Vì vậy nó vẫn thuộc notObservedWithinWindow; ở F = 500 ghi thêm receivedAfterWindowByCutoff = 1. Ca gốc trường bằng 0.

Tại F = 500: cohort 8, ba nhóm 6 / 1 / 1. conditionalDelay vẫn chỉ gồm bảy lần tới trong W; không đưa 300 ms vào tập đó. Có thể lập phân phối khác cho mọi lần tới nếu đặt tên và mẫu số riêng.

Seq 4 tới sau seq 8 nên bị receiver coi là cũ. Water vẫn 80; các bản stale theo thứ tự tới là 2, 5, 4. Bằng chứng muộn không viết lại quá khứ của cửa sổ đã cố định.

</details>

### Bài 5. Biên đúng bằng ngưỡng và luật gameplay

Có ba ảnh đầy đủ, cùng phát tại 0 ms, seq 1 đến 3 với water lần lượt 10, 20, 30. Độ trễ lần lượt 100, 150, 151 ms. B = 100, W = 150, F = 200; đủ bằng chứng.

Yêu cầu: tính ba nhóm, receivedAfterWindowByCutoff, conditionalDelay và meanAbsAdjacentChangeMs. Receiver trong mã có áp dụng ảnh seq 3 không? Nếu có thì có mâu thuẫn với phép đo không?

<details>
<summary>Đáp án và lập luận bài 5</summary>

Cả ba trưởng thành. Biên bao gồm nên seq 1 đúng hạn, seq 2 muộn nhưng trong W, seq 3 chưa thấy trong W: 1 / 1 / 1. Seq 3 thực tế đã tới tại 151 ≤ F nên receivedAfterWindowByCutoff = 1.

conditionalDelay dùng [100, 150]: n = 2, mean = 125, p50 = 100, p95 = 150, max = 150 ms. Chỉ cặp nguồn (1,2) đủ điều kiện, biến thiên có dấu 50 ms, meanAbsAdjacentChangeMs = 50.

Receiver áp dụng cả ba theo thứ tự, kết thúc latest = 3, water = 30. Không mâu thuẫn: receiver chỉ lọc seq mới, chưa có luật bỏ ảnh quá tuổi. Muốn không áp dụng ảnh ngoài một ngân sách ứng dụng phải thêm chính sách riêng, không suy ra từ tên windowMs.

</details>

### Bài 6. Log trông tốt vì thiếu mẫu số

Nguồn dự kiến và thực sự phát bốn ảnh seq 1..4 tại 0, 50, 100, 150 ms. Nhật ký nhận chỉ có seq 1 tại 40, seq 3 tại 120 và seq 4 tại 190 ms. F = 300, W = 150, B = 100; cùng đồng hồ.

Yêu cầu: nếu sổ phát bốn dòng đầy đủ, tính kết quả. Nếu chưa chắc captureComplete, measure phải trả gì? Nếu lỗi ghi nhận làm mất cả hàng phát seq 2 và người gọi vẫn khai true, bộ đo có tự phát hiện chắc chắn lỗi không? Đề xuất một việc kiểm tra trước khi công bố.

<details>
<summary>Đáp án và lập luận bài 6</summary>

Bốn ảnh đều trưởng thành. Độ trễ quan sát là 40, 20, 40 ms cho seq 1, 3, 4. Kết quả đúng theo sổ đầy đủ: 3 đúng hạn, 0 muộn trong W, 1 chưa thấy; tỷ lệ 1/4 = 25%. conditionalDelay: n = 3, mean ≈ 33,333, p50 = 40, p95 = 40, max = 40 ms.

Nếu captureComplete = false, measure trả status = UNKNOWN với reason = incomplete capture, không xuất tỷ lệ mất như đã đủ bằng chứng.

Nếu sổ phát mất seq 2 mà cờ vẫn true, validator này chấp nhận ba định danh hợp lệ còn lại rồi có thể báo cohort 3, 3 đúng hạn, 0 chưa thấy. Nó không tự chứng minh rằng registry phản ánh toàn bộ lần phát. Hàm đo không ép seq phát liên tục, vì một bộ lọc hợp lệ có thể có khoảng seq; suy từ một khoảng trống chưa đủ xác định nguyên nhân.

Cần đối chiếu bộ đếm phát độc lập hoặc điểm ghi phát có chứng cứ đầy đủ và bộ lọc đã khai báo; kiểm tra khoảng mất log. Chưa xác minh được thì để false và công bố thiếu bằng chứng, thay vì khẳng định đường truyền không mất dữ liệu.

</details>

## Câu hỏi tự kiểm tra

Trả lời ngắn trước khi mở phần giải thích.

1. Connected ở transport chứng minh được người chơi đã vào đúng phòng chưa?
2. Vì sao một callback TCP không có nghĩa là một thông điệp ứng dụng?
3. Gói trẻ đã tới có được thêm riêng vào cohort chính không? Vì sao?
4. Bản có seq cũ bị receiver bỏ có cần xóa khỏi thống kê tới không?
5. Khi không có lần tới nào trong W, p95 bằng 0 hay null trong bài này?
6. Để tính jitter, chỉ viết chữ “jitter 15 ms” đã đủ tái lập chưa?
7. Gói tới sau W nhưng trước F có thuộc conditionalDelay trong bài không?
8. 512 lịch có hạt giống cố định có chứng minh tần suất mất gói của một nhà mạng không?

<details>
<summary>Đáp án tự kiểm tra</summary>

1. Chưa. Cần trạng thái/xác nhận riêng ở lớp ứng dụng và phòng chơi.
2. TCP chuyển byte stream; cách chia byte cho callback không xác định biên thông điệp của ứng dụng.
3. Không. Chỉ thêm gói trẻ nhanh làm cohort bị chọn theo kết quả; tách chẩn đoán trẻ khỏi cohort S + W ≤ F.
4. Không. Bỏ vì đã cũ là quyết định gameplay; arrival vẫn là bằng chứng đã tới điểm đo.
5. null cùng n = 0. Không có mẫu không tương đương độ trễ không có.
6. Chưa. Cần công thức, cách ghép cặp/thứ tự, cửa sổ, đơn vị và chính sách thiếu dữ liệu; metric bài này không phải RTP jitter.
7. Không. Nó góp vào bằng chứng receivedAfterWindowByCutoff, trong khi nhóm cửa sổ vẫn chưa thấy trong W.
8. Không. Đó là dữ liệu tổng hợp để kiểm tra logic; không đo Internet hoặc đại diện thống kê cho một nhà mạng.

</details>

## Checklist nghiệm thu

### Định nghĩa

- [ ] Tên đơn vị dữ liệu rõ: ảnh chụp ứng dụng, thông điệp, datagram hay đơn vị khác.
- [ ] Không đồng nhất kết nối transport với phiên ứng dụng hoặc phòng chơi.
- [ ] Điểm phát, điểm nhận và ý nghĩa timestamp được mô tả.
- [ ] Đơn vị thời gian và quan hệ đồng hồ đã biết; chưa biết thì không giả số đo một chiều.
- [ ] B, W, F, quy tắc biên và cohort được công bố.

### Tính đúng của phép đếm

- [ ] Có sổ phát đáng tin cậy để xác định mẫu số.
- [ ] Có cách biết dữ liệu ghi nhận có đầy đủ cho câu hỏi hay không.
- [ ] Gói chưa đủ tuổi được tách, kể cả gói trẻ đã tới.
- [ ] Ba nhóm của cohort cộng đúng N, không đếm callback lặp thành nhiều nguồn phát.
- [ ] Mẫu độ trễ n được ghi riêng; không điền 0 cho bản chưa tới.
- [ ] Có quy tắc khi tập rỗng, dữ liệu sai hoặc bằng chứng thiếu.
- [ ] Seq/epoch tách trường hợp phiên mới với dữ liệu cũ; không coi ID là bảo mật.
- [ ] Metric biến thiên có định nghĩa và không ghép qua khoảng thiếu trái quy tắc.

### Kết luận và phạm vi

- [ ] Phân biệt tới điểm đo, tới đúng ngân sách và được gameplay áp dụng.
- [ ] Ghi rõ đổi cohort hoặc ngưỡng khi so hai báo cáo.
- [ ] Có bài kiểm thử biên, tới đảo thứ tự, rất muộn và mất log.
- [ ] Không coi percentile ít mẫu hay kiểm thử mô phỏng là bằng chứng trải nghiệm thật.
- [ ] Không tạo lưu lượng ra hệ thống bên ngoài để hoàn thành bài này.

**Điểm chốt:** trước khi sửa trải nghiệm mạng, hãy nói rõ dữ liệu nào đã phát, đã tới ở đâu, đúng thời hạn nào, còn thiếu bằng chứng gì và vì sao ứng dụng áp dụng hoặc bỏ nó. Một con số chỉ có ích khi người khác tái lập được cả tử số, mẫu số và giới hạn của nó.

## Tài liệu tham khảo

Các tài liệu dưới đây hỗ trợ thuật ngữ transport và nguyên tắc đo. Chúng không chứng nhận simulator hoặc các ngưỡng 100/150 ms của bài; ngưỡng, fixture và metric meanAbsAdjacentChangeMs là lựa chọn giảng dạy đã khai báo.

1. [RFC 768: User Datagram Protocol](https://www.rfc-editor.org/rfc/rfc768.html). Đọc mô tả UDP để không tự gán bảo đảm giao nhận hoặc chống trùng cho giao thức này.
2. [RFC 9293: Transmission Control Protocol, mục 2.2](https://www.rfc-editor.org/rfc/rfc9293.html#section-2.2). Cơ sở cho byte stream tin cậy, đúng thứ tự và việc tách transport khỏi biên message ứng dụng.
3. [RFC 7679: A One-Way Delay Metric for IPPM](https://datatracker.ietf.org/doc/html/rfc7679). Tham khảo định nghĩa độ trễ một chiều cùng các vấn đề đồng hồ và sai số đo.
4. [RFC 2681: A Round-trip Delay Metric for IPPM](https://datatracker.ietf.org/doc/html/rfc2681). Tham khảo điểm đo khứ hồi; không suy hai chiều phải đối xứng.
5. [RFC 3393: IP Packet Delay Variation Metric for IPPM](https://www.rfc-editor.org/rfc/rfc3393.html). Cơ sở phân biệt hiệu độ trễ giữa các cặp đã chọn với cách dùng mơ hồ của từ jitter.
6. [RFC 5481: Packet Delay Variation Applicability Statement](https://datatracker.ietf.org/doc/html/rfc5481). Đối chiếu cách định nghĩa và sử dụng các thước đo biến thiên khác nhau.
7. [RFC 7680: A One-Way Loss Metric for IPPM](https://www.rfc-editor.org/rfc/rfc7680.html). Đọc vai trò ngưỡng chờ và điều kiện đo khi phân biệt chưa thấy trong khoảng theo dõi.
8. [RFC 3550: RTP, mục 6.4.1](https://www.rfc-editor.org/rfc/rfc3550.html#section-6.4.1). Ví dụ một bộ ước lượng interarrival jitter cụ thể, không đồng nhất với công thức học tập trong bài.
9. [RFC 8085: UDP Usage Guidelines](https://www.rfc-editor.org/rfc/rfc8085.html). Bối cảnh sử dụng UDP có trách nhiệm; không dùng mất gói làm lý do phát dồn không kiểm soát.

