# Quyền xóa dữ liệu

> **Chương:** Quyền của chủ thể dữ liệu  
> **Học phần:** SECURITY_DATA_PROTECTION_PRIVACY — bảo vệ quyền riêng tư trong toàn bộ vòng đời dữ liệu cá nhân: xác định mục đích, tối thiểu hóa dữ liệu, minh bạch, quyền chủ thể, Privacy by Design, kiểm soát chia sẻ, lưu giữ, xóa và đánh giá tác động quyền riêng tư.  
> **Đối tượng:** Product, Legal/Privacy, Security, Backend/Data Engineering, SRE/Operations, Support và QA.  
> **Đầu ra học tập:** Biết đánh giá và thực hiện một yêu cầu xóa dữ liệu cá nhân có căn cứ, từ tiếp nhận đến xác nhận kết quả tại các hệ thống và bên liên quan; phân biệt phần phải xóa, phần cần tiếp tục lưu hợp lệ và những việc chưa hoàn thành.

> **Lưu ý:** Đây là tài liệu đào tạo, không thay thế đánh giá pháp lý đối với trường hợp thật. Điều kiện, ngoại lệ, thời hạn, đối tượng chịu trách nhiệm và kỹ thuật cần áp dụng phải được xác minh theo luật có hiệu lực, vai trò của tổ chức, mục đích và loại dữ liệu cụ thể. Không suy ra mọi yêu cầu xóa đều phải được đáp ứng vô điều kiện, cũng không sử dụng “vì luật yêu cầu” để từ chối toàn bộ.

## 1. Quyền xóa dữ liệu là gì?

Giả sử một học viên ngừng sử dụng nền tảng học trực tuyến và gửi yêu cầu: “Tôi muốn xóa thông tin cá nhân của mình”. Hệ thống có tài khoản, email, lịch sử học, điểm gợi ý do mô hình tạo, sự kiện analytics, nội dung hỗ trợ, hóa đơn, log và bản sao lưu. Một số dữ liệu còn đã được chuyển cho nhà cung cấp thông báo.

Nếu chỉ xóa hàng trong bảng \`users\`, yêu cầu có thể **chưa được giải quyết đầy đủ**. Email vẫn còn ở hệ thống gửi thư, lịch sử trong kho phân tích, điểm gợi ý trong bảng dẫn xuất hoặc dữ liệu trong file xuất. Nhưng xóa tất cả không xét điều kiện cũng có thể làm mất hồ sơ phải lưu theo nghĩa vụ phù hợp.

**Quyền xóa dữ liệu cá nhân** là quyền của chủ thể dữ liệu yêu cầu bên có trách nhiệm xóa dữ liệu cá nhân liên quan đến mình khi đáp ứng các điều kiện pháp luật áp dụng. Ở EU GDPR, thường được gọi là *right to erasure* hoặc, trong phạm vi quy định, *right to be forgotten*. Ở Việt Nam, Luật Bảo vệ dữ liệu cá nhân quy định quyền yêu cầu xóa và các trường hợp xóa, hủy hoặc khử nhận dạng.

Từ góc độ kỹ thuật, xử lý quyền xóa nghĩa là trả lời một cách có bằng chứng:

1. **Ai** yêu cầu, có tư cách/thẩm quyền phù hợp không?
2. **Dữ liệu nào** liên quan tới cá nhân đó và đang có ở những nơi nào?
3. **Vì sao** dữ liệu được xử lý, căn cứ/mục đích và thời hạn hiện tại là gì?
4. **Phần nào phải xóa**, phần nào được hoặc cần tiếp tục lưu theo điều kiện/ngoại lệ hợp lệ?
5. **Làm thế nào** thực hiện xóa an toàn ở kho chính, kho phụ, dữ liệu dẫn xuất, bên xử lý và backup?
6. **Khi nào, ai thực hiện và đã hoàn thành đến mức nào**?
7. **Phản hồi ra sao** để người yêu cầu hiểu kết quả mà không làm lộ dữ liệu của người khác?

### Mục tiêu sau bài học

Bạn có thể phân tích căn cứ xóa, thiết kế quy trình tiếp nhận và xác minh yêu cầu, xây data map phục vụ xóa, phối hợp bộ phận nghiệp vụ/pháp lý/kỹ thuật, viết một luồng xóa có trạng thái và bằng chứng kiểm tra, xử lý retry/lỗi/phụ thuộc, tránh tái tạo dữ liệu đã xóa sau restore và giải thích các giới hạn một cách chính xác.

## 2. Phân biệt xóa, hủy, ẩn danh, khử nhận dạng và ngừng sử dụng

Các thao tác có thể cùng nhằm giảm rủi ro nhưng **không tương đương**.

| Thao tác | Ý nghĩa thực hành | Có thể đáp ứng yêu cầu xóa không? |
| --- | --- | --- |
| **Xóa bản ghi (logical/physical deletion)** | Loại dữ liệu khỏi hệ thống theo cơ chế đã thiết kế; mức vật lý/khả năng khôi phục cần xem riêng | Có thể, nếu đủ phạm vi, hiệu quả và an toàn theo điều kiện áp dụng. |
| **Hủy dữ liệu** | Làm dữ liệu không còn có thể sử dụng/khôi phục ngoài phạm vi được phép bằng phương pháp phù hợp | Có thể thuộc biện pháp yêu cầu, tùy loại lưu trữ và quy định. |
| **Ẩn danh thực sự** | Làm dữ liệu không còn liên quan tới cá nhân có thể nhận diện theo bối cảnh và phương tiện hợp lý | Có thể là phương án đáp ứng một số nghĩa vụ, nhưng phải đánh giá khả năng nhận diện lại. |
| **Khử nhận dạng/bút danh** | Loại/che trực tiếp định danh hoặc thay bằng mã; còn khóa liên kết hay khả năng tái nhận dạng | Không tự coi là đã xóa dữ liệu cá nhân; phải đánh giá điều kiện và luật áp dụng. |
| **Ngừng xử lý/hạn chế** | Chặn hoặc giới hạn hoạt động đối với dữ liệu vẫn còn tồn tại | Có thể là biện pháp tạm thời hay quyền khác, không đồng nghĩa đã xóa. |
| **Đóng tài khoản** | Ngừng quyền truy cập dịch vụ, khóa đăng nhập hoặc đổi trạng thái tài khoản | Không tự đồng nghĩa đã xóa hồ sơ, log, hợp đồng hoặc dữ liệu ở bên thứ ba. |
| **Ẩn khỏi giao diện** | Không hiển thị kết quả tìm kiếm hay trang hồ sơ | Chỉ là thay đổi hiển thị; dữ liệu nền vẫn có thể còn. |

**Ví dụ:** Nếu hệ thống đổi email \`an@example.test\` thành chuỗi \`user-042\` nhưng vẫn giữ bảng ánh xạ \`user-042 → an@example.test\`, dữ liệu có thể vẫn liên quan đến An. Việc gắn nhãn “anonymous” trong schema **không đủ** chứng minh đã ẩn danh.

### Xóa ở mức ứng dụng khác với không thể khôi phục bằng mọi cách

Một \`DELETE FROM users WHERE id = ...\` có thể xóa row đang hoạt động nhưng bản ghi còn trong snapshot, replica, WAL, backup hoặc bản export. Ngược lại, việc yêu cầu **xóa vật lý ngay lập tức khỏi mọi bản sao** có thể không tương thích với kỹ thuật backup có kiểm soát. Cần quyết định dựa trên quy định, chính sách retention, khả năng khôi phục, kiểm soát truy cập và kế hoạch loại bỏ bản sao an toàn.

## 3. Khung pháp lý: quyền xóa không tuyệt đối

### 3.1. EU GDPR: Điều 17 và các điều khoản liên quan

**Điều 17 GDPR** quy định quyền yêu cầu xóa trong các trường hợp nhất định, ví dụ dữ liệu không còn cần cho mục đích ban đầu, sự đồng ý làm căn cứ bị rút và không còn căn cứ khác, phản đối xử lý trong điều kiện áp dụng, dữ liệu đã được xử lý trái pháp luật, hoặc việc xóa là cần thiết để tuân thủ nghĩa vụ pháp lý.

Tuy nhiên, **Điều 17(3)** có những ngoại lệ, chẳng hạn xử lý cần thiết cho tự do biểu đạt/thông tin, tuân thủ nghĩa vụ pháp lý hoặc thực hiện nhiệm vụ công trong phạm vi áp dụng, lý do lợi ích công cộng về y tế, một số mục đích lưu trữ/nghiên cứu/thống kê được bảo vệ, hoặc xác lập/thực hiện/bảo vệ yêu cầu pháp lý. Không phải mọi ngoại lệ đều áp dụng cho mọi dữ liệu: cần phân tích đúng điều kiện.

Nếu tổ chức đã **công khai dữ liệu** và có nghĩa vụ xóa theo điều kiện Điều 17(2), có những yêu cầu hợp lý liên quan việc thông tin cho các bên kiểm soát khác về yêu cầu xóa liên kết, bản sao hoặc tái bản. Ngoài ra, Điều 19 đề cập thông báo việc xóa/chỉnh sửa/hạn chế cho các bên nhận trong điều kiện áp dụng, trừ những ngoại lệ tương ứng.

Theo **Điều 12 GDPR**, khi nhận yêu cầu thực hiện quyền, tổ chức nhìn chung phải thông tin về việc xử lý yêu cầu **không chậm trễ và trong vòng một tháng**; có thể gia hạn thêm trong những trường hợp đáp ứng điều kiện, kèm thông báo phù hợp. Đây **không phải thời hạn chung của mọi quốc gia**.

Nguồn: [GDPR — Regulation (EU) 2016/679 trên EUR-Lex](https://eur-lex.europa.eu/eli/reg/2016/679/oj/eng/), đặc biệt Điều 12, 17 và 19.

### 3.2. Việt Nam: Luật 91/2025/QH15 và Nghị định 356/2025/NĐ-CP

Tại Việt Nam, **Luật Bảo vệ dữ liệu cá nhân số 91/2025/QH15** có hiệu lực từ **01/01/2026**. **Khoản 1 Điều 4** ghi nhận quyền yêu cầu xóa dữ liệu cá nhân. **Điều 14** quy định các trường hợp xóa/hủy dữ liệu, trong đó có yêu cầu hợp lệ của chủ thể gắn với những điều kiện pháp luật, mục đích xử lý đã hoàn thành, hết thời hạn lưu trữ, quyết định của cơ quan nhà nước có thẩm quyền, thỏa thuận và trường hợp khác theo quy định.

**Điều 14 khoản 2** xác định trường hợp không thực hiện yêu cầu xóa/hủy, liên hệ với **Điều 19** và giới hạn tại **Điều 4 khoản 3**. Điều 14 cũng đề cập trách nhiệm của bên kiểm soát hoặc bên kiểm soát và xử lý yêu cầu bên xử lý/bên thứ ba xóa, hủy khi cần; yêu cầu xóa an toàn, ngăn khôi phục trái phép; và nghĩa vụ thông báo khi không thể xóa vì lý do chính đáng. Việc khử nhận dạng có yêu cầu riêng, không được tái nhận dạng trái phép.

**Điều 5 khoản 4 Nghị định 356/2025/NĐ-CP**, có hiệu lực **01/01/2026**, quy định đối với yêu cầu xóa **đúng thủ tục**: phản hồi và cung cấp thông tin về thủ tục trong **02 ngày làm việc**; thực hiện trong **20 ngày**; nếu cần yêu cầu bên xử lý/bên thứ ba cung cấp, xóa hoặc hạn chế xử lý thì thời hạn **30 ngày**. Khi có điều kiện gia hạn do mức độ phức tạp, nghị định cho phép **tối đa một lần không quá 20 ngày**, yêu cầu thông báo lý do và chứng minh tính cần thiết, hợp lý của việc gia hạn.

**Cần xác minh kỹ** khi áp dụng thực tế: điều kiện thế nào là yêu cầu đúng thủ tục, cách xác định mốc bắt đầu và tính thời hạn, trường hợp không được xóa, trách nhiệm theo vai trò, nghĩa vụ chuyên ngành và khả năng có văn bản sửa đổi sau thời điểm tài liệu này được biên soạn. Không lấy thời hạn GDPR thay thế thời hạn của Việt Nam, và ngược lại.

Nguồn chính thức: [Luật số 91/2025/QH15 trên Công báo Chính phủ](https://congbao.chinhphu.vn/van-ban/luat-so-91-2025-qh15-45578.htm); [Nghị định số 356/2025/NĐ-CP trên Cổng văn bản Chính phủ](https://vanban.chinhphu.vn/?classid=1&docid=216387&pageid=27160).

### 3.3. So sánh để không nhập nhằng

| Vấn đề | GDPR | Khung Việt Nam nêu trên |
| --- | --- | --- |
| Quyền liên quan | Điều 17: *right to erasure* | Điều 4 và Điều 14 Luật 91/2025: quyền yêu cầu xóa và các trường hợp xóa/hủy |
| Điều kiện | Các căn cứ tại Điều 17(1) và ngoại lệ Điều 17(3) | Điều kiện, trường hợp theo Điều 14, giới hạn Điều 4(3), Điều 19 và quy định khác |
| Thời hạn | Theo Điều 12 và tình huống áp dụng; nguyên tắc không chậm trễ | Theo Điều 5 Nghị định 356/2025 với điều kiện yêu cầu đúng thủ tục |
| Bên nhận/bên xử lý | Nghĩa vụ liên quan Điều 17(2), Điều 19 tùy tình huống | Trách nhiệm yêu cầu bên xử lý/bên thứ ba khi cần theo Điều 14 và hướng dẫn |
| Từ chối/hạn chế | Phải có căn cứ/ngoại lệ và phản hồi phù hợp | Phải xác định lý do hợp lệ, thông báo khi không thể xóa vì lý do chính đáng |
| Công việc kỹ thuật | Xóa an toàn, kiểm tra bản sao và việc tiếp tục xử lý | Xóa/hủy an toàn, ngăn khôi phục trái phép, quản trị xóa tại các bên liên quan |

**Kết luận:** Một hệ thống đa quốc gia có thể cần quy tắc xử lý yêu cầu **theo chế độ pháp lý và dữ liệu cụ thể**, không lập một cờ \`can_delete=true\` toàn cục rồi áp dụng cho mọi hoạt động.

## 4. Khi nào cần xem xét xóa, khi nào cần xem xét ngoại lệ?

Không nên bắt đầu bằng “xóa toàn bộ” hoặc “không xóa”. Trước tiên chia dữ liệu theo **mục đích và nghĩa vụ đang áp dụng**.

| Nhóm tình huống | Ví dụ | Câu hỏi cần làm rõ |
| --- | --- | --- |
| Mục đích đã kết thúc | Khóa học hoàn thành, dữ liệu thử không còn dùng | Còn căn cứ hoặc mục đích hợp lệ khác không? |
| Rút lại đồng ý | Người dùng tắt cá nhân hóa dựa trên consent | Có căn cứ xử lý khác cho phần dữ liệu đó không, quyền và hệ quả gì? |
| Xử lý ngoài phạm vi hoặc trái luật | SDK gửi dữ liệu vượt mục đích, dự án thử nghiệm sai | Biện pháp dừng, xóa, điều tra và nghĩa vụ thông báo/khắc phục nào cần thiết? |
| Hết thời hạn lưu | Dữ liệu đã qua mốc retention và không còn ngoại lệ | Có bản sao, đối tác hoặc hold nào hợp lệ không? |
| Yêu cầu chủ thể | Người dùng yêu cầu xóa dữ liệu đã cung cấp | Danh tính, quyền đại diện, hệ thống liên quan và điều kiện áp dụng? |
| Nghĩa vụ chứng từ/thuế/kế toán | Một phần thông tin trên hóa đơn cần lưu hợp lệ | Điều khoản nào, loại chứng từ, thời hạn, trường cụ thể nào? |
| Tranh chấp hoặc yêu cầu pháp lý | Hồ sơ liên quan vụ việc cần bảo toàn theo căn cứ có hiệu lực | Phạm vi, phê duyệt, thời hạn và điều kiện gỡ legal hold? |
| Dữ liệu về nhiều người | Ticket hỗ trợ có người mua, người giao, nhân viên | Xóa thông tin của A có làm ảnh hưởng quyền/lợi ích của B? |
| Dữ liệu suy luận/dẫn xuất | Điểm sở thích, hồ sơ quảng cáo, tập dữ liệu huấn luyện | Có còn liên quan đến cá nhân và đang được dùng như thế nào? |

**Lý do “hệ thống khó xóa” không tự là ngoại lệ pháp lý.** Nó là trở ngại kỹ thuật cần đánh giá, thiết kế xử lý và thông tin phù hợp, trong khi các ngoại lệ đúng phải có căn cứ rõ ràng từ luật áp dụng.

### Không đồng nhất xóa với rút lại đồng ý

Rút lại đồng ý ảnh hưởng đến hoạt động xử lý dựa trên sự đồng ý theo quy định. Quyền xóa có **điều kiện và phạm vi riêng**. Một người có thể rút lại đồng ý tiếp thị nhưng vẫn có giao dịch đang thực hiện; một yêu cầu xóa có thể cần giữ lại chứng từ hợp lệ. Thiết kế phải **tách trạng thái consent, trạng thái tài khoản, quyền truy cập và quyết định xóa theo từng dataset**.

## 5. Phân biệt yêu cầu xóa với xử lý hết hạn định kỳ

Hai nguồn kích hoạt khác nhau nhưng có thể dùng chung hạ tầng xóa:

| Khía cạnh | Yêu cầu của chủ thể (DSAR) | Xóa theo lịch retention |
| --- | --- | --- |
| Kích hoạt | Cá nhân/người đại diện gửi yêu cầu | Chính sách và thời điểm hết hạn/mục đích kết thúc |
| Điều kiện đầu vào | Danh tính, thẩm quyền, phạm vi yêu cầu, quyền và ngoại lệ | Mốc tính, loại dữ liệu, nghĩa vụ giữ, legal hold, trạng thái |
| Phạm vi tra cứu | Dữ liệu liên quan đến cá nhân trong các hệ thống | Dữ liệu theo tập, tuổi đời và quy tắc lưu |
| Quyết định | Có thể xóa toàn phần, một phần, chưa đủ điều kiện hoặc không thực hiện phần cụ thể | Xóa/hủy/ẩn danh theo quy tắc được phê duyệt |
| Phản hồi | Trả thông tin theo thủ tục và thời hạn pháp luật áp dụng | Giám sát, báo cáo vận hành và kiểm toán |
| Bằng chứng | Case ID, quyết định, kết quả từng hệ thống, thông tin cho người yêu cầu | Job ID, dataset, số lượng/kết quả, lỗi và cách xử lý |

**Privacy by Design:** Nếu thiết kế hệ thống có khả năng xóa đúng lúc theo retention, xử lý yêu cầu cá nhân dễ hơn nhiều. Nhưng công cụ retention không tự đủ cho yêu cầu xóa, vì nó có thể thiếu xác minh chủ thể và xử lý ngoại lệ.

## 6. Quy trình chín bước xử lý một yêu cầu xóa

### Bước 1 — Tiếp nhận và tạo hồ sơ yêu cầu

Có kênh dễ tìm: phần cài đặt quyền riêng tư, web form, support hoặc phương thức đã công bố. Đặt \`request_id\`, thời điểm nhận, kênh, nội dung yêu cầu, nhóm chủ thể, người xử lý và chế độ pháp lý cần đánh giá. **Không bắt buộc mọi người phải có tài khoản**: người nhận hàng do người mua nhập hộ hoặc người được nhắc trong ảnh cũng có thể có dữ liệu liên quan.

**Đầu ra:** hồ sơ yêu cầu với trạng thái \`RECEIVED\`, deadline dự kiến và người sở hữu.

### Bước 2 — Xác minh danh tính và thẩm quyền tương xứng

Trước khi xóa dữ liệu của một người, cần hạn chế nguy cơ kẻ giả mạo yêu cầu xóa tài khoản người khác. Chọn phương pháp xác minh đủ đáng tin theo ngữ cảnh: đăng nhập và xác thực bổ sung khi cần, xác minh kênh liên hệ đã có, mã đơn/sự kiện cùng yếu tố phù hợp, hoặc kiểm tra giấy ủy quyền nếu có người đại diện. Tránh thu **quá nhiều giấy tờ định danh mới** nếu có phương án ít dữ liệu hơn.

**Đầu ra:** \`IDENTITY_VERIFIED\` hoặc \`AWAITING_VERIFICATION\`, với bằng chứng tối thiểu và biện pháp bảo vệ dữ liệu.

### Bước 3 — Xác định phạm vi yêu cầu

Làm rõ người đó muốn xóa một bản ghi, mục đích cụ thể, lịch sử xử lý hay đóng tài khoản. Không diễn giải “không nhận quảng cáo nữa” thành lệnh xóa toàn bộ đơn hàng. Nếu nội dung mơ hồ, hướng dẫn người yêu cầu theo cách không gây cản trở bất hợp lý và ghi phạm vi đã xác định.

**Đầu ra:** \`scope\` gồm nhóm dữ liệu, mục đích, hệ thống và những câu hỏi còn phải xác minh.

### Bước 4 — Tìm dữ liệu liên quan trong toàn bộ hệ thống

Dùng data inventory, purpose register, data map và lineage: tài khoản, giao dịch, log, warehouse, cache, search index, file xuất, ticket, ảnh/âm thanh, dữ liệu suy luận, nhà cung cấp và backup. Tìm theo ID nội bộ được phép; kiểm tra dữ liệu liên quan đến người không có tài khoản và dữ liệu phi cấu trúc.

**Đầu ra:** \`data_location_matrix\` với mỗi dataset, owner, loại dữ liệu, liên hệ tới chủ thể, nguồn và bên nhận.

### Bước 5 — Đánh giá quyền, căn cứ giữ và ngoại lệ trên từng nhóm dữ liệu

Legal/Privacy cùng owner nghiệp vụ và kỹ thuật rà soát mục đích còn hiệu lực, quy định chuyên ngành, dữ liệu người khác, nghĩa vụ chứng từ, legal hold và loại dữ liệu nhạy cảm. Ghi rõ **xóa**, **giữ có giới hạn và căn cứ**, **hạn chế tạm thời**, **không thuộc dữ liệu cá nhân trong phạm vi**, hoặc **cần xác minh thêm**.

**Đầu ra:** bảng quyết định có điều khoản/điều kiện, nguồn bằng chứng, người duyệt và thời hạn xử lý.

### Bước 6 — Ngăn dữ liệu tái sinh hoặc tiếp tục được xử lý ngoài phạm vi

Tùy trường hợp, cần dừng event producer, job cá nhân hóa, email marketing, đồng bộ CRM, thiết bị client hoặc đồng bộ tài khoản trước khi xóa. Nếu xóa bảng chính nhưng hàng đợi cũ hoặc ETL ngày hôm sau tạo lại hồ sơ, yêu cầu có thể thất bại. Các hoạt động cần tiếp tục theo căn cứ khác phải được tách và giới hạn.

**Đầu ra:** kế hoạch chặn luồng tái tạo, các dependency và chính sách xử lý khi tác vụ đang chờ.

### Bước 7 — Thực thi xóa/hủy/khử nhận dạng theo quyết định

Engineering/Data vận hành xóa ở kho được phép, hệ thống phụ, chỉ mục, cache, file export, dữ liệu dẫn xuất, job và nhà cung cấp. Mỗi thao tác có trạng thái, cơ chế retry an toàn, phân quyền và log metadata. Bản ghi thuộc ngoại lệ hợp lệ được giữ **riêng mục đích và quyền truy cập** chứ không phải sao lưu toàn bộ trong “kho tránh xóa”.

**Đầu ra:** trạng thái thực hiện theo hệ thống; lỗi và phần cần kiểm tra tồn tại rõ ràng.

### Bước 8 — Xác minh kết quả, xử lý backup và khôi phục

Đọc lại dữ liệu qua đường truy xuất có thẩm quyền; kiểm tra index/cache/warehouse, khả năng query theo ID liên quan, xác nhận nhà cung cấp; thử các tác vụ có thể tạo lại dữ liệu. Với backup không hỗ trợ xóa chọn lọc tức thì, xem chính sách luân chuyển, hạn chế truy cập, thời điểm hết hạn và cơ chế áp dụng danh sách xóa khi restore để tránh **khôi phục trái phép** dữ liệu đã được xử lý xóa.

**Đầu ra:** bằng chứng \`VERIFIED\` cho phần đã hoàn thành và vấn đề còn mở cho phần chưa xác minh.

### Bước 9 — Phản hồi, lưu dấu vết tối thiểu và đóng case

Phản hồi theo thời hạn áp dụng, phân biệt dữ liệu đã xóa, còn được giữ hợp lệ và những phần chưa thể hoàn thành, giải thích phù hợp quyền của chủ thể. Chỉ đóng case khi có tiêu chí rõ ràng; không đánh dấu \`COMPLETED\` chỉ vì job đã được đưa vào hàng đợi.

**Đầu ra:** thư/biên nhận kết quả và audit metadata tối thiểu, có retention riêng.

### Sơ đồ quy trình

~~~mermaid
flowchart TD
    A["Tiếp nhận yêu cầu xóa"] --> B["Xác minh danh tính / đại diện"]
    B --> C{"Yêu cầu và<br/>thẩm quyền hợp lệ?"}
    C -->|"Chưa rõ"| D["Yêu cầu xác minh bổ sung<br/>tối thiểu và theo dõi deadline"]
    C -->|"Có"| E["Xác định phạm vi và tìm dữ liệu<br/>trong inventory / lineage"]
    E --> F["Legal/Privacy phân loại<br/>xóa / giữ hợp lệ / ngoại lệ"]
    F --> G["Chặn luồng xử lý/tái tạo<br/>không còn được phép"]
    G --> H["Thực thi xóa ở hệ thống<br/>chính, phụ, vendor"]
    H --> I{"Đã xác minh kết quả<br/>và các bản sao?"}
    I -->|"Chưa"| J["Retry, điều tra lỗi,<br/>escalation và phản hồi phù hợp"]
    J --> I
    I -->|"Đã đạt phạm vi hợp lệ"| K["Phản hồi, lưu bằng chứng tối thiểu<br/>và đóng case"]
~~~

## 7. Bảng quyết định: dữ liệu nào xóa, dữ liệu nào tiếp tục giữ?

Ví dụ một hệ thống thương mại điện tử có người mua An và người nhận hàng Bình:

| Dữ liệu | Mục đích và nơi lưu | Hướng đánh giá khi An yêu cầu xóa | Điểm phải xác minh |
| --- | --- | --- | --- |
| Hồ sơ marketing của An | CRM, nền tảng email | Xem nghĩa vụ ngừng/xóa theo điều kiện áp dụng | Căn cứ, trạng thái đồng ý/đối tượng nhận, dữ liệu ở vendor |
| Tài khoản đăng nhập của An | Auth, user DB | Xem khả năng xóa/đóng và các quyền đang hoạt động | Giao dịch chưa kết thúc, quyền truy cập, bảo mật |
| Lịch sử gợi ý sản phẩm của An | Model features, analytics | Xem xóa dữ liệu cá nhân dẫn xuất và chặn tái sinh | Cách liên kết ID, cache, model, retention |
| Chứng từ thuộc nghĩa vụ giữ | Kho hóa đơn/chứng từ | Có thể cần giữ đúng phạm vi/điều kiện | Văn bản, loại hồ sơ, thời hạn và giới hạn dùng |
| Địa chỉ và điện thoại người nhận Bình | Đơn hàng/giao vận | Không được xóa hoặc tiết lộ tùy tiện chỉ vì An yêu cầu | Dữ liệu liên quan nhiều chủ thể, nghĩa vụ giao hàng và quyền của Bình |
| Ticket của An có nhắc Bình | Support/attachments | Cần đánh giá các phần dữ liệu của từng cá nhân | Quyền của các bên, giữ thông tin làm bằng chứng |
| Request log/backup | Logging/recovery | Xem mục đích, retention và giải pháp xóa/khôi phục | Loại thông tin, quyền xem, backup vòng quay |
| Dữ liệu tổng hợp | Báo cáo doanh thu nhóm | Có thể không còn liên quan cá nhân sau khi tổng hợp hợp lệ | Khả năng tái nhận dạng theo nhóm và dữ liệu bổ trợ |

**Không dùng một trường \`delete_all=true\` thay cho bảng quyết định.** Nên có \`dataset_id\`, \`purpose_id\`, \`decision\`, \`legal_review_ref\`, \`retention_ref\`, \`execution_status\` và \`verification_status\` cho từng phạm vi.

## 8. Định vị dữ liệu: bắt đầu từ bản đồ thay vì xóa bằng phỏng đoán

Một yêu cầu xóa thường đi qua nhiều nguồn. **Data discovery** và **data mapping** quyết định khả năng đáp ứng:

| Nguồn / nơi lưu | Cần tìm gì? | Kiểm chứng thế nào? |
| --- | --- | --- |
| Database chính | Tài khoản, hồ sơ, giao dịch, quan hệ nhiều người | Truy vấn có thẩm quyền theo khóa liên kết, kiểm tra bản ghi còn tồn tại |
| Database replica/cache | Bản sao, session, dữ liệu xem nhanh | Phân tích TTL, invalidation, dữ liệu có thể được ghi trở lại |
| Search index | Tài liệu được lập chỉ mục, trường gợi ý | Kiểm tra index sau xóa và job reindex |
| Data warehouse / BI | Event, bảng dẫn xuất, bản xuất phân tích | Tìm lineage từ dataset nguồn, schema, khóa liên kết |
| Log và telemetry | ID truy cập, email vô tình ghi, payload, sự kiện | Kiểm soát truy cập, chính sách retention, kiểm tra dữ liệu thừa |
| Files, email, support | CSV, PDF, ticket, ảnh, âm thanh, ghi chú | Kênh lưu, owner, quyền đọc, bản sao và dữ liệu nhiều chủ thể |
| Queue/stream | Event chưa được tiêu thụ, retry, dead-letter | Chặn consumer, loại/bỏ tác vụ hoặc áp dụng chính sách mới |
| Sao lưu và snapshot | Backup theo chu kỳ, bản DR và offsite | Lịch luân chuyển, quyền restore, khả năng tái đưa dữ liệu trở lại |
| Nhà cung cấp | Email/SMS, thanh toán, cloud, analytics, vận chuyển | Vai trò xử lý, thông báo xóa/hạn chế, API và bằng chứng bên nhận |
| Dữ liệu AI/dẫn xuất | Feature store, embedding, điểm phân loại, tập training | Khả năng nhận diện và nguồn dữ liệu, phương án xóa/khắc phục |

### Một bản ghi có thể liên quan nhiều người

Đơn hàng có email người mua, địa chỉ người nhận và danh tính nhân viên giao. **Không vì An có quyền yêu cầu xóa dữ liệu của mình mà tự xóa mọi dữ liệu liên quan đến Bình**, hoặc cung cấp cho An toàn bộ thông tin riêng của Bình. Thiết kế quan hệ \`subject ↔ dataset/record ↔ role\` để quyết định phần nào thuộc quyền, và đưa trường hợp phức tạp sang Legal/Privacy review.

### Người không có tài khoản vẫn có dữ liệu

Người nhận hàng, người giới thiệu ứng viên hoặc người trong ảnh có thể không đăng nhập được. Quy trình cần cổng tiếp nhận khác và xác minh tương xứng, không tự từ chối do “không có user ID”.

## 9. Thiết kế kiến trúc xóa an toàn và có thể thử nghiệm

### 9.1. Chia tầng quyết định và tầng thực thi

Không để một API công khai nhận \`email\` rồi xóa thẳng dữ liệu của bất kỳ người nào chỉ dựa trên tham số đó. Một thiết kế đáng tin cậy có thể gồm:

1. **Request intake**: tiếp nhận, chống lạm dụng, phân loại loại quyền.
2. **Identity/authority verification**: xác thực chủ thể/người đại diện và quyền yêu cầu.
3. **Privacy decision**: xác định phạm vi hợp lệ và ngoại lệ với owner có thẩm quyền.
4. **Data locator**: map người–dataset–purpose–vị trí và những bên nhận.
5. **Deletion orchestrator**: lập kế hoạch, chạy tác vụ, retry và kiểm soát trạng thái.
6. **Per-system worker**: adapter xóa/hủy/hạn chế theo hợp đồng dữ liệu đã duyệt.
7. **Verification & communication**: xác nhận, ghi bằng chứng tối thiểu, phản hồi.

Không nhất thiết mỗi bước là microservice riêng. Quan trọng là **phân quyền, phân tách quyết định pháp lý với thao tác kỹ thuật và khả năng chứng minh**.

### Sơ đồ thực thi

~~~mermaid
flowchart LR
    U["Chủ thể / người đại diện"] --> I["DSAR intake"]
    I --> V["Xác minh / rà soát phạm vi"]
    V --> P["Privacy decision"]
    P --> O["Deletion orchestrator"]
    O --> A["User/Account DB"]
    O --> W["Analytics/Warehouse"]
    O --> S["Search/Cache"]
    O --> Q["Queue/Job"]
    O --> T["Vendor connector"]
    O --> B["Backup / restore policy"]
    A --> R["Verification + evidence"]
    W --> R
    S --> R
    Q --> R
    T --> R
    B --> R
    R --> I
~~~

### 9.2. Dùng kế hoạch xóa có trạng thái

Đề xuất trạng thái ở cấp case:

| Trạng thái | Ý nghĩa |
| --- | --- |
| \`RECEIVED\` | Nhận được yêu cầu, chưa xác minh đầy đủ |
| \`AWAITING_VERIFICATION\` | Đang chờ xác minh danh tính hoặc quyền đại diện |
| \`SCOPED\` | Đã xác định phạm vi và hệ thống cần xem |
| \`UNDER_REVIEW\` | Đang đánh giá điều kiện, ngoại lệ hoặc dữ liệu nhiều chủ thể |
| \`APPROVED_FOR_EXECUTION\` | Kế hoạch cho phần đủ điều kiện đã được xác nhận |
| \`IN_PROGRESS\` | Đang xóa hoặc xử lý ở các hệ thống |
| \`PARTIALLY_COMPLETED\` | Một phần thành công, phần khác còn phụ thuộc/lỗi/ngoại lệ |
| \`VERIFYING\` | Đang xác minh bản sao, vendor và chống tái sinh |
| \`COMPLETED\` | Phạm vi được duyệt đã hoàn thành và xác minh theo tiêu chí |
| \`CLOSED_WITH_EXCEPTIONS\` | Đã giải quyết theo phạm vi pháp lý và phản hồi rõ phần giữ/không thể xóa |
| \`ESCALATED\` | Cần xử lý tranh chấp, lỗi, nguy cơ hoặc quyết định đặc biệt |

**Không đặt \`COMPLETED\` khi chỉ vừa phát message xóa.** Có thể có trạng thái riêng ở từng hệ thống: \`QUEUED\`, \`RUNNING\`, \`SUCCEEDED\`, \`FAILED\`, \`NOT_APPLICABLE\`, \`LEGALLY_RETAINED\`, \`VERIFIED\`.

### 9.3. Idempotency và xử lý lỗi

Một yêu cầu có thể gửi lại do mạng lỗi. Tác vụ \`erase(request_id, dataset_id, subject_ref)\` nên có tính **idempotent**: chạy lại không gây xóa nhầm dữ liệu của người khác và không đảo trạng thái. Retry có giới hạn, backoff, hàng đợi lỗi, cảnh báo và đường xử lý thủ công phải được thiết kế.

### 9.4. Chống cạnh tranh với tác vụ đang xử lý

Một event cũ có thể đến sau lệnh xóa và tạo lại hồ sơ marketing. Nên có **cơ chế nhận biết trạng thái mới**: kiểm tra trạng thái quyền/mục đích ở consumer, version tăng dần, hủy tác vụ chờ khi phù hợp hoặc từ chối tạo lại dữ liệu không còn được phép sử dụng. Việc áp dụng phải tránh chặn sai các hoạt động còn cơ sở hợp lệ.

## 10. Ví dụ giả mã xử lý yêu cầu xóa

~~~typescript
type Decision = "ERASE" | "RETAIN_RESTRICTED" | "REVIEW";

type ScopeItem = {
  datasetId: string;
  purposeId: string;
  subjectReference: string;
  decision: Decision;
  legalReviewRef: string;
};

type ErasureCase = {
  caseId: string;
  verifiedSubjectReference: string;
  authorizedRequest: boolean;
  scope: ScopeItem[];
};

async function executeApprovedErasure(dsar: ErasureCase) {
  if (!dsar.authorizedRequest) {
    throw new Error("Request is not authorized");
  }

  for (const item of dsar.scope) {
    if (item.decision === "REVIEW") {
      await markPendingReview(dsar.caseId, item);
      continue;
    }

    if (item.decision === "RETAIN_RESTRICTED") {
      await enforceRestrictedPurposeAndAccess(item);
      await recordMinimalOutcome(dsar.caseId, item, "RETAINED");
      continue;
    }

    // Mọi tác vụ cần được ràng buộc vào quyết định và đúng chủ thể.
    await blockUnauthorizedRecreation(item);
    const result = await eraseFromApprovedSystem(item, {
      idempotencyKey: dsar.caseId + ":" + item.datasetId
    });
    await recordMinimalOutcome(dsar.caseId, item, result.status);
  }

  // Không tuyên bố xong trước khi kiểm tra các bản sao và bên nhận.
  return verifyAllScopedOutcomes(dsar.caseId);
}
~~~

Đoạn code là **giả mã TypeScript**, không chạy độc lập và không đủ bảo đảm an toàn production. Những hàm được gọi cần triển khai xác thực, phân quyền, kiểm tra scope/điều kiện pháp lý đã duyệt, transaction, xử lý dependency, đồng bộ vendor, kiểm soát log, kiểm tra kết quả và bảo vệ khỏi truy cập trái phép. Không dùng địa chỉ email thô làm khóa xóa nếu email có thể thuộc nhiều chủ thể hoặc chưa xác minh sở hữu.

### Đặt kiểm soát trước side effect

Một lệnh xóa có thể có tác động không thể đảo ngược. Cần chắc chắn case đã được phê duyệt, dataset có đúng liên kết với chủ thể, không có nhiệm vụ hợp lệ bị hủy nhầm và dữ liệu của người khác được bảo vệ. Với thao tác nhạy cảm, có thể dùng phê duyệt hai người hoặc kênh có kiểm soát theo rủi ro và chính sách nội bộ.

## 11. Backup, snapshot và nguy cơ hồi sinh dữ liệu

**Backup** là một trong những điểm khó nhất. Một bản sao toàn bộ cơ sở dữ liệu có thể được mã hóa, đặt offline, giữ theo vòng quay và không cho sửa từng bản ghi. Tránh hai tuyên bố không có căn cứ:

- “Tất cả backup đã xóa ngay” khi chưa có cơ chế chứng minh.
- “Dữ liệu trong backup không bao giờ cần xử lý” khi không có căn cứ và chính sách phù hợp.

### 11.1. Phân loại bản sao

| Loại | Vấn đề | Biện pháp cần xem |
| --- | --- | --- |
| Replica đang phục vụ truy vấn | Có thể tiếp tục trả dữ liệu sau xóa | Đồng bộ, xác nhận replication và kiểm tra read path |
| Cache/session | Có thể còn thông tin hiển thị | Invalidate/TTL, chặn repopulate |
| Index tìm kiếm | Có thể vẫn tìm thấy dữ liệu đã xóa | Xóa index, reindex đúng nguồn, kiểm thử |
| Snapshot ngắn hạn | Không nhất thiết hỗ trợ xóa chọn lọc | Giới hạn truy cập, vòng quay, ngăn phục hồi trái phép |
| Backup phục hồi thảm họa | Có thể chứa bản ghi ở thời điểm trước xóa | Chính sách retention, kiểm soát restore và reapplied deletion |
| File xuất thủ công | Có thể ở máy nhân viên và khó truy tìm | Kiểm kê, giới hạn export, xác nhận xử lý theo quy trình |
| Dữ liệu bên thứ ba | Không nằm dưới quyền thao tác trực tiếp | Hợp đồng, lệnh xóa/hạn chế và bằng chứng xác nhận |

### 11.2. Deletion ledger và khôi phục

Một giải pháp vận hành có thể sử dụng **ledger các yêu cầu đã được xử lý** (chỉ metadata và định danh kỹ thuật tối thiểu) để đối chiếu khi restore snapshot cũ. Trước khi mở lại hệ thống phục hồi cho người dùng hoặc job, áp dụng các quyết định xóa/hạn chế cần thiết theo thứ tự hợp lệ, kiểm thử và đánh dấu kết quả.

Ledger không phải kho “giữ toàn bộ hồ sơ cá nhân để biết từng xóa ai”. Nó vẫn là dữ liệu có thể liên quan đến cá nhân, cần mục đích, quyền truy cập, thời hạn và cơ chế xử lý phù hợp; không dùng làm lý do tái tạo dữ liệu marketing hay giám sát người dùng.

### 11.3. Xóa bằng khóa mã hóa

*Cryptographic erasure* (hủy khả năng giải mã bằng cách hủy khóa phù hợp) có thể hữu ích với dữ liệu lưu theo khóa tách biệt, nhưng chỉ an toàn khi xác minh **không còn bản rõ, bản sao, khóa dự phòng hoặc đường khôi phục khác**. Không tự quảng cáo “đã xóa tuyệt đối” chỉ vì xóa một khóa trong hệ thống chưa được thiết kế cho cơ chế này.

## 12. Dữ liệu dẫn xuất, analytics và AI

Một yêu cầu xóa dữ liệu có thể liên quan đến dữ liệu **suy luận và dẫn xuất**, không chỉ form gốc.

| Đối tượng | Có thể liên quan đến cá nhân như thế nào? | Cần làm rõ |
| --- | --- | --- |
| Sự kiện analytics có user ID | Có thể liên kết trực tiếp/gián tiếp | Có còn mục đích hợp lệ? Xóa/giới hạn ở đâu? |
| Điểm sở thích theo tài khoản | Suy luận gắn với một người | Có cần xóa trong feature store và serving cache? |
| Embedding của nội dung cá nhân | Có thể cho phép truy vết nội dung/danh tính trong bối cảnh | Nguồn, khả năng tái nhận dạng, các bản sao và index |
| Tập dữ liệu huấn luyện có bản ghi thật | Có thể chứa dữ liệu cá nhân hoặc nội dung người khác | Phạm vi cần xóa, phiên bản dữ liệu, nhà cung cấp và quy trình |
| Trọng số mô hình đã huấn luyện | Không thể kết luận tự động mọi trọng số là dữ liệu cá nhân hoặc không | Đánh giá khả năng ghi nhớ, trích xuất, liên kết và nghĩa vụ áp dụng |
| Báo cáo tổng hợp | Có thể không xác định được cá nhân nếu tổng hợp phù hợp | Kích thước nhóm, dữ liệu ngoại lệ, khả năng tái nhận dạng |

**Tránh các cực đoan:** Không tự coi mọi model là cần huấn luyện lại chỉ vì có yêu cầu xóa; cũng không khẳng định mọi dữ liệu đã đưa vào mô hình trở nên ẩn danh. Cần đánh giá kỹ thuật và pháp lý theo dữ liệu, mô hình, khả năng suy luận, mục đích và tính khả thi, đặc biệt với hệ thống có tác động cao.

### Ví dụ: gợi ý khóa học

Nếu người học An muốn xóa dữ liệu cá nhân hóa, kiểm tra ít nhất: lịch sử sở thích, sự kiện học tập sử dụng cho gợi ý, feature store, vector index, bảng gợi ý đã tạo và cache. Sau đó xem tập training, mô hình, các bản sao và bên nhận theo quy trình đánh giá đã được phê duyệt. Không kết luận đã hoàn thành chỉ bằng cách xóa \`recommendations\` của An.

## 13. Bên xử lý, nhà cung cấp và dữ liệu đã công khai

### 13.1. Phải biết đã chia sẻ dữ liệu đến đâu

Một tổ chức có thể dùng nhà cung cấp lưu trữ, email, thanh toán, analytics, cloud, hỗ trợ, chuyển phát hoặc dịch vụ AI. Data map cần ghi **bên nhận, phạm vi dữ liệu, mục đích, vai trò, quốc gia/vị trí xử lý có liên quan, cách gửi và kênh yêu cầu xóa**.

### 13.2. Không đồng nhất “đã gửi yêu cầu” với “đã xóa”

Đối với bên xử lý, ghi tối thiểu:

1. Đã xác định bên nhận và quan hệ dữ liệu liên quan.
2. Yêu cầu được gửi qua kênh đúng thẩm quyền, có mã tham chiếu.
3. Bên nhận xác nhận đã tiếp nhận và phạm vi phải xử lý.
4. Có kết quả thực hiện, trường hợp ngoại lệ và thời điểm.
5. Có bằng chứng phù hợp hoặc cơ chế kiểm chứng, không chỉ email “đã nhận”.

Nếu bên nhận thất bại hoặc từ chối, phải có owner xử lý, thời hạn, hợp đồng và đường escalation. Không đóng case bằng cách đánh dấu tất cả vendor “success” khi chưa nhận kết quả.

### 13.3. Dữ liệu đã công khai

Đăng bài công khai, ảnh trên trang cộng đồng hoặc thông tin đã được lập chỉ mục có thể tạo tình huống khó. Khi phải xóa theo pháp luật áp dụng, cần xem việc gỡ tại nguồn, bản sao, liên kết, thông báo cho các bên liên quan và giới hạn thực tế. **Không thể hứa xóa được mọi ảnh chụp màn hình hoặc bản sao độc lập trên toàn Internet**, nhưng cũng không dùng tính khó đó để bỏ qua phần nghĩa vụ còn có thể thực hiện.

### 13.4. Bên thứ ba có căn cứ xử lý độc lập

Một bên nhận có thể có nghĩa vụ riêng hoặc vai trò kiểm soát độc lập; không giả định mọi bên nhận đều phải xóa theo cùng một lệnh kỹ thuật. Legal/Privacy cần xác định cơ sở, trách nhiệm thông tin và chuyển tiếp yêu cầu, trong khi Engineering theo dõi những hành động thực tế mà tổ chức có quyền yêu cầu.

## 14. Mẫu hồ sơ yêu cầu xóa và ma trận thực thi

Mẫu YAML dưới đây là **cấu trúc vận hành minh họa**, không phải mẫu pháp lý bắt buộc. Sử dụng định danh giả lập; không ghi họ tên, giấy tờ tùy thân, token hoặc dữ liệu bí mật thật vào tài liệu học tập.

~~~yaml
case_id: "DSAR-ERASE-EXAMPLE-042"
request_type: "ERASURE"
requested_at: "2026-11-30T09:30:00+07:00"
jurisdiction_review: "pending_privacy_confirmation"
requester:
  subject_ref: "subject-example-01"
  actor_role: "data_subject"
  authority_check: "verified_for_example"
request_scope:
  requested_purposes:
    - "P-MARKETING"
    - "P-PERSONALIZATION"
  include_account_closure: true
identity_evidence_ref: "restricted-verification-record"
case_owner: "Privacy Operations"
legal_review:
  status: "pending"
  review_ref: "restricted-legal-review"
deadline:
  framework: "pending_jurisdiction_confirmation"
  acknowledgement_due: "calculated_by_case_management"
  completion_due: "calculated_by_case_management"
data_locations:
  - dataset_id: "DS-PREFERENCES"
    purpose_id: "P-PERSONALIZATION"
    decision: "ERASE"
    execution_status: "PENDING"
    verify_status: "PENDING"
  - dataset_id: "DS-INVOICE"
    purpose_id: "P-STATUTORY-RECORD"
    decision: "REVIEW"
    reason_ref: "verify_retention_obligation"
    execution_status: "NOT_STARTED"
  - dataset_id: "DS-EMAIL-VENDOR"
    purpose_id: "P-MARKETING"
    decision: "ERASE"
    recipient_ref: "approved-vendor"
    execution_status: "PENDING_VENDOR"
controls:
  prevent_recreation: true
  avoid_raw_pii_in_audit: true
  review_legal_holds: true
  check_backup_restore: true
notifications:
  acknowledgement: "pending"
  final_response: "pending"
verification:
  completed_scope: []
  open_items: []
  owner: "Privacy Operations"
review_triggers:
  - "new_data_location_discovered"
  - "vendor_failure"
  - "exception_reassessment"
  - "restore_reintroduces_data"
~~~

### Bảng theo dõi per-system

| Dataset / nơi xử lý | Liên kết đến cá nhân | Quyết định | Trạng thái kỹ thuật | Bằng chứng cần có |
| --- | --- | --- | --- | --- |
| Profile DB | user_id có thẩm quyền | ERASE | VERIFIED | Truy vấn sau xóa, không còn bản ghi trong phạm vi |
| Analytics | event/correlation ID | ERASE hoặc REVIEW | IN_PROGRESS | Job kết quả và kiểm tra output |
| Search index | document ID | ERASE | PENDING | Kiểm tra query/reindex |
| Nhà gửi email | vendor contact ID | ERASE | PENDING_VENDOR | Xác nhận theo kênh/hợp đồng, kiểm tra nếu khả thi |
| Hóa đơn | record ID | REVIEW/RETAIN_RESTRICTED | NOT_APPLICABLE_TO_DELETE | Cơ sở lưu và thời hạn đã xác minh |
| Backup | snapshot identifier | Theo chính sách phù hợp | CONTROLLED_RETENTION | Luân chuyển, quyền restore và replay yêu cầu |

**Lưu ý:** Một trạng thái \`RETAIN_RESTRICTED\` phải có căn cứ và giới hạn rõ. Không dùng nhãn này như ngăn chứa vô thời hạn dành cho mọi bản ghi xóa không thành công.

## 15. Kiểm thử quyền xóa dữ liệu: phải thử cả thất bại

| Ca kiểm thử | Hành động | Kết quả mong đợi |
| --- | --- | --- |
| Người dùng hợp lệ yêu cầu xóa | Xác thực chủ thể và gửi DSAR | Tạo case, xác định deadline theo chế độ, truy vết dữ liệu |
| Người lạ dùng email của người khác | Gửi yêu cầu từ kênh không được xác minh | Không xóa dữ liệu của người khác; có đường xác minh tương xứng |
| Người nhận không có tài khoản | Cung cấp yêu cầu và bằng chứng phù hợp | Có cách định vị dữ liệu và review quyền, không từ chối máy móc |
| Một record chứa hai người | An yêu cầu xóa ticket có dữ liệu Bình | Không xóa/lộ phần của Bình sai điều kiện; có review |
| Dữ liệu phải giữ hợp lệ | Xóa tài khoản có chứng từ thuộc nghĩa vụ | Chỉ giữ phần cần, hạn chế mục đích, phản hồi rõ |
| Vendor API timeout | Xóa dữ liệu ở bên xử lý | Retry an toàn, ghi lỗi, escalation, không tuyên bố toàn bộ xong |
| Hàng đợi cũ chạy sau xóa | Consumer xử lý event trước yêu cầu | Không tái tạo hồ sơ trái phạm vi sau xóa |
| Index còn dữ liệu | DB đã xóa nhưng search còn record | Phát hiện, chạy xử lý index và kiểm chứng |
| Bản sao lưu được phục hồi | Restore snapshot trước ngày xóa | Áp dụng lại quyết định xóa/hạn chế trước khi mở luồng sử dụng |
| Yêu cầu được gửi hai lần | Trùng case hoặc job retry | Idempotent, không xóa nhầm hoặc báo hoàn tất sai |
| Yêu cầu rút đồng ý | Chỉ có yêu cầu dừng cá nhân hóa | Không tự xóa hồ sơ thuộc mục đích khác mà chưa đánh giá |
| Job xóa thất bại một phần | DB thành công, vendor chưa xác nhận | PARTIALLY_COMPLETED; chỉ phản hồi phần đã xác minh |
| Thay luật/retention | Một hồ sơ trước đây thuộc ngoại lệ | Có trigger review, cập nhật quyết định và kế hoạch |

### Bộ kiểm thử tối thiểu cho một sản phẩm

1. **Test quyền và xác minh:** ai có thể yêu cầu xóa dữ liệu của ai?
2. **Test phạm vi:** một người – một mục đích – nhiều hệ thống; nhiều người – một bản ghi.
3. **Test propagation:** kho chính, cache, index, warehouse, vendor nhận trạng thái đúng.
4. **Test chống tái sinh:** event cũ, batch, restore backup.
5. **Test ngoại lệ:** giữ đúng dữ liệu có căn cứ, không giữ toàn bộ.
6. **Test bằng chứng:** phân biệt \`QUEUED\`, \`EXECUTED\`, \`VERIFIED\`.
7. **Test phản hồi:** nội dung đúng kết quả, không lộ dữ liệu bên thứ ba.

**Dùng dữ liệu mô phỏng** và môi trường được phép, tránh kiểm thử xóa bằng dữ liệu thật khi không cần. Không tạo thêm bảng sao chép mọi giá trị cá nhân để chứng minh đã xóa.

## 16. Vận hành thời hạn, gia hạn và thông tin cho chủ thể

### 16.1. Theo dõi deadline có ngữ cảnh pháp lý

Tạo đồng hồ thời hạn sau khi nhận yêu cầu theo luật áp dụng và quy tắc mốc tính đúng thủ tục. Case management phải tách **mốc nhận**, **mốc phản hồi ban đầu**, **mốc hoàn tất**, **mốc liên quan bên thứ ba**, **gia hạn (nếu hợp lệ)** và **mốc phản hồi cuối**. Không để kỳ SLA tự đặt của hệ thống thay thế quy định.

Ví dụ, với trường hợp thuộc **Nghị định 356/2025/NĐ-CP Điều 5(4)** ở Việt Nam, có các mốc phản hồi 02 ngày làm việc và xử lý 20/30 ngày như đã nêu, kèm điều kiện gia hạn. Một case thuộc GDPR theo Điều 12 cần theo mốc và quy tắc khác. Luật chuyên ngành, ngoại lệ và sửa đổi có thể ảnh hưởng; phải xác minh từng trường hợp.

### 16.2. Khi cần thêm thông tin xác minh

Yêu cầu bổ sung phải **tương xứng** với rủi ro xóa nhầm và quyền của người yêu cầu. Đừng buộc tất cả mọi người tải ảnh căn cước nếu đã có kênh xác thực tin cậy khác. Phải lưu trạng thái và tính deadline theo quy định; không tự động “đặt lại thời hạn” mỗi lần hỗ trợ hỏi thêm.

### 16.3. Khi phải từ chối hoặc chỉ đáp ứng một phần

Phản hồi nên nêu: phần nào đã được xử lý, phần nào chưa hoặc không được xóa, lý do và cơ sở phù hợp, quyền/kênh tiếp theo và thời gian dự kiến khi còn xử lý. Không tiết lộ thông tin bí mật, dữ liệu của người khác hoặc thông tin bị hạn chế công bố theo luật.

### 16.4. Không hứa hoàn tất trước khi có bằng chứng

Câu “Yêu cầu của bạn đã được tiếp nhận” khác với “Dữ liệu đã được xóa”. Nếu bên nhận đang xử lý hoặc backup còn thuộc kế hoạch được kiểm soát, phải diễn đạt đúng tình trạng, nghĩa vụ và giới hạn. Không dùng banner UI “Xóa tài khoản thành công” như bằng chứng pháp lý rằng toàn bộ dữ liệu đã bị xóa.

## 17. Ví dụ phản hồi cho người yêu cầu

Một phản hồi thực tế cần tùy chỉnh theo dữ liệu, kết quả và quy định. Mẫu dưới đây dành cho tình huống **đã kiểm tra phạm vi**, không phải văn bản có thể gửi tự động mọi trường hợp.

> **Chúng tôi đã tiếp nhận yêu cầu xóa dữ liệu của bạn** với mã tham chiếu [mã yêu cầu] vào [ngày]. Chúng tôi đang xác minh những dữ liệu liên quan trong các hệ thống và bên xử lý có liên quan, đồng thời xem xét các thông tin phải tiếp tục lưu theo nghĩa vụ pháp luật nếu có. Chúng tôi sẽ thông tin kết quả và những bước cần thiết theo thời hạn áp dụng qua kênh đã được xác minh.

Khi đã hoàn tất, có thể thông tin rõ từng nhóm:

> **Kết quả xử lý yêu cầu:** Chúng tôi đã xóa những dữ liệu phục vụ mục đích [mục đích] trong các hệ thống [nhóm hệ thống] và xác minh kết quả tương ứng. Một số hồ sơ thuộc [loại hồ sơ] tiếp tục được giữ với quyền truy cập hạn chế vì [căn cứ đã được xác minh] cho đến [mốc hoặc quy tắc đã xác định]. Đối với [bên nhận hoặc bản sao], trạng thái hiện tại là [đã xác minh/chưa hoàn thành theo phạm vi]. Bạn có thể liên hệ [kênh] để được giải thích về quyết định và quyền liên quan.

**Không điền lời hứa “đã xóa hoàn toàn” vào mẫu nếu hệ thống chưa thể chứng minh.** Và không đưa họ tên người mua, thông tin nhân viên hoặc dữ liệu của người khác vào phản hồi gửi cho người nhận hàng chỉ vì họ cùng xuất hiện trong một giao dịch.

## 18. Các tình huống biên cần phân tích riêng

### 18.1. Trẻ em và người đại diện

Khi cha mẹ/người giám hộ yêu cầu xóa thông tin của trẻ, xác minh thẩm quyền và điều kiện theo luật áp dụng. Không mặc định tài khoản của phụ huynh cho phép xóa mọi dữ liệu học tập hoặc bằng chứng của bên thứ ba. Khi quan hệ đại diện thay đổi, xem lại phạm vi quyền theo thủ tục phù hợp.

### 18.2. Tài khoản bị chiếm quyền

Kẻ tấn công có thể yêu cầu xóa để che dấu vết hoặc gây mất dữ liệu. Thiết kế xác minh bổ sung khi rủi ro cao, quyền hạn thao tác và quy trình bảo mật phù hợp; không dùng nguy cơ chung này để cản mọi yêu cầu xóa hợp lệ.

### 18.3. Hồ sơ có nhiều chủ thể

Một email/ticket/ảnh có thể chứa thông tin của nhiều cá nhân. Cần đánh giá việc xóa một đoạn, che thông tin, giới hạn truy cập hoặc giữ một số nội dung theo điều kiện được xác minh, thay vì xóa hoặc xuất nguyên bản cho một người.

### 18.4. Dữ liệu công khai trên Internet

Gỡ dữ liệu khỏi trang do tổ chức kiểm soát chưa đồng nghĩa xóa toàn bộ bản lưu trong máy tìm kiếm, CDN, đối tác hoặc bản sao độc lập. Phải phân biệt trách nhiệm mà tổ chức có thể trực tiếp thực hiện với yêu cầu thông báo, nỗ lực hợp lý hoặc quyền của bên khác theo luật.

### 18.5. Dữ liệu phải lưu theo quy định ngành

Hồ sơ thuế, kế toán, bảo hiểm, lao động, giao dịch tài chính hoặc hồ sơ tố tụng có thể chịu thời hạn riêng. Không tự gắn mọi thứ vào một biến \`retentionYears=10\`. Legal/Privacy và owner chuyên môn phải xác nhận văn bản, loại hồ sơ, thời điểm tính, quyền và biện pháp hạn chế trong khi giữ.

### 18.6. Xóa tại blockchain hoặc hệ thống khó thay đổi

Nếu dữ liệu cá nhân đã được đặt trên ledger không hỗ trợ sửa/xóa, đây là **vấn đề kiến trúc phải được đánh giá từ thiết kế**, không phải ngoại lệ pháp lý tự động. Có thể cần thiết kế tránh đưa dữ liệu cá nhân lên chuỗi hoặc dùng tham chiếu ngoài chuỗi; các giải pháp mã hóa/loại bỏ khóa phải được đánh giá thực tế và pháp lý.

### 18.7. Dữ liệu đã được ẩn danh

Nếu dữ liệu thực sự không còn có thể liên quan đến cá nhân theo đánh giá phù hợp, việc xử lý quyền xóa có thể khác dữ liệu vẫn nhận diện được. Nhưng không được tự gọi dữ liệu là ẩn danh chỉ vì đã băm email hoặc bỏ tên hiển thị; phải xét phương tiện liên kết, dữ liệu phụ trợ và khả năng tái nhận diện.

## 19. Phân vai giữa Product, Privacy, Security và Engineering

| Vai trò | Trách nhiệm | Bằng chứng cần bàn giao |
| --- | --- | --- |
| **Product/Business** | Mô tả dữ liệu dùng cho mục đích nào, ảnh hưởng khi xóa, thông tin giao tiếp với người dùng | Purpose map, chức năng phụ thuộc, phạm vi nghiệp vụ |
| **Legal/Privacy** | Đánh giá quyền, ngoại lệ, thời hạn, luật/chế độ áp dụng, thẩm quyền và phản hồi | Decision log, nguồn luật, điều kiện/giới hạn |
| **Support/Privacy Operations** | Tiếp nhận, xác minh theo quy trình, giao tiếp, deadline, điều phối case | Request ID, các mốc, trạng thái, phản hồi |
| **Data Governance/Data Engineering** | Inventory, lineage, đối chiếu bản ghi, xóa dữ liệu dẫn xuất/warehouse | Data map, danh mục dữ liệu, kết quả job |
| **Backend/Platform** | Orchestrator, adapter, API, chống tái tạo, idempotency, access control | Cấu hình, test, trạng thái thực thi |
| **Security** | Đảm bảo người yêu cầu có thẩm quyền, xóa an toàn, audit, kiểm soát restore/vendor | Kiểm tra truy cập, giám sát và kế hoạch ứng phó |
| **SRE/Operations** | Backup, restore, queue, cache, retry, khôi phục và lịch retention | Runbook, log metadata và bằng chứng kiểm chứng |
| **Vendor manager** | Hợp đồng, bên xử lý phụ, lệnh xóa/hạn chế và xác nhận | Ticket/vendor response, phạm vi, mốc hoàn tất |
| **QA** | Test phạm vi, ngoại lệ, lỗi phần, dữ liệu nhiều người và restore | Test cases, kết quả và sai lệch cần sửa |

Khi có bất đồng (“Finance phải giữ mọi dữ liệu” so với “User muốn xóa tất cả”), không để Engineering tự chọn cực đoan. **Tách theo mục đích và loại dữ liệu, xác minh căn cứ và phê duyệt quyết định**, sau đó kỹ thuật thực thi đúng phạm vi.

## 20. Những sai lầm thường gặp

| Sai lầm | Vì sao nguy hiểm | Cách khắc phục |
| --- | --- | --- |
| Xóa một row \`users\` rồi báo hoàn tất | Dữ liệu còn ở warehouse, log, vendor, backup | Discovery, propagation và verification theo hệ thống |
| Đóng tài khoản thay cho xóa | Khóa đăng nhập không làm dữ liệu biến mất | Phân biệt account state và erasure scope |
| Coi quyền xóa là tuyệt đối | Có thể vi phạm nghĩa vụ giữ/bảo vệ quyền khác | Review điều kiện và ngoại lệ theo luật áp dụng |
| Viện dẫn luật chung để giữ tất cả | Gây giữ vượt mục đích, quyền bị từ chối sai | Ghi điều khoản, trường, thời hạn và mục đích cụ thể |
| Chỉ kiểm tra email để xác minh | Kẻ khác có thể giả mạo/chiếm quyền | Xác minh tương xứng, thẩm quyền và chống lạm dụng |
| Không xét người không có tài khoản | Bỏ sót người nhận hàng, người được nhắc | Kênh DSAR và data locator riêng |
| Xóa chung dữ liệu của nhiều người | Ảnh hưởng quyền và giao dịch của bên thứ ba | Đánh giá relation, phạm vi và ngoại lệ |
| Không dừng consumer hoặc job | Dữ liệu vừa xóa được tạo lại | Kiểm soát pipeline, queue, version/tombstone đúng mục đích |
| Đánh dấu completed lúc gửi message | Bên nhận có thể chưa xử lý hoặc đã lỗi | Trạng thái per-system, retry, verify |
| Coi băm email là đã ẩn danh | Có thể đối chiếu lại hoặc còn khóa ánh xạ | Đánh giá rủi ro tái nhận diện thực tế |
| Không xét feature store/AI | Dữ liệu suy luận vẫn liên quan đến người | Lineage và review dữ liệu dẫn xuất |
| Phục hồi backup mà không áp dụng lại lệnh xóa | Dữ liệu xuất hiện trở lại trái phạm vi | Restore guard và ledger tối thiểu |
| Ghi toàn bộ dữ liệu yêu cầu vào audit | Tạo kho dữ liệu cá nhân mới | Audit metadata, phân quyền và retention |
| Không thông tin khi không thể xóa | Chủ thể không biết phạm vi quyền được xử lý | Phản hồi nêu căn cứ và giới hạn đúng luật |
| Tự áp thời hạn GDPR cho Việt Nam | Có thể sai quy định và tính deadline | Cấu hình theo jurisdiction/loại yêu cầu/luật hiện hành |

## 21. Bài tập tình huống có hướng dẫn

### Bài tập A — Xóa tài khoản giao đồ ăn

Người dùng An ngừng sử dụng ứng dụng và yêu cầu xóa: hồ sơ tài khoản, địa chỉ, lịch sử đặt món, nội dung support, dữ liệu quảng cáo và thông tin chứng từ. Dữ liệu ở ứng dụng, CRM, nhà cung cấp giao vận, analytics, hệ thống gửi tin, kho backup và file CSV.

**Yêu cầu:**

1. Lập ma trận \`dataset – purpose – owner – decision – nơi lưu – bước xác minh\`.
2. Phân biệt phần phục vụ marketing với chứng từ có thể cần giữ theo nghĩa vụ riêng.
3. Thiết kế ba thao tác chống dữ liệu tái sinh khi job ban đêm còn trong queue.
4. Đề xuất quy trình yêu cầu xóa đến nhà cung cấp và phản hồi khi vendor chưa hoàn thành.
5. Viết hai test case cho cache và backup restore.

**Gợi ý:** Không xóa mù mọi bản ghi giao dịch; chỉ giữ khi có căn cứ và giới hạn, còn dữ liệu khác cần xem xóa/hạn chế tương ứng. Có \`case_id\`, kiểm tra từng hệ thống và giữ bằng chứng tối thiểu.

### Bài tập B — Người nhận hàng không có tài khoản

Người nhận Bình phát hiện số điện thoại của mình ở một đơn do người khác đặt. Bình yêu cầu xóa số điện thoại sau khi giao thành công, nhưng Support nói chỉ chủ tài khoản mua hàng mới được gửi yêu cầu.

**Yêu cầu:** Xác định các chủ thể liên quan, kênh tiếp nhận, xác minh tương xứng và những hệ thống phải tìm; phân biệt dữ liệu của Bình với dữ liệu riêng của người mua; viết một phản hồi không tiết lộ đơn hàng ngoài phạm vi.

**Gợi ý:** Người không có tài khoản vẫn có thể là chủ thể dữ liệu. Cần quy trình tìm theo quan hệ người nhận, đánh giá điều kiện xóa, nghĩa vụ giữ và quyền của bên khác; không bắt Bình phải đăng nhập tài khoản người mua.

### Bài tập C — Tài khoản bị xóa nhưng quảng cáo vẫn chạy

Một nền tảng học tập đã xóa \`users\` và đổi màn hình thành “Tài khoản của bạn đã được xóa”. Nhưng một job ETL vẫn lấy dữ liệu từ bảng sự kiện cũ, tạo lại profile cá nhân hóa và gửi sang nhà quảng cáo.

**Yêu cầu:** Vẽ lineage, xác định luồng tái sinh, đề xuất điều kiện chặn consumer, cách xử lý dữ liệu đã chuyển, ca kiểm thử âm tính và nguyên tắc thông báo kết quả.

**Gợi ý:** Không chỉ xóa nguồn hiển thị; phải chặn tác vụ không còn được phép, xác minh dữ liệu dẫn xuất, bên nhận và kiểm tra sau sửa. Không tuyên bố đã xóa hoàn tất khi chưa đủ bằng chứng.

### Bài tập D — Hệ thống AI đã dùng dữ liệu hỗ trợ

Một nhà cung cấp AI hỗ trợ tóm tắt ticket có dữ liệu khách hàng và người được nhắc đến. Sau khi một khách yêu cầu xóa, ứng dụng xóa ticket gốc nhưng không biết bản sao, embeddings và các bản ghi vendor có còn hay không.

**Yêu cầu:** Tạo danh sách câu hỏi cần gửi vendor, phân tích khả năng định vị dữ liệu dẫn xuất, điều kiện pháp lý cần review và những phần không thể khẳng định nếu thiếu bằng chứng.

**Gợi ý:** Truy theo nguồn–model/feature–output–vendor; phân biệt xóa dữ liệu truy vấn được với đánh giá dữ liệu trong mô hình; không hứa “mô hình đã quên” khi chưa được kiểm chứng.

### Bài tập E — Đánh giá thời hạn theo quốc gia

Hệ thống có khách ở Việt Nam và EU. Công cụ quản lý yêu cầu chỉ dùng một SLA “30 ngày cho tất cả” và đánh dấu \`done\` khi chuyển yêu cầu cho bộ phận kỹ thuật.

**Yêu cầu:** Viết logic cấu hình deadline theo chế độ pháp lý, loại yêu cầu, tính hợp lệ và bên thứ ba; nêu sự khác nhau giữa tiếp nhận, phản hồi, thực thi và xác minh; xác định cách xử lý gia hạn có căn cứ.

**Gợi ý:** Không lấy số ngày chung thay văn bản. Cần tham chiếu GDPR Điều 12/17 và Luật 91/2025, Nghị định 356/2025 trong trường hợp áp dụng; hệ thống phải có lịch, owner và phản hồi theo thực tế.

## 22. Checklist trước khi phát hành chức năng “Xóa dữ liệu của tôi”

- [ ] Có cổng yêu cầu dễ tìm và tiếp nhận được người không có tài khoản khi phù hợp.
- [ ] Phương thức xác minh chủ thể/người đại diện tương xứng, không thu giấy tờ vượt nhu cầu.
- [ ] Hệ thống phân biệt xóa dữ liệu, đóng tài khoản, rút đồng ý và hạn chế xử lý.
- [ ] Có quy tắc phạm vi theo purpose/dataset/loại dữ liệu, không dùng cờ xóa chung.
- [ ] Legal/Privacy xác minh điều kiện, ngoại lệ, nghĩa vụ giữ và thời hạn theo chế độ áp dụng.
- [ ] Có data inventory/map/lineage đủ để tìm bản ghi, bản sao, dữ liệu dẫn xuất và nhà cung cấp.
- [ ] Có cơ chế bảo vệ dữ liệu của người khác trong bản ghi nhiều chủ thể.
- [ ] Đã thiết kế chặn tác vụ tạo lại dữ liệu trái phạm vi sau xóa.
- [ ] Có orchestration, idempotency, retry, dead-letter và giám sát lỗi theo hệ thống.
- [ ] Có phương án xử lý cache, search index, warehouse, log, file export và nhà cung cấp.
- [ ] Backup có retention, kiểm soát khôi phục và biện pháp chống tái kích hoạt dữ liệu đã xóa.
- [ ] Không coi bút danh là ẩn danh nếu còn khả năng nhận diện hợp lý.
- [ ] Dữ liệu AI/feature store/training được đánh giá riêng về tính liên quan và cách xử lý.
- [ ] Có deadline tiếp nhận/phản hồi/thực thi/gia hạn phù hợp theo luật và thủ tục.
- [ ] \`COMPLETED\` chỉ khi đã có bằng chứng đạt phạm vi được duyệt; không gộp lỗi vào thành công.
- [ ] Phản hồi phân biệt đã xóa, giữ hợp lệ, chưa thực hiện và kênh hỗ trợ.
- [ ] Audit trail chỉ giữ metadata cần thiết, có phân quyền và chính sách lưu.
- [ ] Có test giả mạo, dữ liệu nhiều chủ thể, lỗi vendor, retry, job cũ và backup restore.

### Thước đo hoàn thành

Người review phải có thể lần theo:

**Yêu cầu → danh tính/thẩm quyền → phạm vi và cơ sở pháp lý → data map → quyết định từng dataset → tác vụ xóa/hạn chế → bản sao/bên nhận → bằng chứng xác minh → phản hồi và thời hạn.**

Nếu thiếu một mắt xích, cần ghi rõ **chưa xác minh**, người phụ trách và cách xử lý. Một chức năng xóa giao diện đẹp không tự chứng minh quyền xóa đã được thực hiện đúng.

## 23. Câu hỏi tự kiểm tra

1. Vì sao xóa row tài khoản chưa đủ để kết luận toàn bộ dữ liệu đã bị xóa?
2. Xóa dữ liệu, ẩn danh, bút danh và đóng tài khoản khác nhau ở đâu?
3. GDPR Điều 17 có quyền xóa trong những tình huống nào, và vì sao có ngoại lệ?
4. Điều 14 Luật 91/2025/QH15 liên quan thế nào đến trường hợp xóa theo yêu cầu và xóa khi hết mục đích?
5. Vì sao thời hạn theo Nghị định 356/2025 không thể mặc nhiên áp dụng cho tất cả yêu cầu tại EU?
6. Người không có tài khoản có thể gửi yêu cầu xóa thông tin của mình không?
7. Khi dữ liệu của hai chủ thể ở cùng ticket, cần cân nhắc những quyền/lợi ích gì?
8. Legal hold hợp lệ khác với lý do “đội kỹ thuật chưa xóa được” thế nào?
9. Vì sao phải chặn event/consumer sau khi xử lý xóa?
10. Khi backup restore làm dữ liệu xuất hiện lại, cần có biện pháp gì?
11. Xóa bản ghi ở nhà cung cấp có thể được xác minh qua những thông tin nào?
12. Vì sao \`delete_requested\` không phải \`delete_completed\`?
13. Có thể khẳng định trọng số mô hình AI không còn chứa dữ liệu cá nhân chỉ vì đã xóa dataset đầu vào không?
14. Những trường metadata nào đủ để chứng minh việc xóa mà không lưu thêm bản sao dữ liệu thô?

**Gợi ý trả lời:** Một cá nhân có thể liên quan đến nhiều dataset và bên nhận; các thao tác xóa/ẩn danh/bút danh có hệ quả khác nhau. Quyền xóa được đánh giá theo điều kiện, ngoại lệ và thời hạn từng khung pháp lý. Người không có tài khoản vẫn cần kênh tiếp nhận nếu dữ liệu liên quan đến họ. Xóa đúng đòi data map, quyết định theo dataset, kiểm tra vendor/backup, chống tái sinh và bằng chứng hoàn tất; mô hình AI cần đánh giá kỹ thuật/pháp lý riêng.

## 24. Tài liệu tham khảo

1. **Việt Nam — Luật Bảo vệ dữ liệu cá nhân số 91/2025/QH15**, ban hành 26/06/2025, hiệu lực 01/01/2026. Đọc đặc biệt Điều 4 (quyền chủ thể), Điều 10 (rút lại đồng ý/hạn chế), **Điều 14 (xóa, hủy, khử nhận dạng)**, Điều 19 (trường hợp không cần đồng ý) và các điều ngành nghề có liên quan: [Công báo Chính phủ](https://congbao.chinhphu.vn/van-ban/luat-so-91-2025-qh15-45578.htm).
2. **Việt Nam — Nghị định 356/2025/NĐ-CP**, ban hành 31/12/2025, hiệu lực 01/01/2026. Tham khảo **Điều 5 khoản 4** về trình tự và thời hạn xử lý yêu cầu xóa: [Cổng văn bản Chính phủ](https://vanban.chinhphu.vn/?classid=1&docid=216387&pageid=27160).
3. **EU — Regulation (EU) 2016/679 (GDPR)**, đặc biệt Điều 12, **Điều 17**, Điều 19 và các điều về điều kiện xử lý và quyền: [EUR-Lex](https://eur-lex.europa.eu/eli/reg/2016/679/oj/eng/).

Khi áp dụng trong sản phẩm thật, kiểm tra **bản văn có hiệu lực tại ngày xử lý**, quy định chuyên ngành, điều khoản chuyển tiếp/sửa đổi, trách nhiệm theo vai trò và quy tắc tính thời hạn. Bài không thay thế ý kiến tư vấn pháp lý trong vụ việc cụ thể.

## 25. Ghi nhớ và áp dụng

**Quyền xóa dữ liệu là một quy trình xác định phạm vi, ra quyết định có căn cứ, thực thi kỹ thuật và xác minh kết quả — không chỉ là nút “Delete account”.** Xóa an toàn còn đòi giới hạn những dữ liệu cần giữ hợp lệ, bảo vệ dữ liệu của người khác, ngăn bản ghi tái sinh từ job cũ hoặc backup, theo dõi việc xử lý ở nhà cung cấp và phản hồi trung thực cho chủ thể.

Trong dự án tiếp theo, hãy chọn **một người dùng giả lập**, lập bản đồ ít nhất **năm nơi dữ liệu của họ có thể tồn tại**, xác định trường hợp nào được xóa/giữ theo điều kiện đã xác minh, xây một luồng xóa idempotent và thực hiện test **backup restore** hoặc **job chạy muộn**. Khi mỗi quyết định đều có chủ sở hữu, mỗi tác vụ có kết quả kiểm chứng và người yêu cầu nhận được phản hồi đúng thực tế, tổ chức đã biến quyền xóa thành một năng lực vận hành của *Privacy by Design*.
