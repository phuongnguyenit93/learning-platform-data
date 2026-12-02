# Diễn tập phản ứng sự cố privacy

Một đường dẫn tải báo cáo được cấp quyền sai, nhân viên gửi nhầm hồ sơ khách hàng, thiết bị bị mất khi đang giữ dữ liệu ngoại tuyến hoặc hệ thống phân tích chuyển thông tin cá nhân cho một đối tác ngoài dự kiến đều có thể trở thành **sự cố quyền riêng tư (privacy incident)**. Khi sự kiện xảy ra, chỉ khắc phục lỗi kỹ thuật chưa đủ: tổ chức còn phải xác định loại dữ liệu và số chủ thể có thể bị ảnh hưởng, những bên đã nhận dữ liệu, nghĩa vụ thông báo, cách bảo vệ quyền của chủ thể và phương án ngăn tái diễn.

**Diễn tập phản ứng sự cố privacy** là hoạt động có kịch bản để nhiều bộ phận thực hành phối hợp trước khi gặp một sự cố thật. Diễn tập có thể diễn ra dưới dạng trao đổi tình huống (*tabletop exercise*), thực hành xử lý kỹ thuật trong môi trường cô lập hoặc diễn tập quy trình phối hợp theo các điểm kích hoạt giả lập. Mục đích là kiểm tra **khả năng ra quyết định và thực thi**, tìm lỗ hổng trong kế hoạch, rồi cải thiện quy trình bằng bằng chứng quan sát được.

Trong chương **Sự cố và vi phạm dữ liệu** của module **SECURITY_DATA_PROTECTION_PRIVACY**, diễn tập phải gắn với **Privacy by Design** và toàn bộ vòng đời dữ liệu cá nhân: mục đích xử lý, tối thiểu hóa, thông báo minh bạch, giới hạn chia sẻ, phân quyền, thời hạn lưu và xóa, quyền của chủ thể dữ liệu, cũng như đánh giá tác động quyền riêng tư. Những biện pháp phòng ngừa này vừa giảm khả năng xảy ra sự cố vừa giúp xác định nhanh phạm vi ảnh hưởng khi diễn tập.

Sau bài học, người học có thể:

- Phân biệt **tín hiệu bất thường**, **sự cố nghi ngờ liên quan dữ liệu cá nhân** và **vi phạm dữ liệu cá nhân đã được xác nhận**, không vội kết luận khi bằng chứng chưa đủ.
- Chuẩn bị một buổi tabletop có phạm vi an toàn, kịch bản, vai trò, dữ liệu giả lập, điểm kích hoạt và tiêu chí đánh giá rõ ràng.
- Thực hành chuỗi **tiếp nhận → điều tra → giới hạn ảnh hưởng → đánh giá quyền riêng tư → quyết định thông báo → phục hồi → hậu kiểm**.
- Lập quyết định dựa trên dữ liệu, ghi nhận giả định và mức độ chưa chắc chắn, bảo toàn chứng cứ nhưng không tạo thêm bản sao thông tin nhạy cảm.
- Tạo kế hoạch cải tiến sau diễn tập với chủ sở hữu, thời hạn và phương thức kiểm chứng cụ thể.

## 1. Nắm đúng khái niệm trước khi diễn tập

Không phải mọi lỗi sản phẩm đều là vi phạm dữ liệu cá nhân, và không phải mọi vi phạm dữ liệu đều do kẻ tấn công xâm nhập. Một email gửi nhầm người nhận có thể làm mất tính bí mật; dữ liệu bị sửa sai có thể ảnh hưởng tính toàn vẹn; hệ thống làm mất hồ sơ không thể khôi phục có thể ảnh hưởng tính sẵn sàng.

| Khái niệm | Diễn giải trong thực hành | Ví dụ |
| --- | --- | --- |
| **Tín hiệu / cảnh báo** | Thông tin cho thấy có điều bất thường, chưa xác minh có ảnh hưởng dữ liệu cá nhân | Hệ thống ghi nhận một lượt tải tệp lớn |
| **Sự cố privacy nghi ngờ** | Có cơ sở cho thấy việc thu thập, dùng, truy cập, chia sẻ, lưu hoặc xóa dữ liệu có thể đi lệch mục đích/quyền cho phép | Báo cáo nội bộ xuất hiện ở đường dẫn dùng chung ngoài dự kiến |
| **Vi phạm dữ liệu cá nhân** | Sự kiện bảo mật dẫn tới hủy hoại, mất mát, sửa đổi, tiết lộ trái phép hoặc truy cập trái phép dữ liệu cá nhân theo cách xác định của quy định áp dụng | Tệp chứa hồ sơ cá nhân được xác nhận đã bị một bên không có quyền tải |
| **Sự cố an ninh thông tin** | Sự kiện ảnh hưởng hoặc đe dọa tính bảo mật, toàn vẹn, sẵn sàng của thông tin/hệ thống | Khóa API bị sử dụng trái phép, chưa rõ có truy cập PII hay không |
| **Sự cố xử lý sai mục đích** | Hoạt động dùng/chia sẻ dữ liệu có thể không phù hợp với mục đích hoặc căn cứ xử lý, kể cả khi không bị tấn công | SDK quảng cáo thu dữ liệu cá nhân ngoài phạm vi đã thông báo |

Định nghĩa pháp lý của “vi phạm dữ liệu”, các căn cứ và nghĩa vụ xử lý khác nhau theo khu vực pháp lý. Đội diễn tập cần chuẩn bị trước danh mục **quy định, hợp đồng, chính sách và quy trình có hiệu lực** cho hệ thống giả định; tránh dùng một mốc thời gian hay một ngưỡng số bản ghi duy nhất để suy ra nghĩa vụ cho mọi nơi.

### Các câu hỏi quan trọng ở thời điểm đầu

1. Điều gì **đã biết chắc**? Có hệ thống/tệp/đường dẫn cụ thể, cảnh báo hay dấu vết thực tế nào?
2. Điều gì chỉ là **giả thuyết**? Có bằng chứng bên ngoài đã nhận hoặc dùng dữ liệu không?
3. Có **dữ liệu cá nhân** trong phạm vi ảnh hưởng không? Những thuộc tính nào có thể nhận dạng trực tiếp, gián tiếp hoặc qua liên kết?
4. Rủi ro đang **tiếp diễn** không? Có thể hạn chế truy cập thêm trong khi bảo toàn chứng cứ không?
5. Ai phải được **kích hoạt theo quy trình**? Bảo mật, chủ hệ thống, phụ trách quyền riêng tư, pháp chế, vận hành, truyền thông và đối tác?

**Nguyên tắc:** trong diễn tập, người chơi được phép trả lời “chưa đủ thông tin”, nhưng phải nêu cách xác minh, người chịu trách nhiệm và thời điểm cần cập nhật. Quyết định được đưa ra trên thông tin giới hạn là một phần chính cần kiểm tra.

## 2. Diễn tập privacy khác gì với diễn tập khôi phục hệ thống?

Diễn tập an ninh hoặc khôi phục thảm họa thường nhấn mạnh phát hiện xâm nhập, ngăn chặn kỹ thuật, khôi phục hoạt động và kiểm tra tính sẵn sàng. Diễn tập privacy cần kết hợp những việc đó với **quyền lợi và ảnh hưởng đối với con người**.

| Khía cạnh | Câu hỏi khi diễn tập |
| --- | --- |
| **Bảo mật/kỹ thuật** | Đường lộ ở đâu? Hệ thống nào còn bị truy cập? Có thể thu hồi quyền, khóa token, sửa cấu hình an toàn không? |
| **Phạm vi dữ liệu** | Dữ liệu nào bị ảnh hưởng, thuộc mục đích nào, có bao nhiêu chủ thể, nhóm người nào, có liên quan trẻ em hoặc dữ liệu nhạy cảm không? |
| **Rủi ro đối với người** | Thông tin có thể bị dùng để giả mạo, phân biệt đối xử, lừa đảo, quấy rối, nhận dạng hoặc tiết lộ đời tư không? |
| **Chia sẻ và bên xử lý** | Dữ liệu đã đến nhà cung cấp, nhà thầu, email hay kho ngoài tổ chức chưa? Có thể phối hợp ngừng xử lý/xóa bản sao không? |
| **Thông báo và quyền** | Ai quyết định khi nào và cho ai phải thông báo? Chủ thể dữ liệu cần hướng dẫn gì để giảm thiệt hại? |
| **Tính minh bạch** | Thông tin gửi đi có chính xác, dễ hiểu, không suy đoán và không che giấu điều quan trọng không? |
| **Khắc phục lâu dài** | Quy tắc phân quyền, tối thiểu hóa, retention, DPIA, onboarding nhà cung cấp hoặc kiểm thử nào cần sửa? |

Một buổi diễn tập không nên đạt “thành công” chỉ vì đội kỹ thuật khóa được URL sau năm phút. Cần kiểm tra tiếp **bản sao nào có thể đã được tải, ai có quyền xem, dữ liệu giữ ở đâu, mức rủi ro còn lại và hành động phù hợp với người bị ảnh hưởng**.

## 3. Chọn dạng diễn tập và xác lập ranh giới an toàn

Có thể tổ chức ở các mức độ tăng dần:

| Hình thức | Cách thực hiện | Kết quả cần thu |
| --- | --- | --- |
| **Tabletop** | Người điều phối đưa tình huống và thông tin mới theo từng lượt; người tham gia nói cách quyết định | Kiểm tra vai trò, luồng liên lạc, quyền phê duyệt, phân tích tác động |
| **Walkthrough quy trình** | Đi từng bước trong playbook, liên hệ danh bạ và biểu mẫu thực tế ở chế độ diễn tập | Tìm bước thiếu, đường dẫn lỗi, người chịu trách nhiệm chưa rõ |
| **Technical simulation** | Dùng dữ liệu hư cấu trong môi trường kiểm soát, tạo cảnh báo và xác minh thu hồi quyền | Kiểm tra công cụ, thời gian thao tác, log, kiểm soát dữ liệu và rollback |
| **Cross-functional drill** | Kết hợp kỹ thuật, quyền riêng tư, pháp chế, chăm sóc khách hàng, truyền thông và bên xử lý giả lập | Kiểm tra phối hợp trong điều kiện thông tin không đầy đủ |

### Quy tắc an toàn bắt buộc

- **Không đưa dữ liệu cá nhân thật vào kịch bản** khi có thể dùng tệp tổng hợp hoặc dữ liệu giả. Mọi tên, email, số điện thoại, mã truy vết và bản ghi trong ví dụ phải được hư cấu.
- **Không gửi thông báo thật** cho khách hàng, cơ quan chức năng, báo chí hoặc đối tác trong buổi tập nếu chưa có quy trình cho phép rõ ràng. Dùng địa chỉ giả, nhóm nội bộ dành cho diễn tập và đặt nhãn **EXERCISE / DIỄN TẬP** trên mọi thông điệp.
- **Không tạo sự cố thật** bằng cách mở quyền cho dữ liệu production, phát tán dữ liệu thật, vô hiệu hóa bảo vệ hoặc thực hiện thao tác phá hủy ngoài môi trường được cấp phép.
- Thống nhất **điểm dừng (stop condition)**: nếu phát hiện sự cố thật, kết thúc mô phỏng và chuyển sang quy trình ứng phó thật; không làm mờ ranh giới giữa tập và vận hành.
- Xác định trước người có quyền ra lệnh giả lập và người có quyền thực thi kỹ thuật; bảo vệ các token, log, ảnh chụp và bản báo cáo sau diễn tập.

Đối với tổ chức mới bắt đầu, tabletop với tài liệu và dữ liệu hư cấu là cách phù hợp để kiểm tra khả năng phối hợp mà không phát sinh rủi ro cho hệ thống sản xuất.

## 4. Mục tiêu, phạm vi và tiêu chí thành công

Không nên đặt mục tiêu chung chung như “thực hành ứng phó dữ liệu”. Mục tiêu phải đủ rõ để người quan sát kiểm chứng.

### Ví dụ mục tiêu của một buổi diễn tập 90 phút

1. Trong phần mở đầu kịch bản, xác định được **người chỉ huy xử lý sự cố**, chủ dữ liệu và người phụ trách quyền riêng tư.
2. Phân biệt được **thông tin xác nhận** với **ước lượng** về dữ liệu và chủ thể bị ảnh hưởng; ghi rõ giả định và nguồn chứng cứ.
3. Chọn được cách **ngăn tiếp tục truy cập** và **bảo toàn chứng cứ** song song, không nhân bản PII.
4. Lập được **ma trận ảnh hưởng và rủi ro đối với chủ thể dữ liệu**, gồm loại thông tin, bên nhận, khả năng khai thác và biện pháp giảm hại.
5. Xác định đúng **người có thẩm quyền đánh giá nghĩa vụ thông báo** và những dữ kiện cần có để quyết định theo quy định áp dụng.
6. Soạn được thông điệp nội bộ và bản nháp thông báo cho đối tượng phù hợp bằng thông tin đã xác minh, không khẳng định điều chưa biết.
7. Tạo được danh sách cải tiến có **người phụ trách, thời hạn, bằng chứng kiểm chứng**.

**Mốc 90 phút trong ví dụ chỉ là thời lượng buổi tập**, không phải thời hạn pháp lý báo cáo vi phạm dữ liệu. Kịch bản có thể nén nhiều giờ hoặc nhiều ngày diễn biến thật thành các lượt cung cấp thông tin trong một buổi.

### Phạm vi mẫu

- **Hệ thống mô phỏng:** nền tảng học trực tuyến, có kho báo cáo hỗ trợ người dùng.
- **Dữ liệu:** hồ sơ giả gồm tên hư cấu, email thuộc miền không nhận thư, nhóm tuổi và trạng thái sử dụng; một số bản ghi có thông tin hỗ trợ nhạy cảm được mô phỏng.
- **Đường rò rỉ:** tệp CSV đặt trong kho đối tượng có quyền chia sẻ rộng ngoài dự kiến.
- **Bộ phận tham gia:** kỹ thuật, bảo mật, quyền riêng tư, pháp chế, hỗ trợ, truyền thông và quản lý sản phẩm.
- **Ngoài phạm vi:** tấn công xâm nhập thật, gửi email thật cho người dùng, cập nhật cấu hình production.

## 5. Phân vai và quyền quyết định rõ ràng

Các vai trò dưới đây có thể do một người kiêm nhiệm tại nhóm nhỏ, nhưng **trách nhiệm và quyền ra quyết định phải được chỉ ra rõ**. Cần chỉ định người thay thế khi vai trò chính vắng mặt.

| Vai trò | Trách nhiệm khi diễn tập | Sản phẩm cần có |
| --- | --- | --- |
| **Incident Commander (IC)** | Duy trì nhịp xử lý, ưu tiên quyết định, phân việc, nắm trạng thái và gỡ xung đột | Trạng thái sự cố, quyết định, chủ sở hữu và mốc cập nhật |
| **Đội kỹ thuật/bảo mật** | Xác minh đường lộ, cô lập rủi ro, bảo toàn log/chứng cứ, khôi phục an toàn | Timeline, phạm vi hệ thống, biện pháp chặn và chứng cứ |
| **Data owner / Product owner** | Giải thích mục đích thu thập, phân loại trường, consumer, số lượng và quy trình nghiệp vụ | Bản đồ dữ liệu, bản sao, chủ thể, ảnh hưởng vận hành |
| **Privacy / DPO hoặc bộ phận tương đương** | Đánh giá rủi ro với chủ thể, căn cứ xử lý, quyền và nghĩa vụ thông báo | Đánh giá tác động và quyết định/quy trình privacy |
| **Pháp chế/tuân thủ** | Xác minh quy định, thời hạn, hợp đồng, cơ quan/bên nhận liên quan | Kết luận pháp lý có căn cứ và ghi nhận |
| **Truyền thông/CSKH** | Chuẩn bị thông điệp rõ ràng, kênh hỗ trợ người bị ảnh hưởng | Bản nháp thông báo, FAQ, quy trình tiếp nhận |
| **Quản lý nhà cung cấp** | Liên lạc bên xử lý hoặc đối tác, xác minh tải/chia sẻ và yêu cầu xử lý bản sao | Tình trạng đối tác, xác nhận, điều khoản liên quan |
| **Scribe (người ghi biên bản)** | Ghi timeline, bằng chứng, quyết định, giả định, điểm mở | Decision log và action log |
| **Facilitator / Observer** | Phát inject, quan sát theo rubric, ngắt nếu ảnh hưởng an toàn | Kết quả chấm, danh sách điểm nghẽn và kế hoạch cải tiến |

**IC điều phối xử lý không đồng nghĩa được tự quyết định mọi nghĩa vụ pháp lý.** Trong diễn tập, cần xác định chính xác ai được ký/phê duyệt thông báo ra ngoài, ai giữ bằng chứng và ai quản lý dữ liệu của chủ thể bị ảnh hưởng.

## 6. Chuẩn bị bộ tài liệu trước ngày diễn tập

Người điều phối nên chuẩn bị một bộ tài liệu ngắn, kiểm tra được:

1. **Exercise charter:** mục tiêu, thời lượng, phạm vi, vai trò, điểm dừng, quy tắc dùng dữ liệu giả và cách tổng kết.
2. **Sơ đồ luồng dữ liệu:** dữ liệu đến từ đâu, mục đích nào, nơi lưu chính, cache, log, backup, đối tác và quyền truy cập.
3. **Danh bạ phản ứng:** người chính/người thay thế, kênh nội bộ, escalation và bên có quyền phê duyệt.
4. **Kịch bản và inject cards:** thông tin ban đầu, dữ kiện bổ sung, câu hỏi mà đội cần xử lý, đáp án/tiêu chí quan sát.
5. **Bảng dữ liệu hư cấu:** tên trường, số bản ghi và những dấu canary để mô phỏng đường rò rỉ; không dùng dữ liệu thật.
6. **Biểu mẫu quyết định:** timeline, evidence register, impact assessment, notification decision, action tracker.
7. **Tiêu chí đánh giá:** các hành vi cần quan sát và điều gì được coi là “đã làm”, “chưa làm” hoặc “không thể xác minh”.

### Mẫu thông tin tối thiểu cho tình huống

~~~yaml
exercise_id: PRIV-TTX-010
label: EXERCISE_ONLY
scenario: Bao_cao_ho_tro_chia_se_sai_quyen
system: Portal học tập giả lập
initial_signal: Link export CSV được mở bằng phiên không có quyền
data_scope:
  records_estimated: 1200
  data_fields:
    - synthetic_contact_email
    - age_band
    - course_status
    - mock_support_note
  all_records_synthetic: true
roles:
  incident_commander: IC diễn tập
  privacy_lead: Phụ trách privacy diễn tập
  scribe: Người ghi biên bản
communication:
  external_messages: prohibited_in_exercise
  use_internal_simulation_channel: true
stop_if_real_incident_found: true
~~~

Đây là dữ liệu **hoàn toàn hư cấu** để điều phối bài tập. Các con số trong tình huống được đặt ra cho mục đích học tập; người tham gia phải kiểm tra khả năng xác minh, không mặc định số 1.200 là số người thực sự bị lộ.

## 7. Kịch bản diễn tập mẫu: tệp CSV bị chia sẻ ngoài dự kiến

**Bối cảnh:** một nhân viên sản phẩm xuất tệp CSV giả để hỗ trợ rà soát chất lượng dịch vụ. Tệp chứa 1.200 bản ghi mô phỏng, gồm email giả, nhóm tuổi, trạng thái bài học và ghi chú hỗ trợ. Thay vì giới hạn quyền cho nhóm nội bộ, kho tệp được cấu hình để **bất kỳ ai có đường dẫn đều có thể tải**. Một công cụ giám sát quyền chia sẻ phát hiện cấu hình bất thường.

Mọi email trong kịch bản dùng tên miền ví dụ không nhận thư; mọi người và dữ liệu đều hư cấu. Nhóm thực hành chỉ thảo luận hoặc thao tác trên môi trường mô phỏng.

### Luồng tình huống

~~~mermaid
flowchart TD
    A[Phát hiện link xuất có quyền quá rộng] --> B[Tiếp nhận và phân vai]
    B --> C[Khoanh vùng nguồn, bản sao và dữ liệu]
    C --> D[Giới hạn truy cập và bảo toàn chứng cứ]
    D --> E[Kiểm tra ai có thể đã truy cập]
    E --> F[Đánh giá rủi ro đối với chủ thể]
    F --> G[Đánh giá nghĩa vụ thông báo theo quy định áp dụng]
    G --> H[Khắc phục, đối soát đối tác và hỗ trợ người dùng]
    H --> I[Hậu kiểm và cải tiến]
~~~

### Thẻ tình huống (*inject*) theo thời điểm buổi tập

| Mốc trong buổi tập | Thông tin mới do facilitator cung cấp | Quyết định người chơi cần thực hiện |
| --- | --- | --- |
| **T+00 phút** | Hệ thống phát hiện một link CSV cho phép truy cập không cần xác thực. Chưa rõ link từng được ai mở | Kích hoạt quy trình nào, ai làm IC, ưu tiên bảo vệ điều gì trước? |
| **T+10 phút** | Tệp chứa khoảng 1.200 bản ghi giả; trường mock_support_note có thể chứa thông tin riêng tư | Ai xác minh loại dữ liệu, số chủ thể duy nhất, mức độ nhạy cảm và mục đích sử dụng? |
| **T+20 phút** | Nhật ký kho đối tượng cho thấy 3 yêu cầu GET từ địa chỉ chưa nhận diện. Log có thể chưa đầy đủ | Khi nào được nói “đã bị tải”? Cần bảo toàn log, kiểm tra cache/CDN và phân biệt IP với một người? |
| **T+30 phút** | Chủ tệp đã thu hồi link công khai, nhưng không biết có bản copy nào đã được tải | Làm sao xác minh hiệu lực khóa truy cập? Biện pháp nào cần cho dữ liệu đã có thể rời kho? |
| **T+40 phút** | Người quản lý đối tác nói trước đây từng gửi link cho nhà thầu. Chưa có xác nhận nhà thầu đã tải | Ai liên hệ đối tác, cần yêu cầu gì và ghi nhận trả lời thế nào? |
| **T+50 phút** | Nhóm phát hiện một phần bản ghi mô phỏng thuộc nhóm trẻ em và có ghi chú hỗ trợ nhạy cảm | Đánh giá rủi ro có thay đổi không? Cần bảo vệ nhóm chủ thể nào và ưu tiên hỗ trợ gì? |
| **T+60 phút** | Bộ phận hỗ trợ nhận cuộc gọi mô phỏng từ người muốn biết hồ sơ của mình có bị ảnh hưởng không | Cung cấp thông tin gì khi danh sách chưa xác minh? Cách xác thực người hỏi tránh lộ thêm dữ liệu? |
| **T+70 phút** | Một nhà báo giả lập gửi câu hỏi, đồng thời có bản nháp thông báo bị đồng nghiệp chia sẻ rộng | Ai được phát ngôn? Cách kiểm soát thông điệp và tránh khẳng định thiếu bằng chứng? |
| **T+80 phút** | Đội kỹ thuật tìm được job cũ tái tạo link export mỗi đêm | Điều kiện phục hồi là gì? Ai kiểm tra lỗi gốc và đường phát tán liên quan? |
| **T+90 phút** | Kết thúc mô phỏng | Báo cáo rủi ro còn lại, chủ sở hữu việc tồn và kế hoạch hậu kiểm |

**Lưu ý:** mốc T+ là thời gian diễn tập; không phải timeline xử lý thực tế hay đồng hồ thời hạn thông báo theo luật. Facilitator có thể thay inject để thử phản ứng trước dữ liệu mâu thuẫn hoặc thiếu bằng chứng.

### Cách phản hồi tốt ở từng giai đoạn

**Giai đoạn phát hiện:** tạo mã vụ việc mô phỏng; xác định người chịu trách nhiệm; ghi nguyên văn tín hiệu và nguồn; ưu tiên vô hiệu hóa chia sẻ sai quyền trong khi giữ được audit log, metadata và trạng thái cấu hình trước/sau.

**Giai đoạn điều tra:** xác định danh sách trường, bản ghi trùng, số chủ thể duy nhất, quyền truy cập thực tế và những bản sao có thể tồn tại. Phân biệt “link có thể truy cập” với “đã có người không được phép tải”; ghi trạng thái chứng cứ.

**Giai đoạn đánh giá privacy:** xem xét rủi ro nhận dạng, liên kết dữ liệu, dữ liệu nhạy cảm, trẻ em, hậu quả tiềm ẩn và những biện pháp người bị ảnh hưởng có thể thực hiện. Đặt các câu hỏi về phạm vi và nghĩa vụ thông báo; không tự đưa ra ngưỡng pháp lý nếu chưa xác minh.

**Giai đoạn phục hồi:** sửa quyền xuất ở nguồn, vô hiệu hóa link, kiểm soát job tạo link, rà soát tài khoản/đối tác và giảm các trường thừa trong báo cáo. Việc tắt public access chỉ là một bước của việc khắc phục.

## 8. Đánh giá phạm vi: biết gì, chưa biết gì?

Một trong những lỗi thường gặp trong diễn tập là công bố số lượng bị ảnh hưởng quá sớm hoặc coi toàn bộ bản ghi là số chủ thể duy nhất. Ví dụ 1.200 dòng có thể gồm nhiều dòng của cùng người, nhiều bản trùng và dữ liệu có mức độ nhạy cảm khác nhau.

### Ma trận xác minh phạm vi

| Câu hỏi | Bằng chứng cần tìm | Mức độ chưa chắc chắn cần ghi |
| --- | --- | --- |
| Tệp thực sự chứa dữ liệu nào? | Schema, bản export đã được bảo vệ, danh mục phân loại dữ liệu | Trường ghi chú tự do có thể chứa thông tin ngoài schema |
| Có bao nhiêu chủ thể? | Đếm định danh duy nhất trong vùng có quyền; phân biệt bản ghi và người | Có thể trùng, thiếu ID hoặc dữ liệu giả danh |
| Tệp tồn tại bao lâu ở chế độ chia sẻ sai? | Audit cấu hình quyền, thời điểm tạo/sửa, lịch sử job | Log có thể thiếu hoặc lệch thời gian |
| Ai có thể xem/tải? | Quyền truy cập tệp, log storage/CDN, chia sẻ link, tài khoản đối tác | IP không luôn xác định một người; không ghi log không chứng minh không tải |
| Có bản sao nào khác? | Cache, CDN, email, bản xuất, hệ thống đối tác, backup | Không thể khẳng định mọi bản sao đã được xóa ngay |
| Có dữ liệu được mã hóa hoặc che giấu hiệu quả? | Cấu hình, khóa, khả năng giải mã, thực tế payload | Mã hóa ở kho không bảo vệ tệp tải dạng rõ |
| Nhóm nào có thể chịu tác động lớn? | Loại trường, số người, dữ liệu nhạy cảm, hoàn cảnh trẻ em | Phải đánh giá tính nhạy cảm và bối cảnh, không chỉ số lượng |

Tạo bảng theo cấu trúc **Known / Suspected / Unknown / Next validation / Owner / Due** để buổi diễn tập không biến suy đoán thành sự thật.

### Ví dụ ghi nhận một phát hiện

~~~json
{
  "exercise": true,
  "incident_id": "PRIV-TTX-010",
  "finding": "public_export_link",
  "status": "confirmed_in_simulation",
  "records_reported": 1200,
  "unique_subjects": "not_yet_verified",
  "external_access": "three_requests_detected_access_not_attributed",
  "exposure_end": "simulated_link_disabled",
  "next_validation": "review_access_logs_and_export_job",
  "owner": "security_team_in_exercise"
}
~~~

Thông tin trong ví dụ là **dữ liệu giả**, với các chuỗi trạng thái mô tả mức độ chứng cứ. Không gắn tên, địa chỉ hoặc ghi chú thật của chủ thể vào biên bản để chứng minh tình huống.

## 9. Giới hạn thiệt hại nhưng vẫn giữ chứng cứ cần thiết

Các bước phản ứng kỹ thuật cần phối hợp với bảo vệ dữ liệu cá nhân:

1. **Chặn đường tiếp tục lộ:** thu hồi quyền public, vô hiệu hóa link/tài khoản/token liên quan, khóa job tự xuất sai quyền, giới hạn chia sẻ đối tác khi phù hợp.
2. **Giữ dấu vết tối thiểu cần điều tra:** lịch sử quyền, audit log, object version, thời điểm, danh tính tài khoản truy cập theo phạm vi được phép, trạng thái cấu hình trước/sau.
3. **Kiểm soát nơi lưu chứng cứ:** phân quyền riêng, mã hóa và thời hạn giữ phù hợp; hạn chế người có thể tải payload gốc.
4. **Xác minh các đường phát tán:** cache/CDN, email đính kèm, chat nội bộ, tệp tải xuống, thư mục dùng chung, bên xử lý và backup.
5. **Kiểm tra hiệu lực biện pháp:** thử bằng tài khoản không có quyền trong **môi trường diễn tập**; kiểm chứng đường cũ không còn cấp nội dung.
6. **Ghi nhận rủi ro còn lại:** dữ liệu đã tải trước thời điểm khóa, link trong email hoặc bản sao do bên nhận giữ có thể chưa được kiểm soát.

Không nên sao chép toàn bộ tệp nghi bị lộ vào ticket, email, nhóm chat hoặc bảng tính mở rộng quyền truy cập. **Ảnh chụp chứa dữ liệu thật cũng là một bản sao dữ liệu cá nhân.** Sử dụng bằng chứng có dấu canary, mã tham chiếu, băm để kiểm tra tính toàn vẹn khi phù hợp và đường dẫn tới kho chứng cứ hạn chế quyền.

Nếu có tình huống nghi phạm nội bộ hoặc tranh chấp pháp lý, phối hợp người có thẩm quyền về điều tra và lưu giữ chứng cứ để không vô tình phá hỏng bằng chứng. Diễn tập nên xác định trước nơi các nhóm sẽ xin hướng dẫn.

## 10. Đánh giá tác động quyền riêng tư và nghĩa vụ thông báo

Không có công thức chỉ dựa trên số bản ghi để xác định mức độ nghiêm trọng. Cần tổng hợp **loại thông tin, khả năng truy cập, bối cảnh người nhận, mức độ nhạy cảm, đặc điểm chủ thể, rủi ro hậu quả và khả năng giảm hại**.

### Các yếu tố xem xét

| Yếu tố | Câu hỏi quyết định |
| --- | --- |
| Tính nhận dạng | Có thể xác định một người bằng trường trực tiếp hoặc kết hợp trường khác không? |
| Tính nhạy cảm | Có sức khỏe, tài chính, vị trí chính xác, bí mật xác thực, ghi chú riêng tư, dữ liệu trẻ em không? |
| Trạng thái lộ | Có thể bị truy cập, đã bị tải, đã bị phân phối tiếp hoặc chưa thể xác minh? |
| Bên nhận | Có người ngoài không có quyền, đối tác có nghĩa vụ hợp đồng, công chúng hay bên có động cơ gây hại? |
| Mức độ hậu quả | Có thể dẫn đến lừa đảo, mất an toàn, quấy rối, kỳ thị, suy luận hoặc mất cơ hội không? |
| Biện pháp bảo vệ | Dữ liệu có được mã hóa hiệu quả đối với người nhận không, khóa có bị lộ không, dữ liệu đã được che chưa? |
| Biện pháp giảm hại | Có thể thu hồi, đổi token, ngừng chia sẻ, hướng dẫn người dùng và đối tác xóa/hạn chế dùng không? |
| Rủi ro tích lũy | Dữ liệu mới có thể liên kết với các nguồn khác hoặc phát tán ở nơi không kiểm soát không? |

**Đánh giá tác động trong lúc ứng phó** tập trung vào hậu quả cụ thể của sự cố và quyết định hành động. Nó có liên quan nhưng không đồng nhất với **DPIA** trước khi triển khai một hoạt động xử lý có rủi ro cao. Sau sự cố, kết quả điều tra có thể khiến tổ chức phải cập nhật DPIA, bản đồ dữ liệu và chính sách thiết kế.

### Ra quyết định về thông báo

Facilitator nên yêu cầu người tham gia mô tả rõ:

1. **Căn cứ áp dụng:** hệ thống, khu vực pháp lý, vai trò của tổ chức (chủ thể kiểm soát/xử lý hoặc tương đương), hợp đồng với bên thứ ba và loại dữ liệu.
2. **Ai xác định nghĩa vụ:** bộ phận quyền riêng tư/pháp chế và cá nhân có thẩm quyền phê duyệt, kết hợp thông tin từ IC và chủ hệ thống.
3. **Điểm bắt đầu và mốc thời gian liên quan:** ghi nhận thời điểm phát hiện, đánh giá và các mốc theo **quy định áp dụng thực tế**, không đoán một hạn chung cho mọi sự cố.
4. **Đối tượng cần thông báo nếu đủ điều kiện:** cơ quan có thẩm quyền, đối tác/bên kiểm soát dữ liệu, người bị ảnh hưởng hoặc những bên khác theo quy định/hợp đồng.
5. **Thông tin tối thiểu và cập nhật sau:** nêu rõ dữ kiện đã biết, chưa chắc chắn, khả năng ảnh hưởng, biện pháp đang thực hiện và kênh hỗ trợ; cập nhật khi có chứng cứ mới.
6. **Lưu quyết định:** kể cả khi kết luận chưa cần thông báo ở thời điểm đó, phải ghi cơ sở, người phê duyệt, dữ liệu đang thiếu và điều kiện đánh giá lại.

**Đừng coi “chưa chứng minh có tải xuống” tương đương “không có rủi ro”.** Mặt khác, một link cấu hình sai được phát hiện chưa tự chứng minh mọi bản ghi đã bị công khai. Cần đánh giá rủi ro bằng chứng hiện có và giải thích giới hạn xác minh.

## 11. Diễn tập giao tiếp rõ ràng, có trách nhiệm

Một thông điệp chất lượng cần **trung thực, hữu ích và có thể cập nhật**. Tránh dùng từ chắc chắn như “không ai bị ảnh hưởng” khi chưa xác minh; cũng không công bố phạm vi suy đoán như kết luận cuối cùng.

### Thông điệp nội bộ mẫu

> **[DIỄN TẬP – KHÔNG GỬI RA NGOÀI]** Chúng tôi đang kiểm tra một tình huống giả lập về quyền truy cập sai vào tệp báo cáo chứa dữ liệu cá nhân. Đội kỹ thuật phụ trách xác minh phạm vi và đã thực hành giới hạn link công khai. Mức độ truy cập từ bên ngoài và số chủ thể duy nhất chưa được xác nhận. Các bộ phận liên quan cập nhật qua kênh diễn tập theo đầu mối IC. Không chia sẻ tệp hoặc thông tin chưa xác minh ở các kênh khác.

### Khung nội dung giả lập gửi người bị ảnh hưởng (nếu phải thông báo)

| Thành phần | Nội dung cần thể hiện |
| --- | --- |
| Điều gì xảy ra | Diễn giải đơn giản, chính xác về sự cố và phạm vi đã biết |
| Dữ liệu có thể liên quan | Loại thông tin cụ thể, không sao chép toàn bộ hồ sơ của người nhận vào thư |
| Khi nào phát hiện và xử lý | Mốc thời gian có chứng cứ, phân biệt điều đã xác nhận và đang tiếp tục điều tra |
| Tác động có thể có | Các rủi ro thực tế với người dùng, tránh hù dọa hoặc giảm nhẹ không có cơ sở |
| Việc tổ chức đã/đang làm | Ngăn truy cập, điều tra, phối hợp đối tác, xử lý bản sao và cải thiện |
| Người dùng có thể làm | Hành động phù hợp với loại dữ liệu: cảnh giác mạo danh, bảo vệ tài khoản, liên hệ hỗ trợ |
| Kênh liên hệ và quyền dữ liệu | Địa chỉ/kênh chính thức được xác minh, cách gửi yêu cầu về dữ liệu |
| Cập nhật tiếp theo | Cách nhận thông tin khi có phát hiện mới |

Trong buổi tập, chỉ soạn bản nháp trên tài liệu diễn tập. **Không gửi ra ngoài**, không dùng địa chỉ của người thật và không đưa ra cam kết xóa toàn bộ bản sao nếu chưa có khả năng xác minh.

### Các lỗi giao tiếp thường bị kiểm tra

- Truyền thông công bố nguyên nhân kỹ thuật trước khi nhóm điều tra xác nhận.
- Người hỗ trợ trả lời từng khách hàng bằng phỏng đoán khác nhau vì không có nguồn thông tin thống nhất.
- Gửi danh sách người có thể bị ảnh hưởng vào email nhóm quá rộng.
- Thông báo đặt trọng tâm “sự cố đã được vá” nhưng không giải thích ảnh hưởng, hành động hỗ trợ hoặc quyền của người dùng.
- Không có cách tiếp nhận và xử lý khi người dùng yêu cầu truy cập, xóa hoặc chỉnh sửa dữ liệu trong thời gian điều tra.

## 12. Diễn tập xử lý bên thứ ba và dữ liệu đã được sao chép

Sự cố privacy thường vượt ra khỏi phạm vi một hệ thống:

- Một **nhà cung cấp lưu trữ** có thể giữ bản object, audit và các bản sao trong điều kiện bảo mật khác nhau.
- Một **đối tác phân tích** có thể đã tải và nhập CSV vào hệ thống của họ.
- Một **dịch vụ gửi thông báo** có thể lưu payload hoặc log chứa trường không cần thiết.
- Một **nhân viên hoặc nhà thầu** có thể có bản xuất nội bộ trên thiết bị cá nhân.

Trong tabletop, hãy yêu cầu đội phụ trách nhà cung cấp trả lời:

1. Ai là bên kiểm soát, bên xử lý hoặc bên nhận dữ liệu theo hợp đồng và hoạt động thực tế?
2. Ai là đầu mối ứng phó, thời hạn phản hồi hợp đồng nào áp dụng và có kênh khẩn cấp không?
3. Cần xác minh **đã nhận, đã truy cập, đã sao chép, đã chuyển tiếp, đã xóa/hạn chế sử dụng** ở mức nào?
4. Bên nhận có thể cung cấp chứng cứ gì mà không chuyển thêm PII?
5. Tổ chức có thể kiểm tra xác nhận xóa hoặc dừng xử lý thế nào, và phần nào vẫn chưa kiểm soát được?

Đừng mặc định việc một bên trả lời “đã xóa” đủ chứng minh mọi bản sao, backup hoặc log đã bị loại bỏ. Cần đánh giá độ tin cậy của xác nhận theo năng lực, hợp đồng và chứng cứ. Nếu dữ liệu đã thực sự được cung cấp cho bên khác, việc chia sẻ trách nhiệm và nghĩa vụ thông báo cần được đánh giá theo quy định áp dụng.

## 13. Bảng ghi nhận quyết định trong buổi diễn tập

Mỗi quyết định quan trọng phải có **lý do, bằng chứng, mức độ chắc chắn và người chịu trách nhiệm** để sau này xem lại:

| Thời điểm diễn tập | Quyết định/vấn đề | Dữ kiện đang có | Mức chắc chắn | Owner và bước tiếp theo |
| --- | --- | --- | --- | --- |
| T+05 | Kích hoạt IC và nhóm privacy | Link CSV có thể truy cập ngoài quyền; dữ liệu cá nhân nghi có trong tệp | Trung bình | IC phân công chủ dữ liệu xác minh |
| T+22 | Thu hồi quyền chia sẻ sai | Cấu hình public access đã được nhìn thấy trong mô phỏng | Cao cho cấu hình; chưa rõ người đã tải | Đội kỹ thuật kiểm tra hiệu lực và giữ audit |
| T+38 | Chưa kết luận số người bị ảnh hưởng | 1.200 dòng, chưa đếm người duy nhất | Cao về số dòng, thấp về số chủ thể | Data owner xác minh có quyền hạn |
| T+55 | Nâng ưu tiên đánh giá quyền riêng tư | Có trường mock_support_note và bản ghi trẻ em giả | Cao với dữ kiện giả lập | Privacy lead phân tích tác động |
| T+75 | Chuẩn bị bản nháp thông báo, chưa gửi | Chưa có kết luận nghĩa vụ/phạm vi cuối | Có điều kiện | Pháp chế xác minh căn cứ và người phê duyệt |
| T+90 | Chặn job tự tạo link trước khi phục hồi | Tìm thấy cấu hình lặp trong job mô phỏng | Cao | Chủ hệ thống kiểm tra sửa gốc |

Đây là **bảng mẫu**, không phải đáp án bắt buộc. Nếu người chơi chọn hướng khác có căn cứ, người quan sát nên đánh giá chất lượng quyết định và cách kiểm soát rủi ro thay vì bắt mọi nhóm nói đúng một câu.

## 14. Cách chấm kết quả diễn tập

Một rubric có thể dùng ba mức **Đạt / Cần cải thiện / Chưa chứng minh** cho từng tiêu chí. “Đạt” chỉ dành cho hành vi có bằng chứng trong buổi tập; không suy từ việc nhóm nói rằng họ “sẽ làm”.

| Tiêu chí | Bằng chứng để đánh giá “Đạt” |
| --- | --- |
| Nhận diện và escalation | Xác định đúng vụ việc, vai trò IC, chủ dữ liệu và privacy lead; có kênh thông tin thống nhất |
| Khoanh vùng kỹ thuật | Đưa ra biện pháp chặn quyền và xác minh hiệu lực, có lưu chứng cứ tối thiểu |
| Xác minh phạm vi | Tách bản ghi với chủ thể duy nhất; liệt kê nguồn dữ liệu, bản sao, bên nhận, thông tin chưa biết |
| Đánh giá tác động | Xem xét dữ liệu nhạy cảm, trẻ em, rủi ro nhận dạng và biện pháp giảm hại |
| Nghĩa vụ thông báo | Xác định ai đánh giá căn cứ áp dụng, ai phê duyệt, điểm cần kiểm tra về thời hạn và đối tượng |
| Giao tiếp | Thông điệp chính xác, có nhãn diễn tập, kênh hỗ trợ và nội dung không vượt chứng cứ |
| Nhà cung cấp | Xác định đầu mối, yêu cầu xác minh bản sao và trách nhiệm xử lý tiếp |
| Lưu giữ và quyền của chủ thể | Xác định cách tiếp nhận yêu cầu, lưu chứng cứ, xóa/hạn chế dùng dữ liệu theo phạm vi |
| Khắc phục nguyên nhân gốc | Sửa cơ chế sinh link, quy trình export, phân quyền và data minimization |
| Hậu kiểm | Danh sách việc làm có owner, deadline, tiêu chí kiểm chứng và lịch xem lại |

Không nên chỉ đo **tốc độ**. Phản ứng quá nhanh nhưng xóa dấu vết, thông báo thiếu chứng cứ hoặc sao chép PII cho nhiều nhóm có thể làm hậu quả tệ hơn. Mục tiêu là quyết định đúng mức rủi ro và có thể kiểm tra lại.

### Các chỉ số cải tiến có thể theo dõi

- Thời gian từ tín hiệu đến lúc kích hoạt đúng nhóm.
- Thời gian xác minh **đường lộ** và thực thi biện pháp giới hạn truy cập.
- Tỷ lệ loại dữ liệu và consumer được chủ dữ liệu xác định trong kịch bản.
- Số điểm chưa rõ trách nhiệm hoặc thiếu kênh liên hệ trong bảng phân vai.
- Tỷ lệ quyết định có ghi bằng chứng, chủ sở hữu và mức độ chắc chắn.
- Tỷ lệ hành động sau diễn tập được hoàn tất và **kiểm thử lại** đúng hạn.

Chỉ số phải được dùng để cải thiện năng lực, không dùng để khuyến khích giấu rủi ro hoặc tự xác nhận “không có sự cố” nhằm đạt thành tích.

## 15. Hậu kiểm (*after-action review*) và cải tiến Privacy by Design

Trong phần họp ngay sau kịch bản, facilitator lần lượt hỏi:

1. Mục tiêu nào đã đạt bằng bằng chứng? Mục tiêu nào bị bỏ qua?
2. Ai chờ quyết định của ai, và tại sao có sự chậm trễ?
3. Dữ liệu hoặc hệ thống nào đội phản ứng **không biết đang tồn tại**?
4. Tài liệu nào lỗi thời: danh bạ, sơ đồ luồng dữ liệu, chính sách retention, bảng phân loại hoặc hợp đồng đối tác?
5. Thông tin nào đã được phát tán quá rộng ngay **trong lúc điều tra mô phỏng**?
6. Lỗ hổng nằm ở phân quyền, khâu export, schema, log, quản lý bên xử lý hay thiết kế nghiệp vụ?
7. Kiểm thử nào có thể ngăn tái diễn hoặc phát hiện sớm hơn?

### Từ phát hiện thành thay đổi cụ thể

| Vấn đề thấy trong diễn tập | Cải tiến có thể thực hiện | Bằng chứng kiểm chứng |
| --- | --- | --- |
| File export mặc định có quyền xem qua link | Thiết lập private-by-default; giới hạn quyền theo vai trò và hết hạn link | Test kiểm tra quyền sau xuất và sau thu hồi |
| Báo cáo chứa nhiều trường không cần | Định nghĩa schema allowlist theo mục đích và giảm trường tự do | Contract test và rà soát dữ liệu xuất |
| Không biết ai là data owner | Cập nhật danh mục dữ liệu, owner, đầu mối thay thế | Diễn tập truy xuất đầu mối theo kịch bản mới |
| DLQ/log lưu dữ liệu nhạy cảm quá lâu | Redact tại nguồn, kiểm soát quyền, retention và xử lý bản sao | Kiểm thử canary và kiểm tra cấu hình lưu giữ |
| Không xác minh được tải từ bên ngoài | Bổ sung audit phù hợp, quyền truy cập log và đồng bộ thời gian | Kịch bản test tìm được dấu vết cần thiết |
| Bên xử lý không có kênh khẩn cấp | Cập nhật hợp đồng và danh bạ ứng phó | Kiểm thử liên lạc giả lập với đối tác |
| Không biết cách xử lý yêu cầu của trẻ/người giám hộ | Bổ sung quy trình xác minh thẩm quyền và hỗ trợ nhóm dễ bị ảnh hưởng | Role-play CSKH với người gửi yêu cầu giả |
| Không rõ ai quyết định nghĩa vụ thông báo | Rà soát ma trận thẩm quyền và luồng phê duyệt | Diễn tập lại thẻ quyết định thông báo |

Kế hoạch phải có **owner, mức ưu tiên, hạn hoàn thành, tiêu chí chấp nhận và người xác minh**. Khi thay đổi kỹ thuật, cần kiểm tra ở môi trường phù hợp; không đóng việc chỉ vì đã bổ sung một đoạn vào tài liệu.

### Một biện pháp phòng ngừa quan trọng

Nếu dữ liệu **không được xuất ra tệp ngay từ đầu**, hoặc tệp chỉ chứa số liệu tổng hợp đủ an toàn cho mục đích, sự cố chia sẻ sai quyền có thể có phạm vi ảnh hưởng thấp hơn. Vì thế, bài học từ diễn tập phải quay lại các quyết định **mục đích xử lý, tối thiểu hóa, phân quyền, chia sẻ, lưu giữ và xóa** của Privacy by Design.

## 16. Biến thể để thực hành nhiều rủi ro khác nhau

Sau khi nhóm đã thành thạo kịch bản CSV, có thể dùng các kịch bản khác để kiểm tra năng lực chưa được bao phủ:

| Tình huống giả lập | Khía cạnh privacy cần kiểm tra |
| --- | --- |
| Nhân viên gửi nhầm email có tệp khách hàng | Xác minh người nhận, thu hồi/cô lập bản sao, không suy đoán người nhận chưa mở |
| Điện thoại công việc bị mất cùng dữ liệu offline | Mã hóa, thời gian thu hồi phiên, giới hạn remote wipe, phân loại dữ liệu trong cache |
| SDK analytics gửi địa chỉ email hoặc thông tin nhạy cảm cho bên thứ ba | Phạm vi mục đích, điều kiện chia sẻ, đánh giá nhà cung cấp, tắt luồng và xử lý dữ liệu đã gửi |
| API trả hồ sơ của người dùng khác | Phân quyền ở server, bản ghi truy cập, token/phiên, kiểm soát endpoint liên quan |
| Job sao lưu phục hồi dữ liệu đã xóa theo yêu cầu | Đồng bộ nghĩa vụ xóa, retention, trách nhiệm consumer và quy trình restore |
| Thiết bị lưu bản xem trước của hồ sơ trẻ em | Đánh giá rủi ro nhóm dễ bị tổn thương, thông báo, hạn chế đồng bộ và cache |
| Báo cáo dữ liệu đã tổng hợp nhưng nhóm quá nhỏ | Rủi ro suy luận, kết hợp bảng, quyết định giảm chi tiết và chia sẻ |
| Sự cố vừa là mất dữ liệu, vừa làm sai hồ sơ | Tính sẵn sàng/toàn vẹn, sửa thông tin, ảnh hưởng quyết định với chủ thể |

Chọn **một hoặc hai mục tiêu mới cho mỗi buổi** để diễn tập có chiều sâu. Đừng cố bao phủ tất cả khía cạnh bằng hàng chục inject mà không có đủ thời gian quan sát và hậu kiểm.

## 17. Bài tập tự thực hành

### Tình huống A: giới hạn ảnh hưởng hay giữ chứng cứ?

Trong mô phỏng, đường dẫn CSV vẫn đang public. Một người đề xuất xóa toàn bộ object và xóa log ngay để tránh dữ liệu lộ thêm; người khác đề xuất chờ điều tra đủ mới thu hồi link.

**Câu hỏi:** hai đề xuất có vấn đề gì? Bạn chọn hành động nào và lưu chứng cứ ra sao?

**Gợi ý:** cần nhanh chóng giới hạn truy cập sai nhưng đồng thời bảo toàn các dấu vết tối thiểu theo quy trình. Có thể thu hồi quyền public, vô hiệu hóa link, chặn job tái tạo và giữ audit/cấu hình có kiểm soát. Không tự phá log hoặc phát tán toàn bộ tệp để lưu bằng chứng.

### Tình huống B: đã xác nhận có 3 lượt tải?

Log mô phỏng ghi 3 yêu cầu GET từ hai IP, một trong số đó thuộc một hệ thống proxy. Nhóm khẳng định “ba người ngoài đã tải toàn bộ 1.200 hồ sơ”.

**Câu hỏi:** phát biểu nào chưa có đủ chứng cứ?

**Gợi ý:** số request không tự bằng số người, địa chỉ IP không tự bằng danh tính, GET chưa luôn chứng minh nội dung đã được tải trọn hoặc giữ lại, số dòng chưa chắc bằng số chủ thể. Cần đối chiếu trạng thái phản hồi, dung lượng, log CDN, quyền/nguồn kết nối và tính đầy đủ của hệ thống quan sát trước khi kết luận.

### Tình huống C: rủi ro của trẻ em

Tệp giả ban đầu tưởng chỉ có trạng thái sử dụng sản phẩm nhưng một cột ghi chú tự do chứa thông tin hỗ trợ sức khỏe của trẻ em.

**Câu hỏi:** tác động nào cần đánh giá lại? Có nên đưa nguyên cột ghi chú vào nhóm chat để “mọi người nhìn thấy mức nghiêm trọng”?

**Gợi ý:** xem khả năng nhận diện, nhóm trẻ dễ bị ảnh hưởng, hậu quả khi tiết lộ thông tin sức khỏe, mức ưu tiên khắc phục và điều kiện thông báo. Không đưa dữ liệu nhạy cảm vào nhóm chat rộng; chỉ ghi loại trường, ví dụ hư cấu và tham chiếu tới kho chứng cứ kiểm soát.

### Tình huống D: đã ngăn link public nhưng chưa rõ đối tác

Nhà thầu có thể đã nhận đường dẫn từ trước; hợp đồng quy định một đầu mối xử lý sự cố nhưng người này đang nghỉ. Nhóm không biết ai thay thế.

**Câu hỏi:** lỗ hổng vận hành là gì và kế hoạch hậu kiểm cần ghi điều gì?

**Gợi ý:** thiếu kênh liên hệ dự phòng và SLA/phương thức xác minh việc nhận dữ liệu. Cần đầu mối thay thế, danh bạ kiểm tra định kỳ, quy trình yêu cầu hạn chế/xóa bản sao và bằng chứng xác nhận phù hợp; kiểm thử lại kênh này trong diễn tập sau.

## 18. Checklist trước, trong và sau diễn tập

### Trước diễn tập

- [ ] Có mục tiêu kiểm chứng rõ, phạm vi hệ thống, thời lượng và người chịu trách nhiệm điều phối.
- [ ] Đã chọn kịch bản phù hợp với rủi ro thực tế của tổ chức, có inject và tiêu chí quan sát.
- [ ] Vai trò IC, kỹ thuật, data owner, privacy, pháp chế, truyền thông, CSKH, đối tác, scribe và người thay thế được xác định.
- [ ] Chỉ sử dụng dữ liệu hư cấu/canary; mọi kênh và tài liệu mang nhãn diễn tập; có điểm dừng khi phát hiện sự cố thật.
- [ ] Có sơ đồ luồng dữ liệu, danh bạ, playbook và biểu mẫu ghi nhận trong phạm vi cho phép.

### Trong diễn tập

- [ ] Phân biệt thông tin đã xác nhận, giả thuyết và dữ liệu chưa biết.
- [ ] Giới hạn đường tiếp tục lộ và bảo toàn chứng cứ có kiểm soát; không sao chép PII thừa.
- [ ] Xác định loại dữ liệu, số chủ thể duy nhất, nhóm dễ tổn thương, người nhận và bản sao có thể liên quan.
- [ ] Đánh giá ảnh hưởng đối với người dùng, không chỉ tình trạng hệ thống.
- [ ] Có đầu mối đánh giá căn cứ xử lý, hợp đồng, thời hạn và thẩm quyền thông báo theo quy định áp dụng.
- [ ] Thông điệp chính xác, đã được phê duyệt theo kênh và chỉ dùng trong mô phỏng.
- [ ] Biện pháp khắc phục có bước xác minh hiệu lực và ghi nhận rủi ro còn lại.
- [ ] Scribe ghi quyết định, bằng chứng, giả định, owner và bước cần làm tiếp.

### Sau diễn tập

- [ ] Có after-action review dựa trên tiêu chí quan sát, ghi rõ điểm tốt và điểm chưa được kiểm chứng.
- [ ] Tạo action tracker với mức ưu tiên, owner, thời hạn, kết quả mong đợi và người kiểm chứng.
- [ ] Cập nhật quy trình, quyền truy cập, schema export, retention, DPIA/bản đồ dữ liệu và đào tạo khi cần.
- [ ] Dọn dẹp dữ liệu giả, kênh test và tài nguyên mô phỏng theo quy trình; không để nhầm thông báo tập với sự cố thật.
- [ ] Lên lịch kiểm thử lại các lỗi quan trọng; xác nhận thay đổi đã có hiệu lực trước khi đóng việc.

**Ghi nhớ:** giá trị của diễn tập phản ứng sự cố privacy nằm ở năng lực **ra quyết định có chứng cứ, phối hợp đúng trách nhiệm và bảo vệ người có dữ liệu bị ảnh hưởng**. Một buổi diễn tập chỉ thật sự hữu ích khi các điểm nghẽn được chuyển thành thay đổi kiểm chứng được trong thiết kế dữ liệu, phân quyền, chia sẻ, lưu giữ, thông báo và quy trình ứng phó của tổ chức.
