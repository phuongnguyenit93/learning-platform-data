# Xử lý vì nhiệm vụ công

> **Chương:** Cơ sở xử lý  
> **Phạm vi học:** Hiểu và áp dụng đúng căn cứ xử lý dữ liệu cá nhân để thực hiện nhiệm vụ vì lợi ích công hoặc thực thi thẩm quyền công được giao; phân biệt với đồng ý, nghĩa vụ pháp lý và các căn cứ khác; bảo vệ quyền riêng tư từ xác định mục đích, thu thập tối thiểu, thông báo minh bạch, chia sẻ, lưu giữ, xóa và đánh giá tác động.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích **“xử lý vì nhiệm vụ công”** là gì và những yếu tố cần xác định trước khi dùng căn cứ này.
2. Phân biệt **nhiệm vụ công**, **nghĩa vụ pháp lý**, **thực hiện hợp đồng**, **đồng ý**, **lợi ích thiết yếu/sống còn** và **lợi ích chính đáng** theo ngữ cảnh pháp luật áp dụng.
3. Đánh giá một hoạt động xử lý dựa trên **nhiệm vụ cụ thể, cơ sở pháp luật, tính cần thiết, mức tương xứng, nhóm chủ thể và phạm vi dữ liệu**.
4. Tách xử lý cần thiết để cung cấp dịch vụ công khỏi xử lý phụ như tiếp thị, phân tích hành vi quá mức hoặc chia sẻ cho đối tác không cần thiết.
5. Thiết kế bản đồ dữ liệu và kiểm soát kỹ thuật cho API Java theo mục đích và thẩm quyền, thay vì chỉ ghi một nhãn `PUBLIC_TASK`.
6. Mô tả cách bảo đảm minh bạch, tiếp nhận yêu cầu quyền của chủ thể, quản lý lưu giữ/xóa, chia sẻ và đánh giá tác động quyền riêng tư.

## 1. Hiểu đúng: nhiệm vụ công không đồng nghĩa với “mọi việc tốt cho xã hội”

Một cơ quan có trách nhiệm xử lý hồ sơ cấp phép, quản lý đăng ký hoặc cung cấp một dịch vụ công theo thẩm quyền được giao. Để thực hiện nhiệm vụ đó, họ có thể cần xử lý một số dữ liệu cá nhân: thông tin người nộp, hồ sơ liên quan, trạng thái xử lý và thông tin liên hệ.

Trong các khuôn khổ pháp luật có quy định căn cứ xử lý tương ứng, **“xử lý vì nhiệm vụ công”** (public task/public interest or exercise of official authority) cho phép một hoạt động xử lý **khi cần thiết để thực hiện nhiệm vụ vì lợi ích công hoặc trong quá trình thực thi quyền lực công được giao, với cơ sở được pháp luật áp dụng xác lập**.

Điểm quan trọng không phải là hệ thống thuộc cơ quan công hay một dự án được mô tả là “phục vụ cộng đồng”. Cần trả lời đồng thời:

- **Nhiệm vụ nào?** Nhiệm vụ phải đủ cụ thể để xác định vì sao cần dữ liệu.
- **Thẩm quyền từ đâu?** Có văn bản hoặc khuôn khổ pháp luật làm cơ sở cho nhiệm vụ và hoạt động xử lý liên quan không?
- **Dữ liệu nào thực sự cần?** Mỗi trường và từng thao tác có gắn với bước thực hiện nhiệm vụ không?
- **Giới hạn ở đâu?** Ai được xử lý, cho mục đích gì, chia sẻ với ai, lưu bao lâu, người dân có quyền gì?
- **Tác động lên cá nhân?** Có phương án ít xâm lấn hơn nhưng vẫn hoàn thành nhiệm vụ không?

**Ví dụ:** Cơ quan tiếp nhận hồ sơ đăng ký kinh doanh cần tên người đại diện và thông tin liên hệ phù hợp để xác minh và phản hồi hồ sơ. Điều đó không tự động cho phép họ dùng dữ liệu hồ sơ để gửi quảng cáo thương mại, lập hồ sơ sở thích ngoài nhiệm vụ hoặc chia sẻ toàn bộ dữ liệu với nhà cung cấp phân tích để huấn luyện mô hình riêng.

### 1.1. Lưu ý phạm vi pháp luật

“Public task” là thuật ngữ nổi bật trong **GDPR của Liên minh châu Âu**, chẳng hạn cơ sở tại Điều 6(1)(e), được đọc cùng yêu cầu liên quan về nền tảng pháp luật tại Điều 6(3). **Đó là một ví dụ để học phương pháp đánh giá, không phải tuyên bố rằng GDPR tự động áp dụng cho mọi hoạt động tại Việt Nam.**

Các quốc gia và ngành có thể thiết kế điều kiện xử lý dữ liệu không dựa trên đồng ý hoặc xử lý bởi cơ quan công **theo những cấu trúc pháp lý khác nhau**. Trong dự án thực tế, cần xác định luật có hiệu lực tại địa điểm, thời điểm, vai trò tổ chức, loại dữ liệu và hoạt động xử lý; tham vấn Legal/Privacy khi xác nhận căn cứ và nghĩa vụ. Bài học **không thay thế ý kiến pháp lý** và không tự khẳng định một cơ quan, doanh nghiệp hoặc ứng dụng cụ thể được phép dùng căn cứ này.

## 2. Phân biệt cơ sở xử lý với mục đích và sự hợp lệ của cả hoạt động

Ba câu hỏi khác nhau thường bị gộp làm một:

| Câu hỏi | Ý nghĩa | Ví dụ trong cấp phép |
| --- | --- | --- |
| **Mục đích là gì?** | Vì sao cần thực hiện xử lý? | Nhận và xét hồ sơ đề nghị cấp phép |
| **Căn cứ xử lý là gì?** | Điều kiện/cơ sở pháp lý nào cho phép thao tác cần thiết theo quy định áp dụng? | Nhiệm vụ tiếp nhận và giải quyết hồ sơ được giao |
| **Xử lý cụ thể có phù hợp không?** | Trường và hành động này có thực sự cần, tương xứng, minh bạch và được bảo vệ? | Chỉ dùng dữ liệu để kiểm tra điều kiện, không theo dõi vị trí ngoài thời gian nộp hồ sơ |

Có một căn cứ phù hợp **không tự làm cho mọi thao tác dữ liệu đều đúng**. Nhiệm vụ tiếp nhận hồ sơ không tự tạo quyền giữ mọi tệp đính kèm mãi mãi; quyền xử lý thông tin liên hệ không tự tạo quyền chia sẻ với nhà quảng cáo.

Tương tự, một tổ chức có nghĩa vụ giải quyết hồ sơ công khai không thể chỉ ghi `lawfulBasis=PUBLIC_TASK` vào metadata rồi bỏ qua nghĩa vụ minh bạch, an toàn, giới hạn mục đích, thời hạn và quyền của chủ thể.

### 2.1. Căn cứ không phải là giấy phép sở hữu dữ liệu

Dữ liệu về cá nhân vẫn liên quan đến **chủ thể dữ liệu**. Căn cứ xử lý quy định điều kiện cho tổ chức thực hiện một số hoạt động nhất định; không biến dữ liệu của người dân thành tài sản mà bên xử lý có thể sử dụng không giới hạn.

Khi cơ quan có thẩm quyền hợp lệ, việc xử lý phục vụ nhiệm vụ công có thể **không phụ thuộc vào lựa chọn đồng ý như một hợp đồng tùy chọn**. Tuy vậy, tổ chức vẫn phải xác định các yêu cầu thông báo, bảo vệ và quyền của chủ thể theo pháp luật áp dụng. Không được nói “vì nhiệm vụ công nên người dùng không còn quyền riêng tư”.

## 3. Điều kiện tư duy khi cân nhắc căn cứ nhiệm vụ công

Trong các khuôn khổ có căn cứ này, một đánh giá đầy đủ nên có ít nhất sáu lớp.

### 3.1. Nhiệm vụ hoặc thẩm quyền được xác lập

Trước hết cần xác định **điều khoản, văn bản, quy định hoặc cơ sở pháp luật áp dụng** xác lập nhiệm vụ hoặc quyền hạn liên quan. Không nhất thiết mọi chi tiết kỹ thuật đều phải được viết thành tên cột database trong văn bản luật; tuy nhiên, hoạt động xử lý phải nằm trong phạm vi nhiệm vụ được xác lập và đáp ứng yêu cầu pháp lý tương ứng.

**Không đủ:** “Công ty làm dự án có ích cho giao thông nên mọi dữ liệu thu được là vì nhiệm vụ công”.

**Cần kiểm tra:** Tổ chức có được giao nhiệm vụ hoặc thẩm quyền cụ thể không? Thao tác xử lý này có thực sự cần để hoàn thành nhiệm vụ đó không? Vai trò pháp lý của tổ chức và bên thuê ngoài là gì?

### 3.2. Tính cần thiết, không chỉ tính tiện lợi

Một mục đích có cơ sở nhiệm vụ công nhưng trường dữ liệu vẫn phải được đánh giá về mức cần thiết. Có thể đạt kết quả bằng dữ liệu ít chi tiết hoặc phương án ít xâm lấn hơn không?

Ví dụ muốn xác minh người nộp thuộc một nhóm địa bàn, đôi khi chỉ cần **mã khu vực** thay vì tọa độ GPS liên tục. Muốn thống kê số hồ sơ đã xử lý, thường có thể tính **số lượng tổng hợp** thay vì xuất danh sách tên, email và số giấy tờ.

“Dữ liệu có thể hữu ích trong tương lai” chưa đủ để coi là cần cho một nhiệm vụ cụ thể.

### 3.3. Mức tương xứng giữa nhu cầu và tác động

Ngay cả khi một trường có ích, việc xử lý có thể không tương xứng nếu:

- Thu thông tin quá nhạy cảm so với kết quả cần đạt.
- Theo dõi liên tục khi chỉ cần xác minh một lần.
- Chia sẻ dữ liệu với nhóm rộng hơn người trực tiếp thực hiện nhiệm vụ.
- Giữ dữ liệu nhiều năm ngoài thời hạn phục vụ nhiệm vụ hoặc nghĩa vụ khác được xác minh.
- Tạo hồ sơ đánh giá hay quyết định tự động có thể ảnh hưởng nghiêm trọng đến quyền lợi mà thiếu rà soát tác động.

Tính tương xứng cần xem xét **bối cảnh con người và mối quan hệ quyền lực**, đặc biệt khi cá nhân không thể thực tế từ chối dịch vụ công thiết yếu.

### 3.4. Mục đích cụ thể và có giới hạn

Cần diễn đạt mục đích theo hành động có thể kiểm chứng: `verify_license_application`, `notify_application_outcome`, `calculate_public_service_statistics`. Không gộp mọi hoạt động thành `government_operations` hoặc `public_interest`.

Một nhiệm vụ lớn có thể cần nhiều hoạt động xử lý khác nhau; mỗi hoạt động phải được rà soát dữ liệu đầu vào, bên nhận, quyền truy cập và thời hạn riêng.

### 3.5. Minh bạch và khả năng giải trình

Người dân cần có kênh thông tin phù hợp về hoạt động xử lý theo yêu cầu áp dụng, bao gồm mục đích, tổ chức phụ trách, cơ sở xử lý, loại dữ liệu, bên nhận, hạn lưu hoặc tiêu chí xác định, các quyền và cách liên hệ.

Tổ chức phải duy trì được **bằng chứng về nhiệm vụ, cơ sở xử lý, quyết định giảm dữ liệu, phân quyền, lưu giữ và thực thi quyền**. Minh bạch không có nghĩa phải công bố mã nguồn hoặc các thông tin bảo mật nội bộ; nó đòi hỏi giải thích được những điều quan trọng với người có dữ liệu bị xử lý.

### 3.6. Xem xét các yêu cầu tăng cường khi có dữ liệu đặc biệt

Nếu hoạt động gồm thông tin sức khỏe, đặc điểm sinh trắc học, dữ liệu trẻ em hoặc những nhóm dữ liệu được xem là nhạy cảm trong pháp luật áp dụng, **căn cứ xử lý thông thường có thể chưa đủ**; phải đánh giá thêm điều kiện riêng, biện pháp bảo vệ, hạn chế tiếp cận, khả năng DPIA/PIA và quyền liên quan.

Trong GDPR, chẳng hạn, hoạt động xử lý **nhóm dữ liệu đặc biệt** còn phải xem xét một điều kiện thích hợp theo Điều 9, độc lập với việc có cơ sở Điều 6. Không được suy ra rằng chọn “public task” ở một biểu mẫu sẽ cho phép xử lý mọi dữ liệu sức khỏe hay sinh trắc.

## 4. Phân biệt nhiệm vụ công với các căn cứ xử lý khác

Các tên căn cứ dưới đây phản ánh những khái niệm thường gặp trong khuôn khổ như GDPR; **không phải bảng ánh xạ luật bắt buộc cho mọi quốc gia**.

| Căn cứ | Trọng tâm xác định | Ví dụ minh họa | Sai lầm thường gặp |
| --- | --- | --- | --- |
| **Nhiệm vụ công / thực thi thẩm quyền công** | Có nhiệm vụ/thẩm quyền được pháp luật xác lập và xử lý là cần thiết | Cơ quan có thẩm quyền nhận và xét hồ sơ theo nhiệm vụ được giao | Coi mọi hoạt động của cơ quan công đều thuộc căn cứ này |
| **Nghĩa vụ pháp lý** | Có nghĩa vụ cụ thể yêu cầu bên xử lý thực hiện | Lưu loại chứng từ bắt buộc trong phạm vi và hạn được xác định | Dùng nghĩa vụ lưu chứng từ để giữ mọi loại dữ liệu |
| **Thực hiện hợp đồng** | Xử lý cần thiết để thực hiện hợp đồng với cá nhân theo điều kiện áp dụng | Dùng địa chỉ đã chọn để giao hàng của hợp đồng mua bán | Gọi mọi tính năng kinh doanh là “cần cho hợp đồng” |
| **Đồng ý** | Chủ thể thể hiện lựa chọn hợp lệ cho mục đích rõ ràng khi căn cứ này áp dụng | Đăng ký bản tin tùy chọn, với điều kiện đồng ý phù hợp | Đồng ý gộp, ép buộc hoặc không có cách rút lại |
| **Lợi ích sống còn (vital interests)** | Bảo vệ lợi ích sống còn trong điều kiện pháp lý tương ứng | Một tình huống cấp cứu thực sự liên quan an toàn tính mạng | Dùng cho nhu cầu tiện lợi hoặc rủi ro thông thường |
| **Lợi ích chính đáng (legitimate interests)** | Cân nhắc lợi ích, tính cần thiết và quyền của chủ thể theo khung áp dụng | Một số hoạt động bảo vệ dịch vụ ngoài nhiệm vụ công, nếu đáp ứng điều kiện | Xem lợi ích kinh doanh là đủ, không cân bằng tác động |

**Lưu ý riêng với GDPR:** Cơ quan công quyền không được dùng căn cứ lợi ích chính đáng tại Điều 6(1)(f) **cho hoạt động xử lý trong khi thực hiện nhiệm vụ của mình** theo giới hạn tại điều khoản này; điều đó không có nghĩa mọi hoạt động của mọi tổ chức công đều được giải quyết theo cùng một cách, hoặc mọi công ty tư nhân đều không thể có nhiệm vụ công theo cơ sở pháp luật liên quan.

### 4.1. Khi nào nhiệm vụ công khác nghĩa vụ pháp lý?

Hai căn cứ có thể cùng liên quan luật, nhưng trọng tâm khác:

- **Nghĩa vụ pháp lý:** bên xử lý buộc phải thực hiện một yêu cầu nhất định, ví dụ giữ một loại hồ sơ.
- **Nhiệm vụ công:** bên xử lý thực hiện nhiệm vụ vì lợi ích công hoặc quyền lực công được giao, và xử lý cần để thực hiện nhiệm vụ đó.

Ví dụ một cơ quan giải quyết hồ sơ: dữ liệu cần để **xét hồ sơ** có thể được đánh giá theo căn cứ nhiệm vụ công trong khuôn khổ phù hợp; một tập chứng từ phải lưu theo **nghĩa vụ cụ thể** có thể cần căn cứ và chính sách lưu giữ độc lập. Không nên ép mọi mục đích của cùng một bảng vào một nhãn.

### 4.2. Vì sao không mặc định dùng consent cho hoạt động bắt buộc?

Khi người dân cần sử dụng một thủ tục để thực hiện quyền hoặc nghĩa vụ, họ có thể không có khả năng từ chối thực sự. Nếu hệ thống ép tích chọn “Tôi đồng ý xử lý dữ liệu để giải quyết hồ sơ” trong khi không chọn thì không được nộp, cần đặt câu hỏi liệu sự đồng ý có thực sự tự nguyện và phù hợp hay không.

Nếu hoạt động được phép dựa vào nhiệm vụ công theo pháp luật áp dụng, tổ chức nên **giải thích đúng căn cứ** thay vì dùng hộp kiểm đồng ý giả tạo. Ngược lại, một tiện ích **không cần thiết** cho nhiệm vụ chính, ví dụ nhận bản tin sự kiện quảng bá, cần được đánh giá theo mục đích và căn cứ riêng. Không thể biến tiện ích thành bắt buộc bằng cách gộp nó vào thủ tục.

## 5. Những trường hợp dễ hiểu sai

| Tình huống | Nhận định ban đầu | Việc cần xác minh |
| --- | --- | --- |
| Cơ quan địa phương tiếp nhận hồ sơ cấp phép | Có thể liên quan nhiệm vụ công | Phạm vi thẩm quyền, loại dữ liệu, điều kiện và quy định áp dụng |
| Trường công lập điểm danh học sinh | Có thể thuộc nhiệm vụ được giao trong khuôn khổ phù hợp | Cơ sở pháp luật, tính cần của từng trường, đặc biệt dữ liệu trẻ em |
| Bệnh viện công tiếp nhận hồ sơ khám chữa bệnh | Có nhiệm vụ cung cấp dịch vụ, nhưng dữ liệu sức khỏe có điều kiện riêng | Căn cứ và nghĩa vụ theo luật y tế/bảo vệ dữ liệu, mức cần thiết, quyền |
| Doanh nghiệp cung cấp phần mềm theo hợp đồng cho cơ quan công | Không tự động trở thành bên có thẩm quyền dùng căn cứ nhiệm vụ công | Vai trò controller/processor hoặc tương đương, chỉ dẫn, hợp đồng, nghĩa vụ |
| Doanh nghiệp làm ứng dụng “vì môi trường” | Tính hữu ích xã hội không tự tạo thẩm quyền | Có cơ sở pháp luật giao nhiệm vụ? Có căn cứ khác cho từng hoạt động? |
| Cơ quan công tạo hồ sơ quảng cáo từ người nộp hồ sơ | Không tự động được bao phủ bởi nhiệm vụ tiếp nhận hồ sơ | Mục đích khác, cơ sở xử lý, minh bạch, tính cần và chia sẻ |
| Thu GPS liên tục để chứng minh người dân đã đến quầy | Có nguy cơ vượt mức cần thiết | Có thể chỉ ghi trạng thái xác nhận tại thời điểm thực hiện thủ tục? |
| Công bố danh sách cá nhân lên cổng thông tin | Cần phân biệt tra cứu nội bộ với công khai cho mọi người | Nghĩa vụ công bố, phạm vi trường, thời hạn, tác động và ngoại lệ |

Điểm chung: **tên tổ chức hoặc lời mô tả dự án không thay thế được việc xác minh hoạt động xử lý cụ thể**.

## 6. Ví dụ xuyên suốt: cổng tiếp nhận hồ sơ cấp phép

Giả sử một cơ quan có thẩm quyền theo khung pháp lý áp dụng vận hành **cổng điện tử tiếp nhận và giải quyết hồ sơ cấp phép**. Đây là tình huống giả định để học thiết kế, không khẳng định thủ tục hay biểu mẫu thật tại quốc gia cụ thể.

Các chức năng:

1. Người nộp điền thông tin và tải lên tài liệu cần cho hồ sơ.
2. Hệ thống xác minh điều kiện và định tuyến tới cán bộ được phân công.
3. Người nộp tra cứu trạng thái, nhận kết quả và có thể yêu cầu sửa thông tin.
4. Cơ quan lưu chứng từ theo thời hạn và nghĩa vụ phù hợp.
5. Nhóm quản trị muốn báo cáo thống kê thời gian xử lý hồ sơ theo tháng.

### 6.1. Phân tích trường dữ liệu

| Trường | Mục đích đang xét | Cần thiết? | Cách giảm rủi ro |
| --- | --- | --- | --- |
| `applicationId` | Đối chiếu và tra cứu hồ sơ | Cần trong luồng quản lý hồ sơ | Không coi mã là vô danh, kiểm soát tra cứu |
| `applicantName` | Xác định người nộp theo yêu cầu thủ tục | Tùy quy định về hồ sơ | Chỉ hiển thị cho người/bộ phận có nhiệm vụ |
| `contactAddress` | Liên hệ hoặc xác minh thông tin bắt buộc | Phải kiểm tra trường nào thực sự cần | Không thu địa chỉ chi tiết nếu chỉ cần khu vực |
| `contactEmail` | Gửi thông báo kết quả nếu là kênh áp dụng | Có thể cần theo cách cung cấp dịch vụ | Không tự động ghi danh tiếp thị |
| `identityDocument` | Xác minh điều kiện nếu quy định yêu cầu | Cần căn cứ/thủ tục cụ thể, có thể nhạy cảm | Giới hạn trường, phân quyền, không log bản chụp |
| `gpsHistory` | Không liên quan đến xét hồ sơ trong tình huống này | Không được giải thích là cần chỉ vì “hữu ích” | Không thu thập |
| `officerNotes` | Ghi nhận đánh giá phục vụ nhiệm vụ | Có thể cần với giới hạn rõ | Bảo vệ quyền truy cập, hạn chế nhận xét ngoài phạm vi |
| `monthlyApplicationCount` | Thống kê dịch vụ công | Có thể dùng số liệu tổng hợp | Không xuất danh sách định danh nếu chỉ cần số đếm |
| `marketingProfile` | Gửi quảng cáo/thương mại | Không phải mục đích xét hồ sơ | Không đưa vào luồng này |

**Kết luận của bảng không phải quyết định pháp lý chung:** tính bắt buộc của các trường phụ thuộc thủ tục và luật được xác minh. Bảng dạy cách đặt câu hỏi, không thiết lập một biểu mẫu hành chính chính thức.

### 6.2. Bản đồ luồng dữ liệu

```mermaid
flowchart TD
    AP[Người nộp hồ sơ] --> FORM[Cổng tiếp nhận / HTTPS]
    FORM --> API[API xử lý hồ sơ]
    API --> RULE[Kiểm tra quyền và trường cần]
    RULE --> DB[(Kho hồ sơ vận hành)]
    RULE --> WORKFLOW[Quy trình cán bộ xử lý]
    WORKFLOW --> RESPONSE[Thông báo trạng thái / kết quả]
    RESPONSE --> AP
    DB --> ARCHIVE[(Kho lưu chứng từ hạn chế truy cập)]
    DB --> METRIC[Job thống kê giảm định danh]
    METRIC --> REPORT[Báo cáo số liệu tổng hợp]
    API -.-> LOG[Log bảo mật được tối thiểu hóa]
    DB -.-> BACKUP[(Backup có vòng đời)]
    WORKFLOW -.-> EXT[Đối tác xử lý được phê duyệt nếu có]
```

Mỗi nhánh cần được kiểm tra độc lập:

- `FORM → API`: dữ liệu bắt buộc đã được thông báo và có căn cứ?
- `API → WORKFLOW`: cán bộ có được phân công xử lý hồ sơ này không?
- `DB → ARCHIVE`: loại chứng từ nào phải lưu, theo thời hạn gì?
- `DB → METRIC`: chỉ cần số liệu tổng hợp hay còn có định danh không cần?
- `API → LOG/BACKUP`: dữ liệu cá nhân có bị sao chép quá rộng không?
- `WORKFLOW → EXT`: đối tác nhận trường nào, theo vai trò và điều kiện xử lý nào?

Một activity có căn cứ nhiệm vụ công **không tự động cấp phép mọi nhánh**; phải phân tích mục đích và điều kiện xử lý của từng nhánh.

## 7. Ma trận: mục đích, căn cứ, trường, owner và lưu giữ

Mapping giúp biến lập luận pháp lý thành hành động kỹ thuật có thể kiểm tra.

| Hoạt động | Mục đích cụ thể | Căn cứ phải kiểm tra | Trường tối thiểu | Người chịu trách nhiệm | Cuối vòng đời |
| --- | --- | --- | --- | --- | --- |
| Nhận hồ sơ | Tiếp nhận đúng thủ tục đã được giao | Nhiệm vụ/thẩm quyền theo quy định áp dụng | Mã hồ sơ, thông tin biểu mẫu cần thiết | Owner thủ tục và đầu mối pháp lý | Theo lịch lưu/đánh giá từng nhóm trường |
| Xác minh điều kiện | Kiểm tra điều kiện cấp phép | Thẩm quyền và điều kiện tiếp cận hồ sơ | Chỉ chứng cứ cần để xác minh | Bộ phận xét duyệt | Giới hạn sử dụng sau khi hoàn tất |
| Thông báo kết quả | Gửi kết quả đến đúng người | Liên kết nhiệm vụ và kênh cung cấp dịch vụ | Mã hồ sơ, kênh liên hệ cần thiết | Owner dịch vụ | Xóa dữ liệu giao tiếp không còn cần |
| Thống kê tháng | Đo số hồ sơ và thời gian giải quyết | Đánh giá mục đích thống kê độc lập khi cần | Số lượng/tổng hợp theo tháng | Owner báo cáo | Không giữ bản định danh nếu không cần |
| Lưu chứng từ | Đáp ứng nghĩa vụ lưu hồ sơ hoặc bảo toàn chứng cứ | Nghĩa vụ lưu giữ/hold phù hợp | Tập trường chứng từ thật sự cần | Owner hồ sơ + Legal | Xử lý khi hết nghĩa vụ và không còn hold |
| Gửi bản tin quảng cáo | Giới thiệu dịch vụ khác | Cần căn cứ/mục đích riêng; không mặc nhiên là nhiệm vụ công | Chỉ trường được cho phép nếu có | Owner mục đích riêng | Theo chính sách và quyền tương ứng |

Trường `applicantName` dùng để xác minh điều kiện có thể còn trong kho chứng từ theo nghĩa vụ cụ thể, nhưng điều đó không có nghĩa phải giữ toàn bộ bản chụp ID hoặc log truy cập cùng thời hạn.

## 8. Quy trình xác định căn cứ theo từng hoạt động xử lý

```mermaid
flowchart TD
    START[Đề xuất hoạt động xử lý dữ liệu] --> PURPOSE[Mô tả mục đích và người bị ảnh hưởng]
    PURPOSE --> LAW{Có nhiệm vụ/thẩm quyền công được pháp luật áp dụng xác lập?}
    LAW -->|Không hoặc chưa xác minh| REVIEW[Xem căn cứ khác / tham vấn Legal]
    LAW -->|Có| NEC{Từng thao tác và trường có cần thiết cho nhiệm vụ?}
    NEC -->|Không| REDUCE[Loại bỏ / giảm dữ liệu / thiết kế lại]
    NEC -->|Có| PROPORTION{Phạm vi và tác động có tương xứng?}
    PROPORTION -->|Không / cần thêm thông tin| REDUCE
    PROPORTION -->|Có| SPECIAL{Có điều kiện riêng cho dữ liệu nhạy cảm hoặc nhóm chủ thể?}
    SPECIAL -->|Có| EXTRA[Đánh giá điều kiện bổ sung và biện pháp bảo vệ]
    SPECIAL -->|Không| DOCUMENT[Kiểm tra minh bạch, quyền, chia sẻ, lưu giữ]
    EXTRA --> DOCUMENT
    DOCUMENT --> APPROVE{Thẩm quyền phê duyệt đã xác nhận?}
    APPROVE -->|Không| REVIEW
    APPROVE -->|Có| IMPLEMENT[Triển khai kiểm soát và kiểm thử]
    IMPLEMENT --> MONITOR[Theo dõi, rà soát khi thay đổi]
```

Đây là **lưu đồ tư duy**, không phải một công cụ đưa ra kết luận pháp lý tự động. Trong thực tế, có thể cần đánh giá song song nhiều điều kiện trước khi lựa chọn căn cứ; nhánh quay lại thiết kế hoặc tham vấn có thể lặp lại.

### 8.1. Sáu câu hỏi trước khi phê duyệt

1. Điều gì xác lập nhiệm vụ/thẩm quyền và ai được giao nhiệm vụ?
2. Hoạt động cụ thể nào hỗ trợ nhiệm vụ, và có nhiệm vụ phụ độc lập không?
3. Mỗi trường có thật sự cần, có phương án giảm chi tiết hoặc chỉ xử lý một lần không?
4. Người có dữ liệu bị xử lý có được thông báo và hỗ trợ quyền theo quy định không?
5. Dữ liệu đi đến những hệ thống/bên nhận nào, tồn tại bao lâu và xử lý cuối kỳ ra sao?
6. Ai ký xác nhận đánh giá, ai triển khai kiểm soát và ai chịu trách nhiệm rủi ro còn lại?

**Nếu câu 1 hoặc 3 chưa rõ, không nên gắn nhãn `PUBLIC_TASK` rồi đưa tính năng vào sản xuất.**

## 9. Ví dụ triển khai trong ứng dụng Java/Spring Boot

Mã dưới đây minh họa cách **ghi nhận mục đích và căn cứ đã được duyệt** rồi giới hạn dữ liệu theo quyền. Nó không tự quyết định hợp pháp hay không. Giả định ứng dụng dùng Java 17, Spring Boot, Jakarta Validation và có lớp xác thực, repository, dịch vụ quyền riêng tư được triển khai riêng.

### 9.1. Không trộn mục đích với căn cứ trong một chuỗi

```java
public enum ProcessingPurpose {
    RECEIVE_APPLICATION,
    VERIFY_APPLICATION,
    NOTIFY_APPLICATION_OUTCOME,
    PUBLIC_SERVICE_STATISTICS
}

public enum ProcessingBasis {
    PUBLIC_TASK,
    LEGAL_OBLIGATION,
    CONSENT,
    CONTRACT,
    OTHER_REVIEWED_BASIS
}
```

`ProcessingPurpose` trả lời “đang thực hiện việc gì”; `ProcessingBasis` chỉ biểu diễn **kết luận được ghi nhận theo đánh giá có thẩm quyền**. Enum không thay thế điều khoản pháp luật và không có khả năng suy ra một cơ sở xử lý từ tên tổ chức.

### 9.2. Catalog metadata ghi nhận quyết định

```java
import java.time.Instant;
import java.util.Set;

public record ProcessingRule(
    ProcessingPurpose purpose,
    ProcessingBasis basis,
    String legalAuthorityReference,
    Set<String> permittedFields,
    String accountableOwner,
    String retentionPolicyId,
    String noticeVersion,
    Instant reviewedAt,
    boolean approved
) {}
```

Một rule cho `VERIFY_APPLICATION` có thể có các field đã được đánh giá cần thiết. Các thuộc tính `legalAuthorityReference`, `retentionPolicyId`, `noticeVersion` là **tham chiếu** tới quyết định thật, không phải các chuỗi tùy tiện để điền qua bước kiểm tra.

Cần quản trị catalog: quyền sửa, lịch sử phiên bản, ngày hết hiệu lực, người duyệt, tình trạng hiện hành và mối liên hệ với dữ liệu được lưu/tiếp nhận.

### 9.3. DTO yêu cầu có allowlist

```java
import jakarta.validation.constraints.NotBlank;

public record PermitApplicationRequest(
    @NotBlank String procedureCode,
    @NotBlank String applicantName,
    String contactEmail,
    String supportingDocumentReference
) {}
```

Các trường chỉ là ví dụ. Trong hệ thống thật, phải xác minh mỗi trường có bắt buộc theo thủ tục đã được xác lập không; chỉ tham chiếu đến tài liệu thực sự cần và không mặc định lấy toàn bộ dữ liệu định danh.

Khi cần hợp đồng JSON chặt, phải cấu hình xử lý thuộc tính không khai báo theo thiết kế (ví dụ Jackson `FAIL_ON_UNKNOWN_PROPERTIES`) và kiểm thử. DTO không tự làm cho việc thu thập hợp pháp: vẫn cần quyết định về mục đích, dữ liệu tối thiểu, quyền truy cập và hạn lưu.

### 9.4. Đọc hồ sơ: kiểm tra quyền theo người, nhiệm vụ và hồ sơ

```java
import java.util.UUID;

public record ApplicationSummary(
    UUID applicationId,
    String procedureCode,
    String status
) {}

public class ApplicationReadService {
    private final ApplicationRepository applications;
    private final TaskAuthorization taskAuthorization;

    // Constructor lược bớt.
    public ApplicationSummary getAssignedSummary(
        UUID applicationId,
        StaffPrincipal actor
    ) {
        taskAuthorization.requireAssignedToApplication(
            actor, applicationId, ProcessingPurpose.VERIFY_APPLICATION);

        var data = applications.findSummary(applicationId)
            .orElseThrow(ApplicationNotFoundException::new);

        return new ApplicationSummary(
            data.id(), data.procedureCode(), data.status());
    }
}
```

`ApplicationRepository`, `TaskAuthorization`, `StaffPrincipal`, `ApplicationNotFoundException` là các thành phần ứng dụng giả định. Ví dụ nhấn mạnh:

- **Có role `OFFICER` chưa đủ:** phải xác minh cán bộ được phân công nhiệm vụ hoặc có thẩm quyền đối với hồ sơ cụ thể.
- **Có public-task basis chưa đủ:** DTO vẫn chỉ trả những trường cần cho thao tác `getAssignedSummary`.
- **Có quyền xem không đồng nghĩa được xuất toàn bộ:** các thao tác export, in giấy, chia sẻ và thống kê cần cơ chế riêng.
- **Không log nội dung hồ sơ:** event log có thể ghi loại thao tác, mã tương quan đã kiểm soát, kết quả và người thực hiện phù hợp, không ghi nguyên tài liệu.

### 9.5. Chặn truy cập khi quy tắc chưa được duyệt

Một lớp chính sách có thể áp dụng nguyên tắc **fail closed**: hoạt động mới chưa có rule được duyệt thì chưa được bật:

```java
public final class ProcessingGuard {
    private final ProcessingRuleRegistry registry;

    public ProcessingGuard(ProcessingRuleRegistry registry) {
        this.registry = registry;
    }

    public void requireApproved(ProcessingPurpose purpose) {
        ProcessingRule rule = registry.currentRule(purpose)
            .orElseThrow(() -> new IllegalStateException(
                "Processing purpose has no approved rule"));

        if (!rule.approved() || rule.legalAuthorityReference().isBlank()) {
            throw new IllegalStateException(
                "Processing rule is not approved");
        }
    }
}
```

Ví dụ là **một lớp kiểm tra trạng thái quản trị**, không phải máy kiểm định pháp lý. Quy tắc có thể sai, hết hiệu lực hoặc thiếu điều kiện; cần đánh giá chuyên môn và kiểm thử thực tế. Ngoài ra phải bảo đảm guard được gọi ở đúng luồng xử lý và không có pipeline khác đi vòng.

### 9.6. Tối thiểu hóa dữ liệu cho thống kê

Nếu mục đích chỉ là số hồ sơ hoàn tất mỗi tháng và theo mã thủ tục, nên xây truy vấn tổng hợp thay vì xuất từng người:

```sql
-- PostgreSQL, minh họa trên bảng giả định permit_application.
SELECT
    procedure_code,
    DATE_TRUNC('month', completed_at) AS completed_month,
    COUNT(*) AS completed_count
FROM permit_application
WHERE status = 'COMPLETED'
  AND completed_at IS NOT NULL
GROUP BY procedure_code, DATE_TRUNC('month', completed_at);
```

Báo cáo không chứa tên/email người nộp. Nếu nhóm thống kê quá nhỏ hoặc dữ liệu ngoài có thể đối chiếu, số liệu tổng hợp vẫn có thể tạo nguy cơ suy ra một người; cần đánh giá ngưỡng công bố, độ hạt và người nhận.

## 10. Minh bạch khi cá nhân không cần “đồng ý” cho nhiệm vụ bắt buộc

Một trải nghiệm người dùng sai có thể là:

> “Để xử lý hồ sơ theo quy định, bạn bắt buộc đồng ý cho chúng tôi sử dụng dữ liệu cho mọi mục đích hiện tại và tương lai, bao gồm quảng cáo.”

Thông báo như vậy đánh tráo **nhiệm vụ công** với **đồng ý toàn phần**, không giúp người dân hiểu dữ liệu nào là bắt buộc, mục đích nào là tùy chọn.

Cách trình bày theo hướng minh bạch hơn:

> “Thông tin cần thiết trong hồ sơ được xử lý để tiếp nhận, xác minh và giải quyết thủ tục theo nhiệm vụ, thẩm quyền và quy định áp dụng. Chúng tôi giới hạn quyền truy cập cho những người thực hiện nhiệm vụ, chỉ chia sẻ khi có mục đích và điều kiện phù hợp, và lưu giữ theo chính sách đã công bố. Bạn có thể xem hướng dẫn thực hiện các quyền liên quan qua kênh hỗ trợ quyền riêng tư.”

Đây là **đoạn minh họa**, chưa đầy đủ cho một thông báo chính thức. Khi dùng thực tế phải nêu đủ nội dung theo luật áp dụng, bao gồm đầu mối chịu trách nhiệm, căn cứ/thẩm quyền, dữ liệu cụ thể, bên nhận, hạn lưu và quyền khi cần.

### 10.1. Tách mục đích tùy chọn

Nếu cổng dịch vụ công cho phép đăng ký một bản tin cộng đồng không cần thiết cho thủ tục, hãy tách:

- Màn hình thông báo xử lý dữ liệu **để giải quyết hồ sơ**.
- Quy trình đăng ký **bản tin** với mục đích, điều kiện xử lý và lựa chọn phù hợp.
- Cơ chế quản lý và rút lựa chọn bản tin khi áp dụng.
- Hạn lưu và bên nhận độc lập với dữ liệu hồ sơ hành chính.

Không có lý do để từ chối xử lý hồ sơ chỉ vì người dùng không chọn bản tin tùy chọn.

## 11. Quyền của chủ thể dữ liệu khi xử lý vì nhiệm vụ công

Căn cứ nhiệm vụ công **không tự động loại bỏ quyền của chủ thể**. Tuy nhiên, quyền cụ thể, điều kiện thực hiện và ngoại lệ khác nhau giữa các khuôn khổ pháp luật.

| Quyền/vấn đề | Câu hỏi vận hành |
| --- | --- |
| **Được thông tin và minh bạch** | Người dân có được giải thích mục đích, thẩm quyền, bên nhận và lưu giữ theo yêu cầu áp dụng? |
| **Truy cập dữ liệu** | Có quy trình tiếp nhận, xác minh phù hợp và cung cấp thông tin thuộc phạm vi quyền? |
| **Sửa thông tin không chính xác** | Thông tin mới có được cập nhật ở hồ sơ, bản sao và người/bên xử lý liên quan? |
| **Xóa dữ liệu** | Phần nào đã hết mục đích; phần nào phải tiếp tục lưu vì nghĩa vụ hoặc ngoại lệ hợp lệ? |
| **Phản đối hoặc hạn chế xử lý** | Quy định áp dụng có cho phép quyền này trong trường hợp cụ thể không; căn cứ tiếp tục xử lý là gì? |
| **Các quyền liên quan đến quyết định tự động** | Hoạt động có tạo quyết định ảnh hưởng đáng kể; có nghĩa vụ giải thích/đánh giá bổ sung? |
| **Rút đồng ý** | Có mục đích độc lập thật sự dựa vào đồng ý không? Nếu có, rút đồng ý ảnh hưởng luồng nào? |

Trong GDPR, chẳng hạn, quyền **phản đối** theo Điều 21 có thể liên quan đến xử lý dựa trên căn cứ nhiệm vụ công trong các điều kiện quy định; quyền này **không phải nút ngừng mọi xử lý bắt buộc trong mọi tình huống**. Quyền **di chuyển dữ liệu** theo Điều 20 có điều kiện về căn cứ và cách xử lý; không mặc nhiên áp dụng cho mọi hoạt động theo nhiệm vụ công. Trong hệ thống khác, phải xem quy định tương ứng chứ không sao chép nguyên danh sách GDPR.

### 11.1. Ví dụ xử lý yêu cầu xóa hồ sơ

Một người dùng yêu cầu xóa toàn bộ dữ liệu sau khi hồ sơ cấp phép kết thúc.

Quy trình nên:

1. **Xác minh danh tính ở mức phù hợp**, không yêu cầu thêm giấy tờ không cần thiết.
2. **Tra cứu data inventory**: bản ghi ở DB, archive, log, queue, backup, bên nhận nào?
3. **Chia theo mục đích**: hồ sơ xét duyệt, thông báo kết quả, tài khoản đăng nhập, thống kê, chứng từ lưu giữ, các mục đích tùy chọn.
4. **Đánh giá nghĩa vụ và ngoại lệ**: phần nào cần lưu, phần nào có thể xóa hoặc ẩn danh hóa phù hợp; nhờ Legal/Privacy xác nhận điều kiện áp dụng.
5. **Thực hiện và đối soát**: xóa hoặc giới hạn xử lý tại từng kho, đồng bộ với đối tác khi cần.
6. **Phản hồi đúng trạng thái**: dữ liệu đã xóa, phần đang xử lý, phần còn giữ theo căn cứ hợp lệ và cách rà soát tiếp.
7. **Rà soát khi nghĩa vụ hết hiệu lực**: không để dữ liệu nằm vĩnh viễn trong archive vì một nhãn “public task”.

**Cảnh báo:** Không trả “xóa thành công” ngay khi mới đẩy một job vào queue. Ngược lại, cũng không từ chối mọi yêu cầu chỉ bằng câu “đây là dữ liệu của cơ quan nhà nước”. Phải đánh giá theo loại dữ liệu, mục đích và quyền thực tế.

## 12. Thời hạn lưu giữ, archive và legal hold

Một nhiệm vụ công có thể đòi hỏi hồ sơ có khả năng kiểm tra/đối chiếu. Nhưng **cần lưu hồ sơ** không đồng nghĩa **giữ mọi dữ liệu lâu bằng nhau**.

Ví dụ:

| Tập dữ liệu | Nhu cầu đã xác định | Hướng quản trị |
| --- | --- | --- |
| Bản hồ sơ và quyết định chính thức | Giải quyết thủ tục, đáp ứng nghĩa vụ lưu giữ phù hợp | Lưu theo lịch đã được xác minh, bảo toàn tính toàn vẹn |
| Email thông báo trạng thái | Gửi kết quả | Đánh giá thời hạn riêng, tránh giữ nội dung không cần |
| Log lỗi kỹ thuật | Điều tra sự cố và vận hành | Giảm PII, đặt hạn lưu log, quyền truy cập riêng |
| Session/cookie xác thực | Quản lý phiên bảo mật | Thời hạn ngắn theo nhu cầu, hủy khi hết hiệu lực |
| Báo cáo số hồ sơ theo tháng | Thống kê nhiệm vụ | Ưu tiên số liệu tổng hợp, tránh định danh |
| Tệp nháp chưa nộp | Hỗ trợ thao tác của người dùng | Xem thời hạn riêng và cách dọn dẹp |
| Dữ liệu nằm trong legal hold | Bảo toàn chứng cứ vụ việc cụ thể | Phạm vi, phê duyệt, rà soát và giải phóng hold |

**Phân biệt ba khái niệm:**

- **Retention theo nghĩa vụ:** thời hạn cho loại chứng từ theo quy định cụ thể.
- **Legal hold:** tạm dừng xóa/sửa tập chứng cứ thuộc vụ việc có quyết định bảo toàn hợp lệ; không phải lý do giữ tất cả hồ sơ mãi.
- **Backup:** phương tiện phục hồi hệ thống; có vòng đời và hạn chế truy cập riêng, không phải kho hồ sơ dành cho tra cứu.

Sau khi một hold được giải phóng, cần kiểm tra các nghĩa vụ độc lập còn hiệu lực trước khi xóa; giải phóng hold **không tự động đồng nghĩa xóa ngay** hoặc được dùng lại dữ liệu cho mục đích bất kỳ.

## 13. Chia sẻ dữ liệu giữa cơ quan và nhà cung cấp

Nhiệm vụ công thường cần phối hợp nhiều đơn vị. Nhưng **đối tượng nhận** phải được đánh giá, không suy ra rằng hai cơ quan hoặc nhà cung cấp được trao đổi dữ liệu không giới hạn chỉ vì đều làm việc trong khu vực công.

### 13.1. Các câu hỏi với chia sẻ liên cơ quan

1. Cơ sở nào cho phép hoặc yêu cầu chia sẻ tập dữ liệu giữa những đơn vị cụ thể?
2. Bên nhận cần những trường nào và sẽ thực hiện bước nào trong nhiệm vụ?
3. Bên nhận có thẩm quyền hoặc vai trò pháp lý nào, và có được phép dùng tiếp cho mục đích độc lập không?
4. Truyền dữ liệu theo API truy vấn từng hồ sơ có phù hợp hơn xuất toàn bộ danh sách không?
5. Có biện pháp phân quyền, ghi vết, kiểm tra dữ liệu không chính xác và kiểm soát lưu giữ/xóa không?
6. Các quyền và thông báo với người dân được xử lý ra sao khi có nhiều đơn vị?

Một API chỉ cần trả `applicationId`, `eligibilityStatus` và `validUntil` có thể ít xâm lấn hơn việc cung cấp bản chụp hồ sơ gốc, nếu đáp ứng được đúng mục đích và yêu cầu có căn cứ.

### 13.2. Khi nhà cung cấp vận hành hệ thống

Nhà cung cấp cloud, SMS hoặc dịch vụ phần mềm có thể được giao xử lý dữ liệu theo thỏa thuận và chỉ dẫn phù hợp. Việc họ **cung cấp hạ tầng cho nhiệm vụ công không tự động tạo ra thẩm quyền độc lập để dùng dữ liệu người dân**.

Cần xác định vai trò thực tế của các bên (chẳng hạn controller/processor hoặc mô hình tương ứng theo luật), hợp đồng, phạm vi xử lý, quản lý nhà thầu phụ, địa điểm lưu, bảo mật, phản hồi yêu cầu quyền, sự cố, trả lại/xóa dữ liệu khi kết thúc và kiểm tra hiệu quả. Không gửi toàn bộ hồ sơ sang hệ thống quan sát của nhà cung cấp nếu chỉ cần thống kê số request.

## 14. Rủi ro quyền riêng tư đặc thù khi xử lý dữ liệu cho nhiệm vụ công

Hệ thống có thể an toàn trước hacker nhưng vẫn tạo rủi ro quyền riêng tư nếu thiết kế quá rộng.

### 14.1. Thu thập quá mức do thói quen biểu mẫu

Hệ thống yêu cầu số điện thoại, địa chỉ nhà và ảnh định danh trong mọi thủ tục dù một số thủ tục không cần. Cần mapping **từng trường–từng thủ tục**, tránh tái sử dụng một biểu mẫu “đầy đủ cho mọi trường hợp” chỉ để tiện code.

### 14.2. Theo dõi và liên kết dữ liệu nhiều nguồn

Một hệ thống ghép lịch sử truy cập cổng, hồ sơ hành chính, vị trí và hoạt động mạng xã hội để đánh giá người dân có thể tạo nguy cơ theo dõi, suy luận và ảnh hưởng cơ hội. Việc này cần mục đích, thẩm quyền, tính cần và đánh giá tác động riêng; không được suy ra từ thẩm quyền xử lý một hồ sơ đơn lẻ.

### 14.3. Thiên lệch, sai dữ liệu và quyết định bất lợi

Nếu mô hình gắn điểm rủi ro cho hồ sơ tự động đề xuất từ chối một quyền lợi, cần xem xét dữ liệu đầu vào, độ chính xác, khả năng phân biệt đối xử, quyền giải thích hoặc rà soát quyết định, các yêu cầu pháp lý và con người chịu trách nhiệm. Chỉ nói “thuật toán phục vụ nhiệm vụ công” không đủ.

### 14.4. Mất quyền kiểm soát khi không có lựa chọn thực tế

Người dân phải nộp dữ liệu để thực hiện một thủ tục bắt buộc có thể không có cách từ chối như trong một ứng dụng giải trí. Chính vì vậy cần tăng cường **minh bạch, giảm dữ liệu, giới hạn truy cập, giới hạn mục đích và cơ chế khiếu nại/yêu cầu quyền phù hợp** thay vì sử dụng hộp kiểm consent hình thức.

### 14.5. Dữ liệu trẻ em và nhóm dễ bị tổn thương

Các hoạt động trong giáo dục, trợ giúp xã hội hoặc y tế có thể liên quan nhóm người dễ bị tổn thương và thông tin nhạy cảm. Cần đánh giá kỹ khả năng tổn hại nếu công khai nhầm danh sách, dùng sai mục đích hoặc đưa ra quyết định dựa trên hồ sơ không chính xác. Sử dụng dữ liệu tổng hợp và thu hẹp quyền truy cập có thể có giá trị lớn hơn việc chỉ tăng cường mã hóa.

## 15. Khi nào nên thực hiện PIA/DPIA?

**Privacy Impact Assessment (PIA)** và **Data Protection Impact Assessment (DPIA)** là những phương pháp đánh giá rủi ro và tác động đối với cá nhân. Nghĩa vụ cụ thể về ngưỡng kích hoạt, biểu mẫu, thời hạn và các thủ tục khác phụ thuộc pháp luật áp dụng; không phải mọi nhiệm vụ công đều có cùng loại hoặc mức nghĩa vụ đánh giá.

Những thay đổi thường cần xem xét kỹ gồm:

- Mở rộng thu thập hoặc liên kết dữ liệu giữa nhiều cơ quan.
- Xử lý dữ liệu sức khỏe, sinh trắc, vị trí chính xác hoặc dữ liệu nhạy cảm quy mô lớn.
- Dùng phân tích hành vi, chấm điểm hoặc quyết định tự động ảnh hưởng đáng kể đến người dân.
- Chia sẻ hồ sơ với đối tác/nhà cung cấp mới hoặc dịch chuyển nơi xử lý dữ liệu.
- Mở rộng thời hạn lưu hoặc đưa dữ liệu đã có sang mục đích mới.
- Xử lý thông tin của trẻ em hoặc nhóm dễ bị tổn thương với nguy cơ cao.

### 15.1. Hồ sơ đánh giá mẫu

| Thành phần | Nội dung cần ghi |
| --- | --- |
| Nhiệm vụ và cơ sở pháp luật | Mô tả nhiệm vụ/thẩm quyền cụ thể, tài liệu tham chiếu được Legal xác minh |
| Mục đích và dữ liệu | Hoạt động nào, người nào bị ảnh hưởng, trường nào, cách thu và sử dụng |
| Tính cần thiết | Vì sao mỗi loại dữ liệu cần; có giải pháp giảm trường/độ chính xác không |
| Bản đồ xử lý | Nguồn, API, DB, archive, log, backup, bên nhận và nhà cung cấp |
| Rủi ro đối với người dân | Rò rỉ, giám sát, suy luận, sai lệch, phân biệt đối xử, khó thực hiện quyền |
| Biện pháp | Phân quyền, hạn chế mục đích, mã hóa, retention, logging, quyền, kiểm thử |
| Minh bạch | Thông báo, phương thức liên hệ, cơ chế tiếp nhận/sửa/xóa/phản đối khi áp dụng |
| Rủi ro còn lại | Ai phê duyệt, điều kiện triển khai, kế hoạch và thời điểm rà soát |

**Điểm thực hành:** DPIA không chỉ là tài liệu để ký duyệt sau khi sản phẩm hoàn tất. Nên đánh giá sớm để có thể thay đổi thiết kế: bỏ thu GPS, tách quyền xem tài liệu, giảm dữ liệu báo cáo, tách mục đích quảng cáo khỏi hệ thống công vụ trước khi dữ liệu được phát tán.

## 16. Xây hồ sơ quản trị và bằng chứng kiểm chứng

Một data catalog hoặc register of processing activities có thể ghi:

```yaml
processing_activity_id: permit-application-verification
purpose: verify_submitted_application
basis_candidate: public_task
legal_authority_reference: legal-review-required
data_subject_group: applicants
data_categories:
  - application_reference
  - applicant_identification_as_required
  - supporting_documents_as_required
accountable_owner: permitting-department
technical_custodian: public-service-platform
authorized_roles:
  - assigned-case-officer
downstream_recipients:
  - approved-notification-service
retention_policy_reference: approved-permit-records-schedule
privacy_notice_reference: permit-portal-notice-current
privacy_risk_review: pending
approval_status: DRAFT
```

Đây là **metadata ví dụ chưa phê duyệt**, cố ý dùng `legal-review-required`, `pending` và `DRAFT` để không giả vờ xác nhận nghĩa vụ pháp lý. Một hệ thống sản xuất phải liên kết quyết định thật, người duyệt, phiên bản, hạn lưu, hệ thống phụ và kết quả kiểm chứng.

Các bằng chứng nên xem xét: API schema, kiểm thử quyền theo hồ sơ, danh sách trường xuất, kết quả kiểm thử không log dữ liệu, chính sách retention, đối soát bên nhận và thử hành trình yêu cầu quyền. Bản thân audit log có thể chứa định danh cá nhân và phải được quản trị theo mục đích, quyền, hạn lưu riêng.

### 16.1. Kiểm thử tình huống tiêu biểu

| Tình huống | Kết quả mong muốn |
| --- | --- |
| Người ngoài nhiệm vụ gọi API đọc hồ sơ | Không nhận được dữ liệu; lỗi không tiết lộ danh tính người nộp |
| Cán bộ được phân công xem hồ sơ của mình | Chỉ nhận những trường cần cho bước nghiệp vụ |
| API thống kê theo tháng | Trả tổng hợp, không xuất tên/email/ID từng người khi không cần |
| Người dân không chọn bản tin tùy chọn | Thủ tục vẫn xử lý nếu đáp ứng điều kiện; không có luồng tiếp thị |
| Tổ chức đổi mục đích sang phân tích hành vi | Luồng mới bị giữ để rà soát trước khi chạy |
| Hồ sơ hết thời hạn và không có ngoại lệ | Quy trình xóa/giảm dữ liệu được thực thi, có bằng chứng |
| Hồ sơ cần giữ do nghĩa vụ hoặc hold hợp lệ | Chỉ phạm vi cần thiết được bảo toàn; quyền truy cập bị giới hạn |
| Người dân sửa thông tin không chính xác | Các kho/đơn vị liên quan được đồng bộ phù hợp và có phản hồi |
| Restore backup cũ | Kiểm tra áp lại trạng thái xóa và chính sách trước khi đưa hệ thống hoạt động |
| Nhà cung cấp mới nhận dữ liệu | Có đánh giá phạm vi, vai trò, hợp đồng và kiểm soát đầu ra |

## 17. Những sai lầm thường gặp

| Sai lầm | Vì sao chưa đúng? | Cách xử lý |
| --- | --- | --- |
| “Đơn vị là cơ quan công, nên dùng dữ liệu gì cũng được” | Vai trò tổ chức không thay thế thẩm quyền và tính cần của từng hoạt động | Chỉ rõ nhiệm vụ, cơ sở luật, trường và mục đích |
| “Một dự án hữu ích là public task” | Lợi ích xã hội không tự tạo ra thẩm quyền pháp lý | Xác minh nhiệm vụ được giao hoặc xét căn cứ khác |
| “Gắn `PUBLIC_TASK` vào enum là tuân thủ” | Nhãn metadata không chứng minh điều kiện pháp lý | Liên kết hồ sơ phê duyệt và kiểm thử dữ liệu thực tế |
| “Người dân bắt buộc ký consent cho mọi hoạt động” | Có thể thiếu tự nguyện và trộn mục đích | Xác định đúng căn cứ hoạt động bắt buộc; tách mục đích tùy chọn |
| “Nhiệm vụ công miễn nghĩa vụ thông báo” | Bỏ qua quyền và tính minh bạch theo khung áp dụng | Thiết kế notice và kênh quyền phù hợp |
| “Public task cho phép xử lý mọi dữ liệu sức khỏe” | Dữ liệu đặc biệt có thể cần điều kiện riêng | Đánh giá điều kiện bổ sung, rủi ro và DPIA |
| “Cơ quan khác cùng khối nhà nước nên được nhận tất cả” | Chia sẻ vẫn cần mục đích và điều kiện | Chỉ chuyển dữ liệu tối thiểu với kiểm soát |
| “Nộp hồ sơ rồi dữ liệu phải giữ mãi” | Không phân biệt mục đích đã kết thúc và nghĩa vụ còn hiệu lực | Retention schedule, archive có hạn và disposition |
| “Chỉ người tấn công mới tạo privacy risk” | Xử lý quá mức, theo dõi và suy luận vẫn có thể gây hại | Privacy by Design, dữ liệu tối thiểu, PIA/DPIA |
| “Khiếu nại/yêu cầu xóa của người dân đều vô hiệu” | Quyền có phạm vi và ngoại lệ, không mất đi toàn bộ | Tiếp nhận, đánh giá từng nhóm dữ liệu và phản hồi |
| “Hợp đồng với nhà cung cấp chuyển luôn quyền dùng dữ liệu” | Nhà cung cấp không tự có nhiệm vụ và thẩm quyền tương ứng | Xác định vai trò, chỉ dẫn, hợp đồng và kiểm soát |
| “Thống kê đòi hỏi lưu bản ghi định danh suốt nhiều năm” | Nhiều mục tiêu thống kê dùng dữ liệu tổng hợp | Tổng hợp gần nguồn, xem rủi ro tái nhận diện |

## 18. Bài tập tình huống

### Bài tập 1 — Form bắt buộc có thực sự cần consent?

**Bối cảnh:** Một cổng điện tử giải quyết thủ tục đã được giao theo quy định. Trước khi nộp hồ sơ, người dân phải tích ô “Tôi đồng ý cho xử lý mọi dữ liệu cá nhân, bao gồm tiếp thị, phân tích và chia sẻ với các bên liên kết”. Không tích ô thì nút nộp bị vô hiệu hóa.

**Yêu cầu:**

1. Chỉ ra các mục đích bị trộn.
2. Giải thích vì sao không nên coi một checkbox bắt buộc là cơ sở hợp lệ cho mọi hoạt động.
3. Đề xuất cách phân tách phần xử lý phục vụ thủ tục và phần hoạt động tùy chọn.

**Gợi ý:** Cần xác minh nhiệm vụ và căn cứ theo pháp luật áp dụng cho hoạt động giải quyết thủ tục; cung cấp thông báo minh bạch thay vì ép đồng ý hình thức. Tiếp thị và phân tích ngoài nhiệm vụ phải được đánh giá mục đích/căn cứ riêng; nếu là tính năng tùy chọn, không được biến nó thành điều kiện bất hợp lý của thủ tục.

### Bài tập 2 — Khảo sát cộng đồng bằng doanh nghiệp tư nhân

**Bối cảnh:** Một startup tự phát triển ứng dụng hỏi thông tin sức khỏe và vị trí chính xác của người dân để “giúp cộng đồng hiểu tình hình”. Startup muốn đánh dấu mọi trường là `PUBLIC_TASK`.

**Yêu cầu:** Liệt kê dữ kiện cần xác minh trước khi quyết định căn cứ, đề xuất phương án giảm dữ liệu.

**Gợi ý:** Kiểm tra có nhiệm vụ/thẩm quyền được pháp luật xác lập cho tổ chức hoặc hoạt động đó hay không. Nếu không, phải xem các căn cứ khác theo khung áp dụng, cùng điều kiện xử lý dữ liệu nhạy cảm. Cân nhắc khảo sát ẩn danh thực sự, chỉ thu nhóm tuổi và khu vực rộng, không thu tọa độ chính xác, công bố dữ liệu tổng hợp với ngưỡng phù hợp.

### Bài tập 3 — API trả quá nhiều dữ liệu

**Bối cảnh:** Cán bộ cần biết hồ sơ của một người đã được chấp thuận chưa. API trả tên, email, địa chỉ chi tiết, mã giấy tờ, tệp đính kèm và lịch sử hành vi trên cổng.

**Yêu cầu:** Thiết kế response tối thiểu và các lớp kiểm tra quyền.

**Gợi ý:** Nếu nghiệp vụ chỉ cần trạng thái, trả `applicationId`, `status` và thông tin cần thiết khác ở mức tối thiểu; xác minh cán bộ được phân công và mục đích thao tác. API riêng phải được duyệt nếu cần đọc hồ sơ gốc, hạn chế export và ghi log nội dung.

### Bài tập 4 — Chia sẻ liên cơ quan

**Bối cảnh:** Một cơ quan muốn chuyển toàn bộ dữ liệu nộp hồ sơ cho một cơ quan khác để “phòng khi sau này cần đối chiếu”, không xác định trường và bước xử lý cụ thể.

**Yêu cầu:** Xác định các câu hỏi về thẩm quyền, mục đích, tính cần, điều kiện chia sẻ, vòng đời và quyền của chủ thể. Đề xuất giải pháp kỹ thuật.

**Gợi ý:** Phân tích có cơ sở cho việc trao đổi này không; nếu bên nhận chỉ cần xác thực trạng thái, có thể cung cấp API theo từng yêu cầu thay vì xuất toàn bộ dataset, với phân quyền, purpose identifier, audit log tối thiểu và hạn lưu.

### Bài tập 5 — Yêu cầu xóa sau khi kết thúc thủ tục

**Bối cảnh:** Người dân muốn xóa thông tin liên hệ và bản nháp. Hồ sơ đã có quyết định nhưng một số chứng từ phải lưu theo nghĩa vụ cụ thể đã được xác minh.

**Yêu cầu:** Lập bảng phân loại phần có thể xóa, phần cần lưu, phần chờ kiểm tra và cách phản hồi.

**Gợi ý:** Đánh giá riêng bản nháp, thông tin tài khoản, email thông báo, hồ sơ chính thức, log/backup và đối tác. Chỉ giữ những trường trong nghĩa vụ hoặc ngoại lệ hợp lệ; không trả “đã xóa hết” trước khi kiểm tra hệ thống phụ. Rà soát khi thời hạn lưu kết thúc.

### Bài tập 6 — Khi cơ quan áp dụng chấm điểm tự động

**Bối cảnh:** Để hỗ trợ xét hồ sơ, một mô hình sử dụng mã vùng, lịch sử tìm kiếm và dữ liệu từ dịch vụ ngoài để dự đoán “khả năng không đáng tin cậy” của người nộp, gây chậm xét duyệt cho một số nhóm.

**Yêu cầu:** Mô tả các rủi ro không chỉ là bảo mật, những căn cứ và giới hạn cần kiểm tra, và biện pháp bảo vệ.

**Gợi ý:** Xem nhiệm vụ/thẩm quyền, tính cần và mức tương xứng của từng biến, nguy cơ phân biệt đối xử, dữ liệu sai hoặc suy luận thiếu căn cứ, yêu cầu giải thích và rà soát quyết định theo luật áp dụng. Cân nhắc bỏ biến không cần, đánh giá công bằng, PIA/DPIA, kiểm soát con người, kiểm tra nhà cung cấp và cơ chế xử lý yêu cầu/kiến nghị.

## 19. Checklist trước khi xác nhận một hoạt động xử lý vì nhiệm vụ công

- [ ] Đã xác định đúng quốc gia, ngành, pháp luật và vai trò tổ chức áp dụng.
- [ ] Có tài liệu hoặc tham chiếu hợp lệ xác lập **nhiệm vụ/thẩm quyền công** cụ thể.
- [ ] Đã mô tả hoạt động xử lý và mục đích ở mức có thể kiểm chứng.
- [ ] Từng trường dữ liệu và hành động có lập luận **cần thiết**, xem xét phương án ít xâm lấn.
- [ ] Phạm vi dữ liệu, độ chính xác, thời gian và số người truy cập có mức tương xứng với nhiệm vụ.
- [ ] Đã tách mục đích bắt buộc và mục đích tùy chọn, không ép đồng ý cho mọi hoạt động.
- [ ] Đã đánh giá điều kiện riêng nếu có dữ liệu nhạy cảm, trẻ em hoặc quyết định tự động rủi ro cao.
- [ ] Chủ thể có thông báo minh bạch và kênh thực hiện các quyền theo quy định áp dụng.
- [ ] API/JPA/DTO/log/queue/analytics chỉ xử lý dữ liệu theo mục đích và quyền được duyệt.
- [ ] Có kiểm tra quyền **theo hồ sơ/đối tượng**, không chỉ theo vai trò chung.
- [ ] Các cơ quan/nhà cung cấp nhận dữ liệu có mục đích, vai trò, phạm vi và hợp đồng/cơ sở chia sẻ phù hợp.
- [ ] Đã kiểm kê cache, log, backup, archive và các bản sao dữ liệu tại bên nhận.
- [ ] Lịch lưu giữ có mốc, hạn và disposition phù hợp; legal hold/ngoại lệ được quản lý phạm vi và phê duyệt.
- [ ] Đã thiết kế quy trình tiếp nhận, kiểm tra và xử lý yêu cầu truy cập/sửa/xóa/phản đối khi áp dụng.
- [ ] Có PIA/DPIA hoặc đánh giá tương ứng khi luật, mức rủi ro hoặc thay đổi thiết kế yêu cầu.
- [ ] Có accountable owner, đầu mối pháp lý, technical custodian và bằng chứng phê duyệt/rà soát.
- [ ] Không sử dụng enum `PUBLIC_TASK` hoặc nhãn “vì cộng đồng” như bằng chứng pháp lý tự thân.

## 20. Tổng kết

1. **Nhiệm vụ công là một căn cứ xử lý có điều kiện trong những khuôn khổ pháp luật tương ứng**, không phải quyền thu thập và dùng mọi dữ liệu khi tổ chức có tên “cơ quan công” hoặc hoạt động có vẻ hữu ích.
2. **Thẩm quyền, tính cần thiết, mức tương xứng và mục đích cụ thể** là những câu hỏi phải được giải quyết cho từng hoạt động, từng nhóm dữ liệu.
3. **Không mặc định consent cho hoạt động bắt buộc**, nhưng cũng không dùng căn cứ nhiệm vụ công để bao trùm hoạt động tùy chọn như tiếp thị hoặc chia sẻ ngoài phạm vi.
4. **Quyền riêng tư tồn tại suốt vòng đời:** thông báo, truy cập theo nhiệm vụ, chia sẻ có giới hạn, lưu giữ, xóa, xử lý quyền chủ thể và quản trị chứng từ.
5. **Code không tự đưa ra kết luận pháp lý.** Data catalog, DTO, authorization, log, retention job và PIA/DPIA giúp thi hành và chứng minh những quyết định đã được người có thẩm quyền đánh giá.

> **Câu hỏi tự kiểm tra:** “Nhiệm vụ nào được pháp luật áp dụng giao cho chúng ta, và vì sao chính xác *trường dữ liệu này*, *hành động xử lý này*, *người nhận này* và *thời hạn này* là cần thiết, tương xứng để hoàn thành nhiệm vụ ấy?” Nếu chưa trả lời được, không nên chỉ ghi nhãn `PUBLIC_TASK` rồi tiếp tục thu thập hoặc chia sẻ.
