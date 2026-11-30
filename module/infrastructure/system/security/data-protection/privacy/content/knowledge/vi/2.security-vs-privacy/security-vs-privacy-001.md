# Điểm giống và khác giữa security và privacy

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích được **security (an toàn, bảo mật thông tin)** và **privacy (quyền riêng tư, bảo vệ dữ liệu cá nhân)** bằng ngôn ngữ dễ hiểu.
2. Phân biệt rủi ro bảo mật với rủi ro quyền riêng tư, kể cả tình huống hệ thống không bị tấn công hay rò rỉ dữ liệu.
3. Nhận diện phần việc chung và phần việc riêng của hai lĩnh vực khi thu thập, sử dụng, chia sẻ, lưu giữ và xóa dữ liệu cá nhân.
4. Đưa ra quyết định thiết kế cơ bản theo hướng **Security by Design** và **Privacy by Design**, đồng thời biết khi nào cần đánh giá tác động quyền riêng tư.

> **Ý chính:** Security bảo vệ dữ liệu, hệ thống và dịch vụ trước truy cập, thay đổi hoặc gián đoạn không được phép. Privacy đặt câu hỏi dữ liệu cá nhân **có nên được xử lý hay không, vì mục đích gì, ở mức độ nào, bởi ai, trong bao lâu và với sự minh bạch, kiểm soát nào dành cho con người**. Một hệ thống có thể rất an toàn về kỹ thuật nhưng vẫn xâm phạm quyền riêng tư.

## 2. Khái niệm nền tảng

### 2.1. Security là gì?

Security là tập hợp nguyên tắc, biện pháp kỹ thuật, quy trình và con người nhằm bảo vệ tài sản thông tin và hệ thống. Ba thuộc tính thường dùng để mô tả mục tiêu bảo mật là **CIA**:

| Thuộc tính | Câu hỏi cần trả lời | Ví dụ kiểm soát |
| --- | --- | --- |
| **Confidentiality — Tính bí mật** | Người không có quyền có đọc được thông tin không? | Phân quyền, mã hóa, xác thực nhiều yếu tố, quản lý khóa |
| **Integrity — Tính toàn vẹn** | Dữ liệu có bị thay đổi, giả mạo hoặc phá hủy trái phép không? | Kiểm tra tính toàn vẹn, nhật ký kiểm toán, kiểm soát ghi |
| **Availability — Tính sẵn sàng** | Dịch vụ và dữ liệu có sẵn khi người có quyền cần dùng không? | Sao lưu, dự phòng, giám sát, kế hoạch khôi phục |

Ngoài CIA, hoạt động bảo mật còn chú trọng xác thực danh tính, ủy quyền, truy vết hành động, quản lý lỗ hổng, phát hiện và ứng phó sự cố. Đối tượng cần bảo vệ không chỉ là dữ liệu cá nhân mà còn có mã nguồn, bí mật kinh doanh, cơ sở hạ tầng và tính liên tục của dịch vụ.

**Ví dụ:** Một cơ sở dữ liệu hồ sơ khách hàng được mã hóa khi lưu trữ, chỉ nhân viên được cấp quyền mới truy cập được, mọi lần đọc đều có nhật ký. Những điều này làm giảm nguy cơ bị truy cập trái phép. Tuy nhiên, chúng chưa trả lời liệu doanh nghiệp có cần lưu toàn bộ hồ sơ đó hay không.

### 2.2. Privacy là gì?

Privacy liên quan đến quyền, lợi ích và kỳ vọng chính đáng của một cá nhân trong việc thông tin về họ được thu thập, liên kết, suy luận, sử dụng, công bố, lưu giữ và xóa như thế nào. Trong thiết kế sản phẩm số, privacy thường được cụ thể hóa thành **bảo vệ dữ liệu cá nhân trong toàn bộ vòng đời xử lý**.

Dữ liệu cá nhân không chỉ là họ tên, số điện thoại hoặc số định danh. Tùy ngữ cảnh, địa chỉ IP, mã thiết bị, vị trí, lịch sử giao dịch, hành vi sử dụng, bản ghi âm hoặc tập hợp nhiều thuộc tính cũng có thể nhận diện trực tiếp hay gián tiếp một người. Dữ liệu được gắn mã thay tên vẫn có thể là dữ liệu cá nhân nếu có thể liên kết lại với người cụ thể.

Các câu hỏi trung tâm của privacy gồm:

- **Mục đích:** Thu thập và xử lý để giải quyết nhu cầu cụ thể nào? Có mục đích khác được bổ sung sau đó không?
- **Cơ sở xử lý:** Có căn cứ phù hợp theo quy định áp dụng và bối cảnh xử lý không? Nếu phải xin đồng ý, việc đồng ý có hợp lệ và có thể quản lý được không?
- **Tối thiểu hóa:** Có cần tất cả trường dữ liệu, độ chính xác, tần suất và thời gian lưu giữ đó không?
- **Minh bạch:** Người liên quan có hiểu dữ liệu nào đang được xử lý, bởi ai và vì sao không?
- **Kiểm soát và quyền:** Có cách tiếp nhận, xác minh và giải quyết các yêu cầu truy cập, chỉnh sửa, rút lại đồng ý, xóa hoặc các quyền khác khi áp dụng không?
- **Chia sẻ và giới hạn:** Dữ liệu có được dùng cho mục đích ngoài dự kiến, chia sẻ sang đối tác hoặc chuyển sang môi trường khác mà thiếu bảo đảm thích hợp không?

Privacy không chỉ là ẩn danh hay giữ bí mật: một hoạt động xử lý có thể hoàn toàn bí mật đối với người ngoài nhưng lại quá mức, thiếu minh bạch hoặc đi ngược kỳ vọng hợp lý của chính người có dữ liệu.

### 2.3. Hai khái niệm liên hệ với nhau như thế nào?

Hãy hình dung dữ liệu là một hồ sơ được đặt trong tủ:

- **Security** hỏi: Tủ có khóa tốt không? Ai có chìa khóa? Có phát hiện được người mở trái phép không?
- **Privacy** hỏi: Vì sao hồ sơ được tạo? Có cần giữ từng thông tin trong hồ sơ không? Người có hồ sơ đã được thông báo chưa? Ai được phép sử dụng, để làm gì và khi nào phải hủy?

Khóa tủ là cần thiết nhưng không tự chứng minh rằng việc lập, sao chép hoặc lưu hồ sơ là phù hợp.

## 3. Điểm giống và khác nhau

### 3.1. Điểm giống

Security và privacy có phần giao nhau lớn:

1. **Cùng giảm rủi ro gây hại:** Mất kiểm soát dữ liệu cá nhân có thể dẫn đến lừa đảo, phân biệt đối xử, mất an toàn, tổn thất tài chính hoặc mất niềm tin.
2. **Cùng yêu cầu quản trị dữ liệu:** Cần hiểu đang giữ dữ liệu nào, nằm ở đâu, ai truy cập được, đi qua dịch vụ nào và khi nào được xóa.
3. **Cùng cần thiết kế sớm:** Vá thêm kiểm soát sau khi sản phẩm đã thu thập quá nhiều dữ liệu sẽ tốn kém và có thể không giải quyết triệt để rủi ro.
4. **Cùng phụ thuộc vào con người và quy trình:** Phân quyền kỹ thuật không thay thế đào tạo, chính sách, giám sát đối tác và trách nhiệm giải trình.
5. **Cùng sử dụng một số biện pháp:** Mã hóa, phân quyền tối thiểu, phân tách môi trường, ghi nhật ký phù hợp, quản lý nhà cung cấp và ứng phó sự cố có ích cho cả hai.

### 3.2. Bảng so sánh theo quyết định thực tế

| Góc nhìn | Security | Privacy |
| --- | --- | --- |
| **Mục tiêu trọng tâm** | Bảo đảm bí mật, toàn vẹn, sẵn sàng của dữ liệu và hệ thống | Bảo đảm xử lý dữ liệu cá nhân có mục đích, giới hạn, minh bạch và tôn trọng quyền, lợi ích của cá nhân |
| **Đối tượng** | Mọi tài sản thông tin, dịch vụ, hạ tầng và người dùng | Dữ liệu gắn với hoặc có thể liên quan đến cá nhân, cùng tác động của việc xử lý đến cá nhân |
| **Câu hỏi đầu tiên** | “Ai có thể xâm nhập, lấy cắp, sửa hoặc làm gián đoạn?” | “Có nên thu thập, dùng, chia sẻ dữ liệu này theo cách đó không?” |
| **Rủi ro tiêu biểu** | Lộ thông tin, chiếm tài khoản, sửa dữ liệu, gián đoạn dịch vụ | Theo dõi quá mức, sử dụng sai mục đích, lập hồ sơ không phù hợp, lưu quá lâu, từ chối quyền hợp lệ |
| **Dấu hiệu sự cố** | Có truy cập bất thường, cấu hình sai, phần mềm độc hại hoặc mất sẵn sàng | Có thể có xử lý không phù hợp **ngay cả khi không xảy ra tấn công** |
| **Kiểm soát thường gặp** | MFA, mã hóa, quản lý bản vá, phân quyền, sao lưu, giám sát | Giới hạn mục đích, tối thiểu hóa, thông báo, lựa chọn, quy định thời hạn lưu, đáp ứng quyền chủ thể |
| **Đánh giá rủi ro** | Mối đe dọa, lỗ hổng, khả năng xảy ra và tác động lên tài sản/hệ thống | Mục đích xử lý, tính cần thiết, khả năng ảnh hưởng đến cá nhân, phạm vi, ngữ cảnh và biện pháp giảm thiểu |
| **Thước đo tham khảo** | Sự cố, thời gian phát hiện/khắc phục, độ phủ bản vá, quyền truy cập sai | Dữ liệu thu thập vượt nhu cầu, thời gian lưu quá hạn, yêu cầu quyền chưa giải quyết, mục đích thiếu minh bạch |
| **Câu hỏi khi xóa dữ liệu** | Xóa có làm mất bằng chứng hoặc khả năng khôi phục cần thiết không? | Khi hết mục đích hoặc đến hạn, có tiếp tục giữ dữ liệu cá nhân khi không còn căn cứ phù hợp không? |

**Lưu ý:** Đây là các trọng tâm để phân biệt, không phải hai bộ phận tách rời. Chẳng hạn, sự cố lộ dữ liệu cá nhân là vấn đề bảo mật **và** có thể là sự cố quyền riêng tư. Ngược lại, một chiến dịch theo dõi người dùng thiếu mục đích rõ ràng có thể gây rủi ro privacy dù mọi máy chủ đều được bảo vệ tốt.

### 3.3. Bốn tình huống để phân biệt

| Tình huống | Security | Privacy | Kết luận |
| --- | --- | --- | --- |
| Dữ liệu tài khoản bị đánh cắp do API không kiểm tra quyền | Có lỗ hổng nghiêm trọng | Có thể gây tổn hại cho cá nhân và kích hoạt nghĩa vụ xử lý sự cố | **Cả hai** đều bị ảnh hưởng |
| Ứng dụng thu thập vị trí chính xác liên tục để cung cấp dự báo thời tiết theo thành phố; dữ liệu được mã hóa và không rò rỉ | Biện pháp kỹ thuật có thể tốt | Cần xem xét tính cần thiết, mục đích, tần suất và minh bạch | **Rủi ro privacy** dù security tốt |
| Dịch vụ không lưu tên nhưng máy chủ ngừng hoạt động do tấn công từ chối dịch vụ | Có vấn đề về tính sẵn sàng | Chưa đủ thông tin để kết luận vi phạm quyền riêng tư | Chủ yếu là **security** |
| Sản phẩm thông báo rõ mục đích, chỉ lấy dữ liệu tối thiểu nhưng lưu mật khẩu dạng văn bản thuần | Security yếu, nguy cơ chiếm đoạt tài khoản | Các nguyên tắc về mục đích/minh bạch chưa đủ bảo vệ con người | **Không thể coi là privacy tốt** nếu thiếu bảo mật cần thiết |

## 4. Vì sao security tốt chưa đủ để bảo vệ privacy?

Xét một ứng dụng mua sắm có cơ sở dữ liệu mã hóa, truy cập nội bộ được kiểm soát và không có sự cố rò rỉ. Ứng dụng vẫn có thể xử lý dữ liệu cá nhân không phù hợp nếu:

- Buộc người dùng cung cấp ngày sinh chính xác dù đơn hàng không cần thông tin này.
- Thu thập liên tục tọa độ GPS dù chỉ cần địa chỉ giao hàng trong từng đơn.
- Kết hợp lịch sử mua hàng với nguồn dữ liệu ngoài để suy luận đặc điểm nhạy cảm ngoài mục đích đã thông báo.
- Giữ bản sao hành vi người dùng vô thời hạn vì “biết đâu sau này cần”.
- Chia sẻ danh sách người mua với nhà quảng cáo khi chưa đánh giá mục đích, căn cứ xử lý, thông báo và thỏa thuận thích hợp.

Ở đây, câu hỏi privacy xuất hiện **trước** câu hỏi mã hóa: có cần xử lý dữ liệu đó không? Nếu câu trả lời là không, giải pháp ưu tiên là **không thu thập hoặc ngừng xử lý** dữ liệu không cần thiết. Mã hóa dữ liệu dư thừa vẫn để lại rủi ro về mục đích, thời hạn, khả năng suy luận và quyền của cá nhân.

Điều ngược lại cũng đúng: một chính sách quyền riêng tư được soạn cẩn thận không có giá trị bảo vệ đầy đủ nếu hệ thống cho phép truy cập trái phép. Vì vậy, privacy cần các bảo đảm security phù hợp, song phạm vi privacy rộng hơn việc chống xâm nhập.

## 5. Security by Design và Privacy by Design

### 5.1. Hai cách tiếp cận từ đầu vòng đời phát triển

**Security by Design** yêu cầu tích hợp an toàn hệ thống vào kiến trúc, mã nguồn, triển khai và vận hành. Ví dụ: xác thực và phân quyền ngay từ thiết kế API, lưu bí mật đúng cách, kiểm tra đầu vào, mã hóa, giám sát, lập kế hoạch phục hồi.

**Privacy by Design** yêu cầu đặt tác động đến con người vào các quyết định sản phẩm và kỹ thuật ngay từ đầu. Ví dụ: chọn mặc định ít thu thập, chỉ dùng dữ liệu cho mục đích xác định, tránh lưu dữ liệu định danh khi không cần, cung cấp thông báo dễ hiểu, thiết kế luồng thực hiện quyền và kế hoạch xóa ngay khi mô hình dữ liệu được tạo.

Không nên hiểu Privacy by Design là “thêm hộp chọn đồng ý” ở cuối dự án. Tính riêng tư được quyết định bởi những lựa chọn trước đó: có bật tính năng theo dõi hay không, kiến trúc có cho phép tách danh tính khỏi phân tích hay không, dữ liệu được lưu ở đâu, ai được truy cập và thời điểm hết hạn.

### 5.2. Ví dụ thiết kế cùng một tính năng

**Yêu cầu:** Đội sản phẩm muốn đo tỷ lệ hoàn tất bước đăng ký tài khoản.

| Quyết định | Giải pháp thiên về security | Bổ sung privacy phù hợp |
| --- | --- | --- |
| Dữ liệu gửi về hệ thống đo lường | Truyền qua kết nối bảo mật, xác thực nguồn gửi | Gửi sự kiện `signup_completed` và thời gian tổng quát nếu đủ; tránh gửi tên, email, mật khẩu, số điện thoại |
| Người có quyền xem | Chỉ tài khoản phân tích được cấp quyền | Ưu tiên số liệu tổng hợp, giới hạn truy vấn theo cá nhân nếu không cần |
| Nhật ký | Chống sửa/xóa trái phép, giám sát truy cập | Không ghi giá trị nhạy cảm vào log; gán thời hạn lưu và giới hạn mục đích |
| Nhà cung cấp phân tích | Quản lý khóa API, đánh giá an toàn tích hợp | Kiểm tra điều kiện chia sẻ, vai trò của bên nhận, phạm vi dữ liệu và thời gian lưu |
| Kết thúc nhu cầu phân tích | Bảo đảm xóa không phá hủy tính ổn định dịch vụ | Xóa hoặc tổng hợp dữ liệu theo lịch đã định; rà soát bản sao và nơi nhận dữ liệu |

Minh họa bằng mã giả cho nguyên tắc **chỉ phát dữ liệu cần thiết**:

```javascript
// Ví dụ minh họa: dữ liệu sự kiện phục vụ tỷ lệ hoàn tất đăng ký.
function buildSignupMetric(eventTime) {
  return {
    event: 'signup_completed',
    day: eventTime.toISOString().slice(0, 10),
  };
}

// Không đưa email, mật khẩu, số điện thoại hoặc địa chỉ IP
// vào payload khi phép đo chỉ cần tổng số sự kiện theo ngày.
```

Mã trên minh họa **tối thiểu hóa payload**, không tự bảo đảm tính riêng tư của cả hệ thống: server, SDK, proxy và nhật ký vẫn có thể xử lý IP, cookie hoặc định danh thiết bị. Cần đánh giá cả những luồng dữ liệu phát sinh gián tiếp.

## 6. Áp dụng vào toàn bộ vòng đời dữ liệu cá nhân

```mermaid
flowchart LR
    A[Định nghĩa mục đích] --> B[Thu thập tối thiểu]
    B --> C[Sử dụng có giới hạn]
    C --> D[Chia sẻ có kiểm soát]
    D --> E[Lưu giữ theo thời hạn]
    E --> F[Xóa hoặc ẩn danh phù hợp]
    C -. Yêu cầu của chủ thể dữ liệu .-> G[Tiếp nhận và xử lý quyền]
    E -. Yêu cầu của chủ thể dữ liệu .-> G
```

Sơ đồ mô tả luồng đơn giản; thực tế dữ liệu có thể được sử dụng, chia sẻ và cập nhật nhiều lần. Các nghĩa vụ về minh bạch, quyền cá nhân và bảo mật cần được thực hiện xuyên suốt các giai đoạn.

| Giai đoạn | Câu hỏi privacy phải hỏi | Kiểm soát security hỗ trợ |
| --- | --- | --- |
| **1. Xác định mục đích** | Mục đích có cụ thể và phù hợp không? Trường nào thật sự cần? | Phân loại tài sản và mức độ nhạy cảm để chọn bảo vệ phù hợp |
| **2. Thu thập** | Đã thông báo rõ ràng và có căn cứ xử lý thích hợp chưa? Có thể giảm trường hoặc tần suất thu thập không? | Bảo vệ biểu mẫu, kết nối, khóa và xác thực nguồn dữ liệu |
| **3. Sử dụng/phân tích** | Việc sử dụng có đúng mục đích không? Có suy luận, kết hợp dữ liệu vượt kỳ vọng không? | Kiểm soát truy cập, giám sát truy vấn, tách quyền, bảo vệ môi trường phân tích |
| **4. Chia sẻ** | Bên nhận là ai, dùng làm gì, có nhận lượng dữ liệu cần thiết thôi không? | Bảo mật kênh truyền, quản lý nhà cung cấp, giới hạn quyền và ghi vết |
| **5. Lưu giữ** | Thời hạn gắn với mục đích/nghĩa vụ nào? Có rà soát khi hết hạn không? | Mã hóa, sao lưu, kiểm soát truy cập và thời hạn nhật ký |
| **6. Đáp ứng quyền** | Có cơ chế để cá nhân yêu cầu và nhận phản hồi theo quy định áp dụng không? | Xác minh người yêu cầu; tránh lộ dữ liệu cho người mạo danh |
| **7. Xóa hoặc ẩn danh** | Đã hết mục đích/căn cứ giữ chưa? Có dữ liệu ở bản sao, log hoặc bên nhận không? | Xóa an toàn, quản lý bản sao, ngăn khôi phục trái phép khi phù hợp |

**Một quyết định cần cân bằng:** Nhật ký kỹ thuật hữu ích cho phát hiện tấn công và điều tra. Nhưng log có thể chứa mã người dùng, IP, URL chứa thông tin cá nhân hoặc dữ liệu nhập vào. Thiết kế tốt sẽ xác định log nào thật sự cần, che hoặc loại bỏ thông tin không cần thiết, hạn chế người đọc và tự động hết hạn theo lịch hợp lý. Không nên chọn cực đoan “ghi tất cả mãi mãi” hay “không ghi gì”.

### 6.1. Chia sẻ dữ liệu: an toàn đường truyền chưa đủ

Khi gửi dữ liệu khách hàng cho đối tác giao hàng, kênh API được mã hóa mới giải quyết việc bảo vệ trong truyền tải. Cần đồng thời đánh giá: đối tác có thực sự cần trường dữ liệu nào, mục đích xử lý, khả năng dùng lại, thời hạn lưu, nhà thầu phụ, vùng xử lý, quyền truy cập, trách nhiệm khi xảy ra sự cố và cơ chế xóa/hoàn trả khi kết thúc hợp tác.

Nếu đối tác chỉ cần tên người nhận, số liên hệ và địa điểm giao trong thời gian xử lý đơn, việc gửi toàn bộ lịch sử mua hàng cùng các trường hồ sơ khác là vượt nhu cầu, dù API được bảo vệ bằng TLS và khóa mạnh.

### 6.2. Lưu giữ và xóa: phải thiết kế từ đầu

Chính sách lưu giữ cần gắn **loại dữ liệu → mục đích → căn cứ/nhu cầu giữ → thời điểm hết hạn → hành động tiếp theo → người chịu trách nhiệm**. Một số dữ liệu có thể phải giữ theo nghĩa vụ pháp lý hoặc để giải quyết tranh chấp; điều này cần được xác định cụ thể, giới hạn sử dụng trong thời gian giữ, thay vì hứa xóa ngay mọi bản sao trong mọi trường hợp.

Khi xóa cần xem xét cơ sở dữ liệu chính, chỉ mục tìm kiếm, kho phân tích, log, bản xuất dữ liệu, bộ nhớ đệm, bản sao lưu và bên thứ ba. Với bản sao lưu không thể xóa riêng tức thời, cần chính sách vòng đời rõ ràng, bảo vệ bản sao và bảo đảm dữ liệu đã xóa không tự tái xuất hiện khi khôi phục. “Ẩn trên giao diện” chưa có nghĩa là “đã xóa khỏi các hệ thống”.

### 6.3. Ẩn danh và bút danh hóa không giống nhau

- **Bút danh hóa (pseudonymization):** Thay tên hoặc định danh trực tiếp bằng mã khác, nhưng vẫn có khả năng liên kết lại thông qua khóa, bảng ánh xạ hoặc dữ liệu phụ trợ. Đây thường vẫn là dữ liệu cá nhân và cần bảo vệ.
- **Ẩn danh hóa (anonymization):** Xử lý sao cho không còn khả năng nhận diện cá nhân bằng các phương tiện hợp lý trong bối cảnh liên quan. Phải xem xét rủi ro tái nhận diện từ các tập dữ liệu khác; chỉ đổi tên thành mã không đủ để tuyên bố đã ẩn danh.
- **Mã hóa (encryption):** Giúp bảo mật dữ liệu khi có khóa phù hợp, nhưng không tự làm mất tính cá nhân của dữ liệu; người có quyền giải mã vẫn có thể nhận diện cá nhân.

## 7. Cách đánh giá rủi ro: Threat Modeling và Privacy Impact Assessment

Hai hoạt động bổ sung cho nhau và có thể dùng chung sơ đồ luồng dữ liệu.

**Threat Modeling — Mô hình hóa mối đe dọa** hỏi: Tài sản nào cần bảo vệ, ai có thể tấn công hoặc dùng sai quyền, điểm tin cậy ở đâu, lỗ hổng nào dẫn đến lộ/sửa dữ liệu hoặc gián đoạn, và cần biện pháp kỹ thuật nào?

**Privacy Impact Assessment (PIA) — Đánh giá tác động quyền riêng tư** hỏi: Hoạt động xử lý có cần thiết và tương xứng không, ai chịu tác động, dữ liệu nhạy cảm ra sao, có giám sát/lập hồ sơ hay quyết định tự động không, các quyền và kỳ vọng bị ảnh hưởng thế nào, và có cách giảm phạm vi xử lý không?

Trong một số hệ thống pháp luật hoặc chính sách nội bộ, hình thức đánh giá có tên riêng và có thể bắt buộc với loại xử lý nhất định. **DPIA** thường chỉ một dạng đánh giá tác động bảo vệ dữ liệu theo chế độ pháp lý tương ứng. Việc có nghĩa vụ lập PIA/DPIA, thời hạn và nội dung hồ sơ cụ thể cần đối chiếu với quy định hiện hành áp dụng cho tổ chức và hoạt động xử lý; bài học này không thay thế tư vấn pháp lý.

**Ví dụ: Tính năng gợi ý địa điểm dựa trên vị trí**

| Câu hỏi | Threat Modeling | Privacy Impact Assessment |
| --- | --- | --- |
| Dữ liệu vị trí có thể bị lộ ở đâu? | API, ứng dụng, log, tài khoản quản trị, dịch vụ bên thứ ba | Nếu lộ hoặc bị kết hợp với lịch sử, cá nhân có thể bị theo dõi như thế nào? |
| Có cần vị trí chính xác không? | Nếu lưu, phải bảo vệ độ nhạy cao | Có thể dùng vị trí gần đúng hoặc xử lý trên thiết bị thay thế không? |
| Ai truy cập dữ liệu? | Kiểm tra quyền của dịch vụ, nhân viên và nhà cung cấp | Mỗi vai trò có cần biết dữ liệu định danh hoặc lịch sử dài hạn không? |
| Giữ bao lâu? | Cấu hình kiểm soát truy cập, sao lưu, xóa an toàn | Thời gian giữ nào phù hợp với mục đích gợi ý hiện tại? |

Một quy trình thực hành ngắn: (1) vẽ luồng dữ liệu và bên nhận; (2) liệt kê mục đích và loại dữ liệu; (3) xác định cả mối đe dọa bảo mật lẫn tác động quyền riêng tư; (4) thử cách **giảm hoặc loại bỏ xử lý** trước khi bổ sung kiểm soát; (5) giao chủ sở hữu, lưu quyết định và rà soát khi chức năng thay đổi.

## 8. Tình huống thực hành: Ứng dụng giao hàng

Một ứng dụng thu thập tên, số điện thoại, địa chỉ, vị trí trực tiếp, lịch sử đơn và mã thiết bị. Đội kỹ thuật triển khai mã hóa khi truyền/lưu, phân quyền cho nhân viên và sao lưu định kỳ. Sau đó đội tăng trưởng đề xuất giữ lịch sử vị trí 24 tháng để phân tích quảng cáo, đồng thời gửi dữ liệu cho một đối tác phân tích mới.

**Đánh giá security:** Các biện pháp hiện có có ích nhưng cần kiểm tra độ rộng phân quyền, khóa và nhật ký, đường truyền và bảo mật của đối tác, khả năng truy vấn dữ liệu lịch sử, quản lý sao lưu và phản ứng sự cố.

**Đánh giá privacy:** Mục đích giao hàng không tự động cho phép thu thập vị trí liên tục hoặc dùng lịch sử vị trí cho quảng cáo. Cần hỏi liệu tính năng có thể dùng địa chỉ giao hàng và vị trí tại thời điểm cần thiết, thay vì lịch sử chi tiết; đánh giá căn cứ xử lý, nội dung thông báo, quyền/lựa chọn thích hợp và thời hạn lưu; xem xét tác động của việc chia sẻ với đối tác.

**Phương án điều chỉnh đề xuất:**

1. Chỉ truy cập vị trí khi người dùng chọn tính năng cần vị trí, ở độ chính xác và tần suất phù hợp; ưu tiên nhập địa chỉ thủ công khi đáp ứng nhu cầu.
2. Tách dữ liệu phục vụ hoàn thành đơn hàng khỏi dữ liệu phân tích; dùng chỉ số tổng hợp hoặc dữ liệu đã giảm khả năng định danh khi có thể.
3. Chỉ giữ thông tin theo chính sách thời hạn gắn với mục đích và nghĩa vụ áp dụng; cài đặt cơ chế hết hạn, xóa và kiểm tra bản sao.
4. Trước khi tích hợp đối tác mới, xác định trường dữ liệu tối thiểu, mục đích, vai trò/trách nhiệm các bên, điều kiện sử dụng lại, bảo mật, thời hạn lưu và cách xử lý yêu cầu quyền, sự cố.
5. Cập nhật thông báo và trải nghiệm kiểm soát của người dùng phù hợp với hoạt động xử lý thực tế; tiến hành đánh giá tác động khi cần.

**Bài học từ tình huống:** Mã hóa và phân quyền xử lý rủi ro truy cập trái phép, còn tối thiểu hóa, giới hạn mục đích, minh bạch và quản lý chia sẻ xử lý rủi ro quyền riêng tư do chính quyết định sản phẩm tạo ra. Cần cả hai nhóm giải pháp.

## 9. Phối hợp vai trò trong tổ chức

| Vai trò | Đóng góp chính |
| --- | --- |
| **Sản phẩm/nghiệp vụ** | Nêu mục đích sử dụng, nhu cầu dữ liệu thật sự, giá trị cho người dùng và các lựa chọn ít xâm lấn hơn |
| **Kỹ sư/kiến trúc sư** | Lập luồng dữ liệu, thiết kế giới hạn thu thập và quyền truy cập, cơ chế lưu giữ/xóa, kiểm soát an toàn kỹ thuật |
| **Security** | Đánh giá đe dọa, bảo vệ hệ thống, kiểm thử/giám sát và phản ứng sự cố kỹ thuật |
| **Privacy/pháp chế/tuân thủ** | Đánh giá căn cứ và phạm vi xử lý, minh bạch, quyền cá nhân, chia sẻ, chuyển dữ liệu và đánh giá tác động theo yêu cầu áp dụng |
| **Vận hành/hỗ trợ khách hàng** | Tiếp nhận yêu cầu dữ liệu, xử lý theo quy trình được phê duyệt, báo cáo sự cố và phản hồi đúng người |

Trách nhiệm có thể phân bổ khác nhau ở từng tổ chức. Điểm cốt lõi là **người quyết định mục đích xử lý và người xây hệ thống phải phối hợp với nhau**, không chuyển toàn bộ trách nhiệm privacy sang bộ phận bảo mật hoặc một bản chính sách.

### Checklist ngắn trước khi đưa tính năng xử lý dữ liệu cá nhân vào sử dụng

- [ ] Có mô tả rõ mục đích, loại dữ liệu, nguồn thu thập, người sử dụng và các bên nhận.
- [ ] Mỗi trường dữ liệu, độ chính xác và tần suất được giải thích theo nhu cầu; đã xem xét phương án thu thập ít hơn.
- [ ] Có căn cứ xử lý và thông báo phù hợp; trải nghiệm lựa chọn hoặc đồng ý được thiết kế khi cần.
- [ ] Đã phân loại dữ liệu, xác định quyền truy cập, biện pháp bảo vệ truyền/lưu và cách giám sát phù hợp.
- [ ] Có chính sách lưu giữ, hết hạn, xóa/ẩn danh và xử lý dữ liệu trong sao lưu, log và hệ thống đối tác.
- [ ] Có khả năng tiếp nhận, xác minh và đáp ứng các quyền của chủ thể dữ liệu theo quy định áp dụng.
- [ ] Hoạt động chia sẻ hoặc dùng cho mục đích mới đã được rà soát; đánh giá tác động khi thuộc trường hợp cần thực hiện.
- [ ] Có chủ sở hữu kiểm soát, cách phát hiện/báo cáo sự cố và lịch rà soát sau khi tính năng thay đổi.

## 10. Những nhầm lẫn thường gặp

**“Dữ liệu đã mã hóa thì không còn là dữ liệu cá nhân.”** Sai. Mã hóa bảo vệ tính bí mật nhưng không xóa mối liên hệ với cá nhân nếu vẫn có thể giải mã hoặc liên kết.

**“Không bị hack nghĩa là không có vấn đề privacy.”** Sai. Thu thập vượt mức, giữ quá hạn, theo dõi không phù hợp hoặc dùng sai mục đích vẫn có thể gây hại mà không có kẻ tấn công.

**“Người dùng đã đồng ý thì có thể sử dụng dữ liệu cho mọi thứ.”** Sai. Phạm vi, mục đích và điều kiện của sự đồng ý (khi đây là căn cứ áp dụng) phải được tôn trọng; việc xử lý còn phải đáp ứng các yêu cầu khác. Không nên coi đồng ý là giải pháp mặc định cho mọi trường hợp.

**“Dữ liệu nội bộ không cần quan tâm privacy.”** Sai. Quyền truy cập nội bộ hợp lệ về kỹ thuật không tự cho phép nhân viên dùng dữ liệu cá nhân cho bất kỳ mục đích nào.

**“Xóa tài khoản là đủ để xóa mọi dữ liệu.”** Chưa chắc. Phải đánh giá dữ liệu còn ở log, sao lưu, công cụ phân tích và bên nhận; đồng thời đối chiếu nghĩa vụ lưu giữ được áp dụng.

**“Ẩn tên và thay bằng user ID nghĩa là dữ liệu đã ẩn danh.”** Sai trong nhiều trường hợp. ID có thể liên kết lại hoặc kết hợp với dữ liệu khác để nhận diện cá nhân; đó có thể chỉ là bút danh hóa.

## 11. Câu hỏi tự kiểm tra

1. Một hệ thống ghi lại vị trí chi tiết của khách hàng nhiều năm, được mã hóa và chỉ cấp quyền cho hai quản trị viên. Những câu hỏi nào thuộc security, những câu hỏi nào thuộc privacy?
2. Bạn cần đo số người bấm nút “Hoàn tất”. Có cần đưa email và số điện thoại vào mỗi sự kiện phân tích không? Có nguồn dữ liệu định danh gián tiếp nào khác cần kiểm tra?
3. Khi gửi dữ liệu cho nhà cung cấp, tại sao kiểm tra TLS và khóa API vẫn chưa đủ?
4. Vì sao việc xóa dữ liệu cần được xem xét từ khi thiết kế kiến trúc lưu trữ?

**Gợi ý trả lời:** (1) Security xem xét phân quyền, mã hóa, nhật ký và đe dọa; privacy xem xét mục đích, nhu cầu vị trí chính xác, thời gian lưu và tác động theo dõi. (2) Thường không cần thông tin liên hệ nếu chỉ đếm sự kiện; cần kiểm tra IP, cookie, SDK và log. (3) Phải làm rõ mục đích, lượng dữ liệu, quyền sử dụng, thời hạn lưu và trách nhiệm của bên nhận. (4) Dữ liệu có nhiều bản sao và luồng truyền; thiếu thiết kế từ đầu khiến việc tìm, hết hạn và xóa đúng trở nên khó khăn.

## 12. Ghi nhớ

- **Security** chủ yếu trả lời: *Dữ liệu và hệ thống có được bảo vệ trước truy cập, thay đổi hoặc gián đoạn trái phép không?*
- **Privacy** chủ yếu trả lời: *Việc xử lý dữ liệu cá nhân có cần thiết, phù hợp mục đích, minh bạch, giới hạn và tôn trọng quyền của cá nhân không?*
- **Security là điều kiện hỗ trợ quan trọng cho privacy, nhưng không tự bảo đảm privacy.** Để thiết kế hệ thống xử lý dữ liệu cá nhân có trách nhiệm, hãy đồng thời bảo vệ dữ liệu, giảm thu thập, quản lý chia sẻ, xác định thời hạn lưu/xóa, tạo cơ chế thực hiện quyền và đánh giá tác động từ đầu.
