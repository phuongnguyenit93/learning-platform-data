# Phân biệt cơ sở xử lý với sự đồng ý

**Chương:** Cơ sở xử lý  
**Module:** SECURITY_DATA_PROTECTION_PRIVACY — bảo vệ quyền riêng tư trong toàn bộ vòng đời dữ liệu cá nhân: xác định mục đích, giảm thu thập, thông báo minh bạch, quyền của chủ thể dữ liệu, Privacy by Design, quản lý chia sẻ, lưu giữ, xóa dữ liệu và đánh giá tác động quyền riêng tư.

Một nền tảng học trực tuyến sử dụng email để tạo tài khoản, gửi thông báo bảo mật, xuất hóa đơn và gửi bản tin giới thiệu khóa học. Người dùng có thể muốn dừng nhận quảng cáo nhưng vẫn tiếp tục sử dụng tài khoản và cần lưu thông tin giao dịch theo nghĩa vụ áp dụng. Nếu hệ thống chỉ có một cờ `consent = true/false` cho mọi hoạt động, việc rút đồng ý có thể làm gián đoạn dịch vụ không cần thiết hoặc, ngược lại, không dừng được hoạt động tiếp thị.

Vấn đề nằm ở một sự nhầm lẫn nền tảng: **cơ sở xử lý (lawful/legal basis for processing)** là **lý do pháp lý cho phép một hoạt động xử lý dữ liệu cá nhân** theo chế độ pháp luật liên quan; **sự đồng ý (consent)** chỉ là **một cơ chế/căn cứ có thể có**, với những yêu cầu hiệu lực riêng. Không nên dùng hai thuật ngữ này như từ đồng nghĩa.

> **Lưu ý quan trọng về phạm vi pháp luật:** Các căn cứ, điều kiện và ngoại lệ không giống nhau giữa quốc gia, lĩnh vực, thời điểm và nhóm dữ liệu. Bài này dùng **GDPR của Liên minh châu Âu làm ví dụ có định danh rõ ràng** khi giới thiệu sáu căn cứ nổi tiếng, không khẳng định danh sách đó áp dụng nguyên xi tại Việt Nam hoặc mọi hệ thống pháp luật. Trong dự án thực tế, cần xác nhận văn bản đang có hiệu lực, nơi xử lý, chủ thể liên quan, vai trò các bên và các yêu cầu riêng trước khi chọn căn cứ. Đây là tài liệu học tập, không phải tư vấn pháp lý cho một hoạt động cụ thể.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích được **cơ sở xử lý**, **sự đồng ý** và mối quan hệ giữa chúng.
2. Phân biệt cơ sở xử lý với **mục đích**, **thông báo minh bạch**, **điều khoản sử dụng**, **quyền truy cập kỹ thuật** và **sự cho phép theo hợp đồng**.
3. Nhận diện các nhóm căn cứ trong một khung pháp lý cụ thể như GDPR, đồng thời tránh áp đặt chúng lên pháp luật khác.
4. Đánh giá khi nào cơ chế xin đồng ý phù hợp và những điều kiện cần kiểm tra để sự đồng ý có giá trị.
5. Mô hình hóa căn cứ theo **từng hoạt động/mục đích**, xử lý việc rút đồng ý và gắn kiểm soát với thu thập, chia sẻ, lưu giữ, xóa dữ liệu.
6. Thực hành đánh giá một kịch bản nền tảng học có nhiều mục đích và nhiều bên tham gia xử lý.

## 2. Ba câu hỏi khác nhau: làm gì, dựa vào đâu, giải thích thế nào?

Khi thiết kế một tính năng có dữ liệu cá nhân, hãy tách ba câu hỏi:

| Câu hỏi | Khái niệm | Ví dụ |
|---|---|---|
| **Dùng dữ liệu để làm gì?** | **Mục đích xử lý (purpose)** | Dùng email để gửi liên kết đặt lại mật khẩu khi người học yêu cầu. |
| **Vì sao hoạt động đó được phép theo luật áp dụng?** | **Cơ sở xử lý (lawful basis)** | Căn cứ được xác định và ghi nhận sau khi phân tích tính cần thiết, quan hệ dịch vụ và chế độ pháp luật. |
| **Cá nhân được biết điều gì và có quyền/lựa chọn gì?** | **Minh bạch, thông báo và quyền** | Giải thích cách xử lý email, bên nhận, thời hạn giữ, kênh yêu cầu và lựa chọn liên quan. |

**Sự đồng ý**, nếu được chọn làm căn cứ cho một hoạt động, phải được đặt đúng tại câu hỏi thứ hai và kiểm tra các điều kiện hiệu lực tương ứng. Câu “người dùng đã đọc chính sách” chỉ nói về một tương tác với thông báo, **không tự chứng minh đã có sự đồng ý hợp lệ**. Câu “công ty cần dữ liệu để phát triển kinh doanh” nói về động cơ nghiệp vụ, **chưa phải cơ sở xử lý**.

### Phân biệt với điều khoản sử dụng và phân quyền

- **Điều khoản sử dụng (Terms of Service):** điều chỉnh quan hệ sử dụng dịch vụ. Chấp nhận điều khoản không tự biến mọi xử lý dữ liệu trong hệ thống thành hoạt động dựa trên đồng ý.
- **Thông báo quyền riêng tư:** nhằm giải thích hoạt động xử lý; thông báo không tự tạo căn cứ hay thay thế yêu cầu xin đồng ý khi luật yêu cầu.
- **Quyền truy cập kỹ thuật:** một nhân viên có quyền đọc bảng dữ liệu không có nghĩa tổ chức có căn cứ hợp lệ để dùng dữ liệu cho bất kỳ mục đích nào.
- **Hợp đồng với nhà cung cấp:** giúp phân định phạm vi và nghĩa vụ xử lý; không tự trả lời đầy đủ căn cứ cho mọi hoạt động xử lý dữ liệu của cá nhân.

Một tổ chức có thể mô tả mục đích rất rõ và bảo mật dữ liệu rất tốt, nhưng vẫn cần xác định **hoạt động xử lý có căn cứ nào** theo quy định liên quan. Ngược lại, một căn cứ phù hợp không miễn trừ yêu cầu tối thiểu hóa, minh bạch, an toàn và lưu giữ đúng hạn.

## 3. Cơ sở xử lý là khái niệm rộng hơn sự đồng ý

**Cơ sở xử lý** là căn cứ pháp lý cần có cho **một hoạt động xử lý cụ thể**. Không nên chọn theo cảm tính, theo tên bảng hay do một sản phẩm “luôn dùng consent”. Cần xem:

1. **Hệ thống pháp luật nào áp dụng** cho hoạt động, tổ chức, nhóm cá nhân và dữ liệu?
2. **Mục đích thực sự** và thao tác xử lý cụ thể là gì?
3. **Nhóm chủ thể và loại dữ liệu** có yêu cầu bổ sung nào không?
4. **Điều kiện của từng căn cứ** có được đáp ứng trong thực tế không?
5. **Ai quyết định mục đích, ai xử lý theo chỉ dẫn**, và ai chịu trách nhiệm chứng minh quyết định?

Trong các chế độ pháp lý cho phép nhiều căn cứ, **đồng ý không phải luôn là lựa chọn bắt buộc hay thích hợp nhất**. Ví dụ, không nên mặc định phải xin một nút “Tôi đồng ý” để thực hiện mọi giao dịch đã được người dùng yêu cầu hoặc để đáp ứng một nghĩa vụ pháp lý thực sự — nhưng điều đó chỉ đúng khi chế độ pháp luật áp dụng cho phép căn cứ khác và các điều kiện của căn cứ ấy được đáp ứng.

### Vì sao chọn sai căn cứ gây rủi ro?

Nếu tổ chức quảng cáo rằng dữ liệu chỉ được dùng khi người dùng đồng ý, trong khi dịch vụ sẽ tiếp tục xử lý bất chấp việc từ chối, cơ chế lựa chọn có nguy cơ **đánh lừa hoặc không có ý nghĩa thực tế**.

Nếu hệ thống mặc định dùng một căn cứ khác để làm quảng cáo không cần thiết cho dịch vụ, tổ chức có thể bỏ qua yêu cầu cụ thể về sự đồng ý hoặc lựa chọn theo luật áp dụng.

Nếu xử lý hồ sơ nhân sự bằng “đồng ý” trong bối cảnh nhân viên không thực sự có khả năng từ chối mà không chịu bất lợi, tính tự nguyện có thể bị đặt dấu hỏi trong những chế độ pháp luật yêu cầu sự tự nguyện.

Vì vậy, quyết định căn cứ cần được ghi **theo hoạt động**, nêu lý do và điều kiện, không phải gắn một nhãn cố định cho toàn bộ người dùng hoặc tổ chức.

## 4. Ví dụ sáu căn cứ theo GDPR — không phải danh sách toàn cầu

**GDPR, Điều 6(1)** là ví dụ về một chế độ quy định nhiều căn cứ cho việc xử lý dữ liệu cá nhân thông thường. Bảng sau nhằm **phân biệt bản chất các căn cứ trong GDPR**; không sử dụng như bảng chọn sẵn cho pháp luật Việt Nam hoặc các chế độ khác.

| Căn cứ trong GDPR | Ý tưởng cốt lõi | Tình huống minh họa | Lỗi thường gặp |
|---|---|---|---|
| **Consent — sự đồng ý** | Chủ thể tự nguyện, cụ thể, được thông tin, thể hiện ý chí rõ ràng cho mục đích xác định và đáp ứng các điều kiện áp dụng. | Đăng ký nhận một loại bản tin tiếp thị tùy chọn, khi căn cứ đồng ý phù hợp và được triển khai hợp lệ. | Gộp mọi mục đích vào một checkbox, thiết kế khó rút đồng ý. |
| **Contract — cần thiết để thực hiện hợp đồng hoặc bước tiền hợp đồng theo yêu cầu** | Xử lý **thực sự cần thiết** cho hợp đồng với chính chủ thể hoặc biện pháp tiền hợp đồng theo yêu cầu của họ. | Dùng thông tin cần thiết để cấp khóa học mà người mua đã đặt. | Cho rằng cứ ghi một hoạt động trong Terms of Service là nó trở nên cần thiết cho hợp đồng. |
| **Legal obligation — nghĩa vụ pháp lý** | Xử lý cần thiết để thực hiện một **nghĩa vụ pháp lý thực sự** áp dụng cho bên kiểm soát. | Giữ một số thông tin chứng từ theo nghĩa vụ có liên quan. | Gọi chính sách nội bộ hoặc sở thích quản trị là “nghĩa vụ pháp lý”. |
| **Vital interests — lợi ích sống còn** | Xử lý cần thiết để bảo vệ tính mạng/lợi ích sống còn của một người theo điều kiện nghiêm ngặt của GDPR. | Trường hợp khẩn cấp đe dọa tính mạng cần sử dụng thông tin phù hợp. | Dùng cho mục đích vận hành bình thường hoặc tối ưu kinh doanh. |
| **Public task / official authority — nhiệm vụ công hoặc quyền lực công** | Xử lý cần thiết để thực hiện nhiệm vụ vì lợi ích công hoặc quyền lực công được trao phù hợp pháp luật. | Một cơ quan được giao nhiệm vụ xử lý theo căn cứ pháp luật tương ứng. | Một doanh nghiệp tự tuyên bố hoạt động của mình “có ích cho xã hội” là đủ. |
| **Legitimate interests — lợi ích hợp pháp** | Có lợi ích hợp pháp, xử lý cần thiết, và phải cân bằng với quyền, lợi ích của cá nhân theo điều kiện GDPR. | Một số hoạt động chống gian lận hoặc bảo vệ an toàn sau khi đánh giá thực tế. | Không thực hiện đánh giá lợi ích, tính cần thiết và cân bằng; coi đây là căn cứ mặc định cho mọi tracking. |

**Một số giới hạn quan trọng của ví dụ GDPR:**

- Điều 6 không phải **toàn bộ** câu chuyện. Một số loại dữ liệu đặc biệt và hoạt động riêng có thể có **điều kiện bổ sung**, ví dụ GDPR Điều 9 về các nhóm dữ liệu đặc biệt; căn cứ Điều 6 đơn lẻ chưa đủ để kết luận được xử lý.
- Với “legitimate interests”, không chỉ ghi “lợi ích công ty”: cần phân tích **lợi ích**, **sự cần thiết** và **cân bằng quyền/lợi ích**; căn cứ này cũng có giới hạn riêng đối với cơ quan công quyền khi thực hiện nhiệm vụ.
- Với “contract”, không phải mọi phân tích, quảng cáo, định danh bổ sung đều trở thành “cần thiết” vì tổ chức ghi chúng vào hợp đồng.
- Những yêu cầu về **cookie, thông tin liên lạc điện tử, trẻ em, nghề nghiệp và chuyển dữ liệu quốc tế** có thể đến từ quy định bổ sung. Không suy ra rằng chọn xong căn cứ Điều 6 là mọi yêu cầu khác đều được đáp ứng.
- Trong một số khu vực pháp lý, danh sách và điều kiện hợp pháp có thể **khác đáng kể**. Phải lập bản đồ luật áp dụng thay vì sao chép nguyên sáu dòng.

## 5. Sự đồng ý là gì và vì sao không chỉ là một checkbox?

Trong các chế độ có tiêu chuẩn đồng ý chặt chẽ như GDPR, sự đồng ý hợp lệ cần thỏa những yếu tố cốt lõi: **tự nguyện**, **cụ thể**, **được thông tin** và **thể hiện ý chí rõ ràng**; đồng thời tổ chức phải có khả năng **chứng minh** và có cơ chế **rút lại** theo yêu cầu của chế độ áp dụng.

| Thành phần | Câu hỏi kiểm tra | Biểu hiện có vấn đề |
|---|---|---|
| **Tự nguyện (freely given)** | Cá nhân có lựa chọn thực sự, không bị ép đổi quyền không liên quan hoặc chịu bất lợi không phù hợp? | Buộc đồng ý quảng cáo ngoài nhu cầu chính mới cho sử dụng tính năng cơ bản, khi điều kiện luật không cho phép. |
| **Cụ thể (specific)** | Cá nhân biết họ đồng ý cho mục đích và hoạt động nào? | Một lần tick cho tiếp thị, phân tích chi tiết, chia sẻ dữ liệu cho mọi đối tác và các mục đích tương lai. |
| **Được thông tin (informed)** | Có giải thích dễ hiểu về bên xử lý, dữ liệu, mục đích và thông tin cần thiết khác không? | Nút đồng ý không cho biết dữ liệu sẽ được dùng để xây hồ sơ hành vi. |
| **Rõ ràng (unambiguous)** | Có hành động khẳng định thích hợp chứng minh ý chí không? | Im lặng, ô chọn được tick sẵn, hoặc giả định người truy cập tiếp tục dùng trang là đã đồng ý trong trường hợp cần hành động rõ ràng. |
| **Có thể chứng minh (demonstrable)** | Có bằng chứng về lựa chọn, nội dung thông tin và thời điểm liên quan không? | Chỉ lưu `true` mà không biết người dùng đã xem phiên bản thông báo nào. |
| **Có thể rút lại (withdrawable)** | Có kênh rút đồng ý đúng điều kiện luật và hệ thống thực thi được không? | Cho đồng ý bằng một nút nhưng muốn rút phải gọi điện nhiều lần hoặc không có cơ chế đồng bộ. |

Một số hoạt động hoặc loại dữ liệu có thể yêu cầu **hình thức đồng ý rõ ràng hơn, đồng ý của người đại diện hoặc điều kiện đặc biệt** theo luật áp dụng. Không nên gắn nhãn “explicit consent” cho một nút thông thường mà chưa kiểm tra điều kiện và cách chứng minh.

### Hai kiểu tương tác nhìn giống nhau nhưng khác ý nghĩa

**A — Nhận thông báo:** “Tôi đã đọc thông báo quyền riêng tư”. Đây không tự động là đồng ý cho mọi mục đích.

**B — Lựa chọn xử lý tùy chọn:** “Tôi muốn nhận email giới thiệu khóa học mới theo mô tả”. Đây có thể là một hành động thể hiện ý chí cho mục đích rõ ràng, nếu toàn bộ điều kiện đồng ý theo luật áp dụng được đáp ứng.

Không nên dùng nút “Tôi đồng ý điều khoản, chính sách và mọi hoạt động dữ liệu” như một cách thay thế việc phân tách mục đích và cơ sở xử lý.

## 6. Khi nào sự đồng ý có thể không phù hợp?

Không phải vì dễ tạo giao diện checkbox mà tổ chức nên chọn đồng ý cho mọi mục đích.

### Quan hệ có mất cân bằng quyền lực

Trong quan hệ lao động, người lao động có thể khó từ chối một yêu cầu xử lý dữ liệu của người sử dụng lao động mà không lo hậu quả. Nếu chọn căn cứ đồng ý trong một chế độ đòi hỏi sự tự nguyện, phải kiểm tra người lao động có **lựa chọn thật sự** và có thể từ chối/rút lại mà không chịu bất lợi không phù hợp hay không.

**Ví dụ:** ghi nhật ký tài khoản quản trị để phát hiện sự cố an toàn có thể cần được đánh giá theo một căn cứ liên quan đến hoạt động bảo vệ hệ thống theo luật áp dụng; không nên giả định người lao động đã đồng ý chỉ vì họ được cấp laptop công ty. Việc dùng log ấy để đánh giá năng suất là **mục đích khác**, cần xem xét riêng.

### Hoạt động sẽ phải tiếp tục dù cá nhân rút đồng ý

Nếu một tổ chức phải giữ dữ liệu giao dịch theo nghĩa vụ pháp lý thực sự, việc nói “chúng tôi chỉ giữ hóa đơn nếu bạn đồng ý” có thể tạo kỳ vọng sai. Trước khi xin đồng ý, phải xác định **hoạt động có thực sự phụ thuộc vào lựa chọn đó** hay không.

Nếu dữ liệu được xử lý để thực hiện một tính năng đã được cá nhân yêu cầu và luật cho phép một căn cứ phù hợp khác, tổ chức cần trình bày chính xác cơ sở xử lý và quyền của cá nhân thay vì tạo nút đồng ý chỉ mang tính hình thức.

### Thu gọn vấn đề về “có chịu khó nhấn nút không”

Việc cá nhân đồng ý không tự chứng minh:

- Mục đích được xác định cụ thể và hợp pháp.
- Mọi trường dữ liệu đều cần thiết.
- Mọi bên nhận đều được phép tái sử dụng dữ liệu cho mục đích riêng.
- Dữ liệu có thể giữ vô thời hạn.
- Một yêu cầu xóa hoặc phản đối sẽ tự động được đáp ứng mà không cần đánh giá điều kiện.

Sự đồng ý là một điều kiện cần cho một số hoạt động, **không phải giấy phép miễn các nguyên tắc bảo vệ dữ liệu khác**.

## 7. Đánh giá căn cứ xử lý theo từng hoạt động, không theo bảng dữ liệu

Một ứng dụng dùng `users.email` cho bốn hoạt động:

| Hoạt động | Mục đích | Điều phải xác định về căn cứ | Phân tách vận hành |
|---|---|---|---|
| **Đăng nhập và đặt lại mật khẩu** | Xác thực và giúp người học truy cập tài khoản. | Cơ sở phù hợp với việc cung cấp dịch vụ và điều kiện luật hiện hành. | Không phụ thuộc vào lựa chọn nhận bản tin nếu không có lý do hợp lệ. |
| **Gửi hóa đơn/chứng từ** | Hoàn thành giao dịch hoặc nghĩa vụ liên quan. | Xem quan hệ hợp đồng, nghĩa vụ pháp lý thực tế và điều kiện áp dụng. | Lưu theo quy tắc giao dịch, không theo cờ tiếp thị. |
| **Thông báo thay đổi bảo mật quan trọng** | Bảo vệ tài khoản và thông báo sự kiện an toàn cần thiết. | Đánh giá sự cần thiết và căn cứ phù hợp theo pháp luật. | Phân biệt với email quảng cáo hoặc khuyến mãi. |
| **Bản tin giới thiệu khóa mới** | Gửi nội dung tiếp thị tùy chọn. | Đánh giá yêu cầu đồng ý hoặc cơ chế hợp pháp khác trong quy định áp dụng, kể cả quy định về tiếp thị điện tử. | Có lựa chọn và cơ chế dừng đúng phạm vi. |

**Một cột dữ liệu không có một căn cứ duy nhất cho mọi mục đích.** Ngược lại, một mục đích có thể dùng nhiều trường với những yêu cầu bảo vệ khác nhau. Lựa chọn căn cứ cần đặt tại **hồ sơ hoạt động xử lý** và liên kết với danh mục dữ liệu, nơi lưu và hệ thống sử dụng.

### Hệ quả với B2B

Doanh nghiệp mua tài khoản học cho nhân viên không có nghĩa nền tảng có thể mặc nhiên dùng tiến độ cá nhân của họ để gửi quảng cáo riêng hoặc chấm điểm năng suất. Phải tách:

- Hoạt động cung cấp khóa theo chương trình doanh nghiệp.
- Hoạt động xuất báo cáo tiến độ theo phạm vi được xác định.
- Hoạt động tiếp thị do nền tảng tự quyết định.
- Hoạt động nhân sự do doanh nghiệp sử dụng kết quả học để quản trị lao động.

Mỗi hoạt động có thể có **bên quyết định mục đích, căn cứ và trách nhiệm** khác nhau. Hợp đồng B2B không tự động trả lời mọi câu hỏi liên quan đến quyền dữ liệu của học viên.

## 8. Quy trình lựa chọn căn cứ xử lý thực tế

### Bước 1 — Xác định hệ thống pháp luật áp dụng

Làm rõ nơi tổ chức hoạt động, nhóm cá nhân, hoạt động xử lý, loại dữ liệu và phạm vi áp dụng của các quy định. Đừng bắt đầu từ bảng “chọn 1 trong 6” nếu chưa xác nhận hệ thống pháp luật thật sự cho phép những căn cứ đó.

### Bước 2 — Viết mục đích thật cụ thể

Thay câu “phục vụ kinh doanh” bằng câu như: “Dùng địa chỉ email mà học viên cung cấp khi đăng ký để gửi liên kết đặt lại mật khẩu theo yêu cầu của họ”. Mục đích càng rõ, việc đánh giá tính cần thiết và căn cứ càng có ý nghĩa.

### Bước 3 — Xác định hoạt động, dữ liệu và chủ thể

Nêu rõ thu thập, sử dụng, chuyển, lưu, suy luận hay xóa; loại dữ liệu nào; về ai; trong quan hệ nào (B2C, B2B, nhân viên, đối tác). Kiểm tra điều kiện riêng với trẻ em, nhóm dữ liệu đặc biệt hoặc hoạt động tạo tác động lớn.

### Bước 4 — Đánh giá điều kiện của các căn cứ có thể áp dụng

Nếu luật có nhiều căn cứ, kiểm tra điều kiện cụ thể, sự cần thiết và ranh giới của từng căn cứ. Nếu dùng đồng ý, đánh giá có lựa chọn thực sự, thông tin đầy đủ, cơ chế thể hiện và rút lại. Nếu dùng một căn cứ khác, phải có lý do và hồ sơ chứng minh, không chỉ đổi tên nhãn.

### Bước 5 — Ghi lại quyết định, không lẫn với thông báo

Lưu **căn cứ, lý do chọn, phạm vi hoạt động, điều kiện cần duy trì, bên quyết định, phiên bản chính sách và đầu mối rà soát**. Sau đó xây thông báo và giao diện quyền/lựa chọn nhất quán với quyết định.

### Bước 6 — Ánh xạ sang kiểm soát kỹ thuật

Hệ thống chỉ thu đúng dữ liệu cần thiết, chỉ chuyển cho bên nhận được xác định, tách hoạt động theo mục đích, giới hạn quyền truy cập và áp quy tắc lưu/xóa. Với đồng ý, quản lý bản ghi lựa chọn và lan truyền quyết định rút đồng ý tới các hệ thống liên quan.

### Bước 7 — Rà soát khi thay đổi

Thêm mục đích, nhà cung cấp, nhóm dữ liệu, tính năng AI hoặc cơ chế chia sẻ phải kích hoạt đánh giá lại. **Không tự chuyển một hoạt động từ “dựa trên đồng ý” sang căn cứ khác chỉ để vượt qua quyết định rút đồng ý**; cần đánh giá điều kiện, minh bạch, tính công bằng và thời điểm áp dụng một cách thực chất.

~~~mermaid
flowchart TD
    A["Một hoạt động xử lý cụ thể"] --> B["Xác định luật áp dụng, chủ thể, loại dữ liệu"]
    B --> C["Mục đích, tính cần thiết, rủi ro"]
    C --> D{"Những căn cứ nào được luật cho phép và phù hợp điều kiện?"}
    D -->|"Chưa có căn cứ rõ"| E["Chưa triển khai; đánh giá lại hoặc thay thiết kế"]
    D -->|"Có phương án"| F["Kiểm tra điều kiện, lựa chọn, minh bạch và nghĩa vụ bổ sung"]
    F --> G{"Đủ điều kiện và có thể chứng minh?"}
    G -->|"Không"| E
    G -->|"Có"| H["Ghi căn cứ theo hoạt động và phiên bản"]
    H --> I["Thực thi giới hạn dữ liệu, truy cập, chia sẻ, lưu/xóa, quyền"]
    I --> J["Rà soát khi mục đích hoặc bối cảnh thay đổi"]
~~~

Sơ đồ là **quy trình kiểm tra**, không phải máy tự đưa ra kết luận pháp lý. Một số hoạt động có thể cần nhiều lớp điều kiện ngoài căn cứ xử lý thông thường.

## 9. Những hiểu lầm về một hoạt động có “nhiều căn cứ”

Cần phân biệt hai tình huống:

**Tình huống A — Một hồ sơ phục vụ nhiều mục đích khác nhau.** Email được dùng để quản lý tài khoản và gửi bản tin. Mỗi hoạt động có thể được đánh giá với căn cứ riêng theo luật áp dụng; việc rút đồng ý cho bản tin không nhất thiết làm mất căn cứ cho quản lý tài khoản.

**Tình huống B — Một mục đích duy nhất được gắn đồng thời mọi căn cứ để dự phòng.** Ví dụ: bản tin tiếp thị được tuyên bố “dựa trên đồng ý; nếu rút đồng ý thì tự chuyển sang lợi ích hợp pháp”. Cách thiết kế này có nguy cơ làm cho lựa chọn của cá nhân vô nghĩa, thiếu minh bạch và không đáp ứng các điều kiện thực tế của căn cứ mới.

Không nên “rải” nhiều nhãn căn cứ lên cùng một hoạt động chỉ để tránh kiểm tra. Cần xác định **căn cứ phù hợp, đã được đánh giá và thông báo ở thời điểm xử lý**, cùng những quy tắc thay đổi có căn cứ độc lập thực sự. Các ngoại lệ và tình huống có thể có căn cứ khác phải được xem xét theo luật tương ứng, không bằng một nút cấu hình.

### Căn cứ và nghĩa vụ giữ dữ liệu có thể khác với căn cứ hoạt động gốc

Một giao dịch có thể được thực hiện trong quan hệ dịch vụ, nhưng một số chứng từ phát sinh có thể phải lưu theo nghĩa vụ riêng. Khi khách hàng dừng sử dụng dịch vụ, không nên xóa những hồ sơ bắt buộc giữ hợp lệ; đồng thời cũng không nên dùng nghĩa vụ lưu chứng từ làm lý do giữ vô thời hạn mọi lịch sử hoạt động không liên quan.

## 10. Rút đồng ý: cần xảy ra điều gì trong hệ thống?

**Rút đồng ý** là sự kiện liên quan tới **mục đích/hoạt động cụ thể dựa trên đồng ý**. Cách xử lý phụ thuộc điều kiện và hiệu lực theo pháp luật áp dụng; trong ví dụ GDPR, việc rút đồng ý nhìn chung không làm mất tính hợp pháp của xử lý đã thực hiện trên cơ sở đồng ý trước khi rút, nhưng hoạt động dựa trên đồng ý phải được đánh giá để ngừng xử lý tiếp theo phù hợp.

Hãy tách các lớp trạng thái:

| Lớp | Ví dụ | Không nên nhầm với |
|---|---|---|
| **Trạng thái lựa chọn** | `MARKETING_EMAIL = WITHDRAWN`. | Cờ khóa/xóa toàn bộ tài khoản. |
| **Trạng thái hoạt động** | Dừng gửi bản tin, dừng đồng bộ người nhận mới. | Chỉ đổi giao diện cài đặt mà không dừng xử lý ở backend. |
| **Trạng thái dữ liệu** | Xem dữ liệu tiếp thị có phải xóa, hạn chế hay tiếp tục giữ một phần có căn cứ hợp lệ không. | Xóa mọi dữ liệu giao dịch thuộc mục đích khác. |
| **Trạng thái quy trình** | Yêu cầu đã tiếp nhận, đang đồng bộ, hoàn tất hoặc thất bại một phần. | Tuyên bố hoàn tất trước khi nhà cung cấp xử lý xong. |

### Một luồng xử lý rút đồng ý

~~~mermaid
flowchart TD
    A["Người dùng rút đồng ý cho mục đích P"] --> B["Ghi nhận lựa chọn, thời điểm và phiên bản"]
    B --> C["Chặn xử lý mới dựa trên đồng ý P"]
    C --> D["Đồng bộ CRM, hàng đợi, đối tác, công cụ tiếp thị"]
    D --> E{"Tất cả điểm trong phạm vi đã phản hồi?"}
    E -->|"Chưa"| F["Theo dõi lỗi, đối soát, thực hiện biện pháp bảo vệ"]
    F --> D
    E -->|"Rồi"| G["Đánh giá dữ liệu còn giữ và quyền áp dụng"]
    G --> H["Xác nhận kết quả và phản hồi phù hợp"]
~~~

Một hệ thống đủ tin cậy phải xử lý được trường hợp **email đã vào hàng đợi trước khi rút** nhưng chưa gửi: cần có cơ chế kiểm tra trạng thái lựa chọn ở thời điểm gửi hoặc biện pháp tương đương. Việc cập nhật một checkbox mà không xử lý pipeline downstream chưa đáp ứng được mục tiêu thực tế.

### Tránh hai cực đoan

- **“Rút đồng ý là xóa mọi thứ ngay lập tức”**: không đúng cho mọi loại dữ liệu; cần phân loại mục đích, căn cứ, nghĩa vụ giữ hợp lệ và phạm vi quyền.
- **“Rút đồng ý chỉ là ẩn nút nhận bản tin”**: cũng không đủ nếu hệ thống vẫn phân tích hoặc chia sẻ dữ liệu cho chính mục đích đã rút đồng ý.

Sự đồng ý nên có thể được rút **theo mục đích và trong phạm vi có ý nghĩa**, với thông tin dễ hiểu về hệ quả thực tế.

## 11. Ghi nhận và chứng minh sự đồng ý mà không thu thêm quá mức

Khi sự đồng ý là căn cứ được chọn và luật yêu cầu khả năng chứng minh, tổ chức cần lưu **bằng chứng phù hợp**, nhưng không nên tạo một kho theo dõi không giới hạn về mọi lần nhấn nút.

| Thông tin có thể cần | Để làm gì? | Giới hạn cần cân nhắc |
|---|---|---|
| Mã tham chiếu chủ thể/tài khoản | Gắn lựa chọn với đúng người. | Mã vẫn có thể là dữ liệu cá nhân; bảo vệ bảng ánh xạ. |
| Mã mục đích và phiên bản mô tả | Biết cá nhân đã chọn điều gì. | Không dùng một cờ cho nhiều mục đích khác nhau. |
| Trạng thái lựa chọn | Phân biệt đồng ý, không đồng ý, rút hoặc chưa có lựa chọn. | Không coi `UNKNOWN` là `GRANTED`. |
| Thời điểm và kênh | Xác định sự kiện xảy ra khi nào và bằng cách nào. | Không cần tự thu vị trí GPS hay fingerprint thiết bị chỉ để ghi lựa chọn. |
| Tham chiếu thông báo/biểu mẫu | Chứng minh người dùng đã được xem nội dung nào. | Lưu phiên bản văn bản hoặc tham chiếu, không nhồi lại dữ liệu gốc. |
| Kết quả đồng bộ | Kiểm tra dịch vụ/đối tác đã thực thi trạng thái. | Hạn chế log người dùng, có thời hạn và quyền truy cập. |

Ví dụ **sự kiện lựa chọn** có thể được biểu diễn:

~~~json
{
  "event_id": "choice_evt_81c",
  "subject_ref": "learner_ref_2401",
  "purpose_id": "MARKETING_EMAIL",
  "decision": "WITHDRAWN",
  "notice_version": "notice_4",
  "interface_version": "preferences_2",
  "channel": "account_settings",
  "occurred_at_utc": "2026-11-30T03:00:00Z",
  "correlation_id": "consent_sync_31f"
}
~~~

Các giá trị là giả định. Bản ghi phải được phân quyền, giới hạn thời hạn và không biến thành một nguồn khai thác hành vi mới. **Bằng chứng đồng ý** phải tương xứng với hoạt động và quy định, không mặc nhiên yêu cầu thu thêm thông tin nhạy cảm.

### Không dùng cờ boolean duy nhất

Các trạng thái như `NOT_ASKED`, `DECLINED`, `GRANTED`, `WITHDRAWN` có thể có ý nghĩa khác nhau. Hệ thống cũng cần xem **hiệu lực theo mục đích, phiên bản, thời điểm và điều kiện đồng ý**. Một cờ `true` thiếu bối cảnh không thể trả lời người dùng đã đồng ý điều gì hay có rút đồng ý hay chưa.

## 12. Từ hồ sơ căn cứ đến kiểm soát kỹ thuật

Mục tiêu của Privacy by Design không phải lưu một file cho đẹp mà là tạo ràng buộc giữa **mục đích**, **căn cứ**, **dữ liệu**, **quyền truy cập**, **bên nhận** và **vòng đời**.

### Mẫu metadata cho hoạt động xử lý

~~~yaml
processing_activity_id: PR-EMAIL-04
purpose_id: MARKETING_EMAIL
description: Gui ban tin khoa hoc cho nguoi dang ky nhan tin
subject_group: registered_learners
data_categories:
  - email_address
  - email_preference
source: account_preferences
legal_regime: verify_applicable_law_before_implementation
legal_basis:
  candidate: consent
  review_status: requires_contextual_legal_review
  decision_owner: privacy_legal
consent_controls:
  purpose_specific: true
  default_without_grant: do_not_send
  withdrawal_channel: account_preferences
recipients:
  - contracted_email_service_if_approved
access_scope: approved_marketing_and_delivery_services
retention_rule_ref: to_be_approved
privacy_notice_ref: to_be_approved
rights_workflow: privacy_request_process
reassessment_triggers:
  - new_purpose
  - new_data_category
  - new_recipient
  - material_change_in_legal_conditions
~~~

Đây là **mẫu cấu trúc quản trị**, không phải một cấu hình tự chứng minh tuân thủ; các giá trị `requires_contextual_legal_review` và `to_be_approved` là công việc chưa hoàn tất. Trường `candidate: consent` không nên bị hiểu thành quyết định đã có hiệu lực nếu chưa được kiểm tra theo luật và tình huống áp dụng.

### Pseudocode kiểm tra trước khi gửi bản tin

~~~text
function maySendMarketingEmail(subjectRef, purposeId, message):
    spec = loadCurrentApprovedProcessingActivity(purposeId)
    assert spec.purpose == "MARKETING_EMAIL"
    assert spec.isAuthorizedForThisOperation

    if spec.legalBasisRequiresConsent:
        choice = getEffectiveConsentDecision(subjectRef, purposeId)
        if choice != "GRANTED":
            return DENY

    if isSuppressedOrUnsubscribed(subjectRef, purposeId):
        return DENY

    if message.dataFields exceed spec.allowedFields:
        return DENY

    if not authorizedRecipientAndDeliveryChannel(spec):
        return DENY

    return ALLOW
~~~

Đây chỉ là giả mã minh họa. Trong một hệ thống thật, phải xử lý tính nhất quán giữa các dịch vụ, cache, hàng đợi, sự kiện trùng, trạng thái rút lại mới nhất, ngoại lệ và cơ chế chống gửi lại. **Đừng suy ra căn cứ pháp lý chỉ từ một biến cấu hình**: quyết định pháp lý là đầu vào để kỹ thuật thực thi, không phải kết quả mặc định của một nhánh mã.

## 13. Cơ sở xử lý liên quan gì đến lưu giữ, chia sẻ và quyền của cá nhân?

Chọn đúng căn cứ không phải bước cuối cùng. Từng hoạt động cần được quản lý đến khi dữ liệu không còn phục vụ mục đích hoặc căn cứ giữ hợp lệ.

| Khía cạnh | Điều cần thiết kế | Ví dụ |
|---|---|---|
| **Giảm thiểu thu thập** | Chỉ thu trường thật sự cần cho mục đích. | Bản tin chỉ cần địa chỉ nhận và lựa chọn phù hợp, không tự thu lịch sử học chi tiết. |
| **Minh bạch** | Thông báo chính xác mục đích, căn cứ, bên nhận, quyền và thông tin cần thiết khác. | Tách thông báo gửi hóa đơn khỏi tùy chọn nhận quảng cáo. |
| **Chia sẻ** | Xác định vai trò và điều kiện bên nhận; ngăn mục đích riêng không được đánh giá. | Nhà cung cấp email không tự dùng danh sách để quảng cáo của họ nếu không có cơ sở và điều kiện phù hợp. |
| **Lưu giữ** | Đặt thời hạn/tiêu chí và cơ chế xóa theo từng mục đích, xem nghĩa vụ giữ hợp lệ. | Trạng thái tiếp thị cần ngừng, dữ liệu giao dịch có thể chịu lịch giữ riêng. |
| **Quyền của chủ thể** | Có quy trình truy cập, chỉnh sửa, xóa, hạn chế, phản đối, rút đồng ý hoặc các quyền tương ứng theo luật. | Người rút đồng ý tiếp thị vẫn có thể yêu cầu truy cập dữ liệu đang được giữ cho mục đích khác. |
| **Đánh giá tác động** | Rà soát rủi ro, lựa chọn ít xâm phạm, nhu cầu PIA/DPIA khi phù hợp. | Phân tích hành vi học để chấm điểm nhân viên có tác động khác gửi thông báo khóa học. |

### Quyền của chủ thể không chỉ dành cho dữ liệu “dựa trên đồng ý”

Người dùng có thể có các quyền nhất định đối với dữ liệu xử lý trên **những căn cứ khác**, theo điều kiện của luật áp dụng. Không nên xây hệ thống chỉ cho xem, sửa hoặc xóa những bảng có cờ đồng ý. Ngược lại, phạm vi và ngoại lệ của một quyền cụ thể có thể **phụ thuộc căn cứ, mục đích hoặc loại dữ liệu**, vì thế hệ thống cần hỗ trợ việc đánh giá chứ không tự xóa mọi thứ.

Trong GDPR chẳng hạn, việc rút đồng ý và quyền phản đối là **những cơ chế khác nhau** với điều kiện riêng; không nên gộp thành một thao tác “xóa consent” cho mọi hoạt động.

## 14. Những nhóm dữ liệu và quan hệ cần chú ý đặc biệt

### Dữ liệu có thể nhạy cảm

Với dữ liệu sức khỏe, sinh trắc để định danh, thông tin đời sống riêng tư hoặc nhóm dữ liệu thuộc chế độ bảo vệ đặc biệt, có thể cần **điều kiện bổ sung** ngoài căn cứ thông thường. Trong ví dụ GDPR, việc đáp ứng Điều 6 không thay thế các điều kiện phù hợp ở Điều 9 nếu áp dụng. Không nên suy ra “có đồng ý” là tự được xử lý mọi loại thông tin nhạy cảm.

### Trẻ em và người được đại diện

Độ tuổi, điều kiện đại diện và hình thức đồng ý có thể khác nhau theo loại dịch vụ và quy định. Một checkbox do người dùng đánh dấu không tự chứng minh người đó có thẩm quyền đồng ý trong mọi trường hợp.

### Người lao động

Khả năng từ chối, rút đồng ý và sự cân bằng quyền lực cần được đánh giá kỹ. Một bộ phận nhân sự không nên lấy chữ ký “đồng ý với mọi hoạt động dữ liệu hiện tại và tương lai” làm căn cứ chung cho chấm công, lương, giám sát và tiếp thị.

### Dữ liệu bên thứ ba và đối tác

Một ticket hỗ trợ do học viên gửi có thể chứa tên, ảnh hoặc email của người khác. **Người gửi ticket** không mặc nhiên có quyền đồng ý thay cho tất cả những người có dữ liệu trong đó. Cần giới hạn phạm vi, đánh giá trách nhiệm và xử lý phù hợp với từng loại dữ liệu.

## 15. Tình huống xuyên suốt: nền tảng học có năm hoạt động

**Bối cảnh:** LearnHub có người mua lẻ, tài khoản B2B do doanh nghiệp cấp và nhân viên hỗ trợ. Nhóm Product đang chuẩn bị thay đổi trải nghiệm người học. Bảng sau là **đánh giá sơ bộ để đưa đi rà soát**, không phải danh sách căn cứ đã được phê duyệt.

| Hoạt động | Mục đích | Hướng đánh giá căn cứ | Dấu hiệu cần kiểm soát |
|---|---|---|---|
| **A. Tạo tài khoản học** | Cung cấp quyền đăng nhập, lưu khóa đã mua. | Xem căn cứ phù hợp với dịch vụ theo luật áp dụng; trong ví dụ GDPR có thể cần phân tích tính cần thiết cho hợp đồng. | Không gộp quảng cáo như điều kiện bắt buộc nếu không phù hợp. |
| **B. Gửi hóa đơn và lưu chứng từ** | Hoàn thành giao dịch, đáp ứng nghĩa vụ liên quan. | Xác định hợp đồng, nghĩa vụ pháp lý thực sự và các điều kiện tương ứng. | Không xóa nhầm chứng từ cần giữ khi người dùng rút đồng ý nhận tin. |
| **C. Gửi bản tin khóa học** | Quảng bá khóa học cho người nhận được xác định. | Đánh giá đồng ý hoặc cơ chế phù hợp khác theo quy định về dữ liệu và liên lạc điện tử. | Lựa chọn riêng, không tick sẵn khi không được phép, rút dễ dàng, đồng bộ nhà cung cấp. |
| **D. Phát hiện đăng nhập bất thường** | Bảo vệ tài khoản và hệ thống. | Đánh giá căn cứ an toàn phù hợp; nếu xét legitimate interests trong GDPR thì cần phân tích điều kiện và cân bằng. | Log tối thiểu, giới hạn truy cập và thời hạn, không dùng ngầm cho chấm điểm nhân viên. |
| **E. Dự đoán nguy cơ bỏ học gửi quản lý doanh nghiệp** | Suy luận trạng thái cá nhân để hỗ trợ hoặc quản lý học tập. | Đánh giá mục đích mới, vai trò LearnHub/doanh nghiệp, căn cứ phù hợp, điều kiện dữ liệu và tác động. | Dễ phát sinh giám sát, suy luận sai, sử dụng ngoài kỳ vọng; xem nhu cầu PIA/DPIA. |

### Yêu cầu sản phẩm: “Chỉ cần một checkbox là đủ”

Nhóm UI đề xuất khi tạo tài khoản, học viên tick:

> “Tôi đồng ý với Điều khoản sử dụng, Chính sách quyền riêng tư, nhận các thông báo, email quảng cáo, phân tích hành vi, chia sẻ dữ liệu cho đối tác và mọi mục đích liên quan.”

**Phân tích:** đề xuất này gộp những hoạt động khác bản chất, không làm rõ căn cứ theo từng mục đích và có thể không cung cấp lựa chọn có ý nghĩa. Dù một người tick, tổ chức vẫn cần xem điều kiện của từng hoạt động. Cách sửa không phải thêm một đoạn pháp lý dài hơn vào cùng checkbox, mà là **lập ma trận mục đích–căn cứ, tách tương tác bắt buộc và tùy chọn, xác định cách thông báo và quyền tương ứng**.

### Yêu cầu vận hành: “Khách rút đồng ý thì xóa hết”

Học viên hủy đăng ký bản tin nhưng còn khóa đang học và giao dịch cần lưu chứng từ. **Phản ứng phù hợp** là xác định chính xác việc rút đồng ý ảnh hưởng đến hoạt động nào, ngừng hoạt động thuộc phạm vi ấy, đồng bộ bên nhận và đánh giá dữ liệu tiếp thị cần xử lý tiếp; các hồ sơ của mục đích khác được xem xét theo căn cứ, thời hạn và quyền riêng của chúng.

### Yêu cầu dữ liệu: “Đã có log thì dùng chấm điểm nhân viên”

Log an toàn có thể có mục đích riêng. Dùng log để đánh giá năng suất là hoạt động khác, ảnh hưởng tới cá nhân khác hoặc quan hệ lao động. Cần xác định mục đích mới, căn cứ, mức cần thiết, rủi ro, minh bạch và khả năng từ chối khi phù hợp; **không sử dụng lại chỉ vì dữ liệu sẵn có**.

## 16. Ma trận mẫu: mục đích, căn cứ và trách nhiệm

Một bản ghi quản trị nên thể hiện **từng hoạt động** thay vì một cờ trên hồ sơ người dùng.

| Trường | Câu hỏi phải trả lời | Ví dụ minh họa |
|---|---|---|
| **Activity ID** | Đang xét hoạt động nào? | `PR-EMAIL-04`. |
| **Purpose** | Kết quả cụ thể của xử lý là gì? | Gửi bản tin khóa học đã đăng ký. |
| **Subject group** | Dữ liệu về ai? | Học viên đăng ký nhận tin. |
| **Data categories** | Thu/giữ trường nào? | Email, lựa chọn nhận tin, bằng chứng lựa chọn phù hợp. |
| **Law/regime** | Văn bản và điều kiện nào áp dụng? | Phải được xác minh, có phiên bản/tình trạng hiệu lực. |
| **Lawful basis decision** | Căn cứ nào, vì sao, do ai đánh giá? | Phương án đồng ý, đang chờ xác minh theo tình huống. |
| **Consent controls if relevant** | Người dùng chọn/rút bằng cách nào? | Trang cài đặt, đồng bộ trạng thái tới bên gửi email. |
| **Recipients and roles** | Chuyển cho ai, vai trò gì? | Dịch vụ gửi email theo điều kiện hợp đồng. |
| **Notice and rights** | Thông báo và kênh quyền nào? | Liên kết phiên bản thông báo, trang quản lý lựa chọn. |
| **Retention and deletion** | Giữ bao lâu, xóa/giới hạn thế nào? | Theo chính sách được phê duyệt và thời điểm mục đích kết thúc. |
| **Review and owner** | Ai quyết định, khi nào phải rà soát? | Privacy/Legal và Product; khi thêm kênh tiếp thị hoặc đối tác. |

Một số hoạt động có thể phải có **bằng chứng đánh giá riêng**, chẳng hạn việc xem xét cân bằng lợi ích trong khung GDPR khi chọn legitimate interests hoặc đánh giá tác động đối với xử lý rủi ro cao. Không nên để ô “căn cứ” trống mà coi như đã đáp ứng, hay ghi “consent” mà không biết ai đã đồng ý cho điều gì.

## 17. Rủi ro khi thay đổi căn cứ sau khi đã triển khai

Những quyết định về căn cứ có thể bị thay đổi khi luật, mục đích hoặc nghiệp vụ thay đổi. Tuy nhiên, phải tránh cách vận hành:

1. Mục đích ban đầu dựa trên đồng ý.
2. Người dùng rút đồng ý.
3. Hệ thống tự chuyển cùng hoạt động sang một căn cứ khác.
4. Việc xử lý vẫn tiếp tục như không có gì xảy ra.

Quy trình như vậy có thể làm mất ý nghĩa của lựa chọn, thiếu minh bạch hoặc không thỏa điều kiện thực tế của căn cứ mới. Cần **phân biệt một hoạt động mới có căn cứ độc lập thực sự** với hành động **đổi nhãn để né quyết định của cá nhân**. Mọi thay đổi phải có phân tích và phê duyệt phù hợp, thông báo, giới hạn về thời điểm và kiểm soát kỹ thuật.

Không nên “hồi tố” một quyết định căn cứ bằng cách ghi đè lịch sử. Hãy ghi rõ **căn cứ đã dùng tại từng thời điểm**, lý do, hiệu lực và các bước chuyển tiếp hợp lệ, để có thể kiểm tra khi xuất hiện yêu cầu quyền hoặc sự cố.

## 18. Những nhầm lẫn phổ biến

1. **“Mọi xử lý dữ liệu cá nhân đều phải xin đồng ý.”** Không phải kết luận áp dụng toàn cầu; nhiều hệ thống pháp luật có căn cứ/ngoại lệ khác, nhưng điều kiện phải được xác định đúng.
2. **“Đã xin đồng ý thì chắc chắn hợp pháp.”** Không. Phải xem hiệu lực đồng ý, mục đích, tính cần thiết, minh bạch và những điều kiện bổ sung.
3. **“Đọc chính sách quyền riêng tư là đồng ý.”** Việc cung cấp/đọc thông báo không tự chứng minh có hành động đồng ý hợp lệ.
4. **“Chấp nhận Terms of Service cho phép mọi phân tích và quảng cáo.”** Điều khoản hợp đồng không tự biến mọi hoạt động thành cần thiết để thực hiện hợp đồng.
5. **“Cơ sở xử lý là mục đích.”** Mục đích trả lời “làm gì”, căn cứ trả lời “vì sao được phép” theo luật.
6. **“Hợp đồng với nhà cung cấp là căn cứ cho mọi dữ liệu cá nhân.”** Cần xét mục đích, vai trò và điều kiện xử lý từng hoạt động.
7. **“Rút đồng ý phải xóa mọi dữ liệu.”** Quyết định xử lý tiếp theo phụ thuộc mục đích, căn cứ độc lập thực sự, nghĩa vụ giữ và quyền theo luật.
8. **“Rút đồng ý chỉ cần tắt checkbox trên UI.”** Phải dừng các hoạt động liên quan và đồng bộ hệ thống/bên nhận trong phạm vi cần thiết.
9. **“Cứ dùng legitimate interests để không phải hỏi người dùng.”** Đây không phải căn cứ toàn cầu; trong GDPR có điều kiện cụ thể và kiểm tra cân bằng, không thể chọn tùy ý.
10. **“Dữ liệu công khai không cần căn cứ.”** Dữ liệu công khai vẫn có thể là dữ liệu cá nhân, với những yêu cầu và ngoại lệ theo luật áp dụng.
11. **“Đồng ý của một người cho phép dùng cả dữ liệu người khác trong tệp họ tải lên.”** Không thể suy ra quyền đại diện cho mọi cá nhân có dữ liệu.
12. **“Một consent boolean đủ cho mọi mục đích.”** Trạng thái cần gắn với mục đích, bối cảnh, phiên bản, thời điểm và thực thi.
13. **“Chọn căn cứ xong thì không cần giảm thu thập hoặc xóa.”** Mục đích, minimization, minh bạch, an toàn, lưu giữ và quyền vẫn phải được xem xét.
14. **“Luật của nơi công ty đặt máy chủ là luật duy nhất cần xem.”** Phạm vi áp dụng có thể phụ thuộc nhiều yếu tố khác; cần xác định theo quy định thực tế.

## 19. Bài tập thực hành có lời giải

### Câu 1. Đồng ý và căn cứ có cùng nghĩa không?

**Tình huống:** trong tài liệu kỹ thuật ghi: “Lawful basis = user checked checkbox”.

**Gợi ý đáp án:** Không đủ. Sự đồng ý chỉ là một căn cứ có thể có khi luật áp dụng cho phép và các điều kiện hiệu lực đáp ứng. Cần xác định hoạt động/mục đích, chế độ luật, phạm vi lựa chọn, chứng cứ và khả năng rút lại. Các mục đích khác có thể có căn cứ khác được đánh giá riêng.

### Câu 2. Một checkbox cho đăng nhập và bản tin

**Tình huống:** hệ thống khóa tài khoản nếu người dùng bỏ chọn “Tôi nhận email quảng cáo”.

**Gợi ý đáp án:** Phải xem mục đích gửi quảng cáo có thực sự cần cho dịch vụ hay không, điều kiện của sự đồng ý và quy định áp dụng. Nếu đó là hoạt động tùy chọn, việc gắn với quyền dùng chức năng không liên quan có thể làm mất tính tự nguyện. Nên phân tách lựa chọn và luồng xử lý.

### Câu 3. Người dùng rút đồng ý nhưng vẫn cần hóa đơn

**Tình huống:** học viên rút đồng ý tiếp thị và yêu cầu nhận bản sao hóa đơn đã thanh toán.

**Gợi ý đáp án:** Dừng hoạt động tiếp thị trong phạm vi liên quan; xem dữ liệu hóa đơn theo mục đích và căn cứ độc lập thực sự. Rút đồng ý tiếp thị không tự đồng nghĩa dữ liệu hóa đơn phải xóa; đồng thời không dùng dữ liệu hóa đơn để tiếp thị ngoài điều kiện cho phép.

### Câu 4. Dùng log bảo mật để giám sát năng suất

**Tình huống:** tổ chức đã có log đăng nhập nhằm bảo vệ tài khoản, nay muốn lập bảng xếp hạng nhân viên theo số phút trực tuyến.

**Gợi ý đáp án:** Đây có thể là mục đích mới, với rủi ro và quan hệ lao động khác. Phải xác định tính cần thiết, căn cứ phù hợp, minh bạch, tác động và giới hạn dữ liệu; không mặc nhiên dùng lại chỉ vì log tồn tại.

### Câu 5. Đối tác đề nghị dùng dữ liệu cho mục đích riêng

**Tình huống:** nhà cung cấp dịch vụ email muốn dùng danh sách người nhận của LearnHub để cải thiện mô hình quảng cáo riêng.

**Gợi ý đáp án:** Đây là hoạt động khác với việc gửi email theo chỉ dẫn. Cần xem vai trò, mục đích, căn cứ, minh bạch, hợp đồng, chia sẻ và quyền cá nhân; không thể chỉ dựa trên căn cứ của hoạt động gửi thông báo ban đầu.

### Câu 6. Thay đổi căn cứ tự động khi rút đồng ý

**Tình huống:** hệ thống có quy tắc “nếu `consent = false` thì set `legal_basis = legitimate_interests`”.

**Gợi ý đáp án:** Không nên tự động làm như vậy. Trong GDPR, legitimate interests có điều kiện và đánh giá riêng; hơn nữa đổi căn cứ chỉ để tiếp tục cùng hoạt động sau khi rút đồng ý có thể mâu thuẫn với tính minh bạch và tính công bằng. Nếu thực sự có hoạt động với căn cứ độc lập, phải đánh giá, ghi nhận và thông báo phù hợp.

## 20. Checklist trước khi phê duyệt một hoạt động xử lý

- [ ] Đã xác định **luật và phạm vi áp dụng**, kể cả quy định bổ sung cho dữ liệu đặc biệt, trẻ em, tiếp thị hoặc lĩnh vực cụ thể?
- [ ] Có mô tả **mục đích cụ thể** và thao tác xử lý, thay vì một nhãn chung “vận hành và cải thiện”?
- [ ] Đã phân biệt **căn cứ xử lý** với thông báo, điều khoản dịch vụ, hợp đồng bên cung cấp và quyền truy cập kỹ thuật?
- [ ] Căn cứ lựa chọn có được **đánh giá điều kiện thực tế và ghi lý do** theo hoạt động, không sao chép mặc định từ tính năng khác?
- [ ] Nếu dựa trên đồng ý, đã kiểm tra **tự nguyện, cụ thể, được thông tin, thể hiện ý chí rõ ràng, chứng minh và rút lại** theo quy định áp dụng?
- [ ] Những mục đích tùy chọn có được tách khỏi hoạt động cần thiết khi phù hợp, tránh ép buộc lựa chọn không liên quan?
- [ ] Nếu dựa trên căn cứ khác, có xác định **tính cần thiết, giới hạn, điều kiện và tài liệu chứng minh**, không gọi mọi nhu cầu nội bộ là nghĩa vụ pháp lý?
- [ ] Có phương án xử lý **rút đồng ý theo mục đích**, đồng bộ tới API, hàng đợi, CRM, kho dữ liệu và đối tác liên quan?
- [ ] Đã quản lý **số trường tối thiểu, mức định danh, phạm vi truy cập và bên nhận** theo mục đích?
- [ ] Có **thời hạn lưu, điều kiện xóa, ngoại lệ có căn cứ và cơ chế đối soát bản sao**, không phụ thuộc một cờ toàn cục?
- [ ] Có kênh thực hiện **quyền của chủ thể dữ liệu** cho mọi hoạt động liên quan, không chỉ dữ liệu gắn cờ consent?
- [ ] Với xử lý suy luận, theo dõi hoặc rủi ro cao, đã xem xét **PIA/DPIA**, tính tương thích khi dùng tiếp và biện pháp giảm thiểu?
- [ ] Hồ sơ có **Owner, phiên bản, bằng chứng quyết định và trigger rà soát** khi đổi mục đích, bên nhận, loại dữ liệu hoặc luật?

**Ghi nhớ:** **Cơ sở xử lý** trả lời *“vì sao hoạt động xử lý này được phép theo quy định áp dụng?”*; **sự đồng ý** là *một căn cứ có thể được sử dụng khi đáp ứng đầy đủ điều kiện*, không phải tên gọi thay thế cho mọi căn cứ. Hãy đánh giá theo **từng mục đích và hoạt động**, tách lựa chọn thực sự của cá nhân khỏi các hoạt động có căn cứ độc lập, và đưa quyết định vào thiết kế thu thập tối thiểu, minh bạch, chia sẻ, lưu giữ, xóa dữ liệu cùng thực hiện quyền trong suốt vòng đời.
