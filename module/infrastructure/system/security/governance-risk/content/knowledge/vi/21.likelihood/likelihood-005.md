# Mức độ phơi bày

Mức độ phơi bày (exposure) mô tả một tài sản, hệ thống, dữ liệu hoặc quy trình có thể bị tiếp cận, tác động hoặc khai thác đến mức nào từ các nguồn bên ngoài và bên trong. Trong đánh giá khả năng xảy ra của rủi ro an toàn thông tin, mức độ phơi bày giúp trả lời câu hỏi: một mối đe dọa có cơ hội tiếp cận mục tiêu qua những đường nào, trong phạm vi nào và trong bao lâu?

Một hệ thống có lỗ hổng nghiêm trọng nhưng bị cô lập, không có đường truy cập phù hợp và được giám sát chặt có thể có mức phơi bày khác với hệ thống tương tự đang mở trực tiếp ra Internet. Ngược lại, một dịch vụ không có lỗ hổng đã biết vẫn có thể phơi bày đáng kể nếu có API công khai, tài khoản đặc quyền rộng, dữ liệu nhạy cảm hoặc phụ thuộc nhà cung cấp khó kiểm soát. Vì vậy, mức độ phơi bày là một yếu tố quan trọng khi ước lượng khả năng xảy ra, nhưng không tự nó là xác suất xảy ra sự cố.

Trong quản trị rủi ro, cần xem xét mức phơi bày cùng với năng lực và ý định của mối đe dọa, điểm yếu, hiệu lực kiểm soát, thời gian, tài sản và hậu quả. Kết quả cần được gắn với kịch bản cụ thể để chủ sở hữu biết phải giảm đường tiếp cận nào, thu hẹp phạm vi nào và bằng chứng nào chứng minh mức phơi bày đã thay đổi.

## Mức độ phơi bày là gì?

Mức độ phơi bày là mức độ một tài sản hoặc hoạt động có thể được tiếp cận hoặc chịu ảnh hưởng qua các điểm kết nối, quyền truy cập, luồng dữ liệu, quan hệ phụ thuộc và điều kiện vận hành. Phơi bày có thể đến từ Internet, mạng nội bộ, người dùng, đối tác, nhà cung cấp, thiết bị vật lý hoặc quy trình nghiệp vụ.

Các ví dụ thường gặp:

- Một cổng quản trị máy chủ được mở ra Internet làm tăng số nguồn có thể thử truy cập.
- Một API dành cho đối tác có quyền đọc dữ liệu khách hàng nhưng không giới hạn chặt phạm vi token.
- Một tài khoản dịch vụ có quyền cao được dùng chung trong nhiều ứng dụng.
- Một thiết bị đầu cuối làm việc từ xa có thể truy cập mạng nội bộ nhưng chưa được quản lý cấu hình đầy đủ.
- Một kho lưu trữ đám mây chứa dữ liệu nhạy cảm được chia sẻ công khai hoặc cấp quyền rộng.
- Một hệ thống phụ thuộc vào nhà cung cấp duy nhất có quyền truy cập quản trị hoặc xử lý dữ liệu quan trọng.

Phơi bày không chỉ là “có kết nối Internet”. Một hệ thống nội bộ vẫn có thể phơi bày với người dùng nội bộ, tài khoản bị xâm phạm, thiết bị đầu cuối không an toàn hoặc ứng dụng khác được kết nối. Tương tự, một hệ thống không công khai có thể bị ảnh hưởng thông qua nhà cung cấp hoặc thành phần dùng chung.

## Phân biệt phơi bày, điểm yếu, mối đe dọa và khả năng xảy ra

Các khái niệm liên quan nhưng không đồng nghĩa:

- **Mối đe dọa (threat):** tác nhân hoặc sự kiện có khả năng gây hại, chẳng hạn tội phạm mạng, người nội bộ có hành vi sai trái, lỗi vận hành hoặc thiên tai.
- **Điểm yếu (vulnerability):** khiếm khuyết hoặc điều kiện có thể bị khai thác, chẳng hạn phần mềm chưa vá, cấu hình sai hoặc quy trình phê duyệt không đầy đủ.
- **Mức độ phơi bày (exposure):** mức độ và cách thức mục tiêu có thể được tiếp cận hoặc tác động, xét theo đường kết nối, quyền, phạm vi và thời gian.
- **Khả năng xảy ra (likelihood):** mức độ có khả năng kịch bản rủi ro xảy ra trong một khoảng thời gian và bối cảnh xác định.

Một kịch bản thường cần cả bốn yếu tố để phân tích. Ví dụ, mối đe dọa là kẻ tấn công tìm cách chiếm quyền; điểm yếu là API kiểm tra quyền không đầy đủ; mức phơi bày là API công khai và cho phép truy cập từ nhiều nguồn; sự kiện rủi ro là truy cập trái phép dữ liệu khách hàng. Khả năng xảy ra còn phụ thuộc vào năng lực của kẻ tấn công, mức độ phổ biến của kỹ thuật, kiểm soát phát hiện, thời gian phơi bày và các điều kiện khác.

Không nên cộng điểm phơi bày vào điểm khả năng một cách máy móc nếu phương pháp đánh giá chưa quy định cách làm. Phơi bày là bằng chứng và yếu tố giải thích cho ước lượng khả năng, không phải một xác suất độc lập có thể cộng trực tiếp.

## Các chiều đánh giá mức độ phơi bày

Để đánh giá nhất quán, tổ chức nên xem xét nhiều chiều thay vì chỉ dùng nhãn “nội bộ” hoặc “công khai”.

### 1. Khả năng tiếp cận và phạm vi kết nối

Xác định ai hoặc thành phần nào có thể tiếp cận tài sản:

- công khai trên Internet;
- truy cập từ mạng đối tác hoặc nhà cung cấp;
- truy cập từ mạng nội bộ;
- chỉ truy cập qua mạng quản trị hoặc kênh riêng;
- truy cập vật lý tại địa điểm;
- không có đường truy cập thông thường, chỉ có thể tiếp cận trong điều kiện đặc biệt.

Phạm vi nguồn truy cập càng rộng thì số cơ hội tiếp cận thường càng lớn. Tuy nhiên, một điểm truy cập công khai được bảo vệ tốt có thể có mức phơi bày hiệu dụng thấp hơn một hệ thống nội bộ có nhiều tài khoản đặc quyền không được quản lý.

### 2. Bề mặt tấn công và điểm kết nối

Bề mặt tấn công (attack surface) là tập hợp các điểm mà qua đó người hoặc thành phần khác có thể tương tác với hệ thống. Có thể gồm cổng mạng, API, giao diện đăng nhập, dịch vụ từ xa, ứng dụng web, thiết bị đầu cuối, tài khoản, thư viện phần mềm và luồng dữ liệu.

Người đánh giá cần xem xét số lượng và loại điểm kết nối, mức độ công khai, tính phức tạp, tình trạng quản lý và việc các điểm đó có thực sự cần thiết không. Bề mặt lớn hơn thường làm tăng cơ hội xuất hiện điểm yếu hoặc cấu hình sai, nhưng số lượng điểm kết nối không tự động xác định mức rủi ro nếu chưa xem xét khả năng khai thác và kiểm soát.

### 3. Quyền truy cập và mức đặc quyền

Phơi bày phụ thuộc vào quyền mà một danh tính hoặc thành phần có thể sử dụng. Cần xem xét:

- quyền người dùng thông thường và quyền quản trị;
- tài khoản dịch vụ, tài khoản dùng chung và danh tính máy;
- quyền truy cập liên hệ thống hoặc liên môi trường;
- thời hạn của quyền, quy trình cấp và thu hồi;
- xác thực đa yếu tố, quản lý bí mật và cơ chế phiên;
- khả năng phân tách nhiệm vụ và giới hạn phạm vi quyền.

Một tài khoản có quyền rộng, tồn tại lâu và được sử dụng từ nhiều nơi có thể làm tăng mức phơi bày đáng kể. Quyền truy cập cần được xem xét cùng với danh tính, thiết bị, vị trí, điều kiện xác thực và khả năng giám sát.

### 4. Phạm vi dữ liệu và mức độ nhạy cảm

Phơi bày một hệ thống xử lý dữ liệu công khai có thể khác với phơi bày một kho dữ liệu chứa thông tin cá nhân, bí mật kinh doanh, thông tin xác thực hoặc dữ liệu tài chính. Cần xác định loại dữ liệu, số lượng bản ghi, mức phân loại, mục đích xử lý, luồng chia sẻ và bên có thể tiếp cận.

Phạm vi dữ liệu phơi bày cũng bao gồm bản sao, bản xuất, log, môi trường thử nghiệm và dữ liệu trong dịch vụ của nhà cung cấp. Một bản sao dữ liệu ít được chú ý có thể có kiểm soát yếu hơn hệ thống chính.

### 5. Thời gian và tính liên tục của phơi bày

Một cấu hình sai tồn tại trong vài phút có thể có ý nghĩa khác với cấu hình công khai kéo dài nhiều tháng. Cần xem xét thời điểm bắt đầu, thời gian tồn tại, tần suất sử dụng, cửa sổ bảo trì và thời gian từ khi phát hiện đến khi khắc phục.

Thời gian phơi bày dài có thể làm tăng cơ hội bị phát hiện và khai thác, đặc biệt khi tài sản dễ được lập chỉ mục hoặc có dữ liệu nhạy cảm. Tuy nhiên, một khoảng phơi bày ngắn vẫn có thể gây hậu quả lớn nếu diễn ra trong lúc có tác nhân chủ động khai thác.

### 6. Khả năng phát hiện và giới hạn kiểm soát

Giám sát, xác thực, phân đoạn mạng, giới hạn tốc độ, mã hóa, kiểm soát dữ liệu và phản ứng kịp thời có thể làm giảm mức phơi bày hiệu dụng hoặc giới hạn hậu quả. Cần kiểm tra kiểm soát có hoạt động trong phạm vi thực tế không, có bao phủ mọi đường truy cập không và có bằng chứng vận hành không.

Không nên mặc định rằng có tường lửa, WAF hoặc MFA là phơi bày đã thấp. Cần xác minh cấu hình, ngoại lệ, khả năng bỏ qua kiểm soát, độ bao phủ và việc cảnh báo được xử lý.

### 7. Phụ thuộc bên thứ ba và thành phần dùng chung

Nhà cung cấp, dịch vụ đám mây, nền tảng định danh, API tích hợp và thư viện phần mềm có thể mở thêm đường tiếp cận. Tổ chức cần biết nhà cung cấp có thể truy cập dữ liệu nào, quyền hỗ trợ từ xa ra sao, tài khoản quản trị được kiểm soát thế nào, dữ liệu nằm ở đâu và cách thu hồi quyền khi kết thúc hợp đồng.

Một thành phần dùng chung có thể tạo phơi bày tập trung cho nhiều dịch vụ. Vì vậy, đánh giá cần xem xét cả mức phơi bày tại từng hệ thống lẫn ảnh hưởng dây chuyền ở cấp tổ chức.

## Quy trình đánh giá mức độ phơi bày

Một quy trình thực tế có thể gồm các bước sau:

1. **Chọn tài sản và kịch bản:** xác định dịch vụ, dữ liệu hoặc quy trình đang đánh giá và sự kiện rủi ro cần xem xét.
2. **Lập bản đồ đường tiếp cận:** xác định nguồn truy cập, giao diện, API, danh tính, kết nối, nhà cung cấp và điểm bàn giao.
3. **Xác định phạm vi:** ghi nhận loại dữ liệu, số lượng tài sản, nhóm người dùng, quyền và môi trường bị ảnh hưởng.
4. **Đánh giá thời gian và tần suất:** xác định thời gian phơi bày, mức độ thường xuyên và thay đổi gần đây.
5. **Kiểm tra kiểm soát:** xác minh xác thực, phân quyền, phân đoạn, giám sát, bảo vệ dữ liệu và khả năng phản ứng.
6. **Ước lượng mức phơi bày:** dùng tiêu chí đã định nghĩa để phân loại và ghi rõ bằng chứng, giả định cùng độ tin cậy.
7. **Liên kết với khả năng xảy ra:** xem xét cùng mối đe dọa, điểm yếu, điều kiện khai thác và khoảng thời gian đánh giá.
8. **Xác định hành động:** giảm đường tiếp cận, thu hẹp quyền, bảo vệ dữ liệu, tăng giám sát hoặc chuyển cấp rủi ro.
9. **Theo dõi và đánh giá lại:** kiểm tra kết quả sau thay đổi và rà soát khi kiến trúc, nhà cung cấp hoặc mối đe dọa thay đổi.

```mermaid
flowchart TD
    A[Chọn tài sản và kịch bản] --> B[Lập bản đồ đường tiếp cận và bề mặt tấn công]
    B --> C[Xác định quyền, dữ liệu, phạm vi và thời gian]
    C --> D[Kiểm tra kiểm soát và bằng chứng]
    D --> E[Ước lượng mức độ phơi bày]
    E --> F[Đánh giá khả năng cùng mối đe dọa và điểm yếu]
    F --> G[Chọn biện pháp giảm phơi bày]
    G --> H[Đo lại và cập nhật hồ sơ rủi ro]
```

## Thang đánh giá định tính tham khảo

Tổ chức có thể dùng thang mức phơi bày thấp, trung bình, cao và rất cao. Mỗi mức cần mô tả điều kiện quan sát được, không chỉ dựa vào màu sắc hoặc cảm nhận.

| Mức | Mô tả tham khảo | Ví dụ |
|---|---|---|
| Thấp | Đường tiếp cận hạn chế, phạm vi nhỏ, quyền tối thiểu, kiểm soát được xác minh và thời gian phơi bày ngắn | Dịch vụ quản trị chỉ truy cập qua mạng riêng, MFA và tài khoản cá nhân, có giám sát và rà soát quyền |
| Trung bình | Có một số điểm truy cập nội bộ hoặc đối tác, phạm vi và quyền được giới hạn nhưng còn phụ thuộc vào một số kiểm soát | API đối tác có xác thực và giới hạn quyền, nhưng chu kỳ rà soát token chưa thường xuyên |
| Cao | Có điểm truy cập rộng hoặc quyền đáng kể, dữ liệu quan trọng, nhiều phụ thuộc hoặc kiểm soát chưa đầy đủ | Cổng quản trị truy cập từ Internet, tài khoản đặc quyền tồn tại lâu hoặc log chưa được theo dõi đầy đủ |
| Rất cao | Đường tiếp cận rộng, dữ liệu hoặc dịch vụ trọng yếu, quyền mạnh, phơi bày kéo dài và thiếu kiểm soát hiệu quả | Kho dữ liệu nhạy cảm công khai hoặc tài khoản quản trị có quyền rộng bị lộ mà chưa được thu hồi |

Đây là ví dụ để xây dựng phương pháp, không phải thang đo áp dụng nguyên trạng cho mọi tổ chức. Cần điều chỉnh theo ngành, kiến trúc, loại dữ liệu, nghĩa vụ và khẩu vị rủi ro. Nếu các chiều đánh giá cho kết quả khác nhau, nên giữ từng chiều trong hồ sơ và giải thích cách tổng hợp thay vì che khuất yếu tố nghiêm trọng bằng một điểm chung.

## Bằng chứng dùng để đánh giá phơi bày

Mức phơi bày cần dựa trên thông tin có thể kiểm tra. Nguồn bằng chứng có thể gồm:

- danh mục tài sản, CMDB, sơ đồ mạng và kiến trúc ứng dụng;
- kết quả kiểm kê tài sản Internet-facing và dịch vụ công khai;
- danh mục API, cổng mạng, endpoint và cấu hình truy cập từ xa;
- hồ sơ IAM, tài khoản đặc quyền, token, khóa và quyền của nhà cung cấp;
- cấu hình cloud, chính sách chia sẻ, security group và quyền lưu trữ;
- kết quả quét lỗ hổng, kiểm thử bảo mật và rà soát cấu hình;
- log truy cập, cảnh báo, sự kiện xác thực và kết quả điều tra;
- hợp đồng, hồ sơ thẩm định và báo cáo kiểm soát của nhà cung cấp;
- kết quả kiểm tra phân đoạn mạng, khôi phục và diễn tập.

Mỗi bằng chứng cần gắn với tài sản, thời điểm, phạm vi, nguồn và người chịu trách nhiệm. Kết quả quét chỉ phản ánh thời điểm và phạm vi quét; danh mục tài sản có thể thiếu tài nguyên mới tạo; báo cáo nhà cung cấp có thể không bao phủ đúng dịch vụ hoặc thời kỳ. Người đánh giá cần ghi nhận giới hạn và xác minh chéo khi cần.

## Biện pháp giảm mức độ phơi bày

Biện pháp cần xử lý đường tiếp cận và điều kiện tạo ra phơi bày, đồng thời duy trì khả năng hoạt động của dịch vụ.

**Thu hẹp bề mặt tấn công.** Tắt dịch vụ, cổng và API không cần thiết; loại bỏ tài nguyên công khai không còn sử dụng; giới hạn nguồn truy cập; đặt giao diện quản trị sau kênh truy cập được kiểm soát; rà soát DNS, tên miền và tài nguyên cloud.

**Giảm quyền và kiểm soát danh tính.** Áp dụng quyền tối thiểu, MFA phù hợp, tài khoản cá nhân, quản lý tài khoản đặc quyền, quyền có thời hạn, thu hồi token và bí mật không còn cần thiết, rà soát định kỳ danh tính người và máy.

**Giới hạn phạm vi dữ liệu.** Giảm dữ liệu thu thập, che hoặc ẩn danh dữ liệu trong môi trường thử nghiệm, mã hóa khi truyền và lưu trữ, kiểm soát xuất dữ liệu, chia sẻ theo mục đích và thời hạn.

**Tăng phân đoạn và bảo vệ đường kết nối.** Tách vùng mạng, giới hạn luồng giữa các hệ thống, kiểm soát truy cập từ xa, bảo vệ API, xác thực giữa dịch vụ và quản lý kết nối của đối tác.

**Rút ngắn thời gian phơi bày.** Phát hiện tài nguyên mới, cấu hình sai và lỗ hổng; có quy trình xử lý theo mức độ nghiêm trọng; tự động thu hồi quyền tạm thời và đặt thời hạn cho ngoại lệ.

**Cải thiện giám sát và phản ứng.** Ghi nhận truy cập, cảnh báo hành vi bất thường, theo dõi thay đổi quyền và cấu hình, diễn tập phản ứng để giới hạn thời gian phát hiện và xử lý.

**Quản lý bên thứ ba.** Giới hạn quyền hỗ trợ, sử dụng tài khoản riêng và truy cập có thời hạn, yêu cầu thông báo sự cố, rà soát nhà cung cấp phụ và thu hồi quyền khi kết thúc dịch vụ.

Biện pháp giảm phơi bày cần được kiểm tra sau triển khai. Một cổng truy cập đã đóng nhưng còn đường truy cập thay thế, một tài khoản đã vô hiệu hóa nhưng token chưa thu hồi hoặc một kho dữ liệu đã chuyển riêng tư nhưng vẫn có bản sao công khai đều có thể khiến phơi bày thực tế không giảm như dự kiến.

## Liên hệ giữa phơi bày và các thành phần của khả năng xảy ra

Khả năng xảy ra là kết quả đánh giá tổng hợp của kịch bản trong một khoảng thời gian xác định. Mức phơi bày cung cấp thông tin về cơ hội tiếp cận; các yếu tố khác vẫn cần được xem xét:

- **Mối đe dọa:** có tác nhân hoặc điều kiện có khả năng tạo ra sự kiện không; năng lực và ý định ra sao?
- **Điểm yếu:** có khiếm khuyết hoặc điều kiện nào có thể bị khai thác không?
- **Phơi bày:** mục tiêu có thể được tiếp cận qua đường nào, với quyền và phạm vi nào?
- **Kiểm soát:** biện pháp phòng ngừa, phát hiện và phản ứng có làm giảm khả năng hoặc giới hạn cơ hội khai thác không?
- **Thời gian:** các điều kiện tồn tại trong bao lâu và trong khoảng đánh giá nào?

Không có công thức phổ quát kiểu “khả năng = phơi bày × điểm yếu × mối đe dọa” áp dụng cho mọi tổ chức. Nếu phương pháp nội bộ sử dụng mô hình hoặc trọng số, cần định nghĩa cách chấm, dữ liệu đầu vào và giới hạn. Với đánh giá định tính, nên ghi rõ phơi bày làm tăng hoặc giảm nhận định như thế nào và bằng chứng hỗ trợ kết luận.

## Ví dụ: API công khai xử lý dữ liệu khách hàng

Một doanh nghiệp cung cấp API cho đối tác để truy vấn trạng thái đơn hàng. API được công khai trên Internet, sử dụng token truy cập và kết nối tới cơ sở dữ liệu khách hàng. Đánh giá ban đầu cho thấy API có xác thực nhưng một số token tồn tại lâu, quyền của token chưa giới hạn theo từng đối tác và log không ghi đủ thông tin để phân biệt hành vi bất thường.

Nhóm đánh giá mức phơi bày theo các chiều:

1. **Khả năng tiếp cận:** API công khai, có thể được gọi từ nhiều mạng và thiết bị.
2. **Quyền:** token có phạm vi rộng và thời hạn dài.
3. **Dữ liệu:** API truy cập thông tin khách hàng, dù mục tiêu nghiệp vụ chỉ cần trạng thái đơn hàng.
4. **Thời gian:** token có thể tiếp tục hoạt động sau khi đối tác không còn nhu cầu.
5. **Kiểm soát:** log chưa đủ để phát hiện việc sử dụng token bất thường.

Nhóm kết luận mức phơi bày cao trong kịch bản lạm dụng token. Chủ sở hữu API giới hạn phạm vi dữ liệu, cấp token riêng cho từng đối tác, đặt thời hạn và cơ chế xoay vòng, bổ sung giới hạn tốc độ, cải thiện log và rà soát quyền. Sau thay đổi, nhóm xác minh token cũ đã bị thu hồi, thử nghiệm quyền mới, kiểm tra log và đối chiếu danh mục đối tác. Hồ sơ rủi ro được cập nhật dựa trên bằng chứng mới.

Ví dụ cho thấy API công khai không nhất thiết phải bị đóng nếu đó là chức năng nghiệp vụ cần thiết. Tổ chức có thể giảm phơi bày bằng cách thu hẹp quyền, dữ liệu và thời gian truy cập, đồng thời tăng khả năng phát hiện và phản ứng.

## Những sai lầm thường gặp

- **Đồng nhất phơi bày với kết nối Internet:** bỏ qua người dùng nội bộ, nhà cung cấp, thiết bị và API liên kết.
- **Coi có lỗ hổng là phơi bày cao trong mọi trường hợp:** không kiểm tra khả năng tiếp cận và điều kiện khai thác.
- **Chỉ đếm số cổng hoặc endpoint:** bỏ qua quyền, dữ liệu, thời gian và kiểm soát.
- **Dựa hoàn toàn vào công cụ quét:** bỏ sót tài sản chưa đăng ký, đường truy cập nghiệp vụ và quyền của nhà cung cấp.
- **Giả định có kiểm soát là đủ:** không xác minh cấu hình, độ bao phủ và hiệu lực vận hành.
- **Không tính đến thời gian:** không nhận ra cấu hình sai hoặc quyền rộng tồn tại lâu.
- **Bỏ qua bản sao dữ liệu và tài khoản dịch vụ:** đánh giá thấp phạm vi phơi bày thực tế.
- **Dùng điểm phơi bày như xác suất:** tạo ra kết quả số học không có cơ sở phương pháp.
- **Không đo lại sau khắc phục:** cho rằng đóng một đường truy cập đồng nghĩa toàn bộ phơi bày đã giảm.

## Tự kiểm tra mức độ phơi bày

Khi đánh giá một kịch bản, hãy xác nhận tài sản và dữ liệu đã được xác định; mọi đường truy cập bên ngoài, nội bộ và bên thứ ba đã được xem xét; bề mặt tấn công và quyền truy cập được lập bản đồ; phạm vi và thời gian phơi bày được ghi nhận; mức nhạy cảm của dữ liệu và phụ thuộc được tính đến; kiểm soát có bằng chứng về cấu hình và hiệu lực; mức phơi bày được phân biệt với điểm yếu, mối đe dọa và khả năng xảy ra; biện pháp giảm phơi bày có chủ sở hữu và tiêu chí xác minh; và kết quả được cập nhật sau thay đổi. Nếu chỉ biết hệ thống “có mở Internet” mà chưa biết ai truy cập được, dữ liệu nào bị ảnh hưởng và kiểm soát nào đang hoạt động, đánh giá phơi bày chưa đủ cơ sở.
