# Khả năng xảy ra và mức độ ảnh hưởng

> **Chương:** Đánh giá rủi ro privacy  
> **Mô-đun:** SECURITY_DATA_PROTECTION_PRIVACY  
> **Trọng tâm:** Đánh giá rủi ro đối với quyền và lợi ích của cá nhân bằng cách tách bạch **khả năng một kịch bản bất lợi xảy ra** với **mức độ hậu quả nếu kịch bản xảy ra**; xác định mức rủi ro ban đầu, mức còn lại sau kiểm soát, độ tin cậy của bằng chứng và quyết định xử lý rủi ro có thể giải trình.

Một nền tảng học tập lưu tiến độ hoàn thành bài học để giúp người học tiếp tục từ vị trí dở dang. Đội sản phẩm đề xuất công khai bảng xếp hạng gồm tên thật và tiến độ học của mọi thành viên theo mặc định. Đội kỹ thuật cho rằng “hệ thống không dễ bị tấn công” nên rủi ro thấp. Nhưng nếu tính năng hoạt động đúng thiết kế, mọi người vẫn có thể xem một thông tin mà người học tưởng chỉ dành cho họ.

Ví dụ này chỉ ra hai điều quan trọng. **Rủi ro quyền riêng tư không nhất thiết bắt nguồn từ sự cố an ninh**: một tính năng hợp lệ về kỹ thuật vẫn có thể làm lộ thông tin ngoài kỳ vọng. Và **khả năng xảy ra** không giống **mức độ ảnh hưởng**: tính năng công khai có thể gần như chắc chắn hiển thị dữ liệu, nhưng mức độ ảnh hưởng đến từng người còn tùy loại thông tin, đối tượng xem, thời gian công khai và khả năng đảo ngược. Ngược lại, một kịch bản hiếm gặp có thể gây hậu quả đặc biệt nghiêm trọng.

Bài học này giúp xây dựng cách đánh giá có cấu trúc, tránh cả hai sai lầm: coi mọi nguy cơ là nghiêm trọng như nhau, hoặc chỉ nhân hai con số rồi xem kết quả là sự thật khách quan.

Trong mô-đun **SECURITY_DATA_PROTECTION_PRIVACY**, đánh giá likelihood/impact phải gắn với **mục đích xử lý, tối thiểu hóa dữ liệu, minh bạch, lựa chọn và quyền của chủ thể dữ liệu, Privacy by Design, kiểm soát chia sẻ, lưu giữ, xóa dữ liệu và đánh giá tác động quyền riêng tư (PIA/DPIA)**.

> **Lưu ý phương pháp và pháp lý:** Các thang điểm, ngưỡng, ví dụ và quy trình trong bài là **công cụ đào tạo và quản trị nội bộ minh họa**, không phải mức điểm hoặc công thức luật định. Những khung như GDPR quan tâm rủi ro đối với **quyền và tự do của cá nhân** và có điều kiện riêng để thực hiện DPIA đối với hoạt động có khả năng dẫn đến rủi ro cao; **không được coi ngưỡng số điểm trong bài là kết luận pháp lý**. Các quy định tại Việt Nam và những khu vực tài phán khác cần được xác định độc lập, theo thời điểm và hoạt động áp dụng. Nếu rủi ro chưa rõ hoặc có thể nghiêm trọng, cần đánh giá chuyên môn thay vì dựa vào phép nhân cơ học.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Viết một **kịch bản rủi ro quyền riêng tư cụ thể**, nêu hoạt động xử lý, sự kiện bất lợi, nhóm cá nhân bị ảnh hưởng và hậu quả.
2. Phân biệt **khả năng xảy ra (likelihood)** với **mức độ ảnh hưởng (impact/severity)** và tránh trộn hai chiều trong cùng một mô tả.
3. Nhận biết rủi ro về quyền riêng tư khác và giao nhau thế nào với rủi ro **an toàn thông tin, tuân thủ và uy tín doanh nghiệp**.
4. Dùng thang đánh giá định tính có **tiêu chí neo rõ ràng**, thông tin tham chiếu và độ bất định, thay vì chấm điểm tùy hứng.
5. Xem xét tác động đến người bị ảnh hưởng qua loại dữ liệu, khả năng nhận diện, tính nhạy cảm theo ngữ cảnh, hậu quả, thời gian, quy mô và khả năng khắc phục.
6. Sử dụng ma trận kết hợp likelihood/impact để **ưu tiên đánh giá và kiểm soát**, đồng thời nhận diện giới hạn của số điểm thứ bậc.
7. Phân biệt **rủi ro vốn có** với **rủi ro còn lại sau kiểm soát**, chỉ giảm điểm khi có bằng chứng rằng kiểm soát thật sự tác động đến kịch bản.
8. Lập hồ sơ rủi ro, chọn biện pháp Privacy by Design và đặt điều kiện rà soát trước hoặc sau khi thay đổi hệ thống.
9. Liên hệ đánh giá rủi ro với PIA/DPIA, quyền của cá nhân, nhà cung cấp và quyết định phát hành hoặc tạm dừng.

## 2. “Rủi ro privacy” là rủi ro đối với ai?

### 2.1. Rủi ro đối với cá nhân là trọng tâm

Rủi ro quyền riêng tư (privacy risk) có thể được mô tả là khả năng một hoạt động hoặc sự kiện trong xử lý dữ liệu gây hậu quả bất lợi cho **quyền, tự do, lợi ích hoặc đời sống của những người liên quan**.

Hậu quả không chỉ là mất tiền. Nó có thể bao gồm:

- Mất khả năng kiểm soát thông tin về bản thân.
- Bị theo dõi ngoài kỳ vọng hoặc bị suy luận thông tin riêng tư.
- Bị phân biệt đối xử, đánh giá không công bằng hoặc hạn chế cơ hội.
- Bị quấy rối, đe dọa, tống tiền, giả mạo hoặc tổn hại danh tiếng.
- Bị xâm phạm bí mật đời sống, quan hệ hoặc sức khỏe.
- Mất khả năng thực hiện quyền được thông tin, truy cập, xóa hoặc phản đối.
- Chịu áp lực tâm lý, mất sự tự chủ hoặc có hành vi tự hạn chế do bị theo dõi.
- Trong một số bối cảnh, bị nguy hiểm về thể chất, công việc, tài chính hoặc an toàn cá nhân.

Mức độ tác động phụ thuộc **bối cảnh thực**, không chỉ việc trường dữ liệu có nằm trong một danh sách pháp lý về “dữ liệu nhạy cảm” hay không. Ví dụ, thông tin giờ giấc tới một địa điểm có thể bình thường ở ngữ cảnh này nhưng làm lộ nơi ở, niềm tin hoặc tình trạng sức khỏe trong ngữ cảnh khác.

### 2.2. Tách ba góc nhìn

| Góc nhìn | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Rủi ro đối với cá nhân** | Người liên quan có thể chịu hậu quả gì? | Bị lộ nơi ở, bị theo dõi, bị từ chối dịch vụ do suy luận sai |
| **Rủi ro an ninh dữ liệu** | Điều gì có thể ảnh hưởng tính bí mật, toàn vẹn, sẵn sàng của dữ liệu/hệ thống? | API phân quyền sai, token bị lộ, dữ liệu bị sửa trái phép |
| **Rủi ro đối với tổ chức** | Tổ chức có thể bị thiệt hại hay nghĩa vụ gì? | Khiếu nại, chi phí khắc phục, gián đoạn kinh doanh, xử phạt nếu có vi phạm |

Ba góc nhìn có thể liên quan nhưng **không thay thế nhau**. Một sự cố an ninh nghiêm trọng có thể gây tổn hại cho cá nhân; một quyết định phân tích sai lệch có thể gây hại dù không có xâm nhập; một doanh nghiệp có thể chịu rủi ro uy tín dù cá nhân chỉ bị ảnh hưởng nhẹ.

**Không chấm impact privacy bằng doanh thu tổ chức bị mất hoặc mức phạt dự kiến.** Có thể duy trì thang rủi ro kinh doanh riêng, nhưng nếu mục tiêu là đánh giá quyền riêng tư, phải ưu tiên hậu quả đối với người liên quan.

### 2.3. Rủi ro phát sinh cả khi xử lý “đúng thiết kế”

Ví dụ:

- Bảng thành tích **mặc định công khai** làm lộ tiến độ cá nhân.
- Hệ thống gợi ý quảng cáo **chính xác theo thiết kế** nhưng suy luận các chủ đề nhạy cảm.
- Công cụ đánh giá tự động **không bị tấn công** nhưng dùng dữ liệu thiếu chính xác dẫn đến đối xử bất lợi.
- Nền tảng giữ sự kiện chi tiết **đúng cấu hình** trong thời gian quá dài so với mục đích.

Vì vậy, khi tìm rủi ro, không chỉ hỏi “hacker có lấy được dữ liệu không?” mà còn hỏi **việc thu, dùng, chia sẻ và giữ dữ liệu có thể gây hậu quả gì nếu mọi hệ thống hoạt động đúng yêu cầu sản phẩm**.

## 3. Đơn vị đánh giá là một kịch bản có thể kiểm chứng

### 3.1. Cấu trúc kịch bản rủi ro

Một mô tả tốt có thể theo công thức:

> **Trong hoạt động [mục đích/luồng xử lý], vì [điều kiện hoặc nguồn rủi ro], [sự kiện bất lợi] có thể xảy ra đối với [nhóm người], dẫn đến [hậu quả cụ thể], trong [phạm vi thời gian/khu vực].**

Ví dụ:

> “Khi nền tảng học tập tự công khai bảng xếp hạng theo tên thật, những người không thuộc nhóm học có thể xem hoặc lưu tiến độ của người học, dẫn đến việc tiết lộ thành tích ngoài kỳ vọng và có thể gây áp lực, mất cơ hội hoặc tổn hại danh tiếng với một số nhóm người.”

Trong kịch bản đó:

- **Hoạt động:** công khai tiến độ học theo tên thật.
- **Điều kiện tạo rủi ro:** cấu hình mặc định công khai, phạm vi người xem rộng.
- **Sự kiện bất lợi:** cá nhân không chủ đích bị bộc lộ dữ liệu.
- **Đối tượng:** người học có tiến độ được công khai.
- **Hậu quả:** mất kiểm soát thông tin, tác động đến danh tiếng/cơ hội và tâm lý trong bối cảnh cụ thể.
- **Thời hạn:** trong quá trình hiển thị, và có thể lâu hơn nếu bị sao chép.

### 3.2. Tránh mô tả quá mơ hồ

| Mô tả yếu | Vì sao khó chấm điểm | Mô tả tốt hơn |
| --- | --- | --- |
| “Rò rỉ dữ liệu” | Không nêu nguồn, loại dữ liệu, người nhận và hậu quả | “API xuất đơn cho phép truy cập chéo tài khoản, làm lộ địa chỉ giao và số điện thoại khách khác” |
| “Vi phạm privacy” | Gộp kết luận pháp lý với kịch bản tác động | “Người dùng không được biết việc chia sẻ sự kiện cho nhà quảng cáo trước khi quá trình gửi bắt đầu, làm mất cơ hội lựa chọn phù hợp” |
| “AI rủi ro cao” | Không có mục đích, dữ liệu và hệ quả | “Mô hình chấm điểm dựa trên dữ liệu cũ có thể phân loại sai người học và tự động hạn chế quyền tham gia chương trình” |
| “Vendor có vấn đề” | Không nêu luồng dữ liệu và điểm kiểm soát | “Nhà cung cấp nhận toàn bộ cuộc trò chuyện hỗ trợ và dùng cho mục đích huấn luyện riêng ngoài phạm vi đã xác định” |

### 3.3. Một hoạt động có thể tạo nhiều kịch bản

Ví dụ SDK phân tích có ít nhất ba kịch bản khác nhau:

1. **Thu trước khi có điều kiện xử lý**: SDK khởi tạo và gửi metadata trước khi người dùng thực hiện lựa chọn cần thiết.
2. **Chia sẻ vượt dữ liệu cần thiết**: Payload có ID thiết bị và URL chứa thông tin riêng tư mà mục đích đo lỗi không cần.
3. **Lưu hoặc sử dụng tiếp ở bên nhận**: Dữ liệu được giữ quá hạn hoặc dùng cho lập hồ sơ ngoài phạm vi được đánh giá.

Không nên gộp cả ba thành một dòng “Rủi ro SDK – cao”: xác suất xảy ra, bên chịu trách nhiệm, cách kiểm soát và hậu quả có thể khác đáng kể.

## 4. Hai trục đánh giá: likelihood và impact

### 4.1. Khả năng xảy ra (likelihood)

**Likelihood** trả lời:

> “Trong bối cảnh, thời hạn và điều kiện đang đánh giá, có cơ sở đến mức nào để cho rằng kịch bản bất lợi này sẽ xảy ra?”

Nó mô tả khả năng **một kịch bản cụ thể xảy ra**, chứ không phải mức độ đáng sợ của kịch bản.

Ví dụ:

- Quyền đọc dữ liệu của đối tác được cấu hình quá rộng và API không có kiểm tra phân quyền → khả năng truy cập ngoài phạm vi có thể cao nếu luồng được sử dụng thường xuyên.
- Dữ liệu đã được giảm định danh và chỉ truy cập qua quy trình kiểm duyệt nhiều lớp → khả năng lộ danh tính có thể thấp hơn nếu kiểm soát được xác minh.
- Chế độ công khai là mặc định cho mọi tài khoản → sự kiện “hiển thị ngoài nhóm dự kiến” có thể gần chắc chắn **nếu người ngoài có thể truy cập**.

**Lưu ý:** Tần suất hoạt động không tự đồng nghĩa xác suất gây hại. Ví dụ một tính năng được gọi mỗi ngày nhưng có phân quyền đúng và không thu quá mức có thể có likelihood thấp cho một kịch bản rò rỉ cụ thể.

### 4.2. Mức độ ảnh hưởng (impact/severity)

**Impact** trả lời:

> “Nếu kịch bản xảy ra, cá nhân hoặc nhóm người có thể chịu những hậu quả nào, nghiêm trọng đến đâu và khó khắc phục ra sao?”

Ví dụ:

- Sự cố hiển thị nhầm một tên hiển thị không liên hệ đến thông tin nhạy cảm có thể có mức ảnh hưởng khác sự cố lộ địa chỉ nhà của người có nguy cơ bị bạo lực.
- Việc mô hình suy luận sai để gợi ý một bài học thường có tác động khác việc dùng kết quả đó để từ chối cơ hội nghề nghiệp một cách tự động.
- Việc một dữ liệu đã được sao chép và công khai trên Internet có thể khó đảo ngược hơn lỗi chỉ xuất hiện trong một phiên truy cập nội bộ, ngay cả khi nguồn dữ liệu ban đầu giống nhau.

### 4.3. Đừng nhập nhằng hai trục

| Phát biểu | Thuộc trục nào? | Vì sao |
| --- | --- | --- |
| “SDK chạy ở mọi phiên và tự truyền dữ liệu” | Likelihood của sự kiện truyền dữ liệu | Tăng tần suất/cơ hội sự kiện |
| “Trường dữ liệu tiết lộ tình trạng sức khỏe của trẻ em” | Impact | Làm hậu quả có thể nghiêm trọng hơn |
| “Chỉ hai quản trị viên được xem, có log và phân quyền” | Chủ yếu likelihood | Có thể làm giảm khả năng truy cập trái phép, nếu đã xác minh |
| “Người bị ảnh hưởng có thể mất việc vì điểm đánh giá sai” | Impact | Diễn đạt hậu quả |
| “Quy trình đã có ba sự cố tương tự trong kỳ gần đây” | Bằng chứng cho likelihood | Gợi ý khả năng tái diễn, cần xem cùng điều kiện |
| “Dữ liệu có thể bị lưu lại hoặc lan truyền ngoài khả năng thu hồi” | Impact và yếu tố tiếp diễn | Làm hậu quả kéo dài; cũng cần xem khả năng sao chép trong kịch bản |

Một yếu tố có thể ảnh hưởng cả hai trục. Khi đó, hãy **giải thích cơ chế tác động riêng** để tránh đếm hai lần cùng một lý do.

### 4.4. Kịch bản, biến cố và hậu quả phải phân biệt

Đối với kịch bản truy cập sai hồ sơ:

1. **Biến cố kỹ thuật:** API thiếu kiểm tra quyền truy cập theo đối tượng.
2. **Sự kiện tiếp xúc dữ liệu:** Một người không có quyền xem hồ sơ của tài khoản khác.
3. **Hậu quả với cá nhân:** Có thể bị lộ nơi ở, quấy rối hoặc mất bí mật.

Nếu likelihood được chấm cho **bước 2**, impact nên chấm cho **hậu quả có điều kiện khi bước 2 xảy ra**. Nếu likelihood chỉ tính lỗi kỹ thuật ở bước 1 nhưng impact lại tính hậu quả tệ nhất của việc phát tán toàn bộ dữ liệu, kết quả có thể bị lệch vì hai điểm không nói về cùng kịch bản.

## 5. Thời hạn và phạm vi quyết định likelihood

### 5.1. Không có likelihood “trong chân không”

Phải ghi **khoảng thời gian và đơn vị xem xét**, ví dụ:

- Trong 12 tháng tiếp theo khi tính năng đang hoạt động.
- Trong một đợt chiến dịch kéo dài 30 ngày.
- Trong giai đoạn chuyển đổi nhà cung cấp, với một lần import dữ liệu.
- Trong toàn bộ vòng đời lưu dữ liệu của một dịch vụ đã xác định.

Một rủi ro hiếm trong một lần xử lý có thể khác rủi ro tích lũy sau hàng triệu lần xử lý. Nhưng không được biến những cơ hội lặp lại thành xác suất số học chính xác nếu không có mô hình và dữ liệu phù hợp.

### 5.2. Phân biệt mức độ tiếp xúc và xác suất sự kiện

**Mức độ tiếp xúc (exposure)** gồm số lần hoạt động, số người có thể truy cập, số điểm chia sẻ, số nguồn dữ liệu và thời gian mở quyền. Exposure có thể làm tăng cơ hội kịch bản xảy ra.

**Xác suất sự kiện** còn phụ thuộc sai sót, kiểm soát, động cơ tác nhân, cấu hình, bối cảnh và khả năng bị khai thác. Do đó:

- “Có 10.000 người dùng” không tự suy ra khả năng sai quyền ở mức 5.
- “Chỉ có 10 người dùng” không tự suy ra khả năng thấp nếu chính tính năng mặc định chia sẻ dữ liệu cho người khác.
- “Chưa từng bị báo cáo sự cố” không chứng minh likelihood thấp khi hệ thống thiếu khả năng phát hiện.

### 5.3. Tính định lượng khi có dữ liệu đáng tin cậy

Nếu có số liệu về số lần truy cập, sự cố, cấu hình và mẫu điều tra đủ tốt, có thể ước lượng xác suất hoặc tần suất bằng phương pháp thích hợp. Tuy nhiên phải nêu:

1. Kịch bản và định nghĩa “sự kiện xảy ra”.
2. Mẫu quan sát, khoảng thời gian và độ bao phủ.
3. Sai lệch ghi nhận hoặc khả năng bỏ sót.
4. Thay đổi kiến trúc hoặc kiểm soát khiến dữ liệu lịch sử kém đại diện.
5. Khoảng bất định, không trình bày một tỷ lệ giả chính xác.

Trong thực hành thông thường, thang định tính được hiệu chuẩn tốt có thể hữu ích hơn một số phần trăm không có nguồn.

## 6. Những yếu tố làm likelihood thay đổi

### 6.1. Kiến trúc và điểm tiếp xúc

Các câu hỏi:

- Dữ liệu được truy cập qua bao nhiêu API, dashboard, SDK, kho và luồng export?
- Có điểm truy cập công khai hoặc quyền đọc rộng không?
- Một tài khoản có thể truy cập hồ sơ của người khác vì thiếu kiểm tra theo bản ghi/tenant không?
- Dữ liệu có được gửi định kỳ tới nhiều nhà cung cấp không?
- Có bản sao ngoài kho chính như log, queue, cache hoặc tệp thủ công không?

Mỗi nơi mở thêm có thể tạo cơ hội xảy ra kịch bản, nhưng **số lượng hệ thống là yếu tố**, không phải kết luận likelihood tự động.

### 6.2. Quy trình và lỗi con người

- Nhân viên thường xuyên export tệp bằng tay hay dùng luồng tự động có kiểm soát?
- Có đối chiếu người nhận trước khi gửi không?
- Có giới hạn dữ liệu trong tệp, thời hạn chia sẻ và quyền tải không?
- Nhân viên có thể thay đổi một lựa chọn quyền riêng tư cho nhiều người mà không được phê duyệt không?
- Có áp lực thời gian hoặc công việc dễ dẫn đến lỗi lặp lại không?

Sai sót con người là nguồn rủi ro cần kiểm soát bằng thiết kế, **không chỉ nhắc nhở đào tạo**.

### 6.3. Mục đích và cách xử lý dự kiến

Đối với những sự kiện xảy ra **đúng theo thiết kế**, không nên đánh giá likelihood như khả năng hacker xâm nhập. Ví dụ hệ thống mặc định gửi sự kiện quảng cáo khi khởi tạo sẽ có likelihood rất cao cho sự kiện **gửi dữ liệu**, dù chưa có sự cố bảo mật.

Nếu kịch bản là “cá nhân chịu phân biệt đối xử do suy luận từ dữ liệu”, likelihood cần xem cả **khả năng tạo suy luận, khả năng dùng suy luận trong quyết định và điều kiện để hậu quả xảy ra**.

### 6.4. Lịch sử sự cố, kiểm thử và phát hiện

Số sự cố được ghi nhận có thể hỗ trợ nhận định, nhưng phải đặt câu hỏi:

- Có theo dõi các luồng thật sự liên quan không?
- Sự cố có bị báo cáo thiếu do thiếu kênh tiếp nhận không?
- Có kiểm tra trước/sau khi thay đổi SDK, quyền và schema không?
- Kiểm soát được mô tả trong tài liệu đã thực sự vận hành chưa?
- Nhà cung cấp có cung cấp bằng chứng hoặc báo cáo liên quan không?

**Không có bằng chứng về sự cố** khác với **có bằng chứng rằng nguy cơ được kiểm soát hiệu quả**.

### 6.5. Thay đổi theo thời gian

Likelihood có thể tăng sau khi:

- Mở rộng nhóm người dùng hoặc khu vực địa lý.
- Tăng mức truy cập của đối tác.
- Chuyển từ dữ liệu tổng hợp sang dữ liệu nhận diện.
- Cập nhật SDK hoặc mở thêm endpoint.
- Giảm nhân sự kiểm tra thủ công hoặc bỏ bước phê duyệt.
- Kéo dài thời hạn lưu hoặc cho phép tái sử dụng dữ liệu lịch sử.

Đánh giá chỉ đúng cho **phạm vi và thời điểm đã xác định**; phải rà soát lại khi điều kiện thay đổi.

## 7. Những yếu tố quyết định impact đối với cá nhân

### 7.1. Loại thông tin và ngữ cảnh nhạy cảm

Thông tin sức khỏe, đời sống riêng, tài chính, trẻ em, vị trí chính xác, quan hệ cá nhân và những nhóm dữ liệu đặc thù có thể dẫn đến hậu quả lớn. Nhưng impact không thể chỉ được xác định từ nhãn “nhạy cảm/không nhạy cảm”.

Ví dụ tên và lịch làm việc của một cá nhân đang bị đe dọa có thể gây rủi ro thể chất đáng kể, dù mỗi trường riêng lẻ không nhất thiết thuộc nhóm đặc biệt theo luật.

### 7.2. Khả năng nhận diện, liên kết và suy luận

Một mã định danh giả hoặc pseudonym vẫn có thể liên kết lại cá nhân khi tồn tại khóa ánh xạ, dữ liệu giao dịch hoặc hành vi đặc trưng. Việc kết hợp dữ liệu từ nhiều nguồn có thể tiết lộ thông tin không xuất hiện trong bất kỳ trường đơn lẻ nào.

Chỉ khi dữ liệu đã được ẩn danh một cách thực chất và đúng điều kiện thì mức ảnh hưởng từ việc nhận diện lại mới có thể khác. Không tự chấm impact thấp vì bỏ tên hoặc dùng hàm băm.

### 7.3. Hậu quả hữu hình và vô hình

| Hậu quả | Ví dụ |
| --- | --- |
| Mất tài chính | Kẻ xấu dùng thông tin bị lộ để lừa đảo hoặc giả mạo |
| Tổn hại thể chất | Tiết lộ nơi trú ẩn hoặc hành trình của người đang bị đe dọa |
| Tổn hại tâm lý và danh tiếng | Công khai dữ liệu riêng tư gây xấu hổ, lo âu hoặc quấy rối |
| Phân biệt đối xử | Hồ sơ suy luận khiến cá nhân bị phân loại bất lợi |
| Mất tự chủ | Bị theo dõi chi tiết, không hiểu hoặc không kiểm soát cách dùng dữ liệu |
| Xâm phạm quyền | Không thể thực hiện quyền truy cập, xóa hoặc phản đối do dữ liệu đã lan đến nhiều bên |
| Hạn chế cơ hội | Bị từ chối học tập, việc làm hoặc dịch vụ do kết quả sai hoặc sử dụng ngoài kỳ vọng |
| Chilling effect | Người dùng né tránh tìm kiếm, học tập hoặc thể hiện quan điểm vì lo bị giám sát |

Không cần chứng minh một hậu quả đã xảy ra để đánh giá **rủi ro có thể xảy ra**. Tuy nhiên hậu quả giả định phải **hợp lý theo bối cảnh**, không tự động viện dẫn tình huống tệ nhất mà không giải thích con đường dẫn đến nó.

### 7.4. Thời gian, phạm vi và khả năng khôi phục

Impact thường cao hơn nếu:

- Dữ liệu bị phát tán công khai và dễ sao chép.
- Thông tin có thể được dùng lâu dài để theo dõi hoặc gắn nhãn.
- Hậu quả khó đảo ngược như mất cơ hội hoặc tiết lộ bí mật.
- Cá nhân khó phát hiện hoặc khó thực hiện quyền vì nhiều bên nhận.
- Một sai lệch ảnh hưởng quyết định quan trọng trong thời gian dài.

Ngược lại, một hiển thị sai được phát hiện tức thì, ít người thấy, không có bản sao và có cơ chế sửa hiệu quả có thể giảm hậu quả, **nếu các điều kiện đó được xác minh**.

### 7.5. Quy mô và nhóm dễ bị tổn thương

Cần xem **số người có thể bị ảnh hưởng** và **mức độ tổn hại có thể xảy ra đối với từng người hoặc nhóm đáng chú ý**. Quy mô lớn có thể làm tổng tác động xã hội cao, nhưng **không được làm mờ hậu quả rất nặng đối với một nhóm nhỏ**.

Ví dụ:

- Một cá nhân có nguy cơ bị bạo lực khi lộ địa chỉ có thể có impact rất nghiêm trọng.
- Một lỗi mặc định chia sẻ ảnh hưởng hàng trăm nghìn người có thể gây hậu quả lan rộng dù từng trường dữ liệu có độ nhạy cảm thấp hơn.
- Dữ liệu trẻ em, nhân viên trong quan hệ lệ thuộc hoặc người khó thực hiện quyền có thể đòi hỏi đánh giá tác động theo bối cảnh riêng.

### 7.6. Quyền và tự do, không chỉ tổn thất có thể đo tiền

Một cá nhân có thể không mất tiền nhưng vẫn bị theo dõi trái kỳ vọng, mất tự chủ hoặc chịu áp lực không đáng có. Đánh giá impact phải ghi nhận những loại thiệt hại này thay vì chỉ định lượng hóa chi phí trực tiếp.

## 8. Cách xây thang likelihood có neo rõ

Một tổ chức có thể dùng thang **1–5** khi chưa có mô hình xác suất đáng tin cậy. Mục tiêu không phải ép người đánh giá đoán một con số, mà là tạo **ngôn ngữ chung** cho các nhóm sản phẩm, kỹ thuật, pháp lý và quyền riêng tư.

Ví dụ cho **khoảng đánh giá 12 tháng**, với lưu ý phải điều chỉnh theo loại hoạt động và bối cảnh:

| Điểm | Mức định tính | Neo mô tả minh họa | Bằng chứng cần xem |
| ---: | --- | --- | --- |
| **1** | Rất khó xảy ra | Kịch bản có cơ chế rõ nhưng đòi hỏi nhiều điều kiện ít gặp; có kiểm soát đã thử nghiệm, không thấy con đường khả thi thông thường | Thiết kế, kiểm thử, lịch sử và độ bao phủ giám sát |
| **2** | Khó xảy ra | Có đường dẫn khả thi nhưng exposure tương đối hạn chế; nhiều điều kiện độc lập phải đồng thời xuất hiện | Tần suất, điểm truy cập, tính hiệu lực của biện pháp |
| **3** | Có thể xảy ra | Kịch bản có thể phát sinh trong hoạt động bình thường hoặc khi có sai sót hợp lý; bằng chứng hỗn hợp/chưa đủ | Quan sát vận hành, mẫu lỗi, kiểm thử và độ bất định |
| **4** | Dễ xảy ra | Cơ hội tiếp xúc cao, kiểm soát yếu hoặc có dấu hiệu lặp lại; chỉ cần ít điều kiện thuận lợi | Sự cố gần đây, cấu hình, exposure và xác minh |
| **5** | Gần như chắc chắn | Sự kiện bất lợi là hành vi mặc định/định kỳ của thiết kế hoặc đã liên tục xảy ra trong phạm vi đánh giá | Log, request, cấu hình sản phẩm, bằng chứng trực tiếp |

### 8.1. Không gắn phần trăm tùy ý cho điểm

Không nên tuyên bố điểm 3 bằng “50%” hoặc điểm 4 bằng “80%” nếu tổ chức chưa định nghĩa và kiểm chứng các khoảng xác suất. Thang trên là **thứ bậc định tính**, không có khoảng cách toán học bảo đảm giữa các mức.

Nếu có dữ liệu xác suất đáng tin cậy, một phương pháp khác có thể dùng các ngưỡng định lượng được hiệu chuẩn. Phải mô tả **định nghĩa biến cố, thời hạn và nguồn dữ liệu** để người đánh giá khác có thể lặp lại.

### 8.2. Chọn likelihood từ một kịch bản cụ thể

Giả sử trang học tập **công khai tiến độ mọi người theo mặc định**:

- Nếu kịch bản là “tiến độ được hiển thị công khai cho người không thuộc nhóm dự kiến”, likelihood có thể đạt **5** theo cơ chế mặc định đã được xác nhận.
- Nếu kịch bản là “người học mất cơ hội việc làm vì người ngoài xem tiến độ”, likelihood **không tự là 5**. Cần đánh giá thêm khả năng người xem là bên ra quyết định và việc dữ liệu dẫn đến hậu quả đó.

Hai kịch bản khác nhau phải có điểm likelihood khác nhau. Cách viết chính xác **điều gì được coi là sự kiện bất lợi** là điều kiện để chấm điểm có nghĩa.

## 9. Cách xây thang impact có neo rõ

Ví dụ một thang **1–5** hướng tới hậu quả đối với cá nhân, độc lập với thiệt hại của tổ chức:

| Điểm | Mức tác động | Neo mô tả minh họa |
| ---: | --- | --- |
| **1** | Rất nhẹ | Bất tiện nhỏ, ít dữ liệu, thời gian ngắn, không có hậu quả đáng kể và có thể khắc phục dễ dàng |
| **2** | Nhẹ | Có xáo trộn quyền kiểm soát hoặc khó chịu có thể nhận thấy, phạm vi hẹp, tác động thường có thể khắc phục |
| **3** | Đáng kể | Có nguy cơ tổn hại thực chất đến bí mật, danh tiếng, tự chủ, quyền hoặc một lợi ích cụ thể; có thể cần can thiệp để khắc phục |
| **4** | Nghiêm trọng | Có thể gây thiệt hại lớn, kéo dài hoặc khó đảo ngược như lộ thông tin rất riêng tư, bị phân biệt đối xử hoặc mất cơ hội quan trọng |
| **5** | Rất nghiêm trọng | Có thể gây tổn hại đặc biệt nặng, lâu dài hoặc khó khắc phục, ví dụ nguy cơ an toàn thể chất, hậu quả nghiêm trọng tới quyền/tự do của nhóm dễ bị tổn thương |

### 9.1. Không dùng số người làm đại diện duy nhất cho impact

Một sự kiện ảnh hưởng một người nhưng gây nguy hiểm nghiêm trọng **không được tự động chấm nhẹ**. Ngược lại, số lượng lớn người có thể làm tăng mức ưu tiên ứng phó ngay cả khi điểm impact cá nhân ở mức trung bình.

Có thể ghi hai trường riêng:

- **Mức hậu quả đối với nhóm cá nhân có thể bị ảnh hưởng nặng nhất một cách hợp lý**.
- **Phạm vi người liên quan**, cùng ước lượng số lượng hoặc nhóm đặc thù.

Tránh dùng giả định cực đoan không có cơ sở để chọn impact 5 cho mọi tình huống, nhưng cũng tránh lấy mức tác động trung bình của số đông để che khuất một nhóm chịu thiệt hại lớn.

### 9.2. Tác động có thể không còn đảo ngược sau khi “đã xóa”

Nếu thông tin nhạy cảm bị người ngoài tải xuống, việc xóa bản gốc giúp giảm tiếp diễn nhưng **không chắc thu hồi được bản đã sao chép**. Khi chấm impact, cần xét hậu quả còn kéo dài và biện pháp có thể làm giảm hoặc không làm giảm chúng.

### 9.3. Nhiều loại hậu quả trong một kịch bản

Không cộng tùy tiện impact về danh tiếng + tài chính + tâm lý thành số lớn hơn thang điểm. Hãy mô tả **từng loại hậu quả**, chọn mức nghiêm trọng có căn cứ theo quy tắc đánh giá đã phê duyệt và nêu rõ logic. Có thể dùng nhiều chiều impact bổ sung nếu hệ thống quản trị cần, nhưng phải giải thích cách kết hợp.

## 10. Ma trận likelihood × impact: công cụ ưu tiên, không phải định luật

Một cách đơn giản để đưa các đánh giá định tính vào danh sách ưu tiên là tính **điểm minh họa = L × I**, với L và I là các mức 1–5 đã được giải thích bằng bằng chứng.

| L \ I | **1** | **2** | **3** | **4** | **5** |
| ---: | ---: | ---: | ---: | ---: | ---: |
| **1** | 1 | 2 | 3 | 4 | 5 |
| **2** | 2 | 4 | 6 | 8 | 10 |
| **3** | 3 | 6 | 9 | 12 | 15 |
| **4** | 4 | 8 | 12 | 16 | 20 |
| **5** | 5 | 10 | 15 | 20 | 25 |

Một tổ chức có thể **quy ước nội bộ để sàng lọc**:

| Khoảng điểm mẫu | Mức ưu tiên vận hành minh họa | Hành động thường cần xem xét |
| --- | --- | --- |
| 1–4 | Theo dõi | Ghi hồ sơ, duy trì kiểm soát và rà soát khi thay đổi |
| 5–9 | Rà soát | Xem khả năng giảm dữ liệu/tiếp xúc, xác nhận owner và kiểm thử |
| 10–16 | Ưu tiên cao | Đánh giá chuyên sâu, biện pháp giảm rủi ro, phê duyệt và theo dõi |
| 17–25 | Cần xử lý khẩn cấp theo quy chế nội bộ | Cân nhắc dừng/phân kỳ triển khai và leo thang đến cấp chịu trách nhiệm |

Các khoảng trên **không phải chuẩn pháp lý, không tự kích hoạt hoặc loại trừ DPIA và không phải ngưỡng để được phép xử lý**. Chúng chỉ giúp nhóm thảo luận theo quy tắc nhất quán.

### 10.1. Giới hạn của phép nhân mức thứ bậc

**Điểm 4 không gấp đôi điểm 2 về xác suất hoặc tác động** khi thang 1–5 là thứ bậc định tính. Do đó điểm L×I là **chỉ số ưu tiên**, không phải giá trị tiền tệ, xác suất thật hay thước đo khách quan có độ chính xác tuyệt đối.

Hai kịch bản có thể cùng điểm 10 nhưng rất khác nhau:

- **L = 2, I = 5**: biến cố khó xảy ra nhưng hậu quả rất nghiêm trọng.
- **L = 5, I = 2**: biến cố gần chắc chắn nhưng hậu quả nhẹ.

Không xử lý hai kịch bản như nhau chỉ vì cùng số 10. Kịch bản tác động 5 có thể cần **leo thang riêng dù likelihood thấp**, tùy tiêu chí rủi ro và nghĩa vụ pháp lý.

### 10.2. Nguyên tắc vượt ngưỡng

Ngoài ma trận, có thể đặt các dấu hiệu cần đánh giá chuyên sâu như:

- Có khả năng gây thiệt hại rất nghiêm trọng đối với một nhóm người.
- Dùng dữ liệu rất nhạy cảm hoặc thông tin trẻ em trong bối cảnh rủi ro.
- Theo dõi hành vi hoặc vị trí diện rộng và kéo dài.
- Quyết định tự động có tác động đáng kể.
- Phát hiện luồng chia sẻ ngoài mục đích hoặc điều kiện xử lý chưa đáp ứng.
- Không đủ thông tin để biết người nhận và rủi ro còn lại.

Các dấu hiệu này **không tạo một ngưỡng luật chung**; chúng là cơ chế kiểm soát để tránh ma trận làm lu mờ nguy cơ quan trọng.

### 10.3. Không tính tổng điểm như tính tổng chi phí

Không cộng L×I của các kịch bản khác nhau thành “tổng rủi ro = 88” rồi diễn giải như một đại lượng có ý nghĩa tuyệt đối. Có thể thống kê số rủi ro theo mức, theo mục đích hoặc theo người sở hữu, nhưng phải giữ kịch bản và phương pháp chấm riêng để không bóp méo thứ tự ưu tiên.

## 11. Rủi ro vốn có, kiểm soát hiện hữu và rủi ro còn lại

### 11.1. Ba tầng cần phân biệt

1. **Rủi ro vốn có (inherent risk):** Kịch bản trong bối cảnh hoạt động dự kiến, trước khi tính đến những biện pháp kiểm soát cụ thể đang được đánh giá. Phải nêu giả định để không tạo khái niệm “không có bất kỳ bảo vệ nào” phi thực tế.
2. **Kiểm soát hiện hữu/đề xuất:** Biện pháp giảm khả năng xảy ra, hậu quả hoặc cả hai, kèm bằng chứng vận hành.
3. **Rủi ro còn lại (residual risk):** Đánh giá sau khi tính đến **những kiểm soát thực sự đã triển khai và được xác minh**.

Biện pháp **đang lên kế hoạch** không nên tự trừ vào rủi ro còn lại của hệ thống đang vận hành. Có thể ghi thêm **mức dự kiến sau cải tiến** để lập kế hoạch, nhưng phải tách khỏi trạng thái hiện tại.

### 11.2. Kiểm soát tác động đến trục nào?

| Biện pháp | Tác động có thể có | Điều phải xác minh |
| --- | --- | --- |
| Phân quyền theo bản ghi/tenant | Giảm likelihood truy cập trái phép | Kiểm thử các quyền chéo, luồng service account |
| Không thu trường không cần | Có thể giảm impact nếu xảy ra sự cố, đồng thời giảm exposure | Trường đã biến mất khỏi API, log, queue và vendor chưa? |
| Ẩn danh hóa thực chất | Có thể giảm hậu quả nhận diện cá nhân | Khả năng liên kết/tái nhận diện trong bối cảnh thực |
| Mã hóa lưu trữ và đường truyền | Giảm likelihood bên không có khóa đọc dữ liệu trong kịch bản phù hợp | Ai giữ khóa, quyền giải mã, log hoặc bản xuất rõ |
| Phân quyền theo mục đích | Giảm likelihood dùng lại ngoài phạm vi | Quyền, policy enforcement và audit |
| Giảm thời hạn lưu | Giảm exposure và hậu quả tích lũy theo thời gian | Bản sao backup, log và bên nhận đã tuân thủ chưa? |
| Thông báo/lựa chọn hợp lệ | Có thể giảm rủi ro mất tự chủ và tăng khả năng quyết định | Giao diện có thực chất, SDK có tôn trọng trạng thái không? |
| Cơ chế phát hiện và xử lý sự cố | Có thể giảm thời gian tồn tại sự cố và hậu quả | Khả năng phát hiện, khắc phục, phối hợp bên nhận |
| Kiểm thử công bằng và đánh giá chất lượng mô hình | Có thể giảm likelihood quyết định sai hoặc ảnh hưởng bất lợi | Dữ liệu, nhóm người, ngưỡng sai lệch và giám sát |

**Không phải mọi kiểm soát an ninh đều giải quyết nguy cơ privacy.** Mã hóa không giúp hạn chế một phân tích suy luận ngoài kỳ vọng nếu chính hệ thống được cấp quyền hợp lệ để giải mã và phân tích.

### 11.3. Ví dụ tính mức còn lại

Kịch bản: API quản lý đơn cho phép một tài khoản đọc địa chỉ của người khác do thiếu kiểm tra quyền theo đối tượng.

- **Trước kiểm soát:** L = 4, I = 4, điểm = 16 theo thang minh họa. Lý do L = 4: endpoint có lượt gọi thường xuyên và có bằng chứng đường truy cập sai quyền. Lý do I = 4: địa chỉ có thể làm lộ nơi ở trong bối cảnh đặc biệt nhạy cảm.
- **Kiểm soát được triển khai:** Kiểm tra quyền theo đơn ở server, giới hạn token, giảm trường API, test truy cập chéo tenant và giám sát các truy vấn bất thường.
- **Sau khi xác minh:** Có thể đánh giá lại L = 2, I = 3, điểm = 6 **chỉ nếu** kiểm soát thật sự giảm khả năng truy cập và phạm vi dữ liệu/ hậu quả. Nếu không giảm được hậu quả khi lộ địa chỉ, **I có thể vẫn là 4**, khiến điểm còn lại là 8.

Đây là số điểm học tập, **không dự báo xác suất thực tế** và không được sao chép làm kết luận cho một hệ thống chưa kiểm thử.

### 11.4. Không dùng điểm thấp để bỏ qua nghĩa vụ

Một hoạt động có thể đạt điểm nội bộ thấp nhưng vẫn phải có **mục đích phù hợp, cơ sở xử lý, thông báo minh bạch, quyền cá nhân, giới hạn lưu giữ hoặc thủ tục pháp lý**. Tuân thủ pháp luật và đánh giá rủi ro bổ trợ cho nhau; kết quả ma trận không tự cấp phép xử lý.

## 12. Độ bất định và chất lượng bằng chứng

### 12.1. Điểm số không thể chính xác hơn dữ liệu đầu vào

Hai nhóm cùng chấm L = 2 có thể dựa trên cơ sở rất khác:

- Nhóm A có kết quả kiểm thử truy cập chéo tài khoản, bản đồ API và báo cáo kiểm toán mới.
- Nhóm B chỉ nói “chưa thấy ai phàn nàn”.

Hai điểm L = 2 này **không có mức độ tin cậy tương đương**. Vì vậy hồ sơ rủi ro nên có ít nhất một trường về **mức tin cậy/độ bất định** và ghi rõ vì sao.

### 12.2. Ví dụ phân loại độ tin cậy

| Mức tin cậy trong kết luận | Nguồn bằng chứng minh họa | Hành động tiếp theo |
| --- | --- | --- |
| **Cao** | Đã quan sát hệ thống thật, test phù hợp, có log/đánh giá mới, phạm vi được kiểm chứng | Ghi bằng chứng và lịch rà soát |
| **Trung bình** | Có tài liệu và một phần test, nhưng còn một số giả định hoặc phụ thuộc chưa xác minh | Lên kế hoạch kiểm tra điểm còn thiếu |
| **Thấp** | Chủ yếu dựa trên lời kể, mô hình chưa hoàn tất, không rõ vendor, không có dữ liệu test | Không dùng điểm thấp để phê duyệt vội; ưu tiên thu thập bằng chứng |

Đây là thang minh họa, không phải tiêu chuẩn bắt buộc.

### 12.3. Những câu hỏi giúp nhận diện bất định

1. Có biết hệ thống gửi **trường dữ liệu nào trên thực tế** không?
2. Biết ai có quyền đọc, chia sẻ tiếp hoặc xuất dữ liệu không?
3. Có xác minh **dữ liệu đã xóa khỏi bản sao và bên nhận** không?
4. Dữ liệu lịch sử hoặc sự kiện đã được làm sạch/định danh lại ở những hệ thống khác không?
5. Có nghiên cứu về tác động với nhóm bị ảnh hưởng, hay chỉ suy từ ý kiến nội bộ?
6. Có kiểm tra cấu hình sản phẩm sau khi cập nhật phiên bản không?
7. Có biến động làm dữ liệu quan sát cũ không còn đại diện không?
8. Có phản biện độc lập với đánh giá của nhóm đề xuất tính năng không?

### 12.4. Khi không đủ bằng chứng thì làm gì?

Không tự động chọn L = 1 vì “không có sự cố”, cũng không tự động chọn L = 5 như hình phạt cho việc thiếu dữ liệu. Nên:

- Ghi **chưa xác định/độ tin cậy thấp**.
- Dùng khoảng đánh giá hoặc các kịch bản nhạy cảm để hiểu kết luận có thể thay đổi thế nào.
- Yêu cầu test, rà soát hợp đồng hoặc giới hạn triển khai trước khi đưa ra quyết định.
- Nếu có nguy cơ rất nghiêm trọng, xem xét biện pháp phòng ngừa hoặc đánh giá chuyên sâu ngay cả khi khả năng chưa chắc chắn.

**Không rõ rủi ro không có nghĩa rủi ro bằng không.**

### 12.5. Chạy phân tích độ nhạy đơn giản

Giả sử impact được chấm 4 nhưng likelihood có thể là 2 hoặc 4 tùy quyền thực tế của vendor:

- Trường hợp kiểm soát đúng: điểm minh họa = 2 × 4 = 8.
- Trường hợp vendor có quyền đọc rộng: điểm minh họa = 4 × 4 = 16.

Việc cần ưu tiên **không phải chọn ngay một điểm trung bình 12** mà là xác minh quyền truy cập thật. Nếu quyết định phát hành thay đổi theo kết quả kiểm chứng này, đánh giá phải ghi **điều kiện chưa chắc chắn và tiêu chí để phê duyệt**.

## 13. Một quy trình đánh giá likelihood và impact có thể lặp lại

### Bước 1 — Xác định phạm vi hoạt động

Mô tả:

- Sản phẩm hoặc quy trình.
- Mục đích xử lý.
- Nhóm chủ thể dữ liệu.
- Loại, độ chi tiết, nguồn gốc và tuổi dữ liệu.
- Các thao tác thu, đọc, đối chiếu, lưu, chuyển, phân tích, công khai và xóa.
- Bên kiểm soát/xử lý/nhận dữ liệu, vị trí và hệ thống.
- Thời hạn đánh giá, ví dụ 12 tháng tiếp theo.

**Không cần lập danh sách mọi hệ thống trên thế giới** trước khi đánh giá. Nhưng phải đủ dữ kiện để người khác nhận ra đúng luồng và kịch bản.

### Bước 2 — Mô tả kịch bản bất lợi

Viết câu có **sự kiện, nhóm người và hậu quả**. Mỗi dòng rủi ro nên có một kịch bản đủ rõ để đánh giá các yếu tố likelihood và impact tương ứng.

Ví dụ, thay vì “AI privacy”, hãy viết:

> “Mô hình dự đoán tiến độ sử dụng các yếu tố về hoàn cảnh cá nhân không cần thiết, khiến người học bị xếp nhóm rủi ro và bị hạn chế cơ hội tham gia một chương trình mà không có khả năng sửa sai phù hợp.”

### Bước 3 — Đánh giá rủi ro vốn có

Xác định L và I với **điều kiện trước các kiểm soát cụ thể được đánh giá**, ghi lý do theo thang đã định nghĩa. Không dùng mục tiêu kinh doanh để ép đánh giá thấp.

### Bước 4 — Liệt kê kiểm soát và tình trạng thực tế

Phân biệt:

- Đang vận hành và có bằng chứng.
- Đã vận hành nhưng chưa kiểm thử hoặc thiếu bằng chứng.
- Đang triển khai.
- Mới được đề xuất.

Chỉ dùng kiểm soát hiệu lực đã xác minh để điều chỉnh đánh giá **rủi ro còn lại hiện tại**. Kế hoạch tương lai có thể tạo thêm cột “dự kiến sau cải tiến”.

### Bước 5 — Đánh giá lại L và I

Ghi rõ:

- Kiểm soát nào làm giảm cơ hội kịch bản xảy ra?
- Kiểm soát nào làm giảm hậu quả khi sự kiện vẫn xảy ra?
- Những hậu quả nào **không được giảm** bởi biện pháp?
- Còn rủi ro ở bên nhận, bản sao hoặc dữ liệu suy luận không?

### Bước 6 — Ghi độ tin cậy, rủi ro đặc biệt và quyết định

Nếu còn tác động rất cao, có người dễ bị tổn thương hoặc hoạt động thuộc trường hợp phải đánh giá chuyên sâu theo luật, **không dựa độc nhất vào ngưỡng L×I**. Chỉ định owner và người có thẩm quyền đánh giá.

### Bước 7 — Lập phương án xử lý

Các hướng có thể gồm **tránh hoạt động**, **giảm phạm vi/mục đích/dữ liệu**, **thay đổi thiết kế**, **bổ sung kiểm soát**, **giảm thời hạn lưu**, **tạm hoãn**, hoặc **chấp nhận rủi ro còn lại** khi thực sự được phép và có quyết định phù hợp. Chia sẻ rủi ro qua hợp đồng/bảo hiểm **không chuyển hết hậu quả đối với cá nhân hoặc xóa nghĩa vụ của tổ chức**.

### Bước 8 — Theo dõi, thông báo và rà soát

Đánh giá không kết thúc ở cuộc họp:

- Kiểm tra yêu cầu và kiểm soát đã được triển khai.
- Đối chiếu thông báo và lựa chọn thực tế của người dùng.
- Theo dõi sự cố, gần xảy ra sự cố, phản hồi hoặc khiếu nại.
- Rà soát khi thay vendor, SDK, mục đích, nhóm dữ liệu, quyền truy cập hoặc retention.

### 13.1. Sơ đồ quy trình

~~~mermaid
flowchart TD
    A[Chọn hoạt động và phạm vi thời gian] --> B[Lập bản đồ dữ liệu, mục đích, chủ thể và bên nhận]
    B --> C[Viết kịch bản sự kiện và hậu quả cụ thể]
    C --> D[Đánh giá likelihood và impact vốn có]
    D --> E[Liệt kê kiểm soát và bằng chứng]
    E --> F[Đánh giá rủi ro còn lại và độ tin cậy]
    F --> G{Có tác động đặc biệt hoặc nghĩa vụ đánh giá sâu?}
    G -- Có --> H[PIA/DPIA và thẩm định chuyên môn khi cần]
    G -- Không --> I[Quyết định xử lý, owner và mốc kiểm tra]
    H --> I
    I --> J{Kiểm soát đã triển khai và được xác minh?}
    J -- Chưa --> K[Giảm phạm vi, trì hoãn hoặc bổ sung kiểm soát]
    K --> E
    J -- Rồi --> L[Giám sát và rà soát khi thay đổi]
    L --> B
~~~

Sơ đồ là **khung vận hành**, không thể thay thế điều kiện bắt buộc, tham vấn hoặc quyết định chuyên môn theo luật.

## 14. Ví dụ xuyên suốt: phân tích học tập và công khai thành tích

Giả sử một ứng dụng có 50.000 người học. Con số này chỉ là **giả định để thực hành**, không phải dữ liệu của một dịch vụ thật. Ứng dụng lưu tiến độ của từng người và muốn thêm tính năng công khai bảng thành tích.

### 14.1. Mô tả xử lý ban đầu

**Mục đích hiện tại:** Người học tự xem tiến độ và tiếp tục khóa học.

**Dữ liệu:** Mã tài khoản, khóa học, thời điểm hoàn thành, tên hiển thị.

**Người truy cập:** Người học, một số vai trò hỗ trợ có quyền phù hợp.

**Điều kiện mới được đề xuất:** Mặc định tạo bảng xếp hạng theo tên thật và tiến độ, cho mọi người có liên kết truy cập.

### 14.2. Kịch bản R1 — Hiển thị ngoài kỳ vọng

> “Khi bảng thành tích được bật mặc định, tiến độ học và tên thật của người dùng có thể được xem bởi người không thuộc lớp, khiến họ mất kiểm soát việc công khai thông tin học tập và có nguy cơ bị đánh giá hoặc gây áp lực ngoài kỳ vọng.”

**L vốn có = 5** trong ví dụ vì sự kiện hiển thị xảy ra theo cấu hình mặc định, không cần xâm nhập.

**I vốn có = 3** theo giả định tác động đáng kể đến quyền riêng tư và danh tiếng của một nhóm người; **có thể cao hơn** nếu có hoàn cảnh đặc biệt làm việc lộ thành tích gây hậu quả nghiêm trọng.

**Điểm minh họa: 5 × 3 = 15.** Nhãn nội bộ là ưu tiên cao theo ngưỡng của phần 10, nhưng **không tự kết luận bất hợp pháp hoặc bắt buộc DPIA**.

### 14.3. Chọn kiểm soát phù hợp

1. Mặc định **không công khai** hồ sơ học tập.
2. Phân biệt tên hiển thị với tên thật và chỉ dùng trường thật sự cần.
3. Giới hạn người xem theo nhóm/lớp được xác định khi phù hợp.
4. Nếu cho phép người dùng chủ động bật chia sẻ, mô tả rõ người xem, dữ liệu hiển thị và cơ chế thay đổi.
5. Kiểm tra quyền ở server, không chỉ ẩn đường dẫn trên UI.
6. Xác định thời hạn hiển thị, khả năng sao chép và xử lý khi người dùng tắt công khai.
7. Đánh giá cơ sở/điều kiện xử lý và nghĩa vụ minh bạch phù hợp trước khi phát hành.

### 14.4. Đánh giá sau thiết kế lại

Nếu chế độ riêng tư là mặc định, truy cập công khai chỉ xảy ra khi điều kiện phù hợp được đáp ứng, server có kiểm tra quyền và thử nghiệm chứng minh người ngoài không truy cập khi không có quyền:

- Likelihood của kịch bản “người ngoài xem ngoài phạm vi đã chọn” có thể giảm từ **5 xuống 2**, tùy bằng chứng.
- Impact nếu một lỗi vẫn khiến lộ tên và tiến độ có thể **giữ ở 3** nếu bản chất hậu quả không đổi.
- Điểm còn lại minh họa: **2 × 3 = 6**.

Tuy nhiên, nếu nhóm có hoàn cảnh dễ bị tổn thương đặc biệt, phải xem lại mức I. Nếu thông báo sai hoặc hệ thống vẫn tự gửi dữ liệu đến nhà cung cấp khác, kịch bản đó cần **dòng rủi ro riêng**, không được coi là đã xử lý chỉ nhờ bảng thành tích được giới hạn.

### 14.5. Phân biệt rủi ro và mục tiêu pháp lý

Một giao diện lựa chọn rõ hơn có thể làm giảm nguy cơ người dùng **không hiểu việc công khai**. Nhưng lựa chọn không tự làm cho một hoạt động phù hợp pháp luật nếu vẫn thu quá nhiều dữ liệu, không có căn cứ xử lý, hoặc dùng dữ liệu cho mục đích khác.

## 15. Ví dụ ma trận nhiều kịch bản của một dịch vụ

Bảng sau **hoàn toàn giả định**, dùng để thực hành cách tách likelihood, impact và lý do. Điểm không được sao chép vào một dự án thật nếu thiếu bằng chứng.

| ID | Kịch bản privacy | L | I | Điểm | Lý do chính |
| --- | --- | ---: | ---: | ---: | --- |
| R1 | Tiến độ học hiển thị công khai theo mặc định | 5 | 3 | 15 | Sự kiện theo thiết kế; tác động đến tự chủ và danh tiếng |
| R2 | API cho phép đọc tiến độ tài khoản khác | 3 | 4 | 12 | Có đường dẫn khả thi nhưng chưa xác minh khai thác; có thể lộ hồ sơ cá nhân |
| R3 | Log vị trí chính xác bị giữ lâu và dùng phân tích ngoài kỳ vọng | 4 | 4 | 16 | Dòng xử lý định kỳ, thông tin có thể suy luận thói quen riêng |
| R4 | Gói export dữ liệu sức khỏe gửi nhầm cho người ngoài | 2 | 5 | 10 | Cơ hội hiếm hơn nhưng hậu quả cá nhân có thể rất nghiêm trọng |
| R5 | Email tiếp thị vẫn gửi sau khi người dùng rút lại lựa chọn | 4 | 2 | 8 | Queue/batch có thể chưa đồng bộ; tác động thường hẹp nhưng quyền lựa chọn bị ảnh hưởng |
| R6 | Mô hình suy luận sai và tự động từ chối cơ hội học tập | 3 | 4 | 12 | Sai lệch/độ bất định mô hình, hậu quả đáng kể đối với cơ hội |

### 15.1. Đọc điểm đúng cách

**R4 điểm 10** không nên bị xem nhẹ chỉ vì thấp hơn R3 điểm 16; impact 5 đòi hỏi xem xét hậu quả đặc biệt và cơ chế ngăn/giao dữ liệu. Còn **R5 điểm 8** vẫn có thể có nghĩa vụ dừng xử lý, cập nhật consent hoặc phản hồi quyền của cá nhân bất kể nhãn nội bộ.

### 15.2. Dữ liệu gì cần có để chấm lại?

- R1: Kiểm tra cài đặt mặc định, đường dẫn công khai và lựa chọn người dùng.
- R2: Test truy cập chéo tài khoản/tenant và quyền của các endpoint.
- R3: Sơ đồ log, mức định danh, nơi lưu, thời hạn và quyền sử dụng.
- R4: Quy trình xác minh người yêu cầu, tệp tạm, quyền tải và kiểm tra người nhận.
- R5: Trạng thái lựa chọn qua các ứng dụng, queue, email provider và retry job.
- R6: Dữ liệu đánh giá mô hình, nhóm bị ảnh hưởng, mức tự động và cơ chế khiếu nại.

Không có một bộ test chung có thể xác minh cả sáu kịch bản.

## 16. Đánh giá impact của nhóm dễ bị tổn thương

### 16.1. Cùng một dữ liệu, hậu quả khác nhau

Giả sử một ứng dụng ghi địa điểm giao hàng hoặc điểm danh tham gia sự kiện:

- Với phần lớn người dùng, lộ một địa chỉ có thể gây phiền toái hoặc xâm phạm đời sống riêng tư.
- Với một người đang bị bạo lực hoặc theo dõi, lộ địa chỉ có thể tạo nguy cơ an toàn thể chất nghiêm trọng.
- Với một trẻ em hoặc người đang sống phụ thuộc vào bên khác, một bản ghi hành vi có thể làm tăng khả năng bị kiểm soát hoặc tổn hại theo bối cảnh.

Impact nên xem nhóm có khả năng chịu hậu quả nghiêm trọng **một cách có cơ sở và hợp lý**, không lấy tác động trung bình của số đông làm quyết định cuối.

### 16.2. Không cần suy đoán đặc điểm nhạy cảm của từng cá nhân

Đánh giá theo nhóm rủi ro có thể dùng **đặc điểm chung của dịch vụ và tình huống** mà không phải tự ý gắn nhãn nhạy cảm cho từng người. Ví dụ: một dịch vụ hỗ trợ người cần nơi trú ẩn cần đánh giá nguy cơ lộ địa điểm ở mức cao vì **bối cảnh dịch vụ**, không cần đoán ai đang gặp nguy hiểm.

### 16.3. Nêu giả định và giới hạn

Tránh những câu như “người dùng trẻ tuổi không quan tâm quyền riêng tư” hoặc “khách hàng đã đồng ý nên sẽ không bị ảnh hưởng”. Sự tự nguyện, hiểu biết, khả năng thực hiện quyền và hậu quả phụ thuộc thiết kế, quan hệ và pháp luật.

### 16.4. Quy mô không xóa tính nghiêm trọng của từng trường hợp

Một số phương pháp dùng số lượng cá nhân làm yếu tố mở rộng impact. Nếu áp dụng, cần giải thích nó **khác** đánh giá severity đối với từng người. Đừng để hệ thống tự tính impact bằng số người bị ảnh hưởng rồi hạ điểm những rủi ro ít người nhưng hậu quả rất lớn.

## 17. Phân tích rủi ro của lập hồ sơ và quyết định tự động

### 17.1. Vì sao khó chấm likelihood?

Một mô hình có thể cho kết quả dự đoán ở mỗi lần chạy, nhưng **sự kiện bất lợi** thường không phải “mô hình đã tạo điểm”. Sự kiện đáng đánh giá có thể là:

- Dự đoán không chính xác khiến người dùng bị xếp loại bất lợi.
- Mô hình suy luận thông tin cá nhân nhạy cảm ngoài mục đích.
- Một quyết định quan trọng được tự động áp dụng không có cơ chế kiểm tra phù hợp.
- Dữ liệu đầu vào bị sai và lỗi lan rộng tới nhiều dịch vụ.

Để chấm L, cần dữ liệu kiểm thử phù hợp về **độ sai, sự tiếp xúc của nhóm, điều kiện áp dụng quyết định và khả năng phát hiện/khắc phục**. Không coi tỷ lệ accuracy chung của mô hình là xác suất tác động bất lợi cho mọi người.

### 17.2. Impact của quyết định tự động

Tác động có thể từ một gợi ý bài học không phù hợp đến bị hạn chế cơ hội học tập, tiếp cận dịch vụ hoặc lợi ích đáng kể. Mức I phụ thuộc:

- Quyết định có tự động dẫn đến hậu quả hay chỉ là gợi ý?
- Cá nhân có thể hiểu, xem xét lại hoặc sửa dữ liệu không?
- Có nhóm nào chịu sai số cao hơn không?
- Hậu quả xảy ra một lần hay lặp lại dài hạn?
- Có kết hợp thông tin nhạy cảm, suy luận hoặc lịch sử không cần thiết không?

### 17.3. Kiểm soát phù hợp

- Dữ liệu đầu vào giới hạn theo mục đích.
- Kiểm tra chất lượng và sai lệch phù hợp cho nhóm chịu tác động.
- Phân biệt gợi ý với quyết định có tác động đáng kể.
- Cơ chế giải thích, kháng nghị/can thiệp của con người khi cần theo pháp luật.
- Giới hạn nhà cung cấp và việc dùng dữ liệu huấn luyện.
- Có khả năng sửa dữ liệu sai và rà soát lại kết quả.

**Không dùng một nhãn “AI rủi ro thấp” thay cho từng kịch bản và hậu quả.**

## 18. Vai trò bên nhận và nhà cung cấp trong hai trục

Một hệ thống có thể kiểm soát tốt dữ liệu gốc nhưng chuyển thông tin cho nhiều công cụ bên ngoài. Muốn đánh giá likelihood/impact, cần xem **đường đi sau khi chia sẻ**.

### 18.1. Những yếu tố tăng likelihood

- Nhà cung cấp có quyền rộng hơn nhu cầu xử lý.
- SDK tự thu metadata khi khởi tạo.
- Không biết nhà xử lý phụ hoặc nơi truy cập từ xa.
- Không có kiểm tra payload sau cập nhật phiên bản.
- Một tệp export được chuyển thủ công qua email nhiều lần.
- Không có đường dừng dữ liệu sau khi người dùng thay đổi lựa chọn.

### 18.2. Những yếu tố tăng impact

- Dữ liệu bao gồm nơi ở, sức khỏe hoặc thông tin riêng tư chi tiết.
- Nhà cung cấp có thể kết hợp dữ liệu từ nhiều nguồn.
- Không thể xác định bên nhận cuối hoặc khả năng chia sẻ tiếp.
- Tệp được lưu lâu, dễ sao chép và không có cơ chế thu hồi phù hợp.
- Cá nhân khó sử dụng quyền vì không biết dữ liệu đã đến đâu.

### 18.3. Thông báo đúng không thay thế kiểm soát

Việc công bố nhóm bên nhận và mục đích giúp tăng minh bạch, nhưng không tự làm **chia sẻ quá mức** trở nên hợp lý. Khi nhà cung cấp nhận nhiều trường hơn mức cần, ưu tiên **giảm dữ liệu ở nguồn**; nếu cần lựa chọn hoặc cơ sở xử lý theo luật, cũng phải đáp ứng điều kiện tương ứng.

### 18.4. Trách nhiệm và bằng chứng từ bên nhận

Một đánh giá cần:

1. Xác định vai trò controller/processor theo hoạt động.
2. Mô tả hợp đồng, phạm vi và mục đích xử lý.
3. Đối chiếu data contract với payload thật.
4. Xác minh quyền, nhà xử lý phụ và nơi xử lý.
5. Kiểm tra lưu giữ, xóa và hỗ trợ quyền cá nhân.
6. Theo dõi những thay đổi gây ảnh hưởng đến cả likelihood và impact.

Không dùng hợp đồng có câu “bảo mật dữ liệu” làm chứng cứ duy nhất để chấm L thấp.

## 19. Lưu giữ và xóa làm thay đổi rủi ro ra sao?

### 19.1. Retention kéo dài thời gian tiếp xúc

Một kho có dữ liệu nhận diện tích lũy nhiều năm tạo nhiều cơ hội rủi ro hơn một luồng chỉ giữ dữ liệu thật sự cần trong thời gian ngắn, trong những điều kiện khác tương đương. Nhưng **không có quy tắc tự động** rằng gấp đôi thời hạn sẽ gấp đôi likelihood.

Impact có thể tăng khi chuỗi dữ liệu dài hơn giúp suy luận thói quen hoặc tiết lộ các giai đoạn riêng tư trong cuộc sống.

### 19.2. Xóa và giới hạn dữ liệu có thể giảm hai trục

Ví dụ dữ liệu vị trí:

- Chỉ lưu vị trí gần đúng thay cho tọa độ chính xác có thể giảm **impact** của việc suy luận nơi ở.
- Không lưu dấu vết sau khi hoàn thành tính năng có thể giảm **exposure** và khả năng một kho lịch sử bị truy cập.
- Không chuyển cho công cụ quảng cáo làm mất cả một luồng rủi ro liên kết dữ liệu.

Đánh giá hiệu quả phải xem nơi dữ liệu còn tồn tại: **log, queue, cache, backup, nhà cung cấp và dữ liệu dẫn xuất**.

### 19.3. Dữ liệu đã lan truyền có thể khó phục hồi

Nếu thông tin đã được công khai hoặc chuyển cho nhiều bên, xóa ở nguồn không bảo đảm xóa mọi bản sao. Đây là lý do các kịch bản **phát tán công khai hoặc chia sẻ tiếp** thường cần xem xét impact về độ bền và khả năng đảo ngược hậu quả.

### 19.4. Quyền của cá nhân là một phần đánh giá

Nếu hệ thống không tra cứu được dữ liệu ở bên nhận hoặc không thể thực hiện yêu cầu hợp lệ, người dùng có thể mất khả năng kiểm soát. Đó là **một hậu quả privacy tự thân**, không chỉ là vấn đề vận hành ticket.

## 20. PIA/DPIA và các điều kiện đánh giá chuyên sâu

### 20.1. Đánh giá theo ma trận và DPIA có quan hệ gì?

**Privacy Impact Assessment (PIA)** là cách tiếp cận để nghiên cứu tác động đến quyền riêng tư trong thiết kế và vận hành. **Data Protection Impact Assessment (DPIA)** là thuật ngữ được quy định trong những khuôn khổ pháp lý nhất định với phạm vi và điều kiện cụ thể.

Ví dụ trong **GDPR Điều 35**, việc DPIA được đặt ra khi một loại hình xử lý, đặc biệt dùng công nghệ mới và xét bản chất, phạm vi, bối cảnh, mục đích, **có khả năng dẫn đến rủi ro cao đối với quyền và tự do của cá nhân**; luật và hướng dẫn liên quan có quy định bổ sung.

Không thể nói **“điểm 12 trở lên bắt buộc DPIA theo GDPR”** hoặc **“điểm 9 thì không phải DPIA”** chỉ từ ma trận minh họa của bài. Cần đánh giá tiêu chí pháp lý, đặc điểm hoạt động và các dấu hiệu rủi ro tương ứng.

### 20.2. Khi nào cần xem xét sâu hơn?

Một số tình huống thường đáng sàng lọc:

- Theo dõi hành vi hoặc vị trí trên quy mô đáng kể.
- Kết hợp nhiều nguồn dữ liệu để lập hồ sơ sâu.
- Xử lý thông tin rất nhạy cảm hoặc liên quan nhóm dễ bị tổn thương.
- Dùng quyết định tự động có tác động quan trọng đến cá nhân.
- Chuyển dữ liệu rộng cho nhiều bên hoặc khó kiểm soát mục đích dùng tiếp.
- Công khai thông tin cá nhân ngoài kỳ vọng.
- Xử lý dữ liệu trong bối cảnh quyền lực mất cân bằng.

Danh sách này **không phải tiêu chí luật chung đầy đủ**. Nó hỗ trợ sàng lọc, rồi đầu mối phù hợp quyết định theo luật.

### 20.3. Nội dung đánh giá sâu nên có

1. Mô tả có hệ thống hoạt động và mục đích xử lý.
2. Phân tích tính cần thiết, tương xứng và những phương án ít xâm lấn hơn.
3. Kịch bản rủi ro đối với quyền và tự do của cá nhân.
4. Likelihood/impact có lý do, giả định và độ bất định.
5. Biện pháp giảm thiểu, người thực hiện và bằng chứng hiệu lực.
6. Rủi ro còn lại, quyết định và cơ chế leo thang/tham vấn khi cần.
7. Kế hoạch giám sát, quyền chủ thể, bên nhận, lưu giữ và xóa.

Nếu đánh giá phát hiện xử lý có thể gây rủi ro cao **mà chưa có biện pháp giảm phù hợp**, cần xem nghĩa vụ tiếp theo hoặc tham vấn cơ quan có thẩm quyền trong những hệ thống luật có cơ chế như vậy; không dùng một chữ ký nội bộ để tự bỏ qua nghĩa vụ.

### 20.4. Điểm số không thay thế đánh giá tính hợp pháp

Một hoạt động có L = 1 và I = 1 nhưng thiếu cơ sở xử lý bắt buộc vẫn phải được khắc phục. Ngược lại, hoạt động có rủi ro cao không đồng nghĩa tự động bị cấm, mà có thể đòi hỏi điều kiện, kiểm soát, đánh giá hoặc quyết định chuyên môn cụ thể.

## 21. Chọn biện pháp xử lý dựa trên hai trục

Một số biện pháp chủ yếu làm **giảm likelihood**, một số làm **giảm impact** và một số giúp **tránh hẳn kịch bản**. Trước khi chọn công nghệ, nên hỏi rủi ro đến từ việc **xử lý dữ liệu có thực sự cần thiết hay không**.

### 21.1. Tránh kịch bản bằng cách không xử lý

Ví dụ đội sản phẩm muốn dùng vị trí chính xác liên tục để đề xuất khóa học theo thành phố. Nếu chỉ cần thông tin khu vực người dùng chọn, có thể **không thu vị trí liên tục**. Cách này loại bỏ một nhóm kịch bản theo dõi/suy luận, thay vì đầu tư nhiều biện pháp bảo vệ cho dữ liệu không cần.

Đối với dữ liệu cá nhân, đây thường là câu hỏi thiết kế quan trọng nhất: **Có thể đạt mục đích bằng ít dữ liệu hơn hoặc không dùng dữ liệu cá nhân không?**

### 21.2. Giảm likelihood

Có thể cân nhắc:

- Kiểm tra quyền theo người, đơn, đối tượng và tenant ở backend.
- Giới hạn quyền và thời gian truy cập của nhân viên/đối tác.
- Xác thực endpoint, ký webhook và bảo vệ chống truy cập trái phép.
- Dùng allowlist trường và giới hạn consumer của sự kiện.
- Chặn SDK tùy chọn trước khi đáp ứng điều kiện xử lý phù hợp.
- Phê duyệt export số lượng lớn và tự động kiểm tra người nhận.
- Giám sát sự kiện bất thường và sửa sai có kiểm thử.

Mỗi biện pháp phải được đánh giá với **kịch bản cụ thể**. Ví dụ phân quyền truy cập không làm giảm likelihood của một việc **công khai theo thiết kế** nếu toàn bộ người xem đều được hệ thống cấp quyền xem.

### 21.3. Giảm impact

Có thể cân nhắc:

- Bỏ trường dữ liệu không cần hoặc giảm độ chính xác.
- Rút ngắn thời hạn lưu và giới hạn bản sao.
- Tách định danh trực tiếp khỏi dữ liệu nghiệp vụ, có kiểm soát liên kết.
- Giới hạn phạm vi chia sẻ, người nhận và khả năng truy cập lại.
- Có cơ chế thu hồi quyền, sửa dữ liệu sai hoặc dừng một quyết định bất lợi.
- Phát hiện sớm và can thiệp để giảm thời gian hậu quả kéo dài.

**Lưu ý:** Việc có nút “Xóa” không tự làm impact của một lần công khai đã bị sao chép trở nên nhẹ. Cần đánh giá khả năng đảo ngược thực tế.

### 21.4. Giảm cả hai trục

Ví dụ chuyển từ log vị trí chi tiết sang số liệu tổng hợp đúng ngữ cảnh có thể:

- Giảm khả năng một kho dữ liệu cá nhân bị dùng sai vì kho đó không còn giữ tọa độ chi tiết.
- Giảm mức độ hậu quả nếu một số thống kê bị tiết lộ.

Nhưng phải xác minh tổng hợp không tạo nhóm quá nhỏ, không còn khả năng suy ra cá nhân khi kết hợp với nguồn khác và phù hợp mục đích xử lý.

### 21.5. Chấp nhận rủi ro còn lại có điều kiện

Trong quản trị, có thể có quyết định chấp nhận một mức rủi ro còn lại **trong phạm vi pháp luật cho phép**, sau khi đánh giá, thực hiện kiểm soát cần thiết và xác định owner/điều kiện theo dõi.

Không được:

- Chấp nhận một hoạt động thiếu cơ sở xử lý bắt buộc chỉ vì điểm thấp.
- Đẩy hậu quả sang cá nhân bằng điều khoản chung chung rồi coi rủi ro đã biến mất.
- Tính hiệu quả của kiểm soát chưa triển khai.
- Chấp nhận rủi ro nghiêm trọng khi không rõ bên nhận, dữ liệu và phạm vi.
- Dùng chữ ký của người không có thẩm quyền như bằng chứng phê duyệt.

### 21.6. Ưu tiên kiểm soát theo nguyên nhân

| Kịch bản | Chọn kiểm soát đúng nguyên nhân | Kiểm soát ít liên quan nếu dùng riêng |
| --- | --- | --- |
| Chia sẻ nhầm CSV cho người ngoài | Giới hạn export, xác minh người nhận, liên kết hết hạn, quyền tối thiểu | Chỉ tăng độ phức tạp mật khẩu của quản trị viên |
| Thu vị trí vượt mục đích | Không thu/giảm độ chính xác, dừng SDK, minh bạch và điều kiện xử lý | Chỉ mã hóa database chứa vị trí |
| Tự động công khai hồ sơ | Mặc định riêng tư, kiểm tra quyền server, lựa chọn phù hợp | Chỉ cập nhật chính sách quyền riêng tư |
| Mô hình chấm điểm sai gây hậu quả | Giảm trường, kiểm thử nhóm, kiểm tra chất lượng, cơ chế sửa/kháng nghị | Chỉ giới hạn nhân viên xem dashboard |
| Tồn tại dữ liệu trong backup sau xóa | Lịch lưu, khóa truy cập, cơ chế không tái tạo, kiểm thử phục hồi | Chỉ xóa khỏi màn hình chính |

## 22. Mẫu YAML cho sổ đăng ký rủi ro privacy

Một bản ghi rủi ro tốt phải cho người đọc hiểu **điểm số được chấm cho kịch bản nào**, có bằng chứng gì và ai chịu trách nhiệm. Dưới đây là ví dụ dành cho một tính năng học tập giả định, **không phải hồ sơ thật hoặc mẫu bắt buộc**.

~~~yaml
risk_id: "PRIV-RISK-003"
process_name: "Bảng thành tích học tập"
service: "SECURITY_DATA_PROTECTION_PRIVACY"
data_subject_group: "Người học sử dụng tính năng"
processing_purpose: "Giúp người học theo dõi thành tích"
processing_activity: "Hiển thị tên và tiến độ theo nhóm người xem"
scenario:
  event: "Tiến độ hiển thị ngoài nhóm người được kỳ vọng"
  source: "Mặc định công khai và kiểm tra quyền chưa đầy đủ"
  affected_data:
    - "Tên hiển thị"
    - "Trạng thái hoàn thành khóa học"
  potential_harms:
    - "Mất quyền kiểm soát mức công khai thông tin"
    - "Áp lực hoặc ảnh hưởng danh tiếng theo bối cảnh"
assessment_window: "12 tháng từ khi phát hành theo giả định"
inherent_risk:
  likelihood: 5
  likelihood_reason: "Cấu hình mẫu bật công khai theo mặc định"
  impact: 3
  impact_reason: "Có thể tạo ảnh hưởng đáng kể đến quyền riêng tư"
  priority_score: 15
existing_controls:
  - control: "Cấu hình hồ sơ riêng tư theo mặc định"
    implementation_state: "planned_not_verified"
    verification: "Chưa có kiểm thử"
proposed_controls:
  - "Phân quyền theo nhóm tại backend"
  - "Giảm dữ liệu hiển thị còn tên do người học chọn"
  - "Thông báo và cơ chế lựa chọn phù hợp"
residual_risk:
  likelihood: null
  impact: null
  priority_score: null
  reason: "Chưa chấm lại vì các kiểm soát chưa được xác minh"
confidence: "medium"
unknowns:
  - "Khả năng sao chép nội dung công khai"
  - "Nhóm người dùng có rủi ro đặc biệt"
owner: "Chủ nghiệp vụ sản phẩm học tập"
privacy_reviewer: "Đầu mối quyền riêng tư được chỉ định"
legal_review: "required_for_applicable_context"
pia_dpia_screening: "pending"
decision: "not_approved_for_activation"
evidence:
  - "Tài liệu hành trình và cấu hình tính năng"
review_triggers:
  - "Đổi chế độ công khai mặc định"
  - "Thêm dữ liệu, mục đích hoặc bên nhận"
  - "Có sự cố hoặc khiếu nại mới"
  - "Thay quyền hoặc thời hạn lưu"
~~~

### 22.1. Vì sao đặt rủi ro còn lại là null?

Ví dụ trên có kiểm soát **mới được dự kiến**. Nếu tự ghi L = 2 và I = 2 ngay khi mới lên kế hoạch, sổ đăng ký sẽ tạo cảm giác đã giảm rủi ro dù sản phẩm chưa thay đổi. Chỉ cập nhật sau khi có **triển khai và bằng chứng kiểm chứng**.

### 22.2. Chỉ ghi dữ liệu cần cho quản trị

Risk register không nên chứa:

- Danh sách tên thật hoặc hồ sơ nhạy cảm của người dùng.
- Token, khóa kết nối hoặc thông tin xác thực.
- Payload thô chứa địa chỉ, cuộc hội thoại hoặc số giấy tờ.
- Chi tiết an ninh có thể bị khai thác bởi người không có quyền.

Có thể dùng **nhóm dữ liệu, mã luồng, mã test và tham chiếu hồ sơ được phân quyền** để đủ giải trình mà không tạo thêm kho dữ liệu cá nhân.

### 22.3. Một dòng rủi ro có cần một pháp nhân hoặc một nhà cung cấp?

Không nhất thiết. Một kịch bản có thể liên quan nhiều thành phần và bên nhận. Nhưng phải có **owner chịu trách nhiệm điều phối** và phân biệt trách nhiệm của các bên theo vai trò thực tế, thay vì để tình trạng “nhà cung cấp xử lý” làm rủi ro không có người phụ trách.

## 23. Ví dụ TypeScript: công cụ tính điểm có giới hạn

Đoạn mã minh họa cách **kiểm tra đầu vào và sàng lọc ưu tiên**. Nó không tạo kết luận pháp lý, không thay thế bằng chứng và không dự đoán xác suất.

~~~ts
type Scale = 1 | 2 | 3 | 4 | 5;
type Confidence = "low" | "medium" | "high";

type PrivacyRiskAssessment = {
  scenarioId: string;
  scenarioDescription: string;
  assessmentWindow: string;
  likelihood: Scale;
  impact: Scale;
  likelihoodReason: string;
  impactReason: string;
  confidence: Confidence;
  controlsVerified: boolean;
  potentialSevereHarm: boolean;
  requiresLegalScreening: boolean;
};

type Priority = "monitor" | "review" | "high" | "urgent";

type AssessmentResult = {
  score: number;
  priority: Priority;
  escalationRequired: boolean;
  notes: string[];
};

function priorityFor(score: number): Priority {
  if (score >= 17) return "urgent";
  if (score >= 10) return "high";
  if (score >= 5) return "review";
  return "monitor";
}

function assessIllustrativeRisk(
  input: PrivacyRiskAssessment
): AssessmentResult {
  if (!input.scenarioId || !input.scenarioDescription ||
      !input.assessmentWindow ||
      !input.likelihoodReason || !input.impactReason) {
    throw new Error("Thiếu mô tả, phạm vi hoặc lý do điểm số");
  }

  const score = input.likelihood * input.impact;
  const priority = priorityFor(score);

  // Đánh giá chuyên sâu có thể cần dù điểm ma trận thấp.
  const escalationRequired =
    priority === "urgent" ||
    input.impact === 5 ||
    input.potentialSevereHarm ||
    input.requiresLegalScreening ||
    input.confidence === "low";

  const notes: string[] = [];
  if (!input.controlsVerified) {
    notes.push(
      "Không tự hạ điểm nhờ kiểm soát chưa được kiểm chứng"
    );
  }
  if (input.confidence === "low") {
    notes.push(
      "Bằng chứng còn yếu: cần xác minh trước khi kết luận"
    );
  }
  if (input.impact === 5) {
    notes.push(
      "Hậu quả rất nghiêm trọng: rà soát riêng dù likelihood thấp"
    );
  }
  if (input.requiresLegalScreening) {
    notes.push(
      "Phải đánh giá nghĩa vụ/điều kiện pháp lý độc lập với điểm số"
    );
  }
  return { score, priority, escalationRequired, notes };
}

const example = assessIllustrativeRisk({
  scenarioId: "PRIV-EXAMPLE-1",
  scenarioDescription: "Bảng tiến độ công khai ngoài kỳ vọng",
  assessmentWindow: "12 tháng trong bối cảnh giả định",
  likelihood: 5,
  impact: 3,
  likelihoodReason: "Công khai là cấu hình mặc định",
  impactReason: "Có thể ảnh hưởng tự chủ và danh tiếng",
  confidence: "medium",
  controlsVerified: false,
  potentialSevereHarm: false,
  requiresLegalScreening: true
});

// example.score = 15; example.priority = "high".
// Không đọc ví dụ này như bằng chứng đã hoàn thành DPIA.
void example;
~~~

### 23.1. Điểm mạnh và giới hạn

**Điểm mạnh:** Dùng chung ngưỡng, yêu cầu mô tả lý do, tạo tín hiệu rà soát khi impact cao, độ tin cậy thấp hoặc cần đánh giá pháp lý.

**Giới hạn:**

- Bộ hàm không biết hoạt động thực tế, vai trò, nguồn dữ liệu hay phạm vi luật.
- Điểm 1–5 vẫn là định tính và phụ thuộc hiệu chuẩn.
- Cờ **controlsVerified** không tự chứng minh kiểm soát đã đủ hoặc phù hợp kịch bản.
- **requiresLegalScreening** là tín hiệu vận hành, không phải bộ luật viết bằng boolean.
- Bộ hàm không theo dõi thay đổi xác suất theo thời gian hay quan hệ phụ thuộc giữa nhiều rủi ro.
- Kết quả **priority** chỉ đề xuất thảo luận, không tự phê duyệt hoặc cấm xử lý.

Hệ thống thật phải tách **rủi ro vốn có**, **kiểm soát đã được xác minh**, **rủi ro còn lại**, quyết định người phụ trách và hồ sơ đánh giá tác động nếu cần.

## 24. Sơ đồ quan hệ nguyên nhân – khả năng – hậu quả

Sơ đồ giúp kiểm tra liệu các nhóm chấm cùng một kịch bản hay không:

~~~mermaid
flowchart LR
    A[Hoạt động: lưu và chia sẻ tiến độ học] --> B[Điều kiện: hồ sơ mặc định công khai]
    B --> C[Sự kiện: người ngoài xem tiến độ]
    C --> D[Hậu quả: mất kiểm soát thông tin]
    C --> E[Hậu quả có thể có: áp lực và ảnh hưởng danh tiếng]
    F[Kiểm soát quyền và chế độ mặc định] -. Giảm khả năng .-> C
    G[Giảm chi tiết dữ liệu và giới hạn thời hạn] -. Giảm mức ảnh hưởng .-> D
    G -. Giảm mức ảnh hưởng .-> E
~~~

**Cách dùng:** Khi nhóm an ninh đề xuất mã hóa để giảm likelihood, hãy chỉ ra nó tác động vào **mũi tên nào**. Nếu sự kiện là công khai theo thiết kế cho người được hệ thống cấp quyền, mã hóa cơ sở dữ liệu không ngăn sự kiện đó. Có thể cần đổi mặc định, giảm dữ liệu và kiểm soát đối tượng xem.

### 24.1. Tránh đếm đôi điều kiện và hậu quả

Nếu “số người dùng lớn” đã được tính khi đánh giá exposure likelihood, có thể vẫn cần ghi quy mô người bị ảnh hưởng ở impact nhưng phải giải thích rõ **vì sao quy mô làm thay đổi hậu quả** thay vì tự tăng cả L và I chỉ bởi cùng một con số.

### 24.2. Kịch bản có nhiều bước phụ thuộc

Ví dụ:

~~~mermaid
flowchart TD
    A[Nhà cung cấp nhận sự kiện] --> B{Có dữ liệu nhận diện hoặc liên kết?}
    B -- Không --> C[Đánh giá rủi ro suy luận và tái nhận diện còn lại]
    B -- Có --> D{Có kết hợp dữ liệu ngoài mục đích?}
    D -- Không --> E[Kiểm tra retention, quyền và chia sẻ tiếp]
    D -- Có --> F[Tạo hồ sơ hành vi liên kết nhiều nguồn]
    F --> G[Hậu quả có thể có với tự chủ, danh tiếng hoặc cơ hội]
~~~

Khi các bước phụ thuộc nhau, nên đánh giá khả năng **cả chuỗi xảy ra**, không coi xác suất của từng bước là độc lập rồi nhân chúng nếu chưa có bằng chứng. Ma trận đơn giản có thể không đủ cho các chuỗi phức tạp hoặc rủi ro tương quan.

## 25. Bảy tình huống thực hành

Các điểm trong các tình huống dưới đây **chỉ minh họa cách lập luận**, không khẳng định mức rủi ro của một dịch vụ ngoài đời. Người học phải thay bằng dữ liệu và điều kiện được xác minh khi áp dụng.

### Tình huống A — Tệp khách hàng gửi nhầm qua email

Một đội hỗ trợ xuất CSV gồm tên, email, địa chỉ và nội dung yêu cầu. Mỗi tuần gửi thủ công cho một đối tác, và từng có trường hợp gửi nhầm người.

**Kịch bản:** Nhân viên gửi tệp đến địa chỉ không được phép, khiến thông tin liên hệ và nội dung hỗ trợ bị tiếp cận ngoài mục đích.

**Likelihood minh họa: 4.** Có hoạt động thủ công lặp lại và sự cố tương tự trong bối cảnh giả định.

**Impact minh họa: 3 hoặc 4.** Phụ thuộc mức riêng tư của nội dung hỗ trợ, nhóm người và khả năng phát tán.

**Kiểm soát:** Giảm số trường, thay tệp bằng API giới hạn quyền nếu phù hợp, xác nhận người nhận, liên kết hết hạn, phân quyền và quy trình ứng phó.

**Bài học:** Không thể suy likelihood từ “email có TLS”; rủi ro chính là **đúng người nhận**, không phải chỉ kênh truyền.

### Tình huống B — Theo dõi vị trí liên tục để đề xuất dịch vụ

Một ứng dụng chỉ cần biết khu vực hiện tại để gợi ý địa điểm, nhưng thu tọa độ chính xác ở chế độ nền và lưu lịch sử một năm.

**Kịch bản:** Dữ liệu vị trí bị dùng để suy luận nơi ở, nơi làm việc, thói quen cá nhân hoặc bị chia sẻ cho bên khác ngoài kỳ vọng.

**Likelihood minh họa: 4.** Thu liên tục và lưu lâu tăng exposure; nhưng cần biết ai thực sự truy cập và mục đích sử dụng.

**Impact minh họa: 4; có thể 5** khi có hoàn cảnh đặc biệt làm lộ vị trí gây nguy hiểm nghiêm trọng.

**Kiểm soát:** Chỉ thu khi tính năng cần, cho nhập khu vực thủ công khi khả thi, giảm độ chính xác, xử lý cục bộ, hạn lưu ngắn, không chia sẻ mục đích phụ khi chưa đủ điều kiện.

**Bài học:** Đổi từ tọa độ chính xác sang khu vực được chọn có thể **thay đổi kịch bản** mạnh hơn việc chỉ mã hóa kho vị trí.

### Tình huống C — Lịch sử học được chuyển cho bên huấn luyện AI

Nền tảng học tập gửi lịch sử học và cuộc trò chuyện hỗ trợ cho nhà cung cấp mô hình chung, theo một điều khoản “cải thiện dịch vụ” chung chung.

**Kịch bản:** Thông tin cá nhân hoặc nội dung nhạy cảm được dùng ngoài kỳ vọng, có thể bị suy luận, ghi nhớ hoặc tiếp cận qua chuỗi xử lý mới.

**Likelihood:** Chưa thể chấm vững nếu không biết mô hình, dữ liệu, quyền dùng tiếp, kỹ thuật xử lý và bên nhận. Cần ghi **độ tin cậy thấp** và yêu cầu kiểm chứng.

**Impact:** Có thể đáng kể hoặc nghiêm trọng tùy loại nội dung, khả năng nhận diện, nhóm người và mục đích sử dụng tiếp.

**Kiểm soát:** Xác định cơ sở và mục đích, không gửi dữ liệu không cần, xem dữ liệu giả/tổng hợp hoặc giảm định danh thực chất, giới hạn vendor, sàng lọc PIA/DPIA khi phù hợp.

**Bài học:** Không điền L = 1 chỉ vì “nhà cung cấp cam kết bảo mật”, và không điền I = 5 cho mọi mô hình nếu thiếu con đường hậu quả hợp lý.

### Tình huống D — Xóa tài khoản nhưng dữ liệu tái xuất hiện

Người dùng xóa tài khoản; cơ sở dữ liệu chính đã xóa nhưng dữ liệu cũ vẫn nằm trong queue và được đồng bộ lại vào CRM.

**Kịch bản:** Dữ liệu cá nhân đã phải ngừng hoặc xóa theo yêu cầu hợp lệ được tái tạo và tiếp tục sử dụng.

**Likelihood minh họa: 4** nếu job đồng bộ định kỳ chắc chắn chạy và thiếu trạng thái chặn tái tạo.

**Impact minh họa: 3** vì xâm phạm khả năng kiểm soát, có thể cao hơn nếu dữ liệu nhạy cảm hoặc tiếp tục được chia sẻ ra ngoài.

**Kiểm soát:** Quản lý bản sao và retention, cơ chế chống tái tạo, test restore, quy trình cập nhật bên nhận, theo dõi kết quả thực thi quyền.

**Bài học:** Một lệnh xóa thành công ở hệ thống chính **không đủ** để đánh giá rủi ro quyền riêng tư toàn vòng đời.

### Tình huống E — Báo cáo tổng hợp có nhóm quá nhỏ

Một dashboard hiển thị tỷ lệ tham gia chương trình sức khỏe theo từng phòng ban. Một số phòng ban chỉ có một hoặc hai người, khiến người xem có thể đoán thông tin của cá nhân.

**Kịch bản:** Kết quả được gọi là “tổng hợp” vẫn có thể làm lộ thông tin sức khỏe của người tham gia trong nhóm nhỏ.

**Likelihood:** Phụ thuộc số nhóm nhỏ, quyền truy cập dashboard, khả năng kết hợp nguồn khác và thiết kế bộ lọc.

**Impact:** Có thể nghiêm trọng do bối cảnh dữ liệu sức khỏe và quan hệ lao động; cần xem hậu quả với người liên quan.

**Kiểm soát:** Ngưỡng nhóm phù hợp, kiểm tra suy luận qua nhiều bộ lọc, giảm độ chi tiết, hạn chế đối tượng xem, đánh giá nguy cơ tái nhận diện và điều kiện xử lý.

**Bài học:** **Bỏ tên** không đồng nghĩa đã giảm likelihood/impact tới mức không còn rủi ro cá nhân.

### Tình huống F — Mô hình tự động từ chối học bổng

Một hệ thống dùng điểm dự đoán thành tích từ lịch sử học để tự động loại ứng viên. Không có cơ chế sửa dữ liệu sai hoặc yêu cầu người xem lại quyết định.

**Kịch bản:** Dữ liệu không chính xác hoặc suy luận sai khiến cá nhân mất cơ hội một cách không phù hợp.

**Likelihood minh họa: 3** nếu dữ liệu kiểm thử có sai số đáng kể nhưng chưa đủ chứng cứ về nhóm và hậu quả thực tế.

**Impact minh họa: 4** do ảnh hưởng đến cơ hội học tập; có thể đổi theo hệ quả thật và nhóm người.

**Kiểm soát:** Kiểm tra chất lượng dữ liệu, phân tích sai số theo nhóm phù hợp, giới hạn vai trò mô hình, phê duyệt con người khi cần, cơ chế đính chính/kháng nghị và minh bạch.

**Bài học:** Có thể có rủi ro quyền riêng tư và quyền của cá nhân **ngay cả khi không rò rỉ một bản ghi nào**.

### Tình huống G — Gói dữ liệu chuyển cho sai tài khoản

Người dùng yêu cầu tải dữ liệu có cấu trúc. API tạo tệp từ nhiều nguồn, nhưng mã job có thể bị truy cập bởi tài khoản khác và URL tải còn nằm trong log của SDK.

**Kịch bản:** Một gói dữ liệu cá nhân tập trung bị tải bởi người không có quyền.

**Likelihood minh họa: 3 hoặc 4**, phụ thuộc việc mã có thể bị đoán, quyền truy cập theo job, thời hạn token và bằng chứng kiểm thử.

**Impact minh họa: 5** nếu gói chứa lịch sử nhạy cảm, thông tin nhiều nguồn và có nguy cơ gây hậu quả đặc biệt nghiêm trọng.

**Kiểm soát:** Xác thực theo chủ thể, phân quyền trên từng job, token ngắn hạn đúng phạm vi, loại bí mật khỏi log/SDK, gói tạm riêng tư, kiểm thử cross-tenant và xóa gói đúng hạn.

**Bài học:** Rủi ro hiếm nhưng tác động rất cao cần được **leo thang và bảo vệ đúng mức**, không bị che bởi điểm tổng hợp có thể thấp hơn các kịch bản thường gặp.

## 26. Rà soát định kỳ, chỉ số và điều kiện đánh giá lại

### 26.1. Điều gì làm đánh giá cũ mất hiệu lực?

Rủi ro cần xem lại khi có:

- Mục đích mới hoặc sử dụng lại dữ liệu cũ.
- Nguồn dữ liệu, loại dữ liệu hoặc mức định danh mới.
- Tính năng công khai, theo dõi hoặc tự động hóa mới.
- Thay đổi SDK, API, schema, permission, kênh export.
- Nhà cung cấp, subprocessor hoặc vùng xử lý mới.
- Thời hạn lưu hoặc quy trình xóa thay đổi.
- Lượng người dùng hay đối tượng chịu ảnh hưởng tăng đáng kể.
- Khiếu nại, sự cố, kết quả thử xâm nhập hoặc kiểm tra quyền riêng tư mới.
- Phát hiện quyền của chủ thể dữ liệu không thực thi đúng.
- Luật và điều kiện xử lý có liên quan thay đổi.

Nếu chỉ dùng lịch rà soát hàng năm, có thể bỏ lỡ những thay đổi được đưa vào hệ thống sau một lần cập nhật SDK. Nên kết hợp **trigger theo thay đổi** và lịch rà soát định kỳ phù hợp.

### 26.2. Một số chỉ số có ích

| Chỉ số | Điều cần hiểu | Điều không nên suy ra |
| --- | --- | --- |
| Tỷ lệ luồng dữ liệu có bản đồ được xác minh | Độ bao phủ kiểm kê | Đủ căn cứ để chấm rủi ro thấp cho mọi luồng |
| Số kiểm soát đã test và đạt | Mức độ hiệu lực được kiểm chứng | Tất cả hậu quả đã được loại bỏ |
| Số thay đổi chưa đánh giá privacy trước phát hành | Nguy cơ bỏ sót trong quản trị | Mọi thay đổi chưa đánh giá đều có cùng mức rủi ro |
| Số sự cố và gần-sự-cố | Dấu hiệu thực tế để hiệu chuẩn likelihood | Không có sự cố báo cáo nghĩa là an toàn tuyệt đối |
| Thời gian xử lý chia sẻ sai/xóa sai | Khả năng giảm hậu quả kéo dài | Xử lý nhanh có thể xóa mọi hậu quả đã xảy ra |
| Số quyền dữ liệu bị xử lý sai hoặc muộn | Tác động đến khả năng kiểm soát của cá nhân | Đây chỉ là chi phí vận hành, không phải privacy risk |
| Số rủi ro có độ tin cậy thấp | Nơi còn cần bằng chứng | Có thể đặt điểm thấp vì không chắc chắn |

### 26.3. Ai nên tham gia?

Một cuộc rà soát tốt có thể cần:

- **Chủ nghiệp vụ:** Mục đích, kỳ vọng người dùng, quyết định tính năng.
- **Kỹ thuật và an ninh:** Luồng dữ liệu, kiểm soát, xác thực, kiểm thử và bằng chứng.
- **Đầu mối quyền riêng tư/pháp lý:** Điều kiện xử lý, quyền và nghĩa vụ đánh giá/thông báo.
- **Vận hành và hỗ trợ:** Sự cố, yêu cầu của cá nhân, sai sót thủ công và nhà cung cấp.
- **Đại diện người dùng hoặc chuyên gia lĩnh vực khi phù hợp:** Tác động thực tế đến nhóm dễ bị tổn thương hoặc người chịu hậu quả.

Người tạo tính năng có kiến thức sâu nhất về hệ thống, nhưng cũng có thể bị ảnh hưởng bởi **thiên lệch muốn phát hành**. Có lợi khi có phản biện từ người không chịu áp lực trực tiếp về tiến độ.

### 26.4. Trách nhiệm ghi quyết định

Hồ sơ nên có: owner, reviewer, người phê duyệt theo thẩm quyền, bằng chứng, mức rủi ro, điều kiện phải đạt trước phát hành, hạn khắc phục và thời điểm rà soát lại. Nếu quyết định tạm dừng hoặc thay đổi thiết kế, ghi rõ **lý do và tiêu chí mở lại**, tránh quyết định chỉ còn trong cuộc họp.

## 27. Bảng kiểm thực hành

| Câu hỏi trước khi kết luận | Bằng chứng hoặc hành động mong đợi |
| --- | --- |
| Đã chọn hoạt động và phạm vi thời gian cụ thể chưa? | Bản mô tả xử lý, ngày và phạm vi người liên quan |
| Kịch bản có sự kiện bất lợi, nguồn và hậu quả rõ chưa? | Một câu kịch bản có thể kiểm chứng |
| Có phân biệt rủi ro cá nhân với rủi ro uy tín/thiệt hại tổ chức không? | Bản ghi hậu quả đối với người liên quan |
| Có phân tích rủi ro do xử lý đúng thiết kế không? | Kịch bản về công khai, theo dõi, suy luận, chia sẻ và retention |
| Likelihood được chấm cho đúng sự kiện và thời hạn không? | Tiêu chí L có neo, mô tả điều kiện xảy ra |
| Impact gắn với hậu quả thật, không chỉ nhãn dữ liệu? | Nhóm hậu quả, mức nghiêm trọng và khả năng khắc phục |
| Có xem số người bị ảnh hưởng nhưng không làm mờ nhóm rủi ro cao không? | Phân tích nhóm, quy mô và impact cá nhân |
| Có ghi khả năng nhận diện và liên kết dữ liệu không? | Nguồn, khóa liên kết, bối cảnh tái nhận diện |
| Đã xem dữ liệu của trẻ em/nhóm dễ bị tổn thương khi liên quan chưa? | Đánh giá bối cảnh và rủi ro đặc thù |
| Có bằng chứng từ API, SDK, log, vendor hoặc kiểm thử không? | Tham chiếu tài liệu và kết quả kiểm tra |
| Có ghi độ bất định và giả định không? | Confidence, unknowns và kế hoạch xác minh |
| Có tách inherent với residual risk không? | Hai bộ điểm và các kiểm soát tương ứng |
| Kiểm soát đang đề xuất có bị tính như đã triển khai không? | Trạng thái thực thi và bằng chứng xác minh |
| Biện pháp có thực sự giảm likelihood hay impact của kịch bản không? | Giải thích cơ chế tác động của từng kiểm soát |
| Có xét kiểm soát giảm dữ liệu ngay ở nguồn không? | Phương án không thu, giảm trường, giảm độ chính xác |
| Có kiểm tra bên nhận và chia sẻ tiếp không? | Data flow, hợp đồng, quyền và payload thực tế |
| Có rà soát retention, backup, queue và xóa không? | Lịch lưu, bản sao và cơ chế không tái tạo dữ liệu |
| Có trường hợp impact đặc biệt cao cần leo thang riêng không? | Red flags, review và quyết định phù hợp |
| Điểm ma trận có bị dùng nhầm là ngưỡng pháp lý không? | Ghi rõ giới hạn và sàng lọc PIA/DPIA độc lập |
| Có owner và người phê duyệt theo thẩm quyền không? | Hồ sơ trách nhiệm và quyết định |
| Có điều kiện kỹ thuật trước khi phát hành không? | Policy gate, test và trạng thái triển khai |
| Có thông báo/quyền/lựa chọn thích hợp cho chủ thể không? | Đối chiếu thực tế với thông báo và quy trình quyền |
| Có lịch rà soát khi đổi mục đích, dữ liệu, vendor, SDK không? | Trigger và lịch theo dõi |
| Có tránh giữ dữ liệu thật không cần trong risk register không? | Phân quyền, dữ liệu mẫu, mã tham chiếu và retention audit |

## 28. Những ngộ nhận thường gặp

**“Rủi ro privacy chính là nguy cơ hacker đánh cắp dữ liệu.”** Không. Hoạt động công khai, theo dõi hoặc dùng dữ liệu sai mục đích có thể ảnh hưởng cá nhân ngay cả khi hệ thống không bị xâm nhập.

**“Likelihood cao nghĩa là impact cũng cao.”** Hai trục độc lập. Một hành vi xảy ra thường xuyên có thể gây hậu quả nhẹ, trong khi một sự kiện hiếm có thể gây hậu quả rất nặng.

**“Impact đo bằng chi phí phạt và doanh thu mất.”** Đó là rủi ro của tổ chức. Đánh giá privacy phải nêu hậu quả đối với quyền và lợi ích của con người.

**“Dữ liệu không nằm trong danh sách nhạy cảm thì impact luôn thấp.”** Độ nhạy theo ngữ cảnh, khả năng suy luận và đặc điểm nhóm người có thể làm hậu quả nghiêm trọng.

**“Chưa có báo cáo sự cố nên likelihood bằng 1.”** Thiếu giám sát hoặc thiếu kênh phản hồi khiến sự cố dễ bị bỏ sót. Cần đánh giá độ bao phủ và bằng chứng khác.

**“Điểm 4 là xác suất gấp đôi điểm 2.”** Không đúng với thang thứ bậc định tính. Phép nhân chỉ là chỉ số sàng lọc.

**“Hai rủi ro cùng điểm 10 có thể được giải quyết giống nhau.”** Không nhất thiết. Kịch bản 2×5 có hậu quả khác kịch bản 5×2 và có thể cần mức leo thang khác.

**“Điểm thấp có nghĩa hoạt động được phép xử lý.”** Điều kiện pháp lý, mục đích, quyền và nghĩa vụ phải được đánh giá độc lập.

**“Điểm cao luôn có nghĩa pháp luật cấm.”** Điểm nội bộ không quyết định tính hợp pháp; có thể cần đánh giá và biện pháp bảo vệ sâu hơn theo luật.

**“Mua thêm công cụ mã hóa sẽ giảm mọi rủi ro privacy.”** Mã hóa có thể giảm một số nguy cơ truy cập trái phép, nhưng không sửa mục đích hoặc phạm vi xử lý ngoài kỳ vọng của chính người có quyền giải mã.

**“Kiểm soát đã có trong backlog nên được tính giảm rủi ro còn lại.”** Chỉ dùng kiểm soát có hiệu lực và bằng chứng phù hợp; backlog là mục tiêu tương lai.

**“Một lần xóa ở database đã làm impact bằng 1.”** Dữ liệu có thể còn ở bản sao, bên nhận hoặc đã bị tải công khai.

**“Chấm điểm càng có nhiều chữ số thập phân thì càng chính xác.”** Không khi đầu vào là ước lượng định tính chưa hiệu chuẩn; cần tập trung vào lý do và độ tin cậy.

**“Càng nhiều người dùng thì likelihood luôn càng cao.”** Quy mô có thể tăng exposure, nhưng xác suất kịch bản phụ thuộc cách xử lý và kiểm soát thực tế.

**“Nhóm chỉ có một người nên rủi ro nhẹ.”** Một cá nhân có thể chịu hậu quả rất nghiêm trọng; không dùng quy mô nhỏ để bỏ qua trường hợp rủi ro cao.

**“Có thông báo quyền riêng tư là đã giảm hết impact.”** Thông báo có thể hỗ trợ hiểu và lựa chọn, nhưng không loại bỏ tổn hại do xử lý quá mức hoặc chia sẻ ngoài phạm vi.

**“Không rõ nhà cung cấp làm gì thì chấm trung bình là an toàn.”** Không có bằng chứng cần được ghi là bất định và có kế hoạch xác minh, nhất là khi dữ liệu rất nhạy cảm.

**“DPIA luôn bắt buộc từ một số điểm L×I cố định.”** Không. Phải sàng lọc theo luật và tiêu chí áp dụng cho hoạt động cụ thể.

**“Rủi ro đã được đánh giá một lần nên không cần xem lại.”** Mục đích, dữ liệu, SDK, bên nhận, quyền và mức exposure có thể thay đổi liên tục.

## 29. Câu hỏi tự kiểm tra và bài tập

### 29.1. Câu hỏi hiểu khái niệm

1. Vì sao một bảng thành tích công khai theo mặc định có thể gây rủi ro privacy dù API không có lỗ hổng an ninh?
2. Hãy phân biệt **sự kiện bất lợi** với **hậu quả đối với cá nhân** trong kịch bản gửi nhầm tệp CSV.
3. Nếu một ứng dụng chạy SDK mỗi lần mở, có đủ để chấm likelihood 5 cho kịch bản “người dùng bị quấy rối” không? Cần thêm điều kiện gì?
4. Có thể chấm impact rất cao cho kịch bản chỉ ảnh hưởng một người không? Hãy nêu bối cảnh phù hợp mà không phải suy đoán đặc điểm nhạy cảm của người cụ thể.
5. Vì sao mã hóa dữ liệu ở server không loại bỏ rủi ro dùng dữ liệu để suy luận hồ sơ ngoài kỳ vọng?
6. Những yếu tố nào có thể làm cùng một trường dữ liệu địa chỉ có impact khác nhau theo ngữ cảnh?
7. Thế nào là bằng chứng **kiểm soát hiệu lực**, khác với kế hoạch triển khai trong backlog?
8. Một rủi ro L = 2, I = 5 có điểm 10; rủi ro khác L = 5, I = 2 cũng có điểm 10. Vì sao không nên đối xử như nhau?
9. Thiếu thông tin từ một vendor làm giảm hay tăng độ tin cậy của đánh giá? Có nên tự động giảm điểm không?
10. Vì sao một ngưỡng nội bộ L×I không thay thế tiêu chí DPIA theo luật?

### 29.2. Bài tập thực hành A — Rủi ro công khai dữ liệu

**Giả định:** Nền tảng có 5.000 người học. Hồ sơ hiện chỉ riêng tư, nhưng một bản cập nhật biến lịch sử hoàn thành khóa học thành công khai theo tên thật. Có thể xem qua liên kết không yêu cầu đăng nhập.

**Yêu cầu:**

1. Viết ít nhất hai kịch bản khác nhau: **hiển thị ngoài kỳ vọng** và **dữ liệu bị sao chép/sử dụng tiếp**.
2. Nêu điều kiện, sự kiện, nhóm bị ảnh hưởng và hậu quả cho từng kịch bản.
3. Chấm likelihood/impact bằng thang 1–5, nêu lý do riêng.
4. Chỉ rõ các thông tin còn thiếu khiến mức tin cậy thấp.
5. Đề xuất kiểm soát giảm likelihood và kiểm soát giảm impact.
6. Chỉ ra việc gì cần kiểm tra ở backend và cài đặt người dùng trước khi bật tính năng.

**Gợi ý:** Likelihood của **hiển thị công khai theo thiết kế** khác likelihood của hậu quả **bị từ chối cơ hội do người ngoài xem thông tin**. Đừng trộn hai kịch bản vào một điểm.

### 29.3. Bài tập thực hành B — Rủi ro dữ liệu từ SDK

**Giả định:** Công cụ phân tích mới gửi URL, IP và mã thiết bị cho một bên thứ ba. Đội sản phẩm khẳng định “chỉ gửi thống kê”, nhưng chưa có bằng chứng network trace.

**Yêu cầu:**

1. Định nghĩa kịch bản **truyền dữ liệu ngoài mô tả** và kịch bản **liên kết dữ liệu giữa các nguồn**.
2. Nêu những trường hợp URL có thể chứa thông tin riêng tư.
3. Giải thích vì sao chưa đủ dữ kiện để chấm chính xác likelihood.
4. Nêu những test giúp giảm bất định: trước/sau lựa chọn, khởi tạo SDK, log, metadata, bên nhận.
5. Xác định những biện pháp cần làm **trước khi xử lý** nếu pháp luật yêu cầu điều kiện tương ứng.
6. Đề xuất mẫu ghi bằng chứng không lưu payload cá nhân thật ngoài nhu cầu.

**Gợi ý:** Rủi ro của một SDK không chỉ nằm trong dữ liệu ứng dụng tự gọi hàm gửi; thư viện có thể tự thu metadata khi tải.

### 29.4. Bài tập thực hành C — Rủi ro hiếm nhưng tác động nặng

**Giả định:** Một dịch vụ xuất dữ liệu sức khỏe theo yêu cầu. Gói được bảo vệ bằng liên kết có thời hạn; nhân viên đánh giá khả năng gửi nhầm thấp. Nếu xảy ra, gói có thể tiết lộ hồ sơ nhạy cảm nhiều năm.

**Yêu cầu:**

1. Viết rõ sự kiện “gửi nhầm/tải trái phép” và các hậu quả phù hợp.
2. Giải thích vì sao mức impact có thể rất cao dù likelihood thấp.
3. Đề xuất kiểm tra định danh chủ thể, token, URL, log, storage, quyền tải và xóa gói tạm.
4. Nêu vì sao chỉ đặt mật khẩu trên file không đủ nếu mật khẩu cũng được gửi cùng kênh sai người.
5. Đề xuất tiêu chí leo thang **bên ngoài điểm ma trận**.

### 29.5. Bài tập nhóm — Phản biện chéo

Chia thành ba vai:

- **Nhóm sản phẩm:** Giải thích vì sao hoạt động cần thiết và đề xuất cải tiến.
- **Nhóm kỹ thuật/an ninh:** Chứng minh cách dữ liệu thực tế đi qua API, SDK, log, queue và vendor.
- **Nhóm quyền riêng tư:** Đánh giá hậu quả đối với cá nhân, điều kiện pháp lý và mức độ bất định.

Mỗi nhóm chấm độc lập một kịch bản rồi so sánh **lý do của L và I**, không chỉ so con số. Nếu chênh lệch, yêu cầu bằng chứng hoặc viết lại kịch bản cho nhất quán. Ghi điều kiện cần đạt trước phát hành và người chịu trách nhiệm.

### 29.6. Đáp án định hướng

Không có một đáp án số điểm duy nhất cho các giả định trên. Cách làm đạt yêu cầu khi:

- Kịch bản đủ rõ để **người khác đánh giá lại**.
- Likelihood được giải thích bằng exposure, cơ chế sự kiện, kiểm soát và bằng chứng.
- Impact phản ánh hậu quả hợp lý với cá nhân, kể cả nhóm chịu ảnh hưởng nghiêm trọng.
- Điểm số đi cùng **độ tin cậy, giới hạn và hành động tiếp theo**.
- Biện pháp giảm thiểu gắn đúng nguyên nhân, không chỉ “đào tạo thêm” hoặc “mã hóa”.
- Các điều kiện pháp lý, quyền chủ thể và nghĩa vụ PIA/DPIA được xem riêng, không suy từ điểm L×I.

## Kết luận

Trong đánh giá rủi ro quyền riêng tư, **khả năng xảy ra** hỏi **kịch bản bất lợi cụ thể dễ xảy ra đến đâu trong một khoảng thời gian và bối cảnh xác định**; **mức độ ảnh hưởng** hỏi **cá nhân có thể chịu hậu quả gì, nghiêm trọng và khó khắc phục ra sao nếu kịch bản xảy ra**. Hai chiều cần có lời giải thích và bằng chứng độc lập, dù có thể liên quan nhau qua cách dữ liệu được xử lý.

Ma trận L×I hữu ích để tổ chức thảo luận, sàng lọc và ưu tiên kiểm soát, nhưng chỉ là **chỉ số quản trị định tính**. Nó không đo xác suất chính xác, không thay đánh giá tác động, không tự xác định điều kiện pháp lý và không cho phép bỏ qua những hậu quả rất nặng chỉ vì chúng ít gặp. Rủi ro vốn có, rủi ro còn lại và kiểm soát đang đề xuất phải được tách rõ; điểm thấp chỉ có ý nghĩa khi các giả định và kiểm soát có thể kiểm chứng.

Thực hành tốt là **viết kịch bản lấy con người làm trung tâm, giảm thu thập và chia sẻ ngay từ thiết kế, kiểm tra luồng dữ liệu thực tế, công bố minh bạch, bảo vệ quyền của chủ thể dữ liệu, kiểm soát thời hạn lưu và xóa, ghi độ bất định, chọn owner và rà soát khi hoạt động thay đổi**. Khi được tích hợp vào PIA/DPIA và vòng đời phát triển sản phẩm, **Privacy by Design** giúp việc đánh giá rủi ro trở thành những quyết định có trách nhiệm và những biện pháp bảo vệ thực sự cho cá nhân.


