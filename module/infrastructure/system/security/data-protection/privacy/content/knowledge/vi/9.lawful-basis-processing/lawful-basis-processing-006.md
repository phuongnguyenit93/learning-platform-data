# Xử lý để bảo vệ lợi ích thiết yếu

## 1. Lợi ích thiết yếu là gì trong bảo vệ quyền riêng tư?

Trong lĩnh vực bảo vệ dữ liệu cá nhân, **lợi ích thiết yếu** (*vital interests*) nói đến những lợi ích có tầm quan trọng sống còn đối với một con người, điển hình là **tính mạng và sức khỏe thể chất**. Một hoạt động xử lý dữ liệu có thể cần thiết để bảo vệ người đó hoặc một người khác khi đang có mối nguy nghiêm trọng, chẳng hạn cung cấp thông tin liên hệ và tình trạng y tế tối thiểu cho đội cứu hộ trong một sự cố khẩn cấp.

Trong chương **Cơ sở xử lý** của học phần **SECURITY_DATA_PROTECTION_PRIVACY**, bài **Xử lý để bảo vệ lợi ích thiết yếu** giúp người học xác định **khi nào bảo vệ sự an toàn của con người có thể là căn cứ cho một hoạt động xử lý dữ liệu**, và tại sao căn cứ này phải được hiểu chặt chẽ. Mục đích bảo vệ con người không cho phép tổ chức thu thập, phân tích, chia sẻ hay giữ mọi thông tin không giới hạn.

Chủ đề liên hệ trực tiếp với toàn bộ vòng đời quyền riêng tư: xác định mục đích; giảm thu thập; thông báo minh bạch; **Privacy by Design**; xử lý dữ liệu nhạy cảm; chia sẻ trong chuỗi controller–processor; lưu giữ, xóa; thực hiện quyền; và đánh giá tác động quyền riêng tư.

Kết thúc bài, người học có thể:

1. Giải thích ý nghĩa của **vital interests** và phân biệt với **legitimate interests** (lợi ích hợp pháp) hoặc lợi ích thương mại thiết yếu của tổ chức.
2. Đánh giá tính **cần thiết, cấp bách, tương xứng và phạm vi xử lý** của một tình huống bảo vệ tính mạng hoặc sức khỏe.
3. Phân biệt căn cứ xử lý dữ liệu cá nhân thông thường với **điều kiện bổ sung** khi dữ liệu thuộc nhóm đặc biệt/nhạy cảm.
4. Xây dựng quy trình ra quyết định, ghi bằng chứng và phối hợp các bên trong tình huống khẩn cấp.
5. Thiết kế hệ thống cho phép sử dụng hoặc chia sẻ **đúng dữ liệu, đúng người nhận, đúng thời điểm**, rồi dừng, rà soát và xử lý vòng đời dữ liệu.
6. Nhận diện các trường hợp **không đủ điều kiện** để viện dẫn lợi ích thiết yếu, dù mục tiêu nghiệp vụ có thể quan trọng.
7. Áp dụng kiến thức vào nền tảng học trực tuyến và các tình huống có liên quan đến người học.

> **Giới hạn pháp lý:** Thuật ngữ, phạm vi và điều kiện áp dụng khác nhau theo từng khuôn khổ pháp luật. GDPR của Liên minh châu Âu có căn cứ **vital interests** tại Điều 6(1)(d); chế độ xử lý dữ liệu thuộc nhóm đặc biệt có yêu cầu riêng tại Điều 9. Pháp luật Việt Nam cũng có quy định về các trường hợp bảo vệ tính mạng, sức khỏe trong tình huống nhất định. Khi triển khai thực tế, phải kiểm tra **văn bản hiện hành, định nghĩa, điều kiện và nghĩa vụ tương ứng ở nơi hoạt động xử lý chịu sự điều chỉnh**. Không được coi cách diễn đạt của một luật là điều khoản mặc định của mọi luật khác.

## 2. Bản chất của căn cứ bảo vệ lợi ích thiết yếu

### 2.1. Đối tượng được bảo vệ là con người

Căn cứ này hướng vào lợi ích sống còn của **chủ thể dữ liệu hoặc một cá nhân khác**. Ví dụ, người quản lý lớp học có thể cần chia sẻ vị trí và thông tin tình huống của một người gặp nạn với nhân viên cứu hộ nhằm bảo vệ người đó. Hoạt động xử lý cũng có thể được thực hiện để bảo vệ **người thứ ba**, miễn đáp ứng điều kiện luật áp dụng.

Không nên đánh đồng lợi ích sống còn của cá nhân với:

- Mục tiêu tăng doanh thu hoặc tỷ lệ chuyển đổi.
- Chống việc khách hàng rời bỏ dịch vụ.
- Bảo vệ giá trị thương hiệu, uy tín hoặc thị phần.
- Thuận tiện khi vận hành hoặc khi chưa kịp hoàn thiện giao diện xin đồng ý.
- Bảo đảm một tính năng được phát hành đúng thời hạn.
- Phân tích người dùng để dự đoán cơ hội tiếp thị.

Những mục đích này có thể có cơ sở xử lý khác nếu luật cho phép, nhưng **không tự trở thành lợi ích thiết yếu theo nghĩa bảo vệ tính mạng/sức khỏe con người**.

### 2.2. Chỉ xử lý những gì thực sự cần thiết

Điểm then chốt là tính **cần thiết**: nếu không xử lý những thông tin cụ thể đó, khả năng bảo vệ lợi ích sống còn có thể bị ảnh hưởng đáng kể. Cần cân nhắc phương án khác ít xâm nhập hơn nhưng vẫn đủ hiệu quả trong tình huống.

Ví dụ một người học bị bất tỉnh tại buổi thực hành, đội cấp cứu cần biết **vị trí, tình trạng quan sát được và thông tin liên hệ khẩn cấp có liên quan**. Họ thường không cần toàn bộ điểm học tập, danh sách khóa đã xem, hành vi quảng cáo hoặc lịch sử tìm kiếm của người học.

Nói cách khác, căn cứ bảo vệ lợi ích thiết yếu không chỉ trả lời **“vì sao có thể xử lý?”**, mà còn phải gắn với **“xử lý đúng dữ liệu nào và trong phạm vi nào là cần?”**.

### 2.3. Tình huống không cần chờ đến khi mọi hệ thống thất bại

Không nên hiểu rằng hoạt động xử lý chỉ được cân nhắc khi có bằng chứng rằng tình huống đã gây hại. Việc ứng cứu hoặc ngăn ngừa **nguy cơ nghiêm trọng và có căn cứ thực tế** cũng có thể liên quan đến lợi ích sống còn. Tuy nhiên, một dự đoán mơ hồ, suy luận thiếu tin cậy hay mục tiêu phòng ngừa rất xa không tự đủ để mở rộng phạm vi dữ liệu.

Quyết định cần dựa vào mức độ và tính hiện thực của mối nguy, tác dụng của dữ liệu, bối cảnh, giới hạn thời gian và điều kiện theo luật cụ thể.

## 3. Phân biệt vital interests, legitimate interests và consent

Một số thuật ngữ gần nhau về ngôn ngữ nhưng khác đáng kể về pháp lý.

| Khái niệm | Câu hỏi trọng tâm | Ví dụ minh họa | Điều không nên suy luận |
| --- | --- | --- | --- |
| **Lợi ích thiết yếu – vital interests** | Có cần xử lý dữ liệu để bảo vệ lợi ích sống còn của một con người? | Cung cấp thông tin cần cho đội cấp cứu trong sự cố nghiêm trọng | Không bao trùm mọi lợi ích quan trọng của doanh nghiệp |
| **Lợi ích hợp pháp – legitimate interests** | Bên xử lý hoặc bên thứ ba có một lợi ích hợp pháp có thể cân nhắc với quyền cá nhân theo khuôn khổ áp dụng? | Một số hoạt động an toàn, chống gian lận hoặc quản trị dịch vụ khi đáp ứng điều kiện | Không đồng nghĩa “lợi ích thiết yếu”; cần phép cân bằng khi luật yêu cầu |
| **Đồng ý – consent** | Có sự lựa chọn hợp lệ, tự nguyện, cụ thể, được thông tin và thể hiện đúng điều kiện áp dụng? | Người học chủ động bật tính năng tùy chọn | Đồng ý không phải giải pháp cho mọi tình huống, đặc biệt khi người đó không có khả năng đưa ra lựa chọn |
| **Thực hiện hợp đồng** | Có cần xử lý để thực hiện nghĩa vụ hợp đồng cụ thể với cá nhân? | Lưu tiến độ để thực hiện dịch vụ học trực tuyến | Không cho phép mọi loại phân tích hoặc chia sẻ không liên quan |
| **Nghĩa vụ pháp lý** | Có quy định bắt buộc bên liên quan xử lý dữ liệu? | Một nghĩa vụ báo cáo được xác định trong luật | Không thể tự gọi một quy trình nội bộ là nghĩa vụ pháp lý |
| **Nhiệm vụ công/quyền lực công** | Hoạt động phục vụ nhiệm vụ công trong điều kiện luật định? | Một số hoạt động y tế công cộng được pháp luật quy định | Không tự áp dụng cho mọi doanh nghiệp tư nhân |

Bảng trên chỉ giúp định hướng, không có nghĩa mọi căn cứ tồn tại hoặc có điều kiện giống nhau trong từng nước.

### 3.1. Cùng một dữ liệu có thể phục vụ nhiều mục đích

Ví dụ một số điện thoại liên hệ của người học được dùng để:

- Xác nhận tài khoản.
- Gửi nhắc lịch học.
- Liên hệ người thân trong sự cố y tế khẩn cấp.
- Gửi quảng cáo.
- Phân tích khuynh hướng sử dụng dịch vụ.

Đây là những **hoạt động với mục đích khác nhau**. Nếu có tình huống bảo vệ tính mạng, không được lấy đó làm lý do cho các hoạt động còn lại. Mỗi mục đích cần được đánh giá độc lập về cơ sở/điều kiện xử lý, thông báo, quyền và thời hạn.

### 3.2. Không đổi căn cứ để “hợp thức hóa” việc đã làm

Một tính năng thu thập liên tục dữ liệu sức khỏe để quảng cáo không thể được hợp thức hóa về sau chỉ bằng cách đổi nhãn mục đích thành “bảo vệ sức khỏe người dùng”. Hồ sơ về căn cứ và mục đích phải được xác định theo **hoạt động thực tế**, không theo cách đặt tên sau khi có khiếu nại.

## 4. Ví dụ GDPR: hai tầng điều kiện cần phân biệt

GDPR là ví dụ hữu ích vì tách việc xác định **cơ sở xử lý chung** với các điều kiện dành cho **loại dữ liệu đặc biệt**.

### 4.1. Điều 6(1)(d): lợi ích thiết yếu

Điều 6(1)(d) GDPR đề cập trường hợp xử lý **cần thiết để bảo vệ lợi ích thiết yếu của chủ thể dữ liệu hoặc một cá nhân khác**. Đây là một trong các cơ sở pháp lý cho hoạt động xử lý dữ liệu cá nhân thuộc phạm vi GDPR.

Những điểm cần nhớ:

- Phải chứng minh **sự cần thiết** của việc xử lý cụ thể.
- Lợi ích liên quan đến **một con người**, không chỉ lợi ích thương mại của tổ chức.
- Cần xem liệu có cơ sở xử lý thích hợp hơn trong hoàn cảnh thực tế không. GDPR Recital 46 lưu ý căn cứ lợi ích thiết yếu về nguyên tắc chỉ nên dùng khi việc xử lý rõ ràng không thể dựa trên cơ sở pháp lý khác.
- Không mặc định phải đợi đến khi cá nhân mất khả năng đồng ý mới xem xét Điều 6(1)(d). Điều kiện mất khả năng đồng ý được diễn đạt rõ hơn ở một trường hợp riêng dành cho nhóm dữ liệu đặc biệt.

**Lưu ý về cách nói:** Recital 46 giúp diễn giải phạm vi căn cứ; không nên biến nhận xét này thành quy tắc máy móc rằng phải thử và bị từ chối tất cả các cơ sở khác trước khi gọi cấp cứu. Trong khẩn cấp, tổ chức cần một quy trình được chuẩn bị trước để đánh giá nhanh, hợp lý và có ghi nhận.

### 4.2. Điều 9(2)(c): dữ liệu thuộc nhóm đặc biệt

Với dữ liệu thuộc **special categories of personal data** theo GDPR, Điều 9 đặt ra cơ chế bảo vệ bổ sung. Một điều kiện tại **Điều 9(2)(c)** có thể liên quan khi:

1. Việc xử lý **cần thiết** để bảo vệ lợi ích thiết yếu của chủ thể dữ liệu hoặc một cá nhân khác; và
2. Chủ thể dữ liệu **không có khả năng về thể chất hoặc pháp lý để đưa ra sự đồng ý**.

Do đó, **không thể chỉ viện dẫn Điều 6(1)(d) rồi mặc nhiên coi mọi thông tin sức khỏe hoặc sinh trắc được xử lý hợp lệ**. Khi dữ liệu là loại đặc biệt thuộc phạm vi GDPR, cần đánh giá đồng thời một cơ sở ở Điều 6 và một điều kiện thích hợp ở Điều 9(2), có thể là điều kiện khác tùy hoàn cảnh và luật liên quan.

Ví dụ: người học bất tỉnh và nhân viên cấp cứu cần biết một thông tin sức khỏe thiết yếu đã có trong hồ sơ. Tổ chức cần xem xét tính cần thiết và các điều kiện luật định, trong đó tình trạng **không thể đưa ra sự đồng ý** là yếu tố đặc biệt quan trọng nếu muốn dựa vào Điều 9(2)(c).

### 4.3. Dữ liệu không thuộc Điều 9 vẫn phải được bảo vệ

Email, số điện thoại, địa chỉ IP hoặc vị trí không tự động là **special categories** theo Điều 9 GDPR. Tuy nhiên, chúng vẫn có thể là dữ liệu cá nhân, và một lịch sử vị trí rất chi tiết có thể tạo rủi ro lớn. Phải đánh giá toàn bộ **mục đích, sự cần thiết, biện pháp bảo vệ, quyền và khả năng liên kết/suy luận**.

### 4.4. Không sao chép nguyên quy tắc GDPR sang mọi nơi

Pháp luật Việt Nam có cách phân loại dữ liệu cá nhân và quy định riêng về xử lý trong các tình huống bảo vệ tính mạng/sức khỏe. Những yếu tố như **tình huống khẩn cấp, quyền quyết định, chứng minh sự cần thiết, nghĩa vụ thông báo, hồ sơ xử lý và trách nhiệm của các bên** phải đối chiếu văn bản hiện hành. Không suy luận rằng chỉ cần đáp ứng Điều 6/9 GDPR là đã đáp ứng mọi nghĩa vụ ở Việt Nam hoặc quốc gia khác.

## 5. Khung kiểm tra một tình huống lợi ích thiết yếu

Không nên đưa mọi tình huống “có vẻ quan trọng” trực tiếp vào luồng khẩn cấp. Một khung kiểm tra thực hành gồm sáu lớp.

### 5.1. Lớp 1: nguy cơ đối với người nào?

- Người đang có dấu hiệu bị đe dọa tính mạng hoặc tổn hại sức khỏe nghiêm trọng là ai?
- Có người thứ ba có thể bị nguy hiểm không?
- Nguy cơ được xác định từ sự kiện thật, nguồn tin đáng tin hay chỉ là suy đoán?
- Tình huống có giới hạn thời gian thực tế không?

**Không đủ:** “Chúng tôi muốn tăng tỷ lệ người học tích cực để bảo vệ tương lai nghề nghiệp của họ.” Đó có thể là mục tiêu giáo dục có ích nhưng không tự động là một tình huống bảo vệ lợi ích sống còn.

### 5.2. Lớp 2: dữ liệu giúp bảo vệ thế nào?

- Có cần địa điểm hoặc liên hệ để đội cứu hộ đến nơi?
- Có cần thông tin y tế cụ thể để tránh xử lý sai không?
- Có cần chuyển thông tin cho người giám hộ hoặc người liên hệ khẩn cấp?
- Nếu không có thông tin đó, hành động cứu trợ bị ảnh hưởng thế nào?

Một trường dữ liệu có thể hữu ích nhưng **không thiết yếu**. Ví dụ, toàn bộ lịch sử khóa học không cần cho việc xác định vị trí người gặp tai nạn.

### 5.3. Lớp 3: có phương án ít xâm nhập hơn?

Cân nhắc:

- Dùng vị trí hiện tại thay cho lịch sử GPS nhiều tháng.
- Cung cấp hướng dẫn hành động cần thiết thay vì toàn bộ hồ sơ y tế.
- Gọi dịch vụ cứu hộ và cung cấp mô tả tình huống thay vì xuất toàn bộ hồ sơ tài khoản.
- Gửi thông tin trực tiếp cho đầu mối chuyên môn đúng nhiệm vụ thay vì đăng lên nhóm chat rộng.
- Chỉ chia sẻ nội dung cần giải quyết khẩn cấp, không gửi thêm dữ liệu marketing/analytics.

Trong tình huống thời gian rất gấp, không nên biến yêu cầu tài liệu thành rào cản làm chậm cứu hộ. Quy trình được chuẩn bị trước giúp vừa xử lý nhanh vừa giới hạn dữ liệu.

### 5.4. Lớp 4: điều kiện pháp lý nào áp dụng?

Phải kiểm tra:

- Có một cơ sở hợp pháp cho hoạt động xử lý dữ liệu cá nhân không?
- Nếu có dữ liệu đặc biệt/nhạy cảm, có **điều kiện bổ sung** không?
- Người đó có khả năng đồng ý hay không, và điều này quan trọng thế nào đối với điều khoản muốn áp dụng?
- Việc chuyển cho đội cấp cứu, người thân, nhà cung cấp hoặc cơ quan có thẩm quyền có căn cứ/điều kiện thích hợp?
- Có nghĩa vụ hồ sơ, thông báo hoặc giới hạn xử lý riêng theo luật áp dụng không?

### 5.5. Lớp 5: ai được làm gì?

Xác định **người có thẩm quyền kích hoạt**, **người thực hiện thao tác**, **bên nhận** và **người hậu kiểm**. Một vai trò “emergency administrator” không được tự do truy vấn mọi người dùng mà không có lý do cụ thể.

### 5.6. Lớp 6: khi nào ngừng và rà soát?

- Sự cố đã được chuyển cho người có chuyên môn hoặc cơ quan chức năng chưa?
- Hoạt động truy cập đặc biệt cần dừng lúc nào?
- Quyền tạm thời và liên kết chia sẻ đã bị thu hồi chưa?
- Dữ liệu tạm hoặc bản xuất có được xử lý theo chính sách/ngoại lệ hợp lệ?
- Có cần thông báo hoặc phản hồi cho người có dữ liệu khi thích hợp và an toàn?
- Ai xác minh hoạt động không bị sử dụng lại cho mục đích khác?

## 6. Sơ đồ ra quyết định cho tình huống khẩn cấp

~~~mermaid
flowchart TD
    A[Phát hiện nguy cơ nghiêm trọng đối với con người] --> B[Ưu tiên liên hệ đội ứng cứu phù hợp]
    B --> C{Dữ liệu cá nhân có thực sự cần cho ứng cứu?}
    C -->|Không| D[Không thu hoặc chia sẻ dữ liệu không cần]
    C -->|Có| E[Xác định mục đích, đối tượng và dữ liệu tối thiểu]
    E --> F[Kiểm tra cơ sở và điều kiện theo luật áp dụng]
    F --> G{Đủ điều kiện và đúng thẩm quyền?}
    G -->|Chưa rõ| H[Chuyển đầu mối chuyên trách theo quy trình khẩn cấp]
    H --> F
    G -->|Có| I[Chỉ chia sẻ cho bên cần để bảo vệ con người]
    I --> J[Ghi nhận tối thiểu và bảo vệ thông tin]
    J --> K[Dừng truy cập/chia sẻ đặc biệt khi hết nhu cầu]
    K --> L[Hậu kiểm, lưu giữ/xóa và xử lý quyền phù hợp]
~~~

**Lưu ý về vận hành:** Sơ đồ không có ý định thay thế cuộc gọi cấp cứu hoặc hướng dẫn của đội cứu hộ. Với mối nguy tức thời, liên hệ dịch vụ ứng cứu thích hợp và làm theo quy trình an toàn đã có là ưu tiên; việc ghi nhận và thẩm định không được tạo độ trễ không cần thiết trong hành động bảo vệ tính mạng.

## 7. Những tình huống có thể phù hợp

### 7.1. Người học mất ý thức tại buổi học thực hành

Một người học đột ngột bất tỉnh trong phòng học. Nhân viên hỗ trợ cần cung cấp **vị trí phòng, mô tả tình trạng, thông tin liên hệ khẩn cấp nếu có và một số thông tin liên quan thực sự cần** cho đội ứng cứu.

**Phạm vi có thể xem xét:** địa điểm, thời gian, nhận diện đủ để tránh nhầm người và dữ liệu phục vụ cấp cứu. **Không cần mặc định:** toàn bộ hồ sơ học tập, email tiếp thị, lịch sử nhấp chuột hoặc video quan sát đã lưu nhiều tháng.

Nếu hồ sơ có thông tin sức khỏe, cần áp dụng điều kiện bổ sung tương ứng theo pháp luật. Không giả định mọi nhân viên hỗ trợ đều được đọc trọn hồ sơ y tế.

### 7.2. Một người có nguy cơ đe dọa trực tiếp tới tính mạng người khác

Trong tình huống có dấu hiệu đáng tin về mối nguy nghiêm trọng và tức thời với người khác, tổ chức có thể cần chia sẻ thông tin phù hợp với cơ quan/đơn vị có trách nhiệm để bảo vệ con người, theo luật và quy trình áp dụng.

Điều này **không đồng nghĩa** tổ chức được xây hệ thống theo dõi tất cả người học vô thời hạn chỉ để đề phòng một khả năng chưa xác định. Cần phân biệt **phản ứng đối với một nguy cơ cụ thể** và **giám sát dự phòng đại trà**.

### 7.3. Liên hệ người giám hộ hoặc liên hệ khẩn cấp

Một trẻ em gặp sự cố sức khỏe nghiêm trọng khi đang tham gia hoạt động đào tạo. Đơn vị tổ chức có thể cần liên hệ đội cấp cứu và người có trách nhiệm phù hợp. Tính cần thiết của việc chia sẻ số liên hệ khác với việc đưa toàn bộ hồ sơ của trẻ vào một nhóm điều phối rộng.

Cần lưu ý những yêu cầu riêng về dữ liệu trẻ em, người giám hộ và người đại diện theo pháp luật tương ứng với từng khuôn khổ.

### 7.4. Thiên tai hoặc sự kiện nhân đạo đặc biệt

Có thể phát sinh nhu cầu xử lý thông tin tối thiểu để tìm kiếm, cứu nạn, chăm sóc khẩn cấp hoặc hỗ trợ người gặp nguy hiểm. Ví dụ, danh sách người đang mắc kẹt tại một địa điểm và thông tin giúp lực lượng cứu hộ định vị họ.

GDPR Recital 46 đề cập những tình huống có thể liên quan đến giám sát dịch bệnh, tình huống khẩn cấp nhân đạo, thiên tai hoặc thảm họa do con người gây ra. Tuy nhiên, không được xem mọi xử lý phục vụ mục đích “sức khỏe cộng đồng” hoặc nghiên cứu là tự động thuộc căn cứ vital interests; cần đánh giá các cơ sở/điều kiện và quy định đặc thù phù hợp.

## 8. Những tình huống không nên viện dẫn lợi ích thiết yếu

| Đề xuất | Vì sao chưa phải trường hợp điển hình | Hướng đánh giá |
| --- | --- | --- |
| Ghi vị trí của mọi học viên mỗi phút để “đề phòng bất trắc” | Theo dõi liên tục, chưa gắn mối nguy cụ thể hoặc tính cần thiết | Xem phương án ứng cứu theo sự kiện, thông tin liên hệ và quy trình an toàn |
| Dùng lịch sử khóa học để suy luận chẩn đoán sức khỏe | Dự đoán không chắc chắn, dễ kỳ thị, không tự chứng minh nguy cơ sống còn | Đánh giá riêng mục đích, độ chính xác, điều kiện dữ liệu nhạy cảm và tác động |
| Gửi hồ sơ cá nhân cho quảng cáo sức khỏe | Mục đích thương mại, không phải ứng cứu trực tiếp | Xem căn cứ hợp pháp khác và giới hạn mục đích nếu có |
| Lưu mọi thông tin y tế của người học vô thời hạn | Không chứng minh giới hạn dữ liệu và thời hạn | Xác định dữ liệu thật sự cần, lịch lưu giữ và ngoại lệ |
| Chia sẻ danh sách người có bệnh trong toàn công ty | Bên nhận quá rộng, vượt nhu cầu ứng cứu | Chỉ cung cấp thông tin cần thiết cho người có nhiệm vụ |
| Dùng dữ liệu khẩn cấp để huấn luyện mô hình chung | Mục đích thứ cấp khác với ứng cứu ban đầu | Đánh giá độc lập và chỉ xử lý khi có căn cứ/điều kiện phù hợp |
| Cho rằng mọi sự cố mất dịch vụ là tình huống bảo vệ tính mạng | Hệ thống học tập thông thường ngừng hoạt động chưa tự tạo nguy hiểm sống còn | Xem thực tế tác động con người và căn cứ cho xử lý dữ liệu |
| Dùng vital interests vì xin đồng ý mất thời gian | Tiện lợi quy trình không chứng minh điều kiện | Chuẩn bị căn cứ và luồng xử lý phù hợp từ thiết kế |

Một hoạt động có thể mang lợi ích xã hội hoặc phục vụ an toàn nói chung mà vẫn **không đáp ứng điều kiện** của căn cứ cụ thể này.

## 9. Privacy by Design cho quy trình khẩn cấp

**Thiết kế quyền riêng tư ngay từ đầu** giúp tránh hai thái cực: hoặc hệ thống không thể hỗ trợ ứng cứu kịp thời, hoặc bất kỳ nhân viên nào cũng có thể truy cập toàn bộ dữ liệu khi chọn “khẩn cấp”.

### 9.1. Thiết kế dữ liệu tối thiểu

Một chức năng “liên hệ khẩn cấp” nên cân nhắc chỉ các trường thực sự liên quan:

| Nhu cầu | Thông tin có thể cần | Cần tránh mặc định |
| --- | --- | --- |
| Xác định người gặp nạn | Mã/tên đủ phân biệt người trong tình huống | Toàn bộ lịch sử hoạt động học tập |
| Xác định nơi ứng cứu | Vị trí cụ thể của sự cố | Lịch sử GPS dài hạn |
| Liên hệ đúng đầu mối | Số liên hệ khẩn cấp được cung cấp phù hợp | Toàn bộ danh bạ hoặc danh sách tiếp thị |
| Truyền thông tin cho cứu hộ | Dấu hiệu quan sát được, thông tin y tế thiết yếu khi có căn cứ | Toàn bộ hồ sơ sức khỏe hoặc nội dung trao đổi riêng tư |
| Điều phối trong tổ chức | Mã sự cố, trạng thái bàn giao, đầu mối phụ trách | Công khai tên, ảnh và bệnh trạng trên bảng điều khiển rộng |

Một trường “tình trạng sức khỏe” tự do có thể khuyến khích nhập thông tin không cần thiết. Nếu không cần cho mục đích thông thường, nên tránh thu trước hoặc cho phép người dùng cung cấp những thông tin hỗ trợ cụ thể theo điều kiện phù hợp.

### 9.2. Mặc định hạn chế

- Không bật sẵn theo dõi vị trí liên tục chỉ vì tính năng ứng cứu tồn tại.
- Không cho nhân viên thường xem hồ sơ khẩn cấp của mọi người học.
- Không đưa dữ liệu y tế vào log, analytics, ticket hoặc môi trường thử nghiệm không cần thiết.
- Không tự động gửi chi tiết tình huống cho mọi đối tác hoặc người thân chưa phù hợp.
- Không dùng dữ liệu thu trong ứng cứu để phân tích hành vi hoặc tiếp thị.

### 9.3. Chỉ thu khi có tình huống hoặc nhu cầu hợp lệ

Với dữ liệu có tính xâm nhập cao như vị trí chính xác, có thể thiết kế thu **theo sự kiện**, khi người dùng yêu cầu hỗ trợ hoặc khi một tình huống được xác minh trong quy trình. Nhu cầu thực tế có thể khác với thiết bị đeo theo dõi sức khỏe hoặc dịch vụ cảnh báo chuyên dụng; mỗi hệ thống cần đánh giá mục đích, điều kiện pháp lý và tác động riêng.

## 10. Kiểm soát truy cập khẩn cấp và cơ chế break-glass

**Break-glass access** là một cơ chế cho phép truy cập đặc biệt trong tình huống khẩn cấp khi quyền thông thường không đủ. Cơ chế này cần vừa **nhanh** vừa **có trách nhiệm giải trình**.

### 10.1. Các thành phần nên có

1. **Nhận diện người truy cập:** tài khoản riêng được xác thực, tránh dùng chung mật khẩu.
2. **Vai trò hợp lệ:** người được giao nhiệm vụ ứng cứu hoặc đầu mối xử lý tình huống.
3. **Mục đích cụ thể:** mã sự cố, loại nguy cơ và lý do cần truy cập.
4. **Phạm vi hẹp:** chỉ hồ sơ liên quan và những trường thực sự cần thiết.
5. **Thời hạn:** quyền đặc biệt hết hiệu lực khi khẩn cấp kết thúc hoặc khi tới ngưỡng đã định.
6. **Ghi nhật ký tối thiểu nhưng đủ:** ai, lúc nào, hồ sơ nào, thao tác nào, căn cứ sự cố.
7. **Hậu kiểm:** xác minh việc dùng quyền đúng mục đích, xử lý lạm dụng, khôi phục quyền thông thường.
8. **Giám sát ngoại lệ:** cảnh báo truy cập diện rộng, lặp lại hoặc không liên kết với sự cố hợp lệ.

### 10.2. Ví dụ quy tắc phân quyền

~~~text
Yêu cầu truy cập khẩn cấp:
    actor phải được xác thực
    actor phải có vai trò ứng cứu được ủy quyền
    phải có một sự cố thực tế cần xử lý
    phải xác định hồ sơ và loại dữ liệu thiết yếu
    hệ thống cấp quyền truy cập tối thiểu, có thời hạn
    hệ thống lưu chứng cứ truy cập ở mức cần thiết
    sau sự cố: thu hồi quyền và hậu kiểm
~~~

Đây là **mô hình nguyên tắc**, không phải đoạn mã thay thế việc đánh giá điều kiện pháp lý. Nếu một thao tác mở rộng vượt phạm vi, cần có cơ chế xin phê duyệt hoặc điều phối phù hợp mà không làm trễ ứng cứu.

### 10.3. Nhật ký khẩn cấp cũng cần bảo vệ

Audit log của thao tác break-glass có thể chứa định danh cá nhân, mã hồ sơ hoặc mô tả sự cố. Không nên ghi nguyên nội dung y tế hoặc thông tin đời tư vào log chỉ để chứng minh việc truy cập. Phải áp dụng phân quyền, bảo vệ tính toàn vẹn và lịch lưu giữ theo mục đích/nghĩa vụ.

## 11. Chia sẻ với đội cấp cứu, người thân và bên thứ ba

Trong một tình huống khẩn cấp, chia sẻ dữ liệu thường cần xảy ra nhanh nhưng vẫn phải xác định **đúng bên nhận và đúng mục đích**.

### 11.1. Ai cần nhận?

- Đơn vị cấp cứu hoặc cơ quan có trách nhiệm chuyên môn phù hợp.
- Người đang trực tiếp điều phối hiện trường.
- Người liên hệ khẩn cấp hoặc người có trách nhiệm với cá nhân khi phù hợp.
- Nhà cung cấp dịch vụ hỗ trợ kỹ thuật nếu họ thật sự cần xử lý dữ liệu theo nhiệm vụ và chỉ dẫn.

Không mặc định:

- Mọi nhân viên trong tổ chức.
- Toàn bộ người tham gia lớp.
- Các nhà cung cấp analytics hoặc quảng cáo.
- Kênh chat rộng mà thành viên không có vai trò ứng cứu.
- Các đối tác thương mại không có nhiệm vụ trong sự cố.

### 11.2. Chia sẻ một nội dung cần thiết không có nghĩa chuyển cả hồ sơ

Ví dụ khi liên hệ đội cứu hộ, có thể cần nói “người học ở phòng B2, đang bất tỉnh, cần hỗ trợ ngay”, nhưng không có lý do mặc định để đính kèm danh sách tất cả khóa học, điểm số hoặc hồ sơ tuyển sinh.

Phân biệt **đầu ra phục vụ hành động** với **dữ liệu gốc**. Trong nhiều trường hợp, người tổ chức chỉ cần biết “đưa người học đến phòng y tế theo hướng dẫn”, không cần biết nguyên nhân y tế chi tiết.

### 11.3. Các câu hỏi trước khi truyền

| Câu hỏi | Ví dụ cần kiểm tra |
| --- | --- |
| Người nhận có thẩm quyền và nhiệm vụ thực tế không? | Đầu mối cứu hộ đã được xác minh |
| Có cần trường dữ liệu cụ thể không? | Địa điểm, thông tin nhận diện vừa đủ, dấu hiệu cần cấp cứu |
| Kênh truyền có phù hợp hoàn cảnh không? | Điện thoại/đường dây chuyên trách hoặc hệ thống bảo mật phù hợp |
| Có khả năng gửi nhầm hoặc gửi rộng không? | Danh sách người nhận, quyền xem nhóm chat |
| Bên nhận có dùng dữ liệu cho mục đích khác không? | Chỉ ứng cứu theo nhiệm vụ và luật áp dụng |
| Dữ liệu đã đi đến đâu sau truyền? | Ticket, file, hệ thống nhà cung cấp, bản ghi cuộc gọi |
| Khi kết thúc, bản sao và quyền truy cập được xử lý thế nào? | Thu hồi link, xóa/hạn chế theo chính sách phù hợp |

Trong khẩn cấp, phương tiện liên lạc thực tế có thể bị hạn chế. Quy trình chuẩn bị trước nên thiết lập kênh phù hợp để không phải tạo các giải pháp tùy tiện khi đang ứng cứu.

## 12. Controller, processor và trách nhiệm thực tế

Một tổ chức giáo dục có thể giữ vai trò **controller** đối với hồ sơ người học. Nhà cung cấp lưu trữ, hệ thống quản lý người học hoặc dịch vụ thông báo có thể là **processor** đối với hoạt động xử lý thay mặt theo chỉ dẫn; vai trò phải được xác định theo thực tế và pháp luật áp dụng.

| Vai trò | Trách nhiệm cần làm rõ trong tình huống |
| --- | --- |
| Chủ thể dữ liệu | Người có thông tin liên quan; quyền và lợi ích được bảo vệ theo pháp luật |
| Controller | Xác định mục đích, căn cứ/điều kiện, phạm vi, người nhận, quy trình và trách nhiệm giải trình |
| Processor | Thực hiện hoạt động được giao, hỗ trợ thao tác khẩn cấp và bảo vệ dữ liệu theo nghĩa vụ/chỉ dẫn hợp lệ |
| Subprocessor | Chỉ tham gia phần xử lý được phép và chịu ràng buộc tương ứng |
| Bên nhận độc lập | Có thể có nhiệm vụ và nghĩa vụ riêng, cần đánh giá vai trò/căn cứ nhận dữ liệu |
| Đội ứng cứu, nhân viên hiện trường | Cần kênh thông tin và quyền tiếp cận đúng nhiệm vụ, không tự mở rộng mục đích |

**Hợp đồng xử lý dữ liệu (DPA)** và quy trình vận hành nên dự liệu các trường hợp cần hỗ trợ khẩn cấp: kênh liên hệ, người có thẩm quyền yêu cầu, bảo mật, thời hạn phản hồi và trách nhiệm ghi nhận. Không thể chỉ dựa vào dòng “processor sẽ hỗ trợ khi cần” nếu giao diện hoặc API không cho phép thao tác nhanh trong phạm vi cần thiết.

Một processor cũng có thể có **nghĩa vụ pháp luật trực tiếp** trong tình huống nhất định; không suy luận rằng mọi xử lý đều được phép chỉ vì controller ra chỉ dẫn. Cần kiểm tra quy định hiện hành và điều khoản áp dụng.

## 13. Thu thập trước dữ liệu liên hệ khẩn cấp: lợi ích và giới hạn

Nhiều nền tảng hỏi người học một **người liên hệ khẩn cấp** ngay khi đăng ký. Đây là hoạt động **thu thập trước khi xảy ra sự cố**, khác với hoạt động **dùng dữ liệu khi đã có khẩn cấp**.

Vì vậy, cần đánh giá độc lập:

- Có thực sự cần thu thông tin liên hệ cho dịch vụ học trực tuyến thuần túy không?
- Hoạt động học có yêu cầu đến địa điểm thực tế, tiếp xúc thiết bị hoặc rủi ro liên quan không?
- Thông tin liên hệ của người thứ ba được cung cấp theo cơ chế và thông báo nào?
- Có thể cung cấp trường này như tính năng **tùy chọn hoặc theo hoàn cảnh**, thay cho yêu cầu tất cả học viên?
- Những nhân sự nào được xem số liên hệ? Có dùng số để tiếp thị không?
- Dữ liệu liên hệ được rà soát cập nhật, xóa khi hết mục đích hoặc khi tài khoản kết thúc ra sao?

**Không suy luận:** vì lúc khẩn cấp có thể cần số điện thoại nên mặc định hợp pháp để thu trước toàn bộ bệnh án, GPS hoặc danh bạ của mọi người học. Cơ sở thu thập ban đầu và cơ sở sử dụng trong tình huống khẩn cấp phải được đánh giá theo hoạt động cụ thể.

## 14. Các tình huống có dữ liệu sức khỏe và dữ liệu đặc biệt

### 14.1. Tại sao dữ liệu sức khỏe cần điều kiện bổ sung?

Thông tin sức khỏe có thể ảnh hưởng lớn đến quyền riêng tư, danh dự, cơ hội học tập hoặc việc bị phân biệt đối xử. Trong một số khuôn khổ, đây là dữ liệu nhạy cảm hoặc nhóm đặc biệt được điều chỉnh bằng điều kiện riêng.

**Ví dụ:** Người học đang bất tỉnh, hệ thống có một cảnh báo về tình trạng dị ứng có thể liên quan đến cấp cứu. Việc cung cấp thông tin tối thiểu cho đội y tế có thể cần thiết, nhưng tổ chức phải xem điều kiện pháp lý tương ứng với loại dữ liệu, người nhận và tình trạng người học, không chỉ nêu chung “mục đích tốt”.

### 14.2. Không tự suy đoán bệnh từ lịch sử truy cập

Một hệ thống phân tích thấy người học xem nhiều bài về sức khỏe tâm thần rồi gắn nhãn “có khả năng mắc bệnh”. Nhãn này có thể sai và gây tổn hại nếu được dùng để quyết định hoặc chia sẻ.

Chỉ vì dữ liệu liên quan đến sức khỏe không có nghĩa có **nguy cơ tức thời đối với tính mạng**. Không nên thiết kế “tự động kích hoạt khẩn cấp” dựa trên suy luận yếu, hoặc theo dõi người học diện rộng rồi viện dẫn lợi ích thiết yếu. Cần đánh giá tính cần thiết, độ tin cậy, hậu quả, cơ sở xử lý, điều kiện dữ liệu nhạy cảm, giám sát con người và phương án hỗ trợ ít xâm nhập hơn.

### 14.3. Người có thể gặp khó khăn trong việc đưa ra lựa chọn

Một tình huống khẩn cấp có thể khiến cá nhân mất ý thức hoặc không thể bày tỏ ý chí. **Sự mất khả năng đồng ý không phải là giấy phép xử lý vô hạn**. Phải đánh giá mức dữ liệu thật sự cần, mục đích ứng cứu và các điều kiện pháp lý tương ứng.

Sau khi cá nhân có khả năng tiếp nhận thông tin, cần xem nghĩa vụ minh bạch, xử lý yêu cầu quyền và các bước tiếp theo theo pháp luật áp dụng, không mặc định tổ chức giữ mãi dữ liệu với lý do đã có tình huống khẩn cấp.

## 15. Trẻ em và người dễ bị tổn thương

Trong trường hợp người học là trẻ em hoặc người cần hỗ trợ đặc biệt, một số quyết định xử lý còn liên quan đến quy định về **tuổi, người đại diện, mức bảo vệ cao hơn và phương thức truyền thông phù hợp**.

Ví dụ một trẻ gặp sự cố sức khỏe tại buổi học thực tế. Nhân viên có thể cần phối hợp với đội cấp cứu và người giám hộ thích hợp. Việc này không tự làm cho mọi dữ liệu của trẻ trở thành “dữ liệu đặc biệt” theo mọi luật, nhưng **đối tượng dễ bị tổn thương** là yếu tố phải tính đến trong đánh giá rủi ro và phạm vi chia sẻ.

Nên chuẩn bị:

- Quy trình liên hệ người giám hộ khi phù hợp và không gây trì hoãn ứng cứu.
- Danh sách đầu mối có quyền truy cập tối thiểu.
- Hướng dẫn không chia sẻ hình ảnh, chẩn đoán hoặc thông tin riêng tư của trẻ vào các kênh không cần.
- Quy trình lưu giữ và xóa hồ sơ sự cố.
- Cách trả lời yêu cầu của trẻ hoặc người đại diện theo luật và bối cảnh thực tế.

## 16. Minh bạch trong và sau sự cố

Trong một sự cố cấp bách, việc cung cấp toàn bộ thông báo trước khi xử lý có thể không khả thi. Tuy vậy, **minh bạch vẫn là một nghĩa vụ cần được đánh giá**, tùy pháp luật, ngoại lệ và bối cảnh.

### 16.1. Chuẩn bị thông báo ngay từ thiết kế

Một dịch vụ có kịch bản ứng cứu có thể giải thích trong thông báo quyền riêng tư:

- Những loại dữ liệu có thể được sử dụng để xử lý sự cố an toàn nghiêm trọng.
- Các bên nhận theo chức năng, như lực lượng ứng cứu hoặc người liên hệ khẩn cấp.
- Mục đích, điều kiện xử lý và giới hạn phạm vi.
- Cách lưu giữ, bảo vệ và thực hiện quyền theo luật.

Không nên mô tả quá rộng kiểu “chúng tôi được quyền dùng bất kỳ dữ liệu nào nếu thấy cần thiết”. Một thông báo đúng chỉ có giá trị nếu hệ thống thực sự giới hạn hoạt động.

### 16.2. Khi sự cố đã ổn định

Đội phụ trách nên xem:

1. Cá nhân có cần được giải thích về dữ liệu đã được dùng/chia sẻ theo luật áp dụng không?
2. Có ngoại lệ hợp lệ nào về thời điểm, phạm vi hoặc hình thức thông báo không?
3. Có bên nhận nào cần xác nhận dừng xử lý hoặc trả/xóa dữ liệu?
4. Hệ thống có phát sinh dữ liệu phụ như recording, log truy cập, ảnh chụp hoặc ticket?
5. Cá nhân có thể thực hiện quyền nào đối với dữ liệu và thông tin sự cố?

Không nên đưa ra một cam kết giống nhau cho mọi trường hợp nếu pháp luật còn quy định ngoại lệ hoặc giới hạn về an toàn và bảo mật.

## 17. Thực hiện quyền của chủ thể dữ liệu

Dữ liệu được dùng để bảo vệ lợi ích sống còn **không mặc nhiên mất mọi cơ chế bảo vệ quyền**. Tùy khuôn khổ áp dụng, cá nhân có thể có quyền được thông tin, truy cập, chỉnh sửa, xóa, hạn chế xử lý, phản đối hoặc quyền khác với giới hạn/ngoại lệ tương ứng.

Một yêu cầu truy cập có thể hỏi: “Trong sự cố ngày đó, ai đã xem hồ sơ và những thông tin gì đã được chia sẻ?”

Để trả lời có căn cứ, tổ chức cần lưu **dấu vết xử lý thích hợp** mà không sao chép tràn lan chính dữ liệu nhạy cảm. Hồ sơ có thể gồm mã sự cố, thời gian, loại dữ liệu, vai trò người nhận, hành động và kết quả; nội dung nhạy cảm cần được truy xuất qua kênh có quyền hạn thay vì nhúng vào log tổng hợp.

### 17.1. Yêu cầu xóa sau khi ứng cứu

Một người học yêu cầu xóa dữ liệu liên quan sự cố. Tổ chức phải phân biệt:

- Dữ liệu tạm đã hết mục đích có thể cần xóa.
- Thông tin trong hồ sơ nghiệp vụ được giữ theo một nghĩa vụ hợp lệ nếu có.
- Audit log có thể có mục đích an toàn hoặc giải trình riêng với thời hạn và kiểm soát riêng.
- Các bản sao tại nhà cung cấp, ticket, kênh liên lạc cần được xem xét.
- Ngoại lệ pháp lý và khả năng xử lý kỹ thuật phải được đánh giá, ghi nhận và giải thích phù hợp.

**Ẩn một mục trong giao diện không đồng nghĩa đã xóa**. Cũng không nên hứa “xóa mọi thông tin ngay lập tức” khi một phần hồ sơ phải giữ hợp lệ; phản hồi cần mô tả đúng phạm vi và căn cứ.

## 18. Lưu giữ và xóa: kết thúc khẩn cấp thì sao?

Một căn cứ phục vụ ứng cứu chỉ giải thích vì sao **một số thao tác xử lý cụ thể** có thể cần thiết trong tình huống; nó không mặc nhiên chứng minh nhu cầu giữ dữ liệu vĩnh viễn.

~~~mermaid
flowchart LR
    A[Nguy cơ được phát hiện] --> B[Thông tin tối thiểu phục vụ ứng cứu]
    B --> C[Chia sẻ đúng bên nhận]
    C --> D[Ứng cứu hoàn tất hoặc bàn giao]
    D --> E[Thu hồi quyền, dừng luồng khẩn cấp]
    E --> F[Phân loại hồ sơ phải giữ và dữ liệu tạm]
    F --> G[Xóa, hạn chế hoặc giữ theo cơ sở hợp lệ]
    G --> H[Hậu kiểm và chứng cứ]
~~~

| Nơi chứa thông tin | Câu hỏi lưu giữ |
| --- | --- |
| Hồ sơ người học | Thông tin nào cần tiếp tục để vận hành dịch vụ hoặc theo nghĩa vụ? |
| Hệ thống ứng cứu | Dữ liệu nào chỉ cần trong sự cố, khi nào xóa? |
| Audit log truy cập đặc biệt | Cần giữ những dấu vết nào để giải trình và bao lâu? |
| Ticket hỗ trợ | Có đính kèm thông tin sức khỏe hoặc ảnh chụp không? |
| Kênh liên lạc/chat | Có bản sao thông tin khẩn cấp trong nhóm rộng? |
| Nhà cung cấp | Họ lưu bao lâu và có cơ chế xác nhận xóa/hoàn trả? |
| Backup | Vòng đời bản sao và kiểm soát khi phục hồi là gì? |

Một lịch lưu giữ đúng cần xét **mục đích mới nếu có, nghĩa vụ pháp lý, mức độ nhạy cảm, quyền, khả năng xóa và bản sao**. Không lấy “đã từng khẩn cấp” làm lý do bảo lưu dữ liệu không giới hạn.

## 19. Ghi nhận quyết định để giải trình mà không cản trở cấp cứu

Trong tình huống khẩn cấp, người xử lý có thể không có thời gian hoàn thiện một báo cáo dài. Vì vậy, thiết kế quy trình theo **hai giai đoạn**:

1. **Trong ứng cứu:** ghi tối thiểu các dữ kiện cần để thực thi và truy vết, hoặc tự động ghi an toàn khi truy cập.
2. **Sau khi ổn định:** hoàn thiện hồ sơ đánh giá, loại dữ liệu đã dùng, bên nhận, căn cứ, ngoại lệ, quyết định lưu giữ và bước khắc phục nếu có.

### 19.1. Mẫu nhật ký quyết định

~~~yaml
# Mẫu học tập; không phải biểu mẫu pháp lý bắt buộc.
incident_id: emergency-illustration-001
trigger: credible_immediate_threat_to_person
person_at_risk: linked_to_restricted_case_record
purpose: enable_appropriate_emergency_response
processing_necessity: documented_against_actual_need
legal_basis: assessed_under_applicable_law
special_data_condition: separately_assessed_if_relevant
data_used:
  - minimally_required_identity
  - incident_location
  - essential_emergency_details
recipients:
  - verified_emergency_response_contact
authorized_by: approved_emergency_role
access_start: recorded_in_secure_audit
access_end: recorded_and_reviewed
copies_and_deletion: reviewed_against_retention_policy
post_incident_review: required
privacy_notice_and_rights: assessed_after_stabilization
~~~

Các trường như **assessed_under_applicable_law** là chỗ cần điền bằng **kết luận thực tế và bằng chứng**. Không nên để chúng là giá trị mặc định rồi coi hồ sơ đã hoàn tất.

### 19.2. Tránh ghi nội dung nhạy cảm vào chính hệ thống kiểm toán

Thay vì ghi nguyên bệnh án vào audit log, hãy ghi **loại thông tin được truy cập, ai truy cập, khi nào, đối tượng hồ sơ và căn cứ sự cố**. Dữ liệu chuyên môn chỉ nên tồn tại ở hệ thống được bảo vệ riêng khi thật sự cần thiết.

## 20. Ứng phó sự cố bảo mật trong quá trình chia sẻ khẩn cấp

Một sự cố ứng cứu có thể kéo theo rủi ro thứ cấp: gửi nhầm hồ sơ cho người ngoài, để lộ link chia sẻ, nhân viên vượt quyền hoặc công cụ nhắn tin giữ bản sao dữ liệu nhạy cảm.

Quy trình cần chuẩn bị:

1. **Xác nhận phạm vi rò rỉ:** loại dữ liệu, người bị ảnh hưởng, thời gian, bên nhận thực tế.
2. **Chặn việc lộ tiếp:** thu hồi quyền/link, dừng luồng, giới hạn bản sao nếu có thể.
3. **Bảo toàn bằng chứng tối thiểu:** tránh gửi toàn bộ dữ liệu nhạy cảm tới kênh điều tra rộng.
4. **Đánh giá hậu quả đối với con người:** kỳ thị, đe dọa an toàn, gian lận, mất riêng tư hoặc sử dụng sai mục đích.
5. **Xem nghĩa vụ thông báo:** thời hạn, điều kiện và đầu mối theo pháp luật áp dụng.
6. **Phối hợp bên nhận/processor:** yêu cầu xác nhận phạm vi, kiểm soát, xóa hoặc hạn chế dữ liệu theo nghĩa vụ phù hợp.
7. **Sửa nguyên nhân:** quyền, quy trình xác minh người nhận, mẫu thông báo, giao diện break-glass, chính sách dữ liệu tạm.
8. **Hậu kiểm:** kiểm tra truy cập bất thường và khả năng lặp lại.

**Việc chia sẻ dữ liệu để cứu hộ có thể hợp lệ nhưng vẫn xảy ra lỗi bảo mật.** Cơ sở xử lý và an toàn thông tin là hai câu hỏi khác nhau; mục đích tốt không xóa bỏ trách nhiệm phòng ngừa và ứng phó.

## 21. Khi nào nên thực hiện PIA/DPIA?

**Privacy Impact Assessment (PIA)** và, trong những khuôn khổ có yêu cầu, **Data Protection Impact Assessment (DPIA)** giúp xác định rủi ro với cá nhân trước khi xây hệ thống xử lý. Quy trình khẩn cấp cũng cần được thiết kế trước, thay vì đợi xảy ra sự cố mới xem dữ liệu đi đâu.

Các dấu hiệu cần xem xét kỹ:

- Thu vị trí chính xác hoặc dữ liệu sức khỏe để hỗ trợ ứng cứu.
- Xử lý dữ liệu trẻ em/người dễ bị tổn thương.
- Truy cập đặc quyền vào hồ sơ nhạy cảm.
- Xây hệ thống giám sát liên tục để phát hiện nguy cơ chưa xác định.
- Phân tích tự động nhằm dự đoán nguy cơ tự gây hại hoặc tình trạng bệnh.
- Chia sẻ với nhiều nhà cung cấp hoặc qua nhiều quốc gia.
- Dùng camera, âm thanh, sinh trắc hoặc dữ liệu từ cảm biến nhạy cảm.
- Tạo kho tình huống khẩn cấp có thể liên kết nhiều người và bản ghi dài hạn.

### 21.1. Mẫu sổ rủi ro

| Hoạt động | Tổn hại có thể xảy ra | Kiểm soát đề xuất |
| --- | --- | --- |
| Quyền break-glass mở rộng cho mọi nhân viên | Truy cập trái phép hồ sơ sức khỏe | Vai trò hạn chế, mã sự cố, hết hạn quyền, hậu kiểm |
| Ghi GPS liên tục để đề phòng nguy hiểm | Theo dõi hành vi, lộ lịch trình | Thu theo sự kiện nếu đáp ứng nhu cầu, giảm độ chính xác |
| Thu trước toàn bộ bệnh án của người học | Lộ dữ liệu nhạy cảm không cần thiết | Hỏi thông tin hỗ trợ tối thiểu, xác định điều kiện xử lý |
| Chia sẻ hồ sơ vào nhóm chat rộng | Dữ liệu khó thu hồi, nhiều người tiếp nhận | Kênh ứng cứu chuyên trách và hạn chế nội dung |
| Mô hình gắn nhãn nguy cơ y tế từ hành vi học | Chẩn đoán sai, kỳ thị và can thiệp thiếu căn cứ | Kiểm tra tính cần thiết/độ tin cậy, giới hạn suy luận, đánh giá riêng |
| Nhà cung cấp giữ dữ liệu sau sự cố | Dùng lại sai mục đích hoặc lộ dữ liệu về sau | Hợp đồng, thời hạn, xác nhận xóa và giám sát |
| Không lưu bất kỳ dấu vết nào | Khó chứng minh truy cập đúng hoặc phát hiện lạm dụng | Audit metadata tối thiểu được bảo vệ |

Đánh giá tốt mô tả **khả năng xảy ra tổn hại, mức ảnh hưởng, phương án giảm thiểu, rủi ro còn lại, người phê duyệt và cách đo kiểm**. Cần tránh việc đưa hoạt động giám sát đại trà vào hệ thống chỉ vì một kịch bản khẩn cấp giả định chưa đủ căn cứ.

## 22. Tình huống xuyên suốt: lớp học trực tuyến kết hợp buổi thực hành

### 22.1. Bối cảnh

Nền tảng giả định **Học An Toàn** cung cấp bài trực tuyến và một số buổi thực hành tại cơ sở. Hệ thống lưu tên người học, mã lớp, email, lịch học và một số thông tin hỗ trợ được người học cung cấp theo điều kiện phù hợp. Trong một buổi thực hành, nhân viên phát hiện người học **mất ý thức**.

Nhóm vận hành đề xuất:

1. Mở quyền đọc toàn bộ hồ sơ người học cho mọi giảng viên.
2. Gửi hồ sơ sức khỏe đầy đủ vào nhóm chat chung.
3. Gọi cấp cứu và cung cấp vị trí phòng học, tình trạng quan sát được cùng thông tin thật sự cần.
4. Gửi email cho bộ phận marketing để họ theo dõi “mức quan tâm đến chương trình an toàn”.
5. Sau sự cố, tiếp tục giữ nguyên bản xuất hồ sơ trên máy cá nhân của nhân viên.

### 22.2. Phân tích lựa chọn

| Đề xuất | Đánh giá | Hướng xử lý |
| --- | --- | --- |
| Mở mọi hồ sơ cho mọi giảng viên | Phạm vi quá rộng, không gắn đúng nhiệm vụ | Break-glass theo hồ sơ/sự cố và quyền giới hạn |
| Gửi toàn bộ hồ sơ sức khỏe lên chat rộng | Không chứng minh tính cần thiết hoặc đúng bên nhận | Chỉ chuyển thông tin y tế thiết yếu cho đầu mối chuyên môn theo điều kiện phù hợp |
| Liên hệ cấp cứu, cung cấp dữ liệu đủ để ứng cứu | Phù hợp hơn với mục đích bảo vệ con người | Ưu tiên cứu hộ, xác minh kênh và hạn chế dữ liệu |
| Chuyển dữ liệu sự cố cho marketing | Mục đích thứ cấp không liên quan ứng cứu | Không dùng căn cứ vital interests để cho phép tiếp thị |
| Giữ file xuất trên máy cá nhân không thời hạn | Tăng nguy cơ lộ và lệch lịch lưu giữ | Thu hồi hoặc xử lý theo chính sách, ngoại lệ hợp lệ và bằng chứng |

### 22.3. Luồng xử lý được thiết kế lại

~~~mermaid
flowchart TD
    A[Nhân viên phát hiện người học bất tỉnh] --> B[Ưu tiên liên hệ dịch vụ cấp cứu]
    B --> C[Điều phối viên được ủy quyền xác định hồ sơ liên quan]
    C --> D[Truy cập tối thiểu theo sự cố nếu cần]
    D --> E[Cung cấp địa điểm và thông tin thiết yếu cho cứu hộ]
    E --> F[Bàn giao và xác nhận kết thúc quyền đặc biệt]
    F --> G[Kiểm tra log truy cập và bản sao đã tạo]
    G --> H[Lưu giữ, hạn chế hoặc xóa theo căn cứ và chính sách]
    H --> I[Minh bạch, thực hiện quyền và hậu kiểm khi áp dụng]
~~~

### 22.4. Câu hỏi vận hành

- Nếu người học không thể xác nhận danh tính, cần đối chiếu những thông tin nào để tránh nhầm hồ sơ?
- Nếu hệ thống bị mất mạng, có cách liên hệ đội cứu hộ mà không phải xuất toàn bộ dữ liệu trước không?
- Nếu một nhân viên có quyền khẩn cấp dùng quyền để xem hồ sơ người khác, ai phát hiện và xử lý?
- Nếu thông tin khẩn cấp có dữ liệu sức khỏe, luật áp dụng đặt ra điều kiện nào?
- Nếu đội cứu hộ cần một thông tin chưa có, tổ chức có được tự suy luận từ dữ liệu học tập không?
- Sau khi người học tỉnh lại, nghĩa vụ minh bạch và quyền yêu cầu xem dữ liệu đã dùng được xử lý ra sao?

## 23. Mẫu quy trình vận hành khẩn cấp

Một quy trình nội bộ có thể được tổ chức theo các giai đoạn sau.

### Giai đoạn A: chuẩn bị trước sự cố

- Xác định loại khẩn cấp mà dịch vụ có thể gặp, phạm vi và chủ thể liên quan.
- Rà soát cơ sở/điều kiện xử lý theo pháp luật áp dụng.
- Thiết kế dữ liệu tối thiểu, quyền, kênh và người liên hệ.
- Tạo quy trình break-glass có giới hạn, bảo mật và audit.
- Lập sơ đồ các nhà cung cấp/điểm chia sẻ có thể tham gia.
- Diễn tập những tình huống phù hợp, bao gồm offline và sai người nhận.
- Thiết kế tài liệu hậu kiểm, quyền và lịch lưu giữ.

### Giai đoạn B: hành động trong sự cố

- Ưu tiên an toàn tính mạng và liên hệ lực lượng ứng cứu.
- Xác định dữ liệu thực sự cần để giúp đỡ.
- Truy cập/chia sẻ qua người và kênh phù hợp.
- Không gửi dư dữ liệu hoặc mở quyền rộng không cần.
- Ghi chứng cứ tối thiểu bằng cơ chế đã chuẩn bị trước.

### Giai đoạn C: khi sự cố ổn định

- Dừng/thu hồi quyền khẩn cấp.
- Xác minh ai đã truy cập và ai nhận dữ liệu.
- Xử lý bản sao và lịch lưu giữ.
- Đánh giá nghĩa vụ thông báo, quyền và ngoại lệ.
- Hậu kiểm quy trình và sửa các điểm yếu.

Quy trình phải được thực thi bằng **giao diện, API, quyền, cấu hình và kiểm thử**, không chỉ là một văn bản ký duyệt.

## 24. Checklist đánh giá nhanh

### A. Mục đích và điều kiện

- [ ] Có mối nguy nghiêm trọng, có căn cứ đối với tính mạng/sức khỏe một người cụ thể hoặc nhóm người không?
- [ ] Đã phân biệt lợi ích thiết yếu của cá nhân với lợi ích kinh doanh?
- [ ] Dữ liệu cụ thể có cần thiết cho hành động bảo vệ không?
- [ ] Đã xem phương án ít dữ liệu hơn mà vẫn ứng cứu hiệu quả?
- [ ] Đã xác định một cơ sở xử lý theo luật áp dụng?
- [ ] Nếu có dữ liệu nhạy cảm/đặc biệt, đã kiểm tra điều kiện bổ sung riêng?
- [ ] Không mặc định “không thể đồng ý” là giấy phép xử lý mọi thông tin?
- [ ] Mục đích khẩn cấp không bị dùng lại cho marketing/analytics?

### B. Người nhận và biện pháp kỹ thuật

- [ ] Đã xác định người có thẩm quyền kích hoạt, truy cập và hậu kiểm?
- [ ] Phạm vi dữ liệu, cá nhân và thời hạn quyền là tối thiểu?
- [ ] Có kênh liên hệ đội ứng cứu phù hợp và đáng tin cậy?
- [ ] Không công khai thông tin sức khỏe vào nhóm rộng?
- [ ] Processor và subprocessor có vai trò/chỉ dẫn rõ ràng khi tham gia?
- [ ] Có audit metadata đủ kiểm chứng nhưng không nhân bản dữ liệu nhạy cảm?
- [ ] Không tạo luồng theo dõi liên tục chỉ vì một kịch bản dự phòng chung?

### C. Kết thúc và quyền

- [ ] Có điểm dừng xử lý đặc biệt và thu hồi quyền?
- [ ] Đã rà soát bản sao tại hệ thống, chat, ticket, export và nhà cung cấp?
- [ ] Có chính sách lưu giữ/xóa và xử lý ngoại lệ hợp lệ?
- [ ] Đã xác định nghĩa vụ minh bạch và thực hiện quyền sau sự cố?
- [ ] Có quy trình xử lý nếu chia sẻ nhầm hoặc lạm dụng break-glass?
- [ ] Đã sàng lọc nhu cầu PIA/DPIA cho kiến trúc xử lý?
- [ ] Có người chịu trách nhiệm và bằng chứng hậu kiểm?

## 25. Những hiểu lầm cần tránh

| Hiểu lầm | Điều cần nhớ |
| --- | --- |
| “Vital interests là lợi ích quan trọng của công ty.” | Trọng tâm là lợi ích sống còn của con người. |
| “Có lợi ích thiết yếu thì có thể dùng mọi dữ liệu đang có.” | Phải chứng minh sự cần thiết và giới hạn phạm vi. |
| “Cứ liên quan sức khỏe là được xử lý theo vital interests.” | Dữ liệu sức khỏe và mục đích xử lý cần điều kiện riêng; không mặc nhiên có nguy cơ sống còn. |
| “Điều 6(1)(d) GDPR là đủ cho mọi dữ liệu đặc biệt.” | Khi Điều 9 áp dụng, cần điều kiện thích hợp theo Điều 9(2). |
| “Điều 9(2)(c) GDPR không liên quan khả năng đồng ý.” | Trường hợp này có điều kiện chủ thể không thể đồng ý về thể chất hoặc pháp lý. |
| “Không có sự đồng ý là được tự chọn vital interests.” | Thiếu đồng ý không tự chứng minh có căn cứ vital interests. |
| “Để phòng nguy hiểm, cần theo dõi liên tục tất cả mọi người.” | Giám sát diện rộng cần đánh giá riêng tính cần thiết, căn cứ và rủi ro. |
| “Đã cứu hộ thì thông báo và quyền không còn quan trọng.” | Nghĩa vụ minh bạch/quyền và ngoại lệ phải được kiểm tra theo luật. |
| “Bên cấp cứu được nhận toàn bộ hồ sơ theo mặc định.” | Chia sẻ đúng thông tin thực sự cần cho nhiệm vụ. |
| “Đã khẩn cấp thì không cần log hoặc hậu kiểm.” | Cần dấu vết tương xứng để phát hiện lạm dụng và giải trình. |
| “Đã xử lý khẩn cấp thì giữ bản sao vĩnh viễn.” | Lưu giữ phải có mục đích và căn cứ riêng khi cần. |
| “Đã làm theo GDPR nên đủ mọi quy định tại Việt Nam.” | Các khuôn khổ có định nghĩa và nghĩa vụ khác nhau; phải đối chiếu luật hiện hành. |

## 26. Câu hỏi tự kiểm tra

**Câu 1.** Nền tảng muốn gửi email quảng cáo khóa học về sơ cứu, với lý do “đây là nội dung bảo vệ sức khỏe”. Có thể viện dẫn vital interests để gửi cho mọi người học không?

**Gợi ý:** Không tự động. Đây là hoạt động tiếp thị; phải đánh giá căn cứ và điều kiện tiếp thị riêng. Nội dung nói về sức khỏe không làm mục đích quảng cáo trở thành ứng cứu nguy cơ sống còn.

**Câu 2.** Người học bất tỉnh tại buổi thực hành. Nhân viên gọi đội cấp cứu, cung cấp vị trí phòng và những dấu hiệu quan sát được cần thiết. Đây có phải tình huống đáng xem xét căn cứ lợi ích thiết yếu không?

**Gợi ý:** Có. Cần phân tích sự cần thiết, cơ sở và điều kiện theo luật áp dụng, nhất là nếu dữ liệu sức khỏe đặc biệt được sử dụng; không nên trì hoãn hành động cứu hộ thích hợp.

**Câu 3.** Vì sao cần phân biệt Điều 6(1)(d) và Điều 9(2)(c) GDPR?

**Gợi ý:** Điều 6 cung cấp cơ sở xử lý chung; Điều 9 có chế độ điều kiện riêng cho các loại dữ liệu đặc biệt. Điều 9(2)(c) thêm điều kiện liên quan khả năng đưa ra đồng ý của chủ thể.

**Câu 4.** Một tổ chức ghi GPS từng phút của tất cả học viên trong mọi phiên học trực tuyến để phòng khả năng gặp nạn. Căn cứ lợi ích thiết yếu đã tự động đủ chưa?

**Gợi ý:** Chưa. Phải chứng minh mục đích, nguy cơ, sự cần thiết của theo dõi liên tục, điều kiện xử lý, giải pháp ít xâm nhập và đánh giá tác động.

**Câu 5.** Sau khi cứu hộ, hệ thống vẫn cấp quyền xem hồ sơ sức khỏe cho mọi nhân viên hỗ trợ trong một tháng. Vấn đề là gì?

**Gợi ý:** Quyền đặc biệt phải giới hạn người có nhiệm vụ, dữ liệu và thời hạn; cần thu hồi khi hết nhu cầu và hậu kiểm.

**Câu 6.** Người học yêu cầu biết ai đã xem hồ sơ của mình trong sự cố. Tổ chức có thể nói “khẩn cấp nên không cần giải trình” không?

**Gợi ý:** Không mặc định. Cần xem nghĩa vụ/quyền và ngoại lệ theo luật; audit metadata đúng mức giúp có thông tin để trả lời phù hợp.

**Câu 7.** Nếu dữ liệu ứng cứu được chia sẻ cho processor và subprocessor, nên làm gì sau sự cố?

**Gợi ý:** Xác định nơi dữ liệu tồn tại, phạm vi xử lý, quyền, thời hạn, nghĩa vụ hợp đồng và khả năng trả/xóa hoặc hạn chế theo căn cứ phù hợp.

**Câu 8.** Vì sao kết luận “mọi bệnh án đều được xử lý khi không có đồng ý” là sai?

**Gợi ý:** Loại dữ liệu, hoàn cảnh, cơ sở xử lý và điều kiện đặc biệt phải được đánh giá cụ thể. Không có sự đồng ý không tự tạo ra tình huống lợi ích thiết yếu.

## 27. Bài tập tình huống tổng hợp

**Đề bài:** Một nền tảng học có cả lớp trực tuyến và buổi thực hành tại trung tâm. Hệ thống có email, số điện thoại, lịch học, thông tin hỗ trợ tiếp cận, một số liên hệ khẩn cấp và sự kiện truy cập. Trong buổi thực hành, người học A bị bất tỉnh. Đội vận hành muốn kích hoạt quy trình hỗ trợ, trong khi nhóm sản phẩm đề nghị giữ lại dữ liệu sự cố để xây một mô hình dự đoán rủi ro sức khỏe của tất cả người học.

Hãy lập bản đánh giá:

1. **Mối nguy và người cần bảo vệ:** xác định nguy cơ cụ thể, người gặp nạn, thông tin thực tế và các bước ứng cứu không nên trì hoãn.
2. **Cơ sở xử lý:** phân biệt mục đích ứng cứu và mục đích huấn luyện mô hình; đối chiếu điều kiện pháp luật áp dụng, nhất là dữ liệu sức khỏe.
3. **Tối thiểu hóa:** chỉ rõ trường cần thiết cho đội cứu hộ, người liên hệ khẩn cấp và nhân viên tại hiện trường.
4. **Sơ đồ luồng:** dữ liệu xuất phát từ đâu, đi tới đâu, ai có thể nhận, có nhà cung cấp nào tham gia?
5. **Kiểm soát truy cập:** vai trò kích hoạt break-glass, phạm vi hồ sơ, thời hạn quyền và hậu kiểm.
6. **Minh bạch và quyền:** khi nào và cách nào cần thông tin cho người học/đại diện; các quyền và ngoại lệ cần kiểm tra.
7. **Lưu giữ/xóa:** phân loại dữ liệu tạm, hồ sơ sự cố, audit log và bản sao ở kênh liên lạc/nhà cung cấp.
8. **PIA/DPIA:** ít nhất ba nguy cơ đối với người học; phương án giảm và rủi ro còn lại.
9. **Mục đích thứ cấp:** giải thích vì sao căn cứ ứng cứu không tự động cấp quyền dùng dữ liệu để huấn luyện mô hình sức khỏe.
10. **Bằng chứng:** hồ sơ cần có để chứng minh hoạt động đúng mục đích, đủ điều kiện, có kiểm soát và được rà soát.

**Tiêu chí đạt:** Phương án vừa bảo đảm **hành động cứu hộ kịp thời**, vừa xác định được **đúng mục đích, căn cứ/điều kiện, dữ liệu tối thiểu, người nhận, quyền, thời hạn và trách nhiệm giải trình**. Không lấy nhãn “khẩn cấp” để hợp thức hóa việc theo dõi liên tục, giữ mãi dữ liệu hoặc mở rộng mục đích sang quảng cáo và AI.

## 28. Ghi nhớ

**Xử lý để bảo vệ lợi ích thiết yếu** nhấn mạnh những tình huống cần xử lý dữ liệu cá nhân nhằm bảo vệ lợi ích sống còn của một con người, điển hình là tính mạng và sức khỏe. Đây không phải căn cứ mặc định cho các lợi ích thương mại, tính thuận tiện hay mọi hoạt động liên quan đến y tế.

Khi xem xét căn cứ này, phải xác định **nguy cơ, tính cần thiết, cơ sở/điều kiện pháp luật, loại dữ liệu, người nhận và thời điểm kết thúc**. Nếu dữ liệu nhạy cảm/đặc biệt được xử lý, cần kiểm tra những điều kiện bổ sung tương ứng. **Privacy by Design** giúp chuẩn bị trước các luồng ứng cứu, quyền break-glass có giới hạn, cơ chế ghi nhận và hậu kiểm, lịch lưu giữ/xóa cùng khả năng thực hiện quyền. Mục tiêu cuối cùng là **bảo vệ con người kịp thời mà không mở rộng việc sử dụng dữ liệu vượt quá những gì thật sự cần thiết**.
