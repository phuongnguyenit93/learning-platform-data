# Consent là gì

Trong chương **Đồng ý và lựa chọn** của học phần **SECURITY_DATA_PROTECTION_PRIVACY**, **consent** (sự đồng ý) là một khái niệm trung tâm khi tổ chức muốn một cá nhân chủ động chấp nhận một hoạt động xử lý dữ liệu cá nhân. Tuy nhiên, consent không phải là “nút bấm có chữ Đồng ý” và cũng không phải tấm giấy phép cho phép dùng mọi dữ liệu vào mọi mục đích.

Ví dụ, nền tảng học tập cần ghi nhận trạng thái hoàn thành bài để vận hành khóa học, muốn gửi bản tin về khóa học mới, đồng thời dự định phân tích hành vi để cá nhân hóa quảng cáo. Ba hoạt động này có mục đích và điều kiện khác nhau. **Không được tự mặc định rằng vì học viên đã đồng ý điều khoản sử dụng, mọi hoạt động xử lý dữ liệu đều đã được đồng ý hợp lệ.** Ngược lại, cũng không nên khẳng định rằng mọi xử lý dữ liệu cá nhân trong mọi trường hợp đều buộc phải dựa vào consent: cơ sở và điều kiện xử lý phải được xác định theo pháp luật áp dụng.

Bài này giải thích consent trong bối cảnh bảo vệ quyền riêng tư suốt vòng đời dữ liệu: từ xác định mục đích và giảm thu thập đến thông báo minh bạch, lựa chọn của chủ thể dữ liệu, ghi nhận bằng chứng, rút lại đồng ý, chia sẻ, lưu giữ, xóa và đánh giá tác động quyền riêng tư (PIA/DPIA) theo nguyên tắc **Privacy by Design**.

> **Nguyên tắc cốt lõi:** Khi sự đồng ý là căn cứ được sử dụng, cần bảo đảm người liên quan hiểu **đồng ý cho ai, làm gì, với dữ liệu nào, nhằm mục đích gì, có lựa chọn thực sự hay không, và thay đổi/rút lại như thế nào**. Hệ thống phải thực thi đúng lựa chọn đó, không chỉ lưu một ô đánh dấu.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích consent là gì, phân biệt với **thông báo quyền riêng tư**, **chấp nhận điều khoản sử dụng**, **ủy quyền đại diện** và **các lựa chọn riêng tư khác**.
2. Phân tích những đặc điểm thường dùng để đánh giá sự đồng ý có ý nghĩa: **tự nguyện, cụ thể, được thông tin, thể hiện ý chí rõ ràng và có thể chứng minh**, theo yêu cầu của khung pháp luật áp dụng.
3. Biết khi nào cần đặt câu hỏi về **cơ sở xử lý khác**, thay vì mặc định hỏi đồng ý cho mọi chức năng.
4. Thiết kế giao diện xin đồng ý và lựa chọn không gây nhầm lẫn hoặc gây sức ép.
5. Mô tả **vòng đời consent**: hiển thị thông tin, lựa chọn, ghi nhận, áp dụng, thay đổi, rút lại, hết hiệu lực và xem xét lại khi mục đích thay đổi.
6. Xây dựng mô hình dữ liệu và quy trình kỹ thuật để đồng bộ trạng thái lựa chọn đến API, SDK, tác vụ nền và bên nhận liên quan.
7. Nhận diện tình huống nhạy cảm với trẻ em, dữ liệu nhạy cảm, hồ sơ hành vi, bên thứ ba và quyết định có tác động lớn.
8. Kết nối quản lý consent với quyền của chủ thể dữ liệu, lịch lưu giữ, xóa dữ liệu và đánh giá tác động quyền riêng tư.

## 2. Định nghĩa consent theo nghĩa bảo vệ dữ liệu

**Consent** là sự thể hiện ý chí của chủ thể dữ liệu về việc chấp nhận một hoặc nhiều hoạt động xử lý dữ liệu cá nhân **trong phạm vi và điều kiện được xác định**, khi cơ sở đồng ý được pháp luật áp dụng công nhận và đáp ứng các yêu cầu tương ứng.

Điểm quan trọng nằm ở **ý nghĩa và điều kiện của lựa chọn**, không phải tên của điều khiển trên màn hình. Một nút mang chữ “Tôi đồng ý” chỉ có giá trị nếu nội dung, thời điểm, cách trình bày và khả năng thực thi lựa chọn đáp ứng các yêu cầu áp dụng.

### 2.1. Consent không đồng nghĩa với mọi loại xác nhận

| Hành động người dùng | Ý nghĩa thường gặp | Có tự trở thành consent cho xử lý dữ liệu không? |
| --- | --- | --- |
| Bấm “Tôi đã đọc chính sách quyền riêng tư” | Xác nhận đã được trình bày hoặc đã đọc thông tin. | **Không tự động.** Thông báo khác với sự đồng ý cho một mục đích. |
| Chấp nhận điều khoản dịch vụ | Đồng ý điều kiện sử dụng dịch vụ. | **Không tự động.** Không nên gộp mọi mục đích xử lý vào một điều khoản chung. |
| Đăng ký tài khoản | Yêu cầu cung cấp một dịch vụ. | **Không tự động cho mọi mục đích** như quảng cáo hoặc chia sẻ ngoài phạm vi. |
| Bật lựa chọn “Nhận bản tin khóa học mới” | Một quyết định chủ động cho loại liên hệ đã mô tả. | **Có thể là consent** khi thiết kế đáp ứng điều kiện pháp lý tương ứng. |
| Bật chế độ riêng tư “Không cá nhân hóa quảng cáo” | Một lựa chọn hạn chế cách xử lý. | Có thể là cơ chế phản đối/opt-out hoặc quyền lựa chọn khác; **không nhất thiết là thu hồi consent** trong mọi hệ thống. |
| Cấp quyền camera ở hệ điều hành | Cho ứng dụng quyền kỹ thuật dùng camera. | **Không đủ tự thân** để hợp thức hóa mọi hoạt động thu/lưu/chia sẻ hình ảnh. |
| A ủy quyền B gửi yêu cầu thay A | Trao phạm vi đại diện cho B. | Ủy quyền và consent cho mục đích xử lý là **hai câu hỏi khác nhau**. |

**Thông báo là trách nhiệm giải thích; consent là một loại lựa chọn.** Người dùng có thể được thông báo rõ ràng mà không đồng ý cho một hoạt động tùy chọn; hoặc đã bấm đồng ý nhưng thông tin thiếu, mơ hồ khiến sự đồng ý cần được xem xét lại.

### 2.2. Mục đích và phạm vi là trái tim của consent

Câu “Bạn đồng ý cho chúng tôi dùng thông tin để cải thiện dịch vụ và các mục đích khác” không giúp người dùng biết rõ điều gì xảy ra. Khi cân nhắc thiết kế consent, cần mô tả có thể hiểu được:

- **Đơn vị hoặc nhóm đơn vị** sẽ xử lý và những bên nhận liên quan khi phải công bố.
- **Mục đích cụ thể**, chẳng hạn gửi bản tin tự chọn, phân tích sự kiện cho gợi ý cá nhân hóa hoặc chia sẻ tiến độ với một đối tác xác định.
- **Loại dữ liệu** sẽ dùng: email, trạng thái bài học, lịch sử tương tác, mã thiết bị, dữ liệu suy diễn.
- **Hành vi chính**: thu, ghi, kết hợp, phân tích, lập hồ sơ, chia sẻ, tiếp thị, v.v.
- **Hệ quả và lựa chọn**: người dùng có thể từ chối, thay đổi, rút lại ở đâu; hoạt động gì sẽ ngừng khi họ rút lại.
- **Thời điểm và phạm vi hiệu lực** theo bối cảnh, gồm thay đổi mục đích hay phiên bản thông tin quan trọng.

Một consent có ý nghĩa không phải “chấp nhận toàn bộ cuộc sống dữ liệu” mà là **một quyết định có phạm vi**.

## 3. Những thuộc tính cần đánh giá của sự đồng ý

Các khung pháp lý không hoàn toàn giống nhau về thuật ngữ và điều kiện. Tuy vậy, những câu hỏi dưới đây thường hữu ích để thiết kế hệ thống tôn trọng quyền tự quyết; khi triển khai phải đối chiếu quy định cụ thể đang áp dụng.

### 3.1. Tự nguyện: có thể từ chối mà không bị ép không?

Một sự đồng ý khó được coi là tự nguyện nếu người dùng **không có lựa chọn thực chất** hoặc bị đặt trước sự bất lợi không tương xứng khi từ chối hoạt động không cần thiết cho dịch vụ họ đang sử dụng.

Ví dụ: học viên muốn xem chứng chỉ đã hoàn thành nhưng bị bắt phải đồng ý nhận quảng cáo từ đối tác mới được tải chứng chỉ. Nếu quảng cáo không cần cho việc cấp chứng chỉ, việc buộc đồng ý khiến tính tự nguyện cần được xem xét nghiêm túc.

Tính tự nguyện còn chịu ảnh hưởng của **quan hệ quyền lực và phụ thuộc**. Trong bối cảnh nhân viên–người sử dụng lao động, giáo viên–học sinh hoặc đối tượng cần bảo vệ đặc biệt, không nên đơn giản xem một cú nhấp là đủ chứng minh người dùng không chịu sức ép.

**Câu hỏi thiết kế:** nếu từ chối mục đích tùy chọn, chức năng cốt lõi có còn dùng được theo điều kiện được phép không? Lựa chọn từ chối có được tôn trọng thật sự?

### 3.2. Cụ thể: đồng ý cho điều gì?

Cần tránh gộp các mục đích độc lập thành một lựa chọn “đồng ý tất cả” không có mức phân tách phù hợp.

Ví dụ ba mục đích nên được xem xét riêng:

1. **Gửi bản tin khóa học mới** đến email.
2. **Cá nhân hóa gợi ý học liệu** từ sự kiện học tập.
3. **Chia sẻ dữ liệu liên quan đến học tập với đối tác tiếp thị**.

Người dùng có thể muốn nhận gợi ý học liệu nhưng không muốn dữ liệu được gửi ra đơn vị quảng cáo. Tính cụ thể giúp phản ánh lựa chọn đó.

**Lưu ý:** Mức độ phân tách bắt buộc và cách phân loại mục đích phụ thuộc pháp luật áp dụng và bối cảnh. Không phải cứ có thật nhiều công tắc là bảo đảm hợp lệ; các công tắc phải mô tả mục đích khác biệt, dễ hiểu và được thực thi.

### 3.3. Được thông tin: người dùng hiểu điều gì xảy ra?

Trình bày nên rõ ràng, đúng thời điểm và phù hợp với đối tượng. Tên công nghệ như “AI tối ưu hóa tương tác” không thay thế việc giải thích dữ liệu nào sẽ được dùng và **tác động thực tế đối với người học**.

Nội dung dài có thể trình bày thành **hai lớp**: tóm tắt ngắn tại điểm lựa chọn và thông tin chi tiết dễ truy cập. Cần tránh giấu việc chia sẻ bên ngoài hoặc lập hồ sơ sau một liên kết mơ hồ.

Một người không thể đưa ra lựa chọn hiểu biết khi mục đích bị che, các bên nhận quan trọng không rõ hoặc hậu quả đáng kể không được giải thích tương ứng.

### 3.4. Thể hiện ý chí rõ ràng: có hành động khẳng định phù hợp không?

Khi pháp luật yêu cầu sự đồng ý qua hành động khẳng định, một trạng thái im lặng, không thao tác, ô đã được đánh dấu trước hoặc việc tiếp tục sử dụng trang **có thể không đủ**.

Ví dụ thiết kế dễ hiểu hơn:

- Lựa chọn chưa bật, người dùng chủ động chọn nhận bản tin.
- Nút cho phép và nút từ chối mục đích tùy chọn đều được trình bày rõ.
- Giao diện ghi nhận lựa chọn được đưa ra cho **mục đích và phiên bản thông tin cụ thể**.

**Hình thức phù hợp** phụ thuộc loại xử lý và luật áp dụng; một số trường hợp có thể yêu cầu biểu đạt rõ ràng hơn hoặc điều kiện bổ sung, đặc biệt đối với loại dữ liệu/hoạt động được bảo vệ đặc biệt.

### 3.5. Có thể chứng minh: tổ chức biết đã có lựa chọn hợp lệ?

Khi dựa vào consent, tổ chức cần có cách xác minh **ai đã đưa ra lựa chọn, cho mục đích gì, vào thời điểm nào, dựa trên thông tin nào, trạng thái hiện tại là gì và có thay đổi hoặc rút lại hay không**.

Không nên biến yêu cầu bằng chứng thành lý do thu thập giấy tờ tùy thân không cần thiết. Có thể dùng định danh nội bộ đã xác thực, mã tham chiếu đến phiên bản thông báo, thời gian và sự kiện trạng thái tối thiểu, kết hợp kiểm soát toàn vẹn.

**Bằng chứng sự kiện không tự chứng minh hợp lệ về pháp lý.** Một log “user_clicked_accept = true” không trả lời được liệu người dùng có được thông tin rõ, có bị ép buộc, có quyền quyết định hoặc có tùy chọn từ chối phù hợp không.

### 3.6. Có thể rút lại hoặc thay đổi khi quyền này áp dụng

Khi hoạt động dựa vào consent và pháp luật cho phép rút lại, hệ thống cần cơ chế để người dùng **thay đổi hoặc rút lại** theo điều kiện áp dụng. Trong nhiều khung pháp lý, việc rút lại phải không khó hơn việc đưa ra đồng ý.

Việc rút lại thường liên quan đến **xử lý tiếp theo**, chứ không nhất thiết làm mọi xử lý trong quá khứ tự động trở nên trái phép. Đồng thời, rút lại đồng ý **không luôn đồng nghĩa yêu cầu xóa toàn bộ dữ liệu**, vì có thể tồn tại các nghĩa vụ hoặc căn cứ xử lý khác hợp lệ. Điều này phải được đánh giá rõ cho từng luồng.

## 4. Consent chỉ là một phần của quản trị quyền riêng tư

Một sai lầm phổ biến là thiết kế toàn bộ hoạt động xử lý dưới một bảng consent, ngay cả những công việc có thể dựa trên căn cứ khác hoặc chịu nghĩa vụ khác theo luật áp dụng.

### 4.1. Cơ sở xử lý và consent

**Cơ sở xử lý** là lý do/điều kiện được pháp luật áp dụng công nhận để thực hiện một hoạt động xử lý dữ liệu. Consent có thể là một cơ sở, nhưng **không thể mặc định là cơ sở duy nhất trong mọi trường hợp**.

Ví dụ:

| Hoạt động trong nền tảng học tập | Mục đích | Vấn đề cần xác định |
| --- | --- | --- |
| Ghi trạng thái hoàn thành bài | Vận hành khóa học, hiển thị tiến độ, cấp chứng chỉ. | Xác định cơ sở xử lý cho việc cung cấp chức năng và nghĩa vụ tương ứng, không tự thêm popup consent cho mọi lần ghi. |
| Gửi bản tin khóa học mới theo lựa chọn | Tiếp thị qua kênh đã mô tả. | Xem consent có phải cơ sở thích hợp không và điều kiện quản lý lựa chọn/tiếp thị ở nơi áp dụng. |
| Phân tích hành vi để cá nhân hóa sâu | Lập hồ sơ hoặc tạo kết quả mới. | Đánh giá mục đích, loại dữ liệu, cơ sở, thông báo, lựa chọn, hậu quả và các quyền. |
| Ghi log chống truy cập trái phép | Bảo vệ tài khoản và hệ thống. | Xem nghĩa vụ và cơ sở phù hợp; tối thiểu hóa log, thời hạn và quyền truy cập. |
| Lưu chứng từ theo nghĩa vụ pháp lý | Đáp ứng quy định áp dụng. | Không mặc định người dùng có thể rút lại đồng ý để xóa chứng từ phải giữ hợp lệ. |
| Chia sẻ kết quả với đối tác quảng cáo | Một người nhận và mục đích mới. | Cần đánh giá riêng cả cơ sở, chia sẻ, minh bạch, phạm vi dữ liệu và điều kiện người dùng. |

Bảng trên chỉ gợi ý **câu hỏi phân tích**, không kết luận rằng hoạt động cụ thể bắt buộc hoặc không bắt buộc dựa vào consent theo một luật quốc gia.

### 4.2. Có consent chưa chắc đã đáp ứng mọi nghĩa vụ

Ngay cả khi một sự đồng ý phù hợp đã được ghi nhận, tổ chức vẫn phải thực hiện những nghĩa vụ khác theo bối cảnh:

- Thu và tạo **dữ liệu tối thiểu** cho mục đích đã nêu.
- Bảo vệ dữ liệu trong truyền, lưu và sử dụng; hạn chế người truy cập.
- Không tự mở rộng sang mục đích hay bên nhận mới.
- Có lịch lưu giữ và xóa/hạn chế phù hợp.
- Hỗ trợ các quyền của chủ thể dữ liệu và xử lý yêu cầu.
- Xem xét rủi ro, đặc biệt với dữ liệu nhạy cảm, trẻ em, lập hồ sơ hoặc quyết định có tác động.
- Quản lý hợp đồng và bên nhận dữ liệu khi có chuyển giao.

Consent không thể được dùng để “chữa” một hệ thống thu thập không cần thiết hoặc một mục đích bị cấm.

### 4.3. Khi người dùng từ chối, có thể tiếp tục xử lý không?

Không thể trả lời bằng một quy tắc chung. Phải xác định **hoạt động nào, mục đích nào, cơ sở nào và quyền nào áp dụng**.

- Đối với hoạt động **thực sự dựa trên consent**, không nên tiếp tục xử lý cho mục đích đó khi chưa có sự đồng ý phù hợp hoặc sau khi rút lại có hiệu lực.
- Đối với hoạt động có **cơ sở khác được xác định hợp lệ**, việc xử lý có thể chịu những điều kiện và quyền khác. Không nên tự ý đổi cơ sở sau khi người dùng rút lại đồng ý như một cách né tránh lựa chọn đã đưa ra.
- Thực tế có thể tồn tại nhiều hoạt động trên cùng một tập dữ liệu với mục đích và căn cứ khác nhau; phải quản trị **tách biệt**.

## 5. Consent khác lựa chọn riêng tư và quyền của chủ thể dữ liệu

**Lựa chọn riêng tư (privacy choices)** là khái niệm rộng hơn: công cụ để người dùng điều chỉnh cách thông tin của họ được xử lý. Một lựa chọn có thể là consent, nhưng cũng có thể là phản đối, từ chối nhận thông tin, yêu cầu hạn chế, kiểm soát hiển thị hồ sơ hoặc lựa chọn cài đặt cá nhân.

| Loại kiểm soát | Ví dụ | Điểm cần phân biệt |
| --- | --- | --- |
| **Đồng ý cho mục đích tùy chọn** | Bật nhận email giới thiệu khóa học. | Thể hiện cho phép xử lý được mô tả khi các điều kiện về consent đáp ứng. |
| **Rút lại đồng ý** | Tắt lựa chọn nhận bản tin đã bật trước đó. | Xử lý trạng thái consent và ngừng mục đích liên quan theo điều kiện áp dụng. |
| **Từ chối nhận thông tin (opt-out)** | Hủy đăng ký nhận email quảng cáo. | Có thể trùng với rút consent trong một hệ thống, nhưng không mặc định tương đương về pháp lý. |
| **Phản đối/hạn chế xử lý** | Yêu cầu không dùng dữ liệu cho một hoạt động nhất định. | Quyền có điều kiện riêng theo pháp luật; không chỉ là đảo giá trị của ô đồng ý. |
| **Yêu cầu truy cập/đính chính/xóa** | Xem, sửa, xóa dữ liệu theo quyền áp dụng. | Có quy trình xác minh, phạm vi, ngoại lệ và thời hạn riêng. |
| **Cấu hình hiển thị** | Ẩn bảng tiến độ khỏi cộng đồng. | Có thể là điều khiển sản phẩm, không nhất thiết là căn cứ consent. |
| **Quyền kỹ thuật của thiết bị** | Cho phép micro, camera, vị trí. | Không thay thế thông báo, mục đích và điều kiện xử lý dữ liệu. |

Nếu một màn hình có nhiều công tắc, cần ghi rõ **mỗi công tắc ảnh hưởng luồng xử lý nào** và nó đại diện cho loại lựa chọn gì. Một công tắc “quyền riêng tư nâng cao” không đủ để diễn đạt nhiều quyền có điều kiện khác nhau.

## 6. Thiết kế giao diện xin đồng ý có ý nghĩa

### 6.1. Mô tả mục đích ở mức người dùng hiểu được

So sánh hai cách trình bày:

**Không nên:**

> “Chúng tôi sử dụng dữ liệu để cải thiện trải nghiệm, nâng cao dịch vụ và phục vụ các mục đích đối tác. Bằng cách tiếp tục, bạn đồng ý mọi hoạt động cần thiết.”

**Rõ ràng hơn đối với một mục đích cụ thể:**

> “Bạn có muốn nhận email giới thiệu khóa học mới không? Nếu bật, chúng tôi dùng địa chỉ email của bạn để gửi những nội dung này. Bạn có thể tắt lựa chọn trong phần Quyền riêng tư.”

Cách diễn đạt thứ hai giúp người dùng xác định **mục đích, dữ liệu chính, kênh và hành động thay đổi**. Nếu thực tế có nhà cung cấp gửi email hoặc xử lý thêm loại dữ liệu, thông tin chi tiết phải phản ánh đúng các hoạt động đó theo nghĩa vụ áp dụng.

### 6.2. Giảm lựa chọn bị chi phối (dark patterns)

Những thiết kế cần tránh gồm:

- Nút đồng ý nổi bật bất thường, trong khi từ chối bị giấu qua nhiều màn hình.
- Diễn đạt gây sợ hãi: “Nếu không đồng ý, bạn sẽ bỏ lỡ cơ hội quan trọng” khi không có căn cứ.
- Đánh dấu sẵn ô cho mục đích tùy chọn trong bối cảnh cần hành động khẳng định.
- Trộn tiếp thị, phân tích, chia sẻ bên ngoài với chức năng thiết yếu thành một nút không thể tách.
- Cố tình làm rút lại khó hơn: phải gọi tổng đài hoặc cung cấp nhiều thông tin hơn việc đồng ý.
- Liên tục bật hộp thoại gây mệt mỏi đến khi người dùng chấp nhận.
- Dùng nhãn mơ hồ như “tối ưu hóa” để che việc chia sẻ dữ liệu với bên quảng cáo.

**Không phải giao diện đẹp là giao diện tôn trọng consent.** Cần kiểm tra khả năng hiểu, tính nhất quán và hậu quả khi từ chối.

### 6.3. Minh bạch nhiều lớp

Một trải nghiệm thường có:

1. **Thông tin ngắn ngay tại lựa chọn:** mục đích và loại dữ liệu chính.
2. **Thông tin chi tiết dễ truy cập:** cách xử lý, bên nhận, lưu giữ, quyền và kênh liên hệ.
3. **Hành động có ý nghĩa:** chấp nhận/từ chối hay lựa chọn từng mục đích trong phạm vi phù hợp.
4. **Xác nhận sau lựa chọn:** trạng thái thực sự và nơi chỉnh sửa.
5. **Đồng bộ xuống hệ thống:** API, SDK, bên thứ ba chỉ xử lý theo trạng thái và điều kiện hợp lệ.

Không nên đợi người dùng nhấn đồng ý rồi mới tải SDK thực hiện việc thu thập mà về bản chất cần lựa chọn trước. Cần kiểm tra luồng **trước lựa chọn, sau từ chối, sau đồng ý và sau rút lại**.

### 6.4. Khả năng tiếp cận

Người dùng cần có thể đưa ra lựa chọn trên bàn phím, trình đọc màn hình, thiết bị di động và ngôn ngữ phù hợp. Công tắc nên có nhãn mô tả rõ, trạng thái dễ phân biệt, tương phản đủ, phản hồi thành công/lỗi dễ hiểu.

Thiết kế không tiếp cận được có thể làm một số người **không thực sự có khả năng lựa chọn**. Người dùng cần hỗ trợ thao tác cũng không mặc nhiên mất quyền quyết định đối với dữ liệu của mình.

## 7. Vòng đời consent: từ hiển thị đến thay đổi

Consent là **một trạng thái có lịch sử**, không phải một trường boolean bất biến. Sau khi người dùng đưa ra lựa chọn, mục đích, phiên bản thông báo, bên nhận hoặc tình trạng đại diện có thể thay đổi.

### 7.1. Các trạng thái nghiệp vụ

- **Chưa có lựa chọn hợp lệ:** chưa đủ bằng chứng cho hoạt động dựa trên consent.
- **Đã cho phép trong phạm vi xác định:** có trạng thái chấp nhận hiệu lực cho mục đích và dữ liệu liên quan.
- **Đã từ chối:** không có sự đồng ý cho mục đích đó; cần tôn trọng lựa chọn và không tự đổi sang đồng ý.
- **Đã rút lại:** trước đây từng cho phép, nay người dùng rút lại theo quy trình được áp dụng.
- **Hết hiệu lực / cần xác nhận lại:** các điều kiện hoặc phạm vi đã thay đổi, bằng chứng không còn đáp ứng yêu cầu.
- **Đang xác minh hoặc xử lý yêu cầu:** trường hợp cần kiểm tra danh tính, đại diện hay đồng bộ; tránh cho phép sớm khi chưa đủ căn cứ.

**Trạng thái từ chối và chưa từng được hỏi không đồng nhất**, nhưng trong hoạt động bắt buộc cần consent, cả hai không nên được hiểu là đã cho phép.

### 7.2. Vòng đời minh họa

~~~mermaid
stateDiagram-v2
    [*] --> NotGranted: Chưa có consent phù hợp
    NotGranted --> Granted: Người có thẩm quyền chủ động đồng ý
    NotGranted --> Declined: Từ chối
    Declined --> Granted: Chủ động thay đổi lựa chọn hợp lệ
    Granted --> Withdrawn: Rút lại
    Withdrawn --> Granted: Đồng ý mới hợp lệ
    Granted --> NeedsReview: Mục đích / thông tin / căn cứ thay đổi
    NeedsReview --> Granted: Hoàn tất điều kiện và lựa chọn cần thiết
    NeedsReview --> NotGranted: Chưa đủ điều kiện xử lý tiếp
~~~

Sơ đồ là **mô hình triển khai tham khảo**, không phải một máy trạng thái pháp lý áp dụng nguyên trạng. Một hoạt động có thể phải dừng ngay khi trạng thái rút lại có hiệu lực, trong khi việc xử lý bản sao và yêu cầu xóa có lịch riêng.

### 7.3. Consent nên gắn với mục đích, không chỉ tài khoản

Nếu chỉ lưu một trường **consent=true** trên người dùng, hệ thống không biết người đó đã đồng ý bản tin, phân tích hành vi hay chia sẻ cho đối tác.

Một đơn vị lựa chọn minh họa có thể được xác định bằng:

- **Subject:** người mà dữ liệu liên quan đến.
- **Purpose:** mục đích cụ thể được đánh giá.
- **Controller/recipient context:** tổ chức hoặc phạm vi bên nhận liên quan.
- **Notice/version:** thông tin hiển thị khi người dùng đưa ra lựa chọn.
- **Action/time:** chấp nhận, từ chối, rút lại và thời điểm.
- **Current state:** trạng thái được áp dụng khi xử lý.
- **Actor/authority:** ai thao tác, có căn cứ đại diện hay không khi phù hợp.

Một người có thể đồng ý mục đích A nhưng từ chối B. Một lựa chọn hôm nay có thể thay thế lựa chọn trước đó, nhưng **lịch sử quyết định** cần được bảo vệ và lưu ở mức cần thiết để chứng minh trạng thái tại từng thời điểm.

## 8. Thiết kế lưu bằng chứng và trạng thái consent

### 8.1. Mẫu dữ liệu minh họa

~~~yaml
consent_decision:
  decision_id: cd_2026_00042
  subject_id: learner_742
  actor_id: learner_742
  authority_type: self
  purpose_id: optional_course_newsletter
  processing_scope:
    data_categories:
      - contact_email
    action:
      - send_course_marketing_email
  notice:
    version_id: privacy_notice_v3
    language: vi
    content_reference: controlled_notice_archive
  action: granted
  recorded_at: 2026-11-30T02:00:00Z
  channel: authenticated_privacy_center
  effective_state: granted
  validation:
    status: accepted_by_policy_engine
    policy_version: consent_policy_v5
  evidence_retention_ref: approved_consent_audit_schedule
~~~

Đây là **cấu trúc minh họa**. Nó không chứng minh rằng hành động nêu trên hợp lệ trong trường hợp thật, cũng không tự đưa ra thời hạn lưu được phép. Hệ thống cần bảo vệ định danh, dấu thời gian, bằng chứng và nội dung phiên bản thông báo, đồng thời xem xét **tối thiểu hóa** dữ liệu chứng cứ.

### 8.2. Ghi sự kiện thay đổi và tính trạng thái hiện tại

Một mô hình có thể lưu **sự kiện theo trình tự** (granted, declined, withdrawn, review_required) và một **trạng thái hiện tại** phục vụ kiểm tra nhanh. Nhưng phải đảm bảo:

- Mỗi sự kiện gắn đúng chủ thể, mục đích và người thao tác.
- Có thứ tự đáng tin cậy để tránh sự kiện đồng ý cũ ghi đè việc rút lại mới.
- Bản ghi không thể bị sửa tùy tiện bởi hệ thống hoặc nhân viên không có quyền.
- Các hệ thống tiêu thụ biết phiên bản trạng thái và hành động cần thực hiện.
- Đồng bộ sự kiện phải có cơ chế xử lý lỗi, retry và kiểm tra nhất quán.
- Khi chưa rõ trạng thái trong hoạt động phụ thuộc consent, hệ thống không mặc định “cho phép”.

**Không nên** lưu toàn bộ bản sao giấy tờ tùy thân chỉ để xác nhận một công tắc của người đã đăng nhập khi có cách chứng minh phù hợp và ít thu thập hơn.

### 8.3. Quy trình đồng bộ tham khảo

~~~mermaid
flowchart TD
    UI["Người dùng thay đổi lựa chọn"] --> AUTH["Xác minh người thao tác và mục đích"]
    AUTH --> VALID["Kiểm tra điều kiện và phạm vi"]
    VALID --> STORE[("Kho quyết định consent")]
    STORE --> EVENT["Phát sự kiện cập nhật trạng thái"]
    EVENT --> API["API / dịch vụ nghiệp vụ"]
    EVENT --> SDK["Điều khiển SDK / phân tích"]
    EVENT --> CRM["Danh sách tiếp thị / thông báo"]
    EVENT --> VENDOR["Bên nhận có liên quan khi áp dụng"]
    API --> AUDIT["Kiểm chứng trạng thái thực thi"]
    SDK --> AUDIT
    CRM --> AUDIT
    VENDOR --> AUDIT
    AUDIT --> REPORT["Trạng thái hoàn thành / ngoại lệ xử lý"]
~~~

Dữ liệu lựa chọn chỉ cần đến **những dịch vụ liên quan**. Không nên phát toàn bộ hồ sơ cá nhân qua bus sự kiện nếu chỉ cần mã chủ thể, mã mục đích và trạng thái.

## 9. Áp dụng trạng thái consent tại thời điểm xử lý

### 9.1. Đừng chỉ kiểm tra ở giao diện

Việc ẩn nút sau khi người dùng từ chối **không ngăn** tác vụ chạy nền, SDK, job ETL hoặc nhà cung cấp tiếp tục xử lý. Kiểm tra cần được triển khai tại nơi dữ liệu thật sự được thu, tạo, gửi hoặc dùng.

Ví dụ, nếu người dùng từ chối phân tích hành vi tùy chọn thuộc phạm vi bắt buộc consent, ứng dụng không nên khởi tạo SDK thu thập cho mục đích đó trước khi xác định trạng thái hợp lệ.

### 9.2. Mã giả kiểm tra mục đích

~~~text
function mayProcessPersonalData(subject, purpose, action, dataScope, now):
    policy = lookupApprovedProcessingPolicy(purpose)

    if policy is missing:
        return REVIEW

    if not policy.permits(action, dataScope):
        return DENY

    if policy.requiresConsent:
        decision = getCurrentValidConsent(subject, purpose, now)
        if decision is missing or decision.state != GRANTED:
            return DENY

    if otherApplicableRestrictionsBlock(subject, purpose, action):
        return DENY_OR_REVIEW

    return AUTHORIZE_SCOPED_PROCESSING
~~~

**Điều kiện policy.requiresConsent không thể do client tự chọn.** Nó phải được cấu hình từ đánh giá cơ sở xử lý theo luật áp dụng. Mã giả không thay thế việc xác định trường hợp nào cần consent, quyền phản đối/hạn chế, dữ liệu nhạy cảm hoặc những điều kiện pháp lý khác.

### 9.3. Đồng bộ và xử lý bất đồng trạng thái

Tình huống: người dùng rút lại lúc 09:00, nhưng một job gửi thông báo đã đọc bản đồng ý cũ lúc 08:59 và sẽ chạy lúc 09:05.

Thiết kế cần xác định:

1. **Điểm kiểm tra cuối** trước hành vi như gửi email hoặc truyền dữ liệu.
2. Cách đồng bộ trạng thái mới đến hàng đợi, scheduler và worker.
3. Cơ chế hủy, dừng hoặc lọc tác vụ đã xếp hàng.
4. Xử lý lỗi mạng và trạng thái chưa rõ, không coi mất kết nối là được phép.
5. Nhật ký tối thiểu thể hiện sự kiện xử lý và lỗi để khắc phục.
6. Quy tắc xử lý sự kiện đến sai thứ tự và kiểm tra phiên bản.

Không nên hứa việc đồng bộ “tức thì trên mọi hệ thống” nếu kiến trúc không có khả năng đó. Cần thiết kế mục tiêu vận hành, biện pháp trong thời gian chuyển trạng thái và xử lý sự cố phù hợp mức rủi ro/luật áp dụng.

### 9.4. Không áp dụng consent như một bộ lọc sau khi đã thu quá mức

Nếu hệ thống thu sự kiện hành vi trước rồi mới xóa bản ghi khi nhận thấy người dùng đã từ chối, có thể đã phát sinh xử lý trái với phạm vi lựa chọn. Cần **chặn ở điểm thu hoặc trước xử lý liên quan**, không chỉ lọc dữ liệu đầu ra.

## 10. Rút lại đồng ý: hiểu đúng hậu quả

**Rút lại** là một phần thiết yếu của quản lý consent khi quyền này áp dụng. Người dùng cần biết điều gì sẽ dừng, điều gì có thể tiếp tục trên cơ sở khác được xác định hợp lệ và dữ liệu đã thu trước đó sẽ được xử lý thế nào.

### 10.1. Bốn câu hỏi sau khi rút lại

1. **Mục đích nào dừng?** Ví dụ: không gửi thêm bản tin khóa học mới.
2. **Hệ thống nào phải nhận tín hiệu?** API gửi, danh sách email, job lịch, SDK, đối tác.
3. **Dữ liệu và bản sao cũ được xử lý ra sao?** Cần xem mục đích, căn cứ khác hợp lệ, nghĩa vụ lưu giữ, lịch xóa và quyền cụ thể.
4. **Người dùng nhận xác nhận gì?** Trạng thái mới, tác động tới chức năng tùy chọn và kênh yêu cầu quyền liên quan.

### 10.2. Rút lại không phải nút “xóa toàn bộ tài khoản”

Ví dụ, A rút lại đồng ý nhận email tiếp thị. Tổ chức cần dừng xử lý cho mục đích đó theo điều kiện áp dụng, nhưng có thể vẫn cần giữ thông tin giao dịch hoặc tiến độ hợp lệ để vận hành khóa học và đáp ứng nghĩa vụ liên quan. Ngược lại, không thể dùng nhu cầu lưu chứng từ để tiếp tục gửi quảng cáo trái với trạng thái mới.

**Không nên âm thầm chuyển căn cứ xử lý** sau khi A rút lại chỉ để duy trì chính hoạt động mà người dùng đã kiểm soát bằng consent; các cơ sở và mục đích cần được xác định đúng từ đầu, không lợi dụng để né tránh quyền.

### 10.3. Giữ bằng chứng đã rút lại bao lâu?

Bằng chứng lựa chọn có thể cần để chứng minh đã dừng hoạt động, giải quyết tranh chấp hoặc thực hiện nghĩa vụ. Tuy nhiên, cũng là dữ liệu cá nhân của người dùng và cần có **mục đích, quyền truy cập, lịch giữ và xóa phù hợp**. Không tự động giữ toàn bộ lịch sử lựa chọn vô hạn.

## 11. Consent khi mục đích thay đổi

Một consent hợp lệ cho mục đích A không mặc nhiên bao trùm mục đích B.

Ví dụ, người học chấp thuận nhận **email về khóa học mới**, nhưng nền tảng sau đó muốn chia sẻ lịch sử tiến độ với một đơn vị quảng cáo để cá nhân hóa chiến dịch. Việc chia sẻ và cá nhân hóa là những hoạt động khác với gửi bản tin qua email.

Quy trình nên:

1. Nhận diện mục đích hoặc phạm vi xử lý mới.
2. Đối chiếu thông tin và bằng chứng lựa chọn ban đầu.
3. Đánh giá mối liên hệ, tính phù hợp, cơ sở xử lý, rủi ro và quyền theo luật áp dụng.
4. Xác định có cần cung cấp thông tin mới và lấy lựa chọn/consent mới hay không.
5. Cập nhật phiên bản thông tin, cấu hình hệ thống, người nhận và lịch giữ.
6. Chỉ triển khai trong phạm vi và điều kiện đã được chấp thuận.
7. Ghi nhận quyết định và kích hoạt rà soát lại nếu hoạt động tiếp tục thay đổi.

**Không tự coi việc sửa chính sách quyền riêng tư là sự đồng ý mới**, nhất là nếu người dùng chưa được đưa ra lựa chọn thích hợp cho việc xử lý mở rộng.

## 12. Tình huống đặc biệt: trẻ em, người đại diện, dữ liệu nhạy cảm

### 12.1. Trẻ em và người chưa thành niên

Tùy luật áp dụng, một số hoạt động liên quan đến trẻ em có thể cần điều kiện riêng về **độ tuổi, khả năng tự quyết, vai trò cha mẹ/người giám hộ hoặc người đại diện**, cách cung cấp thông tin và việc đánh giá lợi ích của trẻ.

Không có một ngưỡng tuổi hoặc công thức chung đúng cho mọi quốc gia và mọi loại dữ liệu. Một phụ huynh trả học phí không tự động có quyền chấp thuận mọi hoạt động lập hồ sơ, quảng cáo hoặc chia sẻ dữ liệu của trẻ.

Câu hỏi thiết kế:

- Ai có thẩm quyền đưa ra lựa chọn trong **hoàn cảnh, tuổi và hoạt động** này?
- Dữ liệu gì được thu, có tạo nhãn suy diễn về trẻ không?
- Có thể đạt mục đích mà không theo dõi quá mức không?
- Trẻ có quyền được giải thích hoặc tham gia quyết định phù hợp không?
- Làm sao xác minh thẩm quyền mà không thu quá nhiều giấy tờ?
- Khi vai trò đại diện thay đổi, lựa chọn cũ có còn hiệu lực không?

### 12.2. Người được ủy quyền

**Đại diện hoặc ủy quyền** và **sự đồng ý cho hoạt động xử lý** là hai lớp riêng:

- Cần xác minh **người thao tác** có thẩm quyền đưa ra lựa chọn thay chủ thể cho đúng mục đích không.
- Cần xác minh **nội dung consent** có đáp ứng điều kiện áp dụng không.
- Quyền “xem tiến độ” được ủy quyền không tự bao gồm quyền “đồng ý chia sẻ cho quảng cáo”.
- Nếu thẩm quyền hết hiệu lực, quyền thao tác trong tương lai phải được xem xét lại.

Không nên coi việc một người biết mật khẩu của chủ thể dữ liệu là bằng chứng người đó được quyền đồng ý thay.

### 12.3. Dữ liệu hoặc hoạt động nhạy cảm

Khi xử lý dữ liệu có tính nhạy cảm, suy diễn thuộc tính nhạy cảm, theo dõi liên tục hoặc quyết định tự động có tác động lớn, các quy định có thể đặt ra **điều kiện đồng ý và biện pháp bổ sung**, hoặc giới hạn hoạt động ngay cả khi có consent.

Ví dụ, dự đoán tình trạng sức khỏe từ thời gian học trực tuyến có thể sai và gây tác động riêng tư. Không thể chỉ dựa vào một checkbox chung rồi cho phép suy diễn và dùng nhãn đó để phân biệt đối xử.

### 12.4. Quan hệ phụ thuộc hoặc mất cân bằng quyền lực

Trong bối cảnh người lao động, người học phụ thuộc điểm số/quyền truy cập hoặc người cần trợ giúp, phải xem xét **khả năng thực sự từ chối và hậu quả khi từ chối**. Nếu sự đồng ý không thể tự nguyện trong bối cảnh đó, tổ chức không nên dùng nút bấm để che lấp vấn đề.

## 13. Ví dụ xuyên suốt: cài đặt quyền riêng tư trên nền tảng học tập

Giả sử nền tảng có bốn hoạt động:

- **A — Tiến độ và chứng chỉ:** ghi trạng thái bài học để vận hành dịch vụ.
- **B — Bản tin khóa học:** gửi email giới thiệu nội dung học mới.
- **C — Gợi ý học liệu cá nhân hóa:** dùng sự kiện học để đưa ra đề xuất tùy chọn.
- **D — Chia sẻ hành vi với đối tác quảng cáo:** chuyển một số dữ liệu liên quan người học ra bên ngoài để phân nhóm quảng cáo.

Đây là **tình huống giả định**. Tổ chức phải xác định cơ sở xử lý, quyền lựa chọn và điều kiện cho **từng hoạt động** theo pháp luật áp dụng, thay vì kết luận tất cả đều dựa vào consent.

### 13.1. Ma trận quyết định theo mục đích

| Hoạt động | Vì sao có dữ liệu? | Câu hỏi về consent/lựa chọn | Rủi ro nổi bật |
| --- | --- | --- | --- |
| A: Tiến độ | Hiển thị kết quả và cấp chứng chỉ. | Cần xác định cơ sở phù hợp; không tự gộp với mục đích tùy chọn. | Ghi thừa, lộ điểm, lưu quá hạn. |
| B: Bản tin | Người học muốn biết khóa học mới. | Nếu dựa vào consent, có lựa chọn chủ động và rút lại rõ ràng không? | Tiếp tục gửi sau từ chối, danh sách email bên thứ ba. |
| C: Gợi ý cá nhân | Đề xuất bài phù hợp từ lịch sử. | Cần đánh giá phạm vi dữ liệu, cơ sở, minh bạch, quyền và hệ quả; consent có thích hợp không? | Theo dõi vi mô, kết quả suy diễn sai. |
| D: Quảng cáo đối tác | Nhắm mục tiêu hoặc đo hiệu quả quảng cáo. | Mục đích và bên nhận khác; cần đánh giá điều kiện phù hợp, lựa chọn, hợp đồng và chia sẻ. | Hồ sơ hành vi, mất kiểm soát, liên kết nhiều nguồn. |

### 13.2. Thiết kế giao diện minh họa

~~~text
CÀI ĐẶT QUYỀN RIÊNG TƯ

[ ] Nhận bản tin về khóa học mới qua email
    Dùng email của tôi để gửi giới thiệu khóa học.
    Có thể tắt tại đây theo điều kiện áp dụng.

[ ] Cho phép gợi ý học liệu cá nhân hóa
    Dùng những sự kiện học tập được mô tả để đề xuất bài.
    Xem thông tin về dữ liệu và kết quả suy diễn.

[ ] Cho phép chia sẻ dữ liệu được mô tả với đối tác
    cho mục đích quảng cáo cá nhân hóa
    Xem danh sách bên nhận và thông tin chi tiết.

[Xem thông tin quyền riêng tư]  [Lưu lựa chọn]
~~~

Biểu mẫu trên **không phải mẫu pháp lý có thể sao chép nguyên trạng**. Những lựa chọn nào cần cơ chế consent, cần mức mô tả nào và có được chấp nhận qua công tắc thông thường không phải đánh giá theo luật và triển khai thực tế. Không được tự triển khai một luồng nếu việc xử lý chưa có điều kiện hợp lệ.

### 13.3. Bốn tình huống kiểm thử quan trọng

**Tình huống 1 — Chưa tương tác:** trước khi có lựa chọn hợp lệ cho mục đích dựa trên consent, SDK và API liên quan chưa được thực hiện xử lý đòi consent.

**Tình huống 2 — Từ chối:** người dùng vẫn có thể dùng chức năng không phụ thuộc vào mục đích tùy chọn theo điều kiện áp dụng; hệ thống không tạo dữ liệu hoặc chia sẻ cho mục đích bị từ chối.

**Tình huống 3 — Đồng ý một mục đích:** B được bật, C và D bị tắt. Việc B được cho phép **không tự mở** C và D.

**Tình huống 4 — Rút lại sau khi đã đồng ý:** các nguồn phát sinh và hệ thống nhận tín hiệu đúng; job đã lên lịch được xử lý theo quy tắc; hệ thống ghi nhận trạng thái mới và xem xét dữ liệu/bản sao đã có theo quyền và điều kiện liên quan.

### 13.4. Kiểm tra kết quả từ đầu đến cuối

~~~mermaid
flowchart LR
    USER["Học viên"] -->|"Thay đổi lựa chọn"| PORTAL["Trang cài đặt"]
    PORTAL -->|"Xác minh, ghi trạng thái"| CONSENT[("Kho quyết định")]
    CONSENT -->|"Thông điệp cập nhật"| RULES["Bộ kiểm tra quyền xử lý"]
    RULES --> EMAIL["Dịch vụ bản tin"]
    RULES --> RECO["Hệ thống gợi ý"]
    RULES --> ADS["Tích hợp quảng cáo"]
    EMAIL --> CHECK["Kiểm tra thực thi"]
    RECO --> CHECK
    ADS --> CHECK
~~~

Sơ đồ tập trung vào **quy trình quản trị lựa chọn**, không có nghĩa cho phép cả ba mục đích. Mỗi luồng chỉ được kích hoạt khi đã có cơ sở và điều kiện phù hợp, trong đó consent là một khả năng cần đánh giá.

## 14. Consent, cookie, SDK và chia sẻ với bên thứ ba

Một số nền tảng dùng cookie, local storage, SDK đo lường hoặc pixel để ghi hành vi. Tùy quy định và loại công nghệ, các hoạt động truy cập thiết bị/thu dữ liệu có thể chịu **yêu cầu riêng về thông tin và lựa chọn**, bên cạnh các quy tắc bảo vệ dữ liệu cá nhân.

Cần phân biệt:

- **Lưu hoặc đọc thông tin trên thiết bị** có thể đặt ra điều kiện riêng trong một số khu vực pháp lý.
- **Xử lý dữ liệu cá nhân nhận được** còn chịu yêu cầu về mục đích, căn cứ, quyền và lưu giữ.
- Một công cụ được gọi là “analytics” không tự chứng minh nó thiết yếu hoặc miễn yêu cầu lựa chọn.
- Việc SDK có khả năng hỗ trợ “consent mode” không thay thế kiểm tra rằng **dữ liệu thực tế có được gửi trước sự đồng ý phù hợp hay không**.

### 14.1. Đánh giá một SDK trước khi sử dụng

| Câu hỏi | Vì sao cần |
| --- | --- |
| SDK gửi những trường và định danh nào? | Phát hiện thu thập vượt mục đích hoặc kết hợp tài khoản. |
| SDK khởi chạy lúc nào? | Tránh xử lý trước khi điều kiện hợp lệ được đáp ứng. |
| Ai nhận và dùng dữ liệu vào việc gì? | Rà soát chia sẻ, hợp đồng và mục đích của bên nhận. |
| Có chế độ giảm dữ liệu hoặc tắt mục đích không? | Thực thi lựa chọn và tối thiểu hóa. |
| Có log, retry, hàng đợi hoặc cache không? | Xem xét tồn tại dữ liệu sau khi người dùng thay đổi lựa chọn. |
| Khi rút lại, điều gì dừng và điều gì còn được giữ? | Xác định đường tác động và lịch xử lý bản sao. |
| Có vị trí xử lý hoặc bên nhận khác không? | Đánh giá điều kiện chuyển giao theo luật áp dụng. |

**Không nên chỉ dựa vào tài liệu quảng cáo của nhà cung cấp.** Cần đối chiếu cấu hình, hành vi thực tế và điều kiện hợp đồng, đồng thời ghi nhận các điểm chưa được xác minh.

## 15. Consent trong quản lý chia sẻ, lưu giữ và xóa dữ liệu

Một quyết định consent có thể ảnh hưởng **nhiều hệ thống và dữ liệu phát sinh**. Khi thiết kế, nên nối consent với **data flow map**, **danh mục dữ liệu** và **data lineage**.

| Giai đoạn | Câu hỏi kiểm soát |
| --- | --- |
| **Xác định mục đích** | Mỗi hoạt động có mục đích cụ thể và cơ sở xử lý nào? |
| **Thu thập** | Dữ liệu nào cần, thu khi nào, có điều kiện lựa chọn cần đáp ứng trước không? |
| **Tạo dữ liệu** | Có tạo đặc trưng, hồ sơ, nhãn hoặc dự đoán mới thuộc phạm vi lựa chọn không? |
| **Thông báo** | Người dùng hiểu và tìm lại thông tin họ đã được xem không? |
| **Sử dụng** | Bộ xử lý có kiểm tra trạng thái đúng mục đích tại thời điểm dùng không? |
| **Chia sẻ** | Bên nhận nào phụ thuộc lựa chọn; hợp đồng và luồng thông báo thay đổi ra sao? |
| **Lưu giữ** | Dữ liệu nguồn và bằng chứng consent có lịch giữ riêng, hợp lệ không? |
| **Đính chính** | Dữ liệu nguồn sai làm kết quả suy diễn sai; ai cập nhật? |
| **Rút lại/xóa** | Luồng nào dừng, dữ liệu nào cần xem xét xóa/hạn chế, ngoại lệ nào áp dụng? |
| **Đánh giá** | Có rủi ro cưỡng ép, gian lận, kết quả sai, chia sẻ hoặc mất khả năng thực hiện quyền không? |

### 15.1. Khi có bản sao lưu

Sao lưu có thể giữ trạng thái consent cũ. Sau khi khôi phục hệ thống từ bản sao, cần có cách **tái áp dụng những lựa chọn mới hơn** và tránh hệ thống thực hiện hành vi dựa trên trạng thái đã hết hiệu lực.

Ví dụ, B đã rút lại đồng ý nhận bản tin trước khi sao lưu của tuần trước được phục hồi. Hệ thống không được chỉ đọc bản snapshot cũ rồi tự khôi phục B thành đã đồng ý; phải đối chiếu với nguồn quyết định đáng tin cậy hoặc có cơ chế phục hồi trạng thái phù hợp.

### 15.2. Bằng chứng consent cũng là dữ liệu cá nhân

Lịch sử lựa chọn có thể chứa định danh, thời gian, kênh tương tác và dữ liệu về người đại diện. Cần **giới hạn mục đích truy cập, bảo mật, lưu giữ và loại bỏ**; không nên dùng chính lịch sử consent để xây hồ sơ tiếp thị mới nếu không có căn cứ phù hợp.

### 15.3. Đừng trộn consent với yêu cầu xóa

Khi người dùng rút lại consent và đồng thời yêu cầu xóa, cần mở hoặc liên kết **hai loại xử lý**: dừng mục đích dựa vào consent và đánh giá yêu cầu xóa theo quyền, phạm vi và ngoại lệ áp dụng. Gộp chúng thành một cờ dễ dẫn đến việc xóa quá mức hoặc tiếp tục dùng dữ liệu không còn điều kiện.

## 16. Rủi ro và dấu hiệu triển khai sai

### 16.1. Consent “trang trí”

Ứng dụng hiển thị nút tắt phân tích nhưng SDK vẫn gửi toàn bộ sự kiện. Người dùng bị tạo cảm giác đã kiểm soát dữ liệu, trong khi xử lý thực tế không thay đổi.

**Khắc phục:** kiểm thử luồng mạng và hệ thống nhận trước/sau lựa chọn trong phạm vi quyền và môi trường phù hợp, chặn ở điểm thu, ghi nhận và xử lý sai lệch.

### 16.2. Consent bị làm mới ngoài ý muốn

Tài khoản vừa đăng nhập trên thiết bị khác thì trạng thái đồng ý được đặt về mặc định bật, ghi đè lựa chọn đã rút lại.

**Khắc phục:** dùng trạng thái chủ thể/mục đích nhất quán; phân biệt cài đặt cục bộ và quyết định hiệu lực; không coi việc đổi thiết bị là đồng ý mới.

### 16.3. Quyền đồng ý của người khác

Người có quyền xem tiến độ của trẻ hoặc người được ủy quyền nhận chứng chỉ có thể nhìn thấy nút đồng ý thay chủ thể và bật tùy chọn quảng cáo.

**Khắc phục:** phân biệt vai trò, kiểm tra thẩm quyền theo hành động và mục đích; không suy quyền đồng ý từ quyền đọc dữ liệu.

### 16.4. Sự đồng ý không bao phủ mục đích mới

Bản tin đang dùng email được mở rộng thành phân tích hành vi và chia sẻ với bên quảng cáo, nhưng hệ thống giữ nguyên trạng thái đồng ý cũ.

**Khắc phục:** quy trình xem xét thay đổi mục đích, phiên bản thông báo và đánh giá việc cần lấy lựa chọn mới trước khi mở rộng hoạt động.

### 16.5. Rút lại nhưng dữ liệu tiếp tục đi qua job nền

Một tác vụ đã lên lịch trước khi rút lại tiếp tục xuất dữ liệu cho bên nhận vài giờ sau.

**Khắc phục:** kiểm tra trạng thái ngay trước xử lý có điều kiện, truyền sự kiện rút lại, hủy/kiểm tra tác vụ đã xếp hàng và xử lý lỗi đồng bộ.

### 16.6. Ghi chứng cứ quá mức

Để chứng minh consent, hệ thống lưu toàn bộ địa chỉ IP, ảnh giấy tờ, dấu vân tay thiết bị và bản ghi chi tiết không thời hạn dù không có nhu cầu được xác minh.

**Khắc phục:** thiết kế bằng chứng tối thiểu, liên kết đến thông báo được kiểm soát, hạn chế quyền xem và lịch giữ phù hợp.

## 17. Đánh giá tác động quyền riêng tư đối với hệ thống consent

Một hệ thống consent có thể bản thân nó trở thành **điểm tập trung dữ liệu nhạy cảm về lựa chọn và hoạt động của người dùng**, đồng thời quyết định dữ liệu được gửi đi đâu. Vì vậy cần xem xét tác động khi thiết kế, nhất là với:

- Nhóm dữ liệu nhạy cảm hoặc người cần được bảo vệ đặc biệt.
- Quy mô người dùng lớn, nhiều bên nhận hoặc nhiều vùng xử lý.
- Theo dõi hành vi liên tục, lập hồ sơ hoặc dự đoán có thể gây hệ quả đáng kể.
- Tự động hóa quyết định dựa trên trạng thái consent mà khó kiểm chứng.
- Hệ thống đồng bộ phức tạp, có nhiều cache, job nền hoặc đường truyền đối tác.
- Nguy cơ thao túng giao diện, cưỡng ép lựa chọn, tài khoản bị chiếm quyền.
- Trường hợp dữ liệu đã được chuyển đi khó thu hồi hoặc khó thực hiện quyền.

### 17.1. Khung câu hỏi PIA/DPIA

| Mục đánh giá | Câu hỏi |
| --- | --- |
| **Mục đích** | Những xử lý nào phụ thuộc consent, mục đích có cụ thể không? |
| **Cơ sở/điều kiện** | Đã xác minh luật áp dụng và các yêu cầu đối với hoạt động cụ thể chưa? |
| **Tự nguyện/minh bạch** | Người dùng có lựa chọn thực chất, hiểu nội dung và hậu quả không? |
| **Quyền lực/nhóm dễ tổn thương** | Có trẻ em, người cần đại diện hoặc hoàn cảnh phụ thuộc không? |
| **Dữ liệu được thu** | Có thể dùng ít loại, ít chi tiết hoặc ít thời gian hơn không? |
| **Thực thi** | Trạng thái có chặn đúng API, SDK, job và đối tác không? |
| **Thay đổi/rút lại** | Có thể thực hiện và đồng bộ tin cậy, tránh trạng thái cũ không? |
| **Lưu giữ/xóa** | Bằng chứng, dữ liệu nguồn, kết quả suy diễn và bản sao được xử lý ra sao? |
| **Sự cố/kiểm toán** | Có phát hiện luồng sai trạng thái và khắc phục được không? |
| **Rủi ro còn lại** | Ai phê duyệt, biện pháp nào cần bổ sung, khi nào rà soát lại? |

PIA/DPIA có bắt buộc hay không, ngưỡng và trình tự như thế nào phải căn cứ **pháp luật, quy mô và hoàn cảnh thực tế**. Bảng là công cụ học tập, không thay thế đánh giá chuyên môn.

## 18. Các câu hỏi luyện tập

### Tình huống A — “Nhấn tiếp tục là đồng ý”

Trang học tập hiển thị dòng: “Tiếp tục dùng website nghĩa là bạn đồng ý mọi việc theo dõi hành vi để quảng cáo”, không có nút từ chối rõ ràng. Hệ thống khởi động SDK quảng cáo ngay khi trang mở.

**Câu hỏi:** Những điều gì cần được xem xét?

**Gợi ý:** Tính tự nguyện, cụ thể, được thông tin và hành động thể hiện ý chí theo luật áp dụng; SDK có xử lý trước lựa chọn phù hợp không; việc gộp các mục đích và người nhận có hợp lệ không; khả năng từ chối/rút lại và kiểm soát kỹ thuật.

### Tình huống B — Đăng ký học đồng nghĩa nhận quảng cáo?

Học viên tạo tài khoản để làm bài thi cuối khóa. Mục nhận thông tin khóa học mới đã được đánh dấu sẵn trong biểu mẫu và không thể bỏ chọn.

**Câu hỏi:** Có thể dùng đây làm bằng chứng consent cho quảng cáo không?

**Gợi ý:** Không thể coi như bằng chứng đủ. Cần xem sự tự nguyện, cách thể hiện ý chí, khả năng tách mục đích và điều kiện pháp lý. Việc đăng ký học không tự động mở rộng sang tiếp thị.

### Tình huống C — Một lựa chọn cho ba mục đích

Ứng dụng có một công tắc “Cá nhân hóa tốt hơn”, bật đồng thời bản tin, gợi ý học liệu và chia sẻ dữ liệu cho đối tác quảng cáo.

**Câu hỏi:** Thiết kế cần sửa thế nào?

**Gợi ý:** Giải thích từng mục đích cụ thể, cân nhắc phân tách lựa chọn, xem rõ người nhận, dữ liệu, hệ quả và căn cứ áp dụng; thực thi riêng từng luồng. Không đủ chỉ thay nhãn công tắc nếu hệ thống vẫn áp dụng một quyết định cho mọi hoạt động.

### Tình huống D — Rút lại đồng ý nhưng job vẫn gửi

Học viên tắt bản tin lúc 09:00. Một job được lên lịch từ trước đã gửi email lúc 09:10 do chỉ lấy danh sách đăng ký tại 08:00.

**Câu hỏi:** Thiếu kiểm soát nào?

**Gợi ý:** Kiểm tra trạng thái tại thời điểm hành động, đồng bộ với scheduler, xử lý tác vụ xếp hàng, phiên bản dữ liệu và lỗi cập nhật. Cần sửa kiến trúc và kiểm chứng kịch bản rút lại.

### Tình huống E — Một mục đích có căn cứ khác

Học viên từ chối bản tin quảng cáo và yêu cầu xóa mọi tiến độ học, kể cả hồ sơ cần lưu theo nghĩa vụ hợp lệ nếu có.

**Câu hỏi:** Có nên xử lý tất cả bằng một cờ consent=false không?

**Gợi ý:** Không. Tách mục đích tiếp thị, dữ liệu tiến độ và yêu cầu xóa; xem cơ sở xử lý từng hoạt động, quyền, ngoại lệ và lịch giữ theo quy định. Không dùng nghĩa vụ giữ để tiếp tục tiếp thị và không tự hứa xóa mọi bản ghi vô điều kiện.

### Tình huống F — Phụ huynh đồng ý thay trẻ

Một người tự khai là phụ huynh của học viên chưa thành niên, muốn bật việc chia sẻ toàn bộ hành vi học tập với đối tác tiếp thị. Người đó biết email của trẻ nhưng chưa có xác minh thẩm quyền.

**Câu hỏi:** Có đủ điều kiện để cho phép không?

**Gợi ý:** Chưa thể kết luận. Phải xem điều kiện pháp lý về trẻ, vai trò người đại diện, quyền và lợi ích của trẻ, phạm vi hoạt động, dữ liệu và bên nhận; xác minh thẩm quyền theo cách phù hợp, hạn chế thu bằng chứng quá mức và không cho phép trước khi đủ điều kiện.

### Tình huống G — Bằng chứng chỉ có “true”

Khi kiểm tra lịch sử, nhóm chỉ thấy một trường “consent=true”, không biết màn hình nào đã hiển thị, mục đích nào, ai thực hiện hay người dùng có rút lại chưa.

**Câu hỏi:** Hệ thống thiếu gì?

**Gợi ý:** Thiếu mô hình consent theo mục đích, sự kiện trạng thái và thời điểm, phiên bản thông tin, người thao tác và cách xử lý thay đổi. Cần thiết kế bằng chứng vừa đủ và kiểm tra cả tính hợp lệ của giao diện.

## 19. Danh sách kiểm tra trước khi triển khai

- [ ] Đã xác định từng **mục đích xử lý** và cơ sở/điều kiện áp dụng, không mặc định tất cả cần consent.
- [ ] Mục đích, dữ liệu, người nhận và hậu quả quan trọng được giải thích phù hợp ở điểm lựa chọn.
- [ ] Đã xem xét tính tự nguyện, tính cụ thể, cách thể hiện ý chí và yêu cầu chứng minh consent theo luật áp dụng.
- [ ] Người dùng có thể từ chối những mục đích tùy chọn theo cách không bị thao túng hoặc gây nhầm lẫn.
- [ ] Consent được phân tách theo mục đích và phạm vi cần thiết; không dùng cờ chung cho mọi hoạt động.
- [ ] Cơ chế thay đổi/rút lại rõ ràng và được thực thi tại các hệ thống liên quan.
- [ ] Có cách xử lý trạng thái chưa rõ, sự kiện đến sai thứ tự, đồng bộ thất bại và tác vụ đã lên lịch.
- [ ] Chức năng dựa trên consent không thu hoặc xử lý dữ liệu trước khi đáp ứng điều kiện được yêu cầu.
- [ ] Đã kiểm thử các trường hợp **chưa lựa chọn, từ chối, đồng ý, thay đổi, rút lại và phục hồi từ backup**.
- [ ] Cơ chế kỹ thuật tách quyền truy cập nghiệp vụ khỏi quyền đưa ra lựa chọn thay chủ thể dữ liệu.
- [ ] Có đánh giá riêng cho trẻ em, người đại diện, dữ liệu nhạy cảm và tác động đáng kể nếu liên quan.
- [ ] Đã rà soát SDK, cookie/công nghệ thiết bị, nhà cung cấp và luồng chia sẻ phù hợp.
- [ ] Ghi nhận bằng chứng tối thiểu, bảo vệ nhật ký và có lịch giữ theo mục đích.
- [ ] Dữ liệu nguồn, kết quả suy diễn, cache, log, bản xuất và đối tác có đường xem xét xóa/hạn chế khi cần.
- [ ] Có quy trình xem xét lại khi **mục đích, bên nhận, loại dữ liệu, tác động hoặc phiên bản thông tin** thay đổi.
- [ ] Có PIA/DPIA và biện pháp giảm thiểu nếu rủi ro hoặc quy định áp dụng đòi hỏi.
- [ ] Kết quả kiểm tra và người chịu trách nhiệm được lưu ở mức cần thiết để có thể đánh giá lại.

## 20. Tổng kết

**Consent** là một cách cá nhân thể hiện chấp thuận đối với hoạt động xử lý dữ liệu cá nhân **trong phạm vi và điều kiện xác định**, khi đây là cơ sở được sử dụng và đáp ứng yêu cầu của luật áp dụng. Nó **không phải** đồng nghĩa với việc đã đọc chính sách quyền riêng tư, chấp nhận điều khoản sử dụng, cấp quyền kỹ thuật trên thiết bị hay trao ủy quyền đại diện.

Consent có ý nghĩa đòi hỏi xem xét tính **tự nguyện, cụ thể, được thông tin, biểu đạt rõ ràng và có bằng chứng phù hợp**, cùng cơ chế thay đổi hoặc rút lại khi áp dụng. Quan trọng nhất, trạng thái của người dùng phải tác động **thực sự** tới các hoạt động thu, tạo, sử dụng và chia sẻ dữ liệu, chứ không chỉ thay đổi một công tắc trên màn hình.

Trong **SECURITY_DATA_PROTECTION_PRIVACY**, quản lý consent là một phần của **Privacy by Design** và của vòng đời dữ liệu cá nhân: xác định mục đích, giảm thu thập, thông báo minh bạch, quản lý lựa chọn và quyền chủ thể, giới hạn bên nhận, lưu giữ có hạn, xóa/hạn chế theo điều kiện và đánh giá tác động.

**Câu hỏi cuối cùng không chỉ là “người dùng đã bấm Đồng ý chưa?” mà còn là “họ đã hiểu, tự lựa chọn đúng mục đích và hệ thống có thật sự tôn trọng lựa chọn đó suốt vòng đời dữ liệu hay không?”**
