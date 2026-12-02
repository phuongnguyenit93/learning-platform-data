# Privacy principles trong các bộ khung: hiểu, so sánh và áp dụng nhất quán

> **Chương:** Framework và tiêu chuẩn  
> **Học phần:** SECURITY_DATA_PROTECTION_PRIVACY — tìm hiểu bảo vệ quyền riêng tư trong toàn bộ vòng đời dữ liệu cá nhân, từ xác định mục đích, giảm thu thập đến thông báo minh bạch và quyền của chủ thể dữ liệu; áp dụng Privacy by Design, quản lý chia sẻ, lưu giữ, xóa dữ liệu và đánh giá tác động quyền riêng tư.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích các nguyên tắc quyền riêng tư thường gặp trong framework và tiêu chuẩn: **minh bạch, giới hạn mục đích, tối thiểu hóa dữ liệu, chất lượng dữ liệu, giới hạn lưu giữ, bảo mật, trách nhiệm giải trình và quyền của chủ thể dữ liệu**.
2. Phân biệt một bộ nguyên tắc, một khung quản trị rủi ro, một tiêu chuẩn hệ thống quản lý và một quy định pháp luật có tính bắt buộc.
3. Nhận diện điểm tương đồng và khác biệt giữa **OECD Privacy Guidelines, GDPR, NIST Privacy Framework, ISO/IEC 27701 và APEC Privacy Framework**.
4. Chuyển nguyên tắc thành yêu cầu sản phẩm, kiểm soát kỹ thuật, bằng chứng và tiêu chí kiểm thử có thể xác minh.
5. Sử dụng mapping giữa framework mà không mặc định một chứng nhận hoặc bảng đối chiếu đồng nghĩa tuân thủ mọi quy định.
6. Áp dụng các nguyên tắc xuyên suốt thu thập, sử dụng, chia sẻ, lưu giữ, xóa và đánh giá tác động quyền riêng tư.

## 2. Vì sao cần hiểu privacy principles?

Một tổ chức có thể áp dụng nhiều tài liệu cùng lúc: luật bảo vệ dữ liệu ở những thị trường hoạt động, tiêu chuẩn hệ thống quản lý, hướng dẫn của cơ quan quản lý, khung quản trị rủi ro và quy tắc ngành. Các tài liệu này thường dùng từ ngữ khác nhau nhưng hướng tới những câu hỏi chung:

- Tổ chức có **lý do rõ ràng** để thu thập và dùng dữ liệu cá nhân không?
- Người liên quan có được thông tin phù hợp và có thể thực hiện quyền theo quy định không?
- Dữ liệu có được giảm xuống mức cần thiết, chính xác và được bảo vệ không?
- Dữ liệu được chia sẻ, lưu giữ, xóa và chuyển qua biên giới như thế nào?
- Ai chịu trách nhiệm chứng minh hoạt động xử lý được quản trị phù hợp?
- Khi rủi ro thay đổi, tổ chức nhận biết, xử lý và đánh giá lại bằng cách nào?

Hiểu các nguyên tắc giúp đội sản phẩm, kỹ thuật, bảo mật, pháp chế, vận hành và kiểm toán sử dụng chung một ngôn ngữ. Nó cũng giúp phát hiện khoảng cách giữa **văn bản chính sách** và **hành vi hệ thống**.

### 2.1. Một nguyên tắc có thể xuất hiện dưới nhiều tên gọi

Ví dụ, ý tưởng “chỉ thu thập dữ liệu phù hợp và cần thiết” có thể được diễn đạt là *collection limitation*, *data minimisation* hoặc một yêu cầu kiểm soát cụ thể trong hệ thống quản lý. Từ ngữ không nhất thiết giống nhau, nhưng tổ chức cần chuyển nội dung thành câu hỏi vận hành:

> Với chức năng này, trường dữ liệu nào thực sự cần? Có thể loại bỏ, giảm độ chính xác hoặc xử lý ngay trên thiết bị không? Bằng chứng nào cho thấy hệ thống không gửi trường dư thừa?

Không nên chỉ tìm từ khóa trong chính sách rồi kết luận nguyên tắc đã được thực hiện.

## 3. Phân biệt nguyên tắc, framework, tiêu chuẩn và pháp luật

Các thuật ngữ thường được dùng lẫn nhau nhưng có vai trò khác nhau.

| Loại tài liệu | Vai trò điển hình | Ví dụ | Cách sử dụng |
|---|---|---|---|
| **Nguyên tắc/hướng dẫn nền tảng** | Định hướng cách xử lý dữ liệu và bảo vệ cá nhân | OECD Privacy Guidelines | Làm nền cho chính sách, luật và thiết kế kiểm soát |
| **Quy định pháp luật** | Đặt nghĩa vụ pháp lý trong phạm vi lãnh thổ, đối tượng và hoạt động áp dụng | GDPR | Xác định vai trò, cơ sở xử lý, quyền, nghĩa vụ và cơ chế thực thi |
| **Framework quản trị** | Cung cấp cấu trúc để nhận diện và quản trị rủi ro | NIST Privacy Framework | Tổ chức hoạt động quản trị, kiểm soát, đánh giá và cải tiến |
| **Tiêu chuẩn hệ thống quản lý** | Đưa ra yêu cầu hoặc hướng dẫn cho hệ thống quản lý có thể được đánh giá theo phạm vi tiêu chuẩn | ISO/IEC 27701 | Xây dựng, vận hành, duy trì và cải tiến hệ thống quản lý thông tin riêng tư |
| **Framework hợp tác/luồng dữ liệu khu vực** | Hỗ trợ cách tiếp cận và cơ chế phối hợp giữa các nền kinh tế | APEC Privacy Framework và CBPR | Hỗ trợ tương thích và quản trị luồng dữ liệu trong phạm vi cơ chế tham gia |
| **Hướng dẫn ngành/cơ quan quản lý** | Giải thích kỳ vọng hoặc cách áp dụng cho bối cảnh cụ thể | Hướng dẫn của cơ quan bảo vệ dữ liệu | Bổ sung cách hiểu và kiểm soát phù hợp từng thị trường |

**Không phải framework nào cũng là luật. Không phải tiêu chuẩn nào cũng là chứng nhận. Không phải chứng nhận nào cũng chứng minh tuân thủ mọi luật.** Luôn xác định tài liệu, phiên bản, phạm vi và cơ chế áp dụng trước khi dùng nó làm tiêu chí audit hoặc tuyên bố bên ngoài.

### 3.1. Năm nguồn tham chiếu trong bài

| Nguồn | Trọng tâm | Câu hỏi tổ chức có thể dùng |
|---|---|---|
| **OECD Privacy Guidelines** | Nguyên tắc công bằng, giới hạn thu thập/mục đích, chất lượng, bảo vệ, minh bạch và trách nhiệm | Hoạt động xử lý có phù hợp những nguyên tắc nền tảng không? |
| **GDPR** | Quyền và nghĩa vụ pháp lý cụ thể theo phạm vi áp dụng | Có căn cứ xử lý, minh bạch, quyền, bảo mật và trách nhiệm giải trình phù hợp không? |
| **NIST Privacy Framework** | Quản trị rủi ro quyền riêng tư theo vòng đời | Tổ chức xác định, quản trị, kiểm soát, truyền thông và bảo vệ rủi ro ra sao? |
| **ISO/IEC 27701** | Hệ thống quản lý thông tin riêng tư (PIMS) gắn với quản lý an toàn thông tin | Vai trò, chính sách, vận hành, kiểm soát và cải tiến được hệ thống hóa thế nào? |
| **APEC Privacy Framework** | Nguyên tắc bảo vệ quyền riêng tư và luồng dữ liệu trong khu vực APEC | Làm sao hỗ trợ bảo vệ nhất quán và luồng dữ liệu đáng tin cậy giữa các nền kinh tế? |

Các nguồn có thể bổ trợ nhau. Một tổ chức có thể dùng OECD để diễn đạt nguyên tắc, GDPR để xác định nghĩa vụ ở EU, NIST để tổ chức quản trị rủi ro, ISO/IEC 27701 để hệ thống hóa quy trình và APEC để xem xét bối cảnh luồng dữ liệu trong khu vực. **Không có thứ bậc duy nhất áp dụng cho mọi tổ chức**; thứ tự ưu tiên bắt đầu từ pháp luật bắt buộc và nghĩa vụ hợp đồng có liên quan.

## 4. Các nguyên tắc quyền riêng tư cốt lõi

Những nguyên tắc sau xuất hiện dưới cách diễn đạt khác nhau trong nhiều bộ khung. Chúng là nền tảng để kiểm tra một hoạt động xử lý từ đầu đến cuối.

| Nguyên tắc | Ý nghĩa thực hành | Câu hỏi kiểm soát |
|---|---|---|
| **Minh bạch và công bằng** | Cá nhân được thông tin rõ; xử lý phù hợp bối cảnh và không gây bất ngờ không hợp lý | Người dùng có hiểu dữ liệu được dùng và chia sẻ với ai không? |
| **Giới hạn mục đích** | Thu thập cho mục đích xác định; dùng tiếp phải có căn cứ và đánh giá tương thích theo yêu cầu áp dụng | Mục đích mới có được đánh giá trước khi dùng không? |
| **Giới hạn thu thập/tối thiểu hóa** | Chỉ lấy trường, độ chính xác, tần suất và phạm vi cần thiết | Có thể đạt mục đích với ít dữ liệu hơn không? |
| **Chất lượng và chính xác** | Dữ liệu phù hợp, cập nhật ở mức cần cho mục đích; có cơ chế sửa sai | Người dùng có thể sửa dữ liệu sai và dữ liệu cũ có được xử lý không? |
| **Giới hạn lưu giữ** | Không giữ dữ liệu định danh lâu hơn mức cần thiết hoặc thời hạn được phép | Hạn lưu và job xóa có thể kiểm chứng không? |
| **Bảo vệ và an toàn** | Ngăn truy cập, mất, thay đổi hoặc tiết lộ trái phép bằng biện pháp phù hợp | Quyền, mã hóa, giám sát và ứng cứu có hiệu lực không? |
| **Trách nhiệm giải trình** | Tổ chức có thể chứng minh cách quản trị và tuân thủ trách nhiệm áp dụng | Có owner, bằng chứng, quyết định và lịch đánh giá lại không? |
| **Tham gia và quyền của cá nhân** | Có cơ chế tiếp cận, sửa, xóa, phản đối hoặc quyền khác theo luật áp dụng | Quy trình quyền có thực sự đi qua hệ thống và nhà cung cấp không? |
| **Giới hạn sử dụng và chia sẻ** | Không tự mở rộng bên nhận, mục đích hoặc phạm vi truy cập | Vendor có nhận đúng trường và chỉ dùng trong phạm vi đã xác định không? |

### 4.1. Minh bạch không chỉ là một trang policy

Một trang chính sách dài có thể chứa đủ thông tin nhưng vẫn không giúp người dùng hiểu quyết định tại thời điểm sử dụng. Minh bạch còn phụ thuộc vào cách thông tin được trình bày:

- Thông báo đúng thời điểm và đúng ngữ cảnh.
- Ngôn ngữ phù hợp với nhóm người sử dụng.
- Nêu rõ các mục đích tách biệt, loại dữ liệu và nhóm bên nhận.
- Có đường dẫn dễ tìm đến thông tin chi tiết.
- Cập nhật khi mục đích hoặc hoạt động xử lý thay đổi.
- Giao diện và hành vi thực tế không mâu thuẫn với thông báo.

### 4.2. Giới hạn mục đích và căn cứ xử lý

Một tổ chức không nên lấy dữ liệu phục vụ giao hàng rồi tự động dùng cho quảng cáo cá nhân hóa chỉ vì dữ liệu đã có. Cần đánh giá căn cứ, tính tương thích của mục đích mới, yêu cầu thông tin/đồng ý nếu áp dụng, tác động và quyền của cá nhân. **Có dữ liệu không đồng nghĩa có quyền dùng dữ liệu cho mọi mục đích.**

### 4.3. Tối thiểu hóa là quyết định kỹ thuật

Tối thiểu hóa không chỉ là xóa trường khỏi form. Nó có thể cần:

- Chuyển vị trí chính xác thành khu vực khi đủ dùng.
- Chỉ chọn một ảnh hoặc liên hệ thay vì cấp quyền cho toàn bộ thư viện/danh bạ.
- Dùng kết quả xác minh thay vì lưu bản sao giấy tờ.
- Tính thống kê trên thiết bị hoặc dữ liệu tổng hợp.
- Giảm số người nội bộ và vendor có thể xem dữ liệu gốc.
- Hạn chế log, telemetry và bản sao tự động.

### 4.4. Trách nhiệm giải trình phải có bằng chứng

Một chính sách có câu “chúng tôi xóa dữ liệu khi không còn cần” chưa chứng minh xóa thực tế. Cần có danh mục dữ liệu, thời hạn, job, trạng thái nhà cung cấp, kiểm tra backup và kết quả kiểm thử. Tương tự, có ma trận phân quyền chưa chứng minh quyền hiệu lực trên API, database và kho file.

## 5. OECD Privacy Guidelines: nguyên tắc nền tảng

**OECD Guidelines on the Protection of Privacy and Transborder Flows of Personal Data** được thông qua lần đầu năm 1980 và sửa đổi năm 2013. Bộ hướng dẫn là một tham chiếu quốc tế quan trọng về các nguyên tắc bảo vệ quyền riêng tư và luồng dữ liệu xuyên biên giới. Đây là khuyến nghị/hướng dẫn chính sách, không tự động là một đạo luật trực tiếp áp dụng cho mọi tổ chức.

Tám nguyên tắc cốt lõi thường được nhắc tới:

| Nguyên tắc OECD | Diễn giải thực tế | Ví dụ |
|---|---|---|
| **Collection Limitation** | Giới hạn thu thập; thu thập bằng phương tiện hợp pháp và công bằng, khi thích hợp có nhận biết/sự đồng ý của chủ thể | Không thu toàn bộ danh bạ để người dùng chọn một liên hệ |
| **Data Quality** | Dữ liệu phù hợp mục đích, chính xác, đầy đủ và cập nhật ở mức cần | Cho người dùng sửa email nhận hóa đơn sai |
| **Purpose Specification** | Mục đích phải được nêu không muộn hơn lúc thu thập; sử dụng tiếp cần phù hợp mục đích đã xác định | Xác định riêng mục đích vận hành và tiếp thị |
| **Use Limitation** | Không tiết lộ/sử dụng ngoài mục đích đã xác định, trừ điều kiện cho phép | Không đưa dữ liệu hỗ trợ vào chiến dịch quảng cáo ngoài phạm vi |
| **Security Safeguards** | Bảo vệ bằng biện pháp hợp lý trước rủi ro như mất, truy cập, sửa đổi hoặc tiết lộ trái phép | Mã hóa, kiểm soát quyền, audit và ứng cứu |
| **Openness** | Có chính sách và thông tin minh bạch về thực hành dữ liệu | Công bố đầu mối và cách xử lý dữ liệu |
| **Individual Participation** | Cá nhân có thể biết dữ liệu có tồn tại, tiếp cận, phản đối hoặc yêu cầu sửa/xóa trong điều kiện tương ứng | Quy trình DSAR xác minh và phản hồi |
| **Accountability** | Bên kiểm soát chịu trách nhiệm tuân thủ các biện pháp theo hướng dẫn | Có owner, hồ sơ và kiểm chứng kiểm soát |

### 5.1. Điểm thực hành nổi bật

- **Collection Limitation và Purpose Specification** nên được chuyển thành cổng phê duyệt trước khi thêm trường dữ liệu hoặc mục đích mới.
- **Use Limitation** cần được thực thi cả ở API, job nền, phân tích và nhà cung cấp.
- **Individual Participation** cần có quy trình thật, không chỉ địa chỉ email tiếp nhận yêu cầu.
- **Accountability** cần cho thấy ai chịu trách nhiệm và bằng chứng nào chứng minh kiểm soát hoạt động.

### 5.2. OECD không phải checklist đủ cho mọi luật

Các nguyên tắc OECD có tính nền tảng, nhưng luật quốc gia/khu vực có thể quy định cụ thể hơn về căn cứ xử lý, quyền, thời hạn, chuyển dữ liệu xuyên biên giới, dữ liệu nhạy cảm, trẻ em và chế tài. Dùng OECD làm khung tư duy không thay thế việc xác định luật áp dụng.

## 6. GDPR: nguyên tắc pháp lý và nghĩa vụ cụ thể

**General Data Protection Regulation (EU) 2016/679** là quy định của Liên minh châu Âu, có phạm vi áp dụng được xác định trong điều khoản của nó. Không nên mặc định mọi tổ chức trên thế giới đều chịu GDPR, cũng không nên giả định tổ chức ngoài EU luôn nằm ngoài phạm vi; cần đánh giá hoạt động và điều kiện lãnh thổ cụ thể.

Điều 5 liệt kê các nguyên tắc xử lý dữ liệu cá nhân:

| Nguyên tắc Điều 5 | Ý nghĩa chính | Liên hệ vận hành |
|---|---|---|
| **Lawfulness, fairness and transparency** | Hợp pháp, công bằng và minh bạch | Xác định cơ sở xử lý và thông báo |
| **Purpose limitation** | Mục đích cụ thể, rõ ràng, hợp pháp; đánh giá xử lý tiếp theo | Purpose register, compatibility assessment |
| **Data minimisation** | Phù hợp, liên quan và giới hạn ở mức cần thiết | Data inventory, schema review |
| **Accuracy** | Chính xác và cập nhật khi cần | Cơ chế sửa, đồng bộ và xử lý dữ liệu sai |
| **Storage limitation** | Giữ dạng nhận diện không lâu hơn mức cần cho mục đích, trừ trường hợp được phép | Retention schedule, deletion job |
| **Integrity and confidentiality** | Bảo mật phù hợp, bao gồm chống xử lý trái phép/mất mát | IAM, encryption, monitoring, incident response |
| **Accountability** | Controller chịu trách nhiệm và có thể chứng minh tuân thủ | Records, DPIA, audit, owner |

### 6.1. Điều 5 gắn với các điều khác

Nguyên tắc không đứng riêng. Ví dụ:

- **Điều 6** quy định các căn cứ hợp pháp xử lý trong phạm vi GDPR.
- **Điều 12–14** liên quan thông tin và minh bạch.
- **Điều 15–22** quy định quyền của chủ thể và một số quyền liên quan quyết định tự động.
- **Điều 25** yêu cầu bảo vệ dữ liệu theo thiết kế và mặc định.
- **Điều 28** quy định nghĩa vụ liên quan bên xử lý dữ liệu.
- **Điều 32** liên quan an toàn xử lý.
- **Điều 35–36** liên quan DPIA và tham vấn trước trong điều kiện áp dụng.

Không dùng một mục trong Điều 5 để suy ra toàn bộ nghĩa vụ. Cần đọc các điều khoản liên quan và hướng dẫn có hiệu lực cho bối cảnh cụ thể.

### 6.2. Lawfulness khác với consent

GDPR quy định nhiều căn cứ xử lý, không chỉ consent. Một hệ thống thiết kế một toggle “Đồng ý mọi thứ” cho tất cả hoạt động có thể gây hiểu nhầm và không phản ánh căn cứ thực tế. Phải xác định mục đích, căn cứ cho từng hoạt động và điều kiện thực hiện quyền phù hợp.

### 6.3. Storage limitation không có nghĩa mọi dữ liệu có một số ngày giống nhau

Thời hạn lưu cần gắn với mục đích, yêu cầu pháp luật và bối cảnh. Tổ chức nên lập retention schedule theo nhóm dữ liệu và quy trình, có trigger xóa/ẩn danh hóa/hạn chế xử lý, owner và bằng chứng. Không áp một thời hạn như 30, 90 hoặc 365 ngày cho mọi trường dữ liệu mà không có cơ sở.

## 7. NIST Privacy Framework: quản trị rủi ro quyền riêng tư

**NIST Privacy Framework** là một khung tự nguyện hỗ trợ tổ chức xác định và quản trị rủi ro quyền riêng tư. Đây là framework, không phải luật và không mặc nhiên là chứng nhận tuân thủ. Cần ghi rõ phiên bản đang dùng: bản 1.0 (tháng 1/2020) là bản phát hành chính thức được NIST liệt kê; NIST đã công bố **bản dự thảo công khai ban đầu 1.1 (IPD) ngày 14/04/2025**, đóng góp ý kiến kết thúc ngày 13/06/2025, và trang dự án chính thức vẫn mô tả bản hoàn chỉnh là “coming soon” trong năm 2026 tại thời điểm biên soạn. Vì vậy, không trích dẫn IPD như một bản cuối đã ban hành.

Cấu trúc NIST Privacy Framework 1.0 gồm năm Functions:

| Function | Mục tiêu | Ví dụ hoạt động |
|---|---|---|
| **Identify-P** | Hiểu bối cảnh xử lý dữ liệu và rủi ro quyền riêng tư | Inventory dữ liệu, hệ thống, nhóm người, mục đích và luồng |
| **Govern-P** | Thiết lập chính sách, vai trò và chiến lược quản trị rủi ro | Owner, trách nhiệm, tiêu chí chấp nhận, đào tạo và giám sát |
| **Control-P** | Quản lý cách tổ chức xử lý dữ liệu | Thu thập, quyền cá nhân, chia sẻ, lưu giữ và xóa |
| **Communicate-P** | Truyền thông thông tin để cá nhân và các bên hiểu cách xử lý | Privacy notice, giải thích, thông báo sự cố và giao tiếp |
| **Protect-P** | Bảo vệ dữ liệu khỏi truy cập, sử dụng, tiết lộ hoặc sửa đổi không phù hợp | IAM, bảo mật dữ liệu, kiểm soát kỹ thuật và vận hành |

### 7.1. Điểm khác với checklist pháp lý

NIST Privacy Framework giúp tổ chức **tổ chức công việc quản trị và giảm rủi ro**, nhưng không tự quyết định căn cứ pháp lý của một hoạt động xử lý hoặc xác định người dùng có quyền gì theo luật địa phương. Cần ánh xạ Function và Category của framework tới nghĩa vụ cụ thể của thị trường.

### 7.2. Profile và Current/Target

Tổ chức có thể dùng Profile để mô tả trạng thái kiểm soát hiện tại (*Current Profile*) và trạng thái mục tiêu (*Target Profile*). Khoảng cách giữa hai trạng thái tạo thành backlog cải tiến. Ví dụ:

- Current: không có inventory đầy đủ các SDK nhận dữ liệu.
- Target: mỗi SDK có owner, mục đích, loại dữ liệu, bên nhận, retention và kết quả kiểm thử.
- Gap: thiếu inventory, hợp đồng, kiểm tra request và quy trình thay đổi vendor.

Profile không phải giấy chứng nhận. Nó là công cụ để mô tả ưu tiên và tiến độ quản trị.

## 8. ISO/IEC 27701: hệ thống quản lý thông tin riêng tư

**ISO/IEC 27701:2025 (ấn bản 2)** là tiêu chuẩn quy định yêu cầu và hướng dẫn để thiết lập, triển khai, duy trì và cải tiến liên tục một Privacy Information Management System (PIMS). Ấn bản này được ISO công bố ngày 14/10/2025 và có thể được sử dụng như một tiêu chuẩn hệ thống quản lý độc lập; tổ chức vẫn có thể tích hợp với ISO/IEC 27001 nếu phù hợp. **ISO/IEC 27701:2019 đã được rút/ thay thế trong vòng đời tiêu chuẩn**, vì vậy hồ sơ áp dụng và chuyển đổi phải ghi rõ phiên bản. Không mô tả ấn bản 2025 như một phần mở rộng bắt buộc của ISO/IEC 27001.

### 8.1. PIMS là một hệ thống quản lý

PIMS không chỉ là tài liệu chính sách quyền riêng tư. Theo ấn bản 2025, tổ chức có thể thiết lập PIMS độc lập hoặc tích hợp với hệ thống quản lý an toàn thông tin hiện có. PIMS liên kết:

- Bối cảnh tổ chức, phạm vi hệ thống và bên liên quan.
- Vai trò controller/processor hoặc vai trò tương đương theo luật và hợp đồng.
- Chính sách, mục tiêu, trách nhiệm và quy trình.
- Quản lý rủi ro quyền riêng tư.
- Kiểm soát dữ liệu, nhà cung cấp, quyền và thông tin.
- Đánh giá nội bộ, xem xét của lãnh đạo và cải tiến liên tục.
- Bằng chứng vận hành và hồ sơ thay đổi.

### 8.2. Controller và processor

Trong nhiều hoạt động, một tổ chức xác định mục đích và phương tiện xử lý; một tổ chức khác xử lý theo chỉ dẫn. Hệ thống quản lý cần nhận diện vai trò, nghĩa vụ hợp đồng, dữ liệu được xử lý, phạm vi chỉ dẫn, bên nhận tiếp theo và cách đáp ứng yêu cầu.

Không suy ra vai trò chỉ từ tên hợp đồng. Một nhà cung cấp có thể xử lý theo chỉ dẫn ở một hoạt động nhưng có vai trò khác đối với hoạt động riêng của họ; phải phân tích hoạt động cụ thể và luật áp dụng.

### 8.3. Chứng nhận ISO không chứng minh mọi xử lý đều hợp pháp

Nếu một tổ chức có chứng nhận hệ thống quản lý theo tiêu chuẩn, kết luận phù hợp chỉ nằm trong **phạm vi chứng nhận, phiên bản, địa điểm và phạm vi được đánh giá**. Điều đó không tự động chứng minh:

- Mọi hoạt động xử lý đều có cơ sở pháp lý.
- Không có vi phạm dữ liệu.
- Mọi quyền của chủ thể đã được đáp ứng đúng.
- Tất cả vendor và hệ thống ngoài phạm vi đều được kiểm soát.
- Mọi yêu cầu của GDPR hoặc pháp luật địa phương đều đã đáp ứng.

Cần xem phạm vi, statement of applicability hoặc tài liệu phạm vi tương đương, kết quả audit, điểm không phù hợp và kế hoạch khắc phục.

## 9. APEC Privacy Framework: hợp tác và luồng dữ liệu trong khu vực

**APEC Privacy Framework (2015)** hướng đến cách tiếp cận bảo vệ thông tin cá nhân nhất quán, hỗ trợ luồng thông tin xuyên biên giới trong khu vực châu Á - Thái Bình Dương. Khung này có các nguyên tắc và cách tiếp cận quản trị riêng; không nên coi nó giống hệt GDPR hoặc OECD.

Các nhóm nguyên tắc thường được đề cập gồm:

- **Preventing Harm:** chính sách và biện pháp bảo vệ cần xem xét nguy cơ gây hại cho cá nhân.
- **Notice:** cá nhân được thông báo về cách thông tin cá nhân được thu thập, sử dụng và tiết lộ.
- **Collection Limitation:** thu thập phù hợp và có liên quan, trong phạm vi cần thiết cho mục đích.
- **Uses of Personal Information:** sử dụng phù hợp với mục đích đã thông báo hoặc điều kiện được cho phép.
- **Choice:** cung cấp lựa chọn phù hợp cho cá nhân trong các trường hợp được quy định.
- **Integrity of Personal Information:** duy trì tính chính xác và đầy đủ ở mức cần cho mục đích.
- **Security Safeguards:** bảo vệ thông tin cá nhân trước truy cập, mất mát, sửa đổi và tiết lộ không phù hợp.
- **Access and Correction:** tạo điều kiện truy cập và chỉnh sửa theo cơ chế áp dụng.
- **Accountability:** tổ chức chịu trách nhiệm về việc tuân thủ các biện pháp bảo vệ và thực hành liên quan.

### 9.1. CBPR và luồng dữ liệu

APEC Cross-Border Privacy Rules (CBPR) là cơ chế chứng nhận và trách nhiệm giải trình tự nguyện được thiết kế cho các nền kinh tế tham gia, với phạm vi và điều kiện chương trình cụ thể. Cùng với sự phát triển của **Global CBPR System**, cần kiểm tra tổ chức, nền kinh tế và chương trình đang tham gia cơ chế nào tại thời điểm chuyển dữ liệu. Không nên diễn đạt APEC CBPR hoặc Global CBPR như một đạo luật thống nhất áp dụng cho tất cả thành viên APEC.

Khi tổ chức có luồng dữ liệu xuyên biên giới, cần kiểm tra:
- Nền kinh tế và tổ chức có tham gia cơ chế liên quan không.
- Phạm vi chứng nhận/đánh giá có bao gồm hoạt động và dữ liệu đang chuyển không.
- Quy định chuyển dữ liệu riêng của từng nước có còn yêu cầu điều kiện bổ sung không.
- Hợp đồng, vai trò, bên nhận tiếp theo, quyền và cơ chế khiếu nại có phù hợp không.

### 9.2. Khu vực không đồng nghĩa một luật chung

APEC là diễn đàn hợp tác kinh tế. Các nền kinh tế thành viên có thể có luật, cơ quan giám sát và cơ chế chuyển dữ liệu riêng. Dùng APEC Privacy Framework như tham chiếu khu vực không cho phép bỏ qua luật quốc gia có hiệu lực.

## 10. So sánh chéo các nguyên tắc

Bảng sau là **mapping định hướng**, không phải tuyên bố rằng các thuật ngữ hoặc yêu cầu có phạm vi pháp lý hoàn toàn đồng nhất.

| Chủ đề | OECD | GDPR | NIST Privacy Framework | ISO/IEC 27701 | APEC |
|---|---|---|---|---|---|
| **Mục đích** | Purpose Specification, Use Limitation | Purpose limitation | Identify-P, Control-P | Quản trị mục đích và hoạt động xử lý trong PIMS | Notice, Uses |
| **Giới hạn thu thập** | Collection Limitation | Data minimisation | Control-P | Kiểm soát thông tin riêng tư và quy trình | Collection Limitation |
| **Minh bạch** | Openness | Transparency | Communicate-P | Chính sách/thông tin và vận hành PIMS | Notice |
| **Chất lượng dữ liệu** | Data Quality | Accuracy | Control-P | Quản trị dữ liệu, quy trình và trách nhiệm | Integrity |
| **Lưu giữ/xóa** | Có thể liên hệ với giới hạn thu thập/sử dụng và trách nhiệm | Storage limitation, quyền xóa và các điều kiện liên quan | Control-P | Vòng đời và kiểm soát thông tin trong PIMS | Không tương ứng một-một với tên nguyên tắc GDPR |
| **Bảo mật** | Security Safeguards | Integrity and confidentiality; Điều 32 | Protect-P | Hệ thống quản lý và kiểm soát bảo mật/quyền riêng tư | Security Safeguards |
| **Quyền cá nhân** | Individual Participation | Quyền theo Điều 15–22 và các điều khác | Control-P, Communicate-P | Quy trình đáp ứng yêu cầu theo phạm vi | Access and Correction, Choice |
| **Trách nhiệm** | Accountability | Accountability | Govern-P | Quản trị PIMS, đánh giá và cải tiến | Accountability |
| **Đánh giá rủi ro** | Nguyên tắc quản trị nền | DPIA khi đáp ứng điều kiện | Risk-based framework | Quản lý rủi ro trong hệ thống quản lý | Preventing Harm và cơ chế liên quan |

### 10.1. Cách đọc bảng mapping

- Một ô có tên Function hoặc nhóm kiểm soát không có nghĩa tài liệu đó có **cùng yêu cầu pháp lý** với cột bên cạnh.
- Một nguyên tắc có thể trải qua nhiều phần của framework; không phải lúc nào cũng có một ô mapping duy nhất.
- Bảng chỉ giúp định hướng thảo luận và kiểm kê; khi audit phải truy tới yêu cầu, điều khoản hoặc tiêu chí chính xác của phiên bản được sử dụng.
- Không dùng bảng này thay cho crosswalk chính thức, ý kiến pháp chế hoặc đánh giá của chuyên gia tiêu chuẩn.

## 11. Chuyển nguyên tắc thành kiểm soát có thể xác minh

Nguyên tắc chỉ có giá trị vận hành khi được chuyển thành **yêu cầu, owner, bằng chứng và phép thử**.

| Nguyên tắc | Yêu cầu sản phẩm/kỹ thuật | Bằng chứng | Test gợi ý |
|---|---|---|---|
| Minh bạch | Thông báo theo ngữ cảnh, phiên bản hóa, liên kết tới nội dung chi tiết | Notice inventory, nội dung đã duyệt, log phiên bản | So sánh notice với request và data flow |
| Giới hạn mục đích | Mỗi hoạt động có purpose ID và owner | Purpose register, DPIA/PIA, hợp đồng | Kiểm tra API/job không sử dụng ngoài mục đích |
| Tối thiểu hóa | Schema chỉ chứa trường cần; output được giới hạn | Data dictionary, API contract | Kiểm tra payload, log, SDK và export |
| Chính xác | Quy trình sửa và đồng bộ dữ liệu | Audit chỉnh sửa, trạng thái đồng bộ | Sửa dữ liệu giả rồi kiểm tra các bản sao |
| Giới hạn lưu giữ | TTL/schedule và quy trình xóa | Retention register, job history | Kiểm tra xóa DB, index, file, vendor và backup |
| Bảo mật | Quyền tối thiểu, mã hóa, audit và ứng cứu | IAM snapshot, cấu hình, test report | Thử truy cập âm tính và kiểm tra sự cố giả lập |
| Quyền cá nhân | Workflow yêu cầu truy cập/sửa/xóa/phản đối theo áp dụng | DSAR case, timestamp, kết quả thực thi | Gửi yêu cầu bằng tài khoản thử và kiểm tra mọi đích |
| Trách nhiệm giải trình | Owner, review, quyết định và action tracking | RACI, risk register, audit findings | Lấy mẫu phát hiện và truy vết tới bằng chứng |

### 11.1. Ví dụ: nguyên tắc tối thiểu hóa trong API

Giả sử màn hình giao hàng chỉ cần tên người nhận, trạng thái đơn và khung thời gian giao. API không cần trả số định danh đầy đủ, ngày sinh, lịch sử vị trí và toàn bộ ghi chú thanh toán.

~~~json
{
  "order_ref": "ORD-TEST-001",
  "recipient_display": "Người nhận thử",
  "delivery_status": "in_transit",
  "delivery_window": "14:00-16:00"
}
~~~

Đây là payload giả minh họa. QA cần kiểm tra **response thực tế, network trace, cache, log và SDK**, không chỉ cấu trúc DTO trong tài liệu. Nếu API ẩn trường ở giao diện nhưng vẫn trả về tất cả dữ liệu nhạy cảm, kiểm soát chưa đạt.

### 11.2. Bằng chứng phải phù hợp với tuyên bố

| Tuyên bố | Bằng chứng chưa đủ | Bằng chứng mạnh hơn |
|---|---|---|
| “Chỉ thu dữ liệu cần thiết” | Chính sách nói sẽ tối thiểu hóa | Data inventory, schema, payload test và kiểm tra SDK |
| “Chúng tôi xóa sau 90 ngày” | Câu chữ trong chính sách retention | Cấu hình, job execution, kiểm tra các replica/index/vendor và ngoại lệ |
| “Chỉ nhân viên liên quan mới truy cập” | Sơ đồ role | Effective permissions, access review, test chéo tenant và audit |
| “Người dùng có thể rút lại” | Toggle đã đổi trạng thái | Backend, job, vendor và kiểm thử không phát sinh xử lý trái trạng thái |
| “Đã đánh giá rủi ro” | Biên bản họp | DPIA/PIA có phiên bản, kịch bản, bằng chứng, owner và quyết định |

## 12. Ví dụ thực hành: nền tảng học tập xử lý dữ liệu trẻ em

**Bối cảnh giả định:** Một nền tảng học tập có tài khoản học sinh, phụ huynh và giáo viên. Ứng dụng thu thông tin lớp, tiến độ học, thời lượng sử dụng và có tính năng gợi ý nội dung.

### 12.1. Áp dụng nguyên tắc

**Minh bạch:** thông báo riêng cho học sinh, phụ huynh và trường theo vai trò và mức hiểu phù hợp; giải thích dữ liệu nào được dùng để gợi ý.

**Mục đích:** dữ liệu điểm danh, tiến độ và analytics có mục tiêu riêng; không mặc định chuyển dữ liệu học tập sang quảng cáo.

**Tối thiểu hóa:** chỉ lưu số liệu tiến độ cần thiết; không thu vị trí chính xác nếu chức năng không cần.

**Chất lượng:** cho phép sửa thông tin lớp/quan hệ người đại diện theo quy trình xác minh; phân biệt kết quả học thực tế với suy luận từ thời lượng tương tác.

**Lưu giữ:** xác định thời hạn riêng cho hồ sơ học tập, event analytics, file bài nộp và log; có quy trình xóa khi hết mục đích theo luật và chính sách.

**Bảo mật:** quyền giáo viên giới hạn theo lớp được phân công; phụ huynh chỉ xem đúng hồ sơ có quan hệ hợp lệ; nhân viên hỗ trợ không mặc định có quyền export hàng loạt.

**Quyền cá nhân:** có quy trình truy cập, sửa và yêu cầu khác theo quy định; xử lý thẩm quyền của trẻ/người đại diện trong bối cảnh phù hợp.

**Trách nhiệm:** có owner, DPIA/PIA khi cần, review vendor và bằng chứng kiểm thử.

### 12.2. Mapping tới framework

| Vấn đề | OECD/GDPR | NIST | ISO/IEC 27701/APEC |
|---|---|---|---|
| Thu thập thời lượng học | Collection Limitation/Data minimisation | Identify-P và Control-P | Quy trình PIMS; Collection Limitation |
| Gợi ý nội dung | Purpose Specification/Use Limitation | Govern-P, Control-P | Chính sách và kiểm soát mục đích |
| Thông báo cho trẻ/phụ huynh | Openness/Transparency và Điều 12–14 khi áp dụng | Communicate-P | Quản lý notice và accountability |
| Quyền giáo viên/phụ huynh | Security Safeguards và trách nhiệm xử lý | Protect-P, Govern-P | Phân quyền và quản trị PIMS |
| Xóa dữ liệu hết hạn | Storage limitation và quyền xóa theo điều kiện | Control-P | Vòng đời thông tin và accountability |
| Vendor xử lý bài nộp | Use Limitation, nghĩa vụ processor theo GDPR nếu áp dụng | Govern-P, Control-P, Protect-P | Hợp đồng, kiểm soát processor và trách nhiệm |

Bảng chỉ là mapping thực hành. Trường, nền tảng và vendor cần đánh giá vai trò thực tế, luật về trẻ em tại thị trường, yêu cầu hợp đồng và phạm vi chứng nhận/đánh giá đang có.

## 13. Quản lý phiên bản và tính cập nhật của framework

Framework và tiêu chuẩn có thể được sửa đổi. Tổ chức cần quản lý **tên tài liệu, phiên bản/ấn bản, ngày hiệu lực hoặc xuất bản, phạm vi, owner và nguồn chính thức**.

### 13.1. Không ghi tên tiêu chuẩn mà thiếu phiên bản

Ví dụ “đã áp dụng ISO 27701” chưa đủ để reviewer biết tiêu chí nào đã được sử dụng. Hồ sơ nên nêu ấn bản, phạm vi PIMS, tiêu chuẩn nền, địa điểm và hoạt động xử lý liên quan. Khi tiêu chuẩn đổi phiên bản, đánh giá khoảng cách và kế hoạch chuyển đổi theo yêu cầu chứng nhận/tổ chức tiêu chuẩn hóa.

### 13.2. Phân biệt trạng thái chuẩn

- **Published:** tài liệu đã được công bố.
- **Draft:** dự thảo, có thể thay đổi.
- **Withdrawn/superseded:** tài liệu bị rút hoặc được thay thế theo cơ chế của tổ chức phát hành.
- **Adopted/implemented:** tổ chức đã quyết định áp dụng trong phạm vi nội bộ.
- **Certified/assessed:** có kết quả đánh giá/chứng nhận của bên có thẩm quyền theo một phạm vi cụ thể.

Không gọi một dự thảo là tiêu chuẩn hiện hành hoặc một framework nội bộ là chứng nhận độc lập.

### 13.3. Nguồn tham khảo chính thức

Khi tra cứu tài liệu, ưu tiên website của tổ chức ban hành: OECD, EUR-Lex, NIST, ISO và APEC. Các bài blog hoặc bảng so sánh của bên thứ ba có thể hỗ trợ học tập nhưng cần đối chiếu văn bản gốc trước khi dùng cho audit hoặc quyết định pháp lý.

## 14. Xây dựng privacy control framework của tổ chức

Tổ chức có thể tạo một cấu trúc kiểm soát nội bộ giúp nhiều nhóm làm việc nhất quán.

### 14.1. Các lớp cấu trúc gợi ý

1. **Principles:** nguyên tắc bảo vệ quyền riêng tư được tổ chức chấp nhận.
2. **Requirements:** yêu cầu kiểm soát có thể kiểm tra được.
3. **Policies/standards:** quy tắc về dữ liệu, quyền, retention, chia sẻ và bảo mật.
4. **Procedures:** cách triển khai và xử lý trong công việc.
5. **Evidence:** dữ liệu chứng minh kiểm soát thực sự hoạt động.
6. **Metrics:** mức bao phủ, hiệu lực, tồn đọng, sự cố và cải tiến.
7. **Governance:** owner, người phê duyệt, ngoại lệ, chuyển cấp và review.

### 14.2. Ví dụ mapping có owner

| Control ID | Nguyên tắc | Yêu cầu nội bộ | Owner | Bằng chứng |
|---|---|---|---|---|
| PRV-01 | Purpose limitation | Mọi mục đích có ID, owner và căn cứ xử lý được duyệt | Product/Data Owner | Purpose register |
| PRV-02 | Data minimisation | Trường mới phải nêu cần thiết và thời hạn | Engineering + Privacy | Schema review, API test |
| PRV-03 | Transparency | Notice cập nhật trước thay đổi xử lý cần thiết | Privacy/Legal | Notice version, approval |
| PRV-04 | Storage limitation | Có retention rule và test xóa theo từng đích | Data Owner | Job logs, deletion verification |
| PRV-05 | Security safeguards | Quyền dữ liệu nhạy cảm được rà soát theo rủi ro | IAM/Security | Access review |
| PRV-06 | Accountability | Rủi ro và hành động có owner, deadline, status | Privacy Program | Risk register, audit record |
| PRV-07 | Individual participation | Có workflow cho quyền cá nhân theo luật áp dụng | Privacy Operations | DSAR metrics, case evidence |

### 14.3. Dùng mapping để tránh hai cực đoan

- **Thiếu kiểm soát:** chỉ ghi “tuân thủ GDPR/NIST/ISO” nhưng không chỉ ra yêu cầu và bằng chứng.
- **Trùng lặp không cần thiết:** tạo ba quy trình giống nhau cho ba framework dù một kiểm soát có thể đáp ứng nhiều mục tiêu.

Một kiểm soát nội bộ có thể được map tới nhiều tiêu chí, nhưng vẫn phải duy trì **nguồn yêu cầu, phiên bản, phạm vi và bằng chứng** để reviewer biết chính xác phần nào được đáp ứng.

## 15. Đánh giá khoảng cách (gap assessment)

Gap assessment so sánh trạng thái hiện tại với yêu cầu hoặc mục tiêu đã chọn.

| Bước | Việc thực hiện | Đầu ra |
|---|---|---|
| **1. Xác định phạm vi** | Pháp nhân, thị trường, sản phẩm, hệ thống, loại dữ liệu | Scope statement |
| **2. Chọn nguồn yêu cầu** | Luật, framework, tiêu chuẩn, hợp đồng và chính sách | Requirements register |
| **3. Mapping** | Nối yêu cầu với control nội bộ | Crosswalk có version |
| **4. Kiểm tra thiết kế** | Control có giải quyết đúng rủi ro/yêu cầu không? | Design assessment |
| **5. Kiểm tra vận hành** | Có bằng chứng thực thi ổn định không? | Operating effectiveness |
| **6. Ghi gap** | Chưa có, thiết kế thiếu, không vận hành hoặc không đủ bằng chứng | Findings |
| **7. Ưu tiên** | Mức ảnh hưởng, nghĩa vụ, khả năng xảy ra và phụ thuộc | Remediation plan |
| **8. Xác minh khắc phục** | Thử lại và kiểm tra bằng chứng | Closure record |

### 15.1. Phân loại gap rõ ràng

- **Not designed:** chưa có kiểm soát.
- **Design gap:** kiểm soát có nhưng không bao phủ yêu cầu hoặc rủi ro.
- **Operating failure:** thiết kế hợp lý nhưng không thực hiện nhất quán.
- **Evidence gap:** có tuyên bố kiểm soát nhưng không thể chứng minh.
- **Out of scope:** được loại khỏi phạm vi với lý do và phê duyệt; không đồng nghĩa không có nghĩa vụ pháp lý.
- **Not applicable:** điều kiện không áp dụng đã được giải thích và lưu bằng chứng.

Không đánh dấu “compliant” chỉ vì tài liệu chính sách có câu mô tả tương tự; phải kiểm tra hiệu lực vận hành theo phạm vi.

## 16. Kiểm thử và audit privacy principles

Một chương trình audit nên kết hợp **phỏng vấn, xem tài liệu, lấy mẫu hồ sơ, cấu hình hệ thống, kiểm thử kỹ thuật và xác nhận chủ thể/bên liên quan**.

### 16.1. Ví dụ test theo nguyên tắc

| Nguyên tắc | Test | Bằng chứng PASS |
|---|---|---|
| Minh bạch | Chọn ngẫu nhiên tính năng và so notice với request thực tế | Notice đúng phiên bản, mục đích và bên nhận |
| Mục đích | Lấy mẫu event/job để xem có mục đích và owner không | Không có luồng ngoài mục đích chưa được đánh giá |
| Tối thiểu hóa | So schema và API payload với nhu cầu nghiệp vụ | Trường thừa bị loại hoặc có lý do rõ |
| Chất lượng | Gửi yêu cầu sửa dữ liệu giả | Bản gốc/bản sao được cập nhật theo phạm vi |
| Lưu giữ | Kiểm tra dữ liệu tới hạn | Job xóa, replica, file và vendor được xử lý có bằng chứng |
| Bảo mật | Thử tài khoản không đúng vai trò | Từ chối truy cập và có dấu vết audit tối thiểu |
| Quyền cá nhân | Thử yêu cầu truy cập/xóa bằng tài khoản test | Xác minh, phản hồi và dữ liệu đích được xử lý đúng |
| Trách nhiệm | Chọn một rủi ro trong risk register | Có owner, quyết định, action, deadline và kiểm chứng |

### 16.2. Phân biệt thiết kế và vận hành

- **Design effectiveness:** kiểm soát được thiết kế có khả năng đáp ứng yêu cầu nếu vận hành đúng.
- **Operating effectiveness:** kiểm soát đã thực sự hoạt động trong một khoảng thời gian và trong mẫu được kiểm tra.

Ví dụ, chính sách yêu cầu rà soát quyền hàng quý chứng minh ý định thiết kế. Bằng chứng hoàn thành review, quyết định giảm quyền, ticket và kiểm tra entitlement sau sửa mới cho thấy vận hành.

### 16.3. Lấy mẫu và giới hạn kết luận

Nếu kiểm tra 20 trên 10.000 bản ghi, không nên kết luận mọi bản ghi đều đúng chỉ vì mẫu không phát hiện lỗi. Phải ghi cách chọn mẫu, số lượng, phạm vi thời gian, loại hệ thống, giới hạn và mức tin cậy. Phát hiện một lỗi nghiêm trọng có thể yêu cầu mở rộng phạm vi.

## 17. Tình huống thực hành: nền tảng thương mại điện tử hoạt động đa thị trường

**Bối cảnh giả định:** Một nền tảng nhận đơn hàng ở nhiều quốc gia. Hệ thống xử lý tên, địa chỉ, số điện thoại, lịch sử mua hàng, vị trí gần đúng và sự kiện tương tác. Dữ liệu chuyển tới nhà cung cấp thanh toán, vận chuyển, phân tích và tiếp thị.

### 17.1. Nhận diện yêu cầu

Nhóm xác định:

- Luật bảo vệ dữ liệu áp dụng theo hoạt động/thị trường.
- Điều kiện thông báo, căn cứ xử lý và quyền cá nhân.
- Giới hạn chia sẻ, thời hạn lưu và chuyển dữ liệu.
- Yêu cầu hợp đồng với processor/vendor.
- Framework quản trị để ưu tiên rủi ro và đo khoảng cách.
- Tiêu chuẩn hệ thống quản lý nếu tổ chức chọn áp dụng/chứng nhận.

### 17.2. Thiết kế control

1. Mỗi mục đích có mã, owner và loại dữ liệu.
2. Dữ liệu cần cho giao hàng tách khỏi mục đích marketing.
3. API chỉ chuyển trường cần cho nhà vận chuyển; đối tác không nhận lịch sử mua hàng ngoài mục đích.
4. Analytics dùng event tối thiểu, hạn chế ID ổn định và không ghi dữ liệu thanh toán.
5. Retention schedule phân biệt hóa đơn, giao dịch, marketing, log và file hỗ trợ.
6. Quy trình quyền/xóa có manifest các hệ thống và vendor.
7. Access review bao phủ portal nội bộ, database, object store, API token và tài khoản vendor.
8. DPIA/PIA được đánh giá khi hoạt động có khả năng gây rủi ro cao theo điều kiện áp dụng.

### 17.3. Mapping và kiểm chứng

| Control nội bộ | OECD/GDPR | NIST | ISO/IEC 27701/APEC |
|---|---|---|---|
| Tách marketing khỏi giao hàng | Purpose/Use Limitation; Purpose limitation | Control-P | PIMS purpose governance; Uses |
| Giảm trường API vận chuyển | Collection Limitation; Data minimisation | Control-P | Kiểm soát dữ liệu và Collection Limitation |
| Hạn lưu file hỗ trợ | Storage limitation | Control-P | Quy trình vòng đời thông tin |
| Rà soát quyền vendor | Security Safeguards/Integrity & confidentiality | Protect-P/Govern-P | Quản trị bên xử lý và Security |
| Thông báo và quyền cá nhân | Openness/Individual Participation; Transparency và quyền liên quan | Communicate-P/Control-P | Notice, accountability, access/correction |
| Đánh giá và cải tiến | Accountability | Govern-P/Identify-P | PIMS audit, management review |

### 17.4. Quyết định không được suy diễn

Việc nền tảng có một chứng chỉ ISO hoặc dùng NIST Profile không tự động chứng minh được phép chuyển mọi dữ liệu qua mọi quốc gia. Cần đánh giá căn cứ xử lý, cơ chế chuyển dữ liệu, vai trò các bên, hợp đồng, quyền cá nhân và yêu cầu tại từng thị trường.

## 18. Những sai lầm thường gặp khi sử dụng framework

- **“GDPR và OECD giống nhau.”** Có nhiều điểm tương đồng nhưng GDPR là quy định pháp luật có điều khoản và nghĩa vụ cụ thể; OECD Guidelines là hướng dẫn nguyên tắc.
- **“NIST Privacy Framework là luật.”** Không; đây là framework tự nguyện hỗ trợ quản trị rủi ro, trừ khi được đưa vào nghĩa vụ/hợp đồng cụ thể.
- **“Có chứng nhận ISO là tuân thủ tất cả luật quyền riêng tư.”** Sai; chứng nhận có phạm vi và tiêu chí xác định.
- **“APEC tạo ra một luật dữ liệu chung cho mọi thành viên.”** Sai; các nền kinh tế giữ luật và cơ chế riêng.
- **“Một control map tới GDPR là tự động đáp ứng điều khoản.”** Sai; phải xem điều kiện, bằng chứng và phạm vi.
- **“Một thông báo là đủ cho mọi mục đích.”** Sai; cần minh bạch phù hợp từng hoạt động và thay đổi.
- **“Có consent là được thu thập mọi dữ liệu.”** Sai; vẫn cần mục đích, tính cần thiết, giới hạn, quyền và nghĩa vụ khác.
- **“Mã hóa là hoàn tất bảo vệ quyền riêng tư.”** Sai; không giải quyết mục đích, dữ liệu dư thừa, chia sẻ, lưu giữ và truy cập hợp lệ quá rộng.
- **“Chỉ cần audit tài liệu.”** Sai; cần kiểm tra data flow, quyền, API, SDK, job và hoạt động xóa thực tế.
- **“Một bảng mapping cũ dùng mãi.”** Sai; phải theo dõi phiên bản, thay đổi luật, tiêu chuẩn và kiến trúc.

## 19. Bài tập thực hành

### Bài tập A — Chọn loại nguồn phù hợp

Một nhóm sản phẩm muốn xây chương trình quản trị quyền riêng tư trên toàn doanh nghiệp.

**Yêu cầu:** Chỉ ra tài liệu nào có thể dùng làm nguyên tắc, framework quản trị, tiêu chuẩn hệ thống quản lý và nghĩa vụ pháp lý. Giải thích vì sao không thể thay thế lẫn nhau.

**Gợi ý:** OECD cung cấp nguyên tắc; NIST Privacy Framework hỗ trợ tổ chức quản trị rủi ro; ISO/IEC 27701 mô tả yêu cầu/hướng dẫn cho PIMS tùy ấn bản; GDPR là quy định pháp luật khi áp dụng; APEC cung cấp framework khu vực. Phải xác định scope và phiên bản.

### Bài tập B — Mục đích và tối thiểu hóa

Ứng dụng giao hàng gửi tên, số điện thoại, địa chỉ, toàn bộ lịch sử mua hàng và tọa độ chính xác cho nhà vận chuyển.

**Yêu cầu:** Áp dụng ít nhất ba nguyên tắc và nêu test xác minh.

**Gợi ý:** Mục đích/Use Limitation, Data Minimisation/Collection Limitation và Security Safeguards; so API payload với trường cần giao hàng, kiểm tra log và quyền vendor.

### Bài tập C — Chứng nhận và nghĩa vụ pháp lý

Một doanh nghiệp công bố có chứng nhận hệ thống quản lý quyền riêng tư và kết luận mọi hoạt động xử lý đều hợp pháp.

**Yêu cầu:** Giải thích vì sao kết luận đó vượt quá bằng chứng và cần kiểm tra thêm gì.

**Gợi ý:** Phạm vi/phiên bản/chứng nhận không bao trùm mọi hoạt động hoặc thị trường; đánh giá cơ sở xử lý, thông báo, quyền, chuyển dữ liệu và vendor theo luật áp dụng.

### Bài tập D — Framework và bằng chứng vận hành

Chính sách nội bộ quy định xóa dữ liệu sau khi hết mục đích; không có log job, không có xác minh replica/vendor.

**Yêu cầu:** Xếp loại gap và nêu đầu ra cải tiến.

**Gợi ý:** Có thể là evidence gap hoặc operating failure, tùy thực tế job; lập inventory, owner, retention schedule, test xóa và bằng chứng theo từng đích.

## 20. Checklist áp dụng privacy principles

- [ ] Đã xác định loại nguồn tham chiếu: luật, framework, tiêu chuẩn, hướng dẫn hay hợp đồng.
- [ ] Tài liệu có tên, phiên bản/ấn bản, phạm vi và nguồn chính thức.
- [ ] Mỗi hoạt động xử lý có mục đích, owner và căn cứ phù hợp.
- [ ] Thông báo rõ ràng, đúng thời điểm, phản ánh luồng dữ liệu thật.
- [ ] Trường dữ liệu, độ chính xác, tần suất và nhóm truy cập được giới hạn theo nhu cầu.
- [ ] Có quy trình chất lượng, cập nhật và sửa dữ liệu.
- [ ] Retention schedule và quy trình xóa bao phủ hệ thống, bản sao và bên thứ ba.
- [ ] Có kiểm soát quyền, mã hóa, giám sát và ứng cứu phù hợp rủi ro.
- [ ] Quyền của chủ thể được triển khai ở quy trình thực tế, không chỉ chính sách.
- [ ] Có inventory vendor, luồng chia sẻ, vai trò và điều kiện chuyển dữ liệu.
- [ ] NIST/ISO/APEC/OECD được dùng đúng vai trò, không thay thế luật bắt buộc.
- [ ] Mapping có liên kết tới yêu cầu chính xác và bằng chứng.
- [ ] Audit kiểm tra cả thiết kế lẫn hiệu lực vận hành.
- [ ] Gap có mức ưu tiên, owner, hạn chót và kiểm chứng đóng.
- [ ] Có cập nhật khi framework/luật/tiêu chuẩn hoặc hệ thống thay đổi.
- [ ] Tuyên bố bên ngoài không vượt quá phạm vi chứng cứ/chứng nhận.

## 21. Ghi nhớ

**Privacy principles là nền tảng chung để tổ chức thiết kế, vận hành và chứng minh cách bảo vệ dữ liệu cá nhân.** OECD cung cấp nguyên tắc nền tảng; GDPR đưa ra nghĩa vụ pháp lý cụ thể trong phạm vi áp dụng; NIST Privacy Framework giúp quản trị rủi ro; ISO/IEC 27701 hỗ trợ hệ thống hóa PIMS; APEC Privacy Framework hỗ trợ cách tiếp cận khu vực và luồng dữ liệu đáng tin cậy.

Điều quan trọng là biến nguyên tắc thành **mục đích rõ, dữ liệu tối thiểu, thông báo đúng, quyền có thể thực hiện, thời hạn lưu và xóa có kiểm chứng, chia sẻ được kiểm soát và trách nhiệm có owner**. Bảng mapping chỉ là điểm khởi đầu; kết luận audit phải truy tới phiên bản tài liệu, yêu cầu áp dụng và bằng chứng vận hành.

### Tài liệu tham khảo định hướng

- **OECD — Recommendation of the Council concerning Guidelines Governing the Protection of Privacy and Transborder Flows of Personal Data (OECD/LEGAL/0188):** thông qua năm 1980, sửa đổi năm 2013; trang công cụ pháp lý OECD ghi nhận trạng thái còn hiệu lực và tám nguyên tắc cơ bản. https://legalinstruments.oecd.org/en/instruments/OECD-LEGAL-0188
- **GDPR — Regulation (EU) 2016/679:** đặc biệt Điều 5 về nguyên tắc xử lý và các điều khoản liên quan tới quyền, controller/processor, bảo mật và DPIA. https://eur-lex.europa.eu/eli/reg/2016/679/oj
- **NIST Privacy Framework:** bản 1.0 và trang dự án cập nhật 1.1; phải phân biệt bản phát hành chính thức với Initial Public Draft. https://www.nist.gov/privacy-framework và https://www.nist.gov/privacy-framework/new-projects/privacy-framework-version-11
- **ISO/IEC 27701:2025, Edition 2:** tiêu chuẩn về hệ thống quản lý thông tin riêng tư (PIMS), công bố tháng 10/2025. https://www.iso.org/standard/27701
- **APEC Privacy Framework (2015):** văn bản chính thức do APEC công bố. https://www.apec.org/Publications/2017/08/APEC-Privacy-Framework-%282015%29
- **APEC Cross-Border Privacy Rules:** thông tin về cơ chế CBPR và phạm vi tham gia. https://www.apec.org/groups/committee-on-trade-and-investment/cross-border-privacy-rules

Các nguồn trên phục vụ học tập và định hướng. Phiên bản, tình trạng hiệu lực, phạm vi chứng nhận và nghĩa vụ pháp luật cần được kiểm tra trên nguồn chính thức tại thời điểm áp dụng. Bài học không thay thế tư vấn pháp lý hoặc đánh giá chứng nhận.
