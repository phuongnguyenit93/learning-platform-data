# Hiển thị ngữ cảnh yêu cầu để người dùng nhận ra phê duyệt giả

> **Chương:** Trải nghiệm và khả năng tiếp cận  
> **Phạm vi module:** `SECURITY_AUTHENTICATION_MULTI_FACTOR_AUTHENTICATION` — hiểu bản chất xác thực đa yếu tố (MFA) và các yếu tố liên quan. Bài học thuộc **bảo mật nói chung**, không phụ thuộc ngôn ngữ lập trình, hệ điều hành hay một nhà cung cấp cụ thể.

## 1. Vì sao một nút “Phê duyệt” có thể trở thành điểm yếu?

Một người đang làm việc bỗng nhận thông báo trên điện thoại:

> “Có yêu cầu đăng nhập. **Phê duyệt** / **Từ chối**.”

Họ không mở trình duyệt, không vừa nhập mật khẩu, nhưng lại có một yêu cầu MFA. Họ có thể nghĩ đây là lỗi của ứng dụng, thông báo từ một phiên cũ hoặc yêu cầu do đồng nghiệp tạo. Nếu kẻ tấn công đã biết mật khẩu và liên tục kích hoạt các thông báo, người dùng có thể **bấm phê duyệt để thông báo ngừng xuất hiện**.

Kiểu lạm dụng ấy thường được gọi là **MFA fatigue** hoặc **push bombing**. Đây là tình huống trong đó việc có thêm một yếu tố không tự bảo đảm người dùng đã chủ động đồng ý với **đúng yêu cầu**.

Thông báo thiếu ngữ cảnh tạo ra hai vấn đề đồng thời:

- **Về bảo mật:** người dùng không có đủ dấu hiệu để nhận ra yêu cầu do kẻ khác khởi tạo, hoặc chỉ nhận ra khi đã quá muộn.
- **Về trải nghiệm:** người dùng hợp lệ có thể nhầm lẫn giữa nhiều yêu cầu, mất thời gian, bấm sai hoặc không hiểu phải xử lý thông báo bất thường thế nào.

Mục tiêu bài học là làm cho thông báo MFA trở thành một **điểm ra quyết định có thông tin**: người dùng hiểu **ai đang yêu cầu, cho tài khoản nào, tại dịch vụ nào, để làm gì, từ đâu và trong khoảng thời gian nào** — đồng thời hệ thống phải **xác minh kỹ thuật**, không đặt toàn bộ an toàn lên sự tỉnh táo của người dùng.

**Nguyên tắc:** hiển thị ngữ cảnh giúp phát hiện gian lận và giảm nhầm lẫn, nhưng **không tự biến push/OTP thành giao thức chống phishing**.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Nhận diện thông báo MFA đáng ngờ và rủi ro phê duyệt mù.
2. Phân biệt **ngữ cảnh giao diện**, **bằng chứng xác thực**, **ý định xác thực** và **phê duyệt giao dịch**.
3. Chọn trường thông tin quan trọng cần xuất hiện trong thông báo: dịch vụ, tài khoản, hành động, thiết bị, thời điểm và tín hiệu vị trí có giới hạn.
4. Giải thích **number matching/challenge transfer**, sự khác biệt với nút Approve thuần túy và yêu cầu OOB của NIST SP 800-63B-4.
5. Thiết kế hiển thị dễ hiểu khi có nhiều yêu cầu cùng lúc, callback đến trễ và yêu cầu bị hủy.
6. Tránh tạo cảm giác an toàn giả từ IP, địa lý, logo hoặc tên thiết bị có thể sai lệch.
7. Cung cấp thao tác **Từ chối, Báo cáo yêu cầu lạ, Đổi phương thức** an toàn mà không mở đường bỏ MFA.
8. Đánh giá khả năng tiếp cận theo WCAG 2.2, bao gồm người dùng không thể chép/nhớ mã, dùng trình đọc màn hình hoặc không dùng smartphone.
9. Viết checklist và kiểm thử bảo mật–trải nghiệm cho phê duyệt MFA.

## 2. Bốn khái niệm cần phân biệt

| Khái niệm | Câu hỏi nó trả lời | Ví dụ | Điều nó không chứng minh |
|---|---|---|---|
| **Ngữ cảnh yêu cầu** | Yêu cầu này trông như thế nào, cho việc gì? | “Đăng nhập cổng nhân sự, Firefox trên Windows, 14:32” | Người dùng đã thực sự khởi tạo yêu cầu |
| **Authentication intent** | Người dùng có **chủ động tham gia** thao tác xác thực này không? | Nhập mã từ màn hình chính sang ứng dụng xác thực | Người dùng không bị lừa về trang hoặc giao dịch |
| **Bằng chứng authenticator** | Phương tiện đã liên kết có phản hồi hợp lệ không? | Mã OOB hợp lệ; WebAuthn assertion có chữ ký | Người dùng có quyền làm mọi hành động |
| **Phê duyệt giao dịch** | Người dùng có đồng ý **đúng nội dung hành động** không? | Xác nhận người nhận, số tiền, phiên bản giao dịch | Chỉ vì đã đăng nhập là được phép giao dịch |

**Ngữ cảnh là dữ liệu để giúp con người đánh giá**. Nó không phải nhóm yếu tố thứ tư, không phải bằng chứng danh tính pháp lý, và không thay thế kiểm tra chữ ký, challenge, hạn dùng, session hay authorization ở phía dịch vụ.

### 2.1. Ngữ cảnh phải gắn với một yêu cầu có định danh

~~~text
Authentication request (mô hình khái niệm):
  request_id       : R-731...  (định danh khó đoán phía máy chủ)
  account_id       : tài khoản đã được liên kết
  relying_party    : cổng nhân sự
  action           : đăng nhập mới
  created_at       : 14:32:10 UTC+7
  expires_at       : thời hạn theo chính sách
  client_context   : browser, OS, thiết bị, tín hiệu mạng
  authenticator_id : ứng dụng xác thực đã đăng ký
  required_policy  : MFA đủ mức yêu cầu
  status           : PENDING / DENIED / EXPIRED / COMPLETED
~~~

Đây không phải cấu trúc chuẩn hóa của mọi nhà cung cấp. Nó giúp hiểu rằng **thông báo và hành động Approve/Deny phải trỏ tới đúng `request_id` ở máy chủ**, thay vì “yêu cầu mới nhất của tài khoản”.

Nếu người dùng mở hai cửa sổ đăng nhập, mỗi lần xác thực cần có ngữ cảnh riêng. Hệ thống không được lấy thông tin của cửa sổ A nhưng lại hoàn tất phiên B.

### 2.2. Nguồn nào đáng tin?

- **Tài khoản, tên dịch vụ và hành động:** nên lấy từ cấu hình/đăng ký tin cậy của RP hoặc IdP, không từ nhãn tùy ý do bên yêu cầu đăng nhập gửi.
- **Thời điểm tạo, trạng thái, phạm vi quyền:** lấy từ bản ghi yêu cầu được kiểm soát phía verifier.
- **Trình duyệt, hệ điều hành, tên thiết bị:** có thể được suy ra từ user agent hoặc dữ liệu thiết bị và **có thể bị giả/mất chính xác**.
- **Địa điểm đăng nhập:** thường chỉ là **ước lượng từ địa chỉ IP**, không phải vị trí GPS đã xác minh.
- **Số tiền, người thụ hưởng, quyền cần cấp:** phải lấy từ **bản ghi giao dịch phía server**, không từ chuỗi mô tả do client tự gửi.

**Thứ tự ưu tiên:** dữ liệu xác thực được bằng chính sách/hệ thống tin cậy trước; tín hiệu rủi ro chưa xác minh sau và phải được gắn nhãn tương ứng.

## 3. Các dạng phê duyệt giả mà người dùng cần nhận ra

### 3.1. MFA fatigue và push bombing

Kẻ tấn công có thể có mật khẩu đúng nhưng không có yếu tố thứ hai. Họ kích hoạt nhiều yêu cầu push khiến điện thoại người dùng rung liên tục. Nếu chỉ cần **Approve**, người dùng có nguy cơ bấm nhầm hoặc bấm để tránh bị làm phiền.

**Dấu hiệu:** nhiều yêu cầu trong lúc không đăng nhập, liên tục trong thời gian ngắn, không khớp dịch vụ hoặc thiết bị đang sử dụng.

**Kiểm soát:** giới hạn tần suất push, cảnh báo mẫu bất thường, yêu cầu chuyển bí mật giữa hai kênh theo chuẩn OOB phù hợp, thao tác từ chối và báo cáo.

### 3.2. Vishing: “Tôi là hỗ trợ kỹ thuật, hãy bấm Approve”

Một người gọi điện tự xưng là bộ phận an ninh, giải thích rằng “thông báo MFA là để thử bảo mật” và yêu cầu người dùng phê duyệt.

**Quy tắc cho người dùng:** nhân viên hỗ trợ không cần người dùng **phê duyệt một yêu cầu đăng nhập mà họ không tự bắt đầu**. Nếu nghi ngờ, từ chối và kiểm tra qua kênh hỗ trợ chính thức, không gọi số/nhấn link được cung cấp trong thông điệp đáng ngờ.

### 3.3. Đăng nhập giả qua phishing relay

Người dùng vào một trang trông giống dịch vụ thật rồi nhập mật khẩu. Trang giả chuyển dữ liệu sang dịch vụ thật, khiến điện thoại nhận **yêu cầu MFA thật**. Thông báo có thể hiện đúng tên dịch vụ, vì chính dịch vụ thật đã phát hành nó.

Đây là lý do **ngữ cảnh đúng tên thương hiệu vẫn không đảm bảo yêu cầu do người dùng hợp lệ tự bắt đầu trên website thật**. Ngữ cảnh giúp con người phát hiện bất thường, nhưng không ngăn chắc chắn kiểu chuyển tiếp thời gian thực.

### 3.4. Phê duyệt nhầm giữa nhiều yêu cầu

Người dùng đang đăng nhập ứng dụng A thì có một yêu cầu B đến sau. Hai thông báo đều có logo giống nhau. Nếu giao diện chỉ hiển thị “Đăng nhập mới”, người dùng có thể phê duyệt B trong khi tưởng đang phê duyệt A.

Giải pháp là **nhận diện rõ từng yêu cầu**, hiển thị khác biệt có ý nghĩa, kiểm tra trạng thái/request ID phía server và vô hiệu các yêu cầu cũ hoặc đã hủy.

### 3.5. Phê duyệt thao tác nhạy cảm được ngụy trang thành đăng nhập

Một request thực chất là **thêm khóa bảo mật mới**, **đổi số MFA** hoặc **cấp quyền truy cập dữ liệu**, nhưng thông báo chỉ nói “Xác nhận danh tính”. Người dùng có thể chấp thuận mà không nhận biết hậu quả.

**Nếu hành động là thao tác nhạy cảm, tên hành động phải xuất hiện rõ.** “Đăng nhập”, “Thêm phương tiện xác thực”, “Đổi email” và “Phê duyệt giao dịch” không được dùng chung một nhãn mơ hồ.

## 4. Nên hiển thị thông tin gì trong yêu cầu MFA?

### 4.1. Thông tin tối thiểu có ích

| Trường | Hiển thị gợi ý | Giá trị cho người dùng | Lưu ý tin cậy/quyền riêng tư |
|---|---|---|---|
| **Hành động** | “Đăng nhập” / “Thêm khóa bảo mật” | Nhận ra mục đích và rủi ro | Lấy từ action server-side, không từ client |
| **Tên dịch vụ/RP** | “Cổng nhân sự” | Đối chiếu việc đang làm | Dùng tên đã quản lý, tránh tên thương hiệu tự khai |
| **Tài khoản** | “p***@example.com” | Tránh nhầm tài khoản cá nhân/công việc | Che bớt định danh trên màn hình khóa |
| **Thời điểm bắt đầu** | “14:32 hôm nay (UTC+7)” | So với thời điểm vừa thao tác | Hiển thị rõ múi giờ, đồng hồ phía server |
| **Thiết bị/trình duyệt** | “Firefox trên Windows” | Nhận ra thiết bị quen thuộc | Có thể giả hoặc sai; ghi “theo tín hiệu thiết bị” |
| **Vùng mạng ước lượng** | “Khu vực Hà Nội, ước tính qua IP” | Tín hiệu bất thường bổ sung | VPN, proxy, mạng di động làm sai; không là chứng cứ duy nhất |
| **Mã đối chiếu/yêu cầu** | Mã cần **chuyển giữa hai kênh** | Giảm phê duyệt mù, nối đúng yêu cầu | Không làm lộ mã bí mật cho người ngoài |
| **Trạng thái/hạn** | “Hết hạn sau…” | Tránh thao tác với request cũ | Hết hạn phải được thực thi ở server |
| **Hành động tiêu cực** | “Không phải tôi / Báo cáo” | Dễ từ chối và báo gian lận | Có tác động rõ, không ẩn sau menu phụ |

Không phải mọi trường đều luôn có dữ liệu đáng tin. **Thiếu ngữ cảnh tốt hơn bịa độ chính xác**: ví dụ nếu không xác định được loại thiết bị, hiển thị “Thiết bị chưa xác định” thay vì đưa tên mặc định gây hiểu nhầm.

### 4.2. Thứ tự trình bày thông tin

Một giao diện dễ hiểu thường ưu tiên:

1. **Bạn đang phê duyệt hành động gì?**
2. **Cho tài khoản nào và dịch vụ nào?**
3. **Bạn có tự bắt đầu hành động này không?**
4. **Bằng chứng nào nối yêu cầu ở thiết bị chính với thiết bị xác thực?**
5. **Các tín hiệu bổ sung có phù hợp không?** (thiết bị, thời điểm, địa điểm ước tính)
6. **Bạn muốn từ chối hoặc báo cáo điều đáng ngờ không?**

Nút màu sắc nổi bật không được thay cho nội dung. Tránh giao diện mà **Approve to, xanh, ở đầu màn hình**, còn **Deny nhỏ, mờ, khó bấm**: thiết kế ấy tạo sai lệch quyết định, đặc biệt khi người dùng vội.

### 4.3. Không lộ dữ liệu nhạy cảm trên màn hình khóa

Một thông báo đẩy dạng *preview* có thể xuất hiện khi điện thoại chưa mở khóa hoặc trên đồng hồ thông minh. Nó không nên để lộ đầy đủ:

- Email/định danh cá nhân, mã nhân viên, số điện thoại.
- Nội dung giao dịch tài chính, tài liệu mật hoặc vai trò nội bộ.
- Mã xác thực có thể được dùng từ xa.
- Thông tin cho phép đoán danh sách tài khoản hay hệ thống đang truy cập.

**Ví dụ phân tầng hiển thị:**

- **Màn hình khóa:** “Có yêu cầu xác thực mới. Mở ứng dụng để xem chi tiết.”
- **Trong ứng dụng xác thực đã được bảo vệ:** hiển thị tên dịch vụ, tài khoản được che, hành động, thời điểm, tín hiệu máy và cơ chế chuyển mã.
- **Trên màn hình giao dịch gốc:** hiển thị nội dung cần xác nhận và trạng thái tương ứng.

**Không đánh đổi bảo mật ngữ cảnh bằng cách để mọi dữ liệu xuất hiện trên lock screen.**

## 5. Từ thông báo mù đến yêu cầu có ngữ cảnh

### 5.1. Ví dụ giao diện yếu

~~~text
Thông báo xác thực
------------------------------------
Có yêu cầu đăng nhập.

[ PHÊ DUYỆT ]   [ TỪ CHỐI ]
------------------------------------
~~~

Người dùng không biết dịch vụ nào, tài khoản nào, yêu cầu khi nào, đang ở thiết bị gì, và họ có tự tạo yêu cầu ấy hay không. Tệ hơn, nếu **Approve trực tiếp từ thông báo màn hình khóa**, người dùng có thể bấm mà không đọc.

### 5.2. Ví dụ giao diện tốt hơn

~~~text
XÁC MINH YÊU CẦU ĐĂNG NHẬP

Dịch vụ:     Cổng nhân sự (đã đăng ký)
Tài khoản:   p***@example.com
Hành động:   Đăng nhập mới
Bắt đầu:     14:32 hôm nay, UTC+7
Trình duyệt: Firefox trên Windows (tín hiệu ước lượng)
Khu vực IP:  Không đủ tin cậy để xác định

Bạn có đang mở màn hình đăng nhập của dịch vụ này?

Hãy nhập mã đang hiển thị trên màn hình đăng nhập
của bạn vào ứng dụng xác thực để tiếp tục.

[Mã từ màn hình đăng nhập: ______]

[ XÁC NHẬN MÃ ]     [ KHÔNG PHẢI TÔI ]

Nếu bạn không bắt đầu đăng nhập: đừng xác nhận.
Chọn "Không phải tôi" để từ chối và báo cáo.
~~~

**Đây là ví dụ khái niệm**, chưa phải khẳng định mọi ứng dụng OOB đều đạt NIST chỉ nhờ giao diện này. Verifier còn phải xác thực thiết bị OOB, kiểm mã, thời hạn, single-use, chống đoán thử và duy trì binding đúng yêu cầu.

### 5.3. Khi yêu cầu là thao tác thay MFA

~~~text
HÀNH ĐỘNG NHẠY CẢM: THÊM PHƯƠNG TIỆN XÁC THỰC

Dịch vụ:       Quản lý tài khoản
Tài khoản:     p***@example.com
Hành động:     Đăng ký thêm khóa bảo mật mới
Yêu cầu lúc:   14:40 (UTC+7)

Nếu bạn chỉ đang đăng nhập, ĐỪNG xác nhận yêu cầu này.
Nếu bạn không chủ động thêm khóa, hãy từ chối và báo cáo.

[ TIẾP TỤC XÁC THỰC THEO PHƯƠNG THỨC AN TOÀN ]
[ KHÔNG PHẢI TÔI ]
~~~

Đặt **tên hành động cụ thể** ở dòng đầu giúp người dùng nhận ra bất thường trước khi quan tâm các chi tiết như IP hoặc thiết bị.

### 5.4. Trường hợp tên dịch vụ bị giả mạo

Logo đẹp, màu sắc thương hiệu và tên “Công ty” không chứng minh request thật: thông báo giả có thể do ứng dụng khác hoặc nội dung hiển thị bị lừa đảo.

Người dùng nên xác nhận trong **ứng dụng authenticator đã đăng ký và tin cậy**, không làm theo nút/link trong SMS/email lạ dẫn tới một trang “Approve MFA”. Phía dịch vụ phải bảo vệ kênh OOB và định danh thiết bị; không chấp nhận callback từ một nguồn chỉ tự khai tên ứng dụng.

## 6. Number matching và yêu cầu OOB theo NIST: chi tiết dễ nhầm

### 6.1. Number matching đúng nghĩa chuyển bí mật giữa hai kênh

Một cơ chế chống *blind approval* hữu ích là:

1. Người dùng **tự mở phiên đăng nhập thật** trên thiết bị chính.
2. Verifier tạo **một bí mật ngẫu nhiên ngắn hạn** và hiển thị ở **kênh chính**.
3. Thiết bị xác thực nhận yêu cầu qua **kênh phụ đã liên kết và được xác thực**.
4. Người dùng **chuyển bí mật từ màn hình chính sang ứng dụng xác thực**, chẳng hạn nhập số được hiển thị vào ứng dụng.
5. Verifier kiểm tra đúng bí mật, đúng request, đúng authenticator, trong hạn, **chưa được sử dụng**.
6. Chỉ khi mọi điều kiện được đáp ứng, verifier mới công nhận kết quả; không tự phát hành phiên khi người dùng chỉ mở thông báo.

~~~mermaid
sequenceDiagram
    participant U as Người dùng
    participant P as Kênh chính / trình duyệt
    participant V as Verifier
    participant A as Ứng dụng xác thực OOB
    U->>P: Chủ động bắt đầu đăng nhập
    P->>V: Yêu cầu MFA cho flow R1
    V-->>P: Hiển thị bí mật ngẫu nhiên 731205
    V->>A: Đẩy yêu cầu R1 qua kênh đã xác thực
    A-->>U: Hiển thị ngữ cảnh R1 và ô nhập mã
    U->>A: Nhập 731205 nhìn từ màn hình chính
    A->>V: Phản hồi qua kênh phụ được bảo vệ
    V->>V: Kiểm tra secret + R1 + single-use + expiry
    V-->>P: Thành công nếu đầy đủ điều kiện
~~~

Mã `731205` chỉ là **dữ liệu giả để minh họa**, không phải mã thực. Cách khác trong NIST là **nhận mã trên kênh phụ rồi nhập vào kênh chính**. Với hai cách, bí mật được **chuyển** giữa kênh chính và kênh phụ theo giao thức.

### 6.2. Chỉ so sánh mã rồi bấm Approve là chưa đủ theo NIST 2025

**Điểm chuẩn tắc cần chú ý:** NIST SP 800-63B-4 nêu rõ cách **hiển thị bí mật ở cả hai kênh, yêu cầu người dùng chỉ so sánh rồi bấm Approve** không còn được chấp nhận như cơ chế OOB theo các yêu cầu của chuẩn. Lý do là người dùng có thể chấp thuận mà không thực sự đối chiếu trong những đợt MFA fatigue. Việc đưa **một danh sách số để chọn** cũng không đáp ứng yêu cầu chuyển bí mật do khả năng đoán.

Do đó cần phân biệt:

| Thiết kế | Phán đoán |
|---|---|
| “Yêu cầu đăng nhập. Bấm Approve” | Dễ bị phê duyệt mù; không phải cơ chế chuyển secret theo NIST |
| Hiện số giống nhau trên laptop/điện thoại, chỉ hỏi “Có trùng không?” | **Không đáp ứng** hình thức OOB NIST SP 800-63B-4 nêu ở trên |
| Laptop hiển thị số, người dùng **nhập số vào authenticator** | Có cơ chế chuyển bí mật; còn phải thỏa các yêu cầu verifier/OOB khác |
| Authenticator nhận mã, người dùng **nhập vào phiên chính** | Có cơ chế chuyển bí mật; còn phải thỏa các yêu cầu khác |
| “Chọn một trong ba số đang có trên màn hình điện thoại” | Không đủ theo ghi chú NIST về lựa chọn trong danh sách |
| WebAuthn/passkey với ràng buộc origin/RP ID và UV phù hợp | Là **cơ chế mật mã khác**, không cần lấy UI number matching làm bằng chứng chống phishing |

Không nên gọi mọi nút “number matching” là an toàn ngang nhau. Cần kiểm tra **bí mật có được chuyển, verifier có đối chiếu đúng request và kênh có xác thực không**.

### 6.3. Giới hạn của number matching

- Một kẻ tấn công có thể điều khiển trang giả và **chuyển tiếp dữ liệu** theo thời gian thực nếu người dùng bị lừa tương tác.
- Người dùng có thể tự nhập số do kẻ gian đọc qua điện thoại.
- Một màn hình bị phần mềm độc hại kiểm soát có thể hiển thị ngữ cảnh giả.
- Khi nhiều request đồng thời, người dùng có thể chuyển đúng số nhưng **nhầm request** nếu định danh và trạng thái không được gắn chặt.

**Vì vậy number matching hữu ích trước blind approval, nhưng không được quảng bá là phishing-resistant chỉ vì có bước nhập mã.** Theo NIST, OTP/OOB nhập tay không có ràng buộc mật mã với verifier name theo yêu cầu chống phishing.

### 6.4. Các điều kiện kỹ thuật vẫn phải giữ

Theo NIST SP 800-63B-4 đối với OOB:

- Bí mật ngẫu nhiên **ít nhất sáu chữ số thập phân hoặc tương đương** và được sinh bằng nguồn ngẫu nhiên mật mã phù hợp.
- Lượt xác thực OOB phải hoàn tất trong **không quá 10 phút**.
- Bí mật chỉ được chấp nhận **một lần** trong thời hạn.
- Với bí mật dưới 64 bit phải có **giới hạn thử sai** theo tài khoản.
- Phát hành mã mới **không được reset** bộ đếm thử thất bại.
- Hệ thống push **nên giới hạn tần suất hoặc tổng số thông báo** kể từ lần xác thực thành công.
- Thiết bị OOB phải được nhận diện/xác thực và sử dụng kênh bảo vệ theo yêu cầu; PSTN có hạn chế riêng.

**Thông tin ngữ cảnh không thay thế những kiểm soát này.**

## 7. Nhận ra và xử lý yêu cầu giả trong thực tế

### 7.1. Quy tắc cho người dùng

Nếu thông báo xuất hiện mà bạn **không chủ động đăng nhập hoặc không yêu cầu thao tác**:

1. **Không xác nhận hoặc nhập mã** chỉ để thông báo biến mất.
2. Chọn **Không phải tôi / Từ chối** trong ứng dụng xác thực tin cậy nếu có.
3. Dùng kênh chính thức để **báo cáo yêu cầu lạ**; không làm theo link/số điện thoại trong thông báo không đáng tin.
4. Kiểm tra tài khoản và các phiên đăng nhập từ ứng dụng/website thật.
5. Nếu thông báo lặp lại, báo đội an ninh/hỗ trợ; có thể cần đổi mật khẩu nếu nghi đã lộ, thu hồi phiên lạ và kiểm tra các authenticator đã liên kết.

**Không cần tự kết luận chắc chắn có người bị chiếm tài khoản chỉ vì một thông báo lạ.** Nó có thể do nhập nhầm username, phiên cũ hoặc thao tác không mong đợi. Nhưng **không được phê duyệt** khi chưa xác nhận mình thực sự bắt đầu yêu cầu.

### 7.2. Phân biệt Từ chối và Báo cáo

| Hành động | Mục tiêu | Điều kiện thiết kế |
|---|---|---|
| **Từ chối yêu cầu này** | Hủy một challenge đang chờ | Chỉ hủy đúng request; không được biến Deny thành Approve |
| **Không phải tôi / Báo cáo đáng ngờ** | Hủy và gửi tín hiệu an ninh | Có audit/giám sát; không bắt người dùng giải thích dài |
| **Hết hạn** | Kết thúc theo thời gian | Không tự cho phép sau timeout hoặc hủy |
| **Tôi đang đăng nhập, nhưng thiếu thông tin** | Cho người dùng kiểm tra lại và thử phương thức hợp lệ | Không hạ bảo mật hoặc cho phép bỏ MFA |
| **Chọn phương thức khác** | Dùng authenticator đã liên kết phù hợp | Không tự đăng ký yếu tố mới chỉ bằng mật khẩu |

Một lần Deny **không nên mặc định khóa vĩnh viễn tài khoản**, vì kẻ tấn công có thể lợi dụng để gây từ chối dịch vụ. Tuy nhiên, nhiều Deny, yêu cầu lạ hoặc dấu hiệu tài khoản bị chiếm cần kích hoạt chính sách an ninh và có thể yêu cầu step-up, giới hạn gửi push hoặc điều tra.

### 7.3. Phản ứng theo mức độ rủi ro

| Dấu hiệu | Hướng xử lý |
|---|---|
| Một yêu cầu không mong đợi | Từ chối; kiểm tra qua kênh chính thức |
| Hàng chục yêu cầu liên tiếp | Từ chối, báo cáo, hệ thống giới hạn push và điều tra mẫu MFA fatigue |
| Nhận thông báo thay **MFA/recovery** mà không tự thực hiện | Từ chối và ưu tiên điều tra việc chiếm phiên/tài khoản |
| Có thông báo đăng nhập lạ và lịch sử phiên đáng ngờ | Rà soát phiên/token, mật khẩu, authenticator, recovery |
| Vừa nhấn Approve nhầm | Báo sự cố ngay; xem xét thu hồi phiên/tokens và bảo vệ tài khoản |
| Giao dịch hiển thị số tiền/người nhận sai | Không xác nhận; hủy giao dịch và báo cáo sai khác |

Kết quả cuối cùng phụ thuộc khả năng của dịch vụ và chính sách nghiệp vụ. Không có một nút bấm duy nhất xử lý mọi sự cố.

## 8. Nhiều yêu cầu cùng lúc: tránh phê duyệt nhầm phiên

### 8.1. Ví dụ hai tab

~~~text
14:32  Trình duyệt A: đăng nhập Cổng nhân sự, request R1.
14:33  Trình duyệt B: đăng nhập Ứng dụng tài chính, request R2.
14:33  Điện thoại nhận hai thông báo MFA.

Yêu cầu:
  - Hiển thị từng service/action/time tương ứng.
  - Mỗi response gắn với request_id riêng.
  - Secret của R1 không được hoàn tất R2.
  - Deny R2 không được chuyển thành Approve R1.
  - Callback của R1 sau khi bị hủy không được khôi phục R1.
~~~

Chỉ hiển thị **“Có 2 yêu cầu đang chờ”** rồi cho bấm phê duyệt yêu cầu mới nhất có thể gây nhầm lẫn khi thứ tự thông báo đến khác thứ tự người dùng bắt đầu thao tác.

### 8.2. State machine tối thiểu

~~~mermaid
stateDiagram-v2
    [*] --> PENDING: Tạo request có ngữ cảnh
    PENDING --> COMPLETED: Bằng chứng hợp lệ cho đúng request
    PENDING --> DENIED: Người dùng từ chối
    PENDING --> EXPIRED: Hết hạn
    PENDING --> CANCELLED: Flow bị hủy/chuyển phương thức
    COMPLETED --> [*]
    DENIED --> [*]
    EXPIRED --> [*]
    CANCELLED --> [*]
~~~

Các trạng thái kết thúc là **terminal**. Không được cho callback đến muộn biến `DENIED` hoặc `EXPIRED` thành `COMPLETED`. Các cập nhật trạng thái cần thực thi nguyên tử khi có nhiều máy chủ.

### 8.3. Kênh thứ hai không thay thế xác minh phía server

Thông báo có thể hiển thị rất rõ ràng nhưng verifier vẫn phải kiểm tra:

- Account và authenticator đã liên kết.
- Định danh và trạng thái request.
- Kênh xác thực thiết bị OOB.
- Secret/challenge có đúng và chưa được dùng.
- Thời hạn và giới hạn thử sai.
- Mức AAL/phương thức bắt buộc cho hành động.
- Kết quả chỉ được cấp cho **đúng flow/session**.

Nếu thiết bị phụ cho phép “Approve tất cả”, hoặc server chỉ kiểm “có push approved gần đây” mà không ràng buộc request, ngữ cảnh hiển thị không sửa được lỗi logic đó.

## 9. Ngữ cảnh của giao dịch nhạy cảm phải chính xác hơn ngữ cảnh đăng nhập

Yêu cầu đăng nhập và yêu cầu xác nhận một khoản thanh toán **khác mức độ tác động**. Với giao dịch quan trọng, hiển thị “Bạn có xác nhận không?” là không đủ.

### 9.1. Ví dụ màn hình phê duyệt giao dịch

~~~text
XÁC NHẬN THAY ĐỔI NGƯỜI THỤ HƯỞNG

Tài khoản:       *** 1042
Thao tác:        Thêm người nhận tiền
Tên người nhận:  Công ty Ví dụ A
Tài khoản nhận:  **** **** 8821
Ngân hàng:       Ngân hàng Ví dụ
Thời điểm:       15:05, UTC+7

Hãy so sánh các trường này với giao dịch
bạn vừa tạo ở ứng dụng chính.

Nếu tên hoặc số tài khoản nhận KHÁC, hãy từ chối.

[ TIẾP TỤC XÁC NHẬN AN TOÀN ]
[ TỪ CHỐI VÀ BÁO CÁO ]
~~~

Các tên/số ở ví dụ đều là **dữ liệu giả**. Hiển thị các trường **giúp người dùng phát hiện nhầm hoặc tráo nội dung**, nhưng để phê duyệt giao dịch có độ tin cậy cao, server còn phải **gắn quyết định phê duyệt với bản giao dịch cụ thể**.

### 9.2. Ràng buộc với nội dung được thực thi

Đối với hành động cần transaction authorization:

1. Tạo bản ghi thao tác phía server với `operation_id` và **phiên bản/nội dung không thể thay đổi âm thầm**.
2. Hiển thị **những trường quyết định rủi ro**: người nhận, số tiền, quyền được cấp, thiết bị hoặc yếu tố MFA mới.
3. Nhận sự đồng ý bằng cơ chế phù hợp với mức bảo đảm yêu cầu; nếu cần chống tráo giao dịch, phải có **ràng buộc kỹ thuật** giữa bằng chứng và nội dung giao dịch.
4. Trước khi thực hiện, server đối chiếu bản giao dịch **chưa bị sửa** và authorization vẫn hợp lệ.
5. Nếu nội dung thay đổi, hủy phê duyệt cũ và yêu cầu đánh giá lại.
6. Chống hoàn tất hai lần khi người dùng hoặc mạng retry.

Theo OWASP Transaction Authorization Cheat Sheet, chỉ hiển thị mã hoặc cho phê duyệt mà không kiểm tra nội dung phía server có thể dẫn tới lỗi **TOCTOU** (thay đổi dữ liệu giữa lúc kiểm tra và lúc thực thi).

**Không coi mã OTP sáu chữ số của tài khoản là chữ ký mật mã cho số tiền/người nhận.** OTP nhập tay có thể bị relay và không tự ràng buộc với payload giao dịch.

### 9.3. Chỉ hiển thị đủ để phân biệt

Hiển thị toàn bộ số tài khoản/địa chỉ cá nhân có thể làm lộ dữ liệu trên thiết bị dùng chung. Ngược lại, chỉ ghi “Người thụ hưởng ***” không giúp phát hiện bị tráo.

Cần chọn **trường nhận biết** có ích, chẳng hạn tên người nhận và phần số tài khoản phân biệt được, che phần không cần thiết, cân nhắc xem chi tiết sau khi mở ứng dụng và **không gửi dữ liệu giao dịch nhạy cảm qua lock screen**.

## 10. Địa điểm, thiết bị và rủi ro: tín hiệu hỗ trợ, không phải phán quyết

### 10.1. Địa chỉ IP có thể cho biết điều gì?

Một dịch vụ có thể suy ra **vùng địa lý gần đúng** từ IP của lần yêu cầu. Nhưng:

- VPN/proxy có thể đặt IP ở quốc gia hoặc tỉnh khác.
- Mạng di động có thể thoát Internet tại vùng khác vị trí thực.
- Cơ sở dữ liệu định vị IP có thể lỗi thời.
- Kẻ tấn công có thể hoạt động từ cùng thành phố hoặc dùng proxy gần người dùng.

Vì vậy thông báo nên nói **“Vùng ước tính từ IP: …”**, không nói **“Bạn đang ở …”** như một sự thật được xác minh.

### 10.2. Tên thiết bị và browser có thể bị giả

Một user agent khai “Chrome trên macOS” không phải chứng nhận phần cứng. Nếu thiết bị có attestation/khóa quản lý đặc biệt, có thể có bằng chứng mạnh hơn, nhưng phải kiểm chứng theo giao thức tương ứng.

**Đừng dùng một biểu tượng thiết bị quen thuộc làm lý do duy nhất để người dùng bấm Approve.**

### 10.3. Mốc thời gian giúp phát hiện bất thường khi hiển thị rõ

Nên hiển thị giờ địa phương được ghi rõ múi giờ, và trạng thái “vừa yêu cầu” hoặc “đang chờ”. Tránh chỉ hiện chữ **“Hôm qua”** hoặc một đồng hồ đếm ngược không có mốc thời gian khi người dùng mở lại app sau nhiều phút.

Nếu có thông tin không chắc chắn, nêu **độ tin cậy giới hạn**. Một UI trung thực giúp người dùng tránh cả hai cực đoan: nghi ngờ quá mức một request hợp lệ hoặc tin tuyệt đối một request giả có địa điểm trông quen.

## 11. Khả năng tiếp cận: nhận diện yêu cầu mà không thêm gánh nặng không cần thiết

Ngữ cảnh rõ ràng không chỉ là có thêm chữ. Người dùng có thể dùng trình đọc màn hình, phóng to, điều khiển bằng bàn phím, có khó khăn vận động hoặc ghi nhớ, hoặc đang ở môi trường bị gián đoạn.

### 11.1. WCAG 2.2 và xác thực có thể tiếp cận

**WCAG 2.2 – tiêu chí 3.3.8 Accessible Authentication (Minimum), mức AA** nêu rằng một bước xác thực không nên buộc người dùng làm bài kiểm tra chức năng nhận thức như ghi nhớ, giải câu đố hoặc chép lại chuỗi ký tự, **trừ khi** có lựa chọn hoặc cơ chế hỗ trợ nằm trong các ngoại lệ của tiêu chí.

Điều này quan trọng khi hệ thống yêu cầu người dùng **chép một mã** giữa màn hình đăng nhập và ứng dụng xác thực.

**Cân bằng hai mục tiêu:**

- Nếu đang triển khai OOB theo NIST 800-63B-4, phải thỏa **cơ chế chuyển bí mật giữa hai kênh** và các điều kiện bảo mật liên quan.
- Nếu bước chuyển mã gây rào cản nhận thức/vận động, phải có **lựa chọn xác thực đủ an toàn nhưng dễ tiếp cận hơn**, ví dụ passkey/WebAuthn với phương án kích hoạt phù hợp, hoặc cơ chế hỗ trợ được đánh giá theo WCAG.
- **Không giải quyết bằng cách chuyển từ chuyển mã sang “so sánh rồi bấm Approve”** nếu vẫn tuyên bố tuân thủ OOB NIST; NIST 2025 không coi cách so sánh-approve đơn thuần là hợp lệ.
- **Không cấm dán mã và các cơ chế trợ giúp một cách tùy tiện** khi chúng được phép trong giao thức và không làm hỏng ranh giới an toàn; không bắt người dùng học thuộc mã để hoàn tất.
- Cần thử thực tế với người sử dụng công nghệ hỗ trợ, thay vì chỉ kiểm tra giao diện bằng mắt.

Cung cấp một phương thức yếu hơn không đủ AAL chỉ để “đạt accessibility” sẽ tạo bất bình đẳng về bảo mật. Mục tiêu là **tiếp cận được phương thức tương xứng**, không phải miễn kiểm soát.

### 11.2. Yêu cầu hiển thị và tương tác

| Nhu cầu | Thiết kế phù hợp | Thiết kế nên tránh |
|---|---|---|
| **Đọc bằng screen reader** | Tên hành động, dịch vụ, tài khoản và thông tin trạng thái có nhãn, thứ tự đọc rõ | Chỉ thông báo bằng biểu tượng/màu |
| **Người dùng thị lực hạn chế** | Cỡ chữ linh hoạt, độ tương phản và khả năng phóng to | Mã nhỏ, nút sát nhau, thông tin bị cắt |
| **Dùng bàn phím/thiết bị hỗ trợ** | Mọi thao tác chọn, nhập, từ chối và báo cáo có thể focus/điều khiển | Chỉ kéo/thả hoặc cử chỉ bí mật |
| **Khó ghi nhớ/chuyển mã** | Cung cấp passkey hoặc cơ chế hợp lệ ít gánh nặng hơn; hỗ trợ nhập mã | Bắt ghi nhớ số dài qua nhiều màn hình |
| **Khó vận động** | Mục tiêu chạm đủ lớn, không yêu cầu thao tác quá nhanh | Nút nhỏ, yêu cầu vuốt chính xác |
| **Không nghe được âm báo** | Có văn bản/trạng thái rõ; không chỉ rung/chuông | Chỉ gửi tín hiệu âm thanh |
| **Nhiều request đồng thời** | Mỗi request có tên, thời điểm, trạng thái riêng | Chỉ đọc “Yêu cầu 1, yêu cầu 2” |
| **Thời gian nhập có hạn** | Thông báo sớm, hiển thị hạn, đường bắt đầu lại phù hợp | Đếm ngược gấp gáp rồi tự Approve hoặc bỏ MFA |

### 11.3. Không tạo áp lực thời gian mang tính thao túng

Thời hạn challenge là một kiểm soát bảo mật cần thiết, nhưng **đếm ngược đỏ rực, rung liên tục, lời nhắc “Nhanh lên kẻo mất tài khoản!”** có thể khiến người dùng bấm thiếu suy xét.

Thiết kế nên:

- Hiển thị thời hạn nhưng tránh thông báo giật gân.
- Có khả năng bắt đầu lại một request hợp lệ nếu mã hết hạn; **không kéo dài mã cũ vô hạn**.
- Giới hạn thông báo lặp để chống fatigue.
- Không tự chọn Approve khi timeout.
- Đưa ra phương thức đủ bảo đảm thay thế nếu người dùng không thể thao tác đúng thời hạn.

### 11.4. Ngôn ngữ và bản địa hóa

Ngữ cảnh phải dùng **ngôn ngữ dễ hiểu**; tránh chỉ ghi `AAL2`, `challenge_id`, `OIDC` hoặc “Token binding failed”.

- “Đăng nhập mới vào Cổng nhân sự” dễ hiểu hơn “Second-factor request”.
- “Bạn không tự yêu cầu? Chọn Không phải tôi” dễ hiểu hơn “Abort authentication flow”.
- Hiển thị giờ/múi giờ nhất quán.
- Số tiền dùng **đơn vị tiền tệ** rõ; dấu phân tách hàng nghìn phù hợp nhưng không mơ hồ.
- Các thông điệp an ninh phải giữ ý nghĩa khi dịch; không dùng những từ có thể hiểu là **bắt buộc phê duyệt**.

## 12. Không tạo ngữ cảnh giả hoặc tiết lộ ngữ cảnh cho bên không có quyền

### 12.1. Phòng chống giả mạo nội dung request

Một RP không nên được phép gửi trực tiếp chuỗi tùy ý “**Đăng nhập vào tài khoản của bạn**” trong khi request thực tế là “**Thêm khóa mới**”. Phía verifier/IdP cần có **loại thao tác được định nghĩa rõ**, tên RP đã đăng ký và ánh xạ nội dung được kiểm soát.

Với hệ thống nhiều tenant, cần dùng **định danh tenant đã được quản lý**. Không tin tên ứng dụng/nhãn email tự điền bởi bên khởi tạo request.

### 12.2. Ngữ cảnh không được tạo điều kiện liệt kê tài khoản

Nếu kẻ biết địa chỉ email có thể gửi vô hạn thông báo push và xem chính xác người đó dùng ứng dụng gì, thiết bị nào, địa điểm nào, hệ thống đã tạo một kênh lộ dữ liệu.

Bảo vệ:

- Hạn chế gửi push và số flow đồng thời.
- Không trả các thông báo làm lộ tài khoản tồn tại cho người chưa xác thực.
- Chỉ hiển thị thông tin nhạy cảm trong **authenticator đã liên kết** và sau khi mở thiết bị/ứng dụng phù hợp.
- Giới hạn dữ liệu hiển thị tại RP khi bên yêu cầu chưa chứng minh quyền.
- Không ghi mã OTP, seed, private key hoặc thông tin cá nhân dư thừa vào log/ticket.

### 12.3. Phân biệt hiển thị ngữ cảnh và ràng buộc kỹ thuật

**UI hiển thị ngữ cảnh** nói người dùng **nên nhận ra điều gì**. **Protocol binding** nói verifier có thể **kiểm chứng điều gì mà không cần tin vào giao diện**.

Một thiết kế an toàn cần cả hai khi phù hợp:

- User thấy rõ đúng request và có thể từ chối.
- Server xác minh đúng authenticator, challenge, flow, thời hạn và mức bảo đảm.
- Với passkey/WebAuthn, kiểm tra origin/RP ID, challenge, chữ ký, UP/UV theo policy.
- Với giao dịch, bind decision với đúng operation/version và kiểm tra lại tại thời điểm thực thi.

**Không đưa lời hứa “chống phishing” chỉ vì thông báo có IP, logo, số đối chiếu hoặc bản đồ.**

## 13. Checklist chính sách triển khai

### 13.1. Từ phía sản phẩm và UX

- [ ] Mọi yêu cầu nhạy cảm có **động từ hành động** rõ ràng: đăng nhập, thêm MFA, đổi số, cấp quyền, giao dịch.
- [ ] Tên dịch vụ và tài khoản đến từ nguồn đã quản lý, không tùy ý từ người yêu cầu.
- [ ] Có thời điểm, trạng thái hiện hành và thông tin máy/vị trí **được gắn nhãn độ tin cậy**.
- [ ] Không chỉ có hai nút Approve/Deny mơ hồ; có cơ chế tham gia xác thực phù hợp chuẩn.
- [ ] Nút **Không phải tôi** dễ tìm, hoạt động được bằng công nghệ hỗ trợ.
- [ ] Người dùng hiểu mình đã từ chối **đúng yêu cầu nào**; không lẫn hai request.
- [ ] Màn hình khóa không lộ dữ liệu nhạy cảm.
- [ ] Có cách kiểm tra lại hoặc chọn authenticator đã liên kết khác mà không hạ mức bảo đảm.
- [ ] Copy rõ, ngôn ngữ phù hợp, không tạo áp lực thời gian.
- [ ] Người dùng không smartphone, có khuyết tật hoặc không thể chuyển mã vẫn có lựa chọn đủ an toàn.

### 13.2. Từ phía kỹ thuật và an ninh

- [ ] Request có định danh và **trạng thái phía server**; response gắn đúng account/flow/authenticator.
- [ ] Thiết bị OOB sử dụng kênh và cơ chế xác thực theo chuẩn áp dụng.
- [ ] Nếu áp dụng NIST OOB, cơ chế là **chuyển bí mật giữa hai kênh**, không chỉ so sánh rồi Approve.
- [ ] Bí mật có hạn, single-use, chống đoán thử; resend không reset số lần sai.
- [ ] Có giới hạn push, phát hiện mẫu fatigue và hành vi bất thường.
- [ ] Mỗi request chỉ có một quyết định thành công; callback đến trễ không hồi sinh flow.
- [ ] Thông tin ngữ cảnh được tạo từ dữ liệu có nguồn tin cậy; IP/thiết bị không dùng như chứng nhận.
- [ ] Phương thức phải đáp ứng AAL/phishing resistance của **hành động cụ thể**.
- [ ] Step-up cho hành động nhạy cảm phải giữ đúng operation và bản dữ liệu được phê duyệt.
- [ ] Có giám sát Deny/Report, đường phản ứng sự cố, bảo vệ session/token khi nghi bị chiếm.
- [ ] Có đo lường accessibility, false rejects, thời gian hoàn tất và độ nhầm request.
- [ ] Có đánh giá quyền riêng tư, retention và không log secret/thông tin dư thừa.

### 13.3. Bộ chỉ số vận hành

| Chỉ số | Ý nghĩa cần xem |
|---|---|
| **Unexpected request reports** | Tần suất yêu cầu bị người dùng báo là không tự khởi tạo |
| **Push bursts** | Nhiều request dồn dập theo tài khoản/thiết bị/thời gian |
| **False approvals** | Người dùng xác nhận nhầm trong kiểm thử có kiểm soát |
| **Cross-request confusion** | Nhầm lẫn khi có hai request và mã đồng thời |
| **Completion / abandonment** | Tỷ lệ hoàn tất và bỏ dở theo từng phương thức |
| **Accessibility success** | Người dùng screen reader, keyboard, giảm thị lực, không smartphone có dùng được không |
| **Latency** | Thời gian từ bắt đầu request tới nhận thông báo/hoàn tất |
| **Deny/Report handling** | Từ chối thực sự chặn đúng challenge và sự kiện báo cáo đi tới nơi |
| **Context mismatch cases** | Có bao nhiêu sai khác giữa hành động RP và thông tin trên thiết bị |
| **Session incidents after approval** | Những phiên được phát hành từ yêu cầu bất thường có bị phát hiện/thu hồi kịp không |

Không dùng tỷ lệ **Approve cao** làm chỉ số thành công duy nhất. Nó có thể tăng vì UI khiến người dùng bấm nhanh mà không kiểm tra.

## 14. Ma trận kiểm thử: đúng ngữ cảnh, đúng request, đúng cách dùng

Tất cả ca kiểm thử phải dùng **tài khoản và thiết bị thử được ủy quyền**, không gây push bombing thật đến người dùng hoặc tạo luồng phishing ngoài môi trường mô phỏng.

| ID | Trường hợp thử | Kết quả mong đợi |
|---|---|---|
| T01 | Người dùng chủ động đăng nhập và nhận đúng request | Hiển thị chính xác service/account/action/time; có đường hoàn tất hợp lệ |
| T02 | Push tới khi người dùng không hề đăng nhập | Có lựa chọn **Không phải tôi**, không auto-approve |
| T03 | Cùng tài khoản nhận nhiều push trong thời gian ngắn | Throttling/cảnh báo chống fatigue theo chính sách |
| T04 | UI chỉ có “Approve/Deny”, thiếu action | Bị đánh giá là **thiết kế thiếu ngữ cảnh**, không được tuyên bố OOB NIST chỉ dựa vào Approve |
| T05 | Hai số được hiển thị để so sánh rồi bấm Approve | Không coi là tuân thủ hình thức OOB NIST 2025 |
| T06 | Mã ở kênh chính được nhập vào authenticator OOB đã liên kết | Chỉ request đúng mã, còn hạn, chưa dùng được chấp nhận |
| T07 | Mã từ kênh phụ được nhập vào kênh chính | Đúng binding và điều kiện OOB được kiểm tra |
| T08 | Mã đúng nhưng dùng lại sau khi được chấp nhận | Từ chối replay |
| T09 | Phát mã mới sau khi thử sai | Không reset budget lỗi theo tài khoản |
| T10 | Request hết hạn, người dùng nhấn xác nhận | Không hoàn tất; có hướng bắt đầu lại phù hợp |
| T11 | Request bị từ chối, callback thành công tới muộn | Không hồi sinh request đã đóng |
| T12 | Hai flow R1/R2 cùng tồn tại, dùng response của R1 cho R2 | Không thể hoàn tất R2 |
| T13 | Deny R2 trong khi R1 đang chờ | Chỉ R2 bị hủy; R1 xử lý theo chính sách |
| T14 | UI hiển thị “Thêm khóa bảo mật” nhưng server record là “Đăng nhập” | Bị phát hiện mismatch, không phê duyệt sai hành động |
| T15 | Device string do client tự khai “MacBook của tôi” | Không được coi là bằng chứng thiết bị đáng tin |
| T16 | IP qua VPN hiển thị thành thành phố khác | Ghi “ước tính từ IP”, không khẳng định vị trí chính xác |
| T17 | Push xuất hiện trên màn hình khóa | Không hiển thị OTP/định danh/giao dịch nhạy cảm ngoài chính sách |
| T18 | Có tên dịch vụ/biểu tượng giả mạo từ RP chưa đăng ký | Tên hiển thị bị chặn hoặc chỉ từ registry tin cậy |
| T19 | User chọn “Không phải tôi” | Từ chối đúng request, có khả năng báo cáo mà không cần giải thích dài |
| T20 | Một kẻ cố gửi nhiều yêu cầu chỉ để gây Deny | Hệ thống chống DoS và không khóa vĩnh viễn người thật chỉ vì một Deny |
| T21 | Yêu cầu thay số MFA nhưng copy chỉ ghi “Đăng nhập” | Không đạt; phải nêu hành động nhạy cảm |
| T22 | Giao dịch thay đổi số tiền/người thụ hưởng sau khi user xác nhận | Phê duyệt cũ không cho thực thi payload mới |
| T23 | Người dùng screen reader đọc ngữ cảnh | Nhãn, thứ tự đọc và trạng thái dễ nhận biết, nút từ chối có thể focus |
| T24 | Người dùng chỉ thao tác bằng bàn phím | Hoàn tất, từ chối và báo cáo đều thực hiện được |
| T25 | Người dùng không thể ghi nhớ/chép mã | Có lựa chọn phương thức đủ bảo đảm và tiếp cận được, đáp ứng WCAG áp dụng |
| T26 | Người dùng phóng to giao diện | Mã, hành động và nút không bị che/cắt gây nhầm |
| T27 | Người dùng bị mất kết nối khi chuyển phương thức | Không tự chuyển về password-only hoặc duyệt một yêu cầu đã hủy |
| T28 | API nhận callback giả hoặc replay request ID | Chặn ở server; UI đẹp không thay thế xác minh |
| T29 | Phê duyệt yêu cầu của thiết bị khác khi user đang thao tác | Có ngữ cảnh phân biệt và ràng buộc flow kỹ thuật; không tự chấp nhận sai request |
| T30 | Rà soát log, telemetry và ticket | Không thấy OTP, seed, token, mẫu sinh trắc hoặc dữ liệu nhạy cảm dư thừa |

### 14.1. Kiểm thử khả dụng không được đánh tráo thành kiểm thử an ninh

Một người dùng có thể hoàn tất quy trình nhanh nhưng vẫn **bấm nhầm yêu cầu giả**. Đo cả:

- **Hiểu đúng:** người dùng có nhận ra request không tự bắt đầu không?
- **Từ chối được:** có thể hủy và báo cáo không cần nhập mã hoặc gọi hỗ trợ không?
- **Độ chính xác:** khi hai request, user chọn đúng request không?
- **Tiếp cận:** có thể làm bằng screen reader/bàn phím mà không nhớ mã quá khả năng không?
- **Kỹ thuật:** verifier thật sự từ chối callback, mã sai request, đã dùng, hết hạn không?

### 14.2. Ba tình huống đồng thời quan trọng

~~~text
R1 — Push fatigue:
  Nhiều request tới cùng thiết bị trong vài giây.
  Mong đợi: giới hạn yêu cầu, giao diện không auto-approve,
             có đường báo cáo và người dùng không bị ép bấm.

R2 — Hai request khác hành động:
  R1 = đăng nhập.
  R2 = thêm authenticator mới.
  Mong đợi: giao diện nêu đúng hành động, bằng chứng và
             quyết định chỉ áp cho đúng request.

R3 — Từ chối so với callback đến trễ:
  User từ chối R1, nhưng mạng gửi một callback xác nhận cũ.
  Mong đợi: R1 vẫn DENIED, không chuyển thành COMPLETED.
~~~

## 15. Tình huống thực hành: người học cần quyết định thế nào?

### Tình huống A — Thông báo push trong lúc đang ngủ

Người dùng thức dậy thấy nhiều thông báo “Phê duyệt đăng nhập” từ nửa đêm. Họ không đăng nhập.

**Cách xử lý:** không phê duyệt; vào ứng dụng xác thực đáng tin để từ chối/báo cáo yêu cầu lạ; kiểm tra các phiên và thông báo bảo mật tại dịch vụ chính thức. Nếu dấu hiệu tiếp diễn, liên hệ bộ phận an ninh và bảo vệ mật khẩu/phiên theo đánh giá rủi ro.

**Bài học:** không thể đặt an toàn chỉ trên việc người dùng luôn tỉnh táo; dịch vụ phải giới hạn push và phát hiện fatigue.

### Tình huống B — Địa điểm hiển thị sai

Một người ở Thành phố Hồ Chí Minh đang dùng VPN của công ty; thông báo MFA ghi “Hà Nội — ước tính từ IP”. Tên dịch vụ, hành động và yêu cầu number matching đều khớp.

**Cách xử lý:** không kết luận gian lận hoặc hợp lệ chỉ từ IP. Kiểm tra **có tự khởi tạo request không**, đang ở domain/ứng dụng chính thức không, và mã có được chuyển trong đúng luồng không. Địa điểm là tín hiệu phụ, không có quyền thay kiểm tra mật mã.

### Tình huống C — Chuyển từ đăng nhập sang thêm khóa mới

Người dùng chỉ muốn đăng nhập cổng quản lý, nhưng thông báo xác thực nói “Thêm khóa bảo mật mới”.

**Cách xử lý:** từ chối và báo cáo, vì hành động hiển thị không khớp điều mình chủ động yêu cầu. Kiểm tra phiên và thông tin bảo mật; hệ thống phải bảo vệ việc binding authenticator như một hành động riêng có yêu cầu xác thực tương ứng.

### Tình huống D — Người dùng không thể chép mã số

Một người dùng trình đọc màn hình khó chuyển mã giữa laptop và điện thoại trước khi hết hạn. Nhân viên hỗ trợ đề xuất “cho họ dùng Approve đơn giản, bỏ bước mã”.

**Cách xử lý:** không tự hạ giao thức OOB đang áp dụng. Cung cấp phương thức **đủ bảo đảm và dễ tiếp cận**, như passkey/WebAuthn có UV phù hợp, hoặc một cơ chế hỗ trợ được đánh giá theo WCAG và chuẩn xác thực. Thử nghiệm với công nghệ hỗ trợ thực tế.

### Tình huống E — Màn hình giao dịch chỉ ghi “Xác nhận”

Người dùng đang thêm người nhận tiền A, nhưng một yêu cầu khác sửa người nhận thành B. Thông báo MFA không hiện người nhận nên user bấm chấp thuận.

**Cách xử lý:** cần hiển thị rõ nội dung quyết định và **ràng buộc phê duyệt với bản giao dịch**. Nếu người nhận thay đổi, phê duyệt cũ hết giá trị; server kiểm lại trước khi thực thi.

### Bài tập thiết kế

Hãy giả định một dịch vụ có đăng nhập bằng mật khẩu + OOB app, hỗ trợ passkey và cho người dùng đổi số điện thoại, thêm khóa bảo mật và phê duyệt giao dịch. Thiết kế lại màn hình xác thực với yêu cầu:

1. Tạo **mẫu hiển thị ngữ cảnh** chung và các trường khác nhau theo hành động.
2. Phân biệt dữ liệu tin cậy từ server với **IP/device metadata ước tính**.
3. Đề xuất màn hình khóa riêng tư và màn hình chi tiết sau khi mở authenticator.
4. Vẽ luồng **chuyển mã giữa hai kênh OOB** đáp ứng NIST, không chỉ so sánh rồi Approve.
5. Bổ sung nút **Không phải tôi** và mô tả tác động đối với challenge.
6. Thiết kế thông báo khi cùng tài khoản có hai yêu cầu đồng thời.
7. Nêu cách buộc callback và quyết định của verifier gắn đúng request.
8. Xác định những giao dịch cần hiển thị payload và ràng buộc với operation/version.
9. Đưa ra đường đăng nhập khác dành cho người không thể chuyển mã, **không** giảm AAL yêu cầu.
10. Viết test cho push bombing, request đến trễ, request giả, địa điểm sai và screen reader.
11. Đề xuất chính sách giám sát Deny/Report và phản ứng khi có dấu hiệu tài khoản bị chiếm.
12. Nêu chính xác giới hạn của UI ngữ cảnh trước phishing relay và lý do cần WebAuthn khi chính sách yêu cầu phishing resistance.

**Tiêu chí đạt:** người học tạo được giao diện giúp người dùng nhận ra “không phải yêu cầu tôi bắt đầu” và “không phải hành động tôi muốn”, đồng thời chứng minh hệ thống **không phê duyệt sai flow, không dùng lại challenge, không bỏ qua chính sách**, không lộ dữ liệu và có phương thức tiếp cận được.

## 16. Tổng kết và tài liệu tham khảo

Người dùng chỉ có thể **từ chối đúng** một yêu cầu đáng ngờ khi họ hiểu **yêu cầu đó thực sự làm gì**. Vì thế màn hình MFA nên nêu hành động, dịch vụ, tài khoản, thời điểm, các tín hiệu thiết bị/địa điểm có giới hạn, và cách từ chối hoặc báo cáo dễ tìm.

Nhưng **hiển thị ngữ cảnh không phải bằng chứng mật mã**. Một app có giao diện đẹp vẫn có thể sai nếu callback không gắn request, mã được dùng lại hoặc một kẻ gian relay tương tác thời gian thực. Khi áp dụng NIST SP 800-63B-4 cho OOB, phải bảo đảm **chuyển bí mật giữa các kênh**, thay vì chỉ so sánh mã rồi Approve; khi cần chống phishing ở lớp giao thức, cân nhắc **WebAuthn/FIDO2** với kiểm tra origin/RP ID, chữ ký và UV đúng chính sách.

**Nguồn chính thức và hướng dẫn chuyên môn:**

- [NIST SP 800-63B-4 — Authenticator and Verifier Requirements](https://pages.nist.gov/800-63-4/sp800-63b/authenticators/): OOB secret transfer, giới hạn push, single-use, thời hạn và chống phishing.
- [NIST SP 800-63B-4 — Authentication Assurance Levels](https://pages.nist.gov/800-63-4/sp800-63b/aal/): AAL1–AAL3 và lựa chọn xác thực chống phishing.
- [OWASP — Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html): MFA fatigue, challenge-response push, số lần yêu cầu và thao tác thay yếu tố.
- [OWASP — Transaction Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Transaction_Authorization_Cheat_Sheet.html): phê duyệt dữ liệu giao dịch, chính sách phía server và tránh TOCTOU.
- [W3C — Web Content Accessibility Guidelines (WCAG) 2.2](https://www.w3.org/TR/WCAG22/): đặc biệt tiêu chí 3.3.8 Accessible Authentication (Minimum), cùng yêu cầu bàn phím, tương phản và trạng thái.
- [W3C — Understanding Accessible Authentication (Minimum)](https://www.w3.org/WAI/WCAG22/Understanding/accessible-authentication-minimum): cách hỗ trợ người dùng có khó khăn nhận thức khi xác thực.
- [FIDO Alliance — Passkeys](https://fidoalliance.org/passkeys/): lựa chọn khóa công khai, xác minh cục bộ và ràng buộc dịch vụ khi triển khai đúng.

