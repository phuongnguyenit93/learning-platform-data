# Trách nhiệm của vận hành và hỗ trợ

> **Chương:** Vai trò và trách nhiệm  
> **Mô-đun:** SECURITY_DATA_PROTECTION_PRIVACY  
> **Trọng tâm:** Hiểu rõ bộ phận vận hành (Operations) và hỗ trợ người dùng (Support) phải làm gì hằng ngày để bảo vệ dữ liệu cá nhân; phân định quyền thực thi và quyền quyết định, kiểm soát truy cập, phản hồi yêu cầu của chủ thể dữ liệu, xử lý sự cố, phối hợp nhà cung cấp và duy trì bằng chứng vận hành.

Một khách hàng liên hệ hỗ trợ: “Tôi muốn xóa dữ liệu của mình, nhưng ứng dụng vẫn gửi quảng cáo”. Nhân viên hỗ trợ chuyển yêu cầu đến một kỹ sư. Kỹ sư xóa dòng hồ sơ trong cơ sở dữ liệu chính rồi đóng phiếu. Tuy nhiên, công cụ gửi email tiếp thị vẫn có bản sao danh sách, một hàng đợi tiếp tục đồng bộ dữ liệu cũ và bản sao lưu chưa có cơ chế tránh khôi phục lại trạng thái đã xóa. Người dùng nhận được lời xác nhận “Đã xóa toàn bộ”, nhưng luồng xử lý vẫn tiếp diễn.

Vấn đề không chỉ là lỗi kỹ thuật. Đó còn là **lỗi phân công trách nhiệm, thiếu khả năng truy vết và thiếu kiểm chứng trước khi trả lời**. Nhân viên hỗ trợ cần biết cách nhận diện yêu cầu quyền; vận hành cần biết dữ liệu và luồng nào phải xử lý; người có thẩm quyền phải xác định phạm vi pháp lý và ngoại lệ; nhà cung cấp có thể cần phối hợp; người gửi phản hồi phải biết kết quả nào đã được chứng minh.

Trong thực hành bảo vệ quyền riêng tư, **vận hành và hỗ trợ là nơi các chính sách gặp thực tế**. Chính sách có thể viết đúng, thiết kế có thể có nhiều kiểm soát, nhưng nếu nhân viên gửi dữ liệu qua kênh không phù hợp, giữ tệp xuất quá lâu, từ chối yêu cầu không có căn cứ hoặc không biết báo cáo sự cố, cá nhân vẫn có thể chịu tổn hại.

Trong mô-đun **SECURITY_DATA_PROTECTION_PRIVACY**, những trách nhiệm này gắn với toàn bộ vòng đời dữ liệu: **xác định mục đích, tối thiểu hóa thu thập và truy cập, thông báo minh bạch, lựa chọn và quyền của chủ thể dữ liệu, Privacy by Design, chia sẻ cho nhà cung cấp, lưu giữ, xóa dữ liệu và đánh giá tác động quyền riêng tư**.

> **Giới hạn pháp lý và tổ chức:** Tên phòng ban, phân quyền phê duyệt, trách nhiệm của controller/processor, thời hạn phản hồi, yêu cầu thông báo sự cố, điều kiện lưu giữ và nội dung đánh giá tác động tùy thuộc pháp luật và tổ chức cụ thể. Bài học là khuôn khổ vận hành và đào tạo, **không tự thiết lập một thời hạn luật định hoặc chuyển trách nhiệm pháp lý từ tổ chức sang nhân viên hỗ trợ**. Khi xử lý trường hợp thật, phải đối chiếu quy định hiện hành, hợp đồng và quyết định của đầu mối pháp lý/quyền riêng tư; không mặc định một khung như GDPR đương nhiên áp dụng tại Việt Nam.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt vai trò của **Operations, Support, Engineering, Security, Privacy/Legal, chủ nghiệp vụ và nhà cung cấp** trong bảo vệ dữ liệu cá nhân.
2. Xác định ai **tiếp nhận**, ai **xác minh**, ai **phê duyệt quyết định**, ai **thực thi kỹ thuật**, ai **kiểm tra kết quả** và ai **trả lời người liên quan**.
3. Áp dụng nguyên tắc **cần biết (need-to-know)** và **quyền tối thiểu (least privilege)** khi xem hồ sơ, xử lý ticket, chạy lệnh vận hành hoặc hỗ trợ từ xa.
4. Tiếp nhận và chuyển đúng tuyến các yêu cầu truy cập, đính chính, xóa, hạn chế, phản đối, rút lại sự đồng ý hoặc chuyển dữ liệu theo phạm vi luật áp dụng.
5. Nhận diện dấu hiệu **chia sẻ sai người nhận, lộ dữ liệu trong log/ticket, quyền quá rộng, xử lý sai mục đích, lưu quá hạn hoặc không thực thi lựa chọn**.
6. Mô tả quy trình xử lý sự cố, yêu cầu từ cơ quan bên ngoài, sự kiện nhà cung cấp và thay đổi hệ thống có ảnh hưởng đến quyền riêng tư.
7. Thiết kế **runbook, RACI, checklist, cơ chế leo thang và bằng chứng kiểm tra**, không biến nhân viên tuyến đầu thành người tự quyết mọi vấn đề pháp lý.
8. Đánh giá chất lượng vận hành bằng chỉ số gắn với **quyền và sự an toàn của cá nhân**, không chỉ tốc độ đóng ticket.

## 2. Operations và Support làm gì?

### 2.1. Support: giao tiếp và xử lý yêu cầu ở tuyến đầu

Support có thể gồm đội chăm sóc khách hàng, helpdesk, hỗ trợ kỹ thuật, hỗ trợ tài khoản hoặc bộ phận tiếp nhận khiếu nại. Những nhiệm vụ privacy điển hình:

- Nhận diện yêu cầu liên quan dữ liệu cá nhân **ngay cả khi người dùng không nêu tên một quyền pháp lý**.
- Hướng dẫn người dùng qua **kênh chính thức và an toàn**, không yêu cầu chia sẻ mật khẩu, mã OTP hay dữ liệu nhạy cảm không cần thiết.
- Xác minh danh tính hoặc chuyển đến cơ chế xác minh phù hợp trước khi cung cấp/thay đổi dữ liệu.
- Tạo hồ sơ yêu cầu có mã tham chiếu, phân loại, mốc tiếp nhận và mức độ nhạy cảm.
- Thực hiện những thao tác **được ủy quyền rõ**, ví dụ cập nhật một trường tài khoản trong quy trình đã phê duyệt.
- Leo thang yêu cầu vượt quyền, có ngoại lệ pháp lý hoặc có dấu hiệu sự cố.
- Truyền đạt phản hồi đã được xác minh, dễ hiểu, có phạm vi và kênh hỗ trợ tiếp theo.
- Ghi nhận khi người dùng nói kết quả chưa có hiệu lực: quảng cáo vẫn đến, dữ liệu cũ vẫn hiển thị, link tải sai hoặc thông tin đã sửa bị đồng bộ ngược.

**Support không nên tự suy ra căn cứ từ chối, chuyển toàn bộ hồ sơ cho người yêu cầu chưa xác minh hoặc hứa xóa mọi bản sao khi chưa nhận được xác nhận.**

### 2.2. Operations: bảo đảm kiểm soát hoạt động hằng ngày

Operations có thể bao gồm SRE, đội vận hành ứng dụng, quản trị hệ thống, Data Operations, bộ phận vận hành dịch vụ hoặc đội xử lý theo quy trình đã giao. Nhiệm vụ điển hình:

- Duy trì cấu hình quyền truy cập, phân tách môi trường và tài khoản dịch vụ phù hợp.
- Giữ **bản đồ luồng dữ liệu và các quy trình xuất/đồng bộ** có thể kiểm tra.
- Chạy job lưu giữ/xóa, kiểm tra kết quả, lỗi retry và cơ chế ngăn khôi phục dữ liệu ngoài phạm vi cho phép.
- Quản lý log, giám sát, hàng đợi, cache, backup và tệp tạm theo lịch lưu được phê duyệt.
- Thực thi kỹ thuật đối với yêu cầu quyền sau khi có phạm vi/điều kiện phù hợp.
- Bảo đảm việc thay đổi lựa chọn của người dùng thực sự tác động tới API, SDK, batch và bên nhận liên quan.
- Theo dõi quyền của vendor, thời điểm cấp/thu hồi và sự khác biệt giữa sơ đồ thiết kế với dữ liệu thực tế.
- Phát hiện, khoanh vùng và chuyển thông tin sự cố theo quy trình ứng phó.
- Đưa kiểm soát privacy vào phát hành, rollback, triển khai tính năng, bảo trì và hỗ trợ khẩn cấp.

**Operations không tự biến một yêu cầu hợp lệ thành không hợp lệ vì “backend chưa hỗ trợ”; cũng không được tự đặt thêm mục đích xử lý dữ liệu từ quyền truy cập kỹ thuật đang có.**

### 2.3. Hai nhóm bổ trợ nhau, không thay thế nhau

| Hoạt động | Support thường chịu trách nhiệm | Operations thường chịu trách nhiệm |
| --- | --- | --- |
| Yêu cầu xem dữ liệu | Tiếp nhận, xác minh tuyến đầu, cập nhật trạng thái | Truy xuất nguồn đúng phạm vi, tạo gói an toàn khi được giao |
| Sửa trường tài khoản | Xác định yêu cầu, thao tác được phép hoặc tạo ticket | Sửa ở nguồn, kiểm tra đồng bộ và bản sao |
| Xóa/ngừng một mục đích xử lý | Nhận, phân loại, thông báo phạm vi kết quả | Thực thi chính sách ở dữ liệu, batch, SDK, queue và vendor |
| Báo cáo gửi nhầm tệp | Ghi dữ kiện tối thiểu, báo ngay theo kênh sự cố | Thu hồi quyền/link khi có thể, bảo toàn bằng chứng, hỗ trợ đánh giá |
| Khách hỏi “ai nhận dữ liệu tôi?” | Ghi yêu cầu, không phỏng đoán bên nhận | Truy xuất catalog, log luồng và hồ sơ nhà cung cấp theo quyền |
| Thay đổi mục đích hoặc SDK | Chuyển khiếu nại/phản hồi người dùng | Kiểm tra hành vi thật, giới hạn rollout và báo sai lệch |
| Tài khoản bị mạo danh | Hướng dẫn kênh bảo vệ tài khoản, không tiết lộ hồ sơ | Hạn chế phiên/quyền theo runbook, điều tra truy cập |

Đây là **phân vai điển hình**, không phải quy tắc cứng. Ở doanh nghiệp nhỏ, cùng một người có thể kiêm nhiệm nhiều vai, nhưng vẫn cần phân tách **quyền quyết định, khả năng thực thi, kiểm tra và phê duyệt** ở những điểm rủi ro quan trọng.

## 3. Trách nhiệm pháp lý và phân công vận hành

### 3.1. Controller, processor và tổ chức vận hành

Trong các khung pháp luật sử dụng thuật ngữ tương ứng:

- **Controller** quyết định mục đích và phương tiện thiết yếu của hoạt động xử lý.
- **Processor** xử lý thay mặt hoặc theo chỉ dẫn của controller trong điều kiện phù hợp.
- **Các bên cùng kiểm soát** có thể cùng quyết định những yếu tố thiết yếu của một hoạt động.
- **Bên nhận** là góc nhìn ai nhận hoặc tiếp cận dữ liệu; không tự đồng nghĩa processor hoặc controller.

Nhân viên Support và Operations có thể là người thực thi trong một tổ chức đóng vai controller hoặc processor. **Tên phòng ban không tự quyết định vai trò pháp lý của tổ chức**, và việc giao cho nhân viên trả lời ticket không chuyển toàn bộ nghĩa vụ của controller sang nhân viên đó.

### 3.2. Quyền thực thi không đồng nghĩa quyền quyết định

Một SRE có thể có quyền chạy lệnh xóa, nhưng không vì thế được quyết định một chứng từ phải xóa hay giữ khi cần đánh giá ngoại lệ theo luật. Một nhân viên Support có thể thay đổi email liên hệ, nhưng không được tự ý đọc lịch sử sức khỏe chỉ để kiểm tra “khách có thật không”.

Phải tách:

1. **Xác định chính sách và phạm vi:** Quyền, mục đích, cơ sở/điều kiện xử lý, retention và ngoại lệ.
2. **Phê duyệt trường hợp:** Ai có thẩm quyền cho phép thao tác, chia sẻ hoặc cung cấp dữ liệu.
3. **Thực thi:** Người/hệ thống chạy hành động được phép trên đúng nguồn.
4. **Kiểm chứng:** Xác nhận kết quả thật, lỗi và bản sao.
5. **Giao tiếp:** Thông tin kết quả và các giới hạn một cách chính xác.

### 3.3. Ma trận RACI minh họa

Trong RACI: **R = Responsible** (thực hiện), **A = Accountable** (chịu trách nhiệm quyết định/giải trình trong tổ chức), **C = Consulted** (tham vấn), **I = Informed** (được thông tin). Một hoạt động nên có **đầu mối A rõ ràng** trong ma trận quản trị; ma trận này không định nghĩa lại trách nhiệm pháp lý theo luật.

| Hoạt động | Support | Ops/SRE | Product/Data owner | Security | Privacy/Legal |
| --- | --- | --- | --- | --- | --- |
| Nhận và phân loại yêu cầu quyền | **R** | I | C | C khi rủi ro | **A** về quy trình quyền |
| Xác định ngoại lệ pháp lý khi từ chối | C | C | C | C | **A/R** |
| Thực thi xóa ở hệ thống và đối soát | I | **R** | **A** về phạm vi nghiệp vụ được duyệt | C | C |
| Kiểm tra truy cập trái phép và khoanh vùng | R khi phát hiện | **R** | I | **A** cho ứng phó an ninh | C |
| Phân tích nghĩa vụ thông báo sự cố | C | C | C | R cung cấp sự kiện | **A/R** về kết luận pháp lý |
| Phê duyệt thay đổi mục đích/luồng dữ liệu | C | R xác minh kỹ thuật | **A** về quyết định sản phẩm trong thẩm quyền | C | C/phê duyệt điều kiện pháp lý theo quy chế |
| Đánh giá và kiểm soát nhà cung cấp | C | **R** cho cấu hình vận hành | **A** về chủ hợp đồng/nghiệp vụ | C | C |
| Nội dung phản hồi cho chủ thể dữ liệu | **R** gửi theo quy trình | C xác nhận kết quả | C | C khi có sự cố | **A** về phạm vi quyền và lý do khi cần |

**Lưu ý:** Bảng chỉ minh họa tổ chức trách nhiệm. Trong một hoạt động cụ thể, đơn vị có thẩm quyền phê duyệt có thể khác. Nếu có DPO/đầu mối bảo vệ dữ liệu theo luật, phải tôn trọng tính độc lập, chức năng tư vấn/giám sát và những giới hạn vai trò tương ứng, không tự đặt DPO làm người duy nhất “sở hữu mọi rủi ro”.

### 3.4. Quy tắc phối hợp khi bất đồng

Nếu Product nói “cần triển khai”, Ops thấy dữ liệu đang gửi ngoài phạm vi, và Privacy/Legal chưa xác minh điều kiện:

- Không tự động bật luồng chỉ vì deadline sản phẩm.
- Ghi rõ kịch bản, dữ liệu và thay đổi đang bị tranh luận.
- Đưa vào đúng tuyến đánh giá rủi ro và phê duyệt.
- Dùng feature flag hoặc cổng triển khai để giữ luồng mới chưa hoạt động khi còn điều kiện phải đáp ứng.
- Lưu kết luận và bằng chứng, không chỉ quyết định bằng tin nhắn riêng.

## 4. Nguyên tắc “cần biết” trong công việc hỗ trợ

### 4.1. “Có thể xem” không có nghĩa “nên xem”

Nhân viên hỗ trợ đôi khi có quyền truy cập rộng để xử lý nhiều loại sự cố. Nhưng chỉ nên xem dữ liệu cần cho **ticket cụ thể, trong thời điểm cụ thể và ở mức chi tiết tối thiểu**.

Ví dụ khách báo đơn chưa giao. Nhân viên có thể cần mã đơn, trạng thái và kênh liên hệ. Điều đó không tạo nhu cầu mặc định để xem lịch sử hành vi quảng cáo, ngày sinh hoặc tất cả cuộc trò chuyện trước đây.

### 4.2. Năm câu hỏi trước khi mở hồ sơ

1. **Mục đích hỗ trợ nào?** Có ticket hoặc nghiệp vụ hợp lệ không?
2. **Đúng cá nhân và tài khoản chưa?** Có nguy cơ nhầm người, tenant hoặc người đại diện không?
3. **Cần trường nào?** Có thể chỉ dùng mã tham chiếu và trạng thái không?
4. **Có cần quyền đặc biệt?** Nếu dữ liệu nhạy cảm, ai phê duyệt?
5. **Hành động có để lại dấu vết phù hợp?** Audit nào giúp kiểm chứng mà không lưu toàn bộ nội dung?

### 4.3. Tối thiểu hóa hiển thị ở giao diện hỗ trợ

Một bảng điều khiển có thể:

- Mặc định che một phần email/số điện thoại và chỉ mở khi cần.
- Chia quyền theo loại yêu cầu: giao hàng, hỗ trợ kỹ thuật, thanh toán.
- Tách các trường nhạy cảm khỏi góc nhìn tổng quan.
- Ghi lại lý do khi mở quyền đặc biệt ở những nghiệp vụ cần kiểm soát.
- Giới hạn tìm kiếm hàng loạt, export và sao chép vào clipboard.
- Vô hiệu hóa hoặc hạn chế truy cập khi nhân sự đổi vai trò/nghỉ việc.

Che một phần trên giao diện **không tự bảo vệ được backend** nếu API vẫn trả toàn bộ dữ liệu. Ops và Security cần kiểm tra cả response payload, log và quyền dịch vụ.

### 4.4. Dữ liệu không được yêu cầu trong chat hỗ trợ

Tránh yêu cầu khách gửi:

- Mật khẩu, mã OTP, recovery code, token phiên.
- Ảnh giấy tờ tùy thân khi có cơ chế ít xâm lấn hơn đủ dùng.
- Hồ sơ sức khỏe đầy đủ để giải quyết lỗi đăng nhập.
- Danh sách liên hệ của người khác hoặc ảnh chứa thông tin không liên quan.
- Toàn bộ bản sao database, log chứa token hoặc dữ liệu nhiều người khi chỉ cần mã lỗi.

Khi thật sự cần tài liệu nhạy cảm theo quy trình hợp lệ, dùng **kênh được bảo vệ, giới hạn người truy cập, mục đích và thời hạn lưu**. Không đề nghị gửi qua tài khoản cá nhân hoặc tin nhắn ngoài hệ thống.

## 5. Tiếp nhận yêu cầu của chủ thể dữ liệu

### 5.1. Support cần nhận ra ý định thực chất

Người dùng hiếm khi viết chính xác tên quyền. Ví dụ:

| Cách người dùng diễn đạt | Nhóm xử lý cần xem xét |
| --- | --- |
| “Các bạn giữ những gì về tôi?” | Quyền được thông tin/truy cập theo luật |
| “Sửa số điện thoại cũ” | Đính chính |
| “Đừng dùng thông tin của tôi để quảng cáo” | Rút lại lựa chọn hoặc phản đối tùy căn cứ |
| “Tôi muốn xóa hồ sơ” | Xóa dữ liệu/đóng tài khoản, cần phân biệt |
| “Cho tôi tải lịch sử để sang ứng dụng khác” | Nhận/chuyển dữ liệu có cấu trúc nếu đủ điều kiện |
| “Tại sao hệ thống tự khóa tài khoản tôi?” | Giải thích, khiếu nại hoặc quyền liên quan quyết định tự động nếu áp dụng |
| “Tôi muốn biết ai đã nhận dữ liệu” | Minh bạch và yêu cầu thông tin bên nhận |
| “Giới hạn dùng dữ liệu này đến khi kiểm tra xong” | Hạn chế xử lý nếu có quyền tương ứng |

**Không biến bảng phân loại thành kết luận rằng tất cả các quyền đều có cùng phạm vi trong mọi luật.** Support nhận diện và định tuyến; đầu mối có thẩm quyền đánh giá điều kiện/ngoại lệ.

### 5.2. Quy trình xử lý yêu cầu gồm nhiều bước

1. **Tiếp nhận:** Ghi thời điểm, nội dung gốc, kênh và mã hồ sơ.
2. **Phân loại:** Xác định các quyền hoặc yêu cầu hỗ trợ có liên quan, tách phần độc lập.
3. **Xác minh phù hợp:** Kiểm tra danh tính/thẩm quyền tương xứng với nguy cơ.
4. **Chuyển đánh giá:** Xác định dữ liệu, nguồn, cơ sở/ngoại lệ và người ra quyết định.
5. **Lập hành động:** Phân công người thực thi ở các hệ thống, vendor và bản sao liên quan.
6. **Thực thi có kiểm soát:** Chỉ làm trong phạm vi đã xác định, có khả năng dừng hoặc khắc phục lỗi.
7. **Kiểm chứng:** So sánh kết quả kỹ thuật với phạm vi quyền; không tự suy từ một cờ thành công.
8. **Phản hồi:** Nêu phần đã làm/chưa làm, lý do phù hợp, kênh tiếp theo và thời hạn theo luật.
9. **Lưu bằng chứng:** Đủ để giải trình, hạn chế dữ liệu thô và phân quyền.

### 5.3. Trách nhiệm theo từng giai đoạn

| Giai đoạn | Support | Operations | Privacy/Legal/Owner |
| --- | --- | --- | --- |
| Nhận yêu cầu | Nhận diện, tạo hồ sơ, xác nhận tiếp nhận | Cung cấp công cụ tiếp nhận hoạt động | Thiết kế mẫu, chính sách và tiêu chí |
| Xác minh | Hướng dẫn cơ chế, không lộ dữ liệu | Vận hành xác thực, giới hạn lạm dụng | Xác định yêu cầu tương xứng |
| Đánh giá quyền | Thu đủ thông tin không quá mức | Cung cấp sơ đồ nguồn và khả năng thực thi | Quyết định điều kiện, ngoại lệ, phạm vi |
| Thực thi | Chỉ thao tác được phép | Chạy công cụ và phối hợp provider | Phê duyệt tác vụ có rủi ro theo quy chế |
| Kiểm chứng | Kiểm tra phản hồi người dùng | Kiểm tra dữ liệu thực tế, batch và bản sao | Xem có đủ để kết luận không |
| Trả lời | Gửi qua kênh an toàn và hỗ trợ tiếp | Cung cấp trạng thái chính xác | Duyệt lời từ chối/lý do khi cần |

### 5.4. Đồng hồ thời hạn là trách nhiệm vận hành thật

Support phải ghi mốc tiếp nhận, quản lý deadline và nhắc việc; Ops phải hỗ trợ thực hiện trong thời hạn; người phụ trách quyền riêng tư phải xác định **thời hạn, điều kiện gia hạn và nghĩa vụ thông báo theo luật áp dụng**.

Không tự áp dụng “30 ngày cho mọi yêu cầu” hoặc “đã chuyển phòng ban thì bắt đầu tính lại”. Không coi việc hỏi xác minh là lý do tự động dừng đồng hồ pháp lý nếu luật không cho phép.

### 5.5. Một ticket có thể có nhiều kết quả

Ví dụ người dùng đề nghị xóa dữ liệu tiếp thị, xóa hóa đơn và cập nhật địa chỉ. Các phần có thể khác nhau về **cơ sở, ngoại lệ và kết quả**. Support cần phản hồi từng phần; Ops cần ghi trạng thái theo từng tác vụ; đầu mối quyền riêng tư đánh giá những phần không thể thực hiện.

Không đánh dấu “đã hoàn tất” khi phần thực thi còn đang chờ vendor hoặc khi mới gửi lệnh nhưng chưa xác minh được kết quả.

## 6. Xác minh người yêu cầu mà không thu quá mức

### 6.1. Lý do xác minh

Một gói dữ liệu xuất có thể chứa nhiều năm thông tin cá nhân. Một thao tác đổi email hoặc xóa tài khoản có thể làm mất quyền truy cập của chủ sở hữu thật. Vì vậy tổ chức cần xác minh **người có quyền yêu cầu hoặc đại diện hợp lệ** trước khi cung cấp hoặc thay đổi dữ liệu nhạy cảm.

### 6.2. Xác minh dựa trên rủi ro

| Tình huống | Cần cân nhắc |
| --- | --- |
| Người dùng đăng nhập qua phiên đủ tin cậy, chỉ sửa tên hiển thị | Có thể thực thi qua luồng tự phục vụ nếu phù hợp |
| Người lạ gửi email yêu cầu xem hồ sơ tài chính | Không tiết lộ trước khi xác minh tương xứng |
| Người dùng mất tài khoản cần khôi phục | Dùng quy trình phục hồi được phê duyệt, chống chiếm đoạt |
| Người đại diện yêu cầu thay người khác | Kiểm tra thẩm quyền theo pháp luật và bối cảnh |
| Người dùng yêu cầu xóa dữ liệu nhạy cảm số lượng lớn | Cân nhắc xác minh mạnh hơn và phê duyệt tác vụ |

Support phải có **cách giải thích bước xác minh**, kênh chính thức và biện pháp thay thế khi cần; không yêu cầu gửi giấy tờ bổ sung chỉ vì tiện thao tác.

### 6.3. Xác minh ở đúng điểm thao tác

Nếu một người đã xác minh khi tạo ticket nhưng tài khoản bị chiếm đoạt trước thời điểm tải gói, chỉ dựa vào cờ “verified” cũ có thể không đủ. Tùy rủi ro, Ops có thể yêu cầu **tái xác thực tại thời điểm tải/xóa/chuyển**.

### 6.4. Bảo vệ cả việc xác nhận tài khoản có tồn tại

Đối với người chưa được xác minh, những câu như “tài khoản có bệnh án của bạn đang hoạt động” hoặc “số dư hiện tại của bạn là...” có thể làm lộ thông tin. Mẫu phản hồi phải tránh tiết lộ dữ liệu/tình trạng tài khoản trái phép.

## 7. Vận hành quyền truy cập và dữ liệu nhạy cảm

### 7.1. Cấp quyền theo vai trò và phạm vi

Cần phân biệt:

- **Quyền xem:** Được đọc những nhóm dữ liệu nào?
- **Quyền sửa:** Được thay đổi trường gì và trong trường hợp nào?
- **Quyền xuất:** Có thể tạo tệp chứa hàng trăm/hàng nghìn bản ghi không?
- **Quyền xóa:** Được xóa mềm, xóa ở nguồn hay tác động tới nhiều kho?
- **Quyền cấu hình:** Có thể bật SDK, thêm vendor hoặc mở endpoint không?
- **Quyền quản trị khẩn cấp:** Có thể mở rộng quyền trong sự cố không, và phải kiểm tra sau thế nào?

Không nên gộp toàn bộ thành một vai trò “support_admin” có mọi quyền vì dễ vận hành.

### 7.2. Vòng đời quyền truy cập

1. Có yêu cầu cấp quyền gắn với nhiệm vụ.
2. Người có thẩm quyền xác nhận phạm vi và thời hạn.
3. Ops cấu hình quyền tối thiểu, tách tài khoản cá nhân và tài khoản dịch vụ.
4. Ghi nhận người nhận quyền, phạm vi và lý do.
5. Giám sát truy cập có rủi ro, đặc biệt xuất hàng loạt hoặc dữ liệu nhạy cảm.
6. Định kỳ xác nhận lại và thu hồi khi đổi vai trò, nghỉ việc hoặc hết nhiệm vụ.
7. Kiểm tra quyền thực tế tại API/data store, không chỉ danh sách giao diện.

### 7.3. Quyền truy cập khẩn cấp (break-glass)

Đôi khi Operations cần quyền cao để phục hồi dịch vụ hoặc điều tra sự cố. Nên áp dụng:

- Chỉ dùng khi có tình huống phù hợp và mục đích được ghi rõ.
- Quyền có hạn và thời hạn, không trở thành tài khoản dùng hằng ngày.
- Người phê duyệt hoặc cơ chế kiểm soát sau sự kiện được xác định.
- Ghi audit về ai dùng, lúc nào, mục đích gì, phạm vi nào.
- Thu hồi và rà soát sau khi kết thúc.

**Không vì tình trạng “khẩn cấp” mà tự sử dụng dữ liệu khách cho mục đích riêng hoặc sao chép về máy cá nhân.**

### 7.4. Truy cập hỗ trợ từ xa và chia sẻ màn hình

Khi hỗ trợ người dùng qua màn hình hoặc phiên điều khiển từ xa, cần được phép theo quy trình phù hợp, chỉ truy cập phần cần thiết, tránh ghi hình nội dung nhạy cảm ngoài mục đích, và ngừng phiên đúng lúc. Không yêu cầu khách bật toàn quyền truy cập dài hạn nếu chỉ cần xem lỗi nhỏ.

## 8. Bảo vệ dữ liệu trong ticket, chat và tài liệu hỗ trợ

### 8.1. Ticket cũng là một kho dữ liệu cá nhân

Phiếu hỗ trợ có thể chứa:

- Tên, email, số điện thoại và mã khách hàng.
- Ảnh chụp màn hình, URL có mã truy cập hoặc trạng thái đăng nhập.
- Lịch sử giao dịch, địa chỉ, nội dung sức khỏe hoặc thông tin tài chính.
- Nội dung người dùng gửi về người khác.
- Ghi chú nội bộ, kết luận về tài khoản hoặc đánh giá rủi ro.

**Không mặc định dữ liệu trong ticket ít nhạy cảm hơn dữ liệu trong sản phẩm** chỉ vì nó được dùng để giải quyết lỗi.

### 8.2. Các nguyên tắc vận hành ticket

- Chỉ ghi thông tin cần để hiểu và xử lý yêu cầu.
- Dùng mã tham chiếu thay vì sao chép toàn bộ hồ sơ vào phần mô tả.
- Phân quyền xem ticket theo loại và mức nhạy cảm.
- Không chuyển ticket bằng cách gửi nguyên nội dung đến hộp thư cá nhân.
- Giới hạn tệp đính kèm, quyền tải, liên kết và thời hạn lưu.
- Có quy trình che, xóa hoặc di chuyển tài liệu nhạy cảm gửi nhầm.
- Không đưa bí mật xác thực vào ghi chú, chat nội bộ hoặc công cụ phân tích.
- Tách nội dung **có thể trả lời người dùng** và ghi chú **chỉ dành cho đội xử lý**.

### 8.3. Ảnh chụp và log từ người dùng

Nếu cần ảnh màn hình:

1. Hướng dẫn người dùng **che dữ liệu không liên quan**.
2. Cảnh báo tránh chụp mật khẩu, OTP, mã QR đăng nhập, tài liệu định danh.
3. Sử dụng kênh tải an toàn nếu ảnh chứa thông tin nhạy cảm bắt buộc.
4. Đánh dấu quyền truy cập và hạn lưu cho tệp.
5. Không đưa ảnh vào tài liệu training chung nếu chưa có điều kiện phù hợp và biện pháp giảm dữ liệu.

Nếu khách đã gửi nhầm dữ liệu nhạy cảm, Support không nên chuyển tiếp nhiều lần để “nhờ người kiểm tra”; cần **khoanh vùng và xử lý theo quy trình**.

### 8.4. Ghi chú nội bộ không phải nhật ký cá nhân vô hạn

Một nhân viên có thể cần ghi nguyên nhân lỗi và hướng xử lý. Nhưng các nhận xét suy đoán về đời tư, sức khỏe, gia đình hoặc tính cách khách hàng không liên quan nhiệm vụ có thể tạo thêm rủi ro. Hãy ghi **sự kiện có căn cứ, mức tối thiểu và theo mục đích hỗ trợ**.

## 9. Operations và vòng đời dữ liệu

### 9.1. Thu thập và tiếp nhận

Operations có trách nhiệm vận hành đúng cấu hình thu thập đã được phê duyệt. Cần kiểm tra cả:

- Biểu mẫu có trường bắt buộc/tùy chọn đúng thực tế không?
- API có tự nhận dữ liệu ngoài allowlist không?
- SDK có gửi IP, device ID, URL hoặc sự kiện ngay khi tải không?
- Nguồn dữ liệu từ bên khác có được gắn đúng mục đích và điều kiện xử lý không?
- Có bản sao không cần ở log hoặc công cụ phân tích không?

Support có trách nhiệm báo khi người dùng phản ánh “ứng dụng hỏi quá nhiều dữ liệu” hoặc “đã từ chối nhưng vẫn bị theo dõi”; đây có thể là tín hiệu **thiết kế/triển khai chưa khớp chính sách**.

### 9.2. Sử dụng và biến đổi

Khi dữ liệu được chuyển giữa hệ thống, Operations cần xác định:

- Bên sử dụng và mục đích.
- Những trường, biến đổi, phép kết hợp và dữ liệu suy luận được tạo ra.
- Luồng có tôn trọng lựa chọn của cá nhân không.
- Quyền truy cập và thời hạn lưu ở từng tầng.
- Có trường hợp chuyển dùng cho mục đích khác mà chưa được đánh giá không.

### 9.3. Chia sẻ và truyền dữ liệu

Không chỉ gửi file mới là chia sẻ. Có thể có luồng qua API, webhook, event bus, SaaS, SDK, dashboard, liên kết chia sẻ và truy cập hỗ trợ từ xa.

Operations cần giữ **danh sách bên nhận thực tế và luồng đã kiểm chứng**; Support cần biết **câu trả lời nào đã được xác nhận và khi nào phải chuyển yêu cầu thông tin đến đầu mối quyền riêng tư**.

### 9.4. Lưu giữ và xóa

Lịch lưu có thể khác theo:

- Loại dữ liệu và mục đích.
- Nghĩa vụ giữ chứng từ hoặc hồ sơ chuyên biệt.
- Hệ thống nguồn, analytics, log, queue và backup.
- Vendor và bản sao liên quan.
- Yêu cầu quyền đã được phê duyệt.

Ops phải kiểm tra job retention và xóa thực tế, retry, cache và cơ chế phục hồi; Support chỉ xác nhận những hành động đã được kiểm chứng và giải thích **phần có ngoại lệ** theo quyết định được phê duyệt.

### 9.5. Kết thúc dịch vụ

Khi đóng tài khoản hoặc dừng tính năng, cần:

1. Phân biệt tài khoản không hoạt động với dữ liệu phải xóa.
2. Xác định nghĩa vụ lưu và những mục đích còn hợp lệ.
3. Dừng luồng thu thập, đồng bộ hoặc chia sẻ không còn cần.
4. Vô hiệu hóa token, truy cập và liên kết chia sẻ liên quan.
5. Xử lý tệp tạm và bản sao theo lịch được phê duyệt.
6. Cung cấp phản hồi cho cá nhân trong phạm vi quyền và nghĩa vụ.

**Không tự suy rằng khóa đăng nhập đồng nghĩa đã xóa toàn bộ dữ liệu.**

## 10. Retention, backup, cache và nguy cơ tái tạo dữ liệu

### 10.1. Vì sao phải nhìn ngoài cơ sở dữ liệu chính?

Một luồng dữ liệu có thể đi:

~~~mermaid
flowchart LR
    A[Biểu mẫu hoặc ứng dụng] --> B[API nguồn]
    B --> C[(Cơ sở dữ liệu)]
    B --> D[Event bus]
    D --> E[Analytics hoặc CRM]
    C --> F[(Backup)]
    B --> G[Log và monitoring]
    E --> H[Nhà cung cấp/đối tác]
    C --> I[Cache]
~~~

Nếu chỉ xóa tại C, dữ liệu có thể vẫn nằm ở **D, E, F, G, H hoặc I**. Không phải mọi bản sao đều có cùng nghĩa vụ, khả năng xóa hoặc thời hạn, nhưng Operations phải có cách biết chúng tồn tại và xử lý trong phạm vi yêu cầu phù hợp.

### 10.2. Quy trình xóa cần phân biệt trạng thái

| Trạng thái | Ý nghĩa | Cách phản hồi an toàn |
| --- | --- | --- |
| Lệnh xóa đã được gửi | Hệ thống đã nhận yêu cầu | Chưa nói đã hoàn tất |
| Nguồn chính đã xử lý | Thao tác ở database gốc thành công | Nêu rõ phần đã xác minh, kiểm tra các nguồn khác |
| Hàng đợi và dịch vụ phụ đã đồng bộ | Những luồng được xác định đã xác nhận | Kiểm tra thất bại/retry và ngoài phạm vi |
| Provider đã xác nhận theo hợp đồng | Có bằng chứng về phạm vi đã xử lý | Không suy rộng sang mọi bên độc lập |
| Backup thuộc vòng đời riêng | Có cơ chế kiểm soát khôi phục và lịch lưu | Giải thích đúng điều kiện và ngoại lệ nếu cần |
| Kết quả đã được duyệt để phản hồi | Phạm vi thực hiện và phần giữ lại được xác minh | Support gửi nội dung tương ứng |

### 10.3. Ngăn dữ liệu “sống lại”

Nếu xóa dữ liệu ở hệ thống chính nhưng một job đồng bộ cũ chạy lại từ queue hoặc backup, dữ liệu có thể xuất hiện lại. Biện pháp có thể gồm:

- Trạng thái đã xóa hoặc điều kiện ngăn tái tạo ở nguồn tích hợp.
- Xử lý dead-letter queue, batch retry và tiến trình replay.
- Quy tắc áp dụng sau khôi phục backup.
- Đồng bộ tín hiệu hạn chế/xóa tới những hệ thống được quản lý.
- Kiểm thử khôi phục bằng dữ liệu giả.
- Theo dõi cảnh báo nếu dữ liệu thuộc trạng thái đã xóa xuất hiện lại.

Không phải một flag xóa mềm dùng mãi mãi là giải pháp tốt cho mọi trường hợp. Cần xem **mục đích và lịch lưu của metadata chống tái tạo**.

## 11. Quy trình xử lý sự cố quyền riêng tư

### 11.1. Support thường là nơi phát hiện đầu tiên

Khách hàng có thể báo:

- Nhìn thấy thông tin người khác khi đăng nhập.
- Nhận email chứa dữ liệu của người lạ.
- Gói dữ liệu export có bản ghi không thuộc mình.
- Đã tắt quảng cáo nhưng nền tảng vẫn gửi sự kiện nhận diện.
- Đã xóa tài khoản nhưng thông tin cũ xuất hiện lại.
- Nhân viên hỗ trợ yêu cầu mật khẩu hoặc gửi link tải công khai.

Support phải biết phân biệt **ticket hỗ trợ thông thường** với **tín hiệu có thể là sự cố dữ liệu** để chuyển ngay theo quy trình phù hợp.

### 11.2. Những bước đầu tiên

1. **Ghi dữ kiện tối thiểu:** Người báo, thời điểm, hệ thống, biểu hiện, mã tham chiếu và dấu hiệu ảnh hưởng.
2. **Báo đúng kênh:** Chuyển cho Security/Privacy/Operations theo mức độ khẩn cấp, không chờ cuối ca nếu nguy cơ tiếp diễn.
3. **Tránh phát tán thêm:** Không gửi ảnh hoặc tệp nhạy cảm đến nhiều kênh; giới hạn người có quyền.
4. **Không tự xóa bằng chứng:** Thông báo đội có thẩm quyền để bảo toàn log/cấu hình liên quan.
5. **Không kết luận sớm:** Chưa có điều tra thì không trả lời “không có ai truy cập” hoặc “mọi dữ liệu an toàn”.
6. **Cung cấp hướng dẫn an toàn:** Khi cần, hướng dẫn người dùng những bước hạn chế rủi ro đã được phê duyệt.

### 11.3. Operations làm gì trong giai đoạn khoanh vùng?

- Xác định nguồn, endpoint, quyền truy cập, tệp, queue và bên nhận.
- Áp dụng biện pháp chặn/giới hạn theo runbook, cân bằng an toàn và bảo toàn bằng chứng.
- Thu hồi link/token/quyền nguy hiểm khi thích hợp.
- Giữ dấu vết cần thiết để xác định dữ liệu nào, ai có khả năng xem, trong khoảng thời gian nào.
- Kiểm tra khả năng ảnh hưởng các tenant/người dùng khác.
- Phối hợp vendor khi dữ liệu đã tới bên ngoài.
- Cập nhật nhóm điều phối sự cố bằng thông tin **đã xác minh và mức độ chưa chắc chắn**.

### 11.4. Pháp lý, an ninh và truyền thông giữ vai trò riêng

Kết luận về **có phải vi phạm dữ liệu theo luật không, phải thông báo cho ai, thời hạn nào, nội dung gì và có ngoại lệ nào** cần được quyết định bởi các đầu mối có thẩm quyền dựa trên luật áp dụng. Support không tự gửi lời hứa bồi thường hoặc kết luận pháp lý. Operations không thay nghĩa vụ thông báo bằng việc âm thầm sửa cấu hình.

### 11.5. Kết thúc sự cố và xử lý hậu quả

Một sự cố chỉ nên được coi xử lý theo quy trình khi đã:

- Khắc phục nguyên nhân và kiểm chứng không còn luồng nguy hiểm trong phạm vi đánh giá.
- Xác định dữ liệu và nhóm người bị ảnh hưởng với mức độ chắc chắn được ghi rõ.
- Rà soát nghĩa vụ và thông tin đối với người liên quan/cơ quan khi cần.
- Phối hợp với bên nhận về dữ liệu đã chuyển.
- Giảm hoặc xử lý bản sao không cần.
- Cập nhật runbook, training, kiểm soát và hồ sơ đánh giá rủi ro.

**Không dùng việc đóng incident để tự xóa nghĩa vụ đang còn đối với người bị ảnh hưởng hoặc dữ liệu đã phát tán.**

## 12. Phối hợp với nhà cung cấp và bên nhận dữ liệu

### 12.1. Tại sao Operations phải biết những bên ngoài?

Một tổ chức có thể dùng hệ thống thanh toán, hạ tầng cloud, CRM, email, vận chuyển, analytics hoặc nền tảng hỗ trợ khách hàng. Nếu dữ liệu cá nhân được gửi hoặc có thể bị truy cập qua những dịch vụ đó, đội vận hành phải biết:

- **Bên nhận thực tế** và chức năng của họ.
- Dữ liệu nào và mục đích nào được chia sẻ.
- Vai trò của mỗi bên theo hoạt động và luật áp dụng.
- Hình thức truyền hoặc cấp quyền: API, dashboard, SDK, tệp, remote support.
- Địa điểm xử lý và nhà xử lý phụ khi liên quan.
- Thời hạn lưu, cơ chế xóa và sự hỗ trợ khi có yêu cầu quyền.
- Kênh khẩn cấp khi có sự cố hoặc thay đổi nhà cung cấp.

**Danh sách vendor đã được mua dịch vụ không nhất thiết trùng danh sách bên nhận đang xử lý dữ liệu.** Ops cần đối chiếu contract/data catalog với cấu hình và lưu lượng thực tế.

### 12.2. Quy trình phối hợp yêu cầu quyền

Ví dụ một khách yêu cầu ngừng xử lý dữ liệu cho email tiếp thị:

1. Support tiếp nhận và xác định tài khoản, mục đích, phạm vi yêu cầu.
2. Đầu mối quyền riêng tư xác định điều kiện và phần cần thực hiện.
3. Operations đổi cờ lựa chọn ở nguồn, chặn job gửi tiếp và gửi yêu cầu tương ứng cho vendor theo quy trình.
4. Vendor xác nhận đã nhận và thực thi trong phạm vi phù hợp.
5. Ops kiểm tra queue/retry và chiến dịch đã lên lịch.
6. Support phản hồi **dựa trên trạng thái đã kiểm chứng**, nêu những phần chưa hoàn tất hoặc ngoại lệ khi cần.

Nếu vendor không phản hồi, **không dùng im lặng làm bằng chứng họ đã xóa hoặc dừng xử lý**. Phải leo thang theo hợp đồng và mốc nghĩa vụ tương ứng.

### 12.3. Không tự chuyển dữ liệu cho nhà cung cấp mới

Một đề nghị “hãy gửi bản dump dữ liệu production cho vendor để họ xem lỗi” cần được đánh giá theo:

- Nhu cầu thực sự và khả năng dùng dữ liệu giả/đã giảm.
- Vai trò và điều kiện xử lý, hợp đồng và kênh chuyển.
- Loại dữ liệu, quy mô, mức nhận diện và nơi xử lý.
- Người có thẩm quyền phê duyệt.
- Quyền truy cập, thời hạn giữ và cách xóa sau khi hỗ trợ.

Một nhân viên không được dùng quyền export kỹ thuật để biến một nhà cung cấp chưa được đánh giá thành bên nhận dữ liệu mới.

### 12.4. Rà soát vendor khi thay đổi

Khi vendor thêm subprocessor, thay vùng xử lý, mở rộng quyền hỗ trợ, dùng dữ liệu để cải thiện mô hình hoặc thay SDK:

- Ops ghi nhận thay đổi và xác minh ảnh hưởng kỹ thuật.
- Chủ hợp đồng/Privacy/Legal xem điều kiện và nghĩa vụ.
- Product xem mục đích và kỳ vọng người dùng.
- Security kiểm tra biện pháp bảo vệ.
- Support nhận hướng dẫn mới nếu thay đổi câu trả lời hoặc kênh yêu cầu quyền.

Không mặc định việc vendor nói “không thay đổi trải nghiệm” có nghĩa **không thay đổi luồng dữ liệu**.

## 13. Thay đổi hệ thống và Privacy by Design trong vận hành

### 13.1. Những thay đổi Ops cần đưa vào review privacy

| Thay đổi | Tín hiệu cần kiểm tra |
| --- | --- |
| Thêm SDK/tracker | Dữ liệu tự thu, metadata, bên nhận, thứ tự lựa chọn/kích hoạt |
| Thêm trường vào API | Payload có gửi thêm cho bên ngoài hoặc log không? |
| Đổi nhà cung cấp cloud | Vùng lưu, quyền remote support, backup và subprocessor |
| Tăng retention log | Mục đích, trường có thể nhận diện, nghĩa vụ và dữ liệu cũ |
| Thêm bảng xếp hạng | Có làm dữ liệu từ riêng tư thành công khai không? |
| Thêm AI vào hỗ trợ | Ticket có được chuyển cho mô hình bên ngoài không? |
| Tạo data warehouse | Mục đích kết hợp, phân quyền, dữ liệu suy luận |
| Cập nhật cơ chế xóa | Có ngăn bản sao cũ tái tạo không? |
| Đổi mặc định consent | Có tôn trọng quyền lựa chọn, điều kiện trước xử lý? |
| Mở tính năng export | Có gói tập trung chứa dữ liệu người khác hoặc token? |

### 13.2. Cổng thay đổi có kiểm soát

Trước phát hành thay đổi xử lý dữ liệu, người phụ trách cần xác định:

1. **Phạm vi:** Điều gì thay đổi so với hiện tại?
2. **Mục đích:** Có thêm mục đích hoặc sử dụng lại dữ liệu cũ không?
3. **Dữ liệu:** Có thu/giữ/chia sẻ nhiều hơn hoặc chi tiết hơn không?
4. **Bên nhận:** Có ai mới được truy cập không?
5. **Luật và quyền:** Có điều kiện thông báo, lựa chọn, hợp đồng, chuyển dữ liệu hoặc đánh giá tác động không?
6. **Kiểm soát:** Ai làm, ai xác minh, cách rollback thế nào?
7. **Bằng chứng:** Có test dữ liệu thật đã được giảm/giả lập, schema và request phù hợp không?

Ops không nhất thiết là người quyết định hợp pháp hay không. Nhưng nếu có luồng dữ liệu mới **không nằm trong hồ sơ đã được phê duyệt**, Ops phải có quyền và trách nhiệm **báo lệch, chặn theo runbook hoặc chuyển người có thẩm quyền xem xét**.

### 13.3. Thay đổi thông báo phải đi cùng thay đổi hệ thống

Chỉnh sửa chính sách quyền riêng tư trên website không tự làm SDK tôn trọng lựa chọn; thay đổi tính năng không tự cập nhật thông báo. Nhóm vận hành và hỗ trợ cần đồng bộ:

- Ngày người dùng được thông tin.
- Ngày xử lý mới bắt đầu.
- Điều kiện kỹ thuật trước kích hoạt.
- Mốc và cách người dùng thay đổi lựa chọn.
- Câu trả lời của Support khi người dùng hỏi “điều gì vừa đổi?”.
- Hồ sơ dữ liệu, bên nhận và giới hạn giữ lại.

### 13.4. Rollback không phải xóa mọi hậu quả

Nếu một phiên bản gửi dữ liệu ngoài phạm vi rồi được rollback, dữ liệu có thể đã tới vendor hoặc được giữ trong queue/log. Ops phải xác định **dữ liệu đã phát sinh, nơi nó đi và nghĩa vụ khắc phục**, không chỉ kiểm tra rằng phiên bản cũ đã được bật lại.

## 14. Giao tiếp minh bạch với người dùng

### 14.1. Trả lời điều đã biết, phân biệt điều chưa xác minh

Một nhân viên Support không nên đưa ra khẳng định tuyệt đối chỉ để xoa dịu:

- “Chúng tôi không chia sẻ với bên nào” khi có nhiều dịch vụ SaaS.
- “Dữ liệu sẽ bị xóa khỏi mọi nơi ngay lập tức” khi còn backup/vùng lưu theo nghĩa vụ.
- “Không có sự cố” khi mới nhận báo cáo.
- “Mọi dữ liệu đều được mã hóa nên không ai có thể thấy” khi nhân viên được phép có quyền đọc.

Nên diễn đạt **đúng phạm vi và mức chắc chắn**:

> “Chúng tôi đã nhận phản ánh về [biểu hiện]. Nhóm phụ trách đang kiểm tra [phạm vi phù hợp]. Chúng tôi sẽ phản hồi qua [kênh] theo quy trình áp dụng. Hiện chưa có đủ kết quả để kết luận dữ liệu nào đã được tiếp cận.”

Đây là mẫu minh họa; trong sự cố thật, nội dung truyền thông có thể cần đầu mối chuyên trách phê duyệt và tuân thủ các nghĩa vụ thông báo.

### 14.2. Không nhầm giải thích với sự đồng ý

Support có thể giải thích mục đích dữ liệu, hướng dẫn người dùng quản lý lựa chọn, nhưng **không được tự bật lại một mục đích đã bị từ chối** khi người dùng chỉ hỏi thông tin. Việc hỏi “bạn có hiểu chính sách không?” khác việc cá nhân tự nguyện đưa ra một lựa chọn theo điều kiện áp dụng.

### 14.3. Mẫu xác nhận tiếp nhận yêu cầu quyền

> **Chủ đề: Đã tiếp nhận yêu cầu [mã]**  
> Chúng tôi đã nhận yêu cầu của bạn về [loại dữ liệu/quyền] vào [mốc]. Yêu cầu sẽ được xem xét theo quy trình và quy định áp dụng. Nếu cần xác minh hoặc làm rõ phạm vi, chúng tôi sẽ liên hệ qua [kênh phù hợp]. Bạn có thể theo dõi hoặc bổ sung thông tin tại [đầu mối]. Thư này chỉ xác nhận tiếp nhận, chưa phải kết luận yêu cầu.

### 14.4. Mẫu phản hồi khi cần thêm xác minh

> **Chủ đề: Xác minh để bảo vệ yêu cầu [mã]**  
> Vì yêu cầu có thể dẫn đến [cung cấp/thay đổi] dữ liệu cá nhân, chúng tôi cần xác minh [tư cách cần thiết] trước khi tiếp tục. Bạn có thể thực hiện qua [kênh và bước tối thiểu]. Nếu không thể sử dụng phương thức này, vui lòng liên hệ [đầu mối] để được hướng dẫn phương án thích hợp. Chúng tôi không yêu cầu mật khẩu, mã OTP hay mã khôi phục trong nội dung chat.

### 14.5. Mẫu thông báo kết quả một phần

> **Chủ đề: Kết quả xử lý yêu cầu [mã]**  
> Chúng tôi đã hoàn tất [phần yêu cầu, dữ liệu và hành động được xác minh]. Đối với [phần chưa thực hiện], [người có thẩm quyền] đã xem xét và xác định [lý do cụ thể, điều kiện áp dụng và phạm vi]. Bạn có thể [hành động/kênh tiếp theo, khiếu nại hoặc xem xét lại nếu luật yêu cầu] tại [đầu mối]. Chúng tôi sẽ tiếp tục theo dõi [tác vụ còn chờ nếu có] và không xem phần đó đã hoàn tất khi chưa được xác nhận.

**Chỉ dùng những mẫu này sau khi điền sự thật và kiểm tra căn cứ.** Không điền tự động các lý do từ chối từ danh sách mã lỗi kỹ thuật.

### 14.6. Khả năng tiếp cận và ngôn ngữ

Đầu mối hỗ trợ cần:

- Dùng ngôn ngữ phù hợp, giải thích thuật ngữ khó.
- Có lựa chọn kênh thích hợp cho người không dùng được ứng dụng.
- Không buộc đăng nhập vào tài khoản đã đóng để xem kết quả yêu cầu xóa.
- Hỗ trợ công nghệ đọc màn hình và thao tác bàn phím ở cổng yêu cầu.
- Không gửi file chứa dữ liệu nhạy cảm trong kênh không phù hợp chỉ vì thuận tiện.

## 15. AI, chatbot và công cụ bên ngoài trong hỗ trợ

### 15.1. Một ticket có thể chứa nhiều dữ liệu riêng tư

Chatbot hoặc trợ lý AI có thể giúp phân loại lỗi, tóm tắt ticket hoặc đề xuất câu trả lời. Nhưng câu hỏi quan trọng là **nội dung ticket có được chuyển cho nhà cung cấp AI, dùng để huấn luyện mô hình hoặc lưu cho mục đích khác không?**

Nhân viên không nên sao chép:

- Hồ sơ khách hàng đầy đủ.
- Bệnh án hoặc dữ liệu nhạy cảm của người dùng.
- Danh sách tài khoản và số định danh.
- Token, session ID có thể dùng để đăng nhập.
- Cuộc trò chuyện có dữ liệu người thứ ba.

vào công cụ AI bên ngoài chưa được phê duyệt, kể cả chỉ để “viết câu trả lời lịch sự hơn”.

### 15.2. Điều kiện sử dụng công cụ hỗ trợ

Trước khi triển khai AI cho Support, cần:

1. Xác định mục đích và dữ liệu đầu vào tối thiểu.
2. Xác minh vai trò của nhà cung cấp, điều kiện xử lý, lưu giữ và chia sẻ tiếp.
3. Đánh giá xem có thể dùng dữ liệu giả hoặc bản tóm tắt đã loại thông tin cá nhân không.
4. Giới hạn quyền và log theo mức cần thiết.
5. Yêu cầu con người kiểm tra những lời khuyên về quyền, cơ sở từ chối hoặc thông báo sự cố.
6. Đánh giá rủi ro sai lệch, tiết lộ và tác động đến nhóm người liên quan.
7. Thiết lập kênh báo lỗi và dừng tích hợp khi có vấn đề.

### 15.3. AI không được tự quyết từ chối quyền

Một mô hình có thể phân loại “đây có vẻ là yêu cầu xóa”, nhưng việc xác định yêu cầu có đủ điều kiện, có ngoại lệ hay không và lời từ chối cuối cần cơ chế đánh giá phù hợp. Tự động hóa chỉ nên thực hiện phần đã được **phê duyệt, có thể kiểm chứng và có cơ chế khắc phục**.

### 15.4. Khi trả lời sai

Nếu chatbot khẳng định “chúng tôi không lưu bất kỳ dữ liệu nào” trong khi hệ thống thực tế còn hồ sơ, Support phải có khả năng sửa thông tin, chuyển cho người phụ trách, cập nhật tri thức và ghi nhận rủi ro lặp lại. **Không để một câu trả lời tự động trở thành bằng chứng về hiện trạng dữ liệu.**

## 16. Bằng chứng, audit và bảo mật của chính hệ thống hỗ trợ

### 16.1. Cần chứng minh điều gì?

Một hồ sơ yêu cầu hoặc hoạt động vận hành nên có thể trả lời:

- Ai đã tiếp nhận và xử lý?
- Người yêu cầu có được xác minh trong phạm vi phù hợp không?
- Quyền/mục đích nào được đánh giá và ai phê duyệt phần cần quyết định?
- Hệ thống hoặc provider nào đã được tác động?
- Hành động nào đã hoàn tất và có kết quả kiểm chứng nào?
- Có lỗi, retry, bản sao hoặc phần chưa giải quyết không?
- Thông điệp nào đã gửi cho cá nhân, bằng kênh gì và khi nào?
- Có yêu cầu xem xét lại, sự cố hoặc khiếu nại sau đóng hồ sơ không?

### 16.2. Không lưu toàn bộ nội dung để “có bằng chứng”

Audit có thể dùng mã yêu cầu, mã tài khoản giả định/định danh được giới hạn, mã job, loại thao tác, mốc thời gian và mã tham chiếu xác minh. Tránh:

- Bản sao toàn bộ hồ sơ cá nhân trong log.
- Mật khẩu/OTP/token hoặc URL chứa bí mật.
- Bản dữ liệu xuất lớn trong nội dung audit.
- Ảnh tài liệu định danh khi chỉ cần ghi kết quả xác minh theo quy định.
- Thông tin người khác không cần để giải quyết yêu cầu.

Hồ sơ audit cũng cần mục đích, quyền truy cập, hạn lưu và biện pháp bảo vệ. Một tập log không được kiểm soát có thể làm tăng rủi ro chính nó được tạo ra để giảm.

### 16.3. Chất lượng bằng chứng

Phân biệt:

| Bằng chứng | Có thể chứng minh | Không tự chứng minh |
| --- | --- | --- |
| Ticket ở trạng thái CLOSED | Nhân viên đã đóng quy trình | Mọi dữ liệu đã được xóa/thực thi đúng |
| Lệnh xóa trả về thành công | Một tác vụ được hệ thống chấp nhận/hoàn tất theo phạm vi của lệnh | Mọi bản sao và provider đã xử lý |
| Email gửi thành công | Hệ thống gửi đã xử lý thông điệp | Cá nhân chắc chắn đọc và hiểu |
| Log API không có lỗi | Các request được log có trạng thái phù hợp | Không có chia sẻ sai ở luồng không được log |
| Vendor xác nhận xử lý | Bên đó tuyên bố đã thực hiện phạm vi được ghi | Mọi bên khác hoặc subprocessor đã xử lý |
| Kiểm thử truy cập chéo tenant đạt | Những kịch bản đã thử không có lỗi | Không tồn tại lỗ hổng khác ở mọi API |

Chỉ khẳng định theo **phạm vi mà bằng chứng thực sự hỗ trợ**.

### 16.4. Quản lý vòng đời hồ sơ hỗ trợ

Khi ticket đóng, các ảnh, tệp đính kèm, gói xuất, đường dẫn tải và bản sao bên thứ ba phải được quản lý theo lịch phù hợp; không mặc định giữ vô thời hạn chỉ vì có thể có nhu cầu tra cứu sau này.

## 17. Đào tạo, quality assurance và quản lý kiến thức

### 17.1. Nhân viên tuyến đầu cần những kỹ năng gì?

- Nhận diện yêu cầu quyền từ ngôn ngữ đời thường.
- Đặt câu hỏi làm rõ tối thiểu, không đòi dữ liệu không cần.
- Sử dụng đúng kênh xác minh và chuyển cấp.
- Không tiết lộ sự tồn tại tài khoản/dữ liệu người khác.
- Tránh chia sẻ nội dung nhạy cảm khi nhờ hỗ trợ nội bộ.
- Hiểu khác biệt giữa “đã gửi lệnh” và “đã thực thi”.
- Biết khi nào phải báo incident khẩn, không chỉ thêm ghi chú ticket.
- Giải thích kết quả và lý do có căn cứ mà không áp đặt hoặc hứa quá mức.
- Biết cập nhật tài liệu khi câu trả lời cũ không còn đúng với sản phẩm.

### 17.2. Knowledge base nội bộ nên có

| Nội dung | Mục đích |
| --- | --- |
| Cách nhận diện quyền và kênh yêu cầu | Không bỏ sót ticket |
| Bảng tuyến xử lý và chủ sở hữu | Chuyển đúng người chịu trách nhiệm |
| Quy trình xác minh theo mức rủi ro | Tránh mạo danh hoặc thu quá mức |
| Sơ đồ nguồn dữ liệu/bên nhận đã được phép dùng | Không đoán hiện trạng |
| Mẫu phản hồi đã được review | Giải thích rõ, không tự tạo lý do từ chối |
| Runbook sự cố và kênh báo cáo | Không chậm khi có dấu hiệu lộ dữ liệu |
| Phương thức sửa/xóa/tải dữ liệu được phép | Không tự chạy lệnh ngoài quyền |
| Câu hỏi thường gặp về retention/backup | Không hứa sai về xóa toàn bộ |
| Danh mục điều chưa chắc chắn/đang thay đổi | Tránh trả lời dựa trên tài liệu lỗi thời |
| Quy trình cập nhật KB | Có owner, phiên bản và người xác minh |

### 17.3. Review chất lượng ticket

Một buổi QA định kỳ có thể chọn mẫu ticket **đã được giảm thông tin định danh** và kiểm tra:

- Phân loại đúng quyền hay chỉ xử lý như lỗi sản phẩm?
- Có hỏi dữ liệu không cần không?
- Có xác minh tương xứng không?
- Có lộ thông tin người khác trong email hoặc màn hình hỗ trợ không?
- Có chuyển đúng tuyến và thời hạn không?
- Có trả lời chính xác phần đã làm/chưa làm không?
- Có phát hiện dấu hiệu incident hay bị bỏ qua?
- Có làm hài lòng người dùng bằng cách hứa sai về xóa hoặc bảo mật không?

QA phải cải thiện quy trình, **không khuyến khích nhân viên từ chối yêu cầu để giảm lượng công việc**.

### 17.4. Training từ tình huống giả

Dùng môi trường thử và dữ liệu giả để tập cách:

- Nhận diện tài khoản bị mạo danh.
- Xử lý yêu cầu gồm nhiều quyền.
- Ngăn gửi nhầm file.
- Phân biệt xóa nguồn và xóa ở vendor.
- Cảnh báo sau khi SDK tự thu dữ liệu.
- Giao tiếp khi chưa có kết quả điều tra.

Không sao chép hồ sơ của người dùng thật vào tài liệu đào tạo đại trà chỉ vì “nó là ví dụ thực tế”.

## 18. Runbook vận hành: từ sự kiện đến kết quả

### 18.1. Runbook A — Khách báo dữ liệu người khác hiện trong tài khoản

**Đầu vào:** Người dùng gửi thông báo có thể thấy địa chỉ, tên hoặc dữ liệu đơn hàng của người khác.

**Support cần làm:**

1. Ghi mã tài khoản/ticket theo quy trình, thời điểm và biểu hiện đã được mô tả.
2. Không yêu cầu khách gửi toàn bộ dữ liệu người khác; hướng dẫn giảm thông tin khi cung cấp bằng chứng.
3. Chuyển ngay kênh sự cố theo mức độ đã định, tránh chờ xử lý thường.
4. Chỉ phản hồi thông tin đã được xác minh, không tự kết luận không có rò rỉ.

**Ops/Security cần làm:**

1. Xác định API, tenant, cache, tài khoản dịch vụ và thời gian có khả năng ảnh hưởng.
2. Khoanh vùng hoặc giới hạn luồng theo quy trình, bảo toàn log cần thiết.
3. Kiểm tra có truy cập ngoài quyền, bao nhiêu tài khoản, loại dữ liệu nào.
4. Phối hợp đầu mối Privacy/Legal đánh giá nghĩa vụ và hành động tiếp theo.
5. Vá, kiểm thử truy cập chéo và xác minh sau phát hành.

**Điều kiện đóng:** Có bằng chứng khắc phục, phạm vi ảnh hưởng được ghi rõ ở mức xác minh được, quyết định thông báo được đánh giá và hồ sơ theo dõi còn lại được giao owner.

### 18.2. Runbook B — Yêu cầu xóa và ngừng tiếp thị

**Support:** Phân loại hai yêu cầu độc lập, xác minh người dùng, không hứa “xóa mọi dữ liệu” trước rà soát.

**Privacy/Owner:** Xác định phạm vi xóa/ngừng theo mục đích, ngoại lệ và điều kiện áp dụng.

**Ops:** Dừng các luồng marketing liên quan, kiểm tra batch/queue/vendor, xóa hoặc hạn chế dữ liệu theo yêu cầu đã duyệt, xử lý bản sao theo lịch và xác minh.

**Support:** Trả lời theo từng phần, nêu kết quả và lý do giữ lại nếu có quyết định phù hợp.

**Kiểm chứng:** Không còn chiến dịch tương ứng gửi ngoài phạm vi, không tái tạo dữ liệu từ queue, trạng thái vendor đúng như phản hồi.

### 18.3. Runbook C — Nhân viên gửi nhầm CSV

**Đầu tiên:** Báo incident, hạn chế chia sẻ tiếp, bảo toàn email/log và xác định tệp, người nhận, thời điểm.

**Ops/Security:** Thu hồi quyền truy cập nếu khả thi, đánh giá tệp đã được mở/tải hay chưa, số người và loại dữ liệu liên quan.

**Privacy/Legal:** Đánh giá điều kiện thông báo, quyền và nghĩa vụ theo luật và hợp đồng.

**Support:** Dùng mẫu giao tiếp đã duyệt, không tự hứa thu hồi toàn bộ bản sao nếu không kiểm chứng.

**Cải tiến:** Thêm giới hạn export, xác minh người nhận, link hết hạn, giảm trường, quy tắc kiểm tra trước gửi và diễn tập lại.

### 18.4. Runbook D — Sự kiện SDK trái với lựa chọn

**Tín hiệu:** Người dùng từ chối một mục đích nhưng thiết bị vẫn gửi request định danh đến bên nhận liên quan.

**Ops:** Kiểm tra trước/sau lựa chọn, khởi tạo SDK, tag manager, remote config và bản phát hành; đánh giá phạm vi tài khoản; dừng hoặc giới hạn luồng nếu cần.

**Privacy/Product:** Xác định mục đích, cơ sở/điều kiện, thông báo và hậu quả dữ liệu đã gửi.

**Support:** Ghi phản ánh và cung cấp thông tin đã được duyệt, không bật lại mục đích để “kiểm tra lỗi” trên tài khoản của người dùng.

**Kiểm chứng:** SDK không gửi ngoài điều kiện khi mới mở ứng dụng, khi lựa chọn thay đổi, khi đăng xuất và sau cập nhật phiên bản, trong các trường hợp liên quan.

## 19. Mô hình phối hợp và đường leo thang

### 19.1. Sơ đồ tổng quan

~~~mermaid
flowchart TD
    A[Người dùng hoặc monitoring phát hiện vấn đề] --> B[Support hoặc Operations tiếp nhận]
    B --> C[Phân loại: quyền dữ liệu, lỗi vận hành, dấu hiệu sự cố, thay đổi]
    C --> D{Có nguy cơ lộ hoặc xử lý sai đang tiếp diễn?}
    D -- Có --> E[Security/Incident response và Privacy được báo ngay]
    D -- Chưa rõ hoặc không --> F[Chuyển owner của quyền/hoạt động liên quan]
    E --> G[Ops khoanh vùng, giữ bằng chứng và xác minh]
    F --> H[Phân tích phạm vi quyền, mục đích và nguồn dữ liệu]
    G --> I[Đánh giá pháp lý, tác động và quyết định theo thẩm quyền]
    H --> I
    I --> J[Ops/Engineering thực thi hành động đã phê duyệt]
    J --> K[Kiểm tra nguồn, bản sao, vendor và hiệu lực]
    K --> L[Support gửi phản hồi có căn cứ qua kênh an toàn]
    L --> M[Lưu bằng chứng, cập nhật runbook và giám sát]
~~~

Sơ đồ là khung mẫu. Với sự cố cần ứng phó ngay để ngăn tác hại, hành động kỹ thuật có thể diễn ra song song với việc đánh giá pháp lý **trong phạm vi runbook và thẩm quyền đã được giao**, không nên chờ một quy trình tuần tự cứng nhắc làm tình hình xấu đi.

### 19.2. Đường leo thang cần dễ sử dụng

Mỗi ca trực cần biết:

- Cách liên hệ chủ dịch vụ và người trực ứng phó.
- Đường báo Security khi có dấu hiệu lộ dữ liệu.
- Đầu mối Privacy/Legal khi yêu cầu quyền có ngoại lệ hoặc khi cần kết luận nghĩa vụ.
- Owner dữ liệu/vender khi cần phối hợp bên ngoài.
- Kênh liên hệ sau giờ làm và thay thế khi người phụ trách vắng mặt.
- Quy trình phân loại mức độ khẩn cấp.

Không nên giấu đầu mối trong một tài liệu dài mà Support không thể tìm lúc khẩn cấp. Mỗi kênh cần được **thử định kỳ** và có người chịu trách nhiệm cập nhật.

### 19.3. “Chuyển rồi thôi” không phải bàn giao

Khi chuyển ticket hoặc incident, cần có:

- Mã và bối cảnh vấn đề.
- Những dữ kiện đã xác minh và điều chưa rõ.
- Hành động đã làm, tránh thao tác trùng hoặc làm mất bằng chứng.
- Mốc thời gian và deadline liên quan.
- Người nhận trách nhiệm và cách cập nhật trạng thái.

Support vẫn cần theo dõi **đầu ra để phản hồi người dùng**, dù không tự ra quyết định pháp lý. Ops vẫn cần theo dõi job/vendor, dù đã gửi tác vụ sang hệ thống khác.

## 20. Mẫu hồ sơ vận hành bằng YAML

Ví dụ này là **bản ghi giả để học về phân công và kiểm chứng**, không có dữ liệu cá nhân thật, không thay thế hệ thống quản lý quyền hoặc hướng dẫn luật định.

~~~yaml
case_id: "PRIV-OPS-EXAMPLE-005"
service: "SECURITY_DATA_PROTECTION_PRIVACY"
received_via: "support_portal"
category: "rights_request"
request_summary: "Đề nghị ngừng marketing và xử lý dữ liệu liên quan"
requester_reference: "pseudonymous-account-reference"
identity_verification:
  status: "verified_by_approved_process"
  raw_identity_documents_stored_in_ticket: false
applicable_law: "Xác định cho tình huống thực"
legal_deadline:
  status: "requires_applicable_law_review"
  due_at: null
owner_roles:
  support: "Tiếp nhận, giao tiếp và theo dõi"
  privacy: "Đánh giá phạm vi quyền và điều kiện"
  operations: "Thực thi và xác minh luồng dữ liệu"
  security: "Hỗ trợ khi có dấu hiệu sự cố"
  vendor_owner: "Điều phối bên nhận theo hợp đồng"
requested_parts:
  - part_id: "marketing-optout"
    decision: "pending_approved_scope"
    technical_actions:
      - "Cập nhật trạng thái xử lý ở nguồn"
      - "Kiểm tra queue, batch và vendor liên quan"
    execution_status: "not_started"
    verified: false
  - part_id: "erase-related-data"
    decision: "pending_legal_review"
    technical_actions:
      - "Xác định các bản sao và retention"
    execution_status: "not_started"
    verified: false
communication:
  acknowledgement_sent: true
  completion_message_approved: false
  final_response_sent: false
incident_escalation:
  required: "assess_if_processing_continues_outside_allowed_scope"
audit:
  evidence_references: []
  raw_personal_data_in_log: false
  retention_policy: "Theo lịch được phê duyệt"
review_triggers:
  - "Có kết quả xử lý từ vendor"
  - "Có phát hiện luồng SDK hoặc queue chưa dừng"
  - "Có yêu cầu hoặc phản hồi mới của chủ thể dữ liệu"
status: "in_progress"
~~~

### 20.1. Trạng thái “pending” bảo vệ tính trung thực

Nếu Privacy chưa quyết định phạm vi, Ops chưa được tự suy ra một thao tác xóa hợp lệ cho mọi loại dữ liệu. Nếu Ops chưa kiểm chứng kết quả vendor, Support chưa được gửi lời hứa “toàn bộ dữ liệu đã bị xóa”. **Trạng thái chưa hoàn tất là một thông tin cần quản trị, không phải thất bại phải che đi.**

### 20.2. Không biến sổ ticket thành kho dữ liệu mới

Mẫu dùng mã tham chiếu giả thay vì email/số điện thoại. Hệ thống thật cần thiết kế trường theo mục đích, phân quyền, hạn lưu và khả năng liên kết về hồ sơ nguồn được kiểm soát. Không để mỗi bước thêm bản sao nhạy cảm chỉ để thuận tiện tra cứu.

## 21. Ví dụ TypeScript: kiểm tra tình trạng trước khi gửi kết quả

Đoạn mã sau chỉ minh họa **cổng kiểm tra tính đầy đủ của hồ sơ vận hành**. Nó không phán quyết quyền, ngoại lệ, mức xác minh danh tính hay thời hạn pháp lý. Những điều kiện đó phải được xác định bằng quy trình và người có thẩm quyền.

~~~ts
type ExecutionState =
  | "not_started"
  | "in_progress"
  | "verified_complete"
  | "exception_approved";

type RequestPart = {
  partReference: string;
  descriptionForUser: string;
  state: ExecutionState;
  verifiedResultReference?: string;
  approvedExceptionReference?: string;
  reasonForUser?: string;
};

type PrivacyCase = {
  caseReference: string;
  identityCheckComplete: boolean;
  responseChannelVerified: boolean;
  legalScopeReviewed: boolean;
  legalDeadlineReviewed: boolean;
  parts: RequestPart[];
};

type Readiness =
  | { ready: false; missing: string[] }
  | { ready: true; outcome: "fulfilled" | "partial" | "not_actioned" };

function assessFinalResponseReadiness(
  request: PrivacyCase
): Readiness {
  const missing: string[] = [];

  if (!request.identityCheckComplete) {
    missing.push("Xác minh người yêu cầu chưa được hoàn tất");
  }
  if (!request.responseChannelVerified) {
    missing.push("Kênh giao kết quả chưa được xác minh");
  }
  if (!request.legalScopeReviewed) {
    missing.push("Phạm vi quyền hoặc ngoại lệ chưa được duyệt");
  }
  if (!request.legalDeadlineReviewed) {
    missing.push("Mốc phản hồi theo luật chưa được rà soát");
  }
  if (request.parts.length === 0) {
    missing.push("Chưa có các phần yêu cầu cần xử lý");
  }

  for (const part of request.parts) {
    if (part.state === "not_started" ||
        part.state === "in_progress") {
      missing.push("Phần chưa xong: " + part.partReference);
    }
    if (part.state === "verified_complete" &&
        !part.verifiedResultReference) {
      missing.push("Thiếu chứng cứ: " + part.partReference);
    }
    if (part.state === "exception_approved" &&
        (!part.approvedExceptionReference ||
         !part.reasonForUser)) {
      missing.push("Thiếu lý do được duyệt: " + part.partReference);
    }
  }

  if (missing.length > 0) {
    return { ready: false, missing };
  }

  const fulfilled = request.parts.filter(
    part => part.state === "verified_complete"
  ).length;

  if (fulfilled === request.parts.length) {
    return { ready: true, outcome: "fulfilled" };
  }
  if (fulfilled === 0) {
    return { ready: true, outcome: "not_actioned" };
  }
  return { ready: true, outcome: "partial" };
}

// Lưu ý:
// - Boolean "legalScopeReviewed" phải do luồng được tin cậy cấp,
//   không phải cờ người dùng hoặc nhân viên tùy ý sửa.
// - "verified_complete" chỉ được đặt theo bằng chứng thực tế.
// - Không hiển thị tham chiếu audit nội bộ chứa thông tin nhạy cảm.
// - Logic này không tự xác định quyền, ngoại lệ hoặc hạn luật.
// - Một số trường hợp cần gửi thông báo tiến độ/gia hạn trước
//   khi có kết luận cuối: không dùng hàm này để ngăn nghĩa vụ đó.
~~~

### 21.1. Phân biệt “sẵn sàng gửi kết quả cuối” và “cần gửi thông báo tiến độ”

Một yêu cầu có thể chưa hoàn tất nhưng vẫn có nghĩa vụ cập nhật, thông báo gia hạn hợp lệ hoặc giải thích việc cần xác minh trong thời hạn nhất định. Vì vậy hàm trên **không được dùng để cấm gửi mọi thông tin đến người dùng** khi còn phần đang xử lý.

### 21.2. Định danh và dữ liệu trong log

Khi kiểm tra trạng thái:

- Dùng mã yêu cầu và mã tác vụ thay cho nội dung bản ghi cá nhân.
- Không log đối tượng request chứa dữ liệu hồ sơ hoặc token truy cập.
- Bảo vệ chi tiết lý do pháp lý trong kho có quyền tương ứng.
- Tách thông điệp người dùng với chú thích chỉ dùng nội bộ.
- Có thời hạn lưu và kiểm soát truy cập cho audit.

### 21.3. Gating ở đúng nơi

Kiểm tra trước khi gửi email không thay thế phân quyền ở **endpoint tạo gói dữ liệu**, hệ thống xóa, API đổi tài khoản hoặc quyền của vendor. Những hành động nhạy cảm cần điều kiện thực thi **tại điểm thao tác**, không chỉ trong giao diện Support.

## 22. Các mức dịch vụ và chỉ số đánh giá trách nhiệm

### 22.1. SLA vận hành khác thời hạn luật định

Tổ chức có thể đặt SLA nội bộ, ví dụ mức ưu tiên cho sự cố hoặc thời gian chuyển yêu cầu. Tuy nhiên:

- SLA nội bộ **không thể kéo dài** thời hạn pháp luật yêu cầu.
- Một quy định pháp lý có thể thay đổi theo loại quyền hoặc tình huống.
- Yêu cầu từ nhiều kênh đều cần được tiếp nhận và quản lý phù hợp, không chỉ form chuẩn.
- Việc chuyển ticket hoặc chờ vendor không tự đặt lại đồng hồ thời hạn.

**Không đưa một con số ngày cứng trong mẫu runbook rồi coi đó là luật áp dụng cho mọi cá nhân và quốc gia.**

### 22.2. Chỉ số cho Support

| Chỉ số | Giá trị quản trị | Rủi ro nếu tối ưu sai |
| --- | --- | --- |
| Tỷ lệ nhận diện đúng yêu cầu quyền | Giảm bỏ sót từ chat/email thông thường | Chuyển mọi ticket thành DSR không cần thiết |
| Tỷ lệ chuyển đúng owner | Giảm trễ hạn và chuyển vòng quanh | Chuyển xong không theo dõi kết quả |
| Tỷ lệ phản hồi giải thích rõ phạm vi và lý do | Giúp cá nhân hiểu và thực hiện quyền | Chỉ dùng mẫu văn bản dài không căn cứ |
| Lỗi xác minh và gửi nhầm | Phát hiện rủi ro tiết lộ hoặc chiếm tài khoản | Tăng thu giấy tờ quá mức để “an toàn” |
| Tỷ lệ yêu cầu phải mở lại | Thấy chất lượng kết quả kém | Gây khó cho người dùng khi muốn mở lại |
| Phản ánh “đã xóa nhưng vẫn nhận tiếp thị” | Nhận diện lệch giữa lời hứa và kỹ thuật | Đóng ticket không điều tra luồng |

### 22.3. Chỉ số cho Operations

| Chỉ số | Ý nghĩa | Giới hạn |
| --- | --- | --- |
| Luồng dữ liệu có owner và bên nhận đã xác minh | Độ bao phủ bản đồ thực tế | Không chứng minh tất cả xử lý đều hợp lệ |
| Tỷ lệ job retention/xóa có đối soát | Kiểm soát thực thi dữ liệu | Success code không chứng minh mọi bản sao đã xóa |
| Số cảnh báo quyền truy cập quá rộng | Nhận diện khả năng dùng sai | Không có cảnh báo không có nghĩa không có rủi ro |
| Tỷ lệ thay đổi có review privacy trước phát hành | Mức áp dụng Privacy by Design | Một checkbox review không tự bảo đảm chất lượng |
| Số SDK/endpoint ngoài catalog | Sai lệch được phát hiện | Kiểm tra không bao phủ có thể bỏ sót nhiều luồng |
| Thời gian phát hiện và khoanh vùng luồng dữ liệu sai | Giảm hậu quả tiếp diễn | Không làm mất hậu quả đã phát sinh |
| Số lỗi tái tạo dữ liệu sau xóa | Chất lượng lifecycle | Không chỉ đếm lỗi được người dùng báo |
| Mức kiểm chứng nhà cung cấp | Độ tin cậy các luồng phụ | Xác nhận vendor không bao trùm mọi bên nhận |

### 22.4. Chỉ số cần được diễn giải bằng quyền cá nhân

Đóng nhiều ticket trong một ngày không phải thành tích tốt nếu các yêu cầu bị từ chối mù quáng. Tắt log hoàn toàn để “giảm rủi ro lưu dữ liệu” cũng có thể làm mất bằng chứng điều tra và gây hại quyền người dùng. Cần cân bằng **tối thiểu hóa dữ liệu, khả năng chứng minh và nghĩa vụ quản trị**.

### 22.5. Sơ đồ theo dõi trạng thái

~~~mermaid
stateDiagram-v2
    [*] --> Received
    Received --> Triaged
    Triaged --> IdentityReview
    IdentityReview --> ScopeReview: Xác minh phù hợp
    IdentityReview --> WaitingForRequester: Cần bổ sung
    WaitingForRequester --> IdentityReview: Đã phản hồi
    ScopeReview --> Assigned: Phạm vi được xác định
    ScopeReview --> ExpertReview: Cần quyết định ngoại lệ
    ExpertReview --> Assigned: Có phạm vi được phê duyệt
    Assigned --> Executing
    Executing --> Verification
    Verification --> Executing: Phát hiện lỗi hoặc bản sao
    Verification --> ResponseReady: Kết quả đủ căn cứ
    ResponseReady --> ResponseSent
    ResponseSent --> Closed
    Closed --> Reopened: Phát hiện kết quả không đúng
    Reopened --> ExpertReview
~~~

Đây là mô hình trạng thái cho **yêu cầu quyền**, không đồng nhất với vòng đời **incident** có thể cần khoanh vùng và thông báo theo quy trình khác. Trạng thái chờ người dùng hoặc chờ thẩm định không mặc nhiên dừng thời hạn luật định.

## 23. Tám tình huống thực hành

### Tình huống A — Support đòi OTP để “xác nhận”

Người dùng báo không đăng nhập được. Nhân viên hỗ trợ yêu cầu chụp mã OTP gửi qua SMS để xác nhận tài khoản. Người dùng làm theo; sau đó một bên khác đăng nhập vào tài khoản.

**Phân tích:** OTP là bí mật xác thực được thiết kế để chính chủ nhập vào luồng đăng nhập; yêu cầu gửi cho nhân viên tạo nguy cơ chiếm đoạt và sai quy trình. Mục tiêu xác minh danh tính không cho phép thu mọi loại dữ liệu xác thực.

**Support phải làm:** Dừng yêu cầu OTP, hướng dẫn quy trình phục hồi đã phê duyệt, thông báo đầu mối Security nếu có nghi ngờ chiếm đoạt; tránh sao chép OTP vào ticket.

**Operations phải làm:** Kiểm tra phiên và quyền truy cập, giới hạn/thu hồi theo runbook, điều tra dấu vết khi cần và củng cố luồng xác minh không tiết lộ mã.

**Bài học:** **Xác minh đúng người** cần cách an toàn, không phải thu bí mật đăng nhập.

### Tình huống B — Đã tắt marketing nhưng vẫn nhận email

Khách từ chối bản tin trong ứng dụng. Support nhìn thấy cờ đã đổi nên trả lời “mọi tiếp thị đã dừng”. Một batch cũ tiếp tục gửi danh sách tới email provider.

**Phân tích:** Trạng thái UI và luồng thực tế khác nhau; có thể ảnh hưởng lựa chọn của cá nhân và nghĩa vụ xử lý theo mục đích.

**Support:** Tiếp nhận như phản ánh chưa thực thi quyền/lựa chọn, không yêu cầu người dùng bật lại cờ.

**Operations:** Kiểm tra batch, queue, retry, vendor và những mục đích gửi khác nhau; cập nhật điều kiện và xác minh.

**Privacy/Product:** Đánh giá cơ sở xử lý và các nghĩa vụ phát sinh cho dữ liệu đã gửi.

**Bài học:** **Một cờ trong tài khoản không phải bằng chứng toàn bộ hệ sinh thái đã dừng**.

### Tình huống C — Kỹ sư xuất dữ liệu production cho vendor

Nhà cung cấp phần mềm đề nghị đội vận hành gửi toàn bộ bản sao database production để chẩn đoán lỗi. Một kỹ sư có quyền dump và dự định chia sẻ qua link công khai hết hạn sau một tuần.

**Phân tích:** Quyền kỹ thuật xuất dữ liệu không đồng nghĩa được phép chia sẻ cho vendor. Phải xem mức cần thiết, hợp đồng, vai trò, bên nhận, mục đích, nơi xử lý và tác động đến người dùng.

**Operations:** Tìm dữ liệu giả/đã giảm đủ để tái hiện; không gửi bản dump ngoài quy trình phê duyệt; giới hạn truy cập và hạn lưu khi thật sự cần.

**Privacy/Legal/Security:** Đánh giá điều kiện xử lý, hợp đồng, kênh và rủi ro.

**Support:** Không đề nghị khách gửi thêm dữ liệu riêng tư để “tạo tập test” khi không cần.

**Bài học:** **Khả năng làm được** không phải **quyền được làm**.

### Tình huống D — Tài khoản đóng nhưng hồ sơ tồn ở CRM

Người dùng yêu cầu đóng tài khoản và xóa dữ liệu được phép xóa. Giao diện không cho đăng nhập nữa, nhưng CRM vẫn có địa chỉ, lịch sử hỗ trợ và cờ marketing.

**Phân tích:** Đóng tài khoản không tự là xóa dữ liệu. Cần xác định mục đích còn tồn, ngoại lệ, phạm vi quyền và bản sao.

**Support:** Không trả lời “đã xóa toàn bộ” vì màn hình đăng nhập đóng; phân biệt kết quả đóng tài khoản và xử lý dữ liệu.

**Operations:** Truy vết CRM, vendor, cache, log và retention, ngăn dữ liệu quay lại; cung cấp bằng chứng kiểm tra.

**Privacy:** Duyệt phạm vi xóa/giữ và lời phản hồi.

**Bài học:** Bảo vệ quyền riêng tư cần **đúng suốt vòng đời**, không chỉ sửa trạng thái tài khoản.

### Tình huống E — Báo lộ dữ liệu được phân loại thành lỗi giao diện

Một khách gửi ảnh màn hình thể hiện dữ liệu đơn hàng của người khác. Ticket được đánh dấu “UI glitch”, đợi ca tuần sau. Trong thời gian đó nhiều tài khoản khác vẫn có thể xem dữ liệu.

**Phân tích:** Tín hiệu truy cập chéo người dùng phải được phân loại và leo thang theo nguy cơ, không chờ xác định lỗi đồ họa hay API.

**Support:** Báo kênh Security/incident theo runbook, không chuyển tiếp ảnh không giới hạn.

**Operations:** Kiểm tra phân quyền, cache, session, phạm vi ảnh hưởng và chặn luồng sai; bảo toàn bằng chứng.

**Privacy/Legal:** Xem xét nghĩa vụ và phản hồi người liên quan khi cần.

**Bài học:** **Triaging đúng mức** có thể làm giảm hậu quả cho nhiều người, dù Support không tự điều tra kỹ thuật.

### Tình huống F — Nhân viên hỗ trợ xem hồ sơ người quen

Một nhân viên có quyền xem CRM do công việc, dùng quyền đó để xem lịch sử mua hàng của người quen mà không có ticket hay mục đích hỗ trợ.

**Phân tích:** Quyền truy cập hệ thống không cho phép sử dụng cho mục đích cá nhân; đây có thể là truy cập ngoài thẩm quyền và vấn đề quyền riêng tư/an ninh.

**Operations/Security:** Giám sát truy cập theo nhu cầu, giới hạn quyền, đánh giá sự kiện, bảo vệ audit.

**Support management:** Đào tạo về mục đích hợp lệ, xử lý vi phạm theo chính sách và nghĩa vụ áp dụng, không tự xem thêm dữ liệu để điều tra thay Security.

**Privacy/Legal:** Đánh giá hậu quả với cá nhân và nghĩa vụ liên quan.

**Bài học:** **Need-to-know** cần cả chính sách, phân quyền và kiểm soát hành vi thực tế.

### Tình huống G — Chatbot trả lời sai về retention

Người dùng hỏi dữ liệu hỗ trợ giữ bao lâu. Chatbot dùng bài viết đã lỗi thời, trả lời “mọi ticket bị xóa sau 30 ngày”; thực tế một số loại ticket có lịch khác và nhà cung cấp đang giữ thêm bản sao.

**Phân tích:** Sự sai lệch giữa tài liệu và hoạt động khiến người liên quan không thể hiểu vòng đời dữ liệu. Không thể dùng lời của chatbot làm bằng chứng retention thật.

**Support:** Chuyển câu hỏi và sửa phản hồi theo thông tin được xác minh.

**Operations/Vendor owner:** Kiểm tra lịch lưu ở các nguồn, cấu hình và hợp đồng.

**Privacy/Content owner:** Cập nhật thông báo và KB, xem nghĩa vụ công bố thay đổi.

**Bài học:** **Tri thức hỗ trợ phải theo kịp cấu hình vận hành**, và không được tạo lời hứa không có bằng chứng.

### Tình huống H — Nhà xử lý phụ thêm vùng truy cập mới

CRM thông báo thêm một nhóm hỗ trợ từ khu vực khác với quyền xem một số dữ liệu khách hàng. Product nói không cần xử lý vì “không có tính năng mới”.

**Phân tích:** Dù giao diện không đổi, địa điểm truy cập và chuỗi xử lý có thể thay đổi; cần xem vai trò, hợp đồng, điều kiện chuyển dữ liệu, nhóm trường và quyền.

**Operations:** Kiểm tra quyền remote support, dữ liệu thực tế và cấu hình vùng.

**Vendor owner/Privacy/Legal:** Rà soát điều kiện nhà xử lý phụ, thông tin minh bạch và chuyển dữ liệu khi áp dụng.

**Support:** Cập nhật cách trả lời về nhóm bên nhận sau khi có kết luận chính xác.

**Bài học:** Thay đổi nhà cung cấp có thể tạo **rủi ro privacy mới** dù không thay màn hình sản phẩm.

## 24. Kiểm tra quyết định: ai làm gì trong tình huống khó?

| Vấn đề | Không nên giao riêng cho | Cần phối hợp |
| --- | --- | --- |
| Từ chối yêu cầu xóa vì nghĩa vụ lưu | Support tuyến đầu | Privacy/Legal, chủ dữ liệu, Ops cung cấp bằng chứng |
| Cấp truy cập khẩn dữ liệu production | Bất kỳ kỹ sư tự cấp | Owner được ủy quyền, Security/Ops, audit phù hợp |
| Công khai sự cố dữ liệu | Nhân viên nhận ticket tự quyết | Incident command, Security, Privacy/Legal, truyền thông theo quy chế |
| Gửi dữ liệu production cho vendor | Người có nút export | Chủ hợp đồng, Privacy/Legal, Security, Ops |
| Đổi mặc định công khai hồ sơ | Đội giao diện tự triển khai | Product, Privacy, Ops, Engineering/Security |
| Xóa dữ liệu trong backup | Support hứa ngay | Data owner, Ops/backup team, Privacy/Legal |
| Trả lời yêu cầu từ cơ quan nhà nước | Helpdesk suy từ email | Đầu mối pháp lý/tuân thủ và Security khi cần |
| Bật AI đọc ticket hỗ trợ | Người quản lý chatbot tự quyết | Chủ nghiệp vụ, Privacy/Legal, Security, Ops/Vendor |
| Công bố thời hạn phản hồi quyền | Người viết mẫu email tùy chọn | Người phụ trách pháp lý/quyền riêng tư theo luật áp dụng |

### 24.1. Một người kiêm nhiệm nhiều vai phải làm sao?

Ở nhóm nhỏ, cùng một người có thể là support engineer và người quản trị dịch vụ. Điều quan trọng là xác định:

- Khi nào được thao tác trong **quyền thường ngày**.
- Khi nào cần **phê duyệt riêng** hoặc ý kiến chuyên môn.
- Khi nào cần người thứ hai kiểm tra hoặc log không thể tự sửa.
- Ai thay thế khi người có thẩm quyền vắng mặt.

Không thể luôn tách con người, nhưng có thể phân tách **bước quyết định, thực thi, bằng chứng và kiểm tra** theo rủi ro.

## 25. Yêu cầu từ bên ngoài, cơ quan có thẩm quyền và người đại diện

### 25.1. Không phải mọi yêu cầu đều đến từ chủ tài khoản

Support hoặc Operations có thể nhận yêu cầu cung cấp hồ sơ từ:

- Người thân hoặc người giám hộ.
- Người đại diện theo ủy quyền.
- Doanh nghiệp sử dụng dịch vụ cho nhân viên.
- Nhà cung cấp đang xử lý sự cố.
- Cơ quan nhà nước, cơ quan thực thi pháp luật hoặc đơn vị có chức năng điều tra.
- Bên tranh chấp hoặc tổ chức yêu cầu cung cấp chứng cứ.

Mỗi trường hợp đòi hỏi đánh giá **tư cách, thẩm quyền, căn cứ, phạm vi, điều kiện cung cấp và nghĩa vụ thông báo/giới hạn** theo luật và hợp đồng áp dụng. Không tự suy rằng một người biết số điện thoại hoặc quan hệ gia đình có quyền đọc toàn bộ dữ liệu.

### 25.2. Quy tắc cho Support tuyến đầu

1. Xác định đây là yêu cầu từ bên ngoài, không phải ticket hỗ trợ thông thường.
2. Không xác nhận hoặc cung cấp dữ liệu nhạy cảm trước khi xác minh thẩm quyền phù hợp.
3. Không mở tệp đính kèm đáng ngờ hoặc chuyển dữ liệu ra email bên ngoài không qua kênh phù hợp.
4. Ghi thời điểm, kênh, tổ chức yêu cầu và phạm vi đề nghị ở mức tối thiểu.
5. Chuyển đến Privacy/Legal/Security hoặc đầu mối được chỉ định.
6. Không tự hứa cung cấp, từ chối hay thông báo cho người bị yêu cầu dữ liệu khi chưa có kết luận pháp lý phù hợp.

### 25.3. Quy tắc cho Operations

Ops có thể hỗ trợ tìm nguồn, bảo toàn hồ sơ, giới hạn dữ liệu hoặc chuẩn bị gói theo phạm vi đã được quyết định. **Không tự xuất toàn bộ dữ liệu vì một email mang tên cơ quan hoặc một văn bản có con dấu chưa được xác minh**. Việc xác thực tính hợp lệ và phạm vi pháp lý phải đi theo quy trình có thẩm quyền.

### 25.4. Xử lý yêu cầu khẩn

Những tình huống có nguy cơ đe dọa an toàn có thể cần tuyến xử lý khẩn theo pháp luật và quy trình riêng, nhưng “khẩn cấp” **không phải lý do chung để bất kỳ nhân viên nào công khai dữ liệu**. Cần có kênh kiểm tra thẩm quyền, người phê duyệt, thời điểm và dấu vết phù hợp; hạn chế dữ liệu được cung cấp đúng phạm vi.

## 26. Bảng kiểm vận hành theo từng ca và theo thay đổi

### 26.1. Bảng kiểm cho Support

| Câu hỏi | Dấu hiệu đã đạt |
| --- | --- |
| Tôi có nhận diện yêu cầu quyền trong lời nói tự nhiên của khách không? | Được phân loại, có mã và tuyến xử lý |
| Tôi có biết khi nào phải xác minh danh tính/thẩm quyền không? | Dùng phương thức đúng rủi ro, không hỏi OTP/mật khẩu |
| Tôi có xem đúng phần dữ liệu cần cho ticket không? | Quyền và nội dung truy cập gắn nhiệm vụ |
| Tôi có tránh sao chép dữ liệu thừa vào ghi chú và chat không? | Dùng mã tham chiếu hoặc tóm tắt tối thiểu |
| Tôi có biết nhận diện sự cố chia sẻ sai hoặc truy cập chéo không? | Có kênh báo khẩn và đã sử dụng khi cần |
| Tôi có phân biệt xác nhận tiếp nhận với quyết định cuối không? | Nội dung gửi đúng trạng thái thực |
| Mỗi phần yêu cầu có kết quả và người phụ trách chưa? | Không đóng thiếu phần |
| Tôi có biết những gì chưa được xác minh không? | Không hứa xóa hoặc dừng mọi nơi khi thiếu bằng chứng |
| Khi từ chối một phần, đã có căn cứ được phê duyệt chưa? | Không chỉ nói “theo chính sách công ty” |
| Tôi có kiểm tra đúng người nhận trước khi gửi kết quả không? | Kênh và thẩm quyền phù hợp |
| Có mốc thời hạn, hướng dẫn và kênh khiếu nại khi cần không? | Phản hồi phù hợp luật áp dụng |
| Khách phản hồi “chưa có hiệu lực”, tôi có mở lại đúng tuyến không? | Có xử lý, không chặn người dùng |
| Tài liệu hướng dẫn tôi dùng đã là phiên bản phù hợp không? | Có owner, lần xác minh và cách báo lỗi KB |

### 26.2. Bảng kiểm cho Operations

| Câu hỏi | Bằng chứng hoặc hành động |
| --- | --- |
| Có bản đồ hệ thống và luồng xử lý dữ liệu cá nhân cập nhật không? | Data catalog, nguồn, đích, mục đích và owner |
| API/SDK/job có gửi đúng trường cần thiết không? | Contract, test payload và kiểm tra thực tế |
| Những lựa chọn của người dùng được áp dụng tới các dịch vụ phụ không? | Test trước/sau chọn/rút lại, queue/vendor |
| Có phân quyền tối thiểu theo vai trò và tenant không? | IAM, test truy cập chéo, audit |
| Có cơ chế cấp/thu hồi quyền cho nhà cung cấp và nhân viên không? | Hồ sơ cấp quyền, hạn và review |
| Có chặn xuất dữ liệu lớn ngoài thẩm quyền không? | Quyền export, theo dõi, phê duyệt khi cần |
| Log, backup, cache và tệp tạm có retention phù hợp không? | Cấu hình và kiểm thử vòng đời |
| Lệnh xóa có được đối soát trên các nguồn liên quan không? | Status từng bước, kiểm tra retry và backup |
| Có ngăn dữ liệu bị tái tạo sau xóa không? | Test restore/sync và quy tắc chống tái tạo |
| Có kiểm tra khi vendor/SDK/subprocessor thay đổi không? | Hồ sơ change control và kết quả kiểm thử |
| Có thể xác định dữ liệu đã chuyển tới bên nhận nào không? | Danh mục luồng và bằng chứng phù hợp |
| Có kênh cảnh báo và quy trình incident về dữ liệu không? | Runbook và diễn tập |
| Có phát hiện hoặc báo nội dung chưa được phê duyệt trước rollout không? | Feature flag, policy gate và owner review |
| Có giữ bằng chứng đủ để Support trả lời chính xác không? | Kết quả kỹ thuật và trạng thái đã xác minh |
| Có giảm dữ liệu ở công cụ monitoring và support không? | Cấu hình lọc trường, bảo vệ log và audit |

### 26.3. Kiểm tra trước khi gửi lời xác nhận “đã hoàn tất”

**Điều kiện cơ bản cần được xem xét:**

1. Phạm vi yêu cầu đã được quyết định theo quy trình.
2. Có kết quả thực thi cho từng nguồn và bên nhận liên quan.
3. Những lỗi/ngoại lệ/đầu việc còn mở được ghi rõ.
4. Dữ liệu ở hệ thống khác không đang tái tạo việc xử lý đã phải dừng.
5. Tài liệu trả lời chỉ khẳng định điều có bằng chứng.
6. Kênh phản hồi đã được xác minh.
7. Mốc thời gian và nghĩa vụ thông tin theo luật đã được rà soát.

**Nếu chưa đủ bằng chứng, không tự đánh dấu hoàn tất toàn bộ.** Có thể cần gửi phản hồi tiến độ hoặc thông báo khác theo nghĩa vụ, đồng thời tiếp tục xử lý phần còn lại.

### 26.4. Kiểm tra trước khi kết thúc ca trực

Một checklist ngắn giúp tránh mất trách nhiệm khi giao ca:

- Yêu cầu quyền nào gần đến hạn theo luật áp dụng?
- Sự cố hoặc phản ánh dữ liệu nào chưa được xác minh?
- Job xóa/retention nào lỗi và có dữ liệu đang tiếp tục xử lý sai không?
- Vendor nào chưa xác nhận?
- Quyền khẩn cấp nào cần thu hồi?
- Thay đổi nào có điều kiện privacy chưa hoàn tất?
- Ticket nào đã gửi phản hồi nhưng người dùng báo vẫn còn lỗi?
- Ai nhận bàn giao và thông tin nào phải được bảo vệ khi chuyển ca?

Không dùng bảng giao ca như nơi chép danh sách khách hàng và thông tin nhạy cảm. Chỉ cần mã tham chiếu, trạng thái, mức ưu tiên, deadline và link tới nguồn được phân quyền.

## 27. Những nhầm lẫn thường gặp

**“Privacy là việc của phòng pháp chế; Support không cần biết.”** Không đúng. Support phát hiện yêu cầu, giao tiếp với cá nhân và có thể là điểm đầu tiên nhận dấu hiệu sự cố.

**“Vận hành chỉ đảm bảo uptime, không liên quan quyền riêng tư.”** Sai. Quyền truy cập, job xóa, log, SDK, backup và vendor đều phụ thuộc vận hành.

**“Nhân viên có quyền xem thì được dùng dữ liệu cho mọi mục đích.”** Quyền kỹ thuật không tự tạo mục đích hợp lệ hoặc nhu cầu công việc.

**“Khách hàng muốn được hỗ trợ nên có thể yêu cầu toàn bộ giấy tờ.”** Chỉ nên xác minh và thu thông tin tương xứng, theo luật và quy trình phù hợp.

**“Đã hỏi OTP thì xác minh chắc chắn.”** Hỏi khách gửi OTP tạo rủi ro chiếm đoạt; phải dùng cơ chế xác thực đúng thiết kế.

**“Chỉ cần đóng ticket đúng SLA là đã thực hiện quyền.”** Không. Phải có kết quả đúng phạm vi, bằng chứng và phản hồi phù hợp luật.

**“Một lần chạy DELETE thành công nghĩa là mọi dữ liệu đã biến mất.”** Có thể còn queue, cache, backup, bản sao ở vendor và dữ liệu dẫn xuất.

**“Lỗi vendor không thuộc trách nhiệm của chúng ta.”** Phải xác định vai trò/hợp đồng và nghĩa vụ phối hợp; không tự chối trách nhiệm chỉ vì dữ liệu ở bên ngoài.

**“Hồ sơ đã mã hóa nên không cần kiểm soát quyền đọc.”** Người có quyền giải mã hoặc dịch vụ đang hoạt động vẫn có thể tiếp cận, sử dụng hoặc chia sẻ dữ liệu.

**“Công cụ AI luôn được phép đọc ticket vì chỉ dùng để soạn văn bản.”** Cần xem dữ liệu thực tế được gửi cho ai, mục đích, retention và điều kiện xử lý.

**“Một vấn đề chỉ là lỗi giao diện thì không phải sự cố dữ liệu.”** Hiển thị hồ sơ người khác có thể phản ánh truy cập sai quyền; phải sàng lọc và báo đúng tuyến.

**“Đã cập nhật chính sách, SDK có thể gửi dữ liệu mới ngay.”** Thông báo không tự đáp ứng điều kiện xử lý hoặc điều kiện lựa chọn trước khi kích hoạt.

**“Không có log nghĩa là chắc không ai truy cập.”** Có thể thiếu giám sát; kết luận phải thể hiện bất định.

**“Càng lưu nhiều ảnh và dữ liệu trong ticket càng dễ điều tra.”** Việc sao chép quá mức tạo thêm nguy cơ, quyền truy cập và nghĩa vụ lưu giữ.

**“Cùng tập đoàn hoặc nhà cung cấp lâu năm thì không cần đánh giá vai trò.”** Vẫn phải xác định mục đích, bên nhận, quyền truy cập và điều kiện theo hoạt động.

**“Một nhân viên có thể vừa đề xuất, tự phê duyệt, tự chạy và tự đóng mọi yêu cầu nhạy cảm.”** Những điểm rủi ro cao cần phân tách bước và kiểm soát phù hợp, kể cả khi nhóm nhỏ có người kiêm nhiệm.

**“Không tìm thấy dữ liệu trong một bảng nghĩa là không có dữ liệu.”** Cần xem hệ thống nguồn, analytics, log, backup và vendor trong phạm vi phù hợp.

**“Từ chối mọi yêu cầu là cách an toàn nhất.”** Từ chối sai xâm phạm quyền cá nhân; mục tiêu là đáp ứng phần hợp lệ, có căn cứ và bảo vệ những người khác.

**“Thông báo về sự cố là việc của Support tùy quyết định.”** Nghĩa vụ, người nhận và thời hạn cần được đánh giá theo pháp luật và quy trình chuyên trách.

**“Làm tốt privacy là chỉ cần không có sự cố an ninh.”** Xử lý đúng thiết kế nhưng quá mức, không minh bạch hoặc không thực thi lựa chọn vẫn có thể gây tổn hại.

## 28. Câu hỏi tự kiểm tra và bài tập

### 28.1. Câu hỏi hiểu vai trò

1. Vì sao một nhân viên Ops có quyền chạy lệnh xóa không tự có quyền xác định phạm vi pháp lý của việc xóa?
2. Support khác Operations ở khâu nào trong quy trình yêu cầu quyền? Hãy nêu hai trách nhiệm riêng và hai điểm phối hợp.
3. Một người dùng không nêu “quyền phản đối” mà chỉ viết “đừng dùng dữ liệu của tôi để quảng cáo”. Support cần làm gì?
4. Vì sao cần xác minh danh tính theo mức rủi ro nhưng không nên tự động đòi ảnh giấy tờ và OTP?
5. Một hồ sơ đã bị ẩn khỏi giao diện, nhưng dữ liệu vẫn có ở vendor. Có nên gửi “đã xóa mọi dữ liệu” không? Vì sao?
6. Khi một khách nhìn thấy dữ liệu của người khác, ai phải được thông báo nội bộ và Support không nên tự kết luận những gì?
7. Việc gửi bản dump production cho nhà cung cấp để gỡ lỗi cần những bước đánh giá nào trước khi thực hiện?
8. Sự khác biệt giữa **nhà cung cấp đã nhận lệnh** và **nhà cung cấp đã thực thi** là gì?
9. Nếu một người có quyền admin xem dữ liệu bạn bè, vì sao đây vẫn có thể là vấn đề privacy?
10. Một quy trình retention đã hoạt động ở nguồn chính nhưng backup còn dữ liệu. Operations phải kiểm tra điều gì trước khi khẳng định kết quả?
11. Vì sao cần phân biệt trạng thái xử lý một phần với hoàn tất toàn bộ yêu cầu?
12. Những yếu tố nào cho thấy một thay đổi kỹ thuật nhỏ có thể cần đánh giá quyền riêng tư?
13. Vì sao không thể lấy số ticket đóng nhanh làm chỉ số duy nhất cho chất lượng xử lý quyền?
14. Khi Support dùng chatbot AI, những thông tin nào tuyệt đối không nên tự ý đưa vào công cụ chưa được đánh giá?
15. Vì sao đầu mối Privacy/Legal cần tham gia đánh giá căn cứ từ chối hoặc nghĩa vụ thông báo sự cố trong trường hợp liên quan?

### 28.2. Bài tập A — Thiết kế lại quy trình xóa

**Bối cảnh giả định:** Một nền tảng học tập có database tài khoản, event store, CRM hỗ trợ, email provider, backup và kho phân tích. Khách hàng yêu cầu xóa dữ liệu và dừng tiếp thị.

**Yêu cầu:**

1. Liệt kê các bước Support phải làm ngay khi tiếp nhận.
2. Vẽ đường đi yêu cầu giữa Privacy/Legal, Ops, chủ hệ thống và vendor.
3. Xác định những nhóm dữ liệu cần đánh giá phạm vi xóa/giữ theo mục đích.
4. Liệt kê những dấu hiệu chứng minh job đồng bộ có thể tái tạo dữ liệu.
5. Xây bảng kết quả từng phần: đã thực hiện, chờ xác nhận, có ngoại lệ cần đánh giá.
6. Soạn hai đoạn phản hồi: xác nhận tiếp nhận và kết quả một phần, không hứa xóa toàn bộ khi chưa có bằng chứng.

**Tiêu chí đạt:** Phân biệt quyết định pháp lý với kỹ thuật, kiểm tra nhiều nguồn, có mốc và người phụ trách, không ghi dữ liệu cá nhân thật vào bảng bài tập.

### 28.3. Bài tập B — Phản ứng với sự cố chia sẻ sai

**Bối cảnh giả định:** Một nhân viên hỗ trợ gửi tệp khách hàng cho địa chỉ ngoài công ty. Người nhận báo đã mở tệp nhưng nói sẽ xóa.

**Yêu cầu:**

1. Nêu những thông tin tối thiểu Support cần ghi trước khi báo incident.
2. Ops/Security có thể áp dụng biện pháp khoanh vùng hoặc bảo toàn bằng chứng nào?
3. Vì sao lời cam kết “sẽ xóa” của người nhận chưa chứng minh tệp đã được thu hồi?
4. Ai quyết định nghĩa vụ thông báo đối với người liên quan và cơ quan có thẩm quyền?
5. Liệt kê hai biện pháp giảm khả năng gửi sai và hai biện pháp giảm hậu quả nếu vẫn xảy ra.
6. Viết thông điệp đầu tiên cho khách mà không tuyên bố điều chưa được điều tra.

**Tiêu chí đạt:** Không phát tán thêm dữ liệu, không phá bằng chứng, leo thang đúng tuyến, phân biệt sự kiện và hậu quả.

### 28.4. Bài tập C — RACI cho một nhóm nhỏ

**Bối cảnh giả định:** Doanh nghiệp có một kỹ sư kiêm vận hành, hai nhân viên hỗ trợ, một chủ sản phẩm, một người phụ trách an ninh kiêm quyền riêng tư và một nhà cung cấp CRM.

**Yêu cầu:**

1. Tạo RACI cho tiếp nhận quyền, đánh giá từ chối, thực thi xóa, kiểm tra kết quả, gửi phản hồi và điều tra lộ dữ liệu.
2. Chỉ rõ hai điểm cần kiểm tra độc lập dù một người kiêm nhiều vai.
3. Đề xuất cách bàn giao khi người phụ trách vắng mặt.
4. Thiết kế bằng chứng tối thiểu để không lưu nguyên bản dữ liệu nhạy cảm trong ticket.
5. Nêu trường hợp phải ngừng thao tác và chuyển đầu mối chuyên môn.

**Tiêu chí đạt:** Có người A rõ ràng trong quy trình nội bộ, có bằng chứng kiểm tra, không đánh đồng RACI với nghĩa vụ pháp lý của tổ chức.

### 28.5. Bài tập D — AI trong hệ thống hỗ trợ

**Bối cảnh giả định:** Nhóm Support muốn dùng chatbot bên ngoài để tóm tắt mọi cuộc trò chuyện và tự gửi câu trả lời cho yêu cầu xóa dữ liệu.

**Yêu cầu:**

1. Lập danh mục dữ liệu có thể vào chatbot, bên nhận và mục đích.
2. Đề xuất cách chỉ đưa mô tả lỗi đã giảm định danh khi phù hợp.
3. Xác định những câu trả lời cần người có thẩm quyền phê duyệt.
4. Xem xét nhà cung cấp dùng dữ liệu để huấn luyện hoặc lưu tiếp ở đâu.
5. Xây cổng triển khai và bộ test chống tiết lộ thông tin tài khoản người khác.

**Tiêu chí đạt:** AI hỗ trợ công việc trong phạm vi rõ, không tự kết luận luật, không mở thêm bên nhận ngoài kiểm soát.

### 28.6. Đáp án định hướng

Không có một sơ đồ tổ chức hoặc RACI duy nhất phù hợp mọi doanh nghiệp. Một bài làm tốt cần thể hiện:

- **Đúng trách nhiệm:** Support tiếp nhận, xác minh theo quy trình, giao tiếp và theo dõi; Ops thực thi và kiểm chứng; người có thẩm quyền quyết định phạm vi, ngoại lệ và nghĩa vụ.
- **Đúng dữ liệu:** Chỉ truy cập, xuất và ghi nhận dữ liệu cần thiết cho hoạt động.
- **Đúng nguồn:** Không bỏ quên API, SDK, event bus, log, cache, backup, CRM hoặc vendor có liên quan.
- **Đúng bằng chứng:** Chỉ tuyên bố những việc đã được xác nhận; ghi rõ phần chưa biết.
- **Đúng thời điểm:** Không tự đặt deadline luật định, không trì hoãn leo thang sự cố hoặc thông báo thuộc nghĩa vụ.
- **Đúng vòng đời:** Có kiểm soát khi thay đổi, chấm dứt xử lý, khôi phục và xóa dữ liệu.
- **Đúng tư duy Privacy by Design:** Giảm thu và truy cập từ đầu, thiết kế quyền/kiểm chứng trước khi có yêu cầu hoặc sự cố.

## Kết luận

**Trách nhiệm của vận hành và hỗ trợ** là làm cho cam kết bảo vệ quyền riêng tư trở thành **hành động hằng ngày có thể kiểm chứng**. Support giúp cá nhân được lắng nghe, xác minh và hướng dẫn an toàn, ghi đúng yêu cầu, chuyển đúng người, giải thích đúng kết quả và báo sớm các dấu hiệu bất thường. Operations giữ luồng dữ liệu, quyền truy cập, log, bản sao, nhà cung cấp và tác vụ thực thi trong phạm vi kiểm soát; xác minh các yêu cầu đã có hiệu lực trong hệ thống thật.

Hai nhóm không làm việc độc lập: cần phối hợp với chủ nghiệp vụ, kỹ thuật, an ninh và đầu mối quyền riêng tư/pháp lý, phân biệt rõ **ai quyết định, ai thực hiện, ai kiểm tra và ai phản hồi**. Khi yêu cầu có ngoại lệ hoặc sự cố có nghĩa vụ thông báo, người có thẩm quyền phải đánh giá theo pháp luật áp dụng; không thể lấy một mã lỗi, trạng thái ticket hoặc lệnh chạy thành công làm kết luận cuối.

Thực hành **Privacy by Design** trong vận hành nghĩa là chỉ truy cập dữ liệu cần thiết, hạn chế thu thập và chia sẻ, tôn trọng lựa chọn, bảo vệ ticket và gói xuất, theo dõi retention/xóa và nguy cơ tái tạo dữ liệu, quản lý vendor, giữ bằng chứng đúng mức và nâng cấp quy trình từ các phản ánh thực tế. Nhờ vậy, quyền của chủ thể dữ liệu được bảo vệ **xuyên suốt vòng đời dữ liệu cá nhân**, không chỉ trên trang chính sách hay trong bản thiết kế ban đầu.
