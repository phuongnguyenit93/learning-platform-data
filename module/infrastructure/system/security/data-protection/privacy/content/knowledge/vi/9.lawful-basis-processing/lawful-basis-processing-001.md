# Khái niệm lawful basis

Một nền tảng học tập cần email để tạo tài khoản, thông tin thanh toán để xử lý đơn hàng, lịch đăng nhập để bảo vệ tài khoản và đôi khi muốn sử dụng dữ liệu tiến độ để gửi quảng cáo khóa học. Những thao tác này đều có thể liên quan đến cùng một người, nhưng **không thể tự động dùng một lời giải thích pháp lý duy nhất cho tất cả**. Trước khi thu thập hoặc sử dụng dữ liệu cá nhân, tổ chức cần xác định vì sao hoạt động đó được phép thực hiện theo **pháp luật áp dụng**.

Khái niệm thường được gọi bằng tiếng Anh là **lawful basis** (cơ sở hợp pháp/căn cứ cho việc xử lý dữ liệu cá nhân). Bài thuộc chương **Cơ sở xử lý** của module **SECURITY_DATA_PROTECTION_PRIVACY**, cung cấp nền tảng để xác định mục đích, giảm thu thập, thông báo minh bạch, thực hiện quyền của chủ thể dữ liệu và triển khai *Privacy by Design* trong toàn bộ vòng đời: thu thập, sử dụng, chia sẻ, lưu giữ, xóa và đánh giá tác động quyền riêng tư.

> **Điểm cần nhớ:** Lawful basis không phải “một nút đồng ý” và cũng không phải “đã mã hóa nên được phép xử lý”. Đó là **lý do pháp lý cụ thể** cho một **hoạt động xử lý với mục đích xác định**, phải được xem xét theo hệ thống pháp luật thực sự áp dụng. Có cơ sở xử lý không đồng nghĩa được thu mọi dữ liệu, dùng cho mọi mục đích hoặc giữ vô thời hạn.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích lawful basis và quan hệ của nó với **mục đích xử lý**, **căn cứ xử lý**, **tính cần thiết**, **minh bạch** và **trách nhiệm giải trình**.
2. Phân biệt **sự đồng ý (consent)** với các trường hợp xử lý được phép theo căn cứ hoặc ngoại lệ khác.
3. Nhận biết **sáu căn cứ của Điều 6(1) GDPR** như một khung tham chiếu, đồng thời tránh áp dụng máy móc khung này cho mọi quốc gia.
4. Nêu đặc điểm của pháp luật Việt Nam hiện hành về sự đồng ý và các **trường hợp không cần sự đồng ý**, không đồng nhất chúng với danh sách sáu căn cứ GDPR.
5. Ánh xạ từng hoạt động xử lý trong nền tảng học tập vào **mục đích, điều kiện pháp lý cần xem xét, dữ liệu tối thiểu, bên nhận và vòng đời**.
6. Xác định những tình huống cần đánh giá lại khi mục đích, bên nhận, loại dữ liệu hoặc lựa chọn của chủ thể thay đổi.
7. Đề xuất cơ chế sản phẩm, API và quản trị để biến kết luận về lawful basis thành kiểm soát thực tế và bằng chứng kiểm chứng.

## 2. Lawful basis là gì?

**Lawful basis** là một nền tảng hoặc điều kiện pháp lý được quy định trong khuôn khổ luật áp dụng, cho phép bên chịu trách nhiệm thực hiện một hoạt động xử lý dữ liệu cá nhân trong phạm vi cụ thể.

Ví dụ, tại hệ thống học tập có thể có các hoạt động:

- Thu địa chỉ email để quản lý đăng ký khóa học.
- Lưu bài kiểm tra và kết quả để chấm điểm hoặc cấp chứng nhận.
- Ghi log xác thực để phát hiện đăng nhập bất thường.
- Giữ chứng từ giao dịch theo nghĩa vụ liên quan.
- Gửi bản tin quảng bá khóa học mới.
- Chuyển dữ liệu cần thiết đến nhà cung cấp gửi email hoặc thanh toán.

Mỗi hoạt động cần được xem xét theo **pháp luật có hiệu lực**, loại thông tin, mục đích, vai trò của các bên và hoàn cảnh xử lý. Không nên ghi cho cả hệ thống một trường duy nhất `lawfulBasis: consent` rồi coi là đủ.

### 2.1. Một hoạt động xử lý cần nhiều loại câu trả lời khác nhau

| Câu hỏi | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Mục đích (purpose)** | Xử lý để đạt điều gì? | Gửi thông báo lịch học |
| **Căn cứ/điều kiện pháp lý (lawful basis)** | Quy định nào cho phép xử lý đó trong hoàn cảnh này? | Phải phân tích theo luật áp dụng, không suy ra chỉ từ việc người dùng có tài khoản |
| **Tính cần thiết (necessity)** | Có thật sự cần từng trường dữ liệu không? | Gửi email lịch học không nhất thiết cần lịch sử vị trí |
| **Minh bạch (transparency)** | Người dùng được biết gì trước và trong xử lý? | Loại dữ liệu, mục đích, bên nhận, thông tin liên hệ và quyền |
| **Quyền và lựa chọn** | Chủ thể có thể làm gì, với điều kiện/ngoại lệ nào? | Thay đổi lựa chọn tiếp thị; yêu cầu truy cập hoặc xóa khi phù hợp |
| **Bảo vệ dữ liệu** | Dữ liệu được giữ an toàn và giới hạn truy cập ra sao? | Phân quyền, mã hóa phù hợp, audit tối thiểu |
| **Giới hạn lưu giữ** | Khi nào phải ngừng hoặc xử lý dữ liệu còn lại? | Hết mục đích/hạn lưu hoặc khi yêu cầu hợp lệ có hiệu lực |

**Có căn cứ hợp lệ là điều kiện quan trọng nhưng không tự đủ để kết luận toàn bộ quá trình tuân thủ.** Một dịch vụ có lý do pháp lý cho việc gửi thông báo vẫn có thể vi phạm nguyên tắc tối thiểu hóa nếu gửi cả điểm thi và nội dung ticket cho nhà cung cấp email.

### 2.2. Lawful basis không phải tên khác của consent

Consent là **một cơ chế** trong nhiều khuôn khổ luật. Một số hoạt động có thể được xử lý trong trường hợp luật cho phép **không cần sự đồng ý**. Ngược lại, nếu một hoạt động cần sự đồng ý hợp lệ thì không thể thay bằng câu “dịch vụ hữu ích” hoặc một nút chấp nhận điều khoản mơ hồ.

Hai sai lầm đối lập đều nguy hiểm:

1. “Mọi hoạt động xử lý dữ liệu cá nhân bắt buộc phải xin consent trong mọi hoàn cảnh.”
2. “Nếu một hoạt động không cần consent, tổ chức có thể dùng dữ liệu tùy ý.”

Thực tế, cần phân tích **điều kiện cụ thể** của từng khuôn khổ pháp luật và vẫn phải tuân thủ các yêu cầu về mục đích, cần thiết, an toàn, quyền chủ thể, lưu giữ và trách nhiệm giải trình.

## 3. Xác định đúng khuôn khổ pháp luật trước khi chọn căn cứ

Câu hỏi đầu tiên không phải “Chọn một trong sáu căn cứ nào?”, mà là:

- Bên nào đang xử lý hoặc quyết định mục đích?
- Chủ thể dữ liệu là ai và liên quan đến khu vực pháp lý nào?
- Sản phẩm, dịch vụ, hoạt động, địa điểm và dòng dữ liệu nào thuộc phạm vi điều chỉnh?
- Có luật chuyên ngành, loại dữ liệu đặc biệt hoặc quy định riêng về trẻ em, y tế, tài chính, lao động, quảng cáo hay chuyển dữ liệu không?
- Có nhiều khuôn khổ cùng áp dụng cho các phần hoạt động không?

**Khung GDPR** của Liên minh châu Âu và **khung pháp luật Việt Nam** có thể cùng quan trọng với một dịch vụ quốc tế, nhưng không thể hoán đổi thuật ngữ hoặc danh mục căn cứ cho nhau.

### 3.1. Phân biệt hai cách trình bày thường gặp

| Nội dung | GDPR (khung tham chiếu EU) | Việt Nam (khung cần đối chiếu tại thời điểm áp dụng) |
| --- | --- | --- |
| Quy định trọng tâm về tính hợp pháp | Điều 6(1) liệt kê sáu căn cứ xử lý phổ biến | Luật Bảo vệ dữ liệu cá nhân số 91/2025/QH15 quy định về sự đồng ý và các trường hợp không cần sự đồng ý, cùng các quy định liên quan |
| Cách bắt đầu phân tích | Xem hoạt động thuộc căn cứ nào của Điều 6 và các điều kiện kèm theo | Xác định yêu cầu về sự đồng ý và xem có quy định cho phép xử lý không cần đồng ý hay cơ chế khác theo pháp luật liên quan |
| Chuyển sang mục đích mới | Xem xét quy định về xử lý tiếp theo, tính tương thích và điều kiện liên quan | Đánh giá mục đích và sự đồng ý/ngoại lệ phù hợp, cùng các nghĩa vụ theo luật có hiệu lực |
| Trẻ em/dữ liệu đặc biệt | Có yêu cầu bổ sung ngoài Điều 6 | Có yêu cầu bảo vệ riêng theo luật và văn bản hướng dẫn |
| Chứng cứ | Ghi nhận căn cứ, quyết định, điều kiện, bảo đảm và các thay đổi | Ghi nhận sự đồng ý hoặc chứng minh điều kiện xử lý không cần đồng ý, mục đích và nghĩa vụ tương ứng |

**Lưu ý thời điểm pháp lý:** Tại Việt Nam, Luật Bảo vệ dữ liệu cá nhân số **91/2025/QH15** và Nghị định **356/2025/NĐ-CP** có hiệu lực từ **01/01/2026** theo công bố chính thức. Nghị định 356 thay thế Nghị định 13/2023/NĐ-CP. Khi triển khai cần đối chiếu văn bản hiện hành và các quy định chuyên ngành, không chỉ dùng sơ đồ hoặc tài liệu huấn luyện cũ.

## 4. Sáu căn cứ lawful basis trong GDPR: khung tham chiếu quan trọng

Theo **Điều 6(1) GDPR**, một hoạt động xử lý thông thường cần có ít nhất một căn cứ phù hợp trong các nhóm sau:

| Căn cứ GDPR | Ý nghĩa cốt lõi | Ví dụ cần đánh giá | Sai lầm thường gặp |
| --- | --- | --- | --- |
| **Consent – sự đồng ý** (a) | Chủ thể tự nguyện đồng ý với việc xử lý cho mục đích cụ thể theo các điều kiện áp dụng | Một hoạt động tiếp thị dựa trên consent hợp lệ | Mặc định tích sẵn ô đồng ý hoặc gộp nhiều mục đích |
| **Contract – hợp đồng** (b) | Việc xử lý **cần thiết** để thực hiện hợp đồng với chủ thể hoặc bước trước hợp đồng theo yêu cầu của họ | Thông tin cần cho tài khoản/khóa học mà người học đặt mua | Gắn mọi hoạt động “cải tiến sản phẩm” thành cần thiết cho hợp đồng |
| **Legal obligation – nghĩa vụ pháp lý** (c) | Việc xử lý cần để đáp ứng một nghĩa vụ pháp lý áp dụng với controller | Giữ chứng từ giao dịch theo nghĩa vụ cụ thể | Nhầm nghĩa vụ từ hợp đồng với đối tác thành nghĩa vụ theo luật |
| **Vital interests – lợi ích sống còn** (d) | Việc xử lý cần để bảo vệ tính mạng/lợi ích sống còn của cá nhân | Tình huống khẩn cấp ảnh hưởng tính mạng | Dùng làm căn cứ cho tiện ích thường ngày |
| **Public task/official authority – nhiệm vụ công/quyền lực công** (e) | Việc xử lý cần cho nhiệm vụ vì lợi ích công hoặc thực hiện thẩm quyền công | Hoạt động của cơ quan có thẩm quyền với nền tảng pháp lý phù hợp | Doanh nghiệp tự gọi hoạt động của mình “phục vụ cộng đồng” |
| **Legitimate interests – lợi ích hợp pháp** (f) | Có lợi ích chính đáng và việc xử lý cần thiết, sau khi cân nhắc với quyền/lợi ích của chủ thể | Một số hoạt động chống lạm dụng/an ninh tùy hoàn cảnh | Cho rằng lợi ích kinh doanh tự động thắng quyền của người dùng |

**Không dùng bảng này như “sáu căn cứ của pháp luật Việt Nam”.** Đây là cách diễn giải khung GDPR; phải phân tích giới hạn từng căn cứ, điều kiện dữ liệu nhạy cảm, luật quốc gia liên quan và từng hoạt động thực tế.

### 4.1. Không được “chọn đại” một căn cứ để hợp thức hóa quyết định sẵn có

Ví dụ: nhóm tiếp thị muốn dùng điểm thi để gửi đề xuất bán hàng. Nếu việc xử lý chưa phù hợp, không nên đổi `basisId` từ `consent` thành `legitimate_interests` trong cấu hình rồi tiếp tục. Cần kiểm tra thật sự có đáp ứng điều kiện của căn cứ, mục đích có tương thích hay không, biện pháp bảo vệ và yêu cầu về minh bạch/quyền của người dùng.

Căn cứ phải được xác định một cách có trách nhiệm **trước khi** xử lý, có hồ sơ lý do, không phải chọn nhãn sau khi phát hiện vi phạm.

### 4.2. Căn cứ trong GDPR và dữ liệu thuộc nhóm đặc biệt

GDPR còn đặt ra các điều kiện riêng đối với **special categories of personal data** tại Điều 9, và quy tắc khác cho một số loại thông tin/hoàn cảnh. Có căn cứ tại Điều 6 **chưa tự đủ** để xử lý dữ liệu thuộc nhóm đặc biệt. Tùy hoạt động, có thể cần đáp ứng thêm điều kiện khác.

Với hồ sơ học tập, hãy xem xét các trường như thông tin sức khỏe, nhu cầu hỗ trợ đặc biệt, thông tin về trẻ em hoặc nội dung tự do có thể chứa dữ liệu rất nhạy cảm. Không mặc định “vì trường đó nằm trong form đăng ký khóa học nên có thể xử lý như email thông thường”.

## 5. Việt Nam: sự đồng ý và trường hợp không cần sự đồng ý

Trong khung pháp luật Việt Nam hiện hành, cần nghiên cứu **Luật Bảo vệ dữ liệu cá nhân 91/2025/QH15** và **Nghị định 356/2025/NĐ-CP**, cùng luật chuyên ngành liên quan.

### 5.1. Sự đồng ý không phải một câu xác nhận chung chung

Theo **Điều 9** Luật 91/2025/QH15, sự đồng ý có các yêu cầu về tính tự nguyện, nhận biết thông tin liên quan và thể hiện rõ ràng, cụ thể, có khả năng kiểm chứng. Luật nhấn mạnh sự đồng ý **theo từng mục đích** và không coi **im lặng/không phản hồi** là đồng ý.

Đối với thiết kế một nền tảng học tập, câu hỏi cần đặt ra là:

- Có những mục đích nào thực sự cần người dùng đồng ý?
- Người dùng có biết loại dữ liệu, mục đích, bên kiểm soát và quyền/nghĩa vụ liên quan theo yêu cầu áp dụng không?
- Những mục đích khác nhau có bị buộc đồng ý cùng lúc một cách không phù hợp không?
- Có chứng cứ về phiên bản nội dung, thời điểm, cách thể hiện và phạm vi đồng ý không?
- Khi người dùng rút hoặc thay đổi sự đồng ý, hệ thống nào phải cập nhật?

### 5.2. Không cần sự đồng ý khác với không cần điều kiện

**Điều 19** của Luật 91/2025/QH15 quy định các trường hợp xử lý dữ liệu cá nhân **không cần sự đồng ý của chủ thể**. Những nhóm được điều luật đề cập bao gồm, tùy điều kiện cụ thể:

- Tình huống cấp bách nhằm bảo vệ tính mạng, sức khỏe và một số quyền/lợi ích; bảo vệ những quyền/lợi ích theo điều kiện luật định.
- Một số tình huống khẩn cấp, an ninh và phòng chống hành vi vi phạm pháp luật.
- Hoạt động của cơ quan nhà nước, quản lý nhà nước theo quy định.
- Thực hiện thỏa thuận của chủ thể với các bên liên quan theo pháp luật.
- Trường hợp khác do pháp luật quy định.

Đây là **tóm lược để hiểu cấu trúc**, không thay thế toàn văn Điều 19. Khi viện dẫn một trường hợp không cần đồng ý, phải chỉ ra **đúng điểm/khoản và điều kiện thực tế**, người chịu trách nhiệm chứng minh, phạm vi dữ liệu, mục đích và các biện pháp giám sát/bảo vệ cần thiết.

**Đặc biệt:** Không được suy luận rằng “GDPR có legitimate interests nên tổ chức tại Việt Nam có thể tự động xử lý mọi hoạt động marketing bằng legitimate interests”. Pháp luật Việt Nam không dùng đơn giản danh sách sáu căn cứ GDPR để thay thế các điều kiện của mình.

### 5.3. Thu thập, rút sự đồng ý và lưu giữ

Luật 91/2025/QH15 có các quy định riêng về thu thập/đồng ý (Điều 11), thay đổi hoặc rút sự đồng ý và hạn chế xử lý (Điều 10), xóa/hủy/khử nhận dạng (Điều 14), chuyển giao và các trường hợp không cần đồng ý (Điều 19). Việc xử lý theo một quy định cho phép không đồng nghĩa được bỏ qua các nghĩa vụ khác.

Ví dụ, khi học viên rút sự đồng ý cho mục đích gửi quảng cáo, hệ thống phải đánh giá **đúng phạm vi yêu cầu và hiệu lực theo luật**, dừng các hoạt động cần dừng và kiểm tra dữ liệu đã chia sẻ. Có thể vẫn tồn tại thông tin phải lưu hoặc xử lý cho mục đích khác với điều kiện riêng, nhưng không được dùng phần giữ lại làm đường vòng để tiếp tục tiếp thị sai phạm vi.

## 6. Sáu căn cứ GDPR qua các tình huống cụ thể

### 6.1. Consent: khi việc đồng ý là căn cứ phù hợp

Consent không đơn thuần là có một checkbox. Trong GDPR, khi dùng consent cần đánh giá tính tự nguyện, cụ thể, được thông tin đầy đủ, rõ ràng và những điều kiện liên quan như khả năng rút đồng ý. Một số trường hợp quan hệ mất cân bằng có thể khiến việc dựa trên sự đồng ý trở nên khó bảo đảm tự nguyện.

Ví dụ: học viên đăng ký nhận bản tin giới thiệu khóa mới qua một lựa chọn riêng. Hệ thống cần ghi nhận chính xác **mục đích và phiên bản nội dung**, không đánh đồng với thông báo phục vụ khóa đang học.

**Không nên:**

- Tích sẵn lựa chọn cho một mục đích cần đồng ý có tính chủ động.
- Gộp quảng cáo với điều kiện không liên quan để bắt buộc tham gia.
- Dùng “người dùng không phản đối” như bằng chứng đồng ý.
- Xóa tùy chọn rút đồng ý hoặc ngầm tiếp tục gửi từ một hệ thống khác.

### 6.2. Contract: chỉ những gì cần thiết để thực hiện hợp đồng

Theo GDPR Điều 6(1)(b), “cần thiết cho hợp đồng” không có nghĩa bất kỳ tính năng nào được ghi trong điều khoản đều mặc nhiên cần mọi loại dữ liệu.

Câu hỏi đúng là: **Nếu không xử lý trường dữ liệu đó, có thực hiện được phần dịch vụ mà người dùng đã yêu cầu không?**

Ví dụ:

- Tài khoản cần thông tin đăng nhập hoặc phương thức xác thực phù hợp.
- Khóa học có đánh giá cần xử lý kết quả của người học để cung cấp tính năng đã cam kết.
- Nhưng theo dõi vị trí chính xác trong nhiều tháng để phân tích quảng cáo không tự động “cần thiết” chỉ vì học viên có hợp đồng học.

Nên đánh giá **giải pháp ít dữ liệu hơn**: mã định danh thay cho danh tính đầy đủ ở một số khâu, báo cáo tổng hợp thay cho hồ sơ cá nhân, dữ liệu sự kiện theo ngày thay cho dấu vết đến từng mili giây nếu mục đích không yêu cầu.

### 6.3. Legal obligation: nghĩa vụ theo luật, không phải ý muốn của doanh nghiệp

GDPR Điều 6(1)(c) liên quan việc xử lý cần để thực hiện **nghĩa vụ pháp lý** áp dụng với bên kiểm soát. Cần chỉ rõ nghĩa vụ từ quy định có liên quan; “hợp đồng với đối tác yêu cầu chúng tôi lưu vô hạn” không tự trở thành nghĩa vụ luật định.

Ví dụ: lưu một loại chứng từ theo yêu cầu pháp luật trong thời hạn quy định. Ngay cả khi có nghĩa vụ giữ chứng từ, không có nghĩa được giữ mọi hành vi truy cập học tập hoặc dùng chứng từ đó để quảng cáo.

### 6.4. Vital interests: lợi ích sống còn, không phải lợi ích thuận tiện

GDPR Điều 6(1)(d) liên quan tình huống cần bảo vệ lợi ích sống còn của chủ thể hoặc người khác. Nên dùng rất thận trọng, theo đúng hoàn cảnh và điều kiện.

Ví dụ minh họa: một tình huống khẩn cấp đòi hỏi chuyển thông tin cần thiết cho đội ứng cứu để bảo vệ tính mạng. Không hợp lý nếu lấy “lợi ích sống còn” làm căn cứ chung để gửi bản tin hoặc phân tích tăng tương tác.

### 6.5. Public task: gắn với nhiệm vụ công hoặc thẩm quyền được trao

Theo GDPR Điều 6(1)(e), cần xác định cơ sở nhiệm vụ công/thẩm quyền được quy định phù hợp. Một công ty giáo dục tư nhân có hoạt động hữu ích cho cộng đồng **không tự động** có căn cứ “public task” cho bất kỳ dữ liệu nào.

### 6.6. Legitimate interests: không phải giấy phép toàn năng

GDPR Điều 6(1)(f) yêu cầu xem xét **lợi ích, tính cần thiết và cân bằng với quyền/lợi ích của chủ thể**. Có thể hình dung bằng ba câu hỏi:

1. **Purpose test:** Lợi ích được theo đuổi cụ thể, hợp pháp và thực chất là gì?
2. **Necessity test:** Việc xử lý có cần thiết cho lợi ích đó không; có cách ít xâm phạm hơn không?
3. **Balancing test:** Lợi ích và quyền cơ bản của chủ thể, kỳ vọng hợp lý, tính nhạy cảm, tác động và biện pháp bảo vệ ảnh hưởng đến kết luận ra sao?

Các cơ quan công quyền khi thực hiện nhiệm vụ của mình có giới hạn riêng đối với việc dựa vào điểm (f) theo GDPR.

Trong hệ thống học tập, ví dụ một số hoạt động an ninh/chống lạm dụng có thể cần đánh giá theo khung này nếu GDPR áp dụng. Nhưng việc tự gọi `legitimateInterest = marketing` không hoàn thành đánh giá cân bằng; hoạt động tiếp thị còn có thể chịu những quy định khác về liên lạc điện tử, cookies hoặc quảng cáo.

## 7. Cách chọn cơ sở xử lý: một quy trình có thể giải trình

Không nên bắt đầu bằng việc chọn một nhãn dễ triển khai trong code. Hãy đi từ **mục đích và dữ liệu** đến **quy định và điều kiện thực tế**, rồi mới chuyển thành chính sách kỹ thuật.

```mermaid
flowchart TD
    A["Mô tả hoạt động và mục đích cụ thể"] --> B["Xác định chủ thể, loại dữ liệu và các bên"]
    B --> C["Xác định pháp luật áp dụng và quy định chuyên ngành"]
    C --> D["Liệt kê cơ sở/điều kiện có thể phù hợp"]
    D --> E["Kiểm tra điều kiện, tính cần thiết, lựa chọn ít dữ liệu hơn"]
    E --> F{"Đủ điều kiện và có bằng chứng?"}
    F -->|"Chưa"| G["Không triển khai hoặc điều chỉnh mục đích/thiết kế"]
    G --> B
    F -->|"Có"| H["Phê duyệt, ghi nhận cơ sở và phiên bản"]
    H --> I["Thông báo, quyền, phân quyền, retention, chia sẻ"]
    I --> J["Kiểm thử và đối soát runtime"]
    J --> K["Rà soát khi mục đích/dữ liệu/pháp luật thay đổi"]
```

### 7.1. Các câu hỏi tối thiểu

| Câu hỏi | Bằng chứng mong đợi |
| --- | --- |
| Hoạt động được mô tả đủ hẹp chưa? | Tên chức năng, mục đích, đầu vào, đầu ra và nhóm chủ thể |
| Luật nào điều chỉnh hoạt động này? | Kết luận về phạm vi áp dụng, quy định/chuyên ngành liên quan |
| Có dựa trên consent hay trường hợp pháp luật cho phép khác? | Phiên bản thông tin đồng ý hoặc điều khoản/căn cứ viện dẫn cụ thể |
| Những dữ liệu nào là thực sự cần? | Field allowlist và phương án giảm dữ liệu đã xem xét |
| Dữ liệu có nhạy cảm hoặc thuộc trẻ em không? | Đánh giá yêu cầu bổ sung |
| Người nhận/processor và mục đích riêng của họ là gì? | Sơ đồ luồng, danh mục bên nhận, thỏa thuận phù hợp |
| Người dùng có thể thực hiện quyền nào? | UX, quy trình tiếp nhận, xử lý yêu cầu và ngoại lệ |
| Khi điều kiện thay đổi sẽ xảy ra điều gì? | Quy tắc rút đồng ý, ngừng mục đích, chặn job, retention/xóa |
| Ai xác nhận kết luận? | Chủ hoạt động xử lý, người rà soát quyền riêng tư/pháp lý phù hợp |
| Làm sao chứng minh hệ thống thực thi đúng? | Test API/event, kết quả đối soát, audit tối thiểu và policy version |

### 7.2. Không dùng căn cứ như một nhãn toàn cục cho cả người dùng

Một học viên có thể:

- Đang tham gia khóa học;
- Đồng thời đã rút lựa chọn nhận quảng cáo;
- Có một chứng từ phải giữ theo nghĩa vụ;
- Có ticket hỗ trợ đang mở.

Hệ thống không nên đặt duy nhất `user.lawful_basis = "consent"`. Quyết định xử lý là quan hệ giữa **hoạt động + mục đích + dữ liệu + chủ thể + thời điểm + pháp luật + bên chịu trách nhiệm**.

## 8. Ví dụ ma trận cơ sở xử lý cho nền tảng học tập

Ma trận sau chỉ minh họa **các câu hỏi cần phân tích**, không tự kết luận một căn cứ pháp lý cụ thể luôn áp dụng.

| Hoạt động | Mục đích / dữ liệu | Gợi ý xem xét trong khung GDPR | Việc cần xác định thêm nếu ở Việt Nam |
| --- | --- | --- | --- |
| Tạo tài khoản khóa học | Thông tin đăng nhập, khóa đã mua | Có thể đánh giá tính cần thiết cho hợp đồng | Sự đồng ý hoặc trường hợp không cần đồng ý theo điều kiện luật áp dụng; thỏa thuận với chủ thể |
| Gửi email nhắc lịch | Email, lịch học | Xem mục đích vận hành dịch vụ, căn cứ thực sự phù hợp | Phạm vi mục đích, thông báo, bên gửi và điều kiện xử lý |
| Lưu điểm và bài làm | ID học viên, bài nộp, kết quả | Cần thiết cho dịch vụ đã cam kết có thể là yếu tố xem xét | Căn cứ, sự đồng ý/ngoại lệ, giới hạn lưu giữ và quyền chủ thể |
| Lưu chứng từ giao dịch | Thông tin giao dịch cần thiết | Xem nghĩa vụ pháp lý cụ thể | Kiểm tra yêu cầu luật chuyên ngành và thời hạn bắt buộc |
| Phân tích chống đăng nhập bất thường | Log xác thực ở mức cần thiết | Có thể cần xem nghĩa vụ/lợi ích hợp pháp tùy trường hợp | Điều kiện xử lý theo luật Việt Nam và yêu cầu an ninh liên quan |
| Gửi quảng cáo khóa mới | Email, lựa chọn nhận tin | Consent hoặc căn cứ phù hợp khác tùy luật và loại liên lạc | Điều kiện đồng ý/ngoại lệ và pháp luật quảng cáo, thông điệp điện tử |
| Chia sẻ tiến độ cho bên tài trợ | Điểm, tiến độ học viên | Xem ai quyết định mục đích, căn cứ, kỳ vọng và quyền | Căn cứ chia sẻ/chuyển giao, vai trò bên nhận và minh bạch |
| Xử lý tình huống cấp cứu | Thông tin tối thiểu liên quan ứng cứu | Có thể xem vital interests khi đủ điều kiện | Đánh giá chính xác trường hợp không cần đồng ý và tính cấp bách |

**Câu hỏi thực hành:** Nếu một học viên không muốn nhận quảng cáo nhưng vẫn muốn học, hệ thống có phân biệt được **thông báo vận hành cần thiết cho khóa học** với **email tiếp thị** không? Đó là ranh giới rất dễ bị nhầm nếu toàn bộ email được gửi qua một danh sách `all_users`.

## 9. Ghi nhận consent đúng mức, không biến nó thành “nút đồng ý vạn năng”

Một hệ thống quản lý lựa chọn nên biết **ai, đã được thông báo điều gì, cho mục đích nào, bằng hành động nào và ở phiên bản nào**.

Mẫu thông tin cần quản trị:

| Thông tin | Mục đích |
| --- | --- |
| Chủ thể hoặc định danh tham chiếu | Liên kết trạng thái với đúng người, giảm dữ liệu thừa |
| Mục đích xử lý | Phân biệt email vận hành, phân tích, quảng cáo, nghiên cứu... |
| Nội dung và phiên bản thông báo | Có thể kiểm tra người dùng đã được biết gì |
| Trạng thái và thời điểm | Biết đồng ý, thay đổi hoặc rút có hiệu lực khi nào |
| Nguồn/hành động thể hiện | Có bằng chứng về hành động cụ thể |
| Phạm vi bên nhận | Phân biệt nhà cung cấp và mục đích chia sẻ |
| Quy tắc áp dụng | Hệ thống nào phải dừng, xóa, hạn chế hoặc tiếp tục theo căn cứ khác |
| Thời hạn và quyền truy cập ledger | Không giữ bằng chứng vô hạn hoặc cho phép truy cập tùy ý |

Ví dụ hành trình người học đăng ký khóa:

1. Giao diện mô tả những thông tin cần cho việc học và các mục đích xử lý liên quan.
2. Nếu có mục đích quảng cáo cần sự đồng ý, đưa lựa chọn rõ ràng theo điều kiện áp dụng; không gộp vào thao tác bắt buộc không liên quan.
3. Lưu kết quả với mục đích/phiên bản chính sách tương ứng.
4. Khi gửi chiến dịch, hệ thống kiểm tra điều kiện có hiệu lực **tại thời điểm sử dụng**.
5. Khi có thay đổi hợp lệ, cập nhật các kênh, queue, processor và bản sao cần xử lý.

### 9.1. Rút đồng ý có thể ảnh hưởng nhiều hệ thống

Không đủ nếu frontend chỉ đổi nút từ “Đã bật” sang “Đã tắt”. Cần xét:

- Job email đã xếp hàng;
- Dịch vụ gửi tin bên thứ ba;
- CRM và dữ liệu danh sách được chia sẻ;
- Cookie/SDK theo dõi có liên quan;
- Kho phân tích hoặc tệp xuất chứa dữ liệu dùng cho mục đích đó;
- Quy trình trả lời yêu cầu và xử lý dữ liệu lưu lại.

Hiệu lực và phạm vi phải theo pháp luật áp dụng; không mặc định mọi rút đồng ý đều làm vô hiệu hồi tố tất cả xử lý trước đó. Đồng thời, việc giữ một số dữ liệu theo căn cứ riêng không cho phép tiếp tục sử dụng cho mục đích đã chấm dứt.

## 10. Cơ sở xử lý, giới hạn mục đích và thay đổi mục đích

**Một lawful basis được xem xét cho hoạt động A không tự động “di chuyển theo dữ liệu” sang hoạt động B**.

Ví dụ:

- Hoạt động A: xử lý điểm để cấp chứng chỉ.
- Hoạt động B: dùng điểm để chấm tiềm năng tuyển dụng.
- Hoạt động C: kết hợp điểm với hành vi truy cập để cá nhân hóa quảng cáo.

Dù cả ba cùng dùng bảng `learning_progress`, chúng có mục đích và ảnh hưởng khác nhau. Cần đánh giá việc dùng tiếp theo theo quy định có hiệu lực và điều kiện tương ứng.

### 10.1. Khi nào phải đánh giá lại?

- Thêm mục đích mới hoặc thay đổi mục đích đang khai báo.
- Tăng độ chi tiết hoặc thêm trường dữ liệu cá nhân.
- Kết hợp hai nguồn từng tách rời để suy luận thông tin mới.
- Chuyển dữ liệu cho bên nhận/đối tác mới hoặc thay vai trò của một bên.
- Đưa dữ liệu vào mô hình AI, tập huấn luyện hoặc dashboard quyết định cá nhân.
- Thay đổi sản phẩm hướng tới trẻ em hoặc dữ liệu thuộc nhóm nhạy cảm.
- Thay thời hạn lưu, vùng xử lý hoặc cơ chế xóa.
- Cơ sở pháp lý, điều kiện đồng ý, hợp đồng hoặc quy định thay đổi.

Với GDPR, Điều 6(4) có quy định về xem xét **tính tương thích của việc xử lý tiếp theo** trong những tình huống cụ thể. Đây không phải thủ tục chung cho mọi quốc gia. Khi bối cảnh khác đi, không suy ra “mục đích mới hợp pháp” chỉ vì có một liên hệ kinh doanh với mục đích cũ.

## 11. Lawful basis và quyền của chủ thể dữ liệu

Việc áp dụng quyền có thể phụ thuộc vào **khuôn khổ luật, căn cứ xử lý và ngoại lệ**. Ví dụ trong GDPR, các quyền liên quan đến phản đối hoặc xóa có phạm vi và điều kiện khác nhau tùy hoàn cảnh; quyền phản đối liên quan đặc biệt đến một số căn cứ. Luật Việt Nam cũng có quy định và ngoại lệ riêng về rút sự đồng ý, hạn chế, xóa, cung cấp thông tin.

| Tình huống | Câu hỏi cần đặt |
| --- | --- |
| Học viên xin xem dữ liệu | Có những kho nào; ai là bên chịu trách nhiệm; điều kiện/ngoại lệ nào áp dụng? |
| Học viên rút đồng ý quảng cáo | Những luồng nào dựa trên sự đồng ý đó và phải ngừng khi có hiệu lực? |
| Học viên muốn xóa tài khoản | Dữ liệu nào còn cần cho nghĩa vụ/thỏa thuận hợp lệ, phần nào cần xóa/hạn chế? |
| Học viên phản đối theo quyền áp dụng | Mục đích và căn cứ hiện tại có tạo nghĩa vụ xử lý yêu cầu nào? |
| Học viên yêu cầu sửa điểm | Ai kiểm chứng độ chính xác, có bảo đảm tính toàn vẹn hồ sơ không? |
| Học viên hỏi vì sao dữ liệu được chia sẻ | Có thể mô tả mục đích, bên nhận, điều kiện chia sẻ và thông báo đã cung cấp không? |

**Không tự động kết luận:** “Xử lý không dựa trên consent thì chủ thể không có quyền gì” hoặc “đã rút consent thì phải xóa mọi thứ ngay lập tức”. Hai kết luận này đều thiếu phân tích bối cảnh và nghĩa vụ tương ứng.

### 11.1. Quy trình tiếp nhận yêu cầu phải biết mục đích và căn cứ

Một luồng thực hành:

```mermaid
flowchart TD
    A["Tiếp nhận yêu cầu hợp lệ"] --> B["Xác minh danh tính/phạm vi"]
    B --> C["Tra từng hoạt động và mục đích xử lý"]
    C --> D["Đối chiếu căn cứ/điều kiện, luật và ngoại lệ"]
    D --> E["Xác định thao tác được yêu cầu với từng kho/bên nhận"]
    E --> F["Thực thi và đối soát"]
    F --> G["Phản hồi đúng phạm vi, lưu bằng chứng tối thiểu"]
```

Nếu cơ sở xử lý chỉ tồn tại trong một file tài liệu không liên kết được với dữ liệu và job thực tế, đội vận hành sẽ khó biết **đầu vào nào cần dừng khi điều kiện thay đổi**.

## 12. Lawful basis liên quan đến giảm thu thập và thời hạn lưu giữ ra sao?

Một căn cứ không cho phép “thu tối đa để phòng trường hợp cần”. Mỗi hoạt động nên có:

- Danh mục trường cần cho đúng mục đích.
- Độ chính xác cần thiết (ngày/tháng so với timestamp chi tiết).
- Tập người dùng và thời điểm được xử lý.
- Quy tắc truy cập, xuất, chia sẻ và bên nhận.
- Thời hạn/tiêu chí lưu giữ, mốc bắt đầu tính hạn.
- Hành động khi hết mục đích: ngừng thu, hạn chế, xóa, hủy hoặc ẩn danh hóa sau đánh giá.
- Cơ chế ngoại lệ lưu giữ có căn cứ với quyền truy cập giới hạn.

Ví dụ: báo cáo tiến độ theo tháng thường có thể dùng dữ liệu tổng hợp thay vì giữ toàn bộ lịch sử click ở cấp học viên. Nếu cần giữ bản ghi để cấp chứng chỉ, điều đó không tự động cho phép dùng chung dữ liệu để tiếp thị hoặc giữ mỗi sự kiện hành vi vô thời hạn.

### 12.1. Xóa, hủy và các ngoại lệ

Trong một tình huống có yêu cầu xóa phù hợp, hệ thống phải xác định hoạt động nào hết căn cứ/mục đích và hoạt động nào có cơ sở tiếp tục giữ một phần dữ liệu. Bên kiểm soát cần điều phối tới kho chính, cache, analytics, log, backup và bên xử lý theo chính sách và nghĩa vụ áp dụng.

**Bằng chứng căn cứ xử lý cũng có thể là dữ liệu cá nhân.** Việc lưu consent ledger, lịch sử xử lý yêu cầu hoặc hồ sơ chứng minh trường hợp không cần đồng ý phải có mục đích, quyền truy cập, mức tối thiểu và thời hạn tương ứng.

## 13. Chia sẻ dữ liệu và các bên liên quan

Một hoạt động xử lý có thể có nhiều bên:

- Bên kiểm soát quyết định mục đích và phương thức quan trọng.
- Bên xử lý thực hiện theo phạm vi/chỉ dẫn.
- Hai hoặc nhiều bên có thể cùng quyết định một phần hoạt động.
- Bên nhận độc lập có thể có mục đích và điều kiện pháp lý riêng.

Khi gửi email học viên đến nhà cung cấp thông báo, không đủ để nói “nhà cung cấp đã ký NDA”. Cần xác định:

1. Có mục đích gửi thông báo thực sự được phép không?
2. Nhà cung cấp cần những trường dữ liệu nào?
3. Vai trò các bên, địa điểm xử lý và giới hạn sử dụng ra sao?
4. Nhà cung cấp hoặc subprocessor có được dùng dữ liệu cho mục đích riêng không?
5. Có cơ chế quản lý yêu cầu quyền chủ thể, lưu giữ và xóa phù hợp không?
6. Nếu bên nhận thay đổi mục đích, ai phát hiện và phê duyệt trước khi tiếp tục?

Có cơ sở xử lý **ở phía bên gửi** không tự động hợp thức hóa tất cả mục đích độc lập của **bên nhận**. Cần phân biệt căn cứ, nghĩa vụ và vai trò theo từng hoạt động.

## 14. Privacy by Design: từ cơ sở pháp lý thành thiết kế hệ thống

Một sản phẩm bảo vệ quyền riêng tư tốt không để kiến trúc sư hoặc lập trình viên tự “đoán” căn cứ ở đoạn mã cuối cùng. Quyết định nghiệp vụ/pháp lý phải có khả năng truy vết tới schema, UI, API và job vận hành.

```mermaid
flowchart LR
    B["Đánh giá hoạt động, mục đích, luật áp dụng"] --> P["Purpose & lawful-condition registry"]
    P --> UI["UI: thông báo và lựa chọn"]
    P --> AUTH["API: phân quyền và tối thiểu hóa"]
    P --> EVT["Event/ETL: field allowlist và mục đích"]
    P --> V["Vendor: bên nhận đã duyệt"]
    P --> RET["Lưu giữ, quyền chủ thể, xóa"]
    AUTH --> A["Bằng chứng kiểm thử và audit"]
    EVT --> A
    UI --> A
    V --> A
    RET --> A
```

### 14.1. Registry phải chứa ngữ cảnh thay vì một nhãn cố định

Ví dụ khai báo **mang tính minh họa**, không tự chứng minh hợp pháp:

```yaml
activityId: NOTIFY-COURSE-001
jurisdiction: REVIEW_REQUIRED
purpose: course_schedule_notification
controllerRole: learning_service_owner
dataSubjectGroup: enrolled_learners
fields:
  - email
  - courseId
recipients:
  - approved_notification_processor
legalAssessment:
  decision: reviewed_for_specific_scope
  legalReference: LEGAL_REVIEW_REFERENCE
  reviewOwner: privacy_and_legal
  reviewVersion: v1
  reviewDate: "YYYY-MM-DD"
consentRequiredForThisActivity: DETERMINED_BY_LEGAL_REVIEW
retentionRuleId: RET-NOTIFY-001
rightsWorkflowId: RIGHTS-LEARNING-001
changeTriggers:
  - purpose_change
  - new_data_field
  - recipient_change
  - jurisdiction_change
```

Các placeholder không nên được đưa vào production dưới trạng thái “approved”. Một giải pháp thật cần mô hình hóa nhiều khu vực pháp lý, điều kiện hiệu lực, versioning, nguồn quyết định đáng tin, mức bảo vệ dữ liệu và quyền xử lý riêng theo hoạt động.

### 14.2. Ví dụ TypeScript: kiểm soát theo mục đích và trạng thái phê duyệt

Hàm dưới đây minh họa một **cổng kỹ thuật** ngăn sử dụng dữ liệu khi hoạt động chưa có chính sách được phê duyệt cho mục đích và phạm vi đã nêu. Nó **không phải hệ thống xác định tính hợp pháp của căn cứ**.

```ts
type Purpose = "course_notification" | "marketing" | "learning_analytics";
type DataField = "email" | "courseId" | "studentId" | "completion";

type ApprovedScope = {
  activityId: string;
  purpose: Purpose;
  allowedFields: readonly DataField[];
  allowedRecipients: readonly string[];
  reviewStatus: "approved" | "pending" | "suspended";
  policyVersion: string;
};

type ProcessingRequest = {
  activityId: string;
  purpose: Purpose;
  requestedFields: readonly DataField[];
  recipient: string;
};

function assertApprovedScope(
  request: ProcessingRequest,
  scopes: readonly ApprovedScope[],
): void {
  const scope = scopes.find(
    (item) =>
      item.activityId === request.activityId &&
      item.purpose === request.purpose &&
      item.reviewStatus === "approved",
  );

  if (!scope) {
    throw new Error("Processing scope not approved");
  }

  const allowed = new Set(scope.allowedFields);
  if (!request.requestedFields.every((field) => allowed.has(field))) {
    throw new Error("Data field outside approved purpose");
  }

  if (!scope.allowedRecipients.includes(request.recipient)) {
    throw new Error("Recipient outside approved scope");
  }
}
```

**Giới hạn quan trọng:** Đoạn mã chỉ kiểm tra việc **phạm vi kỹ thuật** có khớp quyết định đã lưu. Trong thực tế phải có xác thực/ủy quyền của người gọi, người học/tenant, quy tắc thời điểm, điều kiện consent hoặc ngoại lệ phù hợp, đối chiếu pháp luật, bảo vệ sửa đổi policy, query thực tế, kiểm soát dữ liệu dẫn xuất và xử lý đồng thời. Không chấp nhận `reviewStatus: "approved"` từ client; chỉ hệ thống quản trị đáng tin mới có thể phê duyệt.

### 14.3. Vì sao phân quyền và mã hóa chưa đủ?

- Người quản trị có thể có quyền đọc bảng nhưng không có mục đích hợp lệ để dùng nó cho quảng cáo.
- Dữ liệu mã hóa vẫn là dữ liệu cá nhân nếu có thể giải mã và liên kết với người.
- Một mã định danh giả danh vẫn có thể nối lịch sử hoạt động.
- Chuyển dữ liệu qua TLS đến bên nhận chưa được duyệt vẫn có thể sai mục đích.
- Xóa email khỏi payload không làm một mô hình suy luận về từng người tự động trở thành vô danh.

Bảo vệ an toàn dữ liệu hỗ trợ việc xử lý hợp lệ, **không thay thế căn cứ xử lý**.

## 15. Kiểm thử quyền riêng tư dựa trên lawful basis

Một thiết kế chỉ có hồ sơ pháp lý mà không có kiểm thử vẫn có thể lệch khỏi thực tế khi hệ thống thay đổi.

| ID | Tình huống kiểm thử | Kết quả mong đợi |
| --- | --- | --- |
| LAW-01 | Chức năng mới xử lý dữ liệu trước khi có quyết định về mục đích/căn cứ | Không được đưa vào hoạt động hoặc bị chặn theo quy trình |
| LAW-02 | Job vận hành đúng mục đích đã duyệt và chỉ dùng trường cần thiết | Được phép trong scope, không gửi dữ liệu thừa |
| LAW-03 | Client tự đổi `purpose` thành `marketing` để đọc email học viên | Backend không coi tham số tự khai là sự phê duyệt |
| LAW-04 | Thêm bên nhận email mới nhưng registry/hợp đồng chưa được rà soát | Chặn hoặc yêu cầu review trước khi triển khai |
| LAW-05 | Tính năng analytics lấy `SELECT *` từ bảng tài khoản | Schema/contract test phát hiện trường thừa |
| LAW-06 | Một mục đích dựa trên consent nhưng người dùng đã rút hợp lệ | Job mới và queue liên quan không xử lý ngoài hiệu lực cho phép |
| LAW-07 | Hệ thống dùng cùng email cho hai mục đích nhưng chỉ một được phép | Chỉ dừng luồng thuộc phạm vi cần dừng; không phá dữ liệu của mục đích còn hợp lệ |
| LAW-08 | Thời hạn lưu của hoạt động đã kết thúc nhưng job không chạy | Cảnh báo; khắc phục và đối soát kết quả xóa/hạn chế |
| LAW-09 | Học viên yêu cầu xóa hồ sơ nhưng chứng từ có ngoại lệ lưu giữ hợp lệ | Chỉ giữ phần có căn cứ, quyền truy cập hạn chế, phản hồi đúng phạm vi |
| LAW-10 | Người dùng có tuổi/loại dữ liệu cần bảo vệ bổ sung | Áp dụng kiểm tra điều kiện riêng, không chỉ một rule chung |
| LAW-11 | Đối tác nhận dữ liệu cho dịch vụ nhưng tự dùng để quảng cáo | Phát hiện/điều tra sai phạm vi; xử lý theo vai trò và điều kiện áp dụng |
| LAW-12 | Pháp luật/điều kiện xử lý thay đổi nhưng policy không cập nhật | Trigger rà soát; chặn dùng quy tắc cũ khi không còn phù hợp |
| LAW-13 | Log audit lưu toàn bộ consent payload và dữ liệu nhạy cảm | Kiểm tra phát hiện việc lưu thừa, giới hạn log |
| LAW-14 | Mục đích đã duyệt nhưng API cho phép export bản ghi cá nhân ngoài nhu cầu | Test từ chối export hoặc chỉ trả đầu ra tối thiểu |
| LAW-15 | Một sự kiện cũ được replay sau khi mục đích đã chấm dứt | Không tái tạo xử lý ngoài phạm vi, có đối soát |
| LAW-16 | Dữ liệu của tenant A bị xử lý qua nhiệm vụ của tenant B | Bị từ chối; không dùng chung căn cứ/định danh bất hợp lý |

**Pass trong test không tự chứng minh việc xử lý hợp pháp.** Test chứng minh hệ thống thực thi một tập điều kiện được định nghĩa; cần xác nhận điều kiện đó đã được quyết định đúng theo luật.

## 16. Case study: một học viên, bốn mục đích

### 16.1. Bối cảnh

Học viên Minh đăng ký khóa học trực tuyến có bài kiểm tra và thanh toán. Nền tảng muốn:

1. Vận hành tài khoản và khóa học.
2. Gửi xác nhận thanh toán và lưu chứng từ cần thiết.
3. Lưu log xác thực để chống truy cập trái phép.
4. Dùng lịch sử học và điểm bài thi để gửi quảng cáo khóa nâng cao.

**Không nên bắt đầu bằng cách dùng chung một checkbox “Tôi đồng ý với mọi điều khoản” cho cả bốn hoạt động.**

### 16.2. Phân tích

| Hoạt động | Câu hỏi lawful basis/điều kiện | Quyền riêng tư cần thiết |
| --- | --- | --- |
| Quản lý tài khoản/khóa học | Những dữ liệu nào thực sự cần cho dịch vụ; điều kiện xử lý nào áp dụng tại khu vực liên quan? | Tối thiểu dữ liệu, quyền lớp/tenant, thông báo, hạn lưu |
| Giao dịch/chứng từ | Có yêu cầu pháp luật chuyên ngành nào về lưu giữ và truy xuất? | Chỉ lưu chứng từ cần, hạn giữ và giới hạn truy cập |
| An ninh tài khoản | Cần log nào để bảo vệ hệ thống; điều kiện xử lý theo luật nào? | Thu log có giới hạn, không biến thành giám sát đời sống |
| Quảng cáo dựa trên điểm/lịch học | Mục đích mới có được phép, minh bạch và đáp ứng điều kiện riêng không? | Không tự liên kết dữ liệu, xem xét consent/điều kiện liên quan, giảm dữ liệu hoặc không triển khai |

### 16.3. Đề xuất quyết định thiết kế

- Lập **bốn hoạt động xử lý**, mỗi hoạt động có ID và bản ghi đánh giá riêng.
- Tách kênh **thông báo dịch vụ** khỏi **tiếp thị**, không dùng danh sách gửi chung không có phân biệt mục đích.
- Dùng dữ liệu tối thiểu cho an ninh, có retention rõ và quyền truy cập riêng.
- Với quảng cáo dựa trên kết quả học tập, đánh giá trước việc dùng dữ liệu cho mục đích mới; nếu không đáp ứng điều kiện cần thiết, **không triển khai** chỉ vì nguồn dữ liệu đã có sẵn.
- Thiết kế cơ chế quyền của chủ thể để thay đổi lựa chọn, truy cập hoặc yêu cầu xóa không tác động sai các mục đích khác.
- Kiểm tra bên nhận, subprocessor, dữ liệu dẫn xuất và bản sao; cập nhật khi thay đổi sản phẩm.

### 16.4. Tiêu chí chấp nhận

- [ ] Bốn hoạt động có mục đích và điều kiện xử lý được rà soát riêng.
- [ ] Không có trường nào được thu chỉ vì “có thể hữu ích sau này”.
- [ ] Chức năng học tập vẫn hoạt động trong phạm vi hợp lệ dù học viên không tham gia một mục đích tiếp thị độc lập.
- [ ] API, event, ETL, export và bên gửi thông báo dùng dữ liệu đúng scope.
- [ ] Thay đổi lựa chọn có hiệu lực trên queue và bên nhận liên quan.
- [ ] Chứng từ và log an ninh có hạn lưu, phân quyền và điều kiện riêng.
- [ ] Có bằng chứng về quyết định, thông báo, kiểm thử và rà soát trước khi mục đích thay đổi.

## 17. Đánh giá tác động quyền riêng tư và trách nhiệm giải trình

Một hoạt động có lawful basis phù hợp vẫn có thể gây rủi ro cao nếu:

- Kết hợp nhiều nguồn để lập hồ sơ nhạy cảm;
- Xử lý dữ liệu trẻ em hoặc nhóm dễ bị tổn thương;
- Sử dụng dữ liệu sức khỏe hoặc thông tin nhạy cảm trong câu trả lời mở;
- Chia sẻ với nhiều bên nhận hoặc có chuyển dữ liệu xuyên biên giới;
- Ra quyết định tự động ảnh hưởng đáng kể tới cá nhân;
- Lưu lịch sử hành vi dài hạn và theo dõi vị trí chính xác.

Trong những trường hợp cần thiết hoặc khi pháp luật yêu cầu, thực hiện **đánh giá tác động quyền riêng tư** (*Privacy Impact Assessment*, PIA) hay hồ sơ tương ứng. Bản đánh giá nên nêu:

1. Hoạt động và mục đích xử lý.
2. Pháp luật áp dụng, căn cứ/điều kiện và giới hạn đã phân tích.
3. Dữ liệu, nhóm chủ thể, nguồn và bên nhận.
4. Tính cần thiết và phương án giảm dữ liệu.
5. Rủi ro đối với quyền của cá nhân, gồm suy luận và tái định danh.
6. Biện pháp bảo vệ, quyền chủ thể, retention, xóa và phản ứng sự cố.
7. Rủi ro còn lại, người phê duyệt, mốc rà soát và thay đổi làm kích hoạt đánh giá lại.

**PIA không thay thế lawful basis, và lawful basis không thay thế PIA khi có nghĩa vụ hoặc rủi ro cần đánh giá.**

## 18. Những phản mẫu thường gặp

| Phản mẫu | Vì sao sai hoặc thiếu | Hướng điều chỉnh |
| --- | --- | --- |
| “Có consent thì dùng dữ liệu cho mọi thứ” | Consent gắn mục đích và điều kiện hiệu lực | Tách mục đích, theo dõi phiên bản và phạm vi |
| “Tất cả xử lý đều bắt buộc consent” | Có quy định cho phép xử lý theo căn cứ/ngoại lệ khác | Xác định luật và điều kiện cụ thể |
| “Không cần consent nghĩa là không cần bảo vệ dữ liệu” | Các nghĩa vụ khác vẫn có thể áp dụng | Giới hạn mục đích, an toàn, minh bạch và quyền |
| “Sáu căn cứ GDPR là luật áp dụng ở mọi quốc gia” | Hệ thống pháp luật khác nhau | Phân tích theo khu vực và luật hiện hành |
| “Hợp đồng nhắc tới analytics nên mọi analytics đều cần cho hợp đồng” | Điều khoản không tự chứng minh tính cần thiết | Đánh giá mục đích thực và phương án ít dữ liệu |
| “Legitimate interests = mọi lợi ích doanh thu” | Có kiểm tra tính cần thiết và cân bằng quyền trong GDPR | Ghi hồ sơ đánh giá; không dùng khái niệm sai khuôn khổ |
| “Có căn cứ hợp lệ thì không cần thông báo” | Tính minh bạch là nghĩa vụ riêng | Thiết kế thông báo và kênh quyền |
| “Chỉ cần đổi `basisId` sau khi triển khai” | Nhãn trong code không tạo ra điều kiện pháp lý | Quy trình thẩm định trước xử lý, phê duyệt và kiểm thử |
| “Mã hóa dữ liệu là đủ để xử lý hợp pháp” | An ninh không thay thế căn cứ | Kết hợp pháp lý, purpose và kiểm soát kỹ thuật |
| “Dữ liệu ở vendor nằm ngoài trách nhiệm của mình” | Bên nhận và quan hệ xử lý cần được quản trị | Đánh giá vai trò, hợp đồng, chia sẻ, lưu giữ/xóa |
| “Rút đồng ý phải xóa mọi bản ghi ngay” | Cần tách mục đích, hiệu lực và ngoại lệ | Quy trình rights/retention theo luật áp dụng |
| “Căn cứ ban đầu áp dụng mãi cho mọi sản phẩm mới” | Mục đích, loại dữ liệu, bên nhận và luật có thể đổi | Trigger đánh giá lại và cập nhật registry |

## 19. Checklist rà soát lawful basis trước phát hành

- [ ] Đã xác định chủ thể, mục đích và hoạt động xử lý cụ thể.
- [ ] Đã xác định pháp luật và quy định chuyên ngành áp dụng cho từng hoạt động.
- [ ] Đã phân biệt yêu cầu về sự đồng ý với các trường hợp/căn cứ khác có điều kiện.
- [ ] Nếu tham chiếu GDPR, đã xem xét đúng sáu căn cứ Điều 6 và điều kiện liên quan, không tự áp dụng máy móc cho Việt Nam.
- [ ] Nếu áp dụng pháp luật Việt Nam, đã xem các yêu cầu về đồng ý và trường hợp không cần đồng ý theo luật hiện hành.
- [ ] Căn cứ/điều kiện có hồ sơ viện dẫn, chủ sở hữu và quyết định được ghi nhận trước xử lý.
- [ ] Mỗi trường dữ liệu có lý do cần thiết cho mục đích cụ thể.
- [ ] Có kiểm tra yêu cầu bảo vệ bổ sung đối với dữ liệu nhạy cảm/trẻ em khi liên quan.
- [ ] Thông báo và lựa chọn của người dùng phản ánh đúng mục đích, dữ liệu và bên nhận.
- [ ] API, event, ETL, dashboard, service account và export thực thi đúng phạm vi.
- [ ] Các bên nhận, processor/subprocessor và luồng chuyển dữ liệu đã được đánh giá.
- [ ] Quy trình quyền chủ thể biết xác định mục đích/căn cứ theo từng hoạt động.
- [ ] Hạn lưu và cơ chế ngừng, xóa, hủy hoặc hạn chế xử lý có thể kiểm chứng.
- [ ] Có trigger đánh giá lại khi mục đích, dữ liệu, bên nhận, luật hoặc điều kiện thay đổi.
- [ ] Test tích cực/tiêu cực chứng minh kiểm soát kỹ thuật hoạt động; không nhầm kết quả test với ý kiến pháp lý.
- [ ] Có quy trình xử lý sai lệch, PIA khi phù hợp và bằng chứng tối thiểu phục vụ trách nhiệm giải trình.

## 20. Câu hỏi tự kiểm tra

1. Lawful basis trả lời câu hỏi gì, và khác gì với mục đích xử lý?
2. Vì sao một hoạt động được mã hóa tốt vẫn có thể thiếu căn cứ xử lý hợp lệ?
3. GDPR liệt kê những nhóm lawful basis nào tại Điều 6(1)? Vì sao không thể coi đó là danh sách tự động áp dụng cho mọi quốc gia?
4. Theo khung Việt Nam hiện hành, việc xử lý không cần sự đồng ý phải được xem xét ở đâu và vì sao không đồng nghĩa muốn làm gì cũng được?
5. Có phải mọi hoạt động nằm trong điều khoản dịch vụ đều mặc nhiên “cần thiết để thực hiện hợp đồng” theo GDPR?
6. Khi dùng legitimate interests trong GDPR, ba bước đánh giá thường được đặt ra là gì?
7. Vì sao cùng một email có thể thuộc nhiều hoạt động xử lý với điều kiện, thời hạn và cách xử lý quyền khác nhau?
8. Nếu người dùng rút đồng ý cho tiếp thị, hàng đợi gửi email và nhà cung cấp xử lý phải được xem xét thế nào?
9. Một nhóm muốn đưa kết quả bài kiểm tra vào mô hình tuyển dụng. Cần đánh giá lại những yếu tố nào trước khi triển khai?
10. Có căn cứ xử lý rồi thì đã đủ để chia sẻ dữ liệu cho bất kỳ đối tác nào chưa?
11. Vì sao một registry có `status: approved` chưa tự chứng minh việc xử lý thực tế hợp pháp?
12. Khi nào việc đánh giá tác động quyền riêng tư cần được cân nhắc bên cạnh việc xác định lawful basis?

### Bài tập thực hành

Một nền tảng học tập xử lý: email tài khoản, bài làm, điểm, log đăng nhập, hóa đơn, sự kiện truy cập và danh sách nhận quảng cáo. Một đối tác muốn kết hợp điểm và lịch đăng nhập để tiếp thị khóa mới.

Hãy lập một bảng cho **ít nhất năm hoạt động xử lý**, mỗi hàng gồm:

1. Mục đích cụ thể, nhóm chủ thể và các trường dữ liệu cần thiết.
2. Khuôn khổ luật cần xem xét, căn cứ/điều kiện pháp lý dự kiến và thông tin còn thiếu để kết luận.
3. Cơ chế minh bạch, lựa chọn/quyền chủ thể nếu áp dụng.
4. Bên nhận, giới hạn truy cập và thời hạn lưu giữ.
5. Sự kiện phải đánh giá lại và cơ chế ngừng/xóa khi điều kiện thay đổi.
6. Một ca kiểm thử kỹ thuật *pass/fail* xác nhận dữ liệu không bị dùng ngoài phạm vi đã phê duyệt.

Chọn riêng đề xuất tiếp thị mới và giải thích vì sao **không thể chỉ chuyển dữ liệu sang CRM rồi chọn một nhãn lawful basis để hợp thức hóa việc xử lý sau đó**.

**Tiêu chí đánh giá:** Bài làm tốt phải phân biệt rõ **mục đích, căn cứ/điều kiện pháp lý, tính cần thiết, nghĩa vụ bảo vệ, quyền của chủ thể và bằng chứng kỹ thuật**; không đồng nhất GDPR với pháp luật Việt Nam hoặc consent với mọi loại xử lý.

## 21. Ghi nhớ và tài liệu tham khảo

- **Lawful basis** là điều kiện pháp lý cho việc xử lý dữ liệu cá nhân trong một **mục đích và bối cảnh cụ thể**.
- **Consent không phải cơ chế duy nhất trong mọi hệ pháp luật**, nhưng khi cần đồng ý phải đáp ứng yêu cầu của luật có hiệu lực.
- **GDPR có sáu căn cứ phổ biến tại Điều 6(1)**; pháp luật Việt Nam có cách quy định riêng về sự đồng ý và trường hợp không cần đồng ý. Không áp dụng một bảng sang hệ thống kia.
- **Có căn cứ không xóa đi nghĩa vụ khác**: tối thiểu hóa, minh bạch, giới hạn mục đích, bảo vệ dữ liệu, quản lý chia sẻ, lưu giữ/xóa và quyền chủ thể.
- **Bắt đầu từ mục đích trước khi viết code**, sau đó ghi nhận quyết định, cưỡng chế phạm vi ở API/ETL/đối tác và kiểm tra hành vi thực tế.
- **Đánh giá lại khi thay đổi** mục đích, dữ liệu, nhà nhận, điều kiện đồng ý, pháp luật hoặc hệ thống.

**Nguồn luật chính thức để đối chiếu khi áp dụng:**

1. [GDPR — Quy định (EU) 2016/679, đặc biệt Điều 5, 6, 7, 9 và 13](https://eur-lex.europa.eu/eli/reg/2016/679) (EUR-Lex, Liên minh châu Âu).
2. [Luật Bảo vệ dữ liệu cá nhân số 91/2025/QH15](https://vanban.chinhphu.vn/?docid=214590&pageid=27160) (Cổng thông tin văn bản Chính phủ Việt Nam; hiệu lực từ 01/01/2026).
3. [Nghị định số 356/2025/NĐ-CP](https://vanban.chinhphu.vn/?docid=216387&pageid=27160) (văn bản hướng dẫn Luật Bảo vệ dữ liệu cá nhân; hiệu lực từ 01/01/2026).

Các nguồn trên là điểm bắt đầu để kiểm tra điều khoản và cập nhật văn bản, không thay thế việc đối chiếu đầy đủ luật chuyên ngành, luật ngoài lãnh thổ hoặc tư vấn có chuyên môn khi cần. Bài này tập trung vào **khái niệm và phương pháp thiết kế**, không đưa ra kết luận pháp lý cho một hệ thống hay hợp đồng cụ thể.

Khi gặp một hoạt động xử lý mới, hãy hỏi: **“Ai xử lý dữ liệu nào, nhằm mục đích gì, dựa trên điều kiện pháp lý nào của nơi thực sự áp dụng, và chúng ta có thể chứng minh cả căn cứ lẫn cách thực thi không?”**
