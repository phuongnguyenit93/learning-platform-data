# Thiết kế để người dùng làm đúng: Human factors trong Secure Design

## 1. Tại sao hành vi người dùng là một phần của thiết kế bảo mật?

Một nhân viên cần chia sẻ báo cáo với nhóm dự án. Giao diện đặt tùy chọn **“Bất kỳ ai có liên kết”** làm mặc định, còn **“Chỉ người được mời”** nằm trong cài đặt nâng cao. Nhân viên hoàn thành công việc nhanh nhưng vô tình công khai dữ liệu. Hệ thống có phân quyền, song lựa chọn tương tác đã khiến hành động nguy hiểm trở thành con đường dễ nhất.

Đây không chỉ là lỗi cá nhân. Người dùng có mục tiêu, áp lực thời gian, giới hạn chú ý, thói quen và kỳ vọng hình thành từ những sản phẩm khác. Một thiết kế yêu cầu mọi người luôn đọc kỹ từng cảnh báo và nhớ toàn bộ chính sách sẽ dễ thất bại trong vận hành thực tế.

**Thiết kế để người dùng làm đúng** là tổ chức hệ thống, giao diện và quy trình sao cho hành động hợp lệ, an toàn và phù hợp với mục tiêu trở thành lựa chọn rõ ràng, dễ thực hiện. Khi người dùng mắc lỗi, hệ thống cần giới hạn tác hại và giúp phát hiện, phục hồi. Kiểm soát phía backend vẫn phải cưỡng chế chính sách nếu người dùng chọn sai, bị lừa hoặc bỏ qua giao diện.

Trong module **Secure Design Principles**, chủ đề này kết nối yếu tố con người với các nguyên tắc **đặc quyền tối thiểu**, **mặc định an toàn**, **phòng vệ chiều sâu**, **xử lý lỗi theo hướng bảo vệ**, **ranh giới tin cậy** và **giảm bề mặt tấn công**. Thiết kế tương tác tốt là một phần của kiến trúc an toàn, không chỉ là làm giao diện dễ nhìn.

### Kết quả học tập

Sau bài học, người học có thể:

1. Nhận diện hành vi sai do giao diện, mô hình quyền, ngôn ngữ hoặc quy trình gây ra.
2. Mô hình hóa mục tiêu của người dùng, thao tác an toàn và các trường hợp dùng sai.
3. Thiết kế mặc định an toàn, cảnh báo theo ngữ cảnh và xác nhận theo mức rủi ro.
4. Gắn giao diện với authorization tại backend, xác thực và đường phục hồi.
5. Đánh giá hiệu quả bằng các phép thử tác vụ và chỉ số về kết quả bảo mật.

## 2. Human factors là gì trong bảo mật?

**Human factors** nghiên cứu cách nhận thức, hành vi, môi trường và cách tổ chức công việc tác động đến khả năng thực hiện một nhiệm vụ. Trong bảo mật, một số cơ chế thường gặp là:

- **Tải nhận thức (cognitive load):** quá nhiều thông tin khiến người dùng phải đoán hoặc bỏ qua chi tiết quan trọng.
- **Thiếu chú ý có chọn lọc:** người dùng tập trung vào việc gửi tài liệu hoặc triển khai dịch vụ, ít chú ý đến giới hạn quyền.
- **Mô hình tư duy không khớp:** người dùng nghĩ “riêng tư” nghĩa là không ai khác đọc được, trong khi quản trị viên có thể truy cập theo chính sách.
- **Quen cảnh báo (habituation):** các hộp thoại tương tự xuất hiện liên tục khiến thao tác bấm xác nhận trở thành phản xạ.
- **Áp lực công việc:** thời gian gấp khiến người dùng tìm đường tắt, chia sẻ tài khoản hoặc bỏ qua quy trình phê duyệt khó dùng.
- **Tác động xã hội:** yêu cầu từ người tự xưng là quản trị viên, đồng nghiệp hoặc lãnh đạo khiến người dùng cấp quyền trái ý định ban đầu.
- **Nhầm bối cảnh:** thao tác ở production thay vì staging, chọn nhầm tenant hoặc email người nhận có tên gần giống nhau.

Human factors không có nghĩa “người dùng là mắt xích yếu nhất” rồi kết thúc bằng khóa học nâng cao nhận thức. Cách tiếp cận hữu ích hơn là **dự đoán lỗi thường xảy ra và thiết kế hệ thống chịu được chúng**.

### Ba tuyến phòng vệ tương ứng với hành vi

| Tuyến phòng vệ | Mục tiêu | Ví dụ |
| --- | --- | --- |
| Phòng ngừa sai sót | Giảm xác suất chọn nhầm | Mặc định chia sẻ trong nhóm, mô tả quyền ngay cạnh lựa chọn |
| Giới hạn ảnh hưởng | Giảm phạm vi và thời gian khi người dùng sai | Quyền đọc, giới hạn tenant, liên kết hết hạn, hạn mức thao tác |
| Phát hiện và phục hồi | Rút ngắn thời gian tồn tại của lỗi | Audit, trang quản lý quyền, nút thu hồi, cảnh báo hoạt động lạ |

Ba tuyến cần vận hành đồng thời. Một giao diện có cảnh báo đẹp vẫn không đủ nếu API cho phép tự nâng quyền.

## 3. Xác định thế nào là “làm đúng”

Hành động đúng phải được định nghĩa theo mục tiêu nghiệp vụ và ràng buộc hệ thống, không theo thói quen của người thiết kế.

Ví dụ người dùng muốn: **“Cho nhóm pháp chế đọc tài liệu trong bảy ngày.”**

Từ đó suy ra:

1. **Đối tượng:** nhóm pháp chế đã định danh, cùng tổ chức hoặc theo chính sách chia sẻ bên ngoài.
2. **Phạm vi:** chỉ tài liệu được chọn, đúng tenant và đúng phiên bản.
3. **Hành động:** xem; không tự động bao gồm sửa, tải xuống, chia sẻ tiếp hoặc xóa.
4. **Thời hạn:** bảy ngày rồi hết quyền, có thể gia hạn qua quy trình hợp lệ.
5. **Bằng chứng:** ai đã cấp quyền, người nhận nào, lúc nào và chính sách nào cho phép.
6. **Phục hồi:** có thể thu hồi quyền và xem lịch sử truy cập.

Đối với tài liệu marketing công khai, chia sẻ rộng có thể hợp lệ. Đối với dữ liệu khách hàng nhạy cảm, hành động tương tự có thể bị cấm. **Mặc định an toàn phụ thuộc loại dữ liệu, người dùng, môi trường và chính sách áp dụng.**

### Phân loại lỗi để chọn biện pháp

| Loại | Biểu hiện | Thiết kế giúp ích |
| --- | --- | --- |
| **Slip**: thao tác nhầm | Chọn nhầm người nhận gần giống tên | Hiển thị email/đơn vị, xác nhận người nhận, có thể hoàn tác |
| **Mistake**: hiểu sai | Tưởng quyền “Editor” chỉ được bình luận | Mô tả rõ các hành động được cấp, ví dụ trực tiếp |
| **Workaround**: tìm đường vòng | Gửi dữ liệu qua tài khoản cá nhân khi quy trình nội bộ quá khó | Tạo đường chia sẻ hợp lệ nhanh hơn, giới hạn dữ liệu được xuất |
| **Misuse/abuse**: lạm dụng | Gọi trực tiếp API để vượt role | Authorization phía server, kiểm toán, cảnh báo, phản ứng sự cố |

Giao diện có thể giảm lỗi vô ý. Với lạm dụng có chủ ý, hệ thống vẫn cần thực thi quyền tại ranh giới tin cậy.

## 4. Phân tích hành trình người dùng theo rủi ro

Không chỉ review một nút “Cho phép”. Cần đi từ mục tiêu ban đầu đến trạng thái cuối, kể cả khi mạng lỗi hoặc người dùng dừng giữa chừng.

~~~mermaid
flowchart TD
    A["Người dùng có mục tiêu công việc"] --> B["Chọn tài nguyên và thao tác"]
    B --> C["UI hiển thị người nhận, quyền, thời hạn"]
    C --> D{"Backend: chính sách cho phép?"}
    D -->|Không| E["Dừng an toàn, giải thích và gợi ý hợp lệ"]
    D -->|Có| F{"Mức tác động cao?"}
    F -->|Không| G["Thực thi với quyền nhỏ nhất"]
    F -->|Có| H["Xác minh ý định hoặc phê duyệt bổ sung"]
    H --> G
    G --> I["Trả trạng thái thực tế và bằng chứng"]
    I --> J["Theo dõi, thu hồi, sửa sai"]
~~~

Ở mỗi điểm trong luồng, đặt năm câu hỏi:

1. **Người dùng thấy gì?** Đối tượng, môi trường, tác động và trạng thái có rõ không?
2. **Người dùng có thể hiểu sai điều gì?** Từ ngữ, biểu tượng, mặc định hoặc quyền có dễ gây ngộ nhận?
3. **Họ sẽ làm gì khi vội?** Hành động thuận tiện nhất có phải hành động hợp lệ không?
4. **Lỗi gây tác động gì?** Rò rỉ dữ liệu, mất toàn vẹn, nâng quyền, gián đoạn dịch vụ hay vi phạm tenant?
5. **Ai có thể vượt luồng UI?** Backend có tự đánh giá quyền, dữ liệu đáng tin và thời điểm thực thi không?

### Bản đồ hành trình cấp quyền

| Bước | Khả năng sai | Thiết kế khuyến nghị |
| --- | --- | --- |
| Chọn tài liệu | Nhầm tài liệu/tenant | Hiển thị tên đầy đủ, phân loại và tenant |
| Nhập người nhận | Nhầm email hoặc đối tác ngoài tổ chức | Hiển thị email, miền, tổ chức, cảnh báo đích bên ngoài |
| Chọn vai trò | Cấp Editor khi chỉ cần đọc | Mặc định Viewer, mô tả quyền cụ thể |
| Chọn thời hạn | Để quyền vô hạn | Đề xuất thời hạn phù hợp chính sách, cho gia hạn khi cần |
| Xác nhận | Không nhận ra phạm vi | Tóm tắt tài nguyên, người nhận, vai trò, thời hạn |
| Chờ kết quả | Tưởng thất bại và gửi lặp lại | Trạng thái rõ, request ID, idempotency |
| Sau khi cấp | Không nhớ ai đang có quyền | Trang quản lý, thu hồi, audit và nhắc xem lại |

## 5. Mặc định an toàn phải hỗ trợ hoàn thành công việc

**Secure defaults** là quyết định bảo vệ người dùng khi họ chưa thay đổi cấu hình. Trạng thái mặc định nên giảm quyền, giảm phạm vi dữ liệu và rút ngắn thời gian phơi bày.

Một số ví dụ:

- Tài liệu mới riêng tư theo chính sách và chỉ chia sẻ cho người được cấp quyền.
- Tài khoản mới không có quyền admin hoặc khả năng xuất toàn bộ dữ liệu.
- API token mới chỉ có các scope thực sự cần và thời hạn hợp lệ.
- Đối với bộ lọc dữ liệu, mặc định phạm vi người dùng hoặc nhóm thay vì tất cả tenant.
- Khi yêu cầu cấp quyền thất bại, không tự chuyển sang quyền rộng hơn chỉ để hoàn thành thao tác.
- Khi không thể đánh giá policy, hành động nhạy cảm dừng an toàn; giao diện nói rõ trạng thái.

### Đánh giá một giá trị mặc định

| Tiêu chí | Câu hỏi |
| --- | --- |
| Mức thiệt hại | Nếu người dùng không đổi cấu hình, tài sản nào có thể bị lộ? |
| Mục tiêu | Hành động phổ biến và hợp lệ có thực hiện được không? |
| Minh bạch | Người dùng có biết ai được xem/sửa/xóa? |
| Ngoại lệ | Khi cần quyền rộng hơn, có đường xin quyền rõ ràng và được kiểm tra? |
| Phục hồi | Có giới hạn thời hạn, thu hồi, rollback khi phù hợp? |

Thiết kế chỉ đơn giản khóa hết tính năng có thể đẩy người dùng sang email cá nhân, tài khoản dùng chung hoặc công cụ ngoài. Cần tạo **con đường hợp lệ đủ dễ sử dụng** để lối tắt nguy hiểm ít hấp dẫn.

## 6. Giảm tải nhận thức: nói điều người dùng cần biết

### 6.1. Giải thích ngay lúc ra quyết định

Hướng dẫn chính sách ở một trang dài ít hiệu quả nếu người dùng phải tự nhớ và áp dụng sau nhiều bước. **Just-in-time guidance** đưa thông tin đúng lúc, gắn với thao tác đang thực hiện.

**Thông báo chưa đủ:** “Thao tác này có thể gây rủi ro. Bạn chắc chắn không?”

**Thông báo hữu ích:**

> Bạn sắp chia sẻ **Báo cáo quý IV** với **ngoc@example.net** (ngoài tổ chức). Người nhận có thể **xem và tải xuống** cho đến **18/12/2026**. Bạn có thể thu hồi trong mục **Quản lý chia sẻ**.

Ví dụ trên đưa đủ bốn yếu tố: **đối tượng, hành động, thời hạn và khả năng sửa sai**. Dữ liệu ví dụ chỉ minh họa; sản phẩm thực phải tính từ dữ liệu và quyền đang có.

### 6.2. Dùng tên quyền gần với hành động

Các tên Viewer, Editor, Owner, Admin không mặc nhiên có cùng ý nghĩa trong mọi sản phẩm. Giao diện nên giải thích hành động có thể thực hiện và thống nhất với policy phía sau.

| Vai trò minh họa | Xem | Sửa | Chia sẻ tiếp | Đổi quyền người khác |
| --- | --- | --- | --- | --- |
| Người xem | Có | Không | Không | Không |
| Người biên tập | Có | Có | Theo chính sách | Không |
| Chủ sở hữu | Có | Có | Theo chính sách | Theo chính sách |

Đây là ví dụ để thiết kế UI, không phải bộ quyền chuẩn. Nếu backend định nghĩa Viewer có thể tải xuống hoặc Owner không được chuyển sở hữu, mô tả giao diện phải phản ánh chính xác quy tắc đó.

### 6.3. Sắp xếp thông tin theo mức độ liên quan

- Đưa lựa chọn thường dùng, an toàn và hợp lệ lên trước.
- Dùng **progressive disclosure** cho cấu hình nâng cao, nhưng không giấu cảnh báo quan trọng.
- Tránh thuật ngữ kỹ thuật nội bộ tại nơi người dùng chỉ cần biết “ai được quyền”.
- Không dùng màu làm tín hiệu duy nhất; kèm chữ và mô tả cụ thể.
- Không đặt hai nút rất giống nhau cho “Lưu nháp” và “Áp dụng toàn tổ chức”.
- Giữ ngôn ngữ, tên vai trò và vị trí thao tác nhất quán giữa các màn hình.

## 7. Xác nhận theo mức độ rủi ro, tránh mệt mỏi cảnh báo

Cảnh báo liên tục khiến người dùng bấm xác nhận theo thói quen. **Ma sát bảo mật (security friction)** chỉ hữu ích khi nó giảm được hành động sai hoặc tăng khả năng quyết định có hiểu biết.

| Mức tác động | Ví dụ | Cách thiết kế |
| --- | --- | --- |
| Thấp, dễ hoàn tác | Thay đổi tùy chọn hiển thị cá nhân | Phản hồi rõ, có Undo |
| Trung bình | Cấp quyền xem một tài liệu nội bộ | Tóm tắt quyền, người nhận, thời hạn |
| Cao | Chia sẻ hồ sơ nhạy cảm ra ngoài tổ chức | Xác minh người nhận, cảnh báo theo loại dữ liệu, chính sách phê duyệt |
| Rất cao, khó đảo ngược | Xóa database production, cấp admin toàn hệ thống | Xác thực tăng cường, xác nhận tài nguyên cụ thể, phân tách trách nhiệm |

### Xác nhận có ngữ cảnh

Ví dụ cho một thao tác xóa production:

> Bạn chuẩn bị xóa **orders-prod-eu-1**. Thao tác có thể ảnh hưởng đến khoảng **2,4 triệu bản ghi** (ví dụ giả định). Bản sao lưu gần nhất đã được xác minh lúc **09:15 UTC**. Việc xóa cần phê duyệt từ nhóm vận hành. Hãy nhập đúng tên database để xác nhận yêu cầu.

Nhập lại tên chỉ giúp giảm thao tác nhầm; nó **không thay thế** xác thực, authorization hoặc approval ở backend. Nếu thao tác không thể phục hồi, phải nói rõ. Không hứa có thể hoàn tác khi chưa kiểm chứng backup và quy trình restore.

Tránh dark patterns: mặc định chọn “Cho phép toàn quyền”, giấu nút từ chối, dùng thông điệp gây áp lực giả hoặc cố tình làm việc rút quyền khó hơn cấp quyền.

## 8. Thiết kế cấp quyền tối thiểu theo tác vụ

Nếu hệ thống chỉ có “không được làm gì” và “toàn quyền”, người dùng khó thực hiện nguyên tắc least privilege. Nên cấp những **khả năng cụ thể**, trong phạm vi tài nguyên và thời hạn cụ thể.

Ví dụ một ứng dụng lập lịch muốn xem thời gian rảnh/bận:

~~~text
Ứng dụng Lập lịch nhóm muốn:

  Xem thời gian rảnh/bận của bạn trong 30 ngày tới
  Phạm vi: Lịch công việc

Ứng dụng sẽ không được:
  Xem nội dung cuộc họp hoặc khách mời
  Sửa, tạo hoặc xóa sự kiện

[Cho phép xem rảnh/bận]    [Từ chối]
~~~

Luồng này chỉ có giá trị khi access token và backend thật sự giới hạn đúng scope. Không thể hiển thị “chỉ đọc” trong UI nhưng cấp một token có quyền sửa.

### Các nguyên tắc cấp quyền

1. Xin quyền tại **thời điểm cần tính năng**, hạn chế xin sẵn quyền rộng khi chưa dùng.
2. Chọn phạm vi và thời hạn hẹp nhất hoàn thành nhiệm vụ.
3. Giải thích người nhận, dữ liệu và hành động được phép bằng từ ngữ quen thuộc.
4. Dùng quyền tạm thời, phê duyệt và just-in-time access cho hoạt động quản trị.
5. Tạo trang dễ tìm để xem lại, giảm và thu hồi quyền.
6. Kiểm tra quyền **theo mỗi request**, theo tài nguyên, danh tính và tenant.

## 9. Xác thực dễ dùng, có khả năng chống phishing

Một trải nghiệm xác thực phức tạp khiến người dùng tìm cách tránh bảo mật; một luồng quá dễ dãi lại tạo đường chiếm tài khoản. Thiết kế nên ưu tiên cơ chế mạnh nhưng thuận tiện, ví dụ **passkeys/WebAuthn** khi phù hợp. Trong cấu hình đúng, WebAuthn ràng buộc xác thực với origin, giúp chống nhiều hình thức phishing thường gặp.

### Hướng dẫn thực hành

- Dùng thông báo đăng nhập rõ sản phẩm, phiên đang yêu cầu và hành động tiếp theo.
- Hạn chế vòng lặp MFA push; chống **MFA fatigue** bằng rate limit, xác thực theo challenge và đường báo cáo.
- Không yêu cầu người dùng chia sẻ OTP, mã phục hồi hoặc secret qua cuộc gọi hỗ trợ.
- Thực hiện **step-up authentication** với thao tác có tác động lớn và yêu cầu bằng chứng xác thực còn mới.
- Cho người dùng xem phiên đăng nhập và thiết bị đang hoạt động; hỗ trợ đăng xuất hoặc thu hồi khi phù hợp.
- Bảo vệ quy trình khôi phục tài khoản tương đương với cơ chế đăng nhập chính.

**Prompt kém:** “Có người muốn đăng nhập, cho phép không?”

**Prompt tốt hơn:** “Bạn vừa yêu cầu đăng nhập **Cổng quản trị** trên **Windows/Chrome**? Nếu không phải bạn, chọn **Từ chối** và báo cáo.” Thông tin thiết bị hoặc vị trí đôi khi chỉ là ước tính, không phải bằng chứng duy nhất về tính hợp lệ.

Một cú bấm “Đồng ý” không chứng minh được ý định chưa bị thao túng. Backend phải kiểm tra challenge, phiên, origin và chính sách xác thực theo cơ chế sử dụng.

## 10. Recovery phải an toàn cả với người dùng và người hỗ trợ

Người dùng có thể mất điện thoại, thay thiết bị, quên mã dự phòng hoặc bị khóa tài khoản giữa sự cố. Nếu recovery quá khó, họ tìm workaround; nếu quá dễ, kẻ tấn công chỉ cần lừa bộ phận hỗ trợ.

Luồng tốt cần:

1. Khuyến khích thiết lập phương thức dự phòng an toàn khi tài khoản còn khỏe mạnh.
2. Hiển thị rõ các bước khôi phục, thời gian và bằng chứng cần thiết theo chính sách.
3. Tránh câu hỏi bảo mật dễ đoán hoặc thông tin công khai làm bằng chứng duy nhất.
4. Chống enumeration, rate limit, phát hiện bất thường và xác minh qua nhiều kênh độc lập khi cần.
5. Đối với tài khoản đặc quyền, yêu cầu phê duyệt, ghi audit và cấp quyền tạm thời.
6. Thông báo thay đổi phương thức khôi phục qua kênh tin cậy đang tồn tại; hỗ trợ phản đối hoặc khóa tạm thời.
7. Kiểm tra runbook break-glass trước sự cố và thu hồi quyền đặc biệt sau khi sử dụng.

Mọi số điện thoại, email dự phòng, tài khoản hỗ trợ và thiết bị đều là **ranh giới tin cậy**. Nếu đổi số điện thoại chỉ cần cung cấp ngày sinh và gọi tổng đài, lớp MFA ở phía trước có thể bị bỏ qua hoàn toàn.

## 11. Thất bại an toàn: hỗ trợ người dùng mà không mở rộng quyền

Thông báo “Something went wrong” không cho biết có quyền nào đã được cấp hay chưa. Người dùng có thể thử lặp nhiều lần, chuyển sang thao tác rộng hơn hoặc gửi dữ liệu bằng kênh ngoài luồng.

### Quy tắc thông báo lỗi

- Nêu tác vụ nào thất bại; cho biết hệ thống đã thực hiện được đến bước nào.
- Chỉ hướng khắc phục hợp lệ: thử lại, liên hệ chủ sở hữu hoặc xin phê duyệt.
- Không in secret, token, stack trace, policy nội bộ hoặc thông tin tài khoản nhạy cảm.
- Tránh tiết lộ tài khoản có tồn tại hay không khi không cần thiết, như trong quên mật khẩu.
- Không tự cấp quyền rộng hơn khi policy engine hoặc kết nối gặp lỗi.
- Hỗ trợ retry và idempotency để không tạo yêu cầu trùng hoặc thực thi lại thao tác phá hủy.

Ví dụ khi policy engine không hoạt động:

~~~text
Chưa thể hoàn tất chia sẻ

Hệ thống hiện chưa xác minh được quyền chia sẻ của bạn.
Không có quyền mới nào được cấp cho yêu cầu này.
Hãy thử lại sau hoặc liên hệ quản trị viên với mã REQ-82F3.
~~~

**Điều kiện quan trọng:** chỉ khẳng định “không có quyền nào được cấp” nếu backend đã biết chắc request chưa commit. Với xử lý bất đồng bộ không rõ kết quả, hiển thị **“Đang xác minh trạng thái yêu cầu”**, cho tra cứu theo request ID và tránh gửi lặp. UI không được báo trạng thái dựa vào suy đoán từ timeout.

## 12. Giao diện giúp ra quyết định, backend cưỡng chế chính sách

Một nút bị ẩn không phải kiểm soát truy cập. API có thể được gọi trực tiếp, request có thể bị sửa, gửi lại hoặc race giữa lúc xác nhận và lúc ghi.

**Luồng đúng:** giao diện hỗ trợ người dùng chọn và hiểu; backend lấy danh tính đã xác thực, trạng thái tài nguyên đáng tin cậy và policy; sau đó kiểm tra quyền ngay tại ranh giới thực thi.

~~~mermaid
sequenceDiagram
    participant U as Người dùng
    participant UI as Giao diện
    participant API as Backend API
    participant P as Policy Engine
    participant DB as Data Store
    U->>UI: Mời cộng tác viên
    UI->>U: Hiển thị đích, quyền và thời hạn
    U->>UI: Xác nhận
    UI->>API: Gửi yêu cầu cấp quyền
    API->>P: Đánh giá principal, tenant, resource, scope
    P-->>API: Permit / Deny
    alt Cho phép và điều kiện còn đúng
        API->>DB: Commit cấp quyền an toàn
        DB-->>API: Trạng thái đã ghi
        API-->>UI: Thành công + grant ID
    else Từ chối hoặc lỗi chính sách
        API-->>UI: Không cấp quyền
    end
    UI-->>U: Hiển thị trạng thái cuối
~~~

### Pseudocode minh họa phía server

~~~typescript
type GrantRequest = {
  documentId: string;
  recipientId: string;
  role: "viewer" | "editor";
  expiresAt: string;
  idempotencyKey: string;
};

async function createShare(request: GrantRequest, user: AuthenticatedUser) {
  const document = await loadDocument(request.documentId);
  const recipient = await loadRecipient(request.recipientId);
  if (!document || !recipient) return safeNotFound();

  const result = await policy.evaluate({
    actorId: user.id,
    action: "share",
    documentId: document.id,
    tenantId: document.tenantId,
    recipientId: recipient.id,
    role: request.role,
    expiresAt: request.expiresAt
  });

  if (result !== "permit") return safeDenied();

  // Transaction thực tế cần tái kiểm tra điều kiện có thể đổi,
  // bảo đảm idempotency và quy tắc ghi audit.
  const grant = await commitGrantWithPolicyChecks({
    document, recipient, request, actorId: user.id
  });

  await recordSecurityEvent("document.share", user.id, grant.id);
  return { status: "created", grantId: grant.id };
}
~~~

Đây là **mô hình hướng dẫn**, không phải mã production hoàn chỉnh. Hệ thống thực phải xác minh đầu vào, hạn quyền, danh tính và tenant, tính nguyên tử, audit đáng tin cậy, giới hạn tốc độ, lỗi mạng và nguy cơ thay đổi trạng thái giữa lúc kiểm tra với lúc ghi (TOCTOU).

Sự xác nhận rõ ràng ở UI **giảm sai sót**; authorization chính xác ở backend **ngăn vượt quyền**. Cần cả hai.

## 13. Thiết kế cho người vận hành có quyền cao

Human factors ảnh hưởng cả developer, SRE, DBA, nhân viên hỗ trợ và quản trị viên. Những người này thực hiện các thao tác hiếm gặp nhưng hậu quả lớn.

### Những kiểm soát có ích

- **Nhận diện môi trường rõ bằng chữ:** production/staging, vùng, tenant và ID tài nguyên xuất hiện trong tiêu đề, preview và xác nhận.
- **Phân tách tài khoản/quyền:** quyền thông thường không đủ xóa production; nâng quyền theo phiên cho mục đích được duyệt.
- **Preview/dry run:** cho thấy bản ghi, tài nguyên hoặc chính sách sẽ thay đổi trước khi apply.
- **Giới hạn blast radius:** triển khai theo nhóm nhỏ, ngưỡng số lượng và chặn thao tác hàng loạt bất thường.
- **Rollback có chứng cứ:** snapshot/versioning và quy trình restore đã thử nghiệm, không hứa có thể đảo ngược khi chưa có cơ sở.
- **Audit và nhận diện thay đổi:** ai làm, tại sao, ở môi trường nào, trước và sau ra sao.

Ví dụ dashboard có nút “Xóa cache” nằm cùng vị trí tại staging và production. Dùng màu nền khác nhau vẫn có thể gây nhầm. Thiết kế tốt hiển thị **tên môi trường và tài nguyên**, kiểm tra quyền, giới hạn thao tác và xác nhận theo phạm vi.

### Runbook cũng là một giao diện

Một runbook bắt người vận hành tự thay placeholder trong nhiều dòng lệnh có thể tạo lỗi nặng không kém một màn hình xấu. Runbook nên có điều kiện bắt đầu/dừng, tham số đích rõ, kiểm tra trước/sau, ví dụ output, đường escalation và cách rollback an toàn. Tên môi trường phải được xác minh bằng công cụ, không trông chờ người vận hành nhớ.

## 14. Khi kẻ tấn công khai thác chính luồng hợp lệ

Các hành vi xã hội có thể biến một quy trình hợp lệ thành đường tấn công:

| Kịch bản | Cơ chế bị khai thác | Kiểm soát thiết kế |
| --- | --- | --- |
| Consent phishing | Người dùng tin tên ứng dụng và cấp nhiều scope | Hiển thị nhà cung cấp, scope cụ thể, quyền thu hồi |
| MFA prompt bombing | Người dùng bấm chấp thuận để hết thông báo | Giới hạn số prompt, chống phishing, báo cáo dễ tìm |
| Giả mạo hỗ trợ | Người dùng tin người tự xưng là admin | Kênh xác minh độc lập, không thu thập OTP/secret |
| Email/URL gần giống | Người dùng chỉ nhìn vài ký tự | Hiển thị miền đầy đủ, xác minh danh tính nhận |
| Yêu cầu “khẩn cấp” giả | Người dùng bỏ quy trình vì áp lực | Break-glass được duyệt, quyền tạm và audit |
| Cảnh báo xuất hiện liên tục | Người dùng bỏ qua mọi cảnh báo | Chỉ cảnh báo theo ngữ cảnh, ưu tiên tác động lớn |

Một checkbox “Tôi hiểu rủi ro” không đủ để cấp quyền quản trị diện rộng. Kể cả khi người dùng xác nhận, backend vẫn phải kiểm soát scope, approval, thời hạn, lịch sử hoạt động và khả năng thu hồi.

## 15. Tính tiếp cận cũng là yêu cầu bảo mật

Hệ thống chỉ giúp người dùng làm đúng nếu họ **có thể nhận biết và tương tác**. Người dùng có thể sử dụng bàn phím, screen reader, thiết bị nhỏ, mạng yếu hoặc giao diện đã bản địa hóa.

Các kiểm soát thiết thực:

1. Nhãn rõ ràng và thứ tự focus hợp lý; hỗ trợ bàn phím cho thao tác chấp thuận/từ chối.
2. Không dùng màu làm dấu hiệu duy nhất cho “an toàn” hoặc “nguy hiểm”.
3. Cảnh báo quan trọng được công cụ hỗ trợ đọc và không bị che ở màn hình nhỏ.
4. Thời gian xem thông báo phù hợp, báo trước khi phiên hết hạn và có phương án tiếp tục an toàn.
5. Dịch nhất quán các thuật ngữ “public”, “internal”, “external”, “owner”, “revoke”.
6. Khi nhập sai, chỉ dẫn cách sửa và không buộc làm lại toàn bộ luồng nếu không cần.
7. Thiết kế recovery phù hợp khi người dùng không thể dùng một thiết bị hoặc một hình thức xác thực cụ thể.

Nếu người dùng không thể đọc cảnh báo hoặc không thể chọn “Từ chối”, việc hệ thống “đã hiển thị thông báo” không đồng nghĩa với **quyết định có hiểu biết**.

## 16. Kiểm tra và đo lường hiệu quả thực tế

Không thể đánh giá thiết kế chỉ từ số người bấm “Đồng ý” hoặc số người đã bật MFA. Mục tiêu là **hoàn thành công việc hợp lệ mà không tạo quyền và hậu quả vượt nhu cầu**.

### Chỉ số quan sát

| Loại | Chỉ số ví dụ | Lưu ý khi diễn giải |
| --- | --- | --- |
| Hiệu quả | Tỷ lệ hoàn thành tác vụ hợp lệ, thời gian hoàn thành | Quá nhiều ma sát có thể gây workaround |
| Sai quyền | Tỷ lệ cấp quyền rộng hơn yêu cầu hoặc thu hồi ngay sau cấp | Cần phân biệt ngoại lệ hợp lệ |
| Chất lượng quyết định | Tỷ lệ người dùng nhận diện đúng người nhận, vai trò và hậu quả | Nên kiểm tra bằng tác vụ, không suy từ click |
| Cảnh báo | Mức người dùng hiểu được thông báo và thay đổi quyết định | Tỷ lệ bỏ qua cao có thể do cảnh báo kém |
| Phòng vệ | Số request bị từ chối đúng, số nỗ lực vượt quyền được chặn | Không dùng một con số đơn lẻ làm thước đo |
| Phục hồi | Thời gian phát hiện/thu hồi quyền sai, phạm vi dữ liệu bị ảnh hưởng | Thu hồi không xóa truy cập đã xảy ra |
| Tiếp cận | Lỗi thao tác bằng bàn phím/screen reader, tỷ lệ bỏ dở | Phân tách theo luồng và bối cảnh |

### Phương pháp kiểm chứng

1. **Task-based usability test:** cho người tham gia một mục tiêu cụ thể, không hướng dẫn cách thực hiện, quan sát hành động.
2. **Cognitive walkthrough:** tại mỗi bước, kiểm tra người dùng có nhận ra lựa chọn đúng và trạng thái sau thao tác không.
3. **Misuse-case test:** cố ý chọn nhầm tenant, đích, role, môi trường hoặc thời hạn.
4. **Security review:** thử gọi API trực tiếp, chỉnh request, race, retry, timeout, permission denial.
5. **Accessibility test:** thử bàn phím, screen reader, tương phản, giao diện nhỏ và nội dung bản địa hóa.
6. **Monitoring:** theo dõi cảnh báo, quyền bị thu hồi, ticket hỗ trợ và sự cố sau khi phát hành.

Nếu A/B test một thay đổi bảo mật, đặt **giới hạn an toàn** trước. Không tùy tiện cho người dùng thật vào biến thể làm giảm xác thực hoặc tăng nguy cơ lộ dữ liệu. Có thể thử bằng dữ liệu giả lập và kịch bản có kiểm soát.

## 17. Ba tình huống thực tế

### Tình huống A — Chia sẻ tài liệu cho đối tác

**Bối cảnh:** Nhân viên muốn đối tác ngoài tổ chức đọc hợp đồng trong 48 giờ. UI chỉ có “Tạo liên kết”, mặc định ai có link đều xem, không có hết hạn.

**Thiết kế cải tiến:**

1. Cho nhập người nhận cụ thể, hiển thị miền và cảnh báo người ngoài tổ chức.
2. Mặc định Viewer và thời hạn ngắn phù hợp chính sách.
3. Tóm tắt quyền, hành động được phép, số người nhận và thời hạn trước xác nhận.
4. Backend kiểm tra phân loại tài liệu, tenant, quyền của người mời, khả năng chia sẻ ngoài tổ chức.
5. Gửi trạng thái chính xác, log sự kiện và cung cấp đường thu hồi.

**Cách đo:** quan sát người dùng có hoàn thành đúng yêu cầu mà không mở quyền rộng hơn không; thử gọi API để đảm bảo không thể bỏ qua giới hạn.

### Tình huống B — Thay đổi mạng production

**Bối cảnh:** Một SRE chỉnh firewall nhưng dashboard staging và production rất giống nhau. Quy tắc mới có nguy cơ mở cổng quản trị ra Internet.

**Thiết kế cải tiến:**

1. Hiển thị rõ production, vùng và tài nguyên trong mọi bước.
2. Dùng policy-as-code chặn quy tắc public không được phép tại pipeline/backend.
3. Cho xem plan/diff và tác động, yêu cầu phê duyệt cho thay đổi nhạy cảm.
4. Dùng quyền triển khai giới hạn theo môi trường và thời gian.
5. Rollout theo đợt, theo dõi health check và rollback khi có thể.

**Cách đo:** ngay cả khi người vận hành bỏ qua cảnh báo UI, pipeline có chặn cấu hình vượt chính sách không?

### Tình huống C — Mất thiết bị MFA của quản trị viên

**Bối cảnh:** Quản trị viên mất điện thoại khi cần hỗ trợ sự cố. Quy trình hỗ trợ hiện cho đổi số điện thoại chỉ bằng ngày sinh.

**Thiết kế cải tiến:**

1. Đăng ký phương thức khôi phục đáng tin từ trước.
2. Dùng nhiều bằng chứng độc lập, kênh liên hệ được xác minh.
3. Tách người yêu cầu và người phê duyệt recovery tài khoản đặc quyền.
4. Cấp quyền khẩn cấp có thời hạn và chỉ cho phạm vi cần thiết.
5. Thông báo và ghi log; thu hồi quyền tạm, kiểm tra lại sau incident.

**Cách đo:** kẻ giả mạo có thể lợi dụng tổng đài để vượt MFA không? Đội vận hành có đáp ứng RTO khi người phê duyệt chính vắng mặt không?

## 18. Checklist review thiết kế

- [ ] Mục tiêu nghiệp vụ, hành động đúng và các lỗi phổ biến đã được mô tả.
- [ ] Đã phân tích tài sản, ranh giới tin cậy, môi trường, tenant và phạm vi ảnh hưởng.
- [ ] Con đường an toàn hỗ trợ hoàn thành công việc phổ biến mà không cần workaround.
- [ ] Giá trị mặc định là quyền nhỏ nhất và không tự mở rộng khi gặp lỗi.
- [ ] Giao diện nêu rõ tài nguyên, người nhận, vai trò, thời hạn và hậu quả.
- [ ] Thông báo cảnh báo có ngữ cảnh, không xuất hiện quá thường xuyên.
- [ ] Hành động khó đảo ngược có xác nhận, xác thực hoặc approval tương xứng.
- [ ] Backend kiểm tra authorization độc lập, kể cả khi request bỏ qua UI.
- [ ] Các trường hợp timeout, retry, idempotency và TOCTOU được xử lý an toàn.
- [ ] Người dùng có thể xem lại, sửa và thu hồi trong phạm vi được phép.
- [ ] MFA, recovery và quy trình hỗ trợ không làm suy yếu cơ chế xác thực chính.
- [ ] Thông báo lỗi không lộ secret, không báo trạng thái không có bằng chứng.
- [ ] Các luồng chính dùng được bằng bàn phím, screen reader và màn hình nhỏ.
- [ ] Đã chạy thử tác vụ hợp lệ, sai sót thông thường và hành vi cố ý vượt quyền.
- [ ] Có giám sát kết quả, người chịu trách nhiệm và quy trình cải tiến sau phát hành.

## 19. Bài tập đánh giá thiết kế

**Đề bài:** Một dịch vụ SaaS có màn hình xuất danh sách khách hàng như sau:

~~~text
Xuất dữ liệu

Định dạng: CSV
Phạm vi: Tất cả khách hàng (đang được chọn sẵn)
Bao gồm email, số điện thoại, địa chỉ: [x]

[Xuất ngay]  [Hủy]
~~~

Người dùng chủ yếu chỉ cần xuất danh sách trong nhóm bán hàng của họ. File tạo ra có liên kết tải tồn tại 30 ngày. API chỉ kiểm tra phiên đã đăng nhập.

**Yêu cầu:** Tìm ít nhất sáu rủi ro. Đề xuất một giải pháp gồm giao diện, backend, vận hành. Chỉ ra biện pháp giảm sai sót và biện pháp chống vượt quyền.

### Gợi ý đáp án

| Rủi ro | Đề xuất |
| --- | --- |
| Phạm vi mặc định toàn bộ khách hàng | Mặc định nhóm được quyền và hiển thị số bản ghi |
| Trường PII được chọn sẵn | Chỉ chọn những trường cần thiết cho mục tiêu |
| Không biết dữ liệu nào được xuất | Preview tên trường, bộ lọc, tenant, số lượng và mức nhạy cảm |
| API cho xuất mọi tenant | Authorization theo role/tenant và chính sách xuất ở backend |
| Link tải tồn tại quá lâu | URL ngắn hạn, xác minh quyền khi tải, có thu hồi |
| Tải về thiết bị không được quản lý | Kiểm tra chính sách thiết bị/DLP và cung cấp kênh xuất hợp lệ |
| Không ghi nhận hành vi bất thường | Audit, rate limit, giới hạn số lượng và cảnh báo |
| Nhấn lặp do mạng lỗi | Dùng idempotency và trạng thái job rõ ràng |

**Đánh giá:** Người dùng bình thường phải xuất đúng tập dữ liệu cần dùng; kẻ sửa tham số request không thể xem dữ liệu ngoài quyền; người quản trị có thể truy vết và giảm tác động nếu xảy ra sai sót. Xác nhận ở UI không thay thế kiểm tra quyền trên server.

## 20. Kết luận

Thiết kế an toàn phải coi con người là một phần của hệ thống, có mục tiêu, giới hạn chú ý, thói quen và khả năng mắc lỗi có thể dự đoán. Sản phẩm nên giúp người dùng hiểu tác động đúng lúc, chọn mặc định hẹp, cấp quyền theo tác vụ và có đường sửa sai. Các lớp backend, IAM, logging và vận hành phải tiếp tục bảo vệ khi UI bị bỏ qua, người dùng chọn nhầm hoặc bị tấn công thao túng.

Hai câu hỏi dùng để kiểm tra mọi tính năng nhạy cảm là: **Người dùng có thể đạt mục tiêu hợp lệ bằng con đường an toàn và dễ hiểu nhất không? Nếu họ sai, hệ thống giới hạn thiệt hại, phát hiện và phục hồi như thế nào?** Câu trả lời cần được chứng minh qua thiết kế, kiểm tra ranh giới tin cậy và quan sát hành vi thực tế.
