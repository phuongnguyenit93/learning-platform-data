# Xử lý vì lợi ích hợp pháp

> **Chương:** Cơ sở xử lý  
> **Chủ đề:** Khi nào có thể dựa vào lợi ích hợp pháp/chính đáng để xử lý dữ liệu cá nhân, cách đánh giá lợi ích, tính cần thiết và quyền của cá nhân, cùng các yêu cầu minh bạch, giảm thu thập, chia sẻ, lưu giữ, xóa và quản trị rủi ro.
>
> **Phạm vi pháp lý:** Bài học dùng căn cứ **legitimate interests** tại **Điều 6(1)(f) GDPR** của Liên minh châu Âu làm ví dụ có cấu trúc. **Không áp dụng máy móc** căn cứ này cho Việt Nam hoặc các quốc gia khác. Pháp luật Việt Nam có hệ thống điều kiện xử lý riêng, được đối chiếu ở mục 3.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vì sao **“tổ chức có lợi ích”** chưa đồng nghĩa với **“được phép xử lý dữ liệu cá nhân”**.
2. Phân biệt **căn cứ lợi ích hợp pháp** với sự đồng ý, thực hiện hợp đồng, nghĩa vụ pháp lý, lợi ích sống còn và nhiệm vụ công trong những hệ thống pháp luật có các căn cứ này.
3. Thực hiện **đánh giá lợi ích hợp pháp (Legitimate Interests Assessment — LIA)** theo ba điều kiện tích lũy: lợi ích hợp pháp, tính cần thiết và cân bằng với quyền/lợi ích của cá nhân.
4. Nhận diện sự khác nhau giữa **Điều 6(1)(f) GDPR** và các **trường hợp xử lý không cần sự đồng ý theo Điều 19 Luật Bảo vệ dữ liệu cá nhân Việt Nam số 91/2025/QH15**.
5. Chuyển kết quả đánh giá thành yêu cầu **Privacy by Design**, dữ liệu tối thiểu, thông báo minh bạch, quyền phản đối, hạn chế chia sẻ và quản lý thời hạn lưu giữ/xóa.
6. Biết khi nào cần xem xét thêm **PIA/DPIA**, điều kiện xử lý dữ liệu nhạy cảm, quy tắc về marketing/cookie, nhà cung cấp và chuyển dữ liệu.
7. Đánh giá một tình huống hệ thống phần mềm và giải thích có căn cứ vì sao nên chấp thuận có điều kiện, đổi thiết kế hoặc dừng một hoạt động xử lý.

## 1. Vấn đề mở đầu: “Chúng ta cần dữ liệu để bảo vệ dịch vụ”

Một nền tảng học trực tuyến phát hiện hàng loạt lượt đăng nhập đáng ngờ. Đội an ninh đề xuất lưu các tín hiệu đăng nhập, địa chỉ IP, mốc thời gian và kết quả kiểm tra rủi ro để phát hiện tấn công. Đồng thời, nhóm marketing muốn dùng chính lịch sử đăng nhập đó để dự đoán thời điểm người học dễ mua khóa học và gửi quảng cáo cá nhân hóa.

Hai nhóm đều có thể nói rằng việc xử lý mang lại **lợi ích cho doanh nghiệp**. Nhưng hai đề xuất khác nhau rõ rệt:

- **Phát hiện lạm dụng tài khoản:** có thể có lợi ích cụ thể trong việc bảo vệ người học và hệ thống, với phạm vi dữ liệu được chứng minh là cần thiết.
- **Tiếp thị từ log an ninh:** mục đích mới, ít được người học dự đoán hơn, tạo khả năng theo dõi hành vi sâu và có thể cần điều kiện xử lý khác.

Không thể kết luận đề xuất đầu tiên luôn hợp lệ hoặc đề xuất thứ hai luôn bị cấm nếu chưa biết luật áp dụng, mức dữ liệu, thời hạn, bối cảnh và các biện pháp bảo vệ. Cũng không thể kết luận chỉ từ việc **HTTPS đã bật**, **cơ sở dữ liệu đã mã hóa** hoặc **người dùng có tài khoản**.

> **Nguyên tắc:** Lợi ích chính đáng của tổ chức là một yếu tố cần xem xét; quyền, tự do và lợi ích của cá nhân cũng phải được bảo vệ. Căn cứ xử lý chỉ hợp lệ khi **tất cả điều kiện của pháp luật áp dụng** được đáp ứng trước khi bắt đầu xử lý.

Một thiết kế có trách nhiệm bắt đầu bằng câu hỏi “Có cần xử lý dữ liệu cá nhân này để đạt mục đích không?”, trước khi đặt câu hỏi “Nên lưu nó ở bảng nào?”.

## 2. “Lợi ích hợp pháp” nghĩa là gì?

Trong ngữ cảnh GDPR, **legitimate interests** là một trong các căn cứ cho phép bên kiểm soát xử lý dữ liệu cá nhân theo Điều 6(1)(f), khi việc xử lý **cần thiết cho lợi ích hợp pháp của bên kiểm soát hoặc một bên thứ ba**, trừ khi lợi ích hoặc quyền và tự do cơ bản của chủ thể dữ liệu được ưu tiên hơn.

Lợi ích được viện dẫn cần **hợp pháp, cụ thể, hiện hữu và thực chất**, có thể mô tả rõ; không thể chỉ là một mong muốn mơ hồ hoặc hoạt động trái pháp luật. Lợi ích này có thể là lợi ích thương mại, an ninh, vận hành hoặc bảo vệ người dùng, tùy bối cảnh. Nhưng **không lợi ích nào được tự động chấp thuận** chỉ vì thường thấy trong doanh nghiệp.

Ví dụ về các **ứng viên để đánh giá**, không phải trường hợp được phép mặc định:

| Lợi ích được nêu | Mục đích có thể diễn đạt cụ thể | Điều phải chứng minh thêm |
| --- | --- | --- |
| Phát hiện gian lận | Phân tích các lần đăng nhập bất thường nhằm chặn chiếm đoạt tài khoản | Dữ liệu nào thật sự cần, giữ bao lâu, ảnh hưởng và biện pháp giảm thiểu. |
| Bảo vệ hệ thống | Lưu các tín hiệu tối thiểu để điều tra hành vi tấn công vào API | Phạm vi log, quyền xem, loại dữ liệu, mục đích sử dụng lại. |
| Vận hành dịch vụ | Phân tích lỗi thất bại khi tải bài học để giảm gián đoạn | Có thể dùng thống kê ít định danh hơn không? |
| Bảo vệ quyền của bên thứ ba | Điều tra một khiếu nại lạm dụng cụ thể | Có bằng chứng sự việc, phạm vi cần thiết, hạn lưu và luật áp dụng không? |
| Tiếp thị | Gửi đề xuất khóa học liên quan | Có phù hợp kỳ vọng, quy định truyền thông điện tử, quyền phản đối và điều kiện xử lý không? |
| Phát triển tính năng | Xem mẫu sử dụng để cải thiện điều hướng sản phẩm | Có cần lịch sử mức cá nhân hay chỉ tổng số theo màn hình? |

Không được viết “business interest” vào một cấu hình rồi coi việc xử lý là hợp lệ. Cần ghi **đúng hoạt động**, **lợi ích được bảo vệ**, **người hưởng lợi**, **dữ liệu cần thiết** và **hệ quả với cá nhân**.

## 3. Phạm vi pháp lý: GDPR và Việt Nam không dùng cùng một công thức

### 3.1. Trường hợp GDPR áp dụng

GDPR Điều 6(1) đưa ra sáu căn cứ cho xử lý dữ liệu cá nhân, trong đó có **lợi ích hợp pháp** tại điểm (f). Điều 6(1)(f) yêu cầu đồng thời ba điều kiện: **có lợi ích hợp pháp; xử lý là cần thiết; quyền và tự do của cá nhân không được ưu tiên hơn lợi ích đó**.

Một lưu ý quan trọng: **cơ quan công quyền không được dựa vào điểm (f) khi thực hiện nhiệm vụ của mình**; việc xử lý cho nhiệm vụ công cần được xem xét theo căn cứ phù hợp khác. Ngoài ra, dữ liệu thuộc các nhóm đặc biệt theo GDPR có thể cần thỏa **điều kiện bổ sung tại Điều 9**, không chỉ Điều 6(1)(f).

**GDPR có các căn cứ khác.** Không nên “đổi” từ một cơ sở xử lý không đáp ứng yêu cầu sang lợi ích hợp pháp chỉ vì tiện triển khai. Cơ sở phải được chọn và ghi nhận phù hợp với mục đích, bối cảnh và dữ liệu **trước khi xử lý**. Đồng thời, lợi ích hợp pháp không chỉ là “căn cứ cuối cùng” để dùng khi không còn lựa chọn nào khác.

### 3.2. Trường hợp pháp luật Việt Nam áp dụng

**Luật Bảo vệ dữ liệu cá nhân số 91/2025/QH15**, có hiệu lực từ **ngày 01/01/2026**, quy định về sự đồng ý và các **trường hợp xử lý không cần sự đồng ý**.

Đặc biệt, **Điều 19** liệt kê những nhóm trường hợp cụ thể, gồm việc cần thiết để bảo vệ các quyền/lợi ích được nêu trong những hoàn cảnh luật quy định, xử lý tình huống khẩn cấp hoặc phòng chống hành vi vi phạm, thực hiện một số chức năng nhà nước, thực hiện thỏa thuận của chủ thể dữ liệu và những trường hợp khác theo luật. Đối với nhánh bảo vệ quyền/lợi ích trước hành vi xâm phạm tại điểm a khoản 1, luật có yêu cầu **chứng minh trường hợp áp dụng**.

**Không đồng nhất** cụm “lợi ích chính đáng” trong một trường hợp cụ thể của Điều 19 với căn cứ **legitimate interests** rộng hơn của Điều 6(1)(f) GDPR. Ví dụ, tổ chức nói “quảng cáo giúp tăng doanh thu” không tự chứng minh thuộc ngoại lệ không cần đồng ý ở Việt Nam.

Một dịch vụ phục vụ cả người dùng Việt Nam và châu Âu có thể phải đánh giá nhiều chế độ pháp lý đồng thời. Bộ phận pháp lý/quyền riêng tư cần xác định phạm vi áp dụng, loại dữ liệu, căn cứ hoặc trường hợp ngoại lệ cụ thể, nội dung thông báo, yêu cầu chứng minh và quy trình thực hiện quyền. **Mẫu LIA theo GDPR không thay thế đánh giá pháp luật Việt Nam.**

### 3.3. Bảng đối chiếu mục đích học tập

| Nội dung | GDPR Điều 6(1)(f) | Luật BVDLCN Việt Nam số 91/2025/QH15 |
| --- | --- | --- |
| Cách tiếp cận | Căn cứ “legitimate interests” với ba điều kiện tích lũy. | Sự đồng ý theo Điều 9 và các trường hợp không cần sự đồng ý được quy định cụ thể, trong đó có Điều 19. |
| Lợi ích của doanh nghiệp | Có thể là đối tượng đánh giá nếu hợp pháp, cần thiết và vượt qua phép cân bằng. | Không tồn tại quyền chung được suy ra từ câu “doanh nghiệp có lợi ích”; phải xác định trường hợp luật cho phép. |
| Vai trò của đánh giá lợi ích | LIA ghi nhận điều kiện lợi ích, tính cần thiết và cân bằng theo GDPR. | Cần chứng minh điều kiện của ngoại lệ cụ thể và áp dụng cơ chế quản trị/giám sát theo luật Việt Nam; LIA chỉ có thể hỗ trợ phân tích nội bộ. |
| Quyền của cá nhân | Ví dụ quyền phản đối theo Điều 21 GDPR. | Quyền và điều kiện thực hiện được quy định bởi Luật Việt Nam cùng các quy định liên quan. |
| Kết luận triển khai | Phải đạt toàn bộ điều kiện GDPR và các luật chuyên biệt liên quan. | Phải đạt quy định Việt Nam tương ứng và các nghĩa vụ bổ sung, không dùng nguyên kết luận GDPR. |

Phần còn lại của bài giới thiệu **phương pháp LIA theo GDPR** như một kỹ năng phân tích có cấu trúc, đồng thời chỉ ra điểm cần kiểm tra lại khi triển khai ở khu vực pháp lý khác.

## 4. Ba điều kiện tích lũy của legitimate interests

Theo cách tiếp cận tại Điều 6(1)(f) GDPR và hướng dẫn của European Data Protection Board (EDPB), ba điều kiện đều phải đạt:

1. **Purpose test — Kiểm tra lợi ích/mục đích:** có lợi ích hợp pháp rõ ràng, hiện hữu, thực chất của bên kiểm soát hoặc bên thứ ba không?
2. **Necessity test — Kiểm tra tính cần thiết:** xử lý những dữ liệu này theo cách này có thực sự cần để đạt lợi ích đó không; có giải pháp ít xâm phạm hơn mà vẫn hiệu quả tương đương một cách hợp lý không?
3. **Balancing test — Kiểm tra cân bằng:** lợi ích của bên kiểm soát/bên thứ ba có bị quyền, tự do và lợi ích của cá nhân lấn át hay không, đặc biệt với dữ liệu trẻ em?

Không được chỉ thực hiện bước 3 nếu bước 1 hay 2 không đạt. Không có công thức số học tự động “điểm doanh thu lớn hơn điểm rủi ro thì được xử lý”.

~~~mermaid
flowchart TD
  A["Đề xuất xử lý dữ liệu cá nhân"] --> J{"Luật áp dụng có căn cứ<br/>legitimate interests phù hợp?"}
  J -->|"Không / chưa xác định"| L["Xác minh căn cứ hoặc<br/>ngoại lệ theo luật áp dụng"]
  J -->|"Có"| P{"1. Lợi ích hợp pháp,<br/>cụ thể, hiện hữu?"}
  P -->|"Không"| X["Không dựa vào căn cứ này"]
  P -->|"Có"| N{"2. Xử lý dữ liệu cá nhân<br/>thực sự cần thiết?"}
  N -->|"Không"| R["Dùng phương án ít<br/>xâm phạm hơn"]
  N -->|"Có"| B{"3. Quyền và lợi ích của cá nhân<br/>có được ưu tiên hơn không?"}
  B -->|"Có"| X
  B -->|"Chưa đủ thông tin"| V["Đánh giá lại/thiết kế lại,<br/>tham vấn chuyên trách"]
  B -->|"Không, sau đánh giá"| C["Ghi LIA; kiểm tra minh bạch,<br/>quyền, bảo mật, lưu giữ và luật khác"]
  C --> D["Triển khai có kiểm soát,<br/>giám sát và đánh giá lại"]
~~~

Sơ đồ mô tả quá trình ra quyết định **khi GDPR áp dụng**. Các nhánh “không” không có nghĩa tự động được chọn một căn cứ thay thế; căn cứ khác phải được kiểm tra độc lập.

## 5. Bước 1 — Purpose test: lợi ích được nêu có thực sự hợp pháp?

### 5.1. Đặt tên đúng cho lợi ích

Hãy mô tả lợi ích bằng câu có thể kiểm chứng:

- **Quá rộng:** “Bảo vệ hoạt động của công ty”.
- **Cụ thể hơn:** “Phát hiện các chuỗi đăng nhập thất bại bất thường nhằm ngăn chiếm đoạt tài khoản người học”.
- **Quá rộng:** “Tối ưu kinh doanh”.
- **Cụ thể hơn:** “Đo tỷ lệ lỗi khi xác nhận đăng ký khóa học để giảm việc mất đăng ký do lỗi ứng dụng”.

Một lợi ích cần **hiện hữu, thực chất và hợp pháp**, không chỉ là giả định có thể có ích trong tương lai. Cần nêu ai hưởng lợi: người học, dịch vụ, bên kiểm soát, bên thứ ba hay cộng đồng.

### 5.2. Phân biệt lợi ích, mục đích và cách xử lý

| Thành phần | Ví dụ |
| --- | --- |
| **Lợi ích** | Bảo vệ tài khoản người học khỏi đăng nhập trái phép. |
| **Mục đích xử lý** | Phát hiện dấu hiệu đăng nhập tự động bất thường để chủ động khóa/thách thức phiên nghi vấn. |
| **Hoạt động xử lý** | Thu thập loại sự kiện, thời điểm, địa chỉ nguồn, mã tài khoản; tính tín hiệu rủi ro trong khoảng thời gian giới hạn. |
| **Kết quả được dùng** | Đưa ra cảnh báo hoặc yêu cầu xác thực bổ sung theo ngưỡng đã được đánh giá. |

Một lợi ích có thể có nhiều cách thực hiện. Chính cách thực hiện cụ thể mới là đối tượng kiểm tra tính cần thiết và cân bằng.

### 5.3. Câu hỏi cần có trong hồ sơ

- Lợi ích này hợp pháp theo luật liên quan không?
- Có bằng chứng nhu cầu hiện tại không (sự cố, yêu cầu vận hành, tiêu chí đo)?
- Lợi ích có liên quan trực tiếp đến hoạt động xử lý được đề xuất không?
- Nếu là lợi ích của **bên thứ ba**, bên đó là ai và có cơ sở rõ ràng cho việc nhận dữ liệu không?
- Mục đích có được nêu đủ cụ thể để cá nhân hiểu không?
- Có đang che mục đích phụ như quảng cáo, huấn luyện mô hình hoặc chia sẻ cho đối tác không?

Không đạt bước này thì không nên mở pipeline chỉ vì người đề xuất có quyền kỹ thuật truy vấn dữ liệu.

## 6. Bước 2 — Necessity test: dữ liệu này có thật sự cần không?

**Cần thiết** là điều kiện chặt hơn “hữu ích”, “thuận tiện” hoặc “có thể giúp một chút”. Phải so sánh mục đích với phương án **ít xâm phạm hơn mà vẫn đạt lợi ích một cách hiệu quả hợp lý**.

### 6.1. Ba lớp cần thiết

1. **Cần xử lý dữ liệu cá nhân không?** Một phép thống kê ở mức nhóm, dữ liệu giả hoặc quy tắc không cần định danh có đủ không?
2. **Cần từng trường cụ thể không?** Có phải cần email, IP, lịch sử địa điểm, ID thiết bị, thời gian đến mili giây...?
3. **Cần phạm vi, tần suất và thời gian giữ như thế không?** Có cần thu liên tục, chia sẻ cho nhiều service hoặc lưu 24 tháng?

Ví dụ, hệ thống cần phát hiện tấn công đoán mật khẩu:

| Phương án | Đánh giá sơ bộ |
| --- | --- |
| Lưu mọi request body, token, mật khẩu và hành trình người dùng | Quá rộng, có thể tạo rủi ro mới; chưa chứng minh cần cho mục đích. |
| Dùng số lần thất bại theo phiên/tài khoản và tín hiệu nguồn trong thời hạn giới hạn | Có thể phù hợp hơn; vẫn cần kiểm tra mức chính xác và hạn lưu. |
| Chỉ lưu tổng số thất bại toàn hệ thống | Ít chi tiết hơn nhưng có thể không đủ để phát hiện việc nhắm vào từng tài khoản; cần thử hiệu quả. |
| Phân tích tại gateway và chỉ gửi cảnh báo tối thiểu tới hệ thống vận hành | Có thể giảm luồng dữ liệu chi tiết sang nhiều dịch vụ. |

Nếu biện pháp ít xâm phạm vẫn hiệu quả tương đương một cách hợp lý, cần ưu tiên nó. Không thể viện dẫn lợi ích hợp pháp để bảo vệ một thiết kế thu thập thừa.

### 6.2. Ràng buộc kỹ thuật vẫn phải được cân nhắc

Có trường hợp cần độ chính xác cao cho điều tra gian lận, xử lý khiếu nại hoặc khôi phục bảo mật. Khi đó, giới hạn phạm vi bằng **quyền riêng, thời hạn lưu ngắn hợp lý, phân vùng kho, hạn truy cập, ghi log phù hợp và đánh giá lại**.

Mục đích “để sau này dùng được” không đủ để giữ mọi dữ liệu vô thời hạn. Nếu mục đích mở rộng, cần một lần đánh giá mới theo quy định áp dụng.

## 7. Bước 3 — Balancing test: cân bằng quyền và lợi ích của cá nhân

Đây là bước dễ bị làm sơ sài nhất. Không thể chỉ lấy **lợi ích của tổ chức** trừ **chi phí tuân thủ**. Trọng tâm là **tác động đến quyền, tự do và lợi ích của chủ thể dữ liệu** khi hoạt động xử lý diễn ra đúng như thiết kế.

### 7.1. Yếu tố cần xem

| Yếu tố | Câu hỏi đánh giá |
| --- | --- |
| **Bản chất dữ liệu** | Định danh trực tiếp/gián tiếp, hành vi, tài chính, sức khỏe, vị trí, dữ liệu nhạy cảm hoặc dẫn xuất? |
| **Nguồn và bối cảnh thu thập** | Người dùng chủ động cung cấp cho mục đích nào? Quan hệ giữa họ và tổ chức ra sao? |
| **Kỳ vọng hợp lý** | Trong bối cảnh đó, người dùng có thể hợp lý dự đoán việc xử lý này không? |
| **Quy mô và mức xâm phạm** | Thu theo sự kiện hay liên tục; dữ liệu thô hay tổng hợp; ít hay nhiều người; có ghép nhiều nguồn không? |
| **Tác động nếu dùng đúng thiết kế** | Có theo dõi quá mức, nhắm mục tiêu gây tổn hại, đánh giá sai, phân biệt đối xử hoặc từ chối cơ hội không? |
| **Người chịu ảnh hưởng** | Có trẻ em hoặc nhóm dễ bị tổn thương không? Có chênh lệch quyền lực khiến cá nhân khó kiểm soát không? |
| **Bên nhận và điều kiện sử dụng** | Có mở quyền nội bộ, cung cấp cho nhà xử lý/đối tác, chuyển vùng hoặc sử dụng lại không? |
| **Bảo đảm bổ sung** | Có giảm dữ liệu, hạn lưu, tách mục đích, mã hóa, phân quyền, minh bạch, quyền phản đối và khả năng sửa sai không? |

**Kỳ vọng hợp lý không phải là “người dùng đã đọc chính sách dài 40 trang”.** Cần xem bối cảnh thực tế: người học dùng ứng dụng để hoàn thành bài học có hợp lý dự đoán rằng lịch sử đọc sẽ bị dùng để xếp hạng tín nhiệm hoặc bán cho nhà quảng cáo hay không?

### 7.2. Đánh giá hậu quả theo người bị ảnh hưởng

Ví dụ hệ thống phát hiện truy cập đáng ngờ có thể tạm yêu cầu người dùng xác thực bổ sung. Cần cân nhắc kết quả sai khiến người dùng bị khóa tài khoản, cách khiếu nại/mở khóa, độ chính xác của tín hiệu và thời gian lưu dấu vết.

Ví dụ mô hình dự đoán “học viên có nguy cơ bỏ học” có thể hữu ích cho cố vấn, nhưng nếu dùng để từ chối học bổng hoặc gắn nhãn lâu dài thì tác động rất khác. **Cùng dữ liệu, cùng mô hình, kết quả dùng khác nhau có thể tạo đánh giá cân bằng khác nhau.**

### 7.3. Biện pháp giảm thiểu không hợp thức hóa mọi trường hợp

Mã hóa, RBAC và logging có thể giảm nguy cơ lộ hoặc lạm dụng. Chúng **không tự loại bỏ tác động của việc chính tổ chức thu thập và dùng dữ liệu sai mục đích**. Có những hoạt động phải đổi phạm vi hoặc không triển khai dù hệ thống an toàn về kỹ thuật.

### 7.4. Kết luận sau cân bằng

Một LIA có thể kết luận:

- **Đạt điều kiện sau giảm thiểu:** cần tài liệu hóa biện pháp bắt buộc và người chịu trách nhiệm.
- **Chưa thể kết luận:** thiếu thông tin về dữ liệu, bối cảnh, trẻ em, hậu quả hoặc nhà cung cấp.
- **Không đạt:** quyền/lợi ích của cá nhân được ưu tiên hơn; không dựa vào căn cứ này để xử lý theo phương án đề xuất.

Không nên biến LIA thành phép chấm điểm do một người tự đặt ngưỡng rồi cho kết quả “PASS” mặc định.

## 8. Mẫu đánh giá LIA xuyên suốt: log phòng chống đăng nhập bất thường

Giả sử `Account Service` muốn lưu tín hiệu đăng nhập phục vụ phát hiện credential stuffing và chiếm đoạt tài khoản. Phần này **minh họa cách lập hồ sơ khi GDPR áp dụng**, chưa phải phê duyệt pháp lý thực tế.

### 8.1. Mô tả hoạt động

| Trường | Mô tả minh họa |
| --- | --- |
| Mục đích | Phát hiện và ngăn các chuỗi đăng nhập bất thường nhằm bảo vệ tài khoản người học. |
| Lợi ích viện dẫn | Giảm chiếm đoạt tài khoản và tác hại đối với người dùng/hệ thống. |
| Chủ thể dữ liệu | Người học, người đăng nhập; có thể bao gồm người dùng trẻ tuổi nếu dịch vụ phục vụ nhóm này. |
| Dữ liệu dự kiến | Mã tài khoản, loại sự kiện, timestamp cần thiết, tín hiệu địa chỉ IP/thiết bị ở mức được chứng minh cần. |
| Nơi xử lý | Authentication gateway và hệ thống phát hiện gian lận có quyền riêng. |
| Đầu ra | Tín hiệu rủi ro, cảnh báo hoặc yêu cầu xác thực bổ sung. |
| Bên nhận | Chỉ nhân sự/dịch vụ bảo mật được phép; nhà cung cấp bên ngoài nếu đã đánh giá. |
| Lưu giữ | Thời hạn cụ thể xác định theo mục đích điều tra và nghĩa vụ phù hợp; không mặc định vô thời hạn. |

### 8.2. Ba bài kiểm tra

**Purpose test:** lợi ích bảo vệ tài khoản là mục tiêu cụ thể. Cần chứng minh nguy cơ thực tế và việc xử lý nhắm vào nguy cơ đó.

**Necessity test:** trước hết thử giới hạn tốc độ, thống kê theo phiên, tín hiệu thất bại và cửa sổ thời gian cần thiết. Nếu phải dùng IP hoặc dấu hiệu thiết bị để phát hiện tấn công phân tán, phải ghi rõ lý do từng trường, khả năng giảm độ chính xác và thời gian cần lưu. Không ghi password, token hoặc toàn bộ request body.

**Balancing test:** log có thể bị dùng để theo dõi hoạt động; cảnh báo sai có thể khóa nhầm người học. Giảm thiểu bằng quyền truy cập hạn chế, thời hạn giữ xác định, kênh khôi phục tài khoản, giám sát tỷ lệ báo sai, dữ liệu không sử dụng cho quảng cáo và thông báo minh bạch.

### 8.3. Điều kiện đưa vào thiết kế

- Chỉ nhận sự kiện cần cho phát hiện lạm dụng; không xuất log bảo mật cho marketing.
- Lưu tín hiệu chi tiết trong kho chuyên trách, tách với kho phân tích sản phẩm.
- Thiết lập retention theo mục đích đã xác định, chủ sở hữu và cơ chế dọn dữ liệu.
- Kiểm tra mọi consumer của topic/log, bao gồm retry, DLQ, APM và nhà xử lý.
- Giải thích hoạt động xử lý, quyền và cách liên hệ theo yêu cầu pháp luật áp dụng.
- Có quy trình xem xét phản đối/giới hạn khi áp dụng, cùng biện pháp không làm suy yếu khả năng phòng vệ cần thiết một cách không có kiểm soát.
- Đánh giá lại nếu bổ sung tín hiệu vị trí, sinh trắc, hành vi chi tiết, nhà cung cấp hoặc mô hình chấm điểm mới.

**Kết quả mẫu:** “Có thể tiếp tục đánh giá trên cơ sở LIA khi GDPR áp dụng, với điều kiện chứng minh tính cần thiết, cân bằng và hoàn tất kiểm soát”. Đây **không phải** kết luận rằng dự án cụ thể đã có căn cứ hợp pháp.

## 9. Các trường hợp dễ hiểu sai

### 9.1. “Phòng chống gian lận” không phải giấy phép ghi mọi thứ

Lợi ích giảm gian lận có thể hợp pháp, nhưng không có nghĩa cần thu GPS liên tục, lịch sử mọi cú nhấp hoặc nội dung tin nhắn riêng tư. Phải xác định **kiểu gian lận**, **tín hiệu thực sự giúp phát hiện** và **mức ít xâm phạm**.

### 9.2. “Cải thiện sản phẩm” phải mô tả thành hoạt động cụ thể

Có khác biệt giữa “đếm lỗi tải video theo thiết bị” và “xây hồ sơ hành vi chi tiết để đo mức độ tập trung của từng người”. Cái sau có thể phát sinh nguy cơ giám sát và suy luận lớn hơn, cần đánh giá riêng.

### 9.3. Direct marketing có quy tắc riêng

Trong bối cảnh GDPR, lợi ích hợp pháp **có thể được xem xét** cho một số hoạt động tiếp thị trực tiếp, nhưng không tự động hợp lệ. Phải kiểm tra tính cần thiết, cân bằng, kỳ vọng, nguồn dữ liệu và luật chuyên ngành như quy định về truyền thông điện tử/cookie khi áp dụng.

Theo **Điều 21(2)–(3) GDPR**, khi cá nhân phản đối xử lý cho **tiếp thị trực tiếp**, dữ liệu của họ **không tiếp tục được xử lý cho mục đích tiếp thị đó**, bao gồm lập hồ sơ liên quan. Đây là quy tắc đặc thù cần phân biệt với phản đối một số hoạt động khác theo Điều 21(1).

Vì vậy, một luồng marketing không thể chỉ lưu trạng thái “có LIA” rồi bỏ qua danh sách người phản đối, cơ chế ngừng gửi, nhà cung cấp nhận dữ liệu và các lựa chọn khác mà luật chuyên ngành yêu cầu.

### 9.4. Dữ liệu trẻ em và nhóm dễ bị tổn thương

Cân bằng cần đặc biệt chú ý đến **trẻ em** theo Điều 6(1)(f) GDPR. Trong ứng dụng học tập dành cho trẻ, việc đo hành vi, suy luận năng lực, xếp hạng hoặc tiếp thị có thể gây tác động lớn hơn người dùng trưởng thành. Thiết kế cần giảm dữ liệu, hạn chế lập hồ sơ và xác định các điều kiện pháp lý bổ sung.

### 9.5. Dữ liệu nhạy cảm và quyết định tự động

Nếu dữ liệu thuộc nhóm đặc biệt theo GDPR, **Điều 9 có điều kiện riêng** ngoài căn cứ tại Điều 6. Việc dựa vào lợi ích hợp pháp không tự đủ cho xử lý dữ liệu sức khỏe, sinh trắc học dùng để nhận diện duy nhất cá nhân và các nhóm dữ liệu được luật quy định.

Khi dữ liệu dùng để ra quyết định tự động có tác động pháp lý hoặc tác động tương tự đáng kể, cần xem xét các quy tắc riêng như Điều 22 GDPR khi áp dụng, cùng chất lượng, giải thích và khả năng thực hiện quyền.

### 9.6. Lợi ích của bên thứ ba

Điều 6(1)(f) có thể đề cập lợi ích của bên thứ ba, nhưng không đồng nghĩa được chuyển dữ liệu cho bất kỳ đối tác nào có nhu cầu. Phải xác định **bên thứ ba là ai, lợi ích gì, vì sao cần dữ liệu, tác động đến cá nhân và yêu cầu riêng về chia sẻ/chuyển dữ liệu**.

## 10. Minh bạch và quyền phản đối

Nếu GDPR áp dụng và bên kiểm soát dựa vào Điều 6(1)(f), người dùng phải được cung cấp thông tin thích hợp về **lợi ích hợp pháp được theo đuổi**, cùng mục đích, loại dữ liệu và các thông tin bắt buộc khác theo điều kiện áp dụng.

### 10.1. Thông báo cần có ý nghĩa

**Quá mơ hồ:** “Chúng tôi xử lý dữ liệu vì lợi ích hợp pháp để cải thiện dịch vụ”.

**Rõ hơn:** “Chúng tôi sử dụng các sự kiện đăng nhập thất bại, thời điểm và tín hiệu nguồn cần thiết để phát hiện truy cập đáng ngờ, bảo vệ tài khoản và điều tra sự cố. Dữ liệu chỉ được bộ phận bảo mật được cấp quyền truy cập và được giữ theo thời hạn đã xác định cho mục đích này”.

Nội dung công bố thực tế phải đúng với triển khai, căn cứ được áp dụng và chi tiết bắt buộc theo luật. Không tự đưa một thông báo chung chung lên giao diện để thay cho LIA.

### 10.2. Quyền phản đối theo GDPR

Theo **Điều 21(1) GDPR**, khi xử lý dựa trên Điều 6(1)(f), người có dữ liệu có quyền phản đối vì lý do liên quan đến hoàn cảnh riêng của họ; bên kiểm soát phải dừng xử lý, trừ khi chứng minh được căn cứ hợp pháp cấp thiết vượt trội so với quyền/lợi ích của cá nhân hoặc cần để xác lập, thực hiện hay bảo vệ yêu cầu pháp lý.

Theo **Điều 21(2)–(3)**, phản đối **tiếp thị trực tiếp** có cơ chế mạnh hơn: khi đã phản đối, không tiếp tục xử lý cho mục đích tiếp thị đó. Quyền phản đối cần được thông báo rõ ràng theo quy định, và hệ thống phải thực hiện thật ở các luồng liên quan.

**Đừng đánh đồng** quyền phản đối của GDPR với quyền rút sự đồng ý. Đây là hai cơ chế khác nhau, gắn với các căn cứ khác nhau và điều kiện xử lý khác nhau.

### 10.3. Quy trình trong phần mềm

~~~mermaid
sequenceDiagram
  participant U as Người dùng
  participant P as Privacy Request Service
  participant D as Data Owner
  participant S as Security/Operations
  participant V as Nhà xử lý liên quan
  U->>P: Phản đối xử lý và nêu bối cảnh nếu cần
  P->>P: Xác minh, phân loại mục đích và cơ sở xử lý
  P->>D: Xác định loại phản đối và phạm vi dữ liệu
  D->>S: Kiểm tra điều kiện, quyền và ngoại lệ theo luật
  alt Tiếp thị trực tiếp trong phạm vi GDPR
    D->>V: Dừng xử lý cho mục đích tiếp thị
    D->>D: Dừng job và hạn chế sử dụng cho tiếp thị
  else Phản đối xử lý dựa trên điểm f trong bối cảnh khác
    D->>D: Đánh giá căn cứ cấp thiết hoặc yêu cầu pháp lý
    D->>V: Đồng bộ kết quả và biện pháp thích hợp
  end
  D-->>P: Kết quả, lý do và ngoại lệ phù hợp
  P-->>U: Phản hồi theo quy trình và thời hạn áp dụng
~~~

Sơ đồ minh họa, không khẳng định mọi yêu cầu đều buộc xóa toàn bộ tài khoản. Một thông tin có thể được dùng cho nhiều mục đích có căn cứ khác nhau; khi dừng một mục đích phải kiểm soát dữ liệu tương ứng và đánh giá việc giữ cho mục đích độc lập, nếu có.

## 11. Từ LIA sang Privacy by Design

LIA là **hồ sơ quyết định**, còn hệ thống phải thực hiện các giới hạn được duyệt qua kiến trúc, code và vận hành.

### 11.1. Kiểm soát theo mục đích, không chỉ theo bảng dữ liệu

~~~mermaid
flowchart LR
    U["Người học"] --> GW["API Gateway"]
    GW --> ACC["Account Service"]
    ACC --> DB[("Tài khoản / dữ liệu cần thiết")]
    ACC --> SEC["Security Event Processor"]
    SEC --> LOG[("Kho tín hiệu bảo mật<br/>quyền riêng / TTL")]
    ACC --> ANA["Analytics Processor<br/>trường đã giảm"]
    ANA --> WH[("Kho báo cáo tổng hợp")]
    ACC -. "Không tự động được phép" .-> MKT["Marketing Processor"]
    PR["Privacy Controls<br/>mục đích / quyền / LIA"] --> SEC
    PR --> ANA
    PR --> MKT
    DEL["Data Subject Request Workflow"] --> LOG
    DEL --> WH
    DEL --> DB
~~~

Một service có quyền đọc database vì nhiệm vụ vận hành **không tự có quyền** tái sử dụng dữ liệu cho marketing, huấn luyện mô hình hoặc cung cấp cho đối tác. Data map phải ghi rõ luồng, mục đích, các trường và bên nhận.

### 11.2. Yêu cầu thiết kế có thể kiểm thử

| Lớp | Kiểm soát gợi ý | Bằng chứng kiểm thử |
| --- | --- | --- |
| Product | Mục đích rõ; định nghĩa trường/tính năng; thông báo phù hợp | Acceptance criteria, nội dung thông báo được duyệt |
| Data contract | Allowlist trường theo mục đích, phân loại ID/dữ liệu nhạy cảm | Schema review, kiểm tra payload |
| Backend | Quyền theo service identity và tác vụ; kiểm tra tài nguyên ở server | Test quyền và truy cập chéo |
| Event bus | Consumer được duyệt; tránh phát toàn profile; TTL topic/DLQ | Danh mục consumer, cấu hình và log vận hành |
| Observability | Không log token, mật khẩu, request body nhạy cảm; hạn quyền | Kiểm tra mẫu log và cấu hình |
| Analytics | Giảm độ chi tiết, nhóm phù hợp, hạn xuất dữ liệu thô | Test bộ lọc, xuất CSV và phép suy luận |
| Nhà cung cấp | Giới hạn payload, mục đích, thời hạn, nơi xử lý, quyền dữ liệu | Hồ sơ vendor, hợp đồng và đánh giá bảo vệ |
| Retention | Hạn lưu theo tập/mục đích; dọn cache, log, warehouse và backup | Báo cáo tác vụ xóa, đối soát khi restore |
| Rights | Nhận, phân loại, thực hiện và phản hồi yêu cầu | Kết quả thực thi ở các service/bên nhận |

### 11.3. Ví dụ metadata của một hoạt động xử lý

~~~yaml
processing_activity: suspicious_login_detection
controller_owner: security_product_owner
applicable_jurisdictions:
  - requires_legal_review

data_subjects:
  - account_holders

data_elements:
  - account_reference
  - failed_login_event_type
  - required_event_timestamp
  - security_relevant_source_signal

purpose: detect_and_prevent_account_takeover
legal_basis:
  gdpr_candidate: legitimate_interests_article_6_1_f
  gdpr_lia_reference: pending_approved_assessment
  vietnam_basis: separately_assess_applicable_law
  additional_laws: check_as_applicable

necessity:
  field_level_review: required
  less_intrusive_alternatives: document_and_test
  disallowed_fields:
    - raw_password
    - authentication_token
    - unrelated_learning_history

balancing:
  reasonable_expectations: assess
  vulnerable_subjects: assess
  harms_and_safeguards: document

sharing:
  authorized_recipients:
    - security_incident_team
  external_processor: requires_separate_review

retention:
  security_event_policy: approved_policy_required
  backups_and_derived_copies: inventory_and_control

data_subject_rights:
  objection_intake: required_if_applicable
  disposition: assess_and_record

governance:
  approver: privacy_and_accountable_owner
  review_triggers:
    - new_data_field
    - new_consumer
    - new_purpose
    - new_vendor
    - longer_retention
    - changed_risk_profile
~~~

Đây là **mẫu tài liệu thiết kế**, không phải cơ chế tự động xác nhận căn cứ pháp lý. Giá trị `pending_approved_assessment` và `approved_policy_required` cần có hồ sơ và quyết định thực tế trước triển khai.

### 11.4. Mã giả về kiểm soát

~~~text
function processSecuritySignal(request, data):
    requireAuthenticatedService(request.caller)
    requireAuthorizedPurpose(request.caller, "account_security")

    policy = getApprovedProcessingPolicy("suspicious_login_detection")
    if policy is missing or expired:
        return DENY_AND_ESCALATE

    if not processingConditionsAllow(data.subject, policy):
        return DENY_AND_ESCALATE

    signal = selectOnlyApprovedFields(data, policy)
    recordSecurityEvent(signal, policy.retentionRule)
    return OK
~~~

Mã giả chỉ biểu thị nguyên tắc. `purpose` do client truyền không được tin một cách mù quáng; phải ràng buộc với service identity, workflow, quyền thực tế và hồ sơ được phê duyệt. Cơ sở pháp lý cũng không thể được đánh giá chỉ bằng một cờ boolean.

## 12. Lưu giữ và xóa: lợi ích đã kết thúc thì sao?

Một lợi ích đã được đánh giá không cho phép giữ dữ liệu vô thời hạn. Đối với từng hoạt động xử lý, cần xác định:

1. **Sự kiện bắt đầu lưu:** khi nào và vì sao dữ liệu được tạo.
2. **Mục đích đang phục vụ:** hoạt động bảo vệ hoặc vận hành cụ thể.
3. **Tiêu chí/thời hạn kết thúc:** điều kiện nào chứng minh dữ liệu không còn cần.
4. **Ngoại lệ hợp lệ:** nghĩa vụ giữ theo luật hoặc yêu cầu pháp lý cần giải quyết, với phạm vi hạn chế.
5. **Đích xóa/ẩn danh:** DB, log, cache, queue, DLQ, analytics, search, export, backup và nhà xử lý.
6. **Bằng chứng xử lý:** kết quả các tác vụ, lỗi, retry và giải trình phần còn được giữ.

Ví dụ, lịch sử sự kiện phục vụ điều tra đăng nhập bất thường có thể có một hạn giữ riêng đã được phê duyệt; dashboard tổng hợp không cần sao chép toàn bộ lịch sử đó. Khi phát hiện nhu cầu kéo dài hạn, cần đánh giá lại mục đích, tính cần thiết và tác động.

**Soft delete** chỉ đánh dấu trạng thái và thường chưa giải quyết việc kết thúc lưu trữ. Backup có thể có cơ chế hết hạn khác bản ghi hoạt động; khi khôi phục từ snapshot cũ phải đối soát để không vô tình tái đưa dữ liệu đã được xóa hoặc hạn chế xử lý hợp lệ vào luồng sản phẩm.

## 13. LIA không thay thế DPIA/PIA hoặc đánh giá pháp luật khác

**LIA** giải quyết câu hỏi hẹp: trong ngữ cảnh GDPR, ba điều kiện để dùng căn cứ **legitimate interests** có được đáp ứng không?

**PIA/DPIA** xem xét rộng hơn tác động của việc xử lý đối với cá nhân, tính cần thiết/tương xứng và các biện pháp giảm rủi ro; **DPIA có thể bắt buộc** trong trường hợp có nguy cơ cao theo pháp luật áp dụng. Một LIA tốt có thể là đầu vào của DPIA, nhưng **LIA PASS không có nghĩa DPIA PASS hoặc không cần DPIA**.

| Kiểm tra | Câu hỏi | Kết quả |
| --- | --- | --- |
| **Đánh giá căn cứ xử lý** | Có điều kiện pháp lý phù hợp cho hoạt động không? | Căn cứ/ngoại lệ rõ và được lập hồ sơ. |
| **LIA theo GDPR** | Lợi ích, tính cần thiết và cân bằng có đạt không? | Kết luận ba điều kiện và biện pháp bắt buộc. |
| **PIA/DPIA** | Hậu quả của toàn bộ hoạt động với cá nhân là gì? Có rủi ro cao không? | Biện pháp giảm tác động, rủi ro còn lại và trách nhiệm. |
| **Threat modeling security** | Hacker, nội gián, lỗi quyền hoặc gián đoạn có thể gây sự cố gì? | Kiểm soát xác thực, mã hóa, phân quyền và phản ứng. |
| **Đánh giá chia sẻ/chuyển dữ liệu** | Bên nhận, vị trí và luật liên quan cho phép hay cần điều kiện nào? | Phạm vi, hợp đồng, bảo vệ và nghĩa vụ bổ sung. |

Một dự án xây hồ sơ hành vi người học quy mô lớn có thể đạt kết quả bảo mật kỹ thuật nhưng vẫn cần đánh giá sâu về kỳ vọng, hậu quả, độ chính xác và quyền của cá nhân. Nếu rủi ro còn lớn, giải pháp có thể là giảm phạm vi, đổi thiết kế hoặc không triển khai.

## 14. Hồ sơ đánh giá hoàn chỉnh nên ghi những gì?

Một **LIA record** hữu ích cho kỹ sư, Product và người kiểm tra sau này có thể gồm:

| Mục | Nội dung cần ghi |
| --- | --- |
| ID và phiên bản | Mã hoạt động, ngày, bản mô tả thay đổi và chủ sở hữu. |
| Phạm vi pháp lý | Khu vực pháp lý nào áp dụng, vì sao có thể xem xét Điều 6(1)(f) hoặc căn cứ khác. |
| Lợi ích | Mục đích cụ thể; lợi ích của ai; bằng chứng nhu cầu hiện tại. |
| Hoạt động xử lý | Nguồn, loại dữ liệu, người có dữ liệu, kỹ thuật biến đổi, đầu ra và người nhận. |
| Tính cần thiết | Lý do từng trường và tần suất; phương án ít xâm phạm được so sánh, kết quả thử. |
| Cân bằng | Kỳ vọng hợp lý, đặc điểm đối tượng, tác động, quyền, tự do, biện pháp giảm rủi ro. |
| Dữ liệu nhạy cảm/trẻ em | Điều kiện bổ sung và phân tích chuyên biệt nếu liên quan. |
| Minh bạch và quyền | Nội dung thông báo, kênh tiếp nhận phản đối, quy trình thực thi và thời hạn áp dụng. |
| Chia sẻ và nơi lưu | Mỗi service, vendor, bản sao, vùng xử lý, retention, cơ chế xóa. |
| Kết luận | Có đạt ba điều kiện không; những việc phải hoàn tất trước triển khai; rủi ro còn lại. |
| Phê duyệt | Người chịu trách nhiệm, ý kiến Privacy/Legal và điều kiện theo dõi. |
| Thay đổi cần review lại | Mục đích mới, trường mới, tăng độ chi tiết, dữ liệu trẻ em, vendor mới, lưu lâu hơn. |

**Minh họa cách ghi một quyết định:** “Chỉ triển khai luồng phát hiện đăng nhập đáng ngờ sau khi đã giới hạn dữ liệu vào sự kiện thất bại và tín hiệu nguồn cần thiết, tách khỏi marketing, đặt retention và hoàn thành đánh giá LIA/luật áp dụng. Bất kỳ thay đổi nào về mục đích, mức chi tiết hoặc bên nhận phải được đánh giá lại.”

Không dùng mô tả trên như văn bản phê duyệt cho hệ thống thực tế; hồ sơ phải được điền và xác nhận bởi người có trách nhiệm.

## 15. Anti-pattern: những ngộ nhận cần tránh

| Ngộ nhận | Vì sao sai | Cách sửa |
| --- | --- | --- |
| “Cứ có lợi ích kinh doanh là legitimate interests.” | Lợi ích phải hợp pháp, cụ thể, cần thiết và vượt qua cân bằng. | Viết LIA đầy đủ theo luật áp dụng. |
| “Người dùng không phản đối nên mặc nhiên đồng ý.” | Im lặng không tự tạo sự đồng ý; quyền phản đối là cơ chế khác. | Xác định căn cứ riêng và thực hiện nghĩa vụ minh bạch/quyền. |
| “Mã hóa dữ liệu là đủ.” | Bảo mật không chứng minh mục đích và tính cần thiết. | Kiểm tra từng trường, thời hạn, bên nhận và tác động. |
| “Không cần LIA nếu mục đích là phòng gian lận.” | Không mục đích thông thường nào tự động đạt ba điều kiện. | Đánh giá loại gian lận, biện pháp ít dữ liệu hơn và hậu quả. |
| “LIA dùng được ở mọi quốc gia.” | Hệ thống căn cứ xử lý khác nhau. | Xác định luật áp dụng, đặc biệt phân biệt GDPR và Việt Nam. |
| “Có LIA thì không cần hỏi người dùng điều gì.” | Còn nghĩa vụ thông báo, quyền phản đối và luật chuyên ngành. | Thiết kế giao diện, kênh yêu cầu và kiểm soát thực tế. |
| “LIA cho cả database, muốn dùng mục đích nào cũng được.” | Đánh giá phải gắn với hoạt động, mục đích và mức xử lý cụ thể. | Tạo hồ sơ theo luồng và review khi thay mục đích. |
| “Được xử lý log an ninh thì cũng được dùng cho marketing.” | Mục đích và tác động thay đổi đáng kể. | Phân tách luồng; đánh giá mới trước khi tái sử dụng. |
| “Dữ liệu băm không còn là dữ liệu cá nhân.” | Mã băm có thể liên kết hoặc suy ra danh tính. | Đánh giá khả năng nhận diện lại trong bối cảnh. |
| “Dữ liệu trẻ em cũng cân bằng giống người lớn.” | Có yêu cầu và mức bảo vệ riêng, quyền trẻ em được chú trọng. | Đánh giá nhóm dễ bị tổn thương và giới hạn xử lý. |
| “Chỉ cần luật cho phép, không cần retention.” | Hợp lệ về căn cứ không loại bỏ giới hạn lưu trữ. | Có chính sách giữ và xóa các bản sao. |

## 16. Bài tập tình huống: ba mục đích, một tập dữ liệu

**Bối cảnh:** nền tảng quản lý khóa học đã thu thập `account_id`, `login_at`, `ip_source`, `lesson_progress` và `email` cho các chức năng vận hành. Nhóm Product đề xuất thêm ba luồng:

- **Luồng A:** phát hiện đăng nhập bất thường để hạn chế chiếm đoạt tài khoản, dựa trên các sự kiện thất bại trong cửa sổ ngắn.
- **Luồng B:** gửi email quảng cáo khóa học của đối tác dựa trên từng lần người học đăng nhập.
- **Luồng C:** công bố tỷ lệ lỗi đăng nhập theo tháng và nhóm thiết bị, không cần thông tin mức cá nhân.

### 16.1. Câu hỏi cho người học

1. Mỗi luồng có **lợi ích** và **mục đích cụ thể** gì?
2. Trong bối cảnh GDPR, luồng nào có thể được **đem ra đánh giá** theo Điều 6(1)(f)? Có luồng nào tự động đạt không?
3. Vì sao luồng B không thể mặc nhiên dựa vào lợi ích bảo mật của luồng A?
4. Luồng C có thể tính từ tín hiệu ít định danh hơn không? Có khả năng tái nhận diện qua nhóm quá nhỏ không?
5. Nếu người học phản đối tiếp thị trực tiếp theo Điều 21 GDPR, hệ thống cần xử lý những đích nào?
6. Nếu triển khai ở Việt Nam, vì sao không thể dùng một LIA GDPR thay kết luận về Điều 19 Luật BVDLCN?
7. Những tình huống nào đòi hỏi đánh giá tác động và rà soát dữ liệu trẻ em, nhà cung cấp ngoài, log/backup?
8. Nếu nhóm muốn giữ raw log hai năm, cần chứng minh gì về sự cần thiết, cân bằng, mục đích và thời gian giữ?

### 16.2. Gợi ý giải quyết

**Luồng A:** mục đích chống chiếm đoạt tài khoản cụ thể và có thể là ứng viên đánh giá legitimate interests khi GDPR áp dụng. Phải chứng minh từng trường cần thiết, hậu quả khóa nhầm, quyền, thông báo và giới hạn retention. Ở Việt Nam, xem điều kiện pháp luật Việt Nam, không suy từ LIA.

**Luồng B:** mục đích tiếp thị khác với bảo vệ tài khoản; người học có thể không dự đoán việc dùng IP/giờ đăng nhập cho nhắm quảng cáo. Phải đánh giá căn cứ, bối cảnh, tính cần thiết, luật chuyên ngành và quyền. Khi cá nhân phản đối tiếp thị trực tiếp trong phạm vi GDPR, phải ngừng xử lý cho mục đích đó, kể cả phối hợp nhà cung cấp liên quan.

**Luồng C:** có thể dùng thống kê số sự kiện lỗi theo tháng ở vùng kiểm soát rồi xuất báo cáo tổng hợp, hạn chế bản ghi cá nhân ở đích. Tuy nhiên, số đếm nhóm nhỏ hoặc nhiều bộ lọc có thể làm lộ thông tin; cần kiểm tra nguy cơ tái nhận diện và điều kiện xử lý phù hợp.

**Luồng dữ liệu cần lập bản đồ:** Account/Login Service, Gateway, log/trace, Security Analytics, Event Broker, DLQ, Marketing Service, nhà cung cấp email, dashboard, warehouse, backup và các bản xuất CSV. Gắn mỗi nơi nhận với mục đích và thời hạn xử lý.

**Kết luận học tập:** không có “một lần phê duyệt cho mọi luồng”. Lợi ích, tính cần thiết, hậu quả và điều kiện pháp lý phải được xem theo **từng hoạt động và từng mục đích**.

## 17. Checklist trước khi triển khai xử lý vì lợi ích hợp pháp

### Phạm vi pháp lý và lợi ích

- [ ] Đã xác định luật áp dụng và cơ sở/ngoại lệ thực sự có thể dùng; **không mặc định GDPR áp dụng tại Việt Nam**.
- [ ] Với GDPR, đã mô tả rõ lợi ích hợp pháp, người hưởng lợi, mục đích cụ thể và bằng chứng nhu cầu hiện tại.
- [ ] Đã xét liệu hoạt động thuộc một căn cứ khác hoặc bị giới hạn bởi quy tắc riêng về cơ quan công quyền, dữ liệu đặc biệt, trẻ em, marketing hay không.
- [ ] Đã kiểm tra luật truyền thông điện tử/cookie và điều kiện khác nếu hoạt động liên quan.

### Tính cần thiết và cân bằng

- [ ] Đã chứng minh cần xử lý dữ liệu cá nhân, từng trường, tần suất và thời gian giữ.
- [ ] Đã so sánh cách ít xâm phạm hơn: không thu thập, tổng hợp, làm thô, xử lý tại nguồn hoặc giảm bản sao.
- [ ] Đã phân tích kỳ vọng hợp lý của cá nhân trong bối cảnh thu thập.
- [ ] Đã xem tác động đối với trẻ em, nhóm dễ tổn thương, quyết định tự động và sai lệch mô hình.
- [ ] Đã đánh giá biện pháp giảm rủi ro, rủi ro còn lại và kết luận ba điều kiện LIA nếu dùng điểm (f).

### Hệ thống và vận hành

- [ ] Mục đích, trường và bên nhận đã thể hiện trong data map, hợp đồng API/event và quyền hệ thống.
- [ ] Thông báo quyền riêng tư phản ánh đúng hoạt động xử lý và lợi ích được viện dẫn khi luật yêu cầu.
- [ ] Có kênh và quy trình phản đối/giới hạn phù hợp; đặc biệt ngừng xử lý tiếp thị trực tiếp sau phản đối khi GDPR áp dụng.
- [ ] Có retention, xóa/ẩn danh, kiểm soát log, cache, analytics, backup và bên xử lý liên quan.
- [ ] Đã đánh giá tác động PIA/DPIA và nghĩa vụ chia sẻ/chuyển dữ liệu nếu cần.
- [ ] Đã ghi quyết định, người phê duyệt, điều kiện phát hành và trigger đánh giá lại khi có thay đổi.

## Tài liệu tham khảo và đối chiếu pháp lý

- **GDPR — Quy định (EU) 2016/679:** [Điều 5, Điều 6, Điều 9, Điều 13–14, Điều 21 và các điều liên quan](https://eur-lex.europa.eu/eli/reg/2016/679/oj/eng/). Điều 6(1)(f) là căn cứ legitimate interests; Điều 21 quy định quyền phản đối.
- **European Data Protection Board (EDPB):** [Guidelines 1/2024 on processing of personal data based on Article 6(1)(f) GDPR — bản 2.0, thông tin cập nhật 10/11/2026](https://www.edpb.europa.eu/documents/guideline/guidelines-12024-on-processing-of-personal-data-based-on-article-61f-gdpr_en). Hướng dẫn nhấn mạnh ba điều kiện tích lũy, đánh giá trước khi xử lý và ghi hồ sơ.
- **Việt Nam:** [Luật Bảo vệ dữ liệu cá nhân số 91/2025/QH15 — Công báo Chính phủ](https://congbao.chinhphu.vn/tai-ve-van-ban-so-91-2025-qh15-45578-57730?format=pdf), đặc biệt Điều 9 và Điều 19. [Giới thiệu chính thức về các trường hợp không cần sự đồng ý](https://xaydungchinhsach.chinhphu.vn/cac-truong-hop-xu-ly-du-lieu-ca-nhan-khong-can-su-dong-y-cua-chu-the-du-lieu-119250725163811636.htm).
- Việc áp dụng thực tế còn phụ thuộc quy định chi tiết, pháp luật chuyên ngành, thời điểm xử lý, loại dữ liệu, chủ thể và nơi xử lý; cần kiểm tra văn bản và hướng dẫn có hiệu lực tại thời điểm triển khai.

## Ghi nhớ

**“Có lợi ích hợp pháp” không đồng nghĩa “được phép xử lý dữ liệu cá nhân”.** Khi GDPR áp dụng, tổ chức phải chứng minh đồng thời **lợi ích hợp pháp cụ thể, tính cần thiết của việc xử lý và kết quả cân bằng không để quyền/lợi ích của cá nhân được ưu tiên hơn**, đồng thời thực hiện minh bạch, quyền và các nghĩa vụ liên quan. Với Việt Nam, phải áp dụng **những trường hợp và điều kiện thực tế của pháp luật Việt Nam**, không sao chép căn cứ GDPR. Một thiết kế Privacy by Design tốt biến đánh giá đó thành dữ liệu tối thiểu, quyền truy cập theo mục đích, luồng chia sẻ được kiểm soát, thời hạn lưu giữ/xóa rõ ràng và khả năng giải trình trong toàn bộ vòng đời dữ liệu cá nhân.
