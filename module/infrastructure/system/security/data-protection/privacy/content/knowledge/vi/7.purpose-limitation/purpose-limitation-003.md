# Phân biệt mục đích chính và mục đích phụ

> **Chương:** Giới hạn mục đích  
> **Mô-đun:** SECURITY_DATA_PROTECTION_PRIVACY  
> **Trọng tâm:** Xác định mục đích chính của hoạt động xử lý dữ liệu cá nhân, phân biệt với mục đích phụ hoặc mục đích xử lý tiếp, đánh giá điều kiện sử dụng lại dữ liệu và chuyển nguyên tắc giới hạn mục đích thành quyết định sản phẩm, kỹ thuật và quản trị có thể kiểm chứng.

Một cửa hàng trực tuyến hỏi địa chỉ của khách để giao hàng. Sau đó, nhóm tiếp thị muốn dùng địa chỉ này để phân nhóm khách hàng theo khu phố và gửi quảng cáo theo vị trí. Dữ liệu không thay đổi; hệ thống có thể cũng không gặp lỗi bảo mật. Nhưng **lý do sử dụng dữ liệu đã thay đổi**: từ hoàn tất đơn hàng sang quảng cáo. Việc khách hàng cung cấp địa chỉ cho hoạt động đầu tiên không tự động cho phép mọi hoạt động thứ hai.

Đó là vấn đề của **nguyên tắc giới hạn mục đích (purpose limitation)**: xác định dữ liệu cá nhân được thu thập và xử lý vì mục đích nào, đồng thời kiểm soát mọi đề xuất dùng lại, kết hợp hoặc chia sẻ cho mục đích khác. Để vận dụng đúng, cần phân biệt **mục đích chính**, **mục đích phụ**, **hoạt động xử lý hỗ trợ mục đích chính** và **mục đích mới phát sinh sau thu thập**.

Trong mô-đun **SECURITY_DATA_PROTECTION_PRIVACY**, sự phân biệt này chi phối toàn bộ vòng đời dữ liệu: xác định mục đích trước khi thu thập, tối thiểu hóa trường dữ liệu, thông báo minh bạch, thiết kế Privacy by Design, kiểm soát chia sẻ, lưu giữ và xóa, hỗ trợ quyền của chủ thể dữ liệu cũng như đánh giá tác động quyền riêng tư.

> **Giới hạn áp dụng:** “Mục đích chính” và “mục đích phụ” trong bài là **nhãn phân tích nghiệp vụ và thiết kế** để nhận diện các cách sử dụng dữ liệu. Chúng không phải các danh mục pháp lý thống nhất trên mọi hệ thống pháp luật. Việc xử lý có được phép hay không còn tùy mục đích cụ thể, cơ sở xử lý, yêu cầu thông báo, quy định về xử lý tiếp, loại dữ liệu, quyền của cá nhân và pháp luật có hiệu lực trong bối cảnh thực tế.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích nguyên tắc **giới hạn mục đích** và phân biệt nó với **tối thiểu hóa dữ liệu**, **giới hạn lưu giữ** và **bảo mật dữ liệu**.
2. Xác định mục đích chính và mục đích phụ trong các luồng sản phẩm, nghiệp vụ và hạ tầng, không dựa riêng vào tên trường dữ liệu.
3. Phân biệt tác vụ kỹ thuật hỗ trợ mục đích đã xác định với một **mục đích xử lý độc lập**.
4. Phát hiện trường hợp **xử lý tiếp (further processing)**, tái sử dụng dữ liệu, liên kết nhiều nguồn hoặc chia sẻ sang bên nhận mới.
5. Thực hiện đánh giá sơ bộ về tính liên quan và khả năng phù hợp của mục đích mới; biết khi nào cần đánh giá pháp lý, thông báo, lựa chọn hoặc PIA/DPIA.
6. Thiết kế bản đồ mục đích – dữ liệu – hệ thống – người nhận – thời hạn lưu và các biện pháp Privacy by Design thực hiện được trong mã nguồn, quyền truy cập và quy trình phê duyệt.

## 2. Bắt đầu từ nguyên tắc giới hạn mục đích

### 2.1. Mục đích là lý do xử lý, không phải một thao tác kỹ thuật

**Mục đích xử lý** trả lời câu hỏi **“Vì sao tổ chức cần xử lý dữ liệu cá nhân này?”**. Ví dụ:

- Xác minh người đăng nhập và bảo vệ tài khoản.
- Giao đơn hàng cho đúng người nhận.
- Tạo hóa đơn cho giao dịch đã phát sinh.
- Phát hiện yêu cầu gian lận hoặc lạm dụng hệ thống.
- Đo số lần một tính năng được sử dụng để cải thiện vận hành.
- Cá nhân hóa gợi ý hoặc phân phối quảng cáo theo hành vi.

Trong khi đó, **thu thập, lưu, gửi API, đối chiếu, băm, gắn nhãn, xuất báo cáo hoặc xóa** là những **thao tác xử lý**. Cùng một thao tác có thể phục vụ nhiều mục đích khác nhau. Ví dụ, phân tích lịch sử đơn hàng để phát hiện gian lận khác với phân tích cùng lịch sử để tạo hồ sơ quảng cáo.

Không nên ghi mục đích dưới dạng “lưu trong database”, “sử dụng API”, “đưa lên cloud” hoặc “chạy AI”. Những mô tả đó nói về **phương tiện**. Cũng không nên dùng những câu quá rộng như “nâng cao chất lượng”, “phục vụ kinh doanh” hoặc “cải thiện trải nghiệm” mà không nêu kết quả và phạm vi xử lý đủ cụ thể để người liên quan hiểu.

### 2.2. Nội dung của giới hạn mục đích

Trong nhiều khung bảo vệ dữ liệu, mục đích phải được xác định rõ ràng, phù hợp và được truyền đạt theo yêu cầu trước hoặc tại thời điểm xử lý liên quan. Việc sử dụng tiếp cho mục đích khác cần được xem xét riêng theo quy định áp dụng.

Một cách vận hành nguyên tắc này gồm bốn câu hỏi:

1. **Đã xác định mục đích nào?** Có mô tả đủ cụ thể về hoạt động và kết quả mong muốn không?
2. **Dữ liệu nào thật sự cần?** Từng trường có phục vụ mục đích đó không, có lựa chọn ít xâm lấn hơn không?
3. **Người liên quan đã được thông tin như thế nào?** Mục đích và bên nhận thực tế có phù hợp với thông báo và lựa chọn liên quan không?
4. **Có dùng lại hay mở rộng không?** Khi xuất hiện mục đích mới, tổ chức có đánh giá, xác định cơ sở xử lý, kiểm soát và điều kiện phù hợp trước khi triển khai không?

**Nguyên tắc thực hành:** Dữ liệu đã tồn tại và dễ truy cập **không phải** là bằng chứng rằng mọi mục đích sử dụng tiếp đều phù hợp.

### 2.3. Phân biệt với các nguyên tắc liên quan

| Nguyên tắc | Câu hỏi chính | Ví dụ khi xử lý địa chỉ giao hàng |
| --- | --- | --- |
| **Giới hạn mục đích** | Dùng dữ liệu để làm gì; có phù hợp mục đích đã xác định không? | Dùng để giao hàng; dùng thêm để phân nhóm quảng cáo là mục đích khác cần đánh giá |
| **Tối thiểu hóa dữ liệu** | Cần thu hoặc gửi bao nhiêu dữ liệu để đạt mục đích? | Giao hàng cần địa chỉ và liên hệ phù hợp; không cần toàn bộ lịch sử tìm kiếm |
| **Minh bạch** | Người liên quan biết gì về cách xử lý và bên nhận? | Thông báo rõ về giao hàng, đối tác vận chuyển và hoạt động khác theo yêu cầu áp dụng |
| **Giới hạn lưu giữ** | Giữ dữ liệu trong bao lâu vì mục đích đó? | Có lịch giữ hồ sơ đơn, tệp xuất và log; hết mục đích phải xử lý thích hợp |
| **Bảo mật** | Ai có thể truy cập, sửa hoặc làm lộ dữ liệu? | Phân quyền theo đơn hàng, bảo vệ kết nối và tệp gửi đối tác |
| **Trách nhiệm giải trình** | Chứng minh được quyết định và việc thực hiện như thế nào? | Có bản đồ mục đích, đầu mối phê duyệt, kiểm thử và hồ sơ thay đổi |

Một hệ thống có thể mã hóa dữ liệu rất tốt nhưng vẫn vi phạm giới hạn mục đích khi tái sử dụng thông tin không phù hợp. Ngược lại, mục đích được mô tả phù hợp cũng không thay thế nghĩa vụ bảo mật và xóa dữ liệu.

## 3. Mục đích chính là gì?

**Mục đích chính (primary purpose)** trong cách phân tích của bài là kết quả nghiệp vụ **trực tiếp, cụ thể** mà dữ liệu được thu thập và sử dụng để thực hiện, thường gắn với dịch vụ, giao dịch hoặc mối quan hệ mà người liên quan tham gia.

Ví dụ:

- Người mua nhập địa chỉ để cửa hàng **giao đơn**.
- Người dùng tạo tài khoản để dịch vụ **xác thực và quản lý truy cập**.
- Ứng viên nộp hồ sơ để doanh nghiệp **đánh giá cho vị trí tuyển dụng**.
- Người bệnh cung cấp triệu chứng để cơ sở y tế **thực hiện hoạt động khám, tư vấn hoặc điều trị phù hợp**.

Đây là các ví dụ định hướng; mục đích cụ thể, vai trò bên xử lý và căn cứ pháp lý vẫn phải xác định theo trường hợp thật.

### 3.1. Tiêu chí nhận diện mục đích chính

Xem xét đồng thời:

1. **Mối quan hệ ban đầu:** Người liên quan đang sử dụng dịch vụ hoặc tham gia quy trình gì?
2. **Kết quả trực tiếp:** Nếu không xử lý nhóm dữ liệu này, nhiệm vụ đã công bố có thể thực hiện được không?
3. **Mức cần thiết:** Trường dữ liệu và mức độ chi tiết có tương xứng với nhiệm vụ đó không?
4. **Thông tin tại thời điểm thu thập:** Tổ chức đã giải thích mục đích cụ thể nào?
5. **Quyết định của bên kiểm soát:** Ai xác lập mục đích, phạm vi và cách dùng dữ liệu trong hoạt động?

Một sản phẩm có thể có **nhiều mục đích chính độc lập**, chẳng hạn dịch vụ ngân hàng xử lý thông tin cho mở tài khoản, quản lý giao dịch và thực hiện một số nghĩa vụ pháp lý. Không cần ép mọi hoạt động vào một “mục đích chính duy nhất của toàn công ty”.

### 3.2. Mục đích chính không có nghĩa là phải thực hiện mọi thao tác

Để giao hàng, cửa hàng có thể phải:

- Xác nhận đơn, tra cứu địa chỉ, tạo nhãn gửi.
- Gửi trường cần thiết cho nhà vận chuyển.
- Ghi trạng thái giao hàng và xử lý yêu cầu hỗ trợ.
- Duy trì một số hồ sơ giao dịch theo nghĩa vụ phù hợp.

Các thao tác này có thể **phục vụ trực tiếp** cho một hoặc nhiều mục đích đã xác định. Chúng không nhất thiết là một mục đích phụ độc lập chỉ vì được thực hiện bằng phần mềm khác hoặc do nhà cung cấp thực hiện.

Tuy nhiên, việc một tác vụ được gắn nhãn “hỗ trợ giao hàng” không tự cho phép gửi tất cả dữ liệu cho mọi bên nhận. Vẫn phải xem **phạm vi cần thiết**, điều kiện chia sẻ, quyền và thời hạn lưu.

## 4. Mục đích phụ là gì?

**Mục đích phụ (secondary purpose)** là cách gọi thực hành cho một mục đích khác với mục đích cốt lõi trong một hành trình hoặc bộ dữ liệu đang xét. Mục đích đó có thể được dự kiến ngay từ đầu hoặc được đề xuất sau khi dữ liệu đã được thu thập.

Ví dụ, với dữ liệu đơn hàng:

- **Mục đích chính theo hành trình mua hàng:** Xử lý đơn và giao hàng.
- **Mục đích phụ được xác định ngay từ đầu:** Phân tích hiệu quả luồng thanh toán hoặc gửi thông tin ưu đãi theo cách và điều kiện phù hợp.
- **Mục đích mới đề xuất sau này:** Dùng lịch sử mua và vị trí để huấn luyện mô hình dự đoán sở thích cho một sản phẩm khác.

Tính từ **“phụ” không có nghĩa là vô hại, không quan trọng, không có quyền lợi của cá nhân hoặc tự động được phép**. Cũng không thể suy ra mọi mục đích phụ đều tùy chọn, hay mọi mục đích chính đều bắt buộc phải dựa trên cùng một cơ sở xử lý. Nghĩa vụ pháp lý hoặc an ninh có thể phát sinh từ hoạt động liên quan nhưng phải được đánh giá theo quy định áp dụng.

### 4.1. Mục đích phụ được xác định từ đầu và mục đích mới xuất hiện sau

Hai tình huống cần phân biệt:

**A. Nhiều mục đích được lên kế hoạch từ đầu.** Khi thiết kế ứng dụng, nhóm sản phẩm biết cần xử lý giao dịch, phân tích hiệu năng và thực hiện một chương trình khách hàng thân thiết. Mỗi mục đích có thể được mô tả cụ thể, gắn với nhóm dữ liệu, điều kiện xử lý và lựa chọn riêng nếu cần.

**B. Xử lý tiếp cho mục đích mới.** Sau một năm hoạt động, một nhóm muốn dùng dữ liệu đã thu để phân tích hành vi trên dịch vụ khác, chia sẻ với đối tác mới hoặc huấn luyện mô hình. Đây là tín hiệu cần **đánh giá thay đổi mục đích**, kể cả khi không thu thêm dữ liệu từ người dùng.

Đặt nhãn “mục đích phụ” cho cả hai tình huống mà không phân biệt thời điểm sẽ làm mất thông tin quan trọng: **người liên quan biết gì tại thời điểm thu thập và mục đích mới đã được kiểm tra trước khi dùng lại chưa**.

### 4.2. Tác vụ hỗ trợ khác với mục đích độc lập

Hãy xét bốn hoạt động sau khi khách đặt hàng:

| Hoạt động | Vai trò trong bối cảnh đơn hàng | Lý do |
| --- | --- | --- |
| Chuyển địa chỉ tối thiểu cho đối tác vận chuyển | Thường phục vụ trực tiếp mục đích giao hàng | Cần để hoàn tất dịch vụ đã xác định, nhưng vẫn phải kiểm tra bên nhận và dữ liệu |
| Lưu nhật ký lỗi để duy trì, bảo vệ hệ thống | Có thể là một mục đích vận hành hoặc an ninh riêng, có liên hệ với dịch vụ chính | Phải xác định mục đích và căn cứ phù hợp, giới hạn nội dung log và hạn lưu |
| Thống kê tổng số đơn theo ngày, không giữ định danh cá nhân | Hoạt động đo lường hỗ trợ vận hành; đánh giá mức dữ liệu còn liên quan tới cá nhân | Có thể giảm dữ liệu cá nhân qua tổng hợp nếu đáp ứng nhu cầu |
| Chia sẻ lịch sử mua để một đối tác quảng cáo xây hồ sơ khách hàng | Mục đích tiếp thị độc lập hoặc mục đích mới | Không phải điều kiện kỹ thuật cần cho giao hàng; cần đánh giá riêng |

Không có tiêu chí duy nhất như “chạy nền”, “trong nội bộ” hay “không thu tiền” để phân biệt mục đích. Cần xác định **kết quả thực sự mà hoạt động hướng đến**.

## 5. So sánh mục đích chính và mục đích phụ qua các chiều

| Chiều phân tích | Mục đích chính trong một hành trình | Mục đích phụ hoặc xử lý tiếp |
| --- | --- | --- |
| **Nguồn hình thành** | Gắn với dịch vụ/giao dịch/mối quan hệ được xác định | Hoạt động khác được hoạch định từ đầu hoặc đề xuất sau |
| **Kết quả mong muốn** | Hoàn thành công việc trực tiếp, cụ thể | Đo lường, cải thiện, tiếp thị, nghiên cứu, phân loại hoặc mục tiêu khác |
| **Tính cần thiết** | Đánh giá từng trường theo nhiệm vụ trực tiếp | Phải chứng minh mức cần thiết riêng, không mượn sự cần thiết của mục đích chính |
| **Kỳ vọng của cá nhân** | Thường liên quan rõ hơn tới hành động họ đang thực hiện | Có thể ít hiển nhiên hơn; cần kiểm tra thông tin đã cung cấp và bối cảnh |
| **Minh bạch** | Phải thông tin theo nghĩa vụ áp dụng | Cần xem thông tin/lựa chọn đã bao quát đúng mục đích khác chưa |
| **Cơ sở xử lý** | Xác định theo hoạt động và pháp luật liên quan | Không tự kế thừa cơ sở đã xác định cho mục đích khác |
| **Dữ liệu sử dụng** | Những trường phục vụ nhiệm vụ chính | Có thể cần tập dữ liệu hẹp hơn, dữ liệu tổng hợp hoặc luồng tách riêng |
| **Bên nhận** | Những bên cần để hoàn tất nhiệm vụ | Có thể có bên nhận mới; phải đánh giá vai trò và điều kiện chia sẻ |
| **Thời hạn lưu** | Phù hợp với nhiệm vụ và nghĩa vụ liên quan | Không tự được kéo dài theo hạn lưu của mục đích chính |
| **Quyền của cá nhân** | Có quy trình hỗ trợ theo quy định | Phải phản ánh các quyền, lựa chọn và ngoại lệ áp dụng cho mục đích tương ứng |

**Không dùng bảng này như bảng phân loại pháp lý tự động.** Ví dụ, một chương trình chống gian lận có thể là hoạt động cần thiết để bảo vệ dịch vụ hoặc thực hiện nghĩa vụ nhất định, mặc dù người dùng không gọi đó là chức năng chính. Việc xử lý vẫn phải được xác định mục đích, đánh giá cơ sở, phạm vi và thời hạn phù hợp.

## 6. Đánh giá sử dụng tiếp dữ liệu cho mục đích khác

Khi một nhóm muốn dùng lại dữ liệu đã thu, người chịu trách nhiệm cần xác định việc đó có nằm trong mục đích đã mô tả hay là **xử lý tiếp**. Nếu là xử lý tiếp, cần xem yêu cầu pháp luật có cho phép dựa vào tính tương thích với mục đích ban đầu, có cần cơ sở xử lý khác, thông tin bổ sung hoặc điều kiện riêng không.

Không áp dụng một phép kiểm tra đơn lẻ cho mọi quốc gia. Tuy nhiên, mô hình câu hỏi dưới đây giúp chuẩn bị hồ sơ và phát hiện tình huống cần rà soát chuyên môn.

### 6.1. Các yếu tố nên xem xét

1. **Mối liên hệ giữa hai mục đích:** Mục đích mới có gần với nhiệm vụ ban đầu không, hay chuyển sang một hoạt động hoàn toàn khác?
2. **Bối cảnh thu thập:** Người liên quan đang thực hiện việc gì; họ được thông báo điều gì; có mối quan hệ quyền lực không cân bằng hay kỳ vọng rõ ràng nào không?
3. **Tính chất dữ liệu:** Có định danh trực tiếp, vị trí chi tiết, lịch sử nhạy cảm, dữ liệu trẻ em hoặc dữ liệu suy luận không?
4. **Hệ quả đối với cá nhân:** Có thể dẫn đến theo dõi, phân loại, quyết định bất lợi, mất kiểm soát thông tin, tiếp thị ngoài kỳ vọng hoặc rủi ro bảo mật không?
5. **Biện pháp bảo vệ:** Có thể thay dữ liệu định danh bằng số liệu tổng hợp, tách mục đích, hạn chế quyền, giảm thời hạn, giả danh kèm kiểm soát ánh xạ hay không?
6. **Điều kiện xử lý riêng:** Pháp luật, quy định ngành, hợp đồng và thông tin đã công bố yêu cầu gì; ai có thẩm quyền kết luận và phê duyệt?

Điểm 1–5 là **khung đánh giá rủi ro và sự tương thích**, không tự chứng minh hoạt động hợp pháp. Điểm 6 phải được xử lý theo quy định áp dụng; trong một số trường hợp, chỉ cần kết luận “mục đích tương thích” là chưa đủ hoặc không phải phép thử pháp lý phù hợp.

### 6.2. Ma trận tham khảo

| Đề xuất xử lý dữ liệu từ đơn hàng | Dấu hiệu liên quan mục đích | Hướng xem xét |
| --- | --- | --- |
| Tra cứu trạng thái để trả lời khách về đơn vừa đặt | Liên quan trực tiếp đến thực hiện và hỗ trợ đơn | Kiểm tra phạm vi dữ liệu, quyền truy cập, thông báo và hạn lưu của quy trình |
| Tổng hợp số đơn theo ngày để bố trí nhân sự kho | Có liên hệ nghiệp vụ; có thể không cần định danh | Ưu tiên số đếm tổng hợp, tránh sao chép hồ sơ cá nhân nếu không cần |
| Dùng lịch sử mua để đề xuất sản phẩm trong cùng ứng dụng | Mục đích cá nhân hóa khác với giao đơn | Đánh giá cụ thể cách lập hồ sơ, minh bạch, cơ sở, lựa chọn, tác động và hạn lưu |
| Chia sẻ danh sách email với nhà quảng cáo khác | Bên nhận và mục đích tiếp thị khác | Đánh giá riêng điều kiện chia sẻ, cơ sở xử lý và thông tin/lựa chọn liên quan |
| Huấn luyện mô hình dùng chung từ nội dung trao đổi hỗ trợ khách hàng | Mục đích tạo mô hình mới; dữ liệu có thể chứa thông tin nhạy cảm | Đánh giá nguồn dữ liệu, khả năng giảm/loại định danh, quyền và PIA/DPIA khi cần |
| Truy cập hồ sơ để điều tra gian lận có tín hiệu cụ thể | Có thể phục vụ an ninh và bảo vệ giao dịch | Xác định mục đích, phạm vi cần thiết, quyền, bằng chứng và nghĩa vụ áp dụng; không đồng nhất với tiếp thị |

**Một kết luận có điều kiện** hữu ích hơn một nhãn “được/không được” chung chung: ghi rõ mục đích đề xuất, dữ liệu và người nhận, biện pháp phải hoàn thành, đầu mối phê duyệt và những câu hỏi chưa đủ bằng chứng.

### 6.3. Quy trình quyết định

~~~mermaid
flowchart TD
    A[Đề xuất sử dụng dữ liệu cá nhân] --> B[Xác định mục đích đã ghi nhận của dữ liệu]
    B --> C{Đề xuất nằm trong mục đích đã xác định?}
    C -- Có --> D[Kiểm tra tính cần thiết, quyền, thông báo và hạn lưu]
    C -- Không hoặc chưa rõ --> E[Ghi nhận mục đích xử lý tiếp]
    E --> F[Đánh giá liên hệ, bối cảnh, loại dữ liệu và tác động]
    F --> G[Đánh giá điều kiện pháp lý, minh bạch và lựa chọn]
    G --> H{Có thể đáp ứng các điều kiện áp dụng?}
    H -- Không --> X[Dừng hoặc thiết kế lại cách xử lý]
    H -- Có --> I[Giảm dữ liệu, giới hạn bên nhận và thời hạn]
    D --> J[Phê duyệt và kiểm thử kiểm soát]
    I --> J
    J --> K[Cập nhật bản đồ mục đích và giám sát sau triển khai]
~~~

Nếu có tín hiệu xử lý dữ liệu rủi ro cao, cần thực hiện đánh giá tác động hoặc rà soát chuyên môn theo quy định trước khi quyết định triển khai. Mô hình trên là công cụ thiết kế, **không thay thế cơ sở xử lý hoặc thủ tục pháp lý bắt buộc**.

## 7. Ví dụ xuyên suốt: ứng dụng thương mại điện tử

Giả sử ứng dụng thu tên người nhận, số điện thoại, địa chỉ, email, danh sách hàng mua, thời điểm giao dịch và sự kiện xem sản phẩm. Nếu tổ chức mô tả chung là “dữ liệu khách hàng phục vụ kinh doanh”, gần như mọi hoạt động đều có thể bị biện minh bằng một cụm từ mơ hồ.

### 7.1. Lập bản đồ mục đích và dữ liệu

| Mục đích | Loại mục đích trong ví dụ | Dữ liệu có thể cần | Không nên mặc định cần |
| --- | --- | --- | --- |
| Xác thực và duy trì tài khoản | Mục đích trực tiếp của tài khoản | Định danh đăng nhập, thông tin xác thực và trạng thái phiên phù hợp | Lịch sử chi tiết vị trí |
| Xử lý thanh toán và đơn hàng | Mục đích trực tiếp của giao dịch | Mã đơn, mặt hàng, số tiền, thông tin xử lý giao dịch cần thiết | Toàn bộ lịch sử xem sản phẩm |
| Giao hàng | Mục đích trực tiếp của giao đơn | Tên người nhận, liên hệ, địa chỉ, mã tham chiếu đơn | Điểm thưởng, ngày sinh, lượt tìm kiếm |
| Hỗ trợ khách về một đơn | Hoạt động trực tiếp liên quan đến giao dịch/hỗ trợ | Mã đơn, trạng thái và thông tin cần giải quyết yêu cầu | Toàn bộ hồ sơ hành vi lâu dài |
| Đo tỉ lệ hoàn tất thanh toán theo ngày | Mục đích đo lường vận hành | Có thể chỉ cần số lượng theo ngày và trạng thái | Email, số điện thoại, vị trí chính xác |
| Cá nhân hóa đề xuất | Mục đích phụ độc lập trong hành trình mua | Một số tín hiệu sở thích được xác định và kiểm soát | Tự động nối mọi nguồn dữ liệu không liên quan |
| Quảng cáo theo khu vực | Mục đích quảng cáo khác với giao hàng | Đánh giá xem có thể dùng khu vực rộng và lựa chọn phù hợp không | Mặc định dùng địa chỉ giao hàng chính xác |
| Phát hiện gian lận | Mục đích bảo vệ giao dịch/hệ thống cần đánh giá riêng | Tín hiệu đủ cho đánh giá rủi ro trong phạm vi phù hợp | Giữ vô thời hạn mọi thao tác của mọi người |

Danh sách dữ liệu là **gợi ý phân tích nhu cầu**, không tuyên bố những trường đó luôn được phép thu thập hoặc một cơ sở pháp lý cụ thể luôn áp dụng.

### 7.2. Một bộ dữ liệu, nhiều mục đích và người nhận

~~~mermaid
flowchart TD
    A[Khách hàng đặt hàng] --> B[Thông tin đơn hàng]
    B --> C[Xử lý giao dịch]
    B --> D[Giao hàng]
    B --> E[Hỗ trợ khách hàng]
    B -. Đề xuất sử dụng lại .-> F[Cá nhân hóa]
    B -. Đề xuất sử dụng lại .-> G[Quảng cáo]
    C --> H[Nhà cung cấp thanh toán nếu cần]
    D --> I[Đối tác vận chuyển]
    F --> J[Đánh giá mục đích và giới hạn dữ liệu]
    G --> J
    J --> K{Đáp ứng điều kiện xử lý liên quan?}
    K -- Có --> L[Thiết kế luồng và kiểm soát riêng]
    K -- Không --> M[Không triển khai luồng sử dụng lại]
~~~

Mũi tên nét đứt là **đề xuất**, không phải dữ liệu đã hoặc được phép gửi. Bản đồ dữ liệu phải phân biệt luồng thực tế, luồng dự kiến và luồng chưa được phê duyệt; mọi bên nhận mới cần được đánh giá theo hoạt động cụ thể.

### 7.3. Không để mục đích phụ nuốt mục đích chính

Người dùng không nên phải cung cấp nhiều dữ liệu hơn để thực hiện một tính năng cơ bản chỉ vì nhóm tiếp thị muốn thu thập chúng cho một mục đích khác, trừ khi có điều kiện và căn cứ phù hợp trong bối cảnh cụ thể.

Ví dụ: một ứng dụng cho phép tìm điểm giao hàng gần đó có thể hỗ trợ nhập khu vực thủ công. Việc yêu cầu quyền vị trí chính xác liên tục để phục vụ chiến dịch tiếp thị cần đánh giá khác với việc dùng khu vực gần đúng một lần để hiển thị điểm giao phù hợp.

Khi mục đích phụ yêu cầu dữ liệu bổ sung, nên thiết kế **luồng thông tin và lựa chọn riêng** nếu pháp luật và bối cảnh đòi hỏi, thay vì giấu trong bước thực hiện giao dịch.

## 8. Mục đích xử lý thay đổi theo thời gian

### 8.1. Ba dạng thay đổi cần chú ý

**Mở rộng mục đích:** Chuyển từ “thống kê lượt truy cập” sang “xây hồ sơ cá nhân để quảng cáo”; từ “hỗ trợ khách” sang “huấn luyện mô hình ngôn ngữ bằng hội thoại”.

**Mở rộng phạm vi dữ liệu:** Mục đích có tên không đổi nhưng thêm vị trí chính xác, ngày sinh, đặc điểm nhạy cảm hoặc dữ liệu từ hệ thống khác. Mục đích và mức cần thiết phải được đánh giá lại.

**Mở rộng người nhận:** Dữ liệu tiếp tục phục vụ kết quả ban đầu nhưng được gửi sang nhà cung cấp mới, công ty liên kết hoặc nhiều SDK. Cần đánh giá lại vai trò, điều kiện chia sẻ, minh bạch và kiểm soát phù hợp.

Thay đổi chỉ một dòng cấu hình SDK hoặc thêm một trường vào sự kiện dùng chung có thể khiến dữ liệu đi đến nhiều hệ thống. Vì vậy, **quản lý thay đổi kỹ thuật** phải gắn với **xem xét mục đích**.

### 8.2. Các trường hợp thường bị đánh giá sai

- **“Dữ liệu chỉ dùng nội bộ.”** Bộ phận nội bộ có thể đưa ra mục đích mới và người xem mới; xử lý trong cùng pháp nhân không tự làm hoạt động phù hợp.
- **“Dữ liệu đã được giả danh.”** Mã ổn định hoặc bảng ánh xạ vẫn có thể liên kết lại cá nhân; mục đích và quyền truy cập vẫn cần kiểm soát.
- **“Đối tác chỉ nhận qua API.”** Giao thức không giải thích bên nhận sử dụng dữ liệu cho mục đích gì hoặc giữ bao lâu.
- **“Làm nghiên cứu nên tự động được phép.”** Một số khung pháp luật có quy tắc đặc thù cho mục đích nghiên cứu hoặc thống kê, nhưng phạm vi và biện pháp bảo vệ phải được xác định theo luật áp dụng; không được dùng nhãn nghiên cứu để hợp thức hóa mọi tái sử dụng.
- **“Người dùng đã đồng ý dùng dịch vụ.”** Đồng ý điều khoản dịch vụ không tự tương đương sự đồng ý hợp lệ cho mọi mục đích xử lý dữ liệu.
- **“Chỉ là cải thiện sản phẩm.”** Cần phân biệt đo hiệu năng tổng hợp với theo dõi hành vi từng người hoặc huấn luyện mô hình trên nội dung nhạy cảm.

### 8.3. Quy trình yêu cầu thay đổi mục đích

1. Chủ nghiệp vụ mô tả **mục đích mới và kết quả mong muốn**.
2. Chủ dữ liệu/đầu mối quyền riêng tư xác định **dữ liệu, nguồn, nhóm chủ thể, phép liên kết và bên nhận**.
3. Nhóm liên quan xem xét **tính cần thiết, khả năng dùng dữ liệu ít hơn, căn cứ và điều kiện xử lý, thông báo và quyền**.
4. Xác định **rủi ro đối với cá nhân** và yêu cầu đánh giá tác động khi phù hợp.
5. Xây dựng **cơ chế tách luồng, phân quyền, retention, xóa, kiểm thử và giám sát**.
6. Chỉ triển khai sau khi hoàn thành **quy trình phê duyệt áp dụng**; lưu bằng chứng kết luận và cập nhật bản đồ dữ liệu.

Nếu chưa đủ dữ kiện về nguồn hoặc mục đích đã công bố, ghi trạng thái **chưa xác minh**; không giả định có thể tái sử dụng dữ liệu cho tới khi các vấn đề cần thiết được giải quyết.

## 9. Minh bạch, lựa chọn và cơ sở xử lý theo từng mục đích

**Mục đích chính/phụ không quyết định sẵn cơ sở xử lý.** Mỗi hoạt động phải được đánh giá theo pháp luật áp dụng. Ví dụ, một số hoạt động cần cho giao dịch, một số gắn với nghĩa vụ pháp lý, một số có thể phụ thuộc vào sự đồng ý hoặc căn cứ khác; điều kiện và quyền tương ứng không giống nhau ở mọi nơi.

### 9.1. Minh bạch cần đủ cụ thể

Thay vì chỉ ghi:

> “Chúng tôi dùng dữ liệu để cung cấp dịch vụ và cải thiện trải nghiệm.”

Tùy hành trình và quy định, một cách trình bày hữu ích hơn là phân biệt:

- Thông tin cần để **xác nhận và giao đơn**.
- Thông tin dùng để **hỗ trợ khách hàng và bảo vệ giao dịch**.
- Sự kiện dùng để **đo mức ổn định và hiệu quả của tính năng**.
- Dữ liệu dùng để **cá nhân hóa gợi ý hoặc quảng cáo**, nếu có và theo điều kiện thích hợp.
- Các **nhóm bên nhận và thời hạn lưu**, cùng kênh để cá nhân sử dụng quyền theo luật áp dụng.

Không nên công bố những mục đích chưa có thật chỉ để “dự phòng mọi khả năng”. Mục đích mới cần được đánh giá và cập nhật khi thực sự được đề xuất.

### 9.2. Thiết kế lựa chọn đúng phạm vi

Khi một hoạt động cần sự đồng ý hoặc một lựa chọn cụ thể, hệ thống phải gắn lựa chọn với **đúng mục đích, phạm vi và luồng dữ liệu**. Một nút bật tắt quảng cáo không nên tự động vô hiệu hóa cả thông báo xác nhận đơn nếu hai hoạt động có điều kiện xử lý khác nhau.

Tương tự, việc rút lại sự đồng ý trong trường hợp áp dụng phải ảnh hưởng đến các pipeline, SDK, job chạy nền, đối tác và các bản sao liên quan theo nghĩa vụ tương ứng. Chỉ thay đổi trạng thái trên giao diện mà không làm ngừng luồng xử lý là chưa đủ.

### 9.3. Tránh thiết kế gây hiểu nhầm

Không gộp nhiều mục đích khác biệt vào một mô tả khiến người dùng không biết đang lựa chọn điều gì. Không làm lựa chọn từ chối khó hiểu hoặc không có tác dụng kỹ thuật trong những trường hợp quyền lựa chọn được yêu cầu. Việc chọn thiết kế và cơ chế thông báo cần dựa trên luật, đặc điểm dịch vụ và nhóm người sử dụng.

## 10. Giới hạn mục đích trong toàn bộ vòng đời dữ liệu

| Giai đoạn | Cách thực thi giới hạn mục đích | Bằng chứng cần có |
| --- | --- | --- |
| **Xác định nhu cầu** | Mô tả kết quả nghiệp vụ, phân biệt mục đích chính và các mục đích độc lập | Danh mục mục đích với owner và điều kiện xử lý |
| **Thiết kế thu thập** | Gắn từng trường với mục đích, xem có lựa chọn ít xâm lấn hơn không | Bảng ánh xạ trường – mục đích, kết quả review |
| **Thông báo** | Giải thích mục đích và các hoạt động liên quan theo quy định | Nội dung thông báo, hành trình giao diện, bản ghi thay đổi |
| **Truyền và tiếp nhận** | Chỉ chuyển trường cần thiết cho bên nhận được phép | Data contract, allowlist, phân quyền API và kiểm thử payload |
| **Lưu và truy cập** | Giới hạn quyền đọc và khả năng liên kết theo nhiệm vụ/mục đích | Ma trận quyền, phân vùng dữ liệu, audit |
| **Phân tích và suy luận** | Xem xét mục đích của mô hình, dữ liệu đầu vào và kết quả suy luận | Mô tả model/data lineage, đánh giá rủi ro và quyền |
| **Chia sẻ** | Mục đích, vai trò và phạm vi của từng bên nhận phải được làm rõ | Bản đồ luồng, điều khoản, danh sách nhà cung cấp |
| **Lưu giữ** | Mỗi mục đích có thời hạn hoặc tiêu chí lưu phù hợp | Retention schedule theo loại dữ liệu và mục đích |
| **Xóa và kết thúc** | Khi hết mục đích hoặc có yêu cầu hợp lệ, kiểm tra mọi bản sao | Quy trình xóa, xử lý backup/queue/log và xác nhận |
| **Thay đổi** | Đánh giá đề xuất mục đích mới trước khi triển khai | Phiếu thay đổi, PIA/DPIA nếu cần, phê duyệt |

### 10.1. Mục đích khác nhau có thể có thời hạn lưu khác nhau

Một giao dịch có thể cần giữ một số chứng từ theo nghĩa vụ cụ thể, trong khi log kỹ thuật phục vụ điều tra có thời hạn riêng và sự kiện dùng để đo hiệu năng chỉ cần tồn tại ngắn hoặc ở dạng tổng hợp. Không kéo dài toàn bộ dữ liệu hành vi vì một phần hồ sơ giao dịch phải lưu lâu hơn.

Ví dụ: khi mục đích gửi gợi ý đã kết thúc hoặc người dùng thực hiện một quyền liên quan, cần đánh giá dữ liệu của mục đích đó và những bản sao, kết quả suy luận, bên nhận. Các hồ sơ khác có nghĩa vụ lưu giữ độc lập phải được xét theo điều kiện và ngoại lệ áp dụng; không tự xóa mọi thông tin làm mất hồ sơ bắt buộc.

### 10.2. Quyền của chủ thể dữ liệu theo mục đích

Tùy pháp luật, cá nhân có thể có quyền được thông tin, truy cập, chỉnh sửa, xóa, hạn chế hoặc phản đối xử lý, rút lại sự đồng ý trong trường hợp phù hợp và các quyền khác. Hệ thống cần có khả năng:

1. Tra cứu cá nhân gắn với **những mục đích xử lý nào**.
2. Xác định **bên nhận và bản sao** liên quan tới từng mục đích.
3. Phân biệt những hoạt động cần ngừng hoặc xóa với những hoạt động được tiếp tục theo nghĩa vụ/điều kiện áp dụng.
4. Thực thi thay đổi trên pipeline, hệ thống phân tích, nhà cung cấp và job đồng bộ.
5. Ghi nhận bằng chứng thực hiện với mức dữ liệu tối thiểu cần thiết.

Nếu chỉ lưu một cờ chung kiểu “cho phép sử dụng dữ liệu” mà không biết nó điều khiển luồng nào, rất khó chứng minh lựa chọn của người dùng có được thực thi đúng phạm vi.

## 11. Privacy by Design: biến mục đích thành kiểm soát kỹ thuật

### 11.1. Data contract theo mục đích

Một cách triển khai là xác định loại sự kiện, các trường được phép, hệ thống nhận và hạn lưu **theo mục đích**, thay vì tạo sự kiện “user profile” chứa mọi trường gửi tới nhiều bên.

Ví dụ mô tả luồng dữ liệu minh họa:

~~~yaml
flow_id: "order-to-shipping"
purpose_id: "order_delivery"
purpose_description: "Thực hiện giao đơn đã được đặt"
purpose_role: "primary_for_checkout_journey"
source: "order-service"
destination: "approved-shipping-provider"
allowed_fields:
  - "orderReference"
  - "recipientName"
  - "recipientPhone"
  - "deliveryAddress"
excluded_fields:
  - "birthDate"
  - "loyaltyScore"
  - "browsingHistory"
recipient_role: "Cần đánh giá theo hoạt động và hợp đồng thực tế"
retention: "Theo lịch lưu đã được phê duyệt cho từng bên"
review_triggers:
  - "Thêm trường"
  - "Đổi mục đích"
  - "Đổi đối tác hoặc nơi xử lý"
  - "Thay thời hạn lưu"
~~~

Đây là dữ liệu minh họa cho việc quản trị luồng, **không phải schema pháp lý hoặc cấu hình tự động bảo đảm tuân thủ**. Kiểm soát chỉ có hiệu lực khi hệ thống kỹ thuật thực thi đúng danh sách trường, quyền và cơ chế quản lý thay đổi.

### 11.2. Tách sự kiện đo lường khỏi dữ liệu nghiệp vụ

Giả sử nhóm kỹ thuật cần đo số lượt thanh toán hoàn tất mỗi ngày. Payload dùng để ghi chỉ số có thể chỉ chứa loại sự kiện, ngày báo cáo và nền tảng:

~~~ts
type CheckoutEventName = "checkout_completed" | "checkout_failed";
type Platform = "web" | "mobile";

type DailyCheckoutMetric = {
  eventName: CheckoutEventName;
  reportDay: string; // YYYY-MM-DD theo quy ước báo cáo
  platform: Platform;
};

function toDailyMetric(
  eventName: CheckoutEventName,
  reportDay: string,
  platform: Platform
): DailyCheckoutMetric {
  return { eventName, reportDay, platform };
}

// Tập số liệu này không cần email, địa chỉ giao hàng,
// user ID, session token hay toàn bộ lịch sử mua hàng.
// Kiểm tra cả metadata tự động của SDK, gateway và log.
~~~

Đây là ví dụ **tối thiểu hóa dữ liệu trong payload**. Hệ thống tiếp nhận vẫn có thể thấy IP, timestamp chi tiết, header hoặc ID tự gắn; nếu chỉ cần số đếm, có thể tổng hợp ở phía máy chủ và lưu kết quả tổng theo ngày. Việc không có User ID trong cấu trúc TypeScript chưa chứng minh toàn bộ pipeline đã không xử lý dữ liệu cá nhân.

### 11.3. Phân quyền theo mục đích và bối cảnh

Thay vì mọi đội đều có quyền truy vấn kho hồ sơ đầy đủ, có thể:

- Tách bảng nghiệp vụ và bảng phân tích; phân quyền theo vai trò và hoạt động.
- Chỉ xuất một **view chứa trường cần thiết** cho từng nhóm công việc.
- Giới hạn khả năng nối định danh trực tiếp với dữ liệu hành vi.
- Kiểm soát service account, quyền subscribe sự kiện và phạm vi SDK.
- Đặt hạn lưu và quy trình xóa cho từng tập dữ liệu hoặc luồng dùng cho mục đích khác nhau.
- Ghi audit những hành động quan trọng trong phạm vi cần thiết và bảo vệ chính audit log.

Một dashboard chỉ hiển thị trường tổng hợp nhưng nền tảng đã gửi toàn bộ hồ sơ thô tới nhà cung cấp vẫn có thể tạo rủi ro. Kiểm soát phải bao trùm **dữ liệu thực sự di chuyển và được lưu**, không chỉ giao diện người dùng thấy.

### 11.4. Cổng đánh giá trước khi dùng lại dữ liệu

Đề xuất mục đích mới nên có điểm kiểm soát trong quy trình thay đổi sản phẩm hoặc hệ thống. Các trường thông tin tối thiểu gồm:

| Trường | Nội dung |
| --- | --- |
| Mục đích hiện tại | Mô tả đã được xác định, mã mục đích và bản thông báo liên quan |
| Mục đích đề xuất | Kết quả mới, nhóm người bị ảnh hưởng và quyết định có thay đổi |
| Dữ liệu và nguồn | Trường được dùng, định danh, thông tin suy luận và nguồn gốc |
| Phép liên kết/biến đổi | Có nối nguồn khác, tạo hồ sơ hoặc dự đoán không? |
| Vai trò và bên nhận | Controller, processor, đối tác và bên tiếp tục xử lý |
| Điều kiện xử lý | Căn cứ, minh bạch, lựa chọn và giới hạn theo quy định |
| Phương án ít xâm lấn | Tổng hợp, giảm độ chi tiết, xử lý cục bộ, hạn lưu ngắn |
| Rủi ro và bảo vệ | Rủi ro đối với cá nhân, kiểm soát, PIA/DPIA khi cần |
| Phê duyệt và xác minh | Người chịu trách nhiệm, quyết định, kiểm thử và mốc rà soát |

Khi đã phê duyệt, cập nhật bản đồ dữ liệu để mọi bên biết **mục đích mới có hiệu lực ở đâu và từ khi nào**.

## 12. Vai trò các bên và việc chia sẻ cho mục đích phụ

Controller thường là bên quyết định mục đích và phương tiện thiết yếu của hoạt động xử lý; processor thường xử lý thay mặt theo chỉ dẫn trong phạm vi xác định. Một tổ chức có thể mang vai trò khác nhau trong các hoạt động khác nhau, tùy pháp luật và hành vi thực tế.

Vì vậy, khi dữ liệu đi sang bên thứ ba, cần hỏi:

- Bên nhận chỉ thực hiện công việc theo chỉ dẫn cho mục đích đã xác định hay **tự dùng dữ liệu cho mục đích độc lập**?
- Có dữ liệu nào được dùng để cải thiện sản phẩm riêng, đào tạo mô hình hoặc xây hồ sơ nhiều khách hàng không?
- Hợp đồng, thông báo và cơ sở xử lý có bao quát đúng hoạt động thực tế không?
- Có nhà thầu phụ hoặc tuyến chuyển tiếp khác, và các bên này được quyền làm gì?
- Có thể thực hiện quyền của cá nhân và xóa dữ liệu ở bên nhận khi cần không?

Ví dụ một nền tảng hỗ trợ khách hàng nhận nội dung hội thoại để nhân viên trả lời yêu cầu. Nếu nhà cung cấp muốn dùng toàn bộ nội dung để huấn luyện sản phẩm AI dùng cho nhiều khách hàng, đó là **đề xuất sử dụng thêm với mục đích cần đánh giá riêng**. Từ “cải thiện dịch vụ” trong một hợp đồng chung không tự giải quyết sự khác biệt về nguồn dữ liệu, vai trò, thông tin minh bạch và điều kiện xử lý.

Khi mục đích mới xuất hiện ở bên nhận, tổ chức gửi dữ liệu cần phối hợp người phụ trách để xác định quyền chia sẻ và việc xử lý thực tế; không chỉ dựa vào nhãn “processor” trong hợp đồng.

## 13. Khi nào cần đánh giá tác động quyền riêng tư?

**Privacy Impact Assessment (PIA)** hoặc **Data Protection Impact Assessment (DPIA)**, trong các khung pháp luật tương ứng, giúp đánh giá tính cần thiết, tính tương xứng, khả năng gây hại và biện pháp bảo vệ khi thiết kế hoặc thay đổi một hoạt động xử lý.

Các tín hiệu đáng cân nhắc đánh giá sâu gồm:

1. Chuyển từ xử lý giao dịch sang **theo dõi hành vi lâu dài** hoặc theo dõi giữa nhiều dịch vụ.
2. Dùng dữ liệu vị trí, sức khỏe, tài chính, sinh trắc hoặc các thông tin nhạy cảm để **lập hồ sơ mới**.
3. Kết hợp dữ liệu từ nhiều nguồn có nguồn gốc và kỳ vọng sử dụng khác nhau.
4. Tạo suy luận về đặc điểm cá nhân hoặc hỗ trợ quyết định tự động có tác động đáng kể.
5. Chuyển dữ liệu sang nhiều nhà cung cấp hoặc khu vực tài phán, với những mục đích và vai trò khác nhau.
6. Xử lý dữ liệu của trẻ em hoặc nhóm dễ bị tổn thương trong bối cảnh rủi ro đáng kể.

Một hồ sơ đánh giá cần mô tả ít nhất: mục đích gốc, mục đích mới, loại dữ liệu, luồng xử lý, người liên quan, vai trò các bên, mức cần thiết, lựa chọn ít xâm lấn hơn, rủi ro, biện pháp giảm thiểu, rủi ro còn lại và người quyết định. Điều kiện **bắt buộc** thực hiện PIA/DPIA và thủ tục tương ứng tùy luật áp dụng; không có một danh sách kích hoạt tự động chung cho mọi tổ chức.

## 14. Tình huống thực hành

### Tình huống A — Địa chỉ giao hàng được đề xuất dùng cho quảng cáo

Một cửa hàng thu địa chỉ người nhận để giao đơn. Nhóm marketing muốn chia sẻ địa chỉ chính xác cho đối tác quảng cáo nhằm phân nhóm khách theo khu phố và phát thông điệp tiếp thị.

**Nhận diện:**

- Mục đích chính của địa chỉ trong hành trình này là giao hàng.
- Phân nhóm quảng cáo là mục đích khác, có bên nhận mới và nguy cơ xây hồ sơ vị trí.
- Dữ liệu đã tồn tại và kết nối API được mã hóa không chứng minh việc dùng lại phù hợp.

**Cách xử lý:** Ghi nhận đề xuất; xem có thể đạt kết quả bằng khu vực rộng hoặc số liệu tổng hợp không; đánh giá mục đích, cơ sở, minh bạch, lựa chọn, điều kiện chia sẻ, thời hạn và các quyền theo luật áp dụng. Chỉ xây luồng gửi sau khi hoàn tất đánh giá và kiểm soát cần thiết.

**Bài học:** Việc cần địa chỉ để giao hàng **không tự chứng minh** cần địa chỉ chính xác cho quảng cáo.

### Tình huống B — Dùng log vận hành để đánh giá hiệu suất nhân viên

Một hệ thống hỗ trợ khách hàng lưu log truy cập nhằm điều tra lỗi và phòng ngừa truy cập trái phép. Sau đó nhóm quản lý muốn khai thác log chi tiết để đánh giá năng suất từng nhân viên và xếp hạng hàng ngày.

**Nhận diện:**

- Mục đích ghi log ban đầu liên quan đến vận hành và an ninh.
- Xếp hạng lao động theo hành vi chi tiết là mục đích mới có tác động tới cá nhân.
- Quan hệ lao động có thể tạo yếu tố nhạy cảm về sự cân bằng quyền và kỳ vọng; cần đánh giá dữ liệu và cách ra quyết định.

**Cách xử lý:** Tách câu hỏi an ninh khỏi câu hỏi hiệu suất; đánh giá sự cần thiết của việc theo dõi từng người, các phương án đo ít dữ liệu hơn, thông báo, căn cứ xử lý, quyền truy cập, thời hạn, nguy cơ suy luận sai và các yêu cầu pháp lý liên quan trước khi triển khai.

**Bài học:** Có quyền truy cập log vì an ninh **không có nghĩa** mọi mục đích quản trị nhân sự từ log đều phù hợp.

### Tình huống C — Phân tích hiệu năng hay theo dõi cá nhân?

Một đội sản phẩm muốn cải thiện trang thanh toán. Phương án 1 ghi tổng số lần lỗi theo loại trình duyệt mỗi ngày. Phương án 2 lưu vĩnh viễn toàn bộ lượt bấm, thiết bị, IP và hành trình theo từng tài khoản để tối ưu hóa giao diện.

**Nhận diện:**

- Cùng mô tả “cải thiện trải nghiệm”, nhưng hai cách xử lý khác hẳn về **mức dữ liệu, khả năng liên kết và thời hạn lưu**.
- Có thể cần dữ liệu kỹ thuật để khắc phục lỗi, nhưng điều đó không tự biện minh lưu lịch sử hành vi cấp cá nhân vô thời hạn.

**Cách xử lý:** Chỉ rõ chỉ số cần đo, thử dữ liệu tổng hợp và thời hạn ngắn; nếu buộc phải theo dõi phiên cụ thể, xác định phạm vi và quyền truy cập; kiểm tra SDK, log và thông báo. Mỗi mục đích đo lường phải có điều kiện và biện pháp bảo vệ tương ứng.

**Bài học:** Mục đích được mô tả giống nhau **không làm mọi phương án thu thập đều cần thiết hoặc tương xứng**.

### Tình huống D — Dùng dữ liệu chăm sóc khách hàng để huấn luyện AI

Một công ty lưu hội thoại hỗ trợ để giải quyết yêu cầu và kiểm tra chất lượng phục vụ. Đội AI đề nghị đưa các hội thoại, kèm tên, email, mã đơn và thông tin riêng tư do khách tự kể, vào tập huấn luyện mô hình gợi ý câu trả lời.

**Nhận diện:**

- Huấn luyện mô hình là một hoạt động xử lý có mục đích, phạm vi người truy cập và vòng đời riêng.
- Nội dung hội thoại có thể chứa thông tin nhạy cảm hoặc dữ liệu của người thứ ba.
- Việc hội thoại được gửi tự nguyện để được hỗ trợ không tự cho phép mọi hình thức dùng lại.
- Ngay cả khi ẩn tên, khả năng nhận diện lại và lưu lại thông tin trong hệ thống liên quan vẫn phải đánh giá.

**Cách xử lý:** Phân tích sự cần thiết, xem có thể dùng hội thoại giả lập hoặc dữ liệu đã được giảm/ẩn danh thực sự không; xác định nguồn, điều kiện xử lý, mục đích, bên nhận, thời hạn và quyền; đánh giá rủi ro/PIA khi phù hợp; tách pipeline và kiểm soát phê duyệt trước khi huấn luyện.

**Bài học:** Mục đích **hỗ trợ khách hàng** và **huấn luyện mô hình** cần được đánh giá rõ ràng, kể cả khi tận dụng cùng một nguồn dữ liệu.

### Tình huống E — Rút lựa chọn tiếp thị nhưng dữ liệu vẫn gửi qua SDK

Một ứng dụng cung cấp tùy chọn không tham gia quảng cáo cá nhân hóa. Người dùng đã tắt tùy chọn, nhưng SDK vẫn gửi mã thiết bị và lịch sử xem sản phẩm để phục vụ phân nhóm tiếp thị.

**Nhận diện:**

- Mục đích phụ quảng cáo được điều khiển bởi một lựa chọn trên giao diện, nhưng xử lý kỹ thuật vẫn tiếp diễn.
- Có nguy cơ không thực thi đúng phạm vi lựa chọn hoặc quyền theo quy định áp dụng.

**Cách xử lý:** Truy vết các sự kiện gửi thực tế, kiểm tra logic quản lý lựa chọn, tắt hoặc giới hạn luồng SDK theo yêu cầu, xác định dữ liệu đã gửi và phối hợp bên nhận xử lý theo nghĩa vụ liên quan; bổ sung kiểm thử các trạng thái trước/sau thay đổi lựa chọn.

**Bài học:** Kiểm soát mục đích phải được thực thi **trong pipeline thực tế**, không chỉ trên giao diện chính sách.

## 15. Bảng kiểm đánh giá mục đích trước khi phát hành

| Câu hỏi | Bằng chứng mong đợi |
| --- | --- |
| Đã ghi rõ mục đích chính của từng hành trình và dữ liệu chưa? | Danh mục mục đích, mô tả nghiệp vụ và chủ sở hữu |
| Mục đích phụ đã được tách rõ, kể cả mục đích xuất hiện sau không? | Bản đồ mục đích và hồ sơ đề xuất dùng lại dữ liệu |
| Mục đích có đủ cụ thể để người dùng hiểu không? | Nội dung thông báo, trải nghiệm giao diện |
| Mỗi trường có cần thiết cho mục đích tương ứng không? | Ma trận trường – mục đích, phương án giảm thu thập |
| Đã đánh giá điều kiện và cơ sở xử lý áp dụng cho từng mục đích chưa? | Hồ sơ xem xét, đầu mối phê duyệt |
| Người dùng có các lựa chọn và kênh quyền phù hợp không? | Kiểm thử trạng thái lựa chọn và xử lý yêu cầu |
| Luồng xử lý có tách biệt và giới hạn bên nhận đúng mục đích không? | Data contract, API/SDK payload, quyền truy cập |
| Có lưu, kết hợp hoặc suy luận ngoài phạm vi đã xác định không? | Data lineage, review mô hình và truy vấn |
| Đã đặt thời hạn lưu theo mục đích và xét bản sao chưa? | Retention schedule và quy trình xóa/backup |
| Khi dùng lại dữ liệu, có đánh giá rủi ro và phương án ít xâm lấn hơn không? | Hồ sơ đánh giá, PIA/DPIA khi cần |
| Nhà cung cấp có mục đích xử lý riêng hoặc chuyển tiếp không? | Hợp đồng, bản đồ bên nhận và kết quả xác minh |
| Có kiểm tra kỹ thuật sau khi thay đổi mục đích hoặc SDK không? | Kết quả kiểm thử traffic, log và luồng ngừng xử lý |
| Mục đích mới được cập nhật trên toàn bộ hồ sơ quản trị chưa? | Bản đồ dữ liệu, thông báo, lịch lưu và người chịu trách nhiệm |

## 16. Những nhầm lẫn thường gặp

**“Mục đích phụ luôn cần sự đồng ý; mục đích chính thì không.”** Đây là cách kết luận quá mức. Cơ sở và điều kiện xử lý phụ thuộc hoạt động cụ thể và pháp luật áp dụng, không chỉ dựa trên nhãn chính/phụ.

**“Mọi việc xảy ra sau khi thu thập đều là mục đích phụ.”** Các thao tác kỹ thuật và nghiệp vụ hỗ trợ mục đích đã xác định không tự trở thành mục đích độc lập. Cần hỏi vì sao dữ liệu được sử dụng.

**“Mục đích phụ là việc nhỏ, ít rủi ro.”** Một hoạt động phụ như theo dõi vị trí hoặc dựng hồ sơ quảng cáo có thể gây tác động lớn hơn việc xử lý giao dịch ban đầu.

**“Viết ‘cải thiện dịch vụ’ đủ bao quát mọi phân tích hoặc AI.”** Mô tả quá rộng có thể không giúp cá nhân hiểu dữ liệu được dùng ra sao, và không thay thế đánh giá mục đích mới.

**“Dùng nội bộ không phải chia sẻ hoặc xử lý tiếp.”** Việc một bộ phận khác sử dụng dữ liệu cho mục đích khác vẫn cần đánh giá dù dữ liệu không ra khỏi tổ chức.

**“Chỉ cần mã hóa là đủ.”** Mã hóa bảo vệ tính bí mật; không giải quyết căn cứ, mục đích, tính cần thiết, minh bạch hoặc thời hạn lưu.

**“Đã giả danh hoặc băm dữ liệu là có thể dùng vào bất kỳ mục đích nào.”** Dữ liệu giả danh có thể vẫn liên kết được với cá nhân. Muốn kết luận ẩn danh phải đánh giá khả năng nhận diện lại một cách thực chất.

**“Đối tác có hợp đồng nên được tự dùng dữ liệu cho mục đích cải thiện sản phẩm.”** Vai trò và mục đích độc lập của bên nhận cần được xem xét theo hoạt động và quy định áp dụng.

**“Xóa dữ liệu mục đích chính tức là dữ liệu mục đích phụ cũng biến mất.”** Phải kiểm tra pipeline, kho phân tích, dữ liệu dẫn xuất, log, backup và các bên nhận theo nghĩa vụ phù hợp.

**“Đã cho người dùng một công tắc là xong.”** Cần xác minh công tắc đó thực sự giới hạn đúng luồng thu thập, xử lý, chia sẻ và lưu giữ trong phạm vi quyền/lựa chọn.

## 17. Câu hỏi tự kiểm tra

1. Một ứng dụng đặt xe thu điểm đón để điều phối chuyến đi, rồi muốn bán thống kê vị trí theo từng người cho đối tác tiếp thị. Đâu là mục đích chính, đâu là mục đích mới? Thông tin nào cần kiểm tra trước khi quyết định?
2. Dịch vụ ghi log bảo mật để phát hiện đăng nhập bất thường. Nhóm marketing muốn sử dụng log đó để phân nhóm người dùng. Có thể kết luận dựa trên tên gọi “log nội bộ” không? Vì sao?
3. Nhóm sản phẩm muốn đếm số lượt dùng tính năng nhưng đề xuất gửi toàn bộ hồ sơ người dùng cho công cụ phân tích. Có phương án nào ít xâm lấn hơn?
4. Một bên nhận dữ liệu được thuê xử lý đơn hàng đề xuất dùng dữ liệu cho mô hình riêng. Cần phân tích lại những yếu tố gì về mục đích và vai trò?
5. Khách hàng ngừng tham gia một mục đích quảng cáo nhưng hồ sơ giao dịch vẫn thuộc diện phải lưu. Làm thế nào để tách việc ngừng mục đích quảng cáo khỏi nghĩa vụ lưu hồ sơ khác?

**Gợi ý hướng suy nghĩ:** Với mỗi câu, xác định **mục đích ban đầu → mục đích đề xuất → trường dữ liệu → người quyết định và bên nhận → điều kiện xử lý → rủi ro và biện pháp ít xâm lấn hơn → thời hạn, quyền và bằng chứng kiểm thử**. Tránh dùng “đã có dữ liệu” hoặc “không có lỗi bảo mật” làm câu trả lời thay cho đánh giá mục đích.

## Kết luận

**Mục đích chính** trong một hành trình cho biết dữ liệu được dùng trực tiếp để hoàn thành dịch vụ hoặc công việc đã xác định. **Mục đích phụ** mô tả những hoạt động khác, có thể được hoạch định từ đầu hoặc xuất hiện dưới dạng xử lý tiếp sau này. Đây là các nhãn để hiểu và quản lý cách sử dụng dữ liệu; **khả năng được phép xử lý phải được xác định riêng theo từng mục đích và pháp luật áp dụng**.

Thực hiện giới hạn mục đích đòi hỏi nhiều hơn một dòng trong chính sách quyền riêng tư: cần **mục đích đủ cụ thể, dữ liệu tối thiểu, minh bạch, cơ sở xử lý phù hợp, quyền và lựa chọn của cá nhân, kiểm soát bên nhận, thời hạn lưu, cơ chế xóa và đánh giá tác động khi cần**. Khi kết nối các quyết định này với kiến trúc, data contract, phân quyền, kiểm thử và quy trình thay đổi, tổ chức có thể áp dụng **Privacy by Design** để bảo vệ quyền riêng tư xuyên suốt vòng đời dữ liệu cá nhân.
