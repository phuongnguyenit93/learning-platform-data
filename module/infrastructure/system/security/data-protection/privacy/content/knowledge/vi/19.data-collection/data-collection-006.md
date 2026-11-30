# Thông báo ngay tại biểu mẫu

Một người học đang đăng ký tài khoản trên nền tảng đào tạo. Biểu mẫu yêu cầu email, tên hiển thị, đơn vị công tác, số điện thoại và một ô chọn “Tôi đồng ý với chính sách”. Nút **Đăng ký** nằm ngay dưới biểu mẫu. Nếu muốn biết vì sao hệ thống hỏi số điện thoại, dữ liệu có gửi cho nhà cung cấp AI hay được dùng để quảng cáo không, người học phải mở một trang chính sách dài nhiều màn hình rồi tự tìm câu trả lời.

Trường hợp này có thể khiến người dùng **cung cấp thông tin mà chưa hiểu mục đích, mức cần thiết hoặc các cách dùng quan trọng của dữ liệu ngay tại thời điểm thu**. Đặt một đường dẫn ở chân trang chưa chắc giúp họ có thông tin hữu ích khi quyết định nhập một trường cụ thể.

**Thông báo ngay tại biểu mẫu** (*just-in-time privacy notice*, *contextual collection notice* hoặc *inline privacy explanation*) là cách cung cấp thông tin ngắn gọn, chính xác, dễ nhận thấy **ở đúng điểm và đúng thời điểm dữ liệu được yêu cầu hoặc bắt đầu được thu**, đồng thời dẫn tới thông báo đầy đủ khi cần. Cách làm này kết nối **minh bạch** với **thiết kế thu thập tối thiểu và kiểm soát mục đích**.

Bài thuộc chương **Thu thập dữ liệu** của module **SECURITY_DATA_PROTECTION_PRIVACY**. Trong phạm vi bảo vệ quyền riêng tư suốt vòng đời dữ liệu — từ xác định mục đích, giảm thu thập, thông báo minh bạch, quyền của chủ thể dữ liệu, *Privacy by Design*, chia sẻ, lưu giữ, xóa đến đánh giá tác động quyền riêng tư — thông báo tại biểu mẫu phải phản ánh đúng cách hệ thống xử lý dữ liệu thật, không chỉ là một đoạn văn trang trí cho UX.

> **Lưu ý pháp lý:** Thông tin nào bắt buộc, lúc nào phải cung cấp, hình thức ra sao, có cần thông báo riêng khi thu gián tiếp hoặc thu dữ liệu nhạy cảm hay không phụ thuộc vào pháp luật, hoạt động và nhóm người dùng áp dụng. Ví dụ về cách viết trong bài là **mẫu tham khảo**, không thay thế việc xác định căn cứ xử lý, nghĩa vụ thông báo, điều kiện xin sự đồng ý và các quyền theo quy định hiện hành. Không tự suy rằng một checkbox hoặc một đoạn notice làm mọi hoạt động xử lý trở nên hợp pháp.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích vì sao **thông báo tại điểm thu** khác với việc chỉ đặt link chính sách ở footer.
2. Xác định **khi nào, ở đâu và cho ai** cần hiển thị lời giải thích liên quan đến một trường hoặc thao tác thu thập.
3. Phân biệt **thông báo**, **căn cứ xử lý**, **sự đồng ý**, **lựa chọn tùy chọn** và **điều kiện bắt buộc để dùng dịch vụ**.
4. Viết microcopy chính xác cho những trường thường gặp: email, số điện thoại, vị trí, tài liệu tải lên, lịch sử học và dữ liệu dùng cho gợi ý.
5. Thiết kế thông báo theo nhiều lớp: câu giải thích ngắn tại trường, phần mở rộng đúng ngữ cảnh và nguồn thông tin đầy đủ.
6. Xử lý biểu mẫu nhiều bước, mobile, upload dữ liệu của người khác, trẻ em/người đại diện, SDK và luồng thu gián tiếp.
7. Gắn lời thông báo với **mã mục đích, schema/API, nhà cung cấp, thời hạn, các quyền và phiên bản** để tránh lệch giữa UI và backend.
8. Kiểm tra khả năng đọc hiểu, hỗ trợ tiếp cận, lỗi tương tác và đo hiệu quả mà không thu thêm dữ liệu cá nhân thừa.
9. Áp dụng kiến thức vào một biểu mẫu đăng ký và nộp bài tập của nền tảng học tập.

## 2. Vì sao phải thông báo **ngay tại biểu mẫu**?

### 2.1. Đúng lúc người dùng cần quyết định

Một trang chính sách đầy đủ vẫn có giá trị, nhưng thường nằm xa thời điểm cá nhân nhập dữ liệu. Khi ô “Số điện thoại” xuất hiện, người dùng cần hiểu **nó dùng để làm gì và có bắt buộc không**, thay vì phải đọc mọi phần của chính sách để đoán ý nghĩa.

Ví dụ tốt hơn cho một trường **thực sự tùy chọn**:

> **Số điện thoại (không bắt buộc)** — Chỉ dùng để liên hệ về buổi học khi bạn chọn nhận thông báo qua điện thoại. Bạn có thể bỏ trống.

Câu này chỉ phù hợp nếu hệ thống **thật sự không thu khi bỏ trống, không sử dụng số cho mục đích khác và có điều kiện xử lý phù hợp**.

### 2.2. Giảm bất ngờ và chênh lệch thông tin

Cá nhân không biết toàn bộ luồng dữ liệu bên trong sản phẩm. Họ có thể kỳ vọng rằng một file bài tập chỉ được giảng viên xem, trong khi thực tế file đi qua dịch vụ lưu trữ, công cụ chấm điểm hoặc một nhà cung cấp AI.

Một thông báo hữu ích tại nút **Tải bài** có thể nói rõ **ai sử dụng, dùng để làm gì, có chuyển tới dịch vụ ngoài hay không và nơi xem thêm**. Đặc biệt chú ý các hoạt động người dùng khó tự dự đoán.

### 2.3. Hỗ trợ thu thập tối thiểu

Để viết rõ “Vì sao cần số điện thoại?”, nhóm sản phẩm phải trả lời liệu trường đó thực sự cần hay chỉ thu vì thói quen. Nếu không có lời giải thích đáng tin cậy về mục đích, giải pháp tốt có thể là **bỏ trường** chứ không phải viết dài hơn.

### 2.4. Giảm rủi ro thông báo “chỉ để hoàn thành biểu mẫu”

Một notice đặt ở vị trí không ai thấy, bị thu gọn mặc định sau nhiều thao tác, hoặc viết “chúng tôi có thể dùng dữ liệu vì nhiều mục đích khác nhau” khó giúp cá nhân hiểu các cách dùng quan trọng. Mục đích của thông báo tại biểu mẫu không phải chỉ tạo **bằng chứng đã hiển thị một câu**, mà là giúp người dùng **nắm được thông tin cần thiết để lựa chọn và thực hiện quyền trong bối cảnh thật**.

## 3. Phân biệt năm khái niệm dễ bị gộp làm một

| Khái niệm | Câu hỏi nó trả lời | Ví dụ | Lỗi cần tránh |
| --- | --- | --- | --- |
| **Thông báo quyền riêng tư** | Dữ liệu được thu/dùng thế nào, vì sao, ai nhận và quyền nào áp dụng? | “Email dùng để tạo tài khoản và gửi thông tin truy cập.” | Coi việc đọc một đoạn văn là sự đồng ý cho mọi xử lý. |
| **Cơ sở xử lý** | Tổ chức dựa trên căn cứ/điều kiện nào theo luật áp dụng? | Hồ sơ căn cứ riêng cho đăng nhập, marketing và nghiên cứu. | Chọn căn cứ tùy tiện sau khi đã thu dữ liệu. |
| **Sự đồng ý** | Trong hoạt động thực sự dựa vào đồng ý, cá nhân có thực hiện một lựa chọn đáp ứng điều kiện không? | Ô chọn tùy chọn nhận bản tin nếu khung áp dụng yêu cầu/cho phép cách đó. | Checkbox được chọn sẵn hoặc gộp với điều kiện không liên quan. |
| **Tùy chọn sản phẩm** | Người dùng muốn bật tính năng/kênh nào? | Bật hoặc tắt nhắc lịch qua SMS. | Nói nút tắt thay đổi xử lý backend nhưng thực tế chỉ ẩn UI. |
| **Điều kiện sử dụng dịch vụ** | Điều kiện nào cần để thực hiện chức năng thật sự? | Email dùng cho đăng nhập nếu đây là cách hệ thống được thiết kế. | Gắn marketing không cần thiết thành điều kiện bắt buộc để học. |

### 3.1. “Tôi đã đọc” không tự bằng “Tôi đồng ý”

Nút hoặc checkbox “Tôi đã đọc chính sách quyền riêng tư” có thể ghi nhận một hành động giao diện, nhưng **không tự tạo sự đồng ý hợp lệ** cho mọi mục đích. Ngược lại, không phải mọi hoạt động xử lý đều cần checkbox đồng ý: phải đánh giá **đúng căn cứ và điều kiện** cho mỗi hoạt động.

### 3.2. Notice không hợp thức hóa thu thập thừa

Câu “Chúng tôi sẽ thu vị trí chính xác để cải thiện trải nghiệm” **không tự chứng minh việc thu GPS là cần thiết, hợp pháp hoặc tương xứng**. Phải xem chức năng, mục đích, căn cứ, rủi ro, biện pháp và quyền.

### 3.3. Chấp nhận điều khoản dịch vụ không tự bao phủ marketing

Điều khoản dịch vụ, thông báo quyền riêng tư và lựa chọn marketing có thể liên quan nhau nhưng **không nên gộp thành một ô** khiến người dùng không phân biệt được dịch vụ chính với hoạt động tùy chọn.

## 4. Thông báo tại biểu mẫu phải chứa thông tin gì?

Không có một đoạn văn cố định cho mọi form. Hãy bắt đầu từ **hoạt động xử lý thực tế** và những thông tin quan trọng ngay tại điểm thu.

### 4.1. Sáu câu hỏi nền tảng

1. **Thu thông tin gì?** Ví dụ email, tên, vị trí, ảnh, kết quả bài học, dữ liệu từ thiết bị.
2. **Để làm gì?** Diễn đạt mục đích cụ thể, không chỉ “nâng cao dịch vụ”.
3. **Bắt buộc hay tùy chọn?** Nếu không cung cấp thì chức năng nào không thực hiện được?
4. **Ai có thể nhận hoặc sử dụng?** Bên trong tổ chức, giảng viên, người quản lý, nhà cung cấp hoặc bên nhận khác trong phạm vi phù hợp.
5. **Lưu trong bao lâu hoặc theo tiêu chí nào?** Khi thông tin này quan trọng tại điểm thu, giải thích ngắn và dẫn tới phần đầy đủ.
6. **Người dùng có quyền/lựa chọn nào và tìm ở đâu?** Kênh thực hiện quyền, quản lý tùy chọn, liên hệ và chính sách đầy đủ.

Còn phải xác định **những nội dung bắt buộc khác theo luật áp dụng** như chủ thể chịu trách nhiệm, căn cứ, chi tiết chuyển dữ liệu, quyền cụ thể hoặc thông tin liên hệ; lời giải thích ngắn tại trường **không nhất thiết chứa đủ mọi nghĩa vụ**.

### 4.2. Ma trận thông tin theo ngữ cảnh

| Bối cảnh | Điều người dùng cần biết ngay | Nơi giải thích sâu hơn |
| --- | --- | --- |
| Đăng ký bằng email | Mục đích tạo tài khoản, thông báo cần thiết, có dùng marketing riêng không. | Chính sách đầy đủ về căn cứ, quyền, lưu giữ và bên nhận. |
| Số điện thoại tùy chọn | Dùng cho cuộc gọi/SMS nào, có bắt buộc không, thay đổi được không. | Chi tiết nhà cung cấp liên lạc và lựa chọn nếu có. |
| Tải ảnh hoặc bài tập | Ai xem, nội dung có thông tin người khác không, có dùng AI/chấm tự động không khi áp dụng. | Quy định dữ liệu tải lên, quyền, thời hạn và bên nhận. |
| Chia sẻ vị trí | Chính xác hay gần đúng, có thu nền không, dùng một lần hay thường xuyên. | Mục đích, quyền hệ điều hành, lịch sử và các cách dùng khác. |
| Trắc nghiệm năng lực | Kết quả phục vụ phản hồi học tập hay được gửi tới quản lý/HR. | Điều kiện xử lý, giải thích đánh giá, quyền liên quan. |
| Đăng ký nhận bản tin | Nội dung được gửi và cách dừng. | Thông tin tiếp thị, lựa chọn, đối tác theo phạm vi. |
| Bật gợi ý AI | Dữ liệu nào làm đầu vào, ai xử lý và tính năng ảnh hưởng thế nào. | Giải thích nhà cung cấp, dữ liệu dẫn xuất, thời hạn và quyền. |

### 4.3. Thông tin “bất ngờ” cần được ưu tiên

Một form chỉ thu email để đăng nhập có thể không cần kể hết mọi chi tiết trong dòng helper. Nhưng nếu trường email còn dùng để tạo hồ sơ marketing, hoặc bài làm còn dùng để chấm điểm nhân viên, đó là **những cách dùng quan trọng không nên che trong link ở cuối**.

**Thông báo theo ngữ cảnh không có nghĩa được bỏ qua thông tin bắt buộc**; nó giúp chọn nơi và mức chi tiết để cá nhân dễ thấy và hiểu.

## 5. Kiến trúc thông báo nhiều lớp

Một mô hình hữu ích là **progressive disclosure** — cung cấp thông tin từng lớp, nhưng không giấu các điểm quan trọng ở nơi khó tiếp cận.

| Lớp | Vị trí | Nội dung | Điều kiện chất lượng |
| --- | --- | --- | --- |
| **Lớp 1 — tại trường/hành động** | Cạnh nhãn, ngay trước upload, cạnh checkbox hoặc nút bật tính năng. | Mục đích, bắt buộc/tùy chọn, điểm quan trọng hoặc khác kỳ vọng. | Ngắn, rõ, hiện khi cần; không dựa vào hover duy nhất. |
| **Lớp 2 — giải thích theo ngữ cảnh** | Expand/collapse, liên kết “Tìm hiểu cách dữ liệu được dùng”, panel phù hợp. | Bên nhận, loại dữ liệu, thời hạn, quyền, hệ quả và ví dụ. | Dễ mở trên mobile, hỗ trợ bàn phím/screen reader. |
| **Lớp 3 — thông báo đầy đủ** | Trang/chức năng chính sách có địa chỉ ổn định. | Toàn bộ thông tin bắt buộc theo quy định và hoạt động. | Chính xác, tìm được, có phiên bản và ngôn ngữ phù hợp. |

### 5.1. Ba lớp không phải giấy phép giấu thông tin

Nếu một form chuyển bài tập sang AI của bên thứ ba, việc này có thể quan trọng đến mức **phải được nêu tại lớp 1 hoặc lớp 2 đủ rõ** theo điều kiện áp dụng. Không thể chỉ ẩn dòng “có thể dùng bên thứ ba” ở cuối chính sách rồi nói rằng đã thông báo theo nhiều lớp.

### 5.2. Vị trí đặt

Các nguyên tắc thực hành:

- Helper text sát với trường cần giải thích, **trước khi người dùng nhập dữ liệu** nếu có ý nghĩa quyết định.
- Thông báo cho upload nên ở **trước nút chọn tệp**, không chỉ sau khi tải lên thành công.
- Với các tính năng nhạy cảm, lời giải thích nên gần nút **Bật/Đồng ý/Gửi**, không phải một trang trước đó không được nhắc lại.
- Link đầy đủ không nên mở một luồng làm mất dữ liệu đang nhập.
- Nội dung quan trọng không chỉ hiện trong tooltip khi rê chuột; mobile và người dùng bàn phím có thể không thấy.
- Không đặt dưới vùng bị bàn phím ảo che hoặc giữa nhiều nhãn không liên quan.
- Phải đủ tương phản, kích thước và khoảng cách để người dùng đọc được.

## 6. Viết lời thông báo theo công thức ngắn, đúng thực tế

Một công thức cho lớp 1 là:

> **[Trường dữ liệu]** — Chúng tôi dùng [dữ liệu] để [mục đích cụ thể]. [Bắt buộc/tùy chọn và hệ quả]. [Thông tin cần chú ý, cách thay đổi hoặc liên kết].

Nhưng công thức **không thay thế việc hiểu luồng backend**. Nếu hệ thống còn mục đích khác, cần phân lớp thông tin đầy đủ hoặc thay đổi thiết kế.

### 6.1. Trước và sau

| Cách viết chưa tốt | Cách viết có ích hơn — chỉ sử dụng khi đúng với hệ thống |
| --- | --- |
| “Chúng tôi thu thập dữ liệu để nâng cao trải nghiệm.” | “Chúng tôi lưu bài đang học để bạn tiếp tục đúng vị trí khi đăng nhập lại.” |
| “Số điện thoại của bạn sẽ được xử lý phù hợp.” | “Số điện thoại không bắt buộc. Nếu cung cấp, chúng tôi dùng để gửi nhắc lịch học qua SMS theo lựa chọn của bạn.” |
| “Đồng ý cho chúng tôi và đối tác sử dụng mọi thông tin.” | “Nhận bản tin giới thiệu khóa học (tùy chọn). Bạn có thể đổi lựa chọn qua cài đặt hoặc đường dẫn trong email.” |
| “Hình ảnh có thể được lưu và phân tích.” | “Ảnh bài tập được giảng viên được phân quyền xem để phản hồi; xem thêm thời hạn lưu và bên cung cấp lưu trữ.” |
| “Dữ liệu dùng cho phân tích hiệu năng.” | “Chúng tôi thu mã lỗi và loại thiết bị để tìm nguyên nhân video không phát; không cần nội dung bài tập cho mục đích này.” |
| “Chúng tôi có thể chia sẻ dữ liệu với bên thứ ba.” | “Dịch vụ [loại nhà cung cấp] hỗ trợ lưu tệp bạn tải lên; xem thông tin bên nhận và điều kiện xử lý.” |
| “Kết quả dùng cho các mục đích thích hợp.” | “Kết quả bài kiểm tra được hiển thị cho bạn và [nhóm người nhận thực tế]; nếu dùng cho đánh giá lao động, phải giải thích đúng mục đích đó.” |
| “Dữ liệu được giữ khi cần.” | “Dữ liệu được giữ theo [tiêu chí cụ thể] trong chính sách; sau mốc đó chúng tôi xử lý theo các nghĩa vụ/ngoại lệ áp dụng.” |

Các câu sau **không phải xác nhận** rằng nền tảng cụ thể chỉ làm những việc được nêu. Nếu thông tin thực tế khác, phải sửa câu hoặc hệ thống.

### 6.2. Tránh các từ làm rỗng ý nghĩa

Các cụm như **“có thể”, “đôi khi”, “cho các lợi ích phù hợp”, “vì trải nghiệm tốt hơn”, “bao gồm nhưng không giới hạn”, “bên thứ ba đáng tin cậy”** có thể khiến cá nhân không biết hoạt động nào thực sự xảy ra.

Không phải mọi từ “có thể” đều sai — có những hoạt động có điều kiện. Khi dùng, phải giải thích **điều kiện nào kích hoạt, dữ liệu gì và mục đích gì**.

### 6.3. Không hứa tuyệt đối

Không viết:

- “Chúng tôi không bao giờ chia sẻ dữ liệu” khi có nhà cung cấp hạ tầng nhận dữ liệu trong vai trò xử lý.
- “Xóa hoàn toàn mọi nơi ngay lập tức” khi backup có vòng đời riêng và nghĩa vụ giữ hợp lệ.
- “Bạn kiểm soát tất cả dữ liệu” khi một số quyền có điều kiện hoặc ngoại lệ.
- “Chỉ bạn xem bài làm” nếu giảng viên hoặc bộ phận hỗ trợ được phép truy cập.
- “AI không bao giờ lưu” khi chưa kiểm tra sản phẩm, cấu hình và điều kiện nhà cung cấp.

**Câu ngắn mà sai có thể gây hại hơn câu dài nhưng chính xác.**

## 7. Trường bắt buộc và trường tùy chọn

### 7.1. Dấu sao không đủ

Một dấu `*` cạnh nhãn chỉ cho biết có thể là trường bắt buộc, nhưng không giải thích **vì sao cần** hoặc điều gì xảy ra nếu không cung cấp.

Ví dụ:

~~~text
Địa chỉ email *
Dùng để đăng nhập và nhận liên kết xác thực tài khoản.

Tên hiển thị *
Dùng trên chứng nhận và trang học của bạn.

Số điện thoại (không bắt buộc)
Chỉ dùng cho thông báo qua điện thoại khi bạn bật kênh này.
~~~

Các câu này chỉ hợp lý nếu mục đích thật khớp với từng trường. Nếu chứng nhận không cần tên hiển thị, yêu cầu bắt buộc tên có thể cần xem lại.

### 7.2. Bắt buộc để làm gì?

Phân biệt:

- **Bắt buộc kỹ thuật:** hệ thống hiện tại không hoạt động nếu thiếu.
- **Cần thiết cho chức năng:** trường có lý do nghiệp vụ thực sự.
- **Bắt buộc pháp lý/hợp đồng:** nghĩa vụ thực tế có thể yêu cầu một số thông tin.
- **Tùy chọn:** không cần cho dịch vụ chính; không được thiết kế gây nhầm lẫn như điều kiện bắt buộc.

**“Database đặt NOT NULL” không phải lập luận đủ để coi dữ liệu là cần thiết theo nguyên tắc tối thiểu hóa.** Có thể phải thay schema hoặc quy trình.

### 7.3. Nếu bỏ trống trường tùy chọn

Kiểm tra:

- Form có cho gửi không?
- API có mặc định thêm dữ liệu từ hồ sơ khác không?
- SDK có vẫn đọc giá trị từ thiết bị không?
- Hệ thống có tiếp tục gửi thông báo qua kênh người dùng không chọn không?
- Chức năng chính có bị giảm một cách không liên quan không?

Lời “không bắt buộc” phải **phù hợp cả frontend lẫn backend**.

## 8. Thông báo và lựa chọn cho marketing

### 8.1. Tách mục đích quảng bá khỏi cung cấp dịch vụ

Nếu email dùng cho đăng nhập đồng thời có thể dùng cho marketing, không nên ẩn mục đích marketing trong cùng câu với tạo tài khoản.

Minh họa giao diện:

~~~text
EMAIL *
[______________________________________]
Dùng để tạo tài khoản, xác thực và gửi thông tin cần thiết về khóa học.

[ ] Nhận bản tin giới thiệu khóa học mới (tùy chọn)
Nếu chọn, bạn sẽ nhận thông tin quảng bá theo phạm vi được giải thích.
Bạn có thể thay đổi lựa chọn hoặc ngừng nhận theo cách được cung cấp.

[Đọc thông tin chi tiết về dữ liệu và quyền của bạn]
[Tạo tài khoản]
~~~

Chỉ dùng checkbox nếu đây là **cơ chế lựa chọn phù hợp với căn cứ/điều kiện thực sự áp dụng**. Không suy rằng mọi nơi bắt buộc có cùng loại checkbox. Với xử lý marketing có quy định riêng, phải xem điều kiện và quyền theo từng thị trường, kênh và hoạt động.

### 8.2. Không dùng dark patterns

Tránh:

- Tích sẵn lựa chọn mà không đáp ứng điều kiện pháp lý tương ứng.
- Nút đồng ý lớn, nút từ chối mờ hoặc nằm xa không cần thiết.
- “Bạn có chắc muốn bỏ lỡ cơ hội?” lặp nhiều lần để gây áp lực.
- Gộp marketing với điều khoản dùng nền tảng.
- Buộc cung cấp số điện thoại để bật một chức năng không cần điện thoại.
- Sau khi người dùng từ chối vẫn hỏi lại qua nhiều màn hình mà không có lý do phù hợp.

Thiết kế nên **thẳng thắn, có thể kiểm chứng và không trừng phạt lựa chọn hợp lệ**.

### 8.3. Notice cần đi cùng cơ chế thực thi

Nếu người dùng không chọn bản tin:

- Trạng thái lựa chọn phải được gửi/ghi nhận đúng.
- Backend không đưa người dùng vào danh sách gửi cho mục đích phụ thuộc lựa chọn đó.
- Job đã xếp hàng và bên nhận được điều phối theo yêu cầu áp dụng.
- Khi người dùng thay đổi lựa chọn hoặc phản đối, hệ thống cập nhật toàn tuyến cần thiết.
- Không đổi nhãn “newsletter” thành “service update” để tiếp tục gửi quảng bá.

## 9. Thời điểm xuất hiện thông báo

Một sản phẩm có thể thu dữ liệu **trước khi người dùng nhấn Submit**, vì SDK, tính năng autocomplete, tải tệp xem trước hoặc request kiểm tra trường chạy ngay khi nhập.

### 9.1. Những mốc có thể phát sinh xử lý

| Mốc | Dữ liệu nào có thể đã được xử lý? | Yêu cầu thiết kế |
| --- | --- | --- |
| Mở màn hình form | Analytics, SDK, ID thiết bị, event page view. | Đánh giá thông báo/căn cứ và điều kiện trước sự kiện thu tương ứng. |
| Focus vào trường | Event focus/blur, nội dung autocomplete. | Không thu dữ liệu không cần chỉ vì theo dõi UX. |
| Đang gõ | Kiểm tra trùng email, search suggestion, autosave. | Thông báo đúng lúc, giảm gửi dữ liệu từng ký tự. |
| Chọn file | Metadata, thumbnail, preview tại client. | Giải thích trước việc file được upload, có người khác trong file không. |
| Tải file lên tự động | File có thể đã tới server trước khi người dùng nhấn Gửi. | Không đặt notice chỉ sau nút Submit. |
| Nhấn Submit | Toàn bộ payload gửi backend và có thể tới đối tác. | Mục đích, lựa chọn và giới hạn phải đã rõ, được thực thi. |
| Sau Submit | Email, báo cáo, profiling, pipeline phân tích. | Notice phải phản ánh cách dùng tiếp thực tế; thay đổi mục đích cần đánh giá riêng. |

### 9.2. Đừng chỉ nghĩ tới form HTML

Điểm thu còn có thể là:

- Ứng dụng mobile: cảm biến, camera, microphone, thông tin thiết bị.
- Chatbot: nội dung người dùng gõ, file đính kèm.
- Import CSV của doanh nghiệp: dữ liệu người được nhập, có thể không trực tiếp tương tác.
- API công khai: khách hàng gửi dữ liệu người dùng cuối.
- SDK hoặc cookie: theo dõi trước khi người dùng mở form.
- Webcam hoặc nhận diện tài liệu: dữ liệu hình ảnh/âm thanh có rủi ro riêng.
- AI assistant: prompt và context gửi từ sản phẩm tới công cụ xử lý.

**Thông báo tại biểu mẫu là một phần trong thiết kế thu thập minh bạch, không phải giải pháp duy nhất cho mọi luồng thu.**

## 10. Form nhiều bước và wizard

Một form đăng ký có thể gồm:

1. Tạo tài khoản.
2. Thiết lập hồ sơ.
3. Chọn cách nhận thông báo.
4. Tải giấy tờ/chứng nhận.
5. Bật gợi ý cá nhân hóa.

Không nên chỉ hiện một notice ở bước 1 với giả định người dùng sẽ nhớ mọi cách dùng ở các bước sau. Mỗi khi phát sinh **loại dữ liệu, mục đích hoặc tác động mới**, nên đưa thông tin theo ngữ cảnh ở bước tương ứng.

### 10.1. Nguyên tắc thiết kế

- Notice chung ngắn ở đầu; giải thích riêng cạnh trường/nhóm trường đặc biệt.
- Khi form đổi nhánh, notice phải cập nhật cho **nhánh thực sự được hiển thị**.
- Không để một lựa chọn ở bước trước tự bật hoạt động mới ở bước sau mà không có cơ sở phù hợp.
- Nếu thay đổi ý định, người dùng có thể quay lại sửa lựa chọn theo điều kiện.
- Khi lưu bản nháp, giải thích **dữ liệu nào đã được lưu trước khi gửi hoàn tất** nếu đây là điểm quan trọng.
- Khi hết phiên, có quy tắc xử lý dữ liệu nháp, file tạm và request chưa hoàn tất.

### 10.2. Lời thông báo ở bước tải tệp

~~~text
BƯỚC 4/5 — Tải chứng nhận đào tạo

[Chọn tệp]
Chỉ tải tài liệu cần để xác minh kết quả đào tạo.
Tệp có thể chứa dữ liệu cá nhân của bạn hoặc người khác.
Hãy che thông tin không liên quan trước khi tải lên khi phù hợp.

Tài liệu được dùng cho [mục đích xác minh cụ thể] và được
[nhóm có thẩm quyền] truy cập trong phạm vi được nêu.
[Xem thời hạn lưu, bên cung cấp lưu trữ và quyền liên quan]
~~~

Các chỗ trong ngoặc vuông phải được điền bằng **thực tế đã xác minh**. Nếu giảng viên, bộ phận HR hoặc AI cùng xử lý, cần giải thích đúng những bên/mục đích quan trọng.

## 11. Dữ liệu nhạy cảm và bối cảnh tác động cao

Một biểu mẫu có thể yêu cầu thông tin sức khỏe, sinh trắc, hoàn cảnh gia đình, giấy tờ nhận diện, đánh giá hiệu suất hoặc dữ liệu có tác động đáng kể trong bối cảnh. Độ nhạy cảm và điều kiện pháp lý cần được **đánh giá theo luật áp dụng**, không suy từ tên trường.

### 11.1. Những câu hỏi bắt buộc phải hỏi trước khi viết microcopy

1. Chức năng có thật sự cần trường đó không?
2. Có phương án ít dữ liệu hơn, ví dụ xác nhận đủ điều kiện thay vì thu toàn bộ hồ sơ không?
3. Ai là chủ thể dữ liệu và có người đại diện hợp lệ không?
4. Các điều kiện xử lý tăng cường hoặc giới hạn riêng theo luật nào?
5. Có ai khác nhận, kiểm tra hoặc đưa dữ liệu vào mô hình không?
6. Có chính sách lưu giữ/xóa riêng cho bản gốc và bản sao không?
7. Người dùng có thể thực hiện quyền gì và ở đâu?
8. Có cần đánh giá tác động quyền riêng tư hoặc quyết định chuyên môn trước triển khai không?

### 11.2. Không giải quyết bằng một dòng “dữ liệu của bạn được bảo mật”

Bảo mật là điều kiện quan trọng nhưng **không tự giải quyết mục đích, căn cứ, minimization, quyền, chia sẻ hoặc thời hạn**. Khi form thu dữ liệu tác động cao, lời giải thích phải sát mục đích, đồng thời hệ thống phải có kiểm soát thực tế.

### 11.3. Giảm chi tiết của dữ liệu đầu vào

Ví dụ nếu mục tiêu chỉ xác định người học có đủ điều kiện tham gia một chương trình, không nên mặc định yêu cầu upload toàn bộ hồ sơ nhạy cảm nếu có cách xác minh ít thông tin hơn và phù hợp nghĩa vụ.

## 12. Trẻ em, người đại diện và khả năng đọc hiểu

Thông báo dành cho người lớn không tự phù hợp với trẻ em hoặc người có nhu cầu tiếp cận khác.

### 12.1. Viết theo người thực sự sử dụng

Nếu có trẻ em, có thể cần cách diễn đạt dễ hiểu hơn, phân biệt nội dung cho trẻ và người có thẩm quyền đại diện theo khung áp dụng. Ví dụ:

> “Chúng mình lưu bài bạn đã học để lần sau bạn học tiếp. Người được phân quyền hỗ trợ lớp học có thể xem phần tiến độ cần thiết. Bạn có thể hỏi [kênh hỗ trợ phù hợp] nếu muốn biết thêm.”

Câu này chỉ dùng nếu **đúng người nhận và mục đích thực tế**. Không tự chọn ngưỡng tuổi hoặc coi người lớn bất kỳ có tài khoản “phụ huynh” luôn có toàn quyền đối với dữ liệu trẻ.

### 12.2. Xác minh đại diện không nên thu thừa

Nếu một form cần xác định quan hệ đại diện, đừng mặc định yêu cầu ảnh giấy tờ đầy đủ của mọi người. Cần đánh giá thẩm quyền, mức xác minh cần thiết và phương án ít dữ liệu hơn.

### 12.3. Ngôn ngữ và khả năng đọc

- Dùng từ thông thường và ví dụ gần bối cảnh.
- Giải nghĩa thuật ngữ hiếm; không ép người dùng hiểu `processor`, `profiling` hoặc `legitimate interest` trong một ô nhỏ.
- Không dùng câu quá dài, nhiều phủ định.
- Có bản dịch phù hợp nhóm người được phục vụ khi cần.
- Kiểm thử bằng người có trình độ và nhu cầu khác nhau.
- Không dựa duy nhất vào màu hoặc biểu tượng để truyền đạt “tùy chọn” và “bắt buộc”.

## 13. Dữ liệu của người khác trong đầu vào

Một điểm khó là **người thao tác biểu mẫu không nhất thiết là chủ thể của toàn bộ dữ liệu bên trong**.

Ví dụ:

- Người học tải ảnh màn hình có tên và tin nhắn của bạn học.
- Quản lý nhập danh sách nhân viên để tạo lớp học.
- Phụ huynh nhập thông tin của trẻ.
- Nhân viên hỗ trợ dán nội dung email khách hàng vào ticket.
- Người dùng đưa nội dung hồ sơ cá nhân của bên thứ ba vào prompt AI.

### 13.1. Không dựa vào checkbox của người gửi để hợp thức hóa toàn bộ

Một câu như “Tôi đồng ý thay mặt mọi người có trong tài liệu” **không tự chứng minh người gửi có thẩm quyền**, cũng không giải quyết mọi nghĩa vụ về thu gián tiếp hoặc dữ liệu bên thứ ba.

### 13.2. Lời nhắc thu tối thiểu trước upload

~~~text
Trước khi gửi:
- Chỉ tải lên thông tin cần để xử lý bài tập/yêu cầu này.
- Che tên, số điện thoại, mã định danh hoặc nội dung của người khác
  nếu không cần cho mục đích.
- Không tải giấy tờ nhạy cảm ngoài phạm vi được yêu cầu.
- Nếu bạn gửi thông tin thay mặt người khác, hãy bảo đảm có
  thẩm quyền và đáp ứng các điều kiện áp dụng.
[Xem cách chúng tôi xử lý dữ liệu trong tài liệu]
~~~

Đây là **hướng dẫn giảm dữ liệu**, không thay cho đánh giá căn cứ, thông báo thu gián tiếp hoặc điều kiện về người đại diện.

### 13.3. Cần kiểm soát kỹ thuật

Ngoài microcopy:

- Giới hạn loại tệp, kích thước, trường được nhập và nơi gửi.
- Tránh tự động lưu ảnh chụp vào log/debug.
- Có bước kiểm tra hoặc che dữ liệu không cần khi phù hợp.
- Phân quyền người được xem nội dung.
- Quản lý tệp tạm, bản xem trước, bản xuất và thời hạn.
- Đánh giá vendor lưu trữ hoặc AI nếu có tích hợp.

## 14. Mobile, SDK, cảm biến và quyền hệ điều hành

Trong ứng dụng mobile, lời nhắc của hệ điều hành xin quyền camera, vị trí hoặc micro **không tự thay cho thông báo quyền riêng tư của ứng dụng**.

### 14.1. Giải thích trước lời nhắc hệ điều hành

Ví dụ với tính năng **quét QR để điểm danh lớp học**:

> “Chúng tôi cần camera để đọc mã QR khi bạn bấm quét. Ứng dụng không cần gửi hình ảnh liên tục cho mục đích này. [Xem thêm]”

Chỉ dùng nếu đúng với việc xử lý thực tế. Nếu ảnh được tải lên server hoặc phân tích thêm, phải giải thích đúng.

### 14.2. Location: phân biệt một lần và liên tục

“Dùng vị trí để tìm lớp gần bạn” chưa đủ nếu app còn thu nền hoặc lưu lịch sử vị trí chính xác. Cần giải thích:

- Vị trí chính xác hay gần đúng.
- Thu một lần, khi dùng tính năng hay khi app chạy nền.
- Dùng cho gợi ý, điểm danh, chống gian lận hoặc mục đích khác.
- Có lưu lịch sử và chia sẻ với bên nhận không.
- Cách thay đổi quyền hệ điều hành hoặc lựa chọn phù hợp.

### 14.3. SDK có thể thu trước màn hình đăng ký

Một SDK phân tích được khởi tạo khi mở app có thể gửi định danh thiết bị, sự kiện hoặc metadata. Nếu lời thông báo chỉ xuất hiện tại bước đăng ký thứ ba, cần kiểm tra **dữ liệu đã được thu trước đó dưới điều kiện nào**. Đôi khi giải pháp là thay thứ tự khởi tạo SDK hoặc cấu hình thu tối thiểu, không phải chỉ chuyển notice lên cao hơn.

## 15. Form theo ngữ cảnh với AI và xử lý suy luận

Một trường nhập “Bạn muốn học gì?” có thể được dùng chỉ để tìm khóa học, hoặc được dùng làm prompt gửi tới AI, lưu lịch sử và tạo hồ sơ sở thích. Những luồng đó không giống nhau.

### 15.1. Các lớp xử lý cần phân biệt

| Thành phần | Câu hỏi cần xác định |
| --- | --- |
| Input người dùng | Có lưu nguyên văn, trong bao lâu và cho mục đích nào? |
| Thông tin ngữ cảnh | Có gửi thêm lịch sử học, email, nhóm nhân sự hoặc tài liệu không? |
| Nhà cung cấp AI | Bên nhận nào, vai trò gì, dùng dữ liệu tiếp theo điều kiện nào? |
| Log/prompt history | Có giữ prompt, output, metadata và ID người học không? |
| Embedding/nhãn suy luận | Có tạo thuộc tính hoặc hồ sơ có thể liên kết về cá nhân không? |
| Kết quả | Ai được xem, có dùng để đánh giá người học hoặc quyết định quan trọng không? |
| Quyền/lưu/xóa | Có cách truy cập, sửa, phản đối/xóa trong điều kiện áp dụng không? |

### 15.2. Ví dụ thông báo ở ô gợi ý

~~~text
Bạn muốn cải thiện kỹ năng nào?
[______________________________________]

Nếu bật "Gợi ý theo hồ sơ học", hệ thống sẽ sử dụng chủ đề
bạn nhập cùng [những dữ liệu học tập đã được xác định] để
đề xuất nội dung. [Xem dữ liệu, bên xử lý và cách quản lý lựa chọn]

[ ] Bật gợi ý cá nhân hóa (nếu là lựa chọn tùy chọn phù hợp)

[Tiếp tục]
~~~

Một checkbox chỉ có ý nghĩa nếu **đúng cơ chế pháp lý và được backend thực thi**. Nếu tính năng sử dụng căn cứ khác, phải thiết kế lời thông báo và quyền cho phù hợp, không giả vờ rằng mọi hoạt động AI đều dựa trên consent.

### 15.3. Không gọi dữ liệu suy luận là “phi cá nhân” tùy tiện

Một nhãn “quan tâm khóa bảo mật” gắn mã tài khoản có thể vẫn là dữ liệu cá nhân dù không xuất hiện trực tiếp trong form. Việc thông báo ngay điểm thu nên làm rõ **mục đích suy luận quan trọng** thay vì chỉ nói “chúng tôi thu các thông tin bạn nhập”.

## 16. Bản đồ dữ liệu làm nền cho nội dung thông báo

Muốn viết đúng câu “dữ liệu được dùng để...”, cần hiểu **field-to-purpose mapping**.

### 16.1. Từ trường biểu mẫu đến hệ thống xử lý

~~~mermaid
flowchart LR
    A["Người học mở biểu mẫu"] --> B["Trường email / tên / tùy chọn"]
    B --> C["Frontend validation và autosave nếu có"]
    C --> D["API thu dữ liệu"]
    D --> E["Tài khoản / hồ sơ học"]
    D --> F["Event và log"]
    E --> G["Thông báo dịch vụ"]
    E --> H["Kho phân tích theo mục đích"]
    E --> I["Bên xử lý ngoài nếu có"]
    J["Purpose + Lawful basis + Notice registry"] -.-> B
    J -.-> D
    J -.-> G
    J -.-> H
    J -.-> I
~~~

Những mũi tên là **luồng tham khảo cần được xác minh**, không phải khẳng định mọi nền tảng học tập dùng dữ liệu như nhau. Với mỗi đường đi thực tế, cần xác định mục đích, căn cứ, bên nhận, thời hạn và quyền để viết notice chính xác.

### 16.2. Bảng field-to-purpose

| Trường/nguồn | Mục đích ứng viên | Bắt buộc? | Phải xác minh trước khi viết notice |
| --- | --- | --- | --- |
| Email | Tài khoản, liên hệ thiết yếu, marketing tùy điều kiện. | Theo nhu cầu từng mục đích. | Có thêm vào CRM/marketing tự động không? |
| Tên hiển thị | Hồ sơ, chứng nhận, danh sách lớp. | Theo chức năng thật. | Giảng viên/HR có xem không; có bị công khai không? |
| Số điện thoại | Liên hệ khẩn cấp hoặc nhắc lịch nếu thực sự có. | Có thể tùy chọn. | Những người nhận và bên gửi SMS nào? |
| Lịch sử học | Tiếp tục bài, báo cáo, gợi ý. | Không nhất thiết người dùng nhập trực tiếp. | Có dùng cho chấm điểm lao động hoặc AI không? |
| File bài tập | Chấm/nhận phản hồi. | Theo hoạt động. | Có dữ liệu của người khác, AI, đối tác lưu trữ? |
| Vị trí | Tìm lớp gần, điểm danh. | Theo tính năng. | Có thu nền, lưu lịch sử hoặc dùng chống gian lận không? |
| Event SDK | Phân tích lỗi, đo hành vi. | Có thể thu tự động. | Khởi tạo lúc nào, ID nào, bên nhận và căn cứ gì? |

### 16.3. Quy tắc quan trọng: cùng trường, nhiều mục đích

Một email được giữ để đăng nhập **không tự được dùng cho quảng cáo** chỉ vì nó ở cùng database. Thông báo có thể tách mục đích tại lớp 1 hoặc lớp 2, và hệ thống phải hỗ trợ giới hạn sử dụng theo mục đích.

Nếu một dữ liệu dùng cho mục đích A và B, việc kết thúc B không nhất thiết buộc xóa email dùng cho A có căn cứ phù hợp, nhưng **luồng B phải được xem xét và dừng/hạn chế đúng điều kiện**.

## 17. Từ bản đồ mục đích đến schema notice

Để giảm lệch giữa pháp lý, UX và kỹ thuật, có thể quản lý metadata cho mỗi nhóm trường.

### 17.1. Mẫu YAML chính sách tại điểm thu

~~~yaml
form_id: learner-registration-v1
form_owner: learning-product-team
language: vi
notice_version: draft-2026-11
notice_review_status: pending_legal_and_product_validation
fields:
  - field_id: email
    label: "Email"
    required: true
    purposes:
      - purpose_id: learner-account-access
        review_ref: pending
    inline_text: >-
      Dùng để tạo và xác thực tài khoản học.
    details_ref: privacy/account-access
  - field_id: phone
    label: "Số điện thoại"
    required: false
    purposes:
      - purpose_id: optional-phone-notifications
        review_ref: pending
    inline_text: >-
      Không bắt buộc. Chỉ dùng cho thông báo qua điện thoại
      theo lựa chọn và điều kiện áp dụng.
    details_ref: privacy/phone-notifications
separate_optional_purposes:
  - purpose_id: course-marketing
    control_ref: pending_applicable_choice_design
    inline_text: "Nhận bản tin về khóa học mới nếu đủ điều kiện áp dụng."
data_flow_review:
  api_schema_ref: pending
  sdk_inventory_ref: pending
  recipient_register_ref: pending
  retention_policy_ref: pending
  dsr_handling_ref: pending
release_gate: not_approved
~~~

Mẫu cố ý có nhiều giá trị `pending`; **không dùng như cấu hình sản xuất** khi chưa xác minh mục đích, căn cứ, nội dung và hành vi hệ thống thực tế.

### 17.2. Trường metadata không nên thiếu

- `field_id` khớp schema/API.
- `purpose_id` mô tả mục đích cụ thể.
- `required` phản ánh nhu cầu thật của chức năng.
- `inline_text` và `details_ref` có nội dung đúng ngữ cảnh.
- `data_recipient_ref` hoặc danh mục bên nhận khi áp dụng.
- `retention_policy_ref` và logic dữ liệu nháp/tạm.
- `rights_channel_ref` cho những quyền tương ứng.
- `notice_version` và người phê duyệt/cách quản lý ngôn ngữ.
- `source_systems` để phát hiện SDK/log hoặc thu ngoài form.
- `change_triggers` để yêu cầu rà soát khi hệ thống biến đổi.

### 17.3. Nguồn sự thật phải liên kết thực tế

Một file YAML đẹp không có nghĩa backend tuân thủ. Cần kiểm tra **API contract, network request, server logs, marketing automation, vendor, thời hạn lưu và quyền chủ thể**. Một thay đổi ở SDK hoặc pipeline có thể khiến notice sai dù trang form không đổi một ký tự.

## 18. Thiết kế kỹ thuật để notice xuất hiện đúng lúc

### 18.1. Thời điểm hiển thị như một điều kiện sản phẩm

Có thể có các trạng thái:

- `notice_loading`: nội dung cần thiết chưa sẵn sàng.
- `notice_ready`: hiển thị đầy đủ nội dung phù hợp.
- `user_choosing`: người dùng tương tác với lựa chọn nếu áp dụng.
- `form_submitting`: frontend đang gửi dữ liệu.
- `submitted`: hệ thống xác nhận tiếp nhận.
- `notice_changed`: nội dung hoặc mục đích đã được thay đổi trong phiên.

Không cần phức tạp hóa mọi biểu mẫu đơn giản; mục tiêu là tránh tình trạng **thu dữ liệu hoặc bật một xử lý cần điều kiện trước khi người dùng nhận thông tin/được đưa ra lựa chọn phù hợp**.

### 18.2. Pseudocode về cổng gửi form

~~~typescript
type SubmissionDecision =
  | { action: "submit" }
  | { action: "block"; reason: string }
  | { action: "review"; reason: string };

function evaluateFormSubmission(input: {
  noticeReady: boolean;
  noticeVersionMatchesProcessing: boolean;
  requiredFieldsValid: boolean;
  optionalChoiceConditionMet: boolean;
  processingPolicyApproved: boolean;
}): SubmissionDecision {
  // Đây chỉ là kiểm tra trạng thái vận hành minh họa.
  // Căn cứ pháp lý, điều kiện consent và quyền phải được
  // đánh giá ở nguồn tin cậy, không suy từ một boolean client.
  if (!input.processingPolicyApproved) {
    return { action: "block", reason: "Processing scope not approved" };
  }
  if (!input.noticeReady || !input.noticeVersionMatchesProcessing) {
    return { action: "review", reason: "Notice or flow is inconsistent" };
  }
  if (!input.requiredFieldsValid) {
    return { action: "block", reason: "Required fields invalid" };
  }
  if (!input.optionalChoiceConditionMet) {
    return { action: "review", reason: "Optional purpose condition unmet" };
  }
  return { action: "submit" };
}
~~~

Hàm không giải quyết mọi tình huống: **backend phải xác thực, phân quyền, lọc trường, áp dụng căn cứ và giới hạn mục đích, và không tin các cờ do client tự gửi**. Các hoạt động thu xảy ra **trước submit** cũng phải được quản trị riêng.

### 18.3. Khi notice chưa tải được

Nếu thông báo quan trọng không hiển thị vì lỗi mạng nhưng form vẫn cho thu dữ liệu, người dùng có thể không được thông tin đúng thời điểm. Cách xử lý phù hợp tùy nghĩa vụ và chức năng: có thể giữ nội dung cần thiết được phân phối cùng app, trì hoãn hoạt động tùy chọn hoặc thiết kế fallback đã kiểm chứng.

Không nên để hệ thống **mặc định bật marketing hoặc chia sẻ SDK** chỉ vì dịch vụ notice gặp lỗi.

### 18.4. Khi người dùng quay lại form cũ

Một người mở form, để tab qua đêm rồi gửi khi mục đích hoặc thông báo đã thay đổi. Hệ thống cần xét khả năng:

- Nội dung có còn đúng với xử lý hiện tại?
- Có một hoạt động mới cần thông tin/lựa chọn bổ sung không?
- Có cần reload hoặc hiện lại phần thay đổi quan trọng trước khi gửi không?
- Ghi được phiên bản notice phù hợp với hành động thực tế không?

Không tự suy rằng một lần mở form cách đây nhiều tháng cho phép xử lý theo mục đích hoàn toàn mới.

## 19. Accessibility: thông báo dễ thấy với nhiều cách tương tác

### 19.1. Cạnh trường, không chỉ dựa vào màu sắc

Một đoạn helper text màu xám nhạt nhỏ dưới trường có thể không đọc được. Cần kiểm tra **tương phản, kích thước, thứ tự đọc, zoom, reflow và chế độ tối** khi sản phẩm hỗ trợ.

### 19.2. Screen reader và bàn phím

Nguyên tắc kỹ thuật:

- Nhãn có liên kết với input đúng cách.
- Nội dung helper quan trọng có quan hệ mô tả với input qua cơ chế accessibility phù hợp, ví dụ `aria-describedby` trong web khi thích hợp.
- Nút mở rộng thông báo dùng thành phần điều khiển có thể focus bằng bàn phím.
- Nội dung mở rộng có trạng thái và được thông báo hợp lý, không chỉ bật CSS.
- Khi có lỗi, lời giải thích quyền riêng tư không biến mất hoặc bị che.
- Không dựa vào tooltip chỉ hiện khi hover.

### 19.3. Ví dụ HTML có định hướng accessibility

~~~html
<label for="phone">Số điện thoại (không bắt buộc)</label>
<input
  id="phone"
  name="phone"
  type="tel"
  aria-describedby="phone-help"
/>
<p id="phone-help">
  Chỉ dùng để gửi nhắc lịch qua điện thoại khi bạn chọn kênh này.
  Bạn có thể bỏ trống.
</p>
<a href="/privacy/phone-notifications">
  Xem cách sử dụng dữ liệu và quyền liên quan
</a>
~~~

HTML chỉ minh họa cách liên kết nhãn/helper text. Việc dùng điện thoại phải **đúng nghiệp vụ, căn cứ và cơ chế lựa chọn**; cần kiểm thử bằng công nghệ hỗ trợ, không coi có `aria-describedby` là tự động đáp ứng mọi tiêu chuẩn accessibility.

## 20. Quản lý phiên bản và bằng chứng thông báo

Một câu hỏi thường gặp khi có yêu cầu quyền hoặc kiểm tra: **Người dùng đã được hiển thị thông tin nào ở thời điểm gửi?**

### 20.1. Phân biệt bằng chứng hiển thị và bằng chứng đồng ý

- **Bằng chứng notice:** phiên bản nội dung được phân phối, màn hình/flow, ngôn ngữ, thời điểm và cách hiển thị trong bối cảnh tương ứng.
- **Bằng chứng sự đồng ý khi áp dụng:** hoạt động lựa chọn, phạm vi mục đích, phiên bản thông tin liên quan, thời điểm và khả năng rút lại theo yêu cầu của khung pháp lý.

Không dùng `notice_shown=true` thay `consent_valid=true`. Ngược lại, có bằng chứng lựa chọn cũng không chứng minh mọi thông tin bắt buộc đã rõ hoặc backend đã giới hạn xử lý.

### 20.2. Nhật ký tối thiểu

Ví dụ JSON giả lập:

~~~json
{
  "event_id": "NOTICE-DEMO-006",
  "form_id": "learner-registration-v1",
  "notice_version": "draft-2026-11",
  "language": "vi",
  "surface": "registration-email-and-optional-marketing",
  "occurred_at": "2026-11-30T09:00:00+07:00",
  "subject_ref": "DEMO-LEARNER-001",
  "event_type": "notice_rendered",
  "consent_evidence_ref": null,
  "processing_decision_ref": "PENDING-REVIEW",
  "example_only": true
}
~~~

Đây là dữ liệu giả, không gợi ý phải lưu event “đã hiển thị” cho mọi field hoặc giữ lâu vô hạn. **Bằng chứng cần tương xứng**, hạn chế định danh, phân quyền và có thời hạn riêng. Các trường lưu cũng không nên tự khẳng định nội dung đã được đọc/hiểu chỉ vì UI render thành công.

### 20.3. Tránh tracking quyền riêng tư theo cách xâm lấn

Nếu nhóm UX muốn đo người dùng đọc notice trong bao nhiêu giây, hãy cân nhắc có thực sự cần tracking từng cá nhân không. Có thể đo **tỷ lệ hoàn thành task, hiểu nội dung trong nghiên cứu người dùng hoặc số lỗi hỗ trợ** bằng cách giảm nhận diện, thay vì ghi từng hover, click và thời gian xem với ID.

## 21. Đánh giá nội dung bằng sự kiện thay đổi

Một thông báo có thể đúng ngày phát hành và sai sau ba tháng vì sản phẩm thay đổi.

### 21.1. Trigger bắt buộc rà soát theo quy trình

- Thêm trường form hoặc đổi trường từ tùy chọn thành bắt buộc.
- Thêm mục đích marketing, phân tích, chấm điểm hoặc gợi ý AI.
- Thay nguồn thu, thêm SDK hoặc autosave.
- Thêm nhóm người có dữ liệu: trẻ em, nhân viên, người không có tài khoản.
- Đổi đối tác, bên xử lý phụ, vị trí xử lý hoặc mục đích dùng tiếp.
- Thay thời hạn lưu, rule xóa hoặc backup.
- Bổ sung quyết định tự động hoặc dữ liệu suy luận.
- Thay cơ chế xác minh, quyền hoặc điều kiện lựa chọn.
- Mở thêm thị trường/ngôn ngữ hoặc khu vực pháp lý mới.
- Phát hiện form có payload khác với lời giải thích.
- Có khiếu nại hoặc kiểm thử cho thấy người dùng hiểu sai mục đích.

### 21.2. Quy trình rà soát

~~~mermaid
flowchart TD
    A["Product đề xuất form hoặc data flow mới"] --> B["Xác định field, purpose, basis, recipient và lifecycle"]
    B --> C["Legal/Privacy kiểm tra nghĩa vụ và điều kiện"]
    C --> D["UX viết notice nhiều lớp theo đúng bối cảnh"]
    D --> E["Engineering ràng buộc API, SDK và kiểm soát mục đích"]
    E --> F["QA kiểm tra network, form state, a11y và lỗi"]
    F --> G{"Notice khớp xử lý thật?"}
    G -- "Chưa" --> H["Sửa text, giảm dữ liệu hoặc thay luồng"]
    H --> B
    G -- "Có" --> I["Phê duyệt theo thẩm quyền, phát hành phiên bản"]
    I --> J["Theo dõi thay đổi và đánh giá lại"]
    J --> A
~~~

Những tên bước chỉ là mẫu quản trị. **Không thể phê duyệt một nội dung chỉ vì người viết là pháp chế hoặc UI có một liên kết policy**; điều quan trọng là nội dung và hành vi hệ thống khớp nhau.

## 22. Quy trình biên tập thông báo tại điểm thu

### 22.1. Từ metadata kỹ thuật tới câu người dùng hiểu

Một quy trình tốt gồm:

1. Product mô tả **việc người dùng đang làm**.
2. Data/backend liệt kê **trường thật, dữ liệu tự thu, bên nhận và mục đích tiếp theo**.
3. Legal/privacy xác định **nội dung bắt buộc và những điều kiện/lựa chọn cần phản ánh**.
4. UX/content viết bản ngắn **đúng ngôn ngữ người dùng**.
5. Kiểm thử xem câu ngắn có khiến người dùng hiểu sai điều quan trọng không.
6. Kỹ thuật đối chiếu **form và request thực tế**.
7. Người có thẩm quyền duyệt phiên bản; compliance quản lý bằng chứng và trigger cập nhật.
8. Sau phát hành, theo dõi phản ánh, luồng mới và sai lệch để sửa.

### 22.2. Cách review từng câu

Với câu “Chúng tôi chỉ dùng email để tạo tài khoản”:

- **“Chỉ”** có đúng không? Hệ thống có gửi thông báo, marketing hoặc dùng cho analytics không?
- **“Email”** được đọc từ form hay cũng tự lấy từ nhà cung cấp đăng nhập?
- **“Tạo tài khoản”** bao gồm những hoạt động nào, có sự khác biệt đáng kể cần giải thích?
- **Bên nhận nào** tham gia gửi xác thực hoặc lưu trữ?
- **Lưu bao lâu** và những quy tắc liên quan?
- Người dùng có cần biết kênh quyền hoặc lựa chọn nào ngay tại đây không?

Nếu không thể xác minh, **đừng viết “chỉ”** hoặc các từ tuyệt đối. Có thể cần phân tách mục đích hoặc thay hệ thống để câu trở thành sự thật.

### 22.3. Dùng nội dung mẫu có điều kiện

Một thư viện microcopy giúp thống nhất cách viết, nhưng mỗi mẫu phải ghi **điều kiện được phép tái sử dụng**. Không tự copy câu “Không chia sẻ với ai” sang một form có nhà cung cấp lưu tệp bên ngoài.

## 23. Tình huống xuyên suốt: thiết kế lại biểu mẫu đăng ký học

### 23.1. Form ban đầu

Một nền tảng học tập có form:

~~~text
Đăng ký học
Họ và tên *                 [________________]
Email *                     [________________]
Số điện thoại *             [________________]
Đơn vị công tác *           [________________]
Ngày sinh *                 [________________]

[✓] Tôi đồng ý với điều khoản và chính sách.
[Đăng ký]
~~~

Trong backend:

- Email dùng cho tài khoản và **tự động thêm vào danh sách marketing**.
- Số điện thoại chỉ dùng khi người học chọn nhận SMS, nhưng form lại bắt buộc.
- Ngày sinh được lưu mặc dù không có chức năng nào cần, theo khảo sát sơ bộ.
- Đơn vị công tác dùng cho báo cáo từng người gửi quản lý trong chương trình doanh nghiệp.
- SDK analytics thu event chi tiết từ lúc form mở.
- Tài liệu quyền riêng tư chỉ có link ở footer, chưa đối chiếu với những cách dùng này.

Đây là **dữ liệu tình huống giả định**, không phải kết luận về một sản phẩm có thật.

### 23.2. Những câu hỏi nhóm đánh giá phải giải quyết

| Vấn đề | Câu hỏi | Hướng xử lý |
| --- | --- | --- |
| Ngày sinh | Có mục đích hợp lệ và thực sự cần không? | Xem bỏ trường, không chỉ thêm notice. |
| Số điện thoại | Có cần để dùng nền tảng không? | Nếu thực sự tùy chọn, thay schema và UI thành tùy chọn. |
| Email marketing | Có căn cứ/điều kiện xử lý và lựa chọn phù hợp không? | Tách mục đích; không tự thêm danh sách ngoài điều kiện. |
| Đơn vị công tác | Có ai nhận báo cáo cá nhân, người học biết không? | Xác định mục đích, bên nhận, quyền và thông tin đúng điểm thu. |
| SDK analytics | Có thu trước thông báo, loại dữ liệu gì? | Kiểm tra và thay luồng/notice/cấu hình theo quy định. |
| Link footer | Người dùng biết gì tại thời điểm nhập? | Đặt nội dung lớp 1/2 tại trường và link đầy đủ dễ tìm. |
| Lưu giữ | Có TTL, điều kiện xóa và ngoại lệ theo mục đích? | Gắn retention policy, không hứa “giữ ít” khi chưa có quy tắc. |
| Quyền chủ thể | Kênh nào để truy cập/sửa/xóa/phản đối khi phù hợp? | Liên kết rõ và đảm bảo backend thực thi. |

### 23.3. Thiết kế lại bước đầu

Sau khi nhóm **đánh giá và điều chỉnh thực tế các luồng**, một bản wireframe minh họa có thể là:

~~~text
TẠO TÀI KHOẢN HỌC

Tên hiển thị *
[________________________________]
Dùng trên hồ sơ học và chứng nhận.
[Xem ai có thể xem thông tin hồ sơ]

Email *
[________________________________]
Dùng để đăng nhập và gửi thông tin cần thiết về tài khoản.

Đơn vị công tác (chỉ hiện nếu chương trình thực sự cần)
[________________________________]
Dùng để [mục đích đã được xác định].
[Giải thích phạm vi báo cáo và người nhận]

Số điện thoại (không bắt buộc)
[________________________________]
Chỉ dùng cho nhắc lịch qua SMS khi bạn bật lựa chọn này.
[Bật/tắt kênh nhắc lịch theo cơ chế phù hợp]

[ ] Nhận bản tin giới thiệu khóa học (tùy chọn nếu phù hợp)
[Xem cách chúng tôi dùng dữ liệu để gửi thông tin quảng bá]

Chúng tôi xử lý dữ liệu theo từng mục đích đã nêu.
[Xem thông báo quyền riêng tư đầy đủ và cách thực hiện quyền]

[Tạo tài khoản]
~~~

Mọi đoạn trong ngoặc vuông cần điền **thông tin đã xác minh**. Ví dụ này không cho phép tự xác định căn cứ hoặc cơ chế đồng ý cho một sản phẩm chưa được đánh giá.

### 23.4. Kiểm tra không chỉ ở UI

Nhóm QA dùng dữ liệu thử và kiểm tra:

1. Khi không nhập số điện thoại, backend có chấp nhận tài khoản không?
2. Khi không chọn marketing, email có còn được thêm vào danh sách quảng bá không?
3. Ngày sinh có thực sự không được thu từ form, SDK hoặc import phụ không?
4. Đơn vị công tác có đi đến người nhận nào khác lời giải thích không?
5. Trước khi hiện notice, SDK có gửi dữ liệu bị điều kiện hóa bởi notice/lựa chọn không?
6. Lời “chỉ dùng để đăng nhập” có đúng với email xác thực và thông báo giao dịch không?
7. Form có chức năng autosave/submit từng bước khiến dữ liệu được thu trước nút Gửi không?
8. Trên mobile, notice và link có thể focus/đọc bằng screen reader không?
9. Bản ghi thông báo và lựa chọn theo phiên bản được quản trị phù hợp không?
10. Khi tài khoản đóng, dữ liệu ở các mục đích đã kết thúc được xử lý theo policy và quyền áp dụng như thế nào?

### 23.5. Thêm chức năng AI sau ba tháng

Nhóm muốn dùng tiến độ học và đơn vị công tác để tạo hồ sơ gợi ý khóa học bằng AI. Form cũ **không tự bao phủ hoạt động mới chỉ vì đã có link chính sách**.

Cần đánh giá mục đích mới, căn cứ/điều kiện, sự cần thiết, nhà cung cấp, dữ liệu dẫn xuất, thời hạn, quyền và tác động; sau đó quyết định **có triển khai hay không và nơi nào cần cập nhật thông báo/lựa chọn**.

### 23.6. Kết quả đạt yêu cầu là gì?

Một form tốt không chỉ đẹp hơn. Đầu ra mong muốn:

- Những trường không cần thiết đã được bỏ hoặc giảm.
- Từng mục đích và cách dùng quan trọng được thông tin rõ.
- Trường tùy chọn là **tùy chọn thật**.
- Hoạt động phụ thuộc lựa chọn/quyền được backend thực thi đúng.
- Có thông báo nhiều lớp và đường liên hệ quyền rõ ràng.
- Nội dung được phiên bản hóa và gắn với luồng xử lý.
- Có bằng chứng kiểm thử và trigger rà soát khi sản phẩm thay đổi.

## 24. Những tình huống khó thường bị bỏ qua

### 24.1. Form được nhúng trên website đối tác

Biểu mẫu đăng ký học có thể nằm trong iframe hoặc widget trên website doanh nghiệp. Cần xác định **ai thu, ai quyết định mục đích, ai chịu trách nhiệm thông báo và người dùng nhìn thấy nội dung ở đâu**. Không tự suy rằng công ty chủ website đã thông báo đầy đủ cho mọi hoạt động trong iframe.

### 24.2. Người dùng đăng nhập bằng tài khoản bên ngoài

Khi “Đăng nhập bằng tài khoản khác”, có thể có dữ liệu được nhận từ bên cung cấp định danh. Cần giải thích **những loại thông tin thực sự nhận, mục đích, liên kết tài khoản và quyền liên quan**, không coi màn hình cấp quyền bên ngoài tự thay mọi nghĩa vụ của ứng dụng.

### 24.3. Khách hàng doanh nghiệp import danh sách nhân viên

Nhân viên có thể bị thêm vào lớp học mà chưa từng mở biểu mẫu. **Thông báo tại biểu mẫu nhập CSV của quản trị viên không tự thay thông báo hoặc nghĩa vụ với những người có dữ liệu được nhập**. Cần xem vai trò tổ chức, nguồn thu gián tiếp, căn cứ và kênh thông tin theo luật áp dụng.

### 24.4. Tự lưu bản nháp khi người dùng chưa hoàn tất

Một form hỗ trợ autosave có thể gửi nội dung từng trường lên server. Cần thông tin đúng thời điểm, giới hạn dữ liệu nháp và thời hạn hết hạn. Đừng tuyên bố “chỉ thu sau khi bấm Gửi” nếu autosave chạy ngay lúc nhập.

### 24.5. Trang lỗi và validation từ bên thứ ba

Dịch vụ chống bot, kiểm tra email hoặc phân tích lỗi có thể nhận dữ liệu khi người dùng đang nhập. Cần xác định dữ liệu thật, bên nhận, mục đích và cách thiết kế notice/điều kiện phù hợp. Không đẩy toàn bộ email và nội dung form vào hệ thống log chỉ vì cần mã lỗi.

### 24.6. Trường được thêm qua feature flag

Form có thể hiển thị “Số điện thoại (tùy chọn)” cho một nhóm nhưng bắt buộc với nhóm khác. Notice và schema phải **khớp nhánh tính năng hiện tại**. Một feature flag mới phải kích hoạt rà soát thông báo nếu thay loại dữ liệu hoặc mục đích.

### 24.7. Link chính sách hỏng hoặc mất kết nối

Nếu không tải được phần chi tiết, người dùng có thể không có cách xem thông tin cần thiết trước khi cung cấp dữ liệu. Cần thiết kế fallback, kiểm thử link, bản ngôn ngữ và trạng thái lỗi; những hoạt động phụ thuộc điều kiện chưa được đáp ứng không nên mặc định được bật.

### 24.8. Form công khai kết quả của người dùng

Một bài khảo sát có thể thông báo “dùng để cải thiện khóa học” nhưng sau đó công bố câu trả lời cá nhân lên bảng xếp hạng. Phải nêu cách dùng quan trọng đó, đánh giá cần thiết và quyền/giới hạn; không chỉ đổi nhãn nút từ “Gửi” thành “Gửi công khai” khi nội dung chưa rõ.

## 25. Kiểm thử khả năng hiểu và chất lượng thông báo

### 25.1. Đừng chỉ hỏi người dùng “Bạn có thích giao diện không?”

Một cuộc kiểm thử có thể hỏi họ thực hiện thao tác mà không gợi ý đáp án:

- “Theo bạn, số điện thoại có bắt buộc không?”
- “Nếu không chọn bản tin, bạn còn đăng ký khóa học được không?”
- “Ai có thể xem bài tập bạn tải lên?”
- “Nếu hệ thống dùng bài làm để tạo gợi ý AI, bạn biết điều đó từ đâu?”
- “Bạn tìm cách thay đổi lựa chọn hoặc thực hiện quyền ở đâu?”
- “Sau khi đóng tài khoản, bạn kỳ vọng dữ liệu nào có thể còn được giữ vì lý do phù hợp?”

Câu trả lời sai có thể xuất phát từ **nội dung chưa rõ, vị trí đặt sai hoặc hành vi giao diện đánh lừa**; không nên mặc định lỗi do người dùng thiếu kiến thức.

### 25.2. Ma trận kiểm thử

| Test | Kết quả mong đợi |
| --- | --- |
| Người dùng lần đầu mở form | Mục đích và bắt buộc/tùy chọn dễ nhận thấy tại điểm thu. |
| Trường tùy chọn bỏ trống | Form hoạt động đúng, không lén lấy dữ liệu thay thế. |
| Không chọn marketing | Luồng phụ thuộc lựa chọn không được bật khi thiếu điều kiện. |
| Form nhiều bước | Mỗi mục đích/loại dữ liệu mới có thông tin đúng ngữ cảnh. |
| Autosave đang bật | Thông báo phản ánh thời điểm server thực sự nhận dữ liệu. |
| Upload file người khác | Có hướng dẫn giảm dữ liệu và kiểm soát phù hợp. |
| Người dùng mobile | Nội dung không bị bàn phím hoặc lớp phủ che, link thao tác được. |
| Screen reader / keyboard | Label/helper/expand control có thể truy cập và đúng thứ tự. |
| Nội dung notice chưa tải | Không mặc định thực hiện hoạt động cần điều kiện chưa đáp ứng. |
| Backend bổ sung trường API | Bị chặn hoặc được đánh giá/notice cập nhật trước khi thu. |
| SDK gửi sự kiện | Dữ liệu thu, thời điểm và căn cứ phù hợp với thông báo thực tế. |
| Đổi nhà cung cấp/AI | Có trigger review và đánh giá tác động khi cần. |
| Người dùng thực hiện quyền | Kênh và xử lý thực tế khớp thông tin đã cung cấp. |
| Form bị mở lâu trước khi gửi | Notice phiên bản/flow vẫn đúng hoặc được cập nhật phù hợp. |
| Link thông báo đầy đủ | Không lỗi, có phiên bản/ngôn ngữ và không mất form đã nhập. |

### 25.3. Kiểm tra nội dung với luồng dữ liệu

Một test “notice hiển thị đúng” chưa chứng minh việc xử lý hợp lệ. Cần kết hợp:

- **UX test:** người dùng thấy và hiểu.
- **Network test:** trường và event thực sự gửi đi.
- **Backend test:** schema, purpose gate và lựa chọn được thực thi.
- **Data inventory test:** bản sao, nhà cung cấp và lưu giữ phù hợp.
- **DSAR test:** kênh quyền và xử lý có thể hoạt động trong phạm vi.
- **Change control test:** thay data flow kích hoạt cập nhật notice.

## 26. Trách nhiệm và cổng phê duyệt trước phát hành

| Vai trò | Trách nhiệm chính | Bằng chứng có ích |
| --- | --- | --- |
| **Product owner** | Xác định mục đích, trường cần thiết, nhánh form và trải nghiệm mong muốn. | Requirement, decision về việc bỏ/giữ trường, tiêu chí bắt buộc. |
| **Legal/Privacy/DPO theo vai trò** | Xác định luật/căn cứ, điều kiện thông báo/lựa chọn, quyền và đánh giá tác động khi cần. | Ý kiến có phạm vi, điều kiện, hồ sơ mục đích/căn cứ. |
| **UX/Content** | Viết lời giải thích rõ, không gây hiểu nhầm, kiểm thử người dùng. | Microcopy, wireframe, kết quả đọc hiểu. |
| **Frontend/Mobile** | Hiển thị đúng thời điểm, điều kiện, accessibility, hoạt động SDK. | Test màn hình, network, trạng thái lựa chọn. |
| **Backend/Data** | Thu trường cần thiết, giới hạn mục đích, ghi trạng thái và xử lý dữ liệu. | API schema, allowlist, data flow, test backend. |
| **Security** | Bảo vệ dữ liệu khi thu/chuyển/lưu; log tối thiểu và quyền. | Rà soát bảo mật, kiểm tra kiểm soát và quyền. |
| **Vendor manager** | Bên nhận, vai trò, điều kiện xử lý và dùng tiếp. | Danh mục/đánh giá nhà cung cấp, thay đổi điều kiện. |
| **Compliance/QA** | Theo dõi phiên bản, cổng phát hành, kiểm chứng hiệu lực và sai lệch. | Traceability, test, review, báo cáo khắc phục. |
| **DSAR/support** | Kênh người dùng và khả năng thực hiện quyền. | Thử quy trình tiếp nhận, phản hồi và thực thi. |

### 26.1. Ai có quyền quyết định?

Người có thẩm quyền duyệt hoạt động phải dựa trên **mô hình quản trị, vai trò pháp lý và mức rủi ro**. Pháp chế đánh giá nghĩa vụ; product chịu trách nhiệm yêu cầu; kỹ thuật kiểm tra data flow; QA/compliance kiểm chứng. **Không một nhóm nào có thể chỉ bằng một checkbox tự bảo đảm toàn bộ vòng đời xử lý**.

### 26.2. Khi nào nên chưa phát hành?

- Chưa xác định được mục đích hoặc căn cứ cho một loại dữ liệu đang thu.
- Lời giải thích quan trọng mâu thuẫn với network request hoặc bên nhận thật.
- Form thu dữ liệu nhạy cảm không cần thiết hoặc không đủ điều kiện áp dụng.
- Marketing/tính năng tùy chọn vẫn được bật khi người dùng không chọn và điều kiện chưa đáp ứng.
- Không biết nhà cung cấp AI có dùng tiếp dữ liệu hay không.
- Không có cách xử lý quyền và retention cần thiết cho hoạt động.
- Một nghĩa vụ thông báo quan trọng chưa được đáp ứng.
- Kiểm thử cho thấy người dùng thường xuyên hiểu sai hệ quả có tác động đáng kể.

Có thể **giảm phạm vi, bỏ trường, hoãn luồng phụ hoặc thay thiết kế**, thay vì cố viết một câu thông báo mơ hồ để kịp lịch.

## 27. Các lỗi và ngộ nhận thường gặp

| Ngộ nhận | Vì sao sai | Cách khắc phục |
| --- | --- | --- |
| “Có link chính sách ở footer là đủ.” | Người dùng có thể không thấy thông tin quan trọng tại điểm thu. | Notice nhiều lớp theo ngữ cảnh, đúng thời điểm. |
| “Bấm Gửi đồng nghĩa đồng ý mọi xử lý.” | Submit không tự là consent cho mọi mục đích. | Tách thông báo, căn cứ và lựa chọn theo điều kiện. |
| “Chỉ cần một checkbox chung.” | Không phân biệt dịch vụ và mục đích tùy chọn. | Xem từng mục đích, thiết kế lựa chọn phù hợp. |
| “Thông báo dài thì càng minh bạch.” | Có thể khiến người dùng bỏ qua điểm cần biết. | Viết ngắn đúng ngữ cảnh, mở lớp chi tiết dễ truy cập. |
| “Nói ‘cải thiện trải nghiệm’ là đủ.” | Không cho biết mục đích thật hoặc cách dùng bất ngờ. | Nêu hành động cụ thể và bên nhận quan trọng. |
| “Một field required thì chắc chắn cần thiết.” | Có thể chỉ là ràng buộc cũ của database. | Đánh giá minimization và thay schema khi phù hợp. |
| “Field optional chỉ cần thêm chữ ‘tùy chọn’.” | Backend vẫn có thể đòi hoặc tự thu dữ liệu. | Kiểm thử end-to-end. |
| “Notice chỉ cần hiện trước Submit.” | Dữ liệu có thể được thu khi mở form, gõ hoặc autosave. | Xác định mốc thu thật của SDK/API/file. |
| “Có popup quyền camera của OS là đủ.” | Không giải thích mục đích và xử lý của ứng dụng. | Context notice trước khi xin quyền khi phù hợp. |
| “Đã bỏ tên nên upload không có dữ liệu cá nhân.” | Metadata, nội dung hoặc khóa nối còn nhận diện. | Xem khả năng liên kết, giảm dữ liệu và quyền. |
| “Checkbox người gửi giải quyết quyền của người trong ảnh.” | Người gửi không tự đại diện hợp lệ cho mọi người. | Xem thẩm quyền, nguồn thu và dữ liệu người thứ ba. |
| “AI chỉ xử lý, không tạo dữ liệu mới.” | Có thể sinh embedding, nhãn suy luận và hồ sơ. | Đánh giá input/output, nhà cung cấp và quyền. |
| “Chỉ cần cập nhật notice khi đổi giao diện.” | SDK, backend và vendor có thể đổi mà UI không đổi. | Trigger theo data flow, purpose và bên nhận. |
| “Đã hiển thị thì chắc người dùng đã hiểu.” | Render event không đo mức hiểu. | Kiểm thử đọc hiểu, UX và phản ánh hỗ trợ. |
| “Người dùng đồng ý là không cần xóa.” | Quy tắc lưu/xóa và quyền khác vẫn có thể áp dụng. | Tách căn cứ, mục đích và vòng đời dữ liệu. |
| “Pháp chế đã duyệt văn bản nên backend đúng.” | Review text không chứng minh API/SDK đúng. | Kiểm chứng kỹ thuật, QA và monitoring. |

## 28. Câu hỏi tự kiểm tra

**Câu 1.** Vì sao đường dẫn chính sách ở cuối trang không luôn đủ để thông báo ngay tại biểu mẫu?

**Gợi ý:** Người dùng cần biết những thông tin quan trọng ở thời điểm nhập dữ liệu; phải xem nghĩa vụ theo bối cảnh và thiết kế nhiều lớp phù hợp.

**Câu 2.** Người dùng nhấn “Đăng ký” có tự động tạo sự đồng ý cho mọi cách dùng email không?

**Gợi ý:** Không. Phân biệt submit, notice, căn cứ và consent với từng điều kiện áp dụng.

**Câu 3.** Một trường số điện thoại được đánh dấu tùy chọn nhưng API từ chối khi thiếu. Cần xử lý gì?

**Gợi ý:** Notice đang lệch hành vi. Phải xác định nhu cầu thật, sửa backend/form hoặc điều kiện phù hợp, không chỉ sửa câu chữ.

**Câu 4.** Nếu SDK analytics gửi ID thiết bị khi người dùng mở form, vì sao notice ngay trước nút Gửi có thể quá muộn?

**Gợi ý:** Dữ liệu đã được xử lý trước đó; cần xem điểm thu, căn cứ/điều kiện và thông báo đúng thời điểm.

**Câu 5.** Có thể dùng một câu “chúng tôi cải thiện trải nghiệm” để giải thích việc dùng lịch sử học làm điểm đánh giá lao động không?

**Gợi ý:** Không. Đây là cách dùng có thể tác động đáng kể; cần đánh giá mục đích/căn cứ, minh bạch, người nhận, quyền và rủi ro.

**Câu 6.** Một checkbox “Tôi đồng ý chính sách” có thể thay thế việc xác định căn cứ xử lý không?

**Gợi ý:** Không. Căn cứ phải được xác định từ hoạt động và điều kiện; notice/checkbox không tự hợp thức hóa xử lý.

**Câu 7.** Người học upload ảnh có tên và tin nhắn của bạn. Vì sao notice cần chú ý dữ liệu người khác?

**Gợi ý:** Người thao tác không nhất thiết có thẩm quyền thay mặt mọi người; cần giảm thu, nguồn gián tiếp, quyền và điều kiện phù hợp.

**Câu 8.** Khi bật gợi ý AI, ngoài văn bản prompt cần xem loại dữ liệu nào?

**Gợi ý:** Context gửi kèm, log, embedding, nhãn suy luận, đầu ra, vendor, thời hạn và quyền.

**Câu 9.** Vì sao cần phân biệt lớp 1, lớp 2 và thông báo đầy đủ?

**Gợi ý:** Cân bằng thông tin đúng thời điểm với chi tiết đầy đủ; lớp ngắn không được che thông tin quan trọng hoặc nghĩa vụ bắt buộc.

**Câu 10.** Có thể kết luận người dùng hiểu chính sách vì event `notice_rendered` được ghi không?

**Gợi ý:** Không. Event chỉ chứng minh một thao tác hệ thống trong điều kiện nhất định; cần kiểm thử hiểu và khả năng thấy thực tế.

**Câu 11.** Nếu form được nhúng trên website đối tác, ai phải thông báo dữ liệu đang được thu?

**Gợi ý:** Cần xác định vai trò các bên và nghĩa vụ áp dụng; không mặc định một website đã làm thay mọi thông báo cho widget.

**Câu 12.** Form có autosave; người dùng chưa nhấn Submit. Dữ liệu có thể đã được thu chưa?

**Gợi ý:** Có. Phải xem request và thời điểm dữ liệu được lưu/chuyển thực tế.

**Câu 13.** Khi nhà cung cấp SDK thay điều kiện hoặc mở rộng loại dữ liệu, điều gì cần thực hiện?

**Gợi ý:** Rà data flow, mục đích, căn cứ, bên nhận, notice, lựa chọn và kiểm thử; không chỉ cập nhật footer.

**Câu 14.** Vì sao thiết kế “required” có thể là vấn đề minimization chứ không chỉ UX?

**Gợi ý:** Nếu chức năng không cần trường, ép cung cấp gây thu thập thừa dù đã có thông báo.

**Câu 15.** Khi nào lời giải thích “Chỉ bạn có thể xem tệp này” là nguy hiểm?

**Gợi ý:** Khi giảng viên, support, nhà cung cấp hoặc nhóm khác có quyền; câu tuyệt đối có thể sai với thực tế.

**Câu 16.** Tại sao thông báo tại biểu mẫu không thay thế quy trình quyền chủ thể dữ liệu?

**Gợi ý:** Thông báo giúp biết; quyền truy cập, sửa, xóa, phản đối hoặc thay đổi lựa chọn theo luật cần workflow thực thi và kiểm chứng.

## 29. Checklist thiết kế thông báo ngay tại biểu mẫu

### A. Trước khi viết nội dung

- [ ] Đã xác định tất cả điểm thu: form, autosave, SDK, API, upload, mobile, nguồn nhập gián tiếp.
- [ ] Đã xác định người có dữ liệu và người thao tác, có dữ liệu trẻ em/người thứ ba khi liên quan.
- [ ] Đã xem từng field có thật sự cần cho mục đích hay nên bỏ/giảm.
- [ ] Đã xác định mục đích xử lý cụ thể, căn cứ và điều kiện theo luật áp dụng.
- [ ] Đã phân biệt mục đích dịch vụ chính, mục đích phụ, marketing và phân tích/suy luận.
- [ ] Đã xác định bên nhận, nhà cung cấp, AI và người được xem kết quả khi có.
- [ ] Có quy tắc lưu giữ, dữ liệu tạm, bản sao và xử lý quyền liên quan.
- [ ] Không dùng lời “chúng tôi chỉ…” khi chưa kiểm tra các luồng tiếp theo.

### B. Nội dung tại điểm thu

- [ ] Những mục đích quan trọng được giải thích bằng từ thông thường.
- [ ] Nội dung hiển thị **trước hoặc đúng lúc thu**, không chỉ sau Submit nếu dữ liệu đã gửi trước đó.
- [ ] Trường bắt buộc và tùy chọn được phân biệt theo đúng hành vi backend.
- [ ] Hệ quả không cung cấp trường được nêu khi có ý nghĩa với quyết định.
- [ ] Các hoạt động ngoài kỳ vọng, bên nhận hoặc suy luận tác động cao không bị giấu trong link khó tìm.
- [ ] Có liên kết đến nội dung chi tiết đầy đủ, đúng ngôn ngữ/phiên bản.
- [ ] Nội dung tuân thủ nghĩa vụ cụ thể theo luật, không mặc định mẫu ngắn đã đủ.
- [ ] Không dùng thuật ngữ rỗng, mơ hồ hoặc lời hứa tuyệt đối không có bằng chứng.
- [ ] Thông báo được tách khỏi sự đồng ý/lựa chọn khi cần; checkbox phản ánh đúng điều kiện.
- [ ] Người dùng không bị ép chọn một mục đích tùy chọn để sử dụng chức năng không liên quan.

### C. UX và khả năng tiếp cận

- [ ] Helper text nằm sát trường, không bị che trên mobile hoặc khi bật bàn phím.
- [ ] Không phụ thuộc vào hover, màu sắc hoặc biểu tượng một mình.
- [ ] Label, mô tả, lỗi và nút mở rộng hoạt động với bàn phím/screen reader.
- [ ] Form nhiều bước có notice cho loại dữ liệu hoặc mục đích mới ở bước tương ứng.
- [ ] Link chi tiết không làm mất dữ liệu đã nhập và có phương án khi lỗi.
- [ ] Nội dung được kiểm thử khả năng hiểu với nhóm người dùng phù hợp.
- [ ] Với trẻ em/người đại diện, ngôn ngữ và quyền được thiết kế theo quy định, không tự suy thẩm quyền.

### D. Thực thi kỹ thuật và quản trị

- [ ] API schema/allowlist từ chối hoặc xử lý đúng trường ngoài phạm vi.
- [ ] SDK và request thực tế khớp mục đích, thời điểm và nội dung notice.
- [ ] Backend thực thi đúng lựa chọn, điều kiện và quyền; không tin cờ từ client.
- [ ] Dữ liệu bên thứ ba trong upload có biện pháp giảm thu và bảo vệ phù hợp.
- [ ] Các luồng AI, dữ liệu dẫn xuất, log và đối tác được kiểm tra theo mục đích.
- [ ] Có quản lý phiên bản notice và bằng chứng phù hợp, không thu tracking thừa.
- [ ] Có trigger rà soát khi thêm field, purpose, SDK, vendor, AI, thị trường, thời hạn hoặc quyền.
- [ ] Đã kiểm thử trường optional, không chọn marketing, autosave, upload, mobile và case lỗi.
- [ ] Quy trình DSAR, lưu giữ/xóa, backup và bên nhận không mâu thuẫn với lời giải thích.
- [ ] Điều kiện chưa xác định được đánh dấu cần review, không tự bật một luồng xử lý.
- [ ] Có người chịu trách nhiệm cập nhật microcopy, backend và kiểm chứng sau phát hành.

Checklist chỉ là công cụ thiết kế và đánh giá nội bộ; **không phải bằng chứng rằng một biểu mẫu đã đáp ứng mọi nghĩa vụ pháp lý hoặc hoạt động đúng trong mọi tình huống**.

## 30. Kết luận

**Thông báo ngay tại biểu mẫu giúp người dùng hiểu việc thu dữ liệu trong chính bối cảnh họ đang cung cấp thông tin.** Một lời giải thích tốt phải ngắn nhưng đủ chính xác: cho biết mục đích thực, tính bắt buộc/tùy chọn, cách dùng quan trọng, bên nhận hoặc quyền liên quan khi cần, và có đường tới thông báo đầy đủ.

Trong module **SECURITY_DATA_PROTECTION_PRIVACY**, thông báo tại điểm thu không đứng riêng lẻ. Nó chỉ đáng tin cậy khi gắn với **giảm thu thập, giới hạn mục đích, căn cứ xử lý, sự đồng ý/lựa chọn đúng điều kiện, Privacy by Design, quyền chủ thể, quản lý chia sẻ, lưu giữ, xóa và đánh giá tác động**. Đôi khi cách cải thiện thông báo tốt nhất không phải viết thêm, mà là **bỏ một trường không cần, ngừng một luồng không đủ căn cứ hoặc sửa API để sản phẩm làm đúng điều đã nói**.

**Trước khi thêm một trường hoặc nút tải tệp vào biểu mẫu, hãy hỏi: “Người dùng cần biết điều gì ngay lúc này, dữ liệu thực sự sẽ đi đâu, chức năng có thể làm với ít thông tin hơn không và chúng ta có chứng minh được lời giải thích trên màn hình khớp với hành vi hệ thống không?”**
