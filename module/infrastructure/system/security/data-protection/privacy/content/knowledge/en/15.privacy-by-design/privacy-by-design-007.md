# Thiết kế minh bạch trong giao diện

Một học viên đăng ký khóa học trên điện thoại. Màn hình hiển thị nút lớn “Tiếp tục miễn phí” nhưng dưới cùng có một dòng chữ nhỏ: “Khi tiếp tục, bạn đồng ý để chúng tôi sử dụng thông tin nhằm nâng cao trải nghiệm và chia sẻ với đối tác”. Học viên tưởng rằng mình chỉ đang tạo tài khoản; trong thực tế, ứng dụng đã bật SDK quảng cáo và gửi lịch sử xem khóa học tới một hệ thống khác. **Giao diện vận hành trơn tru nhưng không giúp người dùng hiểu điều gì xảy ra với dữ liệu của họ.**

Bài thuộc chương **Privacy by Design** của module **SECURITY_DATA_PROTECTION_PRIVACY**. Chủ đề **thiết kế minh bạch trong giao diện** (*transparency by design in user interfaces*) tập trung vào việc đưa thông tin về xử lý dữ liệu cá nhân đến **đúng người, đúng thời điểm, đúng ngữ cảnh và ở mức đủ hiểu để ra quyết định**. Đây không chỉ là công việc viết chính sách: thiết kế phải kết nối lời giải thích trên màn hình với mục đích, dữ liệu được thu, căn cứ xử lý, lựa chọn, bên nhận, thời hạn lưu, quyền chủ thể và hành vi thực tế của API, SDK, hàng đợi, kho phân tích.

> **Ý chính:** Minh bạch không phải là “có đường dẫn Privacy Policy”. Một giao diện minh bạch giúp người dùng trả lời được: **Hệ thống muốn dữ liệu nào? Dùng vào việc gì? Ai nhận? Điều gì xảy ra nếu tôi đồng ý, từ chối hoặc đổi ý? Và tôi kiểm soát việc này ở đâu?**

## 1. Mục tiêu học tập

Sau khi hoàn thành bài học, bạn có thể:

1. Giải thích **transparency by design** và quan hệ với **privacy by design/default**, tính công bằng và quyền tự quyết của chủ thể dữ liệu.
2. Phân biệt thông báo pháp lý đầy đủ, thông báo theo ngữ cảnh, lời giải thích trong UI và **khả năng thực thi quyền thực tế**.
3. Thiết kế một hành trình có thông tin quyền riêng tư ở thời điểm phù hợp: đăng ký, thu thêm dữ liệu, cấp quyền thiết bị, chia sẻ, AI, tiếp thị và đóng tài khoản.
4. Viết microcopy nêu **mục đích, loại dữ liệu, bên xử lý/bên nhận, hệ quả của lựa chọn và đường tìm hiểu thêm** bằng ngôn ngữ dễ hiểu.
5. Phát hiện các **deceptive design patterns/dark patterns**: ép buộc, gây rối, đánh lạc hướng, dùng mặc định xâm lấn, cản trở rút lựa chọn.
6. Kết hợp lựa chọn theo mục đích với backend policy, version thông báo, consent evidence, sự kiện và kiểm soát chia sẻ.
7. Đánh giá accessibility, tiếng Việt dễ hiểu, thiết bị di động, trẻ em và các tình huống rủi ro cao.
8. Xây ma trận kiểm thử UX + API + runtime, sử dụng số liệu nghiên cứu người dùng và bằng chứng đối soát.
9. Áp dụng checklist để rà soát giao diện trước khi phát hành thay đổi ảnh hưởng dữ liệu cá nhân.

## 2. Minh bạch trong giao diện là gì?

**Minh bạch** là thuộc tính của toàn bộ trải nghiệm, không chỉ một văn bản. Người dùng cần biết những hoạt động dữ liệu đáng kể **trước khi hành động**, trong quá trình sử dụng và khi chính sách/chức năng thay đổi.

Một trải nghiệm minh bạch có ba trụ cột:

| Trụ cột | Câu hỏi | Ví dụ ở nền tảng học tập |
| --- | --- | --- |
| **Nội dung trung thực** | Giải thích có đúng với hệ thống thật không? | Nêu rõ lịch sử học được gửi cho công cụ phân tích nào và vì sao |
| **Hình thức dễ hiểu** | Người dùng có nhận ra và hiểu được không? | Ngôn ngữ đơn giản, cấu trúc theo lớp, không giấu trong footer |
| **Khả năng hành động** | Người dùng có thể làm gì sau khi hiểu? | Từ chối mục đích tùy chọn, thay đổi lựa chọn, truy cập quyền |

Một trang pháp lý đầy đủ có thể cần thiết, nhưng người dùng đang chuẩn bị bật camera để nộp bài không nên phải đọc toàn bộ chính sách nhiều trang mới biết **camera chỉ dùng để quét bài hay còn ghi hình liên tục**.

### 2.1. Minh bạch và bảo mật là hai việc khác nhau

- TLS và mã hóa giúp bảo vệ dữ liệu khi truyền/lưu, **không giải thích dữ liệu được sử dụng để làm gì**.
- Một nút cho phép truy cập camera về mặt hệ điều hành **không thay thế thông báo mục đích** của ứng dụng.
- Một consent checkbox có thể tạo dữ liệu kiểm toán nhưng **không chứng minh người dùng hiểu** nếu lời giải thích mơ hồ hoặc bị che khuất.
- Một chính sách nói “không chia sẻ bên thứ ba” không thể trung thực nếu hệ thống thực tế gửi dữ liệu cho nhà cung cấp hoặc bên nhận độc lập.
- Một UI hiển thị “xóa xong” không minh bạch nếu hệ thống chỉ ghi nhận yêu cầu, còn tác vụ xóa đang chờ.

Minh bạch phải đi cùng **giới hạn mục đích, giảm dữ liệu, quyền truy cập, lưu giữ, xóa và kiểm chứng**.

## 3. Cơ sở nguyên tắc: Privacy by Design và pháp luật áp dụng

### 3.1. GDPR như một khung tham chiếu

Trong **GDPR** của Liên minh châu Âu:

- **Điều 5(1)(a)** đặt ra yêu cầu xử lý công bằng, hợp pháp và minh bạch.
- **Điều 12** nêu tiêu chí cung cấp thông tin ngắn gọn, minh bạch, dễ hiểu, dễ tiếp cận bằng ngôn ngữ rõ ràng, nhất là thông tin dành cho trẻ em.
- **Điều 13 và 14** liên quan thông tin cung cấp khi thu dữ liệu từ chủ thể hoặc từ nguồn khác.
- **Điều 7** liên quan điều kiện chứng minh và rút sự đồng ý khi hoạt động dựa trên consent.
- **Điều 25** quy định bảo vệ dữ liệu theo thiết kế và theo mặc định, bao gồm biện pháp từ giai đoạn xác định phương tiện đến giai đoạn xử lý.

**Hướng dẫn 03/2022 của European Data Protection Board (EDPB)** về *deceptive design patterns* trong giao diện mạng xã hội phân tích các cách thiết kế gây ảnh hưởng không phù hợp đến quyết định về dữ liệu cá nhân. Dù tài liệu tập trung vào mạng xã hội, những bài học về sự rõ ràng, nhất quán và tránh gây trở ngại có ích khi đánh giá giao diện nền tảng học tập.

### 3.2. Việt Nam: không sao chép một mô hình consent của nước khác

Tại Việt Nam, **Luật Bảo vệ dữ liệu cá nhân số 91/2025/QH15** có hiệu lực từ **01/01/2026**. **Điều 9** yêu cầu sự đồng ý được xác lập theo điều kiện về tự nguyện, biết rõ loại dữ liệu, mục đích, bên chịu trách nhiệm và quyền/nghĩa vụ liên quan; đồng ý được thể hiện rõ ràng, cụ thể, có thể kiểm chứng và **theo từng mục đích**. Im lặng hoặc không phản hồi **không được coi là đồng ý**. Quy định về quyền chủ thể, trường hợp xử lý không cần đồng ý và các thủ tục cần được đánh giá theo luật và văn bản hướng dẫn có hiệu lực.

Không nên gắn checkbox cho **mọi** hoạt động như thể toàn bộ xử lý đều cần sự đồng ý. Hoạt động cung cấp khóa học, xử lý một chứng từ hoặc bảo vệ tài khoản có thể cần phân tích căn cứ/điều kiện khác. Nhưng cũng không được gọi quảng cáo cá nhân hóa là “thiết yếu” chỉ để giấu lựa chọn.

### 3.3. Thiết kế UI không tự quyết định tính hợp pháp

| Câu hỏi | Chủ thể quyết định/chứng cứ |
| --- | --- |
| Mục đích mới có hợp lệ không? | Đánh giá nghiệp vụ, quyền riêng tư/pháp lý theo khuôn khổ áp dụng |
| Dữ liệu nào cần thu? | Product + data owner + security/privacy, có đánh giá tính cần thiết |
| Thông tin nào phải giải thích? | Tài liệu xử lý, căn cứ, vai trò các bên, yêu cầu luật |
| Đặt lời giải thích ở đâu? | UX/content design, kiểm thử với người dùng |
| Khi người dùng từ chối thì hệ thống phải làm gì? | Product policy + API/SDK/ETL/processor |
| Làm sao chứng minh kết quả? | Kiểm thử, bằng chứng phiên bản, giám sát luồng dữ liệu |

**Một màn hình đẹp không hợp thức hóa một mục đích chưa được đánh giá.** Và một mục đích đã được phê duyệt vẫn có thể được trình bày không minh bạch.

## 4. “Đúng thời điểm, đúng ngữ cảnh, đủ thông tin” là gì?

Giao diện không nên hiển thị mọi điều khoản trong một modal khổng lồ, nhưng cũng không được **dời thông tin quan trọng sang nơi không ai có thể nhận ra trước khi quyết định**.

Ba thời điểm:

1. **Trước khi thu/khởi tạo xử lý:** người dùng biết điều quan trọng trước khi bấm đồng ý, bật quyền hoặc gửi dữ liệu.
2. **Trong khi sử dụng:** có dấu hiệu và giải thích khi chức năng thu dữ liệu liên tục, dữ liệu được chia sẻ hoặc suy luận.
3. **Sau khi sử dụng:** người dùng tìm lại thông tin, thay đổi lựa chọn, xem trạng thái yêu cầu, biết thay đổi mục đích và thực hiện quyền.

Ví dụ: một học viên mở bài nộp cần ghi âm. Nếu ứng dụng bật micro ngay khi tải trang, rồi mới giải thích, thông tin đến quá muộn. Cần thông báo trước, chỉ kích hoạt khi điều kiện phù hợp, chỉ thu phần cần thiết và có cách dừng.

### 4.1. Thông tin theo lớp (*layered information*)

| Lớp | Chứa gì? | Tránh điều gì? |
| --- | --- | --- |
| Lớp 1 — tại hành động | Mục đích cụ thể, dữ liệu chính, hệ quả và lựa chọn cần thiết | Quá dài, từ mơ hồ hoặc gây áp lực |
| Lớp 2 — chi tiết theo ngữ cảnh | Bên nhận, phạm vi xử lý, retention/tiêu chí, quyền, điều kiện | Để người dùng phải đoán nội dung quan trọng |
| Lớp 3 — thông báo đầy đủ | Nội dung bắt buộc theo luật, thông tin tổ chức, các hoạt động, liên hệ | Mâu thuẫn với hành vi thật hoặc bản rút gọn |
| Lớp 4 — điều khiển sau đó | Trạng thái, lịch sử/lựa chọn, quyền, yêu cầu và phản hồi | Cho thay đổi trên UI nhưng không tác động backend |

**Layering không có nghĩa giấu thông tin quyết định trong lớp sâu nhất.** Chẳng hạn “chia sẻ điểm học cho đối tác tuyển dụng” là thông tin quyết định, không phải chi tiết tùy ý bỏ qua ở bước đầu.

## 5. Ánh xạ mục đích → dữ liệu → bên nhận → điểm hiển thị

Trước khi thiết kế copy, cần có **purpose registry** và **data flow map** đủ chính xác.

| Mục đích | Dữ liệu liên quan | Điểm cần giải thích | Lựa chọn và hành vi phía sau |
| --- | --- | --- | --- |
| Tạo tài khoản | Email, ID, phương thức xác thực | Form đăng ký | Dùng dữ liệu tối thiểu cho tài khoản theo điều kiện đã xác định |
| Nộp bài bằng video | Camera, file video, metadata bài nộp | Trước khi bật camera/upload | Chỉ thu khi cần, hiển thị tiến trình, giới hạn bên nhận |
| Cấp chứng chỉ | Tên xác minh, kết quả | Trước khi nhập tên chứng chỉ | Giải thích vì sao thông tin sẽ xuất hiện trên chứng chỉ |
| Gửi email giới thiệu khóa mới | Email và lựa chọn nhận tin | Form nhận tin, preference center | Chỉ kích hoạt khi có điều kiện phù hợp |
| Phân tích sử dụng | Sự kiện tương tác, mã định danh | Lúc tính năng/SDK bắt đầu thu và chính sách liên quan | Tối thiểu hóa và áp dụng lựa chọn khi cần |
| Quảng cáo cá nhân hóa | Hành vi xem khóa, ID quảng cáo | Trước khi thu/phân tích cho mục đích này | Mục đích độc lập, không kế thừa đồng ý khác |
| Chia sẻ đối tác | Liên hệ, tiến độ hoặc nhóm dữ liệu định nghĩa | Trước luồng chia sẻ hoặc bước quyết định tương ứng | Bên nhận, mục đích, phạm vi và điều kiện phải rõ |
| Phát hiện đăng nhập bất thường | Log xác thực | Thông báo theo ngữ cảnh phù hợp | Giảm dữ liệu, giới hạn mục đích, không biến thành quảng cáo |
| Hỗ trợ học viên | Nội dung ticket, tệp đính kèm | Trước khi gửi yêu cầu hỗ trợ | Làm rõ ai có thể đọc và xử lý theo quy định |

Một copywriter không thể viết chính xác “chúng tôi không chia sẻ dữ liệu” nếu không có bản đồ luồng đến nhà gửi email, CRM và bên tài trợ khóa học.

### 5.1. Nơi UI dễ mất đồng bộ với hệ thống

- Form chỉ nói “email để nhận bài giảng” nhưng API lưu luôn số điện thoại không cần.
- Analytics SDK bật từ layout chung trước khi người dùng xử lý các lựa chọn cần thiết.
- Web hiển thị đã tắt tiếp thị nhưng mobile dùng cấu hình cũ.
- Bản tin nói “từ nền tảng” nhưng webhook đã gửi dữ liệu cho đối tác tự tiếp thị.
- Người dùng chỉ thấy “ẩn tài khoản” trong khi backend vẫn lưu và tiếp tục dùng dữ liệu cho một mục đích khác.

Bất kỳ **sai khác giữa lời nói trên UI và dữ liệu thực tế** đều cần được xem là lỗ hổng thiết kế/kiểm soát, không chỉ là lỗi câu chữ.

## 6. Kiểm tra hành trình người dùng từ đầu đến cuối

Giao diện có nhiều **touchpoints** cần đánh giá:

```mermaid
flowchart TD
    A["Lần đầu truy cập"] --> B["Đăng ký và đọc thông báo đúng ngữ cảnh"]
    B --> C["Chọn những mục đích có lựa chọn riêng"]
    C --> D["Tham gia khóa, nộp bài, tương tác"]
    D --> E["Hỏi xin thêm dữ liệu/quyền thiết bị khi cần"]
    E --> F["Giải thích chia sẻ, phân tích và thay đổi mục đích"]
    F --> G["Quản lý lựa chọn, xem quyền, gửi yêu cầu"]
    G --> H["Đóng tài khoản/kết thúc mục đích và theo dõi dữ liệu"]
    H --> I["Bằng chứng backend + đối soát bên nhận"]
```

Tại mỗi bước, phải trả lời:

1. **Dữ liệu nào bắt đầu được xử lý ở bước này?**
2. **Người dùng đã được giải thích trước thời điểm sử dụng chưa?**
3. **Mức chi tiết có phù hợp với tác động và kỳ vọng của họ không?**
4. **Có một lựa chọn thực sự độc lập nếu hoạt động dựa trên lựa chọn không?**
5. **Backend có tuân theo trạng thái đó không?**
6. **Người dùng quay lại để xem/thay đổi ở đâu?**

Một hành trình minh bạch không ép người dùng đọc toàn bộ chính sách ở mọi màn hình. Nó **đưa thông tin cần thiết về đúng hành động và giữ lối truy cập chi tiết**.

## 7. Viết microcopy về quyền riêng tư

**Microcopy** là các câu ngắn cạnh trường nhập, nút, tooltip, modal, trạng thái xử lý và cảnh báo. Nó quyết định người dùng có hiểu việc xử lý dữ liệu ngay tại thời điểm hành động không.

### 7.1. Công thức soạn nội dung

Một câu hữu ích thường gồm:

**[Chúng tôi cần dữ liệu nào] + [để làm gì] + [ai có thể nhận/điều gì quan trọng] + [điều khiển hoặc liên kết chi tiết].**

Ví dụ:

| Câu mơ hồ | Câu minh bạch hơn |
| --- | --- |
| “Cho phép camera để nâng cao trải nghiệm” | “Bật camera để quay video bài nộp. Video sẽ được tải lên lớp học sau khi bạn chọn Nộp.” |
| “Dùng dữ liệu để tối ưu dịch vụ” | “Đo các bài học được hoàn thành để cải thiện nội dung khóa. Xem loại dữ liệu và thời hạn lưu.” |
| “Nhận tin từ các đối tác” | “Cho phép chuyển email cho doanh nghiệp B để B gửi thông tin chương trình của họ.” |
| “Chúng tôi sẽ dùng vị trí của bạn” | “Dùng vị trí gần đúng để hiển thị lớp học gần bạn; bạn có thể nhập địa điểm thủ công.” |
| “Dùng AI để giúp bạn” | “Gửi nội dung câu hỏi bạn nhập đến dịch vụ hỗ trợ AI để tạo câu trả lời. Không nhập dữ liệu nhạy cảm không cần thiết.” |
| “Xóa thành công” sau khi tạo ticket | “Đã nhận yêu cầu xóa; một số hệ thống đang xử lý. Xem trạng thái tại đây.” |

Các câu minh họa **phải được sửa theo kiến trúc và mục đích thực tế**. Nếu video thực tế được tự động tải ngay khi ghi, không được nói “chỉ tải khi bạn chọn Nộp”.

### 7.2. Những từ cần tránh khi không có định nghĩa cụ thể

“Phục vụ bạn tốt hơn”, “trải nghiệm hoàn hảo”, “đối tác đáng tin cậy”, “mục đích kinh doanh hợp pháp”, “dữ liệu không định danh”, “xóa hoàn toàn ngay” đều có thể gây hiểu nhầm nếu thiếu bối cảnh hoặc bằng chứng.

**Nên dùng:** tên chức năng cụ thể, dữ liệu cụ thể, mục đích cụ thể, hậu quả có thật, kênh liên hệ thật và liên kết chi tiết.

## 8. Đặt thông báo đúng điểm thu thập

Người dùng thường chỉ tập trung vào thao tác trước mắt. Họ có thể bỏ qua một banner toàn cục khi chuẩn bị tải bài hoặc đặt thanh toán.

### 8.1. *Just-in-time notice*

Thông báo đúng thời điểm có giá trị khi:

- Thu một nhóm dữ liệu mới chưa được giải thích trong hành trình trước.
- Yêu cầu quyền micro/camera/vị trí/danh bạ.
- Chuyển dữ liệu cho bên nhận mới hoặc mục đích khác.
- Khởi tạo phân tích cá nhân hóa hoặc lập hồ sơ ở mức ảnh hưởng đáng kể.
- Người dùng gửi thông tin tự do có thể chứa dữ liệu nhạy cảm.
- Người dùng sử dụng tính năng AI có thể truyền nội dung tới nhà cung cấp.

Thông báo nên **xuất hiện trước hành động**, đủ nhìn thấy, không khóa tương tác không cần thiết và không diễn đạt sai tính tùy chọn của quyết định.

### 8.2. Trường hợp có thể giải thích theo ngữ cảnh liên tục

Không nhất thiết lặp lại modal ở mỗi lần mở cùng một trang nếu người dùng đã được thông tin đầy đủ và hoạt động không thay đổi. Tuy nhiên nên giữ dấu hiệu trạng thái/đường truy cập chi tiết và thông báo bổ sung khi phạm vi xử lý thay đổi đáng kể.

**Mục tiêu là hiểu đúng, không phải tối đa số pop-up.** Quá nhiều cảnh báo có thể gây mệt mỏi, khiến người dùng bấm qua mà không hiểu.

## 9. Phân tách thông tin với lựa chọn consent

Một nguyên tắc quan trọng: **cung cấp thông tin ≠ xin đồng ý**.

Có những hoạt động cần thông tin minh bạch nhưng được đánh giá theo căn cứ/điều kiện xử lý khác với sự đồng ý. Nếu UI đưa mọi hoạt động vào một ô “đồng ý” có thể tắt, người dùng sẽ hiểu sai về bản chất và hậu quả.

### 9.1. Ví dụ cho nền tảng học tập

| Hoạt động | Gợi ý UI | Điều phải đánh giá trước |
| --- | --- | --- |
| Ghi danh khóa học | Thông báo dữ liệu cần để cung cấp khóa và liên kết chi tiết | Căn cứ/điều kiện xử lý thực tế |
| Gửi nhắc lịch học | Mô tả lý do và cài đặt kênh nếu có | Mục đích vận hành, yêu cầu liên lạc và điều kiện áp dụng |
| Bản tin quảng cáo | Lựa chọn riêng nếu dựa trên consent | Tính tự nguyện, phạm vi dữ liệu, bên gửi |
| Chia sẻ thông tin cho đối tác tuyển dụng | Thông tin và lựa chọn tách riêng nếu cần | Vai trò bên nhận, căn cứ, dữ liệu và nghĩa vụ |
| Analytics sản phẩm | Giải thích hành vi được đo, mức định danh và quyền liên quan | Căn cứ, điều kiện công nghệ theo nơi áp dụng |
| Log an ninh | Thông báo phù hợp về mục đích bảo vệ tài khoản | Điều kiện xử lý, retention, không tái dùng sang mục đích khác |

### 9.2. Tránh gộp tất cả vào một nút

**Phản mẫu:**

```text
[✓] Tôi đồng ý với điều khoản, phân tích, quảng cáo,
    nhận tin nhắn, chia sẻ đối tác và mọi mục đích khác.
[Nút "Tạo tài khoản"]
```

**Mẫu phân biệt để đánh giá:**

```text
Thông tin để cung cấp khóa học:
Chúng tôi sử dụng thông tin đăng ký và bài làm để vận hành
khóa học theo các điều kiện được giải thích trong Thông báo.

Những lựa chọn độc lập nếu hoạt động cần consent:
[ ] Nhận email giới thiệu khóa mới của nền tảng.
[ ] Dùng hoạt động học để cá nhân hóa quảng cáo.
[ ] Chia sẻ email cho đối tác B để đối tác chủ động liên hệ.

[Xem chi tiết] [Lưu lựa chọn] [Tiếp tục không chọn tùy chọn]
```

Đây là **mẫu giáo dục, không phải cấu hình pháp lý hoàn chỉnh**. Cần mô tả đầy đủ loại dữ liệu, bên kiểm soát, bên nhận, quyền và điều kiện theo luật áp dụng. Các quyết định hiển thị phải tương ứng với policy backend.

## 10. Thiết kế mặc định và tránh ép lựa chọn

Privacy by Default yêu cầu xem xét biện pháp bảo vệ ngay cả khi người dùng chưa chỉnh cấu hình. Đối với hoạt động **phải có consent**, không suy từ im lặng hay checkbox bật sẵn thành đồng ý hợp lệ.

| Kiểu mẫu | Vấn đề | Hướng thiết kế |
| --- | --- | --- |
| Bật sẵn mục đích quảng cáo cần consent | Có thể biến mặc định thành đồng ý | Chưa cấp consent thì không thực hiện hoạt động đó |
| “Đồng ý tất cả” lớn, “Không đồng ý” bị giấu | Tạo bất cân xứng thao tác | Đảm bảo lựa chọn dễ tìm và hiểu phù hợp nghĩa vụ |
| Tiếp tục bị chặn nếu không chọn mục đích độc lập | Có thể làm mất tính tự nguyện | Tách xử lý thiết yếu khỏi mục đích tùy chọn |
| Dùng lựa chọn A để tự bật B | Không đúng phạm vi mục đích | Quản lý từng purpose |
| Từ chối một lần nhưng liên tục bị hỏi lại | Gây áp lực và mệt mỏi | Quy tắc tần suất hợp lý, tôn trọng trạng thái |
| Trang quản lý có nút bật nhưng không có tắt | Khó thực hiện quyền/lựa chọn | Luồng thay đổi/rút rõ và thực thi thật |

Một lựa chọn không nhất thiết phải mang nhãn “Từ chối” trong mọi luồng, nhưng **hậu quả của không chọn phải được nêu chính xác**, và quyền/điều kiện xử lý không được đánh tráo bằng cách trình bày.

## 11. Những *deceptive design patterns* cần kiểm tra

Hướng dẫn EDPB 03/2022 phân loại các mẫu giao diện gây hiểu nhầm. Trong thực hành, có thể nhóm rủi ro như sau:

| Nhóm hành vi | Tình huống cụ thể | Tác động | Cách kiểm tra |
| --- | --- | --- | --- |
| **Overloading** — quá tải | Nhiều cửa sổ yêu cầu chia sẻ dữ liệu liên tục | Mệt mỏi, không hiểu quyết định | Đếm bước, thời điểm, tần suất nhắc lại |
| **Skipping** — khiến bỏ qua | Cấu hình mặc định bật thu dữ liệu nhiều nhất | Người dùng vô tình để nguyên | Kiểm tra mặc định và trạng thái khi không thao tác |
| **Stirring** — tác động cảm xúc | “Từ chối sẽ làm bạn bỏ lỡ tương lai thành công” | Gây áp lực | Review lời lẽ, thử hiểu của người dùng |
| **Obstructing/Hindering** — cản trở | Đồng ý một bước, rút qua email nhiều vòng | Quyền khó thực hiện | So sánh số bước và rào cản |
| **Fickle** — thiếu nhất quán | Cùng mục đích có ba tên ở web/mobile/email | Khó đối chiếu trạng thái | Kiểm thử đa kênh và bản dịch |
| **Left in the dark** — thiếu thông tin | Không nói nhà nhận hoặc ý nghĩa của tracking | Người dùng không biết mình chấp nhận gì | Đối chiếu thông báo với data map và payload |

**Mục tiêu là hành vi thực tế**, không phải chỉ dùng từ “dark pattern” như một nhãn đạo đức. Đánh giá nên dựa trên mức rõ ràng, tính tự nguyện, khả năng ra quyết định và điều kiện luật áp dụng.

### 11.1. Một quyết định hiển thị hai nơi khác nhau

Ứng dụng web có lựa chọn “Không nhận quảng cáo”, mobile hiển thị “Cải thiện đề xuất”, email lại nói “Lựa chọn sử dụng dữ liệu”. Người dùng không biết có phải cùng một hoạt động hay không. Một **purpose ID ổn định** và bản mô tả đã duyệt giúp giữ tên gọi nhất quán và tránh lệch hệ thống.

## 12. Giao diện xin quyền camera, micro và vị trí

Quyền thiết bị thường xuất hiện qua hộp thoại của trình duyệt/hệ điều hành. Hộp thoại hệ điều hành nêu tên quyền kỹ thuật, nhưng **không thể tự giải thích đầy đủ mục đích của ứng dụng**.

### 12.1. Trình tự đề xuất

```mermaid
sequenceDiagram
    participant U as Học viên
    participant UI as Giao diện bài nộp
    participant OS as Trình duyệt/Hệ điều hành
    participant APP as Ứng dụng
    U->>UI: Chọn "Ghi video bài nộp"
    UI-->>U: Giải thích mục đích, dữ liệu, lưu và cách dừng
    U->>UI: Bắt đầu quay
    UI->>OS: Yêu cầu quyền camera/micro
    OS-->>U: Hộp thoại quyền thiết bị
    OS-->>UI: Kết quả cấp/từ chối
    alt Được cấp và điều kiện xử lý hợp lệ
        UI->>APP: Bắt đầu chức năng trong phạm vi
        UI-->>U: Hiển thị trạng thái đang ghi và nút dừng
    else Từ chối hoặc không đủ điều kiện
        UI-->>U: Hướng dẫn khác hoặc lý do chức năng chưa thể chạy
    end
```

Để minh bạch:

- Không bật thu âm/ghi hình trước thời điểm người dùng hiểu và được phép.
- Chỉ thu khi cần, không ngầm ghi khi chuyển tab nếu không thuộc thiết kế đã được giải thích.
- Hiển thị **đang ghi / đã dừng / đang tải lên / đã tải xong** khác nhau.
- Giải thích video được lưu ở đâu, ai có quyền xem và thời hạn/tiêu chí lưu theo mức phù hợp.
- Nếu có phương án nộp tệp thay vì quay trực tiếp, trình bày lựa chọn có thật.
- Phân biệt **cấp quyền thiết bị** với **đồng ý xử lý dữ liệu theo luật** nếu hoạt động phải dựa trên consent.

## 13. Giao diện khi dùng AI và suy luận dữ liệu

Một nền tảng có thể dùng AI để chấm bài, gợi ý khóa hoặc tóm tắt ticket. Minh bạch cần tập trung vào **điều gì thực sự xảy ra với dữ liệu và đầu ra**, không chỉ gắn nhãn “AI-powered”.

Ví dụ nội dung cần giải thích khi thích hợp:

- Người dùng nhập những dữ liệu nào vào tính năng AI?
- Có gửi nội dung sang nhà cung cấp hoặc môi trường xử lý bên ngoài không?
- Dữ liệu có được lưu hay dùng cho mục đích khác, chẳng hạn huấn luyện, nếu có?
- Đầu ra dùng để hỗ trợ con người hay tự động quyết định một vấn đề ảnh hưởng đáng kể?
- Có những giới hạn, sai sót hoặc cách yêu cầu xem xét lại nào?
- Có thể tránh nhập dữ liệu nhạy cảm hoặc sử dụng chức năng thay thế không?

### 13.1. Ví dụ đoạn giải thích minh họa

> **Trợ lý học tập AI:** Nội dung câu hỏi bạn gửi sẽ được xử lý để tạo gợi ý trả lời. Không nhập thông tin sức khỏe, giấy tờ định danh hoặc dữ liệu của người khác nếu không cần. Xem thông tin về dịch vụ xử lý, thời hạn lưu và cách liên hệ khi có kết quả không chính xác tại **[đường dẫn thực tế]**.

Không dùng đoạn này để che giấu tình huống **nội dung thực tế được lưu và dùng thêm cho mục đích khác**. Nếu mô hình quyết định cấp chứng chỉ hoặc kết quả có tác động đáng kể, cần đánh giá nghĩa vụ và cơ chế bảo đảm riêng theo luật áp dụng.

### 13.2. Khi nào thông tin “AI” chưa đủ?

Một badge “AI” không nói rõ dữ liệu chuyển cho ai, dùng để làm gì, có phát sinh hồ sơ suy luận không hoặc người học có thể kiểm tra kết quả như thế nào. Minh bạch phải gắn với **dòng dữ liệu và quyết định**, không chỉ tên công nghệ.

## 14. Bên thứ ba và SDK: giải thích theo mục đích thật

Học viên không quan tâm microservice tên gì nhưng có quyền được thông tin theo phạm vi luật yêu cầu về **bên nhận và cách dữ liệu được xử lý**.

| Quan hệ | Ví dụ | Cần làm rõ |
| --- | --- | --- |
| Processor theo chỉ dẫn | Nhà gửi email thay nền tảng | Dữ liệu dùng gửi tin và phạm vi của nhà cung cấp |
| Đối tác tự quyết mục đích | Công ty tuyển dụng nhận thông tin học viên | Mục đích riêng, loại dữ liệu, vai trò, lựa chọn/căn cứ |
| SDK phân tích | Thu event tương tác | Dữ liệu thực thu, độ định danh, purpose, điều kiện kích hoạt |
| Công cụ quảng cáo | Nhận ID và hành vi | Mục đích nhắm đích, lựa chọn và bên nhận |
| Dịch vụ thanh toán | Nhận dữ liệu giao dịch cần thiết | Bên xử lý, loại dữ liệu và nghĩa vụ tương ứng |
| AI bên ngoài | Nhận prompt/tệp để xử lý | Loại nội dung, mục đích, lưu giữ và bên xử lý |

**Chuyển dữ liệu qua TLS hoặc ký hợp đồng bảo mật không thay thế nghĩa vụ minh bạch.** Cũng không nên tuyên bố mọi vendor là “đối tác độc lập”, vì vai trò thực tế khác nhau.

### 14.1. Kiểm tra các SDK bật ngầm

Giao diện có thể chỉ hiển thị “Bạn không bật quảng cáo” nhưng SDK đã gửi event ngay khi tải trang. Kiểm tra network payload trong môi trường thử nghiệm, cấu hình SDK, event bus, data warehouse và trạng thái server-side. Khi một mục đích bắt buộc có điều kiện đồng ý trước, công tắc UI phải **chặn cả khởi tạo/xuất dữ liệu liên quan**, không chỉ giấu banner quảng cáo.

## 15. Giải thích dữ liệu được lưu bao lâu

Không phải mọi loại dữ liệu đều có cùng thời hạn. Một thông báo chỉ ghi “lưu khi cần thiết” có thể quá chung nếu hệ thống đã có quy tắc lưu cụ thể.

Cần phân biệt:

- Dữ liệu tài khoản trong thời gian sử dụng dịch vụ và điều kiện sau đóng.
- Bài nộp, điểm/chứng chỉ theo mục đích học vụ.
- Log an ninh có thời hạn/tiêu chí riêng.
- Danh sách tiếp thị và bằng chứng lựa chọn.
- Chứng từ có nghĩa vụ lưu giữ độc lập.
- Backup/snapshot với cơ chế vòng đời và phục hồi.
- Dữ liệu đã chia sẻ với bên nhận/processor.

### 15.1. Cách diễn đạt theo ngữ cảnh

| Trường hợp | Thông tin nên cung cấp |
| --- | --- |
| Upload bài nộp | Ai có thể xem bài, vì sao lưu và tiêu chí lưu |
| Gửi ticket hỗ trợ | Nội dung được lưu để giải quyết yêu cầu, cách yêu cầu xử lý dữ liệu |
| Tạo chứng chỉ | Tên xuất hiện trên tài liệu có thể được chia sẻ/xác minh, quy trình sửa |
| Đóng tài khoản | Những dữ liệu dự kiến ngừng xử lý, những phần có thể còn nghĩa vụ và cách theo dõi |
| Xóa dữ liệu | Phân biệt “đã nhận yêu cầu”, “đang xử lý” và “đã đối soát” |

**Không tự hứa xóa ngay mọi bản sao** nếu còn backup, quy trình xóa đang chạy hoặc nghĩa vụ hợp lệ. Ngược lại, không viện lý do “backup” để nói dữ liệu sẽ luôn được giữ.

## 16. Hướng người dùng đến quyền của chủ thể dữ liệu

Một giao diện minh bạch không chỉ nói chuyện gì xảy ra, mà còn cho chủ thể biết họ có thể **xem, sửa, yêu cầu cung cấp, thay đổi/rút đồng ý khi áp dụng, hạn chế, phản đối hoặc xóa dữ liệu** theo pháp luật và bối cảnh.

### 16.1. Trung tâm quyền riêng tư

| Hạng mục | Điều người dùng thấy | Điều backend cần thực hiện |
| --- | --- | --- |
| Mục đích xử lý | Tên dễ hiểu và mô tả ngắn | Mapping đến purpose registry |
| Lựa chọn hiện hành | Theo từng mục đích/kênh | Trạng thái có hiệu lực, version, policy |
| Dữ liệu hồ sơ | Những trường có thể xem/chỉnh | Quyền theo bản ghi, xác minh phù hợp |
| Yêu cầu dữ liệu | Form gửi yêu cầu và hướng dẫn | DSAR workflow, tra nhiều hệ thống |
| Yêu cầu xóa/hạn chế | Phạm vi và tác động dự kiến | Đánh giá quyền, retention, phối hợp bên nhận |
| Trạng thái xử lý | Đã nhận, đang làm, hoàn tất một phần... | Kết quả thực tế ở từng đích, không tự tuyên bố xong |
| Liên hệ | Kênh hỗ trợ quyền riêng tư | Đầu mối và quy trình hoạt động |

Nếu người dùng đã xóa ứng dụng hoặc mất đăng nhập, nên có phương thức liên hệ và xác minh thay thế phù hợp. Không bắt buộc mọi quyền phải được xử lý qua một màn hình chỉ đăng nhập được khi còn tài khoản.

### 16.2. Thông báo không đồng nhất với consent ledger

Consent ledger có thể chứng minh một lựa chọn theo mục đích và phiên bản, nhưng **không tự chứng minh người dùng đã đọc, hiểu hoặc không bị gây áp lực**. Cần lưu phiên bản copy/UI và kết quả thử nghiệm thiết kế, đồng thời không thu thừa dữ liệu giám sát người dùng để “chứng minh minh bạch”.

## 17. Trạng thái hệ thống và thông báo lỗi phải trung thực

Nội dung quan trọng không chỉ ở trang đăng ký. Những màn hình **trạng thái và lỗi** cũng cần minh bạch.

| Trạng thái thực tế | Câu không nên viết | Câu rõ hơn |
| --- | --- | --- |
| Yêu cầu xóa đã được ghi nhận | “Đã xóa toàn bộ dữ liệu” | “Đã tiếp nhận yêu cầu. Một số hệ thống đang xử lý.” |
| Từ chối một quyền thiết bị | “Bạn phải chia sẻ dữ liệu để dùng ứng dụng” | “Tính năng quay trực tiếp cần camera; bạn có thể dùng cách nộp khác nếu có.” |
| Nhà cung cấp chưa xác nhận | “Yêu cầu của bạn đã hoàn tất” | “Chúng tôi đang xác minh kết quả ở dịch vụ liên quan.” |
| Một trường hồ sơ chưa xác minh | “Thông tin đã chính xác” | “Thông tin mới đang chờ xác minh.” |
| Dữ liệu không tìm được trong một kho | “Chúng tôi không giữ dữ liệu nào khác” | “Không tìm thấy trong nguồn đã kiểm tra; các nguồn khác đang được đối soát.” |
| Người dùng tắt quảng cáo | “Ứng dụng ngừng mọi xử lý” | “Mục đích quảng cáo này đã được tắt trong phạm vi có hiệu lực.” |

**Không dùng thông báo thành công như một cách kết thúc hỗ trợ sớm.** Thông điệp phải khớp trạng thái dữ liệu thực tế, bằng chứng và giới hạn.

## 18. Accessibility và khả năng hiểu của nhiều nhóm người

Một thông báo chỉ hiển thị bằng chữ cực nhỏ, màu nhạt hoặc icon không có nhãn có thể vô hình đối với nhiều người.

### 18.1. Checklist khả năng tiếp cận

- Văn bản có tương phản đủ và hỗ trợ zoom/reflow trên màn hình nhỏ.
- Không dùng màu sắc là kênh thông tin duy nhất.
- Checkbox, switch, nút và link có nhãn dễ hiểu cho trình đọc màn hình.
- Thứ tự focus hợp lý, thao tác được bằng bàn phím và công nghệ hỗ trợ.
- Dialog có tiêu đề và quản lý focus đúng; không tự đóng trước khi người dùng đọc.
- Thông báo trạng thái có thể được thông báo cho screen reader mà không gây nhiễu.
- Chữ, ngôn ngữ và ví dụ phù hợp với độ tuổi/khả năng hiểu của người dùng.
- Nếu cung cấp bản dịch, tên mục đích và hệ quả của lựa chọn nhất quán giữa các ngôn ngữ.
- Không dùng hover-only tooltip cho thông tin bắt buộc vì người dùng di động hoặc dùng bàn phím có thể không thấy.
- Link “Tìm hiểu thêm” có nội dung đích rõ và vẫn hoạt động khi người dùng chưa đăng nhập.

Dùng hướng dẫn **WCAG** làm tham chiếu kỹ thuật về accessibility, đồng thời kiểm thử với người dùng có nhu cầu khác nhau.

### 18.2. Ngôn ngữ tiếng Việt dễ hiểu

Ưu tiên:

- “Chúng tôi dùng lịch sử xem bài để đề xuất quảng cáo” hơn “dữ liệu hành vi cho tối ưu trải nghiệm”.
- “Bên nhận” được giải thích bằng ví dụ thực thay vì một thuật ngữ hợp đồng mà người dùng phải đoán.
- “Bạn có thể thay đổi lựa chọn bất kỳ lúc nào trong Cài đặt” **chỉ khi thực tế đúng** theo điều kiện áp dụng.
- “Chúng tôi đang xử lý yêu cầu” thay vì “thành công” khi chưa đối soát.

Đừng dịch `processing` thành “xử lý” rồi cho rằng ai cũng hiểu. Trong thông báo cho người dùng, nên nói rõ **thu thập, lưu, dùng, gửi, phân tích** tùy hoạt động.

## 19. Thiết kế cho trẻ em và người cần hỗ trợ

Nền tảng học tập có thể phục vụ trẻ em. Nội dung quyền riêng tư cho trẻ cần ngắn gọn, cụ thể, có ví dụ, tránh ngôn ngữ gây sợ hãi hoặc thúc ép.

Cần đánh giá:

- Ai là người đưa ra quyết định hợp lệ và trong tình huống nào cần người đại diện?
- Các ngưỡng tuổi và yêu cầu xác minh cụ thể của luật áp dụng?
- Có thể giải thích bằng từ dễ hiểu mà vẫn giữ nội dung quan trọng?
- Có sử dụng biểu tượng hoặc ví dụ minh họa dễ hiểu, không đánh lạc hướng?
- Có cấm hoặc giới hạn một số hoạt động theo dõi/quảng cáo đối với nhóm này không?
- Có tránh thu thêm giấy tờ/trẻ em chỉ để xác minh một thao tác không cần mức đó?

**Không tự áp dụng một ngưỡng tuổi toàn cầu.** Pháp luật Việt Nam, GDPR và quy định chuyên ngành có điều kiện riêng; UI cần dựa trên đánh giá đúng nơi áp dụng.

## 20. Mô hình nội dung: dùng một nguồn sự thật cho UI và backend

Để tránh lệch, UI nên lấy mô tả từ một **purpose/notice registry có phiên bản**, thay vì mỗi nhóm tự viết một câu marketing.

```yaml
purposeId: optional_course_news_email
displayNameVi: "Nhận email giới thiệu khóa học mới"
summaryVi: "Dùng email để gửi thông tin khóa học mới của nền tảng."
dataClasses:
  - contact_email
controllerRef: approved_learning_controller
recipientRefs:
  - approved_email_processor
legalAssessmentRef: LEGAL-SCOPE-REVIEW
choiceModel: requires_verified_choice_when_applicable
defaultState: not_granted
noticeVersion: "2026-privacy-choice-v4"
detailPageRef: "/privacy/purposes/course-news"
effectiveFrom: "2026-11-01"
reviewStatus: approved_for_specific_scope
changeTriggers:
  - new_data_field
  - purpose_change
  - recipient_change
  - jurisdiction_change
```

Đây là cấu trúc minh họa, **không phải căn cứ pháp lý tự động**. Trường `reviewStatus` chỉ đáng tin khi quy trình đánh giá và người có thẩm quyền phê duyệt thật sự tồn tại; không cho client tự gửi `approved`.

### 20.1. Quy tắc quản trị copy

- Mỗi purpose ID có tên hiển thị đủ rõ, owner và người phê duyệt.
- Mô tả ngắn phải khớp mô tả đầy đủ, dữ liệu thật và bên nhận.
- Version của thông báo có hiệu lực theo thời điểm và phạm vi.
- Thay đổi mục đích/dữ liệu/bên nhận kích hoạt đánh giá nội dung và lựa chọn nếu cần.
- Bản dịch được kiểm tra độc lập, không tự rút ngắn bỏ thông tin quan trọng.
- Mỗi thành phần UI phải biết link chi tiết và kênh quyền tương ứng.
- Có test về hợp đồng giữa UI registry, API schema, event và data map.

**Một registry không làm mọi giao diện tự động minh bạch**, nhưng giúp phát hiện sự khác nhau giữa điều đã công bố và điều đang được thực thi.

## 21. Contract giữa UI, consent và điểm xử lý

```mermaid
flowchart LR
    R["Purpose + Notice Registry"] --> UI["UI components và microcopy"]
    R --> POL["Policy enforcement"]
    UI --> C["Consent / Preference Service"]
    C --> E["Outbox: ChoiceChanged"]
    E --> SDK["Client SDK / Tracking"]
    E --> JOB["Email/marketing workers"]
    E --> V["Processors / CRM"]
    POL --> API["API + Data Stores"]
    SDK --> A["Giám sát payload"]
    JOB --> A
    V --> A
    API --> A
    A --> Q["Audit, QA và đối soát nội dung/thực tế"]
```

Một lựa chọn `personalized_ads=false` trên màn hình **không có tác dụng** nếu SDK đã phát dữ liệu tới đối tác trước khi màn hình hiện ra hoặc marketing worker không kiểm tra trạng thái có hiệu lực trước khi gửi.

Cần kiểm soát cả:

- Thời điểm khởi tạo SDK;
- Trạng thái lựa chọn theo mục đích;
- Môi trường và tenant;
- Phiên bản thông báo;
- Dữ liệu thật được truyền;
- Bên nhận và phép biến đổi ở backend;
- Retry, queue chậm và cập nhật sau khi rút;
- Quy tắc lưu giữ/xóa, bản sao và nhà cung cấp.

## 22. Ví dụ TypeScript: kiểm tra tính nhất quán của cấu hình hiển thị

Đoạn mã mang tính giáo dục: kiểm tra UI không công bố một lựa chọn mà thiếu mô tả/mapping hoặc dùng mặc định không phù hợp với hoạt động bắt buộc dựa trên consent.

```ts
type ConsentMode = "required_for_processing" | "not_basis";
type PurposeConfig = {
  id: string;
  consentMode: ConsentMode;
  displayNameVi: string;
  summaryVi: string;
  dataClasses: readonly string[];
  recipientRefs: readonly string[];
  detailUrl: string;
  defaultGranted: boolean;
  reviewStatus: "approved" | "pending" | "suspended";
};

type ValidationIssue = {
  purposeId: string;
  code: string;
};

function validatePurposeForUi(
  p: PurposeConfig,
): ValidationIssue[] {
  const issues: ValidationIssue[] = [];
  const requireField = (ok: boolean, code: string): void => {
    if (!ok) issues.push({ purposeId: p.id, code });
  };

  requireField(p.reviewStatus === "approved", "scope_not_approved");
  requireField(p.displayNameVi.trim().length > 0, "missing_title");
  requireField(p.summaryVi.trim().length > 0, "missing_summary");
  requireField(p.dataClasses.length > 0, "unknown_data_classes");
  requireField(p.detailUrl.startsWith("/privacy/"), "detail_link_missing");

  if (p.consentMode === "required_for_processing") {
    requireField(!p.defaultGranted, "consent_enabled_by_default");
  }

  return issues;
}

const example: PurposeConfig = {
  id: "optional_course_news_email",
  consentMode: "required_for_processing",
  displayNameVi: "Nhận email giới thiệu khóa học mới",
  summaryVi: "Dùng email để gửi bản tin khóa học mới.",
  dataClasses: ["contact_email"],
  recipientRefs: ["approved_email_processor"],
  detailUrl: "/privacy/purposes/course-news",
  defaultGranted: false,
  reviewStatus: "approved",
};

const issues = validatePurposeForUi(example);
```

**Giới hạn:** Hàm kiểm tra **cấu trúc và một số quy tắc**, không thể đánh giá tính tự nguyện, chất lượng lời giải thích, luật áp dụng hoặc dữ liệu thực tế được gửi. Những trường như `consentMode` phải do quy trình quản trị đáng tin quyết định trước. Một policy có `reviewStatus="approved"` vẫn có thể sai nếu tài liệu phê duyệt không phản ánh luồng dữ liệu thật.

### 22.1. Kiểm thử unit minh họa

```ts
import { describe, expect, it } from "vitest";

describe("privacy UI configuration", () => {
  it("rejects a pre-enabled consent-based purpose", () => {
    const broken: PurposeConfig = {
      ...example,
      defaultGranted: true,
    };
    expect(validatePurposeForUi(broken))
      .toContainEqual({
        purposeId: "optional_course_news_email",
        code: "consent_enabled_by_default",
      });
  });

  it("requires an explanatory detail destination", () => {
    const broken: PurposeConfig = {
      ...example,
      detailUrl: "",
    };
    expect(validatePurposeForUi(broken).some(
      (issue) => issue.code === "detail_link_missing",
    )).toBe(true);
  });

  it("accepts a structurally complete example", () => {
    expect(validatePurposeForUi(example)).toEqual([]);
  });
});
```

Không coi các unit test này là kết luận tuân thủ. Cần **test giao diện với người thực, accessibility, nội dung tiếng Việt, API và network payload**, kể cả khi có lỗi hoặc dữ liệu thay đổi.

## 23. Kiểm thử UX và tính hiểu được

Một nguyên tắc chỉ có hiệu lực nếu người dùng **nhận ra và hiểu đúng**. Có thể đặt câu hỏi nghiên cứu không dẫn dắt:

- “Theo bạn ứng dụng sẽ sử dụng thông tin nào sau khi bạn bấm nút này?”
- “Ai có thể nhận thông tin này?”
- “Nếu bạn không chọn quảng cáo, điều gì thay đổi?”
- “Bạn sẽ vào đâu để đổi lựa chọn sau một tuần?”
- “Nút này có nghĩa hệ thống đã xóa dữ liệu hay mới tiếp nhận yêu cầu?”
- “Bạn có thể tiếp tục học mà không chấp nhận hoạt động tùy chọn này không?”
- “Thông báo này có từ nào bạn không hiểu hoặc hiểu khác với dự kiến không?”

### 23.1. Phương pháp đánh giá

| Phương pháp | Có thể phát hiện | Giới hạn |
| --- | --- | --- |
| Usability test có nhiệm vụ | Người dùng tìm/hiểu được thông tin không | Mẫu nhỏ, có thể khác thực tế sản phẩm |
| Comprehension interview | Hiểu mục đích, bên nhận, hệ quả thế nào | Câu hỏi dẫn dắt có thể làm kết quả sai |
| Heuristic review | Copy, thứ bậc, dark patterns, đường rút | Không chứng minh mọi người hiểu |
| Accessibility audit | Bàn phím, contrast, screen reader, zoom | Không chứng minh căn cứ xử lý |
| A/B test có guardrail | Khả năng hiểu và tìm chức năng | Không được tối ưu ép tăng tỷ lệ đồng ý bằng thao túng |
| Network/backend test | Dữ liệu thật có theo lựa chọn không | Không đánh giá đầy đủ trải nghiệm người dùng |
| Privacy/legal review | Điều kiện và thông tin bắt buộc | Không thay thế hành vi runtime |

**Tỷ lệ consent cao không phải chỉ số chất lượng minh bạch.** Nó có thể tăng vì người dùng hiểu giá trị thật, nhưng cũng có thể do nút từ chối bị giấu. Nên đo **mức hiểu đúng, khả năng tìm điều khiển, số thao tác và sự nhất quán giữa quyết định và hệ thống**, không tối ưu “đồng ý bằng mọi giá”.

## 24. Các chỉ số UX và kỹ thuật cần đo

- **Comprehension rate:** tỷ lệ người thử nghiệm trả lời đúng mục đích/dữ liệu/bên nhận sau khi đọc.
- **Findability:** tỷ lệ tìm được quyền hoặc cài đặt trong tác vụ kiểm thử.
- **Task completion:** có thể đổi/tắt một mục đích độc lập không?
- **Steps-to-withdraw:** số bước để thay đổi/rút so với lúc bật trong hành trình tương ứng.
- **Copy-policy mismatch:** số mục đích có khác biệt giữa UI và registry.
- **Network-policy mismatch:** số lần payload xuất hiện khi điều kiện xử lý chưa đủ.
- **Propagation latency:** thời gian từ lựa chọn có hiệu lực đến khi các đích áp dụng.
- **Error clarity:** người dùng có hiểu một tác vụ đang chờ, lỗi hay hoàn tất không?
- **Accessibility failures:** lỗi theo độ nghiêm trọng và nhóm người dùng.
- **Undeclared recipients:** bên nhận xuất hiện ở runtime nhưng không có trong data map/notice.
- **Notice coverage:** tỷ lệ điểm thu dữ liệu mới có thông tin đúng ngữ cảnh theo yêu cầu.

### 24.1. Cẩn thận với telemetry về quyền riêng tư

Đo người dùng có mở thông báo hay không cũng là xử lý dữ liệu và có thể tạo dấu vết hành vi. Không thu dữ liệu định danh chi tiết chỉ để giám sát “họ đã đọc mấy giây”. Có thể ưu tiên **nghiên cứu nhiệm vụ có sự tham gia phù hợp, số liệu tổng hợp và log tối thiểu**.

Một chỉ số đẹp nhưng không có định nghĩa/nguồn đo tin cậy không đủ để công bố “người dùng đều hiểu”.

## 25. Ma trận kiểm thử minh bạch từ UI đến backend

| ID | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| UI-01 | Người dùng tới form đăng ký lần đầu | Có thông tin về mục đích chính và đường tới chi tiết |
| UI-02 | Form thu thêm ngày sinh nhưng không có lý do | Review/kiểm thử phát hiện thiếu mục đích và tính cần thiết |
| UI-03 | Checkbox tiếp thị dựa trên consent được tích sẵn | Không đạt; không suy ra consent khi chưa có hành động hợp lệ |
| UI-04 | Bỏ qua mục đích quảng cáo tùy chọn nhưng bấm tiếp tục | Không tự bật tracking tương ứng |
| UI-05 | Đồng ý email giới thiệu nhưng từ chối chia sẻ đối tác | Không gửi email/điểm cho bên độc lập ngoài scope |
| UI-06 | Nút từ chối bị giấu dưới nhiều màn | Review phát hiện nguy cơ gây cản trở |
| UI-07 | Thông báo nói “không chia sẻ” nhưng có email processor | Copy/data map phải được đối chiếu, sửa nếu sai |
| UI-08 | Mở tính năng quay video | Giải thích trước khi hỏi quyền camera/micro |
| UI-09 | Camera bị từ chối | Hệ thống giải thích hậu quả thật, không gây áp lực sai |
| UI-10 | Bấm “Dừng ghi” | Thu âm/ghi hình dừng theo trạng thái được mô tả |
| UI-11 | SDK quảng cáo chạy trước khi xử lý lựa chọn cần thiết | Network test fail; ngăn truyền ngoài điều kiện |
| UI-12 | Web tắt một mục đích nhưng mobile vẫn hiển thị bật | Đồng bộ trạng thái, kiểm tra version |
| UI-13 | Worker email chờ trong queue sau khi lựa chọn đổi | Kiểm tra trạng thái có hiệu lực trước khi xử lý |
| UI-14 | Thêm đối tác nhận dữ liệu nhưng copy vẫn “chỉ dùng nội bộ” | Gate phát hành thất bại |
| UI-15 | Trợ lý AI gửi prompt sang nhà cung cấp nhưng không giải thích | Review và sửa luồng thông tin |
| UI-16 | AI tạo đề xuất có thể gây ảnh hưởng đáng kể | Đánh giá biện pháp bảo đảm/giải thích theo luật áp dụng |
| UI-17 | Tên mục đích khác giữa app, policy và email | Kiểm thử nhất quán phát hiện |
| UI-18 | Trình đọc màn hình không đọc nhãn lựa chọn | Accessibility test fail |
| UI-19 | Tooltip quan trọng chỉ xuất hiện khi hover | Có cách mở cho mobile/bàn phím |
| UI-20 | Màn hình nhỏ che nút thay đổi lựa chọn | Test responsive fail |
| UI-21 | Học viên chưa đủ điều kiện tuổi theo trường hợp luật áp dụng | Áp dụng thiết kế và kiểm soát riêng, không tự đoán |
| UI-22 | Trang quyền nói có thể sửa email nhưng API luôn từ chối | Phát hiện lời hứa sai thực tế |
| UI-23 | Người dùng yêu cầu xóa và UI báo xong khi task mới queued | Trạng thái hiển thị phải đúng sự thật |
| UI-24 | Nhân viên hỗ trợ không tìm được đường liên hệ công bố | Test kênh và ownership thất bại |
| UI-25 | Copy nói “xóa ngay mọi nơi” nhưng backup còn theo chính sách | Phải sửa cam kết và giải thích vòng đời đúng |
| UI-26 | Mục đích mới được bật theo bản notice cũ | Có trigger đánh giá lại trước khi mở rộng |
| UI-27 | Event đến sai thứ tự làm bật lại lựa chọn đã rút | Policy/runtime phải chống ghi đè trạng thái cũ |
| UI-28 | Người dùng bấm “Từ chối” rồi bị hỏi lại liên tục | Kiểm tra tần suất và nguy cơ gây áp lực |
| UI-29 | Hệ thống có hai ngôn ngữ nhưng bản dịch bỏ câu bên nhận | Soát bản dịch và dữ liệu bắt buộc |
| UI-30 | Dữ liệu chia sẻ cho đối tác có thêm trường mới | Contract test và nội dung thông báo phải khớp |
| UI-31 | Thông báo dài, nhiều thuật ngữ khiến người thử không hiểu | Sửa copy và kiểm thử comprehension |
| UI-32 | Không thể quản lý lựa chọn sau khi mất tài khoản | Có kênh thực hiện quyền thay thế phù hợp |
| UI-33 | Chứng chỉ công khai tên học viên khi chia sẻ link | Giải thích hệ quả hiển thị tên và lựa chọn chức năng phù hợp |
| UI-34 | Từ chối tracking nhưng log an ninh cần thiết vẫn hoạt động | Không đánh đồng các mục đích, điều kiện được rà soát riêng |
| UI-35 | Tỷ lệ “đồng ý” tăng sau khi làm nút từ chối nhỏ đi | Đánh giá tính công bằng và mức hiểu, không xem chỉ số tăng là thành công |

**Phạm vi kiểm thử:** cần dữ liệu giả lập, phiên bản notice, trạng thái lựa chọn, request/network capture kiểm soát, kết quả từ bên nhận thử nghiệm và bằng chứng tại điểm thực thi. Không kết luận “minh bạch” chỉ từ ảnh chụp UI.

## 26. Quy trình thiết kế và review trước phát hành

```mermaid
flowchart TD
    A["Đề xuất tính năng"] --> B["Xác định purpose, data classes, lawful conditions"]
    B --> C["Đánh giá tính cần thiết, bên nhận, retention, quyền"]
    C --> D["Viết thông báo theo ngữ cảnh + thông báo đầy đủ"]
    D --> E["Wireframe và kiểm tra dark patterns/accessibility"]
    E --> F["Gắn UI vào registry, consent/policy và backend"]
    F --> G["Unit + integration + network + UX tests"]
    G --> H{"Đã phù hợp theo scope?"}
    H -->|"Chưa"| I["Sửa thiết kế / dữ liệu / wording"]
    I --> C
    H -->|"Có"| J["Phê duyệt và phát hành"]
    J --> K["Giám sát drift, phản hồi người dùng, định kỳ rà soát"]
    K --> B
```

### 26.1. Người chịu trách nhiệm

| Vai trò | Trách nhiệm |
| --- | --- |
| Product owner | Mục đích tính năng, phạm vi người dùng, ưu tiên |
| UX/content designer | Wireframe, microcopy, cấu trúc thông tin, accessibility |
| Data owner | Data classes, nguồn, dẫn xuất và bên nhận |
| Engineering | API/SDK/ETL thực thi đúng điều kiện, version và trạng thái |
| Security/privacy | Rủi ro xử lý, kiểm soát quyền, tối thiểu hóa, đánh giá tác động |
| Legal/compliance theo bối cảnh | Luật áp dụng, căn cứ, điều kiện và thông tin bắt buộc |
| QA | Test lựa chọn, hành trình, network và fallback |
| Support/operations | Kênh quyền, thông báo lỗi và trạng thái yêu cầu |

**Không có một nhóm nào tự bảo đảm toàn bộ minh bạch.** Content design có thể viết chính xác nhưng backend gửi dữ liệu khác; kỹ thuật có thể chặn sai phạm vi nhưng UI không giúp người dùng hiểu lựa chọn.

## 27. Case study: thêm tính năng “Gợi ý lộ trình thông minh”

### 27.1. Tình huống

Nền tảng A định bổ sung chức năng gợi ý khóa học. Bản thiết kế ban đầu:

- Khi mở trang, client tự động gửi toàn bộ lịch sử học, điểm, email và ticket hỗ trợ sang dịch vụ phân tích.
- Trang chỉ hiển thị nhãn “Gợi ý thông minh”.
- Nút “Bật gợi ý” được bật sẵn và tắt khó tìm.
- Dịch vụ gửi dữ liệu có thể dùng thông tin cho một mục đích khác chưa được đánh giá.
- Khi người dùng tắt, kết quả vẫn được dùng để tạo phân khúc quảng cáo.

Tính năng chưa có **mô tả mục đích, dữ liệu tối thiểu và giới hạn bên nhận** đáng tin. Không thể sửa bằng cách đơn giản thêm một tooltip “Chúng tôi tôn trọng dữ liệu của bạn”.

### 27.2. Phân tách hoạt động

| Thành phần | Câu hỏi | Phương án thiết kế |
| --- | --- | --- |
| Gợi ý học tập trong sản phẩm | Dùng trường nào là đủ? | Ưu tiên tiến độ/khóa quan tâm thay vì ticket và email nếu không cần |
| Phân tích chất lượng gợi ý | Có cần ID cá nhân và lịch sử chi tiết không? | Tổng hợp/giảm độ chi tiết khi phù hợp |
| Quảng cáo cá nhân hóa | Có cùng mục đích với gợi ý học không? | Đánh giá riêng, không tự kích hoạt |
| Dịch vụ bên ngoài | Ai nhận, làm gì, retention? | Công bố đúng vai trò, dữ liệu, điều kiện |
| Quyền và lựa chọn | Người dùng bật/tắt/kiểm tra thế nào? | Cài đặt có tên dễ hiểu, trạng thái có hiệu lực |
| Dữ liệu lịch sử đã gửi | Có phải xử lý, ngừng, xóa/hạn chế? | Đánh giá điều kiện, đối soát các bên nhận |
| Hiệu quả tính năng | Cần đo thế nào không ép consent? | Usability và chất lượng gợi ý, không chỉ tỷ lệ bật |

### 27.3. Lời giải thích đề xuất

```text
Gợi ý khóa học phù hợp

Khi tính năng này được kích hoạt theo điều kiện áp dụng,
chúng tôi dùng danh sách khóa học đã tham gia và tiến độ học
để đề xuất những khóa tiếp theo.

Thông tin này không tự động cho phép sử dụng dữ liệu
cho quảng cáo hoặc chia sẻ cho bên độc lập.

[Tìm hiểu dữ liệu và bên xử lý] [Quản lý lựa chọn]
```

Nội dung này **chỉ đúng nếu kiến trúc thực sự giữ phạm vi như đã mô tả**. Nếu có dữ liệu nhạy cảm, xử lý bằng AI, bên nhận khác hoặc cơ chế tự động ra quyết định, phải cập nhật nội dung và kiểm soát tương ứng.

### 27.4. Bộ tiêu chí chấp nhận

- Mỗi hoạt động có mục đích và điều kiện xử lý được đánh giá.
- Email, ticket hỗ trợ và trường không cần thiết bị loại khỏi payload.
- UI hiển thị dữ liệu thực dùng, mục đích và bên nhận ở mức phù hợp.
- Nếu hoạt động dựa trên consent, không bật khi chưa có lựa chọn hợp lệ.
- Tắt lựa chọn liên quan thực sự dừng hoạt động thuộc scope tại SDK/API/worker.
- Không tự dùng điểm/tiến độ cho quảng cáo khi chỉ có điều kiện cho gợi ý học.
- Test đa thiết bị, network payload và đối tác chứng minh hành vi thật.
- Người thử nghiệm hiểu được sự khác biệt giữa gợi ý học và quảng cáo cá nhân hóa.
- Privacy center và thông báo đầy đủ có nội dung nhất quán.
- Có retention, quyền chủ thể và quy trình xử lý khi mục đích kết thúc.

## 28. Rủi ro thay đổi và đánh giá tác động

Giao diện minh bạch phải được rà soát khi:

- Thu thêm loại dữ liệu cá nhân, đặc biệt dữ liệu nhạy cảm.
- Chuyển từ dữ liệu tổng hợp sang theo dõi cá nhân.
- Thêm nhà nhận, subprocessor, SDK hoặc tính năng AI.
- Kết hợp các nguồn để suy luận hành vi/khả năng mua.
- Chuyển mục đích từ hỗ trợ học tập sang tiếp thị hoặc đánh giá cá nhân.
- Mở rộng cho trẻ em, trường học hoặc thị trường pháp lý mới.
- Thay đổi thời hạn lưu, kênh liên hệ, phương thức xóa hoặc quyền.
- Có phản hồi người dùng cho thấy họ hiểu sai hậu quả của nút bấm.

### 28.1. Đánh giá tác động quyền riêng tư

Một PIA/DPIA hoặc hồ sơ tương ứng khi cần nên ghi:

1. Mục đích, căn cứ/điều kiện và mô tả hoạt động.
2. Dữ liệu, người dùng, nguồn, luồng, nhà nhận và dữ liệu dẫn xuất.
3. Rủi ro đối với quyền, kỳ vọng và khả năng hiểu/lựa chọn.
4. Phương án giảm dữ liệu và tránh hoạt động không cần thiết.
5. Thiết kế thông báo theo ngữ cảnh và cơ chế thực hiện quyền.
6. Rủi ro gây hiểu nhầm hoặc ép lựa chọn.
7. Kiểm soát tại backend, SDK, ETL, vendor và vòng đời dữ liệu.
8. Test, owner, rủi ro còn lại, phê duyệt và trigger đánh giá lại.

Minh bạch không chỉ là tiêu chí sau cùng của bản thiết kế. **Nó là một yêu cầu đầu vào của kiến trúc**, ảnh hưởng việc dữ liệu có được thu/ghép/chia sẻ hay không.

## 29. Checklist đánh giá giao diện minh bạch

- [ ] Mỗi điểm thu dữ liệu có mục đích xác định và thông tin phù hợp trước khi xử lý.
- [ ] Microcopy nêu được dữ liệu, mục đích, bên liên quan và hệ quả của hành động.
- [ ] Nội dung ngắn và chính sách đầy đủ không mâu thuẫn nhau.
- [ ] Các thông báo liên kết được với purpose registry và data map có phiên bản.
- [ ] Các hoạt động không dùng consent không bị mô tả sai là lựa chọn đồng ý tùy ý.
- [ ] Các mục đích cần consent có lựa chọn độc lập, không suy từ im lặng/mặc định.
- [ ] Có đường từ chối/thay đổi/rút dễ hiểu theo điều kiện pháp luật áp dụng.
- [ ] Không dùng lời lẽ đe dọa, gây xấu hổ hoặc đánh lạc hướng để tăng tỷ lệ đồng ý.
- [ ] Không hỏi lặp lại quá mức khi người dùng đã thể hiện lựa chọn.
- [ ] Quyền camera/micro/vị trí được giải thích trước hộp thoại hệ điều hành khi phù hợp.
- [ ] Trạng thái ghi, tải lên, gửi dữ liệu và ngừng thu được hiển thị đúng.
- [ ] SDK không phát dữ liệu ngoài phạm vi khi điều kiện xử lý chưa đủ.
- [ ] Bên nhận, AI và những việc dùng dữ liệu tiếp theo được giải thích đúng thực tế.
- [ ] Có thông tin cần thiết về retention và hệ quả khi kết thúc tài khoản.
- [ ] Quyền chủ thể và đầu mối liên hệ dễ tìm, kể cả khi không còn tài khoản.
- [ ] Các trạng thái “đã nhận/đang xử lý/đã hoàn tất” khớp trạng thái backend.
- [ ] Accessibility được kiểm tra trên bàn phím, screen reader, zoom và mobile.
- [ ] Nội dung tiếng Việt/bản dịch được thử hiểu với người dùng phù hợp.
- [ ] Có test web/mobile đồng bộ lựa chọn, version và mục đích.
- [ ] Network/API/ETL test xác nhận dữ liệu và bên nhận khớp thông báo.
- [ ] Các thay đổi data field, SDK, bên nhận và mục đích kích hoạt review trước phát hành.
- [ ] Không tối ưu chỉ số “tỷ lệ đồng ý” bằng cách làm giảm tính tự nguyện.
- [ ] Có kết quả PIA/đánh giá rủi ro khi hoạt động có mức độ liên quan.
- [ ] Bằng chứng và telemetry về việc hiển thị thông báo được tối thiểu hóa, bảo vệ và lưu đúng hạn.

## 30. Câu hỏi tự kiểm tra và bài tập

### Câu hỏi

1. Tại sao chỉ có một đường dẫn “Privacy Policy” không đủ để tạo trải nghiệm minh bạch?
2. Ba đặc điểm của thông tin minh bạch ngay tại hành động người dùng là gì?
3. Phân biệt **giải thích xử lý**, **xin đồng ý** và **cấp quyền camera của hệ điều hành**.
4. Vì sao “nâng cao trải nghiệm” có thể là microcopy không đủ rõ?
5. Cách trình bày nào khiến người dùng hiểu họ đã đồng ý chia sẻ dữ liệu cho đối tác dù họ chỉ muốn dùng khóa học?
6. Một công tắc UI “Tắt quảng cáo” còn phải được kiểm chứng ở những lớp kỹ thuật nào?
7. Tại sao tỷ lệ consent tăng không chứng minh giao diện tốt hơn?
8. Một giao diện có nút chấp nhận sáng màu và nút từ chối ẩn sau bốn trang có những rủi ro nào?
9. Khi UI báo “Đã xóa dữ liệu”, bằng chứng backend nào cần thiết?
10. Vì sao màn hình cấp quyền micro nên có giải thích trước prompt hệ điều hành?
11. Thông báo theo lớp có thể làm mất minh bạch trong trường hợp nào?
12. Bạn cần giải thích gì khi một tính năng AI gửi prompt/tệp cho bên xử lý ngoài nền tảng?
13. Nếu học viên có dữ liệu nhạy cảm hoặc là trẻ em, thiết kế cần bổ sung những bước đánh giá nào?
14. Một purpose registry có thể giúp đồng bộ UI và backend ra sao? Vì sao nó không tự tạo căn cứ xử lý?
15. Những lỗi accessibility nào có thể khiến người dùng không thực hiện được lựa chọn?
16. Hãy nêu một cách đo **mức hiểu đúng** không cần theo dõi chi tiết lịch sử click của từng học viên.

### Bài tập thực hành

Nền tảng học tập có:

- `registration_form` — đăng ký bằng email;
- `video_submission` — ghi âm/hình bài nộp;
- `progress_service` — lưu điểm, tiến độ;
- `recommendation_ai` — đề xuất khóa học;
- `analytics_sdk` — ghi sự kiện xem bài;
- `marketing_crm` — gửi quảng cáo;
- `privacy_center` — quản lý lựa chọn và quyền.

Bản thiết kế ban đầu có nút “Bắt đầu học” kèm một checkbox đã tích sẵn cho mọi hoạt động; SDK chạy ngay khi tải trang; camera được bật trước lúc giải thích; AI dùng cả ticket hỗ trợ nhưng chỉ hiển thị nhãn “đề xuất thông minh”; trang quyền có nút xóa báo thành công ngay dù CRM chưa xử lý.

Hãy:

1. Lập bảng **touchpoint → dữ liệu → mục đích → bên nhận → điều kiện xử lý → microcopy → khả năng điều khiển**.
2. Phân biệt chức năng cần để cung cấp khóa học với các mục đích khác phải được đánh giá độc lập.
3. Thiết kế lại màn hình đăng ký và màn hình quay video bằng thông báo theo ngữ cảnh.
4. Viết ít nhất **bốn đoạn microcopy** rõ mục đích và tác động, tránh từ mơ hồ.
5. Vẽ hành trình từ lần đầu đăng ký tới thay đổi lựa chọn và đóng tài khoản.
6. Viết ít nhất **tám test cases** gồm mặc định, consent theo mục đích, SDK, camera, AI, bên nhận, accessibility và trạng thái xóa.
7. Đề xuất cách bảo đảm bản dịch, version và UI/backend cùng một nguồn mô tả mục đích.
8. Định nghĩa ba chỉ số kiểm chứng **mức hiểu đúng**, không chỉ tỷ lệ chọn “Đồng ý”.
9. Nêu cách xử lý nếu phát hiện dữ liệu ticket đã gửi qua AI bên ngoài trước khi có đánh giá thích hợp.

**Tiêu chí đánh giá:** Bài làm cần cho thấy **người dùng biết điều gì sẽ xảy ra trước khi quyết định, có lựa chọn thực sự khi áp dụng, UI phản ánh dữ liệu thật và các hệ thống tuân thủ trạng thái đó**, không tạo thêm xử lý dữ liệu ngoài mục đích để đo lường minh bạch.

## 31. Ghi nhớ và nguồn tham khảo

- **Minh bạch phải xuất hiện trong hành trình**, không chỉ ở tài liệu pháp lý.
- **Đúng thời điểm và ngữ cảnh:** thông tin quan trọng tới trước hành động, đúng mức để hiểu và quyết định.
- **Không đồng nhất thông báo với consent:** các hoạt động có căn cứ khác vẫn cần minh bạch, và consent phải phù hợp pháp luật.
- **Đừng dùng thiết kế thao túng:** không tích sẵn lựa chọn cần hành động chủ động, không cản trở từ chối/rút hoặc gây áp lực.
- **Nói đúng điều hệ thống làm:** camera, SDK, AI, CRM, hàng đợi và trạng thái quyền phải khớp copy.
- **Accessibility và ngôn ngữ dễ hiểu là điều kiện thực chất**, không chỉ trang trí.
- **Tách bản rút gọn, chi tiết và trung tâm quản lý**, nhưng không đẩy thông tin quyết định sang lớp khuất.
- **Privacy by Design cần vòng lặp UX + policy + kỹ thuật + kiểm chứng**, có người chịu trách nhiệm và đánh giá lại khi thay đổi.

**Nguồn để nghiên cứu và đối chiếu khi áp dụng:**

1. [GDPR — Quy định (EU) 2016/679](https://eur-lex.europa.eu/eli/reg/2016/679/oj/eng/): Điều 5, 7, 12–14, 25 và các điều liên quan tới quyền chủ thể.
2. [EDPB Guidelines 03/2022 — Deceptive design patterns in social media platform interfaces, phiên bản cuối](https://www.edpb.europa.eu/system/files/2023-02/edpb_03-2022_guidelines_on_deceptive_design_patterns_in_social_media_platform_interfaces_v2_en_0.pdf): hướng dẫn về các mẫu thiết kế gây hiểu nhầm, sự minh bạch và tránh thao túng.
3. [Luật Bảo vệ dữ liệu cá nhân số 91/2025/QH15](https://vanban.chinhphu.vn/?docid=214590&pageid=27160): đặc biệt Điều 9 và các điều về quyền, điều kiện xử lý, minh bạch.
4. [Nghị định 356/2025/NĐ-CP](https://vanban.chinhphu.vn/?docid=216387&pageid=27160): văn bản hướng dẫn liên quan bảo vệ dữ liệu cá nhân tại Việt Nam.
5. [WCAG 2.2 — W3C Recommendation](https://www.w3.org/TR/WCAG22/): tham khảo tiêu chí accessibility cho nội dung web.

Đây là nội dung học tập và phương pháp thiết kế, **không phải kết luận pháp lý cho một sản phẩm cụ thể**. Khi triển khai cần đối chiếu luật có hiệu lực, mô hình vận hành, thực tế xử lý và kết quả đánh giá của tổ chức.

Câu hỏi cuối cùng dành cho mọi màn hình: **“Người dùng sẽ hiểu gì ngay trước khi bấm nút — và điều họ hiểu có đúng với dữ liệu chúng ta thực sự thu, dùng, gửi, giữ và cho phép họ kiểm soát không?”**
