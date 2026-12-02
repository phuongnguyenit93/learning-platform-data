# Tách riêng các mục đích xin đồng ý

Một nền tảng học tập hiển thị một ô duy nhất: “Tôi đồng ý với việc sử dụng dữ liệu để tạo tài khoản, gửi thông báo khóa học, phân tích hành vi, cá nhân hóa quảng cáo và chia sẻ thông tin cho đối tác.” Học viên chỉ muốn tham gia khóa học nhưng không muốn nhận quảng cáo. Nếu từ chối cả gói, họ không thể đăng ký; nếu chấp nhận, họ cho phép nhiều hoạt động không nhất thiết liên quan đến việc học. **Đó không phải là một lựa chọn rõ ràng theo từng mục đích.**

Bài thuộc chương **Đồng ý và lựa chọn** của module **SECURITY_DATA_PROTECTION_PRIVACY**. Nội dung giải thích cách **tách riêng các mục đích xin đồng ý** (*granular consent*) và biến các lựa chọn đó thành quy tắc có thể thực thi trong giao diện, API, sự kiện, hệ thống phân tích, dịch vụ bên thứ ba, quy trình lưu giữ và xóa dữ liệu. Bài liên hệ trực tiếp với các nguyên tắc *Privacy by Design*, xác định mục đích, giảm thu thập, minh bạch, quyền của chủ thể dữ liệu và đánh giá tác động quyền riêng tư.

> **Nguyên tắc cốt lõi:** Một quyết định “đồng ý” phải trả lời được **đồng ý cho mục đích cụ thể nào, đối với dữ liệu nào, do ai xử lý, trong bối cảnh nào và có thể thay đổi ra sao**. Đồng ý với mục đích A **không tự động** là đồng ý với mục đích B. Ngược lại, không phải mọi hoạt động xử lý dữ liệu đều phải dựa trên sự đồng ý; việc xác định căn cứ xử lý phải được đánh giá theo pháp luật áp dụng.

## 1. Mục tiêu học tập

Sau khi học, bạn có thể:

1. Giải thích vì sao việc gộp nhiều mục đích vào một ô chọn dễ làm mất tính tự nguyện và minh bạch.
2. Phân biệt **mục đích xử lý**, **căn cứ xử lý**, **phạm vi đồng ý**, **lựa chọn theo kênh** và **cài đặt sở thích**.
3. Đề xuất cách chia các mục đích thành lựa chọn độc lập, vừa đủ chi tiết để người dùng hiểu và điều khiển mà không cố tình làm phức tạp giao diện.
4. Thiết kế thông báo và giao diện lựa chọn tránh mặc định đồng ý, ép buộc hoặc gây nhầm lẫn.
5. Mô hình hóa bằng chứng, trạng thái, phiên bản và thời điểm hiệu lực của đồng ý theo từng mục đích.
6. Kiểm soát API, SDK, ETL, job bất đồng bộ và bên xử lý theo lựa chọn đang có hiệu lực.
7. Thiết kế quy trình thay đổi/rút đồng ý, xử lý dữ liệu đã phát sinh, đối soát và phản hồi chủ thể.
8. Viết các ca kiểm thử tích cực/tiêu cực để phát hiện gộp mục đích, xử lý vượt phạm vi và trạng thái đồng ý lỗi thời.

## 2. “Tách riêng mục đích” có nghĩa là gì?

**Mục đích xử lý** trả lời “vì sao cần xử lý dữ liệu?”. Ví dụ: vận hành khóa học, gửi bản tin sản phẩm mới, đo hiệu quả học tập, phân tích hành vi quảng cáo hoặc chia sẻ thông tin để đối tác chủ động liên hệ.

**Sự đồng ý theo từng mục đích** là khả năng đưa ra quyết định có ý nghĩa **riêng cho những mục đích có thể phân biệt được**, thay vì buộc người dùng chấp nhận một gói hoạt động khác bản chất.

| Cách trình bày | Vấn đề hoặc giá trị | Nhận xét |
| --- | --- | --- |
| “Tôi đồng ý với mọi mục đích theo chính sách” | Không thấy rõ lựa chọn độc lập, phạm vi quá rộng | Cần phân tách và trình bày mục đích |
| “Đồng ý nhận thông báo lịch học và quảng cáo đối tác” trong một checkbox | Trộn vận hành dịch vụ với tiếp thị | Nên xem xét căn cứ xử lý của thông báo dịch vụ và lựa chọn riêng cho quảng cáo nếu dựa trên đồng ý |
| “Nhận email giới thiệu khóa mới” và “Chia sẻ liên hệ để đối tác giới thiệu dịch vụ” là hai lựa chọn | Tách người xử lý, mục đích và kỳ vọng | Giúp chủ thể chấp nhận một hoạt động nhưng không chấp nhận hoạt động kia |
| “Tôi muốn nhận thông tin qua email/SMS” với hai tùy chọn kênh | Bổ sung kiểm soát cách liên hệ | Kênh là một chiều lựa chọn; không luôn thay thế phân tách mục đích |
| “Phân tích kỹ thuật thiết yếu” và “Cá nhân hóa quảng cáo dựa trên hành vi” | Hai hoạt động có tác động khác nhau | Phải phân tích căn cứ cho từng hoạt động, không tự gọi cả hai là thiết yếu |

**Độ chi tiết có ý nghĩa** không đồng nghĩa một checkbox cho mỗi cột database hoặc một checkbox cho mỗi thao tác kỹ thuật nhỏ. Cần xác định các **mục đích mà người dùng có lý do thực tế để muốn chấp nhận hoặc từ chối khác nhau**.

### 2.1. Một công thức tư duy

Có thể biểu diễn một quyết định đồng ý bằng bộ thông tin:

```text
CONSENT DECISION =
  chủ thể
  + mục đích được mô tả rõ
  + loại dữ liệu liên quan
  + bên kiểm soát và nhóm bên nhận liên quan
  + ngữ cảnh, thông báo và phiên bản
  + hành động chủ động, thời điểm và trạng thái
  + khả năng thay đổi/rút theo điều kiện áp dụng
```

Đây là **mô hình quản trị**, không phải công thức pháp lý hoàn chỉnh. Nếu thiếu “mục đích”, một bản ghi `consent=true` không đủ để biết người dùng thực sự đồng ý điều gì.

## 3. Vì sao gộp mục đích tạo rủi ro?

Có ít nhất năm vấn đề:

1. **Mất tính độc lập của lựa chọn:** học viên muốn học nhưng bị buộc tiếp nhận quảng cáo hoặc chia sẻ dữ liệu không cần cho khóa học.
2. **Khó hiểu về phạm vi:** các từ như “cải thiện trải nghiệm”, “đối tác của chúng tôi” có thể che giấu nhiều hoạt động rất khác nhau.
3. **Khó chứng minh đồng ý:** sau này không thể biết học viên đã chấp nhận tiếp thị qua email, chia sẻ cho bên thứ ba hay cả hai.
4. **Khó thực hiện quyền:** người dùng rút đồng ý quảng cáo nhưng hệ thống chỉ có một cờ `consent`; đổi cờ có thể làm hỏng cả vận hành dịch vụ.
5. **Dễ mở rộng mục đích ngoài ý muốn:** sản phẩm thêm một SDK quảng cáo và cho rằng checkbox cũ đã bao trùm mọi loại theo dõi mới.

Ví dụ, sự đồng ý nhận **bản tin của nền tảng** không tự động là sự đồng ý cho **đối tác tuyển dụng** nhận điểm kiểm tra và chủ động liên hệ học viên. Hai mục đích, bên nhận và ảnh hưởng khác nhau cần được xem xét riêng.

## 4. Phân biệt mục đích, căn cứ xử lý và cài đặt sở thích

Để tránh thiết kế sai, cần tách ba lớp:

| Lớp | Trả lời câu hỏi | Ví dụ |
| --- | --- | --- |
| **Mục đích (purpose)** | Vì sao dữ liệu được xử lý? | Gửi quảng cáo khóa học |
| **Căn cứ/điều kiện xử lý (lawful basis)** | Theo quy định áp dụng, khi nào hoạt động này được phép? | Hoạt động được đánh giá là cần sự đồng ý hoặc có điều kiện pháp lý khác |
| **Lựa chọn của chủ thể** | Người dùng đã chấp nhận, từ chối, thay đổi hoặc rút điều gì? | Tắt quảng cáo email, giữ thông báo lịch học, từ chối chia sẻ cho đối tác |

Không nên suy ra rằng **mọi xử lý dữ liệu phải có checkbox**. Một số hoạt động cần thiết cho dịch vụ hoặc nghĩa vụ có thể thuộc trường hợp xử lý theo điều kiện pháp lý khác tùy luật áp dụng. Nhưng cũng không được dùng lý do “cần vận hành” để tự động thêm các hoạt động theo dõi hoặc tiếp thị vốn không cần thiết cho chức năng người dùng yêu cầu.

### 4.1. Ba kịch bản dễ nhầm

**Kịch bản A — Thông báo dịch vụ:** người dùng đặt mua khóa học, cần biết lịch học và trạng thái giao dịch. Cần đánh giá căn cứ xử lý và loại thông báo thực sự cần để cung cấp dịch vụ; không nhất thiết trình bày mọi thao tác vận hành như một lựa chọn đồng ý có thể tắt nếu hoạt động đó dựa trên căn cứ khác.

**Kịch bản B — Bản tin tiếp thị:** nền tảng muốn gửi đề xuất khóa mới. Nếu hoạt động cần dựa trên đồng ý, nó phải có phạm vi và lựa chọn tương ứng; không tự gộp với thông báo dịch vụ.

**Kịch bản C — Chia sẻ cho bên thứ ba:** nền tảng muốn cung cấp thông tin liên hệ cho công ty liên kết để họ gửi quảng cáo riêng. Đây không tự động là cùng một mục đích với bản tin của nền tảng; cần đánh giá mục đích, vai trò bên nhận, căn cứ và sự minh bạch riêng.

## 5. Các yêu cầu pháp lý cần hiểu đúng theo từng hệ thống

### 5.1. Việt Nam: đồng ý theo từng mục đích

Luật Bảo vệ dữ liệu cá nhân **91/2025/QH15**, có hiệu lực từ **01/01/2026**, quy định tại **Điều 9** về sự đồng ý của chủ thể dữ liệu cá nhân. Điều 9 nêu yêu cầu về tính tự nguyện và việc chủ thể biết rõ loại dữ liệu, mục đích xử lý, bên kiểm soát (hoặc bên kiểm soát và xử lý) cùng quyền/nghĩa vụ liên quan. Sự đồng ý phải được thể hiện rõ ràng, cụ thể, có thể kiểm chứng theo quy định.

Các nguyên tắc đặc biệt quan trọng cho chủ đề bài này:

- Sự đồng ý được thể hiện **đối với từng mục đích**.
- Không được kèm điều kiện bắt buộc đồng ý với những mục đích khác **ngoài nội dung thỏa thuận**.
- Im lặng hoặc không phản hồi **không được coi là đồng ý**.
- Hiệu lực và thay đổi sự đồng ý phải xem xét đúng điều kiện pháp luật áp dụng.

**Điều 10** quy định về yêu cầu rút lại sự đồng ý, yêu cầu hạn chế xử lý và những điều kiện/ngoại lệ liên quan. **Điều 19** đề cập trường hợp xử lý không cần sự đồng ý. Vì thế, khi thiết kế, phải phân biệt **hoạt động cần đồng ý** với **hoạt động được phép xử lý theo quy định khác**. Không xem quy định đồng ý theo mục đích như yêu cầu gắn checkbox cho mọi thao tác kỹ thuật.

### 5.2. GDPR: consent phải cụ thể và dễ phân biệt

Trong khung **GDPR** của Liên minh châu Âu, sự đồng ý là một căn cứ xử lý theo Điều 6(1)(a). Các định nghĩa/điều kiện tại Điều 4(11), Điều 7 và những đoạn giải thích liên quan yêu cầu sự đồng ý được thông tin đầy đủ, cụ thể, tự nguyện và có hành động khẳng định rõ ràng khi dựa trên consent.

Theo **Điều 7**, yêu cầu đồng ý trong một tuyên bố có các nội dung khác phải được trình bày **dễ phân biệt**; bên kiểm soát phải có khả năng chứng minh đồng ý; việc rút đồng ý phải **dễ như khi đưa ra**; cần lưu ý điều kiện buộc đồng ý với xử lý không cần cho hợp đồng khi đánh giá tính tự nguyện. Tùy đối tượng và hoạt động còn có các yêu cầu khác, như đối với trẻ em hoặc dữ liệu đặc biệt.

**Không đồng nhất hai khuôn khổ:** yêu cầu “dễ rút như dễ cho” được nêu tại GDPR Điều 7; khi áp dụng tại Việt Nam cần đối chiếu đúng Luật 91/2025/QH15, văn bản hướng dẫn và quy định chuyên ngành. Một hệ thống phục vụ nhiều khu vực có thể cần đáp ứng đồng thời các yêu cầu tương ứng.

### 5.3. Căn cứ xử lý không thay thế nghĩa vụ khác

Dù hoạt động có consent hợp lệ hay thuộc trường hợp xử lý được phép không cần consent, tổ chức vẫn phải xem xét:

- **Mục đích và tối thiểu hóa:** có cần loại dữ liệu và mức chi tiết đó không?
- **Minh bạch:** chủ thể có được cung cấp thông tin cần thiết không?
- **Giới hạn chia sẻ:** đối tác/processor nào được nhận và dùng vào việc gì?
- **Thời hạn lưu:** dữ liệu còn cần đến khi nào?
- **Quyền chủ thể:** yêu cầu thay đổi/rút, hạn chế, truy cập hoặc xóa được xử lý ra sao?
- **An toàn và kiểm chứng:** bằng chứng, phân quyền, audit, rủi ro và đánh giá tác động.

Bài sử dụng GDPR làm **khung tham chiếu**, không đưa ra kết luận pháp lý áp dụng cho mọi tổ chức. Cần xác định luật thực sự điều chỉnh từng hoạt động.

## 6. Chia mục đích như thế nào cho hợp lý?

Cần phân biệt mục đích bằng **kết quả mà tổ chức muốn đạt** và **kỳ vọng hợp lý của chủ thể**. Một nhóm lựa chọn có thể cần tách khi một hoặc nhiều yếu tố sau khác đáng kể:

- **Kết quả sử dụng:** thông báo vận hành, nghiên cứu, tiếp thị, lập hồ sơ, quảng cáo cá nhân hóa.
- **Bên ra quyết định/nhận dữ liệu:** nền tảng tự gửi tin so với chuyển thông tin để đối tác tự liên hệ.
- **Loại dữ liệu:** email liên hệ so với điểm học tập, dữ liệu vị trí, hành vi chi tiết.
- **Ảnh hưởng:** thống kê tổng hợp so với quyết định cá nhân, theo dõi hành vi hoặc tiếp thị nhắm đích.
- **Điều kiện hiệu lực:** người dùng muốn tắt hoạt động này mà vẫn sử dụng hoạt động khác.
- **Thời hạn/vòng đời:** dữ liệu dùng tức thời so với xây hồ sơ dài hạn.
- **Căn cứ pháp lý:** một hoạt động cần consent trong khi hoạt động khác được đánh giá theo điều kiện khác.

### 6.1. Ví dụ chia mục đích trong nền tảng học tập

| ID mục đích minh họa | Nội dung người dùng hiểu được | Dữ liệu có thể liên quan | Cách thiết kế |
| --- | --- | --- | --- |
| `course_delivery` | Tạo tài khoản, lưu bài làm và vận hành khóa học | Thông tin tài khoản, bài làm, kết quả cần thiết | Đánh giá căn cứ/điều kiện riêng; không tự coi là một mục đích tiếp thị |
| `product_news_email` | Nhận email giới thiệu khóa học mới của nền tảng | Địa chỉ email, lựa chọn nhận tin | Lựa chọn độc lập nếu xử lý dựa trên consent |
| `product_news_sms` | Nhận tin giới thiệu qua SMS | Số điện thoại, lựa chọn SMS | Tách kênh khi kỳ vọng/điều kiện liên lạc yêu cầu |
| `personalized_ads` | Dùng hoạt động để cá nhân hóa quảng cáo | Sự kiện, ID thiết bị, phân khúc | Đánh giá riêng vì phạm vi và tác động khác |
| `partner_contact_share` | Chuyển liên hệ cho đối tác để họ giới thiệu dịch vụ | Email, điện thoại, thông tin về khóa quan tâm | Lựa chọn riêng; giải thích bên nhận và mục đích |
| `optional_learning_research` | Dùng thông tin học tập cho một nghiên cứu tùy chọn | Dữ liệu liên quan đề tài đã định nghĩa | Đánh giá căn cứ, dữ liệu, biện pháp giảm định danh và lựa chọn riêng nếu cần |
| `operational_security` | Phát hiện đăng nhập bất thường | Sự kiện xác thực cần thiết | Đánh giá điều kiện theo luật; không tự biến thành checkbox quảng cáo |

**Các hàng là mô hình phân tích**, không phải khẳng định mọi hoạt động này bắt buộc phải xin consent. Mục tiêu là **không gộp những hoạt động cần lựa chọn độc lập** và **không che giấu việc xử lý thực tế trong nhãn quá rộng**.

### 6.2. Tránh cả hai cực đoan

**Quá thô:** Một ô “Tôi đồng ý với mọi hoạt động” bao gồm học tập, tiếp thị, phân tích hành vi và chia sẻ dữ liệu. Người dùng không kiểm soát được các mục đích khác nhau.

**Quá vụn:** Một màn hình với hàng chục công tắc cho từng cột `email`, `student_id`, từng microservice và từng thao tác lưu/đọc mà không có ý nghĩa riêng đối với người dùng. Người dùng có thể không hiểu quyết định và hệ thống khó thực hiện nhất quán.

**Cách tiếp cận phù hợp:** Lựa chọn theo **mục đích đủ cụ thể và dễ hiểu**, cung cấp thông tin chi tiết theo lớp khi cần; tách thêm kênh/bên nhận khi chúng làm thay đổi lựa chọn có ý nghĩa hoặc có yêu cầu riêng theo luật.

## 7. Ví dụ giao diện: gộp sai và tách đúng

### 7.1. Mẫu gộp không nên dùng

> [ ] Tôi đồng ý sử dụng dữ liệu cho việc học, cải tiến dịch vụ, quảng cáo, nghiên cứu và tất cả đối tác. Đồng ý là điều kiện để tiếp tục.

Vấn đề: một lựa chọn ép buộc nhiều hoạt động; không xác định rõ bên nhận; không rõ hoạt động nào cần để cung cấp khóa học và hoạt động nào tùy chọn.

### 7.2. Mẫu phân tách để phân tích

**Thông tin về xử lý cần cho dịch vụ:** Tài khoản, bài nộp, lịch học và dữ liệu cần thiết sẽ được xử lý theo điều kiện/căn cứ đã được đánh giá; cung cấp thông báo minh bạch và đường dẫn chi tiết. Không tự biến phần này thành một consent tùy chọn nếu điều kiện xử lý không dựa trên consent.

**Các lựa chọn độc lập, giả định những mục đích sau dựa trên consent:**

```text
[ ] Tôi muốn nhận email giới thiệu khóa học mới của nền tảng.
    Dữ liệu: email; có thể thay đổi trong Cài đặt thông báo.

[ ] Tôi muốn nhận tin nhắn SMS giới thiệu chương trình mới.
    Dữ liệu: số điện thoại; độc lập với lựa chọn email.

[ ] Tôi đồng ý cho phép sử dụng sự kiện học tập để cá nhân hóa quảng cáo.
    Dữ liệu: sự kiện tương tác được mô tả; xem chi tiết và các bên nhận.

[ ] Tôi đồng ý để nền tảng chuyển thông tin liên hệ cho đối tác
    được nêu rõ nhằm giới thiệu dịch vụ của đối tác.
    Dữ liệu và bên nhận: xem nội dung chi tiết trước khi lựa chọn.

[Lưu lựa chọn]    [Tiếp tục không chọn mục đích tùy chọn]
```

Đây là **bản phác thảo để học thiết kế**, không phải mẫu có thể triển khai nguyên xi. Nội dung công bố phải đúng hệ thống thực tế và quy định áp dụng: tổ chức cụ thể, loại dữ liệu, mục đích, quyền/nghĩa vụ, cách liên hệ, bên nhận, các điều kiện cần thiết. Không dùng cụm từ “đối tác được nêu rõ” nếu thực tế chưa có danh sách hoặc mô tả đáp ứng yêu cầu.

### 7.3. Không được dùng thiết kế gây lệch lựa chọn

Các **dark patterns** thường cần loại bỏ:

- Tích sẵn đồng ý cho mục đích cần hành động đồng ý chủ động.
- Nút “Chấp nhận tất cả” nổi bật nhưng “Từ chối” bị ẩn qua nhiều bước.
- Dùng màu, vị trí, chữ hoặc lời cảnh báo gây áp lực để buộc đồng ý.
- Buộc chọn tiếp thị mới được dùng tính năng học tập không cần tiếp thị.
- Gom mục đích tùy chọn vào nút “Tôi đã đọc điều khoản” không có khả năng chọn riêng.
- Tự bật mục đích mới sau cập nhật chính sách.
- Không cho thay đổi một mục đích riêng mà chỉ có nút “xóa tài khoản”.
- Hiện lựa chọn độc lập trên UI nhưng backend lưu một cờ duy nhất.

Thiết kế tốt phải làm rõ hậu quả **thực tế** của lựa chọn. Nếu từ chối quảng cáo, việc học hợp lệ vẫn tiếp tục. Nếu một mục đích thực sự thiết yếu cho tính năng riêng, cần giải thích rõ và đánh giá căn cứ phù hợp, không dùng ngôn ngữ gây hiểu nhầm rằng mọi dữ liệu đều tùy chọn.

## 8. Sử dụng thông báo theo lớp nhưng không che khuất mục đích

Một giao diện nhỏ trên điện thoại cần trình bày dễ hiểu nhưng vẫn đủ thông tin.

**Lớp đầu:** tên mục đích, giá trị người dùng có thể hiểu, loại dữ liệu chính, ai xử lý và công tắc độc lập.

**Lớp chi tiết:** các nhóm bên nhận, cách dữ liệu được dùng, thời hạn/tiêu chí lưu giữ, quyền và kênh liên hệ, thông tin bắt buộc theo luật áp dụng.

**Lớp quản lý sau đó:** trang “Quyền riêng tư và lựa chọn” có danh sách mục đích, trạng thái hiện tại, thời điểm cập nhật, giải thích, cách thay đổi/rút và kênh gửi yêu cầu.

Ví dụ câu mô tả tốt hơn “nâng cao trải nghiệm”:

- “Dùng lịch sử xem khóa học để đề xuất quảng cáo về khóa phù hợp với sở thích của bạn” thay vì “cải thiện dịch vụ”.
- “Chuyển email và khóa bạn quan tâm cho doanh nghiệp B để họ gửi thông tin chương trình của B” thay vì “chia sẻ với đối tác để phục vụ bạn tốt hơn”.

Tên mục đích nội bộ như `engagement_optimization` không nên được hiển thị nguyên xi nếu người dùng không hiểu hoặc nếu nó che đậy các hoạt động khác nhau.

## 9. Mô hình dữ liệu: không dùng một cờ consent toàn cục

Một thiết kế lỗi thời:

```json
{
  "studentId": "student-demo",
  "consent": true
}
```

Bản ghi này không thể hiện mục đích, phạm vi, thời điểm, phiên bản và các lựa chọn độc lập.

Một mô hình khái niệm tốt hơn:

```json
{
  "subjectReference": "student-demo",
  "decisions": [
    {
      "purposeId": "product_news_email",
      "status": "granted",
      "noticeVersion": "privacy-choice-v3",
      "effectiveAt": "2026-10-01T09:00:00Z",
      "evidenceRef": "evidence-001"
    },
    {
      "purposeId": "personalized_ads",
      "status": "not_granted",
      "noticeVersion": "privacy-choice-v3",
      "effectiveAt": "2026-10-01T09:00:00Z",
      "evidenceRef": "evidence-002"
    },
    {
      "purposeId": "partner_contact_share",
      "status": "withdrawn",
      "noticeVersion": "privacy-choice-v2",
      "effectiveAt": "2026-10-10T12:00:00Z",
      "evidenceRef": "evidence-003"
    }
  ]
}
```

Dữ liệu giả lập ở trên chỉ minh họa **các trạng thái có thể có**, chưa phải mô hình pháp lý bắt buộc hoặc API sản xuất.

### 9.1. Tách quyết định hiện tại khỏi lịch sử bằng chứng

Nên có:

1. **Purpose registry:** mục đích, mô tả cho người dùng, loại dữ liệu, bên chịu trách nhiệm, bên nhận, điều kiện xử lý, quy tắc lưu giữ, phiên bản và trạng thái hoạt động.
2. **Current choice:** lựa chọn mới nhất **đã có hiệu lực** cho mỗi chủ thể–mục đích–phạm vi khi hoạt động thực sự dựa trên consent.
3. **Append-only evidence có kiểm soát:** lịch sử những lần đồng ý/thay đổi/rút, thông báo nào được hiển thị, hành động nào xảy ra và nguồn tin cậy.
4. **Propagation/outbox status:** đã thông báo các dịch vụ liên quan chưa, có công việc còn tồn đọng hoặc ngoại lệ nào?
5. **Subject rights workflow:** yêu cầu truy cập, thay đổi, hạn chế hoặc xóa được tiếp nhận và giải quyết theo phạm vi nào?

Không ghi toàn bộ nội dung cá nhân vào consent ledger. Các mã tham chiếu vẫn có thể liên kết tới người nên là **dữ liệu cần bảo vệ** với mục đích, quyền và thời hạn riêng.

### 9.2. Vì sao phải có version?

Người dùng đồng ý với câu “nhận email giới thiệu khóa học của chúng tôi” tại phiên bản `v1`. Sang `v2`, doanh nghiệp muốn chia sẻ email cho đối tác tuyển dụng. **Không thể chỉ thay mô tả cũ trên website rồi coi sự đồng ý với `v1` đã bao trùm `v2`.**

Cần phân loại mức thay đổi:

- **Chỉnh sửa câu chữ không thay phạm vi:** cập nhật tài liệu và bằng chứng review tương ứng; xem yêu cầu thông báo theo luật.
- **Mở rộng loại dữ liệu, mục đích hoặc bên nhận:** đánh giá lại điều kiện và sự đồng ý cần có trước khi mở rộng xử lý.
- **Thu hẹp/đóng mục đích:** ngừng luồng không còn được phép, xử lý dữ liệu và cung cấp thông tin phù hợp.
- **Đổi chủ thể kiểm soát hoặc chuyển giao cho bên khác:** đánh giá vai trò, quyền, thông báo và các điều kiện cần thiết.

Không suy luận rằng phiên bản mới mặc định kế thừa mọi quyết định cũ; cần có quy tắc tương thích phạm vi được rà soát.

## 10. Mô hình trạng thái đồng ý theo từng mục đích

Trạng thái phải thể hiện được **điều kiện và hiệu lực**, không dùng `true/false` để ghi đè mọi lịch sử.

| Trạng thái minh họa | Ý nghĩa | Quy tắc sử dụng dữ liệu dựa trên consent |
| --- | --- | --- |
| `unknown` | Chưa có bằng chứng quyết định trong phạm vi đó | Không coi là đã đồng ý |
| `not_granted` | Người dùng không chọn/đã từ chối mục đích | Không thực hiện xử lý dựa trên consent đó |
| `granted` | Có quyết định đồng ý hợp lệ trong phạm vi và thời điểm hiện hành | Chỉ dùng dữ liệu theo đúng phạm vi đã được chấp thuận và điều kiện liên quan |
| `withdrawn` | Người dùng rút/đổi đồng ý có hiệu lực | Ngừng hoạt động thuộc phạm vi phải dừng; xử lý dữ liệu theo luật và căn cứ khác nếu có |
| `review_required` | Mục đích/điều kiện đã thay đổi hoặc bằng chứng không còn đủ | Không mặc định suy ra đồng ý cho phạm vi mới |
| `restricted` | Có yêu cầu hạn chế được áp dụng theo quy trình liên quan | Áp dụng hạn chế theo quyết định đã được xác định |

Đây là **một đề xuất kiến trúc**, không phải danh sách trạng thái bắt buộc của luật. Trạng thái từ chối nên được phân biệt với “chưa được hỏi” cho mục đích vận hành và minh bạch, nhưng **cả hai đều không phải đồng ý** đối với hoạt động chỉ được phép khi có consent.

```mermaid
stateDiagram-v2
    [*] --> Unknown
    Unknown --> Granted: Hành động đồng ý hợp lệ
    Unknown --> NotGranted: Từ chối / bỏ qua
    NotGranted --> Granted: Đổi lựa chọn hợp lệ
    Granted --> Withdrawn: Rút đồng ý có hiệu lực
    Withdrawn --> Granted: Đồng ý mới, phạm vi hợp lệ
    Granted --> ReviewRequired: Phạm vi/điều kiện thay đổi
    ReviewRequired --> Granted: Có quyết định mới hợp lệ
    ReviewRequired --> NotGranted: Không đồng ý với phạm vi mới
```

Một sự kiện “rút đồng ý” không mặc nhiên làm **mọi xử lý trước đó trái pháp luật**. Ví dụ GDPR Điều 7(3) nêu rút đồng ý không làm ảnh hưởng tính hợp pháp của xử lý dựa trên consent trước thời điểm rút. Nhưng dữ liệu còn lưu và luồng xử lý tiếp theo vẫn phải được đánh giá riêng theo căn cứ và nghĩa vụ áp dụng.

## 11. Thiết kế API và policy theo mục đích

Một API cài đặt lựa chọn nên nhận **các quyết định riêng**, xác thực người dùng và từ chối purpose không có trong registry. Không dùng dữ liệu do client gửi làm bằng chứng duy nhất rằng một mục đích đã được phê duyệt về mặt pháp lý.

Ví dụ hợp đồng request:

```json
{
  "purposeId": "product_news_email",
  "decision": "grant",
  "noticeVersion": "privacy-choice-v3",
  "interactionId": "interaction-demo-001"
}
```

Backend cần kiểm tra:

- Người gửi có quyền thay đổi lựa chọn của chủ thể đó không?
- Mục đích có tồn tại, còn hoạt động và thuộc phạm vi của sản phẩm/khu vực không?
- Nội dung `noticeVersion` thực sự đã hiển thị cho chủ thể trong ngữ cảnh đó chưa?
- Hành động đồng ý có đủ tính rõ ràng và bằng chứng theo điều kiện pháp luật áp dụng không?
- Có thay đổi đồng thời hoặc thông điệp cũ khiến lựa chọn bị ghi lùi không?
- Những hệ thống nào phải được cập nhật và thời điểm có hiệu lực ra sao?
- Có lịch sử bằng chứng và cách xử lý dữ liệu trước đó đúng hạn không?

### 11.1. Ví dụ TypeScript: chỉ cho xử lý mục đích đã được đồng ý

```ts
type PurposeId =
  | "product_news_email"
  | "personalized_ads"
  | "partner_contact_share";

type ConsentDecision = {
  purposeId: PurposeId;
  status: "granted" | "not_granted" | "withdrawn" | "review_required";
  noticeVersion: string;
  effectiveAt: string;
};

type ApprovedPurpose = {
  id: PurposeId;
  active: boolean;
  noticeVersion: string;
  allowedActions: readonly ("email" | "profile" | "share")[];
  allowedRecipients: readonly string[];
};

type ProcessingRequest = {
  purposeId: PurposeId;
  action: "email" | "profile" | "share";
  recipientId?: string;
};

function assertConsentScope(
  request: ProcessingRequest,
  current: readonly ConsentDecision[],
  purposes: readonly ApprovedPurpose[],
): void {
  const policy = purposes.find(
    (p) => p.id === request.purposeId && p.active,
  );

  const decision = current.find(
    (d) => d.purposeId === request.purposeId,
  );

  if (
    !policy ||
    !decision ||
    decision.status !== "granted" ||
    decision.noticeVersion !== policy.noticeVersion
  ) {
    throw new Error("No effective consent for purpose");
  }

  if (!policy.allowedActions.includes(request.action)) {
    throw new Error("Action outside purpose");
  }

  if (
    request.action === "share" &&
    (!request.recipientId ||
      !policy.allowedRecipients.includes(request.recipientId))
  ) {
    throw new Error("Recipient outside purpose");
  }
}
```

**Điểm giới hạn rất quan trọng:**

- Đây là **kiểm soát minh họa** cho **những hoạt động thực sự dựa trên consent**, không dùng để cấm các hoạt động có căn cứ xử lý hợp lệ khác.
- Hệ thống thật cần xác thực chủ thể, scope người dùng/tenant, phiên bản mục đích, thời điểm có hiệu lực, dữ liệu/trường được phép, căn cứ xử lý, quyền truy cập, bản ghi và nơi nhận.
- So khớp phiên bản bằng nhau chỉ là giả định thận trọng. Thực tế cần quản lý **phạm vi của phiên bản** và quyết định có cần xin lại đồng ý khi nội dung thay đổi.
- Không cho client tự ghi `status: granted` vào kho dữ liệu mà bỏ qua bằng chứng hành động.
- `current` phải được đọc từ nguồn nhất quán đủ cho mục đích rủi ro; cache quá cũ có thể làm tiếp tục gửi tin sau khi trạng thái đã thay đổi.
- Cơ chế kiểm tra cần được áp dụng ở **điểm thực thi thật**, không chỉ UI hoặc lớp gateway.
- Hệ thống có thể cần áp dụng hạn chế theo pháp luật ngay cả khi đã có consent đang hiệu lực.

Một hàm trả về thành công **không chứng minh** toàn bộ hoạt động xử lý hợp pháp. Nó chỉ bảo vệ một ranh giới do policy được phê duyệt định nghĩa.

### 11.2. Tránh “bật một mục đích, bật tất cả”

Không nên viết:

```ts
// Phản mẫu: bất kỳ consent nào cũng mở mọi mục đích.
const canSendMarketing = user.consents.some(
  (consent) => consent.status === "granted",
);
```

Đúng về mặt kiểm soát phải kiểm tra **đúng purpose ID, trạng thái hiệu lực, phiên bản/phạm vi và điều kiện**. Nếu học viên chỉ đồng ý với email giới thiệu của nền tảng, việc chia sẻ hồ sơ học tập cho đối tác vẫn cần đánh giá và lựa chọn riêng nếu dựa trên consent.

## 12. Lưu bằng chứng và bảo vệ consent ledger

Khi một tổ chức dựa trên sự đồng ý, việc chứng minh quyết định đã xảy ra là một phần quan trọng của trách nhiệm giải trình. Nhưng lưu bằng chứng không có nghĩa lưu toàn bộ nội dung người dùng, địa chỉ IP chi tiết hoặc dữ liệu hành vi vô thời hạn.

Bản ghi có thể gồm:

| Thuộc tính | Mục đích | Lưu ý |
| --- | --- | --- |
| `subjectRef` | Liên kết đúng chủ thể | Dùng khóa tham chiếu có bảo vệ, không ghi định danh không cần |
| `purposeId` | Biết chính xác lựa chọn | Không dùng một `consent=true` toàn cục |
| `noticeVersion` | Biết nội dung đã trình bày | Phải lưu được văn bản/phiên bản đúng |
| `decision` | Phân biệt đồng ý, từ chối, rút | Không coi im lặng là đồng ý |
| `occurredAt`, `effectiveAt` | Kiểm tra thứ tự và hiệu lực | Dùng thời gian nhất quán, phân biệt thời điểm |
| `channel` hoặc `interactionRef` | Truy vết hành động | Không log cả payload/trình duyệt nếu không cần |
| `policyVersion` | Gắn với quy tắc mục đích đang áp dụng | Quy trình phê duyệt và quản lý thay đổi |
| `controller` / `scope` | Phân biệt tổ chức, sản phẩm và phạm vi | Không áp dụng quyết định chéo tenant sai |
| `propagationStatus` | Đối soát các bên nhận | Ghi trạng thái công việc, không suy đoán hoàn tất |

**Giới hạn:** Việc lưu một cột `source=web` không tự chứng minh rằng giao diện đã hiển thị nội dung cần thiết hoặc hành động là tự nguyện. Cần quản trị thiết kế giao diện, phiên bản nội dung và các kiểm tra phù hợp.

### 12.1. Lịch sử và trạng thái hiện hành cần nhất quán

Có thể sử dụng:

- Một bảng bất biến theo logic ứng dụng (append-only) để lưu sự kiện quyết định;
- Một bảng/current view cho trạng thái mới nhất đã có hiệu lực;
- Một outbox để phát thông điệp thay đổi sau khi giao dịch lưu quyết định thành công;
- Cơ chế đối soát để không mất sự kiện khi dịch vụ lỗi.

Khi cùng một học viên nhấn “Tắt quảng cáo” trên hai thiết bị, cần chống **ghi đè bằng yêu cầu cũ đến trễ**. Số phiên bản/chuỗi quyết định nên tăng đơn điệu trong phạm vi chủ thể–mục đích để consumer có thể bỏ qua event cũ.

## 13. Thay đổi/rút đồng ý: không chỉ đổi một công tắc

Một trong những lỗi phổ biến là giao diện hiển thị đã tắt nhưng worker email, SDK hay CRM vẫn tiếp tục dùng dữ liệu đã lấy trước đó.

```mermaid
sequenceDiagram
    participant U as Học viên
    participant S as Cài đặt quyền riêng tư
    participant C as Consent Service
    participant E as Event/Outbox
    participant M as Marketing Worker
    participant V as Nhà cung cấp
    U->>S: Rút đồng ý product_news_email
    S->>C: Yêu cầu được xác thực
    C->>C: Lưu quyết định mới, phiên bản/hiệu lực
    C-->>S: Xác nhận trạng thái đã ghi
    C->>E: ConsentChanged(purposeId, version)
    E->>M: Cập nhật/chặn xử lý đúng mục đích
    M->>M: Kiểm tra lại trước khi gửi
    E->>V: Điều phối thay đổi/xóa nếu áp dụng
    V-->>E: Kết quả/ngoại lệ theo phạm vi
    E-->>C: Đối soát các hệ thống
```

### 13.1. Quy trình đúng phạm vi

1. **Tiếp nhận và xác thực:** xác định đúng người, mục đích và quyền thay đổi.
2. **Ghi nhận:** lưu yêu cầu, thời điểm và phiên bản lựa chọn; xác định thời điểm có hiệu lực theo pháp luật/quy trình.
3. **Ngừng xử lý liên quan:** cập nhật điểm thực thi API, worker, segment, queue và SDK thuộc mục đích đó.
4. **Điều phối bên nhận:** xử lý nhà cung cấp/đối tác theo vai trò, hợp đồng và nghĩa vụ phù hợp.
5. **Xem xét dữ liệu đã thu:** xác định dữ liệu nào phải xóa, hạn chế hoặc có căn cứ khác để lưu; không dùng căn cứ khác làm vỏ bọc tiếp tục mục đích đã rút.
6. **Đối soát:** đánh dấu chính xác từng hệ thống đã áp dụng/chưa áp dụng, xử lý retry và lỗi.
7. **Phản hồi trung thực:** người dùng biết lựa chọn đã ghi, xử lý còn tồn đọng hoặc các giới hạn cần thông báo theo luật áp dụng.
8. **Lưu bằng chứng tối thiểu:** không giữ một bản sao tất cả dữ liệu đã xử lý chỉ để chứng minh thao tác.

Đối với GDPR, điều kiện về rút đồng ý và tính hợp pháp của xử lý trước khi rút nằm tại Điều 7(3). Đối với pháp luật Việt Nam, cần xem Điều 10 Luật 91/2025/QH15 và quy định liên quan; không áp dụng giả định kỹ thuật một cách máy móc cho mọi loại yêu cầu.

### 13.2. Ngăn xử lý dựa trên trạng thái cũ

Ví dụ:

- 09:00: tạo job gửi email tiếp thị.
- 09:05: học viên rút đồng ý, có hiệu lực theo điều kiện áp dụng.
- 09:20: job lấy dữ liệu trong queue và chuẩn bị gửi.

Nếu worker chỉ dựa vào consent lúc **xếp hàng**, email vẫn có thể được gửi ngoài phạm vi đã có hiệu lực. Khi cần ngừng gửi, worker phải kiểm tra trạng thái phù hợp **ngay trước thao tác gửi** hoặc có cơ chế kỹ thuật tương đương để bảo đảm không dùng quyết định cũ.

Tương tự, việc một CRM đã tải danh sách liên hệ từ hôm qua không tự miễn trừ nghĩa vụ phối hợp khi chủ thể đổi lựa chọn; cần theo dõi phạm vi trách nhiệm và quy định áp dụng đối với dữ liệu đã chia sẻ.

## 14. Propagation: nhiều dịch vụ, một quyết định theo mục đích

Một lựa chọn của người dùng có thể cần được áp dụng tại:

- Form và preference center;
- API hồ sơ, điểm truy vấn và backend authorization;
- Client web/mobile, SDK phân tích, quảng cáo, cookie/tracker;
- Service gửi email, SMS hoặc push;
- CRM, marketing automation, phân khúc khách hàng;
- Event bus, ETL, data warehouse, feature store;
- Các processor/subprocessor có liên quan.

Một sự kiện minh họa:

```json
{
  "eventType": "ConsentChanged",
  "subjectReference": "scoped-subject-key",
  "purposeId": "personalized_ads",
  "status": "withdrawn",
  "decisionVersion": 18,
  "effectiveAt": "2026-10-10T12:00:00Z",
  "policyVersion": "privacy-choice-v3"
}
```

Tránh đưa email, thông tin bài làm hoặc toàn bộ hồ sơ cá nhân vào sự kiện nếu chỉ cần định danh tham chiếu để thực hiện thay đổi. Chính event đồng ý cũng có thể là dữ liệu cá nhân và cần giới hạn người nhận, quyền đọc, retention.

### 14.1. Những lỗi bất đồng bộ cần thiết kế trước

| Lỗi | Rủi ro | Biện pháp |
| --- | --- | --- |
| Event thay đổi bị mất | Hệ thống phụ không biết mục đích đã bị rút | Outbox, retry, theo dõi consumer |
| Event đến sai thứ tự | `granted` cũ ghi đè `withdrawn` mới | Số phiên bản tăng đơn điệu, bỏ qua event cũ |
| Worker đọc cache cũ | Tiếp tục gửi/thu ngoài điều kiện mới | Kiểm tra nguồn có hiệu lực hoặc cache invalidation đủ chặt |
| CRM không có endpoint cập nhật | Lựa chọn không đến bên nhận | Quy trình thay thế/hợp đồng và đối soát thủ công khi cần |
| SDK đã khởi tạo tracker | Tiếp tục truyền sự kiện sau khi người dùng tắt | Ngăn khởi tạo khi chưa đủ điều kiện; dừng/loại cookie theo scope |
| Sử dụng consent toàn cục | Rút một mục đích làm hỏng các mục đích khác | Khóa theo subject–purpose–scope |
| Tạo hồ sơ từ replay | Dữ liệu cũ hồi sinh vào hệ thống tiếp thị | Lọc theo trạng thái có hiệu lực và phiên bản |
| Backup khôi phục trạng thái cũ | Quyết định rút bị mất sau restore | Khôi phục có đối soát lịch sử quyết định và sự kiện sau snapshot |

Với hoạt động **chỉ được phép khi có consent**, thiết kế nên **mặc định không thực hiện** nếu không thể xác nhận sự đồng ý hợp lệ tại điểm sử dụng. Nhưng điều này không có nghĩa từ chối mọi xử lý dựa trên căn cứ pháp lý khác đã được xác định đúng.

## 15. Tách mục đích và tách kênh: hai chiều độc lập

Một người có thể muốn nhận **tin khuyến mãi qua email** nhưng không muốn **SMS**, đồng thời không muốn chia sẻ dữ liệu với đối tác. Nếu kênh liên lạc có ý nghĩa và điều kiện riêng, thiết kế cần thể hiện được các chiều đó.

### 15.1. Ma trận minh họa

| Mục đích / kênh | Email | SMS | Chia sẻ cho đối tác |
| --- | --- | --- | --- |
| Thông báo lịch học | Đánh giá điều kiện vận hành; không tự xem là quảng cáo | Chỉ sử dụng khi cần và phù hợp | Không tự gắn vào cùng mục đích |
| Giới thiệu khóa mới của nền tảng | Lựa chọn riêng nếu dựa trên consent | Lựa chọn riêng khi có ý nghĩa/căn cứ tương ứng | Không mặc định cho phép |
| Quảng cáo của đối tác | Không đồng nhất với email của nền tảng | Không đồng nhất với SMS của nền tảng | Cần mục đích và điều kiện chia sẻ riêng |
| Cá nhân hóa đề xuất học tập | Cần phân biệt đề xuất trong sản phẩm với quảng cáo | Không mặc nhiên liên quan SMS | Xem dữ liệu nguồn và bên nhận |

Không cần luôn tạo phép nhân vô hạn của mọi chiều. Nhưng nếu người dùng **không thể tắt một cách liên hệ mà vẫn giữ cách khác**, trong khi lựa chọn đó đáng lẽ độc lập, mô hình phải được thiết kế lại.

### 15.2. Granularity và tính nhất quán giữa kênh

- Tắt email quảng cáo trong ứng dụng phải có hiệu lực với hệ thống gửi email thuộc mục đích đó.
- Tắt SMS không tự tắt thông báo bảo mật tài khoản nếu hoạt động bảo mật có điều kiện xử lý riêng.
- Một người dùng đăng nhập trên web và mobile phải thấy trạng thái lựa chọn nhất quán trong phạm vi áp dụng.
- Trạng thái cookie/SDK ở trình duyệt không nên bị suy ra sai từ một consent lưu cho hoạt động khác trên server.
- Consent ở tenant hoặc tổ chức A không tự động là consent cho tổ chức B khi vai trò và mục đích khác nhau.

## 16. Các trường hợp đặc biệt cần thận trọng

### 16.1. Trẻ em và người đại diện

Nền tảng học tập có thể phục vụ trẻ em. Khi xử lý dữ liệu của trẻ, phải xem các yêu cầu riêng về độ tuổi, đại diện, xác minh, minh bạch và giới hạn xử lý theo pháp luật áp dụng; không dùng một ô chọn chung do người lớn thiết kế rồi mặc định áp dụng cho mọi độ tuổi.

Nếu hệ thống yêu cầu người đại diện hợp lệ tham gia quyết định, cần lưu bằng chứng và phạm vi đại diện **đúng mục đích**, đồng thời hạn chế thu thêm dữ liệu định danh của người đại diện ngoài nhu cầu. Các ngưỡng tuổi và thủ tục cụ thể khác nhau giữa khuôn khổ pháp luật, nên không suy từ một ví dụ thành quy tắc toàn cầu.

### 16.2. Dữ liệu nhạy cảm

Nếu mục đích nghiên cứu hoặc cá nhân hóa sử dụng thông tin sức khỏe, khuyết tật, hoàn cảnh học tập hoặc các trường tự do có nội dung nhạy cảm, phải đánh giá yêu cầu bổ sung. Đặc biệt trong GDPR, một căn cứ Điều 6 chưa đủ khi xử lý các nhóm dữ liệu thuộc Điều 9; có thể cần điều kiện riêng phù hợp.

Không nên dùng đồng ý cho bản tin chung để hợp thức hóa xử lý dữ liệu nhạy cảm cho mục đích độc lập.

### 16.3. Sự đồng ý trong quan hệ có chênh lệch quyền lực

Trong môi trường học tập bắt buộc, lao động hoặc khi một tổ chức kiểm soát quyền tham gia khóa học, cần đặc biệt xem xét **tính tự nguyện**. Người học có thể cảm thấy không thể từ chối nếu việc không đồng ý quảng cáo khiến họ mất chứng chỉ hoặc quyền truy cập. Một checkbox về hình thức không tự tạo ra sự tự nguyện.

### 16.4. Nghiên cứu, thống kê và dữ liệu đã ẩn danh

Hoạt động nghiên cứu/thống kê có thể có điều kiện pháp lý và cơ chế bảo vệ riêng, không phải mọi trường hợp đều bắt buộc dùng consent. Tuy nhiên, **băm email hoặc thay tên bằng ID chưa chắc là ẩn danh hóa**. Nếu dữ liệu còn có thể liên kết với cá nhân, vẫn phải đánh giá hoạt động và điều kiện tương ứng.

## 17. Chia sẻ cho bên thứ ba: lựa chọn riêng nhưng chưa phải tất cả

Một trong những trường hợp cần tách rõ nhất là **tiếp thị của nền tảng** và **cung cấp thông tin cho một bên độc lập tự tiếp thị**.

Ví dụ:

- Nền tảng A gửi email giới thiệu khóa học của A: mục đích `product_news_email`.
- Doanh nghiệp B nhận email và điểm học để giới thiệu chương trình tuyển dụng: mục đích `partner_contact_share` hoặc một hoạt động khác cần phân tích.

Ngay cả khi học viên chọn “Có” cho A, việc gửi dữ liệu cho B cần được xem xét về mục đích, bên kiểm soát, căn cứ, loại dữ liệu, thông báo và quyền tương ứng.

Nếu B chỉ là **processor** gửi email theo chỉ dẫn của A, vai trò và thỏa thuận lại khác so với trường hợp B là bên kiểm soát độc lập dùng dữ liệu cho mục đích của B. **Không suy vai trò chỉ từ việc B được truy cập dữ liệu.**

### 17.1. Checklist mỗi luồng chia sẻ dựa trên consent

- Mục đích được mô tả ở mức người dùng hiểu được không?
- Có chỉ rõ loại dữ liệu cần chuyển và lý do không?
- Bên nhận và vai trò của họ được thể hiện đúng theo yêu cầu áp dụng không?
- Consent cho mục đích/chia sẻ đó có hiệu lực trong phạm vi thực tế không?
- API có giới hạn trường, người nhận, tenant và quyền không?
- Có cơ chế chuyển thay đổi/rút và xử lý dữ liệu đã chia sẻ theo nghĩa vụ không?
- Có nơi lưu, thời hạn và phương án kết thúc hợp đồng không?
- Có bằng chứng bên nhận đã thực thi, hay mới chỉ “nhận yêu cầu”?

Một lời chấp nhận được tách riêng **không cho phép** gửi dữ liệu quá mức hoặc dùng vào mục đích khác ngoài phạm vi đã được đánh giá.

## 18. Lưu giữ, xóa và quyền chủ thể theo từng mục đích

Tách riêng mục đích giúp xử lý vòng đời chính xác hơn:

- Người dùng rút đồng ý `product_news_email`: ngừng gửi email tiếp thị thuộc phạm vi đó; xem xét danh sách tiếp thị và nhà gửi tin.
- Người dùng vẫn học khóa đã mua: xử lý dữ liệu phục vụ khóa học tiếp tục theo căn cứ/điều kiện tương ứng nếu hợp lệ.
- Một chứng từ giao dịch có nghĩa vụ giữ: đánh giá thời hạn và giới hạn truy cập riêng.
- Người dùng không muốn quảng cáo cá nhân hóa: ngừng luồng SDK/ETL/CRM tương ứng, không tiếp tục ghép hồ sơ từ sự kiện cũ nếu không còn điều kiện.
- Người dùng yêu cầu xóa: xác định các kho dữ liệu thuộc mục đích, quyền và ngoại lệ; không chỉ xóa cờ consent.

**Rút đồng ý không đồng nghĩa tự động xóa tất cả dữ liệu**, nhưng cũng không được giữ dữ liệu với lời giải thích “có thể dùng cho mục đích khác sau này”. Cần lập bản đồ dữ liệu theo mục đích, đánh giá những căn cứ còn hiệu lực và thực hiện xóa/hạn chế khi phù hợp.

### 18.1. Xử lý dữ liệu có nhiều mục đích

Một email có thể nằm trong:

1. Kho định danh phục vụ tài khoản học tập;
2. Kho danh sách tiếp thị;
3. Hệ thống email provider;
4. Hồ sơ ticket hỗ trợ;
5. Chứng từ giao dịch.

Nếu rút `product_news_email`, không nên xóa bừa email khỏi mọi kho nếu còn nghĩa vụ hợp lệ, cũng không được để email trong kho tiếp thị tiếp tục bị dùng vì “vẫn tồn tại ở kho tài khoản”. Thiết kế cần gắn mục đích với **luồng sử dụng và bản sao**, không chỉ với tên trường.

## 19. Kiểm thử tách mục đích: ma trận pass/fail

| ID | Tình huống | Kết quả kỳ vọng |
| --- | --- | --- |
| CONS-01 | Giao diện hiển thị một checkbox cho cả email quảng cáo và chia sẻ đối tác | Kiểm tra thiết kế thất bại; yêu cầu phân tách |
| CONS-02 | Học viên bỏ trống mọi lựa chọn tùy chọn | Không tự gán `granted` cho bất kỳ mục đích tùy chọn nào |
| CONS-03 | Học viên chỉ chọn email giới thiệu của nền tảng | Không được kích hoạt quảng cáo cá nhân hóa hoặc chia sẻ đối tác |
| CONS-04 | Học viên từ chối email tiếp thị nhưng vẫn đăng ký khóa hợp lệ | Chức năng học tập không bị chặn chỉ vì từ chối một mục đích độc lập |
| CONS-05 | UI lưu hai công tắc nhưng backend chỉ có một `consent=true` | Contract/integration test phát hiện mất granularity |
| CONS-06 | Người dùng chọn đồng ý trên web, đổi lựa chọn trên mobile | Trạng thái hiệu lực nhất quán theo chủ thể–mục đích–scope |
| CONS-07 | API nhận `purposeId` không có trong registry | Không tự tạo một mục đích đã được chấp thuận |
| CONS-08 | Client gửi `noticeVersion` cũ hoặc chưa từng được hiển thị | Kiểm tra phiên bản/bằng chứng và không suy ra chấp thuận phạm vi mới |
| CONS-09 | Thay câu mô tả từ “bản tin của A” sang “A và mọi đối tác” | Trigger đánh giá và xử lý đồng ý mới nếu cần; không tự mở rộng |
| CONS-10 | Cùng một email được dùng gửi lịch học và quảng cáo | Ngừng đúng mục đích khi người dùng thay đổi lựa chọn |
| CONS-11 | Worker đã xếp email quảng cáo trước khi consent bị rút có hiệu lực | Không tiếp tục gửi trái phạm vi sau khi điều kiện mới có hiệu lực |
| CONS-12 | Event `granted` cũ đến sau `withdrawn` mới | Consumer bỏ qua event lỗi thời dựa trên version |
| CONS-13 | CRM chưa nhận thông tin rút đồng ý | Workflow báo đang chờ/lỗi; theo dõi và khắc phục |
| CONS-14 | SDK analytics chạy trước khi đủ điều kiện cho mục đích cần đồng ý | SDK không thu/phát dữ liệu thuộc mục đích đó |
| CONS-15 | Đồng ý với bản tin email nhưng hệ thống gửi SMS quảng cáo | Bị chặn nếu SMS yêu cầu lựa chọn/điều kiện riêng chưa đáp ứng |
| CONS-16 | Đối tác thêm trường điểm thi vào payload chia sẻ | Contract test chặn trường ngoài phạm vi |
| CONS-17 | Học viên không đồng ý, nhưng một màn hình ghi “đã đồng ý vì không phản hồi” | Test UX/audit thất bại |
| CONS-18 | Nhân viên sử dụng log an ninh để phân khúc tiếp thị | Phân tích mục đích và kiểm soát truy cập chặn hành vi sai phạm vi |
| CONS-19 | Người học có dữ liệu nhạy cảm trong câu trả lời tự do | Có đánh giá yêu cầu bảo vệ bổ sung, không dựa vào consent chung |
| CONS-20 | Sau khi rút mục đích, replay event khôi phục hồ sơ quảng cáo | Không tái tạo xử lý ngoài phạm vi |
| CONS-21 | Restore backup làm quay lại lựa chọn `granted` cũ | Có bước áp dụng lại quyết định có hiệu lực sau snapshot trước khi phục vụ |
| CONS-22 | Xuất hồ sơ quyền riêng tư cho học viên | Liệt kê từng mục đích, trạng thái và phạm vi phù hợp; không lộ dữ liệu người khác |
| CONS-23 | Yêu cầu rút một mục đích làm xóa hồ sơ học tập vẫn hợp lệ | Kiểm thử phát hiện xử lý quá phạm vi; không được phá dữ liệu khác |
| CONS-24 | Một bên nhận báo “đã tiếp nhận” nhưng chưa xác nhận thực hiện | Không đánh dấu toàn bộ việc phối hợp hoàn tất sai thực tế |

Mỗi ca cần dữ liệu giả lập, điều kiện trước và bằng chứng **tại điểm thực thi thật**: API response, trạng thái job, payload tại bên nhận thử nghiệm, phiên bản quyết định và kết quả đối soát. Không chỉ kiểm tra giao diện có đủ checkbox.

## 20. Ví dụ kiểm thử TypeScript cho tính độc lập

Dựa trên hàm `assertConsentScope` ở trên, có thể kiểm tra:

```ts
import { describe, expect, it } from "vitest";

const purposeRules: ApprovedPurpose[] = [
  {
    id: "product_news_email",
    active: true,
    noticeVersion: "v3",
    allowedActions: ["email"],
    allowedRecipients: [],
  },
  {
    id: "partner_contact_share",
    active: true,
    noticeVersion: "v3",
    allowedActions: ["share"],
    allowedRecipients: ["approved-partner"],
  },
];

const choices: ConsentDecision[] = [
  {
    purposeId: "product_news_email",
    status: "granted",
    noticeVersion: "v3",
    effectiveAt: "2026-10-01T09:00:00Z",
  },
  {
    purposeId: "partner_contact_share",
    status: "not_granted",
    noticeVersion: "v3",
    effectiveAt: "2026-10-01T09:00:00Z",
  },
];

describe("granular consent", () => {
  it("allows email under its own approved purpose", () => {
    expect(() => assertConsentScope(
      { purposeId: "product_news_email", action: "email" },
      choices, purposeRules,
    )).not.toThrow();
  });

  it("does not inherit consent across purposes", () => {
    expect(() => assertConsentScope(
      {
        purposeId: "partner_contact_share",
        action: "share",
        recipientId: "approved-partner",
      },
      choices, purposeRules,
    )).toThrow();
  });

  it("does not allow a different action under the email purpose", () => {
    expect(() => assertConsentScope(
      { purposeId: "product_news_email", action: "profile" },
      choices, purposeRules,
    )).toThrow();
  });
});
```

Đây là **kiểm thử unit mang tính giáo dục**. Để đánh giá đúng sản phẩm cần thêm kiểm thử xác thực, phiên bản, thời điểm có hiệu lực, quyền theo bản ghi/tenant, dữ liệu thực sự được gửi, thay đổi đồng thời, nhà cung cấp và luật áp dụng. Kết quả unit test pass không tự chứng minh consent thật sự tự nguyện hoặc đầy đủ thông tin.

## 21. Case study xuyên suốt: nền tảng học A và đối tác B

### 21.1. Bối cảnh

Nền tảng A có các chức năng:

- Đăng ký và theo dõi khóa học;
- Gửi thông báo lịch và xác nhận đăng ký;
- Gửi email giới thiệu khóa mới;
- Dùng hành vi xem khóa để cá nhân hóa quảng cáo;
- Chia sẻ email và lĩnh vực quan tâm cho đối tác B để B gửi lời mời việc làm;
- Phân tích tỷ lệ hoàn thành phục vụ cải thiện khóa học.

Ban đầu, A thiết kế một checkbox “Đồng ý với mọi hoạt động trên” và đặt tích sẵn. Bên kỹ thuật lưu `user.accepted_terms=true`, sau đó dùng cờ này để bật tất cả SDK, luồng email và webhook gửi B.

### 21.2. Phân tích vấn đề

| Vấn đề | Tại sao cần xử lý | Thiết kế thay thế |
| --- | --- | --- |
| Một checkbox cho nhiều mục đích | Không phản ánh lựa chọn riêng | Tách mục đích xử lý dựa trên consent |
| Tích sẵn lựa chọn | Không thể dùng im lặng làm đồng ý khi cần hành động rõ ràng | Khởi tạo trạng thái không phải granted |
| Trộn dịch vụ học với tiếp thị | Khó xác định tính tự nguyện và căn cứ | Phân tích xử lý thiết yếu riêng, tiếp thị tùy chọn riêng |
| Bên B không được mô tả rõ | Học viên không biết bên nhận/mục đích | Thông báo chính xác bên nhận, dữ liệu và phạm vi |
| Một `accepted_terms` cho mọi mục đích | Không thể kiểm tra hay rút một phần | Purpose registry và current decision theo purpose |
| SDK chạy trước lúc lựa chọn | Dữ liệu có thể đã thu ngoài điều kiện | Cổng khởi tạo SDK và kiểm soát event |
| CRM nhận danh sách định kỳ | Rút đồng ý không thể tác động dữ liệu đã xuất | Điều phối bên nhận, audit và hợp đồng |
| Analytics dùng điểm để tiếp thị | Mục đích thứ cấp không được đánh giá | Data lineage, giới hạn mục đích và review trước thay đổi |

### 21.3. Phương án triển khai

1. Tách **hoạt động cung cấp khóa học** khỏi **các mục đích tùy chọn dựa trên consent** sau khi xác định cơ sở xử lý phù hợp.
2. Cung cấp lựa chọn rõ cho email tiếp thị, quảng cáo cá nhân hóa và chia sẻ B; xem xét tách kênh SMS nếu có.
3. Trình bày loại dữ liệu, mục đích, bên kiểm soát/bên nhận và quyền tương ứng theo luật.
4. Lưu lựa chọn theo `subjectRef + purposeId + scope + version`, có bằng chứng và lịch sử.
5. Dùng server-side policy để giới hạn API, SDK, ETL, email worker, CRM webhook và export.
6. Khi có thay đổi/rút, ngừng các luồng thuộc phạm vi có hiệu lực, đối soát dữ liệu và bên nhận.
7. Chạy negative tests: đồng ý email A không bật B; tắt quảng cáo không chặn học; event cũ không tái tạo hồ sơ.
8. Kiểm tra mục đích analytics: báo cáo tỷ lệ hoàn thành có thể cần cơ sở/điều kiện khác và dữ liệu tối thiểu; không tự suy từ consent tiếp thị.

### 21.4. Tiêu chí xác nhận thành công

- Học viên có thể hoàn thành đăng ký hợp lệ mà không bị ép chọn mục đích tiếp thị độc lập.
- Từng lựa chọn có mô tả cụ thể, có chứng cứ của hành động tương ứng.
- Thay đổi một mục đích không tự bật/tắt các mục đích khác.
- API và dịch vụ nền kiểm tra phạm vi có hiệu lực, không chỉ hiển thị công tắc.
- Bên B chỉ nhận dữ liệu trong phạm vi được phép và có cơ chế phối hợp thay đổi theo nghĩa vụ.
- Data map, retention, tài liệu quyền riêng tư và kiểm thử khớp hệ thống thực tế.
- Có dashboard cho việc áp dụng quyết định còn chờ, thất bại và dữ liệu đã chia sẻ cần xử lý.

## 22. Đánh giá tác động quyền riêng tư và quản trị thay đổi

Tách lựa chọn không nên chỉ được kiểm tra ở cuối quá trình phát triển. Cần đưa nó vào **Privacy by Design** và quy trình thay đổi.

Đặc biệt xem xét đánh giá tác động khi:

- Thu thêm hành vi chi tiết, vị trí hoặc dữ liệu nhạy cảm phục vụ cá nhân hóa;
- Ghép điểm học tập với nguồn tuyển dụng, tài chính hoặc quảng cáo;
- Bổ sung đối tác nhận thông tin cá nhân và mục đích riêng;
- Thay đổi từ báo cáo tổng hợp sang lập hồ sơ ở cấp cá nhân;
- Dùng mô hình AI để dự đoán hành vi hoặc ra quyết định ảnh hưởng đáng kể;
- Mở rộng nền tảng cho trẻ em hoặc nhiều khu vực pháp lý;
- Không thể đảm bảo cập nhật/rút lựa chọn trên hệ thống bên thứ ba.

Một hồ sơ đánh giá nên gồm: mục đích, cơ sở và điều kiện xử lý theo luật, dữ liệu, nhóm chủ thể, vai trò các bên, rủi ro tới quyền, phương án ít dữ liệu hơn, thiết kế lựa chọn, cơ chế rút, retention/xóa, rủi ro còn lại và người phê duyệt.

### 22.1. Thay đổi khi nào cần đánh giá lại đồng ý?

| Thay đổi | Phản ứng |
| --- | --- |
| Đổi ngôn ngữ để dễ hiểu hơn nhưng giữ nguyên phạm vi | Kiểm tra phiên bản thông báo và yêu cầu pháp lý; không tự suy ra phạm vi mới |
| Thêm dữ liệu vị trí vào mục đích quảng cáo | Đánh giá lại tính cần thiết, căn cứ, thông báo và consent khi áp dụng |
| Thêm đối tác độc lập nhận dữ liệu | Xem xét mục đích/bên nhận mới và yêu cầu đồng ý riêng nếu cần |
| Đổi service provider xử lý theo chỉ dẫn | Rà soát bên xử lý, hợp đồng, chuyển dữ liệu và minh bạch theo luật |
| Thêm kênh SMS vào chiến dịch email | Đánh giá điều kiện liên hệ và lựa chọn kênh riêng |
| Hợp nhất hai mục đích để đơn giản hóa UI | Kiểm tra có làm mất khả năng lựa chọn độc lập không |
| Chấm dứt một mục đích | Ngừng thu/chia sẻ, xử lý dữ liệu còn lại và đối soát |
| Đổi pháp luật hoặc đối tượng người dùng | Rà soát cơ sở, thiết kế đồng ý và các quy trình quyền |

**Không tự động bật mục đích mới cho người dùng cũ** chỉ vì họ đã chấp nhận một checkbox thuộc phiên bản trước.

## 23. Phản mẫu thường gặp và cách sửa

| Phản mẫu | Hậu quả | Cách sửa |
| --- | --- | --- |
| “Đồng ý mọi mục đích” | Không có lựa chọn độc lập | Phân tách theo mục đích có ý nghĩa |
| “Muốn học phải nhận quảng cáo” | Có thể không bảo đảm tính tự nguyện | Tách chức năng học hợp lệ và mục đích độc lập |
| “Không phản hồi tức đồng ý” | Không đáp ứng yêu cầu khi cần consent chủ động | Chỉ ghi granted khi có hành động hợp lệ |
| “Người dùng đã đồng ý điều khoản dịch vụ” | Điều khoản không tự thay thế đồng ý theo từng mục đích | Thiết kế thông báo/lựa chọn riêng khi áp dụng |
| “Một biến `consent=true` là đủ” | Không biết scope, version, bằng chứng | Registry và trạng thái từng mục đích |
| “Có thể tự đổi mục đích ở backend” | Mở rộng sử dụng ngoài lựa chọn | Review mục đích mới, điều kiện và đồng ý khi cần |
| “Rút đồng ý nghĩa là phải xóa mọi tài khoản” | Ảnh hưởng nhầm hoạt động hợp lệ khác | Quản lý quyền theo mục đích và ngoại lệ |
| “Tắt công tắc là dừng mọi dịch vụ” | Worker/SDK/processor vẫn hoạt động | Kiểm soát tại điểm dùng, propagation và đối soát |
| “Đã gửi yêu cầu cho CRM nên xong” | Không biết CRM đã áp dụng chưa | Theo dõi trạng thái và bằng chứng bên nhận |
| “Mặc định bật để ít người bỏ qua” | Biến im lặng thành đồng ý | Mặc định không cho xử lý dựa trên consent chưa được cấp |
| “Mọi mục đích đều cần checkbox” | Có thể gây hiểu nhầm về cơ sở của hoạt động thiết yếu | Phân tích lawful basis riêng trước khi thiết kế |
| “Một nút từ chối nhỏ ở cuối trang vẫn là lựa chọn tự nguyện” | Thiết kế gây áp lực, khó tiếp cận | Giao diện cân bằng, dễ hiểu, dễ thao tác |
| “Chỉ cần version mới của thông báo” | Version mới không tự cho phép phạm vi mới | Phê duyệt, kiểm tra quyền và xin lại nếu cần |
| “Đã băm email nên có thể dùng mọi mục đích” | Băm chưa chắc ẩn danh, vẫn có liên kết | Phân tích dữ liệu và mục đích thực tế |
| “Consent audit giữ vĩnh viễn để chắc chắn” | Tạo kho dữ liệu cá nhân mới không có giới hạn | Bằng chứng tối thiểu, phân quyền, retention riêng |

## 24. Checklist triển khai tách mục đích xin đồng ý

- [ ] Đã xác định các hoạt động xử lý, mục đích và căn cứ/điều kiện riêng theo pháp luật áp dụng.
- [ ] Chỉ xây lựa chọn consent cho những hoạt động cần hoặc phù hợp dựa trên consent; không trộn nhầm xử lý khác.
- [ ] Mỗi mục đích yêu cầu lựa chọn riêng thực sự có thể được chấp nhận/từ chối độc lập.
- [ ] Không bắt buộc đồng ý với mục đích ngoài nội dung thỏa thuận để tiếp tục dịch vụ hợp lệ.
- [ ] Mô tả mục đích bằng từ dễ hiểu; có loại dữ liệu, bên liên quan, quyền và thông tin chi tiết cần thiết.
- [ ] Không dùng ô tích sẵn hoặc im lặng làm bằng chứng đồng ý cho hoạt động cần hành động chủ động.
- [ ] Có thiết kế tương xứng cho lựa chọn từ chối và thay đổi/rút theo quy định áp dụng.
- [ ] Đã xét khả năng tiếp cận: bàn phím, screen reader, kích cỡ điều khiển, màu sắc, bản dịch và thiết bị di động.
- [ ] Purpose registry có ID ổn định, owner, phạm vi dữ liệu, bên nhận, phiên bản và quy trình phê duyệt.
- [ ] Current decision được tách theo chủ thể–mục đích–scope, có thời điểm hiệu lực, không dùng cờ toàn cục.
- [ ] Consent ledger lưu được bằng chứng cần thiết nhưng không chứa dữ liệu thừa hoặc thiếu hạn lưu.
- [ ] Có cơ chế áp dụng thay đổi trên API, SDK, job, queue, ETL, CRM và processor tương ứng.
- [ ] Job gửi tiếp thị kiểm tra trạng thái có hiệu lực ở điểm sử dụng hoặc cơ chế tương đương đáng tin.
- [ ] Event bất đồng bộ có version, xử lý idempotent, retry và tránh ghi lùi quyết định.
- [ ] Có cơ chế kiểm tra việc mở rộng mục đích, thêm bên nhận, trường dữ liệu hoặc kênh mới trước phát hành.
- [ ] Có test người dùng chấp nhận A nhưng từ chối B và vẫn dùng được dịch vụ hợp lệ.
- [ ] Có test rút A không làm mất dữ liệu của B có điều kiện xử lý độc lập còn hiệu lực.
- [ ] Có test dữ liệu bị tạo lại từ event/backfill/restore sau khi phạm vi đã kết thúc.
- [ ] Quy trình xóa/hạn chế dữ liệu và quyền chủ thể biết truy vết theo mục đích, bản sao và bên nhận.
- [ ] Mọi sai lệch, ngoại lệ và giới hạn chứng cứ có người chịu trách nhiệm xử lý.

## 25. Câu hỏi tự kiểm tra và bài tập

### Câu hỏi

1. Vì sao checkbox “đồng ý với tất cả” không phù hợp nếu bao gồm nhiều mục đích độc lập?
2. Có cần một checkbox cho từng cột dữ liệu hay từng microservice không? Nêu tiêu chí chọn độ chi tiết có ý nghĩa.
3. Khác biệt giữa **mục đích**, **căn cứ xử lý** và **lựa chọn kênh email/SMS** là gì?
4. Theo Điều 9 Luật 91/2025/QH15, vì sao không thể coi im lặng là sự đồng ý?
5. Vì sao xử lý để vận hành khóa học không nên bị gộp với đồng ý tiếp thị?
6. Học viên đồng ý email giới thiệu của nền tảng nhưng không đồng ý chia sẻ liên hệ cho đối tác. API và CRM phải hoạt động thế nào?
7. Vì sao `user.consent=true` không đủ để kiểm tra trạng thái consent?
8. Những thành phần nào phải được đồng bộ khi học viên rút consent đang có hiệu lực cho mục đích quảng cáo cá nhân hóa?
9. Worker gửi email đã lên lịch từ trước. Cần kiểm tra trạng thái nào để không gửi sai phạm vi?
10. Một mục đích đổi từ “bản tin của A” thành “chia sẻ cho A và B”. Có thể tự kế thừa consent cũ không?
11. Consent ledger có thể chứa dữ liệu cá nhân không? Cần bảo vệ những trường nào?
12. Vì sao việc rút consent cho quảng cáo không mặc nhiên làm mọi chứng từ giao dịch phải xóa ngay?
13. Khi nào phải đánh giá yêu cầu bổ sung cho trẻ em hoặc dữ liệu nhạy cảm?
14. Kiểm thử unit tại backend pass đã đủ chứng minh UX đồng ý tự nguyện chưa? Vì sao?

### Bài tập thực hành

Giả sử một nền tảng học trực tuyến có bốn chức năng xử lý:

- Gửi thông báo lịch và kết quả khóa học;
- Gửi email giới thiệu khóa nâng cao của nền tảng;
- Dùng lịch sử xem bài để cá nhân hóa quảng cáo;
- Chuyển email và khóa quan tâm cho đối tác tuyển dụng B.

Hiện tại hệ thống dùng một checkbox `allow_all`, mặc định bật, một bảng `user_preferences` chỉ có `user_id` và `consent`, cùng một job nightly export danh sách cho email provider và B.

Hãy thiết kế lại:

1. Phân tích **mục đích nào có thể cần consent** và hoạt động nào cần đánh giá căn cứ khác; nêu thông tin còn thiếu để kết luận.
2. Lập **bốn hàng purpose registry** và đề xuất giao diện cho các mục đích cần lựa chọn độc lập.
3. Phác thảo **consent ledger** với version, thời điểm, sự kiện và bằng chứng không thu thừa dữ liệu.
4. Thiết kế API đọc/ghi trạng thái, cơ chế áp dụng ở worker và webhook của B.
5. Viết **ít nhất sáu ca kiểm thử**: không chọn tùy chọn, chỉ đồng ý email A, từ chối B, rút khi job đang chờ, event đến sai thứ tự và thay đổi phiên bản mục đích.
6. Mô tả những dữ liệu phải ngừng sử dụng, xóa, hạn chế hoặc có thể giữ theo điều kiện độc lập khi học viên rút consent quảng cáo.
7. Xác định bằng chứng để chứng minh lựa chọn của học viên có hiệu lực xuyên hệ thống, kể cả nếu B chưa xác nhận thay đổi.

**Tiêu chí đánh giá:** Giải pháp cần phân biệt **mục đích với căn cứ**, cho phép lựa chọn thực sự độc lập, không ép đồng ý mục đích ngoài phạm vi, có bằng chứng theo từng mục đích và cưỡng chế thay đổi tại điểm sử dụng dữ liệu.

## 26. Ghi nhớ và tài liệu đối chiếu

- **Mỗi mục đích xin đồng ý cần một lựa chọn có ý nghĩa riêng.** Không gộp hoạt động vận hành, tiếp thị, phân tích hành vi và chia sẻ đối tác vào một quyết định chung nếu chúng cần được phân biệt.
- **Đồng ý theo từng mục đích không phải một checkbox cho từng cột.** Cần đủ cụ thể, dễ hiểu và có khả năng thực thi.
- **Không phải mọi hoạt động dữ liệu đều dựa trên consent.** Đánh giá điều kiện pháp lý trước, rồi xác định UX phù hợp.
- **Không coi im lặng, lựa chọn mặc định hoặc hành vi không liên quan là sự đồng ý** khi luật yêu cầu hành động rõ ràng.
- **Consent là trạng thái có phiên bản và bằng chứng.** Một cờ `true/false` không đủ để phân biệt mục đích, phạm vi và thay đổi.
- **Rút hoặc đổi phải có hiệu lực trong toàn bộ luồng**, kể cả SDK, job chậm, CRM, processor và bản sao liên quan.
- **Privacy by Design bắt đầu ở việc đặt tên mục đích.** Thu ít dữ liệu, ít chia sẻ, giảm bản sao và phân tách lựa chọn ngay từ khi thiết kế.

**Nguồn chính thức để đối chiếu khi áp dụng:**

1. [Luật Bảo vệ dữ liệu cá nhân số 91/2025/QH15](https://congbao.chinhphu.vn/tai-ve-van-ban-so-91-2025-qh15-45578-57730?format=pdf), đặc biệt Điều 9 về sự đồng ý, Điều 10 về yêu cầu rút và Điều 19 về trường hợp không cần sự đồng ý (Công báo Chính phủ Việt Nam).
2. [GDPR — Quy định (EU) 2016/679](https://eur-lex.europa.eu/eli/reg/2016/679/), đặc biệt Điều 4(11), Điều 6, Điều 7, Điều 8 và các quy định về minh bạch, quyền và mục đích (EUR-Lex).

Nội dung bài là **hướng dẫn học thuật và thiết kế hệ thống**, không phải kết luận pháp lý cho một doanh nghiệp cụ thể. Khi triển khai cần kiểm tra văn bản có hiệu lực, luật chuyên ngành, phạm vi pháp luật và các điều kiện thực tế.

Câu hỏi cuối cùng khi xem một màn hình xin đồng ý: **“Nếu người dùng chỉ muốn mục đích A mà không muốn B, họ có thể hiểu, lựa chọn và thay đổi độc lập không — và hệ thống có thực sự tôn trọng quyết định đó ở mọi nơi sử dụng dữ liệu không?”**
