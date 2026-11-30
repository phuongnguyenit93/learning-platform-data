# Tính bí mật, toàn vẹn, sẵn sàng và quyền kiểm soát

Trong học phần **SECURITY_DATA_PROTECTION_PRIVACY** thuộc chương **Bảo mật và quyền riêng tư**, chúng ta xem xét bốn câu hỏi cốt lõi khi xử lý dữ liệu cá nhân: **Ai được xem dữ liệu? Dữ liệu có đúng và không bị sửa trái phép không? Người có quyền có thể sử dụng dữ liệu khi cần không? Chủ thể dữ liệu có được biết và thực hiện những quyền kiểm soát phù hợp đối với việc xử lý dữ liệu của mình không?**

Ba câu hỏi đầu tương ứng với **tính bí mật (Confidentiality)**, **tính toàn vẹn (Integrity)** và **tính sẵn sàng (Availability)**, thường gọi là bộ ba **CIA** trong an toàn thông tin. Câu hỏi thứ tư thuộc về **quyền riêng tư (Privacy)**. Kết hợp chúng giúp bảo vệ dữ liệu cá nhân trong toàn bộ vòng đời: xác định mục đích, giảm thu thập, thông báo minh bạch, sử dụng, chia sẻ, lưu giữ, giải quyết yêu cầu của chủ thể dữ liệu và xóa dữ liệu. Đây cũng là cách tiếp cận của **Privacy by Design**: đưa các yêu cầu quyền riêng tư vào thiết kế ngay từ đầu.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt tính bí mật, toàn vẹn, sẵn sàng với quyền kiểm soát dữ liệu cá nhân.
- Nhận diện sự cố và biện pháp kiểm soát phù hợp với từng thuộc tính.
- Giải thích vì sao một hệ thống bảo mật tốt vẫn có thể xâm phạm quyền riêng tư.
- Thiết kế các điểm kiểm soát quyền riêng tư trong vòng đời dữ liệu, bao gồm chia sẻ, lưu giữ và xóa.
- Đưa ra các câu hỏi và tiêu chí kiểm tra thiết kế trước khi triển khai tính năng có dữ liệu cá nhân.

## 1. Bốn thuộc tính nhìn từ cùng một dữ liệu

Giả sử nền tảng học trực tuyến lưu địa chỉ email, khóa học đang tham gia và tiến độ học tập của một người.

| Thuộc tính | Câu hỏi cần trả lời | Ví dụ vi phạm | Biện pháp tiêu biểu |
| --- | --- | --- | --- |
| **Bí mật (C)** | Ai được phép biết thông tin? | Nhân viên không phụ trách vẫn xem được tiến độ của mọi học viên. | Phân quyền tối thiểu, xác thực, mã hóa, che dữ liệu nhạy cảm. |
| **Toàn vẹn (I)** | Thông tin có chính xác, đầy đủ và chỉ thay đổi theo quy trình hợp lệ? | Điểm hoàn thành khóa học bị sửa trái phép hoặc đồng bộ nhầm. | Kiểm tra đầu vào, ràng buộc dữ liệu, nhật ký thay đổi, kiểm soát giao dịch. |
| **Sẵn sàng (A)** | Người được phép có truy cập được dịch vụ và dữ liệu đúng lúc? | Học viên không xem được chứng chỉ vì hệ thống gặp sự cố. | Dự phòng, sao lưu, khôi phục, giám sát, kiểm thử khả năng phục hồi. |
| **Quyền kiểm soát riêng tư** | Dữ liệu được xử lý để làm gì, ai nhận được và người liên quan có các quyền gì? | Tiến độ học tập bị dùng để quảng cáo dù người học không được thông báo rõ. | Giới hạn mục đích, tối thiểu hóa dữ liệu, minh bạch, cơ chế thực hiện quyền, quản trị chia sẻ và lưu giữ. |

**Điểm phân biệt quan trọng:** CIA mô tả các mục tiêu bảo vệ thông tin và dịch vụ. Quyền riêng tư đặt thêm câu hỏi về **tính phù hợp, minh bạch và chính đáng của việc xử lý dữ liệu cá nhân**. Mã hóa, sao lưu hay phân quyền không tự chứng minh rằng tổ chức được phép thu thập hoặc sử dụng dữ liệu cho mọi mục đích.

Trong bài này, **quyền kiểm soát** chủ yếu chỉ khả năng của **chủ thể dữ liệu** được biết, đưa ra lựa chọn và thực hiện các quyền thích hợp đối với dữ liệu cá nhân. Nó khác với **kiểm soát truy cập** của bộ phận vận hành (quyết định tài khoản nào có quyền đọc hoặc sửa dữ liệu), dù hai loại kiểm soát cần phối hợp.

## 2. Tính bí mật: Chỉ tiết lộ cho đúng người, đúng mục đích

**Tính bí mật** là bảo đảm thông tin chỉ được truy cập hoặc tiết lộ cho những chủ thể có thẩm quyền. “Có tài khoản nội bộ” chưa đồng nghĩa “được xem mọi dữ liệu”. Một nhân viên hỗ trợ chỉ nên xem thông tin thực sự cần để giải quyết yêu cầu cụ thể.

Những rủi ro thường gặp:

- Một API kiểm tra người dùng đã đăng nhập nhưng không kiểm tra **quyền đối với bản ghi**, khiến người A đọc được hồ sơ của người B.
- File xuất dữ liệu được đặt tại đường dẫn công khai, gửi nhầm người nhận hoặc chứa nhiều cột hơn cần thiết.
- Nhật ký ứng dụng vô tình lưu số giấy tờ, mã truy cập hoặc nội dung yêu cầu hỗ trợ.
- Người có quyền hợp lệ dùng dữ liệu vượt ngoài nhiệm vụ hoặc mục đích đã được xác định.
- Nhà cung cấp hoặc đối tác nhận dữ liệu khi chưa có giới hạn về phạm vi, mục đích và trách nhiệm.

Các lớp bảo vệ nên phối hợp:

1. **Phân loại dữ liệu và xác định luồng truy cập:** dữ liệu cá nhân nào được lưu ở đâu, luồng nào đọc/ghi/chia sẻ nó.
2. **Xác thực và phân quyền tối thiểu:** xác minh danh tính, kiểm tra quyền theo vai trò và theo từng tài nguyên; tài khoản dịch vụ cũng cần phạm vi quyền hẹp.
3. **Mã hóa khi truyền và khi lưu:** bảo vệ dữ liệu trên mạng và thiết bị lưu trữ; quản lý khóa, bí mật truy cập và vòng đời khóa phù hợp.
4. **Giảm khả năng lộ dữ liệu:** che thông tin trong giao diện, giới hạn trường trả về của API, tránh đưa dữ liệu cá nhân vào log/URL, dùng dữ liệu giả cho môi trường thử nghiệm khi có thể.
5. **Theo dõi truy cập và chia sẻ:** ghi nhận các hoạt động truy cập nhạy cảm với phạm vi nhật ký cần thiết, bảo vệ chính nhật ký và rà soát quyền định kỳ.

Ví dụ: màn hình hỗ trợ chỉ cần xác định tài khoản và trạng thái một yêu cầu. Trả về toàn bộ lịch sử học tập và địa chỉ cá nhân từ API, rồi chỉ “ẩn bằng giao diện”, vẫn có thể làm lộ dữ liệu. Kiểm soát phải thực thi ngay ở phía máy chủ và nguồn dữ liệu.

**Bí mật không đồng nghĩa quyền riêng tư:** dữ liệu có thể hoàn toàn không bị rò rỉ ra ngoài, nhưng việc tổ chức tự dùng dữ liệu đó cho mục đích không được thông báo hoặc không có cơ sở phù hợp vẫn có thể xâm phạm quyền riêng tư.

## 3. Tính toàn vẹn: Đúng, nhất quán và thay đổi có kiểm soát

**Tính toàn vẹn** yêu cầu dữ liệu được giữ nguyên trạng hoặc chỉ thay đổi theo thao tác hợp lệ, đúng logic nghiệp vụ. Nó bao gồm bảo vệ khỏi sửa trái phép **và** tránh sai lệch do lỗi nhập liệu, đồng bộ, lập trình hoặc quy trình.

Trong nền tảng học tập, một trạng thái “đã hoàn thành” bị đổi thành “chưa hoàn thành” có thể khiến người học mất quyền nhận chứng chỉ. Ngược lại, điểm số bị ghi tăng do xử lý trùng sự kiện cũng là mất toàn vẹn dù không có kẻ tấn công.

Biện pháp quan trọng:

- **Kiểm tra dữ liệu ở nơi tiếp nhận và trước khi ghi:** kiểu dữ liệu, định dạng, phạm vi giá trị và quy tắc nghiệp vụ.
- **Giới hạn quyền ghi:** không cho người dùng hoặc dịch vụ thay đổi trường, bản ghi hoặc trạng thái ngoài thẩm quyền.
- **Duy trì tính nhất quán:** giao dịch cơ sở dữ liệu, khóa/phiên bản khi cập nhật đồng thời, xử lý sự kiện lặp theo cách không nhân đôi kết quả.
- **Phát hiện và truy vết thay đổi:** nhật ký kiểm toán phù hợp, phiên bản lịch sử khi cần, chữ ký hoặc hàm băm để phát hiện thay đổi ngoài dự kiến.
- **Có đường sửa sai:** cho phép báo lỗi và đính chính, đồng bộ bản sửa sang các hệ thống liên quan khi thích hợp.

Cần phân biệt **toàn vẹn kỹ thuật** với **độ chính xác thực tế**. Hàm băm có thể xác nhận một tệp không thay đổi kể từ khi tạo, nhưng không chứng minh nội dung ban đầu là đúng. Một địa chỉ nhập sai rồi được lưu an toàn vẫn là dữ liệu cá nhân không chính xác; quy trình chỉnh sửa của chủ thể dữ liệu giúp giải quyết loại vấn đề này.

Toàn vẹn cũng quan trọng với quyền riêng tư: trạng thái rút lại một lựa chọn, yêu cầu xóa hoặc giới hạn chia sẻ phải được ghi và áp dụng chính xác. Nếu hệ thống phụ trợ giữ trạng thái cũ, người dùng có thể tiếp tục bị xử lý dữ liệu trái với lựa chọn hợp lệ của mình.

## 4. Tính sẵn sàng: Phục vụ đúng người khi cần

**Tính sẵn sàng** nghĩa là dịch vụ và dữ liệu có thể được người được phép sử dụng trong thời điểm cần thiết với mức chất lượng đã cam kết. Sự cố phần cứng, lỗi triển khai, tấn công làm nghẽn dịch vụ hay mất kết nối với một hệ thống phụ trợ đều có thể làm giảm sẵn sàng.

Các cách bảo vệ thường gồm:

- Giám sát sức khỏe dịch vụ, dung lượng, lỗi và độ trễ; cảnh báo theo tác động thực tế đến người dùng.
- Giảm điểm lỗi đơn lẻ bằng dự phòng, cơ chế chuyển đổi khi lỗi và giới hạn ảnh hưởng giữa các thành phần.
- Sao lưu dữ liệu có kiểm soát quyền truy cập và mã hóa phù hợp.
- **Kiểm thử khôi phục** từ bản sao lưu; bản sao lưu chưa từng thử phục hồi không đủ để chứng minh khả năng phục hồi.
- Xác định **RPO** (mức dữ liệu có thể mất tối đa sau sự cố) và **RTO** (mục tiêu thời gian khôi phục), rồi thiết kế và diễn tập tương ứng.

Ví dụ minh họa: nếu một hệ thống đặt RPO là 15 phút và RTO là 2 giờ, kế hoạch khôi phục cần hướng tới mức mất dữ liệu không quá 15 phút và phục hồi dịch vụ trong 2 giờ. Đây là **mục tiêu giả định để giải thích khái niệm**, không phải mức áp dụng chung cho mọi sản phẩm.

Sẵn sàng có liên hệ trực tiếp với quyền riêng tư. Một người có quyền xem, sửa hoặc yêu cầu xóa dữ liệu nhưng kênh tiếp nhận yêu cầu liên tục lỗi thì khó thực hiện quyền đó. Ngược lại, giữ vô hạn bản sao dữ liệu “để luôn có thể khôi phục” có thể mâu thuẫn với giới hạn lưu giữ. Vì vậy, **bản sao lưu cũng cần chính sách lưu giữ, bảo vệ truy cập và cơ chế xử lý khi hết hạn hoặc khi khôi phục dữ liệu đã bị hạn chế/xóa**.

## 5. Quyền kiểm soát riêng tư: Biết, lựa chọn và thực hiện quyền

Quyền riêng tư không chỉ là ngăn người lạ truy cập dữ liệu. Với dữ liệu cá nhân, tổ chức cần giải thích và quản trị **toàn bộ hoạt động xử lý**: thu thập gì, vì mục đích gì, theo cơ sở nào, dùng ra sao, chia sẻ cho ai, lưu bao lâu và giải quyết yêu cầu của chủ thể dữ liệu thế nào.

Có thể nhóm yêu cầu thành sáu năng lực:

| Năng lực | Câu hỏi thiết kế | Cách thể hiện trong hệ thống |
| --- | --- | --- |
| **Mục đích rõ ràng** | Mỗi trường dữ liệu phục vụ việc gì? | Danh mục mục đích, liên kết dữ liệu với tính năng/quy trình sử dụng. |
| **Tối thiểu hóa** | Có thể hoàn thành mục đích với ít dữ liệu hơn không? | Trường không bắt buộc, giới hạn dữ liệu đầu vào, tổng hợp/ẩn danh khi phù hợp. |
| **Minh bạch** | Người dùng có hiểu việc xử lý trước khi quyết định? | Thông báo dễ tìm, dễ hiểu, nhất quán với hoạt động thực tế; cập nhật khi thay đổi mục đích. |
| **Lựa chọn phù hợp** | Khi nào người dùng được chọn hoặc rút lại lựa chọn? | Tùy chọn được lưu, áp dụng trên các dịch vụ liên quan, ghi nhận phiên bản thông báo khi cần. |
| **Quyền của chủ thể dữ liệu** | Họ có thể yêu cầu xem, đính chính, xóa, hạn chế, phản đối hoặc nhận dữ liệu khi quyền đó áp dụng không? | Kênh yêu cầu, xác minh phù hợp, luồng xử lý, phản hồi và ghi nhận kết quả. |
| **Trách nhiệm giải trình** | Ai chịu trách nhiệm và cách kiểm chứng việc tuân thủ? | Chủ sở hữu dữ liệu/quy trình, lịch lưu giữ, đánh giá tác động khi cần, kiểm tra định kỳ, quản lý đối tác. |

Các quyền cụ thể, cơ sở xử lý, điều kiện áp dụng và ngoại lệ **phụ thuộc pháp luật hiện hành, bối cảnh và chính sách hợp lệ của tổ chức**. Không nên mặc định mọi hoạt động đều bắt buộc dựa trên sự đồng ý, hoặc mọi yêu cầu xóa đều có thể thực hiện ngay và vô điều kiện. Một số dữ liệu có thể cần được lưu giữ có giới hạn để đáp ứng nghĩa vụ pháp lý hoặc giải quyết tranh chấp; khi đó cần giải thích rõ căn cứ, phạm vi và thời gian.

**Quyền kiểm soát có ý nghĩa khi thực thi được:** một màn hình tùy chọn không đủ nếu dịch vụ phân tích, đối tác nhận dữ liệu hoặc hệ thống sao lưu tiếp tục dùng trạng thái cũ. Thay đổi hợp lệ cần được truyền qua các luồng xử lý có liên quan, có khả năng kiểm tra kết quả và có kênh xử lý trường hợp ngoại lệ.

## 6. Ví dụ xuyên suốt: Thiết kế tính năng tiến độ học tập

Một nhóm sản phẩm muốn xây dựng trang “Tiến độ học tập” để học viên biết đã hoàn tất bài nào và nhận chứng chỉ. Hệ thống cần bảo vệ CIA **và** thiết kế quyền riêng tư ngay từ lúc xác định dữ liệu.

### 6.1. Bắt đầu từ mục đích và dữ liệu tối thiểu

| Dữ liệu | Mục đích minh họa | Quyết định thiết kế |
| --- | --- | --- |
| Mã học viên | Liên kết đúng tài khoản với tiến độ | Dùng mã nội bộ thay cho số giấy tờ cá nhân khi có thể. |
| Mã khóa học, trạng thái hoàn thành | Hiển thị tiến độ và kiểm tra điều kiện cấp chứng chỉ | Lưu các trường đủ cho tính năng, tránh thu thập dữ liệu ngoài mục đích. |
| Email | Đăng nhập hoặc gửi thông báo phục vụ khóa học theo thiết kế sản phẩm | Phân biệt thông báo thiết yếu với nội dung tiếp thị; áp dụng cơ sở xử lý và lựa chọn phù hợp cho từng mục đích. |
| Số điện thoại | Không cần cho trang tiến độ nếu không có chức năng phụ thuộc | Không yêu cầu chỉ để hoàn thiện hồ sơ. |
| Dữ liệu truy cập kỹ thuật | Vận hành, điều tra lỗi và bảo vệ hệ thống | Giới hạn nội dung, người xem và thời gian giữ; tránh ghi thông tin không cần thiết. |

Sau khi xác định nhu cầu, nhóm có thể mô tả chính sách theo dạng cấu hình **minh họa**, chưa phải cấu hình hệ thống có thể triển khai trực tiếp:

~~~yaml
dataset: learning_progress
purpose: hien_thi_tien_do_va_xet_chung_chi
fields:
  - learner_id
  - course_id
  - completion_status
  - updated_at
read_access:
  learner: own_records
  assigned_instructor: scoped_records
  support: only_when_handling_authorized_case
sharing: only_approved_purposes_and_recipients
retention: follow_approved_retention_schedule
deletion: apply_when_eligible_and_propagate_to_related_systems
~~~

Các giá trị như **thời hạn giữ thực tế, người nhận dữ liệu, điều kiện chia sẻ và cơ sở xử lý** phải được quyết định theo yêu cầu sản phẩm, đánh giá quyền riêng tư và quy định áp dụng, không suy ra từ ví dụ.

### 6.2. Áp dụng bốn thuộc tính vào luồng nghiệp vụ

~~~mermaid
flowchart TD
    A["Xác định mục đích và dữ liệu tối thiểu"] --> B["Thông báo và thu thập phù hợp"]
    B --> C["Lưu trữ: phân quyền, mã hóa, kiểm tra dữ liệu"]
    C --> D["Sử dụng: kiểm tra quyền theo từng bản ghi"]
    D --> E["Chia sẻ có giới hạn và ghi nhận"]
    E --> F["Rà soát thời hạn lưu giữ"]
    F --> G["Xóa/ẩn danh khi đủ điều kiện"]
    D --> H["Tiếp nhận yêu cầu của chủ thể dữ liệu"]
    H --> I["Xác minh phù hợp và xử lý"]
    I --> C
    I --> G
~~~

- **Bí mật:** học viên A chỉ xem bản ghi của A; người hướng dẫn chỉ được xem lớp mình phụ trách; nhân viên hỗ trợ chỉ xem trong phạm vi xử lý yêu cầu được phép.
- **Toàn vẹn:** tiến độ chỉ đổi bởi sự kiện hoàn thành hợp lệ hoặc thao tác sửa được phân quyền; thao tác lặp không làm tăng số lần hoàn thành sai.
- **Sẵn sàng:** học viên vẫn có thể xem tiến độ hoặc biết rõ tình trạng dịch vụ khi một thành phần lỗi; dữ liệu được sao lưu và có quy trình phục hồi đã kiểm thử.
- **Quyền riêng tư:** mục đích, phạm vi hiển thị/chia sẻ, thời gian lưu và phương thức yêu cầu xem hoặc đính chính được công bố rõ; một mục đích phụ mới phải được xem xét trước khi tái sử dụng dữ liệu.

Nếu nhà quản lý đề xuất chuyển dữ liệu tiến độ sang đối tác quảng cáo, câu hỏi đầu tiên không phải “kết nối API có mã hóa chưa?”, mà là “**mục đích mới này có được phép, được thông báo và có cơ sở phù hợp không; cần dữ liệu ở mức nào; người liên quan có quyền lựa chọn gì?**”. Chỉ sau khi đánh giá hợp lệ mới thiết kế các biện pháp bí mật, toàn vẹn và sẵn sàng cho luồng chia sẻ được chấp thuận.

## 7. Các điểm kiểm soát trong vòng đời dữ liệu cá nhân

Để thực hành **Privacy by Design**, hãy gắn yêu cầu riêng tư vào từng bước thay vì chỉ thêm một trang chính sách ở cuối quá trình phát triển.

| Giai đoạn | Cần quyết định về quyền riêng tư | CIA hỗ trợ như thế nào |
| --- | --- | --- |
| **Thiết kế** | Xác định mục đích, dữ liệu tối thiểu, bên nhận, cơ sở xử lý, rủi ro và trường hợp cần đánh giá tác động. | Xây dựng mô hình đe dọa, yêu cầu phân quyền, tính đúng đắn và khả năng phục hồi. |
| **Thu thập** | Thông báo minh bạch, chỉ thu các trường cần thiết, xử lý lựa chọn phù hợp. | Bảo vệ biểu mẫu, phiên truyền, chống giả mạo và nhập liệu sai. |
| **Lưu trữ** | Phân loại dữ liệu, quy định nơi lưu và thời hạn; hạn chế nhân bản không cần thiết. | Mã hóa, kiểm soát truy cập, ràng buộc dữ liệu và sao lưu an toàn. |
| **Sử dụng** | Chỉ xử lý trong mục đích và phạm vi được xác định; kiểm tra việc tái sử dụng. | Kiểm tra quyền từng thao tác, ghi nhận thay đổi, duy trì dịch vụ. |
| **Chia sẻ** | Kiểm tra người nhận, mục đích, dữ liệu tối thiểu, trách nhiệm của đối tác và điều kiện chuyển giao. | Kênh truyền an toàn, giới hạn quyền, theo dõi truy cập, đối soát dữ liệu. |
| **Lưu giữ và rà soát** | Đặt thời hạn theo loại dữ liệu/mục đích, cập nhật khi điều kiện thay đổi. | Ngăn sửa trái phép lịch giữ, quản trị bản sao và kiểm tra khả năng khôi phục. |
| **Thực hiện quyền** | Tiếp nhận, xác minh cân xứng, xét điều kiện, thực thi và phản hồi yêu cầu. | Bảo vệ người yêu cầu, giữ toàn vẹn trạng thái xử lý, đảm bảo kênh luôn vận hành. |
| **Xóa hoặc ẩn danh** | Xử lý dữ liệu đủ điều kiện ở hệ thống chính, bản sao, hệ thống nhận; ghi nhận ngoại lệ hợp lệ. | Xóa có kiểm soát, tránh phục hồi lại dữ liệu đã xóa, duy trì bản ghi chứng minh tối thiểu khi cần. |

**Đánh giá tác động quyền riêng tư** (privacy impact assessment, PIA/DPIA tùy khung áp dụng) nên xem xét sớm khi luồng xử lý có rủi ro đáng kể: dữ liệu nhạy cảm, quy mô lớn, theo dõi thường xuyên, đối tượng dễ bị ảnh hưởng, xử lý kết hợp nhiều nguồn hoặc chia sẻ phức tạp. Đánh giá cần nêu mục đích, tính cần thiết và tương xứng, rủi ro cho cá nhân, biện pháp giảm thiểu, người chịu trách nhiệm và quyết định còn tồn đọng.

### Lưu giữ, xóa và bản sao lưu cần thống nhất

Một yêu cầu xóa hợp lệ có thể liên quan đến cơ sở dữ liệu chính, bộ nhớ đệm, chỉ mục tìm kiếm, hệ thống phân tích, bản xuất và đối tác. Mỗi nơi cần có người chịu trách nhiệm, cơ chế thực thi hoặc xác nhận, và quy tắc ngoại lệ được phê duyệt.

Với bản sao lưu, không phải hệ thống nào cũng xóa tức thì từng bản ghi một cách an toàn. Có thể cần áp dụng thời hạn tồn tại ngắn nhất phù hợp, hạn chế sử dụng bản sao, bảo vệ truy cập và **tái áp dụng trạng thái xóa/hạn chế xử lý khi phục hồi**. Phương án cụ thể phải được đánh giá cùng yêu cầu kỹ thuật và nghĩa vụ áp dụng; không nên hứa xóa tức thì ở mọi bản sao khi chưa bảo đảm thực hiện được.

## 8. Những tình huống dễ nhầm lẫn

| Tình huống | Thuộc tính liên quan | Bài học |
| --- | --- | --- |
| Cơ sở dữ liệu được mã hóa tốt nhưng thu thập lịch sử vị trí liên tục dù tính năng không cần. | Bí mật có thể tốt; quyền riêng tư vẫn có vấn đề. | Mã hóa không thay thế yêu cầu giới hạn mục đích và tối thiểu hóa. |
| Người dùng được chọn không nhận tiếp thị, nhưng hệ thống gửi thông tin sang công cụ tiếp thị theo trạng thái cũ. | Quyền kiểm soát và toàn vẹn. | Lựa chọn cần đồng bộ đúng, có thể kiểm tra việc áp dụng. |
| Nhân viên hỗ trợ dùng tài khoản chung để chỉnh hồ sơ khách hàng. | Bí mật và toàn vẹn. | Cần xác thực cá nhân, phân quyền và truy vết phù hợp. |
| Sau sự cố, bản sao lưu phục hồi cả thông tin đã được xóa hợp lệ trước đó. | Sẵn sàng và quyền riêng tư. | Khôi phục thành công về kỹ thuật còn cần đối soát các yêu cầu xóa/hạn chế. |
| Để điều tra lỗi, ứng dụng ghi toàn bộ nội dung hồ sơ cá nhân vào log. | Sẵn sàng, bí mật và quyền riêng tư. | Quan sát hệ thống chỉ nên thu dữ liệu thực sự cần, với quyền và hạn lưu giữ riêng. |
| Một người xem dữ liệu của chính mình nhưng gặp lỗi suốt nhiều ngày. | Sẵn sàng và khả năng thực hiện quyền. | Cần kênh thay thế hoặc quy trình xử lý sự cố phù hợp. |

Không có thuộc tính nào nên được tối ưu cô lập. Ví dụ, tăng số lượng bản sao có thể cải thiện sẵn sàng nhưng làm tăng diện tích dữ liệu cần bảo vệ và xóa; giữ log chi tiết giúp truy vết nhưng cũng có thể làm tăng lượng dữ liệu cá nhân được xử lý. Cách giải quyết là **chọn biện pháp đủ cho mục đích, đo rủi ro còn lại và đánh giá tác động xuyên suốt vòng đời**.

## 9. Câu hỏi kiểm tra thiết kế trước khi phát hành

Trong một buổi rà soát sản phẩm có dữ liệu cá nhân, nhóm sản phẩm, kỹ thuật, vận hành và người phụ trách quyền riêng tư có thể cùng trả lời:

1. **Mục đích:** Tính năng thực sự cần dữ liệu nào? Có trường nào có thể bỏ, rút ngắn thời gian giữ hoặc thay bằng dữ liệu tổng hợp?
2. **Minh bạch:** Thông báo với người dùng có phản ánh đúng luồng xử lý và những người nhận dữ liệu không?
3. **Cơ sở và lựa chọn:** Mỗi mục đích đã được xem xét về căn cứ xử lý và quyền lựa chọn phù hợp chưa?
4. **Bí mật:** Ai có quyền đọc/xuất/chia sẻ? Quyền có được kiểm tra phía máy chủ theo từng tài nguyên? Log, bản xuất và tài khoản dịch vụ có được bảo vệ không?
5. **Toàn vẹn:** Ai được sửa? Làm sao phát hiện sửa sai, xử lý đồng thời, đối soát và đính chính dữ liệu?
6. **Sẵn sàng:** Khi thành phần hỏng, người dùng chịu ảnh hưởng gì? Có sao lưu, thử khôi phục và mục tiêu phục hồi phù hợp không?
7. **Chia sẻ:** Dữ liệu tối thiểu nào đến từng đối tác? Có cơ chế quản trị việc dùng tiếp, lưu giữ, yêu cầu xóa và sự cố không?
8. **Lưu giữ/xóa:** Lịch lưu giữ và điểm bắt đầu tính thời hạn là gì? Có bao quát cache, log, chỉ mục, phân tích và bản sao lưu không?
9. **Thực hiện quyền:** Có kênh tiếp nhận, xác minh cân xứng, quyết định ngoại lệ, thực thi và phản hồi? Trạng thái có truyền đến hệ thống liên quan không?
10. **Rủi ro:** Có cần PIA/DPIA hoặc đánh giá bổ sung trước khi ra mắt? Ai chấp nhận rủi ro còn lại và theo dõi hành động khắc phục?

Để kiểm chứng trong vận hành, có thể theo dõi **tỷ lệ truy cập bị từ chối đúng theo chính sách**, số lần truy cập ngoài phạm vi được phát hiện, tỷ lệ kiểm thử khôi phục thành công, số lỗi sai lệch dữ liệu, thời gian xử lý yêu cầu hợp lệ của chủ thể dữ liệu, số dữ liệu quá hạn chưa xử lý và mức độ hoàn tất yêu cầu xóa ở các hệ thống liên quan. Các chỉ số phải được định nghĩa cẩn thận để tránh biến việc thu thập số liệu thành một nguồn dữ liệu cá nhân mới không cần thiết.

## 10. Tự kiểm tra hiểu bài

**Tình huống 1.** Ứng dụng mã hóa dữ liệu cá nhân khi lưu và truyền. Nhóm sản phẩm muốn sử dụng lịch sử học tập để quảng cáo một dịch vụ khác mà trước đó chưa xác định mục đích này.

**Hỏi:** Mã hóa đã đủ để bảo đảm quyền riêng tư chưa?

**Gợi ý trả lời:** Chưa. Mã hóa hỗ trợ **bí mật**, nhưng mục đích sử dụng mới vẫn cần được đánh giá về tính phù hợp, cơ sở xử lý, minh bạch, mức dữ liệu cần thiết và quyền của chủ thể dữ liệu trước khi triển khai.

**Tình huống 2.** Một học viên gửi yêu cầu sửa tiến độ bị ghi nhầm. Hệ thống ghi lại giá trị mới ở cơ sở dữ liệu chính, nhưng báo cáo chứng chỉ vẫn dùng bản sao cũ.

**Hỏi:** Những thuộc tính nào bị ảnh hưởng?

**Gợi ý trả lời:** **Toàn vẹn** bị ảnh hưởng vì các hệ thống không nhất quán; **quyền kiểm soát riêng tư** cũng bị ảnh hưởng nếu yêu cầu đính chính hợp lệ chưa được thực thi đầy đủ. Cần rà soát nguồn dữ liệu, luồng đồng bộ, cách đối soát và thông báo kết quả.

**Tình huống 3.** Một nhóm vận hành giữ mọi bản sao lưu mãi mãi để đề phòng sự cố. Người dùng có thể đăng nhập và yêu cầu xóa tài khoản, nhưng dữ liệu còn nguyên trong nhiều bản sao lịch sử.

**Hỏi:** Tăng sẵn sàng có biện minh cho cách lưu giữ này không?

**Gợi ý trả lời:** Không thể tự động biện minh. **Sẵn sàng** cần được cân bằng với mục đích và thời hạn lưu giữ hợp lệ. Nhóm phải có lịch hết hạn bản sao, biện pháp bảo vệ, quy trình xử lý yêu cầu xóa trong giới hạn áp dụng và cách tránh tái xuất hiện dữ liệu đã xóa sau khôi phục.

## Ghi nhớ

- **Confidentiality — Bí mật:** chỉ chủ thể có thẩm quyền được biết dữ liệu.
- **Integrity — Toàn vẹn:** dữ liệu đúng, nhất quán và chỉ thay đổi hợp lệ.
- **Availability — Sẵn sàng:** người có quyền sử dụng được dữ liệu và dịch vụ khi cần.
- **Privacy — Quyền riêng tư và quyền kiểm soát:** dữ liệu cá nhân được xử lý đúng mục đích, tối thiểu, minh bạch, có cơ sở phù hợp; quyền và yêu cầu của chủ thể dữ liệu được thực hiện trong phạm vi áp dụng.

**Một hệ thống đáng tin cậy cần cả CIA lẫn quyền riêng tư, được thiết kế và kiểm chứng xuyên suốt vòng đời dữ liệu cá nhân.**
