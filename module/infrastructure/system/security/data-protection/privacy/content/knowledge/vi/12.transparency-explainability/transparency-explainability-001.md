# Transparency trong hoạt động xử lý

## 1. Minh bạch là gì và vì sao phải thiết kế từ đầu?

**Transparency (minh bạch)** trong xử lý dữ liệu cá nhân là việc giúp con người hiểu được **tổ chức đang xử lý dữ liệu nào về họ, vì mục đích gì, dựa trên điều kiện nào, dữ liệu được lấy từ đâu, có thể đi tới ai, tồn tại bao lâu và họ có thể thực hiện quyền ra sao**. Minh bạch không chỉ là đăng một chính sách quyền riêng tư dài ở cuối website; nó là một thuộc tính của **cách thiết kế, vận hành và giải trình** hoạt động xử lý.

Ví dụ, nền tảng học trực tuyến thu email để tạo tài khoản, lưu tiến độ để người học tiếp tục bài, ghi log để phát hiện lỗi và sử dụng một SDK để phân tích hành vi. Nếu chỉ thông báo “chúng tôi thu thập thông tin nhằm cải thiện trải nghiệm”, người học khó biết dữ liệu nào dùng cho vận hành, dữ liệu nào cho phân tích, có nhà cung cấp bên ngoài hay không và cách dừng những hoạt động tùy chọn.

Trong học phần **SECURITY_DATA_PROTECTION_PRIVACY**, chủ đề **Transparency trong hoạt động xử lý** thuộc chương **Minh bạch và giải thích**. Bài học đặt tính minh bạch vào toàn bộ vòng đời: từ xác định mục đích, giảm thu thập, chọn căn cứ xử lý, Privacy by Design, chia sẻ và chuyển dữ liệu, lưu giữ/xóa, xử lý yêu cầu của chủ thể dữ liệu đến sàng lọc đánh giá tác động quyền riêng tư.

### Kết quả học tập

Sau bài học, người học có thể:

1. Giải thích các thành phần của minh bạch và phân biệt nó với đồng ý, quyền truy cập, giải thích thuật toán hay báo cáo sự cố.
2. Liệt kê những thông tin cần cung cấp cho cá nhân về hoạt động xử lý, với GDPR Điều 12–14 là một ví dụ có cấu trúc.
3. Thiết kế thông báo quyền riêng tư **rõ ràng, theo ngữ cảnh, phân tầng, có thể truy cập và khớp với hệ thống thật**.
4. Lập quan hệ giữa **mục đích – nhóm dữ liệu – cơ sở xử lý – nguồn – bên nhận – thời hạn – quyền**.
5. Xử lý minh bạch khi dữ liệu được lấy gián tiếp, dùng cho mục đích mới, chia sẻ với processor hoặc chuyển ra nước ngoài.
6. Xem xét mức thông tin thích hợp đối với profiling, AI, quyết định tự động, dữ liệu nhạy cảm và người dễ bị tổn thương.
7. Xây quy trình cập nhật thông báo khi sản phẩm, SDK, nhà cung cấp, dữ liệu hoặc thời hạn thay đổi.
8. Kiểm thử rằng người dùng **thực sự tìm được và hiểu được thông tin**, không chỉ có một văn bản đăng tải.

> **Phạm vi áp dụng:** Các quy định chi tiết khác nhau giữa GDPR, pháp luật Việt Nam và các hệ thống pháp luật khác. Một số loại dữ liệu và mục đích còn có yêu cầu riêng. Các viện dẫn điều khoản GDPR trong bài là ví dụ kỹ thuật và pháp lý để học; trước khi triển khai phải đối chiếu **luật hiện hành, vai trò pháp lý và trường hợp cụ thể**, không mặc định mọi điều khoản, ngoại lệ hay thời hạn đều áp dụng ở mọi quốc gia.

## 2. Minh bạch trả lời những câu hỏi nào?

Một người dùng không cần đọc sơ đồ database để biết cách dữ liệu của mình được xử lý. Nhưng tổ chức phải có đủ bản đồ nội bộ để trả lời các câu hỏi thiết thực:

| Câu hỏi của cá nhân | Tổ chức cần giải thích | Bằng chứng vận hành |
| --- | --- | --- |
| **Ai** xử lý thông tin của tôi? | Bên kiểm soát/chủ thể chịu trách nhiệm, thông tin liên hệ và các bên liên quan khi cần | Danh sách controller và vai trò nhà cung cấp |
| **Dữ liệu nào** được xử lý? | Nhóm dữ liệu, nguồn, loại thông tin suy luận nếu liên quan | Data inventory, schema, SDK payload |
| **Vì sao** dùng dữ liệu đó? | Mục đích cụ thể và căn cứ/điều kiện xử lý tương ứng | Danh mục mục đích, hồ sơ đánh giá cơ sở |
| **Bằng cách nào**? | Hoạt động thu, lưu, phân tích, chia sẻ, profiling hoặc quyết định tự động thích hợp | Sơ đồ luồng, kiến trúc và kiểm thử |
| **Ai khác nhận** dữ liệu? | Người nhận hoặc nhóm người nhận, đối tác và nơi xử lý khi cần | Vendor register, hợp đồng và data flow |
| **Bao lâu** dữ liệu còn tồn tại? | Khoảng lưu giữ hoặc tiêu chí xác định | Retention schedule, TTL, chính sách sao lưu |
| **Tôi làm được gì**? | Các quyền, lựa chọn và cách yêu cầu | Privacy center, kênh hỗ trợ, quy trình xử lý quyền |
| **Có thay đổi gì**? | Thay đổi có ý nghĩa về mục đích, phạm vi, bên nhận, cách dùng | Lịch sử phiên bản và quy trình change management |

**Minh bạch tốt là minh bạch có thể kiểm chứng.** Nếu trang thông báo viết “chúng tôi không chia sẻ cho bên thứ ba” nhưng ứng dụng vẫn gửi địa chỉ IP và sự kiện học tập tới một SDK bên ngoài, thì vấn đề không chỉ ở câu chữ; sản phẩm và thông báo đang mâu thuẫn.

### 2.1. Minh bạch có nhiều thời điểm

- **Trước hoặc tại lúc thu**: giúp cá nhân biết điều gì sẽ xảy ra.
- **Khi xử lý diễn ra**: thông tin đúng tại thời điểm bật tính năng hoặc lựa chọn.
- **Khi có thay đổi đáng kể**: thông tin được cập nhật trước khi xử lý mới khi pháp luật yêu cầu.
- **Khi cá nhân thực hiện quyền**: phản hồi về dữ liệu và hoạt động liên quan.
- **Khi có sự cố hoặc thông báo bắt buộc**: dùng một quy trình truyền thông phù hợp với yêu cầu riêng của sự cố.

Không thể dựa vào một email gửi từ nhiều năm trước để cho rằng mọi thay đổi trong hệ thống về sau đều đã minh bạch.

## 3. Nguyên tắc pháp lý tiêu biểu: hợp pháp, công bằng và minh bạch

### 3.1. GDPR Điều 5(1)(a)

GDPR yêu cầu dữ liệu cá nhân được xử lý **hợp pháp, công bằng và minh bạch** đối với chủ thể dữ liệu. Ba đặc tính này liên quan nhưng không thay thế nhau:

- **Hợp pháp:** có cơ sở pháp lý và đáp ứng điều kiện xử lý.
- **Công bằng:** tránh lừa dối hoặc sử dụng dữ liệu theo cách tạo bất ngờ bất hợp lý hoặc tác động không công bằng.
- **Minh bạch:** người có dữ liệu được cung cấp thông tin phù hợp về hoạt động xử lý và có thể hiểu/tìm thấy thông tin đó.

Có văn bản thông báo không tự động làm một hoạt động trở thành hợp pháp. Ngược lại, một hoạt động có căn cứ hợp pháp vẫn có thể thiếu minh bạch nếu tổ chức không cung cấp thông tin theo nghĩa vụ.

### 3.2. GDPR Điều 12: cách truyền đạt thông tin

Điều 12 quy định các yêu cầu về việc cung cấp thông tin và giao tiếp liên quan đến quyền: cần **ngắn gọn, minh bạch, dễ hiểu, dễ tiếp cận**, dùng **ngôn ngữ rõ ràng, đơn giản**, đặc biệt với thông tin dành cho trẻ em. Văn bản có thể được cung cấp bằng phương tiện điện tử khi phù hợp. Các vấn đề về quyền, xác minh danh tính, thời hạn và ngoại lệ cũng có quy định riêng.

Điều này tạo yêu cầu thực tế:

- Không ẩn thông tin quan trọng trong những đoạn dài khó đọc.
- Không dùng thuật ngữ kỹ thuật mà đối tượng thực tế không hiểu, trừ khi có giải thích.
- Không bắt người dùng tìm câu trả lời qua nhiều liên kết hỏng.
- Không chỉ thiết kế cho người dùng có thị lực tốt, trình độ pháp lý hoặc kỹ thuật cao.
- Không thay thông tin rõ ràng bằng một nút “Tôi đã đọc” mà không có cơ hội xem nội dung.

### 3.3. GDPR Điều 13 và Điều 14

Hai điều này phân biệt:

- **Điều 13:** thông tin cần cung cấp khi dữ liệu được **thu trực tiếp từ chủ thể dữ liệu**.
- **Điều 14:** thông tin cần cung cấp khi dữ liệu **không được thu trực tiếp từ chủ thể dữ liệu**.

Các danh mục thông tin có phần lớn điểm tương đồng, nhưng thu gián tiếp có thêm nội dung về **nhóm dữ liệu và nguồn dữ liệu**, cùng những quy tắc riêng về thời điểm và ngoại lệ.

### 3.4. Luật địa phương cần được đối chiếu độc lập

Pháp luật Việt Nam về bảo vệ dữ liệu cá nhân có các quy định về thông tin/thông báo xử lý và trách nhiệm của các bên; nội dung, cách thức, trường hợp ngoại lệ và điều kiện phải xác định theo **văn bản đang có hiệu lực tại thời điểm áp dụng**. Không chuyển nguyên quy tắc GDPR Điều 13–14 thành một checklist mặc định rồi kết luận đã đáp ứng tất cả nghĩa vụ địa phương.

## 4. Minh bạch khác gì đồng ý, giải thích, truy cập và thông báo sự cố?

| Khái niệm | Mục tiêu | Ví dụ | Vì sao không thay thế minh bạch? |
| --- | --- | --- | --- |
| **Transparency** | Cho cá nhân hiểu hoạt động xử lý, bên chịu trách nhiệm và quyền | Thông báo mục đích sử dụng dữ liệu tiến độ học | Là nội dung nền để các quyết định có thông tin |
| **Consent** | Lấy lựa chọn hợp lệ khi xử lý dựa trên đồng ý | Người học bật phân tích tùy chọn | Một nút đồng ý không cung cấp đủ thông tin về dữ liệu/bên nhận/thời hạn |
| **Quyền truy cập** | Cho cá nhân được biết/nhận thông tin về dữ liệu cá nhân cụ thể theo luật | Yêu cầu bản sao dữ liệu đã lưu | Minh bạch chủ động phải có từ trước, không đợi yêu cầu |
| **Explainability** | Giải thích cơ chế hoặc quyết định, tùy bối cảnh | Vì sao một gợi ý học tập xuất hiện | Không chỉ thuật toán; minh bạch còn bao gồm dữ liệu, cơ sở, bên nhận, quyền |
| **Incident notification** | Thông báo sự cố theo điều kiện luật định | Thông báo vi phạm dữ liệu có rủi ro liên quan | Là nghĩa vụ riêng, không thay thông báo xử lý thông thường |
| **Contract/DPA** | Phân định nghĩa vụ giữa các bên xử lý | Hợp đồng với dịch vụ email | Hợp đồng có thể là tài liệu nội bộ không đáp ứng yêu cầu thông tin cho cá nhân |
| **Security disclosure** | Cung cấp thông tin an toàn phù hợp | Mô tả biện pháp bảo vệ chung | Không nhất thiết phải tiết lộ bí mật kỹ thuật để minh bạch xử lý dữ liệu |

**Minh bạch không phải “xin đồng ý cho mọi thứ”.** Nếu hoạt động dựa trên hợp đồng hoặc một căn cứ khác, nghĩa vụ thông tin vẫn cần được xem xét theo luật, mặc dù không nên tạo checkbox đồng ý không cần thiết.

**Giải thích quyết định** có thể là một phần quan trọng, đặc biệt khi hệ thống tạo hồ sơ hoặc quyết định tự động. Nhưng câu hỏi “tôi được xếp loại như thế nào?” khác với câu hỏi “ai có dữ liệu của tôi và để làm gì?”. Một thiết kế tốt xử lý cả hai khi cần.

## 5. Trước khi viết thông báo: phải biết hoạt động xử lý thực tế

Không thể viết tài liệu minh bạch đúng khi chưa xác định luồng dữ liệu. Quy trình nên bắt đầu từ **data discovery và data mapping**:

~~~mermaid
flowchart TD
    A[Nhận diện tính năng và mục đích] --> B[Lập danh mục dữ liệu và nguồn]
    B --> C[Vẽ luồng nội bộ và nhà cung cấp]
    C --> D[Đánh giá căn cứ, điều kiện và sự cần thiết]
    D --> E[Định nghĩa lưu giữ, quyền và lựa chọn]
    E --> F[Biên soạn thông tin minh bạch]
    F --> G[Kiểm thử với người dùng và payload thật]
    G --> H[Triển khai và giám sát thay đổi]
    H --> C
~~~

Một bảng ánh xạ cơ bản:

| Mục đích | Nhóm dữ liệu | Nguồn | Căn cứ/điều kiện | Bên nhận | Thời hạn | Quyền/lựa chọn |
| --- | --- | --- | --- | --- | --- | --- |
| Tạo và bảo vệ tài khoản | Email, mã tài khoản, sự kiện xác thực cần thiết | Người học, hệ thống đăng nhập | Xác định theo luật và chức năng | Hệ thống nhận dạng/nhà xử lý liên quan | Theo lịch đã duyệt | Truy cập, sửa, các quyền phù hợp |
| Lưu tiến độ | Mã bài, mốc hoàn thành | Hành vi học và ứng dụng | Đánh giá theo dịch vụ | Kho tiến độ | Theo mục đích tài khoản | Kiểm tra/sửa/xóa khi điều kiện áp dụng |
| Gửi bản tin tùy chọn | Email, lựa chọn nhận tin | Người học | Ví dụ: đồng ý khi cần và hợp lệ | Dịch vụ gửi thư | Theo lịch cho mục đích gửi tin | Rút/hủy đăng ký, các quyền khác |
| Phân tích tùy chọn | Sự kiện, định danh được giới hạn | SDK/web/mobile | Đánh giá căn cứ và điều kiện tracking | Dịch vụ phân tích | Theo loại sự kiện | Thực thi lựa chọn khi áp dụng |
| Phát hiện lỗi | Mã lỗi, request ID, route kỹ thuật | Ứng dụng/collector | Căn cứ xử lý phù hợp | Kho giám sát | Theo lịch vận hành | Quyền và ngoại lệ phù hợp |

Đây là bảng minh họa. Tổ chức phải điền **kết luận được đánh giá** thay vì ghi chung “theo luật” trong thông báo thật. Nếu không biết SDK tự gửi IP hoặc nhà cung cấp dùng subprocessor nào, hãy giải quyết khoảng trống trước khi đưa ra tuyên bố khẳng định.

## 6. Nội dung cần minh bạch khi thu trực tiếp: ví dụ GDPR Điều 13

Đối với dữ liệu trực tiếp từ cá nhân trong phạm vi GDPR, những nội dung quan trọng thường bao gồm:

1. **Danh tính và thông tin liên hệ của controller**, và đại diện nếu có nghĩa vụ liên quan.
2. **Thông tin liên hệ của Data Protection Officer (DPO)** nếu áp dụng.
3. **Mục đích xử lý và cơ sở pháp lý** tương ứng.
4. **Lợi ích hợp pháp** mà controller hoặc bên thứ ba theo đuổi nếu dựa trên Điều 6(1)(f).
5. **Người nhận hoặc nhóm người nhận** dữ liệu khi có.
6. **Chuyển dữ liệu tới nước thứ ba/tổ chức quốc tế** khi có, cùng các thông tin về quyết định bảo đảm mức bảo vệ hoặc cơ chế bảo vệ phù hợp và cách tiếp cận thông tin khi áp dụng.
7. **Khoảng thời gian lưu giữ**, hoặc tiêu chí xác định nếu không thể nêu khoảng cố định.
8. **Những quyền** như truy cập, chỉnh sửa, xóa, hạn chế, phản đối, di chuyển dữ liệu theo điều kiện của quyền.
9. **Quyền rút đồng ý bất kỳ lúc nào** khi xử lý dựa trên đồng ý, cùng nguyên tắc không làm mất tính hợp pháp của xử lý trước đó.
10. **Quyền khiếu nại tới cơ quan giám sát** phù hợp.
11. **Việc cung cấp dữ liệu có bắt buộc theo luật/hợp đồng hoặc cần để ký hợp đồng hay không**, nghĩa vụ cung cấp và hậu quả nếu không cung cấp.
12. **Sự tồn tại của quyết định tự động, bao gồm profiling**, trong các trường hợp được Điều 13(2)(f) đề cập, cùng thông tin có ý nghĩa về logic, tầm quan trọng và hệ quả dự kiến.

Không phải mọi mục có cùng cách thể hiện ở mọi trường hợp: ví dụ, nếu không chuyển dữ liệu ra ngoài phạm vi liên quan, không nên tạo thông báo khẳng định có chuyển; nếu không có quyết định tự động thuộc phạm vi điều khoản, không nên bịa một quá trình để điền mẫu.

### 6.1. Mục đích và căn cứ nên đi cùng nhau

Viết “chúng tôi dùng dữ liệu theo GDPR” không cho biết **hoạt động nào dựa trên căn cứ nào**.

Ví dụ có tính minh họa:

| Mục đích | Căn cứ cần xác định | Mô tả cần rõ |
| --- | --- | --- |
| Xử lý đăng ký và cung cấp khóa học | Có thể liên quan thực hiện hợp đồng nếu đáp ứng điều kiện | Dữ liệu nào cần cung cấp dịch vụ |
| Gửi thông báo quảng cáo | Xem căn cứ và quy định tiếp thị áp dụng | Người dùng có quyền/lựa chọn nào để dừng |
| Phát hiện lạm dụng tài khoản | Đánh giá nghĩa vụ/an toàn hoặc căn cứ khác phù hợp | Giới hạn sự kiện, mục đích, thời hạn |
| Gợi ý cá nhân hóa tùy chọn | Đánh giá mục đích, cách profiling và căn cứ thích hợp | Dữ liệu dùng, ý nghĩa và khả năng kiểm soát |

Không được tự động chọn **đồng ý** làm căn cứ cho mọi hoạt động hoặc chuyển sang “lợi ích hợp pháp” chỉ để tránh quyền rút.

## 7. Khi dữ liệu được thu gián tiếp: ví dụ GDPR Điều 14

Dữ liệu có thể đến từ đối tác trường học, người giám hộ trong hoàn cảnh phù hợp, nhà cung cấp dữ liệu, thông tin công khai, hệ thống khác trong cùng nhóm tổ chức hoặc từ kết quả suy luận. Khi **không thu trực tiếp từ người được nhận dạng**, cần đánh giá nghĩa vụ riêng về minh bạch.

### 7.1. Các thông tin cần đặc biệt lưu ý

Bên cạnh các mục tương đồng Điều 13, Điều 14 GDPR còn đề cập **nhóm dữ liệu cá nhân liên quan** và **nguồn dữ liệu**, bao gồm liệu dữ liệu đến từ nguồn công khai hay không khi phù hợp.

Ví dụ, tổ chức nhận email học viên từ đối tác để tổ chức khóa học phải giải thích nguồn nhận và mục đích thực tế phù hợp, không nên viết chung “bạn đã cung cấp cho chúng tôi” nếu người đó chưa hề tương tác trực tiếp với hệ thống.

### 7.2. Thời điểm cung cấp thông tin theo Điều 14(3)

Theo GDPR Điều 14(3), thông tin được cung cấp **trong khoảng thời gian hợp lý sau khi nhận dữ liệu**, xét hoàn cảnh xử lý và tối đa trong **một tháng**; nếu dữ liệu dùng để liên hệ với cá nhân, chậm nhất tại **lần liên hệ đầu tiên**; hoặc nếu dự kiến tiết lộ cho bên nhận khác, chậm nhất tại **lần tiết lộ đầu tiên**, tùy trường hợp tương ứng.

Những mốc này là **quy định GDPR trong phạm vi áp dụng**, không phải hạn chung cho mọi nước hoặc mọi chế độ thông báo khác. Tổ chức phải xác định nghĩa vụ cụ thể và không viện lý do “chưa gửi thông báo vì chưa có tài khoản” để tự bỏ qua trường hợp cần thông tin.

### 7.3. Ngoại lệ không nên được sử dụng tùy tiện

GDPR Điều 14(5) có các ngoại lệ, chẳng hạn người đó **đã có thông tin**, hoặc một số hoàn cảnh việc cung cấp không thể thực hiện/đòi hỏi nỗ lực không tương xứng kèm điều kiện bảo vệ, việc thu/tiết lộ được luật quy định với biện pháp thích hợp, hoặc nghĩa vụ bảo mật chuyên môn nhất định.

Không nên coi “chúng tôi có hàng triệu người dùng” là bằng chứng mặc định đủ để miễn thông báo. Cần đánh giá **điều kiện từng ngoại lệ, phạm vi, biện pháp thay thế và hồ sơ giải trình**.

### 7.4. Dữ liệu nguồn công khai vẫn có thể là dữ liệu cá nhân

Một email có mặt trên website không tự biến thành dữ liệu được phép thu và sử dụng cho bất kỳ mục đích nào. Cần xem căn cứ, tính cần thiết, minh bạch, quyền và nghĩa vụ trong trường hợp thu gián tiếp.

## 8. Thời điểm thông báo và minh bạch theo ngữ cảnh

Thông tin đầy đủ có thể cần đặt trong privacy notice, nhưng người dùng cũng cần nội dung **đúng lúc**.

| Thời điểm | Ví dụ minh bạch phù hợp | Tránh |
| --- | --- | --- |
| Tạo tài khoản | Vì sao cần email, dữ liệu bắt buộc/tùy chọn | Đưa mọi dữ liệu vào một lời giải thích chung |
| Bật tính năng theo vị trí | Nói rõ vì sao cần vị trí và khi nào ngừng | Thu GPS nền rồi chỉ nhắc ở chính sách sâu |
| Bật SDK phân tích tùy chọn | Giải thích loại dữ liệu, mục đích và lựa chọn | Ghi sự kiện trước khi điều kiện cho phép được đáp ứng |
| Tải tệp hoặc nhập danh bạ | Giải thích người khác có dữ liệu liên quan thế nào | Ngụ ý chỉ dữ liệu của người tải |
| Bắt đầu gợi ý cá nhân hóa | Nêu nguồn dữ liệu, phạm vi và tác động | Giấu việc tạo hồ sơ |
| Đổi mục đích hoặc bên nhận | Thông tin thay đổi đúng thời điểm theo luật | Âm thầm dùng dữ liệu cũ cho mục đích mới |
| Người dùng xem cài đặt | Thể hiện trạng thái xử lý và khả năng kiểm soát | Nút tắt không điều khiển backend |

### 8.1. Just-in-time notice

Một thông báo ngắn xuất hiện **ngay trước hoạt động đáng chú ý**, chẳng hạn trước khi sử dụng vị trí chính xác hoặc trước khi nhập dữ liệu sức khỏe vào tính năng hỗ trợ, có thể giúp người dùng hiểu ngữ cảnh hơn.

Ví dụ:

> “Chỉ khi bạn chọn ‘Tìm trung tâm gần tôi’, ứng dụng sử dụng vị trí hiện tại để xếp danh sách địa điểm. Bạn có thể nhập khu vực thủ công nếu không muốn chia sẻ vị trí.”

Câu này phải khớp thực tế. Nếu nhà cung cấp bản đồ bên ngoài nhận tọa độ, hoặc vị trí vẫn được lưu để xây lịch sử, cần giải thích điều đó phù hợp và đánh giá mục đích/cơ sở riêng.

### 8.2. Minh bạch không phải là gây gián đoạn liên tục

Thông báo quá nhiều lần cũng có thể khiến người dùng **mệt mỏi và không còn chú ý**. Nên chọn đúng thời điểm, dùng ngôn ngữ ngắn gọn, cho phép mở chi tiết và tránh lặp lại thông báo không cần thiết khi không có thay đổi.

## 9. Privacy notice phân tầng: từ tóm tắt đến chi tiết

**Layered privacy notice** giúp dung hòa nhu cầu đọc nhanh với yêu cầu cung cấp thông tin đầy đủ.

~~~mermaid
flowchart TD
    A[Lớp 1: Điều người dùng cần biết ngay] --> B[Lớp 2: Thông tin theo mục đích/tính năng]
    B --> C[Lớp 3: Chính sách đầy đủ, quyền và liên hệ]
    C --> D[Tài liệu/bảng chi tiết hỗ trợ khi phù hợp]
~~~

### 9.1. Lớp 1: thông tin quan trọng ngay tại điểm tương tác

Ví dụ trước khi bật gợi ý cá nhân hóa:

> “Khi bật gợi ý, chúng tôi dùng các bài bạn hoàn thành và chủ đề quan tâm để đề xuất bài kế tiếp. Bạn có thể tắt gợi ý trong Cài đặt quyền riêng tư. Xem thêm cách chúng tôi xử lý dữ liệu và các bên liên quan.”

Thông báo không nên khiến người dùng tưởng xử lý chỉ diễn ra khi bật tính năng nếu hệ thống thực tế vẫn theo dõi ở nơi khác.

### 9.2. Lớp 2: thông tin theo mục đích

Một trang “Gợi ý học tập” có thể trình bày **dữ liệu nào**, **nguồn nào**, **căn cứ nào**, **mục đích cụ thể**, **bên nhận**, **lưu giữ**, **cách tắt** và những hệ quả thực tế. Tách phần này khỏi mục thông báo học vụ hoặc phòng chống gian lận.

### 9.3. Lớp 3: privacy notice đầy đủ

Văn bản đầy đủ cần bao quát các yêu cầu thông tin của khuôn khổ áp dụng. Việc phân tầng **không cho phép bỏ thông tin bắt buộc**; người dùng phải truy cập được nội dung đầy đủ mà không gặp liên kết hỏng, bắt buộc đăng nhập không cần thiết hoặc tài liệu chỉ có ở ngôn ngữ không thể hiểu.

### 9.4. Không dùng lớp tóm tắt để che thông tin bất lợi

Ví dụ lớp 1 viết “chỉ giúp cải thiện khóa học” nhưng lớp 3 mới ghi dịch vụ tự động gắn nhãn sức khỏe của người học và gửi đối tác. Đây là cách phân tầng thiếu công bằng. Những thông tin **bất ngờ, có ảnh hưởng lớn hoặc làm thay đổi lựa chọn** cần được thể hiện đủ rõ tại điểm thích hợp.

## 10. Dùng ngôn ngữ đơn giản mà vẫn chính xác

### 10.1. So sánh cách viết

| Mơ hồ hoặc quá kỹ thuật | Rõ hơn và gần với trải nghiệm |
| --- | --- |
| “Chúng tôi thu thập telemetry để tối ưu KPI.” | “Chúng tôi ghi nhận mã lỗi và thời gian tải trang để tìm sự cố và cải thiện tốc độ.” |
| “Thông tin có thể được xử lý cho các mục đích hợp pháp.” | “Chúng tôi dùng email để đăng nhập, khôi phục tài khoản và gửi thông báo liên quan khóa học.” |
| “Có thể chia sẻ với đối tác chiến lược.” | “Dịch vụ gửi email được chúng tôi thuê sẽ nhận địa chỉ cần thiết để gửi thông báo.” |
| “Dữ liệu được lưu khi cần.” | “Chúng tôi giữ dữ liệu theo từng mục đích; thời hạn hoặc cách xác định được mô tả tại mục Lưu giữ.” |
| “AI mang lại trải nghiệm tối ưu.” | “Hệ thống dùng các bài đã hoàn thành để gợi ý bài tiếp theo; lựa chọn và giới hạn được mô tả tại mục Gợi ý học tập.” |
| “Bạn có toàn quyền với dữ liệu.” | “Bạn có thể gửi yêu cầu truy cập, chỉnh sửa, xóa hoặc thực hiện các quyền khác theo điều kiện pháp luật.” |

### 10.2. Tránh từ tuyệt đối khó chứng minh

Một số câu dễ gây hiểu lầm:

- “Dữ liệu của bạn **không bao giờ** được chia sẻ.”
- “Bạn luôn có thể xóa **mọi thông tin ngay lập tức**.”
- “Chúng tôi **không thu bất kỳ dữ liệu cá nhân nào**” trong khi còn IP, định danh hoặc log.
- “AI **không ảnh hưởng** đến quyết định nào” khi sản phẩm có chấm điểm hoặc xếp hạng.

Thay bằng mô tả **phạm vi, điều kiện và ngoại lệ thực tế**. Minh bạch không yêu cầu dùng ngôn ngữ đáng sợ, nhưng yêu cầu trung thực với hệ thống.

### 10.3. Đặt người dùng làm trung tâm

Hãy kiểm tra liệu người đọc có hiểu:

- Dữ liệu đó đến từ hành động nào của họ?
- Nếu họ không cung cấp, tính năng nào không hoạt động?
- Họ có thể từ chối hoặc thay đổi lựa chọn khi được phép không?
- Có bên khác nhận dữ liệu không?
- Thời gian dữ liệu tồn tại có được xác định đủ rõ không?

Nếu câu trả lời chỉ xuất hiện trong tài liệu nội bộ hoặc yêu cầu người dùng giải mã thuật ngữ, thông báo cần cải tiến.

## 11. Khả năng tiếp cận, ngôn ngữ và trẻ em

Transparency phải phù hợp với **đối tượng thật** chứ không chỉ chuyên gia pháp lý.

### 11.1. Accessibility

- Có thể dùng bằng bàn phím và trình đọc màn hình.
- Nút và liên kết có nhãn rõ, tương phản và thứ tự tập trung phù hợp.
- Không giấu thông tin trong ảnh không có văn bản tương đương.
- Không yêu cầu người dùng kéo trang dài mà không có cấu trúc, mục lục hoặc chức năng tìm kiếm khi văn bản phức tạp.
- Thông báo hiển thị tốt trên màn hình nhỏ và khi phóng to.
- Đảm bảo biểu mẫu quyền riêng tư có thông báo lỗi và xác nhận dễ hiểu.

### 11.2. Ngôn ngữ

Người dùng phải tiếp cận thông tin bằng **ngôn ngữ phù hợp** với thị trường/đối tượng và điều kiện luật áp dụng. Dịch tài liệu theo nghĩa thực tế; đừng dùng bản dịch máy có thể biến “có thể phản đối” thành “phải phản đối” hoặc làm lẫn rút đồng ý với xóa tài khoản.

### 11.3. Nội dung dành cho trẻ em

Nếu sản phẩm hướng đến trẻ em, cần thông tin dễ hiểu theo độ tuổi và điều kiện riêng về người đại diện khi áp dụng. Có thể kết hợp câu ngắn, ví dụ minh họa và hình ảnh, nhưng không dùng hình ảnh thay cho nội dung quan trọng.

Ví dụ:

> “Ứng dụng nhớ bài bạn đã học để lần sau bạn học tiếp. Nếu bật gợi ý, ứng dụng cũng xem những bài bạn hoàn thành để đề xuất bài mới. Bạn có thể nhờ người lớn hỗ trợ xem cài đặt quyền riêng tư.”

Cách thiết kế thực tế cần phù hợp độ tuổi, quyền của trẻ và vai trò người đại diện theo luật liên quan.

## 12. Minh bạch về mục đích, sử dụng mới và giới hạn mục đích

Một trong những nguồn mất lòng tin là **function creep**: dữ liệu được thu cho mục đích A nhưng về sau được dùng cho mục đích B không được giải thích đầy đủ.

Ví dụ:

- Email đăng nhập → tiếp thị.
- Tiến độ khóa học → đánh giá năng lực nghề nghiệp cho bên tuyển dụng.
- Log chống gian lận → theo dõi năng suất của nhân viên.
- Phiếu hỗ trợ → huấn luyện AI cho mục đích riêng của nhà cung cấp.

Tổ chức cần đánh giá **cơ sở pháp lý, tính tương thích mục đích khi pháp luật có cơ chế liên quan, điều kiện dữ liệu nhạy cảm, nguồn và bên nhận mới**.

### 12.1. Thay đổi mục đích theo GDPR

GDPR Điều 13(3) và Điều 14(4) có quy tắc cung cấp thông tin về **mục đích khác** trước khi tiếp tục xử lý cho mục đích khác, cùng thông tin bổ sung liên quan theo điều kiện áp dụng. Đây không phải giấy phép rằng **chỉ cần thông báo là được phép xử lý mục đích mới**.

Cần phân biệt:

1. **Có được xử lý cho mục đích mới không?** Xem cơ sở và điều kiện xử lý.
2. **Phải cung cấp thông tin mới gì và lúc nào?** Xem nghĩa vụ minh bạch.
3. **Cần cập nhật hệ thống và quyền nào?** Xem consent/choice, SDK, data flow và retention.
4. **Rủi ro thay đổi thế nào?** Xem nhu cầu PIA/DPIA và biện pháp bảo vệ.

### 12.2. Thông báo thay đổi phải nêu điều gì thực sự thay đổi

Thay vì “Chính sách của chúng tôi đã được cập nhật”, có thể nêu:

> “Tính năng gợi ý sắp sử dụng thêm chủ đề bạn chủ động chọn. Việc sử dụng này chỉ áp dụng khi điều kiện xử lý tương ứng được đáp ứng. Bạn có thể xem mục Gợi ý học tập để biết các trường, mục đích và lựa chọn.”

Nếu thay đổi làm phát sinh bên nhận, dữ liệu nhạy cảm, chuyển quốc tế hoặc tác động đáng kể, cần giải thích cụ thể hơn và xác định có cần sự đồng ý mới hoặc bước pháp lý khác không.

## 13. Minh bạch về nguồn dữ liệu và dữ liệu suy luận

### 13.1. Dữ liệu do người dùng cung cấp

Nguồn tương đối dễ hiểu: biểu mẫu tạo tài khoản, lựa chọn khóa học, thông tin hỗ trợ hoặc tin nhắn người dùng gửi.

Nhưng việc nhập một dữ liệu vào một tính năng không đồng nghĩa người dùng biết mọi **bản sao hoặc cách sử dụng** về sau. Cần giải thích bên nhận và mục đích quan trọng theo nghĩa vụ áp dụng.

### 13.2. Dữ liệu tự động thu

Địa chỉ IP, định danh thiết bị, thông tin trình duyệt, log sự kiện, cookie hoặc tọa độ có thể được thu qua hệ thống. Minh bạch cần phản ánh **dữ liệu thực sự được thu**, không chỉ những trường hiển thị trong biểu mẫu.

### 13.3. Dữ liệu từ bên thứ ba

Nếu hồ sơ người học được cung cấp bởi đơn vị liên kết hoặc tổ chức đào tạo, nội dung thông tin nên nêu **loại nguồn phù hợp** và vai trò của các bên theo luật. Việc nhà cung cấp gửi file theo hợp đồng không tự động chứng minh người có dữ liệu đã được thông tin.

### 13.4. Dữ liệu suy luận

Một điểm “nguy cơ bỏ học” hoặc nhãn “quan tâm sức khỏe tâm thần” có thể được tạo ra từ dữ liệu hành vi. Dù không được người dùng khai trực tiếp, nhãn vẫn có thể liên quan đến cá nhân, có rủi ro khi sai và cần được đánh giá về minh bạch, quyền và tác động.

**Lưu ý:** Không nên gợi ý người dùng rằng thuật toán đã “chẩn đoán” tình trạng sức khỏe khi chỉ có suy luận không chắc chắn. Tổ chức phải mô tả đúng bản chất dự đoán, mục đích và hệ quả của nó.

## 14. Minh bạch về bên nhận: processor, controller độc lập và subprocessor

Khi chia sẻ dữ liệu, người dùng cần hiểu dữ liệu có thể được cung cấp cho **ai và để làm gì** theo mức chi tiết luật áp dụng.

### 14.1. Vai trò của bên nhận

- **Controller:** quyết định mục đích và phương tiện thiết yếu của hoạt động xử lý.
- **Processor:** xử lý dữ liệu thay mặt controller theo chỉ dẫn và nghĩa vụ tương ứng.
- **Subprocessor:** được processor thuê tiếp trong phạm vi cho phép.
- **Controller độc lập:** có mục đích và nghĩa vụ riêng.
- **Các bên cùng kiểm soát:** cùng quyết định trong tình huống pháp luật xác định.

Vai trò phải xác định **theo hoạt động thực tế**, không dựa duy nhất vào nhãn trong hợp đồng.

### 14.2. Cách mô tả nhóm bên nhận rõ hơn

| Cách nói quá rộng | Cách mô tả hữu ích hơn |
| --- | --- |
| “Chúng tôi chia sẻ với nhà cung cấp.” | “Dịch vụ gửi email nhận địa chỉ liên hệ và nội dung thông báo cần thiết để gửi thư thay mặt chúng tôi.” |
| “Các đối tác có thể truy cập dữ liệu.” | “Đối tác tổ chức khóa học có thể nhận thông tin đăng ký cần thiết để quản lý lớp học; vai trò và mục đích được mô tả riêng.” |
| “Dữ liệu lưu trên cloud.” | “Nhà cung cấp hạ tầng xử lý và lưu trữ dữ liệu phục vụ vận hành theo điều kiện hợp đồng và cấu hình đã xác định.” |
| “SDK giúp tối ưu.” | “Công cụ phân tích có thể nhận sự kiện sử dụng và thông tin thiết bị được mô tả khi điều kiện áp dụng được đáp ứng.” |

GDPR trong nhiều mục yêu cầu thông tin về **người nhận hoặc nhóm người nhận** khi có. Điều này không có nghĩa mọi hệ thống phải luôn công khai danh sách chi tiết từng subprocessor ở một vị trí cố định; phải xét nghĩa vụ cụ thể và mức minh bạch cần thiết. Tuy nhiên, danh sách nhà cung cấp nội bộ cần đủ chính xác để giải trình.

### 14.3. Không được hứa kiểm soát vượt thực tế

Nếu một đối tác là controller độc lập, không nên mô tả như thể tổ chức có thể đơn phương điều khiển toàn bộ hệ thống và việc sử dụng dữ liệu của họ. Cần thông tin về vai trò, căn cứ chia sẻ, quyền và đường xử lý yêu cầu phù hợp.

## 15. Minh bạch về chuyển dữ liệu xuyên biên giới

Người dùng có thể hiểu nhầm dữ liệu chỉ được lưu tại quốc gia nơi họ đăng nhập. Nhưng luồng thực tế có thể gồm:

- Cloud backend ở một vùng.
- Kho sao lưu ở vùng khác.
- Công cụ analytics ngoài nước.
- Nhân viên nhà cung cấp hỗ trợ từ xa.
- Nhà xử lý phụ đặt ở quốc gia khác.
- Email, cảnh báo hoặc ticket được chuyển sang hệ thống ngoài khu vực.

GDPR có những nội dung thông tin riêng khi dự kiến chuyển dữ liệu ra ngoài phạm vi liên quan, bao gồm cơ chế bảo vệ và cách tiếp cận thông tin khi áp dụng. Pháp luật quốc gia khác có điều kiện/đánh giá riêng.

**Không viết:** “Dữ liệu được bảo vệ theo chuẩn quốc tế” rồi coi đó là mô tả đầy đủ về nơi xử lý và điều kiện chuyển.

Một phương pháp hữu ích là duy trì bản đồ:

~~~mermaid
flowchart LR
    A[Người học] --> B[Ứng dụng]
    B --> C[(Kho dữ liệu chính)]
    B --> D[Dịch vụ gửi thư]
    B --> E[Phân tích khi được phép]
    C --> F[(Backup)]
    C -.-> G[Đội hỗ trợ được phân quyền]
~~~

Mỗi cạnh cần gắn **loại dữ liệu, mục đích, vai trò, địa điểm lưu/truy cập và điều kiện pháp lý đã được đánh giá**. Không suy luận địa điểm dựa duy nhất vào nhãn vùng máy chủ chính.

## 16. Minh bạch về lưu giữ và xóa

Người dùng thường muốn biết “dữ liệu được giữ bao lâu?”. Câu “chúng tôi giữ trong thời gian cần thiết” có thể quá chung nếu tổ chức đã có thời hạn hoặc tiêu chí cụ thể nhưng không giải thích.

### 16.1. Mô tả theo mục đích

| Dữ liệu | Ví dụ cách diễn giải | Phải có kiểm soát tương ứng |
| --- | --- | --- |
| Thông tin tài khoản | Được giữ trong thời gian phục vụ tài khoản và theo các nghĩa vụ lưu trữ áp dụng | Quy trình đóng tài khoản, ngoại lệ hợp lệ |
| Tiến độ học | Được quản lý để người học tiếp tục khóa và theo lịch lưu giữ đã duyệt | TTL/lifecycle, xóa theo yêu cầu nếu phù hợp |
| Log sửa lỗi | Được giữ trong khoảng phục vụ chẩn đoán và an toàn đã xác định | Lịch log/trace, quyền, backup |
| Dữ liệu tiếp thị tùy chọn | Dùng trong phạm vi mục đích còn được phép | Rút/phản đối, suppression record, dữ liệu cũ |
| Bản sao nhà cung cấp | Thời hạn và cơ chế trả/xóa phải được xác định trong quy trình | Hợp đồng, API và chứng cứ xóa |

Trong thông báo thực, tổ chức cần nêu **thời hạn cụ thể hoặc tiêu chí đủ rõ** theo quy định áp dụng, không chỉ lặp lại “theo chính sách”.

### 16.2. Phân biệt ngừng xử lý, ẩn, hạn chế và xóa

- **Dừng thu:** không tạo dữ liệu mới cho mục đích đã kết thúc.
- **Dừng dùng/chia sẻ:** không tiếp tục xử lý cho mục đích không còn được phép.
- **Ẩn khỏi giao diện:** bản ghi có thể vẫn tồn tại.
- **Hạn chế xử lý:** dữ liệu có thể được giữ nhưng bị giới hạn theo điều kiện.
- **Xóa hoặc vô danh hóa:** xử lý dữ liệu theo phạm vi pháp lý/kỹ thuật phù hợp, có kiểm tra bản sao và nguy cơ tái nhận dạng.

Một thông báo trung thực không nên hứa “xóa ngay mọi bản sao” nếu có lưu giữ hợp pháp khác hoặc backup cần hết hạn theo cơ chế được đánh giá.

### 16.3. Quyền xóa và ngoại lệ

Các quyền có điều kiện và ngoại lệ theo luật. Tổ chức nên giải thích cách gửi yêu cầu, phạm vi dự kiến, những căn cứ ngoại lệ có thể áp dụng và cơ chế trả lời, tránh ngôn ngữ làm người dùng nghĩ họ không có quyền chỉ vì dữ liệu ở trong log.

## 17. Minh bạch về quyền và cách thực hiện quyền

Thông báo phải giúp cá nhân biết **có thể làm gì ngay bây giờ**:

- Xem hoặc yêu cầu truy cập dữ liệu theo điều kiện luật.
- Sửa dữ liệu không chính xác.
- Yêu cầu xóa hoặc hạn chế xử lý trong các trường hợp áp dụng.
- Phản đối hoạt động xử lý phù hợp quy định.
- Rút đồng ý khi xử lý dựa trên đồng ý.
- Yêu cầu di chuyển dữ liệu nếu quyền đó áp dụng.
- Liên hệ đầu mối trách nhiệm, gửi khiếu nại theo cơ chế thích hợp.

Không nên nói “bạn có thể liên hệ với chúng tôi” mà không có **kênh liên hệ hoạt động** hoặc không hướng dẫn về những thông tin cần thiết để tìm đúng dữ liệu.

### 17.1. Cung cấp đường đi rõ ràng

~~~text
Cài đặt tài khoản
  └── Quyền riêng tư
       ├── Xem các mục đích xử lý
       ├── Thay đổi lựa chọn tùy chọn
       ├── Yêu cầu truy cập hoặc chỉnh sửa
       ├── Yêu cầu xóa/hạn chế theo điều kiện
       └── Liên hệ bộ phận phụ trách quyền riêng tư
~~~

Đây chỉ là một ví dụ giao diện. Với người dùng không đăng nhập, cần có kênh phù hợp không đòi hỏi tạo tài khoản mới khi không cần.

### 17.2. Đừng biến thông báo thành rào cản

Một tài liệu đầy đủ nhưng người dùng phải tìm qua nhiều trang không liên kết, hoặc mẫu yêu cầu quyền chỉ cho phép gửi vào giờ hành chính bằng giấy tờ không cần, có thể khiến minh bạch không hiệu quả. Cần tính đến **khả năng truy cập, xác minh danh tính tương xứng, ngôn ngữ và kênh hỗ trợ**.

## 18. Minh bạch đối với profiling và quyết định tự động

Dùng dữ liệu cá nhân để tạo hồ sơ, phân nhóm, dự báo hoặc hỗ trợ quyết định có thể tạo tác động lớn. Ví dụ:

- Tính điểm “nguy cơ bỏ học”.
- Gợi ý khóa học theo lịch sử học.
- Đánh dấu giao dịch bất thường.
- Quyết định tự động có ảnh hưởng đáng kể đến cơ hội của một cá nhân.

### 18.1. Giải thích mục đích và hậu quả

Không nên chỉ nói “chúng tôi sử dụng thuật toán nâng cao”. Cần xem nghĩa vụ cung cấp thông tin liên quan:

1. Dữ liệu đầu vào thuộc những nhóm nào?
2. Hệ thống suy luận hoặc dự báo điều gì?
3. Kết quả được **ai dùng và để quyết định gì**?
4. Có tác động đáng kể, rủi ro gắn nhãn sai, thiên lệch hoặc phân biệt đối xử không?
5. Người dùng có quyền/biện pháp can thiệp, yêu cầu xem xét hoặc phản đối theo luật nào?
6. Có chia sẻ kết quả hoặc nhãn cho đối tác không?

### 18.2. GDPR có quy tắc riêng

GDPR Điều 13(2)(f) và Điều 14(2)(g) đề cập thông tin về sự tồn tại của quyết định tự động, bao gồm profiling, trong phạm vi được dẫn chiếu tới Điều 22(1) và 22(4), cùng **thông tin có ý nghĩa về logic, tầm quan trọng và hệ quả dự kiến**. Điều 22 và các điều khác có điều kiện, phạm vi và quyền riêng; không nên khẳng định **mọi gợi ý tự động** đều mặc nhiên là quyết định bị Điều 22 điều chỉnh.

Dù một tính năng chưa đến ngưỡng đó, minh bạch chung về mục đích và xử lý vẫn có thể cần được thực hiện.

### 18.3. Cân bằng minh bạch với an toàn và bí mật hợp pháp

Cung cấp thông tin có ý nghĩa không nhất thiết buộc công khai mã nguồn, tham số bí mật hoặc quy trình chống gian lận chi tiết gây mất an toàn. Tổ chức cần giải thích **bản chất xử lý, nhóm dữ liệu, vai trò kết quả và tác động thực tế** theo nghĩa vụ, đồng thời bảo vệ thông tin không được phép tiết lộ. Không viện cớ “bí mật thuật toán” để từ chối toàn bộ thông tin bắt buộc.

## 19. AI tạo sinh và minh bạch xử lý dữ liệu

Một chatbot hỗ trợ người học có thể xử lý nội dung câu hỏi, tệp đính kèm, lịch sử tương tác, đầu ra mô hình và log nhà cung cấp. Người dùng cần biết sự khác nhau giữa:

- **AI xử lý câu hỏi hiện tại** để đưa ra câu trả lời.
- **Lưu hội thoại** để hỗ trợ lịch sử trò chuyện.
- **Phân tích chất lượng** dịch vụ.
- **Huấn luyện hoặc cải thiện mô hình** bằng dữ liệu.
- **Chia sẻ thông tin cho nhà cung cấp AI**, bên xử lý phụ hoặc bên quyết định mục đích riêng.

### 19.1. Một thông báo theo ngữ cảnh

> “Khi bạn dùng trợ lý học tập, nội dung bạn gửi được xử lý để tạo câu trả lời. Không nên nhập mật khẩu hoặc thông tin sức khỏe không cần thiết. Xem thông báo quyền riêng tư để biết nơi xử lý, việc lưu hội thoại và các lựa chọn áp dụng.”

Thông báo này phải **được bổ sung bằng thông tin thật**: nếu hội thoại được dùng để huấn luyện hoặc nhà cung cấp có mục đích riêng, không được bỏ qua điều đó. Nếu sản phẩm nói “không dùng để huấn luyện”, hệ thống, hợp đồng và cấu hình nhà cung cấp phải chứng minh phù hợp.

### 19.2. Sự cần thiết và tính đúng đắn

Không nên đưa toàn bộ hồ sơ người học vào prompt chỉ vì dễ triển khai. Minh bạch không làm cho việc chia sẻ quá mức trở nên hợp lệ. Phải áp dụng **tối thiểu hóa, giới hạn mục đích, hợp đồng, an toàn, retention và quyền**.

### 19.3. Tránh nhầm “giải thích đầu ra” với “thông báo xử lý”

Một chatbot có thể giải thích lý do gợi ý một bài học nhưng vẫn thiếu minh bạch nếu người dùng không biết **nhà cung cấp nhận những trường nào, có lưu dữ liệu hay không và có dùng lại hội thoại không**. Hai lớp thông tin phải được thiết kế riêng và liên kết khi phù hợp.

## 20. Cookies, SDK, tracking và minh bạch thực tế

Nhiều hoạt động thu dữ liệu nằm ngoài những biểu mẫu người dùng nhìn thấy: SDK phân tích, quảng cáo, crash reporting, pixel, cookies, thiết bị và hệ thống quan sát.

### 20.1. Truyền trực tiếp từ trình duyệt

Một SDK có thể gửi IP, user agent, page URL, event name và định danh tới nhà cung cấp ngay từ browser/mobile, không đi qua collector backend. Vì vậy, sơ đồ xử lý chỉ liệt kê database của tổ chức sẽ thiếu một luồng quan trọng.

### 20.2. Minh bạch cần đi đôi với sự lựa chọn thực sự

Nếu một loại tracking yêu cầu đồng ý hoặc một lựa chọn khác theo luật áp dụng, cần cung cấp thông tin phù hợp và bảo đảm lựa chọn điều khiển **script, SDK, event queue và bên nhận** thật. Nút “Tắt phân tích” không thể chỉ thay đổi một thuộc tính giao diện.

### 20.3. Không đồng nhất thông báo với cơ sở xử lý

Một banner nói “trang này sử dụng cookies” không tự động là sự đồng ý hợp lệ và cũng không tự xác định đầy đủ căn cứ cho các hoạt động xử lý dữ liệu cá nhân. Cần xem riêng quy định thiết bị/cookies, quyền riêng tư và điều kiện sử dụng dữ liệu theo pháp luật phù hợp.

### 20.4. Khai báo loại dữ liệu không phải đoán từ tên SDK

Một SDK có thể tự thu trường mới khi nâng phiên bản. Cần kiểm thử **luồng mạng, payload thực, bản cấu hình, mục đích nhà cung cấp và nhà xử lý phụ**, sau đó cập nhật thông tin nếu cần. Không nên tuyên bố “không thu IP” chỉ vì ứng dụng không tự khai báo trường IP trong code.

## 21. Minh bạch khi dữ liệu nhạy cảm hoặc liên quan người dễ bị tổn thương

Các trường sức khỏe, sinh trắc, vị trí chính xác trong bối cảnh nhạy cảm, thông tin suy luận, trẻ em hoặc người dễ bị tổn thương có thể làm tăng tác động nếu xử lý không đúng kỳ vọng.

Ví dụ người học điền thông tin sức khỏe để yêu cầu hỗ trợ tiếp cận khóa học. Thông báo nên nêu **vì sao cần, ai trong tổ chức được biết, có chuyển cho nhà cung cấp không, giới hạn dùng, thời hạn và quyền liên quan**. Bộ phận tổ chức lớp có thể chỉ cần biết phải bật phụ đề hoặc chuẩn bị hỗ trợ, không cần toàn bộ bệnh án.

### 21.1. Không chỉ gắn nhãn “nhạy cảm” rồi dừng

Phải phân loại đúng theo luật áp dụng, xác định điều kiện đặc biệt khi có, bảo vệ thông tin và thiết kế **minh bạch có ngữ cảnh**. Không nên yêu cầu mọi người học cung cấp thông tin sức khỏe trong biểu mẫu đăng ký chung chỉ vì có tính năng hỗ trợ cá biệt.

### 21.2. Trẻ em

Thông tin cần dễ hiểu, phù hợp độ tuổi, có biện pháp cho người đại diện khi luật yêu cầu và không tạo áp lực lựa chọn. Việc cha mẹ được xem hay quyết định thay phụ thuộc **quy định và bối cảnh cụ thể**, không tự động cho phép tiết lộ mọi nội dung riêng tư của trẻ.

## 22. Xây một hệ thống thông báo có thể duy trì

Một tài liệu viết xong rồi bỏ quên sẽ nhanh chóng lỗi thời. Cần biến transparency thành **một luồng công việc gắn với thay đổi sản phẩm**.

### 22.1. Transparency registry

Một bảng hoặc hệ thống quản lý nội bộ có thể lưu:

| Thành phần | Ý nghĩa |
| --- | --- |
| Purpose ID | Mục đích được đặt tên ổn định, mô tả cụ thể |
| Data categories | Nhóm dữ liệu và nguồn |
| Processing activity | Thu, lưu, phân tích, chia sẻ, xóa |
| Legal basis and conditions | Căn cứ/điều kiện được đánh giá theo luật áp dụng |
| Controllers/processors | Chủ thể trách nhiệm và vai trò bên nhận |
| Recipient groups | Danh sách bên nhận và subprocessor hiện hành |
| Locations/transfers | Nơi lưu, truy cập và điều kiện chuyển |
| Retention criteria | Thời hạn hoặc tiêu chí |
| Rights/choices | Cách thực thi và đầu mối |
| Notice section | Mục/phiên bản thông báo tương ứng |
| Owner/approval | Chủ hệ thống, pháp chế/privacy, thời điểm phê duyệt |
| Review triggers | Sự kiện phải đánh giá lại |
| Evidence | Cấu hình, sơ đồ luồng, hợp đồng, kết quả kiểm thử |

### 22.2. Mẫu dữ liệu quản trị

~~~yaml
# Mẫu học tập, không phải cấu trúc pháp lý bắt buộc.
activity_id: optional_learning_recommendations
owner: learning_product
purpose: recommend_relevant_lessons
data_subjects:
  - learners_who_use_feature
data_categories:
  - completed_lesson_ids
  - explicitly_selected_topics
data_sources:
  - learning_progress_store
  - user_preferences
legal_basis_and_conditions: requires_documented_assessment
recipients:
  - name: approved_recommendation_processor_if_used
    role: verify_actual_contract_and_processing
retention: approved_purpose_specific_schedule
choices_and_rights: documented_in_privacy_center
notice:
  section_id: learning_recommendations
  version: notice_v3
  published_channels:
    - feature_context
    - privacy_center
review_triggers:
  - new_personal_data_field
  - new_processing_purpose
  - new_ai_service_or_vendor
  - changed_retention_or_country
  - changes_to_user_rights_flow
evidence:
  - data_flow_review
  - sdk_payload_validation
  - change_approval
~~~

Các giá trị “requires_documented_assessment” hoặc “verify_actual_contract_and_processing” là **điểm chưa hoàn thành trong mẫu**, không phải câu được phép để nguyên khi phát hành tính năng. Hồ sơ thật phải trỏ đến kết luận và chứng cứ đã được duyệt.

### 22.3. Không dùng registry thay thế văn bản cho người dùng

Registry là công cụ nội bộ để **bảo đảm thông báo đúng**. Nó có thể chi tiết về field, cluster, legal basis và luồng kỹ thuật; người dùng cần bản giải thích rõ, phù hợp ngữ cảnh, không phải một file YAML thô.

## 23. Quy trình thay đổi và duy trì tính minh bạch

Một feature mới hoặc thay đổi vendor có thể làm thông báo cũ sai. Nên có **gates** trong quy trình phát hành:

~~~mermaid
flowchart TD
    A[Đề xuất thay đổi tính năng/SDK/bên nhận] --> B[Đánh giá thay đổi dữ liệu, mục đích và nguồn]
    B --> C[Đánh giá cơ sở, điều kiện và quyền]
    C --> D[Đối chiếu thông báo hiện hành]
    D --> E{Thông tin còn đầy đủ và đúng?}
    E -->|Không| F[Cập nhật nội dung, kênh và thời điểm thông báo]
    F --> G[Kiểm thử UX, quyền và luồng dữ liệu]
    E -->|Có| G
    G --> H{Đáp ứng kiểm soát và điều kiện phát hành?}
    H -->|Chưa| I[Điều chỉnh hoặc tạm dừng]
    I --> B
    H -->|Có| J[Phát hành và lưu chứng cứ]
    J --> K[Theo dõi sự thay đổi thực tế]
~~~

### 23.1. Các sự kiện kích hoạt đánh giá lại

- Thêm mục đích xử lý hoặc dùng dữ liệu cho mục đích thứ cấp.
- Thêm nhóm dữ liệu hoặc dữ liệu suy luận.
- Bật tính năng AI, profiling hoặc quyết định tự động.
- Bật SDK mới, đổi cấu hình tự động ghi nhận.
- Thêm hoặc thay nhà cung cấp, subprocessor hay bên nhận độc lập.
- Thay vị trí lưu/truy cập dữ liệu hoặc điều kiện chuyển quốc tế.
- Thay lịch lưu giữ, cách xóa hoặc chính sách sao lưu.
- Thay căn cứ pháp lý hoặc cơ chế lấy/rút đồng ý.
- Phát hiện payload thực khác thông báo.
- Sửa luồng thực hiện quyền hoặc thông tin liên hệ.
- Cập nhật pháp luật làm thay đổi nghĩa vụ thông báo.

### 23.2. Version và lịch sử

Một thông báo nên có **phiên bản, ngày hiệu lực và lịch sử thay đổi có ý nghĩa**. Điều này hỗ trợ truy vết thông tin đã hiển thị tại một thời điểm, đặc biệt với hoạt động dựa trên đồng ý. Không nên tự cho rằng việc đăng phiên bản mới là bằng chứng người dùng đã đồng ý với mục đích mới.

### 23.3. Thông báo thay đổi không thay thế phê duyệt xử lý

Nếu mục đích hoặc điều kiện xử lý yêu cầu sự đồng ý mới, việc gửi email “chúng tôi đã cập nhật chính sách” không tự tạo sự đồng ý đó. Ngược lại, nếu cơ sở khác áp dụng, tổ chức vẫn phải đáp ứng minh bạch phù hợp nhưng không nên gắn một checkbox đồng ý chỉ để hợp thức hóa.

## 24. Phối hợp trách nhiệm giữa các nhóm

Transparency là trách nhiệm liên chức năng. Nội dung của nhóm pháp lý có thể đúng trên giấy nhưng sai với SDK và hệ thống, trong khi nhóm kỹ thuật biết luồng dữ liệu nhưng chưa mô tả phù hợp với người dùng.

| Hoạt động | Sản phẩm | Kỹ thuật/data | Privacy/pháp lý | Nhà cung cấp | Hỗ trợ |
| --- | --- | --- | --- | --- | --- |
| Định nghĩa mục đích | Chủ trì mô tả nhu cầu | Đánh giá dữ liệu cần | Xem căn cứ và điều kiện | Cung cấp mô tả chức năng khi liên quan | Góp ý từ câu hỏi thực tế |
| Lập data flow | Phối hợp | Chủ trì kỹ thuật | Kiểm tra phạm vi và vai trò | Xác nhận trường/đích nhận | Chỉ ra công cụ phụ |
| Soạn thông báo | Viết ngôn ngữ người dùng | Xác minh tính đúng | Chủ trì nghĩa vụ/phê duyệt pháp lý | Xác minh mô tả xử lý | Kiểm tra dễ hiểu |
| Thiết kế giao diện | Chủ trì | Triển khai | Kiểm tra quyền/lựa chọn | Hỗ trợ API | Cung cấp kênh hỗ trợ |
| Kiểm thử hành vi | Quyết định tiêu chí UX | Kiểm tra payload, API, SDK, retention | Đánh giá thiếu sót | Chứng cứ/điều khoản | Kiểm tra câu hỏi và khiếu nại |
| Duy trì cập nhật | Owner tính năng | Theo dõi thay đổi | Rà soát khi cần | Thông báo thay đổi dịch vụ | Phản hồi điểm khó hiểu |

Bảng là ví dụ phối hợp, không áp một mô hình tổ chức bắt buộc. **Một owner rõ ràng** cần chịu trách nhiệm quyết định phiên bản thông báo nào đang đúng cho từng hoạt động.

### 24.1. Controller chịu trách nhiệm giải trình

Trong cấu trúc GDPR điển hình, controller có trách nhiệm chính với thông tin phải cung cấp theo Điều 13/14; processor hỗ trợ bằng thông tin và nghĩa vụ phù hợp. Khi có các controller độc lập hoặc cùng kiểm soát, vai trò và cách thực hiện nghĩa vụ cần được xác định theo luật. Không thể giả định hợp đồng processor đã giải quyết mọi nghĩa vụ minh bạch với cá nhân.

## 25. Đo lường minh bạch: không chỉ kiểm tra đã đăng chính sách

Một bài privacy notice dài có thể đúng hình thức nhưng không ai tìm được hoặc đọc hiểu. Cần đo **tính chính xác, khả năng tìm thấy, mức hiểu và hiệu lực của lựa chọn/quyền**.

| Chỉ tiêu | Cách đánh giá | Rủi ro cần tránh |
| --- | --- | --- |
| Độ bao phủ hoạt động | Tỷ lệ purpose trong data inventory có mục thông báo | Đếm đủ mục nhưng bỏ qua luồng SDK thực tế |
| Độ chính xác | Đối chiếu trường/đích thu thực với thông báo | Chỉ dựa vào tài liệu nhà cung cấp |
| Khả năng tìm thấy | Người thử có tìm nơi xem thông tin không? | Chỉ đo lượt click mà không xem kết quả |
| Hiểu đúng | Hỏi người dùng dữ liệu dùng để làm gì, gửi cho ai, giữ bao lâu | Câu hỏi định hướng dễ tạo trả lời “đúng” giả |
| Khả năng truy cập | Kiểm thử bàn phím, screen reader, mobile, đa ngôn ngữ | Chỉ xem ảnh chụp giao diện |
| Tỷ lệ thực hiện quyền | Đo hành trình yêu cầu quyền hoàn thành | Không dùng chỉ số để hạn chế quyền |
| Thời gian cập nhật | Độ trễ từ thay đổi hệ thống đến cập nhật thông báo | Tối ưu tốc độ nhưng bỏ qua tính chính xác |
| Số mâu thuẫn phát hiện | Payload/SDK/vendor khác với nội dung thông báo | Che giấu sai lệch để chỉ số đẹp |
| Phản hồi hỗ trợ | Những câu hỏi người dùng lặp lại nhiều | Diễn giải sai rằng câu hỏi là lỗi của người dùng |

**Lưu ý:** Công cụ phân tích mức độ người dùng đọc thông báo cũng có thể xử lý dữ liệu cá nhân. Không nên triển khai tracking xâm nhập chỉ để chứng minh transparency. Khi có thể, sử dụng **thử nghiệm có kiểm soát, khảo sát tự nguyện, kiểm thử khả năng sử dụng và số liệu tổng hợp**.

## 26. Những trường hợp khó và cách tránh suy luận máy móc

### 26.1. Minh bạch và bí mật điều tra

Một số hoạt động bảo mật, chống gian lận hoặc điều tra có thể có điều kiện, giới hạn hoặc ngoại lệ thông tin theo luật. Tổ chức vẫn cần xác định căn cứ và phạm vi, không tự nói “chúng tôi làm bảo mật nên không cần thông báo điều gì”.

### 26.2. Thu từ nguồn thứ ba không có phương thức liên lạc

Có thể phải đánh giá ngoại lệ theo luật và các biện pháp thay thế thích hợp. Không có email không tự động cho phép bỏ nghĩa vụ thông tin; cũng không nhất thiết phải thu email mới chỉ để gửi thông báo nếu điều đó gây thêm xử lý không cần thiết. Cần giải pháp phù hợp pháp luật và hoàn cảnh.

### 26.3. Dữ liệu trong backup và log

Không nên khẳng định cá nhân không có dữ liệu trong hệ thống chỉ vì bản ghi đã xóa khỏi bảng chính. Thông báo và cơ chế quyền phải phản ánh khả năng tồn tại ở log, lưu trữ dự phòng và các bản sao, với giới hạn pháp lý/kỹ thuật được đánh giá.

### 26.4. Minh bạch có thể xung đột với quá tải thông tin

Danh sách hàng trăm trường kỹ thuật hoặc subprocessor có thể gây khó hiểu nếu trình bày trên màn hình nhỏ. Nên dùng phân tầng và nhóm có ý nghĩa, **nhưng không làm mất những thông tin quan trọng** hoặc tạo cách diễn đạt gây hiểu nhầm.

### 26.5. Người dùng không đồng ý không có nghĩa minh bạch biến mất

Với hoạt động xử lý dựa trên hợp đồng, nghĩa vụ hoặc căn cứ khác, tổ chức vẫn có thể phải cung cấp thông tin. Không biến một checkbox “Tôi đã đọc” thành điều kiện thay cho các nghĩa vụ thực chất.

### 26.6. “Tất cả dữ liệu đều được ẩn danh” cần bằng chứng

Dữ liệu pseudonymized, hash email hoặc ID thiết bị có thể vẫn liên kết với cá nhân. Không nên dùng nhãn “ẩn danh” trong thông báo khi chưa đánh giá khả năng tái nhận dạng theo bối cảnh và công nghệ.

## 27. Tình huống xuyên suốt: nền tảng học thêm công cụ phân tích và AI

### 27.1. Bối cảnh

Nền tảng giả định **Học Sáng** thu email để đăng nhập, mã khóa và tiến độ để tiếp tục bài, log kỹ thuật để khắc phục lỗi. Đội sản phẩm đề xuất:

1. Bật SDK phân tích trên web/mobile.
2. Dùng lịch sử đã hoàn thành để cá nhân hóa gợi ý.
3. Cho phép người học nhập câu hỏi vào trợ lý AI.
4. Chuyển dữ liệu cần thiết đến một nhà cung cấp gửi thư mới.
5. Thay chính sách giữ một số sự kiện analytics trong thời gian dài hơn.

Thông báo hiện tại chỉ viết: “Chúng tôi sử dụng dữ liệu để cung cấp và cải thiện dịch vụ.”

### 27.2. Những khoảng trống cần phát hiện

| Đề xuất | Thông tin người học cần hiểu | Việc cần xác minh nội bộ |
| --- | --- | --- |
| SDK phân tích | Sự kiện nào, mục đích nào, bên nhận nào, lựa chọn ra sao | Payload browser/mobile, quyền, vendor, mục đích thứ cấp |
| Gợi ý cá nhân hóa | Dữ liệu đầu vào, mục đích, hệ quả/lựa chọn liên quan | Hồ sơ suy luận, căn cứ xử lý, retention |
| AI hỗ trợ | Nội dung chat, lưu hội thoại, nhà cung cấp, dùng lại dữ liệu | Hợp đồng, cài đặt training, log và subprocessor |
| Đổi dịch vụ gửi thư | Loại dữ liệu và bên nhận, vai trò và phạm vi | Data flow, DPA, vị trí xử lý và yêu cầu quyền |
| Tăng thời hạn lưu | Thời hạn/tiêu chí mới và tác động quyền | Sự cần thiết, lịch retention, backup, PIA nếu cần |

### 27.3. Viết thông tin theo từng mục đích

**Thông báo tại trang gợi ý:**

> “Khi bạn bật gợi ý học tập, hệ thống sử dụng các bài bạn hoàn thành và chủ đề bạn chọn để đề xuất bài tiếp theo. Bạn có thể xem hoặc thay đổi lựa chọn trong Cài đặt quyền riêng tư. Các thông tin về căn cứ xử lý, thời hạn và bên nhận được trình bày trong Thông báo quyền riêng tư.”

**Thông báo tại trợ lý AI:**

> “Nội dung bạn nhập sẽ được xử lý để tạo câu trả lời cho yêu cầu hiện tại. Không nhập mật khẩu hoặc thông tin nhạy cảm không cần thiết. Xem mục Trợ lý AI để biết dữ liệu được lưu, bên nhận và những lựa chọn áp dụng.”

Đây là **mẫu có điều kiện**; không được dùng như tuyên bố thật nếu SDK tiếp tục xử lý khi đã tắt, nhà cung cấp AI còn dùng dữ liệu để huấn luyện ngoài phạm vi, hoặc thời hạn/bên nhận chưa được xác định.

### 27.4. Lập bản đồ dữ liệu

~~~mermaid
flowchart TD
    A[Người học] --> B[Web/mobile]
    B --> C[(Hồ sơ tài khoản)]
    B --> D[(Kho tiến độ)]
    B --> E[SDK phân tích nếu đủ điều kiện]
    B --> F[Trợ lý AI khi người học sử dụng]
    C --> G[Dịch vụ email]
    D --> H[Pipeline gợi ý nếu đủ điều kiện]
    B --> I[Log kỹ thuật giới hạn trường]
    E --> J[Nhà cung cấp phân tích]
    F --> K[Nhà cung cấp AI nếu có]
~~~

Với mỗi cạnh, đội kỹ thuật cần ghi **nhóm dữ liệu, vị trí, vai trò bên nhận, mục đích, thời hạn, điều kiện và kênh thực hiện quyền**. Đây là cơ sở để xác nhận thông báo không bỏ sót một dịch vụ.

### 27.5. Quyết định triển khai

- Không bật SDK mới khi chưa kiểm tra dữ liệu thực nhận, mục đích, bên nhận và điều kiện.
- Không dùng lịch sử học cho profiling chỉ vì dữ liệu đã có sẵn.
- Không tuyên bố AI không dùng dữ liệu để training khi chưa xác minh hợp đồng và cấu hình.
- Không hứa xóa tức thì mọi bản sao khi backend/backup còn quy trình riêng.
- Cập nhật thông báo đúng thời điểm và theo nghĩa vụ, đồng thời xử lý các điều kiện phê duyệt riêng.
- Kiểm thử người dùng có thể tìm, hiểu và thực hiện lựa chọn/quyền như được mô tả.

### 27.6. Kịch bản kiểm thử

**Kiểm thử A – Đọc hiểu:** Một người học chưa biết kỹ thuật phải xác định được những hoạt động nào dùng lịch sử học, có bên nhận nào và cách tắt tính năng tùy chọn.

**Kiểm thử B – Luồng thật:** Dùng dữ liệu giả lập, kiểm tra request browser, SDK, backend và AI provider; so sánh với thông báo.

**Kiểm thử C – Rút lựa chọn:** Người học tắt phân tích tùy chọn; xác minh script, hàng đợi, gửi sự kiện và bên nhận được điều phối đúng điều kiện.

**Kiểm thử D – Yêu cầu truy cập:** Hệ thống chỉ ra những tập dữ liệu liên quan, bao gồm dữ liệu suy luận và bên nhận, với các giới hạn hợp lệ.

**Kiểm thử E – Vendor update:** Nhà cung cấp thêm vùng lưu hoặc thay subprocessor. Hệ thống phát hiện điểm thay đổi và đánh giá nghĩa vụ cập nhật thông tin.

**Kiểm thử F – Thay thời hạn:** Khi lịch lưu thay đổi, thông báo, data inventory, TTL và chính sách backup phải được rà soát đồng bộ.

## 28. Mẫu cấu trúc privacy notice cho sản phẩm học trực tuyến

Dưới đây là **dàn ý triển khai**, không phải văn bản pháp lý hoàn chỉnh:

### 28.1. Ai chịu trách nhiệm?

- Tên tổ chức/controller hoặc các bên tương ứng.
- Thông tin liên hệ, DPO/đại diện khi có nghĩa vụ liên quan.
- Cách liên hệ để hỏi hoặc thực hiện quyền.

### 28.2. Dữ liệu, nguồn và mục đích

Với mỗi mục đích, có bảng:

| Mục đích | Nhóm dữ liệu và nguồn | Căn cứ/điều kiện | Bên nhận | Lưu giữ/tiêu chí | Quyền/lựa chọn |
| --- | --- | --- | --- | --- | --- |
| Cung cấp tài khoản | Điền dữ liệu thực | Điền kết luận thực | Điền bên nhận thực | Điền lịch thực | Điền đường xử lý thực |
| Lưu tiến độ | Điền dữ liệu thực | Điền kết luận thực | Điền bên nhận thực | Điền lịch thực | Điền đường xử lý thực |
| An toàn và sửa lỗi | Điền dữ liệu thực | Điền kết luận thực | Điền bên nhận thực | Điền lịch thực | Điền đường xử lý thực |
| Tính năng tùy chọn | Điền dữ liệu thực | Điền kết luận thực | Điền bên nhận thực | Điền lịch thực | Điền đường xử lý thực |

### 28.3. Chia sẻ và nơi xử lý

- Nhóm người nhận/processor/controller độc lập, theo nghĩa vụ.
- Chuyển dữ liệu quốc tế và cơ chế bảo vệ nếu có yêu cầu.
- Các hoạt động khác với mục đích ban đầu, nếu có.

### 28.4. Quyền, lưu giữ và thay đổi

- Thời hạn hoặc tiêu chí lưu giữ theo từng nhóm mục đích.
- Quyền, cách yêu cầu, cách rút đồng ý/phản đối khi áp dụng.
- Hậu quả của việc không cung cấp dữ liệu bắt buộc, nếu có.
- Quyết định tự động/profiling thuộc phạm vi yêu cầu thông tin, nếu có.
- Cách thông báo thay đổi và ngày/phiên bản hiện hành.

**Không phát hành** tài liệu còn những placeholder như “Điền kết luận thực”. Trước phát hành phải thay bằng thông tin đã được xác minh và phê duyệt.

## 29. Checklist rà soát transparency trước khi phát hành

### A. Độ chính xác và đầy đủ

- [ ] Data inventory và bản đồ luồng đã phản ánh cả web/mobile, API, SDK, log, AI, nhà cung cấp và backup.
- [ ] Mỗi mục đích có mô tả cụ thể, không chỉ “cải thiện trải nghiệm”.
- [ ] Nhóm dữ liệu, nguồn, xử lý thứ cấp và dữ liệu suy luận liên quan đã được xem xét.
- [ ] Căn cứ/điều kiện xử lý phù hợp với thực tế, không chỉ là lựa chọn trong biểu mẫu.
- [ ] Có thông tin về controller/đầu mối/DPO khi áp dụng.
- [ ] Bên nhận/nhóm người nhận, vai trò và chuyển dữ liệu quốc tế được mô tả phù hợp.
- [ ] Thời hạn lưu hoặc tiêu chí xác định cụ thể, khớp cấu hình thực.
- [ ] Những quyền và cách thực hiện có kênh hoạt động.
- [ ] Nghĩa vụ đặc thù với thu gián tiếp và quyết định tự động được kiểm tra khi liên quan.

### B. Thiết kế người dùng

- [ ] Có lớp tóm tắt ở những điểm tương tác cần thiết.
- [ ] Tài liệu đầy đủ dễ truy cập và liên kết từ giao diện liên quan.
- [ ] Ngôn ngữ đơn giản, không né thông tin quan trọng.
- [ ] Tránh câu tuyệt đối hoặc hứa điều hệ thống không thể thực hiện.
- [ ] Có khả năng tiếp cận cho người dùng khuyết tật và thiết bị nhỏ.
- [ ] Ngôn ngữ/độ tuổi phù hợp, đặc biệt khi có trẻ em.
- [ ] Lựa chọn và quyền phù hợp với cách xử lý thực tế.
- [ ] Thông báo không bị dùng thay cho căn cứ xử lý hoặc một sự đồng ý hợp lệ cần thiết.

### C. Vận hành và kiểm chứng

- [ ] Có owner cho từng thông báo và từng mục đích.
- [ ] Đã kiểm thử payload dữ liệu và bên nhận thực tế.
- [ ] Đã kiểm thử cài đặt privacy, rút đồng ý, yêu cầu quyền và xóa theo phạm vi.
- [ ] Có version và hồ sơ thay đổi.
- [ ] Có quy trình kích hoạt review khi thêm SDK/AI/vendor hoặc đổi retention.
- [ ] Đã sàng lọc nhu cầu PIA/DPIA cho hoạt động rủi ro.
- [ ] Có kênh tiếp nhận phản hồi người dùng về thông báo.
- [ ] Có kế hoạch khắc phục nếu phát hiện văn bản không khớp sản phẩm.

## 30. Những hiểu lầm phổ biến

| Nhận định | Cách hiểu đúng |
| --- | --- |
| “Có privacy policy dài là đã minh bạch.” | Cần dễ hiểu, dễ tìm, đúng hoạt động và được cập nhật. |
| “Minh bạch nghĩa là xin đồng ý cho mọi thứ.” | Minh bạch và căn cứ xử lý là hai yêu cầu liên quan nhưng khác nhau. |
| “Chỉ cần ghi chung dữ liệu được cải thiện dịch vụ.” | Mục đích phải đủ cụ thể để người dùng hiểu cách dùng và quyền. |
| “Chỉ phải thông báo dữ liệu người dùng tự nhập.” | Có thể còn dữ liệu tự động, gián tiếp và suy luận. |
| “Dữ liệu do đối tác gửi thì đối tác lo toàn bộ.” | Phải xác định nghĩa vụ từng bên theo hoạt động và luật áp dụng. |
| “Đã có DPA với nhà cung cấp là đủ.” | DPA không thay nghĩa vụ thông tin cho cá nhân. |
| “Chỉ lưu tại máy chủ nội địa nên không có truy cập ngoài nước.” | Support, backup, subprocessor và SDK có thể tạo luồng khác. |
| “Bỏ tên là đã ẩn danh.” | ID, IP, hash và dữ liệu kết hợp có thể vẫn liên kết cá nhân. |
| “Thông báo thay đổi là đã có quyền dùng cho mục đích mới.” | Vẫn phải có cơ sở, điều kiện và các bước cần thiết khác. |
| “Dễ hiểu thì không cần chi tiết.” | Phân tầng để cung cấp cả tóm tắt và đầy đủ khi luật yêu cầu. |
| “Giải thích AI chỉ là nêu tên mô hình.” | Cần xem mục đích, dữ liệu, hậu quả, quyền và mức thông tin về logic khi áp dụng. |
| “Không có quyết định tự động đáng kể nên khỏi thông báo gì về AI.” | Minh bạch chung vẫn có thể cần cho hoạt động xử lý dữ liệu liên quan. |
| “Rút đồng ý sẽ xóa được mọi dữ liệu ngay.” | Cần phân biệt dừng xử lý, xóa, retention và ngoại lệ. |
| “Một lần đăng thông báo là không cần bảo trì.” | Mục đích, nhà cung cấp, SDK và luật có thể thay đổi. |
| “Cứ đưa hết thuật ngữ vào thông báo là đủ.” | Người dùng phải có khả năng tìm và hiểu nội dung quan trọng. |
| “Công bố toàn bộ chi tiết bảo mật là yêu cầu bắt buộc của transparency.” | Cần cung cấp thông tin có ý nghĩa theo luật mà không gây lộ bí mật không cần thiết. |

## 31. Câu hỏi tự kiểm tra

**Câu 1.** Privacy notice nói “thu dữ liệu để cải thiện dịch vụ”, nhưng SDK gửi IP và lịch sử bài học cho bên ngoài. Vì sao có vấn đề?

**Gợi ý:** Mục đích và bên nhận chưa được mô tả đủ rõ; thông báo không khớp luồng thực tế. Cần data mapping, đánh giá căn cứ/điều kiện và cập nhật thông tin phù hợp.

**Câu 2.** Tổ chức nhận email người học qua đối tác thay vì người học tự nhập. Với GDPR, cần xem điều khoản nào về thông tin và nội dung nguồn?

**Gợi ý:** Điều 14; xem các nhóm dữ liệu, nguồn, thời điểm cung cấp thông tin và ngoại lệ có điều kiện.

**Câu 3.** Theo GDPR Điều 14(3), có phải luôn được chờ một tháng rồi mới thông báo dù tổ chức đã liên hệ hoặc tiết lộ dữ liệu cho bên khác trước đó?

**Gợi ý:** Không. Có các mốc liên quan tới lần liên hệ đầu tiên hoặc lần tiết lộ đầu tiên theo điều kiện của khoản.

**Câu 4.** Một hoạt động dựa trên hợp đồng, không phải đồng ý. Có thể bỏ phần thông báo cho cá nhân không?

**Gợi ý:** Không mặc định. Minh bạch và cơ sở xử lý là các yêu cầu khác nhau.

**Câu 5.** Vì sao một thông báo lớp đầu ngắn có thể tốt nhưng vẫn không đủ?

**Gợi ý:** Nó giúp hiểu theo ngữ cảnh nhưng phải liên kết nội dung đầy đủ; không được che giấu mục đích hoặc rủi ro quan trọng.

**Câu 6.** Một nền tảng dùng AI gợi ý bài học. Có phải mọi gợi ý đều là quyết định thuộc Điều 22 GDPR không?

**Gợi ý:** Không. Cần đánh giá phạm vi và điều kiện của Điều 22; minh bạch chung vẫn liên quan.

**Câu 7.** Nút “tắt phân tích” đã đổi giao diện nhưng SDK vẫn gửi sự kiện. Đây chỉ là lỗi UI hay còn vấn đề minh bạch?

**Gợi ý:** Cả thực thi quyền/lựa chọn lẫn tính đúng của thông tin đã cung cấp đều có thể bị ảnh hưởng.

**Câu 8.** Sau khi thay nhà cung cấp email, tổ chức chỉ sửa tên trong nội bộ. Những thông tin nào cần đánh giá lại?

**Gợi ý:** Vai trò bên nhận, trường dữ liệu, địa điểm xử lý, hợp đồng, thời hạn, quyền và nghĩa vụ cập nhật thông báo theo luật áp dụng.

**Câu 9.** “Dữ liệu được giữ bao lâu là cần thiết” có phải luôn đủ?

**Gợi ý:** Không. Theo bối cảnh cần đưa thời hạn hoặc tiêu chí xác định đủ rõ, đối chiếu chính sách và hệ thống thực tế.

**Câu 10.** Một người yêu cầu xóa dữ liệu nhưng còn bản sao trong backup. Có nên trả lời “mọi thứ đã xóa ngay” không?

**Gợi ý:** Không khi chưa có bằng chứng. Phải phân biệt kho chính, backup, ngoại lệ hợp lệ, thời hạn và cách phản hồi đúng.

## 32. Bài tập tình huống: kiểm toán transparency trước khi ra mắt

**Bối cảnh:** Nền tảng đào tạo giả định **LearnBridge** cung cấp tài khoản, lưu tiến độ, phân tích hành vi, gợi ý AI và hệ thống hỗ trợ học viên. Thông báo hiện tại chỉ có một đoạn nói “chúng tôi sử dụng thông tin nhằm cá nhân hóa và tối ưu dịch vụ”. Đội kỹ thuật chuẩn bị ra mắt phiên bản mới có:

- SDK web đo sự kiện xem bài, IP, thiết bị và URL.
- Nhà cung cấp email tại một quốc gia khác.
- Mô hình AI dự báo khả năng bỏ học dựa trên lịch sử tương tác.
- Một trường thông tin hỗ trợ sức khỏe do người học tự nhập khi cần.
- Kho log và bản sao lưu có thời hạn khác nhau.
- Bảng quản trị cho người học rút phân tích tùy chọn và yêu cầu xóa.

**Yêu cầu thực hiện:**

1. **Inventory:** liệt kê tất cả nhóm dữ liệu, kể cả dữ liệu suy luận, IP và metadata tự động.
2. **Mục đích:** phân biệt cung cấp tài khoản, lưu tiến độ, an toàn, phân tích, AI, hỗ trợ sức khỏe và tiếp thị nếu có.
3. **Cơ sở/điều kiện:** xác định cần đánh giá điều gì cho mỗi mục đích theo luật áp dụng, không gán đồng ý cho mọi hoạt động.
4. **Nguồn:** dữ liệu trực tiếp, tự động và gián tiếp khác nhau ở đâu; GDPR Điều 13/14 có thể liên quan thế nào?
5. **Data flow:** vẽ sơ đồ ứng dụng, SDK, backend, warehouse, AI, ESP, log, backup và nhà xử lý phụ.
6. **Bên nhận và chuyển:** chỉ ra ai quyết định mục đích, ai xử lý thay mặt và vùng lưu/truy cập liên quan.
7. **Retention:** lập thời hạn hoặc tiêu chí cho từng nhóm; xác định ngoại lệ và bản sao.
8. **Thông báo phân tầng:** soạn lớp 1 cho tính năng AI, lớp 2 cho phân tích và cấu trúc notice đầy đủ.
9. **UX và quyền:** thiết kế nơi thay đổi lựa chọn, yêu cầu quyền, xem chính sách và xác minh trạng thái thực tế.
10. **Giải thích AI:** mô tả bản chất dự đoán, sử dụng kết quả, tác động và nghĩa vụ thông tin riêng có thể áp dụng.
11. **Kiểm thử:** đề xuất cách phát hiện mâu thuẫn giữa thông báo và SDK/payload/hệ thống hạ nguồn.
12. **Quản trị:** chỉ rõ ai phê duyệt nội dung, sự kiện kích hoạt cập nhật, phiên bản và chứng cứ.
13. **PIA/DPIA:** xác định rủi ro cao với người học và biện pháp giảm thiểu; xét nhu cầu đánh giá chính thức.

**Tiêu chí đạt:** Bài làm cần chứng minh thông báo **đúng dữ liệu và luồng thực tế**, trình bày đủ rõ cho người học, phân biệt minh bạch với đồng ý, phản ánh được sử dụng dữ liệu thứ cấp và dữ liệu suy luận, có lộ trình quyền và khả năng cập nhật khi hệ thống thay đổi. Không chỉ nộp một bản privacy notice dài nhưng thiếu đối chiếu kỹ thuật và pháp lý.

## 33. Ghi nhớ

**Minh bạch trong hoạt động xử lý** là khả năng một cá nhân hiểu **ai đang xử lý dữ liệu về họ, dữ liệu nào, từ đâu, vì mục đích và căn cứ nào, chuyển cho ai, tồn tại bao lâu và họ có thể thực hiện quyền như thế nào**. Minh bạch phải được xây trên **bản đồ dữ liệu thật**, không phải văn bản mẫu viết tách khỏi kiến trúc.

Những công cụ cốt lõi gồm **thông báo rõ ràng và phân tầng, giải thích đúng ngữ cảnh, data inventory, quy trình kiểm tra thay đổi, kiểm thử luồng SDK/nhà cung cấp, thiết kế quyền và bằng chứng giải trình**. Bảo vệ quyền riêng tư yêu cầu thông báo đủ rõ nhưng còn phải **giảm thu thập, giới hạn mục đích, kiểm soát chia sẻ, lưu giữ/xóa và đánh giá tác động**. Một lời giải thích hay không thể thay thế một hoạt động xử lý được thiết kế và vận hành đúng.
