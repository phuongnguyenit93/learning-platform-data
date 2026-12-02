# Nhận diện tác động đến cá nhân

> **Chương:** DPIA và PIA  
> **Học phần:** SECURITY_DATA_PROTECTION_PRIVACY — tìm hiểu bảo vệ quyền riêng tư trong toàn bộ vòng đời dữ liệu cá nhân, từ xác định mục đích, giảm thu thập, thông báo minh bạch và quyền của chủ thể dữ liệu đến Privacy by Design, quản lý chia sẻ, lưu giữ, xóa dữ liệu và đánh giá tác động quyền riêng tư.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vì sao **đối tượng trung tâm của DPIA/PIA là cá nhân chịu tác động**, và phân biệt thiệt hại đối với cá nhân với rủi ro vận hành, tài chính hoặc uy tín của tổ chức.
2. Nhận diện tác động có thể xảy ra ở **mọi giai đoạn xử lý dữ liệu**, kể cả khi không có vụ xâm nhập hoặc rò rỉ bảo mật.
3. Chuyển một hoạt động xử lý trừu tượng thành **kịch bản rủi ro cụ thể**: dữ liệu nào, cơ chế nào, ai bị ảnh hưởng và hậu quả thực tế là gì.
4. Đánh giá mức độ nghiêm trọng, khả năng xảy ra, tính kéo dài và yếu tố bất định; phân biệt rủi ro ban đầu với rủi ro còn lại sau biện pháp kiểm soát.
5. Thu thập ý kiến người bị ảnh hưởng, thiết lập danh mục tác động và đề xuất biện pháp giảm thiểu có thể kiểm chứng trong quy trình Privacy by Design.

## 1. DPIA/PIA phải bắt đầu từ con người

**DPIA (Data Protection Impact Assessment)** và **PIA (Privacy Impact Assessment)** là các cách tiếp cận có cấu trúc để xem xét một hoạt động, hệ thống hoặc thay đổi có thể ảnh hưởng đến quyền và lợi ích của con người như thế nào. Trong một số khuôn khổ pháp luật, DPIA là thủ tục với điều kiện, thời điểm và nội dung bắt buộc cụ thể; PIA cũng có thể là tên gọi rộng hơn cho hoạt động đánh giá quyền riêng tư của tổ chức. Cần xác định yêu cầu áp dụng theo bối cảnh, thay vì coi hai thuật ngữ hoàn toàn giống nhau về nghĩa vụ pháp lý.

Khi nhận diện tác động, câu hỏi quan trọng không chỉ là:

> “Hệ thống có bị tấn công và doanh nghiệp có chịu phạt không?”

Mà còn là:

> “Nếu hoạt động xử lý diễn ra đúng như thiết kế, hoặc gặp sai sót có thể dự kiến, **người bị xử lý dữ liệu** sẽ mất đi quyền kiểm soát, cơ hội, sự an toàn hoặc lợi ích gì?”

Ví dụ, ứng dụng có thể bảo vệ cơ sở dữ liệu rất tốt nhưng vẫn yêu cầu người dùng chia sẻ vị trí chính xác liên tục để dùng một chức năng chỉ cần địa điểm gần đúng. **Không có rò rỉ** không đồng nghĩa **không có tác động bất lợi**: việc theo dõi không cần thiết, thời hạn giữ quá dài hoặc chia sẻ ngoài mục đích đều có thể gây ảnh hưởng.

### 1.1. Phân biệt rủi ro đối với tổ chức và rủi ro đối với cá nhân

| Câu mô tả rủi ro | Trọng tâm | Đã đủ để nhận diện tác động cá nhân chưa? |
| --- | --- | --- |
| “Công ty có thể bị phạt vì vi phạm quy định dữ liệu” | Trách nhiệm pháp lý của tổ chức | **Chưa.** Cần mô tả người nào có thể bị ảnh hưởng và hậu quả đối với họ |
| “Ứng dụng bị mất niềm tin nếu lộ thông tin khách hàng” | Danh tiếng của tổ chức | **Chưa.** Cần xác định nguy cơ lừa đảo, quấy rối, kỳ thị hoặc mất quyền kiểm soát của khách hàng |
| “Địa chỉ và số điện thoại người dùng có thể bị đối tác truy cập sai mục đích, khiến họ bị quấy rối hoặc lừa đảo” | An toàn, quyền riêng tư và tài sản của cá nhân | **Có.** Đã xác định dữ liệu, cơ chế và hậu quả có thể xảy ra |
| “Mô hình dự đoán đánh giá sai hồ sơ khiến người dùng bị từ chối dịch vụ và khó khiếu nại” | Cơ hội, đối xử công bằng và khả năng thực hiện quyền | **Có.** Tác động phát sinh cả khi hệ thống hoạt động theo thiết kế |

Rủi ro đối với tổ chức vẫn cần đánh giá ở hoạt động quản trị khác, nhưng **không dùng số tiền phạt hoặc độ lớn thiệt hại thương hiệu làm đại diện cho mức độ tổn hại của cá nhân** trong DPIA/PIA.

### 1.2. Ba lớp khái niệm

- **Hoạt động xử lý:** dữ liệu nào được thu thập, phân tích, liên kết, lưu, chia sẻ hoặc xóa; do ai quyết định; dùng để làm gì.
- **Tác động đến cá nhân:** thay đổi bất lợi có thể xảy ra đối với riêng tư, quyền tự quyết, an toàn, bình đẳng, cơ hội, tài chính, danh tiếng hoặc khả năng thực hiện quyền.
- **Rủi ro:** kịch bản bất lợi cùng **mức nghiêm trọng** và **khả năng xảy ra** trong bối cảnh thực tế, có xét kiểm soát hiện có và mức bất định.

Một thay đổi có thể có lợi ích cho người dùng nhưng đồng thời mang rủi ro. Ví dụ theo dõi sức khỏe giúp phát hiện bất thường sớm, nhưng gửi lịch sử chỉ số cùng định danh cho bên tiếp thị có thể làm tăng nguy cơ suy luận bệnh lý. Không lấy lợi ích chung để tự động bù trừ hoặc bỏ qua một rủi ro nghiêm trọng đối với nhóm nhỏ.

## 2. Xác định ai là người có thể bị ảnh hưởng

Đừng chỉ đánh giá “người dùng đã đăng ký”. Một hệ thống có thể xử lý thông tin của người thân, nhân viên, khách vãng lai, người được nhắc tới trong nội dung tự do hoặc người chưa từng sử dụng dịch vụ.

| Nhóm chủ thể | Dữ liệu có thể liên quan | Tác động dễ bị bỏ sót |
| --- | --- | --- |
| Người dùng đã đăng nhập | Hồ sơ, hành vi, lịch sử đơn hàng, vị trí, định danh thiết bị | Bị theo dõi vượt kỳ vọng, phân loại sai, tiết lộ hành vi hoặc mất cơ hội |
| Người chưa đăng nhập | IP, cookie, thiết bị, lượt truy cập, dữ liệu biểu mẫu chưa gửi | Bị liên kết lượt truy cập hoặc nhận diện mà không được giải thích phù hợp |
| Trẻ em và người chưa thành niên | Ảnh, trường/lớp, lịch trình, hồ sơ học tập, vị trí, nội dung tương tác | Nguy cơ an toàn, bắt nạt, kỳ thị, dấu vết lâu dài và khó tự bảo vệ |
| Người cao tuổi, người có hạn chế tiếp cận số | Dữ liệu chăm sóc, thông tin liên hệ, lựa chọn privacy | Khó hiểu thông báo, khó thực hiện quyền, nguy cơ lừa đảo |
| Nhân viên/ứng viên | Dữ liệu chấm công, đánh giá, vị trí, hồ sơ tuyển dụng | Giám sát không tương xứng, áp lực, đánh giá sai, mất cơ hội việc làm |
| Người thân/người liên hệ | Danh bạ, số điện thoại nhận hàng, mối quan hệ | Bị đưa vào hệ thống mà chưa trực tiếp tương tác với dịch vụ |
| Nhóm có đặc điểm dễ bị suy đoán | Tình trạng sức khỏe, khả năng tài chính, nhu cầu hỗ trợ | Kỳ thị, tiếp thị gây hại, phân biệt đối xử hoặc bị lợi dụng |
| Người bị ảnh hưởng gián tiếp | Người chung hộ, người chăm sóc, thành viên nhóm nhỏ | Có thể bị suy ra danh tính hoặc hoàn cảnh từ dữ liệu của người khác |

**Chú ý sự khác biệt về năng lực tự bảo vệ.** Cùng một dữ liệu vị trí có thể có mức hậu quả rất khác nhau khi liên quan tới trẻ nhỏ, người đang bị đe dọa, nhân viên trong quan hệ phụ thuộc hoặc người đang cần hỗ trợ y tế khẩn cấp.

### 2.1. Không suy đoán khả năng tổn thương từ một nhãn duy nhất

Không nên kết luận “mọi người cao tuổi đều không hiểu công nghệ” hoặc “mọi người dùng đều có thể tự từ chối”. Thay vào đó hãy xem **điều kiện thực tế**: có kênh thay thế không, màn hình có dễ hiểu không, từ chối có làm mất dịch vụ thiết yếu không, người đó có cần đại diện hợp pháp không, quyền khiếu nại có khả thi không. Một người có thể gặp nhiều rào cản cùng lúc; nhóm đánh giá nên tham vấn phù hợp và tránh tạo thêm sự kỳ thị trong chính báo cáo.

## 3. Nhận diện tác động theo từng loại hậu quả

Một biểu mẫu chỉ có ô “rò rỉ PII” sẽ bỏ sót phần lớn tình huống. Hãy bắt đầu từ những hậu quả con người có thể trải qua:

| Nhóm tác động | Ví dụ dễ hình dung | Dấu hiệu cần tìm trong thiết kế |
| --- | --- | --- |
| **Mất bí mật đời tư** | Thông tin sức khỏe hoặc lịch sử tư vấn bị người khác xem | Dữ liệu nhạy cảm đi qua log, báo cáo, màn hình dùng chung hoặc bên thứ ba |
| **Mất quyền tự quyết/kiểm soát** | Người dùng bị theo dõi liên tục nhưng không có cách từ chối phù hợp | Thu quá mức, lựa chọn không rõ, thay đổi mục đích, rút lại không có hiệu lực |
| **Giám sát và hạn chế hành vi** | Người lao động tránh nghỉ giải lao vì mọi di chuyển bị ghi | Theo dõi vị trí/hành vi quá chi tiết, giám sát vượt kỳ vọng và quan hệ quyền lực bất cân xứng |
| **Phân biệt đối xử và đối xử bất công** | Điểm đánh giá tự động tạo kết quả bất lợi cho một nhóm | Biến đại diện (proxy), dữ liệu lệch, thiếu kiểm chứng công bằng và khả năng kháng nghị |
| **Thiệt hại tài chính** | Thông tin giao dịch bị lợi dụng để gian lận hoặc định giá bất lợi | Khả năng liên kết danh tính, truy cập sai quyền, quyết định tài chính tự động |
| **Mất cơ hội/dịch vụ** | Một lỗi dữ liệu làm từ chối tuyển dụng, bảo hiểm hoặc hỗ trợ | Dữ liệu lỗi thời, nguồn thiếu tin cậy, quyết định khó sửa |
| **Tổn hại uy tín hoặc quan hệ xã hội** | Lộ việc nhận hỗ trợ tâm lý khiến người dùng bị kỳ thị | Chia sẻ ngoài bối cảnh, khả năng suy luận từ event hoặc nhóm nhỏ |
| **Tổn hại tinh thần** | Lo lắng, xấu hổ hoặc mất cảm giác an toàn sau khi lịch trình bị lộ | Dữ liệu thân mật, nhạy cảm, khó thay đổi hoặc đã công khai rộng |
| **Rủi ro an toàn thể chất** | Lộ địa điểm đón trẻ hoặc nơi trú ẩn | Vị trí chính xác, thời gian thực, người xem không có quyền |
| **Mất khả năng thực hiện quyền** | Không thể biết bên nào giữ dữ liệu hoặc yêu cầu xóa bị bỏ sót | Thiếu kiểm kê, ID không truy xuất được, vendor không hỗ trợ, backup tái xuất hiện |
| **Tác động do dữ liệu sai/mất** | Hồ sơ thuốc bị sửa sai dẫn đến quyết định chăm sóc thiếu chính xác | Không kiểm soát tính toàn vẹn, nguồn dữ liệu, sửa đổi và phiên bản |
| **Tác động kéo dài/tích lũy** | Bút danh ổn định tạo hồ sơ hành vi qua nhiều năm | Retention dài, liên kết cross-device/cross-context, tập hợp nhiều nguồn |

**Không phải mọi kịch bản đều dựa trên truy cập trái phép.** Hồ sơ có thể bị dùng sai mục đích bởi một nhân viên có quyền hợp lệ, hệ thống có thể suy luận thuộc tính không được thu trực tiếp, hoặc quyết định tự động có thể đưa ra kết quả bất lợi mà không có lỗi bảo mật.

### 3.1. Tác động trực tiếp, gián tiếp và cộng dồn

- **Trực tiếp:** một người bị gửi nhầm thông tin sức khỏe của mình cho một bên khác, hoặc bị từ chối dịch vụ từ quyết định sai.
- **Gián tiếp:** từ dữ liệu một thành viên, hệ thống suy ra vị trí, mối quan hệ hoặc hoàn cảnh của những người khác trong gia đình.
- **Cộng dồn:** mỗi lần ghi vị trí riêng lẻ tưởng ít nhạy cảm, nhưng nhiều tháng dữ liệu có thể hé lộ nơi ở, thói quen và địa điểm sinh hoạt.
- **Kéo dài:** ảnh hoặc định danh từng được phát tán có thể vẫn bị tìm kiếm và sao chép sau khi bản gốc đã bị xóa.

Điều tra một tác động cần xét **thời gian, khả năng ghép với nguồn khác, sự tái sử dụng và phạm vi lan truyền**, không chỉ nội dung một trường tại một thời điểm.

## 4. Biến mô tả kỹ thuật thành kịch bản tác động cụ thể

Một câu như “có nguy cơ lộ dữ liệu” quá mơ hồ để lựa chọn kiểm soát. Hãy viết theo cấu trúc:

> **Nguồn và dữ liệu** → **hoạt động/cơ chế có thể gây vấn đề** → **người có thể bị tác động** → **hậu quả đối với họ** → **điều kiện khiến hậu quả xảy ra hoặc nghiêm trọng hơn**.

Ví dụ:

**Mơ hồ:** “API location có rủi ro privacy cao.”

**Cụ thể:** “Ứng dụng thu tọa độ chính xác của nhân viên mỗi phút và giữ lịch sử 12 tháng. Một người quản lý có quyền xem toàn bộ tuyến di chuyển ngoài giờ. Nhân viên có thể bị giám sát sinh hoạt riêng, chịu áp lực hoặc bị đối xử bất lợi, nhất là khi không có lựa chọn tách công việc/ngoài giờ.”

Ví dụ khác:

**Mơ hồ:** “Mô hình AI có thể sai.”

**Cụ thể:** “Điểm chấm rủi ro dựa trên hành vi mua hàng và nơi cư trú được dùng để tự động từ chối quyền đăng ký dịch vụ. Người có thu nhập thấp hoặc sống ở khu vực bị định kiến có thể bị từ chối dù đủ điều kiện và khó biết cách sửa dữ liệu hoặc yêu cầu xem xét lại.”

### 4.1. Sơ đồ chuỗi tác động

~~~mermaid
flowchart LR
    A["Hoạt động xử lý<br/>thu, dùng, liên kết, chia sẻ"] --> B["Nguồn rủi ro<br/>thiết kế, con người, kỹ thuật"]
    B --> C["Sự kiện hoặc điều kiện<br/>làm xuất hiện tác động"]
    C --> D["Cá nhân / nhóm chịu tác động"]
    D --> E["Hậu quả: quyền, cơ hội,<br/>tài sản, an toàn, tự chủ"]
    E --> F["Mức nghiêm trọng,<br/>khả năng, thời gian, bất định"]
    F --> G["Kiểm soát và đánh giá<br/>rủi ro còn lại"]
~~~

Phân biệt **nguồn rủi ro** với **hậu quả**. “Không có RBAC” là một điểm yếu về kiểm soát. “Người thân có thể xem thông tin tư vấn tâm lý của người dùng và dẫn tới kỳ thị hoặc tổn hại quan hệ” mới là tác động đến cá nhân. Một điểm yếu có thể gây nhiều hậu quả; một hậu quả cũng có thể đến từ nhiều cơ chế.

### 4.2. Các nguồn rủi ro nên xem xét

| Loại nguồn | Ví dụ | Câu hỏi nhận diện |
| --- | --- | --- |
| Thiết kế sản phẩm | Bắt buộc cung cấp ngày sinh cho tính năng không cần | Cá nhân có bị buộc trao dữ liệu vượt mục đích để nhận dịch vụ không? |
| Logic nghiệp vụ | Điểm tự động loại hồ sơ, không có kiểm tra thủ công | Kết quả sai ảnh hưởng cơ hội ra sao? Có cách phản đối/sửa không? |
| Dữ liệu đầu vào | Dữ liệu thiếu, lỗi thời, thuộc tính suy luận | Người bị đánh giá có biết và sửa được thông tin sai không? |
| Bảo mật kỹ thuật | API sai quyền, file công khai, khóa yếu | Ai có thể truy cập/chỉnh sửa và hậu quả khi họ làm vậy? |
| Vận hành | Nhân viên dùng quyền hỗ trợ để xem hồ sơ cá nhân | Có ai bị theo dõi, kỳ thị hoặc tiết lộ ngoài mục đích không? |
| Hệ sinh thái đối tác | SDK gửi định danh cho nhà quảng cáo | Bên nhận có kết hợp dữ liệu hoặc giữ lâu hơn mục đích ban đầu không? |
| Lưu giữ/xóa | Log và backup vẫn còn sau khi hồ sơ hết hạn | Dữ liệu có tiếp tục bị dùng hay tái xuất hiện sau xóa không? |
| Bối cảnh xã hội | Quan hệ công việc phụ thuộc, trẻ em, nhóm nhỏ | Người chịu tác động có khả năng từ chối/kháng nghị không? |

## 5. Đi theo vòng đời dữ liệu để không bỏ sót tác động

Trong học phần SECURITY_DATA_PROTECTION_PRIVACY, nhận diện tác động cần bao phủ toàn bộ vòng đời:

| Giai đoạn | Câu hỏi về tác động đến cá nhân | Ví dụ rủi ro |
| --- | --- | --- |
| **Xác định mục đích** | Mục đích có dễ hiểu, tương xứng và phù hợp kỳ vọng không? | Thu hành vi chi tiết để “cải thiện trải nghiệm” nhưng thực tế lập hồ sơ quảng cáo |
| **Thu thập** | Trường nào thật sự cần? Người dùng có lựa chọn thực tế không? | Buộc nhập tình trạng sức khỏe cho chức năng chỉ cần tuổi |
| **Thông báo và lựa chọn** | Người dùng có hiểu dữ liệu đi đâu, rút lại thế nào? | Banner gây hiểu nhầm; từ chối tracking không có hiệu lực |
| **Lưu và bảo vệ** | Ai đọc được dữ liệu, nếu sai quyền thì ai chịu thiệt hại? | Một nhân viên thấy lịch sử tư vấn nhạy cảm |
| **Phân tích và suy luận** | Hệ thống tạo hồ sơ hoặc kết luận mới về người dùng không? | Suy ra nguy cơ bệnh lý hoặc khả năng chi trả từ hành vi |
| **Ra quyết định** | Dữ liệu có ảnh hưởng quyền, cơ hội, giá hoặc khả năng dùng dịch vụ không? | Người dùng bị tự động từ chối và thiếu kênh xem xét lại |
| **Chia sẻ** | Bên nào nhận, có kết hợp dữ liệu hay sử dụng mục đích riêng? | SDK analytics nối hành vi qua nhiều dịch vụ |
| **Lưu giữ lâu dài** | Lợi ích giữ dữ liệu có còn tương xứng với khả năng lạm dụng không? | Vị trí nhiều năm cho phép tái dựng đời sống cá nhân |
| **Thực hiện quyền** | Có thể truy cập, sửa, xóa hoặc phản đối đúng đối tượng không? | Nhà cung cấp không có API xóa theo mã người dùng |
| **Kết thúc và phục hồi** | Bản sao ở thiết bị, queue, log, archive, backup còn gây tác động không? | Xóa tài khoản nhưng dữ liệu bị tái tạo sau restore |

**Mã hóa và che giấu dữ liệu** giúp giảm một số kịch bản lộ hoặc truy cập trái phép; không giải quyết đầy đủ tác động do thu thập quá nhiều, giám sát không cần thiết, lập hồ sơ sai, thiếu minh bạch hoặc quyết định thiếu công bằng.

## 6. Khả năng xảy ra và mức nghiêm trọng: đánh giá có căn cứ

Không nên kết luận một tác động “thấp” chỉ vì chưa từng ghi nhận sự cố. Trong DPIA/PIA, nhóm đánh giá cần mô tả **kịch bản đủ rõ** rồi ước lượng khả năng và hậu quả, kèm giả định và mức bất định.

### 6.1. Đánh giá mức nghiêm trọng

Một thang định tính *minh họa cho nội bộ*:

| Mức | Mô tả hậu quả đối với cá nhân | Ví dụ |
| --- | --- | --- |
| **Thấp** | Bất tiện hoặc mất kiểm soát có giới hạn, dễ khắc phục, ít kéo dài | Nhầm cài đặt quyền riêng tư được phát hiện và sửa trước khi dữ liệu chia sẻ |
| **Trung bình** | Ảnh hưởng đáng kể đến riêng tư, thời gian, tinh thần hoặc khả năng sử dụng; cần nỗ lực khôi phục | Lịch sử truy cập không nhạy cảm bị xem sai quyền trong thời gian giới hạn |
| **Cao** | Có thể gây thiệt hại tài chính, phân biệt đối xử, lộ thông tin nhạy cảm, mất cơ hội hoặc tác động khó đảo ngược | Hồ sơ sức khỏe bị chia sẻ với bên không có quyền hoặc quyết định tín dụng sai khó kháng nghị |
| **Rất cao** | Có thể gây hại nghiêm trọng về an toàn, sinh kế, tình trạng dễ tổn thương hoặc hậu quả kéo dài | Lộ vị trí nơi trú ẩn của người bị đe dọa; hệ thống tự động khiến người cần chăm sóc khẩn cấp mất dịch vụ |

Đây là công cụ **thảo luận nội bộ**, không phải ngưỡng cố định trong luật. Một tác động có thể nghiêm trọng dù chỉ ảnh hưởng một người. Hãy xem khả năng khôi phục, mức tự chủ, quy mô, bối cảnh, thời hạn tồn tại, mức nhạy cảm và hậu quả thứ cấp.

### 6.2. Đánh giá khả năng xảy ra

| Mức | Mô tả thực hành | Bằng chứng cần xem |
| --- | --- | --- |
| **Hiếm/khó xảy ra** | Cần nhiều điều kiện độc lập; có kiểm soát hiệu quả đã được chứng minh | Thiết kế, thử nghiệm, giới hạn quyền, lịch sử và kiểm chứng độc lập |
| **Có thể xảy ra** | Có một hoặc vài đường phát sinh hợp lý hoặc kiểm soát chưa hoàn chỉnh | Luồng SDK, số người có quyền, log lỗi, kiểm thử biên, giả định hệ thống |
| **Dễ xảy ra** | Điều kiện diễn ra thường xuyên, thiếu kiểm soát hoặc tác động là hệ quả trực tiếp của thiết kế | Thu thập mặc định, chia sẻ luôn bật, phân quyền quá rộng, tái sử dụng thường xuyên |

Nếu tác động là **hệ quả trực tiếp của thiết kế** (ví dụ theo dõi vị trí liên tục đã được lập trình để thực hiện), không mô tả khả năng đó là “rất hiếm” chỉ vì chưa từng xảy ra tấn công. Ngược lại, không tự gán “chắc chắn bị khai thác” nếu dữ kiện chỉ cho thấy một khả năng kỹ thuật; phân biệt thực tế quan sát và kịch bản dự kiến.

### 6.3. Cách kết hợp và ghi bất định

Có thể dùng ma trận định tính để ưu tiên công việc, nhưng không biến phép nhân điểm số thành sự thật khách quan. Ví dụ cùng một điểm tổng hợp có thể đại diện cho **nguy cơ an toàn rất cao nhưng hiếm** hoặc **tác động trung bình nhưng diễn ra mỗi ngày**; cách ứng phó và nghĩa vụ có thể khác nhau.

Trong bản ghi đánh giá, nên giữ riêng:

1. **Severity**: hậu quả nghiêm trọng tới đâu và đối với nhóm nào?
2. **Likelihood/exposure**: khả năng gặp phải và tần suất dữ liệu bị phơi lộ là bao nhiêu?
3. **Uncertainty**: thiếu bằng chứng gì, dựa vào giả định nào?
4. **Safeguards**: kiểm soát nào đang có, có bằng chứng vận hành không?
5. **Residual risk**: sau khi kiểm soát có hiệu lực, tác động và khả năng còn ở mức nào?

Không hạ thấp đánh giá chỉ vì trên giấy có chính sách “không xem dữ liệu”. Cần biết chính sách có được thực thi bằng phân quyền, kiểm toán, kiểm thử, hợp đồng và giới hạn kỹ thuật hay không.

## 7. Tính đặc thù và yếu tố khuếch đại hậu quả

Hai hệ thống có cùng loại dữ liệu có thể tạo mức tác động khác nhau do hoàn cảnh của người dùng và cách thiết kế.

### 7.1. Những yếu tố làm tăng rủi ro

- **Dữ liệu đặc biệt nhạy cảm:** bệnh lý, sinh trắc học, tài chính, vị trí chính xác, đời sống riêng tư hoặc thông tin có thể dẫn tới kỳ thị.
- **Đối tượng dễ gặp tổn hại:** trẻ em, người bị bạo lực/đe dọa, người phụ thuộc vào một nhà cung cấp dịch vụ thiết yếu, người khó tiếp cận cơ chế kháng nghị.
- **Khó từ chối:** phải chia sẻ để được học, làm việc, nhận hỗ trợ hoặc dùng một chức năng thiết yếu.
- **Quy mô và tần suất:** quan sát liên tục, theo dõi hàng triệu sự kiện, quyết định lặp lại hoặc dữ liệu ngày càng tích lũy.
- **Khả năng liên kết:** identifier dùng chung nhiều sản phẩm, ghép hồ sơ từ nhiều nguồn, dữ liệu có thể suy luận thêm đặc điểm.
- **Bên nhận phức tạp:** nhiều SDK, bên xử lý phụ, dữ liệu truyền qua quốc gia khác, thiếu quyền xóa hoặc kiểm soát sử dụng lại.
- **Khó khắc phục:** bản sao lan truyền, nội dung đã công khai, quyết định đã gây hậu quả, dữ liệu sinh trắc học không dễ thay đổi.
- **Bất cân xứng quyền lực:** người sử dụng không hiểu, không thương lượng hoặc không có cách phản đối hữu hiệu.

### 7.2. Kết hợp dữ liệu có thể làm đổi tính chất tác động

Một giá trị như tuổi, khu vực hoặc mã thiết bị có thể tương đối ít tiết lộ khi đứng riêng. Khi kết hợp với thời gian, lớp học, vị trí và lịch sử tìm kiếm, nó có thể nhận diện một người hoặc suy ra điều họ không muốn chia sẻ. Khi đánh giá, phải tính đến dữ liệu **mà tổ chức hoặc bên nhận có thể hợp lý truy cập và kết hợp**, không chỉ trường đã được gửi trong một request.

### 7.3. Khả năng xóa không đồng nghĩa xóa được hậu quả

Xóa một ảnh khỏi kho nguồn không ngăn người từng tải ảnh sử dụng lại. Sửa bản ghi sai trong hệ thống có thể không tự đảo ngược quyết định tuyển dụng đã đưa ra. Cần mô tả **tổn hại đã xảy ra, khả năng đảo ngược, biện pháp hỗ trợ/khôi phục và thời gian chịu tác động**. Đây là lý do không thể chỉ lấy tiêu chí “có TTL” làm bằng chứng tất cả hậu quả đã được giải quyết.

## 8. Thu thập bằng chứng và ý kiến của người bị ảnh hưởng

Đánh giá tác động chỉ từ góc nhìn kỹ thuật có thể bỏ sót cách người dùng hiểu sản phẩm và tác động thực tế đến cuộc sống. Cần kết hợp nhiều nguồn:

| Nguồn | Câu hỏi cần làm rõ | Hạn chế cần lưu ý |
| --- | --- | --- |
| Product/UX research | Người dùng kỳ vọng dữ liệu được dùng và chia sẻ đến đâu? | Người tham gia có thể chưa hình dung được các luồng dữ liệu ẩn |
| Phỏng vấn/khảo sát người dùng | Tác động nào gây lo lắng, khó chịu hoặc mất cơ hội? | Tránh hỏi quá mức về trải nghiệm nhạy cảm; bảo vệ sự tham gia |
| Nhóm đại diện/tiếng nói cộng đồng | Nhóm dễ bị ảnh hưởng có gặp rào cản riêng không? | Không coi một người đại diện nói thay cho toàn bộ nhóm |
| Engineering/security | Những trường, endpoint, quyền, log, SDK và bản sao nào tồn tại? | Tài liệu thiết kế có thể khác hành vi production |
| Customer support/incident history | Người dùng từng gặp khó khăn gì khi sửa/xóa dữ liệu? | Số ticket thấp không chứng minh không có tác động |
| Legal/privacy/compliance | Quyền, nghĩa vụ và giới hạn nào áp dụng? | Cần kiểm chứng quy định hiện hành và hoàn cảnh cụ thể |
| Kiểm thử hệ thống | Quyền, quyết định, consent, xóa và chia sẻ có vận hành đúng không? | Test cần đủ nền tảng, trạng thái và dữ liệu có tính đại diện |

Khi tham vấn trẻ em hoặc nhóm cần bảo vệ đặc biệt, sử dụng cách tiếp cận phù hợp lứa tuổi, khả năng tiếp cận và mức độ rủi ro. Hạn chế thu thêm dữ liệu cá nhân cho mục đích đánh giá; xác định cách tiếp nhận ý kiến và trách nhiệm bảo vệ người tham gia.

**Không đợi người dùng khiếu nại mới ghi nhận rủi ro.** Nhiều tác động xảy ra âm thầm: thông tin bị suy luận, mức giá bị thay đổi, mô hình phân loại sai hoặc dữ liệu đi qua SDK mà người dùng không biết.

## 9. Lập danh mục kịch bản tác động trong DPIA/PIA

Mỗi kịch bản nên được ghi thành **một bản ghi có thể truy vết**. Nếu một hoạt động tạo nhiều hậu quả khác nhau, dùng nhiều bản ghi hoặc nhiều nhánh hậu quả để không làm mất chi tiết khi chọn biện pháp.

### 9.1. Mẫu bảng ghi nhận

| Trường | Nội dung cần ghi |
| --- | --- |
| `impact_id` | Mã kịch bản để truy vết thay đổi, quyết định và kiểm thử |
| `processing_activity` | Hoạt động và mục đích; dữ liệu, nguồn và luồng liên quan |
| `affected_people` | Nhóm chủ thể trực tiếp/gián tiếp, bao gồm nhóm có thể dễ bị tổn hại |
| `risk_source` | Điểm phát sinh hoặc điều kiện dẫn đến rủi ro |
| `impact_scenario` | Chuỗi điều kiện → người chịu tác động → hậu quả |
| `severity` | Mức hậu quả và lý do, kể cả hậu quả kéo dài/khó phục hồi |
| `likelihood` | Khả năng/tần suất và cơ sở nhận định |
| `existing_controls` | Biện pháp đã triển khai và bằng chứng hoạt động |
| `gaps_and_uncertainty` | Thông tin thiếu, giả định, yếu tố cần xác minh |
| `mitigation_actions` | Việc giảm thiểu, người phụ trách và hạn hoàn thành |
| `residual_risk` | Mức rủi ro sau khi biện pháp có hiệu lực, cùng căn cứ |
| `decision` | Phê duyệt, yêu cầu điều chỉnh, dừng xử lý hoặc tham vấn theo quy định áp dụng |
| `review_trigger` | Thay đổi SDK, mục đích, nhóm dữ liệu, bên nhận, sự cố hoặc yêu cầu pháp lý |

**Ví dụ bản ghi rút gọn** — mọi giá trị chỉ dùng để minh họa học tập:

~~~yaml
impact_id: IMP-LOC-03
processing_activity: "Thu vị trí chính xác để gợi ý điểm nhận hàng"
affected_people:
  - "Người dùng ứng dụng"
  - "Người có nguy cơ bị theo dõi ngoài ý muốn"
risk_source: "SDK gửi GPS liên tục kể cả ngoài lúc dùng chức năng"
impact_scenario: >
  Vị trí chính xác được lưu và liên kết theo ID thiết bị;
  bên nhận hoặc người có quyền nội bộ có thể suy ra lịch trình riêng,
  nơi ở hoặc nơi cần được bảo vệ, gây mất tự chủ và nguy cơ an toàn.
severity: "cao - vị trí và lịch trình có thể khó khắc phục khi đã lộ"
likelihood: "dễ xảy ra nếu auto-collection đang bật"
existing_controls:
  - "HTTPS khi truyền dữ liệu"
gaps_and_uncertainty:
  - "Chưa có kết quả kiểm thử request nền của SDK"
mitigation_actions:
  - "Tắt thu vị trí nền"
  - "Ưu tiên vị trí gần đúng hoặc nhập thủ công"
  - "Loại tọa độ khỏi analytics và giới hạn retention"
residual_risk: "chưa đánh giá - chờ bằng chứng kiểm thử"
decision: "chưa phát hành tính năng thu vị trí nền"
review_trigger: "đổi SDK hoặc mục đích dùng vị trí"
~~~

Giá trị `severity`/`likelihood` phải được giải thích theo ngữ cảnh của hệ thống thật. **Không ghi rủi ro còn lại là “thấp” chỉ vì đã tạo ticket sửa lỗi**; chỉ đánh giá sau khi kiểm chứng biện pháp và xác nhận nó hoạt động trên các luồng thực tế.

### 9.2. Bằng chứng nên liên kết tới bản ghi

- Sơ đồ luồng dữ liệu, schema API, danh mục trường và bên nhận.
- Chính sách quyền, giao diện lựa chọn, nội dung thông báo và trạng thái consent nếu áp dụng.
- Kết quả test quyền, network, SDK auto-collection, export và khôi phục/xóa.
- Nguồn gốc và chất lượng dữ liệu dùng để phân loại/ra quyết định; khả năng chỉnh sửa.
- Điều khoản xử lý/chia sẻ với đối tác, thời hạn lưu, quyền truy cập và cơ chế hỗ trợ quyền dữ liệu.
- Ý kiến được thu thập một cách bảo mật từ các nhóm chịu tác động; quyết định chấp nhận hoặc thay đổi thiết kế.

Đính kèm **đường dẫn đến bằng chứng đã hạn chế quyền**, không sao chép dữ liệu cá nhân thật vào mọi file đánh giá hoặc ticket.

## 10. Tình huống 1: ứng dụng quản lý đưa đón học sinh

Một trường triển khai ứng dụng gửi thông báo đón trẻ và gợi ý điểm tập trung. Nhóm phát triển đề xuất thu vị trí chính xác của thiết bị phụ huynh liên tục, lưu 12 tháng và gửi một phần dữ liệu sang nhà cung cấp analytics để phân tích chất lượng hành trình.

### 10.1. Ai có thể bị ảnh hưởng?

- **Học sinh:** dữ liệu lịch trình hoặc địa điểm đón có thể bị suy ra từ hành vi di chuyển của người chăm sóc.
- **Cha mẹ/người giám hộ:** lịch sử di chuyển cá nhân có thể bị theo dõi ngoài thời gian đón trẻ.
- **Nhân viên trường:** bảng điều phối có thể tiết lộ lịch trình công việc hoặc quyền truy cập nhiều hơn nhiệm vụ.
- **Người bị ảnh hưởng gián tiếp:** thành viên khác dùng chung thiết bị hoặc cùng di chuyển.

### 10.2. Các kịch bản tác động

| Kịch bản | Điều kiện | Hậu quả cá nhân | Hướng giảm thiểu |
| --- | --- | --- | --- |
| **Lộ điểm đón** | API thiếu phân quyền giữa gia đình hoặc mã link dễ đoán | Người không có quyền biết nơi/thời gian đón trẻ; tăng nguy cơ an toàn | Kiểm tra quyền cấp bản ghi, link có giới hạn, log truy cập và ngừng hiển thị khi hết nhu cầu |
| **Theo dõi quá mức** | SDK thu GPS mọi lúc dù chỉ cần lúc tìm điểm đón | Phụ huynh mất quyền kiểm soát lịch trình riêng; hình thành hồ sơ hành vi | Chỉ lấy vị trí theo thao tác, vị trí gần đúng, tắt theo dõi nền |
| **Chia sẻ vượt mục đích** | Analytics nhận tọa độ cùng ID thiết bị bền vững | Bên thứ ba có thể liên kết hoạt động qua nhiều phiên | Loại tọa độ/ID khỏi analytics, kiểm soát SDK và hợp đồng |
| **Sai thông tin điểm đón** | Hồ sơ cũ không được cập nhật hoặc đồng bộ lỗi | Người chăm sóc đến sai địa điểm, ảnh hưởng việc đón trẻ | Kiểm soát phiên bản, xác minh thông tin mới và cơ chế sửa trực tiếp |
| **Giữ dữ liệu quá lâu** | Lịch sử chi tiết giữ 12 tháng không có mục đích cụ thể | Dễ tái dựng thói quen, hậu quả tăng nếu bị lộ về sau | Giảm thời hạn, tổng hợp thống kê và xóa bản chi tiết đúng hạn |

### 10.3. Đề xuất thiết kế phù hợp

Ứng dụng chỉ cần xác định **điểm đón phù hợp tại thời điểm yêu cầu**. Có thể để người dùng chọn điểm đón thủ công, dùng vị trí gần đúng và xóa tọa độ tạm sau thao tác. Đối với điều phối, lưu trạng thái “đang tới/đã đón” thay cho lịch sử GPS liên tục nếu vẫn đáp ứng nhu cầu an toàn.

Không mặc định rằng “phụ huynh đã cấp quyền vị trí” là đủ cho mọi mục đích hoặc mọi người liên quan. Quyền hệ điều hành, thông báo, cơ sở xử lý và quyền của trẻ cần được đánh giá theo quy định áp dụng. Rủi ro về vị trí trẻ phải được xem xét ngay cả khi số bản ghi ít.

### 10.4. Cách nghiệm thu

Kiểm tra ứng dụng khi người dùng chưa cấp, đã cấp, chỉ cấp gần đúng, thu hồi quyền và chạy nền. Quan sát request của SDK/analytics, kiểm tra người dùng gia đình A không xem được dữ liệu gia đình B, kiểm thử việc thay đổi điểm đón và việc dữ liệu đã hết hạn không tái xuất hiện sau restore.

## 11. Tình huống 2: quyết định tự động dựa trên hồ sơ khách hàng

Một doanh nghiệp sử dụng dữ liệu giao dịch, vị trí tương đối và lịch sử tương tác để xếp hạng khả năng hoàn trả, từ đó gợi ý hạn mức và từ chối một số yêu cầu dịch vụ. Dữ liệu được mã hóa khi lưu, các API có TLS và chỉ nhân viên được cấp quyền mới truy cập bảng điểm.

**Vẫn cần DPIA/PIA**, bởi các biện pháp bảo mật đó không tự ngăn được quyết định sai, thiên lệch hoặc khó kháng nghị.

### 11.1. Các tác động cần nhận diện

| Nguyên nhân hoặc điều kiện | Người chịu tác động | Hậu quả có thể xảy ra |
| --- | --- | --- |
| Điểm phụ thuộc dữ liệu lỗi thời | Khách hàng đã thay đổi hoàn cảnh tài chính | Hạn mức thấp hoặc bị từ chối không hợp lý |
| Biến vị trí là proxy cho hoàn cảnh xã hội | Người ở khu vực ít được phục vụ | Khác biệt đối xử hoặc tiếp cận dịch vụ không công bằng |
| Không giải thích được lý do quyết định | Người bị từ chối | Không biết cách sửa dữ liệu hoặc yêu cầu xem xét lại |
| Kết hợp với lịch sử duyệt web ngoài mục đích | Người dùng theo dõi sản phẩm | Mất quyền kiểm soát, bị phân loại theo hành vi riêng tư |
| Chia sẻ điểm với đối tác marketing | Người có tình trạng tài chính nhạy cảm | Bị quảng cáo nhắm mục tiêu không phù hợp hoặc lợi dụng |

### 11.2. Cách thu hẹp tác động

Xác định lại biến nào **thực sự cần thiết và phù hợp**, kiểm tra chất lượng/nguồn dữ liệu, kiểm thử sai lệch kết quả trên nhóm có thể bị ảnh hưởng, giới hạn mục đích và quyền sử dụng kết quả. Cung cấp cơ chế giải thích và yêu cầu xem xét/sửa dữ liệu theo nghĩa vụ áp dụng; trong trường hợp cần thiết, thiết kế quy trình con người đánh giá có thực chất thay vì chỉ “bấm đồng ý” với máy.

Không tuyên bố “mô hình công bằng” chỉ vì một chỉ số trung bình đạt mục tiêu. Cần đánh giá tác động thực tế lên cơ hội và các nhóm liên quan, đồng thời cân nhắc việc chính phép đo công bằng có thể xử lý dữ liệu nhạy cảm và phải được bảo vệ.

## 12. Chuyển từ tác động sang biện pháp giảm thiểu

Nhận diện tác động có giá trị khi dẫn tới **quyết định thiết kế cụ thể và bằng chứng kiểm chứng**. Một biện pháp phải gắn với kịch bản và có người chịu trách nhiệm.

| Tác động | Biện pháp có thể phù hợp | Cách chứng minh hiệu quả |
| --- | --- | --- |
| Theo dõi vị trí ngoài nhu cầu | Chỉ thu theo thao tác, giảm độ chính xác, tắt thu nền, ngắn hạn | Network test trước/sau thu hồi quyền, kiểm tra SDK và retention |
| Lộ hồ sơ ngoài quyền | Phân quyền theo tài nguyên/tenant, mã hóa khi truyền/lưu, log truy cập | Test IDOR/BOLA, kiểm thử vai trò, xác minh export và backup |
| Chia sẻ vượt mục đích | Event/payload allowlist, hạn chế SDK, hợp đồng và kiểm soát bên nhận | So payload thực tế với danh mục trường, rà soát nhà cung cấp |
| Tác động do dữ liệu sai | Cơ chế sửa, kiểm tra nguồn, version, giám sát chất lượng | Test yêu cầu sửa/kháng nghị, xác minh quyết định sau cập nhật |
| Quyết định thiếu công bằng | Đánh giá dữ liệu/proxy, đo hậu quả theo nhóm khi phù hợp, con người xem xét | Báo cáo kiểm thử, quy trình phản hồi, thống kê kết quả sau khắc phục |
| Không hiểu hoặc không thể từ chối | Ngôn ngữ minh bạch, lựa chọn phù hợp, đường thay thế khi có thể | UX test, test trạng thái từ chối/rút lại ở client và server |
| Không thể thực hiện yêu cầu xóa | Kiểm kê luồng và bên nhận, API deletion, TTL và quản lý backup | Diễn tập yêu cầu xóa, bằng chứng xử lý các bản sao |
| Nguy cơ lan truyền và kéo dài | Giảm retention, hạn chế export, link có thời hạn, phát hiện tự động | Kiểm tra hết hạn, quyền truy cập và quy trình ứng phó sự cố |

### 12.1. Ưu tiên giảm dữ liệu từ thiết kế

Nếu không cần thu một trường, **không thu** thường là biện pháp có hiệu quả nhất với nhiều kịch bản. Nếu chỉ cần thông tin tổng hợp, tránh định danh bền vững; nếu chỉ cần biết “đã nhận hàng”, không lưu toàn bộ hành trình GPS. Việc mã hóa dữ liệu không làm thay đổi câu hỏi: **tổ chức có cần xử lý dữ liệu ấy không?**

### 12.2. Không hạ mức chỉ vì “đã có policy”

Một chính sách “chỉ nhân viên được phép xem” thiếu phân quyền thực thi và test có thể không giảm nhiều rủi ro. Một nút “xóa dữ liệu” không có cơ chế xử lý SDK, đối tác và backup không chứng minh quyền xóa hoạt động. Phân biệt:

1. **Biện pháp dự kiến:** đã có quyết định và chủ sở hữu.
2. **Biện pháp triển khai:** đã có cấu hình/mã nguồn/quy trình.
3. **Biện pháp hiệu quả:** đã kiểm thử ở đường dữ liệu thật, có bằng chứng và theo dõi liên tục.

Chỉ mức (3) mới là cơ sở mạnh để điều chỉnh đánh giá rủi ro còn lại.

## 13. Các sai lầm thường gặp khi nhận diện tác động

| Sai lầm | Vì sao chưa đúng | Cách sửa |
| --- | --- | --- |
| “Rủi ro là bị phạt hoặc mất uy tín” | Chưa nêu hậu quả với người bị xử lý dữ liệu | Viết rõ cá nhân nào có thể mất quyền, cơ hội, an toàn hoặc tài sản |
| “Có mã hóa thì tác động privacy thấp” | Mã hóa không ngăn thu quá mức, dùng sai mục đích hoặc quyết định thiếu công bằng | Đánh giá cả hoạt động xử lý hợp lệ và rò rỉ/truy cập sai |
| “Không có email, tên thật nên dữ liệu vô danh” | ID bền vững, vị trí, dữ liệu kết hợp vẫn có thể nhận diện | Đánh giá khả năng liên kết, bút danh, bên nhận và nguồn phụ |
| “Càng ít người ảnh hưởng thì càng ít nghiêm trọng” | Một trường hợp có nguy cơ an toàn cao có thể đặc biệt nghiêm trọng | Đánh giá theo mức hậu quả cho từng cá nhân/nhóm |
| “Đánh giá một lần khi ra mắt là đủ” | Mục đích, SDK, mô hình, bên nhận, công nghệ và quy định có thể thay đổi | Đặt trigger đánh giá lại và cơ chế kiểm soát thay đổi |
| “Không có khiếu nại nên không có tác động” | Người dùng có thể không biết hoặc không có khả năng phản ánh | Dùng kiểm thử, nghiên cứu và nguồn dữ kiện độc lập |
| “Đồng ý/cho quyền OS là miễn mọi nghĩa vụ” | Lựa chọn có phạm vi, có điều kiện; còn yêu cầu khác về mục đích và quyền | Xem xét cơ sở xử lý, minh bạch, tối thiểu hóa và hiệu lực lựa chọn |
| “Biện pháp chưa triển khai vẫn tính là đã giảm rủi ro” | Chưa có bằng chứng vận hành | Tách rủi ro hiện tại với dự kiến và mức còn lại sau kiểm chứng |
| “Điểm số tổng hợp là kết luận khách quan” | Có thể che mất rủi ro rất nghiêm trọng nhưng xác suất thấp | Giữ riêng mức hại, xác suất, bất định, nhóm và quyết định |
| “Rút consent/xóa DB đồng nghĩa mọi dữ liệu đã biến mất” | Dữ liệu có thể nằm ở log, cache, bên nhận và backup | Kiểm tra toàn bộ vòng đời và yêu cầu xử lý dữ liệu lịch sử |
| “Chỉ cần hỏi product manager người dùng cần gì” | Thiếu góc nhìn của người bị ảnh hưởng và nhóm dễ tổn thương | Phỏng vấn, tham vấn phù hợp và kiểm chứng thực tế |

## 14. Quy trình thực hành cho nhóm dự án

### Bước 1 — Xác định phạm vi và mục đích

Ghi hệ thống, tính năng hoặc thay đổi được đánh giá; mục đích, đơn vị quyết định xử lý và nền tảng liên quan. Với tính năng mới, thực hiện trước khi quyết định thiết kế khó đảo ngược; không để đến sau khi đã gửi dữ liệu thật cho đối tác.

### Bước 2 — Vẽ luồng dữ liệu và nhóm cá nhân

Liệt kê trường dữ liệu, nơi phát sinh, nơi lưu, đường truyền, SDK, đối tác, cách liên kết, thời hạn và kênh thực hiện quyền. Xác định chủ thể trực tiếp, gián tiếp và nhóm có nguy cơ chịu hậu quả cao.

### Bước 3 — Viết kịch bản tác động

Với từng giai đoạn xử lý, hỏi: “Nếu dữ liệu bị dùng quá mục đích, sai, thiếu, mất, lộ, liên kết hoặc tồn tại quá lâu, chuyện gì xảy ra với người đó?”. Đồng thời hỏi: “Ngay cả khi xử lý đúng thiết kế, liệu lựa chọn hay quyết định có thể gây tác động bất lợi không?”.

### Bước 4 — Đánh giá dựa trên bằng chứng

Ghi mức hậu quả, khả năng, điều kiện làm tăng tổn hại và chỗ thiếu thông tin. Không dùng số liệu tổn thất của tổ chức thay thế tác động con người. Nhờ chuyên gia liên quan xác nhận khi tác động đến trẻ em, sức khỏe, cơ hội sống hoặc quyền cơ bản.

### Bước 5 — Chọn biện pháp và người chịu trách nhiệm

Ưu tiên loại bỏ thu thập không cần thiết, tách mục đích và giới hạn lưu giữ; sau đó đến phân quyền, mã hóa, kiểm toán, hỗ trợ quyền và đối tác. Gắn mỗi việc với người phụ trách và **bài kiểm thử chứng minh nó có hiệu lực**.

### Bước 6 — Xác định rủi ro còn lại và quyết định

Kiểm chứng thực tế trước khi hạ mức đánh giá. Nếu vẫn có rủi ro cao hoặc một nhóm có thể chịu tổn hại nghiêm trọng, cần đưa ra quyết định có thẩm quyền về thay đổi, giới hạn, tạm dừng hoặc thực hiện bước tham vấn theo nghĩa vụ pháp luật áp dụng. Không suy ra rằng mọi mức rủi ro đều có thể được chấp nhận chỉ vì lãnh đạo ký tên.

### Bước 7 — Theo dõi và đánh giá lại

Đặt sự kiện kích hoạt đánh giá lại: đổi mục đích, thêm SDK/đối tác, tăng retention, chuyển quốc gia xử lý, thêm mô hình quyết định, mở rộng sang trẻ em, xử lý sự cố hoặc xuất hiện khiếu nại mới. Lưu lịch sử phiên bản và lý do thay đổi kết luận.

~~~mermaid
flowchart TD
    A["Phạm vi, mục đích và bối cảnh"] --> B["Luồng dữ liệu và người liên quan"]
    B --> C["Kịch bản hậu quả đối với cá nhân"]
    C --> D["Severity, likelihood,<br/>bằng chứng và bất định"]
    D --> E["Biện pháp, chủ sở hữu,<br/>kiểm thử hiệu quả"]
    E --> F{"Rủi ro còn lại<br/>có thể xử lý phù hợp?"}
    F -->|"Chưa"| G["Thay đổi/tạm dừng<br/>và quyết định có thẩm quyền"]
    G --> E
    F -->|"Có"| H["Ghi quyết định, triển khai<br/>và giám sát thay đổi"]
    H --> I["Đánh giá lại khi phạm vi thay đổi"]
    I --> B
~~~

## 15. Checklist nhận diện tác động đến cá nhân

- [ ] Tôi đã mô tả **mục đích xử lý thực tế**, thay vì chỉ viết tên công nghệ hoặc hệ thống.
- [ ] Tôi đã xác định dữ liệu ở nguồn, API, SDK, log, backup, báo cáo và những bên nhận liên quan.
- [ ] Tôi đã xác định **ai bị ảnh hưởng**, gồm trẻ em, người chưa đăng ký, người thân, nhân viên và nhóm có thể chịu hậu quả lớn.
- [ ] Tôi đã xem xét tác động **ngay cả khi không có sự cố bảo mật**: giám sát, suy luận, quyết định tự động, thiếu minh bạch, thu quá mức.
- [ ] Mỗi kịch bản có cơ chế gây ra, nhóm chịu ảnh hưởng và **hậu quả cụ thể đối với họ**.
- [ ] Tôi đã kiểm tra tác động trực tiếp, gián tiếp, cộng dồn, kéo dài và khó khắc phục.
- [ ] Severity và likelihood được ghi **riêng**, có căn cứ và thể hiện điểm chưa chắc chắn.
- [ ] Tôi không dùng số tiền phạt, mức mất doanh thu hoặc hình ảnh tổ chức thay cho tổn hại cá nhân.
- [ ] Tôi đã xem xét khả năng kết hợp ID bút danh, hash, vị trí hoặc dữ liệu từ nhiều nguồn để nhận diện.
- [ ] Tôi đã cân nhắc rào cản thực tế của việc từ chối, sửa, truy cập, xóa và kháng nghị.
- [ ] Các biện pháp giảm thiểu gắn với kịch bản, người phụ trách và kiểm thử kỹ thuật/vận hành.
- [ ] Tôi chỉ đánh giá giảm mức rủi ro sau khi biện pháp có bằng chứng hoạt động.
- [ ] Có đầu mối xác định nghĩa vụ DPIA/PIA, tham vấn và phê duyệt theo quy định áp dụng.
- [ ] Có điều kiện kích hoạt **đánh giá lại** khi mục đích, dữ liệu, mô hình, đối tác hoặc rủi ro thay đổi.

## 16. Ghi nhớ

**Nhận diện tác động đến cá nhân là bước chuyển từ “dữ liệu đi đâu?” sang “điều gì có thể xảy ra với con người vì dữ liệu đó được xử lý?”.** Một bản DPIA/PIA có giá trị khi chỉ ra người chịu tác động, chuỗi nguyên nhân và hậu quả, mức nghiêm trọng, khả năng xảy ra, bằng chứng và biện pháp giảm thiểu phù hợp.

Hãy bắt đầu bằng **mục đích rõ ràng, thu thập tối thiểu, minh bạch và khả năng thực thi quyền**; đánh giá cả chia sẻ, lưu giữ và xóa trong toàn bộ vòng đời. Khi gắn tác động thực tế của cá nhân với thiết kế và phép kiểm thử, DPIA/PIA trở thành công cụ Privacy by Design hỗ trợ quyết định sản phẩm an toàn và có trách nhiệm.
