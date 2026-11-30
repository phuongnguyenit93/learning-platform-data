# Kiểm tra trải nghiệm đọc thông báo

**Chương:** Minh bạch và giải thích  
**Module:** SECURITY_DATA_PROTECTION_PRIVACY — bảo vệ quyền riêng tư xuyên suốt vòng đời dữ liệu cá nhân: xác định mục đích, giảm thu thập, thông báo minh bạch, thực hiện quyền của chủ thể dữ liệu, Privacy by Design, quản lý chia sẻ, lưu giữ, xóa dữ liệu và đánh giá tác động quyền riêng tư.

Một nền tảng học trực tuyến có trang “Thông báo quyền riêng tư” dài 12 màn hình, đầy đủ đường dẫn ở cuối website. Nhóm phát triển cho rằng người học “đã được thông báo” vì có một checkbox xác nhận. Nhưng khi được hỏi dữ liệu tiến độ học có được gửi cho quản trị viên doanh nghiệp hay không, phần lớn người thử nghiệm không tìm được câu trả lời; một số còn tưởng bấm “Đọc thông báo” là đồng ý nhận quảng cáo. **Thông báo tồn tại không đồng nghĩa người dùng có trải nghiệm minh bạch.**

**Kiểm tra trải nghiệm đọc thông báo** là quá trình đánh giá bằng quan sát, bài tập và bằng chứng xem những người liên quan có thể **tìm thấy thông báo đúng lúc, đọc và hiểu thông tin quan trọng, phân biệt các lựa chọn, dự đoán đúng hệ quả, và thực hiện quyền phù hợp** hay không. Kiểm tra cũng phải đối chiếu nội dung với hoạt động dữ liệu thực tế; một trang viết dễ hiểu nhưng giải thích sai cách xử lý vẫn thất bại.

> **Giới hạn:** Kết quả usability test không thay thế rà soát pháp lý. Thành phần bắt buộc, thời điểm thông báo, điều kiện đồng ý, thời hạn xử lý quyền và yêu cầu tiếp cận có thể khác nhau theo luật, đối tượng và kênh. Các ngưỡng và số liệu ví dụ trong bài chỉ dùng cho thực hành, **không phải mức đạt chuẩn pháp luật**. Không xem việc người dùng bấm “Đã đọc” hay vượt một bài kiểm tra hiểu là sự đồng ý hợp lệ với mọi mục đích.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vì sao **độ dễ đọc, khả năng tìm thấy, khả năng hiểu, tính chính xác và khả năng hành động** đều quan trọng với privacy notice.
2. Thiết kế nghiên cứu thử nghiệm thông báo theo **người dùng, ngữ cảnh, thời điểm và quyết định cụ thể**, không chỉ kiểm tra câu chữ trên một trang.
3. Xây dựng các bài tập đo khả năng tìm thông tin, **diễn đạt lại bằng lời của người đọc (teach-back)** và phân biệt thông báo với sự đồng ý.
4. Kết hợp kiểm thử định tính, định lượng, khả năng tiếp cận, hành vi giao diện và kiểm tra kỹ thuật.
5. Thu thập kết quả nghiên cứu với **dữ liệu tối thiểu**, bảo vệ thông tin người tham gia và tránh làm sai lệch phép đo.
6. Chuyển phát hiện thành thay đổi nội dung/UX có người phụ trách, kiểm tra lại và đặt điều kiện trước phát hành.

## 2. Tại sao kiểm thử thông báo khác kiểm tra chính tả?

Một thông báo có thể không mắc lỗi câu chữ nhưng vẫn không đáp ứng câu hỏi của cá nhân. Ví dụ:

- Thông tin **có trong văn bản nhưng khó tìm** vì đặt dưới tiêu đề “Thông tin khác”.
- Người dùng tìm được đoạn “chia sẻ dữ liệu” nhưng **hiểu sai** rằng mọi đối tác đều được dùng dữ liệu cho quảng cáo của riêng họ.
- Biểu mẫu nói “Chúng tôi sử dụng dữ liệu cho trải nghiệm của bạn” nhưng không cho biết **loại dữ liệu, mục đích hoặc bên nhận**.
- Thông báo dễ đọc trên desktop nhưng trên điện thoại **chữ nhỏ, liên kết khó bấm, lớp phủ không đóng được** hoặc mất nội dung khi phóng to.
- Người dùng hiểu nút “Chấp nhận thông báo” là **chấp nhận xử lý tùy chọn**, dù trang chỉ định ghi nhận việc đọc.
- Dữ liệu thực tế được gửi sang SDK phân tích **trước khi điều kiện cần thiết được đáp ứng**, trong khi trang thông báo nêu điều ngược lại.

Do đó, phải kiểm thử **trải nghiệm và hành vi**, không chỉ văn bản. Kiểm tra pháp lý, nội dung, kỹ thuật và nghiên cứu người dùng bổ sung cho nhau.

| Loại đánh giá | Trả lời câu hỏi | Không thể tự kết luận |
|---|---|---|
| **Rà soát nội dung/pháp lý** | Thông báo có đủ thông tin và đúng theo yêu cầu áp dụng? | Người đọc thực sự hiểu và tìm được thông tin. |
| **Kiểm thử khả dụng (usability)** | Người dùng có tìm, hiểu và làm được việc cần thiết? | Văn bản đã tuân thủ mọi nghĩa vụ pháp lý. |
| **Kiểm thử tiếp cận (accessibility)** | Người dùng với thiết bị, nhu cầu và công nghệ hỗ trợ khác nhau có tiếp cận và thao tác được? | Nội dung luôn đúng hay căn cứ xử lý phù hợp. |
| **Kiểm thử kỹ thuật** | Dữ liệu và lựa chọn trong hệ thống có khớp lời thông báo? | Người dùng hiểu được ý nghĩa giao diện. |
| **Đánh giá quyền riêng tư/tác động** | Mục đích, căn cứ, chia sẻ, lưu giữ và rủi ro có được kiểm soát? | Người dùng sẽ không hiểu nhầm một đoạn mô tả. |

**Kết luận thực hành:** “đã qua kiểm thử” chỉ có ý nghĩa khi biết **đã thử điều gì, bằng phương pháp nào, trên nhóm người nào và phát hiện gì**.

## 3. Xác định đối tượng cần kiểm tra và tình huống đọc

Không có một người dùng trung bình đại diện cho tất cả. Các nhóm có thể khác nhau về quyền được biết, ngôn ngữ, bối cảnh và khả năng đọc.

| Nhóm | Nhu cầu đọc điển hình | Ngữ cảnh cần kiểm thử |
|---|---|---|
| **Người học B2C** | Vì sao cần email? Có nhận quảng cáo không? Đóng tài khoản thì dữ liệu ra sao? | Đăng ký lần đầu, mua khóa, quản lý lựa chọn tiếp thị, yêu cầu xóa. |
| **Học viên B2B** | Nhà tuyển dụng/doanh nghiệp nhìn thấy dữ liệu học nào? | Nhận lời mời học, đăng nhập bằng tài khoản doanh nghiệp, xem báo cáo tiến độ. |
| **Quản trị viên chương trình B2B** | Báo cáo được phép gồm ai và những trường gì? | Xuất báo cáo theo chương trình, xem phạm vi tenant, đọc phần trách nhiệm các bên. |
| **Người dùng điện thoại** | Thông tin có dễ tìm, không bị che và thao tác ổn không? | Màn hình hẹp, mạng chậm, bàn phím ảo, phóng to. |
| **Người cần hỗ trợ tiếp cận** | Có đọc được bằng screen reader, điều hướng bàn phím, chữ phóng to hoặc cách diễn đạt đơn giản không? | Các kịch bản và công nghệ hỗ trợ thực tế của người tham gia. |
| **Người học trẻ tuổi/người đại diện nếu áp dụng** | Nội dung có phù hợp mức hiểu và quyền đại diện không? | Đăng ký/chia sẻ dữ liệu có yêu cầu bảo vệ riêng theo luật. |
| **Người yêu cầu quyền riêng tư** | Làm sao truy cập, chỉnh sửa, rút đồng ý hoặc yêu cầu xóa? | Trung tâm quyền riêng tư và phản hồi trạng thái yêu cầu. |
| **Nhân viên/đối tác** | Mục đích theo dõi an toàn, lưu hồ sơ hoặc chia sẻ được giải thích thế nào? | Onboarding nhân viên, ứng dụng nội bộ, quy trình nhà cung cấp. |

**Chọn mẫu theo tình huống, không chỉ theo nhân khẩu học.** Người từng dùng nền tảng và người mới có thể tìm thông báo khác nhau; người hiểu thuật ngữ kỹ thuật không đại diện cho người học phổ thông. Với B2B, nên thử cả học viên và người quản trị vì **mục tiêu đọc khác nhau**.

## 4. Năm câu hỏi cốt lõi người đọc cần trả lời được

Để chuyển tính minh bạch từ khẩu hiệu thành bài kiểm tra, xác định những câu hỏi theo **hoạt động dữ liệu thực sự**:

1. **Dữ liệu nào đang được xử lý?** Bao gồm dữ liệu tự nhập, tự động ghi, từ tổ chức khác và dữ liệu suy luận có liên quan.
2. **Vì mục đích nào?** Tách hoạt động cần cho tài khoản, tiến độ học, giao dịch, tiếp thị, phân tích hoặc AI nếu khác nhau thực chất.
3. **Ai được nhận hoặc truy cập dữ liệu?** Ví dụ dịch vụ hỗ trợ, đối tác email hoặc quản trị viên B2B trong phạm vi được xác định.
4. **Dữ liệu được giữ đến khi nào?** Thời hạn hoặc tiêu chí, mốc tính và ngoại lệ có căn cứ; tránh chỉ ghi “khi cần”.
5. **Tôi có thể làm gì?** Cách thay đổi lựa chọn, truy cập/sửa dữ liệu, hỏi về xử lý, yêu cầu xóa hoặc thực hiện quyền tương ứng theo luật.

Năm câu hỏi này là **khung kiểm thử tối thiểu**, không phải danh sách đầy đủ mọi thông tin bắt buộc theo một hệ thống pháp luật. Nội dung nào khác cần phải công bố vẫn phải được đưa vào thiết kế và đánh giá.

### Dấu hiệu hiểu đúng và hiểu sai

Ví dụ một thông báo ghi: “Chúng tôi cung cấp tiến độ của các khóa do doanh nghiệp phân công cho quản trị viên được phân quyền của doanh nghiệp đó.”

- **Hiểu đúng:** “Công ty có thể xem tiến độ của những khóa công ty giao, trong phạm vi quyền của quản trị viên.”
- **Hiểu thiếu:** “Mọi công ty nơi tôi từng làm đều xem được mọi khóa.”
- **Hiểu sai có rủi ro:** “Họ xem được tất cả khóa tôi tự mua và nội dung ticket hỗ trợ.”

Khi đánh giá, không chỉ hỏi “Bạn có hiểu không?” vì người tham gia thường trả lời “có”. Hãy để họ **diễn đạt lại nội dung bằng lời của mình** hoặc giải một tình huống cụ thể.

## 5. Định nghĩa thành công trước khi mở buổi thử nghiệm

Việc đánh giá cần có tiêu chí đủ rõ để các bên không chỉ chọn những con số có lợi sau khi xem kết quả.

| Tiêu chí | Cách đo | Điều cần chú ý |
|---|---|---|
| **Findability — tìm thấy thông tin** | Người tham gia tìm được mục đích, dữ liệu, bên nhận, thời hạn hoặc kênh quyền từ điểm bắt đầu thực tế. | Không gợi ý trước vị trí hoặc tên mục sẽ làm sai kết quả. |
| **Comprehension — hiểu đúng** | Teach-back, câu hỏi tình huống, phân biệt trường hợp đúng/sai. | Chấm theo tiêu chí nội dung, không theo cách dùng từ giống văn bản. |
| **Decision clarity — hiểu lựa chọn** | Người dùng biết nút nào là từ chối, đồng ý tùy chọn, lưu lựa chọn, hay chỉ mở nội dung. | Không đánh đồng việc đọc với đồng ý. |
| **Actionability — thực hiện được** | Có thể tìm trang thay đổi lựa chọn, kênh hỗ trợ hoặc yêu cầu quyền. | Nút tồn tại nhưng không thực thi được vẫn là lỗi. |
| **Accessibility — tiếp cận được** | Điều hướng, cấu trúc tiêu đề, trình đọc màn hình, zoom, độ tương phản, ngôn ngữ. | Kiểm thử tự động không thay thế kiểm thử thực tế với người dùng. |
| **Accuracy — đúng với hệ thống** | Đối chiếu mô tả với data inventory, API, SDK, retention, bên nhận. | “Dễ đọc nhưng sai sự thật” không thể đạt. |
| **Privacy-preserving research — nghiên cứu có trách nhiệm** | Chỉ thu dữ liệu nghiên cứu cần thiết, hạn chế ghi âm, lưu đúng hạn. | Không tạo một kho dữ liệu cá nhân mới chỉ để thử privacy notice. |

**Không nên đặt KPI “tỷ lệ nhấn Đồng ý” là chỉ số minh bạch.** Người dùng hiểu rõ có thể lựa chọn **từ chối**; kết quả đó không phải thất bại UX. Chỉ số tốt hơn là họ hiểu đúng điều gì sẽ xảy ra và lựa chọn được thực thi.

## 6. Ma trận câu hỏi × vị trí × bằng chứng

Trước khi tổ chức thử, tạo một ma trận nguồn sự thật để người đánh giá biết đâu là đáp án chính xác. Không để người điều phối tự phỏng đoán câu trả lời.

| Câu hỏi người dùng | Nội dung phải có sau khi xác minh | Vị trí dự kiến | Bằng chứng cần đối chiếu |
|---|---|---|---|
| “Email dùng để làm gì?” | Phân biệt đăng nhập, chứng từ, thông báo dịch vụ, tiếp thị nếu có. | Đăng ký, thông báo theo mục đích, cài đặt nhận tin. | Purpose inventory, API gửi email, nhà cung cấp. |
| “Công ty xem kết quả học của tôi không?” | Phạm vi chương trình B2B, loại báo cáo, người nhận và quyền. | Lời mời học, privacy notice, mục FAQ B2B. | Báo cáo B2B, phân quyền tenant, hợp đồng và vai trò. |
| “Ứng dụng thu những sự kiện kỹ thuật nào?” | Loại log/SDK/cookie liên quan và mục đích. | Privacy notice hoặc phần chi tiết tại điểm thu. | SDK inventory, network request, event schema. |
| “Xóa tài khoản thì còn dữ liệu gì?” | Các nhóm dữ liệu, thời hạn/tiêu chí, ngoại lệ và bản sao. | Trung tâm quyền riêng tư, mục lưu giữ. | Retention schedule, data flow, hệ thống chính/BI/backup. |
| “Tắt bản tin ở đâu?” | Hành động thay đổi lựa chọn theo mục đích. | Cài đặt hoặc kênh được nêu trong thông báo. | Preference service, email provider, queue. |
| “AI tạo gợi ý từ thông tin nào?” | Mục đích, nhóm dữ liệu, đầu ra và giới hạn khi tính năng tồn tại. | Giao diện gợi ý, phần thông báo chi tiết. | Model/data card, đặc trưng thật, luồng chia sẻ. |

Một dòng chỉ được đưa vào bài kiểm thử nếu **câu trả lời đã được các đầu mối xác nhận**. Nếu tổ chức chưa chốt thời hạn hoặc bên nhận, đó là **thiếu sót nội dung cần giải quyết** trước phát hành; không giải bằng cách viết câu mơ hồ rồi đo xem người dùng có đoán đúng không.

## 7. Chọn phương pháp kiểm thử phù hợp

Một thiết kế tốt thường kết hợp nhiều phương pháp. Mỗi phương pháp trả lời một loại câu hỏi, có thiên lệch riêng.

| Phương pháp | Phù hợp khi | Ưu điểm | Giới hạn |
|---|---|---|---|
| **Rà soát chuyên gia/heuristic** | Cần tìm nhanh lỗi cấu trúc, ngôn ngữ, quyền, điểm thu thập. | Nhanh; có thể rà trước khi gặp người dùng. | Chuyên gia không đại diện cho cách người dùng thực hiểu. |
| **Usability test có người điều phối** | Muốn biết vì sao người đọc hiểu sai, bối rối, bỏ qua thông tin. | Quan sát thao tác, hỏi làm rõ sau tác vụ. | Dễ bị ảnh hưởng bởi người điều phối; mẫu thường nhỏ. |
| **Usability test không điều phối** | Có tác vụ rõ, muốn so sánh phiên bản ở nhiều thiết bị. | Thu thập nhiều quan sát theo kịch bản chuẩn. | Khó biết chính xác lý do lỗi; cần kiểm tra dữ liệu nhiễu. |
| **First-click / tìm thông tin** | Đánh giá tiêu đề, mục lục, vị trí đường dẫn. | Phát hiện cấu trúc điều hướng không phù hợp. | Click đúng chưa chứng minh hiểu nội dung. |
| **Teach-back / phỏng vấn nhận thức** | Đo khả năng hiểu cụm từ, hậu quả và quyền. | Trực tiếp phát hiện hiểu sai nguy hiểm. | Đòi cách chấm có tiêu chí và người nghiên cứu được hướng dẫn. |
| **Khảo sát tình huống** | So sánh hiểu biết giữa nhóm đối tượng/bản thiết kế. | Có thể tổng hợp câu trả lời cấu trúc. | Đo trả lời câu hỏi, không bảo đảm hành vi thực tế. |
| **Kiểm thử tiếp cận** | Xác nhận người dùng với công nghệ hỗ trợ có thể đọc và thao tác. | Phát hiện rào cản cấu trúc/kỹ thuật. | Không thay thế kiểm thử nội dung và rà soát luật. |
| **A/B hoặc thử nghiệm có đối chứng** | Hai phiên bản đã hợp lệ, muốn so sánh findability/comprehension. | Đánh giá sự khác biệt theo dữ liệu. | Không được để một nhánh thiếu thông tin bắt buộc; thiết kế mẫu và rủi ro cần xem kỹ. |

**Thực hành hợp lý:** rà soát sự thật và nghĩa vụ trước; kiểm thử nhanh với người dùng; sửa thiết kế; rồi kiểm tra lại bằng kịch bản giống nhau. Không cần đợi sản phẩm hoàn chỉnh mới thử: bản phác thảo thông báo nhiều lớp cũng có thể được đánh giá, miễn người thử biết phần nào là giả định.

## 8. Tuyển người tham gia theo mục tiêu, tránh thiên lệch

Nếu thông báo dành cho nhiều nhóm, nghiên cứu nên có đại diện phù hợp với những nhóm và bối cảnh có rủi ro hiểu sai. Ví dụ:

- Người mới lần đầu đăng ký và người học đã dùng sản phẩm lâu.
- Người học B2C và học viên nhận tài khoản qua tổ chức B2B.
- Người dùng chủ yếu trên điện thoại và người dùng desktop.
- Người có trình độ hiểu thuật ngữ dữ liệu khác nhau, người đọc tiếng Việt là ngôn ngữ ưu tiên.
- Người có nhu cầu tiếp cận khác nhau, kể cả người dùng công nghệ hỗ trợ nếu phù hợp phạm vi sản phẩm.
- Những nhóm chịu hệ quả cụ thể của tính năng, ví dụ người nhận nhắc học tự động.

**Không ấn định một cỡ mẫu là “đủ cho mọi mục đích”.** Một số buổi thử định tính nhỏ có thể phát hiện vấn đề nổi bật; tuyên bố tỷ lệ chính xác, so sánh A/B hoặc kết luận giữa nhiều nhóm cần thiết kế cỡ mẫu và phương pháp thống kê phù hợp. Báo cáo phải ghi rõ **số người, cách tuyển, bối cảnh thử và giới hạn khái quát**.

### Tránh gây áp lực khi mời tham gia

Nghiên cứu quyền riêng tư không nên bắt nhân viên hoặc học viên tin rằng việc tham gia là bắt buộc nếu thực tế không phải vậy. Trình bày mục đích nghiên cứu, hoạt động cần làm, dữ liệu nghiên cứu được thu, thời hạn lưu và cách từ chối/rút tham gia theo điều kiện áp dụng. Với người tham gia thuộc nhóm cần bảo vệ tăng cường, phải kiểm tra yêu cầu phù hợp về tư cách tham gia và người đại diện.

## 9. Thiết kế tác vụ: yêu cầu hành động, đừng gợi đáp án

Tác vụ tốt có **bối cảnh thực tế**, **mục tiêu quan sát được** và **đáp án từ nguồn đã xác minh**.

| Tác vụ tốt | Điều đo được | Tác vụ dễ gây thiên lệch |
|---|---|---|
| “Bạn sắp tạo tài khoản. Hãy tìm xem email của mình được dùng cho những mục đích nào.” | Tìm thấy mục đích, phân tách dịch vụ và quảng cáo. | “Hãy bấm mục ‘Mục đích sử dụng email’ để đọc phần này.” |
| “Bạn học bằng tài khoản do công ty cấp. Hãy xem công ty có thể nhận báo cáo dữ liệu nào.” | Findability và hiểu ranh giới B2B. | “Bạn thấy công ty chỉ được xem khóa phân công, đúng không?” |
| “Bạn không muốn nhận bản tin nữa. Hãy tìm cách dừng nhận tin.” | Actionability và phân biệt lựa chọn. | “Hãy mở Cài đặt rồi tắt Marketing.” |
| “Bạn định xóa tài khoản. Hãy tìm thông tin về dữ liệu có thể còn được giữ.” | Hiểu thời hạn, ngoại lệ và phạm vi xóa. | “Chúng tôi lưu hóa đơn hợp pháp; bạn hiểu chứ?” |
| “Bạn thấy gợi ý khóa được tạo tự động. Hãy tìm hệ thống đã dùng dữ liệu nào.” | Tìm nguồn dữ liệu, nhận biết suy luận. | “AI chỉ dùng tiến độ học, phải không?” |

**Quy tắc:** không bật mí tiêu đề, chỗ cần bấm hoặc đáp án trước khi người thử làm. Sau khi hoàn tất tác vụ, có thể hỏi thêm “Điều gì khiến bạn nghĩ như vậy?” để hiểu mô hình tư duy, không sửa câu trả lời ngay trong lúc đo.

## 10. Kiểm tra hiểu bằng teach-back và tình huống

**Teach-back** yêu cầu người đọc trình bày lại bằng lời của mình. Đây là cách hữu ích để phân biệt **đã nhìn thấy câu chữ** với **đã hiểu ý nghĩa**.

### Ví dụ kịch bản

Nội dung thử: “Chúng tôi dùng mã khóa, bài đã hoàn thành và thời hạn của chương trình để nhắc bạn học; quản trị viên doanh nghiệp có thể xem tiến độ những khóa do doanh nghiệp phân công, trong phạm vi quyền được cấp.”

Sau khi người tham gia đọc:

1. “Bạn nghĩ hệ thống đang dùng những thông tin nào để nhắc học?”
2. “Ai có thể xem tiến độ của bạn trong chương trình này?”
3. “Nếu bạn tự mua một khóa ngoài chương trình doanh nghiệp, câu thông báo này có cho biết khóa đó sẽ được gửi cho công ty không?”
4. “Nếu tiến độ hiển thị sai, bạn sẽ tìm cách sửa hoặc hỏi ở đâu?”

### Khung chấm hiểu, không chấm thuộc lòng

| Mức | Mô tả | Ví dụ |
|---|---|---|
| **Hiểu đúng** | Nêu được mục đích, dữ liệu/ranh giới quan trọng, không suy diễn thêm. | “Nhắc học dựa vào tiến độ và hạn khóa; công ty xem phần được phân công.” |
| **Hiểu một phần** | Nêu đúng ý chính nhưng thiếu một giới hạn có ý nghĩa. | “Công ty có thể xem tiến độ” nhưng không nói phạm vi chương trình. |
| **Hiểu sai** | Nêu một quyền hoặc cách xử lý trái với nội dung đã xác minh. | “Công ty xem cả khóa tôi tự mua” khi không thuộc phạm vi. |
| **Không xác định** | Không trả lời hoặc trả lời không đủ thông tin để chấm. | “Tôi không biết dữ liệu được dùng để làm gì.” |

Để giảm thiên lệch, có thể cho hai người chấm độc lập những câu trả lời quan trọng dựa trên **rubric xác định trước**, so sánh bất đồng và lưu lý do thống nhất. Không bắt người thử dùng thuật ngữ “controller” hay “purpose limitation” mới được chấm đúng nếu họ đã hiểu nội dung.

## 11. Kịch bản buổi kiểm thử có điều phối

Ví dụ một buổi nghiên cứu sử dụng bản thông báo đã được các đầu mối kiểm tra nội dung:

| Giai đoạn | Việc người điều phối làm | Dữ liệu cần ghi |
|---|---|---|
| **Giới thiệu** | Giải thích mục đích nghiên cứu, tính tự nguyện, phạm vi ghi nhận; không đánh giá kiến thức của người tham gia. | Sự chấp thuận tham gia nghiên cứu theo quy trình và điều kiện áp dụng. |
| **Bối cảnh** | Hỏi người tham gia thường dùng thiết bị nào và có quen nền tảng không, chỉ thu mức cần thiết. | Nhóm tình huống, thiết bị, bối cảnh có liên quan. |
| **Tác vụ 1 — tìm thông tin** | Đưa người dùng từ điểm bắt đầu thực tế và yêu cầu tìm mục đích dùng email. | Đường đi, điểm mắc kẹt, kết quả tìm. |
| **Tác vụ 2 — hiểu nội dung** | Yêu cầu giải thích bằng lời phạm vi báo cáo B2B. | Câu trả lời, hiểu sai/thiếu, biểu hiện không chắc chắn. |
| **Tác vụ 3 — lựa chọn** | Yêu cầu tìm cách tắt một hoạt động tùy chọn. | Có phân biệt thông báo với sự đồng ý, thao tác có thành công không. |
| **Tác vụ 4 — lưu/xóa** | Hỏi nơi tìm thời hạn lưu và hệ quả đóng tài khoản. | Có nhận ra ngoại lệ và phạm vi không, câu nào mơ hồ. |
| **Hỏi kết thúc** | Hỏi phần nào gây hiểu nhầm, thông tin nào còn thiếu, không gợi một câu trả lời cụ thể. | Trích ý kiến đã được xử lý bảo vệ dữ liệu, ưu tiên vấn đề. |
| **Tổng hợp** | Lập findings với bằng chứng, mức tác động, đề xuất và Owner. | Tác vụ, phát hiện, bản thiết kế và phạm vi mẫu. |

Tránh hướng dẫn người thử “đọc từ đầu đến cuối” nếu bối cảnh thực tế họ thường chỉ tìm một câu hỏi. Có thể thử cả **đọc theo nhu cầu (scanning)** và **đọc cẩn thận** trong các tình huống phù hợp.

### Lời dẫn trung tính mẫu

> “Chúng tôi muốn kiểm tra cách trang thông tin hoạt động, không kiểm tra kiến thức của bạn. Bạn hãy thao tác như bình thường và nói những điều bạn thấy khó hiểu. Nếu không tìm được, bạn có thể nói ‘không tìm thấy’; điều đó giúp chúng tôi sửa thiết kế.”

Không nói “phần này rất dễ” hoặc “hầu hết mọi người đều hiểu”, vì có thể gây áp lực khiến người tham gia che giấu sự bối rối.

## 12. Đọc lướt, cấu trúc nhiều lớp và khả năng tìm thấy

Nhiều người tìm một câu trả lời cụ thể thay vì đọc tuần tự cả trang. Điều này **không đồng nghĩa họ không quan tâm quyền riêng tư**.

### Cấu trúc nhiều lớp nên thử

1. **Tóm tắt tại điểm thu:** lý do cần trường dữ liệu hoặc lựa chọn đang xuất hiện.
2. **Mục lục theo câu hỏi người dùng:** “Chúng tôi thu gì?”, “Dùng để làm gì?”, “Ai được nhận?”, “Giữ bao lâu?”, “Quyền của bạn?”.
3. **Bảng theo mục đích:** nối loại dữ liệu, nguồn, bên nhận, thời hạn/tiêu chí và lựa chọn tương ứng.
4. **Thông báo đầy đủ:** danh tính bên liên quan, căn cứ, quyền, thông tin bắt buộc khác theo luật.
5. **Đường hành động:** cài đặt, yêu cầu quyền, hỗ trợ hoặc giải thích trường hợp cụ thể.

### Kiểm tra cấu trúc

- Tiêu đề có **mang nghĩa** hay chỉ dùng “Khác”, “Thông tin bổ sung”?
- Tên mục có khớp **câu hỏi tự nhiên** của người dùng không?
- Có mục lục và liên kết nhảy đến nội dung, nhất là trên điện thoại?
- Phần tóm tắt có **trung thực với phần chi tiết**?
- Người dùng có nhìn thấy nội dung quan trọng **trước khi quyết định** trong trường hợp luật yêu cầu không?
- Có phải cuộn qua quá nhiều hộp mở rộng mới tìm được cách từ chối hoặc rút đồng ý không?

**Chỉ số first-click** có thể cho biết tiêu đề/đường dẫn hợp lý, nhưng **không thể dùng thay** phép đo người đọc hiểu đúng nội dung sau khi mở.

## 13. Kiểm tra ngôn ngữ, thuật ngữ và mức độ đọc hiểu

Mục đích là **dễ hiểu nhưng chính xác**, không làm mất những điều kiện pháp lý quan trọng.

| Cách viết dễ gây hiểu nhầm | Cách diễn đạt có thể thử | Điều vẫn phải kiểm chứng |
|---|---|---|
| “Dữ liệu của bạn được xử lý để tối ưu hóa trải nghiệm.” | “Chúng tôi dùng bài học gần nhất để giúp bạn tiếp tục học.” | Có thực sự chỉ dùng nhóm dữ liệu đó? |
| “Dữ liệu được chia sẻ với đối tác phù hợp.” | “Nhà cung cấp gửi email nhận địa chỉ email để chuyển thông báo bạn yêu cầu.” | Bên nhận có dùng cho mục đích khác không, vai trò ra sao? |
| “Thông tin được giữ khi cần thiết.” | “Chúng tôi giữ hồ sơ hỗ trợ đến [mốc và tiêu chí đã được phê duyệt], rồi xử lý theo quy tắc lưu.” | Không phát hành placeholder, phải có nội dung và thời hạn thật. |
| “Bạn có thể quản lý consent.” | “Bạn có thể thay đổi lựa chọn nhận bản tin trong Cài đặt quyền riêng tư.” | Có thao tác tương ứng và đồng bộ thực tế không? |
| “Dữ liệu được pseudonymized.” | “Dữ liệu được thay mã định danh trực tiếp bằng mã tham chiếu; tổ chức vẫn có thể liên kết lại theo quyền được kiểm soát.” | Không tự gọi đó là ẩn danh. |
| “AI xác định bạn sẽ bỏ học.” | “Hệ thống ước lượng nguy cơ không hoàn thành; kết quả có thể sai và không phải kết luận về năng lực.” | Tính năng và hệ quả có đúng như mô tả không? |

### Đối với bản tiếng Việt

Kiểm tra câu dài, nhiều mệnh đề phụ, từ Hán–Việt khó hiểu, chữ viết tắt không được giải thích, pha tiếng Anh không cần thiết và đại từ không rõ (“chúng tôi” chỉ tổ chức nào?). Chỉ nên giữ thuật ngữ chuyên môn khi cần; giải thích ngắn gọn và dùng nhất quán ở mọi kênh.

**Tránh đơn giản hóa sai:** “Chúng tôi không giữ dữ liệu sau khi xóa tài khoản” không phải câu dễ hiểu tốt nếu thực tế còn chứng từ phải lưu hợp lệ. Đơn giản hóa phải giữ **ngoại lệ có ý nghĩa**.

## 14. Khả năng tiếp cận là một phần của trải nghiệm đọc

Một người dùng không thể truy cập nội dung thì không thể hiểu nội dung, dù văn bản hay đến đâu.

### Các trường hợp cần kiểm thử

| Hạng mục | Phép kiểm | Nguy cơ nếu lỗi |
|---|---|---|
| **Cấu trúc tiêu đề** | Tiêu đề có thứ bậc rõ và được công nghệ hỗ trợ nhận diện? | Không thể lướt nhanh theo mục. |
| **Điều hướng bàn phím** | Mở thông báo, đi tới liên kết, chọn/từ chối và đóng hộp thoại không cần chuột? | Người dùng bị kẹt ở modal. |
| **Screen reader** | Nhãn nút, trạng thái checkbox, mục mở rộng và thông báo lỗi có được đọc đúng? | Người dùng không biết mình đang đồng ý hay chỉ đọc. |
| **Zoom và reflow** | Phóng to chữ/trang mà không mất nội dung hoặc xuất hiện cuộn ngang khó dùng? | Đoạn về quyền hoặc thời hạn bị che. |
| **Độ tương phản và chỉ báo focus** | Văn bản, liên kết và điểm đang chọn nhìn rõ? | Người dùng không tìm được cách hành động. |
| **Thiết bị nhỏ và thay đổi hướng** | Trang và bảng có đọc được trên điện thoại không? | Bảng mục đích–dữ liệu–thời hạn bị cắt cột. |
| **Ngôn ngữ dễ hiểu** | Người đọc biết nút có ý nghĩa gì, câu pháp lý có được giải thích? | Chọn nhầm hoặc không hiểu hậu quả. |
| **Không phụ thuộc màu sắc duy nhất** | Phân biệt trạng thái bằng nhãn rõ, không chỉ xanh/đỏ? | Người dùng bỏ lỡ trạng thái lựa chọn. |

Có thể dùng các hướng dẫn tiếp cận được tổ chức áp dụng (ví dụ tiêu chuẩn WCAG ở phiên bản đã xác định) làm khung kiểm tra, nhưng **không tuyên bố đạt chuẩn chỉ vì chạy một công cụ tự động**. Cần kết hợp kiểm tra bằng tay và thử với công nghệ hỗ trợ thực tế.

### Lưu ý với bảng rộng

Trên màn hình nhỏ, bảng dài có thể cần cách hiển thị thành từng mục theo **mục đích** với tiêu đề trường rõ ràng; không xóa các trường thông tin quan trọng chỉ để vừa khung hình. Kiểm tra rằng người dùng nhìn thấy đủ **loại dữ liệu, mục đích, người nhận và thời hạn/tiêu chí** sau khi đổi bố cục.

## 15. Thời điểm xuất hiện thông báo và lựa chọn

Một nội dung tốt nhưng đặt sai thời điểm có thể không hữu ích. Cần thử trong **luồng thực**:

- **Khi đăng ký:** người dùng thấy mục đích thu email trước khi gửi biểu mẫu không?
- **Khi bật tính năng tùy chọn:** có thông tin đúng bối cảnh trước khi công cụ xử lý bắt đầu trong trường hợp phải chờ lựa chọn?
- **Khi nhận lời mời học B2B:** học viên biết phạm vi báo cáo cho doanh nghiệp trước khi tham gia theo yêu cầu áp dụng không?
- **Khi nhận kết quả tự động:** người học có thể hiểu ý nghĩa và giới hạn của kết quả?
- **Khi đóng tài khoản:** thông báo có giải thích dữ liệu được xử lý ra sao và những gì còn giữ theo căn cứ hợp lệ không?

### Kiểm tra riêng thông báo và đồng ý

Không đồng nhất một nút “Tôi đã đọc” với **sự đồng ý xử lý tùy chọn**. Nếu một hoạt động phụ thuộc vào sự đồng ý theo luật áp dụng, thiết kế phải thỏa điều kiện về tự nguyện, cụ thể, có thông tin, hành động thể hiện ý chí và rút lại tương ứng.

Người dùng có thể **hiểu đầy đủ và chọn từ chối**. Đây là kết quả lựa chọn hợp lệ, không phải bằng chứng thông báo thất bại.

## 16. Phát hiện dark patterns và lựa chọn sai

Kiểm thử trải nghiệm đọc phải xem cả những thủ thuật khiến người dùng **bỏ qua thông tin** hoặc chọn trái ý.

| Rủi ro | Kịch bản kiểm thử | Hướng xử lý |
|---|---|---|
| **Đồng ý được đặt nổi bật, từ chối bị giấu** | Người dùng được giao nhiệm vụ từ chối công cụ phân tích tùy chọn. | Bảo đảm cơ chế từ chối rõ ràng, không gây cản trở không phù hợp. |
| **Mục đích gộp** | Người thử chỉ muốn nhận email khóa mới nhưng không muốn chia sẻ cho đối tác quảng cáo. | Phân tách hoạt động khác bản chất và làm rõ giới hạn. |
| **Ngôn ngữ gây áp lực** | Hỏi người dùng ý nghĩa câu “Tôi không muốn cải thiện trải nghiệm của mình”. | Thay nhãn trung tính, không gây xấu hổ. |
| **Ô chọn bật sẵn** | Quan sát người dùng có nhận ra trạng thái ban đầu không. | Áp dụng điều kiện hành động khẳng định khi luật yêu cầu. |
| **Đọc thông báo được xem là đồng ý** | Kiểm tra người dùng hiểu từng nút “Mở thông báo”, “Lưu lựa chọn”, “Đồng ý” ra sao. | Đặt nhãn đúng hành động, không trộn các sự kiện. |
| **Khó rút lại** | Từ điểm đang đăng nhập, thử đổi lựa chọn và xem kết quả. | Đường thao tác dễ hiểu, đồng bộ backend và bên nhận. |
| **Quảng cáo hiện sau khi từ chối** | Test trạng thái và request/queue trong tình huống giả định. | Khắc phục thực thi, không chỉ sửa câu chữ. |

**Chú ý:** Không mọi khác biệt màu sắc giữa hai nút đều tự động vi phạm luật. Phân tích phải dựa trên **toàn bộ hành trình, tác động thực tế, khả năng hiểu và điều kiện pháp lý**. Nhưng khi một thiết kế có chủ đích làm sai lệch lựa chọn, đó là dấu hiệu rủi ro cần xử lý sớm.

## 17. Đo lường mà không xâm phạm quyền riêng tư người thử

Nghiên cứu về quyền riêng tư không nên trở thành một dự án thu thập hành vi không giới hạn.

### Dữ liệu nghiên cứu thực sự cần

Tùy mục đích nghiên cứu, có thể chỉ cần:

- Mã phiên thử nghiệm và nhóm bối cảnh liên quan, tránh định danh trực tiếp nếu không cần.
- Tác vụ đã thực hiện và **kết quả tìm/hiểu đúng, một phần, sai hoặc không xác định**.
- Những điểm vướng, đường dẫn đã đi qua và phản hồi bằng lời đã được giảm thông tin riêng tư.
- Thiết bị/trình duyệt/công nghệ hỗ trợ ở mức đủ điều tra lỗi.
- Phiên bản thiết kế và thời điểm khảo sát.

**Cân nhắc kỹ trước khi** thu video màn hình, âm thanh, IP chi tiết, bản ghi thao tác từng giây hoặc tệp chứa dữ liệu tài khoản thật. Chúng có thể làm tăng rủi ro nhận diện và vượt khỏi điều cần thiết. Nếu cần, phải có mục đích, điều kiện xử lý, thông báo nghiên cứu, giới hạn truy cập và thời hạn tương ứng.

### Không dùng dữ liệu sản phẩm thật khi có thể tránh

Ưu tiên **tài khoản thử nghiệm và dữ liệu giả**, đặc biệt với báo cáo học viên B2B, điểm số, ticket và hồ sơ thanh toán. Nếu cần nghiên cứu trong ngữ cảnh thực, phải đánh giá và bảo vệ dữ liệu đúng phạm vi. Tránh đọc to thông tin riêng tư của người khác trong buổi thử hoặc đăng ảnh màn hình chưa che dữ liệu lên công cụ cộng tác công khai.

### Ví dụ cấu trúc ghi kết quả tối thiểu

~~~yaml
study_id: NOTICE-UX-2026-01
design_version: notice_v3_draft
research_purpose: evaluate_findability_and_comprehension
participant_ref: participant_07
scenario: b2b_course_report
device_group: mobile
task_id: FIND_B2B_REPORT_SCOPE
task_result: found_with_difficulty
comprehension_rating: partial
observed_issue_code: SCOPE_WORDING_AMBIGUOUS
research_note: >
  Nguoi tham gia nham pham vi khoa duoc phan cong
  voi tat ca khoa ma tai khoan tung hoc.
raw_sensitive_recording: not_collected
retention_policy_ref: APPROVED_RESEARCH_RETENTION
access_scope: authorized_research_team
~~~

YAML chỉ minh họa, không phải chính sách nghiên cứu đã được phê duyệt. `participant_ref` có thể vẫn liên kết tới cá nhân qua bảng ánh xạ; cần bảo vệ và chỉ giữ khi có lý do phù hợp.

## 18. Chỉ số: đo hiểu thay vì đo “đã đọc”

Một số chỉ số có thể báo cáo theo từng tác vụ và nhóm người, luôn nêu rõ **mẫu số, cách chọn mẫu và cách chấm**:

| Chỉ số | Cách tính/ghi nhận | Cách không nên diễn giải |
|---|---|---|
| **Tỷ lệ tìm thấy thông tin** | Số người hoàn thành tác vụ tìm đúng nội dung / số người làm tác vụ hợp lệ. | Không suy ra họ đã hiểu nội dung. |
| **Tỷ lệ hiểu đúng** | Số người đạt rubric hiểu đúng / số câu trả lời đủ điều kiện chấm. | Không suy ra thông báo đã tuân thủ mọi nghĩa vụ. |
| **Tỷ lệ hiểu sai nghiêm trọng** | Số người hiểu sai một hệ quả quan trọng / số người được hỏi tình huống ấy. | Không gộp với lỗi nhỏ về cách diễn đạt. |
| **Tỷ lệ thực hiện thao tác** | Số người tìm và hoàn thành hành động dự định (ví dụ tắt bản tin) / số người thực hiện. | Không đồng nhất thao tác UI với việc backend đã đồng bộ. |
| **Thời gian tìm câu trả lời** | Khoảng thời gian từ lúc nhận tác vụ đến lúc tìm đúng mục liên quan. | Nhanh chưa chắc hiểu đúng; chậm có thể do công nghệ hỗ trợ. |
| **Số điểm mắc kẹt** | Số lần người dùng không biết đi đâu, mở sai mục hoặc phải quay lại. | Không dùng một điểm mắc kẹt để phán xét khả năng của người dùng. |
| **Rào cản tiếp cận** | Lỗi focus, đọc nhãn, phóng to, điều hướng, bị che nội dung. | Không thay thế đánh giá với người dùng cần hỗ trợ. |
| **Sai lệch giữa thông báo và hệ thống** | Số mô tả không khớp với hành vi xử lý trong phạm vi kiểm tra. | Không phải chỉ số chấp nhận được chỉ vì người dùng không phát hiện. |

### Ví dụ tổng hợp kết quả giả định

Trong một nghiên cứu minh họa với **8 người dùng điện thoại được tuyển có chủ đích**, có 5 người tìm được phần báo cáo B2B và chỉ 3 người diễn đạt đúng ranh giới “khóa do doanh nghiệp phân công”. Báo cáo nên viết:

> “Trong mẫu thử này, 5/8 người tìm đúng mục và 3/8 người giải thích đúng phạm vi báo cáo B2B. Người còn lại thường hiểu nhầm rằng doanh nghiệp xem được mọi khóa của tài khoản. Phát hiện cho thấy cần sửa vị trí tiêu đề và câu giải thích phạm vi, sau đó thử lại.”

**Không viết:** “Chỉ 37,5% người dùng toàn hệ thống hiểu thông báo” vì mẫu nhỏ, chọn có chủ đích và không đại diện cho quần thể. Tỷ lệ minh họa không phải số liệu thu thập thực tế.

### Đừng tối ưu sai mục tiêu

Tăng số lượt tick đồng ý, tăng số lượt cuộn hết trang hoặc giảm thời gian đọc có thể **không phản ánh** minh bạch tốt hơn. Người đọc nhanh vì bỏ qua phần dài; người đọc lâu vì gặp khó khăn; người đọc hiểu có thể từ chối. Hãy đặt **hiểu đúng và hành động có chủ đích** lên trước chỉ số chuyển đổi.

## 19. Từ phát hiện đến quyết định sửa

Sau nghiên cứu, tránh báo cáo chung chung “người dùng không hiểu chính sách”. Mỗi vấn đề phải cho thấy **tác vụ, lỗi quan sát, ảnh hưởng, nguyên nhân có thể, hướng sửa và bằng chứng cần kiểm tra lại**.

| ID | Phát hiện giả định | Tác động | Hướng cải thiện | Owner phối hợp |
|---|---|---|---|---|
| **UX-01** | Người học B2B hiểu rằng công ty xem mọi khóa tự mua. | Hiểu sai phạm vi chia sẻ dữ liệu cá nhân. | Đổi tiêu đề thành “Dữ liệu học nào doanh nghiệp được xem?” và giải thích rõ khóa được phân công. | Product, Privacy, B2B. |
| **UX-02** | Người dùng tìm “xóa dữ liệu” nhưng chỉ thấy “quản lý tài khoản”. | Không tìm được tiêu chí lưu và quyền. | Tạo mục “Đóng tài khoản và xóa dữ liệu”, liên kết tới lịch lưu đúng thực tế. | Content, Privacy, Engineering. |
| **UX-03** | Người thử tưởng nút “Tôi đã đọc” là đồng ý nhận tiếp thị. | Có nguy cơ lựa chọn không có ý nghĩa. | Tách mở thông báo khỏi lựa chọn tiếp thị, nhãn và trạng thái rõ. | Design, Product, Legal/Privacy. |
| **UX-04** | Trên điện thoại, bảng loại dữ liệu bị cắt mất cột thời hạn. | Bỏ sót thông tin cốt lõi. | Chuyển bảng sang thẻ theo mục đích, thử phóng to và screen reader. | Frontend, Accessibility. |
| **UX-05** | Thông báo nói dữ liệu chỉ dùng nội bộ, nhưng SDK gửi tới bên thứ ba. | Thông tin sai với xử lý thực tế. | Đánh giá luồng SDK và điều kiện xử lý, sửa nội dung/cấu hình trước phát hành. | Engineering, Security, Privacy. |

### Gợi ý ưu tiên theo rủi ro

Không chỉ dựa trên số người gặp lỗi. Một lỗi có ít người phát hiện nhưng liên quan đến **sai mục đích, sai bên nhận, thao túng đồng ý, tiết lộ cross-tenant hoặc thông tin sai thực tế** có thể cần ưu tiên cao hơn lỗi diễn đạt nhỏ. Xem:

- **Mức ảnh hưởng tới quyền/lựa chọn** và thông tin bắt buộc.
- **Mức độ hiểu sai**: sai sự thật nghiêm trọng hay chỉ khó tìm.
- **Phạm vi người/hành trình bị ảnh hưởng**.
- **Khả năng khắc phục nhanh** và tính phụ thuộc hệ thống.
- **Rủi ro phát hành khi chưa sửa**.

Kết quả kiểm thử phải có **người chịu trách nhiệm và mốc xác minh**, không dừng ở tệp ghi chú nghiên cứu.

## 20. Thử nghiệm A/B và cải tiến liên tục với guardrails

Sau khi có hai phiên bản thông báo **đều đáp ứng những nội dung và điều kiện cần thiết**, có thể thử thay đổi bố cục, tiêu đề, bảng hoặc cách trình bày nhiều lớp để xem phiên bản nào giúp người dùng tìm và hiểu tốt hơn.

**Ví dụ:** so sánh “Cách chúng tôi xử lý dữ liệu” với nhóm tiêu đề theo câu hỏi “Chúng tôi dùng gì và để làm gì?”, “Ai được nhận?”, “Giữ bao lâu?”, “Quyền của bạn?”.

### Điều kiện trước A/B

1. Không dùng một nhánh có **ít thông tin bắt buộc hơn** làm nhóm đối chứng.
2. Không tự đổi căn cứ xử lý hoặc bắt đầu tracking mới chỉ vì đang chạy thử nghiệm.
3. Xác định trước **chỉ số chính** là khả năng tìm/hiểu đúng, cùng các **guardrails** về lựa chọn, sai lệch nội dung và lỗi tiếp cận.
4. Xác định quần thể, cách phân nhóm, thời gian chạy và phương pháp phân tích theo mức độ kết luận mong muốn.
5. Giảm dữ liệu người tham gia, phân quyền công cụ nghiên cứu và xác định lịch lưu.
6. Có cơ chế **dừng thử nghiệm** nếu phát hiện thông báo gây hiểu sai nghiêm trọng hoặc vi phạm điều kiện xử lý.

Không chọn biến thể thắng chỉ vì nó đạt **tỷ lệ đồng ý cao hơn**. Một thay đổi làm rõ thông tin có thể khiến tỷ lệ đồng ý giảm vì người dùng nhận biết rõ hơn việc họ không muốn tham gia; khi đó sản phẩm có thể **minh bạch tốt hơn**, chứ không kém.

### Chu trình cải tiến

~~~mermaid
flowchart TD
    A["Xác nhận hoạt động xử lý và yêu cầu minh bạch"] --> B["Thiết kế thông báo nhiều lớp"]
    B --> C["Rà soát nội dung, pháp lý, tiếp cận và kỹ thuật"]
    C --> D["Thử tìm thông tin, teach-back, hành động"]
    D --> E{"Có hiểu sai nghiêm trọng hoặc thông tin sai?"}
    E -->|"Có"| F["Ưu tiên sửa, kiểm tra nguyên nhân và quyền"]
    F --> B
    E -->|"Không"| G["Ghi phát hiện, điều chỉnh và thử lại"]
    G --> H["Phát hành có điều kiện, giám sát thay đổi"]
    H -->|"Đổi mục đích/dữ liệu/bên nhận/retention"| A
~~~

## 21. Kiểm tra kỹ thuật để bảo đảm lời thông báo đúng thực tế

Usability test trả lời “người dùng hiểu được không?”. Còn cần các phép kiểm “**hệ thống có làm đúng điều đã mô tả không?**”

| Lời thông báo | Cách đối chiếu kỹ thuật | Nếu không khớp |
|---|---|---|
| “Chúng tôi chỉ thu những dữ liệu cần cho tiến độ.” | Xem request/response, event payload, log và các trường lưu thực tế. | Rà soát mục đích và giảm trường, hoặc sửa thông báo khi hoạt động phù hợp và được đánh giá. |
| “Bạn có thể từ chối phân tích tùy chọn.” | Test trạng thái ban đầu, network request của SDK và công cụ bên thứ ba theo điều kiện luật. | Không chỉ đổi chữ; phải sửa hành vi thu/gửi dữ liệu. |
| “Doanh nghiệp chỉ xem khóa phân công.” | Test phân quyền B2B, cross-tenant, xuất báo cáo và dữ liệu cá nhân ngoài chương trình. | Chặn phát hành khi có lộ dữ liệu ngoài phạm vi, khắc phục quyền. |
| “Bạn có thể rút đồng ý nhận tin.” | Test cài đặt, hàng đợi, nhà cung cấp email, trạng thái mới nhất và retry. | Tách lỗi UX và lỗi thực thi; xử lý cả hai. |
| “Dữ liệu bị xóa khi hết hạn.” | Đối chiếu retention schedule, job, cache, kho phân tích, bản sao lưu và đối tác. | Không hứa hoàn tất cho mọi nơi khi chưa có cơ chế/bằng chứng. |
| “Chúng tôi dùng AI để gợi ý dựa trên khóa đã học.” | So sánh feature lineage, model card, dữ liệu huấn luyện/đầu ra và bên nhận. | Đánh giá lại mục đích, minh bạch, tính cần thiết và rủi ro. |

**Tách rõ lỗi:** nội dung sai, điều hướng kém, người dùng hiểu sai, hệ thống xử lý sai, hoặc cả nhiều lớp cùng sai. Mỗi lỗi có Owner và biện pháp khác nhau.

## 22. Checklist chấp nhận trước phát hành

Một nhóm có thể dùng checklist sau như điều kiện đầu vào cho phiên kiểm thử và quyết định phát hành:

- [ ] Nội dung được đối chiếu với **hoạt động, loại dữ liệu, nguồn, bên nhận, căn cứ và thời hạn/tiêu chí lưu thực tế**?
- [ ] Đã kiểm tra điều kiện **pháp luật và đối tượng áp dụng** cho nội dung bắt buộc và thời điểm cung cấp?
- [ ] Có mô tả mục đích **cụ thể**, không chỉ “cải thiện dịch vụ” hoặc “mục đích khác”?
- [ ] Có thông tin về **dữ liệu suy luận, log, SDK, bên thứ ba** khi thuộc phạm vi xử lý?
- [ ] Người dùng tìm được phần **loại dữ liệu, mục đích, bên nhận, lưu giữ và quyền** từ điểm bắt đầu thực tế?
- [ ] Các bài tập **teach-back** cho thấy người tham gia không hiểu sai một hệ quả quan trọng?
- [ ] Thao tác **đồng ý, từ chối, thay đổi lựa chọn và chỉ đọc thông báo** có nhãn/hiệu lực tách biệt khi cần?
- [ ] Đã kiểm tra trường hợp **không đồng ý** và việc thực thi trong backend, SDK, queue, nhà cung cấp khi liên quan?
- [ ] Nội dung được thử trên **mobile, desktop, zoom, điều hướng bàn phím và công nghệ hỗ trợ phù hợp**?
- [ ] Các nhóm có bối cảnh quan trọng như **B2B/B2C/người mới/người cần tiếp cận** đã được xem xét trong mẫu thử?
- [ ] Thiết kế nghiên cứu đã giới hạn **dữ liệu người tham gia**, thời hạn lưu và quyền truy cập?
- [ ] Không dùng **tỷ lệ click, scroll hoặc tỷ lệ đồng ý** như bằng chứng duy nhất của sự minh bạch?
- [ ] Mọi phát hiện có **mức ảnh hưởng, bằng chứng, đề xuất, Owner và kiểm thử lại**?
- [ ] Đã rà soát **rủi ro chia sẻ cross-tenant, nội dung AI, ngoại lệ lưu/xóa và quyền của cá nhân**?
- [ ] Có **phiên bản thông báo** và trigger rà soát khi đổi mục đích, loại dữ liệu, bên nhận hoặc thời hạn?

## 23. Bài tập thực hành có lời giải

### Bài 1 — Người dùng đọc nhanh

**Bối cảnh:** khi tạo tài khoản, 6/7 người tham gia chỉ đọc các tiêu đề và bỏ qua đoạn dài về bên nhận. Nhóm muốn bắt mọi người cuộn hết trang trước khi tiếp tục.

**Hướng giải:** Cuộn hết trang không chứng minh hiểu. Trước hết kiểm tra nội dung quan trọng có được trình bày **đúng điểm quyết định và dưới tiêu đề dễ tìm** hay không; thử tóm tắt nhiều lớp và teach-back. Đồng thời xem điều kiện bắt buộc theo luật, thay vì coi cuộn trang là sự đồng ý.

### Bài 2 — Nhầm ranh giới B2B

**Bối cảnh:** người học cho rằng doanh nghiệp được xem mọi khóa tự mua, trong khi hệ thống chỉ cung cấp tiến độ khóa do doanh nghiệp phân công.

**Hướng giải:** Đây là **hiểu sai nghiêm trọng về bên nhận và phạm vi dữ liệu**. Viết rõ ranh giới, đặt tại lời mời tham gia và mục báo cáo; thử lại với học viên B2B. Kiểm tra cả phân quyền để bảo đảm hệ thống đúng như lời giải thích.

### Bài 3 — A/B tối ưu tỷ lệ đồng ý

**Bối cảnh:** biến thể B khiến nhiều người bấm “Đồng ý tất cả” hơn nhưng người thử không biết họ bật cả cá nhân hóa và tiếp thị đối tác.

**Hướng giải:** Không xem B là tốt hơn chỉ vì conversion. Xem lại tính cụ thể, thông tin và hành động của lựa chọn theo luật; đánh giá comprehension/choice clarity, gỡ thiết kế gây hiểu sai, rồi thử lại.

### Bài 4 — Thời hạn lưu mơ hồ

**Bối cảnh:** thông báo ghi “Giữ dữ liệu khi cần”, người học hỏi “Sau khi đóng tài khoản, hệ thống có xóa điểm không?”.

**Hướng giải:** Nghiên cứu có thể phát hiện rằng không ai tìm được đáp án, nhưng nguyên nhân là **chưa có nội dung đủ rõ**. Phải xác định tiêu chí lưu, mốc tính, ngoại lệ và quy trình xử lý thật trước khi viết lại. Không yêu cầu người dùng suy đoán số ngày.

### Bài 5 — Accessibility và bảng rộng

**Bối cảnh:** trên điện thoại phóng to, cột “Thời hạn lưu” biến mất khỏi bảng; screen reader đọc các ô không có tiêu đề.

**Hướng giải:** Đây là lỗi tiếp cận và rủi ro bỏ sót thông tin. Sửa cấu trúc bảng/ngữ nghĩa, thiết kế thẻ theo mục đích nếu phù hợp; thử lại zoom, screen reader và các thiết bị liên quan. Không xóa cột thời hạn để làm giao diện gọn.

### Bài 6 — Thông báo dễ hiểu nhưng SDK chạy sai

**Bối cảnh:** 100% người trong mẫu thử hiểu rằng analytics tùy chọn chỉ bật sau khi họ cho phép, nhưng network request cho thấy công cụ đã gửi định danh trước lựa chọn.

**Hướng giải:** Usability tốt không chứng minh đúng xử lý. Cần kiểm tra và khắc phục hành vi kỹ thuật, điều kiện pháp lý, bản ghi lựa chọn và phạm vi dữ liệu; dừng phát hành hoạt động có rủi ro theo quy trình. Không dùng tỷ lệ hiểu đúng để bỏ qua sai lệch này.

## 24. Ghi nhớ

**Kiểm tra trải nghiệm đọc thông báo** không phải thử xem người dùng có nhấn “Đã đọc” hoặc cuộn đến cuối trang hay không. Cần kiểm tra liệu họ **tìm đúng thông tin, hiểu đúng mục đích và dữ liệu, nhận biết người nhận và thời hạn, phân biệt lựa chọn, thực hiện được quyền**, trong những bối cảnh và khả năng tiếp cận khác nhau. Kết quả nghiên cứu phải được đối chiếu với **hành vi xử lý dữ liệu thực tế**, được thu thập bằng phương pháp ít xâm phạm, được chuyển thành lỗi có Owner và được kiểm tra lại.

Một thông báo minh bạch là phần vận hành của **Privacy by Design**: mục đích rõ, dữ liệu tối thiểu, luồng chia sẻ và lưu giữ có thể giải thích, quyền của cá nhân có đường thực thi, còn nội dung được cải thiện khi hệ thống hoặc nhu cầu của người dùng thay đổi.
