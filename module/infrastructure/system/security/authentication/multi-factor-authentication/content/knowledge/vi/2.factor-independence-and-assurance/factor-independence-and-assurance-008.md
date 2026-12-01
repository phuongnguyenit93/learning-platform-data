# Địa chỉ IP, vị trí và mức tin cậy thiết bị là tín hiệu rủi ro, không phải yếu tố

Một người đăng nhập từ địa chỉ IP quen thuộc, đúng thành phố thường sinh sống và một máy tính từng sử dụng nhiều lần có vẻ ít đáng ngờ hơn một lượt đăng nhập từ mạng xa lạ. Tuy nhiên, **ít đáng ngờ không đồng nghĩa với đã được xác thực bằng một yếu tố mới**. Địa chỉ IP, vị trí và tình trạng thiết bị chủ yếu giúp hệ thống **ước lượng rủi ro của ngữ cảnh truy cập**; tự chúng không chứng minh người dùng **biết bí mật**, **kiểm soát authenticator** hay **có đặc điểm sinh trắc học đã được xác minh**.

Sự phân biệt này rất quan trọng trong thiết kế xác thực đa yếu tố (MFA). Nếu một dịch vụ quảng cáo “mật khẩu + IP công ty” là hai yếu tố, hệ thống có thể đánh giá quá cao mức bảo vệ. Ngược lại, nếu hệ thống yêu cầu xác thực mạnh hơn mỗi khi vị trí IP thay đổi, người dùng hợp lệ có thể bị chặn liên tục khi đi công tác, dùng VPN hoặc mạng di động.

Bài thuộc chương **Tính độc lập và mức bảo đảm xác thực** trong module **SECURITY_AUTHENTICATION_MULTI_FACTOR_AUTHENTICATION**, với mục tiêu **hiểu bản chất xác thực đa yếu tố và các yếu tố liên quan**. Kiến thức trình bày ở mức **an toàn thông tin tổng quát**, không gắn với một ngôn ngữ lập trình, framework hay sản phẩm cụ thể.

Sau bài này, bạn sẽ có thể:

1. Giải thích vì sao IP, địa lý, thiết bị quen thuộc và device posture là **tín hiệu rủi ro**, không mặc nhiên là yếu tố MFA.
2. Phân biệt **độ tin cậy của ngữ cảnh** với **mức bảo đảm của phương thức xác thực**.
3. Đánh giá nguồn gốc, độ chính xác, khả năng giả mạo và sự phụ thuộc của từng tín hiệu.
4. Thiết kế luồng **xác thực thích ứng (adaptive/risk-based authentication)** sử dụng tín hiệu để yêu cầu bước bảo vệ phù hợp, không làm yếu chính sách MFA tối thiểu.
5. Nhận biết trường hợp **bằng chứng mật mã gắn với thiết bị** có thể tạo yếu tố sở hữu thực sự, khác với cookie “remember this device”.
6. Đề xuất chính sách chống phishing, bảo vệ quyền riêng tư, giảm false positive và kiểm chứng hệ thống qua các tình huống thực tế.

## 1. Nhắc lại tiêu chí của một yếu tố xác thực

MFA kết hợp ít nhất hai **nhóm bằng chứng xác thực khác nhau**. Ba nhóm thường dùng:

| Yếu tố | Câu hỏi được chứng minh | Ví dụ |
| --- | --- | --- |
| **Kiến thức** (*something you know*) | Người yêu cầu truy cập biết bí mật nào? | Mật khẩu, passphrase, PIN |
| **Sở hữu** (*something you have*) | Người yêu cầu truy cập kiểm soát authenticator hoặc khóa nào đã đăng ký? | Khóa bảo mật FIDO, smart card, ứng dụng OTP được ràng buộc với tài khoản |
| **Sinh trắc học/đặc điểm vốn có** (*something you are*) | Một đặc điểm của người dùng có được xác minh phù hợp không? | Vân tay, khuôn mặt, mống mắt với cơ chế đối chiếu thích hợp |

Để tính là yếu tố, cần có **bằng chứng được kiểm tra trong nghi thức xác thực**, liên kết với danh tính hoặc authenticator đã đăng ký. Một hệ thống ghi nhận rằng người dùng đang ở thành phố quen thuộc không tự chứng minh họ là chủ tài khoản: nhiều người có thể ở thành phố đó, và kẻ tấn công có thể tạo lưu lượng đến từ cùng địa điểm.

### Ba câu hỏi khác nhau

- **Xác thực:** Người truy cập có chứng minh được quyền kiểm soát danh tính hay không?
- **Đánh giá rủi ro:** Lượt truy cập này có dấu hiệu bất thường hoặc nguy hiểm không?
- **Phân quyền:** Sau khi xác thực, danh tính được phép thực hiện hành động nào?

Ví dụ: người dùng đã chứng minh mật khẩu và khóa FIDO (xác thực), nhưng hệ thống phát hiện thiết bị đang bị quản lý đánh dấu không tuân thủ (rủi ro thiết bị), nên không cho phép mở tài liệu nhạy cảm (phân quyền có điều kiện). **Quyết định từ chối có thể hợp lý mà không hề biến device compliance thành yếu tố xác thực.**

## 2. Tín hiệu rủi ro là gì?

**Tín hiệu rủi ro (risk signal)** là dữ liệu quan sát về tài khoản, thiết bị, mạng, vị trí, thời gian hoặc hành vi, giúp hệ thống đánh giá khả năng một lần truy cập là bất thường hoặc có nguy cơ gian lận.

Một tín hiệu có thể trả lời:

- Kết nối đến từ mạng thường gặp hay mạng mới?
- Địa chỉ IP từng liên quan tới tấn công hoặc lưu lượng tự động không?
- Vị trí suy đoán có mâu thuẫn mạnh với lịch sử sử dụng gần đây không?
- Thiết bị đã được doanh nghiệp quản lý, mã hóa và cập nhật theo chính sách chưa?
- Trình duyệt/thiết bị có vừa thay đổi dấu hiệu nhận diện không?
- Có quá nhiều lần nhập sai, gửi OTP bất thường hoặc cố đăng ký authenticator mới không?

Những tín hiệu này giúp **quyết định cần làm gì tiếp theo**: cho phép tiếp tục xác thực, yêu cầu phương thức mạnh hơn, trì hoãn, giới hạn chức năng, xác minh lại hoặc chuyển sang rà soát thủ công.

Tín hiệu rủi ro **không tự sinh ra một yếu tố xác thực mới**. Một kết nối ít rủi ro vẫn phải đáp ứng yêu cầu xác thực tối thiểu của tài khoản và hành động.

### Bảng phân biệt cơ bản

| Quan sát hoặc bằng chứng | Phân loại chính | Có tự tạo yếu tố MFA? |
| --- | --- | --- |
| IP thuộc văn phòng công ty | Ngữ cảnh mạng | **Không** |
| IP không xuất hiện trong lịch sử | Ngữ cảnh mạng | **Không** |
| Vị trí suy ra từ IP là Hà Nội | Ước lượng địa lý | **Không** |
| GPS báo người dùng đang ở Hà Nội | Tín hiệu vị trí, tùy nguồn gốc và độ tin cậy | **Không** |
| Trình duyệt có cookie “thiết bị đã nhớ” | Tín hiệu nhận biết trình duyệt/phiên | **Không mặc nhiên** |
| Máy đạt chính sách MDM và có EDR | Device posture/trust | **Không** |
| Người dùng nhập đúng mật khẩu | Bằng chứng kiến thức | **Có**, nhóm kiến thức |
| Khóa FIDO ký challenge đúng origin bằng khóa đã đăng ký | Bằng chứng kiểm soát khóa/authenticator | **Có**, có thể là nhóm sở hữu |
| Người dùng xác minh PIN cục bộ để sử dụng khóa FIDO | User verification cục bộ | Có thể kết hợp kiến thức với sở hữu theo thiết kế |
| Dùng vân tay để mở authenticator và ký challenge | User verification và bằng chứng mật mã | Có thể đáp ứng nhiều yếu tố theo giao thức/chính sách |

Từ “không” trong bảng nghĩa là **không được đếm làm yếu tố MFA chỉ vì có thông tin đó**; không có nghĩa tín hiệu vô dụng.

## 3. Địa chỉ IP cho biết điều gì và không cho biết điều gì?

**Địa chỉ IP** là địa chỉ mạng quan sát được tại một điểm giao tiếp. Khi dịch vụ nhận yêu cầu, IP nguồn có thể giúp xác định nơi lưu lượng được định tuyến tới dịch vụ, loại mạng và một số đặc điểm về hạ tầng gửi yêu cầu.

Nhưng một IP không định danh chắc chắn một người.

### Vì sao IP không phải bằng chứng sở hữu?

Một người có thể truy cập từ:

- **Mạng NAT của công ty:** hàng trăm nhân viên dùng chung một địa chỉ IP công cộng.
- **Wi-Fi công cộng:** nhiều người không quen nhau cùng xuất hiện dưới một IP.
- **Mạng di động có carrier-grade NAT:** người dùng chia sẻ IP và có thể đổi IP khi kết nối thay đổi.
- **VPN hoặc proxy:** IP mà dịch vụ thấy là điểm thoát trung gian, không nhất thiết là nơi thực của người dùng.
- **Mạng gia đình:** nhiều thiết bị và thành viên dùng chung IP.
- **Địa chỉ IPv6 thay đổi:** thiết bị có thể đổi địa chỉ theo chính sách privacy/temporary addresses.

IP có thể **thay đổi dù cùng một người và thiết bị**, hoặc **giữ nguyên dù người truy cập khác nhau**. Một người ở trong văn phòng cũng có thể là khách, nhân viên đã nghỉ việc hoặc kẻ tấn công đang điều khiển một máy trong mạng đó.

Vì vậy:

- **IP quen thuộc** không chứng minh người dùng kiểm soát một authenticator đã đăng ký.
- **IP lạ** không chứng minh người dùng là kẻ tấn công.
- **IP nằm trong allowlist** là một biện pháp kiểm soát đường vào mạng, **không phải yếu tố sở hữu**.
- **Đăng nhập bằng mật khẩu từ IP công ty** vẫn chỉ chứng minh yếu tố kiến thức, nếu không có xác thực độc lập khác.

### Dùng IP có giá trị ở đâu?

- Phát hiện tần suất đăng nhập thất bại hoặc tạo tài khoản bất thường.
- Áp dụng giới hạn truy cập mạng theo chính sách hạ tầng.
- Ước lượng khu vực hoặc nhà cung cấp mạng.
- So sánh hành vi gần đây: lần đầu từ mạng chưa từng quan sát.
- Kết hợp tín hiệu danh tiếng IP từ nguồn được kiểm định.
- Phát hiện lưu lượng từ mạng ẩn danh hoặc điểm thoát có mức rủi ro cao, với độ không chắc chắn được ghi nhận.

**Chỉ dùng IP để cho phép hoặc chặn tất cả đăng nhập** thường tạo false positive và có thể bị né tránh qua VPN, proxy hoặc máy đã bị chiếm trong mạng tin cậy. Nếu có giới hạn mạng nghiêm ngặt vì yêu cầu nghiệp vụ, vẫn phải tách nó khỏi **đánh giá số lượng yếu tố MFA**.

## 4. IP quan sát được có thể bị hiểu sai nếu hạ tầng mạng không được kiểm soát

Một hệ thống có CDN, reverse proxy hoặc load balancer có thể nhận được **IP của proxy** thay vì IP đầu cuối. Một số hệ thống dùng header như **X-Forwarded-For** để truyền chuỗi địa chỉ qua các proxy.

Nguy cơ xuất hiện khi ứng dụng tin **bất kỳ giá trị IP do client tự gửi** là địa chỉ gốc:

- Header có thể do người gửi yêu cầu cung cấp hoặc sửa.
- Chuỗi nhiều proxy có thể có các IP chưa được xác minh.
- Một proxy mới thêm vào hạ tầng có thể thay đổi cách xác định IP.
- Lưu lượng qua VPN/NAT vẫn che giấu sự liên kết chính xác giữa IP và người dùng.

**Nguyên tắc phòng thủ:** chỉ chấp nhận địa chỉ chuyển tiếp từ **những proxy đã được tin cậy và cấu hình xác thực đường đi**, sau đó diễn giải chuỗi theo chính sách mạng cụ thể. Không lấy bừa “IP đầu tiên trong header” làm danh tính người dùng.

### IP trên một hệ thống an toàn vẫn chỉ là ngữ cảnh

Ngay cả khi IP được lấy đúng từ lớp mạng, nó vẫn là **địa chỉ kết nối**, không trở thành mật khẩu, khóa riêng hay sinh trắc học. Việc xác thực nguồn dữ liệu làm **tín hiệu đáng tin hơn**, chứ không đổi **loại bằng chứng**.

Điều này đúng với cả IP nội bộ, IP của VPN doanh nghiệp, IP đã được cấp cố định và danh sách địa chỉ mạng riêng.

## 5. Vị trí địa lý: ước lượng khác với xác minh danh tính

“Vị trí” có thể đến từ nhiều nguồn, với ý nghĩa và mức chính xác khác nhau:

| Nguồn vị trí | Điều quan sát được | Giới hạn |
| --- | --- | --- |
| **GeoIP** | Ước lượng quốc gia/vùng/thành phố từ IP | Sai lệch theo ISP, VPN, proxy, database, roaming |
| **GPS/GNSS trên thiết bị** | Tọa độ thiết bị báo về | Có thể thiếu permission, sai số, bị giả mạo trên thiết bị xâm nhập |
| **Wi-Fi/Bluetooth/cellular positioning** | Ước lượng theo tín hiệu môi trường | Phụ thuộc dữ liệu, hạ tầng và điều kiện thu nhận |
| **Vị trí đã khai báo trong hồ sơ** | Người dùng tự nhập nơi ở/làm việc | Không chứng minh đang ở đó |
| **Vị trí nơi đăng nhập trước đó** | Lịch sử các lần truy cập | Có thể chứa lượt đăng nhập bị chiếm, dữ liệu trễ |
| **Địa chỉ văn phòng hoặc mạng VPN** | Ngữ cảnh tổ chức/mạng | Người truy cập có thể đang ở nơi khác |

### Câu hỏi phân tích

Một người đang ở **Đà Nẵng** nhưng dùng VPN có điểm thoát tại **Singapore**. Dịch vụ có thể thấy IP gắn với Singapore, trong khi GPS thiết bị báo Đà Nẵng. Hai dữ liệu **không nhất thiết mâu thuẫn do gian lận**. Nếu chỉ dựa vào GeoIP để ép xác minh lại mọi lần, người dùng hợp lệ bị làm phiền.

Ngược lại, một kẻ tấn công có thể dùng proxy gần thành phố thường thấy của nạn nhân để giảm vẻ bất thường. Vì vậy **vị trí quen thuộc không chứng minh danh tính**, và vị trí lạ cần xem cùng các tín hiệu khác.

### GPS có thể là yếu tố sở hữu không?

**Không chỉ vì một ứng dụng gửi tọa độ GPS.** Dữ liệu vị trí mô tả nơi thiết bị tự báo đang ở, không chứng minh độc lập rằng người dùng sở hữu authenticator đã đăng ký.

Nếu ứng dụng ký thông điệp vị trí bằng **khóa riêng của thiết bị đã ràng buộc với tài khoản**, phép ký có thể là **bằng chứng kiểm soát khóa** (yếu tố sở hữu theo thiết kế). **Vị trí trong thông điệp vẫn là tín hiệu ngữ cảnh**. Hai loại bằng chứng cần được đánh giá tách biệt.

Độ chính xác vị trí cao cũng không tự tạo mức bảo đảm xác thực cao.

## 6. “Impossible travel”: hữu ích nhưng dễ sai

**Impossible travel** là tín hiệu xuất hiện khi hai lần truy cập liên tiếp được gắn với những vị trí cách xa nhau mà khoảng thời gian giữa chúng có vẻ không đủ để di chuyển theo cách thông thường.

Ví dụ minh họa:

- 09:00: Một lượt truy cập được ước lượng ở Hà Nội.
- 09:12: Một lượt truy cập được ước lượng ở Paris.
- Cả hai cùng được gán cho một tài khoản.

Điều này **đáng điều tra** nhưng **không chứng minh một trong hai lượt là xâm nhập**, vì:

1. Một lượt có thể qua VPN hoặc điểm thoát công ty.
2. GeoIP có thể định vị sai.
3. Một ứng dụng nền, hệ thống mail hoặc thiết bị khác có thể hoạt động đồng thời.
4. Thời gian ghi nhận có thể khác do đồng hồ hoặc độ trễ.
5. Lịch sử truy cập trước đó có thể đã bị chiếm quyền.
6. Người dùng có thể có nhiều thiết bị ở các nơi khác nhau, không nhất thiết chỉ một thiết bị dịch chuyển.

### Cách sử dụng đúng

- Ghi nhận dấu hiệu bất thường kèm **độ tin cậy của nguồn vị trí**.
- Kết hợp lịch sử thiết bị, session, phương thức MFA, mạng và hoạt động đang thực hiện.
- Yêu cầu xác thực mạnh hơn hoặc gửi cảnh báo nếu rủi ro đáng kể.
- Không tự kết luận gian lận chỉ từ một GeoIP bất thường.
- Tránh làm lộ lịch sử vị trí chi tiết cho người không có nhu cầu.

Không nên đặt một ngưỡng “quãng đường/giờ” rồi quảng cáo nó là biện pháp xác thực. Nó là **quy tắc phát hiện bất thường**, cần kiểm tra tỷ lệ báo động sai và khả năng bị né tránh.

## 7. “Thiết bị đáng tin” có nhiều nghĩa khác nhau

**Device trust** là thuật ngữ rất dễ bị hiểu thành một yếu tố MFA. Trong thực tế, ít nhất bốn loại thông tin có thể bị gọi chung là “thiết bị đáng tin”:

| Cơ chế | Hệ thống biết điều gì? | Có tự là yếu tố MFA? |
| --- | --- | --- |
| **Remember this browser** bằng cookie | Trình duyệt có token từng được cấp | Không mặc nhiên; token có thể bị sao chép/chiếm |
| **Device fingerprint** | Một tập đặc trưng trình duyệt/thiết bị tương tự lần trước | Không; có sai số và có thể giả mạo |
| **MDM/compliance posture** | Máy thuộc diện quản lý, đạt yêu cầu cập nhật, mã hóa, EDR... tại thời điểm kiểm tra | Không; đây là đánh giá an toàn thiết bị |
| **Device attestation/posture attestation** | Có bằng chứng về phần cứng/phần mềm hoặc trạng thái thiết bị theo hệ thống attestation | Không tự là một yếu tố đăng nhập của người dùng |
| **Khóa mật mã gắn với authenticator đã đăng ký** | Thiết bị/authenticator chứng minh kiểm soát khóa riêng qua challenge | Có thể là bằng chứng sở hữu |
| **Khóa gắn thiết bị + PIN/sinh trắc cục bộ** | Kiểm soát khóa và xác minh người dùng cục bộ | Có thể đáp ứng xác thực nhiều yếu tố theo giao thức/chính sách |

### Phân biệt device posture và possession proof

**Device posture** trả lời: *Máy này có đủ điều kiện an toàn để được phép truy cập tài nguyên không?*

**Possession proof** trả lời: *Bên đang đăng nhập có kiểm soát authenticator hoặc khóa đã được đăng ký với danh tính này không?*

Hai câu hỏi có thể liên quan nhưng **không trùng nhau**.

Ví dụ một máy laptop do doanh nghiệp quản lý, đã vá lỗi và bật mã hóa ổ đĩa, nhưng đang được người khác sử dụng. **Máy đạt compliance không chứng minh người cầm máy là chủ tài khoản**.

Ngược lại, một khóa bảo mật FIDO có thể chứng minh sở hữu khóa đã đăng ký ngay cả trên máy tính không do doanh nghiệp quản lý. Hệ thống có thể **xác thực danh tính thành công** rồi vẫn **từ chối truy cập dữ liệu công ty** vì thiết bị không đáp ứng chính sách an toàn.

## 8. Cookie “ghi nhớ thiết bị” không giống khóa bảo mật

Nhiều website có tùy chọn **“Trust this device for 30 days”** hoặc **“Đừng hỏi mã lần sau”**. Cơ chế thường tạo một token/cookie để nhận diện trình duyệt quay lại.

Những vấn đề cần xét:

- Cookie có thể được sao chép hoặc sử dụng trong một phiên bị chiếm, tùy cách bảo vệ.
- Xóa cookie hoặc thay trình duyệt có thể khiến hệ thống coi thiết bị là mới.
- Một thiết bị dùng chung có thể lưu cookie cho nhiều người.
- Token có thể hết hạn hoặc bị thu hồi mà không làm thay đổi danh tính vật lý của máy.
- Đánh dấu “đã nhớ” không cho biết hệ điều hành còn an toàn hay không.

**Kết luận:** cookie nhận biết trình duyệt là một **dấu hiệu liên tục/tiện lợi**, không nên tự được đếm là yếu tố thứ hai. Nếu cơ chế cụ thể chứng minh kiểm soát khóa riêng bằng challenge thay vì chỉ trình ra token sao chép được, cần đánh giá **bằng chứng khóa** theo mô hình authenticator; không đánh đồng hai cách triển khai.

### Khi nào có thể giảm số lần hỏi MFA?

Một hệ thống có thể duy trì phiên đã xác thực hoặc cho phép tái sử dụng xác thực trong một khoảng thời gian theo chính sách rủi ro và mức bảo đảm. Nhưng lý do đúng phải là **chính sách quản lý phiên, thời hạn tái xác thực và bằng chứng xác thực đã có**, chứ không phải tuyên bố IP/cookie đã biến thành yếu tố MFA.

Với hành động nhạy cảm, thời gian dài hoặc thay đổi lớn về rủi ro, có thể yêu cầu **reauthentication/step-up**, kể cả khi trình duyệt đã được ghi nhớ.

## 9. Thiết bị do doanh nghiệp quản lý không tự xác thực người sử dụng

Giả sử doanh nghiệp có chính sách:

- Ổ đĩa phải được mã hóa.
- Hệ điều hành còn được hỗ trợ và cập nhật.
- Công cụ bảo vệ endpoint hoạt động.
- MDM ghi nhận thiết bị thuộc danh sách quản lý.
- Thiết bị không bị đánh dấu jailbreak/root không được phép.
- Có bằng chứng về trạng thái an toàn từ nguồn được tin cậy.

Những yêu cầu trên làm giảm rủi ro **truy cập từ endpoint không an toàn**. Đây là biện pháp quan trọng trong bảo mật doanh nghiệp, nhưng cần một bước **xác thực chủ tài khoản** riêng.

~~~mermaid
flowchart TD
    A[Đăng nhập yêu cầu tài nguyên công ty] --> B[Xác minh danh tính bằng authenticator]
    A --> C[Kiểm tra device posture]
    B --> D{Đúng yêu cầu xác thực?}
    C --> E{Thiết bị đạt chính sách?}
    D -- Không --> F[Từ chối hoặc yêu cầu xác thực khác]
    E -- Không --> G[Hạn chế truy cập hoặc yêu cầu khắc phục]
    D -- Có --> H[Đánh giá chính sách truy cập]
    E -- Có --> H
    H --> I[Cấp quyền theo vai trò, ngữ cảnh và phiên]
~~~

Một hệ thống Zero Trust/conditional access có thể yêu cầu **cả xác thực mạnh và thiết bị đạt compliance**. Đây là **hai điều kiện truy cập độc lập về chức năng**, nhưng không có nghĩa hệ thống đã dùng **hai yếu tố xác thực** nếu chỉ có một yếu tố người dùng.

### Device attestation có giá trị gì?

Attestation có thể cung cấp bằng chứng mật mã rằng một thiết bị hoặc môi trường chạy có thuộc tính được tuyên bố theo cơ chế tin cậy của nhà cung cấp. Nó giúp tăng **độ tin cậy của báo cáo device posture** so với tự khai báo qua phần mềm dễ sửa.

Tuy nhiên, cần phân biệt:

- **Attestation về thiết bị/trạng thái**: xác nhận thuộc tính của máy.
- **Authenticator assertion**: chứng minh kiểm soát khóa/credential gắn với người dùng hay tài khoản.
- **User verification**: kiểm tra PIN/sinh trắc hoặc cơ chế được thiết kế tại authenticator.

Một giải pháp có thể kết hợp cả ba, nhưng **không được đếm ba yếu tố chỉ vì có ba loại thông tin kỹ thuật**.

## 10. Thiết bị có thể cung cấp yếu tố sở hữu khi nào?

Trường hợp thiết bị có thể cung cấp bằng chứng sở hữu thực sự là khi nó **kiểm soát một bí mật hoặc khóa đã đăng ký và chứng minh điều đó bằng nghi thức xác thực**.

Ví dụ:

1. Một authenticator có khóa riêng, liên kết với tài khoản trong bước đăng ký an toàn.
2. Dịch vụ đưa ra **challenge mới**, có ràng buộc phù hợp với dịch vụ/phiên.
3. Authenticator chứng minh kiểm soát khóa bằng chữ ký hoặc phản hồi mật mã.
4. Dịch vụ xác minh bằng khóa công khai/thông tin đã đăng ký và ngữ cảnh xác thực.
5. Nếu cần, authenticator còn yêu cầu **PIN hoặc sinh trắc học cục bộ** để chứng minh người đang dùng thiết bị được phép kích hoạt khóa.

~~~mermaid
sequenceDiagram
    participant U as Người dùng
    participant A as Authenticator trên thiết bị
    participant S as Dịch vụ
    S->>A: Challenge gắn với phiên và dịch vụ
    A->>U: Yêu cầu user verification nếu chính sách cần
    U->>A: Xác minh PIN hoặc sinh trắc cục bộ
    A->>A: Ký challenge bằng khóa riêng
    A-->>S: Phản hồi mật mã và dữ liệu giao thức
    S->>S: Kiểm tra chữ ký, ràng buộc và chính sách
    S-->>U: Cho phép hoặc từ chối
~~~

**Chính phản hồi mật mã chứng minh quyền kiểm soát khóa** mới có thể được xem là yếu tố sở hữu. Việc dịch vụ đồng thời thấy IP quen thuộc, máy đã đăng ký MDM hay GPS phù hợp **không tạo thêm nhóm yếu tố**.

### Các điểm phải kiểm tra trong thiết kế thật

- Authenticator được ràng buộc với **đúng tài khoản** bằng quy trình enrollment an toàn?
- Challenge có tươi mới, ngăn replay, ràng buộc đúng phiên và nơi xác thực?
- Khóa riêng có thể được xuất/sao chép hoặc đồng bộ theo mô hình nào?
- Người dùng có được xác minh cục bộ (user verification) hay chỉ phát tín hiệu hiện diện (user presence)?
- Một kẻ đang kiểm soát phiên có thể thêm khóa mới hoặc thay phương thức recovery không?
- Khi mất thiết bị, hệ thống thu hồi credential và phiên liên quan như thế nào?

**Thiết bị gắn với người dùng** và **thiết bị được tổ chức tin cậy** là hai thuộc tính riêng; cả hai có thể cần thiết trong một chính sách truy cập mạnh.

## 11. Tính độc lập của yếu tố và tín hiệu ngữ cảnh

Một MFA đúng nghĩa phải xem xét **mức độ độc lập giữa các yếu tố**. Nếu cùng một sự cố có thể chiếm cả hai bằng chứng, lợi ích của đa yếu tố bị suy giảm.

Ví dụ:

- Người dùng có mật khẩu và ứng dụng OTP trên cùng điện thoại. Nếu mã độc có quyền đọc cả kho mật khẩu, OTP và phiên, hai bằng chứng có thể bị xâm phạm qua cùng endpoint.
- Người dùng có mật khẩu và khóa FIDO đã đăng ký; biết mật khẩu không đủ để tạo chữ ký FIDO từ khóa riêng của nạn nhân.
- Người dùng đăng nhập bằng mật khẩu từ IP công ty. Hai điều kiện cùng đúng, nhưng IP công ty không phải bằng chứng một loại authenticator độc lập.
- Người dùng vào từ thiết bị đạt MDM và có vị trí quen thuộc. Hai tín hiệu rủi ro có thể tương quan vì cùng xuất phát từ một thiết bị, **không phải hai yếu tố MFA**.

### Mối tương quan khiến “hai tín hiệu” không tương đương “hai bằng chứng”

Địa chỉ IP và GeoIP thường lấy từ **cùng một quan sát kết nối**. Đếm “IP quen” và “vị trí quen” thành hai điều kiện độc lập sẽ **đếm trùng thông tin**. Tương tự, device fingerprint và cookie nhận biết có thể cùng dựa vào một trình duyệt.

Trong một hệ thống chấm điểm rủi ro, việc tổng hợp tín hiệu tương quan như thể độc lập có thể làm **giảm sai mức ước lượng rủi ro**. Cần kiểm tra nguồn, sự phụ thuộc, sự kiện trùng lặp và độ đáng tin của từng tín hiệu.

**Hai tín hiệu rủi ro không trở thành hai yếu tố, dù hệ thống thống kê chúng là hai chỉ báo riêng.**

## 12. Mức bảo đảm xác thực và mức tin cậy ngữ cảnh là hai trục

Các hướng dẫn định danh số, trong đó có **NIST SP 800-63B**, phân biệt yêu cầu bảo đảm của authenticator và quy trình xác thực. **Authenticator Assurance Level (AAL)** mô tả những yêu cầu với cơ chế xác thực; không phải một “điểm uy tín IP”.

Không nên diễn giải:

> “Người dùng đăng nhập bằng mật khẩu và có IP + GPS + device trust rất tốt, nên tương đương một lượt MFA có bảo đảm cao.”

Đây là phép quy đổi sai. Nhiều tín hiệu thuận lợi có thể **giảm nghi ngờ rủi ro**, nhưng không thay thế yêu cầu về loại authenticator, cơ chế mật mã, chống replay hoặc phishing resistance áp dụng cho mức bảo đảm được yêu cầu.

### Hai trục cần theo dõi riêng

| Trục | Hệ thống muốn biết | Dữ liệu quyết định |
| --- | --- | --- |
| **Mức bảo đảm xác thực** | Người dùng đã chứng minh quyền kiểm soát danh tính bằng phương tiện và nghi thức nào? | Mật khẩu, authenticator, MFA, user verification, phishing resistance, thời điểm xác thực |
| **Rủi ro của truy cập hiện tại** | Phiên hoặc hành động này có bất thường, rủi ro thiết bị hay dấu hiệu tấn công không? | IP, GeoIP, device posture, hoạt động, hành vi, session indicators |
| **Yêu cầu phân quyền** | Người đã xác thực được phép làm việc gì ở thời điểm này? | Vai trò, tài nguyên, hành động, nhạy cảm dữ liệu, ngữ cảnh |

Kết quả có thể là:

- **Xác thực đủ mạnh, ngữ cảnh rủi ro thấp:** cho phép theo quyền.
- **Xác thực đủ mạnh, thiết bị không đạt compliance:** từ chối hoặc hạn chế tài nguyên mặc dù danh tính được chứng minh.
- **Xác thực chưa đạt mức tối thiểu, ngữ cảnh tốt:** yêu cầu thêm yếu tố; không cho bypass chỉ vì IP quen.
- **Xác thực chưa đạt, rủi ro cao:** chặn hoặc yêu cầu xác minh mạnh hơn theo quy trình bảo mật.

**Ngữ cảnh tốt không tự nâng mức bảo đảm xác thực.** Ngược lại, mức bảo đảm mạnh không buộc hệ thống phải cho phép một hành động vi phạm chính sách thiết bị hoặc phân quyền.

## 13. Dùng tín hiệu để điều chỉnh xác thực: adaptive authentication

**Risk-based/adaptive authentication** điều chỉnh yêu cầu xác thực hoặc quyền truy cập theo bối cảnh. Một chính sách an toàn thường có:

1. **Yêu cầu tối thiểu cố định** theo loại tài khoản/tài nguyên.
2. **Tín hiệu rủi ro được thu thập và đánh giá** với nguồn, độ tin cậy và độ mới.
3. **Hành động tăng cường** khi rủi ro cao: xác thực lại, dùng phương thức chống phishing, hạn chế giao dịch hoặc chuyển điều tra.
4. **Bảo vệ phiên và hậu kiểm** nếu trạng thái rủi ro thay đổi sau đăng nhập.
5. **Đường xử lý lỗi và khôi phục** không dễ hơn bước bình thường.

~~~mermaid
flowchart TD
    A[Yêu cầu đăng nhập hoặc hành động nhạy cảm] --> B[Đọc tín hiệu mạng, vị trí, thiết bị, hành vi]
    B --> C[Đánh giá mức rủi ro và độ tin cậy tín hiệu]
    C --> D{Đủ yêu cầu xác thực tối thiểu chưa?}
    D -- Chưa --> E[Yêu cầu authenticator bổ sung hoặc mạnh hơn]
    D -- Rồi --> F{Rủi ro ngữ cảnh có chấp nhận được?}
    E --> G{Xác thực bổ sung thành công?}
    G -- Không --> H[Từ chối hoặc phục hồi an toàn]
    G -- Có --> F
    F -- Thấp và tuân thủ --> I[Cho phép theo quyền và thời hạn phiên]
    F -- Cao hoặc thiết bị không đạt --> J[Step-up, hạn chế hoặc từ chối theo chính sách]
    J --> K{Đạt điều kiện bổ sung?}
    K -- Không --> H
    K -- Có --> I
~~~

Lưu ý: hệ thống có thể đánh giá rủi ro **trước, trong hoặc sau** bước xác thực. Sơ đồ chỉ là mẫu logic, không yêu cầu mọi dịch vụ thực hiện đúng thứ tự trên.

### Ví dụ chính sách minh họa

| Tình huống | Tín hiệu | Phản ứng phù hợp |
| --- | --- | --- |
| Người dùng từ IP quen, thiết bị đạt chính sách | Rủi ro thấp hơn | Vẫn áp dụng MFA tối thiểu; có thể tránh step-up thừa nếu phiên còn hiệu lực |
| Người dùng đổi mạng di động, vẫn dùng authenticator hợp lệ | IP mới, bằng chứng danh tính mạnh | Không tự chặn; có thể giám sát hoặc xác minh theo tổng rủi ro |
| Tài khoản dùng mật khẩu đúng nhưng đăng nhập từ môi trường đáng ngờ | Nhiều tín hiệu bất thường | Yêu cầu phương thức phishing-resistant hoặc từ chối tùy chính sách |
| Máy đạt MDM nhưng người dùng chưa xác thực | Device posture tốt | Vẫn yêu cầu authenticator của người dùng |
| Khóa FIDO xác thực đúng, máy bị đánh dấu xâm nhập | Danh tính mạnh, thiết bị rủi ro | Hạn chế/tránh cấp quyền vào tài nguyên nhạy cảm |
| Người dùng đổi phương thức recovery | Hành động nhạy cảm | Step-up bằng phương tiện đã đăng ký, kiểm tra bổ sung và thông báo |

**Không có ngưỡng số cụ thể dùng được cho mọi tổ chức.** Những ngưỡng hoặc trọng số nếu được xây dựng cần hiệu chỉnh từ dữ liệu, được review, kiểm thử tấn công và theo dõi ảnh hưởng tới người dùng.

## 14. Ví dụ: không biến điểm rủi ro thành số yếu tố

Giả sử một hệ thống dùng thang điểm **0–100**, điểm càng cao thì rủi ro càng lớn. Các giá trị sau **chỉ minh họa chính sách**, không phải chuẩn NIST hay công thức chứng nhận.

| Điểm rủi ro giả định | Tình huống ví dụ | Chính sách xử lý |
| --- | --- | --- |
| 0–29 | Mạng quen, hoạt động bình thường, thiết bị phù hợp | Kiểm tra mức MFA tối thiểu đã được đáp ứng; tiếp tục theo phiên nếu hợp lệ |
| 30–69 | IP mới, thiết bị chưa từng quan sát hoặc hành vi chưa rõ | Yêu cầu tái xác thực hoặc step-up theo tài nguyên |
| 70–100 | Nhiều tín hiệu tấn công, thiết bị xâm nhập hoặc đăng ký yếu tố bất thường | Từ chối, hạn chế hoặc chuyển rà soát; bảo vệ tài khoản |

**Điểm 10 không bằng “đã có 2 yếu tố”. Điểm 90 không bằng “người dùng chắc chắn là kẻ tấn công”.** Điểm chỉ là một kết quả ước lượng có thể sai, bị khai thác hoặc thay đổi khi mô hình/rule được cập nhật.

### Cảnh báo về cộng điểm tuyến tính

Nếu hệ thống trừ điểm rủi ro cho **IP quen**, rồi trừ tiếp vì **vị trí GeoIP quen**, có thể đang cộng lợi ích hai lần từ cùng một địa chỉ IP. Cần giảm trùng lặp và đánh giá mức tin cậy của từng nguồn.

Tương tự, **trusted device cookie** và fingerprint của cùng trình duyệt không nhất thiết là hai nguồn độc lập. Một kẻ đã chiếm cookie/phiên có thể làm cả hai dấu hiệu trông hợp lệ.

### Không hạ thấp chính sách nền

Nếu tài khoản quản trị **bắt buộc dùng phishing-resistant MFA**, điểm rủi ro thấp không nên cho phép đổi sang **chỉ mật khẩu**. Risk-based authentication có thể **nâng thêm yêu cầu** hoặc tác động tới quản lý phiên trong giới hạn chính sách, không tự động làm mất yêu cầu cốt lõi.

## 15. Khi tín hiệu rủi ro bị giả mạo, thao túng hoặc mất hiệu lực

Một attacker có thể chủ động tìm cách làm tín hiệu trông bình thường:

| Tín hiệu | Cách tín hiệu có thể sai hoặc bị lạm dụng | Hướng phòng thủ |
| --- | --- | --- |
| IP | VPN/proxy, mạng chung, host trong mạng công ty bị chiếm | Kết hợp nhiều nguồn; bảo vệ đường lấy IP; không dùng IP làm identity |
| GeoIP | Cơ sở dữ liệu sai, điểm thoát VPN, IP vừa cấp lại | Ghi confidence; không chặn dựa duy nhất một vị trí |
| GPS | Thiết bị xâm nhập, location spoofing, thiếu quyền truy cập | Xem nguồn và mức đáng tin, chỉ thu khi cần |
| Cookie “thiết bị quen” | Bị đánh cắp, sao chép, chia sẻ trình duyệt | Bảo vệ phiên, token lifetime, revocation, giảm giá trị xác thực của cookie |
| Fingerprint | Đổi theo browser updates; bị mô phỏng hoặc chặn | Không xem như định danh chắc chắn; bảo vệ riêng tư |
| MDM compliance | Báo cáo cũ, thiết bị bị xâm nhập, nguồn dữ liệu không đồng bộ | Timestamp, attestation phù hợp, refresh/posture checks |
| Danh tiếng IP | False positive, dữ liệu chậm, mạng dùng chung | Đánh giá chất lượng feed, cơ chế khiếu nại/override an toàn |
| Lịch sử hành vi | Tài khoản đã bị chiếm trước đó, dữ liệu nhiễu | Không dùng lịch sử làm bằng chứng xác thực duy nhất |

Khi thiếu tín hiệu (không có GPS, không đọc được MDM, IP ở vùng chưa được định vị), hệ thống cần chính sách rõ: **không mặc định thiếu dữ liệu là an toàn**, nhưng cũng không mặc định mọi người dùng hợp lệ là gian lận.

Có thể áp dụng **yêu cầu authenticator mạnh hơn**, giới hạn chức năng hoặc một bước xác minh khác phù hợp tài nguyên. Với quy trình rủi ro cao, cần mô hình **fail-safe** không tạo đường vòng dễ bị khai thác.

## 16. Liên hệ với phishing, chiếm phiên và thiết bị đã bị xâm nhập

### Phishing có thể bắt đầu từ IP “an toàn”

Một attacker chiếm máy tính trong văn phòng có thể gửi yêu cầu từ đúng IP đã được allowlist. Nếu ứng dụng chỉ yêu cầu mật khẩu và tin IP là yếu tố thứ hai, attacker được lợi trực tiếp. **Xác thực phishing-resistant** và giới hạn đặc quyền vẫn cần thiết.

### Phiên đã bị chiếm không bị chữa chỉ bằng MFA mới

Một cookie phiên bị đánh cắp có thể cho phép truy cập mà không đi qua toàn bộ flow xác thực ban đầu, tùy cơ chế của ứng dụng. Bởi vậy cần thêm:

- Bảo vệ cookie/token và giới hạn thời hạn phiên.
- Phát hiện phiên bất thường, xác thực lại khi rủi ro tăng.
- Thu hồi phiên khi phát hiện chiếm tài khoản hoặc thay đổi thông tin bảo mật quan trọng.
- Step-up cho hành động nhạy cảm.
- Xem xét biện pháp **ràng buộc phiên với thiết bị/khóa** khi công nghệ và tình huống phù hợp.

**Ràng buộc phiên bằng mật mã** khác với chỉ so sánh IP. IP có thể thay đổi hợp lệ; dùng IP cứng để “trói phiên” có thể làm hỏng trải nghiệm mà vẫn không ngăn được mọi kiểu chiếm phiên.

### MFA đúng chưa đủ để bảo vệ endpoint

Một người có thể dùng khóa FIDO và sinh trắc học đúng cách nhưng thiết bị chứa phần mềm độc hại có quyền đọc dữ liệu sau khi đăng nhập. **Device posture, EDR và chính sách thiết bị** giúp giảm loại rủi ro này; chúng là lớp phòng thủ **bổ sung** chứ không phải yếu tố xác thực của con người.

## 17. Quyền riêng tư và tính công bằng khi dùng IP, vị trí, thiết bị

Dữ liệu IP, vị trí, thiết bị và hành vi có thể tiết lộ thói quen, nơi làm việc, lịch di chuyển và thông tin nhạy cảm về cá nhân. Thiết kế xác thực thích ứng phải áp dụng **tối thiểu hóa dữ liệu**.

Những câu hỏi cần trả lời:

1. Có thực sự cần tọa độ GPS chính xác hay **ước lượng ở mức quốc gia/vùng** đã đủ?
2. Cần lưu lịch sử IP/vị trí bao lâu để phát hiện rủi ro?
3. Có thể lưu **risk category hoặc reason code** thay cho vị trí chi tiết trong log thông thường không?
4. Dữ liệu được chia sẻ với bên thứ ba hoặc dùng cho mục đích khác ngoài bảo mật không?
5. Ai được xem lịch sử đăng nhập và thiết bị?
6. Có cơ chế xóa, retention, hạn chế truy cập và kiểm toán phù hợp không?
7. Người dùng có thể dùng VPN, công cụ bảo vệ quyền riêng tư hoặc thay thiết bị mà không bị phân biệt đối xử quá mức không?
8. Có phương án thay thế cho người không có smartphone, không thể dùng sinh trắc học hoặc cần hỗ trợ khả năng tiếp cận không?

**Device fingerprint** có thể tạo rủi ro theo dõi vượt mục đích bảo mật. Không nên thu thập bộ đặc trưng tối đa chỉ vì hệ thống có thể làm được.

### Vấn đề false positive

Một số nhóm người dùng thường xuyên đổi mạng hơn: người làm việc từ xa, đi công tác, dùng roaming, VPN bảo vệ riêng tư hoặc mạng di động. Nếu risk engine chặn dựa duy nhất “IP mới”, họ có thể chịu nhiều yêu cầu lặp vô ích.

Nên theo dõi:

- Tỷ lệ chặn nhầm hoặc step-up không cần thiết.
- Tỷ lệ hoàn thành xác thực ở các nhóm hoàn cảnh sử dụng khác nhau, trong phạm vi dữ liệu được phép xử lý.
- Mức giảm sự cố chiếm tài khoản thực tế.
- Thời gian hỗ trợ và số ca khôi phục.
- Khả năng attacker làm giảm rủi ro giả bằng proxy/thiết bị đã chiếm.

Một chính sách tốt phải **giảm rủi ro có thể đo được**, không chỉ tạo nhiều màn hình xác minh.

## 18. Tình huống thực tế và cách ra quyết định

### Tình huống A — Mật khẩu đúng từ mạng công ty

Nhân viên đăng nhập bằng mật khẩu từ địa chỉ IP công ty, thiết bị nằm trong danh sách đã biết.

**Đánh giá:** IP và danh sách thiết bị có thể giảm nghi ngờ; nhưng người dùng **mới chứng minh kiến thức**. Nếu tài nguyên yêu cầu MFA, hệ thống vẫn phải dùng authenticator khác hoặc phiên MFA hợp lệ còn hiệu lực theo chính sách.

**Sai lầm cần tránh:** gọi “mật khẩu + IP văn phòng” là 2FA.

### Tình huống B — Khóa FIDO từ mạng lạ

Người dùng đi công tác và đăng nhập bằng passkey/FIDO với user verification phù hợp từ mạng khách sạn. IP và thành phố mới làm tăng rủi ro ngữ cảnh.

**Đánh giá:** bằng chứng xác thực mạnh vẫn có giá trị. Không nên phủ nhận danh tính chỉ vì IP lạ; xem thêm hành động, thiết bị, session và chính sách tài nguyên. Có thể yêu cầu step-up hoặc hạn chế hoạt động rất nhạy cảm nếu còn rủi ro.

**Sai lầm cần tránh:** coi IP lạ chứng minh tấn công.

### Tình huống C — Máy quản lý đạt compliance nhưng người dùng lạ

Laptop công ty được mã hóa, cập nhật và MDM xác nhận tuân thủ. Người cầm máy biết tên đăng nhập nhưng không có authenticator của chủ tài khoản.

**Đánh giá:** device posture đạt không phải bằng chứng chủ tài khoản đang đăng nhập. **Từ chối cho đến khi có xác thực người dùng đủ mạnh.**

### Tình huống D — Địa lý “không thể di chuyển”

Một tài khoản được ghi nhận truy cập từ hai quốc gia cách xa trong vài phút. Một lượt do VPN và một lượt do mạng di động.

**Đánh giá:** điều tra nguồn IP, timestamps, session, thiết bị và xác thực đã dùng. Có thể step-up/cảnh báo; không tự kết luận gian lận từ khoảng cách.

### Tình huống E — Cookie “trust this browser” bị sao chép

Attacker có cookie của trình duyệt nạn nhân và truy cập từ IP tương tự qua proxy.

**Đánh giá:** hai tín hiệu bề ngoài “đáng tin” có thể cùng bị thao túng. Bảo vệ phiên và dùng bằng chứng sở hữu khóa có ràng buộc mật mã khi cần; không cho cookie trở thành yếu tố độc lập chỉ vì nó từng được cấp.

### Tình huống F — Thiết bị xâm nhập nhưng MFA mạnh

Người dùng đăng nhập thành công bằng khóa FIDO và PIN. EDR sau đó phát hiện máy có nguy cơ xâm nhập.

**Đánh giá:** người dùng có thể đã xác thực đúng, nhưng **ngữ cảnh truy cập không an toàn**. Hạn chế hoặc thu hồi phiên/tài nguyên theo chính sách thiết bị, điều tra endpoint; không nói rằng “MFA sai” chỉ vì thiết bị không đạt.

### Tình huống G — GPS thiếu vì người dùng không cấp quyền

Người dùng không cho ứng dụng truy cập vị trí chính xác, nhưng có authenticator hợp lệ.

**Đánh giá:** nếu GPS không cần thiết cho mục tiêu bảo vệ, hệ thống không nên ép thu thập chỉ để được đăng nhập. Có thể sử dụng risk signals ít xâm phạm hơn; tài nguyên đặc biệt nhạy cảm cần quyết định theo chính sách và phương án thay thế hợp lý.

### Tình huống H — Quản trị viên từ mạng quen

Quản trị viên dùng máy quen, IP công ty và không có sự kiện bất thường.

**Đánh giá:** các dấu hiệu rủi ro tốt không hạ yêu cầu **phishing-resistant MFA** cho quyền cao. Mạng quen là lớp phòng vệ bổ sung, không thay thế authenticator.

## 19. Thiết kế kiểm thử cho chính sách risk-based authentication

Một chính sách chỉ đáng tin khi có test cho cả dấu hiệu thuận lợi, bất thường, dữ liệu sai và ranh giới yếu tố.

| Test case | Đầu vào mô phỏng | Kết quả phải được kiểm tra |
| --- | --- | --- |
| Mật khẩu đúng, IP quen, không có yếu tố thứ hai | Ngữ cảnh tốt | Không vượt cổng MFA bắt buộc |
| Mật khẩu đúng, IP mới | Ngữ cảnh thay đổi | Step-up hoặc xử lý theo chính sách, không coi chắc chắn là gian lận |
| Khóa FIDO hợp lệ, IP mới | Bằng chứng mạnh, địa lý lạ | Đánh giá rủi ro riêng; không đánh đồng IP với authenticator |
| Device compliant nhưng không có user authentication | Máy đạt compliance | Không tự cấp phiên người dùng |
| Device không compliant, MFA đạt | Xác thực tốt, posture xấu | Hạn chế truy cập theo policy |
| X-Forwarded-For do client tự gửi | IP giả mạo | Không tin header không qua trusted proxy |
| GeoIP sai do VPN | Vị trí mâu thuẫn | Không chặn vô căn cứ; kiểm tra độ tin cậy |
| Cookie nhận biết bị replay | Trình duyệt giả “quen” | Không cho bypass xác thực cần thiết |
| Không có GPS | Tín hiệu thiếu | Hành vi xử lý thiếu dữ liệu đúng chính sách và privacy |
| Thêm authenticator mới | Hành động nhạy cảm | Yêu cầu xác minh đủ mạnh, ghi nhận và thông báo |
| Risk engine không hoạt động | Không có điểm rủi ro | Không hạ yêu cầu xác thực tối thiểu |
| Phiên bị chiếm | Authenticator không có mặt ở yêu cầu mới | Giới hạn phiên, phát hiện và thu hồi theo chính sách |

**Không cần dùng dữ liệu IP, GPS hay tài khoản thật** để kiểm thử logic cơ bản. Có thể sử dụng các trường hợp giả định, IP tài liệu và dữ liệu mô phỏng; khi thử nghiệm thực tế với người dùng, tuân thủ chính sách quyền riêng tư và bảo mật.

### Chỉ số vận hành nên theo dõi

- Số lượt cần step-up và tỷ lệ hoàn thành.
- Số sự cố chiếm tài khoản đã phát hiện, bao gồm loại authenticator liên quan.
- Tỷ lệ false positive của rule IP/vị trí/thiết bị.
- Số lần tắt MFA, thêm authenticator, thay thiết bị và khôi phục tài khoản.
- Chất lượng/rủi ro của trusted proxy, MDM, dữ liệu GeoIP và nguồn danh tiếng mạng.
- Tỷ lệ yêu cầu mạo danh đi qua nhánh “known device”.
- Tác động tới người dùng hợp lệ, độ trễ và yêu cầu hỗ trợ.

Nếu một rule “IP lạ” tạo nhiều yêu cầu xác thực nhưng không làm giảm tấn công quan sát được, cần rà lại logic thay vì cho rằng càng nhiều bước càng an toàn.

## 20. Bảng lỗi tư duy thường gặp

| Nhận định sai | Vì sao sai? | Cách diễn đạt đúng |
| --- | --- | --- |
| “Mật khẩu + IP công ty là MFA” | IP không phải một nhóm yếu tố | Mật khẩu là kiến thức; IP là chính sách mạng/ngữ cảnh |
| “Mật khẩu + GPS là 2FA” | Vị trí không chứng minh possession/inherence | GPS là tín hiệu địa lý |
| “Thiết bị MDM compliant = người dùng đã xác thực” | Compliance không định danh chủ tài khoản | Cần user authentication riêng |
| “Có hai tín hiệu rủi ro là có hai yếu tố” | Đếm trùng loại dữ liệu; có thể tương quan | Chỉ tính nhóm authenticator được chứng minh |
| “IP lạ nghĩa là hacker” | VPN, NAT, di chuyển và GeoIP sai | IP lạ là lý do đánh giá rủi ro thêm |
| “IP quen nghĩa là an toàn” | Kẻ tấn công có thể ở cùng mạng/chiếm máy | Duy trì MFA và bảo vệ phiên |
| “Cookie remembered device là khóa bảo mật” | Cookie có thể là token sao chép được | Phân biệt nhận biết trình duyệt với chứng minh khóa riêng |
| “Máy đạt attestation là 2FA” | Attestation về thiết bị không tự chứng minh yếu tố người dùng | Đánh giá authenticator assertion và user verification riêng |
| “Điểm rủi ro thấp cho phép bỏ MFA quản trị” | Điểm không thay thế chính sách bảo đảm | Giữ mức tối thiểu, dùng risk để tăng bảo vệ |
| “MFA mạnh thì thiết bị nhiễm mã độc cũng không sao” | Endpoint có thể bị đọc/sửa sau đăng nhập | Kết hợp endpoint security và quản lý phiên |
| “IP đầu tiên trong X-Forwarded-For luôn đúng” | Header/chuỗi proxy có thể bị thao túng | Tin chỉ đường chuyển tiếp từ trusted proxies |
| “Đánh giá nhiều vị trí luôn tăng an toàn” | Dữ liệu tương quan, sai số và rủi ro riêng tư | Giới hạn dữ liệu, kiểm thử độ chính xác và false positive |

## 21. Bài tập tự đánh giá

**Bài 1 — Phân loại.** Với mỗi thông tin sau, hãy xác định là **yếu tố xác thực**, **tín hiệu rủi ro** hay **điều kiện phân quyền**: mật khẩu, IP văn phòng, GPS, khóa FIDO, device MDM compliant, cookie trình duyệt, vân tay, nhóm quyền quản trị, device certificate ký challenge.

**Bài 2 — Trường hợp IP.** Một website yêu cầu mật khẩu và chỉ chấp nhận kết nối từ IP mạng công ty. Nó có đáp ứng 2FA không? Phân biệt **network access control** và **possession authenticator**.

**Bài 3 — Mạng mới.** Người dùng có passkey hợp lệ chuyển từ Wi-Fi nhà sang mạng di động. Hãy nêu những tín hiệu bị thay đổi, bằng chứng xác thực nào vẫn giữ nguyên và điều kiện hợp lý để yêu cầu thêm xác minh.

**Bài 4 — Tương quan.** Risk engine giảm điểm rủi ro vì IP quen, GeoIP quen và ASN quen. Vì sao việc coi đây là ba chỉ báo độc lập có thể làm đánh giá sai?

**Bài 5 — Device trust.** So sánh **máy đạt MDM compliance**, **trình duyệt có cookie đã nhớ** và **authenticator ký challenge bằng khóa riêng đã đăng ký**. Chỉ ra mục nào có thể cung cấp bằng chứng sở hữu thực sự.

**Bài 6 — GPS và quyền riêng tư.** Một dịch vụ muốn lấy GPS chính xác của mọi người dùng mỗi lần đăng nhập, dù đã có khóa FIDO. Đánh giá tính cần thiết, khả năng tiếp cận và phương án thu thập dữ liệu ít hơn.

**Bài 7 — Impossible travel.** Hệ thống cảnh báo một tài khoản đăng nhập từ hai quốc gia cách xa chỉ trong 10 phút. Liệt kê ít nhất năm nguyên nhân hoặc dữ liệu cần kiểm tra trước khi kết luận gian lận.

**Bài 8 — Endpoint xâm nhập.** Người dùng xác thực thành công bằng MFA chống phishing trên máy có EDR báo nhiễm mã độc. Đội bảo mật nên xử lý thế nào? Vì sao phải tách kết luận về danh tính và tình trạng thiết bị?

**Bài 9 — Reverse proxy.** Ứng dụng dùng trực tiếp X-Forwarded-For từ client để tính “IP đáng tin”. Hãy giải thích rủi ro và đề xuất ranh giới tin cậy đúng.

**Bài 10 — Chính sách quản trị.** Tài khoản quản trị bắt buộc dùng phương thức chống phishing. Risk score rất thấp do IP và thiết bị quen thuộc. Có nên bỏ yêu cầu đó không? Vì sao?

**Bài 11 — Recovery.** Người dùng bị mất thiết bị đã đăng ký. Thiết kế cách thêm authenticator mới mà không coi IP quen hoặc câu trả lời thông tin công khai là đủ để bỏ qua xác minh danh tính.

**Bài 12 — Test matrix.** Xây ma trận cho các trường hợp: IP quen/lạ, thiết bị đạt/không đạt, mật khẩu đúng, khóa FIDO hợp lệ/không hợp lệ và hành động bình thường/nhạy cảm. Nêu các trường hợp phải từ chối dù tín hiệu ngữ cảnh tốt.

### Đáp án định hướng

- **IP, GeoIP, GPS, posture, fingerprint và lịch sử thiết bị**: chủ yếu là **ngữ cảnh/rủi ro**, không tự là yếu tố xác thực.
- **Mật khẩu**: kiến thức; **khóa FIDO ký challenge đúng**: bằng chứng sở hữu; **PIN/sinh trắc cục bộ** có thể cung cấp user verification trong phương án mật mã đa yếu tố.
- **Mật khẩu + IP công ty**: **không** trở thành 2FA.
- **Thiết bị MDM compliant**: hữu ích để quyết định truy cập tài nguyên, **không thay thế xác minh chủ tài khoản**.
- **Risk score thấp**: không được tự bỏ yêu cầu MFA bắt buộc.
- **Tín hiệu địa lý mâu thuẫn**: cần đánh giá nguồn, VPN/NAT, thời gian và hành vi, không kết luận ngay là tấn công.

## 22. Checklist rà soát thiết kế

- [ ] Mỗi yếu tố được tính cho MFA đều có **bằng chứng authenticator** được xác minh, không chỉ là một thông tin ngữ cảnh.
- [ ] Chính sách ghi rõ **mức xác thực tối thiểu** theo nhóm tài khoản/tài nguyên/hành động.
- [ ] IP, GeoIP và device trust được ghi nhãn là **risk signals** hoặc điều kiện thiết bị, không dùng để tăng số yếu tố.
- [ ] Có phân biệt **device posture**, **device identity**, **possession proof** và **user verification**.
- [ ] IP được lấy từ hạ tầng mạng/đường proxy đáng tin, không từ header tùy ý của client.
- [ ] Quy tắc địa lý hiểu hạn chế của VPN, NAT, roaming, nhiều thiết bị và GeoIP.
- [ ] Hệ thống không cộng điểm độc lập giả cho những tín hiệu có cùng nguồn gốc.
- [ ] Quy tắc step-up có **ngưỡng, hành động, thời hạn và xử lý lỗi** được kiểm thử.
- [ ] Tín hiệu tốt không bỏ qua yêu cầu **phishing-resistant MFA** cho tài nguyên bắt buộc.
- [ ] Cookie “thiết bị quen” không được dùng như bằng chứng sở hữu khóa nếu không có cơ chế mật mã tương ứng.
- [ ] Có bảo vệ enrollment, thay thiết bị, thu hồi authenticator và recovery khỏi đường vòng yếu.
- [ ] Có bảo vệ cookie/token phiên, reauthentication và phản ứng khi thiết bị bị xâm nhập.
- [ ] Thu thập vị trí, fingerprint, posture theo **nguyên tắc tối thiểu hóa** và retention phù hợp.
- [ ] Đã kiểm thử false positive với VPN, di chuyển, mạng di động, không cấp quyền GPS.
- [ ] Có bằng chứng kiểm tra cả tình huống tín hiệu bị giả mạo, thiếu dữ liệu và risk engine bị lỗi.
- [ ] Quyền truy cập dựa trên **danh tính đã xác thực + rủi ro hiện tại + chính sách tài nguyên**, không trên một IP đơn lẻ.

## 23. Kết luận

**Địa chỉ IP, vị trí và mức tin cậy thiết bị trả lời câu hỏi “lượt truy cập này có rủi ro không?” — không tự trả lời câu hỏi “người đăng nhập đã chứng minh được những yếu tố xác thực nào?”.**

IP có thể là mạng dùng chung hoặc điểm thoát VPN. GeoIP/GPS có sai số, thay đổi hoặc bị thao túng. Thiết bị đạt MDM compliance vẫn có thể do người khác sử dụng. Cookie nhận biết trình duyệt có thể bị lấy cắp. Tất cả đều là nguồn thông tin có giá trị trong **đánh giá ngữ cảnh**, nhưng không nên bị đếm thành knowledge, possession hoặc inherence.

Khi thiết bị thực hiện **chứng minh kiểm soát khóa riêng đã đăng ký** bằng một giao thức phù hợp, bằng chứng mật mã đó mới có thể là **yếu tố sở hữu**; khi có **PIN hoặc sinh trắc học xác minh cục bộ**, có thể đạt phương án đa yếu tố theo thiết kế. **Tình trạng thiết bị** và **sức mạnh xác thực** vẫn phải được đánh giá trên những trục riêng.

Một kiến trúc bảo mật tốt kết hợp **MFA đúng nghĩa**, **risk-based access**, **bảo vệ thiết bị**, **quản lý phiên** và **khôi phục tài khoản an toàn**. Tín hiệu rủi ro nên giúp hệ thống phản ứng linh hoạt hơn, **không trở thành lý do đánh tráo bằng chứng xác thực hoặc hạ thấp mức bảo đảm**.

### Hướng đọc thêm

- **NIST Digital Identity Guidelines, SP 800-63B:** authentication, authenticators, Authenticator Assurance Levels, phishing resistance và session management.
- **OWASP Multifactor Authentication Cheat Sheet:** phương thức MFA, rủi ro bypass, enrollment/recovery và phương thức chống phishing.
- **OWASP Authentication Cheat Sheet:** thiết kế xác thực, reauthentication và quản lý các sự kiện có rủi ro.
- **FIDO Alliance / W3C WebAuthn:** device-bound cryptographic proof, RP ID/origin binding, user presence và user verification.
- **Hướng dẫn privacy/device management của tổ chức và quy định áp dụng:** quản lý dữ liệu IP, vị trí, thiết bị, thời hạn lưu và quyền truy cập.

Các tài liệu và chuẩn có thể được cập nhật. Khi thiết kế hệ thống thật, cần đối chiếu phiên bản hiện hành cùng yêu cầu ngành/ngữ cảnh cụ thể; ví dụ điểm rủi ro và phản ứng trong bài chỉ có mục đích giúp tư duy chính sách, **không phải tiêu chuẩn chứng nhận**.
