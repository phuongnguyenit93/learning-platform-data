# Threat, vulnerability và risk

## Mục tiêu bài học

Sau bài học, người học có thể:

- Giải thích được threat (mối đe dọa), vulnerability (điểm yếu) và risk (rủi ro) trong an toàn thông tin.
- Phân biệt ba khái niệm và mô tả mối liên hệ giữa chúng bằng một kịch bản cụ thể.
- Viết một phát biểu rủi ro có đủ tài sản, mối đe dọa, điểm yếu và tác động.
- Giải thích vì sao sự hiện diện của threat hoặc vulnerability riêng lẻ chưa đủ để kết luận mức rủi ro.

## 1. Ba khái niệm nền tảng

Trong quản trị rủi ro an toàn thông tin, threat, vulnerability và risk thường xuất hiện cùng nhau nhưng đại diện cho ba ý khác nhau. Phân biệt đúng giúp tổ chức xác định điều gì có thể xảy ra, điều kiện nào khiến sự việc có thể xảy ra và hậu quả nào có thể ảnh hưởng đến mục tiêu.

### Threat — mối đe dọa

**Threat là một nguồn hoặc sự kiện có khả năng gây ra tác động bất lợi đối với tài sản, hệ thống, hoạt động hay mục tiêu của tổ chức.** Threat có thể đến từ con người, quy trình, công nghệ hoặc môi trường tự nhiên.

Một số dạng threat thường gặp:

- **Có chủ đích:** kẻ tấn công gửi email giả mạo để đánh cắp thông tin đăng nhập, nhân viên cố ý làm lộ dữ liệu, hoặc đối thủ tìm cách phá hoại dịch vụ.
- **Vô ý:** nhân viên gửi nhầm tệp chứa dữ liệu khách hàng, quản trị viên cấu hình sai quyền truy cập, hoặc người dùng làm mất thiết bị.
- **Môi trường và sự cố kỹ thuật:** hỏa hoạn, ngập nước, mất điện, lỗi phần cứng hoặc gián đoạn đường truyền.

Cần phân biệt **tác nhân đe dọa** với **sự kiện đe dọa**. Tác nhân là chủ thể hoặc nguồn có thể tạo ra sự kiện, chẳng hạn kẻ lừa đảo hoặc một đợt mưa lớn. Sự kiện là điều có thể xảy ra, chẳng hạn tài khoản bị chiếm quyền hoặc phòng máy bị ngập. Trong đánh giá rủi ro, mô tả sự kiện thường hữu ích hơn việc chỉ ghi tên một tác nhân chung chung.

Ví dụ, “tin tặc” chỉ là mô tả nguồn đe dọa còn “kẻ tấn công sử dụng thông tin đăng nhập bị đánh cắp để truy cập trái phép cổng nhân sự” là một sự kiện cụ thể có thể được phân tích.

### Vulnerability — điểm yếu

**Vulnerability là điểm yếu trong tài sản, công nghệ, con người, quy trình hoặc biện pháp kiểm soát mà threat có thể khai thác hoặc làm cho tác động trở nên nghiêm trọng hơn.** Điểm yếu có thể xuất hiện ở nhiều lớp:

- **Công nghệ:** phần mềm chưa được vá, cấu hình lưu trữ công khai, mật khẩu yếu, hoặc thiếu cơ chế xác thực phù hợp.
- **Con người:** thiếu kỹ năng nhận biết lừa đảo, chia sẻ thông tin đăng nhập, hoặc không tuân thủ quy trình xử lý dữ liệu.
- **Quy trình:** không có bước phê duyệt thay đổi, quyền truy cập không được rà soát, hoặc không kiểm thử bản sao lưu.
- **Kiểm soát và quản trị:** không phân công người chịu trách nhiệm, thiếu giám sát nhật ký, hoặc không có quy trình ứng phó sự cố.

Một điểm yếu không nhất thiết là lỗi phần mềm. Ví dụ, dữ liệu nhạy cảm được lưu trong hệ thống có phân quyền đúng nhưng nhân viên có thể tải xuống hàng loạt mà không có giám sát cũng là một điểm yếu về kiểm soát.

### Risk — rủi ro

**Risk là ảnh hưởng của sự không chắc chắn đối với mục tiêu.** Trong an toàn thông tin, rủi ro thường được diễn giải thành khả năng một kịch bản đe dọa xảy ra và gây ra hậu quả đối với tính bảo mật, tính toàn vẹn, tính sẵn sàng hoặc mục tiêu kinh doanh.

Một rủi ro cần gắn với điều mà tổ chức muốn bảo vệ hoặc duy trì. Ví dụ:

- Dữ liệu khách hàng bị tiết lộ có thể ảnh hưởng đến tính bảo mật, nghĩa vụ pháp lý và niềm tin của khách hàng.
- Dữ liệu đơn hàng bị sửa trái phép có thể ảnh hưởng đến tính toàn vẹn và độ chính xác của hoạt động giao hàng.
- Dịch vụ thanh toán ngừng hoạt động có thể ảnh hưởng đến tính sẵn sàng, doanh thu và trải nghiệm người dùng.

Rủi ro không chỉ là một lỗ hổng, một cuộc tấn công hay một sự cố đã xảy ra. Rủi ro mô tả sự không chắc chắn về một kịch bản và tác động có thể có của kịch bản đó đối với mục tiêu.

## 2. Threat, vulnerability và risk liên hệ với nhau như thế nào?

Một cách phổ biến để hình dung mối liên hệ là: tổ chức có tài sản và mục tiêu cần bảo vệ; một threat có thể tạo ra sự kiện; vulnerability tạo điều kiện để sự kiện xảy ra hoặc làm hậu quả nặng hơn; sự kiện có thể gây tác động và hình thành rủi ro.

```mermaid
flowchart TD
    A[ Tài sản và mục tiêu cần bảo vệ ] --> B[ Kịch bản đe dọa ]
    C[ Threat: nguồn hoặc sự kiện đe dọa ] --> B
    D[ Vulnerability: điểm yếu bị khai thác ] --> B
    B --> E[ Sự cố có thể xảy ra ]
    E --> F[ Hậu quả đối với mục tiêu ]
    F --> G[ Risk: mức rủi ro cần đánh giá và xử lý ]
```

Sơ đồ thể hiện một cách phân tích thông dụng, không phải công thức bắt buộc cho mọi trường hợp. Có những sự kiện gây hại do lỗi vận hành, thiên tai hoặc phụ thuộc bên thứ ba; điểm yếu có thể nằm trong quy trình hay khả năng phục hồi thay vì một lỗ hổng kỹ thuật có thể khai thác trực tiếp.

Có thể ghi nhớ ba câu hỏi tương ứng:

| Khái niệm | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| Threat | Điều gì hoặc ai có thể gây ra sự kiện bất lợi? | Kẻ lừa đảo gửi email giả mạo để lấy mật khẩu. |
| Vulnerability | Điểm yếu nào khiến sự kiện dễ xảy ra hoặc gây thiệt hại lớn hơn? | Nhân viên chưa được hướng dẫn nhận biết email giả mạo và tài khoản chưa bật xác thực đa yếu tố. |
| Risk | Kịch bản đó có thể ảnh hưởng thế nào đến mục tiêu, với khả năng và hậu quả ra sao? | Tài khoản bị chiếm quyền có thể làm lộ hồ sơ nhân sự, gây thiệt hại về bảo mật và tuân thủ. |

## 3. Ví dụ: tài khoản cổng thông tin nhân sự bị chiếm quyền

Một tổ chức sử dụng cổng thông tin nhân sự để quản lý hồ sơ nhân viên, thông tin lương và giấy tờ cá nhân. Mục tiêu của tổ chức là chỉ người có thẩm quyền được truy cập dữ liệu và dịch vụ luôn sẵn sàng cho hoạt động nhân sự.

| Thành phần | Phân tích trong ví dụ |
|---|---|
| Tài sản | Hồ sơ nhân viên và cổng thông tin nhân sự. |
| Mục tiêu | Giữ bí mật dữ liệu và duy trì quyền truy cập đúng thẩm quyền. |
| Threat | Kẻ tấn công gửi email giả mạo bộ phận hỗ trợ để lừa nhân viên cung cấp thông tin đăng nhập. |
| Vulnerability | Một số nhân viên chưa nhận diện được email giả mạo; tài khoản chưa bật xác thực đa yếu tố; cảnh báo đăng nhập bất thường chưa được theo dõi. |
| Sự kiện | Kẻ tấn công dùng thông tin đăng nhập thu được để truy cập tài khoản nhân viên. |
| Tác động | Hồ sơ cá nhân có thể bị xem hoặc tải xuống trái phép; tổ chức phải điều tra, thông báo và xử lý hậu quả. |
| Risk | Có khả năng dữ liệu nhân sự bị tiết lộ do tài khoản bị chiếm quyền, ảnh hưởng đến bảo mật, tuân thủ và niềm tin của nhân viên. |

Trong ví dụ này:

- “Email giả mạo” là phương thức hoặc sự kiện đe dọa.
- “Thiếu xác thực đa yếu tố” và “khả năng nhận diện email giả mạo còn hạn chế” là các điểm yếu.
- “Dữ liệu nhân sự có thể bị truy cập trái phép, gây ảnh hưởng đến bảo mật và tuân thủ” là nội dung rủi ro.

Nếu chỉ ghi “phishing” trong danh sách rủi ro, người đọc chưa biết tài sản nào bị ảnh hưởng, điểm yếu nào liên quan và hậu quả đối với tổ chức là gì. Nếu chỉ ghi “thiếu MFA”, người đọc mới thấy một điểm yếu mà chưa biết threat nào có thể khai thác và tác động dự kiến ra sao.

## 4. Vì sao không thể đồng nhất threat, vulnerability và risk?

**Có threat không có nghĩa là rủi ro luôn ở mức cao.** Một dịch vụ công khai trên Internet có thể thường xuyên chịu hoạt động dò quét, nhưng nếu được cấu hình an toàn, cập nhật kịp thời, giám sát tốt và có khả năng phục hồi, khả năng xảy ra sự cố nghiêm trọng có thể được giảm đáng kể. Threat vẫn tồn tại; các biện pháp kiểm soát làm thay đổi khả năng xảy ra hoặc mức tác động.

**Có vulnerability không có nghĩa là sự cố chắc chắn xảy ra.** Một máy chủ có phần mềm chưa được vá là điểm yếu. Mức rủi ro còn phụ thuộc vào khả năng tiếp cận máy chủ, threat liên quan, mức độ khai thác, dữ liệu được xử lý và các lớp kiểm soát khác. Tuy vậy, chưa ghi nhận cuộc tấn công không chứng minh rằng điểm yếu an toàn.

**Một sự cố đã xảy ra không đồng nghĩa với toàn bộ rủi ro đã biến mất.** Sau khi xử lý một tài khoản bị chiếm quyền, tổ chức vẫn cần xem xét khả năng tái diễn, các tài khoản khác có cùng điểm yếu và tác động còn kéo dài. Sự cố cung cấp bằng chứng để cập nhật đánh giá rủi ro.

**Một biện pháp kiểm soát có thể tác động lên nhiều phần của kịch bản.** Xác thực đa yếu tố có thể làm giảm khả năng kẻ tấn công sử dụng mật khẩu bị lộ. Giám sát và cảnh báo giúp phát hiện truy cập bất thường sớm hơn. Sao lưu đã kiểm thử giúp giảm tác động khi dữ liệu bị phá hoại. Vì vậy, khi đánh giá rủi ro cần xem xét cả kiểm soát phòng ngừa, phát hiện và khắc phục.

## 5. Cách viết một phát biểu rủi ro rõ ràng

Một phát biểu rủi ro hữu ích cần cho người đọc biết kịch bản nào có thể xảy ra và vì sao kịch bản đó quan trọng. Có thể dùng cấu trúc sau:

> Do **[threat hoặc sự kiện đe dọa]** có thể khai thác **[vulnerability hoặc điều kiện yếu]** đối với **[tài sản/quy trình]**, **[hậu quả]** có thể xảy ra, ảnh hưởng đến **[mục tiêu]**.

Ví dụ:

> Do kẻ tấn công có thể sử dụng thông tin đăng nhập bị đánh cắp trong khi tài khoản quản trị chưa bật xác thực đa yếu tố, hệ thống quản lý nhân sự có thể bị truy cập trái phép, làm lộ dữ liệu cá nhân và ảnh hưởng đến nghĩa vụ bảo vệ dữ liệu của tổ chức.

Khi viết, hãy kiểm tra bốn điểm:

1. **Threat hoặc sự kiện:** mô tả điều có thể xảy ra đủ cụ thể để phân tích.
2. **Vulnerability hoặc điều kiện:** nêu điểm yếu có liên quan đến kịch bản, dựa trên bằng chứng hoặc giả định được ghi rõ.
3. **Tài sản và mục tiêu:** xác định hệ thống, dữ liệu, quy trình hoặc dịch vụ chịu ảnh hưởng.
4. **Hậu quả:** mô tả ảnh hưởng có thể xảy ra, chẳng hạn gián đoạn, mất dữ liệu, chi phí khắc phục, vi phạm nghĩa vụ hoặc suy giảm uy tín.

Tránh viết quá chung chung như “có nguy cơ bị hacker tấn công” hoặc “hệ thống có lỗ hổng”. Những câu này chưa xác định được kịch bản và tác động, nên khó đánh giá, giao người chịu trách nhiệm hay lựa chọn biện pháp xử lý.

## 6. Từ kịch bản đến mức rủi ro

Sau khi mô tả kịch bản, tổ chức thường ước lượng ít nhất hai yếu tố:

- **Khả năng xảy ra (likelihood):** kịch bản có thể xảy ra thường xuyên đến mức nào trong bối cảnh đang xét. Việc đánh giá có thể dựa trên lịch sử sự cố, mức độ phơi lộ, năng lực của threat, mức độ phổ biến của phương thức tấn công và hiệu lực của kiểm soát.
- **Mức độ tác động (impact):** nếu kịch bản xảy ra, hậu quả đối với mục tiêu nghiêm trọng đến đâu. Cần xem xét ảnh hưởng đến bảo mật, toàn vẹn, sẵn sàng, tài chính, pháp lý, vận hành, khách hàng và uy tín.

Một số tổ chức dùng ma trận định tính hoặc thang điểm để hỗ trợ so sánh. Ví dụ, khả năng xảy ra và tác động có thể được chấm từ 1 đến 5; tích hai điểm số tạo ra chỉ báo để xếp mức ưu tiên. Đây là cách quy ước phục vụ quản trị, không phải phép đo chính xác tuyệt đối hay công thức áp dụng cho mọi tổ chức. Tiêu chí cho từng mức phải được định nghĩa rõ và dùng nhất quán.

Cần phân biệt:

- **Rủi ro vốn có (inherent risk):** mức rủi ro khi chưa tính đến tác động của các biện pháp kiểm soát đang áp dụng.
- **Rủi ro còn lại (residual risk):** mức rủi ro sau khi đã xem xét các biện pháp kiểm soát thực tế.

Ví dụ, trước khi triển khai xác thực đa yếu tố và giám sát đăng nhập, kịch bản chiếm quyền tài khoản có thể được đánh giá có khả năng xảy ra cao. Sau khi triển khai, kiểm thử và xác nhận các biện pháp hoạt động hiệu quả, khả năng xảy ra có thể giảm. Rủi ro còn lại vẫn cần được theo dõi vì mật khẩu có thể tiếp tục bị lộ, thiết bị có thể bị chiếm quyền hoặc quy trình khôi phục tài khoản có thể có điểm yếu.

Đánh giá rủi ro phải nêu rõ phạm vi, thời điểm, nguồn thông tin, giả định và mức độ tin cậy. Khi bối cảnh, threat, vulnerability hoặc hiệu lực kiểm soát thay đổi, kết quả đánh giá cũng cần được xem xét lại.

## 7. Bài tập áp dụng

Một doanh nghiệp lưu bản sao lưu dữ liệu trên thiết bị kết nối thường xuyên với mạng nội bộ. Máy chủ chính có thể bị mã độc mã hóa dữ liệu. Việc khôi phục chưa được diễn tập định kỳ và tổ chức chưa có bản sao lưu ngoại tuyến hoặc bất biến.

**Yêu cầu:**

1. Xác định tài sản và mục tiêu cần bảo vệ.
2. Nêu ít nhất một threat hoặc sự kiện đe dọa.
3. Chỉ ra các vulnerability hoặc điều kiện yếu có liên quan.
4. Viết một phát biểu rủi ro theo cấu trúc ở phần 5.
5. Đề xuất một biện pháp làm giảm khả năng xảy ra và một biện pháp làm giảm tác động.

**Gợi ý phân tích:**

- Tài sản có thể gồm dữ liệu nghiệp vụ, máy chủ và bản sao lưu; mục tiêu là bảo đảm tính sẵn sàng và khả năng khôi phục.
- Threat là mã độc tống tiền hoặc tác nhân phát tán mã độc.
- Vulnerability gồm bản sao lưu luôn kết nối với mạng có thể bị mã hóa cùng hệ thống chính và quy trình khôi phục chưa được kiểm thử.
- Phát biểu rủi ro cần chỉ rõ dữ liệu có thể không khôi phục kịp thời, làm gián đoạn hoạt động và phát sinh chi phí khắc phục.
- Biện pháp giảm khả năng có thể gồm vá lỗi, hạn chế quyền, phân đoạn mạng và giám sát điểm cuối. Biện pháp giảm tác động có thể gồm bản sao lưu ngoại tuyến hoặc bất biến, kiểm thử khôi phục và kế hoạch duy trì hoạt động.

## Ghi nhớ

- **Threat** cho biết nguồn hoặc sự kiện nào có thể gây hại.
- **Vulnerability** cho biết điểm yếu hoặc điều kiện nào khiến kịch bản dễ xảy ra hoặc làm hậu quả nặng hơn.
- **Risk** cho biết sự không chắc chắn của kịch bản và ảnh hưởng có thể có đối với mục tiêu.
- Một đánh giá rủi ro có ý nghĩa cần mô tả kịch bản, tài sản, khả năng xảy ra, tác động và các kiểm soát liên quan.
- Kiểm soát có thể giảm khả năng, giảm tác động hoặc cả hai; rủi ro còn lại cần được theo dõi và chấp nhận bởi người có thẩm quyền phù hợp.

Các khái niệm này là nền tảng cho những bước tiếp theo của quản trị rủi ro: nhận diện tài sản, xác định bối cảnh và khẩu vị rủi ro, đánh giá kịch bản, lựa chọn phương án ứng phó, phân công trách nhiệm và lưu bằng chứng để theo dõi quyết định.
