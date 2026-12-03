# Impact đối với an toàn

Một sự cố an toàn thông tin không chỉ làm lộ dữ liệu hoặc khiến hệ thống ngừng hoạt động. Trong một số môi trường, thông tin và công nghệ trực tiếp hỗ trợ các hoạt động có liên quan đến con người, thiết bị vật lý và môi trường. Dữ liệu điều khiển sai có thể làm thiết bị vận hành ngoài giới hạn; hệ thống giám sát không sẵn sàng có thể khiến nhân viên không nhận được cảnh báo; thông tin y tế không chính xác có thể dẫn đến quyết định chăm sóc sai. Vì vậy, khi đánh giá tác động của rủi ro, tổ chức cần xem xét liệu một sự kiện an toàn thông tin có thể gây nguy hiểm cho sức khỏe, tính mạng hoặc điều kiện làm việc an toàn hay không.

**Impact đối với an toàn (safety impact)** là hậu quả đối với con người hoặc điều kiện an toàn vật lý có thể phát sinh khi một sự kiện ảnh hưởng đến thông tin, hệ thống, quy trình hoặc dịch vụ. Tác động này có thể trực tiếp hoặc gián tiếp, tức thời hoặc xuất hiện sau một khoảng thời gian. Nó cần được đánh giá cùng các tác động về vận hành, tài chính, pháp lý, quyền riêng tư và uy tín.

Trong module **SECURITY_GOVERNANCE_RISK**, người học tiếp cận quản trị rủi ro an toàn thông tin từ nhận diện tài sản, xác định khẩu vị rủi ro, đánh giá tác động, lựa chọn biện pháp ứng phó đến theo dõi rủi ro còn lại. Khi xem xét impact đối với an toàn, người đánh giá cần hiểu hoạt động nào có thể ảnh hưởng đến con người, thông tin hoặc điều khiển nào hỗ trợ hoạt động đó, hậu quả đáng tin cậy có thể xảy ra và chuyên gia nào cần tham gia. Kết quả giúp tổ chức ưu tiên đúng rủi ro, xác định ngưỡng không chấp nhận và thiết kế biện pháp bảo vệ phù hợp.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích safety impact và phân biệt với tác động đến an toàn thông tin theo nghĩa bảo mật dữ liệu.
- Nhận diện các đường tác động từ sự cố thông tin hoặc công nghệ đến sức khỏe, tính mạng và điều kiện an toàn vật lý.
- Xác định tài sản, quy trình, con người và bối cảnh có thể chịu tác động.
- Đánh giá mức độ nghiêm trọng của hậu quả an toàn mà không nhầm lẫn với khả năng xảy ra.
- Phân tích tác động trực tiếp, gián tiếp, tức thời, kéo dài và tác động dây chuyền.
- Phối hợp với chuyên gia an toàn, vận hành, y tế, kỹ thuật và ứng phó khẩn cấp để xác minh kịch bản.
- Ghi nhận giả định, bằng chứng, biện pháp bảo vệ và rủi ro còn lại trong hồ sơ rủi ro.

## 1. Safety impact là gì?

Trong quản trị rủi ro, **safety** thường đề cập đến việc bảo vệ con người khỏi thương tích, bệnh tật, tử vong và những điều kiện làm việc hoặc môi trường có thể gây hại. **Safety impact** mô tả mức độ hậu quả đối với con người hoặc điều kiện an toàn nếu một kịch bản rủi ro xảy ra.

Ví dụ về tác động đối với an toàn:

- Nhân viên bị thương do hệ thống điều khiển máy móc nhận lệnh sai.
- Bệnh nhân bị chậm hoặc nhận sai can thiệp do hồ sơ y tế hoặc hệ thống hỗ trợ lâm sàng không chính xác.
- Người vận hành không nhận được cảnh báo nguy hiểm vì hệ thống giám sát bị gián đoạn.
- Nhân viên ứng cứu không thể tiếp cận thông tin cần thiết trong tình huống khẩn cấp.
- Một hệ thống kiểm soát ra vào hoặc cảnh báo tòa nhà bị vô hiệu hóa, làm tăng nguy cơ xâm nhập hoặc sơ tán không an toàn.
- Sự cố môi trường hoặc công nghiệp gây phơi nhiễm hóa chất, nhiệt, áp suất hoặc nguồn năng lượng nguy hiểm.

Không phải mọi sự cố an toàn thông tin đều có tác động an toàn vật lý. Một email lừa đảo có thể chỉ gây mất thời gian xử lý; nhưng nếu tài khoản bị chiếm quyền thuộc hệ thống điều khiển một quy trình nguy hiểm, hậu quả có thể khác hẳn. Đánh giá phải dựa trên bối cảnh, đường tác động và hậu quả có thể xảy ra, không suy luận rằng mọi sự cố mạng đều đe dọa tính mạng.

### Safety khác security

Hai khái niệm có liên quan nhưng trả lời những câu hỏi khác nhau:

- **Safety (an toàn):** hệ thống hoặc hoạt động có thể gây thương tích, bệnh tật, tử vong hay điều kiện nguy hiểm không?
- **Security (an ninh/bảo mật):** hệ thống, thông tin và tài sản có thể bị truy cập, sử dụng, tiết lộ, sửa đổi hoặc phá hoại trái phép không?

Security incident có thể tạo ra safety impact nếu nó làm suy giảm một chức năng bảo vệ, thay đổi điều khiển hoặc khiến con người không nhận được thông tin đúng lúc. Ngược lại, một tai nạn có thể xảy ra do lỗi thiết kế hoặc vận hành mà không có hành vi tấn công hay vi phạm an toàn thông tin.

### Safety impact khác impact đối với CIA

Tính bí mật, toàn vẹn và sẵn sàng (CIA) mô tả các thuộc tính an toàn thông tin. Safety impact mô tả hậu quả đối với con người và điều kiện vật lý. Hai nhóm có thể liên hệ:

| Thuộc tính thông tin | Sự suy giảm có thể dẫn đến safety impact như thế nào? |
|---|---|
| Bí mật (Confidentiality) | Tiết lộ thông tin vị trí, lịch trình, thông tin cá nhân hoặc cấu hình an ninh có thể làm tăng nguy cơ gây hại cho con người |
| Toàn vẹn (Integrity) | Dữ liệu, lệnh hoặc thông số sai có thể dẫn đến quyết định hoặc vận hành không an toàn |
| Sẵn sàng (Availability) | Mất cảnh báo, hồ sơ, liên lạc hoặc chức năng điều khiển có thể làm chậm phản ứng và tăng mức độ nguy hiểm |

Không nên gộp safety impact vào điểm CIA mà không giải thích. Tổ chức cần ghi nhận riêng hậu quả đối với con người để không bị che khuất bởi điểm số kỹ thuật hoặc tài chính.

## 2. Vì sao phải đánh giá tác động đối với an toàn?

### Bảo vệ tính mạng và sức khỏe

Một số dịch vụ và hệ thống hỗ trợ trực tiếp quyết định liên quan đến sức khỏe hoặc vận hành thiết bị. Tác động có thể bao gồm thương tích, phơi nhiễm, suy giảm sức khỏe, tử vong hoặc chậm tiếp cận hỗ trợ khẩn cấp. Đây là những hậu quả cần được xem xét rõ ràng ngay từ giai đoạn nhận diện và đánh giá rủi ro.

### Nhận diện hậu quả ngoài phạm vi CNTT

Nhóm công nghệ thường mô tả sự cố bằng trạng thái máy chủ, mạng, ứng dụng hoặc dữ liệu. Nhóm vận hành và chuyên gia an toàn có thể nhìn thấy hệ quả thực tế: thiết bị không dừng đúng lúc, nhân viên không nhận được cảnh báo hoặc quy trình khẩn cấp mất thông tin. Đánh giá safety impact kết nối hai góc nhìn này.

### Thiết lập ưu tiên và ngưỡng quyết định

Rủi ro có khả năng gây thương tích nghiêm trọng hoặc tử vong thường cần mức ưu tiên rất cao, ngay cả khi xác suất ước tính thấp hoặc tổn thất tài chính không lớn. Tổ chức cần xác định ngưỡng không chấp nhận, điều kiện dừng hoạt động, tuyến leo thang và cấp có thẩm quyền quyết định.

### Hỗ trợ thiết kế và kiểm tra kiểm soát

Khi đã xác định đường tác động, tổ chức có thể đánh giá các lớp bảo vệ như liên động an toàn, cảnh báo độc lập, kiểm soát truy cập, xác minh thay đổi, chế độ vận hành an toàn, quy trình thủ công dự phòng và diễn tập. Cần kiểm tra các lớp này hoạt động trong điều kiện thực tế và không cùng phụ thuộc vào một điểm lỗi.

### Đáp ứng trách nhiệm và nghĩa vụ

Tùy ngành và khu vực, tổ chức có thể chịu các yêu cầu về an toàn lao động, an toàn sản phẩm, an toàn y tế, môi trường, phòng cháy chữa cháy hoặc vận hành công trình. Việc đánh giá tác động cần được phối hợp với chuyên gia và bộ phận pháp chế để xác định nghĩa vụ thực tế, không tự suy diễn từ một nhãn phân loại.

## 3. Những bối cảnh có thể phát sinh safety impact

Safety impact cần được xem xét khi thông tin hoặc công nghệ hỗ trợ một hoạt động có khả năng ảnh hưởng đến con người hoặc môi trường vật lý.

| Bối cảnh | Tài sản hoặc chức năng liên quan | Ví dụ đường tác động |
|---|---|---|
| Y tế và chăm sóc sức khỏe | Hồ sơ bệnh án, hệ thống hỗ trợ lâm sàng, thiết bị y tế kết nối | Dữ liệu sai hoặc không sẵn sàng có thể ảnh hưởng quyết định chăm sóc |
| Công nghiệp và sản xuất | Hệ thống điều khiển, cảm biến, cảnh báo, thiết bị bảo vệ | Thông số hoặc lệnh sai có thể làm quy trình vượt giới hạn an toàn |
| Năng lượng và tiện ích | Điều khiển lưới, giám sát, bảo vệ và điều phối vận hành | Mất giám sát hoặc điều khiển có thể gây gián đoạn và nguy cơ vật lý |
| Giao thông và logistics | Hệ thống điều phối, tín hiệu, định vị và thông tin vận hành | Thông tin sai hoặc chậm có thể dẫn đến quyết định điều phối nguy hiểm |
| Tòa nhà và cơ sở vật chất | Kiểm soát ra vào, báo cháy, cảnh báo, thang máy và quản lý cơ sở | Mất cảnh báo hoặc chức năng an toàn có thể cản trở sơ tán |
| Viễn thông và dịch vụ khẩn cấp | Liên lạc, định tuyến cuộc gọi, dữ liệu vị trí và điều phối | Gián đoạn có thể làm chậm việc tiếp nhận hoặc điều phối hỗ trợ |
| Phòng thí nghiệm | Thiết bị đo, hệ thống kiểm soát môi trường, dữ liệu thử nghiệm | Thông số sai có thể làm tăng nguy cơ phơi nhiễm hoặc thao tác không an toàn |
| Làm việc từ xa và hiện trường | Thiết bị di động, thông tin nguy hiểm, liên lạc và định vị | Mất kết nối hoặc thông tin sai có thể làm nhân viên không nhận được cảnh báo |

Đây là các ví dụ về bối cảnh cần đánh giá. Không phải mọi hệ thống trong một ngành đều có mức safety impact cao. Cần xác định chức năng thực tế, mức độ tự động hóa, sự hiện diện của con người và các lớp bảo vệ độc lập.

## 4. Đường tác động từ sự cố thông tin đến hậu quả an toàn

Một sự cố công nghệ chỉ dẫn đến safety impact khi có một chuỗi quan hệ hợp lý giữa sự kiện và hậu quả. Việc lập đường tác động giúp tránh suy diễn trực tiếp từ “mất hệ thống” sang “gây thương tích”.

Một mô hình phân tích đơn giản:

```text
Mối đe dọa hoặc lỗi
        |
        v
Sự kiện ảnh hưởng đến thông tin / hệ thống
        |
        v
Chức năng hoặc kiểm soát an toàn bị suy giảm
        |
        v
Con người tiếp xúc với tình huống nguy hiểm
        |
        v
Hậu quả đối với sức khỏe / tính mạng / môi trường
```

Ví dụ ở mức khái niệm: dữ liệu cảnh báo bị sửa đổi trái phép; nhân viên vận hành nhận thông tin sai; phản ứng không phù hợp; một tình huống nguy hiểm không được kiểm soát kịp thời. Khi đánh giá, cần xác minh từng mắt xích: dữ liệu nào có thể bị sửa, ai sử dụng dữ liệu, chức năng an toàn nào bị ảnh hưởng, có lớp bảo vệ độc lập nào và hậu quả đáng tin cậy là gì.

### Các dạng đường tác động thường gặp

- **Mất tính toàn vẹn:** dữ liệu đo lường, thông số, trạng thái hoặc lệnh bị sửa đổi; người vận hành hoặc hệ thống tự động dựa trên thông tin sai.
- **Mất tính sẵn sàng:** cảnh báo, liên lạc, hồ sơ hoặc chức năng hỗ trợ không có khi cần; phản ứng bị chậm hoặc phải chuyển sang quy trình dự phòng.
- **Mất tính bí mật:** thông tin nhạy cảm về vị trí, lịch trình, điểm yếu vật lý hoặc cá nhân bị tiết lộ; người bị ảnh hưởng có thể đối mặt nguy cơ đe dọa.
- **Lạm dụng quyền hợp lệ:** người có quyền truy cập sử dụng sai mục đích, thay đổi cấu hình hoặc bỏ qua quy trình bảo vệ.
- **Lỗi tích hợp hoặc đồng bộ:** các hệ thống đưa ra trạng thái khác nhau, khiến người vận hành hiểu sai tình hình.
- **Suy giảm năng lực ứng phó:** nhật ký, hướng dẫn, liên lạc hoặc thông tin cần cho ứng cứu không sẵn sàng hoặc không đáng tin.

### Tác động trực tiếp và gián tiếp

Tác động trực tiếp xảy ra khi sự kiện gây ra nguy cơ vật lý gần như ngay lập tức, chẳng hạn một chức năng bảo vệ không hoạt động khi cần. Tác động gián tiếp có thể xuất hiện qua nhiều bước: dữ liệu sai dẫn đến kế hoạch bảo trì sai; lỗi không được phát hiện; thiết bị suy giảm; cuối cùng tạo điều kiện cho sự cố an toàn.

Tác động gián tiếp thường khó nhận diện vì có độ trễ và nhiều yếu tố góp phần. Cần xem xét chuỗi nguyên nhân, điều kiện vận hành và khả năng các kiểm soát khác phát hiện vấn đề trước khi hậu quả xảy ra.

## 5. Phân biệt hazard, threat, vulnerability, incident và safety impact

Các thuật ngữ này không thể dùng thay thế cho nhau:

| Khái niệm | Ý nghĩa | Ví dụ minh họa |
|---|---|---|
| Hazard – Mối nguy | Nguồn hoặc tình trạng có khả năng gây hại | Bề mặt nóng, áp suất cao, chuyển động máy hoặc môi trường thiếu oxy |
| Threat – Mối đe dọa | Tác nhân hoặc sự kiện có thể gây ảnh hưởng đến hệ thống hoặc tài sản | Kẻ tấn công, mã độc, lỗi con người, thiên tai |
| Vulnerability – Điểm yếu | Nhược điểm có thể bị khai thác hoặc làm tăng khả năng sự kiện | Tài khoản dùng chung, cấu hình sai, thiếu xác minh thay đổi |
| Cyber / security incident | Sự kiện an toàn thông tin đã xảy ra hoặc đang xảy ra | Tài khoản điều khiển bị chiếm quyền hoặc dữ liệu cảnh báo bị sửa |
| Safety impact | Hậu quả đối với con người hoặc điều kiện an toàn | Nhân viên không nhận được cảnh báo và bị đặt vào tình huống nguy hiểm |
| Safety control | Biện pháp ngăn ngừa, phát hiện hoặc giảm hậu quả an toàn | Liên động, cảnh báo độc lập, quy trình dừng an toàn hoặc thiết bị bảo vệ |

Một hazard có thể tồn tại mà không có sự cố an toàn thông tin. Một threat có thể khai thác vulnerability nhưng không nhất thiết gây safety impact nếu các lớp bảo vệ độc lập vẫn hoạt động. Ngược lại, một lỗi vận hành không có tác nhân tấn công vẫn có thể gây hậu quả an toàn.

## 6. Đánh giá mức độ nghiêm trọng của safety impact

Đánh giá mức độ nghiêm trọng tập trung vào hậu quả nếu kịch bản xảy ra. Nó khác với đánh giá khả năng xảy ra. Một sự kiện có xác suất thấp vẫn có thể có mức tác động rất nghiêm trọng và cần được ưu tiên.

### Các chiều cần xem xét

- **Mức độ tổn hại:** khó chịu hoặc ảnh hưởng nhẹ, thương tích cần sơ cứu, thương tích cần điều trị, thương tật lâu dài, tử vong hoặc nhiều người bị ảnh hưởng.
- **Số người có thể chịu tác động:** một cá nhân, một nhóm, nhiều nhân viên, bệnh nhân, khách hàng hoặc cộng đồng.
- **Thời gian và khả năng đảo ngược:** tác động tức thời hay kéo dài; có thể phục hồi hoàn toàn hay để lại hậu quả lâu dài.
- **Mức độ phơi nhiễm:** con người có ở gần nguồn nguy hiểm không, trong bao lâu và có thể nhận biết hoặc tránh nguy cơ không.
- **Khả năng phát hiện và phản ứng:** cảnh báo có hoạt động không, người có trách nhiệm có nhận thông tin kịp thời không và có phương án an toàn thay thế không.
- **Phạm vi lan truyền:** một thiết bị, một khu vực, nhiều địa điểm hoặc một dịch vụ diện rộng.
- **Nhóm dễ bị tổn thương:** người bệnh, trẻ em, người cao tuổi, người làm việc trong môi trường nguy hiểm hoặc người cần hỗ trợ đặc biệt.

### Thang mức độ minh họa

Tổ chức có thể xây dựng thang mức độ riêng phù hợp với ngành và yêu cầu áp dụng. Bảng sau chỉ minh họa cấu trúc, không phải tiêu chuẩn chung để thay thế đánh giá chuyên môn:

| Mức | Mô tả hậu quả minh họa | Cách xem xét quản trị |
|---|---|---|
| Thấp | Không gây thương tích; chỉ tạo bất tiện hoặc điều kiện mất an toàn nhỏ được phát hiện và khắc phục ngay | Ghi nhận và xử lý theo quy trình thông thường |
| Trung bình | Có thể gây thương tích nhẹ hoặc cần sơ cứu; phạm vi và thời gian phơi nhiễm hạn chế | Cần hành động khắc phục và xác minh kiểm soát |
| Cao | Có thể gây thương tích nghiêm trọng, cần điều trị hoặc ảnh hưởng lâu dài; có thể liên quan nhiều người | Ưu tiên xử lý, đánh giá chuyên gia và giám sát cấp quản lý |
| Rất cao / Nghiêm trọng | Có khả năng gây tử vong, thương tật vĩnh viễn, nhiều người bị ảnh hưởng hoặc hậu quả an toàn diện rộng | Cần leo thang ngay theo quy trình, áp dụng ngưỡng dừng hoặc biện pháp bảo vệ được phê duyệt |

Các định nghĩa phải được điều chỉnh theo ngành, luật, tiêu chuẩn an toàn và quy trình ứng phó. Không nên tự dùng bảng này để kết luận một hoạt động có thể tiếp tục hay phải dừng. Quyết định đó thuộc người có thẩm quyền và chuyên gia an toàn theo quy định của tổ chức.

### Chọn hậu quả đáng tin cậy

Người đánh giá nên xem xét hậu quả nghiêm trọng nhất có cơ sở hợp lý trong kịch bản, đồng thời ghi nhận các điều kiện cần thiết để hậu quả đó xảy ra. Không nên dùng tình huống cực đoan không có căn cứ, nhưng cũng không nên chỉ chọn hậu quả nhẹ nhất khi các lớp bảo vệ có thể thất bại trong một tình huống hợp lý.

### Không gộp mức độ với xác suất

Mức độ nghiêm trọng trả lời “nếu xảy ra thì hậu quả nặng đến đâu?”. Khả năng xảy ra trả lời “sự kiện có thể xảy ra thường xuyên hoặc dễ dàng đến mức nào?”. Hai yếu tố cần được đánh giá riêng rồi kết hợp theo phương pháp rủi ro của tổ chức. Với hậu quả có thể gây tử vong hoặc thương tích nghiêm trọng, cần chú ý các ngưỡng bắt buộc và nguyên tắc an toàn chuyên ngành thay vì chỉ dựa vào điểm tích số.

## 7. Các yếu tố làm thay đổi safety impact

### Mức độ tự động hóa

Một hệ thống tự động có thể xử lý nhanh và trên phạm vi lớn. Nếu dữ liệu hoặc lệnh sai được hệ thống tự động thực hiện mà không có xác minh hoặc giới hạn phù hợp, hậu quả có thể lan rộng trước khi con người can thiệp. Tuy nhiên, tự động hóa cũng có thể tăng tính nhất quán và giảm sai sót khi được thiết kế và kiểm chứng đúng.

### Thời gian phát hiện và phản ứng

Một cảnh báo bị chậm vài giây, vài phút hoặc vài giờ có thể tạo ra hậu quả khác nhau tùy quy trình. Cần xác định thời gian phản ứng tối đa có thể chấp nhận, ai nhận cảnh báo và điều gì xảy ra khi kênh chính không hoạt động.

### Mức độ phụ thuộc vào thông tin

Nếu người vận hành chỉ có một nguồn thông tin và không thể xác minh chéo, dữ liệu sai có thể ảnh hưởng trực tiếp đến quyết định. Các nguồn độc lập, hiển thị trạng thái lỗi rõ ràng và quy trình xác minh có thể giảm tác động.

### Điều kiện môi trường và con người

Ca đêm, thiếu nhân sự, tiếng ồn, tầm nhìn hạn chế, áp lực thời gian, mệt mỏi hoặc môi trường nguy hiểm có thể làm giảm khả năng nhận biết và phản ứng. Đánh giá cần xem điều kiện thực tế thay vì giả định nhân viên luôn có đủ thời gian và thông tin.

### Mức độ độc lập của lớp bảo vệ

Hai hệ thống dự phòng không thực sự độc lập nếu cùng dùng nguồn điện, mạng, danh tính, dữ liệu hoặc nhà cung cấp. Một nguyên nhân chung có thể làm cả hai thất bại. Cần xác minh tính độc lập, kiểm thử và điều kiện chuyển sang phương án dự phòng.

### Phạm vi và thời gian phơi nhiễm

Số người có mặt, thời gian tiếp xúc, khoảng cách, khả năng sơ tán và khả năng tiếp cận hỗ trợ ảnh hưởng đến hậu quả. Những yếu tố này cần được đánh giá bởi người hiểu hoạt động và môi trường vật lý.

## 8. Safety impact trong các nhóm tài sản và hệ thống

### Công nghệ thông tin và hệ thống văn phòng

Ngay cả hệ thống IT thông thường cũng có thể hỗ trợ hoạt động an toàn: danh sách liên lạc khẩn cấp, lịch trực, hồ sơ sức khỏe nghề nghiệp, hệ thống báo cháy hoặc quản lý ra vào. Rủi ro cần được đánh giá theo chức năng thực tế, không chỉ theo nhãn “IT văn phòng”.

### Công nghệ vận hành (OT) và hệ thống điều khiển công nghiệp

OT có thể điều khiển hoặc giám sát quy trình vật lý. Tính toàn vẹn của thông số, trạng thái cảm biến và lệnh điều khiển có thể ảnh hưởng đến vận hành an toàn. Việc đánh giá cần có chuyên gia vận hành và an toàn công nghiệp, xem xét kiến trúc, chế độ vận hành, liên động, cơ chế dừng an toàn và quy trình khi mất kết nối.

### Y tế và thiết bị hỗ trợ chăm sóc

Thông tin bệnh nhân, kết quả xét nghiệm, lịch dùng thuốc, thiết bị theo dõi và hệ thống hỗ trợ quyết định có thể ảnh hưởng đến chất lượng chăm sóc. Cần đánh giá cả việc dữ liệu sai, dữ liệu thiếu và hệ thống không sẵn sàng; đồng thời xem xét quy trình lâm sàng dự phòng và thẩm quyền của nhân viên y tế.

### Hệ thống tòa nhà và an toàn vật lý

Kiểm soát ra vào, thang máy, thông gió, cảnh báo, giám sát và hệ thống phòng cháy có thể liên quan đến an toàn. Cần xem xét cách một sự cố mạng hoặc lỗi tích hợp ảnh hưởng đến chức năng bảo vệ, khả năng sơ tán và phản ứng tại chỗ.

### Dịch vụ khẩn cấp và liên lạc

Hệ thống định tuyến cuộc gọi, bản đồ, dữ liệu vị trí và kênh liên lạc có thể hỗ trợ ứng cứu. Mất tính sẵn sàng hoặc toàn vẹn có thể làm chậm việc điều phối. Cần đánh giá kênh dự phòng, khả năng hoạt động khi mất mạng và cách xác minh thông tin.

## 9. Phân tích kịch bản safety impact

Một kịch bản nên mô tả đường đi từ nguyên nhân đến sự kiện và hậu quả, cùng các lớp bảo vệ có thể ngăn chuỗi đó.

### Cấu trúc phân tích

1. **Mục tiêu an toàn:** con người hoặc điều kiện an toàn nào cần được bảo vệ?
2. **Hoạt động và tài sản:** quy trình, dữ liệu, hệ thống hoặc thiết bị nào hỗ trợ mục tiêu?
3. **Nguyên nhân hoặc điều kiện:** điểm yếu, sai sót, thay đổi hoặc hành vi nào có thể tạo cơ hội?
4. **Sự kiện:** điều gì có thể xảy ra với thông tin, hệ thống hoặc chức năng bảo vệ?
5. **Đường tác động:** sự kiện ảnh hưởng đến quyết định, điều khiển, cảnh báo hoặc phản ứng ra sao?
6. **Hậu quả:** ai có thể bị ảnh hưởng, mức độ và thời gian tác động thế nào?
7. **Lớp bảo vệ:** biện pháp nào ngăn ngừa, phát hiện, giới hạn hoặc giảm hậu quả?
8. **Bằng chứng và giả định:** điều gì đã được xác minh, điều gì cần chuyên gia xác nhận?

### Mẫu risk statement

> Do [nguyên nhân hoặc điều kiện], [sự kiện ảnh hưởng đến thông tin/hệ thống/chức năng] có thể làm suy giảm [chức năng an toàn hoặc hoạt động bảo vệ], dẫn đến [hậu quả đối với con người hoặc môi trường] trong [phạm vi hoặc điều kiện liên quan].

Ví dụ ở mức quản trị:

> Do trạng thái cảnh báo của hệ thống giám sát có thể bị mất đồng bộ sau thay đổi cấu hình và quy trình xác minh độc lập chưa được thực hiện đầy đủ, nhân viên vận hành có thể không nhận biết kịp thời một điều kiện nguy hiểm, dẫn đến chậm kích hoạt quy trình ứng phó và làm tăng nguy cơ thương tích tại khu vực làm việc.

Tuyên bố này cần được xác minh với chủ sở hữu hệ thống, người vận hành và chuyên gia an toàn. Nếu hệ thống có liên động hoặc cảnh báo độc lập có thể ngăn hậu quả, cần ghi rõ và đánh giá bằng chứng thay vì bỏ qua.

### Tách kịch bản khi hậu quả khác nhau

Một sự kiện có thể dẫn đến nhiều mức hậu quả: không gây thương tích, gây thương tích nhẹ hoặc gây thương tích nghiêm trọng. Nếu các mức phụ thuộc vào điều kiện khác nhau, nên ghi các nhánh kịch bản và giả định riêng để không che khuất hậu quả nghiêm trọng có cơ sở.

## 10. Đánh giá kiểm soát và lớp bảo vệ an toàn

Kiểm soát an toàn cần được xem xét cùng kiểm soát an toàn thông tin. Mục tiêu là xác định các lớp bảo vệ có ngăn sự kiện, phát hiện sai lệch và giảm hậu quả hay không.

### Các nhóm kiểm soát có thể liên quan

- **Kiểm soát kỹ thuật an toàn:** liên động, giới hạn vận hành, cơ chế dừng an toàn, cảnh báo độc lập và thiết bị bảo vệ được thiết kế cho mục đích an toàn.
- **Kiểm soát an toàn thông tin:** phân quyền, xác thực, bảo vệ cấu hình, kiểm soát thay đổi, ghi nhật ký và giám sát truy cập.
- **Kiểm soát quy trình:** phê duyệt thay đổi, kiểm tra trước vận hành, xác minh độc lập, quy trình chuyển chế độ và quản lý ngoại lệ.
- **Kiểm soát con người:** đào tạo, chứng nhận năng lực, bàn giao ca, hướng dẫn thao tác và quyền dừng công việc khi phát hiện điều kiện nguy hiểm.
- **Kiểm soát ứng phó:** cảnh báo, sơ tán, liên lạc dự phòng, quy trình ứng cứu và diễn tập.
- **Kiểm soát phục hồi:** bảo trì, khôi phục cấu hình đã xác minh, kiểm tra trước khi đưa hệ thống trở lại hoạt động.

### Kiểm tra tính độc lập và khả năng chịu lỗi

Một lớp bảo vệ chỉ có ý nghĩa nếu có thể hoạt động khi lớp khác gặp sự cố. Ví dụ, nếu cảnh báo chính và cảnh báo dự phòng dùng chung nguồn dữ liệu hoặc nguồn điện, cùng một lỗi có thể làm cả hai không hoạt động. Cần xem xét nguyên nhân chung, quyền truy cập, cấu hình, nguồn điện, mạng, con người và nhà cung cấp.

### Đánh giá thiết kế và hiệu quả vận hành

Đánh giá thiết kế xem xét liệu kiểm soát có đủ khả năng ngăn hoặc giảm hậu quả trong kịch bản hay không. Đánh giá vận hành xem xét kiểm soát có được thực hiện đúng, đúng lúc, trong đầy đủ phạm vi và có bằng chứng hay không. Với các chức năng an toàn quan trọng, việc kiểm tra phải do người có năng lực và theo quy trình chuyên ngành thực hiện.

### Không tự thay đổi chức năng an toàn

Đánh giá rủi ro an toàn thông tin không phải là căn cứ để tự ý tắt, sửa hoặc thử nghiệm chức năng bảo vệ vật lý. Mọi thay đổi ảnh hưởng đến hệ thống an toàn cần theo quy trình quản lý thay đổi, đánh giá nguy cơ và phê duyệt của người có thẩm quyền chuyên môn.

## 11. Xử lý khi safety impact có thể nghiêm trọng

Khi kịch bản có khả năng gây thương tích nghiêm trọng hoặc tử vong, tổ chức cần áp dụng quy trình leo thang và quản lý an toàn tương ứng. Việc xử lý phải do người có thẩm quyền và chuyên gia an toàn chỉ đạo theo quy trình tại cơ sở.

Các nguyên tắc quản trị cần xem xét:

- Xác định rõ người chịu trách nhiệm an toàn và người có quyền quyết định vận hành.
- Đưa kịch bản vào đánh giá nguy cơ an toàn chuyên ngành khi cần.
- Xác định ngưỡng cảnh báo, điều kiện dừng, điều kiện vận hành hạn chế và tuyến thông báo.
- Bảo đảm quy trình dự phòng và liên lạc khẩn cấp có thể sử dụng khi hệ thống chính không sẵn sàng.
- Kiểm tra rằng các biện pháp bảo vệ không phụ thuộc hoàn toàn vào cùng một thành phần dễ lỗi.
- Ghi nhận giả định, điều kiện cho phép tiếp tục hoạt động và người phê duyệt.
- Theo dõi rủi ro còn lại và điều kiện phải đánh giá lại.

Nếu có nguy cơ tức thời đối với con người, ưu tiên là kích hoạt quy trình ứng phó an toàn tại chỗ và thông báo cho người có thẩm quyền. Việc tiếp tục hoặc dừng hoạt động không nên được quyết định chỉ dựa trên điểm số rủi ro thông tin hoặc bởi người không có thẩm quyền vận hành an toàn.

## 12. Phối hợp giữa an toàn thông tin và an toàn vật lý

Rủi ro có thể nằm giữa nhiều chức năng. An toàn thông tin hiểu mối đe dọa, điểm yếu, danh tính, mạng và dữ liệu; chuyên gia an toàn hiểu hazard, điều kiện vận hành, mức phơi nhiễm và hậu quả vật lý. Hai góc nhìn cần được kết hợp.

| Vai trò | Đóng góp trong đánh giá safety impact |
|---|---|
| Process / Operations owner | Mô tả quy trình, điều kiện vận hành, người sử dụng và hậu quả nghiệp vụ |
| Safety manager / chuyên gia an toàn | Xác định hazard, mức nghiêm trọng, biện pháp an toàn và yêu cầu chuyên ngành |
| System / OT owner | Mô tả kiến trúc, chế độ vận hành, phụ thuộc và chức năng điều khiển |
| Information security / Cybersecurity | Phân tích threat, vulnerability, truy cập, thay đổi và sự kiện an toàn thông tin |
| IT / OT operations | Cung cấp cấu hình, nhật ký, lịch sử thay đổi, khả năng dự phòng và phục hồi |
| Emergency response | Đánh giá cảnh báo, liên lạc, sơ tán và khả năng ứng cứu |
| Legal / Compliance | Xác minh nghĩa vụ báo cáo, an toàn lao động, môi trường và hợp đồng |
| Risk owner | Theo dõi rủi ro, hành động, rủi ro còn lại và quyết định theo thẩm quyền |
| Lãnh đạo có thẩm quyền | Phê duyệt nguồn lực, mức chấp nhận và quyết định vận hành thuộc phạm vi được giao |

Không nên giao toàn bộ đánh giá safety impact cho nhóm CNTT hoặc nhóm an toàn thông tin. Nếu tổ chức thiếu chuyên gia phù hợp, cần ghi rõ giới hạn đánh giá và chuyển nội dung đến người có năng lực xác minh.

## 13. Ghi nhận safety impact trong hồ sơ rủi ro

Hồ sơ cần làm rõ tác động đối với con người bên cạnh tác động thông tin, vận hành và tài chính. Có thể ghi nhận các trường sau:

| Trường | Nội dung cần ghi |
|---|---|
| Mục tiêu an toàn | Con người, khu vực hoặc điều kiện an toàn cần được bảo vệ |
| Hoạt động / tài sản | Quy trình, hệ thống, dữ liệu, thiết bị hoặc dịch vụ liên quan |
| Hazard liên quan | Nguồn hoặc tình trạng có thể gây hại |
| Kịch bản | Nguyên nhân, sự kiện, đường tác động và hậu quả |
| Người có thể bị ảnh hưởng | Nhân viên, bệnh nhân, khách hàng, nhà thầu hoặc cộng đồng |
| Mức độ nghiêm trọng | Hậu quả có cơ sở theo thang đo đã phê duyệt |
| Điều kiện phơi nhiễm | Thời gian, vị trí, số người, điều kiện vận hành và khả năng tránh nguy cơ |
| Lớp bảo vệ | Kiểm soát an toàn, kiểm soát thông tin và phương án ứng phó |
| Bằng chứng | Đánh giá chuyên gia, kiểm thử, nhật ký, diễn tập và hồ sơ sự cố |
| Giả định / giới hạn | Điều chưa xác minh, dữ liệu thiếu và điều kiện áp dụng |
| Risk owner | Người chịu trách nhiệm quản lý rủi ro |
| Phê duyệt / leo thang | Người có thẩm quyền và điều kiện quyết định |
| Rủi ro còn lại | Mức hậu quả và khả năng còn tồn tại sau kiểm soát |

### Tách safety impact khỏi các tác động khác

Một sự cố có thể đồng thời gây mất doanh thu, gián đoạn, vi phạm quyền riêng tư và nguy cơ thương tích. Hồ sơ nên ghi các chiều tác động riêng để người ra quyết định không bỏ qua hậu quả an toàn khi tổng hợp thành một điểm chung.

### Ghi nhận cả hậu quả và bằng chứng

Không nên chỉ ghi “tác động an toàn: cao” mà không mô tả ai có thể bị ảnh hưởng, đường tác động và căn cứ đánh giá. Nếu chưa có đánh giá chuyên gia, ghi rõ đây là giả định sơ bộ và xác định người cần xác minh.

## 14. Ví dụ thực hành: mất thông tin cảnh báo tại cơ sở sản xuất

Một cơ sở sản xuất sử dụng hệ thống giám sát để hiển thị trạng thái thiết bị và cảnh báo điều kiện vận hành bất thường. Hệ thống giám sát nhận dữ liệu từ cảm biến, truyền qua mạng nội bộ và hiển thị trên bảng điều khiển cho nhân viên vận hành. Một sự cố cấu hình hoặc truy cập trái phép có thể làm dữ liệu hiển thị không chính xác hoặc cảnh báo không đến đúng người.

### Xác định mục tiêu và tài sản

Mục tiêu là bảo đảm nhân viên nhận được thông tin đáng tin cậy để phản ứng với điều kiện vận hành nguy hiểm. Tài sản liên quan gồm cảm biến, mạng công nghiệp, máy chủ giám sát, bảng điều khiển, dữ liệu cảnh báo, tài khoản quản trị, quy trình vận hành và nhân viên tại khu vực.

### Xây dựng kịch bản

Điều kiện có thể gồm thay đổi cấu hình không được xác minh, quyền quản trị quá rộng hoặc thiếu đối chiếu giữa cảnh báo chính và tín hiệu độc lập. Sự kiện là trạng thái hiển thị sai hoặc cảnh báo bị mất. Đường tác động là nhân viên không nhận biết điều kiện nguy hiểm hoặc phản ứng chậm. Hậu quả có thể là tăng mức phơi nhiễm và nguy cơ thương tích.

Risk statement minh họa:

> Do thay đổi cấu hình hệ thống giám sát chưa được xác minh đầy đủ và quy trình kiểm tra cảnh báo độc lập chưa rõ ràng, trạng thái nguy hiểm có thể không được hiển thị hoặc chuyển đến nhân viên vận hành đúng lúc, dẫn đến chậm phản ứng và làm tăng nguy cơ thương tích tại khu vực sản xuất.

### Đánh giá lớp bảo vệ

Nhóm liên chức năng cần xác minh chức năng cảnh báo, cơ chế dự phòng, liên động an toàn, khả năng vận hành khi mất mạng, quy trình bàn giao ca và năng lực nhân viên. Chuyên gia an toàn xác định hậu quả có cơ sở; nhóm OT xác minh thiết kế và cấu hình; an toàn thông tin đánh giá quyền truy cập, thay đổi và nhật ký.

### Xác định hành động và bằng chứng

Hành động có thể gồm rà soát quyền quản trị, kiểm soát thay đổi, kiểm tra tính toàn vẹn dữ liệu cảnh báo, xác minh kênh cảnh báo độc lập và diễn tập quy trình phản ứng. Mọi thay đổi kỹ thuật phải được đánh giá và phê duyệt theo quy trình an toàn của cơ sở.

Bằng chứng có thể gồm sơ đồ kiến trúc, hồ sơ hazard, ma trận quyền, phê duyệt thay đổi, kết quả kiểm tra cảnh báo, nhật ký, biên bản diễn tập, xác nhận của chuyên gia an toàn và hồ sơ khắc phục. Sau khi hành động hoàn thành, risk owner phối hợp đánh giá lại rủi ro còn lại và trình đúng cấp có thẩm quyền.

## 15. Chỉ số và theo dõi safety impact

Chỉ số cần phản ánh chất lượng của lớp bảo vệ và khả năng phản ứng, không chỉ số lượng sự cố đã xảy ra.

| Khía cạnh | Chỉ số tham khảo | Ý nghĩa |
|---|---|---|
| Bao phủ đánh giá | Tỷ lệ quy trình hoặc hệ thống trọng yếu đã được đánh giá safety impact | Cho biết phạm vi đã được xem xét |
| Xác định trách nhiệm | Tỷ lệ kịch bản có risk owner và chuyên gia an toàn được chỉ định | Giảm khoảng trống trách nhiệm |
| Kiểm tra lớp bảo vệ | Tỷ lệ kiểm tra hoặc thử nghiệm an toàn hoàn thành đúng hạn | Theo dõi việc xác minh biện pháp bảo vệ |
| Quản lý thay đổi | Tỷ lệ thay đổi có đánh giá tác động an toàn trước triển khai | Giảm nguy cơ thay đổi làm suy giảm chức năng bảo vệ |
| Cảnh báo và phản ứng | Thời gian phát hiện, xác nhận và chuyển cấp theo mục tiêu đã phê duyệt | Đánh giá khả năng nhận biết và phản ứng |
| Diễn tập | Tỷ lệ kịch bản khẩn cấp được diễn tập và hành động sau diễn tập được hoàn thành | Đánh giá mức sẵn sàng |
| Khắc phục | Số phát hiện nghiêm trọng hoặc hành động an toàn quá hạn | Nhận diện vấn đề chưa được xử lý |
| Sự cố và suýt sự cố | Xu hướng sự cố, near miss và báo cáo điều kiện nguy hiểm | Nhận diện tín hiệu trước khi xảy ra hậu quả nghiêm trọng |

Mỗi chỉ số cần có định nghĩa, phạm vi, nguồn dữ liệu, tần suất, người chịu trách nhiệm và ngưỡng leo thang. Không nên dùng số lượng sự cố thấp làm bằng chứng duy nhất rằng môi trường an toàn; có thể tổ chức chưa phát hiện hoặc chưa báo cáo các tình huống suýt xảy ra.

## 16. Những sai lầm thường gặp

**Đồng nhất safety với security.** Bảo vệ dữ liệu và hệ thống không tự động chứng minh con người được an toàn. Cần xác định hậu quả vật lý và chức năng an toàn liên quan.

**Cho rằng mọi sự cố mạng đều gây nguy hiểm cho con người.** Cần chứng minh đường tác động từ sự kiện đến chức năng an toàn và hậu quả. Nếu không có đường tác động hợp lý, không nên phóng đại mức ảnh hưởng.

**Chỉ xem xét tác động tài chính hoặc vận hành.** Một sự cố có thể không gây thiệt hại tài chính lớn nhưng vẫn tạo nguy cơ thương tích nghiêm trọng. Cần đánh giá safety impact riêng.

**Nhầm mức độ nghiêm trọng với khả năng xảy ra.** Hậu quả nghiêm trọng không có nghĩa sự kiện chắc chắn xảy ra; xác suất thấp cũng không làm hậu quả trở nên nhẹ. Hai yếu tố phải được phân tích riêng.

**Chỉ đánh giá luồng hoạt động bình thường.** Chế độ bảo trì, mất kết nối, chuyển sang vận hành thủ công, ca đêm và tình huống khẩn cấp có thể làm thay đổi mức phơi nhiễm và khả năng phản ứng.

**Giả định hệ thống dự phòng luôn độc lập.** Các lớp bảo vệ có thể cùng phụ thuộc một nguồn điện, mạng, danh tính hoặc nhà cung cấp. Cần xác minh và kiểm thử nguyên nhân chung.

**Để nhóm CNTT tự kết luận hậu quả an toàn.** Nhóm kỹ thuật cung cấp thông tin hệ thống; mức độ nguy hiểm cần được xác minh với chuyên gia an toàn và người hiểu hoạt động.

**Dùng thang điểm chung mà không có định nghĩa.** Các từ “cao” hoặc “nghiêm trọng” cần tiêu chí và ví dụ phù hợp ngành, tránh cách hiểu khác nhau giữa đơn vị.

**Bỏ qua near miss và tín hiệu cảnh báo.** Những tình huống chưa gây thương tích có thể cho thấy lớp bảo vệ đang suy yếu. Cần khuyến khích ghi nhận và phân tích phù hợp.

**Tự thay đổi chức năng an toàn trong quá trình xử lý bảo mật.** Thay đổi hệ thống có thể làm phát sinh nguy cơ mới. Cần theo quy trình quản lý thay đổi và phê duyệt của chuyên gia có thẩm quyền.

## 17. Câu hỏi tự kiểm tra

1. Safety impact khác impact đối với tính bí mật, toàn vẹn và sẵn sàng như thế nào?
2. Phân biệt hazard, threat, vulnerability, incident và safety impact bằng một ví dụ.
3. Vì sao cần mô tả đường tác động từ sự cố thông tin đến hậu quả đối với con người?
4. Nêu bốn yếu tố có thể làm thay đổi mức độ nghiêm trọng của safety impact.
5. Vì sao mức độ nghiêm trọng và khả năng xảy ra phải được đánh giá riêng?
6. Một hệ thống có cảnh báo chính và cảnh báo dự phòng nhưng cùng dùng nguồn dữ liệu. Rủi ro nào cần được xem xét?
7. Những vai trò nào cần tham gia khi đánh giá safety impact của một hệ thống công nghiệp?
8. Vì sao near miss là nguồn thông tin quan trọng trong quản trị rủi ro an toàn?
9. Hồ sơ rủi ro cần ghi những thông tin nào để chứng minh đánh giá safety impact có căn cứ?

## Kết luận

Impact đối với an toàn mô tả hậu quả của một kịch bản rủi ro đối với sức khỏe, tính mạng và điều kiện an toàn vật lý. Đánh giá cần xác định mục tiêu an toàn, tài sản và hoạt động liên quan, đường tác động từ sự cố thông tin đến chức năng bảo vệ, mức độ phơi nhiễm, hậu quả đáng tin cậy và các lớp kiểm soát. Vì hậu quả có thể nghiêm trọng dù xác suất thấp, tổ chức cần xem xét riêng mức độ an toàn, phối hợp với chuyên gia phù hợp, ghi rõ bằng chứng và giới hạn, đồng thời áp dụng tuyến leo thang và thẩm quyền quyết định đã được quy định. Khi được tích hợp vào hồ sơ rủi ro, safety impact giúp tổ chức ưu tiên bảo vệ con người cùng với dữ liệu, hệ thống và hoạt động kinh doanh.
